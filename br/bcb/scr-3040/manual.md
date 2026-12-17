# SCR Documento 3040 - Dados Individualizados de Risco de Crédito

> Documento de leitura. Explica o que este regulatório é e o que a instituição precisa
> configurar para gerá-lo. **Não repete o contrato**: campos, formatos, domínios e lacunas
> estão em `contract.yaml`, e é ele que vale.

## O que é

Remessa **mensal** ao Sistema de Informações de Crédito (SCR) do Banco Central, uma por
data-base (`AAAA-MM`): cada cliente, as operações de crédito dele, os vencimentos, as
garantias e as informações adicionais. Fontes oficiais fixadas em `schema/` (origem, data e
SHA-256 em `schema/README.md`).

O esquema oficial vem dentro do validador
(`SCR3040_Validador.zip`) e está fixado em `schema/scr3040.202607.xsd` (ver `schema/README.md`).
O validador oficial (Java) não está neste repositório: **rode-o sobre o arquivo gerado antes de enviar.** O BACEN só aceita o `NomeDoArquivo_VALIDADO.zip` que o validador gera; o XML original e qualquer zip feito por outra ferramenta são recusados (regra B02; manual do validador, §D).

## O que esta versão cobre

Cabeçalho (`Doc3040`), `Cli`, `Op`, `Venc`, `Gar` e dois `Inf`: 1002 (adquirida de pessoa não
integrante do SFN, hoje só a recompra de consignado) e 1701 (reestruturação), mais o `Inf`
de saída da operação que deixou a instituição no mês. Ficam fora `Agreg`, `Sicor`, `ConIpocs`,
`Estagio`, `Perda` e os demais `Inf`, e de `ContInstFinRes4966` tudo menos `ClasAtFin`, `CartProvMin`, `VlrContBr`, `VlrJusto`, `TJE` e `RendMes`.

**`CartProvMin`.** Sai em `ContInstFinRes4966`, depois dos `Inf`, quando o Lender traz a coluna `provision_carteira`: a carteira
(C1 a C5, Res. BCB 352 art. 81) da provisão do contrato, que uma garantia vinculada baixa para a de menor provisão. Fica ausente na
operação que saiu no mês e na sem medição de provisão.

**`VlrContBr`.** Sai no mesmo `ContInstFinRes4966`, quando o Lender traz a coluna `gross_carrying_amount`: o valor contábil bruto do
contrato (Res. BCB 352 art. 73 ou 75), o da medição de onde vem a provisão, `0.00` no contrato baixado a prejuízo. Fica ausente na operação
que saiu no mês (a crítica C79 a isenta) e na sem medição de provisão. Quando só um dos dois atributos tem valor, o elemento sai só com ele.

**`ClasAtFin`.** Sai no mesmo `ContInstFinRes4966`, pela coluna `asset_classification` do Lender (Anexo 40: 1 custo amortizado, 2 valor
justo em outros resultados abrangentes, 3 valor justo no resultado): o grupo 3.2.1 (10, 20 ou 30) da conta de categoria do ativo que o plano
contábil da versão do produto mapeia. Quando o plano não mapeia essa conta, a operação sai em aberto no rascunho, só na linha dela, e o
operador do cliente informa o valor antes de aprovar. O contrato não distingue linhas, então essa pendência abre em toda operação do plano
sem a conta, inclusive a que saiu no mês e a de modalidade ou natureza fora da C70: na saída o template descarta o valor (a C70 a isenta);
fora do escopo da C70 o valor sai no arquivo. O remédio é mapear a conta de categoria do ativo no plano da versão. `ClasAtFin` 2 fora das modalidades 14 e 18
fica recusado pela C78.

**`VlrJusto`.** Sai no mesmo `ContInstFinRes4966`, pela coluna `fair_value` do Lender (I p.128, f): a marcação do contrato a valor justo
vivo na data-base, `0.00` no contrato baixado a prejuízo, e nada no custo amortizado e na operação que saiu no mês. O contrato não pede o
valor por linha: uma operação com `ClasAtFin` 2 ou 3 sem valor sai sem o atributo, e a C77 (SCR3040_Criticas.xls, Campos Obrigatórios, linha 77) recusa a remessa, fora da saída 03xx.

