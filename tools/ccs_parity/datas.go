// Copyright (c) 2026 Lerian Studio Ltd.
// Use of this source code is governed by the Elastic License 2.0
// that can be found in the LICENSE file.

package main

// dates are the ACCS001 scenarios whose dates are written the ways the CRM accepts them. The opening
// date is free text in the Midaz: a day, or an RFC 3339 instant with or without an offset. The file of
// today prints the day as written, whatever the offset. The closing date and the dates of the parties are
// instants, and the file of today prints their day in the zone of the process (UTC).
func dates() []scenario {
	sys := map[string]string{"batchId": batch}
	hs := table{holder(hMaria, docMaria, "Maria Silva"), holder(hJoao, docJoao, "Joao Souza"), holder(hAna, docAna, "Ana Costa"), holder(hOutra, docOutra, "Outra Pessoa")}

	opened := func(name, desc, opening string) scenario {
		return scenario{name: name, docs: []string{"accs001"}, system: sys, desc: desc,
			st: fileStores(nil, nil, nil, hs,
				alias("c1", hMaria, docMaria, "0001", "10001-1", "DEPOSIT", opening, nil, "2026-12-08T12:00:00Z",
					party(docMaria, "Maria Silva", "PRIMARY_HOLDER", "2026-12-01T00:00:00Z", nil)))}
	}

	all := scenario{name: "aa-arquivo-datas-escritas-de-varias-formas", docs: []string{"accs001"}, system: sys, utc00to03: true,
		desc: "Sintetico. A atualizacao diaria de 2026-12-10 com as datas escritas de varias formas, e nenhuma recusa o dia. A abertura e texto livre no Midaz: Maria abriu uma conta escrita como instante com fuso, 2026-12-08T22:00:00-03:00 (o dia escrito, 2026-12-08, e o que sai; o dia UTC seria 2026-12-09), Outra a abriu escrita como dia (2026-12-07) e Joao como instante UTC (2026-12-06T00:00:00Z). A conta de Ana, aceita desde 2020-05-01, foi encerrada em 2026-12-05 as 03:00 UTC (meia-noite de Brasilia). O procurador (Pedro) tem o vinculo de 2026-12-02 as 03:00 UTC a 2026-12-09 as 01:00 UTC: os instantes das partes saem no dia UTC.",
		st: fileStores(
			table{mirrored(docAna, "F", "2020-05-01", nil)}, nil, nil, hs,
			alias("c1", hMaria, docMaria, "0001", "10001-1", "DEPOSIT", "2026-12-08T22:00:00-03:00", nil, "2026-12-08T12:00:00Z",
				party(docMaria, "Maria Silva", "PRIMARY_HOLDER", "2026-12-01T00:00:00Z", nil),
				party(docPedro, "Pedro Lima", "LEGAL_REPRESENTATIVE", "2026-12-02T03:00:00Z", "2026-12-09T01:00:00Z")),
			alias("c2", hAna, docAna, "0001", "20002-2", "DEPOSIT", "2020-05-01", "2026-12-05T03:00:00Z", "2020-05-01T12:00:00Z"),
			alias("c3", hOutra, docOutra, "0001", "30003-3", "DEPOSIT", "2026-12-07", nil, "2026-12-07T12:00:00Z"),
			alias("c4", hJoao, docJoao, "0001", "40004-4", "DEPOSIT", "2026-12-06T00:00:00Z", nil, "2026-12-06T12:00:00Z"))}

	closed := scenario{name: "ag-arquivo-encerramento-em-instante-fora-da-meia-noite-utc", docs: []string{"accs001"}, system: sys,
		desc: "Sintetico. A conta de Ana, aceita desde 2020-05-01, foi encerrada em 2026-12-05 as 03:00 UTC, que e a meia-noite de Brasilia e nao a meia-noite UTC: o fim sai 2026-12-05, o dia UTC, e a geracao nao recusa.",
		st: fileStores(table{mirrored(docAna, "F", "2020-05-01", nil)}, nil, nil, hs,
			alias("c2", hAna, docAna, "0001", "20002-2", "DEPOSIT", "2020-05-01", "2026-12-05T03:00:00Z", "2020-05-01T12:00:00Z"))}

	parties := scenario{name: "ah-arquivo-partes-em-instante-fora-da-meia-noite-utc", docs: []string{"accs001"}, system: sys, utc00to03: true,
		desc: "Sintetico. Maria abriu em 2026-12-01 uma conta com o cotitular Joao, cujo vinculo comeca em 2026-12-08 as 03:00 UTC (meia-noite de Brasilia), e o procurador Pedro, de 2026-12-02 as 03:00 UTC a 2026-12-09 as 01:00 UTC (22h de 2026-12-08 em Brasilia): as datas saem no dia UTC, e a geracao nao recusa.",
		st: fileStores(nil, nil, nil, hs,
			alias("c1", hMaria, docMaria, "0001", "10001-1", "DEPOSIT", "2026-12-01", nil, "2026-12-01T12:00:00Z",
				party(docMaria, "Maria Silva", "PRIMARY_HOLDER", "2026-12-01T00:00:00Z", nil),
				party(docJoao, "Joao Souza", "PRIMARY_HOLDER", "2026-12-08T03:00:00Z", nil),
				party(docPedro, "Pedro Lima", "LEGAL_REPRESENTATIVE", "2026-12-02T03:00:00Z", "2026-12-09T01:00:00Z")))}

	return []scenario{
		all,
		opened("ab-arquivo-abertura-escrita-como-dia", "Sintetico. Maria abriu em 2026-12-08 uma conta, e a abertura esta escrita como dia (2026-12-08): o inicio sai 2026-12-08.", "2026-12-08"),
		opened("ac-arquivo-abertura-escrita-como-instante-utc", "Sintetico. Maria abriu uma conta, e a abertura esta escrita como instante na meia-noite UTC (2026-12-08T00:00:00Z): o inicio sai 2026-12-08.", "2026-12-08T00:00:00Z"),
		opened("ad-arquivo-abertura-escrita-como-meia-noite-com-fuso", "Sintetico. Maria abriu uma conta, e a abertura esta escrita como a meia-noite de Brasilia (2026-12-08T00:00:00-03:00, que e 03:00 UTC): o inicio sai 2026-12-08, o dia escrito, e a geracao nao recusa.", "2026-12-08T00:00:00-03:00"),
		opened("ae-arquivo-abertura-escrita-como-22h-com-fuso", "Sintetico. Maria abriu uma conta, e a abertura esta escrita como 22h de Brasilia (2026-12-08T22:00:00-03:00, que e 2026-12-09 01:00 UTC): o inicio sai 2026-12-08, o dia escrito, e nao o dia UTC.", "2026-12-08T22:00:00-03:00"),
		opened("af-arquivo-abertura-escrita-com-fuso-a-leste", "Sintetico. Maria abriu uma conta, e a abertura esta escrita com fuso a leste de Greenwich (2026-12-08T01:00:00+03:00, que e 2026-12-07 22:00 UTC): o inicio sai 2026-12-08, o dia escrito, e nao o dia UTC.", "2026-12-08T01:00:00+03:00"),
		closed,
		parties,
	}
}
