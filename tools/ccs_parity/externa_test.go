// Copyright (c) 2026 Lerian Studio Ltd.
// Use of this source code is governed by the Elastic License 2.0
// that can be found in the LICENSE file.

package main

import (
	"os"
	"path/filepath"
	"strings"
	"sync"
	"testing"

	"github.com/LerianStudio/reporter/v2/pkg/reporter/pongo"
)

var registerOnce sync.Once

func registerTags(t *testing.T) {
	t.Helper()

	var err error

	registerOnce.Do(func() { err = pongo.RegisterAll() })

	if err != nil {
		t.Fatal(err)
	}
}

// catalogRoot is the checkout this tool lives in, or the one CCS_PARITY_CATALOG names (a copy with a
// mutation, to see the tests fail).
func catalogRoot(t *testing.T) string {
	t.Helper()

	if other := os.Getenv("CCS_PARITY_CATALOG"); other != "" {
		return other
	}

	root, err := filepath.Abs(filepath.Join("..", ".."))
	if err != nil {
		t.Fatal(err)
	}

	return root
}

// renderExternalOrRefusal renders a scenario of the account base and answers the file, or the refusal of the
// generation.
func renderExternalOrRefusal(t *testing.T, name, doc string) (string, error) {
	t.Helper()
	registerTags(t)

	for _, sc := range append(externalScenarios(), externalAccountScenarios()...) {
		if sc.name != name {
			continue
		}

		raw, err := renderCatalogWith(catalogRoot(t), sc, doc, externalBinding)
		if err != nil {
			return "", err
		}

		text, err := decodeUTF16(raw)
		if err != nil {
			t.Fatal(err)
		}

		return text, nil
	}

	t.Fatalf("no scenario %s", name)

	return "", nil
}

func renderExternal(t *testing.T, name, doc string) string {
	t.Helper()

	text, err := renderExternalOrRefusal(t, name, doc)
	if err != nil {
		t.Fatalf("%s %s: %v", name, doc, err)
	}

	return text
}

// heldAccountRefusal is what the generation says when the request depends on a holder link that ended in the
// requested period and the answer would not carry it.
const heldAccountRefusal = "holder link that ended in the requested period"

func requireRefusal(t *testing.T, name, doc string) {
	t.Helper()

	out, err := renderExternalOrRefusal(t, name, doc)
	if err == nil || !strings.Contains(err.Error(), heldAccountRefusal) {
		t.Errorf("%s %s: the generation must be refused (%q), got err=%v and the file\n%s", name, doc, heldAccountRefusal, err, out)
	}
}

var bdvTag = map[string]string{"ccs0002": "<Grupo_CCS0002_BDV>", "accs005": "<Grupo_CCS0005_BDV>"}

func TestTheSameInstrumentInTheMidazAndTheAccountBaseIsOneAccount(t *testing.T) {
	for doc, tag := range bdvTag {
		out := renderExternal(t, "ea-mesma-conta-nas-duas-fontes", doc)
		if got := strings.Count(out, tag); got != 1 {
			t.Errorf("%s: %d BDVs, want 1 (the same id in the two sources is one account)\n%s", doc, got, out)
		}
	}
}

// The identity of the account is the id of the instrument, and the union joins nothing else: the same branch and the same
// number under two ids are two accounts, which is why a source beside the Midaz has to expose a stable id and an account
// has to live in one base only.
func TestTheSameBranchAndNumberUnderTwoIdsOfTwoSourcesAreTwoAccounts(t *testing.T) {
	for doc, tag := range bdvTag {
		out := renderExternal(t, "eaa-mesma-conta-com-ids-diferentes-nas-duas-fontes", doc)
		if got := strings.Count(out, tag); got != 2 {
			t.Errorf("%s: %d BDVs, want 2 (two ids are two accounts)\n%s", doc, got, out)
		}
	}
}

func TestTheSameNumberInTwoBranchesOfTwoSourcesIsTwoAccounts(t *testing.T) {
	for doc, tag := range bdvTag {
		out := renderExternal(t, "eb-mesmo-numero-em-agencias-diferentes-nas-duas-fontes", doc)
		if got := strings.Count(out, tag); got != 2 || !strings.Contains(out, "<AgIF>0001</AgIF>") || !strings.Contains(out, "<AgIF>0002</AgIF>") {
			t.Errorf("%s: %d BDVs, want 2 (one per branch)\n%s", doc, got, out)
		}
	}
}

func TestAPaymentAccountWithNoBranchAndTheSameIdInBothSourcesIsOneAccountAndTheMarkerIsNotPrinted(t *testing.T) {
	for doc, tag := range bdvTag {
		out := renderExternal(t, "ec-conta-de-pagamento-sem-agencia-nas-duas-fontes", doc)
		if got := strings.Count(out, tag); got != 1 || strings.Contains(out, "<AgIF>") {
			t.Errorf("%s: %d BDVs and an AgIF in the file, want 1 BDV and none\n%s", doc, got, out)
		}
	}
}

func TestTheSameNumberWithABranchInOneSourceAndNoneInTheOtherAreTwoAccounts(t *testing.T) {
	for doc, tag := range bdvTag {
		out := renderExternal(t, "ed-mesma-conta-com-agencia-numa-fonte-e-sem-na-outra", doc)
		if got := strings.Count(out, tag); got != 2 || strings.Contains(out, "<AgIF>-</AgIF>") {
			t.Errorf("%s: %d BDVs, want 2 and no marker in the file\n%s", doc, got, out)
		}
	}
}

func TestAPartOfTheAccountBaseLinksToTheAccountOfItsOwnId(t *testing.T) {
	for doc := range bdvTag {
		out := renderExternal(t, "ee-parte-da-base-externa-em-conta-de-mesmo-numero", doc)

		first, second, found := strings.Cut(out, "<AgIF>0002</AgIF>")
		if !found {
			t.Fatalf("%s: no BDV of the branch 0002\n%s", doc, out)
		}

		if strings.Contains(first, "Pedro Lima") || !strings.Contains(second, "Pedro Lima") {
			t.Errorf("%s: the representative must sit in the account of the branch 0002 only\n%s", doc, out)
		}
	}
}

