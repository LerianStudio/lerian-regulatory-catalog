# e-Financeira — Exclusão da e-Financeira (evtExclusaoeFinanceira)

Evento de Exclusão da e-Financeira, leiaute v1.5.0 (ADE Cofis 10/2026), em produção desde
01/09/2026.

**Versão do documento:** 1.1.0. A 1.1 gera a exclusão a partir da abertura aceita, com o
recibo dela, importa o resultado da Receita pelo id do evento e, aceita a exclusão, marca
a abertura excluída sozinha. Quem assinou a 1.0.0 adota a 1.1.0 quando quiser; o que foi
preenchido no mapeamento é levado junto. O arquivo gerado não muda.

**Versão mínima do Reporter:** a que traz o id do evento (`filing.eventId`) e a exclusão
gerada a partir da entrega (`filing.excludes`). Um Reporter anterior recusa este contrato
ao assinar o documento.

## O que é

A exclusão de um evento de **abertura** que ainda está em andamento — cujo
**fechamento ainda não foi enviado** —, seja a abertura da e-Financeira ou a abertura de
**Repasse** (A II p.61, campo 10), e, junto com ela, de **todos** os eventos de movimento
(operações financeiras e previdência privada) ou de repasse enviados depois dela. É como
desfazer o semestre aberto por engano para abri-lo de novo.

O arquivo não repete nada da abertura: leva só o CNPJ da instituição declarante e o
**recibo de entrega** da abertura, o número que a Receita devolveu quando a aceitou.

No Reporter, esta exclusão é gerada a partir da **abertura da e-Financeira**
(`br.rfb.efinanceira-abertura`); a abertura de Repasse não é documento deste catálogo.
Para excluir um único evento enviado indevidamente, um cadastro ou uma movimentação, use
o outro documento do catálogo, a Exclusão de Evento (`evtExclusao`).

## Excluir na Receita

Gere a exclusão **a partir da abertura aceita**, no relatório da abertura: o Reporter
preenche o recibo de entrega dela, o do resultado importado (ver "Resultado da Receita"),
e o pedido não traz o recibo (`400 RPT-0275`). Só uma abertura que a Receita aceitou, e
que é a última do semestre, tem exclusão: uma abertura que não é Final, já marcada como
excluída, sem aceite importado, ou já retificada por uma retificação aprovada e não
recusada é recusada (`409 RPT-0272`), dizendo o que falta.

Uma abertura tem **uma exclusão por vez**. Com uma exclusão dela em processamento, ou
aprovada e não recusada pela Receita, gerar ou aprovar outra é recusado (`409 RPT-0277`),
e a retificação da abertura que tomaria o recibo dela também. Recusada a exclusão, a
retificação volta a passar; aceita, o recibo da abertura acaba ali.

A exclusão só vale **enquanto o fechamento do semestre não foi enviado** (A II p.60-61).
Depois do fechamento, a abertura não se exclui, e o fechamento também não (MS1083, Anexo
VI; Manual de Orientação do Usuário v2.1.2, p.25): o semestre fechado se corrige pela
retificação da abertura (ver o manual da abertura). O Reporter não confere se o fechamento
foi enviado.

**Não mande a retificação e a exclusão do mesmo evento no mesmo lote** (Manual de
Orientação do Usuário v2.1.2, p.62). Montar os lotes é da etapa que transmite.

### Gerar à parte, com o recibo digitado

A geração comum continua: o parâmetro `nrReciboEvento` é o recibo de entrega da abertura a
excluir, e você o digita. Use-a para uma abertura enviada por outra ferramenta ou cujo
resultado não foi importado. O formato é conferido na hora
(`999999999999999999-99-999-9999-999999999999999999`, de 15 a 49 posições), e um recibo
fora dele é recusado antes de gerar. A aprovação recusa uma segunda exclusão do mesmo
recibo enquanto a primeira está aprovada e não recusada (`409 RPT-0277`), e a exclusão do
recibo de uma abertura do Reporter que já foi retificada, porque ele não é mais o último
(`409 RPT-0272`).

