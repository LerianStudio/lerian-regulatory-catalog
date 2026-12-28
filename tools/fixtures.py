#!/usr/bin/env python3
# Copyright (c) 2026 Lerian Studio Ltd.
# Use of this source code is governed by the Elastic License 2.0
# that can be found in the LICENSE file.
"""Catálogo de fixtures para a suíte do validador.

Constrói, num diretório temporário, um catálogo MÍNIMO E VÁLIDO que exercita todas
as construções do formato. Cada prova de mutação parte daqui, quebra uma coisa e
espera a reprovação correspondente.

Oito documentos, porque as construções são mutuamente exclusivas num só:

  doc-plano      conjunto ABERTO de linhas (o balancete): grain, consulta agregada,
                 natureza pela tabela de prefixo. É a forma do 4010/4016.
  doc-fechado    conjunto FECHADO (o 4111): rowSet vindo do catálogo, byRowClass com
                 pendência declarada, generatable: false.
  doc-hierarquia hierarquia (o DIMP): childOf, parentMatch, consulta composta,
                 junte de consulta, derive.
  doc-janelas    conjunto fechado cujas classes leem consultas diferentes.
  doc-split      uma entrega por linha do conjunto dividido (filing.splitBy), com o
                 identificador do evento gerado nela (filing.eventId), as regras que
                 escrevem valores (setUnless) e mantêm linhas (keepWhen), e os avisos
                 (warnWhen) nas três formas.
  doc-semestral  parâmetros derivados das entregas de outros documentos (fromFilings):
                 por haver entrega no semestre, e pelo campo de um singleton. É
                 entregue como um zip de um arquivo (filing.archive), com um conjunto que só
                 sai vazio quando o mapeamento o declara (emptyOnlyWhenDeclared).
  doc-exclusao   a entrega que exclui outra (filing.excludes), pelo recibo dela.
  doc-compara    comparação com a entrega aceita (compare): marca de ação por linha
                 (change), exclusão pela ausência ou por condição, newestBy.

São fixtures, não documentos reais: os nomes e códigos são inventados de propósito,
para ninguém confundir com contrato curado nem copiar daqui para o catálogo.
"""

from __future__ import annotations

import hashlib
from copy import deepcopy
from pathlib import Path

import yaml

import gemeos

APIV = "reporter.lerian.io/v1alpha1"


def _meta(doc_id: str, doc: str, **extra) -> dict:
    meta = {
        "id": doc_id,
        "country": "ZZ",
        "regulator": "FIXTURE",
        "document": doc,
        "title": f"Fixture {doc}",
        "version": "1.0.0",
        "status": "draft",
        "output": "xml",
        "appliesTo": {"institutionTypes": ["IP"]},
        "periodicity": "monthly",
        "sourceOfTruth": {"layoutManual": "https://example.invalid/leiaute", "schema": "schema/leiaute.txt"},
    }
    meta["sourceOfTruth"].update(extra.pop("sourceOfTruth", {}))
    meta.update(extra)
    return meta


# ---------------------------------------------------------------------------
# doc-plano — conjunto aberto (forma do 4010/4016)
# ---------------------------------------------------------------------------

PLANO_CONTRACT = {
    "apiVersion": APIV,
    "kind": "DocumentContract",
    "metadata": _meta("zz.fixture.plano", "PLANO"),
    "parameters": [
        {"name": "dataBase", "type": "month", "required": True, "allowedMonths": ["06", "12"],
         "closed": True, "maxMonthsBack": 24, "description": "Competência."},
        {"name": "tipoRemessa", "type": "string", "required": True, "default": "I", "domain": ["I", "S"],
         "description": "Remessa."},
    ],
    "filing": {"period": ["dataBase"], "approve": "newest", "allowEmpty": False, "validator": "bcb-fixture",
               "remittance": {"parameter": "tipoRemessa", "original": "I", "replacement": "S"}},
    "datasets": [
        {"name": "institution", "description": "Declarante.", "grain": "singleton",
         "fields": [{"name": "cnpj", "type": "string", "length": 14, "required": True,
                     "normalize": "alphanumeric", "checkDigit": "cnpj", "identifiesInstitution": True,
                     "description": "CNPJ."},
                    {"name": "cnpj8", "type": "string", "length": 8, "required": True, "prefixOf": "cnpj",
                     "pattern": "^[A-Za-z0-9]{8}$", "description": "Raiz do CNPJ."},
                    {"name": "abertura", "type": "date", "required": False, "notAfter": "primeiraConta",
                     "description": "Abertura."},
                    {"name": "primeiraConta", "type": "date", "required": False, "description": "Primeira conta."}]},
        {"name": "saldos", "description": "Saldo por rubrica.", "grain": ["codigo"], "nonEmpty": True,
         # O dígito verificador das contas-mãe é calculado pelos pesos: sem eles o motor
         # não soletra as linhas de cima (readOpenHierarchy).
         "hierarchy": {"levels": [1, 1, 1, 2, 2, 2], "checkDigit": 1,
                       "checkDigitWeights": [9, 3, 7, 9, 3, 7, 9, 3, 7], "checkDigitModulus": 10},
         "consolidation": {"key": ["codigo"], "whenKeyRepeats": "combine",
                           "columns": {"valor": "sum", "naturezaRegistrada": "equal"}},
         "fields": [
             {"name": "codigo", "type": "string", "required": True, "pattern": "^[0-9]{10}$",
              "normalize": "digits", "description": "Rubrica."},
             {"name": "valor", "type": "decimal", "required": True,
              "format": {"scale": 2, "scaleIsExact": True, "decimalSeparator": ".", "groupSeparator": ""},
              "means": "Saldo na natureza da conta.", "description": "Saldo."},
             {"name": "naturezaRegistrada", "type": "string", "required": False,
              "description": "Natureza que a base registra."},
         ]},
    ],
    "tables": [{"name": "natureza", "from": "natureza.yaml", "match": "longestPrefix"}],
    "rules": [
        {"id": "saldo-na-natureza", "appliesTo": "saldos",
         "transform": {"negateWhen": {"field": "valor", "table": "natureza", "key": "codigo", "equals": "debit"}}},
        {"id": "natureza-registrada", "severity": "error", "appliesTo": "saldos",
         "check": {"equalsLookup": {"field": "naturezaRegistrada", "table": "natureza", "key": "codigo"}}},
        {"id": "sem-duplicata", "severity": "error", "appliesTo": "saldos",
         "check": {"unique": ["codigo"]}, "message": "Uma linha por rubrica."},
        {"id": "sem-resultado", "severity": "error", "appliesTo": "saldos",
         "check": {"notStartsWith": {"field": "codigo", "values": ["7", "8"]}}},
    ],
}

PLANO_TEMPLATE = """{# Fixture PLANO — conjunto aberto. #}
{# Define apenas posição e sintaxe. #}
<?xml version="1.0" encoding="UTF-8"?>
<documento codigoDocumento="PLANO" cnpj="{{ institution.cnpj8 }}" dataBase="{{ system.dataBase }}" tipoRemessa="{{ system.tipoRemessa }}">
  <contas>
{%- for c in saldos %}
    <conta codigoConta="{{ c.codigo }}" saldo="{{ c.valor }}" />
{%- endfor %}
  </contas>
</documento>
"""

