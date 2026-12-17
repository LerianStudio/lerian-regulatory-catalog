# SCR Documento 3042: fontes oficiais fixadas

Arquivos do Banco Central do Brasil, gravados sem alteração e com o nome oficial.
O 3042 é a substituição parcial do Documento 3040: corrige operações já informadas sem reenviar o 3040 inteiro.
Página de origem: https://www.bcb.gov.br/estabilidadefinanceira/scrdoc3040
Baixados em 2026-12-07. Prefixo das URLs:
`https://www.bcb.gov.br/content/estabilidadefinanceira/Leiaute_de_documentos/scrdoc3040/`

| Arquivo | Bytes | Última modificação no servidor | SHA-256 |
|---|---|---|---|
| `SCR3042_Leiaute.xls` | 49664 | 2026-10-18 | `b128d9537a7d5c76ba9237a14a067627979768cdc972a0b58906c85a60f261f4` |
| `Manual_SubstituicaoParcial_3042.pdf` (8 páginas, criado em 2024-04-16) | 242841 | 2024-04-17 | `a5c0a17d01602359d5e2f9d421c6b678df4ae918acdf7d9ca50e73ab15a87b71` |
| `scr3042.202607.xsd` (extraído de `SCR3040_Validador.zip`, `classes/br/gov/bcb/scr2/parsing/util/`; 11605657 bytes, SHA-256 do zip `e3f487af45ffa279684a2a8d77a09241c51767f61a45467414051666f077b04f`, modificado em 2026-11-10) | 34478 | 2026-11-03 (data no zip) | `b0df035e873b71bf3e91955a8c43328f2471f94275b3a2286779e5ddc6b20796` |

Conferir: `sha256sum SCR3042_Leiaute.xls Manual_SubstituicaoParcial_3042.pdf scr3042.202607.xsd`.

O zip do validador é o mesmo arquivo de nome que o README do 3040 cita, mas o servidor o trocou depois
do download do 3040 (lá: `262d4d15…`, 11679931 bytes). O `scr3040.202607.xsd` dentro dele não mudou
(`bbaf26f0…`, o SHA-256 fixado em `../../scr-3040/schema/README.md`).

## XSD

A página não publica XSD, mas o validador oficial (`SCR3040_Validador.zip`, Java) traz os esquemas e o
mais recente, `scr3042.202607.xsd` ("Laiaute para data-base: Maio/2026", versão 1.0, atualizado em
15/07/2025), está fixado aqui. O zip não foi copiado. O XSD decide quando o manual diverge.
Três divergências do manual, todas de rótulo:

- o título do item 2 e o rótulo do item 4 dizem "Documento 3040": o documento é o 3042;
- o exemplo do item 7 escreve `<Doc3040 DtBase=`: o elemento é `Doc3042`.

A planilha repete o erro (planilha `Doc3042`, linhas 7 e 8: "documento 3040", `<Doc3040 DtBase=`).

## Onde cada coisa está

Citar como `arquivo, página` (PDF; numeração do PDF) ou `arquivo, planilha, linha` (XLS; linha 1-indexada).

Manual (`Manual_SubstituicaoParcial_3042.pdf`):

| Assunto | Página |
|---|---|
| Item 1, item 2 (título diz "Documento 3040") e item 4 (`ASCR342`, rótulo "Documento 3040", perfil `SSCR300`) | 2 |
| Itens 5 e 6 a-i | 3 |
| Itens 6 j-l e "Importante!" | 4 |
| Item 7 (exemplo com `<Doc3040`, o elemento é `Doc3042`) | 5 |
| Item 8 (exclusão: `<Cli TipoAcao="E" …/>` e `<Op TipoAcao="E" IPOC="…"/>` dentro de `<Cli TipoAcao="A" …>`, em imagem) | 6-7 |
| Histórico | 8 |

XSD (`scr3042.202607.xsd`):

| Tipo | Linha |
|---|---|
| `tipo3042` (`Doc3042`) | 30 |
| `tipoCli` | 52 |
| `tipoOperacao` | 84 |
| `tipoOperacaoExcluir` | 134 |
| `tipoAcao` (`I`, `A`, `E`) | 763 |

Leiaute (`SCR3042_Leiaute.xls`): planilha `Doc3042` (36 linhas); `Doc3042` na linha 7, atributos do
documento na 8, `TipoAcao` do `Cli` na 13 e `TipoAcao` da `Op` na 20. A planilha `HistoricoAtualizacoes`
traz o histórico.
