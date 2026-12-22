// Copyright (c) 2026 Lerian Studio Ltd.
// Use of this source code is governed by the Elastic License 2.0
// that can be found in the LICENSE file.

package main

import (
	"os"
	"path/filepath"
	"strings"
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

// A scenario exported again has the queries its generation reads now and no other: the Reporter's homologation test
// rejects a query file that nothing reads, so one left from an earlier export would fail a scenario that was exported
// without error.
func TestExportRemovesTheQueryFilesTheGenerationNoLongerReads(t *testing.T) {
	registerTags(t)

	dir := t.TempDir()
	c := settings{catalog: catalogRoot(t), export: dir, only: "h-conta-inexistente"}

	if err := exportHomologation(c); err != nil {
		t.Fatal(err)
	}

	queries := filepath.Join(dir, "h-conta-inexistente", "queries")

	kept, err := filepath.Glob(filepath.Join(queries, "*", "*.json"))
	if err != nil || len(kept) == 0 {
		t.Fatalf("the export writes the rows of each query it reads: %v, %v", kept, err)
	}

	stale := filepath.Join(filepath.Dir(kept[0]), "consulta-que-ninguem-le.json")
	note := filepath.Join(filepath.Dir(kept[0]), "nota.txt")

	for _, path := range []string{stale, note} {
		if err := os.WriteFile(path, []byte("[]\n"), 0o644); err != nil {
			t.Fatal(err)
		}
	}

	if err := exportHomologation(c); err != nil {
		t.Fatal(err)
	}

	if _, err := os.Stat(stale); !os.IsNotExist(err) {
		t.Errorf("the export kept the rows of a query the generation does not read: %v", err)
	}

	if _, err := os.Stat(note); err != nil {
		t.Errorf("the export removed a file that is not a query file: %v", err)
	}

	for _, path := range kept {
		if _, err := os.Stat(path); err != nil {
			t.Errorf("the export removed the rows of a query the generation reads: %v", err)
		}
	}
}

// An -only that names no scenario proves nothing: it selects none, and a run that compares zero pairs, or an export
// that writes nothing, must not end as a success.
func TestAnOnlyThatSelectsNoScenarioIsRefused(t *testing.T) {
	registerTags(t)

	dir := t.TempDir()
	c := settings{catalog: catalogRoot(t), export: dir, only: "h-conta-inexistent"}

	err := exportHomologation(c)
	if err == nil {
		t.Fatal("an export that selects no scenario wrote nothing and succeeded")
	}

	if !strings.Contains(err.Error(), "h-conta-inexistent") || !strings.Contains(err.Error(), "h-conta-inexistente") {
		t.Errorf("the refusal names the -only it received and the scenarios there are: %v", err)
	}

	if entries, _ := os.ReadDir(dir); len(entries) != 0 {
		t.Errorf("a refused export wrote %d entries", len(entries))
	}

	if err := refuseEmptySelection(c); err == nil {
		t.Error("a run that selects no scenario is refused before it compares anything")
	}

	if err := refuseEmptySelection(settings{only: "h-conta-inexistente"}); err != nil {
		t.Errorf("an -only that names a scenario is accepted: %v", err)
	}

	if err := refuseEmptySelection(settings{}); err != nil {
		t.Errorf("no -only selects every scenario: %v", err)
	}
}