PLANO_BINDING = {
    "apiVersion": APIV,
    "kind": "DocumentBinding",
    "contract": "zz.fixture.plano",
    "contractVersion": "1.0.0",
    "queries": [
        {"name": "declarante", "dataSource": "fonte_cadastro", "table": "organizacao"},
        {"name": "saldos_por_rubrica", "dataSource": "fonte_x", "table": "lancamento",
         "sourceVersion": {"column": "versao", "digest": "digest_versao"},
         "filters": [{"field": "status", "operator": "eq", "values": ["OK"]},
                     {"field": "criado_em", "operator": "lt", "values": [{"parameter": "dataBase", "at": "end"}]}],
         "join": [{"table": "saldo", "match": {"saldo_id": "id"}, "columns": {"natureza": "lado_natural"}}],
         "compute": [{"as": "valor_no_razao",
                      "case": {"column": "lado", "when": {"+": {"column": "montante"}, "-": {"negate": "montante"}},
                               "otherwise": "refuse"}}],
         "aggregate": {
             "groupBy": ["rota", "natureza"],
             "measures": [{"as": "valor", "fn": "sum", "of": "valor_no_razao"}],
         }},
    ],
    "datasets": {
        "institution": {"from": {"query": "declarante"},
                        "fields": {"cnpj": {"from": "query", "column": "documento"},
                                   "abertura": {"from": "query", "column": "aberta_em"},
                                   "primeiraConta": {"from": "query", "column": "primeira_conta_em"}}},
        "saldos": {"from": {"query": "saldos_por_rubrica"},
                   "fields": {"codigo": {"from": "query", "column": "rota"},
                              "valor": {"from": "query", "column": "valor"},
                              # O marcador do vazio: uma linha sem natureza na base é escrita com ele.
                              "naturezaRegistrada": {"from": "query", "column": "natureza", "whenBlank": "-"}}},
    },
    "manualOverrides": [],
}


# ---------------------------------------------------------------------------
# doc-fechado — conjunto fechado (forma do 4111)
# ---------------------------------------------------------------------------

FECHADO_CONTRACT = {
    "apiVersion": APIV,
    "kind": "DocumentContract",
    "metadata": _meta("zz.fixture.fechado", "FECHADO", periodicity="daily",
                      sourceOfTruth={"accountSet": "contas.yaml"}),
    "parameters": [
        {"name": "dataBase", "type": "date", "required": True, "description": "Dia."},
        {"name": "tipoRemessa", "type": "string", "required": True, "default": "I", "domain": ["I", "S", "R"],
         "description": "Remessa."},
        # O recibo da entrega substituída: exigido na substituição, recusado na
        # original, com o formato fixo que o regulador devolve.
        {"name": "recibo", "type": "string", "required": False, "pattern": "[0-9]{3}-[0-9]{2}",
         "description": "Recibo da entrega substituída."},
        # O recibo da entrega que esta exclui (excludes): um parâmetro à parte, que faz o período.
        {"name": "reciboExcluido", "type": "string", "required": False, "pattern": "[0-9]{3}-[0-9]{2}",
         "description": "Recibo da entrega excluída."},
    ],
    # Duas substituições e a referência do que a substituição substitui; o nome com que o
    # arquivo é entregue (fileName), o campo gerado que a resposta do regulador nomeia (eventId)
    # e os documentos cujas entregas esta pode excluir, pelo recibo de cada uma (excludes).
    "filing": {"period": ["reciboExcluido"],
               "remittance": {"parameter": "tipoRemessa", "original": "I", "replacement": ["S", "R"],
                              "reference": "recibo"},
               "fileName": "{dataBase}_FECHADO.xml",
               "eventId": {"field": "institution.eventoId", "prefix": "ID"},
               "excludes": {"parameter": "reciboExcluido", "documents": ["zz.fixture.plano"]}},
    "datasets": [
        {"name": "institution", "description": "Declarante.", "grain": "singleton",
         "fields": [{"name": "cnpj8", "type": "string", "length": 8, "required": True,
                     "pattern": "^[A-Za-z0-9]{8}$", "description": "Raiz do CNPJ."},
                    # Gerado pelo motor a cada geração: nenhum binding o mapeia.
                    {"name": "eventoId", "type": "string", "length": 18, "required": True,
                     "generate": "timeOrderedId", "description": "Número da entrega."}]},
        # Uma lista pendurada no singleton: uma linha por valor que o cliente digita.
        {"name": "tipos", "description": "Tipos da entidade.", "grain": ["tipo"], "nonEmpty": True,
         "childOf": {"dataset": "institution"},
         "fields": [{"name": "tipo", "type": "string", "required": True, "domain": ["1", "2", "3"],
                     "description": "Tipo."}]},
        # Um conjunto opcional que o binding declara vazio (emptyReason): o arquivo sai
        # sem nenhuma linha dele, e nada fica pendente.
        {"name": "nifs", "description": "Identificação no exterior.", "grain": ["numero"],
         "childOf": {"dataset": "institution"},
         "fields": [{"name": "numero", "type": "string", "required": True, "description": "Número."}]},
        {"name": "linhas", "description": "Uma linha por conta do conjunto fechado.",
         "rowSet": {"from": "contas.yaml", "key": "codigo"},
         "consolidation": {"key": ["codigo"], "columns": {"valor": "sum"}},
         "fields": [
             {"name": "codigo", "type": "string", "required": True, "pattern": "^[0-9]{10}$",
              "normalize": "digits", "description": "Conta do conjunto."},
             {"name": "valor", "type": "decimal", "required": True,
              "format": {"scale": 2, "scaleIsExact": True, "decimalSeparator": ".", "groupSeparator": ""},
              "means": "Estoque ou fluxo, conforme a classe da conta.", "description": "Valor."},
         ]},
    ],
    "rules": [
        {"id": "conta-do-conjunto", "severity": "error", "appliesTo": "linhas",
         "check": {"existsIn": {"field": "codigo", "rowSet": "contas.yaml"}},
         "message": "Só contas do conjunto fechado."},
        # Ao menos uma linha da lista traz um dos valores.
        {"id": "tipo-principal", "severity": "error", "appliesTo": "tipos",
         "check": {"contains": {"field": "tipo", "values": ["1"]}},
         "message": "A entidade é ao menos do tipo 1."},
    ],
}

# A coluna de identidade chama-se como o contrato declara em `rowSet.key` — aqui
# `codigo`. É a mesma exigência do motor: a linha carrega a coluna que a nomeia.
FECHADO_CONTAS = {
    "apiVersion": APIV,
    "kind": "DocumentRowSet",
    "rows": [
        {"codigo": "1100000002", "masked": "1.1.0.00.00.00-2", "measure": "stock", "description": "Estoque A"},
        {"codigo": "4193000009", "masked": "4.1.9.30.00.00-9", "measure": "stock", "description": "Estoque B"},
        {"codigo": "3097010000", "masked": "3.0.9.70.10.00-0", "measure": "flow", "description": "Fluxo A"},
    ]
}

FECHADO_TEMPLATE = """{# Fixture FECHADO — conjunto fechado de linhas. #}
<?xml version="1.0" encoding="UTF-8"?>
<documento codigoDocumento="FECHADO" id="ID{{ institution.eventoId }}" cnpj="{{ institution.cnpj8 }}" dataBase="{{ system.dataBase }}" tipoRemessa="{{ system.tipoRemessa }}">
{%- for t in institution.tipos %}
  <tipo>{{ t.tipo }}</tipo>
{%- endfor %}
  <contas>
{%- for c in linhas %}
    <conta codigoConta="{{ c.codigo }}" saldoDia="{{ c.valor }}" />
{%- endfor %}
  </contas>
</documento>
"""

FECHADO_BINDING = {
    "apiVersion": APIV,
    "kind": "DocumentBinding",
    "contract": "zz.fixture.fechado",
    "contractVersion": "1.0.0",
    "generatable": False,
    "incompleteReason": "A conta de fluxo exige acumulação com reinício mensal, que não existe.",
    "incompleteFields": ["linhas.valor"],
    "queries": [
        {"name": "estoque", "dataSource": "fonte_x", "table": "lancamento",
         "filters": [{"field": "criado_em", "operator": "lt", "values": [{"parameter": "dataBase", "at": "end"}]}],
         "aggregate": {"groupBy": ["rota"],
                       "measures": [{"as": "valor", "fn": "sum", "of": "montante"}]}},
    ],
    "datasets": {
        "institution": {"fields": {"cnpj8": {"from": "constant", "value": "12345678"}}},
        "tipos": {"fields": {"tipo": {"from": "manual", "values": ["1", "3"],
                                      "pendingReason": "todo tipo que a entidade é"}}},
        "nifs": {"emptyReason": "a entidade não tem identificação no exterior"},
        "linhas": {
            "from": {"query": "estoque"},
            "rowKey": {"codigo": "rota"},
            "fields": {
                "codigo": {"from": "rowSet", "column": "codigo"},
                "valor": {"byRowClass": [
                    {"when": {"rowSet": "measure", "equals": "stock"}, "from": "query", "column": "valor"},
                    {"when": {"rowSet": "measure", "equals": "flow"}, "from": "manual",
                     "pendingReason": "acumulação com reinício mensal ainda não existe"},
                ]},
            },
        },
    },
    "manualOverrides": [],
}


