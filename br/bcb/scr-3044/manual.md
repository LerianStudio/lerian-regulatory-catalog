# SCR Documento 3044 - Dados de eventos em operações de crédito

> Documento de leitura. Explica o que este regulatório é e quando usá-lo. **Não repete o
> contrato**: campos, formatos, domínios e lacunas estão em `contract.yaml`, e é ele que vale.
> Citação: "I seção N" e "I página N" são o `SCR_InstrucoesDePreenchimento_Doc3044.pdf` fixado em `schema/` (origem, data e
> SHA-256 em `schema/README.md`).

## O que é

O arquivo JSON que leva ao SCR cada concessão, pagamento, cessão e aquisição de uma operação de crédito, com o saldo devedor
dela depois do evento (I seção 1). Não substitui nem complementa o 3040: o BCB grava os dois em bases apartadas. Sem evento não há
remessa (I seção 3).

## Quando usar

Todo evento do escopo tem de chegar ao SCR até o 5º dia útil depois dele (I seção 4). O arquivo pode acumular vários dias, desde
que nenhum evento passe do prazo. A obrigação vale para a instituição que entrega o 3040 e para os FIDCs (I seção 2).

## Como o arquivo é montado

O Lender publica, a cada dia, um lote imutável com o estado novo de cada evento que mudou e a posição de cada operação tocada. O
catálogo lê todos os lotes até o `ate` que a pessoa informa e o Reporter compara o estado de agora com o que o BCB guarda depois da
**última entrega aceita do 3044**, de qualquer `ate`. A diferença escreve as ações (I seção 8):

- operação nova ou com posição mudada: `acao` 1, com `saldoDevedor`, `dataSaldoDevedor` e `atraso` da posição mais nova;
- evento novo: `acao` 1; evento com valor ou motivo diferente do que o BCB tem: `acao` 3; evento que deixou de existir nos fatos do
  Lender (um pagamento estornado, uma concessão cancelada) e que o BCB tem: `acao` 2, só com a data (e o `cdCessionario` na cessão);
- um evento criado e alterado, ou criado e excluído, entre duas entregas aceitas sai como se tivesse nascido no estado final: com
  `acao` 1 e o valor novo, ou não sai;
- o que a base tem e saiu da janela de 6 meses não sai como exclusão (I seção 8): o arquivo só reflete o efeito atual na posição.

Sem entrega aceita a base é vazia e o primeiro arquivo leva tudo desde o primeiro lote do Lender.

## O cabeçalho

`cnpjIF` leva a raiz do CNPJ da organização declarante, `envia3050` sai sempre "N" e `class3050` nunca sai (I seção B.1 e C, T07).
`dataHoraRemessa` é o `ate` às 23:59:59 e não a hora da geração: o Validador recusa remessa mais de 21 dias antes da validação
(T04), então o arquivo precisa ser validado em até 21 dias depois do `ate`.

## O que a instituição configura

1. **Leitura da visão.** `SELECT` na visão `scr_event_current` do dataset do Lender, para o papel do Reporter. O 3044 só lê ela.
2. **Escopo da fonte `lender`.** A visão `scr_event_current` com a condição `midaz_organization_id = <organização da instituição>`,
   escrita à mão como no 3040. Sem ele o Reporter recusa a leitura.
3. **O resultado do BCB de cada entrega, registrado no Reporter.** Só uma entrega com o resultado `accepted` vira base. Uma remessa
   por vez: gere a seguinte depois do retorno do BCB. O BCB processa na ordem de recebimento (I seção 4), e uma base errada
   escreve ações que o BCB não conhece.
4. **Uma rotina**: quem registra o retorno de cada remessa e em quanto tempo o SCR o devolve. Sem ela a base não anda e o prazo de 5
   dias úteis estoura.

## O envio

Pelo STA, com arquivo do tipo `ASCR344`; a homologação pede o cadastro no Sisbacen de homologação e o credenciamento na transação
`SSCR344` (I seção 7). Antes do envio o arquivo passa no Validador do BCB, opção "3044", na mesma versão que confere o 3040 (I seção 6).
Nem o catálogo nem o Reporter modelam o STA.

## Os limites

- **A distância da base (T13).** `dataSaldoDevedor` fica dentro dos 21 dias anteriores a `dataHoraRemessa`: o `ate` da entrega
  aceita que serve de base fica no máximo 20 dias antes do `ate` novo. O motor não confere a distância; gere o arquivo seguinte
  antes disso. Se o BCB recusar um arquivo, a base não anda e o arquivo seguinte leva tudo desde a última entrega aceita.
- **Seis meses.** Evento com mais de 6 meses não se inclui, altera nem exclui (I seção 8, T11, T12, T18, T19): a consulta lê só o
  que a coluna `filable_until` ainda deixa entrar no `ate`.
- **Operações do tenant antes do primeiro lote.** O que aconteceu antes do primeiro lote do Lender no tenant fica com o sistema que a
  instituição usava antes.
- **IPOC repetido.** Duas operações do Lender com o mesmo IPOC (o sucessor de uma renegociação que mantém o IPOC) recusam a geração
  pela regra `ipoc-uma-vez`.

## O que este documento ainda não entrega

As lacunas estão em `knownGaps` do contrato: a instituição que entrega o 3050 (`envia3050` "S" e `class3050`), a distância da base, os eventos
que o Lender ainda não publica (renegociação, prejuízo, aquisição, portabilidade e assunção de dívida), o sucessor de mesmo IPOC e a hora de
`dataHoraRemessa`.
