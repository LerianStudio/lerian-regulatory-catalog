// Copyright (c) 2026 Lerian Studio Ltd.
// Use of this source code is governed by the Elastic License 2.0
// that can be found in the LICENSE file.

package main

// declared is one difference between the file of today and the file of the catalog
// that a scenario states. The id MUST exist in the manual of the document; the tool
// reads from the manual whether the product approved it.
//
// Three shapes. A reorder says the blocks of one element (Tag) come in another order
// in the catalog's file: Order[i] is the position, in today's file, of the block the
// catalog prints i-th. A substitution says what the file of today prints (De) where the
// catalog prints something else (Para), N times: the tool applies it to the file of
// today and then demands exact equality. A refusal says one side refuses the
// generation (Side "antigo" or "novo") with a message that contains Message: no
// bytes of the other side are compared. A refusal by both sides (Side "ambos") has
// no id: the two sides do the same thing, so there is no difference to list. Message
// is what today says and MessageNovo what the catalog says.
type declared struct {
	Tag         string
	Order       []int
	ID          string
	De          string
	Para        string
	N           int
	Side        string
	Message     string
	MessageNovo string
}

type scenario struct {
	name   string
	desc   string
	docs   []string
	system map[string]string
	st     stores
	// utc00to03 marks a scenario with an instant between 00:00 and 03:00 UTC: the
	// control that runs the side of today in America/Sao_Paulo must make it differ.
	utc00to03 bool
	// declared, per document.
	declared map[string][]declared
	// templateOnly runs the file of today without the decision of the br-ccs that comes before it (the CRM
	// client, which refuses an alias whose opening date is not a date, and the resolver), so the template
	// meets every instrument itself.
	templateOnly bool
}

func person(name, desc string, docs []string, s stores) scenario {
	return scenario{name: name, desc: desc, docs: docs, system: map[string]string{"attemptId": attempt}, st: s}
}

func account(name, desc, branch string, lim table, aliases ...row) scenario {
	return scenario{name: name, desc: desc, docs: []string{"ccs0004"}, system: map[string]string{"attemptId": attempt},
		st: crm(accountPlugin(branch, lim), baseHolders, aliases...)}
}

