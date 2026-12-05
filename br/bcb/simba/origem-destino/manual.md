# SIMBA — Origem-Destino (arquivo V ORIGEM-DESTINO)

Arquivo V do SIMBA, leiaute da Instrução Normativa BCB 636/2025 (Anexo I, campos 1 a 28).
A IN entra em vigor em 01/12/2026 (art. 7º): use este documento a partir dessa data.

## O que é

Quem está do outro lado de cada lançamento do EXTRATO (IN 636, art. 2º, V): uma ou mais linhas
por lançamento, e todo lançamento do EXTRATO tem pelo menos uma. É um dos cinco arquivos da
resposta ao caso, gerado com os mesmos parâmetros dos outros.

## Parâmetros da geração

Os mesmos nos cinco documentos SIMBA: `caso`, `documentos`, `contas` (opcional), `inicio` e
`fim`. Duas gerações do mesmo `caso` são a mesma entrega: a mais nova substitui a anterior.
`documentos` leva os CPFs e CNPJs sem pontos, traços ou barras, e o CNPJ alfanumérico com as
letras em maiúsculas, como a Receita o escreve. O documento precisa estar escrito igual no
Midaz (no cadastro do titular e nas partes da conta): o filtro compara o texto exato, e um
documento formatado, ou com letra minúscula de um dos lados, não encontra contas; o caso sai
como resposta vazia para ele, sem erro, e a conferência antes da aprovação avisa o documento
sem conta. `contas` se preenche só quando o ofício restringir a contas específicas; o normal é
não preencher (ausente, todas as contas dos documentos), e preencher sem a ordem pedir omite
contas do investigado.

O `fim` tem de ser um dia que já acabou no calendário do Reporter: a geração lê um período
fechado, e o lançamento gravado depois não desloca a numeração entre os arquivos.
O `fim` também não pode ser anterior ao `inicio`: um período invertido é recusado ao gerar,
em vez de sair um arquivo sem lançamento nenhum.

Num tenant com mais de uma organização, o cadastro da instituição no Reporter restringe
`organization.id` à organização dela; sem isso a leitura traz todas, e a geração é recusada
(o CNPJ lido não é o da instituição, ou chegam duas linhas para uma) em vez de escolher uma.
Se o escopo dela é declarado tabela a tabela, inclua nele a `transfer_initiations` do Pix lerian
(de onde vem a chave Pix do campo 26): a tabela lida por junção entra no escopo como as outras, e a
que ele não cobre também faz o Reporter recusar a geração.

## Ligação com o EXTRATO

O campo 2 (`CODIGO_CHAVE_EXTRATO`) é o número do lançamento no EXTRATO, e o campo 4 o mesmo
número de documento do campo 7 do EXTRATO. Os dois documentos leem o mesmo conjunto de
lançamentos, na mesma ordem, e numeram do mesmo jeito. O campo 1 (`CODIGO_CHAVE_OD`) é um
número sequencial único no arquivo.

**Gere o EXTRATO e o ORIGEM-DESTINO em seguida, com os mesmos parâmetros.** Um lançamento
gravado entre as duas gerações desloca os números: confira que o último campo 2 daqui e o
último campo 1 do EXTRATO são o mesmo número; se não forem, gere os dois de novo.

## De onde vem a contraparte

Na ordem, a primeira que existe:

1. **Tarifa** (a operação que o motor de tarifas do Midaz marcou com `feeLeg`, e a cobrança
   ou o reembolso de dívida de tarifa, operações `FEE_SETTLEMENT` e `FEE_REFUND`, que o Midaz
   grava sem `feeLeg`): a própria instituição (Compe, CNPJ, nome no Unicad, pessoa jurídica). Conta
   e tipo de conta (campos 7 e 8) ficam em branco, porque a contraparte não é uma conta de
   cliente, e o campo 18 diz isso: `tarifa da propria instituicao; sem conta de contraparte` (IN 636, art. 2º, § 1º).
