// Copyright (c) 2026 Lerian Studio Ltd.
// Use of this source code is governed by the Elastic License 2.0
// that can be found in the LICENSE file.

package main

import "strings"

// What each scenario declares. A difference is declared by the id it has in the
// manual of the document; the tool reads from the manual whether it is approved.

// refusedByTheOpeningPattern is what the engine says when the opening does not fit the contract's pattern: a day, or
// an instant with a zone.
const refusedByTheOpeningPattern = "requires the whole value to match"

func sp(n int) string { return strings.Repeat(" ", n) }

func joinLines(indent int, lines ...string) string {
	return strings.Join(lines, "\n"+sp(indent))
}

// layout is where the elements sit in the file of each document.
type layout struct {
	field      int // the elements of the participant group
	vincdLines []string
	vinc       int // TpVinc
}

var layouts = map[string]layout{
	"ccs0002": {field: 10, vincdLines: []string{"<Grupo_CCS0002_Vincd>", "<Grupo_CCS0002_PessoaVincd>"}, vinc: 14},
	"accs005": {field: 12, vincdLines: []string{"<Repet_CCS0005_Vincd>", "<Grupo_CCS0005_Vincd>", "<Grupo_CCS0005_PessoaVincd>"}, vinc: 18},
}

// coHolderListed is the co-holder the file of today prints with TpVinc 1 in the
// group of the holder, and the catalog prints with 2 (CCS0002 and ACCS005): the
// text from the account number to the first linked person, whose document names
// the co-holder.
func coHolderListed(doc, account, holderName, start, coHolder string) declared {
	return coHolderListedUntil(doc, account, holderName, start, "", coHolder)
}

// coHolderListedUntil is coHolderListed for an account closed on end (empty: still open), whose DtFim comes after
// the DtIni of the holder.
func coHolderListedUntil(doc, account, holderName, start, end, coHolder string) declared {
	l := layouts[doc]
	de := "<CtCli>" + account + "</CtCli>\n" + sp(l.field) + "<TpVincBDV>1</TpVincBDV>\n" + sp(l.field) + "<NomPessoa>" + holderName + "</NomPessoa>\n" +
		sp(l.field) + "<DtIni>" + start + "</DtIni>"
	if end != "" {
		de += "\n" + sp(l.field) + "<DtFim>" + end + "</DtFim>"
	}

	indent := l.field

	for i, tag := range l.vincdLines {
		if i > 0 {
			indent += 2
		}

		de += "\n" + sp(indent) + tag
	}

	de += "\n" + sp(l.vinc) + "<TpVinc>1</TpVinc>\n" + sp(l.vinc) + "<CNPJ_CPFPessoaVincd>" + coHolder + "</CNPJ_CPFPessoaVincd>"

	return declared{ID: "cotitular-codigo-2", De: de, Para: strings.Replace(de, "<TpVinc>1</TpVinc>", "<TpVinc>2</TpVinc>", 1), N: 1}
}

// coHolderLinked is the co-holder listed among the linked people of the holder, wherever the list puts him: the
// TpVinc 1 the file of today prints for him is 2 in the catalog (CCS0002 and ACCS005).
func coHolderLinked(doc, coHolder string) declared {
	l := layouts[doc]
	de := "<TpVinc>1</TpVinc>\n" + sp(l.vinc) + "<CNPJ_CPFPessoaVincd>" + coHolder + "</CNPJ_CPFPessoaVincd>"

	return declared{ID: "cotitular-codigo-2", De: de, Para: strings.Replace(de, "<TpVinc>1</TpVinc>", "<TpVinc>2</TpVinc>", 1), N: 1}
}

// coHolderConsulted is the bond of the consulted person, a co-holder of the
// instrument: TpVincBDV 1 today, 2 in the catalog (CCS0002 and ACCS005).
func coHolderConsulted(doc, account string) declared {
	l := layouts[doc]
	de := "<CtCli>" + account + "</CtCli>\n" + sp(l.field) + "<TpVincBDV>1</TpVincBDV>"

	return declared{ID: "cotitular-codigo-2", De: de, Para: strings.Replace(de, "<TpVincBDV>1", "<TpVincBDV>2", 1), N: 1}
}

