# Normas do documento 6209 (BCB)

Transcrições das normas que regem o documento 6209 (pagamentos de varejo e canais de atendimento)
e o leiaute v2.0.8. São **material de curadoria**, fora do release: `schema/` não entra no pacote
(`tools/release.py`), `catalog.yaml` não aponta para esta pasta e o Reporter não lê nada daqui.
Em caso de divergência, vale o normativo publicado pelo Banco Central.

| Arquivo | Norma | Fonte oficial (acesso em 17/12/2026) | sha256 |
|---|---|---|---|
| `IN-BCB-335-2022.md` | Instrução Normativa BCB nº 335/2022 | https://www.bcb.gov.br/estabilidadefinanceira/exibenormativo?tipo=Instru%C3%A7%C3%A3o%20Normativa%20BCB&numero=335 (texto via `https://www.bcb.gov.br/api/conteudo/app/normativos/exibenormativo`) | `f4c07ace0c677e90651629231b9777f9ed8ef7344fd0cf0d4c9c4d7847d40a88` |
| `IN-BCB-793-2026.md` | Instrução Normativa BCB nº 793/2026 | https://www.bcb.gov.br/estabilidadefinanceira/exibenormativo?tipo=Instru%C3%A7%C3%A3o%20Normativa%20BCB&numero=793 (texto via `https://www.bcb.gov.br/api/conteudo/app/normativos/exibenormativo`) | `b598642b506f7cb6590b5885699398ebbc609a4bb5f21658fd9ee93f785fda2e` |

Vigência:

- IN 335: o art. 1º (`IN-BCB-335-2022.md` linha 23) lista as instituições obrigadas; o parágrafo único do
  art. 2º (linha 27) manda consolidar os dados por trimestre civil e enviá-los até o último dia útil do mês
  seguinte ao fim do trimestre; o art. 3º (linha 29) põe a norma em vigor em 1º/01/2023, com efeitos para os
  dados do 1º trimestre de 2022 em diante.
- IN 793: o art. 1º (`IN-BCB-793-2026.md` linha 23) atualiza o leiaute para a v2.0.8; o art. 3º (linha 27)
  fixa 1º/04/2027 para receber os dados do 1º trimestre de 2027 e 30/07/2027 para a retificação dos
  trimestres anteriores, desde o 1º trimestre de 2023; o art. 4º (linha 29) a põe em vigor em 04/01/2027.
  O anexo (linha 37) muda a tabela "Canal de Acesso" do TRANSOPA: o código 05 muda de nome e de descrição,
  o 08 ganha descrição nova e o 99 (outros) é novo.
- O leiaute v2.0.4 que a IN BCB 622/2025 fixou foi superado pela v2.0.8 (IN 793); a IN 622 não foi revogada e não é transcrita aqui.

Não edite estes arquivos. Se o BCB publicar nova versão, copie de novo a transcrição conferida e
atualize o sha256 acima.
