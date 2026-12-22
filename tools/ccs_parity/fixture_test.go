// Copyright (c) 2026 Lerian Studio Ltd.
// Use of this source code is governed by the Elastic License 2.0
// that can be found in the LICENSE file.

package main

import (
	"slices"
	"strings"
	"testing"
)

func partyIds(a row) []string {
	var ids []string

	for _, p := range a["_related_parties"].([]row) {
		ids = append(ids, p["_id"].(string))
	}

	return ids
}

// The same person with the same role and start, listed twice, is two parties with two ids, as in the CRM; the ids
// grow in the order of the list, and the scenario rows the caller built are not changed.
func TestFileStoresGivesEachPartyAnIdInTheOrderOfTheList(t *testing.T) {
	joao := party(docJoao, "Joao Souza", "PRIMARY_HOLDER", "2026-12-04T00:00:00Z", nil)
	st := fileStores(nil, nil, nil, table{holder(hMaria, docMaria, "Maria Silva")},
		alias("c1", hMaria, docMaria, "0001", "10001-1", "DEPOSIT", "2026-12-04", nil, "2026-12-04T12:00:00Z", joao, joao, joao))

	got := partyIds(st["plugin_crm.aliases"][0])
	if want := []string{"c1-p00", "c1-p01", "c1-p02"}; !slices.Equal(got, want) {
		t.Errorf("party ids = %v, want %v", got, want)
	}

	if joao["_id"] != "p-"+docJoao+"-PRIMARY_HOLDER" {
		t.Errorf("the party the scenario built was changed: %v", joao["_id"])
	}
}

// A scenario that lists the parties out of the order of their ids says it with withPartyIds.
func TestWithPartyIdsListsThePartiesOutOfTheOrderOfTheirIds(t *testing.T) {
	st := withPartyIds(fileStores(nil, nil, nil, table{holder(hMaria, docMaria, "Maria Silva")},
		alias("c1", hMaria, docMaria, "0001", "10001-1", "DEPOSIT", "2026-12-04", nil, "2026-12-04T12:00:00Z",
			party(docMaria, "Maria Silva", "PRIMARY_HOLDER", "2026-12-04T00:00:00Z", nil),
			party(docJoao, "Joao Souza", "LEGAL_REPRESENTATIVE", "2026-12-07T00:00:00Z", nil),
			party(docJoao, "Joao Souza", "PRIMARY_HOLDER", "2026-12-02T00:00:00Z", nil))), "c1", 0, 2, 1)

	got := partyIds(st["plugin_crm.aliases"][0])
	if want := []string{"c1-p00", "c1-p02", "c1-p01"}; !slices.Equal(got, want) {
		t.Errorf("party ids = %v, want %v", got, want)
	}
}

func instrumentScenario(t *testing.T, name string) scenario {
	t.Helper()

	for _, sc := range instruments() {
		if sc.name == name {
			return sc
		}
	}

	t.Fatalf("no scenario %s", name)

	return scenario{}
}

// A related party the CRM keeps without an id does not reach the file as a guess: the field is required, so the
// generation is refused with the name of the field, and the same scenario with every id renders.
func TestAPartyWithoutAnIdRefusesTheGeneration(t *testing.T) {
	registerTags(t)

	sc := instrumentScenario(t, "fk-arquivo-parte-repetida-no-mesmo-instrumento")
	if _, err := renderCatalog(catalogRoot(t), sc, "accs001"); err != nil {
		t.Fatalf("with every id the generation must render: %v", err)
	}

	for _, a := range sc.st["plugin_crm.aliases"] {
		parties := a["_related_parties"].([]row)
		parties[len(parties)-1]["_id"] = nil
	}

	_, err := renderCatalog(catalogRoot(t), sc, "accs001")
	if err == nil || !strings.Contains(err.Error(), "parteId") {
		t.Errorf("a party without an id must refuse the generation naming parteId, got %v", err)
	}
}

// The CRM of a by-person scenario gives each party the id the Midaz gives it, in the order of the list, so the same
// person listed twice with the same role and start is two parties and not one; a by-account scenario keeps the ids it wrote.
func TestCrmGivesEachPartyOfAPersonRequestAnIdInTheOrderOfTheList(t *testing.T) {
	joao := party(docJoao, "Joao Souza", "PRIMARY_HOLDER", "2026-12-04T00:00:00Z", nil)
	st := crm(personPlugin(docMaria, noBlock), table{holder(hMaria, docMaria, "Maria Silva")},
		alias("c1", hMaria, docMaria, "0001", "10001-1", "DEPOSIT", "2026-12-04", nil, "2026-12-04T12:00:00Z", joao, joao))

	got := partyIds(st["plugin_crm.aliases"][0])
	if want := []string{"c1-p00", "c1-p01"}; !slices.Equal(got, want) {
		t.Errorf("party ids = %v, want %v", got, want)
	}

	byAccount := crm(accountPlugin("0001", noBlock), table{holder(hMaria, docMaria, "Maria Silva")},
		alias("c1", hMaria, docMaria, "0001", "10001-1", "DEPOSIT", "2026-12-04", nil, "2026-12-04T12:00:00Z", joao, joao))

	if got, want := partyIds(byAccount["plugin_crm.aliases"][0]), []string{"p-" + docJoao + "-PRIMARY_HOLDER", "p-" + docJoao + "-PRIMARY_HOLDER"}; !slices.Equal(got, want) {
		t.Errorf("by-account party ids = %v, want the ones the scenario wrote, %v", got, want)
	}
}

// The name of the holder of each instrument is read beside the instrument, as the join of holders brings it.
func TestCrmBringsTheNameOfTheHolderBesideTheInstrument(t *testing.T) {
	st := crm(personPlugin(docMaria, noBlock), table{holder(hMaria, docMaria, "Maria Silva"), holder(hAna, docAna, "")},
		alias("c1", hMaria, docMaria, "0001", "10001-1", "DEPOSIT", "2026-12-04", nil, "2026-12-04T12:00:00Z"),
		alias("c2", hAna, docAna, "0001", "20002-2", "DEPOSIT", "2026-12-04", nil, "2026-12-04T12:00:00Z"),
		alias("c3", "sem-titular", docJoao, "0001", "30003-3", "DEPOSIT", "2026-12-04", nil, "2026-12-04T12:00:00Z"))

	var got []any
	for _, a := range st["plugin_crm.aliases"] {
		got = append(got, a["titular_nome"])
	}

	if want := []any{"Maria Silva", "", nil}; !slices.Equal(got, want) {
		t.Errorf("titular_nome = %v, want %v", got, want)
	}
}
