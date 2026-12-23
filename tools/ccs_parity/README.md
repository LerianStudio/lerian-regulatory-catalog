# Prova byte a byte da família CCS

Prova que o arquivo que o template do catálogo renderiza para o CCS0002, o CCS0004, o ACCS005 e o ACCS001 é o
arquivo que o br-ccs entrega hoje, com os mesmos dados, **byte a byte** (UTF-16BE com BOM), e que só diferem nas
diferenças que o manual de cada documento declara na seção "Diferenças para o `<doc>.tpl` do br-ccs de hoje".

Ferramenta opcional, fora do CI: precisa de Go e de dois checkouts. Sem eles o teste `tools/test_ccs_parity.py` é
pulado.

## Como rodar

    REPORTER_CHECKOUT=~/reporter BRCCS_CHECKOUT=~/br-ccs tools/ccs_parity/run.sh          # a prova
    REPORTER_CHECKOUT=~/reporter tools/ccs_parity/run.sh test                             # go vet e testes da ferramenta
    REPORTER_CHECKOUT=~/reporter BRCCS_CHECKOUT=~/br-ccs tools/ccs_parity/run.sh test     # o mesmo, com o teste da ponte
    REPORTER_CHECKOUT=~/reporter BRCCS_CHECKOUT=~/br-ccs python3 tools/test_ccs_parity.py # os dois, pelo unittest

- O modo `test` sem `BRCCS_CHECKOUT` exportado **pula** `TestTheBridgeServesOnlyTheInstrumentsOfTheOrganizationInThePath`: ele
  compila a ponte contra o checkout do br-ccs e prova que o CRM que a ponte serve responde pela organização do caminho da
  requisição, e não serve o instrumento de outra organização, mesmo com a agência e a conta pedidas. Sem a variável a
  execução sai verde sem tê-lo rodado.
- `REPORTER_CHECKOUT` é o checkout do Reporter cujo motor renderiza o catálogo. `BRCCS_CHECKOUT` é o do br-ccs
  (`origin/develop`); ele é **só lido** (a ponte com o código interno do br-ccs entra por `go build -overlay`).
- `CCS_PARITY_WORK` (padrão `~/.cache/ccs-parity`) guarda o `go.work` que une o módulo aos checkouts (o `go.mod` não
  tem `replace`), a ponte compilada e a saída. A saída fica **fora do repositório**: `evidence/tabela.md` (cenário ×
  documento × estado × ids), `evidence/controles.md` e, por cenário, o arquivo de cada lado decodificado, o diff e o
  diff do controle de fuso.
- O módulo só compila pelo `run.sh` (que monta o `go.work`): o `go.mod` não tem `require` nem `replace`, e um
  `go mod tidy` nele o quebraria.
- `-only <cenário>` roda um cenário; um nome que não seleciona cenário nenhum é recusado (a ferramenta sai com 2 e lista os cenários), porque uma execução que compara zero pares não provou nada. A ferramenta sai com 0 só quando todo cenário é igual ou só tem diferença
  aprovada, o lado do catálogo reproduz o `expected` de cada cenário que o
  repositório entrega, e todo controle falha como deve; com diferença não aprovada sai com 1, porque a prova ainda não
  fechou.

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
  `negative.EmitByPerson` e `EmitByAccount` sobre um CRM em memória. O CRM que a ponte lê é o próprio cliente
  do CRM do br-ccs, nas quatro buscas (`HoldersByDocument`, `AliasesByHolder`, `AliasesByRelatedPartyDocument` e
  `AliasesByBranchAccount`), apontado para um servidor de teste que responde como o CRM: ver "A busca da conta e a
  agência" abaixo. O ACCS005 não tem emissor de negativa: o template é rodado sobre as contas da
  pessoa e recusa.
- **Catálogo.** O mesmo caminho do teste de homologação do Reporter: contrato, binding, leituras derivadas, estágio
  de consulta, materialização, renderização e `EncodeOutput`, lendo da fixture.
- **`detail_scope_lookup`.** O CCS0004 do catálogo lê uma visão que o br-ccs de hoje ainda não tem. A linha é
  **derivada** das visões de hoje: agência e conta (nas duas grafias) da visão da parte consultada, o tipo e o
  período do cabeçalho, a data de movimento da tentativa, e a base do participante: a que o pedido nomeia (a coluna
  `participant_cnpj_base` da linha do cabeçalho da fixture, que não existe na visão de hoje e vai aos dois lados: ao pedido
  que a ponte resolve e à linha derivada; é o `partOf` do br-ccs) ou, quando o pedido não nomeia nenhuma, a do instrumento
  que a agência e a conta consultadas nomeiam (a do emissor quando nenhum nomeia); o cenário
  `hr-conta-de-outro-participante-do-conglomerado-sem-instrumento` nomeia um participante que não é o emissor, sem
  instrumento, e os dois lados respondem `SitCt` 2 para ele. Cada instrumento da fixture está numa organização do CRM (a do emissor, salvo a
  coluna `_organization` da linha dizer outra) e o pedido lê a do participante que nomeia, a do emissor quando não nomeia nenhum: o servidor de teste da ponte só serve o
  instrumento da organização que o caminho da requisição nomeia (`/v2/organizations/{org}/instruments`), e o lado do catálogo lê os mesmos
  instrumentos. Nenhum cenário da prova nomeia um participante e consulta a agência e a conta de outra organização: o isolamento é coberto só
  pelos testes de unidade (`TestTheCatalogReadsOnlyTheInstrumentsOfTheOrganizationTheRequestReads` e
  `TestTheScopeLookupOfTheCatalogDoesNotTakeTheParticipantFromAnotherOrganizationsInstrument`, no lado do catálogo, e
  `TestTheBridgeServesOnlyTheInstrumentsOfTheOrganizationInThePath`, na ponte; ver "Como rodar"). Um cenário do
  arquivo do dia não tem pedido de detalhe e lê todos. As duas grafias da conta vêm de
  `banking.AccountLookupKeys` e a raiz do CNPJ de `documents.CNPJ.Radical`, ambas do lib-br-validators; um documento
  do participante que não é um CNPJ não tem raiz, e fica a base do emissor.

## Diferenças declaradas

Cada cenário declara as diferenças em `declarations.go`, cada uma com o id que ela tem no manual do documento. Três
formas: uma substituição (`De` no arquivo de hoje vira `Para`, `N` vezes), uma reordenação de blocos (`Tag`,
`Order`) e uma recusa (`Side`: o lado que recusa a geração, `Message`: o que ele diz). A ferramenta lê do manual se
o id está entre as aprovadas (ou de mecânica) ou na subseção
"Diferenças ainda não aprovadas" (que os manuais de hoje não têm: nenhuma diferença da família está sem aprovação), aplica as
declarações ao arquivo de hoje e exige igualdade exata. Estados por cenário e documento:

| Estado | Quando |
|---|---|
| `IGUAL` | nada declarado e os bytes são os mesmos |
| `IGUAL SÓ COM DIFERENÇAS APROVADAS` | igual depois das declarações, e todas aprovadas |
| `DEPENDE DE DIFERENÇA NÃO APROVADA` | igual depois das declarações, e alguma ainda não aprovada (os ids vão na tabela) |
| `IGUAL (OS DOIS RECUSAM)` | os dois lados recusam a geração, cada um com a mensagem que o cenário declara (`Side: "ambos"`, sem id): não há arquivo a comparar nem diferença a listar |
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
- **colunas cifradas do CRM**: o Reporter recusa a leitura do CRM que pede a um campo cifrado o que o texto cifrado não
  responde (`binding.EncryptedFindings`, com a lista `crmfields`): por exemplo, um junte de tabela que traz o `name` do
  titular, porque o campo de uma tabela juntada não é aberto. A fixture lê o que a consulta pede e não recusa, então a
  ferramenta faz a mesma pergunta ao plano de toda consulta `plugin_crm` de todo binding da família (`encrypted.go`),
  e prova que a pergunta sabe falhar: um junte de `holders` que traz o `name` tem de ser recusado. A fixture também
  responde as colunas computadas (`compute`), para que o `titular_id` do junte de consulta exista nas linhas.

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

Um texto que não é data (`2026-02-30`, `2026-12-08 10:00:00`) recusa nos dois lados com "the input is not a date". Os
dois lados recusam, e não há arquivo a comparar: a ferramenta só o aceita quando o cenário declara as duas recusas (ver
"A abertura que não é data" abaixo), e não há cenário disso para o ACCS001.

## A identidade da conta e da parte no ACCS001: o id do instrumento e o id da parte

O ACCS001 une as contas pela chave `[instrumentoId, participante, agência, conta, titular]`, e o `instrumentoId` (o `_id` do
cadastro no CRM, a primeira parte da chave) é o que identifica a conta: cada instrumento é uma linha, como o arquivo de hoje, que lê um instrumento por
vez. O binding escreve o marcador fixo `-` (`whenBlank`) na agência e no número que a fonte deixa vazios, antes de unir as
linhas; nenhum dos dois vai ao arquivo, e o marcador não junta nada, porque o id distingue os instrumentos.

| Cenário | O que é | Estado |
|---|---|---|
| `n-arquivo-mesmo-numero-em-duas-agencias` | o mesmo número em duas agências do mesmo titular | `IGUAL` |
| `o-arquivo-conta-de-pagamento-sem-agencia` | uma conta sem agência ao lado do mesmo número em outra agência | `IGUAL` |
| `t-arquivo-conta-sem-numero` | uma conta sem número, a única da agência | `IGUAL` (antes: recusa, `no 'conta'`) |
| `z-arquivo-duas-contas-sem-numero` | duas contas sem número na mesma agência e titular | `IGUAL` (antes: recusa) |
| `u-arquivo-numero-repetido` | duas contas vivas com a mesma agência, número e titular | `IGUAL` (antes: recusa, `repeats a key`) |
| `x-arquivo-sem-numero-apagada-e-viva` | dois instrumentos sem número diferentes, do mesmo titular, participante e agência, um apagado e um vivo | `IGUAL` (antes: recusa) |
| `fa-arquivo-numero-apagado-e-recriado-com-dias-de-intervalo` | o instrumento apagado em 12-05 e cadastrado de novo em 12-08, com o mesmo número: o fim do antigo e o início do novo | `IGUAL` (antes: o catálogo juntava os dois, `QtdOpCCS` 0) |
| `fb-arquivo-numero-apagado-e-recriado-no-mesmo-dia` | o mesmo, no mesmo dia: o período segue contínuo | `IGUAL` |
| `fc-arquivo-vinculo-de-conta-recriada` | o titular e o cotitular nas duas contas, a apagada e a recriada | `IGUAL` (antes: o catálogo não trazia o fim nem o início) |
| `fd-arquivo-mesmo-numero-com-ids-na-ordem-de-leitura` | dois instrumentos de mesmo número na mesma fase do arquivo, lidos na ordem dos ids | `IGUAL` |
| `fe-arquivo-mesmo-numero-com-ids-fora-da-ordem-de-leitura` | os mesmos, lidos na ordem contrária à dos ids | `IGUAL SÓ COM DIFERENÇAS APROVADAS` (`ordem-dos-periodos-por-id-do-instrumento`) |
| `ff-arquivo-numeros-diferentes-com-ids-na-ordem-de-leitura` | dois instrumentos de Maria de números diferentes, com a ordem de texto dos números inversa à dos ids, lidos na ordem dos ids | `IGUAL` (antes: os dois períodos trocados) |
| `fg-arquivo-parte-em-dois-instrumentos-de-numeros-diferentes` | o cotitular nos dois instrumentos do `ff-` | `IGUAL` (antes: os dois períodos dele trocados) |
| `fh-arquivo-participantes-em-ordem-de-texto-inversa-a-dos-ids` | dois participantes do conglomerado sem espelho, cada um com um instrumento, a ordem de texto inversa à dos ids | `IGUAL` (antes: os dois grupos trocados) |
| `fi-arquivo-pessoa-titular-de-um-instrumento-e-parte-de-outro` | Joao, parte do instrumento mais antigo e titular do mais novo, períodos que não se tocam | `IGUAL SÓ COM DIFERENÇAS APROVADAS` (`contas-antes-das-partes-na-ordem-da-pessoa`) |
| `fj-arquivo-pessoa-com-dois-papeis-no-mesmo-instrumento` | Joao em dois papéis e períodos que não se tocam no mesmo instrumento, o tardio listado antes | `IGUAL` (antes: os dois períodos trocados): o id da parte põe as partes na ordem do cadastro |
| `fk-arquivo-parte-repetida-no-mesmo-instrumento` | a mesma parte, com o mesmo papel e início, duas vezes no mesmo instrumento | `IGUAL` (antes: o catálogo recusava, RPT-0138): a pessoa sai uma vez, como hoje |
| `fw-arquivo-parte-repetida-tres-vezes-no-mesmo-instrumento` | a mesma parte três vezes | `IGUAL` |
| `fx-arquivo-parte-repetida-com-papeis-diferentes` | Joao duas vezes como cotitular e duas como representante, com o mesmo início | `IGUAL` |
| `fy-arquivo-parte-repetida-com-inicios-diferentes` | Joao duas vezes com o início de 12-04 e uma com o de 12-06, entre elas | `IGUAL` |
| `fz-arquivo-partes-com-ids-fora-da-ordem-da-lista` | os dois papéis do `fj-`, com os ids das partes na ordem contrária à da lista do cadastro | `IGUAL SÓ COM DIFERENÇAS APROVADAS` (`ordem-das-partes-no-instrumento`) |