Que o recibo seja de uma abertura ainda **sem fechamento**, em andamento (A II p.60-61,
campos 9 e 10), e de uma abertura **ativa** **desta** instituição (MS1117), só a Receita
confere, ao receber a exclusão.

Cada recibo é uma entrega à parte. Gerar de novo para o mesmo recibo é permitido:
enquanto as duas gerações são rascunho, a mais nova é a que vale, e a anterior aparece
como substituída por ela. Não há retificação de uma exclusão — o leiaute não tem
`indRetificacao`.

Cada geração tira um **id de evento novo** (`ID` + 18 dígitos, ordenado pelo instante da
geração), que não se repete entre os relatórios do Reporter. Que ele não repita um id que
outra ferramenta já enviou pela mesma instituição (MS1001), só a Receita confere.

## Resultado da Receita

A Receita responde por evento, pelo **id** que o arquivo levou (`ID` + 18 dígitos). O
resultado é importado no Reporter pelo id, de três formas: pela API, pelo XML de retorno
do lote da Receita ou por um CSV. A exclusão Final passa a mostrar:

- **Aceita pela Receita**, com o recibo dela;
- **Recusada pela Receita**, com as ocorrências (código e mensagem). A abertura continua
  como estava, e uma nova exclusão dela pode ser gerada.

Importar o mesmo resultado de novo não muda nada.

## A marca de "excluída na Receita"

**Sozinha, no aceite: só a abertura.** Quando o aceite da exclusão é importado, o Reporter
marca como **"excluída na Receita"** a abertura que ela exclui: a de que foi gerada ou,
com o recibo digitado, a única abertura Final aceita com aquele recibo, da mesma
instituição. Se não há nenhuma, ou há mais de uma, nada é marcado, e a importação diz por
quê. A marca registra quem importou e qual exclusão a causou.

**Os eventos depois da abertura não são marcados.** A Receita exclui junto todas as
movimentações (e os eventos de repasse) enviadas depois da abertura; o Reporter não segue
essa cascata, porque não sabe quais eventos ela alcançou (os enviados por outra
ferramenta, a ordem em que chegaram à Receita). Marque você como "excluída na Receita" a
entrega de cada declarado em cada mês do semestre enviada depois da abertura.

**A marca encerra a cadeia da abertura no semestre.** A Receita só exclui a abertura
ativa, que é a última aceita do semestre. Excluída uma **retificação** da abertura, a
original e as retificações anteriores ficam "retificadas" na Receita, e nada fica ativo
no semestre. O Reporter lê do mesmo jeito: só a abertura excluída leva a marca, e as
anteriores deixam de contar. Elas não impedem a abertura nova (nem `409 RPT-0197` nem
`409 RPT-0203`), e o prazo do semestre volta a pedir a abertura.

**À mão.** Uma exclusão enviada por outra ferramenta, ou de uma abertura cujo resultado
não foi importado, o Reporter não liga a uma entrega dele. Depois que ela for transmitida
e **aceita** pela Receita, marque no Reporter como **"excluída na Receita"** o relatório
Final da abertura que ela excluiu (a última aceita do semestre; as anteriores não
precisam de marca) e as movimentações enviadas depois dela.

> Este comportamento segue o Manual de Orientação do Usuário da e-Financeira, mas ainda
> não foi homologado frente à Receita; será confirmado com o primeiro cliente.

Depois, gere a abertura de novo, **como original**. Uma retificação é recusada pela
Receita: o recibo da abertura excluída não está mais ativo, e é dele que a retificação
dependeria.

## O arquivo sai sem assinatura

O XSD oficial exige a assinatura digital (`ds:Signature`) dentro de `<eFinanceira>`. O
Reporter gera o evento **sem** ela. Assinar com o e-CNPJ ICP-Brasil do declarante
(XMLDSig), montar o lote, cifrá-lo e transmiti-lo à Receita são da etapa que envia o
arquivo — cada regulador pede o seu certificado, e o Reporter não o guarda.

Por isso o arquivo baixado do Reporter não valida contra o XSD oficial tal como está; a
pasta `schema/` explica como validar antes e depois da assinatura.

