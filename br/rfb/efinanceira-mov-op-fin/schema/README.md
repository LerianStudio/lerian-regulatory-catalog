# Schemas do evtMovOpFin

| Arquivo | Origem | sha256 |
|---|---|---|
| `evtMovOpFin-v1_5_0.xsd` | Receita Federal, Portal SPED, e-Financeira › Schemas › ADE Cofis 10/2026 › Eventos (`http://sped.rfb.gov.br/arquivo/download/8208`), baixado em 25/11/2026. Em produção desde 01/09/2026. UTF-8 com BOM, CRLF. Cópia byte a byte: não edite. | `06a4af44c2ccea78513b472695e9f66c270029ce121b056661a8a05e916ff079` |
| `xmldsig-core-schema.xsd` | W3C, XML Signature Syntax and Processing (`https://www.w3.org/TR/xmldsig-core/xmldsig-core-schema.xsd`), a mesma cópia de `br/rfb/efinanceira-cad-declarante/schema/`. O XSD do evento o importa como `../../Comum/xmldsig-core-schema.xsd`. | `d102ad3df7664c307e0c2c776ba4a90513b1969974d8a940bae1a77f9f21e15d` |
| `anexo-iii-movimentacao-financeira-v1-5-0.pdf` | Receita Federal, Portal SPED (`http://sped.rfb.gov.br/arquivo/download/8233`), baixado em 25/11/2026: "Manual e-Financeira v2.1.2 – Anexo III – Leiautes Módulo Movimentação Financeira", ADE Cofis nº 10 de 25/05/2026, leiaute 1.5.0, 91 páginas. Traz o leiaute do evento e a tabela das regras de validação (`REGRA_…`) com a mensagem de cada uma. | `d83182001f695daf0a8bc9725fffb1da2baf947df1536408d940776fabedece2` |

As mensagens de todos os eventos (Anexo VI) e os XSDs de retorno da Receita estão em
`br/rfb/e-financeira/schema/`. As tabelas de códigos que o leiaute cita estão em
`br/rfb/e-financeira/tabelas/`.

Para compilar o XSD com `xmllint`, o import precisa achar o `xmldsig-core-schema.xsd`
em `../../Comum/`: copie os dois para uma pasta temporária nessa forma. Chamado
direto sobre esta pasta, o `xmllint` não acha o import e recusa o `ds:Signature` (o
mesmo vale para os outros eventos da e-Financeira).

## XSD e Anexo III

Onde os dois divergem, o contrato segue o XSD, porque é ele que recusa o arquivo:

- o indicador de declaração própria se chama `inDeclaracaoPropriaCRS` no XSD; o Anexo III
  o escreve `indDeclaracaoPropriaCRS`. Valores: `CRS901` (tem) e `CRS902` (não tem), sem
  padrão;
- a forma de abertura é `formaAberturaConta` no XSD (`FormaAberturaConta` no Anexo) e o
  grupo do movimento é `movOpFin` (`MovOpFin` no resumo do Anexo);
- `Endereco` (1..N) é uma escolha entre `EnderecoLivre` e `EnderecoEstrutura`, com `Pais`
  obrigatório em cada endereço. O Anexo diz `EnderecoLivre` 0-1 e cita um "endereço
  principal em `<ideDeclarado>.<EnderecoLivre>`" que o XSD não tem;
- o `id` do evento tem de 13 a 20 caracteres no XSD e na mensagem MS1066 do Anexo VI; a
  regra `REGRA_VALIDA_FORMACAO_ID` do Anexo III pede exatamente 20 (`ID` + 18 dígitos). O
  contrato escreve 20, que satisfaz os dois;
- `indRetificacao` aceita `1`, `2` e `3` (original, retificação espontânea, retificação a
  pedido), diferente do Fechamento, cujo XSD só aceita `1` e `2`;
- `anoMesCaixa` aceita o mês `13` no pattern (`20([0-9][0-9])(0[1-9]|1[0-3])`). O Anexo
  manda informar a competência 13 no mês em que foi paga; o contrato nunca escreve `13`;
- `celularAberturaConta` tem de 9 a 50 caracteres e `MACAddressAberturaConta` de 12 a 50
  no XSD; o Anexo só dá o máximo;
- `tpPgto` é 1..N dentro de cada `PgtosAcum` no XSD (e 1-N no Anexo), embora a chave do
  grupo seja o próprio `tpPgto`;
