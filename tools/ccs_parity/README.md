# Prova byte a byte da família CCS

Prova que o arquivo que o template do catálogo renderiza para o CCS0002, o CCS0004, o ACCS005 e o ACCS001 é o
arquivo que o br-ccs entrega hoje, com os mesmos dados, **byte a byte** (UTF-16BE com BOM), e que só diferem nas
diferenças que o manual de cada documento declara na seção "Diferenças para o `<doc>.tpl` do br-ccs de hoje".

Ferramenta opcional, fora do CI: precisa de Go e de dois checkouts. Sem eles o teste `tools/test_ccs_parity.py` é
pulado.

## Como rodar

    REPORTER_CHECKOUT=~/reporter BRCCS_CHECKOUT=~/br-ccs tools/ccs_parity/run.sh          # a prova
    REPORTER_CHECKOUT=~/reporter tools/ccs_parity/run.sh test                             # go vet e testes da ferramenta
    REPORTER_CHECKOUT=~/reporter BRCCS_CHECKOUT=~/br-ccs python3 tools/test_ccs_parity.py # os dois, pelo unittest

- `REPORTER_CHECKOUT` é o checkout do Reporter cujo motor renderiza o catálogo. `BRCCS_CHECKOUT` é o do br-ccs
  (`origin/develop`); ele é **só lido** (a ponte com o código interno do br-ccs entra por `go build -overlay`).
- `CCS_PARITY_WORK` (padrão `~/.cache/ccs-parity`) guarda o `go.work` que une o módulo aos checkouts (o `go.mod` não
  tem `replace`), a ponte compilada e a saída. A saída fica **fora do repositório**: `evidence/tabela.md` (cenário ×
  documento × estado × ids), `evidence/controles.md` e, por cenário, o arquivo de cada lado decodificado, o diff e o
  diff do controle de fuso.
- O módulo só compila pelo `run.sh` (que monta o `go.work`): o `go.mod` não tem `require` nem `replace`, e um
  `go mod tidy` nele o quebraria.
- `-only <cenário>` roda um cenário. A ferramenta sai com 0 só quando todo cenário é igual ou só tem diferença
  aprovada, o lado do catálogo reproduz o `expected` de cada cenário que o repositório entrega, e todo controle falha
  como deve; com diferença não aprovada sai com 1, porque a prova ainda não fechou.

## O que cada lado é

Uma só fixture de tabelas de origem por cenário (`fixture.go`, `scenarios.go`, `extras.go`): as visões `plugin_ccs`
do br-ccs e as coleções `plugin_crm` do CRM, com colunas pontuadas. Os cenários de `tools/homologation/ccs/` estão
aqui com os mesmos dados, e a ferramenta confere que o lado do catálogo reproduz o `expected` do repositório: um
cenário × documento cujo `expected` o lado do catálogo não reproduz conta como falha da execução, e a mensagem diz
qual é. A ferramenta liga os dois pelo nome do cenário, e `tools/test_ccs_parity.py` reprova quando um cenário de
`tools/homologation/ccs/` com `expected` não tem cenário de mesmo nome aqui, conferido (`sim`). A fixture responde os operadores de filtro `eq`, `in`, `nin`, `isNull` e `notNull`; uma consulta que use
outro (`gt`, `gte`, `lt`, `lte`, `between`, `startsWith`, `notStartsWith`) é recusada, em vez de deixar toda linha
passar.

- **Hoje.** O br-ccs não renderiza: envia ao Reporter o template `reporter-templates/<doc>.tpl`, que o caminho
  genérico renderiza (`RenderFromBytes`, depois `EncodeOutput`). A ferramenta faz o mesmo, com os dados em memória no
  formato das fontes: o CRM como documentos aninhados, com as datas de instante como `time.Time` no fuso do
  processo (`bson.DateTime.Time()`), a abertura da conta como texto, e as visões do br-ccs com o dia como
  `AAAA-MM-DD`. A decisão do que o br-ccs responde (template ou resposta negativa) e as respostas negativas e
  `SitCt` 2 e 4 vêm do próprio código do br-ccs: a ponte (`bridge/bridge.go.tmpl`) roda `crmscope.Resolver` e
  `negative.EmitByPerson` e `EmitByAccount` sobre um CRM em memória. O ACCS005 não tem emissor de negativa: o
  template é rodado sobre as contas da pessoa e recusa.
