# SCR Documento 3044: fonte oficial fixada

Arquivo do Banco Central do Brasil, gravado sem alteração e com o nome oficial.
O 3044 captura os eventos de crédito (concessão, pagamento, cessão e aquisição) e o saldo devedor de cada operação; não substitui nem complementa o 3040.
Página de origem: https://www.bcb.gov.br/estabilidadefinanceira/scrdoc3040
Baixado em 2026-12-11. URL do arquivo:
`https://www.bcb.gov.br/content/estabilidadefinanceira/Leiaute_de_documentos/scrdoc3040/SCR_InstrucoesDePreenchimento_Doc3044.pdf`

| Arquivo | Bytes | Última modificação no servidor | SHA-256 |
|---|---|---|---|
| `SCR_InstrucoesDePreenchimento_Doc3044.pdf` (72 páginas, revisão de 12/06/2026) | 1104962 | 2026-06-12 | `57d6ad2fa5aeaaa5172def632c1827bd91ac399003521c311b767a0759524d1b` |

Conferir: `sha256sum SCR_InstrucoesDePreenchimento_Doc3044.pdf`.

## Sem XSD

O leiaute é JSON e o BCB não publica esquema: a conferência é o Validador do BCB, opção "3044" (I seção 6), na mesma versão que
confere o 3040. As regras T01 a T19 e as de obrigatoriedade (B01) estão na seção 6 do manual.

## Onde cada coisa está

Citar como `arquivo, página` (numeração impressa no rodapé do PDF).

| Assunto | Página |
|---|---|
| Escopo da informação (seção 3) | 7-9 |
| Periodicidade de envio, 5º dia útil (seção 4) | 10 |
| Leiaute do documento e cabeçalho (seção 5) | 11-12 |
| Regras de validação T01 a T19 e B01 (seção 6) | 12-13 |
| Correção dos dados, ações 1, 2 e 3, janela de 6 meses (seção 8) | 14 |
| Objeto Operacao (B.1) | 15 |
| Objeto Pagamento (B.2) | 16-18 |
| Objeto Concessao (B.3) | 18-19 |
| Objeto Cessao (B.4) | 19 |
| Objeto Aquisicao (B.5) | 20 |
| Campo class3050 (seção C), vedado com envia3050 "N" | 21-29 |
| Exemplos 1 a 42 (seção D) | 29-65 |
| Exemplo de arquivo JSON abrangente (seção E) | 65-69 |
| Histórico de revisões | 70-72 |

Duas divergências do manual:

- a linha B01 da tabela de validação lista `class3050` como obrigatório em toda operação com ação 1, sem a exceção do "N":
  valem a seção C e a regra T07 (`class3050` é vedado com `envia3050` "N");
- os exemplos da seção D escrevem `class3050` em toda operação; os gabaritos deste catálogo os reproduzem sem ele, porque
  `envia3050` sai "N". O exemplo 19 b escreve a data da concessão como 2023-12-12 numa remessa de 2025-12-13.