- no resumo do Anexo a chave de `Conta` é `tpConta + numConta`, mas `tpConta` fica dentro de
  `infoConta`; a regra MS1102 recusa duas `Conta` com a mesma chave no mesmo evento;
- o Anexo cita mensagens que o Anexo VI não lista: MS0023, MS1004, MS1005, MS1154 e
  MS1163. A tabela abaixo usa o código que o Anexo III dá a cada regra.

O Anexo III diz o que preencher; o Anexo VI só lista as mensagens, sem dizer a que evento
cada uma se aplica. A lista de regras do evento, portanto, vem da tabela de regras do
Anexo III (páginas 71–91), e a mensagem de cada código, do Anexo VI.

## A assinatura

O XSD oficial exige `ds:Signature` dentro de `<eFinanceira>`. O Reporter entrega o
evento **sem assinatura**: assinar (XMLDSig com o e-CNPJ ICP-Brasil do declarante),
montar o lote de até 50 eventos, cifrá-lo e transmiti-lo são da borda que envia o
arquivo à Receita. Um arquivo saído do Reporter, portanto, não valida contra este XSD
tal como está.

A homologação do catálogo (`tools/homologation`) é onde o arquivo gerado é validado
contra uma cópia derivada na hora, sem o elemento `ds:Signature` e sem o import — este
arquivo nunca é alterado, e a cópia não pode divergir dele. Quem valida o arquivo JÁ
ASSINADO usa os dois XSDs desta pasta, com o import apontando para o
`xmldsig-core-schema.xsd`.

Para validar um arquivo do Reporter (sem assinatura) à mão, da raiz do catálogo, com o
`xmllint` instalado:

```bash
python3 -c "import subprocess, sys; sys.path.insert(0, 'tools/homologation'); import homologate as h; x = h.relaxed_schema('br/rfb/efinanceira-mov-op-fin/schema/evtMovOpFin-v1_5_0.xsd'); sys.exit(subprocess.call(['xmllint', '--noout', '--schema', x, sys.argv[1]]))" <arquivo.xml>
```

A cópia sem a assinatura é derivada pela mesma função da homologação
(`relaxed_schema`) numa pasta temporária, que é apagada quando o Python termina: por isso o
`xmllint` roda dentro do mesmo comando. Imprimir o caminho e chamar o `xmllint` depois
não funciona, porque a pasta já não existe. O exemplo escrito à mão
(`tools/homologation/efinanceira/movopfin-amostra/expected/efinanceira-mov-op-fin.txt`)
passa assim.

## Códigos

O Anexo III remete cada código a uma tabela da Receita ou o lista no próprio campo.
As que a Receita publica como tabela (Portal SPED, pasta 1932) estão em
`br/rfb/e-financeira/tabelas/` e são lidas por `tools/tabelas_receita.py`; as demais
são listas do Anexo e do XSD, escritas no contrato como domínio.

| Campo | Fonte | Códigos vigentes | O que a v1 usa |
|---|---|---|---|
| `tpNI` | tabela Tipos de NI (`tipos-ni.txt`) | 1 CPF, 2 CNPJ, 3 NIF PF, 4 NIF PJ, 5 Passaporte, 6 PIS, 7 Identidade Mercosul, 99 Sem NI | `1` e `2` (D7: só residentes no Brasil) |
| `tpRelacaoDeclarado` | tabela Tipos de Relação de Declarado (`tipos-relacao-declarado.txt`) | 1 Titular, 2 Procurador, 3 Representante legal, 4 Intermediado, 5 Beneficiário Final, 6 Doador (BTC), 7 Tomador (BTC) | `1`, `2`, `3` (D5). `4` exige o grupo `Intermediario` (MS1071), que a v1 não escreve |
| `tpConta` | tabela Tipos de Conta (`tipos-conta.txt`) | 1 Depósito, 2 Custódia, 3 Investimento, 4 Seguro (5 Consórcio e 6 Moeda estrangeira saíram de vigência em 2026) | `1` constante (D6) |
| `subTpConta` | tabela Subtipos de Conta (`subtipos-conta.txt`) | do tipo 1: 101 Conta Corrente, 102 Poupança, 103 Caução, 104 Consignação em Pagamento, 105 Pagamento pré-paga, 106 Pagamento pós-paga, 107 Moeda eletrônica, 108 Crédito de capital e empréstimo, 109 Conta Salário, 110 Conta consórcio, 198 FGTS, 199 Demais de depósito | um código de tipo 1: o primeiro dígito tem de ser o `tpConta` (MS1087) |
| `tpNumConta` | tabela Tipos de Número de Conta (`tipos-numero-conta.txt`), também listada no Anexo | OECD601 IBAN, OECD602 OBAN, OECD603 ISIN, OECD604 OSIN, OECD605 Outros, OECD606 Produto específico de moeda eletrônica (desde 01/01/2026) | `OECD602`, ou `OECD606` para moeda eletrônica (só com `tpConta` 1, MS1238) |
| `tpPgto` | tabela Tipos de Pagamento (`tipos-pagamento.txt`), também listada no Anexo | FATCA501–504, CRS501–504, 999 Não existem pagamentos | `999` com `0,00` (D6; MS1039 recusa `999` com valor) |
| `formaAberturaConta` | Anexo III e XSD (não há tabela) | 1 Presencial, 2 Virtual | escolha do cliente, padrão sugerido `2` (D6) |
| `inDeclaracaoPropriaCRS` | Anexo III e XSD (não há tabela) | CRS901 tem declaração própria, CRS902 não tem | escolha do cliente, sem padrão (D6) |
| `indRetificacao` | Anexo III e XSD | 1 original, 2 retificação espontânea, 3 retificação a pedido | os três |
| `Pais` (endereço, `Reportavel`) | tabela Países (`paises.txt`) | ISO 3166-1 alfa-2 | `BR` (D7) |
| `tpEndereco` | tabela Tipos de Endereço (`tipos-endereco.txt`) | OECD301–OECD305 | opcional |

