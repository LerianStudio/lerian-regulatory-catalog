# CCS0004 - Pessoas vinculadas a conta

> Documento de leitura. Explica o que este regulatório é e o que a instituição precisa
> configurar para gerá-lo. **Não repete o contrato**: campos, formatos, domínios e lacunas
> estão em `contract.yaml`, e é ele que vale.

## O que é

Mensagem do Cadastro de Clientes do Sistema Financeiro Nacional (CCS) com que o participante
**responde a um pedido de detalhamento por conta** (CCS0003): a situação da conta consultada na
data de referência e as pessoas vinculadas a ela no período pedido, com o tipo e as datas de cada
vínculo.

O leiaute é o do Catálogo de Mensagens do CCS v5.13 (CCS0004, observações 1 a 4; data de
referência pela observação 1 do CCS0003), e o esquema é o `CCS0004.xsd` do Banco Central. O
CCS0002 (`br.bcb.ccs.ccs0002`) é a resposta ao pedido por **pessoa**; este é a resposta ao pedido
por **conta**.

## Quem pede e o que fica fora

O pedido vem do **br-ccs**, numa passada só: ele grava a tentativa de despacho e o retrato de
liminares na base dele, carimba o `NumCtrlIF` e o `NUOp` da resposta, gera este documento com o
`attemptId` e lê as linhas geradas antes de decidir se envia o arquivo. O documento não recebe
agência, conta nem documento como parâmetro: a conta consultada vem da linha de consulta da
tentativa.

Uma geração entrega duas coisas:

- **o arquivo**: a mensagem CCS0004 da agência e da conta consultadas, com `SitCt` 1, 2, 3 ou 4;
- **as linhas** (`GET /v1/regulatory/reports/{id}/rows`): **todas** as contas candidatas da conta
  consultada, em qualquer agência e sem filtro de período, com titulares e partes.

O br-ccs decide a resposta sobre as linhas e só envia o arquivo quando a decisão dele e o `SitCt`
do arquivo coincidem. O que continua sendo do br-ccs, e não deste documento: a conferência com o
espelho do CCS quando nenhum instrumento aparece na agência, a contagem das contas sem agência
(DR-33), a recusa de tentativa vencida e o retrato de liminares.

## Situação da conta (`SitCt`)

O domínio é o do BCB. O template calcula o valor para a **agência consultada**, nesta precedência:

| SitCt | Situação | Quando o template a escolhe | O que o arquivo leva |
|---|---|---|---|
| 2 | Inexistente | Nenhum instrumento da conta na agência consultada, ou toda abertura informada é posterior à data de referência | Só o grupo de conta com `SitCt`; `CNPJBasePart` é o do alvo |
| 4 | Sob liminar | Há vínculos no período e **todos** estão bloqueados no retrato de liminares da tentativa | Só o grupo de conta com `SitCt`; `CNPJBasePart` é o do alvo |
| 3 | Encerrada | Um instrumento na agência, encerrado até a data de referência | A conta, o titular com `DtFimVinc` (o do próprio vínculo ou o encerramento da conta, o que vier primeiro; sem datas próprias, o encerramento da conta) e as demais partes do período |
| 1 | Ativa | Um instrumento na agência, não encerrado até a data de referência | A conta, o titular e as demais partes do período |

Recusas (a geração falha, não sai arquivo):

- sem vínculo no período e conta não encerrada até a referência (divergência com o espelho, c4);
- mais de um instrumento na agência quando o `SitCt` seria 1 ou 3 (o XSD admite várias contas, mas
  o `CNPJBasePart` é um só; para 2 e 4 não há recusa);
- retrato de liminares não capturado, ou bloqueio sem documento legível;
- `NumCtrlIF` ou `NUOp` não carimbados, pedido que não é por conta, período incompleto;
- tipo de conta sem mapa, papel de parte sem mapa, documento que não é CPF nem CNPJ, titular sem
  documento, e `SitCt` 1 que não listaria nenhuma pessoa;
- vínculo de titular que sai no arquivo sem data de início, ou com início depois do fim do vínculo ou do
  encerramento da conta, ou só com fim (`titularFim`)
  antes do início que o arquivo imprimiria (base externa; ver "Datas e agência").

### Datas e agência

