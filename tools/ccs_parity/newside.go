// Copyright (c) 2026 Lerian Studio Ltd.
// Use of this source code is governed by the Elastic License 2.0
// that can be found in the LICENSE file.

package main

import (
	"context"
	"fmt"
	"os"
	"path/filepath"
	"reflect"
	"slices"
	"strings"

	"github.com/LerianStudio/lib-br-validators/banking"
	brdocuments "github.com/LerianStudio/lib-br-validators/documents"
	"github.com/LerianStudio/lib-observability/v4/log"

	"github.com/LerianStudio/reporter/v2/pkg/reporter/binding"
	"github.com/LerianStudio/reporter/v2/pkg/reporter/contract"
	"github.com/LerianStudio/reporter/v2/pkg/reporter/extraction"
	"github.com/LerianStudio/reporter/v2/pkg/reporter/model"
	"github.com/LerianStudio/reporter/v2/pkg/reporter/pongo"
)

// The side of the catalog: the pipeline the homologation test of the Reporter steps
// through (contract, binding, derived reads, query stage, materialization, render,
// encoding), fed from the fixture instead of from the rows a scenario file holds.

func contains(list []any, v any) bool {
	for _, x := range list {
		if fmt.Sprint(x) == fmt.Sprint(v) {
			return true
		}
	}

	return false
}

// modeledOperators are the filter operators the fixture answers. Any other operator
// the Reporter's FilterCondition carries (gt, gte, lt, lte, between, startsWith,
// notStartsWith, or one added later) would select nothing here the way a source
// does, so a unit that sets one is refused instead of letting every row through.
var modeledOperators = map[string]bool{"eq": true, "in": true, "nin": true, "isNull": true, "notNull": true}

// setOperators names, by their wire name, the operators a condition sets. It reads
// the type, so an operator the Reporter adds is seen here without a change.
func setOperators(c model.FilterCondition) []string {
	var out []string

	v := reflect.ValueOf(c)
	t := v.Type()

	for i := 0; i < t.NumField(); i++ {
		name, _, _ := strings.Cut(t.Field(i).Tag.Get("json"), ",")
		if name == "" || name == "-" || v.Field(i).IsZero() {
			continue
		}

		out = append(out, name)
	}

	return out
}

// refuseUnmodeled fails for an operator the fixture does not answer; allowed is the
// subset of modeledOperators the field accepts.
func refuseUnmodeled(field string, c model.FilterCondition, allowed map[string]bool) error {
	for _, op := range setOperators(c) {
		if !allowed[op] {
			return fmt.Errorf("filter on %q uses the operator %q, which the fixture does not model", field, op)
		}
	}

	return nil
}

// checkFilters refuses a unit whose filters use an operator the fixture does not
// model, whether or not a row is there to meet it.
func checkFilters(filters map[string]model.FilterCondition) error {
	for field, c := range filters {
		allowed := modeledOperators
		if field == "related_parties.document" {
			allowed = map[string]bool{"in": true}
		}

		if err := refuseUnmodeled(field, c, allowed); err != nil {
			return err
		}
	}

	return nil
}

func match(r row, filters map[string]model.FilterCondition) (bool, error) {
	if err := checkFilters(filters); err != nil {
		return false, err
	}

	for field, c := range filters {
		v, has := r[field]
		if field == "related_parties.document" {
			docs, _ := r["_related_docs"].([]string)
			ok := false

			for _, want := range c.In {
				for _, d := range docs {
					if fmt.Sprint(want) == d {
						ok = true
					}
				}
			}

			if !ok {
				return false, nil
			}

			continue
		}

		if c.IsNull && has && v != nil {
			return false, nil
		}

		if c.NotNull && (!has || v == nil) {
			return false, nil
		}

		if len(c.Equals) > 0 && !contains(c.Equals, v) {
			return false, nil
		}

		if len(c.In) > 0 && !contains(c.In, v) {
			return false, nil
		}

		if len(c.NotIn) > 0 && contains(c.NotIn, v) {
			return false, nil
		}
	}

	return true, nil
}

