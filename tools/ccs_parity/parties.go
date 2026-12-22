// Copyright (c) 2026 Lerian Studio Ltd.
// Use of this source code is governed by the Elastic License 2.0
// that can be found in the LICENSE file.

package main

import "strings"

// linkedPeople are the scenarios of the person linked to an account that lacks something the file needs: the
// document, the start of the bond or the holder's name. The file of today refuses none of them at the start: the
// party with no start never falls in the period and the generation goes on, the party with no document prints an
// empty document, and the holder with no name prints an empty name (CCS0004 refuses a document that is neither a
// CPF nor a CNPJ). The catalog refuses only what would reach the file, and refuses a party with no start
// whatever its period.

// partyWithoutDocument is a party of the CRM that has a name and no document: the field is empty or null in the source.
func partyWithoutDocument(id, name, role string, start, end any) row {
	r := party("", name, role, start, end)
	r["_id"] = id

	return r
}

// nullDocument turns the empty document of each party of the instrument into null, the way the CRM answers a
// document it never stored.
func nullDocument(a row) row {
	for _, p := range a["_related_parties"].([]row) {
		if p["document"] == "" {
			p["document"] = nil
		}
	}

	return a
}

// holdersWithoutName are the holders of the base with Maria's name left empty.
func holdersWithoutName() table {
	return table{
		holder(hMaria, docMaria, ""),
		holder(hEmpresa, docEmpr, "Empresa X & Cia"),
		holder(hJoao, docJoao, "Joao Souza"),
		holder(hAna, docAna, "Ana Costa"),
		holder(hLuiza, docLuiza, "Luiza Prado"),
	}
}

