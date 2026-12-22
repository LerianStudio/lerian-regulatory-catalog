// Copyright (c) 2026 Lerian Studio Ltd.
// Use of this source code is governed by the Elastic License 2.0
// that can be found in the LICENSE file.

package main

import (
	"fmt"
	"maps"
	"strings"
)

// The fixture is ONE set of source tables per scenario, in the shape the data
// sources hold them: the br-ccs views of plugin_ccs and the CRM collections of
// plugin_crm, columns written with their dotted path. Both sides of the proof are
// derived from it: the side of today reads the rows as nested documents, the side
// of the catalog reads them through the contract and the binding.
//
// Instants are RFC 3339 in UTC, whole seconds. The CRM keeps the opening date as
// text and every other date as an instant at 00:00 UTC; the br-ccs views keep
// civil days as DATE and are written here as "YYYY-MM-DD".

type row = map[string]any
type table []row
type stores map[string]table

const (
	attempt  = "0b9b6d0e-7c1a-4c55-9f0e-2a9f3b1c4d5e"
	request  = "7d1c2b3a-0000-4000-8000-00000000d001"
	batch    = "5a1f0c2e-3b4d-4e6f-8a7b-9c0d1e2f3a4b"
	config   = "c0ffee00-0000-4000-8000-000000000001"
	partBase = "12345678"
	partDoc  = "12.345.678/0001-90"

	docMaria  = "12345678901"
	docJoao   = "33333333333"
	docPedro  = "44444444444"
	docAna    = "55555555555"
	docEmpr   = "11222333000181"
	docOutra  = "66666666666"
	docLuiza  = "77777777777"
	hMaria    = "11111111-1111-4111-8111-111111111111"
	hEmpresa  = "99999999-9999-4999-8999-999999999999"
	hJoao     = "33333333-3333-4333-8333-333333333333"
	hAna      = "55555555-5555-4555-8555-555555555555"
	hOutra    = "66666666-6666-4666-8666-666666666666"
	hLuiza    = "77777777-7777-4777-8777-777777777777"
	movimento = "2026-12-10"
)

func party(doc, name, role string, start, end any) row {
	return row{"_id": "p-" + doc + "-" + role, "document": doc, "name": name, "role": role, "start_date": start, "end_date": end}
}

// alias is an instrument of the CRM with its related parties.
func alias(id, holder, doc string, branch any, account, typ string, opening, closing any, created string, parties ...row) row {
	docs := []string{}
	for _, p := range parties {
		docs = append(docs, p["document"].(string))
	}

	return row{"_id": id, "holder_id": holder, "account_id": "acc-" + id, "document": doc, "deleted_at": nil,
		"banking_details.branch": branch, "banking_details.account": account, "banking_details.opening_date": opening,
		"banking_details.closing_date": closing, "regulatory_fields.account_type": typ,
		"regulatory_fields.participant_document": partDoc, "created_at": created, "titular_deleted_at": nil,
		"_related_parties": parties, "_related_docs": docs}
}

func holder(id, doc, name string) row {
	return row{"_id": id, "document": doc, "name": name, "type": "NATURAL_PERSON", "created_at": "2019-05-01T12:00:00Z", "deleted_at": nil}
}

func with(r row, kv ...any) row {
	for i := 0; i < len(kv); i += 2 {
		r[kv[i].(string)] = kv[i+1]
	}

	return r
}

var noBlock = table{{"attempt_id": attempt, "document": nil, "document_hash": nil}}

func block(docs ...string) table {
	var r table
	for _, d := range docs {
		r = append(r, row{"attempt_id": attempt, "document": d, "document_hash": strings.Repeat("a", 64)})
	}

	return r
}

func requestHeader(kind, start, end string) row {
	return row{"detail_request_id": request, "request_type": kind, "period_start": start, "period_end": end,
		"num_ctrl_if": "IF20261210000001", "answer_nuop": "12345678202612100000001", "num_ctrl_ccs_or": "CCS20261210000000042",
		"num_remessa_arq": "202612100001", "issuer_cnpj_base": partBase, "destinatario_cnpj_base": "00038166"}
}

// personPlugin is the br-ccs side of a by-person request.
func personPlugin(consulted string, lim table) stores {
	return stores{
		"plugin_ccs.detail_request_queried_party": {{"attempt_id": attempt, "detail_request_id": request, "consulted_document": consulted}},
		"plugin_ccs.detail_request_attempt":       {{"attempt_id": attempt, "detail_request_id": request, "movement_date": movimento}},
		"plugin_ccs.detail_request_header":        {requestHeader("by_person", "2026-01-01", "2026-12-31")},
		"plugin_ccs.detail_injunction_document":   lim,
		"plugin_crm.holders":                      {},
		"plugin_crm.aliases":                      {},
	}
}

// accountPlugin is the br-ccs side of a by-account request: the queried branch and
// account sit in the queried-party view (digits only, as the CCS0003 states them).
func accountPlugin(branch string, lim table) stores {
	return stores{
		"plugin_ccs.detail_request_queried_party": {{"attempt_id": attempt, "detail_request_id": request, "consulted_document": nil,
			"queried_branch": branch, "queried_account": "123456"}},
		"plugin_ccs.detail_request_attempt":     {{"attempt_id": attempt, "detail_request_id": request, "movement_date": movimento}},
		"plugin_ccs.detail_request_header":      {requestHeader("by_account", "2026-01-01", "2026-12-31")},
		"plugin_ccs.detail_injunction_document": lim,
		"plugin_crm.holders":                    {},
		"plugin_crm.aliases":                    {},
	}
}