O motor ordena as linhas pela chave, como texto, e o id é a primeira parte dela: os instrumentos saem na ordem dos ids,
qualquer que seja o número da conta, e o arquivo de hoje escreve na ordem em que o Reporter lê o CRM, sem pedir ordem ao
Mongo. Com o CRM entregando os instrumentos na ordem dos ids (o `_id` é um UUID v7, gerado na criação), os bytes são os de
hoje (`fd-`, `ff-`, `fg-`, `fh-`); no `fe-`, lidos fora da ordem dos ids, os dois períodos de Maria trocam de lugar. O `fi-`
mede o que a posição do id do instrumento não alcança: a conta antes das partes na ordem de uma pessoa. Nenhum texto oficial
lido diz a ordem das operações de uma pessoa, e o produto aprovou em 2026-12-22 as três diferenças de ordem (`fe-`, `fi-` e
`fz-`): estão entre as aprovadas do manual, e nenhuma diferença do ACCS001 está entre as ainda não aprovadas.

O `vinculos` do ACCS001 tem o id da parte (`parteId`, o `_id` da parte relacionada) na chave, logo depois do titular: a mesma
pessoa, com o mesmo papel e início, ligada duas vezes ao mesmo instrumento são duas partes com dois ids, e o arquivo sai
com a pessoa uma vez, como o de hoje (`fk-`, `fw-`, `fx-`, `fy-`), sem mudar o template. A fixture dá a cada parte dos
cenários do arquivo diário um id próprio, na ordem da lista (`withListedPartyIds`), como o Midaz (um UUID v7 por parte,
gerado quando ela é acrescentada ao instrumento, no fim da lista): sem isso a mesma pessoa e papel teriam o mesmo id e as
duas linhas colidiriam na própria fixture. Como o id vem antes do documento, do início e do papel, as partes de um
instrumento saem na ordem da lista, e o `fj-` sai `IGUAL`; só o `fz-`, com os ids fora da ordem da lista
(`withPartyIds`), troca os dois períodos.

## A conta pelo id do instrumento e a parte pelo id dela, no CCS0002 e no ACCS005

O CCS0002 e o ACCS005 identificam a conta pelo id do instrumento (chave `[instrumentoId]`, o `_id` do alias no CRM) e a
parte pelo id do instrumento e pelo id dela (chave `[instrumentoId, parteId]`, o `_id` da parte relacionada), e o template liga cada
parte à conta pelo id do instrumento. O número da conta, a agência e o documento da parte não identificam ninguém: duas
contas da mesma agência com o mesmo número, duas sem número e duas partes sem documento são linhas diferentes, como no
arquivo de hoje, que lê um instrumento por vez. O binding escreve o marcador fixo `-` (`whenBlank`) na agência vazia, em
`contas` e em `partes`; o template trata o marcador como vazio (`branch(c)`) e não o imprime. A fixture dá a cada parte
de um pedido **por pessoa** um id próprio, na ordem da lista (`withListedPartyIds`; o pedido por conta, do CCS0004,
mantém os ids que tinha) e o nome do titular vem de `holders`, pelo junte de consulta do binding, que o estágio de consultas faz (a fixture não põe o nome ao lado do instrumento).

| Cenário | O que é | Estado |
|---|---|---|
| `ai-pessoa-mesmo-numero-em-duas-agencias` | o mesmo número em duas agências da mesma pessoa, cada conta com as suas pessoas | `IGUAL SÓ COM DIFERENÇAS APROVADAS` |
| `aj-pessoa-conta-sem-agencia-e-mesmo-numero-em-outra-agencia` | conta de pagamento sem agência ao lado do mesmo número em outra agência | `IGUAL SÓ COM DIFERENÇAS APROVADAS` |
| `ak-pessoa-parte-em-duas-contas-de-mesmo-numero` | a pessoa consultada é parte de duas contas de mesmo número em agências diferentes | `IGUAL SÓ COM DIFERENÇAS APROVADAS` |
| `al-pessoa-uma-conta-sem-numero`, `ao-pessoa-conta-sem-numero-e-sem-agencia` | uma conta sem número (com e sem agência) | `IGUAL` |
| `am-pessoa-duas-contas-sem-numero-na-mesma-agencia`, `an-...` | duas contas sem número, na mesma agência e em agências diferentes | `IGUAL` (o `am` antes: `DEPENDE DE DIFERENÇA NÃO APROVADA`) |
| `ga-pessoa-duas-contas-com-a-mesma-agencia-e-o-mesmo-numero`, `gb-...-sem-agencia-com-o-mesmo-numero` | duas contas com a mesma agência e o mesmo número, e duas sem agência com o mesmo número, cada uma com as suas partes | `IGUAL SÓ COM DIFERENÇAS APROVADAS` (só o código do cotitular) |
| `gc-pessoa-conta-apagada-e-cadastrada-de-novo-com-o-mesmo-numero` | a conta apagada e cadastrada de novo com o mesmo número: só a viva sai, sem as pessoas da apagada | `IGUAL SÓ COM DIFERENÇAS APROVADAS` (só o código do cotitular) |
| `gd-pessoa-parte-vinculada-repetida-na-conta` | a mesma pessoa listada duas vezes no mesmo instrumento: o arquivo a traz duas vezes, como o de hoje | `IGUAL` |
| `ge-pessoa-consultada-parte-repetida-na-conta` | a pessoa consultada listada duas vezes no mesmo instrumento | `IGUAL (OS DOIS RECUSAM)` |
| `gf-pessoa-contas-lidas-fora-da-ordem-dos-ids`, `gh-pessoa-partes-com-ids-fora-da-ordem-da-lista` | o CRM entrega os instrumentos, ou as partes de um instrumento, fora da ordem dos ids | `IGUAL SÓ COM DIFERENÇAS APROVADAS` (`ordem-das-contas-e-partes`) |
| `gg-pessoa-parte-de-um-instrumento-e-titular-de-outro` | a pessoa consultada é parte de um instrumento e titular de outro | `IGUAL SÓ COM DIFERENÇAS APROVADAS` (só o código do cotitular) |

Uma conta ou uma parte de mesmo número ou documento deixou de recusar a geração: as diferenças `conta-repetida-ou-sem-numero`
e `parte-sem-documento-na-chave` deixaram de existir. Só recusa a mesma linha lida duas vezes (o mesmo id) e o que o template
de hoje também recusa (`ge-`). A ordem das contas e das partes segue os ids, que o Midaz gera em ordem de criação (UUID v7): com o
cadastro entregue nessa ordem o arquivo sai na ordem de hoje (`b-` e `v-` perderam a diferença de ordem), e só difere quando
a fonte entrega fora dela (`gf-` e `gh-`): `ordem-das-contas-e-partes`, já aprovada.

