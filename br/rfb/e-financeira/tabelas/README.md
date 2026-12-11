# Tabelas de códigos da e-Financeira

Cópias, byte a byte, das tabelas que a Receita publica no Portal SPED
(e-Financeira › Downloads › Tabelas de códigos, `http://sped.rfb.gov.br/pasta/show/1932`),
baixadas em 06/11/2026 (as seis do Movimento de Operações Financeiras, em 25/11/2026).
A Receita valida cada evento contra a tabela **vigente na data
de recepção**; não edite estes arquivos — baixe de novo e regere.

| Arquivo | Tabela | Origem |
|---|---|---|
| `municipios.txt` | Municípios (código IBGE de 7 dígitos) | `http://sped.rfb.gov.br/arquivo/download/1934` |
| `paises.txt` | Países (ISO 3166-1 alfa-2) | `http://sped.rfb.gov.br/arquivo/download/1937` |
| `uf.txt` | Unidades da Federação | `http://sped.rfb.gov.br/arquivo/download/1949` |
| `categorias-declarante.txt` | Categorias de Declarante | `http://sped.rfb.gov.br/arquivo/download/2455` |
| `tipos-nome.txt` | Tipos de Nome | `http://sped.rfb.gov.br/arquivo/download/2457` |
| `tipos-endereco.txt` | Tipos de Endereço | `http://sped.rfb.gov.br/arquivo/download/2458` |
| `tipos-ni.txt` | Tipos de NI | `http://sped.rfb.gov.br/arquivo/download/1948` |
| `tipos-relacao-declarado.txt` | Tipos de Relação de Declarado | `http://sped.rfb.gov.br/arquivo/download/1945` |
| `tipos-conta.txt` | Tipos de Conta | `http://sped.rfb.gov.br/arquivo/download/1946` |
| `subtipos-conta.txt` | Subtipos de Conta | `http://sped.rfb.gov.br/arquivo/download/1939` |
| `tipos-numero-conta.txt` | Tipos de Número de Conta | `http://sped.rfb.gov.br/arquivo/download/1940` |
| `tipos-pagamento.txt` | Tipos de Pagamento | `http://sped.rfb.gov.br/arquivo/download/1942` |

O formato é o da Receita: `versão=N COLUNAS` na primeira linha e `código|nome|DT_INI|DT_FIM`
nas seguintes (DT_FIM vazio enquanto vigente). A codificação varia (UTF-8 ou Latin-1) e
a de países traz o arquivo duas vezes, a primeira cópia cortada no meio de uma linha —
`tools/tabelas_receita.py` lê assim mesmo. A de tipos de relação de declarado vem sem a
linha `versão=N`: é a única, e a ferramenta a nomeia (`HEADERLESS`) em vez de aceitar
qualquer arquivo sem cabeçalho.

As seis do Movimento de Operações Financeiras são lidas na mesma data das outras
(`AS_OF`, 06/11/2026): nenhuma linha delas começa ou termina entre 06/11 e 25/11. O que
cada uma dá ao `evtMovOpFin`, e quais códigos do leiaute não têm tabela (forma de
abertura, declaração própria), está em `br/rfb/efinanceira-mov-op-fin/schema/README.md`.

| Arquivo | sha256 |
|---|---|
| `tipos-ni.txt` | `390fcd32953fd5a2a1ec527601b5432f934515f7776279205231e88bad47624b` |
| `tipos-relacao-declarado.txt` | `98092c827dccdf47a22e72240000b4b68c03f855e099a52124fcd6f5bb456ec5` |
| `tipos-conta.txt` | `71cfd1e773afd9df773e0a2b5f6a7b25840d33379ac0d391517257500157081a` |
| `subtipos-conta.txt` | `f161a5d44a4cd8c7b8c5c76980394a802a29c2bb6ef868460a7ab4b90ccf2b2f` |
| `tipos-numero-conta.txt` | `8cee29d1104749a637055242549f7968efa76e2b6fc62247024ccd44f6376929` |
| `tipos-pagamento.txt` | `b1a8b488890e11b4f314f6fa7ed0c57b68cd7ec5cdc737b82d8c430f476d4628` |

O que deriva daqui:

- `municipios.yaml` de cada documento que a declara: `python3 tools/tabelas_receita.py`.
- os domínios que os contratos declaram (países, UF, tipos de nome e de endereço,
  categorias): `tools/test_tabelas_receita.py` confere que cada um é exatamente o conjunto
  vigente da tabela. As listas do Movimento de Operações Financeiras estão conferidas na
  mesma suíte contra os códigos vigentes; o contrato do `evtMovOpFin` declara subconjuntos
  delas (v1: CPF/CNPJ, conta de tipo 1, sem pagamento). Uma tabela nova da Receita que muda um domínio muda o contrato e
  sobe a versão do documento.
