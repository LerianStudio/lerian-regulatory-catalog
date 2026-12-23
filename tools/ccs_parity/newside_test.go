// Copyright (c) 2026 Lerian Studio Ltd.
// Use of this source code is governed by the Elastic License 2.0
// that can be found in the LICENSE file.

package main

import (
	"maps"
	"reflect"
	"slices"
	"strings"
	"testing"

	"github.com/LerianStudio/reporter/v2/pkg/reporter/binding"
	"github.com/LerianStudio/reporter/v2/pkg/reporter/extraction"
	"github.com/LerianStudio/reporter/v2/pkg/reporter/model"
)

func TestMatchRefusesAnOperatorTheFixtureDoesNotModel(t *testing.T) {
	r := row{"valor": 5, "nome": "ana"}

	for name, cond := range map[string]model.FilterCondition{
		"gt":            {GreaterThan: []any{1}},
		"gte":           {GreaterOrEqual: []any{1}},
		"lt":            {LessThan: []any{9}},
		"lte":           {LessOrEqual: []any{9}},
		"between":       {Between: []any{1, 9}},
		"startsWith":    {StartsWith: []any{"a"}},
		"notStartsWith": {NotStartsWith: []any{"z"}},
	} {
		ok, err := match(r, map[string]model.FilterCondition{"valor": cond})
		if err == nil || ok || !strings.Contains(err.Error(), `"`+name+`"`) {
			t.Errorf("%s: match = %v, %v; want an error naming the operator", name, ok, err)
		}
	}
}

func TestMatchRefusesAnOperatorBesideAModeledOne(t *testing.T) {
	cond := model.FilterCondition{Equals: []any{5}, GreaterThan: []any{1}}

	if _, err := match(row{"valor": 5}, map[string]model.FilterCondition{"valor": cond}); err == nil {
		t.Fatal("an unmodeled operator beside a modeled one must be refused")
	}
}

func TestMatchOnRelatedPartiesModelsOnlyIn(t *testing.T) {
	r := row{"_related_docs": []string{"111"}}

	ok, err := match(r, map[string]model.FilterCondition{"related_parties.document": {In: []any{"111"}}})
	if err != nil || !ok {
		t.Fatalf("in: %v, %v", ok, err)
	}

	if _, err := match(r, map[string]model.FilterCondition{"related_parties.document": {In: []any{"111"}, NotIn: []any{"2"}}}); err == nil {
		t.Fatal("nin on related_parties.document is not modeled and must be refused")
	}
}

func TestMatchAnswersTheModeledOperators(t *testing.T) {
	r := row{"valor": 5, "vazio": nil}

	for name, c := range map[string]struct {
		field string
		cond  model.FilterCondition
		want  bool
	}{
		"eq hit":       {"valor", model.FilterCondition{Equals: []any{4, 5}}, true},
		"eq miss":      {"valor", model.FilterCondition{Equals: []any{4}}, false},
		"in hit":       {"valor", model.FilterCondition{In: []any{5}}, true},
		"in miss":      {"valor", model.FilterCondition{In: []any{6}}, false},
		"nin hit":      {"valor", model.FilterCondition{NotIn: []any{6}}, true},
		"nin miss":     {"valor", model.FilterCondition{NotIn: []any{5}}, false},
		"isNull hit":   {"vazio", model.FilterCondition{IsNull: true}, true},
		"isNull miss":  {"valor", model.FilterCondition{IsNull: true}, false},
		"notNull hit":  {"valor", model.FilterCondition{NotNull: true}, true},
		"notNull miss": {"vazio", model.FilterCondition{NotNull: true}, false},
	} {
		got, err := match(r, map[string]model.FilterCondition{c.field: c.cond})
		if err != nil || got != c.want {
			t.Errorf("%s: match = %v, %v; want %v", name, got, err, c.want)
		}
	}
}

// The read refuses the unit before looking at a row, so an empty table cannot hide it.
func TestReadRefusesAnUnmodeledOperatorEvenOnAnEmptyTable(t *testing.T) {
	unit := extraction.Unit{Query: "q", DataSource: "ds", Table: "vazia",
		Filters: map[string]model.FilterCondition{"valor": {Between: []any{1, 9}}}}

	if _, err := (stores{}).read(unit); err == nil || !strings.Contains(err.Error(), `"between"`) {
		t.Fatalf("read err = %v, want one naming the operator", err)
	}
}

