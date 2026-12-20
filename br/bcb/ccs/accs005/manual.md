# ACCS005 - Detalhamento de relacionamento por pessoa (arquivo)

> Documento de leitura. Explica o que este regulatório é e o que a instituição precisa
> configurar para gerá-lo. **Não repete o contrato**: campos, formatos, domínios e lacunas
> estão em `contract.yaml`, e é ele que vale.

## O que é

Arquivo do Cadastro de Clientes do Sistema Financeiro Nacional (CCS) com que o participante
**responde a um pedido de detalhamento por CPF/CNPJ** (CCS0001) quando a resposta **não cabe na
mensagem CCS0002**: os bens, direitos e valores da pessoa consultada no período pedido, como
titular ou como vinculada, com os vinculados de cada um.

O Banco Central define o ACCS005 como o arquivo "enviado pelas IF com a resposta de uma solicitação
de detalhamento", usado "quando a resposta da solicitação de detalhamento é muito grande e não cabe
numa mensagem CCS0002" (`leiautes-arquivos-mensagens-ccs-v1.2.5.txt:578-579`). A Orientação Técnica
dá à instituição a escolha entre sequenciar a mensagem ou enviar a resposta no ACCS005
(`orientacao-tecnica-ccs-v1.1.10.txt:538-543`). O leiaute é o do item 2.3.5 dos Leiautes de Arquivos
e Mensagens (`leiautes-arquivos-mensagens-ccs-v1.2.5.txt:577-629`) e o esquema é o `ACCS005.xsd` do
Banco Central.

## Gêmeo do CCS0002

O ACCS005 é a **forma arquivo do mesmo pedido** do CCS0002 (`br.bcb.ccs.ccs0002`). A resposta é uma
só, em dois formatos possíveis, e por isso os dois documentos são gêmeos:

- **Mesma tentativa.** O br-ccs gera o ACCS005 com o **mesmo `attemptId`** do CCS0002 que não coube.
  As linhas (`GET /v1/regulatory/reports/{id}/rows`) são as mesmas, e o br-ccs pode conferi-las de novo.
- **Mesmos conjuntos e mesmas chaves.** Os dois contratos declaram os mesmos conjuntos (`alvo`,
  `cabecalho`, `liminares`, `contas`, `partes`), campo a campo, com as mesmas chaves de consolidação.
  Do bloco `parameters:` do contrato em diante, os dois arquivos são idênticos.
- **Mesmo binding.** O mapeamento de referência é o mesmo; só a linha `contract:` muda. Quem altera
  um conjunto num dos contratos tem de aplicar a mesma mudança no outro e subir a versão dos dois.
- **Só o envelope muda.** O arquivo não leva `NUOp` nem `NumCtrlIF`, que são da mensagem; leva o
  cabeçalho de arquivo (`BCARQ`, com `NomArq` e `NumRemessaArq`) e as repetições `Repet_CCS0005_BDV` e
  `Repet_CCS0005_Vincd`.

Este manual é próprio do ACCS005, e não um apontamento para o do CCS0002, porque cada documento é
entregue ao cliente com o seu manual. Onde o assunto é comum, ele se repete aqui de propósito.

## Quem pede e o que fica fora

O pedido vem do **br-ccs**, numa passada só: ele grava a tentativa de despacho na base dele, gera
este documento com o `attemptId` e lê as linhas geradas antes de decidir se envia o arquivo. O
documento não recebe CPF/CNPJ, agência nem conta como parâmetro: a pessoa consultada e a data de
movimento vêm das visões que o br-ccs grava para a tentativa.

Por isso os conjuntos `contas` e `partes` trazem **todos os candidatos, sem filtro de período**.
Quem filtra pelo período e exclui as partes fora da janela é o template.

O que continua sendo do br-ccs, e não deste documento: a decisão da resposta negativa, o cruzamento
com o espelho do CCS, a escolha entre a mensagem e o arquivo, o número de remessa (`NumRemessaArq`)
e o `NumCtrlCCSOr` do pedido que a resposta atende.