func allScenarios() []scenario {
	both := []string{"ccs0002", "accs005"}
	var out []scenario

	out = append(out, person("a-pessoa-resposta-normal",
		"Sintetico. A pessoa consultada (Maria) e a titular de um deposito a vista com um cotitular (PRIMARY_HOLDER de outra pessoa, TpVinc 2), um procurador (LEGAL_REPRESENTATIVE, TpVinc 3) e ela mesma listada como PRIMARY_HOLDER do instrumento, que fica fora da lista de vinculados. A conta de outro titular nao entra.",
		both, crm(personPlugin(docMaria, noBlock), baseHolders, a1(),
			alias("a9", hAna, docAna, "0001", "77777-7", "DEPOSIT", "2018-01-01", nil, "2018-01-01T12:00:00Z"))))

	out = append(out, person("b-pessoa-varias-contas-e-partes",
		"Sintetico. A pessoa consultada (Maria) em quatro instrumentos: titular de um deposito a vista com cotitular e procurador, titular de uma poupanca encerrada em 2026-03-31 (dentro do periodo), responsavel de uma conta de pagamento de uma empresa (vinculada, TpVincBDV 3, conta sem agencia) e cotitular da conta de outro titular (vinculada, TpVincBDV 2).",
		both, crm(personPlugin(docMaria, noBlock), baseHolders, a1(),
			alias("a2", hMaria, docMaria, "0001", "99999-0", "SAVINGS", "2010-01-01", "2026-03-31T00:00:00Z", "2010-01-01T12:00:00Z",
				party(docMaria, "Maria Silva", "PRIMARY_HOLDER", "2010-01-01T00:00:00Z", nil)),
			alias("a3", hEmpresa, docEmpr, nil, "55555-5", "PAYMENT", "2018-03-01T10:00:00-03:00", nil, "2018-03-01T13:00:00Z",
				party(docMaria, "Maria Silva", "RESPONSIBLE_PARTY", "2023-05-01T00:00:00Z", "2026-11-30T00:00:00Z")),
			alias("a5", hJoao, docJoao, "0002", "31313-1", "DEPOSIT", "2019-09-09", nil, "2019-09-09T12:00:00Z",
				party(docJoao, "Joao Souza", "PRIMARY_HOLDER", "2019-09-09T00:00:00Z", nil),
				party(docMaria, "Maria Silva", "PRIMARY_HOLDER", "2024-02-01T00:00:00Z", nil)))))

	out = append(out, person("c-pessoa-negativa",
		"Sintetico. A pessoa consultada (Maria) so tem uma poupanca encerrada em 2015, antes do periodo pedido (2026): nenhum relacionamento no periodo, e o template gera a resposta negativa, SitInfDettPessoa 02.",
		both, crm(personPlugin(docMaria, noBlock), baseHolders,
			alias("a2", hMaria, docMaria, "0001", "99999-0", "SAVINGS", "2010-01-01", "2015-06-30T00:00:00Z", "2010-01-01T12:00:00Z"))))

	out = append(out, person("d-pessoa-liminar-com-conta",
		"Sintetico. A pessoa consultada (Maria) esta sob liminar e tem um deposito a vista no periodo: SitInfDettPessoa 01 e o grupo do participante omitido, no lugar da conta.",
		both, crm(personPlugin(docMaria, block(docMaria)), baseHolders, a1())))

	out = append(out, person("e-pessoa-liminar-sem-conta",
		"Sintetico. A pessoa consultada (Maria) esta sob liminar e nao tem relacionamento no periodo: a resposta negativa sai com SitInfDettPessoa 01, nao 02.",
		both, crm(personPlugin(docMaria, block(docMaria)), baseHolders)))

	out = append(out, person("f-pessoa-liminar-de-vinculado",
		"Sintetico. A pessoa consultada (Maria) nao tem liminar, mas o procurador da conta (Pedro) tem: o vinculado sai com SitInfDettVincd 01 e sem os dados dele; o cotitular sai normal.",
		both, crm(personPlugin(docMaria, block(docPedro)), baseHolders, a1())))

	out = append(out, account("g-conta-ativa",
		"Sintetico. Consulta por conta (agencia 0001, conta 12345-6) de um deposito a vista ativo: SitCt 1 com o titular (TpVincBDV 1), o cotitular (2) e o procurador (3), cada um com o inicio do vinculo; o titular listado como parte nao se repete.",
		"0001", noBlock, a1(),
		alias("a4", hAna, docAna, "0002", "12345-6", "DEPOSIT", "2018-01-01", nil, "2018-01-01T12:00:00Z")))

	out = append(out, account("h-conta-inexistente",
		"Sintetico. A consulta pede a agencia 0003, onde a conta 12345-6 nao existe (so a 0001 a tem): SitCt 2, conta inexistente, com o grupo reduzido ao SitCt.",
		"0003", noBlock, a1()))

	out = append(out, account("i-conta-encerrada",
		"Sintetico. A conta (agencia 0001, 12345-6) foi encerrada em 2026-06-30, dentro do periodo, e o procurador encerrou o vinculo antes: SitCt 3 com DtFimVinc do titular e do vinculo encerrado.",
		"0001", noBlock,
		alias("a1", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", "2020-01-02", "2026-06-30T00:00:00Z", "2020-01-02T12:00:00Z",
			titularP(), cotitular(), party(docPedro, "Pedro Lima", "LEGAL_REPRESENTATIVE", "2022-01-01T00:00:00Z", "2026-02-28T00:00:00Z"))))

	out = append(out, account("j-conta-sob-liminar",
		"Sintetico. Toda pessoa vinculada a conta no periodo (titular, cotitular e procurador) esta sob liminar: SitCt 4, sem nenhuma pessoa listada.",
		"0001", block(docMaria, docJoao, docPedro), a1()))

	out = append(out, account("k-conta-com-um-vinculado-sob-liminar",
		"Sintetico. Entre os vinculados a conta so o procurador (Pedro) esta sob liminar: SitCt 1, e ele e omitido da lista; titular e cotitular saem.",
		"0001", block(docPedro), a1()))

	out = append(out, archives()...)
	out = append(out, extras()...)
	out = append(out, dates()...)
	out = append(out, fractions()...)
	out = append(out, emptyParticipants()...)
	out = append(out, writtenDocuments()...)
	out = append(out, accountKeys()...)
	out = append(out, instruments()...)
	out = append(out, accountLookups()...)
	out = append(out, linkedPeople()...)

	return declare(out)
}

