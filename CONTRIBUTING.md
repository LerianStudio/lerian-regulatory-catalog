# Como contribuir com um documento

Este repositório carrega conhecimento regulatório, não código de produto. Um erro
aqui não quebra o build de ninguém — ele produz um arquivo regulatório errado, com
aparência de certo, entregue ao regulador. Por isso o processo é mais rígido do que
o tamanho dos arquivos sugere.

## Antes de abrir um PR

1. **Trabalhe a partir da fonte primária.** O manual do leiaute e o XSD publicados
   pelo regulador. Blog de fornecedor, apresentação de conferência e resposta de
   fórum não servem como fonte — já erramos assim antes, afirmando que o Cadoc 3040
   havia sido substituído pelo 3044 com base num artigo de terceiro; o manual do
   próprio BACEN diz que um não substitui nem complementa o outro.
2. **Registre a fonte** em `metadata.sourceOfTruth`, com URL.
3. **Escreva o contrato antes do template.** Se o template precisar de um campo que
   o contrato não declara, o contrato está incompleto — não adicione ao template.

## O que vai em cada arquivo

A regra que resolve a maioria das dúvidas: **se a decisão vale para o campo onde
quer que ele apareça, é contrato. Se vale só para aquela posição no arquivo, é
template.**

Formato, escala, sinal e domínio são propriedades do campo → contrato. Nunca
repita uma dessas no template: a mesma decisão em dois lugares pode divergir, e não
há árbitro para decidir qual vence.

Grão e agregação também são contrato. "Uma linha por rubrica, acumulada desde a
abertura até a data-base" é parte do que o documento *é*; deixar isso no template
esconde o cálculo num artefato de apresentação, onde não pode ser conferido nem
reaproveitado.

## A entrega e a remessa (`filing`)

O motor não sabe o que é data-base nem que, no BCB, `I` é inclusão e `S` é
substituição. Quem diz é o contrato, no bloco `filing`:

```yaml
filing:
  period: [dataBase]          # o que faz duas gerações serem a mesma entrega
  remittance:
    parameter: tipoRemessa    # o parâmetro que diz se é original ou substituição
    original: I
    replacement: S
```

Declarado, o motor aplica três regras: uma entrega **original** aprovada por período,
por declarante (o documento e o CNPJ da instituição, qualquer que seja a assinatura
que gerou); **substituição** só depois de aprovada a original do período; e a
geração mais nova do mesmo período e da mesma remessa substitui a anterior ainda não
aprovada. `period` é opcional (ausente: todo parâmetro menos o da remessa e o da
referência); `period: []` escrito declara um documento sem período (um cadastro, que
se envia uma vez e depois só se retifica). `remittance` também é opcional (ausente:
nenhuma regra de original e substituição). A ferramenta de conferência recusa um
parâmetro que o contrato não declara, a remessa dentro do período e valores fora do
`domain` do parâmetro.

Quando o regulador tem mais de um tipo de substituição, `replacement` é uma lista, e
quando a substituição nomeia o que substitui (o recibo que o regulador devolveu),
`reference` diz em qual parâmetro:

```yaml
parameters:
  - name: nrRecibo
    type: string
    required: false                         # exigido só na substituição, pela remessa
    pattern: "[0-9]{1,18}-[0-9]{2}-[0-9]{3}-[0-9]{4}-[0-9]{1,18}"
filing:
  period: []
  remittance:
    parameter: indRetificacao
    original: "1"
    replacement: ["2", "3"]
    reference: nrRecibo
```

Com `reference`, a substituição exige o parâmetro e a original o recusa, e uma
substituição que o carrega não precisa de original aprovada no Reporter: a original
pode ter sido enviada por outra ferramenta, e quem confere o recibo é o regulador. Pelo
mesmo motivo, depois de uma substituição aprovada o período não aceita outra original
(RPT-0203): a substituição mostra que a original já foi enviada. O parâmetro da
referência não pode ser obrigatório, ter default, ser a remessa nem fazer parte do
período, e declara `pattern`: a referência faz as vezes da original, e o mínimo é ter
o formato do que o regulador devolve. `pattern` vale para qualquer parâmetro texto: o valor inteiro tem de
casar com a expressão (RE2), e um default ou valor do `domain` que ela recusa é
reprovado.

## Uma entrega por linha (`filing.splitBy`)

Alguns documentos são um evento por pessoa: cada declarado é uma entrega à parte, com
o seu recibo, a sua substituição e a sua correção. `filing.splitBy` nomeia o conjunto
cuja linha é uma entrega:

```yaml
filing:
  period: [mes]
  remittance: {parameter: tipoRemessa, original: "1", replacement: "2"}
  splitBy: pessoa
datasets:
  - name: pessoa
    grain: [tipo, documento]          # o que distingue uma entrega da outra
  - name: conta
    childOf: {dataset: pessoa}        # vai na entrega da pessoa de que pende
  - name: limite                      # de topo, nenhuma entrega o leva: só uma regra o lê
```

Uma geração vira uma entrega por linha mantida do conjunto dividido, e o período de
cada uma é o da geração mais o grão da linha (`mes=2026-09&@pessoa=1|12345678901`):
toda regra de `filing` (uma original por período, a substituição, a correção) vale por
pessoa. O conjunto dividido é aberto, de várias linhas, de topo, com `grain`, num
documento com período: a conferência recusa um singleton, um conjunto fechado
(`rowSet`), um conjunto pendurado em outro, um sem grão e `period: []`. Cada entrega
leva a linha dela e o que pende dela, mais os singletons e os conjuntos fechados; um
conjunto de topo que não é nenhum desses é evidência (o que uma regra `keepWhen` lê) e
não vai a entrega nenhuma. Um campo gerado (`generate`) mora num singleton ou no
conjunto dividido, um valor por entrega.

## O id do evento na resposta do regulador (`filing.eventId`)

Quando o regulador responde por evento, nomeando o evento pelo identificador que a
entrega levou, e esse identificador é um campo que o motor gera, o contrato diz qual
campo e como o regulador o escreve:

```yaml
filing:
  eventId: {field: pessoa.eventId, prefix: "ID"}
```

`field` é `<conjunto>.<campo>`, um campo gerado do contrato; `prefix` é o texto que o
documento escreve antes do valor e que a resposta repete (opcional, até 16 caracteres
ASCII imprimíveis, sem espaço). É por ele que o resultado do regulador (recibo ou
recusa) é casado com a entrega, venha da API, do arquivo de retorno ou de um CSV.

## O validador do regulador (`filing.validator`)

Um regulador que só aceita o arquivo que o validador dele devolveu (o BACEN, no SCR 3040,
aceita só o `<arquivo>_VALIDADO.zip`) tem o documento com `validator: <nome>`: de 1 a 40
letras minúsculas, dígitos e hífens (`bcb-scr3040`). O Reporter roda esse validador sobre o
rascunho antes da aprovação; o nome é a chave do validador no Reporter, não um caminho.