// The party of the account base joins the account of its own source. An id of the account base that is the same string
// as the `_id` of an alias of the Midaz (a partial migration that kept the id, or two spaces of ids that meet) must not
// make the people of the account base linked people of the Midaz account: their documents and names would reach the
// answer of an account they are not linked to.
func TestAPartOfTheAccountBaseWithTheIdOfAMidazInstrumentIsNotLinkedToTheMidazAccount(t *testing.T) {
	for doc, tag := range bdvTag {
		out, err := renderExternalOrRefusal(t, "fw-parte-da-base-externa-em-conta-com-o-id-de-um-alias-do-midaz", doc)
		if err != nil {
			t.Fatalf("%s: the generation must not be refused, got %v", doc, err)
		}

		if got := strings.Count(out, tag); got != 1 {
			t.Errorf("%s: %d BDVs, want 1 (the account of Maria in the Midaz)\n%s", doc, got, out)
		}

		if strings.Contains(out, "Joao Souza") || strings.Contains(out, docJoao) {
			t.Errorf("%s: a party of the account base came out linked to the account of the Midaz that has its id\n%s", doc, out)
		}
	}
}

// sameAccountRefusal is what the generation says when a party or a holder link of one source has the id, the branch and
// the number of an account that stayed with the other source: the same account is in both bases.
const sameAccountRefusal = "the same account appears in both account bases"

func requireSameAccountRefusal(t *testing.T, name, doc string) {
	t.Helper()

	out, err := renderExternalOrRefusal(t, name, doc)
	if err == nil || !strings.Contains(err.Error(), sameAccountRefusal) {
		t.Errorf("%s %s: the generation must be refused (%q), got err=%v and the file\n%s", name, doc, sameAccountRefusal, err, out)
	}
}

// The premise is that an account lives in one base only. With the same id in both sources the consolidation makes the
// account one, the Midaz one, and the parties the account base has for that id would be left out of the answer in
// silence when they fall in the requested period, the consulted person is not under injunction and the BDV of the account
// is in the answer: a real link of the same account that no BDV carries. The generation is refused instead.
func TestTheSameInstrumentInBothSourcesWithAPartyOnlyInTheAccountBaseIsRefused(t *testing.T) {
	for doc := range bdvTag {
		requireSameAccountRefusal(t, "fx-mesma-conta-nas-duas-fontes-com-parte-so-na-base-externa", doc)
	}
}

// The same id in both sources with the parties on both sides is refused as well: the parties of the account base are
// not the parties of the first source, and the answer could carry only one of them.
func TestTheSameInstrumentInBothSourcesWithAPartyInEachIsRefused(t *testing.T) {
	for doc := range bdvTag {
		requireSameAccountRefusal(t, "hd-mesma-conta-nas-duas-fontes-com-parte-em-cada-uma", doc)
	}
}

// A holder link that ended, of an account of the account base whose id is the one of an alias of the Midaz but whose
// branch and number are other, is a link of its own source's account. The Midaz answer is not refused for it.
func TestAHolderLinkEndedInTheAccountBaseIsNotOfTheMidazAccountThatHasItsId(t *testing.T) {
	for doc, tag := range bdvTag {
		out, err := renderExternalOrRefusal(t, "ha-titular-encerrado-da-base-externa-em-conta-com-o-id-de-um-alias-do-midaz", doc)
		if err != nil {
			t.Fatalf("%s: the generation must not be refused, got %v", doc, err)
		}

		if got := strings.Count(out, tag); got != 1 || !strings.Contains(out, "<AgIF>0001</AgIF>") || strings.Contains(out, "Pedro Lima") {
			t.Errorf("%s: %d BDVs, want the one account of Maria in the Midaz, branch 0001, and nobody else\n%s", doc, got, out)
		}
	}
}

// With the branch and the number of the Midaz account too, the holder link that ended is of the same account in both
// bases, and the generation is refused.
func TestAHolderLinkEndedInTheAccountBaseOnTheSameAccountOfTheMidazIsRefused(t *testing.T) {
	for doc := range bdvTag {
		requireSameAccountRefusal(t, "hb-titular-encerrado-da-base-externa-na-mesma-conta-do-midaz", doc)
	}
}

// The branch and the number are compared as the sources wrote them: a payment account with no branch (the marker on both
// sides) and an account with no number (empty on both sides) are the same account in both bases as well.
func TestTheSameAccountWithNoBranchOrNoNumberInBothBasesIsRefused(t *testing.T) {
	for _, name := range []string{
		"hg-titular-encerrado-da-base-externa-em-conta-de-pagamento-do-midaz-sem-agencia",
		"hh-titular-encerrado-da-base-externa-em-conta-sem-numero-do-midaz",
	} {
		for doc := range bdvTag {
			requireSameAccountRefusal(t, name, doc)
		}
	}
}

// The refusal of the same account in both bases is for a row of the other source that would come out of the answer. A
// holder link of the account base that ended before the period, or a party of it that ended before the period, is never
// printed, so the answer comes out as it did before the refusal existed: the one account of the Midaz, and nobody else.
func TestARowOfTheOtherSourceOutsideThePeriodDoesNotRefuseTheSameAccountInBothBases(t *testing.T) {
	for _, name := range []string{
		"hi-titular-encerrado-fora-do-periodo-na-mesma-conta-das-duas-bases",
		"hk-parte-encerrada-antes-do-periodo-so-na-base-externa-da-mesma-conta",
	} {
		for doc, tag := range bdvTag {
			out, err := renderExternalOrRefusal(t, name, doc)
			if err != nil {
				t.Fatalf("%s %s: the generation must not be refused, got %v", name, doc, err)
			}

			if got := strings.Count(out, tag); got != 1 || !strings.Contains(out, "<AgIF>0001</AgIF>") || strings.Contains(out, "Pedro Lima") {
				t.Errorf("%s %s: %d BDVs, want the one account of Maria, branch 0001, and nobody else\n%s", name, doc, got, out)
			}
		}
	}
}

// Under injunction the answer carries only the 01, whatever the other source has for the account.
func TestAPartOfTheOtherSourceDoesNotRefuseTheSameAccountWhenTheConsultedPersonIsUnderInjunction(t *testing.T) {
	for doc := range bdvTag {
		out, err := renderExternalOrRefusal(t, "hj-parte-so-na-base-externa-da-mesma-conta-com-a-pessoa-consultada-sob-liminar", doc)
		if err != nil {
			t.Fatalf("%s: the generation must not be refused, got %v", doc, err)
		}

		if !strings.Contains(out, "<SitInfDettPessoa>01</SitInfDettPessoa>") || strings.Contains(out, "Pedro Lima") || strings.Contains(out, "Maria Silva") {
			t.Errorf("%s: want SitInfDettPessoa 01 and nobody named\n%s", doc, out)
		}
	}
}

