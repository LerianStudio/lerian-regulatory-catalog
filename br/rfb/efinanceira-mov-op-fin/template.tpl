{# PROVISÓRIO: o template do evtMovOpFin chega com a tarefa 4.2.3 do plano da movimentação. #}
{# Este esboço só existe porque o validador recusa um documento sem template; ele não #}
{# segue o XSD e não deve ser publicado. #}
<?xml version="1.0" encoding="UTF-8"?>
<eFinanceira xmlns="http://www.eFinanceira.gov.br/schemas/evtMovOpFin/v1_5_0">
{%- for d in declarado %}
  <evtMovOpFin id="ID{{ d.eventId }}">
  </evtMovOpFin>
{%- endfor %}
</eFinanceira>
