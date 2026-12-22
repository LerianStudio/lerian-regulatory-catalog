// Copyright (c) 2026 Lerian Studio Ltd.
// Use of this source code is governed by the Elastic License 2.0
// that can be found in the LICENSE file.

package main

// instruments are the ACCS001 scenarios about the identity of an instrument and the order of the operations of a person.
// The file of today reads one instrument at a time, so an instrument deleted and registered again under the same
// participant, branch, number and holder is two instruments, and so are two live ones with the same number: the catalog
// keys `contas` and `vinculos` by the id of the instrument, which is the first part of the key, so the instruments of a
// person come out in the order of the ids whatever their number, and the file must come out the same. The scenarios of
// the order read the instruments in the order of the ids (the order they were created in) unless they say otherwise.
func instruments() []scenario {
	sys := map[string]string{"batchId": batch}
	hs := table{holder(hMaria, docMaria, "Maria Silva"), holder(hJoao, docJoao, "Joao Souza"), holder(hAna, docAna, "Ana Costa"), holder(hOutra, docOutra, "Outra Pessoa")}

	// The relationship the BCB accepted from 2020-05-01 on, of Maria and of Joao, who is a co-holder.
	accepted := func() table {
		return table{mirrored(docMaria, "F", "2020-05-01", nil), mirrored(docJoao, "F", "2020-05-01", nil)}
	}

	bonds := func(opening string) []row {
		return []row{
			party(docMaria, "Maria Silva", "PRIMARY_HOLDER", opening+"T00:00:00Z", nil),
			party(docJoao, "Joao Souza", "PRIMARY_HOLDER", opening+"T00:00:00Z", nil),
		}
	}

	// Two instruments of Maria with the same branch and number, in the same phase of the file: c1, opened on 2026-12-04
	// and closed on 2026-12-06 with the co-holder Joao, and c9, opened on 2026-12-08 with the representative Pedro.
	aliasC1 := func() row {
		return alias("c1", hMaria, docMaria, "0001", "10001-1", "DEPOSIT", "2026-12-04", "2026-12-06T00:00:00Z", "2026-12-04T12:00:00Z",
			party(docMaria, "Maria Silva", "PRIMARY_HOLDER", "2026-12-04T00:00:00Z", nil),
			party(docJoao, "Joao Souza", "PRIMARY_HOLDER", "2026-12-04T00:00:00Z", nil))
	}
	aliasC9 := func() row {
		return alias("c9", hMaria, docMaria, "0001", "10001-1", "DEPOSIT", "2026-12-08", nil, "2026-12-08T12:00:00Z",
			party(docMaria, "Maria Silva", "PRIMARY_HOLDER", "2026-12-08T00:00:00Z", nil),
			party(docPedro, "Pedro Lima", "LEGAL_REPRESENTATIVE", "2026-12-08T00:00:00Z", nil))
	}

	// Two instruments of Maria with different numbers whose text order is the reverse of the order they were created in
	// (the order of the ids, and the order the CRM keeps them in): c1, number 20002-2, opened on 2026-12-04 and closed on
	// 2026-12-06, and c9, number 10001-1, opened on 2026-12-08.
	numbered := func(first, second string, parties1, parties2 []row) (row, row) {
		return alias("c1", hMaria, docMaria, "0001", first, "DEPOSIT", "2026-12-04", "2026-12-06T00:00:00Z", "2026-12-04T12:00:00Z", parties1...),
			alias("c9", hMaria, docMaria, "0001", second, "DEPOSIT", "2026-12-08", nil, "2026-12-08T12:00:00Z", parties2...)
	}

	return []scenario{
		{name: "fa-arquivo-numero-apagado-e-recriado-com-dias-de-intervalo", docs: []string{"accs001"}, system: sys,
			desc: "Sintetico. Maria tem no espelho o relacionamento aceito desde 2020-05-01 de um instrumento da agencia 0001 e numero 10001-1, apagado em 2026-12-05, e em 2026-12-08 cadastrou outro instrumento com a mesma agencia e o mesmo numero: o arquivo traz o fim do antigo e o inicio do novo, como o arquivo de hoje, que le um instrumento por vez.",
			st: fileStores(
				table{mirrored(docMaria, "F", "2020-05-01", nil)}, nil, nil, hs,
				with(alias("c1", hMaria, docMaria, "0001", "10001-1", "DEPOSIT", "2020-05-01", nil, "2020-05-01T12:00:00Z"), "deleted_at", "2026-12-05T10:00:00Z"),
				alias("c2", hMaria, docMaria, "0001", "10001-1", "DEPOSIT", "2026-12-08", nil, "2026-12-08T12:00:00Z",
					party(docMaria, "Maria Silva", "PRIMARY_HOLDER", "2026-12-08T00:00:00Z", nil)))},

		{name: "fb-arquivo-numero-apagado-e-recriado-no-mesmo-dia", docs: []string{"accs001"}, system: sys,
			desc: "Sintetico. Maria tem no espelho o relacionamento aceito desde 2020-05-01 de um instrumento da agencia 0001 e numero 10001-1, apagado em 2026-12-08 e cadastrado de novo no mesmo dia, com a mesma agencia e o mesmo numero: o periodo segue continuo, como no arquivo de hoje.",
			st: fileStores(
				table{mirrored(docMaria, "F", "2020-05-01", nil)}, nil, nil, hs,
				with(alias("c1", hMaria, docMaria, "0001", "10001-1", "DEPOSIT", "2020-05-01", nil, "2020-05-01T12:00:00Z"), "deleted_at", "2026-12-08T09:00:00Z"),
				alias("c2", hMaria, docMaria, "0001", "10001-1", "DEPOSIT", "2026-12-08", nil, "2026-12-08T12:00:00Z",
					party(docMaria, "Maria Silva", "PRIMARY_HOLDER", "2026-12-08T00:00:00Z", nil)))},

		{name: "fc-arquivo-vinculo-de-conta-recriada", docs: []string{"accs001"}, system: sys,
			desc: "Sintetico. Maria e o cotitular Joao constam no espelho desde 2020-05-01 de um instrumento da agencia 0001 e numero 10001-1, apagado em 2026-12-05 e cadastrado de novo em 2026-12-08 com a mesma agencia, o mesmo numero e os mesmos dois vinculos: o arquivo traz o fim e o inicio de cada um dos dois, como o arquivo de hoje.",
			st: fileStores(accepted(), nil, nil, hs,
				with(alias("c1", hMaria, docMaria, "0001", "10001-1", "DEPOSIT", "2020-05-01", nil, "2020-05-01T12:00:00Z", bonds("2020-05-01")...), "deleted_at", "2026-12-05T10:00:00Z"),
				alias("c2", hMaria, docMaria, "0001", "10001-1", "DEPOSIT", "2026-12-08", nil, "2026-12-08T12:00:00Z", bonds("2026-12-08")...))},

		{name: "fd-arquivo-mesmo-numero-com-ids-na-ordem-de-leitura", docs: []string{"accs001"}, system: sys,
			desc: "Sintetico. Maria tem dois instrumentos com a mesma agencia e o mesmo numero, lidos na ordem dos ids (c1 e depois c9): o c1 foi aberto em 2026-12-04 e encerrado em 2026-12-06, com o cotitular Joao, e o c9 foi aberto em 2026-12-08, com o procurador Pedro. Os dois periodos de Maria e os vinculos entram na mesma fase do arquivo, na ordem de leitura, que e a dos ids.",
			st:   fileStores(nil, nil, nil, hs, aliasC1(), aliasC9())},

		{name: "fe-arquivo-mesmo-numero-com-ids-fora-da-ordem-de-leitura", docs: []string{"accs001"}, system: sys,
			desc: "Sintetico. Os mesmos dois instrumentos de Maria, lidos na ordem contraria a dos ids (c9 e depois c1): o arquivo de hoje escreve os periodos na ordem em que le os instrumentos, e o catalogo escreve na ordem dos ids, porque o motor ordena as linhas pela chave como texto.",
			st:   fileStores(nil, nil, nil, hs, aliasC9(), aliasC1())},
		{name: "ff-arquivo-numeros-diferentes-com-ids-na-ordem-de-leitura", docs: []string{"accs001"}, system: sys,
			desc: "Sintetico. Maria tem dois instrumentos de numeros diferentes, lidos na ordem dos ids (c1 e depois c9), e a ordem de texto dos numeros e a inversa da dos ids: o c1, numero 20002-2, foi aberto em 2026-12-04 e encerrado em 2026-12-06, e o c9, numero 10001-1, foi aberto em 2026-12-08. Os dois periodos de Maria saem na ordem de leitura, que e a dos ids, como no arquivo de hoje.",
			st: func() stores {
				c1, c9 := numbered("20002-2", "10001-1", nil, nil)
				return fileStores(nil, nil, nil, hs, c1, c9)
			}()},

		{name: "fg-arquivo-parte-em-dois-instrumentos-de-numeros-diferentes", docs: []string{"accs001"}, system: sys,
			desc: "Sintetico. O cotitular Joao esta nos dois instrumentos de Maria, de numeros diferentes e em ordem de texto inversa a dos ids (c1, numero 20002-2, de 2026-12-04 a 2026-12-06, e c9, numero 10001-1, desde 2026-12-08), lidos na ordem dos ids: os dois periodos de Joao saem na ordem de leitura, como no arquivo de hoje.",
			st: func() stores {
				c1, c9 := numbered("20002-2", "10001-1",
					[]row{party(docMaria, "Maria Silva", "PRIMARY_HOLDER", "2026-12-04T00:00:00Z", nil), party(docJoao, "Joao Souza", "PRIMARY_HOLDER", "2026-12-04T00:00:00Z", nil)},
					[]row{party(docMaria, "Maria Silva", "PRIMARY_HOLDER", "2026-12-08T00:00:00Z", nil), party(docJoao, "Joao Souza", "PRIMARY_HOLDER", "2026-12-08T00:00:00Z", nil)})
				return fileStores(nil, nil, nil, hs, c1, c9)
			}()},

		{name: "fh-arquivo-participantes-em-ordem-de-texto-inversa-a-dos-ids", docs: []string{"accs001"}, system: sys,
			desc: "Sintetico. Dois participantes do conglomerado sem espelho, cada um com um instrumento de Maria: o do participante 99999999 foi cadastrado primeiro (c1) e o do 12345678 depois (c9). O arquivo de hoje escreve o grupo de cada participante na ordem em que le o primeiro instrumento dele.",
			st: func() stores {
				st := fileStores(nil, nil, nil, hs,
					with(alias("c1", hMaria, docMaria, "0001", "10001-1", "DEPOSIT", "2026-12-04", nil, "2026-12-04T12:00:00Z"), "regulatory_fields.participant_document", "99.999.999/0001-91"),
					alias("c9", hMaria, docMaria, "0001", "10001-1", "DEPOSIT", "2026-12-08", nil, "2026-12-08T12:00:00Z"))
				st["plugin_ccs.snapshot_conglomerate"] = table{
					{"config_id": config, "movement_date": movimento, "cnpj_base_part": partBase},
					{"config_id": config, "movement_date": movimento, "cnpj_base_part": "99999999"},
				}
				return st
			}()},

		{name: "fi-arquivo-pessoa-titular-de-um-instrumento-e-parte-de-outro", docs: []string{"accs001"}, system: sys,
			desc: "Sintetico. Joao e parte do instrumento c1 de Maria, de 2026-12-04 a 2026-12-06, e titular do instrumento c9, aberto em 2026-12-08, lidos na ordem dos ids (c1 e depois c9): o arquivo de hoje escreve a conta de um instrumento e depois as partes dele, instrumento a instrumento, e o catalogo escreve primeiro as operacoes dos instrumentos de que Joao e titular e depois as dos de que e parte, entao os dois periodos de Joao saem trocados.",
			st: fileStores(nil, nil, nil, hs,
				alias("c1", hMaria, docMaria, "0001", "10001-1", "DEPOSIT", "2026-12-04", "2026-12-06T00:00:00Z", "2026-12-04T12:00:00Z",
					party(docMaria, "Maria Silva", "PRIMARY_HOLDER", "2026-12-04T00:00:00Z", nil),
					party(docJoao, "Joao Souza", "PRIMARY_HOLDER", "2026-12-04T00:00:00Z", nil)),
				alias("c9", hJoao, docJoao, "0001", "20002-2", "DEPOSIT", "2026-12-08", nil, "2026-12-08T12:00:00Z"))},

		{name: "fj-arquivo-pessoa-com-dois-papeis-no-mesmo-instrumento", docs: []string{"accs001"}, system: sys,
			desc: "Sintetico. Joao e parte do mesmo instrumento de Maria duas vezes, em papeis e periodos que nao se tocam, e o cadastro entrega a parte mais tardia antes da mais antiga: o representante de 2026-12-07 a 2026-12-08 e depois o cotitular de 2026-12-02 a 2026-12-03. O arquivo de hoje escreve os periodos na ordem do cadastro, e o catalogo, na ordem do documento, do inicio e do papel.",
			st: fileStores(nil, nil, nil, hs,
				alias("c1", hMaria, docMaria, "0001", "10001-1", "DEPOSIT", "2026-12-01", nil, "2026-12-01T12:00:00Z",
					party(docMaria, "Maria Silva", "PRIMARY_HOLDER", "2026-12-01T00:00:00Z", nil),
					party(docJoao, "Joao Souza", "LEGAL_REPRESENTATIVE", "2026-12-07T00:00:00Z", "2026-12-08T00:00:00Z"),
					party(docJoao, "Joao Souza", "PRIMARY_HOLDER", "2026-12-02T00:00:00Z", "2026-12-03T00:00:00Z")))},

		{name: "fk-arquivo-parte-repetida-no-mesmo-instrumento", docs: []string{"accs001"}, system: sys,
			desc: "Sintetico. O cadastro de um instrumento de Maria traz o cotitular Joao duas vezes, com o mesmo papel e o mesmo inicio: o arquivo de hoje escreve Joao uma vez, e o catalogo recusa a geracao (RPT-0138) porque a combinacao chegou mais de uma vez.",
			st: fileStores(nil, nil, nil, hs,
				alias("c1", hMaria, docMaria, "0001", "10001-1", "DEPOSIT", "2026-12-04", nil, "2026-12-04T12:00:00Z",
					party(docMaria, "Maria Silva", "PRIMARY_HOLDER", "2026-12-04T00:00:00Z", nil),
					party(docJoao, "Joao Souza", "PRIMARY_HOLDER", "2026-12-04T00:00:00Z", nil),
					party(docJoao, "Joao Souza", "PRIMARY_HOLDER", "2026-12-04T00:00:00Z", nil)))},

		{name: "fw-arquivo-parte-repetida-tres-vezes-no-mesmo-instrumento", docs: []string{"accs001"}, system: sys,
			desc: "Sintetico. O cadastro de um instrumento de Maria traz o cotitular Joao tres vezes, com o mesmo papel e o mesmo inicio: o arquivo de hoje escreve Joao uma vez, e o catalogo tambem, porque cada parte tem o seu id.",
			st: fileStores(nil, nil, nil, hs,
				alias("c1", hMaria, docMaria, "0001", "10001-1", "DEPOSIT", "2026-12-04", nil, "2026-12-04T12:00:00Z",
					party(docMaria, "Maria Silva", "PRIMARY_HOLDER", "2026-12-04T00:00:00Z", nil),
					party(docJoao, "Joao Souza", "PRIMARY_HOLDER", "2026-12-04T00:00:00Z", nil),
					party(docJoao, "Joao Souza", "PRIMARY_HOLDER", "2026-12-04T00:00:00Z", nil),
					party(docJoao, "Joao Souza", "PRIMARY_HOLDER", "2026-12-04T00:00:00Z", nil)))},

		{name: "fx-arquivo-parte-repetida-com-papeis-diferentes", docs: []string{"accs001"}, system: sys,
			desc: "Sintetico. O cadastro de um instrumento de Maria traz Joao duas vezes como cotitular e duas como representante, todas com o mesmo inicio: as quatro partes tem ids diferentes, e o arquivo de hoje escreve Joao uma vez, e o catalogo tambem.",
			st: fileStores(nil, nil, nil, hs,
				alias("c1", hMaria, docMaria, "0001", "10001-1", "DEPOSIT", "2026-12-04", nil, "2026-12-04T12:00:00Z",
					party(docMaria, "Maria Silva", "PRIMARY_HOLDER", "2026-12-04T00:00:00Z", nil),
					party(docJoao, "Joao Souza", "PRIMARY_HOLDER", "2026-12-04T00:00:00Z", nil),
					party(docJoao, "Joao Souza", "LEGAL_REPRESENTATIVE", "2026-12-04T00:00:00Z", nil),
					party(docJoao, "Joao Souza", "PRIMARY_HOLDER", "2026-12-04T00:00:00Z", nil),
					party(docJoao, "Joao Souza", "LEGAL_REPRESENTATIVE", "2026-12-04T00:00:00Z", nil)))},

		{name: "fy-arquivo-parte-repetida-com-inicios-diferentes", docs: []string{"accs001"}, system: sys,
			desc: "Sintetico. O cadastro de um instrumento de Maria traz o cotitular Joao tres vezes, com o mesmo papel: duas com o inicio de 2026-12-04 e uma com o de 2026-12-06, entre elas. O arquivo de hoje escreve Joao uma vez a partir de 2026-12-04, e o catalogo tambem.",
			st: fileStores(nil, nil, nil, hs,
				alias("c1", hMaria, docMaria, "0001", "10001-1", "DEPOSIT", "2026-12-04", nil, "2026-12-04T12:00:00Z",
					party(docMaria, "Maria Silva", "PRIMARY_HOLDER", "2026-12-04T00:00:00Z", nil),
					party(docJoao, "Joao Souza", "PRIMARY_HOLDER", "2026-12-04T00:00:00Z", nil),
					party(docJoao, "Joao Souza", "PRIMARY_HOLDER", "2026-12-06T00:00:00Z", nil),
					party(docJoao, "Joao Souza", "PRIMARY_HOLDER", "2026-12-04T00:00:00Z", nil)))},

		{name: "fz-arquivo-partes-com-ids-fora-da-ordem-da-lista", docs: []string{"accs001"}, system: sys,
			desc: "Sintetico. Os mesmos dois papeis de Joao do instrumento de Maria do cenario anterior, mas o cadastro lista o representante de 2026-12-07 a 2026-12-08 antes do cotitular de 2026-12-02 a 2026-12-03 com os ids na ordem contraria a da lista (o do cotitular e menor que o do representante): o arquivo de hoje escreve os periodos na ordem da lista, e o catalogo, na ordem dos ids das partes.",
			st: withPartyIds(fileStores(nil, nil, nil, hs,
				alias("c1", hMaria, docMaria, "0001", "10001-1", "DEPOSIT", "2026-12-01", nil, "2026-12-01T12:00:00Z",
					party(docMaria, "Maria Silva", "PRIMARY_HOLDER", "2026-12-01T00:00:00Z", nil),
					party(docJoao, "Joao Souza", "LEGAL_REPRESENTATIVE", "2026-12-07T00:00:00Z", "2026-12-08T00:00:00Z"),
					party(docJoao, "Joao Souza", "PRIMARY_HOLDER", "2026-12-02T00:00:00Z", "2026-12-03T00:00:00Z"))),
				"c1", 0, 2, 1)},
	}
}
