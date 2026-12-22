# Cadoc 6209 — Estatísticas de canais, operações e cartões

> Documento de leitura. Explica o que este regulatório é e o que a Lerian assume
> ao gerá-lo. **Não repete o contrato**: campos, formatos, domínios e periodicidade
> estão em `contract.yaml`, e é ele que vale. O que está aqui é o que nenhum arquivo
> consegue dizer. "M p.N" é a página N do manual do Banco Central, versão 2.0.8
> (`schema/6209-manual-v2.0.8.pdf`). Quando o texto é uma leitura nossa, e não uma
> regra do Banco Central, ele diz isso.

## O que é

O retrato trimestral de como os clientes usam a instituição: por qual canal, para
qual produto, quantas operações e de que valor. O Banco Central recebe **um arquivo**,
`BACEN.ZIP`, com os oito TXT na raiz, e valida os oito juntos (M p.25). Por isso há uma
geração, um rascunho e uma aprovação.

| Arquivo | De onde vem |
|---|---|
| `TRANSOPA.TXT` | `operacoes` (lida da base) mais `operacoesDeclaradas` |
| `OPEINTRA.TXT` | `intrabancarias` (lida da base) mais `intrabancariasDeclaradas` |
| `USUREMOT.TXT` | `usuarios` (lida da base) mais `usuariosDeclarados` |
| `ESTATCRT.TXT` | `cartoes` |
| `ESTATATM.TXT` | `caixasEletronicos` |
| `CONGLOME.TXT` | `participantes` |
| `CONTATOS.TXT` | `contatos` |
| `DATABASE.TXT` | a data-base da geração |

## Quem entrega e quando

- **Quem está obrigado** (IN BCB 335/2022, art. 1): bancos múltiplos, bancos múltiplos
  cooperativos, bancos comerciais, caixas econômicas, sociedades de crédito, financiamento
  e investimento, sociedades de crédito direto, sociedades de crédito ao microempreendedor
  e à empresa de pequeno porte, sociedades de empréstimo entre pessoas e instituições de
  pagamento autorizadas a funcionar pelo Banco Central. O catálogo marca este documento
  para IP, SCD e SCFI; as outras instituições da lista também entregam o 6209, e o
  catálogo ainda não as marca.
