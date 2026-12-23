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

// thirdPartyOnlyInTheAccountBase is the cell of `fx-` with the branch and the number of each source as given: Maria holds the
// account of the Midaz, and the account base has the same id with Pedro as a legal representative that the Midaz does not have.
func thirdPartyOnlyInTheAccountBase(name, desc, midazBranch, midazNumber, baseBranch, baseNumber string) scenario {
	return externalScenario(name, desc, docMaria,
		[]row{alias("m1", hMaria, docMaria, midazBranch, midazNumber, "DEPOSIT", "2020-01-02", nil, "2020-01-02T12:00:00Z", titularP())},
		[]row{externalAccount("m1")},
		[]row{externalLink("v1", "m1", "p-maria", "PRIMARY_HOLDER", "2020-01-02", nil, baseBranch, baseNumber, "DEPOSIT", "2020-01-02"),
			externalLink("v2", "m1", "p-pedro", "LEGAL_REPRESENTATIVE", "2022-01-01", nil, baseBranch, baseNumber, "DEPOSIT", "2020-01-02")})
}

// otherAccountOfTheAccountBaseWithTheIdOfAnAlias is the cell of `fw-` with the branch and the number of each source as given:
// the account base has an account with the id of the Midaz alias and no holder link read for it (so no row of `contas` of its
// own), with Maria as a legal representative and Joao as a responsible party.
func otherAccountOfTheAccountBaseWithTheIdOfAnAlias(name, desc string, midazBranch any, midazNumber, baseBranch, baseNumber, accountType string) scenario {
	return externalScenario(name, desc, docMaria,
		[]row{alias("m1", hMaria, docMaria, midazBranch, midazNumber, accountType, "2020-01-02", nil, "2020-01-02T12:00:00Z", titularP())},
		[]row{externalAccount("m1")},
		[]row{externalLink("v1", "m1", "p-maria", "LEGAL_REPRESENTATIVE", "2022-01-01", nil, baseBranch, baseNumber, accountType, "2020-01-02"),
			externalLink("v2", "m1", "p-joao", "RESPONSIBLE_PARTY", "2022-01-01", nil, baseBranch, baseNumber, accountType, "2020-01-02")})
}