## O documento entregue num zip (`filing.archive`)

Um regulador que recebe vários arquivos de uma vez (o BACEN, no CADOC 6209, recebe um
`BACEN.ZIP`) tem o documento entregue como um zip: `metadata.output: zip` e, em `filing`,
o bloco `archive`. Um não vive sem o outro.

```yaml
metadata:
  output: zip
filing:
  period: [semestre]
  archive:
    fileName: "{semestre}_SEMESTRAL.ZIP"
    files: [SEMESTRAL.XML]
```

- `fileName` é o nome do zip, lido como o `filing.fileName`: texto e marcadores
  `{parametro}`, até 200 bytes, sem começar por `.` ou `-`, e termina em `.zip`, em qualquer caixa.
- `files` é a lista dos arquivos da raiz do zip, na ordem: de 1 a 100, cada nome com uma letra, um
  algarismo ou `_` seguido de até 99 letras, algarismos, `.`, `_` ou `-` (sem pasta, sem
  espaço), sem repetir um nome que só difere na caixa.
- `metadata.output: zip` sem `archive` é recusado, e `archive` sem `metadata.output: zip` também.
- `archive` não convive com `filing.fileName` (o zip tem o nome dele em `archive.fileName`) nem com
  `filing.splitBy` (o zip é um arquivo para a entrega inteira). `filing.validator` convive.
- `filing.allowEmpty` vale por arquivo: cada arquivo do zip pode ficar vazio.
- O leiaute escreve cada arquivo num bloco `archivefile`; a seção própria dos blocos explica como.

O motor recusa na carga (RPT-0137) cada um desses casos, e o validador os recusa no mesmo lugar.

## Os arquivos do zip no leiaute (`archivefile`)

Num documento com `filing.archive`, o `template.tpl` escreve cada arquivo do zip num bloco:

```
{% archivefile "CONTAS.TXT" %}...{% endarchivefile %}
```

- Um bloco por arquivo de `filing.archive.files`, e cada um uma vez só.
- O nome é literal, entre aspas duplas ou simples: `{% archivefile nome %}` ou um segundo
  argumento recusa. O motor pula espaço, tabulação e CR em volta do argumento; um espaço não
  separável colado ao nome faz a tag não ser literal.
- Nunca dentro de `for`, `if`, `ifequal`, `ifnotequal`, `ifchanged`, `macro` ou de outro
  `archivefile`: o bloco vai dentro do archivefile, e não em volta dele.
- Um bloco que o motor não roda não conta: dentro de um `{# #}` que fecha na mesma linha, de um
  `{% comment %}` ou de um `{% verbatim %}`. Um `{#` que não fecha na linha é texto, e a tag
  depois dele roda.
- A tabulação e as marcas de corte (`{%- archivefile "A.TXT" -%}`) servem.
- Fora dos blocos, só espaço e quebra de linha: o motor recusa o resto na geração, e o validador
  não confere esse texto.
- Um bloco para um arquivo que `files` não lista, ou o `archivefile` num documento sem
  `filing.archive`, também recusa.

O motor pergunta isso na instalação da release, no worker e no teste de conformidade
(`RefuseUnwritableCuratedLayout`), e só a primeira recusa do leiaute é a que se vê; o validador
faz o mesmo e a diz com a linha. Um espaço de controle (`\v`, `\f`) colado à borda da marca fica
para a renderização.

## A codificação da saída (marcador `output-encoding`)

O leiaute escolhe a codificação do arquivo com um marcador, na forma única que o motor lê:

```
{# reporter:output-encoding=iso-8859-1 #}
```

- Um marcador por template. O motor lê o texto cru, então um segundo marcador também conta
  dentro de um `{# #}`, de um `{% comment %}` ou de um `{% verbatim %}`.
- As codificações são `utf-8`, `ascii`, `iso-8859-1` e `utf-16be`, em qualquer caixa. Outro valor
  recusa na instalação e na assinatura do documento curado.
- Uma forma que parece marcador e o motor não lê (`{#- reporter:output-encoding=... #}`,
  `{# reporter: output-encoding=... #}`, sem o `=`) é recusada: o arquivo sairia em UTF-8 sem
  aviso.
- A recusa da codificação vem antes da dos blocos `archivefile`.

## O valor sem formatação (`_plain`)

`x._plain.campo` lê o campo `campo` do conjunto `x` sem a formatação que o contrato declara,
para a conta que o leiaute faz com ele, como `n(soma(x._plain.valor, "0"), 15)`, em que `n` e
`soma` são macros que o próprio template define (sem elas o motor recusa o template, RPT-0141):

- É o mesmo campo declarado. Um campo que o contrato não declara é recusado como em qualquer
  leitura (`template usa x.campo, que o contrato não declara`), e o motor o recusa também.
- O `_plain` só vale logo depois de um conjunto (ou do nome de um laço sobre ele). Em `system`, no
  iterável de um `for` ou depois de um nome que não resolve para conjunto, o validador segue
  recusando como sem o `_plain` (o motor recusa só o último caso; nos outros o render não tem
  `_plain` e o valor sai vazio). Um `x._plain` sem campo também continua recusado.
- O que vem depois do campo (`x._plain.valor.extra`) nenhuma conferência olha: o validador e o
  motor leem `x.valor` e param ali.

## O que uma exclusão exclui (`filing.excludes`)

Um regulador que só retira uma entrega aceita por outra entrega (uma exclusão, com o
recibo do que exclui) tem um documento de exclusão. O contrato dele nomeia o parâmetro
que carrega o recibo excluído e os documentos que ele pode excluir:

```yaml
filing:
  period: [recibo]
  excludes: {parameter: recibo, documents: [zz.fixture.split]}
```

O parâmetro é texto, faz parte de `filing.period` e não é a remessa nem a referência
dela; `documents` lista ids do `catalog.yaml`, sem repetir e sem o próprio documento. Uma
exclusão é uma entrega por recibo, então não é dividida (`splitBy`). Aceita a exclusão,
o Reporter marca como excluída a entrega que ela nomeia, e só ela: o que o regulador
exclui em cascata não é marcado, e o manual do documento diz isso.

## Parâmetro derivado das entregas (`fromFilings`)

Um parâmetro pode tomar o valor das entregas que o Reporter já fez de outro documento do
mesmo declarante: se existe uma no período, ou um valor que a mais nova levou.