// The account is in the answer only when its BDV is printed: the account of the Midaz that closed before the period has
// none, and nothing of the other source for it would come out of the answer, which is 02.
func TestAPartOfTheOtherSourceDoesNotRefuseTheSameAccountWhenTheBDVOfTheAccountIsNotPrinted(t *testing.T) {
	for doc, tag := range bdvTag {
		out, err := renderExternalOrRefusal(t, "hl-parte-so-na-base-externa-de-conta-do-midaz-encerrada-antes-do-periodo", doc)
		if err != nil {
			t.Fatalf("%s: the generation must not be refused, got %v", doc, err)
		}

		if got := strings.Count(out, tag); got != 1 || !strings.Contains(out, "<SitInfDettPessoa>02</SitInfDettPessoa>") || strings.Contains(out, "Pedro Lima") {
			t.Errorf("%s: want the one group of SitInfDettPessoa 02 and nobody named\n%s", doc, out)
		}
	}
}

// A party row of the account base that belongs to the consulted person makes her BDV come out as soon as it is read, so
// the refusal does not wait for the BDV of the Midaz copy to come out: dropped, the answer would be 02 for a person who
// has a link in the requested period.
func TestThePartOfTheConsultedPersonOnlyInTheAccountBaseRefusesTheSameAccountInBothBases(t *testing.T) {
	for doc := range bdvTag {
		requireSameAccountRefusal(t, "hm-parte-da-pessoa-consultada-so-na-base-externa-com-a-do-midaz-fora-do-periodo", doc)
	}
}

// With no row of the consulted person in the Midaz copy the account is read only through the account base: there is no
// copy of the account in the other source to drop her row, and her link comes out of the answer.
func TestThePartOfTheConsultedPersonWithNoRowInTheMidazCopyIsAnsweredFromTheAccountBase(t *testing.T) {
	for doc, tag := range bdvTag {
		out, err := renderExternalOrRefusal(t, "hn-parte-da-pessoa-consultada-so-na-base-externa-e-sem-vinculo-no-midaz", doc)
		if err != nil {
			t.Fatalf("%s: the generation must not be refused, got %v", doc, err)
		}

		if got := strings.Count(out, tag); got != 1 || !strings.Contains(out, "<TpVincBDV>3</TpVincBDV>") || !strings.Contains(out, "Pedro Lima") {
			t.Errorf("%s: want one BDV with the link of Pedro (TpVincBDV 3)\n%s", doc, out)
		}
	}
}

// The same row of the consulted person that ended before the period is never printed, and the answer is 02 as before.
func TestThePartOfTheConsultedPersonOutsideThePeriodDoesNotRefuseTheSameAccountInBothBases(t *testing.T) {
	for doc, tag := range bdvTag {
		out, err := renderExternalOrRefusal(t, "ho-parte-da-pessoa-consultada-encerrada-antes-do-periodo-so-na-base-externa-da-mesma-conta", doc)
		if err != nil {
			t.Fatalf("%s: the generation must not be refused, got %v", doc, err)
		}

		if got := strings.Count(out, tag); got != 1 || !strings.Contains(out, "<SitInfDettPessoa>02</SitInfDettPessoa>") || strings.Contains(out, "Pedro Lima") {
			t.Errorf("%s: want the one group of SitInfDettPessoa 02 and nobody named\n%s", doc, out)
		}
	}
}

// The refusal of the same account in both bases is for a row that would come out of the answer, and what comes out is decided
// by the Midaz copy of the account. With the consulted person as a party of the copy the BDV carries her link and the holder
// only, so a third party that only the account base has is not printed and does not refuse: the answer is the one of the
// control, the same account with no third party. (The same third party with the consulted person as the holder refuses:
// `fx-`, in TestTheSameInstrumentInBothSourcesWithAPartyOnlyInTheAccountBaseIsRefused; her own row of the account base
// with the copy of the Midaz that does not have her in the period refuses as well: `hm-`.)
func TestAThirdPartyOnlyInTheAccountBaseDoesNotRefuseWhenTheConsultedPersonIsAPartyOfTheMidazCopy(t *testing.T) {
	for doc, tag := range bdvTag {
		control := renderExternal(t, "ht-pessoa-consultada-parte-da-copia-do-midaz-sem-terceiro-na-base-externa", doc)

		if got := strings.Count(control, tag); got != 1 || !strings.Contains(control, "<TpVincBDV>3</TpVincBDV>") || !strings.Contains(control, "Maria Silva") || strings.Contains(control, "Pedro Lima") {
			t.Fatalf("%s: the control must be one BDV with the link of Joao (TpVincBDV 3) and Maria as the linked holder\n%s", doc, control)
		}

		out, err := renderExternalOrRefusal(t, "hs-pessoa-consultada-parte-da-copia-do-midaz-e-terceiro-so-na-base-externa", doc)
		if err != nil {
			t.Fatalf("%s: the generation must not be refused (Pedro is never printed), got %v", doc, err)
		}

		if out != control {
			t.Errorf("%s: the answer must be the one of the control, with no Pedro\n--- control\n%s\n--- got\n%s", doc, control, out)
		}
	}
}

// With the consulted person as the holder of the Midaz copy and the BDV of the copy printed, the Grupo Vinculado leaves the
// holder out, so a row of the other source that is the holder's own is never printed: no refusal for it, and the answer is the
// one without the row (`ea-`). With the BDV of the copy not printed the row is refused: the next test.
func TestTheHoldersOwnRowOnlyInTheAccountBaseDoesNotRefuseWhenTheConsultedPersonIsTheHolderOfTheMidazCopy(t *testing.T) {
	for doc, tag := range bdvTag {
		control := renderExternal(t, "ea-mesma-conta-nas-duas-fontes", doc)

		out, err := renderExternalOrRefusal(t, "hu-linha-do-titular-consultado-so-na-base-externa-de-conta-cujo-titular-e-ele", doc)
		if err != nil {
			t.Fatalf("%s: the generation must not be refused (the row of the holder is never printed), got %v", doc, err)
		}

		if got := strings.Count(out, tag); got != 1 || out != control {
			t.Errorf("%s: %d BDVs, want the answer of ea- (one BDV, Maria once as the holder)\n--- control\n%s\n--- got\n%s", doc, got, control, out)
		}
	}
}

