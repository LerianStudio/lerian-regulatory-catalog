# ACCS001 - Atualização diária de relacionamentos (arquivo)

> Documento de leitura. Explica o que este regulatório é e o que a instituição precisa
> configurar para gerá-lo. **Não repete o contrato**: campos, formatos, domínios e lacunas
> estão em `contract.yaml`, e é ele que vale.

## O que é

Arquivo diário do Cadastro de Clientes do Sistema Financeiro Nacional (CCS) com que o participante
informa ao Banco Central as **inclusões, alterações e exclusões de relacionamento** de seus clientes.
O Catálogo de Serviços o descreve como o arquivo "destinado à IF informar a inclusão, a alteração e a
exclusão de relacionamentos da IF" (`catalogo-v513/Vol_V_v513.txt:265-266`). O leiaute é o do item
2.3.1 dos Leiautes de Arquivos e Mensagens (`leiautes-arquivos-mensagens-ccs-v1.2.5.txt:209-247`) e
o esquema é o `ACCS001.xsd` do Banco Central, o de 15/5/2019 (`accs001-xsd-2019-05-15.xsd`), que é byte a
byte o `pkg/bacenlayout/schema/v4/ACCS001.xsd` do br-ccs (`origin/develop@07a3e457`, comparados sem o
`\r`, sha256 `4a94706d…`).

O arquivo é o **delta do dia**: a diferença entre o que o BCB já aceitou (o espelho que o br-ccs
guarda) e o que o cadastro da instituição prova hoje. Cada operação é uma pessoa (CPF/CNPJ) num
participante, com `DtIni` e, quando houver, `DtFim` do relacionamento
(`leiautes-arquivos-mensagens-ccs-v1.2.5.txt:228`; `accs001-xsd-2019-05-15.xsd:40-48`).

## Quem pede e o que fica fora

O pedido vem do **br-ccs**, uma vez por lote aprovado, com o parâmetro `batchId`. Ele baixa o
rascunho, confere o arquivo e o transmite. O Reporter gera; não aprova nem transmite.

O documento não recebe CPF, CNPJ nem data como parâmetro: o declarante e a data de movimento vêm da
linha do lote (`batch_header`), e todas as outras visões do br-ccs são filtradas pelo `config_id`
dessa linha. O que continua sendo do br-ccs: decidir **enviar** o arquivo (inclusive vazio, que o BCB
espera todo dia, `orientacao-tecnica-ccs-v1.1.10.txt:367-368`), cumprir o horário de envio e a
data-base (`resolucao-bcb-179-2022-ccs.txt:38`, `:43-44`; `orientacao-tecnica-ccs-v1.1.10.txt:350-353`),
compactar e transmitir, e as conferências de invariantes do arquivo gerado.

As visões do br-ccs (`plugin_ccs`) têm esquema fixo da Lerian. O cliente **não as remapeia**: o
br-ccs compara as consultas `plugin_ccs` do binding da instituição com a referência e recusa a
diferença. O cliente mapeia só `titulares`, `contas` e `vinculos`.

## O arquivo: leiaute e regras do BCB

O arquivo tem o cabeçalho `BCARQ` e o corpo `CCSArqAtlzDiaria`, com uma `Repet_ACCS001_Pessoa` por
participante (`CNPJBasePart`) e um `Grupo_ACCS001_Pessoa` por operação (`TpOpCCS`, `QualifdrOpCCS`,
`TpPessoa`, `CNPJ_CPFPessoa`, `DtIni`, `DtFim`), seguidos de `QtdOpCCS` e `DtMovto`
(`leiautes-arquivos-mensagens-ccs-v1.2.5.txt:231-247`; `accs001-xsd-2019-05-15.xsd:24-48`). O
`CNPJBasePart` é do esquema de 2019; os Leiautes de 2008 não o trazem.

As regras abaixo são as que o documento **afirma**. Cada uma tem as duas âncoras: o trecho oficial e
o ponto do `template.tpl` deste catálogo que a cumpre (ou a lacuna, dita como lacuna).

