// Copyright (c) 2026 Lerian Studio Ltd.
// Use of this source code is governed by the Elastic License 2.0
// that can be found in the LICENSE file.

package main

import (
	"bytes"
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"slices"
	"sort"
	"strings"
)

// exportHomologation writes, for each selected scenario, the files of a homologation scenario of the repository
// (tools/homologation/ccs/<name>/): the rows each query of the binding returns, the file the engine generates
// from them (the expected file) and the scenario itself. The expected file is never written by hand: it is the
// bytes the pipeline of the catalog renders, and the Reporter's own homologation test then confirms them. The
// binding edits and the mutants are written by a person, so an export never overwrites an edits file that exists.
func exportHomologation(c settings) error {
	if err := refuseEmptySelection(c); err != nil {
		return err
	}

	for _, sc := range selected(c) {
		dir := filepath.Join(c.export, sc.name)

		for _, doc := range sc.docs {
			capture = map[string][]map[string]any{}

			raw, err := renderCatalog(c.catalog, sc, doc)

			rows := capture
			capture = nil

			if err != nil {
				return fmt.Errorf("%s %s: the generation is refused, so there is no file to ship: %w", sc.name, doc, err)
			}

			names := make([]string, 0, len(rows))
			for name := range rows {
				names = append(names, name)
			}

			sort.Strings(names)

			for _, name := range names {
				if err := writeJSON(filepath.Join(dir, "queries", doc, name+".json"), rows[name]); err != nil {
					return err
				}
			}

			if err := removeQueriesNoLongerRead(filepath.Join(dir, "queries", doc), names); err != nil {
				return err
			}

			if err := writeFile(filepath.Join(dir, "expected", doc+".txt"), raw); err != nil {
				return err
			}
		}

		if err := removeFilesOfDocumentsNoLongerRendered(dir, sc.docs); err != nil {
			return err
		}

		bindings := map[string]any{}
		documents := []string{}

		for _, doc := range sc.docs {
			id := "br/bcb/ccs/" + doc
			documents = append(documents, id)
			bindings[id] = map[string]any{"edits": "binding-edits.json", "from": "binding.example.yaml"}
		}

		scenarioFile := map[string]any{
			"bindings":    bindings,
			"description": sc.desc,
			"documents":   documents,
			"institution": map[string]any{"identifier": "12345678000199", "name": "Instituicao Exemplo"},
			"system":      sc.system,
		}

		if err := writeJSON(filepath.Join(dir, "scenario.json"), scenarioFile); err != nil {
			return err
		}

		// The edits are written by a person: a scenario exported again keeps them.
		editsFile := filepath.Join(dir, "binding-edits.json")
		if _, err := os.Stat(editsFile); os.IsNotExist(err) {
			if err := writeFile(editsFile, []byte("[]\n")); err != nil {
				return err
			}
		} else if err != nil {
			return err
		}
	}

	return nil
}

// removeQueriesNoLongerRead deletes, from the directory of a document's queries, the files of a query the generation
// does not read now (one that was read by an earlier export, or that the scenario now skips): the Reporter's
// homologation test rejects the rows of a query nothing reads. Only the `<query>.json` files are the tool's.
func removeQueriesNoLongerRead(dir string, read []string) error {
	files, err := filepath.Glob(filepath.Join(dir, "*.json"))
	if err != nil {
		return err
	}

	for _, file := range files {
		if slices.Contains(read, strings.TrimSuffix(filepath.Base(file), ".json")) {
			continue
		}

		if err := os.Remove(file); err != nil {
			return err
		}
	}

	return nil
}

// removeFilesOfDocumentsNoLongerRendered deletes what an earlier export left for a document the scenario does not
// render now: the `<query>.json` files under `queries/<document>/` and `expected/<document>.txt`. The scenario file no
// longer lists the document, so nothing else would ever clean them.
func removeFilesOfDocumentsNoLongerRendered(dir string, rendered []string) error {
	left, err := os.ReadDir(filepath.Join(dir, "queries"))
	if err != nil && !os.IsNotExist(err) {
		return err
	}

	for _, entry := range left {
		if !entry.IsDir() || slices.Contains(rendered, entry.Name()) {
			continue
		}

		if err := removeQueriesNoLongerRead(filepath.Join(dir, "queries", entry.Name()), nil); err != nil {
			return err
		}

		// An empty directory goes with its files; one that holds something else is not the tool's to delete.
		if err := os.Remove(filepath.Join(dir, "queries", entry.Name())); err != nil && !os.IsExist(err) {
			return err
		}
	}

	files, err := filepath.Glob(filepath.Join(dir, "expected", "*.txt"))
	if err != nil {
		return err
	}

	for _, file := range files {
		if slices.Contains(rendered, strings.TrimSuffix(filepath.Base(file), ".txt")) {
			continue
		}

		if err := os.Remove(file); err != nil {
			return err
		}
	}

	return nil
}

func writeJSON(path string, v any) error {
	var buf bytes.Buffer

	enc := json.NewEncoder(&buf)
	enc.SetEscapeHTML(false)
	enc.SetIndent("", "  ")

	if err := enc.Encode(v); err != nil {
		return err
	}

	return writeFile(path, buf.Bytes())
}

func writeFile(path string, data []byte) error {
	if err := os.MkdirAll(filepath.Dir(path), 0o755); err != nil {
		return err
	}

	return os.WriteFile(path, data, 0o644)
}