// The holder's own row is dropped only when it is not the answer's: with the BDV of the Midaz copy not printed (the holder
// link of the copy is outside the period) nothing comes out for the consulted holder from the copy, and her own row of the
// account base is the link of hers in the period that the answer would leave out, saying 02. The generation is refused. The
// control is the same account with no row of hers besides the holder link: no refusal, and the answer is 02.
func TestTheHoldersOwnRowOnlyInTheAccountBaseRefusesWhenTheBDVOfTheMidazCopyIsNotPrinted(t *testing.T) {
	for doc, tag := range bdvTag {
		control, err := renderExternalOrRefusal(t, "hw-titular-consultado-com-a-conta-do-midaz-fora-do-periodo-sem-linha-propria-na-base-externa", doc)
		if err != nil {
			t.Fatalf("%s: the control must not be refused, got %v", doc, err)
		}

		if got := strings.Count(control, tag); got != 1 || !strings.Contains(control, "<SitInfDettPessoa>02</SitInfDettPessoa>") || strings.Contains(control, "Maria Silva") {
			t.Fatalf("%s: the control must be the one group of SitInfDettPessoa 02 and nobody named\n%s", doc, control)
		}

		requireSameAccountRefusal(t, "hv-linha-do-titular-consultado-so-na-base-externa-com-a-conta-do-midaz-fora-do-periodo", doc)
	}
}

// The account base declares its branch and its number as NUMERIC columns, which arrive as text without the zeros to the left
// (`0001` arrives as `1`) and with the places of the scale (`1.00`), while the Midaz writes them as free text. The consolidation
// of `contas` compares two values as numbers when both read as numbers, so those spellings are one account there, and the
// refusal of the same account in both bases judges it the same way: a row of the account base that the copy of the Midaz would
// drop refuses whichever way the two sources spell the branch and the number. Every cell is the one of a neighbour (`fx-`,
// `hb-`, `hm-`, `hv-`) with the spelling changed.
func TestTheSameAccountSpelledAsTheNumericColumnsDeliverItIsRefused(t *testing.T) {
	for _, name := range []string{
		"ia-parte-so-na-base-externa-com-a-agencia-escrita-sem-zeros",
		"ib-parte-so-na-base-externa-com-o-numero-escrito-sem-zero-a-esquerda",
		"ic-parte-so-na-base-externa-com-agencia-e-numero-escritos-sem-zeros",
		"id-parte-so-na-base-externa-com-o-numero-escrito-com-casas-decimais",
		"ie-parte-so-na-base-externa-com-o-numero-zero-escrito-de-outro-jeito",
		"ip-parte-so-na-base-externa-com-a-agencia-do-midaz-cercada-de-tabulacao",
		"if-titular-encerrado-da-base-externa-com-a-agencia-escrita-sem-zeros",
		"ig-parte-da-pessoa-consultada-so-na-base-externa-com-a-agencia-escrita-sem-zeros",
		"ih-linha-do-titular-consultado-so-na-base-externa-com-a-conta-do-midaz-fora-do-periodo-e-o-numero-sem-zero",
	} {
		for doc := range bdvTag {
			requireSameAccountRefusal(t, name, doc)
		}
	}
}

// With the same spellings an account that differs in the branch or in the number is another account: the id of the instrument
// of the account base is the same text as the one of an alias of the Midaz, no holder link of the account base is read, and
// nothing of it is linked to the Midaz account. The generation is not refused and the answer is the one BDV of the Midaz.
func TestAnotherAccountSpelledAsTheNumericColumnsDeliverItIsNotRefused(t *testing.T) {
	for _, name := range []string{
		"ii-outra-conta-da-base-externa-com-o-id-de-um-alias-do-midaz-escrita-sem-zeros",
		"ij-outra-conta-da-base-externa-com-a-agencia-so-diferente",
		"ik-outra-conta-da-base-externa-com-o-numero-so-diferente",
		"il-outra-conta-da-base-externa-com-o-numero-com-hifen-so-diferente",
		"im-outra-conta-da-base-externa-com-a-agencia-com-casas-decimais-diferentes",
		"in-outra-conta-da-base-externa-sem-agencia-no-midaz-e-numero-zero",
	} {
		for doc, tag := range bdvTag {
			out, err := renderExternalOrRefusal(t, name, doc)
			if err != nil {
				t.Errorf("%s %s: the generation must not be refused, got %v", name, doc, err)

				continue
			}

			if got := strings.Count(out, tag); got != 1 {
				t.Errorf("%s %s: %d BDVs, want 1 (the account of Maria in the Midaz)\n%s", name, doc, got, out)
			}

			if strings.Contains(out, "Joao Souza") || strings.Contains(out, docJoao) {
				t.Errorf("%s %s: a party of the account base came out linked to the account of the Midaz that has its id\n%s", name, doc, out)
			}
		}
	}
}

// The hyphen does not read as a number: `12345-6` and `123456` are two different values for the consolidation, and with the
// holder of the account base read the two rows of `contas` meet on the id and the consolidation refuses before the template
// runs (as `he-` does for two different numbers), so the same account spelled with the hyphen of one source only never reaches
// the refusal of the same account.
func TestTheSameNumberWithAndWithoutTheHyphenIsRefusedByTheConsolidation(t *testing.T) {
	for doc := range bdvTag {
		out, err := renderExternalOrRefusal(t, "io-conta-da-base-externa-com-o-id-de-um-alias-do-midaz-e-numero-escrito-sem-hifen", doc)
		if err == nil || !strings.Contains(err.Error(), "RPT-0143") || !strings.Contains(err.Error(), "consolidation.conta must be the same in every source") {
			t.Errorf("%s: the consolidation must refuse (RPT-0143, consolidation.conta), got err=%v and the file\n%s", doc, err, out)
		}
	}
}

// What the union does when two different accounts have the same id and the account base holder is read: the rows of
// `contas` of the two sources meet on the id, and the consolidation refuses whichever of the branch, the number and the
// holder differs. That is the engine, before any template runs, and it is the same refusal whichever document asks.
func TestTwoDifferentAccountsWithTheSameIdAndTheAccountBaseHolderReadAreRefusedByTheConsolidation(t *testing.T) {
	cases := map[string]string{
		"hc-conta-da-base-externa-com-o-id-de-um-alias-do-midaz-e-agencia-diferente": "consolidation.agencia must be the same in every source",
		"he-conta-da-base-externa-com-o-id-de-um-alias-do-midaz-e-numero-diferente":  "consolidation.conta must be the same in every source",
		"hf-conta-da-base-externa-com-o-id-de-um-alias-do-midaz-e-titular-diferente": "consolidation.titularDocumento must be the same in every source",
	}

	for name, want := range cases {
		for doc := range bdvTag {
			out, err := renderExternalOrRefusal(t, name, doc)
			if err == nil || !strings.Contains(err.Error(), "RPT-0143") || !strings.Contains(err.Error(), want) {
				t.Errorf("%s %s: the consolidation must refuse (RPT-0143, %q), got err=%v and the file\n%s", name, doc, want, err, out)
			}
		}
	}
}

