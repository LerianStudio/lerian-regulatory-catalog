{# e-Financeira — evtMovOpFin (Movimento de Operações Financeiras), leiaute v1.5.0. #}
{# Define APENAS a forma de saída, na ordem do XSD. Tamanho, domínio e forma vivem #}
{# no contrato; de onde vem cada valor vive no binding. Elemento opcional vazio é #}
{# omitido (A III: campo não preenchido não é informado). #}
{# UMA ENTREGA POR DECLARADO: cada entrega filha da geração do mês traz uma linha de #}
{# declarado, e o arquivo dela é um <eFinanceira> com um <evtMovOpFin>. As contas são #}
{# as da linha (d.conta), na ordem do grão, e os pagamentos acumulados, os da conta #}
{# (c.pgtosAcum). #}
{# O namespace é o da versão v1_5_0 (MS1018). O anoMesCaixa sai AAAAMM, do mês da #}
{# geração. O Endereco é um, livre, com o país do endereço. A conta sai sempre com #}
{# infoConta (MS1058, MS1059): sem MedJudic. Reportavel é BR (D7: só residentes no #}
{# Brasil). O vlrUltDia sai só quando presente: o contrato o apaga fora de dezembro e #}
{# do mês do encerramento. Fora da v1: os grupos do CRS e do FATCA, Cambio, moeda, #}
{# Intermediario e Fundo. Os campos que só pareiam as linhas ou alimentam as regras #}
{# (tpNI e NI da conta e dos pagamentos, numConta dos pagamentos, titularNI e #}
{# titularTpNI) não vão ao arquivo. Sem ds:Signature: a borda que transmite o arquivo #}
{# o assina. O id é "ID" + os 18 dígitos que o motor gera. #}
<?xml version="1.0" encoding="UTF-8"?>
<eFinanceira xmlns="http://www.eFinanceira.gov.br/schemas/evtMovOpFin/v1_5_0">
{%- for d in declarado %}
  <evtMovOpFin id="ID{{ d.eventId }}">
    <ideEvento>
      <indRetificacao>{{ system.indRetificacao }}</indRetificacao>
{%- if system.nrRecibo %}
      <nrRecibo>{{ system.nrRecibo }}</nrRecibo>
{%- endif %}
      <tpAmb>{{ d.tpAmb }}</tpAmb>
      <aplicEmi>{{ d.aplicEmi }}</aplicEmi>
      <verAplic>{{ d.verAplic }}</verAplic>
    </ideEvento>
    <ideDeclarante>
      <cnpjDeclarante>{{ d.cnpjDeclarante }}</cnpjDeclarante>
    </ideDeclarante>
    <ideDeclarado>
      <tpNI>{{ d.tpNI }}</tpNI>
      <NIDeclarado>{{ d.NI }}</NIDeclarado>
      <inDeclaracaoPropriaCRS>{{ d.inDeclaracaoPropriaCRS }}</inDeclaracaoPropriaCRS>
      <NomeDeclarado>{{ d.nome }}</NomeDeclarado>
{%- if d.dataNasc %}
      <DataNasc>{{ d.dataNasc }}</DataNasc>
{%- endif %}
      <Endereco>
{%- if d.tpEndereco %}
        <tpEndereco>{{ d.tpEndereco }}</tpEndereco>
{%- endif %}
        <EnderecoLivre>{{ d.enderecoLivre }}</EnderecoLivre>
        <Pais>{{ d.paisEndereco }}</Pais>
      </Endereco>
    </ideDeclarado>
    <mesCaixa>
      <anoMesCaixa>{{ system.anoMesCaixa|cut:"-" }}</anoMesCaixa>
      <movOpFin>
{%- for c in d.conta %}
        <Conta>
          <infoConta>
            <Reportavel>
              <Pais>BR</Pais>
            </Reportavel>
            <tpConta>{{ c.tpConta }}</tpConta>
            <subTpConta>{{ c.subTpConta }}</subTpConta>
            <tpNumConta>{{ c.tpNumConta }}</tpNumConta>
            <numConta>{{ c.numConta }}</numConta>
            <dtAberturaConta>{{ c.dtAberturaConta }}</dtAberturaConta>
            <formaAberturaConta>{{ c.formaAberturaConta }}</formaAberturaConta>
{%- if c.celularAberturaConta %}
            <celularAberturaConta>{{ c.celularAberturaConta }}</celularAberturaConta>
{%- endif %}
{%- if c.MACAddressAberturaConta %}
            <MACAddressAberturaConta>{{ c.MACAddressAberturaConta }}</MACAddressAberturaConta>
{%- endif %}
            <tpRelacaoDeclarado>{{ c.tpRelacaoDeclarado }}</tpRelacaoDeclarado>
            <NoTitulares>{{ c.noTitulares }}</NoTitulares>
{%- if c.dtEncerramentoConta %}
            <dtEncerramentoConta>{{ c.dtEncerramentoConta }}</dtEncerramentoConta>
{%- endif %}
            <BalancoConta>
              <totCreditos>{{ c.totCreditos }}</totCreditos>
              <totDebitos>{{ c.totDebitos }}</totDebitos>
              <totCreditosMesmaTitularidade>{{ c.totCreditosMesmaTitularidade }}</totCreditosMesmaTitularidade>
              <totDebitosMesmaTitularidade>{{ c.totDebitosMesmaTitularidade }}</totDebitosMesmaTitularidade>
{%- if c.vlrUltDia %}
              <vlrUltDia>{{ c.vlrUltDia }}</vlrUltDia>
{%- endif %}
            </BalancoConta>
{%- for p in c.pgtosAcum %}
            <PgtosAcum>
              <tpPgto>{{ p.tpPgto }}</tpPgto>
              <totPgtosAcum>{{ p.totPgtosAcum }}</totPgtosAcum>
            </PgtosAcum>
{%- endfor %}
          </infoConta>
        </Conta>
{%- endfor %}
      </movOpFin>
    </mesCaixa>
  </evtMovOpFin>
{%- endfor %}
</eFinanceira>