- **Catálogo.** O mesmo caminho do teste de homologação do Reporter: contrato, binding, leituras derivadas, estágio
  de consulta, materialização, renderização e `EncodeOutput`, lendo da fixture.
- **`detail_scope_lookup`.** O CCS0004 do catálogo lê uma visão que o br-ccs de hoje ainda não tem. A linha é
  **derivada** das visões de hoje: agência e conta (nas duas grafias) da visão da parte consultada, o tipo e o
  período do cabeçalho, a data de movimento da tentativa, e a base do participante do instrumento que a agência e a
  conta consultadas nomeiam (a do emissor quando nenhum nomeia).

## Diferenças declaradas

Cada cenário declara as diferenças em `declarations.go`, cada uma com o id que ela tem no manual do documento. Três
formas: uma substituição (`De` no arquivo de hoje vira `Para`, `N` vezes), uma reordenação de blocos (`Tag`,
`Order`) e uma recusa (`Side`: o lado que recusa a geração, `Message`: o que ele diz). A ferramenta lê do manual se
o id está entre as aprovadas (ou de mecânica) ou na subseção "Diferenças ainda não aprovadas", aplica as
declarações ao arquivo de hoje e exige igualdade exata. Estados por cenário e documento:

| Estado | Quando |
|---|---|
| `IGUAL` | nada declarado e os bytes são os mesmos |
| `IGUAL SÓ COM DIFERENÇAS APROVADAS` | igual depois das declarações, e todas aprovadas |
| `DEPENDE DE DIFERENÇA NÃO APROVADA` | igual depois das declarações, e alguma ainda não aprovada (os ids vão na tabela) |
| `FALHA` | diferença não declarada, declarada que não ocorre como declarada, ou id que o manual não lista |

Diferença medida que nenhum manual lista **não** se esconde no template nem se declara aprovada: entra na subseção
das não aprovadas do manual do documento (com id, Hoje × Neste documento e `arquivo:linha`), e o teste dos ids em
`tools/test_validate.py` passa a conhecê-la.

## Controles

A ferramenta prova que sabe falhar (`controles.md`):

- **fuso**: o lado de hoje roda sob `TZ=UTC` (tem de casar) e, de novo, num processo com `TZ=America/Sao_Paulo`; os
  cenários com instante entre 00:00 e 03:00 UTC têm de diferir. O fuso do processo corta o dia de um instante do
  CRM; o contrato do catálogo declara UTC por exceção de paridade.
- **mutante**: um literal trocado numa cópia do template do catálogo, e noutra do template de hoje, faz um cenário
  `IGUAL` falhar.
- **id inexistente** e **diferença que não ocorre**: cada uma falha, pelo motivo certo (cada controle negativo exige a
  razão da falha, e um controle cuja renderização falha não passa por falta de resultado).
- **`expected` que o catálogo não reproduz**: com um byte trocado na cópia do `expected`, o mesmo veredito que falha a
  execução aponta o cenário × documento.
- **a ponte é o br-ccs**: com os dados dos goldens do próprio br-ccs, a ponte emite os bytes cujo sha256 o golden fixa.

## As datas do ACCS001 escritas de várias formas

A abertura da conta é texto livre no Midaz (`AAAA-MM-DD` ou RFC 3339, com ou sem deslocamento); o encerramento e as
datas das partes são instantes. O arquivo de hoje escreve a abertura com `|date`, que lê o texto no deslocamento que ele
traz e escreve o dia escrito, e escreve o dia do fuso do processo (UTC) dos instantes. O catálogo lê a abertura como
texto, escreve-a com o mesmo `|date`, e lê os instantes sem `civilDate` (o fuso do contrato é UTC): nenhum formato recusa o
dia, e o arquivo sai igual nos cenários abaixo (`datas.go`).