A **união entre fontes** (o Midaz e a base externa, `binding.base-externa.example.yaml`) não tem lado de hoje: o br-ccs
de hoje lê só o Midaz. `externa.go` renderiza o lado do catálogo com a base externa ao lado do Midaz, e
`externa_test.go` confere a união pelo id: o mesmo instrumento nas duas fontes (o mesmo id) é uma conta, e o mesmo número
na mesma agência sob dois ids de fontes diferentes são duas contas (`eaa-`); a conta de pagamento sem agência com o mesmo id
nas duas fontes é uma conta e não imprime `AgIF`; a parte da base externa se liga à conta do seu id (`conta_id`) e da sua fonte: o `conta_id` que for o mesmo texto que o `_id` de um alias do Midaz não a liga à conta do Midaz (`fw-`), e com o mesmo id, a mesma agência e o mesmo número nas duas fontes a conta é a mesma nas duas bases, e a geração recusa quando a base externa tem para ela uma parte (`fx-`, `hd-`) ou um vínculo de titular encerrado (`hb-`) que sairia da resposta, em vez de os deixar fora dela em silêncio: a pessoa consultada fora de liminar, a linha no período e a cópia da conta imprimindo a linha. No caso titular (a pessoa consultada é o titular da cópia) a parte de um terceiro sai no Grupo Vinculado quando o BDV da cópia sai no período pedido, e a linha da própria pessoa consultada nunca sai ali: com o BDV da cópia saindo ela é impressa uma vez, como titular (`hu-`), e com o BDV da cópia não saindo (o vínculo de titular da cópia fora do período) nada dela sai da cópia e a linha dela é o que a resposta deixaria de fora, dizendo 02 para quem tem um vínculo no período, então recusa (`hv-`, com o controle `hw-`); no caso vinculado (a pessoa consultada é uma parte da cópia) o Grupo Vinculado leva só o titular, e só a linha da própria pessoa consultada conta, que faria o BDV sair (`hm-`). A linha encerrada antes do período (`hi-`, `hk-`, `ho-`), a pessoa consultada sob liminar (`hj-`), a conta cujo BDV não sai no período (`hl-`), a pessoa consultada sem linha no Midaz, cuja conta a leitura acha só pela base externa (`hn-`), o terceiro que só a base externa tem quando a pessoa consultada é uma parte da cópia do Midaz (`hs-`, com o controle `ht-` de mesma resposta) e a linha de parte do próprio titular consultado quando o BDV da cópia sai (`hu-`: ele é impresso uma vez, como titular, como em `ea-`) não recusam, e a resposta sai como sairia sem a recusa; o vínculo de titular encerrado de uma conta da base externa de outra agência ou de outro número não é da conta do Midaz de mesmo id, e não recusa (`ha-`); com o titular da base externa lido, o mesmo id com agência, número ou titular diferentes é recusado pela consolidação de `contas`, antes do template (`hc-`, `he-` e `hf-`); a conta sem
número, no Midaz ou na base externa, sai sem o número, e a parte sem documento é uma linha, que recusa só quando iria ao
arquivo (`linked person without a document in the requested period`). Uma fonte adicional precisa expor um id estável por conta e
por vínculo (`conta.id` e `vinculo.id`). `CCS_PARITY_CATALOG=<outra cópia do catálogo>` roda o mesmo teste sobre uma cópia,
para ver um mutante reprovar.

## A agência e o número da base externa escritos como a coluna NUMERIC os entrega

A base externa declara a agência e o número da conta como colunas NUMERIC, que chegam como texto sem os zeros à esquerda (`0001`
chega `1`) e, com casas, como `1.00`; o Midaz grava texto livre. A consolidação de `contas` compara dois valores como números
quando os dois se leem como número (`0001` e `1` são a mesma agência), e a recusa da mesma conta nas duas bases (`same_account`
no template do CCS0002 e do ACCS005) decide pelo mesmo critério: o mesmo texto, ou os dois lidos como número e iguais. Um
valor que a limpeza de zeros do motor reescreveria (`1.00`) chega ao template cercado por um marcador, e o template o tira
antes de ler o número (`id-`). Cada cenário abaixo é o de um vizinho (`fx-`, `hb-`, `hm-`, `hv-`, `fw-`) com só a grafia trocada,
e os que recusam são os que, antes da comparação por número, respondiam sem a parte da base externa em silêncio.

| Cenário | Midaz × base externa (agência, número) | Resultado |
|---|---|---|
| `ia-` | `0001`, `123456` × `1`, `123456`; Pedro só na base externa (como `fx-`) | recusa (a mesma conta) |
| `ib-` | `1`, `0123456` × `1`, `123456` | recusa |
| `ic-` | `0001`, `0123456` × `1`, `123456` | recusa |
| `id-` | `0001`, `123456` × `1.00`, `123456.00` (valor cercado pelo motor) | recusa |
| `ie-` | `0001`, `00` × `1`, `0` | recusa |
| `ip-` | `\t0001` (uma tabulação antes, texto livre do Midaz), `123456` × `1`, `123456` | recusa |
| `if-` | o vínculo de titular encerrado de `hb-`, com a agência `1` | recusa |
| `ig-` | a linha da pessoa consultada de `hm-`, com a agência `1` | recusa |
| `ih-` | a linha do titular consultado de `hv-`, com o número `123456` contra `0123456` | recusa |
| `ii-` | outra conta com o id de um alias (como `fw-`): `0001`, `0123456` × `2`, `777777` | não recusa; um BDV, o do Midaz |
| `ij-` | só a agência diferente (`0001` × `2`), o número igual como número | não recusa |
| `ik-` | só o número diferente (`0123456` × `777777`), a agência igual como número | não recusa |
| `il-` | números com hífen diferentes (`12345-6` × `77777-7`), a agência igual como número | não recusa |
| `im-` | agência `0001` × `1.5`, o número igual | não recusa (`1.5` não é `1`) |
| `in-` | conta de pagamento sem agência (`-`), número `0` × agência `0`, número `0` | não recusa (o marcador não é o zero) |
| `io-` | `12345-6` × `123456`, com o titular da base externa lido | a consolidação recusa (RPT-0143, `consolidation.conta`) |

O número escrito com hífen não se lê como número, então `12345-6` e `123456` são valores diferentes: com a linha de `contas`
da base externa lida, quem recusa é a consolidação (`io-`); sem ela, a linha da base externa segue a conta da fonte dela, como
a de outra agência ou de outro número. A comparação do template aproxima a leitura como número com o `|float`: dois números de
mais de 15 algarismos que só diferem depois deles contam como iguais, e a recusa sobra; o zero escrito com expoente e o espaço
em branco que não é o espaço nem a tabulação (a quebra de linha, o espaço sem quebra) em volta do número não são lidos como
a consolidação os lê.

## O vínculo de titular encerrado com a base externa