| Regra | Trecho oficial | No template | Bate? |
|---|---|---|---|
| **Exclusão (`E`)**: o registro original estava errado e deve ser desconsiderado; a data fim é ignorada na exclusão | `leiautes-arquivos-mensagens-ccs-v1.2.5.txt:214`, `:218` | `template.tpl:216`: `E` de um período do espelho que o cadastro não sustenta, com o `DtIni` do espelho | Sim |
| **Erro de CPF/CNPJ ou de data início**: exclusão do registro errado e nova inclusão, nessa ordem | `…:219-220` | `template.tpl:202`, `:208`: a fase `a` (`E`/`A`) roda inteira antes da fase `i` (`I`) | Sim |
| **Fim de vínculo é alteração (`A`)**, não exclusão; só a data fim se altera | `…:215-217` | `template.tpl:224`, `:251`, `:256`: `A` com o `DtFim` novo | Sim |
| **Reabertura**: o relacionamento que tinha fim volta a aberto | os trechos lidos não descrevem o caso | `template.tpl:225`: `E` do período com fim e `I` do período aberto | Sem âncora própria: é o comportamento do arquivo de hoje, mantido |
| **Qualificador**: domínio `N`, `P`, `C`, `L`, `E`, `H`; o qualificador qualifica inclusão, alteração e exclusão | `orientacao-tecnica-ccs-v1.1.10.txt:380-389`; `leiautes-arquivos-mensagens-ccs-v1.2.5.txt:221-227` | `contract.yaml`: `espelho.qualificador` aceita `N`, `L`, `E`, `C`, `P`. O `H` fica de fora: é da carga de histórico de 2005 (`orientacao-tecnica-ccs-v1.1.10.txt:417-419`) | Sim |
| **`P`** (conta especial/popular): só com o CPF do cliente, com o `DtIni` real da abertura | `leiautes-arquivos-mensagens-ccs-v1.2.5.txt:221-224`; `orientacao-tecnica-ccs-v1.1.10.txt:393-403` | O template **não origina** `P`: toda inclusão sai `N` (`template.tpl:221`, `:225`) e `A`/`E` repetem o qualificador do espelho (`template.tpl:216`, `:224`, `:225`, `:251`, `:256`) | Só como repasse. A OT diz `P` "somente na inclusão" (`:393`) e, ao mesmo tempo, que o qualificador qualifica os três tipos (`:382-383`): o texto lido não diz o qualificador de `A` e `E`, e o arquivo de hoje repete o do espelho |
| **`E`** (investidor estrangeiro, CC5): início de relacionamento com CPF/CNPJ incluído fora da data-base | `orientacao-tecnica-ccs-v1.1.10.txt:413-415` | Igual ao `P`: o template não o origina, só o repete do espelho | Só como repasse |
| **Cotitular**: o cotitular é cliente e entra no arquivo como pessoa do relacionamento | `manual-do-ccs-jul2025.txt:325-326` (nota 13: tipos de vínculo "Titular, Co-titular e Representante, Responsável ou Procurador"); `orientacao-tecnica-ccs-v1.1.10.txt:486-489`, `:496-497`; `resolucao-bcb-179-2022-ccs.txt:5-6`, `:8-11` | `template.tpl:54-60` (a pessoa ligada que não é o titular vira linha da conta) e `template.tpl:270-273` (segunda passada) | Sim. **O ACCS001 não leva tipo de vínculo**: o `Grupo_ACCS001_Pessoa` só tem operação, qualificador, tipo de pessoa, documento e datas (`leiautes-arquivos-mensagens-ccs-v1.2.5.txt:236-243`; `accs001-xsd-2019-05-15.xsd:40-48`). O `TpVinc` é dos arquivos de detalhamento (CCS0002, ACCS005, CCS0004). O código numérico do cotitular não está nos textos oficiais lidos aqui |
| **Titular sem documento**: o relacionamento de conta especial só é informado quando o cliente apresenta o CPF | `leiautes-arquivos-mensagens-ccs-v1.2.5.txt:221-224`; `orientacao-tecnica-ccs-v1.1.10.txt:393-403` | **Não cumprido.** `titulares.documento` e `contas.titularDocumento` são obrigatórios no contrato, e o template não omite a conta até o CPF chegar | Não. Lacuna `titular-sem-documento` (ver abaixo) |
| **Destinatário**: `IdentdDestinatario` é `00038166` (Banco Central) | `leiautes-arquivos-mensagens-ccs-v1.2.5.txt:170`, `:295` | O valor vem do lote (`cabecalho.destinatario`, `^[0-9]{8}$`), impresso em `template.tpl:193` | O contrato valida 8 dígitos; a conferência do valor `00038166` é do br-ccs |
| **Nome do arquivo**: `NomArq` fixo `ACCS001` | `…:213` | `template.tpl:194` | Sim |
| **Número de remessa**: `AAAAMMDD` mais 4 dígitos, acima do último aceito para a data; doze zeros se for o primeiro arquivo | `orientacao-tecnica-ccs-v1.1.10.txt:361-365`; `leiautes-arquivos-mensagens-ccs-v1.2.5.txt:267-272` | `template.tpl:180-181`, `:195`: soma 1 ao último aceito se for do mesmo dia, senão `0001`; sem último aceito, parte de zeros | Sim |
| **Codificação**: UTF-16BE | `orientacao-tecnica-ccs-v1.1.10.txt:843` | `template.tpl:1`: o marcador `reporter:output-encoding=utf-16be` | Sim |
| **Tipo e tamanho do documento**: `F` com 11 posições, `J` com 14 | `orientacao-tecnica-ccs-v1.1.10.txt:348`; `accs001-xsd-2019-05-15.xsd:68-72` | `template.tpl:267`, `:272`: o tipo vem do cadastro e, na falta dele, do tamanho (14 é `J`) | Sim para dígitos. Letra em CNPJ: lacuna `cnpj-alfanumerico-fora-do-xsd` |

### O que o template decide sozinho