2. **O plugin que liquidou a transação**, lido no banco dele:
   - Pix lerian: a origem do Pix recebido e o destino do Pix enviado (banco, agência, conta,
     CPF/CNPJ, nome, mensagem e TxId);
   - Pix JD: o pagador do Pix recebido e o recebedor do Pix enviado (idem; a conta sai com o
     dígito);
   - tipo de conta (IN 636, Anexo I, ORIGEM-DESTINO, campo 8): no Pix lerian, pelo domínio do SPI (catálogo de
     mensagens do SPI, tabela de domínios do pacs.008), conta corrente de cliente sai `1` e
     conta de poupança `2`; conta de pagamento (6 só quando pré-paga), conta-salário e conta
     PI saem em branco, com o motivo no campo 18, como o tipo ausente ou fora do domínio. No
     Pix JD, o plugin só guarda o tipo no Pix entre contas da própria instituição, no código
     do fornecedor, que tem as mesmas descrições do SPI: conta corrente de cliente sai `1` e
     conta poupança `2`, e o resto sai em branco com o motivo, como o Pix sem tipo gravado;
   - TED Lerian (a TED pelo STR da stack Lerian): o recebedor da TED enviada e o remetente da
     TED recebida, com banco, agência, conta (com o dígito, como o STR a leva), tipo de conta,
     CPF/CNPJ e nome. O plugin grava esses dados em claro, e o campo 10 sai preenchido. A ligação
     é o `tedTransferId` (enviada) ou o `tedIncomingTransferId` (recebida) que o plugin grava na
     metadata da transação, e não o `aggregateId`. A transferência entre contas da própria
     instituição (`INTERNAL`) não vai ao STR e sai pela outra perna (item 3). Tipo de conta:
     conta corrente (`CACC`) sai `1` e poupança (`SVGS`) `2`; conta-salário (`SLRY`) e conta
     de pagamento (`TRAN`) saem em branco, com o motivo no campo 18. Na TED recebida, o `CACC`
     também sai em branco com o motivo: o plugin grava como `CACC` a conta corrente, a conta de
     depósito e a conta garantida do STR (`CC`, `CD` e `CG`), sem guardar qual delas, e só a
     conta corrente tem o código `1`. Se a linha da TED falta no
     plugin, o lançamento sai como no item 4, sem recusar a geração;
   - TED via JD: na TED enviada, banco, agência, conta e nome do recebedor; na TED recebida, só o
     banco do pagador, e o motivo dos dados do pagador em branco no campo 18.
3. **A outra perna da mesma transação**, quando é conta de cliente da instituição no CRM
   (transferência entre clientes), tem a natureza oposta e o MESMO valor do lançamento:
   agência, conta, tipo, titular, com o Compe e o CNPJ da própria instituição. A perna de
   tarifa de quem pagou (outro valor) não vira contraparte.
4. **Nada acima**: uma linha só com os campos 1 a 4, `0` no campo 17 e a observação
   `contraparte nao identificada pelo trilho` no campo 18.

O campo 3 é o valor do lançamento (plugin, tarifa, linha vazia) ou o da outra perna
(contraparte interna), em centavos. O campo 9 da contraparte do plugin sai `1` com CPF
(11 dígitos), `2` com CNPJ (14) e em branco sem documento. O campo 17 é sempre `0`.

## Código Compe da contraparte (campo 5)

Na contraparte de outra instituição, o plugin grava o ISPB; o template o converte no código
Compe pela lista de participantes do STR publicada pelo Banco Central
(`br/bcb/simba/tabelas/ParticipantesSTR.csv`); ISPB fora da lista ou sem código sai `999`.
O trecho do template que faz a conversão é gerado a partir dessa tabela de participantes do
catálogo, e o validador do catálogo recusa o template se o trecho não for o gerado. ISPB vazio ou
ausente sai `999` (nunca o Banco do Brasil, cujo ISPB é `00000000`); uma TED recebida
registrada antes de o plugin gravar o ISPB do remetente cai nesse caso. O `999` marca tanto a
instituição sem código Compe quanto o ISPB desconhecido (vazio ou fora da lista): o arquivo
não separa os dois casos.
Na tarifa e na contraparte interna, o Compe da própria instituição. Na tarifa, o campo 6
é a agência da conta investigada, como no cadastro de agências do AGÊNCIAS: a agência
física, ou `00001` na instituição sem agência física (IN 636, Anexo I, AGÊNCIAS, campo 2, e
ORIGEM-DESTINO, campo 6).