func project(r row, columns []string) row {
	out := row{}
	for _, c := range columns {
		out[c] = r[c]
	}

	return out
}

// read answers one derived read from the fixture, as a source would: the filters
// of the unit select the rows (an operator the fixture does not model is an error), the columns it names are projected, and an expanded
// array yields one row per item with the item's columns prefixed.
func (s stores) read(unit extraction.Unit) ([]row, error) {
	if err := checkFilters(unit.Filters); err != nil {
		return nil, fmt.Errorf("%s: %w", unit.Query, err)
	}

	cols := append([]string{}, unit.Columns...)
	for _, c := range unit.Computes {
		cols = append(cols, c.As)
	}

	for _, j := range unit.Joins {
		for name := range j.Columns {
			cols = append(cols, name)
		}
	}

	rows := []row{}

	for _, r := range s[unit.DataSource+"."+unit.Table] {
		ok, err := match(r, unit.Filters)
		if err != nil {
			return nil, err
		}

		if !ok {
			continue
		}

		r, err = withComputes(r, unit.Computes)
		if err != nil {
			return nil, fmt.Errorf("%s: %w", unit.Query, err)
		}

		if unit.Expand != "" {
			items, _ := r["_"+unit.Expand].([]row)
			for _, item := range items {
				x := row{}
				for k, v := range r {
					x[k] = v
				}

				for k, v := range item {
					x[unit.Expand+"."+k] = v
				}

				rows = append(rows, project(x, cols))
			}

			continue
		}

		rows = append(rows, project(r, cols))
	}

	return rows, nil
}

// withComputes answers the row with the columns a read computes on it, as the source answers them: the value of the
// case column picks the answer, and the otherwise answers a value no case lists. A result the fixture does not model
// (a negation) or a refusal is an error, not a row without the column.
func withComputes(r row, computes []binding.Compute) (row, error) {
	if len(computes) == 0 {
		return r, nil
	}

	out := row{}
	for k, v := range r {
		out[k] = v
	}

	for _, c := range computes {
		result := c.Case.Otherwise

		for _, w := range c.Case.When {
			if fmt.Sprint(r[c.Case.Column]) == w.Equals {
				result = w.Result

				break
			}
		}

		switch {
		case result.Refuse:
			return nil, fmt.Errorf("computed column %s: the value %v of %s is not listed", c.As, r[c.Case.Column], c.Case.Column)
		case result.Negate != "":
			return nil, fmt.Errorf("computed column %s negates %s, which the fixture does not model", c.As, result.Negate)
		case result.Column != "":
			out[c.As] = r[result.Column]
		default:
			out[c.As] = result.Constant
		}
	}

	return out, nil
}

// catalogStores is the fixture as the catalog reads it. The CCS0004 of the catalog
// reads a view of the br-ccs that does not exist today, plugin_ccs.detail_scope_lookup
// (one row per attempt: kind, branch, the account in both spellings, the participant
// base, the period and the movement date). It is derived here from the views of
// today: the queried-party view gives branch and account, the header gives the
// kind and the period, the attempt view gives the movement date, and the
// participant base is the one the request names (`header.participant_cnpj_base`);
// a request that names none takes the one of the instrument the queried branch
// and account name, and the issuer's base when no instrument does.
func catalogStores(sc scenario) stores {
	out := stores{}
	for k, v := range sc.st {
		out[k] = v
	}

	// The catalog reads the CRM of the organization the request reads, as the CRM of today answers by the organization
	// in the path of its request.
	if _, ok := sc.st["plugin_crm.aliases"]; ok {
		out["plugin_crm.aliases"] = readAliases(sc)
	}

	headers := sc.st["plugin_ccs.detail_request_header"]
	queried := sc.st["plugin_ccs.detail_request_queried_party"]
	attempts := sc.st["plugin_ccs.detail_request_attempt"]

	if len(headers) == 1 && headers[0]["request_type"] == "by_account" && len(queried) == 1 && len(attempts) == 1 {
		out["plugin_ccs.detail_scope_lookup"] = table{deriveScopeLookup(readAliases(sc), headers[0], queried[0], attempts[0])}
	}

	return out
}