```yaml
parameters:
  - name: movimento
    type: string
    required: true
    domain: ["0", "1"]
    fromFilings:
      document: zz.fixture.split      # outro documento do catálogo
      within: semestre                # as entregas cujo período cabe neste parâmetro
      result: accepted                # accepted | approved
      fallback: approved              # opcional, só com result: accepted
      yields: {exists: "1", none: "0"}
  - name: mesmaRaiz
    type: string
    domain: ["0", "1"]
    fromFilings:
      document: zz.fixture.plano      # sem within nem covering: entregas de todo período
      result: approved
      yields: {field: institution.cnpj8, map: {"12345678": "1"}}
```

`within` conta as entregas cujo período cabe no do parâmetro; `covering`, as cujo período
contém o dele; sem nenhum dos dois, todo período. `result: accepted` conta as que o
regulador aceitou; `approved`, as Finais não excluídas nem recusadas, e `fallback:
approved` usa estas quando o resultado ainda não foi importado. `yields` responde
`exists`/`none`, ou lê `field: <conjunto>.<campo>` de um singleton do documento alcançado
na entrega mais nova, traduzido por `map`. Cada valor é conferido pelo tipo, `domain` e
`pattern` do parâmetro. O valor é calculado no pedido, com a origem registrada, e quem
gera pode trocá-lo; o período, a remessa e a referência nunca são derivados, e um
parâmetro derivado não tem `default` nem é `multiple`. O período do alcance é um
parâmetro `month` ou `date` deste contrato, que não é ele mesmo derivado. A conferência
também recusa, antes do motor (que só julga o documento alcançado no pedido), um
`document` que não está no `catalog.yaml`, o próprio documento e um `yields.field` que não
é campo de um singleton do contrato dele.

## O que o cliente preenche no mapeamento de referência (`manual`)

O que a fonte de referência (o Midaz) não tem vai no binding de referência como
`from: manual` com um `pendingReason`, sem valor. O cliente preenche uma vez no
mapeamento, e preencher não é customizar: o mapeamento continua sendo a referência, e
recomeçar a partir de uma referência nova leva o que foi digitado para os campos que
ela ainda deixa ao cliente.

Uma lista (um conjunto com uma linha por valor) é escrita com `values`:

```yaml
entityTypes:
  fields:
    tpEntidade: {from: manual, values: [], pendingReason: "todo tipo de entidade do declarante"}
```

`values` vale em `constant` ou `manual`, uma vez por conjunto, num conjunto pendurado
(`childOf`) num `singleton` de topo e que não lê consulta. Cada valor é conferido pelo
campo do contrato (`domain`, `pattern`, `length`) quando o mapeamento é salvo; vazio,
repetido ou ao lado de `value` é reprovado. Uma lista manual vazia é pendência do
conjunto e bloqueia o download só se o contrato declarar o conjunto `nonEmpty`, que vale
num conjunto pendurado num singleton de topo. Uma regra que lê um campo ainda pendente
não roda até ele ser preenchido.

Um campo obrigatório `manual` sem valor, ou uma lista pendente, é o que o cliente
preenche; a conferência o aceita na referência, porque o motor gera o rascunho com a
pendência e uma pendência obrigatória impede aprovar e baixar até ele preencher. O que a
conferência continua barrando é o `manual` dentro de `byRowClass`: não é um valor que o
cliente digita uma vez, e o motor nem o leva ao recomeçar da referência — esse exige
`generatable: false` com `incompleteReason` e `incompleteFields`.

## Conjunto que o mapeamento declara vazio (`emptyReason`)

Um conjunto opcional que a fonte não tem — a identificação fiscal no exterior de uma
declarante que não a tem — é declarado vazio no binding, com o motivo:

```yaml
nifs:
  emptyReason: "a instituição não tem identificação fiscal no exterior"
```

O motor não lê nada para ele, não cria pendência, e o arquivo sai sem nenhuma linha do
conjunto. `emptyReason` vem sozinho (sem `from`, `fields`, `also`, `rowKey`) e não vale
num conjunto `nonEmpty`, num `singleton` nem num de linhas do catálogo (`rowSet`). Um
conjunto pendurado num conjunto declarado vazio também é declarado vazio. Quem tem o
dado troca a declaração pela origem dele.

## Conjunto que só sai vazio quando o mapeamento o declara (`emptyOnlyWhenDeclared`)

Um conjunto que o documento exige quando o declarante tem o que informar — as
ocorrências do semestre, os cartões — mas que pode sair sem linha quando o declarante
não tem nenhuma. A diferença para o conjunto comum é quem diz que está vazio: aqui,
só o mapeamento, com `emptyReason`. Zero linha lida ou linha nenhuma escrita não basta.

```yaml
datasets:
  - name: ocorrencias
    emptyOnlyWhenDeclared: true   # booleano, padrão false
    childOf: {dataset: declarante}
```

O que muda em cada forma do mapeamento do conjunto:

- `rows: []` com `pendingReason`: a lacuna passa a ser **obrigatória**, do cliente
  preencher. O rascunho sai com ela, aprovar recusa (RPT-0156), e um mapeamento que
  não gera pode listar o conjunto em `incompleteFields`.
- `rows: []` sem motivo: recusado ao salvar (RPT-0143). Escreva as linhas, diga por
  que ainda não estão lá, ou declare o conjunto vazio.
- Lido de consulta, zero linhas: a geração recusa (RPT-0195) e pede para declarar o
  conjunto vazio (`emptyReason`).
- `emptyReason: "..."`: o conjunto sai vazio, sem pendência. É a forma de dizer que
  está vazio, e a chave não a recusa.
- Conjunto apagado do mapeamento: lacuna obrigatória em todo campo, mesmo opcional.

A chave é booleana e recusada ao lado de `nonEmpty: true` (um conjunto que nunca sai
vazio não tem vazio a declarar), num `singleton`, num conjunto de linhas do catálogo
(`rowSet`) e sob um pai que não é um singleton de topo. Num conjunto aberto de nível
superior ela vale, e o vazio se declara com `emptyReason`, já que `rows: []` ali é
recusado ao salvar.

## A versão da fonte (`sourceVersion`)

Uma tabela que a fonte publica por período, em versões (cada linha traz a versão, e o mesmo
período pode ganhar uma versão nova depois), declara a coluna que a carrega na consulta que a lê:

```yaml
- name: posicoes
  dataSource: fonte
  table: posicoes_correntes
  sourceVersion: {column: versao, digest: digest_versao}
```

`column` é obrigatória; `digest` é opcional; nenhuma outra chave existe. Só vale numa consulta
com `dataSource` e `table`, nunca numa que compõe (`from`). A declaração não muda a leitura: não
entra em `select`, agrupamento nem filtros. O Reporter lê a versão à parte, com os mesmos filtros,
guarda o que a remessa leu e a marca quando a fonte passa a mostrar outra versão do mesmo período.
Toda consulta que lê uma tabela versionada declara.

## Ler em partes (`partition`, `narrowBy`)