// An account with no number is a line like any other with the account base beside the Midaz, whichever source holds it:
// the id of the instrument identifies it, and the number is not in the key.
func TestAnAccountWithNoNumberIsAnsweredWithTheTwoSources(t *testing.T) {
	for _, name := range []string{"ef-conta-sem-numero-no-midaz-com-a-base-externa", "eg-conta-sem-numero-na-base-externa"} {
		for doc, tag := range bdvTag {
			out := renderExternal(t, name, doc)
			if got := strings.Count(out, tag); got != 2 || strings.Count(out, "<TpBDV>4</TpBDV>") != 1 || strings.Count(out, "<CtCli>") != 1 {
				t.Errorf("%s %s: %d BDVs, want 2, one of them of TpBDV 4 with no CtCli\n%s", name, doc, got, out)
			}
		}
	}
}

func TestAConsultedPersonWhoWasHolderOnlyByALinkEndedInThePeriodIsRefused(t *testing.T) {
	for doc := range bdvTag {
		requireRefusal(t, "eh-ex-titular-por-vinculo-encerrado-no-periodo", doc)
	}
}

func TestAHolderLinkEndedBeforeThePeriodDoesNotRefuseAndTheAnswerIsAsBefore(t *testing.T) {
	for doc, tag := range bdvTag {
		out := renderExternal(t, "ei-ex-titular-por-vinculo-encerrado-antes-do-periodo", doc)
		if got := strings.Count(out, tag); got != 1 || !strings.Contains(out, "<AgIF>0001</AgIF>") || strings.Contains(out, "<AgIF>0003</AgIF>") {
			t.Errorf("%s: %d BDVs, want only the Midaz deposit of the branch 0001\n%s", doc, got, out)
		}
	}
}

func TestACurrentHolderInTheAccountBaseIsAnsweredAsBefore(t *testing.T) {
	for doc, tag := range bdvTag {
		out := renderExternal(t, "ej-titular-vigente-na-base-externa", doc)
		if got := strings.Count(out, tag); got != 1 || !strings.Contains(out, "<AgIF>0003</AgIF>") || !strings.Contains(out, "<TpVincBDV>1</TpVincBDV>") {
			t.Errorf("%s: %d BDVs, want the one account of the branch 0003 with Maria as holder\n%s", doc, got, out)
		}
	}
}

func TestAHolderLinkEndedInThePeriodThatTheAccountAnswersIsNotRefused(t *testing.T) {
	for doc, tag := range bdvTag {
		out := renderExternal(t, "ep-ex-titular-que-a-conta-responde-por-outro-vinculo", doc)
		if got := strings.Count(out, tag); got != 1 || !strings.Contains(out, "<TpVincBDV>1</TpVincBDV>") ||
			!strings.Contains(out, "<DtIni>2026-02-01</DtIni>") || !strings.Contains(out, "<DtFim>2026-06-30</DtFim>") {
			t.Errorf("%s: %d BDVs, want the account of the branch 0003 answered with Maria as holder from 2026-02-01 to 2026-06-30\n%s", doc, got, out)
		}
	}
}

func TestAConsultedPersonUnderInjunctionIsAnsweredEvenWithAHolderLinkEndedInThePeriod(t *testing.T) {
	for doc := range bdvTag {
		out := renderExternal(t, "ek-ex-titular-sob-liminar-por-vinculo-encerrado-no-periodo", doc)
		if !strings.Contains(out, "<SitInfDettPessoa>01</SitInfDettPessoa>") {
			t.Errorf("%s: want SitInfDettPessoa 01, the person is under injunction\n%s", doc, out)
		}
	}
}

func TestAnAccountThatChangedHolderIsRefusedForAPeriodThatHadTheEarlierHolder(t *testing.T) {
	requireRefusal(t, "el-conta-trocou-de-titular-pedido-do-periodo-antigo", "ccs0004")
}

func TestAnAccountWhoseCurrentHolderStartsAfterTheReferenceIsRefusedWhenTheEarlierHolderHadTheLinkInThePeriod(t *testing.T) {
	requireRefusal(t, "eo-conta-trocou-de-titular-o-vigente-comeca-depois-da-referencia-com-representante", "ccs0004")
}

func TestAnAccountThatChangedHolderIsAnsweredAsBeforeForACurrentPeriod(t *testing.T) {
	out := renderExternal(t, "em-conta-trocou-de-titular-pedido-do-periodo-atual", "ccs0004")
	if !strings.Contains(out, "<SitCt>1</SitCt>") || !strings.Contains(out, "<NomPessoa>Joao Souza</NomPessoa>") || strings.Contains(out, "Maria Silva") {
		t.Errorf("want SitCt 1 with Joao as the only holder\n%s", out)
	}
}

func TestTheOnlyEndedHolderOfAnAccountWithNoSuccessorIsStillAnswered(t *testing.T) {
	out := renderExternal(t, "en-conta-sem-titular-vigente-pedido-do-periodo-antigo", "ccs0004")
	if !strings.Contains(out, "<SitCt>1</SitCt>") || !strings.Contains(out, "<NomPessoa>Maria Silva</NomPessoa>") || !strings.Contains(out, "<DtFimVinc>2024-08-31</DtFimVinc>") {
		t.Errorf("want SitCt 1 with Maria and the end of her link\n%s", out)
	}
}

// The id of the link is the key of a party, so a party with no document is a line like any other with the account base
// beside the Midaz: it refuses the generation only when it would reach the file, in the period, as the Midaz does.
func TestAPartyWithNoDocumentIsALineAndRefusesOnlyWhenItWouldReachTheFile(t *testing.T) {
	for doc := range bdvTag {
		out := renderExternal(t, "eq-parte-sem-documento-fora-do-periodo-na-base-externa", doc)
		if strings.Contains(out, "Sem Documento") || !strings.Contains(out, "Pedro Lima") {
			t.Errorf("%s: want the party with no document, out of the period, left out of the file and Pedro in it\n%s", doc, out)
		}

		out, err := renderExternalOrRefusal(t, "er-duas-partes-sem-documento-uma-no-periodo-na-base-externa", doc)
		if err == nil || !strings.Contains(err.Error(), "linked person without a document in the requested period") {
			t.Errorf("%s: the second party, open in the period, would go with no document: want that refusal, got err=%v and the file\n%s", doc, err, out)
		}
	}
}