O de/para do tipo de conta do Midaz para o subtipo não sai de um palpite pelo número
(`DEPOSIT` → 105, `SAVINGS` → 106, `PAYMENT` → 107, investimento → 109 estaria errado em
todas as linhas). Pela tabela vigente:

- 105 é a conta de pagamento pré-paga e 106 a pós-paga; 107 é a conta em moeda eletrônica;
  109 é a conta salário;
- a conta corrente é 101 e a poupança 102, e para esses dois subtipos o `numConta` tem a
  máscara `agência (4 ou 5 dígitos, sem DV)|operação (3 ou 4 dígitos, ou vazio)|conta
  (até 13 caracteres, com DV)` (MS1040);
- investimento é `tpConta` 3 (subtipos 3xx), que a v1 não declara: com `tpConta` 1
  constante, `INVESTMENT` e `OTHER_FINANCIAL_INVESTMENTS` não têm subtipo válido.

O de/para do contrato parte destes códigos; qual subtipo uma conta de
pagamento pré-paga de uma IP recebe (105, ou 107 por ser moeda eletrônica, com
`tpNumConta` OECD606) é escolha a registrar no manual.

## Regras da Receita

Todas as regras do Anexo III que valem para o `evtMovOpFin`, com o código da mensagem.
A coluna "Onde" diz quem responde por ela:

- **contrato** — o contrato ou o template fixa por linha (domínio, obrigatório, formato,
  regra);
- **v1** — fora do escopo da versão 1.0 (CRS/FATCA, câmbio, medida judicial, fundo,
  intermediário, proprietários, outros nomes, moeda): o grupo não é escrito ou o domínio
  não tem o código, e a regra não tem como disparar;
- **Receita** — depende da base da Receita ou de outro evento: vira `knownGap` ou aviso
  (`warnWhen`);
- **borda** — é da etapa que assina e transmite.

