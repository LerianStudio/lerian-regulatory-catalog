# Homologação contra o Midaz

Prova que os documentos do catálogo geram o arquivo certo a partir de um razão
**Midaz de verdade**, e não de linhas escritas à mão num banco de teste.

Três peças, e a separação entre elas é o que dá valor ao resultado:

| Peça | O que é |
|---|---|
| `scenario/*.json` | Uma contabilidade fictícia: organização, plano de contas COSIF (cada rubrica é uma conta do Midaz com a natureza dela), rotas contábeis e lançamentos datados |
| `expected/*.json` | O gabarito de cada documento, **escrito à mão** a partir dos lançamentos. Nunca calculado pelo script nem pelo Reporter, senão a conferência compararia o motor com ele mesmo |
| `homologate.py` | Monta o cenário **só pela API do Midaz**, confere o razão, gera no Reporter e compara cada arquivo com o gabarito |

## Os cenários

| Cenário | Perfil | O que cobre |
|---|---|---|
| `a-pagare-ip` | IP emissora pré-paga e credenciadora | conta pré-paga, recursos de clientes, controle de compensação, liquidação, fluxos do emissor e do credenciador; **hold → commit, hold → cancel e estorno** |
| `b-crediflex-scfi` | Sociedade de crédito, financiamento e investimento | aceite cambial, saldo credor em conta de empréstimo, obrigação zerada no mês, estorno, e uma **retificadora** real do elenco — (-) Perda Esperada sobre Empréstimos, credora dentro do grupo 1 — sem natureza declarada no binding |
| `d-calendario` | **Sintético, declarado como tal** | fevereiro de 2026 termina num sábado: balancete fechado no último dia útil, volume de sábado e domingo no primeiro dia útil de março, e o 4111 de sábado recusado |
| `c-cobertura` | **Sintético, declarado como tal** | toda linha do 4111 que A e B não alcançam; lançamento na linha-mãe e em subcontas do cliente (soma da árvore); fluxo de agosto fora da janela; corte diário (dia 15 x dia 30); lançamento depois da data-base; grupo 2 e uma retificadora do PL ((-) Capital a Realizar, devedora) |
| `e-cheque-especial` | **Sintético, declarado como tal** | cheque especial no saldo de uma conta de depósito: o débito acima do saldo fica só com a parte coberta na rubrica do depósito (que vai a zero, nunca negativo) e o excedente vira uma operação companheira (`OVERDRAFT`) na rubrica de Adiantamentos a Depositantes que a rota declara; um crédito quita primeiro o adiantamento; um débito com saldo zero sai com a perna original de valor 0 |
| `f-bloqueio` | **Sintético, declarado como tal** | bloqueio judicial como a transação BLOCK do Midaz: o valor vai do saldo `default` para um saldo `bloqueio` da mesma conta, sob a mesma rubrica, e o depósito continua inteiro no 4010 e no 4111 (o bloqueio limita o que se gasta, não o que se deve); o desbloqueio (UNBLOCK) devolve parte |
| `g-livros-multiplos` | **Sintético, declarado como tal** | a instituição é a organização: dois ledgers (Contas e Tesouraria) lidos juntos pelo escopo só de organização, e lançamentos CROSS-LEDGER entre eles pela API v2 — cada parte fechada contra a `@external/BRL` do ledger com a rubrica da rota-ponte, que zera na soma dos livros. A v2 não retrodata: o 4111 do dia e o 4010 do mês dos lançamentos ficam como recusa esperada até o período fechar |
| `h-cnpj-alfanumerico` | **Sintético, declarado como tal** | organização com CNPJ no formato alfanumérico da Receita (`LR4ZAB12000138`): o Midaz o aceita no `legalDocument`, o Reporter o normaliza, e a raiz do cabeçalho sai com letras (`cnpj="LR4ZAB12"`) no 4010 e no 4111 |
| `i-efinanceira-cadastro` | **Sintético, declarado como tal** | o evtCadDeclarante da e-Financeira (`br.rfb.efinanceira-cad-declarante`): só uma organização, criada com o endereço, sem ledger nem lançamento; o original aprovado e baixado, uma retificação com recibo, as recusas do pedido (recibo na original, retificação sem recibo, recibo fora do formato, segunda original) e as duas regras do contrato que recusam a geração (município de outra UF, residências sem `BR`) |
| `j-efinanceira-completo` | **Sintético, declarado como tal** | o evtCadDeclarante com TODO opcional preenchido (GIIN, categoria, tpNome, tpEndereco), três tipos de entidade e duas residências, numa organização nova de CNPJ alfanumérico (`EF9J2K7A000114`) e `line1` com vírgula e pontos (`Av. Brasil, 1.500 sala 10.0`, escrito como veio); o original julgado e só então aprovado; uma retificação a pedido (3); uma retificação corrigida no rascunho (`municipio`) com o mesmo id antes e depois; e as recusas de pattern na geração (apóstrofo no nome, GIIN com a letra O, logradouro de 147), com o logradouro de 146 e a cidade de 40 gerando um `enderecoLivre` de 199 que o XSD aceita |
| `k-efinanceira-sem-original` | **Sintético, declarado como tal** | o declarante cujo original foi enviado por outra ferramenta: a primeira geração no Reporter é uma retificação com recibo, aceita sem original (`filing.remittance.reference`), julgada e aprovada; depois dela, um original é recusado com `409 RPT-0203` |
| `l-efinanceira-exclusoes` | **Sintético, declarado como tal** | as duas exclusões da e-Financeira (`br.rfb.efinanceira-exclusao` e `br.rfb.efinanceira-exclusao-efinanceira`) sobre a organização do cenário J: um evtExclusao e um evtExclusaoeFinanceira julgados elemento a elemento (este com o recibo de 49 posições, o maior do formato), um evtExclusao com o recibo de 15 posições, o menor, um recibo fora do formato recusado na geração em cada documento (`400 RPT-0140`), e o mesmo recibo gerado duas vezes — dois rascunhos aceitos, o anterior `supersededBy` o mais novo, porque sem remessa não há regra de original |
| `m-efinanceira-abertura` | **Sintético, declarado como tal** | a abertura da e-Financeira (`br.rfb.efinanceira-abertura`) sobre a organização do cenário J: o original de 2026-06 com as datas do semestre, o responsável pela RMF digitado com pontuação (sai só com os algarismos), três responsáveis pela e-Financeira escritos à mão (`rows`) fora da ordem dos CPFs e o representante legal, julgado e só então aprovado; uma retificação sem o representante legal; as duas datas no último dia do semestre (bordas aceitas); uma abertura no meio de 2026-12 (`dtInicio`) e um encerramento no meio (`dtFim`); o CNPJ do responsável pela RMF e dois CPFs com o dígito verificador errado, gerados e escritos como digitados (o Reporter confia na origem do dado; quem confere os dígitos é a Receita); as recusas na geração — data fora do semestre e fim antes do início (`400 RPT-0140` com as datas do semestre), semestre em setembro, `indRetificacao` 3, retificação sem recibo — e a segunda original do semestre, com outra data inicial (`409 RPT-0197`) |
| `n-efinanceira-fechamento` | **Sintético, declarado como tal** | o fechamento da e-Financeira (`br.rfb.efinanceira-fechamento`) sobre a organização do cenário J, com os indicadores informados ou, na 1.1.0, derivados (`fromFilings`): o original de 2026-06 com movimento (`FechamentoMovOpFin` 1) e `sitEspecial` 0 pelo padrão, julgado e só então aprovado; uma retificação com recibo que acrescenta `ContasAReportarCRS` e `ContasAReportarFATCA` 0 (na ordem do XSD); o original de 2026-12 sem movimento (0), com CRS e FATCA 0 derivados do cadastro do J; uma retificação de 2026-12 com encerramento no meio (`dtFim` 2026-11-30) e `sitEspecial` 1 (extinção); o indicador de movimento ausente, derivado 0, e a prévia que confere a origem dos três; as recusas na geração (`400 RPT-0140`) — `sitEspecial` 4, `contasAReportarCRS` 1, `fechamentoMovOpFin` 2, `dtFim` fora do semestre, `indRetificacao` 3 — e a segunda original de 2026-06 (`409 RPT-0197`); na 2.0.0, o semestre em curso recusado (`has not closed`): as entradas de 2026-12 até 31/12/2026 e um semestre sempre à frente (2099-12) |
| `o-efinanceira-movopfin-limites` | **Sintético, declarado como tal** | o limite do evtMovOpFin (`br.rfb.efinanceira-mov-op-fin`, D2) em janeiro a julho de 2026, numa organização só dele, com lançamentos v1 retrodatados: acima em janeiro (2.000,01), abaixo o semestre todo (1.999,99), passa em fevereiro só pelos débitos, passa em março só pelo saldo do fim do mês com o crédito às 22h30 de 31/03 em Brasília (01/04 em UTC), PJ com exatamente 6.000,00 (estrito: ausente) e com 6.000,01, duas contas cada uma abaixo e juntas acima (com uma transferência de mesma titularidade entre elas), carregado do mês em que passou até junho, e o recomeço em julho (ausentes os do primeiro semestre, presente quem passa em julho, e o aviso `sem-abertura` sem a abertura de 2026-12); uma conta de investimento fora da entrega e do limite; a abertura de 2026-06 gerada e aprovada antes; cada mês aprovado, janeiro pedido de novo com `RPT-0197` |
| `p-efinanceira-movopfin-dezembro` | **Sintético, declarado como tal** | dezembro e o mês do encerramento no evtMovOpFin (D3, art. 7º-A), numa organização só dele: dezembro de 2025 com quem nunca passou do limite (totais 0,00 e o saldo real, inclusive o saldo 0,00), um PJ sem movimento no semestre com o saldo de antes dele, e quem passou em outubro (totais reais); novembro de 2025 sem `vlrUltDia`; uma conta criada no Midaz depois de dezembro e sem movimento até ele, ausente; o mês da execução (`{runMonth}`), com a conta encerrada no dia (`{runDay}`) e retenções confirmada e pendente, é recusado (`has not closed`) até o mês fechar e, depois, gerado e julgado sem mudar o gabarito |
| `p2-efinanceira-movopfin-encerrada-dia-util` | **Sintético, declarado como tal** | o saldo da conta encerrada no mês (IN RFB 1571/2015, art. 5º, § 2º) no evtMovOpFin, numa organização só dele: o do fim do dia útil ANTERIOR ao encerramento, e não o do instante dele. A titular tem dois depósitos retrodatados em novembro de 2026 (1.250,00 no total) e, no dia da execução, uma retenção de 1.250,00 confirmada na mesma chamada (o saque que zera a conta, depois do corte), e a conta é encerrada: o saldo declarado é 1.250,00 (0,00 antes da 1.1.0), a data de encerramento é `{runDay}`, e o cotitular a declara com os mesmos valores. Uma segunda conta, sem movimento, encerrada no mesmo dia, sai com 0,00. O mês da execução é recusado até fechar (`has not closed`) e depois é julgado sem mudar o gabarito. O Midaz grava o encerramento no dia da chamada e não deixa escolher o dia da semana: o corte de um encerramento numa segunda, num sábado ou num domingo (a sexta) é coberto pelo teste do motor, e daqui só pelo dia da semana em que o setup roda |
| `q-efinanceira-movopfin-vinculados` | **Sintético, declarado como tal** | as pessoas ligadas do evtMovOpFin (D5, MS1102) em maio de 2026, numa organização só dele, com as contas criadas no Midaz depois de maio e movimento retrodatado nele (o corte das contas da pessoa ligada, `contasVinculadas`): a conta conjunta com o titular listado como `PRIMARY_HOLDER` no próprio instrumento (não conta duas vezes), um cotitular que é também procurador (relação 1, `NoTitulares` 2), um cotitular com o vínculo encerrado em março (fora da entrega e do `NoTitulares`) e uma procuradora sem cadastro de titular (não declarada; aviso `vinculado-sem-cadastro`); a conta de uma PJ com uma representante legal (3) que tem conta própria abaixo do limite (vai só pela conta da PJ) e um procurador que é também representante (2); a conta de um menor com o responsável (2), um vínculo que termina em 01/05 (vigente no dia 1º) e outro que começa em 01/06 (fora de maio); a conta de uma titular abaixo do limite em que um titular acima é procurador (não vai a ninguém); e a equivalência das partes (o mesmo mês com todas as chaves numa parte e com `REGULATORY_SPLIT_PARTITION_SIZE=2`: os mesmos desfechos e as mesmas chaves) |
| `r-efinanceira-movopfin-mesma-titularidade` | **Sintético, declarado como tal** | a mesma titularidade (D4) em abril de 2026, numa organização só dele: transferência entre duas contas do mesmo CPF (nos dois lados), de uma conta para outras duas do mesmo CPF (o lado de várias contas, todas do mesmo CPF: conta inteira), entre CPFs diferentes (não conta), o lado misto, que conta a parte identificável nas duas pontas (R6, 1:n: a conta do Rafael manda 200,00, 100,00 para outra conta dele e 100,00 para a Sofia, e contam os 100,00 e o crédito dele; R9, n:1: a conta do Rafael e a da Sofia mandam 60,00 e 40,00 para uma conta do Rafael, e o destino conta os 60,00), a tarifa de uma transferência entre contas do mesmo CPF (R10) e a TED para outra instituição pela conta de liquidação (só no total) |
| `r2-efinanceira-movopfin-titularidade-conjunta` | **Sintético, declarado como tal** | a comparação do conjunto de titulares (D4) em abril de 2026, numa organização só dele: contas conjuntas com cotitular `PRIMARY_HOLDER` no instrumento. `{Lara, Mário}` para a conta só da Lara (o mesmo titular principal, conjuntos diferentes: não conta), `{Lara, Mário}` para `{Mário, Lara}` (o mesmo conjunto em outra ordem: conta), uma 1:n com uma ponta de cada (conta a parte identificável, 150,00, nas duas pontas), `{Lara, Mário}` para `{Nina, Lara}` (o mesmo tamanho e um titular em comum: não conta), uma n:m de conjuntos diferentes (nada conta), uma n:m com todas as contas do mesmo conjunto (cada perna conta inteira) uma n:1 em que o destino conta só os 40,00 que vieram do mesmo conjunto e a J8, uma n:m assimétrica (débitos {conjunta 30,00, conta só da Lara 20,00}, créditos de duas contas {Mário, Lara} de 25,00): conta só o débito de 30,00, porque a regra é por perna e o outro lado de cada crédito inclui a conta só da Lara; os CPFs têm dígito verificador inválido de propósito; Lara e Mário gerados, cada um com as contas dele e as conjuntas em que é cotitular |
| `s-efinanceira-movopfin-sem-titular` | **Sintético, declarado como tal** | as contas de cliente sem titular (D12) em abril de 2026, numa organização só dele: duas com movimento em abril, fora de toda entrega e nomeadas pelo aviso `conta-sem-titular`; uma criada depois de abril com movimento só em maio (não existia em abril: sem aviso); o caixa, conta interna, sem aviso; e o crédito de uma conta sem titular para um titular, no total e fora da mesma titularidade; em maio, gerado de novo a cada execução, a primeira conta sem titular tem um instrumento (`instruments` no cenário, criado sob o Ugo, sem conta) em que o Tito é representante legal: ela fica fora das contas da pessoa ligada, em vez de recusar o mês pelo agrupamento sem titular |
| `o-efinanceira-movopfin-limites-envelope`, `q-efinanceira-movopfin-vinculados-envelope` | **Sintético, declarado como tal** | o modo envelope do CRM (Midaz com `KMS_VENDOR=hashicorp-vault`): os mesmos dados de O e Q numa organização nova cada (outro CNPJ), com os campos cifrados `tink:v1:` e lidos pelo Reporter com o Vault Transit; o gabarito é o do legado com o CNPJ trocado (de O, só a abertura, janeiro e fevereiro), e os arquivos saem iguais aos do legado (ver "Modo envelope do CRM" abaixo) |
| `t-efinanceira-resultados` | **Sintético, declarado como tal** | o resultado da Receita (D10) numa organização só dele: março de 2026 com oito declarados aprovado em lote; retornos importados em XML (lote v1_1_0 e v1_0_0), CSV e JSON, aceitando e recusando filhos (recusas com uma e duas ocorrências, um id desconhecido) e aceitando o cadastro, as duas aberturas, o fechamento e as exclusões; os recusados de volta como originais (a recusa libera o período); a exclusão gerada de um filho aceito (evtExclusao 1.1.0), aceita e marcando o filho, e o novo original dele; uma exclusão pendente (`RPT-0282` na segunda); o cadastro excluído pelo evtExclusao e a abertura de 2025-12 pelo evtExclusaoeFinanceira, que marca só a abertura (o fechamento depois dela fica sem marca); uma exclusão digitada com o recibo, que marca o único aceito com ele; a retificação de março em lote sem `nrRecibo`, cada filho com o recibo da última entrega aceita da chave (`RPT-0275` e `RPT-0282` nas que não têm); as recusas da rota de exclusão (`RPT-0277` recusado, sem resultado e já substituído; `RPT-0278` do fechamento; `RPT-0280` recibo digitado); novembro de 2025 depois do fechamento aceito avisa `apos-fechamento` e `sem-abertura` |
| `u-efinanceira-fechamento-derivado` | **Sintético, declarado como tal** | o Fechamento 1.1 com os indicadores derivados (D11) numa organização só dele: a prévia e a geração de 2026-06 com `fechamentoMovOpFin` 1 da movimentação aceita (base `accepted`), de 2025-12 com 1 da aprovada sem resultado (base `approved`, com a nota), de 2025-06 sem movimentação (0); `contasAReportarCRS` 0 do cadastro aceito com CRS 1 e `contasAReportarFATCA` não derivado (FATCA 2), com o `fromReportId` do cadastro; valores informados registrados como trocados (`overridden`) quando diferem do derivado ou onde nada foi derivado, e não quando iguais; a retificação de 2026-06 sem `nrRecibo`, com o recibo do fechamento aceito |
| `v-efinanceira-movopfin-estorno-anterior` | **Sintético, declarado como tal** | o estorno de um lançamento de mês anterior no evtMovOpFin (D12) numa organização só dele: dois depósitos retrodatados em novembro de 2026, um deles estornado pelo Midaz no dia da chamada (`{runMonth}`); novembro, gerado depois do estorno, sem o depósito estornado nos totais; o mês do estorno, recusado (`has not closed`) até fechar e, depois, gerado com o estorno fora dos totais e o aviso `estorno-de-mes-anterior` com o mês do original — a leitura dos originais estornados (`originaisAnterioresLidas` + a composição `originaisAnteriores`) que a 1.0.0 do mapeamento de referência somava no PostgreSQL sobre um CASE de constantes (texto) e derrubava a geração |
| `w-efinanceira-movopfin-cadastro-refeito` | **Sintético, declarado como tal** | o titular apagado e cadastrado de novo com o mesmo CPF no evtMovOpFin, numa organização só dele: o cadastro antigo (`replacedBy`) é criado e apagado pela API antes do novo, que tem a conta e 3.000,00 em novembro de 2026. Os dois cadastros chegam como duas linhas do declarado com a mesma chave, e o contrato escolhe o vivo (`consolidation.withinSource` por `apagadoEm`): a geração do mês sai `Done` com uma entrega só, com o nome e o endereço do cadastro vivo. Na 1.0.2 a geração terminava `Failed` ("has two kept rows with the same split key"). Precisa do Reporter com `withinSource` |
| `w2-efinanceira-movopfin-dois-apagados` | **Sintético, declarado como tal** | dois cadastros apagados do mesmo CPF no mesmo dia e nenhum vivo, no evtMovOpFin, numa organização só dele: o primeiro cadastro é apagado para criar o segundo, que recebe a conta e 3.000,00 em novembro de 2026 (sacados em seguida); depois a conta e o segundo cadastro são apagados no mesmo dia. A escolha do contrato (`withinSource` por `apagadoEm`) compara o instante de `deleted_at`, não o dia: a geração sai `Done` com uma entrega só, com o nome e o endereço do apagado por último. Verificado ao vivo: dois apagados no mesmo dia se distinguem |
| `x-efinanceira-movopfin-retencao-sem-rotas` | **Sintético, declarado como tal** | a retenção num ledger SEM validação de rotas (`"validateRoutes": false` no cenário, o padrão do Midaz), numa organização só dele: depósitos retrodatados em novembro e dezembro de 2026 e, no dia da execução, uma retenção confirmada na mesma chamada, uma confirmada noutra, uma cancelada e uma pendente. As linhas que o Midaz grava nesse modo (ON_HOLD/debit na retenção, DEBIT/debit na confirmação) estão no cenário; o saldo e os totais seguem a linha DEBIT. Dezembro é recusado até fechar e, de 01/01/2027 em diante, julgado (vlrUltDia 3250,00, totDebitos 250,00) |
| `y-efinanceira-movopfin-bloqueio-com-rotas`, `z-efinanceira-movopfin-bloqueio-sem-rotas` | **Sintéticos, declarados como tal** | o bloqueio e o desbloqueio no evtMovOpFin, um ledger com validação de rotas (Y) e um sem (Z), em dezembro de 2025: um bloqueio de toda a conta, um débito de 10 no cheque especial, o desbloqueio que grava UNBLOCK/credit 2990 + OVERDRAFT/credit 10 (quita a dívida) e um bloqueio de 50 entre duas contas. vlrUltDia 3040,00 (toda operação menos ON_HOLD e RELEASE) e totCreditos 3000,00 (a transação de bloqueio fora inteira); com só os tipos dos totais, saíam 3000,00 e 3010,00. O Y também tem a retenção entre contas do mesmo titular confirmada noutra execução (as pernas em instantes diferentes) e uma conta sem titular com instrumento cujo representante legal é declarado (fica fora, sem recusar o mês) |
| `y2-efinanceira-movopfin-desbloqueio-no-limite` | **Sintético, declarado como tal** | o desbloqueio com dívida no cheque especial no limite do evtMovOpFin (D2), num ledger com validação de rotas, em novembro de 2025: um titular deposita 1.500,00, bloqueia tudo, saca 600,00 com o disponível zerado (OVERDRAFT de débito) e desbloqueia (UNBLOCK de crédito 900,00 + a OVERDRAFT de crédito de 600,00 que quita a dívida): os créditos do limite são 1.500,00 (com a companheira seriam 2.100,00, acima de 2.000,00), e ele não é declarado; uma segunda titular sem bloqueio saca 2.100,00 (DEBIT 1.500,00 + OVERDRAFT 600,00 do cheque especial, numa transação que não é de bloqueio) e é declarada só pelos débitos: o limite tira a OVERDRAFT pelo id da operação, não da transação, e só a do bloqueio |