O delta, os períodos de cada pessoa, a precedência entre instrumento e titular apagados, a liminar
(a pessoa fica retida nas duas pontas enquanto o bloqueio vale) e a transferência a outro
participante são decididos no template. São regras da instituição e do br-ccs, e não trechos dos
documentos do BCB lidos para este catálogo; por isso não estão na tabela acima.

## Codificação e `\r`

O template começa com `{# reporter:output-encoding=utf-16be #}`: o Reporter converte o resultado e
grava o BOM `FE FF`. No repositório o texto está em UTF-8 sem BOM e sem `\r`. O prólogo
`<?xml version="1.0"?>` fica sem `encoding`, como nos Leiautes
(`leiautes-arquivos-mensagens-ccs-v1.2.5.txt:166`).

## O que o cliente configura

O binding de referência (`binding.example.yaml`) lê duas fontes:

| Fonte | O que é | O que fornece |
|---|---|---|
| `plugin_ccs` | PostgreSQL do br-ccs, visões de esquema fixo | O lote (`batch_header`), o espelho aceito (`mirror_relationship`), as transferências (`mirror_suppressed`), o retrato do conglomerado (`snapshot_conglomerate`) e o das liminares (`snapshot_injunction_document`) |
| `plugin_crm` | MongoDB do CRM do Midaz (uma organização por geração) | Os titulares (`holders`) e os instrumentos (`aliases`), com as partes relacionadas de cada um |

O CRM é lido **com os apagados**: o apagamento lógico do titular ou do instrumento é o fim do
relacionamento. Instrumento sem participante não entra: nem o que não tem o campo, nem o que o tem vazio, só com
espaços ou só com pontuação (o Midaz grava o texto como veio). O campo é cifrado no cadastro e nenhum filtro compara o
texto dele, então o binding de referência escreve o marcador `SEMPART` (`whenBlank`) no participante em branco: o
marcador tem sete caracteres, a base de um participante tem oito, e ele nunca casa com o espelho nem com o
conglomerado. O instrumento, com as partes que traz, fica fora do arquivo, e o dia não é recusado por causa dele.

**Versão mínima do Reporter: 4.16.0-beta.5.** O binding de referência escreve o marcador `-` na agência e no número da
conta com `whenBlank`, e o contrato 0.2.0 faz da agência, do número e do id do instrumento campos obrigatórios e parte da
chave. O marcador não junta nenhum instrumento, porque o id os distingue, e não chega ao arquivo. O `whenBlank` existe no
motor a partir do Reporter 4.16.0-beta.5. Um Reporter anterior (a 4.16.0-rc.2, por exemplo) recusa o binding ao
carregá-lo, por chave desconhecida, e o ACCS001 0.2.0 não gera nele; a lacuna `motor-sem-marcador-de-vazio` do contrato
registra o mesmo limite. Nenhum outro recurso do motor é pré-condição.

## Modelo de dados lido pelo documento (DER)

```mermaid
erDiagram
    BATCH_HEADER ||--o{ MIRROR_RELATIONSHIP : "config_id"
    BATCH_HEADER ||--o{ MIRROR_SUPPRESSED : "config_id"
    BATCH_HEADER ||--o{ SNAPSHOT_CONGLOMERATE : "config_id, movement_date"
    BATCH_HEADER ||--o{ SNAPSHOT_INJUNCTION_DOCUMENT : "config_id, movement_date"
    HOLDERS ||--o{ ALIASES : "holder_id = _id"
    ALIASES ||--o{ RELATED_PARTIES : "array embutido"
```

### Visões do br-ccs (`plugin_ccs`)

| Visão | Colunas lidas | Conjunto do contrato |
|---|---|---|
| `batch_header` | `batch_id`, `config_id`, `movement_date`, `issuer_cnpj_base`, `destinatario_cnpj_base`, `ult_num_remessa_arq` | `cabecalho` (uma linha) |
| `mirror_relationship` | `cnpj_base_part`, `document_hash`, `document`, `person_type`, `start_date`, `end_date`, `qualifier` | `espelho` |
| `mirror_suppressed` | `cnpj_base_part`, `document_hash`, `document`, `transfer_date` | `transferidos` |
| `snapshot_conglomerate` | `cnpj_base_part` | `conglomerado` |
| `snapshot_injunction_document` | `document_hash`, `document` (a linha de hash nulo, retrato vazio, fica de fora) | `liminares` |

### Cadastro da instituição (`plugin_crm`, no binding de referência)

