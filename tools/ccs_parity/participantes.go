// Copyright (c) 2026 Lerian Studio Ltd.
// Use of this source code is governed by the Elastic License 2.0
// that can be found in the LICENSE file.

package main

// emptyParticipants are the ACCS001 scenarios of an instrument whose participant document is written empty. The Midaz
// accepts the participant document as an empty string and stores it (the field has no validator, and a patch that
// clears it writes ""), so the CRM hands such an instrument to the read like any other. The file of today strips
// the dots, slashes, hyphens and spaces of the participant and keeps its first eight characters, so the empty text
// is a key that never matches the mirror nor the conglomerate: the instrument, and the related parties it carries,
// stay out of the file, and the instrument beside it comes out as it would alone. The catalog has to do the same,
// and not refuse the whole day because one instrument has no participant.
func emptyParticipants() []scenario {
	sys := map[string]string{"batchId": batch}
	hs := table{holder(hMaria, docMaria, "Maria Silva"), holder(hJoao, docJoao, "Joao Souza"), holder(hAna, docAna, "Ana Costa"), holder(hOutra, docOutra, "Outra Pessoa")}

	// Maria opened a normal instrument, with a co-holder. Joao opened another one, with Pedro as a representative,
	// and its participant document is written as written below: nobody of it is in the file, and Maria's is.
	build := func(written string) stores {
		return fileStores(nil, nil, nil, hs,
			alias("c1", hMaria, docMaria, "0001", "10001-1", "DEPOSIT", "2026-12-08", nil, "2026-12-08T12:00:00Z",
				party(docMaria, "Maria Silva", "PRIMARY_HOLDER", "2026-12-08T00:00:00Z", nil),
				party(docAna, "Ana Costa", "PRIMARY_HOLDER", "2026-12-08T00:00:00Z", nil)),
			with(alias("c2", hJoao, docJoao, "0001", "20002-2", "DEPOSIT", "2026-12-08", nil, "2026-12-08T12:00:00Z",
				party(docJoao, "Joao Souza", "PRIMARY_HOLDER", "2026-12-08T00:00:00Z", nil),
				party(docPedro, "Pedro Lima", "LEGAL_REPRESENTATIVE", "2026-12-08T00:00:00Z", nil)),
				"regulatory_fields.participant_document", written))
	}

	return []scenario{
		{name: "cg-arquivo-instrumento-com-participante-vazio", docs: []string{"accs001"}, system: sys,
			desc: "Sintetico. Maria abriu um instrumento normal, com Ana como cotitular, e Joao abriu outro, com Pedro como procurador, cujo documento do participante esta gravado vazio (o Midaz aceita e grava o texto vazio): o arquivo sai so com o instrumento de Maria, como o de hoje, que nunca casa o participante vazio com o espelho nem com o conglomerado, e a geracao nao recusa o dia por causa dele.",
			st:   build("")},

		{name: "ch-arquivo-instrumento-com-participante-so-com-espacos", docs: []string{"accs001"}, system: sys,
			desc: "Sintetico. O mesmo caso, com o documento do participante gravado so com espacos (o Midaz o grava como veio): o arquivo de hoje tira os espacos e fica com o texto vazio, e o arquivo sai so com o instrumento de Maria.",
			st:   build("   ")},

		{name: "ci-arquivo-instrumento-com-participante-so-com-pontuacao", docs: []string{"accs001"}, system: sys,
			desc: "Sintetico. O mesmo caso, com o documento do participante gravado so com pontuacao (`./-`): o arquivo de hoje tira pontos, barras e hifens e fica com o texto vazio, e o arquivo sai so com o instrumento de Maria.",
			st:   build("./-")},

		{name: "cj-arquivo-participante-vazio-de-pessoa-que-esta-no-espelho", docs: []string{"accs001"}, system: sys,
			desc: "Sintetico. Joao consta no espelho desde 2020-05-01 e so tem um instrumento, com o documento do participante gravado vazio, com Pedro como procurador; Maria tem um instrumento normal: o arquivo de hoje nao le o instrumento de Joao, e o catalogo faz o mesmo, sem recusar o dia.",
			st: fileStores(table{mirrored(docJoao, "F", "2020-05-01", nil)}, nil, nil, hs,
				alias("c1", hMaria, docMaria, "0001", "10001-1", "DEPOSIT", "2026-12-08", nil, "2026-12-08T12:00:00Z",
					party(docMaria, "Maria Silva", "PRIMARY_HOLDER", "2026-12-08T00:00:00Z", nil)),
				with(alias("c2", hJoao, docJoao, "0001", "20002-2", "DEPOSIT", "2020-05-01", nil, "2020-05-01T12:00:00Z",
					party(docJoao, "Joao Souza", "PRIMARY_HOLDER", "2020-05-01T00:00:00Z", nil),
					party(docPedro, "Pedro Lima", "LEGAL_REPRESENTATIVE", "2020-05-01T00:00:00Z", nil)),
					"regulatory_fields.participant_document", ""))},
	}
}