Um documento dividido com centenas de milhares de entregas não cabe numa leitura só. O
binding pode ler o conjunto dividido em partes, e estreitar as consultas que pendem dele
às linhas de cada parte:

```yaml
queries:
  - name: pessoas
    table: pessoa
    select: [tipo, documento, nome]
  - name: contas                      # só as contas das pessoas da parte
    table: conta
    narrowBy: {column: documento, query: pessoas, as: documento}
datasets:
  pessoa:
    from: {query: pessoas}
    partition: {column: documento}    # as chaves são cortadas em partes por esta coluna
```

`partition` vale só no conjunto dividido, em toda origem dele, numa coluna que a origem
lê da própria tabela (não numa composição, nem numa origem que junta uma consulta).
`narrowBy` pede um `partition` no binding, nomeia uma consulta que entrega `as`, e não vale
numa composição, numa origem do conjunto dividido, nem numa coluna calculada, derivada,
juntada ou somada. Toda outra leitura é feita inteira, uma vez. Uma leitura cortada não
alimenta um conjunto lido para a geração inteira, nem um filtro de outra consulta pelos
valores dela; a exceção é a evidência de uma regra `keepWhen`, que pode ler consultas
estreitadas. Nesse caso o estreitamento tem de trazer todas as linhas de todo grupo que o
`match` e o `groupBy` da regra alcançam: uma soma parcial descarta ou mantém a pessoa errada
conforme a fronteira das partes. Sem `partition`, o binding lê tudo de uma vez, como antes.

## Total acumulado (`running`)

Um total que corre pelos meses de um semestre ou de um ano, numa composição:

```yaml
- name: creditos_mes
  from: movimentos
  aggregate:
    groupBy: [documento, mes]
    measures: [{as: creditos, fn: sum, of: creditos}]
    running:
      - as: acumulado
        of: creditos                  # uma medida sum do mesmo aggregate
        along: mes                    # a última coluna do groupBy
        span: {parameter: mes, of: semester}
        opening: {query: saldo_anterior, match: {documento: documento}, column: saldo}
```

Para cada mês do semestre (ou ano) que contém o parâmetro, até o mês dele, `acumulado` é a
abertura mais a soma de `of` até aquele mês, inclusive; um mês sem movimento leva a soma
anterior. `opening` lê o saldo de antes do período, que um filtro escreve como `lt {at:
start, of: semester}`, pareando toda coluna da partição. Só numa composição (`from` outra
consulta), nunca numa consulta lida de tabela.

## Contar linhas e valores diferentes (`count`, `countDistinct`)

Duas funções de medida além de `sum` e `only`, num `aggregate` de uma leitura de tabela ou de uma composição:

```yaml
aggregate:
  groupBy: [mes, rota]
  measures:
    - {as: linhas, fn: count, of: id}                    # linhas com `of` não nulo
    - {as: transacoes, fn: countDistinct, of: transacao}  # valores diferentes e não nulos
```

- `of` é obrigatório nas duas. `count` conta as linhas em que `of` não é nulo; `countDistinct`, os
  valores não nulos diferentes, comparados como o PostgreSQL os compara (um UUID na forma canônica
  minúscula, um texto como está, com a caixa, um número normalizado). Sobre nenhuma linha, as duas dão zero.
- Numa leitura estreitada (`narrowBy`), o `countDistinct` pede a coluna estreitada no `groupBy` (um total sem `groupBy` não a tem). Sem ela
  as partes são dobradas de novo, e um valor visto em duas partes contaria duas vezes: agrupe a consulta
  pela coluna, ou conte os valores diferentes numa composição sobre a leitura. O `count` dobra como soma
  das partes e não pede nada.
- Um total acumulado (`running`) carrega só uma medida `sum`: sobre uma contagem ele é recusado.
- Numa leitura do MongoDB ou do CRM o Reporter não executa a contagem, e a prontidão bloqueia a geração.
  O validador não conhece a loja e não vê isso.

## O trimestre (`of: quarter`)

Um período de um parâmetro `month` pode ser aberto no trimestre:

```yaml
filters:
  - {field: criado_em, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
  - {field: criado_em, operator: lt,  values: [{parameter: dataBase, at: end}]}
```

- O início do trimestre é `at: start` com `of: quarter`: com `dataBase` `2027-03`, 01/01/2027 à 00:00 do
  fuso do documento.
- O fim é `at: end`, sem `of`, quando o parâmetro já é o último mês do trimestre (`closed` com
  `allowedMonths` de 03, 06, 09 e 12). `of: quarter` ao lado de `at: end` também é aceito.