// The documents of the account base reach the template canonical like the Midaz's (`normalize` is the contract's, and
// it holds whichever source the row came from): a person under injunction that the base wrote in lower case is found.
func TestAPersonUnderInjunctionWrittenInLowerCaseByTheAccountBaseIsFound(t *testing.T) {
	for doc := range bdvTag {
		out := renderExternal(t, "es-parte-sob-liminar-em-minusculas-na-base-externa", doc)
		if !strings.Contains(out, "<SitInfDettVincd>01</SitInfDettVincd>") || strings.Contains(out, "Empresa Alfa") || strings.Contains(strings.ToLower(out), "12abc34501de35") {
			t.Errorf("%s: want the party under injunction as SitInfDettVincd 01, with no name nor document\n%s", doc, out)
		}
	}

	out := renderExternal(t, "et-conta-parte-sob-liminar-em-minusculas-na-base-externa", "ccs0004")
	if !strings.Contains(out, "<NomPessoa>Maria Silva</NomPessoa>") || strings.Contains(out, "Empresa Alfa") || strings.Contains(strings.ToLower(out), "12abc34501de35") {
		t.Errorf("ccs0004: want only the holder, the party under injunction omitted\n%s", out)
	}
}

// A person who reaches an account as a party, when the account changed holder, is answered without the holder of the
// period unless the generation is refused (the holder of the era ended in the period, and `contas` keeps the current one).
func TestAPartyOfAnAccountThatChangedHolderInThePeriodIsRefused(t *testing.T) {
	for _, name := range []string{"eu-parte-em-conta-que-trocou-de-titular-no-periodo", "ev-parte-em-conta-cujo-titular-anterior-estava-no-periodo-e-o-vigente-nao",
		"fo-titular-vigente-em-conta-que-trocou-de-titular-no-periodo"} {
		for doc := range bdvTag {
			requireRefusal(t, name, doc)
		}
	}
}

func TestAPartyOfAnAccountThatChangedHolderBeforeThePeriodIsAnsweredWithTheCurrentHolder(t *testing.T) {
	for doc, tag := range bdvTag {
		out := renderExternal(t, "ew-parte-em-conta-que-trocou-de-titular-antes-do-periodo", doc)
		if got := strings.Count(out, tag); got != 1 || !strings.Contains(out, "<NomPessoaVincd>Joao Souza</NomPessoaVincd>") || strings.Contains(out, "Maria Silva") {
			t.Errorf("%s: %d BDVs, want Pedro's with Joao as the linked holder and no Maria\n%s", doc, got, out)
		}
	}
}

// The person who was the holder and is a representative now is judged by the link that falls in the period: a
// representative link in the period is answered as that link, never as 'no relationship'.
func TestAFormerHolderWhoIsARepresentativeNowIsAnsweredByTheLinkInThePeriod(t *testing.T) {
	for doc, tag := range bdvTag {
		out := renderExternal(t, "ex-ex-titular-hoje-representante-so-o-vinculo-novo-no-periodo", doc)
		if strings.Contains(out, "<SitInfDettPessoa>02</SitInfDettPessoa>") || strings.Count(out, tag) != 1 ||
			!strings.Contains(out, "<TpVincBDV>3</TpVincBDV>") || !strings.Contains(out, "<DtIni>2026-07-01</DtIni>") || strings.Contains(out, "<DtFim>") ||
			strings.Contains(out, "Vincd>") {
			t.Errorf("%s: want one BDV of the representative link (TpVincBDV 3, DtIni 2026-07-01, no end, no linked holder)\n%s", doc, out)
		}
	}
}

const noStartRefusal = "holder link without a start date"

// A holder link with no start date and no opening of the account to stand for it is refused, as the CCS0004 does,
// and never answered as 'no relationship'.
func TestAHolderLinkWithNoStartDateIsRefused(t *testing.T) {
	for _, name := range []string{"ey-titular-sem-data-de-inicio-e-sem-abertura", "ez-parte-em-conta-de-titular-sem-data-de-inicio"} {
		for doc := range bdvTag {
			out, err := renderExternalOrRefusal(t, name, doc)
			if err == nil || !strings.Contains(err.Error(), noStartRefusal) {
				t.Errorf("%s %s: the generation must be refused (%q), got err=%v and the file\n%s", name, doc, noStartRefusal, err, out)
			}
		}
	}
}

const invertedHolderRefusal = "holder link starts after its end or after the account closing"

// An ended holder link of the account base with no start of its own takes the opening of the account as its start, and
// a link that ended before the account opened would print the start after the end: the generation is refused, as it is
// when the link brings the inverted dates itself.
func TestAnEndedHolderLinkWithNoStartThatEndsBeforeTheAccountOpeningIsRefused(t *testing.T) {
	for doc, name := range map[string]string{
		"ccs0002": "hp-titular-encerrado-sem-inicio-com-fim-antes-da-abertura-da-conta",
		"accs005": "hp-titular-encerrado-sem-inicio-com-fim-antes-da-abertura-da-conta",
		"ccs0004": "hq-conta-titular-encerrado-sem-inicio-com-fim-antes-da-abertura-da-conta",
	} {
		out, err := renderExternalOrRefusal(t, name, doc)
		if err == nil || !strings.Contains(err.Error(), invertedHolderRefusal) {
			t.Errorf("%s %s: the generation must be refused (%q), got err=%v and the file\n%s", name, doc, invertedHolderRefusal, err, out)
		}
	}
}

// The ended holder link ends, for the template, at the closing of the account: the guard compares that day, and a
// link recorded as ending after the closing is outside a period that begins after the closing.
func TestAHolderLinkRecordedAsEndingAfterTheAccountClosingIsNotRefusedForALaterPeriod(t *testing.T) {
	for doc := range bdvTag {
		out := renderExternal(t, "fi-vinculo-encerrado-depois-do-encerramento-da-conta", doc)
		if !strings.Contains(out, "<SitInfDettPessoa>02</SitInfDettPessoa>") {
			t.Errorf("%s: want SitInfDettPessoa 02, the holder link ended at the closing, before the period\n%s", doc, out)
		}
	}

	out := renderExternal(t, "fj-conta-encerrada-vinculo-anterior-termina-depois-do-encerramento", "ccs0004")
	if !strings.Contains(out, "<SitCt>3</SitCt>") {
		t.Errorf("ccs0004: want SitCt 3, the account closed before the period and no link of the holder reaches it\n%s", out)
	}
}