# ---------------------------------------------------------------------------
# doc-hierarquia — hierarquia e reconciliação (forma do DIMP)
# ---------------------------------------------------------------------------

HIER_CONTRACT = {
    "apiVersion": APIV,
    "kind": "DocumentContract",
    "metadata": _meta("zz.fixture.hierarquia", "HIER", timezone="America/Sao_Paulo"),
    # Um semestre (span) e duas datas que caem nele, a final não antes da inicial.
    "parameters": [{"name": "dataBase", "type": "month", "required": True, "span": 6,
                    "description": "Semestre, pelo mês em que termina."},
                   {"name": "dtIni", "type": "date", "required": False, "within": "dataBase",
                    "description": "Início do período informado."},
                   {"name": "dtFim", "type": "date", "required": False, "within": "dataBase",
                    "notBefore": "dtIni", "description": "Fim do período informado."},
                   # Uma lista de valores (`multiple`), lida por `in` num filtro do binding.
                   {"name": "titularesPedidos", "type": "string", "required": False, "multiple": True,
                    "maxItems": 50, "description": "Titulares pedidos; ausente, todos."}],
    # O período é declarado: uma lista (`multiple`) nunca entra nele. Cada titular é entregue
    # à parte (splitBy).
    "filing": {"period": ["dataBase", "dtIni", "dtFim"], "splitBy": "titulares"},
    "datasets": [
        {"name": "titulares", "description": "Titulares.", "grain": ["codigo"],
         "consolidation": {"key": ["codigo"], "whenKeyRepeats": "refuse",
                           "columns": {"tipo": "equal", "cnpj": "equal"}},
         "fields": [
             {"name": "codigo", "type": "string", "required": True, "description": "Código do titular."},
             {"name": "tipo", "type": "string", "required": True, "domain": ["PF", "PJ"], "description": "Tipo."},
             {"name": "cnpj", "type": "string", "length": 14, "description": "CNPJ do titular PJ."},
         ]},
        {"name": "resumos", "description": "Resumo por titular.", "grain": ["codTitular"],
         "consolidation": {"key": ["codTitular"], "columns": {"total": "sum", "inscricao": "first"}},
         "fields": [
             {"name": "codTitular", "type": "string", "required": True, "description": "Titular."},
             {"name": "total", "type": "decimal", "required": True,
              "format": {"scale": 2, "scaleIsExact": True, "decimalSeparator": ".", "groupSeparator": ""},
              "description": "Total do titular."},
             {"name": "inscricao", "type": "string", "description": "Inscrição do titular."},
         ]},
        {"name": "detalhes", "description": "Detalhe do resumo.",
         "childOf": {"dataset": "resumos"}, "grain": ["id"],
         "fields": [
             {"name": "id", "type": "string", "required": True, "description": "Id do detalhe."},
             # O titular da linha: o campo que carrega a coluna do pareamento com o resumo.
             {"name": "codTitular", "type": "string", "required": True, "description": "Titular do detalhe."},
             {"name": "valor", "type": "decimal", "required": True,
              "format": {"scale": 2, "scaleIsExact": True, "decimalSeparator": ".", "groupSeparator": ""},
              "description": "Valor."},
         ]},
    ],
    "rules": [
        {"id": "resumo-unico", "severity": "error", "appliesTo": "resumos",
         "check": {"unique": ["codTitular"]}, "message": "Um resumo por titular."},
    ],
}

HIER_TEMPLATE = """{# Fixture HIER — hierarquia de conjuntos. #}
{# As filhas são alcançadas como lista aninhada na linha do pai. #}
|H|{{ system.dataBase }}|{{ system.periods.dataBase.start }}|{{ system.periods.dataBase.end }}|
{%- for t in titulares %}
|T|{{ t.codigo }}|{{ t.tipo }}|{{ t.cnpj }}|
{%- endfor %}
{%- for r in resumos %}
|R|{{ r.codTitular }}|{{ r.total }}|{{ r.inscricao }}|
{%- for d in r.detalhes %}
|D|{{ d.id }}|{{ d.codTitular }}|{{ d.valor }}|
{%- endfor %}
{%- endfor %}
"""

HIER_BINDING = {
    "apiVersion": APIV,
    "kind": "DocumentBinding",
    "contract": "zz.fixture.hierarquia",
    "contractVersion": "1.0.0",
    "queries": [
        # Um junte de consulta lê o que as duas entregam: cada lado seleciona
        # (refuseUnjoinableQueries), e nenhum nome sai dos dois.
        {"name": "base_titulares", "dataSource": "crm", "table": "holders",
         "select": ["_id", "tipo_pessoa", "documento", "conta", "titular", "tipo", "inscricao"],
         "filters": [{"field": "_id", "operator": "in", "values": [{"parameter": "titularesPedidos"}]}],
         "join": [{"table": "aliases", "match": {"holder_id": "_id"}, "columns": {"apelido": "alias"}}]},
        {"name": "movimento", "dataSource": "fonte_x", "table": "lancamento",
         "select": ["conta", "ident", "montante", "criado_em"],
         "sourceVersion": {"column": "versao"},
         "join": [{"query": "base_titulares", "match": {"conta": "conta"}}],
         "derive": [{"as": "mes", "from": "criado_em", "apply": "month"}]},
        {"name": "por_titular", "from": "movimento",
         "aggregate": {"groupBy": ["titular", "tipo", "inscricao"],
                       "measures": [{"as": "total", "fn": "sum", "of": "montante"}]}},
        {"name": "detalhado", "from": "movimento",
         "aggregate": {"groupBy": ["titular", "ident", "mes"],
                       "measures": [{"as": "valor", "fn": "sum", "of": "montante"}]}},
    ],
    "datasets": {
        "titulares": {"from": {"query": "base_titulares"},
                      "fields": {"codigo": {"from": "query", "column": "_id"},
                                 "tipo": {"from": "query", "column": "tipo_pessoa"},
                                 "cnpj": {"from": "query", "column": "documento"}}},
        "resumos": {"from": {"query": "por_titular"},
                    "fields": {"codTitular": {"from": "query", "column": "titular"},
                               "total": {"from": "query", "column": "total"},
                               "inscricao": {"from": "query", "column": "inscricao"}}},
        "detalhes": {"from": {"query": "detalhado"},
                     "parentMatch": {"codTitular": "titular"},
                     "fields": {"id": {"from": "query", "column": "ident"},
                                "codTitular": {"from": "query", "column": "titular"},
                                "valor": {"from": "query", "column": "valor"}}},
    },
    "manualOverrides": [],
}


# ---------------------------------------------------------------------------
# doc-janelas — conjunto fechado cujas classes leem CONSULTAS DIFERENTES
#
# A forma que o 4111 real tem: a janela de acumulação pertence à consulta, então
# duas janelas são duas consultas, e cada campo diz de qual delas lê.
# ---------------------------------------------------------------------------