// setOperators reads the type: a new operator on FilterCondition is seen without a
// change here, so it cannot slip through as "no filter".
func TestSetOperatorsSeesEveryWireOperator(t *testing.T) {
	typ := reflect.TypeOf(model.FilterCondition{})

	for i := 0; i < typ.NumField(); i++ {
		name, _, _ := strings.Cut(typ.Field(i).Tag.Get("json"), ",")
		if name == "" || name == "-" {
			continue
		}

		c := reflect.New(typ).Elem()
		f := c.Field(i)

		switch f.Kind() {
		case reflect.Bool:
			f.SetBool(true)
		case reflect.Slice:
			f.Set(reflect.ValueOf([]any{"x"}))
		default:
			t.Fatalf("operator %s has a kind (%s) this test does not know how to set", name, f.Kind())
		}

		got := setOperators(c.Interface().(model.FilterCondition))
		if len(got) != 1 || got[0] != name {
			t.Errorf("setOperators with only %s set = %v", name, got)
		}
	}
}

func scopeLookup(account, branch string, aliases ...row) row {
	header := row{"request_type": "by_account", "issuer_cnpj_base": "99999999", "period_start": "2026-01-01", "period_end": "2026-12-31"}
	queried := row{"attempt_id": "att", "detail_request_id": "req", "queried_account": account, "queried_branch": branch}

	return deriveScopeLookup(table(aliases), header, queried, row{"movement_date": "2026-12-10"})
}

func TestTheScopeLookupWritesTheAccountInTheTwoSpellingsOfTheLib(t *testing.T) {
	for account, want := range map[string][2]string{
		"123456": {"123456", "12345-6"},
		"1234A":  {"1234A", "1234-A"},
		"1":      {"1", "1"},
		"":       {"", ""},
		"12-45":  {"12-45", "12-45"},
	} {
		got := scopeLookup(account, "0001")
		if got["account_glued"] != want[0] || got["account_hyphen"] != want[1] {
			t.Errorf("%q: glued %q, hyphen %q; want %q, %q", account, got["account_glued"], got["account_hyphen"], want[0], want[1])
		}
	}
}

