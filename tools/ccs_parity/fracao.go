// Copyright (c) 2026 Lerian Studio Ltd.
// Use of this source code is governed by the Elastic License 2.0
// that can be found in the LICENSE file.

package main

// fractions are the scenarios whose opening date is written with a fraction of a second. The opening is free
// text in the Midaz, and a client that writes it with the toISOString of JavaScript sends
// 2026-12-08T00:00:00.000Z. The file of today prints the day as written; the catalog has to print the same day
// in the four documents, whether the fraction ends in zero or not.
func fractions() []scenario {
	sys := map[string]string{"batchId": batch}
	hs := table{holder(hMaria, docMaria, "Maria Silva"), holder(hJoao, docJoao, "Joao Souza"), holder(hAna, docAna, "Ana Costa"), holder(hOutra, docOutra, "Outra Pessoa")}
	both := []string{"ccs0002", "accs005"}

	forms := []struct {
		id, opening, what string
	}{
		{"ca", "2026-12-08T00:00:00.000Z", "com fracao zero (2026-12-08T00:00:00.000Z, a forma do toISOString do JavaScript)"},
		{"cb", "2026-12-08T00:00:00.123Z", "com fracao que nao termina em zero (2026-12-08T00:00:00.123Z)"},
		{"cc", "2026-12-08T00:00:00.000-03:00", "com fracao zero e fuso (2026-12-08T00:00:00.000-03:00, que e 03:00 UTC)"},
		{"da", "2026-12-08T00:00:00,000Z", "com fracao em virgula (2026-12-08T00:00:00,000Z, que o time.Parse do Go le como o ponto)"},
	}

	var out []scenario

	for _, f := range forms {
		out = append(out, scenario{name: f.id + "-arquivo-abertura-escrita-" + slug(f.opening), docs: []string{"accs001"}, system: sys,
			desc: "Sintetico. Maria abriu uma conta, e a abertura esta escrita " + f.what + ": o inicio sai 2026-12-08, o dia escrito, e a geracao nao recusa.",
			st: fileStores(nil, nil, nil, hs,
				alias("c1", hMaria, docMaria, "0001", "10001-1", "DEPOSIT", f.opening, nil, "2026-12-08T12:00:00Z",
					party(docMaria, "Maria Silva", "PRIMARY_HOLDER", "2026-12-01T00:00:00Z", nil)))})

		out = append(out, person(f.id+"-pessoa-abertura-escrita-"+slug(f.opening),
			"Sintetico. A pessoa consultada (Maria) e titular de um deposito a vista, e a abertura da conta esta escrita "+f.what+": o inicio do titular sai 2026-12-08, o dia escrito, e a geracao nao recusa.",
			both, crm(personPlugin(docMaria, noBlock), baseHolders,
				alias("a1", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", f.opening, nil, "2026-12-08T12:00:00Z", titularP()))))

		out = append(out, account(f.id+"-conta-abertura-escrita-"+slug(f.opening),
			"Sintetico. A conta (agencia 0001, 12345-6) tem um titular, e a abertura esta escrita "+f.what+": o inicio do titular sai 2026-12-08, o dia escrito, e a geracao nao recusa.",
			"0001", noBlock,
			alias("a1", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", f.opening, nil, "2026-12-08T12:00:00Z", titularP())))
	}

	out = append(out, scenario{name: "ce-arquivo-abertura-com-hora-que-nao-existe", docs: []string{"accs001"}, system: sys,
		desc: "Sintetico. Maria abriu uma conta, e a abertura esta escrita com uma hora que nao existe (2026-12-08T25:00:00Z): o `|date` de hoje recusa o texto, e o catalogo o recusa pelo padrao da abertura, porque o `|date` do catalogo le so o dia cortado. Os dois lados recusam a geracao.",
		st: fileStores(nil, nil, nil, hs,
			alias("c1", hMaria, docMaria, "0001", "10001-1", "DEPOSIT", "2026-12-08T25:00:00Z", nil, "2026-12-08T12:00:00Z",
				party(docMaria, "Maria Silva", "PRIMARY_HOLDER", "2026-12-01T00:00:00Z", nil)))})

	out = append(out, scenario{name: "cf-arquivo-abertura-escrita-sem-fuso", docs: []string{"accs001"}, system: sys,
		desc: "Sintetico. Maria abriu uma conta, e a abertura esta escrita como instante sem fuso (2026-12-08T10:00:00): o `|date` de hoje o le e escreve o dia, e o catalogo faz o mesmo, porque o padrao da abertura do ACCS001 aceita o instante sem fuso. Os outros tres documentos o recusam, como o cliente do CRM do br-ccs.",
		st: fileStores(nil, nil, nil, hs,
			alias("c1", hMaria, docMaria, "0001", "10001-1", "DEPOSIT", "2026-12-08T10:00:00", nil, "2026-12-08T12:00:00Z",
				party(docMaria, "Maria Silva", "PRIMARY_HOLDER", "2026-12-01T00:00:00Z", nil)))})

	return out
}

// slug spells an opening as the part of a scenario name that says how it is written.
func slug(opening string) string {
	switch opening {
	case "2026-12-08T00:00:00.000Z":
		return "com-fracao-zero"
	case "2026-12-08T00:00:00.123Z":
		return "com-fracao-nao-zero"
	case "2026-12-08T00:00:00,000Z":
		return "com-fracao-em-virgula"
	default:
		return "com-fracao-zero-e-fuso"
	}
}
