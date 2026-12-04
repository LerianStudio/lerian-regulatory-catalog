# SIMBA — Extrato (arquivo IV EXTRATO)

Arquivo IV do SIMBA, leiaute da Instrução Normativa BCB 636/2025 (Anexo I, campos 1 a 27, e
Anexo II, códigos do tipo de lançamento). A IN entra em vigor em 01/12/2026 (art. 7º): use
este documento a partir dessa data.

## O que é

Uma linha por lançamento das contas investigadas no período do afastamento do sigilo (IN
art. 2º, IV). É um dos cinco arquivos da resposta ao caso; os outros são AGÊNCIAS, CONTAS,
TITULARES e ORIGEM-DESTINO, gerados com os mesmos parâmetros.

## Parâmetros da geração

Os mesmos nos cinco documentos SIMBA: `caso`, `documentos` (CPFs e CNPJs da ordem, sem pontos,
traços ou barras, e o CNPJ alfanumérico com as letras em maiúsculas, como a Receita o escreve;
o documento precisa estar escrito igual no Midaz, no cadastro do titular e nas partes da
conta: o filtro compara o texto exato, e um documento formatado, ou com letra minúscula de um
dos lados, não encontra contas e o caso sai como resposta vazia para ele, sem erro; a
conferência antes da aprovação avisa o documento sem conta), `contas` (números de conta da
ordem com DV, só dígitos; preencher só quando o ofício restringir a contas específicas: o
normal é não preencher, e, ausente, entram todas as contas dos documentos; preencher sem a
ordem pedir omite contas do investigado), `inicio` e `fim` (primeiro e último dia do
afastamento). Duas gerações do mesmo `caso` são a mesma entrega: a mais nova substitui o
rascunho anterior.

O `fim` tem de ser um dia que já acabou no calendário do Reporter: a geração lê um período
fechado, e o lançamento gravado depois não desloca a numeração entre os arquivos.
O `fim` também não pode ser anterior ao `inicio`: um período invertido é recusado ao gerar,
em vez de sair um arquivo sem lançamento nenhum.

## Quais lançamentos entram

As operações das contas do caso que movem saldo em reais (`balance_affected`, `BRL`), não
apagadas, do início do dia `inicio` ao fim do dia `fim` no calendário do Reporter. As reservas e
liberações do Midaz (operações `ON_HOLD` e `RELEASE`) ficam fora: a transferência que passou
por reserva sai uma vez só, com a operação que a concluiu. Num ledger que valida rotas, a reserva
cancelada sai como um débito e um crédito de mesmo valor (a reserva e a devolução), e uma reserva
ainda aberta na data de corte sai como débito, sem a operação que a concluiria. As contas
do caso são as mesmas do CONTAS: as que um documento da ordem titula e as em que ele é
cotitular (representante e procurador não entram).

## Número do lançamento e o ORIGEM-DESTINO

O campo 1 (`CODIGO_CHAVE_EXTRATO`) e o campo 7 (`NUMERO_DOCUMENTO`) são o número sequencial
do lançamento no arquivo. O ORIGEM-DESTINO lê o mesmo conjunto de lançamentos, na mesma
ordem (por transação e operação), e numera do mesmo jeito: o mesmo lançamento tem o mesmo
número nos dois arquivos.

- **Gere os dois em seguida, com os mesmos parâmetros.** Um lançamento gravado entre as duas
  gerações desloca os números. Confira que os dois arquivos têm o mesmo número de
  lançamentos (o último campo 2 do ORIGEM-DESTINO e o último campo 1 do EXTRATO); se não
  baterem, gere os dois de novo.
- O campo 27 (`IDENTIFICADOR_SESSAO`) é um número por transação: as operações da mesma
  transação (por exemplo, o Pix e a tarifa dele) repetem o número.

## Código do tipo de lançamento (campo 9, Anexo II)

Na ordem, a primeira regra que vale:

1. **Pelo tipo da operação no Midaz**: a cobrança de dívida de tarifa (`FEE_SETTLEMENT`, no
   débito) `105`, mesmo dentro de um revert (a cobrança é tarifa, não estorno); o bloqueio
   judicial (`BLOCK`, no débito) `150`; o desbloqueio (`UNBLOCK`, no crédito) `272` (IN 636,
   Anexo II).
2. **Estorno** (revert do Midaz, transação com `parent_transaction_id`): o de uma transferência
   (lançamento com trilho ou com dado de Pix na metadata) sai `140` no débito e `264` no crédito;
   os demais, como o de uma tarifa, `142` e `266` (estornos diversos, IN 636, Anexo II).
3. **Tarifa** (operação que o motor de tarifas do Midaz marcou com `feeLeg`): `105`; o
   reembolso de dívida de tarifa (`FEE_REFUND`, num revert) é um estorno: `266`.
