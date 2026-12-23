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

## Diferenças para o `accs005.tpl` do br-ccs de hoje

Referência: `reporter-templates/accs005.tpl` do br-ccs (`origin/develop@07a3e457`, sha256 `c914614716e408c5d35e6c8d67aa44eccc840be010bcfc41eb3ff0f2ce65ee47`).

A comparação leu os dois templates e rodou os dois, no motor do Reporter, com os mesmos dados de teste. Cada diferença
tem um identificador estável, `(id: ...)`, que testes e ferramentas podem citar; o manual do CCS0002 usa o mesmo
identificador para a mesma diferença. A diferença **aprovada** é a que o produto aprovou; a **de mecânica** não muda o
arquivo de um dado válido. Nenhuma diferença deste documento está sem aprovação, e a prova byte a byte só sai com erro
quando sobra uma.

**Diferença aprovada: o cotitular sai com o código 2.** (id: `cotitular-codigo-2`)

- **Hoje**: o papel `PRIMARY_HOLDER` de uma parte relacionada vira `TpVinc` 1 (`accs005.tpl:63`). O cotitular de uma
  conta conjunta sai como titular no Grupo Vinculado do titular e, quando ele é a pessoa consultada, com
  `TpVincBDV` 1.
- **Neste documento**: o titular do instrumento é a pessoa de `contas.titularDocumento` e sai com o código 1 (o
  `TpVincBDV` do titular consultado e o `TpVinc` do titular no Grupo Vinculado de quem não é titular). Uma parte
  com papel `PRIMARY_HOLDER` que não é o titular do instrumento é o cotitular e sai com 2: o `TpVinc` dela no
  Grupo Vinculado do titular e, quando ela é a pessoa consultada, o `TpVincBDV`. `RESPONSIBLE_PARTY` e
  `LEGAL_REPRESENTATIVE` seguem com 3. A parte `PRIMARY_HOLDER` que tem o documento do próprio titular não vira
  cotitular de si mesma: o laço do Grupo Vinculado a deixa de fora (`pd != hd`), e quando o titular é a pessoa
  consultada o caso é o do titular, com `TpVincBDV` 1. No template: `template.tpl:34-36` (a tradução do papel),
  `template.tpl:189` (o laço), `template.tpl:191` (a exclusão do titular), `template.tpl:198` e `template.tpl:215` (o código impresso) e `template.tpl:181` e
  `template.tpl:228` (o código 1 do titular).
- **Observações 2 e 3 do ACCS005**: continuam valendo. "se a pessoa consultada não for a titular do
  Bem/Direito/Valor, o Grupo Vinculado deve conter apenas o titular;" (`leiautes-arquivos-mensagens-ccs-v1.2.5.txt:582-583`):
  quando a consultada é o cotitular, o Grupo Vinculado leva só o titular, com `TpVinc` 1, e nenhum outro
  cotitular. Quando a consultada é a titular, o Grupo Vinculado leva todas as pessoas vinculadas, o cotitular entre
  elas, "exceto o vínculo de titularidade" (`leiautes-arquivos-mensagens-ccs-v1.2.5.txt:584-586`).
- **Âncora oficial**: o Dicionário de Domínios do BCB (`Dom20260508.xls`, aba `Dicionário_de_Domínios`,
  linhas 9361-9363) define o domínio `TpVinc` com três valores: 1 "Titular", 2 "Co-Titular" e 3 "Outros
  (procurador, responsável ou representante)". O `TpVincBDV` e o `TpVinc` são desse mesmo tipo no `ACCS005.xsd` (`:59`, `:82`). O Manual do CCS lista os mesmos três tipos de vínculo: titular,
  co-titular e representante, responsável ou procurador (`manual-do-ccs-jul2025.txt:325`).

**Diferença aprovada: o `NumRemessaArq` vazio recusa a geração.** (id: `numremessaarq-obrigatorio`)

- **Hoje**: o template imprime o `NumRemessaArq` do cabeçalho do pedido sem conferir que ele existe
  (`accs005.tpl:140`); um número vazio sai como `<NumRemessaArq></NumRemessaArq>`.
