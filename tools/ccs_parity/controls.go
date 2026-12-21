// Copyright (c) 2026 Lerian Studio Ltd.
// Use of this source code is governed by the Elastic License 2.0
// that can be found in the LICENSE file.

package main

import (
	"bytes"
	"context"
	"crypto/sha256"
	"encoding/base64"
	"encoding/hex"
	"fmt"
	"os"
	"path/filepath"
	"regexp"
	"strings"
)

// The controls prove the proof can fail: each one feeds it something wrong and
// demands the failure. A control that does not fail is itself a failure.

type control struct {
	name string
	ok   bool
	note string
}

func find(scs []scenario, name string) (scenario, bool) {
	for _, sc := range scs {
		if sc.name == name {
			return sc, true
		}
	}

	return scenario{}, false
}

// both renders one document on the two sides, for a control to judge. A render that
// fails, or a side that refuses, is not a result a negative control may build on: it
// would "fail as it should" for a reason that is not the one under test.
func both(b *bridge, catalog, brccs string, sc scenario, doc string) (side, side, error) {
	o, err := renderOld(context.Background(), b, brccs, sc, doc)
	if err != nil {
		return side{}, side{}, fmt.Errorf("lado de hoje: %w", err)
	}

	if o.Refusal != "" {
		return side{}, side{}, fmt.Errorf("lado de hoje recusou: %s", o.Refusal)
	}

	n, err := renderCatalog(catalog, sc, doc)
	if err != nil {
		return side{}, side{}, fmt.Errorf("lado do catálogo: %w", err)
	}

	return side{Bytes: o.Bytes}, side{Bytes: n}, nil
}

func renderFailed(name string, err error) control {
	return control{name: name, ok: false, note: "o controle não chegou a rodar: " + err.Error()}
}

// the reasons a negative control must give: the control passes only for the reason it tests.
const (
	reasonUndeclared = "os arquivos diferem fora das diferenças declaradas"
	reasonNotOccurs  = "não ocorre como declarada"
)

func runControls(c settings, b *bridge, results []result, manuals map[string]map[string]bool) int {
	var controls []control

	scs := allScenarios()

	// 1. The zone: the scenarios with an instant between 00:00 and 03:00 UTC must
	// differ when the side of today runs in America/Sao_Paulo.
	for _, r := range results {
		if !r.sc.utc00to03 || r.old.Refusal != "" {
			continue
		}

		controls = append(controls, control{
			name: fmt.Sprintf("fuso: %s %s difere em America/Sao_Paulo", r.sc.name, r.doc),
			ok:   r.zone == "difere", note: "lado de hoje em UTC casa com o catálogo; em America/Sao_Paulo: " + r.zone})
	}

	// 2. A template mutant, in a copy, makes an IGUAL scenario fail: one in the
	// catalog's template, one in today's.
	controls = append(controls, mutantControls(c, b, scs, manuals)...)

	// 3. A declared difference with an id the manual does not list fails; so does one
	// that does not occur.
	if sc, ok := find(scs, "d-pessoa-liminar-com-conta"); ok {
		old, novo, err := both(b, c.catalog, c.brccs, sc, "ccs0002")
		if err != nil {
			controls = append(controls, renderFailed("controles de declaração (cenário d, ccs0002)", err))
		} else {
			v := judge(old, novo, []declared{{ID: "id-que-nao-existe", De: "<TpVinc>1</TpVinc>", Para: "<TpVinc>2</TpVinc>", N: 1}}, manuals["ccs0002"])
			controls = append(controls, control{name: "id declarado que o manual não lista falha", ok: v.State == stateFail && strings.Contains(v.Why, "id-que-nao-existe") && strings.Contains(v.Why, "não está na seção"), note: v.Why})

			v = judge(old, novo, []declared{{ID: "cotitular-codigo-2", De: "<TpVinc>1</TpVinc>", Para: "<TpVinc>2</TpVinc>", N: 1}}, manuals["ccs0002"])
			controls = append(controls, control{name: "diferença declarada que não ocorre falha", ok: v.State == stateFail && strings.Contains(v.Why, reasonNotOccurs), note: v.Why})

			v = judge(old, novo, nil, manuals["ccs0002"])
			controls = append(controls, control{name: "o mesmo cenário sem declarar nada é IGUAL (a base dos controles)", ok: v.State == stateEqual, note: v.State})
		}
	}

	// 4. A difference nobody declared fails: the catalog scenario with its declaration removed.
	if sc, ok := find(scs, "a-pessoa-resposta-normal"); ok {
		old, novo, err := both(b, c.catalog, c.brccs, sc, "ccs0002")
		if err != nil {
			controls = append(controls, renderFailed("diferença não declarada falha", err))
		} else {
			v := judge(old, novo, nil, manuals["ccs0002"])
			controls = append(controls, control{name: "diferença não declarada falha", ok: v.State == stateFail && strings.Contains(v.Why, reasonUndeclared), note: v.Why})
		}
	}

	// 5. The bridge is br-ccs: with the header of br-ccs's own goldens it emits the bytes the goldens pin.
	controls = append(controls, goldenControls(c, b)...)

	var out strings.Builder

	failed := 0

	for _, k := range controls {
		mark := "ok"
		if !k.ok {
			mark = "FALHOU"
			failed++
		}

		fmt.Fprintf(&out, "- %s: %s. %s\n", mark, k.name, k.note)
	}

	_ = os.MkdirAll(c.out, 0o755)
	_ = os.WriteFile(filepath.Join(c.out, "controles.md"), []byte(out.String()), 0o644)

	fmt.Printf("\ncontroles\n%s", out.String())

	return failed
}

