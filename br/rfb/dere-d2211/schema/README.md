# Schemas do evtOperFinanc (DeRE D-2211)

| Arquivo | Origem | sha256 |
|---|---|---|
| `evtOperFinanc-v1_0_0.xsd` | Comitê Gestor do IBS e Receita Federal, DeRE, `Arquivos XSD v1.4.0` (`https://cgibs.gov.br/declaracao-de-regimes-especificos-dere`), baixado em 08/12/2026. Disponível na produção restrita; em produção a partir de 01/01/2027 (documento de versões dos XSD de 04/12/2026). Cópia byte a byte: não edite. | `1a82e6fce328be60d4a814890440a200ab164805f54a71d7edd5287b156ac4ca` |
| `xmldsig-core-schema.xsd` | W3C, XML Signature Syntax and Processing, a mesma cópia de `br/rfb/efinanceira-abertura/schema/`. O XSD do evento o importa. | `d102ad3df7664c307e0c2c776ba4a90513b1969974d8a940bae1a77f9f21e15d` |

O leiaute é marcado "Preliminar" pela Receita (Leiautes da DeRE v1.4.0, item 4.3.2). O envelope do lote
(`envioLoteDere-v1_0_1.xsd`, até 50 eventos) é da borda que transmite, não deste documento.

## A assinatura

O XSD oficial exige `ds:Signature` depois de `evtOperFinanc`. O Reporter entrega o evento **sem
assinatura**, como a e-Financeira: o cliente assina cada evento individualmente (XMLDSig enveloped,
RSA-SHA256, certificado ICP-Brasil e-CNPJ, e-PJ, e-CPF, e-PF ou e-Aplicação), monta o lote e transmite.
Um arquivo do Reporter, portanto, não valida contra este XSD tal como está: `tools/test_dere_d2211.py`
o valida contra uma cópia derivada na hora, sem o import e sem o elemento `ds:Signature`.
