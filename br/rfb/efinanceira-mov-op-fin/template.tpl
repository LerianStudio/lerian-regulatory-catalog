{# e-Financeira — evtMovOpFin (Movimento de Operações Financeiras), leiaute v1.5.0. #}
{# Define APENAS a forma de saída, na ordem do XSD. Tamanho, domínio e forma vivem #}
{# no contrato; de onde vem cada valor vive no binding. Elemento opcional vazio é #}
{# omitido (A III: campo não preenchido não é informado). #}
{# UMA ENTREGA POR DECLARADO: cada entrega filha da geração do mês traz uma linha de #}
{# declarado, e o arquivo dela é um <eFinanceira> com um <evtMovOpFin>. As contas vêm #}
{# de dois conjuntos, escritos os dois como <Conta>: primeiro as de que o declarado é #}
{# o titular (ct em d.contaTitular), depois aquelas em que ele é pessoa ligada #}
{# (cv em d.contaVinculado), cada um na ordem do grão; os pagamentos acumulados são #}
{# os da conta (ct.pgtosAcumTitular, cv.pgtosAcumVinculado). Os dois blocos <Conta> #}
{# são o mesmo, com iteradores distintos para o validador conferir cada um, e mudam #}
{# juntos. #}
{# O namespace é o da versão v1_5_0 (MS1018). O anoMesCaixa sai AAAAMM, do mês da #}
{# geração. O Endereco é um, livre, montado das partes do contrato no formato #}
{# "logradouro, número, complemento, bairro/cep/cidade/UF" (as partes opcionais #}
{# ausentes saem com a vírgula delas), com o país do endereço. A conta sai sempre com #}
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
        <EnderecoLivre>{{ d.logradouro }}{% if d.numero %}, {{ d.numero }}{% endif %}{% if d.complemento %}, {{ d.complemento }}{% endif %}{% if d.bairro %}, {{ d.bairro }}{% endif %}/{{ d.cep }}/{{ d.cidade }}/{{ d.uf }}</EnderecoLivre>
        <Pais>{{ d.paisEndereco }}</Pais>
      </Endereco>
    </ideDeclarado>
    <mesCaixa>
      <anoMesCaixa>{{ system.anoMesCaixa|cut:"-" }}</anoMesCaixa>
      <movOpFin>
{%- for ct in d.contaTitular %}
        <Conta>
          <infoConta>
            <Reportavel>
              <Pais>BR</Pais>
            </Reportavel>
            <tpConta>{{ ct.tpConta }}</tpConta>
            <subTpConta>{{ ct.subTpConta }}</subTpConta>
            <tpNumConta>{{ ct.tpNumConta }}</tpNumConta>
            <numConta>{{ ct.numConta }}</numConta>
            <dtAberturaConta>{{ ct.dtAberturaConta }}</dtAberturaConta>
            <formaAberturaConta>{{ ct.formaAberturaConta }}</formaAberturaConta>
{%- if ct.celularAberturaConta %}
            <celularAberturaConta>{{ ct.celularAberturaConta }}</celularAberturaConta>
{%- endif %}
{%- if ct.MACAddressAberturaConta %}
            <MACAddressAberturaConta>{{ ct.MACAddressAberturaConta }}</MACAddressAberturaConta>
{%- endif %}
            <tpRelacaoDeclarado>{{ ct.tpRelacaoDeclarado }}</tpRelacaoDeclarado>
            <NoTitulares>{{ ct.noTitulares }}</NoTitulares>
{%- if ct.dtEncerramentoConta %}
            <dtEncerramentoConta>{{ ct.dtEncerramentoConta }}</dtEncerramentoConta>
{%- endif %}
            <BalancoConta>
              <totCreditos>{{ ct.totCreditos }}</totCreditos>
              <totDebitos>{{ ct.totDebitos }}</totDebitos>
              <totCreditosMesmaTitularidade>{{ ct.totCreditosMesmaTitularidade }}</totCreditosMesmaTitularidade>
              <totDebitosMesmaTitularidade>{{ ct.totDebitosMesmaTitularidade }}</totDebitosMesmaTitularidade>
{%- if ct.vlrUltDia %}
              <vlrUltDia>{{ ct.vlrUltDia }}</vlrUltDia>
{%- endif %}
            </BalancoConta>
{%- for pt in ct.pgtosAcumTitular %}
            <PgtosAcum>
              <tpPgto>{{ pt.tpPgto }}</tpPgto>
              <totPgtosAcum>{{ pt.totPgtosAcum }}</totPgtosAcum>
            </PgtosAcum>
{%- endfor %}
          </infoConta>
        </Conta>
{%- endfor %}
{%- for cv in d.contaVinculado %}
        <Conta>
          <infoConta>
            <Reportavel>
              <Pais>BR</Pais>
            </Reportavel>
            <tpConta>{{ cv.tpConta }}</tpConta>
            <subTpConta>{{ cv.subTpConta }}</subTpConta>
            <tpNumConta>{{ cv.tpNumConta }}</tpNumConta>
            <numConta>{{ cv.numConta }}</numConta>
            <dtAberturaConta>{{ cv.dtAberturaConta }}</dtAberturaConta>
            <formaAberturaConta>{{ cv.formaAberturaConta }}</formaAberturaConta>
{%- if cv.celularAberturaConta %}
            <celularAberturaConta>{{ cv.celularAberturaConta }}</celularAberturaConta>
{%- endif %}
{%- if cv.MACAddressAberturaConta %}
            <MACAddressAberturaConta>{{ cv.MACAddressAberturaConta }}</MACAddressAberturaConta>
{%- endif %}
            <tpRelacaoDeclarado>{{ cv.tpRelacaoDeclarado }}</tpRelacaoDeclarado>
            <NoTitulares>{{ cv.noTitulares }}</NoTitulares>
{%- if cv.dtEncerramentoConta %}
            <dtEncerramentoConta>{{ cv.dtEncerramentoConta }}</dtEncerramentoConta>
{%- endif %}
            <BalancoConta>
              <totCreditos>{{ cv.totCreditos }}</totCreditos>
              <totDebitos>{{ cv.totDebitos }}</totDebitos>
              <totCreditosMesmaTitularidade>{{ cv.totCreditosMesmaTitularidade }}</totCreditosMesmaTitularidade>
              <totDebitosMesmaTitularidade>{{ cv.totDebitosMesmaTitularidade }}</totDebitosMesmaTitularidade>
{%- if cv.vlrUltDia %}
              <vlrUltDia>{{ cv.vlrUltDia }}</vlrUltDia>
{%- endif %}
            </BalancoConta>
{%- for pv in cv.pgtosAcumVinculado %}
            <PgtosAcum>
              <tpPgto>{{ pv.tpPgto }}</tpPgto>
              <totPgtosAcum>{{ pv.totPgtosAcum }}</totPgtosAcum>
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