| Regra | Mensagem | O que confere | Onde |
|---|---|---|---|
| `REGRA_VERSAO_LEIAUTE` | MS1018 | a versão do namespace é aceita | contrato (o template escreve `v1_5_0`) |
| `REGRA_MESMO_IDENTIFICADOR` | MS1006 | a retificação tem a mesma chave e o mesmo tipo do original | Receita (a retificação do Reporter é da mesma entrega filha) |
| `REGRA_VALIDA_CHAVE_EVENTO` | MS0023 | não há original ativo com a mesma chave (`cnpjDeclarante + tpNI + NIDeclarado + anoMesCaixa`) | Receita (o Reporter recusa a segunda original do período) |
| `REGRA_VERIFICA_ABERTURA_OP_FIN` | MS1047 | há e-Financeira aberta com Operações Financeiras para o mês, e sem o fechamento delas | Receita (aviso de abertura ausente e de fechamento aceito) |
| `REGRA_VALIDA_CHAVE_ACESSO` | MS1001 | o `id` é único na base nacional, por declarante e tipo | Receita |
| `REGRA_VALIDA_FORMACAO_ID` | MS1066 | `id` = `ID` + 18 dígitos | contrato |
| `REGRA_OBRIGATORIO_NR_ULTIMO_RECIBO` | MS1005 | `nrRecibo` obrigatório com `indRetificacao` 2 ou 3 | contrato |
| `REGRA_VALIDA_NR_RECIBO` | MS1004 | o recibo existe, ativo, do mesmo tipo e declarante | Receita |
| `REGRA_VALIDA_TIPO_AMBIENTE` | MS1163 | produção só recebe `tpAmb` 1 | borda |
| `REGRA_VALIDA_CNPJ` | MS1002 | dígito verificador do CNPJ | Receita (dígito verificador: lacuna, o motor não confere) |
| `REGRA_VALIDA_TP_DECLARADO` | MS1116, MS1187, MS1188 | combinação de `tpDeclarado` FATCA/CRS | v1 |
| `REGRA_EXISTE_TIPO_NI` | MS2003 | `tpNI` na tabela | contrato |
| `REGRA_VALIDA_NI_MERCOSUL` | MS1128 | `tpNI` 7 só sem `Conta` | v1 |
| `REGRA_SEM_NI` | MS1129 | `tpNI` 99 só para FFI não participante | v1 |
| `REGRA_EXISTE_TIPO_DECLARADO` | MS2012 | `tpDeclarado` na tabela | v1 |
| `REGRA_OBRIGATORIO_TP_DECLARADO` | MS1035, MS1114, MS1115 | `tpDeclarado` quando há conta reportável fora do BR | v1 |
| `REGRA_VALIDA_NI` | MS1057, MS1002, MS1067, MS1130 | CPF/CNPJ válidos; NIF e "SEMNI" | Receita (dígito verificador); o resto, v1 |
| `REGRA_VALIDA_CPF` | MS1057 | dígito verificador do CPF | Receita (dígito verificador) |
| `REGRA_OBRIGATORIO_NIF` | MS1100 | grupo `NIF` com `tpNI` 3 ou 4 | v1 |
| `REGRA_VALIDA_CHAVE` | MS1102 | nenhuma tag repetida com a mesma chave (`Conta`: `tpConta + numConta`; `PgtosAcum`: `tpPgto`; `Reportavel`: `Pais`) | contrato |
| `REGRA_VALIDA_NIF_US` | MS1165, MS1184 | NIF US de declarado ou proprietário reportável aos EUA | v1 |
| `REGRA_VALIDA_PAIS_RESID_NIF` | MS1174, MS1175, MS1185, MS1186 | residência e NIF do país reportável | v1 |
| `REGRA_VALIDA_MASCARA_NIF_US` | MS1167 | máscara do NIF US | v1 |
| `REGRA_VALIDA_NIF` | MS1233 | NIF sem padrão repetido ou sequencial | v1 |
| `REGRA_EXISTE_PAIS` | MS2004 | país na tabela | contrato |
| `REGRA_EXISTE_TIPO_NOME` | MS2021 | tipo de nome na tabela | contrato (`tpNomeDeclarado`, opcional) |
| `REGRA_VALIDA_NOME_PF` | MS1176 | `NomeOutros` de pessoa física usa `NomePF` | v1 |
| `REGRA_VALIDA_NOME_PJ` | MS1177 | `NomeOutros` de pessoa jurídica usa `NomePJ` | v1 |
| `REGRA_VALIDA_DATANASC` | MS1178 | data de nascimento depois de 01/01/1900 e antes de hoje | contrato (o limite de baixo; "antes de hoje", a Receita) |
| `REGRA_OBRIGATORIO_DATANASC` | MS1214 | nascimento obrigatório com conta reportável fora do BR | v1 |
| `REGRA_OBRIGATORIO_ENDERECO` | MS1109 | endereço do titular | contrato (o XSD já exige `Endereco`) |
| `REGRA_EXISTE_TP_ENDERECO` | MS2022 | tipo de endereço na tabela | contrato |
| `REGRA_VALIDA_PROPRIETARIOS` | MS1110, MS1111 | `Proprietarios` só com conta e nunca para PF | v1 |
| `REGRA_VALIDA_TIPO_PROPRIETARIO` | MS1179, MS1180 | `tpProprietario` conforme `tpDeclarado` | v1 |
| `REGRA_EXISTE_TIPO_PROPRIETARIO` | MS2016 | tipo de proprietário na tabela | v1 |
| `REGRA_VALIDA_REPORTAVEL_PROPRIETARIO` | MS1106 | proprietário reportável só para país de alguma conta | v1 |
| `REGRA_OBRIGATORIO_DATANASC_PROP` | MS1219 | nascimento do proprietário reportável | v1 |
| `REGRA_VALIDA_PERIODO` | MS1043 | `anoMesCaixa` dentro de `dtInicio`–`dtFim` da Abertura | Receita (aviso de abertura ausente) |
| `REGRA_OBRIGATORIO_CONTA_CAMBIO` | MS1103 | ao menos uma `Conta` ou `Cambio` | contrato (declarado sem conta não sai) |
| `REGRA_VALIDA_CASSACAO_MED_JUD` | MS1056 | cassação depois da concessão | v1 |
| `REGRA_OBRIGATORIO_INFO_CONTA` | MS1058, MS1059 | `infoConta` obrigatório sem medida judicial vigente | contrato (`infoConta` sempre) |
| `REGRA_PREENCHIMENTO_FUNDO` | MS1036, MS1126 | `Fundo` só e sempre para os subtipos 301–303 | v1 |
| `REGRA_VALIDA_REPORTAVEL_GIIN` | MS1068 | conta reportável aos EUA exige GIIN do declarante | v1 |
| `REGRA_VALIDA_REPORTAVEL_GIIN_FUNDO` | MS1120 | fundo reportável aos EUA exige GIIN do fundo | v1 |
| `REGRA_VALIDA_REPORTAVEL_CATEGORIA_DECLARANTE_MOF` | MS1169 | categoria do declarante com conta reportável aos EUA | v1 |
| `REGRA_VALIDA_REPORTAVEL_CATEGORIA_PATROCINADOR_MOF` | MS1171 | categoria do patrocinador com fundo reportável aos EUA | v1 |
| `REGRA_VALIDA_PAIS_REPORTAVEL` | MS1220, MS1221 | reportável fora do BR só para declarante CRS/FATCA | v1 |
| `REGRA_AVISO_CONTA_REPORTAVEL` | MS1218, MS1230 | aviso: residência no exterior sem conta reportável para lá | v1 |
| `REGRA_VALIDA_REPORTAVEL_TIPO_RELACAO_DECLARADO` | MS1236 | reportável fora do BR só para o titular | v1 |
| `REGRA_EXISTE_TP_CONTA` | MS2009 | `tpConta` na tabela | contrato |
| `REGRA_EXISTE_SUBTP_CONTA` | MS2014 | `subTpConta` na tabela | contrato |
| `REGRA_VALIDA_SUBTP_CONTA` | MS1087 | o primeiro dígito do subtipo é o `tpConta` | contrato |
| `REGRA_EXISTE_TP_NUM_CONTA` | MS2018 | `tpNumConta` na tabela | contrato |
| `REGRA_VALIDA_FORMATO_NUM_CONTA` | MS1040, MS1041 | IBAN com OECD601; máscara agência\|operação\|conta nos subtipos 101 e 102 | contrato |
| `REGRA_OBRIGATORIO_CELULAR_MACADDRESS` | MS1222 | celular ou MAC na conta de depósito aberta de forma virtual a partir de 01/01/2027 | Receita (o cliente aponta o campo no mapeamento; o contrato não confere a combinação) |
| `REGRA_EXISTE_TP_RELACAO_DECLARADO` | MS2017 | tipo de relação na tabela | contrato |
| `REGRA_VALIDA_MOEDA` | MS1154 | moeda na tabela | v1 (moeda omitida) |
| `REGRA_VERIFICA_TP_RELACAO_DECLARADO` | MS1071 | relação 4 exige `Intermediario` | contrato (o domínio não tem o `4`) |
| `REGRA_VERIFICA_GIIN_NI` | MS1085 | intermediário com GIIN ou NI | v1 |
| `REGRA_VALIDA_INTERMEDIARIO` | MS1065 | intermediário cadastrado | v1 |
| `REGRA_VALIDA_TITULARES_CONTA` | MS1070 | `NoTitulares` maior que zero | contrato |
| `REGRA_VALIDA_DATA_ENCERRAMENTO_CONTA` | MS1107 | encerramento no mês de `anoMesCaixa` | Receita (o mapeamento de referência só lê as encerradas no mês; o contrato não compara a data com o mês) |
| `REGRA_VALIDA_FUNDO` | MS1037 | fundo com cadastro de patrocinado ativo | v1 |
| `REGRA_VALIDA_GIIN_SP_FUNDOS_REPORTAVEIS_US` | MS1164 | GIIN tipo SP para fundo reportável aos EUA | v1 |
| `REGRA_VALIDA_TOT_CREDITOS_TITULAR` | MS1072 | `totCreditosMesmaTitularidade` ≤ `totCreditos` | Receita (o motor não compara dois campos; o mapeamento tira um do outro) |
| `REGRA_VALIDA_TOT_DEBITOS_TITULAR` | MS1073 | `totDebitosMesmaTitularidade` ≤ `totDebitos` | Receita (o motor não compara dois campos; o mapeamento tira um do outro) |
| `REGRA_OBRIGATORIO_VLR_ULT_DIA` | MS1108 | `vlrUltDia` em dezembro e no mês do encerramento | contrato apaga o saldo nos outros meses; obrigatório nesses, a Receita (o mapeamento de referência o calcula sempre) |
| `REGRA_VALIDA_TP_PGTO` | MS1039, MS1114, MS1115, MS1116 | `999` só com total zero; tipos FATCA/CRS conforme a conta reportável | contrato (`999`/`0,00`) |
| `REGRA_EXISTE_TP_PGTO` | MS2010 | tipo de pagamento na tabela | contrato |
| `REGRA_VALIDA_TP_NUM_CONTA_DIN_ELETRONICO` | MS1238 | OECD606 só com `tpConta` 1 | contrato |
| `REGRA_VALIDA_TP_NUM_CONTA_SEGURO` | MS1241 | conta de seguro usa OECD605 | v1 (`tpConta` 4 não é usado) |
| `REGRA_VALIDA_IBAN_TP_CONTA` | MS1239 | OECD601 só com `tpConta` 1 | v1 (o domínio não tem OECD601) |
| `REGRA_VALIDA_TP_PART_SOCIETARIA_CONTA` | MS1240 | participação societária só com `tpConta` 3 | v1 |
| `REGRA_VALIDA_TP_PGTO_CONTA_DEPOSITO` | MS1242 | pagamento em conta de depósito é juros | v1 (sem pagamento, D6) |
| `REGRA_VALIDA_TP_PGTO_CONTA_SEGURO` | MS1244 | pagamento em conta de seguro | v1 |
| `REGRA_VALIDA_TP_PGTO_CONTA_INVEST` | MS1243 | pagamento em conta de investimento | v1 |
| `REGRA_EXISTE_TIPO_PART_SOCIETARIA` | MS2024 | tipo de participação societária na tabela (citada no leiaute, sem linha na tabela de regras) | v1 |

