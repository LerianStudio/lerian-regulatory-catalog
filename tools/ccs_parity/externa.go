// Copyright (c) 2026 Lerian Studio Ltd.
// Use of this source code is governed by the Elastic License 2.0
// that can be found in the LICENSE file.

package main

// The example binding that reads a customer's own account base beside the Midaz
// (binding.base-externa.example.yaml) has no counterpart at the br-ccs of today: the
// file of today reads the Midaz only. So there is no side of today to compare with, and
// these scenarios are rendered on the side of the catalog alone, to show what the union
// of the two sources does with the key of the account.

const externalBinding = "binding.base-externa.example.yaml"

// externalLink is one row of the account base's `vinculo` table with the columns the
// binding joins in from `conta` and `pessoa` already beside it, as the source answers
// the read.
func externalLink(id, account, person, kind string, start, end any, branch any, number string, accountType string, opening any) row {
	docs := map[string]string{"p-maria": docMaria, "p-joao": docJoao, "p-pedro": docPedro, "p-sem-documento": "", "p-sem-documento-2": "", "p-alfa": docAlfaWritten}
	names := map[string]string{"p-maria": "Maria Silva", "p-joao": "Joao Souza", "p-pedro": "Pedro Lima", "p-sem-documento": "Sem Documento Um", "p-sem-documento-2": "Sem Documento Dois", "p-alfa": "Empresa Alfa Ltda"}

	return row{"id": id, "conta_id": account, "pessoa_id": person, "tipo_vinculo": kind, "data_inicio": start, "data_fim": end,
		"excluido_em": nil, "conta_instituicao": partBase, "conta_excluida": nil, "conta_migrada": nil,
		"pessoa_documento": docs[person], "pessoa_nome": names[person],
		"conta_agencia": branch, "conta_numero": number, "conta_tipo": accountType, "conta_abertura": opening, "conta_encerramento": nil}
}

func externalAccount(id string) row {
	return row{"id": id, "instituicao_cnpj_base": partBase, "excluida_em": nil, "migrada_em": nil}
}

// externalNumbered is an account of the base with the number a by-account request names.
func externalNumbered(id, number string) row {
	r := externalAccount(id)
	r["numero_conta"] = number

	return r
}

// externalScenario puts the Midaz rows and the account base rows side by side for a by-person request.
func externalScenario(name, desc string, consulted string, midaz []row, accounts []row, links []row) scenario {
	s := crm(personPlugin(consulted, noBlock), baseHolders, midaz...)
	s["ccs_base_externa.conta"] = table(accounts)
	s["ccs_base_externa.vinculo"] = table(links)

	return scenario{name: name, desc: desc, docs: []string{"ccs0002", "accs005"}, system: map[string]string{"attemptId": attempt}, st: s}
}

// underInjunction puts the documents under injunction in the portrait of the attempt.
func underInjunction(sc scenario, docs ...string) scenario {
	sc.st["plugin_ccs.detail_injunction_document"] = block(docs...)

	return sc
}

