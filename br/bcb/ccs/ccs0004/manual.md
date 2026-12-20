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
| 3 | Encerrada | Um instrumento na agência, encerrado até a data de referência | A conta, o titular com `DtFimVinc` igual ao encerramento e as demais partes do período |
| 1 | Ativa | Um instrumento na agência, não encerrado até a data de referência | A conta, o titular e as demais partes do período |

Recusas (a geração falha, não sai arquivo):

- sem vínculo no período e conta não encerrada até a referência (divergência com o espelho, c4);
- mais de um instrumento na agência quando o `SitCt` seria 1 ou 3 (o XSD admite várias contas, mas
  o `CNPJBasePart` é um só; para 2 e 4 não há recusa);
- retrato de liminares não capturado, ou bloqueio sem documento legível;
- `NumCtrlIF` ou `NUOp` não carimbados, pedido que não é por conta, período incompleto;
- tipo de conta sem mapa, papel de parte sem mapa, documento que não é CPF nem CNPJ, titular sem
  documento, e `SitCt` 1 que não listaria nenhuma pessoa.

### Datas e agência

- **Referência**: a data fim do pedido; sem período, a data de movimento da tentativa ("data
  corrente"). O período é `[data início, referência]`; sem período, `[referência, referência]`,
  de intervalo fechado.
- **Vínculo do titular**: da abertura da conta (ou da criação do instrumento, se a abertura não foi
  informada) até o encerramento. **Vínculo de parte**: do início ao fim do vínculo. `DtFimVinc` só sai
  quando o fim é até a referência.
- **Pessoa sob liminar** é omitida do arquivo (o CCS0004 não tem situação por pessoa).
- **Agência**: comparada pela forma canônica, sem espaços e como número (`0001` é `1`). Instrumento
  sem agência, ou com agência não numérica, nunca casa: a AgIF do BCB é numérica.
- **TpBDV**: `DEPOSIT` 1, `SAVINGS` 2, `INVESTMENT` 3, `OTHER_FINANCIAL_INVESTMENTS` 4, `NON_RESIDENT`
  5, `PAYMENT` 6. **TpVincBDV**: o titular e `PRIMARY_HOLDER` são 1; `RESPONSIBLE_PARTY` e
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

Esta versão traz só o `binding.example.yaml`, sobre o Midaz. O mapeamento da **base externa** volta como
`binding.base-externa.example.yaml` quando o motor do Reporter aceitar Midaz e a base externa na mesma
geração (`also`, hoje recusado com RPT-0143).

## Modelo de dados da Base externa padrão do CCS (DER)

A instituição que mantém o cadastro de contas e vínculos numa base própria, fora do Midaz, pode
alimentar o CCS0004 por uma **Base externa padrão**, com o modelo abaixo: quatro tabelas, ligadas por
`conta_id` e `pessoa_id`. É o mesmo modelo descrito no manual do CCS0002.

Esta versão do catálogo **não traz o mapeamento de referência** desse modelo para o CCS0004.

O modelo abaixo descreve só as tabelas e colunas, na forma em que foram exercitadas com dados de
teste fictícios. Nada foi verificado contra um PostgreSQL real. Colunas numéricas (`NUMERIC`) chegam
ao Reporter como **texto**.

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
| `data_abertura` | Data de abertura da conta |
| `data_encerramento` | Data de encerramento; vazia na conta aberta |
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
| `data_inicio` | Início do vínculo |
| `data_fim` | Fim do vínculo; vazio no vínculo aberto |
| `excluido_em` | Data em que o vínculo foi lançado por engano e retirado; preenchida, o vínculo não entra na leitura |

O titular vigente de uma conta é o vínculo `PRIMARY_HOLDER` com `data_fim` vazio.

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

É a tabela que serve à busca por conta: o pedido pelo número antigo acha a conta.

### O que o modelo não cobre hoje

- **Número da época.** `contas` tem um número só, e o contrato não tem o conjunto das identificações
  anteriores: o pedido por um número antigo, em conta migrada para o Midaz, responde `SitCt` 2
  (inexistente), e o certo é achar a conta.
- **Troca de titular.** O contrato não tem `titularInicio` nem um papel de titular anterior: o início
  do titular sai como a abertura da conta, o que erra a data quando o titular mudou depois da abertura.
- **Titular sem documento.** `contas.titularDocumento` é obrigatório: uma linha sem ele recusa o
  documento inteiro.
- **Agência.** A base padrão grava `NUMERIC` (`1`) e o Midaz grava texto (`"0001"`); o template compara
  a agência como número, então as duas formas casam, mas a coluna da base padrão deve chegar ao
  binding como texto numérico.
- **Mais de um instrumento na agência** com `SitCt` 1 ou 3 recusa a geração (ver `knownGaps` no
  contrato).

Uma conta migrada para o Midaz só sai certa se o Midaz recebeu a abertura e os vínculos com as
**datas reais**, inclusive os já encerrados. Com a data da migração no lugar da abertura real, o
`DtIniVinc` sai errado.

## Cenários exercitados

O rascunho deste documento foi exercitado com dados de teste fictícios, gerando o arquivo e as
linhas de cada cenário e conferindo o XML contra o `CCS0004.xsd` v5.13 (11 de 11 válidos). Os dois
cenários de recusa não geram arquivo. Esses cenários são a referência do comportamento descrito acima:

| Cenário | Resultado |
|---|---|
| Ativa | `SitCt` 1, titular e partes do período |
| Ativa sem período (data corrente) | `SitCt` 1; referência = data de movimento; vínculo que terminou na véspera sai, o que termina na referência sai com `DtFimVinc` |
| Ativa sem abertura informada, agência `" 1 "` | `SitCt` 1; `DtIniVinc` é o dia UTC da criação do instrumento |
| Ativa com liminar parcial | `SitCt` 1; o cotitular bloqueado é omitido |
| Inexistente, outra agência | `SitCt` 2 |
| Inexistente, conta sem instrumento | `SitCt` 2 |
| Inexistente, aberta depois da referência | `SitCt` 2 |
| Encerrada | `SitCt` 3, `DtFimVinc` do titular igual ao encerramento |
| Encerrada sem pessoa no período | `SitCt` 3, sem grupo de pessoa |
| Sob liminar | `SitCt` 4 |
| Dois instrumentos na agência | recusa: a consulta deve resolver exatamente um instrumento |
| Retrato de liminares não capturado | recusa: retrato não capturado para a tentativa |

## Diferenças para o `ccs0004.tpl` do br-ccs de hoje

- `SitCt` 2 e 4 saem do template. Hoje o br-ccs os decide antes de gerar, e o template recusa o 2
  e nunca vê o 4.
- A agência é escolhida no template, e as linhas guardam todas as agências. Hoje o cliente do CRM
  escolhe a agência antes de gerar.
- Os dados vêm dos conjuntos do contrato: partes em conjunto plano, ligadas ao instrumento por
  `fonte` e `instrumentoId`, e uma `fonte` que prepara várias bases.
- "Conta consultada não capturada" virou o campo `agencia` obrigatório do alvo; "nenhum instrumento"
  e "aberta depois do período" viraram `SitCt` 2.
- A data de encerramento e as datas das partes são dias civis; a abertura continua texto, como o
  template de hoje lê. A criação do instrumento (`created_at` do Midaz) chega como instante e vale o
  **dia UTC**, o mesmo que o `|date` do template de hoje escreve; ver a seção "Dia UTC dos instantes".

## Dia UTC dos instantes (exceção temporária)

- **O que sai.** A criação do instrumento (`created_at` do Midaz, `contas.criadoEm`) chega do Mongo como
  instante RFC 3339 e é o `DtIniVinc` do titular quando a abertura não foi informada. Este documento não
  lê instante de exclusão. O contrato declara `metadata.timezone: UTC`, e o motor corta o instante nesse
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
