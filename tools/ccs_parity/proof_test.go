// Copyright (c) 2026 Lerian Studio Ltd.
// Use of this source code is governed by the Elastic License 2.0
// that can be found in the LICENSE file.

package main

import (
	"strings"
	"testing"
)

const manualFixture = "# Doc\n\n## Antes\n\n**Diferenca aprovada** (id: `fora-da-secao`)\n\n" +
	"## Diferenças para o `ccs0002.tpl` do br-ccs de hoje\n\nTexto que cita (id: `no-texto`) sem titulo.\n\n" +
	"**Diferença aprovada: a.** (id: `uma-aprovada`)\n\n- corpo\n\n" +
	"**Diferença de mecânica, sem mudança no arquivo: b.** (id: `uma-de-mecanica`)\n\n" +
	"- (id: `item-aprovado`) Diferença aprovada: c.\n\n" +
	"### Diferenças aprovadas como temporárias\n\n" +
	"**Diferença aprovada como temporária: t.** (id: `uma-temporaria`)\n\n" +
	"- (id: `item-temporario`) Diferença aprovada como temporária: u.\n\n" +
	"### Diferenças ainda não aprovadas\n\n" +
	"**Diferença ainda não aprovada: d.** (id: `uma-pendente`)\n\n" +
	"- (id: `item-pendente`) Diferença ainda não aprovada: e.\n\n" +
	"## Outra seção\n\n**Diferença aprovada: z.** (id: `depois-da-secao`)\n"

func TestManualDiffsReadsApprovedTemporaryAndPendingByHeading(t *testing.T) {
	got, err := parseManualDiffs(manualFixture, "ccs0002")
	if err != nil {
		t.Fatal(err)
	}

	want := map[string]approval{
		"uma-aprovada": approvedFinal, "uma-de-mecanica": approvedFinal, "item-aprovado": approvedFinal,
		"uma-temporaria": approvedTemporary, "item-temporario": approvedTemporary,
		"uma-pendente": notApproved, "item-pendente": notApproved,
	}
	if len(got) != len(want) {
		t.Fatalf("ids = %v, want %v", got, want)
	}

	for id, state := range want {
		if v, ok := got[id]; !ok || v != state {
			t.Errorf("id %s: state=%v present=%v, want state=%v", id, v, ok, state)
		}
	}
}

func TestManualDiffsRefusesAManualWithoutTheSection(t *testing.T) {
	if _, err := parseManualDiffs("# Doc\n\n## Outra\n", "ccs0002"); err == nil {
		t.Fatal("a manual without the section must be refused")
	}
}

func utf16be(s string) []byte {
	out := []byte{0xFE, 0xFF}
	for _, r := range s {
		out = append(out, byte(r>>8), byte(r))
	}

	return out
}

func TestDecodeRefusesWhatIsNotUTF16BigEndianWithBOM(t *testing.T) {
	if _, err := decodeUTF16(utf16be("<a/>\n")); err != nil {
		t.Fatal(err)
	}

	if _, err := decodeUTF16([]byte("<a/>")); err == nil {
		t.Fatal("UTF-8 without a BOM must be refused")
	}

	if _, err := decodeUTF16([]byte{0xFF, 0xFE, 0x3C, 0x00}); err == nil {
		t.Fatal("UTF-16 little endian must be refused")
	}
}

var manualIDs = map[string]approval{"aprovada": approvedFinal, "temporaria": approvedTemporary, "pendente": notApproved}

func judgeText(old, novo string, d []declared) verdict {
	return judge(side{Bytes: utf16be(old)}, side{Bytes: utf16be(novo)}, d, manualIDs)
}

func TestJudgeEqualFilesAreEqual(t *testing.T) {
	v := judgeText("<a>1</a>\n", "<a>1</a>\n", nil)
	if v.State != stateEqual || len(v.IDs) != 0 {
		t.Fatalf("got %+v", v)
	}
}

func TestJudgeAnUndeclaredDifferenceFails(t *testing.T) {
	v := judgeText("<a>1</a>\n", "<a>2</a>\n", nil)
	if v.State != stateFail || !strings.Contains(v.Diff, "-<a>1</a>") || !strings.Contains(v.Diff, "+<a>2</a>") {
		t.Fatalf("got %+v", v)
	}
}

