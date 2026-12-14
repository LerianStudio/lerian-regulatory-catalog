# SCR Documento 3026 - Dados Individualizados Complementares de Risco de Crédito

> Documento de leitura. Explica o que este regulatório é e o que a instituição precisa
> configurar para gerá-lo. **Não repete o contrato**: campos, formatos, domínios e lacunas
> estão em `contract.yaml`, e é ele que vale.

## O que é

Remessa **anual** ao Sistema de Informações de Crédito (SCR) do Banco Central: a data-base é
sempre dezembro (`AAAA-12`) e a entrega vai até **30 de junho do ano seguinte** (Instruções p.2).
Lista cada **conglomerado econômico** (o conjunto de contrapartes conectadas, Res. 4.557 art. 22) que
tem pelo menos um cliente com uma operação de R$ 5 milhões ou mais, e **todos** os participantes dele.
Fontes oficiais fixadas em `schema/` (origem, data e SHA-256 em `schema/README.md`).

O XSD oficial está fixado em `schema/scr3026.201112.xml`. O BACEN o publica só como referência: valide o
arquivo gerado com `xmllint --noout --schema schema/scr3026.201112.xml arquivo.xml` antes de enviar.

O código do conglomerado é o mesmo que o 3040 imprime em `Cli.CongEcon`: o cliente o registra no Lender
(Console, "Conglomerados econômicos") e o Lender o publica a cada data-base.

## A regra, e onde ela mora

A regra dos R$ 5 milhões é **deste catálogo**, no binding de referência, nunca do Lender:

1. Soma os vencimentos (`Venc`, todos os códigos) de cada operação na data-base.
2. Fica com as operações de **R$ 5.000.000,00 ou mais**, fora a modalidade 19 (limites de crédito).
3. Leva ao arquivo o código do conglomerado de cada titular dessas operações.
4. Escreve um `Part` para todo titular vinculado a esse código na data-base.

A regra é **por operação**: um titular com duas operações de R$ 3 milhões não qualifica. Operação que saiu do
livro no mês não tem `Venc` e não qualifica. Ano sem nenhum conglomerado qualificado **recusa a geração** (o XSD exige
ao menos um `CongEcon` e o formato não tem declaração negativa).

## De onde vem cada grupo

| Grupo | Fonte | Observação |
|---|---|---|
| `Doc3026` (CNPJ) | organização do Midaz | a raiz de 8 dígitos é cortada pelo motor; `DtBase` é o parâmetro |
| `CongEcon` | Lender (`scr_connected_counterparty_current`, `scr_maturity_current`, `scr_operation_current`) | um por código qualificado |
| `Part` | Lender (`scr_connected_counterparty_current`) e CRM do Midaz | o Lender nomeia o titular; o CRM dá documento e tipo |

`Part.Cd` é o CPF inteiro do participante PF e a **raiz de 8 dígitos do CNPJ** do participante PJ (Leiaute l.20).
O **Lender nunca publica CPF, CNPJ ou nome**: o binding junta as consultas em memória, depois da leitura.

## O que a instituição configura

1. **Fontes de dados.** As mesmas do 3040: `lender`, `midaz_onboarding` e `plugin_crm`.
2. **Escopo da fonte `lender`, escrito à mão.** Além das visões do 3040, liste
   `scr_connected_counterparty_current` (e `scr_maturity_current` e `scr_operation_current`, que o 3040 já lista),
   cada uma com a condição `midaz_organization_id = <organização da instituição>`.
3. **Permissão no banco do tenant do Lender**, para o papel de banco do Reporter:

       GRANT SELECT ON scr_connected_counterparty_current TO <papel do Reporter>;

   Sem esse grant a geração falha ao ler uma relação desconhecida. O grant é por ambiente.
4. **Job do Lender ligado e a data-base publicada.** O dataset só existe depois que o job diário de publicação roda
   para a competência de dezembro, e a competência só existe se a instituição tinha operações no livro em 31/12.
5. **Os vínculos registrados.** Cada titular dos conglomerados é vinculado a um código pela Console, com vigência.
   **Vincule todo titular que tem operação**, matriz e filial inclusive: o conglomerado só qualifica pelo titular da
   operação. Matriz e filial vinculadas ao mesmo código saem como dois `Part` com o mesmo `Cd` (lacuna `part-por-holder`).

## O que este documento ainda não entrega

A lista completa, com quem responde cada item, é o `knownGaps` de `contract.yaml`:

1. **Participante sem operação na instituição** entra como `Part` (lacuna `participante-sem-operacao`): a leitura do regulatório do cliente decide.
2. **A medida dos R$ 5 milhões** é a soma dos `Venc`, não o valor contratado (`medida-dos-5-milhoes`).
3. **"Igual ou maior" ou "acima de"**: o leiaute e as Instruções divergem só em R$ 5.000.000,00 exatos (`valor-exato-do-piso`).
4. **Ano sem conglomerado qualificado** recusa a geração (`ano-sem-conglomerado`).
5. **Participante que não é PF nem PJ** (Tp 3 a 6) recusa a geração (`participante-sem-tipo`).