| Coleção | Campo lido | Campo do contrato |
|---|---|---|
| `holders` | `_id`, `document`, `type`, `created_at`, `deleted_at` | `titulares.titularId`, `documento`, `tipo`, `criadoEm`, `removidoEm` |
| `aliases` | `_id` | `contas.instrumentoId` e `vinculos.instrumentoId` (a identidade da conta: a primeira parte da chave) |
| `aliases` | `regulatory_fields.participant_document` | `contas.participante` e `vinculos.participante` (só os 8 primeiros caracteres vão ao arquivo; vazio, o marcador `SEMPART`, que deixa o instrumento fora do arquivo) |
| `aliases` | `banking_details.account` | `contas.conta` e `vinculos.conta` (chave, depois do id; sem número, o marcador `-`; não vai ao arquivo) |
| `aliases` | `banking_details.branch` | `contas.agencia` e `vinculos.agencia` (chave, depois do id; sem agência, o marcador `-`; não vai ao arquivo) |
| `aliases` | `document` | `contas.titularDocumento` |
| `aliases` ⨝ `holders` | `holders.deleted_at` | `contas.titularRemovidoEm` (encerra o relacionamento) |
| `aliases` | `banking_details.opening_date`, `created_at`, `banking_details.closing_date`, `deleted_at` | `contas.abertura`, `criadaEm`, `encerramento`, `removidoEm` |
| `aliases.related_parties[]` | `_id`, `document`, `start_date`, `end_date`, `role` | `vinculos.parteId`, `documento`, `inicio`, `fim`, `papel` (o id da parte e o papel são chave e não vão ao arquivo) |

Cada vínculo repete o contexto da conta (`titularDocumento`, `titularRemovidoEm`, `contaAbertura`,
`contaCriadaEm`, `contaEncerramento`, `contaRemovidoEm`), porque `vinculos` é um conjunto plano.

Uma base que não é o CRM do Midaz entra como fonte adicional (`also`) de `contas` e `vinculos` **só com duas
pré-condições**. (a) Ela precisa expor um **id estável por instrumento**, o `instrumentoId` do contrato: a identidade
da conta é o id, e não o número, e, em `vinculos`, um **id estável por parte relacionada**, o `parteId`: a identidade da
parte é o id, e não a pessoa, o papel e o início (o mesmo id nas duas bases é uma linha só). (b) Vale a premissa de que **uma conta vive numa base só**: o mesmo instrumento nas duas
bases com ids diferentes são duas linhas (o relacionamento sai certo, porque o template une os períodos por pessoa e
participante, mas a precedência da primeira fonte não vale para ele), e com o mesmo id é uma linha só, unida pela regra de
cada coluna. Esta versão do catálogo **não traz** o mapeamento de referência para outra base; ele entra em versão
posterior.

Um instrumento apagado de vez e uma parte removida do instrumento somem da leitura: o espelho fica
sem cobertura (`apagados-de-vez`). A abertura é texto livre no Midaz (`AAAA-MM-DD` ou RFC 3339, com ou sem
deslocamento): chega como foi gravada (`contas.abertura` e `vinculos.contaAbertura` são `string`) e o template a escreve
com `|date:"2006-01-02"`, o mesmo filtro do arquivo de hoje (`accs001.tpl:52`, `:55`, `:91`), que sai o **dia escrito**.
`2026-12-08T22:00:00-03:00` sai `2026-12-08`, e não o dia UTC. O encerramento e as datas das partes são instantes do CRM
e saem no dia UTC (seção "Dia UTC dos instantes"). Nenhuma data é lida como dia civil (`civilDate`), que recusaria o
instante fora da meia-noite UTC: nenhuma data bem escrita recusa a geração, como no arquivo de hoje. Um texto que não é
data (`2026-02-30`) recusa nos dois lados, com o `|date` ("the input is not a date").

A abertura escrita com fração de segundo (`2026-12-08T00:00:00.000Z`, a forma do `toISOString` do JavaScript, ou
`2026-12-08T00:00:00.000-03:00`) também sai o dia escrito, como hoje. O motor cerca o texto que a limpeza de zeros do
renderizador reescreveria, e uma fração que termina em zero é um deles; o `|date` não lê o texto cercado e recusaria o
dia que o arquivo de hoje escreve. Por isso o template lê `contas.aberturaDia` e `vinculos.contaAberturaDia`, os 10
primeiros caracteres da abertura, que o motor corta do texto sem a cerca (`prefixOf`), e o `pattern` de `abertura` e de
`contaAbertura` confere a hora, os minutos, os segundos e o deslocamento que o corte deixa de fora, nos mesmos limites
do `time.Parse` do Go que o `|date` usa (hora de 0 a 23, deslocamento até `24:00`; o instante sem fuso e a fração com
vírgula são lidos, como hoje). O que o `|date` recusava continua recusado: `2026-12-08T25:00:00Z` pelo `pattern` e
`2026-02-30` pelo `|date` do dia cortado. A prova byte a byte confere a abertura com fração zero, com fração diferente
de zero, com fração zero e deslocamento, com fração em vírgula, sem fuso e com a hora que não existe.

## Diferenças para o `accs001.tpl` do br-ccs de hoje

Referência: `reporter-templates/accs001.tpl` do br-ccs (`origin/develop@07a3e457`, sha256 `7571373b29bb76930d670d0438867fe462b41a5483b251aa50a7d21b40913381`).