## De onde vem cada valor

| No arquivo | De onde vem |
|---|---|
| `id` | Gerado pelo motor a cada geração. |
| `tpAmb` | Você preenche uma vez no mapeamento: `1` produção, `2` produção restrita (testes). |
| `aplicEmi`, `verAplic` | Constantes: `1` (aplicativo da empresa) e `Lerian Reporter`. |
| `cnpjDeclarante` | `organization.legal_document` do Midaz, conferido contra o cadastro da instituição. |
| `nrReciboEvento` | O recibo da abertura aceita, quando gerada a partir dela; senão, parâmetro da geração. |

Enquanto o ambiente de destino estiver pendente, o rascunho sai com a pendência e não pode
ser aprovado nem baixado.

## O que o Reporter confere

- Gerada a partir da abertura: que ela é Final, aceita pela Receita, a última do semestre,
  não marcada como excluída, e sem outra exclusão pendente.
- O formato do recibo digitado, ao gerar; uma segunda exclusão do mesmo recibo, ao aprovar.
- O CNPJ: 14 posições, letras e dígitos, e o da instituição da entrega.
- O domínio do ambiente e do emissor, e o tamanho da versão do aplicativo, sem aspas
  (`"`), apóstrofo (`'`) nem cerquilha (`#`), que a Receita proíbe no conteúdo.

## O que o Reporter não confere

- **Dígitos verificadores do CNPJ** (MS1002): o Reporter confia na origem do dado, o
  Midaz ou quem digita o valor; quem preenche responde por ele, e a Receita recusa um
  dígito errado.
- **Se a abertura está sem fechamento** (A II p.60-61, campos 9 e 10) **e ativa desta
  instituição** (REGRA_VALIDA_NR_RECIBO_EVENTO_ABERTURA, MS1117): gerada a partir da
  abertura, o recibo é o do aceite importado; digitado, só o formato é conferido. Se o
  fechamento do semestre foi enviado, só a Receita sabe.
- **Quais eventos saem junto com a abertura**: a Receita os exclui; o Reporter marca só a
  abertura, e você marca os outros.
- **Ambiente de destino**: o `tpAmb` é seu; um `2` (produção restrita) enviado à produção
  é recusado pela Receita (MS1163).
- **Id único na base nacional** (REGRA_VALIDA_CHAVE_ACESSO): o Reporter não repete um id
  entre as gerações dele; um id já enviado por outra ferramenta, só a Receita vê (MS1001).
- **Hífen duplo** (`--`) na versão do aplicativo: a Receita recusa (MS1124, "caracteres especiais restritos", do Manual de
  Orientação do Usuário da e-Financeira v1.2, §6.2).
- **Retificação e exclusão do mesmo evento no mesmo lote** (Manual de Orientação do
  Usuário v2.1.2, p.62): montar os lotes é da etapa que transmite.
- **Exclusões enviadas por outra ferramenta**: o Reporter não as vê; você marca como
  "excluída na Receita" o relatório Final que cada uma excluiu (o último aceito do
  período). As entregas anteriores do período deixam de contar sem marca.
- **Assinatura e transmissão**: da etapa que envia o arquivo.

## Fonte primária

- Anexo II do manual da e-Financeira — Leiautes Gerais, Exclusão da e-Financeira v1.5.0
  (ADE Cofis 10/2026): `br/rfb/efinanceira-cad-declarante/schema/anexo-ii-leiautes-gerais-v1-5-0.pdf`,
  páginas 13 a 14, 58 a 61 e 62 a 63.
- XSD oficial: `schema/evtExclusaoeFinanceira-v1_5_0.xsd`.
- Manual de Orientação do Usuário da e-Financeira v2.1.2 (ADE Cofis 10/2026), p.25:
  restrições de exclusão; p.62: retificação e exclusão do mesmo evento em lotes
  separados.
- Anexo VI — mensagens de retorno das validações (ADE Cofis 10/2026,
  `br/rfb/e-financeira/schema/anexo-vi-regras-de-validacao.pdf`): MS1083, MS1117.