func TestJudgeADeclaredApprovedDifferenceIsApproved(t *testing.T) {
	v := judgeText("<a>1</a>\n<b>1</b>\n", "<a>1</a>\n<b>2</b>\n", []declared{{ID: "aprovada", De: "<b>1</b>", Para: "<b>2</b>", N: 1}})
	if v.State != stateApproved || len(v.IDs) != 1 || v.IDs[0] != "aprovada" {
		t.Fatalf("got %+v", v)
	}
}

func TestJudgeADeclaredTemporaryDifferenceIsApprovedAsTemporary(t *testing.T) {
	v := judgeText("<b>1</b>\n", "<b>2</b>\n", []declared{{ID: "temporaria", De: "<b>1</b>", Para: "<b>2</b>", N: 1}})
	if v.State != stateTemporary || len(v.IDs) != 1 || v.IDs[0] != "temporaria" || len(v.Temporary) != 1 || v.Temporary[0] != "temporaria" {
		t.Fatalf("got %+v", v)
	}
}

func TestJudgeATemporaryRefusalOfTheNewSideIsApprovedAsTemporary(t *testing.T) {
	v := judge(side{Bytes: utf16be("<a/>\n")}, side{Refusal: "Field 'conta' is required, no 'conta'"},
		[]declared{{ID: "temporaria", Side: "novo", Message: "no 'conta'"}}, manualIDs)
	if v.State != stateTemporary || len(v.Temporary) != 1 {
		t.Fatalf("got %+v", v)
	}
}

func TestJudgeATemporaryNextToAPendingOneStaysPending(t *testing.T) {
	v := judgeText("<b>1</b>\n<c>1</c>\n", "<b>2</b>\n<c>2</c>\n", []declared{
		{ID: "temporaria", De: "<b>1</b>", Para: "<b>2</b>", N: 1}, {ID: "pendente", De: "<c>1</c>", Para: "<c>2</c>", N: 1}})
	if v.State != statePending || len(v.IDs) != 1 || v.IDs[0] != "pendente" || len(v.Approved) != 1 || v.Approved[0] != "temporaria" {
		t.Fatalf("got %+v", v)
	}
}

func TestJudgeATemporaryNextToAnApprovedOneIsTemporary(t *testing.T) {
	v := judgeText("<b>1</b>\n<c>1</c>\n", "<b>2</b>\n<c>2</c>\n", []declared{
		{ID: "temporaria", De: "<b>1</b>", Para: "<b>2</b>", N: 1}, {ID: "aprovada", De: "<c>1</c>", Para: "<c>2</c>", N: 1}})
	if v.State != stateTemporary || len(v.IDs) != 2 || len(v.Temporary) != 1 {
		t.Fatalf("got %+v", v)
	}
}

// The evidence line names each approved difference once: a temporary one is listed as temporary only, not also as
// approved.
func TestTheEvidenceLineListsATemporaryDifferenceOnce(t *testing.T) {
	v := verdict{State: statePending, IDs: []string{"pendente"}, Approved: []string{"aprovada", "temporaria"}, Temporary: []string{"temporaria"}}

	want := "pendente, (aprovadas: aprovada), (temporárias: temporaria)"
	if got := ids(v); got != want {
		t.Errorf("ids = %q, want %q", got, want)
	}

	only := verdict{State: statePending, IDs: []string{"pendente"}, Approved: []string{"temporaria"}, Temporary: []string{"temporaria"}}
	if got, want := ids(only), "pendente, (temporárias: temporaria)"; got != want {
		t.Errorf("ids = %q, want %q", got, want)
	}
}

// With one final approved difference and one temporary one, the verdict that rests on approved differences lists the
// temporary one once, as temporary; a verdict with only temporary ones lists them without the repetition.
func TestTheEvidenceLineListsATemporaryDifferenceOnceInAnApprovedVerdict(t *testing.T) {
	mixed := verdict{State: stateTemporary, IDs: []string{"final", "temporaria"}, Temporary: []string{"temporaria"}}
	if got, want := ids(mixed), "final, (temporárias: temporaria)"; got != want {
		t.Errorf("ids = %q, want %q", got, want)
	}

	only := verdict{State: stateTemporary, IDs: []string{"temporaria"}, Temporary: []string{"temporaria"}}
	if got, want := ids(only), "temporaria"; got != want {
		t.Errorf("ids = %q, want %q", got, want)
	}
}

