# DeRE — D-2211, operações de crédito (evtOperFinanc)

Evento D-2211 da Declaração de Regimes Específicos (DeRE), leiaute v1.4.0 (Ato Técnico Conjunto 13/2026) e
XSD `evtOperFinanc-v1_0_0`. Obrigatório a partir de **01/01/2027** (Ato Conjunto RFB/CGIBS 7/2026, art. 1º,
XVII, d). O leiaute ainda é **preliminar**.

**Versão mínima do Reporter:** a que traz o filtro `mod11_alnum` e o gerador `instantSequence`. Um Reporter anterior
recusa este contrato ao assinar o documento.

## O que é

O D-2211 individualiza, por operação e parcela, a base sobre a qual o contribuinte do **regime regular**
apropria o crédito de IBS e CBS: as operações de crédito de que ele é **tomador** (arts. 194 e 195, caput, da
LC 214/2025) e o desconto de títulos (art. 196). Desde a v1.4.0 (02/12/2026) o evento **não** leva o tomador
pessoa física que não seja contribuinte do regime regular: crédito de consumo a pessoa física fica fora.

- A operação entra por **recebimento** (regime de caixa): cada pagamento de juros e encargos é um `detOper`,
  informado no período de apuração em que o dinheiro entrou.
- Tarifa avulsa não vem aqui (D-2201 e D-2202), nem dívida com oferta pública (D-2101), antecipação de
  recebíveis (D-2221) ou câmbio. Tarifa vinculada ao crédito ou amortizada pela taxa efetiva (TJEO) pertence ao
  D-2211.
- Quem o declarante é: a instituição, pela raiz do CNPJ. Quem entra: só o tomador do regime regular de CBS/IBS
  no dia do recebimento. O Lender decide pelo regime da proposta (`cbsIbsRegime`); sem regime declarado, presume
  regular a pessoa jurídica que não declarou o Simples Nacional na proposta, e não regular a pessoa física e o
  optante declarado. O cliente corrige quem foge dessa presunção (passo 2 de "O que o cliente faz").

## O que o cliente faz

1. **Antes do primeiro D-2211**, o cliente tem o evento de informações do contribuinte (D-1001) ativo para o
   período e o plano de contas aceito (D-1011). Sem o D-1001 a Receita recusa o D-2211 (MS1127).
2. **Declara o regime de quem foge da presunção, antes do recebimento**: `notRegular` para a pessoa jurídica
   optante do Simples Nacional cuja proposta não declarou esse regime; `regular` para a pessoa física
   contribuinte do regime regular (por exemplo, produtor rural acima do limite do art. 164 da LC 214) e para o
   optante do Simples que escolheu o regime regular. Declara na proposta (`cbsIbsRegime`) ou corrige depois
   (`PUT /api/v1/loan-applications/{id}/cbs-ibs-regime`); a correção vale a partir da data de efeito que ela
   informa, e um recebimento anterior a essa data segue o regime antigo.
3. **Gera o evento** por este documento, uma vez por subperíodo (abaixo). Sai **um arquivo por adquirente e
   código de base**, sem assinatura.
4. **Aprova cada evento no Reporter e assina o arquivo aprovado** (XMLDSig enveloped, RSA-SHA256, certificado ICP-Brasil e-CNPJ, e-PJ, e-CPF, e-PF ou
   e-Aplicação; assina o CNPJ da matriz, o CPF do representante legal ou o procurador eletrônico habilitado). Transmita só o arquivo aprovado: o Reporter só conta um original
   aprovado quando recusa um segundo (RPT-0197), e um rascunho transmitido não tem essa proteção.
5. **Monta o lote**, de até **50 eventos**, sem assinar o envelope (`envioLoteDere-v1_0_1`), e **transmite** à
   Receita (REST, OAuth2 client credentials; produção restrita em `.../prr-dere`).
6. **Lê o D-9209**, o evento de retorno, na consulta do protocolo do lote: `cdRetorno` e o número do recibo.
   O Reporter não vê a resposta da Receita.

O Reporter não assina, não monta o lote e não transmite: é a borda do cliente, como na e-Financeira.

## Os subperíodos e os prazos

Cinco por mês (MOD II 2.5.3, Tabela 11), contados em dias corridos a partir do fim de cada bloco, **sem
prorrogação** quando o último dia cai em sábado, domingo ou feriado:

| `subPer` | Dias do recebimento | Prazo |
|---|---|---|
| 1 | 1 a 7 | dia 14 do mesmo mês |
| 2 | 8 a 14 | dia 21 |
| 3 | 15 a 21 | dia 28 |
| 4 | 22 até o dia anterior ao subperíodo 5 | dia 4 do mês seguinte |
| 5 | os três últimos dias do mês | dia 7 do mês seguinte |

