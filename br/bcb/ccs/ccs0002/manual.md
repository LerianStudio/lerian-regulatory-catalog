# CCS0002 - Detalhamento de relacionamento por pessoa

> Documento de leitura. Explica o que este regulatório é e o que a instituição precisa
> configurar para gerá-lo. **Não repete o contrato**: campos, formatos, domínios e lacunas
> estão em `contract.yaml`, e é ele que vale.

## O que é

Mensagem do Cadastro de Clientes do Sistema Financeiro Nacional (CCS) com que o participante
**responde a um pedido de detalhamento por CPF/CNPJ** (CCS0001): os bens, direitos e valores da
pessoa consultada no período pedido, como titular ou como vinculada, com os vinculados de cada um.
Quando a pessoa não tem relacionamento no período, a resposta sai com a situação 02
(relacionamento inexistente), ou 01 se a pessoa está sob liminar.

O leiaute é o do Catálogo de Mensagens do CCS v5.13, Vol. III (CCS0002, observações 1 a 7), e o
esquema é o `CCS0002.xsd` do Banco Central. O ACCS005 (`br.bcb.ccs.accs005`) é a forma **arquivo**
da mesma resposta, usada quando a mensagem passa do limite do SISMSG; os dois contratos declaram os
mesmos conjuntos, para que um mapeamento sirva aos dois.

## Quem pede e o que fica fora

O pedido vem do **br-ccs**, numa passada só: ele grava a tentativa de despacho na base dele, gera
este documento com o `attemptId` e lê as linhas geradas antes de decidir se envia o artefato. O
documento não recebe CPF/CNPJ, agência nem conta como parâmetro: a pessoa consultada e a data de
movimento vêm das visões que o br-ccs grava para a tentativa.

Por isso os conjuntos `contas` e `partes` trazem **todos os candidatos, sem filtro de período**.
Quem filtra pelo período e exclui as partes fora da janela é o template.

O que continua sendo do br-ccs, e não deste documento: a decisão da resposta negativa, o cruzamento
com o espelho do CCS, o limite de tamanho do SISMSG e o reenvio como ACCS005, o `NUOp` e o
`NumCtrlIF`.

## Dia UTC dos instantes (exceção temporária)

- **O que sai.** A criação do cadastro da conta (`created_at` do Midaz, `contas.criacao`) chega do Mongo
  como instante RFC 3339 e é o `DtIni` da conta quando não há abertura. Este documento não lê instante
  de exclusão. O contrato declara `metadata.timezone: UTC`, e o motor corta o instante nesse fuso: sai o
  **dia UTC**, o mesmo que o `|date` do template de hoje do br-ccs escreve (`ccs0002.tpl:84`). O
  arquivo sai igual, byte a byte, ao de hoje. O dia do arquivo de hoje é o do fuso do processo do worker
  do Reporter, UTC quando o pod não define TZ, que é o padrão: a comparação byte a byte só vale depois
  de conferir esse fuso.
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
  22h30 de 01/03/2026 em Brasília (01:30 UTC de 02/03) sai com `DtIni` 2026-03-02.
- **Se o fuso for trocado.** Passar `metadata.timezone` para `America/Sao_Paulo` faz esses eventos
  saírem com o dia de Brasília, o que altera arquivos já gerados e aceitos: versão **major**, com a
  explicação do que muda para quem já adotou (`CONTRIBUTING.md` do catálogo, seção Versionar). Os testes
  de dia de `tools/test_validate.py`
  (`test_each_ccs_contract_declares_the_timezone_that_cuts_the_crm_instants_on_the_utc_day`) reprovam até que sejam
  atualizados de propósito.

## O que o cliente configura

O binding de referência (`binding.example.yaml`) lê duas fontes:

| Fonte | O que é | O que fornece |
|---|---|---|
| `plugin_ccs` | PostgreSQL do br-ccs | A pessoa consultada, o cabeçalho do pedido, a data de movimento e o retrato de liminares da tentativa |
| `plugin_crm` | MongoDB do CRM do Midaz (uma organização por geração) | Os titulares (`holders`) e os instrumentos (`aliases`), com as partes relacionadas de cada um |

O caminho é por pessoa: documento consultado, titulares, instrumentos dos titulares; e o documento
consultado como parte relacionada de outros instrumentos. As duas listas se unem, uma conta uma vez
só, com todas as partes de cada instrumento. Instrumento e titular excluídos logicamente não entram.

Cada leitura é filtrada **na fonte**, encadeada à pessoa consultada. Uma conta que aparece em mais
de uma fonte se une pelo número como gravado, com a agência igual nas fontes; as lacunas dessa união
estão em `knownGaps` no contrato (`chave-de-conta-entre-fontes`, `conta-sem-numero`).

Fica no snapshot da geração, e não na purga do br-ccs, o dado pessoal da resposta (documentos e
nomes de titulares e partes e o retrato de liminares): ver `dado-pessoal-no-snapshot`.

## Modelo de dados da Base externa padrão do CCS (DER)

