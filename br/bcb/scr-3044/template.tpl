{% comment %}SCR Documento 3044 - eventos de crédito em JSON (I §5, §B). Uma operacoes por operação que a comparação deixa no arquivo.
   envia3050 sai "N" e class3050 nunca sai: a SCD não entrega o 3050 e class3050 é vedado (I §B.1, §C, T07).
   dataHoraRemessa é o ate às 23:59:59: maior ou igual a toda dataSaldoDevedor (I T01), sem depender da hora da geração.
   A exclusão (acao 2) leva só data (I B01): a cessão leva também cdCessionario, e valor e tpMotivo não saem.{% endcomment %}{
  "cnpjIF": "{{ Doc3044.cnpj8 }}",
  "dataHoraRemessa": "{{ system.ate }} 23:59:59",
  "envia3050": "N",
  "operacoes": [
{%- for op in operacoes %}
    {
      "acao": {{ op.acao }},
      "ipoc": "{% autoescape off %}{{ op.ipoc|replace:"\\:\\\\" }}{% endautoescape %}",
      "saldoDevedor": {{ op.saldoDevedor }},
      "dataSaldoDevedor": "{{ op.dataSaldoDevedor }}",
      "atraso": "{{ op.atraso }}"
{%- if op.pagamentos %},
      "pagamentos": [
{%- for p in op.pagamentos %}
        {
          "acao": {{ p.acao }}
{%- if p.acao != "2" and p.tpMotivo %},
          "tpMotivo": "{{ p.tpMotivo }}"
{%- endif %},
          "data": "{{ p.event_date }}"
{%- if p.acao != "2" %},
          "valor": {{ p.valor }}
{%- endif %}
        }{% if not forloop.Last %},{% endif %}
{%- endfor %}
      ]
{%- endif %}
{%- if op.concessoes %},
      "concessoes": [
{%- for c in op.concessoes %}
        {
          "acao": {{ c.acao }}
{%- if c.acao != "2" and c.tpMotivo %},
          "tpMotivo": "{{ c.tpMotivo }}"
{%- endif %},
          "data": "{{ c.event_date }}"
{%- if c.acao != "2" %},
          "valor": {{ c.valor }}
{%- endif %}
        }{% if not forloop.Last %},{% endif %}
{%- endfor %}
      ]
{%- endif %}
{%- if op.cessoes %},
      "cessoes": [
{%- for s in op.cessoes %}
        {
          "acao": {{ s.acao }},
          "data": "{{ s.event_date }}",
          "cdCessionario": "{{ s.cdCessionario }}"
{%- if s.acao != "2" %},
          "valor": {{ s.valor }}
{%- endif %}
        }{% if not forloop.Last %},{% endif %}
{%- endfor %}
      ]
{%- endif %}
{%- if op.aquisicoes %},
      "aquisicoes": [
{%- for q in op.aquisicoes %}
        {
          "acao": {{ q.acao }},
          "data": "{{ q.event_date }}"
{%- if q.acao != "2" %},
          "cdCedente": "{{ q.cdCedente }}",
          "valor": {{ q.valor }}
{%- endif %}
        }{% if not forloop.Last %},{% endif %}
{%- endfor %}
      ]
{%- endif %}
    }{% if not forloop.Last %},{% endif %}
{%- endfor %}
  ]
}