São 77 regras: 24 do contrato, 39 que a v1 não dispara, 13 da Receita e 1 da borda. O
manual (`manual.md`) diz, em "O que o Reporter confere" e "O que o Reporter não confere",
o que cada uma significa para quem gera.

Mensagens do Anexo VI que valem para qualquer evento e são da borda: certificado e
assinatura (MS0003–MS0007, MS0013–MS0017, MS1208), lote e criptografia (MS0027, MS0028,
MS0040–MS0044, MS1182, MS1197), prazo de cinco anos para enviar (MS1211) e as de consulta
(MS3000–MS3011).

Fora do evento, mas citadas pelas decisões:

- MS1213 não é regra do `evtMovOpFin`: é a recusa do `evtMovOpFinAnual`, descontinuado em
  01/08/2024 (os dados anuais vão no movimento mensal);
- MS1083 recusa excluir um Fechamento ou uma Exclusão (é do `evtExclusao`);
- para o Fechamento 1.1: MS1105 (o Fechamento lista todos os meses com movimento), MS1227 e
  MS1228 (o indicador de fechamento de Operações Financeiras é 0 sem movimento no semestre e
  1 com movimento) e MS1194 (a retificação mantém o semestre).

Duas leituras que divergem do que as decisões registraram, para o manual:

- **o fechamento já aceito** é recusado pela MS1047, não pela MS1043: a
  `REGRA_VERIFICA_ABERTURA_OP_FIN` exige a e-Financeira aberta "sem o fechamento referente a
  Operações Financeiras". A MS1043 é o mês fora do período da Abertura;
- **o saldo `vlrUltDia`** é, pelo Anexo, o do último dia útil do ano (dezembro) ou o do dia
  útil imediatamente anterior ao encerramento (IN RFB 1571/2015, art. 5º, § 2º). As decisões
  usam o saldo do fim do mês, cortado em `closed_at`.
