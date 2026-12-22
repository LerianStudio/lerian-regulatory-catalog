// Copyright (c) 2026 Lerian Studio Ltd.
// Use of this source code is governed by the Elastic License 2.0
// that can be found in the LICENSE file.

// Command ccsparity proves, byte by byte, that the file the catalog's template renders
// for the CCS family (CCS0002, CCS0004, ACCS005 and ACCS001) is the file br-ccs delivers
// today, apart from the differences each document's manual declares.
//
// It runs only when the checkouts it needs are named (REPORTER_CHECKOUT and
// BRCCS_CHECKOUT, see run.sh) and is not part of the catalog's CI.
package main

import (
	"bytes"
	"context"
	"encoding/base64"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"io/fs"
	"os"
	"os/exec"
	"path/filepath"
	"slices"
	"strings"

	"github.com/LerianStudio/reporter/v2/pkg/reporter/pongo"
)

var documents = []string{"ccs0002", "accs005", "ccs0004", "accs001"}

type settings struct {
	catalog, brccs, out, work, only, bridgePath, oldOut, export string
	oldOnly                                                     bool
}

func main() {
	var c settings

	flag.StringVar(&c.catalog, "catalog", "", "root of the catalog (default: the checkout this tool lives in)")
	flag.StringVar(&c.brccs, "brccs", os.Getenv("BRCCS_CHECKOUT"), "checkout of br-ccs, read only (default: BRCCS_CHECKOUT)")
	flag.StringVar(&c.out, "out", "", "directory for the tables and diffs (default: ccs-parity-evidence under the work directory)")
	flag.StringVar(&c.work, "work", "", "work directory outside the repository")
	flag.StringVar(&c.only, "only", "", "run one scenario")
	flag.StringVar(&c.bridgePath, "bridge", "", "internal: the built br-ccs bridge")
	flag.StringVar(&c.oldOut, "old-out", "", "internal: write only what today delivers, as JSON, to this file")
	flag.BoolVar(&c.oldOnly, "old-only", false, "internal: render only the side of today")
	flag.StringVar(&c.export, "export", "", "write the homologation scenario of each selected scenario (the rows its queries return and the file the engine generates) under this directory, and stop")
	flag.Parse()

	must(pongo.RegisterAll())

	toolDir, err := os.Getwd()
	must(err)

	if c.catalog == "" {
		c.catalog = filepath.Clean(filepath.Join(toolDir, "..", ".."))
	}

	if c.export != "" {
		must(exportHomologation(c))

		return
	}

	must(refuseEmptySelection(c))

	if c.brccs == "" {
		fatal("BRCCS_CHECKOUT não aponta um checkout do br-ccs")
	}

	if c.work == "" {
		home, _ := os.UserHomeDir()
		c.work = filepath.Join(home, ".cache", "ccs-parity")
	}

	if c.out == "" {
		c.out = filepath.Join(c.work, "evidence")
	}

	b := &bridge{binary: c.bridgePath}
	if c.bridgePath == "" {
		b, err = buildBridge(c.brccs, toolDir, c.work)
		must(err)
	}

	if c.oldOnly {
		must(oldOnly(c, b))

		return
	}

	os.Exit(runAll(c, b, toolDir))
}

func must(err error) {
	if err != nil {
		fatal(err.Error())
	}
}

func fatal(msg string) {
	fmt.Fprintln(os.Stderr, "ccsparity:", msg)
	os.Exit(2)
}

func selected(c settings) []scenario {
	var out []scenario

	for _, sc := range allScenarios() {
		if c.only == "" || c.only == sc.name {
			out = append(out, sc)
		}
	}

	return out
}

// refuseEmptySelection refuses an -only that selects no scenario: a misspelled name would otherwise run only the
// fixed controls, compare no pair and end as a success, having proved nothing.
func refuseEmptySelection(c settings) error {
	if len(selected(c)) > 0 {
		return nil
	}

	var names []string
	for _, sc := range allScenarios() {
		names = append(names, sc.name)
	}

	return fmt.Errorf("-only %q selects no scenario; the scenarios are %s", c.only, strings.Join(names, ", "))
}

func key(sc scenario, doc string) string { return sc.name + "|" + doc }

// oldOnly is the child the zone control runs under another TZ: it renders only the
// side of today and writes it down.
func oldOnly(c settings, b *bridge) error {
	out := map[string]string{}

	for _, sc := range selected(c) {
		for _, doc := range sc.docs {
			o, err := renderOld(context.Background(), b, c.brccs, sc, doc)
			if err != nil {
				return err
			}

			if o.Refusal != "" {
				out[key(sc, doc)] = "refusal:" + o.Refusal
			} else {
				out[key(sc, doc)] = "bytes:" + base64.StdEncoding.EncodeToString(o.Bytes)
			}
		}
	}

	raw, _ := json.Marshal(out)

	return os.WriteFile(c.oldOut, raw, 0o644)
}

