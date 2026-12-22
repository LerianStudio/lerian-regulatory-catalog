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
2. **As rotas.** A lista de exemplo se troca pelas rotas de transação da instituição. Veja
   "Classificar as rotas".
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

A unidade de contagem de cada código está em "Como o Reporter conta".

Crédito rotativo e juros (OPEINTRA): **os acréscimos do saldo usado do crédito rotativo são
declarados** (operação 10), uma operação por acréscimo (FAQ 6.5.13, M p.35: "contando-se uma
operação a cada acréscimo"). O exemplo do próprio manual (M p.36) se contradiz, e esta
primeira versão segue a FAQ 6.5.13. Os
**juros** (operação 09) vêm do Midaz quando ele os debita da conta do cliente, e vão em
`intrabancariasDeclaradas` só quando o ledger não os registra. É um ou outro, nunca os dois:
o template soma o lido e o declarado da mesma chave, e o juro entraria duas vezes.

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
