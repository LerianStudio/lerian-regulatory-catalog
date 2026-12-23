// Copyright (c) 2026 Lerian Studio Ltd.
// Use of this source code is governed by the Elastic License 2.0
// that can be found in the LICENSE file.

package main

import (
	"bytes"
	"context"
	"encoding/base64"
	"encoding/json"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"time"

	"github.com/LerianStudio/lib-observability/v4/log"

	"github.com/LerianStudio/reporter/v2/pkg/reporter/pongo"
)

// The side of today. br-ccs sends the Reporter a request with filters and the
// Reporter renders the template br-ccs uploaded (reporter-templates/<doc>.tpl)
// with the generic path: RenderFromBytes over the rows the sources return, then
// EncodeOutput. Nothing here re-implements br-ccs: the dispatch decision and the
// negative answers come from br-ccs's own packages, run by the bridge (see
// bridge/bridge.go.tmpl), and the template is the file of the checkout.

// oldOutcome is what br-ccs delivers today for one scenario and document.
type oldOutcome struct {
	Bytes   []byte // the encoded file, when there is one
	Refusal string // the refusal, when there is none
	Path    string // "template" or "emissor de negativa do br-ccs"
}

type bridgeResponse struct {
	Outcome    string   `json:"outcome"`
	ByAccount  bool     `json:"byAccount"`
	AccountIDs []string `json:"accountIDs"`
	Situation  string   `json:"situation"`
	Emitted    string   `json:"emitted"`
	Error      string   `json:"error"`
}

// bridge builds the br-ccs side once: the bridge source is overlaid into the
// checkout at build time, so the checkout is never written to.
type bridge struct{ binary string }

func buildBridge(brccs, toolDir, work string) (*bridge, error) {
	if err := os.MkdirAll(work, 0o755); err != nil {
		return nil, err
	}

	overlay := filepath.Join(work, "overlay.json")
	spec := map[string]map[string]string{"Replace": {
		filepath.Join(brccs, "internal", "paritybridge", "main.go"): filepath.Join(toolDir, "bridge", "bridge.go.tmpl"),
	}}

	raw, _ := json.Marshal(spec)
	if err := os.WriteFile(overlay, raw, 0o644); err != nil {
		return nil, err
	}

	binary := filepath.Join(work, "bridge")
	cmd := exec.Command("go", "build", "-overlay", overlay, "-o", binary, "./internal/paritybridge")
	cmd.Dir = brccs
	cmd.Env = append(os.Environ(), "GOWORK=off")

	if out, err := cmd.CombinedOutput(); err != nil {
		return nil, fmt.Errorf("build the br-ccs bridge: %w\n%s", err, out)
	}

	return &bridge{binary: binary}, nil
}

func (b *bridge) call(req map[string]any) (*bridgeResponse, error) {
	raw, err := json.Marshal(req)
	if err != nil {
		return nil, err
	}

	cmd := exec.Command(b.binary)
	cmd.Stdin = bytes.NewReader(raw)

	var stdout, stderr bytes.Buffer

	cmd.Stdout, cmd.Stderr = &stdout, &stderr

	if err := cmd.Run(); err != nil {
		return nil, fmt.Errorf("bridge: %w: %s", err, stderr.String())
	}

	var res bridgeResponse
	if err := json.Unmarshal(stdout.Bytes(), &res); err != nil {
		return nil, err
	}

	return &res, nil
}

// ---- translating the fixture into what each side reads ------------------------

// instantColumns are the columns the CRM keeps as an instant (a BSON date, which
// the Reporter hands to the template as a time.Time in the process's zone). The
// opening date is text in the CRM, and the br-ccs views keep days as DATE, which
// the Reporter hands over as "YYYY-MM-DD".
var instantColumns = map[string]bool{
	"created_at": true, "deleted_at": true, "banking_details.closing_date": true,
	"related_parties.start_date": true, "related_parties.end_date": true,
}

func asInstant(v any) any {
	s, ok := v.(string)
	if !ok || s == "" {
		return v
	}

	t, err := time.Parse(time.RFC3339, s)
	if err != nil {
		return v
	}

	// bson.DateTime.Time() is time.UnixMilli: the zone is the process's own.
	return time.UnixMilli(t.UnixMilli())
}

// nest turns a row with dotted columns into the nested document the CRM returns.
func nest(r row, prefix string) map[string]any {
	out := map[string]any{}

	for key, value := range r {
		if strings.HasPrefix(key, "_related") || strings.HasPrefix(key, "titular_") || key == organizationKey {
			continue
		}

		if key == "_id" {
			out[key] = value

			continue
		}

		full := prefix + key
		if instantColumns[full] {
			value = asInstant(value)
		}

		parts := strings.Split(key, ".")
		node := out

		for _, p := range parts[:len(parts)-1] {
			child, ok := node[p].(map[string]any)
			if !ok {
				child = map[string]any{}
				node[p] = child
			}

			node = child
		}

		node[parts[len(parts)-1]] = value
	}

	return out
}

