// Copyright (c) 2026 Lerian Studio Ltd.
// Use of this source code is governed by the Elastic License 2.0
// that can be found in the LICENSE file.

package main

import (
	"os"
	"path/filepath"
	"testing"
)

// The binding edits of an exported scenario are written by a person: exporting the scenario again keeps them.
func TestExportKeepsTheBindingEditsAPersonWrote(t *testing.T) {
	registerTags(t)

	dir := t.TempDir()
	c := settings{catalog: catalogRoot(t), export: dir, only: "h-conta-inexistente"}
	edits := filepath.Join(dir, "h-conta-inexistente", "binding-edits.json")

	if err := exportHomologation(c); err != nil {
		t.Fatal(err)
	}

	got, err := os.ReadFile(edits)
	if err != nil || string(got) != "[]\n" {
		t.Fatalf("a new scenario starts with no edits: %q, %v", got, err)
	}

	written := []byte(`[{"query": "contas_da_conta", "old": "a", "new": "b"}]` + "\n")
	if err := os.WriteFile(edits, written, 0o644); err != nil {
		t.Fatal(err)
	}

	if err := exportHomologation(c); err != nil {
		t.Fatal(err)
	}

	got, err = os.ReadFile(edits)
	if err != nil || string(got) != string(written) {
		t.Errorf("the export overwrote the edits a person wrote: %q, %v", got, err)
	}
}
