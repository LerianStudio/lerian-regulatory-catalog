// Copyright (c) 2026 Lerian Studio Ltd.
// Use of this source code is governed by the Elastic License 2.0
// that can be found in the LICENSE file.

package main

import (
	"io/fs"
	"os"
	"path/filepath"
	"slices"
	"strings"
	"testing"
)

// The binding edits of an exported scenario are written by a person, and the export renders the binding without
// them: exporting a scenario that has edits would ship an expected file the Reporter's own test does not render, so
// the export is refused, naming the file, and touches nothing.
func TestExportRefusesAScenarioWhoseBindingEditsAreNotEmpty(t *testing.T) {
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

	// An empty list, however it is written, is no edit: the export goes on.
	for _, empty := range []string{"[]", "[]\n", " [ ]\n"} {
		if err := os.WriteFile(edits, []byte(empty), 0o644); err != nil {
			t.Fatal(err)
		}

		if err := exportHomologation(c); err != nil {
			t.Errorf("edits %q are empty and must not refuse the export: %v", empty, err)
		}
	}

	expected := filepath.Join(dir, "h-conta-inexistente", "expected", "ccs0004.txt")
	if err := os.WriteFile(expected, []byte("stale"), 0o644); err != nil {
		t.Fatal(err)
	}

	for _, written := range []string{`[{"query": "contas_da_conta", "old": "a", "new": "b"}]` + "\n", "null\n", "{}\n", "not json\n"} {
		if err := os.WriteFile(edits, []byte(written), 0o644); err != nil {
			t.Fatal(err)
		}

		err := exportHomologation(c)
		if err == nil || !strings.Contains(err.Error(), "binding-edits.json") || !strings.Contains(err.Error(), "h-conta-inexistente") {
			t.Errorf("edits %q: the export must be refused, naming the scenario and the edits file, got %v", written, err)
		}

		if got, err := os.ReadFile(edits); err != nil || string(got) != written {
			t.Errorf("edits %q: the refused export changed the edits a person wrote: %q, %v", written, got, err)
		}

		if got, err := os.ReadFile(expected); err != nil || string(got) != "stale" {
			t.Errorf("edits %q: the refused export wrote the expected file: %q, %v", written, got, err)
		}
	}
}

// An export of several scenarios checks the edits of every one of them before it writes anything: the first scenario
// is exportable and the second has edits, so the refusal comes with nothing written, and the folder of the first, which
// an earlier export left, is not changed. A check inside the writing loop would overwrite the folders of the scenarios
// before the one it refuses.
func TestARefusedExportOfSeveralScenariosWritesNoneOfThem(t *testing.T) {
	registerTags(t)

	all := allScenarios()
	first, second := all[0], all[1]
	dir := t.TempDir()
	c := settings{catalog: catalogRoot(t), export: dir}

	kept := filepath.Join(dir, first.name, "expected", first.docs[0]+".txt")
	edits := filepath.Join(dir, second.name, "binding-edits.json")

	for path, content := range map[string]string{
		kept:  "kept from an earlier export",
		edits: `[{"query": "contas_da_conta", "old": "a", "new": "b"}]` + "\n",
	} {
		if err := os.MkdirAll(filepath.Dir(path), 0o755); err != nil {
			t.Fatal(err)
		}

		if err := os.WriteFile(path, []byte(content), 0o644); err != nil {
			t.Fatal(err)
		}
	}

	err := exportHomologation(c)
	if err == nil || !strings.Contains(err.Error(), second.name) || !strings.Contains(err.Error(), "binding-edits.json") {
		t.Fatalf("the export must be refused, naming the second scenario and its edits file, got %v", err)
	}

	if got, err := os.ReadFile(kept); err != nil || string(got) != "kept from an earlier export" {
		t.Errorf("the refused export changed the folder of the first scenario: %q, %v", got, err)
	}

	var files []string

	walked := filepath.WalkDir(dir, func(path string, entry fs.DirEntry, err error) error {
		if err == nil && !entry.IsDir() {
			files = append(files, path)
		}

		return err
	})
	if walked != nil {
		t.Fatal(walked)
	}

	want := []string{edits, kept}
	slices.Sort(want)
	slices.Sort(files)

	if !slices.Equal(files, want) {
		t.Errorf("the refused export wrote files: got %v, want only the two it was given %v", files, want)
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

// A document the scenario no longer renders leaves its files from an earlier export on disk, and the scenario file no
// longer lists it: the Reporter's homologation test would read the rows of a document nothing generates.
func TestExportRemovesTheFilesOfADocumentTheScenarioNoLongerRenders(t *testing.T) {
	registerTags(t)

	dir := t.TempDir()
	c := settings{catalog: catalogRoot(t), export: dir, only: "h-conta-inexistente"}
	scenarioDir := filepath.Join(dir, "h-conta-inexistente")
	staleRows := filepath.Join(scenarioDir, "queries", "accs005", "contas_dados.json")
	staleFile := filepath.Join(scenarioDir, "expected", "accs005.txt")
	note := filepath.Join(scenarioDir, "queries", "accs005", "nota.txt")

	for _, path := range []string{staleRows, staleFile, note} {
		if err := os.MkdirAll(filepath.Dir(path), 0o755); err != nil {
			t.Fatal(err)
		}

		if err := os.WriteFile(path, []byte("[]\n"), 0o644); err != nil {
			t.Fatal(err)
		}
	}

	if err := exportHomologation(c); err != nil {
		t.Fatal(err)
	}

	for _, path := range []string{staleRows, staleFile} {
		if _, err := os.Stat(path); !os.IsNotExist(err) {
			t.Errorf("the export kept %s of a document the scenario no longer renders: %v", filepath.Base(path), err)
		}
	}

	if _, err := os.Stat(note); err != nil {
		t.Errorf("the export removed a file that is not a query file: %v", err)
	}

	if _, err := os.Stat(filepath.Join(scenarioDir, "expected", "ccs0004.txt")); err != nil {
		t.Errorf("the export removed the expected file of a document the scenario renders: %v", err)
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
