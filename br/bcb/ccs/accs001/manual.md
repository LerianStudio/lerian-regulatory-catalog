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
| **Cotitular**: o cotitular é cliente e entra no arquivo como pessoa do relacionamento | `manual-do-ccs-jul2025.txt:325-326` (nota 13: tipos de vínculo "Titular, Co-titular e Representante, Responsável ou Procurador"); `orientacao-tecnica-ccs-v1.1.10.txt:486-489`, `:496-497`; `resolucao-bcb-179-2022-ccs.txt:5-6`, `:8-11` | `template.tpl:54-60` (a pessoa ligada que não é o titular vira linha da conta) e `:270-273` (segunda passada) | Sim. **O ACCS001 não leva tipo de vínculo**: o `Grupo_ACCS001_Pessoa` só tem operação, qualificador, tipo de pessoa, documento e datas (`leiautes-arquivos-mensagens-ccs-v1.2.5.txt:236-243`; `accs001-xsd-2019-05-15.xsd:40-48`). O `TpVinc` é dos arquivos de detalhamento (CCS0002, ACCS005, CCS0004). O código numérico do cotitular não está nos textos oficiais lidos aqui |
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
relacionamento. Instrumento sem participante não entra.

**Versão mínima do Reporter: 4.16.0-beta.5.** O binding de referência escreve o marcador `-` na agência da conta
com `whenBlank`, e o contrato 0.2.0 faz da agência um campo obrigatório e parte da chave. O `whenBlank`
existe no motor a partir do Reporter 4.16.0-beta.5. Um Reporter anterior (a 4.16.0-rc.2, por exemplo) recusa o
binding ao carregá-lo, por chave desconhecida, e o ACCS001 0.2.0 não gera nele; a lacuna `motor-sem-marcador-de-vazio`
do contrato registra o mesmo limite.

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
| `aliases` | `regulatory_fields.participant_document` | `contas.participante` (só os 8 primeiros caracteres vão ao arquivo) |
| `aliases` | `banking_details.account` | `contas.conta` e `vinculos.conta` (chave, junto com o participante, a agência e o titular; sem número, a geração é recusada) |
| `aliases` | `banking_details.branch` | `contas.agencia` e `vinculos.agencia` (chave; sem agência, o marcador `-`; não vai ao arquivo) |
| `aliases` | `document` | `contas.titularDocumento` |
| `aliases` ⨝ `holders` | `holders.deleted_at` | `contas.titularRemovidoEm` (encerra o relacionamento) |
| `aliases` | `banking_details.opening_date`, `created_at`, `banking_details.closing_date`, `deleted_at` | `contas.abertura`, `criadaEm`, `encerramento`, `removidoEm` |
| `aliases.related_parties[]` | `document`, `start_date`, `end_date`, `role` | `vinculos.documento`, `inicio`, `fim`, `papel` (o papel é chave e não vai ao arquivo) |

Cada vínculo repete o contexto da conta (`titularDocumento`, `titularRemovidoEm`, `contaAbertura`,
`contaCriadaEm`, `contaEncerramento`, `contaRemovidoEm`), porque `vinculos` é um conjunto plano.

Uma base que não é o CRM do Midaz entra como fonte adicional (`also`) de `contas` e `vinculos`, e a
mesma conta nas duas bases é uma linha só, unida por participante, agência, número e titular como cada fonte os
grava. Esta versão do catálogo **não traz** o mapeamento de referência para outra base; ele entra em
versão posterior.

Um instrumento apagado de vez e uma parte removida do instrumento somem da leitura: o espelho fica
sem cobertura (`apagados-de-vez`). A abertura é texto livre no Midaz (`AAAA-MM-DD` ou RFC 3339, com ou sem
deslocamento): chega como foi gravada (`contas.abertura` e `vinculos.contaAbertura` são `string`) e o template a escreve
com `|date:"2006-01-02"`, o mesmo filtro do arquivo de hoje (`accs001.tpl:52`, `:55`, `:91`), que sai o **dia escrito**.
`2026-12-08T22:00:00-03:00` sai `2026-12-08`, e não o dia UTC. O encerramento e as datas das partes são instantes do CRM
e saem no dia UTC (seção "Dia UTC dos instantes"). Nenhuma data é lida como dia civil (`civilDate`), que recusaria o
instante fora da meia-noite UTC: nenhuma data bem escrita recusa a geração, como no arquivo de hoje. Um texto que não é
data (`2026-02-30`) recusa nos dois lados, com o `|date` ("the input is not a date").

## Diferenças para o `accs001.tpl` do br-ccs de hoje