### Quando o arquivo é o caminho

A mensagem CCS0002 tem o bloco `SISMSG` limitado a 30.000 bytes
(`catalogo-v513/Vol_III_v513.txt:616`, `:620`). O Catálogo de Serviços descreve o ACCS005 como o
arquivo gerado em resposta ao CCS0001 "quando a resposta não couber na mensagem CCS0002"
(`catalogo-v513/Vol_V_v513.txt:322-323`). A tabela de erros do CCS traz o inverso: `ECCS0049`,
"Utilizar msg CCS0002 para detalhamento menor que 30K"
(`leiautes-arquivos-mensagens-ccs-v1.2.5.txt:1086`). O erro indica que, abaixo desse tamanho, o
caminho é a mensagem; a decisão de qual formato enviar é do br-ccs.

## O arquivo: leiaute e regras do BCB

O arquivo tem o cabeçalho de controle `BCARQ` (`IdentdEmissor`, `IdentdDestinatario`, `NomArq`,
`NumRemessaArq`) e o corpo `SISARQ`, com a raiz `CCSArqInfDettRelctPessoa`
(`leiautes-arquivos-mensagens-ccs-v1.2.5.txt:115-132`, `:137-148` e `:596-629`). As observações do BCB para o
ACCS005 (`leiautes-arquivos-mensagens-ccs-v1.2.5.txt:581-592`) e como o template as cumpre:

| Obs. do BCB | O que o BCB diz | O que o template faz |
|---|---|---|
| 1 (`:582`) | `NomArq` é fixo como "ACCS005" | Imprime `ACCS005` |
| 2 (`:583-584`) | Pessoa consultada que **não** é a titular: o Grupo Vinculado contém apenas o titular | O vínculo da pessoa consultada vai no BDV, e o Grupo Vinculado traz só o titular |
| 3 (`:585-587`) | Pessoa consultada que **é** a titular: o Grupo Vinculado contém todas as pessoas vinculadas ao BDV, exceto o vínculo de titularidade | O Grupo Vinculado lista as partes vinculadas no período, menos o próprio titular; sem nenhuma, a repetição não sai |
| 4 (`:588-590`) | Pessoa consultada sob decisão judicial: `SitInfDettPessoa` preenchido e Grupo Participante não informado | `SitInfDettPessoa` 01 e nenhum Grupo Participante |
| 5 (`:591-592`) | Pessoa vinculada sob decisão judicial: `SitInfDettVincd` preenchido e Grupo Pessoa Vinculada não informado | `SitInfDettVincd` 01 e nenhum Grupo Pessoa Vinculada; o BDV permanece |

A numeração é a do item 2.3.5 dos Leiautes, e não a das observações do CCS0002.

**Pessoa consultada sem BDV no período.** O template imprime um grupo BDV só com `SitInfDettPessoa`:
01 se a pessoa está sob liminar, 02 caso contrário. Esse ramo existe para a geração terminar e as
linhas poderem ser lidas. Não é esperado neste documento: a decisão de uma resposta negativa é do
br-ccs.

**Conta de pagamento.** A conta de pagamento sai em `CtPgto` e as demais em `CtCli`; o esquema
`ACCS005.xsd` (v4) admite um ou outro, nunca os dois
(`pkg/bacenlayout/schema/v4/ACCS005.xsd:55-58`, br-ccs `origin/develop@07a3e457`). O texto dos
Leiautes v1.2.5 lista só `CtCli` (`leiautes-arquivos-mensagens-ccs-v1.2.5.txt:608`): o `CtPgto` vem
do esquema, não do documento de 2008.

### Número de remessa (`NumRemessaArq`)