A comparação leu os dois templates e os dois contratos e, na prova byte a byte (`tools/ccs_parity/`), renderizou o
ACCS001 dos dois lados, com os mesmos dados. Saem **iguais, byte a byte**: a atualização diária com inclusão, encerramento
e exclusão; o evento entre 00:00 e 03:00 UTC; as datas escritas de várias formas; o mesmo número de conta em duas agências
e a conta de pagamento sem agência; a conta sem número (uma, duas, e uma apagada ao lado de outra, viva); duas contas vivas
de mesmo número; o instrumento apagado e cadastrado de novo com o mesmo número, com dias de intervalo (o fim do antigo e o
início do novo, como hoje) e no mesmo dia (o período segue contínuo); o vínculo de uma conta recriada; e dois instrumentos
de mesmo número, ou de números diferentes em ordem de texto inversa à dos ids, cujas operações entram na mesma fase do
arquivo, com os ids na ordem em que o cadastro os entrega; a mesma parte nos dois instrumentos; a mesma pessoa ligada duas
vezes ao mesmo instrumento, com o mesmo papel e início, que sai uma vez (duas vezes, três, com papéis diferentes e com inícios
diferentes); as partes de um instrumento na ordem em que o cadastro as lista; e dois participantes que só estão no
conglomerado, cuja ordem de texto é a inversa da ordem dos instrumentos. A conta sem registro de titular sai igual depois da
diferença aprovada `conta-sem-registro-de-titular`. Três casos saem diferentes, só na ordem das operações de uma pessoa, e o
produto os aprovou em 2026-12-22: os instrumentos com os ids fora da ordem em que o cadastro os entrega
(`ordem-dos-periodos-por-id-do-instrumento`), a pessoa titular de um instrumento e parte de outro
(`contas-antes-das-partes-na-ordem-da-pessoa`) e as partes de um instrumento que o cadastro lista fora da ordem dos ids delas
(`ordem-das-partes-no-instrumento`). As outras diferenças desta seção vêm só da leitura: nenhum desses cenários faz uma delas
mudar o arquivo. Cada diferença tem um identificador estável, `(id: ...)`, que testes e ferramentas podem citar. A diferença
**aprovada** é a que o produto aprovou; a **de mecânica** não muda o arquivo de um dado válido. Nenhuma diferença deste
documento está sem aprovação, e a prova byte a byte só sai com erro quando sobra uma.

**Diferença aprovada: a conta sem registro de titular entra no arquivo.** (id: `conta-sem-registro-de-titular`)

- **Hoje**: o instrumento é ligado ao titular pelo `holder_id`, procurado em `holders`. O instrumento
  cujo cadastro de titular não existe não casa com nenhum titular e fica de fora
  (`accs001.tpl:50-52`, `:69`).
- **Neste documento**: o titular da conta é o `document` do próprio instrumento, e todo documento de
  conta ou de vínculo sem cadastro de titular passa pela segunda passada (`template.tpl:51-53`,
  `:169-173`, `:270-273`).
- **Âncora oficial**: cliente é quem "detenha a titularidade de contas ou ativos financeiros"
  (`resolucao-bcb-179-2022-ccs.txt:6`); o CCS armazena o CPF/CNPJ do cliente e as datas de início e de
  término do relacionamento (`:8-11`); a instituição responde pela exatidão e pela atualização diária
  desses dados (`:36`). O texto não menciona cadastro de titular da instituição: a titularidade que
  conta é a da conta.

**Diferença aprovada: as operações de uma pessoa saem na ordem dos ids dos instrumentos, e não na ordem em que o CRM os entrega.** (id: `ordem-dos-periodos-por-id-do-instrumento`)

- **Hoje**: o template lê os instrumentos na ordem em que o Reporter os recebe do CRM (`accs001.tpl:52`, `:66-69`) e escreve
  as operações de uma pessoa nessa ordem. O Reporter lê o Mongo sem pedir ordem (nenhum `SetSort`:
  `pkg/reporter/mongodb/datasource_query.go:187-203`, `:447`; `pkg/reporter/engine/connector_mongo.go:608`, `:635`, em
  `reporter@5ba729fc`), então a ordem é a que o Mongo devolve.
- **Neste documento**: o motor ordena as linhas de `contas` e de `vinculos` pela chave, como texto, e o id do instrumento é
  a primeira parte dela: as operações de uma pessoa saem na ordem dos ids, qualquer que seja o número da conta, e os
  instrumentos de uma pessoa saem na ordem de hoje quando o CRM os entrega na ordem dos ids. Só quando o CRM os entrega fora
  dessa ordem, as mesmas operações saem em outra ordem (dois períodos da mesma pessoa trocam de lugar), sem mudar o que o
  arquivo diz de cada pessoa. Medido na prova byte a byte (`fe-arquivo-mesmo-numero-com-ids-fora-da-ordem-de-leitura`).
- **Alcance**: o `_id` do instrumento no Midaz é um UUID v7, gerado na criação (`create-instrument.go:54`,
  `midaz origin/develop@f57fb2d1b`), e a ordem do texto é a da criação. A ordem natural da coleção, a que a leitura devolve,
  não foi verificada como sendo a da criação, e nada nesta leitura a garante: pode acontecer com o Midaz. A API do CRM lista
  por `_id` crescente (`instrument_query.mongodb.go:57`, mesmo commit), mas não é o caminho desta leitura.