// The representative of the account base keeps a row per link: only the links of the period count.
func TestARepresentativeWithAnOldLinkAndACurrentOneIsAnsweredForAPeriodThatCoversOnlyTheCurrentOne(t *testing.T) {
	for doc, tag := range bdvTag {
		out := renderExternal(t, "fk-representante-com-vinculo-antigo-e-vigente", doc)
		if got := strings.Count(out, tag); got != 1 || strings.Count(out, "<NomPessoa>Pedro Lima</NomPessoa>") != 1 || !strings.Contains(out, "<TpVincBDV>3</TpVincBDV>") ||
			!strings.Contains(out, "<DtIni>2026-03-01</DtIni>") || strings.Contains(out, "<DtFim>") || strings.Contains(out, "2020-01-01") {
			t.Errorf("%s: want one BDV with the current link of Pedro (TpVincBDV 3, DtIni 2026-03-01, no end)\n%s", doc, out)
		}
	}
}

func TestARepresentativeWithTwoLinksInThePeriodIsStillRefused(t *testing.T) {
	for doc := range bdvTag {
		out, err := renderExternalOrRefusal(t, "fl-representante-com-dois-vinculos-no-periodo", doc)
		if err == nil || !strings.Contains(err.Error(), "consulted person listed more than once") {
			t.Errorf("%s: the generation must be refused (the person is listed twice in the period), got err=%v and the file\n%s", doc, err, out)
		}
	}
}

// The former holder who is a representative now is listed by the link of the period in the by-account answer too.
func TestAFormerHolderWhoIsARepresentativeNowIsListedByTheLinkInThePeriodByAccount(t *testing.T) {
	out := renderExternal(t, "fm-conta-sem-titular-vigente-ex-titular-hoje-representante", "ccs0004")
	if !strings.Contains(out, "<SitCt>1</SitCt>") || strings.Count(out, "<NomPessoa>Maria Silva</NomPessoa>") != 1 || !strings.Contains(out, "<TpVincBDV>3</TpVincBDV>") ||
		!strings.Contains(out, "<DtIniVinc>2024-09-01</DtIniVinc>") || strings.Contains(out, "<TpVincBDV>1</TpVincBDV>") {
		t.Errorf("want SitCt 1 with Maria once, as the representative since 2024-09-01\n%s", out)
	}

	out = renderExternal(t, "fn-conta-sem-titular-vigente-ex-titular-hoje-representante-com-os-dois-vinculos-no-periodo", "ccs0004")
	if !strings.Contains(out, "<SitCt>1</SitCt>") || strings.Count(out, "<NomPessoa>Maria Silva</NomPessoa>") != 1 || !strings.Contains(out, "<TpVincBDV>1</TpVincBDV>") ||
		strings.Contains(out, "<TpVincBDV>3</TpVincBDV>") {
		t.Errorf("want SitCt 1 with Maria once, as the holder\n%s", out)
	}
}

// The account the answer does not print does not refuse: only a BDV that would leave the holder of the period out does.
func TestAnAccountThatTheAnswerDoesNotPrintIsNotRefusedForItsEndedHolder(t *testing.T) {
	for doc := range bdvTag {
		out := renderExternal(t, "fp-parte-com-vinculo-fora-do-periodo-em-conta-que-trocou-de-titular", doc)
		if !strings.Contains(out, "<SitInfDettPessoa>02</SitInfDettPessoa>") {
			t.Errorf("%s: want SitInfDettPessoa 02, the link of Pedro is out of the period and the account is not in the answer\n%s", doc, out)
		}
	}
}

func TestAHolderLinkWithNoStartDateIsRefusedByAccountToo(t *testing.T) {
	out, err := renderExternalOrRefusal(t, "fq-conta-titular-sem-data-de-inicio-e-sem-abertura", "ccs0004")
	if err == nil || !strings.Contains(err.Error(), noStartRefusal) {
		t.Errorf("ccs0004: the generation must be refused (%q), got err=%v and the file\n%s", noStartRefusal, err, out)
	}
}

