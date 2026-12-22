// Copyright (c) 2026 Lerian Studio Ltd.
// Use of this source code is governed by the Elastic License 2.0
// that can be found in the LICENSE file.

package main

import (
	"strings"
	"testing"

	"github.com/LerianStudio/reporter/v2/pkg/reporter/binding"
)

// The check can fail: a read that joins the table of holders and brings its name is the read the Reporter refuses.
func TestCrmReadFindingsRefuseAJoinOfHoldersThatBringsTheName(t *testing.T) {
	fetch := &binding.Fetch{
		Query: "q", DataSource: "plugin_crm", Table: "aliases",
		Joins: []binding.JoinPlan{{Table: "holders", Match: map[string]string{"holder_id": "_id"}, Columns: map[string]string{"titular_nome": "name"}}},
	}

	got := crmReadFindings(fetch)
	if len(got) != 1 || !strings.Contains(got[0], "join of holders brings name, which is stored encrypted") {
		t.Errorf("findings = %v, want the refusal of the encrypted name of a joined table", got)
	}

	fetch.Joins[0].Columns = map[string]string{"titular_criado": "created_at"}

	if got := crmReadFindings(fetch); len(got) != 0 {
		t.Errorf("a joined column that is not encrypted was refused: %v", got)
	}
}

// No read of the CRM of the family asks of an encrypted field what ciphertext cannot answer: the fixture reads the
// join it is given, so this is what stands where the worker refuses.
func TestNoReadOfTheCRMOfTheCCSBindingsAsksWhatCiphertextCannotAnswer(t *testing.T) {
	registerTags(t)

	found, reads, err := catalogCRMFindings(catalogRoot(t))
	if err != nil {
		t.Fatal(err)
	}

	if reads == 0 {
		t.Fatal("no read of the CRM was checked")
	}

	if len(found) != 0 {
		t.Errorf("the Reporter refuses %d read(s) of the CRM:\n%s", len(found), strings.Join(found, "\n"))
	}
}
