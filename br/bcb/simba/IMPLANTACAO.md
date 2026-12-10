# SIMBA: checklist de fontes de dados na implantação

Os cinco arquivos do SIMBA (AGENCIAS, CONTAS, TITULARES, EXTRATO, ORIGEM-DESTINO) leem as
fontes abaixo. O mapeamento de referência lê a stack Lerian (o Pix Lerian pela fonte `spi` e,
no ORIGEM-DESTINO, a TED Lerian pela fonte `plugin-br-ted-lerian`); o Pix JD e a TED via JD são a
alternativa, pela receita JD (seção "Pix JD e TED via JD: a receita JD").

O nome de cada fonte no Reporter (`configName`) tem de ser igual ao `dataSource` do binding,
letra por letra: `midaz_transaction` não é `midaz-transaction` nem `Midaz_Transaction`. O
Reporter procura a fonte pelo nome exato e não tem apelido: fonte com outro nome é fonte que
não existe, e a consulta que a lê sai `dataSourceUnknown` na readiness.

| Fonte | Tipo | O que é | Arquivos | Tabelas ou coleções |
|---|---|---|---|---|
| `midaz_onboarding` | PostgreSQL | banco onboarding do Midaz | todos | `organization` |
| `midaz_transaction` | PostgreSQL | banco transaction do Midaz | todos (`operation`); EXTRATO e ORIGEM-DESTINO (`transaction`) | `operation`, `transaction` |
| `plugin_crm` | MongoDB (reservada) | CRM do Midaz | todos (`aliases`); TITULARES e ORIGEM-DESTINO (`holders`) | `aliases`, `holders` |
| `midaz_transaction_mongodb` | MongoDB | metadata das transações do Midaz (o Mongo do transaction) | EXTRATO, ORIGEM-DESTINO | `transaction`, `operation` |
| `spi` | PostgreSQL | plugin de Pix da Lerian (o padrão) | EXTRATO, ORIGEM-DESTINO | `transfers`, `transfer_initiations` |
| `plugin-br-ted-lerian` | PostgreSQL | TED Lerian, o plugin de TED da Lerian (o padrão) | ORIGEM-DESTINO | `transfers`, `incoming_transfers` |
| `pix_jd` | PostgreSQL | plugin de Pix JD, só na receita JD | EXTRATO, ORIGEM-DESTINO | `transaction` |
| `bank_transfer` | PostgreSQL | plugin de TED da JD, só na receita JD | ORIGEM-DESTINO | `transfers` |
| base da instituição (opcional) | a da instituição | documento de identificação (TITULARES, campos 10 e 11) | TITULARES | a que ela tiver |

Reservada: o Reporter reserva o nome `plugin_crm`, e a API não cria, não renomeia nem apaga
uma fonte com esse nome.

## Antes de assinar os arquivos

1. Liste as fontes do tenant no Console (ou `GET /v1/data-sources`). No multi-tenant,
   `midaz_onboarding`, `midaz_transaction` e `plugin_crm` aparecem como embutidas
   (`builtIn: true`) quando o Tenant Manager concede os bancos do Midaz ao Reporter; a que não
   aparece é uma concessão que o Tenant Manager ainda não fez.
2. `midaz_transaction_mongodb`: o Mongo da metadata das transações do Midaz, registrado como
   MongoDB. O nome tem de ser igual nos dois modos:
   - **multi-tenant**: o Tenant Manager concede ao Reporter o banco `transaction` do tenant
     também em MongoDB. Com essa concessão, a fonte aparece embutida com o nome
     `midaz_transaction_mongodb`, sem cadastro à mão.
   - **single-tenant**: a fonte é um bloco `DATASOURCE_<NOME>_*` na configuração do Manager do
     Reporter (`HOST`, `PORT`, `DATABASE`, `TYPE=mongodb`, `USER`, `PASSWORD` e `CONFIG_NAME`).
     O `<NOME>` do bloco é livre: só o VALOR de `DATASOURCE_<NOME>_CONFIG_NAME` dá o nome da
     fonte. Num bloco novo, chamado pela fonte:

         DATASOURCE_MIDAZ_TRANSACTION_MONGODB_CONFIG_NAME=midaz_transaction_mongodb

     Um bloco que já existe mantém o nome dele e só troca o valor do `CONFIG_NAME`. O Reporter
     não traz esse bloco nem valor padrão para ele: sem `CONFIG_NAME`, o bloco é ignorado, com
     um aviso no log. O Manager lê os blocos ao subir e só cria a fonte cujo nome ainda não
     está registrado; uma fonte apagada conta como registrada e não volta. Reiniciar não muda
     uma fonte já registrada: ela se edita no Console ou com
     `PATCH /v1/data-sources/{dataSourceId}`.