func copyFile(from, to string) error {
	raw, err := os.ReadFile(from)
	if err != nil {
		return err
	}

	if err := os.MkdirAll(filepath.Dir(to), 0o755); err != nil {
		return err
	}

	return os.WriteFile(to, raw, 0o644)
}

func mutantControls(c settings, b *bridge, scs []scenario, manuals map[string]map[string]bool) []control {
	var out []control

	sc, ok := find(scs, "d-pessoa-liminar-com-conta")
	if !ok {
		return nil
	}

	root := filepath.Join(c.work, "mutants")
	_ = os.RemoveAll(root)

	const literal, mutated = "<DomSist>MES01</DomSist>", "<DomSist>MES02</DomSist>"

	// the catalog's template
	for _, f := range []string{"template.tpl", "contract.yaml", "binding.example.yaml"} {
		_ = copyFile(filepath.Join(c.catalog, "br", "bcb", "ccs", "ccs0002", f), filepath.Join(root, "catalog", "br", "bcb", "ccs", "ccs0002", f))
	}

	tpl := filepath.Join(root, "catalog", "br", "bcb", "ccs", "ccs0002", "template.tpl")
	raw, _ := os.ReadFile(tpl)

	if !bytes.Contains(raw, []byte(literal)) {
		return []control{{name: "mutante do template do catálogo", ok: false, note: "o literal a mutar não está no template"}}
	}

	_ = os.WriteFile(tpl, bytes.Replace(raw, []byte(literal), []byte(mutated), 1), 0o644)

	const nameCatalog = "mutante no template do catálogo (DomSist MES01 → MES02) faz o cenário IGUAL falhar"

	if old, novo, err := both(b, filepath.Join(root, "catalog"), c.brccs, sc, "ccs0002"); err != nil {
		out = append(out, renderFailed(nameCatalog, err))
	} else {
		v := judge(old, novo, nil, manuals["ccs0002"])
		out = append(out, control{name: nameCatalog,
			ok: v.State == stateFail && strings.Contains(v.Why, reasonUndeclared) && strings.Contains(v.Diff, "MES02"), note: v.Why})
	}

	// today's template
	tpl = filepath.Join(root, "brccs", "reporter-templates", "ccs0002.tpl")
	_ = copyFile(filepath.Join(c.brccs, "reporter-templates", "ccs0002.tpl"), tpl)
	raw, _ = os.ReadFile(tpl)
	_ = os.WriteFile(tpl, bytes.Replace(raw, []byte(literal), []byte(mutated), 1), 0o644)

	const nameToday = "mutante no template de hoje (DomSist MES01 → MES02) faz o cenário IGUAL falhar"

	if old, novo, err := both(b, c.catalog, filepath.Join(root, "brccs"), sc, "ccs0002"); err != nil {
		out = append(out, renderFailed(nameToday, err))
	} else {
		v := judge(old, novo, nil, manuals["ccs0002"])
		out = append(out, control{name: nameToday,
			ok: v.State == stateFail && strings.Contains(v.Why, reasonUndeclared) && strings.Contains(v.Diff, "MES02"), note: v.Why})
	}

	return out
}

