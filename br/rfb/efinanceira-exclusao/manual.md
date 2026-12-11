# e-Financeira — Exclusão de Evento (evtExclusao)

Evento de Exclusão de evento, leiaute v1.5.0 (ADE Cofis 10/2026), em produção desde
01/09/2026.

**Versão do documento:** 1.1.0. A 1.1 gera a exclusão a partir da entrega aceita, com o
recibo dela, importa o resultado da Receita pelo id do evento e, aceita a exclusão, marca
a entrega excluída sozinha. Quem assinou a 1.0.0 adota a 1.1.0 quando quiser; o que foi
preenchido no mapeamento é levado junto. O arquivo gerado não muda.

**Versão mínima do Reporter:** a que traz o id do evento (`filing.eventId`) e a exclusão
gerada a partir da entrega (`filing.excludes`). Um Reporter anterior recusa este contrato
ao assinar o documento.

## O que é

O pedido de exclusão de um evento da e-Financeira enviado **indevidamente**. O arquivo
não repete nada do evento excluído: leva só o CNPJ da instituição declarante e o
**recibo de entrega** do evento a excluir, o número que a Receita devolveu quando o
aceitou.

No Reporter, esta exclusão é gerada a partir de duas entregas: o **cadastro do
declarante** (`br.rfb.efinanceira-cad-declarante`) e a **movimentação de operações
financeiras** (`br.rfb.efinanceira-mov-op-fin`). Para excluir um evento de **abertura** e
tudo o que foi enviado depois dele, use o outro documento do catálogo, a Exclusão da
e-Financeira (`evtExclusaoeFinanceira`). O **fechamento** não se exclui (MS1083): ele se
corrige pela retificação (ver o manual do fechamento).

## Excluir na Receita

Gere a exclusão **a partir da entrega aceita**, no relatório do cadastro ou da
movimentação: o Reporter preenche o recibo de entrega dela, o do resultado importado (ver
"Resultado da Receita"), e o pedido não traz o recibo (`400 RPT-0280`). Só uma entrega que
a Receita aceitou, e que é a última do período, tem exclusão: uma entrega que não é Final,
já marcada como excluída, sem aceite importado, ou já retificada por uma retificação
aprovada e não recusada é recusada (`409 RPT-0277`), dizendo o que falta. Uma entrega de um
documento que esta exclusão não exclui, como o fechamento, não tem exclusão
(`409 RPT-0278`). Na movimentação, cada declarado do mês é uma entrega da geração do mês:
a exclusão é de um declarado, gerada a partir da entrega dele.

Uma entrega tem **uma exclusão por vez**. Com uma exclusão dela em processamento, ou
aprovada e não recusada pela Receita, gerar ou aprovar outra é recusado (`409 RPT-0282`),
e a retificação que tomaria o recibo dela também: a Receita seria pedida a retificar um
recibo que está sendo excluído. Recusada a exclusão, a retificação volta a passar; aceita,
o recibo da entrega acaba ali, e um período sem recibo para tomar recusa a retificação em
branco (`409 RPT-0275`).

**Não mande a retificação e a exclusão do mesmo evento no mesmo lote** (Manual de
Orientação do Usuário v2.1.2, p.62). Montar os lotes é da etapa que transmite.

### Gerar à parte, com o recibo digitado

A geração comum continua: o parâmetro `nrReciboEvento` é o recibo de entrega do evento a
excluir, e você o digita. Use-a para um evento enviado por outra ferramenta ou cujo
resultado não foi importado. O formato é conferido na hora
(`999999999999999999-99-999-9999-999999999999999999`, de 15 a 49 posições), e um recibo
fora dele é recusado antes de gerar. A aprovação recusa uma segunda exclusão do mesmo
recibo enquanto a primeira está aprovada e não recusada (`409 RPT-0282`), e a exclusão do
recibo de uma entrega do Reporter que já foi retificada, porque ele não é mais o último
(`409 RPT-0277`).

O Anexo II só nomeia a regra do recibo (REGRA_VALIDA_NR_RECIBO_EVENTO), sem detalhá-la.
Pelo campo 10 e pela REGRA_VALIDA_NR_RECIBO (A II p.14), o recibo tem de ser de um evento
recebido, **ativo** e **desta** instituição; quem confere é a Receita, ao receber a
exclusão. Quem decide se aquele evento pode ser excluído por este evento também é ela
(ver "O que o Reporter não confere").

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
- **Recusada pela Receita**, com as ocorrências (código e mensagem). A entrega que ela
  excluiria continua como estava, e uma nova exclusão dela pode ser gerada.

Importar o mesmo resultado de novo não muda nada.

## A marca de "excluída na Receita"

**Sozinha, no aceite.** Quando o aceite da exclusão é importado, o Reporter marca como
**"excluída na Receita"** a entrega que ela exclui: a de que foi gerada ou, com o recibo
digitado, a única entrega Final aceita com aquele recibo, da mesma instituição, de um
cadastro ou de uma movimentação. Se não há nenhuma, ou há mais de uma, nada é marcado, e a
importação diz por quê. A marca registra quem importou e qual exclusão a causou.

**A marca encerra a cadeia do período.** A Receita só exclui o evento ativo, que é a
última entrega aceita do período. Excluída uma **retificação**, o original e as
retificações anteriores dela ficam "retificados" na Receita: nada fica ativo para aquele
período, e a informação conta como não enviada. O Reporter lê o período do mesmo jeito.
Só a entrega excluída leva a marca; as anteriores não são marcadas, mas deixam de contar.
Elas não impedem um original novo (nem `409 RPT-0197` nem `409 RPT-0203`), não contam como
entrega nos indicadores derivados das entregas, e o prazo do período volta a pedir a
entrega. O original novo começa uma cadeia nova.