// coHolderOfAccount is the co-holder of a by-account answer (CCS0004): TpVincBDV 1
// today, 2 in the catalog, after the person's name.
func coHolderOfAccount(name string) declared {
	de := "<NomPessoa>" + name + "</NomPessoa>\n" + sp(10) + "<TpVincBDV>1</TpVincBDV>"

	return declared{ID: "cotitular-codigo-2", De: de, Para: strings.Replace(de, "<TpVincBDV>1", "<TpVincBDV>2", 1), N: 1}
}

// endsWithLineBreak: the negative of the catalog ends with a line break that the
// negative of br-ccs does not have.
func endsWithLineBreak() declared {
	return declared{ID: "quebra-de-linha-final-da-negativa", De: "</DOC>", Para: "</DOC>\n", N: 1}
}

func bdvOrder(doc string, order ...int) declared {
	tag := map[string]string{"ccs0002": "Grupo_CCS0002_BDV", "accs005": "Grupo_CCS0005_BDV"}[doc]

	return declared{ID: "ordem-das-contas-e-partes", Tag: tag, Order: order}
}

func partOrder(doc string, order ...int) declared {
	tag := map[string]string{"ccs0002": "Grupo_CCS0002_Vincd", "accs005": "Grupo_CCS0005_Vincd", "ccs0004": "Grupo_CCS0004_Pessoa"}[doc]

	return declared{ID: map[string]string{"ccs0002": "ordem-das-contas-e-partes", "accs005": "ordem-das-contas-e-partes", "ccs0004": "ordem-das-partes"}[doc], Tag: tag, Order: order}
}

