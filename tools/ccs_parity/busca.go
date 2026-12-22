// Copyright (c) 2026 Lerian Studio Ltd.
// Use of this source code is governed by the Elastic License 2.0
// that can be found in the LICENSE file.

package main

// accountLookups are the by-account scenarios that tell apart the two ways of searching an account: the way the
// br-ccs adapter of the CRM searches it (the stored account must be the glued number or the number with its check
// digit set apart, exactly; the branch is compared by its canonical form, so "1" and "0001" are the same branch)
// and a search that drops every hyphen and compares the branches as written.
func accountLookups() []scenario {
	return []scenario{
		account("aw-conta-agencia-gravada-sem-zeros",
			"Sintetico. A consulta pede a agencia 0001 e a conta 12345-6; o cadastro grava a agencia como 1 (sem os zeros): a agencia e a mesma, e SitCt 1 com o titular (TpVincBDV 1), o cotitular (2) e o procurador (3).",
			"0001", noBlock,
			alias("a1", hMaria, docMaria, "1", "12345-6", "DEPOSIT", "2020-01-02", nil, "2020-01-02T12:00:00Z",
				titularP(), cotitular(), procurad())),

		account("ax-conta-agencia-consultada-sem-zeros",
			"Sintetico. A consulta pede a agencia 1 (sem os zeros) e a conta 12345-6; o cadastro grava a agencia 0001: a agencia e a mesma, e SitCt 1 com o titular, o cotitular e o procurador.",
			"1", noBlock, a1()),

		account("ay-conta-gravada-com-hifen-fora-do-digito",
			"Sintetico. A consulta pede a agencia 0001 e a conta 12345-6, que o cadastro grava colada ou com o digito separado (12345-6). Um segundo instrumento da mesma agencia grava a conta como 1234-56, com o hifen fora do lugar do digito: essa grafia nao e a conta consultada, e so o primeiro instrumento responde (SitCt 1 com o titular, o cotitular e o procurador).",
			"0001", noBlock, a1(),
			alias("a4", hAna, docAna, "0001", "1234-56", "DEPOSIT", "2018-01-01", nil, "2018-01-01T12:00:00Z")),
	}
}