func nestAlias(a row) map[string]any {
	out := nest(a, "")

	var parties []any

	for _, p := range a["_related_parties"].([]row) {
		parties = append(parties, nest(p, "related_parties."))
	}

	if parties != nil {
		out["related_parties"] = parties
	}

	return out
}

func plainRows(t table) []map[string]any {
	out := make([]map[string]any, 0, len(t))
	for _, r := range t {
		out = append(out, nest(r, ""))
	}

	return out
}

func asString(v any) string {
	if v == nil {
		return ""
	}

	return fmt.Sprint(v)
}

func ptr(v any) *string {
	s := asString(v)
	if s == "" {
		return nil
	}

	return &s
}

func civil(day string) string {
	return day[:10] + "T00:00:00Z"
}

func civilPtr(v any) *string {
	s := asString(v)
	if s == "" {
		return nil
	}

	c := civil(s)

	return &c
}

// The CRM keeps its instruments by organization, and a request reads the organization of the participant it names (the
// issuer's when it names none). The fixture models two: an instrument is in the issuer's organization unless its row
// says another in `_organization`, and a participant other than the issuer is the member of the second.
const (
	organizationKey    = "_organization"
	issuerOrganization = "organization-1"
	memberOrganization = "organization-2"
)

// organizationOf is the organization an instrument of the fixture is in.
func organizationOf(a row) string {
	if org := asString(a[organizationKey]); org != "" {
		return org
	}

	return issuerOrganization
}

// readOrganization is the organization a detail request reads: the one of the participant it names, the issuer's when
// it names none (or names the issuer).
func readOrganization(header row) string {
	if named := asString(header["participant_cnpj_base"]); named != "" && named != partBase {
		return memberOrganization
	}

	return issuerOrganization
}

// readAliases are the instruments a scenario's request reads: those of the organization it reads. A scenario with no
// detail request (a day's file) reads them all.
func readAliases(sc scenario) table {
	all := sc.st["plugin_crm.aliases"]

	headers := sc.st["plugin_ccs.detail_request_header"]
	if len(headers) != 1 {
		return all
	}

	org := readOrganization(headers[0])

	var read table

	for _, a := range all {
		if organizationOf(a) == org {
			read = append(read, a)
		}
	}

	return read
}

// bridgeRequest builds what br-ccs's resolver reads for a detail request: the
// target and the CRM, the mirror and the injunction portrait of the attempt.
func bridgeRequest(sc scenario) map[string]any {
	header := sc.st["plugin_ccs.detail_request_header"][0]
	queried := sc.st["plugin_ccs.detail_request_queried_party"][0]

	var holders, aliases []map[string]any

	for _, h := range sc.st["plugin_crm.holders"] {
		holders = append(holders, map[string]any{"id": h["_id"], "document": h["document"]})
	}

	for _, a := range sc.st["plugin_crm.aliases"] {
		if a["deleted_at"] != nil {
			continue
		}

		var parties []map[string]any

		for _, p := range a["_related_parties"].([]row) {
			parties = append(parties, map[string]any{"document": p["document"], "start": p["start_date"], "end": ptr(p["end_date"])})
		}

		aliases = append(aliases, map[string]any{"id": a["_id"], "org": organizationOf(a), "holderID": a["holder_id"], "accountID": a["account_id"],
			"holderDocument": a["document"], "branch": asString(a["banking_details.branch"]), "account": asString(a["banking_details.account"]),
			"opening": ptr(a["banking_details.opening_date"]), "closing": ptr(a["banking_details.closing_date"]), "parties": parties})
	}

	var blocked []string

	for _, i := range sc.st["plugin_ccs.detail_injunction_document"] {
		if i["document"] != nil {
			blocked = append(blocked, asString(i["document"]))
		}
	}

	var mirror []map[string]any

	for _, m := range sc.st["plugin_ccs.mirror_relationship"] {
		mirror = append(mirror, map[string]any{"start": civil(asString(m["start_date"])), "end": civilPtr(m["end_date"])})
	}

	// The participant the request names is a member of the conglomerate and the one the answer is written for; a request
	// that names none is answered for the issuer, the only member.
	named := asString(header["participant_cnpj_base"])
	members := []map[string]any{{"participant": partBase, "org": issuerOrganization}}
	part := header["issuer_cnpj_base"]

	if named != "" {
		part = named

		if named != partBase {
			members = append(members, map[string]any{"participant": named, "org": memberOrganization})
		}
	}

	return map[string]any{
		"target": map[string]any{
			"configID": config, "participant": named, "byAccount": header["request_type"] == "by_account", "document": asString(queried["consulted_document"]),
			"documentHash": "hash-of-the-queried-document", "branch": asString(queried["queried_branch"]), "account": asString(queried["queried_account"]),
			"periodStart": civilPtr(header["period_start"]), "periodEnd": civilPtr(header["period_end"]),
		},
		"now": "2026-12-10T15:00:00Z", "attempt": "01900000-0000-7000-8000-0000000000a1",
		"members": members,
		"holders": holders, "aliases": aliases, "blocked": blocked, "mirror": mirror,
		"header": map[string]any{"numCtrlIF": header["num_ctrl_if"], "issuer": header["issuer_cnpj_base"], "numCtrlCCSOr": header["num_ctrl_ccs_or"],
			"destinatario": header["destinatario_cnpj_base"], "nuop": header["answer_nuop"], "movement": civil(movimento)},
		"part": part,
	}
}