func declare(scs []scenario) []scenario {
	set := func(name, doc string, d ...declared) {
		for i := range scs {
			if scs[i].name != name {
				continue
			}

			if scs[i].declared == nil {
				scs[i].declared = map[string][]declared{}
			}

			scs[i].declared[doc] = d

			return
		}

		panic("no scenario " + name)
	}

	for _, doc := range []string{"ccs0002", "accs005"} {
		set("a-pessoa-resposta-normal", doc, coHolderListed(doc, "123456", "Maria Silva", "2020-01-02", docJoao))
		set("b-pessoa-varias-contas-e-partes", doc,
			coHolderListed(doc, "123456", "Maria Silva", "2020-01-02", docJoao), coHolderConsulted(doc, "313131"))
		set("f-pessoa-liminar-de-vinculado", doc, coHolderListed(doc, "123456", "Maria Silva", "2020-01-02", docJoao))
		set("n-pessoa-partes-dentro-e-fora-do-periodo", doc, coHolderListed(doc, "123456", "Maria Silva", "2020-01-02", docJoao))
		set("o-pessoa-consultada-parte-dentro-e-fora-do-periodo", doc, coHolderConsulted(doc, "222222"))
		set("q-pessoa-instante-entre-meia-noite-e-3h-utc", doc, coHolderListed(doc, "123456", "Maria Silva", "2026-03-02", docJoao))
	}

	set("v-pessoa-partes-fora-de-ordem", "ccs0002", coHolderLinked("ccs0002", docJoao))
	set("v-pessoa-partes-fora-de-ordem", "accs005", coHolderLinked("accs005", docJoao))
	set("w-conta-partes-fora-de-ordem", "ccs0004", partOrder("ccs0004", 0, 2, 1), coHolderOfAccount("Joao Souza"))
	set("c-pessoa-negativa", "ccs0002", endsWithLineBreak())
	set("e-pessoa-liminar-sem-conta", "ccs0002", endsWithLineBreak())
	set("c-pessoa-negativa", "accs005", declared{ID: "negativa-sem-relacionamento", Side: "antigo", Message: "no relationship in the requested period"})
	set("e-pessoa-liminar-sem-conta", "accs005", declared{ID: "negativa-sob-liminar", Side: "antigo", Message: "no relationship instruments for this request"})

	for _, name := range []string{"g-conta-ativa", "i-conta-encerrada", "k-conta-com-um-vinculado-sob-liminar", "p-conta-partes-dentro-e-fora-do-periodo", "r-conta-instante-entre-meia-noite-e-3h-utc",
		"aw-conta-agencia-gravada-sem-zeros", "ax-conta-agencia-consultada-sem-zeros", "ay-conta-gravada-com-hifen-fora-do-digito"} {
		set(name, "ccs0004", coHolderOfAccount("Joao Souza"))
	}

	set("az-conta-sem-abertura-criada-depois-da-referencia-titular-sob-liminar", "ccs0004", endsWithLineBreak())
	set("ba-conta-sem-abertura-criada-depois-da-referencia-sem-pessoa", "ccs0004",
		declared{Side: "ambos", Message: "by-account response would list no person", MessageNovo: "by-account response would list no person"})
	set("ce-arquivo-abertura-com-hora-que-nao-existe", "accs001", declared{Side: "ambos", Message: "not a date", MessageNovo: refusedByTheOpeningPattern})
	set("bc-conta-abertura-instante-sem-fuso", "ccs0004", declared{Side: "ambos", Message: "alias without id", MessageNovo: refusedByTheOpeningPattern})
	set("be-conta-datas-em-instante-fora-da-meia-noite-utc", "ccs0004", coHolderOfAccount("Joao Souza"))
	set("h-conta-inexistente", "ccs0004", endsWithLineBreak())
	set("j-conta-sob-liminar", "ccs0004", endsWithLineBreak())
	set("hr-conta-de-outro-participante-do-conglomerado-sem-instrumento", "ccs0004", endsWithLineBreak())

	set("s-arquivo-conta-sem-registro-de-titular", "accs001", declared{ID: "conta-sem-registro-de-titular", N: 1,
		De: "      <QtdOpCCS>0</QtdOpCCS>",
		Para: "      <Repet_ACCS001_Pessoa>\n        <CNPJBasePart>12345678</CNPJBasePart><Grupo_ACCS001_Pessoa>\n          <TpOpCCS>I</TpOpCCS>\n" +
			"          <QualifdrOpCCS>N</QualifdrOpCCS>\n          <TpPessoa>F</TpPessoa>\n          <CNPJ_CPFPessoa>12345678901</CNPJ_CPFPessoa>\n" +
			"          <DtIni>2026-12-08</DtIni>\n        </Grupo_ACCS001_Pessoa>\n      </Repet_ACCS001_Pessoa>\n      <QtdOpCCS>1</QtdOpCCS>"})
	for _, doc := range []string{"ccs0002", "accs005"} {
		for _, name := range []string{"ai-pessoa-mesmo-numero-em-duas-agencias", "ar-pessoa-abertura-vazia", "as-pessoa-abertura-que-nao-e-data-em-conta-de-outro-titular"} {
			set(name, doc, coHolderListed(doc, "123456", "Maria Silva", "2020-01-02", docJoao))
		}

		set("aj-pessoa-conta-sem-agencia-e-mesmo-numero-em-outra-agencia", doc, coHolderListed(doc, "123456", "Maria Silva", "2021-03-04", docJoao))
		set("ak-pessoa-parte-em-duas-contas-de-mesmo-numero", doc, coHolderConsulted(doc, "123456"))
		set("bd-pessoa-datas-em-instante-fora-da-meia-noite-utc", doc, coHolderListedUntil(doc, "123456", "Maria Silva", "2026-01-10", "2026-03-05", docJoao))
		set("ga-pessoa-duas-contas-com-a-mesma-agencia-e-o-mesmo-numero", doc, coHolderListed(doc, "123456", "Maria Silva", "2020-01-02", docJoao))
		set("gb-pessoa-duas-contas-sem-agencia-com-o-mesmo-numero", doc, coHolderLinked(doc, docJoao))
		set("gc-pessoa-conta-apagada-e-cadastrada-de-novo-com-o-mesmo-numero", doc, coHolderListed(doc, "123456", "Maria Silva", "2026-12-08", docJoao))
		set("gf-pessoa-contas-lidas-fora-da-ordem-dos-ids", doc, bdvOrder(doc, 1, 0), coHolderListed(doc, "200022", "Maria Silva", "2020-01-02", docJoao))
		set("gg-pessoa-parte-de-um-instrumento-e-titular-de-outro", doc, coHolderConsulted(doc, "100011"))
		set("gh-pessoa-partes-com-ids-fora-da-ordem-da-lista", doc, partOrder(doc, 1, 0))
		set("ge-pessoa-consultada-parte-repetida-na-conta", doc,
			declared{Side: "ambos", Message: "consulted person listed more than once in a relationship instrument", MessageNovo: "consulted person listed more than once in a relationship instrument"})

		for _, name := range []string{"ap-pessoa-abertura-que-nao-e-data", "at-pessoa-parte-em-conta-de-abertura-que-nao-e-data"} {
			set(name, doc, declared{Side: "ambos", Message: "alias without id", MessageNovo: "not a date"})
		}

		set("aq-pessoa-abertura-com-texto-qualquer", doc, declared{Side: "ambos", Message: "alias without id", MessageNovo: refusedByTheOpeningPattern})
		set("bb-pessoa-abertura-instante-sem-fuso", doc, declared{Side: "ambos", Message: "alias without id", MessageNovo: refusedByTheOpeningPattern})

		set("au-pessoa-abertura-que-nao-e-data-so-no-template", doc, declared{Side: "ambos", Message: "not a date", MessageNovo: "not a date"})
		set("av-pessoa-abertura-com-texto-qualquer-so-no-template", doc, declared{Side: "ambos", Message: "not a date", MessageNovo: refusedByTheOpeningPattern})
		set("cd-pessoa-abertura-com-hora-que-nao-existe-so-no-template", doc, declared{Side: "ambos", Message: "not a date", MessageNovo: refusedByTheOpeningPattern})
	}

	// The two periods of one person, each file writing a different one first: today's file writes the later first and the
	// catalog's the earlier first for the instruments of Maria read out of the order of the ids (fe: 12-08, then 12-04 to
	// 12-06) and for the two bonds of Joao to one instrument listed out of the order of their ids (fz: 12-07 to 12-08, then
	// 12-02 to 12-03; with the ids in the order of the list, fj, the two files agree); for Joao, bond of an older instrument
	// and holder of a newer one (fi), today's file writes the older first (12-04 to 12-06, then 12-08) and the catalog's
	// the holder's first.
	period := func(ini, fim string) string {
		if fim == "" {
			return "<DtIni>" + ini + "</DtIni>"
		}

		return "<DtIni>" + ini + "</DtIni>\n" + sp(10) + "<DtFim>" + fim + "</DtFim>"
	}

	set("fe-arquivo-mesmo-numero-com-ids-fora-da-ordem-de-leitura", "accs001",
		twoPeriodsSwapped("ordem-dos-periodos-por-id-do-instrumento", docMaria, period("2026-12-08", ""), period("2026-12-04", "2026-12-06")))
	set("fi-arquivo-pessoa-titular-de-um-instrumento-e-parte-de-outro", "accs001",
		twoPeriodsSwapped("contas-antes-das-partes-na-ordem-da-pessoa", docJoao, period("2026-12-04", "2026-12-06"), period("2026-12-08", "")))
	set("fz-arquivo-partes-com-ids-fora-da-ordem-da-lista", "accs001",
		twoPeriodsSwapped("ordem-das-partes-no-instrumento", docJoao, period("2026-12-07", "2026-12-08"), period("2026-12-02", "2026-12-03")))

	// The person linked to an account without a document, without the start of the bond, and the holder without a
	// name. The catalog refuses what would reach the file with a clear message, and refuses a party with no start
	// whatever its period; the CRM client of the br-ccs of today refuses before the template, so the whole-flow
	// scenarios have today refuse where the catalog answers (outside the period) or both refuse.
	const (
		noDocument    = "linked person without a document in the requested period"
		noStart       = "Field 'inicio' of set 'partes'"
		clientRefusal = "alias without id, account, holder or document"
		partyDiffID   = "parte-sem-documento-ou-inicio"
		unnamedHolder = "relationship instrument without the holder's name"
		bothRefuseDoc = "bound person document is neither a CPF nor a CNPJ"
	)

	for _, doc := range []string{"ccs0002", "accs005"} {
		set("bi-pessoa-parte-sem-documento-no-periodo", doc, declared{ID: partyDiffID, Side: "novo", Message: noDocument})
		set("bn-pessoa-duas-partes-sem-documento-uma-no-periodo", doc, declared{ID: partyDiffID, Side: "novo", Message: noDocument})

		set("bo-pessoa-parte-sem-inicio", doc, declared{ID: partyDiffID, Side: "novo", Message: noStart})
		set("bq-pessoa-titular-sem-nome", doc, declared{ID: "titular-sem-nome", Side: "novo", Message: unnamedHolder})
		set("bt-pessoa-parte-sem-documento-fora-do-periodo-no-fluxo-do-br-ccs", doc, declared{ID: partyDiffID, Side: "antigo", Message: clientRefusal})
		set("bv-pessoa-parte-sem-documento-no-periodo-no-fluxo-do-br-ccs", doc, declared{Side: "ambos", Message: clientRefusal, MessageNovo: noDocument})
		set("bw-pessoa-parte-sem-inicio-no-fluxo-do-br-ccs", doc, declared{Side: "ambos", Message: clientRefusal, MessageNovo: noStart})
	}

	set("bj-conta-parte-sem-documento-no-periodo", "ccs0004", declared{Side: "ambos", Message: bothRefuseDoc, MessageNovo: bothRefuseDoc})
	set("bp-conta-parte-sem-inicio", "ccs0004", declared{ID: partyDiffID, Side: "novo", Message: noStart})
	set("bu-conta-parte-sem-documento-fora-do-periodo-no-fluxo-do-br-ccs", "ccs0004", declared{ID: partyDiffID, Side: "antigo", Message: clientRefusal})
	set("bx-conta-parte-sem-inicio-no-fluxo-do-br-ccs", "ccs0004", declared{Side: "ambos", Message: clientRefusal, MessageNovo: noStart})

	// The documents of the people of a relationship reach the template canonical (documentos-normalizados, approved
	// by the product on 2026-12-22): a person under injunction written in another form is found, and the file of
	// today prints her name and document.
	for _, doc := range []string{"ccs0002", "accs005"} {
		set("ck-pessoa-parte-sob-liminar-em-minusculas", doc, protectedLinked(doc, "3", "12abc34501de35", "Empresa Alfa Ltda", "2022-01-01"))
		set("cl-pessoa-parte-sob-liminar-com-tab-e-nbsp", doc, protectedLinked(doc, "3", "\t"+docPedro+nbsp, "Pedro Lima", "2022-01-01"))
		set("cm-pessoa-parte-sob-liminar-com-sublinhado", doc, protectedLinked(doc, "3", "444444_44444", "Pedro Lima", "2022-01-01"))
		set("cn-pessoa-titular-sob-liminar-em-minusculas", doc, protectedLinked(doc, "1", "12abc34501de35", "Empresa Alfa Ltda", "2020-01-02"))
		set("cp-pessoa-parte-igual-ao-titular-em-minusculas", doc, holderListedTwice(doc, "1", "12abc34501de35", "Empresa Alfa Ltda", "2020-01-02"))
	}

	for _, doc := range []string{"ccs0002", "accs005"} {
		set("cx-pessoa-parte-sem-liminar-gravada-com-sublinhado", doc, printedCanonical("CNPJ_CPFPessoaVincd", "444444_44444", docPedro))
	}

	set("cw-pessoa-parte-sem-liminar-gravada-em-minusculas", "ccs0002", printedCanonical("CNPJ_CPFPessoaVincd", "12abc34501de35", "12ABC34501DE35"))
	set("cy-conta-parte-sem-liminar-gravada-em-minusculas", "ccs0004", printedCanonical("CNPJ_CPFPessoa", "12abc34501de35", "12ABC34501DE35"))
	set("cz-conta-parte-sem-liminar-gravada-com-sublinhado", "ccs0004", declared{ID: documentsNormalized, Side: "antigo", Message: bothRefuseDoc})
	set("cq-conta-parte-sob-liminar-em-minusculas", "ccs0004", protectedPerson("J", "12abc34501de35", "Empresa Alfa Ltda", "3", "2022-01-01"))
	set("cr-conta-parte-sob-liminar-com-tab-e-nbsp", "ccs0004", declared{ID: documentsNormalized, Side: "antigo", Message: bothRefuseDoc})
	set("cs-conta-parte-sob-liminar-com-sublinhado", "ccs0004", declared{ID: documentsNormalized, Side: "antigo", Message: bothRefuseDoc})
	set("ct-conta-titular-sob-liminar-em-minusculas", "ccs0004", protectedPerson("J", "12abc34501de35", "Empresa Alfa Ltda", "1", "2020-01-02"))

	return scs
}

// twoPeriodsSwapped is the order of two operations of one person that the two files write the other way round: the
// text from the period that today's file writes first to the one the catalog's file writes first, in both orders. today
// and catalog are the DtIni (and DtFim, when there is one) lines of the period each file writes first.
func twoPeriodsSwapped(id, doc, today, catalog string) declared {
	person := joinLines(10, "<TpOpCCS>I</TpOpCCS>", "<QualifdrOpCCS>N</QualifdrOpCCS>", "<TpPessoa>F</TpPessoa>",
		"<CNPJ_CPFPessoa>"+doc+"</CNPJ_CPFPessoa>")
	between := "\n" + sp(8) + "</Grupo_ACCS001_Pessoa><Grupo_ACCS001_Pessoa>\n" + sp(10) + person + "\n" + sp(10)

	return declared{ID: id, N: 1, De: today + between + catalog, Para: catalog + between + today}
}
