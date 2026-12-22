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

func TestTheSameAccountInTheMidazAndTheAccountBaseIsOneAccount(t *testing.T) {
	for doc, tag := range bdvTag {
		out := renderExternal(t, "ea-mesma-conta-nas-duas-fontes", doc)
		if got := strings.Count(out, tag); got != 1 {
			t.Errorf("%s: %d BDVs, want 1 (the union of the two sources is one account)\n%s", doc, got, out)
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

func TestAPaymentAccountWithNoBranchInBothSourcesIsOneAccountAndTheMarkerIsNotPrinted(t *testing.T) {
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

func TestAPartOfTheAccountBaseLinksToTheAccountOfItsOwnBranch(t *testing.T) {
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

func TestAnAccountWithNoNumberRefusesTheUnionOfTheTwoSources(t *testing.T) {
	registerTags(t)

	checked := 0

	for _, name := range []string{"ef-conta-sem-numero-no-midaz-com-a-base-externa", "eg-conta-sem-numero-na-base-externa"} {
		for doc := range bdvTag {
			for _, sc := range externalScenarios() {
				if sc.name != name {
					continue
				}

				checked++

				_, err := renderCatalogWith(catalogRoot(t), sc, doc, externalBinding)
				if err == nil || !strings.Contains(err.Error(), "no 'conta'") {
					t.Errorf("%s %s: the union must refuse the account with no number (a row with no 'conta'), got %v", name, doc, err)
				}
			}
		}
	}

	if checked != 4 {
		t.Errorf("checked %d scenario x document pairs, want 4", checked)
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

// A party with no document is part of the key the union unifies the rows by, and the key has no marker: the union
// refuses the party whatever its period, with the message the manual of the document states
// (`parte-sem-documento-na-chave`). Pinned so a change of the key shows up as a change of this test.
func TestAPartyWithNoDocumentRefusesTheUnionOfTheTwoSourcesWhateverItsPeriod(t *testing.T) {
	for _, name := range []string{"eq-parte-sem-documento-fora-do-periodo-na-base-externa", "er-duas-partes-sem-documento-uma-no-periodo-na-base-externa"} {
		for doc := range bdvTag {
			out, err := renderExternalOrRefusal(t, name, doc)
			if err == nil || !strings.Contains(err.Error(), "returned a row with no 'documento'") {
				t.Errorf("%s %s: the union must refuse the party with no document (a row with no 'documento'), got err=%v and the file\n%s", name, doc, err, out)
			}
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