4. **Plugin com contrato de correlação** (TED, Pix JD), pela metadata da transação
   (`rail`, `flow`, `direction`; direção vazia vale a natureza): devolução (`REFUND`) `140`/
   `264`; Pix enviado ou entre contas da instituição `135`, recebido `261`; TED enviada `134`,
   recebida `259`; transferência TED ou interna entre contas da instituição (`P2P`) `133`/`258`.
5. **Pix lerian**: recebido (`payment_type` `PIX_IN`) `261`, ou `223` quando a iniciação foi
   por QR Code; devolução (`original_end_to_end_id`) `140`/`264`; enviado (`end_to_end_id` com
   `initiation_id`) `135`.
6. **Nada acima**: `125` no débito, `218` no crédito.

Só sai código do lado da natureza (débito `1xx`, crédito `2xx`). O código `116` nunca sai.

**Atenção, códigos genéricos:** `125` e `218` são descontinuados em 01/06/2028 (IN 636, art. 2º,
§ 4º) sem substituto indicado. Saem com eles: lançamento sem metadata de plugin, tarifa
avulsa sem `feeLeg`, transferência interna sem metadata, MED, Pix Automático e bloqueio
cautelar. Revise as linhas com `125`/`218` antes de aprovar.

## O que o tenant preenche no mapeamento (binding)

1. **Número da agência**: vem do CRM (`banking_details.branch`); o template completa com
   zeros (`1` e `0001` saem `00001`).
2. **Código Compe** (`compe`): 3 dígitos, ou `999` se a instituição não tem.
3. **Nome no Unicad** (`nomeUnicad`).
4. **Canal** (`interfaceTransacao`, campo 17): manual. O código de 1 a 9 da IN para todo
   lançamento que não traz o próprio (`interface`). O Midaz não registra o canal.
5. **Fonte `midaz_transaction_mongodb`** (a metadata do Midaz): cadastre-a antes de assinar
   (seção "Fontes de dados"); o checklist da implantação é `br/bcb/simba/IMPLANTACAO.md`, no
   repositório do catálogo. Quem vem de uma versão anterior troca a fonte de duas consultas
   depois de adotar (seção "Quem vem de uma versão anterior").
6. **Fonte do plugin de Pix** (`spi`, o Pix Lerian), a mesma do ORIGEM-DESTINO: o TxId do
   campo 26 está só no plugin. A instituição que usa o Pix JD, ou não usa um plugin, segue a
   seção "Fontes de dados".

O CNPJ vem da organização do Midaz; tipo da conta do CRM (`regulatory_fields.account_type`).

Num tenant com mais de uma organização, o cadastro da instituição no Reporter restringe
`organization.id` à organização dela; sem isso a leitura traz todas, e a geração é recusada
(o CNPJ lido não é o da instituição, ou chegam duas linhas para uma) em vez de escolher uma.
Se o escopo dela é declarado tabela a tabela, inclua nele a `transfer_initiations` do Pix lerian
(de onde vem a chave Pix do campo 25): a tabela lida por junção entra no escopo como as outras, e a
que ele não cobre também faz o Reporter recusar a geração.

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
- `midaz_transaction` (PostgreSQL): o banco transaction do Midaz; as operações (`operation`) e
  as transações (`transaction`) dos lançamentos, com o estorno.
- `midaz_transaction_mongodb` (MongoDB): a metadata das transações do Midaz, no Mongo do
  transaction (coleções `transaction` e `operation`): o que os plugins gravam na transação
  (trilho, direção, E2E) e a marca da perna de tarifa. A configuração padrão do Reporter não a
  traz. No multi-tenant ela aparece quando o Tenant Manager concede ao Reporter o banco
  transaction também em MongoDB; no single-tenant é um bloco `DATASOURCE_*` do Manager com
  `CONFIG_NAME` igual a `midaz_transaction_mongodb`. O registro tem de existir antes de adotar
  esta versão.
- `plugin_crm` (MongoDB): o CRM do Midaz; as contas do caso (`aliases`), com agência e tipo.
- `spi` (PostgreSQL): o plugin de Pix da Lerian (`transfers`, e `transfer_initiations` por
  junção): o TxId do campo 26 e a chave Pix dos campos 24 e 25.
- `pix_jd` (PostgreSQL): o plugin de Pix JD (`transaction`), lido só pelo
  `binding.jd.example.yaml`: o TxId do campo 26.