- **Âncora oficial**: sem fonte. Nenhum texto oficial lido diz em que ordem as operações de uma pessoa aparecem no arquivo.
- **Aprovação**: aprovado pelo produto em 2026-12-22.

**Diferença aprovada: a pessoa que é titular de um instrumento e parte de outro tem as operações dos instrumentos de que é titular antes das dos de que é parte.** (id: `contas-antes-das-partes-na-ordem-da-pessoa`)

- **Hoje**: as linhas de uma pessoa são ordenadas pela posição do instrumento e, dentro dele, a conta (`accs001.tpl:52`) vem
  antes das partes (`:58`, `:63`): conta e partes intercaladas, instrumento a instrumento.
- **Neste documento**: o template escreve primeiro as linhas de `contas` da pessoa e depois as de `vinculos`
  (`template.tpl:53`, `:59`). Quem é parte de um instrumento mais antigo e titular de um mais novo, os dois do mesmo
  participante, com períodos que não se tocam, tem as duas operações em ordem trocada, mesmo com os ids na ordem de leitura. Medido na prova byte a byte
  (`fi-arquivo-pessoa-titular-de-um-instrumento-e-parte-de-outro`).
- **Âncora oficial**: sem fonte, como acima.
- **Aprovação**: aprovado pelo produto em 2026-12-22.

**Diferença aprovada: as partes de um mesmo instrumento saem na ordem dos ids delas, e não na ordem em que o cadastro as lista.** (id: `ordem-das-partes-no-instrumento`)

- **Hoje**: a posição de uma parte é a do instrumento e o contador do laço de `related_parties` (`accs001.tpl:58`, `:63`):
  as partes saem na ordem em que o cadastro as lista.
- **Neste documento**: as linhas de `vinculos` de um instrumento saem pela chave, e o id da parte (`parteId`) vem logo depois
  do titular, antes do documento, do início e do papel: as partes saem na ordem dos ids. O Midaz grava um id em cada parte
  relacionada (`components/ledger/internal/crm/adapters/mongodb/instrument/instrument.go:72-74`, `midaz origin/develop@f57fb2d1b`), um UUID v7 gerado
  quando a parte é cadastrada (`create-instrument.go:100-108`) ou acrescentada ao instrumento, no fim da lista
  (`update-instrument.go:75-106`), então a ordem dos ids é a da lista do cadastro e o arquivo sai como o de hoje. Medido na prova
  byte a byte: a mesma pessoa em dois papéis e períodos que não se tocam no mesmo instrumento, o tardio listado antes
  (`fj-arquivo-pessoa-com-dois-papeis-no-mesmo-instrumento`), sai igual. Antes de o id da parte entrar na chave, as partes saíam
  ordenadas pelo documento, pelo início e pelo papel, e esse caso saía com os dois períodos trocados.
- **Alcance**: só difere quando a lista do cadastro está fora da ordem dos ids das partes, o que o Midaz não faz ao cadastrar
  uma parte (`GenerateUUIDv7` chama `uuid.NewV7` do `google/uuid` v1.6.0, a versão do `go.mod` do Midaz, que nunca devolve um
  valor menor ou igual ao anterior dentro de um processo: `version7.go:77-103`), mas pode acontecer se duas réplicas com
  relógios diferentes acrescentarem partes ao mesmo instrumento, ou com um cadastro gravado fora da API do Midaz: as mesmas
  operações saem na ordem dos ids. Medido na prova byte a byte (`fz-arquivo-partes-com-ids-fora-da-ordem-da-lista`).
- **Âncora oficial**: sem fonte, como acima.
- **Aprovação**: aprovado pelo produto em 2026-12-22.

Outras diferenças, aprovadas ou de mecânica, sem regra do BCB por trás:

- (id: `documentos-normalizados`) Os documentos chegam normalizados pelo contrato (`normalize: alphanumeric`: letras
  maiúsculas e dígitos), no lugar da cadeia `cut` de `.`, `/`, `-` e espaço do template de hoje (`accs001.tpl:48`).