**`RendMes`.** Sai no mesmo `ContInstFinRes4966`, quando o Lender traz a coluna `month_income`: as rendas do mês da operação
(I p.129, h), o que ela reconheceu no mês como juros e como amortização dos custos de transação e dos valores recebidos diferidos,
líquido do que estornou. Multa e mora ficam fora, inclusive as que um reescalonamento levou à renda suspensa do estágio 3 (salvo o limite da lacuna `cont-inst-fin-res4966`). Os juros que o art. 17 da Res. CMN 4.966 suspende só entram quando um recebimento
os reconhece, então o valor pode ser negativo. Sai também na operação que saiu no mês e na baixada a prejuízo: a crítica C85 isenta
só esta, e o Lender publica a coluna em toda linha.
Lacuna declarada (`rendmes-renda-depois-da-saida`): na linha da operação que saiu no mês, o Lender soma também a renda que o
razão lança depois desse mês, até o mês anterior ao do próximo fato do ciclo de vida da operação. Para o cliente, isso quer dizer
que o valor do mês da saída pode diferir do balancete desse mês pelo valor lançado depois, que o total de `RendMes` ao longo dos
meses fecha com o razão nos lançamentos que ela soma,
menos a multa e a mora do estágio 3 que um movimento do pool consome (migration 000598 do Lender; salvo o limite da lacuna `cont-inst-fin-res4966`), e que a publicação seguinte a um lançamento posterior gera versão nova da data-base da saída, que
o compliance do cliente avalia como retificação.

**`MetodDifTJE`.** O binding de referência escreve `N`: o Lender apropria juros e custos de transação só pelo método da taxa de juros
efetiva, nunca pela metodologia diferenciada do art. 75 da Res. BCB 352 (I p.9). A instituição cujo contador adote a diferenciada troca
o valor para `S` no binding dela.
Até a 1.8.0 este campo era manual, e o Reporter, ao partir da referência, só guarda o valor digitado de um campo que a referência nova ainda deixa
manual: adotar a 1.9.0 troca por `N` o valor digitado antes, `S` inclusive, sem aviso. A instituição que usa a diferenciada deve voltar o valor
para `S` no binding dela logo depois de adotar a versão.

**`TJE`.** Sai no mesmo `ContInstFinRes4966`, pela coluna `effective_interest_rate` do Lender (I p.128, g): a taxa de juros
efetiva, a que desconta os fluxos de caixa esperados ao valor contábil bruto, em percentual anual, na taxa de reconhecimento em vigor
na data-base. Atende a crítica C73, que a exige de `ClasAtFin` 1 ou 2 com `MetodDifTJE="N"`. A operação que saiu no mês é isenta (C73)
e o template não a escreve nela. A C73 segue aberta onde a TJE vem vazia (lacuna `indx-pos-fixado`): taxa flutuante, operação sem `ClasAtFin` (cuja TJE o rascunho não abre para o operador), taxa por trecho de cronograma e taxa que a execução não resolve. A Obs 1 pede a taxa na origem do instrumento; o binding escreve a em vigor na data-base, que depois de uma renegociação do art. 23 ou de uma tranche nova é a taxa efetiva que o ajuste fixou e a mesma que gera `RendMes` (lacuna `cont-inst-fin-res4966`). Antes de adotar esta versão, a instituição precisa do Lender com as migrations 000540, 000575, 000589 e
000590 aplicadas e com a coluna `fair_value` em `scr_operation_current`, senão o binding lê uma coluna que não existe e a leitura falha. A instituição com contratos a valor justo adota a 3040 1.11.0 e a 3042 1.4.0 juntas: com o 3042 em versão anterior, a correção de um contrato a valor justo sai sem `VlrJusto`. Sem a migration 000598 do Lender, a `RendMes` do estágio 3 ainda conta a multa e a mora que um recebimento tira da renda suspensa (lacuna `cont-inst-fin-res4966`).

**Operação que saiu no mês.** O Lender entrega a linha uma vez, no mês da saída, com `exit_type` (0301, 0302,
0303, 0304, 0310, 0311, 0316 ou 0317), e o template escreve um `Inf` de saída: sem `ProvConsttd` e sem `Venc`
(Instruções p.89, "Informações proibidas"); `Cd`, `Ident` e `Valor` só saem quando têm valor (p.88-95). No 0316,
`Cd` é o IPOC novo, que o Lender publica pronto (`exit_ipoc`), e `Qtd="02"` é o motivo renegociação (Anexo 34, p.95). Lacunas
declaradas em `saida-do-mes`: 0311 `Ident` e `Cd`, 0316 `Valor` do art. 22 e 0303 e 0304 `Ident` de cessionário sem CNPJ.
Na cessão, o Lender manda 0303 quando o cadastro do fundo traz a marca "integrante do SFN" e 0304 quando não traz;
sem marca é o padrão, e nada muda para quem já envia. Dois textos do BCB apontam em sentidos opostos: as Instruções de
Preenchimento do Doc3040, item 2 "Instruções gerais para os FIDCs", escrito para a entrega do próprio FIDC (Instrução CVM
504, art. 2º), diz que, na interpretação de todo manual, leiaute e instrução, o FIDC conta como "pessoa integrante do SFN"
(leva ao 0303); a instrução da "natureza da operação" manda a instituição usar as naturezas 03, 15 e 16 nas negociações
com FIDCs, sendo a 03 a aquisição de quem não é integrante (leva ao 0304). Cada cliente marca cada fundo pela sua própria
leitura de conformidade desses textos.