Com a base externa ao lado do Midaz, o catálogo lê o titular vigente de cada conta, ou o único titular encerrado de uma
conta sem vigente. O titular que saiu e teve sucessor, e a pessoa consultada que só foi titular por um vínculo encerrado,
nunca chegavam a `contas`: o pedido do período em que eles eram titulares saía sem eles (`SitInfDettPessoa` 02, ou
`SitCt` 1 sem o titular da época), e a conta que a pessoa alcança por outro vínculo e que trocou de titular saía sem o
titular da época. Agora o catálogo detecta o caso e recusa a geração, em vez de responder errado
(`titularesEncerrados` no CCS0002 e no ACCS005, `titularesAnteriores` no CCS0004; os dois só detectam e não vão ao
arquivo). A leitura dos vínculos encerrados cobre toda conta que a resposta pode trazer, e o fim do vínculo é o dele ou o
encerramento da conta, o que vier primeiro. Não há lado de hoje (o br-ccs lê só o Midaz), e a prova é o lado do
catálogo (`externa_test.go`):

| Cenário | Documento | Resultado |
|---|---|---|
| `eh-ex-titular-por-vinculo-encerrado-no-periodo` | ccs0002, accs005 | recusa: o vínculo de titular da pessoa consultada terminou dentro do período (antes: `SitInfDettPessoa` 02) |
| `ei-ex-titular-por-vinculo-encerrado-antes-do-periodo` | ccs0002, accs005 | o vínculo terminou antes do período: resposta como antes, só com o depósito do Midaz |
| `ej-titular-vigente-na-base-externa` | ccs0002, accs005 | titular vigente: resposta como antes |
| `ek-ex-titular-sob-liminar-por-vinculo-encerrado-no-periodo` | ccs0002, accs005 | a pessoa sob liminar tem a resposta 01 e nenhuma informação dela sai, com ou sem a conta do vínculo encerrado: não recusa (o arquivo tem um grupo 01 por BDV do período, então sem a conta há um grupo a menos; aqui a pessoa não tem outro BDV e o ramo sem BDV imprime um só) |
| `ep-ex-titular-que-a-conta-responde-por-outro-vinculo` | ccs0002, accs005 | a conta chega a `contas` por outro vínculo da pessoa e traz o titular encerrado: respondida, não recusa |
| `eu-parte-em-conta-que-trocou-de-titular-no-periodo`, `ev-parte-em-conta-cujo-titular-anterior-estava-no-periodo-e-o-vigente-nao` | ccs0002, accs005 | recusa: a pessoa é parte de uma conta que trocou de titular, e o titular da época terminou no período (antes: o BDV saía sem ele) |
| `fo-titular-vigente-em-conta-que-trocou-de-titular-no-periodo` | ccs0002, accs005 | recusa: o titular vigente tem a conta com um titular anterior no período (antes: o BDV saía sem ele) |
| `ew-parte-em-conta-que-trocou-de-titular-antes-do-periodo` | ccs0002, accs005 | a troca foi antes do período: o titular vinculado é o vigente, como antes |
| `fp-parte-com-vinculo-fora-do-periodo-em-conta-que-trocou-de-titular` | ccs0002, accs005 | o vínculo da pessoa está fora do período e a conta não sai: `SitInfDettPessoa` 02, sem recusa |
| `ex-ex-titular-hoje-representante-so-o-vinculo-novo-no-periodo` | ccs0002, accs005 | o ex-titular sem sucessor que é hoje representante: o BDV do vínculo de parte (antes: `SitInfDettPessoa` 02) |
| `ey-titular-sem-data-de-inicio-e-sem-abertura`, `ez-parte-em-conta-de-titular-sem-data-de-inicio` | ccs0002, accs005 | recusa: vínculo do titular sem data de início (antes: `SitInfDettPessoa` 02, ou o BDV sem o titular vinculado) |
| `fq-conta-titular-sem-data-de-inicio-e-sem-abertura` | ccs0004 | recusa: vínculo do titular sem data de início (como antes) |
| `fi-vinculo-encerrado-depois-do-encerramento-da-conta`, `fj-conta-encerrada-vinculo-anterior-termina-depois-do-encerramento` | ccs0002, accs005; ccs0004 | o vínculo gravado como terminado depois do encerramento da conta termina no encerramento: sem recusa para um período depois dele (antes: recusa) |
| `fk-representante-com-vinculo-antigo-e-vigente` | ccs0002, accs005 | a pessoa com um vínculo antigo e um vigente na conta, num pedido que só cobre o vigente: o BDV do vigente (antes: recusa, `listed more than once`) |
| `fl-representante-com-dois-vinculos-no-periodo` | ccs0002, accs005 | recusa: dois vínculos da pessoa no período |
| `fm-conta-sem-titular-vigente-ex-titular-hoje-representante`, `fn-...-com-os-dois-vinculos-no-periodo` | ccs0004 | o ex-titular sem sucessor que é hoje representante: listado pelo vínculo de parte do período (antes: recusa, `would list no person`); com os dois vínculos no período, uma vez, como titular |
| `fs-ex-titular-hoje-representante-com-inicio-do-titular-vazio`, `ft-representante-com-vinculo-antigo-e-vigente-titular-com-inicio-vazio` | ccs0002, accs005 | os casos `ex` e `fk` com o início do vínculo de titular vazio na base externa (a abertura da conta vale por ele): a mesma resposta do início preenchido, porque quem decide como o titular é julgado é a fonte da conta, e não haver data no vínculo (antes: `SitInfDettPessoa` 02 e recusa `listed more than once`) |
| `fu-conta-sem-titular-vigente-ex-titular-hoje-representante-com-inicio-do-titular-vazio`, `fv-...-e-outro-representante-com-inicio-do-titular-vazio` | ccs0004 | o caso `fm` com o início do vínculo de titular vazio, sem e com outro representante: `SitCt` 1 com a pessoa como representante (antes: recusa `would list no person`, ou a pessoa fora da lista) |
| `fr-midaz-representante-com-vinculo-antigo-e-vigente` | ccs0002, accs005 | só o Midaz: a pessoa repetida na conta recusa qualquer que seja o período, como hoje (a leitura do Midaz não muda). Não é cenário da prova: é a fixture de `TestAPersonListedTwiceInAnInstrumentOfTheMidazIsStillRefusedWhateverThePeriod` (`run.sh test`), e o `-only` não a seleciona |
| `el-conta-trocou-de-titular-pedido-do-periodo-antigo` | ccs0004 | recusa: o titular anterior tinha o vínculo no período pedido (antes: `SitCt` 1 sem ele) |
| `eo-conta-trocou-de-titular-o-vigente-comeca-depois-da-referencia-com-representante` | ccs0004 | recusa (antes: `SitCt` 1 só com o representante) |
| `em-conta-trocou-de-titular-pedido-do-periodo-atual` | ccs0004 | o vínculo anterior terminou antes do período: `SitCt` 1 com o titular vigente, como antes |
| `en-conta-sem-titular-vigente-pedido-do-periodo-antigo` | ccs0004 | um só titular encerrado, sem sucessor: respondida pelo titular encerrado, não recusa |