- **Neste documento**: o template recusa a geração sem o número (`template.tpl:14`, "file remittance number not
  stamped for this detail request"), e o contrato o valida em 12 dígitos (`cabecalho.numRemessaArq`).
- **Âncora oficial**: o `NumRemessaArq` do `BCARQ` é obrigatório: `<NumRemessaArq> Número Remessa Arquivo X`
  (`leiautes-arquivos-mensagens-ccs-v1.2.5.txt:147`). Ver também "Número de remessa (`NumRemessaArq`)".

**Diferença de mecânica, sem mudança no arquivo: o dia dos instantes é o UTC de hoje.** (id: `dia-utc-dos-instantes`)

- **Hoje**: o `|date` escreve o dia do `created_at`, do `closing_date` e do `start_date` e `end_date` das partes no
  fuso do processo do worker do Reporter, UTC quando o pod não define TZ (`accs005.tpl:88`).
- **Neste documento**: `metadata.timezone: UTC` corta o instante no mesmo dia, o do encerramento e o das datas das
  partes também, lidos sem `civilDate`, que recusaria o instante fora da meia-noite UTC (`template.tpl:61`). É exceção
  temporária, e o fuso é **sem fonte**: ver a seção "Dia UTC dos instantes (exceção temporária)".

**Diferença de mecânica, sem mudança no arquivo: os dados vêm dos conjuntos do contrato.** (id: `dados-dos-conjuntos-do-contrato`)

- **Hoje**: o template lê as visões do br-ccs e o CRM aninhado, `plugin_ccs.*` e `plugin_crm.aliases` com as
  `related_parties` dentro de cada instrumento (`accs005.tpl:19-37`, `accs005.tpl:147`, `accs005.tpl:179`).
- **Neste documento**: lê os conjuntos `alvo`, `cabecalho`, `liminares`, `contas` e `partes`, com as datas como
  `AAAA-MM-DD` comparadas como inteiros e as partes num conjunto plano ligado à conta (`template.tpl:20-21`,
  `template.tpl:44-59`). Com os mesmos dados de um dado válido, o XML sai igual.
- **Âncora oficial**: mecânica, sem regra do BCB por trás.

**Diferença aprovada: o template lê as contas candidatas sem filtro de período, e só o BDV que sai recusa por dado.** (id: `contas-candidatas-sem-filtro-de-periodo`)

- **Hoje**: o br-ccs entrega só os instrumentos que ele decidiu, e o template recusa por dado qualquer instrumento
  recebido: tipo de conta sem mapa, agência ou conta que o tipo exige, papel sem mapa, pessoa consultada ausente do
  instrumento ou repetida nele (`accs005.tpl:106-120`).
- **Neste documento**: `contas` e `partes` trazem todas as candidatas, sem filtro de período (seção "Quem pede e o
  que fica fora"). As recusas de dado valem só para o BDV que sai, isto é, o que cai no período
  (`template.tpl:122-136`, a condição em `template.tpl:125`): uma conta fora do período não imprime e não recusa. A
  recusa "consulted person not found in relationship instruments" (`accs005.tpl:116`) deixa de existir, porque o
  instrumento sem a pessoa consultada não imprime BDV. O arquivo de uma resposta que sai é o mesmo.
- **Âncora oficial**: mecânica de leitura, sem regra do BCB por trás.

**Diferença de mecânica, sem equivalente hoje: o vínculo do titular com datas próprias existe só na base externa.** (id: `vinculo-do-titular-base-externa`)

- **Hoje**: não existe base externa. O titular vale pela vida da conta: começa na abertura e termina no
  encerramento (`accs005.tpl:87-93`).
- **Neste documento**: `titularInicio` e `titularFim`, que só o mapeamento da base externa preenche, valem no lugar
  das datas da conta (`template.tpl:63-73`), com a recusa `holder link starts after its end or after the account
  closing` (`template.tpl:127`). No cadastro do Midaz as duas ficam vazias e o arquivo sai como sempre saiu.
- **Âncora oficial**: **sem fonte**; ver "O vínculo do titular no arquivo".

**Diferença aprovada, sem equivalente hoje: o vínculo de titular encerrado no período recusa a geração, só com a base externa.** (id: `titular-encerrado-recusado-base-externa`)

- **Hoje**: não existe base externa. O titular vale pela vida da conta, e o cadastro do Midaz não tem vínculo de
  titular com fim.
- **Neste documento**: com o binding da base externa, o vínculo de titular encerrado que cai no período pedido e que `contas` não traz como titular daquela conta recusa a geração, em vez de a resposta sair errada: se é da pessoa consultada (`consulted person was the holder through a holder link that ended in the requested period, which this answer does not carry`), ela sairia com a situação 02; se a conta está na resposta (`the account had a holder link that ended in the requested period, which this answer does not carry`), ela sairia sem o titular da época (`template.tpl:111-116`). O fim do vínculo é o dele ou o encerramento da conta, o que vier primeiro, e fora do período, ou com a pessoa consultada sob liminar, o arquivo sai como antes. Com o binding do Midaz o conjunto `titularesEncerrados` fica vazio e nada muda.
- **Âncora oficial**: a Resolução BCB 179/2022, art. 3º, parágrafo único (`resolucao-bcb-179-2022-ccs.txt:37`), manter a
  base para atender detalhamentos por 10 anos após o término do relacionamento, e a observação 4 do CCS0004
  (`Vol_III_v513.txt:6042-6043`). O que o ACCS005, que é a forma arquivo da resposta do CCS0002, espera de um vínculo encerrado no período: **sem fonte**. A resposta
  completa, com o titular da época, ainda não existe e é pré-requisito para adotar a base externa.
- **Aprovação**: o produto aprovou esta diferença em 2026-12-21.

**Diferença aprovada: a ordem das contas e dos vinculados segue os ids do instrumento e da parte.** (id: `ordem-das-contas-e-partes`)

- **Hoje**: os BDVs saem na ordem em que o br-ccs entrega os instrumentos, e os vinculados na ordem do array
  `related_parties` do cadastro (`accs005.tpl:147`, `accs005.tpl:179`).
- **Neste documento**: os conjuntos chegam consolidados e ordenados pela chave, como texto: as contas pelo id do
  instrumento (`instrumentoId`) e as partes pelo id do instrumento e pelo id da parte (`parteId`) (`template.tpl:158`,
  `template.tpl:189`; chaves em `contract.yaml`). O `_id` do instrumento e o da parte são UUID v7, gerados quando o
  instrumento é criado e quando a parte é cadastrada ou acrescentada ao fim da lista (`create-instrument.go:54`,
  `create-instrument.go:100-108` e `update-instrument.go:75-106`, `midaz origin/develop@f57fb2d1b`), então a ordem dos ids é
  a da criação e a da lista do cadastro: com o cadastro entregue nessa ordem, o XML tem os grupos na ordem de hoje
  (cenário `b`, que só difere pelo código do cotitular). A ordem só difere quando a fonte entrega os instrumentos, ou as partes de um
  instrumento, fora da ordem dos ids (cenários `gf` e `gh`): os mesmos grupos saem em outra ordem. As linhas da base externa
  também saem na ordem dos ids dela (`conta.id` e `vinculo.id`), e o que ela entrega fora dessa ordem é da mesma natureza.
  O `ACCS005.xsd` não fixa a ordem entre repetições do mesmo grupo.
- **Âncora oficial**: **sem fonte**: nenhum texto lido fixa a ordem das repetições.
- **Aprovação**: o produto aprovou esta diferença em 2026-12-22: a ordem pelos ids do instrumento (`instrumentoId`) e da parte (`parteId`). A ordem pela chave do conjunto, por agência e número, tinha sido aprovada em 2026-12-21, e a chave mudou.

**Diferença aprovada: sem relacionamento no período, o arquivo sai com a situação 02.** (id: `negativa-sem-relacionamento`)

- **Hoje**: o template recusa sem nenhum instrumento (`accs005.tpl:37`, "no relationship instruments for this
  request") e com instrumentos mas nenhum BDV no período (`accs005.tpl:134`, "no relationship in the requested
  period"). O br-ccs não tem emissor negativo do ACCS005: a resposta por arquivo só se pede quando a mensagem
  CCS0002 não coube, e a negativa do CCS0002 sai da mensagem.
- **Neste documento**: o template não recusa: emite um `Repet_CCS0005_BDV` com um `Grupo_CCS0005_BDV` só com o
  `SitInfDettPessoa` 02 (`template.tpl:152-157`), para que a geração termine e as linhas existam. O XML validou no
  `ACCS005.xsd`. Este ramo não é esperado em uso: o ACCS005 só é pedido quando o CCS0002 não coube.
- **Âncora oficial**: a repetição de BDV é obrigatória no arquivo e a situação é opcional
  (`leiautes-arquivos-mensagens-ccs-v1.2.5.txt:601`, `:603`); o domínio `SitInfDett` tem 02 "Relacionamento
  Inexistente" (`Dom20260508.xls`, aba `Dicionário_de_Domínios`, linha 7131). Se o ACCS005 pode levar a situação 02
  como resposta: **sem fonte**.
- **Aprovação**: o produto aprovou esta diferença em 2026-12-21.

**Diferença aprovada: sem relacionamento no período e a pessoa consultada sob liminar, o arquivo sai com a situação 01.** (id: `negativa-sob-liminar`)

- **Hoje**: os mesmos dois casos recusam (`accs005.tpl:37`, `accs005.tpl:134`). Com BDV no período e a pessoa
  consultada bloqueada, o template de hoje já emite o 01 em cada BDV (`accs005.tpl:152-153`): isso não muda.
- **Neste documento**: sem BDV no período, o template emite o 01 quando a pessoa consultada está no retrato de
  liminares, e o 02 quando não está (`template.tpl:155`). Com BDV no período e a pessoa bloqueada, emite o 01 em cada
  BDV, como hoje (`template.tpl:162-164`).
- **Âncora oficial**: a observação 4 do ACCS005: "caso a IF esteja impedida de enviar informações sobre a pessoa
  consultada, em virtude da existência de decisão judicial, o campo Situação Informação Detalhamento Pessoa deve ser
  preenchido e o Grupo Participante não deve ser informado" (`leiautes-arquivos-mensagens-ccs-v1.2.5.txt:588-590`).
  O valor 01 é o "Liminar" do domínio `SitInfDett` (`Dom20260508.xls`, aba `Dicionário_de_Domínios`, linha 7130).
- **Aprovação**: o produto aprovou esta diferença em 2026-12-21.

**Diferença aprovada: o titular sem nome recusa o BDV que sai.** (id: `titular-sem-nome`)

- **Hoje**: o titular sem nome sai com `<NomPessoa>` vazio (`accs005.tpl:172`, `accs005.tpl:221`).
- **Neste documento**: o template recusa (`relationship instrument without the holder's name`, `template.tpl:127`) só
  quando o BDV sai, isto é, quando a conta aparece na resposta (no período, para a pessoa consultada). O titular sem
  nome de uma conta que não sai (fora do período, ou de outra pessoa) não recusa nada; `contas.titularNome` é opcional
  no contrato. A prova byte a byte confere os dois casos (cenários `bq` e `bs`).
- **Âncora oficial**: `NomPessoa` e `NomPessoaVincd` são obrigatórios no arquivo (`leiautes-arquivos-mensagens-ccs-v1.2.5.txt:610`, `:619`). O que a instituição faz com um titular sem nome: **sem fonte**.
- **Aprovação**: aprovado pelo produto em 2026-12-21: o dado ruim só recusa quando iria para o arquivo.

**Diferença aprovada: a parte sem início recusa a geração, e a parte sem documento recusa só quando iria para o arquivo.** (id: `parte-sem-documento-ou-inicio`)

- **Hoje**: o template de hoje deixa a parte sem `start_date` fora do período e a geração segue (`accs005.tpl:95`), e
  imprime a parte sem documento com `<CNPJ_CPFPessoaVincd>` vazio quando ela está no período
  (`accs005.tpl:189`); fora do período não a imprime e a geração segue. No fluxo inteiro, antes do template, o cliente do CRM
  do br-ccs recusa o instrumento que tem uma parte sem documento ou sem início legível
  (`internal/integration/adapters/http/crm/client.go:244-246` e `:248-251`, `ErrIncompleteAlias`): nesse caminho o br-ccs
  de hoje não gera arquivo nenhum, e o catálogo gera quando a parte está fora do período.
- **Neste documento**: `partes.documento` é opcional no contrato, e o template recusa a geração só quando a parte iria
  para o arquivo: o titular é a pessoa consultada, ela não está sob liminar e o vínculo da parte cruza o período
  (`linked person without a document in the requested period`, `template.tpl:130`). A parte sem documento fora do período, a
  conta em que a pessoa consultada é uma parte e não o titular (o Grupo Vinculado leva só o titular, e a parte sem
  documento não é impressa) e a conta da pessoa sob liminar não recusam, e o arquivo sai igual ao de hoje (cenários
  `bf`, `bh`, `bk` e `bl`, `IGUAL`), e duas partes sem documento do mesmo papel e início, fora do período, saem as duas, como hoje (cenário
  `bm`, `IGUAL`), porque a parte é uma linha pelo id dela e o documento não é chave, com o binding do Midaz e com a base
  externa.
  O que continua diferente do arquivo de hoje: (1) a parte sem documento no período recusa onde o template de hoje imprime o
  documento vazio (cenário `bi`); (2) `partes.inicio` segue obrigatório, e a parte sem início recusa a geração
  inteira (RPT-0138), ainda que fora do período, onde o template de hoje a deixa fora do período e segue (cenário `bo`):
  sem a data não se sabe se a parte está no período.
- **Âncora oficial**: `CNPJ_CPFPessoaVincd` e `DtIniVinc` são obrigatórios no arquivo (`leiautes-arquivos-mensagens-ccs-v1.2.5.txt:618`, `:620`). O que fazer com a parte que não tem um deles: **sem fonte**.
- **Aprovação**: aprovado pelo produto em 2026-12-21: recusar só quando o dado ruim iria para o arquivo. A parte sem início
  segue recusando.

**Diferença aprovada: os documentos das pessoas chegam canônicos, e uma pessoa sob liminar gravada em outra forma é reconhecida.** (id: `documentos-normalizados`)

- **Hoje**: o template tira só o ponto, a barra, o hífen e o espaço do documento da parte (`accs005.tpl:180`) e do titular (`:47`) e compara o resultado, byte a byte, com o documento do retrato de liminares (`under_injunction`, `:43-45`, `:183`, `:214`); a pessoa consultada é comparada como o br-ccs a grava (`:36`). O retrato traz o documento canônico do br-ccs: letras em maiúsculas e nada além de letras e dígitos (`Normalize`, `pkg/document/normalize.go:32-47` do br-ccs). O Midaz grava o documento de uma parte como veio e só confere que ele não é vazio (`pkg/mmodel/instrument.go:33`; as buscas por documento "não tiram formatação", `components/ledger/internal/adapters/http/in/instrument_handler.go:299-300`). **Uma pessoa sob liminar gravada com CNPJ alfanumérico em minúsculas, com tab ou espaço sem quebra nas bordas, ou com sublinhado no meio, não casa com a liminar, e o arquivo de hoje imprime o nome e o documento dela, no lugar de `SitInfDettVincd` 01** (cenários `ck`, `cl`, `cm` e `cn`). O mesmo desencontro faz o titular, listado também como parte em outra forma, aparecer como pessoa vinculada de si mesmo (cenário `cp`). A varredura do br-ccs sobre o arquivo pronto (`internal/detail/services/reporter_finalize_artifact.go:592-612`) só acha documento válido em sequências de `[0-9A-Za-z./-]` (`pkg/document/mask.go:21`): o sublinhado no meio parte a sequência, e o documento não é visto. A prova byte a byte não roda essa varredura; ela mostra o arquivo que o template escreve.
- **Neste documento**: o contrato declara `normalize: alphanumeric` em `alvo.documentoConsultado`, `liminares.documento`, `contas.titularDocumento` e `partes.documento` (`contract.yaml:124`, `:199`, `:285`, `:416`): o motor os escreve em maiúsculas e só com letras e dígitos antes de o template os ler (`pkg/reporter/contract/populate.go:896-917` do Reporter), e os dois lados de toda comparação do template passam a ter a mesma forma: parte × liminar (`template.tpl:190`, `template.tpl:193`), titular × liminar (`template.tpl:224`), pessoa consultada × titular (`template.tpl:79`) e parte × titular (`pd != hd`, `template.tpl:191`). A comparação da pessoa consultada com o titular também passa a usar a mesma forma, mas a prova não a exercita: a consulta do binding acha o titular pelo documento como o br-ccs o grava (`binding.example.yaml:81`), e a fixture da prova responde essa consulta comparando o texto gravado. O template não limpa mais esses documentos: a cadeia `cut` que o fazia saiu de `cd`, `hd`, `pd`, da parte e do titular, porque o contrato já os entrega na forma comparada. Só o `digits()` do `cnpjParticipante` ficou (`template.tpl:167`), campo que o contrato não normaliza. A forma é a do `Normalize` do br-ccs e a do ACCS001 (`normalize: alphanumeric`).
  - **Documento bem formado** (CPF ou CNPJ só com algarismos, com `.`, `/`, `-` e espaço, ou CNPJ alfanumérico em maiúsculas): nenhum byte muda, e todos os cenários da prova que existiam antes saem como saíam.
  - **Documento mal formado**: o arquivo muda em relação ao de hoje, e é isto que a diferença declara. A parte ou o titular sob liminar gravados em outra forma saem como `SitInfDettVincd` 01, sem nome nem documento (`ck`, `cl`, `cm`, `cn`). O titular listado também como parte, em outra forma, não se repete como pessoa vinculada de si mesmo (`cp`). A parte sem liminar sai com o `CNPJ_CPFPessoaVincd` canônico, e não como gravado: só os algarismos, no caso do sublinhado (`cx`). O CNPJ alfanumérico em minúsculas (`cw`) só roda no CCS0002, porque o XSD do ACCS005 só aceita 11 ou 14 algarismos nesse elemento (`schema/ACCS005.xsd:108-113`), e o arquivo com um CNPJ alfanumérico não passa nele, hoje nem aqui. Duas partes da mesma pessoa, com o mesmo papel e o mesmo início, gravadas em formas diferentes: saem as duas, como hoje, porque cada parte é uma linha pelo id dela e o documento não é chave (`cu`, `IGUAL`).
  - **Base externa**: o mapeamento `binding.base-externa.example.yaml` passa pela mesma normalização, porque o `normalize` é do contrato e vale para toda fonte: a parte que a base grava em minúsculas e que está sob liminar sai como `SitInfDettVincd` 01 (cenário `es` em `tools/ccs_parity/externa.go`, conferido pelo teste da ferramenta).
- **Âncora oficial**: as observações 4 e 5 do ACCS005 (`leiautes-arquivos-mensagens-ccs-v1.2.5.txt:588-593`): na 5, "caso a IF esteja impedida de enviar informações sobre a pessoa vinculada, em virtude da existência de decisão judicial, o campo Situação Informação Detalhamento Vinculado deve ser preenchido e o Grupo Pessoa Vinculada não deve ser informado". A forma em que o documento de uma pessoa se compara com o do retrato de liminares, e o que o arquivo traz para um documento que não é CPF nem CNPJ: **sem fonte**.
- **Aprovação**: aprovado pelo produto em 2026-12-22: o contrato normaliza os documentos antes da conferência de liminar, e o
  arquivo muda, nesses casos, em relação ao de hoje, que informa o Grupo Pessoa Vinculada de quem está sob liminar.

**Sem diferença: a conta é o id do instrumento, e a parte é o id dela.** O template de hoje lê um instrumento por vez
(`accs005.tpl:106-120`) e escreve cada parte da lista, sem chave (`accs005.tpl:179`): duas contas da mesma agência com o mesmo
número, duas sem número, duas sem agência com o mesmo número, a conta apagada e cadastrada de novo com o mesmo número, a
mesma pessoa listada duas vezes no mesmo instrumento e duas partes sem documento, de mesmo papel e início, saem como
hoje, com o binding do Midaz e com a base externa ao lado dele (cenários `am`, `ga`, `gb`, `gc`, `gd`, `bm` e `bn`,
`IGUAL`; o `bn` recusa pela diferença `parte-sem-documento-ou-inicio`, e o `ge`, a pessoa consultada listada duas vezes,
recusa nos dois). `contas` tem uma linha por instrumento (chave `[instrumentoId]`: o `_id` do alias no CRM do Midaz e
`conta.id` na base externa) e `partes`, uma por parte (chave `[instrumentoId, parteId]`: o `_id` da parte relacionada e
`vinculo.id`), e o template liga a parte à conta pelo id do instrumento e pela fonte, e não pela agência e pelo número. A agência é
obrigatória e leva o marcador `-` (`whenBlank`) quando vazia, que o template trata como vazio e nunca imprime; o número da
conta não tem marcador. O nome do titular chega por um junte de consulta (`titulares_das_contas`, uma leitura de `holders`), porque
o nome é cifrado no CRM e o Reporter não abre o campo de uma tabela juntada: a leitura que o trouxesse por um junte da tabela
`holders` seria recusada. O junte de consulta traz também a coluna pela qual a consulta casa, e um `_id` do titular tomaria o
lugar do id do instrumento; por isso a consulta expõe o `_id` do titular como `titular_id` e casa por ele. **Pré-requisito de uma fonte adicional
(`also`)**: expor um id estável por conta e por vínculo. A base externa padrão tem (`conta.id` e `vinculo.id`). A premissa é
que uma conta vive numa base só: o mesmo instrumento nas duas bases com ids diferentes são duas contas (dois BDVs), e a mesma
agência e o mesmo número em dois ids também; a precedência da primeira fonte só vale para o mesmo id. A parte se liga à
conta pelo id do instrumento e pela fonte (`partes.fonte`, no mesmo domínio fechado de `contas.fonte`): os ids das duas
fontes são espaços diferentes, e o `conta.id` da base externa que for o mesmo texto que o `_id` de um alias do Midaz não
faz da parte da base externa uma vinculada da conta do Midaz. Com o mesmo id, a mesma agência e o mesmo número nas
duas fontes a conta é a mesma nas duas bases, o que a premissa não admite, e a geração recusa quando a base externa tem para ela uma parte ou um vínculo de titular encerrado (`the same account appears in both account bases`) que sairia da resposta se não fosse descartado, em vez de deixá-lo fora em silêncio: a pessoa consultada não está sob liminar, a linha cai no período (a parte pelas datas dela; o vínculo de titular encerrado pelas condições da recusa do vínculo encerrado) e a cópia da conta imprimiria a linha. No caso titular (a pessoa consultada é o titular da cópia) a parte de um terceiro é impressa no Grupo Vinculado quando o BDV da cópia sai no período pedido, e a linha da própria pessoa consultada nunca é impressa ali: com o BDV da cópia saindo ela é impressa uma vez, como titular, e com o BDV da cópia não saindo (o vínculo de titular da cópia fora do período) nada dela sai da cópia, e a linha dela é o vínculo no período que a resposta deixaria de fora: descartada, a resposta diria 02 para quem tem um vínculo no período. No caso vinculado (a pessoa consultada é uma parte da cópia), o Grupo Vinculado leva só o titular e só a linha da própria pessoa consultada conta, que faria o BDV sair: descartada, a resposta diria 02 para quem tem um vínculo no período. O vínculo de titular encerrado conta quando o BDV da conta sai no período pedido. Fora disso a resposta sai como sai sem a recusa: a linha fora do período nunca é impressa, a resposta sob liminar leva só a situação 01, a conta cujo BDV não sai não leva a linha de um terceiro, e a parte de um terceiro não é impressa quando a pessoa consultada é uma parte da cópia (lacuna `chave-de-conta-entre-fontes` do contrato).

**Sem diferença: a abertura que não é data recusa a geração, nos dois.** A abertura é texto livre no Midaz e o
template a escreve com `|date:"2006-01-02"` (`template.tpl:61`), o filtro que o template de hoje usa: um
texto que não é data (`2026-02-30`, `hoje`) recusa com "the input is not a date", e a abertura vazia vale a criação
da conta, como hoje. O br-ccs de hoje recusa antes, ao ler o cadastro (o cliente do CRM só aceita um dia ou um
instante RFC 3339), e a prova byte a byte confere os dois caminhos. O instante **sem fuso** (`2026-12-08T10:00:00`)
o `|date` do Reporter lê, e o cliente do CRM recusa: o contrato recusa o que não é um dia nem um instante com fuso
(`pattern` de `abertura`), então a geração recusa nos dois, e a prova o confere.

**A abertura escrita com fração de segundo sai o dia escrito, como hoje.** `2026-12-08T00:00:00.000Z` (a forma do
`toISOString` do JavaScript) e `2026-12-08T00:00:00.000-03:00` saem `2026-12-08`, e `2026-12-08T00:00:00.123Z` também.
O motor cerca o texto que a limpeza de zeros do renderizador reescreveria, e uma fração que termina em zero é um
deles; o `|date` não lê o texto cercado e recusaria o dia que o arquivo de hoje escreve. Por isso o template lê
`aberturaDia`, os 10 primeiros caracteres da abertura, que o motor corta do texto sem a cerca (`prefixOf`), e o
`pattern` de `abertura` confere a hora, os minutos, os segundos e o deslocamento que o corte deixa de fora, nos
mesmos limites do `time.Parse` do Go que o `|date` usa (hora de 0 a 23, deslocamento até `24:00`, fração com ponto ou
com vírgula: `2026-12-08T00:00:00,000Z` também sai `2026-12-08`). O que o `|date` recusava continua recusado:
`2026-12-08T25:00:00Z` pelo `pattern` e `2026-02-30` pelo `|date` do dia cortado. A prova byte a byte confere a
abertura com fração zero, com fração diferente de zero, com fração zero e deslocamento e com fração em vírgula, e a
hora que não existe.

## Dia UTC dos instantes (exceção temporária)

- **O que sai.** A criação do cadastro da conta (`created_at` do Midaz, `contas.criacao`) chega do Mongo
  como instante RFC 3339 e é o `DtIni` da conta quando não há abertura. O encerramento (`closing_date`) e o início
  e o fim das partes (`start_date`, `end_date`) também são instantes, e valem o dia UTC, sem exigir a meia-noite
  UTC. Este documento não lê instante de exclusão. O contrato declara `metadata.timezone: UTC`, e o motor corta o instante nesse fuso: sai o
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

**Versão mínima do Reporter: 4.16.0-beta.5.** O binding de referência escreve o marcador `-` na agência da conta e da
parte com `whenBlank`, e o contrato 0.2.0 faz da agência um campo obrigatório, que não é chave (a chave é o id do instrumento). O `whenBlank`
existe no motor a partir do Reporter 4.16.0-beta.5. Um Reporter anterior (a 4.16.0-rc.2, por exemplo) recusa o
binding ao carregá-lo, por chave desconhecida, e o ACCS005 0.2.0 não gera nele; a lacuna `motor-sem-marcador-de-vazio` do
contrato registra o mesmo limite.

O caminho é por pessoa: documento consultado, titulares, instrumentos dos titulares; e o documento
consultado como parte relacionada de outros instrumentos. As duas listas se unem, uma conta uma vez
só, com todas as partes de cada instrumento. Instrumento e titular excluídos logicamente não entram.

Cada leitura é filtrada **na fonte**, encadeada à pessoa consultada. Uma conta que aparece em mais
de uma fonte se une pelo id do instrumento, e só com o mesmo id (a parte e o vínculo de titular encerrado seguem a conta: pelo id do instrumento e pela
fonte; com o mesmo id e a mesma agência e o mesmo número a conta é a mesma nas duas bases, e a linha da outra fonte recusa); a conta sem agência leva o marcador `-` nas duas
fontes, que não entra na chave; a lacuna dessa união está em `knownGaps` no contrato (`chave-de-conta-entre-fontes`).

Fica no snapshot da geração, e não na purga do br-ccs, o dado pessoal da resposta (documentos e
nomes de titulares e partes e o retrato de liminares): ver `dado-pessoal-no-snapshot`.

O `binding.example.yaml` lê só o Midaz. Quem mantém também um cadastro próprio de contas, fora do Midaz,
usa o `binding.base-externa.example.yaml` no lugar dele: é o mesmo mapeamento, com a base externa como
fonte **adicional** (`also`) dos conjuntos `contas` e `partes`, e é o mesmo nos dois contratos (ACCS005 e
CCS0002), com só o `contract:` mudando. A seção "Base externa com o Midaz" abaixo diz o que ele lê, o que
configurar e o que ele não faz.

## Modelo de dados da Base externa padrão do CCS (DER)

A instituição que mantém o cadastro de contas e vínculos numa base própria, fora do Midaz, pode
alimentar o ACCS005 (e o CCS0002, que lê o mesmo modelo) por uma **Base externa padrão**, com o
modelo abaixo. É o modelo que o Reporter espera quando a conta vem dessa base: quatro tabelas,
ligadas por `conta_id` e `pessoa_id`.

O mapeamento de referência dessa base é o `binding.base-externa.example.yaml` (seção "Base externa com o
Midaz", abaixo). O modelo descreve só as tabelas e colunas, na forma em que foram exercitadas com dados de
teste fictícios. Nada foi verificado contra um PostgreSQL real.

Colunas numéricas (`NUMERIC`) chegam ao Reporter como **texto**: a agência `1` e o número `2002`
saem como `"1"` e `"2002"`. O mapeamento da base externa exige, em cada tabela, as colunas que ele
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

**Pré-requisito: um id estável por conta e por vínculo.** A conta é o id do instrumento e a parte é o id dela, e a base
externa, por ser fonte adicional (`also`), os expõe: `conta.id` é o `instrumentoId` e `vinculo.id` é o `parteId`. Eles têm
de ser estáveis (o mesmo id para a mesma conta e para o mesmo vínculo a cada leitura) e únicos: uma conta repetida na
mesma leitura (o mesmo id duas vezes) recusa a geração (RPT-0138).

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
| `data_inicio` | Início do vínculo (`DATE`); no titular, é o início dele (`DtIni` da pessoa consultada, `DtIniVinc` do titular vinculado) |
| `data_fim` | Fim do vínculo (`DATE`); vazio no vínculo aberto; no titular, é o fim dele (`DtFim`, `DtFimVinc`) |
| `excluido_em` | Data em que o vínculo foi lançado por engano e retirado; preenchida, o vínculo não entra na leitura |

O titular vigente de uma conta é o vínculo `PRIMARY_HOLDER` com `data_fim` vazio, e **o vínculo do
titular fica aberto até a troca do titular**: ao trocar o titular, o vínculo antigo recebe `data_fim` e
o novo entra aberto; encerrar a conta não encerra o vínculo do titular. É uma regra de dados deste
modelo, para que a conta nunca fique sem titular vigente. As duas datas do vínculo do titular são as dele no
arquivo; o vínculo do titular que segue aberto numa conta encerrada termina, no arquivo, no encerramento da
conta, e o que termina depois do encerramento sai também com o encerramento. O vínculo de titular com
`data_fim` e sem sucessor é lido, com as datas dele, e o limite que sobra está em "O que o mapeamento não
faz". Na leitura, os
vínculos trazem junto, por junção na fonte, as colunas da conta e da pessoa (`conta` por `conta_id`
e `pessoa` por `pessoa_id`), para que os filtros valham sobre elas.

### O vínculo do titular no arquivo

`titularInicio` e `titularFim` são opcionais e valem cada um por si; o que não vem vale como a data da
conta, e o corte de período é o das partes nos quatro casos:

| Informado | Início do vínculo | Fim do vínculo |
|---|---|---|
| nenhum (o Midaz) | a abertura da conta (ou a criação do cadastro, sem abertura) | o encerramento da conta; aberto se a conta não encerrou |
| só `titularInicio` | o `titularInicio` | o encerramento da conta; aberto se a conta não encerrou |
| só `titularFim` | a abertura da conta (ou a criação do cadastro) | o `titularFim`, ou o encerramento da conta se ele vier antes |
| os dois | o `titularInicio` | o `titularFim`, ou o encerramento da conta se ele vier antes |

Um vínculo que termina depois do encerramento da conta sai com o encerramento como fim: o fim do vínculo
do titular é o que vier primeiro, e **sem fonte** (o catálogo não diz o que o encerramento da conta faz com o
vínculo da pessoa). O arquivo do Midaz (nenhum dos dois) sai como sempre saiu. O vínculo de **parte** não leva
o limite do encerramento: sai do início ao fim dele, e o vínculo aberto numa conta encerrada sai sem fim,
como o Midaz sempre saiu (**sem fonte** para a regra).

**Recusa de dado.** O vínculo do titular que sai no arquivo precisa de um intervalo possível: com
`titularInicio` depois do fim do vínculo, ou depois do encerramento da conta (inclusive quando só há
`titularInicio` e a conta encerrou antes dele), o início sairia depois do fim, e a geração recusa
(`holder link starts after its end or after the account closing`). O vínculo que traz só o fim (`titularFim`),
com esse fim antes do início que o arquivo imprimiria (a abertura da conta ou, sem abertura, a criação do cadastro),
também recusa pelo mesmo motivo. A recusa só vale para o titular que
sai no arquivo: fora do período, ou sob liminar, o vínculo não é impresso e não recusa. O que o regulador
espera de um vínculo assim é **sem fonte**. O `titularInicio` só existe no mapeamento da base externa: o
arquivo do Midaz não chega a esse caso. **Sem início** (sem `titularInicio`, sem abertura e sem criação do cadastro), não se sabe se o vínculo está no período, e a resposta o deixaria de fora (a pessoa consultada que é o titular sairia com a situação 02, e o titular de uma parte sairia sem o Grupo Vinculado): a geração recusa (`holder link without a start date`), como o CCS0004 (`inicio-do-titular-sem-abertura`, em `knownGaps`). A recusa vale para a conta que a resposta traz (a pessoa consultada é o titular, ou parte dela no período) enquanto o vínculo não terminou antes do período; a pessoa consultada sob liminar não recusa, porque nenhuma informação dela sai. O Midaz não chega a esse caso: a criação do instrumento vem sempre.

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
- **Troca de titular.** O titular carrega o início e o fim do próprio vínculo (`titularInicio` e
  `titularFim`): o titular que assumiu depois da abertura sai com o início do vínculo dele, e não com a
  abertura da conta. Só um titular por conta e fonte sai: o titular anterior de uma conta que trocou de
  titular não é informado, e a pessoa consultada que é esse ex-titular é recusada (ver "O que o mapeamento não faz"). O cadastro do Midaz não tem essas datas, e o
  titular dele segue valendo pela vida da conta.
- **Titular sem documento.** `contas.titularDocumento` é obrigatório: uma linha sem ele recusa o
  documento inteiro.
- **Agência.** A base padrão grava `NUMERIC` (`1`) e o Midaz grava texto (`"0001"`): as duas formas
  passam no XSD, mas o arquivo pode sair com grafias diferentes entre as duas fontes.
- **Valores fora do schema.** O template imprime três valores como o cadastro os traz, e o arquivo sai fora do
  schema sem que a geração recuse; vale para o CCS0002 e para o ACCS005. O arquivo de hoje do br-ccs imprime os mesmos
  valores: não é diferença para ele, é um limite do modelo.
  - *Base do participante.* `CNPJBasePart` vem de `cnpjParticipante`, campo opcional (`required: false`); o template tira
    `.`, `/`, `-` e espaço e imprime as 8 primeiras posições (`template.tpl:167`). Sem o campo o elemento sai vazio, e
    um valor com menos de 8 posições ou com caractere fora do padrão sai como veio. O tipo `CNPJBase` do CCS0002 exige
    exatamente 8 posições `[0-9A-Z]{8}` (`CCS0002.xsd:560-562`), e o do ACCS005, 8 dígitos `[0-9]{8}`
    (`ACCS005.xsd:93-94`).
  - *Número da conta.* `CtCli`, e `CtPgto` no BDV de `TpBDV` 6, só perdem o hífen (`template.tpl:174` e `:176`),
    então a conta com dígito verificador alfa, `12345-X`, sai `12345X`. No CCS0002 o tipo `CtBancaria` é inteiro de até 13
    dígitos e maior que zero (`CCS0002.xsd:617-619`), e a descrição dele diz (`CCS0002.xsd:613`): "Número da conta Bancária, com dígito verificador. Se o dígito verificador for alfa, deverá ser substituído por "0" (zero)." O tipo `CtPgto` é
    inteiro de até 20 dígitos (`CCS0002.xsd:631-632`), e a descrição dele não traz regra de dígito (`CCS0002.xsd:627`). No
    ACCS005 o `CtBancaria` é inteiro de até 13 dígitos (`ACCS005.xsd:147`) e o `CtPgto`, de até 20 (`ACCS005.xsd:152`),
    sem descrição: a regra do dígito alfa, sem fonte no `ACCS005.xsd`.
  - *Nomes.* `NomPessoa` e `NomPessoaVincd` saem sem limite de tamanho (`template.tpl:182`, `:200`, `:216` e `:230`), e
    o cadastro aceita nome maior do que o schema (o limite exato: sem fonte neste repositório). O tipo `Nome` do
    CCS0002 vai de 1 a 80 caracteres (`CCS0002.xsd:645-646`), e o `NomPessoa` do ACCS005 admite até 80
    (`ACCS005.xsd:157`).

  O que o regulador faz com um arquivo fora do schema: sem fonte. O tratamento não está definido e depende de decisão de
  produto: trocar o dígito alfa por "0", como a descrição do `CtBancaria` no `CCS0002.xsd` pede, e recusar ou não um nome
  maior que o schema e um participante sem documento.

Uma conta migrada para o Midaz só sai certa se o Midaz recebeu a abertura e os vínculos com as
**datas reais**, inclusive os já encerrados. Com a data da migração no lugar da abertura real, o
`DtIni` sai errado.

## Base externa com o Midaz (`binding.base-externa.example.yaml`)

### O que o cliente configura

- Uma fonte de dados PostgreSQL de **nome de configuração `ccs_base_externa`**, com o modelo de quatro
  tabelas acima (as colunas da tabela "Colunas que o mapeamento lê"). Cada instituição do mesmo cliente
  pode usar a mesma base: o corte por instituição é do filtro descrito abaixo.
- As fontes `plugin_ccs` e `plugin_crm`, como no binding de referência.
- A credencial **do próprio cliente** para gerar (ver "O que o mapeamento não faz").

### O que ele lê

O Midaz é lido como no binding de referência. A base externa entra como segunda fonte (`also`) dos
conjuntos `contas` e `partes`, e o contrato une as fontes pelo id do instrumento (`instrumentoId`) e pelo id da parte (`parteId`). O
mapeamento escreve em `contas.fonte` e em `partes.fonte` o rótulo da fonte (`midaz` ou `base-externa`), e o template decide o
julgamento do titular por ele: `fonte` só admite esses dois valores (`domain` do contrato), e outro rótulo
(`legado`, uma grafia errada) recusa a geração, em vez de ganhar as regras do Midaz em silêncio. O
pedido é por **pessoa**, e a pessoa chega à base externa só por um vínculo de conta da instituição. Cada
leitura da base externa só acontece depois da anterior:

1. `alvo_externa` lê de novo a pessoa consultada da tentativa (`plugin_ccs`, só pelo `attemptId`): o
   documento (`consulted_document`) e o `detail_request_id`. `cabecalho_externa` lê o cabeçalho desse
   pedido e entrega a **raiz do CNPJ** do participante (`issuer_cnpj_base`, 8 posições).
2. `ext_vinculo_titular` e `ext_vinculo_parte` leem `vinculo` com o junte (inner) da `conta` e da
   `pessoa` na própria leitura, e filtram pelo documento da pessoa (`pessoa_documento`) **e** pela raiz
   (`conta_instituicao`, que o junte da conta traz de `instituicao_cnpj_base`). Os dois caminhos são os do
   Midaz: a pessoa consultada é o titular vigente (`PRIMARY_HOLDER` sem `data_fim`) ou é parte (qualquer
   outro papel). Só leem o `conta_id`. `ext_vinculo_titular_encerrado` lê, com o mesmo junte e o mesmo corte, os
   vínculos `PRIMARY_HOLDER` **com** `data_fim` da pessoa consultada, sem a conta lançada por engano nem a
   migrada para o Midaz: só diz em que contas ela foi titular por um vínculo encerrado, e não alimenta `ext_conta` nem `contas` (ver o item 4 e o limite abaixo).
3. `ext_conta` lê `conta` pelo `id` desses vínculos **e** pela raiz (`instituicao_cnpj_base` em
   `issuer_cnpj_base`), em qualquer agência. Não entram a conta lançada por engano (`excluida_em`
   preenchida) nem a migrada para o Midaz (`migrada_em` preenchida). A conta em que a pessoa tem os dois
   vínculos sai uma vez.
4. `ext_titular`, `ext_titular_encerrado` e `ext_partes` leem `vinculo` só pelas contas de `ext_conta`
   (`conta_id`). O titular vigente alimenta `contas`. A conta **sem titular vigente** (por exemplo, a
   alcançada só pelo vínculo de uma parte) vem de `ext_titular_encerrado`: o vínculo `PRIMARY_HOLDER` das
   contas de `ext_conta` que `ext_titular` não devolveu (`nin`), o que também não duplica a conta que tem o
   titular antigo e o atual; ela também alimenta `contas`. As duas leituras do titular trazem `data_inicio`
   e `data_fim` do vínculo, que o mapeamento entrega em `titularInicio` e `titularFim`. Os demais vínculos
   (representantes e responsáveis), **de todas as pessoas da conta e não só da consultada**, alimentam
   `partes`. Os dados da conta e da pessoa chegam por junte na mesma leitura do vínculo. `ext_titular_encerrado_da_conta` lê, das contas de `ext_conta` e das que `ext_vinculo_titular_encerrado` achou, os vínculos `PRIMARY_HOLDER` **com** `data_fim` de qualquer titular, com o documento dele e o encerramento da conta: o histórico de titulares que o catálogo ainda não responde. É só para detectar, não alimenta `contas`, e o template recusa a geração quando um deles cai no período pedido (ver o limite abaixo).

Toda consulta lista as colunas que lê (`select`). O número da conta sai de `numero_conta` e a agência de
`agencia`, como texto.

### O corte pela instituição

A base pode ser compartilhada por mais de uma instituição do mesmo cliente, e uma pessoa pode ter conta
em mais de uma. A raiz do CNPJ vem do cabeçalho do pedido que o br-ccs gravou (`issuer_cnpj_base`, lido
pelo `detail_request_id` da pessoa consultada da tentativa), e nunca de um valor livre do pedido. É a
mesma coluna que o binding de referência mapeia para `cabecalho.cnpjBaseEmissor`, o CNPJ base do
participante que responde. O único parâmetro da geração é o `attemptId`.

A tabela `pessoa` não tem coluna de instituição, e **a pessoa nunca é lida pelo documento sozinho**: o
documento do pedido só entra na leitura do `vinculo`, junto da conta da instituição (o junte inner da
`conta` e o filtro pela raiz estão na mesma leitura). Nenhuma leitura de `pessoa` nem de
`conta_identificacao_anterior` recebe valor do pedido; a `pessoa` do titular e das partes vem pelo junte
do vínculo, e as leituras de `ext_titular` e `ext_partes` só por chaves que vêm, em cadeia, da conta já
cortada. Os documentos são comparados como o br-ccs os grava na tentativa, sem tirar pontuação: a base
deve gravar o CPF e o CNPJ no mesmo formato (só dígitos, ou as 14 posições do CNPJ alfanumérico), ou a
pessoa não é achada.

Exemplo, duas instituições na mesma base, e uma pessoa (`p-1`, documento `11111111111`) com vínculo em
conta de cada uma:

| `conta.id` | `instituicao_cnpj_base` | `numero_conta` | vínculo de `p-1` |
|---|---|---|---|
| `c-a` | `11111111` | `12345` | `PRIMARY_HOLDER`, sem `data_fim` |
| `c-b` | `22222222` | `67890` | `LEGAL_REPRESENTATIVE` |

- Pedido da instituição `11111111` pela pessoa `p-1`: `ext_vinculo_titular` devolve só o vínculo de
  `c-a`, `ext_vinculo_parte` não devolve nada (o vínculo de `c-b` é de conta de outra raiz), `ext_conta`
  devolve só `c-a`. Nada de `c-b` entra nas linhas nem no arquivo.
- Sem o filtro pela raiz, o vínculo de `p-1` com `c-b` entraria, e a conta da outra instituição sairia no
  arquivo. O teste `test_the_person_external_bindings_are_caught_when_a_rule_is_broken` de
  `tools/test_validate.py` reprova esse mapeamento, e também o que lê a `pessoa` pelo documento ou o
  vínculo da pessoa sem o junte da conta.

### Conta nos dois cadastros

A conta migrada para o Midaz (`migrada_em` preenchida) é lida só do Midaz, e a lançada por engano
(`excluida_em`) não é lida de lugar nenhum. A consolidação do contrato une as fontes pelo id do instrumento
(`instrumentoId`): a mesma conta nas duas fontes só sairia unida se tivesse o mesmo id, e a filtragem por
`migrada_em` evita que ela chegue pelas duas. O `conta.id` da base externa não é o `_id` do Midaz, então a conta que
estivesse nas duas bases sairia como duas contas (dois BDVs): a premissa é que uma conta vive numa base só (ver
`chave-de-conta-entre-fontes` no contrato). A parte se liga à conta pelo id e pela fonte: o `vinculo` de uma conta da base
externa cujo `conta.id` seja o mesmo texto que o `_id` de um alias do Midaz não entra como parte da conta do Midaz, e o vínculo
de titular encerrado também liga à conta pelo id e pela fonte. Com o mesmo id nas duas, e a mesma agência e o mesmo número, a conta é a mesma nas duas
bases e vale a do Midaz, e uma parte ou um vínculo de titular encerrado que a base externa tem para ela recusa a geração (`the same account appears in both account bases`) quando sairia da resposta em silêncio: a pessoa consultada não está sob liminar, a linha cai no período (a parte pelas datas dela; o vínculo de titular encerrado pelas condições da recusa do vínculo encerrado) e a cópia da conta imprimiria a linha. No caso titular (a pessoa consultada é o titular da cópia) a parte de um terceiro é impressa no Grupo Vinculado quando o BDV da cópia sai no período pedido, e a linha da própria pessoa consultada nunca é impressa ali: com o BDV da cópia saindo ela é impressa uma vez, como titular, e com o BDV da cópia não saindo (o vínculo de titular da cópia fora do período) nada dela sai da cópia, e a linha dela é o vínculo no período que a resposta deixaria de fora: descartada, a resposta diria 02 para quem tem um vínculo no período. No caso vinculado (a pessoa consultada é uma parte da cópia), o Grupo Vinculado leva só o titular e só a linha da própria pessoa consultada conta, que faria o BDV sair: descartada, a resposta diria 02 para quem tem um vínculo no período. O vínculo de titular encerrado conta quando o BDV da conta sai no período pedido. Fora disso a resposta sai como sai sem a recusa: a linha fora do período nunca é impressa, a resposta sob liminar leva só a situação 01, a conta cujo BDV não sai não leva a linha de um terceiro, e a parte de um terceiro não é impressa quando a pessoa consultada é uma parte da cópia. A agência e o número dizem que é a mesma conta como a consolidação de `contas` os compara (`equal`): o mesmo texto, ou os dois lidos como número e iguais, de modo que `0001` e `1`, `0123456` e `123456` e `1.00` e `1` são o mesmo valor (a coluna NUMERIC da base externa entrega o número sem os zeros à esquerda, e o Midaz grava texto livre), e `12345-6` e `123456` não são (o hífen não se lê como número): com a linha de `contas` da base externa lida a consolidação recusa (RPT-0143), e sem ela a linha da base externa segue a conta da fonte dela. A comparação do template aproxima a leitura como número: dois números de mais de 15 algarismos que só diferem depois deles contam como iguais, e a recusa sobra. Com o mesmo id e outra agência,
outro número ou outro titular são contas diferentes: a consolidação de `contas` recusa quando as duas fontes leem a
conta (RPT-0143), e a parte ou o vínculo de uma conta da base externa que só tem ele segue a conta da fonte dela. A
agência e o número não identificam a conta: o mesmo número em agências
diferentes, ou na mesma, são contas diferentes, cada uma com o seu id, como no arquivo de hoje. A conta de pagamento sem
agência leva o marcador `-` (`whenBlank` em todas as leituras que alimentam `contas`), que não entra na chave. Dois
titulares vigentes na mesma conta (ou dois encerrados numa conta sem titular vigente) repetem a chave, o id da conta,
na mesma fonte e recusam a geração (a mesma lacuna).

### O que o mapeamento não faz

- **Não corta por instituição sozinho.** O Reporter não aplica o corte da instituição às fontes
  adicionais: elas são lidas "sem escopo". O corte é só o filtro pela raiz do CNPJ, na leitura do vínculo
  e na de `ext_conta`. A raiz vem de uma leitura do cabeçalho do pedido, cortada pelo `detail_request_id`
  da tentativa, porque o motor não deixa uma leitura cortada pela instituição alimentar uma leitura sem
  escopo. O `attemptId` é o da tentativa que o br-ccs gravou; o motor não impede quem gera de pedir um
  `attemptId` de outra instituição.
- **Só as contas da raiz do participante.** A consulta por pessoa lê só as contas cuja `instituicao_cnpj_base` é a
  raiz do CNPJ do participante (`issuer_cnpj_base`). O CCS0004 corta de outro jeito: pela raiz do participante
  que a consulta nomeia (`cnpj_base_part`). Numa base compartilhada por várias raízes do mesmo
  cliente, a conta que a pessoa tem em outra raiz não entra, e nada avisa que ficou de fora: nem a leitura
  nem o arquivo trazem esse aviso. Se a resposta deve cobrir as outras raízes é decisão do cliente com o
  br-ccs, fora deste mapeamento, e este manual não afirma regra do BACEN sobre isso (**sem fonte**).
- **Um parceiro não gera por este mapeamento.** O plano tem leitura sem corte, e o motor recusa a
  credencial de parceiro com `RPT-0297`. Gera a credencial do próprio cliente ou a de serviço.
- **Recusa a pessoa que foi titular, e a conta que trocou de titular, quando o vínculo encerrado cai no período.** Esta é a leitura da pessoa **consultada** e a das contas da resposta: só o titular vigente (`PRIMARY_HOLDER` sem `data_fim`) a acha como titular (`ext_vinculo_titular`), e o vínculo de titular encerrado também não a acha como parte (`ext_vinculo_parte` lê os outros papéis). Sem outra leitura, quem foi titular e deixou de ser não acharia a conta por esse vínculo, e a resposta sairia com a situação 02 (`SitInfDettPessoa`, relacionamento inexistente) ainda que o vínculo encerrado caísse no período pedido; e a conta que a pessoa alcança por outro vínculo (como parte) e que trocou de titular sairia sem o titular da época. `ext_vinculo_titular_encerrado` e `ext_titular_encerrado_da_conta` leem os vínculos de titular encerrados só para detectar (o conjunto `titularesEncerrados` não vai ao arquivo), e **o template recusa a geração** quando um deles cai no período pedido e `contas` não traz a pessoa como titular daquela conta (a mesma conta, pelo id do instrumento e pela fonte, o mesmo documento e o mesmo início do vínculo), em dois casos: o vínculo é da pessoa consultada (`consulted person was the holder through a holder link that ended in the requested period, which this answer does not carry`), ou a conta está na resposta, isto é, o BDV dela sai e sairia sem o titular que terminou no período (`the account had a holder link that ended in the requested period, which this answer does not carry`). O fim do vínculo é o dele ou o encerramento da conta, o que vier primeiro: o vínculo gravado como terminado depois do encerramento não cruza um período que começa depois dele. O produto aprovou a recusa em 2026-12-21, no lugar de responder errado. Fora do período pedido o vínculo encerrado não recusa, a conta que a resposta não imprime também não, e a resposta sai como antes. A pessoa consultada sob liminar também não recusa: o BDV dela leva só a situação 01 (observação 4 do ACCS005, `leiautes-arquivos-mensagens-ccs-v1.2.5.txt:588-590`; a mesma regra é a observação 3 do CCS0002, `Vol_III_v513.txt:5926-5928`) e nenhuma informação dela sai, com ou sem a conta do
  vínculo encerrado. A liminar de outro titular do vínculo encerrado (o ex-titular de uma conta da resposta) não isenta a recusa: o conjunto não confere a liminar dele, e o grupo que sairia com a situação 01 não está em `contas`. O que difere é a contagem de grupos: o arquivo leva um grupo 01 por BDV do período, então sem
  essa conta há um grupo 01 a menos; a pessoa sem outro BDV sai com um grupo 01 só, com ou sem a conta, pelo ramo sem
  BDV. Quantos grupos 01 o regulador espera: **sem fonte** (a observação não o diz). Textos oficiais lidos: a Resolução BCB 179/2022, art. 3º, parágrafo único: "As instituições devem manter base de dados para atender a solicitações de detalhamento de informações pelo prazo de 10 (dez) anos após a data do término do relacionamento com seus clientes" (`resolucao-bcb-179-2022-ccs.txt:37`), e a observação 4 do CCS0004: "No caso de requisição para período passado, todos os relacionamentos ativos ou encerrados no período pesquisado devem ser informados" (`Vol_III_v513.txt:6042-6043`). A regra de
  período passado do Catálogo de Serviços v5.13 está só no CCS0004; o texto lido do CCS0002 e do ACCS005 não a repete, e o
  que a Resolução pede para o detalhamento por pessoa é manter a base pelo prazo, sem dizer como o período
  corta os vínculos encerrados (**sem fonte**). A resposta completa, com a conta e o titular da época, **ainda
  não existe** e é pré-requisito para adotar a base externa (ver o limite abaixo).  O
  contrato registra esse limite em `titular-anterior-nao-informado` (`knownGaps`).
- **Conta sem titular vigente.** `ext_titular` lê só o titular vigente (`PRIMARY_HOLDER` sem `data_fim`); a
  conta que não tem um (por exemplo, a alcançada só pelo vínculo de uma parte) sai pelo titular encerrado
  (`ext_titular_encerrado`), como o Midaz mantém o titular no instrumento. Sem essa leitura a conta sairia
  de `contas`, e `ext_partes` emitiria as partes dela sem a conta. O período do titular é o do próprio
  vínculo (`data_inicio` e `data_fim`), com o mesmo corte de período das partes, e o `DtIni`/`DtFim` e o
  `DtIniVinc`/`DtFimVinc` do titular são os dele: o titular que saiu sem sucessor sai com o fim do vínculo, e
  o vínculo que segue aberto numa conta encerrada, ou que termina depois do encerramento, termina no
  encerramento da conta. O titular cujo vínculo terminou antes do período não sai, e o titular que saiu e teve sucessor só é lido para detectar (só o vigente sai, e o vínculo anterior que cai no período recusa a geração: o limite acima); a conta cujo titular vigente começa depois da referência sai sem o Grupo Vinculado do titular quando nenhum titular anterior tem o vínculo no período. Dois
  ou mais titulares encerrados numa conta sem titular vigente (a troca de titular e depois o encerramento
  do vínculo) repetem a chave de `contas` (uma linha por conta) e recusam a geração: a leitura não escolhe um
  por data (guarde o vínculo do titular aberto, como diz o DER). Informar os dois com os períodos próprios
  exigiria que o vínculo de titular fosse uma linha por vínculo (um conjunto de vínculos de titular, ou o
  titular encerrado em `partes`), e não um titular por linha de `contas`. Como o período do pedido corta os
  relacionamentos já encerrados nesta resposta é **sem fonte**: o Catálogo de Serviços v5.13 trata de
  período passado só no CCS0004 (observação 4), e o template aplica ao titular a regra que já aplicava às
  partes. O que o fim do vínculo de um titular muda na resposta também é **sem fonte**: o Catálogo de
  Mensagens v5.13 descreve `DtFimVinc` só como a data de término do vínculo.
- **A pessoa com dois vínculos na mesma conta é julgada por cada um.** Na conta da base externa (`fonte`
  `base-externa`), que guarda o titular com datas próprias (`titularInicio`) e uma linha por vínculo, cada vínculo vale
  pelas datas dele. Quem decide é a fonte, e não haver data no vínculo: o `titularInicio` vazio (a coluna `data_inicio`
  aceita nulo) deixa a abertura da conta valer pelo início, e a pessoa segue julgada por cada vínculo dela. O
  ex-titular que ficou como representante ou responsável da mesma conta, sem sucessor, tem o vínculo de titular fora
  do período e o de parte no período: a resposta é o BDV do vínculo de parte (com o Grupo Vinculado só se há titular
  no período), e não a situação 02. Com os dois vínculos no período sai o de titular, como no cadastro do Midaz, onde
  a pessoa que é titular e parte sai uma vez, como titular. A pessoa consultada que é parte da conta por mais de um
  vínculo conta só os que cruzam o período: o representante com um vínculo antigo e um vigente sai com o vigente num
  pedido que só cobre o vigente, e dois vínculos no período recusam a geração (`consulted person listed more than once
  in a relationship instrument`). No Midaz vale a regra de hoje, que recusa a pessoa repetida na conta qualquer que
  seja o período; o Midaz não guarda o vínculo do titular com datas próprias, e nada muda para ele. O que o regulador espera de uma pessoa com
  dois vínculos no período na mesma conta é **sem fonte**.
- **Não informa o titular anterior de uma conta que trocou de titular.** Quem foi titular e deixou de ser,
  tendo a conta um sucessor, não é lido como titular da conta: a base externa entrega o titular vigente
  (`ext_titular`) ou, sem vigente, o encerrado (`ext_titular_encerrado`). A pessoa consultada que é esse ex-titular é detectada e recusada (o limite acima), e a conta que a pessoa consultada alcança por outro vínculo (como parte, por exemplo) e que trocou de titular também: a geração recusa quando o vínculo do titular anterior cai no período pedido. Fora do período a conta sai com o titular vigente quando ele está no período, e sem o Grupo Vinculado do titular quando nenhum titular tem o vínculo no período. O Midaz tem o mesmo limite: o instrumento tem um titular só, que
  vale pela vida da conta, e o anterior só sai se o cliente o guarda como parte relacionada de papel
  `PRIMARY_HOLDER`, com as datas dele. É **sem fonte** para o ACCS005: o Catálogo de Serviços v5.13 trata dos
  relacionamentos encerrados no período só no CCS0004 (observação 4, `Vol_III_v513.txt:6042-6043`), e o texto
  lido do ACCS005 não diz o mesmo. O contrato registra o limite em `titular-anterior-nao-informado`
  (`knownGaps`). Responder com o titular da época pede o histórico de titulares da conta: um conjunto de
  vínculos de titular com uma linha por vínculo e um template que deixe de contar uma linha de `contas` por
  instrumento. Este documento não o constrói, e ele é pré-requisito para adotar a base externa.
- **Não limita o vínculo de uma parte ao encerramento da conta.** O fim do vínculo do titular é o do vínculo
  ou o encerramento da conta, o que vier primeiro; o de uma parte (representante, responsável) é só o dele.
  Por isso, numa resposta sobre um período inteiramente depois do encerramento, o BDV da parte consultada
  (cujo vínculo segue aberto) sai **sem o Grupo Vinculado**: o titular terminou no encerramento e não está no
  período, e a resposta não o leva. A regra do BCB, lida: Observação 2 do ACCS005: "se a pessoa consultada não for a titular do Bem/Direito/Valor, o Grupo Vinculado deve conter apenas o titular;" (`leiautes-arquivos-mensagens-ccs-v1.2.5.txt:583-584`; é a observação 1 do CCS0002, `Vol_III_v513.txt:5921-5922`). O arquivo desse período **não leva o
  titular** no Grupo Vinculado, ao contrário do que a observação lê; o Midaz sempre saiu assim, porque o
  titular dele termina no encerramento da conta. Quem decide o que o encerramento da conta faz com o vínculo
  de uma parte e com o do titular é o regulador, e o catálogo não o diz (**sem fonte**). O contrato registra o
  limite em `parte-sem-limite-do-encerramento` (`knownGaps`).
- **Não traduz o papel do vínculo.** `tipo_vinculo` sai como está: `PRIMARY_HOLDER`,
  `LEGAL_REPRESENTATIVE` e `RESPONSIBLE_PARTY`. Outro valor recusa o arquivo (papel de parte sem mapa).
  O `PRIMARY_HOLDER` de uma parte sai como cotitular (código 2), não como titular (ver a seção de diferenças).
- **O cotitular não chega pela base externa.** No DER, `PRIMARY_HOLDER` é o titular: `ext_titular` lê o vínculo
  vigente e `ext_partes` deixa esse papel de fora (`tipo_vinculo nin [PRIMARY_HOLDER]`). Um segundo `PRIMARY_HOLDER`
  vigente na mesma conta repete a chave de `contas` e recusa a geração, e um papel de cotitular com outro nome não
  tem mapa e recusa o arquivo quando a parte sai no período (papel de parte sem mapa). O código 2 sai, então, só da
  parte `PRIMARY_HOLDER` do cadastro do Midaz (`related_parties`), que o mapeamento lê junto com a base externa. O
  catálogo não define um papel de cotitular para a base externa (**sem fonte**): ele não inventa um nome de papel
  nem traduz outro valor em 2.
- **Não tem a data de criação do cadastro da conta.** `criacao` sai da data de abertura da conta; sem
  abertura, a conta fica sem data de início.
- **Não lê o número antigo.** A tabela `conta_identificacao_anterior` não é lida: ela só se alcançaria pelo
  número do pedido, e este documento não recebe número de conta.
- **Parte sem documento.** `partes.documento` é obrigatório: um vínculo cuja pessoa não tem documento
  recusa a geração.