// zoneControl renders the side of today again in another process under TZ.
func zoneControl(c settings, b *bridge, tz string) (map[string]string, error) {
	exe, err := os.Executable()
	if err != nil {
		return nil, err
	}

	file := filepath.Join(c.work, "old-"+strings.ReplaceAll(tz, "/", "_")+".json")
	args := []string{"-old-only", "-old-out", file, "-bridge", b.binary, "-brccs", c.brccs, "-catalog", c.catalog, "-work", c.work}

	if c.only != "" {
		args = append(args, "-only", c.only)
	}

	cmd := exec.Command(exe, args...)
	cmd.Env = append(os.Environ(), "TZ="+tz)

	if out, err := cmd.CombinedOutput(); err != nil {
		return nil, fmt.Errorf("zone control %s: %w\n%s", tz, err, out)
	}

	raw, err := os.ReadFile(file)
	if err != nil {
		return nil, err
	}

	var got map[string]string

	return got, json.Unmarshal(raw, &got)
}

func (o oldOutcome) wire() string {
	if o.Refusal != "" {
		return "refusal:" + o.Refusal
	}

	return "bytes:" + base64.StdEncoding.EncodeToString(o.Bytes)
}

type result struct {
	sc      scenario
	doc     string
	old     oldOutcome
	novo    side
	verdict verdict
	// expectedMatch is "sim", "não" or "—" (the scenario is not one the repository
	// ships): the bytes of the catalog side are the repository's own expected file. A
	// "não" fails the run (see failures).
	expectedMatch string
	zone          string // "difere", "igual" or "recusa"
	zoneSP        string // what today delivers in America/Sao_Paulo, as the wire form
}

func runAll(c settings, b *bridge, toolDir string) int {
	manuals := map[string]map[string]approval{}

	for _, doc := range documents {
		raw, err := os.ReadFile(filepath.Join(c.catalog, "br", "bcb", "ccs", doc, "manual.md"))
		must(err)

		m, err := parseManualDiffs(string(raw), doc)
		must(err)

		manuals[doc] = m
	}

	sao, err := zoneControl(c, b, "America/Sao_Paulo")
	must(err)

	var results []result

	for _, sc := range selected(c) {
		for _, doc := range sc.docs {
			results = append(results, one(c, b, sc, doc, manuals[doc], sao[key(sc, doc)]))
		}
	}

	failed := writeEvidence(c, results)
	controlsFailed := runControls(c, b, results, manuals)

	pending, temporary := 0, 0

	for _, r := range results {
		switch r.verdict.State {
		case statePending:
			pending++
		case stateTemporary:
			temporary++
		}
	}

	fmt.Printf("\n%d cenário(s) × documento(s); %d dependem de diferença não aprovada; %d só com diferença aprovada como temporária; %d falhas; %d controles falharam\nevidência: %s\n",
		len(results), pending, temporary, failed, controlsFailed, c.out)

	// The run fails when a scenario fails, one depends on a difference not approved yet, or a control did not fail as
	// it should. A difference approved as temporary is approved: it never makes the run fail by itself.
	if failed > 0 || pending > 0 || controlsFailed > 0 {
		return 1
	}

	return 0
}

func one(c settings, b *bridge, sc scenario, doc string, manual map[string]approval, sao string) result {
	r := result{sc: sc, doc: doc, expectedMatch: "—"}

	o, err := renderOld(context.Background(), b, c.brccs, sc, doc)
	if err != nil {
		r.verdict = fail("lado de hoje: "+err.Error(), "")

		return r
	}

	r.old = o

	novoBytes, err := renderCatalog(c.catalog, sc, doc)
	if err != nil {
		r.novo = side{Refusal: refusalOf(err)}
	} else {
		r.novo = side{Bytes: novoBytes}
	}

	r.expectedMatch = expectedMatchOf(c.catalog, sc, doc, r.novo.Bytes)

	r.verdict = judge(side{Bytes: o.Bytes, Refusal: o.Refusal}, r.novo, sc.declared[doc], manual)

	r.zoneSP = sao

	switch {
	case o.Refusal != "":
		r.zone = "recusa"
	case sao == o.wire():
		r.zone = "igual"
	default:
		r.zone = "difere"
	}

	return r
}

// expectedMatchOf says whether the bytes the catalog side rendered are the expected
// file the repository ships for the scenario and document: "sim", "não", or "—" when
// the repository ships none.
func expectedMatchOf(catalog string, sc scenario, doc string, novo []byte) string {
	want, err := os.ReadFile(expectedPath(catalog, sc, doc))

	switch {
	case errors.Is(err, fs.ErrNotExist):
		return "—"
	case err != nil, !bytes.Equal(want, novo):
		return "não"
	}

	return "sim"
}