Referência: `reporter-templates/accs001.tpl` do br-ccs (`origin/develop@07a3e457`, sha256 `7571373b29bb76930d670d0438867fe462b41a5483b251aa50a7d21b40913381`).

A comparação leu os dois templates e os dois contratos e, na prova byte a byte (`tools/ccs_parity/`), renderizou o
ACCS001 dos dois lados, com os mesmos dados, em nove cenários: a atualização diária com inclusão, encerramento e
exclusão e o evento entre 00:00 e 03:00 UTC saem iguais, byte a byte; o mesmo número de conta em duas agências e a conta
de pagamento sem agência saem iguais ao arquivo de hoje (a agência na chave e o marcador do vazio não aparecem no
arquivo); a conta sem registro de titular sai igual depois da diferença aprovada `conta-sem-registro-de-titular`; e
quatro casos saem no arquivo de hoje e são recusados pelo catálogo (`conta-exigida-e-unica`, aprovada como temporária): duas
contas vivas com a mesma chave, uma conta sem número, duas contas sem número na mesma agência e um instrumento sem
número apagado ao lado de outro, vivo, do mesmo titular, participante e agência. As outras diferenças desta seção vêm só
da leitura: nenhum dos nove cenários faz uma delas mudar o arquivo. Cada diferença tem um
identificador estável, `(id: ...)`, que testes e ferramentas podem citar. A diferença **aprovada** é a que o produto aprovou; a
**aprovada como temporária** é a que o produto aprovou só por enquanto, com a condição de uso de "Antes de habilitar este
documento para um cliente"; a **de mecânica** não muda o arquivo de um dado válido; as **ainda não aprovadas** ficam à
parte, no fim da seção, e não valem como aprovadas. A prova byte a byte lê as aprovadas como aprovadas, as temporárias
com o estado próprio e só sai com erro quando sobra diferença não aprovada.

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

Outras diferenças, aprovadas ou de mecânica, sem regra do BCB por trás:

- (id: `documentos-normalizados`) Os documentos chegam normalizados pelo contrato (`normalize: alphanumeric`: letras
  maiúsculas e dígitos), no lugar da cadeia `cut` de `.`, `/`, `-` e espaço do template de hoje (`accs001.tpl:48`).
- (id: `chave-da-conta`) A conta passa a ter chave: `[participante, agencia, conta, titularDocumento]` (`contract.yaml`,
  conjunto `contas`). O template de hoje lê por instrumento e não tem chave. A agência é chave porque o mesmo número de
  conta existe em agências diferentes do mesmo titular e do mesmo participante, e cada uma é um instrumento. Uma chave
  precisa de um valor em toda linha, e a conta de pagamento não tem agência: o binding escreve o marcador `-` no lugar
  da agência vazia (`whenBlank`, `binding.example.yaml`), antes de o motor unir as linhas. O marcador só serve à chave:
  o template não lê a agência (`template.tpl:53`, `:59`), e ele não aparece no arquivo. Com a agência na chave e o
  marcador, o mesmo número em duas agências e a conta sem agência saem como no arquivo de hoje. **O número da conta não
  tem marcador, de propósito.** Um texto fixo no lugar do número dá a mesma chave a todo instrumento sem número do
  mesmo titular, participante e agência, e a união de um instrumento apagado com um vivo (`withinSource.prefer`,
  `whenKeyRepeats: combine`) fica com a linha do vivo e deixa o fim do apagado de fora do arquivo, sem recusar nada.
  Por isso o instrumento sem número recusa a geração, como as duas contas vivas de mesma chave: o que a chave obriga a
  recusar está em "Diferenças aprovadas como temporárias" (`conta-exigida-e-unica`).
- (id: `titular-na-chave-da-conta`) O titular faz parte da chave porque o Midaz só confere a unicidade da conta entre
  instrumentos vivos: o instrumento apagado do titular D1 e o vivo de D2 podem repartir participante e conta, e
  cada um sai como o seu relacionamento, como no template de hoje. Sem o titular na chave, a
  consolidação os juntaria e recusaria a geração diária de vez. O mesmo vale para `vinculos`, cuja
  chave é `[participante, agencia, conta, titularDocumento, documento, inicio, papel]`: a mesma parte, com o
  mesmo papel e início, na conta apagada de D1 e na viva de D2 são dois vínculos, e o da era de D1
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

### Diferenças aprovadas como temporárias

O produto aprovou as duas diferenças abaixo em 2026-12-21, só como temporárias e com a mesma condição de uso: este documento
não é habilitado para um cliente antes de o motor do Reporter ter os dois recursos descritos em "Antes de habilitar este
documento para um cliente".