// externalScenarios are the union of the Midaz and the account base on the id of the instrument: an instrument is
// the same in both sources only when both expose the same id.
func externalScenarios() []scenario {
	holder := func(id, account string, branch any, number, typ string) row {
		return externalLink(id, account, "p-maria", "PRIMARY_HOLDER", "2020-01-02", nil, branch, number, typ, "2020-01-02")
	}

	return []scenario{
		externalScenario("ea-mesma-conta-nas-duas-fontes",
			"Sintetico. A conta de Maria (agencia 0001, 12345-6) esta no Midaz e na base externa com o mesmo id (m1): a uniao e uma conta so, um BDV.",
			docMaria,
			[]row{alias("m1", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", "2020-01-02", nil, "2020-01-02T12:00:00Z", titularP())},
			[]row{externalAccount("m1")},
			[]row{holder("v1", "m1", "0001", "12345-6", "DEPOSIT")}),

		externalScenario("eaa-mesma-conta-com-ids-diferentes-nas-duas-fontes",
			"Sintetico. A conta de Maria (agencia 0001, 12345-6) esta no Midaz (m1) e na base externa (e1) com ids diferentes: o catalogo nao sabe que e a mesma conta, e saem dois BDVs. Vale a premissa de que uma conta vive numa base so.",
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
			"Sintetico. A conta de pagamento de Maria (sem agencia, 55555-5) esta no Midaz e na base externa com o mesmo id (m1): a uniao e uma conta so, um BDV sem AgIF.",
			docMaria,
			[]row{alias("m1", hMaria, docMaria, nil, "55555-5", "PAYMENT", "2020-01-02", nil, "2020-01-02T12:00:00Z", titularP())},
			[]row{externalAccount("m1")},
			[]row{holder("v1", "m1", nil, "55555-5", "PAYMENT")}),

		externalScenario("ed-mesma-conta-com-agencia-numa-fonte-e-sem-na-outra",
			"Sintetico. O mesmo numero (55555-5) esta no Midaz sem agencia e na base externa com a agencia 0001, com ids diferentes: saem duas contas.",
			docMaria,
			[]row{alias("m1", hMaria, docMaria, nil, "55555-5", "PAYMENT", "2020-01-02", nil, "2020-01-02T12:00:00Z", titularP())},
			[]row{externalAccount("e1")},
			[]row{holder("v1", "e1", "0001", "55555-5", "DEPOSIT")}),

		externalScenario("ee-parte-da-base-externa-em-conta-de-mesmo-numero",
			"Sintetico. A conta 12345-6 da agencia 0001 e do Midaz e a da agencia 0002 e da base externa, com um procurador (Pedro) so nesta: a parte se liga a conta do seu id e nao a outra.",
			docMaria,
			[]row{alias("m1", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", "2020-01-02", nil, "2020-01-02T12:00:00Z", titularP())},
			[]row{externalAccount("e1")},
			[]row{holder("v1", "e1", "0002", "12345-6", "DEPOSIT"),
				externalLink("v2", "e1", "p-pedro", "LEGAL_REPRESENTATIVE", "2022-01-01", nil, "0002", "12345-6", "DEPOSIT", "2020-01-02")}),

		// The two sources have two spaces of ids, and an id of the account base can be the same string as the `_id` of
		// an alias of the Midaz. A party of the account base is never a party of the Midaz account that happens to
		// have its id: the party joins the account of its own source.
		externalScenario("fw-parte-da-base-externa-em-conta-com-o-id-de-um-alias-do-midaz",
			"Sintetico. Maria e a titular da conta 12345-6 (agencia 0001) do Midaz, de id m1. A base externa tem outra conta, de id m1 tambem (agencia 0002), da qual Maria e so representante legal, com Joao como responsavel e nenhum vinculo de titular lido: o id repetido nao faz de Joao um vinculado da conta do Midaz, e o arquivo traz um BDV so, o da conta de Maria no Midaz, sem Joao. A agencia e o numero da base externa sao outros, entao nao e a mesma conta nas duas bases, e a base externa nao tem linha de `contas` (nenhum vinculo de titular lido) para a consolidacao recusar: com o titular lido, o mesmo cenario e recusado por ela (`hc-`).",
			docMaria,
			[]row{alias("m1", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", "2020-01-02", nil, "2020-01-02T12:00:00Z", titularP())},
			[]row{externalAccount("m1")},
			[]row{externalLink("v1", "m1", "p-maria", "LEGAL_REPRESENTATIVE", "2022-01-01", nil, "0002", "77777-7", "DEPOSIT", "2020-01-02"),
				externalLink("v2", "m1", "p-joao", "RESPONSIBLE_PARTY", "2022-01-01", nil, "0002", "77777-7", "DEPOSIT", "2020-01-02")}),

		// The same id, branch and number in both sources is one account, the one of the first source, and a party only the
		// account base has for it, in the requested period, has no BDV to come out in once the BDV of the account is in the
		// answer and the consulted person is not under injunction: the generation is refused, not answered without the party.
		externalScenario("fx-mesma-conta-nas-duas-fontes-com-parte-so-na-base-externa",
			"Sintetico. A conta de Maria (agencia 0001, 12345-6) esta no Midaz e na base externa com o mesmo id (m1), e a base externa tem Pedro como procurador dela, que o Midaz nao tem: a conta e uma so, a do Midaz, e o BDV dela nao tem onde levar Pedro: a mesma conta esta nas duas bases, e a geracao e recusada, em vez de Pedro sair da resposta em silencio. Vale a premissa de que uma conta vive numa base so.",
			docMaria,
			[]row{alias("m1", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", "2020-01-02", nil, "2020-01-02T12:00:00Z", titularP())},
			[]row{externalAccount("m1")},
			[]row{holder("v1", "m1", "0001", "12345-6", "DEPOSIT"),
				externalLink("v2", "m1", "p-pedro", "LEGAL_REPRESENTATIVE", "2022-01-01", nil, "0001", "12345-6", "DEPOSIT", "2020-01-02")}),

		// A holder link that ended, of an account of the account base whose id is the same string as the `_id` of an
		// alias of the Midaz. The link belongs to the account of its own source, never to the Midaz account that has the
		// id: it must not make the generation refuse for an account the link does not touch.
		externalScenario("ha-titular-encerrado-da-base-externa-em-conta-com-o-id-de-um-alias-do-midaz",
			"Sintetico. Maria e a titular da conta 12345-6 (agencia 0001) do Midaz, de id m1. A base externa tem outra conta, de id m1 tambem (agencia 0003, 99999-9), em que Maria foi titular ate 2025-12-31 e Pedro foi titular de 2026-01-01 a 2026-03-31, dentro do periodo, sem titular vigente: o vinculo de Pedro e da conta da base externa, que a resposta nao traz e que Maria so teve antes do periodo, e nao da conta do Midaz. O arquivo traz um BDV so, o da conta de Maria no Midaz.",
			docMaria,
			[]row{alias("m1", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", "2020-01-02", nil, "2020-01-02T12:00:00Z", titularP())},
			[]row{externalAccount("m1")},
			[]row{externalLink("v1", "m1", "p-maria", "PRIMARY_HOLDER", "2020-01-02", "2025-12-31", "0003", "99999-9", "DEPOSIT", "2020-01-02"),
				externalLink("v2", "m1", "p-pedro", "PRIMARY_HOLDER", "2026-01-01", "2026-03-31", "0003", "99999-9", "DEPOSIT", "2020-01-02")}),

		// The same, with the account of the base on the branch and the number of the Midaz account: the id, the branch
		// and the number say it is the same account in both bases, whose holder link of the base the answer cannot place.
		externalScenario("hb-titular-encerrado-da-base-externa-na-mesma-conta-do-midaz",
			"Sintetico. Maria e a titular da conta 12345-6 (agencia 0001) do Midaz, de id m1, e a base externa tem uma conta de id m1 tambem, na mesma agencia e com o mesmo numero, com um vinculo de titular de Pedro que terminou em 2026-03-31, dentro do periodo: a mesma conta esta nas duas bases, e a geracao e recusada, em vez de a resposta deixar de fora o vinculo da base externa.",
			docMaria,
			[]row{alias("m1", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", "2020-01-02", nil, "2020-01-02T12:00:00Z", titularP())},
			[]row{externalAccount("m1")},
			[]row{externalLink("v1", "m1", "p-maria", "PRIMARY_HOLDER", "2020-01-02", "2025-12-31", "0001", "12345-6", "DEPOSIT", "2020-01-02"),
				externalLink("v2", "m1", "p-pedro", "PRIMARY_HOLDER", "2026-01-01", "2026-03-31", "0001", "12345-6", "DEPOSIT", "2020-01-02")}),

		// The branch and the number that say "the same account" are compared as the sources wrote them: the marker of the
		// account with no branch is the same on both sides, and a number that is empty on both sides is the same number.
		externalScenario("hg-titular-encerrado-da-base-externa-em-conta-de-pagamento-do-midaz-sem-agencia",
			"Sintetico. A conta de pagamento de Maria (sem agencia, 55555-5) esta no Midaz, de id m1, e a base externa tem uma conta de id m1 tambem, tambem sem agencia e com o mesmo numero, com um vinculo de titular de Pedro que terminou em 2026-03-31, dentro do periodo: a mesma conta esta nas duas bases, e a geracao e recusada.",
			docMaria,
			[]row{alias("m1", hMaria, docMaria, nil, "55555-5", "PAYMENT", "2020-01-02", nil, "2020-01-02T12:00:00Z", titularP())},
			[]row{externalAccount("m1")},
			[]row{externalLink("v1", "m1", "p-maria", "PRIMARY_HOLDER", "2020-01-02", "2025-12-31", nil, "55555-5", "PAYMENT", "2020-01-02"),
				externalLink("v2", "m1", "p-pedro", "PRIMARY_HOLDER", "2026-01-01", "2026-03-31", nil, "55555-5", "PAYMENT", "2020-01-02")}),

		externalScenario("hh-titular-encerrado-da-base-externa-em-conta-sem-numero-do-midaz",
			"Sintetico. A conta de outros investimentos de Maria (agencia 0001, sem numero) esta no Midaz, de id m1, e a base externa tem uma conta de id m1 tambem, na mesma agencia e tambem sem numero, com um vinculo de titular de Pedro que terminou em 2026-03-31, dentro do periodo: a mesma conta esta nas duas bases, e a geracao e recusada.",
			docMaria,
			[]row{alias("m1", hMaria, docMaria, "0001", "", "OTHER_FINANCIAL_INVESTMENTS", "2020-01-02", nil, "2020-01-02T12:00:00Z", titularP())},
			[]row{externalAccount("m1")},
			[]row{externalLink("v1", "m1", "p-maria", "PRIMARY_HOLDER", "2020-01-02", "2025-12-31", "0001", "", "OTHER_FINANCIAL_INVESTMENTS", "2020-01-02"),
				externalLink("v2", "m1", "p-pedro", "PRIMARY_HOLDER", "2026-01-01", "2026-03-31", "0001", "", "OTHER_FINANCIAL_INVESTMENTS", "2020-01-02")}),

		// The same id in both sources, with a party on each side: the account is one, and the parties of the two bases
		// are parties of that one account, which the answer cannot place on a single BDV.
		externalScenario("hd-mesma-conta-nas-duas-fontes-com-parte-em-cada-uma",
			"Sintetico. A conta de Maria (agencia 0001, 12345-6) esta no Midaz e na base externa com o mesmo id (m1), o Midaz tem Joao como responsavel dela e a base externa tem Pedro como procurador: a mesma conta esta nas duas bases, e a geracao e recusada.",
			docMaria,
			[]row{alias("m1", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", "2020-01-02", nil, "2020-01-02T12:00:00Z", titularP(),
				party(docJoao, "Joao Souza", "RESPONSIBLE_PARTY", "2022-01-01T00:00:00Z", nil))},
			[]row{externalAccount("m1")},
			[]row{externalLink("v1", "m1", "p-maria", "PRIMARY_HOLDER", "2020-01-02", nil, "0001", "12345-6", "DEPOSIT", "2020-01-02"),
				externalLink("v2", "m1", "p-pedro", "LEGAL_REPRESENTATIVE", "2022-01-01", nil, "0001", "12345-6", "DEPOSIT", "2020-01-02")}),

		// The same account in both bases refuses only when a row of the other source would come out of the answer. A row
		// outside the requested period is never printed, and an answer under injunction carries only the 01, so in those
		// cases the answer comes out as it did before the refusal existed.
		externalScenario("hi-titular-encerrado-fora-do-periodo-na-mesma-conta-das-duas-bases",
			"Sintetico. A conta de Maria (agencia 0001, 12345-6) esta no Midaz e na base externa com o mesmo id (m1), e a base externa tem um vinculo de titular de Pedro que terminou em 2015-12-31, antes do periodo: o vinculo nao sairia da resposta de qualquer modo, e a geracao nao e recusada. O arquivo traz um BDV so, o da conta de Maria, sem Pedro.",
			docMaria,
			[]row{alias("m1", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", "2020-01-02", nil, "2020-01-02T12:00:00Z", titularP())},
			[]row{externalAccount("m1")},
			[]row{externalLink("v1", "m1", "p-maria", "PRIMARY_HOLDER", "2020-01-02", nil, "0001", "12345-6", "DEPOSIT", "2020-01-02"),
				externalLink("v2", "m1", "p-pedro", "PRIMARY_HOLDER", "2010-01-01", "2015-12-31", "0001", "12345-6", "DEPOSIT", "2010-01-01")}),

		underInjunction(externalScenario("hj-parte-so-na-base-externa-da-mesma-conta-com-a-pessoa-consultada-sob-liminar",
			"Sintetico. A conta de Maria (agencia 0001, 12345-6) esta no Midaz e na base externa com o mesmo id (m1), e a base externa tem Pedro como procurador dela, no periodo, que o Midaz nao tem. Maria e a pessoa consultada e esta sob liminar: a resposta e SitInfDettPessoa 01 e nenhuma informacao dela ou de seus vinculados sai, com ou sem Pedro, e a geracao nao e recusada.",
			docMaria,
			[]row{alias("m1", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", "2020-01-02", nil, "2020-01-02T12:00:00Z", titularP())},
			[]row{externalAccount("m1")},
			[]row{externalLink("v1", "m1", "p-maria", "PRIMARY_HOLDER", "2020-01-02", nil, "0001", "12345-6", "DEPOSIT", "2020-01-02"),
				externalLink("v2", "m1", "p-pedro", "LEGAL_REPRESENTATIVE", "2022-01-01", nil, "0001", "12345-6", "DEPOSIT", "2020-01-02")}), docMaria),

		externalScenario("hk-parte-encerrada-antes-do-periodo-so-na-base-externa-da-mesma-conta",
			"Sintetico. A conta de Maria (agencia 0001, 12345-6) esta no Midaz e na base externa com o mesmo id (m1), e a base externa tem Pedro como procurador dela ate 2015-12-31, antes do periodo, que o Midaz nao tem: Pedro nao sairia da resposta de qualquer modo, e a geracao nao e recusada. O arquivo traz um BDV so, o da conta de Maria, sem Pedro.",
			docMaria,
			[]row{alias("m1", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", "2020-01-02", nil, "2020-01-02T12:00:00Z", titularP())},
			[]row{externalAccount("m1")},
			[]row{externalLink("v1", "m1", "p-maria", "PRIMARY_HOLDER", "2020-01-02", nil, "0001", "12345-6", "DEPOSIT", "2020-01-02"),
				externalLink("v2", "m1", "p-pedro", "LEGAL_REPRESENTATIVE", "2010-01-01", "2015-12-31", "0001", "12345-6", "DEPOSIT", "2010-01-01")}),

		// The account is in the answer only when its BDV is printed. A Midaz account that closed before the period has no BDV
		// in the answer, so nothing of the other source for it would come out of the answer either: the answer is 02.
		externalScenario("hl-parte-so-na-base-externa-de-conta-do-midaz-encerrada-antes-do-periodo",
			"Sintetico. A conta de Maria (agencia 0001, 12345-6) esta no Midaz, encerrada em 2025-06-30, e na base externa com o mesmo id (m1), e a base externa tem Pedro como procurador dela desde 2022-01-01, que o Midaz nao tem. O BDV da conta nao sai no periodo de 2026, entao Pedro nao sairia da resposta de qualquer modo: a resposta e 02, e a geracao nao e recusada.",
			docMaria,
			[]row{alias("m1", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", "2020-01-02", "2025-06-30", "2020-01-02T12:00:00Z", titularP())},
			[]row{externalAccount("m1")},
			[]row{externalLink("v1", "m1", "p-maria", "PRIMARY_HOLDER", "2020-01-02", nil, "0001", "12345-6", "DEPOSIT", "2020-01-02"),
				externalLink("v2", "m1", "p-pedro", "LEGAL_REPRESENTATIVE", "2022-01-01", nil, "0001", "12345-6", "DEPOSIT", "2020-01-02")}),

		// The consulted person's own row of the account base is a row that comes out of the answer too: dropped, the BDV of the
		// Midaz copy would not come out for her and the answer would say she has no relationship in the period she has one.
		externalScenario("hm-parte-da-pessoa-consultada-so-na-base-externa-com-a-do-midaz-fora-do-periodo",
			"Sintetico. Pedro e a pessoa consultada. A conta de Maria (agencia 0001, 12345-6) esta no Midaz e na base externa com o mesmo id (m1). No Midaz, Pedro e procurador dela de 2018-01-01 a 2019-12-31, antes do periodo, e o BDV da copia do Midaz nao sairia para ele. Na base externa, Pedro e procurador dela desde 2022-01-01, em aberto, no periodo, e o Midaz nao tem essa linha: ela sairia da resposta, e a resposta sairia 02 com um vinculo dele no periodo. A mesma conta esta nas duas bases, e a geracao e recusada.",
			docPedro,
			[]row{alias("m1", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", "2020-01-02", nil, "2020-01-02T12:00:00Z", titularP(),
				party(docPedro, "Pedro Lima", "LEGAL_REPRESENTATIVE", "2018-01-01T00:00:00Z", "2019-12-31T00:00:00Z"))},
			[]row{externalAccount("m1")},
			[]row{externalLink("v1", "m1", "p-maria", "PRIMARY_HOLDER", "2020-01-02", nil, "0001", "12345-6", "DEPOSIT", "2020-01-02"),
				externalLink("v2", "m1", "p-pedro", "LEGAL_REPRESENTATIVE", "2022-01-01", nil, "0001", "12345-6", "DEPOSIT", "2020-01-02")}),

		// Without a row of the consulted person in the Midaz copy there is no copy of the account for her: the reading by her
		// document finds the account only through the account base, and the answer is the one of the account base alone.
		externalScenario("hn-parte-da-pessoa-consultada-so-na-base-externa-e-sem-vinculo-no-midaz",
			"Sintetico. Pedro e a pessoa consultada. A conta de Maria (agencia 0001, 12345-6) esta no Midaz e na base externa com o mesmo id (m1). O Midaz nao tem Pedro nela, e a base externa tem Pedro como procurador dela desde 2022-01-01, em aberto, no periodo: a leitura pelo documento de Pedro so acha a conta pela base externa, nao ha copia do Midaz para ela, e o BDV de Pedro sai com o vinculo dele (TpVincBDV 3). A geracao nao e recusada.",
			docPedro,
			[]row{alias("m1", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", "2020-01-02", nil, "2020-01-02T12:00:00Z", titularP())},
			[]row{externalAccount("m1")},
			[]row{externalLink("v1", "m1", "p-maria", "PRIMARY_HOLDER", "2020-01-02", nil, "0001", "12345-6", "DEPOSIT", "2020-01-02"),
				externalLink("v2", "m1", "p-pedro", "LEGAL_REPRESENTATIVE", "2022-01-01", nil, "0001", "12345-6", "DEPOSIT", "2020-01-02")}),

		externalScenario("ho-parte-da-pessoa-consultada-encerrada-antes-do-periodo-so-na-base-externa-da-mesma-conta",
			"Sintetico. Pedro e a pessoa consultada. A conta de Maria (agencia 0001, 12345-6) esta no Midaz e na base externa com o mesmo id (m1). O Midaz nao tem Pedro nela, e a base externa tem Pedro como procurador dela ate 2015-12-31, antes do periodo: a linha nunca seria impressa, a resposta e 02, e a geracao nao e recusada.",
			docPedro,
			[]row{alias("m1", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", "2020-01-02", nil, "2020-01-02T12:00:00Z", titularP())},
			[]row{externalAccount("m1")},
			[]row{externalLink("v1", "m1", "p-maria", "PRIMARY_HOLDER", "2020-01-02", nil, "0001", "12345-6", "DEPOSIT", "2020-01-02"),
				externalLink("v2", "m1", "p-pedro", "LEGAL_REPRESENTATIVE", "2010-01-01", "2015-12-31", "0001", "12345-6", "DEPOSIT", "2010-01-01")}),

		// What the answer prints for a row of the other source is decided by the Midaz copy of the account. With the consulted
		// person as a party of the copy (the "linked" case) the BDV carries her own link and the holder, and no third party:
		// a third party that only the account base has for the account is never printed, so it does not refuse. The control
		// (`ht-`) is the same account with no third party, and the answer of `hs-` is its answer.
		externalScenario("hs-pessoa-consultada-parte-da-copia-do-midaz-e-terceiro-so-na-base-externa",
			"Sintetico. Joao e a pessoa consultada. A conta de Maria (agencia 0001, 12345-6) esta no Midaz e na base externa com o mesmo id (m1). No Midaz, Joao e responsavel dela desde 2022-01-01, no periodo, e o BDV sai com o vinculo dele (TpVincBDV 3) e so Maria como vinculada. Na base externa, o vinculo de Joao terminou em 2015-12-31 (traz a conta para a leitura) e Pedro e procurador dela desde 2022-01-01, no periodo, so nessa copia: o BDV de Joao nunca leva Pedro, e a geracao nao e recusada, com a resposta do controle ht.",
			docJoao,
			[]row{alias("m1", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", "2020-01-02", nil, "2020-01-02T12:00:00Z", titularP(),
				party(docJoao, "Joao Souza", "RESPONSIBLE_PARTY", "2022-01-01T00:00:00Z", nil))},
			[]row{externalAccount("m1")},
			[]row{holder("v1", "m1", "0001", "12345-6", "DEPOSIT"),
				externalLink("v2", "m1", "p-joao", "RESPONSIBLE_PARTY", "2010-01-01", "2015-12-31", "0001", "12345-6", "DEPOSIT", "2020-01-02"),
				externalLink("v3", "m1", "p-pedro", "LEGAL_REPRESENTATIVE", "2022-01-01", nil, "0001", "12345-6", "DEPOSIT", "2020-01-02")}),

		externalScenario("ht-pessoa-consultada-parte-da-copia-do-midaz-sem-terceiro-na-base-externa",
			"Sintetico. O controle do cenario hs: Joao e a pessoa consultada e e responsavel pela conta de Maria (agencia 0001, 12345-6) no Midaz desde 2022-01-01, e a base externa tem a mesma conta (m1) com o vinculo de Joao encerrado em 2015-12-31 e sem Pedro. O BDV de Joao sai com o vinculo dele (TpVincBDV 3) e so Maria como vinculada.",
			docJoao,
			[]row{alias("m1", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", "2020-01-02", nil, "2020-01-02T12:00:00Z", titularP(),
				party(docJoao, "Joao Souza", "RESPONSIBLE_PARTY", "2022-01-01T00:00:00Z", nil))},
			[]row{externalAccount("m1")},
			[]row{holder("v1", "m1", "0001", "12345-6", "DEPOSIT"),
				externalLink("v2", "m1", "p-joao", "RESPONSIBLE_PARTY", "2010-01-01", "2015-12-31", "0001", "12345-6", "DEPOSIT", "2020-01-02")}),

		// With the consulted person as the holder of the Midaz copy (the "holder" case) and the BDV of the copy printed, the Grupo
		// Vinculado lists every person linked in the period except the holder, so a row of the other source that is the holder's
		// own is never printed: the holder comes out once, as the holder. The control is `ea-`, the same account with no row of
		// Maria besides her holder link. (With the BDV of the copy not printed her own row is what the answer would leave out:
		// `hv-`.)
		externalScenario("hu-linha-do-titular-consultado-so-na-base-externa-de-conta-cujo-titular-e-ele",
			"Sintetico. Maria e a pessoa consultada e a titular da conta (agencia 0001, 12345-6) do Midaz, de id m1. A base externa tem a mesma conta com o mesmo id, com o vinculo de titular de Maria e mais uma linha dela como procuradora desde 2022-01-01, no periodo, que o Midaz nao tem: o BDV, no caso titular, traz Maria uma vez, como titular, e nao imprime a linha dela de parte. A geracao nao e recusada, com a resposta do cenario ea.",
			docMaria,
			[]row{alias("m1", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", "2020-01-02", nil, "2020-01-02T12:00:00Z", titularP())},
			[]row{externalAccount("m1")},
			[]row{holder("v1", "m1", "0001", "12345-6", "DEPOSIT"),
				externalLink("v2", "m1", "p-maria", "LEGAL_REPRESENTATIVE", "2022-01-01", nil, "0001", "12345-6", "DEPOSIT", "2020-01-02")}),

		// The same consulted holder when the BDV of the Midaz copy is not printed: the holder link of the copy is outside the
		// requested period, so nothing comes out for her from the copy, and her own row of the account base is the only link
		// of hers in the period. Dropped, the answer would be 02 for a person the other source shows linked in the period, so
		// the generation is refused. The control (`hw-`) is the same account with no row of her besides the holder link.
		externalScenario("hv-linha-do-titular-consultado-so-na-base-externa-com-a-conta-do-midaz-fora-do-periodo",
			"Sintetico. Maria e a pessoa consultada e a titular da conta (agencia 0001, 12345-6) do Midaz, de id m1, encerrada em 2025-06-30: o vinculo de titular dela nao cai no periodo de 2026 e o BDV da copia do Midaz nao sai. A base externa tem a mesma conta com o mesmo id, com o vinculo de titular de Maria e mais uma linha dela como procuradora desde 2022-01-01, em aberto, no periodo, que o Midaz nao tem: a linha sairia da resposta, e a resposta sairia 02 com um vinculo dela no periodo. A mesma conta esta nas duas bases, e a geracao e recusada.",
			docMaria,
			[]row{alias("m1", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", "2020-01-02", "2025-06-30", "2020-01-02T12:00:00Z", titularP())},
			[]row{externalAccount("m1")},
			[]row{holder("v1", "m1", "0001", "12345-6", "DEPOSIT"),
				externalLink("v2", "m1", "p-maria", "LEGAL_REPRESENTATIVE", "2022-01-01", nil, "0001", "12345-6", "DEPOSIT", "2020-01-02")}),

		externalScenario("hw-titular-consultado-com-a-conta-do-midaz-fora-do-periodo-sem-linha-propria-na-base-externa",
			"Sintetico. O controle do cenario hv: Maria e a pessoa consultada e a titular da conta (agencia 0001, 12345-6) do Midaz, de id m1, encerrada em 2025-06-30, e a base externa tem a mesma conta (m1) so com o vinculo de titular de Maria, sem linha dela de procuradora. O BDV da copia nao sai no periodo e nada da outra fonte sairia da resposta de qualquer modo: a geracao nao e recusada, e a resposta e 02.",
			docMaria,
			[]row{alias("m1", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", "2020-01-02", "2025-06-30", "2020-01-02T12:00:00Z", titularP())},
			[]row{externalAccount("m1")},
			[]row{holder("v1", "m1", "0001", "12345-6", "DEPOSIT")}),

		// The account base declares its branch and its number as NUMERIC columns, which arrive as text without the zeros
		// to the left (`0001` arrives as `1`), while the Midaz writes them as free text. The consolidation of `contas`
		// compares them as numbers when both read as numbers, so `0001` and `1` are one account there. The same account
		// in both bases is judged the same way by the refusal: the cells below write the account base as its columns
		// deliver it, and every one of them is the cell of the neighbour above (`fx-`, `hb-`, `hm-`, `hv-`, `fw-`) with only
		// the spelling changed.
		thirdPartyOnlyInTheAccountBase("ia-parte-so-na-base-externa-com-a-agencia-escrita-sem-zeros",
			"Sintetico. O cenario fx com a agencia da base externa como a coluna NUMERIC a entrega: a conta de Maria (agencia 0001, 123456) esta no Midaz e na base externa (agencia 1, 123456) com o mesmo id (m1), e a base externa tem Pedro como procurador dela. A consolidacao de `contas` le 0001 e 1 como o mesmo numero e junta as duas linhas, entao e a mesma conta e a geracao e recusada, em vez de Pedro sair da resposta em silencio.",
			"0001", "123456", "1", "123456"),

		thirdPartyOnlyInTheAccountBase("ib-parte-so-na-base-externa-com-o-numero-escrito-sem-zero-a-esquerda",
			"Sintetico. O cenario fx com o numero da base externa como a coluna NUMERIC o entrega: a conta de Maria (agencia 1, 0123456) esta no Midaz e na base externa (agencia 1, 123456) com o mesmo id (m1), e a base externa tem Pedro como procurador dela. A consolidacao le 0123456 e 123456 como o mesmo numero, e a geracao e recusada.",
			"1", "0123456", "1", "123456"),

		thirdPartyOnlyInTheAccountBase("ic-parte-so-na-base-externa-com-agencia-e-numero-escritos-sem-zeros",
			"Sintetico. A conta de Maria (agencia 0001, 0123456) esta no Midaz e na base externa (agencia 1, 123456) com o mesmo id (m1), e a base externa tem Pedro como procurador dela: a agencia e o numero diferem so nos zeros a esquerda, e a geracao e recusada.",
			"0001", "0123456", "1", "123456"),

		thirdPartyOnlyInTheAccountBase("id-parte-so-na-base-externa-com-o-numero-escrito-com-casas-decimais",
			"Sintetico. A conta de Maria (agencia 0001, 123456) esta no Midaz e na base externa (agencia 1.00, 123456.00) com o mesmo id (m1), e a base externa tem Pedro como procurador dela. A coluna NUMERIC com duas casas entrega 1.00 e 123456.00, que a consolidacao le como 1 e 123456: e a mesma conta, e a geracao e recusada.",
			"0001", "123456", "1.00", "123456.00"),

		thirdPartyOnlyInTheAccountBase("ie-parte-so-na-base-externa-com-o-numero-zero-escrito-de-outro-jeito",
			"Sintetico. A conta de Maria (agencia 0001, numero 00) esta no Midaz e na base externa (agencia 1, numero 0) com o mesmo id (m1), e a base externa tem Pedro como procurador dela: 00 e 0 sao o mesmo numero para a consolidacao, e a geracao e recusada.",
			"0001", "00", "1", "0"),

		thirdPartyOnlyInTheAccountBase("ip-parte-so-na-base-externa-com-a-agencia-do-midaz-cercada-de-tabulacao",
			"Sintetico. A conta de Maria (agencia \\t0001, com uma tabulacao antes, 123456) esta no Midaz como texto livre e na base externa (agencia 1, 123456) com o mesmo id (m1), e a base externa tem Pedro como procurador dela. A consolidacao le o espaco em branco de fora do numero como a leitura de numero le (`\\t0001` e `1`), e e a mesma conta: a geracao e recusada.",
			"\t0001", "123456", "1", "123456"),

		externalScenario("if-titular-encerrado-da-base-externa-com-a-agencia-escrita-sem-zeros",
			"Sintetico. O cenario hb com a agencia da base externa como a coluna NUMERIC a entrega: Maria e a titular da conta 12345-6 (agencia 0001) do Midaz, de id m1, e a base externa tem a conta de id m1 com a agencia 1 e o mesmo numero, com um vinculo de titular de Pedro que terminou em 2026-03-31, dentro do periodo: e a mesma conta, e a geracao e recusada, em vez de a resposta deixar de fora o vinculo da base externa.",
			docMaria,
			[]row{alias("m1", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", "2020-01-02", nil, "2020-01-02T12:00:00Z", titularP())},
			[]row{externalAccount("m1")},
			[]row{externalLink("v1", "m1", "p-maria", "PRIMARY_HOLDER", "2020-01-02", "2025-12-31", "1", "12345-6", "DEPOSIT", "2020-01-02"),
				externalLink("v2", "m1", "p-pedro", "PRIMARY_HOLDER", "2026-01-01", "2026-03-31", "1", "12345-6", "DEPOSIT", "2020-01-02")}),

		externalScenario("ig-parte-da-pessoa-consultada-so-na-base-externa-com-a-agencia-escrita-sem-zeros",
			"Sintetico. O cenario hm com a agencia da base externa como a coluna NUMERIC a entrega: Pedro e a pessoa consultada. A conta de Maria (agencia 0001, 123456) esta no Midaz e na base externa (agencia 1, 123456) com o mesmo id (m1). No Midaz, Pedro e procurador dela de 2018-01-01 a 2019-12-31, antes do periodo; na base externa, desde 2022-01-01, em aberto, e o Midaz nao tem essa linha: ela sairia da resposta, que sairia 02 com um vinculo dele no periodo. E a mesma conta, e a geracao e recusada.",
			docPedro,
			[]row{alias("m1", hMaria, docMaria, "0001", "123456", "DEPOSIT", "2020-01-02", nil, "2020-01-02T12:00:00Z", titularP(),
				party(docPedro, "Pedro Lima", "LEGAL_REPRESENTATIVE", "2018-01-01T00:00:00Z", "2019-12-31T00:00:00Z"))},
			[]row{externalAccount("m1")},
			[]row{externalLink("v1", "m1", "p-maria", "PRIMARY_HOLDER", "2020-01-02", nil, "1", "123456", "DEPOSIT", "2020-01-02"),
				externalLink("v2", "m1", "p-pedro", "LEGAL_REPRESENTATIVE", "2022-01-01", nil, "1", "123456", "DEPOSIT", "2020-01-02")}),

		externalScenario("ih-linha-do-titular-consultado-so-na-base-externa-com-a-conta-do-midaz-fora-do-periodo-e-o-numero-sem-zero",
			"Sintetico. O cenario hv com o numero da base externa como a coluna NUMERIC o entrega: Maria e a pessoa consultada e a titular da conta (agencia 0001, 0123456) do Midaz, de id m1, encerrada em 2025-06-30: o BDV da copia do Midaz nao sai. A base externa tem a mesma conta (agencia 1, 123456), com o vinculo de titular de Maria e mais uma linha dela como procuradora desde 2022-01-01, em aberto, no periodo, que o Midaz nao tem: a linha sairia da resposta, que sairia 02 com um vinculo dela no periodo. E a mesma conta, e a geracao e recusada.",
			docMaria,
			[]row{alias("m1", hMaria, docMaria, "0001", "0123456", "DEPOSIT", "2020-01-02", "2025-06-30", "2020-01-02T12:00:00Z", titularP())},
			[]row{externalAccount("m1")},
			[]row{externalLink("v1", "m1", "p-maria", "PRIMARY_HOLDER", "2020-01-02", nil, "1", "123456", "DEPOSIT", "2020-01-02"),
				externalLink("v2", "m1", "p-maria", "LEGAL_REPRESENTATIVE", "2022-01-01", nil, "1", "123456", "DEPOSIT", "2020-01-02")}),

		// The controls: with the account base spelled the way its columns deliver it, another account with the id of an alias
		// of the Midaz is still another account. `fw-` is the neighbour, with the account base holder not read.
		otherAccountOfTheAccountBaseWithTheIdOfAnAlias("ii-outra-conta-da-base-externa-com-o-id-de-um-alias-do-midaz-escrita-sem-zeros",
			"Sintetico. O cenario fw com a base externa como a coluna NUMERIC a entrega: Maria e a titular da conta 0123456 (agencia 0001) do Midaz, de id m1. A base externa tem outra conta, de id m1 tambem (agencia 2, 777777), da qual Maria e so representante legal, com Joao como responsavel: a agencia e o numero sao outros, e nao e a mesma conta nas duas bases. O arquivo traz um BDV so, o do Midaz, sem Joao.",
			"0001", "0123456", "2", "777777", "DEPOSIT"),

		otherAccountOfTheAccountBaseWithTheIdOfAnAlias("ij-outra-conta-da-base-externa-com-a-agencia-so-diferente",
			"Sintetico. Como o cenario ii, com o mesmo numero escrito de outro jeito (0123456 no Midaz, 123456 na base externa) e so a agencia diferente (0001 no Midaz, 2 na base externa): o mesmo numero em outra agencia e outra conta, e a geracao nao e recusada.",
			"0001", "0123456", "2", "123456", "DEPOSIT"),

		otherAccountOfTheAccountBaseWithTheIdOfAnAlias("ik-outra-conta-da-base-externa-com-o-numero-so-diferente",
			"Sintetico. Como o cenario ii, com a mesma agencia escrita de outro jeito (0001 no Midaz, 1 na base externa) e so o numero diferente (0123456 no Midaz, 777777 na base externa): outro numero na mesma agencia e outra conta, e a geracao nao e recusada.",
			"0001", "0123456", "1", "777777", "DEPOSIT"),

		otherAccountOfTheAccountBaseWithTheIdOfAnAlias("il-outra-conta-da-base-externa-com-o-numero-com-hifen-so-diferente",
			"Sintetico. Como o cenario ik, com os numeros escritos com hifen (12345-6 no Midaz, 77777-7 na base externa) na mesma agencia escrita de outro jeito: um numero com hifen nao se le como numero, e dois diferentes sao duas contas, e a geracao nao e recusada.",
			"0001", "12345-6", "1", "77777-7", "DEPOSIT"),

		otherAccountOfTheAccountBaseWithTheIdOfAnAlias("im-outra-conta-da-base-externa-com-a-agencia-com-casas-decimais-diferentes",
			"Sintetico. Como o cenario ik, com a agencia 1.5 na base externa contra a 0001 do Midaz e o mesmo numero: 1.5 nao e 1, sao duas contas, e a geracao nao e recusada.",
			"0001", "123456", "1.5", "123456", "DEPOSIT"),

		otherAccountOfTheAccountBaseWithTheIdOfAnAlias("in-outra-conta-da-base-externa-sem-agencia-no-midaz-e-numero-zero",
			"Sintetico. A conta de pagamento de Maria no Midaz (sem agencia, numero 0) e uma conta da base externa de mesmo id (agencia 0, numero 0): a conta sem agencia leva o marcador `-` e o marcador nao e o numero zero, entao a agencia e outra, sao duas contas, e a geracao nao e recusada.",
			nil, "0", "0", "0", "PAYMENT"),

		// The hyphen does not read as a number, so `12345-6` and `123456` are different values for the consolidation. With
		// the holder of the account base read the two rows of `contas` meet on the id and the consolidation refuses before the
		// template runs, as it does for `he-`.
		externalScenario("io-conta-da-base-externa-com-o-id-de-um-alias-do-midaz-e-numero-escrito-sem-hifen",
			"Sintetico. Maria e a titular da conta 12345-6 (agencia 0001) do Midaz, de id m1, e tambem da conta 123456 da agencia 1 da base externa, de id m1 tambem: o hifen nao se le como numero, os dois numeros sao diferentes e a consolidacao recusa a geracao (RPT-0143), como no cenario he.",
			docMaria,
			[]row{alias("m1", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", "2020-01-02", nil, "2020-01-02T12:00:00Z", titularP())},
			[]row{externalAccount("m1")},
			[]row{externalLink("v1", "m1", "p-maria", "PRIMARY_HOLDER", "2022-01-01", nil, "1", "123456", "DEPOSIT", "2020-01-02")}),

		// The id repeated by two different accounts, with the holder of the account base read: the union of `contas`
		// gets two rows of the same id whose branch, number or holder differ, and its consolidation refuses before any
		// template runs.
		externalScenario("hc-conta-da-base-externa-com-o-id-de-um-alias-do-midaz-e-agencia-diferente",
			"Sintetico. Maria e a titular da conta 12345-6 (agencia 0001) do Midaz, de id m1, e tambem da conta 12345-6 da agencia 0002 da base externa, de id m1 tambem: as duas linhas de `contas` tem o mesmo id e a agencia diferente, e a consolidacao recusa a geracao.",
			docMaria,
			[]row{alias("m1", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", "2020-01-02", nil, "2020-01-02T12:00:00Z", titularP())},
			[]row{externalAccount("m1")},
			[]row{externalLink("v1", "m1", "p-maria", "PRIMARY_HOLDER", "2022-01-01", nil, "0002", "12345-6", "DEPOSIT", "2020-01-02")}),

		externalScenario("he-conta-da-base-externa-com-o-id-de-um-alias-do-midaz-e-numero-diferente",
			"Sintetico. Maria e a titular da conta 12345-6 (agencia 0001) do Midaz, de id m1, e tambem da conta 77777-7 da mesma agencia na base externa, de id m1 tambem: as duas linhas de `contas` tem o mesmo id e o numero diferente, e a consolidacao recusa a geracao.",
			docMaria,
			[]row{alias("m1", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", "2020-01-02", nil, "2020-01-02T12:00:00Z", titularP())},
			[]row{externalAccount("m1")},
			[]row{externalLink("v1", "m1", "p-maria", "PRIMARY_HOLDER", "2022-01-01", nil, "0001", "77777-7", "DEPOSIT", "2020-01-02")}),

		externalScenario("hf-conta-da-base-externa-com-o-id-de-um-alias-do-midaz-e-titular-diferente",
			"Sintetico. Maria e a titular da conta 12345-6 (agencia 0001) do Midaz, de id m1, e representante legal da conta da mesma agencia e do mesmo numero na base externa, de id m1 tambem, cujo titular e Joao: as duas linhas de `contas` tem o mesmo id e o titular diferente, e a consolidacao recusa a geracao.",
			docMaria,
			[]row{alias("m1", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", "2020-01-02", nil, "2020-01-02T12:00:00Z", titularP())},
			[]row{externalAccount("m1")},
			[]row{externalLink("v1", "m1", "p-joao", "PRIMARY_HOLDER", "2022-01-01", nil, "0001", "12345-6", "DEPOSIT", "2020-01-02"),
				externalLink("v2", "m1", "p-maria", "LEGAL_REPRESENTATIVE", "2022-01-01", nil, "0001", "12345-6", "DEPOSIT", "2020-01-02")}),

		// With the account base beside the Midaz every account goes through the union, whose key is the id of the
		// instrument: an account with no number is a line like any other, whichever source holds it.
		externalScenario("ef-conta-sem-numero-no-midaz-com-a-base-externa",
			"Sintetico. A conta de outros investimentos de Maria no Midaz (agencia 0001) nao tem numero, e a base externa tem outra conta dela: saem dois BDVs, o primeiro sem CtCli.",
			docMaria,
			[]row{alias("m1", hMaria, docMaria, "0001", "", "OTHER_FINANCIAL_INVESTMENTS", "2020-01-02", nil, "2020-01-02T12:00:00Z", titularP())},
			[]row{externalAccount("e1")},
			[]row{holder("v1", "e1", "0002", "12345-6", "DEPOSIT")}),

		externalScenario("eg-conta-sem-numero-na-base-externa",
			"Sintetico. A conta de outros investimentos de Maria na base externa (agencia 0001) nao tem numero, e o Midaz tem outra conta dela: saem dois BDVs, o da base externa sem CtCli.",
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
		// account). The id of the link is the key of the party, so a party with no document is a line like any other.
		externalScenario("eq-parte-sem-documento-fora-do-periodo-na-base-externa",
			"Sintetico. Maria e a titular da conta 99999-9 da base externa, com um procurador no periodo (Pedro) e uma responsavel sem documento cujo vinculo terminou em 2025-12-31, antes do periodo: a responsavel nao sai do arquivo, e a geracao nao recusa por ela.",
			docMaria, nil, []row{externalAccount("e1")},
			[]row{externalLink("v1", "e1", "p-maria", "PRIMARY_HOLDER", "2020-01-02", nil, "0003", "99999-9", "DEPOSIT", "2020-01-02"),
				externalLink("v2", "e1", "p-pedro", "LEGAL_REPRESENTATIVE", "2022-01-01", nil, "0003", "99999-9", "DEPOSIT", "2020-01-02"),
				externalLink("v3", "e1", "p-sem-documento", "RESPONSIBLE_PARTY", "2020-02-01", "2025-12-31", "0003", "99999-9", "DEPOSIT", "2020-01-02")}),

		externalScenario("er-duas-partes-sem-documento-uma-no-periodo-na-base-externa",
			"Sintetico. A conta de Maria na base externa tem duas responsaveis sem documento com o mesmo papel e o mesmo inicio, uma encerrada antes do periodo e outra aberta: as duas sao linhas, e a geracao recusa so porque a segunda, no periodo, iria sem documento ao arquivo.",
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

		// A person who reaches an account as a party, and the account changed holder: the holder of the era, who
		// ended in the period, is not in `contas`, and the answer would leave the holder of the period out.
		externalScenario("eu-parte-em-conta-que-trocou-de-titular-no-periodo",
			"Sintetico. Pedro e representante da conta 99999-9 da base externa desde 2022. Maria foi a titular ate 2026-06-30 e Joao e o titular desde 2026-07-01, e o pedido e do periodo de 2026: a resposta traria Joao sem Maria, que era a titular de parte do periodo. A geracao e recusada.",
			docPedro, nil, []row{externalAccount("e1")}, changedHolderLinks("2026-06-30", "2026-07-01")),

		withPeriod(externalScenario("ev-parte-em-conta-cujo-titular-anterior-estava-no-periodo-e-o-vigente-nao",
			"Sintetico. A mesma conta, com o pedido do periodo de 2025: Maria era a titular e Joao ainda nao, e a resposta sairia sem Grupo Vinculado. A geracao e recusada.",
			docPedro, nil, []row{externalAccount("e1")}, changedHolderLinks("2026-06-30", "2026-07-01")), "2025-01-01", "2025-12-31"),

		externalScenario("ew-parte-em-conta-que-trocou-de-titular-antes-do-periodo",
			"Sintetico. A mesma conta, com a troca de titular em 2025-01-01 e o pedido do periodo de 2026: o titular anterior terminou antes do periodo, e a resposta sai como sempre, com Joao como titular vinculado e sem Maria.",
			docPedro, nil, []row{externalAccount("e1")}, changedHolderLinks("2024-12-31", "2025-01-01")),

		// A person who was the holder and is now a representative of the same account, with no successor holder: the
		// two links of the person are judged each by its own dates.
		withPeriod(externalScenario("ex-ex-titular-hoje-representante-so-o-vinculo-novo-no-periodo",
			"Sintetico. Maria foi a titular da conta 99999-9 da base externa de 2026-02-01 a 2026-06-30, sem sucessor, e e a representante legal dela desde 2026-07-01. O pedido e do periodo de 2026-07-01 a 2026-12-31: o vinculo de titular terminou antes, e o do representante esta no periodo. A resposta e o BDV do representante, e nao SitInfDettPessoa 02.",
			docMaria, nil, []row{externalAccount("e1")},
			[]row{externalLink("v1", "e1", "p-maria", "PRIMARY_HOLDER", "2026-02-01", "2026-06-30", "0003", "99999-9", "DEPOSIT", "2020-01-02"),
				externalLink("v2", "e1", "p-maria", "LEGAL_REPRESENTATIVE", "2026-07-01", nil, "0003", "99999-9", "DEPOSIT", "2020-01-02")}), "2026-07-01", "2026-12-31"),

		// The holder link of the account base with no start date, and no opening date to stand for it.
		externalScenario("ey-titular-sem-data-de-inicio-e-sem-abertura",
			"Sintetico. Maria e a titular vigente da conta 99999-9 da base externa, sem data de inicio no vinculo e sem data de abertura na conta: nao ha de onde tirar o inicio do titular, e a resposta nao pode ser SitInfDettPessoa 02. A geracao e recusada.",
			docMaria, nil, []row{externalAccount("e1")},
			[]row{externalLink("v1", "e1", "p-maria", "PRIMARY_HOLDER", nil, nil, "0003", "99999-9", "DEPOSIT", nil)}),

		externalScenario("ez-parte-em-conta-de-titular-sem-data-de-inicio",
			"Sintetico. Pedro e representante da conta 99999-9 da base externa, cuja titular vigente (Maria) nao tem data de inicio no vinculo nem a conta tem abertura: o titular vinculado nao pode ser dito dentro nem fora do periodo, e a resposta o deixaria de fora. A geracao e recusada.",
			docPedro, nil, []row{externalAccount("e1")},
			[]row{externalLink("v1", "e1", "p-maria", "PRIMARY_HOLDER", nil, nil, "0003", "99999-9", "DEPOSIT", nil),
				externalLink("v2", "e1", "p-pedro", "LEGAL_REPRESENTATIVE", "2022-01-01", nil, "0003", "99999-9", "DEPOSIT", nil)}),

		// A holder link that ends after the account closed ends, for the template, at the closing.
		externalScenario("fi-vinculo-encerrado-depois-do-encerramento-da-conta",
			"Sintetico. A conta 99999-9 da base externa foi encerrada em 2025-06-30, e o vinculo de titular de Maria esta gravado como terminado em 2026-03-31. O pedido e do periodo de 2026: pela regra do template o vinculo terminou no encerramento, antes do periodo, e a resposta sai como sempre, SitInfDettPessoa 02, sem recusa.",
			docMaria, nil, []row{externalAccount("e1")},
			[]row{with(externalLink("v1", "e1", "p-maria", "PRIMARY_HOLDER", "2020-01-02", "2026-03-31", "0003", "99999-9", "DEPOSIT", "2020-01-02"), "conta_encerramento", "2025-06-30")}),

		// The current holder of an account that changed holder in the period: the holder of the era, who ended in the
		// period, is a person linked to the account the answer would leave out.
		externalScenario("fo-titular-vigente-em-conta-que-trocou-de-titular-no-periodo",
			"Sintetico. Joao e o titular vigente da conta 99999-9 da base externa desde 2026-07-01, e Maria foi a titular ate 2026-06-30: o BDV de Joao traria so ele, sem a titular anterior, que estava no periodo. A geracao e recusada.",
			docJoao, nil, []row{externalAccount("e1")}, changedHolderLinks("2026-06-30", "2026-07-01")),

		// The account of a party whose own link is out of the period is not in the answer: the holder that ended in the
		// period is not refused for an account the answer does not print.
		externalScenario("fp-parte-com-vinculo-fora-do-periodo-em-conta-que-trocou-de-titular",
			"Sintetico. Pedro foi representante da conta 99999-9 da base externa so ate 2024-12-31, antes do periodo, e a conta trocou de titular no periodo (Maria ate 2026-06-30, Joao desde 2026-07-01): a conta nao sai no arquivo de Pedro, e a resposta e SitInfDettPessoa 02, sem recusa.",
			docPedro, nil, []row{externalAccount("e1")},
			[]row{externalLink("v1", "e1", "p-maria", "PRIMARY_HOLDER", "2020-01-02", "2026-06-30", "0003", "99999-9", "DEPOSIT", "2020-01-02"),
				externalLink("v2", "e1", "p-joao", "PRIMARY_HOLDER", "2026-07-01", nil, "0003", "99999-9", "DEPOSIT", "2020-01-02"),
				externalLink("v3", "e1", "p-pedro", "LEGAL_REPRESENTATIVE", "2022-01-01", "2024-12-31", "0003", "99999-9", "DEPOSIT", "2020-01-02")}),

		// The representative of the account base keeps a row per link, each with its own dates.
		externalScenario("fk-representante-com-vinculo-antigo-e-vigente",
			"Sintetico. Pedro foi representante da conta 99999-9 da base externa de 2020-01-01 a 2024-12-31 e voltou a ser em 2026-03-01, e Maria e a titular vigente. O pedido e do periodo de 2026, que so cobre o vinculo novo: a resposta traz o BDV de Pedro com o vinculo novo, e nao recusa.",
			docPedro, nil, []row{externalAccount("e1")},
			[]row{externalLink("v1", "e1", "p-maria", "PRIMARY_HOLDER", "2020-01-02", nil, "0003", "99999-9", "DEPOSIT", "2020-01-02"),
				externalLink("v2", "e1", "p-pedro", "LEGAL_REPRESENTATIVE", "2020-01-01", "2024-12-31", "0003", "99999-9", "DEPOSIT", "2020-01-02"),
				externalLink("v3", "e1", "p-pedro", "LEGAL_REPRESENTATIVE", "2026-03-01", nil, "0003", "99999-9", "DEPOSIT", "2020-01-02")}),

		// The same cases with the start of the holder link empty on the account base (the column data_inicio is not
		// required): the account has its opening, which stands for the start, and the source still keeps the dates of
		// each link, so the person is judged by each of her links, as with a dated start.
		withPeriod(externalScenario("fs-ex-titular-hoje-representante-com-inicio-do-titular-vazio",
			"Sintetico. A mesma conta do cenario ex, mas o vinculo de titular de Maria na base externa nao tem data de inicio (a abertura da conta, 2020-01-02, vale por ele) e terminou em 2026-06-30; ela e a representante legal desde 2026-07-01. O pedido e do periodo de 2026-07-01 a 2026-12-31: o vinculo de titular terminou antes, e o do representante esta no periodo. A resposta e o BDV do representante, e nao SitInfDettPessoa 02.",
			docMaria, nil, []row{externalAccount("e1")},
			[]row{externalLink("v1", "e1", "p-maria", "PRIMARY_HOLDER", nil, "2026-06-30", "0003", "99999-9", "DEPOSIT", "2020-01-02"),
				externalLink("v2", "e1", "p-maria", "LEGAL_REPRESENTATIVE", "2026-07-01", nil, "0003", "99999-9", "DEPOSIT", "2020-01-02")}), "2026-07-01", "2026-12-31"),

		externalScenario("ft-representante-com-vinculo-antigo-e-vigente-titular-com-inicio-vazio",
			"Sintetico. A mesma conta do cenario fk, mas o vinculo de titular de Maria nao tem data de inicio (a abertura da conta, 2020-01-02, vale por ele). Pedro foi representante de 2020-01-01 a 2024-12-31 e voltou a ser em 2026-03-01; o pedido e do periodo de 2026, que so cobre o vinculo novo: a resposta traz o BDV de Pedro com o vinculo novo, e nao recusa.",
			docPedro, nil, []row{externalAccount("e1")},
			[]row{externalLink("v1", "e1", "p-maria", "PRIMARY_HOLDER", nil, nil, "0003", "99999-9", "DEPOSIT", "2020-01-02"),
				externalLink("v2", "e1", "p-pedro", "LEGAL_REPRESENTATIVE", "2020-01-01", "2024-12-31", "0003", "99999-9", "DEPOSIT", "2020-01-02"),
				externalLink("v3", "e1", "p-pedro", "LEGAL_REPRESENTATIVE", "2026-03-01", nil, "0003", "99999-9", "DEPOSIT", "2020-01-02")}),

		// The ended holder link has no start of its own and an end before the opening of the account: the opening stands
		// for the start, which would come out after the end.
		withPeriod(externalScenario("hp-titular-encerrado-sem-inicio-com-fim-antes-da-abertura-da-conta",
			"Sintetico. O vinculo de titular de Maria na conta 99999-9 da base externa nao tem data de inicio e terminou em 2025-03-01, e a conta foi aberta em 2025-06-01: o inicio que a abertura da conta da ao vinculo ficaria depois do fim. Pedro e o representante legal da conta desde 2025-06-15, e o pedido e dele, do periodo de 2025: o BDV dele levaria o vinculo de Maria com o fim antes do inicio. A geracao e recusada.",
			docPedro, nil, []row{externalAccount("e1")},
			[]row{externalLink("v1", "e1", "p-maria", "PRIMARY_HOLDER", nil, "2025-03-01", "0003", "99999-9", "DEPOSIT", "2025-06-01"),
				externalLink("v2", "e1", "p-pedro", "LEGAL_REPRESENTATIVE", "2025-06-15", nil, "0003", "99999-9", "DEPOSIT", "2025-06-01")}), "2025-01-01", "2025-12-31"),

		externalScenario("fl-representante-com-dois-vinculos-no-periodo",
			"Sintetico. Pedro tem dois vinculos de representante da conta 99999-9 da base externa, os dois no periodo pedido: a pessoa consultada aparece mais de uma vez no instrumento, e a geracao e recusada.",
			docPedro, nil, []row{externalAccount("e1")},
			[]row{externalLink("v1", "e1", "p-maria", "PRIMARY_HOLDER", "2020-01-02", nil, "0003", "99999-9", "DEPOSIT", "2020-01-02"),
				externalLink("v2", "e1", "p-pedro", "LEGAL_REPRESENTATIVE", "2025-06-01", "2026-03-31", "0003", "99999-9", "DEPOSIT", "2020-01-02"),
				externalLink("v3", "e1", "p-pedro", "LEGAL_REPRESENTATIVE", "2026-03-01", nil, "0003", "99999-9", "DEPOSIT", "2020-01-02")}),
	}
}

// changedHolderLinks are the links of the account 99999-9 of the base that changed holder: Maria until `until`, Joao
// from `from`, and Pedro as the legal representative since 2022.
func changedHolderLinks(until, from string) []row {
	return []row{
		externalLink("v1", "e1", "p-maria", "PRIMARY_HOLDER", "2020-01-02", until, "0003", "99999-9", "DEPOSIT", "2020-01-02"),
		externalLink("v2", "e1", "p-joao", "PRIMARY_HOLDER", from, nil, "0003", "99999-9", "DEPOSIT", "2020-01-02"),
		externalLink("v3", "e1", "p-pedro", "LEGAL_REPRESENTATIVE", "2022-01-01", nil, "0003", "99999-9", "DEPOSIT", "2020-01-02"),
	}
}

// withPeriod puts the requested period of a by-person scenario.
func withPeriod(sc scenario, start, end string) scenario {
	sc.st["plugin_ccs.detail_request_header"] = table{requestHeader("by_person", start, end)}

	return sc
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

		// The person who was the holder and is now a representative of the account, with no successor holder.
		externalAccountScenario("fm-conta-sem-titular-vigente-ex-titular-hoje-representante",
			"Sintetico. Maria foi a titular da conta 12345-6 da base externa ate 2024-08-31, sem sucessor, e e a representante legal dela desde 2024-09-01. O pedido e do periodo de 2025: o vinculo de titular terminou antes, e o de representante esta no periodo. A resposta e SitCt 1 com Maria como representante.",
			"2025-01-01", "2025-12-31", []row{externalNumbered("e1", "123456")},
			[]row{externalLink("v1", "e1", "p-maria", "PRIMARY_HOLDER", "2020-01-02", "2024-08-31", "0001", "12345-6", "DEPOSIT", "2020-01-02"),
				externalLink("v2", "e1", "p-maria", "LEGAL_REPRESENTATIVE", "2024-09-01", nil, "0001", "12345-6", "DEPOSIT", "2020-01-02")}),

		externalAccountScenario("fn-conta-sem-titular-vigente-ex-titular-hoje-representante-com-os-dois-vinculos-no-periodo",
			"Sintetico. A mesma conta, com o pedido do periodo de 2024, que cobre os dois vinculos de Maria: ela sai uma vez, como titular, como no cadastro do Midaz.",
			"2024-01-01", "2024-12-31", []row{externalNumbered("e1", "123456")},
			[]row{externalLink("v1", "e1", "p-maria", "PRIMARY_HOLDER", "2020-01-02", "2024-08-31", "0001", "12345-6", "DEPOSIT", "2020-01-02"),
				externalLink("v2", "e1", "p-maria", "LEGAL_REPRESENTATIVE", "2024-09-01", nil, "0001", "12345-6", "DEPOSIT", "2020-01-02")}),

		// The same case with the start of the ended holder link empty on the account base: the account opening stands for it.
		externalAccountScenario("fu-conta-sem-titular-vigente-ex-titular-hoje-representante-com-inicio-do-titular-vazio",
			"Sintetico. A mesma conta do cenario fm, mas o vinculo de titular de Maria nao tem data de inicio (a abertura da conta, 2020-01-02, vale por ele) e terminou em 2024-08-31; ela e a representante legal desde 2024-09-01. O pedido e do periodo de 2025: o vinculo de titular terminou antes, e o de representante esta no periodo. A resposta e SitCt 1 com Maria como representante.",
			"2025-01-01", "2025-12-31", []row{externalNumbered("e1", "123456")},
			[]row{externalLink("v1", "e1", "p-maria", "PRIMARY_HOLDER", nil, "2024-08-31", "0001", "12345-6", "DEPOSIT", "2020-01-02"),
				externalLink("v2", "e1", "p-maria", "LEGAL_REPRESENTATIVE", "2024-09-01", nil, "0001", "12345-6", "DEPOSIT", "2020-01-02")}),

		externalAccountScenario("fv-conta-sem-titular-vigente-ex-titular-hoje-representante-e-outro-representante-com-inicio-do-titular-vazio",
			"Sintetico. A mesma conta do cenario fu, com Pedro tambem representante legal desde 2022-01-01. O pedido e do periodo de 2025: a resposta e SitCt 1 com Maria e Pedro como representantes, e Maria nao fica de fora.",
			"2025-01-01", "2025-12-31", []row{externalNumbered("e1", "123456")},
			[]row{externalLink("v1", "e1", "p-maria", "PRIMARY_HOLDER", nil, "2024-08-31", "0001", "12345-6", "DEPOSIT", "2020-01-02"),
				externalLink("v2", "e1", "p-maria", "LEGAL_REPRESENTATIVE", "2024-09-01", nil, "0001", "12345-6", "DEPOSIT", "2020-01-02"),
				externalLink("v3", "e1", "p-pedro", "LEGAL_REPRESENTATIVE", "2022-01-01", nil, "0001", "12345-6", "DEPOSIT", "2020-01-02")}),

		externalAccountScenario("fj-conta-encerrada-vinculo-anterior-termina-depois-do-encerramento",
			"Sintetico. A conta 12345-6 da base externa foi encerrada em 2025-06-30 e o vinculo de Maria esta gravado como terminado em 2026-03-31; Joao e o titular vigente. O pedido e do periodo de 2026: pela regra do template o vinculo de Maria terminou no encerramento, antes do periodo, e a geracao nao e recusada.",
			"2026-01-01", "2026-12-31", []row{externalNumbered("e1", "123456")},
			[]row{with(externalLink("v1", "e1", "p-maria", "PRIMARY_HOLDER", "2020-01-02", "2026-03-31", "0001", "12345-6", "DEPOSIT", "2020-01-02"), "conta_encerramento", "2025-06-30"),
				with(externalLink("v2", "e1", "p-joao", "PRIMARY_HOLDER", "2025-01-01", nil, "0001", "12345-6", "DEPOSIT", "2020-01-02"), "conta_encerramento", "2025-06-30")}),

		externalAccountScenario("hq-conta-titular-encerrado-sem-inicio-com-fim-antes-da-abertura-da-conta",
			"Sintetico. O vinculo de titular de Maria na conta 12345-6 da base externa nao tem data de inicio e terminou em 2025-03-01, e a conta foi aberta em 2025-06-01: o inicio que a abertura da conta da ao vinculo ficaria depois do fim. O pedido e do periodo de 2025. A geracao e recusada.",
			"2025-01-01", "2025-12-31", []row{externalNumbered("e1", "123456")},
			[]row{externalLink("v1", "e1", "p-maria", "PRIMARY_HOLDER", nil, "2025-03-01", "0001", "12345-6", "DEPOSIT", "2025-06-01")}),

		externalAccountScenario("fq-conta-titular-sem-data-de-inicio-e-sem-abertura",
			"Sintetico. Maria e a titular vigente da conta 12345-6 da base externa, sem data de inicio no vinculo e sem abertura na conta: o titular conta como do periodo e o DtIniVinc sairia vazio. A geracao e recusada.",
			"2026-01-01", "2026-12-31", []row{externalNumbered("e1", "123456")},
			[]row{externalLink("v1", "e1", "p-maria", "PRIMARY_HOLDER", nil, nil, "0001", "12345-6", "DEPOSIT", nil)}),

		underInjunction(externalAccountScenario("et-conta-parte-sob-liminar-em-minusculas-na-base-externa",
			"Sintetico. A conta 12345-6 da base externa tem Maria como titular e a empresa Alfa (CNPJ alfanumerico 12ABC34501DE35 no retrato de liminares) como responsavel, com o documento gravado em minusculas na base: a parte sob liminar e omitida da lista.",
			"2026-01-01", "2026-12-31", []row{externalNumbered("e1", "123456")},
			[]row{externalLink("v1", "e1", "p-maria", "PRIMARY_HOLDER", "2020-01-02", nil, "0001", "12345-6", "DEPOSIT", "2020-01-02"),
				externalLink("v2", "e1", "p-alfa", "RESPONSIBLE_PARTY", "2022-01-01", nil, "0001", "12345-6", "DEPOSIT", "2020-01-02")}), docAlfa),
	}
}
