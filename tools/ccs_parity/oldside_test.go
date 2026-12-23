// Copyright (c) 2026 Lerian Studio Ltd.
// Use of this source code is governed by the Elastic License 2.0
// that can be found in the LICENSE file.

package main

import (
	"os"
	"path/filepath"
	"slices"
	"testing"
)

const otherOrganization = "organization-2"

// aliasIDs are the ids of the instruments the catalog's side of a scenario reads.
func aliasIDs(sc scenario) []string {
	var ids []string

	for _, a := range catalogStores(sc)["plugin_crm.aliases"] {
		ids = append(ids, asString(a["_id"]))
	}

	return ids
}

// An instrument lives in one organization of the CRM, and a request reads the organization of the participant it
// names (the issuer's when it names none). The side of today asks the CRM by the organization in the path, so the
// catalog's side reads the same instruments: an instrument of another organization is not read. No scenario of the proof
// names a participant and asks for the branch and account of another organization; the unit tests cover the isolation.
func TestTheCatalogReadsOnlyTheInstrumentsOfTheOrganizationTheRequestReads(t *testing.T) {
	mine := alias("a1", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", "2020-01-02", nil, "2020-01-02T12:00:00Z")
	theirs := with(alias("a2", hAna, docAna, "0002", "77777-7", "DEPOSIT", "2018-01-01", nil, "2018-01-01T12:00:00Z"), "_organization", otherOrganization)

	issuer := account("x", "d", "0001", noBlock, mine, theirs)
	if got := aliasIDs(issuer); !slices.Equal(got, []string{"a1"}) {
		t.Errorf("a request that names no participant reads the issuer's organization: got %v, want [a1]", got)
	}

	asIssuer := withParticipant(account("x", "d", "0001", noBlock, mine, theirs), partBase)
	if got := aliasIDs(asIssuer); !slices.Equal(got, []string{"a1"}) {
		t.Errorf("a request that names the issuer reads the issuer's organization: got %v, want [a1]", got)
	}

	named := withParticipant(account("x", "d", "0001", noBlock, mine, theirs), "99999999")
	if got := aliasIDs(named); !slices.Equal(got, []string{"a2"}) {
		t.Errorf("a request that names another participant reads that participant's organization: got %v, want [a2]", got)
	}

	// A day's file has no request: it reads every instrument, whatever its organization.
	file := scenario{name: "x", st: fileStores(nil, nil, nil, table{holder(hMaria, docMaria, "Maria Silva")}, mine, theirs)}
	if got := aliasIDs(file); !slices.Equal(got, []string{"a1", "a2"}) {
		t.Errorf("a scenario with no request keeps every instrument: got %v, want [a1 a2]", got)
	}
}

// The request the side of today resolves says in which organization each instrument is, and an instrument of a
// scenario is in the issuer's organization unless the scenario says another.
func TestTheRequestOfTheSideOfTodayCarriesTheOrganizationOfEachInstrument(t *testing.T) {
	mine := alias("a1", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", "2020-01-02", nil, "2020-01-02T12:00:00Z")
	theirs := with(alias("a2", hAna, docAna, "0002", "77777-7", "DEPOSIT", "2018-01-01", nil, "2018-01-01T12:00:00Z"), "_organization", otherOrganization)

	got := map[string]any{}

	for _, a := range bridgeRequest(account("x", "d", "0001", noBlock, mine, theirs))["aliases"].([]map[string]any) {
		got[a["id"].(string)] = a["org"]
	}

	if got["a1"] != "organization-1" || got["a2"] != otherOrganization {
		t.Errorf("organizations of the instruments of the request = %v, want a1 in organization-1 and a2 in %s", got, otherOrganization)
	}
}

// The CRM the bridge serves answers by the organization in the path of the request, as the real one does: the
// instrument of another organization is not served, even when its branch and account are the ones asked for. It runs
// the br-ccs's own resolver, so it needs the checkout of the br-ccs that the proof reads.
func TestTheBridgeServesOnlyTheInstrumentsOfTheOrganizationInThePath(t *testing.T) {
	brccs := os.Getenv("BRCCS_CHECKOUT")
	if brccs == "" {
		t.Skip("BRCCS_CHECKOUT is not set: the bridge is built into a checkout of the br-ccs")
	}

	toolDir, err := filepath.Abs(".")
	if err != nil {
		t.Fatal(err)
	}

	b, err := buildBridge(brccs, toolDir, t.TempDir())
	if err != nil {
		t.Fatal(err)
	}

	asked := func(name string, inOrganization string, participant string) *bridgeResponse {
		t.Helper()

		a := alias("a1", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", "2020-01-02", nil, "2020-01-02T12:00:00Z", titularP())
		if inOrganization != "" {
			with(a, "_organization", inOrganization)
		}

		sc := account(name, "d", "0001", noBlock, a)
		if participant != "" {
			sc = withParticipant(sc, participant)
		}

		res, err := b.call(bridgeRequest(sc))
		if err != nil {
			t.Fatal(err)
		}

		if res.Error != "" {
			t.Fatalf("%s: the bridge refused: %s", name, res.Error)
		}

		return res
	}

	for name, c := range map[string]struct {
		inOrganization, participant string
		wantAccounts                []string
	}{
		"the issuer's instrument, asked for the issuer":        {"", "", []string{"acc-a1"}},
		"the issuer's instrument, asked for another member":    {"", "99999999", nil},
		"another member's instrument, asked for that member":   {otherOrganization, "99999999", []string{"acc-a1"}},
		"another member's instrument, asked for the issuer":    {otherOrganization, "", nil},
		"another member's instrument, named the issuer itself": {otherOrganization, partBase, nil},
	} {
		res := asked(name, c.inOrganization, c.participant)
		if !slices.Equal(res.AccountIDs, c.wantAccounts) {
			t.Errorf("%s: accounts %v, want %v", name, res.AccountIDs, c.wantAccounts)
		}
	}
}
