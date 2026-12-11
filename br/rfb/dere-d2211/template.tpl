{# DeRE — evtOperFinanc (D-2211, operações de crédito), leiaute v1.4.0, XSD evtOperFinanc-v1_0_0. #}
{# Define APENAS a forma de saída, na ordem do XSD. Tamanho, domínio e formato vivem no contrato; de onde vem cada valor, no binding. #}
{# Um arquivo por adquirente e código de base (filing.splitBy): o conjunto adquirente tem UMA linha em cada geração. #}
{# Sem ds:Signature: o cliente assina cada evento, monta o lote e transmite (schema/README.md). Só o original: finEvt 11. #}
{# chAgrup (MOD II 4.2.1, Tabela 13): raiz, BR, tpInscAdq, a inscrição em 20 posições, codBC, AAAAMM e os dias D1 e D2 reais, #}
{# série 0001 e o dígito verificador (mod11_alnum). D1 e D2 são o primeiro e o último recebimento: as linhas vêm ordenadas por dh_oper. #}
{# id (MS1050): DeRE22111, a raiz do CNPJ em 14 posições e o instante e a sequência que o motor gera (eventId). #}
{# seq é a posição do recebimento, de 001. Decimais com ponto, nas escalas do contrato. Sem cMun, NIF nem moeda estrangeira (knownGaps). #}
<?xml version="1.0" encoding="UTF-8"?>
<DeRE xmlns="http://www.dere.gov.br/schemas/evtOperFinanc/v1_0_0">
{%- if system.finEvt != "11" %}{% fail "D-2211: só o original (finEvt 11) é gerado; devolução e cancelamento esperam o F6" %}{% endif %}
{%- for a in adquirente %}
{%- if a.detOper|length > 999 %}{% fail "D-2211: mais de 999 recebimentos de um adquirente no subperíodo" %}{% endif %}
{%- with first=a.detOper|first last=a.detOper|last doc=a.document|stringformat:"%020s" %}
{%- with d1=first.dh_oper|slice_str:"8:10" d2=last.dh_oper|slice_str:"8:10" ym=system.perApur|replace:"-:" %}
{%- with head=declarante.nrInsc|add:"BR"|add:a.tp_insc_adq|add:doc|add:a.cod_bc|add:ym|add:d1|add:d2|add:"0001" %}
  <evtOperFinanc id="DeRE22111{{ declarante.nrInsc|stringformat:"%014s" }}{{ a.eventId }}">
    <ideEvento>
      <finEvt>11</finEvt>
      <tpAmb>{{ declarante.tpAmb }}</tpAmb>
      <aplicEmi>{{ declarante.aplicEmi }}</aplicEmi>
      <verAplic>{{ declarante.verAplic }}</verAplic>
    </ideEvento>
    <ideContrib>
      <nrInsc>{{ declarante.nrInsc }}</nrInsc>
    </ideContrib>
    <idePeriodo>
      <perApur>{{ system.perApur }}</perApur>
      <subPer>{{ system.subPer }}</subPer>
    </idePeriodo>
    <infoOper>
      <gOper>
        <chAgrup>{{ head }}{{ head|mod11_alnum }}</chAgrup>
        <codBC>{{ a.cod_bc }}</codBC>
        <idePartes>
          <infoAdq>
{%- if a.tp_insc_adq == "2" %}
{%- if a.document|length != 11 %}{% fail "D-2211: CPF do adquirente sem 11 posições" %}{% endif %}
            <CPF>{{ a.document }}</CPF>
{%- else %}
{%- if a.document|length != 14 %}{% fail "D-2211: CNPJ do adquirente sem 14 posições" %}{% endif %}
            <CNPJ>{{ a.document }}</CNPJ>
{%- endif %}
          </infoAdq>
        </idePartes>
        <dadosOper>
{%- for o in a.detOper %}
          <detOper seq="{% with n=forloop.Counter %}{{ n|stringformat:"%03d" }}{% endwith %}">
            <dhOper>{{ o.dh_oper }}</dhOper>
            <qualifOper>
              <indMoedaEstr>0</indMoedaEstr>
            </qualifOper>
            <gBC>
              <vBCApur>{{ o.v_bc_apur }}</vBCApur>
            </gBC>
            <gTributos>
              <vBCTrib>{{ o.v_bc_apur }}</vBCTrib>
              <pIBSMunTrib>{{ o.p_ibs_mun }}</pIBSMunTrib>
              <vIBSMunTrib>{{ o.v_ibs_mun }}</vIBSMunTrib>
              <pIBSUFTrib>{{ o.p_ibs_uf }}</pIBSUFTrib>
              <vIBSUFTrib>{{ o.v_ibs_uf }}</vIBSUFTrib>
              <pCBSTrib>{{ o.p_cbs }}</pCBSTrib>
              <vCBSTrib>{{ o.v_cbs }}</vCBSTrib>
            </gTributos>
          </detOper>
{%- endfor %}
        </dadosOper>
      </gOper>
    </infoOper>
  </evtOperFinanc>
{%- endwith %}
{%- endwith %}
{%- endwith %}
{%- endfor %}
</DeRE>
