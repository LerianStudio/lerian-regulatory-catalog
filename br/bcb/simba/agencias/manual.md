# SIMBA — Agências (arquivo I AGÊNCIAS)

Arquivo I do SIMBA, leiaute da Instrução Normativa BCB 636/2025 (Anexo I, campos 1 a 14).
A IN entra em vigor em 01/12/2026 (art. 7º): use este documento a partir dessa data.

## O que é

Uma linha por agência envolvida no caso, sem repetir: a agência de cada conta investigada
e a de cada conta da mesma instituição com a qual uma conta investigada transacionou no
período do afastamento do sigilo (IN 636, art. 2º, I). É um dos cinco arquivos da resposta ao
caso; os outros são CONTAS, TITULARES, EXTRATO e ORIGEM-DESTINO, gerados com os mesmos
parâmetros.

## Parâmetros da geração

Os mesmos nos cinco documentos SIMBA:

- `caso`: o número do caso, como está na ordem (`001-MPF-000001-01`).
- `documentos`: os CPFs e CNPJs da ordem, sem pontos, traços ou barras, e o CNPJ alfanumérico
  com as letras em maiúsculas, como a Receita o escreve. O documento precisa estar escrito
  igual no Midaz (no cadastro do titular e nas partes da conta): o filtro compara o texto
  exato, e um documento formatado, ou com letra minúscula de um dos lados, não encontra contas;
  o caso sai como resposta vazia para ele, sem erro, e a conferência antes da aprovação avisa o
  documento sem conta.
- `contas`: os números de conta da ordem, com DV, só dígitos. Preencher só quando o ofício
  restringir a contas específicas; o normal é não preencher e, ausente, entram todas as contas
  dos documentos. Preencher sem a ordem pedir omite contas do investigado.
- `inicio` e `fim`: o primeiro e o último dia do afastamento do sigilo.

O `fim` tem de ser um dia que já acabou no calendário do Reporter: a geração lê um período
fechado, e o lançamento gravado depois não desloca a numeração entre os arquivos.
O `fim` também não pode ser anterior ao `inicio`: um período invertido é recusado ao gerar,
em vez de sair um arquivo sem lançamento nenhum.

Duas gerações do mesmo `caso` são a mesma entrega: a mais nova substitui o rascunho
anterior, mesmo com documentos ou período corrigidos.

## Quais contas entram

- Contas em que um documento da ordem é o **titular** (o documento do instrumento no CRM)
  ou **cotitular** (parte `PRIMARY_HOLDER` do instrumento).
- Contas encerradas **entram** (o encerramento não filtra).
- Contas apagadas do CRM **não entram**.
- **Cotitular entra**: a conta em que o documento investigado é cotitular (parte
  `PRIMARY_HOLDER` do instrumento no CRM) também é conta do caso. A conta em que ele é só
  representante legal ou `RESPONSIBLE_PARTY` não entra.
- Contas com que as do caso transacionaram: as outras pernas dos lançamentos das contas do
  caso no período que têm instrumento no CRM. Conta de sistema ou de liquidação, sem
  instrumento, não entra.

## O que o tenant preenche no mapeamento (binding)

1. **Cadastro de agências** (`cadastro_agencias`), uma vez na implantação. Agência não existe
   como entidade no Midaz nem no CRM: o CRM guarda só o número da agência de cada conta
   (`banking_details.branch`), que o Reporter lê como está gravado e completa com zeros à
   esquerda (`1` e `0001` saem `00001`). O resto o Midaz não possui: escreva uma linha por
   agência no lugar de `rows: []` e apague o `pendingReason`. Cada linha tem `agencia` (5
   dígitos, sem DV, a chave), `nomeAgencia`, `endereco`, `codigoCidade` (IBGE, 7 dígitos),
   `codigoUf` (IBGE, 2 dígitos; SP = 35), `pais`, `cep`, `telefone`, `dataAbertura` e
   `dataFechamento` (agência aberta: `9999-12-31` ou ausente, que sai `31129999`, a sentinela
   da IN; IN 636, Anexo I, AGÊNCIAS, campo 11). Sem linha nenhuma, o rascunho fica com a
   pendência e não pode ser aprovado. O número da conta tem até 5 dígitos: um
   `banking_details.branch` com letra, hífen ou mais dígitos recusa a geração.
