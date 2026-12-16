# e-Financeira — Movimento de Operações Financeiras (evtMovOpFin)

Evento de Movimento de Operações Financeiras da e-Financeira, leiaute v1.5.0 (ADE Cofis
10/2026), em produção desde 01/09/2026.

**Versão do documento:** 1.1.3. A 1.1.3 só corrige a versão que o mapeamento de referência declara
(`contractVersion`): ele ficou em 1.1.1 quando o documento passou à 1.1.2, e quem começava pela
referência via o aviso de mapeamento escrito para outra versão. As consultas, o contrato e o
arquivo gerado não mudam.

A 1.1.2 só muda o mapeamento de referência: os instrumentos de
investimento (`instrumentosDeInvestimento`) são filtrados sobre `instrumentosTodos`, já lida, e não
no CRM. Num CRM em que nenhum instrumento tem `regulatory_fields`, a geração do mês era recusada
(RPT-0143, campo que nenhum documento tem); agora ela sai, sem conta de investimento. O contrato e
o arquivo gerado não mudam. Quem já assina mantém o próprio mapeamento: adote a 1.1.2 e refaça a
consulta, ou recomece o mapeamento pela referência.

A 1.1.1 só traz o celular e o MAC address da abertura da conta
(`celularAberturaConta`, `MACAddressAberturaConta`) no mapeamento de referência, como campos
`manual` com pendência, nos dois conjuntos de contas; o contrato muda só no texto da lacuna
`celular-ou-mac-a-partir-de-2027` e o arquivo gerado não muda, e quem não os preenche gera o mesmo arquivo de antes. A 1.1.0 fecha quatro lacunas da 1.0.x e acrescenta ao contrato
um campo que não vai ao arquivo e o calendário de dias úteis:

- **A mesma titularidade passa a ser a igualdade do conjunto de titulares**, como pede o
  Anexo III (campos 168 e 169; IN RFB 1571/2015, art. 5º, § 22), e não mais a do titular
  principal. Numa transação 1:n ou n:1, a parte identificável da conta do próprio titular
  conta como mesma titularidade (ver "Mesma titularidade"). Os totais de mesma titularidade
  de uma conta conjunta, e os de uma transação com lado misto, mudam em relação à 1.0.x.
- **O titular apagado e cadastrado de novo com o mesmo documento deixa de recusar o mês.** O
  contrato ganhou `apagadoEm` em `declarado` e a regra `consolidation.withinSource`, que
  escolhe o cadastro vivo (ver "O que foi apagado no Midaz depois do mês continua nele").
- **O saldo da conta encerrada no mês passa a ser o do dia útil anterior ao encerramento**
  (IN RFB 1571/2015, art. 5º, § 2º), e não o do instante dele (ver "O saldo da conta"). O
  contrato publica o calendário de dias úteis (`dias-nao-uteis.yaml`) e o mapeamento de
  referência lê duas leituras novas para isso.
- **O desbloqueio com dívida no cheque especial deixa de levar o titular acima do limite de
  créditos** (ver "O saldo da conta"): o limite tira as `OVERDRAFT` companheiras do bloqueio,
  como os totais. As leituras dos bloqueios mudam: `bloqueiosDoSemestre` e
  `transacoesDeBloqueio` somam no banco uma linha por transação.
- **Três leituras de tabela novas** para o saldo da conta encerrada: `encerradasLidas`,
  `operacoesDasEncerradas` (as operações da janela do mês de negócio) e `historicoDasEncerradas`
  (a história anterior, numa soma só no banco), e a composição `operacoesDoCorte`. Quem copiou
  o mapeamento da 1.0.x as acrescenta, ou recomeça do mapeamento de referência.
- **Toda geração de 2025-01 passa a ser recusada**: a abertura da janela é o dia útil anterior
  ao início dela (2024-12-31), que fica fora da cobertura do calendário (2025-01-01 em
  diante), com ou sem conta encerrada.

Quem copiou o mapeamento de referência da 1.0.x acrescenta a leitura `deleted_at` em
`titulares` e o campo `apagadoEm` em `declarado`, e troca as leituras da mesma titularidade
(de `lado` a `mesmaTitularidade`) pelas da 1.1.0, ou recomeça do mapeamento de referência.
O arquivo gerado muda só nos totais de mesma titularidade das contas conjuntas e dos lados
mistos.

A 1.0.2 corrigiu a data de encerramento no mapeamento de
referência: ela era calculada respondendo, na conta que não encerrou no mês, a marca
numérica `encerradaNoMes`, e o Reporter que confere o tipo de cada coluna calculada recusa
uma coluna que mistura data e número. Agora a data vem das leituras das contas encerradas
no mês (`encerradaNoMes` e `vinculadaEncerradaNoMes`, coluna `dtEncerramento`), e a conta
que não encerrou no mês fica sem ela, como antes. O arquivo gerado não muda.

A 1.0.1 corrige o mapeamento de referência: o mês com o
estorno de um lançamento de mês anterior não gerava, porque a leitura que soma os originais
estornados (`originaisAnteriores`) somava, no banco, uma marca que o PostgreSQL lê como
texto. A leitura agora traz os originais (`originaisAnterioresLidas`) e a soma é feita em
memória. O contrato e o template não mudam. Adotar a 1.0.1 mantém o mapeamento que está em
vigor: quem copiou o de referência da 1.0.0 troca nele essa leitura pelas duas da 1.0.1, ou
recomeça do mapeamento de referência.

**Versão mínima do Reporter:** a que traz a geração do mês dividida por declarado
(`filing.splitBy`), o id do evento (`filing.eventId`), as regras que mantêm e zeram linhas
(`keepWhen`, `setUnless`), os avisos da geração (`warnWhen`) e, no mapeamento, o semestre
(`of: semester`), o total corrido (`running`), a leitura em partes (`partition`) e a
escolha da linha que vale quando uma fonte repete a chave (`consolidation.withinSource`). Um
Reporter anterior recusa este contrato ao assinar o documento.

## O que é

A movimentação **mensal** de cada pessoa, CPF ou CNPJ, que a instituição declara à Receita:
as contas dela no mês, com o total de créditos, o total de débitos, os créditos e débitos
de mesma titularidade e, em dezembro e no mês em que a conta é encerrada, o saldo.

A chave do evento na Receita é o CNPJ da declarante, o tipo e o número do NI do declarado e
o mês (MS0023). A Receita só recebe o movimento de um mês com a e-Financeira do semestre
aberta e ainda não fechada (MS1047): envie antes a abertura do semestre
(`br.rfb.efinanceira-abertura`).

## Uma entrega por CPF ou CNPJ

Cada declarado do mês é uma **entrega à parte**: um arquivo, um evento, um id, um recibo.
Uma única geração, a **geração do mês**, produz as entregas de todos os declarados de uma
vez, e cada uma segue sozinha as regras de entrega:

- um original por declarado e mês (um segundo original é recusado, `409 RPT-0197`);
- a retificação com o recibo do último evento aceito daquele declarado;
- as correções do rascunho;
- a marca de "excluída na Receita".

A geração do mês pode ser pedida para todos os declarados ou só para alguns (os CPFs e
CNPJs que você informa). Os rascunhos são aprovados em lote, e os arquivos baixam num zip
com um índice que lista o declarado e o id do evento de cada arquivo.