func TestTheScopeLookupReadsTheParticipantRootAsTheLibDoes(t *testing.T) {
	for doc, want := range map[string]string{
		"12.345.678/0001-90": "12345678",
		"12345678000190":     "12345678",
		"12.ABC.345/01DE-35": "12ABC345",
		"123":                "99999999", // not a CNPJ: no root, the issuer's base stays (it used to panic)
		"":                   "99999999",
		"-.-/":               "99999999",
	} {
		a := with(alias("a1", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", "2020-01-02", nil, "2020-01-02T12:00:00Z"),
			"regulatory_fields.participant_document", doc)

		if got := scopeLookup("123456", "0001", a)["cnpj_base_part"]; got != want {
			t.Errorf("participant document %q: base %q, want %q", doc, got, want)
		}
	}
}

// The instrument that names the participant is the one the adapter of the br-ccs finds: the stored account is the
// glued number or the number with its check digit set apart, exactly, and the branch is the same branch whatever
// its leading zeros.
func TestTheScopeLookupPicksTheInstrumentTheAdapterOfTheBrCcsFinds(t *testing.T) {
	other := "87.654.321/0001-00"
	of := func(branch any, account string) row {
		return with(alias("a1", hMaria, docMaria, branch, account, "DEPOSIT", "2020-01-02", nil, "2020-01-02T12:00:00Z"),
			"regulatory_fields.participant_document", other)
	}

	for name, c := range map[string]struct {
		branch  string
		stored  row
		matches bool
	}{
		"the same branch":                       {"0001", of("0001", "12345-6"), true},
		"stored without leading zeros":          {"0001", of("1", "12345-6"), true},
		"queried without leading zeros":         {"1", of("0001", "12345-6"), true},
		"the account glued":                     {"0001", of("0001", "123456"), true},
		"another branch":                        {"0002", of("0001", "12345-6"), false},
		"no branch stored":                      {"0001", of(nil, "12345-6"), false},
		"no branch queried":                     {"", of("0001", "12345-6"), false},
		"the hyphen out of the digit's place":   {"0001", of("0001", "1234-56"), false},
		"another account":                       {"0001", of("0001", "99999-9"), false},
		"a number the branch cannot make equal": {"0001", of("00A1", "12345-6"), false},
	} {
		want := "99999999"
		if c.matches {
			want = "87654321"
		}

		if got := scopeLookup("123456", c.branch, c.stored)["cnpj_base_part"]; got != want {
			t.Errorf("%s: base %q, want %q", name, got, want)
		}
	}
}

// The participant the request names is the one the lookup answers for, the issuer only when the request names none,
// as partOf of the br-ccs says; an instrument that belongs to another participant does not change that.
func TestTheScopeLookupAnswersForTheParticipantTheRequestNames(t *testing.T) {
	other := "87.654.321/0001-00"
	stored := with(alias("a1", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", "2020-01-02", nil, "2020-01-02T12:00:00Z"),
		"regulatory_fields.participant_document", other)
	header := row{"issuer_cnpj_base": "99999999", "request_type": "by_account", "participant_cnpj_base": "11111111"}
	queried := row{"attempt_id": "att", "detail_request_id": "req", "queried_account": "123456", "queried_branch": "0001"}
	attempt := row{"movement_date": "2026-12-10"}
	st := stores{"plugin_crm.aliases": table{stored}}

	for name, c := range map[string]struct {
		named any
		st    stores
		want  string
	}{
		"named, no instrument":       {"11111111", stores{}, "11111111"},
		"named, another instrument":  {"11111111", st, "11111111"},
		"none named, the instrument": {"", st, "87654321"},
		"none named, no instrument":  {"", stores{}, "99999999"},
		"named as the issuer":        {"99999999", stores{}, "99999999"},
		"a null column":              {nil, stores{}, "99999999"},
	} {
		h := maps.Clone(header)
		h["participant_cnpj_base"] = c.named

		if got := deriveScopeLookup(c.st["plugin_crm.aliases"], h, queried, attempt)["cnpj_base_part"]; got != c.want {
			t.Errorf("%s: base %q, want %q", name, got, c.want)
		}
	}

	delete(header, "participant_cnpj_base")

	if got := deriveScopeLookup(nil, header, queried, attempt)["cnpj_base_part"]; got != "99999999" {
		t.Errorf("a header with no participant column: base %q, want the issuer's", got)
	}
}

// A by-account request that names no participant is answered for the instrument its branch and account name, among the
// instruments the request reads: those of the issuer's organization. An instrument of another organization on the same
// branch and account is not read, so it does not set the participant the lookup answers for; the same instrument in the
// issuer's organization (the control) does.
func TestTheScopeLookupOfTheCatalogDoesNotTakeTheParticipantFromAnotherOrganizationsInstrument(t *testing.T) {
	stored := alias("a2", hAna, docAna, "0001", "12345-6", "DEPOSIT", "2018-01-01", nil, "2018-01-01T12:00:00Z")
	stored["regulatory_fields.participant_document"] = "87.654.321/0001-00"

	baseOf := func(a row) string {
		sc := account("x", "d", "0001", noBlock, a)
		lookup := catalogStores(sc)["plugin_ccs.detail_scope_lookup"]

		if len(lookup) != 1 {
			t.Fatalf("want one lookup row, got %d", len(lookup))
		}

		return asString(lookup[0]["cnpj_base_part"])
	}

	if got := baseOf(maps.Clone(stored)); got != "87654321" {
		t.Errorf("control, the instrument in the issuer's organization: base %q, want the base of its participant (87654321)", got)
	}

	if got := baseOf(with(maps.Clone(stored), "_organization", otherOrganization)); got != partBase {
		t.Errorf("the instrument of another organization: base %q, want the issuer's (%s)", got, partBase)
	}
}

// The request the side of today resolves carries the same participant: the target names it (and the CRM search is
// scoped to its organization), the conglomerate lists it as a member, and the negative answer is written for it.
func TestTheRequestOfTheSideOfTodayNamesTheParticipantTheScenarioNames(t *testing.T) {
	sc := scenarioNamed(t, "hr-conta-de-outro-participante-do-conglomerado-sem-instrumento")
	req := bridgeRequest(sc)

	if got := req["target"].(map[string]any)["participant"]; got != "99999999" {
		t.Errorf("target.participant = %v, want 99999999", got)
	}

	if got := req["part"]; got != "99999999" {
		t.Errorf("part = %v, want 99999999", got)
	}

	var members []string
	for _, m := range req["members"].([]map[string]any) {
		members = append(members, m["participant"].(string))
	}

	if !slices.Contains(members, "99999999") || !slices.Contains(members, partBase) {
		t.Errorf("members = %v, want the issuer and the participant the request names", members)
	}

	plain := bridgeRequest(scenarioNamed(t, "h-conta-inexistente"))
	if got := plain["target"].(map[string]any)["participant"]; got != nil && got != "" {
		t.Errorf("a request that names no participant has target.participant = %v, want none", got)
	}

	if got := plain["part"]; got != partBase {
		t.Errorf("a request that names no participant answers for the issuer: part = %v, want %s", got, partBase)
	}
}

// The file the catalog renders for the request that names a participant writes that participant as CNPJBasePart.
func TestTheCatalogAnswersForTheParticipantTheRequestNames(t *testing.T) {
	registerTags(t)

	raw, err := renderCatalog(catalogRoot(t), scenarioNamed(t, "hr-conta-de-outro-participante-do-conglomerado-sem-instrumento"), "ccs0004")
	if err != nil {
		t.Fatal(err)
	}

	text, err := decodeUTF16(raw)
	if err != nil {
		t.Fatal(err)
	}

	if !strings.Contains(text, "<CNPJBasePart>99999999</CNPJBasePart>") || !strings.Contains(text, "<SitCt>2</SitCt>") {
		t.Errorf("want SitCt 2 answered for the participant 99999999\n%s", text)
	}
}

func scenarioNamed(t *testing.T, name string) scenario {
	t.Helper()

	for _, sc := range allScenarios() {
		if sc.name == name {
			return sc
		}
	}

	t.Fatalf("no scenario %s", name)

	return scenario{}
}

// A read answers the columns it computes: the case picks the answer by the value of its column, and the otherwise
// answers the value no case lists. The row it was given is not changed.
func TestWithComputesAnswersTheComputedColumnsAndLeavesTheRowAlone(t *testing.T) {
	computes := []binding.Compute{
		{As: "copia", Case: binding.Case{Column: "_id", When: []binding.CaseWhen{{Equals: "nunca", Result: binding.CaseResult{Constant: "x"}}},
			Otherwise: binding.CaseResult{Column: "_id"}}},
		{As: "tipo", Case: binding.Case{Column: "type", When: []binding.CaseWhen{{Equals: "NATURAL_PERSON", Result: binding.CaseResult{Constant: "F"}}},
			Otherwise: binding.CaseResult{Constant: "J"}}},
	}

	r := row{"_id": "h1", "type": "NATURAL_PERSON"}

	got, err := withComputes(r, computes)
	if err != nil {
		t.Fatal(err)
	}

	if got["copia"] != "h1" || got["tipo"] != "F" {
		t.Errorf("computed = %v, want copia h1 and tipo F", got)
	}

	if _, has := r["copia"]; has {
		t.Errorf("the row of the fixture was changed: %v", r)
	}

	if got, _ := withComputes(row{"_id": "h2", "type": "LEGAL_PERSON"}, computes); got["tipo"] != "J" {
		t.Errorf("a value no case lists must answer the otherwise: %v", got)
	}
}

// A result the fixture does not model is an error, never a row that lacks the column.
func TestWithComputesRefusesWhatItDoesNotModel(t *testing.T) {
	for name, result := range map[string]binding.CaseResult{
		"refuse": {Refuse: true},
		"negate": {Negate: "valor"},
	} {
		_, err := withComputes(row{"_id": "h1"}, []binding.Compute{{As: "c", Case: binding.Case{Column: "_id", Otherwise: result}}})
		if err == nil {
			t.Errorf("%s: want an error", name)
		}
	}
}