func archives() []scenario {
	sys := map[string]string{"batchId": batch}
	hs := table{holder(hMaria, docMaria, "Maria Silva"), holder(hJoao, docJoao, "Joao Souza"), holder(hAna, docAna, "Ana Costa"), holder(hOutra, docOutra, "Outra Pessoa")}

	return []scenario{
		{name: "l-arquivo-inclusao-encerramento-e-exclusao", docs: []string{"accs001"}, system: sys,
			desc: "Sintetico. A atualizacao diaria de 2026-12-10 sobre um espelho com tres relacionamentos aceitos. Inclusao: Maria abriu uma conta em 2026-12-08, com cotitular (Joao) e procurador (Pedro, sem cadastro de titular), e nenhum deles esta no espelho. Encerramento: a conta de Ana, aceita desde 2020-05-01, foi encerrada em 2026-12-05. Exclusao: o espelho guarda o relacionamento de Outra desde 2026-11-15, mas a conta abriu em 2026-11-01, e o inicio errado e excluido e o certo incluido.",
			st: fileStores(
				table{mirrored(docAna, "F", "2020-05-01", nil), mirrored(docOutra, "F", "2026-11-15", nil)}, nil, nil, hs,
				alias("c1", hMaria, docMaria, "0001", "10001-1", "DEPOSIT", "2026-12-08", nil, "2026-12-08T12:00:00Z",
					party(docMaria, "Maria Silva", "PRIMARY_HOLDER", "2026-12-08T00:00:00Z", nil),
					party(docJoao, "Joao Souza", "PRIMARY_HOLDER", "2026-12-08T00:00:00Z", nil),
					party(docPedro, "Pedro Lima", "LEGAL_REPRESENTATIVE", "2026-12-08T00:00:00Z", nil)),
				alias("c2", hAna, docAna, "0001", "20002-2", "DEPOSIT", "2020-05-01", "2026-12-05T00:00:00Z", "2020-05-01T12:00:00Z"),
				alias("c3", hOutra, docOutra, "0001", "30003-3", "DEPOSIT", "2026-11-01", nil, "2026-11-01T12:00:00Z"))},

		{name: "m-arquivo-evento-entre-meia-noite-e-3h-utc", docs: []string{"accs001"}, system: sys, utc00to03: true,
			desc: "Sintetico. Dois eventos entre 00:00 e 03:00 UTC de 2026-12-09, que sao 21h a 24h de 2026-12-08 em Brasilia. Maria tem uma conta sem data de abertura criada as 01:30 UTC de 2026-12-09: o inicio sai 2026-12-09, o dia UTC. A conta de Ana, aceita desde 2020-05-01, foi apagada as 02:15 UTC de 2026-12-09 sem data de encerramento: o fim sai 2026-12-09. O contrato declara o fuso UTC para os instantes do CRM.",
			st: fileStores(
				table{mirrored(docAna, "F", "2020-05-01", nil)}, nil, nil, hs,
				alias("c1", hMaria, docMaria, "0001", "10001-1", "DEPOSIT", nil, nil, "2026-12-09T01:30:00Z"),
				with(alias("c2", hAna, docAna, "0001", "20002-2", "DEPOSIT", "2020-05-01", nil, "2020-05-01T12:00:00Z"), "deleted_at", "2026-12-09T02:15:00Z"))},
	}
}