## CNPJ da instituição da contraparte (campo 19)

Na contraparte de outra instituição, o template converte o ISPB gravado pelo plugin no CNPJ
que a lista de participantes do Pix publicada pelo Banco Central dá
(`br/bcb/simba/tabelas/ParticipantesPix.csv`, só a seção dos participantes ativos); é a
única lista do Banco Central que liga ISPB a CNPJ. O trecho do template que faz a conversão
é gerado a partir dessa tabela de participantes do catálogo, e o validador do catálogo recusa
o template se o trecho não for o gerado. ISPB vazio ou ausente, ou fora da lista (uma TED com banco que só
participa do STR, por exemplo), deixa o campo em branco e acrescenta ao campo 18, depois de
`; ` quando ele já tem texto, o motivo `CNPJ da instituicao da contraparte nao informado:
ISPB ausente ou fora da lista de participantes ativos do Pix`.
Na tarifa e na contraparte interna, o CNPJ da própria instituição.

## O que o tenant preenche no mapeamento (binding)

1. **Número da agência**: vem do CRM (`banking_details.branch`); o template completa com
   zeros (`1` e `0001` saem `00001`).
2. **Código Compe** (`compe`) e **nome no Unicad** (`nomeUnicad`) da instituição.
3. **Fontes de dados**: as da seção "Fontes de dados", logo abaixo.

## Fontes de dados

O mapeamento de exemplo lê as fontes abaixo. A equipe de implantação tem o checklist das
fontes do SIMBA em `br/bcb/simba/IMPLANTACAO.md`, no repositório do catálogo.

O nome de cada fonte no Reporter (`configName`) tem de ser igual ao `dataSource` do binding,
letra por letra: `midaz_transaction` não é `midaz-transaction` nem `Midaz_Transaction`. O
Reporter procura a fonte pelo nome exato e não tem apelido: fonte com outro nome é fonte que
não existe, e a consulta que a lê sai `dataSourceUnknown` na readiness.

Cada fonte abaixo entra no escopo da instituição que a assinatura declara, com as tabelas
citadas no item dela, inclusive as lidas por junção: cada tabela filtrada ou compartilhada, ou
a fonte inteira; no `plugin_crm`, as coleções filtradas por `organization_id`, com a
organização da instituição. A geração e a prévia de consulta recusam com RPT-0181 a tabela que
o escopo não cobre, e salvar o mapeamento e a readiness não mostram a falta. O escopo se edita
na tela de instituições do Reporter no Console ou com `PUT /v1/institutions/{institutionId}` e
o `If-Match` da versão lida; o `PUT` troca o escopo inteiro, e o checklist da implantação traz
o passo.

- `midaz_onboarding` (PostgreSQL): o banco onboarding do Midaz; a organização
  (`organization`), de onde vem o CNPJ da instituição.
- `midaz_transaction` (PostgreSQL): o banco transaction do Midaz; as operações dos lançamentos
  e as outras pernas das transações (`operation`), e a descrição da transação, lida por junção
  (`transaction`).
- `midaz_transaction_mongodb` (MongoDB): a metadata das transações do Midaz, no Mongo do
  transaction (coleções `transaction` e `operation`): o que os plugins gravam na transação
  (trilho, direção, E2E) e a marca da perna de tarifa. A configuração padrão do Reporter não a
  traz. No multi-tenant ela aparece quando o Tenant Manager concede ao Reporter o banco
  transaction também em MongoDB; no single-tenant é um bloco `DATASOURCE_*` do Manager com
  `CONFIG_NAME` igual a `midaz_transaction_mongodb`. O registro tem de existir antes de adotar
  esta versão.
- `plugin_crm` (MongoDB): o CRM do Midaz; as contas (`aliases`) e o cadastro do titular
  (`holders`) das partes internas.