O arquivo **não é particionado**: `Parte="1"` e `TpArq="F"` (Instruções p.8). `TotalCli` é a
contagem de `Cli` do arquivo; ver a lacuna `cli-por-holder`.

## De onde vem cada grupo

| Grupo | Fonte | Observação |
|---|---|---|
| `Doc3040` (CNPJ) | organização do Midaz | a raiz de 8 dígitos é cortada pelo motor |
| `Doc3040` (responsável, metodologias) | perfil de reporte da instituição | sem fonte viva: pendência |
| `Cli` | Lender (`scr_operation_current`, `scr_connected_counterparty_current`) e CRM do Midaz | o Lender nomeia o titular; o CRM dá documento, tipo e criação; o vínculo dá `CongEcon` |
| `Op` | Lender (`scr_operation_current`) | uma linha por contrato no livro na data-base |
| `Op` (`IPOC`, `Inf` 0316 `Cd`) | Lender (`scr_operation_current`, colunas `ipoc` e `exit_ipoc`) | composto pelo Lender, o template só imprime |
| `Venc` | Lender (`scr_maturity_current`) | um atributo `vCOD` por código com valor |
| `Gar` | Lender (`scr_guarantee_current`) e CRM | o garantidor pessoal tem o documento lido do CRM |
| `Inf` 1002 e 1701 | Lender (`scr_operation_current`) | só as operações que têm a data |
| `Inf` de saída | Lender (`scr_operation_current`) | só a linha com `exit_type` |

O **Lender só publica o documento do titular dentro do IPOC**: o de uma pessoa física leva o CPF
inteiro (`ipoc` e `exit_ipoc`). O binding de referência junta as consultas em
memória, depois da leitura: o titular (`holder_id`, `midaz_organization_id`) vai ao CRM e
volta com o documento.

`IPOC` é obrigatório. Se o Lender publica `ipoc` NULL para uma operação, o Reporter recusa a geração
inteira com `RPT-0138`, que nomeia o campo e a linha, e não gera rascunho. O `ipoc` fica NULL quando a
versão do produto não tem modalidade SCR, o documento da instituição não é um CNPJ válido ou o documento do
titular é inválido. A modalidade a instituição declara na versão, no Lender; o CNPJ da instituição e o documento
do titular o Midaz não deixa mudar, e a correção pede a operação Lerian. O Lender republica a data-base e a
geração sai de novo.

## O que a instituição configura

1. **Fontes de dados.** Três: `lender` (o Postgres do tenant), `midaz_onboarding` e `plugin_crm`.
2. **Escopo da fonte `lender`, escrito à mão.** A proposta automática de instituições só cobre
   a tabela de organização do Midaz e tabela com coluna `organization_id`, e as visões do
   Lender têm `midaz_organization_id`. No escopo da instituição, liste as **quatro visões**
   (`scr_operation_current`, `scr_maturity_current`, `scr_guarantee_current`,
   `scr_connected_counterparty_current`), pelo mesmo
   nome sem schema que as consultas usam, cada uma com a condição
   `midaz_organization_id = <organização da instituição>`. Sem isso o Reporter recusa a leitura.
3. **Permissão no banco do tenant do Lender**, para o papel de banco do Reporter, e nada mais:

       GRANT SELECT ON scr_operation_current, scr_maturity_current, scr_guarantee_current, scr_connected_counterparty_current TO <papel do Reporter>;

   O Reporter só lê as quatro visões, nunca uma tabela operacional do Lender. A migração do
   Lender não dá esse grant: o papel é por ambiente.
4. **Job do Lender ligado.** O dataset só existe depois que o job diário de publicação roda
   para a competência; o 3040 de um mês lê a última versão publicada dela.
5. **Os campos pendentes**, abaixo.

## A conferência antes de aprovar

O BACEN só aceita o `<arquivo>_VALIDADO.zip` do validador dele (regra B02): antes da aprovação, o Reporter roda o validador `bcb-scr3040` sobre o rascunho.

## A versão que a remessa leu

As consultas que leem as quatro visões declaram, no binding de referência, a coluna de versão
(`version`) e a de digest (`dataset_digest`). Com isso o Reporter guarda, junto com a remessa, a
versão de cada visão que ela leu. Nos documentos recentes, em rascunho ou já aprovados (por padrão,
gerados nos últimos 400 dias e conferidos de hora em hora), ele marca a remessa quando a visão
passa a mostrar outra versão da mesma data-base.

A marca não muda o arquivo e não impede a aprovação: ela diz que a fonte publicou outra versão do
período. Gerar de novo, com a `remessa` somada de um, é decisão da instituição. A versão é da
competência inteira do banco de origem, não só da instituição: uma correção de outra instituição do
mesmo banco também marca.