A leitura do Midaz não muda: o mapeamento declara os dois conjuntos vazios (`emptyReason`) e a prova byte a byte acima segue igual. O mapeamento ganhou `fonte: {from: constant, value: midaz}`, campo obrigatório: um mapeamento copiado de um exemplo anterior é recusado até mapear `fonte`.

## A abertura que não é data

A abertura da conta é texto livre no Midaz. O arquivo de hoje a escreve com `|date`, e o catálogo passou a escrever com o
mesmo filtro (`template.tpl`, macro `start_day`): um texto que não é data recusa a geração nos dois, e a abertura vazia vale
a criação da conta, nos dois. O br-ccs de hoje recusa antes do template, ao ler o cadastro: o cliente do CRM só aceita um dia ou
um instante RFC 3339 e recusa o cadastro inteiro (`ErrIncompleteAlias`, `client.go:172-182`): a ponte não reproduz essa leitura, o cliente é
o do br-ccs, e é ele que lê a abertura, o encerramento e as datas das partes em todas as buscas.

| Cenário | Dado | Estado |
|---|---|---|
| `ap-pessoa-abertura-que-nao-e-data`, `aq-pessoa-abertura-com-texto-qualquer` | `2026-02-30`, `hoje`, na conta da pessoa | `IGUAL (OS DOIS RECUSAM)`: hoje o cliente do CRM; o catálogo, o `\|date` (`2026-02-30`) e o `pattern` da abertura (`hoje`) |
| `bb-pessoa-abertura-instante-sem-fuso`, `bc-conta-abertura-instante-sem-fuso` | `2026-12-08T10:00:00`, instante sem fuso, por pessoa (CCS0002 e ACCS005) e por conta (CCS0004) | `IGUAL (OS DOIS RECUSAM)`: hoje o cliente do CRM só aceita um dia ou RFC 3339; o catálogo, o `pattern` da abertura (o `\|date` do Reporter lê o instante sem fuso, e sozinho não recusaria) |
| `at-pessoa-parte-em-conta-de-abertura-que-nao-e-data` | `2026-02-30`, em conta de que a pessoa é parte | `IGUAL (OS DOIS RECUSAM)` |
| `au-pessoa-abertura-que-nao-e-data-so-no-template`, `av-pessoa-abertura-com-texto-qualquer-so-no-template` | os mesmos textos, com o lado de hoje rodando só o template (sem a leitura do cliente do CRM) | `IGUAL (OS DOIS RECUSAM)`: hoje pelo `\|date`, "the input is not a date"; o catálogo, no `au` o mesmo e no `av` o `pattern` da abertura |
| `ar-pessoa-abertura-vazia` | abertura vazia, criada em 2020-01-02 | `IGUAL SÓ COM DIFERENÇAS APROVADAS`: vale a criação, nos dois |
| `as-pessoa-abertura-que-nao-e-data-em-conta-de-outro-titular` | a abertura ruim é de uma conta de que a pessoa consultada não faz parte | `IGUAL SÓ COM DIFERENÇAS APROVADAS`: nenhum lado a lê |

`-export <diretório> -only <cenário>` escreve o cenário de homologação (as linhas que cada consulta devolve, o arquivo que o
motor gera e o `scenario.json`) de um cenário daqui, sem o br-ccs; o `expected` de `tools/homologation/ccs/` é esse arquivo, e
o teste do Reporter confere os mesmos bytes. Os mutantes e o `binding-edits.json` ficam por conta de quem escreve o cenário: uma exportação nova cria o `binding-edits.json`
com `[]` só quando ele não existe, e nunca sobrescreve o que uma pessoa escreveu. Como renderiza o binding sem edições, ela recusa, sem escrever nada, o cenário cujo `binding-edits.json` não é uma lista vazia (a conferência é de todos os cenários selecionados, antes de escrever o primeiro): o `expected` não seria o que o teste do Reporter renderiza. A exportação também apaga, em `queries/<documento>/`, o `<consulta>.json` de uma consulta que a geração não lê mais, porque o teste do Reporter recusa as linhas de uma consulta que ninguém lê. Um documento que o cenário deixou de renderizar perde os `<consulta>.json` de `queries/<documento>/` e o `expected/<documento>.txt` da exportação anterior.

## A abertura escrita com fração de segundo

O cliente que escreve a abertura com o `toISOString` do JavaScript manda `2026-12-08T00:00:00.000Z`. O arquivo de hoje
escreve o dia escrito. O motor cerca todo texto que a limpeza de zeros reescreveria (uma fração que termina em zero), e
o `|date` não lê o texto cercado: o catálogo recusava o dia que hoje sai. O catálogo lê o dia de um campo derivado
(`aberturaDia`, `contaAberturaDia`: os 10 primeiros caracteres da abertura, cortados pelo motor do texto sem a cerca), e o
`pattern` da abertura confere a hora e o fuso que o corte deixa de fora, nos limites do `time.Parse` do Go que o `|date`
usa. Antes da correção, os cenários `ca-` e `cc-` falhavam nos quatro documentos com "the input is not a date".

| Cenário | Dado | Estado |
|---|---|---|
| `ca-arquivo-abertura-escrita-com-fracao-zero`, `ca-pessoa-...`, `ca-conta-...` | `2026-12-08T00:00:00.000Z` | `IGUAL` nos quatro documentos |
| `cb-arquivo-abertura-escrita-com-fracao-nao-zero`, `cb-pessoa-...`, `cb-conta-...` | `2026-12-08T00:00:00.123Z` (o motor não a cerca) | `IGUAL` nos quatro documentos |
| `cc-arquivo-abertura-escrita-com-fracao-zero-e-fuso`, `cc-pessoa-...`, `cc-conta-...` | `2026-12-08T00:00:00.000-03:00` | `IGUAL` nos quatro documentos |
| `da-arquivo-abertura-escrita-com-fracao-em-virgula`, `da-pessoa-...`, `da-conta-...` | `2026-12-08T00:00:00,000Z` (o `time.Parse` do Go lê a vírgula como o ponto) | `IGUAL` nos quatro documentos; antes, `FALHA` no CCS0002, no ACCS005 e no CCS0004 (o `pattern` da abertura só aceitava o ponto) |
| `cf-arquivo-abertura-escrita-sem-fuso` | `2026-12-08T10:00:00`, só no ACCS001 | `IGUAL`: o `|date` de hoje lê o instante sem fuso e o `pattern` do ACCS001 o aceita |
| `ce-arquivo-abertura-com-hora-que-nao-existe`, `cd-pessoa-abertura-com-hora-que-nao-existe-so-no-template` | `2026-12-08T25:00:00Z` | `IGUAL (OS DOIS RECUSAM)`: hoje pelo `|date`; o catálogo, pelo `pattern` da abertura |

## O participante do instrumento escrito vazio