- (id: `chave-da-conta`) **A identidade da conta é o id do instrumento.** A conta passa a ter chave:
  `[instrumentoId, participante, agencia, conta, titularDocumento]` (`contract.yaml`, conjunto `contas`), em que
  `instrumentoId` é o `_id` do cadastro da conta no CRM, a primeira parte da chave. O template de hoje lê por instrumento e
  não tem chave; com o id, cada instrumento do cadastro é uma linha, como o arquivo de hoje lê. O arquivo é por pessoa e
  participante: o template une os períodos por pessoa e participante e nunca lê a agência nem o número da conta
  (`template.tpl:53`, `:59`), e o número da conta não é impresso. Por isso o número não pode ser a identidade: um
  instrumento sem número, dois instrumentos vivos de mesmo número e um instrumento apagado e cadastrado de novo com o mesmo
  número seriam recusados ou juntados numa linha só, e o arquivo sairia sem o fim do período antigo e o início do novo. Só o
  `_id` do alias distingue o instrumento apagado da sua recriação (o `account_id` pode ser reaproveitado). A agência e o
  número ficam na chave, depois do id, e os dois levam o marcador `-` (`whenBlank`, `binding.example.yaml`) quando a fonte
  os deixa vazios, porque uma chave precisa de um valor em toda linha: o marcador não junta nada, porque o id distingue os
  instrumentos, e não chega ao arquivo. O id é a primeira parte porque o motor ordena as linhas pela chave, como texto, e o
  template escreve as operações de uma pessoa na ordem das linhas de `contas`: com o id primeiro, os instrumentos saem na
  ordem dos ids, que é a da criação (`_id` é um UUID v7), e não na ordem de texto da agência e do número. É a ordem em
  que o arquivo de hoje os lê quando o CRM os entrega na ordem dos ids. Em dado válido o arquivo sai como o de hoje, e o
  que muda nele é só a ordem das operações de uma pessoa, nos casos de
  `ordem-dos-periodos-por-id-do-instrumento`, `contas-antes-das-partes-na-ordem-da-pessoa` e
  `ordem-das-partes-no-instrumento`, descritos abaixo. Dois vêm da chave
  (`ordem-dos-periodos-por-id-do-instrumento` e `ordem-das-partes-no-instrumento`); o terceiro,
  `contas-antes-das-partes-na-ordem-da-pessoa`, vem da estrutura do template, que escreve todas as linhas de `contas`
  antes de todas as de `vinculos`. Com o id na chave, duas linhas só repetem a chave se a
  mesma linha vier duas vezes (em `vinculos`, a mesma parte, com o mesmo `parteId`): o contrato não declara mais preferência
  entre linhas de uma fonte (`withinSource`), e a leitura repetida é recusada pela conferência do grão (RPT-0138), como em
  qualquer conjunto.
  **A identidade da parte é o id dela.** Em `vinculos`, o `parteId` (o `_id` da parte
  relacionada dentro do instrumento, que o Midaz grava para cada parte) entra na chave logo depois do titular. O Midaz confere
  cada parte sozinha ao cadastrá-la (`ValidateRelatedParties`, `validate-related-party.go:60-73`, `midaz origin/develop@f57fb2d1b`)
  e o PATCH do instrumento acrescenta partes com ids novos, sem comparar com as que já existem e sem chave de idempotência
  (`update-instrument.go:75-106`): a mesma pessoa, com o mesmo papel e início, pode constar duas vezes no mesmo instrumento. O
  template de hoje lê o instrumento por vez e, de duas entradas iguais, escreve a pessoa uma vez, porque o início já visto
  não se repete (`accs001.tpl:179`, `:391`, macro `seen_start`). O catálogo escreve do mesmo jeito: as duas partes são duas
  linhas, com ids diferentes, e o template, que une os períodos por pessoa e participante, as escreve uma vez
  (`template.tpl:107`, `:210`). Sem o id na chave, as duas linhas repetiam a chave e a geração do dia era recusada (RPT-0138).
  Medido na prova byte a byte, sem mudar o template: a parte duas vezes (`fk-arquivo-parte-repetida-no-mesmo-instrumento`),
  três vezes (`fw-arquivo-parte-repetida-tres-vezes-no-mesmo-instrumento`), com papéis diferentes
  (`fx-arquivo-parte-repetida-com-papeis-diferentes`) e com inícios diferentes
  (`fy-arquivo-parte-repetida-com-inicios-diferentes`) saem iguais ao de hoje. A parte sem id (o campo é obrigatório)
  recusa a geração com a mensagem do campo, em vez de responder errado. O id, que o Midaz grava como UUID v7, também põe as
  partes de um instrumento na ordem em que foram acrescentadas (`ordem-das-partes-no-instrumento`, abaixo).
- (id: `titular-na-chave-da-conta`) O titular faz parte da chave porque o Midaz só confere a unicidade da conta entre
  instrumentos vivos: o instrumento apagado do titular D1 e o vivo de D2 podem repartir participante e conta, e
  cada um sai como o seu relacionamento, como no template de hoje. Sem o titular na chave, a
  consolidação os juntaria e recusaria a geração diária de vez. O mesmo vale para `vinculos`, cuja
  chave é `[instrumentoId, participante, agencia, conta, titularDocumento, parteId, documento, inicio, papel]`: a mesma
  parte, com o mesmo papel e início, na conta apagada de D1 e na viva de D2 são dois vínculos, e o da era de D1
  não some do arquivo.
- (id: `dia-utc-dos-instantes`) **O dia dos instantes do CRM é o mesmo de hoje (dia UTC), por exceção temporária.** Ver a
  seção "Dia UTC dos instantes" abaixo. Teste: `test_each_ccs_contract_declares_the_timezone_that_cuts_the_crm_instants_on_the_utc_day`.