3. Para cada trilho, pergunte se a instituição usa o plugin; se usa, a fonte do plugin existe
   com o nome exato da tabela acima. O mapeamento de referência lê o Pix Lerian e o TED Lerian e
   declara vazios os conjuntos do Pix JD e da TED via JD; a instituição que usa o Pix JD ou a TED
   via JD segue a receita JD (seção abaixo).

   Quem não usa um plugin apaga as consultas dele no binding e declara vazio cada conjunto
   `trilho_*` dele, com o motivo. Não apague o conjunto: sem origem, os campos obrigatórios
   dele ficam pendentes e o rascunho não pode ser aprovado. Exemplo:

       trilho_pix_lerian_envios: {emptyReason: "a instituicao nao usa o Pix Lerian"}

   | Plugin | Mapeamento | EXTRATO: consultas | ORIGEM-DESTINO: consultas | Conjuntos |
   |---|---|---|---|---|
   | Pix Lerian | de referência (`binding.example.yaml`) | `pix_lerian_envios_txid`, `pix_lerian_recebimentos_txid` | `pix_lerian_envios`, `pix_lerian_recebimentos` | `trilho_pix_lerian_envios`, `trilho_pix_lerian_recebimentos` |
   | TED Lerian | de referência (`binding.example.yaml`) | (não lê) | `ted_lerian_enviadas`, `ted_lerian_recebidas` | `trilho_ted_lerian_enviadas`, `trilho_ted_lerian_recebidas` (só ORIGEM-DESTINO) |
   | Pix JD | da receita JD (`binding.jd.example.yaml`) | `pix_jd_envios_txid`, `pix_jd_recebimentos_txid` | `pix_jd_envios`, `pix_jd_recebimentos` | `trilho_pix_jd_envios`, `trilho_pix_jd_recebimentos` |
   | TED via JD | da receita JD (`binding.jd.example.yaml`) | (não lê) | `ted_enviadas`, `ted_recebidas` | `trilho_ted_enviadas`, `trilho_ted_recebidas` (só ORIGEM-DESTINO) |
4. Base da instituição para os campos 10 e 11 do TITULARES (opcional): uma linha por titular,
   com o documento. O titular sem linha na base sai com os campos 10 e 11 em branco. A
   consulta, a junção e a forma da chave estão no manual do TITULARES, seção "Documento de
   identificação de uma base sua". A fonte e a tabela da base entram também no escopo da
   instituição (item 5; passo 4 da receita): sem elas, toda geração e toda prévia de consulta
   do TITULARES são recusadas com RPT-0181.