func expectedPath(catalog string, sc scenario, doc string) string {
	return filepath.Join(catalog, "tools", "homologation", "ccs", sc.name, "expected", doc+".txt")
}

// failures says why a scenario × document fails the run: a verdict of FALHA, or a
// catalog side that does not reproduce the repository's own expected file (the
// pipeline this tool wires by hand and the fixture it re-declares have then drifted
// from the ones the Reporter's homologation test uses, and the proof would compare
// a file the Reporter does not generate).
func (r result) failures() []string {
	var out []string

	if r.verdict.State == stateFail {
		out = append(out, r.verdict.Why)
	}

	if r.expectedMatch == "não" {
		out = append(out, fmt.Sprintf("o lado do catálogo não reproduz o expected do repositório (tools/homologation/ccs/%s/expected/%s.txt)", r.sc.name, r.doc))
	}

	return out
}

func ids(v verdict) string {
	out := append([]string{}, v.IDs...)
	temporaryListed := false

	if v.State == stateTemporary {
		// IDs hold every approved id, the temporary ones among them: list the final ones, and the temporary ones
		// once, in their own group. With only temporary ones they are the line itself.
		out = out[:0]

		for _, id := range v.IDs {
			if !slices.Contains(v.Temporary, id) {
				out = append(out, id)
			}
		}

		if len(out) == 0 {
			out = append(out, v.IDs...)
			temporaryListed = true
		}
	}

	if v.State == statePending {
		// A temporary difference is in Approved too: it is listed once, with the temporary ones.
		var final []string

		for _, id := range v.Approved {
			if !slices.Contains(v.Temporary, id) {
				final = append(final, id)
			}
		}

		if len(final) > 0 {
			out = append(out, "(aprovadas: "+strings.Join(final, ", ")+")")
		}
	}

	if len(v.Temporary) > 0 && !temporaryListed {
		out = append(out, "(temporárias: "+strings.Join(v.Temporary, ", ")+")")
	}

	return strings.Join(out, ", ")
}

func decodedOrRefusal(b []byte, refusal string) string {
	if refusal != "" {
		return "RECUSA: " + refusal + "\n"
	}

	text, err := decodeUTF16(b)
	if err != nil {
		return "(não decodifica: " + err.Error() + ")\n"
	}

	return text
}

func writeEvidence(c settings, results []result) int {
	must(os.MkdirAll(c.out, 0o755))

	var table strings.Builder

	table.WriteString("| cenário | documento | caminho de hoje | estado | ids | catálogo = expected do repositório | TZ=America/Sao_Paulo (lado de hoje) |\n|---|---|---|---|---|---|---|\n")

	failed := 0

	for _, r := range results {
		fmt.Fprintf(&table, "| %s | %s | %s | %s | %s | %s | %s |\n", r.sc.name, r.doc, r.old.Path, r.verdict.State, ids(r.verdict), r.expectedMatch, r.zone)

		dir := filepath.Join(c.out, r.sc.name)
		must(os.MkdirAll(dir, 0o755))
		must(os.WriteFile(filepath.Join(dir, r.doc+".antigo.txt"), []byte(decodedOrRefusal(r.old.Bytes, r.old.Refusal)), 0o644))
		must(os.WriteFile(filepath.Join(dir, r.doc+".novo.txt"), []byte(decodedOrRefusal(r.novo.Bytes, r.novo.Refusal)), 0o644))

		if r.verdict.Diff != "" || r.verdict.Why != "" {
			must(os.WriteFile(filepath.Join(dir, r.doc+".diff.txt"), []byte(r.verdict.Why+"\n"+r.verdict.Diff), 0o644))
		}

		if r.zone == "difere" {
			utc, _ := decodeUTF16(r.old.Bytes)
			sp := ""

			if raw, err := base64.StdEncoding.DecodeString(strings.TrimPrefix(r.zoneSP, "bytes:")); err == nil {
				sp, _ = decodeUTF16(raw)
			}

			must(os.WriteFile(filepath.Join(dir, r.doc+".fuso.diff.txt"),
				[]byte("lado de hoje: TZ=UTC (-) contra TZ=America/Sao_Paulo (+)\n"+lineDiff(utc, sp)), 0o644))
		}

		if reasons := r.failures(); len(reasons) > 0 {
			failed++

			for _, why := range reasons {
				fmt.Printf("FALHA %s %s: %s\n", r.sc.name, r.doc, why)
			}

			if r.verdict.State == stateFail {
				fmt.Println(r.verdict.Diff)
			}
		}
	}

	must(os.WriteFile(filepath.Join(c.out, "tabela.md"), []byte(table.String()), 0o644))
	fmt.Print(table.String())

	return failed
}