JANELAS_CONTRACT = {
    "apiVersion": APIV,
    "kind": "DocumentContract",
    # O corte por dia útil lê o calendário que o contrato publica.
    "metadata": _meta("zz.fixture.janelas", "JANELAS", periodicity="daily",
                      sourceOfTruth={"accountSet": "contas.yaml", "calendar": "dias-nao-uteis.yaml"}),
    "parameters": [
        {"name": "dataBase", "type": "date", "required": True, "description": "Dia."},
    ],
    "datasets": [
        {"name": "linhas", "description": "Uma linha por conta do conjunto fechado.",
         "rowSet": {"from": "contas.yaml", "key": "codigo"},
         "consolidation": {"key": ["codigo"], "columns": {"valor": "sum"}},
         "fields": [
             {"name": "codigo", "type": "string", "required": True, "pattern": "^[0-9]{10}$",
              "normalize": "digits", "description": "Conta do conjunto."},
             {"name": "valor", "type": "decimal", "required": True,
              "format": {"scale": 2, "scaleIsExact": True, "decimalSeparator": ".", "groupSeparator": ""},
              "means": "Estoque ou fluxo, conforme a classe da conta.", "description": "Valor."},
         ]},
    ],
    "rules": [
        {"id": "estoque-sem-grupo-cinco", "severity": "error", "appliesTo": "linhas",
         "where": {"rowSet": "measure", "equals": "stock"},
         "check": {"notStartsWith": {"field": "codigo", "values": ["5"]}}},
    ],
}

JANELAS_CONTAS = {
    "apiVersion": APIV,
    "kind": "DocumentRowSet",
    "rows": [
        {"codigo": "1100000002", "masked": "1.1.0.00.00.00-2", "measure": "stock", "description": "Estoque A"},
        {"codigo": "3097010000", "masked": "3.0.9.70.10.00-0", "measure": "flow", "description": "Fluxo A"},
    ]
}

JANELAS_CALENDARIO = {
    "apiVersion": APIV,
    "kind": "BusinessCalendar",
    "weekends": True,
    "covers": {"from": "2025-01-01", "until": "2027-12-31"},
    "nonBusinessDays": [{"date": "2026-11-02", "description": "Feriado de fixture."}],
}

JANELAS_TEMPLATE = """{# Fixture JANELAS — duas janelas sobre o mesmo conjunto. #}
<?xml version="1.0" encoding="UTF-8"?>
<documento codigoDocumento="JANELAS" dataBase="{{ system.dataBase }}">
{%- for c in linhas %}
  <conta codigoConta="{{ c.codigo }}" valor="{{ c.valor }}" />
{%- endfor %}
</documento>
"""

JANELAS_BINDING = {
    "apiVersion": APIV,
    "kind": "DocumentBinding",
    "contract": "zz.fixture.janelas",
    "contractVersion": "1.0.0",
    "queries": [
        {"name": "estoque", "dataSource": "fonte_x", "table": "lancamento",
         "filters": [{"field": "criado_em", "operator": "lt",
                      "values": [{"parameter": "dataBase", "at": "end", "calendar": "business"}]}],
         "aggregate": {"groupBy": ["rota"],
                       "measures": [{"as": "saldo", "fn": "sum", "of": "montante"}]}},
        {"name": "volume", "dataSource": "fonte_x", "table": "lancamento",
         "filters": [{"field": "criado_em", "operator": "gte",
                      "values": [{"parameter": "dataBase", "at": "start", "of": "month", "calendar": "business"}]},
                     {"field": "criado_em", "operator": "lt",
                      "values": [{"parameter": "dataBase", "at": "end", "calendar": "business"}]}],
         "aggregate": {"groupBy": ["rota"],
                       "measures": [{"as": "volumeMes", "fn": "sum", "of": "montante"}]}},
    ],
    "datasets": {
        "linhas": {
            "from": {"query": "estoque"},
            "rowKey": {"codigo": "rota"},
            "fields": {
                "codigo": {"from": "rowSet", "column": "codigo"},
                # A classe de fluxo lê a OUTRA consulta, porque é a janela que difere.
                "valor": {"byRowClass": [
                    {"when": {"rowSet": "measure", "equals": "stock"}, "from": "query", "column": "saldo"},
                    {"when": {"rowSet": "measure", "equals": "flow"}, "from": "query",
                     "query": "volume", "column": "volumeMes"},
                ]},
            },
        },
    },
    "manualOverrides": [],
}


# ---------------------------------------------------------------------------
# doc-split — uma entrega por linha do conjunto que `filing.splitBy` nomeia
#
# A forma de um documento por declarado: cada pessoa é uma entrega à parte, com o
# identificador do evento gerado na linha dela (`filing.eventId`), as contas
# penduradas nela e, ao lado, um conjunto de topo que nenhuma entrega leva (a
# evidência que uma regra de manter linhas lê) e a tabela de limites por tipo.
# ---------------------------------------------------------------------------

