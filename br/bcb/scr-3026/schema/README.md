# SCR Documento 3026: fontes oficiais fixadas

Arquivos do Banco Central do Brasil, gravados sem alteração e com o nome oficial.
Página de origem: https://www.bcb.gov.br/estabilidadefinanceira/scrdoc3040 (seção "Documento 3026"; a página
`scrdoc3026` não existe). Baixados em 2026-12-08. Prefixo das URLs:
`https://www.bcb.gov.br/content/estabilidadefinanceira/Leiaute_de_documentos/scrdoc3040/`

| Arquivo | Última modificação no servidor | SHA-256 |
|---|---|---|
| `SCR3026_Leiaute.xls` | 2026-10-18 | `8339cb9eee4d3660e21f72626dbfab57e706aa62707f65f5a3fc7a7824d92221` |
| `SCR3026_InstrucoesDePreenchimento.pdf` (3 páginas; revisão de 2016-09-13) | 2020-04-22 | `7c441f19290267a192bc4da61b719c225dfbdf34006601f2245fb62e178ec881` |
| `scr3026.201112.xml` (o XSD, com a extensão `.xml` que o BACEN lhe dá; 3296 bytes) | 2020-04-22 | `688ff241d36a1ba2fbfbdd9d4d61e4105032768d522ce40bca1278dde20f5413` |

Conferir: `sha256sum SCR3026_Leiaute.xls SCR3026_InstrucoesDePreenchimento.pdf scr3026.201112.xml`.

## XSD

A página publica o XSD ("Esta validação não é obrigatória, apenas serve como referência para o envio"). Ele decide:
o aninhamento `Doc3026 > CongEcon > Part`, `DtBase` só em dezembro (padrão `2[0-1][0-9][0-9]-(12)`, de 2011-12 a 2149-12),
`CNPJ` com 8 algarismos, `CongEcon/@Cd` de 1 a 40 posições sem quebra de linha nem `|`, `Part/@Cd` de 1 a 14 letras e
algarismos e `Part/@Tp` de 1 a 6. Conferir um arquivo: `xmllint --noout --schema scr3026.201112.xml arquivo.xml`.

O `SCR3026_Exemplo.xml` da mesma página (não copiado aqui) usa `DtBase="2012-06"` e por isso não passa neste XSD: com
`2012-12` passa. O XSD e o leiaute (que diz "AAAA-MM") concordam com a regra anual de dezembro; o exemplo é que está velho.

## Onde cada coisa está

Citar como `arquivo, página` (PDF) ou `arquivo, planilha, linha` (XLS; linha 1-indexada).

Instruções de preenchimento (`SCR3026_InstrucoesDePreenchimento.pdf`, página 2, item A):

| Assunto | Item |
|---|---|
| Prazo: anual, até 30 de junho do ano seguinte à data-base (Circular 3.567 art. 2º; Carta-Circular 3.540 art. 2º II a) | A, texto de abertura |
| O que informar: código do grupo, participantes, tipo de participante | A.1 |
| Quem entra: clientes com **pelo menos uma operação acima de R$ 5.000.000,00** e que pertençam a conglomerado, e **todos os demais** clientes participantes dele | A.2 |
| Histórico: 2012-06-04 publicação; 2016-09-13 inclui as instruções sobre quais clientes informar | página 3 |

Leiaute (`SCR3026_Leiaute.xls`, planilha `Doc 3026`):

| Assunto | Linha |
|---|---|
| Observação: conglomerado de todo cliente com operação de crédito **igual ou maior** a R$ 5 milhões | 3 |
| Cabeçalho (`Doc3026`: `DtBase`, `CNPJ` de 8 dígitos) | 9-10 |
| `CongEcon` e `Cd` (A40, "Não devem ser informados caracteres de acentuação") | 14-15 |
| `Part`, `Cd` (A14: CPF, CNPJ de 8 dígitos ou outro código) e `Tp` (A1, Anexo 11 do 3040) | 19-21 |
| Nota 1: o limite de crédito (modalidade 19, na origem 1901) está fora do cálculo | 24 |

As Instruções dizem "acima de" R$ 5.000.000,00 e o leiaute diz "igual ou maior": os dois arquivos oficiais divergem
só no valor exato de R$ 5.000.000,00 (ver `valor-exato-do-piso` em `contract.yaml`).