func linkedPeople() []scenario {
	both := []string{"ccs0002", "accs005"}

	// Maria, the holder of the instrument, with a representative (Pedro) in the period and the party the scenario
	// changes. No co-holder, so the only difference of the catalog in the file is the one the scenario is about.
	instrument := func(extra ...row) row {
		return alias("a1", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", "2020-01-02", nil, "2020-01-02T12:00:00Z",
			append([]row{titularP(), procurad()}, extra...)...)
	}

	// The party with no document ended before the period (2026-01-01 to 2026-12-31).
	endedWithNoDocument := func() row {
		return partyWithoutDocument("p-sem-documento", "Sem Documento", "RESPONSIBLE_PARTY", "2020-02-01T00:00:00Z", "2025-12-31T00:00:00Z")
	}

	// The party with no document is in the period: since 2024-05-01, still open.
	openWithNoDocument := func() row {
		return partyWithoutDocument("p-sem-documento", "Sem Documento", "RESPONSIBLE_PARTY", "2024-05-01T00:00:00Z", nil)
	}

	// The party with no start: the document is there, the date is not.
	noStart := func() row {
		return party(docLuiza, "Luiza Prado", "RESPONSIBLE_PARTY", nil, nil)
	}

	byAccount := func(name, desc string, holders table, aliases ...row) scenario {
		return scenario{name: name, desc: desc, docs: []string{"ccs0004"}, system: map[string]string{"attemptId": attempt},
			st: crm(accountPlugin("0001", noBlock), holders, aliases...)}
	}

	out := []scenario{
		person("bf-pessoa-parte-sem-documento-fora-do-periodo",
			"Sintetico. A pessoa consultada (Maria) e titular de um deposito a vista com um procurador no periodo (Pedro) e uma responsavel sem documento cujo vinculo terminou em 2025-12-31, antes do periodo: a responsavel nao sai, e a geracao nao recusa por ela.",
			both, crm(personPlugin(docMaria, noBlock), baseHolders, instrument(endedWithNoDocument()))),

		byAccount("bg-conta-parte-sem-documento-fora-do-periodo",
			"Sintetico. A conta (agencia 0001, 12345-6) tem o titular (Maria), um procurador no periodo (Pedro) e uma responsavel sem documento cujo vinculo terminou em 2025-12-31, antes do periodo: a responsavel nao sai, e a geracao nao recusa por ela.",
			baseHolders, instrument(endedWithNoDocument())),

		person("bh-pessoa-parte-sem-documento-fora-do-periodo-com-documento-nulo",
			"Sintetico. O mesmo caso do bf, com o documento da responsavel nulo no CRM, e nao vazio: a responsavel nao sai e a geracao nao recusa por ela.",
			both, crm(personPlugin(docMaria, noBlock), baseHolders, nullDocument(instrument(endedWithNoDocument())))),

		person("bi-pessoa-parte-sem-documento-no-periodo",
			"Sintetico. A pessoa consultada (Maria) e titular de um deposito a vista com um procurador (Pedro) e uma responsavel sem documento, cujo vinculo vai de 2024-05-01 em diante, no periodo: o arquivo de hoje lista a responsavel com o documento vazio, e o catalogo recusa a geracao, porque o documento dela iria vazio para o arquivo.",
			both, crm(personPlugin(docMaria, noBlock), baseHolders, instrument(openWithNoDocument()))),

		byAccount("bj-conta-parte-sem-documento-no-periodo",
			"Sintetico. A conta (agencia 0001, 12345-6) tem o titular (Maria), um procurador (Pedro) e uma responsavel sem documento no periodo (de 2024-05-01 em diante): os dois lados recusam a geracao, porque o documento dela nao e um CPF nem um CNPJ.",
			baseHolders, instrument(openWithNoDocument())),

		person("bk-pessoa-parte-sem-documento-no-periodo-pessoa-consultada-sob-liminar",
			"Sintetico. A pessoa consultada (Maria) esta sob liminar, e a conta dela tem uma responsavel sem documento no periodo: a resposta sai SitInfDettPessoa 01 e nenhuma parte vai ao arquivo, entao nada recusa.",
			both, crm(personPlugin(docMaria, block(docMaria)), baseHolders, instrument(openWithNoDocument()))),

		person("bl-pessoa-consultada-e-parte-e-outra-parte-sem-documento-no-periodo",
			"Sintetico. A pessoa consultada (Pedro) e procurador da conta de Maria, que tem uma responsavel sem documento no periodo: o BDV de Pedro leva so o titular no Grupo Vinculado, e a responsavel sem documento nao e impressa, entao nada recusa.",
			both, crm(personPlugin(docPedro, noBlock), baseHolders, instrument(openWithNoDocument()))),

		person("bm-pessoa-duas-partes-sem-documento-fora-do-periodo",
			"Sintetico. A conta de Maria tem duas responsaveis sem documento, com o mesmo papel e o mesmo inicio, ambas encerradas antes do periodo: nenhuma sai, e o arquivo de hoje as ignora e segue. O catalogo recusa a geracao, porque as duas tem a mesma chave da parte (agencia, conta, documento vazio, papel e inicio) e a uniao das fontes nao as distingue; o produto ainda nao aprovou a recusa.",
			both, crm(personPlugin(docMaria, noBlock), baseHolders, instrument(
				partyWithoutDocument("p-sem-documento-1", "Sem Documento Um", "RESPONSIBLE_PARTY", "2020-02-01T00:00:00Z", "2025-12-31T00:00:00Z"),
				partyWithoutDocument("p-sem-documento-2", "Sem Documento Dois", "RESPONSIBLE_PARTY", "2020-02-01T00:00:00Z", "2025-06-30T00:00:00Z")))),

		person("bn-pessoa-duas-partes-sem-documento-uma-no-periodo",
			"Sintetico. A conta de Maria tem duas responsaveis sem documento, com o mesmo papel e o mesmo inicio: uma encerrada antes do periodo e outra aberta. O catalogo recusa a geracao pela mesma colisao de chave do bm (RPT-0138, a combinacao chegou mais de uma vez: as duas tem a mesma chave da parte, com a agencia, a conta, o documento vazio, o papel e o inicio), e nao junta as duas linhas; a recusa e da chave repetida, e nao de a segunda, que esta no periodo, ir sem documento ao arquivo.",
			both, crm(personPlugin(docMaria, noBlock), baseHolders, instrument(
				partyWithoutDocument("p-sem-documento-1", "Sem Documento Um", "RESPONSIBLE_PARTY", "2020-02-01T00:00:00Z", "2025-12-31T00:00:00Z"),
				partyWithoutDocument("p-sem-documento-2", "Sem Documento Dois", "RESPONSIBLE_PARTY", "2020-02-01T00:00:00Z", nil)))),

		person("bo-pessoa-parte-sem-inicio",
			"Sintetico. A pessoa consultada (Maria) e titular de um deposito a vista com um procurador (Pedro) e uma responsavel (Luiza) cujo vinculo nao tem data de inicio: o arquivo de hoje a deixa fora do periodo e segue, e o catalogo recusa a geracao, porque sem a data nao sabe se ela esta no periodo.",
			both, crm(personPlugin(docMaria, noBlock), baseHolders, instrument(noStart()))),

		byAccount("bp-conta-parte-sem-inicio",
			"Sintetico. A conta (agencia 0001, 12345-6) tem o titular (Maria), um procurador (Pedro) e uma responsavel (Luiza) cujo vinculo nao tem data de inicio: o arquivo de hoje a deixa fora do periodo e segue, e o catalogo recusa a geracao.",
			baseHolders, instrument(noStart())),

		person("bq-pessoa-titular-sem-nome",
			"Sintetico. A pessoa consultada (Maria) e titular de um deposito a vista e o cadastro dela nao tem nome: o arquivo de hoje sai com NomPessoa vazio, e o catalogo recusa o BDV que sairia sem o nome do titular.",
			both, crm(personPlugin(docMaria, noBlock), holdersWithoutName(), instrument())),

		byAccount("br-conta-titular-sem-nome",
			"Sintetico. A conta (agencia 0001, 12345-6) tem a titular (Maria) sem nome no cadastro: o arquivo de hoje lista a titular com NomPessoa vazio, e o catalogo o lista igual.",
			holdersWithoutName(), instrument()),

		person("bs-pessoa-titular-sem-nome-conta-de-outra-pessoa",
			"Sintetico. A pessoa consultada (Ana) so tem uma conta, e a titular de outra conta (Maria) esta sem nome no cadastro: a conta de Maria nao entra na resposta, nenhum lado a le, e a geracao nao recusa.",
			both, crm(personPlugin(docAna, noBlock), holdersWithoutName(), instrument(),
				alias("a9", hAna, docAna, "0001", "77777-7", "DEPOSIT", "2018-01-01", nil, "2018-01-01T12:00:00Z",
					party(docAna, "Ana Costa", "PRIMARY_HOLDER", "2018-01-01T00:00:00Z", nil)))),
	}

	// The template of today runs alone: the CRM client of the br-ccs that comes before it refuses an instrument with a
	// party that has no document or no readable start, and what is measured here is what each template does with it.
	for i := range out {
		out[i].templateOnly = !strings.Contains(out[i].name, "titular-sem-nome")
	}

	// The whole flow of the br-ccs, for the cases where the client's refusal decides: today nothing is generated.
	whole := func(from, name string) {
		for _, sc := range out {
			if sc.name == from {
				sc.name = name
				sc.desc += " Pelo fluxo inteiro do br-ccs de hoje, o cliente do CRM recusa antes do template o instrumento com uma parte sem documento ou sem inicio legivel."
				sc.templateOnly = false
				out = append(out, sc)

				return
			}
		}

		panic("no scenario " + from)
	}

	whole("bf-pessoa-parte-sem-documento-fora-do-periodo", "bt-pessoa-parte-sem-documento-fora-do-periodo-no-fluxo-do-br-ccs")
	whole("bg-conta-parte-sem-documento-fora-do-periodo", "bu-conta-parte-sem-documento-fora-do-periodo-no-fluxo-do-br-ccs")
	whole("bi-pessoa-parte-sem-documento-no-periodo", "bv-pessoa-parte-sem-documento-no-periodo-no-fluxo-do-br-ccs")
	whole("bo-pessoa-parte-sem-inicio", "bw-pessoa-parte-sem-inicio-no-fluxo-do-br-ccs")
	whole("bp-conta-parte-sem-inicio", "bx-conta-parte-sem-inicio-no-fluxo-do-br-ccs")

	return out
}