O Midaz aceita o documento do participante do instrumento vazio e o grava (não há validador). O arquivo de hoje tira
pontos, barras, hifens e espaços do participante e fica com os 8 primeiros caracteres: o texto vazio nunca casa com o
espelho nem com o conglomerado, e o instrumento, com as partes que ele traz, fica fora do arquivo. O filtro `notNull` da
consulta deixa passar o texto vazio, e o campo é cifrado no cadastro: nenhum filtro o compara. O catálogo escreve o marcador
`SEMPART` no participante em branco (`whenBlank` do binding), que nunca casa com uma base de oito caracteres. Antes da
correção, os cenários `cg-`, `ch-` e `cj-` falhavam com "Field 'participante' of set 'contas' ... requires a value", e o
motor recusava o arquivo do dia inteiro.

| Cenário | Dado | Estado |
|---|---|---|
| `cg-arquivo-instrumento-com-participante-vazio` | o participante do instrumento de Joao gravado `""`, ao lado do instrumento normal de Maria | `IGUAL` |
| `ch-arquivo-instrumento-com-participante-so-com-espacos` | o participante gravado `"   "` | `IGUAL` |
| `ci-arquivo-instrumento-com-participante-so-com-pontuacao` | o participante gravado `./-` (o motor já o aceitava: a normalização o esvazia depois da conferência) | `IGUAL` |
| `cj-arquivo-participante-vazio-de-pessoa-que-esta-no-espelho` | Joao consta no espelho e só tem o instrumento de participante vazio | `IGUAL` |

## O documento das pessoas escrito em outra forma

O Midaz grava o documento de uma parte como veio e só confere que não é vazio (`pkg/mmodel/instrument.go:33`); o retrato de
liminares traz o documento canônico do br-ccs (letras em maiúsculas, nada além de letras e dígitos). O template de hoje tira só
`.`, `/`, `-` e espaço e compara com o retrato: uma parte sob liminar gravada em minúsculas, com tab ou espaço sem quebra nas
bordas ou com sublinhado no meio não casa, e o arquivo de hoje imprime o nome e o documento dela. O catálogo declara
`normalize: alphanumeric` nos documentos de titular, parte, pessoa consultada e liminar (`documentos-normalizados` nos manuais
do CCS0002, do ACCS005 e do CCS0004, aprovada pelo produto em 2026-12-22). Antes da correção, os cenários `ck-` a `cn-`, `cq-` e `ct-`
saíam `IGUAL` com o nome da pessoa protegida impresso nos dois lados; o `cr-` e o `cs-` (CCS0004) recusavam nos dois, pelo teste
de tamanho do documento, e o `cp-` falhava pela parte igual ao titular.

| Cenário | Dado | Estado |
|---|---|---|
| `ck-pessoa-parte-sob-liminar-em-minusculas`, `cq-conta-parte-sob-liminar-em-minusculas` | a empresa Alfa (CNPJ alfanumérico em maiúsculas no retrato) gravada em minúsculas | `IGUAL SÓ COM DIFERENÇAS APROVADAS` (`documentos-normalizados`): o catálogo imprime `SitInfDettVincd` 01 (CCS0002 e ACCS005) ou omite a pessoa (CCS0004) |
| `cl-pessoa-parte-sob-liminar-com-tab-e-nbsp` | Pedro gravado com um tab no começo e um espaço sem quebra no fim | o mesmo estado; `cr-conta-...` é o do CCS0004, que hoje recusa a geração (o documento não é CPF nem CNPJ) |
| `cm-pessoa-parte-sob-liminar-com-sublinhado`, `cs-conta-parte-sob-liminar-com-sublinhado` | Pedro gravado com sublinhado no meio | o mesmo estado |
| `cn-pessoa-titular-sob-liminar-em-minusculas`, `ct-conta-titular-sob-liminar-em-minusculas` | o titular sob liminar gravado em minúsculas | o mesmo estado, para o titular |
| `cp-pessoa-parte-igual-ao-titular-em-minusculas` | o titular listado também como parte, em outra forma | o mesmo estado: o catálogo não repete o titular como vinculado de si mesmo |
| `cw-`, `cx-`, `cy-`, `cz-` | parte sem liminar gravada em minúsculas ou com sublinhado | `IGUAL SÓ COM DIFERENÇAS APROVADAS` (`documentos-normalizados`): o catálogo imprime o documento canônico (o `cz-` hoje recusa); o `cw-` só roda no CCS0002, porque o XSD do ACCS005 só aceita algarismos |
| `cu-pessoa-parte-repetida-gravada-de-duas-formas` | a mesma parte, mesmo papel e início, escrita de duas formas | `IGUAL`: cada parte é uma linha pelo id dela, e o documento não é chave (o `cv-conta-...`, do CCS0004, também) |

A base externa passa pela mesma normalização (o `normalize` é do contrato): `es-` e `et-` em `externa.go`, conferidos por
`TestAPersonUnderInjunctionWrittenInLowerCaseByTheAccountBaseIsFound`. A comparação da pessoa consultada com o titular não tem
cenário: a consulta do binding acha o titular pelo documento digitado no CRM, e a fixture a responde comparando o texto.

## A busca da conta e a agência

O br-ccs procura a conta no CRM assim (`internal/integration/adapters/http/crm/client.go`, `AliasesByBranchAccount`):
as chaves são `banking.AccountLookupKeys` do lib-br-validators (a conta colada e a conta com o dígito separado), o CRM
devolve os instrumentos cuja conta gravada é **exatamente** uma das chaves, e a agência é comparada aqui, na forma
canônica (sem espaços e, se numérica, sem zeros à esquerda: `1` é `0001`); instrumento sem agência nunca casa. A ponte
não copia isso: ela chama o cliente do br-ccs contra um servidor de teste que lista os instrumentos pela conta gravada
exata (e, nos caminhos por pessoa, pelo titular, pela parte e pelo documento), então o lado de hoje responde como a produção, inclusive a versão do lib que o `go.mod` do br-ccs fixa (v1.8.0 na
cópia usada na prova). A ferramenta usa o mesmo lib: o `go.work` do `run.sh` o traz pelo `go.mod` do Reporter, sem
`require` nem `go mod tidy` no módulo da ferramenta. O `banking.AccountLookupKeys` existe a partir do lib-br-validators v1.5.0: um
`REPORTER_CHECKOUT` que fixa um lib mais antigo não compila a ferramenta. O lib não tem comparação de agência, e o módulo da ferramenta não
importa o pacote interno do br-ccs; por isso `newside.go` (`sameBranch`) escolhe o instrumento que nomeia o participante
com a mesma forma canônica, e só ali.

| Cenário | O que é | Estado |
|---|---|---|
| `aw-conta-agencia-gravada-sem-zeros` | consulta a agência `0001`; o cadastro grava `1` | `IGUAL SÓ COM DIFERENÇAS APROVADAS` (antes: o lado de hoje respondia `SitCt` 2) |
| `ax-conta-agencia-consultada-sem-zeros` | consulta a agência `1`; o cadastro grava `0001` | `IGUAL SÓ COM DIFERENÇAS APROVADAS` (antes: `SitCt` 2) |
| `ay-conta-gravada-com-hifen-fora-do-digito` | ao lado da conta `12345-6`, outro instrumento da mesma agência grava `1234-56` | `IGUAL SÓ COM DIFERENÇAS APROVADAS` (antes: o lado de hoje tirava todo hífen, achava dois instrumentos e recusava) |

