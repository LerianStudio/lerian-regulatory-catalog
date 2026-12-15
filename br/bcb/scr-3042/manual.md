# SCR Documento 3042 - Correção do documento 3040

> Documento de leitura. Explica o que este regulatório é e quando usá-lo. **Não repete o
> contrato**: campos, formatos, domínios e lacunas estão em `contract.yaml`, e é ele que vale.
> Citação: "M item N" é o `Manual_SubstituicaoParcial_3042.pdf` fixado em `schema/` (origem, data e
> SHA-256 em `schema/README.md`).

## O que é

A substituição parcial do Documento 3040 (M item 1): corrige uma data-base que o SCR já processou
mandando só o que mudou, em vez de reenviar o 3040 inteiro. Cada `Cli` e cada `Op` leva `TipoAcao`:
`I` inclusão, `A` alteração, `E` exclusão. O 3042 não leva `Remessa`, `Parte`, `TpArq` nem `TotalCli` (o XSD aceita `TpArq` e `TotalCli` como opcionais).

## Quando usar

É opcional. A Carta Circular 3.869 (art. 2º §6º) dá três caminhos para retificar um 3040: um 3040
novo e inteiro, um 3042, ou o Painel de Gestão do SCR. O BACEN orienta o 3040 inteiro como
procedimento prioritário e cobra tarifa especial pelo 3042 (M, "Importante!"). O Lender já sustenta o
reenvio inteiro: republica a data-base mudada como versão nova, e o 3040 gerado depois a traz. Use o
3042 quando o 3040 inteiro não serve.

## As premissas do manual (item 6)

1. O 3040 original está processado no SCR (a).
2. No máximo 50.000 registros por arquivo (b); o Reporter não os conta.
3. `TipoAcao` é obrigatório em `Cli` e `Op` (c).
4. As críticas do 3040 valem para o 3042, e o Validador do BCB roda o 3042 (d); a recepção acrescenta
   verificações, e um erro recusa o arquivo inteiro (e).
5. Uma alteração substitui todos os dados do IPOC, sem reaproveitar nada: o arquivo leva a operação
   inteira, com `Venc`, `Gar` e `Inf` (f). Um `Op` A exige o `Cli` A, mesmo sem mudança no cliente.
6. Uma inclusão leva todos os atributos da operação, e o `Cli` junto se o 3040 não o tinha (g).
7. Nenhum IPOC se repete no arquivo (h).
8. Uma saída 0316 exige o IPOC de origem no 3040 processado ou no próprio 3042 (j).
9. O processamento é semanal, nos fins de semana: um arquivo por instituição, data-base e janela de
   segunda a sexta, e só o último da janela vale (k, l).

## O que cobre

O corpo do 3040 (`Cli`, `Op`, `Venc`, `Gar`, `Inf` 1002, 1701 e de saída, `ClasAtFin`, `CartProvMin`, `VlrContBr`, `VlrJusto`, `TJE`, `RendMes`) mais `TipoAcao`.
O `br/bcb/scr-3040` é o original: a conferência do validador do catálogo reprova qualquer mudança no
corpo dele que o 3042 não repita, e a mudança vai nos dois com as duas versões subidas.

- **`E` leva só a chave.** `<Op TipoAcao="E" IPOC="..."/>`; um `Cli` E de pessoa física, `<Cli TipoAcao="E" Cd Tp/>` com o CPF
  inteiro e sem filhos (M item 8). A linha de um E traz todos os campos da versão enviada; o arquivo escreve só a chave.
- **Cliente PJ removido sai como `Cli` A com um `Op` E por operação**, nunca como `Cli` E. O `Cd` do PJ é a raiz do CNPJ, e
  um `Cli` E apagaria no BACEN todas as operações daquela raiz, também as da matriz ou da filial que continua (M item 8).
- **Cabeçalho.** `DtBase`, `CNPJ`, `NomeResp`, `EmailResp` e `TelResp` (M item 7), mais `MetodApPE` e `MetodDifTJE`: o manual
  não os lista e o XSD os tem como opcionais, mas o Validador do BCB aplica ao 3042 a crítica C69 e recusa o arquivo de uma
  instituição que não é fundo sem os dois.

## O que a instituição configura

O 3042 lê o que o 3040 lê e mais nada: não há consulta da base, porque a base é o estado que o BACEN guarda depois da entrega
aceita mais nova da data-base, que o Reporter tem das entregas.

1. **Leitura das visões.** `SELECT` nas visões que o binding do 3040 já lê (`scr_operation_current`, `scr_maturity_current`,
   `scr_guarantee_current` e `scr_connected_counterparty_current`), para o mesmo papel do Reporter. O 3042 não pede grant a mais.
   Adotar esta versão pede o Lender do ambiente com a coluna `fair_value` em `scr_operation_current`, como o 3040. A instituição com contratos a valor justo adota a 3040 1.10.0 e a 3042 1.4.0 juntas: com o 3042 em versão anterior, a correção de um contrato a valor justo sai sem `VlrJusto`.
2. **Escopo da fonte `lender`.** O mesmo do 3040: as quatro visões, cada uma com a condição
   `midaz_organization_id = <organização da instituição>`. Sem ele o Reporter recusa a leitura.
3. **Os mesmos valores manuais do mapeamento do 3040** (`Doc3042.NomeResp`, `EmailResp`, `TelResp`, `MetodApPE`,
   `Cli.Autorzc`, `PorteCli`, `Op.OrigemRec` e `CEP`). `MetodDifTJE` sai `N`, como no 3040, e adotar a 1.3.0 troca por `N` o valor digitado antes (o Reporter só guarda o digitado de campo que a referência nova ainda deixa manual): quem usa a diferenciada volta o valor para `S` no binding dela depois de adotar. Enquanto os do 3040 estiverem pendentes, o mapeamento do 3042
   fica `generatable: false`, como o dele.