Os Leiautes definem o número de remessa como `YYYYMMDDXXXX`, 12 caracteres
(`leiautes-arquivos-mensagens-ccs-v1.2.5.txt:973-978`). Para o ACCS005, a Orientação Técnica
(versão 1.1.10) tirou a exigência de sequência: o número "possui a mesma lei de formação
AAAAMMDD + 4 dígitos" e "não precisa ser incrementado sequencialmente, basta que seja único para o
dia (AAAAMMDD)" (`orientacao-tecnica-ccs-v1.1.10.txt:551-555`). O contrato valida os 12 dígitos
(`cabecalho.numRemessaArq`, `^[0-9]{12}$`); **quem cunha o número é o br-ccs**, e o template recusa
gerar sem ele.

## Codificação e BOM

**Regra do BCB.** Os arquivos e as mensagens do CCS têm, "obrigatoriamente, codificação Unicode
UTF-16BE" (`orientacao-tecnica-ccs-v1.1.10.txt:843`). O Catálogo de Mensagens admite, como
**opção**, o Byte Order Mark nos dois primeiros bytes: "Opcionalmente, para os dois primeiros
bytes das mensagens, poderá ser utilizado o Byte Order Mark (BOM) para o Unicode UTF-16 BE, que
corresponde a #xFEFF" (`catalogo-v513/Vol_III_v513.txt:384-385`). Esse trecho é do Catálogo de
Mensagens (Vol. III, "Codificação das Mensagens"), não dos Leiautes de Arquivos do CCS; o BCB não
diz, nos documentos do CCS lidos para este catálogo, que o BOM seja obrigatório.

**O que o Reporter faz.** O template começa com o marcador
`{# reporter:output-encoding=utf-16be #}`. Com ele, o Reporter converte o resultado para UTF-16BE
**e grava o BOM `FE FF`** na frente do arquivo (`pkg/reporter/pongo/encode.go:38-39`, reporter
`origin/develop@03fa068a`). Por isso o texto do template, no repositório, está em UTF-8 **sem BOM**
e sem `\r` (zero `CR`); o BOM e os dois bytes por caractere só existem no arquivo gerado. O prólogo
`<?xml version="1.0"?>` fica sem `encoding`, como no exemplo dos Leiautes.

O que a instituição faz com o arquivo gerado (compactar em `.zip` com um único `.XML` dentro e
enviá-lo) é do br-ccs e do canal de envio, não deste documento
(`orientacao-tecnica-ccs-v1.1.10.txt:846-849`).

## Dia UTC dos instantes (exceção temporária)

- **O que sai.** A criação do cadastro da conta (`created_at` do Midaz, `contas.criacao`) chega do Mongo
  como instante RFC 3339 e é o `DtIni` da conta quando não há abertura. Este documento não lê instante
  de exclusão. O contrato declara `metadata.timezone: UTC`, e o motor corta o instante nesse fuso: sai o
  **dia UTC**, o mesmo que o `|date` do template de hoje do br-ccs escreve (`accs005.tpl:88`). O
  arquivo sai igual, byte a byte, ao de hoje. O dia do arquivo de hoje é o do fuso do processo do worker
  do Reporter, UTC quando o pod não define TZ, que é o padrão: a comparação byte a byte só vale depois
  de conferir esse fuso.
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
  evento até as 20h59 de Brasília cai no mesmo dia nos dois fusos. Uma conta sem abertura criada às
  22h30 de 01/03/2026 em Brasília (01:30 UTC de 02/03) sai com `DtIni` 2026-03-02.
- **Se o fuso for trocado.** Passar `metadata.timezone` para `America/Sao_Paulo` faz esses eventos
  saírem com o dia de Brasília, o que altera arquivos já gerados e aceitos: versão **major**, com a
  explicação do que muda para quem já adotou (`CONTRIBUTING.md` do catálogo, seção Versionar). Os testes
  de dia de `tools/test_validate.py`
  (`test_each_ccs_contract_declares_the_timezone_that_cuts_the_crm_instants_on_the_utc_day`) reprovam até que sejam
  atualizados de propósito.