Nenhum dos outros cenários mudou de estado com a troca: a ponte antiga e o cliente do br-ccs concordavam em todos eles.

## O titular de uma conta sem abertura, criada depois da referência (CCS0004)

O br-ccs de hoje decide a resposta por conta (`SitCt` 2, 4 ou a divergência c4) antes do template, e conta o vínculo do
titular a partir da abertura que o cadastro informa ou, sem ela, do tempo zero: a criação do instrumento não entra
(`crmscope/resolve.go`, `startOrZero`; `negative/decision.go`, `decideByAccountLinks`). O template de hoje, que só
imprime, corta o titular pelo dia de início da conta (a abertura ou a criação). O catálogo faz os dois: o vínculo que
decide é `holder_counted`, o que imprime é `holder_link`.

| Cenário | O que é | Estado |
|---|---|---|
| `y-conta-sem-abertura-criada-depois-da-referencia` | com um procurador no período: o titular conta para decidir e não é impresso | `IGUAL` |
| `az-conta-sem-abertura-criada-depois-da-referencia-titular-sob-liminar` | sem parte alguma, titular sob liminar: o vínculo do titular é o único e está bloqueado | `IGUAL SÓ COM DIFERENÇAS APROVADAS` (`SitCt` 4, só a quebra de linha final da negativa) (antes: o catálogo recusava com a divergência c4) |
| `ba-conta-sem-abertura-criada-depois-da-referencia-sem-pessoa` | o mesmo, com o titular livre | `IGUAL (OS DOIS RECUSAM)`: "by-account response would list no person", nos dois (antes: o catálogo dizia c4) |

## O encerramento e as datas das partes, em instante fora da meia-noite UTC

O encerramento e o início e o fim das partes são instantes no CRM. O arquivo de hoje os escreve com `|date`, o dia UTC (o
fuso do processo do worker), qualquer que seja a hora; o cliente do CRM do br-ccs lê o dia como escrito para decidir a
resposta. O catálogo os lê sem `civilDate` (que recusaria o instante fora da meia-noite UTC, RPT-0143) e o motor corta o
dia no fuso UTC do contrato, como já fazia no ACCS001.

| Cenário | Dado | Estado |
|---|---|---|
| `bd-pessoa-datas-em-instante-fora-da-meia-noite-utc` | encerramento `2026-03-05T03:00:00Z`, vínculo de `2026-03-02T03:00:00Z` a `2026-03-09T01:00:00Z`, por pessoa (CCS0002 e ACCS005) | `IGUAL SÓ COM DIFERENÇAS APROVADAS` (antes: recusa); o controle de fuso difere |
| `be-conta-datas-em-instante-fora-da-meia-noite-utc` | os mesmos dados, por conta (CCS0004) | `IGUAL SÓ COM DIFERENÇAS APROVADAS` (antes: recusa); o controle de fuso difere |

## A pessoa vinculada sem documento, sem início, e o titular sem nome

O template de hoje, sozinho, deixa a parte sem `start_date` fora do período e segue, imprime a parte sem documento com o
documento vazio quando ela está no período (o CCS0004 recusa: "bound person document is neither a CPF nor a CNPJ") e
imprime o titular sem nome com `NomPessoa` vazio. Antes do template, porém, o cliente do CRM do br-ccs recusa o
instrumento que tem uma parte sem documento ou sem início legível (`crm/client.go`, `decodeRelatedParties`,
`ErrIncompleteAlias`). Por isso cada caso roda de dois jeitos: **só o template de hoje** (`templateOnly`), que mede o
que cada template faz, e **o fluxo inteiro do br-ccs** (sufixo `-no-fluxo-do-br-ccs`), onde o lado de hoje recusa.

O catálogo recusa só o que iria para o arquivo: a parte sem documento recusa a geração (CCS0002 e ACCS005) quando é
impressa, e fora do período não trava; a parte sem início recusa sempre; o titular sem nome recusa o BDV que sai.

| Cenário | O que é | Estado |
|---|---|---|
| `bf-pessoa-parte-sem-documento-fora-do-periodo`, `bg-conta-parte-sem-documento-fora-do-periodo` | parte sem documento, vínculo terminado antes do período | `IGUAL` (antes: recusa, `partes.documento` obrigatório) |
| `bh-pessoa-parte-sem-documento-fora-do-periodo-com-documento-nulo` | o mesmo, com o documento nulo no CRM | `IGUAL` |
| `bi-pessoa-parte-sem-documento-no-periodo` | parte sem documento no período, a titular consultada | `IGUAL SÓ COM DIFERENÇAS APROVADAS` (hoje imprime o documento vazio; o catálogo recusa) |
| `bj-conta-parte-sem-documento-no-periodo` | o mesmo por conta (CCS0004) | `IGUAL (OS DOIS RECUSAM)` |
| `bk-...-pessoa-consultada-sob-liminar`, `bl-...` | a pessoa consultada sob liminar, e a consultada que é parte: a parte sem documento não é impressa | `IGUAL` |
| `bo-pessoa-parte-sem-inicio`, `bp-conta-parte-sem-inicio` | parte sem início | `IGUAL SÓ COM DIFERENÇAS APROVADAS` (hoje segue; o catálogo recusa) |
| `bq-pessoa-titular-sem-nome` | titular sem nome, a conta aparece | `IGUAL SÓ COM DIFERENÇAS APROVADAS` (hoje imprime vazio; o catálogo recusa) |
| `br-conta-titular-sem-nome`, `bs-...` | o CCS0004 imprime o titular sem nome como hoje; a conta de outro titular sem nome não entra | `IGUAL` |
| `bt` a `bx` (`-no-fluxo-do-br-ccs`) | os mesmos casos pelo fluxo inteiro | o cliente do CRM recusa antes: `IGUAL SÓ COM DIFERENÇAS APROVADAS` onde o catálogo responde, `IGUAL (OS DOIS RECUSAM)` onde recusa |
| `bm-pessoa-duas-partes-sem-documento-fora-do-periodo`, `bn-...` | duas partes sem documento, mesmo papel e início | `bm` `IGUAL`; `bn` `IGUAL SÓ COM DIFERENÇAS APROVADAS` (`parte-sem-documento-ou-inicio`: a de dentro do período recusa) |

Com a base externa ao lado do Midaz, a parte sem documento também é uma linha: `eq-...` (fora do período) responde, e `er-...` (a segunda parte no período)
recusa só quando iria ao arquivo, pela mesma mensagem do Midaz (`linked person without a document in the requested period`).