- **Referência**: a data fim do pedido; sem período, a data de movimento da tentativa ("data
  corrente"). O período é `[data início, referência]`; sem período, `[referência, referência]`,
  de intervalo fechado.
- **Vínculo do titular**: `titularInicio` e `titularFim` são opcionais e valem cada um por si; o que não vem
  vale como a data da conta. O corte de período do titular usa o início e o fim da tabela, como o das partes
  usa os delas:

  | Informado | Início do vínculo | Fim do vínculo |
  |---|---|---|
  | nenhum (o Midaz) | a abertura da conta (ou a criação do instrumento, se a abertura não foi informada) | o encerramento da conta; aberto se a conta não encerrou |
  | só `titularInicio` | o `titularInicio` | o encerramento da conta; aberto se a conta não encerrou |
  | só `titularFim` | a abertura da conta (ou a criação do instrumento) | o `titularFim`, ou o encerramento da conta se ele vier antes |
  | os dois | o `titularInicio` | o `titularFim`, ou o encerramento da conta se ele vier antes |

  Nos casos com `titularFim`, um vínculo que termina depois do encerramento da conta sai com o encerramento
  como fim: o fim do vínculo do titular é o que vier primeiro, e **sem fonte** (o catálogo não diz o que o
  encerramento da conta faz com o vínculo da pessoa). O arquivo do Midaz (nenhum dos dois) sai como sempre
  saiu. **Vínculo de parte**: do início ao fim do vínculo, sem o limite do encerramento: a parte de vínculo
  aberto, ou que termina depois do encerramento, sai sem `DtFimVinc` (ou com o fim dela, se a referência o
  alcança) numa conta encerrada, como o Midaz sempre saiu (**sem fonte** para a regra).
  `DtFimVinc` só sai quando o fim é até a referência. **Sem abertura** informada (e sem `titularInicio`), o
  início do titular é a criação do instrumento, e é ela que corta o período, a mesma data que o `DtIniVinc`
  imprime: o titular de uma conta sem abertura criada depois da referência não entra no período, e a resposta
  sai só com as partes dele, como no arquivo de hoje do br-ccs e como no CCS0002 e no ACCS005. **Para decidir a
  resposta** (`SitCt` 2, 4 ou a divergência c4) o titular sem `titularInicio` e sem abertura conta desde sempre, como
  conta para o br-ccs de hoje (o vínculo do titular começa na abertura ou, sem ela, no tempo zero; a criação do
  instrumento não entra): a conta sem abertura, criada depois da referência, sem parte alguma no período e com o
  titular sob liminar responde `SitCt` 4, e, com o titular livre, recusa com "by-account response would list no
  person", nos dois.
  **Recusa de dado**: o vínculo do titular que sai no arquivo precisa de uma data de início e de um intervalo
  possível. Sem nenhuma data de início (sem `titularInicio`, sem abertura e sem criação do instrumento: a base
  externa sem `data_abertura`), o corte não tem data para deixar o titular fora do período, o vínculo conta como
  do período, e o `DtIniVinc` sairia vazio, que o `CCS0004.xsd` exige (`Vol_III_v513.txt:6065`, [1..1]); com
  `titularInicio` depois do fim do vínculo, ou depois do encerramento da conta, o início sairia depois do fim
  (inclusive quando só há `titularInicio` e a conta encerrou antes dele); o vínculo que traz só o fim (`titularFim`),
  com esse fim antes do início que o arquivo imprimiria (a abertura da conta ou, sem abertura, a criação do
  instrumento), sai igualmente com o início depois do fim. Nos dois casos a geração recusa
  (`holder link without a start date`; `holder link starts after its end or after the account closing`). A
  recusa só vale para o titular que sai no arquivo: fora do período, ou sob liminar, o vínculo não é
  impresso e não recusa. O que o regulador espera de um vínculo assim é **sem fonte**. O CCS0002 e o ACCS005 recusam o primeiro caso do mesmo modo, na conta que a resposta traz; o contrato registra isso em `inicio-do-titular-sem-abertura` (`knownGaps`). O Midaz não
  chega a nenhum dos dois casos: não tem `titularInicio`, e a criação do instrumento (`created_at`) vem com ele.
  Âncora: Catálogo de Serviços do SFN v5.13, Vol. III, evento CCS0004, observação 4: "No caso de requisição para período passado, todos os relacionamentos
  ativos ou encerrados no período pesquisado devem ser informados" (`Vol_III_v513.txt:6042-6043`); o grupo
  Pessoa tem `<DtIniVinc>` [1..1] e `<DtFimVinc>` [0..1] (`Vol_III_v513.txt:6065-6066`).
- **Abertura**: texto livre no Midaz, lida como o dia escrito. Um texto que não é data recusa a geração (`|date`), e
  também um instante sem fuso (`2026-12-08T10:00:00`): o `|date` do Reporter o lê, mas o cliente do CRM do br-ccs de hoje
  só aceita um dia ou um instante RFC 3339 e recusa o cadastro, então o contrato recusa o que não tem fuso (`pattern` de
  `abertura`) e a geração recusa nos dois.
  A abertura escrita com fração de segundo (`2026-12-08T00:00:00.000Z`, a forma do `toISOString` do JavaScript) sai o
  dia escrito, como hoje: o motor cerca uma fração que termina em zero e o `|date` não lê o texto cercado, então o
  template lê `aberturaDia`, os 10 primeiros caracteres da abertura que o motor corta do texto sem a cerca
  (`prefixOf`), e o `pattern` de `abertura` confere a hora e o deslocamento que o corte deixa de fora, nos limites do
  `time.Parse` do Go que o `|date` usa (hora de 0 a 23, deslocamento até `24:00`, fração com ponto ou com vírgula). A
  prova byte a byte confere a fração zero, a diferente de zero, a zero com deslocamento, a com vírgula e a hora que
  não existe.
- **Pessoa sob liminar** é omitida do arquivo (o CCS0004 não tem situação por pessoa).
- **Agência**: comparada pela forma canônica, sem espaços e como número (`0001` é `1`). Instrumento
  sem agência, ou com agência não numérica, nunca casa: a AgIF do BCB é numérica.
- **TpBDV**: `DEPOSIT` 1, `SAVINGS` 2, `INVESTMENT` 3, `OTHER_FINANCIAL_INVESTMENTS` 4, `NON_RESIDENT`
  5, `PAYMENT` 6. **TpVincBDV**: o titular do instrumento é 1; uma parte com papel
  `PRIMARY_HOLDER` é o cotitular, 2; `RESPONSIBLE_PARTY` e
  `LEGAL_REPRESENTATIVE` são 3.

## O que o cliente configura

O binding de referência (`binding.example.yaml`) lê duas fontes:

| Fonte | O que é | O que fornece |
|---|---|---|
| `plugin_ccs` | PostgreSQL do br-ccs | A linha de consulta da tentativa (`detail_scope_lookup`), o cabeçalho do pedido e o retrato de liminares |
| `plugin_crm` | MongoDB do CRM do Midaz (uma organização por geração) | Os instrumentos (`aliases`) da conta, com as partes relacionadas, e os titulares (`holders`) |

A conta é procurada nas **duas grafias** que o br-ccs grava na linha de consulta (colada e com o
dígito separado). A agência **não** filtra a leitura: as linhas levam a conta de todas as agências, e
o template escolhe a consultada. Instrumento excluído logicamente não entra.

O br-ccs precisa publicar a visão `detail_scope_lookup` com as colunas que o binding seleciona
(`attempt_id`, `detail_request_id`, `kind`, `queried_branch`, `account_glued`, `account_hyphen`,
`cnpj_base_part`, `period_start`, `period_end`, `movement_date`). A conta ali é dado pessoal em
claro, com as mesmas concessões da visão da pessoa consultada.

O `binding.example.yaml` lê só o Midaz. Quem mantém também um cadastro próprio de contas, fora do Midaz,
usa o `binding.base-externa.example.yaml` no lugar dele: é o mesmo mapeamento, com a base externa como
fonte **adicional** (`also`) dos conjuntos `contas`, `titulares` e `partes`. A seção "Base externa com o
Midaz" abaixo diz o que ele lê, o que configurar e o que ele não faz.

## Modelo de dados da Base externa padrão do CCS (DER)

A instituição que mantém o cadastro de contas e vínculos numa base própria, fora do Midaz, pode
alimentar o CCS0004 por uma **Base externa padrão**, com o modelo abaixo: quatro tabelas, ligadas por
`conta_id` e `pessoa_id`. É o mesmo modelo descrito no manual do CCS0002. O mapeamento de referência
dele para o CCS0004 é o `binding.base-externa.example.yaml`.

O modelo abaixo descreve só as tabelas e colunas, na forma em que foram exercitadas com dados de
teste fictícios. Nada foi verificado contra um PostgreSQL real. Colunas numéricas (`NUMERIC`) chegam
ao Reporter como **texto**. O mapeamento da base externa exige, em cada tabela, as colunas que ele
seleciona; sem uma delas, a geração falha na leitura:

| Tabela | Colunas que o mapeamento lê |
|---|---|
| `conta` | `id`, `instituicao_cnpj_base`, `numero_conta`, `agencia`, `tipo_conta`, `data_abertura` (`DATE`), `data_encerramento` (`DATE`), `excluida_em`, `migrada_em` |
| `vinculo` | `id`, `conta_id`, `pessoa_id`, `tipo_vinculo`, `data_inicio` (`DATE`), `data_fim` (`DATE`), `excluido_em` |
| `pessoa` | `id`, `documento`, `nome` |

As quatro colunas de data (`data_abertura`, `data_encerramento`, `data_inicio` e `data_fim`) são `DATE`.
Um `TIMESTAMP` chega ao Reporter como texto com hora e sem zona (`AAAA-MM-DDThh:mm:ss`), e o motor recusa
a geração (`RPT-0138`): o contrato quer o dia escrito `AAAA-MM-DD`. O `civilDate` não conserta isso, porque
ele lê um instante com zona à meia-noite UTC (o que o Midaz grava), e o texto sem zona de um `TIMESTAMP`
passa por ele como veio. É assim que as datas do br-ccs (`DATE`) chegam, como o dia e sem `civilDate`:
crie as quatro colunas como `DATE`.

### `pessoa`

Uma linha por pessoa (titular, procurador, responsável).

| Coluna | Conteúdo |
|---|---|
| `id` | Identificador da pessoa; é o `pessoa_id` do vínculo |
| `documento` | CPF ou CNPJ. Pode ser vazio: o titular de conta de natureza especial pode não ter documento |
| `tipo_pessoa` | Natureza da pessoa, por exemplo `NATURAL_PERSON` |
| `nome` | Nome da pessoa |

### `conta`

Uma linha por conta.

| Coluna | Conteúdo |
|---|---|
| `id` | Identificador da conta; é o `conta_id` do vínculo |
| `instituicao_cnpj_base` | Os 8 primeiros dígitos do CNPJ da instituição (a raiz) |
| `tipo_conta` | Tipo da conta, por exemplo `DEPOSIT` (depósito) ou `SAVINGS` (poupança) |
| `agencia` | Agência (`NUMERIC`); pode ser vazia, como na conta de pagamento |
| `numero_conta` | Número da conta (`NUMERIC`) |
| `natureza_conta` | Natureza especial da conta, quando houver, por exemplo `ESPECIAL`; vazia na conta comum |
| `data_abertura` | Data de abertura da conta (`DATE`) |
| `data_encerramento` | Data de encerramento (`DATE`); vazia na conta aberta |
| `excluida_em` | Data em que a conta foi lançada por engano e retirada; preenchida, a conta não entra na leitura |
| `migrada_em` | Data em que a conta passou para o Midaz; preenchida, a conta deixa de ser lida desta base |
| `midaz_conta_id` | Identificador da conta no Midaz, quando migrada |

### `vinculo`

Uma linha por relação entre uma pessoa e uma conta, com a vigência dela.

| Coluna | Conteúdo |
|---|---|
| `id` | Identificador do vínculo |
| `conta_id` | Conta do vínculo (`conta.id`) |
| `pessoa_id` | Pessoa do vínculo (`pessoa.id`) |
| `tipo_vinculo` | Papel da pessoa na conta, por exemplo `PRIMARY_HOLDER` (titular), `LEGAL_REPRESENTATIVE` (representante legal), `RESPONSIBLE_PARTY` (responsável) |
| `data_inicio` | Início do vínculo (`DATE`); no titular, é o `DtIniVinc` dele |
| `data_fim` | Fim do vínculo (`DATE`); vazio no vínculo aberto; no titular, é o `DtFimVinc` dele |
| `excluido_em` | Data em que o vínculo foi lançado por engano e retirado; preenchida, o vínculo não entra na leitura |

O titular vigente de uma conta é o vínculo `PRIMARY_HOLDER` com `data_fim` vazio, e **o vínculo do
titular fica aberto até a troca do titular**: ao trocar o titular, o vínculo antigo recebe `data_fim` e
o novo entra aberto; encerrar a conta não encerra o vínculo do titular. É uma regra de dados deste
modelo, para que a conta nunca fique sem titular vigente. As duas datas do vínculo do titular são as dele
no arquivo (`DtIniVinc` e `DtFimVinc`); o vínculo do titular que segue aberto numa conta encerrada termina,
no arquivo, no encerramento da conta, e o que termina depois do encerramento sai também com o encerramento. O vínculo de titular com `data_fim` e sem sucessor é lido, com as
datas dele, e o limite que sobra está em "O que o mapeamento não faz".

### `conta_identificacao_anterior`

Uma linha por identificação que a conta teve antes da atual.

| Coluna | Conteúdo |
|---|---|
| `conta_id` | Conta (`conta.id`) |
| `vigente_de` | Início da vigência da identificação antiga |
| `vigente_ate` | Fim da vigência |
| `tipo_conta` | Tipo da conta naquela época |
| `agencia` | Agência naquela época (`NUMERIC`) |
| `numero_conta` | Número da conta naquela época (`NUMERIC`) |

É a tabela que serviria à busca por conta pelo número antigo. O `binding.base-externa.example.yaml` **não
a lê**: ela não tem coluna de instituição, e a única forma de chegar a ela seria pelo número do pedido,
sem o corte da instituição (ver "O que o mapeamento não faz").

### O que o modelo não cobre hoje

- **Número da época.** `contas` tem um número só, e o contrato não tem o conjunto das identificações
  anteriores: o pedido por um número antigo responde `SitCt` 2 (inexistente), e o certo é achar a conta.
  A base externa só acha a conta pelo número atual (`conta.numero_conta`).
- **Troca de titular.** O titular carrega o início e o fim do próprio vínculo (`titularInicio` e
  `titularFim`): o titular que assumiu depois da abertura sai com o início do vínculo dele, e não com a
  abertura da conta. Só um titular por conta e fonte sai: o titular anterior de uma conta que trocou de titular
  não é informado (ver "O que o mapeamento não faz"). O cadastro do Midaz não tem essas datas, e o titular
  dele segue valendo pela vida da conta.
- **Titular sem documento.** `contas.titularDocumento` é obrigatório: uma linha sem ele recusa o
  documento inteiro.
- **Agência.** A base padrão grava `NUMERIC` (`1`) e o Midaz grava texto (`"0001"`); o template compara
  a agência como número, então as duas formas casam, mas a coluna da base padrão deve chegar ao
  binding como texto numérico.
- **Mais de um instrumento na agência** com `SitCt` 1 ou 3 recusa a geração (ver `knownGaps` no
  contrato).
- **Valores fora do schema.** O template imprime dois valores como o cadastro os traz, e o arquivo sai fora do
  schema do CCS0004 sem que a geração recuse. O arquivo de hoje do br-ccs imprime os mesmos valores: não é diferença
  para ele, é um limite do modelo. O CCS0004 não leva número de conta.
  - *Base do participante*, na resposta de `SitCt` 1 ou 3. `CNPJBasePart` vem de `documentoParticipante`, campo opcional
    (`required: false`); o template tira `.`, `/`, `-` e espaço e imprime as 8 primeiras posições (`template.tpl:116`). Sem
    o campo o elemento sai vazio, e um valor com menos de 8 posições ou com caractere fora de `[0-9A-Z]` sai como veio. O
    tipo `CNPJBase` exige exatamente 8 posições `[0-9A-Z]{8}` (`CCS0004.xsd:448-450`).
  - *Nomes.* `NomPessoa` sai sem limite de tamanho (`template.tpl:125` e `:139`), e o cadastro aceita nome maior do que o
    schema (o limite exato: sem fonte neste repositório). O tipo `Nome` vai de 1 a 80 caracteres (`CCS0004.xsd:506-507`).

  O que o regulador faz com um arquivo fora do schema: sem fonte. O tratamento não está definido e depende de decisão de
  produto: recusar ou não um nome maior que o schema e um participante sem documento.

Uma conta migrada para o Midaz só sai certa se o Midaz recebeu a abertura e os vínculos com as
**datas reais**, inclusive os já encerrados. Com a data da migração no lugar da abertura real, o
`DtIniVinc` sai errado.

## Base externa com o Midaz (`binding.base-externa.example.yaml`)

### O que o cliente configura

- Uma fonte de dados PostgreSQL de **nome de configuração `ccs_base_externa`**, com o modelo de quatro
  tabelas acima (as colunas da tabela "Colunas que o mapeamento lê"). Cada instituição do mesmo cliente
  pode usar a mesma base: o corte por instituição é do filtro descrito abaixo.
- As fontes `plugin_ccs` e `plugin_crm`, como no binding de referência.
- A credencial **do próprio cliente** para gerar (ver "O que o mapeamento não faz").

### O que ele lê

O Midaz é lido como no binding de referência. A base externa entra como segunda fonte (`also`) dos
conjuntos `contas`, `titulares` e `partes`, e o contrato une as duas pela chave `fonte` + id (`midaz` e
`base-externa`), sem fundir fontes. `fonte` só admite esses dois valores (`domain` do contrato): outro rótulo
(`legado`, uma grafia errada) recusa a geração, em vez de ganhar as regras do Midaz em silêncio. Cada leitura da base externa só acontece depois da anterior:

1. `alvo_externa` lê de novo a linha de consulta da tentativa (`plugin_ccs`, só pelo `attemptId`):
   o número da conta (`account_glued`) e a **raiz do CNPJ** (`cnpj_base_part`, 8 posições).
2. `ext_conta` lê `conta` pelo número **e** pela raiz: `numero_conta` em `account_glued` e
   `instituicao_cnpj_base` em `cnpj_base_part`, em qualquer agência. Não entram a conta lançada por
   engano (`excluida_em` preenchida) nem a migrada para o Midaz (`migrada_em` preenchida).
3. `ext_titular`, `ext_titular_encerrado` e `ext_partes` leem `vinculo` só pelas contas de `ext_conta`
   (`conta_id`), e `ext_pessoa_titular` lê `pessoa` só pelos `pessoa_id` dos dois titulares. O titular
   vigente é o vínculo `PRIMARY_HOLDER` sem `data_fim` (`ext_titular`). A conta **sem titular vigente**
   vem de `ext_titular_encerrado`: o vínculo `PRIMARY_HOLDER` das contas de `ext_conta` que `ext_titular`
   não devolveu (`nin`), o que também não duplica a conta que tem o titular antigo e o atual. As duas
   leituras trazem `data_inicio` e `data_fim` do vínculo, que o mapeamento entrega em `titularInicio` e
   `titularFim`. As demais pessoas são os outros vínculos (`ext_partes`). Os dados da conta e da pessoa
   chegam por junte na mesma leitura do vínculo. `ext_titular_anterior` lê, das contas que `ext_titular`
   devolveu (as que têm titular vigente), os vínculos `PRIMARY_HOLDER` **com** `data_fim`: os titulares
   anteriores de uma conta que trocou de titular. É só para detectar, não alimenta `contas`, e o template
   recusa a geração quando um deles cai no período pedido (ver o limite abaixo).

Toda consulta lista as colunas que lê (`select`). A busca usa só a grafia colada do número
(`account_glued`): `numero_conta` é `NUMERIC`, e um texto que não é número (a grafia com hífen) numa
lista `IN` de coluna `NUMERIC` pode fazer o PostgreSQL recusar o comando inteiro.

### O corte pela instituição

A base pode ser compartilhada por mais de uma instituição do mesmo cliente, e duas delas podem ter uma
conta de mesmo número. O que separa as duas é o filtro `instituicao_cnpj_base` em `ext_conta`: a raiz vem
da linha de consulta da tentativa (`cnpj_base_part`, a do participante que o CCS0003 nomeou ou, num
pedido que não nomeia nenhum, a do emissor), e nunca de um valor livre do pedido. O único parâmetro da
geração é o `attemptId`.

As tabelas sem coluna de instituição (`pessoa`, `vinculo` e `conta_identificacao_anterior`) só são lidas
por chaves que vêm, em cadeia, da conta já cortada: `vinculo` por `conta_id` de `ext_conta`, `pessoa`
por `pessoa_id` do vínculo lido. Nenhuma é lida pelo documento nem pelo número do pedido.

Exemplo, duas instituições na mesma base, com a conta `12345` nas duas:

| `conta.id` | `instituicao_cnpj_base` | `numero_conta` | `agencia` |
|---|---|---|---|
| `c-a` | `11111111` | `12345` | `1` |
| `c-b` | `22222222` | `12345` | `7` |

- Pedido da instituição `11111111` pela conta `12345`: `ext_conta` devolve só `c-a`; o vínculo e a
  pessoa lidos são os de `c-a`, e nada de `c-b` entra nas linhas.
- Sem o filtro pela raiz, `ext_conta` devolveria `c-a` e `c-b`, e a conta da outra instituição entraria
  nas linhas e no arquivo. O teste `test_the_external_base_binding_is_caught_without_the_cnpj_root_filter`
  de `tools/test_validate.py` reprova esse mapeamento.

### Conta nos dois cadastros

A conta migrada para o Midaz (`migrada_em` preenchida) é lida só do Midaz, e a lançada por engano
(`excluida_em`) não é lida de lugar nenhum. A consolidação do contrato une pela chave `fonte` +
`instrumentoId` e nunca funde fontes: uma conta que saísse das duas bases sairia duas vezes, e o
template recusa ("mais de um instrumento na agência"). É por isso que o filtro `migrada_em` faz parte do
mapeamento. Dois vínculos `PRIMARY_HOLDER` abertos na mesma conta repetem a chave e recusam a geração, e
o mesmo vale para dois titulares encerrados numa conta sem titular vigente (ver "O que o mapeamento não
faz").

### O que o mapeamento não faz

- **Não corta por instituição sozinho.** O Reporter não aplica o corte da instituição às fontes
  adicionais: elas são lidas "sem escopo". O corte é só o filtro pela raiz do CNPJ de `ext_conta`. A
  raiz vem de uma leitura da linha de consulta cortada apenas pelo `attemptId`, porque o motor não deixa
  uma leitura cortada pela instituição alimentar uma leitura sem escopo. O `attemptId` é o da tentativa
  que o br-ccs gravou; o motor não impede quem gera de pedir um `attemptId` de outra instituição.
- **Um parceiro não gera por este mapeamento.** O plano tem leitura sem corte, e o motor recusa a
  credencial de parceiro com `RPT-0297`. Gera a credencial do próprio cliente ou a de serviço.
- **Não acha a conta pelo número antigo** (`conta_identificacao_anterior` não é lida), e o contrato não
  tem o conjunto das identificações anteriores.
- **Não traduz o papel do vínculo.** `tipo_vinculo` sai como está: `PRIMARY_HOLDER`,
  `LEGAL_REPRESENTATIVE` e `RESPONSIBLE_PARTY`. Outro valor recusa a geração (papel de parte sem mapa).
  O `PRIMARY_HOLDER` de uma parte sai como cotitular (código 2), não como titular (ver a seção de diferenças).
- **O cotitular não chega pela base externa.** No DER, `PRIMARY_HOLDER` é o titular: `ext_titular` lê o vínculo
  vigente e `ext_partes` deixa esse papel de fora (`tipo_vinculo nin [PRIMARY_HOLDER]`). Um segundo `PRIMARY_HOLDER`
  vigente na mesma conta repete a chave de `contas` e recusa a geração, e um papel de cotitular com outro nome não
  tem mapa e recusa o arquivo quando a parte sai no período (papel de parte sem mapa). O código 2 sai, então, só da
  parte `PRIMARY_HOLDER` do cadastro do Midaz (`related_parties`), que o mapeamento lê junto com a base externa. O
  catálogo não define um papel de cotitular para a base externa (**sem fonte**): ele não inventa um nome de papel
  nem traduz outro valor em 2.
- **Conta sem titular vigente.** `ext_titular` lê só o titular vigente (`PRIMARY_HOLDER` sem `data_fim`); a
  conta que não tem um sai pelo titular encerrado (`ext_titular_encerrado`), como o Midaz mantém o titular
  no instrumento. Sem essa leitura a conta não chegaria a `contas`, e o arquivo a daria como a conta sem
  instrumento na agência (`SitCt` 2). O período do titular é o do próprio vínculo (`data_inicio` e
  `data_fim`), com o mesmo corte de período das partes: uma conta aberta cujo titular saiu sem sucessor sai
  com `SitCt` 1 e com o titular que saiu, com o `DtFimVinc` do vínculo quando o fim cai até a referência, e
  uma conta encerrada cujo vínculo de titular terminou antes do encerramento sai com `SitCt` 3 e com o fim
  do vínculo, não o da conta. O vínculo do titular que segue aberto numa conta encerrada, ou que termina
  depois do encerramento, termina no encerramento da conta. Se o vínculo do titular terminou antes do período
  pedido e a conta não está encerrada, o titular não sai, e o efeito depende das outras pessoas: sem nenhuma
  outra pessoa no período, nada sobra e a geração recusa (a divergência c4 acima); com outra parte no
  período (um representante, por exemplo), **não há recusa** e o arquivo sai com `SitCt` 1 só com as partes, sem o titular. O titular que terminou antes do período e que é hoje representante da mesma conta, sem sucessor, sai pelo vínculo de parte que cai no período (`TpVincBDV` 3, com o `DtIniVinc` do vínculo de parte), e não é descartado por ter o documento do titular (decide a fonte `base-externa`, e não haver data no vínculo: com o `titularInicio` vazio, em que a abertura da conta vale pelo início, a resposta é a mesma); com o vínculo de titular também no período, a pessoa sai uma vez, como titular, como no cadastro do Midaz. A conta cujo titular vigente começa depois da referência sai do mesmo modo quando nenhum
  titular anterior tem vínculo encerrado no período; com um, o pedido é recusado (o limite abaixo). **Dois ou mais titulares
  encerrados** numa conta sem titular vigente (a troca de titular e depois o encerramento do vínculo) repetem
  a chave de `contas` (`fonte` + `instrumentoId`, uma linha por instrumento e fonte) e recusam a geração: o
  texto oficial pede, na requisição de período passado, os relacionamentos ativos ou encerrados no período
  pesquisado (observação 4 acima), e informar os dois com os períodos próprios exigiria que o vínculo de
  titular fosse uma linha por vínculo (um conjunto de vínculos de titular, ligado ao instrumento por `fonte` e
  `instrumentoId`, ou o titular encerrado em `partes`) e que o template deixasse de contar uma linha de
  `contas` por instrumento. O mapeamento não escolhe um titular por data; a recusa é a falha fechada (guarde
  o vínculo do titular aberto, como diz o DER). O que cada código de `SitCt` quer dizer é **sem fonte** neste
  manual: o `CCS0004.xsd` só tipa o campo (um dígito) e o Catálogo de Mensagens v5.13 (CCS0004, observações 1
  e 3) diz apenas que ele é preenchido quando a conta não é encontrada e que leva a situação na data fim da
  requisição. O que o fim do vínculo de um titular muda na situação da conta também é sem fonte: o catálogo
  descreve `DtFimVinc` só como a data de término do vínculo.
- **Não informa o titular anterior de uma conta que trocou de titular, e recusa o pedido que o precisaria.** A
  observação 4 do CCS0004 diz, para a requisição de período passado: "todos os relacionamentos ativos ou
  encerrados no período pesquisado devem ser informados" (`Vol_III_v513.txt:6042-6043`). A base externa lê só o
  titular vigente (`ext_titular`) ou, sem vigente, o encerrado (`ext_titular_encerrado`): o titular que saiu e
  teve sucessor não é lido como titular da conta, e numa requisição sobre um período em que ele era o titular a
  resposta sairia sem ele. Por isso o catálogo **detecta o caso e recusa a geração**, em vez de responder
  errado (o produto aprovou a recusa em 2026-12-21): `ext_titular_anterior` lê os vínculos de titular
  encerrados das contas que têm titular vigente (o conjunto `titularesAnteriores`, que não vai ao arquivo), e o template recusa quando um deles cai no período pedido, com o fim do vínculo ou o encerramento da conta, o que vier primeiro, numa conta da agência consultada (`the account had a holder link that ended in the requested period, which this answer does not carry`). Um vínculo encerrado
  fora do período não recusa, e a conta sem titular vigente e com um só titular encerrado continua respondida
  pelo titular encerrado (`ext_titular_encerrado`). **Não há isenção de liminar nesta recusa**: `ext_titular_anterior`
  lê só id, conta, início e fim (`binding.base-externa.example.yaml`), sem o documento do titular anterior, e o
  template recusa antes de decidir o `SitCt`. Com o titular anterior sob liminar, que seria omitido do arquivo (o
  catálogo omite a pessoa sob liminar, como acima), a recusa vem onde a resposta do template seria `SitCt` 4 (todo
  vínculo do período sob liminar), `SitCt` 3 (a conta está encerrada na referência) ou `SitCt` 1 sem ele (há outro vínculo
  livre e a conta segue aberta), na precedência do `SitCt` do template (`template.tpl:158-163`). O que cada código de `SitCt` quer
  dizer segue **sem fonte** neste manual. Outro texto oficial lido: a Resolução BCB 179/2022, art. 3º, parágrafo único: "As instituições devem manter base de dados para atender a solicitações de detalhamento de informações pelo prazo de 10 (dez) anos após a data do término do relacionamento com seus clientes" (`resolucao-bcb-179-2022-ccs.txt:37`). A resposta completa, com o titular da época, **ainda não existe** e é pré-requisito para
  adotar a base externa. O Midaz tem o mesmo limite, sem recusa: o instrumento tem um titular só, que vale pela
  vida da conta, e o anterior só sai se o cliente o guarda como parte relacionada de papel `PRIMARY_HOLDER`, com
  as datas dele. O contrato registra o limite em `titular-anterior-nao-informado` (`knownGaps`). Responder com
  o titular da época pede o histórico de titulares da conta: um conjunto de vínculos de titular com uma linha por
  vínculo e um template que deixe de contar uma linha de `contas` por instrumento. Este documento não o
  constrói.
- **Não limita o vínculo de uma parte ao encerramento da conta.** O fim do vínculo do titular é o do
  vínculo ou o encerramento da conta, o que vier primeiro; o de uma parte (representante, responsável) é só
  o dele. Numa conta encerrada, a parte de vínculo aberto, ou que termina depois do encerramento, sai sem
  `DtFimVinc` (ou com o fim dela), e num período inteiramente depois do encerramento sai só a parte, sem o
  titular. O Midaz sempre saiu assim. É **sem fonte**: o catálogo não diz o que o encerramento da conta faz
  com o vínculo de uma parte. O contrato registra o limite em `parte-sem-limite-do-encerramento`
  (`knownGaps`).
- **Não lê a agência como filtro**: as linhas levam a conta de todas as agências, e o template escolhe a
  consultada, como no binding de referência.

## Cenários exercitados

O rascunho deste documento foi exercitado com dados de teste fictícios, gerando o arquivo e as
linhas de cada cenário e conferindo o XML contra o `CCS0004.xsd` v5.13: todos os que geram arquivo
validam, e os de recusa não geram arquivo. Os cenários da base externa (as linhas da tabela abaixo que começam
por "Base externa") foram exercitados do mesmo modo contra o motor do Reporter, sem nenhuma base real: os que
geram arquivo validam no `CCS0004.xsd`, e os de recusa não geram. O caminho do Midaz (as demais linhas da
tabela) sai com os mesmos bytes de antes da mudança, salvo a conta sem abertura criada depois da referência,
que passou a sair como o arquivo de hoje do br-ccs, sem o titular. Esses cenários são a referência do comportamento
descrito acima:

| Cenário | Resultado |
|---|---|
| Ativa | `SitCt` 1, titular e partes do período |
| Ativa sem período (data corrente) | `SitCt` 1; referência = data de movimento; vínculo que terminou na véspera sai, o que termina na referência sai com `DtFimVinc` |
| Ativa sem abertura informada, agência `" 1 "` | `SitCt` 1; `DtIniVinc` é o dia UTC da criação do instrumento |
| Ativa sem abertura informada, criada depois da referência, com um representante no período | `SitCt` 1 só com o representante: o titular não entra no período, como no arquivo de hoje |
| Sem abertura informada, criada depois da referência, sem parte, titular sob liminar | `SitCt` 4: o vínculo do titular conta para decidir a resposta, como no br-ccs de hoje |
| Sem abertura informada, criada depois da referência, sem parte, titular livre | recusa: a resposta não listaria nenhuma pessoa, como no arquivo de hoje |
| Ativa com liminar parcial | `SitCt` 1; o cotitular bloqueado é omitido |
| Inexistente, outra agência | `SitCt` 2 |
| Inexistente, conta sem instrumento | `SitCt` 2 |
| Inexistente, aberta depois da referência | `SitCt` 2 |
| Encerrada | `SitCt` 3, `DtFimVinc` do titular igual ao encerramento |
| Encerrada sem pessoa no período | `SitCt` 3, sem grupo de pessoa |
| Base externa, conta aberta e titular que saiu sem sucessor, o fim do vínculo no período | `SitCt` 1; o titular sai com `DtIniVinc` e `DtFimVinc` do próprio vínculo |
| Base externa, conta encerrada, vínculo do titular com datas próprias | `SitCt` 3; `DtIniVinc` e `DtFimVinc` do vínculo, e não os da conta |
| Base externa, conta encerrada, vínculo do titular ainda aberto | `SitCt` 3; `DtFimVinc` é o encerramento da conta |
| Base externa, titular que assumiu depois da abertura | `DtIniVinc` é o início do vínculo dele |
| Base externa, conta encerrada, vínculo do titular que termina depois do encerramento | `SitCt` 3; `DtFimVinc` é o encerramento da conta, ainda que a referência passe do fim do vínculo |
| Base externa, só o fim do vínculo do titular, antes do período, conta aberta, com um representante no período | `SitCt` 1 só com o representante, sem o titular |
| Base externa, titular que saiu antes do período, conta aberta, nenhuma outra pessoa no período | recusa: conta sem vínculo no período e não encerrada (c4) |
| Base externa, titular trocado, o vigente começa depois da referência, com um representante no período | recusa: o titular anterior tem vínculo encerrado no período, e a resposta não o traria |
| Base externa, conta que trocou de titular, pedido do período em que o titular anterior tinha o vínculo | recusa: vínculo de titular encerrado no período pedido |
| Base externa, a mesma conta, pedido do período atual (o vínculo anterior terminou antes) | `SitCt` 1 só com o titular vigente, como antes |
| Base externa, conta sem titular vigente e com um só titular encerrado, pedido do período antigo | `SitCt` 1 com o titular da época e o `DtFimVinc` do vínculo, como antes |
| Base externa, dois titulares encerrados e nenhum vigente | recusa: a chave de `contas` se repete na mesma fonte |
| Base externa, conta encerrada, vínculo do titular que começa depois do encerramento (com ou sem fim próprio) | recusa: vínculo do titular com início depois do fim ou do encerramento da conta |
| Base externa, vínculo do titular sem início e com fim antes da abertura da conta, pedido de um período que inclui esse fim | recusa: vínculo do titular com início depois do fim ou do encerramento da conta |
| Base externa, sem abertura e sem início do vínculo do titular | recusa: vínculo do titular sem data de início |
| Base externa, conta sem titular vigente, a titular encerrada é hoje representante, pedido do período do vínculo de representante | `SitCt` 1 com a pessoa como representante (`TpVincBDV` 3) |
| Base externa, o mesmo caso com o início do vínculo de titular vazio (a abertura da conta vale por ele), com ou sem outro representante | `SitCt` 1 com a pessoa como representante (`TpVincBDV` 3), como com o início preenchido |
| Base externa, a mesma conta, pedido do período que cobre os dois vínculos da pessoa | `SitCt` 1 com a pessoa uma vez, como titular |
| Base externa, conta encerrada, vínculo do titular anterior gravado como terminado depois do encerramento, pedido de depois do encerramento | sem recusa: o vínculo terminou no encerramento, antes do período |
| Sob liminar | `SitCt` 4 |
| Dois instrumentos na agência | recusa: a consulta deve resolver exatamente um instrumento |
| Retrato de liminares não capturado | recusa: retrato não capturado para a tentativa |

## Diferenças para o `ccs0004.tpl` do br-ccs de hoje

Referência: `reporter-templates/ccs0004.tpl` do br-ccs (`origin/develop@07a3e457`, sha256 `3ddbf22bcce750aec483c32c381fa258579f00fb6c312a853d3822ee661f002a`).

A comparação leu os dois templates e rodou os dois, no motor do Reporter, com os mesmos dados de teste do cadastro do
Midaz. Cada diferença tem um identificador estável, `(id: ...)`, que testes e ferramentas podem citar. A diferença
**aprovada** é a que o produto aprovou; a **de mecânica** não muda o arquivo de um dado válido. Nenhuma diferença
deste documento está sem aprovação, e a prova byte a byte só sai com erro quando sobra uma.

**Diferença aprovada: o cotitular sai com o código 2.** (id: `cotitular-codigo-2`)

- **Hoje**: o papel `PRIMARY_HOLDER` de uma parte relacionada vira `TpVincBDV` 1 (`ccs0004.tpl:71`). O cotitular de
  uma conta conjunta sai no Grupo Pessoa como titular.
- **Neste documento**: o titular do instrumento é a pessoa de `titulares.documento` e sai com o código 1. Uma parte com
  papel `PRIMARY_HOLDER` que não é o titular do instrumento é o cotitular e sai com `TpVincBDV` 2.
  `RESPONSIBLE_PARTY` e `LEGAL_REPRESENTATIVE` seguem com 3. A parte `PRIMARY_HOLDER` que tem o documento do próprio
  titular não vira cotitular de si mesma: o laço das partes a deixa de fora (`pd != hd`), e o titular sai uma vez, com 1. No template: `template.tpl:91-93` (a
  tradução do papel), `template.tpl:133` (o laço), `template.tpl:126` e `template.tpl:140` (o código impresso).
- **Âncora oficial**: o Dicionário de Domínios do BCB (`Dom20260508.xls`, aba `Dicionário_de_Domínios`,
  linhas 9361-9363) define o domínio `TpVinc` com três valores: 1 "Titular", 2 "Co-Titular" e 3 "Outros
  (procurador, responsável ou representante)". O `TpVincBDV` é desse tipo no `CCS0004.xsd` (`:296`). O Manual do CCS lista os mesmos três tipos de vínculo: titular,
  co-titular e representante, responsável ou procurador (`manual-do-ccs-jul2025.txt:325`).

Outras diferenças, aprovadas ou de mecânica:

- (id: `sitct-2-e-4-pelo-template`) Diferença aprovada: `SitCt` 2 e 4 saem do template. Hoje o br-ccs os decide antes
  de gerar, e o template recusa o 2 e nunca vê o 4 (`ccs0004.tpl:51`, `ccs0004.tpl:98`; no catálogo,
  `template.tpl:158-163` e `template.tpl:176-181`).
- (id: `agencia-escolhida-no-template`) Diferença aprovada: a agência é escolhida no template, e as linhas guardam
  todas as agências. Hoje o cliente do CRM escolhe a agência antes de gerar (`ccs0004.tpl:53`; no catálogo,
  `template.tpl:37-41` e `template.tpl:183`).
- (id: `dados-dos-conjuntos-do-contrato`) Diferença de mecânica: os dados vêm dos conjuntos do contrato: partes em
  conjunto plano, ligadas ao instrumento por `fonte` e `instrumentoId`, e uma `fonte` que prepara várias bases
  (`ccs0004.tpl:22-53`; no catálogo, `template.tpl:23-37` e `template.tpl:133`).
- (id: `conta-consultada-e-agencia-do-alvo`) Diferença de mecânica: "Conta consultada não capturada" virou o campo
  `agencia` obrigatório do alvo; "nenhum instrumento" e "aberta depois do período" viraram `SitCt` 2
  (`ccs0004.tpl:50`; no catálogo, `template.tpl:37`).
- (id: `titular-encerrado-recusado-base-externa`) Diferença aprovada, sem equivalente hoje: com a base externa, o
  pedido de um período em que o titular anterior de uma conta que trocou de titular tinha o vínculo recusa a
  geração (`the account had a holder link that ended in the requested period, which this answer does not carry`,
  `template.tpl:154-157`), em vez de sair sem esse titular. Hoje não existe base externa, e o Midaz tem um titular só
  por conta; com o binding do Midaz o conjunto `titularesAnteriores` fica vazio e nada muda. Âncora oficial: a
  observação 4 do CCS0004 (`Vol_III_v513.txt:6042-6043`) e a Resolução BCB 179/2022, art. 3º, parágrafo único
  (`resolucao-bcb-179-2022-ccs.txt:37`). A resposta completa, com o titular da época, ainda não existe e é
  pré-requisito para adotar a base externa. O produto aprovou esta diferença em 2026-12-21.
- (id: `dia-utc-dos-instantes`) Diferença de mecânica, sem mudança no arquivo: a criação do instrumento (`created_at` do
  Midaz), o encerramento e as datas das partes chegam como instante e valem o **dia UTC**, o mesmo que o `|date` do
  template de hoje escreve, sem exigir a meia-noite UTC (lidos sem `civilDate`); a abertura continua texto; ver a seção
  "Dia UTC dos instantes" (`ccs0004.tpl:75`; no catálogo, `template.tpl:51`).

**Diferença aprovada: a ordem das pessoas segue a chave do conjunto.** (id: `ordem-das-partes`)

- **Hoje**: depois do titular, as pessoas saem na ordem do array `related_parties` do cadastro (`ccs0004.tpl:140`).
- **Neste documento**: `partes` chega consolidada e ordenada pela chave `[fonte, instrumentoId, parteId]`, e o
  `parteId` é o `_id` da parte relacionada no CRM (`template.tpl:134`; `binding.example.yaml`, `contract.yaml`).
  Com os mesmos dados, o XML tem as mesmas pessoas em outra ordem sempre que o array não está na ordem do `_id`
  (conferido: duas partes gravadas com o `_id` maior primeiro). Os dois arquivos validam no `CCS0004.xsd`, que não
  fixa a ordem entre repetições do mesmo grupo.
- **Âncora oficial**: **sem fonte**: nenhum texto lido fixa a ordem das repetições.
- **Aprovação**: o produto aprovou esta diferença em 2026-12-21.

**Diferença aprovada: a resposta negativa termina com uma quebra de linha.** (id: `quebra-de-linha-final-da-negativa`)

- **Hoje**: as respostas `SitCt` 2 e 4 saem do emissor Go do br-ccs (`internal/detail/negative/emitter.go:184-220`), que
  escreve o arquivo até `</DOC>`, sem quebra de linha; o arquivo de referência do br-ccs para o `SitCt` 2 tem 1.352
  bytes (UTF-16BE com BOM).
- **Neste documento**: o template termina com `</DOC>` e uma quebra de linha (`template.tpl:188`), e nenhum passo do
  Reporter a retira: a resposta negativa tem dois bytes a mais (o `\n`). Medido com a prova byte a byte
  (`tools/ccs_parity/`): `SitCt` 2 e `SitCt` 4, com os mesmos dados, só diferem nesse byte. É a mesma diferença que o
  manual do CCS0002 lista para a resposta negativa por pessoa.
- **Âncora oficial**: mecânica, sem regra do BCB por trás; o XML segue válido.
- **Aprovação**: o produto aprovou esta diferença em 2026-12-21.

**Diferença aprovada: a parte sem início recusa a geração, mesmo fora do período.** (id: `parte-sem-documento-ou-inicio`)

- **Hoje**: o template de hoje deixa a parte sem `start_date` fora do período e a geração segue (`ccs0004.tpl:85`); a
  parte sem documento só recusa quando cai no período (`ccs0004.tpl:104`, "bound person document is neither a CPF nor a
  CNPJ"). No fluxo inteiro, antes do template, o cliente do CRM do br-ccs recusa o instrumento que tem uma parte sem
  documento ou sem início legível (`internal/integration/adapters/http/crm/client.go:244-246` e `:248-251`,
  `ErrIncompleteAlias`): nesse caminho o br-ccs de hoje não gera arquivo nenhum, e o catálogo gera quando a parte sem
  documento está fora do período.
- **Neste documento**: `partes.documento` é opcional no contrato (a chave da parte é o id dela, `parteId`), e o template
  recusa a geração só quando a parte iria para o arquivo, a mesma recusa do arquivo de hoje (`bound person document is
  neither a CPF nor a CNPJ`, `template.tpl:116`): **sem diferença** para a parte sem documento, que fora do período não
  trava (cenários `bg` e `bu`) e no período recusa nos dois lados (cenário `bj`). O que continua diferente do arquivo de
  hoje: `partes.inicio` segue obrigatório, e a parte sem início recusa a geração inteira (RPT-0138), ainda que fora do
  período, onde o template de hoje a deixa fora do período e segue (cenário `bp`): sem a data não se sabe se a parte
  está no período.
- **Âncora oficial**: `CNPJ_CPFPessoa` e `DtIniVinc` são `[1..1]` (`Vol_III_v513.txt:6062`, `:6065`). O que fazer com a
  parte que não tem um deles: **sem fonte**.
- **Aprovação**: aprovado pelo produto em 2026-12-21: recusar só quando o dado ruim iria para o arquivo. A parte sem início
  segue recusando.

**Sem diferença: o titular sem nome sai como hoje.** O template do catálogo imprime `<NomPessoa>` do titular como ele
vem, vazio quando o cadastro não tem o nome, o mesmo que o de hoje (`ccs0004.tpl:131`, `template.tpl:126`; cenário `br`,
`IGUAL`). A recusa do titular sem nome é dos documentos por pessoa (CCS0002 e ACCS005). Nos dois lados, o `<NomPessoa>`
vazio não passa no `CCS0004.xsd` (`minLength` 1 do tipo `Nome`, `CCS0004.xsd:506`): o arquivo sai como hoje e o BCB o recusaria. Recusar a
geração aqui, como os documentos por pessoa fazem, é uma regra que este documento ainda não tem: **sem fonte** para o
que o regulador espera de um titular sem nome (`NomPessoa` é `[1..1]`, `Vol_III_v513.txt:6063`).

**Diferença aprovada: os documentos das pessoas chegam canônicos, e uma pessoa sob liminar gravada em outra forma é reconhecida.** (id: `documentos-normalizados`)

- **Hoje**: o template tira só o ponto, a barra, o hífen e o espaço do documento do titular (`ccs0004.tpl:60`) e da parte (`:141`) e compara o resultado, byte a byte, com o documento do retrato de liminares (`under_injunction`, `:56-58`, `:127`, `:142`). O retrato traz o documento canônico do br-ccs: letras em maiúsculas e nada além de letras e dígitos (`Normalize`, `pkg/document/normalize.go:32-47` do br-ccs). O Midaz grava o documento de uma parte como veio e só confere que ele não é vazio (`pkg/mmodel/instrument.go:33`; as buscas por documento "não tiram formatação", `components/ledger/internal/adapters/http/in/instrument_handler.go:299-300`). **Uma pessoa sob liminar gravada com CNPJ alfanumérico em minúsculas não casa com a liminar, e o arquivo de hoje imprime o nome e o documento dela** (`TpPessoa` J, 14 caracteres: o teste de tamanho de `tp_pessoa` não a barra; cenários `cq` e `ct`). Gravada com tab ou espaço sem quebra nas bordas, ou com sublinhado no meio, o documento não tem 11 nem 14 caracteres e **o template de hoje recusa a geração** (`bound person document is neither a CPF nor a CNPJ`, `ccs0004.tpl:103-104`; cenários `cr` e `cs`): aí o arquivo não sai, e o nome não vai ao BCB.
- **Neste documento**: o contrato declara `normalize: alphanumeric` em `liminares.documento`, `contas.titularDocumento`, `titulares.documento` e `partes.documento` (`contract.yaml:174`, `:218`, `:299`, `:334`): o motor os escreve em maiúsculas e só com letras e dígitos antes de o template os ler (`pkg/reporter/contract/populate.go:896-917` do Reporter), e os dois lados de toda comparação do template têm a mesma forma: titular × liminar (`template.tpl:78`, `template.tpl:121`), parte × liminar (`template.tpl:135`) e parte × titular (`pd != hd`, `template.tpl:102`). `contas.titularDocumento` (a decisão de `SitCt` 4, `template.tpl:78`) e `titulares.documento` (o que se imprime, `template.tpl:81`) são o mesmo documento do titular e chegam na mesma forma. O template não limpa mais esses documentos: a cadeia `cut` que o fazia saiu, porque o contrato já os entrega na forma comparada. Só o `documentoParticipante` ainda passa por `cut` (`template.tpl:116`), campo que o contrato não normaliza. A forma é a do `Normalize` do br-ccs e a do ACCS001 (`normalize: alphanumeric`).
  - **Documento bem formado**: nenhum byte muda, e todos os cenários da prova que existiam antes saem como saíam.
  - **Documento mal formado**: a pessoa sob liminar gravada em outra forma é omitida do arquivo (`cq`, `ct`), e a geração que hoje recusa o documento com tab, espaço sem quebra ou sublinhado passa a responder, com a pessoa sob liminar omitida (`cr`, `cs`). A parte sem liminar sai com o `CNPJ_CPFPessoa` canônico, e não como gravado (`cy`), e o documento sem liminar com sublinhado, que hoje recusa a geração, é respondido com o documento canônico (`cz`). Duas partes da mesma pessoa gravadas em formas diferentes seguem como hoje (a chave de `partes` é o id da parte), `cv`.
  - **Base externa**: o mapeamento `binding.base-externa.example.yaml` passa pela mesma normalização, porque o `normalize` é do contrato e vale para toda fonte: a parte que a base grava em minúsculas e que está sob liminar é omitida (cenário `et` em `tools/ccs_parity/externa.go`, conferido pelo teste da ferramenta).
- **Âncora oficial**: a observação 2 do CCS0004 trata da liminar sobre a conta ("Se existir liminar na Instituição que impeça a prestação de informação sobre a conta solicitada, o campo Situação Conta deve ser preenchido…", `Vol_III_v513.txt:6037-6039`); o texto não trata da pessoa vinculada sob liminar nem da forma do documento: **sem fonte**. A omissão da pessoa sob liminar é a regra do template de hoje (a regra de "Pessoa sob liminar", acima).
- **Aprovação**: aprovado pelo produto em 2026-12-22: o contrato normaliza os documentos antes da conferência de liminar, e o
  arquivo muda, em relação ao de hoje, que no caso das minúsculas informa nome e documento de quem está sob liminar.

## Dia UTC dos instantes (exceção temporária)

- **O que sai.** A criação do instrumento (`created_at` do Midaz, `contas.criadoEm`) chega do Mongo como
  instante RFC 3339 e é o `DtIniVinc` do titular quando a abertura não foi informada. O encerramento
  (`closing_date`) e o início e o fim das partes (`start_date`, `end_date`) também são instantes, e valem o dia UTC,
  sem exigir a meia-noite UTC. Este documento não lê instante de exclusão. O contrato declara `metadata.timezone: UTC`, e o motor corta o instante nesse
  fuso: sai o **dia UTC**, o mesmo que o `|date` do template de hoje do br-ccs escreve
  (`ccs0004.tpl:75`). O arquivo sai igual, byte a byte, ao de hoje. O dia do arquivo de hoje é o do fuso
  do processo do worker do Reporter, UTC quando o pod não define TZ, que é o padrão: a comparação byte a
  byte só vale depois de conferir esse fuso.
- **É uma exceção temporária, aceita por paridade com o arquivo atual, e não o cumprimento de uma
  regra.**
- **Fuso: sem fonte.** Nenhum texto oficial lido diz em qual fuso se conta o dia de um instante. A
  Resolução BCB 179/2022 define a data-base como "a data em que ocorrer o evento objeto da informação a
  ser prestada" (`resolucao-bcb-179-2022-ccs.txt:40`), sem dizer o fuso.
- **Dois fusos no mesmo arquivo.** O resto do fluxo de envio do br-ccs (grade de submissão, data de
  movimento, numeração da remessa) conta o dia de Brasília (America/Sao_Paulo). Só o dia destes
  instantes é UTC.
- **Efeito.** O evento entre 21h e 24h de Brasília (00:00 a 03:00 UTC do dia seguinte) sai com o dia
  seguinte. Um evento às 23h de Brasília, que é 02:00 UTC do dia seguinte, sai com o dia seguinte; um
  evento até as 20h59 de Brasília cai no mesmo dia nos dois fusos. Um instrumento sem abertura criado às
  22h30 de 01/03/2026 em Brasília (01:30 UTC de 02/03) sai com `DtIniVinc` 2026-03-02.
- **Se o fuso for trocado.** Passar `metadata.timezone` para `America/Sao_Paulo` faz esses eventos
  saírem com o dia de Brasília, o que altera arquivos já gerados e aceitos: versão **major**, com a
  explicação do que muda para quem já adotou (`CONTRIBUTING.md` do catálogo, seção Versionar). Os testes
  de dia de `tools/test_validate.py`
  (`test_each_ccs_contract_declares_the_timezone_that_cuts_the_crm_instants_on_the_utc_day`) reprovam até que sejam
  atualizados de propósito.