// deriveScopeLookup writes the lookup row as the adapter of the br-ccs reads an account: the search keys are
// banking.AccountLookupKeys of the lib-br-validators (the account glued, and with its check digit set apart), the
// instrument the queried account names is the one whose stored account is one of the keys, exactly, and whose
// branch is the queried branch (sameBranch), and the participant base is the one the request names or, when it names
// none, the root of that instrument's CNPJ (documents.CNPJ.Radical of the same lib). A participant document that is
// not a CNPJ has no root: the issuer's base stays, as when no instrument is named. The instruments are the ones the
// request reads (readAliases), never every organization's.
func deriveScopeLookup(aliases table, header, queried, attempt row) row {
	account, _ := queried["queried_account"].(string)
	branch, _ := queried["queried_branch"].(string)
	base, _ := header["issuer_cnpj_base"].(string)

	keys := banking.AccountLookupKeys(account)

	// The participant the request names is the one the answer is for (partOf of the br-ccs); only a request that
	// names none is answered for the instrument it finds or, with none, for the issuer.
	if named := asString(header["participant_cnpj_base"]); named != "" {
		base = named
	} else {
		for _, a := range aliases {
			if slices.Contains(keys, asString(a["banking_details.account"])) && sameBranch(asString(a["banking_details.branch"]), branch) {
				if root := brdocuments.CNPJ(asString(a["regulatory_fields.participant_document"])).Radical(); root != "" {
					base = root
				}

				break
			}
		}
	}

	return row{"attempt_id": queried["attempt_id"], "detail_request_id": queried["detail_request_id"], "kind": header["request_type"],
		"queried_branch": branch, "account_glued": keys[0], "account_hyphen": keys[len(keys)-1], "cnpj_base_part": base,
		"period_start": header["period_start"], "period_end": header["period_end"], "movement_date": attempt["movement_date"]}
}

// sameBranch is the branch half of the CRM lookup of the br-ccs (internal/integration/adapters/http/crm/client.go,
// sameBranch and canonicalBranch): the branches are compared in their canonical form, trimmed and, when numeric,
// without the leading zeros ("0001" is "1"), and an empty branch on either side never matches. The lib-br-validators
// has no branch comparison, and the module of this tool cannot import the internal package of the br-ccs; the
// side of today does not copy it, it runs the client itself (bridge/bridge.go.tmpl).
func sameBranch(stored, requested string) bool {
	a, b := canonicalBranch(stored), canonicalBranch(requested)

	return a != "" && b != "" && a == b
}

func canonicalBranch(branch string) string {
	branch = strings.TrimSpace(branch)
	if branch == "" || strings.Trim(branch, "0123456789") != "" {
		return branch
	}

	if trimmed := strings.TrimLeft(branch, "0"); trimmed != "" {
		return trimmed
	}

	return "0"
}

type catalogDoc struct {
	loaded *contract.Contract
	mapped *binding.Binding
	plan   *binding.Plan
	layout []byte
}

func loadCatalogDoc(catalog, doc, bindingFile string) (*catalogDoc, error) {
	dir := filepath.Join(catalog, "br", "bcb", "ccs", doc)

	raw, err := os.ReadFile(filepath.Join(dir, "contract.yaml"))
	if err != nil {
		return nil, err
	}

	loaded, err := contract.LoadDocument(raw, map[string][]byte{})
	if err != nil {
		return nil, fmt.Errorf("contract: %w", err)
	}

	layout, err := os.ReadFile(filepath.Join(dir, "template.tpl"))
	if err != nil {
		return nil, err
	}

	if err := contract.RefuseUndeclaredCuratedLayout(string(layout), loaded); err != nil {
		return nil, fmt.Errorf("layout: %w", err)
	}

	mapped, err := binding.LoadFile(filepath.Join(dir, bindingFile))
	if err != nil {
		return nil, fmt.Errorf("binding: %w", err)
	}

	plan, err := binding.Build(loaded, mapped)
	if err != nil {
		return nil, fmt.Errorf("plan: %w", err)
	}

	return &catalogDoc{loaded: loaded, mapped: mapped, plan: plan, layout: layout}, nil
}