- `spi` (PostgreSQL): o plugin de Pix da Lerian (`transfers`, e `transfer_initiations` por
  junção): a contraparte e a chave Pix dos Pix da Lerian.
- `plugin-br-ted-lerian` (PostgreSQL): o TED Lerian, o plugin de TED da Lerian pelo STR
  (`transfers`, as TEDs enviadas; `incoming_transfers`, as recebidas): a contraparte das TEDs,
  com o CPF/CNPJ em claro. No escopo da instituição, as duas tabelas vão filtradas por
  `organization_id`, com a organização da instituição.
- `pix_jd` (PostgreSQL): o plugin de Pix JD (`transaction`), lido só pelo
  `binding.jd.example.yaml`: a contraparte dos Pix JD.
- `bank_transfer` (PostgreSQL): o plugin de TED da JD (`transfers`), lido só pelo
  `binding.jd.example.yaml`: a contraparte das TED.

O mapeamento de exemplo lê a stack Lerian (o Pix Lerian e o TED Lerian), e os conjuntos do Pix
JD e da TED via JD ficam vazios nele. A instituição que liquida o Pix pelo Pix JD, ou a TED pelo
plugin de TED da JD, aplica o `binding.jd.example.yaml` do documento, o mapeamento da receita
JD: lê o `pix_jd` e o `bank_transfer` e declara vazios os conjuntos do Pix Lerian e do TED
Lerian. A receita, em três passos, está no checklist da implantação, com a pilha mista (a JD
num trilho e a stack Lerian no outro): declarar vazio o conjunto de um trilho que a instituição
usa tira do arquivo a contraparte dele sem pendência.

Quem não usa um plugin apaga as consultas dele no binding e declara vazio cada conjunto
`trilho_*` dele, com o motivo. Não apague o conjunto: sem origem, os campos obrigatórios
dele ficam pendentes e o rascunho não pode ser aprovado. Exemplo:

    trilho_pix_lerian_envios: {emptyReason: "a instituicao nao usa o Pix Lerian"}

## Campos em branco, e por quê

- 8 (tipo da conta) da contraparte de outra instituição: sai com o código da IN só onde o
  tipo que o plugin grava casa com ele ao pé da letra (conta corrente, poupança,
  investimento); conta de pagamento, de depósito, garantida, salário e PI, e o tipo ausente
  ou fora do domínio, saem em branco, com o motivo no campo 18 (ver De onde vem a
  contraparte).
- 19 (CNPJ da instituição) da contraparte de outra instituição: sai em branco quando o
  plugin não grava o ISPB ou a instituição não é participante ativa do Pix, com o motivo
  no campo 18 (ver CNPJ da instituição da contraparte).
- 12 e 13 (documento de identificação da contraparte), 14 a 16 (boleto e cheque) e 20 a 24
  (boleto): campos manuais do lançamento. Pix e TED trazem só o CPF/CNPJ, e boleto e cheque
  não são produtos Lerian. Vazios, saem em branco. Saem em toda linha do lançamento.
- 25 e 26 (chave Pix da contraparte): no Pix enviado, a chave do recebedor (Pix lerian: da
  iniciação do Pix, `transfer_initiations`; Pix JD: `payee_key`); no Pix JD recebido, a chave
  do pagador quando o plugin a grava (`payer_key`). O tipo vira o código da IN (1 CPF/CNPJ, 2
  telefone, 3 e-mail, 4 aleatória) e o telefone sai só com dígitos, a partir do 55. Em branco
  no Pix sem chave, no Pix lerian recebido (o pagador não usa chave) e na TED.
