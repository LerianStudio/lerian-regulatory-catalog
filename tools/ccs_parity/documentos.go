// Copyright (c) 2026 Lerian Studio Ltd.
// Use of this source code is governed by the Elastic License 2.0
// that can be found in the LICENSE file.

package main

// The documents of the people of a relationship are written by the CRM as they came: the Midaz only checks that a
// related party's document is not empty, and its searches take no formatting off the stored value. The portrait of
// injunctions carries the documents in the canonical form of the br-ccs (letters upper case, nothing else but
// letters and digits). So a protected person written in another form (lower case letters, a tab or a no-break space
// at an edge, an underscore) has to be recognised by the canonical form of what is written, before the injunction
// is looked up, or the file prints the name and the document of a person the institution may not inform on.

const (
	// docAlfa is an alphanumeric CNPJ, the form the Receita issues from July 2026, written as the portrait carries it.
	docAlfa = "12ABC34501DE35"
	hAlfa   = "88888888-8888-4888-8888-888888888888"

	// nbsp is the no-break space, written by its bytes: an escape typed as text arrives decoded.
	nbsp = "\xc2\xa0"
)

// writtenDocuments are the scenarios of a person under injunction written in the CRM in another form than the
// canonical one, and of two documents of the same person written in two forms.
func writtenDocuments() []scenario {
	both := []string{"ccs0002", "accs005"}

	// partyWritten is Maria's instrument with a representative (Pedro) of an ordinary document, and a party that the
	// portrait protects, written as written. The holder is Maria; the party is a company (the alphanumeric CNPJ) or a
	// person, as the case asks.
	partyWritten := func(written, name string) row {
		return alias("a1", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", "2020-01-02", nil, "2020-01-02T12:00:00Z",
			titularP(), party(written, name, "LEGAL_REPRESENTATIVE", "2022-01-01T00:00:00Z", nil))
	}

	// companyHolder is the instrument of a company whose document is written as written; Pedro is its representative.
	companyHolder := func(written string, extra ...row) (row, table) {
		a := alias("a1", hAlfa, written, "0001", "12345-6", "DEPOSIT", "2020-01-02", nil, "2020-01-02T12:00:00Z",
			append([]row{party(written, "Empresa Alfa Ltda", "PRIMARY_HOLDER", "2020-01-02T00:00:00Z", nil),
				party(docPedro, "Pedro Lima", "LEGAL_REPRESENTATIVE", "2022-01-01T00:00:00Z", nil)}, extra...)...)

		return a, append(table{holder(hAlfa, written, "Empresa Alfa Ltda")}, baseHolders...)
	}

	tabAndNbsp := "\t" + docPedro + nbsp

	var out []scenario

	for _, f := range []struct{ name, desc, written, name2 string }{
		{"ck-pessoa-parte-sob-liminar-em-minusculas",
			"Sintetico. Maria e a titular; a empresa Alfa (CNPJ alfanumerico 12ABC34501DE35, que o retrato de liminares traz em maiusculas) e representante legal e esta sob liminar, e o CRM a grava em minusculas (12abc34501de35): a parte sob liminar tem de sair como SitInfDettVincd 01, sem o nome nem o documento.",
			"12abc34501de35", "Empresa Alfa Ltda"},
		{"cl-pessoa-parte-sob-liminar-com-tab-e-nbsp",
			"Sintetico. Pedro, procurador de Maria, esta sob liminar e o CRM grava o documento dele com um tab no comeco e um espaco sem quebra no fim: a parte sob liminar tem de sair como SitInfDettVincd 01, sem o nome nem o documento.",
			tabAndNbsp, "Pedro Lima"},
		{"cm-pessoa-parte-sob-liminar-com-sublinhado",
			"Sintetico. Pedro, procurador de Maria, esta sob liminar e o CRM grava o documento dele com um sublinhado no meio (444444_44444): a parte sob liminar tem de sair como SitInfDettVincd 01, sem o nome nem o documento.",
			"444444_44444", "Pedro Lima"},
	} {
		blocked := docPedro
		if f.written == "12abc34501de35" {
			blocked = docAlfa
		}

		out = append(out, person(f.name, f.desc, both, crm(personPlugin(docMaria, block(blocked)), baseHolders, partyWritten(f.written, f.name2))))
	}

	// The same three, by account (CCS0004).
	for _, f := range []struct{ name, desc, written, name2 string }{
		{"cq-conta-parte-sob-liminar-em-minusculas",
			"Sintetico. Consulta por conta (agencia 0001, 12345-6): a empresa Alfa (CNPJ alfanumerico 12ABC34501DE35 no retrato de liminares) e representante legal e esta sob liminar, e o CRM a grava em minusculas: a parte tem de ser omitida da lista.",
			"12abc34501de35", "Empresa Alfa Ltda"},
		{"cr-conta-parte-sob-liminar-com-tab-e-nbsp",
			"Sintetico. Consulta por conta: Pedro esta sob liminar e o CRM grava o documento dele com um tab no comeco e um espaco sem quebra no fim: ele tem de ser omitido da lista, e nao recusar a geracao por um documento que nao e CPF nem CNPJ.",
			tabAndNbsp, "Pedro Lima"},
		{"cs-conta-parte-sob-liminar-com-sublinhado",
			"Sintetico. Consulta por conta: Pedro esta sob liminar e o CRM grava o documento dele com um sublinhado no meio (444444_44444): ele tem de ser omitido da lista, e nao recusar a geracao por um documento que nao e CPF nem CNPJ.",
			"444444_44444", "Pedro Lima"},
	} {
		blocked := docPedro
		if f.written == "12abc34501de35" {
			blocked = docAlfa
		}

		out = append(out, account(f.name, f.desc, "0001", block(blocked), partyWritten(f.written, f.name2)))
	}

	// The holder under injunction, written in lower case, listed in the group of linked people of whoever is consulted.
	holderAlias, holders := companyHolder("12abc34501de35")
	out = append(out, person("cn-pessoa-titular-sob-liminar-em-minusculas",
		"Sintetico. Pedro, representante legal da empresa Alfa, e a pessoa consultada: o grupo vinculado traz so o titular, a empresa, que esta sob liminar (12ABC34501DE35 no retrato) e que o CRM grava em minusculas: o titular tem de sair como SitInfDettVincd 01.",
		both, crm(personPlugin(docPedro, block(docAlfa)), holders, holderAlias)))

	holderAlias, holders = companyHolder("12abc34501de35")
	out = append(out, account("ct-conta-titular-sob-liminar-em-minusculas",
		"Sintetico. Consulta por conta da empresa Alfa, que esta sob liminar (12ABC34501DE35 no retrato) e o CRM grava em minusculas, com Pedro de representante: SitCt 1 com so o Pedro; o titular sob liminar e omitido.",
		"0001", block(docAlfa), holderAlias))
	out[len(out)-1].st["plugin_crm.holders"] = holders

	// The holder listed among the parties of its own instrument, in another form than the holder's: it is the holder
	// and not another linked person.
	selfAlias, holders := companyHolder("12ABC34501DE35")
	for _, p := range selfAlias["_related_parties"].([]row) {
		if p["role"] == "PRIMARY_HOLDER" {
			p["document"] = "12abc34501de35"
		}
	}

	out = append(out, person("cp-pessoa-parte-igual-ao-titular-em-minusculas",
		"Sintetico. A pessoa consultada e a empresa Alfa, titular de um instrumento em que ela mesma consta como parte, e o CRM grava o documento da parte em minusculas e o do titular em maiusculas: a empresa e a titular e nao outra pessoa vinculada, e o grupo vinculado traz so Pedro.",
		both, crm(personPlugin(docAlfa, noBlock), holders, selfAlias)))

	// Two parties that are one person, written in two forms, with the same role and the same start.
	twice := func() row {
		return alias("a1", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", "2020-01-02", nil, "2020-01-02T12:00:00Z",
			titularP(), party("444.444.444-44", "Pedro Lima", "LEGAL_REPRESENTATIVE", "2022-01-01T00:00:00Z", nil), party(docPedro, "Pedro Lima", "LEGAL_REPRESENTATIVE", "2022-01-01T00:00:00Z", nil))
	}
	// The ids of the two parties differ: party() derives it from the document.
	out = append(out, person("cu-pessoa-parte-repetida-gravada-de-duas-formas",
		"Sintetico. Pedro consta duas vezes como representante legal de Maria, com o mesmo inicio, escrito 444.444.444-44 e 44444444444: o arquivo de hoje o imprime duas vezes.",
		both, crm(personPlugin(docMaria, noBlock), baseHolders, twice())))
	out = append(out, account("cv-conta-parte-repetida-gravada-de-duas-formas",
		"Sintetico. Consulta por conta: Pedro consta duas vezes como representante legal, com o mesmo inicio, escrito 444.444.444-44 e 44444444444: o arquivo de hoje o imprime duas vezes.",
		"0001", noBlock, twice()))

	// A party the portrait does not protect, written in another form: the file prints the canonical document.
	// Only the CCS0002 takes an alphanumeric CNPJ in the linked person: the XSD of the ACCS005 accepts 11 or 14 digits there.
	out = append(out, person("cw-pessoa-parte-sem-liminar-gravada-em-minusculas",
		"Sintetico. A empresa Alfa, representante legal de Maria, nao esta sob liminar e o CRM grava o CNPJ alfanumerico dela em minusculas: o arquivo de hoje o imprime como gravado, e o catalogo o imprime canonico (em maiusculas).",
		[]string{"ccs0002"}, crm(personPlugin(docMaria, noBlock), baseHolders, partyWritten("12abc34501de35", "Empresa Alfa Ltda"))))
	out = append(out, person("cx-pessoa-parte-sem-liminar-gravada-com-sublinhado",
		"Sintetico. Pedro, representante legal de Maria, nao esta sob liminar e o CRM grava o documento dele com um sublinhado no meio (444444_44444): o arquivo de hoje o imprime como gravado, e o catalogo o imprime canonico (so os algarismos).",
		both, crm(personPlugin(docMaria, noBlock), baseHolders, partyWritten("444444_44444", "Pedro Lima"))))
	out = append(out, account("cy-conta-parte-sem-liminar-gravada-em-minusculas",
		"Sintetico. Consulta por conta: a empresa Alfa, representante legal, nao esta sob liminar e o CRM grava o CNPJ alfanumerico dela em minusculas: o arquivo de hoje o imprime como gravado, e o catalogo o imprime canonico (em maiusculas).",
		"0001", noBlock, partyWritten("12abc34501de35", "Empresa Alfa Ltda")))
	out = append(out, account("cz-conta-parte-sem-liminar-gravada-com-sublinhado",
		"Sintetico. Consulta por conta: Pedro, representante legal, nao esta sob liminar e o CRM grava o documento dele com um sublinhado no meio (444444_44444): o arquivo de hoje recusa a geracao (o documento nao e CPF nem CNPJ), e o catalogo imprime o documento canonico.",
		"0001", noBlock, partyWritten("444444_44444", "Pedro Lima")))

	return out
}

