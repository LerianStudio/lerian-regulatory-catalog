# e-Financeira — Fechamento (evtFechamentoeFinanceira)

Evento de Fechamento da e-Financeira, leiaute v1.5.0 (ADE Cofis 10/2026), em produção
desde 01/09/2026.

**Versão do documento:** 2.0.0. Só gera o fechamento de um semestre já encerrado (ver "O
semestre"), deriva os indicadores das entregas do próprio Reporter, importa o resultado da
Receita pelo id do evento e toma o recibo guardado na retificação. É uma versão **maior**:
muda o que a 1.0.0 gerava e tira dois usos que ela atendia (ver "Da 1.0.0 para a 2.0.0").
Quem assinou a 1.0.0 continua nela até adotar a 2.0.0; o que foi preenchido no mapeamento
(o `tpAmb`) é levado junto.

### Da 1.0.0 para a 2.0.0

A 1.0.0 é a única versão anterior publicada; a 2.0.0 muda, para a mesma geração:

- **O semestre precisa ter terminado.** A 1.0.0 gerava o fechamento a qualquer momento;
  a 2.0.0 recusa na hora (`400 RPT-0140`, `has not closed`) o semestre que ainda não
  terminou no horário de Brasília. A instituição extinta, fundida, incorporada ou cindida no
  meio do semestre (com `dtFim` e `sitEspecial`), que pela 1.0.0 fechava antes do fim dele,
  não fecha mais por este documento até o semestre terminar; se o prazo dela vence antes,
  o fechamento vai por outra ferramenta.
- **As contas CRS e FATCA saem `0` derivadas, sem como tirar.** A 1.0.0 só levava
  `ContasAReportarCRS` e `ContasAReportarFATCA` quando informados. A 2.0.0 deriva os dois
  do cadastro do declarante (evtCadDeclarante) mais novo que o Reporter entregou: com
  `inDeclaranteCRS` (ou `inDeclaranteFATCA`) `1`, o indicador sai `0`, e não há como
  deixá-lo de fora na geração. A declarante do CRS ou do FATCA que enviou contas
  reportáveis por outra ferramenta não fecha o semestre por este documento com o
  indicador certo.
- O indicador de movimento (`FechamentoMovOpFin`) também passa a ser derivado das
  movimentações entregues pelo Reporter, mas o valor informado continua valendo: quem o
  informava na 1.0.0 recebe o mesmo arquivo.

Fique na 1.0.0 enquanto precisar de um desses dois usos; adote a 2.0.0 quando quiser (a
adoção é deliberada, nunca automática).

**Versão mínima do Reporter:** a que traz os períodos de parâmetro (`span`, `within`,
`notBefore`), o parâmetro derivado das entregas (`fromFilings`), o id do evento
(`filing.eventId`) e o recibo guardado. Um Reporter anterior recusa este contrato ao
assinar o documento.

## O que é

O fechamento da e-Financeira de um **semestre**: diz à Receita que a instituição terminou
de enviar a movimentação daquele semestre, se houve movimento de operações financeiras
e se ela tem, ou não, contas a reportar no CRS e no FATCA. O arquivo não leva totais,
só **indicadores**.

O arquivo leva sempre o grupo de operações financeiras (`FechamentoMovOpFin`). Não saem:

- o grupo de Previdência Privada (`FechamentoPP`) — IP, SCD e SCFI não são habilitadas
  na Previdência Privada;
- o fechamento da movimentação anual (`FechamentoMovOpFinAnual`) — o `evtMovOpFinAnual`
  não é usado;
- as entidades patrocinadas do FATCA (`EntPatDecExterior`) — pedem o cadastro de
  patrocinado (`evtCadPatrocinado`), que este catálogo não tem. Uma declarante
  patrocinadora no FATCA não fecha o semestre por este documento;
- o indicador de nada a declarar (`nadaADeclarar`) — o Anexo II se contradiz sobre
  quando ele é aceito (ver abaixo, "Nada a declarar não sai").

A Receita só aceita o fechamento com uma **abertura ativa com a mesma data inicial**
(MS1009): envie antes a abertura do semestre, com a mesma data inicial, por este catálogo
(`br.rfb.efinanceira-abertura`) ou por outra ferramenta.

## O semestre

Como na abertura, a geração pede o parâmetro `semestre`, pelo **último mês** dele:

| Valor | Semestre | `dtInicio` e `dtFim` no arquivo |
|---|---|---|
| `2026-06` | janeiro a junho de 2026 | `2026-01-01` e `2026-06-30` |
| `2026-12` | julho a dezembro de 2026 | `2026-07-01` e `2026-12-31` |

Outro mês é recusado na hora. Cada semestre é uma entrega: um fechamento original e,
depois, retificações.

**Só um semestre encerrado.** O fechamento diz à Receita que a movimentação do semestre
terminou, e o indicador de movimento é derivado das movimentações entregues nele: gerado
antes do fim, ele fecharia um semestre que ainda tem meses por declarar. Por isso o semestre
só é gerável depois que o último mês dele termina no calendário do Reporter
(`REPORT_TIMEZONE`, o de Brasília): `2026-06` a partir de 01/07/2026, `2026-12` a partir de
01/01/2027. Antes disso, a geração é recusada na hora (`400 RPT-0140`), dizendo que o
período não fechou e quando fecha. Vale para o original e para a retificação.

### Abertura ou encerramento no meio do semestre

A Receita aceita um período menor que o semestre só quando a instituição **foi aberta
ou encerrada dentro dele**. Informe as datas nos parâmetros opcionais:

- `dtInicio` — a data de abertura da instituição (`AAAA-MM-DD`), a mesma que a abertura
  do semestre levou;
- `dtFim` — a data de encerramento: a da extinção, fusão, incorporação ou cisão total.

Cada uma tem de cair **dentro do semestre**, e o encerramento não pode vir antes da
abertura (o mesmo dia é aceito). Fora disso, a geração é recusada na hora
(`400 RPT-0140`), dizendo o parâmetro e as datas do semestre. Deixe-as em branco no caso
comum: o arquivo leva as datas do semestre.

**Encerramento no meio do semestre pede situação especial.** Com `dtFim` antes do último
dia do semestre, a Receita exige `sitEspecial` diferente de `0` (MS1045). O Reporter
ainda não confere essa combinação: escolha a situação especial ao informar `dtFim`.

**A instituição que encerrou no meio do semestre também espera o fim dele.** O Reporter
ainda não sabe dizer "o semestre encerrado, salvo quando `dtFim` vem": com o `dtFim`
informado, o fechamento continua só gerável depois do último mês do semestre. Se o prazo da
instituição encerrada vence antes disso, envie o fechamento por outra ferramenta.

## Os indicadores

Três dos quatro indicadores o Reporter **deriva das próprias entregas** ao gerar; a
situação especial você escolhe.

| Parâmetro | Elemento no arquivo | Valores | De onde vem |
|---|---|---|---|
| `sitEspecial` | `infoFechamento/sitEspecial` | `0` não se aplica (padrão), `1` extinção, `2` fusão, `3` incorporação/incorporada, `5` cisão total | Você escolhe. Sempre sai. Diferente de `0` quando a instituição encerrou no semestre por uma dessas situações; então `dtFim` é a data dela. Não existe o `4`. |
| `fechamentoMovOpFin` | `FechamentoMovOpFin/FechamentoMovOpFin` | `0` sem movimento, `1` com movimento — **obrigatório** | Derivado das movimentações (`br.rfb.efinanceira-mov-op-fin`) do semestre: `1` se alguma conta, `0` se nenhuma. A Receita exige `1` quando algum evento de movimento foi enviado no semestre (MS1228) e `0` quando nenhum foi (MS1227). |
| `contasAReportarCRS` | `FechamentoMovOpFin/ContasAReportarCRS` | `0`, ou em branco | Derivado do cadastro do declarante (`br.rfb.efinanceira-cad-declarante`) mais novo: `0` quando ele diz Declarante CRS (`inDeclaranteCRS` 1); em branco nos demais casos. A Receita exige o `0` quando o cadastro diz CRS e nenhuma conta reportável a outro país foi enviada (MS1225). |
| `contasAReportarFATCA` | `FechamentoMovOpFin/ContasAReportarFATCA` | `0`, ou em branco | Derivado do mesmo cadastro: `0` quando ele diz Declarante FATCA (`inDeclaranteFATCA` 1). A Receita exige o `0` quando o cadastro diz FATCA e nenhuma conta reportável para os EUA foi enviada (MS1226), e pede o GIIN e a categoria no cadastro (MS1181, MS1170). Não vale para entidades patrocinadas. |

O XSD diz o indicador `FechamentoMovOpFin` opcional, mas com a abertura de operações
financeiras a Receita exige um valor certo (0 ou 1). O Reporter o pede sempre, e sem
padrão: ele vem da derivação ou de você.

### Como cada indicador é derivado

**O movimento do semestre (`fechamentoMovOpFin`).** O Reporter conta as movimentações
que ele entregou para a mesma declarante com o mês dentro do semestre:

1. as **aceitas** pela Receita, isto é, com o resultado importado (ver "Resultado da
   Receita"): alguma → `1`;
2. se **nenhuma** movimentação do semestre tem resultado importado, contam as
   **aprovadas** (Finais, não excluídas nem recusadas): alguma → `1`, e a origem do valor
   diz que foram contadas as aprovadas porque nenhum resultado foi importado;
3. nenhuma → `0`.

Uma movimentação excluída, ou recusada pela Receita, não conta, e nem as que ela
encerrou: excluída uma retificação, o original e as retificações anteriores daquele
declarado no mês ficam "retificados" na Receita, sem nada ativo, e deixam de contar sem
marca. O mesmo vale para o cadastro do declarante mais novo, lido para as contas CRS e
FATCA: um cadastro cuja cadeia terminou numa exclusão não é lido.

> Este comportamento segue o Manual de Orientação do Usuário da e-Financeira, mas ainda
> não foi homologado frente à Receita; será confirmado com o primeiro cliente.

Conta-se **entregas, não meses**: o original e a retificação de um mês contam duas, e cada declarado de uma
geração do mês conta uma. A Receita também pede todos os meses com movimento no período
(MS1105); o leiaute 1.5.0 do fechamento não tem lista de meses, e para ele a regra se
resume a este indicador.

**As contas CRS e FATCA (`contasAReportarCRS`, `contasAReportarFATCA`).** O Reporter lê o
cadastro do declarante **mais novo** que ele entregou para a mesma declarante, aceito
(ou, sem resultado importado, aprovado, com a nota). Com `inDeclaranteCRS` `1`, o
`contasAReportarCRS` é `0`; com outro valor nada é derivado e o elemento não sai. O mesmo
para o FATCA com `inDeclaranteFATCA`. O `0` vale porque a movimentação deste catálogo
(1.0) só leva residentes no Brasil: nenhuma conta reportável a outro país ou aos EUA sai
por ela.

**O `0` derivado não se tira na geração.** Um parâmetro deixado em branco é o que a
derivação preenche, e o indicador só aceita `0`. Uma declarante do CRS ou do FATCA que
enviou contas reportáveis por outra ferramenta (fora do escopo da movimentação 1.0) não
fecha o semestre por este documento com o indicador certo.

### A origem fica no relatório, e você pode trocar o valor

Cada indicador derivado sai com a sua **origem**: o valor derivado, o valor usado, se foi
trocado, a base (aceitas ou aprovadas), quantas entregas contaram e, quando houver, o
relatório de onde veio e uma nota. A pré-visualização mostra o mesmo antes de gerar, sem
criar nada.

Um valor que você informa na geração **prevalece** sobre o derivado e fica registrado
como trocado. Troque quando o Reporter não viu tudo: movimentações ou um cadastro
enviados por outra ferramenta, um resultado ainda não importado, uma exclusão feita fora
dele. Deixar o parâmetro em branco não apaga o derivado: em branco, é a derivação que
preenche. O `fechamentoMovOpFin` só é recusado (`400 RPT-0140`) quando você o deixa em branco
e nada foi derivado.

### Nada a declarar não sai

O Anexo II prevê o indicador `nadaADeclarar` (`1`) para a instituição obrigada à
e-Financeira que não tem nada a enviar, mas as regras dele se contradizem: ele só é
aceito se a abertura do semestre não levou nenhuma modalidade (MS1237, A II p.47); só
que uma abertura sem modalidade é recusada (MS1069, p.29), o fechamento tem de trazer ao
menos uma modalidade (MS1118, p.45) e o grupo de operações financeiras é recusado quando
a abertura não o levou (MS1049, p.48). Nenhum fechamento cumpre as quatro regras, então
esta versão não oferece o indicador. Como a Receita se comporta de fato não foi
conferido. Um semestre sem movimento se fecha com `fechamentoMovOpFin` `0`.

### O que o Reporter não vê

Na Receita, os indicadores dependem do que foi **enviado** no semestre. O Reporter vê só
as entregas dele e o resultado que foi importado delas. Uma movimentação aprovada que a
Receita vai recusar conta até a recusa ser importada; uma movimentação enviada por outra
ferramenta não conta. Um `fechamentoMovOpFin` `0` num semestre com movimento enviado é
recusado lá (MS1228): confira a origem antes de aprovar.

## Original e retificação

| `indRetificacao` | Quando |
|---|---|
| `1` | O original: o primeiro fechamento do semestre. |
| `2` | Retificação espontânea: o fechamento do semestre mudou (um indicador, uma data). |

O XSD do fechamento não aceita o `3` (retificação a pedido), embora a regra MS1119 do
Anexo II o cite: vale o XSD, que é o que recusa o arquivo.

Numa retificação, o `nrRecibo` é o recibo de entrega do **último** evento aceito daquele
fechamento. Você pode:

- **deixá-lo em branco**: o Reporter toma o recibo do último fechamento aceito do
  semestre, o do resultado importado, e registra no relatório de onde o tirou. Sem um
  recibo para tomar, a geração é recusada (`409 RPT-0275`), dizendo por quê: nada
  aceito, o resultado do último ainda não importado, ou o último excluído;
- **digitá-lo**, quando o fechamento foi enviado por outra ferramenta ou o resultado não
  foi importado. O formato é conferido na hora
  (`999999999999999999-99-999-9999-999999999999999999`, de 15 a 49 posições).

A retificação mantém o semestre do evento original (MS1194).

Um original aprovado impede outro original **do mesmo semestre** (`409 RPT-0197`), mesmo
com outras datas ou outros indicadores: a Receita aceita um fechamento original ativo
por semestre (MS1212), e para fechar de novo pede a retificação. Uma retificação que
informa o recibo não precisa de um original aprovado no Reporter: o original pode ter
sido enviado por outra ferramenta.

Mudar `dtInicio` ou `dtFim` numa retificação é incerto: a chave do evento inclui as
datas (A II p.33) e a retificação tem de trazer a mesma chave do evento retificado
(MS1006); o leiaute do fechamento não tem uma regra que admita mudar a data, como a
abertura tem. O que a Receita faz com isso não foi conferido.

Cada geração tira um **id de evento novo** (`ID` + 18 dígitos, ordenado pelo instante da
geração): uma retificação é um evento novo, ligado ao anterior pelo recibo, nunca pelo id.

## Resultado da Receita

A Receita responde por evento, pelo **id** que o arquivo levou (`ID` + 18 dígitos). O
resultado é importado no Reporter pelo id, de três formas: pela API, pelo XML de retorno
do lote da Receita ou por um CSV. O fechamento Final passa a mostrar:

- **Aceito pela Receita**, com o recibo; é ele que a retificação toma;
- **Recusado pela Receita**, com as ocorrências (código e mensagem). Um original recusado
  libera o semestre: gere um novo original.

Importar o mesmo resultado de novo não muda nada. Um aceite não é trocado por outro
resultado: o evento aceito fica na base da Receita.

## Fechamento errado: retifique, não exclua

Um fechamento **não se exclui**: a Receita recusa a exclusão de um evento de fechamento
(MS1083, Anexo VI; Manual de Orientação do Usuário v2.1.2, p.25). Nem a Exclusão de
Evento (`br.rfb.efinanceira-exclusao`) nem a Exclusão da e-Financeira servem para ele.
Um fechamento enviado errado se corrige pela **retificação** (`indRetificacao` `2`, com
o recibo do último fechamento aceito).

Quando a correção é da **movimentação** do semestre já fechado, o semestre é reaberto
(Manual de Orientação do Usuário v2.1.2, p.23-24, "Fluxo de Retificação de um Período
Fechado"):

1. **Reabra**: retifique a abertura do semestre (`br.rfb.efinanceira-abertura`, com o
   recibo dela). O semestre volta a "em andamento".
2. **Corrija**: envie os eventos de movimento novos ou as retificações deles.
3. **Feche de novo**: retifique o fechamento. É o fechamento retificador que efetiva as
   mudanças dos movimentos e devolve o semestre a "ativa".

Nenhum relatório do Reporter precisa ser marcado como "excluído na Receita" nesse
caminho: tudo é retificação, e cada retificação toma o recibo guardado (ou o digitado).

## O arquivo sai sem assinatura

O XSD oficial exige a assinatura digital (`ds:Signature`) dentro de `<eFinanceira>`. O
Reporter gera o evento **sem** ela. Assinar com o e-CNPJ ICP-Brasil do declarante
(XMLDSig), montar o lote, cifrá-lo e transmiti-lo à Receita são da etapa que envia o
arquivo — cada regulador pede o seu certificado, e o Reporter não o guarda.

Por isso o arquivo baixado do Reporter não valida contra o XSD oficial tal como está; a
pasta `schema/` explica como validar antes e depois da assinatura.

## De onde vem cada valor

O mapeamento de referência lê da organização do Midaz só o CNPJ; o ambiente de destino
você preenche **uma vez** no mapeamento. O resto são parâmetros da geração.

| No arquivo | De onde vem |
|---|---|
| `id` | Gerado pelo motor a cada geração. |
| `indRetificacao` | Parâmetro da geração. |
| `nrRecibo` | Parâmetro da geração; em branco na retificação, o recibo do último fechamento aceito. |
| `tpAmb` | Você preenche: `1` produção, `2` produção restrita (testes). |
| `aplicEmi`, `verAplic` | Constantes: `1` (aplicativo da empresa) e `Lerian Reporter`. |
| `cnpjDeclarante` | `organization.legal_document`, conferido contra o cadastro da instituição. |
| `dtInicio`, `dtFim` | O primeiro e o último dia do `semestre`, ou os parâmetros `dtInicio` e `dtFim` quando informados. |
| `sitEspecial` | Parâmetro da geração (`0` quando não informado). |
| `FechamentoMovOpFin` | Derivado das movimentações entregues no semestre; o valor informado prevalece. |
| `ContasAReportarCRS`, `ContasAReportarFATCA` | Derivados do cadastro do declarante mais novo; o valor informado prevalece. |

Enquanto o `tpAmb` estiver pendente, o rascunho sai com a pendência e não pode ser
aprovado nem baixado.

## O que o Reporter confere

- O `semestre` em junho ou dezembro, já encerrado; `dtInicio` e `dtFim` dentro dele, o fim
  não antes do início — ao gerar.
- Cada indicador num dos valores do XSD, derivado ou informado, e o `fechamentoMovOpFin`
  sempre presente — ao gerar.
- O formato do recibo, recusado no original; na retificação, digitado ou tomado do último
  fechamento aceito; original único por semestre.
- O CNPJ da declarante: 14 posições, letras e dígitos, o da instituição da entrega.
- A versão do aplicativo sem aspas (`"`), apóstrofo (`'`) e cerquilha (`#`), que a
  Receita proíbe no conteúdo.

## O que o Reporter não confere

- **Dígitos verificadores do CNPJ** (MS1002): o Reporter confia na origem do dado, o
  Midaz ou quem digita o valor; quem preenche responde por ele, e a Receita recusa um
  dígito errado.
- **Os indicadores contra o que foi enviado** (MS1227, MS1228, MS1225, MS1226): o Reporter
  os deriva das entregas dele; o que outra ferramenta enviou, ou um resultado não
  importado, ele não vê.
- **Abertura ativa do semestre** (MS1009, MS1049): envie a abertura antes, com a mesma
  data inicial.
- **Original enviado por outra ferramenta** no mesmo semestre (MS1212): só a Receita vê.
- **Situação especial e data final** (MS1045): `dtFim` no meio do semestre pede
  `sitEspecial` diferente de `0`, e o Reporter ainda não cruza os dois parâmetros.
- **Fechamento antes do fim do semestre**: o semestre tem de ter terminado, mesmo para a
  instituição que encerrou no meio dele (com `dtFim`); quando o prazo dela vence antes, o
  fechamento vai por outra ferramenta.
- **Abertura ou encerramento de fato no meio do semestre** (MS1008) e **data final que
  corta eventos enviados** (MS1011): o Reporter confere só que as datas caem no semestre.
- **GIIN e categoria no cadastro do declarante** com `contasAReportarFATCA` (MS1181,
  MS1170).
- **Entidades patrocinadas** (MS1189, MS1195, MS1229, MS1131): o grupo não sai.
- **Retificação que muda as datas** (MS1006): o Anexo II não diz se a chave pode mudar.
- **Recibo do último evento** (MS1004, MS1006): o tomado é o do último fechamento aceito
  no Reporter; um recibo digitado tem só o formato conferido.
- **Ambiente de destino**: um `tpAmb` `2` enviado à produção é recusado (MS1163).
- **Id único na base nacional** (MS1001): o Reporter não repete um id entre as gerações
  dele; um id já enviado por outra ferramenta, só a Receita vê.
- **Hífen duplo** (`--`) na versão do aplicativo: a Receita recusa (MS1124, "caracteres especiais restritos", do Manual de
  Orientação do Usuário da e-Financeira v1.2, §6.2).
- **Exclusão de um fechamento** (MS1083): a Receita a recusa. A Exclusão de Evento não
  sabe de que evento é o recibo digitado, então não impede gerar a exclusão de um
  fechamento; corrija o fechamento pela retificação.
- **Assinatura e transmissão**: da etapa que envia o arquivo.

## Fonte primária

- Anexo II do manual da e-Financeira — Leiautes Gerais, Fechamento da e-Financeira v1.5.0
  (ADE Cofis 10/2026): `br/rfb/efinanceira-cad-declarante/schema/anexo-ii-leiautes-gerais-v1-5-0.pdf`,
  páginas 33 a 53.
- XSD oficial: `schema/evtFechamentoeFinanceira-v1_5_0.xsd`.
- Manual de Orientação do Usuário da e-Financeira v2.1.2 (ADE Cofis 10/2026), p.23-25:
  reabertura de um semestre fechado e as restrições de exclusão.
- Anexo VI — mensagens de retorno das validações (ADE Cofis 10/2026,
  `br/rfb/e-financeira/schema/anexo-vi-regras-de-validacao.pdf`): MS1083, MS1105, MS1194,
  MS1225, MS1226, MS1227, MS1228.
