// Copyright (c) 2026 Lerian Studio Ltd.
// Use of this source code is governed by the Elastic License 2.0
// that can be found in the LICENSE file.

package main

// extras are the scenarios the proof adds to the ones the repository's homologation
// ships: the same fixture helpers, in cases the byte proof needs and the
// homologation does not carry.
func extras() []scenario {
	both := []string{"ccs0002", "accs005"}
	sys := map[string]string{"batchId": batch}
	hs := table{holder(hMaria, docMaria, "Maria Silva"), holder(hJoao, docJoao, "Joao Souza"), holder(hAna, docAna, "Ana Costa"), holder(hOutra, docOutra, "Outra Pessoa")}

	// The parties of one instrument across the requested period (2026-01-01 to 2026-12-31).
	parties := func() []row {
		return []row{
			titularP(),
			party(docJoao, "Joao Souza", "PRIMARY_HOLDER", "2021-03-01T00:00:00Z", nil),
			party(docPedro, "Pedro Lima", "LEGAL_REPRESENTATIVE", "2022-01-01T00:00:00Z", "2025-12-31T00:00:00Z"),
			party(docLuiza, "Luiza Prado", "RESPONSIBLE_PARTY", "2027-01-05T00:00:00Z", nil),
		}
	}

	var out []scenario

	out = append(out, person("n-pessoa-partes-dentro-e-fora-do-periodo",
		"Sintetico. A pessoa consultada (Maria) e titular de um deposito a vista com um cotitular no periodo (Joao), um procurador cujo vinculo terminou em 2025-12-31, antes do periodo, e uma responsavel cujo vinculo comeca em 2027-01-05, depois dele: so o cotitular sai.",
		both, crm(personPlugin(docMaria, noBlock), baseHolders,
			alias("a1", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", "2020-01-02", nil, "2020-01-02T12:00:00Z", parties()...))))

	out = append(out, person("o-pessoa-consultada-parte-dentro-e-fora-do-periodo",
		"Sintetico. A pessoa consultada (Pedro) foi procurador da conta de Maria ate 2025-12-31 e e cotitular de outra conta de Maria desde 2026-02-01: so a segunda sai, e a primeira fica fora porque o vinculo terminou antes do periodo.",
		both, crm(personPlugin(docPedro, noBlock), baseHolders,
			alias("a1", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", "2020-01-02", nil, "2020-01-02T12:00:00Z",
				titularP(), party(docPedro, "Pedro Lima", "LEGAL_REPRESENTATIVE", "2022-01-01T00:00:00Z", "2025-12-31T00:00:00Z")),
			alias("a2", hMaria, docMaria, "0001", "22222-2", "DEPOSIT", "2021-05-05", nil, "2021-05-05T12:00:00Z",
				titularP(), party(docPedro, "Pedro Lima", "PRIMARY_HOLDER", "2026-02-01T00:00:00Z", nil)))))

	out = append(out, account("p-conta-partes-dentro-e-fora-do-periodo",
		"Sintetico. A conta (agencia 0001, 12345-6) tem o titular, um cotitular no periodo (Joao), um procurador cujo vinculo terminou antes do periodo (Pedro, ate 2025-12-31) e uma responsavel que comeca depois dele (Luiza, 2027-01-05): so o titular e o cotitular saem.",
		"0001", noBlock, alias("a1", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", "2020-01-02", nil, "2020-01-02T12:00:00Z", parties()...)))

	instants := func() row {
		return alias("a1", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", nil, nil, "2026-03-02T01:30:00Z",
			party(docMaria, "Maria Silva", "PRIMARY_HOLDER", "2026-03-02T00:00:00Z", nil),
			party(docJoao, "Joao Souza", "PRIMARY_HOLDER", "2026-03-02T00:00:00Z", nil))
	}

	s := person("q-pessoa-instante-entre-meia-noite-e-3h-utc",
		"Sintetico. A conta de Maria nao tem data de abertura e foi criada as 01:30 UTC de 2026-03-02, que sao 22h30 de 2026-03-01 em Brasilia: o inicio do vinculo sai 2026-03-02, o dia UTC.",
		both, crm(personPlugin(docMaria, noBlock), baseHolders, instants()))
	s.utc00to03 = true
	out = append(out, s)

	c := account("r-conta-instante-entre-meia-noite-e-3h-utc",
		"Sintetico. A conta (agencia 0001, 12345-6) nao tem data de abertura e foi criada as 01:30 UTC de 2026-03-02, que sao 22h30 de 2026-03-01 em Brasilia: o inicio do titular e do cotitular sai 2026-03-02, o dia UTC.",
		"0001", noBlock, instants())
	c.utc00to03 = true
	out = append(out, c)

	// An instrument with no opening date, created after the period (2024): its holder is not in the
	// period, only the representative whose bond the register dates inside it is listed.
	late := account("y-conta-sem-abertura-criada-depois-da-referencia",
		"Sintetico. A conta (agencia 0001, 12345-6) nao tem data de abertura e foi criada em 2025-06-01, depois do periodo pedido (2024): o titular nao entra no periodo e a resposta sai so com o procurador, cujo vinculo o cadastro data em 2024-03-01.",
		"0001", noBlock,
		alias("a1", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", nil, nil, "2025-06-01T12:00:00Z",
			titularP(), party(docPedro, "Pedro Lima", "LEGAL_REPRESENTATIVE", "2024-03-01T00:00:00Z", nil)))
	late.st["plugin_ccs.detail_request_header"] = table{requestHeader("by_account", "2024-01-01", "2024-12-31")}
	out = append(out, late)

	// The same instrument with no party at all: the holder is the only link br-ccs counts (from the beginning of
	// time, as the opening it did not state), so it decides the answer, and the template of today prints nobody.
	bare := func() row {
		return alias("a1", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", nil, nil, "2025-06-01T12:00:00Z")
	}

	underInjunction := account("az-conta-sem-abertura-criada-depois-da-referencia-titular-sob-liminar",
		"Sintetico. A conta (agencia 0001, 12345-6) nao tem data de abertura nem parte alguma e foi criada em 2025-06-01, depois do periodo pedido (2024), e o titular esta sob liminar: o br-ccs conta o vinculo do titular desde sempre, e todo vinculo do periodo esta sob liminar, entao a resposta e SitCt 4.",
		"0001", block(docMaria), bare())
	underInjunction.st["plugin_ccs.detail_request_header"] = table{requestHeader("by_account", "2024-01-01", "2024-12-31")}
	out = append(out, underInjunction)

	alone := account("ba-conta-sem-abertura-criada-depois-da-referencia-sem-pessoa",
		"Sintetico. A conta (agencia 0001, 12345-6) nao tem data de abertura nem parte alguma, foi criada em 2025-06-01, depois do periodo pedido (2024), e o titular nao esta sob liminar: o vinculo do titular conta para o br-ccs, que manda renderizar, e o template nao tem pessoa a listar nos dois lados: os dois recusam.",
		"0001", noBlock, bare())
	alone.st["plugin_ccs.detail_request_header"] = table{requestHeader("by_account", "2024-01-01", "2024-12-31")}
	out = append(out, alone)

	// The closing and the dates of the parties are instants in the CRM, and not always at 00:00 UTC (03:00 UTC is
	// midnight in Brasilia): the file of today writes their UTC day, whatever the hour. The end of Joao's bond falls
	// between 00:00 and 03:00 UTC, so the control that runs today's side in America/Sao_Paulo has a day to change.
	offMidnight := func() row {
		return alias("a1", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", "2026-01-10", "2026-03-05T03:00:00Z", "2026-01-10T12:00:00Z",
			titularP(), party(docJoao, "Joao Souza", "PRIMARY_HOLDER", "2026-03-02T03:00:00Z", "2026-03-09T01:00:00Z"))
	}

	byPersonInstants := person("bd-pessoa-datas-em-instante-fora-da-meia-noite-utc",
		"Sintetico. A conta de Maria (agencia 0001, 12345-6, aberta em 2026-01-10) foi encerrada em 2026-03-05 as 03:00 UTC, que e a meia-noite de Brasilia e nao a meia-noite UTC, e o vinculo do cotitular Joao vai de 2026-03-02 as 03:00 UTC a 2026-03-09 as 01:00 UTC: as datas saem no dia UTC e a geracao nao recusa.",
		both, crm(personPlugin(docMaria, noBlock), baseHolders, offMidnight()))
	byPersonInstants.utc00to03 = true
	out = append(out, byPersonInstants)

	byAccountInstants := account("be-conta-datas-em-instante-fora-da-meia-noite-utc",
		"Sintetico. A conta (agencia 0001, 12345-6, aberta em 2026-01-10) foi encerrada em 2026-03-05 as 03:00 UTC, que e a meia-noite de Brasilia e nao a meia-noite UTC, e o vinculo do cotitular Joao vai de 2026-03-02 as 03:00 UTC a 2026-03-09 as 01:00 UTC: as datas saem no dia UTC e a geracao nao recusa.",
		"0001", noBlock, offMidnight())
	byAccountInstants.utc00to03 = true
	out = append(out, byAccountInstants)

	zoneless := account("bc-conta-abertura-instante-sem-fuso",
		"Sintetico. A abertura da conta (agencia 0001, 12345-6) esta escrita como instante sem fuso (2026-12-08T10:00:00), e o pedido e de 2026-12: o cliente do CRM do br-ccs so aceita um dia ou um instante com fuso (RFC 3339) e recusa o cadastro, e o catalogo recusa a abertura que o contrato nao aceita. Os dois lados recusam a geracao.",
		"0001", noBlock,
		alias("a1", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", "2026-12-08T10:00:00", nil, "2026-12-08T12:00:00Z",
			titularP(), cotitular()))
	out = append(out, zoneless)

	out = append(out, scenario{name: "s-arquivo-conta-sem-registro-de-titular", docs: []string{"accs001"}, system: sys,
		desc: "Sintetico. Maria abriu uma conta em 2026-12-08, e o cadastro de titular dela nao existe: o instrumento aponta um titular que o cadastro nao tem.",
		st: fileStores(nil, nil, nil, table{holder(hJoao, docJoao, "Joao Souza")},
			alias("c1", hMaria, docMaria, "0001", "10001-1", "DEPOSIT", "2026-12-08", nil, "2026-12-08T12:00:00Z",
				party(docMaria, "Maria Silva", "PRIMARY_HOLDER", "2026-12-08T00:00:00Z", nil)))})

	out = append(out, scenario{name: "t-arquivo-conta-sem-numero", docs: []string{"accs001"}, system: sys,
		desc: "Sintetico. O produto ainda nao aprovou a recusa. Maria abriu em 2026-12-08 uma conta sem numero, a unica da agencia dela: hoje a linha sai, e o catalogo recusa a geracao do dia, porque o numero da conta nao tem marcador de vazio.",
		st: fileStores(nil, nil, nil, hs,
			alias("c1", hMaria, docMaria, "0001", "", "DEPOSIT", "2026-12-08", nil, "2026-12-08T12:00:00Z",
				party(docMaria, "Maria Silva", "PRIMARY_HOLDER", "2026-12-08T00:00:00Z", nil)))})

	out = append(out, scenario{name: "u-arquivo-numero-repetido", docs: []string{"accs001"}, system: sys,
		desc: "Sintetico. O produto ainda nao aprovou a recusa. Maria abriu em 2026-12-08 duas contas vivas com o mesmo numero, na mesma agencia: hoje as duas linhas saem, e o catalogo recusa a geracao do dia.",
		st: fileStores(nil, nil, nil, hs,
			alias("c1", hMaria, docMaria, "0001", "10001-1", "DEPOSIT", "2026-12-08", nil, "2026-12-08T12:00:00Z",
				party(docMaria, "Maria Silva", "PRIMARY_HOLDER", "2026-12-08T00:00:00Z", nil)),
			alias("c2", hMaria, docMaria, "0001", "10001-1", "DEPOSIT", "2026-12-08", nil, "2026-12-08T12:00:00Z",
				party(docMaria, "Maria Silva", "PRIMARY_HOLDER", "2026-12-08T00:00:00Z", nil)))})

	out = append(out, scenario{name: "n-arquivo-mesmo-numero-em-duas-agencias", docs: []string{"accs001"}, system: sys,
		desc: "Sintetico. Maria abriu em 2026-12-08 duas contas com o mesmo numero em duas agencias (0001 e 0002): a agencia na chave da conta as mantem separadas, e o arquivo sai como hoje.",
		st: fileStores(nil, nil, nil, hs,
			alias("c1", hMaria, docMaria, "0001", "10001-1", "DEPOSIT", "2026-12-08", nil, "2026-12-08T12:00:00Z",
				party(docMaria, "Maria Silva", "PRIMARY_HOLDER", "2026-12-08T00:00:00Z", nil),
				party(docJoao, "Joao Souza", "PRIMARY_HOLDER", "2026-12-08T00:00:00Z", nil)),
			alias("c2", hMaria, docMaria, "0002", "10001-1", "DEPOSIT", "2026-12-08", nil, "2026-12-08T12:00:00Z",
				party(docMaria, "Maria Silva", "PRIMARY_HOLDER", "2026-12-08T00:00:00Z", nil),
				party(docPedro, "Pedro Lima", "LEGAL_REPRESENTATIVE", "2026-12-08T00:00:00Z", nil)))})

	out = append(out, scenario{name: "o-arquivo-conta-de-pagamento-sem-agencia", docs: []string{"accs001"}, system: sys,
		desc: "Sintetico. Maria abriu em 2026-12-08 uma conta de pagamento sem agencia, com o mesmo numero de uma conta de Ana em outra agencia (0001): o marcador fixo no lugar da agencia da chave a conta de pagamento, e o arquivo sai como hoje.",
		st: fileStores(nil, nil, nil, hs,
			alias("c1", hMaria, docMaria, nil, "10001-1", "PAYMENT", "2026-12-08", nil, "2026-12-08T12:00:00Z",
				party(docMaria, "Maria Silva", "PRIMARY_HOLDER", "2026-12-08T00:00:00Z", nil),
				party(docJoao, "Joao Souza", "PRIMARY_HOLDER", "2026-12-08T00:00:00Z", nil)),
			alias("c2", hAna, docAna, "0001", "10001-1", "DEPOSIT", "2026-12-08", nil, "2026-12-08T12:00:00Z",
				party(docAna, "Ana Costa", "PRIMARY_HOLDER", "2026-12-08T00:00:00Z", nil)))})

	out = append(out, scenario{name: "z-arquivo-duas-contas-sem-numero", docs: []string{"accs001"}, system: sys,
		desc: "Sintetico. O produto ainda nao aprovou a recusa. Maria abriu em 2026-12-08 duas contas sem numero na mesma agencia: hoje as duas linhas saem, e o catalogo recusa a geracao do dia, porque o numero da conta nao tem marcador de vazio.",
		st: fileStores(nil, nil, nil, hs,
			alias("c1", hMaria, docMaria, "0001", "", "DEPOSIT", "2026-12-08", nil, "2026-12-08T12:00:00Z",
				party(docMaria, "Maria Silva", "PRIMARY_HOLDER", "2026-12-08T00:00:00Z", nil)),
			alias("c2", hMaria, docMaria, "0001", "", "DEPOSIT", "2026-12-08", nil, "2026-12-08T12:00:00Z",
				party(docMaria, "Maria Silva", "PRIMARY_HOLDER", "2026-12-08T00:00:00Z", nil)))})

	out = append(out, scenario{name: "x-arquivo-sem-numero-apagada-e-viva", docs: []string{"accs001"}, system: sys,
		desc: "Sintetico. O produto ainda nao aprovou a recusa. Maria tem no espelho o relacionamento aceito desde 2020-05-01, de um instrumento sem numero da agencia 0001 apagado em 2026-12-05, e em 2026-12-08 abriu outro instrumento sem numero na mesma agencia: hoje o arquivo traz o fim do apagado e o inicio do novo, e o catalogo recusa a geracao do dia em vez de juntar os dois instrumentos e deixar o fim do apagado de fora.",
		st: fileStores(
			table{mirrored(docMaria, "F", "2020-05-01", nil)}, nil, nil, hs,
			with(alias("c1", hMaria, docMaria, "0001", "", "DEPOSIT", "2020-05-01", nil, "2020-05-01T12:00:00Z"), "deleted_at", "2026-12-05T10:00:00Z"),
			alias("c2", hMaria, docMaria, "0001", "", "DEPOSIT", "2026-12-08", nil, "2026-12-08T12:00:00Z",
				party(docMaria, "Maria Silva", "PRIMARY_HOLDER", "2026-12-08T00:00:00Z", nil)))})

	// The parties of the instrument stored with the procurator before the co-holder: the
	// file of today prints them in the order the CRM stores them, the file of the catalog in
	// the order of the party's key.
	reversed := func() row {
		return alias("a1", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", "2020-01-02", nil, "2020-01-02T12:00:00Z",
			titularP(), procurad(), cotitular())
	}

	out = append(out, person("v-pessoa-partes-fora-de-ordem",
		"Sintetico. A pessoa consultada (Maria) e titular de um deposito a vista cujo cadastro guarda o procurador (Pedro) antes do cotitular (Joao): as mesmas pessoas saem, e a ordem delas e a do cadastro hoje e a da chave da parte no catalogo.",
		both, crm(personPlugin(docMaria, noBlock), baseHolders, reversed())))

	out = append(out, account("w-conta-partes-fora-de-ordem",
		"Sintetico. A conta (agencia 0001, 12345-6) tem o procurador (Pedro) guardado antes do cotitular (Joao): as mesmas pessoas saem, e a ordem delas e a do cadastro hoje e a da chave da parte no catalogo.",
		"0001", noBlock, reversed()))

	return out
}