## O que o cliente configura

O binding de referência (`binding.example.yaml`) lê duas fontes:

| Fonte | O que é | O que fornece |
|---|---|---|
| `plugin_ccs` | PostgreSQL do br-ccs | A pessoa consultada, o cabeçalho do pedido, a data de movimento e o retrato de liminares da tentativa |
| `plugin_crm` | MongoDB do CRM do Midaz (uma organização por geração) | Os titulares (`holders`) e os instrumentos (`aliases`), com as partes relacionadas de cada um |

O caminho é por pessoa: documento consultado, titulares, instrumentos dos titulares; e o documento
consultado como parte relacionada de outros instrumentos. As duas listas se unem, uma conta uma vez
só, com todas as partes de cada instrumento. Instrumento e titular excluídos logicamente não entram.

Cada leitura é filtrada **na fonte**, encadeada à pessoa consultada. Uma conta que aparece em mais
de uma fonte se une pelo número como gravado, com a agência igual nas fontes; as lacunas dessa união
estão em `knownGaps` no contrato (`chave-de-conta-entre-fontes`, `conta-sem-numero`).

Fica no snapshot da geração, e não na purga do br-ccs, o dado pessoal da resposta (documentos e
nomes de titulares e partes e o retrato de liminares): ver `dado-pessoal-no-snapshot`.

## Modelo de dados da Base externa padrão do CCS (DER)

A instituição que mantém o cadastro de contas e vínculos numa base própria, fora do Midaz, pode
alimentar o ACCS005 (e o CCS0002, que lê o mesmo modelo) por uma **Base externa padrão**, com o
modelo abaixo. É o modelo que o Reporter espera quando a conta vem dessa base: quatro tabelas,
ligadas por `conta_id` e `pessoa_id`.

Esta versão do catálogo **não traz o mapeamento de referência** para essa base; ele entra em versão
posterior. O modelo abaixo descreve só as tabelas e colunas, na forma em que foram exercitadas com
dados de teste fictícios. Nada foi verificado contra um PostgreSQL real.

Colunas numéricas (`NUMERIC`) chegam ao Reporter como **texto**: a agência `1` e o número `2002`
saem como `"1"` e `"2002"`.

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
| `instituicao_cnpj_base` | Os 8 primeiros dígitos do CNPJ da instituição (a raiz); o contrato imprime só esses 8 |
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

O titular vigente de uma conta é o vínculo `PRIMARY_HOLDER` com `data_fim` vazio. Na leitura, os
vínculos trazem junto, por junção na fonte, as colunas da conta e da pessoa (`conta` por `conta_id`
e `pessoa` por `pessoa_id`), para que os filtros valham sobre elas.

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

Serve à busca por conta (CCS0004): o pedido pelo número antigo acha a conta. O contrato do ACCS005
(como o do CCS0002) tem um número só por conta, e ainda não imprime o número da época num período
antigo.

### O que o modelo não cobre hoje

- **Número da época.** `contas` tem um número só: um período antigo imprime o número atual.
- **Troca de titular.** O contrato não tem `titularInicio` nem um papel de titular anterior: o início
  do titular sai como a abertura da conta, o que erra a data quando o titular mudou depois da abertura.
- **Titular sem documento.** `contas.titularDocumento` é obrigatório: uma linha sem ele recusa o
  documento inteiro.
- **Agência.** A base padrão grava `NUMERIC` (`1`) e o Midaz grava texto (`"0001"`): as duas formas
  passam no XSD, mas o arquivo pode sair com grafias diferentes entre as duas fontes.

Uma conta migrada para o Midaz só sai certa se o Midaz recebeu a abertura e os vínculos com as
**datas reais**, inclusive os já encerrados. Com a data da migração no lugar da abertura real, o
`DtIni` sai errado.