- 28 (TxId do Pix, `TransactionIdentification <TxId>`; IN 636, Anexo I, ORIGEM-DESTINO,
  campo 28): o TxId que o plugin grava, o
  mesmo do campo 26 do EXTRATO; nunca o EndToEndId, que é outro identificador. Sem TxId, o
  campo sai em branco e o campo 18 da linha do Pix diz por quê (IN 636, art. 2º, § 1º), depois do
  motivo do tipo de conta e antes do motivo do CNPJ, separados por `; `:
  - `TxId nao informado: Pix sem identificador de conciliacao`: o Pix não tem TxId (Pix por
    chave ou manual, ou QR estático sem TxId, que traz `***` no lugar dele: Manual de Padrões
    para Iniciação do Pix, 2.6.2, nota 25), ou seja, inexistência da informação. Vale para o
    Pix recebido nos dois plugins e para o Pix enviado pelo Pix lerian;
  - `TxId nao informado: o plugin de Pix nao grava o TxId do Pix enviado`: Pix enviado pelo Pix
    JD, inclusive o pagamento de QR dinâmico, que tem TxId: o plugin o repassa ao SPI e não o
    guarda, ou seja, inviabilidade técnica.
- 27 e 28 fora do Pix.

## Campos que o Midaz não possui

Um campo do Anexo I que nenhuma aplicação Lerian registra entra no mapeamento como manual
(`from: manual`), com o motivo no `pendingReason`: o Midaz não possui o campo, e a
instituição o informa. Há três formas, e o campo é opcional nas três:

1. **Correção no rascunho**, linha a linha, para poucos casos.
2. **Uma base da instituição**: uma consulta na base dela, juntada (`join`) à consulta que
   enche o conjunto pela chave da linha (a operação, a conta ou o documento), e o campo mapeado
   `from: query` com a coluna dela. O Reporter junta consultas de bases diferentes, como já
   junta o CRM e o razão do Midaz.
3. **Deixar pendente**: o campo sai em branco (ou com a sentinela que a IN dá), como a IN
   aceita na inexistência da informação (IN 636, art. 2º, § 1º).

CUIDADO: nunca dê um valor fixo (`value`) a um campo que muda por pessoa ou por lançamento.
O valor manual vale para todas as linhas.

## Versão do Midaz

Os mapeamentos de exemplo leem o CRM do Midaz 4.0 ou posterior. A partir da 4.0, a API do
CRM chama de instrumento (`instruments`) o que antes era alias, mas o Midaz continua
gravando os instrumentos na coleção `aliases_<organização>` do MongoDB, e é essa coleção que
o Reporter lê (`table: aliases`). Não troque `aliases` por `instruments` no mapeamento: a
coleção `instruments` não existe. Campos como `regulatory_fields.account_type`,
`related_parties` e `banking_details.closing_date` só existem no CRM do Midaz 4.x; com o
plugin de CRM anterior (v2.x) o documento não gera.

## Nome dos arquivos na entrega

Nas gerações feitas a partir desta versão do documento, o arquivo baixado do Reporter já vem
com o nome que a entrega exige: o número do caso como prefixo, no formato
`999-XXX-999999-99_arquivo.txt` (Memorando de Instrução MI 001 - ASSPA/PGR, v2.2, item 1.5,
b), com a extensão em minúscula, como no formato do memorando e nos arquivos de exemplo
oficiais do Validador do SIMBA, do caso 001-MPF-000001-18
(`001-MPF-000001-18_ORIGEM_DESTINO.txt`). O número do caso é o informado no parâmetro `caso`
da geração, como está no ofício. Este arquivo é o `<caso>_ORIGEM_DESTINO.txt`; para o caso
001-MPF-005097-79, por exemplo, `001-MPF-005097-79_ORIGEM_DESTINO.txt`. O nome exato é o do
arquivo aprovado; o rascunho baixa com o prefixo `RASCUNHO_`, para não ser confundido com o
que vai ao órgão. Uma geração feita com uma versão anterior do documento baixa com o nome
padrão do Reporter (o identificador da geração, com extensão `.txt`).

Os cinco arquivos de uma entrega levam o mesmo prefixo: `<caso>_AGENCIAS.txt`,
`<caso>_CONTAS.txt`, `<caso>_TITULARES.txt`, `<caso>_EXTRATO.txt` e
`<caso>_ORIGEM_DESTINO.txt` (com sublinhado no ORIGEM_DESTINO, como no memorando). Os
exemplos do memorando escrevem a extensão em maiúscula, `.TXT`: se o órgão recusar o nome,
renomeie só a extensão. Se o valor de `caso` não puder fazer parte de um nome de arquivo, o
arquivo também baixa com o nome padrão do Reporter; o formato que o parâmetro `caso` exige
já impede esse caso.