**Diferença aprovada como temporária: toda conta precisa de número, e só uma conta viva por participante, agência, número e titular.** (id: `conta-exigida-e-unica`)

- **Hoje**: o template lê por instrumento e não usa o número da conta nem a agência (`accs001.tpl:52`): um instrumento
  sem número, duas contas sem número, ou dois instrumentos vivos do mesmo titular com o mesmo número e a mesma agência,
  saem como relacionamentos como quaisquer outros. Um instrumento sem número apagado ao lado de outro, vivo, do mesmo
  titular, participante e agência sai com o fim do apagado e o início do novo.
- **Neste documento**: a consolidação de `contas` recusa a geração do dia em dois casos. (a) Um instrumento sem número:
  o `conta` é obrigatório e é chave, e a linha sem ele é recusada (`contract.yaml`, conjunto `contas` e lacuna
  `instrumento-sem-conta`; o template lê `contas` em `template.tpl:53`). Isso vale também para duas contas sem número,
  e para uma sem número apagada ao lado de uma viva. (b) Duas contas vivas do mesmo titular, com o mesmo participante,
  a mesma agência e o mesmo número na mesma base: a ordem não as distingue. Não recusam: o mesmo número em duas
  agências e a conta de pagamento sem agência. O Midaz só barra o caso (b) em parte: ele recusa criar a conta que outro
  instrumento vivo da organização já tem, com o mesmo `bank_id` e o mesmo número, e a agência igual ou vazia em um dos
  lados (`validate-instrument-bank-account.go:112-120`). Mas não confere nada quando o `bank_id` ou o número está em
  branco (`validate-instrument-bank-account.go:25`), e então o caso (b) com o `bank_id` em branco e o caso (a) podem
  existir (leitura do Midaz em `origin/develop@c6e4310cb`). Os dois casos travam o arquivo inteiro.
- **Por que não há marcador fixo para o número**: um texto fixo (o `whenBlank`) no lugar do número daria a mesma chave
  a todo instrumento sem número do mesmo titular, participante e agência. Dois instrumentos sem número diferentes, um
  apagado e um vivo, se dobrariam numa linha só (o vivo vence), e o arquivo do dia sairia sem o fim do apagado, sem
  nenhuma recusa. Uma recusa visível é preferida a um arquivo com um fim faltando.
- **O que falta no motor**: ele não tem "usar outra coluna quando vazia" (o id do instrumento no lugar do número que
  falta) nem "combinar com alerta" duas linhas vivas de mesma chave: a união de duas linhas vivas da mesma chave é
  recusada (`consolidate_within.go`). Com um dos dois, o catálogo distinguiria os instrumentos sem número e a recusa
  deixaria de ser necessária.
- **Âncora oficial**: o número da conta e a agência só entram "quando houver": "número da conta e respectiva agência,
  quando houver, para os ativos incluídos nos Grupos 1, 2, 3, 5 e 6" (`resolucao-bcb-179-2022-ccs.txt:24`); o
  detalhamento por conta usa "número da conta, código da agência e CNPJ da instituição"
  (`resolucao-bcb-179-2022-ccs.txt:14`). O que o BCB espera de uma conta sem número, ou de duas contas vivas de mesmo
  número e agência: **sem fonte**.
- **Aprovação**: aprovada pelo produto em 2026-12-21 como TEMPORÁRIA, com a condição de "Antes de habilitar este
  documento para um cliente": o documento não é habilitado para um cliente enquanto o motor não souber identificar a conta
  sem número pelo id do instrumento.
- **Consequência aceita**: uma instituição com conta sem número ou repetida, viva ou apagada, não gera o ACCS001 por este
  documento. Um instrumento apagado não é editável no Midaz, então um instrumento sem número já apagado recusa todo arquivo
  diário seguinte.

**Diferença aprovada como temporária: o instrumento apagado e recriado sem arquivo aceito no meio vira uma linha só.** (id: `instrumento-recriado-sem-arquivo-no-meio`)

- **Hoje**: o template lê um instrumento por vez e emitiria o fim do antigo e o início do novo (`accs001.tpl:52`).
- **Neste documento**: a consolidação junta os dois numa linha, a do novo (`template.tpl:53`), e o arquivo não traz o
  `DtFim` do período antigo nem o `DtIni` do novo. O caso está descrito em "O que o modelo não cobre hoje".
- **Âncora oficial**: a instituição responde "pela exatidão e tempestividade no fornecimento de dados ao CCS, na sua
  atualização diária" (`resolucao-bcb-179-2022-ccs.txt:36`) e informa as datas de início e de término do relacionamento
  (`resolucao-bcb-179-2022-ccs.txt:11`).