Os cenários A a H tocam juntos as 30 linhas do conjunto do 4111 e os nove grupos do 4010. A
contabilidade é fictícia: as rubricas fora do conjunto do 4111 têm nome plausível
do COSIF e dígito verificador **calculado** (DV = soma de dígito × peso 9,3,7,9,3,7,9,3,7,
mod 10 — reproduz as 30 rubricas oficiais), e um contador deve conferir os nomes.

## Rodar

Numa rodada MovOpFin, `--catalog` (o checkout que o Reporter monta: de lá vêm o contrato, o
modelo e os arquivos que o contrato nomeia) e `--bindings` (de onde vem o mapeamento aplicado
às assinaturas) apontam o mesmo checkout; raízes diferentes são recusadas, mostrando as duas,
a menos que `--distinct-roots` diga que é de propósito. A impressão digital que guarda a
evidência aprovada é exata em bytes (comentário e espaço contam) e cobre `contract.yaml`,
`template.tpl`, os arquivos de `metadata.sourceOfTruth` e as tabelas `from:` do contrato, e o
`binding.example.yaml` de `--bindings`.

Precisa de um Midaz (o sandbox, por padrão) e de um Reporter com a fonte
`midaz_transaction` apontando para o banco desse Midaz. Só biblioteca padrão,
Python 3.9+, e `xmllint` para a validação contra o XSD.

```bash
S=tools/homologation/scenario/a-pagare-ip.json

# 1. Monta o cenário no Midaz (idempotente: roda de novo sem duplicar) e confere o razão
python3 tools/homologation/homologate.py setup  $S

# 2. Gera os documentos no Reporter com os bindings DESTE checkout e compara com o gabarito
python3 tools/homologation/homologate.py reports $S --bindings .
```

Os cenários I a N (e-Financeira) rodam igual; o `setup` só cria a organização (ou
põe nela o endereço do cenário) e o `reports` precisa de `--bindings` ou de uma
assinatura que já exista (ver "e-Financeira" abaixo):

```bash
S=tools/homologation/scenario/i-efinanceira-cadastro.json
python3 tools/homologation/homologate.py setup   $S
python3 tools/homologation/homologate.py reports $S --bindings .

# As exclusões (evtExclusao e evtExclusaoeFinanceira), sobre a organização do J
S=tools/homologation/scenario/l-efinanceira-exclusoes.json
python3 tools/homologation/homologate.py setup   $S
python3 tools/homologation/homologate.py reports $S --bindings .

# A abertura (evtAberturaeFinanceira), sobre a organização do J; precisa do
# Reporter com períodos de parâmetro (span/within/notBefore) e linhas à mão (rows)
S=tools/homologation/scenario/m-efinanceira-abertura.json
python3 tools/homologation/homologate.py setup   $S
python3 tools/homologation/homologate.py reports $S --bindings .

# O fechamento (evtFechamentoeFinanceira), sobre a organização do J; precisa do
# Reporter com períodos de parâmetro (span/within/notBefore)
S=tools/homologation/scenario/n-efinanceira-fechamento.json
python3 tools/homologation/homologate.py setup   $S
python3 tools/homologation/homologate.py reports $S --bindings .

# A MovOpFin (O a S, com o R2), o resultado da Receita, a retificação em lote e as exclusões
# (T), o fechamento derivado (U), o estorno de mês anterior (V) e o cadastro refeito
# (W, o cadastro apagado e refeito, que precisa do Reporter com `withinSource`), a
# retenção sem validação de rotas (X) e o bloqueio com e sem rotas (Y, Z): organizações
# próprias, com titulares e contas
# (ver "MovOpFin de ponta a ponta" abaixo); o setup só monta o que falta
for S in tools/homologation/scenario/[o-z]*-efinanceira-*.json; do
  case $S in *.state.json|*-envelope.json) continue;; esac
  python3 tools/homologation/homologate.py setup   $S
  python3 tools/homologation/homologate.py reports $S --bindings .
done
```

`MIDAZ_URL` (padrão `https://ledger.sandbox.lerian.net`) e `REPORTER_URL` (padrão
`http://localhost:4005`) mudam os alvos. Sem `--bindings`, gera com o binding que a
assinatura já tem. Com `--bindings <raiz de um catálogo>`, aplica o
`binding.example.yaml` daquele checkout antes de gerar — é como se homologa uma
branch do catálogo **antes** de cortar a release.

Com a autenticação do Midaz ligada, `MIDAZ_TOKEN_FILE` aponta um arquivo com uma linha
`Authorization: Bearer <token>` (a forma do `curl -H @arquivo`); toda chamada ao Midaz a
leva, e arquivo ausente ou fora dessa forma para antes da primeira. Sem a variável, nada muda.

O comando `reports` sai com código 1 se algum arquivo divergir. Cada arquivo de
CADOC é julgado por: XML bem formado com a declaração no primeiro byte; o XSD oficial que
o catálogo guarda (o do 4111 é o vigente desde 02/01/2025); toda rubrica com dez
dígitos e DV válido;
nada dos grupos 7 e 8 no 4016; e cada linha contra o gabarito. O evento da
e-Financeira tem julgamento próprio (ver "e-Financeira" abaixo).

Três desfechos não geram arquivo, e o gabarito diz qual espera:

- `"refused": true` — recusa na hora (400, `RPT-0140`), como o 4111 de um sábado.
- **Período ainda aberto** — os contratos declaram `closed: true`, então uma
  data-base cujo mês (ou dia) ainda não terminou no horário de Brasília é recusada
  dizendo `has not closed`. O script decide pela data de hoje: o 4016 de 2026-12 é
  uma recusa esperada até 31/12/2026 e, de 01/01/2027 em diante, é gerado e julgado
  contra o gabarito, sem mexer em nada.
- `"errored": true` — a geração é aceita e termina em `Error`: o balancete sem
  conta nenhuma (o contrato declara o conjunto `nonEmpty`). Só `Error` não basta,
  porque qualquer falha termina assim: `errorContains` lista o que a recusa tem de
  dizer (`RPT-0195`, `'cosif_balances' has no row`), conferido no log do worker —
  o Reporter grava no relatório só uma mensagem genérica. O container do worker
  vem de `REPORTER_WORKER_CONTAINER` (padrão `midaz-reporter-worker`); sem acesso
  ao log, o caso falha dizendo isso. Antes do log, o motivo é procurado no próprio
  relatório: uma recusa do motor (um código `RPT-`) fica no `metadata` dele
  (`error_code`, `error`) nas versões do Reporter que a gravam, e então o log não é
  preciso.

Uma assinatura presa a outra versão que a do checkout só é trocada depois de o
Reporter confirmar que carrega a versão do checkout (`GET
/v1/regulatory/documents`, a lista do catálogo, que responde com ou sem assinatura); se não carrega, nada é alterado. Se a assinatura
nova ainda assim vier em outra versão, ela é desfeita e a anterior reativada.

Uma conta pode declarar `overdraft` (`rubric`, `description`, `limit` opcional): o
`setup` liga o cheque especial no saldo `default` (`PATCH .../balances/{id}`, o
Midaz cria sozinho o saldo companheiro `overdraft`) e põe a entrada
`accountingEntries.overdraft` na rota da conta — sem ela, com `validateRoutes`, o
Midaz recusa o débito que precisa do cheque especial (0492).

Uma conta pode declarar `balances` (saldos além do `default`, ex.: `bloqueio`), e um
lançamento pode ter `kind` `block`/`unblock` (os endpoints `/transactions/block` e
`/unblock`) e `debitBalance`/`creditBalance` (a chave do saldo de cada perna). Sem
`accountingEntries.block`/`unblock` na rota, o Midaz usa a rubrica `direct`: o
bloqueio fica dentro da rubrica da conta. Se o cliente declarar outra rubrica para o
bloqueio, os documentos mostram a reclassificação que ele configurou.

Um cenário de vários livros declara `ledgers` (cada um com `accountTypes` e
`accounts`), `bridge` (a rubrica da rota-ponte), `transactions` com `ledger` (dentro
de um livro, v1, datadas) e `crossTransactions` (entre livros, v2, datadas quando
rodam). O `setup` liga `crossLedger` e `validateRoutes` em cada ledger e cria as
rotas no nível da organização; o `ledger` mostra cada livro e a instituição, e
confere que a ponte zera.

O Midaz grava as operações de uma transação de forma **assíncrona**: a leitura do
razão espera até todo lançamento que o `setup` registrou aparecer, e para dizendo
quais faltam depois de 30s.

Um ledger local que reinicia (recusa a conexão, ou responde 502/503/504) é esperado:
a chamada é repetida por até uns 4 minutos e, depois disso, para dizendo que o Midaz
não respondeu. Toda escrita leva `X-Idempotency`, então repetir não duplica.

## Titulares, contas de cliente e os casos da D12 (MovOpFin)

Um cenário que declara `holders` é montado pelo módulo `efinanceira_mov.py`
(importado só então), sempre pela API do Midaz v4.6.0. Antes de chamar o Midaz,
o cenário inteiro é conferido: titular, conta, pacote e lançamento de referência
existem, o papel de cada vinculado é um dos três do Midaz, e nenhum caso que o Midaz
não retrodata traz data. As chaves, além das de um cenário comum:

- `holders`: `{key, type: NATURAL_PERSON|LEGAL_PERSON, document, name, birthDate?,
  foundingDate?, address?}` — `POST /v2/organizations/{org}/holders`, com
  `externalId` `homologacao-<CNPJ da organização>-<key>`, por onde o titular é
  achado de novo. Depois do `setup`, cada titular é **relido pela API** (documento e
  nome); a ferramenta nunca lê o CRM no Mongo, que no modo envelope só guarda cifrado.
- `accounts` com `holder` (a `key` do titular), `accountType`
  (`DEPOSIT|SAVINGS|INVESTMENT|OTHER_FINANCIAL_INVESTMENTS|NON_RESIDENT|PAYMENT`),
  `bankingDetails` e `relatedParties` (`[{document, name, role, startDate,
  endDate?}]`, `role` em `PRIMARY_HOLDER|LEGAL_REPRESENTATIVE|RESPONSIBLE_PARTY`),
  além de `alias`, `type`, `code` e `name` de toda conta (e `overdraft`/`balances`,
  se quiser): conta e instrumento numa chamada só (`POST
  /v2/organizations/{org}/ledgers/{l}/holders/{holder}/accounts`). Depois, a conta
  tem de responder o titular (`holderId`, só na leitura v2) e o instrumento os
  vinculados e o `accountType` do cenário. Uma conta sem `holder` é criada pela rota
  comum: a conta de cliente sem titular (cenário S), ou uma conta interna.
- `instrumentHistory`: `{<alias de uma conta de titular>: [{relatedParties: [...]}, ...]}`
  — a lista de instrumentos que trocam o vivo da conta, um por passo (o Midaz guarda um
  instrumento vivo por conta). O `setup` apaga o vivo e cria o do passo no lugar, pela
  API, e todos são criados no dia do `setup`: os apagados ficam no CRM com os vinculados,
  e os meses antes de hoje os leem como o Reporter lê uma troca feita à mão. O vivo é o do
  último passo, e é com os vinculados dele que o `ledger` confere a conta (o `relatedParties`
  da conta vale só sem histórico). Cada passo declara `relatedParties` com o `role` dos três
  do Midaz; uma conta que não é de titular, ou uma lista vazia, é recusada antes do Midaz.
- `packages`: `{key, label, debit, credit, feeAccount, amount, deferrable?, min?,
  max?}` — um pacote de tarifa (`POST .../ledgers/{l}/packages`) com uma tarifa fixa
  `amount` paga por `debit` a `feeAccount`, preso a uma rota de transação própria
  (`debit`, `credit` e `feeAccount`). `deferrable: true` faz a parte que o pagador
  não cobre virar dívida de tarifa.
- `transactions` aceitam `kind`:

  | `kind` | O que o `setup` faz | Datado? |
  |---|---|---|
  | (nenhum) ou `transfer` | `POST .../transactions/json` | sim, `date` |
  | `noted` | anotação (`/transactions/annotation`): operações com `balance_affected = false` | sim |
  | `block` / `unblock` | `/transactions/block` e `/unblock` | sim |
  | `hold` | `pending: true` (fica pendente até um `commit`/`cancel`, ou no fim do mês) | **não** |
  | `commit` / `cancel` | `POST .../transactions/{id}/commit\|cancel` do lançamento `of` | **não** |
  | `revert` | estorno do lançamento `of`; de uma tarifa diferida já cobrada, devolve (`FEE_REFUND`) | **não** |
  | `fee` | `POST /v2/transactions/direct` na rota do pacote `package` (`debit`/`credit` iguais aos dele); a tarifa sai como mais um par DEBIT/CREDIT | **não** |
  | `collect` | cobra a dívida de tarifa da conta `account` (`POST .../fee-debts/collect`, `maxAmount?`): operações `FEE_SETTLEMENT` | **não** |

- Um lançamento com mais de uma perna num lado (cenário R) troca `debit`/`credit` por
  `debits`/`credits`, cada um `[{account, amount}, ...]`, somando o `amount`; a rota de
  transação leva a rota de cada perna, uma vez.
- Uma conta sem vinculados não manda `relatedParties`: o Midaz v4.6.0 recusa a lista vazia
  como campo inesperado (`0053`).
- `close`: `[alias, ...]`, depois dos lançamentos — `POST .../accounts/{id}/close`.
  Uma conta com saldo disponível ou retido não fecha: o `setup` para dizendo qual
  conta e quanto, e o cenário tem de declarar antes um lançamento que a zere.

O que o Midaz não retrodata é gravado no dia em que o `setup` roda. Esse dia (no
horário de Brasília) fica no estado como `runDate`, em cada lançamento e encerramento
e no cenário, e o gabarito o escreve `{runDay}` (`AAAA-MM-DD`) e `{runMonth}`
(`AAAA-MM`, o do parâmetro `anoMesCaixa`), como o `{crossDay}` do cenário G; onde o
arquivo escreve o mês (`mesCaixa/anoMesCaixa`, `AAAAMM`), o gabarito escreve
`{runMonthCompact}`.

Idempotente como o resto: titular, conta, pacote, lançamento e encerramento ficam no
estado, e o segundo `setup` não cria nada (titulares e pacotes também são achados
pelo `externalId` e pelo rótulo). Um estado de outra organização ou de outro ledger é
descartado pelo `setup` e recusado pelo `ledger` e pelo `reports`.

## e-Financeira: o evtCadDeclarante, as exclusões, a abertura e o fechamento (cenários I a N)

O cadastro do declarante não tem período: não há `dataBase` nem `tipoRemessa`.
Toda geração para a mesma instituição é a mesma entrega (`filing.period: []`), e o
que a distingue são os parâmetros: `indRetificacao` (`1` original, `2`/`3`
retificação) e `nrRecibo` (só na retificação, no formato
`[0-9]{1,18}-[0-9]{2}-[0-9]{3}-[0-9]{4}-[0-9]{1,18}`). Cada entrada do gabarito traz
`documentId`, um `label` e os `parameters` da geração; os CADOCs seguem como estão.

**Só a organização.** Um cenário sem `ledger` (nem `ledgers`) é de organização:
o `setup` a cria pela API do Midaz COM o endereço (`address.line1`, `line2`,
`zipCode`, `city`, `state` com a sigla da UF, `country`) ou, se ela já existe com
outro endereço, o atualiza (`PATCH /v1/organizations/{id}`); `reports` e `ledger`
só conferem que o endereço é o do cenário. Não há arquivo de estado.

**Os campos que o cliente preenche.** O binding de referência deixa `manual`,
pendente, o que o Midaz não guarda (ambiente, CRS, FATCA, município, as listas de
tipos de entidade e de residências fiscais, e os opcionais GIIN, categoria, tipo de
nome e de endereço). Um rascunho com pendência obrigatória não é aprovado nem
baixado, então o cenário declara em `fills` o que o cliente preenche uma vez no
mapeamento: `"dataset.campo": "valor"` vira `value:` e `"dataset.campo": [...]`
vira `values: [...]` no `binding.example.yaml` (o de `--bindings`; sem ele, o que a
assinatura já tem), antes de ir para a assinatura. Só um campo `from: manual` é
preenchido — outro qualquer para a execução — e o `pendingReason` fica; o conjunto
`nifs` continua declarado vazio. Uma entrada do gabarito pode trazer os próprios
`fills`, por cima dos do cenário: é como se prova uma regra do contrato.

Um campo que o Midaz preenche (o nome, o endereço) não é `manual`, então `fills`
não o alcança. Uma entrada prova o pattern dele com `binding`: `{"dataset.campo":
{"from": "constant", "value": "..."}}` troca o mapeamento inteiro do campo (tudo o
que ele tinha sai, isto entra) só naquela entrada — sem registrar outra
organização no Midaz. A entrada seguinte volta ao binding do cenário, e ao fim da
execução, com ou sem `--bindings`, cada assinatura volta ao binding que tinha antes dela.

**Os desfechos de cada entrada:**

- **gerado e julgado** — `elements` diz cada elemento do arquivo; com
  `"approve": true` o rascunho é baixado e julgado, e só é aprovado (o original) se
  o arquivo passar — uma original errada aprovada ficaria Final para sempre naquele
  CNPJ. Numa execução seguinte, o original aprovado antes é o que se
  julga (um segundo original seria recusado), achado pelo documento e pelo CNPJ da
  instituição em qualquer assinatura — o Reporter guarda um original por
  declarante. Um rascunho com pendência obrigatória falha dizendo qual. Uma
  retificação com `approve` (o cenário K) é gerada e aprovada de novo a cada
  execução: retificações se repetem.
  **O original aprovado reaproveitado é de uma versão antiga?** A geração aprovada
  que uma execução seguinte julga no lugar (`reuse_problems`) é conferida antes do
  arquivo: a execução imprime a assinatura dela, a versão do contrato em que foi gerada
  e a versão do catálogo, e FALHA se a geração ou a assinatura não são da versão atual
  do documento. O número da versão não muda quando um curador edita um documento ainda
  não lançado, e uma cópia adotada antes da edição é outro conteúdo: por isso, ao aprovar
  uma geração, o estado do cenário guarda uma impressão digital do contrato, do modelo e do
  mapeamento de referência do checkout, e a execução seguinte FALHA se ela mudou. Uma geração
  aprovada antes da impressão digital existir FALHA, a menos que `--accept-unfingerprinted`
  diga que a versão basta, e então a execução diz que a julgou só por ela. Um arquivo que a
  impressão digital cobre e falta no checkout também falha, em vez de ser pulado.
  Nada passa com evidência de versão antiga: use uma organização nova, ou gere de novo.
- **corrigido** — `correct` numa entrada gerada (rascunho): depois de julgado, o
  rascunho recebe `correct.overrides` em `POST /v1/regulatory/reports/{id}/overrides`
  com `If-Match` na `draftVersion` lida, é baixado de novo e julgado contra
  `correct.elements`, também escrito à mão. A versão do rascunho tem de mudar, e o
  id do evento NÃO: a correção re-renderiza as mesmas linhas, e o `generatedIds`
  do relatório continua nomeando o id do arquivo. A geração seguinte tem id maior.