## Investigado sem conta

Quando nenhum documento da ordem tem conta na instituição, não há arquivo a gerar: os
arquivos do SIMBA são das contas (IN 636, art. 1º) e não têm cabeçalho (IN 636, art. 3º, I).
O AGÊNCIAS, o CONTAS e o TITULARES do caso recusam a geração antes de montar o arquivo
(erro RPT-0195); não gere este. Responda à requisição sem arquivo, pelo atendimento:
CCS0012 com a situação 03, relacionamento inexistente (Catálogo de Serviços do SFN,
Volume III, evento CCS0012; Dicionário de Domínios do Banco Central, domínio
SitAtedmntReq).

Quando a ordem tem mais de um investigado e só parte deles tem conta, os arquivos saem com
as contas de quem tem; quem não tem é declarado sem relacionamento no atendimento da
requisição.

Uma conta do caso sem lançamento no período sai no CONTAS com o campo 7 = 2 (IN 636, Anexo I,
CONTAS, campo 7) e não tem linha aqui. Quando nenhuma conta do caso tem lançamento, este
arquivo sai vazio (0 byte, sem cabeçalho, IN 636, art. 3º, I) e é aprovado e entregue assim,
com os outros quatro.
O contrato declara isso (`filing.allowEmpty`); um Reporter anterior a esse recurso recusa
o contrato na carga.

## Quem vem de uma versão anterior

A 1.5.0 traz os conjuntos da TED Lerian, `trilho_ted_lerian_enviadas` e
`trilho_ted_lerian_recebidas`, que o mapeamento gravado não declara: sem origem, os campos
obrigatórios deles ficam pendentes e o rascunho não pode ser aprovado. A assinatura que adota a
1.5.0, com a receita JD ou não, declara os dois vazios com o motivo (seção "Fontes de dados") ou
os mapeia como no mapeamento de referência: as duas consultas `ted_lerian_*`, as colunas
`metadata.tedTransferId` e `metadata.tedIncomingTransferId` na `metadados_transacao`, `tedEnvio`
e `tedRecebimento` no conjunto `lancamentos`, e as tabelas do `plugin-br-ted-lerian` no escopo
da instituição. O checklist da implantação traz o passo.

As versões anteriores à 1.4.0 liam a metadata das consultas `metadados_transacao` e
`taxas_lancamento` pela fonte `midaz_metadata`; a 1.4.0 lê `midaz_transaction_mongodb`.
Adotar a 1.4.0 só move a versão da assinatura: o mapeamento gravado fica como está, e as duas
consultas continuam lendo `midaz_metadata`. Por isso a troca da fonte é um passo próprio,
nesta ordem:

1. Confira que `midaz_transaction_mongodb` está registrada no tenant: ela tem de existir antes
   da adoção.
2. Ponha `midaz_transaction_mongodb` no escopo da instituição que a assinatura declara, antes
   de trocar a fonte (o escopo recusa uma fonte que o tenant não tem registrada, por isso vem
   depois do passo 1). Liste as coleções `transaction` e `operation`, pelo mesmo nome que as
   duas consultas usam, cada uma como está em `midaz_metadata`: filtrada (ao menos uma
   condição `eq` ou `in` diz quais linhas são da instituição) ou compartilhada (toda
   instituição lê a coleção inteira). Se `midaz_metadata` está no escopo como fonte inteira, a
   fonte nova entra inteira também. O escopo se edita na tela de instituições do Reporter no
   Console ou com `PUT /v1/institutions/{institutionId}` e o `If-Match` da versão lida: o `PUT`
   troca nome, CNPJ e escopo de uma vez, então o corpo leva também as fontes que já estão no
   escopo. Sem este passo, toda geração e toda prévia de consulta da assinatura são recusadas
   com RPT-0181, que nomeia a tabela e a fonte; salvar o mapeamento e a readiness não mostram
   a falta.