// documentsNormalized is the id the manuals give to the difference of this file: the documents of the people reach the
// template canonical, and a person under injunction is found whatever the form the CRM wrote her document in.
const documentsNormalized = "documentos-normalizados"

// protectedLinked is the linked person that today's file prints with name and document and the catalog, which
// finds her under injunction, prints as SitInfDettVincd 01 (CCS0002 and ACCS005): the group of the person, written
// as the file of today wrote it.
func protectedLinked(doc, tp, written, name, start string) declared {
	l := layouts[doc]
	tag := map[string]string{"ccs0002": "Grupo_CCS0002_PessoaVincd", "accs005": "Grupo_CCS0005_PessoaVincd"}[doc]
	de := "<" + tag + ">\n" + sp(l.vinc) + "<TpVinc>" + tp + "</TpVinc>\n" + sp(l.vinc) + "<CNPJ_CPFPessoaVincd>" + written + "</CNPJ_CPFPessoaVincd>\n" +
		sp(l.vinc) + "<NomPessoaVincd>" + name + "</NomPessoaVincd>\n" + sp(l.vinc) + "<DtIniVinc>" + start + "</DtIniVinc>\n" + sp(l.vinc-2) + "</" + tag + ">"

	return declared{ID: documentsNormalized, De: de, Para: "<SitInfDettVincd>01</SitInfDettVincd>", N: 1}
}