- **`refused`** — recusa na hora: `{"status": 400, "code": "RPT-0140",
  "detailContains": [...]}` para o recibo na original e o recibo fora do formato;
  `{"status": 409, "code": "RPT-0275"}` para a retificação sem recibo enquanto o
  último aprovado da entrega não tem resultado da Receita importado (com um aceite
  importado, o Reporter preenche o recibo dele e a retificação é gerada; por isso os
  cenários I e M não importam resultado); `{"status": 409, "code": "RPT-0197"}` para a segunda
  original depois da aprovada; `{"status": 409, "code": "RPT-0203"}` para o
  original depois de uma retificação aprovada sem original no Reporter (cenário K).
- **`errored`** — as regras do contrato (`municipio-da-uf`,
  `residencia-no-brasil`) rodam no worker, quando os valores são escritos: o pedido
  é aceito e a geração termina em `Error` com `RPT-0138` e o id da regra
  (`errorContains`). Esses casos são retificações com recibo, porque o original já
  está aprovado e outro original seria recusado antes de chegar à regra. Um valor
  fora do `pattern` de um campo termina igual, com `RPT-0138` e `Field '<campo>'`
  (cenário J: nome com apóstrofo, GIIN com a letra O, logradouro de 147).

**O julgamento** do arquivo:

- XML bem formado, com a declaração `<?xml` no **primeiro byte**;
- válido contra o XSD oficial sem a assinatura: o arquivo sai do Reporter
  sem `ds:Signature` (assinar é da borda que transmite), e o XSD oficial a exige.
  A cada execução o script deriva, numa pasta temporária, uma cópia de
  `schema/evtCadDeclarante-v1_5_0.xsd` sem o `<xs:import>` do XMLDSig e sem o
  `<xs:element ref="ds:Signature"/>` — cada um tem de aparecer exatamente uma vez,
  senão a execução para. O arquivo do catálogo nunca muda, e a cópia não diverge
  dele. Precisa do `xmllint`; sem ele, o caso falha;
- cada elemento contra o gabarito pelo caminho debaixo de `evtCadDeclarante`, sem
  o namespace (`infoCadastro/paisResid/Pais`): texto para um elemento, `null` para
  ausente (o `nrRecibo` na original, o `NIF` que a referência declara vazio, os
  opcionais não preenchidos), uma lista para os elementos naquela ordem e
  `{"unordered": [...]}` em qualquer ordem. Um elemento do arquivo que o gabarito
  não nomeia é "a mais";
- o `id` pela forma (`ID` + 18 dígitos) e, ao longo da execução, maior que os
  anteriores — nunca pelo valor, que o motor tira a cada geração. O número começa
  pelo instante da geração, e as gerações da execução são uma depois da outra (com
  mais de um worker, enquanto os relógios deles concordam). A retificação é um
  evento novo, com id maior que o do original.

O `enderecoLivre` é `line1/CEP/cidade/UF`: o `line2` não entra, e o CEP sai em oito
dígitos, sem o traço com que o cenário o grava.

**As exclusões (cenário L).** O evtExclusao e o evtExclusaoeFinanceira não
declaram `filing.remittance`: não há `indRetificacao`, e cada recibo excluído é a
sua entrega (`filing.period: [nrReciboEvento]`). Em `EVENT_DOCUMENTS` eles não têm
`original`, então nenhuma entrada é tratada como original: nada é procurado
aprovado para ser julgado no lugar, e toda execução gera de novo. O único parâmetro
é o `nrReciboEvento`, no mesmo formato do `nrRecibo`; fora dele, a geração é
recusada na hora. Uma entrada pode trazer `"supersedes": "<label>"`, o rótulo de
uma entrada do MESMO documento, listada antes no gabarito, com a mesma entrega: o
rascunho dela tem de continuar `Draft` e responder `supersededBy` com o relatório
desta — dois rascunhos do mesmo recibo são aceitos, e enquanto os dois são
rascunho o mais novo é o que vale. Os relatórios gerados são lembrados por
documento e `label`: um `label` repetido no gabarito, ou um `supersedes` que nomeia
uma entrada de outro documento ou não listada antes, para a execução antes de
gerar. O julgamento é o mesmo do
evtCadDeclarante, contra o XSD de cada um (`evtExclusao-v1_5_0.xsd`,
`evtExclusaoeFinanceira-v1_5_0.xsd`) sem a assinatura, pelo caminho debaixo de
`evtExclusao` ou `evtExclusaoeFinanceira`.

**A abertura (cenário M).** O evtAberturaeFinanceira tem remessa E período: o
`semestre` (`AAAA-06` ou `AAAA-12`) é a entrega (`filing.period: [semestre]`), e as
datas `dtInicio`/`dtFim` só entram para a abertura ou o encerramento no meio dele. Em
`EVENT_DOCUMENTS` a abertura declara `period: ("semestre",)`: o original aprovado de
uma execução anterior só é julgado no lugar de uma entrada `approve` do MESMO
semestre (e um relatório marcado "excluído na Receita" nunca é). Os responsáveis pela
e-Financeira são linhas escritas à mão no mapeamento: em `fills`, a chave é o nome do
conjunto, sem campo, e o valor a lista de linhas (`"respeFin": [{"cpf": ..., ...},
...]`). O `rows: []` do binding vira essas linhas, na ordem dada, e o `pendingReason`
do conjunto sai (o motor o recusa ao lado de linhas escritas); só um conjunto que o
binding preenche por `rows` aceita, e uma lista vazia ou que não é de mapeamentos para
a execução. O gabarito diz cada elemento repetido como lista na ordem do arquivo
(`AberturaMovOpFin/RespeFin/CPF`), e um opcional que só algumas linhas têm (o
`Ramal`, o `Complemento`) tem na lista só os delas. As recusas de datas
(`within`, `notBefore`) vêm na hora com `400 RPT-0140`, dizendo o parâmetro e as
datas do semestre. Nenhum documento da e-Financeira confere dígito verificador de CNPJ
ou CPF: o contrato confere só o formato que o arquivo exige, e o Reporter confia em
quem informou o valor (o Midaz ou quem o digitou). A entrada
`digitos-verificadores-como-informados` prova isso com valores de dígito errado, que
saem no arquivo tal como digitados.

**O fechamento (cenário N).** O evtFechamentoeFinanceira tem a mesma entrega da
abertura (`filing.period: [semestre]`) e, em `EVENT_DOCUMENTS`, o mesmo `period:
("semestre",)` — o teste confere que `original` e `period` de cada evento são os do
`filing` do contrato, e que `closed` é o `closed: true` do parâmetro do período. Desde a
2.0.0 o semestre do fechamento é `closed`: uma entrada (ou uma prévia) de um semestre que
ainda não terminou em Brasília espera a recusa `400 RPT-0140` `has not closed` e, do
primeiro dia do mês seguinte ao último do semestre em diante, é gerada e julgada sem mudar
o gabarito, como o mês da MovOpFin; `semestre-em-curso` prova a recusa num semestre sempre
à frente (2099-12). Os indicadores (`sitEspecial`,
`fechamentoMovOpFin`, `contasAReportarCRS`, `contasAReportarFATCA`) são parâmetros da
geração, não do mapeamento, e o único `fills` é o `tpAmb`. No Fechamento 1.1.0 os três
indicadores são derivados quando a entrada não os traz em `parameters`: o de movimento
das movimentações entregues no semestre, CRS e FATCA do cadastro do declarante mais
novo (o do J, com os dois em 1, deriva 0 e 0, e o 0 derivado não se tira). O N roda
depois do J, na mesma organização. Como há um original por semestre, as entradas originais
ficam em semestres diferentes: o de 2026-06 (com movimento) é o aprovado, e os de
2026-12 (sem movimento) ficam em rascunho. As recusas
de domínio são de 2026-12, onde não há original aprovado. O original de 2026-06 traz
CRS e FATCA em 0, derivados do cadastro do J (o N roda depois dele); até 07/12/2026 o
gabarito o dizia sem os dois, o do aprovado sob a 1.0.0 no ambiente antigo.

## O lado do Reporter: gerações divididas, resultados da Receita, exclusões e prévia

O gabarito de um cenário da e-Financeira aceita, além das entradas de evento acima,
as que o `efinanceira_mov.py` roda (importado só quando o gabarito as traz). Antes de
pedir qualquer coisa ao Reporter, o gabarito inteiro é conferido: todo `of` nomeia uma
entrada listada ANTES que gera uma entrega (nem `refused`, nem `errored`, nem
resultado ou prévia), um filho só é nomeado de uma geração dividida e entre os
`children` dela, as chaves são `tpNI|NI`, `children` e `absent` não se cruzam, e o
`counts` de um resultado é a soma dos desfechos dos eventos dele.

**A geração dividida** (o documento tem `split` em `EVENT_DOCUMENTS`: a MovOpFin, por
`anoMesCaixa`). Gerada só pela rota de gerações (`POST
/v1/regulatory/subscriptions/{id}/generations`, `{parameters, only?}`), esperada até
`Done` ou `Failed` (`timeout`, 1800 s por padrão):

```json
{"documentId": "br.rfb.efinanceira-mov-op-fin", "label": "junho",
 "parameters": {"anoMesCaixa": "2026-06", "indRetificacao": "1"}, "only": ["1|12345678909"],
 "counts": {"kept": 2, "dropped": 1, "skipped": 0},
 "skipped": [{"key": "2|12345678000195", "code": "RPT-0275"}],
 "warnings": [{"id": "conta-sem-titular", "count": 2, "values": ["cc-1", "cc-2"]}],
 "children": {"1|12345678909": {"elements": {"...": "..."}}},
 "absent": ["1|98765432100"], "approve": true, "rerun": "skipped"}
```

- `counts` confere as chaves dadas; `skipped` confere o conjunto (chave, código), sem
  faltar nem sobrar; `warnings` confere os ids (um aviso a mais falha), e de cada um o
  `count` e os `values` (em qualquer ordem) quando dados.
- Os filhos são listados (`GET .../generations/{id}/reports`) e baixados de uma vez no
  zip (`download?status=draft`, ou `final` da aprovada), lido pelo `index.csv`. Cada
  filho de `children` é julgado como um evento (`elements` debaixo de `evtMovOpFin`,
  XSD sem a assinatura, `ID` + 18 dígitos acima dos ids julgados antes na execução,
  nenhum id repetido entre os filhos, o `eventId` do `index.csv` igual ao do arquivo).
  Um filho gerado que o gabarito não nomeia é "a mais"; um de `absent` gerado falha; um
  de `children` que não veio falta. O arquivo de cada filho fica em `--out`.
- `approve: true`: só com tudo certo, os rascunhos são aprovados em lote (`POST
  .../generations/{id}/approve`, 200 por pedido, com a `draftVersion` de cada um) e
  têm de ficar todos `Final`.
- **Idempotente:** numa execução seguinte, a geração mais nova da assinatura com os
  mesmos parâmetros (e o mesmo `only`) que está `Done`, com filho `Final` e nenhum
  `Draft`, é julgada no lugar, sem gerar outra, como o original aprovado de um
  evento. Com `rerun: "skipped"`, uma geração aprovada (nesta execução ou antes) é
  pedida de novo, e a nova tem de pular TODA chave da aprovada com `RPT-0197`, sem
  criar filho.
- `refused` pede a recusa na própria rota de gerações (`RPT-0263`, `RPT-0264`, ...).
- **O mês que ainda não fechou.** O contrato declara `closed: true`: uma entrada cujo
  `anoMesCaixa` ainda não terminou em Brasília espera a recusa `400 RPT-0140` dizendo
  `has not closed`, e do primeiro dia do mês seguinte em diante é gerada e julgada como
  qualquer outra, sem mudar o gabarito. É assim que o mês da execução (`{runMonth}`), onde o
  Midaz grava encerramentos, retenções e tarifas, entra num gabarito: os `parameters` e os
  `elements` de uma entrada aceitam `{runDay}`, `{runMonth}` e `{runMonthCompact}`, trocados pelo dia que o `setup`
  registrou (sem ele, a execução para antes de pedir qualquer coisa).
- **A instituição de um cenário com `holders`** leva no escopo, além do de todo cenário, o
  CRM (`plugin_crm`: `holders` e `aliases` com `organization_id`), as contas e os ledgers
  (`midaz_onboarding`: `account` e `ledger`) e as transações (`midaz_transaction`:
  `transaction`), todos pela organização. Sem o CRM no escopo, o Reporter não acha a coleção
  `holders_<organização>`; sem as contas, uma leitura que o binding deixa larga (as contas
  sem titular do aviso) alcançaria outras organizações.

**O resultado da Receita** (`"action": "results"`):

```json
{"action": "results", "label": "retorno-junho", "form": "return-xml", "lot": "v1_1_0",
 "events": [{"of": "junho", "child": "1|12345678909", "status": "accepted", "receipt": "1-01-001-2026-1"},
            {"of": "original", "status": "refused", "code": "MS1047", "message": "...",
             "occurrences": [{"kind": "error", "code": "MS1047", "message": "...", "location": "/eFinanceira/..."}]},
            {"eventId": "ID999999999999999999", "status": "accepted", "receipt": "...", "outcome": "unknownEvent"}],
 "counts": {"accepted": 1, "refused": 1, "unknownEvent": 1}}
```

- `form`: `return-xml` (`POST /v1/regulatory/results/return-xml`), `csv` (`.../csv`) ou
  `json` (`/v1/regulatory/results`). Cada evento nomeia o relatório por `of` (o
  `label`; de uma geração, com `child`) ou traz o `eventId` cru (um id que nenhum
  relatório tem). `outcome` é o desfecho esperado (`accepted`, `refused`, `conflict`,
  `unknownEvent`, `notFinal`, `institutionMismatch`, `invalid`, `notAttempted`; por
  padrão, o `status`).
- **O id do evento** é escrito como o contrato o casa: `filing.eventId.prefix` do
  contrato que a assinatura serve (lido em `GET .../subscriptions/{id}/contract`) +
  o valor sorteado; sem `filing.eventId`, o JSON e o CSV mandam o valor cru (o do
  `index.csv`). O retorno XML escreve sempre `ID` + valor, como a Receita: sob um
  contrato sem `filing.eventId` o Reporter não o casa, e o gabarito diz o desfecho.
- **O retorno XML** é montado pela ferramenta: um `retornoLoteEventosAssincrono`
  (`lot` `v1_1_0`, o vigente, ou `v1_0_0`) com até 50 eventos por arquivo e até 20
  arquivos por pedido, cada evento um `retornoEvento` v1_5_0 (aceito: `cdRetorno` 0 e
  `dadosReciboEntrega/numeroRecibo`; recusado: `cdRetorno` 1 e as ocorrências, `tipo`
  2 erro e 1 aviso), sem assinatura. ANTES de enviar, cada arquivo passa no XSD do lote
  e cada `retornoEvento` no XSD dele, ambos sem a assinatura; um que não passa PARA a
  execução e nada é importado. Os XSDs vêm de `br/rfb/e-financeira/schema/` do
  `--catalog`. O catálogo guarda só o lote v1_1_0: o v1_0_0 é derivado dele trocando o
  namespace e voltando o `cnpjDeclarante` a numérico (`[0-9]{14}`), cada troca achada
  exatamente onde se espera. Os arquivos ficam em `--out`.
- **O CSV** tem uma linha por ocorrência (`;`, as nove colunas do Reporter); o JSON,
  até 1 000 resultados por pedido.
- **A resposta** (`RegulatorResultImport`): `source` (`xml`, `csv`, `api`), `received`,
  cada contagem, o item de todo evento cujo desfecho não é aceito/recusado/duplicado,
  e, no XML, os eventos e o declarante de cada arquivo. Depois, cada relatório que
  recebeu resultado é relido: `regulatorResult` com o status, o recibo (aceito) ou o
  código e as ocorrências (recusado), e o `source`.
- **Idempotente:** `counts` é o da PRIMEIRA importação. Antes de importar, o resultado
  que cada relatório já guarda é lido; o evento cujo resultado é o mesmo que vai
  (mesmo recibo; mesma recusa, mesmos códigos) é esperado `duplicate`.

**A exclusão pelo relatório excluído** (`"action": "exclusion"`, `documentId` da
exclusão, `of`/`child` do relatório excluído): `POST
/v1/regulatory/reports/{id}/exclusion-filing` com a assinatura da exclusão da execução
(`subscribe: false`: a instituição não a assina e o pedido não nomeia nenhuma), o
`excludes` do rascunho tem de nomear o relatório e o recibo dele, o arquivo é julgado
(`elements`) e, com `approve`, aprovado. Com `result` (`{form, receipt, lot?}`) a
aceitação da exclusão é importada (com o recibo excluído) e o relatório excluído tem
de ficar com `excludedAt` e `excludedByReportId` igual à exclusão. Numa execução
seguinte, a exclusão aprovada antes (a que marcou o relatório, ou uma `Final` dele que
a Receita não recusou) é julgada no lugar. `refused` pede a recusa da rota
(`RPT-0277`, `RPT-0278`, `RPT-0279`, `RPT-0282`, ...).

**Chaves para a segunda execução (cenários T e U).**

- `excludedBy: "<label>"` num original aprovado: a entrada de exclusão listada depois, gerada dele (`of`). Numa execução seguinte, o original a julgar no lugar é o que ela deixou marcado excluído (sem a marca, o que está de pé).
- `once: true` com `approve`: numa execução seguinte, a entrega aprovada com os mesmos parâmetros (e o mesmo `only`) é julgada no lugar. Numa geração dividida de retificação, outra geração acharia os filhos desta aprovados sem resultado e pularia toda chave com `RPT-0275`; numa exclusão digitada à mão, a segunda seria recusada na aprovação com `RPT-0282`.
- `marks: [{of, child?, by}]` num resultado: depois da importação, o relatório nomeado tem de estar marcado excluído pelo relatório da entrada `by` (a exclusão digitada é casada pelo recibo).
- `untouched: [{of, child?}]` numa exclusão com `result`: o relatório nomeado NÃO pode ficar marcado (o Reporter marca só o que a exclusão nomeia).
- `derivedParameters` numa entrada de evento é conferido contra o que o relatório gerado registrou, como na prévia; em ambos, `fromReportOf: "<label>"` vira o `fromReportId` do relatório daquela entrada nesta execução.
- Uma entrega aprovada numa execução anterior e julgada no lugar não é conferida pela ordem dos ids desta execução.

**A prévia dos parâmetros derivados** (`"action": "preview"`): `POST
/v1/regulatory/subscriptions/{id}/derived-parameters` com os `parameters`, sem criar
nada. `derivedParameters: [{name, derived?, used?, basis?, counted?, overridden?,
fromReportId?, noteContains?}]` confere os nomes (sem faltar nem sobrar) e cada campo
dado; `warnings`, como na geração.

**Assinatura do XSD.** `relaxed_schema` tira o import do XMLDSig e o `ds:Signature`
onde quer que o import aponte (`../../Comum/` nos eventos, `../comum/` nos retornos);
`resolved_schema` mantém a assinatura e aponta o import para o
`xmldsig-core-schema.xsd` da pasta do XSD, para conferir um retorno que a Receita
assinou (um arquivo que traz `xmldsig#` é conferido assim).

Os testes (`test_homologate.py`) rodam estes fluxos contra um Reporter falso. Os que
precisam dos XSDs do retorno leem o catálogo de `HOMOLOGATION_CATALOG` (por padrão,
este checkout) e são pulados, dizendo por quê, sem eles ou sem `xmllint`.

**Autenticação.** O script não manda token ao Reporter. Com a autenticação do Reporter ligada,
a aprovação exige o token de uma **pessoa** (`RPT-0201` para um token de aplicação);
a homologação roda contra um Reporter sem autenticação.

## MovOpFin de ponta a ponta (cenários O a V)

O evtMovOpFin (`br.rfb.efinanceira-mov-op-fin` 1.0.0) e o Fechamento 1.1 foram
homologados contra o Midaz v4.6.0 local (legado, e envelope nas variantes) e o Reporter
da branch da MovOpFin, com o catálogo montado deste checkout. O que cada peça prova:

- **Gerações divididas.** Uma geração por mês (`anoMesCaixa`), um filho por declarado
  (`tpNI|NI`); os cenários conferem `counts` (mantidos, descartados, pulados), os pulados
  com o código, os avisos (`conta-sem-titular`, `vinculado-sem-cadastro`,
  `estorno-de-mes-anterior`, `sem-abertura`, `apos-fechamento`) e cada filho contra o XSD e
  o gabarito. O (janeiro a julho de 2026) prova o limite, o carregamento até junho e o
  recomeço em julho; P, dezembro e o mês do encerramento; Q, as pessoas ligadas; R e R2, a
  mesma titularidade (do CPF, e do conjunto de titulares de uma conta conjunta); S, as contas sem titular; V, o estorno de um lançamento de mês
  anterior (o estorno fica no mês da execução: julga-se do mês seguinte em diante).
- **Resultados da Receita (T).** Retornos importados em XML (lote v1_1_0 e v1_0_0), CSV e
  JSON; os recusados de volta como originais; a retificação em lote sem `nrRecibo`, cada
  filho com o recibo da última entrega aceita (`RPT-0275`/`RPT-0282` nas que não têm); um
  resultado importado para cada documento da e-Financeira (cadastro, abertura,
  movimentação, fechamento e as duas exclusões).
