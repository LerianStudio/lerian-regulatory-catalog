{# SCR Documento 3026 - Dados Individualizados Complementares de Risco de Crédito. #}
{# Define a forma de saída. Formato, domínio e grão vivem no contrato; de onde vem cada valor vive no binding. #}
{# Aninhamento Doc3026 > CongEcon > Part: conferido em schema/scr3026.201112.xml. DtBase é o parâmetro, sempre dezembro. #}
{# Part Cd: o participante PJ leva a raiz do CNPJ e o PF leva o CPF inteiro (L l.20). #}
<?xml version="1.0" encoding="UTF-8"?>
<Doc3026 DtBase="{{ system.dataBase }}" CNPJ="{{ Doc3026.cnpj8 }}">
{%- for cong in CongEcon %}
  <CongEcon Cd="{{ cong.code }}">
{%- for p in cong.Part %}
    <Part Cd="{% if p.Tp == "2" %}{{ p.cnpjRoot }}{% else %}{{ p.document }}{% endif %}" Tp="{{ p.Tp }}"/>
{%- endfor %}
  </CongEcon>
{%- endfor %}
</Doc3026>