- **Prazo:** o último dia útil do mês seguinte ao fim do trimestre (IN BCB 335/2022, art. 2,
  parágrafo único: "enviadas até o último dia útil do mês subsequente ao fim do trimestre
  de referência"; o manual diz o mesmo, M p.5). Para a primeira data-base deste documento,
  2027-03, o prazo é **30/04/2027**: é essa regra aplicada a abril de 2027.
- **Datas de transição** (IN BCB 793/2026, art. 3): o recebimento dos dados do 1º trimestre
  de 2027 começa em 01/04/2027, e a retificação dos trimestres desde o 1º de 2023 vai até
  30/07/2027. A IN 793 entra em vigor em 04/01/2027 (art. 4).
- **Lembrete:** a recomendação é o vencimento no **dia 25** dos meses 1, 4, 7 e 10, com um
  aviso antes. O lembrete do Reporter não passa para o dia útil: o dia 25 é uma margem
  nossa, não uma data do Banco Central.
- O Reporter recusa um trimestre que ainda não fechou e um trimestre com mais de 60 meses.

## O que você preenche no mapeamento

Nada aqui tem valor padrão. O que falta aparece no rascunho e impede a aprovação.

1. **O canal.** O Midaz não guarda por onde a operação entrou. Veja a seção "Canal".
2. **As rotas.** A instituição classifica as rotas no Midaz: três chaves em cada rota de
   transação e o papel em cada rota de operação. O mapeamento não muda e não nomeia rotas.
   Veja "Classificar as rotas".
3. **Os sete conjuntos declarados**: `operacoesDeclaradas`, `intrabancariasDeclaradas`,
   `usuariosDeclarados`, `cartoes`, `caixasEletronicos`, `participantes` e `contatos`. É o
   que a base não guarda. Escreva **uma linha por chave**, com `origem` em toda linha dos
   três primeiros: a origem diz de onde veio o número e nomeia as partes quando a linha
   soma mais de uma.
4. **`conferidoEm`**: o trimestre a que pertence tudo o que foi escrito à mão.
5. **`ispb`** é opcional. Sem ele, o cabeçalho dos arquivos leva os 8 primeiros caracteres
   do CNPJ.

Um conjunto que não se aplica é **declarado vazio**, com o motivo. Deixá-lo em branco não é
declarar: `rows: []` com um motivo pendente é uma lacuna **obrigatória**, o rascunho sai,
mostra a pendência e não pode ser aprovado. E um conjunto lido de uma tabela com zero linhas
no trimestre recusa a geração, a não ser que o mapeamento o declare vazio, com motivo.

### Como o declarado se junta ao lido da base

Na mesma chave, o lido e o declarado se **somam**, numa linha só. Não escreva no declarado o
que a base já tem. Uma chave que só existe no declarado ganha a própria linha, e o cabeçalho
do arquivo conta as linhas escritas.

No USUREMOT o campo é lido assim: `quantidade` lida, mais `quantidade` declarada, mais
`cotitulares` declarados, para o mesmo canal remoto e tipo de pessoa. Os `cotitulares` que o
CRM conta em `usuarios` **não entram no campo**: são o **teto** dos `cotitulares` declarados
da mesma chave, e a geração recusa quando o declarado passa dele. Chave sem linha lida tem
teto 0. O valor `0` numa linha declarada diz "o canal existe e não teve uso".

### A rotina de cada trimestre

1. Abra o mapeamento. Revise contatos, participantes, cartões, caixas eletrônicos e os
   conjuntos declarados, **inclusive os vazios**.
2. Escreva em `conferidoEm` o trimestre novo. A geração recusa um trimestre diferente, mesmo
   com todos os conjuntos declarados vazios.
3. Gere. Rode o conferidor da Lerian para o formato do Banco Central
   (`tools/bcb6209_conferencia.py`) sobre o `RASCUNHO_BACEN.ZIP` antes de aprovar, e de novo
   sobre o `BACEN.ZIP` antes de enviar. Ele lê o zip, conhece só o manual do Banco Central e
   nunca imprime o CONTATOS. Ele confere a data dos oito cabeçalhos: é **erro** quando os oito
   não trazem a mesma data, e **aviso** quando essa data difere do dia em que o conferidor
   roda (a pessoa escreve em `dataGeracao` a data do envio). Um **erro** impede o envio: não
   envie, corrija e gere de novo. Um **aviso** fica com quem aprova, que decide. Um TRANSOPA
   com quantidade `00000000` pode estar certo ou pode ser erro de escopo do mapeamento:
   confira se as rotas e as fontes cobrem o que a instituição opera.
   _Onde obter o conferidor: esta seção é completada na publicação._
4. Se aparecer o aviso "Já existe uma entrega deste trimestre...", enviar de novo
   **substitui** os dados que o Banco Central já tem. Siga só se é uma retificação.
5. Aprove, baixe e envie o `BACEN.ZIP` pelo STA (código do arquivo ASPB009, M p.5).
6. Guarde a resposta do Banco Central na entrega.

## Contagens que o manual do Banco Central define

- Um estorno de tarifa abate o valor da operação 09 (FAQ 6.5.6, M p.34).
- O 08 vai pelo valor bruto quando os impostos, as taxas e as tarifas da operação se somam
  ao valor tomado. Vai pelo valor líquido quando esses valores ficam retidos na liberação ou
  são cobrados à parte (FAQ 6.4.20, M p.33).
- **Usuário de canal remoto e conta com mais de um titular.** É regra do Banco Central, não
  interpretação nossa: a nota (2) do USUREMOT manda, no caso de conta conjunta, "considerar
  cada titular cadastrado" (M p.8); o texto do campo pede "pelo menos uma operação por
  titular de conta PF" (M p.7 a 9); e o Adendo de 2009 (p.6) segue a mesma linha. Um cliente
  com duas contas conta duas vezes (nota 2, M p.8).
  - O Midaz não sabe qual titular usou o canal. O padrão do Reporter conta **uma pessoa por
    conta usada** no canal.
  - A instituição declara em `usuariosDeclarados.cotitulares`, **por conta usada no canal**,
    os titulares que a movimentaram nele, **menos um** (o um já está contado). Só vale para
    contas que `usuarios` contou na mesma chave.
  - O cotitular de uma conta que só existe numa linha declarada (consulta, SMS, home
    banking, office banking, outra empresa) vai em `quantidade`, com `origem`.
  - Quem só consulta ou só recebe alerta por SMS, e todo usuário de home e de office banking,
    vão em `usuariosDeclarados`.

## Como o Reporter conta (leitura nossa)

Salvo onde o texto cita o manual do Banco Central, estas regras são escolhas da Lerian: do
mapeamento, do contrato e do motor.

- O lado e o valor de uma operação vêm do crédito da perna que a classificação da rota marca
  como `principal`. Há duas exceções: a liberação de empréstimo (TRANSOPA 08) e a cobrança de
  tarifa (OPEINTRA 09).
- Na liberação de empréstimo (08), o lado e o valor vêm dos créditos da transação do
  empréstimo, não de uma perna `principal`. Cada transação conta 1. A regra do bruto e do
  líquido é do Banco Central (FAQ 6.4.20, M p.33). A chave da rota diz qual caso vale: com
  `bruto`, o valor é a soma dos créditos; com `liquido`, é a soma dos créditos menos os
  créditos de papel `retencao`. Só o mapeamento desses dois casos para as chaves e a leitura
  dos créditos são nossos.
- Na cobrança de tarifa (OPEINTRA 09), as pernas são as de papel `tarifa`. Cada cobrança conta
  1 e soma o valor no trimestre dela. Um estorno só subtrai o valor, no trimestre do estorno, e
  a quantidade não muda. O Banco Central manda subtrair o estorno do valor da operação 09 (FAQ
  6.5.6, M p.34). Contar 1 por cobrança para toda tarifa é leitura nossa, por analogia com a
  FAQ 6.5.13 (M p.35), que fixa "uma operação por evento de cobrança" só para os juros do
  crédito rotativo.

A unidade de contagem por código:

- TRANSOPA 01, 02, 04, 06, 08, 09 e 10: uma transação (leitura nossa).
- TRANSOPA 03: cada crédito. A nota (2) do Banco Central diz da transferência especial de
  crédito (TEC) que "o crédito na conta de cada beneficiário é considerado como uma transação"
  (M p.19). Usar essa regra para todo crédito é analogia nossa.
- OPEINTRA 01, 02, 06, 07 e 08: uma transação (leitura nossa).
- OPEINTRA 03, 04 e 05: cada conta creditada (leitura nossa).
- OPEINTRA 09: cada cobrança (leitura nossa).
- OPEINTRA 10: cada conta creditada, lida do ledger (leitura nossa), e cada acréscimo do saldo
  usado do crédito rotativo, declarado (regra do Banco Central, FAQ 6.5.13, M p.35).

Crédito rotativo e juros (OPEINTRA): **os acréscimos do saldo usado do crédito rotativo são
declarados** (operação 10), uma operação por acréscimo (FAQ 6.5.13, M p.35: "contando-se uma
operação a cada acréscimo"). O exemplo do próprio manual (M p.36) se contradiz, e esta
primeira versão segue a FAQ 6.5.13. Os
**juros** (operação 09) vêm do Midaz quando ele os debita da conta do cliente, e vão em
`intrabancariasDeclaradas` só quando o ledger não os registra. É um ou outro, nunca os dois:
o template soma o lido e o declarado da mesma chave, e o juro entraria duas vezes.

## Classificar as rotas

O mapeamento de referência é o mesmo para todo cliente e não nomeia rotas. A instituição
classifica as suas rotas no Midaz, na metadata de cada rota. O mapeamento lê essa
classificação. Este texto é a leitura nossa do que o Banco Central pede, aplicada às rotas.

### As chaves

| Onde | Chave | Valores |
|---|---|---|
| rota de transação | `cadoc6209Produto` | `01`, `02`, `03`, `04`, `06`, `09`, `10` ou `fora` |
| rota de transação | `cadoc6209Operacao` | `01` a `08`, `10` ou `fora` |
| rota de transação | `cadoc6209Emprestimo` | `bruto`, `liquido` ou `fora` |
| rota de operação | `cadoc6209Papel` | `principal`, `tarifa`, `retencao` ou `fora` |

1. Toda rota de transação usada no trimestre leva as três chaves. Toda rota de operação que
   uma perna do trimestre usa leva o papel.
2. O valor é texto, com o zero à esquerda: escreva `"03"`, nunca `3`. O valor `"9"` recusa.
3. Uma rota usada sem a chave, ou com um valor que a referência não conhece, recusa a
   geração (RPT-0285). A mensagem não nomeia a rota.
4. Antes de toda geração, abra a prévia de `rotas_do_trimestre` (rotas de transação, com
   título e quantidade) e a de `rotas_de_operacao_do_trimestre` (rotas de operação de cada
   rota de transação). Nenhum conjunto lê essas duas consultas: elas servem para ver. Classifique
   no Midaz toda rota que aparece sem chave. O console edita as duas metadatas.
5. Os produtos 05 e 07 não têm rota: a instituição os declara. O produto 08 vem da chave
   `cadoc6209Emprestimo`, e não de `cadoc6209Produto`.
6. A rota que não conta em nenhum arquivo leva `fora` nas três chaves.

### O papel de cada perna

- `principal`: a perna de crédito que conta. O lado e o valor do produto e da operação vêm
  do crédito dela. A unidade de contagem de cada código está em "Como o Reporter conta".
- `tarifa`: a perna de crédito de uma tarifa. Ela vai só à OPEINTRA 09 e fica fora do valor
  do produto.
- `retencao`: o valor retido na liberação de um empréstimo. A parte do empréstimo, adiante,
  explica o uso.
- `fora`: a perna não conta em lugar nenhum. É o caso do débito do cliente, da conta externa,
  do imposto e da ponte entre ledgers.

A rota de operação de ponte entre ledgers (a da rota de transação que tem a entrada
`crossLedger` em `accountingEntries`) leva sempre `fora`. Marcada `principal`, a perna de
ponte da parte de origem contaria um crédito a mais no TRANSOPA 03 e uma conta creditada a
mais na OPEINTRA 10, sem recusa.

### A tabela de classificação

Esta é uma sugestão por fluxo, escolha da Lerian para a instituição que começa. As colunas
são o produto do TRANSOPA e a operação do OPEINTRA. Quando o fluxo tem produto, a perna de
crédito é `principal`, e as outras pernas são `fora`, menos a tarifa.

| Fluxo | `cadoc6209Produto` | `cadoc6209Operacao` |
|---|---|---|
| Pix enviado | `09` | `fora` |
| Pix entre clientes da instituição | `09` | `fora` |
| Saque via Pix | `10` | `fora` |
| Pix recebido | `fora` | `fora` |
| Pix de participante indireto | `fora` | `fora` |
| Devolução de Pix recebida | `fora` | `fora` |
| Devolução de Pix enviada | `fora` (opção em "Canal") | `fora` |
| TED enviada | `03` | `fora` |
| TED recebida | `fora` | `fora` |
| TED recebida de volta (devolução) | `fora` | `fora` |
| Transferência entre clientes | `03` | `03` |
| Folha de pagamento | `03` | `05` |
| `BOLETO_IN` (liquidação recebida) | `fora` | `fora` |
| `PAYMENT_OUT` (boleto pago) | `04` | `fora` |
| `DARF_OUT` (tributo pago) | `04` | `06` |
| Saque em espécie | `01` | `fora` |
| Depósito em espécie | `02` | `fora` |
| Aplicação a pedido do cliente | `06` | `fora` |
| Resgate a pedido do cliente | `06` | `10` |
| Aplicação automática | `fora` | `fora` |
| Débito automático | `fora` | `08` |
| Tarifa (a perna de tarifa é `tarifa`) | `fora` | `fora` |

Em toda linha, `cadoc6209Emprestimo` é `fora`. O empréstimo tem regra própria: a parte do
empréstimo vem a seguir.

Como ler a tabela:

- **Pix.** O produto 09 é o da "instituição pagadora (debitada)", "tanto interbancárias
  quanto intrabancárias" (M p.18). Por isso o Pix enviado conta, o Pix recebido não conta, e
  o Pix entre dois clientes da instituição conta uma vez. O manual não conta as operações dos
  participantes indiretos (M p.18 e p.19): dê a essas rotas `fora`. Ler "pagadora" como
  "só o Pix enviado" é leitura nossa. O OPEINTRA 03 não recebe o Pix (M p.21).
- **Devolução de Pix.** O Pix original continua contado. A devolução que a instituição envia
  é uma opção do mapeamento, descrita em "Canal", e o padrão é `fora`.
- **TED.** A TED enviada vai ao 03. A recebida não é uma ordem da instituição: `fora`. A
  devolução que o trilho lança pela rota de envio conta como 03 se nada a separa. O número
  sai maior, e o declarado não o subtrai. Onde o trilho permite uma rota própria para a
  devolução, use-a com `fora`.
- **Boleto e tributo.** O TRANSOPA 04 sai certo com uma rota para o boleto próprio, o de
  outro banco e a concessionária. As operações 02, 06 e 07 do OPEINTRA só se separam com
  rotas separadas. Quando o provedor é o cobrador, elas ficam vazias, e isso está certo
  (leitura nossa). Na `BOLETO_IN`, o cliente recebe e não faz a operação: `fora` é leitura
  nossa. Um tributo que sai pela mensageria do SPB leva `fora` nas duas chaves.
- **Aplicação automática.** O produto 06 conta só as operações "realizadas ou solicitadas
  pelos clientes da instituição, excluindo-se as operações automatizadas" (FAQ 6.4.19,
  M p.33). Por isso a aplicação automática é `fora`, e a feita a pedido do cliente é `06`.
- **Débito automático e rotinas.** O débito automático e as rotinas automáticas, como o envio
  de extrato, não entram no TRANSOPA (FAQ 6.4.13, M p.32). O débito automático vai só à
  OPEINTRA 08.
- **Operação feita por empregado.** Uma operação que um empregado faz a pedido do cliente
  conta no TRANSOPA, no canal "Outros" (99) (FAQ 6.4.14, M p.32). A rota não muda.
- **Folha.** Cada crédito conta (por analogia com a nota (2) da M p.19, que trata da TEC).

### Pix BTG: o que a rota precisa ter

O Pix conta no 09 só do lado pagador, e a classificação é por rota. Esta é uma pré-condição
desta referência (leitura nossa, do código do plugin), não uma regra do Banco Central.

O plugin Pix BTG, sem as configurações `MIDAZ_CASHOUT_REFUND_*` e `MIDAZ_CASHIN_RELEASE_*`,
lança na rota do Pix enviado a devolução que a instituição envia, o bloqueio cautelar já
efetivado e o débito da liberação. Com a rota igual à do Pix enviado, o 09 conta essas linhas
como Pix enviado.

A pré-condição é esta: a devolução e a liberação têm rotas de transação distintas da rota
do Pix enviado, e cada uma leva `fora`. A instituição que não tem essas rotas usa os
blocos `devolucao-pix-btg-*` da seção "Canal".

### Os caminhos da tarifa no Midaz v4.7.0

A OPEINTRA 09 só vê a perna de papel `tarifa`. Por isso toda perna de tarifa precisa de uma
rota de operação. Isto é a leitura nossa do código do Midaz v4.7.0. A tarifa chega ao
razão por três caminhos.

1. **Pacote de tarifa.** Cada tarifa do pacote tem `routeFrom` e `routeTo`. A perna de
   crédito da tarifa usa `routeTo`. Sem `routeTo`, essa perna fica sem rota, e a geração
   recusa. Preencha `routeTo` em todo pacote, e classifique essa rota de operação como
   `tarifa`. A perna de débito usa `routeFrom`, ou herda a rota da perna do pagador.
2. **Tarifa do plano de contas.** Com `validateRoutes` ligado, a tarifa leva
   `accounting.transactionRoute` e as duas rotas de operação. Sem ele, só a tarifa com o bloco
   `accounting` roteia as pernas. A tarifa sem o bloco deixa a perna de crédito sem rota.
3. **Cobrança.** A cobrança de manutenção e a tarifa avulsa só levam rota com `validateRoutes`
   ligado. Sem ele, a transação e as pernas ficam sem rota, mesmo com o bloco `accounting`.

Num ledger sem `validateRoutes`, a cobrança de manutenção e a tarifa avulsa do plano de
contas lançam sem rota, e `lancamentos_sem_rota` recusa o trimestre. A referência não abre
exceção para elas: ela supõe o Midaz configurado para o documento, com rota em toda perna.
O cliente nesse caso sai pela variante de tabela (veja "Retificação").

Ligar `validateRoutes` serve a um trimestre seguinte, antes do primeiro lançamento dele. Com
ele ligado, o Midaz recusa a transação sem rota. Por isso, antes de ligar:

1. Toda tarifa do plano de contas leva `accounting.transactionRoute`. Sem ela, o Midaz recusa
   a transação (`ErrFeeRouteRequired`, código 0547).
2. Todo pacote de cobrança leva `transactionRoute`. Sem ele, o Midaz recusa a cobrança de
   manutenção (0547).
3. Toda conta do Lender já tem a sua rota de operação, a do código COSIF. Sem ela, o Midaz
   recusa o lançamento do Lender.

### A leitura `lancamentos_de_tarifa`

A consulta `lancamentos_de_tarifa` lê as pernas de tarifa do trimestre. Ela lê também as
pernas `FEE_SETTLEMENT` (a quitação da dívida de tarifa) e `FEE_REFUND` (a devolução). Ela não
tem a anti-junção do estorno: uma tarifa de uma transação desfeita continua na leitura, e a
devolução só subtrai o valor no trimestre dela.

As colunas são `mes`, `route_id`, `type`, `direction`, `linhas` e `valor`. Elas não mudam.
Quem copia a consulta para a prévia da instituição pode contar com esses nomes.

_Esta seção é completada com o mapeamento de referência._

## Canal

O Midaz não guarda por qual canal a operação entrou. O mapeamento diz de onde o canal vem:
a coluna `sub_type` ou `scheme` da transação, a metadata que a instituição preenche, ou a
própria rota (só se as rotas forem separadas por canal). Um valor fixo serve só para a
instituição que tem um canal. O canal remoto dos usuários segue a mesma regra. A tabela de
canais (01 a 08 e 99) está no contrato.

O acesso ATM depende do canal: é 04 fora do caixa eletrônico, e é 01, 02 ou 03 no canal 06.
Quando o canal 06 tem mais de um tipo de acesso, declare essas operações em
`operacoesDeclaradas`.

_Esta seção é completada com o mapeamento de referência._

## Conglomerado

A líder entrega pelo conglomerado. O documento é um só, com a líder como instituição.

- `participantes` tem todas as instituições do conglomerado, a líder primeiro. A geração
  recusa quando a líder não está na lista.
- Para cada outra empresa, escreva **cópias das consultas** com o filtro `organization_id` da
  empresa, ligadas à consulta da líder por `also`. O Reporter avisa quando a cópia não tem
  esse filtro ou quando o filtro é o da líder. Sem o filtro, a consulta traz a organização da
  líder de novo e os números saem **dobrados**.
- O OPEINTRA das outras empresas se declara em `intrabancariasDeclaradas`.
- O TRANSOPA e o USUREMOT das outras empresas se declaram só onde nenhuma fonte adicional os
  lê. Os textos de pendência do mapeamento dizem o mesmo.
- Toda linha de outra empresa nomeia a empresa em `origem`.

_Esta seção é completada com o mapeamento de referência._

## Retificação

Retificar é gerar de novo e reenviar os **oito** arquivos, com a data de hoje em
`dataGeracao` (M p.26). Não existe campo de remessa, e só a geração mais nova do trimestre
pode ser aprovada.

- **Um trimestre:** guarde uma cópia do mapeamento, escreva nele os dados daquele
  trimestre e o trimestre em `conferidoEm`, gere, aprove, e volte à cópia guardada.
- **Muitos trimestres** (a retificação de 2023 a 2026, aceita até 30/07/2027): use uma tabela
  da instituição com a coluna de texto `trimestre`, no formato `AAAA-MM` do último mês do
  trimestre, por exemplo `2027-03`. `1T2027` ou uma data lê zero linhas e recusa. Só
  os três conjuntos `...Declarados` leem essa tabela: `operacoesDeclaradas`,
  `intrabancariasDeclaradas` e `usuariosDeclarados`. Os outros quatro ficam como a
  instituição os mapeou. Os três conjuntos lidos da base são declarados vazios, com motivo (a
  variante de tabela). `conferidoEm` continua escrito à mão em cada geração.
  `usuariosDeclarados.cotitulares` fica vazio nesta variante: todos os cotitulares que
  usaram o canal vão em `quantidade`.
- **Reclassificar uma rota** muda um trimestre já entregue se ele for gerado de novo: compare
  com o arquivo que o Banco Central aceitou antes de enviar.
- **O que o ledger não tem mais não volta.** A retificação lê a base de hoje.

### Quando o Banco Central recusa

Guarde a recusa na entrega, corrija a base ou o mapeamento e gere de novo o mesmo trimestre,
com a data do dia. O trimestre recusado não bloqueia a geração nova.

_Esta seção é completada com o mapeamento de referência._

## O que se corrige no rascunho

Corrigem-se `quantidade`, `valor`, `cotitulares` (o de `usuariosDeclarados`),
`quantidadeCartoes`, `nome`, `cargo`, `telefone`, `email`, `origem`, `ispb` e `conferidoEm`.
O resto (chaves de grão, linhas novas) só muda no mapeamento, com uma nova geração.

Há uma regra que o Reporter **não aplica**. O motor aceita corrigir também o `cotitulares` de
`usuarios`, que é o teto do CRM, e uma correção que sobe o teto desliga em silêncio a
conferência do template. Por isso, quem aprova lê a trilha de correções (`corrections`) do
rascunho, e **uma correção em `usuarios.*.cotitulares` impede a aprovação** até a explicação
ser registrada junto com a aprovação.

## O que o Reporter confere, e o que não confere

**Regras do contrato** (o texto que a pessoa vê): fora do canal 06, o acesso ATM é 04, e no
canal 06 é 01, 02 ou 03; uma linha por canal, produto e acesso ATM, por operação
intrabancária, por canal remoto e tipo de pessoa, por função e bandeira, por função,
localização, compartilhamento e UF; home banking é só de pessoa física e office banking é só
de pessoa jurídica; na função S (saque) a bandeira é 00, e na função E (e-money) é 01, 02,
03, 04 ou 99; cada instituição do conglomerado aparece uma vez; os contatos têm uma linha D,
T1, T2 e I. O aviso "Já existe uma entrega deste trimestre..." não impede a geração.

**As nove recusas do template**, que param a geração:

1. dado escrito à mão de outro trimestre (`conferidoEm` diferente da data-base);
2. cotitulares declarados de uma chave acima do teto do CRM para a mesma chave (sem linha em
   `usuarios`, o teto é 0); a mensagem diz a chave;
3. produto 07 com valor diferente de zero;
4. linha I de contatos com nome, cargo ou telefone;
5. linhas D, T1 e T2 sem nome ou telefone;
6. linhas T1 e T2 sem cargo;
7. linha D com cargo preenchido (o arquivo já leva Diretor de SPB);
8. líder fora de `participantes`;
9. soma do lido com o declarado acima da largura do campo no arquivo.

**O que o Reporter não confere** (`knownGaps` do contrato):

- o canal fica fora do ledger: o rascunho não é aprovado até o mapeamento dizer de onde o
  canal sai. O acesso ATM depende do canal: 04 fora do caixa eletrônico; 01, 02 ou 03 no
  canal 06; se o canal 06 tem mais de um tipo de acesso, declare essas operações em
  `operacoesDeclaradas`;
- consultas de saldo e extrato (05), outras operações não financeiras (07), tentativas e
  tipos de boleto, os acréscimos do saldo usado do crédito rotativo (uma operação por
  acréscimo, FAQ 6.5.13, M p.35) e uso do limite não são lançamentos do ledger, e a
  instituição os declara;
- os cotitulares que usaram o canal não estão no ledger: a instituição os declara, e o total
  por chave não passa da contagem do CRM;
- quem só consulta, quem só recebe alerta por SMS (FAQ 5.2.1, M p.30), o tomador sem uso do
  canal e o usuário de home e office banking não aparecem no ledger, e a instituição os
  declara em `usuariosDeclarados`;
- se o estorno de tarifas passa das tarifas cobradas, o valor da operação 09 fica negativo e
  a geração é recusada, porque o leiaute não tem sinal e o manual não diz o que fazer;
- as validações de conteúdo do Banco Central só aparecem no arquivo de resposta do STA, e a
  entrega só conta quando ele volta **sem inconsistência**.

## Implantação

_Esta seção é completada com o mapeamento de referência._

## Volume

_Esta seção é completada com a medição de volume._

## Versões

Este contrato não declara versão mínima do Reporter. Um Reporter anterior **recusa o contrato
inteiro** ao assinar (RPT-0137), porque `archive` é uma chave que ele não conhece. As versões
mínimas vêm pela capacidade:

- o Reporter que traz `filing.archive` (vários arquivos num zip), as medidas `count` e
  `countDistinct` e o período `quarter`;
- o console que baixa todo relatório como os bytes guardados e abre um zip;
- o Midaz com a migração 000062 (`partition_archive_unit`) na hora da geração.

Com uma pasta montada (`REGULATORY_CATALOG_DIR`), o manager carrega todos os contratos ao
subir e **não sobe** se um deles falha. Por isso o Reporter se atualiza **antes** de montar
uma versão do catálogo com o 6209.

Adotar uma versão nova do documento mantém o mapeamento em vigor. Recomeçar pela referência
mantém contatos, linhas escritas à mão, ISPB e `conferidoEm`, e **apaga a ligação do canal, a
lista de rotas e os conjuntos declarados vazios**: eles voltam como pendência.

_Esta seção é completada com o mapeamento de referência._

## Fonte primária

- `schema/6209-manual-v2.0.8.pdf`: manual do Banco Central, versão 2.0.8, de 16/12/2026.
- `schema/normas/IN-BCB-335-2022.md` e `schema/normas/IN-BCB-793-2026.md`: transcrição das
  duas normas.
- A página de leiautes do Banco Central:
  `https://www.bcb.gov.br/estabilidadefinanceira/leiautedocumentoscrd`.

A pasta `schema/` é material de curadoria e **não entra** no pacote da versão publicada. O
manual, este arquivo, entra.