func TestJudgeADeclaredPendingDifferenceDependsOnIt(t *testing.T) {
	v := judgeText("<b>1</b>\n", "<b>2</b>\n", []declared{{ID: "pendente", De: "<b>1</b>", Para: "<b>2</b>", N: 1}})
	if v.State != statePending || len(v.IDs) != 1 || v.IDs[0] != "pendente" {
		t.Fatalf("got %+v", v)
	}
}

func TestJudgeAnIdTheManualDoesNotListFails(t *testing.T) {
	v := judgeText("<b>1</b>\n", "<b>2</b>\n", []declared{{ID: "inexistente", De: "<b>1</b>", Para: "<b>2</b>", N: 1}})
	if v.State != stateFail || !strings.Contains(v.Why, "inexistente") {
		t.Fatalf("got %+v", v)
	}
}

func TestJudgeADeclaredDifferenceThatDoesNotOccurFails(t *testing.T) {
	v := judgeText("<b>1</b>\n", "<b>1</b>\n", []declared{{ID: "aprovada", De: "<c>1</c>", Para: "<c>2</c>", N: 1}})
	if v.State != stateFail || !strings.Contains(v.Why, "ocorre") {
		t.Fatalf("got %+v", v)
	}
}

func TestJudgeTheCountOfOccurrencesIsExact(t *testing.T) {
	v := judgeText("<b>1</b>\n<b>1</b>\n", "<b>2</b>\n<b>2</b>\n", []declared{{ID: "aprovada", De: "<b>1</b>", Para: "<b>2</b>", N: 1}})
	if v.State != stateFail {
		t.Fatalf("one declared occurrence of two must fail: %+v", v)
	}
}

func TestJudgeADeclaredRefusalOfTheOldSide(t *testing.T) {
	v := judge(side{Refusal: "no relationship in the requested period"}, side{Bytes: utf16be("<a/>\n")},
		[]declared{{ID: "pendente", Side: "antigo", Message: "no relationship"}}, manualIDs)
	if v.State != statePending || v.IDs[0] != "pendente" {
		t.Fatalf("got %+v", v)
	}
}

func TestJudgeARefusalNobodyDeclaredFails(t *testing.T) {
	v := judge(side{Refusal: "boom"}, side{Bytes: utf16be("<a/>\n")}, nil, manualIDs)
	if v.State != stateFail {
		t.Fatalf("got %+v", v)
	}
}

func TestJudgeADeclaredRefusalWithAnotherMessageFails(t *testing.T) {
	v := judge(side{Refusal: "boom"}, side{Bytes: utf16be("<a/>\n")},
		[]declared{{ID: "pendente", Side: "antigo", Message: "no relationship"}}, manualIDs)
	if v.State != stateFail {
		t.Fatalf("got %+v", v)
	}
}

func bothRefuse() []declared {
	return []declared{{Side: "ambos", Message: "opening date is not a date", MessageNovo: "not a date"}}
}

func TestJudgeTwoSidesThatBothRefuseAsDeclaredAreEqual(t *testing.T) {
	v := judge(side{Refusal: "the CRM client refuses an alias whose opening date is not a date"},
		side{Refusal: "the input is not a date"}, bothRefuse(), manualIDs)
	if v.State != stateEqualRefusal || len(v.IDs) != 0 {
		t.Fatalf("got %+v", v)
	}
}

func TestJudgeTwoRefusalsNobodyDeclaredFail(t *testing.T) {
	v := judge(side{Refusal: "boom"}, side{Refusal: "bang"}, nil, manualIDs)
	if v.State != stateFail || !strings.Contains(v.Why, "recusam") {
		t.Fatalf("got %+v", v)
	}
}

func TestJudgeTwoRefusalsWithAnotherMessageOnEitherSideFail(t *testing.T) {
	for name, pair := range map[string][2]string{
		"today says something else":   {"boom", "the input is not a date"},
		"catalog says something else": {"the CRM client refuses an alias whose opening date is not a date", "bang"},
	} {
		v := judge(side{Refusal: pair[0]}, side{Refusal: pair[1]}, bothRefuse(), manualIDs)
		if v.State != stateFail {
			t.Fatalf("%s: got %+v", name, v)
		}
	}
}

