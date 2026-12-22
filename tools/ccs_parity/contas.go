// Copyright (c) 2026 Lerian Studio Ltd.
// Use of this source code is governed by the Elastic License 2.0
// that can be found in the LICENSE file.

package main

// accountKeys are the by-person scenarios whose accounts share a number, lack a branch or a number, or carry
// an opening that is not a date. The file of today prints one BDV per instrument and reads each instrument on
// its own, so none of these accounts needs a key; the catalog keys `contas` by branch and number, and writes
// the opening with the same `|date` filter.
func accountKeys() []scenario {
	both := []string{"ccs0002", "accs005"}

	// Maria holds the same number in two branches. The first account has a co-holder (Joao), the second a
	// representative (Pedro): the parties of one account must not appear in the other.
	twoBranches := func() []row {
		return []row{
			alias("b1", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", "2020-01-02", nil, "2020-01-02T12:00:00Z",
				titularP(), cotitular()),
			alias("b2", hMaria, docMaria, "0002", "12345-6", "DEPOSIT", "2021-03-04", nil, "2021-03-04T12:00:00Z",
				titularP(), procurad()),
		}
	}

	numberless := func(id string, branch any, opening string) row {
		return alias(id, hMaria, docMaria, branch, "", "OTHER_FINANCIAL_INVESTMENTS", opening, nil, opening+"T12:00:00Z",
			titularP())
	}

	opened := func(name, desc, opening string) scenario {
		return person(name, desc, both, crm(personPlugin(docMaria, noBlock), baseHolders,
			alias("c1", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", opening, nil, "2020-01-02T12:00:00Z", titularP(), cotitular())))
	}

	// The same openings, with the file of today run without the decision of the br-ccs that precedes it: the
	// template meets the instrument itself, and its `|date` is what refuses.
	onlyTemplate := func(name, desc, opening string) scenario {
		s := opened(name, desc, opening)
		s.templateOnly = true

		return s
	}

	return []scenario{
		person("ai-pessoa-mesmo-numero-em-duas-agencias",
			"Sintetico. A pessoa consultada (Maria) e titular do mesmo numero de conta (12345-6) em duas agencias, 0001 e 0002, a primeira com um cotitular (Joao) e a segunda com um procurador (Pedro): saem dois BDVs, cada um com as pessoas da sua conta.",
			both, crm(personPlugin(docMaria, noBlock), baseHolders, twoBranches()...)),

		person("aj-pessoa-conta-sem-agencia-e-mesmo-numero-em-outra-agencia",
			"Sintetico. A pessoa consultada (Maria) e titular de uma conta de pagamento sem agencia (12345-6, com o procurador Pedro) e de um deposito a vista com o mesmo numero na agencia 0001 (com o cotitular Joao): saem dois BDVs, o primeiro sem AgIF e sem as pessoas do segundo.",
			both, crm(personPlugin(docMaria, noBlock), baseHolders,
				alias("b1", hMaria, docMaria, nil, "12345-6", "PAYMENT", "2020-01-02", nil, "2020-01-02T12:00:00Z", titularP(), procurad()),
				alias("b2", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", "2021-03-04", nil, "2021-03-04T12:00:00Z", titularP(), cotitular()))),

		person("ak-pessoa-parte-em-duas-contas-de-mesmo-numero",
			"Sintetico. A pessoa consultada (Pedro) e procurador da conta 12345-6 da agencia 0001 (titular Maria) e cotitular da conta 12345-6 da agencia 0002 (titular Ana): saem dois BDVs, e cada um liga a pessoa a sua conta e traz so o titular dela.",
			both, crm(personPlugin(docPedro, noBlock), baseHolders,
				alias("b1", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", "2020-01-02", nil, "2020-01-02T12:00:00Z",
					titularP(), party(docPedro, "Pedro Lima", "LEGAL_REPRESENTATIVE", "2022-01-01T00:00:00Z", nil)),
				alias("b2", hAna, docAna, "0002", "12345-6", "DEPOSIT", "2021-03-04", nil, "2021-03-04T12:00:00Z",
					party(docAna, "Ana Costa", "PRIMARY_HOLDER", "2021-03-04T00:00:00Z", nil),
					party(docPedro, "Pedro Lima", "PRIMARY_HOLDER", "2023-05-06T00:00:00Z", nil)))),

		person("al-pessoa-uma-conta-sem-numero",
			"Sintetico. A pessoa consultada (Maria) e titular de uma conta de outros investimentos sem numero, a unica dela, na agencia 0001: o BDV sai sem CtCli.",
			both, crm(personPlugin(docMaria, noBlock), baseHolders, numberless("b1", "0001", "2020-01-02"))),

		person("am-pessoa-duas-contas-sem-numero-na-mesma-agencia",
			"Sintetico. A pessoa consultada (Maria) e titular de duas contas de outros investimentos sem numero na mesma agencia 0001: saem dois BDVs sem CtCli.",
			both, crm(personPlugin(docMaria, noBlock), baseHolders, numberless("b1", "0001", "2020-01-02"), numberless("b2", "0001", "2021-03-04"))),

		person("an-pessoa-duas-contas-sem-numero-em-agencias-diferentes",
			"Sintetico. A pessoa consultada (Maria) e titular de duas contas de outros investimentos sem numero, uma na agencia 0001 e outra na 0002: saem dois BDVs sem CtCli.",
			both, crm(personPlugin(docMaria, noBlock), baseHolders, numberless("b1", "0001", "2020-01-02"), numberless("b2", "0002", "2021-03-04"))),

		person("ao-pessoa-conta-sem-numero-e-sem-agencia",
			"Sintetico. A pessoa consultada (Maria) e titular de uma conta de outros investimentos sem agencia e sem numero: o BDV sai sem AgIF e sem CtCli.",
			both, crm(personPlugin(docMaria, noBlock), baseHolders, numberless("b1", nil, "2020-01-02"))),

		person("ga-pessoa-duas-contas-com-a-mesma-agencia-e-o-mesmo-numero",
			"Sintetico. A pessoa consultada (Maria) e titular de duas contas vivas com a mesma agencia (0001) e o mesmo numero (12345-6), a primeira com um cotitular (Joao) e a segunda com um procurador (Pedro): saem dois BDVs, cada um com as pessoas da sua conta.",
			both, crm(personPlugin(docMaria, noBlock), baseHolders,
				alias("b1", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", "2020-01-02", nil, "2020-01-02T12:00:00Z", titularP(), cotitular()),
				alias("b2", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", "2021-03-04", nil, "2021-03-04T12:00:00Z", titularP(), procurad()))),

		person("gb-pessoa-duas-contas-sem-agencia-com-o-mesmo-numero",
			"Sintetico. A pessoa consultada (Maria) e titular de duas contas de pagamento sem agencia com o mesmo numero (12345-6), a primeira com um procurador (Pedro) e a segunda com um cotitular (Joao): saem dois BDVs sem AgIF, cada um com as pessoas da sua conta.",
			both, crm(personPlugin(docMaria, noBlock), baseHolders,
				alias("b1", hMaria, docMaria, nil, "12345-6", "PAYMENT", "2020-01-02", nil, "2020-01-02T12:00:00Z", titularP(), procurad()),
				alias("b2", hMaria, docMaria, nil, "12345-6", "PAYMENT", "2021-03-04", nil, "2021-03-04T12:00:00Z", titularP(), cotitular()))),

		person("gc-pessoa-conta-apagada-e-cadastrada-de-novo-com-o-mesmo-numero",
			"Sintetico. A conta de Maria (0001, 12345-6, com o procurador Pedro) foi apagada em 2026-12-05 e cadastrada de novo com o mesmo numero em 2026-12-08, agora com o cotitular Joao: so a conta viva sai, e nenhuma pessoa da apagada vai para ela.",
			both, crm(personPlugin(docMaria, noBlock), baseHolders,
				with(alias("b1", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", "2020-01-02", nil, "2020-01-02T12:00:00Z", titularP(), procurad()),
					"deleted_at", "2026-12-05T10:00:00Z"),
				alias("b2", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", "2026-12-08", nil, "2026-12-08T12:00:00Z", titularP(), cotitular()))),

		person("gd-pessoa-parte-vinculada-repetida-na-conta",
			"Sintetico. A conta de Maria (consultada) lista Joao duas vezes como responsavel, com o mesmo papel e o mesmo inicio: o arquivo de hoje o escreve duas vezes no grupo vinculado.",
			both, crm(personPlugin(docMaria, noBlock), baseHolders,
				alias("b1", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", "2020-01-02", nil, "2020-01-02T12:00:00Z", titularP(),
					party(docJoao, "Joao Souza", "RESPONSIBLE_PARTY", "2022-01-01T00:00:00Z", nil),
					party(docJoao, "Joao Souza", "RESPONSIBLE_PARTY", "2022-01-01T00:00:00Z", nil)))),

		person("ge-pessoa-consultada-parte-repetida-na-conta",
			"Sintetico. A pessoa consultada (Pedro) consta duas vezes como procurador da conta de Maria, com o mesmo papel e o mesmo inicio: a geracao recusa, nos dois lados, porque a pessoa consultada aparece mais de uma vez no instrumento.",
			both, crm(personPlugin(docPedro, noBlock), baseHolders,
				alias("b1", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", "2020-01-02", nil, "2020-01-02T12:00:00Z", titularP(),
					party(docPedro, "Pedro Lima", "LEGAL_REPRESENTATIVE", "2022-01-01T00:00:00Z", nil),
					party(docPedro, "Pedro Lima", "LEGAL_REPRESENTATIVE", "2022-01-01T00:00:00Z", nil)))),

		person("gf-pessoa-contas-lidas-fora-da-ordem-dos-ids",
			"Sintetico. A pessoa consultada (Maria) e titular de dois depositos, b1 (20002-2, aberto em 2020-01-02) e b2 (10001-1, aberto em 2021-03-04), e o CRM os entrega na ordem contraria a dos ids (b2 e depois b1): o arquivo de hoje escreve os BDVs na ordem em que o br-ccs entrega os instrumentos, e o catalogo, na ordem dos ids.",
			both, crm(personPlugin(docMaria, noBlock), baseHolders,
				alias("b2", hMaria, docMaria, "0001", "10001-1", "DEPOSIT", "2021-03-04", nil, "2021-03-04T12:00:00Z", titularP(), procurad()),
				alias("b1", hMaria, docMaria, "0001", "20002-2", "DEPOSIT", "2020-01-02", nil, "2020-01-02T12:00:00Z", titularP(), cotitular()))),

		person("gg-pessoa-parte-de-um-instrumento-e-titular-de-outro",
			"Sintetico. A pessoa consultada (Joao) e cotitular do instrumento b1 de Maria, o mais antigo, e titular do b2, mais novo: os dois lados escrevem os dois BDVs na mesma ordem (b1 e depois b2) e a unica diferenca e o codigo do cotitular (TpVincBDV 2 no b1). A prova mede que a conta de que ela e parte e a de que e titular saem cada uma com o seu vinculo, e nao mede diferenca de ordem.",
			both, crm(personPlugin(docJoao, noBlock), baseHolders,
				alias("b1", hMaria, docMaria, "0001", "10001-1", "DEPOSIT", "2020-01-02", nil, "2020-01-02T12:00:00Z", titularP(), cotitular()),
				alias("b2", hJoao, docJoao, "0001", "20002-2", "DEPOSIT", "2021-03-04", nil, "2021-03-04T12:00:00Z",
					party(docJoao, "Joao Souza", "PRIMARY_HOLDER", "2021-03-04T00:00:00Z", nil), procurad()))),

		person("gh-pessoa-partes-com-ids-fora-da-ordem-da-lista",
			"Sintetico. A conta de Maria lista o procurador Pedro antes do responsavel Joao, mas o id da parte de Joao e menor que o de Pedro (as partes foram acrescentadas por replicas com relogios diferentes): o arquivo de hoje escreve os vinculados na ordem da lista, e o catalogo, na ordem dos ids das partes.",
			both, withPartyIds(crm(personPlugin(docMaria, noBlock), baseHolders,
				alias("b1", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", "2020-01-02", nil, "2020-01-02T12:00:00Z", titularP(), procurad(),
					party(docJoao, "Joao Souza", "RESPONSIBLE_PARTY", "2021-03-01T00:00:00Z", nil))), "b1", 0, 2, 1)),

		opened("ap-pessoa-abertura-que-nao-e-data",
			"Sintetico. A abertura da conta de Maria esta escrita como 2026-02-30, que nao e uma data: os dois lados recusam a geracao.", "2026-02-30"),

		opened("aq-pessoa-abertura-com-texto-qualquer",
			"Sintetico. A abertura da conta de Maria esta escrita como um texto que nao e data (hoje): os dois lados recusam a geracao.", "hoje"),

		opened("bb-pessoa-abertura-instante-sem-fuso",
			"Sintetico. A abertura da conta de Maria esta escrita como instante sem fuso (2026-12-08T10:00:00): o `|date` do Reporter le o instante, mas o cliente do CRM do br-ccs so aceita um dia ou um instante com fuso (RFC 3339), e recusa o cadastro. Os dois lados recusam a geracao.", "2026-12-08T10:00:00"),

		onlyTemplate("au-pessoa-abertura-que-nao-e-data-so-no-template",
			"Sintetico. A abertura da conta de Maria esta escrita como 2026-02-30, e o arquivo de hoje roda sem a decisao do br-ccs que vem antes dele: o `|date` do template e que recusa, e o catalogo recusa do mesmo jeito.", "2026-02-30"),

		onlyTemplate("av-pessoa-abertura-com-texto-qualquer-so-no-template",
			"Sintetico. A abertura da conta de Maria esta escrita como um texto que nao e data (hoje), e o arquivo de hoje roda sem a decisao do br-ccs: o `|date` do template e que recusa, e o catalogo recusa do mesmo jeito.", "hoje"),

		onlyTemplate("cd-pessoa-abertura-com-hora-que-nao-existe-so-no-template",
			"Sintetico. A abertura da conta de Maria esta escrita com uma hora que nao existe (2026-12-08T25:00:00Z), e o arquivo de hoje roda sem a decisao do br-ccs: o `|date` recusa o texto, e o catalogo o recusa pelo padrao da abertura, porque o `|date` do catalogo le so o dia cortado.", "2026-12-08T25:00:00Z"),

		person("ar-pessoa-abertura-vazia",
			"Sintetico. A conta de Maria tem a abertura vazia e foi criada em 2020-01-02: vale a criacao, como antes, e o arquivo sai igual.",
			both, crm(personPlugin(docMaria, noBlock), baseHolders,
				alias("c1", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", "", nil, "2020-01-02T12:00:00Z", titularP(), cotitular()))),

		person("as-pessoa-abertura-que-nao-e-data-em-conta-de-outro-titular",
			"Sintetico. A pessoa consultada (Maria) tem um deposito a vista normal, e uma conta de Ana, de que ela nao faz parte, tem a abertura escrita como 2026-02-30: a conta de Ana nao entra na resposta e nenhum lado a le.",
			both, crm(personPlugin(docMaria, noBlock), baseHolders, a1(),
				alias("c9", hAna, docAna, "0001", "77777-7", "DEPOSIT", "2026-02-30", nil, "2018-01-01T12:00:00Z",
					party(docAna, "Ana Costa", "PRIMARY_HOLDER", "2018-01-01T00:00:00Z", nil)))),

		person("at-pessoa-parte-em-conta-de-abertura-que-nao-e-data",
			"Sintetico. A pessoa consultada (Pedro) e procurador de uma conta de Maria cuja abertura esta escrita como 2026-02-30: o BDV dele leva o titular, que precisa da data de inicio da conta, e os dois lados recusam a geracao.",
			both, crm(personPlugin(docPedro, noBlock), baseHolders,
				alias("c1", hMaria, docMaria, "0001", "12345-6", "DEPOSIT", "2026-02-30", nil, "2020-01-02T12:00:00Z",
					titularP(), party(docPedro, "Pedro Lima", "LEGAL_REPRESENTATIVE", "2022-01-01T00:00:00Z", nil)))),
	}
}