3. Adote a versão nova. A resposta da adoção lista as consultas do mapeamento que leem uma
   fonte, uma tabela ou uma consulta de origem diferente da do mapeamento de referência:
   `metadados_transacao` e `taxas_lancamento` estão entre elas.
4. Na tela de mapeamento, troque a fonte de `metadados_transacao` e de `taxas_lancamento` de
   `midaz_metadata` para `midaz_transaction_mongodb` e salve. A troca pela tela muda só essas
   duas consultas e mantém o resto do que a instituição personalizou. Recomeçar pela referência
   não serve para isso: ele troca o mapeamento pelo de referência e traz de volta só as fontes
   adicionais e o que foi digitado nos campos deixados ao cliente; o resto volta a ser o da
   referência (uma consulta de plugin apagada, por exemplo, reaparece).
5. Confira a readiness: `metadados_transacao` e `taxas_lancamento` em `resolved`. O Reporter
   não tem apelido de fonte: `dataSourceUnknown` nelas é o registro que falta.

## Limitações desta versão

- **Parcela de cheque especial**: o lançamento que passou do saldo disponível aparece no
  EXTRATO em duas linhas (a parte do disponível e a do cheque especial), e aqui cada uma tem a
  sua linha, com a contraparte do plugin Pix ou TED da transação. Numa transferência interna,
  nenhuma das duas tem o valor da perna do outro lado, e as duas saem como contraparte não
  identificada pelo trilho. Numa transação que também tem tarifa, a parcela pode ser da tarifa
  e sai com a contraparte da transação. A conferência antes da aprovação avisa essas
  transações, com o valor, para revisar a contraparte.
- **Período por investigado**: a ordem pode dar um período de afastamento para cada
  investigado, e esta versão tem um só `inicio`/`fim` por caso (a geração mais nova do
  mesmo `caso` substitui a anterior, então o caso não se divide em duas). Não suportado
  nesta versão; tratar fora do Reporter. Gerar com o período mais amplo poria no arquivo
  movimento fora do afastamento.
- **TED cifrada** (TED pelo plugin de TED da JD, no `binding.jd.example.yaml`): o documento do
  recebedor da TED enviada e os dados do pagador da TED recebida (exceto o banco) são gravados
  cifrados pelo plugin e saem em branco. Na TED
  recebida, a agência, a conta, o tipo de pessoa, o CPF/CNPJ e o nome do pagador (campos 6,
  7, 9, 10 e 11) ficam em branco com o motivo no campo 18 (OBSERVACAO); o `00001` do campo
  6 não é usado, porque ele diz que não há agência física (IN 636, Anexo I, ORIGEM-DESTINO,
  campo 6). O tipo de conta do
  pagador (campo 8) é o tipo que o STR informa, como o plugin o grava (conta corrente
  como `CACC`, poupança como `SVGS`, conta de pagamento como `CPAY`, conta-salário como
  `SLRY`): conta corrente sai `1`, poupança `2` e conta de investimento `3` (IN 636, Anexo I,
  ORIGEM-DESTINO, campo 8). Conta
  de pagamento e conta de depósito podem corresponder a mais de um código da IN (a de
  pagamento é `6` só quando pré-paga), e conta garantida e conta-salário não têm código:
  saem em branco, com o motivo acrescentado ao campo 18; também o tipo ausente na mensagem
  ou fora do domínio. Na TED enviada, o tipo de conta do recebedor segue a mesma regra, e o
  tipo de pessoa e o CPF/CNPJ do recebedor (campos 9 e 10) saem em branco, porque o plugin
  grava o documento cifrado: o campo 18 diz isso, mais o motivo do tipo de conta quando o
  campo 8 também sai em branco. O tipo do recebedor é obrigatório: toda TED enviada que
  chega ao arquivo o tem (a devolução de uma TED recebida, que o plugin grava sem ele, sai
  pelo revert do Midaz, ver Devolução e estorno). Os dados do remetente existem, cifrados no
  plugin de TED da instituição; esta versão do Reporter não os lê. A TED Lerian não tem essa
  limitação: o plugin grava os dados em claro, e a linha sai com todos. A instituição declara a
  circunstância pela ressalva de inviabilidade técnica da IN 636 (art. 2º, § 1º): o
  motivo vai no campo 18 de cada linha. O memorando de leiaute do MPF (MI 001 - ASSPA/PGR, item 3) exige o maior
  número possível de identificações de beneficiários e ordenantes, sob pena de não aceitação
  da entrega: o MPF pode recusar uma entrega por causa destas linhas. Antes de transmitir um
  caso com TED recebida, confira se a instituição consegue obter os dados do remetente por
  outro meio.