O agrupamento das entregas no Reporter é a geração do mês. Os lotes de até 50 eventos que
a Receita recebe são montados pela etapa que assina e transmite (ver "O arquivo sai sem
assinatura").

## O mês

A geração pede o parâmetro `anoMesCaixa` (`AAAA-MM`), e o arquivo leva o mês como `AAAAMM`.
Só um mês **já encerrado** no horário de Brasília é aceito: a movimentação de um mês aberto
ainda muda. O mês `13` que o XSD admite nunca é escrito.

Os meses são cortados no dia civil de `America/Sao_Paulo`: uma operação às 23h30 do último
dia do mês, no horário de Brasília, é daquele mês, mesmo que em UTC já seja o mês seguinte.
A data de encerramento da conta segue o mesmo fuso.

**Requisito da implantação:** o Reporter tem de rodar com `REPORT_TIMEZONE=America/Sao_Paulo`
(o padrão). É essa variável, e não o fuso declarado no contrato, que decide quando o mês
fechou, onde começa e termina o mês que as leituras filtram e o mês de cada operação; o
fuso do contrato só converte um instante num dia na data de encerramento. Com outro fuso,
as operações perto da meia-noite caem no mês errado e a data de encerramento pode cair
fora do mês informado (MS1107). O contrato não confere a variável.

## Quem é declarado

A IN RFB 1571/2015, na redação da IN RFB 2278/2025, manda declarar a conta cujo titular
movimentou **mais de** R$ 2.000,00 (pessoa física, CPF) ou R$ 6.000,00 (pessoa jurídica,
CNPJ) no mês (art. 7º; art. 5º, §§ 12 e 14). O contrato aplica a regra assim:

- **Três medidas, cada uma sozinha:** os créditos do mês, os débitos do mês ou o saldo no
  fim do mês. Qualquer uma acima do limite basta.
- **Somadas em todas as contas do titular** na instituição, abertas ou encerradas, em
  todos os ledgers da organização, menos as de investimento, que esta versão não declara
  (ver "Quais contas entram").
- **A comparação é estrita:** exatamente R$ 2.000,00 (ou R$ 6.000,00) não obriga a
  declarar. Os limites estão em `limites.yaml`.
- **Passou uma vez, vale o semestre:** o titular que passou do limite em algum mês do
  semestre tem as contas declaradas em todos os meses seguintes do mesmo semestre (Manual de
  Orientação do Usuário v2.1.2, §1.6). O semestre recomeça em janeiro e em julho.
- **O estorno e o lançamento que ele estornou ficam fora** das três medidas (ver "Os
  totais do mês").

**O semestre é recalculado dos dados, a cada geração.** O Reporter não lê as entregas
anteriores para saber se o titular já passou do limite: ele refaz a conta de cada mês do
semestre, desde 1º de janeiro ou 1º de julho até o mês pedido. Um lançamento corrigido ou
estornado depois muda o resultado das gerações seguintes.

**O saldo comparado é o do fim do mês.** A conta de cada mês usa o saldo no último instante
do mês civil, o mesmo método do saldo informado (ver "O saldo da conta"), e o saldo de
antes do semestre entra como ponto de partida.

### Dezembro e o mês do encerramento

O art. 7º-A manda declarar, em dezembro e no mês em que a conta é encerrada, também as
contas abaixo do limite. O contrato as declara nesses meses, e então:

- a conta cujo titular **não** passou do limite em nenhum mês do semestre vai com os
  quatro totais em **0,00** (créditos, débitos e os dois de mesma titularidade);
- o saldo (`vlrUltDia`) vai com o **valor real**;
- a conta cujo titular passou do limite em algum mês do semestre vai com os totais reais.

Os totais em 0,00 são uma **interpretação da Lerian**: o artigo pede a conta e o saldo de
quem está abaixo do limite, e a Lerian entende que a movimentação abaixo do limite não é
informada. Se a sua leitura for outra, fale com a Lerian antes de enviar dezembro.

### Quem fica sem entrega

A Receita exige ao menos uma conta no evento (MS1103). O declarado que fica sem nenhuma
conta a declarar no mês, depois das regras acima, não tem entrega naquele mês.

## Titular e pessoas ligadas

Cada pessoa ligada à conta é um declarado, e a conta vai à entrega de cada uma com os
**valores inteiros**, sem divisão. Quem decide se a conta vai é sempre o **titular** dela:
uma pessoa ligada não leva a conta por movimentar acima do limite em outras contas dela.

| No Midaz | Relação no arquivo (`tpRelacaoDeclarado`) |
|---|---|
| O titular da conta (`account.holder_id`) | `1` titular |
| Parte relacionada `PRIMARY_HOLDER` (cotitular) | `1` titular |
| Parte relacionada `RESPONSIBLE_PARTY` | `2` procurador |
| Parte relacionada `LEGAL_REPRESENTATIVE` | `3` representante legal |

Outro papel recusa a geração. A tabela fica no mapeamento (`relacoesDaPessoa`) e pode ser
ajustada à sua base.

Algumas regras de como as pessoas ligadas entram:

- **Uma conta aparece uma vez por declarado** (a chave de `Conta` no evento é
  `tpConta` + `numConta`, e a Receita recusa a repetição, MS1102). Quando a pessoa tem mais
  de um papel na mesma conta, fica um, na ordem `1` > `2` > `3`. A parte relacionada que é
  o próprio titular da conta não é contada de novo.
- **Só o vínculo vigente no mês:** começou até o fim do mês e não terminou antes do início
  dele. As datas do vínculo são dias (o CRM as guarda à meia-noite UTC) e são comparadas
  como dias: o vínculo que termina no dia 1º vale naquele mês, e o que começa no dia 1º
  do mês seguinte não vale neste.
- **O número de titulares** (`NoTitulares`) é o titular mais os cotitulares vigentes, cada
  documento uma vez, o mesmo nas duas entregas. Acima de 99 a geração é recusada.
- **A pessoa ligada precisa de um cadastro de titular no CRM** com o mesmo CPF ou CNPJ. É
  dele que vêm o nome e o endereço, que a Receita exige (MS1109). Sem esse cadastro, a
  pessoa ligada **não é declarada** e a geração avisa (`vinculado-sem-cadastro`), nomeando
  a conta. O titular da conta nunca deixa de ser declarado por isso. Cadastre a pessoa e
  gere o mês de novo.

No arquivo, as contas de que o declarado é titular vêm primeiro, e depois aquelas em que
ele é pessoa ligada.

## Quais contas entram

O mapeamento de referência lê só **contas de cliente**: com titular (`account.holder_id`),
em BRL, existentes no mês, abertas no fim dele ou encerradas dentro dele. A conta
encerrada ou apagada num mês anterior não volta. A conta interna e a `@external` não têm
titular e não entram.

Existia no mês a conta criada no Midaz até o fim dele, ou criada depois com movimento
datado até ali: um histórico carregado no Midaz com data retroativa (uma migração) entra
nos meses em que tem movimento, como já entra no limite. A conta criada depois do mês e sem
movimento até ele não entra, nem em dezembro.

A conta de cliente **sem titular** não entra em nenhuma entrega, porque não há a quem
declarar, nem na da pessoa ligada a ela por um instrumento (o Midaz aceita instrumento numa
conta sem titular), e a geração avisa (`conta-sem-titular`), com o apelido de cada uma. O aviso usa o
mesmo corte: a conta sem titular criada no Midaz depois do mês, mas com movimento datado nele,
é avisada; a criada depois e sem movimento até o mês, não.

A **conta de investimento** não entra: a conta cujo instrumento tem
`regulatory_fields.account_type` `INVESTMENT` ou `OTHER_FINANCIAL_INVESTMENTS` é de outro
tipo (`tpConta` 3), que esta versão não declara. Ela sai das contas do titular, das da
pessoa ligada e do limite: o limite soma só as contas que a entrega declara, para que
ninguém seja declarado por um movimento que a entrega não mostra. A transferência entre a
conta de pagamento e a de investimento do mesmo titular continua contando como mesma
titularidade. Um instrumento sem tipo entra, como conta de depósito ou de pagamento.

O número da conta, a data de abertura e o tipo vêm do **instrumento** da conta no CRM
(`banking_details.account`, `banking_details.opening_date`,
`regulatory_fields.account_type`). Uma conta sem instrumento, ou com o instrumento sem o
número ou sem a data de abertura, recusa a entrega daquele declarado, nomeando o campo
que falta. O Reporter confia na origem do dado e não o inventa: a data de criação da conta
no Midaz não substitui a data de abertura. Complete o instrumento e gere o mês de novo.

**O instrumento que vale no mês.** O Midaz deixa apagar o instrumento de uma conta e criar
outro. Para cada conta, vale o instrumento em vigor no fim do mês (criado até ali e não
apagado antes); sem ele, o que valeu em algum momento do mês (a conta apagada no mês leva o
dela); e, quando nenhum existia no mês (a conta migrada, com movimento retrodatado e o
instrumento criado depois), o instrumento vivo hoje, ou, se não há vivo (a conta apagada
depois, com o instrumento dela), o não apagado antes do mês. Esse instrumento dá o número,
a abertura e o tipo da conta (e a marca de conta de investimento). As **pessoas ligadas**
vêm de todo instrumento da conta não apagado antes do mês, cada vínculo pelas datas dele:
o instrumento trocado no meio do mês leva as partes do antigo até a troca, e o cotitular ou
o representante que só estava no antigo continua no mês.

**O que foi apagado no Midaz depois do mês continua nele.** Uma nova geração de um mês
passado (uma retificação, por exemplo) vê as contas, os cadastros e os instrumentos que
existiam naquele mês, mesmo que tenham sido apagados depois, e o limite do semestre soma
as contas apagadas. O Midaz só apaga uma conta sem saldo, apaga junto o instrumento dela e
só apaga o cadastro de quem não tem mais conta nem instrumento; o movimento de antes
continua no razão. Três coisas não voltam: o cadastro e o instrumento apagados de vez
(`hardDelete`) e a parte relacionada removida do instrumento (o Midaz a tira da lista).
A conta apagada sem ter sido encerrada não vai como encerrada no mês em que foi apagada:
encerre a conta antes de apagá-la.

**O titular apagado e cadastrado de novo com o mesmo documento é um declarado só.** O Midaz
guarda um só cadastro vivo por documento, mas aceita um vivo ao lado de um apagado com o
mesmo CPF ou CNPJ. Os dois cadastros chegam como duas linhas do mesmo declarado (a chave é o
tipo e o número do NI), e o contrato escolhe uma: o cadastro **vivo** (sem `apagadoEm`) e,
havendo só apagados, o apagado por último. A entrega sai uma, com o nome, o nascimento e o
endereço do cadastro que valeu. As contas vêm do titular de cada conta (`account.holder_id`),
e o cadastro apagado não tem conta viva (o Midaz só apaga o titular sem conta), então nada
dobra. A escolha é do **instante** em que o cadastro foi apagado (`deleted_at` inteiro, não
só o dia): dois cadastros apagados no mesmo dia se distinguem, e vale o apagado por último.
Isso vale porque o mapeamento lê `deleted_at` SEM `civilDate`: com `civilDate: true` o campo
vira só o dia, dois cadastros apagados no mesmo dia empatam e o mês é recusado.
Só dois cadastros apagados no mesmo instante, que a ordem não distingue, terminam a geração do
mês em `Failed`, dizendo que a ordem não distingue as linhas, sem o documento.

## Os totais do mês

Por conta, o mapeamento soma as operações do mês civil (`operation.created_at`, em
America/Sao_Paulo) que:

- mexem no saldo (`balance_affected`);
- são dos tipos `DEBIT`, `CREDIT`, `OVERDRAFT`, `FEE_SETTLEMENT` e `FEE_REFUND`;
- são em BRL, de qualquer ledger da organização.

O crédito entra em `totCreditos` e o débito em `totDebitos`. A tarifa cobrada
(`FEE_SETTLEMENT`) é débito; a tarifa devolvida (`FEE_REFUND`), crédito. A parte do débito
tirada do cheque especial (`OVERDRAFT`) entra nos totais.

Ficam fora:

- `ON_HOLD`, `RELEASE`, `BLOCK` e `UNBLOCK`;
- as linhas **do próprio bloqueio ou desbloqueio**: a `OVERDRAFT` que o desbloqueio grava ao
  lado do `UNBLOCK` (de crédito, numa conta com dívida no cheque especial, quitando a dívida
  com o valor desbloqueado; ou de débito, quando o desbloqueio entre duas contas tira do
  cheque especial da origem) não é movimento do cliente. A tarifa que o crédito de um
  bloqueio ou desbloqueio cobra de uma dívida de tarifa (`FEE_SETTLEMENT`) fica: é tarifa
  cobrada. Os totais de mesma titularidade deixam fora as mesmas linhas. A `OVERDRAFT`
  companheira sai onde quer que caia: o desbloqueio de uma conta de outro titular para a
  conta com dívida grava o `UNBLOCK` na primeira e só a `OVERDRAFT` na segunda, e esta sai
  dos totais da segunda, como sai do limite (o mapeamento lê as transações de bloqueio da
  organização inteira, e não só as das contas da parte);
- toda transação que não está `APPROVED`, a única situação que o Midaz dá como de dinheiro
  movido: a cancelada (`CANCELED`), a pendente (`PENDING`) e a anotação (`NOTED`, sem
  efeito no saldo);
- o **estorno e o lançamento que ele estornou, os dois**.

A conta sem movimento no mês vai com 0,00.

**A retenção (hold).** Enquanto pendente, ela não conta. Confirmada, conta uma vez, pela
linha `DEBIT` que o Midaz grava para ela, e o mês dessa linha depende do ledger:

- **com validação de rotas** (`validateRoutes` ligado): o Midaz grava o débito na hora da
  **retenção**, com a data dela. Uma retenção criada num mês e confirmada no seguinte fica
  fora da geração feita antes da confirmação; se você gerar aquele mês de novo, ela entra
  no mês da retenção;
- **sem validação de rotas** (o padrão do Midaz): a retenção grava só `ON_HOLD`, e o
  débito é gravado na hora da **confirmação**, com a data dela. A retenção confirmada conta
  no mês da confirmação.

O modo vale para cada retenção como estava quando ela foi criada: um ledger que mudou a
configuração tem retenções dos dois jeitos. Cancelada, a retenção nunca conta.

**O estorno.** O estorno é a transação que aponta outra como origem
(`parent_transaction_id`); a estornada é a que tem um estorno. Os dois saem dos totais e do
limite, em qualquer mês em que estejam. Quando o estorno é deste mês e o original é de um
mês anterior, aquele mês pode já ter ido à Receita com o original: a geração avisa
(`estorno-de-mes-anterior`), com o mês do original. Retificar aquele mês é decisão sua; se
você o gerar de novo, o original sai dos totais dele.

## Mesma titularidade

Os totais de mesma titularidade são os créditos e débitos cujo outro lado da transação
está em contas **da própria instituição** com **exatamente os mesmos titulares** da conta, em
qualquer ordem (Anexo III v1.5.0, campos 168 e 169; IN RFB 1571/2015, art. 5º, § 22).

**O conjunto de titulares de uma conta** é o titular principal (`account.holder_id`) mais os
cotitulares (`PRIMARY_HOLDER`) vigentes no mês, cada documento uma vez: o mesmo conjunto do
`NoTitulares`. O conjunto é **o do mês**: vale todo cotitular cujo vínculo esteve em vigor em
algum dia do mês, e não o conjunto que a conta tinha na data da transação. Se um cotitular
entra ou sai no meio do mês, a conta tem, no mês inteiro, o conjunto com ele. Duas contas são
de mesma titularidade quando os conjuntos são iguais:

- a transferência da conta conjunta de Ana (principal) e Bruno para a conta só de Ana **não**
  é de mesma titularidade (os conjuntos são {Ana, Bruno} e {Ana});
- a transferência entre a conta conjunta de Ana (principal) e Bruno e a de Bruno (principal)
  e Ana **é** (o mesmo conjunto, em outra ordem);
- as contas {Ana, Bruno} e {Ana, Carla} têm o mesmo tamanho e um titular em comum, e **não**
  são de mesma titularidade;
- entre contas de um titular só, o conjunto é o documento do titular, e vale o mesmo critério
  de sempre.

**O que conta de cada perna.** O mapeamento olha, para cada perna da conta no mês, o outro
lado da transação (sem a tarifa, abaixo). Cada perna é julgada pelo **seu** outro lado:

- se **toda** conta do outro lado da perna é de mesmo conjunto que a conta dela, a perna conta
  **inteira**: é o 1:1 e também o 1:n e o n:1 de um conjunto só, e, numa n:m, **cada perna
  cujo outro lado inteiro é do mesmo conjunto**, mesmo que outra perna do mesmo lado não seja;
- senão, numa transação **1:n ou n:1**, a perna que é a única do lado dela conta a **parte
  identificável**: a soma das pernas do outro lado de mesmo conjunto. Exemplos: Rafael envia,
  numa transação só, 100,00 para outra conta dele e 100,00 para Sofia (1:n): dos 200,00 do
  débito, 100,00 contam como mesma titularidade, e o crédito de 100,00 na outra conta dele
  conta inteiro; a conta de Rafael e a de Sofia enviam juntas 60,00 e 40,00 para outra conta
  de Rafael (n:1): o débito de 60,00 conta, e o crédito de 100,00 na conta de destino conta
  os 60,00 que vieram da conta do Rafael;
- senão, **nada**: a perna de uma transação **n:m** cujo outro lado tem alguma conta de
  conjunto diferente, porque não há como dizer qual parte de cada débito foi para qual
  crédito.

Numa n:m a regra é por perna e pode ser assimétrica. Exemplo: Lara e Mário têm duas contas
conjuntas {Lara, Mário}, e Lara tem uma conta só dela. Numa transação só, a conta conjunta
de Lara e a conta só dela debitam 30,00 e 20,00, e duas contas conjuntas {Mário, Lara}
recebem 25,00 cada uma. O débito de 30,00 da conta conjunta conta inteiro (as duas contas do
outro lado são do mesmo conjunto). O débito de 20,00 da conta só da Lara **não** conta (o
outro lado é de dois titulares). Os dois créditos de 25,00 **não** contam: o outro lado de
cada um inclui a conta só da Lara, de conjunto diferente, e como cada crédito é uma entre
duas pernas do lado dele, também não há parte identificável a contar. Os débitos contam
30,00 e os créditos 0,00, ainda que o dinheiro que a conta conjunta mandou tenha ido, todo,
para contas do mesmo conjunto.

A parte identificável e a regra por perna da n:m são **interpretações da Lerian**: o Anexo
III não diz como repartir uma transação de lados mistos. Se a sua leitura for outra, fale
com a Lerian antes de enviar.

- Um lado com várias contas, todas do mesmo conjunto de titulares, é de mesma titularidade.
- **O outro lado é lido em qualquer mês.** Com validação de rotas, a retenção grava o
  débito da origem na hora dela e a confirmação grava o crédito do destino na hora da
  confirmação: uma retenção entre contas do mesmo titular feita num mês e confirmada no
  seguinte tem as duas pernas em meses diferentes, e cada mês acha o outro lado no outro.
- A conta sem titular (`@external`, contas internas) nunca tem o mesmo conjunto: a perna cujo
  outro lado é só ela não conta, e, num lado misto, ela é uma perna que não conta.
- **A tarifa não conta como outro lado.** No Midaz a tarifa é perna da mesma transação, e a
  conta de tarifas não tem titular. O mapeamento tira do outro lado as pernas que o motor
  de tarifas do Midaz criou (marcadas `feeLeg` na metadata da operação, lida da fonte
  `midaz_transaction_metadata`) e as de dívida de tarifa (`FEE_SETTLEMENT`,
  `FEE_REFUND`): a transferência entre contas do mesmo titular com tarifa conta dos dois
  lados. O débito da tarifa entra no total do pagador e fica fora da mesma titularidade.
  Na tarifa **descontada** do valor transferido, o débito do pagador é um só e inclui a
  tarifa: ele entra inteiro na mesma titularidade do pagador, e o recebedor conta o que
  recebeu.
- **O documento é casado como o CRM o guarda.** O Midaz não tira a máscara do CPF ou do
  CNPJ: `123.456.789-01` num cadastro e `12345678901` em outro não casam, aqui e no
  casamento das pessoas ligadas. **Pré-condição:** `holders.document` e
  `related_parties.document` (partes relacionadas dos instrumentos) gravados só com os
  dígitos e de forma idêntica para a mesma pessoa. Sem isso, a comparação de mesma
  titularidade (o conjunto de titulares de cada conta) e o `NoTitulares` podem sair errados:
  a mesma pessoa conta como duas, e o conjunto de duas contas dos mesmos titulares sai
  diferente. O Reporter não confere nem normaliza (ver "O que o cadastro no Midaz precisa ter").

A transferência para conta do mesmo titular em **outra instituição** não entra. O Anexo III
admite identificá-la pela declaração do cliente, e o Midaz não registra essa declaração.

O total de mesma titularidade sai das mesmas operações do total, uma parte dele, e em geral
não passa do total (MS1072, MS1073). A exceção é uma transação **n:1 com tarifa descontada**
do valor transferido: o débito do pagador é uma perna só, que inclui a tarifa, e a parte
identificável que o destino conta pode passar do que ele recebeu. O motor não tem um mínimo
entre dois campos (ver "O que o Reporter não confere"), e a Receita confere.

## O saldo da conta

O Anexo III pede em `vlrUltDia` o saldo do **último dia útil** do ano ou, na conta
encerrada, do **dia útil imediatamente anterior ao encerramento** (IN RFB 1571/2015,
art. 5º, § 2º). O saldo é obrigatório em dezembro e no mês do encerramento (MS1108), com o
sinal de menos quando negativo. Nos outros meses ele não sai no arquivo.

O mapeamento de referência escreve o **saldo no fim do último dia do mês**: a soma com sinal,
até ali, das operações que mexeram no saldo da conta, dos **mesmos tipos dos totais**
(`DEBIT`, `CREDIT`, `OVERDRAFT`, `FEE_SETTLEMENT`, `FEE_REFUND`), em todos os saldos dela, o
mesmo método de estoque do 4111, sem as transações canceladas, pendentes e as anotações. Não
há corte pelo estorno.

**A conta encerrada no mês leva o saldo do dia útil imediatamente anterior ao encerramento.**
O Midaz só encerra uma conta sem saldo, e o dinheiro sacado no dia do encerramento já saiu:
o saldo no instante do encerramento seria quase sempre 0,00. O mapeamento corta cada conta
encerrada no **fim do dia útil anterior ao dia do encerramento**, pelo calendário de dias
úteis do contrato (`dias-nao-uteis.yaml`, curadoria da Lerian), e soma só as operações
anteriores a esse corte. Um encerramento numa terça corta na segunda; num sábado, domingo ou
na segunda seguinte, corta na sexta (e um feriado entre eles empurra o corte para o dia útil
antes dele). Uma conta encerrada que não teve operação até o corte sai com 0,00. As operações
são lidas uma a uma só da **janela do mês de negócio** (do fim do último dia útil do mês
anterior ao fim do mês): o corte de nenhuma conta cai antes dela, e o saldo de tudo o que é
anterior entra como uma soma só, calculada no banco, com as mesmas operações do saldo. O
resultado é o mesmo de somar a história inteira. O calendário
cobre 2025-01-01 a 2027-12-31. A recusa vem do **dia útil anterior** ao encerramento, quando
ele cai fora da cobertura do calendário, e não da data de encerramento em si: uma conta encerrada
em 2025-01-02 tem o dia útil anterior em 2024-12-31 (o 2025-01-01 é feriado), que está antes de
2025-01-01, e a geração do mês é recusada. O calendário se estende com uma nova versão do
documento. Pela mesma abertura da janela, o mês 2025-01 (cujo último dia útil do mês anterior,
2024-12-31, está fora da cobertura) tem a geração recusada, com ou sem conta encerrada.

**O saldo segue a linha `DEBIT`, como os totais.** Só `ON_HOLD` e `RELEASE` ficam fora; o
bloqueio e o desbloqueio (`BLOCK`, `UNBLOCK` e a `OVERDRAFT` que o desbloqueio grava numa
conta com dívida no cheque especial) ficam, porque o bloqueio pode ser entre duas contas e o
desbloqueio pode quitar o cheque especial: só a soma inteira dá o saldo. Assim:

- a retenção **confirmada** sai do saldo quando o Midaz grava o débito dela: na retenção,
  com validação de rotas; na confirmação, sem ela (ver "A retenção", acima);
- a retenção **pendente** no momento da geração não é descontada: o valor retido ainda é do
  titular;
- a retenção **cancelada** nunca conta.

Com validação de rotas, uma retenção aberta no fim do mês e confirmada depois **não** conta
como dinheiro do titular naquele mês: o débito dela já tem a data da retenção. Sem validação,
ela conta até a confirmação. Somar as linhas `ON_HOLD` não serve aos dois modos: sem
validação de rotas a retenção confirmada ficaria descontada duas vezes (a `ON_HOLD` da
retenção e o `DEBIT` da confirmação).

O valor pode divergir do que o Anexo pede em dezembro, quando há lançamento num dia não
útil entre o último dia útil do ano e o dia 31: o saldo é o do fim do mês, o mesmo instante
que o limite usa, e o último dia útil do ano não é o corte. Essa é uma interpretação da
Lerian. Na conta encerrada, o corte é o dia útil anterior (acima).

O calendário trata o dia 31/12 como dia útil, como as cópias dele nos documentos do BCB: só
não é quando cai em sábado ou domingo, e em 2025, 2026 e 2027 cai numa quarta, quinta e sexta.
Para o `vlrUltDia` de dezembro isso quer dizer que, nesses anos, o último dia útil do ano é o
próprio dia 31 e o saldo do fim do mês é o do último dia útil, sem diferença para o que o Anexo
pede. E uma conta encerrada em janeiro tem o corte em 31/12 quando o encerramento cai no
primeiro dia útil do ano seguinte (2026-01-02 corta em 2025-12-31). Não é uma regra nova do
mapeamento: é o que o calendário já diz.

**O saldo do limite e o saldo informado** são do mesmo instante e da mesma soma, toda
operação menos `ON_HOLD` e `RELEASE` (o bloqueio e o desbloqueio ficam), mas não são o
mesmo número: o do limite deixa fora o estorno e o que ele estornou, e o informado os soma.
Eles divergem quando o original é de um mês e o estorno de outro.

**O crédito do desbloqueio no limite.** Os créditos e os débitos do limite são os dos totais,
por conta e mês. O desbloqueio numa conta com dívida no cheque especial grava, ao lado do
`UNBLOCK`, uma `OVERDRAFT` de crédito que quita a dívida com o valor desbloqueado: não é
dinheiro novo do cliente, e o limite a deixa fora, como os totais. O mapeamento lê o id
dessas operações (as `OVERDRAFT` das transações de bloqueio e desbloqueio do semestre) e o
tira da leitura do limite pelo id da **operação**, não da transação: o resto da transação de
bloqueio segue como era, e uma `OVERDRAFT` que não é de bloqueio (o cheque especial usado num
saque, por exemplo) continua contando. Há dois tetos, e passar de qualquer um faz o Reporter
recusar a leitura em vez de contar a menos. A leitura das transações de bloqueio e
desbloqueio do semestre devolve uma linha por transação e tem o teto de linhas
(`DATASOURCE_DEFAULT_ROW_CEILING`, 150.000 por padrão): ~150.000 transações de bloqueio por
semestre. E a lista de ids das `OVERDRAFT` tem de caber numa leitura só, sem lotes: o motor
cobra de cada id 2 × (36 + 1) = 74 bytes do teto de 4 MiB do filtro (4.194.304 ÷ 74 =
~56.680 ids), menos os ~1.000 ids de conta do lote (`REGULATORY_SPLIT_IN_CHUNK`), ou seja,
~55.000 `OVERDRAFT` de bloqueio por semestre. Reduzir a partição não muda nenhum dos dois. Os
totais do mês leem as mesmas transações da organização inteira (uma linha por transação do
mês, teto de ~150.000 por mês).

## O que você preenche no mapeamento

O Midaz não guarda tudo o que o evento pede. O mapeamento de referência deixa pendente o
que é escolha da instituição; enquanto um campo obrigatório estiver pendente, o rascunho sai
com a pendência e não pode ser aprovado nem baixado.

| Campo | O que escolher |
|---|---|
| `tpAmb` | `1` produção, `2` produção restrita (testes). |
| `cnpjDeclarante` | O CNPJ da instituição, 14 posições, sem máscara. O Reporter confere que é o da instituição da entrega. |
| `inDeclaracaoPropriaCRS` | Se as pessoas declaradas têm declaração própria do CRS: `CRS901` tem, `CRS902` não tem. Sem padrão: escolher é declarar. |
| `formaAberturaConta` | `1` presencial, `2` virtual. A sugestão para IP, SCD e SCFI é `2`. Um valor vale para todas as contas; dê o mesmo nos dois conjuntos de contas (`contaTitular` e `contaVinculado`). |

**O subtipo da conta.** O mapeamento de referência declara **toda conta de cliente que
entra como `105`**, conta de pagamento pré-paga, com o tipo do número `OECD602`, seja qual
for o `regulatory_fields.account_type` do instrumento (`DEPOSIT`, `SAVINGS`, `PAYMENT`,
`NON_RESIDENT` ou nenhum). Troque o código do tipo que, na sua
instituição, for outro, na tabela de `contaTitular` e na de `contaVinculado`:

- `107` (conta em moeda eletrônica) leva o tipo do número `OECD606`; o contrato recusa
  `OECD606` em outro subtipo e `OECD602` no `107`;
- `106` (conta de pagamento pós-paga), `109` (conta salário) e os demais subtipos de conta de
  depósito estão no domínio;
- `101` (conta corrente) e `102` (poupança) não são aceitos nesta versão: o número dessas
  contas tem a máscara `agência|operação|conta` (MS1040), que o contrato não confere;
- a conta de investimento é de outro tipo (`tpConta` 3), que esta versão não declara: o
  `tpConta` é sempre `1`, conta de depósito. O mapeamento de referência tira da leitura as
  contas de instrumento `INVESTMENT` ou `OTHER_FINANCIAL_INVESTMENTS`
  (`instrumentosDeInvestimento`), e elas não chegam à tabela do subtipo. Se a sua
  instituição marca investimento com outro tipo, acrescente-o ao filtro dessa leitura; não
  o mapeie para um subtipo de conta de depósito.

**O celular e o MAC address da abertura.** A partir de 01/01/2027, a conta de depósito aberta
de forma virtual (`formaAberturaConta` 2) tem de trazer um dos dois (MS1222). Os dois campos
são opcionais no XSD e no contrato. O Midaz não guarda nenhum: o mapeamento de referência os
traz em `contaTitular` e `contaVinculado` como `manual` com pendência, como a
`formaAberturaConta`, e a pendência não bloqueia (o campo é opcional). Você aponta cada um
para a sua consulta (um campo de metadata do CRM ou uma tabela sua) ou dá um valor fixo; em
branco, o elemento não sai. O CRM tem `contact.mobile_phone`, o celular atual do titular, que
não é necessariamente o da abertura: você decide se ele serve. O contrato não confere a
combinação de forma de abertura, data e campo. Sobre a regra: em produção restrita a Receita
respondeu MS1222 como aviso ("Telefone de abertura não informado."), e o texto dela não diz se
a data vale para a abertura da conta ou para a recepção do evento.

**As contas de cliente sem titular — escolha sua.** O aviso lê as contas sem titular dos
tipos de conta (o `key_value` do tipo de conta no Midaz) que a sua instituição usa para
conta de cliente. Os tipos do exemplo são os da homologação (`deposit`, `conta_pre_paga`,
`passivo`), não um padrão: troque-os pelos seus na leitura `contasSemTitular`, a única que
os lista. O aviso usa o corte da conta do titular: avisa a conta encerrada dentro do mês e
deixa de fora a encerrada ou apagada antes dele.

**O número e o bairro do endereço.** O Midaz guarda o logradouro com o número numa linha e
não tem bairro. Se a sua instituição os guarda à parte (em `metadata`, por exemplo), aponte
`numero` e `bairro` no mapeamento.

**O país do endereço** é `BR`, constante: esta versão declara só residentes no Brasil.

## O que o cadastro no Midaz precisa ter

Para o declarado (o cadastro de titular no CRM):

- `document`: o CPF (11 dígitos) ou o CNPJ (14 posições), **só os dígitos** (e as letras do
  CNPJ alfanumérico), do mesmo jeito no cadastro e nas partes relacionadas dos
  instrumentos: o Midaz guarda o documento como recebe, e um com máscara não casa com o
  mesmo sem ela;
- `type`: `NATURAL_PERSON` (CPF) ou `LEGAL_PERSON` (CNPJ);
- `name`: até 100 posições;
- o endereço principal (`addresses.primary`): `line_1` (logradouro e número, até 100
  posições), `line_2` (complemento, até 20, opcional), `zip_code` (oito dígitos), `city`
  (até 32) e `state` (a sigla da UF, duas letras). Sem logradouro, CEP, cidade ou UF, a
  entrega daquele declarado é recusada, nomeando o campo;
- `natural_person.birth_date`, opcional, depois de 01/01/1900.

Um cadastro **vivo** por documento: dois vivos o Midaz não aceita, e um apagado ao lado
de um vivo com o mesmo documento é um declarado só, com os dados do vivo (ver "O que foi
apagado no Midaz depois do mês continua nele", acima).

Para a conta: o instrumento (alias) com `banking_details.account` (até 50 posições),
`banking_details.opening_date` e, se você distingue subtipos, `regulatory_fields.account_type`;
e as partes relacionadas (`related_parties`) com documento, papel e as datas do vínculo.

A Receita proíbe aspas (`"`), apóstrofo (`'`), cerquilha (`#`) e hífen duplo (`--`) no
conteúdo.

## Avisos

A geração do mês registra avisos. Nenhum recusa a geração: cada um diz o que conferir antes
de aprovar e enviar.

| Aviso | Quando |
|---|---|
| `sem-abertura` | Nenhuma abertura do semestre do mês foi aceita pela Receita (ou aprovada, quando nenhum resultado foi importado). A Receita recusa o movimento sem ela (MS1047). |
| `apos-fechamento` | Um fechamento aceito cobre o mês. A Receita recusa o movimento de um semestre fechado (MS1047): retifique a abertura, envie o movimento e retifique o fechamento (ver o manual do fechamento). |
| `conta-sem-titular` | Há contas de cliente sem titular; elas não entram em nenhuma entrega. O aviso lista os apelidos. |
| `vinculado-sem-cadastro` | Há pessoas ligadas a contas sem cadastro de titular com o mesmo CPF ou CNPJ; elas não são declaradas. O aviso lista as contas. |
| `estorno-de-mes-anterior` | Há estornos no mês de lançamentos de meses anteriores. O aviso lista os meses dos originais. |

Os dois primeiros avisos citam a MS1047. O mês fora do período da abertura (MS1043) é
conferido pela Receita: o aviso compara o mês com o semestre da abertura, sem as datas
`dtInicio` e `dtFim` dela.

O Reporter vê só as entregas dele e os resultados importados. Uma abertura ou um
fechamento enviados por outra ferramenta não aparecem nos avisos.

## Original, retificação e exclusão

| `indRetificacao` | Quando |
|---|---|
| `1` | O original: a primeira entrega do declarado no mês. |
| `2` | Retificação espontânea: o mês do declarado mudou. |
| `3` | Retificação a pedido da Receita. |

### Resultado da Receita

A Receita responde por evento, pelo **id** que o arquivo levou (`ID` + 18 dígitos). O
resultado é importado no Reporter pelo id, de três formas: pela API, pelo XML de retorno
do lote da Receita ou por um CSV. Cada entrega Final passa a mostrar:

- **Aceita pela Receita**, com o recibo; é ele que a retificação toma;
- **Recusada pela Receita**, com as ocorrências (código e mensagem). Um original recusado
  libera o mês daquele declarado: gere um novo original para ele.

Importar o mesmo resultado de novo não muda nada. Um aceite não é trocado por outro
resultado.

### Retificação

Numa retificação, **deixe o `nrRecibo` em branco**. Cada entrega da geração toma o recibo do
último evento aceito **do seu declarado** naquele mês, o do resultado importado, e registra
de onde o tirou. Um recibo digitado numa geração do mês é recusado (`400 RPT-0276`), porque
cada declarado retifica o próprio evento.

O declarado sem um recibo para tomar (nada aceito, o resultado do último ainda não
importado, ou o último excluído) fica fora da geração, com `RPT-0275` e o motivo; os
demais são gerados. Para retificar só alguns declarados, peça a geração do mês só para eles.

Cada geração tira um **id de evento novo** para cada entrega: uma retificação é um evento
novo, ligado ao anterior pelo recibo.

### Exclusão

Um evento de movimento enviado indevidamente se exclui pela Exclusão de Evento
(`br.rfb.efinanceira-exclusao`), gerada **a partir da entrega aceita** daquele declarado: o
Reporter preenche o recibo. Aceita a exclusão, a entrega é marcada "excluída na Receita" e
o mês daquele declarado volta a aceitar um original. Se a entrega excluída era uma
retificação, o original e as retificações anteriores daquele declarado no mês deixam de
contar sem marca. Eles não impedem o original novo (a geração do mês não pula mais o
declarado com `RPT-0197`), e o fechamento não os conta no indicador de movimento do
semestre. A Receita só exclui o movimento com a e-Financeira do período em andamento
(MS1082). O manual da exclusão explica o resto.

> Este comportamento segue o Manual de Orientação do Usuário da e-Financeira, mas ainda
> não foi homologado frente à Receita; será confirmado com o primeiro cliente.

**Não mande a retificação e a exclusão do mesmo evento no mesmo lote** (Manual de
Orientação do Usuário v2.1.2, p.62). Montar os lotes é da etapa que transmite.

## O arquivo sai sem assinatura

O XSD oficial exige a assinatura digital (`ds:Signature`) dentro de `<eFinanceira>`. O
Reporter gera cada evento **sem** ela. Assinar com o e-CNPJ ICP-Brasil do declarante
(XMLDSig), montar os lotes de até 50 eventos, cifrá-los e transmiti-los à Receita são da
etapa que envia o arquivo: cada regulador pede o seu certificado, e o Reporter não o guarda.
O recibo ou a recusa que a Receita devolve volta ao Reporter pela importação do resultado.

Por isso o arquivo baixado do Reporter não valida contra o XSD oficial tal como está; a
pasta `schema/` explica como validar antes e depois da assinatura.

## De onde vem cada valor

O mapeamento de referência lê o Midaz v4.6.0 (e também o v4.4.3: nenhuma coluna nova é
usada): o CRM (`plugin_crm`, os cadastros de titular e os instrumentos), as contas e os
ledgers (`midaz_onboarding`), as operações com as transações (`midaz_transaction`) e a
metadata das operações, para a marca de tarifa (`midaz_transaction_metadata`, o Mongo
da metadata do ledger). Os documentos dessa metadata não têm organização: no escopo da
instituição, marque a tabela `operation` dessa fonte como compartilhada (`shared`). O
mapeamento só a lê pelos ids das operações da própria organização.

| No arquivo | De onde vem |
|---|---|
| `id` | Gerado pelo motor para cada entrega. |
| `indRetificacao` | Parâmetro da geração. |
| `nrRecibo` | Na retificação, o recibo do último evento aceito do declarado no mês. |
| `tpAmb` | Você preenche. |
| `aplicEmi`, `verAplic` | Constantes: `1` (aplicativo da empresa) e `Lerian Reporter`. |
| `cnpjDeclarante` | Você preenche; conferido contra o cadastro da instituição. |
| `tpNI` | `type` do cadastro: `NATURAL_PERSON` é `1` (CPF), `LEGAL_PERSON` é `2` (CNPJ). |
| `NIDeclarado` | `document` do cadastro. |
| `inDeclaracaoPropriaCRS` | Você preenche. |
| `NomeDeclarado` | `name` do cadastro. |
| `DataNasc` | `natural_person.birth_date`, quando houver. |
| `EnderecoLivre` | Montado do endereço principal do cadastro: `logradouro, número, complemento, bairro/CEP/cidade/UF` (as partes opcionais ausentes saem com a vírgula delas). |
| `Pais` (endereço) e `Reportavel/Pais` | `BR`. |
| `anoMesCaixa` | O mês da geração, `AAAAMM`. |
| `tpConta` | `1` (conta de depósito). |
| `subTpConta`, `tpNumConta` | Pela tabela do mapeamento sobre `regulatory_fields.account_type`; o padrão é `105` e `OECD602`. |
| `numConta` | `banking_details.account` do instrumento. |
| `dtAberturaConta` | `banking_details.opening_date` do instrumento. |
| `formaAberturaConta` | Você preenche. |
| `celularAberturaConta`, `MACAddressAberturaConta` | Você preenche (opcionais; pendência que não bloqueia). Em branco, não saem. |
| `tpRelacaoDeclarado` | `1` na conta do titular; pelo papel da parte relacionada na da pessoa ligada. |
| `NoTitulares` | O titular mais os cotitulares vigentes. |
| `dtEncerramentoConta` | `account.closed_at`, no dia civil de Brasília, só na conta encerrada no mês. |
| `totCreditos`, `totDebitos` | As operações do mês (ver "Os totais do mês"); `0,00` em dezembro e no encerramento abaixo do limite. |
| `totCreditosMesmaTitularidade`, `totDebitosMesmaTitularidade` | A parte dos totais com contas do mesmo titular na instituição. |
| `vlrUltDia` | O saldo no fim do mês, só em dezembro e no mês do encerramento. |
| `PgtosAcum` | Um grupo, `999` com `0,00`: as contas desta versão não pagam rendimento. |

O arquivo não leva `moeda`: as contas desta versão são em real, e a Receita só exige a moeda
de conta em moeda estrangeira (MS1154).

## O tamanho da partição

O Reporter divide a geração em partições de declarados (`REGULATORY_SPLIT_PARTITION_SIZE`, o
número de chaves por partição) e lê as transações de cada partição inteira, uma vez. Cada
leitura de uma partição tem um teto de linhas (`DATASOURCE_DEFAULT_ROW_CEILING`, 150.000 por
padrão), e a partição que passa dele falha. O que decide o tamanho da partição é quantas
pernas (operações) cada declarado tem no mês, e não o número de declarados:

    chaves por partição ≈ 150.000 ÷ (pernas lidas por chave no mês)

Num mês comum, de poucas pernas por declarado, a partição padrão cabe com folga. Uma
transação em lote, com centenas de pernas, multiplica a conta: um declarado que movimenta
300 pernas no mês ocupa o espaço de 300 declarados comuns, e a mesma transação n:m multiplica
ainda os pares de pernas que a mesma titularidade compara (só entram nessa conta os pares de
mesmo tamanho de conjunto e de mesmo titular principal; os demais já saem sem os cotitulares).
Se a geração falhar com "matched more than the configured ceiling of 150000 rows" numa leitura
das pernas ou dos cotitulares, reduza `REGULATORY_SPLIT_PARTITION_SIZE` (ou, se o Reporter tiver
memória para isso, suba o teto) e gere de novo.

Reduzir a partição também reduz a leitura das operações das contas encerradas no mês
(`operacoesDasEncerradas`, restringida por partição): o piso que ela não reduz é o das operações,
dentro da janela do mês de negócio, das contas encerradas de **um** titular declarado. Não
são cortadas por partição as leituras de bloqueio: (a) as transações de bloqueio e desbloqueio
do semestre (`bloqueiosDoSemestre`) e (b) as do mês (`transacoesDeBloqueio`; ver "O crédito do
desbloqueio no limite"). Nesses casos suba o teto de linhas (`DATASOURCE_DEFAULT_ROW_CEILING`),
se o worker tiver memória.

Referência medida (2026-12-11): a carga de 100 mil declarados passou com 2.500 chaves por
partição (Done, 40 partições, 1.558 s no total, pico de 1.663 MiB, ~1,62 GiB, no worker de
2 GiB, com o orçamento de volume desligado). Meça o seu mês antes de fixar o valor.

## O que o Reporter confere

- O mês já encerrado; o `indRetificacao` (`1`, `2` ou `3`); o recibo recusado no original,
  tomado do último aceite do declarado na retificação, e recusado se digitado numa geração
  do mês; um original por declarado e mês entre as entregas do Reporter.
- Tamanho, domínio e formato de cada campo, pelas tabelas de códigos da Receita: tipo do NI,
  tipo e subtipo da conta (o subtipo do tipo 1, sem `101` e `102`), tipo do número da conta,
  relação com a conta (sem o `4`, intermediado), tipo de endereço, UF, pagamento `999` com
  `0,00` (MS1039).
- A forma do CPF ou CNPJ (11 dígitos ou 14 posições) e do CNPJ da declarante, que tem de ser
  o da instituição da entrega.
- A data de nascimento depois de 01/01/1900.
- O id do evento: `ID` + 18 dígitos (MS1066), que não se repete entre as gerações do Reporter.
- Os valores com vírgula decimal, duas casas, sem separador de milhar; o saldo com o sinal de
  menos quando negativo.
- A mesma conta uma vez por declarado (MS1102).
- O `OECD606` só na conta em moeda eletrônica, `107` (MS1238).
- Ao menos uma conta por declarado (MS1103): o declarado sem conta não tem entrega.
- O saldo só em dezembro e no mês do encerramento.
- O grupo `infoConta` em toda conta (MS1058, MS1059) e o namespace da versão 1.5.0 (MS1018).
- A versão do aplicativo sem aspas, apóstrofo e cerquilha.

## O que o Reporter não confere

- **Dígitos verificadores** do CNPJ da declarante e do CPF ou CNPJ do declarado, e que o
  tamanho do NI bate com o `tpNI` (MS1002, MS1057): o Reporter confia na origem do dado; a
  Receita recusa um dígito errado.
- **Data de nascimento antes de hoje** (MS1178): o motor não compara um campo com o dia da
  geração.
- **Mesma titularidade até o total** (MS1072, MS1073): o motor não compara dois campos de uma
  linha. O mapeamento de referência tira um do outro, das mesmas operações, e numa n:1 com
  tarifa descontada a parte de mesma titularidade pode passar do total do crédito: o motor
  não tem um mínimo entre dois campos.
- **Saldo obrigatório em dezembro e no encerramento** (MS1108): o contrato apaga o saldo nos
  outros meses, mas não o exige nesses. O mapeamento de referência o calcula sempre; um
  mapeamento seu que não o calcule passa daqui e é recusado pela Receita.
- **Data de encerramento no mês informado e nunca em dois meses** (MS1107): o mapeamento de
  referência só lê as contas encerradas dentro do mês; o contrato não compara a data com o
  mês.
- **Celular ou MAC address na conta aberta de forma virtual** a partir de 01/01/2027
  (MS1222): o contrato não confere a combinação; a Receita respondeu aviso em produção
  restrita.
- **Abertura do semestre e fechamento aceito** (MS1047) e **mês dentro do período da
  abertura** (MS1043): o Reporter avisa, pelas entregas dele, e não recusa.
- **Original ativo na Receita** (MS0023) e **recibo do último evento** (MS1004, MS1006): o
  Reporter vê só as próprias entregas; um original ou uma retificação enviados por outra
  ferramenta, só a Receita vê.
- **Id único na base nacional** (MS1001): um id que outra ferramenta já tenha enviado pela
  mesma instituição, só a Receita vê.
- **Ambiente de destino** (MS1163): um `tpAmb` `2` enviado à produção é recusado pela Receita.
- **Hífen duplo** (`--`) num campo de texto: a Receita recusa (MS1124).
- **Códigos vigentes na data de recepção** (MS2009, MS2010, MS2014, MS2017, MS2018,
  MS2022): o domínio do contrato é o que estava vigente em 25/11/2026; uma mudança das
  tabelas da Receita chega com uma nova versão do documento.
- **Mesma titularidade com outra instituição**: não entra nos totais (ver "Mesma
  titularidade").
- **A mesma conta como titular e como pessoa ligada** do mesmo declarado (MS1102): o
  contrato confere a repetição dentro de cada conjunto de contas, não entre os dois. Só
  acontece com o mesmo documento gravado com e sem máscara no CRM.
- **O fuso da implantação** (`REPORT_TIMEZONE`): ver "O mês".
- **O tipo do instrumento**: o contrato não vê o `regulatory_fields.account_type`. Quem tira
  as contas de investimento é o mapeamento (ver "Quais contas entram"); um mapeamento seu
  que não as tire as declara como conta de depósito.
- **Retificação e exclusão do mesmo evento no mesmo lote** (Manual de Orientação do Usuário
  v2.1.2, p.62): montar os lotes é da etapa que transmite.
- **Assinatura e transmissão**: da etapa que envia o arquivo.

A lista das 77 regras da Receita que valem para o evento, com quem responde por cada uma,
está em `schema/README.md`.

## Esta versão não atende

- **Residentes no exterior**, os grupos do CRS e do FATCA (`tpDeclarado`, `NIF`,
  `paisResid`, `PaisNacionalidade`, `Proprietarios`) e `Reportavel` diferente de `BR`. Uma
  pessoa com residência fiscal no exterior precisa de outra ferramenta nesta versão.
- **Câmbio** (`Cambio`).
- **Medidas judiciais** (`MedJudic`): o Midaz não as registra, e toda conta sai com
  `infoConta`.
- **Fundos** (`Fundo`) e **intermediários** (`Intermediario`, relação `4`).
- **Contas remuneradas**: os pagamentos acumulados saem sempre `999` com `0,00`.
- **Conta corrente e poupança** (`101`, `102`) e **contas de investimento** (`tpConta` 3).
- **Previdência Privada**: IP, SCD e SCFI não estão entre as instituições habilitadas.

## Fonte primária

- IN RFB 1571/2015, na redação da IN RFB 2278/2025: art. 5º, §§ 12 e 14; art. 7º; art. 7º-A.
- IN RFB 1571/2015, art. 5º, §§ 2º (saldo do dia útil imediatamente anterior ao encerramento) e 22 (mesma
  titularidade: exatamente os mesmos titulares). O Anexo III v1.5.0 cita esses dois pontos como "art. 10, § 2º" e
  "art. 8, inciso IV" da IN RFB 2219/2024, norma revogada pela IN RFB 2247/2025 (DOU de 15/01/2025, art. 1º), que
  restabeleceu a IN RFB 1571/2015; a Lerian cita a norma em vigor. Fonte consultada em cópias da legislação
  (normaslegais.com.br); o portal oficial da Receita não pôde ser lido nesta conferência.
- Anexo III do manual da e-Financeira — Leiautes do Módulo Movimentação Financeira v1.5.0
  (ADE Cofis 10/2026, `http://sped.rfb.gov.br/arquivo/download/8233`):
  `schema/anexo-iii-movimentacao-financeira-v1-5-0.pdf`, com a tabela de regras nas
  páginas 71 a 91.
- XSD oficial: `schema/evtMovOpFin-v1_5_0.xsd`.
- Anexo VI — mensagens de retorno das validações (ADE Cofis 10/2026,
  `http://sped.rfb.gov.br/arquivo/download/8235`):
  `br/rfb/e-financeira/schema/anexo-vi-regras-de-validacao.pdf`.
- Manual de Orientação do Usuário da e-Financeira v2.1.2 (ADE Cofis 10/2026): §1.6 (o
  semestre), p.25 (restrições de exclusão) e p.62 (retificação e exclusão do mesmo evento
  em lotes separados).
- Tabelas de códigos da Receita: `br/rfb/e-financeira/tabelas/`.