// holderListedTwice is the holder that today's file lists among her own linked people because the document of the
// party is written in another form than the holder's: the group the catalog does not print.
func holderListedTwice(doc, tp, written, name, start string) declared {
	v := layouts[doc].vinc - 4
	group := map[string]string{"ccs0002": "Grupo_CCS0002_Vincd", "accs005": "Grupo_CCS0005_Vincd"}[doc]
	person := protectedLinked(doc, tp, written, name, start).De

	return declared{ID: documentsNormalized, De: sp(v) + "<" + group + ">\n" + sp(v+2) + person + "\n" + sp(v) + "</" + group + ">\n", Para: "", N: 1}
}

// protectedPerson is the person of a by-account answer that today's file prints and the catalog, which finds her under
// injunction, omits (CCS0004 has no situation by person).
func protectedPerson(tpPessoa, written, name, bond, start string) declared {
	de := sp(8) + "<Grupo_CCS0004_Pessoa>\n" + sp(10) + "<TpPessoa>" + tpPessoa + "</TpPessoa>\n" + sp(10) + "<CNPJ_CPFPessoa>" + written + "</CNPJ_CPFPessoa>\n" +
		sp(10) + "<NomPessoa>" + name + "</NomPessoa>\n" + sp(10) + "<TpVincBDV>" + bond + "</TpVincBDV>\n" + sp(10) + "<DtIniVinc>" + start + "</DtIniVinc>\n" +
		sp(8) + "</Grupo_CCS0004_Pessoa>\n"

	return declared{ID: documentsNormalized, De: de, Para: "", N: 1}
}

// printedCanonical is the document of a linked person that today's file prints as the CRM wrote it and the catalog
// prints canonical (CCS0002, ACCS005 and CCS0004): the element and the written and canonical forms.
func printedCanonical(element, written, canonical string) declared {
	return declared{ID: documentsNormalized, De: "<" + element + ">" + written + "</" + element + ">", Para: "<" + element + ">" + canonical + "</" + element + ">", N: 1}
}