// todayData is what the sources return to the render of today: the views as rows
// of text and numbers, the CRM as nested documents with instants in the process's
// zone. keep selects the instruments the render is scoped to (every one when nil).
func todayData(sc scenario, keep func(account string) bool) map[string]map[string][]map[string]any {
	data := map[string]map[string][]map[string]any{"plugin_ccs": {}, "plugin_crm": {}}

	for key, t := range sc.st {
		ds, name, _ := strings.Cut(key, ".")

		switch key {
		case "plugin_crm.aliases":
			var rows []map[string]any

			for _, a := range t {
				if keep == nil || keep(asString(a["account_id"])) {
					rows = append(rows, nestAlias(a))
				}
			}

			data[ds][name] = rows
		default:
			data[ds][name] = plainRows(t)
		}
	}

	return data
}

func renderToday(ctx context.Context, tpl []byte, data map[string]map[string][]map[string]any) ([]byte, error) {
	out, encoding, err := pongo.NewTemplateRenderer().RenderFromBytes(ctx, tpl, data, map[string]string{}, log.NewNop())
	if err != nil {
		return nil, err
	}

	return pongo.EncodeOutput(out, encoding, "txt")
}

// refusalOf keeps the first line of an engine error: what the template said.
func refusalOf(err error) string {
	msg := err.Error()
	if i := strings.Index(msg, "\n"); i > 0 {
		msg = msg[:i]
	}

	return msg
}

// renderOld delivers, for a scenario and a document, what br-ccs delivers today.
func renderOld(ctx context.Context, b *bridge, brccs string, sc scenario, doc string) (oldOutcome, error) {
	tpl, err := os.ReadFile(filepath.Join(brccs, "reporter-templates", doc+".tpl"))
	if err != nil {
		return oldOutcome{}, err
	}

	if doc == "accs001" || sc.templateOnly {
		out, err := renderToday(ctx, tpl, todayData(sc, nil))
		if err != nil {
			return oldOutcome{Refusal: refusalOf(err), Path: "template"}, nil
		}

		return oldOutcome{Bytes: out, Path: "template"}, nil
	}

	res, err := b.call(bridgeRequest(sc))
	if err != nil {
		return oldOutcome{}, err
	}

	if res.Error != "" {
		return oldOutcome{Refusal: res.Error, Path: "br-ccs"}, nil
	}

	if res.Outcome == "negative" && doc != "accs005" {
		raw, err := base64.StdEncoding.DecodeString(res.Emitted)
		if err != nil {
			return oldOutcome{}, err
		}

		return oldOutcome{Bytes: raw, Path: "emissor de negativa do br-ccs"}, nil
	}

	keep := func(account string) bool {
		for _, id := range res.AccountIDs {
			if id == account {
				return true
			}
		}

		return false
	}

	path := "template"

	if res.Outcome == "negative" {
		// The ACCS005 has no negative of its own at br-ccs: the template is run over
		// every instrument the person is on, in or out of the period, as it would be
		// if the file form were asked for.
		path = "template (sem emissor de negativa no ACCS005)"
		keep = func(account string) bool {
			return linkedTo(sc, asString(bridgeRequest(sc)["target"].(map[string]any)["document"]), account)
		}
	}

	out, err := renderToday(ctx, tpl, todayData(sc, keep))
	if err != nil {
		return oldOutcome{Refusal: refusalOf(err), Path: path}, nil
	}

	return oldOutcome{Bytes: out, Path: path}, nil
}

// linkedTo reports whether the person is the holder or a related party of the instrument, in the organization the
// request reads.
func linkedTo(sc scenario, document, account string) bool {
	for _, a := range readAliases(sc) {
		if asString(a["account_id"]) != account {
			continue
		}

		if a["document"] == document {
			return true
		}

		for _, p := range a["_related_parties"].([]row) {
			if p["document"] == document {
				return true
			}
		}
	}

	return false
}