- **Aprovação**: aprovada pelo produto em 2026-12-21 como TEMPORÁRIA, com a condição de "Antes de habilitar este
  documento para um cliente": o documento não é habilitado para um cliente enquanto o motor não souber manter como dois
  períodos um instrumento apagado e outro vivo de mesma identidade.
- **Consequência aceita**: o instrumento com número apagado e recriado antes do próximo arquivo aceito vira uma linha só, e o
  arquivo do dia sai sem o fim do período antigo e sem o início do novo.

### Diferenças ainda não aprovadas

Nenhuma. Toda diferença deste documento para o arquivo de hoje está na lista acima, aprovada pelo produto, aprovada como
temporária ou de mecânica.

## Antes de habilitar este documento para um cliente

As duas aprovações temporárias de 2026-12-21 (`conta-exigida-e-unica` e `instrumento-recriado-sem-arquivo-no-meio`) têm uma
só condição: **este documento não deve ser habilitado para um cliente enquanto o motor do Reporter não souber** (a)
identificar a conta sem número por outra coluna do mesmo registro (o id do instrumento) e (b) manter como dois períodos um
instrumento apagado e outro vivo de mesma identidade (participante, agência, número e titular) quando o vivo foi criado
depois do apagamento. **Até lá, o arquivo diário de hoje do br-ccs continua sendo o usado.**

- **O que o recurso (a) resolve.** Com o id do instrumento no lugar do número que falta, o catálogo distingue os
  instrumentos sem número e a recusa de `conta-exigida-e-unica` deixa de ser necessária. Hoje o motor não tem "usar outra
  coluna quando vazia".
- **O que o recurso (b) resolve.** Com o apagado e o vivo mantidos como dois períodos, o arquivo do dia traz o `DtFim` do
  antigo e o `DtIni` do novo, como o template de hoje (`instrumento-recriado-sem-arquivo-no-meio`). Hoje a consolidação
  junta os dois numa linha só.
- **Por que o instrumento apagado pesa.** Lido em `origin/develop@c6e4310cb`, um instrumento apagado não é editável no
  Midaz: a atualização do instrumento só casa o que tem `deleted_at` vazio (`instrument.mongodb.go:313-317`, o `UpdateOne`
  de `Update`). Um instrumento sem número que já foi apagado não recebe o número depois, e recusa todo arquivo diário
  seguinte enquanto alguém não ajustar o banco por fora do Midaz.
- **Por que não dá para esconder o problema: filtrar essas contas na leitura não é opção.** A Resolução BCB 179/2022 define
  cliente como quem detém "contas ou ativos financeiros sob a forma de bens, direitos e valores"
  (`resolucao-bcb-179-2022-ccs.txt:6`, art. 1º, parágrafo único) e trata do "número da conta e respectiva agência, quando
  houver" (`resolucao-bcb-179-2022-ccs.txt:24`, art. 2º, § 2º, II): o ativo sem número faz parte do cadastro. Um filtro que
  o tirasse da leitura deixaria o relacionamento fora do arquivo, sem recusa e sem aviso, e a instituição responde pela
  exatidão do que informa ao CCS (`resolucao-bcb-179-2022-ccs.txt:36`). A recusa visível é o que este documento faz até o
  motor ter os dois recursos.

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
- **Instrumento recriado sem arquivo aceito no meio** (`instrumento-recriado-sem-arquivo-no-meio`, aprovada como
  temporária em 2026-12-21).
  O mesmo titular apaga e recadastra o instrumento da conta, e os dois eventos caem antes do próximo
  arquivo aceito (queda, dia perdido, recuperação em lote). Os dois instrumentos viram uma linha, a do
  novo: o arquivo não traz o `DtFim` do período antigo nem o `DtIni` do novo, e o espelho segue com o
  período antigo em aberto. O template de hoje emitiria os dois. Com um arquivo aceito entre os dois
  eventos o resultado é o certo, e apagado e recriado no mesmo dia nenhum dos templates emite nada.
- **Instrumento sem número ou duas contas na mesma chave** (`instrumento-sem-conta`, aprovada como temporária em
  2026-12-21). Um instrumento sem número, ou
  duas contas vivas do mesmo titular, com o mesmo participante, agência e número, recusam a geração do dia (ver
  `conta-exigida-e-unica`). O motor ainda não tem "usar outra coluna quando vazia" nem "combinar com alerta".
- **Cadastro em modo envelope** (`busca-cifrada-envelope`): o Reporter não decifra o documento e a
  geração falha.