- **Exclusões (T).** O evtExclusao gerado do filho aceito (e do cadastro) marca o excluído
  quando a aceitação é importada; o evtExclusaoeFinanceira marca só a abertura; as recusas
  da rota (`RPT-0277`, `RPT-0278`, `RPT-0280`, `RPT-0282`).
- **Parâmetros derivados (U, e N na 1.1.0).** `fechamentoMovOpFin` da movimentação aceita
  (base `accepted`) ou só aprovada (base `approved`, com a nota), `contasAReportarCRS`/
  `FATCA` do cadastro aceito, e o valor informado registrado como trocado (`overridden`)
  só quando difere do derivado. Um opcional derivado não se apaga na geração: o
  informado só pode escrever `0`.
- **O mês da execução.** O Midaz grava no dia da chamada o hold, o commit, o cancel, o
  estorno, a tarifa v2, a cobrança e o encerramento. As entradas que dependem deles usam
  `{runMonth}`/`{runDay}` e, enquanto o mês não fecha em Brasília, esperam a recusa
  `400 RPT-0140` `has not closed`; do primeiro dia do mês seguinte em diante são geradas e
  julgadas sem mudar o gabarito. Nas execuções de 25/11/2026, as entradas de 2026-11 de P
  (a conta encerrada no dia e as retenções confirmada e pendente) ficaram nessa recusa:
  julgam-se a partir de 01/12/2026.
- **Envelope (variantes de O e Q, ver "Modo envelope do CRM").** Os arquivos saem iguais
  aos do legado, salvo o CNPJ e o id do evento, também com Q em cinco partes.
- **Equivalência das partes (Q).** O mesmo mês com todas as chaves numa parte e com
  `REGULATORY_SPLIT_PARTITION_SIZE=2` (cinco partes): os mesmos mantidos, descartados,
  pulados e as mesmas chaves.

**A rodada de volume (50 mil declarados).** Na organização do teste de carga do Reporter
(100 mil titulares, sem endereço nem vinculados), com o `binding.example.yaml` deste
checkout mais só o corte dos titulares pela metade e o endereço e o CRS como constantes:

| Mês | Situação | Mantidos / criados / falhos | Partes | Tempo total | Parte mais lenta (média) | Pico do worker |
|---|---|---|---|---|---|---|
| 2026-10 | `Done` | 50 000 / 49 740 / 260 | 10 | 370 s | 49 s (36 s) | 594 MB de 1 GiB |
| 2025-12 | `Done` | 50 000 / 49 740 / 260 | 10 | 320 s | 33 s (31 s) | 592 MB de 1 GiB |

Nenhuma concessão perdida, nenhuma reentrega. Os 260 filhos falhos são contas do seed sem
instrumento (sem `numConta`: `RPT-0138`), o desfecho que o manual descreve. Duas medidas
ficaram como achado (abaixo): cada filho congela o binding inteiro, e a leitura inteira dos
cadastros põe um piso de memória.

**A rodada da 1.1.0 (a mesma titularidade pelo conjunto de titulares).** A comparação por
conjunto troca o `lado` (uma linha por transação e sentido) por pares de pernas (perna da
parte x perna do outro lado da mesma transação), e só as contas conjuntas multiplicam os pares
pelos cotitulares. O custo é por parte (as leituras novas são estreitadas pelas contas da
parte, e as tabelas de documentos vêm do escopo da parte e dos cotitulares, nunca dos 100 mil
cadastros), então a rodada mede uma parte de 5.000 titulares. Organização de 10 mil titulares
(duas partes), mês 2026-10, o mesmo Reporter, a mesma 1 GiB de memória do worker e o mesmo
mapeamento, só com o bloco da mesma titularidade trocado:

| Mapeamento | Situação | Mantidos | Partes | Tempo total | Pico do worker (docker stats, 1 s) |
|---|---|---|---|---|---|
| 1.0.2 (`lado`) | `Done` | 10 000 | 2 | 90 s | 292 MiB |
| 1.1.0 (pares) | `Done` | 10 000 | 2 | 95 s | 289 MiB |

Na carga todo lançamento é 1:n ou n:1 de uma conta sem titular (o aporte) com 250 contas, então
os pares são uma por perna da parte: nenhuma junção multiplica. O custo que sobra é quadrático
só na transação n:m, em que os pares são as pernas de um lado vezes as do outro, contados na
barreira de linhas de cada leitura (`DATASOURCE_DEFAULT_ROW_CEILING`, 150 000): uma única
transação com 400 débitos e 400 créditos de contas da mesma parte faz 160 000 pares e passaria
dela (não medido; a carga não tem n:m).

**O tamanho da partição (`REGULATORY_SPLIT_PARTITION_SIZE`).** O teto de linhas de cada
leitura (`DATASOURCE_DEFAULT_ROW_CEILING`, 150 000) vale por partição, e o que o consome são as
pernas lidas por chave no mês: chaves por partição ≈ 150 000 ÷ (pernas lidas por chave no mês).
Uma transação em lote, com centenas de pernas, multiplica essa conta. A carga de 100 mil passou
com 2 500 chaves por partição (a última execução, de 2026-12-11: Done, 1 558 s, 40 partições,
pico de 1 663 MiB, ~1,62 GiB, no worker de 2 GiB com o orçamento de volume desligado). No estresse n:m (5 x 5 pernas, cinco titulares por
conta conjunta) o mapeamento anterior falhava em `cotitularesDoPar` por volta de 1 080
transações por partição (falhou com 1 160); o atual, que só liga os cotitulares aos pares do
mesmo tamanho e do mesmo principal (`chavesDosPares`), gerou 1 632 sem falha, e os mesmos
totais nos meses que o anterior também gerava. O próximo teto é o de `paresDePernas`
(cerca de 50 linhas por transação 5 x 5, ou seja, na casa das 3 000 transações; estimativa, não medido).