**À mão.** Uma exclusão enviada por outra ferramenta, ou de um evento cujo resultado não
foi importado, o Reporter não liga a uma entrega dele. Depois que ela for transmitida e
**aceita** pela Receita, marque no Reporter como **"excluída na Receita"** o relatório
Final da entrega que ela excluiu: a última aceita do período, a que estava ativa. As
anteriores não precisam de marca.

> Este comportamento segue o Manual de Orientação do Usuário da e-Financeira, mas ainda
> não foi homologado frente à Receita; será confirmado com o primeiro cliente.

Depois, gere o evento de novo, **como original**. Uma retificação é recusada pela
Receita: o recibo do evento excluído não está mais ativo, e é dele que a retificação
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
| `nrReciboEvento` | O recibo da entrega aceita, quando gerada a partir dela; senão, parâmetro da geração. |

Enquanto o ambiente de destino estiver pendente, o rascunho sai com a pendência e não pode
ser aprovado nem baixado.

## O que o Reporter confere

- Gerada a partir da entrega: que ela é um cadastro ou uma movimentação Final, aceita pela
  Receita, não marcada como excluída, e sem outra exclusão pendente.
- O formato do recibo digitado, ao gerar; uma segunda exclusão do mesmo recibo, ao aprovar.
- O CNPJ: 14 posições, letras e dígitos, e o da instituição da entrega.
- O domínio do ambiente e do emissor, e o tamanho da versão do aplicativo, sem aspas
  (`"`), apóstrofo (`'`) nem cerquilha (`#`), que a Receita proíbe no conteúdo.

## O que o Reporter não confere

- **Dígitos verificadores do CNPJ** (MS1002): o Reporter confia na origem do dado, o
  Midaz ou quem digita o valor; quem preenche responde por ele, e a Receita recusa um
  dígito errado.
- **Se o evento pode ser excluído** (REGRA_VERIFICA_EXCLUSAO): a Receita decide; o Anexo
  II nomeia a regra sem detalhá-la. O que se sabe dela, pelo Anexo VI: a Receita recusa a
  exclusão
  - de um **fechamento** e de outra **exclusão** (MS1083);
  - do **cadastro do declarante** depois que outros eventos da instituição foram enviados
    (MS1081): na prática, o cadastro só se exclui antes da primeira abertura; depois,
    ele se corrige pela retificação;
  - de uma **movimentação** sem a e-Financeira do período em andamento (MS1082), isto é,
    depois do fechamento do semestre;
  - de uma **abertura** com outros eventos já enviados (MS1122; Manual de Orientação do
    Usuário v2.1.2, p.25).

  Gerada a partir da entrega, a exclusão só sai de um cadastro ou de uma movimentação,
  mas o Reporter não confere se outros eventos já foram enviados nem se o semestre já foi
  fechado. Com o recibo digitado, ele não sabe de que evento é o recibo.
- **Se o recibo é de um evento recebido, ativo e desta instituição**: o Anexo II só nomeia
  a REGRA_VALIDA_NR_RECIBO_EVENTO; o que ela exige vem do campo 10 e da
  REGRA_VALIDA_NR_RECIBO (A II p.14). Gerada a partir da entrega, o recibo é o do aceite
  importado; digitado, só o formato é conferido.
- **Ambiente de destino**: o `tpAmb` é seu; um `2` (produção restrita) enviado à produção
  é recusado pela Receita (MS1163).
- **Id único na base nacional** (REGRA_VALIDA_CHAVE_ACESSO): o Reporter não repete um id
  entre as gerações dele; um id já enviado por outra ferramenta, só a Receita vê (MS1001).
- **Hífen duplo** (`--`) na versão do aplicativo: a Receita recusa (MS1124, "caracteres especiais restritos", do Manual de
  Orientação do Usuário da e-Financeira v1.2, §6.2).
- **Retificação e exclusão do mesmo evento no mesmo lote** (Manual de Orientação do
  Usuário v2.1.2, p.62): montar os lotes é da etapa que transmite.
- **Exclusões enviadas por outra ferramenta**: o Reporter não as vê; você marca o
  relatório Final excluído e cada retificação aprovada dele como "excluída na Receita".
- **Assinatura e transmissão**: da etapa que envia o arquivo.

## Fonte primária

- Anexo II do manual da e-Financeira — Leiautes Gerais, Exclusão de evento v1.5.0
  (ADE Cofis 10/2026): `br/rfb/efinanceira-cad-declarante/schema/anexo-ii-leiautes-gerais-v1-5-0.pdf`,
  páginas 13 a 14, 55 a 57 e 62 a 63.
- XSD oficial: `schema/evtExclusao-v1_5_0.xsd`.
- Manual de Orientação do Usuário da e-Financeira v2.1.2 (ADE Cofis 10/2026), p.25:
  restrições de exclusão; p.62: retificação e exclusão do mesmo evento em lotes
  separados.
- Anexo VI — mensagens de retorno das validações (ADE Cofis 10/2026,
  `br/rfb/e-financeira/schema/anexo-vi-regras-de-validacao.pdf`): MS1081, MS1082, MS1083,
  MS1122.