4. **O resultado do BACEN de cada entrega, registrado no Reporter**, a do 3040 e a de cada 3042. Só uma entrega com o resultado
   `accepted` vira base; sem entrega aceita da data-base a geração recusa e diz qual entrega espera o resultado. Um 3042 que o BACEN
   recusou (`refused`) não muda a base: o que ele levava volta ao arquivo seguinte. Um 3040 entregue antes da versão 1.6.0 do
   contrato não guarda o IPOC (ver os limites).
5. **A correção à mão do 3040 se refaz.** O que alguém corrigiu no rascunho do 3040 não passa ao 3042: o rascunho dele pede a mesma
   correção em todo `Cli` e `Op` que sai com `I` ou `A`.

## O envio

Pelo STA (Carta-Circular 3.588). Tipo de arquivo `ASCR342`, visível com o perfil `SSCR300` (M item 4; o texto do item diz
"Documento 3040", mas o código é o do 3042). Nem o catálogo nem o Reporter modelam o STA.

## Rodar o Validador do BCB em linha de comando

Antes de enviar. O `SCR3040_Validador.zip` está em `https://www.bcb.gov.br/content/estabilidadefinanceira/Leiaute_de_documentos/scrdoc3040/`,
e a classe do 3042 é `br.gov.bcb.scr2.validador.linhacomando.ValidadorIfLinhaComando3042`. Com Java 8, depois de extrair o zip:

    java -Xms512m -Xmx1024m -cp 'lib/*:classes' br.gov.bcb.scr2.validador.linhacomando.ValidadorIfLinhaComando3042 /caminho/absoluto/arquivo.xml

O caminho do arquivo é **absoluto**: com caminho relativo, ou com um arquivo sem um atributo obrigatório do `Doc3042`, o validador responde "Erro inesperado: null", sem regra. Aceito é `Remessa passou
na validação com sucesso!` e nenhuma linha `ERROR` no relatório.

## Os limites

- **50.000 registros por arquivo** (M item 6 b). O Reporter não os conta: acima disso o BACEN recusa o arquivo inteiro, o resultado
  `refused` registrado no Reporter devolve tudo ao arquivo seguinte, e a correção grande vai pelo 3040 inteiro.
- **24 datas-base** depois do envio do 3040 corrigido (Carta Circular 3.869, art. 2º §7º). O Reporter recusa na hora a data-base com mais de 24 meses antes do último mês fechado.
- **Um arquivo por janela** de segunda a sexta, por data-base (M item 6 k, l).
- **A chave que o BACEN guarda não muda**: o `Cd` e o `Tp` do cliente e o IPOC da operação. A correção de um `Cd`, de um `Tp` ou de um
  IPOC vai pelo 3040 inteiro da data-base, e a de `document` ou `Tp` corrige no mesmo rascunho o IPOC de cada operação do cliente e o
  `exitIpoc` de cada saída 0316 dele.
- **Filial nova sob uma raiz de CNPJ que o BACEN já tem**: o `Cli` sai `I`, e a regra H01 do BACEN recusa o arquivo inteiro. Vai pelo 3040
  inteiro da data-base. Matriz e filial com operação na mesma remessa são dois `Cli` com o mesmo `Cd`, e o 3040 inteiro também é
  recusado (crítica I03): confira com o Validador antes de enviar.
- **Sucessor do art. 22**: a renegociação substancial datada dentro de uma data-base já entregue cria um sucessor com o mesmo IPOC do
  antecessor. A comparação o lê como `E` e `I` do mesmo IPOC, e a regra `ipoc-uma-vez` recusa a geração. A correção vai pelo 3040 inteiro.
- **Base de um 3040 anterior à versão 1.6.0**: aquele 3040 compunha o IPOC no template e não o guardava. Uma operação que sai dessa
  base vai como `<Op TipoAcao="E" IPOC=""/>`, que o Validador e o BACEN recusam (o IPOC tem ao menos uma posição). O Reporter ainda não
  recusa esse rascunho: a correção dessa data-base vai pelo 3040 inteiro.
- **Validador e as lacunas do 3040.** O corpo é o do 3040, que já produz `ClasAtFin`, `CartProvMin`, `VlrContBr`, `VlrJusto`, `TJE` e `RendMes`
  (críticas C70, C74, C79, C77, C73 e C85). Resta a C77 (SCR3040_Criticas.xls, Campos Obrigatórios, linha 77) para a operação sem o valor, fora da saída 03xx, e a C78 para `ClasAtFin` 2 fora das modalidades 14 e 18 (lacuna `cont-inst-fin-res4966` do 3040), e a `TJE` vazia onde a C73 a exige: taxa flutuante, operação sem `ClasAtFin`, taxa por trecho de cronograma e taxa que a execução não resolve (lacuna `indx-pos-fixado`). A
  saída (Inf 03xx) é isenta de C70, C73, C74, C77 e C79, não da C85 (`RendMes`).

## O que este documento ainda não entrega

As lacunas estão em `knownGaps` do contrato: o que o 3040 deixa de produzir vale aqui; a correção à mão feita no rascunho do 3040 não
passa ao 3042; os valores do CRM não têm versão; uma base de 3040 anterior à versão 1.6.0 não traz o IPOC; uma leitura atual vazia apaga no BACEN todo cliente da data-base, e quem aprova o
rascunho confere o escopo da fonte. `Sicor`, `ContInstFinRes4966` além de `ClasAtFin`, `CartProvMin`, `VlrContBr`, `VlrJusto`, `TJE` e `RendMes` e `Agreg` ficam fora, como no 3040.
