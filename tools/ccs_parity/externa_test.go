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

func renderExternal(t *testing.T, name, doc string) string {
	t.Helper()
	registerTags(t)

	for _, sc := range externalScenarios() {
		if sc.name != name {
			continue
		}

		raw, err := renderCatalogWith(catalogRoot(t), sc, doc, externalBinding)
		if err != nil {
			t.Fatalf("%s %s: %v", name, doc, err)
		}

		text, err := decodeUTF16(raw)
		if err != nil {
			t.Fatal(err)
		}

		return text
	}

	t.Fatalf("no scenario %s", name)

	return ""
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