// externalScenarios are the union of the Midaz and the account base on the key of the account.
func externalScenarios() []scenario {
	holder := func(id, account string, branch any, number, typ string) row {
		return externalLink(id, account, "p-maria", "PRIMARY_HOLDER", "2020-01-02", nil, branch, number, typ, "2020-01-02")
	}

	return []scenario{
		externalScenario("ea-mesma-conta-nas-duas-fontes",
			"Sintetico. A conta de Maria (agencia 0001, 12345-6) esta no Midaz e na base externa: a uniao e uma conta so, um BDV.",
			docMaria,
			[]row{alias("m1", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", "2020-01-02", nil, "2020-01-02T12:00:00Z", titularP())},
			[]row{externalAccount("e1")},
			[]row{holder("v1", "e1", "0001", "12345-6", "DEPOSIT")}),

		externalScenario("eb-mesmo-numero-em-agencias-diferentes-nas-duas-fontes",
			"Sintetico. Maria tem o numero 12345-6 na agencia 0002 do Midaz e na agencia 0001 da base externa: sao duas contas, dois BDVs.",
			docMaria,
			[]row{alias("m1", hMaria, docMaria, "0002", "12345-6", "DEPOSIT", "2021-03-04", nil, "2021-03-04T12:00:00Z", titularP())},
			[]row{externalAccount("e1")},
			[]row{holder("v1", "e1", "0001", "12345-6", "DEPOSIT")}),

		externalScenario("ec-conta-de-pagamento-sem-agencia-nas-duas-fontes",
			"Sintetico. A conta de pagamento de Maria (sem agencia, 55555-5) esta no Midaz e na base externa: a uniao e uma conta so, um BDV sem AgIF.",
			docMaria,
			[]row{alias("m1", hMaria, docMaria, nil, "55555-5", "PAYMENT", "2020-01-02", nil, "2020-01-02T12:00:00Z", titularP())},
			[]row{externalAccount("e1")},
			[]row{holder("v1", "e1", nil, "55555-5", "PAYMENT")}),

		externalScenario("ed-mesma-conta-com-agencia-numa-fonte-e-sem-na-outra",
			"Sintetico. O mesmo numero (55555-5) esta no Midaz sem agencia e na base externa com a agencia 0001: a chave tem agencias diferentes, e saem duas contas.",
			docMaria,
			[]row{alias("m1", hMaria, docMaria, nil, "55555-5", "PAYMENT", "2020-01-02", nil, "2020-01-02T12:00:00Z", titularP())},
			[]row{externalAccount("e1")},
			[]row{holder("v1", "e1", "0001", "55555-5", "DEPOSIT")}),

		externalScenario("ee-parte-da-base-externa-em-conta-de-mesmo-numero",
			"Sintetico. A conta 12345-6 da agencia 0001 e do Midaz e a da agencia 0002 e da base externa, com um procurador (Pedro) so nesta: a parte se liga a conta da sua agencia e nao a outra.",
			docMaria,
			[]row{alias("m1", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", "2020-01-02", nil, "2020-01-02T12:00:00Z", titularP())},
			[]row{externalAccount("e1")},
			[]row{holder("v1", "e1", "0002", "12345-6", "DEPOSIT"),
				externalLink("v2", "e1", "p-pedro", "LEGAL_REPRESENTATIVE", "2022-01-01", nil, "0002", "12345-6", "DEPOSIT", "2020-01-02")}),

		// With the account base beside the Midaz every account goes through the union, whose key is the branch and
		// the number: an account with no number has no key, and the union refuses, whichever source holds it.
		externalScenario("ef-conta-sem-numero-no-midaz-com-a-base-externa",
			"Sintetico. A conta de outros investimentos de Maria no Midaz (agencia 0001) nao tem numero, e a base externa tem outra conta dela: a uniao recusa a conta sem numero.",
			docMaria,
			[]row{alias("m1", hMaria, docMaria, "0001", "", "OTHER_FINANCIAL_INVESTMENTS", "2020-01-02", nil, "2020-01-02T12:00:00Z", titularP())},
			[]row{externalAccount("e1")},
			[]row{holder("v1", "e1", "0002", "12345-6", "DEPOSIT")}),

		externalScenario("eg-conta-sem-numero-na-base-externa",
			"Sintetico. A conta de outros investimentos de Maria na base externa (agencia 0001) nao tem numero, e o Midaz tem outra conta dela: a uniao recusa a conta sem numero.",
			docMaria,
			[]row{alias("m1", hMaria, docMaria, "0002", "12345-6", "DEPOSIT", "2021-03-04", nil, "2021-03-04T12:00:00Z", titularP())},
			[]row{externalAccount("e1")},
			[]row{holder("v1", "e1", "0001", "", "OTHER_FINANCIAL_INVESTMENTS")}),

		// The holder links that ended. The base keeps the holder of each era on its own link; the answer reads the
		// current holder only (or, with none, the one ended link). A holder link that ended inside the requested
		// period (2026-01-01 to 2026-12-31) and that the answer would not carry is refused, never answered wrong.
		externalScenario("eh-ex-titular-por-vinculo-encerrado-no-periodo",
			"Sintetico. Maria foi titular da conta 99999-9 da base externa de 2026-02-01 a 2026-06-30, dentro do periodo, e Joao e o titular desde 2026-07-01: a pessoa consultada so tem esse vinculo encerrado, e a conta nao tem nada no Midaz. Hoje a resposta sai SitInfDettPessoa 02; agora a geracao e recusada.",
			docMaria, nil, []row{externalAccount("e1")},
			[]row{externalLink("v1", "e1", "p-maria", "PRIMARY_HOLDER", "2026-02-01", "2026-06-30", "0003", "99999-9", "DEPOSIT", "2020-01-02"),
				externalLink("v2", "e1", "p-joao", "PRIMARY_HOLDER", "2026-07-01", nil, "0003", "99999-9", "DEPOSIT", "2020-01-02")}),

		externalScenario("ei-ex-titular-por-vinculo-encerrado-antes-do-periodo",
			"Sintetico. Maria foi titular da conta 99999-9 da base externa ate 2025-12-31, antes do periodo, e tem um deposito vigente no Midaz: o vinculo encerrado nao cai no periodo e a resposta sai como sempre, so com o deposito do Midaz.",
			docMaria,
			[]row{alias("m1", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", "2020-01-02", nil, "2020-01-02T12:00:00Z", titularP())},
			[]row{externalAccount("e1")},
			[]row{externalLink("v1", "e1", "p-maria", "PRIMARY_HOLDER", "2020-01-02", "2025-12-31", "0003", "99999-9", "DEPOSIT", "2020-01-02"),
				externalLink("v2", "e1", "p-joao", "PRIMARY_HOLDER", "2026-01-01", nil, "0003", "99999-9", "DEPOSIT", "2020-01-02")}),

		externalScenario("ej-titular-vigente-na-base-externa",
			"Sintetico. Maria e a titular vigente da conta 99999-9 da base externa, sem vinculo encerrado: a resposta sai como sempre.",
			docMaria, nil, []row{externalAccount("e1")},
			[]row{externalLink("v1", "e1", "p-maria", "PRIMARY_HOLDER", "2020-01-02", nil, "0003", "99999-9", "DEPOSIT", "2020-01-02")}),

		externalScenario("ep-ex-titular-que-a-conta-responde-por-outro-vinculo",
			"Sintetico. Maria foi titular da conta 99999-9 da base externa de 2026-02-01 a 2026-06-30, sem sucessor, e e a representante legal dela desde 2026-07-01: a conta chega a `contas` pelo vinculo de representante, o titular encerrado e o dela, e a resposta a traz como titular do periodo. O vinculo encerrado cai no periodo e e respondido, entao a geracao nao e recusada.",
			docMaria, nil, []row{externalAccount("e1")},
			[]row{externalLink("v1", "e1", "p-maria", "PRIMARY_HOLDER", "2026-02-01", "2026-06-30", "0003", "99999-9", "DEPOSIT", "2020-01-02"),
				externalLink("v2", "e1", "p-maria", "LEGAL_REPRESENTATIVE", "2026-07-01", nil, "0003", "99999-9", "DEPOSIT", "2020-01-02")}),

		underInjunction(externalScenario("ek-ex-titular-sob-liminar-por-vinculo-encerrado-no-periodo",
			"Sintetico. O mesmo vinculo encerrado no periodo do eh, com a pessoa consultada sob liminar: a resposta e SitInfDettPessoa 01 e nenhuma informacao da pessoa sai, com ou sem a conta do vinculo encerrado, e a geracao nao e recusada. Sem a conta o arquivo tem um grupo 01 a menos por BDV do periodo; aqui a pessoa nao tem outro BDV, e o ramo sem BDV imprime um so.",
			docMaria, nil, []row{externalAccount("e1")},
			[]row{externalLink("v1", "e1", "p-maria", "PRIMARY_HOLDER", "2026-02-01", "2026-06-30", "0003", "99999-9", "DEPOSIT", "2020-01-02"),
				externalLink("v2", "e1", "p-joao", "PRIMARY_HOLDER", "2026-07-01", nil, "0003", "99999-9", "DEPOSIT", "2020-01-02")}), docMaria),

		// The people of the account base can have no document (`pessoa.documento` is empty for the holder of a special
		// account). The document is part of the key of the parties and has no marker, so the union refuses the party.
		externalScenario("eq-parte-sem-documento-fora-do-periodo-na-base-externa",
			"Sintetico. Maria e a titular da conta 99999-9 da base externa, com um procurador no periodo (Pedro) e uma responsavel sem documento cujo vinculo terminou em 2025-12-31, antes do periodo: a responsavel nao sai do arquivo, mas a uniao das duas fontes exige o documento na chave e recusa a geracao.",
			docMaria, nil, []row{externalAccount("e1")},
			[]row{externalLink("v1", "e1", "p-maria", "PRIMARY_HOLDER", "2020-01-02", nil, "0003", "99999-9", "DEPOSIT", "2020-01-02"),
				externalLink("v2", "e1", "p-pedro", "LEGAL_REPRESENTATIVE", "2022-01-01", nil, "0003", "99999-9", "DEPOSIT", "2020-01-02"),
				externalLink("v3", "e1", "p-sem-documento", "RESPONSIBLE_PARTY", "2020-02-01", "2025-12-31", "0003", "99999-9", "DEPOSIT", "2020-01-02")}),

		externalScenario("er-duas-partes-sem-documento-uma-no-periodo-na-base-externa",
			"Sintetico. A conta de Maria na base externa tem duas responsaveis sem documento com o mesmo papel e o mesmo inicio, uma encerrada antes do periodo e outra aberta: a uniao das duas fontes recusa a geracao.",
			docMaria, nil, []row{externalAccount("e1")},
			[]row{externalLink("v1", "e1", "p-maria", "PRIMARY_HOLDER", "2020-01-02", nil, "0003", "99999-9", "DEPOSIT", "2020-01-02"),
				externalLink("v2", "e1", "p-sem-documento", "RESPONSIBLE_PARTY", "2020-02-01", "2025-12-31", "0003", "99999-9", "DEPOSIT", "2020-01-02"),
				externalLink("v3", "e1", "p-sem-documento-2", "RESPONSIBLE_PARTY", "2020-02-01", nil, "0003", "99999-9", "DEPOSIT", "2020-01-02")}),

		// The documents of the people are written by the account base as they came, as the Midaz writes them, and the
		// contract makes them canonical before the injunction is looked up, whichever source the row came from.
		underInjunction(externalScenario("es-parte-sob-liminar-em-minusculas-na-base-externa",
			"Sintetico. Maria e a titular da conta 99999-9 da base externa, e a empresa Alfa (CNPJ alfanumerico 12ABC34501DE35 no retrato de liminares) e a responsavel dela, com o documento gravado em minusculas na base: a parte sob liminar sai como SitInfDettVincd 01, sem o nome nem o documento.",
			docMaria, nil, []row{externalAccount("e1")},
			[]row{externalLink("v1", "e1", "p-maria", "PRIMARY_HOLDER", "2020-01-02", nil, "0003", "99999-9", "DEPOSIT", "2020-01-02"),
				externalLink("v2", "e1", "p-alfa", "RESPONSIBLE_PARTY", "2022-01-01", nil, "0003", "99999-9", "DEPOSIT", "2020-01-02")}), docAlfa),
	}
}

// docAlfaWritten is the alphanumeric CNPJ of docAlfa as the account base wrote it, in lower case.
const docAlfaWritten = "12abc34501de35"

// externalPeople are the people the account base keeps (the table `pessoa`).
func externalPeople() table {
	return table{
		{"id": "p-maria", "documento": docMaria, "nome": "Maria Silva"},
		{"id": "p-joao", "documento": docJoao, "nome": "Joao Souza"},
		{"id": "p-pedro", "documento": docPedro, "nome": "Pedro Lima"},
		{"id": "p-sem-documento", "documento": "", "nome": "Sem Documento Um"},
		{"id": "p-sem-documento-2", "documento": "", "nome": "Sem Documento Dois"},
		{"id": "p-alfa", "documento": docAlfaWritten, "nome": "Empresa Alfa Ltda"},
	}
}

// externalAccountScenario puts the Midaz rows and the account base rows side by side for a by-account request
// of the branch 0001 and the account 12345-6, over the period start to end.
func externalAccountScenario(name, desc, start, end string, accounts, links []row) scenario {
	s := crm(accountPlugin("0001", noBlock), baseHolders)
	s["plugin_ccs.detail_request_header"] = table{requestHeader("by_account", start, end)}
	s["ccs_base_externa.conta"] = table(accounts)
	s["ccs_base_externa.vinculo"] = table(links)
	s["ccs_base_externa.pessoa"] = externalPeople()

	return scenario{name: name, desc: desc, docs: []string{"ccs0004"}, system: map[string]string{"attemptId": attempt}, st: s}
}

// externalAccountScenarios are the by-account answers over holder links that ended.
func externalAccountScenarios() []scenario {
	changed := func(start, end string) (string, string, []row, []row) {
		return start, end, []row{externalNumbered("e1", "123456")},
			[]row{externalLink("v1", "e1", "p-maria", "PRIMARY_HOLDER", "2020-01-02", "2024-08-31", "0001", "12345-6", "DEPOSIT", "2020-01-02"),
				externalLink("v2", "e1", "p-joao", "PRIMARY_HOLDER", "2024-09-01", nil, "0001", "12345-6", "DEPOSIT", "2020-01-02")}
	}

	oldStart, oldEnd, accounts, links := changed("2024-01-01", "2024-12-31")
	curStart, curEnd, _, _ := changed("2026-01-01", "2026-12-31")

	return []scenario{
		externalAccountScenario("el-conta-trocou-de-titular-pedido-do-periodo-antigo",
			"Sintetico. A conta 12345-6 da base externa teve Maria como titular ate 2024-08-31 e Joao desde 2024-09-01, e o pedido e do periodo de 2024: a resposta traria so Joao, sem Maria, que era a titular de parte do periodo. A geracao e recusada.",
			oldStart, oldEnd, accounts, links),

		externalAccountScenario("em-conta-trocou-de-titular-pedido-do-periodo-atual",
			"Sintetico. A mesma conta, com o pedido do periodo de 2026: o vinculo de Maria terminou antes do periodo, e a resposta sai como sempre, SitCt 1 com Joao.",
			curStart, curEnd, accounts, links),

		externalAccountScenario("eo-conta-trocou-de-titular-o-vigente-comeca-depois-da-referencia-com-representante",
			"Sintetico. A conta 12345-6 da base externa teve Maria como titular ate 2024-08-31 e Joao e o titular desde 2025-01-01, depois da referencia do pedido (2024-12-31); Pedro e representante desde 2022. Hoje a resposta sairia SitCt 1 so com o representante, sem a titular da epoca; agora a geracao e recusada.",
			oldStart, oldEnd, []row{externalNumbered("e1", "123456")},
			[]row{externalLink("v1", "e1", "p-maria", "PRIMARY_HOLDER", "2020-01-02", "2024-08-31", "0001", "12345-6", "DEPOSIT", "2020-01-02"),
				externalLink("v2", "e1", "p-joao", "PRIMARY_HOLDER", "2025-01-01", nil, "0001", "12345-6", "DEPOSIT", "2020-01-02"),
				externalLink("v3", "e1", "p-pedro", "LEGAL_REPRESENTATIVE", "2022-01-01", nil, "0001", "12345-6", "DEPOSIT", "2020-01-02")}),

		externalAccountScenario("en-conta-sem-titular-vigente-pedido-do-periodo-antigo",
			"Sintetico. A conta 12345-6 da base externa so tem o vinculo de Maria, encerrado em 2024-08-31, sem sucessor, e o pedido e do periodo de 2024: a resposta traz a titular da epoca (a leitura do titular encerrado a le), como sempre, e nao e recusada.",
			oldStart, oldEnd, []row{externalNumbered("e1", "123456")},
			[]row{externalLink("v1", "e1", "p-maria", "PRIMARY_HOLDER", "2020-01-02", "2024-08-31", "0001", "12345-6", "DEPOSIT", "2020-01-02")}),

		underInjunctionAccount(externalAccountScenario("et-conta-parte-sob-liminar-em-minusculas-na-base-externa",
			"Sintetico. A conta 12345-6 da base externa tem Maria como titular e a empresa Alfa (CNPJ alfanumerico 12ABC34501DE35 no retrato de liminares) como responsavel, com o documento gravado em minusculas na base: a parte sob liminar e omitida da lista.",
			"2026-01-01", "2026-12-31", []row{externalNumbered("e1", "123456")},
			[]row{externalLink("v1", "e1", "p-maria", "PRIMARY_HOLDER", "2020-01-02", nil, "0001", "12345-6", "DEPOSIT", "2020-01-02"),
				externalLink("v2", "e1", "p-alfa", "RESPONSIBLE_PARTY", "2022-01-01", nil, "0001", "12345-6", "DEPOSIT", "2020-01-02")}), docAlfa),
	}
}

// underInjunctionAccount is underInjunction for a by-account scenario.
func underInjunctionAccount(sc scenario, docs ...string) scenario {
	return underInjunction(sc, docs...)
}