A geração pede `perApur` (AAAA-MM) e `subPer` (1 a 5); `finEvt` fica em 11, o único que o template gera. O Reporter não calcula os blocos: o Lender escreve o
`sub_per` de cada recebimento, e o binding filtra por ele. Cada par `perApur` e `subPer` é uma entrega, e
cada adquirente com código de base é um arquivo dela. **Cada subperíodo é gerado e
enviado uma vez.** O Reporter recusa gerar ou aprovar um segundo original do subperíodo de um adquirente já
aprovado (RPT-0197): um arquivo regerado com outro primeiro ou último dia de recebimento teria outra chave de
agrupamento, que a Receita aceitaria como outro original, e declararia os dias já enviados outra vez. O
Reporter pula, com RPT-0197 e na lista da geração, todo adquirente e código de base do subperíodo que já tem original aprovado,
com ou sem recebimento novo: o recebimento tardio desse adquirente só pode ser declarado quando o F6 trouxer
devolução e retificação. Para declarar o subperíodo de novo depois de uma exclusão na Receita, marque o filing
como excluído no Reporter; se a Receita recusou o evento (não há o que excluir), registre a recusa no Reporter
(`POST /v1/regulatory/reports/{reportId}/regulator-result`).

## A linha do dataset que o documento lê

O Lender publica a visão **`dere_d2211_receipt_current`**, uma linha por recebimento, e nunca o CPF, o CNPJ
ou o nome: o adquirente é o titular do CRM do Midaz (`borrower_holder_id`), e o documento chega pelo junte do
binding. O Reporter só lê a visão com o escopo `midaz_organization_id = <organização da instituição>`.

O escopo da instituição é escrito à mão para duas fontes: a visão do Lender com `midaz_organization_id =
<organização da instituição>` e a coleção `holders` do CRM com `organization_id = <organização da
instituição>`. A proposta automática não cobre nenhuma das duas (a visão não tem `organization_id` e o CRM é
MongoDB, RPT-0174); sem o escopo do CRM a geração recusa com RPT-0181.

| Coluna | Lê | O que é |
|---|---|---|
| `receipt_id` | sim | Id do recebimento no Lender. Desempata o grão. |
| `loan_account_id` | não | A conta do empréstimo. Controle do Lender. |
| `borrower_holder_id` | sim | O titular tomador no CRM do Midaz. Amarra o recebimento ao adquirente e o junta ao CRM. |
| `midaz_organization_id` | sim | A organização do Midaz. Escopo da leitura e junte com o CRM, que tem uma coleção por organização. |
| `competencia` | sim | O `perApur`, AAAA-MM. |
| `sub_per` | sim | O subperíodo, 1 a 5. |
| `cod_bc` | sim | 1005 (com ISS), 1010 (sem ISS) ou 2220 (recursos do FGTS). |
| `dh_oper` | sim | AAAA-MM-DDThh:mm:ss.sss±hh:00, o dia do recebimento (os dez primeiros caracteres definem o subperíodo) com a hora e o deslocamento locais. **Texto pronto**, na forma do arquivo, e o mesmo deslocamento em toda linha, para que a ordem do texto seja a do tempo. |
| `gross` | não | A remuneração bruta (etapa 1): juros, multa e mora recebidos, mais a TAC, que conta no dia da liberação. Só a repactuação capitaliza juros no principal (o atraso dela): depois disso é principal, a Selic corre sobre ele e o recebimento que o paga não entra na remuneração bruta. Carência e parcela abaixo dos juros não capitalizam nada: ficam como juros não pagos, e o recebimento que os paga é remuneração, na `gross`. |
| `selic_from` | não | Início da janela da Selic (ver "A janela da Selic"). |
| `selic_to` | não | Fim da janela da Selic, o dia do pagamento. |
| `selic_amount` | não | A Selic da janela (ver "A janela da Selic"), etapa 2. Vazia, com `selic_from` e `selic_to`, sempre que a janela é vazia (a TAC e a parcela paga adiantada são dois casos). |
| `v_bc_apur` | sim | A base apurada: (`gross` menos `selic_amount`, no mínimo zero, menos ISS e PIS/Cofins) dividido por 1 mais as alíquotas, meio para o par (etapas 3 e 4). |
| `p_ibs_mun`, `p_ibs_uf`, `p_cbs` | sim | As alíquotas em percentual, seis casas. Em 2027 e 2028: 0,05, 0,05 e 10,75 (8,75 de CBS nos serviços com ISS). |
| `v_ibs_mun`, `v_ibs_uf`, `v_cbs` | sim | Os tributos, `v_bc_apur` vezes alíquota por 100, duas casas, meio para o par. |
| `version`, `dataset_digest` | versão | A versão da competência e o resumo dela. |

O **Lender calcula** a base, os tributos e a Selic; o Reporter **monta o arquivo** e não os recalcula nem os
confere contra a regra (MS1186 a MS1189): quem recusa um valor errado é a Receita. As colunas que o arquivo não
leva ficam no Lender, como os controles extracontábeis do cálculo (MOD II 2.1.3).

## A janela da Selic

A Selic abatida de cada recebimento (etapa 2) cobre as noites úteis da janela, cada uma pela taxa do dia e
pelo saldo de principal ao fim dele. O Lender lê assim os casos que o leiaute não detalha:

- **Início**: o mais recente entre a liberação (após uma repactuação, o dia em que abriu o primeiro período não
  cobrado: o atraso que ela capitalizou não é noite), o vencimento da parcela anterior à mais antiga que o
  recebimento paga e o dia do recebimento anterior do mesmo contrato que pagou remuneração (repagamento ou
  quitação), seja qual for a data: um de 2026 conta; um repagamento só de principal não. Assim pagamento parcial
  ou recebimento de várias parcelas não abate a mesma noite duas vezes. Recebimento deixado de fora (tomador fora
  do regime regular no dia, contrato cedido) não corta janela: o próximo declarado abate essas noites.
  As noites de uma parcela de valor zero ficam na janela do recebimento que paga os juros dela. Após uma
  repactuação, as noites entre o período reaberto e o dia efetivo tomam o saldo anterior à capitalização. A
  janela de uma quitação é a da primeira parcela que ela encontrou em aberto. Contrato migrado: a janela do
  primeiro recebimento abre no início do período da parcela (a data da grade anterior ao vencimento; na
  parcela 1 da CCB, a data de contratação), mesmo antes do corte (em 2025, se o período dela começou em
  2025). Contrato adquirido abre no corte. O principal das noites anteriores ao corte é o saldo de principal
  com que o contrato abriu no corte.
- **Fim**: o dia do pagamento. A noite do próprio dia do pagamento fica fora: a janela é [início, dia do
  pagamento).
- **Janela vazia** (a TAC, ou a parcela paga antes do vencimento da parcela anterior): não há Selic a abater e
  as colunas da Selic ficam vazias. O recebimento não é recusado; recusar barraria o mês inteiro.
- **Histórico**: o Lender guarda a Selic desde 2025-01-01. Um recebimento cuja janela abre antes do primeiro dia
  gravado é recusado: a rodada falha nomeando o recebimento. Antes de 2026 o calendário não
  lista feriado: dentro da série gravada, noite sem taxa gravada conta como feriado.
- **Selic da última noite ainda não gravada**: o recebimento entra na próxima versão da competência, e o mês não
  falha. Um subperíodo gerado antes dessa versão deixa o recebimento de fora para sempre (não se regera):
  gere o bloco só depois de publicada a Selic da última noite útil dele e de o Lender ter rodado de novo.
  Uma noite útil, de 2026 em diante, que falta no meio da série gravada não é lacuna que alguém preencha: a
  rodada do Lender falha em vez de deixar o recebimento de fora.

## Como o arquivo é montado

- **Um evento por adquirente e código de base.** O conjunto `adquirente` é o do `splitBy`; o `detOper` é um
  recebimento, na ordem de `dh_oper`, com `seq` de 001.
- **`id` do evento** (42 posições): `DeRE22111`, a raiz do CNPJ da instituição em 14 posições (o template) e
  as 19 posições que o Reporter gera a cada geração, a hora de Brasília e uma sequência de cinco dígitos. É
  novo a cada geração.
- **`chAgrup`** (50 posições): raiz do declarante, `BR`, tipo de inscrição (1 CNPJ, 2 CPF), a inscrição em 20
  posições com zeros à esquerda, `codBC`, `AAAAMM`, **D1 e D2** (o dia do primeiro e o do último recebimento do
  arquivo, não os limites do bloco), a série `0001` e o dígito verificador módulo 11 alfanumérico (MOD Tabela 13).
- `vBCTrib` repete `vBCApur` (MS1186). `indMoedaEstr` é sempre 0.
- **Sem `ds:Signature`**: o cliente assina (acima).

## O que este documento não faz

- **Só o original** (`finEvt` 11). Devolução e cancelamento (31 e 41) pedem a chave e a sequência do original
  enviado, que o Reporter ainda não guarda. A visão não publica o recebimento que um estorno desfez, mas um
  recebimento estornado depois da última publicação do Lender **ainda sai** num arquivo gerado antes da publicação
  seguinte, com base e crédito sobre um dinheiro devolvido: gere depois da publicação seguinte ao estorno.
  Estornado depois do envio, a devolução não sai daqui.
- **Tarifa cobrada na parcela** fica fora até a definição tributária: pertence ao D-2211 ou ao D-2201 e D-2202.
  O Lender não a publica, e a base declarada não a leva.
- **Um recebimento tardio** de um adquirente com original aprovado não é
  declarado: o Reporter o pula (RPT-0197, acima) até o F6.
- **Adquirente do exterior**, NIF, ponto de venda e operação em moeda estrangeira não são produzidos; o binding
  recusa o titular do CRM que não seja pessoa física ou jurídica.
- **cMun** (município do adquirente) é cadastral e opcional; não sai.
- **A regra de quem entra** (tomador do regime regular) não é do Reporter nem deste contrato: o Lender a aplica
  pelo regime de CBS/IBS de cada proposta e publica só os recebimentos de quem lê regular no dia (passo 2 de
  "O que o cliente faz").

## Fontes

Manual do Usuário v1.4.0 (itens II 2.1, 2.5.3, 4.2 e IV 2.4), Leiautes v1.4.0 (4.3.2), Anexo II (MS1050,
MS1127, MS1186 a MS1204), `schema/evtOperFinanc-v1_0_0.xsd`. Tudo em
https://cgibs.gov.br/declaracao-de-regimes-especificos-dere.