O mapeamento de exemplo lê a stack Lerian, e os conjuntos do Pix JD ficam vazios nele. A
instituição que liquida o Pix pelo Pix JD aplica o `binding.jd.example.yaml` do documento, o
mapeamento da receita JD: lê o `pix_jd` e declara vazios os conjuntos do Pix Lerian. A receita,
em três passos, está no checklist da implantação, com a pilha mista (Pix JD com TED Lerian).

Quem não usa um plugin apaga as consultas dele no binding e declara vazio cada conjunto
`trilho_*` dele, com o motivo. Não apague o conjunto: sem origem, os campos obrigatórios
dele ficam pendentes e o rascunho não pode ser aprovado. Exemplo:

    trilho_pix_lerian_envios: {emptyReason: "a instituicao nao usa o Pix Lerian"}

## Data, hora, valores e saldo

- **Data (campo 6)**: o dia civil de Brasília do instante do lançamento (`created_at` da
  operação). **Hora (campo 23)**: o mesmo instante em UTC, `hhmmss` (IN 636, art. 3º, VI). Um Pix às
  23:30 de 09/12 em Brasília sai `09122026` e `023000`. O instante tem de chegar ao Reporter
  em UTC; se chegar em outro fuso, a geração é recusada (não sai a hora errada).
- **Valor (campo 10)**: centavos, sem separador e sem sinal (`10000` para R$ 100,00).
- **Natureza (campo 11)**: `C` crédito, `D` débito; operação sem direção recusa a geração.
- **Saldo (campos 12 e 13)**: o saldo da conta depois do lançamento, como a IN pede: o
  disponível que o Midaz gravou na operação, mais o bloqueado (`on_hold`), menos o cheque
  especial usado (gravado no `snapshot` da operação). Em centavos, sem sinal; o campo 13 sai
  `D` se o saldo for devedor e `C` nos demais. A conta no cheque especial sai devedora
  (`1250` e `D` com R$ 12,50 usados).

## Campos que saem em branco ou com sentinela, e por quê

- 14 (`INFO_ADICIONAIS_LOCAL_TRANSACAO`), 17 (canal), 18 e 19 (cidade e UF), 20 a 22 (IP,
  porta, MAC): campos manuais do lançamento (`infoLocal`, `interface`, `codigoCidade`,
  `codigoUf`, `ip`, `portaIp`, `macAddress`). O Midaz não os possui. Vazios, o 17 sai com o
  canal da instituição, o 18 e o 19 com `0000000` e `00` (as sentinelas da IN para
  localização indisponível) e o 14 e o 20 a 22 em branco.
- 24 e 25 (chave Pix): a chave usada no Pix, pela linha do plugin. No envio, a chave do
  recebedor: no Pix lerian, da iniciação do Pix (`transfer_initiations`, pelo
  `initiation_id` da transferência); no Pix JD, da transação (`payee_key`). No recebimento
  pelo Pix JD, a chave do recebedor (`payee_key`). O tipo do plugin vira o código da IN (1
  CPF/CNPJ, 2 telefone, 3 e-mail, 4 aleatória), e o telefone sai só com dígitos, a partir do
  55. Em branco no Pix sem chave (manual ou QR sem chave), no Pix recebido pelo Pix lerian
  (o plugin não grava a chave do recebimento) e fora do Pix.
- 26 (`ID_TRANSACAO_PIX`, `TransactionIdentification <TxId>`; IN 636, Anexo I, EXTRATO,
  campo 26): o TxId que o plugin que liquidou o Pix grava, o mesmo do campo 28 do
  ORIGEM-DESTINO; nunca o EndToEndId, que é outro identificador. Em branco fora do Pix, no Pix
  sem TxId (por chave ou manual, ou QR estático com `***` no lugar do TxId) e no Pix enviado
  pelo Pix JD, que repassa o TxId ao SPI sem guardá-lo; o campo 18 do ORIGEM-DESTINO diz o
  motivo.
- 8: a descrição da operação; vazia, a da transação.

## Nome dos arquivos na entrega

Nas gerações feitas a partir desta versão do documento, o arquivo baixado do Reporter já vem
com o nome que a entrega exige: o número do caso como prefixo, no formato
`999-XXX-999999-99_arquivo.txt` (Memorando de Instrução MI 001 - ASSPA/PGR, v2.2, item 1.5,
b), com a extensão em minúscula, como no formato do memorando e nos arquivos de exemplo
oficiais do Validador do SIMBA, do caso 001-MPF-000001-18 (`001-MPF-000001-18_EXTRATO.txt`).
O número do caso é o informado no parâmetro `caso` da geração, como está no ofício. Este
arquivo é o `<caso>_EXTRATO.txt`; para o caso 001-MPF-005097-79, por exemplo,
`001-MPF-005097-79_EXTRATO.txt`. O nome exato é o do arquivo aprovado; o rascunho baixa com
o prefixo `RASCUNHO_`, para não ser confundido com o que vai ao órgão. Uma geração feita com
uma versão anterior do documento baixa com o nome padrão do Reporter (o identificador da
geração, com extensão `.txt`).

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
arquivo sai vazio (0 byte, sem cabeçalho, IN 636, art. 3º, I) e é aprovado e entregue assim, com
os outros quatro. O contrato declara isso (`filing.allowEmpty`); um Reporter anterior a esse
recurso recusa o contrato na carga.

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