var goldenTag = regexp.MustCompile(`<(NumCtrlIF|CNPJBaseEntRespons|NumCtrlCCSOr|IdentdDestinatario|NUOp|DtMovto|CNPJBasePart)>([^<]*)<`)

// goldenControls runs the bridge on the data of br-ccs's own goldens of the two
// negative answers (the checkout pins their sha256) and demands the same bytes.
func goldenControls(c settings, b *bridge) []control {
	var out []control

	for _, g := range []struct{ file, name string }{
		{"CCS0002-negative-by-person.golden", "por pessoa, SitInfDett 02"},
		{"CCS0004-negative-by-account.golden", "por conta, SitCt 2"},
	} {
		raw, err := os.ReadFile(filepath.Join(c.brccs, "tests", "parity", "baseline", "bacen", g.file))
		if err != nil {
			out = append(out, control{name: "golden do br-ccs: " + g.name, ok: false, note: err.Error()})

			continue
		}

		text := string(raw)
		sum := regexp.MustCompile(`(?m)^sha256:\s+([0-9a-f]{64})`).FindStringSubmatch(text)
		fields := map[string]string{}

		for _, m := range goldenTag.FindAllStringSubmatch(text, -1) {
			fields[m[1]] = m[2]
		}

		if sum == nil || len(fields) < 6 {
			out = append(out, control{name: "golden do br-ccs: " + g.name, ok: false, note: "não leu o sha256 e os campos do golden"})

			continue
		}

		byAccount := strings.Contains(g.file, "CCS0004")
		req := map[string]any{
			"target": map[string]any{"configID": config, "byAccount": byAccount, "document": "12345678901", "documentHash": "x",
				"branch": "0001", "account": "123456", "periodStart": "2026-01-01T00:00:00Z", "periodEnd": "2026-12-31T00:00:00Z"},
			"now": "2026-12-10T15:00:00Z", "attempt": "01900000-0000-7000-8000-0000000000a1",
			"members": []map[string]any{{"participant": partBase, "org": "organization-1"}},
			"header": map[string]any{"numCtrlIF": fields["NumCtrlIF"], "issuer": fields["CNPJBaseEntRespons"], "numCtrlCCSOr": fields["NumCtrlCCSOr"],
				"destinatario": fields["IdentdDestinatario"], "nuop": fields["NUOp"], "movement": fields["DtMovto"] + "T00:00:00Z"},
			"part": fields["CNPJBasePart"],
		}

		res, err := b.call(req)
		if err != nil || res.Error != "" || res.Emitted == "" {
			out = append(out, control{name: "golden do br-ccs: " + g.name, ok: false, note: fmt.Sprint(err, res)})

			continue
		}

		emitted, _ := base64.StdEncoding.DecodeString(res.Emitted)
		digest := sha256.Sum256(emitted)
		got := hex.EncodeToString(digest[:])

		out = append(out, control{name: "a ponte emite os bytes do golden do br-ccs: " + g.name, ok: got == sum[1],
			note: fmt.Sprintf("sha256 %s…, golden %s…", got[:12], sum[1][:12])})
	}

	return out
}