- (id: `desempate-no-mesmo-segundo`) A data de criação do titular chega sem fração de segundo; o desempate entre dois
  cadastros do mesmo documento criados no mesmo segundo cai no `titularId` (`template.tpl:38-40`, `template.tpl:265`;
  hoje o mais novo vence pela fração, `accs001.tpl:48`).
- (id: `ordem-das-pessoas`) Dentro de cada participante, as pessoas saem na ordem do `titularId`, que é a chave do
  conjunto `titulares`, e não na ordem em que o CRM entrega os titulares (`accs001.tpl:529`; no catálogo,
  `template.tpl:262`). A pessoa que só existe em `contas` ou `vinculos` já saía em ordem de documento nos dois
  (`accs001.tpl:538`; no catálogo, `template.tpl:271`).
- (id: `mecanica-sem-efeito-na-saida`) Mecânica sem efeito na saída: `cabecalho.x` no lugar de
  `plugin_ccs.batch_header.0.x`, e a data de apagamento do titular lida na linha da conta.

## Dia UTC dos instantes (exceção temporária)

- **O que sai.** Os instantes do CRM do Midaz chegam do Mongo como instante RFC 3339: o apagamento do
  titular, da conta e do instrumento (`titulares.removidoEm`, `contas.removidoEm`,
  `contas.titularRemovidoEm`, `vinculos.contaRemovidoEm`, `vinculos.titularRemovidoEm`) e a criação da
  conta (`contas.criadaEm`, `vinculos.contaCriadaEm`), e o encerramento e as datas das partes
  (`contas.encerramento`, `vinculos.inicio`, `vinculos.fim`, `vinculos.contaEncerramento`), que o binding lê sem
  `civilDate`. A criação é o `DtIni` quando não há abertura, e a
  exclusão é o `DtFim` quando não há encerramento. O contrato declara `metadata.timezone: UTC`, e o
  motor corta o instante nesse fuso: sai o **dia UTC**, o mesmo que o `|date` do template de hoje do
  br-ccs escreve (`accs001.tpl:48`, `:52`, `:55-57`). O arquivo sai igual, byte a byte, ao de hoje. O
  dia do arquivo de hoje é o do fuso do processo do worker do Reporter, UTC quando o pod não define TZ,
  que é o padrão: a comparação byte a byte só vale depois de conferir esse fuso.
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
  22h30 de 01/03/2026 em Brasília (01:30 UTC de 02/03) sai com `DtIni` 2026-03-02; uma exclusão no mesmo
  horário sai com `DtFim` 2026-03-02. O mesmo vale para o encerramento e as datas das partes: o vínculo de uma parte
  que termina às 22h de 08/12/2026 em Brasília (01:00 UTC de 09/12) sai com `DtFim` 2026-12-09, e o encerramento de
  uma conta à meia-noite de Brasília (03:00 UTC) sai no mesmo dia. Nenhum instante recusa a geração.
- **A abertura não é instante.** Ela é texto: sai o dia escrito, em qualquer deslocamento, e não depende do fuso do
  contrato nem do processo.
- **Se o fuso for trocado.** Passar `metadata.timezone` para `America/Sao_Paulo` faz esses eventos
  saírem com o dia de Brasília, o que altera arquivos já gerados e aceitos: versão **major**, com a
  explicação do que muda para quem já adotou (`CONTRIBUTING.md` do catálogo, seção Versionar). Os testes
  de dia de `tools/test_validate.py`
  (`test_each_ccs_contract_declares_the_timezone_that_cuts_the_crm_instants_on_the_utc_day`) reprovam até que sejam
  atualizados de propósito.

## O que o modelo não cobre hoje

- **Titular sem documento** (`titular-sem-documento`). O BCB só quer o relacionamento de conta
  especial quando o cliente apresenta o CPF, com o `DtIni` real e o qualificador `P`
  (`leiautes-arquivos-mensagens-ccs-v1.2.5.txt:221-224`; `orientacao-tecnica-ccs-v1.1.10.txt:393-403`).
  O contrato exige o documento do titular e o template não origina o `P`. Hoje isso quer dizer: a
  conta não é omitida até o CPF chegar, e a geração pode recusar. Não é a regra do BCB.
- **CNPJ alfanumérico** (`cnpj-alfanumerico-fora-do-xsd`). O esquema aceita só `[0-9]{11}|[0-9]{14}`
  em `CNPJ_CPFPessoa` (`accs001-xsd-2019-05-15.xsd:70-71`) e `[0-9]{8}` em `CNPJBasePart` (`:51-54`).
- **Mais de uma organização do CRM** (`uma-organizacao-por-geracao`). O Reporter lê uma organização
  por geração: um conglomerado com membros em mais de uma gera um arquivo incompleto.
- **Chave da conta como escrita** (`chave-da-conta-como-escrita`). Uma conta, uma agência ou o documento do
  titular grafado de modo diferente nas duas bases vira duas linhas.
- **Cadastro em modo envelope** (`busca-cifrada-envelope`): o Reporter não decifra o documento e a
  geração falha.