- Um total acumulado (`running`) não abre num trimestre: `span.of` continua `semester` ou `year`.
- As pontas de um período têm regras próprias, em [As pontas de um período (`at`)](#as-pontas-de-um-período-at).

## As pontas de um período (`at`)

A ponta de um período mantém o período semiaberto, e cada ponta aceita só alguns operadores. O `start`
aceita `gte` (dentro do período), `lt` (tudo o que vem antes dele) e `gt` (a coluna guarda o fim
exclusivo de um intervalo, como o limite de uma unidade de partição: o intervalo alcança o período, ou
passa dele, quando termina depois do `start`). O `end` aceita só `lt`. Qualquer outro par é recusado, em
`filters`, em `having` e dentro de `anyOf` e `allOf`, a qualquer profundidade.

Uma coluna não toma `gt` contra o `start` e uma ponta `end` do mesmo parâmetro na mesma lista de
condições (`filters`, `having` ou um `allOf`; os membros de um `anyOf` são alternativas e ficam fora):
uma coluna de instante toma `gte` contra o `start`, e o fim exclusivo de um intervalo não toma ponta `end`.

## Reduzir os grupos (`having`)

O `having` fica ao lado do `aggregate` e guarda só os grupos cuja medida passa na comparação:

```yaml
aggregate:
  groupBy: [rota]
  measures:
    - {as: contas, fn: countDistinct, of: conta}
having:
  - {field: contas, operator: gt, values: ["1"]}
```

O motor o executa numa forma só: a leitura agregada de uma tabela PostgreSQL (sem `from`) que não é fonte
do conjunto dividido, em que cada condição é uma folha de UM valor, um número, num operador `eq`, `gt`,
`gte`, `lt` ou `lte`, sobre o `as` de uma medida `sum`, `count` ou `countDistinct` da mesma consulta. Numa
leitura estreitada (`narrowBy`) ele roda depois da dobra das partes.

O resto o motor guarda e não executa, e o validador o recusa numa consulta que um conjunto lê (a geração
pararia nela):

- uma composição (`from`) e a fonte particionada do conjunto dividido;
- uma condição combinada (`anyOf`, `allOf`) ou mais de um valor numa condição;
- um valor que vem de um parâmetro, ou que não é um número (veja abaixo);
- uma medida `only` ou uma coluna do `groupBy` como campo;
- um operador que não compara (`in`, `nin`).

O valor vale pelo texto ESCRITO, como o motor o lê (`model.ParseAmount`): um número decimal com sinal e
expoente opcionais (`0`, `-1.5`, `1e3`). `0x1A`, `1_000`, `1:30` e `.inf` não são números para o motor,
mesmo sem aspas, embora o YAML leia alguns deles como número; o expoente do decimal, o escrito menos as
casas depois do `.`, também tem de ficar em ±1000 (`0.5e1001` vale, `0.1e-1000` é recusado).

Para reduzir os grupos fora dessa forma, filtre as linhas numa composição sobre a leitura. Numa leitura do
MongoDB, de um arquivo ou do CRM o Reporter não executa o `having`, e a prontidão bloqueia a geração; o
validador não conhece a loja e não vê isso.

## O dia útil de cada linha, duas colunas e a exclusão por outra leitura

Três pedaços do vocabulário do motor que um mapeamento de referência usa juntos, e que o
validador recusa onde o motor recusa:

- **`derive: [{as: corte, from: closed_at, apply: previousBusinessDayEnd}]`**, numa
  **composição** (`from`) sobre uma coluna que a base dela já carrega (uma coluna que uma
  junção da própria composição traz se deriva numa composição por cima): o fim do dia útil
  anterior ao dia da linha, pelo calendário do contrato (`metadata.sourceOfTruth.calendar`,
  que o contrato tem de publicar). Sábado, domingo e a segunda seguinte leem a sexta. A
  derivação roda antes dos filtros da composição, e uma data fora da cobertura do calendário
  recusa a geração: estreite as linhas ao período numa composição de baixo antes de derivar.
  `civilDate: true` diz que a coluna guarda um dia à meia-noite UTC (um instante do Midaz
  não precisa dele).
- **`values: [{column: corte}]`** num filtro de composição: compara uma coluna com outra da
  **mesma linha**, com `eq`, `gt`, `gte`, `lt`, `lte` ou `nin` ("difere", ou um dos lados
  vazio). Só em `filters` de composição, uma condição própria (nunca em `having`, dentro de
  `anyOf`/`allOf`, com `civilDate` ou ao lado de outro valor), e as duas colunas têm de ser
  de famílias que querem dizer a mesma leitura (um mês e um instante não se comparam). A
  linha em que um dos lados é vazio não satisfaz ordem nenhuma: guarde as linhas sem a
  coluna numa composição à parte.
- **`nin` com `{query, column}`** (numa leitura de tabela ou numa composição): deixa de fora
  as linhas cuja coluna está entre os valores que outra leitura devolve; um conjunto vazio
  não deixa nada de fora, e a linha sem valor na coluna fica. Nunca é lido em lotes: a lista
  tem de caber numa leitura só (65.535 parâmetros e 4 MiB de filtro). Num binding
  particionado, a consulta de origem é lida **inteira**: uma estreitada (`narrowBy`), fonte
  do conjunto dividido ou calculada de uma delas entregaria a cada partição só os seus
  valores, e o validador a recusa.

## Campo gerado pelo motor (`generate`)

Um campo que o documento exige único e que nenhuma fonte tem (o identificador do
evento, por exemplo) é gerado pelo motor a cada geração:

```yaml
- name: eventId
  type: string
  length: 18
  required: true
  generate: timeOrderedId
```

`timeOrderedId` é um número ordenado no tempo e único entre os relatórios do tenant,
escrito em exatamente `length` dígitos com zeros à esquerda; `length` vai de 18 a 64. O
campo é texto, mora num conjunto `singleton` ou no conjunto dividido (`filing.splitBy`) —
um valor por entrega — e não declara
`prefixOf`, `identifiesInstitution`, `expects`, `normalize`, `checkDigit`, `domain` nem
`pattern`: só o motor o escreve. O binding não o mapeia, ele nunca é pendência, uma
correção não o altera (RPT-0149) e cada nova geração tira um valor novo. O template o
posiciona como qualquer outro campo (`ID{{ header.eventId }}`).

## Consolidação (`consolidation`)

Os dados de uma mesma instituição podem estar em mais de uma base: mais de um ledger, um
core antigo e o novo durante uma migração, um ERP ao lado do razão. Por isso **todo
conjunto de várias linhas que não pende de outro declara a sua consolidação** — por qual
chave as linhas de mais de uma fonte são a mesma linha, e o que acontece com cada campo:

```yaml
consolidation:
  key: [cosifCode]            # a identidade da linha (a do conjunto, quando ele declara)
  whenKeyRepeats: combine     # combine (padrão) | refuse: a mesma chave em duas fontes é recusada
  columns: {saldo: sum}       # todo campo que não é chave nem derivado: sum | equal | first
```

A regra é do documento e só quem cura sabe qual é: num balancete o saldo da mesma rubrica
em duas bases **soma**; num documento por operação, a mesma operação em duas bases é
duplicidade e o certo é `refuse`; um dado cadastral repetido deve ser **igual** (`equal`)
ou vale o da primeira fonte (`first`). A ferramenta de conferência recusa um conjunto de
várias linhas sem `consolidation`, para que nenhum documento saia sem a possibilidade de
ler de outra base por esquecimento.

Consolidar é ler a **mesma instituição** de mais de uma base. Um documento entregue em
base individual não soma instituições diferentes; o documento de um conglomerado é outro
documento, com contrato próprio. O manual de cada documento diz isso ao cliente.

**Uma fonte que repete a chave (`withinSource`).** Uma fonte pode guardar de propósito mais de
uma linha para a mesma chave: um cadastro apagado ao lado do que o substituiu, lido para
que o período a que ele ainda pertence possa ser gerado de novo. Sem dizer nada, a chave
repetida numa fonte é recusada na geração. O curador diz qual linha vale:

```yaml
consolidation:
  key: [tpNI, NI]
  withinSource:
    prefer: {field: apagadoEm, order: descending, empty: first}   # o vivo, e entre apagados o último
  columns: {apagadoEm: first, nome: first}
```

`field` é um campo do conjunto que a fonte dá (nem chave, nem campo que o motor escreve:
`generate`, `prefixOf` ou a marca de `change`), `order` é `ascending` ou `descending`, e
`empty` diz onde vai a linha sem valor no campo (`first` ou `last`), como um `ORDER BY`
com o `NULLS`. A primeira linha vale e as outras se dobram nela pelas regras de `columns`.
Duas linhas que a ordem não distingue são recusadas na geração, sem dizer a chave nem o
valor. Não vale num conjunto fechado (`rowSet`) nem num de níveis (`hierarchy`), em que
toda fonte escreve cada linha uma vez. O validador recusa o que o motor recusa.

## Regras e severidade

Toda regra declara `severity`. Escolha pensando em quem recebe o resultado:

- `error` — impede a geração. Use quando entregar o arquivo é pior que não entregar.
- `warning` — gera e avisa. Use quando o arquivo é válido mas a remessa provavelmente
  será rejeitada por contexto (ordem de data-base, por exemplo).
- `info` — registra. Use para o que é opcional no leiaute e é decisão do cliente.

Errar para o lado de `error` trava a operação do cliente numa véspera de prazo.
Errar para o lado de `warning` entrega arquivo errado. Nenhum dos dois é o padrão
seguro — decida caso a caso e escreva o porquê na mensagem.

`contains: {field, values}` confere o CONJUNTO: ao menos uma linha traz um dos valores
(por exemplo, um país de residência `BR`). O conjunto tem de declarar `nonEmpty`, porque
um conjunto que precisa conter um valor não pode ser entregue vazio. Enquanto a lista
estiver pendente, a conferência espera: a pendência bloqueia o rascunho, e a regra roda
quando a lista for preenchida.

## Manter linhas (`keepWhen`)

Uma transformação `keepWhen` mantém uma linha do conjunto quando QUALQUER condição vale e
descarta a linha, e tudo o que pende dela, quando nenhuma vale. As regras rodam na ordem
em que o contrato as declara, antes de o motor gerar os valores (`generate`), então uma
segunda regra lê o que a primeira deixou:

```yaml
rules:
  - id: conta-reportavel
    appliesTo: conta
    transform:
      keepWhen:
        anyOf:
          - parameter: {name: mes, part: month, in: ["12"]}
          - field: {name: encerramento, present: true}
          - exceeds:
              set: limite                       # um conjunto do contrato, a evidência
              match: {documento: titular}       # limite.documento == conta.titular
              groupBy: [mes]                    # uma soma por mês
              sum: creditos                     # campo decimal de limite
              over: {table: limites, key: tipoTitular}   # maior que, estritamente
  - id: pessoa-com-conta
    appliesTo: pessoa
    transform:
      keepWhen:
        anyOf:
          - hasRows: conta                      # ainda tem conta depois da regra acima
```

`parameter` compara o valor de um parâmetro (ou o mês ou o ano de um `month`/`date`, com
`part`) com `in`; `field` pergunta se um campo da linha está escrito (`present`) ou tem um
dos valores (`in`), exatamente um dos dois; `exceeds` soma `sum` nas linhas de `set` que
carregam, nos campos de `match`, os valores da linha, por grupo de `groupBy`, e mantém a
linha quando alguma soma passa do limite que a tabela publica para o campo `over.key`;
`hasRows` mantém a linha que tem linhas num conjunto pendurado diretamente nela. Uma regra
`keepWhen` é uma transformação: não declara `severity` nem `where`, não vale num conjunto
fechado (`rowSet`) e não lê um campo gerado. A tabela de limites dá um número em cada
entrada.

## Escrever valores (`setUnless`)

Uma transformação `setUnless` escreve cada campo de `set` com o valor dele em toda linha
do conjunto para a qual NENHUMA condição de `anyOf` vale, e deixa como estão as outras
linhas e os outros campos. Serve para zerar ou apagar o que um documento só leva em certas
linhas. As regras rodam na ordem do contrato, então a regra que escreve vem antes da que
mantém as linhas:

```yaml
rules:
  - id: saldo-sem-limite
    appliesTo: conta
    transform:
      setUnless:
        set: {saldo: "0"}                       # "" escreve o campo em branco
        anyOf:
          - parameter: {name: mes, part: month, in: ["12"]}
          - field: {name: encerramento, present: true}
          - exceeds: {set: limite, match: {documento: titular}, groupBy: [mes], sum: creditos,
                      over: {table: limites, key: tipoTitular}}
  - id: conta-reportavel                        # a regra keepWhen da seção acima
    appliesTo: conta
    ...
```

As condições são as de `keepWhen`, conferidas do mesmo jeito, menos `hasRows`: um valor
escrito não pode depender de linhas que uma regra seguinte ainda pode descartar. `set`
escreve ao menos um campo, cada um uma vez, com um valor só (`""` para o branco). O campo
é declarado no conjunto, não é gerado (`generate`), nem cortado de outro (`prefixOf`), nem
do grão; o valor passa pelo tipo, pelo formato, pelo `domain`, pelo `pattern` e pelo
`length` do campo, e um campo obrigatório nunca é escrito em branco. Como toda
transformação, não declara `severity` nem `where` e não vale num conjunto fechado.

## Avisos (`warnWhen`)

Um aviso nunca bloqueia a geração: diz a quem gera um fato sobre as outras entregas do
declarante ou sobre linhas que a geração leu num conjunto à parte.

```yaml
warnWhen:
  - id: sem-semestral
    message: Não há entrega semestral aprovada que cubra este mês.
    noFiling: {document: zz.fixture.semestral, covering: mes, result: approved}
  - id: apos-semestral
    message: A entrega semestral deste mês já foi aceita.
    filing: {document: zz.fixture.semestral, covering: mes, result: accepted, fallback: approved}
  - id: conta-sem-titular
    message: Contas sem titular ficaram fora da geração.
    hasRows: {set: contaSemTitular, show: apelido}
```

`noFiling` avisa quando nenhuma entrega alcançada conta, `filing` quando alguma conta; o
alcance é o mesmo de `fromFilings` (`document`, `within`/`covering`, `result`, `fallback`).
`hasRows` avisa quando um conjunto lido pela geração tem linhas, listando os valores de
`show` (opcional, um campo do conjunto). O conjunto tem `grain` (então não é fechado, `rowSet`)
e não é o conjunto dividido nem um pendurado nele, cujas linhas são de cada entrega filha.
Cada aviso declara exatamente uma condição, um `id` de letras minúsculas, dígitos e hífens
(até 64, único no contrato) e uma `message` de uma linha, até 300 caracteres. O documento
nomeado é um id do `catalog.yaml`. Um aviso pode nomear o próprio documento (por exemplo,
já existe uma entrega aceita deste período); um parâmetro derivado (`fromFilings`) não pode,
porque leria a entrega que está nascendo.

## Revisão

Um PR que toque `contract.yaml` precisa de revisor que conheça o documento. A
revisão confere o contrato contra a fonte primária, campo a campo — não contra a
versão anterior do contrato, que é como um erro se perpetua.

## Versionar

- Correção que não muda o que já era gerado corretamente: patch.
- Campo novo, domínio novo, regra nova: minor.
- Mudança que altera arquivos já gerados e aceitos: major, e explique na descrição
  da tag o que muda para quem já adotou.

Os documentos da e-Financeira já saíram numa rc (`v1.1.0-rc.4`) e numa beta: a
exceção de mudar um documento ainda sem versão fechada no lugar não vale mais para eles,
e toda mudança sobe a versão (chave nova, minor).

O `tools/validate.py` confere isso contra TODA release que publicou o documento, de
qualquer canal (beta, rc e estável): se alguma delas o publicou com a `metadata.version` de
agora, qualquer arquivo publicado do documento (contrato, template, binding de exemplo,
manual, tabelas) que mudou desde ela reprova; e a versão de agora não pode ser menor que a
maior que uma release da história do branch já publicou (`git tag --merged HEAD`). O
motivo é o Reporter: ele recusa substituir a cópia de um tenant por outro conteúdo sob a
mesma versão, e a mudança nunca chegaria a quem já adotou, mesmo que tenha adotado numa
beta. A guarda precisa das tags e da história que leva a elas (`git fetch --unshallow --tags`
num clone raso: só `--tags` traz as tags, mas a regra da versão mínima não as alcança); fora
de um checkout git ela só avisa, e no CI (`CATALOG_REQUIRE_RELEASES=1`) a falta de tag
reprova.

Documentos que já saíram com conteúdos diferentes sob a mesma versão antes da guarda estão
em `tools/release-guard-exemptions.yaml`, com as tags em conflito, o conteúdo de hoje
(`contentSha256`), o motivo e a data. A isenção vale só para aquelas tags e só enquanto o
conteúdo for o registrado: mudou de novo sem subir a versão, reprova. Isenção que não cala
mais nada (a versão subiu, ou uma tag listada não publicou o documento naquela versão) avisa
localmente e reprova no CI: sai no mesmo PR.

A versão mínima olha só a história do branch: uma beta cortada da `develop` depois da rc não
barra a promoção da rc para a `main`, e um hotfix na `main` que sobe um documento não barra a
`develop` por versão. Ele barra só quando a `develop` chega à mesma versão com outro conteúdo,
que é a colisão que a primeira regra reprova venha a tag de onde vier.

## Branches

O consumo do catálogo é por **tag** (`br.bcb.cadoc-4010/v1.0.0`): é o que a
instalação do cliente fixa, e é o que faz uma correção publicada aqui não mudar o
que ele gera até ele adotar. As branches existem para o que acontece antes disso.

| Branch | Papel | Quem lê |
|---|---|---|
| `develop` | onde um documento é curado; dela saem as tags `vX.Y.Z-beta.N`, publicadas como **pré-release** | o Reporter de dev (`REGULATORY_CATALOG_CHANNEL=beta`); localmente, também pelo diretório montado (`REGULATORY_CATALOG_DIR`) |
| `release-candidate` | o que vai ser homologado em staging; dela saem as tags `vX.Y.Z-rc.N`, publicadas como **pré-release** | o Reporter de staging (`REGULATORY_CATALOG_CHANNEL=rc`) |
| `main` | o que passou pelo staging; dela saem as tags `vX.Y.Z`, publicadas como **release** | o Reporter de produção (`REGULATORY_CATALOG_CHANNEL=stable`, o padrão) |

O conteúdo anda `develop → release-candidate → main`, sempre por PR. É o mesmo
fluxo dos serviços que leem o catálogo: um documento chega ao staging como
candidata, é exercitado lá contra dados reais, e só então vira release que um
cliente de produção pode assinar.

Trabalho novo sai de `develop`, volta por **PR**, e a conferência do CI é
obrigatória. Sem isso o processo desta página é convenção de honra: os três
primeiros commits deste repositório foram empurrados direto na `main`, passando por
cima do CI que roda em pull request — e foi o que motivou escrever esta seção.

## A ferramenta de conferência

`tools/validate.py` roda em todo PR e é a rede que impede um contrato errado de
entrar. `tools/test_validate.py` é a suíte que prova que essa rede não tem buraco:
cada conferência tem uma MUTAÇÃO correspondente — um catálogo de fixtures válido
quebrado de propósito num ponto — que exige a reprovação com a mensagem daquela
conferência.

    python3 tools/test_validate.py      # prova as conferências
    python3 tools/validate.py           # confere o catálogo

**Ao acrescentar uma conferência, acrescente a mutação.** Sem ela a conferência pode
ficar frouxa sem ninguém notar, e foi o que aconteceu quatro vezes seguidas antes da
suíte existir: vocabulário novo (`rowSet`, `byRowClass`, `manualOverrides`) entrou no
validador sem a precondição que o torna significativo, duas vezes no caminho gêmeo
do que tinha acabado de ser corrigido.

Ao acrescentar uma construção ao formato, ela nasce com três coisas:

1. a **precondição** que a valida;
2. a conferência em **todos os caminhos** onde a construção pode aparecer (um `from`
   direto e o mesmo `from` dentro de `byRowClass` são dois caminhos);
3. a **forma do valor** conferida antes do uso — YAML malformado deve reprovar, nunca
   estourar a ferramenta.

### A prova pelo motor

O validador é a segunda leitura da gramática; a primeira é o motor do Reporter.
`tools/test_engine_parity.py` roda o teste de conformidade do Reporter
(`TestCatalogConformance`, em `pkg/reporter/binding`) sobre o catálogo de fixtures, que o
motor tem de carregar inteiro, e sobre cada mutação marcada `engine=True`, que o motor tem
de recusar nomeando o documento mutado. As marcadas `engine=False` são regras só do
catálogo (nomes de outros documentos, o formato do valor contra o `pattern`, o que o motor
só recusa na geração), e cada uma diz por quê em `catalog_only`; a prova as lista com o que
o motor fez delas. Precisa de um checkout do Reporter e de Go no PATH, e sem eles é pulada:

    REPORTER_CHECKOUT=~/caminho/do/reporter python3 tools/test_engine_parity.py -v

Leva poucos segundos e roda em Python 3.9 ou mais novo. Toda mutação nova é marcada: o
motor também a recusa (`engine=True`), ou é regra só do catálogo (`engine=False` e o
motivo). Uma mutação `engine=True` que o motor aceita é uma regra do validador a justificar
ou a tirar; um catálogo que o validador aceita e o motor recusa é uma conferência que falta
aqui.

### A prova byte a byte da família CCS

`tools/ccs_parity/` renderiza cada cenário da família CCS (CCS0002, CCS0004, ACCS005 e ACCS001) dos dois lados, com os
mesmos dados: o template do catálogo, pelo motor do Reporter, e o template de hoje do br-ccs, pelo caminho genérico
do Reporter, mais as respostas negativas que o código do br-ccs emite. Compara os bytes e aceita só as diferenças
que o manual do documento declara, cada uma pelo seu id. Precisa de Go e dos checkouts do Reporter e do br-ccs, não
roda no CI, e o `README.md` da pasta diz como rodar:

    REPORTER_CHECKOUT=~/caminho/do/reporter BRCCS_CHECKOUT=~/caminho/do/br-ccs tools/ccs_parity/run.sh

## Publicar uma release

O Reporter não lê este repositório. Ele busca a release **mais recente do seu
canal** — a beta em dev, a candidata em staging (nunca uma beta), a release estável em
produção — e baixa o único `.tar.gz` anexado a ela — um pacote com o índice, os documentos publicados e
um manifesto com o SHA-256 de cada arquivo, que o próprio Reporter confere antes de
instalar. Nada aqui chega a um cliente até uma release existir.

A tag é a versão do **catálogo** e é o que dispara a publicação. Há três formatos,
e cada um só pode ser cortado da sua branch (o CI recusa os três de outro lugar):

| Tag | Branch | Publicada como |
|---|---|---|
| `vX.Y.Z-beta.N` | `develop` | pré-release — o dev lê; staging e produção nunca |
| `vX.Y.Z-rc.N` | `release-candidate` | pré-release — o staging lê, a produção nunca |
| `vX.Y.Z` | `main` | release — a produção lê |

Ela não tem relação com as versões dos documentos: `metadata.version`
em cada contrato é por documento, independente, e é o que o cliente fixa quando
assina. Uma release `v1.4.0` pode carregar o 4010 na 1.0.0 e o 4111 na 2.3.1 — a
versão da release diz quando o conjunto foi publicado, nunca o que cada documento é.

**Ninguém corta tag à mão.** O `.github/workflows/release.yml` cuida das duas
metades. Num merge numa das três branches, o job `tag` calcula a próxima versão
pelos commits desde a última tag do canal (Conventional Commits: `feat` sobe o
minor, `fix` e `docs` o patch, `!` ou `BREAKING CHANGE` o major — regras em
`.releaserc.yml`) e empurra a tag. A tag dispara o mesmo workflow, agora nos jobs
`archive` e `publish`, que montam, conferem e publicam. Um merge que só
toca `.github/`, `tools/`, o `README.md`, o `CONTRIBUTING.md`, o `AGENTS.md` ou o
`CLAUDE.md` não corta tag: nada disso entra no pacote (lista em `ignore_globs`, no
`release.yml`). Um `manual.md` de documento corta, porque entra.

O caminho até a produção:

1. Confira localmente: `python3 tools/validate.py`.
2. Merge na `develop` gera uma beta (`v1.0.0-beta.1`, `-beta.2`…), que o dev lê
   na hora.
3. Leve a `develop` para a `release-candidate` por PR: o merge gera uma candidata
   (`v1.0.0-rc.1`). Cada correção durante a homologação é uma nova candidata.
4. Leve a `release-candidate` homologada para a `main` por PR: o merge gera a
   release (`v1.0.0`), que a produção lê. A `main` volta para a `develop` sozinha.
5. Em cada tag, o CI valida, confere que ela saiu da branch certa, monta o pacote,
   confere que ele é reproduzível, o relê como o Reporter releria, **atesta** o pacote
   (ver [AUTENTICIDADE.md](AUTENTICIDADE.md)) e publica a release.

Para montar e conferir sem publicar — o que o CI faz em todo PR:

    python3 tools/release.py build --version 0.0.0-local --out /tmp/catalog.tar.gz
    python3 tools/release.py verify /tmp/catalog.tar.gz --version 0.0.0-local

### O que o pacote carrega

`catalog.yaml` e, de cada documento publicado no índice, tudo menos `schema/`. Os
XSDs e os manuais em PDF do regulador são fonte para ESCREVER e revisar o contrato,
não algo que o Reporter execute — hoje seriam 1,3 MB contra 30 KB de catálogo, e a
conta cresce a cada documento. Ficam no repositório, onde a curadoria os lê.

Um arquivo que o Reporter precise resolver em tempo de geração — a tabela de código
do regulador em `contas.yaml`, por exemplo — mora na raiz do documento, nunca em
`schema/`.

### Um pacote por release

Uma release publica **exatamente um** `.tar.gz`. O Reporter recusa uma que tenha
dois: de lá não há como dizer qual é o catálogo, e escolher um instalaria conteúdo
por acidente de ordenação. O atestado (`.tar.gz.sigstore.json`), o `SHA256SUMS`, o `LICENSE`
e o `NOTICE` que acompanham não terminam em `.tar.gz` de propósito — qualquer anexo
novo precisa respeitar isso.

O que cada Reporter vê depende do seu canal. O de produção (`stable`) pede
`releases/latest`, que o GitHub responde sem *pre-releases* nem *drafts*: nem beta nem
candidata chega a ele. O de staging (`rc`) lê a candidata ou release mais nova e nunca
uma beta, mesmo que ela seja mais recente. O de dev (`beta`) lê a mais nova de
qualquer tipo. Um *draft* não é lido por nenhum dos três.

O pacote é **reproduzível**: a mesma árvore produz os mesmos bytes, sempre. É o que
permite a alguém remontar a release e comparar com o que publicamos. O CI confere
isso a cada execução, montando duas vezes.

### O atestado

Cada release publica, ao lado do pacote, `catalog-X.Y.Z.tar.gz.sigstore.json`: o
atestado do Sigstore que o próprio job de publicação faz sobre o SHA-256 do pacote,
com uma identidade que o GitHub dá ao workflow. O Reporter **recusa** a release sem
atestado ou cujo atestado não prove que foi feito pelo `.github/workflows/release.yml`
deste repositório, para a tag da release, sobre aqueles bytes. Não há chave para
guardar. O processo inteiro — o que garante, a configuração do repositório, o que é
contrato com o Reporter e a ordem de implantação — está em
[AUTENTICIDADE.md](AUTENTICIDADE.md).

### Os nomes dos arquivos são contrato com o Reporter

O Reporter lê exatamente `contract.yaml`, `template.tpl` e `binding.example.yaml`
dentro do diretório de cada documento. **Renomear um deles aqui é também uma mudança
no Reporter** — não é decisão de organização deste repositório.

Por isso o empacotamento nunca traduz um nome, e a publicação numa tag reprova se
algum documento do índice não carregar os três. Um documento publicado pela metade é
pior que um ausente: o cliente o assina e ele nunca gera. `tools/validate.py` apenas
AVISA sobre um `binding.example.yaml` faltando, porque durante a curadoria isso é
normal — publicar não é.

### A ferramenta de empacotamento

`tools/release.py` monta e confere; `tools/test_release.py` prova que a conferência
morde, corrompendo um pacote íntegro de sete maneiras e exigindo a recusa de cada
uma. Mesma disciplina do validador: conferência nova nasce com a mutação que a torna
significativa.