Quem assinou a versão 1.0.0 recebe a declaração adotando a 1.1.0 e recomeçando o mapeamento a
partir da referência. O recomeço mantém o que foi preenchido à mão nos campos e as fontes
acrescentadas, mas não mantém os valores informados em `manualOverrides`: copie essa lista antes de
recomeçar e informe-a de novo depois. Quem personalizou o mapeamento acrescenta
`sourceVersion: {column: version, digest: dataset_digest}` a cada consulta que lê uma das três
visões: recomeçar trocaria as outras edições pela referência. Adotar sem uma das duas coisas deixa o
mapeamento sem a declaração, e a remessa não é marcada.

A versão 1.6.0 lê o IPOC do Lender em vez de compô-lo. Adote-a só depois que o Lender do ambiente
publicar `ipoc`: sem a coluna, a leitura da visão falha. Quem personalizou o mapeamento acrescenta
`IPOC` e `exitIpoc` ao `Op`. Num rascunho, ao corrigir `Cli.document` ou `Cli.Tp`, corrija também o `IPOC` de cada operação do cliente e o
`exitIpoc` de cada saída 0316 dele: a correção não os recompõe, e a crítica do BACEN recusa o IPOC que não bate com o `Cli`.
O `exitIpoc` de uma 0316 tem de ser igual ao `IPOC` (já corrigido) da operação sucessora na mesma remessa: a crítica do BACEN exige que o `Cd` da 0316 bata com o IPOC de outra operação do arquivo.

Quem adota a versão 1.4.0 antes de o ambiente ter a visão `scr_connected_counterparty_current` do
Lender, o grant do Reporter nela e a visão no escopo da fonte `lender` falha na geração: a leitura
não acha a relação. Quem personalizou o mapeamento acrescenta a consulta `conglomerados`, o junte
dela em `clientes` e o mapeamento `Cli.CongEcon` da referência. O vínculo que o operador grava
aparece a partir da próxima data-base publicada depois dele; um mês gerado de novo lê o grupo
vigente naquela data-base (DEC-LMS-95).

## Rascunho até a instituição completar

O binding de referência declara `generatable: false`: o arquivo sai como **rascunho**, com
estes campos em branco, porque o leiaute os obriga e nenhuma fonte viva os tem:

- `Doc3040`: `NomeResp`, `EmailResp`, `TelResp` (`DDTTTTTTTT`) e `MetodApPE` (C ou S);
- `Op`: `OrigemRec` (Anexo 4) e `CEP`;
- `Cli`: `Autorzc` e `PorteCli`. `FatAnual` vem do CRM (renda mensal do PF, faturamento anual do PJ), e o titular sem esse valor sai em aberto só na linha dele para o operador digitar antes de aprovar; `TpCtrl` só sai para PJ.

Informe-os em `manualOverrides` do binding da instituição ou ligue uma fonte. Passam a ser
campos comuns do arquivo.

## O que o documento escolhe por você

Cada escolha (`NatuOp`, `Indx` e `PercIndx`, `Cd`, `PercGar` ou `VlrOrig`, só reais, data-base)
está comentada em `template.tpl` e nas lacunas de `contract.yaml` (`q4-natuop-ccb-comprada`, `indx-pos-fixado`).

## O que este documento ainda não entrega

A lista completa, com quem responde cada item, é o `knownGaps` de `contract.yaml`. As que mais
pesam para a remessa:

1. **As sete perguntas regulatórias** (IPOC, unicidade do `Contrt`, bloco `Gar` e Anexos 12 e
   47 a 49, `NatuOp` de CCB comprada, `CaracEspecial 01` e `Inf 1701` depois da conversão,
   Anexo 42, primeira data-base depois do corte): **a remessa desta versão não é enviável**
   até a consulta ao BACEN responder.
2. **A operação que saiu do livro no mês** sai com `Inf` de saída; as lacunas dele estão em `saida-do-mes`.
3. **Garantia de contrato carregado** só a partir da data-base que contém o dia da carga.
4. **`Cli.IniRelactCli`**: sai o menor entre o dia civil da criação do titular no
   CRM (America/Sao_Paulo) e o contrato mais antigo dele no Lender, em qualquer estado (liquidado,
   refinanciado, baixado ou vendido também contam; o carregado conta pela data da CCB original).
   Nunca depois de uma `DtContr` do mesmo cliente, e nunca avança de uma remessa para outra
   enquanto existir um contrato mais antigo.
5. **`Venc` 205 a 290** sem a dedução da renda não recebida em stop accrual.
6. **Indx na taxa flutuante**: o XSD exige `Indx` em todo `Op`; a taxa flutuante sai sem ele
   (`indx-pos-fixado`) e não valida enquanto o Lender não publicar o percentual do indexador.