A instituição que mantém o cadastro de contas e vínculos numa base própria, fora do Midaz, pode
alimentar o CCS0002 por uma **Base externa padrão**, com o modelo abaixo. É o modelo que o Reporter
espera quando a conta vem dessa base: quatro tabelas, ligadas por `conta_id` e `pessoa_id`.

Esta versão do catálogo **não traz o mapeamento de referência** para essa base; ele entra em versão
posterior. O modelo abaixo descreve só as tabelas e colunas, na forma em que foram exercitadas com
dados de teste fictícios. Nada foi verificado contra um PostgreSQL real.

Colunas numéricas (`NUMERIC`) chegam ao Reporter como **texto**: a agência `1` e o número `2002`
saem como `"1"` e `"2002"`.

### `pessoa`

Uma linha por pessoa (titular, procurador, responsável).

| Coluna | Conteúdo |
|---|---|
| `id` | Identificador da pessoa; é o `pessoa_id` do vínculo |
| `documento` | CPF ou CNPJ. Pode ser vazio: o titular de conta de natureza especial pode não ter documento |
| `tipo_pessoa` | Natureza da pessoa, por exemplo `NATURAL_PERSON` |
| `nome` | Nome da pessoa |

### `conta`

Uma linha por conta.

| Coluna | Conteúdo |
|---|---|
| `id` | Identificador da conta; é o `conta_id` do vínculo |
| `instituicao_cnpj_base` | Os 8 primeiros dígitos do CNPJ da instituição (a raiz); o contrato imprime só esses 8 |
| `tipo_conta` | Tipo da conta, por exemplo `DEPOSIT` (depósito) ou `SAVINGS` (poupança) |
| `agencia` | Agência (`NUMERIC`); pode ser vazia, como na conta de pagamento |
| `numero_conta` | Número da conta (`NUMERIC`) |
| `natureza_conta` | Natureza especial da conta, quando houver, por exemplo `ESPECIAL`; vazia na conta comum |
| `data_abertura` | Data de abertura da conta |
| `data_encerramento` | Data de encerramento; vazia na conta aberta |
| `excluida_em` | Data em que a conta foi lançada por engano e retirada; preenchida, a conta não entra na leitura |
| `migrada_em` | Data em que a conta passou para o Midaz; preenchida, a conta deixa de ser lida desta base |
| `midaz_conta_id` | Identificador da conta no Midaz, quando migrada |

### `vinculo`

Uma linha por relação entre uma pessoa e uma conta, com a vigência dela.

| Coluna | Conteúdo |
|---|---|
| `id` | Identificador do vínculo |
| `conta_id` | Conta do vínculo (`conta.id`) |
| `pessoa_id` | Pessoa do vínculo (`pessoa.id`) |
| `tipo_vinculo` | Papel da pessoa na conta, por exemplo `PRIMARY_HOLDER` (titular), `LEGAL_REPRESENTATIVE` (representante legal), `RESPONSIBLE_PARTY` (responsável) |
| `data_inicio` | Início do vínculo |
| `data_fim` | Fim do vínculo; vazio no vínculo aberto |
| `excluido_em` | Data em que o vínculo foi lançado por engano e retirado; preenchida, o vínculo não entra na leitura |

O titular vigente de uma conta é o vínculo `PRIMARY_HOLDER` com `data_fim` vazio. Na leitura, os
vínculos trazem junto, por junção na fonte, as colunas da conta e da pessoa (`conta` por `conta_id`
e `pessoa` por `pessoa_id`), para que os filtros valham sobre elas.

### `conta_identificacao_anterior`

Uma linha por identificação que a conta teve antes da atual.

| Coluna | Conteúdo |
|---|---|
| `conta_id` | Conta (`conta.id`) |
| `vigente_de` | Início da vigência da identificação antiga |
| `vigente_ate` | Fim da vigência |
| `tipo_conta` | Tipo da conta naquela época |
| `agencia` | Agência naquela época (`NUMERIC`) |
| `numero_conta` | Número da conta naquela época (`NUMERIC`) |

Serve à busca por conta (CCS0004): o pedido pelo número antigo acha a conta. O contrato do CCS0002
tem um número só por conta, e ainda não imprime o número da época num período antigo.

### O que o modelo não cobre hoje

- **Número da época.** `contas` tem um número só: um período antigo imprime o número atual.
- **Troca de titular.** O contrato não tem `titularInicio` nem um papel de titular anterior: o início
  do titular sai como a abertura da conta, o que erra a data quando o titular mudou depois da abertura.
- **Titular sem documento.** `contas.titularDocumento` é obrigatório: uma linha sem ele recusa o
  documento inteiro.
- **Agência.** A base padrão grava `NUMERIC` (`1`) e o Midaz grava texto (`"0001"`): as duas formas
  passam no XSD, mas o arquivo pode sair com grafias diferentes entre as duas fontes.

Uma conta migrada para o Midaz só sai certa se o Midaz recebeu a abertura e os vínculos com as
**datas reais**, inclusive os já encerrados. Com a data da migração no lugar da abertura real, o
`DtIni` sai errado.
