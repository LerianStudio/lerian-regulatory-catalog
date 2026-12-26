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
- **Datas de transição** (IN BCB 793/2026, art. 3): "O prazo de adequação das informações é
  fixado em 1o de abril de 2027 para recebimento dos dados do 1º trimestre de 2027 e, para os
  dados dos trimestres anteriores, a instituição terá até o dia 30 de julho de 2027 para
  retificação desde o 1o trimestre de 2023." A IN 793 entra em vigor em 04/01/2027 (art. 4).
  O Banco Central não diz se essa retificação é obrigatória, nem que tabela vale para os
  trimestres de 2023 a 2026 (o Informe Arranjos de Pagamento 1/2026 só repete as datas). Antes
  do 1T2027, confirme com o Decem se a instituição precisa retificar e com que canal (leitura
  nossa: sem a resposta, o prazo passa sem ação). Anote a decisão e o envio até 16/07/2027.
- **Entregue é com o retorno limpo.** O dado só conta como entregue depois que o arquivo
  ASPB009 de resposta indica ausência de inconsistência (M p.26, item 8). Se a data-base do
  `DATABASE.TXT` não está atualizada e coerente com os demais arquivos, a instituição continua
  inadimplente nessa data-base (M p.24). A Lei 13.506/2017 trata como infração deixar de
  fornecer ao Banco Central dados cuja remessa a norma impõe, ou fornecê-los incorretos ou fora
  do prazo (art. 3º, IV e V), e lista as penalidades no art. 5º; o manual do 6209 não diz qual
  delas cabe (leitura nossa).
- **Aprovar não envia.** Aprovar o trimestre no Reporter não manda nada ao Banco Central. O
  envio é pelo STA, fora do Reporter: quem envia carrega o `BACEN.ZIP` no STA, como arquivo
  ASPB009. Depois da aprovação o console mostra o trimestre como aprovado, e isso não quer dizer
  enviado. O trimestre está entregue só quando o arquivo de resposta do Banco Central, no STA,
  volta sem erro. Quem envia confere esse arquivo de resposta até o prazo do trimestre
  (30/04/2027 no 1T2027) e guarda o arquivo de resposta com a aprovação. Depois, na ação
  `Registrar o resultado do regulador` do trimestre aprovado, registre "aceito" com o protocolo
  do STA como recibo, ou "recusado". Essa ação vale para cada entrega e não usa id de evento;
  ela exige a permissão de aprovação regulatória e uma pessoa, não um token de aplicação. O
  prazo trimestral não lê o resultado registrado e mostra o trimestre como aprovado a partir da
  aprovação, por isso a conferência do arquivo de resposta no STA é o único controle do prazo.
- **O CRD pode recusar uma data-base quando a anterior não chegou.** O manual do CRD traz o
  código VCRD4002, "O documento não pode ser recebido pois não houve recebimento do documento
  da data-base anterior". O manual do 6209 não o lista, e não sabemos se ele vale para o 6209
  (leitura nossa). Antes de 16/04/2027, confira no CRD (Documentos, Processamento, tipo
  "Esperados") que o 4T2026 está aceito: se ele não estiver, o 1T2027 pode ser recusado.
- **O 1T2027 leva janeiro, fevereiro e março** (a IN 335, art. 2, parágrafo único, pede as
  informações "consolidadas por trimestre civil", e o USUREMOT conta o uso "no trimestre de
  referência", M p.7). O Reporter lê só o razão: se a operação de um mês não está no
  Midaz, o arquivo sai sem ela, e nada recusa nem avisa. Antes de gerar, faça esta conferência:
  1. Pergunte: "desde que dia toda operação da instituição, e a do Lender, está no Midaz?" e
     guarde a resposta. Uma transação de migração com data passada não prova janeiro.
  2. No começo de fevereiro, com janeiro fechado, copie para a prévia a leitura de tabela que
     traz a rota de transação e o mês: `lancamentos`, ou `lancamentos_por_transacao` quando o
     bloco do canal ou da devolução faz de `lancamentos` uma composição (o cabeçalho do bloco
     diz). Agrupe por [mes, rotaTransacao], com `dataBase` 2027-02. Abra-a rota por rota
     enquanto a resposta disser que há mais. A rota de operação (`route_id`) não serve: vários
     produtos a dividem, e o produto fica na rota de transação.
  3. Para cada rota de transação, a do Lender inclusive, que tenha perna em fevereiro e
     nenhuma em janeiro, pergunte se o produto dela operou em janeiro fora do Midaz.
  4. Se operou, o trimestre inteiro sai pela variante de tabela (seção "Retificação"), porque
     o USUREMOT não se divide por mês. Monte a variante então: ela pede a tabela, a marca de
     escopo compartilhado e uma entrega real antes da geração de 30/04/2027.
  5. Se o produto só começou em fevereiro, o arquivo está certo. Se a instituição só começou
     a operar nessa data, o arquivo está certo.
- **Lembrete:** a recomendação é o vencimento no **dia 25** dos meses 1, 4, 7 e 10, com um
  aviso antes. O lembrete do Reporter não passa para o dia útil: o dia 25 é uma margem
  nossa, não uma data do Banco Central.
- O Reporter recusa um trimestre que ainda não fechou e um trimestre com mais de 60 meses.

## O que você preenche no mapeamento

Nada aqui tem valor padrão, fora as opções do fim da lista. O que falta aparece no rascunho e
impede a aprovação.

1. **O canal e o acesso ATM.** O Midaz não guarda por onde a operação entrou. Veja a seção
   "Canal".
2. **As rotas.** A instituição classifica as rotas no Midaz: três chaves em cada rota de
   transação e o papel em cada rota de operação. Na classificação, o mapeamento de referência
   não nomeia rotas. Só o cliente que escolhe o canal por rota (`canal-rota`) ou a reversão
   por rota do Pix recebido (`devolucao-pix-revert-conta`) escreve ids de rota no
   mapeamento. Veja "Classificar as rotas".
3. **Os tipos de conta.** A instituição lista em `contas_ativas` cada tipo de conta do ledger
   como `cliente` ou `fora`. Isto não é uma lacuna do rascunho: sem a lista, a geração recusa
   (seção "Implantação").
4. **Os sete conjuntos declarados**: `operacoesDeclaradas`, `intrabancariasDeclaradas`,
   `usuariosDeclarados`, `cartoes`, `caixasEletronicos`, `participantes` e `contatos`. É o
   que a base não guarda. Escreva **uma linha por chave**, com `origem` em toda linha dos
   três primeiros: a origem diz de onde veio o número e nomeia as partes quando a linha
   soma mais de uma.
5. **`conferidoEm`**: o trimestre a que pertence tudo o que foi escrito à mão.
6. **`ispb`** é opcional. Sem ele, o cabeçalho dos arquivos leva os 8 primeiros caracteres
   do CNPJ. O identificador é o da própria instituição autorizada, nunca o do liquidante nem
   o de outra empresa do grupo (M p.28, VCRD3001, causa 5).
7. **As opções**, com valor padrão: a devolução de Pix enviada (a referência a classifica pela
   rota: a que sai pela rota do Pix enviado conta no 09, até a instituição dar rota própria ou
   bloco), o critério da mesma titularidade (padrão: o mesmo conjunto de titulares) e o canal
   do 03 (padrão: o canal da contratação). Trocar uma opção é gravar o bloco dela (seções
   "Canal" e "Mesma titularidade").

Um conjunto que não se aplica é **declarado vazio**, com o motivo. Deixá-lo em branco não é
declarar: `rows: []` com um motivo pendente é uma lacuna **obrigatória**, o rascunho sai,
mostra a pendência e não pode ser aprovado. Um conjunto declarado que o mapeamento lê de uma
tabela (a variante de tabela) e que fica com zero linhas no trimestre recusa a geração
(RPT-0195), a não ser que o mapeamento o declare vazio, com motivo. Os conjuntos que o mapeamento
lê do razão (`operacoes`, `intrabancarias` e `usuarios`) sem movimento no trimestre dão um
arquivo só com o cabeçalho e a quantidade de registros em zeros: é a regra do USUREMOT (M p.8,
nota 1) e da OPEINTRA (M p.20, nota 1). O TRANSOPA não traz essa nota, e dar o mesmo arquivo a
ele é leitura nossa.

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
   conjuntos declarados, **inclusive os vazios**. Para os cartões e os caixas, siga as
   seções "ESTATCRT: o que se conta" e "Caixas eletrônicos (ESTATATM)", abaixo.
2. Escreva em `conferidoEm` o trimestre novo. A geração recusa um trimestre diferente, mesmo
   com todos os conjuntos declarados vazios.
3. Gere. Rode o conferidor da Lerian para o formato do Banco Central
   (`tools/bcb6209_conferencia.py`) sobre o `RASCUNHO_BACEN.ZIP` antes de aprovar, e de novo
   sobre o `BACEN.ZIP` antes de enviar. Passe sempre o trimestre, o identificador e o
   conglomerado: `--trimestre AAAA-MM`, `--identificador <ISPB ou raiz do CNPJ>` e
   `--lider SIM` ou `--lider NÃO`. O identificador é o da própria instituição autorizada,
   nunca o do liquidante nem o de outra empresa do grupo (M p.28, VCRD3001, causa 5). Ele lê o
   zip, conhece só o manual do Banco Central e nunca imprime o CONTATOS. Ele confere a data dos
   oito cabeçalhos: é **erro** quando os oito
   não trazem a mesma data, e **aviso** quando essa data difere do dia em que o conferidor
   roda (a pessoa escreve em `dataGeracao` a data do envio). Um **erro** impede o envio: não
   envie, corrija e gere de novo. Um **aviso** fica com quem aprova, que decide. Um TRANSOPA
   com quantidade `00000000` pode estar certo ou pode ser erro de escopo do mapeamento:
   confira se as rotas e as fontes cobrem o que a instituição opera.
   _Onde obter o conferidor: esta seção é completada na publicação._
4. Se aparecer o aviso "Já existe uma entrega deste trimestre...", enviar de novo
   **substitui** os dados que o Banco Central já tem. Siga só se é uma retificação.
5. Aprove, baixe e envie o `BACEN.ZIP` pelo STA (código do arquivo ASPB009, M p.5).
6. Confira no STA o arquivo de resposta do Banco Central até o prazo do trimestre
   (30/04/2027 no 1T2027): o trimestre está entregue só
   se ele volta sem erro. Guarde o arquivo de resposta com a aprovação. Em seguida registre o
   resultado no trimestre aprovado, na ação `Registrar o resultado do regulador`: "aceito" com o
   protocolo do STA como recibo, ou "recusado" (seção "Quem entrega e quando").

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
  - `cotitulares` só conta PF. Uma conta PJ conta uma vez, qualquer que seja o número de
    usuários com acesso (nota 3, M p.8; nota 7, M p.9; FAQ 5.2.2, M p.30). A geração recusa
    `cotitulares` maior que zero numa chave PJ.
  - O cotitular de uma conta PF que só existe numa linha declarada (consulta, SMS, home
    banking, outra empresa) vai em `quantidade`, com `origem`.
  - Vão em `usuariosDeclarados` só os usuários que a base não mostra: quem só fez no canal
    operação que o razão não grava (consulta de saldo ou extrato, ou operação não financeira,
    produto 07) e quem só recebe alerta por SMS. Basta uma operação no canal (FAQ 5.2.2,
    M p.30). A tentativa recusada não entra.
  - O usuário de home banking (PF) e a conta PJ de office banking vão em `usuariosDeclarados`
    só quando a base não os mostra, por exemplo quando o mapeamento não lê esse canal. O que a
    base já lê vai em `usuarios.quantidade`, e declarar de novo conta duas vezes. Em office
    banking declare só a conta que a base não mostra, uma por conta.

### ESTATCRT: o que se conta

O Midaz não guarda o cartão, a função nem a bandeira. O conjunto `cartoes` é só declarado: a
instituição o escreve a partir do sistema de cartões, por função e bandeira, com três números
por linha (M p.10 e p.11).

- **`quantidadeCartoes`: o estoque no último dia do trimestre.** Entram os cartões com função
  saque ou e-money (M p.10). O cartão de crédito que só saca sobre o limite de crédito não
  entra (M p.10, nota 2). O cartão de benefício entra só se tem a função saque (FAQ 5.1.8,
  M p.29).
- **Quais cartões do estoque.** O manual não fala do cartão cancelado. Leitura nossa, a
  partir do manual do 6308, do mesmo departamento: emitidos, ativados ou não, sem os
  cancelados.
- **`quantidade` e `valor` da função S (saque).** Só os saques de numerário em guichê de
  caixa e em ATM no país, com cartão emitido pela instituição, pelo valor total (M p.11).
  O saque com cartão em guichê conta com ou sem entrega de numerário (M p.11).
  - Conta o saque em rede de terceiros (FAQ 5.1.7).
  - Não contam os saques das redes Cirrus e Plus (FAQ 5.1.3), o saque sobre limite de
    crédito (FAQ 5.1.1) e o saque de cartão de outra instituição na rede própria
    (FAQ 5.1.6). A compra no débito também não entra.
- **`quantidade` e `valor` da função E (e-money).** As compras no país, presenciais ou
  online, e os saques com esse cartão. Não entra a carga do cartão (M p.11).
- **Bandeira.** Na função S é sempre `00` (FAQ 5.1.4). Na função E é Visa, Mastercard,
  Própria, Elo ou Outras (FAQ 5.1.5).
- **Conglomerado.** Os cartões são os emitidos pela instituição ou pelos participantes do
  conglomerado (M p.9). Some, por função e bandeira, os de todas as empresas listadas em
  `participantes`: a regra de chave única recusa duas linhas da mesma chave.

**O cartão pré-pago de conta de pagamento (leitura nossa).** O texto do Banco Central tem duas
frases que se tocam. A função S inclui os cartões que sacam em "conta corrente/pagamento"
(M p.10). A função E é o cartão com chip que guarda valor no próprio cartão, o moedeiro
eletrônico (M p.10). Um cartão pré-pago de conta de pagamento cabe em S quando saca na conta,
em E quando guarda valor no chip, ou nas duas. O leiaute conta por função, e o manual não diz
que um cartão entra só numa. O texto pende para S. Por isso o contrato não escolhe por você:
classifique pelo que o cartão faz. O Banco Central não tem regra a mais sobre esse cartão; se
ele publicar uma, ela vale sobre esta leitura.

### Caixas eletrônicos (ESTATATM)

O conjunto `caixasEletronicos` também é só declarado. Ele é a posição do último dia do
trimestre dos terminais de autoatendimento (M p.11). A soma por função dá o total de ATM da
instituição ou do conglomerado (M p.11; FAQ 6.3.1, M p.30).

- **Entram** os caixas próprios e os de terceiros contratados em outsourcing (M p.11).
- **Não entram** os terminais abertos de terceiros, ainda que os clientes da instituição os
  usem: o exemplo do Banco Central é a Rede 24h (FAQ 6.3.4, M p.30). Não entram os caixas da
  Saque e Pague e da TecBan, que já declaram as suas quantidades (M p.12, nota 3). Não entra o
  caixa instalado por pouco tempo em evento público (FAQ 6.3.3).
- **Um caixa tem um só código de função.** Cada função diz "não permitindo" as outras (M p.12
  e p.13): o caixa que saca e recebe depósito é o 05, e não um 01 mais um 02. Conte cada caixa
  uma vez, no código da combinação.
- **Caixa aberto e compartilhado.** O terminal que tem ao mesmo tempo o acesso aberto (02) e
  o compartilhado (03) vai só como 02 (FAQ 6.3.2).
- **Sem rede de caixas**, deixe o conjunto vazio e declarado: o arquivo leva só o cabeçalho
  (M p.11, nota 1).
- **Conglomerado.** Entram os caixas de todas as empresas listadas em `participantes`, somados
  por chave (M p.11; FAQ 6.3.1).

## Como o Reporter conta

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
  a quantidade não muda. O Banco Central manda subtrair o estorno do valor da operação 09
  (FAQ 6.5.6, M p.34). Contar 1 por cobrança para toda tarifa é leitura nossa, por analogia com
  a FAQ 6.5.13 (M p.35), que fixa "uma operação por evento de cobrança" só para os juros do
  crédito rotativo.
- **O que é uma cobrança de tarifa.** Cada cobrança de uma tarifa é um crédito na perna de
  tarifa. Uma tarifa diferida que o cliente paga em partes, ou que o Midaz quita em depósitos
  seguintes, tem um crédito por pagamento: o primeiro pagamento e cada quitação são créditos
  separados. A quitação é escrita (`FEE_SETTLEMENT`) pela transação do depósito e não nomeia
  a tarifa de origem. Por isso o 09 conta cada um como uma cobrança, e uma tarifa paga em duas
  partes soma 2. Contar cada pagamento como uma cobrança é leitura nossa: do código do Midaz
  v4.7.0 vem só o fato de a quitação não nomear a tarifa de origem, e a referência não tem
  outra contagem. Se a instituição usa tarifa diferida, veja na prévia de
  `lancamentos_de_tarifa` quantas cobranças ela gera. A contagem por pagamento não serve quando a
  instituição conta cada tarifa diferida como uma cobrança só, qualquer que seja o número de
  pagamentos. Nesse caso leve a dúvida ao Banco Central e entregue a contagem deste manual até a
  resposta.
- **Uma cobrança com duas pernas de tarifa.** Cada perna de tarifa a crédito conta 1, mesmo quando
  as duas pertencem ao mesmo evento. Uma parcela com os juros e a tarifa na mesma transação, ou um
  pacote com duas tarifas, conta 2. O Banco Central conta "uma operação por evento de cobrança"
  (FAQ 6.5.13, M p.35), e o evento pode ser um só. Aqui uma transação é um evento de cobrança
  (leitura nossa). A tarifa diferida segue a leitura logo acima: cada pagamento
  (`FEE_SETTLEMENT`) conta uma cobrança, mesmo que um depósito pague várias na mesma
  transação. A prévia de `lancamentos_de_tarifa` não mostra
  a transação, então a contagem por transação vem de uma cópia dela na prévia, com outro
  nome. A consulta de referência e as colunas dela não mudam. Na cópia, filtre `route_id` aos ids
  das rotas `tarifa` da instituição (constantes) e `direction` a crédito. Agrupe por `mes` e
  `type`, com `linhas` (contagem de `id`) e
  `{as: cobrancas, fn: countDistinct, of: transaction_id}`.
  Se uma leitura passar dos 10 segundos (seção "A prévia"), abra um mês por vez. A quantidade da
  09 por transação é a soma de `cobrancas` nas linhas de `type` igual a `CREDIT` com a soma de
  `linhas` nas de outro `type` (cada pagamento de tarifa diferida conta um): quem aprova a escreve
  no rascunho quando ela difere da soma de `linhas`. O valor não muda, e as colunas da consulta
  também não (leitura nossa).
- O mês e o trimestre de uma perna seguem o `REPORT_TIMEZONE` do Reporter (padrão
  `America/Sao_Paulo`), que vale para todos os tenants da instalação. Para o 6209 ele deve ser
  `America/Sao_Paulo`, porque o trimestre do Banco Central segue o horário de Brasília (leitura
  nossa): então 31/03 às 23h30 é do primeiro trimestre. Com `UTC`, essa perna iria para o
  segundo, seja qual for o contrato. O fuso do contrato só escreve as datas no arquivo (seção
  "As datas").
- Um valor com mais de duas casas decimais é arredondado para o centavo. É o arredondamento do
  motor, que vale para todo documento.

A unidade de contagem por código:

- TRANSOPA 01, 02, 04, 06, 08, 09 e 10: uma transação (leitura nossa).
- TRANSOPA 08 de um saque sobre o limite de crédito com cartão: cada saque (regra do Banco
  Central, FAQ 6.4.6 e 6.4.7, M p.31).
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
operação a cada acréscimo"). O exemplo do próprio manual (M p.36) se contradiz: ele imprime
24 e 3.860,00, mas soma 5 operações em março (a tabela traz 6) e recomeça do zero no dia 1º de
cada mês. Esta primeira versão segue a FAQ 6.5.13. O Reporter não calcula o rotativo: o Midaz
guarda o saldo usado na chave `overdraft` da conta, e a instituição declara o resultado.

**Método provisório** (leitura nossa, até o Banco Central responder sobre o exemplo da M p.36):

1. Tome o saldo usado no fim de cada dia, na chave `overdraft` da conta.
2. Cada dia com saldo usado acima do dia anterior conta 1 operação e soma a diferença.
3. Compare também o 1º dia do mês e o 1º dia do trimestre com o último dia do período
   anterior. A leitura é contínua: nada recomeça do zero na virada.
4. Some todas as contas e declare a quantidade e o valor na operação 10.

No exemplo da M p.36, a leitura contínua dá 24 e 3.660,00: o saldo de 200,00 do dia 31 de
janeiro e o do dia 1º de fevereiro não são um acréscimo. Duas instituições que leem o exemplo
de outro modo declaram números diferentes para os mesmos fatos: guarde o método escolhido.

Os **juros** (operação 09) vêm do Midaz quando ele os debita da conta do cliente, e vão em
`intrabancariasDeclaradas` só quando o ledger não os registra. É um ou outro, nunca os dois:
o template soma o lido e o declarado da mesma chave, e o juro entraria duas vezes.

### Mesma titularidade

**Regra do Banco Central.** O manual manda informar as transferências entre contas de mesma
titularidade: "devem ser informadas as operações interbancárias e intrabancárias, incluindo as
transferências de fundos entre contas de mesma titularidade e de diferentes titularidades"
(M p.14). Na OPEINTRA 03 o manual manda deixá-las de fora: "Não considerar nesse item ... as
movimentações entre contas de mesma titularidade" (M p.21). A TRANSOPA 03 continua com toda
transferência.

O manual não diz o que é "mesma titularidade" para uma conta conjunta. Os três valores abaixo
são leitura nossa. O Reporter conta a OPEINTRA 03 com um deles. Quem dá a ordem não conta: só
contam os titulares das duas contas.

- **Mesmo conjunto de titulares** (padrão). Duas contas são de mesma titularidade quando têm o
  mesmo titular (`holder_id`) ou, nas contas conjuntas, o mesmo conjunto de titulares do CRM. A
  conta individual de A e a conta conjunta de A e B não têm o mesmo conjunto.
- **Titular comum** (bloco `mesma-titular-comum`). As duas contas são de mesma titularidade quando
  as pessoas das duas contas têm ao menos uma em comum. A pessoa é o documento do CRM.
- **Por sentido** (bloco `mesma-por-sentido`). A transferência é de mesma titularidade quando toda
  pessoa da conta pagadora é pessoa da conta que recebe. Da conta individual de A para a conta
  conjunta de A e B, sim. Da conta conjunta de A e B para a conta individual de A, não. Uma conta
  pagadora sem titular nenhum nunca é de mesma titularidade.

Com o valor padrão, menos transferências contam como mesma titularidade, com uma exceção. Por
isso a OPEINTRA 03 pode sair maior do que com os outros dois valores. Exemplo: a transferência
da conta individual de A para a conta conjunta de A e B sai da OPEINTRA 03 com "titular comum" e
com "por sentido", e fica nela com o padrão. A exceção: os dois blocos leem a pessoa pelo
documento do CRM, e um titular sem cadastro no CRM, ou sem documento, não é pessoa nenhuma. A
transferência entre duas contas individuais desse titular é de mesma titularidade no padrão (o
mesmo `holder_id`), e não nos blocos. Para aplicar um bloco, veja a seção "Canal".

Os dois blocos abaixo trocam a cadeia do padrão. Cada um traz, no comentário, a lista das
consultas que o mapeamento apaga.

**O limite de volume.** O comentário de cada bloco fala do custo das contas todas. É também um
limite. Os dois blocos leem toda conta com titular e todo titular do CRM, e não só os titulares
com mais de uma conta. Uma leitura de tabela que passa do teto de linhas da fonte recusa a
geração com RPT-0161. O teto padrão é 150.000 linhas (`DATASOURCE_DEFAULT_ROW_CEILING`, ou
`rowCeiling` da fonte). Uma instituição com mais contas que o teto sobe o teto da fonte, ou fica
com o padrão.

Quando todo titular tem cadastro e documento no CRM, nenhum dos dois blocos dá uma OPEINTRA 03
maior que a do padrão. Toda transferência que o padrão chama de mesma titularidade (o mesmo
`holder_id` ou o mesmo conjunto de titulares) também é de mesma titularidade nos dois blocos.
A OPEINTRA 03 com um bloco sai igual ou menor. Com titular sem cadastro ou sem documento, o
bloco pode sair maior, pela exceção acima. O comentário de cada bloco diz o mesmo.

```yaml
# bloco mesma-titular-comum
# Critério desta cadeia: o titular comum: as duas contas têm ao menos uma pessoa em comum. Quem é
# titular de uma conta, de um jeito ou de outro, é uma PESSOA, e a pessoa é o documento do CRM: o
# titular do `holder_id` da conta (o cadastro `holders`, lido pela conta) e os cotitulares das
# contas conjuntas (`aliases.related_parties` com `PRIMARY_HOLDER` e vínculo vigente no fim do
# trimestre). Uma conta pagadora sem titular nenhum (sem `holder_id` e sem cotitular no CRM) nunca
# é de mesma titularidade. Entre ledgers, a pagadora vem da transação irmã do grupo, como na
# cadeia do padrão. A conta de cada pessoa se conta numa composição (`contas_por_pessoa`) e o
# filtro está na coluna que ela calculou, porque `having` só roda numa leitura de tabela e a
# pessoa (o documento) não é coluna de tabela do razão. Esta é a nossa leitura: as fontes não
# definem o termo para conta conjunta. Para usar este bloco, apague do mapeamento as consultas que
# ele dispensa: conjuntas, titular_do_destino, conjunta_da_origem, conjunta_do_destino,
# pares_conjuntos, principais_procurados, principais_de_fora, membros_dos_pares, membros_procurados,
# membros_de_fora, pares_conferidos, pares_iguais, creditos_marcados, creditos_com_marcas,
# creditos_pelo_destino; o resto da cadeia do padrão, a OPEINTRA e a abertura dela ficam como
# estão. O custo é o das contas todas: a leitura de contas não tem mais o corte dos titulares com
# mais de uma conta, que só uma leitura de tabela faz, e a pessoa não é coluna dela. Meça no
# volume da instituição.
queries:
  - name: contas_do_titular
    description: As contas com titular cadastrado, para contar as contas de cada pessoa.
    dataSource: midaz_onboarding
    table: account
    filters:
      - {field: holder_id, operator: notNull}
    select: [id, holder_id]
  - name: titulares_cadastrados
    description: O documento de cada titular das contas lidas, pelo cadastro do CRM.
    dataSource: plugin_crm
    table: holders
    filters:
      - {field: _id, operator: in, values: [{query: contas_do_titular, column: holder_id}]}
    select: [_id, document]
  - name: documentos_dos_titulares
    from: titulares_cadastrados
    compute:
      - as: titularDoCadastro
        case: {column: _id, when: {"-": {column: _id}}, otherwise: {column: _id}}
      - as: pessoa
        case: {column: document, when: {"-": {column: document}}, otherwise: {column: document}}
    filters:
      - {field: document, operator: notNull}
    aggregate:
      groupBy: [titularDoCadastro, pessoa]
      measures:
        - {as: cadastros, fn: count, of: pessoa}
  # O titular sem cadastro no CRM, ou sem documento, não é pessoa nenhuma: a conta sai aqui.
  - name: contas_com_documento
    from: contas_do_titular
    join:
      - query: documentos_dos_titulares
        match: {holder_id: titularDoCadastro}
        type: inner
  - name: contas_por_pessoa
    from: contas_com_documento
    aggregate:
      groupBy: [pessoa]
      measures:
        - {as: contas, fn: count, of: id}
  # Critério desta cadeia: o titular comum: as duas contas têm ao menos uma pessoa em comum. A
  # pessoa é o documento do CRM (o titular do `holder_id` e os cotitulares das contas conjuntas).
  # Esta é a nossa leitura: as fontes não definem o termo para conta conjunta. Com todo titular
  # cadastrado no CRM e com documento, a OPEINTRA 03 sai igual ou menor que a do padrão; um titular
  # sem cadastro ou sem documento não é pessoa e pode fazê-la sair maior. A TRANSOPA 03 continua
  # com toda transferência.
  # -------------------------------------------------------- mesma titularidade (sai da OPEINTRA 03)
  - name: titulares_com_varias_contas
    description: As pessoas com mais de uma conta; o filtro está na coluna `contas`, que a
      composição calculou.
    from: contas_por_pessoa
    filters:
      - {field: contas, operator: gt, values: ["1"]}
    aggregate:
      groupBy: [pessoa]
      measures:
        - {as: variasContas, fn: count, of: pessoa}
  - name: pessoas_cotitulares
    description: As pessoas que são cotitulares de alguma conta conjunta.
    from: membros
    compute:
      - as: eCotitular
        case: {column: membro, when: {"-": {constant: "1"}}, otherwise: {constant: "1"}}
    aggregate:
      groupBy: [membro, eCotitular]
      measures:
        - {as: contasConjuntas, fn: count, of: contaConjunta}
  - name: contas_com_marcas_da_pessoa
    from: contas_com_documento
    join:
      - query: titulares_com_varias_contas
        match: {pessoa: pessoa}
      - query: pessoas_cotitulares
        match: {pessoa: membro}
  # Só interessa a pessoa que pode ser comum a duas contas: a que tem mais de uma conta, ou a que
  # é cotitular.
  - name: contas_da_pessoa
    from: contas_com_marcas_da_pessoa
    compute:
      - as: relevante
        case: {column: variasContas, when: {"1": {constant: "1"}}, otherwise: {column: eCotitular}}
  - name: titular_da_conta
    description: A pessoa de cada conta que pode ser comum a duas contas.
    from: contas_da_pessoa
    filters:
      - {field: relevante, operator: notNull}
    aggregate:
      groupBy: [id, pessoa]
      measures:
        - {as: marcas, fn: count, of: relevante}
  # A pessoa da conta pagadora, de toda conta com documento: a pagadora precisa ser vista inteira.
  - name: titular_da_origem
    from: contas_com_documento
    compute:
      - as: contaOrigem
        case: {column: id, when: {"-": {column: id}}, otherwise: {column: id}}
      - as: pessoaOrigem
        case: {column: pessoa, when: {"-": {column: pessoa}}, otherwise: {column: pessoa}}
    aggregate:
      groupBy: [contaOrigem, pessoaOrigem]
      measures:
        - {as: contasOrigem, fn: count, of: contaOrigem}
  # A pessoa de uma conta que recebe, para saber se uma pessoa da pagadora é titular da que recebe.
  - name: titular_origem_no_destino
    from: titular_da_conta
    compute:
      - as: contaNoDestino
        case: {column: id, when: {"-": {column: id}}, otherwise: {column: id}}
      - as: pessoaNoDestino
        case: {column: pessoa, when: {"-": {column: pessoa}}, otherwise: {column: pessoa}}
    aggregate:
      groupBy: [contaNoDestino, pessoaNoDestino]
      measures:
        - {as: igualAoDestino, fn: count, of: contaNoDestino}
  - name: creditos_com_titular
    from: creditos_com_origem
    join:
      - query: titular_da_origem
        match: {origem: contaOrigem}
  # O titular da pagadora entre as pessoas da conta que recebe: é o titular dela ou um cotitular.
  - name: titular_no_destino
    from: creditos_com_titular
    join:
      - query: titular_origem_no_destino
        match: {account_id: contaNoDestino, pessoaOrigem: pessoaNoDestino}
      - query: membros_do_destino
        match: {account_id: contaComMembro, pessoaOrigem: membroDestino}
  - name: titular_achado_no_destino
    from: titular_no_destino
    compute:
      - as: achouTitular
        case: {column: igualAoDestino, when: {"1": {constant: "1"}}, otherwise: {column: achado}}
  # Os cotitulares da pagadora, um por linha, cada um entre as pessoas da conta que recebe.
  - name: creditos_com_membros_da_origem
    from: creditos_com_origem
    join:
      - query: membros_da_origem
        match: {origem: contaDoMembro}
  - name: membros_da_origem_no_destino
    from: creditos_com_membros_da_origem
    join:
      - query: titular_origem_no_destino
        match: {account_id: contaNoDestino, membroOrigem: pessoaNoDestino}
      - query: membros_do_destino
        match: {account_id: contaComMembro, membroOrigem: membroDestino}
  - name: membros_achados_no_destino
    from: membros_da_origem_no_destino
    compute:
      - as: achouMembro
        case: {column: igualAoDestino, when: {"1": {constant: "1"}}, otherwise: {column: achado}}
  # Por crédito: quantos cotitulares a pagadora tem e quantos deles estão entre as pessoas da
  # conta que recebe.
  - name: membros_por_credito
    from: membros_achados_no_destino
    aggregate:
      groupBy: [id, account_id]
      measures:
        - {as: tamanho, fn: count, of: membroOrigem}
        - {as: achados, fn: count, of: achouMembro}
  # Titular comum: basta uma pessoa nas duas contas. Ou o titular da pagadora está entre as pessoas
  # da conta que recebe, ou algum cotitular da pagadora está.
  - name: credito_com_membro_comum
    from: membros_por_credito
    compute:
      - as: membroComum
        case: {column: id, when: {"-": {constant: sim}}, otherwise: {constant: sim}}
    filters:
      - {field: achados, operator: gt, values: ["0"]}
    aggregate:
      groupBy: [id, account_id, membroComum]
      measures:
        - {as: membrosComuns, fn: only, of: achados}
  - name: creditos_com_cruzamento
    from: titular_achado_no_destino
    join:
      - query: credito_com_membro_comum
        match: {id: id, account_id: account_id}
  - name: creditos_com_veredito
    from: creditos_com_cruzamento
    compute:
      - as: mesmaTitularidade
        case: {column: achouTitular, when: {"1": {constant: sim}}, otherwise: {column: membroComum}}
      - as: operacaoDaMesma
        case:
          column: type
          when:
            CREDIT:
              constant: '03'
            OVERDRAFT:
              constant: '03'
          otherwise: refuse
      - as: quantidadeDaMesma
        case:
          column: type
          when:
            CREDIT:
              constant: '-1'
            OVERDRAFT:
              constant: '0'
          otherwise: refuse
      - as: valorDaMesma
        case:
          column: type
          when:
            CREDIT:
              negate: valorDoCredito
            OVERDRAFT:
              negate: valorDoCredito
          otherwise: refuse
```

```yaml
# bloco mesma-por-sentido
# Critério desta cadeia: o sentido da transferência: toda pessoa da conta pagadora é pessoa da
# conta que recebe. Quem é titular de uma conta, de um jeito ou de outro, é uma PESSOA, e a pessoa
# é o documento do CRM: o titular do `holder_id` da conta (o cadastro `holders`, lido pela conta) e
# os cotitulares das contas conjuntas (`aliases.related_parties` com `PRIMARY_HOLDER` e vínculo
# vigente no fim do trimestre). Uma conta pagadora sem titular nenhum (sem `holder_id` e sem
# cotitular no CRM) nunca é de mesma titularidade. Entre ledgers, a pagadora vem da transação
# irmã do grupo, como na cadeia do padrão. A conta de cada pessoa se conta numa composição
# (`contas_por_pessoa`) e o filtro está na coluna que ela calculou, porque `having` só roda numa
# leitura de tabela e a pessoa (o documento) não é coluna de tabela do razão. Esta é a nossa
# leitura: as fontes não definem o termo para conta conjunta. Para usar este bloco, apague do
# mapeamento as consultas que ele dispensa: conjuntas, titular_do_destino, conjunta_da_origem,
# conjunta_do_destino, pares_conjuntos, principais_procurados, principais_de_fora,
# membros_dos_pares, membros_procurados, membros_de_fora, pares_conferidos, pares_iguais,
# creditos_marcados, creditos_com_marcas, creditos_pelo_destino; o resto da cadeia do padrão, a
# OPEINTRA e a abertura dela ficam como estão. O custo é o das contas todas: a leitura de contas
# não tem mais o corte dos titulares com mais de uma conta, que só uma leitura de tabela faz, e a
# pessoa não é coluna dela. Meça no volume da instituição.
queries:
  - name: contas_do_titular
    description: As contas com titular cadastrado, para contar as contas de cada pessoa.
    dataSource: midaz_onboarding
    table: account
    filters:
      - {field: holder_id, operator: notNull}
    select: [id, holder_id]
  - name: titulares_cadastrados
    description: O documento de cada titular das contas lidas, pelo cadastro do CRM.
    dataSource: plugin_crm
    table: holders
    filters:
      - {field: _id, operator: in, values: [{query: contas_do_titular, column: holder_id}]}
    select: [_id, document]
  - name: documentos_dos_titulares
    from: titulares_cadastrados
    compute:
      - as: titularDoCadastro
        case: {column: _id, when: {"-": {column: _id}}, otherwise: {column: _id}}
      - as: pessoa
        case: {column: document, when: {"-": {column: document}}, otherwise: {column: document}}
    filters:
      - {field: document, operator: notNull}
    aggregate:
      groupBy: [titularDoCadastro, pessoa]
      measures:
        - {as: cadastros, fn: count, of: pessoa}
  # O titular sem cadastro no CRM, ou sem documento, não é pessoa nenhuma: a conta sai aqui.
  - name: contas_com_documento
    from: contas_do_titular
    join:
      - query: documentos_dos_titulares
        match: {holder_id: titularDoCadastro}
        type: inner
  - name: contas_por_pessoa
    from: contas_com_documento
    aggregate:
      groupBy: [pessoa]
      measures:
        - {as: contas, fn: count, of: id}
  # Critério desta cadeia: o sentido da transferência: toda pessoa da conta pagadora é pessoa da
  # conta que recebe. A pessoa é o documento do CRM (o titular do `holder_id` e os cotitulares das
  # contas conjuntas). Esta é a nossa leitura: as fontes não definem o termo para conta conjunta.
  # Com todo titular cadastrado no CRM e com documento, a OPEINTRA 03 sai igual ou menor que a do
  # padrão; um titular sem cadastro ou sem documento não é pessoa e pode fazê-la sair maior. A
  # TRANSOPA 03 continua com toda transferência.
  # -------------------------------------------------------- mesma titularidade (sai da OPEINTRA 03)
  - name: titulares_com_varias_contas
    description: As pessoas com mais de uma conta; o filtro está na coluna `contas`, que a
      composição calculou.
    from: contas_por_pessoa
    filters:
      - {field: contas, operator: gt, values: ["1"]}
    aggregate:
      groupBy: [pessoa]
      measures:
        - {as: variasContas, fn: count, of: pessoa}
  - name: pessoas_cotitulares
    description: As pessoas que são cotitulares de alguma conta conjunta.
    from: membros
    compute:
      - as: eCotitular
        case: {column: membro, when: {"-": {constant: "1"}}, otherwise: {constant: "1"}}
    aggregate:
      groupBy: [membro, eCotitular]
      measures:
        - {as: contasConjuntas, fn: count, of: contaConjunta}
  - name: contas_com_marcas_da_pessoa
    from: contas_com_documento
    join:
      - query: titulares_com_varias_contas
        match: {pessoa: pessoa}
      - query: pessoas_cotitulares
        match: {pessoa: membro}
  # Só interessa a pessoa que pode ser comum a duas contas: a que tem mais de uma conta, ou a que
  # é cotitular.
  - name: contas_da_pessoa
    from: contas_com_marcas_da_pessoa
    compute:
      - as: relevante
        case: {column: variasContas, when: {"1": {constant: "1"}}, otherwise: {column: eCotitular}}
  - name: titular_da_conta
    description: A pessoa de cada conta que pode ser comum a duas contas.
    from: contas_da_pessoa
    filters:
      - {field: relevante, operator: notNull}
    aggregate:
      groupBy: [id, pessoa]
      measures:
        - {as: marcas, fn: count, of: relevante}
  # A pessoa da conta pagadora, de toda conta com documento: a pagadora precisa ser vista inteira.
  - name: titular_da_origem
    from: contas_com_documento
    compute:
      - as: contaOrigem
        case: {column: id, when: {"-": {column: id}}, otherwise: {column: id}}
      - as: pessoaOrigem
        case: {column: pessoa, when: {"-": {column: pessoa}}, otherwise: {column: pessoa}}
    aggregate:
      groupBy: [contaOrigem, pessoaOrigem]
      measures:
        - {as: contasOrigem, fn: count, of: contaOrigem}
  # A pessoa de uma conta que recebe, para saber se uma pessoa da pagadora é titular da que recebe.
  - name: titular_origem_no_destino
    from: titular_da_conta
    compute:
      - as: contaNoDestino
        case: {column: id, when: {"-": {column: id}}, otherwise: {column: id}}
      - as: pessoaNoDestino
        case: {column: pessoa, when: {"-": {column: pessoa}}, otherwise: {column: pessoa}}
    aggregate:
      groupBy: [contaNoDestino, pessoaNoDestino]
      measures:
        - {as: igualAoDestino, fn: count, of: contaNoDestino}
  - name: creditos_com_titular
    from: creditos_com_origem
    join:
      - query: titular_da_origem
        match: {origem: contaOrigem}
  # O titular da pagadora entre as pessoas da conta que recebe: é o titular dela ou um cotitular.
  - name: titular_no_destino
    from: creditos_com_titular
    join:
      - query: titular_origem_no_destino
        match: {account_id: contaNoDestino, pessoaOrigem: pessoaNoDestino}
      - query: membros_do_destino
        match: {account_id: contaComMembro, pessoaOrigem: membroDestino}
  - name: titular_achado_no_destino
    from: titular_no_destino
    compute:
      - as: achouTitular
        case: {column: igualAoDestino, when: {"1": {constant: "1"}}, otherwise: {column: achado}}
  # Os cotitulares da pagadora, um por linha, cada um entre as pessoas da conta que recebe.
  - name: creditos_com_membros_da_origem
    from: creditos_com_origem
    join:
      - query: membros_da_origem
        match: {origem: contaDoMembro}
  - name: membros_da_origem_no_destino
    from: creditos_com_membros_da_origem
    join:
      - query: titular_origem_no_destino
        match: {account_id: contaNoDestino, membroOrigem: pessoaNoDestino}
      - query: membros_do_destino
        match: {account_id: contaComMembro, membroOrigem: membroDestino}
  - name: membros_achados_no_destino
    from: membros_da_origem_no_destino
    compute:
      - as: achouMembro
        case: {column: igualAoDestino, when: {"1": {constant: "1"}}, otherwise: {column: achado}}
  # Por crédito: quantos cotitulares a pagadora tem e quantos deles estão entre as pessoas da
  # conta que recebe.
  - name: membros_por_credito
    from: membros_achados_no_destino
    aggregate:
      groupBy: [id, account_id]
      measures:
        - {as: tamanho, fn: count, of: membroOrigem}
        - {as: achados, fn: count, of: achouMembro}
  # Por sentido: toda pessoa da conta pagadora está entre as pessoas da conta que recebe (a conta
  # individual de A para a conjunta de A e B, sim; a conjunta de A e B para a individual de A,
  # não). Cada cotitular da pagadora tem de ser achado (`achados` igual a `tamanho`, duas contagens
  # da mesma composição), e o titular dela também. A pagadora sem pessoa nenhuma não passa: zero
  # achados de zero não é subconjunto.
  - name: credito_com_membros
    from: membros_por_credito
    compute:
      - as: comMembros
        case: {column: id, when: {"-": {constant: sim}}, otherwise: {constant: sim}}
    filters:
      - {field: tamanho, operator: gt, values: ["0"]}
    aggregate:
      groupBy: [id, account_id, comMembros]
      measures:
        - {as: membrosDaOrigem, fn: only, of: tamanho}
  - name: credito_com_membros_achados
    from: membros_por_credito
    compute:
      - as: todosOsMembros
        case: {column: id, when: {"-": {constant: sim}}, otherwise: {constant: sim}}
    filters:
      - {field: achados, operator: eq, values: [{column: tamanho}]}
    aggregate:
      groupBy: [id, account_id, todosOsMembros]
      measures:
        - {as: membrosConferidos, fn: only, of: achados}
  # Um parceiro por composição que devolve `id` e `account_id`: as duas marcas entram uma por vez.
  - name: creditos_com_membros_lidos
    from: titular_achado_no_destino
    join:
      - query: credito_com_membros
        match: {id: id, account_id: account_id}
  - name: creditos_com_cruzamento
    from: creditos_com_membros_lidos
    join:
      - query: credito_com_membros_achados
        match: {id: id, account_id: account_id}
  - name: creditos_com_veredito
    from: creditos_com_cruzamento
    compute:
      - as: seTitular
        case:
          column: contasOrigem
          when:
            '1':
              column: achouTitular
          otherwise:
            constant: '1'
      - as: sePessoa
        case: {column: comMembros, when: {sim: {constant: "1"}}, otherwise: {column: contasOrigem}}
      - as: operacaoDaMesma
        case:
          column: type
          when:
            CREDIT:
              constant: '03'
            OVERDRAFT:
              constant: '03'
          otherwise: refuse
      - as: quantidadeDaMesma
        case:
          column: type
          when:
            CREDIT:
              constant: '-1'
            OVERDRAFT:
              constant: '0'
          otherwise: refuse
      - as: valorDaMesma
        case:
          column: type
          when:
            CREDIT:
              negate: valorDoCredito
            OVERDRAFT:
              negate: valorDoCredito
          otherwise: refuse
  - name: mesma_titularidade_trimestre
    from: creditos_com_veredito
    filters:
      - {field: seTitular, operator: eq, values: ["1"]}
      - {field: sePessoa, operator: eq, values: ["1"]}
      - {field: todosOsMembros, operator: eq, values: [sim]}
    aggregate:
      groupBy: [operacaoDaMesma]
      measures:
        - {as: quantidadeMesma, fn: sum, of: quantidadeDaMesma}
        - {as: valorMesma, fn: sum, of: valorDaMesma}
```

## Classificar as rotas

O mapeamento de referência é o mesmo para todo cliente e não nomeia rotas. Só a forma de
canal por rota (`canal-rota`, seção "Canal") e a reversão por rota do Pix recebido
(`devolucao-pix-revert-conta`) põem ids de rota no mapeamento de quem os escolhe.
A instituição classifica as suas rotas no Midaz, na metadata de cada rota. O mapeamento lê essa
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
5. Os produtos 05 e 07 não têm rota: a instituição os declara. O 05 leva valor 0,00 (leitura
   nossa: a consulta não move fundos). O 07 leva só a quantidade e valor 0,00; ele não inclui
   operação de sistema nem agendamento de pagamento ou transferência (M p.18). A geração
   recusa o 07 com valor diferente de zero. O produto 08 vem da chave `cadoc6209Emprestimo`,
   e não de `cadoc6209Produto`.
6. A rota que não conta em nenhum arquivo leva `fora` nas três chaves.

### O papel de cada perna

- `principal`: a perna de crédito que conta. O lado e o valor do produto e da operação vêm
  do crédito dela. A unidade de contagem de cada código está em "Como o Reporter conta".
- `tarifa`: a perna de crédito de uma tarifa, de juros, taxas e comissões de uma operação de
  crédito, ou de um produto ou serviço próprio da instituição ou do conglomerado (M p.22). Ela
  vai só à OPEINTRA 09 e fica fora do valor do produto.
- `retencao`: o valor retido na liberação de um empréstimo, o imposto retido (IOF e outro)
  e a tarifa do empréstimo. Vale para toda liberação, do Lender ou não. A parte do
  empréstimo, adiante, explica o uso.
- `fora`: a rota de operação que não conta em lugar nenhum. É o caso da rota de um imposto que
  nenhuma liberação usa e da ponte entre ledgers. A rota do imposto que a liberação retém não
  é `fora`: é `retencao`, e o papel vale onde quer que a rota apareça. Com `liquido`, o imposto
  marcado `fora` deixa o 08 maior que o valor líquido, sem recusa. Não marque `fora` a rota que
  leva o crédito que conta: a rota do cliente e a da conta externa são `principal`, mesmo quando
  também levam débitos. O papel é da rota. Nas contagens e nos valores do TRANSOPA e da
  OPEINTRA, o débito de uma rota que não é `tarifa` nunca conta, qualquer que seja o papel: o
  Reporter o descarta pelo sentido da perna. O USUREMOT lê a perna de débito, porque o pagador
  dela é quem passa a usuário. A OPEINTRA 03 também lê o débito da transação, só para achar
  a conta pagadora na comparação de titulares: esse débito não soma valor nem quantidade. Só o
  débito de uma rota `tarifa` age: ele subtrai o valor da OPEINTRA 09 (o estorno) e não muda a
  quantidade. Uma rota da conta externa ou da contraparte marcada `fora` zera o TRANSOPA 03, 04, 09
  e 10 dos fluxos de saída (TED, Pix e pagamento de conta enviados, Pix Saque), porque o crédito
  deles cai nela. Uma rota do cliente marcada `fora` zera os créditos que caem na conta de um
  cliente da instituição (a transferência entre clientes, a folha, o Pix entre clientes, o
  depósito em espécie e o resgate), no TRANSOPA, nos outros códigos da OPEINTRA e no bruto da
  03. O 08 não segue o `fora` da rota do cliente: ele conta pela rota do empréstimo e lê o
  papel só para tirar a retenção. A subtração da mesma titularidade na OPEINTRA 03 não lê o
  papel: ela lê as rotas da operação 03 e ainda tira os créditos de mesma titularidade da rota
  marcada `fora`, que o total já não tem. A 03 sai menor que o total das outras rotas, sem recusa:
  a geração só recusa quando a quantidade ou o valor fica negativo. A geração não recusa a
  marca, porque `fora` é um valor válido.

A rota de operação de ponte entre ledgers (a da rota de transação que tem a entrada
`crossLedger` em `accountingEntries`) leva sempre `fora`. Marcada `principal`, a perna de
ponte da parte de origem contaria um crédito a mais no TRANSOPA 03 e uma conta creditada a
mais na OPEINTRA 10, sem recusa.
No Midaz, a rota de operação de ponte não leva outro lançamento contábil, e um ledger que
valida rotas recusa toda outra perna nela (leitura nossa): a devolução de Pix e a tarifa
usam as rotas delas, nunca a da ponte. Outro crédito só leva o id da rota da ponte num ledger
que não valida rotas, e não é uma configuração normal. Nesse caso o USUREMOT separa os dois
pela perna: a ponte é a perna da conta externa que pertence a um grupo.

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
| Pix que a instituição liquida para um participante indireto | `fora` | `fora` |
| Devolução de Pix recebida | `fora` | `fora` |
| Devolução de Pix enviada | `fora` (opção em "Canal") | `fora` |
| TED enviada pelo cliente | `03` | `fora` |
| TED da própria instituição a pessoa física ou jurídica não financeira | `03` | `fora` |
| TED ou Pix de tesouraria para instituição financeira | `fora` | `fora` |
| TED recebida | `fora` | `fora` |
| TED recebida de volta (devolução) | `fora` | `fora` |
| Transferência entre clientes | `03` | `03` |
| Folha de pagamento | `03` | `05` |
| `BOLETO_IN` (liquidação recebida) | `fora` | `fora` |
| `PAYMENT_OUT` (boleto pago) | `04` | `fora` |
| Recarga de telefone celular | `04` | `fora` |
| `DARF_OUT` (tributo pago por convênio) | `04` | `06` |
| Saque em espécie na rede da instituição | `01` | `fora` |
| Saque com cartão em rede de outro dono ou internacional | `fora` | `fora` |
| Depósito em espécie | `02` | `fora` |
| Aplicação a pedido do cliente em ativo da instituição ou de terceiro | `06` | `fora` |
| Aplicação ou resgate em fundo, com conta na instituição | `06` | `03` |
| Resgate a pedido de ativo da instituição ou do conglomerado | `06` | `10` |
| Resgate automático de ativo da instituição ou do conglomerado | `fora` | `10` |
| Resgate de ativo de terceiro | `06` | `fora` |
| Resgate de poupança | `03` | `fora` |
| Aplicação automática | `fora` | `fora` |
| Débito automático | `fora` | `08` |
| Débito de produto de terceiro vendido pela instituição | `fora` | `08` |
| Débito de produto próprio ou do conglomerado | `fora` | `fora` |
| Liquidação de cartões ao lojista | `fora` | `05` |
| Benefício do governo pago ao beneficiário | `fora` | `04` |
| Contraprestação de produto ou serviço da instituição | `fora` | `10` |
| Convênio pago por agendamento do cliente | `04` | `fora` |
| Boleto agendado da fatura do cartão próprio | `04` | `02` |
| Cheque sacado na instituição e depositado nela | `02` | `01` |
| Cheque sacado na instituição e pago no guichê | `01` | `fora` |
| Pix Automático | `09` | `fora` |
| Compra com cartão no estabelecimento | `fora` | `fora` |
| Estorno de tarifa em transação própria | `fora` | `fora` |
| Tarifa (a perna de tarifa é `tarifa`) | `fora` | `fora` |

Em toda linha, `cadoc6209Emprestimo` é `fora`. O empréstimo tem regra própria: a parte do
empréstimo vem a seguir.

Como ler a tabela:

- **Pix.** O produto 09 é o da "instituição pagadora (debitada)", "tanto interbancárias
  quanto intrabancárias" (M p.18). Por isso o Pix enviado conta, o Pix recebido não conta, e
  o Pix entre dois clientes da instituição conta uma vez. Ler "pagadora" como "só o Pix
  enviado" é leitura nossa. O OPEINTRA 03 não recebe o Pix (M p.21).
- **Pix e participante indireto.** O 09 e o 10 separam dois casos (M p.18 e p.19). Primeiro caso:
  a instituição é participante direto e liquida o Pix de um participante indireto. O manual manda
  o participante direto enviar as suas informações "sem considerar as operações realizadas pelos
  seus participantes indiretos": dê a essas rotas `fora`. Segundo caso: a instituição é ela
  mesma participante indireto. Ela envia as suas informações, porque, como pagadora, detém os
  detalhes da transação: o Pix enviado dela conta no 09 e o saque via Pix no 10. Nesse caso
  não dê `fora` às rotas de Pix dela: o 09 e o 10 sairiam zero, e nada recusa. Antes de
  classificar, confira se a instituição é participante direto ou indireto do Pix.
- **Devolução de Pix.** O Pix original continua contado. A devolução que a instituição envia
  é uma opção do mapeamento, descrita em "Canal". Sem rota própria e sem bloco, a devolução
  lançada na rota do Pix enviado conta no 09, como o Pix enviado.
- **TED.** A TED enviada vai ao 03: o produto é a ordem de transferência de crédito, e o manual
  cita a TED (M p.18). A recebida não é uma ordem da instituição: `fora`. O 03 conta toda ordem
  que o cliente emite, qualquer que seja o beneficiário, e a ordem da própria instituição só
  quando o beneficiário é pessoa física ou jurídica não financeira (M p.14 e p.18; FAQ 6.4.1, M
  p.30). A TED da instituição para outra instituição financeira, como o suprimento de caixa e o
  pagamento de empréstimo, não conta: dê a esse movimento uma rota própria, com `fora` nas três
  chaves. No 09 o manual não repete a condição (M p.18): dar `fora` ao Pix de tesouraria para
  instituição financeira é leitura nossa. A rota de envio comum não separa os casos, e nada
  recusa. A devolução que o trilho lança pela rota de envio conta como 03 se nada a separa. O
  número sai maior, e o declarado não o subtrai. Onde o trilho permite uma rota própria para a
  devolução, use-a com `fora`. A devolução lançada antes de a rota existir fica na rota de
  envio, conta no 03 e se corrige à mão. O TED JD não tem rota própria para ela: lança o
  chargeback na rota de envio da TED, com `flow` igual a `REFUND` e direção `OUT` (leitura nossa,
  do código do trilho). O bloco `devolucao-ted-jd`, ou `devolucao-ted-jd-metadado` para quem grava
  o canal na metadata, manda para `fora` toda linha do 03 de uma transação com `flow` igual a
  `REFUND`. A transação sem documento de metadata conta como antes e não recusa a geração. A
  tarifa da devolução segue a regra da tarifa. O bloco não se monta junto com um bloco de
  devolução de Pix: os dois trocam `operacoes_por_perna`. Quem usa o Pix JD e o TED JD monta o
  bloco `devolucao-pix-ted-jd`, ou `devolucao-pix-ted-jd-metadado` para quem grava o canal na
  metadata: ele tira do 09 a devolução do Pix e do 03 a da TED, lendo as duas marcas uma vez. Fica
  sem bloco a devolução de TED do trilho sem a marca `flow` (de quem usa o canal por rota,
  `canal-rota`, ou mantém o canal em coluna ou na metadata: os blocos de devolução da TED são
  só do TED JD), de quem fixa um só canal no mapeamento e de quem usa o TED JD com o Pix de outro
  trilho. Nessas formas a devolução da TED lançada na rota de envio conta no 03 e se corrige no
  rascunho, com ou sem rota própria hoje (a lançada antes de a rota existir, e a de um tipo que o
  trilho não separa); a lançada na rota própria, com `fora`, não conta. "O que se corrige no
  rascunho" diz qual linha, qual contagem e de qual prévia.
- **Recarga, cartão e Pix Automático.** A recarga de telefone celular é do 04 (M p.18). A
  compra com cartão no estabelecimento e o Pix Automático não têm regra do manual. Dar `fora`
  à compra com cartão é leitura nossa: o texto da 06 é amplo (M p.18), e a FAQ 6.4.19 (M p.33)
  só tira as operações automatizadas. Uma instituição que emite cartão confere a leitura com
  o Banco Central. O Pix Automático como Pix, com `09`, também é leitura nossa.
- **Perguntas do Banco Central que a tabela não mostra.** Cada caso a seguir tem a sua rota:
  1. A operação de cliente que não tem conta na instituição conta no TRANSOPA (M p.14). O
     Midaz não a guarda: declare-a em `operacoesDeclaradas`.
  2. O empréstimo liberado em espécie vai ao 08 (FAQ 6.4.4, M p.31).
  3. O pagamento em espécie que a instituição faz por bens ou serviços não entra no 01 (FAQ
     6.4.11, M p.32; M p.14).
  4. O pagamento e o depósito feitos no terminal ATM e autenticados na retaguarda vão ao
     canal ATM, `06` (FAQ 6.4.15, M p.32).
  5. O financiamento de repasse de recursos de terceiros, como o do BNDES, soma-se ao 08
     (FAQ 6.4.17, M p.33).
  6. O cheque administrativo emitido com débito na conta do cliente soma-se ao 01 (FAQ
     6.4.18, M p.33).
  7. O repasse de cobrança arrecadada em banco correspondente não é crédito `05` da OPEINTRA
     (FAQ 6.5.5, M p.34). O manual não diz em que operação ele conta: dê à rota dele `fora`
     na operação (leitura nossa).
- **Boleto e tributo.** O TRANSOPA 04 é o boleto de pagamento e os convênios de arrecadação, com
  o DARF, o IPVA, o INSS e o FGTS (M p.18). Ele sai certo com uma rota para o boleto próprio, o
  de outro banco e a concessionária. As operações 02, 06 e 07 do OPEINTRA só se separam com
  rotas separadas. A 06 é a arrecadação de tributos "em virtude de convênios firmados entre a
  instituição e as entidades governamentais", sem débito automático nem Pix (M p.21). Por isso
  só o `DARF_OUT` de um convênio assim leva `06`. Um tributo que sai pela mensageria do SPB, sem
  convênio, leva `fora` nas duas chaves: o manual manda considerar só as arrecadações feitas nos
  canais da instituição (FAQ 6.4.16, M p.32). Quando o provedor é o cobrador, as operações 02,
  06 e 07 ficam vazias, e isso está certo (leitura nossa). Na `BOLETO_IN`, o cliente recebe e
  não faz a operação: `fora` é leitura nossa. A cobrança emitida fora do padrão FEBRABAN, em
  que a instituição recebe e cobra, vai à 07 (FAQ 6.5.10, M p.34). O convênio que o cliente
  agenda não é do `DARF_OUT` imediato: ele vai só ao TRANSOPA 04, `04` e `fora`, numa rota
  própria (FAQ 6.5.12, M p.35, e leitura nossa).
- **Aplicação automática.** O produto 06 conta só as operações "realizadas ou solicitadas
  pelos clientes da instituição, excluindo-se as operações automatizadas" (FAQ 6.4.19, M p.33).
  Por isso a aplicação automática é `fora`, e a feita a pedido do cliente é `06`.
- **Fundo, ativo da instituição e ativo de terceiro.** A OPEINTRA 03 inclui "aplicações e
  resgates em fundos de investimento" (M p.21), e a 10 tem de fora os "resgates em fundos de
  investimento" (M p.22). Por isso a aplicação e o resgate em fundo, com conta na instituição,
  vão à 03. A conta do fundo é de outro titular: se fosse do mesmo titular, a regra de mesma
  titularidade tiraria a operação da 03 (M p.21). A 10 soma só o resgate de ativo emitido pela
  instituição ou por instituição do conglomerado (FAQ 6.5.9, M p.34), pelo valor líquido
  creditado (FAQ 6.5.8, M p.34). O resgate de ativo de terceiro é `fora`. O resgate de
  poupança vai só ao TRANSOPA 03 (FAQ 6.5.7, M p.34). IP, SCD e SCFI não têm poupança. Se
  elas não têm conglomerado com emissor, todo resgate que elas creditam é de fundo ou de
  ativo de terceiro, e nenhum vai à 10 (leitura nossa). O resgate automático de ativo próprio
  leva produto `fora` e conta na 10, por analogia com a aplicação automática (leitura nossa).
  O mapeamento lê a rota: dê uma rota a cada classe, senão a 10 sai maior, sem aviso.
- **A rota só credita conta da instituição.** A OPEINTRA trata de "operações realizadas entre
  clientes da instituição" (M p.20), e as operações 03, 04, 05 e 10 são créditos "nas contas
  dos clientes" (M p.21 e p.22). O Reporter conta toda perna principal a crédito de uma rota
  com operação, sem olhar a conta creditada. Por isso a rota com operação 03, 04, 05 ou 10 só
  credita contas da instituição, e o crédito para fora vai em outra rota (TED ou Pix). Sem
  isso, um lote de folha com empregado de outro banco, ou um empréstimo liberado na casa e por
  TED na mesma transação, conta o crédito externo na OPEINTRA, sem recusa (leitura nossa).
- **Produto de terceiro e produto próprio.** O débito de produto de terceiro que a instituição
  vende (seguro, por exemplo) é da 08 (FAQ 6.5.2, M p.33). O de produto da própria instituição
  ou de entidade do conglomerado é da 09 (FAQ 6.5.3, M p.34). A 09 só lê a perna de papel
  `tarifa`: a rota do produto próprio leva `fora` na operação, e a perna que credita a receita
  do produto leva o papel `tarifa`. Com `08` na rota, o débito iria à 08 em vez da 09.
- **Liquidação de cartões ao lojista.** O crédito na conta do estabelecimento com domicílio
  na instituição, da liquidação das transações com cartões, é da OPEINTRA 05 (M p.21). Numa
  IP credenciadora esse volume é grande: dê uma rota só a essa liquidação, com `05`.
- **Agendamento.** A 08 não inclui "os pagamentos agendados pelos clientes" (M p.22). O
  convênio de arrecadação agendado vai só ao TRANSOPA 04, sem OPEINTRA (FAQ 6.5.12, M p.35). O
  boleto agendado da fatura de cartão emitido pela própria instituição vai à 02 (FAQ 6.5.11, M
  p.35). Dê ao agendado uma rota própria, separada da do pagamento imediato (leitura nossa).
- **Pix Automático, cheque e estorno de tarifa.** O Pix fica fora da OPEINTRA (M p.20). Ler o Pix
  Automático como um Pix, com produto `09` e operação `fora`, é leitura nossa. O cheque
  liquidado em que a instituição é a sacada e a acolhedora vai à 01 (M p.21). O cheque
  depositado conta no TRANSOPA 02 (M p.18) e, pela rota dele com operação `01`, no OPEINTRA 01. O
  cheque pago no guichê conta no TRANSOPA 01 (M p.18), pela rota do saque, e o OPEINTRA 01 dele vai
  em `intrabancariasDeclaradas`, como diz o motivo pendente desse conjunto. A liquidação que a
  instituição lança à parte da operação do cliente leva `fora` e `01`. Quando a
  instituição lança a compensação do cheque depositado como transação própria (`fora` e
  `01`), a rota de depósito do cliente leva a operação `fora`, e não `01`: o cheque conta
  uma vez só no OPEINTRA 01, pela liquidação, e a tabela acima vale para quem não lança a
  liquidação à parte. Uma rota própria com operação `01` substitui a declaração. É um ou
  outro, nunca os dois: o template soma o lido e o declarado da mesma chave (leitura
  nossa). A liberação de empréstimo por cheque administrativo só conta na 01 quando o
  cheque é depositado na casa ou pago nos guichês (FAQ 6.4.5, M p.31). O estorno de tarifa
  não vai à 10 (FAQ 6.5.6, M p.34): a rota dele leva `fora` nas chaves, e a perna que
  debita a receita da tarifa leva o papel `tarifa`, para subtrair da 09.
- **Benefício e contraprestação.** A 04 conta só os pagamentos aos beneficiários, e não as
  transferências entre instituições nem a distribuição de arrecadações (M p.21). A 10 inclui
  as contraprestações dos produtos e serviços do portfólio e exclui os repasses de
  arrecadações de conveniados (M p.22).
- **Débito automático e rotinas.** O débito automático e as rotinas automáticas, como o envio
  de extrato, não entram no TRANSOPA (FAQ 6.4.13, M p.32). O débito automático vai só à
  OPEINTRA 08.
- **Operação feita por empregado.** Uma operação que um empregado faz a pedido do cliente conta
  no TRANSOPA, no canal "Outros" (99) (FAQ 6.4.14, M p.32). A rota não muda.
- **Folha.** Cada crédito conta (por analogia com a nota (2) da M p.19, que trata da TEC).
- **Saque com cartão.** O produto 01 conta o saque na rede da instituição: nas dependências,
  nos correspondentes bancários e nos terminais de autoatendimento (M p.18), e nos caixas
  próprios ou contratados em outsourcing (M p.19, nota 4). O saque com o cartão da instituição
  em rede de outro dono (Banco24Horas da TecBan, Saque e Pague, Rede 24h) não se informa no
  TRANSOPA: "o responsável por prestar essa informação é o proprietário do terminal" (FAQ
  6.4.21, M p.33). A instituição informa esse saque só no ESTATCRT, na função saque (S), em
  `cartoes` (FAQ 5.1.7, M p.29). O saque nas redes internacionais Plus e Cirrus fica fora do
  01 (FAQ 6.4.12, M p.32) e fora da função S (FAQ 5.1.3, M p.29). A FAQ 6.4.12 manda somar
  "todos os saques efetuados com cartão" nas funções saque e crédito, menos os das redes
  internacionais. Ler a FAQ 6.4.21 como a regra que prevalece para o terminal de outro dono é
  leitura nossa: ela trata desse caso e nomeia quem informa.
  Para o saque em rede de outro dono sair do 01, dê a ele uma rota de transação própria, com
  `cadoc6209Produto` igual a `fora`. Se o Midaz grava os dois saques na mesma rota, separe a
  rota na origem: o mapeamento não separa o terminal pelo valor, e o 01 sai maior, sem aviso
  (leitura nossa). É o caso comum da instituição sem caixa próprio, com cartão de débito.
- **Saque sobre o limite de crédito com cartão.** Cada saque é uma operação do produto 08
  (FAQ 6.4.6 e 6.4.7, M p.31): só a concessão do limite não conta. Ele conta também no 01
  quando é na rede da instituição (FAQ 6.4.12, M p.32, e o item acima). Ele não conta na
  função S do ESTATCRT (FAQ 5.1.1, M p.29). O razão lê o saque lançado numa rota de saque no
  01, e não no 08: declare em `operacoesDeclaradas`, no produto 08, a linha desse saque. Declare
  no 01 só o saque que a base não lê.

### Pix BTG: o que a rota precisa ter

O Pix conta no 09 só do lado pagador, e a classificação é por rota. Esta é uma pré-condição
desta referência (leitura nossa, do código do plugin), não uma regra do Banco Central.

O plugin Pix BTG, sem as configurações `MIDAZ_CASHOUT_REFUND_*` e `MIDAZ_CASHIN_RELEASE_*`,
lança na rota do Pix enviado a devolução que a instituição envia, o bloqueio cautelar já
efetivado e o débito da liberação. Com a rota igual à do Pix enviado, o 09 conta essas linhas
como Pix enviado, e o USUREMOT faz usuário do canal o titular que essas linhas debitam. No padrão
da opção `devolucao-pix-btg-fora`, a devolução e a liberação são transações recebidas, e
quem só recebe um Pix não usa o canal; por isso esse titular não deveria virar usuário. Na
opção `devolucao-pix-btg-conta` ele vira, como o parágrafo seguinte diz. As duas leituras
classificam pela rota da transação, e por isso o erro é o mesmo nas duas.

A pré-condição é esta: a devolução e a liberação têm rotas de transação distintas da rota
do Pix enviado. Cada uma leva `fora` quando a devolução não conta no 09 (a opção do bloco
`devolucao-pix-btg-fora`): a mesma rota tira as linhas do 09 e do USUREMOT. Quando a instituição
conta a devolução no 09 (a opção do bloco `devolucao-pix-btg-conta`), a rota da devolução leva
o produto 09, e o titular que ela debita vira usuário do canal; a rota da liberação segue `fora`.
A instituição que não tem essas rotas usa os blocos `devolucao-pix-btg-*` da seção "Canal":
cada bloco lê a marca `transferType` e a aplica ao 09 e ao USUREMOT juntos.

**As pernas sem rota.** O plugin Pix BTG, na forma `/v1` do Midaz, grava algumas pernas sem rota
de operação (leitura nossa do código do plugin): o crédito de tarifa do Pix recebido, o débito
da conta de tarifa na devolução completa e o crédito do pagador original na devolução
intrabancária simples. A guarda `lancamentos_sem_rota` recusa a geração do trimestre que tem uma
perna assim (RPT-0285) e nomeia a consulta. As rotas distintas da pré-condição acima não a
resolvem: elas valem para as pernas que já têm rota. Antes da primeira geração, confira na
prévia de `lancamentos_sem_rota` se o Pix BTG da instituição grava essas pernas, e peça ao time
do plugin a versão e as configurações que lhes dão rota.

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

A consulta `lancamentos_de_tarifa` lê toda perna com rota de operação do trimestre, de
qualquer papel, menos `ON_HOLD`, `RELEASE`, `BLOCK`, `UNBLOCK` e `OVERDRAFT`: ela não
filtra pelo papel `tarifa`. O papel só entra depois, na composição. Ela lê assim as pernas
das tarifas, as `FEE_SETTLEMENT` (a quitação da dívida de tarifa) e as `FEE_REFUND` (a
devolução). Ela não tem a anti-junção do estorno: uma tarifa de uma transação desfeita
continua na leitura, e a devolução só subtrai o valor no trimestre dela.

As colunas são `mes`, `route_id`, `type`, `direction`, `linhas` e `valor`. Elas não mudam.
Quem copia a consulta para a prévia da instituição pode contar com esses nomes.

### O escopo da instituição, tabela por tabela

O escopo diz, para cada tabela que o mapeamento lê, quais linhas são da instituição. O
Reporter junta esse filtro a toda leitura. Os fatos desta parte são a leitura nossa do
Midaz v4.7.0 e do Reporter. O Banco Central não trata de escopo.

| Tabela ou coleção | Como o escopo a filtra |
|---|---|
| `organization` (PostgreSQL do Midaz) | por `id`: a tabela não tem `organization_id` |
| `operation`, `transaction` e `account` (PostgreSQL do Midaz) | por `organization_id` |
| `transaction_route` e `operation_route` (PostgreSQL do Midaz) | por `organization_id` |
| coleções de `plugin_crm` que a referência lê (titulares e vínculos) | por `organization_id` |
| `transactionroute` e `operationroute` (`midaz_transaction_mongodb`) | compartilhada |
| `transaction` (`midaz_transaction_mongodb`), só na forma metadado do canal | compartilhada |
| `partition_archive_unit` (`midaz_transaction`, PostgreSQL) | compartilhada |
| a tabela da variante e a da retificação, na fonte do cliente | compartilhada |

Compartilhada quer dizer que toda instituição lê a tabela inteira. Cada marca existe por um
motivo:

- A metadata das rotas no MongoDB do Midaz não tem organização. Por isso `transactionroute`
  e `operationroute` são compartilhadas.
- A coleção `transaction` do MongoDB entra no escopo só para quem usa a forma metadado do
  canal (seção "Canal"). Quem não a lê não a marca.
- `partition_archive_unit` é uma tabela do PostgreSQL das transações, e não tem organização.
  Marque-a na fonte `midaz_transaction`, e não em `midaz_transaction_mongodb`. Uma consulta
  de guarda lê essa tabela em toda geração: ela procura as unidades que o Midaz apagou
  (estado `sealed`, `dropped` ou `done`) e que passam do início do trimestre. Se acha alguma, a
  geração recusa, em vez de ler um trimestre vazio. Por isso a marca é necessária para toda
  instituição.
- A tabela da variante e a da retificação moram na fonte do cliente e guardam só as linhas
  desta instituição. A marca compartilhada é por isso certa.

Uma tabela lida sem marca e sem filtro recusa a geração com RPT-0181. A recusa vem do
Reporter, antes da leitura. Antes da primeira geração, confira esta lista contra as
consultas do mapeamento.

A rota `GET /v1/institutions/proposals?dataSources=midaz_onboarding,midaz_transaction`
propõe o escopo da parte do PostgreSQL. Ela serve só onde
`midaz_transaction` e `midaz_onboarding` são fontes registradas, isto é, no BYOC de um
tenant só. Ela filtra toda tabela que tem `organization_id` e deixa fora
`partition_archive_unit`. Ela recusa uma fonte de módulo (built-in), um nome desconhecido e
uma fonte que não é PostgreSQL. Na Lerian Cloud (multi-tenant), as fontes do Midaz e do CRM
são de módulo, e o escopo inteiro se escreve à mão por esta lista.

Nos dois casos, o que a proposta não cobre se acrescenta à mão:

1. As entradas do CRM.
2. As entradas do MongoDB.
3. As marcas compartilhadas, com `partition_archive_unit` entre elas.

### As datas

1. **Calendário.** A referência conta pelo calendário de São Paulo. Configure
   `REPORT_TIMEZONE=America/Sao_Paulo` no Reporter. Esta é uma escolha da Lerian: as
   páginas do manual que lemos para esta parte não fixam o fuso.
2. **Data da perna.** Cada perna conta na data do seu `created_at`.
3. **Operação de duas fases.** O Midaz grava o crédito de uma operação de duas fases só na
   efetivação. Por isso o crédito conta na data da efetivação, com e sem `validateRoutes`.
   Por analogia, o manual conta o agendamento "somente quando da sua efetivação mediante o
   débito na conta do cliente" (M p.14). Sem `validateRoutes`, isso apoia a data da
   efetivação. Com `validateRoutes`, o débito do cliente tem a data da retenção, e a analogia
   não apoia a data da efetivação: usá-la é leitura nossa. O 08 segue o mesmo dia: um
   empréstimo ainda pendente na geração entra no trimestre em que for efetivado. Esse débito
   de duas fases com `validateRoutes` não entra em conta nenhuma do documento, salvo a perna
   de origem do USUREMOT: ela lê esse débito, sem filtro de data (seção "Tomadores cuja
   liberação não conta como uso do canal remoto"). Isto é leitura nossa do Midaz.
4. **Lançamento com data passada.** O Midaz aceita data passada numa transação direta e
   grava `created_at` com a data recebida. O Lender data cada lançamento às 00:00 do dia do
   fato, usa a data de pagamento do trilho na liberação do consignado e lança as linhas
   atrasadas de um mês fechado no último dia útil dele. Por isso linhas de um trimestre
   chegam depois do fim dele (leitura nossa do código dos dois).
5. **Geração final.** Gere o arquivo que vai ao Banco Central depois do fechamento do último
   mês do trimestre no Lender e depois das confirmações dos trilhos. Depois de cada geração,
   rode a consulta de lançamentos tardios da implantação. Uma linha nela manda gerar de novo
   ou retificar (seção "Retificação"). A seção "Implantação" diz como rodar a conferência.

### Folha em lote, consulta de saldo e estorno maior que a tarifa

Cada decisão abaixo diz a regra do Banco Central, a analogia e a leitura nossa em separado.

**Folha de pagamento em lote.**

1. Regra do Banco Central: a nota (2) do manual diz que, na transferência especial de crédito
   (TEC), "o crédito na conta de cada beneficiário é considerado como uma transação"
   (M p.19).
2. Fato: a TEC não existe mais. A Resolução BCB 600, de 14/10/2026, revogou a Resolução BCB
   297/2023. O manual v2.0.8 ainda traz a nota.
3. Analogia: a regra da nota vale para o lote de folha. Cada crédito do lote conta uma vez
   no TRANSOPA 03.
4. Leitura nossa: o 09 conta por transação do Midaz. Um lote de Pix conta uma vez por Pix
   só se o provedor grava cada Pix do lote como uma transação própria. Esta é uma premissa,
   e não uma regra do manual. Se o provedor grava o lote inteiro numa só transação, o 09
   conta o lote uma vez e o número sai menor, sem recusa. Confira a quantidade do 09 contra
   a contagem de Pix do provedor antes de aprovar.

**Consulta de saldo e de extrato.**

1. Regra do Banco Central: o produto 05 é a "emissão de extratos e saldos, sejam impressos
   ou em tela" (M p.18). O manual trata a consulta de saldo e de extrato como operação do
   caixa eletrônico (M p.12). O TRANSOPA mede o uso dos produtos nos canais (M p.14).
2. Leitura nossa: a consulta conta como operação do produto 05. Nenhuma pergunta ao Banco
   Central é necessária.
3. Por analogia, a FAQ 5.2.1 (M p.30) conta no USUREMOT o usuário que só recebe alerta por
   SMS: o uso do canal conta sem movimento de fundos.
4. O Midaz não guarda a consulta. A instituição declara o produto 05 em
   `operacoesDeclaradas`, com valor 0,00 (leitura nossa: a M p.18 só manda o zero no 07, mas a
   consulta não move fundos).

**Estorno de tarifa maior que as cobranças.**

1. Regra do Banco Central: o montante das tarifas estornadas "deve ser subtraído" do valor
   da operação 09 (FAQ 6.5.6, M p.34). Com isso, a OPEINTRA 09 vale as cobranças menos as
   devoluções do trimestre. Quando a devolução passa das cobranças, o valor seria negativo.
2. Regra do Banco Central: o campo `valor` da OPEINTRA tem 15 posições numéricas, sem posição
   de sinal (M p.20). A geração recusa: o campo `valor` de `intrabancarias` tem o padrão
   `'^[0-9]{1,13}\.[0-9]{2}$'` no contrato, e esse padrão não aceita o sinal de menos.
3. Correção provisória (escolha da Lerian), em cinco passos:
   1. Antes de editar, leia a prévia de `lancamentos_de_tarifa` e some `linhas` nas linhas a
      crédito (`direction` igual a `credit`) das rotas de operação de papel `tarifa`, nos três
      meses do trimestre. Essa soma é a quantidade das cobranças que a 09 declarada leva, a
      mesma que `tarifas_trimestre` calcula na geração. O valor é a soma de `valor` a crédito
      menos a soma de `valor` a débito.
   2. Em `intrabancarias_com_tarifas`, apague o `opening` das duas linhas `running`
      (`quantidade` e `valor`): o trecho `, opening: {query: tarifas_trimestre, ...}` de cada
      uma. Só o `opening` sai. A consulta e o resto da linha ficam. A guarda
      `pernas_externas_sem_rota` não depende dessa leitura: ela fica em `partes_da_rota`, no
      caminho do TRANSOPA, e segue lida sem o `opening`.
   3. Declare a 09 em `intrabancariasDeclaradas`: a linha com a quantidade das cobranças e
      o valor `0.00`.
   4. Escreva o excedente em `origem`.
   5. No trimestre seguinte, ponha o `opening` de volta nas duas linhas `running` e tire a
      linha da 09 de `intrabancariasDeclaradas`. Sem isso, a 09 sai só com a linha
      declarada.
4. Analogia: o manual do documento 6308, v2.1.2, do mesmo departamento, zera a diferença
   negativa e não leva o excedente adiante: "como a diferença foi negativa e os valores a
   serem informados devem ser positivos ou zero, o total financiado em março seria zero"
   (6308 seção 5.2, p.24 e 25). Daí vem a linha com `0.00`. Ele não é regra deste documento.
5. Leitura nossa: o Banco Central não diz o que fazer com o excedente nem em que trimestre a
   devolução se subtrai. Escrever zero sem aviso esconde o excedente, e por isso o passo 4
   da correção provisória o anota em `origem`.

### O empréstimo e a chave `cadoc6209Emprestimo`

A liberação de empréstimo (TRANSOPA 08) tem regra própria. A terceira chave da rota de
transação diz qual caso vale.

**Regra do Banco Central** (FAQ 6.4.20, M p.33): quando impostos, taxas e tarifas se somam ao
valor tomado, o 08 vai pelo valor bruto. Quando esses valores ficam retidos na liberação ou
são cobrados à parte, o 08 vai pelo valor líquido.

**Leitura nossa**, a chave por caso:

- `bruto`: o 08 soma todo crédito da transação do empréstimo.
- `liquido`: o 08 soma os créditos menos os créditos de papel `retencao`.
- `fora`: a rota não é uma liberação.

Seis regras valem para as duas chaves `bruto` e `liquido`:

1. O 08 conta na data da efetivação (seção "As datas").
2. Use uma rota de transação por classe, e um empréstimo por transação. Libere cada
   empréstimo na sua transação: uma liberação em lote conta 1.
3. O repasse do dinheiro ao tomador nunca é `bruto` nem `liquido`. O 08 contaria o empréstimo
   duas vezes. Quando o cliente lança o repasse em transação própria, as chaves são: produto
   `fora`, operação `10` e empréstimo `fora`, para uma conta do tomador na própria
   instituição; produto `03`, operação `fora` e empréstimo `fora`, para uma TED.
4. A rota de operação da ponte entre ledgers leva sempre `fora`, como diz "O papel de cada
   perna".
5. A liberação fica no ledger do empréstimo. O Midaz divide um pedido entre ledgers em uma
   transação por ledger, todas com o mesmo `group_id`. Numa rota `bruto` ou `liquido`, as
   duas partes contariam: 2, e o dobro do valor. Por isso a geração recusa a transação que
   tem `group_id` (`liberacoes_entre_ledgers`). Quem leva o dinheiro a outro ledger libera
   numa conta da casa, no ledger do empréstimo, e repassa em transação própria (regra 3).
   "Conta da casa" quer dizer, neste texto, a conta interna da instituição, sem titular
   cliente. A conta do tomador é outra coisa.
6. Uma perna de papel `tarifa` dentro de uma liberação recusa a geração
   (`tarifas_em_emprestimo`). A tarifa do empréstimo é uma perna de papel `retencao`, numa
   rota de operação só dela. Nunca troque uma rota `tarifa` para `retencao`: as outras
   tarifas dessa rota sairiam da OPEINTRA 09, sem recusa. A quitação de uma tarifa em
   aberto do tomador (`FEE_SETTLEMENT`), que o Midaz lança dentro da liberação, não recusa e
   não soma ao 08.

**Como manter a liberação fora dos caminhos de tarifa do Midaz.** Isto é a leitura nossa do
código do Midaz v4.7.0. O Lender lança pelo `/v1`, que não roda nenhum motor de tarifa. Por
isso nenhum caminho toca a liberação do Lender. Para a liberação de outra origem, escolha a
saída de cada caminho que ela cai:

1. **Qualquer caminho.** Lance pelo `/v1`. Ou use `skip.fees` no corpo, que só vale quando o
   ledger liga `overrides.allowFeeSkip`.
2. **Pacote de tarifa com rota.** Não ponha a rota da liberação no escopo do pacote. Ou
   liste em `waivedAccounts` todas as contas de origem da liberação.
3. **Pacote de tarifa sem rota.** Dê uma rota ao pacote. Ou liste em `waivedAccounts` todas
   as contas de origem. Ou use um seletor de metadata (`metadataSelector`) que a liberação
   não leva. Ou use uma faixa de valor que exclui o valor dela.
4. **Tarifa do plano de contas, recebida ou enviada.** Com `validateRoutes`, dê à tarifa uma
   rota diferente da rota da liberação. Sem ele, use esquemas ou um seletor que a liberação
   não atende. Uma conta de origem com plano já fica fora dos pacotes.

Quando a liberação cai num caminho, a perna de tarifa dela recusa a geração: com rota de papel
`tarifa`, pela guarda `tarifas_em_emprestimo`; sem rota, pela guarda `lancamentos_sem_rota`. A
saída está nesta lista. Uma tarifa de empréstimo cobrada à parte, em outra transação, o 08
não desconta, embora a FAQ 6.4.20 peça o valor líquido. Ela entra na folha de correções do 08
(linha (d)), adiante.

**A operação da liberação.** O empréstimo que credita o tomador na conta dele na própria
instituição vai ao 08 e à OPEINTRA 10, pelo valor creditado (FAQ 6.4.3 e 6.4.10, M p.31 e
p.32). O repasse do BNDES aos clientes, em empréstimo ou financiamento, também vai à 10 (FAQ
6.5.4, M p.34). Por isso a rota `bruto` ou `liquido` cuja perna principal credita a conta do
tomador na instituição leva `cadoc6209Operacao` igual a `10`. A rota que libera por TED leva
produto `03` e operação `fora`: a TED vai ao 08 e ao 03, sem OPEINTRA (FAQ 6.4.2, M p.31).
Nunca use uma rota só para os dois casos. Quem copia a rota do Lender, que leva operação
`fora`, entrega a OPEINTRA 10 sem os empréstimos que creditam o tomador na casa.

### O Lender: papel, eventos e pré-condições

O Lender não credita conta de cliente na liberação. Ele debita a conta do principal do
empréstimo e credita a conta de financiamento do banco e as retenções. A rota de operação do
Lender é por conta contábil. Por isso o papel da perna vem do componente que a conta recebe
na regra de liberação do produto. Os fatos desta parte são a leitura nossa do código do
Lender.

**O papel pelo componente.**

- `retencao`: `iof` e outro imposto retido; `origination_fee` (tarifa diferida, plano a custo
  amortizado); `origination_fee_revenue` (tarifa como receita no dia da liberação, plano a
  valor justo).
- `fora`: `principal`, `cash`, `below`, `above`, `suspense`, os recebíveis, a receita de
  juros e a provisão.
- O papel `retencao` só age numa rota `bruto` ou `liquido`.
- Se a conta de `origination_fee_revenue` também recebe, em outra transação, uma tarifa
  cobrada da conta do cliente (papel `tarifa`), ponha outra conta nessa perna da regra de
  liberação do produto. A regra nomeia a conta por produto.

**O modo do IOF.** A âncora da proposta no Lender dá o caso. `net` (IOF e tarifa somados ao
valor tomado) dá `bruto`. `gross` e `installment` (retidos na liberação) dão `liquido`. Esta
correspondência é a leitura nossa da FAQ 6.4.20, e não um fato do código. Os dois modos dão o
mesmo lançamento: as mesmas pernas, as mesmas contas e a mesma rota de transação. Só o valor
muda. Uma conta de IOF por modo separa os modos na rota de transação, nestas condições:

1. Toda versão de produto com liberação no trimestre admite âncoras de um modo só. Uma
   proposta aberta numa versão antiga ainda libera depois de uma promoção.
2. O plano contábil em vigor de cada versão nomeia a conta de IOF daquele modo.
3. Toda liberação tem perna de IOF, ou outra conta também difere. Com IOF zero, a perna
   opcional some.

Um produto com os dois modos grava a âncora na metadata da liberação, por PATCH. O mapeamento de
referência não lê essa âncora, e o PATCH não muda nenhum número do 6209: o modo vale só pela
chave `cadoc6209Emprestimo` da rota (`bruto` ou `liquido`), que o cliente escreve. A âncora na
metadata serve a quem confere o modo contra a rota. Uma rota de transação que serve aos dois
modos tem uma chave só e dá o número errado num deles, sem recusa. Uma versão de produto que
admite os dois modos falha a condição 1, e um trimestre já lançado numa rota mista não se
corrige separando as rotas daqui para a frente. Para esse trimestre a saída é a da Implantação,
item 7: uma rota com os dois modos manda o trimestre à variante. Separar os modos na rota, pela
conta de IOF por modo, vale só nas condições acima, para os trimestres seguintes. No consignado,
o Lender não sabe o modo: o cliente o declara por produto, conforme a plataforma do convênio. Com
o time do Lender, diga "âncora". "IOF financiado" é outra coisa no Lender: o IOF complementar que
uma repactuação financia.

**Os eventos e as três chaves.** O Lender cria a rota de transação no primeiro uso, com o
título do evento e a metadata vazia. Uma rota nova de transação do Lender chega sem as três
chaves, e a geração recusa (RPT-0285) até o cliente escrevê-las. Por isso confira a prévia de
`rotas_do_trimestre` antes de cada geração. Cada chave abaixo se lê na ordem produto,
operação, empréstimo.

- `disbursement` com a conta do principal entre as rotas de operação: `fora`, `fora` e
  `liquido` (ou `bruto`, conforme o modo do IOF).
- `disbursement` sem a conta do principal é a parte seguinte de um consignado em partes. Ela
  tem rota de transação própria, com o mesmo título: `fora`, `fora` e `fora`. Senão, cada parte
  contaria como outro empréstimo. É leitura nossa e provisória. A prévia de
  `rotas_de_operacao_do_trimestre` mostra quais
  rotas de operação cada rota de transação usa.
- `compensating_adjustment`, `cancellation_disbursement_reversal`,
  `refinance_disbursement_reversal` e `refinance_payoff_reversal`: `fora`, `fora` e `fora`.
- `reversal` (a devolução de um pagamento: tem as pernas de uma liberação, mas não é
  estorno de liberação), `repayment`, `accrual`, `charge_appropriation`, a baixa, a provisão,
  `refinance_payoff`, `conversion_opening`, `acquisition_opening` e `renegotiation_*`: `fora`,
  `fora` e `fora`.

**O consignado em partes.** A primeira parte lança o principal, o caixa, o IOF e a tarifa. Ela
lança também o resto, que é o valor liberado menos o valor pago: `below` a crédito quando o
pago é menor, `above` a débito quando é maior. Cada parte seguinte lança o caixa e `below`, e
`above` quando paga a mais. Uma primeira parte paga a mais faz a soma dos créditos passar o
valor liberado, pelo valor do `above`. A folha de correções do 08 tira esse valor (linha (a)).

**O resíduo da CCB.** O Lender lança em `suspense` toda diferença entre os lados da liberação
e não limita o valor. A crédito, o resíduo entra no 08 como parte da liberação. A débito, a
soma dos créditos passa o valor tomado pelo resíduo. Com a perna de `suspense` em `fora` e a
linha (a) da folha, que tira a perna a débito, o 08 sai igual nos dois sinais. Condição: na
liberação, a perna do resíduo é a única na conta de `suspense`.

**Os ajustes compensatórios.** O evento `compensating_adjustment` cobre 13 motivos, e a
transação do Midaz não leva o motivo. Só um motivo tira valor do que foi liberado:
`disbursement_remainder_cancelled`, o resto cancelado de um consignado. Ele vai à folha (linha
(b)). Os outros motivos não vão:

- `disbursement_remainder_paid_off_rail` é dinheiro que chegou ao tomador.
- `disbursement_excess_recovered` e `disbursement_excess_loss` limpam um `above` que a folha
  já tirou.
- Os outros movem `suspense`, o caixa ou a perda, e não o valor liberado.
- `denied_payment_holder_receivable` registra o caixa pago por um contrato que o Dataprev
  negou. Ele fica fora porque o empréstimo não existe (leitura nossa).

**As pré-condições no Lender**, antes do primeiro lançamento do trimestre:

1. **O código COSIF em toda conta.** Toda conta de todo plano de produto que lança no Midaz
   leva o `cosif_code`. No plano, o campo da conta se chama `cosifCode`. O Lender cria rota de
   operação só para conta com esse código, e usa só o próprio livro de rotas: uma rota que o
   cliente cria à mão no Midaz nunca serve. Quando uma conta do lançamento não tem rota, o
   Lender manda o lançamento inteiro sem rota, e a consulta `lancamentos_sem_rota` recusa o
   trimestre.
2. **As quatro designações, de forma explícita.** Os papéis `suspense`, `below`, `above` e
   `loss` (BRL) se designam com o código, mesmo no nome padrão, por
   `PUT /api/v1/internal/accounting/suspense-accounts/{currency}/{role}`. O campo se chama
   `cosif_code`. Os nomes padrão são `suspensao-brl`, `valores-a-liberar-brl`,
   `pago-a-maior-brl` e `perdas-brl`. O nome padrão sem designação não tem linha de
   designação e não ganha rota, e o Lender lança nesses papéis. O `GET` do mesmo caminho
   responde 404 (`LENDER-0449`) quando o tenant não designou o papel, mesmo que o Lender
   lance no nome padrão.
3. **A conta presa ao contrato.** O contrato fica na conta do papel em que lançou o primeiro
   valor. As partes seguintes, os ajustes e as trocas de refinanciamento lançam nela, mesmo
   depois de uma designação nova. Por isso designe cada papel na conta em que o Lender já
   lança. A troca de conta só vem depois do `PUT` da conta antiga com o `cosif_code`, que lhe
   dá rota.
4. **A rota de designação por organização.** A rota nasce só nas organizações em que um plano
   do Lender lança na hora do `PUT`. Faça os `PUT` depois que os planos de produto existem, e
   repita os quatro antes do primeiro lançamento de um plano numa organização nova.
5. **A versão do Lender.** O Lender só manda rota nos lançamentos desde a v4.12.0. O
   `cosif_code` nos planos e nas designações existe desde a v4.11.0. Abaixo da v4.12.0, em
   qualquer dia do trimestre, todo lançamento do Lender vai sem rota, e o trimestre sai pela
   variante de tabela (seção "Retificação").
6. **A conta do principal.** Ache a conta do principal pela perna `principal`, a débito, da
   regra `disbursement` de cada plano de cada versão de produto, nunca por um nome fixo e nunca
   pela metadata da rota (a rota dela é `fora`). A API do perfil dá o plano inteiro:
   `GET /api/v1/accounting-profiles?loanProductVersionId=<versão>` lista a cadeia de planos
   da versão, por `effectiveFrom`, e `GET /api/v1/accounting-profiles/{id}` devolve cada regra
   com as pernas. Na perna, `perOperation` verdadeiro dá um prefixo (no máximo 17 caracteres).
   Falso dá um nome literal, de plano antigo. A conta de uma operação é o prefixo, dois pontos
   e o `loanAccountId` em 32 dígitos hexadecimais, sem hífens, em minúsculas. A metadata da
   transação guarda o mesmo número com hífens. O Lender recusa uma conta de principal
   compartilhada ao gravar o plano, e por isso o nome literal só existe em plano antigo.

### Liberações fora da regra do 08

- **Fora dos três caminhos de tarifa.** Uma liberação que não passa por pacote de tarifa nem
  por tarifa do plano de contas não tem perna de tarifa. A guarda `tarifas_em_emprestimo` fica
  quieta. As saídas de cada caminho estão em "O empréstimo e a chave `cadoc6209Emprestimo`".
- **Desfeita pelo Midaz.** Uma liberação desfeita por estorno do Midaz (`parent_transaction_id`)
  sai do 08, como toda transação desfeita, sem recusa e sem aviso. É correção de erro. Fora do
  Lender, a desistência do tomador se lança como transação própria, nunca como estorno: o
  estorno tira a liberação do 08, e a transação própria a mantém, como a desfeita pelo Lender
  (leitura nossa). A rota de transação da desistência leva `cadoc6209Emprestimo` `fora`, como a
  do desfazimento do Lender, e nunca é a rota da liberação: numa rota `bruto` ou `liquido`, o 08
  contaria a desistência como outra liberação, sem recusa. Produto e operação `fora` também
  (leitura nossa).
- **Desfeita pelo Lender.** O Lender desfaz a liberação por transação própria, sem
  `parent_transaction_id`. Ela continua no 08. O cancelamento escreve um desfazimento por
  parte (`canceldisbrev:`), e as partes de um contrato têm o mesmo `loanAccountId`: duas
  partes desfeitas são um empréstimo só. O desfazimento do refinanciamento pelo Dataprev
  escreve `refinance_payoff_reversal` (`refireversal:`, um por contrato antigo) e
  `refinance_disbursement_reversal` (`refidisbrev:`, um por parte). Os dois são lançamentos
  novos, com data dentro do trimestre da liberação, mesmo quando o aviso chega meses depois. O
  estorno pode criar uma rota de transação nova, com a metadata vazia: até o cliente a
  classificar `fora`, a geração do trimestre recusa (RPT-0285).
- **O refinanciamento.** A liberação do contrato novo conta no 08 pelo valor inteiro, inclusive
  a parte que quita o contrato antigo. Vale a data da liberação do contrato novo. A quitação
  (`refinance_payoff`) pode cair em outro trimestre e não muda nenhum número. A portabilidade
  recebida segue a mesma regra.
- **Juros.** Os juros vêm lidos do razão ou declarados em `intrabancariasDeclaradas`, nunca os
  dois. O template soma o lido e o declarado da mesma chave, e o juro entraria duas vezes.

**Decisão de 20/12/2026: refinanciamento e empréstimo desfeito.** Esta decisão não é regra do
Banco Central. Nenhuma fonte do 6209 responde a nenhum dos cinco itens. Os cinco são leitura
nossa e provisórios, o quinto (o resto cancelado) também. O consignado em partes, que fizemos
ao Banco Central como outra dúvida, fica fora dos cinco itens (veja "O consignado em partes"):

1. A liberação desfeita no mesmo trimestre: a desfeita pelo Midaz sai do 08, e a desfeita pelo
   Lender fica.
2. A abertura de contrato sem liberação de dinheiro (por conversão, por aquisição ou por
   renegociação) não libera dinheiro pelo canal. Ela não conta.
3. O refinanciamento e a portabilidade recebida contam pelo valor inteiro da liberação do
   contrato novo.
4. Um desfazimento que cai num trimestre seguinte não retifica o trimestre da liberação. Uma
   troca que o Dataprev desfaz depois da entrega mantém o número entregue. "Depois" se mede
   pela hora em que o lançamento entrou no Midaz, e nunca pela data que o Lender põe nele.
5. O resto de consignado cancelado num trimestre seguinte também não retifica o trimestre da
   liberação. A linha (b) da folha, de um trimestre já enviado, é um fato posterior: ela vai
   à lista de retificação, com o motivo, e nunca à folha do trimestre gerado.

Fora dos cinco itens, uma regra do razão: uma troca que o Dataprev desfaz e o Lender recusa
desfazer (cessão, refinanciamento posterior, contrato mudado depois da liberação) fica no
razão, e o 6209 segue o razão.

**A regra de não retificar.** Nos itens 4 e 5, o trimestre enviado não se gera de novo. O
fato posterior (uma linha (b) ou (c) da folha) entra na lista de retificação, e só uma
resposta do Banco Central pode mudar isso. A seção "A lista de retificação" tem a lista.

O caso mais frágil é o pagamento que o trilho devolve com o contrato cancelado. Se o Banco
Central responder de outro modo, o que muda depende da resposta:

- Se a liberação desfeita não conta (item 1), muda a linha (c) da folha de correções do 08.
- Se o refinanciamento conta só o troco (item 3), muda a linha (e) da folha.
- Se a abertura por conversão, por aquisição ou por renegociação conta (item 2), o 08 precisa
  crescer. A folha só subtrai, e nenhuma linha dela soma. Muda a classificação das rotas: a
  instituição passa a marcar essas aberturas como `bruto` ou `liquido`.
- Se o Banco Central manda tratar de outro modo o desfazimento depois da entrega (item 4), a
  saída é retificar o trimestre da liberação. Um trimestre já enviado só muda por
  retificação, e nunca por linha da folha.
- Se o Banco Central manda contar cada parte do consignado em partes no trimestre em que ela
  é paga, reclassifique as rotas das partes seguintes e tire o `below` da primeira parte do
  08, por mapeamento ou por linha da folha.
- Se o Banco Central decide de outro modo o resto cancelado depois da liberação (item 5), muda a
  linha (b) da folha, e a mesma saída do item 4 vale. A troca que o Lender recusa desfazer (a regra
  do razão, fora dos cinco itens) não tem linha na folha: a linha (c) cobre só a liberação
  desfeita no razão. O razão guarda a liberação, e "Gerar este período de novo" dá o mesmo 08.
  Se o Banco Central mandar tirá-la do 08, a saída é uma correção à mão no rascunho: gere o
  período de novo e corrija `quantidade` e `valor` do 08 (tire 1 e o valor da liberação; veja "O
  que se corrige no rascunho"), com o motivo na trilha de correções (`corrections`). Quem aprova a
  registra como correção à mão, e ela não vem da folha. Gerar de novo a perde, e a correção
  se refaz. Num trimestre já enviado, só a resposta do Banco Central autoriza: a retificação é
  essa geração com a correção à mão, e a lista de retificação guarda o motivo.

### A folha de correções do 08

O motor conta o 08 pelo razão, e algumas liberações pedem um ajuste que o Reporter não
calcula. A folha de correções lista esses ajustes. Ela é um trabalho da implantação, por
canal, a cada trimestre. A geração não a calcula, e a prévia não a mostra.

Toda linha da folha tem `valor` positivo, `quantidade` (0 ou 1), canal, organização e origem.
Só a linha (c) tem `quantidade` 1: as linhas (a), (b), (d) e (e) têm `quantidade` 0, e só
corrigem o valor. Quem aprova subtrai a folha no rascunho:
**08 do rascunho = 08 do motor − folha**. As correções possíveis estão em "O que se corrige
no rascunho": `quantidade` e `valor`. Cada linha vale no
trimestre da liberação que ela corrige. Uma linha cuja liberação está num trimestre já enviado
vai à lista de retificação daquele trimestre, e nunca à folha do trimestre gerado.

A folha traz também, por canal, quantas liberações ela leu. Exemplo: o motor dá 3 / X. Uma
liberação desfeita de valor v dá a linha 1 / v, e o rascunho fica 2 / X − v. A instituição
guarda a folha com a aprovação.

**(a) As pernas a débito que não são da conta do principal.** Vale para as transações de
liberação do trimestre, qualquer que seja a data da perna a débito. Quantidade 0. A linha
cobre o `above` da primeira parte do consignado paga a mais e o `suspense` a débito do
resíduo da CCB. A consulta falha quando uma transação de liberação não tem débito numa conta
do principal conhecida. Sem essa cláusula, um prefixo que falta tiraria o principal inteiro do
08, sem recusa. Ficam fora `FEE_SETTLEMENT`, `FEE_REFUND`, `ON_HOLD`, `RELEASE`, `BLOCK` e
`UNBLOCK`.

**(b) O resto de consignado cancelado.** Só o ajuste de motivo
`disbursement_remainder_cancelled`. Quantidade 0. O motivo se lê no banco do Lender, por
consulta só de leitura a `consignado_compensating_adjustment_operation`. A transação do
Midaz leva só `correlationId`, `loanAccountId` e `requestId`. A `correlationId` é `compadj:`
mais o UUID v5 da referência do ajuste. Nunca una pela referência crua: ela só aparece na
descrição da transação. A junção passa por `ledger_posting_receipts` ou pela chave derivada,
que o script calcula. O `loanAccountId` vem da metadata da transação, porque a tabela do
Lender guarda o número do contrato. A linha entra só quando o `created_at` do ajuste (dia de
São Paulo) cai no trimestre gerado. Um ajuste sem recibo, sem `posted` e sem transação não foi
lançado e não entra.

- A consulta falha, e nomeia a linha, quando um ajuste com recibo ou com histórico `posted`
  não tem transação no Midaz. Ela falha também quando a transação não debita a conta
  `below` do ajuste ou não credita a conta `suspense` dele: basta faltar um dos dois.
- Num ajuste de antes da migração 000302, a conta `suspense` não está gravada. O crédito vale
  na designação `suspense` do tenant, ou em `suspensao-brl` quando a API responde 404, ou na
  conta de outro ajuste do mesmo contrato. Senão a consulta falha, e quem aprova revisa a
  linha à mão e registra o resultado com a aprovação.
- Num contrato novo de refinanciamento, a quitação não saca do resto cancelado desde a
  v4.7.0 do Lender. A consulta falha, e nomeia a linha, quando o cancelamento é anterior à
  troca do mesmo contrato novo.
- O acerto da mesa contra o resto (`refinance_payoff_short_settled_residual`) não lança nada
  no Midaz. Ele cobriu uma dívida que o refinanciamento quitou, e por isso essa parte conta no
  08. A linha (b) é o cancelado menos a soma dos acertos. Exemplo: liberação de 10.000,00,
  troco de 3.000,00, o Dataprev pagou 6.000,00 de uma quitação de 6.300,00, resto cancelado de
  1.000,00 e acerto de 300,00. A linha (b) é 700,00, e o 08 fica em 9.300,00. Se a mesa cobra
  os 300,00 do tomador, a linha é 1.000,00 e o 08 fica em 9.000,00.
- Um ajuste de liberação de um trimestre anterior vai à lista de retificação, como fato
  posterior, e nunca à folha.
- A API e os erros do Lender chamam esse resto de "resíduo da CCB". Neste texto, "resíduo" é só
  a perna de `suspense` da liberação. Com o time do Lender, diga "resto cancelado".

**(c) A liberação desfeita.** Use só se o Banco Central disser que a liberação desfeita não
conta. É uma linha por `loanAccountId` cuja liberação e cujo desfazimento caem no trimestre.
Quantidade 1. O valor é o que a liberação ainda tem depois das linhas (a) e (b). Um
desfazimento sem `loanAccountId` faz a consulta falhar, e nunca some.

**(d) As tarifas de empréstimo cobradas à parte.** É uma lista assinada pelo cliente. Cada
tarifa leva o canal e o trimestre do empréstimo. Quantidade 0.

**(e) O refinanciamento pelo troco.** Use só se o Banco Central disser que conta só o troco.
É uma linha por contrato de refinanciamento cuja liberação cai no trimestre. Quantidade 0. O
valor é a liberação, menos a linha (b) do mesmo contrato, menos o troco creditado ao tomador.
O valor vem do troco. A quitação do contrato antigo, com os acertos, só confere o valor. A
linha trata a portabilidade recebida como o refinanciamento. Exemplo: liberação de 10.000,00,
troco de 1.000,00 e linha (b) de 500,00 dão a linha (e) de 8.500,00. O 08 do rascunho fica
em 10.000,00 − 500,00 − 8.500,00 = 1.000,00, o troco. Quando a liberação menos a linha (b)
menos o troco difere da quitação mais os acertos, a consulta nomeia o contrato a quem aprova
e não falha. A linha (e) desse contrato só vale depois da decisão. Um refinanciamento fora do
consignado do Lender não tem fonte: a linha (e) dele é uma lista assinada pelo cliente, como
a linha (d).

A folha traz desde a primeira versão a linha (c) e a linha (e). Elas ficam sem uso até o
Banco Central responder.

### O crédito rotativo e o Lender

Os acréscimos do saldo usado do rotativo se declaram como diz "Como o Reporter conta". Um
acréscimo sem saque só toca a OPEINTRA 10 (leitura nossa). O saque com cartão sobre o limite
de crédito, num cartão consignado por exemplo, conta no TRANSOPA 08, um por saque (FAQ 6.4.6 e
6.4.7, M p.31), e também no 01 quando é na rede da instituição (FAQ 6.4.12, M p.32). Ele não
conta na função S do ESTATCRT (FAQ 5.1.1, M p.29).

O Lender não debita conta de depósito do cliente. Os juros e as tarifas do Lender vão à
OPEINTRA 09 pelo razão só quando outra transação debita a parcela da conta do cliente: a perna
que credita a receita de juros ou de tarifa nessa transação leva o papel `tarifa`. Senão,
declare a 09 deles em `intrabancariasDeclaradas`. Um ou outro, nunca os dois.

### Tomadores cuja liberação não conta como uso do canal remoto (USUREMOT)

O Lender não credita conta de cliente na liberação, e por isso ela não faz usuário pelo
razão. O mesmo vale para a liberação fora do Lender cuja perna `principal` não credita conta
de cliente: o crédito em `@external`, ou a liberação numa conta da casa com repasse. A
liberação que credita uma conta de cliente faz o titular dessa conta usuário do canal, como
qualquer transação do TRANSOPA. Os outros tomadores, quando não fizeram outra transação no
canal, vão em `usuariosDeclarados`. A conta do empréstimo não é conta usada no canal.

**Quem a transação faz usuário.** A transação de produto contado faz usuário o pagador (a
conta da perna de origem) quando a transação tem uma perna de crédito de rota de operação com
papel `principal`. A transação só de tarifa ou de retenção, a recebida e a de rota de papel
`fora` (como a devolução de Pix numa rota própria de papel `fora`) não fazem ninguém usuário,
como no TRANSOPA. A perna sem rota de operação também conta: é a ponte de uma transferência
entre ledgers num ledger que não valida rotas, e as guardas já recusam toda outra perna sem rota.
A ponte de um ledger que valida rotas leva a rota `fora`, e o pagador do grupo conta do mesmo modo
(leitura nossa): a consulta `rotas_de_ponte` lê as rotas das pernas da conta externa de um grupo, e
a lista `rotas_sem_papel_principal` não as leva. A exceção é da perna, não da rota. No Midaz, a
rota de ponte não leva outro lançamento contábil, e um ledger que valida rotas recusa toda outra
perna nela (leitura nossa): ali as consultas da exceção não devolvem linha. Elas ficam para o
ledger que não valida rotas, onde outro crédito pode levar o id da rota da ponte, e o resultado é
o mesmo nos dois modos. Duas consultas leem, por perna, o crédito que não é de ponte e usa uma
rota de ponte de papel `retencao`, `tarifa` ou `fora`: o da conta externa fora de grupo e o de outra
conta. `uso_lido` os tira pelo `id` da perna. Esses créditos não fazem usuário, e o pagador da
ponte conta. Se a rota da ponte tem papel `principal`, nada sai: o papel já é do crédito que
conta.

**Quem só resgatou.** O usuário é o titular que fez a operação no canal, e o produto 06 conta
só o que o cliente fez ou pediu (M p.7 e 8; FAQ 6.4.19, M p.33). No resgate, a perna de origem é a
conta da aplicação, e o USUREMOT lê o titular dela só se o tipo da conta é `cliente`. Se a
conta da aplicação não é `cliente`, o titular que só resgatou no canal não entra pelo razão:
declare-o em `usuariosDeclarados`, com `origem`, quando os dados de canal do cliente o
mostram e a base não.

**As duas leituras.** A nota (2) do USUREMOT conta as contas que o titular usa (M p.8), e a nota (3)
conta a PJ por conta, "ainda que mais de um usuário tenha acesso" (M p.8; FAQ 5.2.2,
M p.30). Os campos de Home e de Office Banking também pedem "pelo menos uma operação por
conta PJ" (M p.8). Essas regras contam contas.
Para o tomador sem conta no canal, a decisão de 20/12/2026 é leitura nossa:

1. Leitura literal: o tomador sem conta no canal conta zero.
2. Pelo fim da estatística: um por pessoa PF e um por empresa PJ, por canal remoto no
   trimestre, com um empréstimo ou com dois. **Esta é a leitura adotada.**

Quem aprova pode tirar a lista dos tomadores de `usuariosDeclarados`. Isso volta à leitura
literal.

**A lista no mapeamento.** Antes da geração final, escreva em `usuariosDeclarados` a lista
dos tomadores cuja liberação o razão não conta como uso do canal e que não fizeram outra
transação nele, por canal remoto (`01` é `mobile`, `03` é `internet`; o 08 não faz usuário
remoto, leitura nossa, veja a seção "Canal") e por pessoa. O tomador que nunca usou o canal não
é usuário na leitura literal (FAQ 5.2.2, M p.30). Cada linha é a base do cliente mais a lista
que a implantação entrega, sem:

- todo tomador que os dados de canal do cliente já contam por uma conta contada, como titular
  ou como cotitular;
- quem o cliente já declarou à mão, como usuário ou como cotitular (quem só fez operação
  que o razão não grava, por exemplo).

A lista só testa o titular. O cotitular declarado é um número por canal e pessoa, e não uma
lista de pessoas. Por isso o cliente tira da lista, à mão, os casos acima. Exemplo: o cotitular
que sozinho usou uma conta conjunta e também é tomador não é o titular e não foi declarado
(padrão 1, declarado 0). A lista o mostra, e ele sai da lista.

A implantação entrega junto a saída dos tomadores que a lista excluiu por serem titulares de
uma conta contada, cada um com a conta. Ela serve ao caso inverso: só o cotitular usou uma
conta conjunta contada, e o titular tomador não movimentou a conta, não usou outra conta
contada no mesmo canal remoto e não foi declarado. O padrão contou só o cotitular. O cliente
confere cada tomador dessa saída com os dados de canal. Se só o cotitular usou a conta, ele
declara o titular em `usuariosDeclarados.quantidade`, com `origem`, nunca em `cotitulares`, e
a chave soma 2. Se o titular usou, ele tira o tomador da saída.

Uma rodada nova da lista substitui a anterior e nunca soma de novo.

**Quem é o tomador.** No Lender, o tomador é o titular da conta do principal no CRM. A conta
é a do prefixo do plano mais o `loanAccountId` da metadata da transação, sem hífens e em
minúsculas (veja "O Lender: papel, eventos e pré-condições"). Num plano antigo com a conta
do principal compartilhada, que não tem titular, o tomador vem dos contratos do Lender:
contrato, versão de produto e titular, unidos pelo `loanAccountId`. Fora do Lender, o tomador
é o titular, no CRM, da conta de empréstimo debitada. Há duas formas:

1. Uma conta de empréstimo por contrato, com titular, listada conta a conta. Uma conta de
   empréstimo sem titular faz a lista falhar.
2. Uma exportação do cliente (contrato e titular), unida por uma chave de metadata que ele
   grava em cada liberação, com a lista das contas de empréstimo que essas liberações debitam,
   inclusive a conta da casa sem titular. Aqui a lista não falha por conta sem titular, porque
   o titular vem da exportação.

A lista falha quando uma liberação do trimestre que não faz usuário pelo razão não resolve o
tomador. Num conglomerado, as listas das organizações se juntam pela pessoa (CPF ou CNPJ do
titular, no CRM de cada organização) antes da soma. O teste "ainda não conta naquele canal"
roda contra os usuários de todas as organizações que o mapeamento lê.

### As contas `deposit` do Lender

O Lender cria as suas contas de natureza credora com o tipo `deposit`. O valor de `contas_ativas`
é por **tipo** de conta, nunca por conta. Quando as contas do Lender dividem o tipo `deposit`
com as contas dos clientes, a instituição lista `deposit` como `cliente`. Uma conta do Lender
que uma perna contada alcança é então lida como cliente. Sem titular, ela recusa a geração.
Com titular, ela é contada. As prévias de `tipos_de_conta` e de `contas_sem_titular` leem as
contas ativas da organização, tenham operado ou não no trimestre. Leia as duas antes de cada
geração. A recusa de um tipo não listado (RPT-0285) não escreve o valor do tipo, e a prévia de
`tipos_de_conta` é onde a instituição o vê.

## Canal

O Midaz não guarda por qual canal a operação entrou. O mapeamento diz de onde o canal vem:
a coluna `sub_type` ou `scheme` da transação, a metadata que a instituição preenche, ou a
própria rota (só se as rotas forem separadas por canal). Um valor fixo serve só para a
instituição que tem um canal. O canal remoto dos usuários segue a mesma regra. A tabela de
canais (01 a 08 e 99, em vigor a partir de 01/04/2027, M p.17) está no contrato.

O canal é o ponto de contato efetivo entre o cliente e a instituição, e a FAQ 6.4.22 (M p.33)
manda dar preferência à opção mais específica. O aplicativo da instituição é o 01, e o
site dela no navegador é o 03 (M p.17), mesmo quando o sistema chama o Midaz por API. O 08 é a
integração sistêmica por API (M p.17): o parceiro BaaS, o iniciador, o Open Finance. Leitura
nossa: o ERP de um cliente PJ que lança pelo sistema dele também é 08. A instituição chama
o Midaz por API, e o aplicativo dela também. Se o mapeamento grava "api" em toda transação, o
TRANSOPA põe tudo no 08 e nada recusa. Por isso a instituição que tem aplicativo ou site
próprio grava o canal deles (01 ou 03) nas transações desses canais.

**O canal dos usuários (USUREMOT).** Só o 01 (`mobile`) e o 03 (`internet`) fazem usuário
remoto nesta referência, e o 08 vai a `fora`. Isto é leitura nossa. O campo conta o usuário
com acesso à conta por computador pessoal ou telefone móvel (M p.7), e as notas (4) a (6)
falam do canal "que a instituição disponibiliza aos seus clientes" (M p.9). O aplicativo do
parceiro BaaS e o Open Finance estão no 08 (M p.17) e não são canal da instituição. A outra
leitura conta esses usuários, e o manual não diz qual vale. Quem aprova escolhe: para adotar a
outra leitura, declare o usuário do BaaS em `usuariosDeclarados`, com `origem`. Numa
instituição que só opera BaaS, a leitura nossa deixa o USUREMOT só com o cabeçalho. Também é
leitura nossa pôr o usuário que entra pelo navegador do celular no 03 (`internet`): o 03 da
M p.17 inclui o celular, mas a nota (4) fala de computador pessoal (M p.9).

Pela FAQ 6.4.22 (M p.33), vale o ponto de contato efetivo entre o cliente e a instituição. Se o
aplicativo com a marca da instituição, feito pelo parceiro BaaS, é esse ponto, ele pode ir ao
01 ou ao 03, no TRANSOPA e no USUREMOT, e não ao 08. É leitura nossa, e quem aprova decide: o
mapeamento grava o canal que ele escolher.

O campo Canal de Acesso do TRANSOPA (M p.14) ainda diz "01 a 08". A tabela da M p.16 (vigência
até 31/03/2027) também não tem o 99, e a nota 1 dela manda ao 05 os casos que hoje vão no 99.
Por isso a geração recusa o 99 quando a data de geração é anterior a 01/04/2027, e pede o 05.
A partir de 01/04/2027 o 99 vale em qualquer trimestre. O conferidor independente avisa, sem
recusar, o 99 numa data-base até 2026-12. Se o ASPB009 recusar o 99 nessa data-base, o Banco
Central ainda não respondeu como o CRD escolhe a tabela (leitura nossa: a data de geração
decide). Troque então o canal dessas linhas para 05 e gere de novo.

O acesso ATM depende do canal (M p.19): é 04 em todo canal fora do caixa eletrônico, e é 01, 02
ou 03 no canal 06. Com um bloco de canal, a consulta `operacoes_trimestre` calcula o acesso de cada
linha pelo canal dela: o canal 06 leva o código de acesso da instituição, e todo outro canal leva
04. Troque o valor de fábrica `ESCREVA-O-ACESSO-ATM` pelo código da instituição (01, 02 ou 03),
uma vez só. Enquanto ele não muda, a geração recusa a linha do canal 06; sem linha no canal 06,
ela gera. Um código só para todas as linhas do canal 06 é leitura nossa. Declare em
`operacoesDeclaradas` só as operações do canal 06 que a base não lê. A operação que a base
lê no canal 06 já sai com o código da instituição, e o declarado se soma a ela: declará-la de
novo com outro código conta duas vezes. Separar dois tipos que a base lê (01 e 03) é lacuna
declarada: um `nin` na consulta que lê o canal tira também as linhas das intrabancárias e, na
leitura por metadata, para a geração. Use um código só e leve a separação ao Banco Central.
Sem bloco de canal, `acessoAtm` é uma resposta, com um valor para todas as linhas: serve só se
toda operação entra pelo mesmo canal.

O canal 06 é só o caixa da rede de atendimento da instituição: os terminais próprios e os de
terceiros contratados em outsourcing (M p.19, notas 4 e 5), os mesmos que `caixasEletronicos`
declara. O terminal aberto de outro dono não é dela, ainda que o cliente a use (FAQ 6.3.4,
M p.30). A FAQ 6.4.12 manda somar no 01 todo saque com cartão, menos os das redes
internacionais, mas a FAQ 6.4.21 manda a rede de outro dono ao proprietário do terminal. Esta
referência segue a FAQ 6.4.21, porque ela trata do caso e nomeia quem informa (leitura nossa).
Por isso o saque em rede de outro dono não vai ao canal 06: ele sai do TRANSOPA (veja "A tabela
de classificação").

### As três formas do canal

Nenhuma forma é o padrão: a instituição escolhe uma. As três recusam a geração (RPT-0285)
quando uma transação de produto do trimestre (a que o filtro de produto mantém) não tem canal
ou tem um valor que o mapeamento não lista. A tarifa e o Pix recebido, que o filtro de produto
tira, não têm canal e geram.

- **Coluna** (bloco `canal-coluna`). O valor cru está na coluna `sub_type` da transação (valores
  em minúscula) ou na coluna `scheme` (valores em maiúscula). É a forma recomendada para quem
  cria as próprias transações. Ela agrupa no PostgreSQL e custa o mesmo que a leitura sem canal.
- **Metadado** (bloco `canal-metadado`). O valor está em `metadata.canal` da transação, na
  coleção `transaction` do MongoDB do Midaz (`midaz_transaction_mongodb`). Serve até cerca de um
  milhão de transações no trimestre, mas só com o teto de linhas da fonte subido. A leitura do
  PostgreSQL traz uma linha por grupo de perna: no mínimo duas por transação (débito e
  crédito), três com uma perna de tarifa. O teto conta essas linhas. Acima dele (padrão 150.000,
  `DATASOURCE_DEFAULT_ROW_CEILING`, ou `rowCeiling` da fonte) a geração recusa com RPT-0161. No
  padrão, isso dá cerca de 75.000 transações de duas pernas. Dimensione o teto por esse número.
  A coleção `transaction` não tem organização: marque-a
  como compartilhada no escopo da instituição. A junção por `transaction_id` e `entity_id`
  mantém a leitura dentro da organização. Troque `canal` pelo nome da chave que a instituição
  grava.
- **Rota** (bloco `canal-rota`). O canal vem da rota da transação. Serve só a quem tem rotas por
  canal. Com rotas por fluxo, como as dos trilhos da Lerian, todo Pix cai num canal só, sem recusa,
  e o resultado sai errado. **Este manual proíbe a forma por rota nesse caso.**

O `sub_type` também é usado pelo Tracer. Um valor que o Tracer precisa não muda por causa do
6209: a instituição que já grava `sub_type` para o Tracer escreve esses valores no `case` do
canal, ou usa outra forma.

Cada bloco abaixo troca as consultas que ele traz. Os comentários dizem o que a instituição
escreve: os valores crus da coluna, o nome da chave ou os ids das rotas.

**Bloco `canal-coluna`.**

```yaml
# bloco canal-coluna
# O canal vem da coluna da transação. A instituição escreve, em cada `case` do canal, cada valor
# cru dela e o código do canal; a tarifa e o Pix recebido não precisam de canal.
queries:
  # ---------------------------------------------------------------- razão
  # Só a transação aprovada que não desfaz outra nem foi desfeita. O valor cru do canal está em
  # `transaction.sub_type` (minúscula). Se a instituição o grava em `transaction.scheme`
  # (maiúscula), troque `sub_type` por `scheme` aqui, em `liberacoes_lidas` e em `uso_lido` (as
  # três leituras leem a coluna) e escreva os valores em maiúscula no `case` de `lancamentos`, de
  # `uso_lido`, de `operacoes_por_mes`, de `liberacoes_trimestre`, de `uso_por_mes` e de
  # `uso_de_liberacoes`. O razão leva o canal preenchido, sem código: a tarifa e o Pix recebido
  # não têm canal e precisam gerar.
  - name: lancamentos
    description: Os lançamentos do trimestre, somados por rota.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns:
          situacao: status
          estornaDe: parent_transaction_id
          rotaTransacao: route_id
          canalCru: sub_type
        type: inner
      - table: transaction  # anti-junção: esta transação foi desfeita?
        match: {transaction_id: parent_transaction_id}
        columns: {estornadaPor: parent_transaction_id}  # nunca {estornadaPor: id}: 38 s contra 6 s
    derive:
      - {as: mes, from: created_at, apply: month}
      # Preenche o canal antes do agrupamento: `sub_type` e `scheme` podem ser nulos, e o
      # agrupamento do motor recusa chave de grupo vazia. O valor que a instituição lista fica, e
      # o vazio ou o não listado vira `semCanal`. Escreva aqui os mesmos valores do `case` do
      # código: ele recusa `semCanal`, só nas linhas de produto; a tarifa e o Pix recebido geram
      # sem canal. Esta leitura não mapeia código nenhum.
    compute:
      - as: canalBruto
        case:
          column: canalCru
          when:
            "app": {column: canalCru}
            "internet": {column: canalCru}
          otherwise: {constant: semCanal}
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: balance_affected, operator: eq, values: [true]}
      - {field: asset_code, operator: eq, values: [BRL]}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: situacao, operator: eq, values: [APPROVED]}
      - field: type
        operator: nin
        values:
        - ON_HOLD
        - RELEASE
        - BLOCK
        - UNBLOCK
        - FEE_SETTLEMENT
        - FEE_REFUND
      - {field: route_id, operator: notNull}
      - {field: estornaDe, operator: isNull}
      - {field: estornadaPor, operator: isNull}
    aggregate:
      groupBy: [mes, rotaTransacao, route_id, canalBruto, type, direction]
      measures:
        - {as: transacoes, fn: countDistinct, of: transaction_id}
        - {as: linhas, fn: count, of: id}
        - {as: valor, fn: sum, of: amount}
  # ------------------------------------------------------- liberações do empréstimo (produto 08)
  # Uma linha por perna de crédito das transações de empréstimo, com os mesmos filtros de
  # `lancamentos`. É leitura de tabela para que a lista de contas ativas possa filtrar por
  # `account_id`.
  - name: liberacoes_lidas
    description: As pernas de crédito das transações de empréstimo do trimestre, uma linha por
      perna.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns:
          situacao: status
          estornaDe: parent_transaction_id
          rotaTransacao: route_id
          canalBruto: sub_type
        type: inner
      - table: transaction  # anti-junção: esta transação foi desfeita?
        match: {transaction_id: parent_transaction_id}
        columns: {estornadaPor: parent_transaction_id}
    derive:
      - {as: mes, from: created_at, apply: month}
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: balance_affected, operator: eq, values: [true]}
      - {field: asset_code, operator: eq, values: [BRL]}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: situacao, operator: eq, values: [APPROVED]}
      - field: type
        operator: nin
        values:
        - ON_HOLD
        - RELEASE
        - BLOCK
        - UNBLOCK
        - FEE_SETTLEMENT
        - FEE_REFUND
      - {field: route_id, operator: notNull}
      - {field: estornaDe, operator: isNull}
      - {field: estornadaPor, operator: isNull}
      - {field: type, operator: in, values: [CREDIT, OVERDRAFT]}
      - {field: direction, operator: eq, values: [credit]}
      - field: rotaTransacao
        operator: in
        values:
        - query: rotas_de_emprestimo
          column: entity_id
    select: [id, transaction_id, route_id, account_id, type, mes, amount, rotaTransacao, canalBruto]
  # ---------------------------------------------------------------- USUREMOT
  # Quem usou o canal: o pagador de toda transação que conta (a perna de origem, DEBIT, da mesma
  # transação, sem filtro de data nela: o débito de uma operação em duas fases leva a data da
  # reserva) e a conta de cliente creditada pela perna `principal` de uma liberação de
  # empréstimo. O canal preenchido entra aqui, como em `lancamentos`; o `case` do código fica em
  # `uso_por_mes`. A transação conta pelo crédito da perna cuja rota de operação tem o papel
  # `principal`: a transação só de tarifa, a recebida e a de rota `fora` não fazem ninguém
  # usuário (como em `partes_por_produto`). O filtro `route_id nin rotas_sem_papel_principal`
  # exclui a perna de papel `retencao`, `tarifa` ou `fora` e mantém a perna sem rota de operação:
  # numa transferência entre ledgers, o crédito da parte de origem é o da ponte, que não tem
  # rota de operação num ledger que não valida rotas. As guardas de `lancamentos_sem_rota` e de
  # `pernas_externas_sem_rota` já recusam toda perna sem rota que não seja a ponte de um grupo. O
  # filtro `id nin` tira a perna que não é de ponte e usa a rota de uma ponte de papel não
  # principal. Num ledger que valida rotas ele não tira linha (o Midaz recusa essa perna); fica
  # para o ledger que não valida rotas. O papel não entra no `groupBy`: o motor recusa agrupar por
  # coluna que falta em alguma linha, e a ponte não tem rota.
  - name: uso_lido
    description: Os créditos do trimestre com a conta da perna de origem da mesma transação, por
      rota e mês.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns:
          situacao: status
          estornaDe: parent_transaction_id
          rotaTransacao: route_id
          canalCru: sub_type
        type: inner
      - table: transaction  # anti-junção: esta transação foi desfeita?
        match: {transaction_id: parent_transaction_id}
        columns: {estornadaPor: parent_transaction_id}
      - table: operation
        match: {transaction_id: transaction_id}
        columns: {contaCliente: account_id, tipoOrigem: type, ladoOrigem: direction}
        type: inner
    derive:
      - {as: mes, from: created_at, apply: month}
      # Preenche o canal antes do agrupamento: `sub_type` e `scheme` podem ser nulos, e o
      # agrupamento do motor recusa chave de grupo vazia. O valor que a instituição lista fica, e
      # o vazio ou o não listado vira `semCanal`. Escreva aqui os mesmos valores do `case` do
      # código: ele recusa `semCanal`, só nas linhas de produto; a tarifa e o Pix recebido geram
      # sem canal. Esta leitura não mapeia código nenhum.
    compute:
      - as: canalBruto
        case:
          column: canalCru
          when:
            "app": {column: canalCru}
            "internet": {column: canalCru}
          otherwise: {constant: semCanal}
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: balance_affected, operator: eq, values: [true]}
      - {field: asset_code, operator: eq, values: [BRL]}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: situacao, operator: eq, values: [APPROVED]}
      - {field: estornaDe, operator: isNull}
      - {field: estornadaPor, operator: isNull}
      - field: route_id
        operator: nin
        values:
        - query: rotas_sem_papel_principal
          column: entity_id
      - field: id
        operator: nin
        values:
        - query: pernas_comuns_em_rota_de_ponte
          column: id
        - query: pernas_externas_fora_de_grupo_em_rota_de_ponte
          column: id
      - {field: type, operator: eq, values: [CREDIT]}
      - {field: tipoOrigem, operator: eq, values: [DEBIT]}
      - {field: ladoOrigem, operator: eq, values: [debit]}
    aggregate:
      groupBy: [contaCliente, rotaTransacao, canalBruto, mes]
      measures:
        - {as: transacoes, fn: countDistinct, of: transaction_id}
  - name: operacoes_por_mes
    from: operacoes_por_perna
      # Troque os valores da instituição pelos códigos do canal (01 a 08, 99). O `case` age só
      # nas linhas que o filtro de produto mantém. Valor que ele não lista para a geração e a
      # mensagem nomeia esta consulta e a coluna `canalBruto`.
    compute:
      - as: canal
        case:
          column: canalBruto
          when:
            "app": {constant: "01"}
            "internet": {constant: "03"}
          otherwise: refuse
    filters:
      - {field: produto, operator: nin, values: [fora]}
    aggregate:
      groupBy: [canal, produto, mes]
      measures:
        - {as: quantidade, fn: sum, of: quantidadeDoProduto}
        - {as: valor, fn: sum, of: valorDoProduto}
  # O 08 do trimestre: uma transação conta uma vez, qualquer que seja o número de pernas.
  - name: liberacoes_trimestre
    description: As liberações de empréstimo do trimestre, no produto 08.
    from: liberacoes
    compute:
      - as: produto
        case:
          column: metadata.cadoc6209Emprestimo
          when: {bruto: {constant: "08"}, liquido: {constant: "08"}}
          otherwise: refuse
      - as: canal
        case:
          column: canalBruto
          when:
            "app": {constant: "01"}
            "internet": {constant: "03"}
          otherwise: refuse
    aggregate:
      groupBy: [canal, produto]
      measures:
        - {as: quantidade, fn: countDistinct, of: transaction_id}
        - {as: valor, fn: sum, of: valorDaLiberacao}
  # As operações por mês, com o 08 do trimestre na abertura: o total do trimestre abre com as
  # liberações. O canal vai no `groupBy` (o mês fica por último: o total corrente anda pelo
  # mês) e no `match` da abertura. O console mostra uma consulta com `running` só para leitura:
  # grave este bloco pela API do mapeamento, nunca pelo editor.
  - name: operacoes_com_liberacoes
    from: operacoes_por_mes
    aggregate:
      groupBy: [canal, produto, mes]
      measures:
        - {as: quantidadeDoMes, fn: sum, of: quantidade}
        - {as: valorDoMes, fn: sum, of: valor}
      running:
        - as: quantidadeAcumulada
          of: quantidadeDoMes
          along: mes
          span:
            parameter: dataBase
            of: semester
          opening:
            query: liberacoes_trimestre
            match:
              canal: canal
              produto: produto
            column: quantidade
        - as: valorAcumulado
          of: valorDoMes
          along: mes
          span:
            parameter: dataBase
            of: semester
          opening:
            query: liberacoes_trimestre
            match:
              canal: canal
              produto: produto
            column: valor
  - name: operacoes_trimestre
    from: operacoes_com_liberacoes
    # O acesso ATM sai do canal de cada linha (M p.19): o canal 06 leva o código de acesso da
    # instituição, e todo outro canal leva 04. Troque `ESCREVA-O-ACESSO-ATM` pelo código da
    # instituição (01, 02 ou 03), uma vez só: um código para o canal 06 inteiro é leitura
    # nossa. A operação que a base lê no canal 06 já sai com esse código, e o declarado em
    # `operacoesDeclaradas` se soma a ela: declare lá só o que a base não lê, ou conta duas
    # vezes. Separar dois tipos que a base lê (01 e 03) é lacuna declarada: um `nin` na consulta
    # que lê o canal tira também as linhas das intrabancárias e, na leitura por metadata, para a
    # geração. Use um código só e leve a separação ao Banco Central. Enquanto o valor é o de
    # fábrica, a geração recusa a linha do canal 06; sem linha no canal 06 ela gera.
    compute:
      - as: acessoAtm
        case:
          column: canal
          when:
            "06": {constant: ESCREVA-O-ACESSO-ATM}
          otherwise: {constant: "04"}
    filters:
      - {field: mes, operator: eq, values: [{parameter: dataBase}]}
    aggregate:
      groupBy: [canal, acessoAtm, produto]
      measures:
        - {as: quantidade, fn: sum, of: quantidadeAcumulada}
        - {as: valor, fn: sum, of: valorAcumulado}
  # Segundo passo: o produto da rota. A transação de produto `fora` (tarifa, Pix recebido) não
  # faz usuário.
  - name: uso_por_mes
    from: uso_com_rota
    compute:
      - as: produto
        case:
          column: metadata.cadoc6209Produto
          when:
            "01": {constant: "01"}
            "02": {constant: "02"}
            "03": {constant: "03"}
            "04": {constant: "04"}
            "06": {constant: "06"}
            "09": {constant: "09"}
            "10": {constant: "10"}
            fora: {constant: fora}
          otherwise: refuse
      - as: canal
        case:
          column: canalBruto
          when:
            "app": {constant: "01"}
            "internet": {constant: "03"}
          otherwise: refuse
    filters:
      - {field: produto, operator: nin, values: [fora]}
    aggregate:
      groupBy: [contaCliente, canal, mes]
      measures:
        - {as: transacoesDoMes, fn: sum, of: transacoes}
  # A liberação de empréstimo: a conta de cliente creditada pela perna `principal`. A liberação
  # do Lender não credita conta de cliente e não faz usuário.
  - name: uso_de_liberacoes
    description: As contas de cliente creditadas pela perna principal das liberações do trimestre.
    from: liberacoes
    compute:
      - as: canal
        case:
          column: canalBruto
          when:
            "app": {constant: "01"}
            "internet": {constant: "03"}
          otherwise: refuse
    filters:
      - {field: papel, operator: eq, values: [principal]}
    aggregate:
      groupBy: [account_id, canal]
      measures:
        - {as: transacoes, fn: countDistinct, of: transaction_id}
  # As contas por mês, com as liberações do trimestre na abertura, como a 09 e o 08.
  - name: uso_com_liberacoes
    from: uso_por_mes
    aggregate:
      groupBy: [contaCliente, canal, mes]
      measures:
        - {as: transacoesNoMes, fn: sum, of: transacoesDoMes}
      running:
        - as: transacoesAcumuladas
          of: transacoesNoMes
          along: mes
          span:
            parameter: dataBase
            of: semester
          opening:
            query: uso_de_liberacoes
            match:
              contaCliente: account_id
              canal: canal
            column: transacoes
  - name: uso_por_conta
    description: As contas que operaram no trimestre, uma linha por conta e canal.
    from: uso_com_liberacoes
    filters:
      - {field: mes, operator: eq, values: [{parameter: dataBase}]}
    aggregate:
      groupBy: [contaCliente, canal]
      measures:
        - {as: transacoes, fn: sum, of: transacoesAcumuladas}
  - name: usuarios_titulares
    from: uso_com_titular
    compute:
      - as: pessoa
        case:
          column: type
          when:
            NATURAL_PERSON: {constant: PF}
            LEGAL_PERSON: {constant: PJ}
          otherwise: refuse
      - as: canalRemoto
        case:
          column: canal
          when:
            "01": {constant: "mobile"}
            "02": {constant: "fora"}
            "03": {constant: "internet"}
            "04": {constant: "fora"}
            "05": {constant: "fora"}
            "06": {constant: "fora"}
            "07": {constant: "fora"}
            "08": {constant: "fora"}
            "99": {constant: "fora"}
          otherwise: refuse
    filters:
      - {field: tipoConta, operator: eq, values: [cliente]}
      - {field: canalRemoto, operator: nin, values: [fora]}
    aggregate:
      groupBy: [canalRemoto, pessoa]
      measures:
        - {as: quantidade, fn: count, of: contaCliente}
  # O cotitular é sempre de pessoa física: a chave constante `PF` casa com `pessoa`. O canal vem
  # da conta.
  - name: cotitulares_por_canal
    from: cotitular_por_conta
    compute:
      - as: pessoaConjunta
        case: {column: contaConjunta, when: {"-": {constant: PF}}, otherwise: {constant: PF}}
    join:
      - query: uso_por_conta
        match: {contaConjunta: contaCliente}
        type: inner
    aggregate:
      groupBy: [canal, pessoaConjunta]
      measures:
        - {as: cotitulares, fn: count, of: pessoaDoVinculo}
  # Leva o canal do cotitular ao acesso remoto, com os mesmos valores de `canalRemoto`.
  - name: cotitulares_por_uso
    from: cotitulares_por_canal
    compute:
      - as: canalConjunto
        case:
          column: canal
          when:
            "01": {constant: "mobile"}
            "02": {constant: "fora"}
            "03": {constant: "internet"}
            "04": {constant: "fora"}
            "05": {constant: "fora"}
            "06": {constant: "fora"}
            "07": {constant: "fora"}
            "08": {constant: "fora"}
            "99": {constant: "fora"}
          otherwise: refuse
    aggregate:
      groupBy: [canalConjunto, pessoaConjunta]
      measures:
        - {as: cotitulares, fn: sum, of: cotitulares}
  - name: usuarios_trimestre
    description: Os usuários do canal por tipo de pessoa, com o teto dos cotitulares do cadastro.
    from: usuarios_titulares
    join:
      - query: cotitulares_por_uso
        match: {canalRemoto: canalConjunto, pessoa: pessoaConjunta}

datasets:
  operacoes:
    fields:
      canal: {from: query, column: canal}
      acessoAtm: {from: query, column: acessoAtm}
  usuarios:
    fields:
      canalRemoto: {from: query, column: canalRemoto}
```

**Bloco `canal-metadado`.**

```yaml
# bloco canal-metadado
# O canal vem da metadata da transação: `metadata.canal`, na coleção `transaction` de
# `midaz_transaction_mongodb`. Cada leitura vira três consultas: a leitura por transação, a
# composição que junta o valor de `canal_da_transacao` e a que preenche o canal (`semCanal` onde
# falta) e, onde a leitura agrupa, agrupa. Marque a coleção `transaction` como compartilhada no
# escopo da instituição (ela não tem organização). A leitura traz uma linha por grupo de perna,
# no mínimo duas por transação, e o teto de linhas da fonte conta essas linhas: no padrão, cerca
# de 75.000 transações de duas pernas. Dimensione o teto por esse número. A prévia lê só
# consulta que lê uma tabela. Aqui a leitura dos lançamentos é uma composição: para ver os
# lançamentos por mês e por rota, abra a prévia de `lancamentos_por_transacao`, que lê a tabela.
queries:
  # Uma linha por grupo de perna, no mínimo duas por transação: `canal_da_transacao` lê a
  # metadata de cada transação e `lancamentos` a junta. O teto de linhas da fonte conta essas
  # linhas (padrão: cerca de 75.000 transações de duas pernas).
  - name: lancamentos_por_transacao
    description: Os lançamentos do trimestre, somados por rota e por transação.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns: {situacao: status, estornaDe: parent_transaction_id, rotaTransacao: route_id}
        type: inner
      - table: transaction  # anti-junção: esta transação foi desfeita?
        match: {transaction_id: parent_transaction_id}
        columns: {estornadaPor: parent_transaction_id}  # nunca {estornadaPor: id}: 38 s contra 6 s
    derive:
      - {as: mes, from: created_at, apply: month}
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: balance_affected, operator: eq, values: [true]}
      - {field: asset_code, operator: eq, values: [BRL]}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: situacao, operator: eq, values: [APPROVED]}
      - field: type
        operator: nin
        values:
        - ON_HOLD
        - RELEASE
        - BLOCK
        - UNBLOCK
        - FEE_SETTLEMENT
        - FEE_REFUND
      - {field: route_id, operator: notNull}
      - {field: estornaDe, operator: isNull}
      - {field: estornadaPor, operator: isNull}
    aggregate:
      groupBy: [mes, rotaTransacao, route_id, transaction_id, type, direction]
      measures:
        - {as: transacoes, fn: countDistinct, of: transaction_id}
        - {as: linhas, fn: count, of: id}
        - {as: valor, fn: sum, of: amount}
  # ---------------------------------------------------------------- razão
  # Só a transação aprovada que não desfaz outra nem foi desfeita. Junta o valor cru do canal. A
  # junção o deixa vazio na transação sem documento: o preenchimento e o agrupamento ficam na
  # consulta de baixo.
  - name: lancamentos_com_canal
    description: Os lançamentos do trimestre por transação, com o valor cru do canal da metadata.
    from: lancamentos_por_transacao
    join:
      - query: canal_da_transacao
        match: {transaction_id: transacaoDoCanal}
  # Preenche o canal de toda linha e agrupa por ele, nunca pelo cru: o valor que a instituição
  # lista fica, e o canal vazio ou que ela não lista vira `semCanal`. Troque os valores pelos
  # mesmos do `case` do código (a lista é a mesma). O `case` do código recusa `semCanal` depois
  # do filtro de produto.
  - name: lancamentos
    description: Os lançamentos do trimestre, somados por rota, com o canal da metadata preenchido.
    from: lancamentos_com_canal
    compute:
      - as: canalBruto
        case:
          column: canalCru
          when:
            "app": {column: canalCru}
            "internet": {column: canalCru}
          otherwise: {constant: semCanal}
    aggregate:
      groupBy: [mes, rotaTransacao, route_id, canalBruto, type, direction]
      measures:
        - {as: transacoes, fn: sum, of: transacoes}
        - {as: linhas, fn: sum, of: linhas}
        - {as: valor, fn: sum, of: valor}
  # ------------------------------------------------------- liberações do empréstimo (produto 08)
  # Uma linha por perna de crédito das transações de empréstimo, com os mesmos filtros de
  # `lancamentos`. É leitura de tabela para que a lista de contas ativas possa filtrar por
  # `account_id`.
  - name: liberacoes_por_transacao
    description: As pernas de crédito das transações de empréstimo do trimestre, uma linha por
      perna.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns: {situacao: status, estornaDe: parent_transaction_id, rotaTransacao: route_id}
        type: inner
      - table: transaction  # anti-junção: esta transação foi desfeita?
        match: {transaction_id: parent_transaction_id}
        columns: {estornadaPor: parent_transaction_id}
    derive:
      - {as: mes, from: created_at, apply: month}
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: balance_affected, operator: eq, values: [true]}
      - {field: asset_code, operator: eq, values: [BRL]}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: situacao, operator: eq, values: [APPROVED]}
      - field: type
        operator: nin
        values:
        - ON_HOLD
        - RELEASE
        - BLOCK
        - UNBLOCK
        - FEE_SETTLEMENT
        - FEE_REFUND
      - {field: route_id, operator: notNull}
      - {field: estornaDe, operator: isNull}
      - {field: estornadaPor, operator: isNull}
      - {field: type, operator: in, values: [CREDIT, OVERDRAFT]}
      - {field: direction, operator: eq, values: [credit]}
      - field: rotaTransacao
        operator: in
        values:
        - query: rotas_de_emprestimo
          column: entity_id
    select: [id, transaction_id, route_id, account_id, type, mes, amount, rotaTransacao]
  # Junta o valor cru do canal da metadata à perna da liberação. O preenchimento e o `case` do
  # código ficam nas consultas de baixo (`liberacoes_lidas` e `liberacoes_trimestre`).
  - name: liberacoes_com_canal
    description: As pernas de crédito das transações de empréstimo do trimestre, com o valor cru
      do canal.
    from: liberacoes_por_transacao
    join:
      - query: canal_da_transacao
        match: {transaction_id: transacaoDoCanal}
  # Preenche o canal de toda linha: o valor que a instituição lista fica, e o canal vazio ou que
  # ela não lista vira `semCanal`. Troque os valores pelos mesmos do `case` do código (a lista é
  # a mesma). O `case` do código, depois do filtro de produto, recusa `semCanal`; fora dele a
  # tarifa e o Pix recebido seguem sem canal.
  - name: liberacoes_lidas
    description: As pernas de crédito das transações de empréstimo do trimestre, com o canal
      preenchido.
    from: liberacoes_com_canal
    compute:
      - as: canalBruto
        case:
          column: canalCru
          when:
            "app": {column: canalCru}
            "internet": {column: canalCru}
          otherwise: {constant: semCanal}
  # Uma linha por transação e conta: `canal_da_transacao` lê o canal de cada transação e
  # `uso_lido` o junta.
  - name: uso_por_transacao
    description: Os créditos do trimestre com a conta da perna de origem da mesma transação, por
      rota e mês.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns: {situacao: status, estornaDe: parent_transaction_id, rotaTransacao: route_id}
        type: inner
      - table: transaction  # anti-junção: esta transação foi desfeita?
        match: {transaction_id: parent_transaction_id}
        columns: {estornadaPor: parent_transaction_id}
      - table: operation
        match: {transaction_id: transaction_id}
        columns: {contaCliente: account_id, tipoOrigem: type, ladoOrigem: direction}
        type: inner
    derive:
      - {as: mes, from: created_at, apply: month}
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: balance_affected, operator: eq, values: [true]}
      - {field: asset_code, operator: eq, values: [BRL]}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: situacao, operator: eq, values: [APPROVED]}
      - {field: estornaDe, operator: isNull}
      - {field: estornadaPor, operator: isNull}
      - field: route_id
        operator: nin
        values:
        - query: rotas_sem_papel_principal
          column: entity_id
      - field: id
        operator: nin
        values:
        - query: pernas_comuns_em_rota_de_ponte
          column: id
        - query: pernas_externas_fora_de_grupo_em_rota_de_ponte
          column: id
      - {field: type, operator: eq, values: [CREDIT]}
      - {field: tipoOrigem, operator: eq, values: [DEBIT]}
      - {field: ladoOrigem, operator: eq, values: [debit]}
    aggregate:
      groupBy: [contaCliente, rotaTransacao, transaction_id, mes]
      measures:
        - {as: transacoes, fn: countDistinct, of: transaction_id}
  # ---------------------------------------------------------------- USUREMOT
  # Quem usou o canal: o pagador de toda transação que conta (a perna de origem, DEBIT, da mesma
  # transação, sem filtro de data nela: o débito de uma operação em duas fases leva a data da
  # reserva) e a conta de cliente creditada pela perna `principal` de uma liberação de
  # empréstimo. A transação conta pelo crédito da perna cuja rota de operação tem o papel
  # `principal`: a transação só de tarifa, a recebida e a de rota `fora` não fazem ninguém
  # usuário (como em `partes_por_produto`). O filtro `route_id nin rotas_sem_papel_principal`
  # exclui a perna de papel `retencao`, `tarifa` ou `fora` e mantém a perna sem rota de operação:
  # numa transferência entre ledgers, o crédito da parte de origem é o da ponte, que não tem
  # rota de operação num ledger que não valida rotas. As guardas de `lancamentos_sem_rota` e de
  # `pernas_externas_sem_rota` já recusam toda perna sem rota que não seja a ponte de um grupo. O
  # filtro `id nin` tira a perna que não é de ponte e usa a rota de uma ponte de papel não
  # principal. Num ledger que valida rotas ele não tira linha (o Midaz recusa essa perna); fica
  # para o ledger que não valida rotas. O papel não entra no `groupBy`: o motor recusa agrupar por
  # coluna que falta em alguma linha, e a ponte não tem rota. O valor cru do canal entra aqui, como
  # em `lancamentos_com_canal`; o preenchimento e o agrupamento ficam na consulta de baixo.
  - name: uso_com_canal
    description: Os créditos do trimestre por transação, com o valor cru do canal da metadata.
    from: uso_por_transacao
    join:
      - query: canal_da_transacao
        match: {transaction_id: transacaoDoCanal}
  # Preenche o canal de toda linha e agrupa por ele, nunca pelo cru: o valor que a instituição
  # lista fica, e o canal vazio ou que ela não lista vira `semCanal`. Troque os valores pelos
  # mesmos do `case` do código (a lista é a mesma). O `case` do código recusa `semCanal` depois
  # do filtro de produto. O `case` do código fica em `uso_por_mes`.
  - name: uso_lido
    description: Os créditos do trimestre com a conta da perna de origem da mesma transação, por
      rota e mês.
    from: uso_com_canal
    compute:
      - as: canalBruto
        case:
          column: canalCru
          when:
            "app": {column: canalCru}
            "internet": {column: canalCru}
          otherwise: {constant: semCanal}
    aggregate:
      groupBy: [contaCliente, rotaTransacao, canalBruto, mes]
      measures:
        - {as: transacoes, fn: sum, of: transacoes}
  # Só as rotas de operação que uma perna do trimestre usa: uma rota sem uso não precisa de
  # chave.
  - name: pernas_classificadas
    description: O papel de cada rota de operação que uma perna do trimestre usa.
    dataSource: midaz_transaction_mongodb
    table: operationroute
    select: [entity_id, metadata.cadoc6209Papel]
    filters:
      - field: entity_id
        operator: in
        values:
        - query: lancamentos_por_transacao
          column: route_id
        - query: lancamentos_de_tarifa
          column: route_id
  # Só as contas que operaram. O valor `tipoConta` é por TIPO de conta (um `case` sobre
  # `account.type`), nunca por conta: a instituição lista aqui cada tipo do seu razão, como
  # `cliente` ou `fora`. Até lá a geração recusa e nomeia esta consulta e a coluna `type`, sem
  # escrever o valor; a prévia de `tipos_de_conta` mostra os tipos. O Lender cria as contas de
  # natureza crédito com o tipo `deposit`. Se elas dividem o tipo `deposit` com as contas de
  # cliente, a instituição lista `deposit` como `cliente`, e uma conta do Lender que uma perna
  # contada alcança passa a ser lida como conta de cliente: sem titular, a geração recusa; com
  # titular, ela é contada. As prévias de `tipos_de_conta` e de `contas_sem_titular` mostram essas
  # contas.
  - name: contas_ativas
    description: A conta de quem operou; o tipo separa conta de cliente de conta da instituição.
      Tipo não listado recusa.
    dataSource: midaz_onboarding
    table: account
    filters:
      - field: id
        operator: in
        values:
        - query: uso_por_transacao
          column: contaCliente
        - query: liberacoes_por_transacao
          column: account_id
    compute:
      - as: tipoConta
        case:
          column: type
          when:
            external: {constant: fora}
          otherwise: refuse
    # Sem type: ele colidiria com o tipo do titular, que a consulta titular traz.
    select: [id, holder_id]
  # O canal gravado pela instituição na metadata da transação (troque `metadata.canal` pela
  # chave dela). A coleção `transaction` não tem organização: o escopo da instituição a marca
  # como compartilhada, e a junção por `transaction_id` = `entity_id` deixa a leitura dentro do
  # trimestre. Ela traz um documento por transação lida, e o teto de `midaz_transaction_mongodb`
  # conta esses documentos. Esta consulta só devolve o valor cru (`canalCru`), vazio na transação
  # sem documento ou sem a chave; uma composição de baixo o preenche antes de todo agrupamento, e
  # o `case` do código fica depois do filtro de produto, para a tarifa e o Pix recebido gerarem sem
  # canal.
  - name: canal_da_transacao
    description: O valor cru do canal que a instituição gravou na metadata de cada transação
      lida.
    dataSource: midaz_transaction_mongodb
    table: transaction
    filters:
      - field: entity_id
        operator: in
        values:
        - query: lancamentos_por_transacao
          column: transaction_id
    compute:
      - as: transacaoDoCanal
        case: {column: entity_id, when: {"-": {column: entity_id}}, otherwise: {column: entity_id}}
      - as: canalCru
        case:
          column: metadata.canal
          when:
            '-':
              column: metadata.canal
          otherwise:
            column: metadata.canal
    select: [metadata.canal]
  - name: operacoes_por_mes
    from: operacoes_por_perna
      # Troque os valores da instituição pelos códigos do canal (01 a 08, 99). O `case` age só
      # nas linhas que o filtro de produto mantém. Valor que ele não lista para a geração e a
      # mensagem nomeia esta consulta e a coluna `canalBruto`.
    compute:
      - as: canal
        case:
          column: canalBruto
          when:
            "app": {constant: "01"}
            "internet": {constant: "03"}
          otherwise: refuse
    filters:
      - {field: produto, operator: nin, values: [fora]}
    aggregate:
      groupBy: [canal, produto, mes]
      measures:
        - {as: quantidade, fn: sum, of: quantidadeDoProduto}
        - {as: valor, fn: sum, of: valorDoProduto}
  # O 08 do trimestre: uma transação conta uma vez, qualquer que seja o número de pernas.
  - name: liberacoes_trimestre
    description: As liberações de empréstimo do trimestre, no produto 08.
    from: liberacoes
    compute:
      - as: produto
        case:
          column: metadata.cadoc6209Emprestimo
          when: {bruto: {constant: "08"}, liquido: {constant: "08"}}
          otherwise: refuse
      - as: canal
        case:
          column: canalBruto
          when:
            "app": {constant: "01"}
            "internet": {constant: "03"}
          otherwise: refuse
    aggregate:
      groupBy: [canal, produto]
      measures:
        - {as: quantidade, fn: countDistinct, of: transaction_id}
        - {as: valor, fn: sum, of: valorDaLiberacao}
  # As operações por mês, com o 08 do trimestre na abertura: o total do trimestre abre com as
  # liberações. O canal vai no `groupBy` (o mês fica por último: o total corrente anda pelo
  # mês) e no `match` da abertura. O console mostra uma consulta com `running` só para leitura:
  # grave este bloco pela API do mapeamento, nunca pelo editor.
  - name: operacoes_com_liberacoes
    from: operacoes_por_mes
    aggregate:
      groupBy: [canal, produto, mes]
      measures:
        - {as: quantidadeDoMes, fn: sum, of: quantidade}
        - {as: valorDoMes, fn: sum, of: valor}
      running:
        - as: quantidadeAcumulada
          of: quantidadeDoMes
          along: mes
          span:
            parameter: dataBase
            of: semester
          opening:
            query: liberacoes_trimestre
            match:
              canal: canal
              produto: produto
            column: quantidade
        - as: valorAcumulado
          of: valorDoMes
          along: mes
          span:
            parameter: dataBase
            of: semester
          opening:
            query: liberacoes_trimestre
            match:
              canal: canal
              produto: produto
            column: valor
  - name: operacoes_trimestre
    from: operacoes_com_liberacoes
    # O acesso ATM sai do canal de cada linha (M p.19): o canal 06 leva o código de acesso da
    # instituição, e todo outro canal leva 04. Troque `ESCREVA-O-ACESSO-ATM` pelo código da
    # instituição (01, 02 ou 03), uma vez só: um código para o canal 06 inteiro é leitura
    # nossa. A operação que a base lê no canal 06 já sai com esse código, e o declarado em
    # `operacoesDeclaradas` se soma a ela: declare lá só o que a base não lê, ou conta duas
    # vezes. Separar dois tipos que a base lê (01 e 03) é lacuna declarada: um `nin` na consulta
    # que lê o canal tira também as linhas das intrabancárias e, na leitura por metadata, para a
    # geração. Use um código só e leve a separação ao Banco Central. Enquanto o valor é o de
    # fábrica, a geração recusa a linha do canal 06; sem linha no canal 06 ela gera.
    compute:
      - as: acessoAtm
        case:
          column: canal
          when:
            "06": {constant: ESCREVA-O-ACESSO-ATM}
          otherwise: {constant: "04"}
    filters:
      - {field: mes, operator: eq, values: [{parameter: dataBase}]}
    aggregate:
      groupBy: [canal, acessoAtm, produto]
      measures:
        - {as: quantidade, fn: sum, of: quantidadeAcumulada}
        - {as: valor, fn: sum, of: valorAcumulado}
  # Segundo passo: o produto da rota. A transação de produto `fora` (tarifa, Pix recebido) não
  # faz usuário.
  - name: uso_por_mes
    from: uso_com_rota
    compute:
      - as: produto
        case:
          column: metadata.cadoc6209Produto
          when:
            "01": {constant: "01"}
            "02": {constant: "02"}
            "03": {constant: "03"}
            "04": {constant: "04"}
            "06": {constant: "06"}
            "09": {constant: "09"}
            "10": {constant: "10"}
            fora: {constant: fora}
          otherwise: refuse
      - as: canal
        case:
          column: canalBruto
          when:
            "app": {constant: "01"}
            "internet": {constant: "03"}
          otherwise: refuse
    filters:
      - {field: produto, operator: nin, values: [fora]}
    aggregate:
      groupBy: [contaCliente, canal, mes]
      measures:
        - {as: transacoesDoMes, fn: sum, of: transacoes}
  # A liberação de empréstimo: a conta de cliente creditada pela perna `principal`. A liberação
  # do Lender não credita conta de cliente e não faz usuário.
  - name: uso_de_liberacoes
    description: As contas de cliente creditadas pela perna principal das liberações do trimestre.
    from: liberacoes
    compute:
      - as: canal
        case:
          column: canalBruto
          when:
            "app": {constant: "01"}
            "internet": {constant: "03"}
          otherwise: refuse
    filters:
      - {field: papel, operator: eq, values: [principal]}
    aggregate:
      groupBy: [account_id, canal]
      measures:
        - {as: transacoes, fn: countDistinct, of: transaction_id}
  # As contas por mês, com as liberações do trimestre na abertura, como a 09 e o 08.
  - name: uso_com_liberacoes
    from: uso_por_mes
    aggregate:
      groupBy: [contaCliente, canal, mes]
      measures:
        - {as: transacoesNoMes, fn: sum, of: transacoesDoMes}
      running:
        - as: transacoesAcumuladas
          of: transacoesNoMes
          along: mes
          span:
            parameter: dataBase
            of: semester
          opening:
            query: uso_de_liberacoes
            match:
              contaCliente: account_id
              canal: canal
            column: transacoes
  - name: uso_por_conta
    description: As contas que operaram no trimestre, uma linha por conta e canal.
    from: uso_com_liberacoes
    filters:
      - {field: mes, operator: eq, values: [{parameter: dataBase}]}
    aggregate:
      groupBy: [contaCliente, canal]
      measures:
        - {as: transacoes, fn: sum, of: transacoesAcumuladas}
  - name: usuarios_titulares
    from: uso_com_titular
    compute:
      - as: pessoa
        case:
          column: type
          when:
            NATURAL_PERSON: {constant: PF}
            LEGAL_PERSON: {constant: PJ}
          otherwise: refuse
      - as: canalRemoto
        case:
          column: canal
          when:
            "01": {constant: "mobile"}
            "02": {constant: "fora"}
            "03": {constant: "internet"}
            "04": {constant: "fora"}
            "05": {constant: "fora"}
            "06": {constant: "fora"}
            "07": {constant: "fora"}
            "08": {constant: "fora"}
            "99": {constant: "fora"}
          otherwise: refuse
    filters:
      - {field: tipoConta, operator: eq, values: [cliente]}
      - {field: canalRemoto, operator: nin, values: [fora]}
    aggregate:
      groupBy: [canalRemoto, pessoa]
      measures:
        - {as: quantidade, fn: count, of: contaCliente}
  # O cotitular é sempre de pessoa física: a chave constante `PF` casa com `pessoa`. O canal vem
  # da conta.
  - name: cotitulares_por_canal
    from: cotitular_por_conta
    compute:
      - as: pessoaConjunta
        case: {column: contaConjunta, when: {"-": {constant: PF}}, otherwise: {constant: PF}}
    join:
      - query: uso_por_conta
        match: {contaConjunta: contaCliente}
        type: inner
    aggregate:
      groupBy: [canal, pessoaConjunta]
      measures:
        - {as: cotitulares, fn: count, of: pessoaDoVinculo}
  # Leva o canal do cotitular ao acesso remoto, com os mesmos valores de `canalRemoto`.
  - name: cotitulares_por_uso
    from: cotitulares_por_canal
    compute:
      - as: canalConjunto
        case:
          column: canal
          when:
            "01": {constant: "mobile"}
            "02": {constant: "fora"}
            "03": {constant: "internet"}
            "04": {constant: "fora"}
            "05": {constant: "fora"}
            "06": {constant: "fora"}
            "07": {constant: "fora"}
            "08": {constant: "fora"}
            "99": {constant: "fora"}
          otherwise: refuse
    aggregate:
      groupBy: [canalConjunto, pessoaConjunta]
      measures:
        - {as: cotitulares, fn: sum, of: cotitulares}
  - name: usuarios_trimestre
    description: Os usuários do canal por tipo de pessoa, com o teto dos cotitulares do cadastro.
    from: usuarios_titulares
    join:
      - query: cotitulares_por_uso
        match: {canalRemoto: canalConjunto, pessoa: pessoaConjunta}

datasets:
  operacoes:
    fields:
      canal: {from: query, column: canal}
      acessoAtm: {from: query, column: acessoAtm}
  usuarios:
    fields:
      canalRemoto: {from: query, column: canalRemoto}
```

**Bloco `canal-rota`.**

```yaml
# bloco canal-rota
# O canal vem da rota da transação: cada id de rota de transação leva a um código do canal (01
# a 08, 99). Atenção: esta forma serve só a instituição com rotas por canal. Com rotas por
# fluxo (as rotas dos trilhos da Lerian), todo Pix cai num canal só, sem recusa, e o manual do
# Banco Central proíbe isso. Nesse caso, use a forma por coluna ou por metadata. Os ids abaixo são
# de exemplo: escreva os das rotas da instituição.
queries:
  - name: operacoes_por_mes
    from: operacoes_por_perna
      # Troque os valores da instituição pelos códigos do canal (01 a 08, 99). O `case` age só
      # nas linhas que o filtro de produto mantém. Valor que ele não lista para a geração e a
      # mensagem nomeia esta consulta e a coluna `rotaTransacao`.
    compute:
      - as: canal
        case:
          column: rotaTransacao
          when:
            "00000000-0000-4000-8000-00000000a001": {constant: "01"}
            "00000000-0000-4000-8000-00000000a002": {constant: "03"}
          otherwise: refuse
    filters:
      - {field: produto, operator: nin, values: [fora]}
    aggregate:
      groupBy: [canal, produto, mes]
      measures:
        - {as: quantidade, fn: sum, of: quantidadeDoProduto}
        - {as: valor, fn: sum, of: valorDoProduto}
  # O 08 do trimestre: uma transação conta uma vez, qualquer que seja o número de pernas.
  - name: liberacoes_trimestre
    description: As liberações de empréstimo do trimestre, no produto 08.
    from: liberacoes
    compute:
      - as: produto
        case:
          column: metadata.cadoc6209Emprestimo
          when: {bruto: {constant: "08"}, liquido: {constant: "08"}}
          otherwise: refuse
      - as: canal
        case:
          column: rotaTransacao
          when:
            "00000000-0000-4000-8000-00000000a001": {constant: "01"}
            "00000000-0000-4000-8000-00000000a002": {constant: "03"}
          otherwise: refuse
    aggregate:
      groupBy: [canal, produto]
      measures:
        - {as: quantidade, fn: countDistinct, of: transaction_id}
        - {as: valor, fn: sum, of: valorDaLiberacao}
  # As operações por mês, com o 08 do trimestre na abertura: o total do trimestre abre com as
  # liberações. O canal vai no `groupBy` (o mês fica por último: o total corrente anda pelo
  # mês) e no `match` da abertura. O console mostra uma consulta com `running` só para leitura:
  # grave este bloco pela API do mapeamento, nunca pelo editor.
  - name: operacoes_com_liberacoes
    from: operacoes_por_mes
    aggregate:
      groupBy: [canal, produto, mes]
      measures:
        - {as: quantidadeDoMes, fn: sum, of: quantidade}
        - {as: valorDoMes, fn: sum, of: valor}
      running:
        - as: quantidadeAcumulada
          of: quantidadeDoMes
          along: mes
          span:
            parameter: dataBase
            of: semester
          opening:
            query: liberacoes_trimestre
            match:
              canal: canal
              produto: produto
            column: quantidade
        - as: valorAcumulado
          of: valorDoMes
          along: mes
          span:
            parameter: dataBase
            of: semester
          opening:
            query: liberacoes_trimestre
            match:
              canal: canal
              produto: produto
            column: valor
  - name: operacoes_trimestre
    from: operacoes_com_liberacoes
    # O acesso ATM sai do canal de cada linha (M p.19): o canal 06 leva o código de acesso da
    # instituição, e todo outro canal leva 04. Troque `ESCREVA-O-ACESSO-ATM` pelo código da
    # instituição (01, 02 ou 03), uma vez só: um código para o canal 06 inteiro é leitura
    # nossa. A operação que a base lê no canal 06 já sai com esse código, e o declarado em
    # `operacoesDeclaradas` se soma a ela: declare lá só o que a base não lê, ou conta duas
    # vezes. Separar dois tipos que a base lê (01 e 03) é lacuna declarada: um `nin` na consulta
    # que lê o canal tira também as linhas das intrabancárias e, na leitura por metadata, para a
    # geração. Use um código só e leve a separação ao Banco Central. Enquanto o valor é o de
    # fábrica, a geração recusa a linha do canal 06; sem linha no canal 06 ela gera.
    compute:
      - as: acessoAtm
        case:
          column: canal
          when:
            "06": {constant: ESCREVA-O-ACESSO-ATM}
          otherwise: {constant: "04"}
    filters:
      - {field: mes, operator: eq, values: [{parameter: dataBase}]}
    aggregate:
      groupBy: [canal, acessoAtm, produto]
      measures:
        - {as: quantidade, fn: sum, of: quantidadeAcumulada}
        - {as: valor, fn: sum, of: valorAcumulado}
  # Segundo passo: o produto da rota. A transação de produto `fora` (tarifa, Pix recebido) não
  # faz usuário.
  - name: uso_por_mes
    from: uso_com_rota
    compute:
      - as: produto
        case:
          column: metadata.cadoc6209Produto
          when:
            "01": {constant: "01"}
            "02": {constant: "02"}
            "03": {constant: "03"}
            "04": {constant: "04"}
            "06": {constant: "06"}
            "09": {constant: "09"}
            "10": {constant: "10"}
            fora: {constant: fora}
          otherwise: refuse
      - as: canal
        case:
          column: rotaTransacao
          when:
            "00000000-0000-4000-8000-00000000a001": {constant: "01"}
            "00000000-0000-4000-8000-00000000a002": {constant: "03"}
          otherwise: refuse
    filters:
      - {field: produto, operator: nin, values: [fora]}
    aggregate:
      groupBy: [contaCliente, canal, mes]
      measures:
        - {as: transacoesDoMes, fn: sum, of: transacoes}
  # A liberação de empréstimo: a conta de cliente creditada pela perna `principal`. A liberação
  # do Lender não credita conta de cliente e não faz usuário.
  - name: uso_de_liberacoes
    description: As contas de cliente creditadas pela perna principal das liberações do trimestre.
    from: liberacoes
    compute:
      - as: canal
        case:
          column: rotaTransacao
          when:
            "00000000-0000-4000-8000-00000000a001": {constant: "01"}
            "00000000-0000-4000-8000-00000000a002": {constant: "03"}
          otherwise: refuse
    filters:
      - {field: papel, operator: eq, values: [principal]}
    aggregate:
      groupBy: [account_id, canal]
      measures:
        - {as: transacoes, fn: countDistinct, of: transaction_id}
  # As contas por mês, com as liberações do trimestre na abertura, como a 09 e o 08.
  - name: uso_com_liberacoes
    from: uso_por_mes
    aggregate:
      groupBy: [contaCliente, canal, mes]
      measures:
        - {as: transacoesNoMes, fn: sum, of: transacoesDoMes}
      running:
        - as: transacoesAcumuladas
          of: transacoesNoMes
          along: mes
          span:
            parameter: dataBase
            of: semester
          opening:
            query: uso_de_liberacoes
            match:
              contaCliente: account_id
              canal: canal
            column: transacoes
  - name: uso_por_conta
    description: As contas que operaram no trimestre, uma linha por conta e canal.
    from: uso_com_liberacoes
    filters:
      - {field: mes, operator: eq, values: [{parameter: dataBase}]}
    aggregate:
      groupBy: [contaCliente, canal]
      measures:
        - {as: transacoes, fn: sum, of: transacoesAcumuladas}
  - name: usuarios_titulares
    from: uso_com_titular
    compute:
      - as: pessoa
        case:
          column: type
          when:
            NATURAL_PERSON: {constant: PF}
            LEGAL_PERSON: {constant: PJ}
          otherwise: refuse
      - as: canalRemoto
        case:
          column: canal
          when:
            "01": {constant: "mobile"}
            "02": {constant: "fora"}
            "03": {constant: "internet"}
            "04": {constant: "fora"}
            "05": {constant: "fora"}
            "06": {constant: "fora"}
            "07": {constant: "fora"}
            "08": {constant: "fora"}
            "99": {constant: "fora"}
          otherwise: refuse
    filters:
      - {field: tipoConta, operator: eq, values: [cliente]}
      - {field: canalRemoto, operator: nin, values: [fora]}
    aggregate:
      groupBy: [canalRemoto, pessoa]
      measures:
        - {as: quantidade, fn: count, of: contaCliente}
  # O cotitular é sempre de pessoa física: a chave constante `PF` casa com `pessoa`. O canal vem
  # da conta.
  - name: cotitulares_por_canal
    from: cotitular_por_conta
    compute:
      - as: pessoaConjunta
        case: {column: contaConjunta, when: {"-": {constant: PF}}, otherwise: {constant: PF}}
    join:
      - query: uso_por_conta
        match: {contaConjunta: contaCliente}
        type: inner
    aggregate:
      groupBy: [canal, pessoaConjunta]
      measures:
        - {as: cotitulares, fn: count, of: pessoaDoVinculo}
  # Leva o canal do cotitular ao acesso remoto, com os mesmos valores de `canalRemoto`.
  - name: cotitulares_por_uso
    from: cotitulares_por_canal
    compute:
      - as: canalConjunto
        case:
          column: canal
          when:
            "01": {constant: "mobile"}
            "02": {constant: "fora"}
            "03": {constant: "internet"}
            "04": {constant: "fora"}
            "05": {constant: "fora"}
            "06": {constant: "fora"}
            "07": {constant: "fora"}
            "08": {constant: "fora"}
            "99": {constant: "fora"}
          otherwise: refuse
    aggregate:
      groupBy: [canalConjunto, pessoaConjunta]
      measures:
        - {as: cotitulares, fn: sum, of: cotitulares}
  - name: usuarios_trimestre
    description: Os usuários do canal por tipo de pessoa, com o teto dos cotitulares do cadastro.
    from: usuarios_titulares
    join:
      - query: cotitulares_por_uso
        match: {canalRemoto: canalConjunto, pessoa: pessoaConjunta}

datasets:
  operacoes:
    fields:
      canal: {from: query, column: canal}
      acessoAtm: {from: query, column: acessoAtm}
  usuarios:
    fields:
      canalRemoto: {from: query, column: canalRemoto}
```

### Aplicar um bloco

1. O dono do mapeamento grava o bloco pela rota `PUT /v1/regulatory/subscriptions/{id}/binding`
   (permissão `regulatory: put`).
2. A rota da instituição responde RPT-0298 para estes blocos. Use a do dono.
3. Um bloco grande se grava pela API do mapeamento, nunca pelo editor do console. O canal entra no
   `groupBy` e na abertura de `operacoes_com_liberacoes`, que tem `running`, e o console mostra uma
   consulta com `running` só para leitura.
4. Um bloco que diz partir de outro (`canal-lender`, `canal-do-03` e os blocos `devolucao-pix-*`) se
   monta depois do bloco de que parte: o canal primeiro.
5. `canal-lender` e `devolucao-pix-revert-conta` imprimem, cada um, a consulta `contas_ativas`
   inteira, e as duas têm de existir numa só. O `montar` as junta: monte `canal-lender` antes,
   e o segundo bloco acrescenta `uso_revertidas` à lista do `in`. À mão, grave uma só
   `contas_ativas`, a do `canal-lender`, com `uso_revertidas` (coluna `contaCliente`) na lista
   `values` do filtro `id`, depois de `uso_lido`.

### Escrever o canal no Midaz

Os trilhos da Lerian e o Lender não gravam o canal. O cliente grava `metadata.canal` em cada
transação, e em cada liberação de empréstimo, por PATCH da API do Midaz, e usa a forma por
metadado. O que o PATCH faz com o canal depende do corpo:

- **Corpo sem `metadata`**, por exemplo `{"description": "Pix enviado"}`: o canal fica.
- **`{"metadata": null}`** na rota `/v1`: apaga o canal e toda chave do cliente.
- **Uma chave enviada como `null`**, por exemplo `{"metadata": {"canal": null}}`: a chave some.

Um SDK que escreve um mapa nulo como `null` cai no segundo caso. Por isso todo PATCH posterior
reenvia a metadata inteira. A geração seguinte a um apagamento recusa (RPT-0285), porque a
transação de produto contado ficou sem canal: vale para a de todo produto, e a liberação do
empréstimo é um caso. A tarifa e o Pix recebido geram sem canal.

### O Lender e o canal

O Lender não grava o canal, e a rota de transação dele é por evento, não por canal: todas as
liberações da mesma forma dividem uma rota. A liberação que conta no 08 precisa do canal da
contratação. O cliente grava `metadata.canal` na transação de toda liberação (rota `bruto` ou
`liquido`), do Lender ou não, por PATCH, como nos trilhos.

O bloco abaixo é o misto: `liberacoes` lê o canal da metadata, e `lancamentos` e `uso_por_conta`
ficam na forma do cliente. Um `case` sobre a rota da transação para o Lender só serve a quem
contrata por um canal só.

```yaml
# bloco canal-lender
# Bloco misto do Lender: `liberacoes` lê o canal da metadata da transação e `lancamentos` e
# `uso_por_conta` ficam na forma do cliente (o bloco `canal-coluna`, que este bloco tem por base:
# monte os dois, a coluna primeiro). Toda liberação de empréstimo, do Lender ou não, leva
# `metadata.canal`, que o cliente grava por PATCH; o Lender ainda não grava canal. Na cadeia do
# acesso remoto, a liberação leva o canal da metadata e as outras transações, o da forma do
# cliente. Um `case` sobre `rotaTransacao` para o Lender só serve a quem contrata por um canal só.
# Escreva em `liberacoes_lidas` (o preenchimento do canal), em `liberacoes_trimestre` e em
# `uso_de_liberacoes` os valores da metadata.
queries:
  # ------------------------------------------------------- liberações do empréstimo (produto 08)
  # Uma linha por perna de crédito das transações de empréstimo, com os mesmos filtros de
  # `lancamentos`. É leitura de tabela para que a lista de contas ativas possa filtrar por
  # `account_id`.
  - name: liberacoes_por_transacao
    description: As pernas de crédito das transações de empréstimo do trimestre, uma linha por
      perna.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns: {situacao: status, estornaDe: parent_transaction_id, rotaTransacao: route_id}
        type: inner
      - table: transaction  # anti-junção: esta transação foi desfeita?
        match: {transaction_id: parent_transaction_id}
        columns: {estornadaPor: parent_transaction_id}
    derive:
      - {as: mes, from: created_at, apply: month}
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: balance_affected, operator: eq, values: [true]}
      - {field: asset_code, operator: eq, values: [BRL]}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: situacao, operator: eq, values: [APPROVED]}
      - field: type
        operator: nin
        values:
        - ON_HOLD
        - RELEASE
        - BLOCK
        - UNBLOCK
        - FEE_SETTLEMENT
        - FEE_REFUND
      - {field: route_id, operator: notNull}
      - {field: estornaDe, operator: isNull}
      - {field: estornadaPor, operator: isNull}
      - {field: type, operator: in, values: [CREDIT, OVERDRAFT]}
      - {field: direction, operator: eq, values: [credit]}
      - field: rotaTransacao
        operator: in
        values:
        - query: rotas_de_emprestimo
          column: entity_id
    select: [id, transaction_id, route_id, account_id, type, mes, amount, rotaTransacao]
  # Junta o valor cru do canal da metadata à perna da liberação. O preenchimento e o `case` do
  # código ficam nas consultas de baixo (`liberacoes_lidas` e `liberacoes_trimestre`).
  - name: liberacoes_com_canal
    description: As pernas de crédito das transações de empréstimo do trimestre, com o valor cru
      do canal.
    from: liberacoes_por_transacao
    join:
      - query: canal_da_transacao
        match: {transaction_id: transacaoDoCanal}
  # Preenche o canal de toda linha: o valor que a instituição lista fica, e o canal vazio ou que
  # ela não lista vira `semCanal`. Troque os valores pelos mesmos do `case` do código (a lista é
  # a mesma). O `case` do código, depois do filtro de produto, recusa `semCanal`; fora dele a
  # tarifa e o Pix recebido seguem sem canal.
  - name: liberacoes_lidas
    description: As pernas de crédito das transações de empréstimo do trimestre, com o canal
      preenchido.
    from: liberacoes_com_canal
    compute:
      - as: canalBruto
        case:
          column: canalCru
          when:
            "app": {column: canalCru}
            "internet": {column: canalCru}
          otherwise: {constant: semCanal}
  # Só as contas que operaram. O valor `tipoConta` é por TIPO de conta (um `case` sobre
  # `account.type`), nunca por conta: a instituição lista aqui cada tipo do seu razão, como
  # `cliente` ou `fora`. Até lá a geração recusa e nomeia esta consulta e a coluna `type`, sem
  # escrever o valor; a prévia de `tipos_de_conta` mostra os tipos. O Lender cria as contas de
  # natureza crédito com o tipo `deposit`. Se elas dividem o tipo `deposit` com as contas de
  # cliente, a instituição lista `deposit` como `cliente`, e uma conta do Lender que uma perna
  # contada alcança passa a ser lida como conta de cliente: sem titular, a geração recusa; com
  # titular, ela é contada. As prévias de `tipos_de_conta` e de `contas_sem_titular` mostram essas
  # contas.
  - name: contas_ativas
    description: A conta de quem operou; o tipo separa conta de cliente de conta da instituição.
      Tipo não listado recusa.
    dataSource: midaz_onboarding
    table: account
    filters:
      - field: id
        operator: in
        values:
        - query: uso_lido
          column: contaCliente
        - query: liberacoes_por_transacao
          column: account_id
    compute:
      - as: tipoConta
        case:
          column: type
          when:
            external: {constant: fora}
          otherwise: refuse
    # Sem type: ele colidiria com o tipo do titular, que a consulta titular traz.
    select: [id, holder_id]
  # O canal gravado pela instituição na metadata da transação (troque `metadata.canal` pela
  # chave dela). A coleção `transaction` não tem organização: o escopo da instituição a marca
  # como compartilhada, e a junção por `transaction_id` = `entity_id` deixa a leitura dentro do
  # trimestre. Ela traz um documento por transação lida, e o teto de `midaz_transaction_mongodb`
  # conta esses documentos. Esta consulta só devolve o valor cru (`canalCru`), vazio na transação
  # sem documento ou sem a chave; uma composição de baixo o preenche antes de todo agrupamento, e
  # o `case` do código fica depois do filtro de produto, para a tarifa e o Pix recebido gerarem sem
  # canal.
  - name: canal_da_transacao
    description: O valor cru do canal que a instituição gravou na metadata de cada transação
      lida.
    dataSource: midaz_transaction_mongodb
    table: transaction
    filters:
      - field: entity_id
        operator: in
        values:
        - query: liberacoes_por_transacao
          column: transaction_id
    compute:
      - as: transacaoDoCanal
        case: {column: entity_id, when: {"-": {column: entity_id}}, otherwise: {column: entity_id}}
      - as: canalCru
        case:
          column: metadata.canal
          when:
            '-':
              column: metadata.canal
          otherwise:
            column: metadata.canal
    select: [metadata.canal]
```

### Que canal vale para cada fato

A tabela abaixo diz qual canal o mapeamento dá a cada fato. As respostas do Banco Central estão
citadas. Aplicá-las ao razão é leitura nossa.

| Fato | Canal |
|---|---|
| O cliente contrata pelo canal | esse canal |
| O cliente usa o aplicativo da instituição | `01` |
| O cliente usa o site da instituição no navegador | `03` |
| API de parceiro: BaaS, iniciador, Open Finance | `08` |
| Correspondente que usa API | `04` |
| Operador da central de atendimento | `02` |
| Operação de um empregado a pedido do cliente | `99` |
| Pagamento de obrigação da própria instituição a pessoa não financeira | `99` |
| Instituição sem canal de atendimento convencional | `99` |
| Operação em terminal de retaguarda | não é `05`; o empregado pelo cliente é `99` |
| Pagamento ou depósito no ATM, autenticado na retaguarda | `06` |
| Operação agendada | o canal em que o cliente agendou |
| Rotina automática, como o envio de extrato | fora do TRANSOPA, pela rota |

- O correspondente que usa API vai no 04, e não no 08: a FAQ 6.4.22 (M p.33) manda o canal que
  melhor representa o ponto de contato efetivo entre o cliente e a instituição. O operador da
  central de atendimento é o 02 (M p.17).
- Na transação iniciada por API, só a instituição que detém a conta transacional a reporta
  (M p.14). A operação agendada conta no canal do agendamento, e só quando o débito na conta do
  cliente a efetiva (M p.14).
- A operação que um empregado faz a pedido do cliente vai no canal "Outros" (99) (FAQ 6.4.14,
  M p.32). A v2.0.8 mudou essa resposta de 05 para 99. A Obs. da M p.17 manda a instituição
  que não tem canal de atendimento convencional informar no 99 as transações em nome dos
  clientes, os pagamentos de obrigações próprias e as operações de empregados a pedido dos
  clientes. O canal 99 também recebe o pagamento de obrigação da própria instituição (M
  p.17), desde que o beneficiário seja pessoa não financeira (M p.14 e p.18; FAQ 6.4.1,
  M p.30): o pagamento a uma instituição financeira sai pela rota própria, com `fora`. A
  mesma linha da p.17 põe no 99 também os processos internos e as "rotinas
  sistêmicas", e a Nota da IN 793 repete a lista. Ela parece chocar com a FAQ 6.4.13, que tira
  a rotina automática do TRANSOPA. O manual não concilia as duas. Seguimos a FAQ: a rotina
  automática fica fora do TRANSOPA (leitura nossa).
- A rotina automática, como o envio de extrato e o débito automático, não entra no TRANSOPA (FAQ
  6.4.13, M p.32; FAQ 6.4.19, M p.33). Ela sai pela rota, com produto `fora`, e não pelo canal: o
  `case` do canal não tem o valor `fora`, e um valor que ele não lista recusa a geração. A
  operação segue a tabela de classificação: `08` para o débito automático e para o débito de
  produto de terceiro vendido pela instituição (conta na OPEINTRA 08, convênio com terceiros, M
  p.21), `fora` para o débito de produto próprio ou do conglomerado, `10` para o resgate
  automático e `fora` para as outras rotinas, como o extrato.
- Desde 01/04/2027 o 05 é só o guichê das agências e dos postos físicos (M p.17; IN 793). Até
  31/03/2027 ele incluía o terminal de retaguarda (M p.16). Por isso a operação em terminal de
  retaguarda sai do 05, e o empregado que opera em nome do cliente vai no 99 (leitura nossa).
  A FAQ 6.4.15 (M p.32) é outro caso: o pagamento e o depósito feitos num ATM da instituição e
  autenticados na retaguarda vão ao canal ATM, `06`.
- Até 31/03/2027 vale a tabela da M p.16, sem o 99. A geração recusa o 99 quando a data de
  geração é anterior a 01/04/2027, e pede o 05 (nota 1 da M p.16). Troque o canal da linha
  em `operacoesDeclaradas` ou, se a base lê a linha, no mapeamento do canal.
- A pergunta de qual canal vale a um usuário de BaaS no USUREMOT, a do cartão pré-pago na
  função S ou E e a do exemplo "01 a 08" seguem como leitura nossa: não há regra a mais.

Um arquivo enviado a partir de 01/04/2027 usa a tabela nova também para os fatos de 2023 a 2026.
A IN BCB 793, art. 3, fixa 01/04/2027 para receber o 1T2027 e dá até 30/07/2027 para retificar
os trimestres anteriores, e a tabela nova vale a partir de 01/04/2027 (M p.17). Nem a norma
nem o manual dizem que tabela vale para o fato de 2023 a 2026 num arquivo enviado depois
dessa data. Usar a tabela nova para eles é leitura nossa.

### O canal do 03 da TED que libera um empréstimo

O padrão é o canal da contratação, o mesmo do 08. O manual não manda um canal só por
transação, e esse padrão é leitura nossa. O mapeamento pode dar ao 03 dessa TED outro canal, por
exemplo o 99, com o bloco abaixo. O bloco muda só o 03 de uma rota de empréstimo `bruto` ou
`liquido`. O 08 e todas as outras linhas ficam com o canal do contrato.

Na forma do repasse (regra 3 de "O empréstimo e a chave `cadoc6209Emprestimo`") a TED é uma
transação própria, com produto `03` e empréstimo `fora`: o bloco não age nela, e o 03 leva o
canal que a transação grava, como toda TED. O manual não diz qual canal a TED que libera um
empréstimo leva. Leitura nossa: o do ponto de contato do cliente com a instituição (FAQ 6.4.22,
M p.33).

```yaml
# bloco canal-do-03
# Canal do 03 da TED que libera empréstimo: o padrão é o canal do contrato, o mesmo do 08; esta
# opção declara um canal (por exemplo `99`) só para o 03 de uma rota de empréstimo `bruto` ou
# `liquido`. O canal de toda outra linha segue o contrato, e o 08 também. É a nossa leitura da
# regra. Este bloco parte do bloco `canal-coluna` (monte os dois, o canal primeiro): o `case` do
# canal passa a `canalDoContrato` e o canal final sai da composição de baixo. Se a instituição
# grava o canal em `transaction.scheme`, o `case` a escrever em maiúscula é o de
# `operacoes_com_canal`: `operacoes_por_mes` não tem `case` aqui, ainda que a instrução do bloco
# `canal-coluna` o nomeie. O motor carrega e planeja este bloco; nenhum cenário de homologação o
# executa sobre lançamentos.
queries:
  # O canal do contrato, como em `canal-coluna`, e a chave do empréstimo limitada ao produto 03. O
  # filtro de produto vem antes do `case` do canal: o `case` só age nas linhas que o filtro
  # mantém.
  - name: operacoes_com_canal
    from: operacoes_por_perna
      # Troque os valores da instituição pelos códigos do canal (01 a 08, 99). O `case` age só
      # nas linhas que o filtro de produto mantém. Valor que ele não lista para a geração e a
      # mensagem nomeia esta consulta e a coluna `canalBruto`.
    compute:
      - as: canalDoContrato
        case:
          column: canalBruto
          when:
            "app": {constant: "01"}
            "internet": {constant: "03"}
          otherwise: refuse
      # A chave do empréstimo da rota só se lê no produto 03. Todo outro produto leva `naoTed`: o
      # 09 de um empréstimo liberado por Pix fica no canal do contrato, e o produto que a lista
      # não traz recusa.
      - as: emprestimoDo03
        case:
          column: produto
          when:
            "01": {constant: naoTed}
            "02": {constant: naoTed}
            "03": {column: emprestimoDaRota}
            "04": {constant: naoTed}
            "06": {constant: naoTed}
            "10": {constant: naoTed}
            fora: {constant: naoTed}
            "09": {constant: naoTed}
          otherwise: refuse
    filters:
      - {field: produto, operator: nin, values: [fora]}
  # O canal declarado do 03 de um TED que libera empréstimo. Troque `99` pelo código que a
  # instituição declara. As linhas do 03 de uma rota `bruto` ou `liquido` levam o código
  # declarado; toda outra linha leva o canal do contrato. A chave que o `case` não lista recusa a
  # geração.
  - name: operacoes_com_canal_do_03
    description: O canal de cada linha, com o código declarado no 03 de um TED que libera
      empréstimo.
    from: operacoes_com_canal
    compute:
      - as: canal
        case:
          column: emprestimoDo03
          when:
            bruto: {constant: "99"}
            liquido: {constant: "99"}
            fora: {column: canalDoContrato}
            naoTed: {column: canalDoContrato}
          otherwise: refuse
  - name: operacoes_por_mes
    from: operacoes_com_canal_do_03
    aggregate:
      groupBy: [canal, produto, mes]
      measures:
        - {as: quantidade, fn: sum, of: quantidadeDoProduto}
        - {as: valor, fn: sum, of: valorDoProduto}
```

### A devolução de Pix enviada

O Pix original continua contado. O manual só tira um item devolvido onde o escreve: no OPEINTRA 01
(M p.21) e no estorno de tarifa (FAQ 6.5.6, M p.34). A definição de `quantidadePix` do Decem soma
as ordens e as devoluções. Por isso a devolução que a instituição envia é uma opção do
mapeamento. O valor que recomendamos é `fora`: a devolução não entra no 09. Essa opção é
leitura nossa, não regra das fontes. Uma TED enviada que volta não é dada como contada.

A referência não tem regra própria para a devolução: ela classifica pela rota da transação. A
devolução que o trilho lança numa rota própria, ou como reversão de um Pix recebido, fica
`fora` pela rota. A que o trilho lança na rota do Pix enviado, como fazem as rotas de fábrica
do Pix BTG, do Pix JD e do Pix Lerian, conta no 09 como Pix enviado, e nada recusa. Para ter
`fora`, a instituição dá rota própria à devolução ou grava um dos blocos abaixo.

Cada trilho de Pix da Lerian grava a devolução de um jeito, e cada forma tem o seu tratamento:

| Trilho | Forma |
|---|---|
| Pix BTG | marca `transferType` na transação; ou rota própria |
| Pix JD | marcas `flow` e `direction` na transação |
| Pix Lerian | marca `refund_id` na transação |
| Reversão do Midaz de um Pix recebido | bloco `devolucao-pix-revert-conta` |

- Forma (1), metadado da rota: a instituição separa as rotas de devolução e classifica pela
  rota. Não há bloco.
- Forma (2), marca na transação: o bloco `devolucao-pix-<trilho>` lê a marca. Na forma por
  metadado do canal, o bloco leva o sufixo `-metadado`.
- Forma (3), reversão do Midaz de um Pix recebido: nenhum trilho da Lerian a usa. O valor `fora` é
  a própria referência. O bloco `devolucao-pix-revert-conta` existe para quem a use. O valor da
  devolução é o da perna de crédito de papel `principal`: a reversão inverte toda perna do Pix
  recebido, a de tarifa inclusive, e a perna de tarifa não entra no 09. O canal da devolução é
  declarado no bloco, não lido da transação: a reversão leva o `sub_type` do Pix recebido (o
  Midaz o copia), e o canal do Pix recebido não é o da devolução. A instituição troca
  `ESCREVA-O-CANAL` pelo código do canal (01 a 08, 99) em `devolucoes_pix_por_mes` e em
  `uso_revertidas_por_mes`. A lista de lacunas não mostra esse valor: ele é uma constante, não
  um campo escrito à mão. Enquanto ele fica, a geração recusa só no trimestre que tem uma
  reversão, porque ele não é um código do canal; sem reversão ela gera com o valor de fábrica.
  Procure `ESCREVA-O-CANAL` no mapeamento antes da primeira geração. O titular que a reversão
  debita é usuário do canal.

Cada bloco de devolução de Pix lê a marca do trilho só nas linhas do produto 09 e deixa toda
outra linha passar sem mudança. A exceção é o bloco `devolucao-pix-ted-jd`, com o `-metadado`
dele: ele lê também a marca da TED nas linhas do produto 03 e tira do 03 a devolução da TED. O
USUREMOT segue a mesma marca, no mesmo lugar: uma perna que o bloco tira do 09 (`fora`) também
sai do USUREMOT, e o titular que ela debita não vira usuário do canal; uma perna que o bloco
conta no 09 (`conta`) faz do titular debitado um usuário do canal. No bloco
`devolucao-pix-ted-jd` vale o mesmo para a TED: a perna da TED que ele tira do 03 sai também do
USUREMOT, e o titular que ela debita não vira usuário do canal. Nos blocos do Pix BTG e do
Pix JD, uma linha do 09 sem a marca recusa a geração: a instituição confere então o trilho
desse Pix. O bloco do Pix Lerian tira só as devoluções marcadas. Os comentários de cada bloco
dizem como ele se confere antes do uso.

Os blocos de devolução partem de `canal-coluna`. Quem grava o canal na metadata da transação
(`canal-metadado`) usa os blocos de mesmo nome com o sufixo `-metadado`: eles leem a marca junto
com o canal, na leitura por transação que essa forma já faz, e deixam o resto igual. Quem usa a
forma por rota ou a do Lender faz a mesma mudança nas consultas da sua forma: o bloco mostra
quais consultas mudam.

**Pix BTG.** Os blocos `devolucao-pix-btg-fora` e `devolucao-pix-btg-conta` valem para quem não
separou as rotas de devolução e de liberação. A pré-condição das rotas distintas está em
"Pix BTG: o que a rota precisa ter", em "Classificar as rotas". Com essas rotas, a devolução se
classifica pela rota, no 09 e no USUREMOT, e os blocos `devolucao-pix-btg-*` não são necessários.

**Bloco `devolucao-pix-btg-fora`.**

```yaml
# bloco devolucao-pix-btg-fora
# Devolução de Pix enviada pela instituição, no trilho Pix BTG, valor `fora`: a devolução
# fica fora do 09. A marca é `metadata.transferType` da transação. O bloco lê a marca só nas
# linhas do produto 09; as outras linhas passam sem mudança. A devolução se conta no canal da
# transação (outro canal é mudança do mapeamento); a opção cobre a devolução voluntária
# e a do MED. O TED não é Pix: as devoluções dele não entram nesta opção. Este bloco parte
# do bloco `canal-coluna` (monte os dois, o canal primeiro): ele troca `lancamentos` pela leitura
# por transação e deixa o canal da coluna como está. Quem usa outra forma de canal faz a mesma
# mudança nas consultas dessa forma. Quando usar: com as rotas de fábrica, o trilho grava a
# devolução e a liberação na rota do Pix enviado, e só a rota contaria tudo isso como Pix
# enviado. A instituição que separa as rotas de devolução e de liberação
# (`MIDAZ_CASHOUT_REFUND_*` e `MIDAZ_CASHIN_RELEASE_*`) pode classificá-las pela rota e
# dispensar este bloco. O USUREMOT lê a mesma marca, no mesmo lugar: a perna que o bloco tira do
# 09 também deixa o titular debitado fora dos usuários do canal, e a que ele conta no 09 o faz
# usuário. Antes do uso, confira o bloco sobre os lançamentos da instituição: o motor só
# carrega e planeja o bloco, e nenhum cenário de homologação o executa. A prévia lê só
# consulta que lê uma tabela. Aqui a leitura dos lançamentos é uma composição: para ver os
# lançamentos por mês e por rota, abra a prévia de `lancamentos_por_transacao`, que lê a
# tabela.
queries:
  # ---------------------------------------------------------------- razão
  # Só a transação aprovada que não desfaz outra nem foi desfeita. O valor cru do canal está em
  # `transaction.sub_type` (minúscula). Se a instituição o grava em `transaction.scheme`
  # (maiúscula), troque `sub_type` por `scheme` aqui, em `uso_lido`, e no bloco `canal-coluna`, em
  # `liberacoes_lidas` (as três leituras leem a coluna). Escreva os valores em maiúscula no `case`
  # de `lancamentos_por_transacao`, de `uso_lido` e de `uso_por_mes`, e, no bloco `canal-coluna`, no
  # de `operacoes_por_mes`, de `liberacoes_trimestre` e de `uso_de_liberacoes`. O razão leva o
  # canal preenchido, sem código: a tarifa e o Pix recebido não têm canal e precisam gerar. Uma
  # linha por transação: `marca_da_transacao` lê a marca de cada uma e `lancamentos` a junta.
  - name: lancamentos_por_transacao
    description: Os lançamentos do trimestre, somados por rota e por transação.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns:
          situacao: status
          estornaDe: parent_transaction_id
          rotaTransacao: route_id
          canalCru: sub_type
        type: inner
      - table: transaction  # anti-junção: esta transação foi desfeita?
        match: {transaction_id: parent_transaction_id}
        columns: {estornadaPor: parent_transaction_id}  # nunca {estornadaPor: id}: 38 s contra 6 s
    derive:
      - {as: mes, from: created_at, apply: month}
      # Preenche o canal antes do agrupamento: `sub_type` e `scheme` podem ser nulos, e o
      # agrupamento do motor recusa chave de grupo vazia. O valor que a instituição lista fica, e
      # o vazio ou o não listado vira `semCanal`. Escreva aqui os mesmos valores do `case` do
      # código: ele recusa `semCanal`, só nas linhas de produto; a tarifa e o Pix recebido geram
      # sem canal. Esta leitura não mapeia código nenhum.
    compute:
      - as: canalBruto
        case:
          column: canalCru
          when:
            "app": {column: canalCru}
            "internet": {column: canalCru}
          otherwise: {constant: semCanal}
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: balance_affected, operator: eq, values: [true]}
      - {field: asset_code, operator: eq, values: [BRL]}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: situacao, operator: eq, values: [APPROVED]}
      - field: type
        operator: nin
        values:
        - ON_HOLD
        - RELEASE
        - BLOCK
        - UNBLOCK
        - FEE_SETTLEMENT
        - FEE_REFUND
      - {field: route_id, operator: notNull}
      - {field: estornaDe, operator: isNull}
      - {field: estornadaPor, operator: isNull}
    aggregate:
      groupBy: [mes, rotaTransacao, route_id, canalBruto, transaction_id, type, direction]
      measures:
        - {as: transacoes, fn: countDistinct, of: transaction_id}
        - {as: linhas, fn: count, of: id}
        - {as: valor, fn: sum, of: amount}
  # A marca que o trilho grava na transação (`metadata.transferType`, coleção `transaction` de
  # `midaz_transaction_mongodb`). A coleção não tem organização: o escopo da instituição a
  # marca como compartilhada, e a junção por `transaction_id` = `entity_id` deixa a leitura dentro
  # do trimestre. Esta consulta só devolve o valor cru; o `case` que o lê fica em `pix_btg_do_09`,
  # e só nas linhas do 09.
  - name: marca_da_transacao
    description: O valor cru da marca que o trilho gravou na metadata de cada transação lida.
    dataSource: midaz_transaction_mongodb
    table: transaction
    filters:
      - field: entity_id
        operator: in
        values:
        - query: lancamentos_por_transacao
          column: transaction_id
        - query: uso_lido
          column: transaction_id
    compute:
      - as: transacaoDaMarca
        case: {column: entity_id, when: {"-": {column: entity_id}}, otherwise: {column: entity_id}}
      - as: marcaBrutaCrua
        case:
          column: metadata.transferType
          when:
            '-':
              column: metadata.transferType
          otherwise:
            column: metadata.transferType
    select: [metadata.transferType]
  # Junta a marca crua à linha de cada transação. A junção deixa a marca vazia na transação
  # que não tem documento ou não tem a chave: o agrupamento do motor recusa chave de grupo vazia,
  # e por isso o agrupamento fica duas consultas abaixo, depois de `lancamentos_marcados` preencher
  # a marca.
  - name: lancamentos_com_marca
    description: Os lançamentos do trimestre por transação, com o valor cru da marca da metadata.
    from: lancamentos_por_transacao
    join:
      - query: marca_da_transacao
        match: {transaction_id: transacaoDaMarca}
  # Preenche a marca de toda linha: o valor que o bloco conhece fica, e a marca vazia ou que o bloco
  # não conhece vira `semMarca`. O produto 09 com `semMarca` recusa mais abaixo; fora do 09 a marca
  # não se lê.
  - name: lancamentos_marcados
    description: Os lançamentos por transação com a marca preenchida em toda linha.
    from: lancamentos_com_marca
    compute:
      - as: marcaBruta
        case:
          column: marcaBrutaCrua
          when:
            CASHOUT: {constant: CASHOUT}
            REFUND_CASHOUT: {constant: REFUND_CASHOUT}
            CASHIN_CAUTELAR_HOLD: {constant: CASHIN_CAUTELAR_HOLD}
            CASHIN_RELEASE_DEBIT: {constant: CASHIN_RELEASE_DEBIT}
          otherwise: {constant: semMarca}
  # Volta ao grão de antes, agrupando pela marca preenchida, nunca pela crua.
  - name: lancamentos
    description: Os lançamentos do trimestre, somados por rota, com a marca da metadata.
    from: lancamentos_marcados
    aggregate:
      groupBy: [mes, rotaTransacao, route_id, canalBruto, marcaBruta, type, direction]
      measures:
        - {as: transacoes, fn: sum, of: transacoes}
        - {as: linhas, fn: sum, of: linhas}
        - {as: valor, fn: sum, of: valor}
  # Só as rotas de operação que uma perna do trimestre usa: uma rota sem uso não precisa de
  # chave.
  - name: pernas_classificadas
    description: O papel de cada rota de operação que uma perna do trimestre usa.
    dataSource: midaz_transaction_mongodb
    table: operationroute
    select: [entity_id, metadata.cadoc6209Papel]
    filters:
      - field: entity_id
        operator: in
        values:
        - query: lancamentos_por_transacao
          column: route_id
        - query: lancamentos_de_tarifa
          column: route_id
  # ---------------------------------------------------------------- USUREMOT
  # Quem usou o canal: o pagador de toda transação que conta (a perna de origem, DEBIT, da mesma
  # transação, sem filtro de data nela: o débito de uma operação em duas fases leva a data da
  # reserva) e a conta de cliente creditada pela perna `principal` de uma liberação de
  # empréstimo. O canal preenchido entra aqui, como em `lancamentos`; o `case` do código fica em
  # `uso_por_mes`. A transação conta pelo crédito da perna cuja rota de operação tem o papel
  # `principal`: a transação só de tarifa, a recebida e a de rota `fora` não fazem ninguém
  # usuário (como em `partes_por_produto`). O filtro `route_id nin rotas_sem_papel_principal`
  # exclui a perna de papel `retencao`, `tarifa` ou `fora` e mantém a perna sem rota de operação:
  # numa transferência entre ledgers, o crédito da parte de origem é o da ponte, que não tem
  # rota de operação num ledger que não valida rotas. As guardas de `lancamentos_sem_rota` e de
  # `pernas_externas_sem_rota` já recusam toda perna sem rota que não seja a ponte de um grupo. O
  # filtro `id nin` tira a perna que não é de ponte e usa a rota de uma ponte de papel não
  # principal. Num ledger que valida rotas ele não tira linha (o Midaz recusa essa perna); fica
  # para o ledger que não valida rotas. O papel não entra no `groupBy`: o motor recusa agrupar por
  # coluna que falta em alguma linha, e a ponte não tem rota. Uma linha por transação:
  # `marca_da_transacao` lê a marca de cada uma e `uso_com_rota` a junta.
  - name: uso_lido
    description: Os créditos do trimestre com a conta da perna de origem da mesma transação, por
      rota, transação e mês.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns:
          situacao: status
          estornaDe: parent_transaction_id
          rotaTransacao: route_id
          canalCru: sub_type
        type: inner
      - table: transaction  # anti-junção: esta transação foi desfeita?
        match: {transaction_id: parent_transaction_id}
        columns: {estornadaPor: parent_transaction_id}
      - table: operation
        match: {transaction_id: transaction_id}
        columns: {contaCliente: account_id, tipoOrigem: type, ladoOrigem: direction}
        type: inner
    derive:
      - {as: mes, from: created_at, apply: month}
      # Preenche o canal antes do agrupamento: `sub_type` e `scheme` podem ser nulos, e o
      # agrupamento do motor recusa chave de grupo vazia. O valor que a instituição lista fica, e
      # o vazio ou o não listado vira `semCanal`. Escreva aqui os mesmos valores do `case` do
      # código: ele recusa `semCanal`, só nas linhas de produto; a tarifa e o Pix recebido geram
      # sem canal. Esta leitura não mapeia código nenhum.
    compute:
      - as: canalBruto
        case:
          column: canalCru
          when:
            "app": {column: canalCru}
            "internet": {column: canalCru}
          otherwise: {constant: semCanal}
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: balance_affected, operator: eq, values: [true]}
      - {field: asset_code, operator: eq, values: [BRL]}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: situacao, operator: eq, values: [APPROVED]}
      - {field: estornaDe, operator: isNull}
      - {field: estornadaPor, operator: isNull}
      - field: route_id
        operator: nin
        values:
        - query: rotas_sem_papel_principal
          column: entity_id
      - field: id
        operator: nin
        values:
        - query: pernas_comuns_em_rota_de_ponte
          column: id
        - query: pernas_externas_fora_de_grupo_em_rota_de_ponte
          column: id
      - {field: type, operator: eq, values: [CREDIT]}
      - {field: tipoOrigem, operator: eq, values: [DEBIT]}
      - {field: ladoOrigem, operator: eq, values: [debit]}
    aggregate:
      groupBy: [contaCliente, rotaTransacao, canalBruto, transaction_id, mes]
      measures:
        - {as: transacoes, fn: countDistinct, of: transaction_id}
  # Junta a rota (o produto) e a marca crua do trilho à linha de cada transação. A junção deixa
  # a marca vazia na transação sem documento ou sem a chave; `uso_marcado` a preenche, e nenhum
  # agrupamento a lê.
  - name: uso_com_rota
    from: uso_lido
    join:
      - query: rotas_classificadas
        match: {rotaTransacao: entity_id}
      - query: marca_da_transacao
        match: {transaction_id: transacaoDaMarca}
  # Preenche a marca de toda linha, como `lancamentos_marcados`, e calcula o produto da rota. A
  # cadeia de baixo lê a marca só nas linhas do produto 09.
  - name: uso_marcado
    description: Os créditos do trimestre por transação, com a marca preenchida e o produto da
      rota.
    from: uso_com_rota
    compute:
      - as: marcaBruta
        case:
          column: marcaBrutaCrua
          when:
            CASHOUT: {constant: CASHOUT}
            REFUND_CASHOUT: {constant: REFUND_CASHOUT}
            CASHIN_CAUTELAR_HOLD: {constant: CASHIN_CAUTELAR_HOLD}
            CASHIN_RELEASE_DEBIT: {constant: CASHIN_RELEASE_DEBIT}
          otherwise: {constant: semMarca}
      - as: produto
        case:
          column: metadata.cadoc6209Produto
          when:
            "01": {constant: "01"}
            "02": {constant: "02"}
            "03": {constant: "03"}
            "04": {constant: "04"}
            "06": {constant: "06"}
            "09": {constant: "09"}
            "10": {constant: "10"}
            fora: {constant: fora}
          otherwise: refuse
  # Copia a marca só nas linhas do produto 09. As outras linhas levam `naoPix`, com a marca que
  # tiverem: a tarifa, o TED e o empréstimo não têm marca, e o Pix recebido tem outra. O `case`
  # recusa o produto que não lista. `produtoDaPerna` guarda o produto de antes: a composição de
  # baixo calcula `produto` de novo e o motor não deixa um cálculo ler a coluna que ele mesmo
  # devolve.
  - name: pix_btg_do_09
    description: A marca do trilho, lida só nas linhas do produto 09.
    from: partes_por_produto
    compute:
      - as: marcaDo09
        case:
          column: produto
          when:
            "01": {constant: naoPix}
            "02": {constant: naoPix}
            "03": {constant: naoPix}
            "04": {constant: naoPix}
            "06": {constant: naoPix}
            "10": {constant: naoPix}
            fora: {constant: naoPix}
            "09": {column: marcaBruta}
          otherwise: refuse
      - as: produtoDaPerna
        case: {column: produto, when: {"-": {column: produto}}, otherwise: {column: produto}}
  # Pix BTG, valor `fora`. Cada marca que o BTG grava no 09: `CASHOUT` é o Pix enviado (o de dentro
  # do mesmo PSP também) e conta no 09; `REFUND_CASHOUT` e `CASHIN_CAUTELAR_HOLD` são a
  # devolução de um Pix recebido, e fica fora do 09; `CASHIN_RELEASE_DEBIT` é a liberação de um
  # Pix bloqueado e fica fora do 09. Marca que o bloco não lista, ou linha do 09 sem marca, recusa
  # a geração: um Pix enviado que o trilho não marcou é um fato que a instituição precisa ver.
  - name: pix_btg_classificado
    description: O produto de cada linha, com a devolução do trilho no valor da opção.
    from: pix_btg_do_09
    compute:
      - as: produto
        case:
          column: marcaDo09
          when:
            naoPix: {column: produtoDaPerna}
            CASHOUT: {column: produtoDaPerna}
            REFUND_CASHOUT: {constant: fora}
            CASHIN_CAUTELAR_HOLD: {constant: fora}
            CASHIN_RELEASE_DEBIT: {constant: fora}
          otherwise: refuse
  - name: operacoes_por_perna
    from: pix_btg_classificado
    compute:
      # No produto 03, cada crédito é uma transação (nota 2 da TEC, M p.19; analogia nossa).
      - as: quantidadeDoProduto
        case:
          column: produto
          when:
            '03':
              column: linhasDaPerna
          otherwise:
            column: transacoesDoProduto
  # A mesma cadeia no USUREMOT: a perna lida como o 09 a lê tem o mesmo produto aqui. Copia a marca
  # só nas linhas do produto 09. As outras linhas levam `naoPix`, com a marca que tiverem: a
  # tarifa, o TED e o empréstimo não têm marca, e o Pix recebido tem outra. O `case` recusa o
  # produto que não lista. `produtoDaPerna` guarda o produto de antes: a composição de baixo
  # calcula `produto` de novo e o motor não deixa um cálculo ler a coluna que ele mesmo devolve.
  - name: uso_pix_btg_do_09
    description: A marca do trilho, lida só nas linhas do produto 09.
    from: uso_marcado
    compute:
      - as: marcaDo09
        case:
          column: produto
          when:
            "01": {constant: naoPix}
            "02": {constant: naoPix}
            "03": {constant: naoPix}
            "04": {constant: naoPix}
            "06": {constant: naoPix}
            "10": {constant: naoPix}
            fora: {constant: naoPix}
            "09": {column: marcaBruta}
          otherwise: refuse
      - as: produtoDaPerna
        case: {column: produto, when: {"-": {column: produto}}, otherwise: {column: produto}}
  # A mesma cadeia no USUREMOT: a perna lida como o 09 a lê tem o mesmo produto aqui. Pix BTG,
  # valor `fora`. Cada marca que o BTG grava no 09: `CASHOUT` é o Pix enviado (o de dentro do mesmo
  # PSP também) e conta no 09; `REFUND_CASHOUT` e `CASHIN_CAUTELAR_HOLD` são a devolução de um
  # Pix recebido, e fica fora do 09; `CASHIN_RELEASE_DEBIT` é a liberação de um Pix bloqueado e
  # fica fora do 09. Marca que o bloco não lista, ou linha do 09 sem marca, recusa a geração: um
  # Pix enviado que o trilho não marcou é um fato que a instituição precisa ver.
  - name: uso_pix_btg_classificado
    description: O produto de cada linha, com a devolução do trilho no valor da opção.
    from: uso_pix_btg_do_09
    compute:
      - as: produto
        case:
          column: marcaDo09
          when:
            naoPix: {column: produtoDaPerna}
            CASHOUT: {column: produtoDaPerna}
            REFUND_CASHOUT: {constant: fora}
            CASHIN_CAUTELAR_HOLD: {constant: fora}
            CASHIN_RELEASE_DEBIT: {constant: fora}
          otherwise: refuse
  # O produto já vem da cadeia acima, com a marca do trilho: a transação de produto `fora`
  # (tarifa, Pix recebido, a devolução que o bloco tira do 09) não faz usuário.
  - name: uso_por_mes
    from: uso_pix_btg_classificado
    compute:
      - as: canal
        case:
          column: canalBruto
          when:
            "app": {constant: "01"}
            "internet": {constant: "03"}
          otherwise: refuse
    filters:
      - {field: produto, operator: nin, values: [fora]}
    aggregate:
      groupBy: [contaCliente, canal, mes]
      measures:
        - {as: transacoesDoMes, fn: sum, of: transacoes}
```

**Bloco `devolucao-pix-btg-conta`.**

```yaml
# bloco devolucao-pix-btg-conta
# Devolução de Pix enviada pela instituição, no trilho Pix BTG, valor `conta`: a devolução
# conta no 09. A marca é `metadata.transferType` da transação. O bloco lê a marca só nas
# linhas do produto 09; as outras linhas passam sem mudança. A devolução se conta no canal da
# transação (outro canal é mudança do mapeamento); a opção cobre a devolução voluntária
# e a do MED. O TED não é Pix: as devoluções dele não entram nesta opção. Este bloco parte
# do bloco `canal-coluna` (monte os dois, o canal primeiro): ele troca `lancamentos` pela leitura
# por transação e deixa o canal da coluna como está. Quem usa outra forma de canal faz a mesma
# mudança nas consultas dessa forma. Quando usar: com as rotas de fábrica, o trilho grava a
# devolução e a liberação na rota do Pix enviado, e só a rota contaria tudo isso como Pix
# enviado. A instituição que separa as rotas de devolução e de liberação
# (`MIDAZ_CASHOUT_REFUND_*` e `MIDAZ_CASHIN_RELEASE_*`) pode classificá-las pela rota e
# dispensar este bloco. O USUREMOT lê a mesma marca, no mesmo lugar: a perna que o bloco tira do
# 09 também deixa o titular debitado fora dos usuários do canal, e a que ele conta no 09 o faz
# usuário. Antes do uso, confira o bloco sobre os lançamentos da instituição: o motor só
# carrega e planeja o bloco, e nenhum cenário de homologação o executa. A prévia lê só
# consulta que lê uma tabela. Aqui a leitura dos lançamentos é uma composição: para ver os
# lançamentos por mês e por rota, abra a prévia de `lancamentos_por_transacao`, que lê a
# tabela.
queries:
  # ---------------------------------------------------------------- razão
  # Só a transação aprovada que não desfaz outra nem foi desfeita. O valor cru do canal está em
  # `transaction.sub_type` (minúscula). Se a instituição o grava em `transaction.scheme`
  # (maiúscula), troque `sub_type` por `scheme` aqui, em `uso_lido`, e no bloco `canal-coluna`, em
  # `liberacoes_lidas` (as três leituras leem a coluna). Escreva os valores em maiúscula no `case`
  # de `lancamentos_por_transacao`, de `uso_lido` e de `uso_por_mes`, e, no bloco `canal-coluna`, no
  # de `operacoes_por_mes`, de `liberacoes_trimestre` e de `uso_de_liberacoes`. O razão leva o
  # canal preenchido, sem código: a tarifa e o Pix recebido não têm canal e precisam gerar. Uma
  # linha por transação: `marca_da_transacao` lê a marca de cada uma e `lancamentos` a junta.
  - name: lancamentos_por_transacao
    description: Os lançamentos do trimestre, somados por rota e por transação.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns:
          situacao: status
          estornaDe: parent_transaction_id
          rotaTransacao: route_id
          canalCru: sub_type
        type: inner
      - table: transaction  # anti-junção: esta transação foi desfeita?
        match: {transaction_id: parent_transaction_id}
        columns: {estornadaPor: parent_transaction_id}  # nunca {estornadaPor: id}: 38 s contra 6 s
    derive:
      - {as: mes, from: created_at, apply: month}
      # Preenche o canal antes do agrupamento: `sub_type` e `scheme` podem ser nulos, e o
      # agrupamento do motor recusa chave de grupo vazia. O valor que a instituição lista fica, e
      # o vazio ou o não listado vira `semCanal`. Escreva aqui os mesmos valores do `case` do
      # código: ele recusa `semCanal`, só nas linhas de produto; a tarifa e o Pix recebido geram
      # sem canal. Esta leitura não mapeia código nenhum.
    compute:
      - as: canalBruto
        case:
          column: canalCru
          when:
            "app": {column: canalCru}
            "internet": {column: canalCru}
          otherwise: {constant: semCanal}
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: balance_affected, operator: eq, values: [true]}
      - {field: asset_code, operator: eq, values: [BRL]}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: situacao, operator: eq, values: [APPROVED]}
      - field: type
        operator: nin
        values:
        - ON_HOLD
        - RELEASE
        - BLOCK
        - UNBLOCK
        - FEE_SETTLEMENT
        - FEE_REFUND
      - {field: route_id, operator: notNull}
      - {field: estornaDe, operator: isNull}
      - {field: estornadaPor, operator: isNull}
    aggregate:
      groupBy: [mes, rotaTransacao, route_id, canalBruto, transaction_id, type, direction]
      measures:
        - {as: transacoes, fn: countDistinct, of: transaction_id}
        - {as: linhas, fn: count, of: id}
        - {as: valor, fn: sum, of: amount}
  # A marca que o trilho grava na transação (`metadata.transferType`, coleção `transaction` de
  # `midaz_transaction_mongodb`). A coleção não tem organização: o escopo da instituição a
  # marca como compartilhada, e a junção por `transaction_id` = `entity_id` deixa a leitura dentro
  # do trimestre. Esta consulta só devolve o valor cru; o `case` que o lê fica em `pix_btg_do_09`,
  # e só nas linhas do 09.
  - name: marca_da_transacao
    description: O valor cru da marca que o trilho gravou na metadata de cada transação lida.
    dataSource: midaz_transaction_mongodb
    table: transaction
    filters:
      - field: entity_id
        operator: in
        values:
        - query: lancamentos_por_transacao
          column: transaction_id
        - query: uso_lido
          column: transaction_id
    compute:
      - as: transacaoDaMarca
        case: {column: entity_id, when: {"-": {column: entity_id}}, otherwise: {column: entity_id}}
      - as: marcaBrutaCrua
        case:
          column: metadata.transferType
          when:
            '-':
              column: metadata.transferType
          otherwise:
            column: metadata.transferType
    select: [metadata.transferType]
  # Junta a marca crua à linha de cada transação. A junção deixa a marca vazia na transação
  # que não tem documento ou não tem a chave: o agrupamento do motor recusa chave de grupo vazia,
  # e por isso o agrupamento fica duas consultas abaixo, depois de `lancamentos_marcados` preencher
  # a marca.
  - name: lancamentos_com_marca
    description: Os lançamentos do trimestre por transação, com o valor cru da marca da metadata.
    from: lancamentos_por_transacao
    join:
      - query: marca_da_transacao
        match: {transaction_id: transacaoDaMarca}
  # Preenche a marca de toda linha: o valor que o bloco conhece fica, e a marca vazia ou que o bloco
  # não conhece vira `semMarca`. O produto 09 com `semMarca` recusa mais abaixo; fora do 09 a marca
  # não se lê.
  - name: lancamentos_marcados
    description: Os lançamentos por transação com a marca preenchida em toda linha.
    from: lancamentos_com_marca
    compute:
      - as: marcaBruta
        case:
          column: marcaBrutaCrua
          when:
            CASHOUT: {constant: CASHOUT}
            REFUND_CASHOUT: {constant: REFUND_CASHOUT}
            CASHIN_CAUTELAR_HOLD: {constant: CASHIN_CAUTELAR_HOLD}
            CASHIN_RELEASE_DEBIT: {constant: CASHIN_RELEASE_DEBIT}
          otherwise: {constant: semMarca}
  # Volta ao grão de antes, agrupando pela marca preenchida, nunca pela crua.
  - name: lancamentos
    description: Os lançamentos do trimestre, somados por rota, com a marca da metadata.
    from: lancamentos_marcados
    aggregate:
      groupBy: [mes, rotaTransacao, route_id, canalBruto, marcaBruta, type, direction]
      measures:
        - {as: transacoes, fn: sum, of: transacoes}
        - {as: linhas, fn: sum, of: linhas}
        - {as: valor, fn: sum, of: valor}
  # Só as rotas de operação que uma perna do trimestre usa: uma rota sem uso não precisa de
  # chave.
  - name: pernas_classificadas
    description: O papel de cada rota de operação que uma perna do trimestre usa.
    dataSource: midaz_transaction_mongodb
    table: operationroute
    select: [entity_id, metadata.cadoc6209Papel]
    filters:
      - field: entity_id
        operator: in
        values:
        - query: lancamentos_por_transacao
          column: route_id
        - query: lancamentos_de_tarifa
          column: route_id
  # ---------------------------------------------------------------- USUREMOT
  # Quem usou o canal: o pagador de toda transação que conta (a perna de origem, DEBIT, da mesma
  # transação, sem filtro de data nela: o débito de uma operação em duas fases leva a data da
  # reserva) e a conta de cliente creditada pela perna `principal` de uma liberação de
  # empréstimo. O canal preenchido entra aqui, como em `lancamentos`; o `case` do código fica em
  # `uso_por_mes`. A transação conta pelo crédito da perna cuja rota de operação tem o papel
  # `principal`: a transação só de tarifa, a recebida e a de rota `fora` não fazem ninguém
  # usuário (como em `partes_por_produto`). O filtro `route_id nin rotas_sem_papel_principal`
  # exclui a perna de papel `retencao`, `tarifa` ou `fora` e mantém a perna sem rota de operação:
  # numa transferência entre ledgers, o crédito da parte de origem é o da ponte, que não tem
  # rota de operação num ledger que não valida rotas. As guardas de `lancamentos_sem_rota` e de
  # `pernas_externas_sem_rota` já recusam toda perna sem rota que não seja a ponte de um grupo. O
  # filtro `id nin` tira a perna que não é de ponte e usa a rota de uma ponte de papel não
  # principal. Num ledger que valida rotas ele não tira linha (o Midaz recusa essa perna); fica
  # para o ledger que não valida rotas. O papel não entra no `groupBy`: o motor recusa agrupar por
  # coluna que falta em alguma linha, e a ponte não tem rota. Uma linha por transação:
  # `marca_da_transacao` lê a marca de cada uma e `uso_com_rota` a junta.
  - name: uso_lido
    description: Os créditos do trimestre com a conta da perna de origem da mesma transação, por
      rota, transação e mês.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns:
          situacao: status
          estornaDe: parent_transaction_id
          rotaTransacao: route_id
          canalCru: sub_type
        type: inner
      - table: transaction  # anti-junção: esta transação foi desfeita?
        match: {transaction_id: parent_transaction_id}
        columns: {estornadaPor: parent_transaction_id}
      - table: operation
        match: {transaction_id: transaction_id}
        columns: {contaCliente: account_id, tipoOrigem: type, ladoOrigem: direction}
        type: inner
    derive:
      - {as: mes, from: created_at, apply: month}
      # Preenche o canal antes do agrupamento: `sub_type` e `scheme` podem ser nulos, e o
      # agrupamento do motor recusa chave de grupo vazia. O valor que a instituição lista fica, e
      # o vazio ou o não listado vira `semCanal`. Escreva aqui os mesmos valores do `case` do
      # código: ele recusa `semCanal`, só nas linhas de produto; a tarifa e o Pix recebido geram
      # sem canal. Esta leitura não mapeia código nenhum.
    compute:
      - as: canalBruto
        case:
          column: canalCru
          when:
            "app": {column: canalCru}
            "internet": {column: canalCru}
          otherwise: {constant: semCanal}
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: balance_affected, operator: eq, values: [true]}
      - {field: asset_code, operator: eq, values: [BRL]}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: situacao, operator: eq, values: [APPROVED]}
      - {field: estornaDe, operator: isNull}
      - {field: estornadaPor, operator: isNull}
      - field: route_id
        operator: nin
        values:
        - query: rotas_sem_papel_principal
          column: entity_id
      - field: id
        operator: nin
        values:
        - query: pernas_comuns_em_rota_de_ponte
          column: id
        - query: pernas_externas_fora_de_grupo_em_rota_de_ponte
          column: id
      - {field: type, operator: eq, values: [CREDIT]}
      - {field: tipoOrigem, operator: eq, values: [DEBIT]}
      - {field: ladoOrigem, operator: eq, values: [debit]}
    aggregate:
      groupBy: [contaCliente, rotaTransacao, canalBruto, transaction_id, mes]
      measures:
        - {as: transacoes, fn: countDistinct, of: transaction_id}
  # Junta a rota (o produto) e a marca crua do trilho à linha de cada transação. A junção deixa
  # a marca vazia na transação sem documento ou sem a chave; `uso_marcado` a preenche, e nenhum
  # agrupamento a lê.
  - name: uso_com_rota
    from: uso_lido
    join:
      - query: rotas_classificadas
        match: {rotaTransacao: entity_id}
      - query: marca_da_transacao
        match: {transaction_id: transacaoDaMarca}
  # Preenche a marca de toda linha, como `lancamentos_marcados`, e calcula o produto da rota. A
  # cadeia de baixo lê a marca só nas linhas do produto 09.
  - name: uso_marcado
    description: Os créditos do trimestre por transação, com a marca preenchida e o produto da
      rota.
    from: uso_com_rota
    compute:
      - as: marcaBruta
        case:
          column: marcaBrutaCrua
          when:
            CASHOUT: {constant: CASHOUT}
            REFUND_CASHOUT: {constant: REFUND_CASHOUT}
            CASHIN_CAUTELAR_HOLD: {constant: CASHIN_CAUTELAR_HOLD}
            CASHIN_RELEASE_DEBIT: {constant: CASHIN_RELEASE_DEBIT}
          otherwise: {constant: semMarca}
      - as: produto
        case:
          column: metadata.cadoc6209Produto
          when:
            "01": {constant: "01"}
            "02": {constant: "02"}
            "03": {constant: "03"}
            "04": {constant: "04"}
            "06": {constant: "06"}
            "09": {constant: "09"}
            "10": {constant: "10"}
            fora: {constant: fora}
          otherwise: refuse
  # Copia a marca só nas linhas do produto 09. As outras linhas levam `naoPix`, com a marca que
  # tiverem: a tarifa, o TED e o empréstimo não têm marca, e o Pix recebido tem outra. O `case`
  # recusa o produto que não lista. `produtoDaPerna` guarda o produto de antes: a composição de
  # baixo calcula `produto` de novo e o motor não deixa um cálculo ler a coluna que ele mesmo
  # devolve.
  - name: pix_btg_do_09
    description: A marca do trilho, lida só nas linhas do produto 09.
    from: partes_por_produto
    compute:
      - as: marcaDo09
        case:
          column: produto
          when:
            "01": {constant: naoPix}
            "02": {constant: naoPix}
            "03": {constant: naoPix}
            "04": {constant: naoPix}
            "06": {constant: naoPix}
            "10": {constant: naoPix}
            fora: {constant: naoPix}
            "09": {column: marcaBruta}
          otherwise: refuse
      - as: produtoDaPerna
        case: {column: produto, when: {"-": {column: produto}}, otherwise: {column: produto}}
  # Pix BTG, valor `conta`. Cada marca que o BTG grava no 09: `CASHOUT` é o Pix enviado (o de
  # dentro do mesmo PSP também) e conta no 09; `REFUND_CASHOUT` e `CASHIN_CAUTELAR_HOLD` são a
  # devolução de um Pix recebido, e conta no 09; `CASHIN_RELEASE_DEBIT` é a liberação de um Pix
  # bloqueado e fica fora do 09. Marca que o bloco não lista, ou linha do 09 sem marca, recusa a
  # geração: um Pix enviado que o trilho não marcou é um fato que a instituição precisa ver.
  - name: pix_btg_classificado
    description: O produto de cada linha, com a devolução do trilho no valor da opção.
    from: pix_btg_do_09
    compute:
      - as: produto
        case:
          column: marcaDo09
          when:
            naoPix: {column: produtoDaPerna}
            CASHOUT: {column: produtoDaPerna}
            REFUND_CASHOUT: {column: produtoDaPerna}
            CASHIN_CAUTELAR_HOLD: {column: produtoDaPerna}
            CASHIN_RELEASE_DEBIT: {constant: fora}
          otherwise: refuse
  - name: operacoes_por_perna
    from: pix_btg_classificado
    compute:
      # No produto 03, cada crédito é uma transação (nota 2 da TEC, M p.19; analogia nossa).
      - as: quantidadeDoProduto
        case:
          column: produto
          when:
            '03':
              column: linhasDaPerna
          otherwise:
            column: transacoesDoProduto
  # A mesma cadeia no USUREMOT: a perna lida como o 09 a lê tem o mesmo produto aqui. Copia a marca
  # só nas linhas do produto 09. As outras linhas levam `naoPix`, com a marca que tiverem: a
  # tarifa, o TED e o empréstimo não têm marca, e o Pix recebido tem outra. O `case` recusa o
  # produto que não lista. `produtoDaPerna` guarda o produto de antes: a composição de baixo
  # calcula `produto` de novo e o motor não deixa um cálculo ler a coluna que ele mesmo devolve.
  - name: uso_pix_btg_do_09
    description: A marca do trilho, lida só nas linhas do produto 09.
    from: uso_marcado
    compute:
      - as: marcaDo09
        case:
          column: produto
          when:
            "01": {constant: naoPix}
            "02": {constant: naoPix}
            "03": {constant: naoPix}
            "04": {constant: naoPix}
            "06": {constant: naoPix}
            "10": {constant: naoPix}
            fora: {constant: naoPix}
            "09": {column: marcaBruta}
          otherwise: refuse
      - as: produtoDaPerna
        case: {column: produto, when: {"-": {column: produto}}, otherwise: {column: produto}}
  # A mesma cadeia no USUREMOT: a perna lida como o 09 a lê tem o mesmo produto aqui. Pix BTG,
  # valor `conta`. Cada marca que o BTG grava no 09: `CASHOUT` é o Pix enviado (o de dentro do
  # mesmo PSP também) e conta no 09; `REFUND_CASHOUT` e `CASHIN_CAUTELAR_HOLD` são a devolução
  # de um Pix recebido, e conta no 09; `CASHIN_RELEASE_DEBIT` é a liberação de um Pix bloqueado e
  # fica fora do 09. Marca que o bloco não lista, ou linha do 09 sem marca, recusa a geração: um
  # Pix enviado que o trilho não marcou é um fato que a instituição precisa ver.
  - name: uso_pix_btg_classificado
    description: O produto de cada linha, com a devolução do trilho no valor da opção.
    from: uso_pix_btg_do_09
    compute:
      - as: produto
        case:
          column: marcaDo09
          when:
            naoPix: {column: produtoDaPerna}
            CASHOUT: {column: produtoDaPerna}
            REFUND_CASHOUT: {column: produtoDaPerna}
            CASHIN_CAUTELAR_HOLD: {column: produtoDaPerna}
            CASHIN_RELEASE_DEBIT: {constant: fora}
          otherwise: refuse
  # O produto já vem da cadeia acima, com a marca do trilho: a transação de produto `fora`
  # (tarifa, Pix recebido, a devolução que o bloco tira do 09) não faz usuário.
  - name: uso_por_mes
    from: uso_pix_btg_classificado
    compute:
      - as: canal
        case:
          column: canalBruto
          when:
            "app": {constant: "01"}
            "internet": {constant: "03"}
          otherwise: refuse
    filters:
      - {field: produto, operator: nin, values: [fora]}
    aggregate:
      groupBy: [contaCliente, canal, mes]
      measures:
        - {as: transacoesDoMes, fn: sum, of: transacoes}
```

**Bloco `devolucao-pix-jd`.**

```yaml
# bloco devolucao-pix-jd
# Devolução de Pix enviada pela instituição, no trilho Pix JD, valor `fora`: a devolução fica
# fora do 09. As marcas são `metadata.flow` e `metadata.direction` da transação. O bloco lê as
# marcas só nas linhas do produto 09; as outras linhas passam sem mudança. Uma opção cobre a
# devolução voluntária e a do MED. O TED não é Pix: as devoluções dele não entram nesta
# opção. Este bloco parte do bloco `canal-coluna` (monte os dois, o canal primeiro): ele troca
# `lancamentos` pela leitura por transação e deixa o canal da coluna como está. Quem usa outra
# forma de canal faz a mesma mudança nas consultas dessa forma. O único valor que o bloco grava é
# `fora`. Atenção: a forma deste bloco vem da documentação do Midaz (o guia do agente), não do
# código do trilho Pix JD. Ela precisa ser conferida sobre lançamentos reais antes do uso: o motor
# carrega e planeja o bloco, e nenhum cenário de homologação o executa sobre lançamentos. O
# USUREMOT lê a mesma marca, no mesmo lugar: a perna que o bloco tira do 09 também deixa o titular
# debitado fora dos usuários do canal. A prévia lê só consulta que lê uma tabela. Aqui a
# leitura dos lançamentos é uma composição: para ver os lançamentos por mês e por rota, abra a
# prévia de `lancamentos_por_transacao`, que lê a tabela.
queries:
  # ---------------------------------------------------------------- razão
  # Só a transação aprovada que não desfaz outra nem foi desfeita. O valor cru do canal está em
  # `transaction.sub_type` (minúscula). Se a instituição o grava em `transaction.scheme`
  # (maiúscula), troque `sub_type` por `scheme` aqui, em `uso_lido`, e no bloco `canal-coluna`, em
  # `liberacoes_lidas` (as três leituras leem a coluna). Escreva os valores em maiúscula no `case`
  # de `lancamentos_por_transacao`, de `uso_lido` e de `uso_por_mes`, e, no bloco `canal-coluna`, no
  # de `operacoes_por_mes`, de `liberacoes_trimestre` e de `uso_de_liberacoes`. O razão leva o
  # canal preenchido, sem código: a tarifa e o Pix recebido não têm canal e precisam gerar. Uma
  # linha por transação: `marca_da_transacao` lê a marca de cada uma e `lancamentos` a junta.
  - name: lancamentos_por_transacao
    description: Os lançamentos do trimestre, somados por rota e por transação.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns:
          situacao: status
          estornaDe: parent_transaction_id
          rotaTransacao: route_id
          canalCru: sub_type
        type: inner
      - table: transaction  # anti-junção: esta transação foi desfeita?
        match: {transaction_id: parent_transaction_id}
        columns: {estornadaPor: parent_transaction_id}  # nunca {estornadaPor: id}: 38 s contra 6 s
    derive:
      - {as: mes, from: created_at, apply: month}
      # Preenche o canal antes do agrupamento: `sub_type` e `scheme` podem ser nulos, e o
      # agrupamento do motor recusa chave de grupo vazia. O valor que a instituição lista fica, e
      # o vazio ou o não listado vira `semCanal`. Escreva aqui os mesmos valores do `case` do
      # código: ele recusa `semCanal`, só nas linhas de produto; a tarifa e o Pix recebido geram
      # sem canal. Esta leitura não mapeia código nenhum.
    compute:
      - as: canalBruto
        case:
          column: canalCru
          when:
            "app": {column: canalCru}
            "internet": {column: canalCru}
          otherwise: {constant: semCanal}
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: balance_affected, operator: eq, values: [true]}
      - {field: asset_code, operator: eq, values: [BRL]}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: situacao, operator: eq, values: [APPROVED]}
      - field: type
        operator: nin
        values:
        - ON_HOLD
        - RELEASE
        - BLOCK
        - UNBLOCK
        - FEE_SETTLEMENT
        - FEE_REFUND
      - {field: route_id, operator: notNull}
      - {field: estornaDe, operator: isNull}
      - {field: estornadaPor, operator: isNull}
    aggregate:
      groupBy: [mes, rotaTransacao, route_id, canalBruto, transaction_id, type, direction]
      measures:
        - {as: transacoes, fn: countDistinct, of: transaction_id}
        - {as: linhas, fn: count, of: id}
        - {as: valor, fn: sum, of: amount}
  # A marca que o trilho grava na transação (`metadata.flow` e `metadata.direction`, coleção
  # `transaction` de `midaz_transaction_mongodb`). A coleção não tem organização: o escopo da
  # instituição a marca como compartilhada, e a junção por `transaction_id` = `entity_id` deixa
  # a leitura dentro do trimestre. Esta consulta só devolve o valor cru; o `case` que o lê fica em
  # `pix_jd_do_09`, e só nas linhas do 09.
  - name: marca_da_transacao
    description: O valor cru da marca que o trilho gravou na metadata de cada transação lida.
    dataSource: midaz_transaction_mongodb
    table: transaction
    filters:
      - field: entity_id
        operator: in
        values:
        - query: lancamentos_por_transacao
          column: transaction_id
        - query: uso_lido
          column: transaction_id
    compute:
      - as: transacaoDaMarca
        case: {column: entity_id, when: {"-": {column: entity_id}}, otherwise: {column: entity_id}}
      - as: marcaFluxoCrua
        case:
          column: metadata.flow
          when:
            '-':
              column: metadata.flow
          otherwise:
            column: metadata.flow
      - as: marcaDirecaoCrua
        case:
          column: metadata.direction
          when:
            '-':
              column: metadata.direction
          otherwise:
            column: metadata.direction
    select: [metadata.flow, metadata.direction]
  # Junta a marca crua à linha de cada transação. A junção deixa a marca vazia na transação
  # que não tem documento ou não tem a chave: o agrupamento do motor recusa chave de grupo vazia,
  # e por isso o agrupamento fica duas consultas abaixo, depois de `lancamentos_marcados` preencher
  # a marca.
  - name: lancamentos_com_marca
    description: Os lançamentos do trimestre por transação, com o valor cru da marca da metadata.
    from: lancamentos_por_transacao
    join:
      - query: marca_da_transacao
        match: {transaction_id: transacaoDaMarca}
  # Preenche a marca de toda linha: o valor que o bloco conhece fica, e a marca vazia ou que o bloco
  # não conhece vira `semMarca`. O produto 09 com `semMarca` recusa mais abaixo; fora do 09 a marca
  # não se lê.
  - name: lancamentos_marcados
    description: Os lançamentos por transação com a marca preenchida em toda linha.
    from: lancamentos_com_marca
    compute:
      - as: marcaFluxo
        case:
          column: marcaFluxoCrua
          when:
            CASH_OUT: {constant: CASH_OUT}
            P2P: {constant: P2P}
            REFUND: {constant: REFUND}
            MED: {constant: MED}
          otherwise: {constant: semMarca}
      - as: marcaDirecao
        case:
          column: marcaDirecaoCrua
          when:
            IN: {constant: IN}
            OUT: {constant: OUT}
          otherwise: {constant: semMarca}
  # Volta ao grão de antes, agrupando pela marca preenchida, nunca pela crua.
  - name: lancamentos
    description: Os lançamentos do trimestre, somados por rota, com a marca da metadata.
    from: lancamentos_marcados
    aggregate:
      groupBy: [mes, rotaTransacao, route_id, canalBruto, marcaFluxo, marcaDirecao, type, direction]
      measures:
        - {as: transacoes, fn: sum, of: transacoes}
        - {as: linhas, fn: sum, of: linhas}
        - {as: valor, fn: sum, of: valor}
  # Só as rotas de operação que uma perna do trimestre usa: uma rota sem uso não precisa de
  # chave.
  - name: pernas_classificadas
    description: O papel de cada rota de operação que uma perna do trimestre usa.
    dataSource: midaz_transaction_mongodb
    table: operationroute
    select: [entity_id, metadata.cadoc6209Papel]
    filters:
      - field: entity_id
        operator: in
        values:
        - query: lancamentos_por_transacao
          column: route_id
        - query: lancamentos_de_tarifa
          column: route_id
  # ---------------------------------------------------------------- USUREMOT
  # Quem usou o canal: o pagador de toda transação que conta (a perna de origem, DEBIT, da mesma
  # transação, sem filtro de data nela: o débito de uma operação em duas fases leva a data da
  # reserva) e a conta de cliente creditada pela perna `principal` de uma liberação de
  # empréstimo. O canal preenchido entra aqui, como em `lancamentos`; o `case` do código fica em
  # `uso_por_mes`. A transação conta pelo crédito da perna cuja rota de operação tem o papel
  # `principal`: a transação só de tarifa, a recebida e a de rota `fora` não fazem ninguém
  # usuário (como em `partes_por_produto`). O filtro `route_id nin rotas_sem_papel_principal`
  # exclui a perna de papel `retencao`, `tarifa` ou `fora` e mantém a perna sem rota de operação:
  # numa transferência entre ledgers, o crédito da parte de origem é o da ponte, que não tem
  # rota de operação num ledger que não valida rotas. As guardas de `lancamentos_sem_rota` e de
  # `pernas_externas_sem_rota` já recusam toda perna sem rota que não seja a ponte de um grupo. O
  # filtro `id nin` tira a perna que não é de ponte e usa a rota de uma ponte de papel não
  # principal. Num ledger que valida rotas ele não tira linha (o Midaz recusa essa perna); fica
  # para o ledger que não valida rotas. O papel não entra no `groupBy`: o motor recusa agrupar por
  # coluna que falta em alguma linha, e a ponte não tem rota. Uma linha por transação:
  # `marca_da_transacao` lê a marca de cada uma e `uso_com_rota` a junta.
  - name: uso_lido
    description: Os créditos do trimestre com a conta da perna de origem da mesma transação, por
      rota, transação e mês.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns:
          situacao: status
          estornaDe: parent_transaction_id
          rotaTransacao: route_id
          canalCru: sub_type
        type: inner
      - table: transaction  # anti-junção: esta transação foi desfeita?
        match: {transaction_id: parent_transaction_id}
        columns: {estornadaPor: parent_transaction_id}
      - table: operation
        match: {transaction_id: transaction_id}
        columns: {contaCliente: account_id, tipoOrigem: type, ladoOrigem: direction}
        type: inner
    derive:
      - {as: mes, from: created_at, apply: month}
      # Preenche o canal antes do agrupamento: `sub_type` e `scheme` podem ser nulos, e o
      # agrupamento do motor recusa chave de grupo vazia. O valor que a instituição lista fica, e
      # o vazio ou o não listado vira `semCanal`. Escreva aqui os mesmos valores do `case` do
      # código: ele recusa `semCanal`, só nas linhas de produto; a tarifa e o Pix recebido geram
      # sem canal. Esta leitura não mapeia código nenhum.
    compute:
      - as: canalBruto
        case:
          column: canalCru
          when:
            "app": {column: canalCru}
            "internet": {column: canalCru}
          otherwise: {constant: semCanal}
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: balance_affected, operator: eq, values: [true]}
      - {field: asset_code, operator: eq, values: [BRL]}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: situacao, operator: eq, values: [APPROVED]}
      - {field: estornaDe, operator: isNull}
      - {field: estornadaPor, operator: isNull}
      - field: route_id
        operator: nin
        values:
        - query: rotas_sem_papel_principal
          column: entity_id
      - field: id
        operator: nin
        values:
        - query: pernas_comuns_em_rota_de_ponte
          column: id
        - query: pernas_externas_fora_de_grupo_em_rota_de_ponte
          column: id
      - {field: type, operator: eq, values: [CREDIT]}
      - {field: tipoOrigem, operator: eq, values: [DEBIT]}
      - {field: ladoOrigem, operator: eq, values: [debit]}
    aggregate:
      groupBy: [contaCliente, rotaTransacao, canalBruto, transaction_id, mes]
      measures:
        - {as: transacoes, fn: countDistinct, of: transaction_id}
  # Junta a rota (o produto) e a marca crua do trilho à linha de cada transação. A junção deixa
  # a marca vazia na transação sem documento ou sem a chave; `uso_marcado` a preenche, e nenhum
  # agrupamento a lê.
  - name: uso_com_rota
    from: uso_lido
    join:
      - query: rotas_classificadas
        match: {rotaTransacao: entity_id}
      - query: marca_da_transacao
        match: {transaction_id: transacaoDaMarca}
  # Preenche a marca de toda linha, como `lancamentos_marcados`, e calcula o produto da rota. A
  # cadeia de baixo lê a marca só nas linhas do produto 09.
  - name: uso_marcado
    description: Os créditos do trimestre por transação, com a marca preenchida e o produto da
      rota.
    from: uso_com_rota
    compute:
      - as: marcaFluxo
        case:
          column: marcaFluxoCrua
          when:
            CASH_OUT: {constant: CASH_OUT}
            P2P: {constant: P2P}
            REFUND: {constant: REFUND}
            MED: {constant: MED}
          otherwise: {constant: semMarca}
      - as: marcaDirecao
        case:
          column: marcaDirecaoCrua
          when:
            IN: {constant: IN}
            OUT: {constant: OUT}
          otherwise: {constant: semMarca}
      - as: produto
        case:
          column: metadata.cadoc6209Produto
          when:
            "01": {constant: "01"}
            "02": {constant: "02"}
            "03": {constant: "03"}
            "04": {constant: "04"}
            "06": {constant: "06"}
            "09": {constant: "09"}
            "10": {constant: "10"}
            fora: {constant: fora}
          otherwise: refuse
  # Copia a marca só nas linhas do produto 09. As outras linhas levam `naoPix`, com a marca que
  # tiverem: a tarifa, o TED e o empréstimo não têm marca, e o Pix recebido tem outra. O `case`
  # recusa o produto que não lista. `produtoDaPerna` guarda o produto de antes: a composição de
  # baixo calcula `produto` de novo e o motor não deixa um cálculo ler a coluna que ele mesmo
  # devolve.
  - name: pix_jd_do_09
    description: As duas marcas do trilho, lidas só nas linhas do produto 09.
    from: partes_por_produto
    compute:
      - as: fluxoDo09
        case:
          column: produto
          when:
            "01": {constant: naoPix}
            "02": {constant: naoPix}
            "03": {constant: naoPix}
            "04": {constant: naoPix}
            "06": {constant: naoPix}
            "10": {constant: naoPix}
            fora: {constant: naoPix}
            "09": {column: marcaFluxo}
          otherwise: refuse
      - as: direcaoDo09
        case:
          column: produto
          when:
            "01": {constant: naoPix}
            "02": {constant: naoPix}
            "03": {constant: naoPix}
            "04": {constant: naoPix}
            "06": {constant: naoPix}
            "10": {constant: naoPix}
            fora: {constant: naoPix}
            "09": {column: marcaDirecao}
          otherwise: refuse
      - as: produtoDaPerna
        case: {column: produto, when: {"-": {column: produto}}, otherwise: {column: produto}}
  # Junta as duas marcas numa só. `CASH_OUT` e `P2P` são o Pix enviado; `REFUND` e `MED` são
  # devolução, e a direção diz de que lado: `OUT` é a que a instituição enviou. Valor que o
  # bloco não lista recusa.
  - name: pix_jd_marca
    description: A marca única do Pix JD, a partir do fluxo e da direção.
    from: pix_jd_do_09
    compute:
      - as: marcaJd
        case:
          column: fluxoDo09
          when:
            naoPix: {constant: naoPix}
            CASH_OUT: {constant: envio}
            P2P: {constant: envio}
            REFUND: {column: direcaoDo09}
            MED: {column: direcaoDo09}
          otherwise: refuse
  # Pix JD, valor `fora`: a devolução que a instituição envia (`OUT`) fica fora do 09. O `P2P`
  # conta como Pix enviado: é a leitura que fazemos da documentação. Devolução com direção
  # `IN` no 09 recusa a geração: a documentação a dá como recebida, e uma linha assim no 09 é
  # um fato que a instituição precisa ver.
  - name: pix_jd_classificado
    description: O produto de cada linha, com a devolução do trilho fora do 09.
    from: pix_jd_marca
    compute:
      - as: produto
        case:
          column: marcaJd
          when:
            naoPix: {column: produtoDaPerna}
            envio: {column: produtoDaPerna}
            OUT: {constant: fora}
          otherwise: refuse
  - name: operacoes_por_perna
    from: pix_jd_classificado
    compute:
      # No produto 03, cada crédito é uma transação (nota 2 da TEC, M p.19; analogia nossa).
      - as: quantidadeDoProduto
        case:
          column: produto
          when:
            '03':
              column: linhasDaPerna
          otherwise:
            column: transacoesDoProduto
  # A mesma cadeia no USUREMOT: a perna lida como o 09 a lê tem o mesmo produto aqui. Copia a marca
  # só nas linhas do produto 09. As outras linhas levam `naoPix`, com a marca que tiverem: a
  # tarifa, o TED e o empréstimo não têm marca, e o Pix recebido tem outra. O `case` recusa o
  # produto que não lista. `produtoDaPerna` guarda o produto de antes: a composição de baixo
  # calcula `produto` de novo e o motor não deixa um cálculo ler a coluna que ele mesmo devolve.
  - name: uso_pix_jd_do_09
    description: As duas marcas do trilho, lidas só nas linhas do produto 09.
    from: uso_marcado
    compute:
      - as: fluxoDo09
        case:
          column: produto
          when:
            "01": {constant: naoPix}
            "02": {constant: naoPix}
            "03": {constant: naoPix}
            "04": {constant: naoPix}
            "06": {constant: naoPix}
            "10": {constant: naoPix}
            fora: {constant: naoPix}
            "09": {column: marcaFluxo}
          otherwise: refuse
      - as: direcaoDo09
        case:
          column: produto
          when:
            "01": {constant: naoPix}
            "02": {constant: naoPix}
            "03": {constant: naoPix}
            "04": {constant: naoPix}
            "06": {constant: naoPix}
            "10": {constant: naoPix}
            fora: {constant: naoPix}
            "09": {column: marcaDirecao}
          otherwise: refuse
      - as: produtoDaPerna
        case: {column: produto, when: {"-": {column: produto}}, otherwise: {column: produto}}
  # A mesma cadeia no USUREMOT: a perna lida como o 09 a lê tem o mesmo produto aqui. Junta as duas
  # marcas numa só. `CASH_OUT` e `P2P` são o Pix enviado; `REFUND` e `MED` são devolução, e a
  # direção diz de que lado: `OUT` é a que a instituição enviou. Valor que o bloco não lista
  # recusa.
  - name: uso_pix_jd_marca
    description: A marca única do Pix JD, a partir do fluxo e da direção.
    from: uso_pix_jd_do_09
    compute:
      - as: marcaJd
        case:
          column: fluxoDo09
          when:
            naoPix: {constant: naoPix}
            CASH_OUT: {constant: envio}
            P2P: {constant: envio}
            REFUND: {column: direcaoDo09}
            MED: {column: direcaoDo09}
          otherwise: refuse
  # A mesma cadeia no USUREMOT: a perna lida como o 09 a lê tem o mesmo produto aqui. Pix JD, valor
  # `fora`: a devolução que a instituição envia (`OUT`) fica fora do 09. O `P2P` conta como Pix
  # enviado: é a leitura que fazemos da documentação. Devolução com direção `IN` no 09 recusa
  # a geração: a documentação a dá como recebida, e uma linha assim no 09 é um fato que a
  # instituição precisa ver.
  - name: uso_pix_jd_classificado
    description: O produto de cada linha, com a devolução do trilho fora do 09.
    from: uso_pix_jd_marca
    compute:
      - as: produto
        case:
          column: marcaJd
          when:
            naoPix: {column: produtoDaPerna}
            envio: {column: produtoDaPerna}
            OUT: {constant: fora}
          otherwise: refuse
  # O produto já vem da cadeia acima, com a marca do trilho: a transação de produto `fora`
  # (tarifa, Pix recebido, a devolução que o bloco tira do 09) não faz usuário.
  - name: uso_por_mes
    from: uso_pix_jd_classificado
    compute:
      - as: canal
        case:
          column: canalBruto
          when:
            "app": {constant: "01"}
            "internet": {constant: "03"}
          otherwise: refuse
    filters:
      - {field: produto, operator: nin, values: [fora]}
    aggregate:
      groupBy: [contaCliente, canal, mes]
      measures:
        - {as: transacoesDoMes, fn: sum, of: transacoes}
```

**Bloco `devolucao-ted-jd`.**

```yaml
# bloco devolucao-ted-jd
# Devolução de TED enviada pela instituição, no trilho TED JD: a devolução fica fora do 03. A
# marca é `metadata.flow` da transação, e o valor que o bloco lê é `REFUND`, o do chargeback de
# uma TED recebida e o do reembolso de uma TED enviada que volta (leitura nossa, do código do
# trilho). A leitura guarda só as transações com `flow` igual a `REFUND`: a transação sem
# documento de metadata, ou sem a chave, não tem etiqueta, conta no 03 como antes e não recusa a
# geração. O bloco lê a etiqueta só nas linhas do produto 03; as outras linhas passam sem
# mudança, e a perna de tarifa da devolução fica como está. Este bloco parte do bloco
# `canal-coluna` (monte os dois, o canal primeiro). Ele troca `operacoes_por_perna`, como os blocos
# de devolução de Pix: não se monta junto com um deles. A prévia lê só consulta que lê uma
# tabela. Aqui a leitura dos lançamentos é uma composição: para ver os lançamentos por mês e
# por rota, abra a prévia de `lancamentos_por_transacao`, que lê a tabela.
queries:
  # ---------------------------------------------------------------- razão
  # Só a transação aprovada que não desfaz outra nem foi desfeita. O valor cru do canal está em
  # `transaction.sub_type` (minúscula). Se a instituição o grava em `transaction.scheme`
  # (maiúscula), troque `sub_type` por `scheme` aqui, em `uso_lido`, e no bloco `canal-coluna`, em
  # `liberacoes_lidas` (as três leituras leem a coluna). Escreva os valores em maiúscula no `case`
  # de `lancamentos_por_transacao`, de `uso_lido` e de `uso_por_mes`, e, no bloco `canal-coluna`, no
  # de `operacoes_por_mes`, de `liberacoes_trimestre` e de `uso_de_liberacoes`. O razão leva o
  # canal preenchido, sem código: a tarifa e o Pix recebido não têm canal e precisam gerar. Uma
  # linha por transação: `marca_da_transacao` lê a marca de cada uma e `lancamentos` a junta.
  - name: lancamentos_por_transacao
    description: Os lançamentos do trimestre, somados por rota e por transação.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns:
          situacao: status
          estornaDe: parent_transaction_id
          rotaTransacao: route_id
          canalCru: sub_type
        type: inner
      - table: transaction  # anti-junção: esta transação foi desfeita?
        match: {transaction_id: parent_transaction_id}
        columns: {estornadaPor: parent_transaction_id}  # nunca {estornadaPor: id}: 38 s contra 6 s
    derive:
      - {as: mes, from: created_at, apply: month}
      # Preenche o canal antes do agrupamento: `sub_type` e `scheme` podem ser nulos, e o
      # agrupamento do motor recusa chave de grupo vazia. O valor que a instituição lista fica, e
      # o vazio ou o não listado vira `semCanal`. Escreva aqui os mesmos valores do `case` do
      # código: ele recusa `semCanal`, só nas linhas de produto; a tarifa e o Pix recebido geram
      # sem canal. Esta leitura não mapeia código nenhum.
    compute:
      - as: canalBruto
        case:
          column: canalCru
          when:
            "app": {column: canalCru}
            "internet": {column: canalCru}
          otherwise: {constant: semCanal}
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: balance_affected, operator: eq, values: [true]}
      - {field: asset_code, operator: eq, values: [BRL]}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: situacao, operator: eq, values: [APPROVED]}
      - field: type
        operator: nin
        values:
        - ON_HOLD
        - RELEASE
        - BLOCK
        - UNBLOCK
        - FEE_SETTLEMENT
        - FEE_REFUND
      - {field: route_id, operator: notNull}
      - {field: estornaDe, operator: isNull}
      - {field: estornadaPor, operator: isNull}
    aggregate:
      groupBy: [mes, rotaTransacao, route_id, canalBruto, transaction_id, type, direction]
      measures:
        - {as: transacoes, fn: countDistinct, of: transaction_id}
        - {as: linhas, fn: count, of: id}
        - {as: valor, fn: sum, of: amount}
  # A marca que o trilho grava na transação (`metadata.flow`, coleção `transaction` de
  # `midaz_transaction_mongodb`). A coleção não tem organização: o escopo da instituição a
  # marca como compartilhada, e a junção por `transaction_id` = `entity_id` deixa a leitura dentro
  # do trimestre. Esta consulta só devolve o valor cru e só das transações que têm a chave, com
  # a etiqueta `devolucao`; o `case` que o lê fica em `ted_jd_do_03`, e só nas linhas do 03.
  - name: marca_da_transacao
    description: O valor cru da marca que o trilho gravou na metadata de cada transação lida.
    dataSource: midaz_transaction_mongodb
    table: transaction
    filters:
      - field: entity_id
        operator: in
        values:
        - query: lancamentos_por_transacao
          column: transaction_id
        - query: uso_lido
          column: transaction_id
      - {field: metadata.flow, operator: eq, values: [REFUND]}
    compute:
      - as: transacaoDaMarca
        case: {column: entity_id, when: {"-": {column: entity_id}}, otherwise: {column: entity_id}}
      - as: marcaDevolucaoCrua
        case:
          column: metadata.flow
          when:
            '-':
              constant: devolucao
          otherwise:
            constant: devolucao
    select: [metadata.flow]
  # Junta a marca crua à linha de cada transação. A junção deixa a marca vazia na transação
  # que não tem documento ou não tem a chave: o agrupamento do motor recusa chave de grupo vazia,
  # e por isso o agrupamento fica duas consultas abaixo, depois de `lancamentos_marcados` preencher
  # a marca.
  - name: lancamentos_com_marca
    description: Os lançamentos do trimestre por transação, com o valor cru da marca da metadata.
    from: lancamentos_por_transacao
    join:
      - query: marca_da_transacao
        match: {transaction_id: transacaoDaMarca}
  # Preenche a marca de toda linha: o valor que o bloco conhece fica, e a marca vazia ou que o bloco
  # não conhece vira `semMarca`. O produto 09 com `semMarca` recusa mais abaixo; fora do 09 a marca
  # não se lê.
  - name: lancamentos_marcados
    description: Os lançamentos por transação com a marca preenchida em toda linha.
    from: lancamentos_com_marca
    compute:
      - as: marcaDevolucao
        case:
          column: marcaDevolucaoCrua
          when:
            devolucao: {constant: devolucao}
          otherwise: {constant: semMarca}
  # Volta ao grão de antes, agrupando pela marca preenchida, nunca pela crua.
  - name: lancamentos
    description: Os lançamentos do trimestre, somados por rota, com a marca da metadata.
    from: lancamentos_marcados
    aggregate:
      groupBy: [mes, rotaTransacao, route_id, canalBruto, marcaDevolucao, type, direction]
      measures:
        - {as: transacoes, fn: sum, of: transacoes}
        - {as: linhas, fn: sum, of: linhas}
        - {as: valor, fn: sum, of: valor}
  # Só as rotas de operação que uma perna do trimestre usa: uma rota sem uso não precisa de
  # chave.
  - name: pernas_classificadas
    description: O papel de cada rota de operação que uma perna do trimestre usa.
    dataSource: midaz_transaction_mongodb
    table: operationroute
    select: [entity_id, metadata.cadoc6209Papel]
    filters:
      - field: entity_id
        operator: in
        values:
        - query: lancamentos_por_transacao
          column: route_id
        - query: lancamentos_de_tarifa
          column: route_id
  # ---------------------------------------------------------------- USUREMOT
  # Quem usou o canal: o pagador de toda transação que conta (a perna de origem, DEBIT, da mesma
  # transação, sem filtro de data nela: o débito de uma operação em duas fases leva a data da
  # reserva) e a conta de cliente creditada pela perna `principal` de uma liberação de
  # empréstimo. O canal preenchido entra aqui, como em `lancamentos`; o `case` do código fica em
  # `uso_por_mes`. A transação conta pelo crédito da perna cuja rota de operação tem o papel
  # `principal`: a transação só de tarifa, a recebida e a de rota `fora` não fazem ninguém
  # usuário (como em `partes_por_produto`). O filtro `route_id nin rotas_sem_papel_principal`
  # exclui a perna de papel `retencao`, `tarifa` ou `fora` e mantém a perna sem rota de operação:
  # numa transferência entre ledgers, o crédito da parte de origem é o da ponte, que não tem
  # rota de operação num ledger que não valida rotas. As guardas de `lancamentos_sem_rota` e de
  # `pernas_externas_sem_rota` já recusam toda perna sem rota que não seja a ponte de um grupo. O
  # filtro `id nin` tira a perna que não é de ponte e usa a rota de uma ponte de papel não
  # principal. Num ledger que valida rotas ele não tira linha (o Midaz recusa essa perna); fica
  # para o ledger que não valida rotas. O papel não entra no `groupBy`: o motor recusa agrupar por
  # coluna que falta em alguma linha, e a ponte não tem rota. Uma linha por transação:
  # `marca_da_transacao` lê a marca de cada uma e `uso_com_rota` a junta.
  - name: uso_lido
    description: Os créditos do trimestre com a conta da perna de origem da mesma transação, por
      rota, transação e mês.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns:
          situacao: status
          estornaDe: parent_transaction_id
          rotaTransacao: route_id
          canalCru: sub_type
        type: inner
      - table: transaction  # anti-junção: esta transação foi desfeita?
        match: {transaction_id: parent_transaction_id}
        columns: {estornadaPor: parent_transaction_id}
      - table: operation
        match: {transaction_id: transaction_id}
        columns: {contaCliente: account_id, tipoOrigem: type, ladoOrigem: direction}
        type: inner
    derive:
      - {as: mes, from: created_at, apply: month}
      # Preenche o canal antes do agrupamento: `sub_type` e `scheme` podem ser nulos, e o
      # agrupamento do motor recusa chave de grupo vazia. O valor que a instituição lista fica, e
      # o vazio ou o não listado vira `semCanal`. Escreva aqui os mesmos valores do `case` do
      # código: ele recusa `semCanal`, só nas linhas de produto; a tarifa e o Pix recebido geram
      # sem canal. Esta leitura não mapeia código nenhum.
    compute:
      - as: canalBruto
        case:
          column: canalCru
          when:
            "app": {column: canalCru}
            "internet": {column: canalCru}
          otherwise: {constant: semCanal}
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: balance_affected, operator: eq, values: [true]}
      - {field: asset_code, operator: eq, values: [BRL]}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: situacao, operator: eq, values: [APPROVED]}
      - {field: estornaDe, operator: isNull}
      - {field: estornadaPor, operator: isNull}
      - field: route_id
        operator: nin
        values:
        - query: rotas_sem_papel_principal
          column: entity_id
      - field: id
        operator: nin
        values:
        - query: pernas_comuns_em_rota_de_ponte
          column: id
        - query: pernas_externas_fora_de_grupo_em_rota_de_ponte
          column: id
      - {field: type, operator: eq, values: [CREDIT]}
      - {field: tipoOrigem, operator: eq, values: [DEBIT]}
      - {field: ladoOrigem, operator: eq, values: [debit]}
    aggregate:
      groupBy: [contaCliente, rotaTransacao, canalBruto, transaction_id, mes]
      measures:
        - {as: transacoes, fn: countDistinct, of: transaction_id}
  # Junta a rota (o produto) e a marca crua do trilho à linha de cada transação. A junção deixa
  # a marca vazia na transação sem documento ou sem a chave; `uso_marcado` a preenche, e nenhum
  # agrupamento a lê.
  - name: uso_com_rota
    from: uso_lido
    join:
      - query: rotas_classificadas
        match: {rotaTransacao: entity_id}
      - query: marca_da_transacao
        match: {transaction_id: transacaoDaMarca}
  # Preenche a marca de toda linha, como `lancamentos_marcados`, e calcula o produto da rota. A
  # cadeia de baixo lê a marca só nas linhas do produto 03.
  - name: uso_marcado
    description: Os créditos do trimestre por transação, com a marca preenchida e o produto da
      rota.
    from: uso_com_rota
    compute:
      - as: marcaDevolucao
        case:
          column: marcaDevolucaoCrua
          when:
            devolucao: {constant: devolucao}
          otherwise: {constant: semMarca}
      - as: produto
        case:
          column: metadata.cadoc6209Produto
          when:
            "01": {constant: "01"}
            "02": {constant: "02"}
            "03": {constant: "03"}
            "04": {constant: "04"}
            "06": {constant: "06"}
            "09": {constant: "09"}
            "10": {constant: "10"}
            fora: {constant: fora}
          otherwise: refuse
  # Copia a etiqueta da devolução só nas linhas do produto 03. As outras linhas levam `naoTed`,
  # qualquer que seja a etiqueta. A linha do 03 de uma transação sem etiqueta é a TED comum, e a
  # sem documento de metadata também: nenhuma recusa. `produtoDaPerna` guarda o produto de antes: a
  # composição de baixo calcula `produto` de novo e o motor não deixa um cálculo ler a coluna
  # que ele mesmo devolve.
  - name: ted_jd_do_03
    description: A etiqueta da devolução, lida só nas linhas do produto 03.
    from: partes_por_produto
    compute:
      - as: marcaDo03
        case:
          column: produto
          when:
            "03": {column: marcaDevolucao}
          otherwise: {constant: naoTed}
      - as: produtoDaPerna
        case: {column: produto, when: {"-": {column: produto}}, otherwise: {column: produto}}
  # Tira a devolução do 03: a linha com a etiqueta leva `fora`, e toda outra linha fica com o
  # produto de antes. A etiqueta vazia (`semMarca`) e a de uma linha que não é do 03 caem no
  # `otherwise`.
  - name: ted_jd_classificado
    description: O produto de cada linha, com a devolução da TED fora do 03.
    from: ted_jd_do_03
    compute:
      - as: produto
        case:
          column: marcaDo03
          when:
            devolucao: {constant: fora}
          otherwise: {column: produtoDaPerna}
  - name: operacoes_por_perna
    from: ted_jd_classificado
    compute:
      # No produto 03, cada crédito é uma transação (nota 2 da TEC, M p.19; analogia nossa).
      - as: quantidadeDoProduto
        case:
          column: produto
          when:
            '03':
              column: linhasDaPerna
          otherwise:
            column: transacoesDoProduto
  # A mesma cadeia no USUREMOT: a perna lida como o 03 a lê tem o mesmo produto aqui. Copia a
  # etiqueta da devolução só nas linhas do produto 03. As outras linhas levam `naoTed`, qualquer
  # que seja a etiqueta. A linha do 03 de uma transação sem etiqueta é a TED comum, e a sem
  # documento de metadata também: nenhuma recusa. `produtoDaPerna` guarda o produto de antes: a
  # composição de baixo calcula `produto` de novo e o motor não deixa um cálculo ler a coluna
  # que ele mesmo devolve.
  - name: uso_ted_jd_do_03
    description: A etiqueta da devolução, lida só nas linhas do produto 03.
    from: uso_marcado
    compute:
      - as: marcaDo03
        case:
          column: produto
          when:
            "03": {column: marcaDevolucao}
          otherwise: {constant: naoTed}
      - as: produtoDaPerna
        case: {column: produto, when: {"-": {column: produto}}, otherwise: {column: produto}}
  # A mesma cadeia no USUREMOT: a perna lida como o 03 a lê tem o mesmo produto aqui. Tira a
  # devolução do 03: a linha com a etiqueta leva `fora`, e toda outra linha fica com o produto de
  # antes. A etiqueta vazia (`semMarca`) e a de uma linha que não é do 03 caem no `otherwise`.
  - name: uso_ted_jd_classificado
    description: O produto de cada linha, com a devolução da TED fora do 03.
    from: uso_ted_jd_do_03
    compute:
      - as: produto
        case:
          column: marcaDo03
          when:
            devolucao: {constant: fora}
          otherwise: {column: produtoDaPerna}
  # O produto já vem da cadeia acima, com a marca do trilho: a transação de produto `fora`
  # (tarifa, Pix recebido, a devolução que o bloco tira do 03) não faz usuário.
  - name: uso_por_mes
    from: uso_ted_jd_classificado
    compute:
      - as: canal
        case:
          column: canalBruto
          when:
            "app": {constant: "01"}
            "internet": {constant: "03"}
          otherwise: refuse
    filters:
      - {field: produto, operator: nin, values: [fora]}
    aggregate:
      groupBy: [contaCliente, canal, mes]
      measures:
        - {as: transacoesDoMes, fn: sum, of: transacoes}
```

**Bloco `devolucao-pix-ted-jd`.**

```yaml
# bloco devolucao-pix-ted-jd
# Devolução de Pix e de TED enviadas pela instituição, no trilho JD (Pix JD e TED JD juntos): a
# devolução do Pix fica fora do 09, como no bloco `devolucao-pix-jd`, e a devolução da TED, a
# transação com `metadata.flow` igual a `REFUND`, fica fora do 03, como no bloco
# `devolucao-ted-jd`. As marcas são `metadata.flow` e `metadata.direction` da transação, lidas
# uma vez: o produto 09 com valor que o bloco não lista recusa, e a transação do 03 sem a marca
# conta no 03 como antes e não recusa. A cadeia do 03 vem depois da do 09 e lê o produto que ela
# devolve. Este bloco parte do bloco `canal-coluna` (monte os dois, o canal primeiro). Ele troca
# `lancamentos`, `operacoes_por_perna` e a cadeia do USUREMOT: não se monta junto com outro bloco
# de devolução. A perna de tarifa da devolução fica como está. Atenção: a forma deste bloco
# vem da documentação do Midaz (o guia do agente), não do código do trilho Pix JD e TED JD. Ela
# precisa ser conferida sobre lançamentos reais antes do uso: o motor carrega e planeja o bloco, e
# nenhum cenário de homologação o executa sobre lançamentos. O USUREMOT lê a mesma marca, no
# mesmo lugar: a perna que o bloco tira do 09 também deixa o titular debitado fora dos usuários do
# canal. A prévia lê só consulta que lê uma tabela. Aqui a leitura dos lançamentos é uma
# composição: para ver os lançamentos por mês e por rota, abra a prévia de
# `lancamentos_por_transacao`, que lê a tabela.
queries:
  # ---------------------------------------------------------------- razão
  # Só a transação aprovada que não desfaz outra nem foi desfeita. O valor cru do canal está em
  # `transaction.sub_type` (minúscula). Se a instituição o grava em `transaction.scheme`
  # (maiúscula), troque `sub_type` por `scheme` aqui, em `uso_lido`, e no bloco `canal-coluna`, em
  # `liberacoes_lidas` (as três leituras leem a coluna). Escreva os valores em maiúscula no `case`
  # de `lancamentos_por_transacao`, de `uso_lido` e de `uso_por_mes`, e, no bloco `canal-coluna`, no
  # de `operacoes_por_mes`, de `liberacoes_trimestre` e de `uso_de_liberacoes`. O razão leva o
  # canal preenchido, sem código: a tarifa e o Pix recebido não têm canal e precisam gerar. Uma
  # linha por transação: `marca_da_transacao` lê a marca de cada uma e `lancamentos` a junta.
  - name: lancamentos_por_transacao
    description: Os lançamentos do trimestre, somados por rota e por transação.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns:
          situacao: status
          estornaDe: parent_transaction_id
          rotaTransacao: route_id
          canalCru: sub_type
        type: inner
      - table: transaction  # anti-junção: esta transação foi desfeita?
        match: {transaction_id: parent_transaction_id}
        columns: {estornadaPor: parent_transaction_id}  # nunca {estornadaPor: id}: 38 s contra 6 s
    derive:
      - {as: mes, from: created_at, apply: month}
      # Preenche o canal antes do agrupamento: `sub_type` e `scheme` podem ser nulos, e o
      # agrupamento do motor recusa chave de grupo vazia. O valor que a instituição lista fica, e
      # o vazio ou o não listado vira `semCanal`. Escreva aqui os mesmos valores do `case` do
      # código: ele recusa `semCanal`, só nas linhas de produto; a tarifa e o Pix recebido geram
      # sem canal. Esta leitura não mapeia código nenhum.
    compute:
      - as: canalBruto
        case:
          column: canalCru
          when:
            "app": {column: canalCru}
            "internet": {column: canalCru}
          otherwise: {constant: semCanal}
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: balance_affected, operator: eq, values: [true]}
      - {field: asset_code, operator: eq, values: [BRL]}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: situacao, operator: eq, values: [APPROVED]}
      - field: type
        operator: nin
        values:
        - ON_HOLD
        - RELEASE
        - BLOCK
        - UNBLOCK
        - FEE_SETTLEMENT
        - FEE_REFUND
      - {field: route_id, operator: notNull}
      - {field: estornaDe, operator: isNull}
      - {field: estornadaPor, operator: isNull}
    aggregate:
      groupBy: [mes, rotaTransacao, route_id, canalBruto, transaction_id, type, direction]
      measures:
        - {as: transacoes, fn: countDistinct, of: transaction_id}
        - {as: linhas, fn: count, of: id}
        - {as: valor, fn: sum, of: amount}
  # A marca que o trilho grava na transação (`metadata.flow` e `metadata.direction`, coleção
  # `transaction` de `midaz_transaction_mongodb`). A coleção não tem organização: o escopo da
  # instituição a marca como compartilhada, e a junção por `transaction_id` = `entity_id` deixa
  # a leitura dentro do trimestre. Esta consulta só devolve o valor cru; o `case` que o lê fica em
  # `pix_jd_do_09`, e só nas linhas do 09.
  - name: marca_da_transacao
    description: O valor cru da marca que o trilho gravou na metadata de cada transação lida.
    dataSource: midaz_transaction_mongodb
    table: transaction
    filters:
      - field: entity_id
        operator: in
        values:
        - query: lancamentos_por_transacao
          column: transaction_id
        - query: uso_lido
          column: transaction_id
    compute:
      - as: transacaoDaMarca
        case: {column: entity_id, when: {"-": {column: entity_id}}, otherwise: {column: entity_id}}
      - as: marcaFluxoCrua
        case:
          column: metadata.flow
          when:
            '-':
              column: metadata.flow
          otherwise:
            column: metadata.flow
      - as: marcaDirecaoCrua
        case:
          column: metadata.direction
          when:
            '-':
              column: metadata.direction
          otherwise:
            column: metadata.direction
    select: [metadata.flow, metadata.direction]
  # Junta a marca crua à linha de cada transação. A junção deixa a marca vazia na transação
  # que não tem documento ou não tem a chave: o agrupamento do motor recusa chave de grupo vazia,
  # e por isso o agrupamento fica duas consultas abaixo, depois de `lancamentos_marcados` preencher
  # a marca.
  - name: lancamentos_com_marca
    description: Os lançamentos do trimestre por transação, com o valor cru da marca da metadata.
    from: lancamentos_por_transacao
    join:
      - query: marca_da_transacao
        match: {transaction_id: transacaoDaMarca}
  # Preenche a marca de toda linha: o valor que o bloco conhece fica, e a marca vazia ou que o bloco
  # não conhece vira `semMarca`. O produto 09 com `semMarca` recusa mais abaixo; fora do 09 a marca
  # não se lê.
  - name: lancamentos_marcados
    description: Os lançamentos por transação com a marca preenchida em toda linha.
    from: lancamentos_com_marca
    compute:
      - as: marcaFluxo
        case:
          column: marcaFluxoCrua
          when:
            CASH_OUT: {constant: CASH_OUT}
            P2P: {constant: P2P}
            REFUND: {constant: REFUND}
            MED: {constant: MED}
          otherwise: {constant: semMarca}
      - as: marcaDirecao
        case:
          column: marcaDirecaoCrua
          when:
            IN: {constant: IN}
            OUT: {constant: OUT}
          otherwise: {constant: semMarca}
  # Volta ao grão de antes, agrupando pela marca preenchida, nunca pela crua.
  - name: lancamentos
    description: Os lançamentos do trimestre, somados por rota, com a marca da metadata.
    from: lancamentos_marcados
    aggregate:
      groupBy: [mes, rotaTransacao, route_id, canalBruto, marcaFluxo, marcaDirecao, type, direction]
      measures:
        - {as: transacoes, fn: sum, of: transacoes}
        - {as: linhas, fn: sum, of: linhas}
        - {as: valor, fn: sum, of: valor}
  # Só as rotas de operação que uma perna do trimestre usa: uma rota sem uso não precisa de
  # chave.
  - name: pernas_classificadas
    description: O papel de cada rota de operação que uma perna do trimestre usa.
    dataSource: midaz_transaction_mongodb
    table: operationroute
    select: [entity_id, metadata.cadoc6209Papel]
    filters:
      - field: entity_id
        operator: in
        values:
        - query: lancamentos_por_transacao
          column: route_id
        - query: lancamentos_de_tarifa
          column: route_id
  # ---------------------------------------------------------------- USUREMOT
  # Quem usou o canal: o pagador de toda transação que conta (a perna de origem, DEBIT, da mesma
  # transação, sem filtro de data nela: o débito de uma operação em duas fases leva a data da
  # reserva) e a conta de cliente creditada pela perna `principal` de uma liberação de
  # empréstimo. O canal preenchido entra aqui, como em `lancamentos`; o `case` do código fica em
  # `uso_por_mes`. A transação conta pelo crédito da perna cuja rota de operação tem o papel
  # `principal`: a transação só de tarifa, a recebida e a de rota `fora` não fazem ninguém
  # usuário (como em `partes_por_produto`). O filtro `route_id nin rotas_sem_papel_principal`
  # exclui a perna de papel `retencao`, `tarifa` ou `fora` e mantém a perna sem rota de operação:
  # numa transferência entre ledgers, o crédito da parte de origem é o da ponte, que não tem
  # rota de operação num ledger que não valida rotas. As guardas de `lancamentos_sem_rota` e de
  # `pernas_externas_sem_rota` já recusam toda perna sem rota que não seja a ponte de um grupo. O
  # filtro `id nin` tira a perna que não é de ponte e usa a rota de uma ponte de papel não
  # principal. Num ledger que valida rotas ele não tira linha (o Midaz recusa essa perna); fica
  # para o ledger que não valida rotas. O papel não entra no `groupBy`: o motor recusa agrupar por
  # coluna que falta em alguma linha, e a ponte não tem rota. Uma linha por transação:
  # `marca_da_transacao` lê a marca de cada uma e `uso_com_rota` a junta.
  - name: uso_lido
    description: Os créditos do trimestre com a conta da perna de origem da mesma transação, por
      rota, transação e mês.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns:
          situacao: status
          estornaDe: parent_transaction_id
          rotaTransacao: route_id
          canalCru: sub_type
        type: inner
      - table: transaction  # anti-junção: esta transação foi desfeita?
        match: {transaction_id: parent_transaction_id}
        columns: {estornadaPor: parent_transaction_id}
      - table: operation
        match: {transaction_id: transaction_id}
        columns: {contaCliente: account_id, tipoOrigem: type, ladoOrigem: direction}
        type: inner
    derive:
      - {as: mes, from: created_at, apply: month}
      # Preenche o canal antes do agrupamento: `sub_type` e `scheme` podem ser nulos, e o
      # agrupamento do motor recusa chave de grupo vazia. O valor que a instituição lista fica, e
      # o vazio ou o não listado vira `semCanal`. Escreva aqui os mesmos valores do `case` do
      # código: ele recusa `semCanal`, só nas linhas de produto; a tarifa e o Pix recebido geram
      # sem canal. Esta leitura não mapeia código nenhum.
    compute:
      - as: canalBruto
        case:
          column: canalCru
          when:
            "app": {column: canalCru}
            "internet": {column: canalCru}
          otherwise: {constant: semCanal}
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: balance_affected, operator: eq, values: [true]}
      - {field: asset_code, operator: eq, values: [BRL]}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: situacao, operator: eq, values: [APPROVED]}
      - {field: estornaDe, operator: isNull}
      - {field: estornadaPor, operator: isNull}
      - field: route_id
        operator: nin
        values:
        - query: rotas_sem_papel_principal
          column: entity_id
      - field: id
        operator: nin
        values:
        - query: pernas_comuns_em_rota_de_ponte
          column: id
        - query: pernas_externas_fora_de_grupo_em_rota_de_ponte
          column: id
      - {field: type, operator: eq, values: [CREDIT]}
      - {field: tipoOrigem, operator: eq, values: [DEBIT]}
      - {field: ladoOrigem, operator: eq, values: [debit]}
    aggregate:
      groupBy: [contaCliente, rotaTransacao, canalBruto, transaction_id, mes]
      measures:
        - {as: transacoes, fn: countDistinct, of: transaction_id}
  # Junta a rota (o produto) e a marca crua do trilho à linha de cada transação. A junção deixa
  # a marca vazia na transação sem documento ou sem a chave; `uso_marcado` a preenche, e nenhum
  # agrupamento a lê.
  - name: uso_com_rota
    from: uso_lido
    join:
      - query: rotas_classificadas
        match: {rotaTransacao: entity_id}
      - query: marca_da_transacao
        match: {transaction_id: transacaoDaMarca}
  # Preenche a marca de toda linha, como `lancamentos_marcados`, e calcula o produto da rota. A
  # cadeia de baixo lê a marca só nas linhas do produto 09.
  - name: uso_marcado
    description: Os créditos do trimestre por transação, com a marca preenchida e o produto da
      rota.
    from: uso_com_rota
    compute:
      - as: marcaFluxo
        case:
          column: marcaFluxoCrua
          when:
            CASH_OUT: {constant: CASH_OUT}
            P2P: {constant: P2P}
            REFUND: {constant: REFUND}
            MED: {constant: MED}
          otherwise: {constant: semMarca}
      - as: marcaDirecao
        case:
          column: marcaDirecaoCrua
          when:
            IN: {constant: IN}
            OUT: {constant: OUT}
          otherwise: {constant: semMarca}
      - as: produto
        case:
          column: metadata.cadoc6209Produto
          when:
            "01": {constant: "01"}
            "02": {constant: "02"}
            "03": {constant: "03"}
            "04": {constant: "04"}
            "06": {constant: "06"}
            "09": {constant: "09"}
            "10": {constant: "10"}
            fora: {constant: fora}
          otherwise: refuse
  # Copia a marca só nas linhas do produto 09. As outras linhas levam `naoPix`, com a marca que
  # tiverem: a tarifa, o TED e o empréstimo não têm marca, e o Pix recebido tem outra. O `case`
  # recusa o produto que não lista. `produtoDaPerna` guarda o produto de antes: a composição de
  # baixo calcula `produto` de novo e o motor não deixa um cálculo ler a coluna que ele mesmo
  # devolve.
  - name: pix_jd_do_09
    description: As duas marcas do trilho, lidas só nas linhas do produto 09.
    from: partes_por_produto
    compute:
      - as: fluxoDo09
        case:
          column: produto
          when:
            "01": {constant: naoPix}
            "02": {constant: naoPix}
            "03": {constant: naoPix}
            "04": {constant: naoPix}
            "06": {constant: naoPix}
            "10": {constant: naoPix}
            fora: {constant: naoPix}
            "09": {column: marcaFluxo}
          otherwise: refuse
      - as: direcaoDo09
        case:
          column: produto
          when:
            "01": {constant: naoPix}
            "02": {constant: naoPix}
            "03": {constant: naoPix}
            "04": {constant: naoPix}
            "06": {constant: naoPix}
            "10": {constant: naoPix}
            fora: {constant: naoPix}
            "09": {column: marcaDirecao}
          otherwise: refuse
      - as: produtoDaPerna
        case: {column: produto, when: {"-": {column: produto}}, otherwise: {column: produto}}
  # Junta as duas marcas numa só. `CASH_OUT` e `P2P` são o Pix enviado; `REFUND` e `MED` são
  # devolução, e a direção diz de que lado: `OUT` é a que a instituição enviou. Valor que o
  # bloco não lista recusa.
  - name: pix_jd_marca
    description: A marca única do Pix JD, a partir do fluxo e da direção.
    from: pix_jd_do_09
    compute:
      - as: marcaJd
        case:
          column: fluxoDo09
          when:
            naoPix: {constant: naoPix}
            CASH_OUT: {constant: envio}
            P2P: {constant: envio}
            REFUND: {column: direcaoDo09}
            MED: {column: direcaoDo09}
          otherwise: refuse
  # Pix JD, valor `fora`: a devolução que a instituição envia (`OUT`) fica fora do 09. O `P2P`
  # conta como Pix enviado: é a leitura que fazemos da documentação. Devolução com direção
  # `IN` no 09 recusa a geração: a documentação a dá como recebida, e uma linha assim no 09 é
  # um fato que a instituição precisa ver.
  - name: pix_jd_classificado
    description: O produto de cada linha, com a devolução do trilho fora do 09.
    from: pix_jd_marca
    compute:
      - as: produto
        case:
          column: marcaJd
          when:
            naoPix: {column: produtoDaPerna}
            envio: {column: produtoDaPerna}
            OUT: {constant: fora}
          otherwise: refuse
  # A etiqueta da devolução da TED, lida só nas linhas do produto 03, a partir do fluxo que o
  # bloco já leu. A linha do 03 de uma transação sem a marca é a TED comum e passa; nenhuma
  # linha recusa aqui.
  - name: pix_ted_jd_do_03
    description: A etiqueta da devolução da TED, lida só nas linhas do produto 03.
    from: pix_jd_classificado
    compute:
      - as: marcaDo03
        case:
          column: produto
          when:
            "03": {column: marcaFluxo}
          otherwise: {constant: naoTed}
      - as: produtoDoPix
        case: {column: produto, when: {"-": {column: produto}}, otherwise: {column: produto}}
  # Tira a devolução do 03: a linha com `REFUND` leva `fora`, e toda outra linha fica com o
  # produto de antes.
  - name: pix_ted_jd_classificado
    description: O produto de cada linha, com a devolução da TED fora do 03.
    from: pix_ted_jd_do_03
    compute:
      - as: produto
        case:
          column: marcaDo03
          when:
            REFUND: {constant: fora}
          otherwise: {column: produtoDoPix}
  - name: operacoes_por_perna
    from: pix_ted_jd_classificado
    compute:
      # No produto 03, cada crédito é uma transação (nota 2 da TEC, M p.19; analogia nossa).
      - as: quantidadeDoProduto
        case:
          column: produto
          when:
            '03':
              column: linhasDaPerna
          otherwise:
            column: transacoesDoProduto
  # A mesma cadeia no USUREMOT: a perna lida como o 09 a lê tem o mesmo produto aqui. Copia a marca
  # só nas linhas do produto 09. As outras linhas levam `naoPix`, com a marca que tiverem: a
  # tarifa, o TED e o empréstimo não têm marca, e o Pix recebido tem outra. O `case` recusa o
  # produto que não lista. `produtoDaPerna` guarda o produto de antes: a composição de baixo
  # calcula `produto` de novo e o motor não deixa um cálculo ler a coluna que ele mesmo devolve.
  - name: uso_pix_jd_do_09
    description: As duas marcas do trilho, lidas só nas linhas do produto 09.
    from: uso_marcado
    compute:
      - as: fluxoDo09
        case:
          column: produto
          when:
            "01": {constant: naoPix}
            "02": {constant: naoPix}
            "03": {constant: naoPix}
            "04": {constant: naoPix}
            "06": {constant: naoPix}
            "10": {constant: naoPix}
            fora: {constant: naoPix}
            "09": {column: marcaFluxo}
          otherwise: refuse
      - as: direcaoDo09
        case:
          column: produto
          when:
            "01": {constant: naoPix}
            "02": {constant: naoPix}
            "03": {constant: naoPix}
            "04": {constant: naoPix}
            "06": {constant: naoPix}
            "10": {constant: naoPix}
            fora: {constant: naoPix}
            "09": {column: marcaDirecao}
          otherwise: refuse
      - as: produtoDaPerna
        case: {column: produto, when: {"-": {column: produto}}, otherwise: {column: produto}}
  # A mesma cadeia no USUREMOT: a perna lida como o 09 a lê tem o mesmo produto aqui. Junta as duas
  # marcas numa só. `CASH_OUT` e `P2P` são o Pix enviado; `REFUND` e `MED` são devolução, e a
  # direção diz de que lado: `OUT` é a que a instituição enviou. Valor que o bloco não lista
  # recusa.
  - name: uso_pix_jd_marca
    description: A marca única do Pix JD, a partir do fluxo e da direção.
    from: uso_pix_jd_do_09
    compute:
      - as: marcaJd
        case:
          column: fluxoDo09
          when:
            naoPix: {constant: naoPix}
            CASH_OUT: {constant: envio}
            P2P: {constant: envio}
            REFUND: {column: direcaoDo09}
            MED: {column: direcaoDo09}
          otherwise: refuse
  # A mesma cadeia no USUREMOT: a perna lida como o 09 a lê tem o mesmo produto aqui. Pix JD, valor
  # `fora`: a devolução que a instituição envia (`OUT`) fica fora do 09. O `P2P` conta como Pix
  # enviado: é a leitura que fazemos da documentação. Devolução com direção `IN` no 09 recusa
  # a geração: a documentação a dá como recebida, e uma linha assim no 09 é um fato que a
  # instituição precisa ver.
  - name: uso_pix_jd_classificado
    description: O produto de cada linha, com a devolução do trilho fora do 09.
    from: uso_pix_jd_marca
    compute:
      - as: produto
        case:
          column: marcaJd
          when:
            naoPix: {column: produtoDaPerna}
            envio: {column: produtoDaPerna}
            OUT: {constant: fora}
          otherwise: refuse
  # A mesma cadeia no USUREMOT: a perna lida como o 09 a lê tem o mesmo produto aqui. A etiqueta da
  # devolução da TED, lida só nas linhas do produto 03, a partir do fluxo que o bloco já leu. A
  # linha do 03 de uma transação sem a marca é a TED comum e passa; nenhuma linha recusa aqui.
  - name: uso_pix_ted_jd_do_03
    description: A etiqueta da devolução da TED, lida só nas linhas do produto 03.
    from: uso_pix_jd_classificado
    compute:
      - as: marcaDo03
        case:
          column: produto
          when:
            "03": {column: marcaFluxo}
          otherwise: {constant: naoTed}
      - as: produtoDoPix
        case: {column: produto, when: {"-": {column: produto}}, otherwise: {column: produto}}
  # A mesma cadeia no USUREMOT: a perna lida como o 09 a lê tem o mesmo produto aqui. Tira a
  # devolução do 03: a linha com `REFUND` leva `fora`, e toda outra linha fica com o produto de
  # antes.
  - name: uso_pix_ted_jd_classificado
    description: O produto de cada linha, com a devolução da TED fora do 03.
    from: uso_pix_ted_jd_do_03
    compute:
      - as: produto
        case:
          column: marcaDo03
          when:
            REFUND: {constant: fora}
          otherwise: {column: produtoDoPix}
  # O produto já vem da cadeia acima, com a marca do trilho: a transação de produto `fora`
  # (tarifa, Pix recebido, a devolução que o bloco tira do 09) não faz usuário.
  - name: uso_por_mes
    from: uso_pix_ted_jd_classificado
    compute:
      - as: canal
        case:
          column: canalBruto
          when:
            "app": {constant: "01"}
            "internet": {constant: "03"}
          otherwise: refuse
    filters:
      - {field: produto, operator: nin, values: [fora]}
    aggregate:
      groupBy: [contaCliente, canal, mes]
      measures:
        - {as: transacoesDoMes, fn: sum, of: transacoes}
```

**Bloco `devolucao-pix-lerian`.**

```yaml
# bloco devolucao-pix-lerian
# Devolução de Pix enviada pela instituição, no trilho Pix Lerian, valor `fora`: a devolução
# fica fora do 09. A marca é `metadata.refund_id` da transação: o trilho a grava nas duas
# devoluções, a recebida e a enviada, e a documentação não traz chave que as separe. Por isso
# este bloco tira do 09 toda transação com `refund_id`. Uma instituição que recebe devolução
# no 09 do Pix Lerian precisa de outra chave. O bloco lê a marca só nas linhas do produto 09; as
# outras linhas passam sem mudança. Este bloco parte do bloco `canal-coluna` (monte os dois, o
# canal primeiro). O TED não é Pix: as devoluções dele não entram nesta opção. A leitura da
# marca guarda só as transações com `refund_id` e dá a elas a etiqueta `devolucao`: um `case`
# não testa presença. Atenção: a forma deste bloco vem da documentação do Midaz (o guia do
# agente), não do código do trilho Pix Lerian. Ela precisa ser conferida sobre lançamentos reais
# antes do uso: o motor carrega e planeja o bloco, e nenhum cenário de homologação o executa
# sobre lançamentos. O USUREMOT lê a mesma marca, no mesmo lugar: a perna que o bloco tira do 09
# também deixa o titular debitado fora dos usuários do canal. A prévia lê só consulta que lê
# uma tabela. Aqui a leitura dos lançamentos é uma composição: para ver os lançamentos por mês
# e por rota, abra a prévia de `lancamentos_por_transacao`, que lê a tabela.
queries:
  # ---------------------------------------------------------------- razão
  # Só a transação aprovada que não desfaz outra nem foi desfeita. O valor cru do canal está em
  # `transaction.sub_type` (minúscula). Se a instituição o grava em `transaction.scheme`
  # (maiúscula), troque `sub_type` por `scheme` aqui, em `uso_lido`, e no bloco `canal-coluna`, em
  # `liberacoes_lidas` (as três leituras leem a coluna). Escreva os valores em maiúscula no `case`
  # de `lancamentos_por_transacao`, de `uso_lido` e de `uso_por_mes`, e, no bloco `canal-coluna`, no
  # de `operacoes_por_mes`, de `liberacoes_trimestre` e de `uso_de_liberacoes`. O razão leva o
  # canal preenchido, sem código: a tarifa e o Pix recebido não têm canal e precisam gerar. Uma
  # linha por transação: `marca_da_transacao` lê a marca de cada uma e `lancamentos` a junta.
  - name: lancamentos_por_transacao
    description: Os lançamentos do trimestre, somados por rota e por transação.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns:
          situacao: status
          estornaDe: parent_transaction_id
          rotaTransacao: route_id
          canalCru: sub_type
        type: inner
      - table: transaction  # anti-junção: esta transação foi desfeita?
        match: {transaction_id: parent_transaction_id}
        columns: {estornadaPor: parent_transaction_id}  # nunca {estornadaPor: id}: 38 s contra 6 s
    derive:
      - {as: mes, from: created_at, apply: month}
      # Preenche o canal antes do agrupamento: `sub_type` e `scheme` podem ser nulos, e o
      # agrupamento do motor recusa chave de grupo vazia. O valor que a instituição lista fica, e
      # o vazio ou o não listado vira `semCanal`. Escreva aqui os mesmos valores do `case` do
      # código: ele recusa `semCanal`, só nas linhas de produto; a tarifa e o Pix recebido geram
      # sem canal. Esta leitura não mapeia código nenhum.
    compute:
      - as: canalBruto
        case:
          column: canalCru
          when:
            "app": {column: canalCru}
            "internet": {column: canalCru}
          otherwise: {constant: semCanal}
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: balance_affected, operator: eq, values: [true]}
      - {field: asset_code, operator: eq, values: [BRL]}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: situacao, operator: eq, values: [APPROVED]}
      - field: type
        operator: nin
        values:
        - ON_HOLD
        - RELEASE
        - BLOCK
        - UNBLOCK
        - FEE_SETTLEMENT
        - FEE_REFUND
      - {field: route_id, operator: notNull}
      - {field: estornaDe, operator: isNull}
      - {field: estornadaPor, operator: isNull}
    aggregate:
      groupBy: [mes, rotaTransacao, route_id, canalBruto, transaction_id, type, direction]
      measures:
        - {as: transacoes, fn: countDistinct, of: transaction_id}
        - {as: linhas, fn: count, of: id}
        - {as: valor, fn: sum, of: amount}
  # A marca que o trilho grava na transação (`metadata.refund_id`, coleção `transaction` de
  # `midaz_transaction_mongodb`). A coleção não tem organização: o escopo da instituição a
  # marca como compartilhada, e a junção por `transaction_id` = `entity_id` deixa a leitura dentro
  # do trimestre. Esta consulta só devolve o valor cru e só das transações que têm a chave, com
  # a etiqueta `devolucao`; o `case` que o lê fica em `pix_lerian_do_09`, e só nas linhas do 09.
  - name: marca_da_transacao
    description: O valor cru da marca que o trilho gravou na metadata de cada transação lida.
    dataSource: midaz_transaction_mongodb
    table: transaction
    filters:
      - field: entity_id
        operator: in
        values:
        - query: lancamentos_por_transacao
          column: transaction_id
        - query: uso_lido
          column: transaction_id
      - {field: metadata.refund_id, operator: notNull}
    compute:
      - as: transacaoDaMarca
        case: {column: entity_id, when: {"-": {column: entity_id}}, otherwise: {column: entity_id}}
      - as: marcaDevolucaoCrua
        case:
          column: metadata.refund_id
          when:
            '-':
              constant: devolucao
          otherwise:
            constant: devolucao
    select: [metadata.refund_id]
  # Junta a marca crua à linha de cada transação. A junção deixa a marca vazia na transação
  # que não tem documento ou não tem a chave: o agrupamento do motor recusa chave de grupo vazia,
  # e por isso o agrupamento fica duas consultas abaixo, depois de `lancamentos_marcados` preencher
  # a marca.
  - name: lancamentos_com_marca
    description: Os lançamentos do trimestre por transação, com o valor cru da marca da metadata.
    from: lancamentos_por_transacao
    join:
      - query: marca_da_transacao
        match: {transaction_id: transacaoDaMarca}
  # Preenche a marca de toda linha: o valor que o bloco conhece fica, e a marca vazia ou que o bloco
  # não conhece vira `semMarca`. O produto 09 com `semMarca` recusa mais abaixo; fora do 09 a marca
  # não se lê.
  - name: lancamentos_marcados
    description: Os lançamentos por transação com a marca preenchida em toda linha.
    from: lancamentos_com_marca
    compute:
      - as: marcaDevolucao
        case:
          column: marcaDevolucaoCrua
          when:
            devolucao: {constant: devolucao}
          otherwise: {constant: semMarca}
  # Volta ao grão de antes, agrupando pela marca preenchida, nunca pela crua.
  - name: lancamentos
    description: Os lançamentos do trimestre, somados por rota, com a marca da metadata.
    from: lancamentos_marcados
    aggregate:
      groupBy: [mes, rotaTransacao, route_id, canalBruto, marcaDevolucao, type, direction]
      measures:
        - {as: transacoes, fn: sum, of: transacoes}
        - {as: linhas, fn: sum, of: linhas}
        - {as: valor, fn: sum, of: valor}
  # Só as rotas de operação que uma perna do trimestre usa: uma rota sem uso não precisa de
  # chave.
  - name: pernas_classificadas
    description: O papel de cada rota de operação que uma perna do trimestre usa.
    dataSource: midaz_transaction_mongodb
    table: operationroute
    select: [entity_id, metadata.cadoc6209Papel]
    filters:
      - field: entity_id
        operator: in
        values:
        - query: lancamentos_por_transacao
          column: route_id
        - query: lancamentos_de_tarifa
          column: route_id
  # ---------------------------------------------------------------- USUREMOT
  # Quem usou o canal: o pagador de toda transação que conta (a perna de origem, DEBIT, da mesma
  # transação, sem filtro de data nela: o débito de uma operação em duas fases leva a data da
  # reserva) e a conta de cliente creditada pela perna `principal` de uma liberação de
  # empréstimo. O canal preenchido entra aqui, como em `lancamentos`; o `case` do código fica em
  # `uso_por_mes`. A transação conta pelo crédito da perna cuja rota de operação tem o papel
  # `principal`: a transação só de tarifa, a recebida e a de rota `fora` não fazem ninguém
  # usuário (como em `partes_por_produto`). O filtro `route_id nin rotas_sem_papel_principal`
  # exclui a perna de papel `retencao`, `tarifa` ou `fora` e mantém a perna sem rota de operação:
  # numa transferência entre ledgers, o crédito da parte de origem é o da ponte, que não tem
  # rota de operação num ledger que não valida rotas. As guardas de `lancamentos_sem_rota` e de
  # `pernas_externas_sem_rota` já recusam toda perna sem rota que não seja a ponte de um grupo. O
  # filtro `id nin` tira a perna que não é de ponte e usa a rota de uma ponte de papel não
  # principal. Num ledger que valida rotas ele não tira linha (o Midaz recusa essa perna); fica
  # para o ledger que não valida rotas. O papel não entra no `groupBy`: o motor recusa agrupar por
  # coluna que falta em alguma linha, e a ponte não tem rota. Uma linha por transação:
  # `marca_da_transacao` lê a marca de cada uma e `uso_com_rota` a junta.
  - name: uso_lido
    description: Os créditos do trimestre com a conta da perna de origem da mesma transação, por
      rota, transação e mês.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns:
          situacao: status
          estornaDe: parent_transaction_id
          rotaTransacao: route_id
          canalCru: sub_type
        type: inner
      - table: transaction  # anti-junção: esta transação foi desfeita?
        match: {transaction_id: parent_transaction_id}
        columns: {estornadaPor: parent_transaction_id}
      - table: operation
        match: {transaction_id: transaction_id}
        columns: {contaCliente: account_id, tipoOrigem: type, ladoOrigem: direction}
        type: inner
    derive:
      - {as: mes, from: created_at, apply: month}
      # Preenche o canal antes do agrupamento: `sub_type` e `scheme` podem ser nulos, e o
      # agrupamento do motor recusa chave de grupo vazia. O valor que a instituição lista fica, e
      # o vazio ou o não listado vira `semCanal`. Escreva aqui os mesmos valores do `case` do
      # código: ele recusa `semCanal`, só nas linhas de produto; a tarifa e o Pix recebido geram
      # sem canal. Esta leitura não mapeia código nenhum.
    compute:
      - as: canalBruto
        case:
          column: canalCru
          when:
            "app": {column: canalCru}
            "internet": {column: canalCru}
          otherwise: {constant: semCanal}
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: balance_affected, operator: eq, values: [true]}
      - {field: asset_code, operator: eq, values: [BRL]}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: situacao, operator: eq, values: [APPROVED]}
      - {field: estornaDe, operator: isNull}
      - {field: estornadaPor, operator: isNull}
      - field: route_id
        operator: nin
        values:
        - query: rotas_sem_papel_principal
          column: entity_id
      - field: id
        operator: nin
        values:
        - query: pernas_comuns_em_rota_de_ponte
          column: id
        - query: pernas_externas_fora_de_grupo_em_rota_de_ponte
          column: id
      - {field: type, operator: eq, values: [CREDIT]}
      - {field: tipoOrigem, operator: eq, values: [DEBIT]}
      - {field: ladoOrigem, operator: eq, values: [debit]}
    aggregate:
      groupBy: [contaCliente, rotaTransacao, canalBruto, transaction_id, mes]
      measures:
        - {as: transacoes, fn: countDistinct, of: transaction_id}
  # Junta a rota (o produto) e a marca crua do trilho à linha de cada transação. A junção deixa
  # a marca vazia na transação sem documento ou sem a chave; `uso_marcado` a preenche, e nenhum
  # agrupamento a lê.
  - name: uso_com_rota
    from: uso_lido
    join:
      - query: rotas_classificadas
        match: {rotaTransacao: entity_id}
      - query: marca_da_transacao
        match: {transaction_id: transacaoDaMarca}
  # Preenche a marca de toda linha, como `lancamentos_marcados`, e calcula o produto da rota. A
  # cadeia de baixo lê a marca só nas linhas do produto 09.
  - name: uso_marcado
    description: Os créditos do trimestre por transação, com a marca preenchida e o produto da
      rota.
    from: uso_com_rota
    compute:
      - as: marcaDevolucao
        case:
          column: marcaDevolucaoCrua
          when:
            devolucao: {constant: devolucao}
          otherwise: {constant: semMarca}
      - as: produto
        case:
          column: metadata.cadoc6209Produto
          when:
            "01": {constant: "01"}
            "02": {constant: "02"}
            "03": {constant: "03"}
            "04": {constant: "04"}
            "06": {constant: "06"}
            "09": {constant: "09"}
            "10": {constant: "10"}
            fora: {constant: fora}
          otherwise: refuse
  # Copia a etiqueta da devolução só nas linhas do produto 09. As outras linhas levam `naoPix`,
  # qualquer que seja a etiqueta. Uma linha do 09 de uma transação que não é devolução não
  # tem etiqueta e passa.
  - name: pix_lerian_do_09
    description: A etiqueta da devolução, lida só nas linhas do produto 09.
    from: partes_por_produto
    compute:
      - as: marcaDo09
        case:
          column: produto
          when:
            "01": {constant: naoPix}
            "02": {constant: naoPix}
            "03": {constant: naoPix}
            "04": {constant: naoPix}
            "06": {constant: naoPix}
            "10": {constant: naoPix}
            fora: {constant: naoPix}
            "09": {column: marcaDevolucao}
          otherwise: refuse
  # Tira da cadeia as linhas do 09 que são devolução. O filtro `nin` mantém a linha sem valor:
  # as linhas `naoPix` e o Pix enviado comum ficam, e só a devolução sai.
  - name: pix_lerian_classificado
    description: As linhas sem a devolução do trilho no 09.
    from: pix_lerian_do_09
    filters:
      - {field: marcaDo09, operator: nin, values: [devolucao]}
  - name: operacoes_por_perna
    from: pix_lerian_classificado
    compute:
      # No produto 03, cada crédito é uma transação (nota 2 da TEC, M p.19; analogia nossa).
      - as: quantidadeDoProduto
        case:
          column: produto
          when:
            '03':
              column: linhasDaPerna
          otherwise:
            column: transacoesDoProduto
  # A mesma cadeia no USUREMOT: a perna lida como o 09 a lê tem o mesmo produto aqui. Copia a
  # etiqueta da devolução só nas linhas do produto 09. As outras linhas levam `naoPix`, qualquer
  # que seja a etiqueta. Uma linha do 09 de uma transação que não é devolução não tem
  # etiqueta e passa.
  - name: uso_pix_lerian_do_09
    description: A etiqueta da devolução, lida só nas linhas do produto 09.
    from: uso_marcado
    compute:
      - as: marcaDo09
        case:
          column: produto
          when:
            "01": {constant: naoPix}
            "02": {constant: naoPix}
            "03": {constant: naoPix}
            "04": {constant: naoPix}
            "06": {constant: naoPix}
            "10": {constant: naoPix}
            fora: {constant: naoPix}
            "09": {column: marcaDevolucao}
          otherwise: refuse
  # A mesma cadeia no USUREMOT: a perna lida como o 09 a lê tem o mesmo produto aqui. Tira da
  # cadeia as linhas do 09 que são devolução. O filtro `nin` mantém a linha sem valor: as linhas
  # `naoPix` e o Pix enviado comum ficam, e só a devolução sai.
  - name: uso_pix_lerian_classificado
    description: As linhas sem a devolução do trilho no 09.
    from: uso_pix_lerian_do_09
    filters:
      - {field: marcaDo09, operator: nin, values: [devolucao]}
  # O produto já vem da cadeia acima, com a marca do trilho: a transação de produto `fora`
  # (tarifa, Pix recebido, a devolução que o bloco tira do 09) não faz usuário.
  - name: uso_por_mes
    from: uso_pix_lerian_classificado
    compute:
      - as: canal
        case:
          column: canalBruto
          when:
            "app": {constant: "01"}
            "internet": {constant: "03"}
          otherwise: refuse
    filters:
      - {field: produto, operator: nin, values: [fora]}
    aggregate:
      groupBy: [contaCliente, canal, mes]
      measures:
        - {as: transacoesDoMes, fn: sum, of: transacoes}
```

**Bloco `devolucao-pix-btg-fora-metadado`.**

```yaml
# bloco devolucao-pix-btg-fora-metadado
# Devolução de Pix enviada pela instituição, no trilho Pix BTG, valor `fora`: a devolução
# fica fora do 09. A marca é `metadata.transferType` da transação. O bloco lê a marca só nas
# linhas do produto 09; as outras linhas passam sem mudança. A devolução se conta no canal da
# transação (outro canal é mudança do mapeamento); a opção cobre a devolução voluntária
# e a do MED. O TED não é Pix: as devoluções dele não entram nesta opção. Este bloco parte
# do bloco `canal-metadado` (monte os dois, o canal primeiro): ele junta a marca à leitura por
# transação que esse bloco já faz e deixa o canal da metadata como está. Quem usa outra forma
# de canal faz a mesma mudança nas consultas dessa forma. Quando usar: com as rotas de fábrica,
# o trilho grava a devolução e a liberação na rota do Pix enviado, e só a rota contaria tudo
# isso como Pix enviado. A instituição que separa as rotas de devolução e de liberação
# (`MIDAZ_CASHOUT_REFUND_*` e `MIDAZ_CASHIN_RELEASE_*`) pode classificá-las pela rota e
# dispensar este bloco. O USUREMOT lê a mesma marca, no mesmo lugar: a perna que o bloco tira do
# 09 também deixa o titular debitado fora dos usuários do canal, e a que ele conta no 09 o faz
# usuário. Antes do uso, confira o bloco sobre os lançamentos da instituição: o motor só
# carrega e planeja o bloco, e nenhum cenário de homologação o executa. A prévia lê só
# consulta que lê uma tabela. Aqui a leitura dos lançamentos é uma composição: para ver os
# lançamentos por mês e por rota, abra a prévia de `lancamentos_por_transacao`, que lê a
# tabela.
queries:
  # A marca que o trilho grava na transação (`metadata.transferType`, coleção `transaction` de
  # `midaz_transaction_mongodb`). A coleção não tem organização: o escopo da instituição a
  # marca como compartilhada, e a junção por `transaction_id` = `entity_id` deixa a leitura dentro
  # do trimestre. Esta consulta só devolve o valor cru; o `case` que o lê fica em `pix_btg_do_09`,
  # e só nas linhas do 09.
  - name: marca_da_transacao
    description: O valor cru da marca que o trilho gravou na metadata de cada transação lida.
    dataSource: midaz_transaction_mongodb
    table: transaction
    filters:
      - field: entity_id
        operator: in
        values:
        - query: lancamentos_por_transacao
          column: transaction_id
        - query: uso_por_transacao
          column: transaction_id
    compute:
      - as: transacaoDaMarca
        case: {column: entity_id, when: {"-": {column: entity_id}}, otherwise: {column: entity_id}}
      - as: marcaBrutaCrua
        case:
          column: metadata.transferType
          when:
            '-':
              column: metadata.transferType
          otherwise:
            column: metadata.transferType
    select: [metadata.transferType]
  # ---------------------------------------------------------------- razão
  # Só a transação aprovada que não desfaz outra nem foi desfeita. Junta o valor cru do canal. A
  # junção o deixa vazio na transação sem documento: o preenchimento e o agrupamento ficam na
  # consulta de baixo. A marca que o trilho gravou entra junto com o canal, pela mesma chave da
  # transação: a junção a deixa vazia na transação sem documento ou sem a chave, e
  # `lancamentos` a preenche.
  - name: lancamentos_com_canal
    description: Os lançamentos do trimestre por transação, com o valor cru do canal e da marca.
    from: lancamentos_por_transacao
    join:
      - query: canal_da_transacao
        match: {transaction_id: transacaoDoCanal}
      - query: marca_da_transacao
        match: {transaction_id: transacaoDaMarca}
  # Preenche a marca de toda linha, como o canal: o valor que o bloco conhece fica, e a marca vazia
  # ou que ele não conhece vira `semMarca`; o produto 09 com `semMarca` recusa mais abaixo.
  # Preenche o canal de toda linha e agrupa por ele, nunca pelo cru: o valor que a instituição
  # lista fica, e o canal vazio ou que ela não lista vira `semCanal`. Troque os valores pelos
  # mesmos do `case` do código (a lista é a mesma). O `case` do código recusa `semCanal` depois
  # do filtro de produto.
  - name: lancamentos
    description: Os lançamentos do trimestre, somados por rota, com o canal da metadata preenchido.
    from: lancamentos_com_canal
    compute:
      - as: canalBruto
        case:
          column: canalCru
          when:
            "app": {column: canalCru}
            "internet": {column: canalCru}
          otherwise: {constant: semCanal}
      - as: marcaBruta
        case:
          column: marcaBrutaCrua
          when:
            CASHOUT: {constant: CASHOUT}
            REFUND_CASHOUT: {constant: REFUND_CASHOUT}
            CASHIN_CAUTELAR_HOLD: {constant: CASHIN_CAUTELAR_HOLD}
            CASHIN_RELEASE_DEBIT: {constant: CASHIN_RELEASE_DEBIT}
          otherwise: {constant: semMarca}
    aggregate:
      groupBy: [mes, rotaTransacao, route_id, canalBruto, marcaBruta, type, direction]
      measures:
        - {as: transacoes, fn: sum, of: transacoes}
        - {as: linhas, fn: sum, of: linhas}
        - {as: valor, fn: sum, of: valor}
  # Preenche o canal de toda linha e agrupa por ele, nunca pelo cru: o valor que a instituição
  # lista fica, e o canal vazio ou que ela não lista vira `semCanal`. Troque os valores pelos
  # mesmos do `case` do código (a lista é a mesma). O `case` do código recusa `semCanal` depois
  # do filtro de produto. O `case` do código fica em `uso_por_mes`. Uma linha por transação:
  # `marca_da_transacao` lê a marca de cada uma e `uso_com_rota` a junta.
  - name: uso_lido
    description: Os créditos do trimestre com a conta da perna de origem da mesma transação, por
      rota, transação e mês.
    from: uso_com_canal
    compute:
      - as: canalBruto
        case:
          column: canalCru
          when:
            "app": {column: canalCru}
            "internet": {column: canalCru}
          otherwise: {constant: semCanal}
    aggregate:
      groupBy: [contaCliente, rotaTransacao, canalBruto, transaction_id, mes]
      measures:
        - {as: transacoes, fn: sum, of: transacoes}
  # Junta a rota (o produto) e a marca crua do trilho à linha de cada transação. A junção deixa
  # a marca vazia na transação sem documento ou sem a chave; `uso_marcado` a preenche, e nenhum
  # agrupamento a lê.
  - name: uso_com_rota
    from: uso_lido
    join:
      - query: rotas_classificadas
        match: {rotaTransacao: entity_id}
      - query: marca_da_transacao
        match: {transaction_id: transacaoDaMarca}
  # Preenche a marca de toda linha, como `lancamentos_marcados`, e calcula o produto da rota. A
  # cadeia de baixo lê a marca só nas linhas do produto 09.
  - name: uso_marcado
    description: Os créditos do trimestre por transação, com a marca preenchida e o produto da
      rota.
    from: uso_com_rota
    compute:
      - as: marcaBruta
        case:
          column: marcaBrutaCrua
          when:
            CASHOUT: {constant: CASHOUT}
            REFUND_CASHOUT: {constant: REFUND_CASHOUT}
            CASHIN_CAUTELAR_HOLD: {constant: CASHIN_CAUTELAR_HOLD}
            CASHIN_RELEASE_DEBIT: {constant: CASHIN_RELEASE_DEBIT}
          otherwise: {constant: semMarca}
      - as: produto
        case:
          column: metadata.cadoc6209Produto
          when:
            "01": {constant: "01"}
            "02": {constant: "02"}
            "03": {constant: "03"}
            "04": {constant: "04"}
            "06": {constant: "06"}
            "09": {constant: "09"}
            "10": {constant: "10"}
            fora: {constant: fora}
          otherwise: refuse
  # Copia a marca só nas linhas do produto 09. As outras linhas levam `naoPix`, com a marca que
  # tiverem: a tarifa, o TED e o empréstimo não têm marca, e o Pix recebido tem outra. O `case`
  # recusa o produto que não lista. `produtoDaPerna` guarda o produto de antes: a composição de
  # baixo calcula `produto` de novo e o motor não deixa um cálculo ler a coluna que ele mesmo
  # devolve.
  - name: pix_btg_do_09
    description: A marca do trilho, lida só nas linhas do produto 09.
    from: partes_por_produto
    compute:
      - as: marcaDo09
        case:
          column: produto
          when:
            "01": {constant: naoPix}
            "02": {constant: naoPix}
            "03": {constant: naoPix}
            "04": {constant: naoPix}
            "06": {constant: naoPix}
            "10": {constant: naoPix}
            fora: {constant: naoPix}
            "09": {column: marcaBruta}
          otherwise: refuse
      - as: produtoDaPerna
        case: {column: produto, when: {"-": {column: produto}}, otherwise: {column: produto}}
  # Pix BTG, valor `fora`. Cada marca que o BTG grava no 09: `CASHOUT` é o Pix enviado (o de dentro
  # do mesmo PSP também) e conta no 09; `REFUND_CASHOUT` e `CASHIN_CAUTELAR_HOLD` são a
  # devolução de um Pix recebido, e fica fora do 09; `CASHIN_RELEASE_DEBIT` é a liberação de um
  # Pix bloqueado e fica fora do 09. Marca que o bloco não lista, ou linha do 09 sem marca, recusa
  # a geração: um Pix enviado que o trilho não marcou é um fato que a instituição precisa ver.
  - name: pix_btg_classificado
    description: O produto de cada linha, com a devolução do trilho no valor da opção.
    from: pix_btg_do_09
    compute:
      - as: produto
        case:
          column: marcaDo09
          when:
            naoPix: {column: produtoDaPerna}
            CASHOUT: {column: produtoDaPerna}
            REFUND_CASHOUT: {constant: fora}
            CASHIN_CAUTELAR_HOLD: {constant: fora}
            CASHIN_RELEASE_DEBIT: {constant: fora}
          otherwise: refuse
  - name: operacoes_por_perna
    from: pix_btg_classificado
    compute:
      # No produto 03, cada crédito é uma transação (nota 2 da TEC, M p.19; analogia nossa).
      - as: quantidadeDoProduto
        case:
          column: produto
          when:
            '03':
              column: linhasDaPerna
          otherwise:
            column: transacoesDoProduto
  # A mesma cadeia no USUREMOT: a perna lida como o 09 a lê tem o mesmo produto aqui. Copia a marca
  # só nas linhas do produto 09. As outras linhas levam `naoPix`, com a marca que tiverem: a
  # tarifa, o TED e o empréstimo não têm marca, e o Pix recebido tem outra. O `case` recusa o
  # produto que não lista. `produtoDaPerna` guarda o produto de antes: a composição de baixo
  # calcula `produto` de novo e o motor não deixa um cálculo ler a coluna que ele mesmo devolve.
  - name: uso_pix_btg_do_09
    description: A marca do trilho, lida só nas linhas do produto 09.
    from: uso_marcado
    compute:
      - as: marcaDo09
        case:
          column: produto
          when:
            "01": {constant: naoPix}
            "02": {constant: naoPix}
            "03": {constant: naoPix}
            "04": {constant: naoPix}
            "06": {constant: naoPix}
            "10": {constant: naoPix}
            fora: {constant: naoPix}
            "09": {column: marcaBruta}
          otherwise: refuse
      - as: produtoDaPerna
        case: {column: produto, when: {"-": {column: produto}}, otherwise: {column: produto}}
  # A mesma cadeia no USUREMOT: a perna lida como o 09 a lê tem o mesmo produto aqui. Pix BTG,
  # valor `fora`. Cada marca que o BTG grava no 09: `CASHOUT` é o Pix enviado (o de dentro do mesmo
  # PSP também) e conta no 09; `REFUND_CASHOUT` e `CASHIN_CAUTELAR_HOLD` são a devolução de um
  # Pix recebido, e fica fora do 09; `CASHIN_RELEASE_DEBIT` é a liberação de um Pix bloqueado e
  # fica fora do 09. Marca que o bloco não lista, ou linha do 09 sem marca, recusa a geração: um
  # Pix enviado que o trilho não marcou é um fato que a instituição precisa ver.
  - name: uso_pix_btg_classificado
    description: O produto de cada linha, com a devolução do trilho no valor da opção.
    from: uso_pix_btg_do_09
    compute:
      - as: produto
        case:
          column: marcaDo09
          when:
            naoPix: {column: produtoDaPerna}
            CASHOUT: {column: produtoDaPerna}
            REFUND_CASHOUT: {constant: fora}
            CASHIN_CAUTELAR_HOLD: {constant: fora}
            CASHIN_RELEASE_DEBIT: {constant: fora}
          otherwise: refuse
  # O produto já vem da cadeia acima, com a marca do trilho: a transação de produto `fora`
  # (tarifa, Pix recebido, a devolução que o bloco tira do 09) não faz usuário.
  - name: uso_por_mes
    from: uso_pix_btg_classificado
    compute:
      - as: canal
        case:
          column: canalBruto
          when:
            "app": {constant: "01"}
            "internet": {constant: "03"}
          otherwise: refuse
    filters:
      - {field: produto, operator: nin, values: [fora]}
    aggregate:
      groupBy: [contaCliente, canal, mes]
      measures:
        - {as: transacoesDoMes, fn: sum, of: transacoes}
```

**Bloco `devolucao-pix-btg-conta-metadado`.**

```yaml
# bloco devolucao-pix-btg-conta-metadado
# Devolução de Pix enviada pela instituição, no trilho Pix BTG, valor `conta`: a devolução
# conta no 09. A marca é `metadata.transferType` da transação. O bloco lê a marca só nas
# linhas do produto 09; as outras linhas passam sem mudança. A devolução se conta no canal da
# transação (outro canal é mudança do mapeamento); a opção cobre a devolução voluntária
# e a do MED. O TED não é Pix: as devoluções dele não entram nesta opção. Este bloco parte
# do bloco `canal-metadado` (monte os dois, o canal primeiro): ele junta a marca à leitura por
# transação que esse bloco já faz e deixa o canal da metadata como está. Quem usa outra forma
# de canal faz a mesma mudança nas consultas dessa forma. Quando usar: com as rotas de fábrica,
# o trilho grava a devolução e a liberação na rota do Pix enviado, e só a rota contaria tudo
# isso como Pix enviado. A instituição que separa as rotas de devolução e de liberação
# (`MIDAZ_CASHOUT_REFUND_*` e `MIDAZ_CASHIN_RELEASE_*`) pode classificá-las pela rota e
# dispensar este bloco. O USUREMOT lê a mesma marca, no mesmo lugar: a perna que o bloco tira do
# 09 também deixa o titular debitado fora dos usuários do canal, e a que ele conta no 09 o faz
# usuário. Antes do uso, confira o bloco sobre os lançamentos da instituição: o motor só
# carrega e planeja o bloco, e nenhum cenário de homologação o executa. A prévia lê só
# consulta que lê uma tabela. Aqui a leitura dos lançamentos é uma composição: para ver os
# lançamentos por mês e por rota, abra a prévia de `lancamentos_por_transacao`, que lê a
# tabela.
queries:
  # A marca que o trilho grava na transação (`metadata.transferType`, coleção `transaction` de
  # `midaz_transaction_mongodb`). A coleção não tem organização: o escopo da instituição a
  # marca como compartilhada, e a junção por `transaction_id` = `entity_id` deixa a leitura dentro
  # do trimestre. Esta consulta só devolve o valor cru; o `case` que o lê fica em `pix_btg_do_09`,
  # e só nas linhas do 09.
  - name: marca_da_transacao
    description: O valor cru da marca que o trilho gravou na metadata de cada transação lida.
    dataSource: midaz_transaction_mongodb
    table: transaction
    filters:
      - field: entity_id
        operator: in
        values:
        - query: lancamentos_por_transacao
          column: transaction_id
        - query: uso_por_transacao
          column: transaction_id
    compute:
      - as: transacaoDaMarca
        case: {column: entity_id, when: {"-": {column: entity_id}}, otherwise: {column: entity_id}}
      - as: marcaBrutaCrua
        case:
          column: metadata.transferType
          when:
            '-':
              column: metadata.transferType
          otherwise:
            column: metadata.transferType
    select: [metadata.transferType]
  # ---------------------------------------------------------------- razão
  # Só a transação aprovada que não desfaz outra nem foi desfeita. Junta o valor cru do canal. A
  # junção o deixa vazio na transação sem documento: o preenchimento e o agrupamento ficam na
  # consulta de baixo. A marca que o trilho gravou entra junto com o canal, pela mesma chave da
  # transação: a junção a deixa vazia na transação sem documento ou sem a chave, e
  # `lancamentos` a preenche.
  - name: lancamentos_com_canal
    description: Os lançamentos do trimestre por transação, com o valor cru do canal e da marca.
    from: lancamentos_por_transacao
    join:
      - query: canal_da_transacao
        match: {transaction_id: transacaoDoCanal}
      - query: marca_da_transacao
        match: {transaction_id: transacaoDaMarca}
  # Preenche a marca de toda linha, como o canal: o valor que o bloco conhece fica, e a marca vazia
  # ou que ele não conhece vira `semMarca`; o produto 09 com `semMarca` recusa mais abaixo.
  # Preenche o canal de toda linha e agrupa por ele, nunca pelo cru: o valor que a instituição
  # lista fica, e o canal vazio ou que ela não lista vira `semCanal`. Troque os valores pelos
  # mesmos do `case` do código (a lista é a mesma). O `case` do código recusa `semCanal` depois
  # do filtro de produto.
  - name: lancamentos
    description: Os lançamentos do trimestre, somados por rota, com o canal da metadata preenchido.
    from: lancamentos_com_canal
    compute:
      - as: canalBruto
        case:
          column: canalCru
          when:
            "app": {column: canalCru}
            "internet": {column: canalCru}
          otherwise: {constant: semCanal}
      - as: marcaBruta
        case:
          column: marcaBrutaCrua
          when:
            CASHOUT: {constant: CASHOUT}
            REFUND_CASHOUT: {constant: REFUND_CASHOUT}
            CASHIN_CAUTELAR_HOLD: {constant: CASHIN_CAUTELAR_HOLD}
            CASHIN_RELEASE_DEBIT: {constant: CASHIN_RELEASE_DEBIT}
          otherwise: {constant: semMarca}
    aggregate:
      groupBy: [mes, rotaTransacao, route_id, canalBruto, marcaBruta, type, direction]
      measures:
        - {as: transacoes, fn: sum, of: transacoes}
        - {as: linhas, fn: sum, of: linhas}
        - {as: valor, fn: sum, of: valor}
  # Preenche o canal de toda linha e agrupa por ele, nunca pelo cru: o valor que a instituição
  # lista fica, e o canal vazio ou que ela não lista vira `semCanal`. Troque os valores pelos
  # mesmos do `case` do código (a lista é a mesma). O `case` do código recusa `semCanal` depois
  # do filtro de produto. O `case` do código fica em `uso_por_mes`. Uma linha por transação:
  # `marca_da_transacao` lê a marca de cada uma e `uso_com_rota` a junta.
  - name: uso_lido
    description: Os créditos do trimestre com a conta da perna de origem da mesma transação, por
      rota, transação e mês.
    from: uso_com_canal
    compute:
      - as: canalBruto
        case:
          column: canalCru
          when:
            "app": {column: canalCru}
            "internet": {column: canalCru}
          otherwise: {constant: semCanal}
    aggregate:
      groupBy: [contaCliente, rotaTransacao, canalBruto, transaction_id, mes]
      measures:
        - {as: transacoes, fn: sum, of: transacoes}
  # Junta a rota (o produto) e a marca crua do trilho à linha de cada transação. A junção deixa
  # a marca vazia na transação sem documento ou sem a chave; `uso_marcado` a preenche, e nenhum
  # agrupamento a lê.
  - name: uso_com_rota
    from: uso_lido
    join:
      - query: rotas_classificadas
        match: {rotaTransacao: entity_id}
      - query: marca_da_transacao
        match: {transaction_id: transacaoDaMarca}
  # Preenche a marca de toda linha, como `lancamentos_marcados`, e calcula o produto da rota. A
  # cadeia de baixo lê a marca só nas linhas do produto 09.
  - name: uso_marcado
    description: Os créditos do trimestre por transação, com a marca preenchida e o produto da
      rota.
    from: uso_com_rota
    compute:
      - as: marcaBruta
        case:
          column: marcaBrutaCrua
          when:
            CASHOUT: {constant: CASHOUT}
            REFUND_CASHOUT: {constant: REFUND_CASHOUT}
            CASHIN_CAUTELAR_HOLD: {constant: CASHIN_CAUTELAR_HOLD}
            CASHIN_RELEASE_DEBIT: {constant: CASHIN_RELEASE_DEBIT}
          otherwise: {constant: semMarca}
      - as: produto
        case:
          column: metadata.cadoc6209Produto
          when:
            "01": {constant: "01"}
            "02": {constant: "02"}
            "03": {constant: "03"}
            "04": {constant: "04"}
            "06": {constant: "06"}
            "09": {constant: "09"}
            "10": {constant: "10"}
            fora: {constant: fora}
          otherwise: refuse
  # Copia a marca só nas linhas do produto 09. As outras linhas levam `naoPix`, com a marca que
  # tiverem: a tarifa, o TED e o empréstimo não têm marca, e o Pix recebido tem outra. O `case`
  # recusa o produto que não lista. `produtoDaPerna` guarda o produto de antes: a composição de
  # baixo calcula `produto` de novo e o motor não deixa um cálculo ler a coluna que ele mesmo
  # devolve.
  - name: pix_btg_do_09
    description: A marca do trilho, lida só nas linhas do produto 09.
    from: partes_por_produto
    compute:
      - as: marcaDo09
        case:
          column: produto
          when:
            "01": {constant: naoPix}
            "02": {constant: naoPix}
            "03": {constant: naoPix}
            "04": {constant: naoPix}
            "06": {constant: naoPix}
            "10": {constant: naoPix}
            fora: {constant: naoPix}
            "09": {column: marcaBruta}
          otherwise: refuse
      - as: produtoDaPerna
        case: {column: produto, when: {"-": {column: produto}}, otherwise: {column: produto}}
  # Pix BTG, valor `conta`. Cada marca que o BTG grava no 09: `CASHOUT` é o Pix enviado (o de
  # dentro do mesmo PSP também) e conta no 09; `REFUND_CASHOUT` e `CASHIN_CAUTELAR_HOLD` são a
  # devolução de um Pix recebido, e conta no 09; `CASHIN_RELEASE_DEBIT` é a liberação de um Pix
  # bloqueado e fica fora do 09. Marca que o bloco não lista, ou linha do 09 sem marca, recusa a
  # geração: um Pix enviado que o trilho não marcou é um fato que a instituição precisa ver.
  - name: pix_btg_classificado
    description: O produto de cada linha, com a devolução do trilho no valor da opção.
    from: pix_btg_do_09
    compute:
      - as: produto
        case:
          column: marcaDo09
          when:
            naoPix: {column: produtoDaPerna}
            CASHOUT: {column: produtoDaPerna}
            REFUND_CASHOUT: {column: produtoDaPerna}
            CASHIN_CAUTELAR_HOLD: {column: produtoDaPerna}
            CASHIN_RELEASE_DEBIT: {constant: fora}
          otherwise: refuse
  - name: operacoes_por_perna
    from: pix_btg_classificado
    compute:
      # No produto 03, cada crédito é uma transação (nota 2 da TEC, M p.19; analogia nossa).
      - as: quantidadeDoProduto
        case:
          column: produto
          when:
            '03':
              column: linhasDaPerna
          otherwise:
            column: transacoesDoProduto
  # A mesma cadeia no USUREMOT: a perna lida como o 09 a lê tem o mesmo produto aqui. Copia a marca
  # só nas linhas do produto 09. As outras linhas levam `naoPix`, com a marca que tiverem: a
  # tarifa, o TED e o empréstimo não têm marca, e o Pix recebido tem outra. O `case` recusa o
  # produto que não lista. `produtoDaPerna` guarda o produto de antes: a composição de baixo
  # calcula `produto` de novo e o motor não deixa um cálculo ler a coluna que ele mesmo devolve.
  - name: uso_pix_btg_do_09
    description: A marca do trilho, lida só nas linhas do produto 09.
    from: uso_marcado
    compute:
      - as: marcaDo09
        case:
          column: produto
          when:
            "01": {constant: naoPix}
            "02": {constant: naoPix}
            "03": {constant: naoPix}
            "04": {constant: naoPix}
            "06": {constant: naoPix}
            "10": {constant: naoPix}
            fora: {constant: naoPix}
            "09": {column: marcaBruta}
          otherwise: refuse
      - as: produtoDaPerna
        case: {column: produto, when: {"-": {column: produto}}, otherwise: {column: produto}}
  # A mesma cadeia no USUREMOT: a perna lida como o 09 a lê tem o mesmo produto aqui. Pix BTG,
  # valor `conta`. Cada marca que o BTG grava no 09: `CASHOUT` é o Pix enviado (o de dentro do
  # mesmo PSP também) e conta no 09; `REFUND_CASHOUT` e `CASHIN_CAUTELAR_HOLD` são a devolução
  # de um Pix recebido, e conta no 09; `CASHIN_RELEASE_DEBIT` é a liberação de um Pix bloqueado e
  # fica fora do 09. Marca que o bloco não lista, ou linha do 09 sem marca, recusa a geração: um
  # Pix enviado que o trilho não marcou é um fato que a instituição precisa ver.
  - name: uso_pix_btg_classificado
    description: O produto de cada linha, com a devolução do trilho no valor da opção.
    from: uso_pix_btg_do_09
    compute:
      - as: produto
        case:
          column: marcaDo09
          when:
            naoPix: {column: produtoDaPerna}
            CASHOUT: {column: produtoDaPerna}
            REFUND_CASHOUT: {column: produtoDaPerna}
            CASHIN_CAUTELAR_HOLD: {column: produtoDaPerna}
            CASHIN_RELEASE_DEBIT: {constant: fora}
          otherwise: refuse
  # O produto já vem da cadeia acima, com a marca do trilho: a transação de produto `fora`
  # (tarifa, Pix recebido, a devolução que o bloco tira do 09) não faz usuário.
  - name: uso_por_mes
    from: uso_pix_btg_classificado
    compute:
      - as: canal
        case:
          column: canalBruto
          when:
            "app": {constant: "01"}
            "internet": {constant: "03"}
          otherwise: refuse
    filters:
      - {field: produto, operator: nin, values: [fora]}
    aggregate:
      groupBy: [contaCliente, canal, mes]
      measures:
        - {as: transacoesDoMes, fn: sum, of: transacoes}
```

**Bloco `devolucao-pix-jd-metadado`.**

```yaml
# bloco devolucao-pix-jd-metadado
# Devolução de Pix enviada pela instituição, no trilho Pix JD, valor `fora`: a devolução fica
# fora do 09. As marcas são `metadata.flow` e `metadata.direction` da transação. O bloco lê as
# marcas só nas linhas do produto 09; as outras linhas passam sem mudança. Uma opção cobre a
# devolução voluntária e a do MED. O TED não é Pix: as devoluções dele não entram nesta
# opção. Este bloco parte do bloco `canal-metadado` (monte os dois, o canal primeiro): ele junta
# a marca à leitura por transação que esse bloco já faz e deixa o canal da metadata como está.
# Quem usa outra forma de canal faz a mesma mudança nas consultas dessa forma. O único valor que
# o bloco grava é `fora`. Atenção: a forma deste bloco vem da documentação do Midaz (o guia do
# agente), não do código do trilho Pix JD. Ela precisa ser conferida sobre lançamentos reais
# antes do uso: o motor carrega e planeja o bloco, e nenhum cenário de homologação o executa
# sobre lançamentos. O USUREMOT lê a mesma marca, no mesmo lugar: a perna que o bloco tira do 09
# também deixa o titular debitado fora dos usuários do canal. A prévia lê só consulta que lê
# uma tabela. Aqui a leitura dos lançamentos é uma composição: para ver os lançamentos por
# mês e por rota, abra a prévia de `lancamentos_por_transacao`, que lê a tabela.
queries:
  # A marca que o trilho grava na transação (`metadata.flow` e `metadata.direction`, coleção
  # `transaction` de `midaz_transaction_mongodb`). A coleção não tem organização: o escopo da
  # instituição a marca como compartilhada, e a junção por `transaction_id` = `entity_id` deixa
  # a leitura dentro do trimestre. Esta consulta só devolve o valor cru; o `case` que o lê fica em
  # `pix_jd_do_09`, e só nas linhas do 09.
  - name: marca_da_transacao
    description: O valor cru da marca que o trilho gravou na metadata de cada transação lida.
    dataSource: midaz_transaction_mongodb
    table: transaction
    filters:
      - field: entity_id
        operator: in
        values:
        - query: lancamentos_por_transacao
          column: transaction_id
        - query: uso_por_transacao
          column: transaction_id
    compute:
      - as: transacaoDaMarca
        case: {column: entity_id, when: {"-": {column: entity_id}}, otherwise: {column: entity_id}}
      - as: marcaFluxoCrua
        case:
          column: metadata.flow
          when:
            '-':
              column: metadata.flow
          otherwise:
            column: metadata.flow
      - as: marcaDirecaoCrua
        case:
          column: metadata.direction
          when:
            '-':
              column: metadata.direction
          otherwise:
            column: metadata.direction
    select: [metadata.flow, metadata.direction]
  # ---------------------------------------------------------------- razão
  # Só a transação aprovada que não desfaz outra nem foi desfeita. Junta o valor cru do canal. A
  # junção o deixa vazio na transação sem documento: o preenchimento e o agrupamento ficam na
  # consulta de baixo. A marca que o trilho gravou entra junto com o canal, pela mesma chave da
  # transação: a junção a deixa vazia na transação sem documento ou sem a chave, e
  # `lancamentos` a preenche.
  - name: lancamentos_com_canal
    description: Os lançamentos do trimestre por transação, com o valor cru do canal e da marca.
    from: lancamentos_por_transacao
    join:
      - query: canal_da_transacao
        match: {transaction_id: transacaoDoCanal}
      - query: marca_da_transacao
        match: {transaction_id: transacaoDaMarca}
  # Preenche a marca de toda linha, como o canal: o valor que o bloco conhece fica, e a marca vazia
  # ou que ele não conhece vira `semMarca`; o produto 09 com `semMarca` recusa mais abaixo.
  # Preenche o canal de toda linha e agrupa por ele, nunca pelo cru: o valor que a instituição
  # lista fica, e o canal vazio ou que ela não lista vira `semCanal`. Troque os valores pelos
  # mesmos do `case` do código (a lista é a mesma). O `case` do código recusa `semCanal` depois
  # do filtro de produto.
  - name: lancamentos
    description: Os lançamentos do trimestre, somados por rota, com o canal da metadata preenchido.
    from: lancamentos_com_canal
    compute:
      - as: canalBruto
        case:
          column: canalCru
          when:
            "app": {column: canalCru}
            "internet": {column: canalCru}
          otherwise: {constant: semCanal}
      - as: marcaFluxo
        case:
          column: marcaFluxoCrua
          when:
            CASH_OUT: {constant: CASH_OUT}
            P2P: {constant: P2P}
            REFUND: {constant: REFUND}
            MED: {constant: MED}
          otherwise: {constant: semMarca}
      - as: marcaDirecao
        case:
          column: marcaDirecaoCrua
          when:
            IN: {constant: IN}
            OUT: {constant: OUT}
          otherwise: {constant: semMarca}
    aggregate:
      groupBy: [mes, rotaTransacao, route_id, canalBruto, marcaFluxo, marcaDirecao, type, direction]
      measures:
        - {as: transacoes, fn: sum, of: transacoes}
        - {as: linhas, fn: sum, of: linhas}
        - {as: valor, fn: sum, of: valor}
  # Preenche o canal de toda linha e agrupa por ele, nunca pelo cru: o valor que a instituição
  # lista fica, e o canal vazio ou que ela não lista vira `semCanal`. Troque os valores pelos
  # mesmos do `case` do código (a lista é a mesma). O `case` do código recusa `semCanal` depois
  # do filtro de produto. O `case` do código fica em `uso_por_mes`. Uma linha por transação:
  # `marca_da_transacao` lê a marca de cada uma e `uso_com_rota` a junta.
  - name: uso_lido
    description: Os créditos do trimestre com a conta da perna de origem da mesma transação, por
      rota, transação e mês.
    from: uso_com_canal
    compute:
      - as: canalBruto
        case:
          column: canalCru
          when:
            "app": {column: canalCru}
            "internet": {column: canalCru}
          otherwise: {constant: semCanal}
    aggregate:
      groupBy: [contaCliente, rotaTransacao, canalBruto, transaction_id, mes]
      measures:
        - {as: transacoes, fn: sum, of: transacoes}
  # Junta a rota (o produto) e a marca crua do trilho à linha de cada transação. A junção deixa
  # a marca vazia na transação sem documento ou sem a chave; `uso_marcado` a preenche, e nenhum
  # agrupamento a lê.
  - name: uso_com_rota
    from: uso_lido
    join:
      - query: rotas_classificadas
        match: {rotaTransacao: entity_id}
      - query: marca_da_transacao
        match: {transaction_id: transacaoDaMarca}
  # Preenche a marca de toda linha, como `lancamentos_marcados`, e calcula o produto da rota. A
  # cadeia de baixo lê a marca só nas linhas do produto 09.
  - name: uso_marcado
    description: Os créditos do trimestre por transação, com a marca preenchida e o produto da
      rota.
    from: uso_com_rota
    compute:
      - as: marcaFluxo
        case:
          column: marcaFluxoCrua
          when:
            CASH_OUT: {constant: CASH_OUT}
            P2P: {constant: P2P}
            REFUND: {constant: REFUND}
            MED: {constant: MED}
          otherwise: {constant: semMarca}
      - as: marcaDirecao
        case:
          column: marcaDirecaoCrua
          when:
            IN: {constant: IN}
            OUT: {constant: OUT}
          otherwise: {constant: semMarca}
      - as: produto
        case:
          column: metadata.cadoc6209Produto
          when:
            "01": {constant: "01"}
            "02": {constant: "02"}
            "03": {constant: "03"}
            "04": {constant: "04"}
            "06": {constant: "06"}
            "09": {constant: "09"}
            "10": {constant: "10"}
            fora: {constant: fora}
          otherwise: refuse
  # Copia a marca só nas linhas do produto 09. As outras linhas levam `naoPix`, com a marca que
  # tiverem: a tarifa, o TED e o empréstimo não têm marca, e o Pix recebido tem outra. O `case`
  # recusa o produto que não lista. `produtoDaPerna` guarda o produto de antes: a composição de
  # baixo calcula `produto` de novo e o motor não deixa um cálculo ler a coluna que ele mesmo
  # devolve.
  - name: pix_jd_do_09
    description: As duas marcas do trilho, lidas só nas linhas do produto 09.
    from: partes_por_produto
    compute:
      - as: fluxoDo09
        case:
          column: produto
          when:
            "01": {constant: naoPix}
            "02": {constant: naoPix}
            "03": {constant: naoPix}
            "04": {constant: naoPix}
            "06": {constant: naoPix}
            "10": {constant: naoPix}
            fora: {constant: naoPix}
            "09": {column: marcaFluxo}
          otherwise: refuse
      - as: direcaoDo09
        case:
          column: produto
          when:
            "01": {constant: naoPix}
            "02": {constant: naoPix}
            "03": {constant: naoPix}
            "04": {constant: naoPix}
            "06": {constant: naoPix}
            "10": {constant: naoPix}
            fora: {constant: naoPix}
            "09": {column: marcaDirecao}
          otherwise: refuse
      - as: produtoDaPerna
        case: {column: produto, when: {"-": {column: produto}}, otherwise: {column: produto}}
  # Junta as duas marcas numa só. `CASH_OUT` e `P2P` são o Pix enviado; `REFUND` e `MED` são
  # devolução, e a direção diz de que lado: `OUT` é a que a instituição enviou. Valor que o
  # bloco não lista recusa.
  - name: pix_jd_marca
    description: A marca única do Pix JD, a partir do fluxo e da direção.
    from: pix_jd_do_09
    compute:
      - as: marcaJd
        case:
          column: fluxoDo09
          when:
            naoPix: {constant: naoPix}
            CASH_OUT: {constant: envio}
            P2P: {constant: envio}
            REFUND: {column: direcaoDo09}
            MED: {column: direcaoDo09}
          otherwise: refuse
  # Pix JD, valor `fora`: a devolução que a instituição envia (`OUT`) fica fora do 09. O `P2P`
  # conta como Pix enviado: é a leitura que fazemos da documentação. Devolução com direção
  # `IN` no 09 recusa a geração: a documentação a dá como recebida, e uma linha assim no 09 é
  # um fato que a instituição precisa ver.
  - name: pix_jd_classificado
    description: O produto de cada linha, com a devolução do trilho fora do 09.
    from: pix_jd_marca
    compute:
      - as: produto
        case:
          column: marcaJd
          when:
            naoPix: {column: produtoDaPerna}
            envio: {column: produtoDaPerna}
            OUT: {constant: fora}
          otherwise: refuse
  - name: operacoes_por_perna
    from: pix_jd_classificado
    compute:
      # No produto 03, cada crédito é uma transação (nota 2 da TEC, M p.19; analogia nossa).
      - as: quantidadeDoProduto
        case:
          column: produto
          when:
            '03':
              column: linhasDaPerna
          otherwise:
            column: transacoesDoProduto
  # A mesma cadeia no USUREMOT: a perna lida como o 09 a lê tem o mesmo produto aqui. Copia a marca
  # só nas linhas do produto 09. As outras linhas levam `naoPix`, com a marca que tiverem: a
  # tarifa, o TED e o empréstimo não têm marca, e o Pix recebido tem outra. O `case` recusa o
  # produto que não lista. `produtoDaPerna` guarda o produto de antes: a composição de baixo
  # calcula `produto` de novo e o motor não deixa um cálculo ler a coluna que ele mesmo devolve.
  - name: uso_pix_jd_do_09
    description: As duas marcas do trilho, lidas só nas linhas do produto 09.
    from: uso_marcado
    compute:
      - as: fluxoDo09
        case:
          column: produto
          when:
            "01": {constant: naoPix}
            "02": {constant: naoPix}
            "03": {constant: naoPix}
            "04": {constant: naoPix}
            "06": {constant: naoPix}
            "10": {constant: naoPix}
            fora: {constant: naoPix}
            "09": {column: marcaFluxo}
          otherwise: refuse
      - as: direcaoDo09
        case:
          column: produto
          when:
            "01": {constant: naoPix}
            "02": {constant: naoPix}
            "03": {constant: naoPix}
            "04": {constant: naoPix}
            "06": {constant: naoPix}
            "10": {constant: naoPix}
            fora: {constant: naoPix}
            "09": {column: marcaDirecao}
          otherwise: refuse
      - as: produtoDaPerna
        case: {column: produto, when: {"-": {column: produto}}, otherwise: {column: produto}}
  # A mesma cadeia no USUREMOT: a perna lida como o 09 a lê tem o mesmo produto aqui. Junta as duas
  # marcas numa só. `CASH_OUT` e `P2P` são o Pix enviado; `REFUND` e `MED` são devolução, e a
  # direção diz de que lado: `OUT` é a que a instituição enviou. Valor que o bloco não lista
  # recusa.
  - name: uso_pix_jd_marca
    description: A marca única do Pix JD, a partir do fluxo e da direção.
    from: uso_pix_jd_do_09
    compute:
      - as: marcaJd
        case:
          column: fluxoDo09
          when:
            naoPix: {constant: naoPix}
            CASH_OUT: {constant: envio}
            P2P: {constant: envio}
            REFUND: {column: direcaoDo09}
            MED: {column: direcaoDo09}
          otherwise: refuse
  # A mesma cadeia no USUREMOT: a perna lida como o 09 a lê tem o mesmo produto aqui. Pix JD, valor
  # `fora`: a devolução que a instituição envia (`OUT`) fica fora do 09. O `P2P` conta como Pix
  # enviado: é a leitura que fazemos da documentação. Devolução com direção `IN` no 09 recusa
  # a geração: a documentação a dá como recebida, e uma linha assim no 09 é um fato que a
  # instituição precisa ver.
  - name: uso_pix_jd_classificado
    description: O produto de cada linha, com a devolução do trilho fora do 09.
    from: uso_pix_jd_marca
    compute:
      - as: produto
        case:
          column: marcaJd
          when:
            naoPix: {column: produtoDaPerna}
            envio: {column: produtoDaPerna}
            OUT: {constant: fora}
          otherwise: refuse
  # O produto já vem da cadeia acima, com a marca do trilho: a transação de produto `fora`
  # (tarifa, Pix recebido, a devolução que o bloco tira do 09) não faz usuário.
  - name: uso_por_mes
    from: uso_pix_jd_classificado
    compute:
      - as: canal
        case:
          column: canalBruto
          when:
            "app": {constant: "01"}
            "internet": {constant: "03"}
          otherwise: refuse
    filters:
      - {field: produto, operator: nin, values: [fora]}
    aggregate:
      groupBy: [contaCliente, canal, mes]
      measures:
        - {as: transacoesDoMes, fn: sum, of: transacoes}
```

**Bloco `devolucao-pix-lerian-metadado`.**

```yaml
# bloco devolucao-pix-lerian-metadado
# Devolução de Pix enviada pela instituição, no trilho Pix Lerian, valor `fora`: a devolução
# fica fora do 09. A marca é `metadata.refund_id` da transação: o trilho a grava nas duas
# devoluções, a recebida e a enviada, e a documentação não traz chave que as separe. Por isso
# este bloco tira do 09 toda transação com `refund_id`. Uma instituição que recebe devolução
# no 09 do Pix Lerian precisa de outra chave. O bloco lê a marca só nas linhas do produto 09; as
# outras linhas passam sem mudança. Este bloco parte do bloco `canal-metadado` (monte os dois, o
# canal primeiro). O TED não é Pix: as devoluções dele não entram nesta opção. A leitura da
# marca guarda só as transações com `refund_id` e dá a elas a etiqueta `devolucao`: um `case`
# não testa presença. Atenção: a forma deste bloco vem da documentação do Midaz (o guia do
# agente), não do código do trilho Pix Lerian. Ela precisa ser conferida sobre lançamentos reais
# antes do uso: o motor carrega e planeja o bloco, e nenhum cenário de homologação o executa
# sobre lançamentos. O USUREMOT lê a mesma marca, no mesmo lugar: a perna que o bloco tira do 09
# também deixa o titular debitado fora dos usuários do canal. A prévia lê só consulta que lê
# uma tabela. Aqui a leitura dos lançamentos é uma composição: para ver os lançamentos por mês
# e por rota, abra a prévia de `lancamentos_por_transacao`, que lê a tabela.
queries:
  # A marca que o trilho grava na transação (`metadata.refund_id`, coleção `transaction` de
  # `midaz_transaction_mongodb`). A coleção não tem organização: o escopo da instituição a
  # marca como compartilhada, e a junção por `transaction_id` = `entity_id` deixa a leitura dentro
  # do trimestre. Esta consulta só devolve o valor cru e só das transações que têm a chave, com
  # a etiqueta `devolucao`; o `case` que o lê fica em `pix_lerian_do_09`, e só nas linhas do 09.
  - name: marca_da_transacao
    description: O valor cru da marca que o trilho gravou na metadata de cada transação lida.
    dataSource: midaz_transaction_mongodb
    table: transaction
    filters:
      - field: entity_id
        operator: in
        values:
        - query: lancamentos_por_transacao
          column: transaction_id
        - query: uso_por_transacao
          column: transaction_id
      - {field: metadata.refund_id, operator: notNull}
    compute:
      - as: transacaoDaMarca
        case: {column: entity_id, when: {"-": {column: entity_id}}, otherwise: {column: entity_id}}
      - as: marcaDevolucaoCrua
        case:
          column: metadata.refund_id
          when:
            '-':
              constant: devolucao
          otherwise:
            constant: devolucao
    select: [metadata.refund_id]
  # ---------------------------------------------------------------- razão
  # Só a transação aprovada que não desfaz outra nem foi desfeita. Junta o valor cru do canal. A
  # junção o deixa vazio na transação sem documento: o preenchimento e o agrupamento ficam na
  # consulta de baixo. A marca que o trilho gravou entra junto com o canal, pela mesma chave da
  # transação: a junção a deixa vazia na transação sem documento ou sem a chave, e
  # `lancamentos` a preenche.
  - name: lancamentos_com_canal
    description: Os lançamentos do trimestre por transação, com o valor cru do canal e da marca.
    from: lancamentos_por_transacao
    join:
      - query: canal_da_transacao
        match: {transaction_id: transacaoDoCanal}
      - query: marca_da_transacao
        match: {transaction_id: transacaoDaMarca}
  # Preenche a marca de toda linha, como o canal: o valor que o bloco conhece fica, e a marca vazia
  # ou que ele não conhece vira `semMarca`; o produto 09 com `semMarca` recusa mais abaixo.
  # Preenche o canal de toda linha e agrupa por ele, nunca pelo cru: o valor que a instituição
  # lista fica, e o canal vazio ou que ela não lista vira `semCanal`. Troque os valores pelos
  # mesmos do `case` do código (a lista é a mesma). O `case` do código recusa `semCanal` depois
  # do filtro de produto.
  - name: lancamentos
    description: Os lançamentos do trimestre, somados por rota, com o canal da metadata preenchido.
    from: lancamentos_com_canal
    compute:
      - as: canalBruto
        case:
          column: canalCru
          when:
            "app": {column: canalCru}
            "internet": {column: canalCru}
          otherwise: {constant: semCanal}
      - as: marcaDevolucao
        case:
          column: marcaDevolucaoCrua
          when:
            devolucao: {constant: devolucao}
          otherwise: {constant: semMarca}
    aggregate:
      groupBy: [mes, rotaTransacao, route_id, canalBruto, marcaDevolucao, type, direction]
      measures:
        - {as: transacoes, fn: sum, of: transacoes}
        - {as: linhas, fn: sum, of: linhas}
        - {as: valor, fn: sum, of: valor}
  # Preenche o canal de toda linha e agrupa por ele, nunca pelo cru: o valor que a instituição
  # lista fica, e o canal vazio ou que ela não lista vira `semCanal`. Troque os valores pelos
  # mesmos do `case` do código (a lista é a mesma). O `case` do código recusa `semCanal` depois
  # do filtro de produto. O `case` do código fica em `uso_por_mes`. Uma linha por transação:
  # `marca_da_transacao` lê a marca de cada uma e `uso_com_rota` a junta.
  - name: uso_lido
    description: Os créditos do trimestre com a conta da perna de origem da mesma transação, por
      rota, transação e mês.
    from: uso_com_canal
    compute:
      - as: canalBruto
        case:
          column: canalCru
          when:
            "app": {column: canalCru}
            "internet": {column: canalCru}
          otherwise: {constant: semCanal}
    aggregate:
      groupBy: [contaCliente, rotaTransacao, canalBruto, transaction_id, mes]
      measures:
        - {as: transacoes, fn: sum, of: transacoes}
  # Junta a rota (o produto) e a marca crua do trilho à linha de cada transação. A junção deixa
  # a marca vazia na transação sem documento ou sem a chave; `uso_marcado` a preenche, e nenhum
  # agrupamento a lê.
  - name: uso_com_rota
    from: uso_lido
    join:
      - query: rotas_classificadas
        match: {rotaTransacao: entity_id}
      - query: marca_da_transacao
        match: {transaction_id: transacaoDaMarca}
  # Preenche a marca de toda linha, como `lancamentos_marcados`, e calcula o produto da rota. A
  # cadeia de baixo lê a marca só nas linhas do produto 09.
  - name: uso_marcado
    description: Os créditos do trimestre por transação, com a marca preenchida e o produto da
      rota.
    from: uso_com_rota
    compute:
      - as: marcaDevolucao
        case:
          column: marcaDevolucaoCrua
          when:
            devolucao: {constant: devolucao}
          otherwise: {constant: semMarca}
      - as: produto
        case:
          column: metadata.cadoc6209Produto
          when:
            "01": {constant: "01"}
            "02": {constant: "02"}
            "03": {constant: "03"}
            "04": {constant: "04"}
            "06": {constant: "06"}
            "09": {constant: "09"}
            "10": {constant: "10"}
            fora: {constant: fora}
          otherwise: refuse
  # Copia a etiqueta da devolução só nas linhas do produto 09. As outras linhas levam `naoPix`,
  # qualquer que seja a etiqueta. Uma linha do 09 de uma transação que não é devolução não
  # tem etiqueta e passa.
  - name: pix_lerian_do_09
    description: A etiqueta da devolução, lida só nas linhas do produto 09.
    from: partes_por_produto
    compute:
      - as: marcaDo09
        case:
          column: produto
          when:
            "01": {constant: naoPix}
            "02": {constant: naoPix}
            "03": {constant: naoPix}
            "04": {constant: naoPix}
            "06": {constant: naoPix}
            "10": {constant: naoPix}
            fora: {constant: naoPix}
            "09": {column: marcaDevolucao}
          otherwise: refuse
  # Tira da cadeia as linhas do 09 que são devolução. O filtro `nin` mantém a linha sem valor:
  # as linhas `naoPix` e o Pix enviado comum ficam, e só a devolução sai.
  - name: pix_lerian_classificado
    description: As linhas sem a devolução do trilho no 09.
    from: pix_lerian_do_09
    filters:
      - {field: marcaDo09, operator: nin, values: [devolucao]}
  - name: operacoes_por_perna
    from: pix_lerian_classificado
    compute:
      # No produto 03, cada crédito é uma transação (nota 2 da TEC, M p.19; analogia nossa).
      - as: quantidadeDoProduto
        case:
          column: produto
          when:
            '03':
              column: linhasDaPerna
          otherwise:
            column: transacoesDoProduto
  # A mesma cadeia no USUREMOT: a perna lida como o 09 a lê tem o mesmo produto aqui. Copia a
  # etiqueta da devolução só nas linhas do produto 09. As outras linhas levam `naoPix`, qualquer
  # que seja a etiqueta. Uma linha do 09 de uma transação que não é devolução não tem
  # etiqueta e passa.
  - name: uso_pix_lerian_do_09
    description: A etiqueta da devolução, lida só nas linhas do produto 09.
    from: uso_marcado
    compute:
      - as: marcaDo09
        case:
          column: produto
          when:
            "01": {constant: naoPix}
            "02": {constant: naoPix}
            "03": {constant: naoPix}
            "04": {constant: naoPix}
            "06": {constant: naoPix}
            "10": {constant: naoPix}
            fora: {constant: naoPix}
            "09": {column: marcaDevolucao}
          otherwise: refuse
  # A mesma cadeia no USUREMOT: a perna lida como o 09 a lê tem o mesmo produto aqui. Tira da
  # cadeia as linhas do 09 que são devolução. O filtro `nin` mantém a linha sem valor: as linhas
  # `naoPix` e o Pix enviado comum ficam, e só a devolução sai.
  - name: uso_pix_lerian_classificado
    description: As linhas sem a devolução do trilho no 09.
    from: uso_pix_lerian_do_09
    filters:
      - {field: marcaDo09, operator: nin, values: [devolucao]}
  # O produto já vem da cadeia acima, com a marca do trilho: a transação de produto `fora`
  # (tarifa, Pix recebido, a devolução que o bloco tira do 09) não faz usuário.
  - name: uso_por_mes
    from: uso_pix_lerian_classificado
    compute:
      - as: canal
        case:
          column: canalBruto
          when:
            "app": {constant: "01"}
            "internet": {constant: "03"}
          otherwise: refuse
    filters:
      - {field: produto, operator: nin, values: [fora]}
    aggregate:
      groupBy: [contaCliente, canal, mes]
      measures:
        - {as: transacoesDoMes, fn: sum, of: transacoes}
```

**Bloco `devolucao-ted-jd-metadado`.**

```yaml
# bloco devolucao-ted-jd-metadado
# Devolução de TED enviada pela instituição, no trilho TED JD: a devolução fica fora do 03.
# A marca é `metadata.flow` da transação, e o valor que o bloco lê é `REFUND`, o do
# chargeback de uma TED recebida e o do reembolso de uma TED enviada que volta (leitura nossa, do
# código do trilho). A leitura guarda só as transações com `flow` igual a `REFUND`: a
# transação sem documento de metadata, ou sem a chave, não tem etiqueta, conta no 03 como
# antes e não recusa a geração. O bloco lê a etiqueta só nas linhas do produto 03; as outras
# linhas passam sem mudança, e a perna de tarifa da devolução fica como está. Este bloco
# parte do bloco `canal-metadado` (monte os dois, o canal primeiro). Ele troca
# `operacoes_por_perna`, como os blocos de devolução de Pix: não se monta junto com um deles.
# A prévia lê só consulta que lê uma tabela. Aqui a leitura dos lançamentos é uma
# composição: para ver os lançamentos por mês e por rota, abra a prévia de
# `lancamentos_por_transacao`, que lê a tabela.
queries:
  # A marca que o trilho grava na transação (`metadata.flow`, coleção `transaction` de
  # `midaz_transaction_mongodb`). A coleção não tem organização: o escopo da instituição a
  # marca como compartilhada, e a junção por `transaction_id` = `entity_id` deixa a leitura dentro
  # do trimestre. Esta consulta só devolve o valor cru e só das transações que têm a chave, com
  # a etiqueta `devolucao`; o `case` que o lê fica em `ted_jd_do_03`, e só nas linhas do 03.
  - name: marca_da_transacao
    description: O valor cru da marca que o trilho gravou na metadata de cada transação lida.
    dataSource: midaz_transaction_mongodb
    table: transaction
    filters:
      - field: entity_id
        operator: in
        values:
        - query: lancamentos_por_transacao
          column: transaction_id
        - query: uso_por_transacao
          column: transaction_id
      - {field: metadata.flow, operator: eq, values: [REFUND]}
    compute:
      - as: transacaoDaMarca
        case: {column: entity_id, when: {"-": {column: entity_id}}, otherwise: {column: entity_id}}
      - as: marcaDevolucaoCrua
        case:
          column: metadata.flow
          when:
            '-':
              constant: devolucao
          otherwise:
            constant: devolucao
    select: [metadata.flow]
  # ---------------------------------------------------------------- razão
  # Só a transação aprovada que não desfaz outra nem foi desfeita. Junta o valor cru do canal. A
  # junção o deixa vazio na transação sem documento: o preenchimento e o agrupamento ficam na
  # consulta de baixo. A marca que o trilho gravou entra junto com o canal, pela mesma chave da
  # transação: a junção a deixa vazia na transação sem documento ou sem a chave, e
  # `lancamentos` a preenche.
  - name: lancamentos_com_canal
    description: Os lançamentos do trimestre por transação, com o valor cru do canal e da marca.
    from: lancamentos_por_transacao
    join:
      - query: canal_da_transacao
        match: {transaction_id: transacaoDoCanal}
      - query: marca_da_transacao
        match: {transaction_id: transacaoDaMarca}
  # Preenche a marca de toda linha, como o canal: o valor que o bloco conhece fica, e a marca vazia
  # ou que ele não conhece vira `semMarca`; o produto 09 com `semMarca` recusa mais abaixo.
  # Preenche o canal de toda linha e agrupa por ele, nunca pelo cru: o valor que a instituição
  # lista fica, e o canal vazio ou que ela não lista vira `semCanal`. Troque os valores pelos
  # mesmos do `case` do código (a lista é a mesma). O `case` do código recusa `semCanal` depois
  # do filtro de produto.
  - name: lancamentos
    description: Os lançamentos do trimestre, somados por rota, com o canal da metadata preenchido.
    from: lancamentos_com_canal
    compute:
      - as: canalBruto
        case:
          column: canalCru
          when:
            "app": {column: canalCru}
            "internet": {column: canalCru}
          otherwise: {constant: semCanal}
      - as: marcaDevolucao
        case:
          column: marcaDevolucaoCrua
          when:
            devolucao: {constant: devolucao}
          otherwise: {constant: semMarca}
    aggregate:
      groupBy: [mes, rotaTransacao, route_id, canalBruto, marcaDevolucao, type, direction]
      measures:
        - {as: transacoes, fn: sum, of: transacoes}
        - {as: linhas, fn: sum, of: linhas}
        - {as: valor, fn: sum, of: valor}
  # Preenche o canal de toda linha e agrupa por ele, nunca pelo cru: o valor que a instituição
  # lista fica, e o canal vazio ou que ela não lista vira `semCanal`. Troque os valores pelos
  # mesmos do `case` do código (a lista é a mesma). O `case` do código recusa `semCanal` depois
  # do filtro de produto. O `case` do código fica em `uso_por_mes`. Uma linha por transação:
  # `marca_da_transacao` lê a marca de cada uma e `uso_com_rota` a junta.
  - name: uso_lido
    description: Os créditos do trimestre com a conta da perna de origem da mesma transação, por
      rota, transação e mês.
    from: uso_com_canal
    compute:
      - as: canalBruto
        case:
          column: canalCru
          when:
            "app": {column: canalCru}
            "internet": {column: canalCru}
          otherwise: {constant: semCanal}
    aggregate:
      groupBy: [contaCliente, rotaTransacao, canalBruto, transaction_id, mes]
      measures:
        - {as: transacoes, fn: sum, of: transacoes}
  # Junta a rota (o produto) e a marca crua do trilho à linha de cada transação. A junção deixa
  # a marca vazia na transação sem documento ou sem a chave; `uso_marcado` a preenche, e nenhum
  # agrupamento a lê.
  - name: uso_com_rota
    from: uso_lido
    join:
      - query: rotas_classificadas
        match: {rotaTransacao: entity_id}
      - query: marca_da_transacao
        match: {transaction_id: transacaoDaMarca}
  # Preenche a marca de toda linha, como `lancamentos_marcados`, e calcula o produto da rota. A
  # cadeia de baixo lê a marca só nas linhas do produto 03.
  - name: uso_marcado
    description: Os créditos do trimestre por transação, com a marca preenchida e o produto da
      rota.
    from: uso_com_rota
    compute:
      - as: marcaDevolucao
        case:
          column: marcaDevolucaoCrua
          when:
            devolucao: {constant: devolucao}
          otherwise: {constant: semMarca}
      - as: produto
        case:
          column: metadata.cadoc6209Produto
          when:
            "01": {constant: "01"}
            "02": {constant: "02"}
            "03": {constant: "03"}
            "04": {constant: "04"}
            "06": {constant: "06"}
            "09": {constant: "09"}
            "10": {constant: "10"}
            fora: {constant: fora}
          otherwise: refuse
  # Copia a etiqueta da devolução só nas linhas do produto 03. As outras linhas levam `naoTed`,
  # qualquer que seja a etiqueta. A linha do 03 de uma transação sem etiqueta é a TED comum, e a
  # sem documento de metadata também: nenhuma recusa. `produtoDaPerna` guarda o produto de antes: a
  # composição de baixo calcula `produto` de novo e o motor não deixa um cálculo ler a coluna
  # que ele mesmo devolve.
  - name: ted_jd_do_03
    description: A etiqueta da devolução, lida só nas linhas do produto 03.
    from: partes_por_produto
    compute:
      - as: marcaDo03
        case:
          column: produto
          when:
            "03": {column: marcaDevolucao}
          otherwise: {constant: naoTed}
      - as: produtoDaPerna
        case: {column: produto, when: {"-": {column: produto}}, otherwise: {column: produto}}
  # Tira a devolução do 03: a linha com a etiqueta leva `fora`, e toda outra linha fica com o
  # produto de antes. A etiqueta vazia (`semMarca`) e a de uma linha que não é do 03 caem no
  # `otherwise`.
  - name: ted_jd_classificado
    description: O produto de cada linha, com a devolução da TED fora do 03.
    from: ted_jd_do_03
    compute:
      - as: produto
        case:
          column: marcaDo03
          when:
            devolucao: {constant: fora}
          otherwise: {column: produtoDaPerna}
  - name: operacoes_por_perna
    from: ted_jd_classificado
    compute:
      # No produto 03, cada crédito é uma transação (nota 2 da TEC, M p.19; analogia nossa).
      - as: quantidadeDoProduto
        case:
          column: produto
          when:
            '03':
              column: linhasDaPerna
          otherwise:
            column: transacoesDoProduto
  # A mesma cadeia no USUREMOT: a perna lida como o 03 a lê tem o mesmo produto aqui. Copia a
  # etiqueta da devolução só nas linhas do produto 03. As outras linhas levam `naoTed`, qualquer
  # que seja a etiqueta. A linha do 03 de uma transação sem etiqueta é a TED comum, e a sem
  # documento de metadata também: nenhuma recusa. `produtoDaPerna` guarda o produto de antes: a
  # composição de baixo calcula `produto` de novo e o motor não deixa um cálculo ler a coluna
  # que ele mesmo devolve.
  - name: uso_ted_jd_do_03
    description: A etiqueta da devolução, lida só nas linhas do produto 03.
    from: uso_marcado
    compute:
      - as: marcaDo03
        case:
          column: produto
          when:
            "03": {column: marcaDevolucao}
          otherwise: {constant: naoTed}
      - as: produtoDaPerna
        case: {column: produto, when: {"-": {column: produto}}, otherwise: {column: produto}}
  # A mesma cadeia no USUREMOT: a perna lida como o 03 a lê tem o mesmo produto aqui. Tira a
  # devolução do 03: a linha com a etiqueta leva `fora`, e toda outra linha fica com o produto de
  # antes. A etiqueta vazia (`semMarca`) e a de uma linha que não é do 03 caem no `otherwise`.
  - name: uso_ted_jd_classificado
    description: O produto de cada linha, com a devolução da TED fora do 03.
    from: uso_ted_jd_do_03
    compute:
      - as: produto
        case:
          column: marcaDo03
          when:
            devolucao: {constant: fora}
          otherwise: {column: produtoDaPerna}
  # O produto já vem da cadeia acima, com a marca do trilho: a transação de produto `fora`
  # (tarifa, Pix recebido, a devolução que o bloco tira do 03) não faz usuário.
  - name: uso_por_mes
    from: uso_ted_jd_classificado
    compute:
      - as: canal
        case:
          column: canalBruto
          when:
            "app": {constant: "01"}
            "internet": {constant: "03"}
          otherwise: refuse
    filters:
      - {field: produto, operator: nin, values: [fora]}
    aggregate:
      groupBy: [contaCliente, canal, mes]
      measures:
        - {as: transacoesDoMes, fn: sum, of: transacoes}
```

**Bloco `devolucao-pix-ted-jd-metadado`.**

```yaml
# bloco devolucao-pix-ted-jd-metadado
# Devolução de Pix e de TED enviadas pela instituição, no trilho JD (Pix JD e TED JD juntos): a
# devolução do Pix fica fora do 09, como no bloco `devolucao-pix-jd`, e a devolução da TED, a
# transação com `metadata.flow` igual a `REFUND`, fica fora do 03, como no bloco
# `devolucao-ted-jd`. As marcas são `metadata.flow` e `metadata.direction` da transação, lidas
# uma vez: o produto 09 com valor que o bloco não lista recusa, e a transação do 03 sem a marca
# conta no 03 como antes e não recusa. A cadeia do 03 vem depois da do 09 e lê o produto que ela
# devolve. Este bloco parte do bloco `canal-metadado` (monte os dois, o canal primeiro). Ele troca
# `lancamentos`, `operacoes_por_perna` e a cadeia do USUREMOT: não se monta junto com outro bloco
# de devolução. A perna de tarifa da devolução fica como está. Atenção: a forma deste bloco
# vem da documentação do Midaz (o guia do agente), não do código do trilho Pix JD e TED JD. Ela
# precisa ser conferida sobre lançamentos reais antes do uso: o motor carrega e planeja o bloco, e
# nenhum cenário de homologação o executa sobre lançamentos. O USUREMOT lê a mesma marca, no
# mesmo lugar: a perna que o bloco tira do 09 também deixa o titular debitado fora dos usuários do
# canal. A prévia lê só consulta que lê uma tabela. Aqui a leitura dos lançamentos é uma
# composição: para ver os lançamentos por mês e por rota, abra a prévia de
# `lancamentos_por_transacao`, que lê a tabela.
queries:
  # A marca que o trilho grava na transação (`metadata.flow` e `metadata.direction`, coleção
  # `transaction` de `midaz_transaction_mongodb`). A coleção não tem organização: o escopo da
  # instituição a marca como compartilhada, e a junção por `transaction_id` = `entity_id` deixa
  # a leitura dentro do trimestre. Esta consulta só devolve o valor cru; o `case` que o lê fica em
  # `pix_jd_do_09`, e só nas linhas do 09.
  - name: marca_da_transacao
    description: O valor cru da marca que o trilho gravou na metadata de cada transação lida.
    dataSource: midaz_transaction_mongodb
    table: transaction
    filters:
      - field: entity_id
        operator: in
        values:
        - query: lancamentos_por_transacao
          column: transaction_id
        - query: uso_por_transacao
          column: transaction_id
    compute:
      - as: transacaoDaMarca
        case: {column: entity_id, when: {"-": {column: entity_id}}, otherwise: {column: entity_id}}
      - as: marcaFluxoCrua
        case:
          column: metadata.flow
          when:
            '-':
              column: metadata.flow
          otherwise:
            column: metadata.flow
      - as: marcaDirecaoCrua
        case:
          column: metadata.direction
          when:
            '-':
              column: metadata.direction
          otherwise:
            column: metadata.direction
    select: [metadata.flow, metadata.direction]
  # ---------------------------------------------------------------- razão
  # Só a transação aprovada que não desfaz outra nem foi desfeita. Junta o valor cru do canal. A
  # junção o deixa vazio na transação sem documento: o preenchimento e o agrupamento ficam na
  # consulta de baixo. A marca que o trilho gravou entra junto com o canal, pela mesma chave da
  # transação: a junção a deixa vazia na transação sem documento ou sem a chave, e
  # `lancamentos` a preenche.
  - name: lancamentos_com_canal
    description: Os lançamentos do trimestre por transação, com o valor cru do canal e da marca.
    from: lancamentos_por_transacao
    join:
      - query: canal_da_transacao
        match: {transaction_id: transacaoDoCanal}
      - query: marca_da_transacao
        match: {transaction_id: transacaoDaMarca}
  # Preenche a marca de toda linha, como o canal: o valor que o bloco conhece fica, e a marca vazia
  # ou que ele não conhece vira `semMarca`; o produto 09 com `semMarca` recusa mais abaixo.
  # Preenche o canal de toda linha e agrupa por ele, nunca pelo cru: o valor que a instituição
  # lista fica, e o canal vazio ou que ela não lista vira `semCanal`. Troque os valores pelos
  # mesmos do `case` do código (a lista é a mesma). O `case` do código recusa `semCanal` depois
  # do filtro de produto.
  - name: lancamentos
    description: Os lançamentos do trimestre, somados por rota, com o canal da metadata preenchido.
    from: lancamentos_com_canal
    compute:
      - as: canalBruto
        case:
          column: canalCru
          when:
            "app": {column: canalCru}
            "internet": {column: canalCru}
          otherwise: {constant: semCanal}
      - as: marcaFluxo
        case:
          column: marcaFluxoCrua
          when:
            CASH_OUT: {constant: CASH_OUT}
            P2P: {constant: P2P}
            REFUND: {constant: REFUND}
            MED: {constant: MED}
          otherwise: {constant: semMarca}
      - as: marcaDirecao
        case:
          column: marcaDirecaoCrua
          when:
            IN: {constant: IN}
            OUT: {constant: OUT}
          otherwise: {constant: semMarca}
    aggregate:
      groupBy: [mes, rotaTransacao, route_id, canalBruto, marcaFluxo, marcaDirecao, type, direction]
      measures:
        - {as: transacoes, fn: sum, of: transacoes}
        - {as: linhas, fn: sum, of: linhas}
        - {as: valor, fn: sum, of: valor}
  # Preenche o canal de toda linha e agrupa por ele, nunca pelo cru: o valor que a instituição
  # lista fica, e o canal vazio ou que ela não lista vira `semCanal`. Troque os valores pelos
  # mesmos do `case` do código (a lista é a mesma). O `case` do código recusa `semCanal` depois
  # do filtro de produto. O `case` do código fica em `uso_por_mes`. Uma linha por transação:
  # `marca_da_transacao` lê a marca de cada uma e `uso_com_rota` a junta.
  - name: uso_lido
    description: Os créditos do trimestre com a conta da perna de origem da mesma transação, por
      rota, transação e mês.
    from: uso_com_canal
    compute:
      - as: canalBruto
        case:
          column: canalCru
          when:
            "app": {column: canalCru}
            "internet": {column: canalCru}
          otherwise: {constant: semCanal}
    aggregate:
      groupBy: [contaCliente, rotaTransacao, canalBruto, transaction_id, mes]
      measures:
        - {as: transacoes, fn: sum, of: transacoes}
  # Junta a rota (o produto) e a marca crua do trilho à linha de cada transação. A junção deixa
  # a marca vazia na transação sem documento ou sem a chave; `uso_marcado` a preenche, e nenhum
  # agrupamento a lê.
  - name: uso_com_rota
    from: uso_lido
    join:
      - query: rotas_classificadas
        match: {rotaTransacao: entity_id}
      - query: marca_da_transacao
        match: {transaction_id: transacaoDaMarca}
  # Preenche a marca de toda linha, como `lancamentos_marcados`, e calcula o produto da rota. A
  # cadeia de baixo lê a marca só nas linhas do produto 09.
  - name: uso_marcado
    description: Os créditos do trimestre por transação, com a marca preenchida e o produto da
      rota.
    from: uso_com_rota
    compute:
      - as: marcaFluxo
        case:
          column: marcaFluxoCrua
          when:
            CASH_OUT: {constant: CASH_OUT}
            P2P: {constant: P2P}
            REFUND: {constant: REFUND}
            MED: {constant: MED}
          otherwise: {constant: semMarca}
      - as: marcaDirecao
        case:
          column: marcaDirecaoCrua
          when:
            IN: {constant: IN}
            OUT: {constant: OUT}
          otherwise: {constant: semMarca}
      - as: produto
        case:
          column: metadata.cadoc6209Produto
          when:
            "01": {constant: "01"}
            "02": {constant: "02"}
            "03": {constant: "03"}
            "04": {constant: "04"}
            "06": {constant: "06"}
            "09": {constant: "09"}
            "10": {constant: "10"}
            fora: {constant: fora}
          otherwise: refuse
  # Copia a marca só nas linhas do produto 09. As outras linhas levam `naoPix`, com a marca que
  # tiverem: a tarifa, o TED e o empréstimo não têm marca, e o Pix recebido tem outra. O `case`
  # recusa o produto que não lista. `produtoDaPerna` guarda o produto de antes: a composição de
  # baixo calcula `produto` de novo e o motor não deixa um cálculo ler a coluna que ele mesmo
  # devolve.
  - name: pix_jd_do_09
    description: As duas marcas do trilho, lidas só nas linhas do produto 09.
    from: partes_por_produto
    compute:
      - as: fluxoDo09
        case:
          column: produto
          when:
            "01": {constant: naoPix}
            "02": {constant: naoPix}
            "03": {constant: naoPix}
            "04": {constant: naoPix}
            "06": {constant: naoPix}
            "10": {constant: naoPix}
            fora: {constant: naoPix}
            "09": {column: marcaFluxo}
          otherwise: refuse
      - as: direcaoDo09
        case:
          column: produto
          when:
            "01": {constant: naoPix}
            "02": {constant: naoPix}
            "03": {constant: naoPix}
            "04": {constant: naoPix}
            "06": {constant: naoPix}
            "10": {constant: naoPix}
            fora: {constant: naoPix}
            "09": {column: marcaDirecao}
          otherwise: refuse
      - as: produtoDaPerna
        case: {column: produto, when: {"-": {column: produto}}, otherwise: {column: produto}}
  # Junta as duas marcas numa só. `CASH_OUT` e `P2P` são o Pix enviado; `REFUND` e `MED` são
  # devolução, e a direção diz de que lado: `OUT` é a que a instituição enviou. Valor que o
  # bloco não lista recusa.
  - name: pix_jd_marca
    description: A marca única do Pix JD, a partir do fluxo e da direção.
    from: pix_jd_do_09
    compute:
      - as: marcaJd
        case:
          column: fluxoDo09
          when:
            naoPix: {constant: naoPix}
            CASH_OUT: {constant: envio}
            P2P: {constant: envio}
            REFUND: {column: direcaoDo09}
            MED: {column: direcaoDo09}
          otherwise: refuse
  # Pix JD, valor `fora`: a devolução que a instituição envia (`OUT`) fica fora do 09. O `P2P`
  # conta como Pix enviado: é a leitura que fazemos da documentação. Devolução com direção
  # `IN` no 09 recusa a geração: a documentação a dá como recebida, e uma linha assim no 09 é
  # um fato que a instituição precisa ver.
  - name: pix_jd_classificado
    description: O produto de cada linha, com a devolução do trilho fora do 09.
    from: pix_jd_marca
    compute:
      - as: produto
        case:
          column: marcaJd
          when:
            naoPix: {column: produtoDaPerna}
            envio: {column: produtoDaPerna}
            OUT: {constant: fora}
          otherwise: refuse
  # A etiqueta da devolução da TED, lida só nas linhas do produto 03, a partir do fluxo que o
  # bloco já leu. A linha do 03 de uma transação sem a marca é a TED comum e passa; nenhuma
  # linha recusa aqui.
  - name: pix_ted_jd_do_03
    description: A etiqueta da devolução da TED, lida só nas linhas do produto 03.
    from: pix_jd_classificado
    compute:
      - as: marcaDo03
        case:
          column: produto
          when:
            "03": {column: marcaFluxo}
          otherwise: {constant: naoTed}
      - as: produtoDoPix
        case: {column: produto, when: {"-": {column: produto}}, otherwise: {column: produto}}
  # Tira a devolução do 03: a linha com `REFUND` leva `fora`, e toda outra linha fica com o
  # produto de antes.
  - name: pix_ted_jd_classificado
    description: O produto de cada linha, com a devolução da TED fora do 03.
    from: pix_ted_jd_do_03
    compute:
      - as: produto
        case:
          column: marcaDo03
          when:
            REFUND: {constant: fora}
          otherwise: {column: produtoDoPix}
  - name: operacoes_por_perna
    from: pix_ted_jd_classificado
    compute:
      # No produto 03, cada crédito é uma transação (nota 2 da TEC, M p.19; analogia nossa).
      - as: quantidadeDoProduto
        case:
          column: produto
          when:
            '03':
              column: linhasDaPerna
          otherwise:
            column: transacoesDoProduto
  # A mesma cadeia no USUREMOT: a perna lida como o 09 a lê tem o mesmo produto aqui. Copia a marca
  # só nas linhas do produto 09. As outras linhas levam `naoPix`, com a marca que tiverem: a
  # tarifa, o TED e o empréstimo não têm marca, e o Pix recebido tem outra. O `case` recusa o
  # produto que não lista. `produtoDaPerna` guarda o produto de antes: a composição de baixo
  # calcula `produto` de novo e o motor não deixa um cálculo ler a coluna que ele mesmo devolve.
  - name: uso_pix_jd_do_09
    description: As duas marcas do trilho, lidas só nas linhas do produto 09.
    from: uso_marcado
    compute:
      - as: fluxoDo09
        case:
          column: produto
          when:
            "01": {constant: naoPix}
            "02": {constant: naoPix}
            "03": {constant: naoPix}
            "04": {constant: naoPix}
            "06": {constant: naoPix}
            "10": {constant: naoPix}
            fora: {constant: naoPix}
            "09": {column: marcaFluxo}
          otherwise: refuse
      - as: direcaoDo09
        case:
          column: produto
          when:
            "01": {constant: naoPix}
            "02": {constant: naoPix}
            "03": {constant: naoPix}
            "04": {constant: naoPix}
            "06": {constant: naoPix}
            "10": {constant: naoPix}
            fora: {constant: naoPix}
            "09": {column: marcaDirecao}
          otherwise: refuse
      - as: produtoDaPerna
        case: {column: produto, when: {"-": {column: produto}}, otherwise: {column: produto}}
  # A mesma cadeia no USUREMOT: a perna lida como o 09 a lê tem o mesmo produto aqui. Junta as duas
  # marcas numa só. `CASH_OUT` e `P2P` são o Pix enviado; `REFUND` e `MED` são devolução, e a
  # direção diz de que lado: `OUT` é a que a instituição enviou. Valor que o bloco não lista
  # recusa.
  - name: uso_pix_jd_marca
    description: A marca única do Pix JD, a partir do fluxo e da direção.
    from: uso_pix_jd_do_09
    compute:
      - as: marcaJd
        case:
          column: fluxoDo09
          when:
            naoPix: {constant: naoPix}
            CASH_OUT: {constant: envio}
            P2P: {constant: envio}
            REFUND: {column: direcaoDo09}
            MED: {column: direcaoDo09}
          otherwise: refuse
  # A mesma cadeia no USUREMOT: a perna lida como o 09 a lê tem o mesmo produto aqui. Pix JD, valor
  # `fora`: a devolução que a instituição envia (`OUT`) fica fora do 09. O `P2P` conta como Pix
  # enviado: é a leitura que fazemos da documentação. Devolução com direção `IN` no 09 recusa
  # a geração: a documentação a dá como recebida, e uma linha assim no 09 é um fato que a
  # instituição precisa ver.
  - name: uso_pix_jd_classificado
    description: O produto de cada linha, com a devolução do trilho fora do 09.
    from: uso_pix_jd_marca
    compute:
      - as: produto
        case:
          column: marcaJd
          when:
            naoPix: {column: produtoDaPerna}
            envio: {column: produtoDaPerna}
            OUT: {constant: fora}
          otherwise: refuse
  # A mesma cadeia no USUREMOT: a perna lida como o 09 a lê tem o mesmo produto aqui. A etiqueta da
  # devolução da TED, lida só nas linhas do produto 03, a partir do fluxo que o bloco já leu. A
  # linha do 03 de uma transação sem a marca é a TED comum e passa; nenhuma linha recusa aqui.
  - name: uso_pix_ted_jd_do_03
    description: A etiqueta da devolução da TED, lida só nas linhas do produto 03.
    from: uso_pix_jd_classificado
    compute:
      - as: marcaDo03
        case:
          column: produto
          when:
            "03": {column: marcaFluxo}
          otherwise: {constant: naoTed}
      - as: produtoDoPix
        case: {column: produto, when: {"-": {column: produto}}, otherwise: {column: produto}}
  # A mesma cadeia no USUREMOT: a perna lida como o 09 a lê tem o mesmo produto aqui. Tira a
  # devolução do 03: a linha com `REFUND` leva `fora`, e toda outra linha fica com o produto de
  # antes.
  - name: uso_pix_ted_jd_classificado
    description: O produto de cada linha, com a devolução da TED fora do 03.
    from: uso_pix_ted_jd_do_03
    compute:
      - as: produto
        case:
          column: marcaDo03
          when:
            REFUND: {constant: fora}
          otherwise: {column: produtoDoPix}
  # O produto já vem da cadeia acima, com a marca do trilho: a transação de produto `fora`
  # (tarifa, Pix recebido, a devolução que o bloco tira do 09) não faz usuário.
  - name: uso_por_mes
    from: uso_pix_ted_jd_classificado
    compute:
      - as: canal
        case:
          column: canalBruto
          when:
            "app": {constant: "01"}
            "internet": {constant: "03"}
          otherwise: refuse
    filters:
      - {field: produto, operator: nin, values: [fora]}
    aggregate:
      groupBy: [contaCliente, canal, mes]
      measures:
        - {as: transacoesDoMes, fn: sum, of: transacoes}
```

**Bloco `devolucao-pix-revert-conta`.**

```yaml
# bloco devolucao-pix-revert-conta
# Devolução de Pix enviada pela instituição, valor `conta`, na forma (3): a devolução é
# uma reversão do Midaz de um Pix recebido, e conta no 09. O valor `fora` é a própria
# referência: a reversão e a transação desfeita saem do 09, e este bloco não é preciso.
# Este bloco lê as reversões das rotas de transação do Pix recebido (a lista de ids que a
# instituição escreve) e as soma ao 09 pela abertura do total corrente. O valor é o da perna
# de crédito de papel `principal`: a reversão devolve também a tarifa do Pix recebido, e essa
# perna fica fora. O canal da devolução é declarado: a reversão leva o `sub_type` do Pix
# recebido, e o canal do Pix recebido não é o da devolução. Troque `ESCREVA-O-CANAL` pelo
# código do canal (01 a 08, 99) em `devolucoes_pix_por_mes` e em `uso_revertidas_por_mes`. A
# lista de lacunas não mostra o valor, e a geração o recusa só no trimestre que tem uma
# reversão. O titular que a reversão debita é usuário do canal. Nenhum trilho de Pix da
# Lerian grava a devolução desse jeito: o bloco serve a um trilho que a grava. O TED não é
# Pix: as devoluções dele não entram nesta opção. Este bloco parte do bloco `canal-coluna`
# (monte os dois, o canal primeiro). O motor carrega e planeja este bloco; nenhum cenário de
# homologação o executa sobre lançamentos.
queries:
  # Só as rotas de operação que uma perna do trimestre usa: uma rota sem uso não precisa de
  # chave.
  - name: pernas_classificadas
    description: O papel de cada rota de operação que uma perna do trimestre usa.
    dataSource: midaz_transaction_mongodb
    table: operationroute
    select: [entity_id, metadata.cadoc6209Papel]
    filters:
      - field: entity_id
        operator: in
        values:
        - query: lancamentos
          column: route_id
        - query: lancamentos_de_tarifa
          column: route_id
        - query: devolucoes_pix_revertidas
          column: route_id
  # A devolução de Pix pela reversão do Midaz. Troque os ids de `rotaTransacao` pelos das rotas
  # de TRANSAÇÃO do Pix recebido da instituição (a coluna que a junção da transação traz,
  # nunca o `route_id` da operação). O filtro supõe que a reversão leva a rota da transação
  # que ela desfaz. Lê as pernas de crédito de cada reversão por rota de operação: a reversão
  # inverte toda perna do Pix recebido, a de tarifa inclusive, e a consulta de baixo fica só com a
  # perna `principal`. Sem a anti-junção: uma reversão não é desfeita por outra. O canal não
  # se lê aqui: o `sub_type` da reversão é o do Pix recebido.
  - name: devolucoes_pix_revertidas
    description: As pernas de crédito das reversões do Midaz das transações de Pix recebido, por
      mês e rota.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns: {situacao: status, estornaDe: parent_transaction_id, rotaTransacao: route_id}
        type: inner
    derive:
      - {as: mes, from: created_at, apply: month}
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: balance_affected, operator: eq, values: [true]}
      - {field: asset_code, operator: eq, values: [BRL]}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: situacao, operator: eq, values: [APPROVED]}
      - field: type
        operator: nin
        values:
        - ON_HOLD
        - RELEASE
        - BLOCK
        - UNBLOCK
        - FEE_SETTLEMENT
        - FEE_REFUND
      - {field: route_id, operator: notNull}
      - {field: estornaDe, operator: notNull}
      - field: rotaTransacao
        operator: in
        values:
        - 00000000-0000-4000-8000-00000000c001
        - 00000000-0000-4000-8000-00000000c002
      - {field: direction, operator: eq, values: [credit]}
    aggregate:
      groupBy: [mes, route_id]
      measures:
        - {as: transacoes, fn: countDistinct, of: transaction_id}
        - {as: valor, fn: sum, of: amount}
  # Junta o papel da rota de operação de cada perna. Uma rota sem a chave `cadoc6209Papel` recusa
  # em `papel_da_perna`, como em toda perna do trimestre.
  - name: devolucoes_pix_com_papel
    description: As pernas de crédito das reversões lidas, com o papel da rota de operação.
    from: devolucoes_pix_revertidas
    join:
      - query: papel_da_perna
        match: {route_id: rotaOperacao}
  # Só a perna `principal` conta no 09: a de retenção, a de tarifa e a de papel `fora` saem no
  # filtro. O canal é o que a instituição declara: troque `ESCREVA-O-CANAL` pelo código do canal
  # (01 a 08, 99), nos dois lugares em que ele aparece neste bloco. A lista de lacunas não o
  # mostra. Enquanto o valor é `ESCREVA-O-CANAL`, a geração recusa só no trimestre que tem uma
  # reversão, porque ele não é um código do canal; sem reversão ela gera com o valor de
  # fábrica. O total corrente abre com o 08 do trimestre (a abertura é a única união do motor),
  # e o mês fica por último no `groupBy`.
  - name: devolucoes_pix_por_mes
    description: As reversões por mês, só da perna principal, com o 08 do trimestre na abertura.
    from: devolucoes_pix_com_papel
    compute:
      - as: produto
        case:
          column: papel
          when:
            principal: {constant: "09"}
            retencao: {constant: fora}
            tarifa: {constant: fora}
            fora: {constant: fora}
          otherwise: refuse
      - as: canal
        case:
          column: papel
          when:
            '-':
              constant: ESCREVA-O-CANAL
          otherwise:
            constant: ESCREVA-O-CANAL
    filters:
      - {field: produto, operator: nin, values: [fora]}
    aggregate:
      groupBy: [canal, produto, mes]
      measures:
        - {as: quantidadeDoMes, fn: sum, of: transacoes}
        - {as: valorDoMes, fn: sum, of: valor}
      running:
        - as: quantidadeAcumulada
          of: quantidadeDoMes
          along: mes
          span:
            parameter: dataBase
            of: semester
          opening:
            query: liberacoes_trimestre
            match:
              canal: canal
              produto: produto
            column: quantidade
        - as: valorAcumulado
          of: valorDoMes
          along: mes
          span:
            parameter: dataBase
            of: semester
          opening:
            query: liberacoes_trimestre
            match:
              canal: canal
              produto: produto
            column: valor
  # O 08 e o 09 das reversões do trimestre, numa consulta só: é ela que abre
  # `operacoes_com_liberacoes`.
  - name: aberturas_do_trimestre
    description: A abertura do total corrente, com o 08 das liberações e o 09 das reversões do
      trimestre.
    from: devolucoes_pix_por_mes
    filters:
      - {field: mes, operator: eq, values: [{parameter: dataBase}]}
    aggregate:
      groupBy: [canal, produto]
      measures:
        - {as: quantidade, fn: sum, of: quantidadeAcumulada}
        - {as: valor, fn: sum, of: valorAcumulado}
  # As operações por mês, com o 08 do trimestre na abertura: o total do trimestre abre com as
  # liberações. O canal vai no `groupBy` (o mês fica por último: o total corrente anda pelo
  # mês) e no `match` da abertura. O console mostra uma consulta com `running` só para leitura:
  # grave este bloco pela API do mapeamento, nunca pelo editor. A abertura vem de
  # `aberturas_do_trimestre`: o 08 das liberações e o 09 das reversões do Midaz.
  - name: operacoes_com_liberacoes
    from: operacoes_por_mes
    aggregate:
      groupBy: [canal, produto, mes]
      measures:
        - {as: quantidadeDoMes, fn: sum, of: quantidade}
        - {as: valorDoMes, fn: sum, of: valor}
      running:
        - as: quantidadeAcumulada
          of: quantidadeDoMes
          along: mes
          span:
            parameter: dataBase
            of: semester
          opening:
            query: aberturas_do_trimestre
            match:
              canal: canal
              produto: produto
            column: quantidade
        - as: valorAcumulado
          of: valorDoMes
          along: mes
          span:
            parameter: dataBase
            of: semester
          opening:
            query: aberturas_do_trimestre
            match:
              canal: canal
              produto: produto
            column: valor
  # O titular que a reversão debita (a perna de origem da reversão) é usuário do canal, porque a
  # devolução conta no 09. Mesma leitura de `uso_lido`, só das reversões das mesmas rotas, sem a
  # anti-junção e sem o canal da transação (é o do Pix recebido).
  - name: uso_revertidas
    description: Os créditos das reversões do trimestre com a conta da perna de origem, por mês.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns: {situacao: status, estornaDe: parent_transaction_id, rotaTransacao: route_id}
        type: inner
      - table: operation
        match: {transaction_id: transaction_id}
        columns: {contaCliente: account_id, tipoOrigem: type, ladoOrigem: direction}
        type: inner
    derive:
      - {as: mes, from: created_at, apply: month}
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: balance_affected, operator: eq, values: [true]}
      - {field: asset_code, operator: eq, values: [BRL]}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: situacao, operator: eq, values: [APPROVED]}
      - {field: estornaDe, operator: notNull}
      - field: rotaTransacao
        operator: in
        values:
        - 00000000-0000-4000-8000-00000000c001
        - 00000000-0000-4000-8000-00000000c002
      - field: route_id
        operator: nin
        values:
        - query: rotas_sem_papel_principal
          column: entity_id
      - field: id
        operator: nin
        values:
        - query: pernas_comuns_em_rota_de_ponte
          column: id
        - query: pernas_externas_fora_de_grupo_em_rota_de_ponte
          column: id
      - {field: type, operator: eq, values: [CREDIT]}
      - {field: tipoOrigem, operator: eq, values: [DEBIT]}
      - {field: ladoOrigem, operator: eq, values: [debit]}
    aggregate:
      groupBy: [contaCliente, mes]
      measures:
        - {as: transacoes, fn: countDistinct, of: transaction_id}
  # As contas por mês, com o canal declarado e as liberações do trimestre na abertura, como
  # `uso_com_liberacoes`.
  - name: uso_revertidas_por_mes
    description: As contas debitadas por reversão, por mês, com as liberações do trimestre na
      abertura.
    from: uso_revertidas
    compute:
      - as: canal
        case:
          column: contaCliente
          when:
            '-':
              constant: ESCREVA-O-CANAL
          otherwise:
            constant: ESCREVA-O-CANAL
    aggregate:
      groupBy: [contaCliente, canal, mes]
      measures:
        - {as: transacoesNoMes, fn: sum, of: transacoes}
      running:
        - as: transacoesAcumuladas
          of: transacoesNoMes
          along: mes
          span:
            parameter: dataBase
            of: semester
          opening:
            query: uso_de_liberacoes
            match:
              contaCliente: account_id
              canal: canal
            column: transacoes
  # As contas das reversões e das liberações do trimestre numa consulta só: é ela que abre
  # `uso_com_liberacoes`.
  - name: aberturas_de_uso
    description: A abertura do uso por conta, com as liberações e as reversões do trimestre.
    from: uso_revertidas_por_mes
    filters:
      - {field: mes, operator: eq, values: [{parameter: dataBase}]}
    aggregate:
      groupBy: [contaCliente, canal]
      measures:
        - {as: transacoes, fn: sum, of: transacoesAcumuladas}
  # As contas por mês, com as liberações do trimestre na abertura, como a 09 e o 08.
  - name: uso_com_liberacoes
    from: uso_por_mes
    aggregate:
      groupBy: [contaCliente, canal, mes]
      measures:
        - {as: transacoesNoMes, fn: sum, of: transacoesDoMes}
      running:
        - as: transacoesAcumuladas
          of: transacoesNoMes
          along: mes
          span:
            parameter: dataBase
            of: semester
          opening:
            query: aberturas_de_uso
            match:
              contaCliente: contaCliente
              canal: canal
            column: transacoes
  # Só as contas que operaram. O valor `tipoConta` é por TIPO de conta (um `case` sobre
  # `account.type`), nunca por conta: a instituição lista aqui cada tipo do seu razão, como
  # `cliente` ou `fora`. Até lá a geração recusa e nomeia esta consulta e a coluna `type`, sem
  # escrever o valor; a prévia de `tipos_de_conta` mostra os tipos. O Lender cria as contas de
  # natureza crédito com o tipo `deposit`. Se elas dividem o tipo `deposit` com as contas de
  # cliente, a instituição lista `deposit` como `cliente`, e uma conta do Lender que uma perna
  # contada alcança passa a ser lida como conta de cliente: sem titular, a geração recusa; com
  # titular, ela é contada. As prévias de `tipos_de_conta` e de `contas_sem_titular` mostram essas
  # contas.
  - name: contas_ativas
    description: A conta de quem operou; o tipo separa conta de cliente de conta da instituição.
      Tipo não listado recusa.
    dataSource: midaz_onboarding
    table: account
    filters:
      - field: id
        operator: in
        values:
        - query: uso_lido
          column: contaCliente
        - query: uso_revertidas
          column: contaCliente
        - query: liberacoes_lidas
          column: account_id
    compute:
      - as: tipoConta
        case:
          column: type
          when:
            external: {constant: fora}
          otherwise: refuse
    # Sem type: ele colidiria com o tipo do titular, que a consulta titular traz.
    select: [id, holder_id]
```

### O canal remoto dos usuários

O `usuarios.canalRemoto` sai do canal: `01` vira `mobile`, `03` vira `internet`, e os outros (`02`,
`04` a `08` e `99`) viram `fora`. O 08 em `fora` é leitura nossa (veja "O canal dos usuários
(USUREMOT)", em "Canal"): quem aprova pode declarar o usuário do BaaS em `usuariosDeclarados`, com
`origem`. Um valor fora dessa lista recusa a geração. Os blocos do canal já trazem essa
ligação. Os cotitulares seguem a regra do Banco Central de "Contagens que o manual do Banco
Central define".

### As recusas do canal

- Um valor cru que o `case` do canal não lista recusa a geração (RPT-0285). A mensagem nomeia a
  consulta e a coluna, não o valor.
- Uma transação de produto sem canal recusa do mesmo jeito (RPT-0285), nas três formas. Antes de
  todo agrupamento, o canal vazio ou não listado vira `semCanal`, e o `case` do canal, depois do
  filtro de produto, recusa `semCanal`. A transação que o filtro de produto tira, como a tarifa e
  o Pix recebido, não tem canal e gera: sem o preenchimento, uma só transação sem canal pararia
  a geração inteira, porque o motor recusa chave de grupo vazia (RPT-0143).
- A forma por rota com rotas por fluxo não recusa, e por isso está errada: ela põe todo Pix no
  mesmo canal.

## Conglomerado

A líder entrega pelo conglomerado. O documento é um só, com a líder como instituição.

- `participantes` tem as instituições autorizadas a funcionar pelo Banco Central que
  participam do conglomerado, a líder primeiro (M p.6, nota 2). A geração recusa quando a líder
  não está na lista. Outra empresa do grupo, como uma holding ou uma empresa não financeira, não
  entra em `participantes` e não ganha cópia das consultas.
- Fora de conglomerado, declare `participantes` vazio (M p.6, nota 1): o CONGLOME leva só o
  cabeçalho, com `00000000`. A geração recusa a lista com só a própria instituição.
- Só a líder envia (M p.25, item 4). As outras instituições do conglomerado não assinam nem
  enviam o 6209. O operador do STA é representante da líder (item 5).
- Para cada instituição listada em `participantes` que não é a líder, escreva **cópias das
  consultas** com o filtro `organization_id` da empresa, ligadas à consulta da
  líder por `also`. O Reporter avisa quando a cópia não tem esse filtro ou quando o filtro é o
  da líder. Sem o filtro, a consulta traz a organização da líder de novo e os números saem
  **dobrados**.
- O OPEINTRA das outras instituições se declara em `intrabancariasDeclaradas`.
- O TRANSOPA e o USUREMOT das outras instituições se declaram só onde nenhuma fonte adicional os
  lê. Os textos de pendência do mapeamento dizem o mesmo.
- `cartoes` e `caixasEletronicos` levam os cartões e os caixas de todas as instituições
  listadas em `participantes`, somados por chave (M p.9 e p.11; FAQ 6.3.1).
- Toda linha de outra instituição nomeia a instituição em `origem`.
- **Conferência de quem aprova.** Cada participante que não é a líder tem uma cópia das
  consultas ou linhas declaradas com `origem`. Cada cópia tem a empresa em `participantes`. A
  geração não confere isto: sem a conferência, os arquivos somam uma empresa que o CONGLOME
  não lista, ou o CONGLOME lista uma que os arquivos não leem.

### A cópia de cada empresa

Os blocos `conglomerado` escrevem essas cópias. A cópia segue a forma do canal que a líder
escolheu, e por isso o manual imprime um bloco por forma:

| A líder usa | Bloco da cópia |
|---|---|
| nenhum bloco de canal ainda | `conglomerado` |
| a coluna da transação (`canal-coluna`) | `conglomerado-canal-coluna` |
| a metadata da transação (`canal-metadado`) | `conglomerado-canal-metadado` |
| a rota da transação (`canal-rota`) | `conglomerado-canal-rota` |
| a coluna e o misto do Lender (`canal-coluna` e `canal-lender`) | `conglomerado-canal-lender` |

Grave o bloco da forma da líder uma vez por empresa, depois do bloco do canal. O bloco
`conglomerado` não leva canal: a cópia dele deixa `canal`, `acessoAtm` e `canalRemoto`, que o
contrato exige, sem mapeamento, e o mapeamento da cópia não se aprova até você os escrever. Os
quatro blocos com canal já ligam essas três colunas ao `also`. Neles, o `acessoAtm` sai da
consulta da cópia, linha a linha: no canal 06 a cópia leva o código de acesso da instituição
(o valor de fábrica `ESCREVA-O-ACESSO-ATM`, que você troca), e fora dele leva 04. Os valores
crus do canal e os códigos que eles levam, em cada `case` da cópia, são os do exemplo da forma:
escreva os da empresa. A única outra entrada da empresa é o `organization_id` dela. O sufixo
`_b` dos nomes muda de empresa para empresa (`_c` na segunda, e assim por diante); repetir um
sufixo de uma cópia que já está no mapeamento é erro. Os blocos abaixo usam uma organização
de exemplo. Eles se diferenciam nas consultas que leem o canal ou agrupam por ele (as leituras dos
lançamentos e das liberações, `uso_*`, `operacoes_*`, `usuarios_*`, `cotitulares_por_canal`, e
as próprias de cada forma), nas que filtram pela leitura por transação (`pernas_classificadas`
e `contas_ativas`, que trocam a leitura de onde filtram) e nos três campos do `also`. Cada forma
muda só algumas delas: compare o bloco com o bloco `conglomerado`. As outras consultas são as
mesmas.

**A líder com opção do Pix ou com `canal-do-03`.** Os blocos impressos cobrem só a forma do
canal. Se a líder também grava um bloco de devolução de Pix (`devolucao-pix-lerian`,
`devolucao-pix-jd`, `devolucao-pix-btg-fora`, `devolucao-pix-btg-conta` ou
`devolucao-pix-revert-conta`), um bloco do Pix na forma do metadado
(`devolucao-pix-lerian-metadado`, `devolucao-pix-jd-metadado`,
`devolucao-pix-btg-fora-metadado` ou `devolucao-pix-btg-conta-metadado`),
`devolucao-ted-jd`, `devolucao-ted-jd-metadado`, `devolucao-pix-ted-jd`,
`devolucao-pix-ted-jd-metadado` ou `canal-do-03`, nenhum bloco impresso serve de cópia
certa. Cada opção troca consultas que a cópia lê: a cópia leria só a rota, e a devolução
de Pix dela contaria como 09 e o USUREMOT dela não leria a marca do Pix. Com
`devolucao-pix-revert-conta`, a cópia também não leria as reversões do Pix recebido, que
contam no 09 com o canal declarado. Com `canal-do-03`, o 03 do empréstimo dela sairia no
canal do contrato, e não no código que a líder declara. O Reporter não recusa esse
mapeamento, e o número sai errado sem aviso.

Nesse caso, não use o bloco impresso: escreva a cópia a partir das consultas da própria
líder, uma por consulta, com o sufixo e o `organization_id` da empresa. A implantação da
Lerian gera essa cópia a partir do mapeamento montado da líder, com o comando `python3
tools/bcb6209_blocos.py conglomerado <mapeamento-da-lider.yaml> <organization_id> <sufixo>`.
O comando não vai no pacote deste manual: peça a cópia à implantação. A cópia gerada leva o
canal, as respostas e as constantes que a líder tem, e tem as mesmas consultas que o bloco
impresso daria para uma líder sem opção.

Depois de copiar, revise para a empresa tudo o que a cópia herda da líder: o código de
`acessoAtm` do canal 06 (o da líder, e o dela para a empresa só se o código for o mesmo),
os valores crus do canal em cada `case`, os ids de `rotaTransacao` (são os das rotas da
líder) e toda constante das opções da líder, como o código do canal do 03 de `canal-do-03` e
o canal declarado de `devolucao-pix-revert-conta` (`ESCREVA-O-CANAL`).

**Bloco `conglomerado`.**

```yaml
# bloco conglomerado
# A cópia das consultas da organização 00000000-0000-4000-8000-0000000000b0, para outra
# instituição autorizada do conglomerado, listada em `participantes`. O `also` de `operacoes` e de
# `usuarios` liga a cópia à líder; o OPEINTRA das outras instituições se declara em
# `intrabancariasDeclaradas`. Cada leitura de tabela traz o filtro `organization_id` da empresa,
# menos as tabelas que o escopo da instituição compartilha. Cada empresa a mais leva uma cópia
# como esta, com a organização dela e outro sufixo: são 46 consultas por empresa.
queries:
  # ---------------------------------------------------------------- classificação
  - name: rotas_classificadas_b
    description: O produto, a operação intrabancária e o tipo de empréstimo de cada rota de
      transação.
    dataSource: midaz_transaction_mongodb
    table: transactionroute
    select:
      - entity_id
      - metadata.cadoc6209Produto
      - metadata.cadoc6209Operacao
      - metadata.cadoc6209Emprestimo
  # Só as rotas de operação que uma perna do trimestre usa: uma rota sem uso não precisa de
  # chave.
  - name: pernas_classificadas_b
    description: O papel de cada rota de operação que uma perna do trimestre usa.
    dataSource: midaz_transaction_mongodb
    table: operationroute
    select: [entity_id, metadata.cadoc6209Papel]
    filters:
      - field: entity_id
        operator: in
        values:
        - query: lancamentos_b
          column: route_id
        - query: lancamentos_de_tarifa_b
          column: route_id
  # As rotas de operação que a perna de ponte de um grupo entre ledgers usa. Num ledger que valida
  # rotas, a ponte leva a rota `fora`; o crédito dela é o da parte de origem, e o pagador do grupo
  # conta no USUREMOT como se a ponte não tivesse rota (ledger que não valida rotas). Por isso a
  # lista seguinte não a leva.
  - name: rotas_de_ponte_b
    description: As rotas de operação das pernas de ponte (conta externa de um grupo) do
      trimestre.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns: {grupo: group_id}
        type: inner
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: route_id, operator: notNull}
      - {field: account_alias, operator: eq, values: ["@external/BRL"]}
      - {field: grupo, operator: notNull}
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    aggregate:
      groupBy: [route_id]
      measures:
        - {as: pernas, fn: count, of: id}
  # As rotas de operação cujo papel não é `principal`: o USUREMOT não conta o crédito delas.
  # Uma rota usada sem a chave `cadoc6209Papel` continua recusada em `papel_da_perna_b`; aqui ela
  # não entra na lista. A rota da perna de ponte de um grupo entre ledgers também não entra: o
  # pagador da ponte é usuário nos dois modos do ledger. A exceção é da perna, não da rota: as
  # três consultas seguintes tiram do uso a perna que não é de ponte e usa uma rota de ponte.
  - name: rotas_sem_papel_principal_b
    description: As rotas de operação de papel retenção, tarifa ou fora, cujo crédito não faz
      usuário.
    dataSource: midaz_transaction_mongodb
    table: operationroute
    select: [entity_id, metadata.cadoc6209Papel]
    filters:
      - {field: metadata.cadoc6209Papel, operator: in, values: [retencao, tarifa, fora]}
      - {field: entity_id, operator: nin, values: [{query: rotas_de_ponte_b, column: route_id}]}
  # As rotas de ponte cujo papel não é `principal`: são elas que a lista acima deixou de fora. A
  # perna que não é de ponte e usa uma delas não faz usuário; as duas consultas abaixo as leem
  # por perna. No Midaz, a rota de ponte não leva outro lançamento contábil e um ledger que
  # valida rotas recusa toda outra perna nela: ali as duas consultas abaixo não devolvem linha
  # (esta devolve a rota da ponte, que leva `fora`). Elas ficam para o ledger que não valida rotas,
  # onde outro crédito pode levar o id da rota da ponte.
  - name: rotas_de_ponte_sem_papel_principal_b
    description: As rotas de operação de ponte do trimestre cujo papel é retenção, tarifa ou
      fora.
    dataSource: midaz_transaction_mongodb
    table: operationroute
    select: [entity_id, metadata.cadoc6209Papel]
    filters:
      - {field: metadata.cadoc6209Papel, operator: in, values: [retencao, tarifa, fora]}
      - {field: entity_id, operator: in, values: [{query: rotas_de_ponte_b, column: route_id}]}
  - name: pernas_comuns_em_rota_de_ponte_b
    description: Os créditos do trimestre, de conta que não é a externa, numa rota de ponte de
      papel não principal.
    dataSource: midaz_transaction
    table: operation
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: type, operator: eq, values: [CREDIT]}
      - field: route_id
        operator: in
        values:
        - query: rotas_de_ponte_sem_papel_principal_b
          column: entity_id
      - {field: account_alias, operator: nin, values: ["@external/BRL"]}
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    select: [id]
  - name: pernas_externas_fora_de_grupo_em_rota_de_ponte_b
    description: Os créditos do trimestre da conta externa fora de um grupo, numa rota de ponte de
      papel não principal.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns: {grupo: group_id}
        type: inner
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: type, operator: eq, values: [CREDIT]}
      - field: route_id
        operator: in
        values:
        - query: rotas_de_ponte_sem_papel_principal_b
          column: entity_id
      - {field: account_alias, operator: eq, values: ["@external/BRL"]}
      - {field: grupo, operator: isNull}
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    select: [id]
  # As rotas de transação dos empréstimos (bruto ou liquido). Este filtro só separa as
  # transações de empréstimo: uma rota usada que não tem a chave continua recusada em
  # `partes_da_rota_b`.
  - name: rotas_de_emprestimo_b
    description: As rotas de transação classificadas como empréstimo, bruto ou liquido.
    dataSource: midaz_transaction_mongodb
    table: transactionroute
    select: [entity_id, metadata.cadoc6209Emprestimo]
    filters:
      - {field: metadata.cadoc6209Emprestimo, operator: in, values: [bruto, liquido]}
  # ---------------------------------------------------------------- razão
  # Só a transação aprovada que não desfaz outra nem foi desfeita.
  - name: lancamentos_b
    description: Os lançamentos do trimestre, somados por rota.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns: {situacao: status, estornaDe: parent_transaction_id, rotaTransacao: route_id}
        type: inner
      - table: transaction  # anti-junção: esta transação foi desfeita?
        match: {transaction_id: parent_transaction_id}
        columns: {estornadaPor: parent_transaction_id}  # nunca {estornadaPor: id}: 38 s contra 6 s
    derive:
      - {as: mes, from: created_at, apply: month}
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: balance_affected, operator: eq, values: [true]}
      - {field: asset_code, operator: eq, values: [BRL]}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: situacao, operator: eq, values: [APPROVED]}
      - field: type
        operator: nin
        values:
        - ON_HOLD
        - RELEASE
        - BLOCK
        - UNBLOCK
        - FEE_SETTLEMENT
        - FEE_REFUND
      - {field: route_id, operator: notNull}
      - {field: estornaDe, operator: isNull}
      - {field: estornadaPor, operator: isNull}
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    aggregate:
      groupBy: [mes, rotaTransacao, route_id, type, direction]
      measures:
        - {as: transacoes, fn: countDistinct, of: transaction_id}
        - {as: linhas, fn: count, of: id}
        - {as: valor, fn: sum, of: amount}
  # ------------------------------------------------------- liberações do empréstimo (produto 08)
  # Uma linha por perna de crédito das transações de empréstimo, com os mesmos filtros de
  # `lancamentos_b`. É leitura de tabela para que a lista de contas ativas possa filtrar por
  # `account_id`.
  - name: liberacoes_lidas_b
    description: As pernas de crédito das transações de empréstimo do trimestre, uma linha por
      perna.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns: {situacao: status, estornaDe: parent_transaction_id, rotaTransacao: route_id}
        type: inner
      - table: transaction  # anti-junção: esta transação foi desfeita?
        match: {transaction_id: parent_transaction_id}
        columns: {estornadaPor: parent_transaction_id}
    derive:
      - {as: mes, from: created_at, apply: month}
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: balance_affected, operator: eq, values: [true]}
      - {field: asset_code, operator: eq, values: [BRL]}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: situacao, operator: eq, values: [APPROVED]}
      - field: type
        operator: nin
        values:
        - ON_HOLD
        - RELEASE
        - BLOCK
        - UNBLOCK
        - FEE_SETTLEMENT
        - FEE_REFUND
      - {field: route_id, operator: notNull}
      - {field: estornaDe, operator: isNull}
      - {field: estornadaPor, operator: isNull}
      - {field: type, operator: in, values: [CREDIT, OVERDRAFT]}
      - {field: direction, operator: eq, values: [credit]}
      - field: rotaTransacao
        operator: in
        values:
        - query: rotas_de_emprestimo_b
          column: entity_id
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    select: [id, transaction_id, route_id, account_id, type, mes, amount, rotaTransacao]
  # Guarda: uma transação de empréstimo dentro de um grupo de transações entre ledgers. A
  # liberação entre ledgers não é contada: o filtro só deixa passar a transação aprovada, e o
  # cálculo "liberacaoEntreLedgers" não aceita essa situação. Com uma linha, a geração recusa
  # e a mensagem nomeia esta consulta.
  - name: liberacoes_entre_ledgers_b
    description: As transações de empréstimo do trimestre dentro de um grupo entre ledgers. Com
      uma linha, a geração recusa.
    dataSource: midaz_transaction
    table: transaction
    derive:
      - {as: mes, from: created_at, apply: month}
    compute:
      - as: liberacaoEntreLedgers
        case: {column: status, when: {NOTED: {constant: "0"}}, otherwise: refuse}
    filters:
      - {field: status, operator: eq, values: [APPROVED]}
      - {field: deleted_at, operator: isNull}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: group_id, operator: notNull}
      - {field: route_id, operator: in, values: [{query: rotas_de_emprestimo_b, column: entity_id}]}
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    aggregate:
      groupBy: [mes]
      measures:
        - {as: liberacoesEntreLedgers, fn: count, of: id}
  # Primeiro passo do valor: só as junções, porque uma composição calcula antes de juntar.
  - name: liberacoes_com_papel_b
    from: liberacoes_lidas_b
    join:
      - query: papel_da_perna_b
        match: {route_id: rotaOperacao}
      - query: rotas_de_emprestimo_b
        match: {rotaTransacao: entity_id}
      - query: liberacoes_entre_ledgers_b
        match: {mes: mes}
  # Segundo passo: a retenção não soma na liberação líquida.
  - name: liberacoes_sem_retencao_b
    from: liberacoes_com_papel_b
    compute:
      - as: valorSemRetencao
        case: {column: papel, when: {retencao: {constant: "0"}}, otherwise: {column: amount}}
  # Terceiro passo: o crédito já traz a retenção. Com `bruto`, todo crédito; com `liquido`, sem
  # a retenção.
  - name: liberacoes_b
    from: liberacoes_sem_retencao_b
    compute:
      - as: valorDaLiberacao
        case:
          column: metadata.cadoc6209Emprestimo
          when:
            bruto: {column: amount}
            liquido: {column: valorSemRetencao}
          otherwise: refuse
  # O 08 do trimestre: uma transação conta uma vez, qualquer que seja o número de pernas.
  - name: liberacoes_trimestre_b
    description: As liberações de empréstimo do trimestre, no produto 08.
    from: liberacoes_b
    compute:
      - as: produto
        case:
          column: metadata.cadoc6209Emprestimo
          when: {bruto: {constant: "08"}, liquido: {constant: "08"}}
          otherwise: refuse
    aggregate:
      groupBy: [produto]
      measures:
        - {as: quantidade, fn: countDistinct, of: transaction_id}
        - {as: valor, fn: sum, of: valorDaLiberacao}
  # As pernas de tarifa contam pela data de cada lançamento, com sinal: a cobrança soma, a
  # devolução subtrai (M 6.5.6). Por isso entram também as transações desfeitas e os estornos,
  # e as pernas FEE_SETTLEMENT e FEE_REFUND; não há anti-junção do estorno. Colunas congeladas:
  # `mes`, `route_id`, `type`, `direction`, `linhas` e `valor`. A instituição lê esta consulta na
  # prévia, por isso os nomes não mudam.
  - name: lancamentos_de_tarifa_b
    description: As pernas do trimestre por rota de operação, com os estornos e as dívidas de
      tarifa.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns: {situacao: status}
        type: inner
    derive:
      - {as: mes, from: created_at, apply: month}
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: balance_affected, operator: eq, values: [true]}
      - {field: asset_code, operator: eq, values: [BRL]}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: situacao, operator: eq, values: [APPROVED]}
      - {field: type, operator: nin, values: [ON_HOLD, RELEASE, BLOCK, UNBLOCK, OVERDRAFT]}
      - {field: route_id, operator: notNull}
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    aggregate:
      groupBy: [mes, route_id, type, direction]
      measures:
        - {as: linhas, fn: count, of: id}
        - {as: valor, fn: sum, of: amount}
  # Guarda: um lançamento do trimestre sem rota de operação para a geração. A consulta guarda
  # só as pernas sem rota (fora a conta externa, cuja perna de ponte entre ledgers não tem rota
  # num ledger que não valida rotas; a outra perna da mesma transação é sempre conferida, e a
  # conta externa fora de um grupo é conferida na guarda seguinte). Todo lançamento que ela guarda
  # é da transação aprovada, e o cálculo "semRota" não aceita essa situação: a geração
  # recusa e a mensagem nomeia esta consulta.
  - name: lancamentos_sem_rota_b
    description: Os lançamentos do trimestre sem rota de operação. Com uma linha, a geração
      recusa.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns: {situacao: status}
        type: inner
    derive:
      - {as: mes, from: created_at, apply: month}
    compute:
      - as: semRota
        case: {column: situacao, when: {NOTED: {constant: "0"}}, otherwise: refuse}
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: balance_affected, operator: eq, values: [true]}
      - {field: asset_code, operator: eq, values: [BRL]}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: situacao, operator: eq, values: [APPROVED]}
      - {field: type, operator: nin, values: [ON_HOLD, RELEASE, BLOCK, UNBLOCK, OVERDRAFT]}
      - {field: route_id, operator: isNull}
      - {field: account_alias, operator: nin, values: ["@external/BRL"]}
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    aggregate:
      groupBy: [mes]
      measures:
        - {as: pernasSemRota, fn: count, of: id}
  # Guarda: a perna da conta externa sem rota e fora de um grupo de transações entre ledgers para
  # a geração, do mesmo modo. A perna de ponte de um grupo não recusa: ela só fica sem rota num
  # ledger que não valida rotas. Ela é junta em `partes_da_rota_b`: protege o TRANSOPA (o crédito
  # do Pix enviado), não a tarifa.
  - name: pernas_externas_sem_rota_b
    description: As pernas da conta externa sem rota, fora de um grupo de transações entre
      ledgers. Com uma linha, a geração recusa.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns: {situacao: status, grupo: group_id}
        type: inner
    derive:
      - {as: mes, from: created_at, apply: month}
    compute:
      - as: externaSemRota
        case: {column: situacao, when: {NOTED: {constant: "0"}}, otherwise: refuse}
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: balance_affected, operator: eq, values: [true]}
      - {field: asset_code, operator: eq, values: [BRL]}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: situacao, operator: eq, values: [APPROVED]}
      - {field: type, operator: nin, values: [ON_HOLD, RELEASE, BLOCK, UNBLOCK, OVERDRAFT]}
      - {field: route_id, operator: isNull}
      - {field: account_alias, operator: eq, values: ["@external/BRL"]}
      - {field: grupo, operator: isNull}
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    aggregate:
      groupBy: [mes]
      measures:
        - {as: pernasExternasSemRota, fn: count, of: id}
  # ---------------------------------------------------------------- a tabela de classificação
  - name: papel_da_perna_b
    from: pernas_classificadas_b
    compute:
      - as: rotaOperacao
        case: {column: entity_id, when: {"-": {column: entity_id}}, otherwise: {column: entity_id}}
      - as: papel
        case:
          column: metadata.cadoc6209Papel
          when:
            principal:
              constant: principal
            retencao:
              constant: retencao
            tarifa:
              constant: tarifa
            fora:
              constant: fora
          otherwise: refuse
    aggregate:
      groupBy: [rotaOperacao, papel]
      measures:
        - {as: rotasComPapel, fn: count, of: rotaOperacao}
  - name: lancamentos_classificados_b
    from: lancamentos_b
    join:
      - query: rotas_classificadas_b
        match: {rotaTransacao: entity_id}
      - query: papel_da_perna_b
        match: {route_id: rotaOperacao}
      - query: lancamentos_sem_rota_b
        match: {mes: mes}
  # A guarda da perna externa sem rota entra aqui, no caminho que todo produto do TRANSOPA lê: o
  # crédito da conta externa sem rota é o `principal` de um Pix enviado, e `lancamentos_b`
  # (`route_id` não nulo) o deixaria cair sem aviso. Nenhum `compute` desta composição lê coluna
  # da guarda, e `lancamentos_classificados_b` já junta a outra guarda por `{mes: mes}`: cada
  # composição junta uma só.
  - name: partes_da_rota_b
    from: lancamentos_classificados_b
    join:
      - query: pernas_externas_sem_rota_b
        match: {mes: mes}
    compute:
      - as: produtoDaRota
        case:
          column: metadata.cadoc6209Produto
          when:
            "01": {constant: "01"}
            "02": {constant: "02"}
            "03": {constant: "03"}
            "04": {constant: "04"}
            "06": {constant: "06"}
            "09": {constant: "09"}
            "10": {constant: "10"}
            fora: {constant: fora}
          otherwise: refuse
      - as: operacaoDaRota
        case:
          column: metadata.cadoc6209Operacao
          when:
            "01": {constant: "01"}
            "02": {constant: "02"}
            "03": {constant: "03"}
            "04": {constant: "04"}
            "05": {constant: "05"}
            "06": {constant: "06"}
            "07": {constant: "07"}
            "08": {constant: "08"}
            "10": {constant: "10"}
            fora: {constant: fora}
          otherwise: refuse
      - as: emprestimoDaRota
        case:
          column: metadata.cadoc6209Emprestimo
          when:
            bruto: {constant: bruto}
            liquido: {constant: liquido}
            fora: {constant: fora}
          otherwise: refuse
      - as: seCredito
        case:
          column: direction
          when:
            credit:
              constant: principal
            debit:
              constant: fora
          otherwise: refuse
      # O companheiro OVERDRAFT completa o valor da perna e não é outra transação.
      - as: transacoesDaPerna
        case:
          column: type
          when:
            DEBIT:
              column: transacoes
            CREDIT:
              column: transacoes
            OVERDRAFT:
              constant: '0'
          otherwise: refuse
      - as: linhasDaPerna
        case:
          column: type
          when:
            DEBIT:
              column: linhas
            CREDIT:
              column: linhas
            OVERDRAFT:
              constant: '0'
          otherwise: refuse
  # Guarda: uma perna de tarifa numa transação de empréstimo recusa a geração. O empréstimo
  # não leva tarifa por perna. Lê `lancamentos_b` (sem FEE_SETTLEMENT nem FEE_REFUND). A linha que
  # o filtro deixa passa pelo cálculo, que não lista o papel `tarifa`: a geração recusa e a
  # mensagem nomeia esta consulta.
  - name: tarifas_em_emprestimo_b
    description: As pernas de tarifa em transações de empréstimo do trimestre. Com uma linha, a
      geração recusa.
    from: partes_da_rota_b
    filters:
      - {field: papel, operator: eq, values: [tarifa]}
      - {field: emprestimoDaRota, operator: in, values: [bruto, liquido]}
    compute:
      - as: tarifaEmLiberacao
        case:
          column: papel
          when:
            principal:
              constant: '0'
            retencao:
              constant: '0'
            fora:
              constant: '0'
          otherwise: refuse
    aggregate:
      groupBy: [mes]
      measures:
        - {as: tarifasEmLiberacao, fn: count, of: linhas}
  - name: partes_b
    from: partes_da_rota_b
    join:
      - query: tarifas_em_emprestimo_b
        match: {mes: mes}
    compute:
      - as: parte
        case:
          column: papel
          when:
            principal: {column: seCredito}
            retencao: {constant: fora}
            tarifa: {constant: fora}
            fora: {constant: fora}
          otherwise: refuse
  # ---------------------------------------------------------------- TRANSOPA
  - name: partes_por_produto_b
    from: partes_b
    compute:
      - as: produto
        case:
          column: parte
          when:
            principal:
              column: produtoDaRota
            fora:
              constant: fora
          otherwise: refuse
      - as: transacoesDoProduto
        case:
          column: parte
          when:
            principal:
              column: transacoesDaPerna
            fora:
              column: transacoesDaPerna
          otherwise: refuse
      - as: valorDoProduto
        case:
          column: parte
          when:
            principal:
              column: valor
            fora:
              column: valor
          otherwise: refuse
  - name: operacoes_por_perna_b
    from: partes_por_produto_b
    compute:
      # No produto 03, cada crédito é uma transação (nota 2 da TEC, M p.19; analogia nossa).
      - as: quantidadeDoProduto
        case:
          column: produto
          when:
            '03':
              column: linhasDaPerna
          otherwise:
            column: transacoesDoProduto
  - name: operacoes_por_mes_b
    from: operacoes_por_perna_b
    filters:
      - {field: produto, operator: nin, values: [fora]}
    aggregate:
      groupBy: [produto, mes]
      measures:
        - {as: quantidade, fn: sum, of: quantidadeDoProduto}
        - {as: valor, fn: sum, of: valorDoProduto}
  # As operações por mês, com o 08 do trimestre na abertura: o total do trimestre abre com as
  # liberações.
  - name: operacoes_com_liberacoes_b
    from: operacoes_por_mes_b
    aggregate:
      groupBy: [produto, mes]
      measures:
        - {as: quantidadeDoMes, fn: sum, of: quantidade}
        - {as: valorDoMes, fn: sum, of: valor}
      running:
        - as: quantidadeAcumulada
          of: quantidadeDoMes
          along: mes
          span:
            parameter: dataBase
            of: semester
          opening:
            query: liberacoes_trimestre_b
            match:
              produto: produto
            column: quantidade
        - as: valorAcumulado
          of: valorDoMes
          along: mes
          span:
            parameter: dataBase
            of: semester
          opening:
            query: liberacoes_trimestre_b
            match:
              produto: produto
            column: valor
  - name: operacoes_trimestre_b
    from: operacoes_com_liberacoes_b
    filters:
      - {field: mes, operator: eq, values: [{parameter: dataBase}]}
    aggregate:
      groupBy: [produto]
      measures:
        - {as: quantidade, fn: sum, of: quantidadeAcumulada}
        - {as: valor, fn: sum, of: valorAcumulado}
  # ---------------------------------------------------------------- USUREMOT
  # Quem usou o canal: o pagador de toda transação que conta (a perna de origem, DEBIT, da mesma
  # transação, sem filtro de data nela: o débito de uma operação em duas fases leva a data da
  # reserva) e a conta de cliente creditada pela perna `principal` de uma liberação de
  # empréstimo. A referência não lê o canal: `usuarios.canalRemoto` é lacuna, e o grão da
  # conta é só a conta. A transação conta pelo crédito da perna cuja rota de operação tem o
  # papel `principal`: a transação só de tarifa, a recebida e a de rota `fora` não fazem
  # ninguém usuário (como em `partes_por_produto_b`). O filtro `route_id nin
  # rotas_sem_papel_principal` exclui a perna de papel `retencao`, `tarifa` ou `fora` e mantém a
  # perna sem rota de operação: numa transferência entre ledgers, o crédito da parte de origem
  # é o da ponte, que não tem rota de operação num ledger que não valida rotas. As guardas de
  # `lancamentos_sem_rota_b` e de `pernas_externas_sem_rota_b` já recusam toda perna sem rota que
  # não seja a ponte de um grupo. O filtro `id nin` tira a perna que não é de ponte e usa a rota
  # de uma ponte de papel não principal. Num ledger que valida rotas ele não tira linha (o Midaz
  # recusa essa perna); fica para o ledger que não valida rotas. O papel não entra no `groupBy`: o
  # motor recusa agrupar por coluna que falta em alguma linha, e a ponte não tem rota.
  - name: uso_lido_b
    description: Os créditos do trimestre com a conta da perna de origem da mesma transação, por
      rota e mês.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns: {situacao: status, estornaDe: parent_transaction_id, rotaTransacao: route_id}
        type: inner
      - table: transaction  # anti-junção: esta transação foi desfeita?
        match: {transaction_id: parent_transaction_id}
        columns: {estornadaPor: parent_transaction_id}
      - table: operation
        match: {transaction_id: transaction_id}
        columns: {contaCliente: account_id, tipoOrigem: type, ladoOrigem: direction}
        type: inner
    derive:
      - {as: mes, from: created_at, apply: month}
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: balance_affected, operator: eq, values: [true]}
      - {field: asset_code, operator: eq, values: [BRL]}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: situacao, operator: eq, values: [APPROVED]}
      - {field: estornaDe, operator: isNull}
      - {field: estornadaPor, operator: isNull}
      - field: route_id
        operator: nin
        values:
        - query: rotas_sem_papel_principal_b
          column: entity_id
      - field: id
        operator: nin
        values:
        - query: pernas_comuns_em_rota_de_ponte_b
          column: id
        - query: pernas_externas_fora_de_grupo_em_rota_de_ponte_b
          column: id
      - {field: type, operator: eq, values: [CREDIT]}
      - {field: tipoOrigem, operator: eq, values: [DEBIT]}
      - {field: ladoOrigem, operator: eq, values: [debit]}
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    aggregate:
      groupBy: [contaCliente, rotaTransacao, mes]
      measures:
        - {as: transacoes, fn: countDistinct, of: transaction_id}
  # Primeiro passo: só a junção da rota, porque uma composição calcula antes de juntar.
  - name: uso_com_rota_b
    from: uso_lido_b
    join:
      - query: rotas_classificadas_b
        match: {rotaTransacao: entity_id}
  # Segundo passo: o produto da rota. A transação de produto `fora` (tarifa, Pix recebido) não
  # faz usuário.
  - name: uso_por_mes_b
    from: uso_com_rota_b
    compute:
      - as: produto
        case:
          column: metadata.cadoc6209Produto
          when:
            "01": {constant: "01"}
            "02": {constant: "02"}
            "03": {constant: "03"}
            "04": {constant: "04"}
            "06": {constant: "06"}
            "09": {constant: "09"}
            "10": {constant: "10"}
            fora: {constant: fora}
          otherwise: refuse
    filters:
      - {field: produto, operator: nin, values: [fora]}
    aggregate:
      groupBy: [contaCliente, mes]
      measures:
        - {as: transacoesDoMes, fn: sum, of: transacoes}
  # A liberação de empréstimo: a conta de cliente creditada pela perna `principal`. A liberação
  # do Lender não credita conta de cliente e não faz usuário.
  - name: uso_de_liberacoes_b
    description: As contas de cliente creditadas pela perna principal das liberações do trimestre.
    from: liberacoes_b
    filters:
      - {field: papel, operator: eq, values: [principal]}
    aggregate:
      groupBy: [account_id]
      measures:
        - {as: transacoes, fn: countDistinct, of: transaction_id}
  # As contas por mês, com as liberações do trimestre na abertura, como a 09 e o 08.
  - name: uso_com_liberacoes_b
    from: uso_por_mes_b
    aggregate:
      groupBy: [contaCliente, mes]
      measures:
        - {as: transacoesNoMes, fn: sum, of: transacoesDoMes}
      running:
        - as: transacoesAcumuladas
          of: transacoesNoMes
          along: mes
          span:
            parameter: dataBase
            of: semester
          opening:
            query: uso_de_liberacoes_b
            match:
              contaCliente: account_id
            column: transacoes
  - name: uso_por_conta_b
    description: As contas que operaram no trimestre, uma linha por conta.
    from: uso_com_liberacoes_b
    filters:
      - {field: mes, operator: eq, values: [{parameter: dataBase}]}
    aggregate:
      groupBy: [contaCliente]
      measures:
        - {as: transacoes, fn: sum, of: transacoesAcumuladas}
  # Só as contas que operaram. O valor `tipoConta` é por TIPO de conta (um `case` sobre
  # `account.type`), nunca por conta: a instituição lista aqui cada tipo do seu razão, como
  # `cliente` ou `fora`. Até lá a geração recusa e nomeia esta consulta e a coluna `type`, sem
  # escrever o valor; a prévia de `tipos_de_conta` mostra os tipos. O Lender cria as contas de
  # natureza crédito com o tipo `deposit`. Se elas dividem o tipo `deposit` com as contas de
  # cliente, a instituição lista `deposit` como `cliente`, e uma conta do Lender que uma perna
  # contada alcança passa a ser lida como conta de cliente: sem titular, a geração recusa; com
  # titular, ela é contada. As prévias de `tipos_de_conta` e de `contas_sem_titular` mostram essas
  # contas.
  - name: contas_ativas_b
    description: A conta de quem operou; o tipo separa conta de cliente de conta da instituição.
      Tipo não listado recusa.
    dataSource: midaz_onboarding
    table: account
    filters:
      - field: id
        operator: in
        values:
        - query: uso_lido_b
          column: contaCliente
        - query: liberacoes_lidas_b
          column: account_id
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    compute:
      - as: tipoConta
        case:
          column: type
          when:
            external: {constant: fora}
          otherwise: refuse
    # Sem type: ele colidiria com o tipo do titular, que a consulta titular traz.
    select: [id, holder_id]
  - name: titular_b
    description: O titular de cada conta que operou, pelo cadastro do CRM.
    dataSource: plugin_crm
    table: holders
    filters:
      - {field: _id, operator: in, values: [{query: contas_ativas_b, column: holder_id}]}
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    select: [_id, type]
  # A conta sem holder_id e o titular fora do CRM chegam com type vazio: `pessoa` recusa.
  - name: uso_com_conta_b
    from: uso_por_conta_b
    join:
      - query: contas_ativas_b
        match: {contaCliente: id}
  - name: uso_com_titular_b
    from: uso_com_conta_b
    join:
      - query: titular_b
        match: {holder_id: _id}
  - name: usuarios_titulares_b
    from: uso_com_titular_b
    compute:
      - as: pessoa
        case:
          column: type
          when:
            NATURAL_PERSON: {constant: PF}
            LEGAL_PERSON: {constant: PJ}
          otherwise: refuse
    filters:
      - {field: tipoConta, operator: eq, values: [cliente]}
    aggregate:
      groupBy: [pessoa]
      measures:
        - {as: quantidade, fn: count, of: contaCliente}
  # Conta conjunta: cada PRIMARY_HOLDER com vínculo no trimestre, menos o próprio titular, conta
  # uma vez por conta. Só diagnóstico e teto dos cotitulares declarados; não soma ao campo.
  - name: titulares_conjuntos_b
    description: Os titulares principais das contas conjuntas cujo vínculo começou até o fim do
      trimestre.
    dataSource: plugin_crm
    table: aliases
    expand: related_parties
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: type, operator: eq, values: [NATURAL_PERSON]}
      - {field: related_parties.role, operator: eq, values: [PRIMARY_HOLDER]}
      - field: related_parties.start_date
        operator: lt
        civilDate: true
        values:
        - parameter: dataBase
          at: end
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    select:
      - account_id
      - document
      - related_parties._id
      - related_parties.document
      - related_parties.role
  - name: vinculos_encerrados_b
    description: Os vínculos de cotitular encerrados antes do início do trimestre.
    dataSource: plugin_crm
    table: aliases
    expand: related_parties
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: related_parties.role, operator: eq, values: [PRIMARY_HOLDER]}
      - field: related_parties.end_date
        operator: lt
        civilDate: true
        values:
        - parameter: dataBase
          at: start
          of: quarter
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    select: [related_parties._id, related_parties.role]
  - name: vinculo_encerrado_antes_b
    from: vinculos_encerrados_b
    compute:
      - as: vinculo
        case:
          column: related_parties.role
          when:
            PRIMARY_HOLDER:
              column: related_parties._id
          otherwise:
            column: related_parties._id
    aggregate:
      groupBy: [vinculo]
      measures:
        - {as: encerrado, fn: count, of: vinculo}
  - name: vinculos_do_trimestre_b
    from: titulares_conjuntos_b
    join:
      - query: vinculo_encerrado_antes_b
        match: {related_parties._id: vinculo}
  - name: cotitular_por_conta_b
    from: vinculos_do_trimestre_b
    compute:
      - as: contaConjunta
        case:
          column: related_parties.role
          when:
            PRIMARY_HOLDER:
              column: account_id
          otherwise:
            column: account_id
      - as: pessoaDoVinculo
        case:
          column: related_parties.role
          when:
            PRIMARY_HOLDER:
              column: related_parties.document
          otherwise:
            column: related_parties.document
    filters:
      - {field: encerrado, operator: isNull}
      - {field: related_parties.document, operator: nin, values: [{column: document}]}
    aggregate:
      groupBy: [contaConjunta, pessoaDoVinculo]
      measures:
        - {as: vinculos, fn: count, of: contaConjunta}
  # Sem canal, o cotitular é sempre de pessoa física: a chave constante `PF` casa com `pessoa`.
  - name: cotitulares_por_canal_b
    from: cotitular_por_conta_b
    compute:
      - as: pessoaConjunta
        case: {column: contaConjunta, when: {"-": {constant: PF}}, otherwise: {constant: PF}}
    join:
      - query: uso_por_conta_b
        match: {contaConjunta: contaCliente}
        type: inner
    aggregate:
      groupBy: [pessoaConjunta]
      measures:
        - {as: cotitulares, fn: count, of: pessoaDoVinculo}
  - name: usuarios_trimestre_b
    description: Os usuários do canal por tipo de pessoa, com o teto dos cotitulares do cadastro.
    from: usuarios_titulares_b
    join:
      - query: cotitulares_por_canal_b
        match: {pessoa: pessoaConjunta}

datasets:
  operacoes:
    also:
      - from: {query: operacoes_trimestre_b}
        fields:
          produto: {from: query, column: produto}
          quantidade: {from: query, column: quantidade}
          valor: {from: query, column: valor}
  usuarios:
    also:
      - from: {query: usuarios_trimestre_b}
        fields:
          pessoa: {from: query, column: pessoa}
          quantidade: {from: query, column: quantidade}
          cotitulares: {from: query, column: cotitulares}
```

**Bloco `conglomerado-canal-coluna` (a líder usa a coluna da transação).**

```yaml
# bloco conglomerado-canal-coluna
# Esta cópia segue a forma do canal da líder (canal-coluna): as consultas do canal da cópia e o
# `also` com `canal`, `acessoAtm` e `canalRemoto`. O `acessoAtm` sai da consulta da cópia, como o
# da líder: no canal 06 a cópia leva o código de acesso da instituição (o valor de fábrica,
# que a geração recusa, e que você troca), e fora dele 04. Os valores crus do canal, e os
# códigos que eles levam, são os do exemplo da forma: escreva os da empresa. A cópia das
# consultas da organização 00000000-0000-4000-8000-0000000000b0, para outra instituição
# autorizada do conglomerado, listada em `participantes`. O `also` de `operacoes` e de `usuarios`
# liga a cópia à líder; o OPEINTRA das outras instituições se declara em
# `intrabancariasDeclaradas`. Cada leitura de tabela traz o filtro `organization_id` da empresa,
# menos as tabelas que o escopo da instituição compartilha. Cada empresa a mais leva uma cópia
# como esta, com a organização dela e outro sufixo: são 47 consultas por empresa.
queries:
  # ---------------------------------------------------------------- classificação
  - name: rotas_classificadas_b
    description: O produto, a operação intrabancária e o tipo de empréstimo de cada rota de
      transação.
    dataSource: midaz_transaction_mongodb
    table: transactionroute
    select:
      - entity_id
      - metadata.cadoc6209Produto
      - metadata.cadoc6209Operacao
      - metadata.cadoc6209Emprestimo
  # Só as rotas de operação que uma perna do trimestre usa: uma rota sem uso não precisa de
  # chave.
  - name: pernas_classificadas_b
    description: O papel de cada rota de operação que uma perna do trimestre usa.
    dataSource: midaz_transaction_mongodb
    table: operationroute
    select: [entity_id, metadata.cadoc6209Papel]
    filters:
      - field: entity_id
        operator: in
        values:
        - query: lancamentos_b
          column: route_id
        - query: lancamentos_de_tarifa_b
          column: route_id
  # As rotas de operação que a perna de ponte de um grupo entre ledgers usa. Num ledger que valida
  # rotas, a ponte leva a rota `fora`; o crédito dela é o da parte de origem, e o pagador do grupo
  # conta no USUREMOT como se a ponte não tivesse rota (ledger que não valida rotas). Por isso a
  # lista seguinte não a leva.
  - name: rotas_de_ponte_b
    description: As rotas de operação das pernas de ponte (conta externa de um grupo) do
      trimestre.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns: {grupo: group_id}
        type: inner
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: route_id, operator: notNull}
      - {field: account_alias, operator: eq, values: ["@external/BRL"]}
      - {field: grupo, operator: notNull}
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    aggregate:
      groupBy: [route_id]
      measures:
        - {as: pernas, fn: count, of: id}
  # As rotas de operação cujo papel não é `principal`: o USUREMOT não conta o crédito delas.
  # Uma rota usada sem a chave `cadoc6209Papel` continua recusada em `papel_da_perna_b`; aqui ela
  # não entra na lista. A rota da perna de ponte de um grupo entre ledgers também não entra: o
  # pagador da ponte é usuário nos dois modos do ledger. A exceção é da perna, não da rota: as
  # três consultas seguintes tiram do uso a perna que não é de ponte e usa uma rota de ponte.
  - name: rotas_sem_papel_principal_b
    description: As rotas de operação de papel retenção, tarifa ou fora, cujo crédito não faz
      usuário.
    dataSource: midaz_transaction_mongodb
    table: operationroute
    select: [entity_id, metadata.cadoc6209Papel]
    filters:
      - {field: metadata.cadoc6209Papel, operator: in, values: [retencao, tarifa, fora]}
      - {field: entity_id, operator: nin, values: [{query: rotas_de_ponte_b, column: route_id}]}
  # As rotas de ponte cujo papel não é `principal`: são elas que a lista acima deixou de fora. A
  # perna que não é de ponte e usa uma delas não faz usuário; as duas consultas abaixo as leem
  # por perna. No Midaz, a rota de ponte não leva outro lançamento contábil e um ledger que
  # valida rotas recusa toda outra perna nela: ali as duas consultas abaixo não devolvem linha
  # (esta devolve a rota da ponte, que leva `fora`). Elas ficam para o ledger que não valida rotas,
  # onde outro crédito pode levar o id da rota da ponte.
  - name: rotas_de_ponte_sem_papel_principal_b
    description: As rotas de operação de ponte do trimestre cujo papel é retenção, tarifa ou
      fora.
    dataSource: midaz_transaction_mongodb
    table: operationroute
    select: [entity_id, metadata.cadoc6209Papel]
    filters:
      - {field: metadata.cadoc6209Papel, operator: in, values: [retencao, tarifa, fora]}
      - {field: entity_id, operator: in, values: [{query: rotas_de_ponte_b, column: route_id}]}
  - name: pernas_comuns_em_rota_de_ponte_b
    description: Os créditos do trimestre, de conta que não é a externa, numa rota de ponte de
      papel não principal.
    dataSource: midaz_transaction
    table: operation
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: type, operator: eq, values: [CREDIT]}
      - field: route_id
        operator: in
        values:
        - query: rotas_de_ponte_sem_papel_principal_b
          column: entity_id
      - {field: account_alias, operator: nin, values: ["@external/BRL"]}
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    select: [id]
  - name: pernas_externas_fora_de_grupo_em_rota_de_ponte_b
    description: Os créditos do trimestre da conta externa fora de um grupo, numa rota de ponte de
      papel não principal.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns: {grupo: group_id}
        type: inner
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: type, operator: eq, values: [CREDIT]}
      - field: route_id
        operator: in
        values:
        - query: rotas_de_ponte_sem_papel_principal_b
          column: entity_id
      - {field: account_alias, operator: eq, values: ["@external/BRL"]}
      - {field: grupo, operator: isNull}
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    select: [id]
  # As rotas de transação dos empréstimos (bruto ou liquido). Este filtro só separa as
  # transações de empréstimo: uma rota usada que não tem a chave continua recusada em
  # `partes_da_rota_b`.
  - name: rotas_de_emprestimo_b
    description: As rotas de transação classificadas como empréstimo, bruto ou liquido.
    dataSource: midaz_transaction_mongodb
    table: transactionroute
    select: [entity_id, metadata.cadoc6209Emprestimo]
    filters:
      - {field: metadata.cadoc6209Emprestimo, operator: in, values: [bruto, liquido]}
  # ---------------------------------------------------------------- razão
  # Só a transação aprovada que não desfaz outra nem foi desfeita. O valor cru do canal está em
  # `transaction.sub_type` (minúscula). Se a instituição o grava em `transaction.scheme`
  # (maiúscula), troque `sub_type` por `scheme` aqui, em `liberacoes_lidas_b` e em `uso_lido_b` (as
  # três leituras leem a coluna) e escreva os valores em maiúscula no `case` de `lancamentos_b`,
  # de `uso_lido_b`, de `operacoes_por_mes_b`, de `liberacoes_trimestre_b`, de `uso_por_mes_b` e de
  # `uso_de_liberacoes_b`. O razão leva o canal preenchido, sem código: a tarifa e o Pix recebido
  # não têm canal e precisam gerar.
  - name: lancamentos_b
    description: Os lançamentos do trimestre, somados por rota.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns:
          situacao: status
          estornaDe: parent_transaction_id
          rotaTransacao: route_id
          canalCru: sub_type
        type: inner
      - table: transaction  # anti-junção: esta transação foi desfeita?
        match: {transaction_id: parent_transaction_id}
        columns: {estornadaPor: parent_transaction_id}  # nunca {estornadaPor: id}: 38 s contra 6 s
    derive:
      - {as: mes, from: created_at, apply: month}
      # Preenche o canal antes do agrupamento: `sub_type` e `scheme` podem ser nulos, e o
      # agrupamento do motor recusa chave de grupo vazia. O valor que a instituição lista fica, e
      # o vazio ou o não listado vira `semCanal`. Escreva aqui os mesmos valores do `case` do
      # código: ele recusa `semCanal`, só nas linhas de produto; a tarifa e o Pix recebido geram
      # sem canal. Esta leitura não mapeia código nenhum.
    compute:
      - as: canalBruto
        case:
          column: canalCru
          when:
            "app": {column: canalCru}
            "internet": {column: canalCru}
          otherwise: {constant: semCanal}
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: balance_affected, operator: eq, values: [true]}
      - {field: asset_code, operator: eq, values: [BRL]}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: situacao, operator: eq, values: [APPROVED]}
      - field: type
        operator: nin
        values:
        - ON_HOLD
        - RELEASE
        - BLOCK
        - UNBLOCK
        - FEE_SETTLEMENT
        - FEE_REFUND
      - {field: route_id, operator: notNull}
      - {field: estornaDe, operator: isNull}
      - {field: estornadaPor, operator: isNull}
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    aggregate:
      groupBy: [mes, rotaTransacao, route_id, canalBruto, type, direction]
      measures:
        - {as: transacoes, fn: countDistinct, of: transaction_id}
        - {as: linhas, fn: count, of: id}
        - {as: valor, fn: sum, of: amount}
  # ------------------------------------------------------- liberações do empréstimo (produto 08)
  # Uma linha por perna de crédito das transações de empréstimo, com os mesmos filtros de
  # `lancamentos_b`. É leitura de tabela para que a lista de contas ativas possa filtrar por
  # `account_id`.
  - name: liberacoes_lidas_b
    description: As pernas de crédito das transações de empréstimo do trimestre, uma linha por
      perna.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns:
          situacao: status
          estornaDe: parent_transaction_id
          rotaTransacao: route_id
          canalBruto: sub_type
        type: inner
      - table: transaction  # anti-junção: esta transação foi desfeita?
        match: {transaction_id: parent_transaction_id}
        columns: {estornadaPor: parent_transaction_id}
    derive:
      - {as: mes, from: created_at, apply: month}
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: balance_affected, operator: eq, values: [true]}
      - {field: asset_code, operator: eq, values: [BRL]}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: situacao, operator: eq, values: [APPROVED]}
      - field: type
        operator: nin
        values:
        - ON_HOLD
        - RELEASE
        - BLOCK
        - UNBLOCK
        - FEE_SETTLEMENT
        - FEE_REFUND
      - {field: route_id, operator: notNull}
      - {field: estornaDe, operator: isNull}
      - {field: estornadaPor, operator: isNull}
      - {field: type, operator: in, values: [CREDIT, OVERDRAFT]}
      - {field: direction, operator: eq, values: [credit]}
      - field: rotaTransacao
        operator: in
        values:
        - query: rotas_de_emprestimo_b
          column: entity_id
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    select: [id, transaction_id, route_id, account_id, type, mes, amount, rotaTransacao, canalBruto]
  # Guarda: uma transação de empréstimo dentro de um grupo de transações entre ledgers. A
  # liberação entre ledgers não é contada: o filtro só deixa passar a transação aprovada, e o
  # cálculo "liberacaoEntreLedgers" não aceita essa situação. Com uma linha, a geração recusa
  # e a mensagem nomeia esta consulta.
  - name: liberacoes_entre_ledgers_b
    description: As transações de empréstimo do trimestre dentro de um grupo entre ledgers. Com
      uma linha, a geração recusa.
    dataSource: midaz_transaction
    table: transaction
    derive:
      - {as: mes, from: created_at, apply: month}
    compute:
      - as: liberacaoEntreLedgers
        case: {column: status, when: {NOTED: {constant: "0"}}, otherwise: refuse}
    filters:
      - {field: status, operator: eq, values: [APPROVED]}
      - {field: deleted_at, operator: isNull}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: group_id, operator: notNull}
      - {field: route_id, operator: in, values: [{query: rotas_de_emprestimo_b, column: entity_id}]}
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    aggregate:
      groupBy: [mes]
      measures:
        - {as: liberacoesEntreLedgers, fn: count, of: id}
  # Primeiro passo do valor: só as junções, porque uma composição calcula antes de juntar.
  - name: liberacoes_com_papel_b
    from: liberacoes_lidas_b
    join:
      - query: papel_da_perna_b
        match: {route_id: rotaOperacao}
      - query: rotas_de_emprestimo_b
        match: {rotaTransacao: entity_id}
      - query: liberacoes_entre_ledgers_b
        match: {mes: mes}
  # Segundo passo: a retenção não soma na liberação líquida.
  - name: liberacoes_sem_retencao_b
    from: liberacoes_com_papel_b
    compute:
      - as: valorSemRetencao
        case: {column: papel, when: {retencao: {constant: "0"}}, otherwise: {column: amount}}
  # Terceiro passo: o crédito já traz a retenção. Com `bruto`, todo crédito; com `liquido`, sem
  # a retenção.
  - name: liberacoes_b
    from: liberacoes_sem_retencao_b
    compute:
      - as: valorDaLiberacao
        case:
          column: metadata.cadoc6209Emprestimo
          when:
            bruto: {column: amount}
            liquido: {column: valorSemRetencao}
          otherwise: refuse
  # O 08 do trimestre: uma transação conta uma vez, qualquer que seja o número de pernas.
  - name: liberacoes_trimestre_b
    description: As liberações de empréstimo do trimestre, no produto 08.
    from: liberacoes_b
    compute:
      - as: produto
        case:
          column: metadata.cadoc6209Emprestimo
          when: {bruto: {constant: "08"}, liquido: {constant: "08"}}
          otherwise: refuse
      - as: canal
        case:
          column: canalBruto
          when:
            "app": {constant: "01"}
            "internet": {constant: "03"}
          otherwise: refuse
    aggregate:
      groupBy: [canal, produto]
      measures:
        - {as: quantidade, fn: countDistinct, of: transaction_id}
        - {as: valor, fn: sum, of: valorDaLiberacao}
  # As pernas de tarifa contam pela data de cada lançamento, com sinal: a cobrança soma, a
  # devolução subtrai (M 6.5.6). Por isso entram também as transações desfeitas e os estornos,
  # e as pernas FEE_SETTLEMENT e FEE_REFUND; não há anti-junção do estorno. Colunas congeladas:
  # `mes`, `route_id`, `type`, `direction`, `linhas` e `valor`. A instituição lê esta consulta na
  # prévia, por isso os nomes não mudam.
  - name: lancamentos_de_tarifa_b
    description: As pernas do trimestre por rota de operação, com os estornos e as dívidas de
      tarifa.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns: {situacao: status}
        type: inner
    derive:
      - {as: mes, from: created_at, apply: month}
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: balance_affected, operator: eq, values: [true]}
      - {field: asset_code, operator: eq, values: [BRL]}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: situacao, operator: eq, values: [APPROVED]}
      - {field: type, operator: nin, values: [ON_HOLD, RELEASE, BLOCK, UNBLOCK, OVERDRAFT]}
      - {field: route_id, operator: notNull}
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    aggregate:
      groupBy: [mes, route_id, type, direction]
      measures:
        - {as: linhas, fn: count, of: id}
        - {as: valor, fn: sum, of: amount}
  # Guarda: um lançamento do trimestre sem rota de operação para a geração. A consulta guarda
  # só as pernas sem rota (fora a conta externa, cuja perna de ponte entre ledgers não tem rota
  # num ledger que não valida rotas; a outra perna da mesma transação é sempre conferida, e a
  # conta externa fora de um grupo é conferida na guarda seguinte). Todo lançamento que ela guarda
  # é da transação aprovada, e o cálculo "semRota" não aceita essa situação: a geração
  # recusa e a mensagem nomeia esta consulta.
  - name: lancamentos_sem_rota_b
    description: Os lançamentos do trimestre sem rota de operação. Com uma linha, a geração
      recusa.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns: {situacao: status}
        type: inner
    derive:
      - {as: mes, from: created_at, apply: month}
    compute:
      - as: semRota
        case: {column: situacao, when: {NOTED: {constant: "0"}}, otherwise: refuse}
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: balance_affected, operator: eq, values: [true]}
      - {field: asset_code, operator: eq, values: [BRL]}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: situacao, operator: eq, values: [APPROVED]}
      - {field: type, operator: nin, values: [ON_HOLD, RELEASE, BLOCK, UNBLOCK, OVERDRAFT]}
      - {field: route_id, operator: isNull}
      - {field: account_alias, operator: nin, values: ["@external/BRL"]}
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    aggregate:
      groupBy: [mes]
      measures:
        - {as: pernasSemRota, fn: count, of: id}
  # Guarda: a perna da conta externa sem rota e fora de um grupo de transações entre ledgers para
  # a geração, do mesmo modo. A perna de ponte de um grupo não recusa: ela só fica sem rota num
  # ledger que não valida rotas. Ela é junta em `partes_da_rota_b`: protege o TRANSOPA (o crédito
  # do Pix enviado), não a tarifa.
  - name: pernas_externas_sem_rota_b
    description: As pernas da conta externa sem rota, fora de um grupo de transações entre
      ledgers. Com uma linha, a geração recusa.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns: {situacao: status, grupo: group_id}
        type: inner
    derive:
      - {as: mes, from: created_at, apply: month}
    compute:
      - as: externaSemRota
        case: {column: situacao, when: {NOTED: {constant: "0"}}, otherwise: refuse}
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: balance_affected, operator: eq, values: [true]}
      - {field: asset_code, operator: eq, values: [BRL]}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: situacao, operator: eq, values: [APPROVED]}
      - {field: type, operator: nin, values: [ON_HOLD, RELEASE, BLOCK, UNBLOCK, OVERDRAFT]}
      - {field: route_id, operator: isNull}
      - {field: account_alias, operator: eq, values: ["@external/BRL"]}
      - {field: grupo, operator: isNull}
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    aggregate:
      groupBy: [mes]
      measures:
        - {as: pernasExternasSemRota, fn: count, of: id}
  # ---------------------------------------------------------------- a tabela de classificação
  - name: papel_da_perna_b
    from: pernas_classificadas_b
    compute:
      - as: rotaOperacao
        case: {column: entity_id, when: {"-": {column: entity_id}}, otherwise: {column: entity_id}}
      - as: papel
        case:
          column: metadata.cadoc6209Papel
          when:
            principal:
              constant: principal
            retencao:
              constant: retencao
            tarifa:
              constant: tarifa
            fora:
              constant: fora
          otherwise: refuse
    aggregate:
      groupBy: [rotaOperacao, papel]
      measures:
        - {as: rotasComPapel, fn: count, of: rotaOperacao}
  - name: lancamentos_classificados_b
    from: lancamentos_b
    join:
      - query: rotas_classificadas_b
        match: {rotaTransacao: entity_id}
      - query: papel_da_perna_b
        match: {route_id: rotaOperacao}
      - query: lancamentos_sem_rota_b
        match: {mes: mes}
  # A guarda da perna externa sem rota entra aqui, no caminho que todo produto do TRANSOPA lê: o
  # crédito da conta externa sem rota é o `principal` de um Pix enviado, e `lancamentos_b`
  # (`route_id` não nulo) o deixaria cair sem aviso. Nenhum `compute` desta composição lê coluna
  # da guarda, e `lancamentos_classificados_b` já junta a outra guarda por `{mes: mes}`: cada
  # composição junta uma só.
  - name: partes_da_rota_b
    from: lancamentos_classificados_b
    join:
      - query: pernas_externas_sem_rota_b
        match: {mes: mes}
    compute:
      - as: produtoDaRota
        case:
          column: metadata.cadoc6209Produto
          when:
            "01": {constant: "01"}
            "02": {constant: "02"}
            "03": {constant: "03"}
            "04": {constant: "04"}
            "06": {constant: "06"}
            "09": {constant: "09"}
            "10": {constant: "10"}
            fora: {constant: fora}
          otherwise: refuse
      - as: operacaoDaRota
        case:
          column: metadata.cadoc6209Operacao
          when:
            "01": {constant: "01"}
            "02": {constant: "02"}
            "03": {constant: "03"}
            "04": {constant: "04"}
            "05": {constant: "05"}
            "06": {constant: "06"}
            "07": {constant: "07"}
            "08": {constant: "08"}
            "10": {constant: "10"}
            fora: {constant: fora}
          otherwise: refuse
      - as: emprestimoDaRota
        case:
          column: metadata.cadoc6209Emprestimo
          when:
            bruto: {constant: bruto}
            liquido: {constant: liquido}
            fora: {constant: fora}
          otherwise: refuse
      - as: seCredito
        case:
          column: direction
          when:
            credit:
              constant: principal
            debit:
              constant: fora
          otherwise: refuse
      # O companheiro OVERDRAFT completa o valor da perna e não é outra transação.
      - as: transacoesDaPerna
        case:
          column: type
          when:
            DEBIT:
              column: transacoes
            CREDIT:
              column: transacoes
            OVERDRAFT:
              constant: '0'
          otherwise: refuse
      - as: linhasDaPerna
        case:
          column: type
          when:
            DEBIT:
              column: linhas
            CREDIT:
              column: linhas
            OVERDRAFT:
              constant: '0'
          otherwise: refuse
  # Guarda: uma perna de tarifa numa transação de empréstimo recusa a geração. O empréstimo
  # não leva tarifa por perna. Lê `lancamentos_b` (sem FEE_SETTLEMENT nem FEE_REFUND). A linha que
  # o filtro deixa passa pelo cálculo, que não lista o papel `tarifa`: a geração recusa e a
  # mensagem nomeia esta consulta.
  - name: tarifas_em_emprestimo_b
    description: As pernas de tarifa em transações de empréstimo do trimestre. Com uma linha, a
      geração recusa.
    from: partes_da_rota_b
    filters:
      - {field: papel, operator: eq, values: [tarifa]}
      - {field: emprestimoDaRota, operator: in, values: [bruto, liquido]}
    compute:
      - as: tarifaEmLiberacao
        case:
          column: papel
          when:
            principal:
              constant: '0'
            retencao:
              constant: '0'
            fora:
              constant: '0'
          otherwise: refuse
    aggregate:
      groupBy: [mes]
      measures:
        - {as: tarifasEmLiberacao, fn: count, of: linhas}
  - name: partes_b
    from: partes_da_rota_b
    join:
      - query: tarifas_em_emprestimo_b
        match: {mes: mes}
    compute:
      - as: parte
        case:
          column: papel
          when:
            principal: {column: seCredito}
            retencao: {constant: fora}
            tarifa: {constant: fora}
            fora: {constant: fora}
          otherwise: refuse
  # ---------------------------------------------------------------- TRANSOPA
  - name: partes_por_produto_b
    from: partes_b
    compute:
      - as: produto
        case:
          column: parte
          when:
            principal:
              column: produtoDaRota
            fora:
              constant: fora
          otherwise: refuse
      - as: transacoesDoProduto
        case:
          column: parte
          when:
            principal:
              column: transacoesDaPerna
            fora:
              column: transacoesDaPerna
          otherwise: refuse
      - as: valorDoProduto
        case:
          column: parte
          when:
            principal:
              column: valor
            fora:
              column: valor
          otherwise: refuse
  - name: operacoes_por_perna_b
    from: partes_por_produto_b
    compute:
      # No produto 03, cada crédito é uma transação (nota 2 da TEC, M p.19; analogia nossa).
      - as: quantidadeDoProduto
        case:
          column: produto
          when:
            '03':
              column: linhasDaPerna
          otherwise:
            column: transacoesDoProduto
  - name: operacoes_por_mes_b
    from: operacoes_por_perna_b
      # Troque os valores da instituição pelos códigos do canal (01 a 08, 99). O `case` age só
      # nas linhas que o filtro de produto mantém. Valor que ele não lista para a geração e a
      # mensagem nomeia esta consulta e a coluna `canalBruto`.
    compute:
      - as: canal
        case:
          column: canalBruto
          when:
            "app": {constant: "01"}
            "internet": {constant: "03"}
          otherwise: refuse
    filters:
      - {field: produto, operator: nin, values: [fora]}
    aggregate:
      groupBy: [canal, produto, mes]
      measures:
        - {as: quantidade, fn: sum, of: quantidadeDoProduto}
        - {as: valor, fn: sum, of: valorDoProduto}
  # As operações por mês, com o 08 do trimestre na abertura: o total do trimestre abre com as
  # liberações. O canal vai no `groupBy` (o mês fica por último: o total corrente anda pelo
  # mês) e no `match` da abertura. O console mostra uma consulta com `running` só para leitura:
  # grave este bloco pela API do mapeamento, nunca pelo editor.
  - name: operacoes_com_liberacoes_b
    from: operacoes_por_mes_b
    aggregate:
      groupBy: [canal, produto, mes]
      measures:
        - {as: quantidadeDoMes, fn: sum, of: quantidade}
        - {as: valorDoMes, fn: sum, of: valor}
      running:
        - as: quantidadeAcumulada
          of: quantidadeDoMes
          along: mes
          span:
            parameter: dataBase
            of: semester
          opening:
            query: liberacoes_trimestre_b
            match:
              canal: canal
              produto: produto
            column: quantidade
        - as: valorAcumulado
          of: valorDoMes
          along: mes
          span:
            parameter: dataBase
            of: semester
          opening:
            query: liberacoes_trimestre_b
            match:
              canal: canal
              produto: produto
            column: valor
  - name: operacoes_trimestre_b
    from: operacoes_com_liberacoes_b
    # O acesso ATM sai do canal de cada linha (M p.19): o canal 06 leva o código de acesso da
    # instituição, e todo outro canal leva 04. Troque `ESCREVA-O-ACESSO-ATM` pelo código da
    # instituição (01, 02 ou 03), uma vez só: um código para o canal 06 inteiro é leitura
    # nossa. A operação que a base lê no canal 06 já sai com esse código, e o declarado em
    # `operacoesDeclaradas` se soma a ela: declare lá só o que a base não lê, ou conta duas
    # vezes. Separar dois tipos que a base lê (01 e 03) é lacuna declarada: um `nin` na consulta
    # que lê o canal tira também as linhas das intrabancárias e, na leitura por metadata, para a
    # geração. Use um código só e leve a separação ao Banco Central. Enquanto o valor é o de
    # fábrica, a geração recusa a linha do canal 06; sem linha no canal 06 ela gera.
    compute:
      - as: acessoAtm
        case:
          column: canal
          when:
            "06": {constant: ESCREVA-O-ACESSO-ATM}
          otherwise: {constant: "04"}
    filters:
      - {field: mes, operator: eq, values: [{parameter: dataBase}]}
    aggregate:
      groupBy: [canal, acessoAtm, produto]
      measures:
        - {as: quantidade, fn: sum, of: quantidadeAcumulada}
        - {as: valor, fn: sum, of: valorAcumulado}
  # ---------------------------------------------------------------- USUREMOT
  # Quem usou o canal: o pagador de toda transação que conta (a perna de origem, DEBIT, da mesma
  # transação, sem filtro de data nela: o débito de uma operação em duas fases leva a data da
  # reserva) e a conta de cliente creditada pela perna `principal` de uma liberação de
  # empréstimo. O canal preenchido entra aqui, como em `lancamentos_b`; o `case` do código fica em
  # `uso_por_mes_b`. A transação conta pelo crédito da perna cuja rota de operação tem o papel
  # `principal`: a transação só de tarifa, a recebida e a de rota `fora` não fazem ninguém
  # usuário (como em `partes_por_produto_b`). O filtro `route_id nin rotas_sem_papel_principal`
  # exclui a perna de papel `retencao`, `tarifa` ou `fora` e mantém a perna sem rota de operação:
  # numa transferência entre ledgers, o crédito da parte de origem é o da ponte, que não tem
  # rota de operação num ledger que não valida rotas. As guardas de `lancamentos_sem_rota_b` e de
  # `pernas_externas_sem_rota_b` já recusam toda perna sem rota que não seja a ponte de um grupo.
  # O filtro `id nin` tira a perna que não é de ponte e usa a rota de uma ponte de papel não
  # principal. Num ledger que valida rotas ele não tira linha (o Midaz recusa essa perna); fica
  # para o ledger que não valida rotas. O papel não entra no `groupBy`: o motor recusa agrupar por
  # coluna que falta em alguma linha, e a ponte não tem rota.
  - name: uso_lido_b
    description: Os créditos do trimestre com a conta da perna de origem da mesma transação, por
      rota e mês.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns:
          situacao: status
          estornaDe: parent_transaction_id
          rotaTransacao: route_id
          canalCru: sub_type
        type: inner
      - table: transaction  # anti-junção: esta transação foi desfeita?
        match: {transaction_id: parent_transaction_id}
        columns: {estornadaPor: parent_transaction_id}
      - table: operation
        match: {transaction_id: transaction_id}
        columns: {contaCliente: account_id, tipoOrigem: type, ladoOrigem: direction}
        type: inner
    derive:
      - {as: mes, from: created_at, apply: month}
      # Preenche o canal antes do agrupamento: `sub_type` e `scheme` podem ser nulos, e o
      # agrupamento do motor recusa chave de grupo vazia. O valor que a instituição lista fica, e
      # o vazio ou o não listado vira `semCanal`. Escreva aqui os mesmos valores do `case` do
      # código: ele recusa `semCanal`, só nas linhas de produto; a tarifa e o Pix recebido geram
      # sem canal. Esta leitura não mapeia código nenhum.
    compute:
      - as: canalBruto
        case:
          column: canalCru
          when:
            "app": {column: canalCru}
            "internet": {column: canalCru}
          otherwise: {constant: semCanal}
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: balance_affected, operator: eq, values: [true]}
      - {field: asset_code, operator: eq, values: [BRL]}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: situacao, operator: eq, values: [APPROVED]}
      - {field: estornaDe, operator: isNull}
      - {field: estornadaPor, operator: isNull}
      - field: route_id
        operator: nin
        values:
        - query: rotas_sem_papel_principal_b
          column: entity_id
      - field: id
        operator: nin
        values:
        - query: pernas_comuns_em_rota_de_ponte_b
          column: id
        - query: pernas_externas_fora_de_grupo_em_rota_de_ponte_b
          column: id
      - {field: type, operator: eq, values: [CREDIT]}
      - {field: tipoOrigem, operator: eq, values: [DEBIT]}
      - {field: ladoOrigem, operator: eq, values: [debit]}
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    aggregate:
      groupBy: [contaCliente, rotaTransacao, canalBruto, mes]
      measures:
        - {as: transacoes, fn: countDistinct, of: transaction_id}
  # Primeiro passo: só a junção da rota, porque uma composição calcula antes de juntar.
  - name: uso_com_rota_b
    from: uso_lido_b
    join:
      - query: rotas_classificadas_b
        match: {rotaTransacao: entity_id}
  # Segundo passo: o produto da rota. A transação de produto `fora` (tarifa, Pix recebido) não
  # faz usuário.
  - name: uso_por_mes_b
    from: uso_com_rota_b
    compute:
      - as: produto
        case:
          column: metadata.cadoc6209Produto
          when:
            "01": {constant: "01"}
            "02": {constant: "02"}
            "03": {constant: "03"}
            "04": {constant: "04"}
            "06": {constant: "06"}
            "09": {constant: "09"}
            "10": {constant: "10"}
            fora: {constant: fora}
          otherwise: refuse
      - as: canal
        case:
          column: canalBruto
          when:
            "app": {constant: "01"}
            "internet": {constant: "03"}
          otherwise: refuse
    filters:
      - {field: produto, operator: nin, values: [fora]}
    aggregate:
      groupBy: [contaCliente, canal, mes]
      measures:
        - {as: transacoesDoMes, fn: sum, of: transacoes}
  # A liberação de empréstimo: a conta de cliente creditada pela perna `principal`. A liberação
  # do Lender não credita conta de cliente e não faz usuário.
  - name: uso_de_liberacoes_b
    description: As contas de cliente creditadas pela perna principal das liberações do trimestre.
    from: liberacoes_b
    compute:
      - as: canal
        case:
          column: canalBruto
          when:
            "app": {constant: "01"}
            "internet": {constant: "03"}
          otherwise: refuse
    filters:
      - {field: papel, operator: eq, values: [principal]}
    aggregate:
      groupBy: [account_id, canal]
      measures:
        - {as: transacoes, fn: countDistinct, of: transaction_id}
  # As contas por mês, com as liberações do trimestre na abertura, como a 09 e o 08.
  - name: uso_com_liberacoes_b
    from: uso_por_mes_b
    aggregate:
      groupBy: [contaCliente, canal, mes]
      measures:
        - {as: transacoesNoMes, fn: sum, of: transacoesDoMes}
      running:
        - as: transacoesAcumuladas
          of: transacoesNoMes
          along: mes
          span:
            parameter: dataBase
            of: semester
          opening:
            query: uso_de_liberacoes_b
            match:
              contaCliente: account_id
              canal: canal
            column: transacoes
  - name: uso_por_conta_b
    description: As contas que operaram no trimestre, uma linha por conta e canal.
    from: uso_com_liberacoes_b
    filters:
      - {field: mes, operator: eq, values: [{parameter: dataBase}]}
    aggregate:
      groupBy: [contaCliente, canal]
      measures:
        - {as: transacoes, fn: sum, of: transacoesAcumuladas}
  # Só as contas que operaram. O valor `tipoConta` é por TIPO de conta (um `case` sobre
  # `account.type`), nunca por conta: a instituição lista aqui cada tipo do seu razão, como
  # `cliente` ou `fora`. Até lá a geração recusa e nomeia esta consulta e a coluna `type`, sem
  # escrever o valor; a prévia de `tipos_de_conta` mostra os tipos. O Lender cria as contas de
  # natureza crédito com o tipo `deposit`. Se elas dividem o tipo `deposit` com as contas de
  # cliente, a instituição lista `deposit` como `cliente`, e uma conta do Lender que uma perna
  # contada alcança passa a ser lida como conta de cliente: sem titular, a geração recusa; com
  # titular, ela é contada. As prévias de `tipos_de_conta` e de `contas_sem_titular` mostram essas
  # contas.
  - name: contas_ativas_b
    description: A conta de quem operou; o tipo separa conta de cliente de conta da instituição.
      Tipo não listado recusa.
    dataSource: midaz_onboarding
    table: account
    filters:
      - field: id
        operator: in
        values:
        - query: uso_lido_b
          column: contaCliente
        - query: liberacoes_lidas_b
          column: account_id
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    compute:
      - as: tipoConta
        case:
          column: type
          when:
            external: {constant: fora}
          otherwise: refuse
    # Sem type: ele colidiria com o tipo do titular, que a consulta titular traz.
    select: [id, holder_id]
  - name: titular_b
    description: O titular de cada conta que operou, pelo cadastro do CRM.
    dataSource: plugin_crm
    table: holders
    filters:
      - {field: _id, operator: in, values: [{query: contas_ativas_b, column: holder_id}]}
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    select: [_id, type]
  # A conta sem holder_id e o titular fora do CRM chegam com type vazio: `pessoa` recusa.
  - name: uso_com_conta_b
    from: uso_por_conta_b
    join:
      - query: contas_ativas_b
        match: {contaCliente: id}
  - name: uso_com_titular_b
    from: uso_com_conta_b
    join:
      - query: titular_b
        match: {holder_id: _id}
  - name: usuarios_titulares_b
    from: uso_com_titular_b
    compute:
      - as: pessoa
        case:
          column: type
          when:
            NATURAL_PERSON: {constant: PF}
            LEGAL_PERSON: {constant: PJ}
          otherwise: refuse
      - as: canalRemoto
        case:
          column: canal
          when:
            "01": {constant: "mobile"}
            "02": {constant: "fora"}
            "03": {constant: "internet"}
            "04": {constant: "fora"}
            "05": {constant: "fora"}
            "06": {constant: "fora"}
            "07": {constant: "fora"}
            "08": {constant: "fora"}
            "99": {constant: "fora"}
          otherwise: refuse
    filters:
      - {field: tipoConta, operator: eq, values: [cliente]}
      - {field: canalRemoto, operator: nin, values: [fora]}
    aggregate:
      groupBy: [canalRemoto, pessoa]
      measures:
        - {as: quantidade, fn: count, of: contaCliente}
  # Conta conjunta: cada PRIMARY_HOLDER com vínculo no trimestre, menos o próprio titular, conta
  # uma vez por conta. Só diagnóstico e teto dos cotitulares declarados; não soma ao campo.
  - name: titulares_conjuntos_b
    description: Os titulares principais das contas conjuntas cujo vínculo começou até o fim do
      trimestre.
    dataSource: plugin_crm
    table: aliases
    expand: related_parties
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: type, operator: eq, values: [NATURAL_PERSON]}
      - {field: related_parties.role, operator: eq, values: [PRIMARY_HOLDER]}
      - field: related_parties.start_date
        operator: lt
        civilDate: true
        values:
        - parameter: dataBase
          at: end
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    select:
      - account_id
      - document
      - related_parties._id
      - related_parties.document
      - related_parties.role
  - name: vinculos_encerrados_b
    description: Os vínculos de cotitular encerrados antes do início do trimestre.
    dataSource: plugin_crm
    table: aliases
    expand: related_parties
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: related_parties.role, operator: eq, values: [PRIMARY_HOLDER]}
      - field: related_parties.end_date
        operator: lt
        civilDate: true
        values:
        - parameter: dataBase
          at: start
          of: quarter
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    select: [related_parties._id, related_parties.role]
  - name: vinculo_encerrado_antes_b
    from: vinculos_encerrados_b
    compute:
      - as: vinculo
        case:
          column: related_parties.role
          when:
            PRIMARY_HOLDER:
              column: related_parties._id
          otherwise:
            column: related_parties._id
    aggregate:
      groupBy: [vinculo]
      measures:
        - {as: encerrado, fn: count, of: vinculo}
  - name: vinculos_do_trimestre_b
    from: titulares_conjuntos_b
    join:
      - query: vinculo_encerrado_antes_b
        match: {related_parties._id: vinculo}
  - name: cotitular_por_conta_b
    from: vinculos_do_trimestre_b
    compute:
      - as: contaConjunta
        case:
          column: related_parties.role
          when:
            PRIMARY_HOLDER:
              column: account_id
          otherwise:
            column: account_id
      - as: pessoaDoVinculo
        case:
          column: related_parties.role
          when:
            PRIMARY_HOLDER:
              column: related_parties.document
          otherwise:
            column: related_parties.document
    filters:
      - {field: encerrado, operator: isNull}
      - {field: related_parties.document, operator: nin, values: [{column: document}]}
    aggregate:
      groupBy: [contaConjunta, pessoaDoVinculo]
      measures:
        - {as: vinculos, fn: count, of: contaConjunta}
  # O cotitular é sempre de pessoa física: a chave constante `PF` casa com `pessoa`. O canal vem
  # da conta.
  - name: cotitulares_por_canal_b
    from: cotitular_por_conta_b
    compute:
      - as: pessoaConjunta
        case: {column: contaConjunta, when: {"-": {constant: PF}}, otherwise: {constant: PF}}
    join:
      - query: uso_por_conta_b
        match: {contaConjunta: contaCliente}
        type: inner
    aggregate:
      groupBy: [canal, pessoaConjunta]
      measures:
        - {as: cotitulares, fn: count, of: pessoaDoVinculo}
  - name: usuarios_trimestre_b
    description: Os usuários do canal por tipo de pessoa, com o teto dos cotitulares do cadastro.
    from: usuarios_titulares_b
    join:
      - query: cotitulares_por_uso_b
        match: {canalRemoto: canalConjunto, pessoa: pessoaConjunta}
  # Leva o canal do cotitular ao acesso remoto, com os mesmos valores de `canalRemoto`.
  - name: cotitulares_por_uso_b
    from: cotitulares_por_canal_b
    compute:
      - as: canalConjunto
        case:
          column: canal
          when:
            "01": {constant: "mobile"}
            "02": {constant: "fora"}
            "03": {constant: "internet"}
            "04": {constant: "fora"}
            "05": {constant: "fora"}
            "06": {constant: "fora"}
            "07": {constant: "fora"}
            "08": {constant: "fora"}
            "99": {constant: "fora"}
          otherwise: refuse
    aggregate:
      groupBy: [canalConjunto, pessoaConjunta]
      measures:
        - {as: cotitulares, fn: sum, of: cotitulares}

datasets:
  operacoes:
    also:
      - from: {query: operacoes_trimestre_b}
        fields:
          produto: {from: query, column: produto}
          quantidade: {from: query, column: quantidade}
          valor: {from: query, column: valor}
          canal: {from: query, column: canal}
          acessoAtm: {from: query, column: acessoAtm}
  usuarios:
    also:
      - from: {query: usuarios_trimestre_b}
        fields:
          pessoa: {from: query, column: pessoa}
          quantidade: {from: query, column: quantidade}
          cotitulares: {from: query, column: cotitulares}
          canalRemoto: {from: query, column: canalRemoto}
```

**Bloco `conglomerado-canal-metadado` (a líder usa a metadata da transação).**

```yaml
# bloco conglomerado-canal-metadado
# Esta cópia segue a forma do canal da líder (canal-metadado): as consultas do canal da cópia e o
# `also` com `canal`, `acessoAtm` e `canalRemoto`. O `acessoAtm` sai da consulta da cópia, como o
# da líder: no canal 06 a cópia leva o código de acesso da instituição (o valor de fábrica,
# que a geração recusa, e que você troca), e fora dele 04. Os valores crus do canal, e os
# códigos que eles levam, são os do exemplo da forma: escreva os da empresa. A cópia das
# consultas da organização 00000000-0000-4000-8000-0000000000b0, para outra instituição
# autorizada do conglomerado, listada em `participantes`. O `also` de `operacoes` e de `usuarios`
# liga a cópia à líder; o OPEINTRA das outras instituições se declara em
# `intrabancariasDeclaradas`. Cada leitura de tabela traz o filtro `organization_id` da empresa,
# menos as tabelas que o escopo da instituição compartilha. Cada empresa a mais leva uma cópia
# como esta, com a organização dela e outro sufixo: são 54 consultas por empresa.
queries:
  # ---------------------------------------------------------------- classificação
  - name: rotas_classificadas_b
    description: O produto, a operação intrabancária e o tipo de empréstimo de cada rota de
      transação.
    dataSource: midaz_transaction_mongodb
    table: transactionroute
    select:
      - entity_id
      - metadata.cadoc6209Produto
      - metadata.cadoc6209Operacao
      - metadata.cadoc6209Emprestimo
  # Só as rotas de operação que uma perna do trimestre usa: uma rota sem uso não precisa de
  # chave.
  - name: pernas_classificadas_b
    description: O papel de cada rota de operação que uma perna do trimestre usa.
    dataSource: midaz_transaction_mongodb
    table: operationroute
    select: [entity_id, metadata.cadoc6209Papel]
    filters:
      - field: entity_id
        operator: in
        values:
        - query: lancamentos_por_transacao_b
          column: route_id
        - query: lancamentos_de_tarifa_b
          column: route_id
  # As rotas de operação que a perna de ponte de um grupo entre ledgers usa. Num ledger que valida
  # rotas, a ponte leva a rota `fora`; o crédito dela é o da parte de origem, e o pagador do grupo
  # conta no USUREMOT como se a ponte não tivesse rota (ledger que não valida rotas). Por isso a
  # lista seguinte não a leva.
  - name: rotas_de_ponte_b
    description: As rotas de operação das pernas de ponte (conta externa de um grupo) do
      trimestre.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns: {grupo: group_id}
        type: inner
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: route_id, operator: notNull}
      - {field: account_alias, operator: eq, values: ["@external/BRL"]}
      - {field: grupo, operator: notNull}
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    aggregate:
      groupBy: [route_id]
      measures:
        - {as: pernas, fn: count, of: id}
  # As rotas de operação cujo papel não é `principal`: o USUREMOT não conta o crédito delas.
  # Uma rota usada sem a chave `cadoc6209Papel` continua recusada em `papel_da_perna_b`; aqui ela
  # não entra na lista. A rota da perna de ponte de um grupo entre ledgers também não entra: o
  # pagador da ponte é usuário nos dois modos do ledger. A exceção é da perna, não da rota: as
  # três consultas seguintes tiram do uso a perna que não é de ponte e usa uma rota de ponte.
  - name: rotas_sem_papel_principal_b
    description: As rotas de operação de papel retenção, tarifa ou fora, cujo crédito não faz
      usuário.
    dataSource: midaz_transaction_mongodb
    table: operationroute
    select: [entity_id, metadata.cadoc6209Papel]
    filters:
      - {field: metadata.cadoc6209Papel, operator: in, values: [retencao, tarifa, fora]}
      - {field: entity_id, operator: nin, values: [{query: rotas_de_ponte_b, column: route_id}]}
  # As rotas de ponte cujo papel não é `principal`: são elas que a lista acima deixou de fora. A
  # perna que não é de ponte e usa uma delas não faz usuário; as duas consultas abaixo as leem
  # por perna. No Midaz, a rota de ponte não leva outro lançamento contábil e um ledger que
  # valida rotas recusa toda outra perna nela: ali as duas consultas abaixo não devolvem linha
  # (esta devolve a rota da ponte, que leva `fora`). Elas ficam para o ledger que não valida rotas,
  # onde outro crédito pode levar o id da rota da ponte.
  - name: rotas_de_ponte_sem_papel_principal_b
    description: As rotas de operação de ponte do trimestre cujo papel é retenção, tarifa ou
      fora.
    dataSource: midaz_transaction_mongodb
    table: operationroute
    select: [entity_id, metadata.cadoc6209Papel]
    filters:
      - {field: metadata.cadoc6209Papel, operator: in, values: [retencao, tarifa, fora]}
      - {field: entity_id, operator: in, values: [{query: rotas_de_ponte_b, column: route_id}]}
  - name: pernas_comuns_em_rota_de_ponte_b
    description: Os créditos do trimestre, de conta que não é a externa, numa rota de ponte de
      papel não principal.
    dataSource: midaz_transaction
    table: operation
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: type, operator: eq, values: [CREDIT]}
      - field: route_id
        operator: in
        values:
        - query: rotas_de_ponte_sem_papel_principal_b
          column: entity_id
      - {field: account_alias, operator: nin, values: ["@external/BRL"]}
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    select: [id]
  - name: pernas_externas_fora_de_grupo_em_rota_de_ponte_b
    description: Os créditos do trimestre da conta externa fora de um grupo, numa rota de ponte de
      papel não principal.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns: {grupo: group_id}
        type: inner
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: type, operator: eq, values: [CREDIT]}
      - field: route_id
        operator: in
        values:
        - query: rotas_de_ponte_sem_papel_principal_b
          column: entity_id
      - {field: account_alias, operator: eq, values: ["@external/BRL"]}
      - {field: grupo, operator: isNull}
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    select: [id]
  # As rotas de transação dos empréstimos (bruto ou liquido). Este filtro só separa as
  # transações de empréstimo: uma rota usada que não tem a chave continua recusada em
  # `partes_da_rota_b`.
  - name: rotas_de_emprestimo_b
    description: As rotas de transação classificadas como empréstimo, bruto ou liquido.
    dataSource: midaz_transaction_mongodb
    table: transactionroute
    select: [entity_id, metadata.cadoc6209Emprestimo]
    filters:
      - {field: metadata.cadoc6209Emprestimo, operator: in, values: [bruto, liquido]}
  # Preenche o canal de toda linha e agrupa por ele, nunca pelo cru: o valor que a instituição
  # lista fica, e o canal vazio ou que ela não lista vira `semCanal`. Troque os valores pelos
  # mesmos do `case` do código (a lista é a mesma). O `case` do código recusa `semCanal` depois
  # do filtro de produto.
  - name: lancamentos_b
    description: Os lançamentos do trimestre, somados por rota, com o canal da metadata preenchido.
    from: lancamentos_com_canal_b
    compute:
      - as: canalBruto
        case:
          column: canalCru
          when:
            "app": {column: canalCru}
            "internet": {column: canalCru}
          otherwise: {constant: semCanal}
    aggregate:
      groupBy: [mes, rotaTransacao, route_id, canalBruto, type, direction]
      measures:
        - {as: transacoes, fn: sum, of: transacoes}
        - {as: linhas, fn: sum, of: linhas}
        - {as: valor, fn: sum, of: valor}
  # Preenche o canal de toda linha: o valor que a instituição lista fica, e o canal vazio ou que
  # ela não lista vira `semCanal`. Troque os valores pelos mesmos do `case` do código (a lista é
  # a mesma). O `case` do código, depois do filtro de produto, recusa `semCanal`; fora dele a
  # tarifa e o Pix recebido seguem sem canal.
  - name: liberacoes_lidas_b
    description: As pernas de crédito das transações de empréstimo do trimestre, com o canal
      preenchido.
    from: liberacoes_com_canal_b
    compute:
      - as: canalBruto
        case:
          column: canalCru
          when:
            "app": {column: canalCru}
            "internet": {column: canalCru}
          otherwise: {constant: semCanal}
  # Guarda: uma transação de empréstimo dentro de um grupo de transações entre ledgers. A
  # liberação entre ledgers não é contada: o filtro só deixa passar a transação aprovada, e o
  # cálculo "liberacaoEntreLedgers" não aceita essa situação. Com uma linha, a geração recusa
  # e a mensagem nomeia esta consulta.
  - name: liberacoes_entre_ledgers_b
    description: As transações de empréstimo do trimestre dentro de um grupo entre ledgers. Com
      uma linha, a geração recusa.
    dataSource: midaz_transaction
    table: transaction
    derive:
      - {as: mes, from: created_at, apply: month}
    compute:
      - as: liberacaoEntreLedgers
        case: {column: status, when: {NOTED: {constant: "0"}}, otherwise: refuse}
    filters:
      - {field: status, operator: eq, values: [APPROVED]}
      - {field: deleted_at, operator: isNull}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: group_id, operator: notNull}
      - {field: route_id, operator: in, values: [{query: rotas_de_emprestimo_b, column: entity_id}]}
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    aggregate:
      groupBy: [mes]
      measures:
        - {as: liberacoesEntreLedgers, fn: count, of: id}
  # Primeiro passo do valor: só as junções, porque uma composição calcula antes de juntar.
  - name: liberacoes_com_papel_b
    from: liberacoes_lidas_b
    join:
      - query: papel_da_perna_b
        match: {route_id: rotaOperacao}
      - query: rotas_de_emprestimo_b
        match: {rotaTransacao: entity_id}
      - query: liberacoes_entre_ledgers_b
        match: {mes: mes}
  # Segundo passo: a retenção não soma na liberação líquida.
  - name: liberacoes_sem_retencao_b
    from: liberacoes_com_papel_b
    compute:
      - as: valorSemRetencao
        case: {column: papel, when: {retencao: {constant: "0"}}, otherwise: {column: amount}}
  # Terceiro passo: o crédito já traz a retenção. Com `bruto`, todo crédito; com `liquido`, sem
  # a retenção.
  - name: liberacoes_b
    from: liberacoes_sem_retencao_b
    compute:
      - as: valorDaLiberacao
        case:
          column: metadata.cadoc6209Emprestimo
          when:
            bruto: {column: amount}
            liquido: {column: valorSemRetencao}
          otherwise: refuse
  # O 08 do trimestre: uma transação conta uma vez, qualquer que seja o número de pernas.
  - name: liberacoes_trimestre_b
    description: As liberações de empréstimo do trimestre, no produto 08.
    from: liberacoes_b
    compute:
      - as: produto
        case:
          column: metadata.cadoc6209Emprestimo
          when: {bruto: {constant: "08"}, liquido: {constant: "08"}}
          otherwise: refuse
      - as: canal
        case:
          column: canalBruto
          when:
            "app": {constant: "01"}
            "internet": {constant: "03"}
          otherwise: refuse
    aggregate:
      groupBy: [canal, produto]
      measures:
        - {as: quantidade, fn: countDistinct, of: transaction_id}
        - {as: valor, fn: sum, of: valorDaLiberacao}
  # As pernas de tarifa contam pela data de cada lançamento, com sinal: a cobrança soma, a
  # devolução subtrai (M 6.5.6). Por isso entram também as transações desfeitas e os estornos,
  # e as pernas FEE_SETTLEMENT e FEE_REFUND; não há anti-junção do estorno. Colunas congeladas:
  # `mes`, `route_id`, `type`, `direction`, `linhas` e `valor`. A instituição lê esta consulta na
  # prévia, por isso os nomes não mudam.
  - name: lancamentos_de_tarifa_b
    description: As pernas do trimestre por rota de operação, com os estornos e as dívidas de
      tarifa.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns: {situacao: status}
        type: inner
    derive:
      - {as: mes, from: created_at, apply: month}
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: balance_affected, operator: eq, values: [true]}
      - {field: asset_code, operator: eq, values: [BRL]}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: situacao, operator: eq, values: [APPROVED]}
      - {field: type, operator: nin, values: [ON_HOLD, RELEASE, BLOCK, UNBLOCK, OVERDRAFT]}
      - {field: route_id, operator: notNull}
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    aggregate:
      groupBy: [mes, route_id, type, direction]
      measures:
        - {as: linhas, fn: count, of: id}
        - {as: valor, fn: sum, of: amount}
  # Guarda: um lançamento do trimestre sem rota de operação para a geração. A consulta guarda
  # só as pernas sem rota (fora a conta externa, cuja perna de ponte entre ledgers não tem rota
  # num ledger que não valida rotas; a outra perna da mesma transação é sempre conferida, e a
  # conta externa fora de um grupo é conferida na guarda seguinte). Todo lançamento que ela guarda
  # é da transação aprovada, e o cálculo "semRota" não aceita essa situação: a geração
  # recusa e a mensagem nomeia esta consulta.
  - name: lancamentos_sem_rota_b
    description: Os lançamentos do trimestre sem rota de operação. Com uma linha, a geração
      recusa.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns: {situacao: status}
        type: inner
    derive:
      - {as: mes, from: created_at, apply: month}
    compute:
      - as: semRota
        case: {column: situacao, when: {NOTED: {constant: "0"}}, otherwise: refuse}
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: balance_affected, operator: eq, values: [true]}
      - {field: asset_code, operator: eq, values: [BRL]}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: situacao, operator: eq, values: [APPROVED]}
      - {field: type, operator: nin, values: [ON_HOLD, RELEASE, BLOCK, UNBLOCK, OVERDRAFT]}
      - {field: route_id, operator: isNull}
      - {field: account_alias, operator: nin, values: ["@external/BRL"]}
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    aggregate:
      groupBy: [mes]
      measures:
        - {as: pernasSemRota, fn: count, of: id}
  # Guarda: a perna da conta externa sem rota e fora de um grupo de transações entre ledgers para
  # a geração, do mesmo modo. A perna de ponte de um grupo não recusa: ela só fica sem rota num
  # ledger que não valida rotas. Ela é junta em `partes_da_rota_b`: protege o TRANSOPA (o crédito
  # do Pix enviado), não a tarifa.
  - name: pernas_externas_sem_rota_b
    description: As pernas da conta externa sem rota, fora de um grupo de transações entre
      ledgers. Com uma linha, a geração recusa.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns: {situacao: status, grupo: group_id}
        type: inner
    derive:
      - {as: mes, from: created_at, apply: month}
    compute:
      - as: externaSemRota
        case: {column: situacao, when: {NOTED: {constant: "0"}}, otherwise: refuse}
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: balance_affected, operator: eq, values: [true]}
      - {field: asset_code, operator: eq, values: [BRL]}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: situacao, operator: eq, values: [APPROVED]}
      - {field: type, operator: nin, values: [ON_HOLD, RELEASE, BLOCK, UNBLOCK, OVERDRAFT]}
      - {field: route_id, operator: isNull}
      - {field: account_alias, operator: eq, values: ["@external/BRL"]}
      - {field: grupo, operator: isNull}
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    aggregate:
      groupBy: [mes]
      measures:
        - {as: pernasExternasSemRota, fn: count, of: id}
  # ---------------------------------------------------------------- a tabela de classificação
  - name: papel_da_perna_b
    from: pernas_classificadas_b
    compute:
      - as: rotaOperacao
        case: {column: entity_id, when: {"-": {column: entity_id}}, otherwise: {column: entity_id}}
      - as: papel
        case:
          column: metadata.cadoc6209Papel
          when:
            principal:
              constant: principal
            retencao:
              constant: retencao
            tarifa:
              constant: tarifa
            fora:
              constant: fora
          otherwise: refuse
    aggregate:
      groupBy: [rotaOperacao, papel]
      measures:
        - {as: rotasComPapel, fn: count, of: rotaOperacao}
  - name: lancamentos_classificados_b
    from: lancamentos_b
    join:
      - query: rotas_classificadas_b
        match: {rotaTransacao: entity_id}
      - query: papel_da_perna_b
        match: {route_id: rotaOperacao}
      - query: lancamentos_sem_rota_b
        match: {mes: mes}
  # A guarda da perna externa sem rota entra aqui, no caminho que todo produto do TRANSOPA lê: o
  # crédito da conta externa sem rota é o `principal` de um Pix enviado, e `lancamentos_b`
  # (`route_id` não nulo) o deixaria cair sem aviso. Nenhum `compute` desta composição lê coluna
  # da guarda, e `lancamentos_classificados_b` já junta a outra guarda por `{mes: mes}`: cada
  # composição junta uma só.
  - name: partes_da_rota_b
    from: lancamentos_classificados_b
    join:
      - query: pernas_externas_sem_rota_b
        match: {mes: mes}
    compute:
      - as: produtoDaRota
        case:
          column: metadata.cadoc6209Produto
          when:
            "01": {constant: "01"}
            "02": {constant: "02"}
            "03": {constant: "03"}
            "04": {constant: "04"}
            "06": {constant: "06"}
            "09": {constant: "09"}
            "10": {constant: "10"}
            fora: {constant: fora}
          otherwise: refuse
      - as: operacaoDaRota
        case:
          column: metadata.cadoc6209Operacao
          when:
            "01": {constant: "01"}
            "02": {constant: "02"}
            "03": {constant: "03"}
            "04": {constant: "04"}
            "05": {constant: "05"}
            "06": {constant: "06"}
            "07": {constant: "07"}
            "08": {constant: "08"}
            "10": {constant: "10"}
            fora: {constant: fora}
          otherwise: refuse
      - as: emprestimoDaRota
        case:
          column: metadata.cadoc6209Emprestimo
          when:
            bruto: {constant: bruto}
            liquido: {constant: liquido}
            fora: {constant: fora}
          otherwise: refuse
      - as: seCredito
        case:
          column: direction
          when:
            credit:
              constant: principal
            debit:
              constant: fora
          otherwise: refuse
      # O companheiro OVERDRAFT completa o valor da perna e não é outra transação.
      - as: transacoesDaPerna
        case:
          column: type
          when:
            DEBIT:
              column: transacoes
            CREDIT:
              column: transacoes
            OVERDRAFT:
              constant: '0'
          otherwise: refuse
      - as: linhasDaPerna
        case:
          column: type
          when:
            DEBIT:
              column: linhas
            CREDIT:
              column: linhas
            OVERDRAFT:
              constant: '0'
          otherwise: refuse
  # Guarda: uma perna de tarifa numa transação de empréstimo recusa a geração. O empréstimo
  # não leva tarifa por perna. Lê `lancamentos_b` (sem FEE_SETTLEMENT nem FEE_REFUND). A linha que
  # o filtro deixa passa pelo cálculo, que não lista o papel `tarifa`: a geração recusa e a
  # mensagem nomeia esta consulta.
  - name: tarifas_em_emprestimo_b
    description: As pernas de tarifa em transações de empréstimo do trimestre. Com uma linha, a
      geração recusa.
    from: partes_da_rota_b
    filters:
      - {field: papel, operator: eq, values: [tarifa]}
      - {field: emprestimoDaRota, operator: in, values: [bruto, liquido]}
    compute:
      - as: tarifaEmLiberacao
        case:
          column: papel
          when:
            principal:
              constant: '0'
            retencao:
              constant: '0'
            fora:
              constant: '0'
          otherwise: refuse
    aggregate:
      groupBy: [mes]
      measures:
        - {as: tarifasEmLiberacao, fn: count, of: linhas}
  - name: partes_b
    from: partes_da_rota_b
    join:
      - query: tarifas_em_emprestimo_b
        match: {mes: mes}
    compute:
      - as: parte
        case:
          column: papel
          when:
            principal: {column: seCredito}
            retencao: {constant: fora}
            tarifa: {constant: fora}
            fora: {constant: fora}
          otherwise: refuse
  # ---------------------------------------------------------------- TRANSOPA
  - name: partes_por_produto_b
    from: partes_b
    compute:
      - as: produto
        case:
          column: parte
          when:
            principal:
              column: produtoDaRota
            fora:
              constant: fora
          otherwise: refuse
      - as: transacoesDoProduto
        case:
          column: parte
          when:
            principal:
              column: transacoesDaPerna
            fora:
              column: transacoesDaPerna
          otherwise: refuse
      - as: valorDoProduto
        case:
          column: parte
          when:
            principal:
              column: valor
            fora:
              column: valor
          otherwise: refuse
  - name: operacoes_por_perna_b
    from: partes_por_produto_b
    compute:
      # No produto 03, cada crédito é uma transação (nota 2 da TEC, M p.19; analogia nossa).
      - as: quantidadeDoProduto
        case:
          column: produto
          when:
            '03':
              column: linhasDaPerna
          otherwise:
            column: transacoesDoProduto
  - name: operacoes_por_mes_b
    from: operacoes_por_perna_b
      # Troque os valores da instituição pelos códigos do canal (01 a 08, 99). O `case` age só
      # nas linhas que o filtro de produto mantém. Valor que ele não lista para a geração e a
      # mensagem nomeia esta consulta e a coluna `canalBruto`.
    compute:
      - as: canal
        case:
          column: canalBruto
          when:
            "app": {constant: "01"}
            "internet": {constant: "03"}
          otherwise: refuse
    filters:
      - {field: produto, operator: nin, values: [fora]}
    aggregate:
      groupBy: [canal, produto, mes]
      measures:
        - {as: quantidade, fn: sum, of: quantidadeDoProduto}
        - {as: valor, fn: sum, of: valorDoProduto}
  # As operações por mês, com o 08 do trimestre na abertura: o total do trimestre abre com as
  # liberações. O canal vai no `groupBy` (o mês fica por último: o total corrente anda pelo
  # mês) e no `match` da abertura. O console mostra uma consulta com `running` só para leitura:
  # grave este bloco pela API do mapeamento, nunca pelo editor.
  - name: operacoes_com_liberacoes_b
    from: operacoes_por_mes_b
    aggregate:
      groupBy: [canal, produto, mes]
      measures:
        - {as: quantidadeDoMes, fn: sum, of: quantidade}
        - {as: valorDoMes, fn: sum, of: valor}
      running:
        - as: quantidadeAcumulada
          of: quantidadeDoMes
          along: mes
          span:
            parameter: dataBase
            of: semester
          opening:
            query: liberacoes_trimestre_b
            match:
              canal: canal
              produto: produto
            column: quantidade
        - as: valorAcumulado
          of: valorDoMes
          along: mes
          span:
            parameter: dataBase
            of: semester
          opening:
            query: liberacoes_trimestre_b
            match:
              canal: canal
              produto: produto
            column: valor
  - name: operacoes_trimestre_b
    from: operacoes_com_liberacoes_b
    # O acesso ATM sai do canal de cada linha (M p.19): o canal 06 leva o código de acesso da
    # instituição, e todo outro canal leva 04. Troque `ESCREVA-O-ACESSO-ATM` pelo código da
    # instituição (01, 02 ou 03), uma vez só: um código para o canal 06 inteiro é leitura
    # nossa. A operação que a base lê no canal 06 já sai com esse código, e o declarado em
    # `operacoesDeclaradas` se soma a ela: declare lá só o que a base não lê, ou conta duas
    # vezes. Separar dois tipos que a base lê (01 e 03) é lacuna declarada: um `nin` na consulta
    # que lê o canal tira também as linhas das intrabancárias e, na leitura por metadata, para a
    # geração. Use um código só e leve a separação ao Banco Central. Enquanto o valor é o de
    # fábrica, a geração recusa a linha do canal 06; sem linha no canal 06 ela gera.
    compute:
      - as: acessoAtm
        case:
          column: canal
          when:
            "06": {constant: ESCREVA-O-ACESSO-ATM}
          otherwise: {constant: "04"}
    filters:
      - {field: mes, operator: eq, values: [{parameter: dataBase}]}
    aggregate:
      groupBy: [canal, acessoAtm, produto]
      measures:
        - {as: quantidade, fn: sum, of: quantidadeAcumulada}
        - {as: valor, fn: sum, of: valorAcumulado}
  # Preenche o canal de toda linha e agrupa por ele, nunca pelo cru: o valor que a instituição
  # lista fica, e o canal vazio ou que ela não lista vira `semCanal`. Troque os valores pelos
  # mesmos do `case` do código (a lista é a mesma). O `case` do código recusa `semCanal` depois
  # do filtro de produto. O `case` do código fica em `uso_por_mes_b`.
  - name: uso_lido_b
    description: Os créditos do trimestre com a conta da perna de origem da mesma transação, por
      rota e mês.
    from: uso_com_canal_b
    compute:
      - as: canalBruto
        case:
          column: canalCru
          when:
            "app": {column: canalCru}
            "internet": {column: canalCru}
          otherwise: {constant: semCanal}
    aggregate:
      groupBy: [contaCliente, rotaTransacao, canalBruto, mes]
      measures:
        - {as: transacoes, fn: sum, of: transacoes}
  # Primeiro passo: só a junção da rota, porque uma composição calcula antes de juntar.
  - name: uso_com_rota_b
    from: uso_lido_b
    join:
      - query: rotas_classificadas_b
        match: {rotaTransacao: entity_id}
  # Segundo passo: o produto da rota. A transação de produto `fora` (tarifa, Pix recebido) não
  # faz usuário.
  - name: uso_por_mes_b
    from: uso_com_rota_b
    compute:
      - as: produto
        case:
          column: metadata.cadoc6209Produto
          when:
            "01": {constant: "01"}
            "02": {constant: "02"}
            "03": {constant: "03"}
            "04": {constant: "04"}
            "06": {constant: "06"}
            "09": {constant: "09"}
            "10": {constant: "10"}
            fora: {constant: fora}
          otherwise: refuse
      - as: canal
        case:
          column: canalBruto
          when:
            "app": {constant: "01"}
            "internet": {constant: "03"}
          otherwise: refuse
    filters:
      - {field: produto, operator: nin, values: [fora]}
    aggregate:
      groupBy: [contaCliente, canal, mes]
      measures:
        - {as: transacoesDoMes, fn: sum, of: transacoes}
  # A liberação de empréstimo: a conta de cliente creditada pela perna `principal`. A liberação
  # do Lender não credita conta de cliente e não faz usuário.
  - name: uso_de_liberacoes_b
    description: As contas de cliente creditadas pela perna principal das liberações do trimestre.
    from: liberacoes_b
    compute:
      - as: canal
        case:
          column: canalBruto
          when:
            "app": {constant: "01"}
            "internet": {constant: "03"}
          otherwise: refuse
    filters:
      - {field: papel, operator: eq, values: [principal]}
    aggregate:
      groupBy: [account_id, canal]
      measures:
        - {as: transacoes, fn: countDistinct, of: transaction_id}
  # As contas por mês, com as liberações do trimestre na abertura, como a 09 e o 08.
  - name: uso_com_liberacoes_b
    from: uso_por_mes_b
    aggregate:
      groupBy: [contaCliente, canal, mes]
      measures:
        - {as: transacoesNoMes, fn: sum, of: transacoesDoMes}
      running:
        - as: transacoesAcumuladas
          of: transacoesNoMes
          along: mes
          span:
            parameter: dataBase
            of: semester
          opening:
            query: uso_de_liberacoes_b
            match:
              contaCliente: account_id
              canal: canal
            column: transacoes
  - name: uso_por_conta_b
    description: As contas que operaram no trimestre, uma linha por conta e canal.
    from: uso_com_liberacoes_b
    filters:
      - {field: mes, operator: eq, values: [{parameter: dataBase}]}
    aggregate:
      groupBy: [contaCliente, canal]
      measures:
        - {as: transacoes, fn: sum, of: transacoesAcumuladas}
  # Só as contas que operaram. O valor `tipoConta` é por TIPO de conta (um `case` sobre
  # `account.type`), nunca por conta: a instituição lista aqui cada tipo do seu razão, como
  # `cliente` ou `fora`. Até lá a geração recusa e nomeia esta consulta e a coluna `type`, sem
  # escrever o valor; a prévia de `tipos_de_conta` mostra os tipos. O Lender cria as contas de
  # natureza crédito com o tipo `deposit`. Se elas dividem o tipo `deposit` com as contas de
  # cliente, a instituição lista `deposit` como `cliente`, e uma conta do Lender que uma perna
  # contada alcança passa a ser lida como conta de cliente: sem titular, a geração recusa; com
  # titular, ela é contada. As prévias de `tipos_de_conta` e de `contas_sem_titular` mostram essas
  # contas.
  - name: contas_ativas_b
    description: A conta de quem operou; o tipo separa conta de cliente de conta da instituição.
      Tipo não listado recusa.
    dataSource: midaz_onboarding
    table: account
    filters:
      - field: id
        operator: in
        values:
        - query: uso_por_transacao_b
          column: contaCliente
        - query: liberacoes_por_transacao_b
          column: account_id
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    compute:
      - as: tipoConta
        case:
          column: type
          when:
            external: {constant: fora}
          otherwise: refuse
    # Sem type: ele colidiria com o tipo do titular, que a consulta titular traz.
    select: [id, holder_id]
  - name: titular_b
    description: O titular de cada conta que operou, pelo cadastro do CRM.
    dataSource: plugin_crm
    table: holders
    filters:
      - {field: _id, operator: in, values: [{query: contas_ativas_b, column: holder_id}]}
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    select: [_id, type]
  # A conta sem holder_id e o titular fora do CRM chegam com type vazio: `pessoa` recusa.
  - name: uso_com_conta_b
    from: uso_por_conta_b
    join:
      - query: contas_ativas_b
        match: {contaCliente: id}
  - name: uso_com_titular_b
    from: uso_com_conta_b
    join:
      - query: titular_b
        match: {holder_id: _id}
  - name: usuarios_titulares_b
    from: uso_com_titular_b
    compute:
      - as: pessoa
        case:
          column: type
          when:
            NATURAL_PERSON: {constant: PF}
            LEGAL_PERSON: {constant: PJ}
          otherwise: refuse
      - as: canalRemoto
        case:
          column: canal
          when:
            "01": {constant: "mobile"}
            "02": {constant: "fora"}
            "03": {constant: "internet"}
            "04": {constant: "fora"}
            "05": {constant: "fora"}
            "06": {constant: "fora"}
            "07": {constant: "fora"}
            "08": {constant: "fora"}
            "99": {constant: "fora"}
          otherwise: refuse
    filters:
      - {field: tipoConta, operator: eq, values: [cliente]}
      - {field: canalRemoto, operator: nin, values: [fora]}
    aggregate:
      groupBy: [canalRemoto, pessoa]
      measures:
        - {as: quantidade, fn: count, of: contaCliente}
  # Conta conjunta: cada PRIMARY_HOLDER com vínculo no trimestre, menos o próprio titular, conta
  # uma vez por conta. Só diagnóstico e teto dos cotitulares declarados; não soma ao campo.
  - name: titulares_conjuntos_b
    description: Os titulares principais das contas conjuntas cujo vínculo começou até o fim do
      trimestre.
    dataSource: plugin_crm
    table: aliases
    expand: related_parties
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: type, operator: eq, values: [NATURAL_PERSON]}
      - {field: related_parties.role, operator: eq, values: [PRIMARY_HOLDER]}
      - field: related_parties.start_date
        operator: lt
        civilDate: true
        values:
        - parameter: dataBase
          at: end
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    select:
      - account_id
      - document
      - related_parties._id
      - related_parties.document
      - related_parties.role
  - name: vinculos_encerrados_b
    description: Os vínculos de cotitular encerrados antes do início do trimestre.
    dataSource: plugin_crm
    table: aliases
    expand: related_parties
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: related_parties.role, operator: eq, values: [PRIMARY_HOLDER]}
      - field: related_parties.end_date
        operator: lt
        civilDate: true
        values:
        - parameter: dataBase
          at: start
          of: quarter
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    select: [related_parties._id, related_parties.role]
  - name: vinculo_encerrado_antes_b
    from: vinculos_encerrados_b
    compute:
      - as: vinculo
        case:
          column: related_parties.role
          when:
            PRIMARY_HOLDER:
              column: related_parties._id
          otherwise:
            column: related_parties._id
    aggregate:
      groupBy: [vinculo]
      measures:
        - {as: encerrado, fn: count, of: vinculo}
  - name: vinculos_do_trimestre_b
    from: titulares_conjuntos_b
    join:
      - query: vinculo_encerrado_antes_b
        match: {related_parties._id: vinculo}
  - name: cotitular_por_conta_b
    from: vinculos_do_trimestre_b
    compute:
      - as: contaConjunta
        case:
          column: related_parties.role
          when:
            PRIMARY_HOLDER:
              column: account_id
          otherwise:
            column: account_id
      - as: pessoaDoVinculo
        case:
          column: related_parties.role
          when:
            PRIMARY_HOLDER:
              column: related_parties.document
          otherwise:
            column: related_parties.document
    filters:
      - {field: encerrado, operator: isNull}
      - {field: related_parties.document, operator: nin, values: [{column: document}]}
    aggregate:
      groupBy: [contaConjunta, pessoaDoVinculo]
      measures:
        - {as: vinculos, fn: count, of: contaConjunta}
  # O cotitular é sempre de pessoa física: a chave constante `PF` casa com `pessoa`. O canal vem
  # da conta.
  - name: cotitulares_por_canal_b
    from: cotitular_por_conta_b
    compute:
      - as: pessoaConjunta
        case: {column: contaConjunta, when: {"-": {constant: PF}}, otherwise: {constant: PF}}
    join:
      - query: uso_por_conta_b
        match: {contaConjunta: contaCliente}
        type: inner
    aggregate:
      groupBy: [canal, pessoaConjunta]
      measures:
        - {as: cotitulares, fn: count, of: pessoaDoVinculo}
  - name: usuarios_trimestre_b
    description: Os usuários do canal por tipo de pessoa, com o teto dos cotitulares do cadastro.
    from: usuarios_titulares_b
    join:
      - query: cotitulares_por_uso_b
        match: {canalRemoto: canalConjunto, pessoa: pessoaConjunta}
  # Uma linha por grupo de perna, no mínimo duas por transação: `canal_da_transacao_b` lê a
  # metadata de cada transação e `lancamentos_b` a junta. O teto de linhas da fonte conta essas
  # linhas (padrão: cerca de 75.000 transações de duas pernas).
  - name: lancamentos_por_transacao_b
    description: Os lançamentos do trimestre, somados por rota e por transação.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns: {situacao: status, estornaDe: parent_transaction_id, rotaTransacao: route_id}
        type: inner
      - table: transaction  # anti-junção: esta transação foi desfeita?
        match: {transaction_id: parent_transaction_id}
        columns: {estornadaPor: parent_transaction_id}  # nunca {estornadaPor: id}: 38 s contra 6 s
    derive:
      - {as: mes, from: created_at, apply: month}
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: balance_affected, operator: eq, values: [true]}
      - {field: asset_code, operator: eq, values: [BRL]}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: situacao, operator: eq, values: [APPROVED]}
      - field: type
        operator: nin
        values:
        - ON_HOLD
        - RELEASE
        - BLOCK
        - UNBLOCK
        - FEE_SETTLEMENT
        - FEE_REFUND
      - {field: route_id, operator: notNull}
      - {field: estornaDe, operator: isNull}
      - {field: estornadaPor, operator: isNull}
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    aggregate:
      groupBy: [mes, rotaTransacao, route_id, transaction_id, type, direction]
      measures:
        - {as: transacoes, fn: countDistinct, of: transaction_id}
        - {as: linhas, fn: count, of: id}
        - {as: valor, fn: sum, of: amount}
  # ---------------------------------------------------------------- razão
  # Só a transação aprovada que não desfaz outra nem foi desfeita. Junta o valor cru do canal. A
  # junção o deixa vazio na transação sem documento: o preenchimento e o agrupamento ficam na
  # consulta de baixo.
  - name: lancamentos_com_canal_b
    description: Os lançamentos do trimestre por transação, com o valor cru do canal da metadata.
    from: lancamentos_por_transacao_b
    join:
      - query: canal_da_transacao_b
        match: {transaction_id: transacaoDoCanal}
  # ------------------------------------------------------- liberações do empréstimo (produto 08)
  # Uma linha por perna de crédito das transações de empréstimo, com os mesmos filtros de
  # `lancamentos_b`. É leitura de tabela para que a lista de contas ativas possa filtrar por
  # `account_id`.
  - name: liberacoes_por_transacao_b
    description: As pernas de crédito das transações de empréstimo do trimestre, uma linha por
      perna.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns: {situacao: status, estornaDe: parent_transaction_id, rotaTransacao: route_id}
        type: inner
      - table: transaction  # anti-junção: esta transação foi desfeita?
        match: {transaction_id: parent_transaction_id}
        columns: {estornadaPor: parent_transaction_id}
    derive:
      - {as: mes, from: created_at, apply: month}
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: balance_affected, operator: eq, values: [true]}
      - {field: asset_code, operator: eq, values: [BRL]}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: situacao, operator: eq, values: [APPROVED]}
      - field: type
        operator: nin
        values:
        - ON_HOLD
        - RELEASE
        - BLOCK
        - UNBLOCK
        - FEE_SETTLEMENT
        - FEE_REFUND
      - {field: route_id, operator: notNull}
      - {field: estornaDe, operator: isNull}
      - {field: estornadaPor, operator: isNull}
      - {field: type, operator: in, values: [CREDIT, OVERDRAFT]}
      - {field: direction, operator: eq, values: [credit]}
      - field: rotaTransacao
        operator: in
        values:
        - query: rotas_de_emprestimo_b
          column: entity_id
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    select: [id, transaction_id, route_id, account_id, type, mes, amount, rotaTransacao]
  # Junta o valor cru do canal da metadata à perna da liberação. O preenchimento e o `case` do
  # código ficam nas consultas de baixo (`liberacoes_lidas_b` e `liberacoes_trimestre_b`).
  - name: liberacoes_com_canal_b
    description: As pernas de crédito das transações de empréstimo do trimestre, com o valor cru
      do canal.
    from: liberacoes_por_transacao_b
    join:
      - query: canal_da_transacao_b
        match: {transaction_id: transacaoDoCanal}
  # Uma linha por transação e conta: `canal_da_transacao_b` lê o canal de cada transação e
  # `uso_lido_b` o junta.
  - name: uso_por_transacao_b
    description: Os créditos do trimestre com a conta da perna de origem da mesma transação, por
      rota e mês.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns: {situacao: status, estornaDe: parent_transaction_id, rotaTransacao: route_id}
        type: inner
      - table: transaction  # anti-junção: esta transação foi desfeita?
        match: {transaction_id: parent_transaction_id}
        columns: {estornadaPor: parent_transaction_id}
      - table: operation
        match: {transaction_id: transaction_id}
        columns: {contaCliente: account_id, tipoOrigem: type, ladoOrigem: direction}
        type: inner
    derive:
      - {as: mes, from: created_at, apply: month}
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: balance_affected, operator: eq, values: [true]}
      - {field: asset_code, operator: eq, values: [BRL]}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: situacao, operator: eq, values: [APPROVED]}
      - {field: estornaDe, operator: isNull}
      - {field: estornadaPor, operator: isNull}
      - field: route_id
        operator: nin
        values:
        - query: rotas_sem_papel_principal_b
          column: entity_id
      - field: id
        operator: nin
        values:
        - query: pernas_comuns_em_rota_de_ponte_b
          column: id
        - query: pernas_externas_fora_de_grupo_em_rota_de_ponte_b
          column: id
      - {field: type, operator: eq, values: [CREDIT]}
      - {field: tipoOrigem, operator: eq, values: [DEBIT]}
      - {field: ladoOrigem, operator: eq, values: [debit]}
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    aggregate:
      groupBy: [contaCliente, rotaTransacao, transaction_id, mes]
      measures:
        - {as: transacoes, fn: countDistinct, of: transaction_id}
  # ---------------------------------------------------------------- USUREMOT
  # Quem usou o canal: o pagador de toda transação que conta (a perna de origem, DEBIT, da mesma
  # transação, sem filtro de data nela: o débito de uma operação em duas fases leva a data da
  # reserva) e a conta de cliente creditada pela perna `principal` de uma liberação de
  # empréstimo. A transação conta pelo crédito da perna cuja rota de operação tem o papel
  # `principal`: a transação só de tarifa, a recebida e a de rota `fora` não fazem ninguém
  # usuário (como em `partes_por_produto_b`). O filtro `route_id nin rotas_sem_papel_principal`
  # exclui a perna de papel `retencao`, `tarifa` ou `fora` e mantém a perna sem rota de operação:
  # numa transferência entre ledgers, o crédito da parte de origem é o da ponte, que não tem
  # rota de operação num ledger que não valida rotas. As guardas de `lancamentos_sem_rota_b` e de
  # `pernas_externas_sem_rota_b` já recusam toda perna sem rota que não seja a ponte de um grupo.
  # O filtro `id nin` tira a perna que não é de ponte e usa a rota de uma ponte de papel não
  # principal. Num ledger que valida rotas ele não tira linha (o Midaz recusa essa perna); fica
  # para o ledger que não valida rotas. O papel não entra no `groupBy`: o motor recusa agrupar por
  # coluna que falta em alguma linha, e a ponte não tem rota. O valor cru do canal entra aqui, como
  # em `lancamentos_com_canal_b`; o preenchimento e o agrupamento ficam na consulta de baixo.
  - name: uso_com_canal_b
    description: Os créditos do trimestre por transação, com o valor cru do canal da metadata.
    from: uso_por_transacao_b
    join:
      - query: canal_da_transacao_b
        match: {transaction_id: transacaoDoCanal}
  # O canal gravado pela instituição na metadata da transação (troque `metadata.canal` pela
  # chave dela). A coleção `transaction` não tem organização: o escopo da instituição a marca
  # como compartilhada, e a junção por `transaction_id` = `entity_id` deixa a leitura dentro do
  # trimestre. Ela traz um documento por transação lida, e o teto de `midaz_transaction_mongodb`
  # conta esses documentos. Esta consulta só devolve o valor cru (`canalCru`), vazio na transação
  # sem documento ou sem a chave; uma composição de baixo o preenche antes de todo agrupamento, e
  # o `case` do código fica depois do filtro de produto, para a tarifa e o Pix recebido gerarem sem
  # canal.
  - name: canal_da_transacao_b
    description: O valor cru do canal que a instituição gravou na metadata de cada transação
      lida.
    dataSource: midaz_transaction_mongodb
    table: transaction
    filters:
      - field: entity_id
        operator: in
        values:
        - query: lancamentos_por_transacao_b
          column: transaction_id
    compute:
      - as: transacaoDoCanal
        case: {column: entity_id, when: {"-": {column: entity_id}}, otherwise: {column: entity_id}}
      - as: canalCru
        case:
          column: metadata.canal
          when:
            '-':
              column: metadata.canal
          otherwise:
            column: metadata.canal
    select: [metadata.canal]
  # Leva o canal do cotitular ao acesso remoto, com os mesmos valores de `canalRemoto`.
  - name: cotitulares_por_uso_b
    from: cotitulares_por_canal_b
    compute:
      - as: canalConjunto
        case:
          column: canal
          when:
            "01": {constant: "mobile"}
            "02": {constant: "fora"}
            "03": {constant: "internet"}
            "04": {constant: "fora"}
            "05": {constant: "fora"}
            "06": {constant: "fora"}
            "07": {constant: "fora"}
            "08": {constant: "fora"}
            "99": {constant: "fora"}
          otherwise: refuse
    aggregate:
      groupBy: [canalConjunto, pessoaConjunta]
      measures:
        - {as: cotitulares, fn: sum, of: cotitulares}

datasets:
  operacoes:
    also:
      - from: {query: operacoes_trimestre_b}
        fields:
          produto: {from: query, column: produto}
          quantidade: {from: query, column: quantidade}
          valor: {from: query, column: valor}
          canal: {from: query, column: canal}
          acessoAtm: {from: query, column: acessoAtm}
  usuarios:
    also:
      - from: {query: usuarios_trimestre_b}
        fields:
          pessoa: {from: query, column: pessoa}
          quantidade: {from: query, column: quantidade}
          cotitulares: {from: query, column: cotitulares}
          canalRemoto: {from: query, column: canalRemoto}
```

**Bloco `conglomerado-canal-rota` (a líder usa a rota da transação).**

```yaml
# bloco conglomerado-canal-rota
# Esta cópia segue a forma do canal da líder (canal-rota): as consultas do canal da cópia e o
# `also` com `canal`, `acessoAtm` e `canalRemoto`. O `acessoAtm` sai da consulta da cópia, como o
# da líder: no canal 06 a cópia leva o código de acesso da instituição (o valor de fábrica,
# que a geração recusa, e que você troca), e fora dele 04. Os valores crus do canal, e os
# códigos que eles levam, são os do exemplo da forma: escreva os da empresa. A cópia das
# consultas da organização 00000000-0000-4000-8000-0000000000b0, para outra instituição
# autorizada do conglomerado, listada em `participantes`. O `also` de `operacoes` e de `usuarios`
# liga a cópia à líder; o OPEINTRA das outras instituições se declara em
# `intrabancariasDeclaradas`. Cada leitura de tabela traz o filtro `organization_id` da empresa,
# menos as tabelas que o escopo da instituição compartilha. Cada empresa a mais leva uma cópia
# como esta, com a organização dela e outro sufixo: são 47 consultas por empresa.
queries:
  # ---------------------------------------------------------------- classificação
  - name: rotas_classificadas_b
    description: O produto, a operação intrabancária e o tipo de empréstimo de cada rota de
      transação.
    dataSource: midaz_transaction_mongodb
    table: transactionroute
    select:
      - entity_id
      - metadata.cadoc6209Produto
      - metadata.cadoc6209Operacao
      - metadata.cadoc6209Emprestimo
  # Só as rotas de operação que uma perna do trimestre usa: uma rota sem uso não precisa de
  # chave.
  - name: pernas_classificadas_b
    description: O papel de cada rota de operação que uma perna do trimestre usa.
    dataSource: midaz_transaction_mongodb
    table: operationroute
    select: [entity_id, metadata.cadoc6209Papel]
    filters:
      - field: entity_id
        operator: in
        values:
        - query: lancamentos_b
          column: route_id
        - query: lancamentos_de_tarifa_b
          column: route_id
  # As rotas de operação que a perna de ponte de um grupo entre ledgers usa. Num ledger que valida
  # rotas, a ponte leva a rota `fora`; o crédito dela é o da parte de origem, e o pagador do grupo
  # conta no USUREMOT como se a ponte não tivesse rota (ledger que não valida rotas). Por isso a
  # lista seguinte não a leva.
  - name: rotas_de_ponte_b
    description: As rotas de operação das pernas de ponte (conta externa de um grupo) do
      trimestre.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns: {grupo: group_id}
        type: inner
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: route_id, operator: notNull}
      - {field: account_alias, operator: eq, values: ["@external/BRL"]}
      - {field: grupo, operator: notNull}
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    aggregate:
      groupBy: [route_id]
      measures:
        - {as: pernas, fn: count, of: id}
  # As rotas de operação cujo papel não é `principal`: o USUREMOT não conta o crédito delas.
  # Uma rota usada sem a chave `cadoc6209Papel` continua recusada em `papel_da_perna_b`; aqui ela
  # não entra na lista. A rota da perna de ponte de um grupo entre ledgers também não entra: o
  # pagador da ponte é usuário nos dois modos do ledger. A exceção é da perna, não da rota: as
  # três consultas seguintes tiram do uso a perna que não é de ponte e usa uma rota de ponte.
  - name: rotas_sem_papel_principal_b
    description: As rotas de operação de papel retenção, tarifa ou fora, cujo crédito não faz
      usuário.
    dataSource: midaz_transaction_mongodb
    table: operationroute
    select: [entity_id, metadata.cadoc6209Papel]
    filters:
      - {field: metadata.cadoc6209Papel, operator: in, values: [retencao, tarifa, fora]}
      - {field: entity_id, operator: nin, values: [{query: rotas_de_ponte_b, column: route_id}]}
  # As rotas de ponte cujo papel não é `principal`: são elas que a lista acima deixou de fora. A
  # perna que não é de ponte e usa uma delas não faz usuário; as duas consultas abaixo as leem
  # por perna. No Midaz, a rota de ponte não leva outro lançamento contábil e um ledger que
  # valida rotas recusa toda outra perna nela: ali as duas consultas abaixo não devolvem linha
  # (esta devolve a rota da ponte, que leva `fora`). Elas ficam para o ledger que não valida rotas,
  # onde outro crédito pode levar o id da rota da ponte.
  - name: rotas_de_ponte_sem_papel_principal_b
    description: As rotas de operação de ponte do trimestre cujo papel é retenção, tarifa ou
      fora.
    dataSource: midaz_transaction_mongodb
    table: operationroute
    select: [entity_id, metadata.cadoc6209Papel]
    filters:
      - {field: metadata.cadoc6209Papel, operator: in, values: [retencao, tarifa, fora]}
      - {field: entity_id, operator: in, values: [{query: rotas_de_ponte_b, column: route_id}]}
  - name: pernas_comuns_em_rota_de_ponte_b
    description: Os créditos do trimestre, de conta que não é a externa, numa rota de ponte de
      papel não principal.
    dataSource: midaz_transaction
    table: operation
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: type, operator: eq, values: [CREDIT]}
      - field: route_id
        operator: in
        values:
        - query: rotas_de_ponte_sem_papel_principal_b
          column: entity_id
      - {field: account_alias, operator: nin, values: ["@external/BRL"]}
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    select: [id]
  - name: pernas_externas_fora_de_grupo_em_rota_de_ponte_b
    description: Os créditos do trimestre da conta externa fora de um grupo, numa rota de ponte de
      papel não principal.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns: {grupo: group_id}
        type: inner
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: type, operator: eq, values: [CREDIT]}
      - field: route_id
        operator: in
        values:
        - query: rotas_de_ponte_sem_papel_principal_b
          column: entity_id
      - {field: account_alias, operator: eq, values: ["@external/BRL"]}
      - {field: grupo, operator: isNull}
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    select: [id]
  # As rotas de transação dos empréstimos (bruto ou liquido). Este filtro só separa as
  # transações de empréstimo: uma rota usada que não tem a chave continua recusada em
  # `partes_da_rota_b`.
  - name: rotas_de_emprestimo_b
    description: As rotas de transação classificadas como empréstimo, bruto ou liquido.
    dataSource: midaz_transaction_mongodb
    table: transactionroute
    select: [entity_id, metadata.cadoc6209Emprestimo]
    filters:
      - {field: metadata.cadoc6209Emprestimo, operator: in, values: [bruto, liquido]}
  # ---------------------------------------------------------------- razão
  # Só a transação aprovada que não desfaz outra nem foi desfeita.
  - name: lancamentos_b
    description: Os lançamentos do trimestre, somados por rota.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns: {situacao: status, estornaDe: parent_transaction_id, rotaTransacao: route_id}
        type: inner
      - table: transaction  # anti-junção: esta transação foi desfeita?
        match: {transaction_id: parent_transaction_id}
        columns: {estornadaPor: parent_transaction_id}  # nunca {estornadaPor: id}: 38 s contra 6 s
    derive:
      - {as: mes, from: created_at, apply: month}
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: balance_affected, operator: eq, values: [true]}
      - {field: asset_code, operator: eq, values: [BRL]}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: situacao, operator: eq, values: [APPROVED]}
      - field: type
        operator: nin
        values:
        - ON_HOLD
        - RELEASE
        - BLOCK
        - UNBLOCK
        - FEE_SETTLEMENT
        - FEE_REFUND
      - {field: route_id, operator: notNull}
      - {field: estornaDe, operator: isNull}
      - {field: estornadaPor, operator: isNull}
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    aggregate:
      groupBy: [mes, rotaTransacao, route_id, type, direction]
      measures:
        - {as: transacoes, fn: countDistinct, of: transaction_id}
        - {as: linhas, fn: count, of: id}
        - {as: valor, fn: sum, of: amount}
  # ------------------------------------------------------- liberações do empréstimo (produto 08)
  # Uma linha por perna de crédito das transações de empréstimo, com os mesmos filtros de
  # `lancamentos_b`. É leitura de tabela para que a lista de contas ativas possa filtrar por
  # `account_id`.
  - name: liberacoes_lidas_b
    description: As pernas de crédito das transações de empréstimo do trimestre, uma linha por
      perna.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns: {situacao: status, estornaDe: parent_transaction_id, rotaTransacao: route_id}
        type: inner
      - table: transaction  # anti-junção: esta transação foi desfeita?
        match: {transaction_id: parent_transaction_id}
        columns: {estornadaPor: parent_transaction_id}
    derive:
      - {as: mes, from: created_at, apply: month}
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: balance_affected, operator: eq, values: [true]}
      - {field: asset_code, operator: eq, values: [BRL]}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: situacao, operator: eq, values: [APPROVED]}
      - field: type
        operator: nin
        values:
        - ON_HOLD
        - RELEASE
        - BLOCK
        - UNBLOCK
        - FEE_SETTLEMENT
        - FEE_REFUND
      - {field: route_id, operator: notNull}
      - {field: estornaDe, operator: isNull}
      - {field: estornadaPor, operator: isNull}
      - {field: type, operator: in, values: [CREDIT, OVERDRAFT]}
      - {field: direction, operator: eq, values: [credit]}
      - field: rotaTransacao
        operator: in
        values:
        - query: rotas_de_emprestimo_b
          column: entity_id
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    select: [id, transaction_id, route_id, account_id, type, mes, amount, rotaTransacao]
  # Guarda: uma transação de empréstimo dentro de um grupo de transações entre ledgers. A
  # liberação entre ledgers não é contada: o filtro só deixa passar a transação aprovada, e o
  # cálculo "liberacaoEntreLedgers" não aceita essa situação. Com uma linha, a geração recusa
  # e a mensagem nomeia esta consulta.
  - name: liberacoes_entre_ledgers_b
    description: As transações de empréstimo do trimestre dentro de um grupo entre ledgers. Com
      uma linha, a geração recusa.
    dataSource: midaz_transaction
    table: transaction
    derive:
      - {as: mes, from: created_at, apply: month}
    compute:
      - as: liberacaoEntreLedgers
        case: {column: status, when: {NOTED: {constant: "0"}}, otherwise: refuse}
    filters:
      - {field: status, operator: eq, values: [APPROVED]}
      - {field: deleted_at, operator: isNull}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: group_id, operator: notNull}
      - {field: route_id, operator: in, values: [{query: rotas_de_emprestimo_b, column: entity_id}]}
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    aggregate:
      groupBy: [mes]
      measures:
        - {as: liberacoesEntreLedgers, fn: count, of: id}
  # Primeiro passo do valor: só as junções, porque uma composição calcula antes de juntar.
  - name: liberacoes_com_papel_b
    from: liberacoes_lidas_b
    join:
      - query: papel_da_perna_b
        match: {route_id: rotaOperacao}
      - query: rotas_de_emprestimo_b
        match: {rotaTransacao: entity_id}
      - query: liberacoes_entre_ledgers_b
        match: {mes: mes}
  # Segundo passo: a retenção não soma na liberação líquida.
  - name: liberacoes_sem_retencao_b
    from: liberacoes_com_papel_b
    compute:
      - as: valorSemRetencao
        case: {column: papel, when: {retencao: {constant: "0"}}, otherwise: {column: amount}}
  # Terceiro passo: o crédito já traz a retenção. Com `bruto`, todo crédito; com `liquido`, sem
  # a retenção.
  - name: liberacoes_b
    from: liberacoes_sem_retencao_b
    compute:
      - as: valorDaLiberacao
        case:
          column: metadata.cadoc6209Emprestimo
          when:
            bruto: {column: amount}
            liquido: {column: valorSemRetencao}
          otherwise: refuse
  # O 08 do trimestre: uma transação conta uma vez, qualquer que seja o número de pernas.
  - name: liberacoes_trimestre_b
    description: As liberações de empréstimo do trimestre, no produto 08.
    from: liberacoes_b
    compute:
      - as: produto
        case:
          column: metadata.cadoc6209Emprestimo
          when: {bruto: {constant: "08"}, liquido: {constant: "08"}}
          otherwise: refuse
      - as: canal
        case:
          column: rotaTransacao
          when:
            "00000000-0000-4000-8000-00000000a001": {constant: "01"}
            "00000000-0000-4000-8000-00000000a002": {constant: "03"}
          otherwise: refuse
    aggregate:
      groupBy: [canal, produto]
      measures:
        - {as: quantidade, fn: countDistinct, of: transaction_id}
        - {as: valor, fn: sum, of: valorDaLiberacao}
  # As pernas de tarifa contam pela data de cada lançamento, com sinal: a cobrança soma, a
  # devolução subtrai (M 6.5.6). Por isso entram também as transações desfeitas e os estornos,
  # e as pernas FEE_SETTLEMENT e FEE_REFUND; não há anti-junção do estorno. Colunas congeladas:
  # `mes`, `route_id`, `type`, `direction`, `linhas` e `valor`. A instituição lê esta consulta na
  # prévia, por isso os nomes não mudam.
  - name: lancamentos_de_tarifa_b
    description: As pernas do trimestre por rota de operação, com os estornos e as dívidas de
      tarifa.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns: {situacao: status}
        type: inner
    derive:
      - {as: mes, from: created_at, apply: month}
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: balance_affected, operator: eq, values: [true]}
      - {field: asset_code, operator: eq, values: [BRL]}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: situacao, operator: eq, values: [APPROVED]}
      - {field: type, operator: nin, values: [ON_HOLD, RELEASE, BLOCK, UNBLOCK, OVERDRAFT]}
      - {field: route_id, operator: notNull}
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    aggregate:
      groupBy: [mes, route_id, type, direction]
      measures:
        - {as: linhas, fn: count, of: id}
        - {as: valor, fn: sum, of: amount}
  # Guarda: um lançamento do trimestre sem rota de operação para a geração. A consulta guarda
  # só as pernas sem rota (fora a conta externa, cuja perna de ponte entre ledgers não tem rota
  # num ledger que não valida rotas; a outra perna da mesma transação é sempre conferida, e a
  # conta externa fora de um grupo é conferida na guarda seguinte). Todo lançamento que ela guarda
  # é da transação aprovada, e o cálculo "semRota" não aceita essa situação: a geração
  # recusa e a mensagem nomeia esta consulta.
  - name: lancamentos_sem_rota_b
    description: Os lançamentos do trimestre sem rota de operação. Com uma linha, a geração
      recusa.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns: {situacao: status}
        type: inner
    derive:
      - {as: mes, from: created_at, apply: month}
    compute:
      - as: semRota
        case: {column: situacao, when: {NOTED: {constant: "0"}}, otherwise: refuse}
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: balance_affected, operator: eq, values: [true]}
      - {field: asset_code, operator: eq, values: [BRL]}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: situacao, operator: eq, values: [APPROVED]}
      - {field: type, operator: nin, values: [ON_HOLD, RELEASE, BLOCK, UNBLOCK, OVERDRAFT]}
      - {field: route_id, operator: isNull}
      - {field: account_alias, operator: nin, values: ["@external/BRL"]}
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    aggregate:
      groupBy: [mes]
      measures:
        - {as: pernasSemRota, fn: count, of: id}
  # Guarda: a perna da conta externa sem rota e fora de um grupo de transações entre ledgers para
  # a geração, do mesmo modo. A perna de ponte de um grupo não recusa: ela só fica sem rota num
  # ledger que não valida rotas. Ela é junta em `partes_da_rota_b`: protege o TRANSOPA (o crédito
  # do Pix enviado), não a tarifa.
  - name: pernas_externas_sem_rota_b
    description: As pernas da conta externa sem rota, fora de um grupo de transações entre
      ledgers. Com uma linha, a geração recusa.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns: {situacao: status, grupo: group_id}
        type: inner
    derive:
      - {as: mes, from: created_at, apply: month}
    compute:
      - as: externaSemRota
        case: {column: situacao, when: {NOTED: {constant: "0"}}, otherwise: refuse}
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: balance_affected, operator: eq, values: [true]}
      - {field: asset_code, operator: eq, values: [BRL]}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: situacao, operator: eq, values: [APPROVED]}
      - {field: type, operator: nin, values: [ON_HOLD, RELEASE, BLOCK, UNBLOCK, OVERDRAFT]}
      - {field: route_id, operator: isNull}
      - {field: account_alias, operator: eq, values: ["@external/BRL"]}
      - {field: grupo, operator: isNull}
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    aggregate:
      groupBy: [mes]
      measures:
        - {as: pernasExternasSemRota, fn: count, of: id}
  # ---------------------------------------------------------------- a tabela de classificação
  - name: papel_da_perna_b
    from: pernas_classificadas_b
    compute:
      - as: rotaOperacao
        case: {column: entity_id, when: {"-": {column: entity_id}}, otherwise: {column: entity_id}}
      - as: papel
        case:
          column: metadata.cadoc6209Papel
          when:
            principal:
              constant: principal
            retencao:
              constant: retencao
            tarifa:
              constant: tarifa
            fora:
              constant: fora
          otherwise: refuse
    aggregate:
      groupBy: [rotaOperacao, papel]
      measures:
        - {as: rotasComPapel, fn: count, of: rotaOperacao}
  - name: lancamentos_classificados_b
    from: lancamentos_b
    join:
      - query: rotas_classificadas_b
        match: {rotaTransacao: entity_id}
      - query: papel_da_perna_b
        match: {route_id: rotaOperacao}
      - query: lancamentos_sem_rota_b
        match: {mes: mes}
  # A guarda da perna externa sem rota entra aqui, no caminho que todo produto do TRANSOPA lê: o
  # crédito da conta externa sem rota é o `principal` de um Pix enviado, e `lancamentos_b`
  # (`route_id` não nulo) o deixaria cair sem aviso. Nenhum `compute` desta composição lê coluna
  # da guarda, e `lancamentos_classificados_b` já junta a outra guarda por `{mes: mes}`: cada
  # composição junta uma só.
  - name: partes_da_rota_b
    from: lancamentos_classificados_b
    join:
      - query: pernas_externas_sem_rota_b
        match: {mes: mes}
    compute:
      - as: produtoDaRota
        case:
          column: metadata.cadoc6209Produto
          when:
            "01": {constant: "01"}
            "02": {constant: "02"}
            "03": {constant: "03"}
            "04": {constant: "04"}
            "06": {constant: "06"}
            "09": {constant: "09"}
            "10": {constant: "10"}
            fora: {constant: fora}
          otherwise: refuse
      - as: operacaoDaRota
        case:
          column: metadata.cadoc6209Operacao
          when:
            "01": {constant: "01"}
            "02": {constant: "02"}
            "03": {constant: "03"}
            "04": {constant: "04"}
            "05": {constant: "05"}
            "06": {constant: "06"}
            "07": {constant: "07"}
            "08": {constant: "08"}
            "10": {constant: "10"}
            fora: {constant: fora}
          otherwise: refuse
      - as: emprestimoDaRota
        case:
          column: metadata.cadoc6209Emprestimo
          when:
            bruto: {constant: bruto}
            liquido: {constant: liquido}
            fora: {constant: fora}
          otherwise: refuse
      - as: seCredito
        case:
          column: direction
          when:
            credit:
              constant: principal
            debit:
              constant: fora
          otherwise: refuse
      # O companheiro OVERDRAFT completa o valor da perna e não é outra transação.
      - as: transacoesDaPerna
        case:
          column: type
          when:
            DEBIT:
              column: transacoes
            CREDIT:
              column: transacoes
            OVERDRAFT:
              constant: '0'
          otherwise: refuse
      - as: linhasDaPerna
        case:
          column: type
          when:
            DEBIT:
              column: linhas
            CREDIT:
              column: linhas
            OVERDRAFT:
              constant: '0'
          otherwise: refuse
  # Guarda: uma perna de tarifa numa transação de empréstimo recusa a geração. O empréstimo
  # não leva tarifa por perna. Lê `lancamentos_b` (sem FEE_SETTLEMENT nem FEE_REFUND). A linha que
  # o filtro deixa passa pelo cálculo, que não lista o papel `tarifa`: a geração recusa e a
  # mensagem nomeia esta consulta.
  - name: tarifas_em_emprestimo_b
    description: As pernas de tarifa em transações de empréstimo do trimestre. Com uma linha, a
      geração recusa.
    from: partes_da_rota_b
    filters:
      - {field: papel, operator: eq, values: [tarifa]}
      - {field: emprestimoDaRota, operator: in, values: [bruto, liquido]}
    compute:
      - as: tarifaEmLiberacao
        case:
          column: papel
          when:
            principal:
              constant: '0'
            retencao:
              constant: '0'
            fora:
              constant: '0'
          otherwise: refuse
    aggregate:
      groupBy: [mes]
      measures:
        - {as: tarifasEmLiberacao, fn: count, of: linhas}
  - name: partes_b
    from: partes_da_rota_b
    join:
      - query: tarifas_em_emprestimo_b
        match: {mes: mes}
    compute:
      - as: parte
        case:
          column: papel
          when:
            principal: {column: seCredito}
            retencao: {constant: fora}
            tarifa: {constant: fora}
            fora: {constant: fora}
          otherwise: refuse
  # ---------------------------------------------------------------- TRANSOPA
  - name: partes_por_produto_b
    from: partes_b
    compute:
      - as: produto
        case:
          column: parte
          when:
            principal:
              column: produtoDaRota
            fora:
              constant: fora
          otherwise: refuse
      - as: transacoesDoProduto
        case:
          column: parte
          when:
            principal:
              column: transacoesDaPerna
            fora:
              column: transacoesDaPerna
          otherwise: refuse
      - as: valorDoProduto
        case:
          column: parte
          when:
            principal:
              column: valor
            fora:
              column: valor
          otherwise: refuse
  - name: operacoes_por_perna_b
    from: partes_por_produto_b
    compute:
      # No produto 03, cada crédito é uma transação (nota 2 da TEC, M p.19; analogia nossa).
      - as: quantidadeDoProduto
        case:
          column: produto
          when:
            '03':
              column: linhasDaPerna
          otherwise:
            column: transacoesDoProduto
  - name: operacoes_por_mes_b
    from: operacoes_por_perna_b
      # Troque os valores da instituição pelos códigos do canal (01 a 08, 99). O `case` age só
      # nas linhas que o filtro de produto mantém. Valor que ele não lista para a geração e a
      # mensagem nomeia esta consulta e a coluna `rotaTransacao`.
    compute:
      - as: canal
        case:
          column: rotaTransacao
          when:
            "00000000-0000-4000-8000-00000000a001": {constant: "01"}
            "00000000-0000-4000-8000-00000000a002": {constant: "03"}
          otherwise: refuse
    filters:
      - {field: produto, operator: nin, values: [fora]}
    aggregate:
      groupBy: [canal, produto, mes]
      measures:
        - {as: quantidade, fn: sum, of: quantidadeDoProduto}
        - {as: valor, fn: sum, of: valorDoProduto}
  # As operações por mês, com o 08 do trimestre na abertura: o total do trimestre abre com as
  # liberações. O canal vai no `groupBy` (o mês fica por último: o total corrente anda pelo
  # mês) e no `match` da abertura. O console mostra uma consulta com `running` só para leitura:
  # grave este bloco pela API do mapeamento, nunca pelo editor.
  - name: operacoes_com_liberacoes_b
    from: operacoes_por_mes_b
    aggregate:
      groupBy: [canal, produto, mes]
      measures:
        - {as: quantidadeDoMes, fn: sum, of: quantidade}
        - {as: valorDoMes, fn: sum, of: valor}
      running:
        - as: quantidadeAcumulada
          of: quantidadeDoMes
          along: mes
          span:
            parameter: dataBase
            of: semester
          opening:
            query: liberacoes_trimestre_b
            match:
              canal: canal
              produto: produto
            column: quantidade
        - as: valorAcumulado
          of: valorDoMes
          along: mes
          span:
            parameter: dataBase
            of: semester
          opening:
            query: liberacoes_trimestre_b
            match:
              canal: canal
              produto: produto
            column: valor
  - name: operacoes_trimestre_b
    from: operacoes_com_liberacoes_b
    # O acesso ATM sai do canal de cada linha (M p.19): o canal 06 leva o código de acesso da
    # instituição, e todo outro canal leva 04. Troque `ESCREVA-O-ACESSO-ATM` pelo código da
    # instituição (01, 02 ou 03), uma vez só: um código para o canal 06 inteiro é leitura
    # nossa. A operação que a base lê no canal 06 já sai com esse código, e o declarado em
    # `operacoesDeclaradas` se soma a ela: declare lá só o que a base não lê, ou conta duas
    # vezes. Separar dois tipos que a base lê (01 e 03) é lacuna declarada: um `nin` na consulta
    # que lê o canal tira também as linhas das intrabancárias e, na leitura por metadata, para a
    # geração. Use um código só e leve a separação ao Banco Central. Enquanto o valor é o de
    # fábrica, a geração recusa a linha do canal 06; sem linha no canal 06 ela gera.
    compute:
      - as: acessoAtm
        case:
          column: canal
          when:
            "06": {constant: ESCREVA-O-ACESSO-ATM}
          otherwise: {constant: "04"}
    filters:
      - {field: mes, operator: eq, values: [{parameter: dataBase}]}
    aggregate:
      groupBy: [canal, acessoAtm, produto]
      measures:
        - {as: quantidade, fn: sum, of: quantidadeAcumulada}
        - {as: valor, fn: sum, of: valorAcumulado}
  # ---------------------------------------------------------------- USUREMOT
  # Quem usou o canal: o pagador de toda transação que conta (a perna de origem, DEBIT, da mesma
  # transação, sem filtro de data nela: o débito de uma operação em duas fases leva a data da
  # reserva) e a conta de cliente creditada pela perna `principal` de uma liberação de
  # empréstimo. A referência não lê o canal: `usuarios.canalRemoto` é lacuna, e o grão da
  # conta é só a conta. A transação conta pelo crédito da perna cuja rota de operação tem o
  # papel `principal`: a transação só de tarifa, a recebida e a de rota `fora` não fazem
  # ninguém usuário (como em `partes_por_produto_b`). O filtro `route_id nin
  # rotas_sem_papel_principal` exclui a perna de papel `retencao`, `tarifa` ou `fora` e mantém a
  # perna sem rota de operação: numa transferência entre ledgers, o crédito da parte de origem
  # é o da ponte, que não tem rota de operação num ledger que não valida rotas. As guardas de
  # `lancamentos_sem_rota_b` e de `pernas_externas_sem_rota_b` já recusam toda perna sem rota que
  # não seja a ponte de um grupo. O filtro `id nin` tira a perna que não é de ponte e usa a rota
  # de uma ponte de papel não principal. Num ledger que valida rotas ele não tira linha (o Midaz
  # recusa essa perna); fica para o ledger que não valida rotas. O papel não entra no `groupBy`: o
  # motor recusa agrupar por coluna que falta em alguma linha, e a ponte não tem rota.
  - name: uso_lido_b
    description: Os créditos do trimestre com a conta da perna de origem da mesma transação, por
      rota e mês.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns: {situacao: status, estornaDe: parent_transaction_id, rotaTransacao: route_id}
        type: inner
      - table: transaction  # anti-junção: esta transação foi desfeita?
        match: {transaction_id: parent_transaction_id}
        columns: {estornadaPor: parent_transaction_id}
      - table: operation
        match: {transaction_id: transaction_id}
        columns: {contaCliente: account_id, tipoOrigem: type, ladoOrigem: direction}
        type: inner
    derive:
      - {as: mes, from: created_at, apply: month}
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: balance_affected, operator: eq, values: [true]}
      - {field: asset_code, operator: eq, values: [BRL]}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: situacao, operator: eq, values: [APPROVED]}
      - {field: estornaDe, operator: isNull}
      - {field: estornadaPor, operator: isNull}
      - field: route_id
        operator: nin
        values:
        - query: rotas_sem_papel_principal_b
          column: entity_id
      - field: id
        operator: nin
        values:
        - query: pernas_comuns_em_rota_de_ponte_b
          column: id
        - query: pernas_externas_fora_de_grupo_em_rota_de_ponte_b
          column: id
      - {field: type, operator: eq, values: [CREDIT]}
      - {field: tipoOrigem, operator: eq, values: [DEBIT]}
      - {field: ladoOrigem, operator: eq, values: [debit]}
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    aggregate:
      groupBy: [contaCliente, rotaTransacao, mes]
      measures:
        - {as: transacoes, fn: countDistinct, of: transaction_id}
  # Primeiro passo: só a junção da rota, porque uma composição calcula antes de juntar.
  - name: uso_com_rota_b
    from: uso_lido_b
    join:
      - query: rotas_classificadas_b
        match: {rotaTransacao: entity_id}
  # Segundo passo: o produto da rota. A transação de produto `fora` (tarifa, Pix recebido) não
  # faz usuário.
  - name: uso_por_mes_b
    from: uso_com_rota_b
    compute:
      - as: produto
        case:
          column: metadata.cadoc6209Produto
          when:
            "01": {constant: "01"}
            "02": {constant: "02"}
            "03": {constant: "03"}
            "04": {constant: "04"}
            "06": {constant: "06"}
            "09": {constant: "09"}
            "10": {constant: "10"}
            fora: {constant: fora}
          otherwise: refuse
      - as: canal
        case:
          column: rotaTransacao
          when:
            "00000000-0000-4000-8000-00000000a001": {constant: "01"}
            "00000000-0000-4000-8000-00000000a002": {constant: "03"}
          otherwise: refuse
    filters:
      - {field: produto, operator: nin, values: [fora]}
    aggregate:
      groupBy: [contaCliente, canal, mes]
      measures:
        - {as: transacoesDoMes, fn: sum, of: transacoes}
  # A liberação de empréstimo: a conta de cliente creditada pela perna `principal`. A liberação
  # do Lender não credita conta de cliente e não faz usuário.
  - name: uso_de_liberacoes_b
    description: As contas de cliente creditadas pela perna principal das liberações do trimestre.
    from: liberacoes_b
    compute:
      - as: canal
        case:
          column: rotaTransacao
          when:
            "00000000-0000-4000-8000-00000000a001": {constant: "01"}
            "00000000-0000-4000-8000-00000000a002": {constant: "03"}
          otherwise: refuse
    filters:
      - {field: papel, operator: eq, values: [principal]}
    aggregate:
      groupBy: [account_id, canal]
      measures:
        - {as: transacoes, fn: countDistinct, of: transaction_id}
  # As contas por mês, com as liberações do trimestre na abertura, como a 09 e o 08.
  - name: uso_com_liberacoes_b
    from: uso_por_mes_b
    aggregate:
      groupBy: [contaCliente, canal, mes]
      measures:
        - {as: transacoesNoMes, fn: sum, of: transacoesDoMes}
      running:
        - as: transacoesAcumuladas
          of: transacoesNoMes
          along: mes
          span:
            parameter: dataBase
            of: semester
          opening:
            query: uso_de_liberacoes_b
            match:
              contaCliente: account_id
              canal: canal
            column: transacoes
  - name: uso_por_conta_b
    description: As contas que operaram no trimestre, uma linha por conta e canal.
    from: uso_com_liberacoes_b
    filters:
      - {field: mes, operator: eq, values: [{parameter: dataBase}]}
    aggregate:
      groupBy: [contaCliente, canal]
      measures:
        - {as: transacoes, fn: sum, of: transacoesAcumuladas}
  # Só as contas que operaram. O valor `tipoConta` é por TIPO de conta (um `case` sobre
  # `account.type`), nunca por conta: a instituição lista aqui cada tipo do seu razão, como
  # `cliente` ou `fora`. Até lá a geração recusa e nomeia esta consulta e a coluna `type`, sem
  # escrever o valor; a prévia de `tipos_de_conta` mostra os tipos. O Lender cria as contas de
  # natureza crédito com o tipo `deposit`. Se elas dividem o tipo `deposit` com as contas de
  # cliente, a instituição lista `deposit` como `cliente`, e uma conta do Lender que uma perna
  # contada alcança passa a ser lida como conta de cliente: sem titular, a geração recusa; com
  # titular, ela é contada. As prévias de `tipos_de_conta` e de `contas_sem_titular` mostram essas
  # contas.
  - name: contas_ativas_b
    description: A conta de quem operou; o tipo separa conta de cliente de conta da instituição.
      Tipo não listado recusa.
    dataSource: midaz_onboarding
    table: account
    filters:
      - field: id
        operator: in
        values:
        - query: uso_lido_b
          column: contaCliente
        - query: liberacoes_lidas_b
          column: account_id
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    compute:
      - as: tipoConta
        case:
          column: type
          when:
            external: {constant: fora}
          otherwise: refuse
    # Sem type: ele colidiria com o tipo do titular, que a consulta titular traz.
    select: [id, holder_id]
  - name: titular_b
    description: O titular de cada conta que operou, pelo cadastro do CRM.
    dataSource: plugin_crm
    table: holders
    filters:
      - {field: _id, operator: in, values: [{query: contas_ativas_b, column: holder_id}]}
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    select: [_id, type]
  # A conta sem holder_id e o titular fora do CRM chegam com type vazio: `pessoa` recusa.
  - name: uso_com_conta_b
    from: uso_por_conta_b
    join:
      - query: contas_ativas_b
        match: {contaCliente: id}
  - name: uso_com_titular_b
    from: uso_com_conta_b
    join:
      - query: titular_b
        match: {holder_id: _id}
  - name: usuarios_titulares_b
    from: uso_com_titular_b
    compute:
      - as: pessoa
        case:
          column: type
          when:
            NATURAL_PERSON: {constant: PF}
            LEGAL_PERSON: {constant: PJ}
          otherwise: refuse
      - as: canalRemoto
        case:
          column: canal
          when:
            "01": {constant: "mobile"}
            "02": {constant: "fora"}
            "03": {constant: "internet"}
            "04": {constant: "fora"}
            "05": {constant: "fora"}
            "06": {constant: "fora"}
            "07": {constant: "fora"}
            "08": {constant: "fora"}
            "99": {constant: "fora"}
          otherwise: refuse
    filters:
      - {field: tipoConta, operator: eq, values: [cliente]}
      - {field: canalRemoto, operator: nin, values: [fora]}
    aggregate:
      groupBy: [canalRemoto, pessoa]
      measures:
        - {as: quantidade, fn: count, of: contaCliente}
  # Conta conjunta: cada PRIMARY_HOLDER com vínculo no trimestre, menos o próprio titular, conta
  # uma vez por conta. Só diagnóstico e teto dos cotitulares declarados; não soma ao campo.
  - name: titulares_conjuntos_b
    description: Os titulares principais das contas conjuntas cujo vínculo começou até o fim do
      trimestre.
    dataSource: plugin_crm
    table: aliases
    expand: related_parties
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: type, operator: eq, values: [NATURAL_PERSON]}
      - {field: related_parties.role, operator: eq, values: [PRIMARY_HOLDER]}
      - field: related_parties.start_date
        operator: lt
        civilDate: true
        values:
        - parameter: dataBase
          at: end
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    select:
      - account_id
      - document
      - related_parties._id
      - related_parties.document
      - related_parties.role
  - name: vinculos_encerrados_b
    description: Os vínculos de cotitular encerrados antes do início do trimestre.
    dataSource: plugin_crm
    table: aliases
    expand: related_parties
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: related_parties.role, operator: eq, values: [PRIMARY_HOLDER]}
      - field: related_parties.end_date
        operator: lt
        civilDate: true
        values:
        - parameter: dataBase
          at: start
          of: quarter
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    select: [related_parties._id, related_parties.role]
  - name: vinculo_encerrado_antes_b
    from: vinculos_encerrados_b
    compute:
      - as: vinculo
        case:
          column: related_parties.role
          when:
            PRIMARY_HOLDER:
              column: related_parties._id
          otherwise:
            column: related_parties._id
    aggregate:
      groupBy: [vinculo]
      measures:
        - {as: encerrado, fn: count, of: vinculo}
  - name: vinculos_do_trimestre_b
    from: titulares_conjuntos_b
    join:
      - query: vinculo_encerrado_antes_b
        match: {related_parties._id: vinculo}
  - name: cotitular_por_conta_b
    from: vinculos_do_trimestre_b
    compute:
      - as: contaConjunta
        case:
          column: related_parties.role
          when:
            PRIMARY_HOLDER:
              column: account_id
          otherwise:
            column: account_id
      - as: pessoaDoVinculo
        case:
          column: related_parties.role
          when:
            PRIMARY_HOLDER:
              column: related_parties.document
          otherwise:
            column: related_parties.document
    filters:
      - {field: encerrado, operator: isNull}
      - {field: related_parties.document, operator: nin, values: [{column: document}]}
    aggregate:
      groupBy: [contaConjunta, pessoaDoVinculo]
      measures:
        - {as: vinculos, fn: count, of: contaConjunta}
  # O cotitular é sempre de pessoa física: a chave constante `PF` casa com `pessoa`. O canal vem
  # da conta.
  - name: cotitulares_por_canal_b
    from: cotitular_por_conta_b
    compute:
      - as: pessoaConjunta
        case: {column: contaConjunta, when: {"-": {constant: PF}}, otherwise: {constant: PF}}
    join:
      - query: uso_por_conta_b
        match: {contaConjunta: contaCliente}
        type: inner
    aggregate:
      groupBy: [canal, pessoaConjunta]
      measures:
        - {as: cotitulares, fn: count, of: pessoaDoVinculo}
  - name: usuarios_trimestre_b
    description: Os usuários do canal por tipo de pessoa, com o teto dos cotitulares do cadastro.
    from: usuarios_titulares_b
    join:
      - query: cotitulares_por_uso_b
        match: {canalRemoto: canalConjunto, pessoa: pessoaConjunta}
  # Leva o canal do cotitular ao acesso remoto, com os mesmos valores de `canalRemoto`.
  - name: cotitulares_por_uso_b
    from: cotitulares_por_canal_b
    compute:
      - as: canalConjunto
        case:
          column: canal
          when:
            "01": {constant: "mobile"}
            "02": {constant: "fora"}
            "03": {constant: "internet"}
            "04": {constant: "fora"}
            "05": {constant: "fora"}
            "06": {constant: "fora"}
            "07": {constant: "fora"}
            "08": {constant: "fora"}
            "99": {constant: "fora"}
          otherwise: refuse
    aggregate:
      groupBy: [canalConjunto, pessoaConjunta]
      measures:
        - {as: cotitulares, fn: sum, of: cotitulares}

datasets:
  operacoes:
    also:
      - from: {query: operacoes_trimestre_b}
        fields:
          produto: {from: query, column: produto}
          quantidade: {from: query, column: quantidade}
          valor: {from: query, column: valor}
          canal: {from: query, column: canal}
          acessoAtm: {from: query, column: acessoAtm}
  usuarios:
    also:
      - from: {query: usuarios_trimestre_b}
        fields:
          pessoa: {from: query, column: pessoa}
          quantidade: {from: query, column: quantidade}
          cotitulares: {from: query, column: cotitulares}
          canalRemoto: {from: query, column: canalRemoto}
```

**Bloco `conglomerado-canal-lender` (a líder usa a coluna e o bloco misto do Lender).**

```yaml
# bloco conglomerado-canal-lender
# Esta cópia segue a forma do canal da líder (canal-coluna + canal-lender): as consultas do canal
# da cópia e o `also` com `canal`, `acessoAtm` e `canalRemoto`. O `acessoAtm` sai da consulta da
# cópia, como o da líder: no canal 06 a cópia leva o código de acesso da instituição (o valor
# de fábrica, que a geração recusa, e que você troca), e fora dele 04. Os valores crus do canal,
# e os códigos que eles levam, são os do exemplo da forma: escreva os da empresa. A cópia das
# consultas da organização 00000000-0000-4000-8000-0000000000b0, para outra instituição
# autorizada do conglomerado, listada em `participantes`. O `also` de `operacoes` e de `usuarios`
# liga a cópia à líder; o OPEINTRA das outras instituições se declara em
# `intrabancariasDeclaradas`. Cada leitura de tabela traz o filtro `organization_id` da empresa,
# menos as tabelas que o escopo da instituição compartilha. Cada empresa a mais leva uma cópia
# como esta, com a organização dela e outro sufixo: são 50 consultas por empresa.
queries:
  # ---------------------------------------------------------------- classificação
  - name: rotas_classificadas_b
    description: O produto, a operação intrabancária e o tipo de empréstimo de cada rota de
      transação.
    dataSource: midaz_transaction_mongodb
    table: transactionroute
    select:
      - entity_id
      - metadata.cadoc6209Produto
      - metadata.cadoc6209Operacao
      - metadata.cadoc6209Emprestimo
  # Só as rotas de operação que uma perna do trimestre usa: uma rota sem uso não precisa de
  # chave.
  - name: pernas_classificadas_b
    description: O papel de cada rota de operação que uma perna do trimestre usa.
    dataSource: midaz_transaction_mongodb
    table: operationroute
    select: [entity_id, metadata.cadoc6209Papel]
    filters:
      - field: entity_id
        operator: in
        values:
        - query: lancamentos_b
          column: route_id
        - query: lancamentos_de_tarifa_b
          column: route_id
  # As rotas de operação que a perna de ponte de um grupo entre ledgers usa. Num ledger que valida
  # rotas, a ponte leva a rota `fora`; o crédito dela é o da parte de origem, e o pagador do grupo
  # conta no USUREMOT como se a ponte não tivesse rota (ledger que não valida rotas). Por isso a
  # lista seguinte não a leva.
  - name: rotas_de_ponte_b
    description: As rotas de operação das pernas de ponte (conta externa de um grupo) do
      trimestre.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns: {grupo: group_id}
        type: inner
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: route_id, operator: notNull}
      - {field: account_alias, operator: eq, values: ["@external/BRL"]}
      - {field: grupo, operator: notNull}
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    aggregate:
      groupBy: [route_id]
      measures:
        - {as: pernas, fn: count, of: id}
  # As rotas de operação cujo papel não é `principal`: o USUREMOT não conta o crédito delas.
  # Uma rota usada sem a chave `cadoc6209Papel` continua recusada em `papel_da_perna_b`; aqui ela
  # não entra na lista. A rota da perna de ponte de um grupo entre ledgers também não entra: o
  # pagador da ponte é usuário nos dois modos do ledger. A exceção é da perna, não da rota: as
  # três consultas seguintes tiram do uso a perna que não é de ponte e usa uma rota de ponte.
  - name: rotas_sem_papel_principal_b
    description: As rotas de operação de papel retenção, tarifa ou fora, cujo crédito não faz
      usuário.
    dataSource: midaz_transaction_mongodb
    table: operationroute
    select: [entity_id, metadata.cadoc6209Papel]
    filters:
      - {field: metadata.cadoc6209Papel, operator: in, values: [retencao, tarifa, fora]}
      - {field: entity_id, operator: nin, values: [{query: rotas_de_ponte_b, column: route_id}]}
  # As rotas de ponte cujo papel não é `principal`: são elas que a lista acima deixou de fora. A
  # perna que não é de ponte e usa uma delas não faz usuário; as duas consultas abaixo as leem
  # por perna. No Midaz, a rota de ponte não leva outro lançamento contábil e um ledger que
  # valida rotas recusa toda outra perna nela: ali as duas consultas abaixo não devolvem linha
  # (esta devolve a rota da ponte, que leva `fora`). Elas ficam para o ledger que não valida rotas,
  # onde outro crédito pode levar o id da rota da ponte.
  - name: rotas_de_ponte_sem_papel_principal_b
    description: As rotas de operação de ponte do trimestre cujo papel é retenção, tarifa ou
      fora.
    dataSource: midaz_transaction_mongodb
    table: operationroute
    select: [entity_id, metadata.cadoc6209Papel]
    filters:
      - {field: metadata.cadoc6209Papel, operator: in, values: [retencao, tarifa, fora]}
      - {field: entity_id, operator: in, values: [{query: rotas_de_ponte_b, column: route_id}]}
  - name: pernas_comuns_em_rota_de_ponte_b
    description: Os créditos do trimestre, de conta que não é a externa, numa rota de ponte de
      papel não principal.
    dataSource: midaz_transaction
    table: operation
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: type, operator: eq, values: [CREDIT]}
      - field: route_id
        operator: in
        values:
        - query: rotas_de_ponte_sem_papel_principal_b
          column: entity_id
      - {field: account_alias, operator: nin, values: ["@external/BRL"]}
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    select: [id]
  - name: pernas_externas_fora_de_grupo_em_rota_de_ponte_b
    description: Os créditos do trimestre da conta externa fora de um grupo, numa rota de ponte de
      papel não principal.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns: {grupo: group_id}
        type: inner
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: type, operator: eq, values: [CREDIT]}
      - field: route_id
        operator: in
        values:
        - query: rotas_de_ponte_sem_papel_principal_b
          column: entity_id
      - {field: account_alias, operator: eq, values: ["@external/BRL"]}
      - {field: grupo, operator: isNull}
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    select: [id]
  # As rotas de transação dos empréstimos (bruto ou liquido). Este filtro só separa as
  # transações de empréstimo: uma rota usada que não tem a chave continua recusada em
  # `partes_da_rota_b`.
  - name: rotas_de_emprestimo_b
    description: As rotas de transação classificadas como empréstimo, bruto ou liquido.
    dataSource: midaz_transaction_mongodb
    table: transactionroute
    select: [entity_id, metadata.cadoc6209Emprestimo]
    filters:
      - {field: metadata.cadoc6209Emprestimo, operator: in, values: [bruto, liquido]}
  # ---------------------------------------------------------------- razão
  # Só a transação aprovada que não desfaz outra nem foi desfeita. O valor cru do canal está em
  # `transaction.sub_type` (minúscula). Se a instituição o grava em `transaction.scheme`
  # (maiúscula), troque `sub_type` por `scheme` aqui, em `uso_lido_b` (as duas leituras da coluna;
  # `liberacoes_lidas_b` lê a metadata) e escreva os valores em maiúscula no `case` de
  # `lancamentos_b`, de `uso_lido_b`, de `operacoes_por_mes_b` e de `uso_por_mes_b`. No de
  # `liberacoes_lidas_b`, de `liberacoes_trimestre_b` e de `uso_de_liberacoes_b` valem os valores da
  # metadata. O razão leva o canal preenchido, sem código: a tarifa e o Pix recebido não têm
  # canal e precisam gerar.
  - name: lancamentos_b
    description: Os lançamentos do trimestre, somados por rota.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns:
          situacao: status
          estornaDe: parent_transaction_id
          rotaTransacao: route_id
          canalCru: sub_type
        type: inner
      - table: transaction  # anti-junção: esta transação foi desfeita?
        match: {transaction_id: parent_transaction_id}
        columns: {estornadaPor: parent_transaction_id}  # nunca {estornadaPor: id}: 38 s contra 6 s
    derive:
      - {as: mes, from: created_at, apply: month}
      # Preenche o canal antes do agrupamento: `sub_type` e `scheme` podem ser nulos, e o
      # agrupamento do motor recusa chave de grupo vazia. O valor que a instituição lista fica, e
      # o vazio ou o não listado vira `semCanal`. Escreva aqui os mesmos valores do `case` do
      # código: ele recusa `semCanal`, só nas linhas de produto; a tarifa e o Pix recebido geram
      # sem canal. Esta leitura não mapeia código nenhum.
    compute:
      - as: canalBruto
        case:
          column: canalCru
          when:
            "app": {column: canalCru}
            "internet": {column: canalCru}
          otherwise: {constant: semCanal}
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: balance_affected, operator: eq, values: [true]}
      - {field: asset_code, operator: eq, values: [BRL]}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: situacao, operator: eq, values: [APPROVED]}
      - field: type
        operator: nin
        values:
        - ON_HOLD
        - RELEASE
        - BLOCK
        - UNBLOCK
        - FEE_SETTLEMENT
        - FEE_REFUND
      - {field: route_id, operator: notNull}
      - {field: estornaDe, operator: isNull}
      - {field: estornadaPor, operator: isNull}
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    aggregate:
      groupBy: [mes, rotaTransacao, route_id, canalBruto, type, direction]
      measures:
        - {as: transacoes, fn: countDistinct, of: transaction_id}
        - {as: linhas, fn: count, of: id}
        - {as: valor, fn: sum, of: amount}
  # Preenche o canal de toda linha: o valor que a instituição lista fica, e o canal vazio ou que
  # ela não lista vira `semCanal`. Troque os valores pelos mesmos do `case` do código (a lista é
  # a mesma). O `case` do código, depois do filtro de produto, recusa `semCanal`; fora dele a
  # tarifa e o Pix recebido seguem sem canal.
  - name: liberacoes_lidas_b
    description: As pernas de crédito das transações de empréstimo do trimestre, com o canal
      preenchido.
    from: liberacoes_com_canal_b
    compute:
      - as: canalBruto
        case:
          column: canalCru
          when:
            "app": {column: canalCru}
            "internet": {column: canalCru}
          otherwise: {constant: semCanal}
  # Guarda: uma transação de empréstimo dentro de um grupo de transações entre ledgers. A
  # liberação entre ledgers não é contada: o filtro só deixa passar a transação aprovada, e o
  # cálculo "liberacaoEntreLedgers" não aceita essa situação. Com uma linha, a geração recusa
  # e a mensagem nomeia esta consulta.
  - name: liberacoes_entre_ledgers_b
    description: As transações de empréstimo do trimestre dentro de um grupo entre ledgers. Com
      uma linha, a geração recusa.
    dataSource: midaz_transaction
    table: transaction
    derive:
      - {as: mes, from: created_at, apply: month}
    compute:
      - as: liberacaoEntreLedgers
        case: {column: status, when: {NOTED: {constant: "0"}}, otherwise: refuse}
    filters:
      - {field: status, operator: eq, values: [APPROVED]}
      - {field: deleted_at, operator: isNull}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: group_id, operator: notNull}
      - {field: route_id, operator: in, values: [{query: rotas_de_emprestimo_b, column: entity_id}]}
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    aggregate:
      groupBy: [mes]
      measures:
        - {as: liberacoesEntreLedgers, fn: count, of: id}
  # Primeiro passo do valor: só as junções, porque uma composição calcula antes de juntar.
  - name: liberacoes_com_papel_b
    from: liberacoes_lidas_b
    join:
      - query: papel_da_perna_b
        match: {route_id: rotaOperacao}
      - query: rotas_de_emprestimo_b
        match: {rotaTransacao: entity_id}
      - query: liberacoes_entre_ledgers_b
        match: {mes: mes}
  # Segundo passo: a retenção não soma na liberação líquida.
  - name: liberacoes_sem_retencao_b
    from: liberacoes_com_papel_b
    compute:
      - as: valorSemRetencao
        case: {column: papel, when: {retencao: {constant: "0"}}, otherwise: {column: amount}}
  # Terceiro passo: o crédito já traz a retenção. Com `bruto`, todo crédito; com `liquido`, sem
  # a retenção.
  - name: liberacoes_b
    from: liberacoes_sem_retencao_b
    compute:
      - as: valorDaLiberacao
        case:
          column: metadata.cadoc6209Emprestimo
          when:
            bruto: {column: amount}
            liquido: {column: valorSemRetencao}
          otherwise: refuse
  # O 08 do trimestre: uma transação conta uma vez, qualquer que seja o número de pernas.
  - name: liberacoes_trimestre_b
    description: As liberações de empréstimo do trimestre, no produto 08.
    from: liberacoes_b
    compute:
      - as: produto
        case:
          column: metadata.cadoc6209Emprestimo
          when: {bruto: {constant: "08"}, liquido: {constant: "08"}}
          otherwise: refuse
      - as: canal
        case:
          column: canalBruto
          when:
            "app": {constant: "01"}
            "internet": {constant: "03"}
          otherwise: refuse
    aggregate:
      groupBy: [canal, produto]
      measures:
        - {as: quantidade, fn: countDistinct, of: transaction_id}
        - {as: valor, fn: sum, of: valorDaLiberacao}
  # As pernas de tarifa contam pela data de cada lançamento, com sinal: a cobrança soma, a
  # devolução subtrai (M 6.5.6). Por isso entram também as transações desfeitas e os estornos,
  # e as pernas FEE_SETTLEMENT e FEE_REFUND; não há anti-junção do estorno. Colunas congeladas:
  # `mes`, `route_id`, `type`, `direction`, `linhas` e `valor`. A instituição lê esta consulta na
  # prévia, por isso os nomes não mudam.
  - name: lancamentos_de_tarifa_b
    description: As pernas do trimestre por rota de operação, com os estornos e as dívidas de
      tarifa.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns: {situacao: status}
        type: inner
    derive:
      - {as: mes, from: created_at, apply: month}
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: balance_affected, operator: eq, values: [true]}
      - {field: asset_code, operator: eq, values: [BRL]}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: situacao, operator: eq, values: [APPROVED]}
      - {field: type, operator: nin, values: [ON_HOLD, RELEASE, BLOCK, UNBLOCK, OVERDRAFT]}
      - {field: route_id, operator: notNull}
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    aggregate:
      groupBy: [mes, route_id, type, direction]
      measures:
        - {as: linhas, fn: count, of: id}
        - {as: valor, fn: sum, of: amount}
  # Guarda: um lançamento do trimestre sem rota de operação para a geração. A consulta guarda
  # só as pernas sem rota (fora a conta externa, cuja perna de ponte entre ledgers não tem rota
  # num ledger que não valida rotas; a outra perna da mesma transação é sempre conferida, e a
  # conta externa fora de um grupo é conferida na guarda seguinte). Todo lançamento que ela guarda
  # é da transação aprovada, e o cálculo "semRota" não aceita essa situação: a geração
  # recusa e a mensagem nomeia esta consulta.
  - name: lancamentos_sem_rota_b
    description: Os lançamentos do trimestre sem rota de operação. Com uma linha, a geração
      recusa.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns: {situacao: status}
        type: inner
    derive:
      - {as: mes, from: created_at, apply: month}
    compute:
      - as: semRota
        case: {column: situacao, when: {NOTED: {constant: "0"}}, otherwise: refuse}
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: balance_affected, operator: eq, values: [true]}
      - {field: asset_code, operator: eq, values: [BRL]}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: situacao, operator: eq, values: [APPROVED]}
      - {field: type, operator: nin, values: [ON_HOLD, RELEASE, BLOCK, UNBLOCK, OVERDRAFT]}
      - {field: route_id, operator: isNull}
      - {field: account_alias, operator: nin, values: ["@external/BRL"]}
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    aggregate:
      groupBy: [mes]
      measures:
        - {as: pernasSemRota, fn: count, of: id}
  # Guarda: a perna da conta externa sem rota e fora de um grupo de transações entre ledgers para
  # a geração, do mesmo modo. A perna de ponte de um grupo não recusa: ela só fica sem rota num
  # ledger que não valida rotas. Ela é junta em `partes_da_rota_b`: protege o TRANSOPA (o crédito
  # do Pix enviado), não a tarifa.
  - name: pernas_externas_sem_rota_b
    description: As pernas da conta externa sem rota, fora de um grupo de transações entre
      ledgers. Com uma linha, a geração recusa.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns: {situacao: status, grupo: group_id}
        type: inner
    derive:
      - {as: mes, from: created_at, apply: month}
    compute:
      - as: externaSemRota
        case: {column: situacao, when: {NOTED: {constant: "0"}}, otherwise: refuse}
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: balance_affected, operator: eq, values: [true]}
      - {field: asset_code, operator: eq, values: [BRL]}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: situacao, operator: eq, values: [APPROVED]}
      - {field: type, operator: nin, values: [ON_HOLD, RELEASE, BLOCK, UNBLOCK, OVERDRAFT]}
      - {field: route_id, operator: isNull}
      - {field: account_alias, operator: eq, values: ["@external/BRL"]}
      - {field: grupo, operator: isNull}
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    aggregate:
      groupBy: [mes]
      measures:
        - {as: pernasExternasSemRota, fn: count, of: id}
  # ---------------------------------------------------------------- a tabela de classificação
  - name: papel_da_perna_b
    from: pernas_classificadas_b
    compute:
      - as: rotaOperacao
        case: {column: entity_id, when: {"-": {column: entity_id}}, otherwise: {column: entity_id}}
      - as: papel
        case:
          column: metadata.cadoc6209Papel
          when:
            principal:
              constant: principal
            retencao:
              constant: retencao
            tarifa:
              constant: tarifa
            fora:
              constant: fora
          otherwise: refuse
    aggregate:
      groupBy: [rotaOperacao, papel]
      measures:
        - {as: rotasComPapel, fn: count, of: rotaOperacao}
  - name: lancamentos_classificados_b
    from: lancamentos_b
    join:
      - query: rotas_classificadas_b
        match: {rotaTransacao: entity_id}
      - query: papel_da_perna_b
        match: {route_id: rotaOperacao}
      - query: lancamentos_sem_rota_b
        match: {mes: mes}
  # A guarda da perna externa sem rota entra aqui, no caminho que todo produto do TRANSOPA lê: o
  # crédito da conta externa sem rota é o `principal` de um Pix enviado, e `lancamentos_b`
  # (`route_id` não nulo) o deixaria cair sem aviso. Nenhum `compute` desta composição lê coluna
  # da guarda, e `lancamentos_classificados_b` já junta a outra guarda por `{mes: mes}`: cada
  # composição junta uma só.
  - name: partes_da_rota_b
    from: lancamentos_classificados_b
    join:
      - query: pernas_externas_sem_rota_b
        match: {mes: mes}
    compute:
      - as: produtoDaRota
        case:
          column: metadata.cadoc6209Produto
          when:
            "01": {constant: "01"}
            "02": {constant: "02"}
            "03": {constant: "03"}
            "04": {constant: "04"}
            "06": {constant: "06"}
            "09": {constant: "09"}
            "10": {constant: "10"}
            fora: {constant: fora}
          otherwise: refuse
      - as: operacaoDaRota
        case:
          column: metadata.cadoc6209Operacao
          when:
            "01": {constant: "01"}
            "02": {constant: "02"}
            "03": {constant: "03"}
            "04": {constant: "04"}
            "05": {constant: "05"}
            "06": {constant: "06"}
            "07": {constant: "07"}
            "08": {constant: "08"}
            "10": {constant: "10"}
            fora: {constant: fora}
          otherwise: refuse
      - as: emprestimoDaRota
        case:
          column: metadata.cadoc6209Emprestimo
          when:
            bruto: {constant: bruto}
            liquido: {constant: liquido}
            fora: {constant: fora}
          otherwise: refuse
      - as: seCredito
        case:
          column: direction
          when:
            credit:
              constant: principal
            debit:
              constant: fora
          otherwise: refuse
      # O companheiro OVERDRAFT completa o valor da perna e não é outra transação.
      - as: transacoesDaPerna
        case:
          column: type
          when:
            DEBIT:
              column: transacoes
            CREDIT:
              column: transacoes
            OVERDRAFT:
              constant: '0'
          otherwise: refuse
      - as: linhasDaPerna
        case:
          column: type
          when:
            DEBIT:
              column: linhas
            CREDIT:
              column: linhas
            OVERDRAFT:
              constant: '0'
          otherwise: refuse
  # Guarda: uma perna de tarifa numa transação de empréstimo recusa a geração. O empréstimo
  # não leva tarifa por perna. Lê `lancamentos_b` (sem FEE_SETTLEMENT nem FEE_REFUND). A linha que
  # o filtro deixa passa pelo cálculo, que não lista o papel `tarifa`: a geração recusa e a
  # mensagem nomeia esta consulta.
  - name: tarifas_em_emprestimo_b
    description: As pernas de tarifa em transações de empréstimo do trimestre. Com uma linha, a
      geração recusa.
    from: partes_da_rota_b
    filters:
      - {field: papel, operator: eq, values: [tarifa]}
      - {field: emprestimoDaRota, operator: in, values: [bruto, liquido]}
    compute:
      - as: tarifaEmLiberacao
        case:
          column: papel
          when:
            principal:
              constant: '0'
            retencao:
              constant: '0'
            fora:
              constant: '0'
          otherwise: refuse
    aggregate:
      groupBy: [mes]
      measures:
        - {as: tarifasEmLiberacao, fn: count, of: linhas}
  - name: partes_b
    from: partes_da_rota_b
    join:
      - query: tarifas_em_emprestimo_b
        match: {mes: mes}
    compute:
      - as: parte
        case:
          column: papel
          when:
            principal: {column: seCredito}
            retencao: {constant: fora}
            tarifa: {constant: fora}
            fora: {constant: fora}
          otherwise: refuse
  # ---------------------------------------------------------------- TRANSOPA
  - name: partes_por_produto_b
    from: partes_b
    compute:
      - as: produto
        case:
          column: parte
          when:
            principal:
              column: produtoDaRota
            fora:
              constant: fora
          otherwise: refuse
      - as: transacoesDoProduto
        case:
          column: parte
          when:
            principal:
              column: transacoesDaPerna
            fora:
              column: transacoesDaPerna
          otherwise: refuse
      - as: valorDoProduto
        case:
          column: parte
          when:
            principal:
              column: valor
            fora:
              column: valor
          otherwise: refuse
  - name: operacoes_por_perna_b
    from: partes_por_produto_b
    compute:
      # No produto 03, cada crédito é uma transação (nota 2 da TEC, M p.19; analogia nossa).
      - as: quantidadeDoProduto
        case:
          column: produto
          when:
            '03':
              column: linhasDaPerna
          otherwise:
            column: transacoesDoProduto
  - name: operacoes_por_mes_b
    from: operacoes_por_perna_b
      # Troque os valores da instituição pelos códigos do canal (01 a 08, 99). O `case` age só
      # nas linhas que o filtro de produto mantém. Valor que ele não lista para a geração e a
      # mensagem nomeia esta consulta e a coluna `canalBruto`.
    compute:
      - as: canal
        case:
          column: canalBruto
          when:
            "app": {constant: "01"}
            "internet": {constant: "03"}
          otherwise: refuse
    filters:
      - {field: produto, operator: nin, values: [fora]}
    aggregate:
      groupBy: [canal, produto, mes]
      measures:
        - {as: quantidade, fn: sum, of: quantidadeDoProduto}
        - {as: valor, fn: sum, of: valorDoProduto}
  # As operações por mês, com o 08 do trimestre na abertura: o total do trimestre abre com as
  # liberações. O canal vai no `groupBy` (o mês fica por último: o total corrente anda pelo
  # mês) e no `match` da abertura. O console mostra uma consulta com `running` só para leitura:
  # grave este bloco pela API do mapeamento, nunca pelo editor.
  - name: operacoes_com_liberacoes_b
    from: operacoes_por_mes_b
    aggregate:
      groupBy: [canal, produto, mes]
      measures:
        - {as: quantidadeDoMes, fn: sum, of: quantidade}
        - {as: valorDoMes, fn: sum, of: valor}
      running:
        - as: quantidadeAcumulada
          of: quantidadeDoMes
          along: mes
          span:
            parameter: dataBase
            of: semester
          opening:
            query: liberacoes_trimestre_b
            match:
              canal: canal
              produto: produto
            column: quantidade
        - as: valorAcumulado
          of: valorDoMes
          along: mes
          span:
            parameter: dataBase
            of: semester
          opening:
            query: liberacoes_trimestre_b
            match:
              canal: canal
              produto: produto
            column: valor
  - name: operacoes_trimestre_b
    from: operacoes_com_liberacoes_b
    # O acesso ATM sai do canal de cada linha (M p.19): o canal 06 leva o código de acesso da
    # instituição, e todo outro canal leva 04. Troque `ESCREVA-O-ACESSO-ATM` pelo código da
    # instituição (01, 02 ou 03), uma vez só: um código para o canal 06 inteiro é leitura
    # nossa. A operação que a base lê no canal 06 já sai com esse código, e o declarado em
    # `operacoesDeclaradas` se soma a ela: declare lá só o que a base não lê, ou conta duas
    # vezes. Separar dois tipos que a base lê (01 e 03) é lacuna declarada: um `nin` na consulta
    # que lê o canal tira também as linhas das intrabancárias e, na leitura por metadata, para a
    # geração. Use um código só e leve a separação ao Banco Central. Enquanto o valor é o de
    # fábrica, a geração recusa a linha do canal 06; sem linha no canal 06 ela gera.
    compute:
      - as: acessoAtm
        case:
          column: canal
          when:
            "06": {constant: ESCREVA-O-ACESSO-ATM}
          otherwise: {constant: "04"}
    filters:
      - {field: mes, operator: eq, values: [{parameter: dataBase}]}
    aggregate:
      groupBy: [canal, acessoAtm, produto]
      measures:
        - {as: quantidade, fn: sum, of: quantidadeAcumulada}
        - {as: valor, fn: sum, of: valorAcumulado}
  # ---------------------------------------------------------------- USUREMOT
  # Quem usou o canal: o pagador de toda transação que conta (a perna de origem, DEBIT, da mesma
  # transação, sem filtro de data nela: o débito de uma operação em duas fases leva a data da
  # reserva) e a conta de cliente creditada pela perna `principal` de uma liberação de
  # empréstimo. O canal preenchido entra aqui, como em `lancamentos_b`; o `case` do código fica em
  # `uso_por_mes_b`. A transação conta pelo crédito da perna cuja rota de operação tem o papel
  # `principal`: a transação só de tarifa, a recebida e a de rota `fora` não fazem ninguém
  # usuário (como em `partes_por_produto_b`). O filtro `route_id nin rotas_sem_papel_principal`
  # exclui a perna de papel `retencao`, `tarifa` ou `fora` e mantém a perna sem rota de operação:
  # numa transferência entre ledgers, o crédito da parte de origem é o da ponte, que não tem
  # rota de operação num ledger que não valida rotas. As guardas de `lancamentos_sem_rota_b` e de
  # `pernas_externas_sem_rota_b` já recusam toda perna sem rota que não seja a ponte de um grupo.
  # O filtro `id nin` tira a perna que não é de ponte e usa a rota de uma ponte de papel não
  # principal. Num ledger que valida rotas ele não tira linha (o Midaz recusa essa perna); fica
  # para o ledger que não valida rotas. O papel não entra no `groupBy`: o motor recusa agrupar por
  # coluna que falta em alguma linha, e a ponte não tem rota.
  - name: uso_lido_b
    description: Os créditos do trimestre com a conta da perna de origem da mesma transação, por
      rota e mês.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns:
          situacao: status
          estornaDe: parent_transaction_id
          rotaTransacao: route_id
          canalCru: sub_type
        type: inner
      - table: transaction  # anti-junção: esta transação foi desfeita?
        match: {transaction_id: parent_transaction_id}
        columns: {estornadaPor: parent_transaction_id}
      - table: operation
        match: {transaction_id: transaction_id}
        columns: {contaCliente: account_id, tipoOrigem: type, ladoOrigem: direction}
        type: inner
    derive:
      - {as: mes, from: created_at, apply: month}
      # Preenche o canal antes do agrupamento: `sub_type` e `scheme` podem ser nulos, e o
      # agrupamento do motor recusa chave de grupo vazia. O valor que a instituição lista fica, e
      # o vazio ou o não listado vira `semCanal`. Escreva aqui os mesmos valores do `case` do
      # código: ele recusa `semCanal`, só nas linhas de produto; a tarifa e o Pix recebido geram
      # sem canal. Esta leitura não mapeia código nenhum.
    compute:
      - as: canalBruto
        case:
          column: canalCru
          when:
            "app": {column: canalCru}
            "internet": {column: canalCru}
          otherwise: {constant: semCanal}
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: balance_affected, operator: eq, values: [true]}
      - {field: asset_code, operator: eq, values: [BRL]}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: situacao, operator: eq, values: [APPROVED]}
      - {field: estornaDe, operator: isNull}
      - {field: estornadaPor, operator: isNull}
      - field: route_id
        operator: nin
        values:
        - query: rotas_sem_papel_principal_b
          column: entity_id
      - field: id
        operator: nin
        values:
        - query: pernas_comuns_em_rota_de_ponte_b
          column: id
        - query: pernas_externas_fora_de_grupo_em_rota_de_ponte_b
          column: id
      - {field: type, operator: eq, values: [CREDIT]}
      - {field: tipoOrigem, operator: eq, values: [DEBIT]}
      - {field: ladoOrigem, operator: eq, values: [debit]}
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    aggregate:
      groupBy: [contaCliente, rotaTransacao, canalBruto, mes]
      measures:
        - {as: transacoes, fn: countDistinct, of: transaction_id}
  # Primeiro passo: só a junção da rota, porque uma composição calcula antes de juntar.
  - name: uso_com_rota_b
    from: uso_lido_b
    join:
      - query: rotas_classificadas_b
        match: {rotaTransacao: entity_id}
  # Segundo passo: o produto da rota. A transação de produto `fora` (tarifa, Pix recebido) não
  # faz usuário.
  - name: uso_por_mes_b
    from: uso_com_rota_b
    compute:
      - as: produto
        case:
          column: metadata.cadoc6209Produto
          when:
            "01": {constant: "01"}
            "02": {constant: "02"}
            "03": {constant: "03"}
            "04": {constant: "04"}
            "06": {constant: "06"}
            "09": {constant: "09"}
            "10": {constant: "10"}
            fora: {constant: fora}
          otherwise: refuse
      - as: canal
        case:
          column: canalBruto
          when:
            "app": {constant: "01"}
            "internet": {constant: "03"}
          otherwise: refuse
    filters:
      - {field: produto, operator: nin, values: [fora]}
    aggregate:
      groupBy: [contaCliente, canal, mes]
      measures:
        - {as: transacoesDoMes, fn: sum, of: transacoes}
  # A liberação de empréstimo: a conta de cliente creditada pela perna `principal`. A liberação
  # do Lender não credita conta de cliente e não faz usuário.
  - name: uso_de_liberacoes_b
    description: As contas de cliente creditadas pela perna principal das liberações do trimestre.
    from: liberacoes_b
    compute:
      - as: canal
        case:
          column: canalBruto
          when:
            "app": {constant: "01"}
            "internet": {constant: "03"}
          otherwise: refuse
    filters:
      - {field: papel, operator: eq, values: [principal]}
    aggregate:
      groupBy: [account_id, canal]
      measures:
        - {as: transacoes, fn: countDistinct, of: transaction_id}
  # As contas por mês, com as liberações do trimestre na abertura, como a 09 e o 08.
  - name: uso_com_liberacoes_b
    from: uso_por_mes_b
    aggregate:
      groupBy: [contaCliente, canal, mes]
      measures:
        - {as: transacoesNoMes, fn: sum, of: transacoesDoMes}
      running:
        - as: transacoesAcumuladas
          of: transacoesNoMes
          along: mes
          span:
            parameter: dataBase
            of: semester
          opening:
            query: uso_de_liberacoes_b
            match:
              contaCliente: account_id
              canal: canal
            column: transacoes
  - name: uso_por_conta_b
    description: As contas que operaram no trimestre, uma linha por conta e canal.
    from: uso_com_liberacoes_b
    filters:
      - {field: mes, operator: eq, values: [{parameter: dataBase}]}
    aggregate:
      groupBy: [contaCliente, canal]
      measures:
        - {as: transacoes, fn: sum, of: transacoesAcumuladas}
  # Só as contas que operaram. O valor `tipoConta` é por TIPO de conta (um `case` sobre
  # `account.type`), nunca por conta: a instituição lista aqui cada tipo do seu razão, como
  # `cliente` ou `fora`. Até lá a geração recusa e nomeia esta consulta e a coluna `type`, sem
  # escrever o valor; a prévia de `tipos_de_conta` mostra os tipos. O Lender cria as contas de
  # natureza crédito com o tipo `deposit`. Se elas dividem o tipo `deposit` com as contas de
  # cliente, a instituição lista `deposit` como `cliente`, e uma conta do Lender que uma perna
  # contada alcança passa a ser lida como conta de cliente: sem titular, a geração recusa; com
  # titular, ela é contada. As prévias de `tipos_de_conta` e de `contas_sem_titular` mostram essas
  # contas.
  - name: contas_ativas_b
    description: A conta de quem operou; o tipo separa conta de cliente de conta da instituição.
      Tipo não listado recusa.
    dataSource: midaz_onboarding
    table: account
    filters:
      - field: id
        operator: in
        values:
        - query: uso_lido_b
          column: contaCliente
        - query: liberacoes_por_transacao_b
          column: account_id
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    compute:
      - as: tipoConta
        case:
          column: type
          when:
            external: {constant: fora}
          otherwise: refuse
    # Sem type: ele colidiria com o tipo do titular, que a consulta titular traz.
    select: [id, holder_id]
  - name: titular_b
    description: O titular de cada conta que operou, pelo cadastro do CRM.
    dataSource: plugin_crm
    table: holders
    filters:
      - {field: _id, operator: in, values: [{query: contas_ativas_b, column: holder_id}]}
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    select: [_id, type]
  # A conta sem holder_id e o titular fora do CRM chegam com type vazio: `pessoa` recusa.
  - name: uso_com_conta_b
    from: uso_por_conta_b
    join:
      - query: contas_ativas_b
        match: {contaCliente: id}
  - name: uso_com_titular_b
    from: uso_com_conta_b
    join:
      - query: titular_b
        match: {holder_id: _id}
  - name: usuarios_titulares_b
    from: uso_com_titular_b
    compute:
      - as: pessoa
        case:
          column: type
          when:
            NATURAL_PERSON: {constant: PF}
            LEGAL_PERSON: {constant: PJ}
          otherwise: refuse
      - as: canalRemoto
        case:
          column: canal
          when:
            "01": {constant: "mobile"}
            "02": {constant: "fora"}
            "03": {constant: "internet"}
            "04": {constant: "fora"}
            "05": {constant: "fora"}
            "06": {constant: "fora"}
            "07": {constant: "fora"}
            "08": {constant: "fora"}
            "99": {constant: "fora"}
          otherwise: refuse
    filters:
      - {field: tipoConta, operator: eq, values: [cliente]}
      - {field: canalRemoto, operator: nin, values: [fora]}
    aggregate:
      groupBy: [canalRemoto, pessoa]
      measures:
        - {as: quantidade, fn: count, of: contaCliente}
  # Conta conjunta: cada PRIMARY_HOLDER com vínculo no trimestre, menos o próprio titular, conta
  # uma vez por conta. Só diagnóstico e teto dos cotitulares declarados; não soma ao campo.
  - name: titulares_conjuntos_b
    description: Os titulares principais das contas conjuntas cujo vínculo começou até o fim do
      trimestre.
    dataSource: plugin_crm
    table: aliases
    expand: related_parties
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: type, operator: eq, values: [NATURAL_PERSON]}
      - {field: related_parties.role, operator: eq, values: [PRIMARY_HOLDER]}
      - field: related_parties.start_date
        operator: lt
        civilDate: true
        values:
        - parameter: dataBase
          at: end
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    select:
      - account_id
      - document
      - related_parties._id
      - related_parties.document
      - related_parties.role
  - name: vinculos_encerrados_b
    description: Os vínculos de cotitular encerrados antes do início do trimestre.
    dataSource: plugin_crm
    table: aliases
    expand: related_parties
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: related_parties.role, operator: eq, values: [PRIMARY_HOLDER]}
      - field: related_parties.end_date
        operator: lt
        civilDate: true
        values:
        - parameter: dataBase
          at: start
          of: quarter
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    select: [related_parties._id, related_parties.role]
  - name: vinculo_encerrado_antes_b
    from: vinculos_encerrados_b
    compute:
      - as: vinculo
        case:
          column: related_parties.role
          when:
            PRIMARY_HOLDER:
              column: related_parties._id
          otherwise:
            column: related_parties._id
    aggregate:
      groupBy: [vinculo]
      measures:
        - {as: encerrado, fn: count, of: vinculo}
  - name: vinculos_do_trimestre_b
    from: titulares_conjuntos_b
    join:
      - query: vinculo_encerrado_antes_b
        match: {related_parties._id: vinculo}
  - name: cotitular_por_conta_b
    from: vinculos_do_trimestre_b
    compute:
      - as: contaConjunta
        case:
          column: related_parties.role
          when:
            PRIMARY_HOLDER:
              column: account_id
          otherwise:
            column: account_id
      - as: pessoaDoVinculo
        case:
          column: related_parties.role
          when:
            PRIMARY_HOLDER:
              column: related_parties.document
          otherwise:
            column: related_parties.document
    filters:
      - {field: encerrado, operator: isNull}
      - {field: related_parties.document, operator: nin, values: [{column: document}]}
    aggregate:
      groupBy: [contaConjunta, pessoaDoVinculo]
      measures:
        - {as: vinculos, fn: count, of: contaConjunta}
  # O cotitular é sempre de pessoa física: a chave constante `PF` casa com `pessoa`. O canal vem
  # da conta.
  - name: cotitulares_por_canal_b
    from: cotitular_por_conta_b
    compute:
      - as: pessoaConjunta
        case: {column: contaConjunta, when: {"-": {constant: PF}}, otherwise: {constant: PF}}
    join:
      - query: uso_por_conta_b
        match: {contaConjunta: contaCliente}
        type: inner
    aggregate:
      groupBy: [canal, pessoaConjunta]
      measures:
        - {as: cotitulares, fn: count, of: pessoaDoVinculo}
  - name: usuarios_trimestre_b
    description: Os usuários do canal por tipo de pessoa, com o teto dos cotitulares do cadastro.
    from: usuarios_titulares_b
    join:
      - query: cotitulares_por_uso_b
        match: {canalRemoto: canalConjunto, pessoa: pessoaConjunta}
  # Leva o canal do cotitular ao acesso remoto, com os mesmos valores de `canalRemoto`.
  - name: cotitulares_por_uso_b
    from: cotitulares_por_canal_b
    compute:
      - as: canalConjunto
        case:
          column: canal
          when:
            "01": {constant: "mobile"}
            "02": {constant: "fora"}
            "03": {constant: "internet"}
            "04": {constant: "fora"}
            "05": {constant: "fora"}
            "06": {constant: "fora"}
            "07": {constant: "fora"}
            "08": {constant: "fora"}
            "99": {constant: "fora"}
          otherwise: refuse
    aggregate:
      groupBy: [canalConjunto, pessoaConjunta]
      measures:
        - {as: cotitulares, fn: sum, of: cotitulares}
  # ------------------------------------------------------- liberações do empréstimo (produto 08)
  # Uma linha por perna de crédito das transações de empréstimo, com os mesmos filtros de
  # `lancamentos_b`. É leitura de tabela para que a lista de contas ativas possa filtrar por
  # `account_id`.
  - name: liberacoes_por_transacao_b
    description: As pernas de crédito das transações de empréstimo do trimestre, uma linha por
      perna.
    dataSource: midaz_transaction
    table: operation
    join:
      - table: transaction
        match: {transaction_id: id}
        columns: {situacao: status, estornaDe: parent_transaction_id, rotaTransacao: route_id}
        type: inner
      - table: transaction  # anti-junção: esta transação foi desfeita?
        match: {transaction_id: parent_transaction_id}
        columns: {estornadaPor: parent_transaction_id}
    derive:
      - {as: mes, from: created_at, apply: month}
    filters:
      - {field: deleted_at, operator: isNull}
      - {field: balance_affected, operator: eq, values: [true]}
      - {field: asset_code, operator: eq, values: [BRL]}
      - {field: created_at, operator: gte, values: [{parameter: dataBase, at: start, of: quarter}]}
      - {field: created_at, operator: lt, values: [{parameter: dataBase, at: end}]}
      - {field: situacao, operator: eq, values: [APPROVED]}
      - field: type
        operator: nin
        values:
        - ON_HOLD
        - RELEASE
        - BLOCK
        - UNBLOCK
        - FEE_SETTLEMENT
        - FEE_REFUND
      - {field: route_id, operator: notNull}
      - {field: estornaDe, operator: isNull}
      - {field: estornadaPor, operator: isNull}
      - {field: type, operator: in, values: [CREDIT, OVERDRAFT]}
      - {field: direction, operator: eq, values: [credit]}
      - field: rotaTransacao
        operator: in
        values:
        - query: rotas_de_emprestimo_b
          column: entity_id
      - {field: organization_id, operator: eq, values: ["00000000-0000-4000-8000-0000000000b0"]}
    select: [id, transaction_id, route_id, account_id, type, mes, amount, rotaTransacao]
  # Junta o valor cru do canal da metadata à perna da liberação. O preenchimento e o `case` do
  # código ficam nas consultas de baixo (`liberacoes_lidas_b` e `liberacoes_trimestre_b`).
  - name: liberacoes_com_canal_b
    description: As pernas de crédito das transações de empréstimo do trimestre, com o valor cru
      do canal.
    from: liberacoes_por_transacao_b
    join:
      - query: canal_da_transacao_b
        match: {transaction_id: transacaoDoCanal}
  # O canal gravado pela instituição na metadata da transação (troque `metadata.canal` pela
  # chave dela). A coleção `transaction` não tem organização: o escopo da instituição a marca
  # como compartilhada, e a junção por `transaction_id` = `entity_id` deixa a leitura dentro do
  # trimestre. Ela traz um documento por transação lida, e o teto de `midaz_transaction_mongodb`
  # conta esses documentos. Esta consulta só devolve o valor cru (`canalCru`), vazio na transação
  # sem documento ou sem a chave; uma composição de baixo o preenche antes de todo agrupamento, e
  # o `case` do código fica depois do filtro de produto, para a tarifa e o Pix recebido gerarem sem
  # canal.
  - name: canal_da_transacao_b
    description: O valor cru do canal que a instituição gravou na metadata de cada transação
      lida.
    dataSource: midaz_transaction_mongodb
    table: transaction
    filters:
      - field: entity_id
        operator: in
        values:
        - query: liberacoes_por_transacao_b
          column: transaction_id
    compute:
      - as: transacaoDoCanal
        case: {column: entity_id, when: {"-": {column: entity_id}}, otherwise: {column: entity_id}}
      - as: canalCru
        case:
          column: metadata.canal
          when:
            '-':
              column: metadata.canal
          otherwise:
            column: metadata.canal
    select: [metadata.canal]

datasets:
  operacoes:
    also:
      - from: {query: operacoes_trimestre_b}
        fields:
          produto: {from: query, column: produto}
          quantidade: {from: query, column: quantidade}
          valor: {from: query, column: valor}
          canal: {from: query, column: canal}
          acessoAtm: {from: query, column: acessoAtm}
  usuarios:
    also:
      - from: {query: usuarios_trimestre_b}
        fields:
          pessoa: {from: query, column: pessoa}
          quantidade: {from: query, column: quantidade}
          cotitulares: {from: query, column: cotitulares}
          canalRemoto: {from: query, column: canalRemoto}
```

O que a cópia leva, lido do bloco:

- **O TRANSOPA.** As leituras de rotas, de lançamentos e de tarifas, as partes, a cadeia do 08
  inteira (`liberacoes_lidas`, `liberacoes_com_papel`, `liberacoes_sem_retencao`,
  `liberacoes`, `liberacoes_trimestre`, `operacoes_por_mes`, `operacoes_com_liberacoes` e
  `operacoes_trimestre`) e as duas guardas dos empréstimos, cada uma com o nome próprio:
  `liberacoes_entre_ledgers_b` e `tarifas_em_emprestimo_b`. A abertura do `running` de
  `operacoes_com_liberacoes_b` aponta para o `liberacoes_trimestre_b` da própria cópia, nunca
  para o da líder.
- **O USUREMOT.** O uso do canal por conta, a leitura das contas ativas, o CRM (titulares,
  contas conjuntas e vínculos) e a soma por canal e pessoa. A leitura do CRM da cópia lê a
  organização que o `organization_id` dela nomeia, e não a da líder.
- **`lancamentos_sem_rota_b`.** Um lançamento sem rota de operação, numa outra empresa, recusa
  a geração da instituição inteira. A implantação acha essa lacuna antes, na própria empresa.
- **`pernas_externas_sem_rota_b`.** O crédito da conta externa sem rota, fora de um grupo entre
  ledgers, é o `principal` de um Pix enviado, e `lancamentos_b` o deixaria cair sem aviso
  (`route_id` não nulo). A guarda recusa a geração, como a da líder, e está em
  `partes_da_rota_b`, no caminho de todo produto do TRANSOPA da empresa.
- **A guarda do arquivo de partições não vem na cópia.** `partition_archive_unit` é uma tabela
  do PostgreSQL das transações, sem organização: a cópia leria as mesmas linhas que a guarda da
  líder lê, e a da líder já recusa a geração. A cópia não a repete nem a junta.
- **O filtro da organização.** Toda leitura de tabela que o escopo não compartilha ganha o
  filtro `organization_id` da empresa. As tabelas compartilhadas (as rotas e a coleção
  `transaction` do MongoDB) ficam como estão, porque não têm organização.
- **As junções das guardas.** A cópia repete as junções das guardas da líder, com os mesmos
  mapas de colunas, menos a do arquivo de partições. Não escreva uma junção de guarda à mão
  na cópia: copie o bloco.

O `also` do bloco liga as cópias a `operacoes` e a `usuarios`. O OPEINTRA não entra por aqui.

**O custo.** Cada empresa a mais soma, às consultas da líder, o que o bloco traz. Sem canal,
são 46 consultas por empresa. Com a forma por coluna, são 47 consultas por empresa; por
metadata, são 54 consultas por empresa; por rota, são 47 consultas por empresa; com o bloco
misto do Lender, são 50 consultas por empresa. A cópia lê as pernas e as contas da empresa
inteira: meça o tempo da geração no volume do conglomerado antes de entregar. Os números são
os dos blocos, e mudam se o bloco mudar.

### O OPEINTRA e a saída de reserva

O OPEINTRA das outras empresas não sai da cópia. A instituição o declara em
`intrabancariasDeclaradas`, uma linha por chave do grão, com a empresa em `origem`. O
cliente calcula a linha a partir da base da própria empresa. Quem opera a plataforma (a Lerian
Cloud) ou o DBA (BYOC) extrai as pernas da empresa a pedido dele. A linha entra no mapeamento
antes da geração, porque o rascunho só corrige `quantidade` e `valor` de uma linha que já
existe.

Cada linha vale para o instante em que o cliente leu os dados da empresa. A consulta de
lançamentos tardios dessa empresa roda com esse mesmo instante. Uma linha tardia, inclusive uma
gravada depois dele, refaz a ordem: as leituras, o cálculo do cliente, a gravação das linhas e,
só então, a geração. Gerar de novo sem refazer a linha não a muda e esconde o sinal: o instante
novo esvazia a consulta, e a comparação acha os mesmos registros.

**A saída de reserva.** A cópia do TRANSOPA passa por um `running` com abertura numa fonte
adicional, e a implantação prova esse caminho com os números de uma segunda empresa. Se a cópia
do TRANSOPA de uma outra empresa não se prova, declare o TRANSOPA dessa empresa em
`operacoesDeclaradas`, já corrigido pela folha do 08 dela e com a empresa em `origem`, e deixe na
cópia só a cadeia do USUREMOT: `usuarios_trimestre` e as consultas de que ela depende, direta ou
indiretamente (a classificação das rotas, `lancamentos`, as leituras e os papéis das
liberações, `lancamentos_de_tarifa`, `papel_da_perna`, as `uso_*`, `contas_ativas`, `titular`,
`usuarios_titulares` e as consultas dos cotitulares). A conta depende da forma do canal da cópia:
são 33 dependências na cópia sem canal, 34 na da coluna e na da rota, 37 na do Lender e 39 na do
metadado. Em toda forma saem as 10 do TRANSOPA e das guardas: `liberacoes_trimestre`,
`lancamentos_classificados`, `partes_da_rota`, `tarifas_em_emprestimo`, `partes`,
`partes_por_produto`, `operacoes_por_perna`, `operacoes_por_mes`, `operacoes_com_liberacoes` e
`operacoes_trimestre`. Na cópia do metadado a cadeia não lê `lancamentos` nem
`lancamentos_com_canal`, e os dois saem também. As guardas `lancamentos_sem_rota` e
`pernas_externas_sem_rota` ficam na cópia, e nenhuma das duas guardas entra nessa conta:
nenhuma consulta da cadeia as lê, e sem elas nada recusaria uma perna sem rota nessa empresa.
Junte `lancamentos_sem_rota` a `uso_com_rota` (com o sufixo da cópia), na lista `join` e
depois da junção de `rotas_classificadas`, com `match: {mes: mes}`. Junte
`pernas_externas_sem_rota` a `uso_por_mes` (com o sufixo da cópia), numa lista `join` logo
depois da linha `from` dela, também com `match: {mes: mes}`. Cada guarda tem a sua consulta,
porque uma consulta junta uma só guarda por `{mes: mes}`. Com as duas, a cópia recusa toda
perna sem rota, como a líder.
As guardas que o USUREMOT ainda lê na cadeia, como
`liberacoes_entre_ledgers`, seguem recusando. As linhas da folha e a contagem das liberações dessa
empresa só montam a linha declarada: ficam fora da conferência da contagem e da subtração do 08,
que valem só para as organizações cujo 08 o motor lê.

### As rotinas da implantação, por empresa

A consulta de lançamentos tardios, a folha de correções do 08 e a lista dos tomadores rodam
para cada organização que o mapeamento lê, e cada linha leva a organização em `origem`. Some
as saídas das organizações por chave antes de gravá-las no mapeamento: cada conjunto declarado
tem uma linha por chave. O 08 de cada empresa entra somado na linha consolidada, e a folha de
cada empresa se aplica a essa linha. Os tomadores de toda empresa cuja liberação o razão não
conta como uso do canal vão a `usuariosDeclarados`.

## Retificação

Retificar é gerar de novo e reenviar os **oito** arquivos, com a data de hoje em
`dataGeracao` (M p.26). Não existe campo de remessa, e só a geração mais nova do trimestre
pode ser aprovada.

- **Um trimestre:** guarde uma cópia do mapeamento, escreva nele os dados daquele
  trimestre e o trimestre em `conferidoEm`, gere, aprove, e volte à cópia guardada.
- **Muitos trimestres** (a retificação de 2023 a 2026, dentro do prazo de adequação, até
  30/07/2027; o Banco Central não diz se ela é obrigatória: confirme com o Decem antes do
  1T2027): use uma tabela
  da instituição com a coluna de texto `trimestre`, no formato `AAAA-MM` do último mês do
  trimestre, por exemplo `2027-03`. `1T2027` ou uma data lê zero linhas e recusa. Só
  os três conjuntos `...Declarados` leem essa tabela: `operacoesDeclaradas`,
  `intrabancariasDeclaradas` e `usuariosDeclarados`. Em cada trimestre, copie o CONGLOME, o
  ESTATCRT e o ESTATATM do arquivo que o Banco Central aceitou, ou a correção deles, para
  `participantes`, `cartoes` e `caixasEletronicos`, antes de escrever `conferidoEm`. Em
  `contatos`, escreva os contatos atuais (M p.22). Sem isso, a retificação de 2023 sobrescreve
  no Banco Central os cartões, os caixas e o conglomerado de 2023 com os de hoje. Os três
  conjuntos lidos da base são declarados vazios, com motivo (a variante de tabela).
  `conferidoEm` continua escrito à mão em cada geração.
  `usuariosDeclarados.cotitulares` fica vazio nesta variante: todos os cotitulares que
  usaram o canal vão em `quantidade`.
- **Conferir a retificação.** Rode o conferidor com `--esperado <pasta>`, a pasta com os oito
  TXT da cópia que o Banco Central aceitou, já com a correção que a retificação faz (M p.26,
  4.1): ele compara os registros. Nos sete primeiros arquivos, uma diferença é erro; no
  CONTATOS ele só avisa, porque os contatos são os de hoje.
- **Gerar de novo lê a base de hoje.** Antes de enviar, compare cada linha com o arquivo
  aceito. Numa linha que a retificação não corrige, ponha de volta a quantidade e o valor
  aceitos, pela correção do rascunho, com o motivo. Isso vale para o desfazimento que veio
  depois do envio: a consulta de lançamentos tira toda transação desfeita, sem limite de
  data, e por isso a TED devolvida por revert e a liberação desfeita num trimestre seguinte
  somem do TRANSOPA e do 08. Se a linha aceita sumiu do rascunho (a transação desfeita era a
  única da chave), a correção do rascunho não a cria. No mapeamento do trimestre que se
  retifica (o passo "Um trimestre": guarde a cópia antes e volte a ela depois), escreva a
  chave com a quantidade e o valor aceitos em `operacoesDeclaradas` ou
  `intrabancariasDeclaradas` (no USUREMOT, a chave sem linha em `usuarios` vai em
  `usuariosDeclarados`), com `origem`, e gere de novo. Faça isso só na chave que a base não
  lê mais: numa chave lida, o declarado se soma.
  Um desfazimento gravado no Midaz antes da entrega tira a transação do trimestre, mesmo que
  o estorno tenha data do trimestre seguinte e caia entre o fim do trimestre e a geração. Um
  gravado depois da geração aparece na consulta de lançamentos tardios (rotina mensal da
  implantação): gere de novo antes de enviar. Depois da entrega o número aceito fica, e numa
  retificação a linha aceita volta como está dito acima.
- **Reclassificar uma rota** muda um trimestre já entregue se ele for gerado de novo: compare
  com o arquivo que o Banco Central aceitou antes de enviar.
- **O que o ledger não tem mais não volta.** A retificação lê a base de hoje.
- **A troca de mapeamento.** A assinatura guarda um mapeamento só, e um `PUT` o substitui. O
  histórico guarda a versão, a hora e o autor, não o documento. Antes de toda troca (para a
  variante ou na volta), leia o mapeamento inteiro (`GET`) e guarde o documento e a versão com
  os registros da aprovação. A volta grava a cópia guardada (`PUT`, com `If-Match`), nunca um
  mapeamento escrito de novo. Se um trimestre saiu pela variante, a assinatura volta ao
  mapeamento de referência quando o trimestre seguinte sai pelo razão.

### A variante de tabela

A variante lê o trimestre inteiro de uma tabela da instituição. Use-a para um trimestre que o
razão não consegue contar:

- um trimestre sem rotas, em que `lancamentos_sem_rota` recusa o trimestre inteiro;
- um trimestre com transação de produto sem canal gravado, em que a forma do canal recusa
  (RPT-0285);
- um trimestre com uma lacuna que a implantação achou na escrita do razão;
- um trimestre em que parte das operações aconteceu fora do Midaz, como o 1T2027 de uma
  instituição que entrou no Midaz depois de 01/01/2027.

O trimestre sai **inteiro** da tabela, nunca uma parte do razão e outra da tabela: a guarda lê
o trimestre inteiro, e o USUREMOT não se divide por mês. A variante é outro mapeamento, sem
consulta do razão e sem guarda. Ela esvazia `operacoes`, `intrabancarias` e `usuarios`, cada
um com `emptyReason` (um conjunto de nível superior com `rows: []` recusa ao salvar), e faz
os três conjuntos declarados lerem a tabela, filtrada por `trimestre` igual a `dataBase`, com
`origem`. A coluna `cotitulares` de `usuariosDeclarados` fica vazia: na variante o teto do
CRM é 0, e um valor ali recusa. Um conjunto declarado que a tabela deixa com zero linhas no
trimestre recusa a geração (RPT-0195), a não ser que a variante o declare vazio, com motivo.
Num trimestre que o Banco Central já aceitou (retificação), copie o CONGLOME, o ESTATCRT e o
ESTATATM do arquivo aceito, ou a correção deles, para `participantes`, `cartoes` e
`caixasEletronicos`, antes de escrever `conferidoEm`. Num trimestre que vai pela primeira vez,
como o 1T2027, esses conjuntos ficam como o mapeamento os tem, com a posição daquele trimestre.
Em `contatos`, escreva os contatos atuais (M p.22). `institution` fica como o mapeamento o tem.

Marque as tabelas como compartilhadas no escopo da instituição. Sem a marca, a geração
recusa (RPT-0181).

**Bloco `variante-tabela`.** Troque `base_do_cliente` pelo nome da fonte do cliente e
`cadoc6209` pelo prefixo das três tabelas.

```yaml
# bloco variante-tabela
# O trimestre sai da tabela do cliente, não do razão. `trimestre` é texto `AAAA-MM`, o último
# mês do trimestre (`2027-03`); outro formato lê zero linhas e a geração recusa. A tabela tem
# uma linha por chave do grão e por trimestre, e `origem` nomeia as partes que a linha soma. Em
# `usuariosDeclarados` a coluna `cotitulares` fica vazia: todo cotitular que usou o canal vai em
# `quantidade`. Marque as três tabelas como compartilhadas no escopo da instituição.
queries:
  - name: operacoes_declaradas_da_tabela
    description: O que a tabela do cliente declara em operacoesDeclaradas para o trimestre da
      geração.
    dataSource: base_do_cliente
    table: cadoc6209_operacoes
    filters:
      - {field: trimestre, operator: eq, values: [{parameter: dataBase}]}
    select: [canal, produto, acessoAtm, quantidade, valor, origem]
  - name: intrabancarias_declaradas_da_tabela
    description: O que a tabela do cliente declara em intrabancariasDeclaradas para o trimestre da
      geração.
    dataSource: base_do_cliente
    table: cadoc6209_intrabancarias
    filters:
      - {field: trimestre, operator: eq, values: [{parameter: dataBase}]}
    select: [operacao, quantidade, valor, origem]
  - name: usuarios_declarados_da_tabela
    description: O que a tabela do cliente declara em usuariosDeclarados para o trimestre da
      geração.
    dataSource: base_do_cliente
    table: cadoc6209_usuarios
    filters:
      - {field: trimestre, operator: eq, values: [{parameter: dataBase}]}
    select: [canalRemoto, pessoa, quantidade, origem]

datasets:
  operacoes:
    emptyReason: "o trimestre sai da tabela do cliente, nos três conjuntos declarados"
  operacoesDeclaradas:
    from: {query: operacoes_declaradas_da_tabela}
    fields:
      canal: {from: query, column: canal}
      produto: {from: query, column: produto}
      acessoAtm: {from: query, column: acessoAtm}
      quantidade: {from: query, column: quantidade}
      valor: {from: query, column: valor}
      origem: {from: query, column: origem}
  intrabancarias:
    emptyReason: "o trimestre sai da tabela do cliente, nos três conjuntos declarados"
  intrabancariasDeclaradas:
    from: {query: intrabancarias_declaradas_da_tabela}
    fields:
      operacao: {from: query, column: operacao}
      quantidade: {from: query, column: quantidade}
      valor: {from: query, column: valor}
      origem: {from: query, column: origem}
  usuarios:
    emptyReason: "o trimestre sai da tabela do cliente, nos três conjuntos declarados"
  usuariosDeclarados:
    from: {query: usuarios_declarados_da_tabela}
    fields:
      canalRemoto: {from: query, column: canalRemoto}
      pessoa: {from: query, column: pessoa}
      quantidade: {from: query, column: quantidade}
      origem: {from: query, column: origem}
```

### O formato da tabela

O cliente calcula a tabela. A Lerian não escreve um segundo produtor dos números: a Lerian
garante o mapeamento de referência sobre o Midaz, e a tabela é do cliente. Com a variante, a
origem do mapeamento passa a ser `customized`, e os números são os do cliente. A Lerian
entrega o formato, a definição de cada número neste manual, as saídas da implantação (as
rotas com as chaves, as pernas sem rota, os grupos entre ledgers, os tomadores e a folha de
correções do 08) e as leituras de tabela que a prévia mostra (`lancamentos`, ou
`lancamentos_por_transacao` quando o bloco do canal ou da devolução faz de `lancamentos` uma
composição (o cabeçalho do bloco diz), e `lancamentos_de_tarifa`, por
mês e por rota, e `rotas_do_trimestre`).

A tabela tem três partes, uma por conjunto declarado. Toda parte leva `trimestre` (texto
`AAAA-MM`) e `origem`:

| Conjunto | Colunas |
|---|---|
| `operacoesDeclaradas` | `canal`, `produto`, `acessoAtm`, `quantidade`, `valor` |
| `intrabancariasDeclaradas` | `operacao`, `quantidade`, `valor` |
| `usuariosDeclarados` | `canalRemoto`, `pessoa`, `quantidade` |

O que a tabela traz:

- **Uma linha por chave do grão e por trimestre.** O grão não tem `origem`, e uma chave
  repetida recusa. A linha soma toda origem, e `origem` nomeia as partes, em até 200
  caracteres.
- **Os usuários já com os tomadores** e com todo cotitular que usou o canal, na `quantidade`.
- **O 08 já corrigido** pela folha de correções.
- **Toda linha que a instituição declararia à mão no razão:** os produtos 05 e 07, o acesso
  misto do canal 06, o crédito rotativo, os juros fora do razão, home e office banking que a
  base não mostra e quem só fez operação que o razão não grava.
- **As outras instituições do conglomerado:** o TRANSOPA, o OPEINTRA e o USUREMOT de cada uma.
  Na variante os conjuntos lidos ficam vazios, e nenhuma fonte adicional os lê.

### Onde a tabela mora e quem a carrega

A tabela mora fora do banco do Midaz, numa fonte do cliente, e guarda só as linhas desta
instituição. Há duas formas.

**Conjunto de arquivo.** É a forma do Reporter multi-tenant: a Lerian Cloud sempre, e um BYOC
multi-tenant também. Nele, toda fonte PostgreSQL ou MongoDB do cliente em endereço privado é
recusada na geração e na prévia, e a conexão de uma fonte de arquivo passa pela mesma
guarda. A tabela vai como conjunto de arquivo (`/v1/file-datasets`), na forma **acumulada**:
cada entrega traz a tabela inteira, de todos os trimestres, com a coluna `trimestre`.

- **O bucket e a função.** O bucket é um bucket S3 em endereço público: o endereço se alcança
  pela rede, mas o bucket **não** é de leitura pública. O Reporter o lê por uma função da AWS
  (role) que confia no papel do Reporter e exige o `externalId` que o Reporter gera ao
  registrar a fonte. Uma chave estática é recusada (RPT-0232). A política da função tem
  `s3:ListBucket` no bucket e `s3:GetObject` nos objetos: sem `s3:ListBucket`, um manifesto que
  falta aparece como `authentication failed`.
- **A ordem do registro.** O `externalId` nasce no registro da fonte. Registre a fonte sem o
  `roleArn`, e o administrador da conta AWS escreve a confiança e a política com o
  `externalId`. Então envie o `PATCH` de `s3.roleArn`: o manager prova a função (senão,
  RPT-0233). Registre o conjunto de arquivo depois do `PATCH` provado (antes, RPT-0230).
- **A função do worker.** O manager e o worker rodam com a mesma função da AWS. Uma função do
  cliente que confia só no papel do manager recusa o worker.
- **Os arquivos.** Três arquivos, um por conjunto, e um manifesto escrito por último, com o
  sha256 de cada arquivo. Sem o manifesto, uma entrega enviada pela metade pode ser aceita
  como revisão mista. O manifesto traz a revisão da entrega (`layout.manifest.revisionField`,
  um inteiro que cresce a cada entrega).
- **O layout e a agenda.** `layout.dayPath` com `{yyyy}/{MM}/{dd}`: cada dia tem pasta
  própria, e cada entrega vai à pasta do dia em que se busca. Agenda: `days: all`,
  `startDate` no dia do registro, `timezone: America/Sao_Paulo`, `dueTime: "23:00"`,
  `dueOffsetDays: 0` e `reopenWindowDays: 0`. Os dias esperados sem entrega ficam atrasados
  na agenda, e esse ruído é esperado, porque a leitura não os seleciona.
- **As leituras.** As três leituras não têm condição de `reference_date`: cada uma lê o
  último dia entregue, o mais novo aceito que não é dia sem entrega. Uma leitura por
  `reference_date` tirada de `dataBase` recusaria cada dia esperado sem revisão aceita
  (RPT-0244).

**PostgreSQL.** Serve ao Reporter de um tenant só, e a um PostgreSQL em endereço público, com
TLS e o aval de segurança de quem opera a plataforma, quando o conjunto de arquivo não se
prova. A tabela tem as mesmas colunas, e a fonte do cliente a registra como qualquer outra.

**Quem carrega.** O operador da Lerian Cloud, sob a autorização escrita do cliente, ou o DBA
em BYOC, a partir do arquivo que o cliente assina. Num bucket do cliente, o cliente envia os
arquivos e o manifesto (ou dá ao operador uma função de escrita), e quem carrega pede a busca
e confere o dia. Num bucket da Lerian, só daquele tenant, o operador envia.

**Depois de cada envio**, quem carrega:

1. Pede a busca do dia: `POST /v1/file-datasets/{fileDatasetId}/days/{referenceDate}/fetch`
   (202). Se a resposta é 409 com RPT-0241 ou RPT-0242 (há buscas abertas demais), repete com
   espera crescente.
2. Lê o dia (`GET .../days/{referenceDate}`) até `lastAttempt.at` ser posterior ao pedido. O
   agendador costuma aceitar a entrega antes do pedido, e então a busca pedida dá
   `unchanged`. Com `lastAttempt.outcome` `accepted` ou `unchanged`, o dia passa só quando a
   última entrada de `revisions` tem os arquivos com o sha256 do manifesto e `sourceRevision`
   igual à revisão do manifesto. Com `refused` ou `incomplete`, corrija a entrega e envie de
   novo. Com `failed`, leia o erro: `connect failed`, `authentication failed`, `host blocked`
   e `source misconfigured` são falha da fonte ou da função (corrija e peça de novo);
   `timeout`, `read failed`, `storage failed`, `check timed out` e `interrupted` pedem só o
   pedido de novo. Um 409 com RPT-0241 diz que uma busca ainda está aberta: espere.
3. Só o estado não basta: um dia que já tinha revisão aceita fica `accepted` com a revisão
   antiga quando a nova é recusada, e um dia `refused` deixa a leitura no dia anterior, sem
   recusa. Depois da geração, quem aprova confere, nas leituras do relatório (`datasetReads`),
   o dia e a revisão que a geração leu.

Uma entrega real da tabela vem antes de toda geração pela variante: uma geração antes dela
recusa (RPT-0244). Mantenha a tabela em dia a cada mês, e refaça a final depois que o Lender
fecha o mês do fim do trimestre. Se a fonte ou a função falha e a falha não se corrige no
mesmo dia, escreva as linhas da tabela assinada como linhas declaradas da variante, no próprio
mapeamento (`PUT` com `If-Match`, uma linha por chave, com `origem`), e quem aprova as confere
contra o arquivo assinado.

### O que o cliente confere antes de aprovar

- Os totais por produto, por operação e por canal, contra a base do cliente.
- Os meses sem lacuna, contra a prévia das leituras de tabela (`lancamentos`, ou
  `lancamentos_por_transacao` quando o bloco do canal ou da devolução faz de `lancamentos` uma
  composição (o cabeçalho do bloco diz), e `lancamentos_de_tarifa`).
  Quando nenhum mês está sem lacuna, a conferência é só contra a base do cliente e contra
  as saídas da implantação.
- O dia e a revisão que a geração leu, em `datasetReads`.

Se a tabela não está assinada a tempo, quem aprova decide entre insistir e o caminho de
reserva: a instituição entrega por meios próprios, ou entrega com atraso e avisa o Banco
Central.

### A lista de retificação

Um fato achado depois que o trimestre foi enviado vai à lista de retificação, e a folha de
correções do 08 nunca o carrega. Quem aprova, no cliente, lê a lista com o revisor do 6209 a
cada rotina mensal da implantação e antes de aprovar. A regra é esta:

- Uma linha (a) ou (d) da folha de um trimestre já enviado **retifica** esse trimestre, dentro
  da janela do Banco Central, pelo caminho em que ele saiu:
  - pelo razão: "Gerar este período de novo", com a folha aplicada. Gerar de novo lê a base
    de hoje: compare cada linha com o arquivo aceito e ponha de volta, pela correção do
    rascunho e com o motivo, o que a retificação não devia mudar. Se a linha aceita sumiu do
    rascunho, a correção não a cria: escreva-a no mapeamento (seção "Retificação");
  - pela variante (um trimestre que saiu por ela): uma entrega
    nova da tabela acumulada, com a linha já somada nela, sem subtrair a folha de novo,
    buscada e conferida como acima. A assinatura troca para a variante só para essa geração e
    volta à cópia guardada depois.
- Uma linha (b) ou (c) registra um fato posterior e **não retifica** (itens 4 e 5 da decisão de
  20/12/2026, seção "Liberações fora da regra do 08"). Um ajuste de liberação de um
  trimestre anterior entra aqui, e nunca na folha.
- Uma linha (e) só existe para uma liberação do trimestre gerado, e nunca chega à lista.
- **A exceção: uma resposta do Banco Central que muda a regra de contagem.** Se ele responder,
  depois do envio, que o liberado e cancelado não conta (a linha (c)) ou que o refinanciamento
  conta só o dinheiro novo (a linha (e)), o trimestre enviado se retifica: gere-o de novo
  pelo caminho em que saiu, com a folha daquela linha aplicada, e guarde a resposta com o
  motivo. A resposta autoriza a retificação; a linha continua sem ir à folha do trimestre
  gerado depois.
- Toda linha que não retifica fica na lista, com o motivo, guardada com a aprovação.

O envio é pelo STA, fora do Reporter. O resultado volta no status do envio no STA, com a razão de
um problema do arquivo no CRD, e as validações de conteúdo voltam no arquivo de resposta do STA,
que quem envia confere logo que o arquivo de resposta chega. O prazo do trimestre (30/04/2027 no
1T2027) limita a entrega daquele trimestre: o envio que volta sem erro, inclusive o reenvio depois
de uma recusa (M p.26); uma retificação de um trimestre já aceito, como um fato do 1T2027 achado
em junho de 2027, tem a resposta conferida quando o arquivo chega, mesmo depois desse prazo. A
retificação de 2023 a 2026 vai até 30/07/2027 (IN BCB 793, art. 3). Depois registre o resultado
no trimestre aprovado, na ação `Registrar o resultado do regulador`: "aceito" com o protocolo do
STA como recibo, ou "recusado".

### Quando o Banco Central recusa

Siga a ordem abaixo. O trimestre recusado não bloqueia a geração nova.

1. **Leia o status do envio e o arquivo de resposta do STA.** Um problema do arquivo mostra o
   status "arquivo rejeitado" no STA, e a razão está no CRD (Documentos > Processamento, com o
   protocolo do envio; M p.25). As validações de conteúdo vêm no arquivo de resposta do STA: se
   ele indica falha, o Banco Central gera um relatório de erros e considera as informações como
   não recebidas (M p.26). Leia a razão ou o relatório antes de corrigir a base ou o mapeamento.
2. **Registre a recusa antes de gerar de novo.** Na ação `Registrar o resultado do regulador`
   da entrega recusada, registre "recusado" (sem recibo). Guarde a recusa com a aprovação. Sem
   esse registro, a geração nova mostra o aviso "Já existe uma entrega deste trimestre...",
   porque o aviso só deixa de contar a entrega aprovada quando alguma entrega do trimestre tem
   resultado registrado. Com a recusa registrada, o aviso não aparece, a menos que outra entrega
   do mesmo trimestre tenha o resultado "aceito" registrado: o aviso conta toda entrega com
   resultado aceito, e a entrega só aprovada deixa de contar.
3. **Corrija a base ou o mapeamento.** Corrija o que o relatório de erros aponta, na base da
   instituição ou no mapeamento, antes de gerar de novo. Um problema do arquivo que o CRD
   aponta (pasta, nome, codificação, zip; M p.25) não se corrige na base nem no mapeamento:
   veja "Os erros do zip (M p.28)" em "O que se confere antes e no primeiro envio". A recusa
   VCRD3001 por identificador de outra empresa (causa 5; M p.28) se corrige no mapeamento (o
   `ispb`) ou na base (o CNPJ): veja o item "O identificador" em "Antes do primeiro envio". As
   recusas VCRD3001 por instituição não autorizada ou sem cadastro no Sisbacen (causas 3 e 4;
   M p.27-28) não se corrigem no mapeamento nem na base: veja "Antes do primeiro envio". Uma
   recusa do DATABASE.TXT por formato ou por data-base (VCRD0010, VCRD0029 e VCRD3001, causas 1 e
   2; M p.24 e p.27-28) não vem da geração, que escreve um identificador de 8 caracteres e só
   aceita data-base de março, junho, setembro ou dezembro dos últimos 60 meses. Ela mostra um
   arquivo mudado depois da geração, por exemplo salvo de novo com outra codificação (M p.25,
   item 2): rode o conferidor da Lerian sobre o arquivo enviado e envie o `BACEN.ZIP` como foi
   baixado. Isto é uma leitura nossa, e não uma regra do manual. Se a célula recusada veio de
   uma correção à mão (o `telefone` ou o `email` de um contato), a correção certa se faz à
   mão no rascunho novo, no passo 4.
4. **Gere de novo o mesmo trimestre.** Use "Gerar este período de novo" e a data do dia em
   `dataGeracao`. Só a geração mais nova do trimestre pode ser aprovada, e o `BACEN.ZIP` leva
   sempre os oito arquivos. Gerar de novo perde as correções à mão do rascunho recusado: quem
   aprova refaz no rascunho novo toda correção dele que ainda vale, como a trilha de correções
   (`corrections`) a lista, por exemplo a devolução de TED, o `USUREMOT`, a liberação tirada do
   08, a quantidade e o valor postos de volta numa retificação e o `telefone` ou o `email` do
   passo 3.

Dois cuidados no envio:

- **Um trimestre enviado errado não dá erro de validação.** O Banco Central o acha depois, e
  um envio novo sobrescreve os dados já validados do trimestre que o arquivo traz. Se o
  trimestre errado já tinha dados validados, reenvie os dois trimestres (M p.26).
- Se o trimestre já tinha uma entrega aceita, compare o arquivo novo com ela antes de enviar.

## O que se corrige no rascunho

Corrigem-se `quantidade`, `valor`, `cotitulares` (o de `usuariosDeclarados`),
`quantidadeCartoes`, `nome`, `cargo`, `telefone`, `email`, `origem`, `ispb` e `conferidoEm`.
O resto (chaves de grão, linhas novas) só muda no mapeamento, com uma nova geração.

A devolução de TED que nenhum bloco tira do 03 sai por correção à mão. A regra vale por
lançamento, não por trilho: a rota se fixa quando a transação é lançada. Se o trilho tem rota
própria para a devolução, dê-lhe `fora` e não corrija a devolução lançada nela (a regra da
TED está em "A tabela de classificação"): essa não chega ao 03. A devolução lançada na rota
de envio conta no 03 e se corrige à mão, mesmo no trilho que hoje tem a rota própria: a lançada
antes de a rota existir (um trimestre de 2023 a 2026, por exemplo) e a de um tipo que o trilho não
separa. A correção à mão vale para a devolução lançada na rota de envio em três casos: a que
o trilho sem a marca `flow` lança na rota de envio, com ou sem rota própria hoje, o que inclui
quem usa o canal por rota (`canal-rota`); o TED JD com um só canal fixo no mapeamento; o TED JD com
o Pix de outro trilho, que usa o bloco de devolução de Pix dele. Note que o TED JD não se combina
com `canal-rota`: ele lança a devolução na rota de envio, que é por fluxo, e a seção "Canal"
proíbe a forma por rota com rotas por fluxo. Quem usa o Pix JD e o TED JD com o canal na coluna ou
na metadata monta o bloco `devolucao-pix-ted-jd` e não corrige.

Nos três casos, abra a prévia de `lancamentos`, ou de `lancamentos_por_transacao` quando o
bloco do canal ou da devolução faz de `lancamentos` uma composição (o cabeçalho do bloco diz).
O 03 conta pernas de crédito: a `quantidade` dele é a soma de `linhas` das linhas com
`direction` igual a `credit` cuja rota de operação (`route_id`) tem papel `principal` (as pernas
`OVERDRAFT` contam zero; a perna de tarifa, de retenção ou `fora` não conta), e o `valor`, a soma
de `valor` dessas linhas. Em `lancamentos` cada linha é um grupo de pernas por `mes`,
`rotaTransacao`, `route_id`, `type` e `direction`; com o canal na coluna entra também
`canalBruto`, e `lancamentos_por_transacao` traz também `transaction_id`. A rota da transação
(`rotaTransacao`) diz o produto, e a rota da operação (`route_id`) diz o papel da perna. O canal
vem de onde o mapeamento o lê. Com o canal na coluna, a prévia traz `canalBruto`: o valor da
coluna que o `case` lista, ou `semCanal` quando a coluna está vazia ou traz valor que o `case`
não lista. Com o canal por rota, a rota diz o canal e a prévia não traz coluna de canal. Com o
canal na metadata, a prévia agrupa por transação e não traz o canal: a lista que a instituição
assina o diz. Com um só canal fixo, o canal é o que o mapeamento fixa.

A linha do produto `03` do campo `operacoes`, no canal da devolução, traz `quantidade` (as pernas
de crédito) e `valor`. A devolução se tira por uma lista que a instituição assina. Essa lista
é a única marca da devolução lançada na rota de envio, no trilho sem `flow`. No TED JD, a lista
traz toda transação com `flow` igual a `REFUND`, em qualquer direção da transação (`IN` ou
`OUT` na metadata, não a coluna `direction` da prévia), cuja perna de crédito a linha do 03
contou, como os blocos `devolucao-ted-jd` e `devolucao-pix-ted-jd`. A linha do 03 conta pernas, e a
lista traz transações: as pernas por transação da lista vêm de `lancamentos_por_transacao`, que
traz `transaction_id`; com `lancamentos`, que não o traz, vêm da lista assinada ou dos registros
da instituição. Quem aprova subtrai, por transação da lista, as pernas de crédito de papel
`principal` que a linha do 03 contou (uma só na devolução comum): da `quantidade`, essas pernas,
e do `valor`, a soma delas com a perna `OVERDRAFT` que acompanha cada uma, de modo que a devolução
que credita um titular em cheque especial sai inteira. Repete a conta em cada linha do 03 com canal
que tenha devolução. Registra o motivo na trilha de correções (`corrections`). A correção se
repete em toda geração do trimestre (leitura nossa).

Os blocos de devolução da TED tiram do USUREMOT o titular que a devolução debita, se nenhuma
outra transação do trimestre no canal faz a conta usuária. À mão, esse titular continua contado
como usuário do canal, e o USUREMOT sai maior por ele. O motor aceita a correção de `quantidade`
em `usuarios`: em cada linha `usuarios.<canal>.<pessoa>.quantidade` do canal da devolução,
subtraia, por tipo de pessoa, as contas que o USUREMOT contou e que nenhuma outra transação do
trimestre no canal faz usuária. Quem faz a conta usuária está em "Quem a transação faz
usuário" (a transação que não foi desfeita), mais a conta de cliente que uma liberação de
empréstimo credita e, quando o mapeamento monta o bloco `devolucao-pix-revert-conta`, a conta que
uma reversão dele debita, sem conferir o produto. As devoluções da lista, e as que um bloco
montado manda para `fora`, não fazem a conta usuária: o chargeback do TED JD e o Pix que o bloco
de devolução de Pix tira do 09 saem do uso, e duas devoluções da lista não mantêm a conta. A
TED recebida (pagadora externa, produto `fora`) não faz o titular usuário: o titular que recebeu
uma TED e teve o estorno dela na lista sai da conta. O USUREMOT conta só conta de tipo `cliente`
com titular no CRM: a conta da casa ou de trânsito que a devolução debita não se subtrai. A
prévia não traz conta nem tipo de pessoa: a lista assinada traz, por devolução, a conta debitada
e o tipo de pessoa dela; o tipo de pessoa é o do titular no CRM (`NATURAL_PERSON` é PF e
`LEGAL_PERSON` é PJ). Quais outras transações fazem a conta usuária vem dos registros da
própria instituição (a prévia e a lista não o mostram). O arquivo sai igual ao dos blocos.
Registra o motivo na trilha de correções (`corrections`). Não baixe o `cotitulares` de `usuarios`
à mão: a regra a seguir segura a aprovação.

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

- o canal fica fora do ledger: o rascunho não é aprovado até o mapeamento dizer de onde o canal
  sai. O acesso ATM depende do canal: 04 fora do caixa eletrônico; 01, 02 ou 03 no canal 06; a base
  lê todo o canal 06 com um código só, e as operações do canal 06 que ela não lê vão em
  `operacoesDeclaradas`;
- consultas de saldo e extrato (05), outras operações não financeiras (07), os tipos de boleto e
  o saque sobre limite de crédito com cartão que a base não lê no produto 08 não saem do
  ledger, e a instituição os declara. O TRANSOPA conta a operação efetivada (M p.14); a
  tentativa recusada não entra (leitura nossa);
- o Reporter não calcula os acréscimos do saldo usado do crédito rotativo (uma operação por
  acréscimo, FAQ 6.5.13, M p.35): o Midaz guarda o saldo usado na chave `overdraft` da conta,
  e a instituição declara o resultado;
- os cotitulares que usaram o canal não estão no ledger: a instituição os declara, e o total
  por chave não passa da contagem do CRM;
- quem só fez no canal operação que o razão não grava (consulta ou operação não financeira,
  produto 07), quem só recebe alerta por SMS (FAQ 5.2.1, M p.30), o tomador cuja liberação o
  razão não conta como uso do canal e que não fez outra transação nele, e o usuário de home e
  de office banking que a base não mostra não aparecem no ledger, e a instituição os declara
  em `usuariosDeclarados`;
- se o estorno de tarifas passa das tarifas cobradas, o valor da operação 09 fica negativo e
  a geração é recusada, porque o leiaute não tem sinal e o manual não diz o que fazer;
- as validações de conteúdo do Banco Central só aparecem no arquivo de resposta do STA, e a
  entrega só conta quando ele volta **sem inconsistência**.

## Implantação

A implantação prepara a instituição antes da primeira geração, e a conferência dela se
repete. Os fatos desta seção são a leitura nossa do Midaz v4.7.0, do Lender e do Reporter. As
consultas da conferência só leem: nenhuma escreve no Midaz.

### Os passos, na ordem

1. **As fontes.** No BYOC de um tenant só, registre `midaz_transaction_mongodb` (o MongoDB do
   Midaz) **antes de assinar**: a referência lê dela a classificação das rotas. Na Lerian Cloud
   ela é uma fonte de módulo, e o CRM (`plugin_crm`) também. Escreva o escopo da instituição
   à mão, com as marcas compartilhadas: a lista, tabela por tabela, está em "O escopo da
   instituição, tabela por tabela" (seção "Classificar as rotas").
2. **A versão do Midaz que gravou o trimestre.** A tabela de lançamentos que este manual
   descreve é a do Midaz v4.7.0, e ela vale para a versão que **gravou** o trimestre, não para a
   que gera. Subir o Midaz em março não regrava janeiro. A instituição que rodou uma versão
   anterior em algum dia do trimestre passa antes pela conferência abaixo. A rota da perna, a
   rota da transação, o `routeTo` do pacote de tarifa e o `sub_type` se gravam na escrita e não
   se corrigem depois. A metadata das rotas e a da transação se corrigem. Uma lacuna gravada em
   qualquer dia do trimestre recusa o trimestre inteiro, e o trimestre sai pela variante de
   tabela (seção "Retificação").
3. **As rotas e as pré-condições de escrita.** Classifique as rotas como diz "Classificar as
   rotas". Antes de ligar `validateRoutes`, confira as três condições de "Os caminhos da
   tarifa no Midaz v4.7.0". Com o Lender, confira as seis pré-condições e as quatro
   designações de "O Lender: papel, eventos e pré-condições". Este passo aponta para elas e
   não as repete.
4. **Os tipos de conta.** Liste em `contas_ativas` os tipos de conta do ledger, `cliente` ou
   `fora`. Com o Lender, leia antes "As contas `deposit` do Lender" (seção "Classificar as
   rotas"): o valor é por tipo, nunca por conta. Rode as prévias de `tipos_de_conta` e de
   `contas_sem_titular` **antes da primeira geração**. Sem esses tipos, a geração recusa.
5. **O canal.** Escolha uma forma e grave o bloco pela rota do dono do mapeamento: seção
   "Canal", subseção "Aplicar um bloco". Um bloco grande se grava pela API, e não pelo editor
   do console.
6. **A conferência da implantação**, abaixo. Rode-a até ela vir limpa.
7. **A prévia e a geração.** Gere só com a conferência limpa e com as prévias lidas.

### As entradas da conferência

A conferência lê entradas que ninguém copia à mão. Cada uma tem dono e primeira entrega antes
da primeira conferência, e uma mudança em qualquer uma manda rodar as consultas de novo.

- **O arquivo de entradas.** O cliente assina uma lista de pares, na gramática de `case` do
  mapeamento: o canal (valor cru para `01` a `08` e `99`), os tipos de conta (`cliente` ou
  `fora`) e, com o Lender, as contas que cada papel de designação já usou. Quando o cliente
  já salvou um mapeamento de referência que traz o canal e os tipos, um script os lê do
  mapeamento salvo e guarda a última cópia lida. Depois de uma troca para a variante, o mapeamento
  salvo é a variante, sem canal e sem tipos de conta: o script lê a última cópia guardada, e
  nunca a variante.
- **A leitura do Lender.** Quem opera a plataforma (a Lerian Cloud) ou o DBA do Lender (BYOC) a
  faz, com a autorização do cliente, no dia útil antes de cada conferência e depois do
  fechamento do último mês do trimestre. Ela lê, pela API, o plano de cada versão de produto e
  a conta da perna `principal`, a débito, da regra `disbursement`. Pela API interna, lê os
  quatro papéis de designação e a lista dos lançamentos estacionados. Essas rotas internas
  pedem o login de uma pessoa do tenant com a permissão de leitura contábil, e recusam
  credencial de serviço. Um lançamento que o Midaz recusou fica estacionado no Lender, e
  nenhuma leitura do Midaz o vê. Um estacionado do trimestre, de contrato que lança nas
  organizações que o mapeamento lê, bloqueia como um registro relevante da quarentena. Com
  `validateRoutes`, o estacionado por falta de rota é o sinal da lacuna: corrija a rota e
  libere o lançamento, que entra com a data do fato.
- **As listas do cliente.** As contas de empréstimo fora do Lender, conta a conta ou por
  exportação, e as tarifas de empréstimo cobradas à parte (linha (d) da folha de correções).

### A conferência

Rode a conferência depois de cada geração e de novo antes do prazo de envio. Rode-a também a
cada rotina mensal, para achar cedo uma lacuna que só se corrige antes da geração final. Ela
roda para cada organização que o mapeamento lê, e cada linha leva a organização
(seção "Conglomerado", "As rotinas da implantação, por empresa"). As consultas são estas:

1. **As rotas.** Toda rota de transação do trimestre leva as três chaves, e toda rota de
   operação que uma perna usa leva o papel. As prévias de `rotas_do_trimestre` e de
   `rotas_de_operacao_do_trimestre` mostram o que falta. A geração recusa sem elas (RPT-0285).
2. **As pernas sem rota.** A guarda `lancamentos_sem_rota` acha as pernas sem rota de operação,
   fora a conta externa. A guarda `pernas_externas_sem_rota` acha as da conta externa fora de
   um grupo entre ledgers; ela fica em `partes_da_rota`, e a cópia de cada empresa a leva. A
   conferência as lista com a origem de cada uma: a cobrança de
   manutenção ou a tarifa avulsa (`billingChargeId` ou `feeChargeId` na metadata da transação)
   ou o Lender. Ela lista também as pernas de tarifa (`metadata.feeLeg` igual a `"true"`, em
   texto, nunca o booleano) sem rota, e todas as pernas de tarifa por título da rota de
   transação, com a cobrança que as gerou. Com `TRANSACTION_FEE_ITEMS_ENABLED` desligado no
   ledger, o Midaz não guarda a lista de tarifas da transação (`recorded: false`), e a origem
   da tarifa do plano de contas fica só na perna e no título da rota. Pergunte ao cliente o
   valor dessa variável. A lista por título também mostra a liberação dentro de um pacote de
   tarifa.
3. **As tarifas em empréstimo.** A guarda `tarifas_em_emprestimo` acha uma perna de tarifa
   numa transação de empréstimo.
4. **Os grupos entre ledgers.** A guarda `liberacoes_entre_ledgers` acha uma liberação de
   empréstimo dentro de um grupo (`group_id`), e a conferência lista os grupos por título da
   rota de transação. A rota de ponte de cada grupo leva sempre o papel `fora`.
5. **O arquivo das partições.** Uma guarda lê `partition_archive_unit`, as unidades que o
   Midaz apagou (estado `sealed`, `dropped` ou `done`) e que passam do início do trimestre.
   Ela é a `trimestre_arquivado`. A geração recusa, em vez de ler um trimestre vazio.
6. **As contas.** As prévias de `tipos_de_conta` e de `contas_sem_titular`, e a cobertura do
   canal na forma que o cliente escolheu.
7. **O Lender.** As rotas de `disbursement` de cada produto contra o modo do IOF que o cliente
   declarou: uma rota com os dois modos manda o trimestre à variante. Os quatro papéis de
   designação têm de ter, em cada organização e ledger em que um plano lança, a conta
   designada com rota de operação. A conferência é um indício, porque o Lender usa o
   próprio livro de rotas e uma rota criada à mão no Midaz a engana: a prova é a consulta das
   pernas sem rota. Um 404 ou uma rota que falta antes de qualquer lançamento se corrige para a
   frente. O trimestre só vai à variante quando a consulta acha perna gravada sem rota.
8. **Os tomadores.** A lista dos tomadores cuja liberação não conta como uso do canal remoto,
   por canal remoto e pessoa, e a saída dos titulares que ela excluiu (seção "Canal",
   "Tomadores cuja liberação não conta como uso do canal remoto (USUREMOT)").
9. **A folha de correções do 08.** Seção "Liberações fora da regra do 08", "A folha de
   correções do 08". A consulta falha, em vez de tirar o principal inteiro, quando uma
   liberação não tem débito numa conta do principal ou de empréstimo conhecida.
10. **Os lançamentos tardios.** As linhas com `operation.created_at` no trimestre e
    `recorded_at` depois do instante da geração, e as reversões gravadas depois dele cujo
    `parent_transaction_id` aponta para transação com perna no trimestre. A reversão tem a data
    dela, fora do trimestre, e mesmo assim tira a transação desfeita do trimestre. O Midaz
    aplica a linha no motor antes de projetá-la no PostgreSQL, e a projeção é eventual. Por isso
    fixe o instante antes de cada geração: leia a projeção numa hora C, logo antes de pedir a
    geração, e use C menos 10 minutos. A mesma hora vale para a consulta dos tardios dessa
    geração. Leia também a quarentena do Midaz e os dois hashes de recuperação do tenant: uma
    transação de duas fases cuja efetivação ficou presa tira a liberação do 08, e a consulta
    dos tardios não a vê. Essa leitura pede um operador da plataforma com acesso ao Redis e à
    quarentena do Midaz. Uma linha achada depois da geração manda gerar de novo ou retificar
    (seção "Retificação"). Gerar de novo sem refazer a linha esconde o sinal.

Quem lê um resultado limpo sabe só isto: o que o Midaz tinha aplicado até o instante
I (a hora C menos 10 minutos) já estava no PostgreSQL quando o Reporter leu. O que veio entre I
e C não tem essa garantia. A consulta dos tardios cobre o que veio depois.

### A prévia

A prévia de uma consulta devolve no máximo 100 linhas (20, quando o pedido não diz) e dá 10
segundos a cada leitura. Ela nunca grava o mapeamento. Uma consulta que passa disso, num
ledger grande, abre-se mês a mês ou rota a rota: copie a consulta para a prévia com o filtro do
mês ou da rota. As linhas cortadas pelo limite não recusam: a resposta diz que há mais.

A prévia lê só uma consulta que lê uma tabela. Ela recusa (RPT-0143) a consulta que lê as
linhas de outra consulta e a que filtra pelos valores de outra, porque esses valores só
existem depois que uma geração os lê. Por isso o manual manda abrir só consultas de
tabela, e diz qual abrir no lugar de uma composição.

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

Adotar uma versão nova do documento mantém o mapeamento em vigor.

Recomeçar pela referência troca o mapeamento pelo da referência e leva junto o que o cliente
escreveu. A classificação das rotas mora no Midaz, na metadata das rotas, e por isso o recomeço
a **mantém**. Isto vale para o que o Reporter guarda:

- **Fica:** os contatos, o `ispb`, o `conferidoEm` e os outros campos preenchidos à mão. O canal
  de valor fixo é um desses campos, e por isso fica: o recomeço não o devolve como pendência.
  Ficam também as linhas escritas à mão num conjunto que a referência ainda deixa para escrever,
  quando o contrato da versão aceita toda linha (campos, obrigatórios, valores e grão). Ficam as
  fontes adicionais do conglomerado e as consultas que só elas leem (as cópias da seção
  "Conglomerado"), quando a referência tem o conjunto para recebê-las. Ficam com elas as guardas
  da cópia (`lancamentos_sem_rota_b`, `pernas_externas_sem_rota_b` e as duas dos empréstimos) e
  a forma do canal que a cópia tem; a cópia fica como estava, e a opção que a líder trocou
  depois (outra forma do canal, uma cadeia de mesma titularidade, a marca do Pix) não chega a
  ela. Se a referência nova traz uma consulta com o nome de uma cópia, o recomeço recusa e diz o
  nome: renomeie a cópia.
- **Volta como pendência:** a ligação do canal que vem de consulta (coluna, metadado, rota ou o
  bloco misto do Lender). A referência não tem consulta de canal: ela deixa `canal` e
  `canalRemoto` como lacuna, e o recomeço traz essa lacuna de volta. Voltam também os conjuntos
  declarados vazios e o conjunto cujas linhas o contrato não aceita mais: cada um mostra de novo
  o motivo que falta. O rascunho mostra essas pendências e não pode ser aprovado antes de
  resolvê-las.
- **Volta sem pendência, e a geração recusa:** a lista padrão de tipos de conta em
  `contas_ativas`. Isto não é uma lacuna do rascunho. A geração recusa até a instituição
  listar os tipos de novo.
- **Volta ao valor padrão, sem aviso:** os blocos de opção (devolução de Pix, mesma
  titularidade, canal do 03 e os outros), que trocam consultas da referência. Depois do
  recomeço, a consulta da referência volta com o padrão (a referência classifica a devolução
  enviada pela rota, o mesmo conjunto de titulares e o canal da contratação). O rascunho não
  mostra pendência nenhuma e pode ser aprovado, e os números mudam sem aviso se a
  instituição usava outro valor. Antes de aprovar, confira em cada opção que a consulta é a
  que a instituição escolheu, e escreva de novo pelos blocos deste manual os que ela trocou.

Depois de gravar o canal de novo, confira que a cópia de cada empresa segue a forma de canal
que a líder escolheu. Se a forma mudou, escreva a cópia de novo pelo bloco.

## Para o Banco Central

Esta seção diz a forma do arquivo que o Reporter entrega e o que se confere no primeiro envio.
O `BACEN.ZIP` leva os oito TXT na raiz, sem pasta (M p.25).

- **Fim de linha.** O arquivo leva CR LF entre os registros e nada depois do último. O manual
  do Banco Central não nomeia o byte do fim de linha. Ele pede TXT posicional em ISO 8859-1
  (M p.5 e p.25), conta como linha a linha em branco e manda remover a que sobra
  depois da última linha com conteúdo (M p.28). CR LF sem nada depois do último registro é a
  forma de menor risco, e é uma escolha da Lerian. O primeiro envio a confirma.
- **Compactação.** Toda entrada do zip leva Deflate convencional. O FAQ do STA, item 2.4, pede
  Deflate convencional, e não Deflate64.
- **Data das entradas.** Toda entrada do zip leva a data DOS 1980-01-01 00:00. É uma escolha da
  Lerian: nada no arquivo vem do instante ou da máquina, e os mesmos arquivos TXT dão os
  mesmos bytes do zip na mesma versão do Reporter. O fluxo comprimido é o do Go e pode mudar
  entre versões do Go. O arquivo já guardado não muda, e a proveniência congela o checksum
  dele.

### Antes do primeiro envio

- **Quem envia.** O operador do STA tem de estar cadastrado como representante da instituição
  do cabeçalho (M p.25, item 5). Num conglomerado, o cabeçalho leva a líder, e só ela envia
  (M p.25, item 4).
- **O operador no STA.** O operador precisa de credencial no Sisbacen e de cadastro na
  transação PSTA300. O máster da instituição controla esse cadastro (página do STA, a que a
  M p.25, item 5, aponta). Sem ele, o operador não entra no STA.
- **A janela de manutenção do STA.** O Banco Central reserva o STA das 0h à 1h de segunda a
  sábado e das 0h às 12h de domingo para manutenção (página do STA). Não deixe o envio para
  essas horas.
- **Sisbacen da instituição.** A instituição autorizada precisa do cadastro no Sisbacen
  (M p.28, VCRD3001, causa 4). Sem ele, o envio sai recusado.
- **A instituição não autorizada não envia.** Se a instituição não é autorizada a funcionar
  pelo Banco Central, não envie o 6209 e não peça dispensa (M p.27, VCRD3001, causa 3).
- **O identificador.** O ISPB ou a raiz do CNPJ do cabeçalho é o da própria instituição
  autorizada, nunca o de outra empresa do grupo (M p.28, VCRD3001, causa 5).
- **Contatos no Banco Central (M p.37).** Dúvida de preenchimento vai a
  estatisticas.spb@bcb.gov.br, e dúvida de envio a suporte.ti@bcb.gov.br.

### O que se confere antes e no primeiro envio

- **O conferidor da Lerian.** Rode-o sobre o `RASCUNHO_BACEN.ZIP` antes de aprovar e sobre o
  `BACEN.ZIP` antes de enviar (seção "A rotina de cada trimestre").
- **O ambiente de homologação do STA.** Ele existe (`https://sta-h.bcb.gov.br/sta`). Não se
  sabe se ele trata o código ASPB009. Confira na consulta de tipo de arquivo desse ambiente se
  o código aparece na lista. Um código listado mostra só que o tipo está cadastrado. Ele não
  prova que o validador do 6209 o aceite.
- **O primeiro envio.** O status do envio no STA vem como "arquivo rejeitado" quando a validação
  falha, de arquivo ou de conteúdo (M p.26). A razão de um problema do arquivo está no CRD, no
  menu Documentos > Processamento, com o protocolo de recebimento do envio (M p.25). Os erros
  de conteúdo vêm no arquivo de resposta do STA (seção "Quando o Banco Central recusa").
- **Os erros do zip (M p.28).** "ECAR001 – Erro: lista de arquivos dentro do zip incorreta"
  diz que faltam arquivos, que um nome está errado (um espaço antes ou depois do ponto, ou
  `DATABASE.TXT.TXT`) ou que os arquivos estão numa pasta. As mensagens sobre linhas
  inexistentes ou sobre a quantidade de caracteres diferente da informada vêm de um número de
  linhas diferente do cabeçalho ou de uma codificação que não é ISO 8859-1. Se elas aparecerem
  no primeiro envio, o fim de linha é a primeira suspeita, e a codificação, a segunda: é uma
  leitura nossa, e não uma regra do manual.

## Fonte primária

- `schema/6209-manual-v2.0.8.pdf`: manual do Banco Central, versão 2.0.8, de 16/12/2026.
- `schema/normas/IN-BCB-335-2022.md` e `schema/normas/IN-BCB-793-2026.md`: transcrição das
  duas normas.
- O Informe Arranjos de Pagamento nº 1/2026, de 23/12/2026, "Prazos para adequação e
  retificações": repete as datas da IN 793 e a lista da IN 335. Não diz se a retificação é
  obrigatória, nem que tabela vale para os trimestres retificados.
- A página de leiautes do Banco Central:
  `https://www.bcb.gov.br/estabilidadefinanceira/leiautedocumentoscrd`. Desde 21/12/2026 ela
  entrega a v2.0.8, igual à nossa cópia (em 20/12 ainda servia a v2.0.7).

A pasta `schema/` é material de curadoria e **não entra** no pacote da versão publicada. O
manual, este arquivo, entra.