SPLIT_CONTRACT = {
    "apiVersion": APIV,
    "kind": "DocumentContract",
    "metadata": _meta("zz.fixture.split", "SPLIT"),
    "parameters": [
        {"name": "mes", "type": "month", "required": True, "closed": True, "description": "Mês informado."},
        {"name": "tipoRemessa", "type": "string", "required": True, "domain": ["1", "2"],
         "description": "Remessa."},
    ],
    "filing": {"period": ["mes"],
               "remittance": {"parameter": "tipoRemessa", "original": "1", "replacement": "2"},
               "splitBy": "pessoa",
               "eventId": {"field": "pessoa.eventId", "prefix": "ID"}},
    "datasets": [
        {"name": "pessoa", "description": "Uma pessoa; cada linha é uma entrega.", "grain": ["tipo", "documento"],
         "consolidation": {"key": ["tipo", "documento"], "whenKeyRepeats": "refuse",
                           "columns": {"nome": "equal", "eventId": "first"}},
         "fields": [
             {"name": "tipo", "type": "string", "required": True, "domain": ["1", "2"], "description": "Tipo."},
             {"name": "documento", "type": "string", "required": True, "description": "Documento."},
             {"name": "nome", "type": "string", "required": True, "description": "Nome."},
             # Gerado na linha do conjunto dividido: um valor por entrega.
             {"name": "eventId", "type": "string", "length": 18, "required": True,
              "generate": "timeOrderedId", "description": "Identificador do evento."},
         ]},
        {"name": "conta", "description": "As contas da pessoa.", "grain": ["numero"],
         "childOf": {"dataset": "pessoa"},
         "fields": [
             {"name": "numero", "type": "string", "required": True, "description": "Número da conta."},
             # O valor da e-Financeira: vírgula decimal, sem milhar, duas casas exatas e
             # o sinal admitido (o saldo do último dia pode ser negativo).
             {"name": "saldo", "type": "decimal", "required": True,
              "format": {"scale": 2, "scaleIsExact": True, "decimalSeparator": ",", "groupSeparator": "",
                         "pattern": "-?[0-9]{1,19},[0-9]{2}"},
              "description": "Saldo."},
             # Lidos só pela regra de manter linhas: quem é o titular, o tipo dele, quem
             # representa a conta e quando ela foi encerrada.
             {"name": "titular", "type": "string", "required": True, "description": "Documento do titular."},
             {"name": "tipoTitular", "type": "string", "required": True, "domain": ["1", "2"],
              "description": "Tipo do titular."},
             {"name": "representante", "type": "string", "required": False,
              "description": "Documento do representante."},
             {"name": "encerramento", "type": "date", "required": False, "description": "Encerramento da conta."},
         ]},
        # Evidência: lida por regra, nenhuma entrega a leva.
        {"name": "limite", "description": "Créditos por pessoa e mês.", "grain": ["documento", "mes"],
         "consolidation": {"key": ["documento", "mes"], "columns": {"creditos": "sum"}},
         "fields": [
             {"name": "documento", "type": "string", "required": True, "description": "Documento."},
             {"name": "mes", "type": "string", "required": True, "description": "Mês."},
             {"name": "creditos", "type": "decimal", "required": True, "description": "Créditos do mês."},
         ]},
        # Lido só por um aviso (hasRows): as contas que ficaram fora por não ter titular.
        {"name": "contaSemTitular", "description": "Contas sem titular.", "grain": ["numero"],
         # Uma fonte pode guardar duas linhas da mesma conta: vale a de menor apelido, a sem
         # apelido por último (o ORDER BY e o NULLS que o curador escolhe).
         "consolidation": {"key": ["numero"], "columns": {"apelido": "first"},
                           "withinSource": {"prefer": {"field": "apelido", "order": "ascending", "empty": "last"}}},
         "fields": [
             {"name": "numero", "type": "string", "required": True, "description": "Número da conta."},
             {"name": "apelido", "type": "string", "required": False, "description": "Apelido da conta."},
         ]},
    ],
    "tables": [{"name": "limites", "from": "limites.yaml", "match": "longestPrefix"}],
    # As contas que vão à entrega: em dezembro todas; fora dele, a encerrada e a de
    # quem passou do limite (num mês, pelo representante, ou no semestre). Depois, a
    # pessoa que ficou sem conta sai também. Na ordem: a segunda lê a primeira.
    "rules": [
        # O saldo vai zerado na conta de quem não passou do limite no mês, exceto em
        # dezembro e na encerrada; a regra seguinte decide quais contas vão.
        {"id": "saldo-sem-limite", "appliesTo": "conta",
         "transform": {"setUnless": {"set": {"saldo": "0"}, "anyOf": [
             {"parameter": {"name": "mes", "part": "month", "in": ["12"]}},
             {"field": {"name": "encerramento", "present": True}},
             {"exceeds": {"set": "limite", "match": {"documento": "titular"}, "groupBy": ["mes"],
                          "sum": "creditos", "over": {"table": "limites", "key": "tipoTitular"}}},
         ]}}},
        {"id": "conta-reportavel", "appliesTo": "conta",
         "transform": {"keepWhen": {"anyOf": [
             {"parameter": {"name": "mes", "part": "month", "in": ["12"]}},
             {"field": {"name": "encerramento", "present": True}},
             {"exceeds": {"set": "limite", "match": {"documento": "titular"}, "groupBy": ["mes"],
                          "sum": "creditos", "over": {"table": "limites", "key": "tipoTitular"}}},
             {"exceeds": {"set": "limite", "match": {"documento": "representante"}, "groupBy": ["mes"],
                          "sum": "creditos", "over": {"table": "limites", "key": "tipoTitular"}}},
             {"exceeds": {"set": "limite", "match": {"documento": "titular"},
                          "sum": "creditos", "over": {"table": "limites", "key": "tipoTitular"}}},
         ]}}},
        {"id": "pessoa-com-conta", "appliesTo": "pessoa",
         "transform": {"keepWhen": {"anyOf": [{"hasRows": "conta"}]}}},
    ],
    # Avisos que não bloqueiam a geração, um por forma: sem a entrega semestral que
    # cobre o mês, com ela já aceita, e contas que ficaram fora por não ter titular.
    "warnWhen": [
        {"id": "sem-semestral", "message": "Não há entrega semestral aprovada que cubra este mês.",
         "noFiling": {"document": "zz.fixture.semestral", "covering": "mes", "result": "approved"}},
        {"id": "apos-semestral", "message": "A entrega semestral deste mês já foi aceita.",
         "filing": {"document": "zz.fixture.semestral", "covering": "mes", "result": "accepted",
                    "fallback": "approved"}},
        {"id": "conta-sem-titular", "message": "Contas sem titular ficaram fora da geração.",
         "hasRows": {"set": "contaSemTitular", "show": "apelido"}},
    ],
}

# O limite mensal por tipo de pessoa.
SPLIT_LIMITES = {"byPrefix": {"1": "2000.00", "2": "6000.00"}}

SPLIT_TEMPLATE = """{# Fixture SPLIT — uma entrega por pessoa. #}
<?xml version="1.0" encoding="UTF-8"?>
<documento codigoDocumento="SPLIT" mes="{{ system.mes }}" tipoRemessa="{{ system.tipoRemessa }}">
{%- for p in pessoa %}
  <pessoa id="ID{{ p.eventId }}" tipo="{{ p.tipo }}" documento="{{ p.documento }}" nome="{{ p.nome }}">
{%- for c in p.conta %}
    <conta numero="{{ c.numero }}" saldo="{{ c.saldo }}" />
{%- endfor %}
  </pessoa>
{%- endfor %}
</documento>
"""

SPLIT_BINDING = {
    "apiVersion": APIV,
    "kind": "DocumentBinding",
    "contract": "zz.fixture.split",
    "contractVersion": "1.0.0",
    "queries": [
        # A fonte do conjunto dividido, lida uma partição de documentos por vez.
        {"name": "pessoas", "dataSource": "fonte_x", "table": "pessoa", "select": ["tipo", "documento", "nome"],
         "filters": [{"field": "aberta_em", "operator": "lt", "values": [{"parameter": "mes", "at": "end"}]}]},
        # Estreitada às contas das pessoas da partição.
        {"name": "contas", "dataSource": "fonte_x", "table": "conta",
         "select": ["documento", "numero", "saldo", "tipo_titular", "representante", "encerrada_em"],
         "narrowBy": {"column": "documento", "query": "pessoas", "as": "documento"},
         "filters": [{"field": "aberta_em", "operator": "lt", "values": [{"parameter": "mes", "at": "end"}]}]},
        # Os movimentos do semestre até o mês, por documento e mês (o mês derivado do
        # instante), estreitados às contas da partição: a evidência da regra de manter.
        {"name": "movimentos", "dataSource": "fonte_x", "table": "movimento",
         "narrowBy": {"column": "documento", "query": "contas", "as": "documento"},
         "derive": [{"as": "mes", "from": "data_mov", "apply": "month"}],
         "filters": [{"field": "data_mov", "operator": "gte",
                      "values": [{"parameter": "mes", "at": "start", "of": "semester"}]},
                     {"field": "data_mov", "operator": "lt", "values": [{"parameter": "mes", "at": "end"}]}],
         "aggregate": {"groupBy": ["documento", "mes"],
                       "measures": [{"as": "creditos", "fn": "sum", "of": "valor"},
                                    {"as": "tipo", "fn": "only", "of": "tipo_pessoa"}]}},
        # As contas sem titular do mês, lidas inteiras para o aviso.
        {"name": "contas_sem_titular", "dataSource": "fonte_x", "table": "conta",
         "select": ["numero", "apelido"],
         "filters": [{"field": "documento", "operator": "isNull"},
                     # A abertura é um dia guardado à meia-noite UTC: comparada por esse dia.
                     {"field": "aberta_em", "operator": "lt", "civilDate": True,
                      "values": [{"parameter": "mes", "at": "end"}]}]},
        # O saldo de antes do semestre, que abre o total corrido.
        {"name": "saldo_anterior", "dataSource": "fonte_x", "table": "movimento",
         "filters": [{"field": "data_mov", "operator": "lt",
                      "values": [{"parameter": "mes", "at": "start", "of": "semester"}]}],
         "aggregate": {"groupBy": ["documento"], "measures": [{"as": "saldo", "fn": "sum", "of": "valor"}]}},
        # O acumulado mês a mês no semestre, numa composição.
        {"name": "creditos_mes", "from": "movimentos",
         "aggregate": {"groupBy": ["documento", "mes"],
                       "measures": [{"as": "creditos", "fn": "sum", "of": "creditos"},
                                    {"as": "tipo", "fn": "only", "of": "tipo"}],
                       "running": [{"as": "acumulado", "of": "creditos", "along": "mes",
                                    "span": {"parameter": "mes", "of": "semester"},
                                    "opening": {"query": "saldo_anterior", "match": {"documento": "documento"},
                                                "column": "saldo"}}]}},
    ],
    "datasets": {
        "pessoa": {"from": {"query": "pessoas"},
                   "partition": {"column": "documento"},
                   "fields": {"tipo": {"from": "query", "column": "tipo"},
                              "documento": {"from": "query", "column": "documento"},
                              "nome": {"from": "query", "column": "nome"}}},
        "conta": {"from": {"query": "contas"},
                  # A pessoa é identificada pelo grão inteiro: tipo e documento.
                  "parentMatch": {"tipo": "tipo_titular", "documento": "documento"},
                  "fields": {"numero": {"from": "query", "column": "numero"},
                             "saldo": {"from": "query", "column": "saldo"},
                             "titular": {"from": "query", "column": "documento"},
                             "tipoTitular": {"from": "query", "column": "tipo_titular"},
                             "representante": {"from": "query", "column": "representante"},
                             "encerramento": {"from": "query", "column": "encerrada_em"}}},
        "limite": {"from": {"query": "creditos_mes"},
                   "fields": {"documento": {"from": "query", "column": "documento"},
                              "mes": {"from": "query", "column": "mes"},
                              "creditos": {"from": "query", "column": "acumulado"}}},
        "contaSemTitular": {"from": {"query": "contas_sem_titular"},
                            "fields": {"numero": {"from": "query", "column": "numero"},
                                       "apelido": {"from": "query", "column": "apelido"}}},
    },
    "manualOverrides": [],
}