## Quem vem de uma versão anterior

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

- **Cheque especial em duas linhas**: quando um saque passa do saldo disponível, o Midaz
  grava a parte coberta pelo disponível numa operação e a parte tirada do cheque especial
  em outra (chave `overdraft`); um crédito que paga o cheque especial também se divide. O
  arquivo traz as duas linhas, na mesma sessão (campo 27) e com o mesmo código da transação,
  cada uma com o seu valor: o lançamento de R$ 100,00 com R$ 30,00 disponíveis sai como 30,00
  e 70,00; com o disponível já em zero, a parte do disponível sai com R$ 0,00. A linha da
  parte do disponível traz o saldo real da conta; a da parcela traz o saldo da chave de
  cheque especial (menos a dívida, sem o valor bloqueado). Numa transação que também tem
  tarifa, a parcela pode ser da tarifa e sai com o código e a contraparte da transação. Num
  crédito que quita a dívida e sobra saldo, a parcela que paga o cheque especial sai com o
  saldo `000 C`; como o Midaz grava a parcela depois da linha principal, ela pode ser a
  última linha da conta no período e diferir do saldo final do CONTAS, que é o certo. A
  conferência antes da aprovação lista essas transações.
- **Período por investigado**: a ordem pode dar um período de afastamento para cada
  investigado, e esta versão tem um só `inicio`/`fim` por caso (a geração mais nova do
  mesmo `caso` substitui a anterior, então o caso não se divide em duas). Não suportado
  nesta versão; tratar fora do Reporter. Gerar com o período mais amplo poria no arquivo
  movimento fora do afastamento.
- **Saldo gravado por operação, não soma corrida**: o campo 12 sai dos saldos que o Midaz
  gravou em cada operação, na ordem em que gravou. Com lançamento retroativo, ou conta com
  mais de uma chave de saldo, a linha não fecha com o saldo do CONTAS. O motor não tem soma
  corrida.
- **Operação gravada antes do snapshot**: o Midaz passou a guardar o cheque especial usado em
  cada operação a partir de uma versão; a operação anterior não o tem, e o saldo dela sai sem
  o cheque especial (como se fosse zero). A conferência lista esses lançamentos.
- **Conta em ponto flutuante**: o template soma o saldo em ponto flutuante e arredonda ao
  centavo, meio centavo para longe do zero. Com duas casas, o resultado é exato bem abaixo de
  R$ 1e13 (medido com R$ 999.999.999.999,99). Com mais casas (tarifa percentual sem
  arredondamento, rateio por percentual), o meio centavo é decidido com folga de um
  milionésimo de centavo, que vale para saldos até cerca de R$ 1 bilhão.
- **Códigos específicos sem marca**: Pix Saque, Pix Troco, mesma titularidade e boleto saem
  com o código largo (`135`/`261` no Pix, `134`/`259` na TED).
- **Texto sem acento**: descrição e nome da instituição passam pela conversão para ASCII do
  template, e TAB, CR e LF viram espaço: uma quebra de linha não parte o registro. O número
  da conta não passa pela conversão: com TAB, CR ou LF ele recusa a geração. No nome da
  instituição, um caractere fora do ASCII que a conversão não cobre (por exemplo `°`, `’`,
  `–`, `ø`) recusa a geração, porque o arquivo é ASCII (IN 636, art. 3º). A descrição é texto
  livre: até o filtro de transliteração do Reporter, ela pode levar ao arquivo um caractere
  fora do ASCII que a conversão não cobre.
- **Preview do template**: a pré-visualização de template do manager recusa este template,
  porque ele usa macros. A geração não.
- **Ordem**: a ordem do arquivo é a da leitura agrupada por transação e operação, não a
  cronológica.

## Fonte primária

Instrução Normativa BCB 636/2025, art. 2º, IV e § 3º e § 4º; art. 3º; Anexo I, arquivo IV
Extrato; Anexo II (transcrição em `br/bcb/simba/normas/IN-BCB-636-2025.md`; tabela dos
códigos em `br/bcb/simba/tabelas/anexo-ii.yaml`):
https://www.bcb.gov.br/estabilidadefinanceira/exibenormativo?tipo=Instru%C3%A7%C3%A3o%20Normativa%20BCB&numero=636