5. Escopo da instituição: a geração e a prévia de consulta de cada arquivo leem cada tabela
   pelo escopo da instituição que a assinatura declara, e recusam com RPT-0181, que nomeia a
   tabela e a fonte, a tabela de uma fonte que o escopo não cobre; salvar o mapeamento e a
   readiness não mostram a falta. Registradas as fontes (o escopo recusa uma fonte que o tenant
   não tem registrada), ponha no escopo cada fonte da tabela acima que os arquivos assinados
   leem, com as tabelas da última coluna, inclusive as lidas por junção (`transaction` de
   `midaz_transaction` no ORIGEM-DESTINO, `transfer_initiations` de `spi`) e a base do
   item 4: cada tabela filtrada (ao menos uma condição `eq` ou `in` diz quais linhas são da
   instituição) ou compartilhada (toda instituição lê a tabela inteira), ou a fonte inteira. No
   `plugin_crm`, as coleções (`aliases`, `holders`) vão filtradas por `organization_id`, com a
   organização da instituição: compartilhadas, ou a fonte inteira, não dizem a organização, e a
   geração é recusada com RPT-0075. No `plugin-br-ted-lerian`, as tabelas `transfers` e
   `incoming_transfers` vão filtradas por `organization_id`, com a organização da instituição. O escopo se edita na tela de instituições do Reporter no
   Console ou com `PUT /v1/institutions/{institutionId}` e o `If-Match` da versão lida: o `PUT`
   troca nome, CNPJ e escopo de uma vez, então o corpo leva também as fontes que já estão no
   escopo.

## Pix JD e TED via JD: a receita JD

O mapeamento de referência do EXTRATO e do ORIGEM-DESTINO lê a stack Lerian. A instituição que
liquida o Pix pelo Pix JD, ou a TED pelo plugin de TED da JD, usa o mapeamento da receita JD: o
`binding.jd.example.yaml` da pasta de cada um dos dois documentos. Ele é o de referência com as
consultas e os conjuntos do Pix JD e da TED via JD preenchidos e os do Pix Lerian e do TED Lerian
vazios; o resto (Midaz e CRM) tem o mesmo texto do de referência.

1. Registre a fonte JD no tenant e ponha a tabela dela no escopo da instituição (item 5 acima):
   `transaction` do Pix JD, `transfers` da TED via JD. No single-tenant, a fonte é um bloco
   `DATASOURCE_<NOME>_*` do Manager, e os nomes do exemplo são `pix_jd` e `bank_transfer`; no
   multi-tenant, a concessão do Tenant Manager traz a fonte como `plugin-br-pix-jd-api` (Pix JD)
   ou `plugin-br-bank-transfer-api` (TED). Sem a tabela no escopo, a geração e a prévia de
   consulta são recusadas com RPT-0181.
2. Aplique o `binding.jd.example.yaml` do documento como o mapeamento da assinatura, trocando o
   `dataSource:` de cada consulta do Pix JD e da TED pelo nome com que a fonte foi registrada no
   passo 1. Quem usa só um dos dois segue a pilha mista (abaixo).
3. Abra as pendências do mapeamento (seção "Depois de assinar: a readiness") e gere uma prévia
   do ORIGEM-DESTINO com uma TED e um Pix com contraparte: a contraparte sai preenchida pelo
   plugin.

Pilha mista: a instituição que usa a JD num trilho e a stack Lerian no outro não aplica o
`binding.jd.example.yaml` inteiro. Parte do mapeamento de referência e traz do exemplo JD só o
trilho da JD, no lugar do `emptyReason` dos conjuntos dele:

- Pix Lerian e TED via JD: do `binding.jd.example.yaml` do ORIGEM-DESTINO, as consultas
  `ted_enviadas` e `ted_recebidas` e os conjuntos `trilho_ted_enviadas` e `trilho_ted_recebidas`.
  O EXTRATO fica com o de referência, que não lê TED. As consultas `ted_lerian_enviadas` e
  `ted_lerian_recebidas` saem, e os conjuntos do TED Lerian ficam vazios, com o motivo.
- Pix JD e TED Lerian: dos dois `binding.jd.example.yaml`, as consultas `pix_jd_*` e os conjuntos
  `trilho_pix_jd_envios` e `trilho_pix_jd_recebimentos`. As consultas do `spi` saem, e os
  conjuntos do Pix Lerian ficam vazios, com o motivo.

Os passos 1 e 3 valem para a fonte JD que entrou. Declarar vazio o conjunto de um trilho que a
instituição usa tira do arquivo a contraparte desse trilho sem pendência nem lacuna na
readiness: o motor aceita o vazio declarado. Confira na prévia uma transação de cada trilho que
a instituição usa.