// renderCatalog runs the pipeline for one document and returns the bytes the
// Reporter stores (UTF-16 big endian with a byte order mark), or the refusal.
func renderCatalog(catalog string, sc scenario, doc string) ([]byte, error) {
	return renderCatalogWith(catalog, sc, doc, "binding.example.yaml")
}

// capture, when set, receives the rows each query of the binding returned from the fixture: what a
// homologation scenario ships under queries/.
var capture map[string][]map[string]any

// renderCatalogWith is renderCatalog for one of the example bindings of the document.
func renderCatalogWith(catalog string, sc scenario, doc, bindingFile string) ([]byte, error) {
	cd, err := loadCatalogDoc(catalog, doc, bindingFile)
	if err != nil {
		return nil, err
	}

	st := catalogStores(sc)

	units, err := extraction.Derive(cd.plan, cd.mapped, sc.system, cd.loaded.RowSets(), extraction.BusinessDaysOf(cd.loaded.Calendar()))
	if err != nil {
		return nil, fmt.Errorf("derive: %w", err)
	}

	fetches := map[string]*binding.Fetch{}
	for i := range cd.plan.Fetch {
		fetches[cd.plan.Fetch[i].Query] = &cd.plan.Fetch[i]
	}

	rows := map[string][]map[string]any{}

	for _, unit := range units {
		bound := unit

		if len(unit.Upstream) > 0 {
			var read bool

			bound, read, err = extraction.BindUpstream(unit, fetches[unit.Query], rows)
			if err != nil {
				return nil, fmt.Errorf("bind %s: %w", unit.Query, err)
			}

			if !read {
				rows[unit.Query] = []map[string]any{}

				continue
			}
		}

		read, err := st.read(bound)
		if err != nil {
			return nil, err
		}

		rows[unit.Query] = read

		if capture != nil {
			capture[unit.Query] = read
		}
	}

	staged, err := extraction.RunQueryStage(cd.mapped, cd.plan, rows, nil, nil, func(*binding.Query, int) error { return nil })
	if err != nil {
		return nil, fmt.Errorf("query stage: %w", err)
	}

	sets, err := binding.MaterializeRows(cd.loaded, cd.plan, staged, binding.Inputs{Parameters: sc.system}, nil)
	if err != nil {
		return nil, fmt.Errorf("materialize: %w", err)
	}

	populator, err := contract.NewPopulator(cd.loaded)
	if err != nil {
		return nil, err
	}

	ctx, err := populator.RenderContext(contract.RenderContextInput{
		Rows:        sets,
		ParentMatch: binding.ParentMatch(cd.loaded, cd.plan),
		OpenGaps:    cd.plan.OpenGaps(),
		EngineRows:  true,
		Institution: &contract.DeclaringInstitution{Name: "Instituicao Exemplo", Identifier: "12345678000199"},
	})
	if err != nil {
		return nil, fmt.Errorf("render context: %w", err)
	}

	system, err := cd.loaded.TemplateParameters(sc.system)
	if err != nil {
		return nil, err
	}

	out, encoding, err := pongo.NewTemplateRenderer().RenderDocumentWithSystem(context.Background(), cd.layout, ctx, system, nil, log.NewNop())
	if err != nil {
		return nil, fmt.Errorf("render: %w", err)
	}

	return pongo.EncodeOutput(out, encoding, "txt")
}