func TestJudgeARefusalOfBothSidesDeclaredWhenOnlyOneRefusesFails(t *testing.T) {
	v := judge(side{Bytes: utf16be("<a/>\n")}, side{Refusal: "the input is not a date"}, bothRefuse(), manualIDs)
	if v.State != stateFail {
		t.Fatalf("got %+v", v)
	}

	v = judge(side{Refusal: "the CRM client refuses an alias whose opening date is not a date"}, side{Bytes: utf16be("<a/>\n")}, bothRefuse(), manualIDs)
	if v.State != stateFail {
		t.Fatalf("got %+v", v)
	}
}

func TestJudgeAFileOnBothSidesWithARefusalDeclaredFails(t *testing.T) {
	v := judgeText("<a/>\n", "<a/>\n", bothRefuse())
	if v.State != stateFail {
		t.Fatalf("got %+v", v)
	}
}

func TestJudgeAByteOrderMarkMissingOnOneSideFails(t *testing.T) {
	v := judge(side{Bytes: utf16be("<a/>\n")}, side{Bytes: utf16be("<a/>\n")[2:]}, nil, manualIDs)
	if v.State != stateFail {
		t.Fatalf("got %+v", v)
	}
}

func TestJudgeAReorderDeclaredAndDoneIsApproved(t *testing.T) {
	old := "<R>\n  <B>\n    <x>1</x>\n  </B>\n  <B>\n    <x>2</x>\n  </B>\n  <B>\n    <x>3</x>\n  </B>\n</R>\n"
	novo := "<R>\n  <B>\n    <x>1</x>\n  </B>\n  <B>\n    <x>3</x>\n  </B>\n  <B>\n    <x>2</x>\n  </B>\n</R>\n"
	v := judgeText(old, novo, []declared{{ID: "aprovada", Tag: "B", Order: []int{0, 2, 1}}})
	if v.State != stateApproved {
		t.Fatalf("got %+v", v)
	}
}

func TestJudgeAReorderThatChangesNothingFails(t *testing.T) {
	text := "<R>\n  <B>\n    <x>1</x>\n  </B>\n  <B>\n    <x>2</x>\n  </B>\n</R>\n"
	v := judgeText(text, text, []declared{{ID: "aprovada", Tag: "B", Order: []int{0, 1}}})
	if v.State != stateFail || !strings.Contains(v.Why, "ocorre") {
		t.Fatalf("got %+v", v)
	}
}

func TestJudgeAReorderOfTheWrongNumberOfBlocksFails(t *testing.T) {
	text := "<R>\n  <B>\n    <x>1</x>\n  </B>\n  <B>\n    <x>2</x>\n  </B>\n</R>\n"
	v := judgeText(text, text, []declared{{ID: "aprovada", Tag: "B", Order: []int{1, 0, 2}}})
	if v.State != stateFail {
		t.Fatalf("got %+v", v)
	}
}

func TestJudgeAReorderThatIsNotAPermutationFails(t *testing.T) {
	text := "<R>\n  <B>\n    <x>1</x>\n  </B>\n  <B>\n    <x>2</x>\n  </B>\n</R>\n"
	v := judgeText(text, text, []declared{{ID: "aprovada", Tag: "B", Order: []int{1, 1}}})
	if v.State != stateFail {
		t.Fatalf("got %+v", v)
	}
}

func TestAnExpectedFileTheCatalogSideDoesNotReproduceFailsTheRun(t *testing.T) {
	sc := scenario{name: "x-cenario"}

	for match, wantFail := range map[string]bool{"sim": false, "—": false, "não": true} {
		r := result{sc: sc, doc: "ccs0002", verdict: verdict{State: stateEqual}, expectedMatch: match}

		got := r.failures()
		if (len(got) > 0) != wantFail {
			t.Fatalf("expectedMatch %q: failures = %v, want fail=%v", match, got, wantFail)
		}

		if wantFail && (!strings.Contains(got[0], "x-cenario") || !strings.Contains(got[0], "ccs0002") || !strings.Contains(got[0], "expected")) {
			t.Errorf("the reason must say which scenario × document drifted: %q", got[0])
		}
	}

	both := result{sc: sc, doc: "d", verdict: fail("diferem", ""), expectedMatch: "não"}
	if got := both.failures(); len(got) != 2 {
		t.Errorf("a FALHA verdict and a drifted expected are two reasons, got %v", got)
	}
}