**100 mil titulares não geram neste Reporter, com nenhum dos dois mapeamentos.** O worker
de 1 GiB do Reporter de hoje (que tem o orçamento de volume de linhas do relatório,
`REPORT_VOLUME_BUDGET_BYTES`, derivado do limite do container: 128 MiB) termina a parte 1 de
20 em `Failed` ("The report holds more row data than this worker's volume budget of
134217728 bytes") com o mapeamento 1.0.2 e com o 1.1.0, e também com os titulares cortados
pela metade (as leituras inteiras de `cadastros` e dos instrumentos continuam nos 100 mil
cadastros e 149 mil instrumentos). As rodadas de 50 e de 100 mil acima são de antes desse
orçamento. Para fechar o portão dos 100 mil é preciso um worker com mais memória ou
`REPORT_VOLUME_BUDGET_BYTES` maior; este stack não foi reiniciado.

**O leiaute particionado do Midaz v4.6.0.** Um segundo ledger v4.6.0 sobre bancos vazios
(as migrações `000051`/`000052` particionam `transaction` e `operation` por `created_at`
só num banco vazio, como o de todo tenant novo) rodou o cenário O inteiro: os mesmos
desfechos e os mesmos arquivos do O principal (nenhuma diferença, 68 XMLs no XSD). O
EXPLAIN das leituras de `operation` mostra a poda por `created_at` e o índice de conta de
cada partição; as junções com `transaction` (o status e o estorno) não são podadas (achado
abaixo). O mês de Brasília entra três horas na partição UTC do mês seguinte.

## Modo envelope do CRM (variantes de O e Q)

No modo envelope o Midaz guarda cada campo cifrado do CRM (documento, nome, contato,
o documento de cada vinculado...) como `tink:v{n}:` com a chave da organização, e a
chave da organização embrulhada pelo Vault Transit (`transit-st/org-<organização>`). O
Reporter decifra cada valor com essa chave, que ele desembrulha com a própria AppRole
só de `decrypt`. As variantes `*-envelope.json` provam que o arquivo sai o mesmo:

- **mesmos dados, organização nova.** O cenário é o de O ou Q com outro CNPJ e outro
  nome (`legalName`, `doingBusinessAs`, e o CNPJ nos `fills`); titulares, contas,
  vinculados e lançamentos são os mesmos. O gabarito é o do legado com o CNPJ trocado —
  os números são os mesmos por construção. De O, o razão é o inteiro, e só a abertura,
  janeiro e fevereiro são julgados.
- **a organização tem de nascer com o ledger em envelope.** Ligar o Vault não converte
  as organizações que já existem (O e Q legado leem igual antes e depois da troca); a
  criada com o Vault ligado ganha a chave no Transit (`org-<organização>`) e guarda o
  CRM cifrado. O `setup` da variante roda, portanto, com o ledger em envelope.
- **compare com o legado.** Os arquivos das duas organizações saem iguais, salvo o CNPJ
  do declarante e o `id` do evento. Em Q, as mesmas chaves numa parte e com
  `REGULATORY_SPLIT_PARTITION_SIZE=2` (as partes são cortadas pelo `_id` do cadastro,
  texto puro).

Ligar e desligar (Midaz local, Vault `midaz-hc-vault` da infra do Midaz, modo
single-tenant: `transit-st`):

```bash
# 1. Ledger em envelope: as KMS_* num arquivo FORA do repositório, lido depois do .env
#    (KMS_VENDOR=hashicorp-vault, KMS_VAULT_ADDR=http://midaz-hc-vault:8200,
#    KMS_VAULT_AUTH_METHOD=approle, KMS_VAULT_ROLE_ID, KMS_VAULT_SECRET_ID), por um
#    override do compose do ledger com `env_file: !override [.env, <arquivo>]`
cd <midaz>/components/ledger
docker compose -f docker-compose.yml -f <override-envelope> up -d --no-build ledger

# 2. Worker do Reporter com as mesmas KMS_* (a AppRole do Reporter, só decrypt em
#    transit-st/decrypt/org-*), também por arquivo fora do repositório; ver o
#    tools/loadtest/README.md do Reporter, § 6
# 3. As variantes
for S in tools/homologation/scenario/q-efinanceira-movopfin-vinculados-envelope.json \
         tools/homologation/scenario/o-efinanceira-movopfin-limites-envelope.json; do
  MIDAZ_URL=http://localhost:3002 python3 tools/homologation/homologate.py setup   $S
  MIDAZ_URL=http://localhost:3002 python3 tools/homologation/homologate.py reports $S --bindings .
done

# 4. De volta ao legado: o ledger sem o override (KMS_VENDOR=none do .env), o worker
#    sem o arquivo de KMS, e o Q de novo: as organizações legado continuam lidas
docker compose -f docker-compose.yml up -d --no-build ledger
```

Com o ledger de volta em `none`, a API do Midaz responde `500`/`0046` para os titulares
de uma organização envelope; e um worker sem KMS recusa a geração dela com `RPT-0272`
(o registro diz envelope e o worker não tem como decifrar) — nunca um arquivo com o
valor cifrado.

O que o motor recusa num campo cifrado, e a variante Q mostrou contra o Reporter:

- **partir por campo cifrado:** um `partition` no `document` do cadastro é recusado ao
  salvar o binding (`400 RPT-0143`, "an encrypted field of plugin_crm; a partition
  lists plain values"); o binding de referência parte pelo `_id`;
- **filtrar pelo valor de um campo cifrado** de uma organização envelope: o filtro
  `document eq` nos titulares termina a geração em `Failed` com `RPT-0271` (os índices
  de busca do envelope são PRF da organização, que o Reporter não calcula; no legado
  o mesmo filtro casa pelo hash). `isNull`/`notNull` não pedem valor e passam.

## SIMBA: o arquivo gerado contra um gabarito, sem Midaz (`simba/`)

Os documentos do SIMBA leem o CRM, a metadata das transações e as bases dos plugins
Pix e TED, além do razão, e as linhas dos plugins não se criam pela API do Midaz. Por
isso a prova deles aqui é de outra forma: o motor do Reporter recebe as linhas de cada
conjunto **já como a extração as entrega** e gera o arquivo, que é comparado byte a
byte com um gabarito **escrito à mão**. Prova o template e o contrato; a leitura das
bases é dos casos E2E.

```
simba/<cenario>/
  scenario.json                  documentos (path a partir da raiz, ex. br/bcb/simba/extrato),
                                 parâmetros da geração (system) e a instituição
  rows/<documento>/<conjunto>.json   as linhas de um conjunto do contrato (número JSON = float64, como no worker)
  expected/<documento>.txt       o arquivo esperado: TAB, CRLF, ASCII
  mutants.json                   as quebras que o gabarito tem de pegar (opcional)
```

Cada item de `mutants.json` troca um trecho de um arquivo de um documento
(`document`, `file`, `old`, `new`), diz quantas vezes o trecho aparece (`count`; outro
número reprova, para a quebra não deixar de se aplicar calada) e onde o arquivo gerado
tem de divergir primeiro do gabarito (`expect`: documento, linha e campo). Mudou o
template num trecho que um mutante cita: o mutante muda junto, aqui.

| Cenário | O que cobre |
|---|---|
| `a-saldo-e-contraparte` | **Sintético.** EXTRATO: saldo devedor no cheque especial (`1250 D`), saldo devedor abaixo de meio centavo (`000 C`), exatamente meio centavo (`001 D`), bloqueado somado ao disponível, saldo que o ponto flutuante não representa (0,29 ⇒ `029`), códigos 223, 125, 259, 133 e 105, a sessão de uma transação com a tarifa. ORIGEM-DESTINO: contraparte de um Pix do Banco do Brasil (ISPB `00000000` ⇒ `001`), TED sem ISPB (`999`), perna interna com o titular, tarifa com a própria instituição e a linha sem contraparte; o campo 2 é o campo 1 do EXTRATO |
| `b-cheque-especial` | **Sintético.** O Midaz grava a parte coberta pelo disponível numa operação e a parte tirada (ou paga) do cheque especial em outra, na chave `overdraft`: Pix recebido que paga 70 de dívida (70 + 30), Pix enviado de 100 com 30 disponíveis (30 + 70) e a tarifa da mesma transação toda no cheque especial (0,00 + 1,00). EXTRATO com as duas linhas de cada operação, na mesma sessão, o saldo da linha `overdraft` = menos a dívida (`7000 D`, `7100 D`); ORIGEM-DESTINO com a contraparte do Pix nas duas linhas (Bradesco `237`, Banco do Brasil `001`, CNPJ alfanumérico) e a tarifa com a instituição; CONTAS com saldo devedor no início e no fim (`7000`, `7100`) |

A família `efinanceira/` usa a mesma forma para um evento da e-Financeira: o gabarito é o
XML de uma entrega (UTF-8, LF), comparado byte a byte do mesmo jeito.

| Cenário | O que cobre |
|---|---|
| `efinanceira/movopfin-amostra` | **Sintético.** Uma entrega filha do evtMovOpFin de dezembro de 2026, as linhas como a geração do mês as entrega depois das regras (`keepWhen`, `setUnless`): um declarado (CPF) com uma conta em `contaTitular` (totais, mesma titularidade, saldo negativo `-150,75`) e uma em `contaVinculado` (representante legal da conta de um CNPJ: subtipo `107` com `OECD606`, abertura presencial com celular, encerrada no mês, totais `0,00` abaixo do limite e saldo positivo); o endereço montado das partes. 15 mutantes: o mês com hífen, opcionais omitidos, partes do endereço trocadas, totais trocados entre si, o saldo sem sinal, a relação da pessoa ligada, o número de titulares e o pagamento lidos do conjunto errado. O gabarito passa no XSD sem a assinatura (comando em `br/rfb/efinanceira-mov-op-fin/schema/README.md`) |

O teste que roda os cenários fica no Reporter (o motor) e lê
`tools/homologation/*/*/scenario.json` a partir da raiz do catálogo em
`REGULATORY_CATALOG_HOMOLOGATION_DIR`. Um gabarito novo é escrito à mão a partir das
linhas e da norma, nunca copiado da saída do motor.

## SCR: o 3040 pelo binding de referência (`scr/`)

Mesma forma do `simba/`, com um passo a mais: o cenário que nomeia um binding
(`bindings` no `scenario.json`) traz `queries/<documento>/<consulta>.json`, as linhas de
cada consulta como a leitura as entrega, e `binding-edits.json`, as edições sobre o
`binding.example.yaml`. O motor junta as consultas e gera, e o resultado é comparado com
o gabarito escrito à mão.

| Cenário | O que cobre |
|---|---|
| `c-conglomerado-3040` | **Sintético.** SCR 3040 com o vínculo de conglomerado do Lender: dois clientes PJ no mesmo grupo (`CongEcon="GRUPO-A"`), titular vinculado sem operação (o vínculo não cria `Cli`) e cliente sem vínculo (junte de esquerda, sem o atributo); `RendMes` positiva e negativa, e `MetodDifTJE="N"` do binding de referência |
| `d-renda-ausente-3040` | **Sintético.** SCR 3040 com titular sem renda (PF) e sem faturamento (PJ) no CRM: os dois saem com `FatAnual` em branco, em aberto só na linha deles, e os outros dois clientes e todas as operações saem escritos; o motor sem a lacuna por linha recusa a geração inteira (`RPT-0138`). Dois mutantes: o template que escreve `0.01` no titular sem valor e o binding que escreve `0.01` em todo titular |
| `e-renda-ausente-3042` | **Sintético.** SCR 3042 sobre a comparação do `b-comparacao-3042` com um titular PF e um PJ sem renda ou faturamento no CRM: `FatAnual` em branco só nos dois `Cli`, o resto da comparação como no `b`. Um mutante: o template que escreve `0.01` |
| `e-valor-justo-3040` | **Sintético.** SCR 3040 com o valor justo que o Lender publica, data-base 2027-02: operação a valor justo viva (`VlrJusto` diferente de `VlrContBr`, sem `TJE`), a custo amortizado (sem `VlrJusto`), a valor justo baixada a prejuízo (`VlrContBr` e `VlrJusto` em `0.00`) e a que saiu no mês por cessão (`Inf` 0304 com a data de aceite da cessão como `Cd`, sem `ProvConsttd`, `ClasAtFin`, `VlrContBr`, `VlrJusto` nem `CartProvMin`). Um mutante: o template que escreve `VlrJusto` sem conferir o valor |

## CCS: o arquivo do motor, byte a byte, e o mesmo arquivo no XSD do BCB (`ccs/`)

Mesma forma do `scr/` (cenário com binding: `queries/<documento>/<consulta>.json`, `binding-edits.json`, `expected/<documento>.txt`, `mutants.json`), para os quatro documentos da família: `accs001`, `accs005`, `ccs0002` e `ccs0004`, todos pelo `binding.example.yaml` (CRM do Midaz). Duas provas, uma em cada lado:

| Prova | Onde roda | O que prova |
|---|---|---|
| `TestCatalogHomologationBinding` e os mutantes | Reporter, com `REGULATORY_CATALOG_HOMOLOGATION_DIR` apontando para este catálogo | o motor gera de cada `queries/` exatamente os bytes de `expected/` |
| `tools/test_ccs_xsd.py` | CI do catálogo (`pr-validation.yml`), sem Go nem Reporter | cada `expected/` passa no XSD do documento em `br/bcb/ccs/<documento>/schema/` |

**O gabarito da família CCS é gerado pelo motor, não escrito à mão.** Ao contrário do SIMBA e do SCR, o `expected` daqui é a saída do próprio motor sobre as linhas do cenário, lida por uma pessoa e conferida no XSD. O que impede de regravá-lo às cegas é o teste Python (`CASES`, o que cada caso tem de dizer: `TpVinc` 2 do cotitular, `SitInfDettPessoa` 01 e 02, `SitCt` 1 a 4, `TpOpCCS` I, A e E, o dia UTC) e os mutantes. O gabarito não prova que o template segue a norma; prova que o arquivo é o mesmo de antes e que é válido para o BCB.

**Codificação.** O motor entrega UTF-16BE com BOM (`reporter:output-encoding=utf-16be`), e o `expected` guarda esses bytes. O `xmllint` lê o arquivo como está, sem decodificar: o teste valida os mesmos bytes que o Reporter guarda. Para ler um gabarito: `iconv -f UTF-16 -t UTF-8 expected/ccs0002.txt`. Na falha do teste do Reporter o diff sai com os bytes UTF-16 (um `\x00` antes de cada caractere); a linha do diff é a do arquivo.

**Como ler o `expect` dos mutantes.** O arquivo é XML, sem TAB: o campo é sempre 1, e a linha é a do XML decodificado.

| Cenário | Documentos | O que cobre |
|---|---|---|
| `a-pessoa-resposta-normal` | ccs0002, accs005 | resposta por pessoa: titular com cotitular (`TpVinc` 2), procurador (3) e o próprio titular listado como parte, que não se repete |
| `b-pessoa-varias-contas-e-partes` | ccs0002, accs005 | quatro instrumentos da mesma pessoa: titular, titular de conta encerrada no período, responsável de conta de pagamento (`TpVincBDV` 3, sem agência) e cotitular da conta de outro titular (`TpVincBDV` 2); as contas saem na ordem da chave (agência, depois número), então a conta de pagamento sem agência vem primeiro |
| `c-pessoa-negativa` | ccs0002, accs005 | só conta encerrada antes do período: `SitInfDettPessoa` 02 |
| `d-pessoa-liminar-com-conta`, `e-pessoa-liminar-sem-conta` | ccs0002, accs005 | a pessoa consultada sob liminar, com e sem conta: `SitInfDettPessoa` 01 |
| `f-pessoa-liminar-de-vinculado` | ccs0002, accs005 | o procurador sob liminar: `SitInfDettVincd` 01 |
| `g-conta-ativa` a `k-conta-com-um-vinculado-sob-liminar` | ccs0004 | resposta por conta: `SitCt` 1 (titular, cotitular e procurador), 2 (agência sem a conta), 3 (encerrada, com `DtFimVinc`), 4 (todos sob liminar) e o vinculado sob liminar omitido |
| `l-arquivo-inclusao-encerramento-e-exclusao` | accs001 | atualização diária: inclusão (`I`) de titular, cotitular e procurador sem cadastro de titular, encerramento por `A` com `DtFim` e exclusão (`E`) de um início errado do espelho seguida da inclusão do certo |
| `m-arquivo-evento-entre-meia-noite-e-3h-utc` | accs001 | evento entre 00:00 e 03:00 UTC de 2026-12-09 (21h a 24h de 2026-12-08 em Brasília): conta sem abertura criada às 01:30 UTC sai com `DtIni` 2026-12-09, e conta apagada às 02:15 UTC com `DtFim` 2026-12-09. O mutante troca o fuso do contrato para `America/Sao_Paulo` |
| `aa-arquivo-datas-escritas-de-varias-formas` | accs001 | as datas escritas como o CRM as aceita, sem recusar o dia: a abertura (texto livre no Midaz) como instante com fuso (`2026-12-08T22:00:00-03:00` sai `DtIni` 2026-12-08, o dia escrito, e não o dia UTC), como dia e como instante UTC; o encerramento às 03:00 UTC (`DtFim` 2026-12-05) e o vínculo do procurador de 03:00 UTC a 01:00 UTC (`DtFim` 2026-12-09, o dia UTC). Três mutantes: o formato do dia escrito da abertura muda (o arquivo se reordena); o dia UTC no lugar do dia escrito (o motor não deixa fazer isso só pelo contrato, porque a abertura como `date` não carrega com o dia cortado dela, então o mutante faz no template o que um contrato `date` faria: a abertura de 22h com fuso -03:00 sai um dia depois); e o fuso do contrato vira `America/Sao_Paulo` (o fim do vínculo muda de dia) |
| `n-arquivo-mesmo-numero-em-duas-agencias` | accs001 | a agência na chave da conta: o mesmo número em duas agências do mesmo titular são duas contas (uma com cotitular, a outra com procurador), e as três pessoas entram com `I`. Um mutante: a pessoa da conta da agência 0002 some do arquivo |
| `o-arquivo-conta-de-pagamento-sem-agencia` | accs001 | a conta de pagamento sem agência, com o mesmo número de uma conta de outra titular numa agência: o marcador fixo (`whenBlank`) dá a chave à agência vazia, o marcador não aparece no arquivo, e as três pessoas entram com `I`. Um mutante: a pessoa da conta sem agência some do arquivo |
| `t-arquivo-conta-sem-numero`, `z-arquivo-duas-contas-sem-numero`, `u-arquivo-numero-repetido`, `x-arquivo-sem-numero-apagada-e-viva` | accs001 | o id do instrumento identifica a conta quando o número falta ou se repete: uma conta sem número, a única da agência (`t-`); duas contas sem número na mesma agência e titular (`z-`); duas contas vivas com a mesma agência, número e titular (`u-`); e um instrumento sem número apagado ao lado de um vivo, do mesmo titular e agência (`x-`). Cada instrumento é uma linha, e o arquivo é o de hoje, que lê um instrumento por vez |
| `fa-arquivo-numero-apagado-e-recriado-com-dias-de-intervalo`, `fb-arquivo-numero-apagado-e-recriado-no-mesmo-dia`, `fc-arquivo-vinculo-de-conta-recriada` | accs001 | o número apagado e cadastrado de novo, na mesma agência e no mesmo participante: com dias de intervalo (`fa-`, apagado em 2026-12-05 e recriado em 2026-12-08) o arquivo traz o fim do antigo e o início do novo; no mesmo dia (`fb-`) o período segue contínuo; e com o titular e o cotitular nas duas contas (`fc-`) o arquivo traz o fim e o início de cada um dos dois vínculos, como o arquivo de hoje |
| `fd-arquivo-mesmo-numero-com-ids-na-ordem-de-leitura`, `ff-arquivo-numeros-diferentes-com-ids-na-ordem-de-leitura`, `fg-arquivo-parte-em-dois-instrumentos-de-numeros-diferentes`, `fh-arquivo-participantes-em-ordem-de-texto-inversa-a-dos-ids` | accs001 | a ordem de leitura dos instrumentos, que é a dos ids: dois instrumentos de mesmo número (`fd-`), dois de números diferentes com a ordem de texto dos números inversa à dos ids (`ff-`, e o cotitular nos dois, `fg-`) e dois participantes com a ordem de texto inversa à dos ids (`fh-`). Os períodos, os vínculos e o grupo de cada participante saem na ordem em que o arquivo de hoje os lê |
| `fj-arquivo-pessoa-com-dois-papeis-no-mesmo-instrumento`, `fk-arquivo-parte-repetida-no-mesmo-instrumento`, `fw-arquivo-parte-repetida-tres-vezes-no-mesmo-instrumento`, `fx-arquivo-parte-repetida-com-papeis-diferentes`, `fy-arquivo-parte-repetida-com-inicios-diferentes` | accs001 | o id da parte (`parteId`, o `_id` da parte relacionada) na chave de `vinculos`: a mesma pessoa, com o mesmo papel e início, ligada duas, três vezes, com papéis diferentes ou com inícios diferentes ao mesmo instrumento sai uma vez, como no arquivo de hoje (o gabarito vem do `-export` da prova byte a byte, que confere os mesmos bytes contra o template do br-ccs), e as partes de um instrumento saem na ordem do cadastro (`fj-`: o representante de 2026-12-07 a 2026-12-08, listado antes, sai antes do cotitular de 2026-12-02 a 2026-12-03). Dois mutantes: o template sem a conferência do início já escrito escreve a parte repetida duas vezes (`fk-`), e o id da parte depois do papel na chave põe as partes na ordem do documento, do início e do papel (`fj-`) |
| `ai-pessoa-mesmo-numero-em-duas-agencias` | ccs0002, accs005 | a conta pelo id do instrumento: o mesmo número (12345-6) em duas agências da mesma pessoa saem como dois BDVs, o primeiro com o cotitular (`TpVinc` 2) e o segundo com o procurador (3). Um mutante: a parte se liga à conta só pelo número, e as pessoas de uma conta aparecem na outra |
| `aj-pessoa-conta-sem-agencia-e-mesmo-numero-em-outra-agencia` | ccs0002, accs005 | a conta de pagamento sem agência (o marcador `-` escreve a agência vazia) ao lado do mesmo número na agência 0001: dois BDVs, o de pagamento sem `AgIF`. Um mutante: o marcador chega ao arquivo (`<AgIF>-</AgIF>`) |
| `ak-pessoa-parte-em-duas-contas-de-mesmo-numero` | ccs0002, accs005 | a pessoa consultada (Pedro) é parte de duas contas de mesmo número em agências diferentes (procurador de uma, cotitular da outra): dois BDVs, cada um liga a pessoa à sua conta. Um mutante: o `TpVincBDV` junta o vínculo das duas contas |
| `al-pessoa-uma-conta-sem-numero`, `ao-pessoa-conta-sem-numero-e-sem-agencia` | ccs0002, accs005 | uma conta de outros investimentos sem número, a única da agência, e uma sem agência e sem número: o BDV sai sem `CtCli` (e sem `AgIF`). Mutantes: o número vazio é impresso, e a agência vazia é impressa |
| `am-pessoa-duas-contas-sem-numero-na-mesma-agencia` | ccs0002, accs005 | duas contas sem número na mesma agência: dois instrumentos, dois BDVs sem `CtCli` |
| `ga-pessoa-duas-contas-com-a-mesma-agencia-e-o-mesmo-numero`, `gb-pessoa-duas-contas-sem-agencia-com-o-mesmo-numero` | ccs0002, accs005 | duas contas da mesma pessoa com a mesma agência e o mesmo número (e duas de pagamento sem agência com o mesmo número): o id do instrumento as distingue, dois BDVs, cada um com as pessoas da sua conta. Um mutante em cada: a parte se liga à conta só pelo número, e as pessoas de uma conta aparecem na outra |
| `gc-pessoa-conta-apagada-e-cadastrada-de-novo-com-o-mesmo-numero` | ccs0002, accs005 | a conta apagada e cadastrada de novo com o mesmo número: as linhas das consultas são só as da conta viva (a leitura do binding já tira a apagada pelo `deleted_at` nulo), e o arquivo traz essa conta, com o cotitular dela e nenhuma pessoa da apagada. Que a apagada fica de fora do arquivo o cenário não prova: quem prova é a ferramenta `tools/ccs_parity`, que lê as duas contas |
| `gd-pessoa-parte-vinculada-repetida-na-conta` | ccs0002, accs005 | a mesma pessoa listada duas vezes no mesmo instrumento: duas partes, e o arquivo a traz duas vezes no Grupo Vinculado |
| `gf-pessoa-contas-lidas-fora-da-ordem-dos-ids`, `gh-pessoa-partes-com-ids-fora-da-ordem-da-lista` | ccs0002, accs005 | o CRM entrega os instrumentos, ou as partes de um instrumento, fora da ordem dos ids: os grupos saem na ordem dos ids (a chave do conjunto), e não na da entrega |
| `bm-pessoa-duas-partes-sem-documento-fora-do-periodo` | ccs0002, accs005 | duas partes sem documento, com o mesmo papel e início, ambas fora do período: a entrada tem duas linhas de parte, nenhuma sai, e o arquivo imprime uma só pessoa ligada (o procurador); a geração não recusa |
| `an-pessoa-duas-contas-sem-numero-em-agencias-diferentes` | ccs0002, accs005 | duas contas sem número, uma em cada agência: duas chaves, dois BDVs sem `CtCli`. Um mutante: a agência da conta não chega ao arquivo |
| `ar-pessoa-abertura-vazia` | ccs0002, accs005 | a abertura vazia vale a criação da conta (`DtIni` 2020-01-02), como hoje. Um mutante: a abertura vazia deixa de cair na criação |
| `y-conta-sem-abertura-criada-depois-da-referencia` | ccs0004 | conta sem abertura criada em 2025-06-01 e pedido de 2024: o titular não entra no período (o corte usa a criação, a mesma data que o `DtIniVinc` imprime) e a resposta sai com `SitCt` 1 só com o procurador, cujo vínculo o cadastro data em 2024-03-01. Um mutante: o corte volta a olhar só a abertura, e o titular sai com `DtIniVinc` 2025-06-01 |
| `az-conta-sem-abertura-criada-depois-da-referencia-titular-sob-liminar` | ccs0004 | a mesma conta (sem abertura, criada em 2025-06-01, pedido de 2024) sem parte alguma e com o titular sob liminar: para decidir a resposta o vínculo do titular sem abertura conta desde sempre, como no br-ccs de hoje, e o arquivo é `SitCt` 4. Sem mutante: o corte trocado recusa a geração (c4) em vez de mudar o arquivo, e o mutante teria de gerar |
| `bd-pessoa-datas-em-instante-fora-da-meia-noite-utc` | ccs0002, accs005 | o encerramento às 03:00 UTC (`DtFim` 2026-03-05) e o vínculo do cotitular de 2026-03-02 às 03:00 UTC a 2026-03-09 às 01:00 UTC (`DtIniVinc` e `DtFimVinc` no dia UTC): a geração não recusa o instante fora da meia-noite UTC. Um mutante: o fuso do contrato vira `America/Sao_Paulo` e o fim do vínculo muda de dia |
| `be-conta-datas-em-instante-fora-da-meia-noite-utc` | ccs0004 | a mesma conta por conta: `SitCt` 3, o titular com `DtFimVinc` 2026-03-05 e o cotitular de 2026-03-02 a 2026-03-09. Um mutante: o fuso de São Paulo move o fim do vínculo |
| `bf-pessoa-parte-sem-documento-fora-do-periodo` | ccs0002, accs005 | a pessoa consultada (Maria) é titular com um procurador no período (Pedro) e uma responsável sem documento cujo vínculo terminou em 2025-12-31, antes do período: a responsável não vai ao arquivo e a geração não recusa por ela (o documento da parte não é exigência do contrato). Sem mutante: o contrato que volta a exigir o documento recusa a geração, e o mutante teria de gerar |
| `bh-pessoa-parte-sem-documento-fora-do-periodo-com-documento-nulo` | ccs0002, accs005 | o mesmo caso, com o documento da responsável nulo no CRM e não vazio |
| `bl-pessoa-consultada-e-parte-e-outra-parte-sem-documento-no-periodo` | ccs0002, accs005 | a pessoa consultada (Pedro) é procurador da conta de Maria, que tem uma responsável sem documento no período: o BDV dele leva só o titular no Grupo Vinculado, e a responsável sem documento não é impressa, então nada recusa |
| `cg-arquivo-instrumento-com-participante-vazio`, `ch-arquivo-instrumento-com-participante-so-com-espacos` | accs001 | o instrumento de Joao, com o documento do participante gravado vazio e só com espacos (o Midaz grava o texto como veio), fica fora do arquivo, com o procurador que ele traz, ao lado do instrumento normal de Maria: o marcador `SEMPART` (`whenBlank` do binding) não casa com nenhuma base de oito caracteres, e a geração não recusa o dia. Um mutante no `cg`: o marcador vira uma base de verdade (`12345678`) e o instrumento entra no arquivo |
| `cj-arquivo-participante-vazio-de-pessoa-que-esta-no-espelho` | accs001 | Joao consta no espelho e só tem o instrumento de participante vazio: o arquivo sai só com Maria, sem recusar o dia |
| `ck-pessoa-parte-sob-liminar-em-minusculas`, `cl-pessoa-parte-sob-liminar-com-tab-e-nbsp`, `cm-pessoa-parte-sob-liminar-com-sublinhado`, `cn-pessoa-titular-sob-liminar-em-minusculas` | ccs0002, accs005 | a parte (ou o titular) sob liminar que o CRM grava em minúsculas (CNPJ alfanumérico), com tab e espaço sem quebra nas bordas ou com sublinhado no meio sai como `SitInfDettVincd` 01, sem nome nem documento: o contrato declara `normalize: alphanumeric` nos documentos. Um mutante em `ck` e outro no `ccs0004` tiram o `normalize` do documento da parte, e a parte entra no arquivo |
| `cp-pessoa-parte-igual-ao-titular-em-minusculas`, `cx-pessoa-parte-sem-liminar-gravada-com-sublinhado` | ccs0002, accs005 | o titular listado também como parte em outra forma não se repete como vinculado de si mesmo, e a parte sem liminar sai com o documento canônico (só algarismos) |
| `cw-pessoa-parte-sem-liminar-gravada-em-minusculas` | ccs0002 | a parte sem liminar, CNPJ alfanumérico gravado em minúsculas, sai em maiúsculas (o XSD do ACCS005 só aceita algarismos, e o cenário fica de fora dele) |
| `cq-conta-parte-sob-liminar-em-minusculas`, `cr-conta-parte-sob-liminar-com-tab-e-nbsp`, `cs-conta-parte-sob-liminar-com-sublinhado`, `ct-conta-titular-sob-liminar-em-minusculas` | ccs0004 | a pessoa sob liminar gravada em outra forma é omitida da lista; no `cr` e no `cs` a geração que o template de hoje recusa (o documento não é CPF nem CNPJ) responde, com a pessoa omitida. Um mutante no `ct` tira o `normalize` de `titulares.documento`, e o titular sob liminar é listado |
| `cy-conta-parte-sem-liminar-gravada-em-minusculas`, `cz-conta-parte-sem-liminar-gravada-com-sublinhado`, `cv-conta-parte-repetida-gravada-de-duas-formas` | ccs0004 | a parte sem liminar sai com o documento canônico, e a mesma parte escrita de duas formas segue como hoje (a chave de `partes` é o id) |
| `ca-arquivo-abertura-escrita-com-fracao-zero`, `ca-pessoa-abertura-escrita-com-fracao-zero`, `ca-conta-abertura-escrita-com-fracao-zero` | accs001, ccs0002 e accs005, ccs0004 | a abertura escrita com fração zero (`2026-12-08T00:00:00.000Z`, a forma do `toISOString` do JavaScript): o dia escrito (2026-12-08) sai nos quatro documentos, como no arquivo de hoje |
| `da-arquivo-abertura-escrita-com-fracao-em-virgula`, `da-pessoa-abertura-escrita-com-fracao-em-virgula`, `da-conta-abertura-escrita-com-fracao-em-virgula` | accs001, ccs0002 e accs005, ccs0004 | a abertura escrita com fração em vírgula (`2026-12-08T00:00:00,000Z`, que o `time.Parse` do Go lê): o dia escrito (2026-12-08) sai nos quatro documentos, como no arquivo de hoje |
| `bg-conta-parte-sem-documento-fora-do-periodo` | ccs0004 | a conta tem o titular, um procurador no período e uma responsável sem documento fora dele: `SitCt` 1 com as duas pessoas do período, e a geração não recusa pela parte fora do período |

Os cenários desta tabela que não citam mutante não têm `mutants.json`: o `expected` deles é o arquivo que a ferramenta da prova byte a byte (`tools/ccs_parity`, com `-export`) gera pelo mesmo motor, e a prova confere esse arquivo contra o template do br-ccs de hoje. O que impede de regravá-los às cegas é o teste Python, em que cada arquivo esperado desses cenários está preso no `CASES`, que exige trechos do arquivo, ou no `SEQUENCES`; o `ABSENT` entra onde o cenário existe para que um valor da entrada não saia, e o `SEQUENCES`, onde o cenário existe para uma ordem ou uma repetição (`gd`, `gf` e `gh`, que só ele prende, e `cv`, que está nos dois): ele exige a lista inteira de valores de um elemento, na ordem do arquivo, e um `expected` regravado com as contas ou as partes trocadas, ou com a parte repetida impressa uma vez só, reprova. Nos cenários `t-`, `u-`, `z-` e `cj-` e nos dois `ca-` e `da-` do ACCS001 o arquivo é o mesmo, byte a byte, o da conta comum: o caso pega a conta que some ou que se imprime duas vezes, e não distingue um cenário do outro.

Os casos em que o template sempre gera (negativa, `SitCt` 2 e 4, liminar total) são os de `c`, `d`, `e`, `h` e `j`.

```bash
# No Reporter: os cenários da família, byte a byte, e os mutantes
GOWORK=off REGULATORY_CATALOG_HOMOLOGATION_DIR=<este catálogo> \
  go test -count=1 -tags unit -run 'TestCatalogHomologationBinding' -v ./pkg/reporter/binding/

# No catálogo: o XSD (precisa de xmllint; sem ele o teste reprova)
python3 tools/test_ccs_xsd.py
```

Mudou o template, o contrato ou o binding de um documento da família: gere o `expected` de novo com o motor, leia a diferença (`iconv`), confira os mutantes e o `CASES`, o `ABSENT` e o `SEQUENCES` do teste Python.
## CADOC 6209: cenários C, sem Midaz (`cadoc6209-c/`)

Mesma forma do `simba/`. O motor do Reporter recebe as linhas de cada conjunto do contrato
**já como a extração as entrega**, gera o `BACEN.ZIP` do 6209 e compara cada um dos oito
arquivos, byte a byte, com um gabarito **escrito à mão**. Prova o contrato e o template:
as regras dos campos e dos conjuntos, as recusas do template, o arredondamento, o
cabeçalho e as posições de cada registro. A leitura do razão e o mapeamento de referência
ficam fora desta família.

```
cadoc6209-c/<cenario>/
  scenario.json                     a descrição (a regra que o cenário prova, com a página do manual),
                                    o documento (br/bcb/cadoc-6209), a data-base e a data de geração
                                    (system), a instituição e, quando a geração tem de recusar, refused
  rows/cadoc-6209/<conjunto>.json   as linhas de um conjunto do contrato; conjunto sem arquivo = vazio
  expected/cadoc-6209/<ARQUIVO>     os oito arquivos esperados: CONGLOME.TXT, USUREMOT.TXT, ESTATCRT.TXT,
                                    ESTATATM.TXT, TRANSOPA.TXT, OPEINTRA.TXT, CONTATOS.TXT e DATABASE.TXT
  mutants.json                      as quebras que o cenário tem de pegar (opcional)
```

- **O gabarito é escrito à mão**, a partir das linhas e do manual do BCB
  (`br/bcb/cadoc-6209/schema/6209-manual-v2.0.8.pdf`), campo a campo, nunca copiado da
  saída do motor. Os arquivos são ISO-8859-1. Cada registro vem depois de CR LF, e nada
  vem depois do último registro. Um arquivo de dados sem registro é só o cabeçalho, com a
  quantidade `00000000`. O `DATABASE.TXT` é sempre só o cabeçalho, sem quantidade: a
  data-base `AAAAMM` ocupa as posições 25 a 30 (M p.24).
- **Valor decimal vai como texto JSON** (`"1.005"`) nesta família. Um número JSON
  passa por float64 (as linhas são lidas como o worker as lê) e o motor o escreve de
  volta na forma mais curta que volta ao mesmo float: `1.005` como número dá o mesmo
  `1,01` do texto. Mas um valor com mais dígitos do que o float64 guarda muda sem aviso
  (`1.0049999999999999` como número dá `1,01`; como texto dá `1,00`). Por isso o decimal
  vai como texto: ele diz, sem dúvida, os dígitos que a extração entrega (com os zeros à
  direita). Quantidade vai como número.
- **`refused`** (`{"br/bcb/cadoc-6209": ["texto", ...]}`): a geração tem de recusar, e a
  recusa tem de trazer cada texto (o código, o campo, o conjunto, a regra ou a frase do
  template). Documento recusado não tem `expected/`.
- **Mutante** (`mutants.json`): troca um trecho (`old`) de um arquivo do documento por
  outro (`new`). `count` diz quantas vezes o trecho aparece; outro número reprova, para a
  quebra não deixar de se aplicar calada. Num cenário que gera, `expect` diz onde o
  arquivo gerado tem de divergir primeiro do gabarito: o arquivo (os oito são lidos na
  ordem do contrato), a linha (o cabeçalho é a linha 1), o campo (1 num registro de
  posições) e a coluna (o byte na linha). Num cenário que recusa, `expect.accepted: true`
  diz que, sem a regra, a geração passa.
- **Mudou o template ou o contrato num trecho que um mutante cita: o mutante muda
  junto, aqui.**

| Cenário | Resultado | O que prova |
|---|---|---|
| `c01-trimestre-cheio` | gera | trimestre cheio, os sete arquivos de dados com registro (o `DATABASE.TXT` só tem o cabeçalho); líder na primeira linha e nome cortado em 50 (M p.6); lido + declarado na mesma chave numa linha, chave só declarada com linha própria; produto 07 com valor zero (M p.18); USUREMOT internet PF 1 e mobile PF 42, sem os cotitulares do CRM no campo (a nota 2, escrita na M p.8 e referida na M p.7, manda considerar cada titular cadastrado da conta conjunta, e o mobile PF segue o internet pela nota 7, M p.9; o teto do CRM é regra do catálogo) |
| `c02-sem-movimento` | gera | sem movimento e fora de conglomerado: só o cabeçalho, com 00000000, em seis arquivos (notas 1 das p.6, 8, 9, 11, 20) |
| `c04-trimestre-trocado` | recusa: dados de outro trimestre | conferidoEm diferente do trimestre da geração, com declarado (M p.26, item 11) |
| `c05-trimestre-trocado-tudo-vazio` | recusa: dados de outro trimestre | o mesmo, com todos os declarados vazios |
| `c06-canal01-acesso01` | recusa: `operacao-acesso-04-fora-do-atm` | acesso ATM 01 fora do canal 06, no lido (M p.19) |
| `c07-canal06-acesso04` | recusa: `operacao-acesso-do-atm` | acesso 04 no canal 06, no lido (M p.19) |
| `c08-declarada-canal01-acesso01` | recusa: `declarada-acesso-04-fora-do-atm` | acesso 01 fora do canal 06, no declarado |
| `c09-declarada-canal06-acesso04` | recusa: `declarada-acesso-do-atm` | acesso 04 no canal 06, no declarado |
| `c10-produto07-com-valor` | recusa: produto 07 com valor | produto 07 só com quantidade e valor zero (M p.18) |
| `c11-quantidade-13-digitos` | recusa: `RPT-0138` em `quantidade`, linha 1, 13 caracteres | quantidade de 13 dígitos; o campo tem 12 (M p.15) |
| `c12-valor-16-digitos` | recusa: `RPT-0138` em `valor`, linha 1, 17 caracteres | valor acima de 15 posições (M p.15); a recusa traz também a cláusula do padrão `requires the whole value to match "^[0-9]{1,13}\\.[0-9]{2}$"`, que o cenário fixa, de modo que uma recusa de regra no mesmo campo não o satisfaz |
| `c13-soma-passa-do-campo` | recusa: a soma passa do campo | cada linha cabe, a soma do lido com o declarado não (M p.15) |
| `c03-referencia-como-publicada` | 2027-03 | 12345678 | NÃO | 3 (4 erros esperados) |
| `c14-soma-no-limite` | gera | a soma do lido com o declarado no limite do TRANSOPA, do OPEINTRA e do USUREMOT; ESTATCRT e ESTATATM, uma linha só no limite da largura (M p.7-8, p.10, p.12, p.15, p.20). Um dígito a mais tem prova em operacoes.quantidade (c11), operacoes.valor (c12), cartoes.quantidade (c60), intrabancariasDeclaradas.quantidade (c61) e intrabancariasDeclaradas.valor (c62), cada um numa linha só; a soma que passa da largura tem prova só na soma do valor do TRANSOPA (c13). Sem prova de um dígito a mais, por conjunto de entrada: operacoesDeclaradas (quantidade e valor), intrabancarias (quantidade e valor), usuarios e usuariosDeclarados (quantidade e cotitulares), cartoes.quantidadeCartoes, cartoes.valor e caixasEletronicos.quantidade; sem prova de soma que passa da largura: a quantidade do TRANSOPA, a quantidade e o valor do OPEINTRA e o USUREMOT |
| `c15-devolucao-maior-que-a-tarifa` | recusa: `RPT-0138` em `valor` de `intrabancarias` | 09 negativa: o campo não tem sinal (FAQ 6.5.6, M p.34; M p.20); a saída declara a 09 e tira do lido a 09 que o mapeamento lê |
| `c16-centavo-fracionado` | gera | 1,005 dá 1,01 e 2,675 dá 2,68 (aritmética decimal; campo com duas casas, M p.15) |
| `c17-cartao-saque-bandeira-01` | recusa: `cartoes-saque-bandeira-00` | função S só com bandeira 00 (M p.10) |
| `c18-cartao-emoney-bandeira-00` | recusa: `cartoes-emoney-tem-bandeira` | função E nunca com 00 (M p.10-11) |
| `c19-cartao-repetido` | recusa: `cartoes-uma-linha-por-bandeira` | chave repetida (M p.26, item 7) |
| `c20-contatos-sem-t2` | recusa: `contatos-tem-tecnico-2` | falta T2 (M p.23, Obs.) |
| `c20b-contatos-sem-d` | recusa: `contatos-tem-diretor` | falta D |
| `c20c-contatos-sem-t1` | recusa: `contatos-tem-tecnico-1` | falta T1 |
| `c20d-contatos-sem-i` | recusa: `contatos-tem-institucional` | falta I |
| `c21-contatos-dois-d` | recusa: `contatos-linha-unica` | duas linhas D |
| `c22-linha-i-com-nome` | recusa: linha I com nome | I só com o e-mail (M p.23, nota 2) |
| `c22b-linha-i-com-cargo` | recusa: linha I com cargo | I só com o e-mail, cada campo por si (M p.23, nota 2) |
| `c22c-linha-i-com-telefone` | recusa: linha I com telefone | I só com o e-mail, cada campo por si (M p.23, nota 2) |
| `c23-d-com-cargo` | recusa: cargo na linha D | o arquivo escreve Diretor de SPB (M p.23) |
| `c24-d-sem-telefone` | recusa: D sem telefone | D, T1 e T2 com nome e telefone |
| `c24c-t1-sem-nome` | recusa: T1 sem nome | D, T1 e T2 com nome e telefone, cada um por si (M p.23) |
| `c24b-t1-sem-cargo` | recusa: T1 sem cargo | T1 e T2 com cargo |
| `c25-email-maiusculo` | recusa: `RPT-0138` em `email` | e-mail em minúsculas (M p.23) |
| `c26-email-51` | recusa: `RPT-0138` em `email`, 51 | e-mail acima de 50 recusa, com o nome do campo |
| `c27-telefone-51` | recusa: `RPT-0138` em `telefone`, 51 | telefone acima de 50 recusa, com o nome do campo |
| `c28-nome-e-cargo-cortados` | gera | nome e cargo cortados em 50 caracteres, com letra acentuada antes do corte (M p.23) |
| `c29-conglomerado-sem-lider` | recusa: líder fora de participantes | a líder vai na primeira linha (M p.6; M p.25, item 4) |
| `c30-participante-repetido` | recusa: `participantes-ispb-unico` | cada instituição uma vez: regra do contrato; o BCB critica chave repetida (M p.26, item 7) |
| `c31-nome-com-travessao` | recusa: `RPT-0138` em `nome` de `contatos` | o contrato recusa o travessão (U+2014) no próprio campo, antes da geração, e diz a posição do caractere; nenhum campo de texto do documento chega ao codificador ISO-8859-1 com caractere fora do Latin-1 (M p.25, item 2) |
| `c32-declarada-repetida` | recusa: `RPT-0138` nos campos `canal, produto, acessoAtm` | chave repetida no declarado (M p.26, item 7) |
| `c32b-intrabancaria-declarada-repetida` | recusa: `RPT-0138` no campo `operacao` | operação repetida no declarado |
| `c33-home-pj` | recusa: `usuarios-declarados-home-so-pf` | home banking só PF (M p.8; p.9, nota 5) |
| `c33b-usuarios-declarados-repetidos` | recusa: `usuarios-uma-linha-por-canal` | uma linha por canal remoto e pessoa |
| `c33c-home-pj-lido` | recusa: `usuarios-home-so-pf` | home de PJ no lido |
| `c33d-office-pf` | recusa: `usuarios-declarados-office-so-pj` | office banking só PJ (M p.8; p.9, nota 6) |
| `c33e-office-pf-lido` | recusa: `usuarios-office-so-pj` | office de PF no lido |
| `c34-cnpj-alfanumerico-sem-ispb` | gera | sem ISPB, o cabeçalho leva os 8 primeiros caracteres do CNPJ alfanumérico (M p.6); a líder pela raiz; o código do participante é ISPB no manual, e os 8 caracteres do CNPJ ali são decisão do catálogo |
| `c35-usuario-zero-declarado` | gera | canal com zero uso escreve o registro, com zeros (M p.8, nota 1) |
| `c36-retificacao-2t2026` | gera | retificação do 2T2026 (20262, 202606; `conferidoEm` é a data-base, não o trimestre da geração), gerada em 15/04/2027 com uma linha lida no canal 99: a tabela com o 99 vale desde 01/04/2027 (M p.17), então o template aceita o 99 em qualquer trimestre a partir dessa data de geração (a recusa do 99 antes dela, com a nota 1 da M p.16, o c52 prova só para uma linha declarada em operacoesDeclaradas; uma linha lida em operacoes no 99 antes de 01/04/2027 não tem cenário); o manual não diz se a tabela segue a data de geração ou a data-base (VCRD0029, M p.27, escolhe o leiaute pela data-base), e o conferidor independente avisa o 99 com data-base até 2026-12; usá-lo no 2T2026 é leitura nossa; o Banco Central sobrescreve o trimestre já aceito (M p.26, item 11 e seção 4.1) |
| `c37-canal-vazio-numa-linha` | recusa: `RPT-0138` em `canal`, linha 2 | canal obrigatório (M p.14) |
| `c38-canal-desconhecido` | recusa: `RPT-0138` em `canal`, linha 1, com os códigos aceitos | canal fora da tabela (M p.17) |
| `c39-cnpj-de-outra-instituicao` | recusa: `RPT-0196` | as linhas de outra instituição: regra do motor (conferência do declarante), não do manual |
| `c40-conglomerado` | gera | conglomerado de três, líder no meio das linhas e na primeira linha do arquivo; mobile PF 16 + 11 + 4 cotitulares = 31, teto 4 do CRM (regra do catálogo) (M p.6) |
| `c41-tabela-do-cliente` | 2027-03 | 12345678 | NÃO | 3 |
| `c42-todas-as-chaves` | gera | as 110 chaves de TRANSOPA (95 lidas, 55 declaradas, cabeçalho 110; zero no produto 07 é regra (M p.18), o zero do 05 é escolha do cenário) e as 1.944 de ESTATATM (M p.11-19); o arquivo é do 1T2027 e usa a tabela de canais com vigência a partir de 01/04/2027 (M p.17), leitura nossa |
| `c43-texto-com-cara-de-numero` | gera | texto com cara de número sai como foi escrito (M p.6, p.23) |
| `c45-rotativo-declarado` | gera | o rotativo declarado: OPEINTRA 10 com 24 e 3.860,00, o par impresso do manual, declarado como está escrito (M p.36); a tabela do exemplo impresso (M p.36) soma 25 e 3.860,00, o 24 impresso não tem conciliação única, e o motor não o calcula: passa adiante o declarado |
| `c46-banco-completo` | gera | cartões por bandeira e caixas de cada função, só declarados (M p.9-13) |
| `c46b-caixa-repetido` | recusa: `caixas-uma-linha-por-chave` | chave repetida no ESTATATM |
| `c47-cotitulares-dentro-do-teto` | gera | cotitulares declarados até o teto do CRM entram no campo: internet PF 4, mobile PF 2 (a nota 2, com o texto na M p.8, manda contar cada titular de conta conjunta no Internet Banking PF; o mobile PF segue o mesmo critério pela nota 7, M p.9; o teto do CRM é regra do catálogo) |
| `c48-cotitulares-acima-do-teto` | recusa: teto de cotitulares, mobile PF | declarado acima do teto; a mensagem nomeia a chave e os dois campos |
| `c48b-teto-zero-sem-coluna` | recusa: teto de cotitulares, mobile PF | linha lida sem a coluna cotitulares: teto 0 |
| `c48c-teto-zero-sem-linha` | recusa: teto de cotitulares, home PF | chave sem linha lida: teto 0 |
| `c48d-teto-internet-pf` | recusa: teto de cotitulares, internet PF | declarado acima do teto: o texto nomeia a chave internet PF |
| `c48e-teto-internet-pj` | recusa: cotitulares na chave internet PJ | cotitulares declarados na chave internet PJ, dentro dos 2 que o CRM conta (a recusa vem da regra PJ, não do teto): conta PJ conta uma vez (M p.8, nota 3), cotitulares fica em zero e em quantidade vai só a conta que a base não mostra; o texto nomeia a chave |
| `c48f-teto-office-pj` | recusa: cotitulares na chave office PJ | cotitulares declarados na chave office PJ, dentro dos 2 que o CRM conta (a recusa vem da regra PJ, não do teto): conta PJ conta uma vez (M p.8, nota 3), cotitulares fica em zero e em quantidade vai só a conta que a base não mostra; o texto nomeia a chave |
| `c48g-teto-mobile-pj` | recusa: cotitulares na chave mobile PJ | cotitulares declarados na chave mobile PJ, dentro dos 2 que o CRM conta (a recusa vem da regra PJ, não do teto): conta PJ conta uma vez (M p.8, nota 3; mobile também M p.9, nota 7), cotitulares fica em zero e em quantidade vai só a conta que a base não mostra; o texto nomeia a chave |
| `c49-variante-de-tabela` | gera | variante de tabela: tudo declarado, cotitulares em quantidade, coluna vazia |
| `c50-variante-com-cotitulares` | recusa: teto de cotitulares, mobile PF | variante com um valor em cotitulares: teto 0 |
| `c51-ispb-diferente-da-raiz` | gera | ISPB diferente da raiz do CNPJ: o manual aceita o ISPB ou a raiz do CNPJ no cabeçalho (M p.6) e o catálogo leva o ISPB; a líder do CONGLOME, na primeira linha (M p.6), é a de mesmo ISPB do cabeçalho (M p.25, item 4) |
| `c52-canal-99-antes-de-abril` | recusa: canal 99 até 31/03/2027 | geração em 31/03/2027 com um declarado no canal 99: até essa data vale a tabela da M p.16, sem o 99 (a da M p.17 vale a partir de 01/04/2027); o manual não diz se a tabela segue a data de geração ou a data-base, e que a data de geração a escolha é leitura nossa; o VCRD0029 (M p.27) escolhe o leiaute pela data-base, então um 99 numa data-base até 2026-12 pode ser rejeitado; para esta geração, antes de 01/04/2027, o conferidor independente dá erro, não aviso (`tem canal 99 num arquivo gerado antes de 01/04/2027; até 31/03/2027 vale a tabela de canal da M p.16, sem o 99; use o 05 (nota 1)`), e o aviso do VCRD0029 é só da geração desde 01/04/2027, como no c36 |
| `c53-canal-99-no-primeiro-dia` | gera | geração em 01/04/2027 com um declarado no canal 99: o TRANSOPA leva o 99 (M p.17); a data de geração um dia depois do fim do trimestre passa |
| `c54-conglomerado-so-declarante` | recusa: só a própria instituição em participantes | participantes só com o ISPB do cabeçalho: a M p.6, nota 1, pede só o cabeçalho fora de conglomerado, e a nota 2 pede todas as instituições autorizadas; instituição sozinha não é conglomerado para este arquivo (leitura nossa) |
| `c55-geracao-no-fim-do-trimestre` | recusa: geração antes de fechar o trimestre | geração em 31/03/2027 do 1T2027, o último dia do trimestre: a data de geração vem depois do fim do trimestre (leitura nossa; VCRD5001, M p.27, só diz que a data é o dia do envio) |
| `c56-email-duas-arrobas` | recusa: `RPT-0138` em `email`, linha 2, 32 caracteres | e-mail com dois arrobas numa linha de contato: o campo leva o endereço corporativo em minúsculas (M p.23) |
| `c57-nome-com-espaco-sem-quebra-e-email-50` | gera | nome com espaço sem quebra (U+00A0), que vira o byte 0xA0 no ISO-8859-1 (M p.5), e e-mail de exatamente 50 caracteres no campo de 50 posições (M p.23) |
| `c58-cartao-funcao-fora-do-dominio` | recusa: `RPT-0138` em `funcao` de `cartoes` | função D, fora das duas funções do manual, S e E (M p.10); a recusa nomeia a linha 1 e traz a cláusula do domínio `allows only "S", "E"`, e o cenário fixa as duas |
| `c59-cartao-bandeira-05` | recusa: `RPT-0138` em `bandeira` de `cartoes` | bandeira 05 na função E, fora da tabela de bandeiras: 00 a 04 e 99 (M p.10-11); a recusa nomeia a linha 1 e traz a cláusula do domínio `allows only "00", "01", "02", "03", "04", "99"`, e o cenário fixa as duas |
| `c60-cartao-quantidade-13-digitos` | recusa: `RPT-0138` em `quantidade` de `cartoes`, linha 1, 13 caracteres | quantidade de transações de cartão com 13 dígitos: o campo tem 12 posições (M p.10) |
| `c61-intrabancaria-quantidade-13-digitos` | recusa: `RPT-0138` em `quantidade` de `intrabancariasDeclaradas`, linha 1, 13 caracteres | quantidade declarada com 13 dígitos: o campo tem 12 posições (M p.20) |
| `c62-intrabancaria-valor-16-digitos` | recusa: `RPT-0138` em `valor` de `intrabancariasDeclaradas`, linha 1, 17 caracteres | valor declarado com 14 inteiros e 2 decimais (16 dígitos): um dígito além dos 13 inteiros do contrato; o campo tem 15 posições, com duas casas decimais (M p.20); a recusa traz também a cláusula do padrão `requires the whole value to match "^[0-9]{1,13}\\.[0-9]{2}$"`, que o cenário fixa, de modo que uma recusa de regra no mesmo campo não o satisfaz |
| `c03-referencia-como-publicada` | gera, com lacunas | o mapeamento de referência exatamente como o catálogo o publica (sem edição), sobre um 1T2027 pequeno: uma transferência de 03 (2 transações, 1.500,25) e um boleto intrabancário de 02 (3 transações, 300,00). Os oito arquivos saem com as lacunas abertas como o template as escreve: o cabeçalho leva a raiz do CNPJ porque o ISPB está em aberto (M p.14); canal e acesso ao ATM do TRANSOPA em branco (M p.14); os outros cinco arquivos saem só com o cabeçalho, e o USUREMOT é só cabeçalho porque nenhum usuário é lido, não por causa do canal. Prova só como o template escreve as lacunas abertas. **Não** prova que a referência sozinha gera: o mapeamento publicado recusa (`RPT-0285`, em `contas_ativas`, tipo de conta não listado) todo trimestre em que uma conta de cliente é lida; c03 não tem consulta de uso, e o harness não mostra a recusa porque entrega as linhas já depois do cálculo da leitura. **Não** prova que ele não se aprova: o harness não tem etapa de aprovação. Essa recusa (`RPT-0156`) está em `approve-regulatory-report.go:341` do Reporter e é provada em `regulatory-generation_test.go:510` (`TestApproveRegulatoryGeneration_ApprovesEachDraftOnItsOwn`, linha 552) e em `comparison-gaps_test.go:80`, no pacote `components/reporter/internal/manager/services`. O harness não aplica o filtro de trimestre às linhas de consulta |
| `c41-tabela-do-cliente` | gera, com lacunas | a variante de tabela do mapeamento de referência, aplicada por `binding-edits.json` (as edições de texto dão exatamente o que o gerador do catálogo monta para o bloco `variante-tabela`): `operacoes`, `intrabancarias` e `usuarios` ficam vazios, com `emptyReason`, e os três conjuntos declarados leem cada um a sua tabela do cliente (`cadoc6209_operacoes`, `cadoc6209_intrabancarias` e `cadoc6209_usuarios`, na fonte `base_do_cliente`). Os valores do 1T2027 vêm só delas: TRANSOPA com duas linhas (canal 01, produto 09, acesso 04, 40 e 812,30; canal 06, produto 05, acesso 02, 120 e zero), OPEINTRA com duas (operação 09, 15 e 37,50; operação 10, 7 e 1.250,75) e USUREMOT com internet PF 4, mobile PF 35, mobile PJ 6 e office PJ 3 (M p.8, p.14, p.20); sem a coluna `cotitulares`. Uma quinta edição, só deste cenário, escreve os quatro contatos à mão (M p.23), para o arquivo passar no conferidor da Lerian; ISPB, `conferidoEm`, cartões, caixas e participantes ficam abertos, como no c03. O harness não aplica o filtro `trimestre`: as linhas de `queries/` são as que a leitura devolveria depois dele. Não prova o filtro, o escopo da tabela nem a entrega do conjunto de arquivo |
| `c44-tabela-sem-o-trimestre` | recusa: `RPT-0195` em `operacoesDeclaradas` | a mesma variante de tabela, com a leitura de `operacoesDeclaradas` sem nenhuma linha (a tabela não tem o trimestre da geração): o conjunto declara `emptyOnlyWhenDeclared`, e a variante só declara vazios os três conjuntos lidos, então a geração recusa em vez de gravar um arquivo só com o cabeçalho. O cenário fixa o código, o conjunto, a consulta com zero linhas e a saída `emptyReason`. Como o harness não aplica o filtro, "sem o trimestre" é a consulta sem linha: o formato `AAAA-MM` do filtro se prova na pré-visualização de staging |
| `c49b-tabela-linha-somada` | gera | a variante de tabela de c41 com uma linha à mão de cada tipo que a instituição declara fora do razão, e a linha da empresa b somada, pelo cliente, na mesma chave de uma linha da empresa a. TRANSOPA: consultas de saldo (produto 05) e outras operações não financeiras (07), as duas com valor zero, o saque do canal 06 nos acessos 01, 02 e 03 (uma linha por acesso) e o Pix do canal 01 (40 e 812,30 da empresa a mais 25 e 100,20 da empresa b: 65 e 912,50, numa linha). OPEINTRA: o rotativo (10, 7 e 1.250,75) e os juros fora do razão (09, 15 e 37,50 mais 4 e 12,25 da empresa b: 19 e 49,75). USUREMOT: home PF 12, office PJ 3 e internet PF com quem só consultou (4 mais 2 da empresa b: 6), sem a coluna `cotitulares`. O gabarito sai campo a campo das posições do manual (M p.7-8, p.14-15 e p.20). A forma com `bindings` acrescenta ao c49 e ao c50 o carregamento real do mapeamento: `binding.Build` planeja a variante como a gravação o faz. A soma das duas empresas é do cliente; o motor lê a linha pronta. Não prova o filtro `trimestre`, que o harness nunca aplica |
| `c49c-tabela-linhas-separadas` | recusa: `RPT-0138` em `operacoesDeclaradas`, linha 2 | a mesma tabela, com a linha da empresa b separada da linha da empresa a na chave canal 01, produto 09, acesso 04: a recusa nomeia a chave `canal, produto, acessoAtm`, o conjunto, a linha 2 como a repetida e a regra `declarada-uma-linha-por-chave`, e o cenário fixa as quatro partes. Só o TRANSOPA repete a chave, porque a recusa mostra só a primeira regra que falha; o OPEINTRA e o USUREMOT repetidos têm prova em c32b e c33b, com as linhas direto nos conjuntos. A forma com `bindings` acrescenta a repetição que vem da leitura da tabela, depois do carregamento real do mapeamento. Sem mutante: o contrato barra a chave repetida duas vezes (a regra `declarada-uma-linha-por-chave` e o grão do conjunto), então tirar a regra ainda recusa com o grão, e o conjunto lido não soma a chave que a mesma fonte repete; declarar o conjunto vazio deixa as linhas da tabela sem leitura, e o harness recusa linhas de uma consulta que nenhum conjunto lê. Uma recusa de conjunto declarado sem linha e sem `emptyReason` já tem prova em c44 |
| `c40b-conglomerado-ligado` | gera | o conglomerado de duas organizações somado pelo mapeamento de referência (`also`), a forma ligada do `c40-conglomerado`: `binding-edits.json` aplica a cópia da empresa B que o gerador do catálogo monta para o bloco `conglomerado` (46 consultas com o sufixo `_b` e o `also` de `operacoes` e de `usuarios`) e fecha o que o cliente fecha (canal 01, acesso 04, canal remoto mobile, ISPB da líder 11223344, o tipo de conta `deposit` como cliente, participantes, contatos e o OPEINTRA declarado da empresa B). Cada consulta traz as linhas da organização dela em `queries/cadoc-6209/`, a da cópia com o sufixo `_b`. A líder vem em segundo em `participantes` e sai na primeira linha do CONGLOME, com o ISPB dela no cabeçalho (M p.6; M p.25, item 4). TRANSOPA: 01/03/04 soma as duas empresas (2 + 5 = 7 e 1.500,25 + 2.000,50 = 3.500,75) e 01/04/04 é só da empresa B (4 e 800,00) (M p.14). USUREMOT: mobile PF 3 + 2 = 5 e mobile PJ 1 + 2 = 3 (M p.8). OPEINTRA: 02 com 3 lidos mais 2 declarados da empresa B, 5 e 420,40, e 10 só declarada (M p.20): o `also` não leva o OPEINTRA, que a instituição declara. **Não** prova o filtro `organization_id` de cada leitura nem o `trimestre`, que o harness não aplica (as linhas são as que a leitura devolveria), nem o teto de cotitulares do CRM. Como todo cenário com `bindings`, precisa do mapeamento de referência da mesma versão do catálogo; o teste das linhas o deixa de fora, sem linha SKIP |

Os mutantes:

| Mutante | Cenário | O que troca | Onde o gabarito pega |
|---|---|---|---|
| `cargo do diretor` | `c01-trimestre-cheio` | `template.tpl`: o cargo da linha D, `Diretor de SPB` vira `Diretor SPB` | CONTATOS, linha 2, coluna 65 |
| `trimestre calculado errado` | `c01-trimestre-cheio` | `template.tpl`: o trimestre do registro, mês dividido por 3 vira o mês | CONGLOME, linha 2, coluna 5 |
| `produto só declarado some` | `c01-trimestre-cheio` | `template.tpl`: tira o laço das chaves só declaradas do TRANSOPA | TRANSOPA, linha 8, coluna 39 |
| `acesso 04` | `c06-canal01-acesso01` | `contract.yaml`: a regra do acesso 04 fora do caixa eletrônico deixa passar o canal 01 | gera (`accepted`) |
| `produto 07` | `c10-produto07-com-valor` | `template.tpl`: tira a recusa do produto 07 com valor | gera (`accepted`) |
| `e-mail de 51` | `c26-email-51` | `contract.yaml`: a alternativa do padrão de `email` com 31 caracteres antes do arroba (a do e-mail do cenário) passa a aceitar 51 caracteres no total | gera (`accepted`) |
| `conglomerado sem líder` | `c29-conglomerado-sem-lider` | `template.tpl`: tira a recusa da líder fora de `participantes` | gera (`accepted`) |
| `soma usuarios.cotitulares ao campo` | `c47-cotitulares-dentro-do-teto` | `template.tpl`: soma o teto do CRM ao campo do USUREMOT | USUREMOT, linha 2, coluna 14 |
| `tira a conferência do teto` | `c48-cotitulares-acima-do-teto` | `template.tpl`: tira a conferência do teto dos cotitulares | gera (`accepted`) |
| `canal fechado em 01` | `c03-referencia-como-publicada` | `binding-edits.json` (o mapeamento como as edições o deixam): o canal da operação, lacuna do mapeamento publicado, vira a constante 01 | TRANSOPA, linha 2, coluna 6 |
| `acesso ao ATM fechado em 04` | `c03-referencia-como-publicada` | o mesmo arquivo: o acesso ao ATM, lacuna aberta, vira a constante 04 | TRANSOPA, linha 2, coluna 10 |
| `ISPB fechado em 87654321` | `c03-referencia-como-publicada` | o mesmo arquivo: o ISPB da instituição, lacuna aberta, vira a constante 87654321 | CONGLOME, linha 1, coluna 17 |
| `produto lido da coluna do acesso ao ATM` | `c41-tabela-do-cliente` | `binding-edits.json`: em `operacoesDeclaradas`, `produto` passa a ler a coluna `acessoAtm` da tabela do cliente | TRANSOPA, linha 2, coluna 9 |
| `quantidade de usuarios fixa em 1` | `c41-tabela-do-cliente` | o mesmo arquivo: em `usuariosDeclarados`, `quantidade` vira a constante 1 em vez de ler a coluna da tabela | USUREMOT, linha 2, coluna 14 |
| `operacoesDeclaradas declarado vazio, com motivo` | `c44-tabela-sem-o-trimestre` | o mesmo arquivo: `operacoesDeclaradas` deixa de ler a tabela e declara `emptyReason`, e a recusa some | gera (`accepted`) |
| `usuarios declarados fora da soma do arquivo` | `c49b-tabela-linha-somada` | `template.tpl`: o campo do USUREMOT deixa de somar a quantidade declarada (`q+d+dc` vira `q+dc`) | USUREMOT, linha 2, coluna 14 |
| `quantidade da linha declarada só no TRANSOPA fixa em 1` | `c49b-tabela-linha-somada` | `template.tpl`: a linha só declarada do TRANSOPA escreve a quantidade 1 em vez da da tabela | TRANSOPA, linha 2, coluna 22 |
| `TRANSOPA sem a fonte adicional da empresa B` | `c40b-conglomerado-ligado` | `binding-edits.json` (o mapeamento como as edições o deixam): o `also` de `operacoes` sai, e a empresa B não soma no TRANSOPA | TRANSOPA, linha 1, coluna 32 |
| `USUREMOT com o canal remoto da empresa B diferente do da líder` | `c40b-conglomerado-ligado` | o mesmo arquivo: o `also` de `usuarios` escreve o canal remoto `internet` em vez de `mobile`, e as chaves não somam | USUREMOT, linha 2, coluna 14 |
| `canal da empresa B diferente do da líder` | `c40b-conglomerado-ligado` | o mesmo arquivo: o `also` de `operacoes` escreve o canal 03 em vez de 01, e a chave 01/03/04 não soma | TRANSOPA, linha 1, coluna 32 |
| `OPEINTRA sem as operações declaradas da empresa B` | `c40b-conglomerado-ligado` | o mesmo arquivo: `intrabancariasDeclaradas` declara `emptyReason` em vez das duas linhas da empresa B | OPEINTRA, linha 1, coluna 32 |

O `c03-referencia-como-publicada` é o primeiro cenário com `bindings` desta família (o `scenario.json` nomeia
`binding.example.yaml` do documento e um `binding-edits.json` vazio, e as linhas de cada consulta ficam em
`queries/cadoc-6209/<consulta>.json`). O `c41-tabela-do-cliente`, o `c44-tabela-sem-o-trimestre`, o `c49b-tabela-linha-somada` e o `c49c-tabela-linhas-separadas` também têm `bindings`:
o `binding-edits.json` deles traz a variante de tabela como edições de texto sobre o mapeamento publicado (a variante de tabela pelo mapeamento, com `emptyReason` nos conjuntos lidos e as linhas da tabela em `queries/cadoc-6209/<consulta>.json`; o `c49-variante-de-tabela` e o `c50-variante-com-cotitulares` dão as linhas declaradas direto aos conjuntos). Um cenário com `bindings` precisa do mapeamento de referência da mesma versão
do catálogo: com outro `binding.example.yaml` as consultas e as lacunas mudam. O teste das linhas
(`TestCatalogHomologation`) não o gera e o deixa de fora, sem linha SKIP nem FAIL; ele roda em `TestCatalogHomologationBinding`.

### Rodar o harness

O teste fica no Reporter, em `pkg/reporter/binding`, e lê
`tools/homologation/*/*/scenario.json` a partir da raiz do catálogo em
`REGULATORY_CATALOG_HOMOLOGATION_DIR`. Não precisa de Midaz, de banco nem de fila:

    cd <checkout do Reporter>
    REGULATORY_CATALOG_HOMOLOGATION_DIR=<raiz do catálogo> \
      go test ./pkg/reporter/binding -run 'TestCatalogHomologation' -count=1 -v

Cada cenário é um subteste `TestCatalogHomologation/cadoc6209-c/<cenario>`. Cada mutante é
um subteste `TestCatalogHomologation_MutantsDie/cadoc6209-c/<cenario>/<mutante>`, com os
espaços do nome trocados por `_`. Um cenário com `bindings` roda em
`TestCatalogHomologationBinding`.

### Rodar o conferidor sobre um gabarito

O conferidor (`tools/bcb6209_conferencia.py`) lê só os oito arquivos de um zip e só
conhece o manual do BCB: ele não usa o contrato nem o motor. Por isso ele confere o
gabarito por outro caminho.

A CI do catálogo roda o conferidor sobre todo gabarito do 6209 (`tools/test_bcb6209_gabaritos.py`): os
cenários da família C com `expected/` e as gerações dos livros do ledger. Para rodar à mão sobre um só
gabarito, monte o zip na pasta do gabarito e rode da raiz do catálogo:

    cd tools/homologation/cadoc6209-c/<cenario>/expected/cadoc-6209
    python3 -c 'import sys,zipfile; z=zipfile.ZipFile(sys.argv[1],"w",zipfile.ZIP_DEFLATED); [z.write(n) for n in sys.argv[2:]]; z.close()' /tmp/<cenario>.zip CONGLOME.TXT USUREMOT.TXT ESTATCRT.TXT ESTATATM.TXT TRANSOPA.TXT OPEINTRA.TXT CONTATOS.TXT DATABASE.TXT
    cd -
    python3 tools/bcb6209_conferencia.py /tmp/<cenario>.zip --trimestre 2027-03 --identificador 12345678 --lider NÃO

Saída 0: sem erro. Saída 1: com erro. Saída 2: o conferidor não leu o zip, ou a chamada está errada (argumento ausente ou inválido), ou a pasta de `--esperado` não existe ou lhe falta um dos oito TXT. Todo gabarito
desta família dá `0 erro(s)`, com uma exceção: o `c03-referencia-como-publicada` dá `4 erro(s)`, os das lacunas abertas que ele prova (canal e acesso do TRANSOPA fora da tabela, a regra do acesso ATM 01 a 03 só no canal 06, e CONTATOS sem diretor, técnicos e e-mail). Os avisos são esperados: o zip montado aqui não se chama
BACEN.ZIP, a data de geração do cabeçalho (15/04/2027, ou 01/04/2027 no c53) não é a de hoje, e o TRANSOPA ou o
USUREMOT sem registro dá um aviso. Há ainda avisos de um cenário só, como o acesso ATM 02 ou 03
do TRANSOPA sem terminal de compartilhamento no ESTATATM, o cargo com palavra em minúscula e o
identificador do cabeçalho com letras num conglomerado. A coluna Avisos conta o que a chamada
acima imprime, com o zip nomeado `<cenario>.zip`.

Uma geração de livro do ledger (`tools/homologation/cadoc6209-ledger/<livro>/expected/<trimestre>/`) dá só as lacunas abertas da referência: o erro de CONTATOS em todo livro, e os erros de canal, acesso e regra do acesso ATM só nos registros do TRANSOPA com canal e acesso em branco, nos livros que não preenchem o canal. Nos livros que preenchem o canal (os que usam o bloco `canal-coluna`, hoje o `canal-atm` e o `ted-devolucao`) só vale o erro de CONTATOS, e qualquer erro de canal, acesso ou ATM é defeito.

| Cenário | `--trimestre` | `--identificador` | `--lider` | Avisos |
|---|---|---|---|---|
| `c01-trimestre-cheio` | 2027-03 | 12345678 | SIM | 3 |
| `c02-sem-movimento` | 2027-03 | 12345678 | NÃO | 4 |
| `c14-soma-no-limite` | 2027-03 | 12345678 | NÃO | 2 |
| `c16-centavo-fracionado` | 2027-03 | 12345678 | NÃO | 3 |
| `c28-nome-e-cargo-cortados` | 2027-03 | 12345678 | NÃO | 5 |
| `c34-cnpj-alfanumerico-sem-ispb` | 2027-03 | 12ABC345 | SIM | 4 |
| `c35-usuario-zero-declarado` | 2027-03 | 12345678 | NÃO | 3 |
| `c36-retificacao-2t2026` | 2026-06 | 12345678 | NÃO | 4 |
| `c40-conglomerado` | 2027-03 | 12345678 | SIM | 2 |
| `c40b-conglomerado-ligado` | 2027-03 | 11223344 | SIM | 2 |
| `c42-todas-as-chaves` | 2027-03 | 12345678 | NÃO | 3 |
| `c43-texto-com-cara-de-numero` | 2027-03 | 12345678 | SIM | 4 |
| `c45-rotativo-declarado` | 2027-03 | 12345678 | NÃO | 4 |
| `c46-banco-completo` | 2027-03 | 12345678 | NÃO | 4 |
| `c47-cotitulares-dentro-do-teto` | 2027-03 | 12345678 | NÃO | 3 |
| `c49-variante-de-tabela` | 2026-06 | 12345678 | NÃO | 2 |
| `c49b-tabela-linha-somada` | 2027-03 | 12345678 | NÃO | 3 |
| `c51-ispb-diferente-da-raiz` | 2027-03 | 87654321 | SIM | 4 |
| `c53-canal-99-no-primeiro-dia` | 2027-03 | 12345678 | NÃO | 3 |
| `c57-nome-com-espaco-sem-quebra-e-email-50` | 2027-03 | 12345678 | NÃO | 4 |

## O que esta ferramenta já encontrou

- **Contrato sem `filing.eventId` não casa o retorno da Receita.** Os contratos 1.0.0
  da e-Financeira não declaram `filing.eventId`: o Reporter casa só o valor sorteado
  cru, e o retorno da Receita escreve `ID` + valor. Importar por JSON ou CSV com o
  valor cru funciona; o retorno XML só casa com o `filing.eventId` (`prefix: ID`).
- **Uma cópia de contrato perdida trava a importação.** O Reporter lê, a cada
  importação, o contrato de TODA assinatura do tenant, ativa ou não; uma assinatura
  inativa cuja versão não está materializada (no stack local, duas da abertura 1.0.2)
  torna o documento ilegível, e todo id que não casa um relatório de outro documento
  fica `not_attempted` (falha fechado, como documentado). Até readotar ou remover a
  assinatura, nenhum resultado de abertura importa nesse tenant.

- **O Midaz não grava status na operação.** Os bindings filtravam
  `status = APPROVED`, que não casava linha nenhuma: 4010 e 4016 saíam vazios (e o
  XSD recusa um arquivo sem contas), o 4111 era recusado. O e2e do Reporter não
  via porque o seed SQL dele escreve `APPROVED` na operação à mão.
- **A reserva se anula pela rubrica, não por status.** Com rotas validadas o hold
  grava um par débito/crédito na origem e nada no destino; o commit move uma vez;
  o cancel se anula. Por isso as rotas do cenário são bidirecionais com a mesma
  rubrica em todas as ações — e só a rota bidirecional aceita estorno.
- **O 4010 não trazia as contas-mãe.** O leiaute pede "todas as contas contábeis
  às quais a entidade deve prestar informação" e o exemplo do BCB lista sintéticas
  (`1000000009`, `1100000002`) ao lado das analíticas; as instruções do 4111 pedem
  que o último dia coincida com o 4010. A conferência cruzada falhava nos três
  cenários. Corrigido: o contrato do 4010/4016 declara a hierarquia e o
  motor deriva cada conta-mãe, somando em convenção contábil (a provisão abate
  Operações de Crédito). A conferência passa nos três.
- **O período era cortado pelo mês corrido, e não pelo dia útil.** O volume de um
  sábado que fecha o mês sumia de todo 4111, o balancete fechava no fim do mês em
  vez do último dia útil, e o 4111 de sábado era gerado. Corrigido com o calendário
  de dias não úteis (`dias-nao-uteis.yaml`, curadoria da Lerian) que o contrato
  declara; o cenário D prova os três cortes.
- **O Midaz lista só o recente por padrão.** Sem `start_date`/`end_date`, a listagem
  de operações devolve vazio para lançamentos de meses atrás. A ferramenta passa o
  intervalo explícito; o Reporter lê o banco e não é afetado.
- **Fuso horário.** O Midaz guarda o instante em UTC e o dia regulatório é o dia
  civil brasileiro. Com `REPORT_TIMEZONE=UTC`, um Pix às 23:30 de sexta em Brasília
  caiu no sábado e sumiu do balancete de fevereiro (10.500 em vez de 10.505). Com
  `America/Sao_Paulo`, certo. Os cenários datam as reversões mensais em `-03:00`.
- **Anotações (NOTED).** O Midaz grava as operações de uma anotação com a rubrica
  da rota, valor ZERO e `balance_affected = false`. Não inflam saldo, mas fariam a
  rubrica aparecer como linha de 0,00. O binding de referência lê só
  `balance_affected = true` e só `asset_code = BRL` (o ledger é multiativo).
- **Mais de um ledger na organização.** A instituição é a organização: o escopo é
  só `organization_id` e todo ledger dela entra nos documentos. Um cenário que
  precisa ser lançado de novo vai para outra organização, nunca para um segundo
  ledger da mesma. O cross-ledger (cenário G) prova que a ponte zera na soma dos
  livros.
- **O XSD do 4111 aceita a raiz alfanumérica** (`[A-Za-z0-9]{8}`, XSD vigente desde
  02/01/2025): o cenário H gera o 4111 com `LR4ZAB12` e ele passa na validação.
- **Uma retificadora declarada só pelo grupo sai com o sinal trocado.** A
  natureza de cada rubrica é do elenco COSIF e é regra do contrato (a tabela
  `natureza`, aplicada pela regra `saldo-na-natureza` pelo prefixo mais longo). Os
  cenários usam só rubricas do elenco vigente: uma rubrica inventada dentro de um
  grupo existente receberia a natureza do grupo em silêncio, que é o erro que este
  achado descreve.
- **Midaz v4.6.0: o hold não aceita data.** `pending: true` com `transactionDate` é
  recusado (`0122`): o hold, como o commit, o cancel e o estorno, é gravado no dia da
  chamada.
- **Midaz v4.6.0: a tarifa de pacote só vale na v2**, que não retrodata. Pela v1, a
  rota de transação com a perna da tarifa é recusada (`0116`: a contagem de rotas não
  casa); e um crédito v1 numa conta com dívida de tarifa não a cobra. A cobrança é
  por `fee-debts/collect` (o que a ferramenta usa) ou, pelos testes do Midaz, por um
  crédito v2, e é ela que grava
  `FEE_SETTLEMENT`; estornar a transação de origem grava `FEE_REFUND`.
- **Midaz v4.6.0: o `holderId` só aparece na leitura v2 da conta.** A listagem v1
  (`GET /v1/.../accounts`) não o traz.
- **Midaz v4.6.0: fechar logo depois de lançar responde `409` (`0518`).** A conta
  ainda está persistindo o que recebeu; o `setup` espera e tenta de novo.
- **A conta criada depois do mês com movimento retrodatado nele (cenários O e P).** O
  binding da MovOpFin cortava as contas por `account.created_at` até o fim do mês, e o
  limite soma toda operação datada no semestre. Como o Midaz não retrodata a criação da
  conta, todo mês anterior ao `setup` saía sem conta nenhuma (janeiro de 2026: 0 entregas,
  10 declarados descartados), e um histórico carregado com data retroativa levava o titular
  acima do limite por uma conta que a entrega não mostrava. Corrigido no binding: a conta
  existe no mês se foi criada até o fim dele ou tem movimento datado até ali.
- **Reporter: a primeira geração de uma organização nova pode falhar por até 10 minutos.**
  A coleção `holders_<organização>` criada depois de o worker guardar o esquema do CRM no
  cache (10 minutos, em processo) não é achada: a geração termina `Failed` com
  `titulares: RPT-0069`. Sem nada mudar, passa depois do prazo (cenário P, 25/11).
  Corrigido no Reporter: o worker relê o esquema guardado quando falta a tabela que a
  leitura nomeia.
- **Reporter: a prontidão do binding diz "não achada" em colunas que o CRM tem.** O esquema
  do CRM é a união de no máximo cinco coleções `holders_*`/`aliases_*`, as primeiras pelo
  nome, e não as da organização da instituição: `addresses.primary.*` e
  `regulatory_fields.account_type` saem `found: false` embora os arquivos dos cenários O e P
  os tragam. Não bloqueia a geração. Corrigido no Reporter: a prontidão amostra o CRM da
  organização da instituição.
- **Midaz v4.6.0: um documento, um titular (cenário R).** Dois cadastros vivos com o mesmo
  CPF ou CNPJ na organização são recusados (`409 CRM-0010`, índice único em
  `search.document`): o caso "mesmo CPF em dois cadastros" não se monta pela API.
- **A conta sem titular criada depois do mês com movimento retrodatado nele (cenário S).** O
  aviso `conta-sem-titular` cortava as contas por `account.created_at` até o fim do mês e
  não nomeava a conta sem titular de um histórico carregado com data retroativa. Corrigido
  no binding com o corte das contas do titular: criada até o fim do mês ou com movimento
  datado até ali.

- **Uma versão já materializada não muda de conteúdo (cenários T e U).** O tenant local guardou a
  MovOpFin 1.0.0 com o `binding.example.yaml` de antes da correção das contas criadas depois do
  mês; com a correção no catálogo montado, toda assinatura NOVA da MovOpFin 1.0.0 é recusada
  (`400 RPT-0154`), e só as que já existiam seguem (o `--bindings` troca o binding delas). Uma
  organização nova precisa da cópia refeita ou de outra versão do documento.

- **Midaz v4.6.0: a lista de vinculados vazia é recusada.** `relatedParties: []` no
  instrumento responde `0053` (campo inesperado): a conta sem vinculados não manda a
  chave.
- **Reporter: o `parentMatch` por uma coluna que o filho guarda sob outro nome
  esvaziava o arquivo.** O pareamento procurava a coluna da consulta, e não o campo do
  filho que a lê: toda linha filha ficava sem pai, a regra de manter descartava todo
  declarado, e o arquivo saía completo e vazio. Corrigido no Reporter: o `Build` recusa
  um `parentMatch` que nenhum campo do filho lê, e o pareamento passa pelo campo (o
  validador espelha a recusa).
- **Reporter: o filtro sobre um dia guardado à meia-noite UTC.** As datas dos vinculados
  (`related_parties.start_date`/`end_date`) são dias civis gravados à meia-noite UTC; o
  corte do mês em Brasília deslocava o dia em três horas, e os vínculos que começam ou
  terminam no dia 1º caíam do lado errado do mês (cenário Q, Hugo e Ivo). Corrigido no Reporter com `civilDate` no
  filtro (o `civilDate` existia só para a saída) e, no binding, `civilDate: true` nas duas
  datas; o validador espelha a chave.
- **Reporter: um erro de SQL do binding era tratado como fonte fora do ar.** Uma consulta
  que o banco recusa (classes 42 e 22 do Postgres, como `function sum(text)`) saía como
  `RPT-0070` e era tentada de novo seis vezes. Corrigido: é defeito do binding, `RPT-0143`,
  sem nova tentativa.
- **Catálogo: contas de investimento ficam fora da MovOpFin.** O binding mapeava
  `INVESTMENT` e `OTHER_FINANCIAL_INVESTMENTS` para o subtipo 105 (conta de pagamento
  pré-paga); investimento é `tpConta` 3, fora da versão 1. Corrigido: essas contas não
  entram nas leituras nem no limite (cenário O).
- **Catálogo: soma de texto na fonte (cenário S).** O movimento da conta sem titular
  somava, na consulta empurrada ao Postgres, uma coluna `compute` constante de texto: o
  banco recusava (`sum(text)`). Corrigido no binding: a soma é feita em memória. O
  `Build` do Reporter aceitou a soma; fica como achado de validação.

- **Catálogo: a marca de uma junção por documento soma (cenário R2).** A tabela de
  (documento, documento) que a mesma titularidade usa para comparar dois documentos de uma
  linha marcava cada par com a soma de uma constante `"1"`; o mesmo documento vem de mais de
  uma conta, a soma passava de 1 e a marca deixava de casar com o `"1"` que a regra lê (a
  comparação nunca achava o mesmo titular). A marca é `only`, não `sum`.
- **Catálogo: uma coluna calculada com duas colunas por resposta tem de ter a mesma família
  (cenário R).** Uma marca que vem de uma junção com uma tabela vazia (uma organização sem
  cotitulares) não tem família, e `case` que responde essa coluna ao lado de outra de família
  conhecida é recusado na geração (`computed column ... answers ... a column of family string,
  not unknown`), só com dado: o cenário R2, que tem cotitulares, passava e o R, que não tem,
  falhava. As marcas são constantes `"1"`/`"0"` e a resposta de cada `case` é uma constante ou
  uma coluna de família sabida.

**Achados em aberto (Fase 4, para depois):**

- **Reporter: cada filho congela o binding inteiro.** Na rodada de 50 mil, cada filho
  guarda uma cópia do binding (78,9 KB): o Mongo cresce cerca de 1,43 GB por 50 mil
  filhos, sete vezes o portão da Fase 2. Proposta: congelar uma vez por geração e o
  filho referenciar pela versão e pelo checksum do binding.
- **Reporter e catálogo: piso de memória da leitura inteira dos cadastros.** A leitura
  dos 100 mil titulares põe o worker em cerca de 434 MB antes de qualquer parte
  (pico de 594 MB de 1 GiB). Proposta: estreitar `cadastros` pelas chaves da parte
  (união e estreitamento no motor) e, até lá, o chart com mais de 256Mi para o worker.
- **Reporter e catálogo: as junções com `transaction` não são podadas no leiaute
  particionado.** No Midaz v4.6.0 de banco novo, as leituras de `operation` são podadas
  por `created_at`, mas as junções do status (`j0`) e do estorno (`j1`) varrem toda
  partição de `transaction`. Proposta: casar também `created_at` na junção do status,
  depois de o time do Midaz confirmar que a transação e as operações dela nascem na mesma
  partição.
- **Reporter: o `plugin_crm` é uma fonte só por Reporter.** O CRM vem de um banco
  configurado por ambiente; um segundo Midaz (o ledger novo do leiaute particionado)
  teve de gravar o CRM no mesmo banco `crm`. Um tenant com dois bancos de CRM não se
  atende sem outra fonte.
- **Reporter: sem caminho de conserto para a cópia perdida de uma assinatura inativa.**
  O `adopt` recusa a assinatura inativa, e a importação de resultados que casa um id
  dela falha fechada até a assinatura ser removida (no stack local, removida à mão).
- **Reporter: `RPT-0154` quando o binding de referência muda sob a mesma versão.** O
  `binding.example.yaml` faz parte da cópia materializada: corrigi-lo sem subir a versão
  do documento recusa toda assinatura nova daquela versão. No stack local, o marcador da
  cópia foi apagado (com backup) a cada correção; numa release, todo conserto do binding
  sobe a versão.

## Regras

- **Tudo pela API do Midaz, nunca no banco.** O Midaz mantém relações próprias
  (saldos, cache de rotas, conta externa) que um INSERT esqueceria — e foi um seed
  SQL que escondeu o primeiro achado acima.
- **O gabarito é escrito à mão.** Mudou um lançamento, refaça a conta e o gabarito.
- **Commit, cancel e estorno não são retrodatados** pelo Midaz: os casos de
  outubro rodam na data da execução e só entram nos documentos cuja data-base vem
  depois dela (o 4016 de dezembro). No v4.6.0 também não o hold, a tarifa de pacote,
  a cobrança da dívida de tarifa e o encerramento de conta (`{runDay}`).

## CADOC 6209: teste V2 vivo (K5.1 e K5.1b)

Dois cenários, uma organização cada (`cadoc6209-v2-rotas.json` com `validateRoutes` ligado,
`cadoc6209-v2-sem-rotas.json` desligado), cinco movimentos pela API v2, datados pela chamada.
Rode sempre contra o Midaz local, nunca o sandbox. Primeiro os dois ensaios (portão: compare a saída com a tabela D3
antes de seguir); só depois os cenários reais, que lançam de forma irreversível:

    # A cópia do estado é obrigatória em setup e canal-patch v2; ensaio e real em pastas separadas.
    # 1. ensaios
    export HOMOLOGATION_STATE_COPY_DIR=~/.claude/projects/-Users-drax-Documents-vscode-reporter/cadoc6209/v2-vivo/ensaio-state
    MIDAZ_URL=http://localhost:3002 python3 tools/homologation/homologate.py setup  tools/homologation/scenario/cadoc6209-v2-ensaio-rotas.json
    MIDAZ_URL=http://localhost:3002 python3 tools/homologation/homologate.py setup  tools/homologation/scenario/cadoc6209-v2-ensaio-sem-rotas.json
    # 2. só depois de comparar os ensaios com a D3: os cenários reais
    export HOMOLOGATION_STATE_COPY_DIR=~/.claude/projects/-Users-drax-Documents-vscode-reporter/cadoc6209/v2-vivo/state
    MIDAZ_URL=http://localhost:3002 python3 tools/homologation/homologate.py setup  tools/homologation/scenario/cadoc6209-v2-rotas.json
    MIDAZ_URL=http://localhost:3002 python3 tools/homologation/homologate.py setup  tools/homologation/scenario/cadoc6209-v2-sem-rotas.json

- Cada movimento M1..M5 leva `subType` e `metadata.canal`; o estado guarda os dois, e os ids das organizações e dos ledgers. A criação F (aporte) não leva canal de propósito: produto fora é filtrado antes do caso do canal.
- O Pix de 80,00 fica retido. A confirmação tem `notBefore: 2027-01-04`: antes do dia o setup a adia e diz
  isso; rodar o mesmo `setup` de novo a partir do dia confirma, sem criar nada outra vez.
- `ledger` relê as transações pela API e imprime status e operações (tipo, lado, conta, rota; a perna de tarifa marcada).
- `canal-patch` (nunca roda dentro do setup) faz os PATCHes de `metadata.canal` e grava cada leitura em `patchTests` do estado.
- Guardas do cenário v2: `midaz` (o Midaz alvo; qualquer outro endereço, o sandbox inclusive, é recusado), `midazVersion`
  (recusa outra versão; um build de compose responde `dev` em `/version`, e então a prova é `tracer.flow` nas configurações do
  ledger, que a v4.7.0 e as seguintes têm (prova v4.7.0 ou posterior); o estado guarda uma entrada de `midazVersions` por dia (UTC) e por prova diferente (`runAt`, `reported`, `declared`, `fingerprint`) e `midazVersion` guarda a última; `--allow-midaz-version` aceita de propósito, e na v4.6.0 o estorno é achado pelo pai) e `postBy`
  (depois desse instante só a confirmação com `notBefore` é lançada; o que ficou sem terminar é nomeado).
- O aporte F não leva canal (`noCanal`: prova que o produto `fora` é filtrado antes do caso do canal); o `canal-patch` troca o
  canal de M1 por um valor fora da lista de pares (`k51-patch-teste`), para uma sobra recusar em vez de gerar saída plausível.
  O `X-TTL` é de 1 h. As listagens de transações usam janela explícita desde 2026-10-01 (`listFrom`). A organização achada pelo
  nome só é adotada com o mesmo CNPJ. A impressão do `ledger` marca cada `DIFERENÇA` contra a matriz D3 (linhas, status, rota das pernas de tarifa).
- Uma criação v2 grava o id no estado logo que o Midaz responde, antes de qualquer conferência. Entrada com id nunca
  é enviada de novo: o setup lê a transação e refaz as conferências. Entrada sem id procura no ledger uma transação com
  a mesma `metadata.homologacao` e sem pai e a adota (mais de uma: recusa).
- `HOMOLOGATION_STATE_COPY_DIR=<pasta>` copia o arquivo de estado para lá a cada gravação e mantém `index.json` com os
  ids das duas organizações e dos dois ledgers (o estado é ignorado pelo git e `git clean -fdx` o apaga). Os dois arquivos
  são gravados por arquivo temporário e `os.replace`. Num cenário v2, uma cópia que não pode ser gravada (pasta sem
  permissão, disco cheio, caminho que é um arquivo) para a execução; nos demais cenários só avisa.
- Ensaio antes do lançamento irreversível: `cadoc6209-v2-ensaio-rotas.json` e `cadoc6209-v2-ensaio-sem-rotas.json` são
  cópias com outra organização, CNPJ, ledger, prefixo e rótulo de pacote, no mesmo Midaz local. Rode, compare a saída com
  a tabela D3 (tarifa com validateRoutes desligado, estorno de transação com tarifa, `@external/BRL` com rota, ciclo
  retido/confirmado/cancelado) e só então rode os cenários reais.
- Depois de `postBy` nenhum POST novo é enviado, exceto a confirmação com `notBefore`. Uma entrada que já tem id, ou que se acha
  pela etiqueta `homologacao`, termina só com leituras (o dia dela é o dia em que o Midaz a criou; numa confirmação ou cancelamento já aplicados, o dia em que o Midaz os aplicou; e o `runDate` do estado não
  muda); uma confirmação, um cancelamento ou um estorno já aplicados no Midaz são registrados. O que precisaria de um POST novo
  (inclusive uma confirmação, um cancelamento ou um estorno de uma entrada sem id) é pulado e nomeado, e o setup falha ao final.
- O estado é a guarda depois de 1 h (X-TTL): com lançamentos nele, o setup nunca o apaga (restaure da cópia de segurança); sem
  lançamentos nele, o setup recusa um ledger que já tem `metadata.homologacao` do cenário. Depois de um timeout de leitura, uma escrita só é repetida quando leva chave de idempotência com `X-TTL` maior que todas as tentativas (cerca de 16 min): os criadores v2 mandam 1 h; os do v1 não mandam `X-TTL` e o Midaz guarda a resposta por só 300 s, então falham em vez de repetir. As rotas achadas por título têm o metadata relido e comparado com o cenário.
- A tarifa tem duas provas. Com a lista de tarifas gravada pelo Midaz (`fees.recorded` true), vale o item
  `charged` do valor do pacote (`feeProof: "items"`). Com `TRANSACTION_FEE_ITEMS_ENABLED` desligado, o padrão do Midaz v4.7.0, a lista
  responde `recorded: false` sem itens e a tarifa é provada pela própria transação (`feeProof: "legs"`, `feeListRecorded: false`):
  `feeApplied` e `packageAppliedID` do pacote, `feesSkipped` falso, valor igual ao principal mais a tarifa, uma perna de tarifa do
  pagador (débito, conta e rota do pagador, valor do pacote) e uma da receita (crédito, conta e rota da receita, valor do pacote,
  `metadata.source` o pagador). As operações são relidas até estabilizar. O estorno de uma tarifa não confere lista de tarifas
  em nenhum dos modos.

### CADOC 6209: teste V1 vivo

`cadoc6209-v1-rotas.json` (`validateRoutes` ligado) e `cadoc6209-v1-sem-rotas.json` (desligado) lançam pela API v1, com
data passada (`transactionDate` em `-03:00`), os 12 movimentos do teste V1 (11 no 3T2026 e o Pix de 01/10, fora do trimestre de propósito) e um aporte auxiliar que dá saldo à folha: depósito, aporte, Pix, transferências,
boleto, TED, saque, folha com três créditos, tarifa e devolução. Cada lançamento `transfer` leva `route` (`name` e as três
chaves do FC7) e `canal` (vai em `metadata.canal`), ou `noCanal: true` quando a rota é de produto `fora`. Uma rota de produto
diferente de `fora` sem `canal` é recusada. Com `homologacaoPrefix`,
`metadata.homologacao` leva o prefixo, como no v2. Uma organização por teste; rodar setup de novo na mesma organização só completa um setup interrompido (por exemplo o reparo de um instrumento que o Midaz perdeu). As datas do v1 já passaram: para
refazer o teste, use outra organização (outro CNPJ, ledger e prefixo), no mesmo Midaz.
O setup repara o instrumento que o Midaz largou numa conta de titular (a conta existe com 0 instrumentos, ou o POST da conta
respondeu 201 com `instrumentError`): ele cria o instrumento antes de qualquer lançamento, e pode precisar de uma segunda
execução se o reparo falhar. O campo `"midaz"` de um cenário v1 vincula o alvo: outro endereço é recusado. `checkCnpj` compara
também o CNPJ de uma organização de mesmo nome e recusa adotá-la se for outro. Um ledger que já tem lançamentos com a
`metadata.homologacao` do cenário que o estado não registra é recusado com a lista de etiquetas e ids: com o arquivo de estado
presente, registre esses ids nele; se o arquivo se perdeu, restaure a cópia de segurança.