- **Devolução e estorno**: não herdam a contraparte da transação original, e as linhas de
  devolução dos plugins não são lidas: a devolução e o revert do Midaz saem com a outra
  perna interna ou com a linha vazia. Exceção, a TED recebida: a devolução dela (revert do
  Midaz) e, na TED via JD, o estorno pedido pelo banco remetente (lançamento novo) levam a
  metadata dela, e esse débito sai com o remetente da TED recebida, porque o dinheiro volta a
  ele. Na TED via JD sai o banco, e no campo 18 o mesmo motivo dos dados cifrados; na TED
  Lerian, o revert leva o `tedIncomingTransferId`, e saem todos os campos do remetente. A
  devolução de uma TED enviada pelo TED Lerian não herda o recebedor: o plugin a faz por dois
  caminhos, o revert do Midaz (com o `tedTransferId`) só quando devolve também a tarifa, e
  senão um lançamento novo, sem ele. Herdar daria dois arquivos diferentes para o mesmo fato;
  ela sai com a outra perna interna ou com a linha vazia. A cobrança de dívida de tarifa que o
  Midaz grava na mesma transação do crédito sai como tarifa.
- **Bloqueio e desbloqueio judicial** (operações `BLOCK` e `UNBLOCK` do Midaz): não há
  trilho; sai a outra perna em conta do CRM ou a linha vazia (`contraparte nao identificada
  pelo trilho`).
- **Crédito cross-ledger do Pix JD**: o plugin grava um id derivado do E2E em vez do id da
  linha; a contraparte desse crédito sai pela outra perna ou vazia.
- **Provedor de outra empresa**: contraparte liquidada fora dos plugins Lerian não é lida.
- **ISPB como texto**: o ISPB tem de chegar com os oito dígitos como texto (os três plugins
  gravam assim); um ISPB numérico com casas decimais sairia `999`.
- **Transferência repartida**: um lançamento cujo valor se divide entre pernas de valores
  diferentes (um débito para duas contas) não acha perna do mesmo valor e sai com a linha
  vazia.
- **Conta com duas pernas opostas na mesma transação** (por exemplo, entre duas chaves de
  saldo da mesma conta): a própria conta pode sair como contraparte interna.
- **Texto sem acento**: nomes e mensagem passam pela conversão para ASCII do template, e TAB,
  CR e LF viram espaço: uma quebra de linha no cadastro não parte o registro. O número da
  conta não passa pela conversão: com TAB, CR ou LF ele recusa a geração. Nos nomes, um
  caractere fora do ASCII que a conversão não cobre (por exemplo `°`, `’`, `–`, `ø`) recusa a
  geração, porque o arquivo é ASCII (IN 636, art. 3º). A mensagem do Pix (campo 27) é texto livre:
  até o filtro de transliteração do Reporter, ela pode levar ao arquivo um caractere fora do
  ASCII que a conversão não cobre (um emoji, por exemplo), em vez de recusar o arquivo inteiro.
- **Preview do template**: a pré-visualização de template do manager recusa este template,
  porque ele usa macros. A geração não.

## Fonte primária

Instrução Normativa BCB 636/2025, art. 2º, V; art. 3º; Anexo I, arquivo V Origem-Destino
(transcrição em `br/bcb/simba/normas/IN-BCB-636-2025.md`):
https://www.bcb.gov.br/estabilidadefinanceira/exibenormativo?tipo=Instru%C3%A7%C3%A3o%20Normativa%20BCB&numero=636