# ---------------------------------------------------------------------------
# doc-semestral — parâmetros derivados das entregas de outros documentos
#
# A forma de um fechamento semestral que diz se houve movimento no semestre: um
# indicador derivado de haver entrega aceita do documento mensal dentro do
# semestre (exists/none), e outro lido de um campo do singleton da entrega mais
# nova de um terceiro documento, traduzido por map (field/map). É entregue como um
# zip (metadata.output zip, filing.archive) com um arquivo, escrito num bloco archivefile.
# Leva também um conjunto que só sai vazio quando o mapeamento o declara (emptyOnlyWhenDeclared).
# ---------------------------------------------------------------------------

SEMESTRAL_CONTRACT = {
    "apiVersion": APIV,
    "kind": "DocumentContract",
    "metadata": _meta("zz.fixture.semestral", "SEMESTRAL", periodicity="semiannual", output="zip"),
    "parameters": [
        {"name": "semestre", "type": "month", "required": True, "allowedMonths": ["06", "12"], "span": 6,
         "description": "Semestre, pelo último mês dele."},
        # 1 quando o documento mensal tem entrega aceita no semestre, 0 quando não tem;
        # sem resultado importado, contam as aprovadas.
        {"name": "movimento", "type": "string", "required": True, "domain": ["0", "1"],
         "fromFilings": {"document": "zz.fixture.split", "within": "semestre", "result": "accepted",
                         "fallback": "approved", "yields": {"exists": "1", "none": "0"}},
         "description": "Houve movimento no semestre."},
        # A raiz do declarante na entrega aprovada mais nova do plano, de qualquer
        # período: "1" quando é a raiz da fixture; outra raiz não deriva nada.
        {"name": "mesmaRaiz", "type": "string", "required": False, "domain": ["0", "1"],
         "fromFilings": {"document": "zz.fixture.plano", "result": "approved",
                         "yields": {"field": "institution.cnpj8", "map": {"12345678": "1"}}},
         "description": "O plano foi entregue pela mesma raiz."},
    ],
    "filing": {"period": ["semestre"],
               "archive": {"fileName": "{semestre}_SEMESTRAL.ZIP", "files": ["SEMESTRAL.XML"]}},
    "datasets": [
        {"name": "declarante", "description": "Declarante.", "grain": "singleton",
         "fields": [{"name": "cnpj8", "type": "string", "length": 8, "required": True,
                     "pattern": "^[A-Za-z0-9]{8}$", "description": "Raiz do CNPJ."}]},
        # Só sai vazio quando o mapeamento o declara vazio (emptyReason): sem linha e sem
        # motivo, nem ler zero linhas basta.
        {"name": "ocorrencias", "description": "Ocorrências do semestre.", "grain": ["codigo"],
         "emptyOnlyWhenDeclared": True, "childOf": {"dataset": "declarante"},
         "fields": [{"name": "codigo", "type": "string", "required": True, "description": "Código."}]},
    ],
}

SEMESTRAL_TEMPLATE = """{# Fixture SEMESTRAL — indicadores derivados das entregas, num zip. #}
{% archivefile "SEMESTRAL.XML" %}
<?xml version="1.0" encoding="UTF-8"?>
<documento codigoDocumento="SEMESTRAL" cnpj="{{ declarante.cnpj8 }}" semestre="{{ system.semestre }}" movimento="{{ system.movimento }}" mesmaRaiz="{{ system.mesmaRaiz }}">{%- for o in declarante.ocorrencias %}<ocorrencia codigo="{{ o.codigo }}" />{%- endfor %}</documento>
{% endarchivefile %}
"""

SEMESTRAL_BINDING = {
    "apiVersion": APIV,
    "kind": "DocumentBinding",
    "contract": "zz.fixture.semestral",
    "contractVersion": "1.0.0",
    "queries": [
        {"name": "declarante", "dataSource": "fonte_cadastro", "table": "organizacao"},
    ],
    "datasets": {
        "declarante": {"from": {"query": "declarante"},
                       "fields": {"cnpj8": {"from": "query", "column": "raiz"}}},
        "ocorrencias": {"emptyReason": "o declarante não teve ocorrência no semestre"},
    },
    "manualOverrides": [],
}


# ---------------------------------------------------------------------------
# doc-compara — comparação com a entrega aceita (forma do 3042)
#
# Clientes (exclusão pela ausência) e operações (exclusão pela condição `situacao`) com marca
# de ação (I, A, E), vencimentos carregados abaixo da operação. A base é a entrega de qualquer dos dois documentos do alcance no mesmo período.
# ---------------------------------------------------------------------------

COMPARA_CONTRACT = {
    "apiVersion": APIV,
    "kind": "DocumentContract",
    "metadata": _meta("zz.fixture.compara", "COMPARA"),
    "parameters": [
        {"name": "dataBase", "type": "month", "required": True, "allowedMonths": ["06", "12"],
         "closed": True, "description": "Competência."},
        {"name": "tipoRemessa", "type": "string", "required": True, "default": "I", "domain": ["I", "S"],
         "description": "Remessa."},
    ],
    "filing": {"period": ["dataBase"], "approve": "newest", "allowEmpty": True,
               "remittance": {"parameter": "tipoRemessa", "original": "I", "replacement": "S"}},
    "compare": {"documents": ["zz.fixture.compara", "zz.fixture.plano"], "period": "same", "whenNone": "refuse"},
    "datasets": [
        {"name": "institution", "description": "Declarante.", "grain": "singleton",
         "fields": [{"name": "cnpj8", "type": "string", "length": 8, "required": True,
                     "pattern": "^[A-Za-z0-9]{8}$", "description": "Raiz do CNPJ."}]},
        {"name": "clientes", "description": "Clientes.", "grain": ["titular"],
         "childOf": {"dataset": "institution"},
         "fields": [
             {"name": "titular", "type": "string", "required": True, "description": "Titular."},
             {"name": "nome", "type": "string", "required": False, "description": "Nome."},
             {"name": "acao", "type": "string", "required": False, "length": 1, "domain": ["I", "A", "E"],
              "change": {"added": "I", "changed": "A", "removed": "E"}, "description": "Ação."},
         ]},
        {"name": "operacoes", "description": "Operações do cliente.", "grain": ["contrato"],
         "childOf": {"dataset": "clientes"}, "newestBy": "competencia",
         "fields": [
             {"name": "contrato", "type": "string", "required": True, "description": "Contrato."},
             # A chave do pai: o pareamento pela coluna `titular` precisa de um campo que a leia.
             {"name": "titular", "type": "string", "required": True, "description": "Titular."},
             {"name": "saldo", "type": "string", "required": False, "description": "Saldo."},
             {"name": "situacao", "type": "string", "required": False, "description": "Situação."},
             {"name": "competencia", "type": "date", "required": False, "description": "Competência da linha."},
             {"name": "acao", "type": "string", "required": False, "length": 1, "domain": ["I", "A", "E"],
              "change": {"added": "I", "changed": "A", "removed": "E",
                         "removedWhen": {"field": "situacao", "equals": "baixada"}},
              "description": "Ação."},
         ]},
        {"name": "vencimentos", "description": "Vencimentos da operação.", "grain": ["contrato", "vcod"],
         "childOf": {"dataset": "operacoes"},
         "fields": [
             {"name": "contrato", "type": "string", "required": True, "description": "Contrato."},
             {"name": "vcod", "type": "string", "required": True, "description": "Faixa."},
             {"name": "valor", "type": "string", "required": False, "description": "Valor."},
         ]},
    ],
}

