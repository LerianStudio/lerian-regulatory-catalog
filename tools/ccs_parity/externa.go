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
	docs := map[string]string{"p-maria": docMaria, "p-joao": docJoao, "p-pedro": docPedro}
	names := map[string]string{"p-maria": "Maria Silva", "p-joao": "Joao Souza", "p-pedro": "Pedro Lima"}

	return row{"id": id, "conta_id": account, "pessoa_id": person, "tipo_vinculo": kind, "data_inicio": start, "data_fim": end,
		"excluido_em": nil, "conta_instituicao": partBase, "pessoa_documento": docs[person], "pessoa_nome": names[person],
		"conta_agencia": branch, "conta_numero": number, "conta_tipo": accountType, "conta_abertura": opening, "conta_encerramento": nil}
}

func externalAccount(id string) row {
	return row{"id": id, "instituicao_cnpj_base": partBase, "excluida_em": nil, "migrada_em": nil}
}

// externalScenario puts the Midaz rows and the account base rows side by side for a by-person request.
func externalScenario(name, desc string, consulted string, midaz []row, accounts []row, links []row) scenario {
	s := crm(personPlugin(consulted, noBlock), baseHolders, midaz...)
	s["ccs_base_externa.conta"] = table(accounts)
	s["ccs_base_externa.vinculo"] = table(links)

	return scenario{name: name, desc: desc, docs: []string{"ccs0002", "accs005"}, system: map[string]string{"attemptId": attempt}, st: s}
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
	}
}