Uma assinatura que já existe e adota a versão 1.5.0 do EXTRATO ou do ORIGEM-DESTINO fica com o
mapeamento gravado: a adoção só move a versão. O ORIGEM-DESTINO 1.5.0 traz dois conjuntos novos,
`trilho_ted_lerian_enviadas` e `trilho_ted_lerian_recebidas`, que o mapeamento gravado não
declara: sem origem, os campos obrigatórios deles ficam pendentes e o rascunho não pode ser
aprovado. Por isso toda assinatura do ORIGEM-DESTINO que adota a 1.5.0, com a receita JD ou
não, declara os dois vazios com o motivo (item 3) ou os mapeia antes de aprovar o rascunho.
Para mapeá-los, copie do mapeamento de referência as consultas `ted_lerian_enviadas` e
`ted_lerian_recebidas` e os dois conjuntos, ponha na `metadados_transacao` as colunas
`metadata.tedTransferId` e `metadata.tedIncomingTransferId`, mapeie `tedEnvio` e
`tedRecebimento` no conjunto `lancamentos`, e ponha as tabelas do `plugin-br-ted-lerian` no
escopo da instituição (item 5). Uma assinatura nova parte do mapeamento de referência, da stack
Lerian, e a instituição JD aplica a receita depois de assinar.

## Ordem: a fonte antes da versão

Em cada ambiente, o registro `midaz_transaction_mongodb` tem de existir ANTES de a assinatura
adotar a versão do catálogo que o cita: na mesma janela em que essa versão chega ao ambiente,
nunca depois da adoção. O mapeamento de referência dessa versão lê o nome novo, e é por ele
que a assinatura nova e a troca da fonte (abaixo) procuram a metadata; uma consulta que lê uma
fonte que o tenant não tem sai `dataSourceUnknown`.

Registrada, a fonte entra também no escopo da instituição que a assinatura declara, com as
coleções `transaction` e `operation` (como no passo 2 de "Quem vem de uma versão anterior"):
a geração recusa com RPT-0181 a tabela de uma fonte que o escopo não cobre.

O registro antigo `midaz_metadata` não some com a troca. No single-tenant, o Manager só insere
a fonte que ainda não está registrada (a que já está fica como está); no multi-tenant, a fonte
nova chega pela concessão do Tenant Manager, ao lado da antiga. Nos dois modos a geração
conecta pelo registro, não pela configuração: a assinatura que ainda lê `midaz_metadata`
continua lendo até a troca da fonte.

## Quem vem de uma versão anterior

Na 1.5.0, o ORIGEM-DESTINO pede também os conjuntos da TED Lerian: a assinatura que adota a
1.5.0 os declara vazios ou os mapeia antes de aprovar o rascunho (último parágrafo da receita
JD, acima).

A partir do EXTRATO 1.4.0 e do ORIGEM-DESTINO 1.4.0, as consultas `metadados_transacao` e
`taxas_lancamento` leem `midaz_transaction_mongodb`; as versões anteriores liam
`midaz_metadata`. Adotar a versão nova só move a versão da assinatura: o mapeamento gravado
fica como está, e as duas consultas continuam lendo `midaz_metadata`. Por isso a troca da
fonte é um passo próprio, em cada assinatura do EXTRATO e do ORIGEM-DESTINO, nesta ordem:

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

## Depois de assinar: a readiness

Abra as pendências do mapeamento (`GET /v1/regulatory/subscriptions/{subscriptionId}/gaps`, ou
a tela de mapeamento no Console). Fonte que falta aparece assim, consulta por consulta:

    status: dataSourceUnknown
    detail: data source "midaz_transaction_mongodb" is not registered for this tenant

Fonte registrada que não respondeu sai `schemaUnavailable` (`did not answer`), e a correção é
outra: conexão, não cadastro. Nenhuma das duas impede salvar o mapeamento, então salvar não
prova que ele lê.

Confira que toda consulta do mapeamento está `resolved` (ou `composed`, a que lê outra
consulta e não toca tabela), sem coluna faltando.