COMPARA_TEMPLATE = """{# Fixture COMPARA — o que mudou desde a entrega aceita. #}
|H|{{ institution.cnpj8 }}|{{ system.dataBase }}|
{%- for c in institution.clientes %}
|C|{{ c.titular }}|{{ c.nome }}|{{ c.acao }}|
{%- for o in c.operacoes %}
|O|{{ o.contrato }}|{{ o.saldo }}|{{ o.situacao }}|{{ o.competencia }}|{{ o.acao }}|
{%- for v in o.vencimentos %}
|V|{{ v.contrato }}|{{ v.vcod }}|{{ v.valor }}|
{%- endfor %}
{%- endfor %}
{%- endfor %}
"""

COMPARA_BINDING = {
    "apiVersion": APIV,
    "kind": "DocumentBinding",
    "contract": "zz.fixture.compara",
    "contractVersion": "1.0.0",
    "queries": [
        {"name": "carteira", "dataSource": "fonte_x", "table": "carteira"},
    ],
    "datasets": {
        "institution": {"fields": {"cnpj8": {"from": "constant", "value": "12345678"}}},
        "clientes": {"from": {"query": "carteira"},
                     "fields": {"titular": {"from": "query", "column": "titular"},
                                "nome": {"from": "query", "column": "nome"}}},
        "operacoes": {"from": {"query": "carteira"}, "parentMatch": {"titular": "titular"},
                      "fields": {"contrato": {"from": "query", "column": "contrato"},
                                 "titular": {"from": "query", "column": "titular"},
                                 "saldo": {"from": "query", "column": "saldo"},
                                 "situacao": {"from": "query", "column": "situacao"},
                                 "competencia": {"from": "query", "column": "competencia"}}},
        "vencimentos": {"from": {"query": "carteira"}, "parentMatch": {"contrato": "contrato"},
                        "fields": {"contrato": {"from": "query", "column": "contrato"},
                                   "vcod": {"from": "query", "column": "faixa"},
                                   "valor": {"from": "query", "column": "valor"}}},
    },
    "manualOverrides": [],
}


# ---------------------------------------------------------------------------
# doc-exclusao — a entrega que exclui outra (filing.excludes)
#
# A forma de uma exclusão de evento: sem dado do evento excluído, só o recibo dele,
# que faz o período (uma exclusão por recibo), e o identificador do evento gerado no
# singleton para a resposta do regulador nomeá-lo.
# ---------------------------------------------------------------------------

EXCLUSAO_CONTRACT = {
    "apiVersion": APIV,
    "kind": "DocumentContract",
    "metadata": _meta("zz.fixture.exclusao", "EXCLUSAO", periodicity="eventual"),
    "parameters": [
        {"name": "recibo", "type": "string", "required": True, "pattern": "[0-9]{3}",
         "description": "Recibo da entrega excluída."},
    ],
    "filing": {"period": ["recibo"],
               "excludes": {"parameter": "recibo", "documents": ["zz.fixture.split"]},
               "eventId": {"field": "exclusao.eventId", "prefix": "ID"}},
    "datasets": [
        {"name": "exclusao", "description": "A exclusão.", "grain": "singleton",
         "fields": [{"name": "cnpj8", "type": "string", "length": 8, "required": True,
                     "pattern": "^[A-Za-z0-9]{8}$", "description": "Raiz do CNPJ."},
                    {"name": "eventId", "type": "string", "length": 18, "required": True,
                     "generate": "timeOrderedId", "description": "Identificador do evento."}]},
    ],
}

EXCLUSAO_TEMPLATE = """{# Fixture EXCLUSAO — a exclusão de uma entrega pelo recibo dela. #}
<?xml version="1.0" encoding="UTF-8"?>
<documento codigoDocumento="EXCLUSAO" id="ID{{ exclusao.eventId }}" cnpj="{{ exclusao.cnpj8 }}" recibo="{{ system.recibo }}" />
"""

EXCLUSAO_BINDING = {
    "apiVersion": APIV,
    "kind": "DocumentBinding",
    "contract": "zz.fixture.exclusao",
    "contractVersion": "1.0.0",
    "queries": [
        {"name": "declarante", "dataSource": "fonte_cadastro", "table": "organizacao"},
    ],
    "datasets": {
        "exclusao": {"from": {"query": "declarante"},
                     "fields": {"cnpj8": {"from": "query", "column": "raiz"}}},
    },
    "manualOverrides": [],
}

# A tabela de naturezas do doc-plano (forma do natureza.yaml do 4010), amarrada
# pelo sha256 ao "elenco" que a fixture publica em zz/fixture/cosif/.
ELENCO_PATH = "zz/fixture/cosif/elenco.pdf"
ELENCO_BYTES = b"%PDF-1.4 fixture: elenco de contas\n"

PLANO_NATUREZA = {
    "source": "https://example.invalid/elenco.pdf",
    "sha256": hashlib.sha256(ELENCO_BYTES).hexdigest(),
    "byPrefix": {"1": "debit", "169": "credit", "4": "credit"},
}

NATUREZAS = {"zz/fixture/plano": PLANO_NATUREZA}

# Tabelas que não são de natureza, por documento: nome do arquivo → conteúdo.
TABELAS = {"zz/fixture/split": {"limites.yaml": SPLIT_LIMITES},
           "zz/fixture/janelas": {"dias-nao-uteis.yaml": JANELAS_CALENDARIO}}

DOCS = {
    "zz/fixture/plano": (PLANO_CONTRACT, PLANO_TEMPLATE, PLANO_BINDING, None),
    "zz/fixture/fechado": (FECHADO_CONTRACT, FECHADO_TEMPLATE, FECHADO_BINDING, FECHADO_CONTAS),
    "zz/fixture/hierarquia": (HIER_CONTRACT, HIER_TEMPLATE, HIER_BINDING, None),
    "zz/fixture/janelas": (JANELAS_CONTRACT, JANELAS_TEMPLATE, JANELAS_BINDING, JANELAS_CONTAS),
    "zz/fixture/split": (SPLIT_CONTRACT, SPLIT_TEMPLATE, SPLIT_BINDING, None),
    "zz/fixture/semestral": (SEMESTRAL_CONTRACT, SEMESTRAL_TEMPLATE, SEMESTRAL_BINDING, None),
    "zz/fixture/exclusao": (EXCLUSAO_CONTRACT, EXCLUSAO_TEMPLATE, EXCLUSAO_BINDING, None),
    "zz/fixture/compara": (COMPARA_CONTRACT, COMPARA_TEMPLATE, COMPARA_BINDING, None),
}


# ---------------------------------------------------------------------------
# gêmeos — o par br.bcb.scr-3040 / br.bcb.scr-3042, com os ids reais porque a
# conferência (tools/gemeos.py) os nomeia. Fica fora de DOCS: só a conferência o usa.
# ---------------------------------------------------------------------------

ORIGINAL_ID = gemeos.ORIGINAL
TWIN_ID = gemeos.TWIN