2. **Código Compe** da instituição (`compe`): 3 dígitos, ou `999` se ela não tem.
3. **Nome no Unicad** (`nomeUnicad`): exatamente como está no cadastro do Banco Central.
4. **Se a instituição possui agência física** (`possuiAgenciaFisica`, campo 14): `1`
   possui, `2` não possui. É um valor da instituição, não de cada agência.

O CNPJ vem da organização do Midaz.

Num tenant com mais de uma organização, o cadastro da instituição no Reporter restringe
`organization.id` à organização dela; sem isso a leitura traz todas, e a geração é recusada
(o CNPJ lido não é o da instituição, ou chegam duas linhas para uma) em vez de escolher uma.

## Fontes de dados

O mapeamento de exemplo lê as fontes abaixo. A equipe de implantação tem o checklist das
fontes do SIMBA em `br/bcb/simba/IMPLANTACAO.md`, no repositório do catálogo.

O nome de cada fonte no Reporter (`configName`) tem de ser igual ao `dataSource` do binding,
letra por letra: `midaz_transaction` não é `midaz-transaction` nem `Midaz_Transaction`. O
Reporter procura a fonte pelo nome exato e não tem apelido: fonte com outro nome é fonte que
não existe, e a consulta que a lê sai `dataSourceUnknown` na readiness.

Cada fonte abaixo entra no escopo da instituição que a assinatura declara, com as tabelas
citadas no item dela, inclusive as lidas por junção: cada tabela filtrada ou compartilhada, ou
a fonte inteira; no `plugin_crm`, as coleções filtradas por `organization_id`, com a
organização da instituição. A geração e a prévia de consulta recusam com RPT-0181 a tabela que
o escopo não cobre, e salvar o mapeamento e a readiness não mostram a falta. O escopo se edita
na tela de instituições do Reporter no Console ou com `PUT /v1/institutions/{institutionId}` e
o `If-Match` da versão lida; o `PUT` troca o escopo inteiro, e o checklist da implantação traz
o passo.

- `midaz_onboarding` (PostgreSQL): o banco onboarding do Midaz; a organização
  (`organization`), de onde vem o CNPJ da instituição.
- `midaz_transaction` (PostgreSQL): o banco transaction do Midaz; os lançamentos do período
  e as outras pernas das transações (`operation`), que levam às contas de contraparte.
- `plugin_crm` (MongoDB): o CRM do Midaz; as contas do caso e as de contraparte
  (`aliases`), com o número da agência.

## Instituição sem agência física

Com `possuiAgenciaFisica = 2`, toda linha sai com as sentinelas do Anexo I, sem acento,
qualquer que seja o cadastro: nome e endereço `nao possui agencia fisica`, cidade
`0000000`, UF `00`, CEP `00000000`, telefone `0000000000`. O número da agência vem do CRM;
grave `1` ou `0001` nas contas, que sai `00001`, o número que a IN pede (IN 636, Anexo I,
AGÊNCIAS, campo 2). No cadastro, basta a linha `00001` com `pais` e as datas. A data de
abertura não tem sentinela: informe a data de início de operação da instituição.

Com `possuiAgenciaFisica = 1`, os campos saem do cadastro.

## Versão do Midaz

Os mapeamentos de exemplo leem o CRM do Midaz 4.0 ou posterior. A partir da 4.0, a API do
CRM chama de instrumento (`instruments`) o que antes era alias, mas o Midaz continua
gravando os instrumentos na coleção `aliases_<organização>` do MongoDB, e é essa coleção que
o Reporter lê (`table: aliases`). Não troque `aliases` por `instruments` no mapeamento: a
coleção `instruments` não existe. Campos como `regulatory_fields.account_type`,
`related_parties` e `banking_details.closing_date` só existem no CRM do Midaz 4.x; com o
plugin de CRM anterior (v2.x) o documento não gera.

## Período

O período vai do início do dia `inicio` ao fim do dia `fim` no calendário do Reporter
(`REPORT_TIMEZONE`, padrão `America/Sao_Paulo`).

## Campos que podem sair em branco, e por quê

A IN manda informar o campo, ou a sentinela quando a própria IN dá uma. Onde não há dado
nem sentinela, o campo sai **em branco**:

- Agência de conta que o cadastro não traz: a geração é recusada, com a mensagem do que
  escrever no mapeamento. Com o cadastro ainda pendente, o rascunho sai com a pendência,
  que impede a aprovação. `1` e `0001` no CRM são a mesma agência, numa linha só.
