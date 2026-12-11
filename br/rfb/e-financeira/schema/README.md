# Schemas e mensagens comuns da e-Financeira

O que vale para todos os eventos da e-Financeira e não é de um documento só: os XSDs
do retorno que a Receita devolve e o Anexo VI, com as mensagens das validações.
Nenhum contrato os usa. Os XSDs de retorno servem à homologação
(`tools/homologation`), que monta um retorno da Receita para os eventos gerados e o
confere contra eles antes de importá-lo no Reporter. Esta pasta não vai no pacote de
uma release: `br/rfb/e-financeira/` não é um documento do `catalog.yaml`.

| Arquivo | Origem | sha256 |
|---|---|---|
| `retornoEvento-v1_5_0.xsd` | Receita Federal, Portal SPED, e-Financeira › Schemas (`http://sped.rfb.gov.br/arquivo/download/8211`), baixado em 25/11/2026. UTF-8 sem BOM, CRLF. O retorno de um evento: recepção, `status` (`cdRetorno`, ocorrências) e `dadosReciboEntrega/numeroRecibo`. Cópia byte a byte: não edite. | `e6e63ef2a01b79a507132947846d0ee5a0432e3e3017a1b3175d63b446cf6069` |
| `retornoLoteEventosAssincrono-v1_1_0.xsd` | Receita Federal, Portal SPED, e-Financeira › Schemas (`http://sped.rfb.gov.br/arquivo/download/8226`), baixado em 25/11/2026. UTF-8 com BOM, CRLF. O retorno de um lote assíncrono: até 50 `retornoEventos/evento`, cada um com o `retornoEvento` dentro (`xs:any`, não validado por este XSD). Cópia byte a byte: não edite. | `65aa379596e2db022cb33df1f7d891370d92e27d69a35d820f535675d93b58e8` |
| `xmldsig-core-schema.xsd` | W3C, XML Signature Syntax and Processing (`https://www.w3.org/TR/xmldsig-core/xmldsig-core-schema.xsd`), a mesma cópia de `br/rfb/efinanceira-cad-declarante/schema/`. Os dois XSDs de retorno o importam como `../comum/xmldsig-core-schema.xsd` (minúsculo; os dos eventos usam `../../Comum/`). | `d102ad3df7664c307e0c2c776ba4a90513b1969974d8a940bae1a77f9f21e15d` |
| `anexo-vi-regras-de-validacao.pdf` | Receita Federal, Portal SPED (`http://sped.rfb.gov.br/arquivo/download/8235`), baixado em 25/11/2026: "Manual e-Financeira v2.1.2 – Anexo VI – Regras de Validação e Mensagens do Sistema", ADE Cofis nº 10 de 25/05/2026, 16 páginas. | `8eead3b14ec586ed390c5f3ec17686c5b2ad848d8de52b2b921950be7cb35e14` |

## O retorno do lote

A versão 1_1_0 do `retornoLoteEventosAssincrono` escreve o `cnpjDeclarante` como CNPJ
alfanumérico (`[0-9A-Z]{14}`), e o namespace termina em `/v1_1_0`. Os dois retornos
assinam (`ds:Signature` obrigatório): quem confere um retorno sem assinatura usa uma
cópia derivada sem o elemento, como a homologação faz com os eventos.

## O Anexo VI

O Anexo VI lista as mensagens (`MSxxxx`) sem dizer a que evento cada uma se aplica. Quais
regras valem para um evento, e com qual mensagem, está no leiaute do evento: a tabela de
regras do Anexo II (CadDeclarante, Abertura, Fechamento, Exclusões) ou do Anexo III
(Movimento de Operações Financeiras). A lista do `evtMovOpFin` está em
`br/rfb/efinanceira-mov-op-fin/schema/README.md`.

Os anexos citam mensagens que o Anexo VI não traz (MS0023, MS1004, MS1005, MS1154,
MS1163), e a MS1066 diz "entre 13 e 20 caracteres" onde a regra do Anexo III diz 20.