| Cenário | Dado | Estado |
|---|---|---|
| `ab-arquivo-abertura-escrita-como-dia` | `2026-12-08` | `IGUAL` |
| `ac-arquivo-abertura-escrita-como-instante-utc` | `2026-12-08T00:00:00Z` | `IGUAL` |
| `ad-arquivo-abertura-escrita-como-meia-noite-com-fuso` | `2026-12-08T00:00:00-03:00` | `IGUAL` (antes: recusa) |
| `ae-arquivo-abertura-escrita-como-22h-com-fuso` | `2026-12-08T22:00:00-03:00`, o dia escrito é 12-08 e o dia UTC é 12-09 | `IGUAL` (antes: recusa) |
| `af-arquivo-abertura-escrita-com-fuso-a-leste` | `2026-12-08T01:00:00+03:00`, o dia escrito é 12-08 e o dia UTC é 12-07 | `IGUAL` (antes: recusa) |
| `ag-arquivo-encerramento-em-instante-fora-da-meia-noite-utc` | encerramento `2026-12-05T03:00:00Z` | `IGUAL` (antes: recusa) |
| `ah-arquivo-partes-em-instante-fora-da-meia-noite-utc` | vínculos `2026-12-08T03:00:00Z` e `2026-12-02T03:00:00Z` a `2026-12-09T01:00:00Z` | `IGUAL` (antes: recusa); o controle de fuso difere, como nos outros instantes entre 00:00 e 03:00 UTC |
| `aa-arquivo-datas-escritas-de-varias-formas` | os formatos acima num arquivo só (o do `expected`) | `IGUAL` |

Um texto que não é data (`2026-02-30`, `2026-12-08 10:00:00`) recusa nos dois lados com "the input is not a date": a
ferramenta marca esse caso como falha da execução (os dois lados recusam, não há arquivo a comparar), e não há cenário
dele aqui.

## A agência na chave da conta, a conta sem número e o número repetido

O ACCS001 une as contas pela chave `[participante, agência, conta, titular]`. O binding escreve o marcador fixo `-`
(`whenBlank`) só na agência que a fonte deixa vazia, antes de unir as linhas; a agência não vai ao arquivo, e a prova
mostra o arquivo igual ao de hoje nos dois casos que geram. O número da conta **não** tem marcador: um texto fixo daria
a mesma chave a todo instrumento sem número do mesmo titular, participante e agência, e a união de um apagado com um
vivo deixaria o fim do apagado de fora do arquivo, sem recusar nada.

| Cenário | O que é | Estado |
|---|---|---|
| `n-arquivo-mesmo-numero-em-duas-agencias` | o mesmo número em duas agências do mesmo titular | `IGUAL` (antes: recusa, `repeats a key`) |
| `o-arquivo-conta-de-pagamento-sem-agencia` | uma conta sem agência ao lado do mesmo número em outra agência | `IGUAL` |
| `u-arquivo-numero-repetido` | duas contas vivas com a mesma chave | recusa; `DEPENDE DE DIFERENÇA NÃO APROVADA` |
| `t-arquivo-conta-sem-numero` | uma conta sem número, a única da agência | recusa (`no 'conta'`); `DEPENDE DE DIFERENÇA NÃO APROVADA` |
| `z-arquivo-duas-contas-sem-numero` | duas contas sem número na mesma agência e titular | recusa (`no 'conta'`); `DEPENDE DE DIFERENÇA NÃO APROVADA` |
| `x-arquivo-sem-numero-apagada-e-viva` | dois instrumentos sem número diferentes, do mesmo titular, participante e agência, um apagado e um vivo | recusa (`no 'conta'`); `DEPENDE DE DIFERENÇA NÃO APROVADA` |

Os quatro que recusam (`conta-exigida-e-unica`, ainda não aprovada) o fazem porque o motor não tem "usar outra coluna
quando vazia" nem "combinar com alerta" duas linhas vivas de mesma chave, e o marcador fixo no número esconderia a perda
em vez de recusar. A ferramenta registra o que o lado de hoje imprime nesses casos e que o catálogo recusa; por isso a
execução sai com 1 enquanto eles dependerem da diferença não aprovada.

O `x-` é o caso que decide: com o espelho do BCB trazendo o relacionamento aceito desde 2020-05-01 de um instrumento
sem número apagado em 2026-12-05, e outro instrumento sem número aberto em 2026-12-08 na mesma agência, o arquivo de
hoje traz o fim do apagado (`A` com `DtFim`) e o início do novo (`I`). Num binding com o marcador no número, o catálogo
dobrava os dois instrumentos e gerava o arquivo com `QtdOpCCS` 0, sem recusa e sem o fim do apagado.