- Campo opcional que a linha do cadastro omite (`dataAbertura`, por exemplo): em branco.

## Nome dos arquivos na entrega

Nas gerações feitas a partir desta versão do documento, o arquivo baixado do Reporter já vem
com o nome que a entrega exige: o número do caso como prefixo, no formato
`999-XXX-999999-99_arquivo.txt` (Memorando de Instrução MI 001 - ASSPA/PGR, v2.2, item 1.5,
b), com a extensão em minúscula, como no formato do memorando e nos arquivos de exemplo
oficiais do Validador do SIMBA, do caso 001-MPF-000001-18
(`001-MPF-000001-18_AGENCIAS.txt`). O número do caso é o informado no parâmetro `caso` da
geração, como está no ofício. Este arquivo é o `<caso>_AGENCIAS.txt`; para o caso
001-MPF-005097-79, por exemplo, `001-MPF-005097-79_AGENCIAS.txt`. O nome exato é o do
arquivo aprovado; o rascunho baixa com o prefixo `RASCUNHO_`, para não ser confundido com o
que vai ao órgão. Uma geração feita com uma versão anterior do documento baixa com o nome
padrão do Reporter (o identificador da geração, com extensão `.txt`).

Os cinco arquivos de uma entrega levam o mesmo prefixo: `<caso>_AGENCIAS.txt`,
`<caso>_CONTAS.txt`, `<caso>_TITULARES.txt`, `<caso>_EXTRATO.txt` e
`<caso>_ORIGEM_DESTINO.txt` (com sublinhado no ORIGEM_DESTINO, como no memorando). Os
exemplos do memorando escrevem a extensão em maiúscula, `.TXT`: se o órgão recusar o nome,
renomeie só a extensão. Se o valor de `caso` não puder fazer parte de um nome de arquivo, o
arquivo também baixa com o nome padrão do Reporter; o formato que o parâmetro `caso` exige
já impede esse caso.

## Investigado sem conta

Quando nenhum documento da ordem tem conta na instituição, não há arquivo a gerar: os
arquivos do SIMBA são das contas (IN 636, art. 1º) e não têm cabeçalho (IN 636, art. 3º, I).
A geração deste arquivo é recusada antes de montar o arquivo (erro RPT-0195), dizendo
quantas linhas cada consulta leu. Responda à requisição sem arquivo, pelo atendimento:
CCS0012 com a situação 03, relacionamento inexistente (Catálogo de Serviços do SFN,
Volume III, evento CCS0012; Dicionário de Domínios do Banco Central, domínio
SitAtedmntReq).

Quando a ordem tem mais de um investigado e só parte deles tem conta, os arquivos saem com
as contas de quem tem; quem não tem é declarado sem relacionamento no atendimento da
requisição.

## Limitações desta versão

- **Período por investigado**: a ordem pode dar um período de afastamento para cada
  investigado, e esta versão tem um só `inicio`/`fim` por caso (a geração mais nova do
  mesmo `caso` substitui a anterior, então o caso não se divide em duas). Não suportado
  nesta versão; tratar fora do Reporter. Gerar com o período mais amplo poria no arquivo
  movimento fora do afastamento.
- **Agência onde ocorreu a transação**: a IN pede também a agência na qual ocorreram
  transações. Nenhuma aplicação Lerian registra isso; o arquivo leva só as agências das
  contas.
- **Texto sem acento**: todo texto passa pela conversão para ASCII do template (acentos,
  cedilha, til, ordinais) e TAB, CR e LF dentro de um valor viram espaço: uma quebra de
  linha no cadastro não parte o registro. Um caractere fora do ASCII que a conversão não cobre (por exemplo `°`, `’`, `–`, `ø`)
  recusa a geração, porque o arquivo é ASCII (IN 636, art. 3º): a recusa mostra o campo e o valor,
  e o cadastro tem de ser corrigido.
- **Preview do template**: a pré-visualização de template do manager recusa este template,
  porque ele usa uma macro. A geração não.
- **Uma instituição por arquivo**: um documento entregue em base individual não soma
  instituições diferentes.

## Fonte primária

Instrução Normativa BCB 636/2025, art. 2º, I; art. 3º; Anexo I, arquivo I Agências
(transcrição em `br/bcb/simba/normas/IN-BCB-636-2025.md`):
https://www.bcb.gov.br/estabilidadefinanceira/exibenormativo?tipo=Instru%C3%A7%C3%A3o%20Normativa%20BCB&numero=636