_ORIGINAL_CONTRACT = {
    "apiVersion": APIV,
    "kind": "DocumentContract",
    "metadata": _meta(ORIGINAL_ID, "3040"),
    "parameters": [{"name": "dataBase", "type": "month", "required": True, "description": "Mês."}],
    "datasets": [
        {"name": "Doc3040", "description": "Cabeçalho.", "grain": "singleton",
         "fields": [{"name": "cnpj8", "type": "string", "length": 8, "required": True,
                     "description": "Raiz do CNPJ."}]},
        {"name": "Cli", "description": "Um cliente.", "grain": ["holder_id"], "nonEmpty": True,
         "consolidation": {"key": ["holder_id"], "columns": {"Seg": "first"}},
         "fields": [{"name": "holder_id", "type": "string", "required": True, "description": "Titular."},
                    {"name": "Seg", "type": "string", "required": True, "description": "Segmento."}]},
        {"name": "Op", "description": "Uma operação.", "childOf": {"dataset": "Cli"}, "grain": ["contract_id"],
         "fields": [{"name": "holder_id", "type": "string", "required": True, "description": "Titular."},
                    {"name": "contract_id", "type": "string", "required": True, "description": "Contrato."},
                    {"name": "Mod", "type": "string", "required": True, "pattern": "^[0-9]{4}$",
                     "description": "Modalidade."}]},
    ],
}

_ORIGINAL_TEMPLATE = """{# Fixture do 3040. #}
<?xml version="1.0" encoding="UTF-8"?>
<Doc3040 DtBase="{{ system.dataBase }}" CNPJ="{{ Doc3040.cnpj8 }}">
{%- for cli in Cli %}
  <Cli Cd="{{ cli.holder_id }}" Seg="{{ cli.Seg }}">
{%- for op in cli.Op %}
    <Op IPOC="{{ op.contract_id }}" Mod="{{ op.Mod }}" Cnpj="{{ Doc3040.cnpj8 }}">
    </Op>
{%- endfor %}
  </Cli>
{%- endfor %}
</Doc3040>
"""

_ORIGINAL_BINDING = {
    "apiVersion": APIV,
    "kind": "DocumentBinding",
    "contract": ORIGINAL_ID,
    "contractVersion": "1.0.0",
    "queries": [
        {"name": "org", "dataSource": "fonte_cadastro", "table": "organizacao"},
        {"name": "clientes", "dataSource": "fonte_x", "table": "cliente"},
        {"name": "operacoes", "dataSource": "fonte_x", "table": "operacao"},
    ],
    "datasets": {
        "Doc3040": {"from": {"query": "org"}, "fields": {"cnpj8": {"from": "query", "column": "documento"}}},
        "Cli": {"from": {"query": "clientes"},
                "fields": {"holder_id": {"from": "query", "column": "id"},
                           "Seg": {"from": "query", "column": "segmento"}}},
        "Op": {"from": {"query": "operacoes"}, "parentMatch": {"holder_id": "holder_id"},
               "fields": {"holder_id": {"from": "query", "column": "cliente_id"},
                          "contract_id": {"from": "query", "column": "id"},
                          "Mod": {"from": "query", "column": "modalidade"}}},
    },
    "manualOverrides": [],
}


def twins() -> dict:
    """O par de bundle: o 3042 sai do 3040 por código, como o contrato real o repete."""
    original = {"contract": deepcopy(_ORIGINAL_CONTRACT), "template": _ORIGINAL_TEMPLATE,
                "binding": deepcopy(_ORIGINAL_BINDING), "contas": None, "natureza": None}

    contract = deepcopy(_ORIGINAL_CONTRACT)
    contract["metadata"] = _meta(TWIN_ID, "3042")
    contract["datasets"][0]["name"] = "Doc3042"
    action = {"name": "TipoAcao", "type": "string", "domain": ["I", "A", "E"], "description": "Ação."}

    for ds in contract["datasets"][1:]:
        ds["fields"].append(deepcopy(action))
    contract["datasets"][1]["consolidation"]["columns"]["TipoAcao"] = "first"
    del contract["datasets"][1]["nonEmpty"]

    template = (_ORIGINAL_TEMPLATE.replace("Doc3040", "Doc3042").replace("<Cli", "<Cli" + gemeos.CLI_SNIPPET, 1)
                .replace("<Op", "<Op" + gemeos.OP_SNIPPET, 1))

    binding = deepcopy(_ORIGINAL_BINDING)
    binding["contract"] = TWIN_ID
    binding = {**binding, "datasets": {("Doc3042" if k == "Doc3040" else k): v
                                       for k, v in binding["datasets"].items()}}

    twin = {"contract": contract, "template": template, "binding": binding, "contas": None, "natureza": None}

    return {"br/bcb/scr-3040": original, "br/bcb/scr-3042": twin}


def _index_entry(contract: dict, path: str) -> dict:
    m = contract["metadata"]
    return {
        "id": m["id"], "path": path, "country": m["country"], "regulator": m["regulator"],
        "document": m["document"], "title": m["title"], "version": m["version"],
        "status": m["status"], "periodicity": m["periodicity"], "appliesTo": m["appliesTo"],
        "summary": "Fixture da suíte do validador.",
    }


def bundle() -> dict:
    """Os dados das fixtures, em estrutura — não em texto.

    As mutações da suíte operam AQUI, e não sobre o YAML serializado: uma prova
    escrita contra a indentação do dump quebra quando o dump muda de forma, e uma
    suíte que quebra por formatação é uma suíte que se aprende a ignorar.
    """
    return {
        path: {
            "contract": deepcopy(contract),
            "template": template,
            "binding": deepcopy(binding),
            "contas": deepcopy(contas),
            "natureza": deepcopy(NATUREZAS.get(path)),
            "tabelas": deepcopy(TABELAS.get(path, {})),
        }
        for path, (contract, template, binding, contas) in DOCS.items()
    }


def write(root: Path, data: dict) -> None:
    """Serializa um bundle (possivelmente mutado) como catálogo em `root`."""
    documents = []

    for path, parts in data.items():
        contract = parts["contract"]
        template = parts["template"]
        binding = parts["binding"]
        contas = parts["contas"]
        doc_dir = root / path
        (doc_dir / "schema").mkdir(parents=True, exist_ok=True)

        (doc_dir / "schema" / "leiaute.txt").write_text(
            "Material de curadoria de fixture — não é leiaute real.\n", encoding="utf-8")
        (doc_dir / "contract.yaml").write_text(
            yaml.safe_dump(contract, sort_keys=False, allow_unicode=True), encoding="utf-8")
        (doc_dir / "template.tpl").write_text(template, encoding="utf-8")
        (doc_dir / "binding.example.yaml").write_text(
            yaml.safe_dump(binding, sort_keys=False, allow_unicode=True), encoding="utf-8")

        if contas is not None:
            (doc_dir / "contas.yaml").write_text(
                yaml.safe_dump(contas, sort_keys=False, allow_unicode=True), encoding="utf-8")

        if parts.get("natureza") is not None:
            (doc_dir / "natureza.yaml").write_text(
                yaml.safe_dump(parts["natureza"], sort_keys=False, allow_unicode=True), encoding="utf-8")

        for source, table in (parts.get("tabelas") or {}).items():
            (doc_dir / source).write_text(
                yaml.safe_dump(table, sort_keys=False, allow_unicode=True), encoding="utf-8")

        documents.append(parts.get("indexEntry") or _index_entry(contract, path))

    elenco = root / ELENCO_PATH
    elenco.parent.mkdir(parents=True, exist_ok=True)
    elenco.write_bytes(ELENCO_BYTES)

    (root / "catalog.yaml").write_text(
        yaml.safe_dump({"apiVersion": APIV, "kind": "Catalog", "documents": documents},
                       sort_keys=False, allow_unicode=True),
        encoding="utf-8")


def build(root: Path) -> None:
    """Escreve o catálogo de fixtures válido — atalho para write(root, bundle())."""
    write(root, bundle())
