// Copyright (c) 2026 Lerian Studio Ltd.
// Use of this source code is governed by the Elastic License 2.0
// that can be found in the LICENSE file.

package main

import (
	"fmt"
	"path/filepath"
	"slices"
	"sort"

	"github.com/LerianStudio/reporter/v2/pkg/reporter/binding"
	"github.com/LerianStudio/reporter/v2/pkg/reporter/crmfields"
)

// The fixture answers a query the way a source would, but it does not stand where the Reporter refuses a read: the
// worker asks binding.EncryptedFindings of every read of the CRM before it runs it, and refuses one that asks of an
// encrypted field what ciphertext cannot answer (a join of a table that brings an encrypted column, because the
// fields of a joined table are not decrypted; a group, a sum, a pairing or a case over an encrypted field). A fixture
// that fills in a joined column beforehand never meets that refusal, so this check asks the same question of the
// plan the catalog ships.

// crmReadFindings asks of one read what the worker asks before it reads the CRM: the same function, with the same
// answers (generate-report-crm-engine.go: crmEncrypted and joinedEncrypted).
func crmReadFindings(fetch *binding.Fetch) []string {
	encrypted := func(path string) (bool, bool) {
		_, searchable := crmfields.SearchField(path)

		return crmfields.IsEncrypted(path), searchable
	}

	joinedEncrypted := func(_, path string) bool { return crmfields.IsEncrypted(path) }

	return binding.EncryptedFindings(fetch, encrypted, joinedEncrypted)
}

// catalogBindings are the bindings of the CCS family the proof covers: the example binding of each document and the
// one of the account base.
func catalogBindings(catalog string) ([][2]string, error) {
	files, err := filepath.Glob(filepath.Join(catalog, "br", "bcb", "ccs", "*", "binding*.yaml"))
	if err != nil {
		return nil, err
	}

	sort.Strings(files)

	var out [][2]string

	for _, f := range files {
		out = append(out, [2]string{filepath.Base(filepath.Dir(f)), filepath.Base(f)})
	}

	return out, nil
}

// catalogCRMFindings runs crmReadFindings over every read of the CRM of every binding of the family, and answers
// what each refuses (one line per read, "<doc>/<binding> <query>: <finding>") and how many reads it asked about.
func catalogCRMFindings(catalog string) (found []string, reads int, err error) {
	bindings, err := catalogBindings(catalog)
	if err != nil {
		return nil, 0, err
	}

	if len(bindings) == 0 {
		return nil, 0, fmt.Errorf("nenhum binding encontrado em %s", filepath.Join(catalog, "br", "bcb", "ccs"))
	}

	for _, b := range bindings {
		cd, err := loadCatalogDoc(catalog, b[0], b[1])
		if err != nil {
			return nil, 0, fmt.Errorf("%s/%s: %w", b[0], b[1], err)
		}

		for i := range cd.plan.Fetch {
			fetch := &cd.plan.Fetch[i]
			if fetch.DataSource != "plugin_crm" {
				continue
			}

			reads++

			for _, finding := range crmReadFindings(fetch) {
				found = append(found, fmt.Sprintf("%s/%s %s: %s", b[0], b[1], fetch.Query, finding))
			}
		}
	}

	slices.Sort(found)

	return found, reads, nil
}

// encryptedControls proves the check can fail, and then runs it on the catalog: a read that joins the table of
// holders and brings its name must be refused (the refusal the Reporter gives the real read), and no read of the
// family may be.
func encryptedControls(catalog string) []control {
	const canFail = "a conferência das colunas cifradas do CRM recusa o junte de holders que traz o nome"

	probe := &binding.Fetch{
		Query: "sonda", DataSource: "plugin_crm", Table: "aliases",
		Joins: []binding.JoinPlan{{Table: "holders", Match: map[string]string{"holder_id": "_id"}, Columns: map[string]string{"titular_nome": "name"}}},
	}

	findings := crmReadFindings(probe)
	failed := control{name: canFail, ok: len(findings) == 1 && findings[0] == "join of holders brings name, which is stored encrypted, and a joined table's fields are not decrypted",
		note: fmt.Sprint(findings)}

	found, reads, err := catalogCRMFindings(catalog)
	if err != nil {
		return []control{failed, renderFailed("consultas ao CRM que a cifra recusa", err)}
	}

	return []control{failed, {name: fmt.Sprintf("nenhuma das %d consultas ao CRM dos bindings da família pede o que a cifra não responde", reads),
		ok: reads > 0 && len(found) == 0, note: fmt.Sprintf("recusadas: %v", found)}}
}