var (
	cotitular = func() row { return party(docJoao, "Joao Souza", "PRIMARY_HOLDER", "2021-03-01T00:00:00Z", nil) }
	procurad  = func() row { return party(docPedro, "Pedro Lima", "LEGAL_REPRESENTATIVE", "2022-01-01T00:00:00Z", nil) }
	titularP  = func() row { return party(docMaria, "Maria Silva", "PRIMARY_HOLDER", "2020-01-02T00:00:00Z", nil) }
)

func a1() row {
	return alias("a1", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", "2020-01-02", nil, "2020-01-02T12:00:00Z",
		titularP(), cotitular(), procurad())
}

// crm puts the holders and the instruments of the CRM in the stores. In a by-person request each party gets the id the
// Midaz gives it (withListedPartyIds), the one the binding of the two person documents reads; the by-account document
// keeps the ids the scenario wrote.
func crm(s stores, holders table, aliases ...row) stores {
	if headers := s["plugin_ccs.detail_request_header"]; len(headers) == 1 && headers[0]["request_type"] == "by_person" {
		aliases = withListedPartyIds(aliases)
	}

	s["plugin_crm.holders"] = holders
	s["plugin_crm.aliases"] = table(withHolderNames(aliases, holders))

	return s
}

// withHolderNames puts the name of the holder of each instrument beside it, as the join of `holders` of the binding brings
// it (`titular_nome`); an instrument whose holder is not among the holders has none.
func withHolderNames(aliases []row, holders table) []row {
	for _, a := range aliases {
		a["titular_nome"] = nil

		for _, h := range holders {
			if h["_id"] == a["holder_id"] {
				a["titular_nome"] = h["name"]
			}
		}
	}

	return aliases
}

var baseHolders = table{
	holder(hMaria, docMaria, "Maria Silva"),
	holder(hEmpresa, docEmpr, "Empresa X & Cia"),
	holder(hJoao, docJoao, "Joao Souza"),
	holder(hAna, docAna, "Ana Costa"),
	holder(hLuiza, docLuiza, "Luiza Prado"),
}

// withListedPartyIds gives each related party of an instrument the id the Midaz gives it: one of its own, in the
// order the parties are listed. The Midaz makes the id of a party (a UUID v7) when it adds the party, and a party
// added later is added after the others, so the ids grow in the order of the list. The same person listed twice
// with the same role and start is two parties with two ids. A fixture that gave the same id to the same person and
// role would make the two one party.
func withListedPartyIds(aliases []row) []row {
	for _, a := range aliases {
		parties, _ := a["_related_parties"].([]row)
		listed := make([]row, 0, len(parties))

		for i, p := range parties {
			p = maps.Clone(p)
			p["_id"] = fmt.Sprintf("%s-p%02d", a["_id"], i)
			listed = append(listed, p)
		}

		a["_related_parties"] = listed
	}

	return aliases
}

// withPartyIds sets the ids of the related parties of an instrument of the stores, in the order they are listed, as the
// places the ids are made in: the party listed first gets the id of place order[0], and so on. A scenario uses it to
// list the parties in an order other than the one the Midaz gives their ids.
func withPartyIds(st stores, instrument string, order ...int) stores {
	for _, a := range st["plugin_crm.aliases"] {
		if a["_id"] != instrument {
			continue
		}

		parties := a["_related_parties"].([]row)
		for i, p := range parties {
			p["_id"] = fmt.Sprintf("%s-p%02d", instrument, order[i])
		}
	}

	return st
}

// fileStores is the daily file's source: the batch, the accepted mirror, the
// conglomerate and injunction portraits of the day, and the CRM.
func fileStores(mirrored, suppressed, liminares table, holders table, aliases ...row) stores {
	aliases = withListedPartyIds(aliases)

	return stores{
		"plugin_ccs.batch_header": {{"batch_id": batch, "config_id": config, "movement_date": movimento, "issuer_cnpj_base": partBase,
			"destinatario_cnpj_base": "00038166", "ult_num_remessa_arq": "202612090003"}},
		"plugin_ccs.mirror_relationship":          withConfig(mirrored),
		"plugin_ccs.mirror_suppressed":            withConfig(suppressed),
		"plugin_ccs.snapshot_conglomerate":        {{"config_id": config, "movement_date": movimento, "cnpj_base_part": partBase}},
		"plugin_ccs.snapshot_injunction_document": withDay(liminares),
		"plugin_crm.holders":                      holders,
		"plugin_crm.aliases":                      table(aliases),
	}
}

func withConfig(t table) table {
	for _, r := range t {
		r["config_id"] = config
	}

	return t
}

func withDay(t table) table {
	for _, r := range t {
		r["config_id"] = config
		r["movement_date"] = movimento
	}

	return t
}

func mirrored(doc, kind string, start, end any) row {
	return row{"cnpj_base_part": partBase, "document_hash": "h-" + doc, "document": doc, "person_type": kind, "start_date": start, "end_date": end, "qualifier": "N"}
}