// midazRepeatedParty is the Midaz alone: Pedro is a representative of the instrument of Maria twice, by a link that ended
// before the period and by a current one.
func midazRepeatedParty() scenario {
	old := party(docPedro, "Pedro Lima", "LEGAL_REPRESENTATIVE", "2020-01-01T00:00:00Z", "2024-12-31T00:00:00Z")
	old["_id"] = "p-pedro-antigo"

	current := party(docPedro, "Pedro Lima", "LEGAL_REPRESENTATIVE", "2026-03-01T00:00:00Z", nil)
	current["_id"] = "p-pedro-vigente"

	s := crm(personPlugin(docPedro, noBlock), baseHolders,
		alias("m1", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", "2020-01-02", nil, "2020-01-02T12:00:00Z", titularP(), old, current))

	return scenario{name: "fr-midaz-representante-com-vinculo-antigo-e-vigente", desc: "Sintetico. So o Midaz.", docs: []string{"ccs0002", "accs005"},
		system: map[string]string{"attemptId": attempt}, st: s}
}

// The Midaz keeps a row per party too, and the file of today refuses the person listed twice whatever the period: the
// mapping of the Midaz does not change (only an account whose holder the source keeps with its own dates counts the
// links of the period).
func TestAPersonListedTwiceInAnInstrumentOfTheMidazIsStillRefusedWhateverThePeriod(t *testing.T) {
	registerTags(t)

	for doc := range bdvTag {
		_, err := renderCatalogWith(catalogRoot(t), midazRepeatedParty(), doc, "binding.example.yaml")
		if err == nil || !strings.Contains(err.Error(), "consulted person listed more than once") {
			t.Errorf("%s: the Midaz must refuse the person listed twice, got err=%v", doc, err)
		}
	}
}

// The start of the holder link may be empty on the account base (data_inicio is not required) and the source still
// keeps the dates of each link: the person is judged by each of her links, with the opening of the account standing for
// the missing start, exactly as with a dated start.
func TestAHolderLinkWithAnEmptyStartDoesNotChangeHowTheLinksOfThePersonAreJudgedByPerson(t *testing.T) {
	for doc, tag := range bdvTag {
		out := renderExternal(t, "fs-ex-titular-hoje-representante-com-inicio-do-titular-vazio", doc)
		if strings.Contains(out, "<SitInfDettPessoa>02</SitInfDettPessoa>") || strings.Count(out, tag) != 1 ||
			!strings.Contains(out, "<TpVincBDV>3</TpVincBDV>") || !strings.Contains(out, "<DtIni>2026-07-01</DtIni>") || strings.Contains(out, "<DtFim>") ||
			strings.Contains(out, "Vincd>") {
			t.Errorf("%s: want one BDV of the representative link (TpVincBDV 3, DtIni 2026-07-01, no end, no linked holder)\n%s", doc, out)
		}
	}
}

func TestARepresentativeWithAnOldLinkAndACurrentOneIsAnsweredWhenTheHolderLinkHasAnEmptyStart(t *testing.T) {
	for doc, tag := range bdvTag {
		out := renderExternal(t, "ft-representante-com-vinculo-antigo-e-vigente-titular-com-inicio-vazio", doc)
		if got := strings.Count(out, tag); got != 1 || strings.Count(out, "<NomPessoa>Pedro Lima</NomPessoa>") != 1 || !strings.Contains(out, "<TpVincBDV>3</TpVincBDV>") ||
			!strings.Contains(out, "<DtIni>2026-03-01</DtIni>") || strings.Contains(out, "<DtFim>") || strings.Contains(out, "2020-01-01") {
			t.Errorf("%s: want one BDV with the current link of Pedro (TpVincBDV 3, DtIni 2026-03-01, no end)\n%s", doc, out)
		}
	}

}

func TestAHolderLinkWithAnEmptyStartDoesNotChangeHowTheLinksOfThePersonAreJudgedByAccount(t *testing.T) {
	out := renderExternal(t, "fu-conta-sem-titular-vigente-ex-titular-hoje-representante-com-inicio-do-titular-vazio", "ccs0004")
	if !strings.Contains(out, "<SitCt>1</SitCt>") || strings.Count(out, "<NomPessoa>Maria Silva</NomPessoa>") != 1 || !strings.Contains(out, "<TpVincBDV>3</TpVincBDV>") ||
		!strings.Contains(out, "<DtIniVinc>2024-09-01</DtIniVinc>") || strings.Contains(out, "<TpVincBDV>1</TpVincBDV>") {
		t.Errorf("want SitCt 1 with Maria once, as the representative since 2024-09-01\n%s", out)
	}

}

func TestAFormerHolderWhoIsARepresentativeNowIsListedBesideAnotherRepresentativeWhenTheHolderLinkHasAnEmptyStart(t *testing.T) {
	out := renderExternal(t, "fv-conta-sem-titular-vigente-ex-titular-hoje-representante-e-outro-representante-com-inicio-do-titular-vazio", "ccs0004")
	if !strings.Contains(out, "<SitCt>1</SitCt>") || strings.Count(out, "<NomPessoa>Maria Silva</NomPessoa>") != 1 || strings.Count(out, "<NomPessoa>Pedro Lima</NomPessoa>") != 1 ||
		!strings.Contains(out, "<DtIniVinc>2024-09-01</DtIniVinc>") || strings.Contains(out, "<TpVincBDV>1</TpVincBDV>") {
		t.Errorf("want SitCt 1 with Maria (since 2024-09-01) and Pedro, both as representatives\n%s", out)
	}
}

// withSourceLabel copies the files of a document into a catalog root of its own (under the test's temporary directory)
// with the label the account base mapping writes in `fonte` swapped for another one, and answers that root.
func withSourceLabel(t *testing.T, doc, label string) string {
	t.Helper()

	from := filepath.Join(catalogRoot(t), "br", "bcb", "ccs", doc)
	to := filepath.Join(t.TempDir(), "br", "bcb", "ccs", doc)

	if err := os.MkdirAll(to, 0o755); err != nil {
		t.Fatal(err)
	}

	files, err := os.ReadDir(from)
	if err != nil {
		t.Fatal(err)
	}

	for _, file := range files {
		if file.IsDir() {
			continue
		}

		raw, err := os.ReadFile(filepath.Join(from, file.Name()))
		if err != nil {
			t.Fatal(err)
		}

		if file.Name() == externalBinding {
			text := strings.ReplaceAll(string(raw), "fonte: {from: constant, value: base-externa}", "fonte: {from: constant, value: "+label+"}")
			if text == string(raw) && label != "base-externa" {
				t.Fatalf("%s: no `fonte` of the account base to relabel", doc)
			}

			raw = []byte(text)
		}

		if err := os.WriteFile(filepath.Join(to, file.Name()), raw, 0o644); err != nil {
			t.Fatal(err)
		}
	}

	return filepath.Dir(filepath.Dir(filepath.Dir(filepath.Dir(to))))
}

// The templates tell the account base from the Midaz by `fonte`. A client that labels its base `legado`, or misspells
// the label, must not get the Midaz rules in silence: the contract closes the domain, and the generation is refused.
func TestASourceLabelOutsideTheDomainRefusesTheGeneration(t *testing.T) {
	registerTags(t)

	scenarios := map[string]string{
		"ccs0002": "eb-mesmo-numero-em-agencias-diferentes-nas-duas-fontes",
		"accs005": "eb-mesmo-numero-em-agencias-diferentes-nas-duas-fontes",
		"ccs0004": "em-conta-trocou-de-titular-pedido-do-periodo-atual",
	}

	for doc, name := range scenarios {
		var sc scenario

		for _, candidate := range append(externalScenarios(), externalAccountScenarios()...) {
			if candidate.name == name {
				sc = candidate
			}
		}

		if sc.name == "" {
			t.Fatalf("no scenario %s", name)
		}

		if _, err := renderCatalogWith(withSourceLabel(t, doc, "base-externa"), sc, doc, externalBinding); err != nil {
			t.Fatalf("%s: the label of the domain must render (the control), got %v", doc, err)
		}

		for _, label := range []string{"legado", "base_externa", "Base-Externa"} {
			out, err := renderCatalogWith(withSourceLabel(t, doc, label), sc, doc, externalBinding)
			if err == nil {
				t.Errorf("%s: `fonte` %q must refuse the generation, and the file came out\n%s", doc, label, out)
			}
		}
	}
}
