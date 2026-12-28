#!/usr/bin/env python3
# Copyright (c) 2026 Lerian Studio Ltd.
# Use of this source code is governed by the Elastic License 2.0
# that can be found in the LICENSE file.
"""Suíte do validador do catálogo — as provas de mutação, versionadas.

## Por que existe

Cada conferência de `validate.py` nasceu de um erro real que produziria arquivo
regulatório errado com aparência de certo, e cada uma foi provada quebrando o
catálogo de propósito e vendo a reprovação sair. Mas essas provas eram comandos
digitados à mão, que não sobrevivem à sessão.

Uma conferência sem prova versionada é uma conferência que amanhã pode estar frouxa
sem ninguém notar — e isso já aconteceu quatro vezes seguidas aqui: eu acrescentava
vocabulário ao validador (`rowSet`, `byRowClass`, `manualOverrides`) e esquecia a
precondição que o torna significativo. Duas vezes a frouxidão estava no caminho
gêmeo do que eu tinha acabado de corrigir.

O validador é a rede que impede um contrato regulatório errado de entrar. Ele merece
o rigor que impõe.

## Como funciona

Cada caso é uma MUTAÇÃO: parte do catálogo de fixtures válido (`fixtures.py`), quebra
exatamente uma coisa e exige que o validador reprove NOMEANDO o problema. Uma
mutação que deixa de reprovar é uma conferência que ficou frouxa.

As mutações operam sobre a ESTRUTURA das fixtures, não sobre o YAML serializado:
prova escrita contra indentação de dump quebra quando o dump muda de forma, e suíte
que quebra por formatação é suíte que se aprende a ignorar.

Só biblioteca padrão — o repositório carrega conteúdo regulatório e depende apenas de
pyyaml:

    python3 tools/test_validate.py
    python3 -m unittest discover -s tools -p 'test_*.py'
"""

from __future__ import annotations

import ast
import contextlib
import copy
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
from collections.abc import Callable, Iterator
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import yaml  # noqa: E402

import fixtures  # noqa: E402
import validate  # noqa: E402


def setUpModule() -> None:
    # O passo validate do CI liga CATALOG_REQUIRE_RELEASES; quem roda a suíte com ela exportada
    # não reprova as fixtures, que vivem fora de um checkout git. Cada teste da guarda a liga
    # quando precisa (ReleasedVersions.run_validate). Sem cleanup de módulo: o runner aninhado
    # de test_tirar_a_guarda_reprova_o_teste o dispararia e devolveria a variável no meio da suíte.
    os.environ.pop(validate.REQUIRE_RELEASES, None)


TOOLS = Path(__file__).resolve().parent
VALIDATE = TOOLS / "validate.py"

PLANO = "zz/fixture/plano"
FECHADO = "zz/fixture/fechado"
HIER = "zz/fixture/hierarquia"
JANELAS = "zz/fixture/janelas"
SPLIT = "zz/fixture/split"
SEMESTRAL = "zz/fixture/semestral"
EXCLUSAO = "zz/fixture/exclusao"
COMPARA = "zz/fixture/compara"


# ---------------------------------------------------------------------------
# Acessores — deixam a mutação legível como a frase do defeito que ela encena.
# ---------------------------------------------------------------------------

def dataset(contract: dict, name: str) -> dict:
    return next(d for d in contract["datasets"] if d["name"] == name)


def field(contract: dict, ds_name: str, f_name: str) -> dict:
    return next(f for f in dataset(contract, ds_name)["fields"] if f["name"] == f_name)


def query(binding: dict, name: str) -> dict:
    return next(q for q in binding["queries"] if q["name"] == name)


def parameter(contract: dict, name: str) -> dict:
    return next(p for p in contract["parameters"] if p["name"] == name)


def derived(bundle: dict, name: str = "movimento") -> dict:
    """O bloco `fromFilings` de um parâmetro de SEMESTRAL, para a mutação editar no lugar."""
    return parameter(bundle[SEMESTRAL]["contract"], name)["fromFilings"]


def warning(bundle: dict, index: int) -> dict:
    """Um aviso (`warnWhen`) de SPLIT: 0 noFiling, 1 filing, 2 hasRows."""
    return bundle[SPLIT]["contract"]["warnWhen"][index]


def warning_over_its_own_document(bundle: dict, kind: str) -> dict:
    """SPLIT com um aviso (`warnWhen`) que lê as entregas do próprio documento, na forma `kind`.

    `filing` é o aviso 1 e `noFiling` o 0. O teste do validador e o do motor chamam este mesmo construtor.
    """
    warning(bundle, {"filing": 1, "noFiling": 0}[kind])[kind]["document"] = "zz.fixture.split"
    return bundle


def with_reference(contract: dict) -> dict:
    """O contrato com duas substituições (S e R) e o recibo do que a substituição substitui."""
    parameter(contract, "tipoRemessa")["domain"] = ["I", "S", "R"]
    contract["parameters"].append(
        {"name": "recibo", "type": "string", "required": False, "pattern": "[0-9]{3}",
         "description": "Recibo da entrega substituída."})
    contract["filing"]["remittance"].update({"replacement": ["S", "R"], "reference": "recibo"})
    return contract


def having(bundle: dict) -> list:
    """O having de `por_titular` (HIER), escrito quando a fixture não o traz.

    `por_titular` é uma composição, e o motor não executa o having de uma composição
    (nem uma condição combinada), então o binding de referência válido não o declara;
    as mutações que conferem a forma dele o escrevem aqui. A forma que o motor executa
    é a de `having_on_a_table_read`.
    """
    return query(bundle[HIER]["binding"], "por_titular").setdefault("having", [{"anyOf": [
        {"field": "tipo", "operator": "eq", "values": ["PJ"]},
        {"field": "total", "operator": "gte", "values": ["100.00"]},
    ]}])


def having_on_a_table_read(bundle: dict) -> dict:
    """PLANO `saldos_por_rubrica`: um having sobre a leitura agregada de uma tabela, a forma que o motor executa."""
    query(bundle[PLANO]["binding"], "saldos_por_rubrica")["having"] = [
        {"field": "valor", "operator": "gt", "values": ["0"]}]
    return bundle


def having_on_a_narrowed_read(bundle: dict) -> dict:
    """SPLIT `movimentos`: um having numa leitura estreitada por `narrowBy`, que não é fonte do conjunto dividido."""
    query(bundle[SPLIT]["binding"], "movimentos")["having"] = [
        {"field": "creditos", "operator": "gt", "values": ["0"]}]
    return bundle


def having_on_a_split_source(bundle: dict) -> None:
    """SPLIT `pessoas`, a fonte particionada: sem `select` (uma consulta que agrega e seleciona o motor recusa
    ao carregar), agregada por contagem e com um having, que o motor não executa nela."""
    pessoas = query(bundle[SPLIT]["binding"], "pessoas")
    pessoas.pop("select", None)
    pessoas["aggregate"] = {"groupBy": ["tipo", "documento", "nome"],
                            "measures": [{"as": "quantas", "fn": "count", "of": "documento"}]}
    pessoas["having"] = [{"field": "quantas", "operator": "gt", "values": ["0"]}]


def count_and_quarter(bundle: dict) -> dict:
    """PLANO `saldos_por_rubrica` com as medidas `count` e `countDistinct` e um início de trimestre.

    O motor as lê; o teste do validador e o do motor chamam este mesmo construtor.
    """
    saldos = query(bundle[PLANO]["binding"], "saldos_por_rubrica")
    saldos["aggregate"]["measures"].extend([
        {"as": "linhas", "fn": "count", "of": "montante"},
        {"as": "rotas", "fn": "countDistinct", "of": "rota"},
    ])
    saldos["filters"].append({"field": "criado_em", "operator": "gte",
                              "values": [{"parameter": "dataBase", "at": "start", "of": "quarter"}]})
    return bundle


def quarter_at_the_end(bundle: dict) -> dict:
    """PLANO `saldos_por_rubrica`: o fim do período com `of: quarter` ao lado de `at: end`."""
    query(bundle[PLANO]["binding"], "saldos_por_rubrica")["filters"][1]["values"][0]["of"] = "quarter"
    return bundle


def gt_against_the_start(bundle: dict) -> dict:
    """SPLIT `saldo_anterior`: o fim exclusivo de um intervalo comparado com `gt` contra o start do período."""
    query(bundle[SPLIT]["binding"], "saldo_anterior")["filters"][0].update({"operator": "gt"})
    return bundle


def _saldo_gt_start_beside(bundle: dict, *more: dict) -> dict:
    """SPLIT `saldo_anterior`: o `gt` contra o start (o fim exclusivo de um intervalo) e mais as condições dadas."""
    gt_against_the_start(bundle)
    query(bundle[SPLIT]["binding"], "saldo_anterior")["filters"].extend(more)
    return bundle


def an_unread_query(bundle: dict, **extra: object) -> dict:
    """SPLIT: uma consulta que nenhum conjunto lê, a leitura em que o motor confere cada condição sem outro corte antes.

    As consultas que um conjunto lê têm as suas regras (sem filtro combinado, o having numa forma só); esta
    mostra só a conferência das pontas, em toda condição que o motor lê.
    """
    base = {"name": "lida_por_ninguem", "dataSource": "fonte_x", "table": "movimento"}
    base.update(extra)
    bundle[SPLIT]["binding"]["queries"].append(base)
    return bundle


SALDO_AGGREGATE = {"groupBy": ["documento"], "measures": [{"as": "saldo", "fn": "sum", "of": "valor"}]}
MES_END = {"field": "data_mov", "operator": "lt", "values": [{"parameter": "mes", "at": "end"}]}
MES_START_LTE = {"field": "data_mov", "operator": "lte", "values": [{"parameter": "mes", "at": "start"}]}


def gt_start_and_end_on_one_column(bundle: dict) -> dict:
    """SPLIT `saldo_anterior`: `gt` contra o start e `lt` contra o end do MESMO parâmetro, na mesma coluna."""
    return _saldo_gt_start_beside(bundle, dict(MES_END))


def gt_start_beside_other_parameter(bundle: dict) -> dict:
    """SPLIT `saldo_anterior`: `gt` contra o start de `mes` e `lt` contra o end de OUTRO parâmetro, na mesma coluna."""
    bundle[SPLIT]["contract"]["parameters"].append(
        {"name": "mesFim", "type": "month", "required": False, "closed": True, "description": "Outro mês."})
    return _saldo_gt_start_beside(bundle, {
        "field": "data_mov", "operator": "lt", "values": [{"parameter": "mesFim", "at": "end"}]})


def gte_start_and_lt_end(bundle: dict) -> dict:
    """SPLIT `saldo_anterior`: `gte` contra o start e `lt` contra o end do mesmo parâmetro, na mesma coluna."""
    filters = query(bundle[SPLIT]["binding"], "saldo_anterior")["filters"]
    filters[0].update({"operator": "gte"})
    filters.append(dict(MES_END))
    return bundle


def gt_start_beside_other_column(bundle: dict) -> dict:
    """SPLIT `saldo_anterior`: `gt` contra o start e `lt` contra o end do mesmo parâmetro, em colunas DIFERENTES."""
    return _saldo_gt_start_beside(bundle, dict(MES_END, field="data_fim"))


def count_distinct_on_its_narrowed_column(bundle: dict) -> dict:
    """SPLIT `movimentos`: um `countDistinct` numa leitura estreitada por `documento`, que está no `groupBy`."""
    query(bundle[SPLIT]["binding"], "movimentos")["aggregate"]["measures"].append(
        {"as": "contas_distintas", "fn": "countDistinct", "of": "conta"})
    return bundle


def civil_leaf(bundle: dict) -> dict:
    """A folha de SPLIT marcada `civilDate` (a abertura em `contas_sem_titular`)."""
    leaf = query(bundle[SPLIT]["binding"], "contas_sem_titular")["filters"][1]
    assert leaf.get("civilDate") is True, "a fixture perdeu a folha civilDate"
    return leaf


def rule(contract: dict, rule_id: str) -> dict:
    return next(r for r in contract["rules"] if r["id"] == rule_id)


def keep(bundle: dict, rule_id: str = "conta-reportavel") -> list:
    """As condições (`anyOf`) de uma regra keepWhen de SPLIT, para a mutação editar no lugar."""
    return rule(bundle[SPLIT]["contract"], rule_id)["transform"]["keepWhen"]["anyOf"]


def exceeds(bundle: dict) -> dict:
    """O primeiro `exceeds` de `conta-reportavel`: titular, por mês, contra o limite do tipo."""
    return keep(bundle)[2]["exceeds"]


def nifs_by_hand(bundle: dict, rows: list, **entry) -> dict:
    """FECHADO com `nifs` preenchido à mão (`rows`), e um campo opcional `pais` de duas posições.

    `nifs` é o conjunto aberto pendurado no singleton de topo, de grão `numero`:
    onde o motor aceita linhas escritas à mão.
    """
    dataset(bundle[FECHADO]["contract"], "nifs")["fields"].append(
        {"name": "pais", "type": "string", "required": False, "length": 2, "description": "País."})
    bundle[FECHADO]["binding"]["datasets"]["nifs"] = {"rows": rows, **entry}
    return bundle


def open_top_level_set_empty_only_when_declared(bundle: dict, non_empty: object = None) -> dict:
    """PLANO com `saldos`, conjunto aberto de topo, `emptyOnlyWhenDeclared: true` em vez de `nonEmpty: true`.

    É a forma dos conjuntos de topo do plano (operacoes, intrabancarias, usuarios). Com `non_empty`
    dado (False), o `nonEmpty` fica escrito ao lado. O teste do validador e o do motor chamam este
    mesmo construtor.
    """
    saldos = dataset(bundle[PLANO]["contract"], "saldos")
    saldos.pop("nonEmpty", None)
    saldos["emptyOnlyWhenDeclared"] = True
    if non_empty is not None:
        saldos["nonEmpty"] = non_empty
    return bundle


def ocorrencias(bundle: dict, entry: dict, **top) -> dict:
    """SEMESTRAL com `ocorrencias` (`emptyOnlyWhenDeclared`) escrito como `entry`, e `top` na raiz do binding."""
    bundle[SEMESTRAL]["binding"]["datasets"]["ocorrencias"] = entry
    bundle[SEMESTRAL]["binding"].update(top)
    return bundle


def nifs_from_query(bundle: dict) -> dict:
    """FECHADO com `nifs` lido da consulta `estoque`, sem `parentMatch`.

    `nifs` pende de `institution`, o singleton de topo: a única linha do pai é dona de
    toda linha filha, e o motor dispensa o par (`checkParentShape`, `topLevelOneRow`).
    """
    bundle[FECHADO]["binding"]["datasets"]["nifs"] = {
        "from": {"query": "estoque"},
        "fields": {"numero": {"from": "query", "column": "rota"}},
    }
    return bundle


def nested_singleton_parent(bundle: dict) -> dict:
    """FECHADO com um singleton (`sede`) pendurado em `institution` e um filho dele lendo consulta.

    O pai do filho é singleton mas é ele mesmo filho: o motor mantém a exigência do
    `parentMatch` (nada prova uma linha por linha do pai de cima).
    """
    datasets = bundle[FECHADO]["contract"]["datasets"]
    datasets.append(
        {"name": "sede", "description": "Sede da entidade.", "grain": "singleton",
         "childOf": {"dataset": "institution"},
         "fields": [{"name": "cidade", "type": "string", "required": False, "description": "Cidade."}]})
    datasets.append(
        {"name": "filiais", "description": "Filiais da sede.", "grain": ["numero"],
         "childOf": {"dataset": "sede"},
         "fields": [{"name": "numero", "type": "string", "required": True, "description": "Número."}]})
    bundle[FECHADO]["binding"]["datasets"]["sede"] = {
        "fields": {"cidade": {"from": "constant", "value": "Recife"}}}
    bundle[FECHADO]["binding"]["datasets"]["filiais"] = {
        "from": {"query": "estoque"},
        "fields": {"numero": {"from": "query", "column": "rota"}},
    }
    return bundle


def fechado_generatable(bundle: dict) -> dict:
    """FECHADO sem nada que bloqueie: a classe de fluxo lê a consulta, e o binding gera."""
    binding = bundle[FECHADO]["binding"]
    binding["generatable"] = True
    binding.pop("incompleteReason")
    binding.pop("incompleteFields")
    binding["datasets"]["linhas"]["fields"]["valor"]["byRowClass"][1] = {
        "when": {"rowSet": "measure", "equals": "flow"}, "from": "query", "column": "valor"}
    return bundle


def file_name(bundle: dict, doc: str, template: object, **filing) -> dict:
    """O documento `doc` com `filing.fileName` (e as outras chaves de `filing` dadas).

    PLANO e HIER saem em `xml`; os parâmetros escalares do PLANO são `dataBase` e
    `tipoRemessa`, e o HIER tem a lista `titularesPedidos`.
    """
    bundle[doc]["contract"]["filing"].update({"fileName": template, **filing})
    return bundle


def archived(bundle: dict, files: tuple = ("CONTAS.TXT", "SALDOS.TXT"), **block) -> dict:
    """O PLANO entregue como um zip, com um bloco archivefile por arquivo.

    As chaves de `block` trocam as de `filing.archive` (`None` tira a chave).
    """
    doc = bundle[PLANO]
    doc["contract"]["metadata"]["output"] = "zip"
    declared = {"fileName": "ENTREGA.ZIP", "files": list(files), **block}
    doc["contract"]["filing"]["archive"] = {key: value for key, value in declared.items() if value is not None}
    first, *others = files or ["CONTAS.TXT"]
    doc["template"] = (
        f'{{% archivefile "{first}" %}}{doc["template"]}{{% endarchivefile %}}\n'
        + "".join(f'{{% archivefile "{name}" %}}fim{{% endarchivefile %}}\n' for name in others))
    return bundle


def every_layout_form(bundle: dict) -> dict:
    """O PLANO num zip, escrito em toda forma de leiaute que o motor aceita (archive-blocks.go).

    O marcador em maiúscula; tabulação e marcas de corte na tag; aspas simples; e blocos
    que o motor não roda: num comentário de uma linha, num verbatim e num comment.
    """
    data = archived(bundle)
    doc = data[PLANO]
    contas = '{% archivefile "CONTAS.TXT" %}'
    saldos = '{% archivefile "SALDOS.TXT" %}fim'
    assert contas in doc["template"] and saldos in doc["template"], "o archived mudou: ajuste os dois replace"
    doc["template"] = ("{# reporter:output-encoding=ISO-8859-1 #}{% autoescape off %}"
                       + doc["template"]
                       .replace(contas, '{%- archivefile\t"CONTAS.TXT" -%}')
                       .replace(saldos,
                                "{% archivefile 'SALDOS.TXT' %}fim{# {% archivefile \"VELHO.TXT\" %} #}"
                                '{% verbatim %}{% archivefile "CRU.TXT" %}{% endverbatim %}')
                       + "{% endautoescape %}"
                       + '{% comment %}{% archivefile "VELHO.TXT" %}{% endcomment %}')
    return data


def read_through_plain(bundle: dict) -> dict:
    """O PLANO com o valor lido por `c._plain.valor` no lugar de `c.valor` (o campo sem formatação)."""
    doc = bundle[PLANO]
    assert "{{ c.valor }}" in doc["template"], "o PLANO mudou: ajuste o replace"
    doc["template"] = doc["template"].replace("{{ c.valor }}", "{{ c._plain.valor }}")
    return bundle


def relayout(bundle: dict, edit: Callable[[str], str]) -> dict:
    """O PLANO como zip, com o template trocado por `edit(template)`."""
    archived(bundle)
    bundle[PLANO]["template"] = edit(bundle[PLANO]["template"])
    return bundle


def excludes(bundle: dict, **block) -> dict:
    """FECHADO com `filing.excludes` trocado: as chaves dadas sobre o da fixture.

    O da fixture é o que o motor aceita: `reciboExcluido`, string, no período, e
    `documents: [zz.fixture.plano]`.
    """
    bundle[FECHADO]["contract"]["filing"]["excludes"].update(block)
    return bundle


def hier_excluding(bundle: dict) -> dict:
    """HIER, que é dividido (`splitBy: titulares`), com um `excludes` que valeria sem a divisão."""
    contract = bundle[HIER]["contract"]
    contract["parameters"].append(
        {"name": "reciboExcluido", "type": "string", "required": False, "description": "Recibo excluído."})
    contract["filing"]["period"].append("reciboExcluido")
    contract["filing"]["excludes"] = {"parameter": "reciboExcluido", "documents": ["zz.fixture.plano"]}
    return bundle


def split_by(bundle: dict, doc: str, name: object) -> dict:
    """O documento `doc` dividido pelo conjunto `name`; JANELAS, sem bloco `filing`, ganha um."""
    bundle[doc]["contract"].setdefault("filing", {})["splitBy"] = name
    return bundle


def hier_with_no_period_to_derive(bundle: dict) -> dict:
    """HIER sem `period` e sem parâmetro de onde derivá-lo; o template deixa de ler `system`, que não há."""
    hier = bundle[HIER]
    hier["contract"]["filing"].pop("period")
    hier["contract"]["parameters"] = []
    header = "|H|{{ system.dataBase }}|{{ system.periods.dataBase.start }}|{{ system.periods.dataBase.end }}|"
    assert hier["template"].count(header) == 1
    hier["template"] = hier["template"].replace(header, "|H|")
    return bundle


def event_id(bundle: dict, **block) -> dict:
    """FECHADO com `filing.eventId` trocado: as chaves dadas sobre o da fixture."""
    bundle[FECHADO]["contract"]["filing"]["eventId"].update(block)
    return bundle


def chained_filter(bundle: dict, **value) -> dict:
    """HIER com `detalhado` filtrado pelos titulares que `por_titular` entrega.

    O filtro encadeado: os valores do `in` são uma coluna de outra consulta do binding.
    Sem argumentos é o caso válido; `value` troca chaves do valor de consulta.
    """
    source = {"query": "por_titular", "column": "titular", **value}
    query(bundle[HIER]["binding"], "detalhado")["filters"] = [
        {"field": "titular", "operator": "in", "values": [source]}]
    return bundle


def with_calendar(bundle: dict) -> dict:
    """SPLIT publicando o calendário de dias úteis (o do JANELAS), que a derivada por linha lê."""
    bundle[SPLIT]["contract"]["metadata"].setdefault("sourceOfTruth", {})["calendar"] = "dias-nao-uteis.yaml"
    bundle[SPLIT].setdefault("tabelas", {})["dias-nao-uteis.yaml"] = bundle[JANELAS]["tabelas"]["dias-nao-uteis.yaml"]
    return bundle


def row_calendar(bundle: dict) -> dict:
    """SPLIT com calendário e uma composição sobre `contas` que deriva o fim do dia útil anterior ao
    encerramento e guarda as contas encerradas antes dele (`encerrada_em lt corte`): o caso válido."""
    with_calendar(bundle)
    bundle[SPLIT]["binding"]["queries"].append(
        {"name": "encerradas_antes_do_corte", "from": "contas",
         "derive": [{"as": "corte", "from": "encerrada_em", "apply": "previousBusinessDayEnd"}],
         "filters": [{"field": "saldo", "operator": "lt", "values": [{"column": "corte"}]}]})
    return bundle


def row_query(bundle: dict) -> dict:
    """A composição de `row_calendar`, para a mutação editar no lugar."""
    return query(bundle[SPLIT]["binding"], "encerradas_antes_do_corte")


def exclusion_excludes(bundle: dict) -> dict:
    """O bloco `filing.excludes` de EXCLUSAO, para a mutação editar no lugar."""
    return bundle[EXCLUSAO]["contract"]["filing"]["excludes"]


def with_remittance(bundle: dict, **remittance) -> dict:
    """EXCLUSAO com remessa (`tipo`, I ou S) e o parâmetro `anterior`, que a mutação pode nomear referência."""
    contract = bundle[EXCLUSAO]["contract"]
    contract["parameters"] += [
        {"name": "tipo", "type": "string", "required": True, "domain": ["I", "S"], "description": "Remessa."},
        {"name": "anterior", "type": "string", "required": False, "pattern": "[0-9]{3}",
         "description": "Recibo da entrega substituída."},
    ]
    contract["filing"]["remittance"] = {"parameter": "tipo", "original": "I", "replacement": "S", **remittance}
    return bundle


def set_unless(bundle: dict) -> dict:
    """O bloco `setUnless` da regra `saldo-sem-limite` de SPLIT, para a mutação editar no lugar."""
    return rule(bundle[SPLIT]["contract"], "saldo-sem-limite")["transform"]["setUnless"]


# Por que uma mutação é regra só do catálogo (`engine=False`): o motor não a recusa na
# carga do contrato nem no plano do binding de referência, que é o que a prova pelo motor
# (test_engine_parity.py) roda.
CATALOG_ONLY_FORMAT = (
    "o formato do valor (format.pattern contra escala e separadores) é regra do catálogo: o motor "
    "confere cada valor escrito na geração, não o contrato na carga")
CATALOG_ONLY_CROSS_DOCUMENT = (
    "regra entre documentos, só do catálogo: o motor não tem o catálogo na carga e julga o "
    "documento nomeado na requisição")
CATALOG_ONLY_SELF_REFERENCE = (
    "regra só do catálogo: o motor não recusa um documento que se nomeia; o catálogo recusa, "
    "porque uma entrega não depende das suas próprias entregas")
CATALOG_ONLY_AT_GENERATION = (
    "o motor recusa só na geração (dataset.Spec.Validate, por AggregationSpec na extração), fora "
    "da carga e do plano que a conformidade roda")
CATALOG_ONLY_READINESS_WARNING = (
    "o motor aceita no plano e avisa na prontidão: um binding assim gerou antes no Reporter, "
    "e recusá-lo no Build quebraria o binding e o rascunho congelado sobre ele; o catálogo, "
    "que não tem binding publicado nessa forma, continua recusando")


def compara(bundle: dict) -> dict:
    """O contrato de COMPARA, o documento que compara com a entrega aceita."""
    return bundle[COMPARA]["contract"]


def mark(bundle: dict, ds_name: str = "operacoes") -> dict:
    """O campo de marca (`acao`) de um conjunto de COMPARA."""
    return field(compara(bundle), ds_name, "acao")


def removal(bundle: dict, **change) -> dict:
    """COMPARA com o `change` da marca de `operacoes` trocado: as chaves dadas sobre as da fixture."""
    mark(bundle)["change"].update(change)
    return bundle


def operacoes_remove_when(bundle: dict, **when) -> dict:
    """COMPARA com a condição de exclusão de `operacoes` (modo explícito) trocada: `when` sobre a da fixture."""
    mark(bundle)["change"]["removedWhen"].update(when)
    return bundle


def by_absence(bundle: dict) -> dict:
    """COMPARA em que `operacoes` exclui pela ausência, como `clientes`: sem `removedWhen`."""
    mark(bundle)["change"].pop("removedWhen")
    return bundle


def never_removes(bundle: dict) -> dict:
    """COMPARA em que nenhum dos dois conjuntos marcados exclui: a marca só tem added e changed."""
    for name in ("clientes", "operacoes"):
        mark(bundle, name)["change"].pop("removed")
    mark(bundle)["change"].pop("removedWhen")
    return bundle


def derived_from(bundle: dict, ds_name: str, source: str) -> dict:
    """COMPARA com um campo `curto` de um conjunto, cortado de `source`."""
    dataset(compara(bundle), ds_name)["fields"].append(
        {"name": "curto", "type": "string", "required": False, "length": 1, "prefixOf": source,
         "description": "Primeira posição."})
    return bundle


def second_mark(bundle: dict) -> dict:
    dataset(compara(bundle), "clientes")["fields"].append(
        {"name": "acao2", "type": "string", "required": False, "domain": ["I", "A"],
         "change": {"added": "I", "changed": "A"}, "description": "Segunda marca."})
    return bundle


def contains_on(bundle: dict, target: str) -> dict:
    compara(bundle)["rules"] = [
        {"id": "tem-titular", "severity": "error", "appliesTo": target,
         "check": {"contains": {"field": "titular" if target == "clientes" else "contrato", "values": ["1"]}}}]
    return bundle


def extra_period(bundle: dict) -> dict:
    """COMPARA com um período de entrega que o PLANO, do alcance, não declara."""
    contract = compara(bundle)
    contract["parameters"].append(
        {"name": "ano", "type": "string", "required": False, "description": "Ano."})
    contract["filing"]["period"] = ["dataBase", "ano"]
    return bundle


def mapped_mark(bundle: dict) -> dict:
    """COMPARA com o binding mapeando a marca de `clientes` a uma coluna."""
    bundle[COMPARA]["binding"]["datasets"]["clientes"]["fields"]["acao"] = {"from": "query", "column": "acao"}
    return bundle


def _saldos_codigo(bundle: dict) -> dict:
    """A origem do campo `saldos.codigo` do binding de PLANO: uma leitura de consulta."""
    return bundle[PLANO]["binding"]["datasets"]["saldos"]["fields"]["codigo"]


def _classe_valor(bundle: dict, index: int) -> dict:
    """O caso `index` de byRowClass do campo `linhas.valor` de FECHADO (0 lê a consulta, 1 é manual)."""
    return bundle[FECHADO]["binding"]["datasets"]["linhas"]["fields"]["valor"]["byRowClass"][index]


def _plano_also(bundle: dict) -> dict:
    """PLANO com uma fonte adicional em `saldos` (uma leitura de outra tabela); devolve os campos dela."""
    binding = bundle[PLANO]["binding"]
    binding["queries"].append({"name": "saldos_legado", "dataSource": "fonte_y", "table": "lancamento_legado",
                               "select": ["rota", "valor", "natureza"]})
    fields = {"codigo": {"from": "query", "column": "rota"},
              "valor": {"from": "query", "column": "valor"},
              "naturezaRegistrada": {"from": "query", "column": "natureza", "whenBlank": "-"}}
    binding["datasets"]["saldos"]["also"] = [{"from": {"query": "saldos_legado"}, "fields": fields}]
    return fields


class Mutation:
    """Uma quebra deliberada e a reprovação que ela deve provocar.

    `expect` é um fragmento da mensagem, porque a asserção é sobre o QUE a
    ferramenta diz: uma mensagem que não nomeia o problema não ajuda quem escreveu o
    contrato, e a conferência existe para ajudar.

    `engine` diz se o MOTOR também recusa a quebra, e `test_engine_parity.py` o prova
    rodando a conformidade do Reporter sobre o catálogo mutado:
      * True — o motor recusa o documento mutado (na carga do contrato, na leitura e no
        plano do binding de referência, ou no julgamento do leiaute);
      * False — regra só do catálogo, e `catalog_only` diz por quê (o motor só a vê na
        requisição, ou só na geração, ou não a tem);
      * None — mutação de antes da prova pelo motor, ainda não conferida contra ele.
    """

    def __init__(
        self,
        ident: str,
        why: str,
        apply: Callable[[dict], object],
        expect: str,
        engine: bool | None = None,
        catalog_only: str = "",
    ) -> None:
        self.ident = ident
        self.why = why
        self.apply = apply
        self.expect = expect
        self.engine = engine
        self.catalog_only = catalog_only

    def __str__(self) -> str:
        return f"{self.ident}: {self.why}"


def _mutate_template(bundle: dict, doc: str, old: str, new: str) -> None:
    """Template é texto, então aqui a substituição textual é a forma natural."""
    text = bundle[doc]["template"]
    assert old in text, f"template de {doc} não contém {old!r}"
    bundle[doc]["template"] = text.replace(old, new, 1)


def _ispb_block_without_guard() -> str:
    """O trecho ISPB→COMPE gerado, com a guarda de ISPB vazio tirada à mão."""
    import ispb_compe

    block = ispb_compe.render_block("ispb", ispb_compe.read_codes())
    guard = '{% if ispb == None or ispb == "" %}999{% else %}'
    assert block.startswith(guard) and block.endswith("{% endif %}")
    return "{# ISPB_COMPE_BLOCK: ispb #}" + block[len(guard):-len("{% endif %}")] + ispb_compe.END



def _cnpj_reason_without_guard() -> str:
    """O trecho do motivo do CNPJ em branco, com a guarda de ISPB vazio tirada à mão."""
    import ispb_cnpj

    reason = ispb_cnpj.render_reason("ispb", "observacao", ispb_cnpj.read_cnpjs())
    guard = ('{% if ispb == None or ispb == "" %}{% if observacao %}; {% endif %}'
             + ispb_cnpj.REASON + "{% else %}")
    assert reason.startswith(guard) and reason.endswith("{% endif %}")
    return ("{# ISPB_CNPJ_REASON: ispb observacao #}" + reason[len(guard):-len("{% endif %}")]
            + ispb_cnpj.END_REASON)

ORIGINAL = "br/bcb/scr-3040"
TWIN = "br/bcb/scr-3042"


def _with_twins(bundle: dict, mutate: Callable[[dict], object]) -> None:
    """Junta o par de gêmeos ao bundle e quebra uma coisa nele."""
    bundle.update(fixtures.twins())
    mutate(bundle)


def _with_all_twins() -> dict:
    return {**fixtures.bundle(), **fixtures.twins()}


def _original_op(bundle: dict) -> dict:
    return dataset(bundle[ORIGINAL]["contract"], "Op")


def _twin_cli(bundle: dict) -> dict:
    return dataset(bundle[TWIN]["contract"], "Cli")


MUTATIONS: list[Mutation] = [
    # ---------------------------------------------------------------- template
    Mutation(
        "template-campo-inexistente",
        "template posiciona campo que o contrato não declara",
        lambda b: _mutate_template(b, PLANO, "{{ c.codigo }}", "{{ c.naoDeclarado }}"),
        "que o contrato não declara",
    ),
    Mutation(
        "template-formatacao-duplicada",
        "formatação reaparece no template e pode divergir do contrato sem árbitro",
        lambda b: _mutate_template(b, PLANO, "{{ c.valor }}", "{{ c.valor|decimal:2 }}"),
        "Formato e sinal são propriedades do campo",
    ),
    Mutation(
        "template-comentario-multilinha",
        "pongo2 recusa salto de linha em {# #}: o template fica imparseável",
        lambda b: _mutate_template(
            b, PLANO, "{# Define apenas posição e sintaxe. #}",
            "{# Define apenas\n   posição e sintaxe. #}"),
        "comentário multi-linha",
    ),
    Mutation(
        "template-comentario-desbalanceado",
        "abertura sem fechamento leva o resto do arquivo embora em silêncio",
        lambda b: _mutate_template(
            b, PLANO, "{# Define apenas posição e sintaxe. #}", "{# Define apenas posição"),
        "desbalanceados",
    ),
    Mutation(
        "loop-aninhado-pai-errado",
        "filha alcançada pelo pai errado é seção que o render nunca popula",
        lambda b: _mutate_template(b, HIER, "for d in r.detalhes", "for d in t.detalhes"),
        "não resolve para nenhum conjunto",
    ),
    Mutation(
        "template-campo-inexistente-numa-condicao",
        "um campo posto numa condição é lido como o de um `{{ }}`: nome trocado ali não passa calado",
        lambda b: _mutate_template(b, HIER, "|R|{{ r.codTitular }}|",
                                   "|R|{% if r.campoFantasma %}{{ r.codTitular }}{% endif %}|"),
        "template usa resumos.campoFantasma, que o contrato não declara",
    ),
    Mutation(
        "template-campo-inexistente-num-argumento-de-macro",
        "o campo passado a uma macro (`{{ ascii(r.x) }}`) é posicionado por ela; nome trocado ali não passa",
        lambda b: _mutate_template(b, HIER, "{{ r.total }}", "{{ fmt(r.totalFantasma) }}"),
        "template usa resumos.totalFantasma, que o contrato não declara",
    ),

    # ------------------------------------------------- separação de camadas
    Mutation(
        "contrato-com-agregacao",
        "regra de extração no contrato congela a forma da origem de UM cliente",
        lambda b: dataset(b[PLANO]["contract"], "saldos").update(
            {"aggregation": {"groupBy": ["rota"]}}),
        "pertence ao binding",
    ),
    Mutation(
        "contrato-com-datasource",
        "nome de fonte no contrato é dado do cliente vazando para a camada errada",
        lambda b: dataset(b[PLANO]["contract"], "saldos").update({"dataSource": "fonte_x"}),
        "pertence ao binding",
    ),
    Mutation(
        "contrato-com-coluna",
        "coluna no contrato é acoplamento ao esquema de um cliente",
        lambda b: field(b[PLANO]["contract"], "saldos", "codigo").update({"column": "rota"}),
        "pertence ao binding",
    ),

    # ------------------------------------------------------ índice x contrato
    Mutation(
        "indice-divergente",
        "índice anuncia versão diferente da do contrato",
        # Fixa a entrada do índice ANTES de mudar o contrato: nas fixtures o índice é
        # derivado do contrato, então sem fixar ele acompanharia a mudança e nada
        # divergiria — a mutação testaria o nada.
        lambda b: (b[PLANO].__setitem__("indexEntry", fixtures._index_entry(
                       b[PLANO]["contract"], PLANO)),
                   b[PLANO]["contract"]["metadata"].update({"version": "9.9.9"})),
        "diverge do contrato",
    ),

    # ---------------------------------------------------------------- regras
    Mutation(
        "regra-para-conjunto-inexistente",
        "regra apontando para conjunto que não existe nunca é aplicada",
        lambda b: rule(b[PLANO]["contract"], "sem-duplicata").update(
            {"appliesTo": "conjuntoFantasma"}),
        "que não é um conjunto do contrato",
    ),
    Mutation(
        "regra-duplicada",
        "duas regras com o mesmo id: uma silencia a outra",
        lambda b: b[PLANO]["contract"]["rules"].append(
            dict(rule(b[PLANO]["contract"], "sem-duplicata"))),
        "duplicada",
    ),

    # ------------------------------------- estrutura: hierarquia e referência
    Mutation(
        "childof-pai-inexistente",
        "conjunto filho de pai que não existe nunca é populado",
        lambda b: dataset(b[HIER]["contract"], "detalhes")["childOf"].update(
            {"dataset": "paiFantasma"}),
        "que não existe",
    ),
    # Um campo declara só o que o motor lê dele (readField). refersTo, equalsSumOf,
    # requiredWhen e forbiddenWhen são da gramática e o motor ainda não os executa num
    # campo: recusa o contrato que os declara, e o catálogo também.
    Mutation(
        "campo-chave-desconhecida",
        "uma chave de campo que o motor não lê é um contrato que ele recusa na instalação",
        lambda b: field(b[PLANO]["contract"], "saldos", "valor").update({"mask": "0,00"}),
        "saldos.valor declara 'mask', que um campo não tem",
        engine=True,
    ),
    Mutation(
        "campo-com-refersto",
        "integridade referencial num campo é da gramática e o motor não a executa",
        lambda b: field(b[HIER]["contract"], "resumos", "codTitular").update(
            {"refersTo": {"dataset": "titulares", "field": "codigo"}}),
        "declara 'refersTo', que um campo não tem — é da gramática, e o motor ainda não a executa",
        engine=True,
    ),
    Mutation(
        "campo-com-equalssumof",
        "a reconciliação num campo é da gramática e o motor não a executa",
        lambda b: field(b[HIER]["contract"], "resumos", "total").update(
            {"equalsSumOf": {"dataset": "detalhes", "field": "valor"}}),
        "declara 'equalsSumOf', que um campo não tem",
        engine=True,
    ),
    Mutation(
        "campo-com-requiredwhen",
        "o obrigatório condicional num campo é da gramática e o motor não o executa",
        lambda b: field(b[HIER]["contract"], "titulares", "cnpj").update(
            {"requiredWhen": {"field": "tipo", "equals": "PJ"}}),
        "declara 'requiredWhen', que um campo não tem",
        engine=True,
    ),
    Mutation(
        "campo-com-forbiddenwhen",
        "o proibido condicional num campo é da gramática e o motor não o executa",
        lambda b: field(b[HIER]["contract"], "titulares", "cnpj").update(
            {"forbiddenWhen": {"field": "tipo", "equals": "PF"}}),
        "declara 'forbiddenWhen', que um campo não tem",
        engine=True,
    ),

    # -------------------------------------------- forma do binding: reprova, nunca estoura
    Mutation(
        "binding-datasets-em-lista",
        "datasets é um mapa do nome de cada conjunto ao mapeamento dele",
        lambda b: b[PLANO]["binding"].update({"datasets": ["saldos"]}),
        "`datasets` do binding é ['saldos']",
        engine=True,
    ),
    Mutation(
        "binding-conjunto-nao-mapa",
        "o mapeamento de um conjunto é um mapa",
        lambda b: b[PLANO]["binding"]["datasets"].update({"saldos": ["x"]}),
        "o conjunto 'saldos' do binding é ['x']",
        engine=True,
    ),
    Mutation(
        "binding-fields-nao-mapa",
        "os campos de um conjunto são um mapa do campo à origem",
        lambda b: b[PLANO]["binding"]["datasets"]["saldos"].update({"fields": ["valor"]}),
        "os `fields` do conjunto 'saldos' são ['valor']",
        engine=True,
    ),
    Mutation(
        "binding-campo-nao-mapa",
        "a origem de um campo é um mapa",
        lambda b: b[PLANO]["binding"]["datasets"]["saldos"]["fields"].update({"valor": ["saldo"]}),
        "saldos.valor é ['saldo']; a origem de um campo é um mapa",
        engine=True,
    ),
    Mutation(
        "binding-campo-from-lista",
        "a origem é uma palavra",
        lambda b: b[PLANO]["binding"]["datasets"]["saldos"]["fields"]["valor"].update({"from": ["query"]}),
        "saldos.valor resolve por ['query']",
        engine=True,
    ),
    Mutation(
        "binding-caso-de-classe-nao-mapa",
        "um caso de byRowClass é um mapa com when e from",
        lambda b: b[FECHADO]["binding"]["datasets"]["linhas"]["fields"]["valor"].update({"byRowClass": ["x"]}),
        "linhas.valor.byRowClass[0] é 'x'",
        engine=True,
    ),
    Mutation(
        "binding-caso-de-classe-from-lista",
        "a origem de um caso é uma palavra",
        lambda b: b[FECHADO]["binding"]["datasets"]["linhas"]["fields"]["valor"]["byRowClass"][0].update(
            {"from": ["query"]}),
        "linhas.valor.byRowClass[0] resolve por ['query']",
        engine=True,
    ),
    Mutation(
        "manual-overrides-nao-lista",
        "manualOverrides é uma lista",
        lambda b: b[PLANO]["binding"].update({"manualOverrides": 7}),
        "`manualOverrides` não é uma lista",
        engine=True,
    ),
    Mutation(
        "consulta-nome-em-lista",
        "o nome de uma consulta é texto",
        lambda b: b[HIER]["binding"]["queries"][0].update({"name": ["base_titulares"]}),
        "tem name ['base_titulares']; o nome de uma consulta é texto",
        engine=True,
    ),
    Mutation(
        "consulta-from-em-lista",
        "uma composição compõe sobre UMA consulta, pelo nome",
        lambda b: query(b[HIER]["binding"], "por_titular").update({"from": ["movimento"]}),
        "compõe sobre ['movimento'], que não é um nome",
        engine=True,
    ),
    Mutation(
        "junte-de-consulta-em-lista",
        "um junte traz UMA consulta, pelo nome",
        lambda b: query(b[HIER]["binding"], "movimento")["join"][0].update({"query": ["base_titulares"]}),
        "junta com ['base_titulares'], que não é um nome",
        engine=True,
    ),
    Mutation(
        "medidas-que-nao-sao-lista",
        "as medidas de uma agregação são uma lista",
        lambda b: query(b[HIER]["binding"], "por_titular")["aggregate"].update({"measures": 7}),
        "as medidas são 7",
        engine=True,
    ),
    Mutation(
        "parentmatch-que-nao-e-mapa",
        "o pareamento com o pai é um mapa da chave do pai à coluna",
        lambda b: b[HIER]["binding"]["datasets"]["detalhes"].update({"parentMatch": 7}),
        "detalhes.parentMatch é 7",
        engine=True,
    ),

    # -------------------------------------------- hierarquia de um conjunto aberto
    # O código de cada linha se parte em níveis, e as contas-mãe são escritas pelo motor:
    # com dígito verificador, ele precisa dos pesos (readHierarchy, readOpenHierarchy).
    Mutation(
        "hierarquia-digito-sem-pesos",
        "as linhas de cima seriam códigos que ninguém escreveu",
        lambda b: dataset(b[PLANO]["contract"], "saldos")["hierarchy"].pop("checkDigitWeights"),
        "tem dígito verificador e nenhum checkDigitWeights",
        engine=True,
    ),
    Mutation(
        "hierarquia-pesos-de-mais",
        "um peso por posição: um a mais é uma posição que o código não tem",
        lambda b: dataset(b[PLANO]["contract"], "saldos")["hierarchy"]["checkDigitWeights"].append(1),
        "declara 10 checkDigitWeights para 9 posições",
        engine=True,
    ),
    Mutation(
        "hierarquia-pesos-para-dois-digitos",
        "a soma ponderada escreve um dígito só",
        lambda b: dataset(b[PLANO]["contract"], "saldos")["hierarchy"].update({"checkDigit": 2}),
        "declara checkDigitWeights para 2 dígitos verificadores",
        engine=True,
    ),
    Mutation(
        "hierarquia-modulo-fora-da-faixa",
        "o resto de um módulo 11 tem duas posições",
        lambda b: dataset(b[PLANO]["contract"], "saldos")["hierarchy"].update({"checkDigitModulus": 11}),
        "declara checkDigitModulus 11",
        engine=True,
    ),
    Mutation(
        "hierarquia-nivel-de-largura-zero",
        "um nível sem posição não é nível",
        lambda b: dataset(b[PLANO]["contract"], "saldos")["hierarchy"].update({"levels": [1, 0, 1]}),
        "cada nível tem ao menos uma posição",
        engine=True,
    ),
    Mutation(
        "hierarquia-sem-niveis",
        "uma hierarquia sem níveis não descreve código nenhum",
        lambda b: dataset(b[PLANO]["contract"], "saldos")["hierarchy"].update({"levels": []}),
        "saldos.hierarchy.levels é []",
        engine=True,
    ),
    Mutation(
        "hierarquia-chave-desconhecida",
        "uma chave que o motor não lê",
        lambda b: dataset(b[PLANO]["contract"], "saldos")["hierarchy"].update({"separator": "."}),
        "saldos.hierarchy declara 'separator', que uma hierarquia não tem",
        engine=True,
    ),
    Mutation(
        "hierarquia-nao-mapeamento",
        "uma hierarquia é um mapeamento",
        lambda b: dataset(b[PLANO]["contract"], "saldos").update({"hierarchy": [1, 1, 1]}),
        "uma hierarquia é um mapeamento",
        engine=True,
    ),
    Mutation(
        "hierarquia-em-singleton",
        "a hierarquia descreve o código do grão, e um singleton não tem grão",
        lambda b: dataset(b[PLANO]["contract"], "institution").update(
            {"hierarchy": {"levels": [1, 1]}}),
        "precisa de um grão de exatamente uma chave",
        engine=True,
    ),

    # -------------------------------------------- calendário de dias úteis
    Mutation(
        "calendario-ausente",
        "o corte por dia útil lê o calendário que o contrato publica",
        lambda b: b[JANELAS]["contract"]["metadata"]["sourceOfTruth"].pop("calendar"),
        "corta o parâmetro 'dataBase' por dias úteis, e o contrato não publica calendário",
        engine=True,
    ),
    Mutation(
        "calendario-arquivo-inexistente",
        "o motor carrega o calendário com o contrato",
        lambda b: b[JANELAS]["tabelas"].pop("dias-nao-uteis.yaml"),
        "cita dias-nao-uteis.yaml, que não existe na pasta do documento",
        engine=True,
    ),
    Mutation(
        "calendario-de-outro-tipo",
        "um arquivo que não é calendário não diz dia útil nenhum",
        lambda b: b[JANELAS]["tabelas"]["dias-nao-uteis.yaml"].update({"kind": "DocumentRowSet"}),
        "um calendário é 'BusinessCalendar'",
        engine=True,
    ),
    Mutation(
        "calendario-sem-covers",
        "um calendário responde só pelos dias que cobre",
        lambda b: b[JANELAS]["tabelas"]["dias-nao-uteis.yaml"].pop("covers"),
        "cujo covers é None",
        engine=True,
    ),

    # -------------------------------------------- junte de consulta
    Mutation(
        "junte-sem-select",
        "a consulta que junta outra precisa saber o que as suas linhas carregam",
        lambda b: query(b[HIER]["binding"], "movimento").pop("select"),
        "consulta 'movimento'.join junta uma consulta mas nem seleciona nem agrupa",
        engine=True,
    ),
    Mutation(
        "junte-de-parceira-sem-select",
        "o que a parceira traz tem de ser conhecido",
        lambda b: query(b[HIER]["binding"], "base_titulares").pop("select"),
        "traz 'base_titulares', que nem seleciona nem agrupa",
        engine=True,
    ),
    Mutation(
        "junte-nome-dos-dois-lados",
        "um nome que os dois lados entregam seria lido do lado errado",
        lambda b: query(b[HIER]["binding"], "movimento")["select"].append("titular"),
        "traz 'titular' de 'base_titulares', que 'movimento' também entrega",
        engine=True,
    ),

    # -------------------------------------------- pareamento com o pai
    Mutation(
        "parentmatch-sem-chave-do-grao",
        "a linha do pai é identificada pelo grão inteiro",
        lambda b: b[SPLIT]["binding"]["datasets"]["conta"]["parentMatch"].pop("tipo"),
        "conta.parentMatch não diz que coluna carrega 'tipo'",
        engine=True,
    ),

    Mutation(
        "parentmatch-coluna-que-nenhum-campo-le",
        "as linhas pareadas carregam campos, e nenhum campo do filho carrega a coluna do pareamento",
        lambda b: b[HIER]["binding"]["datasets"]["detalhes"]["fields"]["codTitular"].update({"column": "ident"}),
        "detalhes.parentMatch pareia 'codTitular' de resumos pela coluna 'titular', e nenhum campo de detalhes",
        engine=False,
        catalog_only=CATALOG_ONLY_READINESS_WARNING,
    ),

    # -------------------------------------------- o que o motor carrega e não executa
    # O binding de referência é o que o cliente copia: numa consulta que um conjunto lê,
    # ele usa só o que o motor executa (unsupportedIn).
    Mutation(
        "having-numa-consulta-lida",
        "o motor não executa o having de uma composição, nem uma condição combinada (anyOf)",
        having,
        "consulta 'por_titular' declara having, e o motor o executa só numa leitura agregada de uma tabela",
        engine=True,
    ),
    Mutation(
        "having-em-composicao",
        "o motor não executa o having de uma composição: ela lê as linhas de outra consulta",
        lambda b: query(b[HIER]["binding"], "por_titular").update({"having": [{"field": "total", "operator": "gte", "values": ["100.00"]}]}),
        "consulta 'por_titular' declara having, e o motor o executa só numa leitura agregada de uma tabela",
        engine=True,
    ),
    Mutation(
        "having-em-fonte-do-conjunto-dividido",
        "o motor não executa o having na fonte particionada do conjunto dividido",
        having_on_a_split_source,
        "consulta 'pessoas' declara having, e o motor o executa só numa leitura agregada de uma tabela",
        engine=True,
    ),
    Mutation(
        "having-com-operador-que-nao-compara",
        "o motor executa o having só com eq, gt, gte, lt ou lte",
        lambda b: query(b[PLANO]["binding"], "saldos_por_rubrica").update({"having": [{"field": "valor", "operator": "nin", "values": ["0"]}]}),
        "consulta 'saldos_por_rubrica' declara having, e o motor o executa só numa leitura agregada de uma tabela",
        engine=True,
    ),
    Mutation(
        "having-com-dois-valores",
        "o motor executa o having com um valor só por condição",
        lambda b: query(b[PLANO]["binding"], "saldos_por_rubrica").update({"having": [{"field": "valor", "operator": "in", "values": ["1", "2"]}]}),
        "consulta 'saldos_por_rubrica' declara having, e o motor o executa só numa leitura agregada de uma tabela",
        engine=True,
    ),
    Mutation(
        "having-com-dois-valores-que-compara",
        "o motor executa o having com um valor só por condição, mesmo num operador que compara",
        lambda b: query(b[PLANO]["binding"], "saldos_por_rubrica").update({"having": [{"field": "valor", "operator": "gt", "values": ["1", "2"]}]}),
        "consulta 'saldos_por_rubrica' declara having, e o motor o executa só numa leitura agregada de uma tabela",
        engine=True,
    ),
    Mutation(
        "having-com-valor-de-parametro",
        "o motor compara o having com um número escrito, não com um parâmetro",
        lambda b: query(b[PLANO]["binding"], "saldos_por_rubrica").update({"having": [{"field": "valor", "operator": "lt", "values": [{"parameter": "dataBase", "at": "end"}]}]}),
        "consulta 'saldos_por_rubrica' declara having, e o motor o executa só numa leitura agregada de uma tabela",
        engine=True,
    ),
    Mutation(
        "having-sobre-medida-only",
        "o motor executa o having só sobre uma medida sum, count ou countDistinct",
        lambda b: query(b[SPLIT]["binding"], "movimentos").update({"having": [{"field": "tipo", "operator": "gt", "values": ["0"]}]}),
        "consulta 'movimentos' declara having, e o motor o executa só numa leitura agregada de uma tabela",
        engine=True,
    ),
    Mutation(
        "having-sobre-coluna-do-agrupamento",
        "o motor executa o having só sobre uma medida, não sobre uma coluna do agrupamento",
        lambda b: query(b[PLANO]["binding"], "saldos_por_rubrica").update({"having": [{"field": "rota", "operator": "gt", "values": ["0"]}]}),
        "consulta 'saldos_por_rubrica' declara having, e o motor o executa só numa leitura agregada de uma tabela",
        engine=True,
    ),
    Mutation(
        "having-com-valor-que-nao-e-numero",
        "o motor compara o having com um número",
        lambda b: query(b[PLANO]["binding"], "saldos_por_rubrica").update({"having": [{"field": "valor", "operator": "gt", "values": ["zero"]}]}),
        "consulta 'saldos_por_rubrica' declara having, e o motor o executa só numa leitura agregada de uma tabela",
        engine=True,
    ),
    Mutation(
        "having-combinado",
        "o motor não executa uma condição combinada (anyOf) no having",
        lambda b: query(b[PLANO]["binding"], "saldos_por_rubrica").update({"having": [{"anyOf": [{"field": "valor", "operator": "gt", "values": ["0"]}, {"field": "valor", "operator": "lt", "values": ["-10"]}]}]}),
        "consulta 'saldos_por_rubrica' declara having, e o motor o executa só numa leitura agregada de uma tabela",
        engine=True,
    ),
    Mutation(
        "having-com-valor-hexadecimal",
        "o motor lê o texto do valor do having, e 0x1A não é um número decimal",
        lambda b: query(b[PLANO]["binding"], "saldos_por_rubrica").update({"having": [{"field": "valor", "operator": "gt", "values": ["0x1A"]}]}),
        "consulta 'saldos_por_rubrica' declara having, e o motor o executa só numa leitura agregada de uma tabela",
        engine=True,
    ),
    Mutation(
        "having-com-valor-com-sublinhado",
        "o motor lê o texto do valor do having, e 1_000 não é um número decimal",
        lambda b: query(b[PLANO]["binding"], "saldos_por_rubrica").update({"having": [{"field": "valor", "operator": "gt", "values": ["1_000"]}]}),
        "consulta 'saldos_por_rubrica' declara having, e o motor o executa só numa leitura agregada de uma tabela",
        engine=True,
    ),
    Mutation(
        "having-com-valor-infinito",
        "o motor lê o texto do valor do having, e .inf não é um número decimal",
        lambda b: query(b[PLANO]["binding"], "saldos_por_rubrica").update({"having": [{"field": "valor", "operator": "gt", "values": [".inf"]}]}),
        "consulta 'saldos_por_rubrica' declara having, e o motor o executa só numa leitura agregada de uma tabela",
        engine=True,
    ),
    Mutation(
        "having-com-expoente-fora-do-limite",
        "o motor recusa um valor de having cujo expoente passa de 1000 (BoundAmount)",
        lambda b: query(b[PLANO]["binding"], "saldos_por_rubrica").update({"having": [{"field": "valor", "operator": "gt", "values": ["1e1001"]}]}),
        "consulta 'saldos_por_rubrica' declara having, e o motor o executa só numa leitura agregada de uma tabela",
        engine=True,
    ),
    Mutation(
        "filtro-combinado-numa-consulta-lida",
        "o motor ainda não executa um filtro que combina condições",
        lambda b: query(b[HIER]["binding"], "detalhado").update({"filters": [{"anyOf": [
            {"field": "titular", "operator": "eq", "values": ["A"]},
            {"field": "titular", "operator": "eq", "values": ["B"]}]}]}),
        "consulta 'detalhado' combina condições num filtro",
        engine=True,
    ),
    Mutation(
        "composicao-com-select",
        "uma composição lê as linhas de outra consulta, e o select sobre elas não é executado",
        lambda b: (b[HIER]["binding"]["queries"].append(
                       {"name": "detalhado_sel", "from": "detalhado", "select": ["titular", "ident", "valor"]}),
                   b[HIER]["binding"]["datasets"]["detalhes"]["from"].update({"query": "detalhado_sel"})),
        "consulta 'detalhado_sel' compõe sobre 'detalhado' e junta uma tabela ou seleciona",
        engine=True,
    ),
    Mutation(
        "select-numa-consulta-que-agrega",
        "o que uma consulta que agrega entrega são os grupos e as medidas",
        lambda b: query(b[HIER]["binding"], "detalhado").update({"select": ["titular", "ident", "mes"]}),
        "consulta 'detalhado' declara select e agrega",
        engine=True,
    ),
    Mutation(
        "composicao-com-junte-de-tabela",
        "uma composição não tem tabela a juntar",
        lambda b: query(b[HIER]["binding"], "detalhado").update({"join": [
            {"table": "aliases", "match": {"holder_id": "titular"}, "columns": {"apelido": "alias"}}]}),
        "consulta 'detalhado' compõe sobre 'movimento' e junta uma tabela ou seleciona",
        engine=True,
    ),

    # -------------------------------------------- binding: origem dos campos
    Mutation(
        "binding-campo-sem-origem",
        "campo obrigatório sem origem faria toda geração falhar",
        lambda b: b[PLANO]["binding"]["datasets"]["saldos"]["fields"].pop("valor"),
        "obrigatório incondicional",
    ),
    Mutation(
        "binding-origem-invalida",
        "origem fora do vocabulário é campo que o motor não sabe resolver",
        lambda b: b[FECHADO]["binding"]["datasets"]["institution"]["fields"]["cnpj8"].update(
            {"from": "magica"}),
        "use query, constant, parameter, manual, rowSet ou byRowClass",
    ),
    Mutation(
        "binding-origem-instituicao-removida",
        "a origem `institution` saiu do motor: a raiz do CNPJ é um campo derivado do contrato",
        lambda b: b[FECHADO]["binding"]["datasets"]["institution"]["fields"]["cnpj8"].update(
            {"from": "institution", "institution": "cnpj8"}),
        "resolve por 'institution'",
    ),
    Mutation(
        "binding-consulta-inexistente",
        "conjunto vindo de consulta que não existe sai vazio",
        lambda b: b[PLANO]["binding"]["datasets"]["saldos"]["from"].update(
            {"query": "consultaFantasma"}),
        "que não está declarada em queries",
    ),

    # ------------------------------------------------------ binding: consultas
    Mutation(
        "consulta-composta-inexistente",
        "compor sobre consulta que não existe falha só na geração",
        lambda b: query(b[HIER]["binding"], "por_titular").update({"from": "consultaFantasma"}),
        "compõe sobre",
    ),
    Mutation(
        "consulta-sem-origem",
        "consulta sem dataSource nem from não extrai de lugar nenhum",
        lambda b: query(b[HIER]["binding"], "base_titulares").pop("dataSource"),
        "não tem nem dataSource nem from",
    ),
    Mutation(
        "join-chave-on-em-yaml",
        "YAML 1.1 lê `on` como booleano: a cláusula de join sumiria no parse",
        lambda b: query(b[HIER]["binding"], "base_titulares")["join"][0].update(
            {"on": query(b[HIER]["binding"], "base_titulares")["join"][0].pop("match")}),
        "que YAML 1.1 lê como booleano",
    ),
    Mutation(
        "join-sem-clausula",
        "join sem chave de correspondência não junta nada",
        lambda b: query(b[HIER]["binding"], "base_titulares")["join"][0].pop("match"),
        "sem cláusula match",
    ),
    Mutation(
        "consulta-sem-nome",
        "consulta sem nome é inalcançável por from, join ou conjunto",
        lambda b: query(b[HIER]["binding"], "base_titulares").pop("name"),
        "não declara name",
    ),
    Mutation(
        "consulta-nome-duplicado",
        "duas consultas com o mesmo nome tornam ambíguo o que uma referência resolve",
        lambda b: b[HIER]["binding"]["queries"].append(
            dict(query(b[HIER]["binding"], "movimento"))),
        "declarada duas vezes",
    ),
    Mutation(
        "ciclo-em-from",
        "cadeia circular de consultas não tem conjunto de colunas",
        lambda b: query(b[HIER]["binding"], "movimento").update({"from": "por_titular"}),
        "ciclo por `from`",
    ),

    Mutation(
        "ciclo-em-join-de-consulta",
        "junte que volta à consulta por outro junte não tem conjunto de colunas",
        lambda b: query(b[HIER]["binding"], "base_titulares")["join"].append(
            {"query": "movimento", "match": {"conta": "conta"}}),
        "ciclo por `join`",
    ),
    Mutation(
        "auto-junte-de-consulta",
        "consulta que junta com ela mesma não tem conjunto de colunas",
        lambda b: query(b[HIER]["binding"], "movimento").update(
            {"join": [{"query": "movimento", "match": {"k": "k"}}]}),
        "ciclo por `join`",
    ),
    # ------------------------------------- binding: versão da fonte (sourceVersion)
    Mutation(
        "versao-da-fonte-sem-coluna",
        "versão da fonte sem a coluna que a carrega não diz o que ler",
        lambda b: query(b[PLANO]["binding"], "saldos_por_rubrica").update(
            {"sourceVersion": {"digest": "digest_versao"}}),
        "sourceVersion tem column None",
    ),
    Mutation(
        "versao-da-fonte-coluna-vazia",
        "coluna de versão em branco não é o nome de coluna nenhuma",
        lambda b: query(b[PLANO]["binding"], "saldos_por_rubrica")["sourceVersion"].update(
            {"column": "  "}),
        "sourceVersion tem column '  '",
    ),
    Mutation(
        "versao-da-fonte-digest-vazio",
        "digest declarado e vazio não é o nome de coluna nenhuma",
        lambda b: query(b[PLANO]["binding"], "saldos_por_rubrica")["sourceVersion"].update(
            {"digest": ""}),
        "sourceVersion tem digest ''",
    ),
    Mutation(
        "versao-da-fonte-chave-desconhecida",
        "subchave fora de column e digest não tem significado",
        lambda b: query(b[PLANO]["binding"], "saldos_por_rubrica")["sourceVersion"].update(
            {"table": "outra"}),
        "sourceVersion é um mapeamento de column e, opcionalmente, digest",
    ),
    Mutation(
        "versao-da-fonte-nao-e-mapa",
        "versão da fonte que é texto solto não declara coluna",
        lambda b: query(b[PLANO]["binding"], "saldos_por_rubrica").update(
            {"sourceVersion": "versao"}),
        "sourceVersion é um mapeamento de column e, opcionalmente, digest",
    ),
    Mutation(
        "versao-da-fonte-em-consulta-composta",
        "consulta que compõe sobre outra não lê tabela, então não tem versão de fonte",
        lambda b: query(b[PLANO]["binding"], "saldos_por_rubrica").update(
            {"from": "outra"}),
        "declara sourceVersion e não lê uma tabela",
    ),
    Mutation(
        "versao-da-fonte-sem-tabela",
        "versão da fonte numa consulta sem tabela não tem de onde ser lida",
        lambda b: query(b[PLANO]["binding"], "saldos_por_rubrica").pop("table"),
        "declara sourceVersion e não lê uma tabela",
    ),
    # ----------------------------------------------------- binding: hierarquia
    Mutation(
        "childof-sem-parentmatch",
        "filha sem chave de aninhamento sai sob a linha errada do pai",
        lambda b: b[HIER]["binding"]["datasets"]["detalhes"].pop("parentMatch"),
        "não declara parentMatch",
    ),
    Mutation(
        "childof-de-singleton-aninhado-sem-parentmatch",
        "pai singleton que é ele mesmo filho não prova uma linha por linha de cima: o par segue exigido",
        nested_singleton_parent,
        "filiais é childOf de sede e o binding não declara parentMatch",
    ),
    Mutation(
        "parentmatch-campo-inexistente-no-pai",
        "aninhar por campo que o pai não declara não aninha",
        lambda b: b[HIER]["binding"]["datasets"]["detalhes"].update(
            {"parentMatch": {"campoFantasma": "titular"}}),
        "que o conjunto pai",
    ),

    # --------------------------------- binding: sobrevivência de coluna
    Mutation(
        "having-coluna-descartada",
        "having sobre coluna que o groupBy descartou deixa o filtro sem discriminador",
        lambda b: (having(b), query(b[HIER]["binding"], "por_titular")["aggregate"].update(
            {"groupBy": ["titular"]})),
        "que a própria consulta não entrega",
    ),
    Mutation(
        "having-field-malformado",
        "field que não é nome de coluna deve reprovar, não estourar a ferramenta",
        lambda b: having(b)[0]["anyOf"][0].update({"field": ["tipo"]}),
        "não é nome de coluna",
    ),
    Mutation(
        "conjunto-coluna-nao-entregue",
        "mapear coluna que a consulta não entrega deixa a célula vazia",
        lambda b: b[HIER]["binding"]["datasets"]["resumos"]["fields"]["total"].update(
            {"column": "colunaSumida"}),
        "não entrega",
    ),
    Mutation(
        "parentmatch-coluna-nao-entregue",
        "aninhar por coluna que a consulta não entrega não aninha",
        lambda b: b[HIER]["binding"]["datasets"]["detalhes"].update(
            {"parentMatch": {"codTitular": "colunaSumida"}}),
        "não entrega",
    ),

    # ------------------------------------------------ conjunto fechado (rowSet)
    Mutation(
        "conta-fora-do-formato",
        "código do conjunto fora do formato do contrato é a deriva 8-vs-10 dígitos",
        lambda b: b[FECHADO]["contas"]["rows"][0].update({"codigo": "11000002"}),
        "não bate com o pattern",
    ),
    Mutation(
        "code-diverge-do-masked",
        "código transcrito à mão divergindo da forma oficial — aconteceu de verdade",
        lambda b: b[FECHADO]["contas"]["rows"][2].update({"codigo": "3097010009"}),
        "transcrição do código diverge",
    ),
    Mutation(
        "conta-sem-masked",
        "sem a forma oficial, o código não tem contra o que ser conferido",
        lambda b: b[FECHADO]["contas"]["rows"][0].pop("masked"),
        "não tem `masked`",
    ),
    Mutation(
        "conta-duplicada",
        "conta duplicada no conjunto emite a mesma linha duas vezes",
        lambda b: b[FECHADO]["contas"]["rows"].append(
            dict(b[FECHADO]["contas"]["rows"][0])),
        "duplicada",
    ),
    Mutation(
        "accountset-inexistente",
        "conjunto anunciado que não existe faz o documento sair vazio em silêncio",
        lambda b: b[FECHADO]["contract"]["metadata"]["sourceOfTruth"].update(
            {"accountSet": "contasFantasma.yaml"}),
        "que não existe",
    ),
    Mutation(
        "rowset-sem-accountset",
        "sem o conjunto anunciado, a conferência de consistência se apaga",
        lambda b: b[FECHADO]["contract"]["metadata"]["sourceOfTruth"].pop("accountSet"),
        "não declara metadata.sourceOfTruth.accountSet",
    ),
    Mutation(
        "accountset-diferente-do-rowset",
        "anunciar um conjunto e usar outro passa em cada conferência isolada",
        lambda b: dataset(b[FECHADO]["contract"], "linhas")["rowSet"].update(
            {"from": "outro.yaml"}),
        "têm de ser o mesmo arquivo",
    ),
    Mutation(
        "rows-nao-e-lista",
        "forma malformada deve reprovar, não estourar a ferramenta",
        lambda b: b[FECHADO].__setitem__("contas", {"kind": "DocumentRowSet", "rows": "naoEhLista"}),
        "não tem uma lista `rows`",
    ),
    Mutation(
        "conta-nao-e-mapa",
        "linha do conjunto que não é mapa deve reprovar, não estourar",
        lambda b: b[FECHADO]["contas"]["rows"].append(["1100000002"]),
        "que não é mapa",
    ),
    # ------------------------------------------------ duas janelas (fixture JANELAS)
    Mutation(
        "acumulacao-removida",
        "acumular saiu do motor: o período é um filtro na data-base",
        lambda b: b[JANELAS]["binding"]["queries"][0]["aggregate"].update(
            {"accumulate": {"on": "criado_em", "until": "system.dataBase"}}),
        "usa `accumulate`, que o motor não tem mais",
    ),
    Mutation(
        "sinal-removido",
        "o sinal da medida saiu do motor: é uma coluna calculada",
        lambda b: b[JANELAS]["binding"]["queries"][0]["aggregate"]["measures"][0].update(
            {"sign": {"column": "lado", "debit": "-", "credit": "+"}}),
        "usa `sign`, que o motor não tem mais",
    ),
    Mutation(
        "natureza-na-medida-removida",
        "a natureza saiu do binding: é regra do contrato",
        lambda b: b[JANELAS]["binding"]["queries"][0]["aggregate"]["measures"][0].update(
            {"statedIn": {"key": "rota"}}),
        "usa `statedIn`, que o motor não tem mais",
    ),
    Mutation(
        "fim-do-periodo-com-lte",
        "o fim do período é o primeiro instante depois dele: com lte, o período seguinte entraria",
        lambda b: b[JANELAS]["binding"]["queries"][0]["filters"][0].update({"operator": "lte"}),
        "use 'lt'",
    ),
    Mutation(
        "ponta-do-periodo-inexistente",
        "um período tem início e fim",
        lambda b: b[JANELAS]["binding"]["queries"][0]["filters"][0]["values"][0].update({"at": "meio"}),
        "um período tem start e end",
    ),
    Mutation(
        "ponta-do-periodo-que-nao-e-texto",
        "uma ponta escrita como lista reprova, nunca derruba a ferramenta",
        lambda b: b[JANELAS]["binding"]["queries"][0]["filters"][0]["values"][0].update({"at": ["end"]}),
        "um período tem start e end",
    ),
    Mutation(
        "periodo-sem-ponta",
        "um período descrito sem dizer qual ponta é lida não compara com nada",
        lambda b: b[JANELAS]["binding"]["queries"][0]["filters"][0]["values"][0].pop("at"),
        "sem dizer a ponta",
    ),
    Mutation(
        "parametro-e-literal",
        "um parâmetro ao lado de valores escritos não diz como os dois se combinam",
        lambda b: b[JANELAS]["binding"]["queries"][0]["filters"][0]["values"].append("2026-01-01"),
        "lê um parâmetro e outros valores",
    ),
    Mutation(
        "coluna-calculada-sem-otherwise",
        "um valor não listado precisa de uma decisão escrita, nunca de um NULL que some da soma",
        lambda b: query(b[PLANO]["binding"], "saldos_por_rubrica")["compute"][0]["case"].pop("otherwise"),
        "não tem otherwise",
    ),
    Mutation(
        "coluna-calculada-sem-nome-em-texto",
        "o nome de uma coluna calculada escrito como lista reprova, nunca derruba a ferramenta",
        lambda b: query(b[PLANO]["binding"], "saldos_por_rubrica")["compute"][0].update({"as": ["valor_no_razao"]}),
        "as é o nome da coluna",
    ),
    Mutation(
        "coluna-calculada-sem-caso",
        "sem caso nenhum, toda linha cai no otherwise",
        lambda b: query(b[PLANO]["binding"], "saldos_por_rubrica")["compute"][0]["case"].update({"when": {}}),
        "não lista caso nenhum",
    ),
    Mutation(
        "coluna-calculada-resposta-dupla",
        "uma resposta é uma coluna, a coluna negada ou uma constante — uma delas",
        lambda b: query(b[PLANO]["binding"], "saldos_por_rubrica")["compute"][0]["case"]["when"].update(
            {"+": {"column": "montante", "constant": "0"}}),
        "responde com exatamente um de column, negate ou constant",
    ),
    Mutation(
        "campo-le-consulta-inexistente",
        "campo que nomeia uma consulta não declarada lê de lugar nenhum",
        lambda b: b[JANELAS]["binding"]["datasets"]["linhas"]["fields"]["valor"]["byRowClass"][1]
        .update({"query": "naoExiste"}),
        "não está declarada em queries",
    ),
    Mutation(
        "campo-le-coluna-que-a-consulta-nomeada-nao-entrega",
        "a origem é conferida contra a consulta QUE ELA LÊ, não contra a do conjunto",
        lambda b: b[JANELAS]["binding"]["datasets"]["linhas"]["fields"]["valor"]["byRowClass"][1]
        .update({"column": "saldo"}),
        "que a consulta 'volume' não entrega",
    ),
    Mutation(
        "campo-sem-consulta-nomeada-le-coluna-da-outra",
        "sem nomear consulta, a origem lê a do CONJUNTO — e a coluna da outra não vale",
        lambda b: b[JANELAS]["binding"]["datasets"]["linhas"]["fields"]["valor"]["byRowClass"][0]
        .update({"column": "volumeMes"}),
        "que a consulta 'estoque' não entrega",
    ),

    Mutation(
        "conjunto-sem-marcador",
        "arquivo curado sem `kind` pode ser um contrato lido como conjunto de linhas",
        lambda b: b[FECHADO]["contas"].pop("kind"),
        "se anuncia como",
    ),
    Mutation(
        "conjunto-com-marcador-estrangeiro",
        "um conjunto que se diz outra coisa publicaria o que seu primeiro mapa tiver",
        lambda b: b[FECHADO]["contas"].__setitem__("kind", "DocumentContract"),
        "se anuncia como",
    ),
    Mutation(
        "linha-sem-coluna-de-identidade",
        "linha sem a coluna que o contrato nomeia em rowSet.key não é identificável",
        lambda b: b[FECHADO]["contas"]["rows"][0].pop("codigo"),
        "é a coluna que identifica",
    ),
    Mutation(
        "rowset-sem-key",
        "sem `key` declarada, nada diz qual coluna identifica a linha",
        lambda b: dataset(b[FECHADO]["contract"], "linhas")["rowSet"].pop("key"),
        "não declara `key`",
    ),
    Mutation(
        "chave-do-conjunto-nao-e-campo-do-documento",
        "chave com erro de digitação passa se as linhas a carregarem, e o pattern do "
        "campo deixa de ser conferido junto",
        lambda b: dataset(b[FECHADO]["contract"], "linhas")["rowSet"].update(
            {"key": "codigoErrado"}),
        "não é campo declarado do conjunto",
    ),
    Mutation(
        "chave-da-linha-casa-coluna-inexistente",
        "rowKey apontando coluna que a consulta não entrega não casa linha nenhuma",
        lambda b: b[JANELAS]["binding"]["datasets"]["linhas"].__setitem__(
            "rowKey", {"codigo": "colunaInexistente"}),
        "que a consulta 'estoque' não entrega",
    ),
    Mutation(
        "agregacao-que-nao-e-mapa",
        "forma malformada deve reprovar, não estourar em .get('accumulate')",
        lambda b: b[JANELAS]["binding"]["queries"][0].__setitem__("aggregate", "soma"),
        "não é um mapa",
    ),
    Mutation(
        "consulta-nomeada-que-nao-e-nome",
        "uma lista no lugar do nome da consulta estourava em `named not in queries`",
        lambda b: b[JANELAS]["binding"]["datasets"]["linhas"]["fields"]["valor"]["byRowClass"][1]
        .__setitem__("query", ["volume"]),
        "nomeia uma consulta que não é um nome",
    ),
    Mutation(
        "chave-da-linha-que-nao-e-mapa",
        "rowKey malformado estourava em .values() em vez de reprovar",
        lambda b: b[JANELAS]["binding"]["datasets"]["linhas"].__setitem__("rowKey", ["codigo"]),
        "o `rowKey` de 'linhas' não é um mapa",
    ),
    Mutation(
        "rowset-sem-declaracao-no-contrato",
        "campo from rowSet num conjunto sem rowSet aponta para linhas inexistentes",
        lambda b: dataset(b[FECHADO]["contract"], "linhas").pop("rowSet"),
        "não declara rowSet no conjunto",
    ),

    # ------------------------------- conjunto declarado vazio (emptyReason)
    Mutation(
        "vazio-em-conjunto-nonempty",
        "um conjunto que o arquivo exige com linha não pode ser declarado vazio",
        lambda b: b[FECHADO]["binding"]["datasets"].update({"tipos": {"emptyReason": "nenhum"}}),
        "é nonEmpty",
    ),
    Mutation(
        "vazio-em-singleton",
        "o conjunto de uma linha não pode sair sem a linha",
        lambda b: b[FECHADO]["binding"]["datasets"].update({"institution": {"emptyReason": "nenhum"}}),
        "singleton",
    ),
    Mutation(
        "vazio-em-conjunto-do-catalogo",
        "as linhas de um conjunto fechado são do catálogo, não do mapeamento",
        lambda b: b[FECHADO]["binding"]["datasets"].update({"linhas": {"emptyReason": "nenhum"}}),
        "são do catálogo",
    ),
    Mutation(
        "vazio-com-campos",
        "vazio e com origem ao mesmo tempo: nada diz qual vale",
        lambda b: b[FECHADO]["binding"]["datasets"]["tipos"].update({"emptyReason": "nenhum"}),
        "junto com",
    ),
    Mutation(
        "vazio-sem-motivo",
        "declarar vazio sem dizer por quê é omissão",
        lambda b: (next(d for d in b[FECHADO]["contract"]["datasets"] if d["name"] == "tipos").pop("nonEmpty"),
                   b[FECHADO]["contract"].update({"rules": [r for r in b[FECHADO]["contract"]["rules"]
                                                            if r["id"] != "tipo-principal"]}),
                   b[FECHADO]["binding"]["datasets"].update({"tipos": {"emptyReason": "  "}})),
        "emptyReason vazio",
    ),

    Mutation(
        "filho-de-conjunto-vazio-mapeado",
        "o filho de um conjunto sem linha não tem onde pendurar as suas",
        lambda b: (b[FECHADO]["contract"]["datasets"].append(
                       {"name": "notas", "description": "Notas do NIF.", "grain": ["nota"],
                        "childOf": {"dataset": "nifs"},
                        "fields": [{"name": "nota", "type": "string", "required": False, "description": "Nota."}]}),
                   b[FECHADO]["binding"]["datasets"].update(
                       {"notas": {"fields": {"nota": {"from": "manual", "pendingReason": "a nota"}}}})),
        "pendura nele sem ser declarado vazio",
    ),
    # ------------------------------- pendência manual: o bloqueio executável
    Mutation(
        "manual-pendente-sem-declarar-incompletude",
        "campo obrigatório manual sem valor geraria arquivo sem dado obrigatório",
        lambda b: b[FECHADO]["binding"].update({"generatable": True}),
        "NÃO gera documento válido",
    ),
    Mutation(
        "incompletude-sem-justificativa",
        "recusar-se a gerar sem dizer por quê é omissão, não declaração",
        lambda b: b[FECHADO]["binding"].pop("incompleteReason"),
        "sem `incompleteReason`",
    ),
    Mutation(
        "incompletefields-desatualizado",
        "lista de pendências que não corresponde às reais engana quem lê",
        lambda b: b[FECHADO]["binding"].update(
            {"incompleteFields": ["linhas.campoQueNaoEstaPendente"]}),
        "não é campo obrigatório que bloqueia",
    ),
    Mutation(
        "incompletefields-forma-invalida",
        "aninhamento acidental na lista deve reprovar, não estourar",
        lambda b: b[FECHADO]["binding"].update({"incompleteFields": [["linhas.valor"]]}),
        "não é um nome de campo",
    ),
    Mutation(
        "override-sem-valor",
        "override sem valor não preenche o campo e não pode dispensar a pendência",
        lambda b: (b[FECHADO]["binding"].update({"generatable": True}),
                   b[FECHADO]["binding"].update(
                       {"manualOverrides": [{"field": "linhas.valor"}]})),
        "não traz `value`",
    ),
    Mutation(
        "override-sem-campo",
        "override que não nomeia campo não dispensa pendência nenhuma",
        lambda b: b[FECHADO]["binding"].update({"manualOverrides": [{"value": "10.00"}]}),
        "não nomeia um `field`",
    ),
    Mutation(
        "manual-sem-motivo",
        "manual sem motivo é indistinguível de esquecimento",
        lambda b: b[FECHADO]["binding"]["datasets"]["linhas"]["fields"]["valor"]["byRowClass"][1]
        .pop("pendingReason"),
        "sem `pendingReason`",
    ),
    Mutation(
        "byrowclass-origem-invalida",
        "caso sem origem válida deixa a classe de linha sem resolução",
        lambda b: b[FECHADO]["binding"]["datasets"]["linhas"]["fields"]["valor"]["byRowClass"][1]
        .update({"from": "magica"}),
        # Fragmento INDEXADO: o token `byRowClass` sozinho casa com diagnóstico de
        # outra conferência, e a prova passaria pelo motivo errado.
        "byRowClass[1] resolve por 'magica'",
    ),
    Mutation(
        "byrowclass-sem-when",
        "caso sem `when` não diz a que classe de linha se aplica",
        lambda b: b[FECHADO]["binding"]["datasets"]["linhas"]["fields"]["valor"]["byRowClass"][0]
        .pop("when"),
        "sem `when`",
    ),
    # ------------------- forma antes do uso: malformado reprova, não estoura
    Mutation(
        "queries-nao-e-lista",
        "queries que não é lista deve reprovar, não estourar a ferramenta",
        lambda b: b[PLANO]["binding"].update({"queries": "naoEhLista"}),
        "`queries` não é uma lista",
    ),
    Mutation(
        "query-nao-e-mapa",
        "item de queries que não é mapa deve reprovar, não estourar",
        lambda b: b[PLANO]["binding"]["queries"].append("naoEhMapa"),
        "não é um mapa",
    ),
    Mutation(
        "join-nao-e-mapa",
        "item de join que não é mapa deve reprovar, não estourar",
        lambda b: query(b[HIER]["binding"], "base_titulares")["join"].append("naoEhMapa"),
        "não é um mapa",
    ),
    Mutation(
        "join-item-malformado-em-consulta-consumida",
        "join malformado numa consulta que outra COMPÕE: o consumidor recebia o item cru",
        # `movimento` é base de `por_titular` (from), e é sem agregação — então
        # produced_columns percorre os joins dela para somar colunas. Um item escalar
        # ali estourava, porque a porta única garantia só que a CONSULTA é mapa.
        lambda b: query(b[HIER]["binding"], "movimento")["join"].append("naoEhMapa"),
        "não é um mapa",
    ),
    Mutation(
        "join-nao-e-lista",
        "join que não é lista deve reprovar, não ser normalizado em silêncio",
        lambda b: query(b[HIER]["binding"], "movimento").update({"join": "naoEhLista"}),
        "não é uma lista",
    ),
    Mutation(
        "from-do-conjunto-nao-e-mapa",
        "o `from` de um conjunto que não é mapa deve reprovar, não estourar",
        lambda b: b[PLANO]["binding"]["datasets"]["saldos"].update({"from": "naoEhMapa"}),
        "não é um mapa",
    ),

    Mutation(
        "byrowclass-rowset-sem-declaracao",
        "o caminho gêmeo: from rowSet dentro de byRowClass sem o conjunto declarar rowSet",
        lambda b: (dataset(b[FECHADO]["contract"], "linhas").pop("rowSet"),
                   b[FECHADO]["binding"]["datasets"]["linhas"]["fields"]["valor"]["byRowClass"][0]
                   .update({"from": "rowSet", "column": "code"})),
        "byRowClass[0] resolve por rowSet, mas o contrato não declara rowSet",
    ),

    # ------------------------------------- paridade com o motor (Reporter)
    # Estas nasceram do lado de LÁ: implementar o carregador de contratos do motor
    # (pkg/reporter/contract) levantou onze construções que este validador não lia e
    # o motor recusa. Cada uma é um contrato que passava no CI daqui e parava na
    # primeira geração — ou, pior, era aceito pelos dois e aplicado diferente.
    Mutation(
        "campo-tipo-desconhecido",
        "tipo que o motor não sabe aplicar passava aqui e parava na geração",
        lambda b: field(b[PLANO]["contract"], "saldos", "valor").update({"type": "money"}),
        "o motor aplica",
    ),
    Mutation(
        "campo-normalize-desconhecido",
        "a mais perigosa: o campo sairia SEM normalizar num arquivo dado como concluído",
        lambda b: field(b[PLANO]["contract"], "saldos", "codigo").update({"normalize": "uppercase"}),
        "não sabe aplicar",
    ),
    Mutation(
        "campo-escala-negativa",
        "escala negativa não é número de casas decimais de coisa nenhuma",
        lambda b: field(b[PLANO]["contract"], "saldos", "valor")["format"].update({"scale": -1}),
        "está entre 0 e",
    ),
    Mutation(
        "campo-escala-absurda",
        "o motor converte a escala para int32: acima do limite é wrap silencioso",
        lambda b: field(b[PLANO]["contract"], "saldos", "valor")["format"].update({"scale": 2**32}),
        "está entre 0 e",
    ),
    Mutation(
        "campo-length-zero",
        "campo de zero posições é campo que o arquivo não carrega",
        lambda b: field(b[PLANO]["contract"], "saldos", "codigo").update({"length": 0}),
        "ao menos 1",
    ),
    Mutation(
        "pattern-nao-compila",
        "expressão quebrada só seria descoberta na primeira linha conferida contra ela",
        lambda b: field(b[PLANO]["contract"], "saldos", "codigo").update({"pattern": "([0-9]"}),
        "não compila",
    ),
    Mutation(
        "pattern-lookahead",
        "lookahead compila no Python e a RE2 do Go não tem",
        lambda b: field(b[PLANO]["contract"], "saldos", "codigo").update(
            {"pattern": "^(?=[0-9])[0-9]{10}$"}),
        "RE2 do Go não tem",
    ),
    Mutation(
        "pattern-retrorreferencia",
        "retrorreferência compila no Python e a RE2 do Go não tem",
        lambda b: field(b[PLANO]["contract"], "saldos", "codigo").update(
            {"pattern": r"^([0-9])\1{9}$"}),
        "retrorreferência",
    ),
    Mutation(
        "conjunto-sem-campos",
        "conjunto sem campo é seção do arquivo que nada popula",
        lambda b: dataset(b[PLANO]["contract"], "saldos").update({"fields": []}),
        "não declara campo nenhum",
    ),
    Mutation(
        "conjunto-sem-nome",
        "sem nome, a ferramenta ESTOURAVA em vez de reprovar: declared_names lia name na fé",
        lambda b: dataset(b[PLANO]["contract"], "saldos").pop("name"),
        "o name de um conjunto",
    ),
    Mutation(
        "campo-duplicado",
        "dois campos de mesmo nome não podem ambos ser alcançados",
        lambda b: dataset(b[PLANO]["contract"], "saldos")["fields"].append(
            {"name": "codigo", "type": "string", "description": "Cópia."}),
        "declarado duas vezes",
    ),
    Mutation(
        "grao-sobre-campo-inexistente",
        "grão sobre campo fantasma é a exigência de uma linha por combinação que ninguém confere",
        lambda b: dataset(b[PLANO]["contract"], "saldos").update({"grain": ["naoDeclarado"]}),
        "campo que o conjunto não declara",
    ),
    Mutation(
        "childof-ciclo",
        "ciclo de childOf deixa os conjuntos sem raiz, e nenhum é publicado",
        lambda b: dataset(b[HIER]["contract"], "resumos").update(
            {"childOf": {"dataset": "detalhes"}}),
        "fecha um ciclo",
    ),
    Mutation(
        "parametro-tipo-desconhecido",
        "parâmetro de tipo desconhecido nunca poderia ser satisfeito por requisição nenhuma",
        lambda b: parameter(b[PLANO]["contract"], "dataBase").update({"type": "competencia"}),
        "o motor aceita",
    ),
    # --------------------------------------------------------- consolidation
    Mutation(
        "consolidacao-ausente-em-conjunto-de-varias-linhas",
        "um conjunto de várias linhas sem regra de consolidação não poderia ser lido de outra base por esquecimento",
        lambda b: dataset(b[PLANO]["contract"], "saldos").pop("consolidation"),
        "sem consolidation",
    ),
    Mutation(
        "consolidacao-chave-desconhecida",
        "uma chave que o motor não lê é regra que o curador acha que existe e não existe",
        lambda b: dataset(b[PLANO]["contract"], "saldos")["consolidation"].update({"ordem": ["codigo"]}),
        "que o motor não conhece",
    ),
    Mutation(
        "consolidacao-em-conjunto-de-uma-linha",
        "o cabeçalho é uma linha só; não há o que unificar",
        lambda b: dataset(b[PLANO]["contract"], "institution").update(
            {"consolidation": {"key": ["cnpj"], "columns": {}}}),
        "uma linha só",
    ),
    Mutation(
        "consolidacao-em-conjunto-aninhado",
        "o motor não consolida um conjunto que pende de outro",
        lambda b: dataset(b[HIER]["contract"], "detalhes").update(
            {"consolidation": {"key": ["id"], "columns": {"valor": "sum"}}}),
        "aninhado",
    ),
    Mutation(
        "consolidacao-sem-chave",
        "sem chave nada diz quais linhas são a mesma",
        lambda b: dataset(b[PLANO]["contract"], "saldos")["consolidation"].update({"key": []}),
        "não nomeia campo",
    ),
    Mutation(
        "consolidacao-chave-repetida",
        "um campo nomeado duas vezes na chave é erro de digitação que muda nada e engana o leitor",
        lambda b: dataset(b[PLANO]["contract"], "saldos")["consolidation"].update({"key": ["codigo", "codigo"]}),
        "duas vezes",
    ),
    Mutation(
        "consolidacao-chave-inexistente",
        "chave num campo que não existe unifica por nada",
        lambda b: dataset(b[PLANO]["contract"], "saldos")["consolidation"].update({"key": ["conta"]}),
        "não declara",
    ),
    Mutation(
        "consolidacao-chave-fora-da-identidade",
        "unificar por outra chave daria duas linhas da mesma rubrica",
        lambda b: dataset(b[PLANO]["contract"], "saldos")["consolidation"].update(
            {"key": ["naturezaRegistrada"], "columns": {"valor": "sum", "codigo": "first"}}),
        "identificada por",
    ),
    Mutation(
        "consolidacao-modo-desconhecido",
        "um modo que o motor não conhece seria aplicado como outro",
        lambda b: dataset(b[PLANO]["contract"], "saldos")["consolidation"].update({"whenKeyRepeats": "merge"}),
        "'combine' ou 'refuse'",
    ),
    Mutation(
        "consolidacao-recusar-no-conjunto-fechado",
        "toda fonte escreve todas as linhas do catálogo: recusar repetidas recusaria sempre",
        lambda b: dataset(b[FECHADO]["contract"], "linhas").update(
            {"consolidation": {"key": ["codigo"], "whenKeyRepeats": "refuse", "columns": {"valor": "sum"}}}),
        "achada duas vezes",
    ),
    Mutation(
        "consolidacao-coluna-inexistente",
        "regra num campo que não existe não se aplica a nada",
        lambda b: dataset(b[PLANO]["contract"], "saldos")["consolidation"]["columns"].update({"saldo": "sum"}),
        "não declara",
    ),
    Mutation(
        "consolidacao-regra-na-chave",
        "a chave unifica as linhas; combinar a chave não tem sentido",
        lambda b: dataset(b[PLANO]["contract"], "saldos")["consolidation"]["columns"].update({"codigo": "first"}),
        "é chave",
    ),
    Mutation(
        "consolidacao-campo-sem-regra",
        "um campo sem regra seria decidido pelo motor em silêncio",
        lambda b: dataset(b[PLANO]["contract"], "saldos")["consolidation"]["columns"].pop("naturezaRegistrada"),
        "não diz nada de 'naturezaRegistrada'",
    ),
    Mutation(
        "consolidacao-regra-desconhecida",
        "uma regra que o motor não conhece seria aplicada como outra",
        lambda b: dataset(b[PLANO]["contract"], "saldos")["consolidation"]["columns"].update({"valor": "media"}),
        "sum, equal ou first",
    ),
    Mutation(
        "consolidacao-soma-de-texto",
        "somar texto não é conta nenhuma",
        lambda b: dataset(b[PLANO]["contract"], "saldos")["consolidation"]["columns"].update(
            {"naturezaRegistrada": "sum"}),
        "só número se soma",
    ),
    # ------------------------------------------------- consolidation.withinSource
    Mutation(
        "within-source-chave-desconhecida",
        "uma chave que o motor não lê é regra que o curador acha que existe e não existe",
        lambda b: dataset(b[SPLIT]["contract"], "contaSemTitular")["consolidation"]["withinSource"].update(
            {"ordem": "apelido"}),
        "que o motor não conhece",
        engine=True,
    ),
    Mutation(
        "within-source-sem-prefer",
        "sem prefer nada diz qual das linhas da mesma chave vale",
        lambda b: dataset(b[SPLIT]["contract"], "contaSemTitular")["consolidation"]["withinSource"].pop("prefer"),
        "não está declarado",
        engine=True,
    ),
    Mutation(
        "within-source-campo-inexistente",
        "ordenar por um campo que o conjunto não declara não ordena nada",
        lambda b: dataset(b[SPLIT]["contract"], "contaSemTitular")["consolidation"]["withinSource"]["prefer"].update(
            {"field": "removidoEm"}),
        "que o conjunto não declara",
        engine=True,
    ),
    Mutation(
        "within-source-campo-na-chave",
        "toda linha que o campo ordena tem a mesma chave: ordenar por ela não distingue nenhuma",
        lambda b: dataset(b[SPLIT]["contract"], "contaSemTitular")["consolidation"]["withinSource"]["prefer"].update(
            {"field": "numero"}),
        "que é chave",
        engine=True,
    ),
    Mutation(
        "within-source-campo-gerado",
        "o campo que o motor escreve depois de unificar as linhas não existe quando elas se ordenam",
        lambda b: dataset(b[SPLIT]["contract"], "pessoa")["consolidation"].update(
            {"withinSource": {"prefer": {"field": "eventId", "order": "ascending", "empty": "last"}}}),
        "que o motor escreve",
        engine=True,
    ),
    Mutation(
        "within-source-ordem-desconhecida",
        "uma ordem que o motor não conhece seria aplicada como outra",
        lambda b: dataset(b[SPLIT]["contract"], "contaSemTitular")["consolidation"]["withinSource"]["prefer"].update(
            {"order": "recent"}),
        "diz 'ascending' ou 'descending'",
        engine=True,
    ),
    Mutation(
        "within-source-vazio-desconhecido",
        "onde vai a linha sem valor no campo tem de ser dito: first ou last",
        lambda b: dataset(b[SPLIT]["contract"], "contaSemTitular")["consolidation"]["withinSource"]["prefer"].pop(
            "empty"),
        "diz 'first' ou 'last'",
        engine=True,
    ),
    Mutation(
        "within-source-em-conjunto-fechado",
        "toda fonte de um conjunto fechado escreve cada linha uma vez: nenhuma repete a chave",
        lambda b: dataset(b[FECHADO]["contract"], "linhas")["consolidation"].update(
            {"withinSource": {"prefer": {"field": "valor", "order": "ascending", "empty": "last"}}}),
        "escreve cada linha uma vez",
        engine=True,
    ),
    # ---------------------------------------------------------------- filing
    Mutation(
        "filing-chave-desconhecida",
        "uma chave que o motor não lê é regra que o curador acha que existe e não existe",
        lambda b: b[PLANO]["contract"]["filing"].update({"periodo": ["dataBase"]}),
        "que o motor não conhece",
    ),
    # ---------------------------------------------------------------- ISPB→COMPE
    # ---------------------------------------------------------------- multiple no período
    Mutation(
        "periodo-nomeia-multiple",
        "um parâmetro lista no período iria junto em cada relatório; o motor recusa",
        lambda b: b[HIER]["contract"]["filing"].update({"period": ["dataBase", "titularesPedidos"]}),
        "que é multiple",
    ),
    Mutation(
        "periodo-derivado-com-multiple",
        "sem filing.period, o período é todo parâmetro, a lista inclusive; o motor recusa",
        lambda b: b[HIER]["contract"].pop("filing"),
        "que é multiple",
    ),
    Mutation(
        "ispb-compe-marca-sem-trecho",
        "a marca sem o trecho gerado escreve o campo em branco",
        lambda b: b[PLANO].update({"template": b[PLANO]["template"] + "{# ISPB_COMPE_BLOCK: ispb #}"}),
        "não é o que tools/ispb_compe.py",
    ),
    Mutation(
        "ispb-compe-marca-malformada",
        "uma marca escrita sem o espaco nao e achada, e o trecho ao lado passaria sem conferencia",
        lambda b: b[PLANO].update({"template": b[PLANO]["template"] + "{# ISPB_COMPE_BLOCK:ispb #}999"}),
        "fora de uma marca bem escrita",
    ),
    Mutation(
        "ispb-compe-sem-guarda",
        "sem a guarda, o ISPB vazio é completado a 00000000 e sai como Banco do Brasil",
        lambda b: b[PLANO].update({"template": b[PLANO]["template"] + _ispb_block_without_guard()}),
        "não é o que tools/ispb_compe.py",
    ),
    Mutation(
        "ispb-cnpj-marca-sem-trecho",
        "a marca sem o trecho gerado escreve o campo 19 em branco",
        lambda b: b[PLANO].update({"template": b[PLANO]["template"] + "{# ISPB_CNPJ_BLOCK: ispb #}"}),
        "não é o que tools/ispb_cnpj.py",
    ),
    Mutation(
        "ispb-cnpj-motivo-sem-trecho",
        "a marca do motivo sem o trecho gerado deixa o campo 19 em branco sem dizer por quê",
        lambda b: b[PLANO].update({"template": b[PLANO]["template"]
                                   + "{# ISPB_CNPJ_REASON: ispb observacao #}{# /ISPB_CNPJ_REASON #}"}),
        "não é o que tools/ispb_cnpj.py",
    ),
    Mutation(
        "ispb-cnpj-marca-malformada",
        "uma marca escrita sem o espaco nao e achada, e o trecho ao lado passaria sem conferencia",
        lambda b: b[PLANO].update({"template": b[PLANO]["template"] + "{# ISPB_CNPJ_BLOCK:ispb #}00000000000191"}),
        "fora de uma marca bem escrita",
    ),
    Mutation(
        "ispb-cnpj-motivo-sem-guarda",
        "sem a guarda, o ISPB vazio é completado a 00000000 e o motivo some, como se fosse o Banco do Brasil",
        lambda b: b[PLANO].update({"template": b[PLANO]["template"] + _cnpj_reason_without_guard()}),
        "não é o que tools/ispb_cnpj.py",
    ),
    Mutation(
        "filing-approve-maiusculo",
        "o motor só lê any ou newest; outra grafia recusa o contrato na carga",
        lambda b: b[PLANO]["contract"]["filing"].update({"approve": "Newest"}),
        "aceita ['any', 'newest']",
    ),
    Mutation(
        "filing-approve-booleano",
        "approve: true parece ligar a regra, e o motor o recusa",
        lambda b: b[PLANO]["contract"]["filing"].update({"approve": True}),
        "aceita ['any', 'newest']",
    ),
    Mutation(
        "filing-approve-vazio",
        "approve vazio não diz qual geração se aprova",
        lambda b: b[PLANO]["contract"]["filing"].update({"approve": ""}),
        "aceita ['any', 'newest']",
    ),
    Mutation(
        "filing-allow-empty-texto",
        "allowEmpty escrito como texto parece ligar o arquivo vazio, e o motor o recusa na carga",
        lambda b: b[PLANO]["contract"]["filing"].update({"allowEmpty": "true"}),
        "allowEmpty é 'true'; é true ou false",
    ),
    # filing.fileName: as recusas do motor na carga (filing_file_name.go). Só daqui, mais estritas:
    # `fileName: ~` (optional_at) e o default ou valor do domain que o PyYAML já converteu.
    Mutation(
        "filing-file-name-lista",
        "uma lista no lugar do nome não diz com que nome o arquivo é entregue",
        lambda b: file_name(b, PLANO, ["{dataBase}_PLANO.xml"]),
        "fileName é ['{dataBase}_PLANO.xml'], que não é texto",
    ),
    Mutation(
        "filing-file-name-escrito-e-vazio",
        "fileName: sem nada embaixo começou a declarar um nome e parou",
        lambda b: file_name(b, PLANO, None),
        "filing.fileName foi escrita e está vazia",
    ),
    Mutation(
        "filing-file-name-vazio",
        "um nome vazio não é nome; o motor o recusa em vez de lê-lo como nenhum",
        lambda b: file_name(b, PLANO, ""),
        "fileName está vazio",
    ),
    Mutation(
        "filing-file-name-longo",
        "um nome de mais de 200 bytes não cabe num nome de arquivo",
        lambda b: file_name(b, PLANO, "{dataBase}_" + "P" * 190 + ".xml"),
        "tem 205 bytes; um nome de arquivo tem no máximo 200",
    ),
    Mutation(
        "filing-file-name-marcador-dentro-de-marcador",
        "um marcador é o nome de um parâmetro só",
        lambda b: file_name(b, PLANO, "{data{Base}}_PLANO.xml"),
        "abre um marcador dentro de outro",
    ),
    Mutation(
        "filing-file-name-fecha-sem-abrir",
        "um '}' solto não é texto de nome de arquivo nem fim de marcador",
        lambda b: file_name(b, PLANO, "dataBase}_PLANO.xml"),
        "fecha com '}' um marcador que não abriu",
    ),
    Mutation(
        "filing-file-name-marcador-vazio",
        "{} não nomeia parâmetro nenhum",
        lambda b: file_name(b, PLANO, "{}_PLANO.xml"),
        "tem um marcador vazio {}",
    ),
    Mutation(
        "filing-file-name-marcador-aberto",
        "um '{' sem fim deixa o resto do nome dentro do marcador",
        lambda b: file_name(b, PLANO, "{dataBase_PLANO.xml"),
        "abre um marcador com '{' e não o fecha",
    ),
    Mutation(
        "filing-file-name-barra",
        "uma barra no texto do nome é um caminho, não um nome de arquivo",
        lambda b: file_name(b, PLANO, "{dataBase}/PLANO.xml"),
        "'/' não cabe num nome de arquivo",
    ),
    Mutation(
        "filing-file-name-espaco",
        "espaço no texto do nome quebra o nome no download",
        lambda b: file_name(b, PLANO, "{dataBase} PLANO.xml"),
        "' ' não cabe num nome de arquivo",
    ),
    Mutation(
        "filing-file-name-parametro-inexistente",
        "um marcador de parâmetro que não existe nunca se preenche",
        lambda b: file_name(b, PLANO, "{competencia}_PLANO.xml"),
        "fileName nomeia '{competencia}', e 'competencia' não é parâmetro deste contrato",
    ),
    Mutation(
        "filing-file-name-parametro-multiple",
        "uma lista de valores não cabe num nome de arquivo",
        lambda b: file_name(b, HIER, "{titularesPedidos}_HIER.xml"),
        "'titularesPedidos' é multiple; um nome de arquivo leva um valor só",
    ),
    Mutation(
        "filing-file-name-default-inseguro",
        "um default que não cabe num nome de arquivo nunca se preenche",
        lambda b: (parameter(b[PLANO]["contract"], "tipoRemessa").update(
            {"default": "-I", "domain": ["I", "S", "-I"]}),
                   file_name(b, PLANO, "{tipoRemessa}_PLANO.xml")),
        "o default de 'tipoRemessa' é '-I', que um nome de arquivo não leva",
    ),
    Mutation(
        "filing-file-name-domain-inseguro",
        "um valor do domain que não cabe num nome de arquivo nunca se preenche",
        lambda b: (parameter(b[PLANO]["contract"], "tipoRemessa").update({"domain": ["I", "S", "S/2"]}),
                   file_name(b, PLANO, "{tipoRemessa}_PLANO.xml")),
        "o domain de 'tipoRemessa' lista 'S/2', que um nome de arquivo não leva",
    ),
    Mutation(
        "filing-file-name-default-nao-texto",
        "um default que o YAML leu como número já não é o texto que o motor lê no contrato",
        lambda b: (parameter(b[PLANO]["contract"], "tipoRemessa").update(
            {"default": 0.5, "domain": ["I", "S", 0.5]}),
                   file_name(b, PLANO, "{tipoRemessa}_PLANO.xml")),
        "o default de 'tipoRemessa' é 0.5, que não é texto; escreva entre aspas",
    ),
    Mutation(
        "filing-file-name-domain-nao-texto",
        "um valor do domain que o YAML leu como número já não é o texto que o motor lê no contrato",
        lambda b: (parameter(b[PLANO]["contract"], "tipoRemessa").update({"domain": ["I", "S", 1]}),
                   file_name(b, PLANO, "{tipoRemessa}_PLANO.xml")),
        "o domain de 'tipoRemessa' lista 1, que não é texto; escreva entre aspas",
    ),
    Mutation(
        "filing-file-name-comeca-com-ponto",
        "um nome que começa com '.' é um arquivo oculto",
        lambda b: file_name(b, PLANO, ".{dataBase}_PLANO.xml"),
        "começa com '.'",
    ),
    Mutation(
        "filing-file-name-comeca-com-hifen",
        "um nome que começa com '-' é lido como opção",
        lambda b: file_name(b, PLANO, "-{dataBase}_PLANO.xml"),
        "começa com '-'",
    ),
    Mutation(
        "filing-file-name-extensao-de-outro-formato",
        "o arquivo sai no formato de metadata.output, e o nome tem de dizer o mesmo",
        lambda b: file_name(b, PLANO, "{dataBase}_PLANO.txt"),
        "não termina em '.xml'",
    ),
    Mutation(
        "filing-file-name-com-split-by",
        "uma entrega dividida sai em um arquivo por linha, e um nome só não os distingue",
        lambda b: file_name(b, PLANO, "{dataBase}_PLANO.xml", splitBy="saldos"),
        "fileName num documento dividido por 'saldos'",
    ),
    # filing.archive e metadata.output zip, como o motor os lê na carga
    # (pkg/reporter/contract/filing_archive.go: readArchive, readArchiveFiles, refuseArchiveMismatch).
    Mutation("filing-archive-chave", "uma chave que o motor não conhece não faz nada",
             lambda b: archived(b, compression="none"), "archive declara 'compression'", engine=True),
    Mutation("filing-archive-mapa", "archive é um mapeamento de fileName e files, não um nome",
             lambda b: archived(b)[PLANO]["contract"]["filing"].update({"archive": "BACEN.ZIP"}),
             "archive é 'BACEN.ZIP'; archive é um mapeamento", engine=True),
    Mutation("filing-archive-com-file-name", "dois nomes para um arquivo só",
             lambda b: file_name(archived(b), PLANO, "PLANO.zip"), "ao lado de filing.archive", engine=True),
    Mutation("filing-archive-output-xml", "um zip com o formato de um arquivo sairia com a extensão errada",
             lambda b: archived(b)[PLANO]["contract"]["metadata"].update({"output": "xml"}),
             "com metadata.output 'xml'", engine=True),
    Mutation("output-zip-sem-archive", "um zip sem a lista dos arquivos não diz o que leva",
             lambda b: archived(b)[PLANO]["contract"]["filing"].pop("archive"),
             "metadata.output é zip, e filing.archive não diz", engine=True),
    Mutation("output-zip-sem-filing", "o zip sem filing nenhum também não diz o que leva",
             lambda b: archived(b)[PLANO]["contract"].pop("filing"),
             "metadata.output é zip, e filing.archive não diz", engine=True),
    Mutation("filing-archive-sem-nome", "o zip é entregue com um nome",
             lambda b: archived(b, fileName=None), "archive.fileName está ausente", engine=True),
    Mutation("filing-archive-nome-txt", "o nome do zip termina em .zip",
             lambda b: archived(b, fileName="ENTREGA.TXT"), "não termina em '.zip'", engine=True),
    Mutation("filing-archive-nome-com-espaco", "o nome do zip leva só letra, algarismo, '.', '_' e '-'",
             lambda b: archived(b, fileName="ENTREGA FINAL.ZIP"), "' ' não cabe num nome de arquivo", engine=True),
    Mutation("filing-archive-sem-arquivos", "um zip vazio não é entrega",
             lambda b: archived(b, files=()), "é a lista dos arquivos do zip, de 1 a 100", engine=True),
    Mutation("filing-archive-cento-e-um", "um zip leva até cem arquivos",
             lambda b: archived(b, files=tuple(f"A{n:03d}.TXT" for n in range(101))),
             "é a lista dos arquivos do zip, de 1 a 100", engine=True),
    Mutation("filing-archive-pasta", "o arquivo fica na raiz do zip",
             lambda b: archived(b, files=("dados/CONTAS.TXT",)), "um arquivo fica na raiz do zip", engine=True),
    Mutation("filing-archive-repetido", "dois nomes iguais sem caixa se sobrescrevem ao descompactar",
             lambda b: archived(b, files=("CONTAS.TXT", "contas.txt")), "lista 'contas.txt' duas vezes", engine=True),
    Mutation("filing-archive-com-split-by", "a entrega dividida já é um arquivo por linha",
             lambda b: archived(b)[PLANO]["contract"]["filing"].update({"splitBy": "saldos"}),
             "archive num documento dividido por 'saldos'", engine=True),
    # Como o leiaute escreve a saída: o marcador de codificação e os blocos archivefile, na ordem
    # do motor, e a primeira recusa só (pkg/reporter/contract/layout_output.go:
    # RefuseUnwritableCuratedLayout, refuseUnknownEncoding, refuseArchiveBlocks).
    Mutation("archivefile-sem-archive", "um bloco de arquivo num documento de um arquivo só",
             lambda b: b[PLANO].update({"template": '{% archivefile "A.TXT" %}' + b[PLANO]["template"]
                                        + "{% endarchivefile %}"}),
             "e o contrato não declara filing.archive", engine=True),
    Mutation("archivefile-fora-da-lista", "um arquivo que o contrato não lista",
             lambda b: relayout(b, lambda t: t.replace('"SALDOS.TXT"', '"OUTRO.TXT"')),
             "que filing.archive.files não lista", engine=True),
    Mutation("archivefile-faltando", "um arquivo da lista que ninguém escreve",
             lambda b: relayout(b, lambda t: t.split('{% archivefile "SALDOS.TXT" %}')[0]),
             "não tem bloco archivefile para 'SALDOS.TXT'", engine=True),
    Mutation("archivefile-duas-vezes", "o mesmo arquivo escrito duas vezes",
             lambda b: relayout(b, lambda t: t + '{% archivefile "SALDOS.TXT" %}x{% endarchivefile %}'),
             "escreve o arquivo 'SALDOS.TXT' de novo", engine=True),
    Mutation("archivefile-condicional", "um arquivo que só sai às vezes falta no zip",
             lambda b: relayout(b, lambda t: t.replace(
                 '{% archivefile "SALDOS.TXT" %}fim{% endarchivefile %}',
                 '{% if true %}{% archivefile "SALDOS.TXT" %}fim{% endarchivefile %}{% endif %}')),
             "dentro de um bloco 'if'", engine=True),
    Mutation("archivefile-nome-nao-literal", "o nome do arquivo é lido do contexto, e a lista não o alcança",
             lambda b: relayout(b, lambda t: t.replace('{% archivefile "SALDOS.TXT" %}', "{% archivefile nome %}")),
             "tem uma tag archivefile na linha", engine=True),
    Mutation("archivefile-dois-argumentos", "a tag lê um nome só, e o que sobra a tira do literal",
             lambda b: relayout(b, lambda t: t.replace('{% archivefile "SALDOS.TXT" %}',
                                                       '{% archivefile "SALDOS.TXT" x %}')),
             "que não é um nome de arquivo literal", engine=True),
    Mutation("archivefile-espaco-nao-separavel", "o espaço não separável colado ao nome não é espaço para o motor",
             lambda b: relayout(b, lambda t: t.replace('{% archivefile "SALDOS.TXT" %}',
                                                       '{% archivefile\u00a0"SALDOS.TXT" %}')),
             "que não é um nome de arquivo literal", engine=True),
    Mutation("archivefile-dentro-de-for", "um arquivo escrito uma vez por linha sairia várias vezes",
             lambda b: relayout(b, lambda t: t.replace(
                 '{% archivefile "SALDOS.TXT" %}fim{% endarchivefile %}',
                 '{% for r in saldos %}{% archivefile "SALDOS.TXT" %}fim{% endarchivefile %}{% endfor %}')),
             "dentro de um bloco 'for'", engine=True),
    Mutation("archivefile-dentro-de-macro", "o corpo de uma macro roda onde ela é chamada, e não onde está",
             lambda b: relayout(b, lambda t: t.replace(
                 '{% archivefile "SALDOS.TXT" %}fim{% endarchivefile %}',
                 '{% macro m() %}{% archivefile "SALDOS.TXT" %}fim{% endarchivefile %}{% endmacro %}')),
             "dentro de um bloco 'macro'", engine=True),
    Mutation("archivefile-aninhado", "um arquivo dentro do outro não é um arquivo só",
             lambda b: relayout(b, lambda t: t.replace(
                 '{% endarchivefile %}\n{% archivefile "SALDOS.TXT" %}fim{% endarchivefile %}\n',
                 '{% archivefile "SALDOS.TXT" %}fim{% endarchivefile %}{% endarchivefile %}\n')),
             "dentro de um bloco 'archivefile'", engine=True),
    Mutation("output-encoding-desconhecida", "uma codificação que o motor não escreve sairia em UTF-8 sem aviso",
             lambda b: b[PLANO].update({"template": "{# reporter:output-encoding=latin1 #}" + b[PLANO]["template"]}),
             "declara a codificação 'latin1'", engine=True),
    Mutation("output-encoding-repetida", "duas codificações para uma saída",
             lambda b: b[PLANO].update({"template": "{# reporter:output-encoding=ascii #}"
                                        "{# reporter:output-encoding=iso-8859-1 #}" + b[PLANO]["template"]}),
             "tem 2 marcadores output-encoding", engine=True),
    Mutation("output-encoding-forma-nao-lida", "o marcador com espaço depois dos dois pontos o motor não lê",
             lambda b: b[PLANO].update({"template": "{# reporter: output-encoding=utf-8 #}" + b[PLANO]["template"]}),
             "numa forma que o motor não lê", engine=True),
    Mutation("output-encoding-com-marca-de-corte", "a marca de corte depois de `{#` tira o marcador da leitura",
             lambda b: b[PLANO].update({"template": "{#- reporter:output-encoding=utf-8 #}" + b[PLANO]["template"]}),
             "numa forma que o motor não lê", engine=True),
    Mutation("output-encoding-repetida-em-comentario", "o motor lê os bytes, e um marcador num comment também conta",
             lambda b: b[PLANO].update({"template": "{# reporter:output-encoding=ascii #}{% comment %}"
                                        "{# reporter:output-encoding=utf-8 #}{% endcomment %}" + b[PLANO]["template"]}),
             "tem 2 marcadores output-encoding", engine=True),
    Mutation("plain-campo-nao-declarado", "um campo lido depois de `_plain` que o contrato não declara",
             lambda b: b[PLANO].update({"template": b[PLANO]["template"].replace(
                 "{{ c.valor }}", "{{ c._plain.naoDeclarado }}")}),
             "template usa saldos.naoDeclarado", engine=True),
    # O motor tira o `_plain` só logo depois de um conjunto que ele resolveu, com `system` já
    # posto de lado (document-reads.go, resolveRead); em outro lugar a leitura segue recusada.
    Mutation("plain-em-system", "`system` não tem `_plain`: o parâmetro vai direto, sem a marca",
             lambda b: b[PLANO].update({"template": b[PLANO]["template"].replace(
                 "{{ system.dataBase }}", "{{ system._plain.dataBase }}")}),
             "template usa system._plain", engine=False,
             catalog_only="o motor deixa `system` de lado e não confere o que vem depois dele; o render não tem `_plain` ali, "
                          "e o parâmetro sairia vazio num arquivo que parece completo"),
    Mutation("plain-no-iteravel-de-laco", "o iterável de um laço não lê `_plain`: o filho não resolve e o laço sai vazio",
             lambda b: b[HIER].update({"template": b[HIER]["template"].replace(
                 "r.detalhes", "r._plain.detalhes")}),
             "'d' não resolve para nenhum conjunto", engine=False,
             catalog_only="o motor não resolve um iterável com `_plain` e não confere o laço; as linhas do filho "
                          "saem em branco num arquivo que parece completo"),
    Mutation("plain-em-nome-sem-conjunto", "um nome que não resolve para conjunto não vira campo por levar `_plain`",
             lambda b: b[PLANO].update({"template": b[PLANO]["template"].replace(
                 "{{ c.valor }}", "{{ zz._plain.valor }}")}),
             "'zz' não resolve para nenhum conjunto", engine=True),
    # splitBy, eventId e excludes: a forma que o motor lê na carga e as recusas dele que só
    # pedem parâmetros, metadata e conjuntos, na ordem dele (pkg/reporter/contract/filing.go
    # resolveSplit, filing_event_id.go, filing_excludes.go).
    Mutation(
        "filing-split-by-vazio",
        "splitBy vazio não nomeia o conjunto dividido",
        lambda b: b[PLANO]["contract"]["filing"].update({"splitBy": ""}),
        "splitBy é ''; nomeia o conjunto",
    ),
    Mutation(
        "filing-split-by-lista",
        "splitBy nomeia um conjunto, não vários",
        lambda b: b[PLANO]["contract"]["filing"].update({"splitBy": ["saldos"]}),
        "splitBy é ['saldos']; nomeia o conjunto",
    ),
    Mutation(
        "filing-split-by-conjunto-inexistente",
        "um conjunto que o contrato não declara não tem linha para dividir",
        lambda b: split_by(b, HIER, "contas"),
        "filing.splitBy nomeia 'contas', que não é conjunto deste contrato",
    ),
    Mutation(
        "filing-split-by-sem-periodo",
        "o período de cada entrega dividida estende o do documento, e `period: []` o junta num só",
        lambda b: b[HIER]["contract"]["filing"].update({"period": []}),
        "filing.splitBy está declarado com `period: []`",
    ),
    Mutation(
        "filing-split-by-sem-parametro-de-periodo",
        "sem period e sem parâmetro, nenhum período há para a entrega dividida estender",
        hier_with_no_period_to_derive,
        "filing.splitBy está declarado e nenhum parâmetro faz o período da entrega",
    ),
    Mutation(
        "filing-split-by-singleton",
        "um singleton é uma linha só: dividido, seria a mesma entrega",
        lambda b: split_by(b, PLANO, "institution"),
        "filing.splitBy nomeia 'institution', um singleton",
    ),
    Mutation(
        "filing-split-by-conjunto-fechado",
        "as linhas de um conjunto fechado são do catálogo, iguais para todo cliente",
        lambda b: split_by(b, JANELAS, "linhas"),
        "filing.splitBy nomeia 'linhas', um conjunto fechado",
    ),
    Mutation(
        "filing-split-by-conjunto-filho",
        "um conjunto pendurado em outro dá muitas linhas por linha do pai, e parte de uma entrega não é entrega",
        lambda b: split_by(b, HIER, "detalhes"),
        "filing.splitBy nomeia 'detalhes', que pende de 'resumos'",
    ),
    Mutation(
        "filing-split-by-sem-grain",
        "sem grain, nada distingue uma entrega dividida da outra",
        lambda b: dataset(b[HIER]["contract"], "titulares").pop("grain"),
        "filing.splitBy nomeia 'titulares', que não declara grain",
    ),
    Mutation(
        "filing-event-id-texto",
        "eventId é um mapeamento de field e prefix",
        lambda b: b[FECHADO]["contract"]["filing"].update({"eventId": "institution.eventoId"}),
        "eventId é 'institution.eventoId'; eventId é um mapeamento",
    ),
    Mutation(
        "filing-event-id-chave-desconhecida",
        "uma chave que o motor não lê em eventId é recusada na carga",
        lambda b: event_id(b, campo="x"),
        "filing.eventId declara 'campo', que o motor não conhece",
    ),
    Mutation(
        "filing-event-id-sem-field",
        "eventId sem field não diz qual campo gerado a resposta do regulador nomeia",
        lambda b: b[FECHADO]["contract"]["filing"].update({"eventId": {"prefix": "ID"}}),
        "eventId.field é None",
    ),
    Mutation(
        "filing-event-id-prefixo-lista",
        "o prefixo é um texto só, que a resposta do regulador escreve antes do valor",
        lambda b: event_id(b, prefix=["ID"]),
        "filing.eventId.prefix é ['ID']; é o texto que a resposta do regulador escreve",
    ),
    Mutation(
        "filing-event-id-prefixo-longo",
        "o prefixo são poucos caracteres antes do valor, nunca um valor à parte",
        lambda b: event_id(b, prefix="P" * 17),
        "filing.eventId.prefix tem 17 caracteres; um prefixo tem no máximo 16",
    ),
    Mutation(
        "filing-event-id-prefixo-com-espaco",
        "a resposta do regulador grafa prefixo e valor juntos, então o prefixo não tem espaço",
        lambda b: event_id(b, prefix="I D"),
        "filing.eventId.prefix tem um espaço, um caractere de controle ou um caractere fora do ASCII",
    ),
    Mutation(
        "filing-event-id-field-sem-ponto",
        "field é <conjunto>.<campo>; sem o ponto não nomeia campo nenhum",
        lambda b: event_id(b, field="eventoId"),
        "filing.eventId.field é 'eventoId', que não é <conjunto>.<campo>",
    ),
    Mutation(
        "filing-event-id-conjunto-inexistente",
        "um conjunto que o contrato não declara não tem campo gerado",
        lambda b: event_id(b, field="declarante.eventoId"),
        "filing.eventId.field nomeia 'declarante.eventoId', e 'declarante' não é conjunto deste contrato",
    ),
    Mutation(
        "filing-event-id-campo-inexistente",
        "um campo que o conjunto não declara nunca é gerado",
        lambda b: event_id(b, field="institution.evento"),
        "filing.eventId.field nomeia 'institution.evento', e o conjunto 'institution' não declara o campo 'evento'",
    ),
    Mutation(
        "filing-event-id-campo-nao-gerado",
        "a resposta do regulador nomeia o evento pelo valor que o motor gerou, e este campo vem do cliente",
        lambda b: event_id(b, field="institution.cnpj8"),
        "filing.eventId.field nomeia 'institution.cnpj8', que o motor não gera",
    ),
    Mutation(
        "filing-excludes-texto",
        "excludes é um mapeamento de parameter e documents",
        lambda b: b[FECHADO]["contract"]["filing"].update({"excludes": "reciboExcluido"}),
        "excludes é 'reciboExcluido'; excludes é um mapeamento",
    ),
    Mutation(
        "filing-excludes-chave-desconhecida",
        "uma chave que o motor não lê em excludes é recusada na carga",
        lambda b: excludes(b, documentos=["zz.fixture.plano"]),
        "filing.excludes declara 'documentos', que o motor não conhece",
    ),
    Mutation(
        "filing-excludes-sem-parameter",
        "excludes sem parameter não diz onde vem o recibo da entrega excluída",
        lambda b: b[FECHADO]["contract"]["filing"]["excludes"].pop("parameter"),
        "excludes.parameter é None",
    ),
    Mutation(
        "filing-excludes-parametro-inexistente",
        "o recibo excluído vem num parâmetro, e o contrato não declara este",
        lambda b: excludes(b, parameter="nrRecibo"),
        "filing.excludes.parameter nomeia 'nrRecibo', que não é parâmetro deste contrato",
    ),
    Mutation(
        "filing-excludes-parametro-nao-texto",
        "um recibo é texto, e uma data não o carrega",
        lambda b: excludes(b, parameter="dataBase"),
        "filing.excludes.parameter nomeia 'dataBase', do tipo 'date'",
    ),
    Mutation(
        "filing-excludes-parametro-da-remessa",
        "a remessa diz qual entrega do período esta é, não o recibo de outra",
        lambda b: excludes(b, parameter="tipoRemessa"),
        "filing.excludes.parameter nomeia 'tipoRemessa', o parâmetro da remessa",
    ),
    Mutation(
        "filing-excludes-referencia-da-remessa",
        "a referência carrega o que a substituição substitui, não o recibo da entrega excluída",
        lambda b: excludes(b, parameter="recibo"),
        "filing.excludes.parameter nomeia 'recibo', a referência da remessa",
    ),
    Mutation(
        "filing-excludes-sem-periodo",
        "uma exclusão é uma entrega por recibo excluído, e `period: []` junta todas numa só",
        lambda b: b[FECHADO]["contract"]["filing"].update({"period": []}),
        "filing.excludes.parameter nomeia 'reciboExcluido', e filing.period é []",
    ),
    Mutation(
        "filing-excludes-fora-do-periodo",
        "com o recibo fora do período, toda exclusão do período seria a mesma entrega",
        lambda b: b[FECHADO]["contract"]["filing"].update({"period": ["dataBase"]}),
        "filing.excludes.parameter nomeia 'reciboExcluido', que filing.period deixa de fora",
    ),
    Mutation(
        "filing-excludes-documents-texto",
        "documents é a lista dos documentos cujas entregas este pode excluir",
        lambda b: excludes(b, documents="zz.fixture.plano"),
        "filing.excludes.documents é 'zz.fixture.plano'; documents é a lista",
    ),
    Mutation(
        "filing-excludes-sem-documentos",
        "uma exclusão que não nomeia documento não pode excluir entrega nenhuma",
        lambda b: excludes(b, documents=[]),
        "filing.excludes.documents não nomeia documento nenhum",
    ),
    Mutation(
        "filing-excludes-sem-a-chave-documents",
        "excludes sem `documents` não nomeia o que exclui, e o motor o lê como a lista vazia",
        lambda b: b[FECHADO]["contract"]["filing"]["excludes"].pop("documents"),
        "filing.excludes.documents não nomeia documento nenhum",
    ),
    Mutation(
        "filing-excludes-documento-vazio",
        "um nome vazio não é id de documento",
        lambda b: excludes(b, documents=["zz.fixture.plano", ""]),
        "filing.excludes.documents lista um nome vazio",
    ),
    Mutation(
        "filing-excludes-documento-repetido",
        "o mesmo documento duas vezes é cópia, não outro documento",
        lambda b: excludes(b, documents=["zz.fixture.plano", "zz.fixture.plano"]),
        "filing.excludes.documents nomeia 'zz.fixture.plano' duas vezes",
    ),
    Mutation(
        "filing-excludes-o-proprio-documento",
        "uma exclusão exclui as entregas de outro documento, não as próprias",
        lambda b: excludes(b, documents=["zz.fixture.fechado"]),
        "filing.excludes.documents nomeia 'zz.fixture.fechado', o próprio documento deste contrato",
    ),
    Mutation(
        "filing-excludes-com-split-by",
        "uma exclusão é uma entrega por recibo excluído, então sai inteira, sem divisão",
        hier_excluding,
        "filing.excludes num documento dividido por 'titulares'",
    ),
    Mutation(
        "filing-period-vazio",
        "period sem lista não diz se o documento tem período ou não",
        lambda b: b[PLANO]["contract"]["filing"].update({"period": None}),
        "period está vazio",
    ),
    Mutation(
        "filing-remessa-sobre-periodo-de-nada",
        "sem period e com a remessa como único parâmetro, as regras de original e substituição não valeriam",
        lambda b: (b[PLANO]["contract"]["filing"].pop("period"),
                   b[PLANO]["contract"].update({"parameters": [parameter(b[PLANO]["contract"], "tipoRemessa")]})),
        "escreva period: []",
    ),
    Mutation(
        "filing-period-parametro-inexistente",
        "período por um parâmetro que não existe nunca casa duas gerações",
        lambda b: b[PLANO]["contract"]["filing"].update({"period": ["competencia"]}),
        "que não é parâmetro deste contrato",
    ),
    Mutation(
        "filing-period-repetido",
        "o mesmo parâmetro duas vezes no período é erro de digitação",
        lambda b: b[PLANO]["contract"]["filing"].update({"period": ["dataBase", "dataBase"]}),
        "duas vezes",
    ),
    Mutation(
        "filing-remessa-parametro-inexistente",
        "remessa por parâmetro inexistente desliga a regra de original e substituição",
        lambda b: b[PLANO]["contract"]["filing"]["remittance"].update({"parameter": "tipo"}),
        "que não é parâmetro deste contrato",
    ),
    Mutation(
        "filing-remessa-no-periodo",
        "a remessa no período separaria a original da sua substituição",
        lambda b: b[PLANO]["contract"]["filing"].update({"period": ["dataBase", "tipoRemessa"]}),
        "também está em period",
    ),
    Mutation(
        "filing-remessa-fora-do-dominio",
        "um valor que o parâmetro não aceita nunca marca uma entrega",
        lambda b: b[PLANO]["contract"]["filing"]["remittance"].update({"replacement": "R"}),
        "fora do domain",
    ),
    Mutation(
        "filing-remessa-valores-iguais",
        "original e substituição com o mesmo valor não se distinguem",
        lambda b: b[PLANO]["contract"]["filing"]["remittance"].update({"replacement": "I"}),
        "precisam ser distintas",
    ),
    Mutation(
        "filing-substituicao-lista-vazia",
        "lista de substituição vazia não marca entrega nenhuma como substituição",
        lambda b: b[PLANO]["contract"]["filing"]["remittance"].update({"replacement": []}),
        "lista vazia",
    ),
    Mutation(
        "filing-substituicao-repetida",
        "o mesmo valor duas vezes na lista é erro de digitação",
        lambda b: b[PLANO]["contract"]["filing"]["remittance"].update({"replacement": ["S", "S"]}),
        "duas vezes",
    ),
    Mutation(
        "filing-substituicao-lista-com-original",
        "a original na lista de substituições faz as duas remessas se confundirem",
        lambda b: b[PLANO]["contract"]["filing"]["remittance"].update({"replacement": ["S", "I"]}),
        "precisam ser distintas",
    ),
    Mutation(
        "filing-substituicao-lista-fora-do-dominio",
        "um valor da lista que o parâmetro não aceita nunca marca uma entrega",
        lambda b: b[PLANO]["contract"]["filing"]["remittance"].update({"replacement": ["S", "X"]}),
        "fora do domain",
    ),
    Mutation(
        "filing-referencia-inexistente",
        "referência por parâmetro inexistente nunca seria exigida na substituição",
        lambda b: with_reference(b[PLANO]["contract"])["filing"]["remittance"].update({"reference": "protocolo"}),
        "que não é parâmetro deste contrato",
    ),
    Mutation(
        "filing-referencia-e-a-remessa",
        "a remessa não carrega o que a substituição substitui",
        lambda b: with_reference(b[PLANO]["contract"])["filing"]["remittance"].update({"reference": "tipoRemessa"}),
        "o próprio parâmetro da remessa",
    ),
    Mutation(
        "filing-referencia-no-periodo",
        "o recibo no período faria da substituição uma entrega à parte",
        lambda b: with_reference(b[PLANO]["contract"])["filing"].update({"period": ["dataBase", "recibo"]}),
        "não faz o período",
    ),
    Mutation(
        "filing-referencia-obrigatoria",
        "referência obrigatória exigiria recibo de toda original, que não substitui nada",
        lambda b: parameter(with_reference(b[PLANO]["contract"]), "recibo").update({"required": True}),
        "que é obrigatório",
    ),
    Mutation(
        "filing-referencia-sem-pattern",
        "a referência dispensa original aprovada, então um recibo sem formato valeria qualquer texto",
        lambda b: parameter(with_reference(b[PLANO]["contract"]), "recibo").pop("pattern"),
        "não declara pattern",
    ),
    Mutation(
        "filing-substituicao-lista-com-vazio",
        "um valor vazio na lista não é valor que o parâmetro aceite",
        lambda b: b[PLANO]["contract"]["filing"]["remittance"].update({"replacement": ["S", ""]}),
        "replacement lista ''",
    ),
    Mutation(
        "parametro-required-nao-booleano",
        "required escrito como texto seria lido pelo motor com outra regra",
        lambda b: parameter(b[PLANO]["contract"], "tipoRemessa").update({"required": "sim"}),
        "tem required 'sim'",
    ),
    Mutation(
        "parametro-pattern-alternancia-inteira",
        "uma alternância vale para o valor inteiro: 'I|S' recusa 'IS'",
        lambda b: parameter(b[PLANO]["contract"], "tipoRemessa").update({"pattern": "I|S", "domain": ["I", "S", "IS"]}),
        "tem domain com 'IS'",
    ),
    Mutation(
        "filing-referencia-com-default",
        "referência com default poria um recibo em toda original",
        lambda b: parameter(with_reference(b[PLANO]["contract"]), "recibo").update({"default": "123"}),
        "que tem default",
    ),
    Mutation(
        "filing-remessa-e-referencia-sobre-periodo-de-nada",
        "sem period e só com remessa e referência, as regras de original e substituição não valeriam",
        lambda b: (with_reference(b[PLANO]["contract"])["filing"].pop("period"),
                   b[PLANO]["contract"].update({"parameters": [parameter(b[PLANO]["contract"], "tipoRemessa"),
                                                               parameter(b[PLANO]["contract"], "recibo")]})),
        "escreva period: []",
    ),
    Mutation(
        "parametro-pattern-nao-compila",
        "pattern que não compila recusaria todo valor na requisição",
        lambda b: parameter(with_reference(b[PLANO]["contract"]), "recibo").update({"pattern": "[0-9"}),
        "parâmetro 'recibo' pattern não compila",
    ),
    Mutation(
        "parametro-pattern-em-tipo-errado",
        "pattern num parâmetro que não é texto não confere nada que o tipo já não confira",
        lambda b: parameter(b[PLANO]["contract"], "dataBase").update({"pattern": "[0-9]{4}-[0-9]{2}"}),
        "não é do tipo string",
    ),
    Mutation(
        "parametro-pattern-recusa-o-default",
        "default que o próprio pattern recusa é declaração impossível",
        lambda b: (parameter(b[PLANO]["contract"], "tipoRemessa").update({"pattern": "[IS]", "default": "X"}),
                   parameter(b[PLANO]["contract"], "tipoRemessa").pop("domain")),
        "tem default 'X' que o próprio pattern",
    ),
    Mutation(
        "parametro-pattern-recusa-o-dominio",
        "valor do domain que o próprio pattern recusa nunca poderia ser enviado",
        lambda b: parameter(b[PLANO]["contract"], "tipoRemessa").update({"pattern": "[I]"}),
        "tem domain com 'S', que o próprio pattern",
    ),
    Mutation(
        "parametro-default-fora-do-dominio",
        "default que o próprio domínio recusa é declaração impossível",
        lambda b: parameter(b[PLANO]["contract"], "tipoRemessa").update({"default": "X"}),
        "fora do próprio domain",
    ),
    Mutation(
        "parametro-mes-inexistente",
        "allowedMonths com mês que não existe torna o documento ingerável e ninguém sabe por quê",
        lambda b: parameter(b[PLANO]["contract"], "dataBase").update({"allowedMonths": ["06", "13"]}),
        "um mês é de '01' a '12'",
    ),
    Mutation(
        "parametro-mes-em-tipo-errado",
        "allowedMonths fora de um parâmetro month é restrição que não se aplica a nada",
        lambda b: parameter(b[PLANO]["contract"], "tipoRemessa").update({"allowedMonths": ["06"]}),
        "não é do tipo month",
    ),
    Mutation(
        "parametro-fechado-em-tipo-errado",
        "closed num parâmetro que não é mês nem data não nomeia período que feche",
        lambda b: parameter(b[PLANO]["contract"], "tipoRemessa").update({"closed": True}),
        "não nomeia período que feche",
    ),
    Mutation(
        "parametro-limite-de-meses-nao-positivo",
        "maxMonthsBack zero ou negativo recusaria toda data-base, inclusive a do último mês fechado",
        lambda b: parameter(b[PLANO]["contract"], "dataBase").update({"maxMonthsBack": 0}),
        "é um inteiro positivo",
    ),
    Mutation(
        "parametro-limite-de-meses-em-texto",
        "maxMonthsBack escrito como texto não é número de meses que o motor leia",
        lambda b: parameter(b[PLANO]["contract"], "dataBase").update({"maxMonthsBack": "24"}),
        "é um inteiro positivo",
    ),
    Mutation(
        "parametro-limite-de-meses-sem-fechamento",
        "maxMonthsBack conta a partir do último mês fechado, e um mês aberto não o tem",
        lambda b: parameter(b[PLANO]["contract"], "dataBase").update({"closed": False}),
        "declara maxMonthsBack e não é um month closed",
    ),
    Mutation(
        "parametro-limite-de-meses-em-tipo-errado",
        "maxMonthsBack fora de um parâmetro month não conta mês de nada",
        lambda b: parameter(b[PLANO]["contract"], "tipoRemessa").update({"maxMonthsBack": 24}),
        "declara maxMonthsBack e não é um month closed",
    ),
    Mutation(
        "parametro-fechado-nao-booleano",
        "closed escrito como texto passaria por verdadeiro sem ninguém ter decidido",
        lambda b: parameter(b[PLANO]["contract"], "dataBase").update({"closed": "sim"}),
        "é true ou false",
    ),
    Mutation(
        "nao-vazio-em-singleton",
        "nonEmpty num singleton não diz nada: é sempre uma linha",
        lambda b: dataset(b[PLANO]["contract"], "institution").update({"nonEmpty": True}),
        "declarado num singleton",
    ),
    Mutation(
        "vazio-so-declarado-nao-booleano",
        "emptyOnlyWhenDeclared escrito como texto passaria por verdadeiro sem ninguém ter decidido",
        lambda b: dataset(b[SEMESTRAL]["contract"], "ocorrencias").update({"emptyOnlyWhenDeclared": "sim"}),
        "emptyOnlyWhenDeclared é 'sim'",
        engine=True,
    ),
    Mutation(
        "vazio-so-declarado-em-singleton",
        "um singleton é sempre uma linha: não há vazio a declarar",
        lambda b: dataset(b[PLANO]["contract"], "institution").update({"emptyOnlyWhenDeclared": True}),
        "emptyOnlyWhenDeclared declarado num singleton",
        engine=True,
    ),
    Mutation(
        "vazio-so-declarado-em-conjunto-fechado",
        "num conjunto fechado o motor já recusa a leitura que não alcançou linha nenhuma",
        lambda b: dataset(b[JANELAS]["contract"], "linhas").update({"emptyOnlyWhenDeclared": True}),
        "emptyOnlyWhenDeclared declarado num conjunto fechado",
        engine=True,
    ),
    Mutation(
        "vazio-so-declarado-ao-lado-de-nao-vazio",
        "um conjunto que nunca sai vazio não tem vazio a declarar",
        lambda b: dataset(b[PLANO]["contract"], "saldos").update({"emptyOnlyWhenDeclared": True}),
        "emptyOnlyWhenDeclared ao lado de nonEmpty",
        engine=True,
    ),
    Mutation(
        "vazio-so-declarado-linhas-vazias-sem-motivo",
        "rows: [] sem pendingReason, num conjunto que só sai vazio declarado, não diz nem o que escrever nem por que não há",
        lambda b: ocorrencias(b, {"rows": []}),
        "só sai vazio quando o mapeamento o declara",
        engine=True,
    ),
    Mutation(
        "derivado-de-campo-inexistente",
        "prefixOf apontando para campo que o conjunto não declara não tem de onde cortar",
        lambda b: field(b[PLANO]["contract"], "institution", "cnpj8").update({"prefixOf": "cnpj14"}),
        "que o conjunto não declara",
    ),
    Mutation(
        "not-after-de-campo-inexistente",
        "notAfter apontando para campo que o conjunto não declara não tem com que comparar",
        lambda b: field(b[PLANO]["contract"], "institution", "cnpj8").update({"notAfter": "nope"}),
        "que o conjunto não declara",
    ),
    Mutation(
        "not-after-nao-texto",
        "notAfter que não é nome de campo não compara nada",
        lambda b: field(b[PLANO]["contract"], "institution", "abertura").update({"notAfter": 3}),
        "é o nome de um campo do conjunto",
    ),
    Mutation(
        "not-after-no-proprio-campo",
        "uma data não pode ser anterior a ela mesma",
        lambda b: field(b[PLANO]["contract"], "institution", "abertura").update({"notAfter": "abertura"}),
        "nomeia o próprio campo",
    ),
    Mutation(
        "not-after-entre-nao-datas",
        "notAfter compara datas; texto contra data não tem ordem",
        lambda b: field(b[PLANO]["contract"], "institution", "primeiraConta").update({"type": "string"}),
        "os dois são datas",
    ),
    Mutation(
        "derivado-sem-length",
        "prefixOf sem length não diz quantas posições cortar",
        lambda b: field(b[PLANO]["contract"], "institution", "cnpj8").pop("length"),
        "sem length",
    ),
    Mutation(
        "derivado-mapeado-no-binding",
        "o binding que mapeia o derivado daria duas respostas para uma posição",
        lambda b: b[PLANO]["binding"]["datasets"]["institution"]["fields"].update(
            {"cnpj8": {"from": "constant", "value": "12345678"}}),
        "mapeie a origem",
    ),
    Mutation(
        "derivado-mapeado-com-nulo",
        "`cnpj8:` sem valor ainda é um mapeamento do derivado no binding",
        lambda b: b[PLANO]["binding"]["datasets"]["institution"]["fields"].update({"cnpj8": None}),
        "mapeie a origem",
    ),
    Mutation(
        "derivado-nao-texto",
        "o corte produz texto; um derivado declarado como número não pode ser satisfeito",
        lambda b: field(b[PLANO]["contract"], "institution", "cnpj8").update({"type": "integer"}),
        "o derivado é string",
    ),
    Mutation(
        "gerado-desconhecido",
        "um gerador que o motor não conhece não escreve nada",
        lambda b: field(b[FECHADO]["contract"], "institution", "eventoId").update({"generate": "uuid"}),
        "o motor gera",
    ),
    Mutation(
        "gerado-nao-texto",
        "o número gerado é escrito como texto com zeros à esquerda",
        lambda b: field(b[FECHADO]["contract"], "institution", "eventoId").update({"type": "integer"}),
        "escrito como texto",
    ),
    Mutation(
        "gerado-sem-length",
        "sem length o motor não sabe em quantas posições escrever o número",
        lambda b: field(b[FECHADO]["contract"], "institution", "eventoId").pop("length"),
        "exige length de 18",
    ),
    Mutation(
        "gerado-length-curto",
        "17 posições não cabem o maior número que o gerador emite",
        lambda b: field(b[FECHADO]["contract"], "institution", "eventoId").update({"length": 17}),
        "exige length de 18",
    ),
    Mutation(
        "gerado-length-longo",
        "o preenchimento é escrito a cada geração; nenhum arquivo precisa de mais de 64 posições",
        lambda b: field(b[FECHADO]["contract"], "institution", "eventoId").update({"length": 65}),
        "exige length de 18",
    ),
    Mutation(
        "gerado-com-pattern",
        "o motor decide sozinho a forma do campo gerado",
        lambda b: field(b[FECHADO]["contract"], "institution", "eventoId").update({"pattern": "[0-9]{18}"}),
        "com `pattern`",
    ),
    Mutation(
        "gerado-com-dominio",
        "um conjunto fechado de valores não comporta um número gerado",
        lambda b: field(b[FECHADO]["contract"], "institution", "eventoId").update({"domain": ["1"]}),
        "com `domain`",
    ),
    Mutation(
        "gerado-derivado",
        "um campo não pode ser gerado e cortado de outro ao mesmo tempo",
        lambda b: field(b[FECHADO]["contract"], "institution", "eventoId").update({"prefixOf": "cnpj8"}),
        "com `prefixOf`",
    ),
    Mutation(
        "gerado-fora-de-singleton",
        "o motor gera um valor por entrega, então o campo gerado mora num conjunto de uma linha",
        lambda b: dataset(b[FECHADO]["contract"], "linhas")["fields"].append(
            {"name": "eventoId", "type": "string", "length": 18, "required": True,
             "generate": "timeOrderedId", "description": "Número."}),
        "não é singleton",
    ),
    Mutation(
        "gerado-em-singleton-filho",
        "um singleton aninhado é uma linha por linha do pai, não uma por entrega",
        lambda b: b[FECHADO]["contract"]["datasets"].append(
            {"name": "detalhe", "description": "Detalhe.", "grain": "singleton",
             "childOf": {"dataset": "linhas"},
             "fields": [{"name": "eventoId", "type": "string", "length": 18, "required": True,
                         "generate": "timeOrderedId", "description": "Número."}]}),
        "não é singleton",
    ),
    Mutation(
        "gerado-lido-por-transformacao",
        "a transformação roda antes de o motor gerar o valor, e leria nada",
        lambda b: b[FECHADO]["contract"]["rules"].append(
            {"id": "por-evento", "appliesTo": "institution",
             "transform": {"negateWhen": {"field": "eventoId", "table": "t", "key": "eventoId", "equals": "d"}}}),
        "que o motor gera depois das transformações",
    ),
    Mutation(
        "gerado-com-instituicao",
        "só o motor escreve um campo gerado",
        lambda b: field(b[FECHADO]["contract"], "institution", "eventoId").update({"identifiesInstitution": True}),
        "com `identifiesInstitution`",
    ),
    Mutation(
        "gerado-com-expects",
        "só o motor escreve um campo gerado",
        lambda b: field(b[FECHADO]["contract"], "institution", "eventoId").update({"expects": "dígitos"}),
        "com `expects`",
    ),
    Mutation(
        "gerado-com-normalize",
        "só o motor escreve um campo gerado",
        lambda b: field(b[FECHADO]["contract"], "institution", "eventoId").update({"normalize": "digits"}),
        "com `normalize`",
    ),
    Mutation(
        "gerado-com-digito",
        "só o motor escreve um campo gerado",
        lambda b: field(b[FECHADO]["contract"], "institution", "eventoId").update({"checkDigit": "cnpj"}),
        "com `checkDigit`",
    ),
    Mutation(
        "contem-sem-valores",
        "uma conferência de que o conjunto contém um valor precisa dizer qual",
        lambda b: rule(b[FECHADO]["contract"], "tipo-principal")["check"]["contains"].update({"values": []}),
        "contains não lista valores",
    ),
    Mutation(
        "contem-em-conjunto-que-pode-ser-vazio",
        "um conjunto que tem de conter um valor não pode ser entregue vazio",
        lambda b: dataset(b[FECHADO]["contract"], "tipos").pop("nonEmpty"),
        "declare `nonEmpty`",
    ),
    Mutation(
        "contem-valor-vazio",
        "um valor vazio é satisfeito por qualquer linha em branco",
        lambda b: rule(b[FECHADO]["contract"], "tipo-principal")["check"]["contains"].update({"values": ["1", ""]}),
        "valor vazio",
    ),
    Mutation(
        "contem-valor-fora-do-dominio",
        "um valor que o campo nunca carrega é uma conferência que nenhum arquivo passa",
        lambda b: rule(b[FECHADO]["contract"], "tipo-principal")["check"]["contains"].update({"values": ["9"]}),
        "domain",
    ),
    Mutation(
        "contem-valor-nao-texto",
        "um valor da conferência é texto, como o arquivo o escreve",
        lambda b: rule(b[FECHADO]["contract"], "tipo-principal")["check"]["contains"].update({"values": [1]}),
        "não é texto",
    ),
    Mutation(
        "contem-chave-desconhecida",
        "uma chave que a conferência não tem é uma promessa que ninguém cumpre",
        lambda b: rule(b[FECHADO]["contract"], "tipo-principal")["check"]["contains"].update({"qualquer": True}),
        "que ele não tem",
    ),
    Mutation(
        "contem-campo-inexistente",
        "a conferência lê um campo que o conjunto não declara",
        lambda b: rule(b[FECHADO]["contract"], "tipo-principal")["check"]["contains"].update({"field": "nada"}),
        "nada",
    ),
    Mutation(
        "lista-em-classe",
        "um caso de classe responde uma linha de conjunto fechado, nunca uma lista",
        lambda b: b[FECHADO]["binding"]["datasets"]["linhas"]["fields"]["valor"]["byRowClass"][0].update({"values": ["1"]}),
        "escreve `values`",
    ),
    Mutation(
        "lista-duas-no-conjunto",
        "nada diz qual valor de uma lista vai com qual da outra",
        lambda b: (dataset(b[FECHADO]["contract"], "tipos")["fields"].append({"name": "extra", "type": "string", "required": False, "description": "Extra."}), b[FECHADO]["binding"]["datasets"]["tipos"]["fields"].update({"extra": {"from": "constant", "values": ["a"]}})),
        "duas listas",
    ),
    Mutation(
        "lista-com-valor-de-tamanho-errado",
        "o arquivo dá ao campo um número fixo de posições",
        lambda b: (field(b[FECHADO]["contract"], "tipos", "tipo").update({"length": 1, "domain": ["1", "22"]}), b[FECHADO]["binding"]["datasets"]["tipos"]["fields"]["tipo"].update({"values": ["1", "22"]})),
        "posições",
    ),
    Mutation(
        "lista-com-valor-vazio",
        "um valor vazio escreveria uma linha sem nada",
        lambda b: b[FECHADO]["binding"]["datasets"]["tipos"]["fields"]["tipo"].update({"values": ["1", " "]}),
        "valor vazio",
    ),
    Mutation(
        "lista-fora-do-pattern",
        "o pattern do campo recusaria o valor na geração",
        lambda b: (field(b[FECHADO]["contract"], "tipos", "tipo").update({"pattern": "[12]"}), b[FECHADO]["binding"]["datasets"]["tipos"]["fields"]["tipo"].update({"values": ["1", "3"]})),
        "pattern do campo recusa",
    ),
    Mutation(
        "lista-com-pattern-que-nao-compila",
        "a list under a pattern that does not compile is refused, not a traceback",
        lambda b: (field(b[FECHADO]["contract"], "tipos", "tipo").update({"pattern": "([12]"}), b[FECHADO]["binding"]["datasets"]["tipos"]["fields"]["tipo"].update({"values": ["1", "2"]})),
        "não compila",
    ),
    Mutation(
        "lista-nao-texto",
        "uma lista de valores é uma lista de textos",
        lambda b: b[FECHADO]["binding"]["datasets"]["tipos"]["fields"]["tipo"].update({"values": [1, 3]}),
        "lista de textos",
    ),
    Mutation(
        "lista-sob-singleton-aninhado",
        "só sob um singleton de topo cada valor é uma linha da entrega",
        lambda b: (b[FECHADO]["contract"]["datasets"].insert(1, {"name": "interno", "description": "Interno.", "grain": "singleton", "childOf": {"dataset": "institution"}, "fields": [{"name": "x", "type": "string", "required": False, "description": "X."}]}), dataset(b[FECHADO]["contract"], "tipos").update({"childOf": {"dataset": "interno"}, "nonEmpty": False}), b[FECHADO]["binding"]["datasets"].update({"interno": {"fields": {"x": {"from": "constant", "value": "a"}}}})),
        "singleton de topo",
    ),
    Mutation(
        "lista-com-valor-fora-do-dominio",
        "um valor que o domain recusa seria recusado na geração",
        lambda b: b[FECHADO]["binding"]["datasets"]["tipos"]["fields"]["tipo"].update({"values": ["1", "9"]}),
        "que o domain do campo recusa",
    ),
    Mutation(
        "lista-repetida",
        "o mesmo valor duas vezes é a mesma linha duas vezes",
        lambda b: b[FECHADO]["binding"]["datasets"]["tipos"]["fields"]["tipo"].update({"values": ["1", "1"]}),
        "duas vezes",
    ),
    Mutation(
        "lista-em-singleton",
        "um singleton é uma linha; uma lista dá várias",
        lambda b: b[FECHADO]["binding"]["datasets"]["institution"]["fields"].update({"cnpj8": {"from": "constant", "values": ["12345678"]}}),
        "não é um conjunto pendurado num singleton",
    ),
    Mutation(
        "lista-em-consulta",
        "um conjunto que lê consulta tem as linhas dela",
        lambda b: b[FECHADO]["binding"]["datasets"]["tipos"].update({"from": {"query": "estoque"}}),
        "lê a consulta",
    ),
    Mutation(
        "lista-constante-vazia",
        "uma constante vazia não escreve linha nenhuma",
        lambda b: b[FECHADO]["binding"]["datasets"]["tipos"]["fields"].update({"tipo": {"from": "constant", "values": []}}),
        "lista vazia numa constante",
    ),
    Mutation(
        "lista-manual-vazia-sem-motivo",
        "quem completa o mapeamento não vê o que fazer",
        lambda b: b[FECHADO]["binding"]["datasets"]["tipos"]["fields"].update({"tipo": {"from": "manual", "values": []}}),
        "sem `pendingReason`",
    ),
    Mutation(
        "lista-de-consulta",
        "só constante ou manual escreve uma lista",
        lambda b: b[FECHADO]["binding"]["datasets"]["tipos"]["fields"].update({"tipo": {"from": "query", "column": "x", "values": ["1"]}}),
        "constante ou manual",
    ),
    Mutation(
        "lista-ao-lado-de-valor",
        "um campo é um valor ou uma lista",
        lambda b: b[FECHADO]["binding"]["datasets"]["tipos"]["fields"]["tipo"].update({"value": "1"}),
        "ao lado de `value`",
    ),
    Mutation(
        "nao-vazio-sob-pai-de-varias-linhas",
        "sob um pai de várias linhas, vazio poderia ser sob um ou sob todos",
        lambda b: dataset(b[HIER]["contract"], "detalhes").update({"nonEmpty": True}),
        "não é singleton de topo",
    ),
    Mutation(
        "vazio-so-declarado-sob-pai-de-varias-linhas",
        "sob um pai de várias linhas, vazio poderia ser sob um ou sob todos",
        lambda b: dataset(b[HIER]["contract"], "detalhes").update({"emptyOnlyWhenDeclared": True}),
        "não é singleton de topo",
        engine=True,
    ),
    Mutation(
        "gerado-mapeado-no-binding",
        "o motor recusaria um binding que mapeia o campo que ele gera",
        lambda b: b[FECHADO]["binding"]["datasets"]["institution"]["fields"].update(
            {"eventoId": {"from": "constant", "value": "000000000000000001"}}),
        "motor gera (generate)",
    ),
    Mutation(
        "gerado-escrito-vazio",
        "`generate:` sem valor é um contrato começado e não terminado",
        lambda b: field(b[FECHADO]["contract"], "institution", "eventoId").update({"generate": None}),
        "generate",
    ),

    # ------------------------------------------ entrega dividida (filing.splitBy)
    Mutation(
        "split-sem-nome",
        "splitBy escrito e vazio não é \"sem divisão\": o curador começou e não terminou",
        lambda b: b[SPLIT]["contract"]["filing"].update({"splitBy": ""}),
        "filing.splitBy é ''; nomeia o conjunto cuja linha é entregue uma a uma",
        engine=True,
    ),
    Mutation(
        "split-nao-texto",
        "o conjunto dividido é nomeado por texto",
        lambda b: b[SPLIT]["contract"]["filing"].update({"splitBy": ["pessoa"]}),
        "filing.splitBy é ['pessoa']; nomeia o conjunto cuja linha é entregue uma a uma",
        engine=True,
    ),
    Mutation(
        "split-conjunto-inexistente",
        "um conjunto que o contrato não declara não tem linha para entregar",
        lambda b: b[SPLIT]["contract"]["filing"].update({"splitBy": "fantasma"}),
        "filing.splitBy nomeia 'fantasma', que não é conjunto deste contrato",
        engine=True,
    ),
    Mutation(
        "split-sem-periodo",
        "com `period: []` toda geração é a mesma entrega, e a entrega dividida estende o período",
        lambda b: b[SPLIT]["contract"]["filing"].update({"period": []}),
        "filing.splitBy está declarado com `period: []`",
        engine=True,
    ),
    Mutation(
        "split-singleton",
        "um singleton é uma entrega só, não uma divisão",
        lambda b: (b[SPLIT]["contract"]["datasets"].append(
            {"name": "cabecalho", "description": "Cabeçalho.", "grain": "singleton",
             "fields": [{"name": "codigo", "type": "string", "required": True, "description": "Código."}]}),
            b[SPLIT]["contract"]["filing"].update({"splitBy": "cabecalho"})),
        "filing.splitBy nomeia 'cabecalho', um singleton",
        engine=True,
    ),
    Mutation(
        "split-conjunto-fechado",
        "as linhas de um conjunto fechado são do catálogo, iguais para todo cliente",
        lambda b: dataset(b[SPLIT]["contract"], "pessoa").update(
            {"rowSet": {"from": "contas.yaml", "key": "documento"}}),
        "filing.splitBy nomeia 'pessoa', um conjunto fechado",
        engine=True,
    ),
    Mutation(
        "split-conjunto-filho",
        "um conjunto pendurado em outro é várias linhas por linha do pai, e uma entrega não pende de outra",
        lambda b: b[SPLIT]["contract"]["filing"].update({"splitBy": "conta"}),
        "filing.splitBy nomeia 'conta', que pende de 'pessoa'",
        engine=True,
    ),
    Mutation(
        "split-sem-grao",
        "sem grão nada distingue uma entrega dividida da outra",
        lambda b: dataset(b[SPLIT]["contract"], "pessoa").pop("grain"),
        "filing.splitBy nomeia 'pessoa', que não declara grain",
        engine=True,
    ),
    Mutation(
        "gerado-em-filho-do-split",
        "o conjunto pendurado no dividido tem várias linhas por entrega",
        lambda b: dataset(b[SPLIT]["contract"], "conta")["fields"].append(
            {"name": "eventId", "type": "string", "length": 18, "required": True,
             "generate": "timeOrderedId", "description": "Número."}),
        "conta.eventId.generate está num conjunto que não é singleton nem o conjunto dividido",
        engine=True,
    ),
    Mutation(
        "gerado-em-topo-nao-dividido",
        "um conjunto de topo que não é o dividido tem várias linhas por entrega",
        lambda b: (dataset(b[SPLIT]["contract"], "limite")["fields"].append(
                       {"name": "eventId", "type": "string", "length": 18, "required": True,
                        "generate": "timeOrderedId", "description": "Número."}),
                   dataset(b[SPLIT]["contract"], "limite")["consolidation"]["columns"].update(
                       {"eventId": "first"})),
        "limite.eventId.generate está num conjunto que não é singleton nem o conjunto dividido",
        engine=True,
    ),

    # ------------------------------------------- manter linhas (transform.keepWhen)
    Mutation(
        "keep-com-where",
        "as condições já dizem quais linhas ficam; um where deixaria linhas que nada julga",
        lambda b: rule(b[SPLIT]["contract"], "conta-reportavel").update({"where": {"field": "titular", "equals": "x"}}),
        "declara where numa regra keepWhen",
        engine=True,
    ),
    Mutation(
        "keep-com-severity",
        "manter linhas é uma transformação, e uma transformação não falha",
        lambda b: rule(b[SPLIT]["contract"], "conta-reportavel").update({"severity": "error"}),
        "regra 'conta-reportavel' é uma transformação e declara severity",
        engine=True,
    ),
    Mutation(
        "keep-em-conjunto-fechado",
        "as linhas de um conjunto fechado são do catálogo; nenhuma regra as descarta",
        lambda b: dataset(b[SPLIT]["contract"], "pessoa").update(
            {"rowSet": {"from": "contas.yaml", "key": "documento"}}),
        "mantém linhas de 'pessoa', um conjunto fechado",
        engine=True,
    ),
    Mutation(
        "keep-nao-mapeamento",
        "keepWhen é um mapeamento com anyOf",
        lambda b: rule(b[SPLIT]["contract"], "pessoa-com-conta")["transform"].update({"keepWhen": ["conta"]}),
        "keepWhen é ['conta']; keepWhen é um mapeamento com anyOf",
        engine=True,
    ),
    Mutation(
        "keep-chave-desconhecida",
        "allOf não é da gramática: uma linha fica quando QUALQUER condição vale",
        lambda b: rule(b[SPLIT]["contract"], "pessoa-com-conta")["transform"]["keepWhen"].update(
            {"allOf": [{"hasRows": "conta"}]}),
        "keepWhen declara ['allOf']; keepWhen é só anyOf",
        engine=True,
    ),
    Mutation(
        "keep-sem-condicao",
        "uma regra sem condição descartaria toda linha",
        lambda b: keep(b, "pessoa-com-conta").clear(),
        "anyOf não lista condição nenhuma",
        engine=True,
    ),
    Mutation(
        "keep-anyof-nao-lista",
        "anyOf é a lista das condições",
        lambda b: rule(b[SPLIT]["contract"], "pessoa-com-conta")["transform"]["keepWhen"].update(
            {"anyOf": {"hasRows": "conta"}}),
        "anyOf lista as condições que mantêm uma linha",
        engine=True,
    ),
    Mutation(
        "keep-condicao-nao-mapeamento",
        "uma condição é um mapeamento que nomeia o seu tipo",
        lambda b: keep(b, "pessoa-com-conta").__setitem__(0, "conta"),
        "anyOf[0] é 'conta'; uma condição é um mapeamento",
        engine=True,
    ),
    Mutation(
        "keep-condicao-vazia",
        "uma condição sem tipo não diz nada",
        lambda b: keep(b, "pessoa-com-conta").__setitem__(0, {}),
        "nomeia 0 tipos de condição",
        engine=True,
    ),
    Mutation(
        "keep-condicao-dupla",
        "uma condição é exatamente um tipo; dois seriam um E que a gramática não tem",
        lambda b: keep(b, "pessoa-com-conta")[0].update({"field": {"name": "nome", "present": True}}),
        "nomeia 2 tipos de condição",
        engine=True,
    ),
    Mutation(
        "keep-condicao-desconhecida",
        "o motor executa parameter, field, exceeds e hasRows",
        lambda b: keep(b, "pessoa-com-conta").__setitem__(0, {"lacks": "conta"}),
        "é 'lacks'; uma condição é um de parameter, field, exceeds, hasRows",
        engine=True,
    ),
    Mutation(
        "keep-parametro-desconhecido",
        "um parâmetro que o contrato não declara nunca tem valor",
        lambda b: keep(b)[0]["parameter"].update({"name": "competencia"}),
        "nomeia o parâmetro 'competencia', que o contrato não declara",
        engine=True,
    ),
    Mutation(
        "keep-parametro-sem-nome",
        "a condição de parâmetro nomeia o parâmetro",
        lambda b: keep(b)[0]["parameter"].pop("name"),
        "parameter.name é None; parameter nomeia um parâmetro de geração",
        engine=True,
    ),
    Mutation(
        "keep-parte-de-texto",
        "mês e ano se leem de um month ou de um date, não de um texto",
        lambda b: keep(b)[0]["parameter"].update({"name": "tipoRemessa"}),
        "lê o mês do parâmetro 'tipoRemessa'",
        engine=True,
    ),
    Mutation(
        "keep-parte-desconhecida",
        "a parte é o mês ou o ano",
        lambda b: keep(b)[0]["parameter"].update({"part": "day"}),
        "part é 'day'; part é month ou year",
        engine=True,
    ),
    Mutation(
        "keep-parametro-sem-valores",
        "uma comparação com nada nunca vale",
        lambda b: keep(b)[0]["parameter"].update({"in": []}),
        "parameter.in não lista valor nenhum",
        engine=True,
    ),
    Mutation(
        "keep-parametro-valores-nao-lista",
        "in é a lista dos valores",
        lambda b: keep(b)[0]["parameter"].update({"in": "12"}),
        "parameter.in é '12'; in lista os valores",
        engine=True,
    ),
    Mutation(
        "keep-parametro-chave-desconhecida",
        "a condição de parâmetro compara com in, e só",
        lambda b: keep(b)[0]["parameter"].update({"equals": "12"}),
        "parameter declara ['equals']; parameter é name, part e in",
        engine=True,
    ),
    Mutation(
        "keep-campo-desconhecido",
        "um campo que o conjunto não declara nunca está escrito",
        lambda b: keep(b)[1]["field"].update({"name": "encerradaEm"}),
        "lê o campo 'encerradaEm', que 'conta' não declara",
        engine=True,
    ),
    Mutation(
        "keep-campo-present-e-in",
        "present e in são duas perguntas; a condição faz uma",
        lambda b: keep(b)[1]["field"].update({"in": ["2026-01-01"]}),
        "field compara com present ou in, exatamente um dos dois",
        engine=True,
    ),
    Mutation(
        "keep-campo-sem-comparacao",
        "um campo sem present nem in não pergunta nada",
        lambda b: keep(b)[1]["field"].pop("present"),
        "field compara com present ou in, exatamente um dos dois",
        engine=True,
    ),
    Mutation(
        "keep-campo-present-nao-booleano",
        "present é true ou false",
        lambda b: keep(b)[1]["field"].update({"present": "sim"}),
        "field.present é 'sim'; present é true ou false",
        engine=True,
    ),
    Mutation(
        "keep-campo-in-vazio",
        "uma comparação com nada nunca vale",
        lambda b: (keep(b)[1]["field"].pop("present"), keep(b)[1]["field"].update({"in": []})),
        "field.in não lista valor nenhum",
        engine=True,
    ),
    Mutation(
        "keep-campo-chave-desconhecida",
        "a condição de campo é name, e present ou in",
        lambda b: keep(b)[1]["field"].update({"equals": "x"}),
        "field declara ['equals']; field é name, e present ou in",
        engine=True,
    ),
    Mutation(
        "keep-campo-gerado",
        "a regra roda antes de o motor gerar o valor, e leria nada",
        lambda b: keep(b, "pessoa-com-conta").__setitem__(0, {"field": {"name": "eventId", "present": True}}),
        "regra 'pessoa-com-conta' é uma transformação que lê 'eventId'",
        engine=True,
    ),
    Mutation(
        "keep-soma-conjunto-desconhecido",
        "um conjunto que o contrato não declara não tem o que somar",
        lambda b: exceeds(b).update({"set": "limites"}),
        "soma o conjunto 'limites', que o contrato não declara",
        engine=True,
    ),
    Mutation(
        "keep-soma-sem-conjunto",
        "exceeds nomeia o conjunto somado",
        lambda b: exceeds(b).pop("set"),
        "exceeds.set é None; exceeds nomeia o conjunto",
        engine=True,
    ),
    Mutation(
        "keep-match-vazio",
        "sem par, toda linha do conjunto somado seria de toda linha mantida",
        lambda b: exceeds(b).update({"match": {}}),
        "exceeds.match não pareia campo nenhum",
        engine=True,
    ),
    Mutation(
        "keep-match-nao-mapeamento",
        "match pareia campo com campo",
        lambda b: exceeds(b).update({"match": ["documento"]}),
        "exceeds.match é ['documento']; match pareia campos",
        engine=True,
    ),
    Mutation(
        "keep-match-campo-do-somado-desconhecido",
        "a chave de um par é um campo do conjunto somado",
        lambda b: exceeds(b).update({"match": {"titular": "titular"}}),
        "pareia 'limite.titular', um campo que esse conjunto não declara",
        engine=True,
    ),
    Mutation(
        "keep-match-campo-do-mantido-desconhecido",
        "o valor de um par é um campo da linha mantida",
        lambda b: exceeds(b).update({"match": {"documento": "titularNI"}}),
        "lê o campo 'titularNI', que 'conta' não declara",
        engine=True,
    ),
    Mutation(
        "keep-match-valor-nao-texto",
        "o valor de um par é o nome de um campo",
        lambda b: exceeds(b).update({"match": {"documento": ["titular"]}}),
        "exceeds.match.documento é ['titular']",
        engine=True,
    ),
    Mutation(
        "keep-groupby-desconhecido",
        "uma soma por um campo que o conjunto não declara não agrupa nada",
        lambda b: exceeds(b).update({"groupBy": ["competencia"]}),
        "agrupa por 'limite.competencia', um campo que esse conjunto não declara",
        engine=True,
    ),
    Mutation(
        "keep-groupby-nao-lista",
        "groupBy é a lista dos campos",
        lambda b: exceeds(b).update({"groupBy": "mes"}),
        "exceeds.groupBy é 'mes'; groupBy lista os campos",
        engine=True,
    ),
    Mutation(
        "keep-soma-campo-desconhecido",
        "um campo que o conjunto não declara não tem o que somar",
        lambda b: exceeds(b).update({"sum": "debitos"}),
        "soma 'limite.debitos', um campo que esse conjunto não declara",
        engine=True,
    ),
    Mutation(
        "keep-soma-nao-decimal",
        "a soma é de valores decimais",
        lambda b: exceeds(b).update({"sum": "mes"}),
        "soma 'limite.mes', um campo 'string'; uma soma lê um campo decimal",
        engine=True,
    ),
    Mutation(
        "keep-soma-gerado",
        "a regra roda antes de o motor gerar o valor somado",
        lambda b: exceeds(b).update({"set": "pessoa", "groupBy": [], "sum": "eventId"}),
        "soma 'pessoa.eventId', que o motor gera depois das transformações",
        engine=True,
    ),
    Mutation(
        "keep-exceeds-chave-desconhecida",
        "exceeds é set, match, groupBy, sum e over",
        lambda b: exceeds(b).update({"having": "x"}),
        "exceeds declara ['having']",
        engine=True,
    ),
    Mutation(
        "keep-sem-over",
        "sem tabela não há limite a comparar",
        lambda b: exceeds(b).pop("over"),
        "exceeds.over é None; over nomeia a tabela",
        engine=True,
    ),
    Mutation(
        "keep-over-chave-desconhecida",
        "over é table e key",
        lambda b: exceeds(b)["over"].update({"default": "2000.00"}),
        "over declara ['default']; over é table e key",
        engine=True,
    ),
    Mutation(
        "keep-tabela-desconhecida",
        "uma tabela que o contrato não publica não dá limite",
        lambda b: exceeds(b)["over"].update({"table": "tetos"}),
        "consulta a tabela 'tetos', que o contrato não publica",
        engine=True,
    ),
    Mutation(
        "keep-chave-do-limite-desconhecida",
        "o limite é procurado por um campo da linha mantida",
        lambda b: exceeds(b)["over"].update({"key": "tpNI2"}),
        "lê o campo 'tpNI2', que 'conta' não declara",
        engine=True,
    ),
    Mutation(
        "keep-limite-nao-numero",
        "um limite que não é número recusaria a geração na primeira linha comparada",
        lambda b: b[SPLIT]["tabelas"]["limites.yaml"]["byPrefix"].update({"1": "dois mil"}),
        "a entrada '1' é 'dois mil'; um limite é um número",
        engine=True,
    ),
    Mutation(
        "keep-hasrows-fora-da-arvore",
        "hasRows lê as linhas que a linha mantida tem num conjunto pendurado nela",
        lambda b: keep(b, "pessoa-com-conta")[0].update({"hasRows": "limite"}),
        "nomeia 'limite', que não é um conjunto pendurado diretamente em 'pessoa'",
        engine=True,
    ),
    Mutation(
        "keep-hasrows-neto",
        "só o filho direto é pareado com a linha mantida",
        lambda b: (b[SPLIT]["contract"]["datasets"].append(
            {"name": "movimento", "description": "Movimentos.", "grain": ["seq"], "childOf": {"dataset": "conta"},
             "fields": [{"name": "seq", "type": "string", "required": True, "description": "Sequência."}]}),
            keep(b, "pessoa-com-conta")[0].update({"hasRows": "movimento"})),
        "nomeia 'movimento', que não é um conjunto pendurado diretamente em 'pessoa'",
        engine=True,
    ),
    Mutation(
        "keep-hasrows-vazio",
        "hasRows nomeia um conjunto",
        lambda b: keep(b, "pessoa-com-conta")[0].update({"hasRows": ""}),
        "hasRows é ''; hasRows nomeia um conjunto pendurado",
        engine=True,
    ),

    # ------------------------------------- o formato do valor e o pattern que o confere
    Mutation(
        "formato-pattern-com-ponto",
        "o formato escreve vírgula, e um pattern com ponto recusaria toda linha na geração",
        lambda b: field(b[SPLIT]["contract"], "conta", "saldo")["format"].update(
            {"pattern": "-?[0-9]{1,19}\\.[0-9]{2}"}),
        "o formato escreve '0,00' (o valor 0) e o pattern",
        engine=False,
        catalog_only=CATALOG_ONLY_FORMAT,
    ),
    Mutation(
        "formato-sinal-fora-do-lugar",
        "o pattern declara um sinal, e o motor escreve o sinal na frente",
        lambda b: field(b[SPLIT]["contract"], "conta", "saldo")["format"].update(
            {"pattern": "[0-9]{1,19},[0-9]{2}-?"}),
        "o formato escreve '-1234,50' (o valor -1234.5) e o pattern",
        engine=False,
        catalog_only=CATALOG_ONLY_FORMAT,
    ),
    Mutation(
        "formato-escala-maior-que-o-pattern",
        "três casas onde o pattern pede duas",
        lambda b: field(b[SPLIT]["contract"], "conta", "saldo")["format"].update({"scale": 3}),
        "o formato escreve '0,000' (o valor 0) e o pattern",
        engine=False,
        catalog_only=CATALOG_ONLY_FORMAT,
    ),
    Mutation(
        "formato-escala-nao-exata",
        "sem scaleIsExact o zero sai '0', sem as casas que o pattern pede",
        lambda b: field(b[SPLIT]["contract"], "conta", "saldo")["format"].pop("scaleIsExact"),
        "o formato escreve '0' (o valor 0) e o pattern",
        engine=False,
        catalog_only=CATALOG_ONLY_FORMAT,
    ),
    Mutation(
        "formato-escala-exata-sem-escala",
        "exatamente quantas casas, sem dizer quantas",
        lambda b: field(b[SPLIT]["contract"], "conta", "saldo")["format"].pop("scale"),
        "conta.saldo.format.scaleIsExact é true e nenhuma scale é declarada",
        engine=True,
    ),
    Mutation(
        "formato-escala-exata-nao-booleana",
        "scaleIsExact é true ou false",
        lambda b: field(b[SPLIT]["contract"], "conta", "saldo")["format"].update({"scaleIsExact": "sim"}),
        "conta.saldo.format.scaleIsExact é 'sim'; é true ou false",
        engine=True,
    ),

    # ------------------------- forma errada no binding reprova, nunca estoura (sobrevivência)
    Mutation(
        "agregacao-em-lista-numa-composicao",
        "uma agregação é um mapeamento; a conferência das colunas que sobrevivem estourava",
        lambda b: query(b[SPLIT]["binding"], "creditos_mes").update({"aggregate": ["documento", "mes"]}),
        "a agregação de 'creditos_mes' não é um mapa",
        engine=True,
    ),
    Mutation(
        "medida-nao-mapeamento-numa-composicao",
        "uma medida é um mapeamento de as, fn e of; a conferência das colunas estourava",
        lambda b: query(b[SPLIT]["binding"], "creditos_mes")["aggregate"]["measures"].__setitem__(0, "creditos"),
        "consulta 'creditos_mes': a medida #1 é 'creditos'",
        engine=True,
    ),
    Mutation(
        "origem-com-consulta-em-lista",
        "a consulta de uma origem é um nome; a conferência das colunas estourava",
        lambda b: b[SPLIT]["binding"]["datasets"]["conta"]["from"].update({"query": ["contas"]}),
        "conjunto 'conta' vem da consulta ['contas'], que não é um nome",
        engine=True,
    ),
    Mutation(
        "medida-com-as-em-lista-num-total-corrido",
        "o nome de uma medida é texto; a conferência do total corrido estourava",
        lambda b: query(b[SPLIT]["binding"], "creditos_mes")["aggregate"]["measures"][0].update({"as": ["creditos"]}),
        "consulta 'creditos_mes': a medida #1 tem as ['creditos']",
        engine=True,
    ),

    # ------------------------------- a gramática de binding das Fases 1–2 (doc-split)
    Mutation(
        "periodo-de-granularidade-desconhecida",
        "um período é dia, mês, trimestre, semestre ou ano; outra palavra não corta nada",
        lambda b: query(b[SPLIT]["binding"], "movimentos")["filters"][0]["values"][0].update({"of": "week"}),
        "um período é day, month, quarter, semester ou year",
        engine=True,
    ),
    Mutation(
        "inicio-do-periodo-com-lte",
        "o início do período é dentro dele (gte), o que vem antes dele (lt) ou o fim de um intervalo que passa dele (gt); lte tomaria o intervalo que só termina no início",
        lambda b: query(b[SPLIT]["binding"], "saldo_anterior")["filters"][0].update({"operator": "lte"}),
        "compara o start do período com 'lte'; use 'gte', ou 'lt' para o que vem antes dele, ou 'gt' para o fim de um intervalo que passa dele",
        engine=True,
    ),
    Mutation(
        "fim-do-periodo-com-gt",
        "o fim do período só se compara com lt; gt tomaria o período seguinte",
        lambda b: query(b[SPLIT]["binding"], "movimentos")["filters"][1].update({"operator": "gt"}),
        "compara o end do período com 'gt'; use 'lt'",
        engine=True,
    ),
    Mutation(
        "ponta-errada-dentro-de-anyof",
        "o motor confere a ponta de um período em toda condição, também no membro de um anyOf",
        lambda b: an_unread_query(b, filters=[{"anyOf": [{"field": "x", "operator": "eq", "values": ["a"]}, dict(MES_START_LTE)]}]),
        "filters[0].anyOf[1] de 'lida_por_ninguem': compara o start do período com 'lte'",
        engine=True,
    ),
    Mutation(
        "ponta-errada-dentro-de-allof",
        "o motor confere a ponta de um período no membro de um allOf, a qualquer profundidade",
        lambda b: an_unread_query(b, filters=[{"anyOf": [{"allOf": [dict(MES_START_LTE)]}]}]),
        "filters[0].anyOf[0].allOf[0] de 'lida_por_ninguem': compara o start do período com 'lte'",
        engine=True,
    ),
    Mutation(
        "ponta-errada-no-having",
        "o motor confere a ponta de um período também no having",
        lambda b: an_unread_query(b, aggregate=SALDO_AGGREGATE, having=[
            {"field": "saldo", "operator": "lte", "values": [{"parameter": "mes", "at": "start"}]}]),
        "having[0] de 'lida_por_ninguem': compara o start do período com 'lte'",
        engine=True,
    ),
    Mutation(
        "gt-start-e-end-na-mesma-coluna",
        "`gt` contra o start e uma ponta end do mesmo parâmetro na mesma coluna erram nas duas leituras de coluna",
        gt_start_and_end_on_one_column,
        "lê o start e o end do parâmetro 'mes' na mesma coluna",
        engine=True,
    ),
    Mutation(
        "gt-start-e-end-na-mesma-coluna-num-allof",
        "os membros de um allOf valem juntos: a mesma coluna com gt start e end, dentro de um allOf, também erra",
        lambda b: an_unread_query(b, filters=[{"allOf": [
            {"field": "data_mov", "operator": "gt", "values": [{"parameter": "mes", "at": "start"}]},
            dict(MES_END)]}]),
        "em filters[0].allOf de 'lida_por_ninguem' lê o start e o end do parâmetro 'mes' na mesma coluna",
        engine=True,
    ),
    Mutation(
        "gt-start-e-end-na-mesma-coluna-no-having",
        "o having é uma lista em que todas valem: a mesma coluna com gt start e end também erra nele",
        lambda b: an_unread_query(b, aggregate=SALDO_AGGREGATE, having=[
            {"field": "saldo", "operator": "gt", "values": [{"parameter": "mes", "at": "start"}]},
            {"field": "saldo", "operator": "lt", "values": [{"parameter": "mes", "at": "end"}]}]),
        "em having de 'lida_por_ninguem' lê o start e o end do parâmetro 'mes' na mesma coluna",
        engine=True,
    ),
    Mutation(
        "gt-start-e-end-com-of-na-mesma-coluna",
        "o `of` do end não desfaz o par: gt start ao lado de lt {mes, at: end, of: year} na mesma coluna erra igual",
        lambda b: _saldo_gt_start_beside(b, {
            "field": "data_mov", "operator": "lt", "values": [{"parameter": "mes", "at": "end", "of": "year"}]}),
        "lê o start e o end do parâmetro 'mes' na mesma coluna",
        engine=True,
    ),
    Mutation(
        "medida-de-funcao-desconhecida",
        "uma função que o motor não conhece seria ignorada, e sairia uma soma com outro nome",
        lambda b: query(b[SPLIT]["binding"], "movimentos")["aggregate"]["measures"][1].update({"fn": "avg"}),
        "a medida 'tipo' tem fn 'avg'",
        engine=False,
        catalog_only=CATALOG_ONLY_AT_GENERATION,
    ),
    Mutation(
        "contagem-distinta-dobrada-de-novo",
        "uma contagem distinta não se refaz das partes: um valor visto em duas contaria duas vezes",
        lambda b: (
            query(b[SPLIT]["binding"], "movimentos").update(
                {"narrowBy": {"column": "conta", "query": "contas", "as": "numero"}}),
            query(b[SPLIT]["binding"], "movimentos")["aggregate"]["measures"].append(
                {"as": "contas_distintas", "fn": "countDistinct", "of": "conta"}),
        ),
        "se divide por 'conta', que os grupos dela não trazem, então as partes são dobradas de novo",
        engine=True,
    ),
    Mutation(
        "contagem-distinta-dobrada-sem-groupby",
        "um total sem grupos também dobra de novo a leitura estreitada, e o motor a recusa do mesmo jeito",
        lambda b: b[SPLIT]["binding"]["queries"].append(
            {"name": "contas_no_total", "dataSource": "fonte_x", "table": "movimento",
             "narrowBy": {"column": "documento", "query": "contas", "as": "documento"},
             "aggregate": {"measures": [{"as": "contas_distintas", "fn": "countDistinct", "of": "conta"}]}}),
        "se divide por 'documento', que os grupos dela não trazem, então as partes são dobradas de novo",
        engine=True,
    ),
    Mutation(
        "contagem-sem-coluna",
        "uma contagem sem of não diz sobre que coluna contar",
        lambda b: query(b[PLANO]["binding"], "saldos_por_rubrica")["aggregate"]["measures"].append(
            {"as": "linhas", "fn": "count"}),
        "tem of None",
        engine=True,
    ),
    Mutation(
        "medida-com-chave-desconhecida",
        "o motor recusa a chave que não conhece numa medida",
        lambda b: query(b[SPLIT]["binding"], "movimentos")["aggregate"]["measures"][0].update({"round": 2}),
        "a medida #1 declara ['round']",
        engine=True,
    ),
    Mutation(
        "medida-repetida",
        "a segunda medida de mesmo nome substituiria a primeira",
        lambda b: query(b[SPLIT]["binding"], "movimentos")["aggregate"]["measures"][1].update({"as": "creditos"}),
        "calcula a medida 'creditos' duas vezes",
        engine=False,
        catalog_only=CATALOG_ONLY_AT_GENERATION,
    ),
    Mutation(
        "derivada-que-o-motor-nao-executa",
        "o motor guarda e não executa outro apply; um binding de referência gera",
        lambda b: query(b[SPLIT]["binding"], "movimentos")["derive"][0].update({"apply": "date"}),
        "a derivada 'mes' aplica 'date'",
        engine=True,
    ),
    Mutation(
        "derivada-com-chave-desconhecida",
        "o motor recusa a chave que não conhece numa derivada",
        lambda b: query(b[SPLIT]["binding"], "movimentos")["derive"][0].update({"format": "AAAA-MM"}),
        "a derivada #1 declara ['format']",
        engine=True,
    ),
    Mutation(
        "derivada-por-linha-em-leitura-de-tabela",
        "o motor só executa o fim do dia útil anterior numa composição: numa leitura de tabela ele o nomeia não suportado",
        lambda b: query(row_calendar(b)[SPLIT]["binding"], "movimentos")["derive"].append(
            {"as": "corte", "from": "data_mov", "apply": "previousBusinessDayEnd"}),
        "aplica 'previousBusinessDayEnd' numa leitura de tabela",
    ),
    Mutation(
        "derivada-por-linha-sem-calendario",
        "sem calendário no contrato não há dia útil a cortar: o motor recusa o binding na carga",
        lambda b: row_calendar(b)[SPLIT]["contract"]["metadata"]["sourceOfTruth"].pop("calendar"),
        "o contrato não publica calendário",
    ),
    Mutation(
        "derivada-civil-date-nao-booleano",
        "civilDate é verdadeiro ou falso",
        lambda b: row_query(row_calendar(b))["derive"][0].update({"civilDate": "sim"}),
        "tem civilDate 'sim'; é true ou false",
    ),
    Mutation(
        "derivada-civil-date-em-leitura-de-tabela",
        "civilDate numa derivada só vale numa composição",
        lambda b: query(row_calendar(b)[SPLIT]["binding"], "movimentos")["derive"][0].update({"civilDate": True}),
        "marca civilDate numa leitura de tabela",
    ),
    Mutation(
        "coluna-da-linha-em-leitura-de-tabela",
        "uma leitura de tabela filtra antes de juntar e derivar: a outra coluna ainda não existe",
        lambda b: query(row_calendar(b)[SPLIT]["binding"], "contas")["filters"].append(
            {"field": "saldo", "operator": "lt", "values": [{"column": "numero"}]}),
        "numa leitura de tabela, que filtra antes de juntar e derivar",
    ),
    Mutation(
        "coluna-da-linha-com-operador-de-conjunto",
        "duas colunas se comparam com eq, gt, gte, lt, lte ou nin",
        lambda b: row_query(row_calendar(b))["filters"][0].update({"operator": "in"}),
        "compara com 'in' com uma coluna da linha",
    ),
    Mutation(
        "coluna-da-linha-ao-lado-de-um-literal",
        "uma condição lê uma coluna da linha, e só ela",
        lambda b: row_query(row_calendar(b))["filters"][0]["values"].append("X"),
        "uma condição lê uma coluna da linha, e só ela",
    ),
    Mutation(
        "coluna-da-linha-com-chave-a-mais",
        "o valor lido de outra coluna é só column",
        lambda b: row_query(row_calendar(b))["filters"][0]["values"][0].update({"at": "end"}),
        "um valor lido de outra coluna é só column",
    ),
    Mutation(
        "coluna-da-linha-em-combinador",
        "a comparação de duas colunas é uma condição própria, nunca dentro de anyOf ou allOf",
        lambda b: row_query(row_calendar(b)).update(
            {"filters": [{"anyOf": [{"field": "saldo", "operator": "lt", "values": [{"column": "corte"}]}]}]}),
        "dentro de anyOf ou allOf",
    ),
    Mutation(
        "coluna-da-linha-de-familias-diferentes",
        "um mês e um instante não se comparam",
        lambda b: row_query(row_calendar(b)).update(
            {"derive": [{"as": "corte", "from": "encerrada_em", "apply": "previousBusinessDayEnd"},
                        {"as": "mes", "from": "encerrada_em", "apply": "month"}],
             "filters": [{"field": "mes", "operator": "lt", "values": [{"column": "corte"}]}]}),
        "uma é texto e a outra instante",
    ),
    Mutation(
        "exclusao-por-consulta-cortada",
        "um nin pelos valores de uma consulta que a partição lê aos pedaços deixaria fora, em cada partição, só os dela",
        lambda b: query(b[SPLIT]["binding"], "movimentos")["filters"].append(
            {"field": "documento", "operator": "nin", "values": [{"query": "contas", "column": "documento"}]}),
        "deixa fora de 'documento' os valores da consulta 'contas'",
    ),
    Mutation(
        "exclusao-por-consulta-calculada-de-uma-cortada",
        "uma consulta calculada sobre uma cortada entrega, em cada partição, só os valores da sua",
        lambda b: (b[SPLIT]["binding"]["queries"].append(
            {"name": "derivada_das_contas", "from": "contas", "filters": [
                {"field": "saldo", "operator": "notNull"}]}),
            query(b[SPLIT]["binding"], "movimentos")["filters"].append(
                {"field": "documento", "operator": "nin",
                 "values": [{"query": "derivada_das_contas", "column": "documento"}]})),
        "deixa fora de 'documento' os valores da consulta 'derivada_das_contas'",
    ),
    Mutation(
        "exclusao-por-consulta-lida-dentro-de-anyof",
        "o motor lê os valores de uma consulta também dentro de anyOf: uma composição que os lê assim é cortada como a que os lê solta",
        lambda b: (b[SPLIT]["binding"]["queries"].append(
            {"name": "lida_por_anyof", "from": "saldo_anterior", "filters": [
                {"anyOf": [{"field": "documento", "operator": "in",
                            "values": [{"query": "contas", "column": "documento"}]}]}]}),
            query(b[SPLIT]["binding"], "movimentos")["filters"].append(
                {"field": "documento", "operator": "nin",
                 "values": [{"query": "lida_por_anyof", "column": "documento"}]})),
        "deixa fora de 'documento' os valores da consulta 'lida_por_anyof'",
    ),
    Mutation(
        "derivada-de-um-mes-derivado",
        "um mês guarda 'AAAA-MM', de que nenhum mês se lê: o motor recusa a derivada, e a geração com linhas seria recusada",
        lambda b: query(b[SPLIT]["binding"], "movimentos")["derive"].append(
            {"as": "mes2", "from": "mes", "apply": "month"}),
        "deriva de 'mes', que já é um mês derivado",
        engine=True,
    ),
    Mutation(
        "derivada-de-um-mes-derivado-na-cadeia",
        "o mês derivado de uma consulta de que esta compõe também não é um instante",
        lambda b: (b[SPLIT]["binding"]["queries"].append(
            {"name": "mes_de_mes", "from": "movimentos",
             "derive": [{"as": "mes3", "from": "mes", "apply": "month"}]})),
        "deriva de 'mes', que já é um mês derivado",
        engine=True,
    ),
    Mutation(
        "derivada-duas-vezes",
        "um nome, um valor: a segunda derivada substituiria a primeira",
        lambda b: query(b[SPLIT]["binding"], "movimentos")["derive"].append(
            {"as": "mes", "from": "data_mov", "apply": "month"}),
        "é derivada duas vezes",
        engine=True,
    ),
    Mutation(
        "derivada-com-nome-de-coluna-de-junte",
        "a derivada que se chama como uma coluna que o junte de tabela traz teria dois valores",
        lambda b: query(b[SPLIT]["binding"], "movimentos").update(
            {"join": [{"table": "aliases", "match": {"holder_id": "documento"}, "columns": {"mes": "alias"}}]}),
        "é também uma coluna que o junte de 'aliases' traz",
        engine=True,
    ),
    Mutation(
        "derivada-nao-lista",
        "derive é a lista das colunas calculadas",
        lambda b: query(b[SPLIT]["binding"], "movimentos").update({"derive": {"as": "mes"}}),
        "derive é {'as': 'mes'}",
        engine=True,
    ),
    Mutation(
        "corrido-em-leitura-de-tabela",
        "o motor carrega totais corridos em memória, só numa composição",
        lambda b: query(b[SPLIT]["binding"], "movimentos")["aggregate"].update(
            {"running": [{"as": "acumulado", "of": "creditos", "along": "mes",
                          "span": {"parameter": "mes", "of": "semester"}}]}),
        "carrega um total corrido sobre uma consulta lida de tabela",
        engine=True,
    ),
    Mutation(
        "corrido-com-nome-repetido",
        "o total corrido com o nome de uma medida a substituiria em silêncio",
        lambda b: query(b[SPLIT]["binding"], "creditos_mes")["aggregate"]["running"][0].update({"as": "creditos"}),
        "é um nome que a agregação já dá",
        engine=True,
    ),
    Mutation(
        "corrido-sobre-medida-que-nao-e-soma",
        "só uma soma se carrega mês a mês",
        lambda b: query(b[SPLIT]["binding"], "creditos_mes")["aggregate"]["running"][0].update({"of": "tipo"}),
        "carrega 'tipo', que não é uma medida 'sum' desta agregação",
        engine=True,
    ),
    Mutation(
        "corrido-ao-longo-de-outra-coluna",
        "o total corrido anda ao longo da última coluna do groupBy, a do mês",
        lambda b: query(b[SPLIT]["binding"], "creditos_mes")["aggregate"]["running"][0].update(
            {"along": "documento"}),
        "é carregado ao longo de 'documento'",
        engine=True,
    ),
    Mutation(
        "corrido-de-parametro-inexistente",
        "o período fecha no mês de um parâmetro que o contrato declara",
        lambda b: query(b[SPLIT]["binding"], "creditos_mes")["aggregate"]["running"][0]["span"].update(
            {"parameter": "competencia"}),
        "percorre o período do parâmetro 'competencia', que o contrato não declara",
        engine=True,
    ),
    Mutation(
        "corrido-de-parametro-que-nao-e-mes",
        "só um month ou um date nomeia o mês em que o período fecha",
        lambda b: query(b[SPLIT]["binding"], "creditos_mes")["aggregate"]["running"][0]["span"].update(
            {"parameter": "tipoRemessa"}),
        "percorre o período do parâmetro 'tipoRemessa', do tipo 'string'",
        engine=True,
    ),
    Mutation(
        "corrido-de-periodo-mensal",
        "um total corrido anda desde o início de um semestre ou de um ano",
        lambda b: query(b[SPLIT]["binding"], "creditos_mes")["aggregate"]["running"][0]["span"].update(
            {"of": "month"}),
        "abre o período com 'month'",
        engine=True,
    ),
    Mutation(
        "corrido-de-periodo-trimestral",
        "um total corrido anda desde o início de um semestre ou de um ano, não de um trimestre",
        lambda b: query(b[SPLIT]["binding"], "creditos_mes")["aggregate"]["running"][0]["span"].update(
            {"of": "quarter"}),
        "abre o período com 'quarter'",
        engine=True,
    ),
    Mutation(
        "corrido-sobre-contagem",
        "um total corrido soma uma medida sum; sobre uma contagem ele não diria o que o motor soma",
        lambda b: (
            query(b[SPLIT]["binding"], "creditos_mes")["aggregate"]["measures"].append(
                {"as": "n", "fn": "count", "of": "creditos"}),
            query(b[SPLIT]["binding"], "creditos_mes")["aggregate"]["running"][0].update({"of": "n"}),
        ),
        "que não é uma medida 'sum' desta agregação",
        engine=True,
    ),
    Mutation(
        "corrido-sem-periodo",
        "sem span os meses ao longo dos quais o total anda não são conhecidos",
        lambda b: query(b[SPLIT]["binding"], "creditos_mes")["aggregate"]["running"][0].pop("span"),
        "não nomeia span",
        engine=True,
    ),
    Mutation(
        "corrido-com-chave-desconhecida",
        "o motor recusa a chave que não conhece num total corrido",
        lambda b: query(b[SPLIT]["binding"], "creditos_mes")["aggregate"]["running"][0].update({"reset": "year"}),
        "declara ['reset'], que o motor não conhece; um total corrido é",
        engine=True,
    ),
    Mutation(
        "corridos-de-periodos-diferentes",
        "os totais corridos de uma agregação preenchem um período só",
        lambda b: query(b[SPLIT]["binding"], "creditos_mes")["aggregate"]["running"].append(
            {"as": "noAno", "of": "creditos", "along": "mes", "span": {"parameter": "mes", "of": "year"}}),
        "percorre outro período que o de 'acumulado'",
        engine=True,
    ),
    Mutation(
        "abertura-de-consulta-inexistente",
        "a abertura lê as linhas de uma consulta que o binding declara",
        lambda b: query(b[SPLIT]["binding"], "creditos_mes")["aggregate"]["running"][0]["opening"].update(
            {"query": "fantasma"}),
        "aponta para a consulta 'fantasma', que o binding não declara",
        engine=True,
    ),
    Mutation(
        "abertura-da-propria-consulta",
        "a abertura vem das linhas de outra consulta",
        lambda b: query(b[SPLIT]["binding"], "creditos_mes")["aggregate"]["running"][0]["opening"].update(
            {"query": "creditos_mes"}),
        "abre o total corrido da própria consulta",
        engine=True,
    ),
    Mutation(
        "abertura-que-pareia-o-mes",
        "a abertura pareia só as colunas de partição, nunca a do mês",
        lambda b: query(b[SPLIT]["binding"], "creditos_mes")["aggregate"]["running"][0]["opening"].update(
            {"match": {"mes": "documento"}}),
        "pareia 'mes', que não é coluna de partição desta agregação",
        engine=True,
    ),
    Mutation(
        "abertura-sem-parear-a-particao",
        "uma linha de abertura que não nomeia a partição inteira não diz de quem é",
        lambda b: query(b[SPLIT]["binding"], "creditos_mes")["aggregate"].update(
            {"groupBy": ["documento", "tipo", "mes"]}),
        "não pareia a coluna de partição 'tipo'",
        engine=True,
    ),
    Mutation(
        "abertura-de-coluna-que-a-consulta-nao-entrega",
        "a abertura lê uma coluna que a consulta de abertura entrega",
        lambda b: query(b[SPLIT]["binding"], "creditos_mes")["aggregate"]["running"][0]["opening"].update(
            {"column": "fantasma"}),
        "lê 'fantasma' da consulta 'saldo_anterior'",
        engine=True,
    ),
    Mutation(
        "abertura-de-consulta-sem-forma-conhecida",
        "o que uma leitura que nem seleciona nem agrupa entrega não é conhecido",
        lambda b: (b[SPLIT]["binding"]["queries"].append(
                       {"name": "crua", "dataSource": "fonte_x", "table": "movimento"}),
                   query(b[SPLIT]["binding"], "creditos_mes")["aggregate"]["running"][0]["opening"].update(
                       {"query": "crua"})),
        "lê 'crua', que nem seleciona nem agrupa",
        engine=True,
    ),
    Mutation(
        "particao-em-documento-nao-dividido",
        "só o conjunto dividido de um documento dividido é lido um grupo de chaves por vez",
        lambda b: b[PLANO]["binding"]["datasets"]["saldos"].update({"partition": {"column": "rota"}}),
        "está num conjunto de um documento entregue uma vez por período",
        engine=True,
    ),
    Mutation(
        "particao-fora-do-conjunto-dividido",
        "um conjunto que não é o dividido não é cortado em partições",
        lambda b: b[SPLIT]["binding"]["datasets"]["limite"].update({"partition": {"column": "documento"}}),
        "está num conjunto que não é o conjunto dividido do contrato",
        engine=True,
    ),
    Mutation(
        "particao-com-chave-desconhecida",
        "o motor recusa a chave que não conhece numa partição",
        lambda b: b[SPLIT]["binding"]["datasets"]["pessoa"]["partition"].update({"size": 10}),
        "pessoa.partition declara ['size']",
        engine=True,
    ),
    Mutation(
        "particao-sem-coluna",
        "a partição nomeia a coluna cujos valores cada partição lista",
        lambda b: b[SPLIT]["binding"]["datasets"]["pessoa"].update({"partition": {}}),
        "pessoa.partition.column é None",
        engine=True,
    ),
    Mutation(
        "particao-de-fonte-sem-consulta",
        "uma partição lista valores de uma coluna que uma consulta lê",
        lambda b: b[SPLIT]["binding"]["datasets"]["pessoa"].pop("from"),
        "pessoa.partition está num conjunto dividido mapeado sem consulta",
        engine=True,
    ),
    Mutation(
        "particao-de-consulta-lida-por-duas-fontes",
        "uma consulta lida por duas fontes seria lida duas vezes numa partição",
        lambda b: b[SPLIT]["binding"]["datasets"]["pessoa"].update({"also": [
            {"from": {"query": "pessoas"}, "partition": {"column": "documento"},
             "fields": {"tipo": {"from": "query", "column": "tipo"},
                        "documento": {"from": "query", "column": "documento"}}}]}),
        "outra fonte do conjunto dividido já lê",
        engine=True,
    ),
    Mutation(
        "fonte-sem-particao-ao-lado-de-uma-com",
        "uma fonte lida inteira se repetiria em toda partição",
        lambda b: (b[SPLIT]["binding"]["queries"].append(
                       {"name": "pessoas_legado", "dataSource": "fonte_y", "table": "cliente"}),
                   b[SPLIT]["binding"]["datasets"]["pessoa"].update({"also": [
                       {"from": {"query": "pessoas_legado"},
                        "fields": {"tipo": {"from": "query", "column": "tipo"},
                                   "documento": {"from": "query", "column": "documento"}}}]})),
        "pessoa.also[1] lê o conjunto dividido sem partition",
        engine=True,
    ),
    Mutation(
        "particao-de-composicao",
        "uma partição estreita a leitura de uma tabela, e uma composição não lê nenhuma",
        lambda b: (b[SPLIT]["binding"]["queries"].append({"name": "pessoas_c", "from": "pessoas"}),
                   b[SPLIT]["binding"]["datasets"]["pessoa"].update({"from": {"query": "pessoas_c"}})),
        "compõe sobre 'pessoas'; uma partição estreita a leitura de uma tabela",
        engine=True,
    ),
    Mutation(
        "particao-de-fonte-que-junta-consulta",
        "a passada de chaves lê a fonte sozinha, antes de qualquer junte de consulta",
        lambda b: query(b[SPLIT]["binding"], "pessoas").update(
            {"join": [{"query": "saldo_anterior", "match": {"documento": "documento"}}]}),
        "junta a consulta 'saldo_anterior'",
        engine=True,
    ),
    Mutation(
        "particao-por-coluna-derivada",
        "uma coluna derivada não é da tabela, e o `in` empurrado a ela não casa nada",
        lambda b: (query(b[SPLIT]["binding"], "pessoas").update(
                       {"derive": [{"as": "mesAbertura", "from": "aberta_em", "apply": "month"}]}),
                   b[SPLIT]["binding"]["datasets"]["pessoa"]["partition"].update({"column": "mesAbertura"})),
        "pessoa.partition.column nomeia 'mesAbertura', que a consulta 'pessoas' deriva",
        engine=True,
    ),
    Mutation(
        "particao-por-coluna-nao-selecionada",
        "a passada de chaves lê o que a consulta entrega",
        lambda b: b[SPLIT]["binding"]["datasets"]["pessoa"]["partition"].update({"column": "aberta_em"}),
        "pessoa.partition.column nomeia 'aberta_em', que a consulta 'pessoas' não seleciona",
        engine=True,
    ),
    Mutation(
        "grao-do-dividido-de-constante",
        "um valor de grão que a passada de chaves não lê poria uma entrega em duas partições",
        lambda b: b[SPLIT]["binding"]["datasets"]["pessoa"]["fields"].update(
            {"tipo": {"from": "constant", "value": "1"}}),
        "pessoa.fields.tipo é campo do grão do conjunto dividido e não é lido de uma coluna",
        engine=True,
    ),
    Mutation(
        "grao-do-dividido-nao-selecionado",
        "a passada de chaves lê só o que a consulta da fonte entrega",
        lambda b: b[SPLIT]["binding"]["datasets"]["pessoa"]["fields"].update(
            {"tipo": {"from": "query", "column": "categoria"}}),
        "pessoa.fields.tipo é campo do grão do conjunto dividido lido de 'categoria', que a consulta 'pessoas' não seleciona",
        engine=True,
    ),
    Mutation(
        "estreitamento-sem-particao",
        "um binding que lê tudo de uma vez não tem partição para estreitar",
        lambda b: b[SPLIT]["binding"]["datasets"]["pessoa"].pop("partition"),
        "está num binding cujo conjunto dividido não declara partition",
        engine=True,
    ),
    Mutation(
        "estreitamento-de-composicao",
        "uma composição lê as linhas da base, já estreitadas",
        lambda b: query(b[SPLIT]["binding"], "creditos_mes").update(
            {"narrowBy": {"column": "documento", "query": "contas", "as": "documento"}}),
        "está numa consulta que compõe sobre 'movimentos'",
        engine=True,
    ),
    Mutation(
        "estreitamento-de-fonte-do-dividido",
        "a leitura de uma fonte do conjunto dividido já é cortada pela partição",
        lambda b: query(b[SPLIT]["binding"], "pessoas").update(
            {"narrowBy": {"column": "documento", "query": "saldo_anterior", "as": "documento"}}),
        "está numa consulta que é fonte do conjunto dividido particionado",
        engine=True,
    ),
    Mutation(
        "estreitamento-por-consulta-inexistente",
        "o estreitamento lê as linhas de uma consulta que o binding declara",
        lambda b: query(b[SPLIT]["binding"], "contas")["narrowBy"].update({"query": "fantasma"}),
        "narrowBy.query aponta para a consulta 'fantasma'",
        engine=True,
    ),
    Mutation(
        "estreitamento-pela-propria-consulta",
        "uma leitura é estreitada pelas linhas de outra",
        lambda b: query(b[SPLIT]["binding"], "contas")["narrowBy"].update({"query": "contas"}),
        "estreita a consulta pelas próprias linhas",
        engine=True,
    ),
    Mutation(
        "estreitamento-em-anel",
        "num anel de estreitamentos nenhuma consulta é lida primeiro",
        lambda b: query(b[SPLIT]["binding"], "contas")["narrowBy"].update({"query": "movimentos"}),
        "depende de si mesma pelas consultas sobre que compõe, que junta e por que é estreitada",
        engine=True,
    ),
    Mutation(
        "estreitamento-por-coluna-medida",
        "uma medida não é coluna da tabela",
        lambda b: query(b[SPLIT]["binding"], "movimentos")["narrowBy"].update({"column": "creditos"}),
        "narrowBy.column nomeia 'creditos', que a consulta 'movimentos' produz como medida",
        engine=True,
    ),
    Mutation(
        "estreitamento-por-coluna-que-a-outra-nao-produz",
        "o estreitamento lê uma coluna que a consulta nomeada produz",
        lambda b: query(b[SPLIT]["binding"], "contas")["narrowBy"].update({"as": "fantasma"}),
        "narrowBy.as nomeia 'fantasma', que a consulta 'pessoas' não produz",
        engine=True,
    ),
    Mutation(
        "estreitamento-com-chave-desconhecida",
        "o motor recusa a chave que não conhece num estreitamento",
        lambda b: query(b[SPLIT]["binding"], "contas")["narrowBy"].update({"chunk": 100}),
        "narrowBy declara ['chunk']",
        engine=True,
    ),
    Mutation(
        "estreitamento-incompleto",
        "um estreitamento sem column, query e as não diz nada que uma leitura execute",
        lambda b: query(b[SPLIT]["binding"], "contas")["narrowBy"].pop("as"),
        "não nomeia column, query e as em texto",
        engine=True,
    ),
    Mutation(
        "filtro-pelos-valores-de-leitura-cortada",
        "cada partição entregaria só os seus valores ao filtro",
        lambda b: query(b[SPLIT]["binding"], "saldo_anterior")["filters"].append(
            {"field": "documento", "operator": "in", "values": [{"query": "pessoas", "column": "documento"}]}),
        "filtra 'documento' pelos valores da consulta 'pessoas', que uma geração particionada lê uma partição",
        engine=True,
    ),
    Mutation(
        "leitura-cortada-fora-da-familia-dividida",
        "um singleton é lido para a geração inteira e perderia as outras partições",
        lambda b: (b[SPLIT]["contract"]["datasets"].append(
                       {"name": "cabecalho", "description": "Cabeçalho.", "grain": "singleton",
                        "fields": [{"name": "primeira", "type": "string", "required": False,
                                    "description": "Primeira conta."}]}),
                   b[SPLIT]["binding"]["datasets"].update(
                       {"cabecalho": {"from": {"query": "contas"},
                                      "fields": {"primeira": {"from": "query", "column": "numero"}}}})),
        "consulta 'contas'.narrowBy está numa consulta que o conjunto 'cabecalho' lê",
        engine=True,
    ),

    # ------------------------------- o evento que a resposta nomeia (filing.eventId)
    Mutation(
        "evento-nao-mapeamento",
        "eventId é um mapeamento de field e prefix",
        lambda b: b[SPLIT]["contract"]["filing"].update({"eventId": "pessoa.eventId"}),
        "filing.eventId é 'pessoa.eventId'; eventId é um mapeamento de field e prefix",
        engine=True,
    ),
    Mutation(
        "evento-chave-desconhecida",
        "o motor recusa chave que não conhece no bloco",
        lambda b: b[SPLIT]["contract"]["filing"]["eventId"].update({"kind": "x"}),
        "filing.eventId declara 'kind', que o motor não conhece",
        engine=True,
    ),
    Mutation(
        "evento-sem-campo",
        "sem field não há campo gerado para a resposta casar",
        lambda b: b[SPLIT]["contract"]["filing"]["eventId"].pop("field"),
        "filing.eventId.field é None",
        engine=True,
    ),
    Mutation(
        "evento-sem-ponto",
        "o campo é nomeado por conjunto e campo, unidos por um ponto",
        lambda b: b[SPLIT]["contract"]["filing"]["eventId"].update({"field": "pessoaeventId"}),
        "filing.eventId.field é 'pessoaeventId', que não é <conjunto>.<campo>",
        engine=True,
    ),
    Mutation(
        "evento-lado-vazio",
        "um lado vazio não nomeia conjunto",
        lambda b: b[SPLIT]["contract"]["filing"]["eventId"].update({"field": ".eventId"}),
        "filing.eventId.field é '.eventId', que não é <conjunto>.<campo>",
        engine=True,
    ),
    Mutation(
        "evento-dois-pontos",
        "um nome de campo não tem ponto",
        lambda b: b[SPLIT]["contract"]["filing"]["eventId"].update({"field": "pessoa.eventId.x"}),
        "filing.eventId.field é 'pessoa.eventId.x', que não é <conjunto>.<campo>",
        engine=True,
    ),
    Mutation(
        "evento-conjunto-inexistente",
        "um conjunto que o contrato não declara não tem campo gerado",
        lambda b: b[SPLIT]["contract"]["filing"]["eventId"].update({"field": "fantasma.eventId"}),
        "filing.eventId.field nomeia 'fantasma.eventId', e 'fantasma' não é conjunto deste contrato",
        engine=True,
    ),
    Mutation(
        "evento-campo-inexistente",
        "um campo que o conjunto não declara não é gerado",
        lambda b: b[SPLIT]["contract"]["filing"]["eventId"].update({"field": "pessoa.fantasma"}),
        "o conjunto 'pessoa' não declara o campo 'fantasma'",
        engine=True,
    ),
    Mutation(
        "evento-campo-nao-gerado",
        "a resposta nomeia o evento pelo valor que o motor gerou; um campo do cliente nunca casaria",
        lambda b: b[SPLIT]["contract"]["filing"]["eventId"].update({"field": "pessoa.nome"}),
        "filing.eventId.field nomeia 'pessoa.nome', que o motor não gera",
        engine=True,
    ),
    Mutation(
        "evento-prefixo-longo",
        "o prefixo são poucos caracteres antes do valor, não um valor",
        lambda b: b[SPLIT]["contract"]["filing"]["eventId"].update({"prefix": "A" * 17}),
        "filing.eventId.prefix tem 17 caracteres",
        engine=True,
    ),
    Mutation(
        "evento-prefixo-com-espaco",
        "a resposta grafa prefixo e valor juntos; um espaço nunca casaria",
        lambda b: b[SPLIT]["contract"]["filing"]["eventId"].update({"prefix": "I D"}),
        "ASCII imprimível sem espaço",
        engine=True,
    ),
    Mutation(
        "digito-verificador-desconhecido",
        "um checkDigit que o motor não conhece não verifica nada",
        lambda b: field(b[PLANO]["contract"], "institution", "cnpj").update({"checkDigit": "cpf"}),
        "o motor conhece",
    ),
    Mutation(
        "instituicao-identificador-desconhecido",
        "um identificador de instituição que o motor não confere não confere nada",
        lambda b: field(b[PLANO]["contract"], "institution", "cnpj").update({"identifiesInstitution": "cnpj"}),
        "o campo identifica a instituição (`true`)",
    ),
    Mutation(
        "instituicao-marcada-no-derivado",
        "o derivado não é lido da origem; a identidade é conferida no campo de onde ele é cortado",
        lambda b: field(b[PLANO]["contract"], "institution", "cnpj8").update({"identifiesInstitution": True}),
        "num derivado",
    ),
    Mutation(
        "regra-sem-id",
        "regra sem id não pode ser citada nem pela mensagem que ela mesma produz",
        lambda b: rule(b[PLANO]["contract"], "sem-duplicata").pop("id"),
        "regra sem id",
    ),
    Mutation(
        "regra-em-texto-livre",
        "uma regra em texto livre é lida em revisão como se protegesse algo e o motor não a executa",
        lambda b: rule(b[PLANO]["contract"], "sem-duplicata").update({"assert": "unique(codigo)"}),
        "texto livre (`assert`)",
    ),
    Mutation(
        "regra-sem-transformacao-nem-conferencia",
        "uma regra que não transforma nem confere não faz nada",
        lambda b: rule(b[PLANO]["contract"], "sem-duplicata").pop("check"),
        "exatamente um de transform ou check",
    ),
    Mutation(
        "regra-com-transformacao-e-conferencia",
        "uma regra faz uma coisa",
        lambda b: rule(b[PLANO]["contract"], "sem-duplicata").update(
            {"transform": {"negateWhen": {"field": "valor", "table": "natureza", "key": "codigo", "equals": "debit"}}}),
        "exatamente um de transform ou check",
    ),
    Mutation(
        "regra-sem-severidade",
        "uma conferência sem severidade não diz se bloqueia a geração",
        lambda b: rule(b[PLANO]["contract"], "sem-duplicata").pop("severity"),
        "o motor executa error",
    ),
    Mutation(
        "conferencia-que-so-avisa",
        "warning e info numa conferência estão definidos e não implementados",
        lambda b: rule(b[PLANO]["contract"], "sem-duplicata").update({"severity": "warning"}),
        "o motor executa error",
    ),
    Mutation(
        "transformacao-com-severidade",
        "uma transformação não falha",
        lambda b: rule(b[PLANO]["contract"], "saldo-na-natureza").update({"severity": "error"}),
        "uma transformação não falha",
    ),
    Mutation(
        "regra-definida-nao-implementada",
        "um tipo que o motor ainda não executa é recusado, não carregado como promessa",
        lambda b: rule(b[PLANO]["contract"], "sem-duplicata").update({"check": {"equalsSumOf": {"field": "valor"}}}),
        "definido e ainda não implementado",
    ),
    Mutation(
        "regra-tipo-desconhecido",
        "um tipo fora do vocabulário não é executado por ninguém",
        lambda b: rule(b[PLANO]["contract"], "sem-duplicata").update({"check": {"distinct": ["codigo"]}}),
        "é 'distinct'",
    ),
    Mutation(
        "regra-aponta-campo-inexistente",
        "regra sobre campo fantasma nunca dispara",
        lambda b: rule(b[PLANO]["contract"], "sem-duplicata").update({"check": {"unique": ["naoDeclarado"]}}),
        "campo 'naoDeclarado', que 'saldos' não declara",
    ),
    Mutation(
        "regra-tabela-nao-publicada",
        "uma regra que consulta tabela que o contrato não publica não responde nada",
        lambda b: rule(b[PLANO]["contract"], "natureza-registrada")["check"]["equalsLookup"].update({"table": "outra"}),
        "a tabela 'outra', que o contrato não publica",
    ),
    Mutation(
        "regra-aplica-a-conjunto-inexistente",
        "o alvo de uma regra é um conjunto do contrato",
        lambda b: rule(b[PLANO]["contract"], "sem-duplicata").update({"appliesTo": "fantasma"}),
        "que não é um conjunto do contrato",
    ),
    Mutation(
        "regra-where-sem-comparacao",
        "um where que não compara com nada não restringe linha nenhuma",
        lambda b: rule(b[JANELAS]["contract"], "estoque-sem-grupo-cinco")["where"].pop("equals"),
        "exatamente um de equals, in ou notIn",
    ),
    Mutation(
        "regra-existsin-de-outro-conjunto",
        "existsIn lê as linhas que o PRÓPRIO conjunto publica",
        lambda b: rule(b[FECHADO]["contract"], "conta-do-conjunto")["check"]["existsIn"].update({"rowSet": "outro.yaml"}),
        "e o conjunto publica",
    ),

    # ------------------ texto onde YAML pode entregar lista ou mapa
    # Achadas pelo CodeRabbit no PR e confirmadas uma a uma: TODAS faziam a
    # ferramenta ESTOURAR em vez de reprovar. `["a"] in {"string"}` levanta
    # unhashable type, e uma lista usada como chave de dicionário faz o mesmo — não
    # é um erro que Python reporte educadamente. Ferramenta que estoura com entrada
    # malformada não reprova nada, que é a lição que esta suíte já carrega em três
    # lugares.
    Mutation(
        "nome-de-conjunto-e-lista",
        "nome que é lista vira chave de dicionário e estoura antes de qualquer conferência",
        lambda b: dataset(b[PLANO]["contract"], "saldos").update({"name": ["saldos", "outro"]}),
        "o name de um conjunto",
    ),
    Mutation(
        "nome-de-campo-e-mapa",
        "idem para campo, um passo adiante no mesmo leitor",
        lambda b: field(b[PLANO]["contract"], "saldos", "codigo").update({"name": {"a": 1}}),
        "o name de um campo",
    ),
    Mutation(
        "tipo-de-campo-e-lista",
        "membership de lista em conjunto levanta unhashable, não reprova",
        lambda b: field(b[PLANO]["contract"], "saldos", "codigo").update({"type": ["string"]}),
        "o tipo de um campo é uma palavra",
    ),
    Mutation(
        "normalize-e-lista",
        "idem para normalize, o caminho gêmeo do tipo",
        lambda b: field(b[PLANO]["contract"], "saldos", "codigo").update({"normalize": ["digits"]}),
        "uma normalização é uma palavra",
    ),
    Mutation(
        "nome-de-parametro-e-lista",
        "o último leitor que ainda tomava nome na fé, e só a prova o encontrou",
        lambda b: parameter(b[PLANO]["contract"], "dataBase").update({"name": ["dataBase"]}),
        "o name de um parâmetro",
    ),
    Mutation(
        "tipo-de-parametro-e-lista",
        "idem para o tipo do parâmetro",
        lambda b: parameter(b[PLANO]["contract"], "dataBase").update({"type": ["month"]}),
        "o tipo de um parâmetro é uma palavra",
    ),
    Mutation(
        "mes-permitido-e-lista",
        "item de allowedMonths que não é texto",
        lambda b: parameter(b[PLANO]["contract"], "dataBase").update({"allowedMonths": [["06"]]}),
        "um mês é de '01' a '12'",
    ),
    Mutation(
        "regra-e-escalar",
        "uma regra escrita como texto solto não tem .get, e o leitor não perguntava",
        lambda b: b[PLANO]["contract"]["rules"].append("uma regra escrita errado"),
        "uma regra é um mapeamento",
    ),
    Mutation(
        "applies-to-e-lista",
        "appliesTo que não é texto não tem .partition",
        lambda b: rule(b[PLANO]["contract"], "sem-duplicata").update({"appliesTo": ["saldos"]}),
        "que não é um conjunto do contrato",
    ),


    # -------------------- coleção nula, valor aninhado, e dois silêncios
    # Segunda rodada de revisão. As quatro primeiras são a mesma classe das de cima
    # chegando um nível mais fundo; as duas últimas não estouravam — PASSAVAM, que é
    # a forma pior.
    Mutation(
        "datasets-nulo",
        "`datasets:` sem nada embaixo é null, e `for ds in None` estoura",
        lambda b: b[PLANO]["contract"].update({"datasets": None}),
        "datasets está vazio",
    ),
    Mutation(
        "datasets-nao-e-lista",
        "o curador escreveu algo ali; ignorar seria conferir outro contrato",
        lambda b: b[PLANO]["contract"].update({"datasets": "saldos"}),
        "datasets é a lista dos conjuntos",
    ),
    Mutation(
        "fields-nulo",
        "idem um nível abaixo",
        lambda b: dataset(b[PLANO]["contract"], "saldos").update({"fields": None}),
        "não declara campo nenhum",
    ),
    Mutation(
        "parameters-nulo",
        "e no outro ramo da mesma árvore",
        lambda b: b[PLANO]["contract"].update({"parameters": None}),
        "que o contrato não declara em parameters",
    ),
    Mutation(
        "grao-com-item-que-nao-e-texto",
        "item de grain que é lista levanta unhashable na conferência de pertinência",
        lambda b: dataset(b[PLANO]["contract"], "saldos").update({"grain": [["codigo"]]}),
        "campo que o conjunto não declara",
    ),
    Mutation(
        "childof-nao-e-mapa",
        "childOf lido em quatro lugares, e os quatro tomavam .get na fé",
        lambda b: dataset(b[HIER]["contract"], "detalhes").update({"childOf": []}),
        "childOf é um mapeamento",
    ),
    Mutation(
        "childof-dataset-nao-e-texto",
        "e o nome do pai dentro dele",
        lambda b: dataset(b[HIER]["contract"], "detalhes").update({"childOf": {"dataset": ["resumos"]}}),
        "childOf nomeia o conjunto pai por texto",
    ),
    Mutation(
        "regra-sobre-parametro",
        "uma regra executada lê as linhas de um conjunto; parâmetros não são conjunto",
        lambda b: rule(b[PLANO]["contract"], "sem-duplicata").update(
            {"appliesTo": "parameters.fantasma"}),
        "que não é um conjunto do contrato",
    ),
    Mutation(
        "retrorreferencia-apos-barra-escapada",
        "três barras: as duas primeiras são uma barra literal, a terceira abre a retrorreferência",
        lambda b: field(b[PLANO]["contract"], "saldos", "codigo").update(
            {"pattern": r"^([0-9])\\\1$"}),
        "retrorreferência",
    ),


    # ------------------- coleção que existe e NÃO é lista, nos quatro lugares
    # A rodada anterior cobriu `null` e cobriu `datasets` não-lista, e deixou as
    # outras três de fora. Uma coleção nula e uma coleção que é outra coisa passam
    # por ramos DIFERENTES de sequence_at, e só um deles estava afirmado.
    #
    # `rules: null` não entra: rules é opcional, então declarar nenhuma é legítimo e
    # não há reprovação para afirmar.
    Mutation(
        "rules-nao-e-lista",
        "o curador escreveu algo em rules; ignorar seria conferir outro contrato",
        lambda b: b[PLANO]["contract"].update({"rules": "sem-duplicata"}),
        "rules é a lista das conferências",
    ),
    Mutation(
        "parameters-nao-e-lista",
        "idem para os parâmetros de geração",
        lambda b: b[PLANO]["contract"].update({"parameters": "dataBase"}),
        "parameters é a lista dos parâmetros",
    ),
    Mutation(
        "fields-nao-e-lista",
        "idem um nível abaixo, onde a porta é chamada por oito leitores",
        lambda b: dataset(b[PLANO]["contract"], "saldos").update({"fields": "codigo"}),
        "fields é a lista dos campos",
    ),




    # ---------------- chave escrita e vazia, que não é chave ausente
    # `childOf:` sem nada embaixo é `null` em YAML, e `.get()` devolve isso idêntico
    # a ausente. As duas vêm de pessoas diferentes: ausente é "este documento não tem
    # isso"; escrita e vazia é alguém que começou a declarar e parou. Nenhum contrato
    # curado usa null explícito para dizer "nenhum".
    #
    # Uma por construção opcional, porque foi tapando uma de cada vez que esta classe
    # voltou quatro vezes.
    Mutation(
        "child-of-escrito-vazio",
        "hierarquia declarada pela metade: a seção nunca é populada",
        lambda b: dataset(b[HIER]["contract"], "detalhes").update({"childOf": None}),
        "childOf foi escrita e está vazia",
    ),
    Mutation(
        "format-escrito-vazio",
        "formato declarado pela metade: o valor sai como veio",
        lambda b: field(b[PLANO]["contract"], "saldos", "valor").update({"format": None}),
        "format foi escrita e está vazia",
    ),
    Mutation(
        "grain-escrito-vazio",
        "grão declarado pela metade: nada confere uma linha por rubrica",
        lambda b: dataset(b[PLANO]["contract"], "saldos").update({"grain": None}),
        "grain foi escrita e está vazia",
    ),
    Mutation(
        "row-set-escrito-vazio",
        "conjunto fechado declarado pela metade",
        lambda b: dataset(b[FECHADO]["contract"], "linhas").update({"rowSet": None}),
        "rowSet foi escrita e está vazia",
    ),
    Mutation(
        "pattern-escrito-vazio",
        "forma do valor declarada pela metade",
        lambda b: field(b[PLANO]["contract"], "saldos", "codigo").update({"pattern": None}),
        "pattern foi escrita e está vazia",
    ),
    Mutation(
        "normalize-escrito-vazio",
        "normalização declarada pela metade: o valor sai sem normalizar",
        lambda b: field(b[PLANO]["contract"], "saldos", "codigo").update({"normalize": None}),
        "normalize foi escrita e está vazia",
    ),
    Mutation(
        "length-escrito-vazio",
        "largura declarada pela metade",
        lambda b: field(b[PLANO]["contract"], "institution", "cnpj8").update({"length": None}),
        "length foi escrita e está vazia",
    ),
    Mutation(
        "domain-escrito-vazio",
        "domínio declarado pela metade: qualquer valor passa",
        lambda b: parameter(b[PLANO]["contract"], "tipoRemessa").update({"domain": None}),
        "domain foi escrita e está vazia",
    ),
    Mutation(
        "allowed-months-escrito-vazio",
        "restrição de mês declarada pela metade: o documento vira gerável em qualquer mês",
        lambda b: parameter(b[PLANO]["contract"], "dataBase").update({"allowedMonths": None}),
        "allowedMonths foi escrita e está vazia",
    ),


    # ------------------------------------------------------ join de tabela
    Mutation(
        "join-de-tabela-sem-colunas",
        "um join de tabela que não nomeia colunas não traz nada que a consulta leia",
        lambda b: query(b[PLANO]["binding"], "saldos_por_rubrica").update(
            {"join": [{"table": "saldo", "match": {"rota": "id"}}]}),
        "não diz que colunas traz",
    ),
    Mutation(
        "join-de-consulta-com-colunas",
        "as colunas de uma consulta já são dela; declarar `columns` num join dela não diz nada",
        lambda b: query(b[PLANO]["binding"], "saldos_por_rubrica").update(
            {"join": [{"query": "declarante", "match": {"rota": "id"}, "columns": {"x": "y"}}]}),
        "declara `columns`",
    ),

    # ------------------------------------------------- natureza das rubricas
    Mutation(
        "natureza-sem-arquivo",
        "contrato declara a tabela e ela não está ao lado: toda retificadora sairia com o sinal trocado",
        lambda b: b[PLANO].__setitem__("natureza", None),
        "que não existe",
    ),
    Mutation(
        "tabela-casada-de-outro-jeito",
        "o motor casa uma tabela pelo prefixo mais longo, e só assim",
        lambda b: b[PLANO]["contract"]["tables"][0].update({"match": "exact"}),
        "o motor casa por longestPrefix",
    ),
    Mutation(
        "natureza-em-diretorio",
        "a tabela é arquivo ao lado do contrato; um caminho sai da pasta do documento",
        lambda b: b[PLANO]["contract"]["tables"][0].update({"from": "../natureza.yaml"}),
        "nomeado sem diretório",
    ),
    Mutation(
        "natureza-prefixo-pontuado",
        "o razão carrega o código sem pontuação, e um prefixo pontuado nunca casa",
        lambda b: b[PLANO]["natureza"]["byPrefix"].update({"1.6.9": "credit"}),
        "não é texto de dígitos",
    ),
    Mutation(
        "natureza-lado-invalido",
        "uma natureza é devedora ou credora, e a regra compara com essas palavras",
        lambda b: b[PLANO]["natureza"]["byPrefix"].update({"4": "passivo"}),
        "a natureza é debit ou credit",
    ),
    Mutation(
        "natureza-lado-que-nao-e-texto",
        "uma natureza escrita como lista reprova, nunca derruba a ferramenta",
        lambda b: b[PLANO]["natureza"]["byPrefix"].update({"4": ["credit"]}),
        "a natureza é debit ou credit",
    ),
    Mutation(
        "natureza-de-elenco-nao-publicado",
        "a tabela foi gerada de um elenco que o catálogo não publica, então ninguém a reproduz",
        lambda b: b[PLANO]["natureza"].update({"sha256": "0" * 64}),
        "que o catálogo não publica",
    ),
    Mutation(
        "natureza-sem-sha",
        "uma tabela sem o sha256 do elenco foi escrita à mão",
        lambda b: b[PLANO]["natureza"].pop("sha256"),
        "não traz o sha256",
    ),
    Mutation(
        "natureza-solta",
        "uma tabela que nenhum contrato declara não é regra de documento nenhum",
        lambda b: (b[PLANO]["contract"].pop("tables"),
                   [b[PLANO]["contract"]["rules"].remove(r) for r in list(b[PLANO]["contract"]["rules"])
                    if r["id"] in ("saldo-na-natureza", "natureza-registrada")]),
        "que o contrato não declara em `tables`",
    ),
    Mutation(
        "natureza-copias-divergentes",
        "duas cópias diferentes dariam a uma rubrica um sinal em um documento e outro no seguinte",
        lambda b: (b[HIER]["contract"].update(
                       {"tables": [{"name": "natureza", "from": "natureza.yaml", "match": "longestPrefix"}]}),
                   b[HIER].__setitem__("natureza", {**copy.deepcopy(fixtures.PLANO_NATUREZA),
                                                     "byPrefix": {"1": "debit", "4": "credit"}})),
        "diferem",
    ),

    # ------------------------------- relações entre parâmetros (span, within, notBefore)
    Mutation(
        "span-fora-de-mes",
        "só um month nomeia um período de meses; o motor recusa o span numa date",
        lambda b: parameter(b[HIER]["contract"], "dtIni").update({"span": 6}),
        "declara span e é do tipo 'date'",
    ),
    Mutation(
        "span-acima-de-doze",
        "um período cobre de 1 a 12 meses",
        lambda b: parameter(b[HIER]["contract"], "dataBase").update({"span": 13}),
        "tem span 13; um período cobre de 1 a 12 meses",
    ),
    Mutation(
        "span-zero",
        "zero é como o motor guarda o span não declarado; escrito, é recusado",
        lambda b: parameter(b[HIER]["contract"], "dataBase").update({"span": 0}),
        "tem span 0; um período cobre de 1 a 12 meses",
    ),
    Mutation(
        "span-nao-numero",
        "span é um número de meses; o motor lê o texto com strconv.Atoi, que recusa palavras",
        lambda b: parameter(b[HIER]["contract"], "dataBase").update({"span": "seis"}),
        "tem span 'seis'; é quantos meses o período cobre",
    ),
    Mutation(
        "span-hexadecimal",
        "o YAML lê 0x6 como 6, o motor lê o texto e o recusa",
        lambda b: parameter(b[HIER]["contract"], "dataBase").update({"span": "0x6"}),
        "tem span '0x6'; é quantos meses o período cobre",
    ),
    Mutation(
        "span-com-sublinhado",
        "o YAML lê 1_2 como 12, o motor lê o texto e o recusa",
        lambda b: parameter(b[HIER]["contract"], "dataBase").update({"span": "1_2"}),
        "tem span '1_2'; é quantos meses o período cobre",
    ),
    Mutation(
        "span-booleano",
        "span: true não é um número de meses",
        lambda b: parameter(b[HIER]["contract"], "dataBase").update({"span": True}),
        "tem span 'true'; é quantos meses o período cobre",
    ),
    Mutation(
        "periodo-de-parametro-sem-span",
        "o motor só publica system.periods de um month com span; outro nome imprime vazio",
        lambda b: _mutate_template(b, HIER, "system.periods.dataBase.start", "system.periods.dtIni.start"),
        "'dtIni' não é um parâmetro que declara span",
    ),
    Mutation(
        "periodo-com-ponta-desconhecida",
        "um período tem só .start e .end; outra ponta imprime vazio",
        lambda b: _mutate_template(b, HIER, "system.periods.dataBase.end", "system.periods.dataBase.fim"),
        "de um período o template lê só .start e .end",
    ),
    Mutation(
        "periodo-do-template-sem-ponta",
        "o período sem .start nem .end imprimiria o mapa do período, não um dia",
        lambda b: _mutate_template(b, HIER, "{{ system.periods.dataBase.start }}", "{{ system.periods.dataBase }}"),
        "lê system.periods.dataBase; de um período o template lê só .start e .end",
    ),
    Mutation(
        "periodo-sem-parametro",
        "system.periods sozinho não é um dia: o template imprimiria o mapa inteiro",
        lambda b: _mutate_template(b, HIER, "{{ system.periods.dataBase.start }}", "{{ system.periods }}"),
        "não é um parâmetro que declara span",
    ),
    Mutation(
        "within-escrito-vazio",
        "within: sem valor é trabalho pela metade, não ausência",
        lambda b: parameter(b[HIER]["contract"], "dtIni").update({"within": ""}),
        "tem within '' vazio",
    ),
    Mutation(
        "notbefore-escrito-vazio",
        "notBefore: sem valor é trabalho pela metade, não ausência",
        lambda b: parameter(b[HIER]["contract"], "dtFim").update({"notBefore": ""}),
        "tem notBefore '' vazio",
    ),
    Mutation(
        "within-nulo",
        "within: escrito sem nada embaixo é null em YAML",
        lambda b: parameter(b[HIER]["contract"], "dtIni").update({"within": None}),
        "dtIni'.within foi escrita e está vazia",
    ),
    Mutation(
        "within-fora-de-data",
        "só uma date cai num período",
        lambda b: parameter(b[HIER]["contract"], "dataBase").update({"within": "dataBase"}),
        "declara within e é do tipo 'month'",
    ),
    Mutation(
        "notbefore-fora-de-data",
        "só uma date vem antes ou depois de outro dia",
        lambda b: parameter(b[HIER]["contract"], "dataBase").update({"notBefore": "dtIni"}),
        "declara notBefore e é do tipo 'month'",
    ),
    Mutation(
        "within-inexistente",
        "a data cairia num período que o contrato não declara",
        lambda b: parameter(b[HIER]["contract"], "dtIni").update({"within": "semestre"}),
        "tem within 'semestre', que não é parâmetro deste contrato",
    ),
    Mutation(
        "within-nao-mes",
        "um período é um month com span",
        lambda b: parameter(b[HIER]["contract"], "dtFim").update({"within": "dtIni"}),
        "tem within 'dtIni', do tipo 'date'",
    ),
    Mutation(
        "within-mes-sem-span",
        "um month sem span não nomeia período de que a data possa cair fora",
        lambda b: parameter(b[HIER]["contract"], "dataBase").pop("span"),
        "um month que não declara span",
    ),
    Mutation(
        "within-a-si-mesmo",
        "a data não cai dentro de si mesma",
        lambda b: parameter(b[HIER]["contract"], "dtIni").update({"within": "dtIni"}),
        "tem within que nomeia o próprio parâmetro",
    ),
    Mutation(
        "notbefore-a-si-mesmo",
        "um dia comparado consigo mesmo não relaciona nada",
        lambda b: parameter(b[HIER]["contract"], "dtFim").update({"notBefore": "dtFim"}),
        "tem notBefore que nomeia o próprio parâmetro",
    ),
    Mutation(
        "notbefore-inexistente",
        "o dia seria comparado com um parâmetro que a requisição não responde",
        lambda b: parameter(b[HIER]["contract"], "dtFim").update({"notBefore": "dtZero"}),
        "tem notBefore 'dtZero', que não é parâmetro deste contrato",
    ),
    Mutation(
        "notbefore-nao-data",
        "um dia se compara com outro dia, não com um mês",
        lambda b: parameter(b[HIER]["contract"], "dtFim").update({"notBefore": "dataBase"}),
        "tem notBefore 'dataBase', do tipo 'month'",
    ),
    Mutation(
        "notbefore-em-ciclo",
        "cada dia depois do seguinte: só o mesmo dia em todos responde",
        lambda b: parameter(b[HIER]["contract"], "dtIni").update({"notBefore": "dtFim"}),
        "tem notBefore em ciclo",
    ),
    Mutation(
        "parametro-periods",
        "periods é a chave sob a qual o template lê os limites dos períodos",
        lambda b: b[HIER]["contract"]["parameters"].append(
            {"name": "periods", "type": "string", "required": False, "description": "Reservado."}),
        "usa um nome reservado",
    ),
    Mutation(
        "filtro-na-ponta-de-um-span",
        "a ponta de um filtro é dia, mês ou ano; o período do span não é nenhuma delas",
        lambda b: query(b[HIER]["binding"], "movimento").update({"filters": [
            {"field": "criado_em", "operator": "lt", "values": [{"parameter": "dataBase", "at": "end"}]}]}),
        "lê o end do parâmetro 'dataBase', que nomeia um período de 6 meses",
    ),
    Mutation(
        "having-na-ponta-de-um-span",
        "a recusa vale em having e dentro de anyOf, como no motor",
        lambda b: having(b)[0]["anyOf"].append(
            {"field": "dia", "operator": "gte", "values": [{"parameter": "dataBase", "at": "start"}]}),
        "lê o start do parâmetro 'dataBase', que nomeia um período de 6 meses",
    ),
    Mutation(
        "having-na-ponta-de-um-span-em-allof",
        "a recusa vale dentro de allOf, como no motor",
        lambda b: having(b).append(
            {"allOf": [{"field": "dia", "operator": "lt", "values": [{"parameter": "dataBase", "at": "end"}]}]}),
        "lê o end do parâmetro 'dataBase', que nomeia um período de 6 meses",
    ),
    Mutation(
        "pendencia-de-conjunto-que-pode-ficar-vazio-listada",
        "um conjunto que pode sair vazio não bloqueia nada: listá-lo deixa a lista desatualizada",
        lambda b: (b[FECHADO]["binding"]["datasets"].__setitem__(
                       "nifs", {"rows": [], "pendingReason": "os NIFs da entidade"}),
                   b[FECHADO]["binding"]["incompleteFields"].append("nifs")),
        "lista nifs, que não",
    ),
    Mutation(
        "motivo-pendente-em-mapa",
        "o motor lê o pendingReason como texto e recusa um mapa",
        lambda b: b[FECHADO]["binding"]["datasets"]["institution"]["fields"].__setitem__(
            "cnpj8", {"from": "manual", "pendingReason": {"texto": "a raiz do CNPJ"}}),
        "o pendingReason escrito é um mapa",
    ),

    # ------------------------------- linhas escritas à mão (rows)
    Mutation(
        "linhas-com-outra-origem",
        "linhas e origem ao mesmo tempo: o conjunto teria duas respostas",
        lambda b: nifs_by_hand(b, [{"numero": "A1"}], fields={"numero": {"from": "constant", "value": "A1"}}),
        "declara rows junto com ['fields']",
    ),
    Mutation(
        "linhas-com-consulta",
        "as linhas seriam da consulta e do mapeamento",
        lambda b: nifs_by_hand(b, [{"numero": "A1"}], **{"from": {"query": "estoque"}}),
        "declara rows junto com ['from']",
    ),
    Mutation(
        "linhas-com-emptyReason",
        "vazio e com linhas ao mesmo tempo",
        lambda b: nifs_by_hand(b, [{"numero": "A1"}], emptyReason="nenhum"),
        "declara emptyReason junto com ['rows']",
    ),
    Mutation(
        "linhas-nao-lista",
        "rows é a lista das linhas",
        lambda b: nifs_by_hand(b, "A1"),
        "rows é a lista das linhas do conjunto",
    ),
    Mutation(
        "pendingReason-ao-lado-de-linhas",
        "o motivo da pendência ao lado das linhas escritas diz que falta o que não falta",
        lambda b: nifs_by_hand(b, [{"numero": "A1"}], pendingReason="falta"),
        "nifs.pendingReason está ao lado de linhas escritas",
    ),
    Mutation(
        "pendingReason-em-branco",
        "uma pendência sem motivo é igual a um conjunto esquecido",
        lambda b: nifs_by_hand(b, [], pendingReason="  "),
        "nifs.pendingReason está vazio",
    ),
    Mutation(
        "pendingReason-sem-linhas",
        "o pendingReason do conjunto vai ao lado de rows: []",
        lambda b: b[FECHADO]["binding"]["datasets"]["tipos"].update({"pendingReason": "falta"}),
        "declara pendingReason e não escreve linhas",
    ),
    Mutation(
        "linha-vazia",
        "uma linha sem campo escreveria uma linha de brancos",
        lambda b: nifs_by_hand(b, [{"numero": "A1"}, {}]),
        "nifs.rows[1] não escreve campo nenhum",
    ),
    Mutation(
        "linha-nao-mapa",
        "uma linha é um mapa de campo a valor",
        lambda b: nifs_by_hand(b, ["A1"]),
        "uma linha é um mapa de cada campo",
    ),
    Mutation(
        "valor-em-branco",
        "um valor em branco é o campo deixado de fora, escrito de outro jeito",
        lambda b: nifs_by_hand(b, [{"numero": "A1", "pais": "  "}]),
        "nifs.rows[0].pais está vazio",
    ),
    Mutation(
        "valor-nulo",
        "um campo escrito sem valor é null em YAML",
        lambda b: nifs_by_hand(b, [{"numero": "A1", "pais": None}]),
        "nifs.rows[0].pais está vazio",
    ),
    Mutation(
        "valor-lista",
        "uma linha escreve um valor simples por campo",
        lambda b: nifs_by_hand(b, [{"numero": ["A1", "B2"]}]),
        "nifs.rows[0].numero é uma lista",
    ),
    Mutation(
        "valor-mapa",
        "uma linha escreve um valor simples por campo",
        lambda b: nifs_by_hand(b, [{"numero": {"de": "A1"}}]),
        "nifs.rows[0].numero é um mapa",
    ),
    Mutation(
        "linhas-em-singleton",
        "a linha de um singleton é a da própria entrega",
        lambda b: b[FECHADO]["binding"]["datasets"].update({"institution": {"rows": [{"cnpj8": "12345678"}]}}),
        "é de uma linha (singleton)",
    ),
    Mutation(
        "linhas-em-conjunto-fechado",
        "as linhas de um conjunto fechado são do catálogo",
        lambda b: b[FECHADO]["binding"]["datasets"].update(
            {"linhas": {"rows": [{"codigo": "1100000002", "valor": "1.00"}]}}),
        "as linhas dele são do catálogo (rowSet)",
    ),
    Mutation(
        "linhas-em-conjunto-de-topo",
        "linhas escritas à mão são da única entrega, então pendem do singleton de topo",
        lambda b: b[PLANO]["binding"]["datasets"].update(
            {"saldos": {"rows": [{"codigo": "1100000002", "valor": "1.00"}]}}),
        "saldos.rows preenche 'saldos' linha a linha, e ele não pende de um singleton de topo",
    ),
    Mutation(
        "linhas-sob-pai-de-varias-linhas",
        "sob um pai de várias linhas, nada diz sob qual linha ficam",
        lambda b: b[HIER]["binding"]["datasets"].update({"detalhes": {"rows": [{"id": "1", "valor": "1.00"}]}}),
        "detalhes.rows preenche 'detalhes' linha a linha, e ele não pende de um singleton de topo",
    ),
    Mutation(
        "linhas-com-filho-mapeado",
        "uma linha escrita à mão não carrega chave a que o filho se prenda",
        lambda b: (nifs_by_hand(b, [{"numero": "A1"}]),
                   b[FECHADO]["contract"]["datasets"].append(
                       {"name": "notas", "description": "Notas do NIF.", "grain": ["nota"],
                        "childOf": {"dataset": "nifs"},
                        "fields": [{"name": "nota", "type": "string", "required": False, "description": "Nota."}]}),
                   b[FECHADO]["binding"]["datasets"].update(
                       {"notas": {"fields": {"nota": {"from": "manual", "pendingReason": "a nota"}}}})),
        "e 'notas' pende dele",
    ),
    Mutation(
        "linha-com-campo-desconhecido",
        "um campo que o conjunto não declara não chega ao arquivo",
        lambda b: nifs_by_hand(b, [{"numero": "A1", "codigoPais": "BR"}]),
        "nomeia 'codigoPais', que não é campo de 'nifs'",
    ),
    Mutation(
        "linha-com-campo-derivado",
        "o derivado é cortado da origem pelo motor; escrito à mão, divergiria dela",
        lambda b: (nifs_by_hand(b, [{"numero": "A1", "raiz": "A"}]),
                   dataset(b[FECHADO]["contract"], "nifs")["fields"].append(
                       {"name": "raiz", "type": "string", "length": 1, "prefixOf": "numero",
                        "description": "Raiz."})),
        "escreve 'raiz', que o motor preenche",
    ),
    Mutation(
        "linha-com-campo-gerado",
        "o campo gerado é escrito pelo motor a cada geração",
        lambda b: (nifs_by_hand(b, [{"numero": "A1", "evento": "000000000000000001"}]),
                   dataset(b[FECHADO]["contract"], "nifs")["fields"].append(
                       {"name": "evento", "type": "string", "length": 18, "generate": "timeOrderedId",
                        "description": "Evento."})),
        "escreve 'evento', que o motor preenche",
    ),
    Mutation(
        "linha-sem-campo-obrigatorio",
        "o contrato exige o campo em toda linha",
        lambda b: (nifs_by_hand(b, [{"numero": "A1", "pais": "BR"}, {"numero": "B2"}]),
                   field(b[FECHADO]["contract"], "nifs", "pais").update({"required": True})),
        "nifs.rows[1] deixa de fora 'pais'",
    ),
    Mutation(
        "linha-com-valor-que-o-campo-recusa",
        "o valor passa pelas regras do campo, como no motor",
        lambda b: b[FECHADO]["binding"]["datasets"].update({"tipos": {"rows": [{"tipo": "1"}, {"tipo": "9"}]}}),
        "tipos.rows[1].tipo traz '9', que o domain do campo recusa",
    ),
    Mutation(
        "linhas-vazias-sem-motivo-em-nonempty",
        "um conjunto que não sai vazio, sem linha e sem motivo, não mostra a ninguém o que fazer",
        lambda b: b[FECHADO]["binding"]["datasets"].update({"tipos": {"rows": []}}),
        "tipos.rows está vazio e sem pendingReason",
    ),
    Mutation(
        "linhas-com-grao-repetido",
        "duas linhas com o mesmo grão: o arquivo levaria a linha duas vezes",
        lambda b: nifs_by_hand(b, [{"numero": "A1", "pais": "BR"}, {"numero": "B2"}, {"numero": "A1"}]),
        "nifs.rows[2] traz o mesmo numero que rows[0] (A1)",
    ),
    Mutation(
        "linhas-com-grao-derivado-repetido",
        "a chave derivada é comparada pelo corte da origem, como o motor a escreve",
        lambda b: (nifs_by_hand(b, [{"numero": "A1"}, {"numero": "A2"}]),
                   dataset(b[FECHADO]["contract"], "nifs")["fields"].append(
                       {"name": "raiz", "type": "string", "length": 1, "prefixOf": "numero",
                        "description": "Raiz."}),
                   dataset(b[FECHADO]["contract"], "nifs").update({"grain": ["raiz"]})),
        "nifs.rows[1] traz o mesmo raiz que rows[0] (A)",
    ),
    Mutation(
        "linhas-preenchidas-listadas-como-incompletas",
        "um conjunto com as linhas escritas não é incompleto; a lista ficou desatualizada",
        lambda b: (b[FECHADO]["binding"]["datasets"].update({"tipos": {"rows": [{"tipo": "1"}]}}),
                   b[FECHADO]["binding"]["incompleteFields"].append("tipos")),
        "`incompleteFields` lista tipos",
    ),

    # ------------------------------------------------- parâmetro múltiplo
    Mutation(
        "parametro-com-list-antigo",
        "`list: true` saiu do formato; o motor não o lê e a lista viraria um valor só",
        lambda b: (parameter(b[HIER]["contract"], "titularesPedidos").pop("multiple"),
                   parameter(b[HIER]["contract"], "titularesPedidos").update({"list": True})),
        "parâmetro 'titularesPedidos' declara list",
    ),
    Mutation(
        "parametro-multiple-nao-booleano",
        "`multiple: \"true\"` seria lido pelo motor com outra regra",
        lambda b: parameter(b[HIER]["contract"], "titularesPedidos").update({"multiple": "true"}),
        "parâmetro 'titularesPedidos' tem multiple 'true'; é true ou false",
    ),
    Mutation(
        "parametro-multiple-de-tipo-sem-lista",
        "uma lista de datas não é o que o motor aceita como valor múltiplo",
        lambda b: parameter(b[HIER]["contract"], "titularesPedidos").update({"type": "date"}),
        "parâmetro 'titularesPedidos' declara multiple e é do tipo 'date'",
    ),
    Mutation(
        "parametro-multiple-com-default",
        "uma lista não tem um valor padrão a assumir",
        lambda b: parameter(b[HIER]["contract"], "titularesPedidos").update({"default": "A"}),
        "parâmetro 'titularesPedidos' declara multiple e default",
    ),
    Mutation(
        "parametro-maxitems-sem-multiple",
        "um limite de itens num parâmetro que não é lista não limita nada",
        lambda b: parameter(b[PLANO]["contract"], "tipoRemessa").update({"maxItems": 10}),
        "parâmetro 'tipoRemessa' declara maxItems sem multiple: true",
    ),
    Mutation(
        "parametro-maxitems-fora-da-faixa",
        "o motor aceita de 1 a 1000 valores numa lista",
        lambda b: parameter(b[HIER]["contract"], "titularesPedidos").update({"maxItems": 1001}),
        "parâmetro 'titularesPedidos' tem maxItems 1001",
    ),
    Mutation(
        "parametro-maxitems-booleano",
        "`maxItems: true` é bool, e bool é int em Python: passaria como 1",
        lambda b: parameter(b[HIER]["contract"], "titularesPedidos").update({"maxItems": True}),
        "parâmetro 'titularesPedidos' tem maxItems True",
    ),
    Mutation(
        "parametro-maxitems-zero",
        "`maxItems: 0` escrito: o motor recusa; ausente é que vale o máximo",
        lambda b: parameter(b[HIER]["contract"], "titularesPedidos").update({"maxItems": 0}),
        "parâmetro 'titularesPedidos' tem maxItems 0",
    ),
    Mutation(
        "parametro-multiple-com-closed",
        "fechar o período é de um month ou date",
        lambda b: parameter(b[HIER]["contract"], "titularesPedidos").update({"closed": True}),
        "parâmetro 'titularesPedidos' declara multiple e closed",
    ),
    Mutation(
        "parametro-multiple-com-businessDay",
        "dia útil é de uma date",
        lambda b: parameter(b[HIER]["contract"], "titularesPedidos").update({"businessDay": True}),
        "parâmetro 'titularesPedidos' declara multiple e businessDay",
    ),
    Mutation(
        "parametro-multiple-com-appliesTo",
        "uma lista não nomeia o período que fecha",
        lambda b: parameter(b[HIER]["contract"], "titularesPedidos").update({"appliesTo": "dataBase"}),
        "parâmetro 'titularesPedidos' declara multiple e appliesTo",
    ),
    Mutation(
        "parametro-multiple-com-pattern",
        "o pattern confere UM valor escrito inteiro",
        lambda b: parameter(b[HIER]["contract"], "titularesPedidos").update({"pattern": "[0-9]+"}),
        "parâmetro 'titularesPedidos' declara multiple e pattern",
    ),
    Mutation(
        "parametro-multiple-na-remessa",
        "a remessa é UM valor, original ou substituição; uma lista não é nenhum dos dois",
        lambda b: (parameter(b[PLANO]["contract"], "tipoRemessa").pop("default"),
                   parameter(b[PLANO]["contract"], "tipoRemessa").update({"multiple": True})),
        "remittance.parameter nomeia 'tipoRemessa', que é uma lista (multiple)",
    ),
    Mutation(
        "parametro-multiple-escrito-num-campo",
        "uma lista é o conjunto de um filtro; escrita numa célula viraria o texto dela inteira",
        lambda b: b[HIER]["binding"]["datasets"]["titulares"]["fields"].update(
            {"tipo": {"from": "parameter", "parameter": "titularesPedidos"}}),
        "titulares.tipo escreve o parâmetro 'titularesPedidos', que é uma lista (multiple)",
    ),
    Mutation(
        "parametro-multiple-escrito-num-caso-de-classe",
        "o caso de classe é o outro caminho do mesmo campo e tem a mesma conferência",
        lambda b: (b[FECHADO]["contract"].setdefault("parameters", []).append(
                       {"name": "pedidos", "type": "string", "required": False, "multiple": True,
                        "description": "Lista."}),
                   b[FECHADO]["binding"]["datasets"]["linhas"]["fields"]["valor"]["byRowClass"][1].update(
                       {"from": "parameter", "parameter": "pedidos"})),
        "linhas.valor.byRowClass[1] escreve o parâmetro 'pedidos', que é uma lista (multiple)",
    ),
    Mutation(
        "parametro-de-campo-que-nao-e-nome",
        "um campo `from: parameter` nomeia um parâmetro; uma lista no lugar do nome estourava a ferramenta",
        lambda b: b[HIER]["binding"]["datasets"]["titulares"]["fields"].update(
            {"tipo": {"from": "parameter", "parameter": ["titularesPedidos"]}}),
        "titulares.tipo resolve por parameter com parameter ['titularesPedidos']",
    ),
    Mutation(
        "parametro-de-campo-vazio",
        "um nome vazio não nomeia parâmetro nenhum; o motor o recusa na carga",
        lambda b: b[HIER]["binding"]["datasets"]["titulares"]["fields"].update(
            {"tipo": {"from": "parameter", "parameter": ""}}),
        "titulares.tipo resolve por parameter com parameter ''",
    ),
    Mutation(
        "parametro-de-caso-de-classe-que-nao-e-nome",
        "o caso de classe é o outro caminho do mesmo campo e tem a mesma conferência de forma",
        lambda b: b[FECHADO]["binding"]["datasets"]["linhas"]["fields"]["valor"]["byRowClass"][1].update(
            {"from": "parameter", "parameter": {"nome": "x"}}),
        "linhas.valor.byRowClass[1] resolve por parameter com parameter {'nome': 'x'}",
    ),
    Mutation(
        "parametro-multiple-com-ponta-de-periodo",
        "uma lista de valores não tem início nem fim de período",
        lambda b: query(b[HIER]["binding"], "base_titulares").update({"filters": [
            {"field": "_id", "operator": "lt", "values": [{"parameter": "titularesPedidos", "at": "end"}]}]}),
        "lê o end do parâmetro 'titularesPedidos', que é uma lista (multiple)",
    ),
    Mutation(
        "parametro-multiple-com-operador-de-valor-unico",
        "`eq` com uma lista compara a coluna com um valor só",
        lambda b: query(b[HIER]["binding"], "base_titulares")["filters"][0].update({"operator": "eq"}),
        "lê o parâmetro 'titularesPedidos', que é uma lista (multiple), com 'eq'",
    ),
    Mutation(
        "parametro-multiple-em-having-aninhado",
        "o mesmo uso em `having`, dentro de anyOf: o caminho gêmeo",
        lambda b: having(b)[0]["anyOf"].append(
            {"allOf": [{"field": "titular", "operator": "gte", "values": [{"parameter": "titularesPedidos"}]}]}),
        "filtro 'titular' de 'por_titular': lê o parâmetro 'titularesPedidos', que é uma lista (multiple), com 'gte'",
    ),

    # ---------------------------------------------------------- compare, newestBy e change (FC-16.2)
    Mutation(
        "compare-chave-desconhecida",
        "uma chave que o motor não conhece no bloco compare",
        lambda b: compara(b)["compare"].update({"extra": 1}),
        "declara 'extra', que o motor não conhece; compare aceita",
    ),
    Mutation(
        "compare-documentos-vazio",
        "sem documento nenhum não há de onde tirar a base",
        lambda b: compara(b)["compare"].update({"documents": []}),
        "compare.documents é []",
    ),
    Mutation(
        "compare-documentos-repetido",
        "o mesmo documento duas vezes na lista",
        lambda b: compara(b)["compare"].update({"documents": ["zz.fixture.compara", "zz.fixture.compara"]}),
        "compare.documents nomeia 'zz.fixture.compara' duas vezes",
    ),
    Mutation(
        "compare-sem-whennone",
        "whenNone ausente decidiria em silêncio entre recusar e mandar o arquivo inteiro",
        lambda b: compara(b)["compare"].pop("whenNone"),
        "compare.whenNone é None",
    ),
    Mutation(
        "compare-periodo-fora-do-vocabulario",
        "um período que não é same nem any",
        lambda b: compara(b)["compare"].update({"period": "all"}),
        "compare.period é 'all'",
    ),
    Mutation(
        "compare-any-com-outro-documento",
        "entre períodos a trava da aprovação cobre só o próprio documento",
        lambda b: compara(b)["compare"].update({"period": "any"}),
        "com `period: any`; entre períodos só o próprio documento",
    ),
    Mutation(
        "compare-documento-fora-do-catalogo",
        "a base nomeia um documento que o catálogo não tem",
        lambda b: compara(b)["compare"].update({"documents": ["zz.fixture.compara", "zz.fixture.nada"]}),
        "'zz.fixture.nada', que não é documento do catálogo",
    ),
    Mutation(
        "compare-periodo-com-outro-nome",
        "o `same` casa pelo período gravado: com outro nome o documento do alcance nunca acha a base",
        extra_period,
        "declaram os mesmos parâmetros de período, com os mesmos nomes",
    ),
    Mutation(
        "compare-sem-filing",
        "sem filing não há entrega de que tirar a base",
        lambda b: compara(b).pop("filing"),
        "compare precisa de um bloco `filing` que não seja dividido",
    ),
    Mutation(
        "compare-com-split-by",
        "uma entrega dividida tem várias entregas por período: a base não é uma",
        lambda b: compara(b)["filing"].update({"splitBy": "clientes"}),
        "compare precisa de um bloco `filing` que não seja dividido",
    ),
    Mutation(
        "compare-sem-campo-de-marca",
        "compare sem nenhum conjunto que leve a marca",
        lambda b: [mark(b, n).pop("change") for n in ("clientes", "operacoes")],
        "nenhum conjunto tem um campo com `change`",
    ),
    Mutation(
        "marca-sem-compare",
        "um campo de marca sem bloco compare não tem base",
        lambda b: compara(b).pop("compare"),
        "o contrato não tem bloco `compare`",
    ),
    Mutation(
        "change-nulo",
        "change escrito e vazio",
        lambda b: mark(b).update({"change": None}),
        "change é None",
    ),
    Mutation(
        "change-chave-desconhecida",
        "uma chave que o motor não conhece em change",
        lambda b: removal(b, extra="x"),
        "declara 'extra', que o motor não conhece; change aceita",
    ),
    Mutation(
        "change-sem-added",
        "sem o texto da inclusão a linha nova sairia sem marca",
        lambda b: mark(b)["change"].pop("added"),
        ".change.added é None",
    ),
    Mutation(
        "change-sem-changed",
        "sem o texto da alteração a linha alterada sairia sem marca",
        lambda b: mark(b)["change"].pop("changed"),
        ".change.changed é None",
    ),
    Mutation(
        "change-escreve-valor-fora-do-dominio",
        "a marca escreve um texto que o domain do campo não lista",
        lambda b: removal(b, added="X"),
        "escreve 'X', que o `domain` do campo não lista",
    ),
    Mutation(
        "marca-que-nao-e-texto",
        "a marca é escrita como texto",
        lambda b: mark(b).update({"type": "decimal"}),
        "está num campo do tipo 'decimal'; a marca é escrita como texto",
    ),
    Mutation(
        "marca-obrigatoria",
        "uma linha que a comparação deixa sem marca não teria o que escrever",
        lambda b: mark(b).update({"required": True}),
        "está num campo required",
    ),
    Mutation(
        "marca-derivada",
        "uma posição, uma resposta: o contrato corta o campo e o motor o marca",
        lambda b: mark(b).update({"prefixOf": "nome"}),
        "que o contrato deriva (prefixOf) ou que o motor gera (generate)",
    ),
    Mutation(
        "marca-gerada",
        "uma posição, uma resposta: o motor gera o campo e o marca",
        lambda b: mark(b).update({"generate": "timeOrderedId"}),
        "que o contrato deriva (prefixOf) ou que o motor gera (generate)",
    ),
    Mutation(
        "removedwhen-sem-removed",
        "a condição de excluir precisa da marca com que exclui",
        lambda b: mark(b)["change"].pop("removed"),
        "removedWhen está declarado sem `removed`",
    ),
    Mutation(
        "removedwhen-chave-desconhecida",
        "uma chave que o motor não conhece em removedWhen",
        lambda b: operacoes_remove_when(b, extra="x"),
        "declara 'extra', que o motor não conhece; removedWhen aceita",
    ),
    Mutation(
        "removedwhen-sem-equals",
        "a condição sem o texto que a cumpre",
        lambda b: operacoes_remove_when(b, equals=None),
        ".removedWhen.equals é None",
    ),
    Mutation(
        "removedwhen-campo-inexistente",
        "a condição lê um campo que o conjunto não declara",
        lambda b: operacoes_remove_when(b, field="nada"),
        "é outro campo de 'operacoes' que uma origem preenche",
    ),
    Mutation(
        "removedwhen-campo-e-a-propria-marca",
        "a marca não decide a exclusão que ela própria escreve",
        lambda b: operacoes_remove_when(b, field="acao"),
        "é outro campo de 'operacoes' que uma origem preenche",
    ),
    Mutation(
        "removedwhen-campo-derivado",
        "um campo que o contrato deriva não é lido da origem",
        lambda b: operacoes_remove_when(derived_from(b, "operacoes", "situacao"), field="curto"),
        "é outro campo de 'operacoes' que uma origem preenche",
    ),
    Mutation(
        "marca-em-conjunto-de-uma-linha",
        "as linhas casam pelo grain, e um singleton não tem",
        lambda b: dataset(compara(b), "institution")["fields"].append(
            {"name": "acao", "type": "string", "required": False, "domain": ["I", "A"],
             "change": {"added": "I", "changed": "A"}, "description": "Ação."}),
        "está num conjunto de uma linha, fechado (rowSet) ou sem chaves de grain",
    ),
    Mutation(
        "marca-no-grain",
        "o motor escreve a marca: ela não identifica a linha",
        lambda b: dataset(compara(b), "clientes").update({"grain": ["titular", "acao"]}),
        "está num campo do grain",
    ),
    Mutation(
        "dois-campos-de-marca",
        "um conjunto tem uma marca",
        second_mark,
        "clientes tem dois campos com `change`",
    ),
    Mutation(
        "marca-origem-de-derivado",
        "o derivado leria a marca escrita depois da linha",
        lambda b: derived_from(b, "clientes", "acao"),
        "é a origem de um campo derivado (prefixOf)",
    ),
    Mutation(
        "marcado-sob-pai-nao-marcado",
        "a linha excluída não teria pai no arquivo",
        lambda b: mark(b, "clientes").pop("change"),
        "operacoes é marcado e pende de 'clientes', que não é de uma linha nem marcado",
    ),
    Mutation(
        "ausencia-sob-pai-que-nao-exclui-assim",
        "a linha de um pai que fica não tem base de onde sair",
        lambda b: (by_absence(b), mark(b, "clientes")["change"].pop("removed")),
        "operacoes exclui uma linha pela ausência sob 'clientes'",
    ),
    Mutation(
        "carregado-sem-grain",
        "as linhas carregadas casam pelo grain",
        lambda b: dataset(compara(b), "vencimentos").pop("grain"),
        "vencimentos pende de um conjunto marcado e não declara chaves de grain",
    ),
    Mutation(
        "newestby-em-conjunto-que-a-comparacao-ignora",
        "a ordem só serve onde a comparação marca ou carrega",
        lambda b: dataset(compara(b), "institution").update({"newestBy": "cnpj8"}),
        "institution.newestBy está num conjunto que a comparação nem marca nem carrega",
    ),
    Mutation(
        "newestby-campo-inexistente",
        "a ordem nomeia um campo que o conjunto não declara",
        lambda b: dataset(compara(b), "operacoes").update({"newestBy": "nada"}),
        "nomeia 'nada', que o conjunto não declara",
    ),
    Mutation(
        "newestby-campo-do-grain",
        "a ordem é um campo que a origem dá, não o que identifica a linha",
        lambda b: dataset(compara(b), "operacoes").update({"newestBy": "contrato"}),
        "que o motor preenche ou o grain guarda",
    ),
    Mutation(
        "newestby-campo-de-marca",
        "a ordem é um campo que a origem dá, não o que o motor escreve",
        lambda b: dataset(compara(b), "operacoes").update({"newestBy": "acao"}),
        "que o motor preenche ou o grain guarda",
    ),
    Mutation(
        "newestby-nao-e-data",
        "a ordem é uma data ou um mês",
        lambda b: dataset(compara(b), "operacoes").update({"newestBy": "saldo"}),
        "a ordem é uma data ou um mês",
    ),
    Mutation(
        "newestby-nao-e-nome",
        "newestBy é o nome de um campo",
        lambda b: dataset(compara(b), "operacoes").update({"newestBy": ["competencia"]}),
        "é ['competencia']; é o nome do campo date ou month",
    ),
    Mutation(
        "contains-sobre-conjunto-marcado",
        "um arquivo em que nada mudou seria recusado",
        lambda b: contains_on(b, "clientes"),
        "tem uma checagem `contains` sobre 'clientes'",
    ),
    Mutation(
        "contains-sobre-conjunto-carregado",
        "o conjunto carregado também sai vazio quando nada mudou",
        lambda b: contains_on(b, "vencimentos"),
        "tem uma checagem `contains` sobre 'vencimentos'",
    ),
    Mutation(
        "binding-mapeia-a-marca",
        "o motor escreve a marca e recusaria o binding que a mapeia",
        lambda b: mapped_mark(b),
        "que o motor escreve da comparação com a entrega aceita (change)",
    ),
    Mutation(
        "linha-a-mao-escreve-a-marca",
        "uma linha escrita à mão não escreve o que o motor preenche",
        lambda b: b[COMPARA]["binding"]["datasets"].update(
            {"clientes": {"rows": [{"titular": "1", "acao": "I"}]}}),
        "escreve 'acao', que o motor preenche",
    ),
    # ------------------------------------------- filtro encadeado {query, column}
    Mutation(
        "valor-de-consulta-com-chave-a-mais",
        "uma chave que o motor não conhece no valor de consulta",
        lambda b: chained_filter(b, at="end"),
        "um valor de consulta é exatamente query e column",
    ),
    Mutation(
        "valor-de-consulta-sem-coluna",
        "column vazia: o `in` não teria de onde ler",
        lambda b: chained_filter(b, column=""),
        "o valor de consulta tem column ''; query e column são nomes, em texto",
    ),
    Mutation(
        "valor-de-consulta-com-operador-de-valor-unico",
        "os valores de outra consulta são um conjunto; só `in` os lê",
        lambda b: query(chained_filter(b)[HIER]["binding"], "detalhado")["filters"][0].update({"operator": "eq"}),
        "lê os valores de uma consulta com 'eq'; só in e nin leem um conjunto",
    ),
    Mutation(
        "valor-de-consulta-misturado-com-literal",
        "um valor escrito ao lado dos de outra consulta",
        lambda b: query(chained_filter(b)[HIER]["binding"], "detalhado")["filters"][0]["values"].append("X"),
        "lê os valores de uma consulta e outros valores",
    ),
    Mutation(
        "valor-de-consulta-misturado-com-parametro",
        "um parâmetro ao lado dos valores de outra consulta",
        lambda b: query(chained_filter(b)[HIER]["binding"], "detalhado")["filters"][0]["values"].append(
            {"parameter": "titularesPedidos"}),
        "lê os valores de uma consulta e outros valores",
    ),
    Mutation(
        "valor-de-consulta-repetido",
        "a mesma origem duas vezes na união: o motor recusa na carga",
        lambda b: query(chained_filter(b)[HIER]["binding"], "detalhado")["filters"][0]["values"].append(
            {"query": "por_titular", "column": "titular"}),
        "lê a coluna 'titular' de 'por_titular' duas vezes; cada origem entra uma vez",
    ),
    Mutation(
        "valor-de-consulta-unido-a-literal",
        "um literal ao lado de dois valores de consulta",
        lambda b: query(chained_filter(b)[HIER]["binding"], "detalhado")["filters"][0]["values"].extend(
            [{"query": "base_titulares", "column": "titular"}, "X"]),
        "lê os valores de uma consulta e outros valores",
    ),
    Mutation(
        "valor-de-consulta-inexistente",
        "nome trocado: o `in` vazio não devolveria linha nenhuma, em silêncio",
        lambda b: chained_filter(b, query="por_titulr"),
        "lê os valores da consulta 'por_titulr', que não existe",
    ),
    Mutation(
        "valor-de-consulta-propria",
        "a consulta não filtra pelo que ela mesma entrega",
        lambda b: chained_filter(b, query="detalhado", column="titular"),
        "lê os valores da própria consulta",
    ),
    Mutation(
        "valor-de-consulta-em-ciclo",
        "a base de por_titular passa a depender de por_titular",
        lambda b: query(b[HIER]["binding"], "movimento").update({"filters": [
            {"field": "titular", "operator": "in", "values": [{"query": "por_titular", "column": "titular"}]}]}),
        "consultas em ciclo por `from` e valor de consulta: movimento -> por_titular -> movimento",
    ),
    Mutation(
        "valor-de-consulta-coluna-que-nao-sai",
        "a coluna lida não está entre as que a consulta de origem entrega",
        lambda b: chained_filter(b, column="montante"),
        "lê a coluna 'montante' de 'por_titular', que ela não entrega",
    ),
    Mutation(
        "valor-de-consulta-coluna-do-junte",
        "o motor lê o conjunto antes de juntar: a coluna que a origem só recebe da parceira ainda não existe",
        lambda b: (query(b[HIER]["binding"], "por_titular").update(
                       {"join": [{"query": "detalhado", "match": {"titular": "titular"}}]}),
                   chained_filter(b, column="ident")),
        "lê a coluna 'ident' de 'por_titular', que ela não entrega antes do junte",
    ),
    Mutation(
        "valor-de-consulta-de-origem-composta",
        "a origem composta (`from`) entrega o que a consulta de baixo seleciona ou agrega, como no motor",
        lambda b: (b[HIER]["binding"]["queries"].append({"name": "filtrado", "from": "por_titular"}),
                   chained_filter(b, query="filtrado", column="nao_existe")),
        "lê a coluna 'nao_existe' de 'filtrado', que ela não entrega antes do junte",
    ),
    # ------------------------------------------------- civilDate (dia à meia-noite UTC)
    Mutation(
        "civil-date-nao-booleano",
        "a marca é um booleano: 'sim' não é true",
        lambda b: civil_leaf(b).update({"civilDate": "sim"}),
        "civilDate é 'sim'; é true ou false",
        engine=True,
    ),
    Mutation(
        "civil-date-em-combinador",
        "um combinador não lê coluna: a marca vai em cada teste",
        lambda b: query(b[SPLIT]["binding"], "contas_sem_titular")["filters"].append(
            {"civilDate": True, "anyOf": [{"field": "aberta_em", "operator": "lt", "values": ["2026-01-01"]},
                                          {"field": "aberta_em", "operator": "gte", "values": ["2026-02-01"]}]}),
        "um combinador de 'contas_sem_titular' marca civilDate",
        engine=True,
    ),
    Mutation(
        "civil-date-dentro-de-anyof",
        "o motor não executa anyOf: a marca estreitaria uma leitura que não existe",
        lambda b: query(b[SPLIT]["binding"], "contas_sem_titular")["filters"].append(
            {"anyOf": [{"field": "aberta_em", "operator": "lt", "civilDate": True, "values": ["2026-01-01"]},
                       {"field": "aberta_em", "operator": "gte", "values": ["2026-02-01"]}]}),
        "compara um dia civil dentro de anyOf ou allOf",
        engine=True,
    ),
    Mutation(
        "civil-date-em-having",
        "having testa grupos depois da leitura: não há limite de leitura a mover",
        lambda b: having(b).append({"field": "total", "operator": "gte", "civilDate": True,
                                    "values": ["2026-01-01"]}),
        "compara um dia civil em having",
        engine=True,
    ),
    Mutation(
        "civil-date-operador-de-prefixo",
        "startsWith não compara dias",
        lambda b: civil_leaf(b).update({"operator": "startsWith", "values": ["2026"]}),
        "compara 'aberta_em' como dia civil com 'startsWith'",
        engine=True,
    ),
    Mutation(
        "civil-date-com-isnull",
        "isNull não compara valor nenhum",
        lambda b: (civil_leaf(b).update({"operator": "isNull"}), civil_leaf(b).pop("values")),
        "compara 'aberta_em' como dia civil com 'isNull'",
        engine=True,
    ),
    Mutation(
        "civil-date-valor-que-nao-e-dia",
        "um mês escrito não é um dia",
        lambda b: civil_leaf(b).update({"values": ["2026-05"]}),
        "um dia civil se compara com um dia, escrito AAAA-MM-DD",
        engine=True,
    ),
    Mutation(
        "civil-date-valor-de-consulta",
        "os valores de outra consulta chegam como ela os lê, não como dias",
        lambda b: civil_leaf(b).update({"operator": "in", "values": [{"query": "pessoas", "column": "tipo"}]}),
        "como dia civil com os valores da consulta 'pessoas'",
        engine=True,
    ),
    Mutation(
        "civil-date-parametro-inteiro-que-nao-e-data",
        "o mês lido inteiro não é um dia; a ponta dele (at) é",
        lambda b: civil_leaf(b).update({"values": [{"parameter": "mes"}]}),
        "compara um dia civil com o parâmetro 'mes', um month",
        engine=True,
    ),
    Mutation(
        "valor-de-consulta-em-having-aninhado",
        "o mesmo valor em `having`, dentro de allOf: o caminho gêmeo",
        lambda b: having(b)[0]["anyOf"].append(
            {"allOf": [{"field": "titular", "operator": "in",
                        "values": [{"query": "sumida", "column": "titular"}]}]}),
        "filtro 'titular' de 'por_titular': lê os valores da consulta 'sumida' em having",
    ),
    Mutation(
        "valor-de-consulta-dentro-de-anyof",
        "o motor recusa o valor de consulta combinado com outras condições: ele é uma condição própria",
        lambda b: query(b[HIER]["binding"], "detalhado").update({"filters": [{"anyOf": [
            {"field": "titular", "operator": "in", "values": [{"query": "por_titular", "column": "titular"}]},
            {"field": "titular", "operator": "eq", "values": ["x"]}]}]}),
        "filtro 'titular' de 'detalhado': lê os valores da consulta 'por_titular' dentro de anyOf ou allOf",
    ),
    Mutation(
        "valor-de-consulta-de-origem-aberta",
        "uma origem que não seleciona nem agrega não diz que colunas entrega; o motor pede o select",
        lambda b: (query(b[HIER]["binding"], "base_titulares").pop("select"),
                   chained_filter(b, query="base_titulares", column="_id")),
        "lê a coluna '_id' de 'base_titulares', que não seleciona nem agrega",
    ),

    # ------------------------------- parâmetro derivado das entregas (fromFilings)
    Mutation(
        "derivado-nao-mapeamento",
        "fromFilings diz de onde o parâmetro vem: documento, alcance, resultado e o que responde",
        lambda b: parameter(b[SEMESTRAL]["contract"], "movimento").update({"fromFilings": "zz.fixture.split"}),
        "fromFilings é 'zz.fixture.split'; fromFilings é um mapeamento",
        engine=True,
    ),
    Mutation(
        "derivado-chave-desconhecida",
        "uma chave que o motor não conhece é recusada na carga",
        lambda b: derived(b).update({"desde": "semestre"}),
        "fromFilings declara ['desde'], que o motor não conhece",
        engine=True,
    ),
    Mutation(
        "derivado-documento-em-branco",
        "sem o documento, não há entregas a contar",
        lambda b: derived(b).update({"document": " "}),
        "fromFilings.document está em branco",
        engine=True,
    ),
    Mutation(
        "derivado-documento-lista",
        "o documento é um id, não uma lista deles",
        lambda b: derived(b).update({"document": ["zz.fixture.split"]}),
        "fromFilings.document é ['zz.fixture.split']; é o id do documento",
        engine=True,
    ),
    Mutation(
        "derivado-within-e-covering",
        "as entregas cabem no período ou o contêm, não as duas coisas",
        lambda b: derived(b).update({"covering": "semestre"}),
        "fromFilings declara within e covering",
        engine=True,
    ),
    Mutation(
        "derivado-result-desconhecido",
        "o que conta como entregue é accepted ou approved",
        lambda b: derived(b).update({"result": "final"}),
        "fromFilings.result é 'final'; é accepted",
        engine=True,
    ),
    Mutation(
        "derivado-sem-result",
        "sem result, o motor não sabe o que conta como entregue",
        lambda b: derived(b).pop("result"),
        "fromFilings.result é ''; é accepted",
        engine=True,
    ),
    Mutation(
        "derivado-fallback-desconhecido",
        "o único fallback é contar as aprovadas",
        lambda b: derived(b).update({"fallback": "accepted"}),
        "fromFilings.fallback é 'accepted'; o único fallback é approved",
        engine=True,
    ),
    Mutation(
        "derivado-fallback-com-approved",
        "result approved já conta as aprovadas",
        lambda b: derived(b).update({"result": "approved"}),
        "fromFilings.fallback é declarado com result approved",
        engine=True,
    ),
    Mutation(
        "derivado-within-nao-parametro",
        "o alcance é o período de um parâmetro deste contrato",
        lambda b: derived(b).update({"within": "ano"}),
        "fromFilings.within nomeia 'ano', que não é parâmetro deste contrato",
        engine=True,
    ),
    Mutation(
        "derivado-within-nao-periodo",
        "um texto não tem período",
        lambda b: derived(b).update({"within": "mesmaRaiz"}),
        "fromFilings.within nomeia 'mesmaRaiz', do tipo 'string'",
        engine=True,
    ),
    Mutation(
        "derivado-within-derivado",
        "o período do alcance é o da requisição; um derivado não é conhecido quando a derivação o lê",
        lambda b: (b[SEMESTRAL]["contract"]["parameters"].append(
                       {"name": "mesAnterior", "type": "month", "required": False, "description": "Mês.",
                        "fromFilings": {"document": "zz.fixture.plano", "result": "approved",
                                        "yields": {"field": "institution.cnpj8"}}}),
                   derived(b).update({"within": "mesAnterior"})),
        "fromFilings.within nomeia 'mesAnterior', que também é derivado das entregas",
        engine=True,
    ),
    Mutation(
        "derivado-yields-nao-mapeamento",
        "yields é exists/none ou field/map",
        lambda b: derived(b).update({"yields": "1"}),
        "fromFilings.yields é '1'; yields é um mapeamento",
        engine=True,
    ),
    Mutation(
        "derivado-yields-chave-desconhecida",
        "um default dentro de yields não é da gramática",
        lambda b: derived(b)["yields"].update({"default": "0"}),
        "fromFilings.yields declara ['default'], que o motor não conhece",
        engine=True,
    ),
    Mutation(
        "derivado-sem-yields",
        "sem yields, a derivação não responde valor nenhum",
        lambda b: derived(b).pop("yields"),
        "fromFilings.yields não declara exists/none nem field",
        engine=True,
    ),
    Mutation(
        "derivado-exists-e-field",
        "responde por haver entrega ou por um campo dela, não pelos dois",
        lambda b: derived(b)["yields"].update({"field": "institution.cnpj8"}),
        "fromFilings.yields declara exists/none e field",
        engine=True,
    ),
    Mutation(
        "derivado-map-sem-field",
        "map traduz o valor de um campo",
        lambda b: derived(b, "mesmaRaiz")["yields"].pop("field"),
        "fromFilings.yields declara map sem field",
        engine=True,
    ),
    Mutation(
        "derivado-map-com-exists",
        "exists e none já são os valores; não há campo a traduzir",
        lambda b: derived(b)["yields"].update({"map": {"1": "1"}}),
        "fromFilings.yields declara map ao lado de exists/none",
        engine=True,
    ),
    Mutation(
        "derivado-map-vazio",
        "um map sem par não traduz nada",
        lambda b: derived(b, "mesmaRaiz")["yields"].update({"map": {}}),
        "fromFilings.yields.map não pareia valor nenhum",
        engine=True,
    ),
    Mutation(
        "derivado-map-nao-mapeamento",
        "map pareia cada valor do campo com o valor do parâmetro",
        lambda b: derived(b, "mesmaRaiz")["yields"].update({"map": ["1"]}),
        "fromFilings.yields.map é ['1']; map é um mapeamento",
        engine=True,
    ),
    Mutation(
        "derivado-field-sem-ponto",
        "o campo é nomeado pelo conjunto e pelo campo",
        lambda b: derived(b, "mesmaRaiz")["yields"].update({"field": "cnpj8"}),
        "fromFilings.yields.field é 'cnpj8', que não é <conjunto>.<campo>",
        engine=True,
    ),
    Mutation(
        "derivado-field-dois-pontos",
        "um ponto só separa o conjunto do campo",
        lambda b: derived(b, "mesmaRaiz")["yields"].update({"field": "institution.cnpj8.x"}),
        "fromFilings.yields.field é 'institution.cnpj8.x', que não é <conjunto>.<campo>",
        engine=True,
    ),
    Mutation(
        "derivado-exists-lista",
        "exists é o valor que o parâmetro toma, um só",
        lambda b: derived(b)["yields"].update({"exists": ["1"]}),
        "fromFilings.yields.exists é ['1']; exists é o valor que o parâmetro toma",
        engine=True,
    ),
    Mutation(
        "derivado-exists-fora-do-dominio",
        "um valor que o próprio parâmetro recusa nunca seria aceito",
        lambda b: derived(b)["yields"].update({"exists": "2"}),
        "fromFilings.yields.exists é '2', que o próprio parâmetro recusa: está fora do domain",
        engine=True,
    ),
    Mutation(
        "derivado-map-fora-do-dominio",
        "o valor traduzido é julgado pelo parâmetro como um digitado",
        lambda b: derived(b, "mesmaRaiz")["yields"].update({"map": {"12345678": "2"}}),
        "fromFilings.yields.map pareia '12345678' com '2', que o próprio parâmetro recusa",
        engine=True,
    ),
    Mutation(
        "derivado-valor-pelo-tipo",
        "um mês é AAAA-MM",
        lambda b: (parameter(b[SEMESTRAL]["contract"], "movimento").pop("domain"),
                   parameter(b[SEMESTRAL]["contract"], "movimento").update({"type": "month"})),
        "fromFilings.yields.exists é '1', que o próprio parâmetro recusa: não é um mês AAAA-MM",
        engine=True,
    ),
    Mutation(
        "derivado-valor-pelo-pattern",
        "o pattern do parâmetro vale para o valor derivado",
        lambda b: (parameter(b[SEMESTRAL]["contract"], "movimento").pop("domain"),
                   parameter(b[SEMESTRAL]["contract"], "movimento").update({"pattern": "[01]{2}"})),
        "fromFilings.yields.none é '0', que o próprio parâmetro recusa: o pattern '[01]{2}'",
        engine=True,
    ),
    Mutation(
        "derivado-valor-pelos-meses",
        "um mês fora dos allowedMonths nunca seria aceito",
        lambda b: (parameter(b[SEMESTRAL]["contract"], "movimento").pop("domain"),
                   parameter(b[SEMESTRAL]["contract"], "movimento").update(
                       {"type": "month", "allowedMonths": ["06"]}),
                   derived(b)["yields"].update({"exists": "2026-12", "none": "2026-06"})),
        "fromFilings.yields.exists é '2026-12', que o próprio parâmetro recusa: não é um mês dos allowedMonths",
        engine=True,
    ),
    Mutation(
        "derivado-com-default",
        "o que as entregas dão é o default; um segundo o contradiria",
        lambda b: parameter(b[SEMESTRAL]["contract"], "movimento").update({"default": "0"}),
        "fromFilings é declarado ao lado de um default '0'",
        engine=True,
    ),
    Mutation(
        "derivado-multiplo",
        "a derivação dá um valor, e um parâmetro multiple é respondido por uma lista",
        lambda b: parameter(b[SEMESTRAL]["contract"], "movimento").update({"multiple": True}),
        "fromFilings é declarado num parâmetro multiple",
        engine=True,
    ),
    Mutation(
        "derivado-no-periodo",
        "o período é a requisição que responde; um valor derivado não move a entrega",
        lambda b: parameter(b[SEMESTRAL]["contract"], "semestre").update(
            {"fromFilings": {"document": "zz.fixture.split", "result": "accepted", "yields": {"exists": "2026-06"}}}),
        "parâmetro 'semestre' fromFilings é declarado em 'semestre', que faz o período da entrega",
        engine=True,
    ),
    Mutation(
        "derivado-com-periodo-omitido",
        "sem filing.period, todo parâmetro menos a remessa faz o período",
        lambda b: b[SEMESTRAL]["contract"]["filing"].pop("period"),
        "parâmetro 'movimento' fromFilings é declarado em 'movimento', e filing.period está omitido",
        engine=True,
    ),
    Mutation(
        "derivado-na-remessa",
        "original ou substituição é a requisição que responde",
        lambda b: b[SEMESTRAL]["contract"]["filing"].update(
            {"remittance": {"parameter": "movimento", "original": "0", "replacement": "1"}}),
        "é declarado em 'movimento', o parâmetro da remessa",
        engine=True,
    ),
    Mutation(
        "derivado-na-referencia",
        "o que a substituição substitui é a requisição que responde",
        lambda b: (b[SEMESTRAL]["contract"]["parameters"].append(
                       {"name": "tipo", "type": "string", "required": True, "default": "1", "domain": ["1", "2"],
                        "description": "Remessa."}),
                   b[SEMESTRAL]["contract"]["filing"].update(
                       {"remittance": {"parameter": "tipo", "original": "1", "replacement": "2",
                                       "reference": "mesmaRaiz"}}),
                   # A referência tem pattern, para o motor chegar à derivação.
                   parameter(b[SEMESTRAL]["contract"], "mesmaRaiz").update({"pattern": "[01]"})),
        "é declarado em 'mesmaRaiz', a referência da remessa",
        engine=True,
    ),
    # Regras só do catálogo: o motor julga o documento alcançado no pedido.
    Mutation(
        "derivado-documento-desconhecido",
        "um id que o catálogo não tem nunca terá entrega",
        lambda b: derived(b).update({"document": "zz.fixture.inexistente"}),
        "fromFilings.document é 'zz.fixture.inexistente', que não é id de documento do catalog.yaml",
        engine=False,
        catalog_only=CATALOG_ONLY_CROSS_DOCUMENT,
    ),
    Mutation(
        "derivado-do-proprio-documento",
        "o alcance lê as entregas de outro documento",
        lambda b: derived(b).update({"document": "zz.fixture.semestral"}),
        "fromFilings.document é o próprio documento ('zz.fixture.semestral')",
        engine=False,
        catalog_only=CATALOG_ONLY_SELF_REFERENCE,
    ),
    Mutation(
        "derivado-field-de-varias-linhas",
        "um conjunto de várias linhas não tem um valor só a dar",
        lambda b: derived(b, "mesmaRaiz")["yields"].update({"field": "saldos.codigo"}),
        "'saldos' de 'zz.fixture.plano' é um conjunto de várias linhas",
        engine=False,
        catalog_only=CATALOG_ONLY_CROSS_DOCUMENT,
    ),
    Mutation(
        "derivado-field-conjunto-desconhecido",
        "o conjunto é do contrato do documento alcançado",
        lambda b: derived(b, "mesmaRaiz")["yields"].update({"field": "declarante.cnpj8"}),
        "o contrato de 'zz.fixture.plano' não declara o conjunto 'declarante'",
        engine=False,
        catalog_only=CATALOG_ONLY_CROSS_DOCUMENT,
    ),
    Mutation(
        "derivado-field-campo-desconhecido",
        "o campo é do conjunto do documento alcançado",
        lambda b: derived(b, "mesmaRaiz")["yields"].update({"field": "institution.raiz"}),
        "'institution' de 'zz.fixture.plano' não declara o campo 'raiz'",
        engine=False,
        catalog_only=CATALOG_ONLY_CROSS_DOCUMENT,
    ),

    # --------------------------------------------------------------- avisos (warnWhen)
    Mutation(
        "aviso-nao-lista",
        "warnWhen é a lista dos avisos",
        lambda b: b[SPLIT]["contract"].update({"warnWhen": {"id": "x"}}),
        "warnWhen é {'id': 'x'}; warnWhen é a lista",
        engine=True,
    ),
    Mutation(
        "aviso-nao-mapeamento",
        "um aviso é id, message e uma condição",
        lambda b: b[SPLIT]["contract"]["warnWhen"].__setitem__(0, "sem-semestral"),
        "warnWhen[0] é 'sem-semestral'; um aviso é um mapeamento",
        engine=True,
    ),
    Mutation(
        "aviso-chave-desconhecida",
        "um aviso nunca bloqueia: severity não é da gramática",
        lambda b: warning(b, 0).update({"severity": "warning"}),
        "warnWhen[0] declara ['severity'], que o motor não conhece",
        engine=True,
    ),
    Mutation(
        "aviso-sem-id",
        "o aviso é reportado pelo id",
        lambda b: warning(b, 0).pop("id"),
        "warnWhen[0].id está em branco",
        engine=True,
    ),
    Mutation(
        "aviso-id-fora-da-grafia",
        "o id tem letras minúsculas, dígitos e hífens",
        lambda b: warning(b, 0).update({"id": "Sem_Semestral"}),
        "warnWhen[0].id é 'Sem_Semestral'; um id de aviso tem letras minúsculas",
        engine=True,
    ),
    Mutation(
        "aviso-id-repetido",
        "dois avisos com um id não se distinguem",
        lambda b: warning(b, 1).update({"id": "sem-semestral"}),
        "warnWhen[1].id é 'sem-semestral', que um aviso anterior já é",
        engine=True,
    ),
    Mutation(
        "aviso-sem-mensagem",
        "a mensagem é a frase que a pessoa lê",
        lambda b: warning(b, 0).update({"message": "  "}),
        "warnWhen[0].message está em branco",
        engine=True,
    ),
    Mutation(
        "aviso-mensagem-de-duas-linhas",
        "a mensagem é uma linha, mostrada ao lado da geração",
        lambda b: warning(b, 0).update({"message": "Uma linha.\nOutra linha."}),
        "warnWhen[0].message tem mais de uma linha",
        engine=True,
    ),
    Mutation(
        "aviso-mensagem-longa",
        "a mensagem tem no máximo 300 caracteres",
        lambda b: warning(b, 0).update({"message": "x" * 301}),
        "warnWhen[0].message tem 301 caracteres",
        engine=True,
    ),
    Mutation(
        "aviso-sem-condicao",
        "um aviso sem condição não diz quando sai",
        lambda b: warning(b, 0).pop("noFiling"),
        "warnWhen[0] declara 0 de noFiling, filing e hasRows",
        engine=True,
    ),
    Mutation(
        "aviso-duas-condicoes",
        "um aviso declara exatamente uma condição",
        lambda b: warning(b, 0).update({"hasRows": {"set": "contaSemTitular"}}),
        "warnWhen[0] declara 2 de noFiling, filing e hasRows",
        engine=True,
    ),
    Mutation(
        "aviso-condicao-nao-mapeamento",
        "o alcance é um mapeamento de documento, período e resultado",
        lambda b: warning(b, 0).update({"noFiling": "zz.fixture.semestral"}),
        "warnWhen[0].noFiling é 'zz.fixture.semestral'; noFiling é um mapeamento",
        engine=True,
    ),
    Mutation(
        "aviso-alcance-com-yields",
        "um aviso não deriva valor: yields não é do alcance dele",
        lambda b: warning(b, 0)["noFiling"].update({"yields": {"exists": "1"}}),
        "warnWhen[0].noFiling declara ['yields'], que o motor não conhece",
        engine=True,
    ),
    Mutation(
        "aviso-alcance-result-desconhecido",
        "o alcance do aviso é julgado pelo conferidor do parâmetro derivado",
        lambda b: warning(b, 1)["filing"].update({"result": "final"}),
        "warnWhen[1].filing.result é 'final'; é accepted",
        engine=True,
    ),
    Mutation(
        "aviso-alcance-fallback-com-approved",
        "result approved já conta as aprovadas",
        lambda b: warning(b, 1)["filing"].update({"result": "approved"}),
        "warnWhen[1].filing.fallback é declarado com result approved",
        engine=True,
    ),
    Mutation(
        "aviso-alcance-covering-nao-periodo",
        "a remessa não tem período",
        lambda b: warning(b, 0)["noFiling"].update({"covering": "tipoRemessa"}),
        "warnWhen[0].noFiling.covering nomeia 'tipoRemessa', do tipo 'string'",
        engine=True,
    ),
    Mutation(
        "aviso-alcance-covering-nao-parametro",
        "o período é de um parâmetro deste contrato",
        lambda b: warning(b, 0)["noFiling"].update({"covering": "semestre"}),
        "warnWhen[0].noFiling.covering nomeia 'semestre', que não é parâmetro deste contrato",
        engine=True,
    ),
    Mutation(
        "aviso-documento-desconhecido",
        "um id que o catálogo não tem nunca terá entrega",
        lambda b: warning(b, 0)["noFiling"].update({"document": "zz.fixture.abertura"}),
        "warnWhen[0].noFiling.document é 'zz.fixture.abertura', que não é id de documento do catalog.yaml",
        engine=False,
        catalog_only=CATALOG_ONLY_CROSS_DOCUMENT,
    ),
    Mutation(
        "aviso-linhas-conjunto-desconhecido",
        "o aviso é sobre as linhas de um conjunto declarado",
        lambda b: warning(b, 2)["hasRows"].update({"set": "semTitular"}),
        "warnWhen[2].hasRows.set nomeia 'semTitular', que não é conjunto deste contrato",
        engine=True,
    ),
    Mutation(
        "aviso-linhas-sem-grao",
        "o aviso conta as linhas pelo grão",
        lambda b: dataset(b[SPLIT]["contract"], "contaSemTitular").pop("grain"),
        "warnWhen[2].hasRows.set nomeia 'contaSemTitular', que não declara grain",
        engine=True,
    ),
    Mutation(
        "aviso-linhas-do-conjunto-dividido",
        "as linhas do dividido são de cada entrega filha, não da geração",
        lambda b: warning(b, 2)["hasRows"].update({"set": "pessoa", "show": "nome"}),
        "warnWhen[2].hasRows.set nomeia 'pessoa', o conjunto dividido",
        engine=True,
    ),
    Mutation(
        "aviso-linhas-pendurado-no-dividido",
        "as linhas de um conjunto pendurado no dividido são cortadas com as dele",
        lambda b: warning(b, 2)["hasRows"].update({"set": "conta", "show": "numero"}),
        "warnWhen[2].hasRows.set nomeia 'conta', que pende do conjunto dividido 'pessoa'",
        engine=True,
    ),
    Mutation(
        "aviso-linhas-show-desconhecido",
        "o aviso lista os valores de um campo do conjunto",
        lambda b: warning(b, 2)["hasRows"].update({"show": "alias"}),
        "warnWhen[2].hasRows.show nomeia 'alias', que não é campo de 'contaSemTitular'",
        engine=True,
    ),
    Mutation(
        "aviso-linhas-chave-desconhecida",
        "hasRows é set e show",
        lambda b: warning(b, 2)["hasRows"].update({"where": {"field": "numero"}}),
        "warnWhen[2].hasRows declara ['where'], que o motor não conhece",
        engine=True,
    ),
    # ------------------------------------------- o que uma exclusão exclui (filing.excludes)
    Mutation(
        "exclui-nao-mapeamento",
        "excludes é um mapeamento de parameter e documents",
        lambda b: b[EXCLUSAO]["contract"]["filing"].update({"excludes": "zz.fixture.split"}),
        "filing.excludes é 'zz.fixture.split'; excludes é um mapeamento de parameter e documents",
        engine=True,
    ),
    Mutation(
        "exclui-chave-desconhecida",
        "excludes é parameter e documents",
        lambda b: exclusion_excludes(b).update({"reason": "x"}),
        "filing.excludes declara 'reason', que o motor não conhece",
        engine=True,
    ),
    Mutation(
        "exclui-sem-parametro",
        "sem o parâmetro, o recibo da entrega excluída não vai a lugar nenhum",
        lambda b: exclusion_excludes(b).pop("parameter"),
        "filing.excludes.parameter é None; parameter é obrigatório em excludes",
        engine=True,
    ),
    Mutation(
        "exclui-parametro-desconhecido",
        "um parâmetro que o contrato não declara nunca tem valor",
        lambda b: exclusion_excludes(b).update({"parameter": "numeroRecibo"}),
        "filing.excludes.parameter nomeia 'numeroRecibo', que não é parâmetro deste contrato",
        engine=True,
    ),
    Mutation(
        "exclui-parametro-nao-texto",
        "o recibo é um texto; num inteiro os zeros à esquerda se perderiam",
        lambda b: (parameter(b[EXCLUSAO]["contract"], "recibo").update({"type": "integer"}),
                   parameter(b[EXCLUSAO]["contract"], "recibo").pop("pattern")),
        "filing.excludes.parameter nomeia 'recibo', do tipo 'integer'",
        engine=True,
    ),
    Mutation(
        "exclui-parametro-da-remessa",
        "a remessa diz qual entrega do período esta é, não o recibo excluído",
        lambda b: with_remittance(b) and exclusion_excludes(b).update({"parameter": "tipo"}),
        "filing.excludes.parameter nomeia 'tipo', o parâmetro da remessa",
        engine=True,
    ),
    Mutation(
        "exclui-parametro-da-referencia",
        "a referência carrega o que uma substituição substitui, não o que a exclusão exclui",
        lambda b: with_remittance(b, reference="anterior") and exclusion_excludes(b).update({"parameter": "anterior"}),
        "filing.excludes.parameter nomeia 'anterior', a referência da remessa",
        engine=True,
    ),
    Mutation(
        "exclui-sem-periodo",
        "o recibo faz o período: sem período, toda exclusão seria a mesma entrega",
        lambda b: b[EXCLUSAO]["contract"]["filing"].update({"period": []}),
        "filing.excludes.parameter nomeia 'recibo', e filing.period é []",
        engine=True,
    ),
    Mutation(
        "exclui-parametro-fora-do-periodo",
        "com o recibo fora do período, a segunda exclusão substituiria a primeira",
        lambda b: b[EXCLUSAO]["contract"]["parameters"].append(
            {"name": "mes", "type": "month", "required": True, "description": "Mês."})
        or b[EXCLUSAO]["contract"]["filing"].update({"period": ["mes"]}),
        "filing.excludes.parameter nomeia 'recibo', que filing.period deixa de fora",
        engine=True,
    ),
    Mutation(
        "exclui-sem-documentos",
        "uma exclusão nomeia os documentos cujas entregas ela pode excluir",
        lambda b: exclusion_excludes(b).pop("documents"),
        "filing.excludes.documents não nomeia documento nenhum",
        engine=True,
    ),
    Mutation(
        "exclui-documentos-vazio",
        "uma lista vazia é o mesmo que nenhum documento",
        lambda b: exclusion_excludes(b).update({"documents": []}),
        "filing.excludes.documents não nomeia documento nenhum",
        engine=True,
    ),
    Mutation(
        "exclui-documentos-nao-lista",
        "documents é a lista dos documentos",
        lambda b: exclusion_excludes(b).update({"documents": {"id": "zz.fixture.split"}}),
        "documents é a lista dos documentos cujas entregas este documento pode excluir",
        engine=True,
    ),
    Mutation(
        "exclui-documento-em-branco",
        "um nome vazio não é documento nenhum",
        lambda b: exclusion_excludes(b)["documents"].append(""),
        "filing.excludes.documents lista um nome vazio",
        engine=True,
    ),
    Mutation(
        "exclui-documento-repetido",
        "o mesmo documento duas vezes é um descuido",
        lambda b: exclusion_excludes(b)["documents"].append("zz.fixture.split"),
        "filing.excludes.documents nomeia 'zz.fixture.split' duas vezes",
        engine=True,
    ),
    Mutation(
        "exclui-o-proprio-documento",
        "uma exclusão exclui as entregas de OUTRO documento",
        lambda b: exclusion_excludes(b)["documents"].append("zz.fixture.exclusao"),
        "nomeia 'zz.fixture.exclusao', o próprio documento deste contrato",
        engine=True,
    ),
    Mutation(
        "exclui-documento-desconhecido",
        "regra do catálogo: o id nomeado existe no catalog.yaml",
        lambda b: exclusion_excludes(b).update({"documents": ["zz.fixture.mensal"]}),
        "filing.excludes.documents nomeia 'zz.fixture.mensal', que não é id de documento do catalog.yaml",
        engine=False,
        catalog_only=CATALOG_ONLY_CROSS_DOCUMENT,
    ),
    Mutation(
        "exclui-documento-dividido",
        "uma exclusão é uma entrega por recibo excluído, então é entregue inteira",
        lambda b: (b[SPLIT]["contract"]["parameters"].append(
                       {"name": "recibo", "type": "string", "required": False, "pattern": "[0-9]{3}",
                        "description": "Recibo excluído."}),
                   b[SPLIT]["contract"]["filing"].update(
                       {"period": ["mes", "recibo"],
                        "excludes": {"parameter": "recibo", "documents": ["zz.fixture.plano"]}})),
        "filing.excludes num documento dividido por 'pessoa'",
        engine=True,
    ),
    # ------------------------------------------- escrever valores (transform.setUnless)
    Mutation(
        "setunless-com-where",
        "as condições já dizem em quais linhas os campos são escritos",
        lambda b: rule(b[SPLIT]["contract"], "saldo-sem-limite").update({"where": {"field": "titular", "equals": "x"}}),
        "declara where numa regra setUnless",
        engine=True,
    ),
    Mutation(
        "setunless-com-severity",
        "escrever valores é uma transformação, e uma transformação não falha",
        lambda b: rule(b[SPLIT]["contract"], "saldo-sem-limite").update({"severity": "error"}),
        "regra 'saldo-sem-limite' é uma transformação e declara severity",
        engine=True,
    ),
    Mutation(
        "setunless-em-conjunto-fechado",
        "as linhas de um conjunto fechado são do catálogo; nenhuma regra as escreve",
        lambda b: dataset(b[SPLIT]["contract"], "conta").update(
            {"rowSet": {"from": "contas.yaml", "key": "numero"}}),
        "escreve campos de 'conta', um conjunto fechado",
        engine=True,
    ),
    Mutation(
        "setunless-nao-mapeamento",
        "setUnless é um mapeamento com set e anyOf",
        lambda b: rule(b[SPLIT]["contract"], "saldo-sem-limite")["transform"].update({"setUnless": ["saldo"]}),
        "setUnless é ['saldo']; setUnless é um mapeamento com set",
        engine=True,
    ),
    Mutation(
        "setunless-chave-desconhecida",
        "allOf não é da gramática: uma linha é poupada quando QUALQUER condição vale",
        lambda b: set_unless(b).update({"allOf": []}),
        "setUnless declara ['allOf']; setUnless é set e anyOf",
        engine=True,
    ),
    Mutation(
        "setunless-sem-condicao",
        "uma regra sem condição escreveria os campos em toda linha",
        lambda b: set_unless(b)["anyOf"].clear(),
        "setUnless.anyOf não lista condição nenhuma; os campos são escritos",
        engine=True,
    ),
    Mutation(
        "setunless-anyof-nao-lista",
        "anyOf é a lista das condições",
        lambda b: set_unless(b).update({"anyOf": {"field": {"name": "encerramento", "present": True}}}),
        "anyOf lista as condições que poupam uma linha",
        engine=True,
    ),
    Mutation(
        "setunless-has-rows",
        "um valor escrito não depende de linhas que uma regra seguinte ainda pode descartar",
        lambda b: rule(b[SPLIT]["contract"], "saldo-sem-limite").update({"appliesTo": "pessoa"})
        or set_unless(b).update({"set": {"nome": "x"}, "anyOf": [{"hasRows": "conta"}]}),
        "setUnless.anyOf[0] é hasRows, que lê linhas que uma regra seguinte ainda pode descartar",
        engine=True,
    ),
    Mutation(
        "setunless-condicao-de-keep",
        "as condições são conferidas como as de keepWhen",
        lambda b: set_unless(b)["anyOf"][0]["parameter"].update({"name": "competencia"}),
        "setUnless.anyOf[0].parameter nomeia o parâmetro 'competencia', que o contrato não declara",
        engine=True,
    ),
    Mutation(
        "setunless-condicao-le-campo-desconhecido",
        "um campo que o conjunto não declara nunca está escrito",
        lambda b: set_unless(b)["anyOf"][1]["field"].update({"name": "fechamento"}),
        "regra 'saldo-sem-limite' lê o campo 'fechamento', que 'conta' não declara",
        engine=True,
    ),
    Mutation(
        "setunless-sem-set",
        "uma regra que não escreve campo nenhum não faz nada",
        lambda b: set_unless(b).pop("set"),
        "setUnless.set não escreve campo nenhum",
        engine=True,
    ),
    Mutation(
        "setunless-set-vazio",
        "um set vazio é o mesmo que nenhum",
        lambda b: set_unless(b).update({"set": {}}),
        "setUnless.set não escreve campo nenhum",
        engine=True,
    ),
    Mutation(
        "setunless-set-nao-mapeamento",
        "set liga cada campo ao seu valor",
        lambda b: set_unless(b).update({"set": ["saldo"]}),
        "setUnless.set é ['saldo']; set é um mapeamento de cada campo ao valor",
        engine=True,
    ),
    Mutation(
        "setunless-valor-ausente",
        "um campo sem valor não diz o que escrever; o branco se escreve \"\"",
        lambda b: set_unless(b)["set"].update({"saldo": None}),
        "setUnless.set.saldo não escreve valor",
        engine=True,
    ),
    Mutation(
        "setunless-valor-nao-escalar",
        "um valor é um texto, não uma lista",
        lambda b: set_unless(b)["set"].update({"saldo": ["0"]}),
        "setUnless.set.saldo não é um valor só",
        engine=True,
    ),
    Mutation(
        "setunless-campo-desconhecido",
        "um campo que o conjunto não declara não vai a lugar nenhum",
        lambda b: set_unless(b)["set"].update({"saldoFinal": "0"}),
        "escreve 'conta.saldoFinal', um campo que o conjunto não declara",
        engine=True,
    ),
    Mutation(
        "setunless-campo-gerado",
        "o motor gera o valor depois das transformações e o sobrescreveria",
        lambda b: rule(b[SPLIT]["contract"], "saldo-sem-limite").update({"appliesTo": "pessoa"})
        or set_unless(b).update({"set": {"eventId": "0"},
                                  "anyOf": [{"parameter": {"name": "mes", "part": "month", "in": ["12"]}}]}),
        "escreve 'pessoa.eventId', que o motor gera depois das transformações",
        engine=True,
    ),
    Mutation(
        "setunless-campo-derivado",
        "o motor corta o campo de outro ao popular as linhas",
        lambda b: dataset(b[SPLIT]["contract"], "conta")["fields"].append(
            {"name": "raiz", "type": "string", "length": 3, "required": False, "prefixOf": "numero",
             "description": "Raiz do número."})
        or set_unless(b)["set"].update({"raiz": "000"}),
        "escreve 'conta.raiz', que o motor corta de 'numero'",
        engine=True,
    ),
    Mutation(
        "setunless-campo-do-grao",
        "um valor só em muitas linhas faria das linhas que o grão distingue uma linha só",
        lambda b: set_unless(b)["set"].update({"numero": "0"}),
        "escreve 'conta.numero', um campo do grão do conjunto",
        engine=True,
    ),
    Mutation(
        "setunless-obrigatorio-em-branco",
        "um campo obrigatório nunca é escrito em branco",
        lambda b: set_unless(b)["set"].update({"saldo": ""}),
        "escreve 'conta.saldo' em branco, e o campo é obrigatório",
        engine=True,
    ),
    Mutation(
        "setunless-valor-fora-do-tipo",
        "um decimal escreve um número",
        lambda b: set_unless(b)["set"].update({"saldo": "zero"}),
        "escreve 'zero', que o campo 'conta.saldo' recusa: é decimal",
        engine=True,
    ),
    Mutation(
        "setunless-valor-fora-do-domain",
        "o domain do campo recusaria o valor em toda linha escrita",
        lambda b: set_unless(b)["set"].update({"tipoTitular": "3"}),
        "escreve '3', que o campo 'conta.tipoTitular' recusa: permite só",
        engine=True,
    ),
    Mutation(
        "setunless-valor-fora-do-formato",
        "o format.pattern recusaria o texto escrito em toda linha",
        lambda b: set_unless(b)["set"].update({"saldo": "12345678901234567890"}),
        "que o campo 'conta.saldo' recusa: o format.pattern",
        engine=True,
    ),
    # ------------------------------------------------------------------ gêmeos
    Mutation(
        "gemeos-op-so-no-original",
        "uma propriedade de campo do Op muda só no 3040, e o 3042 deixa de repeti-lo",
        lambda b: _with_twins(b, lambda t: _original_op(t)["fields"][2].update(pattern="^[0-9]{5}$")),
        "o conjunto 'Op' difere",
    ),
    Mutation(
        "gemeos-atributo-so-no-original",
        "a linha <Op do template do 3040 ganha um atributo que o 3042 não escreve",
        lambda b: _with_twins(b, lambda t: _mutate_template(
            t, ORIGINAL, '<Op IPOC="{{ op.contract_id }}"', '<Op IPOC="{{ op.contract_id }}" Seg="{{ cli.Seg }}"')),
        "o bloco <Op> do template não repete",
    ),
    Mutation(
        "gemeos-acao-nao-e-o-ultimo",
        "TipoAcao deixa de ser o último campo do Cli do 3042",
        lambda b: _with_twins(b, lambda t: _twin_cli(t)["fields"].insert(0, _twin_cli(t)["fields"].pop())),
        "o campo TipoAcao tem de ser o último",
    ),
    Mutation(
        "gemeos-cli-nao-vazio-no-gemeo",
        "o Cli do 3042 volta a recusar a leitura vazia, e a correção deixaria de apagar no BACEN",
        lambda b: _with_twins(b, lambda t: _twin_cli(t).update(nonEmpty=True)),
        "não pode declarar nonEmpty",
    ),
    Mutation(
        "gemeos-conjunto-falta-no-gemeo",
        "o 3040 ganha um conjunto e o 3042 não, e cada alteração apagaria esses dados no BACEN",
        lambda b: _with_twins(b, lambda t: t[TWIN]["contract"]["datasets"].pop()),
        "falta o conjunto 'Op'",
    ),
    Mutation(
        "gemeos-conjunto-so-no-gemeo",
        "o 3042 ganha um conjunto que o 3040 não tem",
        lambda b: _with_twins(b, lambda t: t[TWIN]["contract"]["datasets"].append(
            {"name": "Extra", "description": "Sobra.", "grain": "singleton", "fields": []})),
        "o conjunto 'Extra' não existe",
    ),
    Mutation(
        "gemeos-cli-so-no-original",
        "a linha <Cli do 3040 ganha um atributo que o 3042 não escreve",
        lambda b: _with_twins(b, lambda t: _mutate_template(
            t, ORIGINAL, '<Cli Cd="{{ cli.holder_id }}"', '<Cli Cd="{{ cli.holder_id }}" X="{{ cli.Seg }}"')),
        "a linha <Cli do template não repete",
    ),
    Mutation(
        "gemeos-original-sem-linha-cli",
        "o template do 3040 perde a linha <Cli que a conferência compara",
        lambda b: _with_twins(b, lambda t: _mutate_template(t, ORIGINAL, "<Cli ", "<Cliente ")),
        "o template não tem a linha <Cli",
    ),
    Mutation(
        "gemeos-consulta-so-no-gemeo",
        "o binding de referência do 3042 lê uma consulta que o do 3040 não lê, e a leitura atual deixa de ser a do 3040",
        lambda b: _with_twins(b, lambda t: t[TWIN]["binding"]["queries"][1].update(table="outra")),
        "as consultas do binding de referência diferem",
    ),
    Mutation(
        "gemeos-mapeamento-so-no-original",
        "o binding de referência do 3040 lê o Mod de outra coluna e o do 3042 segue na antiga",
        lambda b: _with_twins(b, lambda t: t[ORIGINAL]["binding"]["datasets"]["Op"]["fields"]["Mod"].update(column="outra")),
        "o mapeamento dos conjuntos do binding de referência difere",
    ),

    # ----------------------------------- origem de um campo: as regras da carga do motor
    Mutation(
        "binding-whenblank-vazio",
        "um marcador de nada é o vazio que ele existe para trocar",
        lambda b: _saldos_codigo(b).update({"whenBlank": ""}),
        "saldos.codigo.whenBlank está vazio",
        engine=True,
    ),
    Mutation(
        "binding-whenblank-so-espacos",
        "o motor apara o marcador: um texto só de espaços também é nada",
        lambda b: _saldos_codigo(b).update({"whenBlank": "   "}),
        "saldos.codigo.whenBlank está vazio",
        engine=True,
    ),
    Mutation(
        "binding-whenblank-e-mapa",
        "o marcador é um texto, e um mapa não é",
        lambda b: _saldos_codigo(b).update({"whenBlank": {"a": 1}}),
        "saldos.codigo.whenBlank é {'a': 1}; é um texto",
        engine=True,
    ),
    Mutation(
        "binding-whenblank-em-constante",
        "uma constante nunca é vazia, e o marcador não mudaria nada num binding que parece mudar",
        lambda b: _saldos_codigo(b).update({"from": "constant", "value": "X", "whenBlank": "-"}),
        "saldos.codigo.whenBlank está num campo que vem de 'constant'",
        engine=True,
    ),
    Mutation(
        "binding-whenblank-que-o-campo-recusa",
        "o marcador é escrito na linha como digitado: o tipo do campo o recusa ao salvar o mapeamento",
        lambda b: b[PLANO]["binding"]["datasets"]["saldos"]["fields"]["valor"].update({"whenBlank": "-"}),
        "saldos.valor.whenBlank escreve '-', que o campo 'saldos.valor' recusa: é decimal",
        engine=True,
    ),
    Mutation(
        "binding-caso-de-classe-whenblank-que-o-campo-recusa",
        "o caminho gêmeo: o marcador do caso de byRowClass também é conferido pelo campo (decimal)",
        lambda b: _classe_valor(b, 0).update({"whenBlank": "-"}),
        "linhas.valor.byRowClass[0].whenBlank escreve '-', que o campo 'linhas.valor' recusa: é decimal",
        engine=True,
    ),
    Mutation(
        "binding-whenblank-ao-lado-de-pendingreason",
        "um vazio não abre uma lacuna para a pessoa e é escrito como valor ao mesmo tempo",
        lambda b: _saldos_codigo(b).update({"whenBlank": "-", "pendingReason": "a entidade informa"}),
        "saldos.codigo.whenBlank está ao lado de pendingReason",
        engine=True,
    ),
    Mutation(
        "binding-caso-de-classe-whenblank-vazio",
        "o caminho gêmeo do campo: o caso de byRowClass lê a origem pela mesma regra",
        lambda b: _classe_valor(b, 0).update({"whenBlank": ""}),
        "linhas.valor.byRowClass[0].whenBlank está vazio",
        engine=True,
    ),
    Mutation(
        "binding-caso-de-classe-whenblank-em-manual",
        "o caminho gêmeo: só um valor lido de consulta pode vir vazio",
        lambda b: _classe_valor(b, 1).update({"whenBlank": "-"}),
        "linhas.valor.byRowClass[1].whenBlank está num campo que vem de 'manual'",
        engine=True,
    ),
    Mutation(
        "binding-whenblank-que-o-normalize-apaga",
        "o marcador passa pelo normalize antes das conferências do campo: o '-' de um campo de dígitos sai vazio",
        lambda b: _saldos_codigo(b).update({"whenBlank": "-"}),
        "saldos.codigo.whenBlank escreve '-', que o campo 'saldos.codigo' recusa: o pattern",
        engine=True,
    ),
    Mutation(
        "binding-whenblank-obrigatorio-sem-nada-depois-do-normalize",
        "sem pattern que o recuse, o marcador que o normalize apaga deixaria vazia a posição de um campo obrigatório",
        lambda b: (field(b[PLANO]["contract"], "saldos", "codigo").pop("pattern"),
                   _saldos_codigo(b).update({"whenBlank": "-"})),
        "o campo é obrigatório e o marcador não deixa nada depois do normalize",
        engine=True,
    ),
    Mutation(
        "binding-whenblank-numero-que-o-campo-recusa",
        "o motor lê o marcador pelo texto escrito: `0` é o texto \"0\", que o pattern de dez dígitos recusa",
        lambda b: _saldos_codigo(b).update({"whenBlank": 0}),
        "saldos.codigo.whenBlank escreve '0', que o campo 'saldos.codigo' recusa: o pattern",
        engine=True,
    ),
    Mutation(
        "binding-whenblank-booleano-que-o-campo-recusa",
        "`true` sem aspas é o texto \"true\" para o motor, e um campo decimal o recusa",
        lambda b: b[PLANO]["binding"]["datasets"]["saldos"]["fields"]["valor"].update({"whenBlank": True}),
        "saldos.valor.whenBlank escreve 'true', que o campo 'saldos.valor' recusa: é decimal",
        engine=True,
    ),
    Mutation(
        "binding-caso-de-classe-whenblank-booleano-que-o-campo-recusa",
        "o caminho gêmeo: o caso de byRowClass também lê o marcador pelo texto escrito",
        lambda b: _classe_valor(b, 0).update({"whenBlank": True}),
        "linhas.valor.byRowClass[0].whenBlank escreve 'true', que o campo 'linhas.valor' recusa: é decimal",
        engine=True,
    ),
    Mutation(
        "binding-fonte-adicional-whenblank-vazio",
        "o motor lê o `also` pelo mesmo leitor do conjunto: o marcador vazio de uma fonte adicional é o vazio que ele troca",
        lambda b: _plano_also(b)["naturezaRegistrada"].update({"whenBlank": ""}),
        "saldos.also[1].naturezaRegistrada.whenBlank está vazio",
        engine=True,
    ),
    Mutation(
        "binding-fonte-adicional-whenblank-que-o-campo-recusa",
        "o marcador de uma fonte adicional é escrito na linha como digitado: o tipo do campo o recusa ao salvar",
        lambda b: _plano_also(b)["valor"].update({"whenBlank": "-"}),
        "saldos.also[1].valor.whenBlank escreve '-', que o campo 'saldos.valor' recusa: é decimal",
        engine=True,
    ),
    Mutation(
        "binding-fonte-adicional-constante-sem-valor",
        "uma constante sem valor numa fonte adicional não escreve nada e não avisa",
        lambda b: _plano_also(b).update({"naturezaRegistrada": {"from": "constant", "value": ""}}),
        "saldos.also[1].naturezaRegistrada é uma constante sem valor",
        engine=True,
    ),
    Mutation(
        "binding-fonte-adicional-chave-desconhecida",
        "uma chave que o motor não lê numa fonte adicional é uma regra que o autor crê aplicada",
        lambda b: _plano_also(b)["codigo"].update({"quandoVazio": "-"}),
        "saldos.also[1].codigo declara 'quandoVazio', que a origem de um campo não tem",
        engine=True,
    ),
    Mutation(
        "binding-fonte-adicional-origem-desconhecida",
        "o motor lê toda fonte pelo mesmo leitor: um `from` que não é uma origem recusa numa fonte adicional como no conjunto",
        lambda b: _plano_also(b)["codigo"].update({"from": "bogus"}),
        "saldos.also[1].codigo resolve por 'bogus'; use query, constant, parameter, manual, rowSet ou byRowClass",
        engine=True,
    ),
    Mutation(
        "binding-fonte-adicional-classe-vazia",
        "um byRowClass vazio numa fonte adicional não declara de onde vem o valor: o motor o recusa como no conjunto",
        lambda b: _plano_also(b).update({"codigo": {"byRowClass": []}}),
        "saldos.also[1].codigo.byRowClass está vazio",
        engine=True,
    ),
    Mutation(
        "binding-fonte-adicional-caso-de-classe-sem-quando",
        "um caso de byRowClass sem `when` de uma fonte adicional casaria toda linha com todo caso",
        lambda b: _plano_also(b).update({"codigo": {"byRowClass": [{"from": "constant", "value": "x"}]}}),
        "saldos.also[1].codigo.byRowClass[0] sem `when`",
        engine=True,
    ),
    Mutation(
        "binding-fonte-adicional-origem-em-texto-simples",
        "a origem de um campo é um mapa em toda fonte: um texto simples numa fonte adicional não diz de onde vem o valor",
        lambda b: _plano_also(b).update({"codigo": "x"}),
        "saldos.also[1].codigo é 'x'; a origem de um campo é um mapa",
        engine=True,
    ),
    Mutation(
        "binding-campo-chave-desconhecida",
        "uma chave que o motor não lê é uma regra que o autor crê aplicada",
        lambda b: _saldos_codigo(b).update({"quandoVazio": "-"}),
        "saldos.codigo declara 'quandoVazio', que a origem de um campo não tem",
        engine=True,
    ),
    Mutation(
        "binding-caso-de-classe-chave-desconhecida",
        "o caso de byRowClass recusa a chave desconhecida como o campo",
        lambda b: _classe_valor(b, 0).update({"quandoVazio": "-"}),
        "linhas.valor.byRowClass[0] declara 'quandoVazio', que a origem de um campo não tem",
        engine=True,
    ),
    Mutation(
        "binding-constante-sem-valor",
        "uma constante sem valor não escreve nada e não avisa",
        lambda b: _saldos_codigo(b).update({"from": "constant", "value": ""}),
        "saldos.codigo é uma constante sem valor",
        engine=True,
    ),
    Mutation(
        "binding-constante-sem-chave-value",
        "sem a chave value é o mesmo vazio: o motor lê o ausente como texto vazio",
        lambda b: _saldos_codigo(b).update({"from": "constant"}),
        "saldos.codigo é uma constante sem valor",
        engine=True,
    ),
    Mutation(
        "binding-caso-de-classe-constante-sem-valor",
        "o caminho gêmeo da constante: o caso de byRowClass não a deixa vazia",
        lambda b: _classe_valor(b, 1).update({"from": "constant", "value": ""}),
        "linhas.valor.byRowClass[1] é uma constante sem valor",
        engine=True,
    ),
    Mutation(
        "binding-resposta-de-case-constante-vazia",
        "a resposta {constant: ''} de um case escreve vazio no lugar de um valor decidido",
        lambda b: query(b[PLANO]["binding"], "saldos_por_rubrica")["compute"][0]["case"]["when"].update(
            {"+": {"constant": ""}}),
        "when '+' de 'valor_no_razao' responde com um valor vazio",
        engine=True,
    ),
    Mutation(
        "binding-resposta-de-case-coluna-vazia",
        "o motor recusa a resposta vazia seja qual for a chave: coluna e negate também",
        lambda b: query(b[PLANO]["binding"], "saldos_por_rubrica")["compute"][0]["case"]["when"].update(
            {"-": {"negate": ""}}),
        "when '-' de 'valor_no_razao' responde com um valor vazio",
        engine=True,
    ),
    Mutation(
        "binding-resposta-de-case-e-mapa",
        "a resposta é um texto: um mapa dentro dela o motor recusa",
        lambda b: query(b[PLANO]["binding"], "saldos_por_rubrica")["compute"][0]["case"]["when"].update(
            {"+": {"constant": {"a": 1}}}),
        "when '+' de 'valor_no_razao' responde com {'a': 1}",
        engine=True,
    ),

    # ------------------------------------ binding de referência x versão do contrato
    Mutation(
        "binding-contractversion-diverge",
        "o binding de referência fica numa versão que o contrato já deixou",
        lambda b: b[PLANO]["binding"].update({"contractVersion": "0.9.0"}),
        "contractVersion '0.9.0' difere da versão do contrato '1.0.0'",
        engine=False,
        catalog_only="o motor só guarda o contractVersion do binding no plano; quem o compara com o contrato é a curadoria",
    ),
    Mutation(
        "binding-contractversion-ausente",
        "sem o contractVersion ninguém sabe contra que versão o exemplo foi escrito",
        lambda b: b[PLANO]["binding"].pop("contractVersion"),
        "não declara contractVersion",
        engine=False,
        catalog_only="o motor lê o contractVersion como opcional; o exemplo do catálogo o declara para o cliente saber a versão",
    ),
    Mutation(
        "binding-contractversion-e-mapa",
        "a versão é um texto, e um mapa não é",
        lambda b: b[PLANO]["binding"].update({"contractVersion": {"a": 1}}),
        "contractVersion é {'a': 1}; é a versão do contrato, escrita como texto",
        engine=True,
    ),
]


# Chaves que o validador lê e que NÃO pertencem ao contrato, por isso não são
# cobradas das fixturas de contrato. Cada grupo tem sua própria fixture, que a
# varredura de formas não percorre porque ela é sobre o contrato.
_NOT_CONTRACT_KEYS = {
    # binding.example.yaml
    "queries", "query", "join", "match", "from", "having", "derive", "parentMatch",
    "byRowClass", "generatable", "incompleteReason", "incompleteFields", "emptyReason",
    "manualOverrides", "columns", "aggregation", "aggregate", "dataSource", "column",
    "table", "source", "filters", "select", "groupBy", "lookup", "of", "as", "on",
    "accumulate", "rowKey", "compute", "case", "otherwise", "at", "calendar", "operator",
    "values", "parameter", "anyOf", "allOf", "sourceVersion", "digest", "civilDate",
    # o marcador do vazio de uma origem e a versão do contrato que o binding de referência mapeia
    "whenBlank", "contractVersion",
    # a gramática de binding das Fases 1–2: total corrido, medida, derivada, partição e estreitamento
    "running", "along", "span", "opening", "apply", "partition", "narrowBy", "fn", "also",
    # o texto livre que saiu da gramática: lido só para ser recusado
    "assert",
    "when", "value", "statedIn", "pendingReason", "measures", "contract", "institution",
    # catalog.yaml (`documents` e o `parameter` do binding também são chaves de
    # `filing.excludes` do contrato, que a fixture FECHADO declara; esta lista não as cobra)
    "documents", "path",
    # contas.yaml — o conjunto fechado
    "rows", "masked",
    # natureza.yaml — a tabela de naturezas do elenco
    "byPrefix", "sha256",
    # a grafia antiga do parâmetro múltiplo: lida só para ser recusada, nomeando `multiple`
    "list",
    # o calendário de dias úteis que o contrato anuncia (metadata.sourceOfTruth.calendar)
    "covers", "until",
    # tools/release-guard-exemptions.yaml — as isenções da guarda de versão (ReleasedVersions)
    "exemptions", "tags", "contentSha256",
}


# Uma chave de contrato é lowerCamelCase. O filtro tira o que a varredura da árvore
# sintática também encontra e não é chave nenhuma: o "\n" de um join, o "." de um
# split, o CATALOG_ROOT do ambiente.
_CONTRACT_KEY = re.compile(r"^[a-z][a-zA-Z0-9]*$")


def _keys_the_validator_reads() -> set[str]:
    """Toda chave literal que o validador consulta, lida da ÁRVORE SINTÁTICA.

    Pela árvore e não por expressão regular porque a regular via uma forma só —
    `.get("x")` com aspas duplas. Um `.get('x')`, um `contract["x"]`, e a
    conferência passava a afirmar menos do que diz afirmar, em silêncio. A árvore vê
    as três formas e, ao contrário da regular, não confunde prosa com código: esta
    mesma suíte tem um `["a"] in {"string"}` dentro de um comentário.

    A quarta forma é a porta das construções opcionais, `optional_at(onde, nó, "x")`:
    ela lê a chave por argumento, e sem esta linha `fileName`, `eventId` e `excludes`
    ficavam de fora. Uma chave que chega por variável de laço continua invisível; por
    isso o validador lê cada construção de `filing` pelo nome escrito, nunca num laço.
    """
    tree = ast.parse((TOOLS / "validate.py").read_text(encoding="utf-8"))
    keys: set[str] = set()

    for node in ast.walk(tree):
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and node.func.attr == "get" and node.args):
            keys.add(_literal(node.args[0]))

        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                and node.func.id == "optional_at" and len(node.args) >= 3):
            keys.add(_literal(node.args[2]))

        if isinstance(node, ast.Subscript):
            keys.add(_literal(node.slice))

        if isinstance(node, ast.Compare) and any(isinstance(o, (ast.In, ast.NotIn)) for o in node.ops):
            keys.add(_literal(node.left))

    return {key for key in keys if key and _CONTRACT_KEY.match(key)}


def _literal(node: ast.expr) -> str:
    """O texto de um nó constante, ou "" quando ele não é um."""
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else ""


def _collect_keys(node: object, out: set[str]) -> None:
    """Toda chave de mapeamento em qualquer profundidade."""
    if isinstance(node, dict):
        for key, value in node.items():
            out.add(str(key))
            _collect_keys(value, out)
    elif isinstance(node, list):
        for value in node:
            _collect_keys(value, out)


def _value_paths(node: object, prefix: str = "") -> Iterator[str]:
    """Todo caminho até um valor dentro do contrato, incluindo os aninhados."""
    if isinstance(node, dict):
        for key, value in node.items():
            here = f"{prefix}.{key}" if prefix else str(key)
            yield here
            yield from _value_paths(value, here)
    elif isinstance(node, list):
        for index, value in enumerate(node):
            here = f"{prefix}[{index}]"
            yield here
            yield from _value_paths(value, here)


def _set_at(root: dict, path: str, value: object) -> bool:
    """Escreve o valor no caminho, respondendo se conseguiu."""
    steps: list[object] = []

    for segment in path.split("."):
        while "[" in segment:
            head, _, rest = segment.partition("[")
            if head:
                steps.append(head)
            index, _, segment = rest.partition("]")
            steps.append(int(index))
        if segment:
            steps.append(segment)

    cursor: object = root

    try:
        for step in steps[:-1]:
            cursor = cursor[step]  # type: ignore[index]
        cursor[steps[-1]] = value  # type: ignore[index]
    except (KeyError, IndexError, TypeError):
        return False

    return True


def _rewrite_contract(root: Path, doc: str, data: dict) -> bool:
    """Reescreve só o contrato de um documento e o índice que deriva dele."""
    try:
        (root / doc / "contract.yaml").write_text(
            yaml.safe_dump(data[doc]["contract"], sort_keys=False, allow_unicode=True),
            encoding="utf-8")

        documents = [
            parts.get("indexEntry") or fixtures._index_entry(parts["contract"], path)
            for path, parts in data.items()
        ]
        (root / "catalog.yaml").write_text(
            yaml.safe_dump({"apiVersion": fixtures.APIV, "kind": "Catalog", "documents": documents},
                           sort_keys=False, allow_unicode=True),
            encoding="utf-8")
    except Exception:  # noqa: BLE001 — fixture não serializável não é o alvo da varredura
        return False

    return True


def _run_in_process(root: Path) -> str | None:
    """Roda o validador nesta mesma máquina virtual, devolvendo a exceção se houver.

    Aponta o ROOT do módulo para a árvore de fixtures — a mesma variável que
    CATALOG_ROOT define no executável — e chama main(). Devolve None quando a
    ferramenta terminou, tendo reprovado ou não; devolve o texto da exceção quando
    ela estourou.
    """
    previous = validate.ROOT
    validate.ROOT = root

    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            validate.main()
    except Exception as exc:  # noqa: BLE001 — apanhar QUALQUER estouro é o objetivo
        return f"{type(exc).__name__}: {exc}"
    finally:
        validate.ROOT = previous

    return None


def _run(root: Path) -> tuple[int, str]:
    env = dict(os.environ, CATALOG_ROOT=str(root))
    # Timeout porque a suíte roda no CI antes do validador e abre um processo por
    # mutação: sem ele, uma mudança que trave o validador prenderia o job até o
    # limite do runner, em vez de falhar nomeando a mutação culpada.
    try:
        proc = subprocess.run(
            [sys.executable, str(VALIDATE)], env=env, capture_output=True, text=True,
            check=False, timeout=60)
    except subprocess.TimeoutExpired:
        return 124, "a ferramenta não terminou em 60s"

    return proc.returncode, proc.stdout + proc.stderr


class ValidatorSuite(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.mkdtemp(prefix="catalog-fixtures-")

    @classmethod
    def tearDownClass(cls) -> None:
        shutil.rmtree(cls._tmp, ignore_errors=True)

    def _write(self, data: dict) -> Path:
        root = Path(tempfile.mkdtemp(dir=self._tmp)) / "catalog"
        root.mkdir()
        fixtures.write(root, data)
        return root

    def test_an_aggregate_that_joins_a_query_delivers_the_partner_columns(self) -> None:
        """O junte de consulta depois da agregação soma as colunas da parceira.

        Sem isso, mapear a coluna que a parceira traz reprovava um binding que o Reporter executa.
        Parceira de esquema cru (tabela, sem agregação) não tem conjunto conhecido: não se confere.
        """
        agregada = {"name": "a", "aggregate": {"groupBy": ["k"], "measures": [{"as": "m", "fn": "sum", "of": "x"}]}}
        parceira = {"name": "p", "aggregate": {"groupBy": ["j"], "measures": [{"as": "n", "fn": "sum", "of": "y"}]}}
        crua = {"name": "c", "dataSource": "d", "table": "t"}

        com_parceira = {**agregada, "join": [{"query": "p", "match": {"k": "j"}}]}
        self.assertEqual(
            {"k", "m", "j", "n"},
            validate.produced_columns(com_parceira, {"a": com_parceira, "p": parceira}))

        com_crua = {**agregada, "join": [{"query": "c", "match": {"k": "_id"}}]}
        self.assertIsNone(validate.produced_columns(com_crua, {"a": com_crua, "c": crua}))

    def test_a_document_inside_a_family_folder_is_checked(self) -> None:
        """`<país>/<regulador>/<família>/<documento>/` é um documento como os de três níveis.

        Os documentos do SIMBA vivem numa pasta da família (br/bcb/simba/agencias). Uma
        varredura de três níveis não os via: o índice os anunciava sem contrato, e nada
        do que o contrato declara era conferido. O `schema/` continua material de
        curadoria, mesmo quando traz um arquivo chamado contract.yaml.
        """
        familia = "zz/fixture/familia/plano"

        def with_family(broken: bool) -> dict:
            data = fixtures.bundle()
            parts = copy.deepcopy(data[PLANO])
            parts["contract"]["metadata"]["id"] = "zz.fixture.familia.plano"
            parts["binding"]["contract"] = "zz.fixture.familia.plano"
            if broken:
                dataset(parts["contract"], "saldos")["fields"][0]["type"] = "texto"
            data[familia] = parts
            return data

        root = self._write(with_family(broken=False))
        stray = root / PLANO / "schema" / "contract.yaml"
        stray.write_text(yaml.safe_dump({"metadata": {"id": "zz.fixture.rascunho"}}), encoding="utf-8")
        # Mais fundo que a pasta de família não é documento: o Reporter não o lê.
        deep = root / familia / "anexo" / "contract.yaml"
        deep.parent.mkdir(parents=True)
        deep.write_text(yaml.safe_dump({"metadata": {"id": "zz.fixture.fundo"}}), encoding="utf-8")
        code, out = _run(root)
        self.assertEqual(code, 0, f"o documento de quatro níveis deveria validar e o schema/ e o "
                                  f"contrato de cinco níveis ficar de fora:\n{out}")
        # As fixtures mais o documento da pasta de família; o schema/ e o de cinco níveis ficam de fora.
        self.assertIn(f"{len(fixtures.DOCS) + 1} documento(s) conferido(s)", out)

        code, out = _run(self._write(with_family(broken=True)))
        self.assertEqual(code, 1, f"o contrato de quatro níveis deveria ser conferido:\n{out}")
        self.assertIn(f"{familia}", out)

    def test_a_when_blank_marker_on_a_query_value_is_valid(self) -> None:
        """O `whenBlank` de um valor lido de consulta valida, no campo e no caso de byRowClass, e o nulo é "não escrito".

        Sem isso, uma conferência apertada demais reprovaria o marcador que o motor aceita, e a suíte só veria as recusas.
        """
        def marked(bundle: dict) -> dict:
            # O marcador é um valor que o campo aceita: o pattern de dez dígitos e o decimal de duas casas.
            _saldos_codigo(bundle).update({"whenBlank": "0000000000"})
            _classe_valor(bundle, 0).update({"whenBlank": "0.00"})
            return bundle

        def written_as_null(bundle: dict) -> dict:
            _saldos_codigo(bundle).update({"whenBlank": None})
            return bundle

        for name, apply in {"escrito": marked, "nulo": written_as_null}.items():
            with self.subTest(whenBlank=name):
                code, out = _run(self._write(apply(fixtures.bundle())))
                self.assertEqual(code, 0, f"whenBlank {name} deveria validar:\n{out}")

    def test_a_when_blank_marker_is_judged_as_the_field_writes_it(self) -> None:
        """O marcador passa pelo `normalize` do campo e é lido pelo texto escrito, como no motor.

        Cada caso aceito é o par de uma recusa da suíte de mutações (`binding-whenblank-que-o-normalize-apaga`
        e as de número e booleano): sem eles, uma conferência apertada demais reprovaria o marcador que o
        motor aceita, e a suíte só veria as recusas.
        """
        def codigo(marker: object) -> Callable[[dict], None]:
            return lambda bundle: _saldos_codigo(bundle).update({"whenBlank": marker})

        def without_pattern(marker: str) -> Callable[[dict], None]:
            def apply(bundle: dict) -> None:
                field(bundle[PLANO]["contract"], "saldos", "codigo").pop("pattern")
                _saldos_codigo(bundle).update({"whenBlank": marker})
            return apply

        def optional_that_normalizes_to_nothing(bundle: dict) -> None:
            field(bundle[PLANO]["contract"], "saldos", "naturezaRegistrada").update({"normalize": "digits"})
            bundle[PLANO]["binding"]["datasets"]["saldos"]["fields"]["naturezaRegistrada"]["whenBlank"] = "-"

        cases = {
            # O pattern de dez dígitos vale para o que o normalize deixa, não para o que foi digitado.
            "máscara que o normalize tira": (codigo("00.000.000-00"), None),
            "número cujo texto escrito o campo aceita": (codigo(1234567890), None),
            # `0000000000` sem aspas o YAML lê como o número 0; o motor lê o texto escrito, e ele cabe no pattern.
            "zeros à esquerda como escritos": (codigo("0000000000"), ("'0000000000'", "0000000000")),
            "o que sobra depois do normalize num obrigatório": (without_pattern("-7"), None),
            "campo opcional que o normalize esvazia": (optional_that_normalizes_to_nothing, None),
        }
        for name, (apply, rewrite) in cases.items():
            with self.subTest(whenBlank=name):
                bundle = fixtures.bundle()
                apply(bundle)
                root = self._write(bundle)
                if rewrite is not None:
                    binding = root / PLANO / "binding.example.yaml"
                    text = binding.read_text(encoding="utf-8")
                    self.assertIn(f"whenBlank: {rewrite[0]}", text, "o marcador não saiu como o caso espera")
                    binding.write_text(text.replace(f"whenBlank: {rewrite[0]}", f"whenBlank: {rewrite[1]}"),
                                       encoding="utf-8")
                code, out = _run(root)
                self.assertEqual(code, 0, f"whenBlank ({name}) deveria validar:\n{out}")

    def test_a_comparison_in_every_removal_mode_is_valid(self) -> None:
        """Ausência (sem `removedWhen`), explícito (a fixture) e nunca (sem `removed`) validam.

        Sem isso, uma conferência apertada demais reprovaria o 3044, que exclui só pela
        condição, e a suíte só veria as recusas.
        """
        modes = {
            "ausência": by_absence,
            "explícito": lambda b: b,
            "nunca": never_removes,
        }
        for name, apply in modes.items():
            with self.subTest(mode=name):
                code, out = _run(self._write(apply(fixtures.bundle())))
                self.assertEqual(code, 0, f"o modo {name} deveria validar:\n{out}")

    def test_a_comparison_across_periods_of_its_own_document_is_valid(self) -> None:
        """`period: any` com só o próprio documento: a base do 3044, que atravessa os períodos."""
        data = fixtures.bundle()
        compara(data)["compare"].update({"documents": ["zz.fixture.compara"], "period": "any", "whenNone": "empty"})
        code, out = _run(self._write(data))
        self.assertEqual(code, 0, f"a comparação entre períodos do próprio documento deveria validar:\n{out}")

    def test_a_filter_read_from_another_query_is_valid(self) -> None:
        """`{query, column}`: o `in` lê os valores de uma coluna de outra consulta.

        É o filtro encadeado do SIMBA (as contas dos titulares pedidos). A consulta de
        origem existe, não é a própria e entrega a coluna lida.
        """
        code, out = _run(self._write(chained_filter(fixtures.bundle())))
        self.assertEqual(code, 0, f"o filtro encadeado deveria validar:\n{out}")

    def test_a_filter_that_leaves_out_the_values_of_a_query_read_whole_is_valid(self) -> None:
        """`nin` com `{query, column}`: deixa fora o que outra consulta, lida inteira, devolve."""
        data = fixtures.bundle()
        queries = data[SPLIT]["binding"]["queries"]
        queries.append({"name": "excluidos", "dataSource": "fonte_x", "table": "pessoa", "select": ["documento"]})
        query(data[SPLIT]["binding"], "movimentos")["filters"].append(
            {"field": "documento", "operator": "nin", "values": [{"query": "excluidos", "column": "documento"}]})
        code, out = _run(self._write(data))
        self.assertEqual(code, 0, f"o nin por uma consulta lida inteira deveria validar:\n{out}")

    def test_a_row_derived_business_day_compared_with_a_column_of_the_row_is_valid(self) -> None:
        """`apply: previousBusinessDayEnd` e `values: [{column: corte}]` numa composição, com calendário."""
        code, out = _run(self._write(row_calendar(fixtures.bundle())))
        self.assertEqual(code, 0, f"a derivada por linha comparada com uma coluna deveria validar:\n{out}")

    def test_a_filter_read_from_two_queries_is_valid(self) -> None:
        """Dois `{query, column}` na mesma condição: o `in` lê a união dos valores.

        É o que as contas do caso do SIMBA fazem: as que o investigado titula e as em
        que ele é cotitular, duas consultas, um filtro só. O motor junta os valores.
        """
        data = chained_filter(fixtures.bundle())
        query(data[HIER]["binding"], "base_titulares")["select"] = ["_id", "titular"]
        query(data[HIER]["binding"], "detalhado")["filters"][0]["values"].append(
            {"query": "base_titulares", "column": "titular"})
        code, out = _run(self._write(data))
        self.assertEqual(code, 0, f"o filtro que lê duas consultas deveria validar:\n{out}")

    def test_a_cycle_through_from_alone_is_reported_once(self) -> None:
        """O ciclo só de `from` continua com a mensagem dele, uma vez.

        O ciclo que passa por um valor de consulta é outra conferência; as duas não
        podem dizer a mesma coisa duas vezes.
        """
        data = fixtures.bundle()
        query(data[HIER]["binding"], "movimento")["from"] = "por_titular"
        code, out = _run(self._write(data))
        self.assertEqual(code, 1, f"o ciclo por from deveria reprovar:\n{out}")
        self.assertEqual(1, out.count("consultas em ciclo"), out)

    def test_a_list_of_integers_read_by_nin_is_valid(self) -> None:
        """`multiple` de integer, sem `maxItems` (o motor aceita o máximo), lido por `nin`.

        A fixture já prova a lista de texto com limite lida por `in`; esta é a outra
        metade do que o motor aceita.
        """
        data = fixtures.bundle()
        pedidos = parameter(data[HIER]["contract"], "titularesPedidos")
        pedidos["type"] = "integer"
        pedidos.pop("maxItems")
        query(data[HIER]["binding"], "base_titulares")["filters"][0]["operator"] = "nin"
        code, out = _run(self._write(data))
        self.assertEqual(code, 0, f"uma lista de inteiros lida por nin deveria validar:\n{out}")

    def test_filing_allow_empty_is_valid(self) -> None:
        """`filing.allowEmpty: true`: o documento que, num caso legítimo, sai sem linha (0 byte)."""
        data = fixtures.bundle()
        data[PLANO]["contract"]["filing"]["allowEmpty"] = True
        code, out = _run(self._write(data))
        self.assertEqual(code, 0, f"filing.allowEmpty booleano deveria validar:\n{out}")

    def test_filing_validator_name(self) -> None:
        """`filing.validator`: nome de 1 a 40 de [a-z0-9-]; qualquer outro é recusado."""
        for name, ok in (("bcb-scr3040", True), ("BCB", False), ("", False), ("a" * 41, False), (7, False)):
            with self.subTest(name=name):
                data = fixtures.bundle()
                data[PLANO]["contract"]["filing"]["validator"] = name
                code, out = _run(self._write(data))
                self.assertEqual(code == 0, ok, out)

    def test_filing_archive_is_valid(self) -> None:
        """`filing.archive` com `metadata.output: zip`: o PLANO entregue como um zip.

        O PLANO traz `validator: bcb-fixture`, então este é também o caso de borda em que
        `archive` ao lado de `validator` carrega. O formato vale em qualquer caixa, e o
        nome do zip termina em `.zip` em qualquer caixa.
        """
        data = archived(fixtures.bundle())
        self.assertIn("validator", data[PLANO]["contract"]["filing"])
        code, out = _run(self._write(data))
        self.assertEqual(code, 0, out)

        data = archived(fixtures.bundle(), fileName="ENTREGA.zip")
        data[PLANO]["contract"]["metadata"]["output"] = "ZIP"
        code, out = _run(self._write(data))
        self.assertEqual(code, 0, out)

    def test_the_block_scanner_reads_what_the_engine_reads(self) -> None:
        """`archive_blocks` devolve o que `templateutils.ArchiveBlocks` devolve.

        Primeiro a tabela do próprio motor (archive-blocks_test.go), caso a caso; depois as
        regras do `scanTemplate` (template.go) que ela não exerce. Cada bloco é
        (nome, linha, o que decide, não literal), na ordem dos campos do motor.
        """
        blocks = validate.archive_blocks

        # TestArchiveBlocks_NamesLinesAndWhatDecidesThem
        layout = ('{% archivefile "A.TXT" %}x{% endarchivefile %}\n'
                  "{% for r in rows %}{% archivefile 'B.TXT' %}{% endarchivefile %}{% endfor %}\n"
                  '{# {% archivefile "C.TXT" %}{% endarchivefile %} #}')
        self.assertEqual(blocks(layout), [("A.TXT", 1, "", False), ("B.TXT", 2, "for", False)])

        # TestArchiveBlocks_ReportsATagThatIsNotOneLiteralName
        layout = ('{% archivefile "A.TXT" %}x{% endarchivefile %}\n'
                  "{% archivefile nome %}x{% endarchivefile %}\n"
                  '{% archivefile "B.TXT" x %}x{% endarchivefile %}\n'
                  "{% archivefile %}x{% endarchivefile %}")
        self.assertEqual(blocks(layout), [("A.TXT", 1, "", False), ("", 2, "", True), ("", 3, "", True),
                                          ("", 4, "", True)])

        # TestArchiveBlocks_ReadsATagNameTheWayPongo2Does
        self.assertEqual(blocks('{% archivefile"A.TXT" %}x{% endarchivefile %}\n'
                                "{% archivefile'B.TXT' %}x{% endarchivefile %}"),
                         [("A.TXT", 1, "", False), ("B.TXT", 2, "", False)])
        self.assertEqual(blocks("{% archivefile(nome) %}x{% endarchivefile %}"), [("", 1, "", True)])
        for opener, keyword in (("{% if(x) %}", "if"), ('{% if"a" %}', "if"), ('{% ifequal"a" "a" %}', "ifequal"),
                                ('{% ifnotequal"a" "b" %}', "ifnotequal"), ('{% ifchanged"a" %}', "ifchanged")):
            self.assertEqual(blocks(opener + '{% archivefile "A.TXT" %}{% endarchivefile %}{% end' + keyword + " %}"),
                             [("A.TXT", 1, keyword, False)], opener)

        # TestArchiveBlocks_ReportsUnicodeAndVerticalWhitespaceAsNotLiteral
        for label, tag in (("espaço não separável depois do nome", '{% archivefile\u00a0"A.TXT" %}'),
                           ("tabulação vertical depois do nome", '{% archivefile\v"A.TXT" %}'),
                           ("espaço não separável depois do texto", '{% archivefile "A.TXT"\u00a0%}')):
            self.assertEqual(blocks(tag + "x{% endarchivefile %}"), [("", 1, "", True)], label)

        # As regras do scanTemplate que a tabela não exerce.
        for label, layout, expected in (
            ("uma expressão imprime o texto da tag", '{{ "{% archivefile \\"X.TXT\\" %}" }}', []),
            ("um `{#` que não fecha na linha é texto, e a tag roda",
             '{# abre\n{% archivefile "A.TXT" %}{% endarchivefile %} #}', [("A.TXT", 2, "", False)]),
            ("verbatim não roda", '{% verbatim %}{% archivefile "A.TXT" %}{% endarchivefile %}{% endverbatim %}', []),
            ("comment não roda", '{%- comment -%}{% archivefile "A.TXT" %}{% endarchivefile %}{%- endcomment -%}', []),
            ("`{{` sem fim é texto, e as tags depois rodam",
             '{{ x {% archivefile "A.TXT" %}{% endarchivefile %}', [("A.TXT", 1, "", False)]),
            ("um archivefile dentro de outro",
             '{% archivefile "A.TXT" %}{% archivefile "B.TXT" %}', [("A.TXT", 1, "", False),
                                                                    ("B.TXT", 1, "archivefile", False)]),
            ("fechar o decider tira da pilha",
             '{% if x %}{% endif %}{% archivefile "A.TXT" %}', [("A.TXT", 1, "", False)]),
            ("`%}` que nunca vem encerra a leitura", '{% archivefile "A.TXT" ', []),
        ):
            self.assertEqual(blocks(layout), expected, label)

    def test_the_layout_reports_only_its_first_refusal(self) -> None:
        """Uma codificação desconhecida e um bloco faltando: só a primeira, como o motor."""
        data = archived(fixtures.bundle())
        template = data[PLANO]["template"]
        data[PLANO]["template"] = "{# reporter:output-encoding=latin9 #}" + template.split(
            '{% archivefile "SALDOS.TXT" %}')[0]
        code, out = _run(self._write(data))
        self.assertEqual(code, 1, out)
        self.assertIn("'latin9'", out)
        self.assertNotIn("não tem bloco archivefile", out)

    def test_every_layout_form_the_engine_accepts_is_valid(self) -> None:
        """Toda forma de leiaute que o motor aceita passa, e nenhuma recusa nomeia o template."""
        code, out = _run(self._write(every_layout_form(fixtures.bundle())))
        self.assertEqual(code, 0, out)
        self.assertNotIn("template.tpl", out)

    def test_a_tag_keyword_ends_at_the_spaces_the_engine_knows(self) -> None:
        """`{% comment<US>%}` não é um bloco de comentário: o `\\x1f` não é espaço para o Go.

        O motor parte a palavra da tag em `unicode.IsSpace`, que não leva `\\x1c` a `\\x1f`; o
        `str.isspace` do Python leva, e o validador lia um comentário onde o motor lê uma tag
        comum. O `\\xa0`, que os dois leem como espaço, segue abrindo o comentário.
        """
        block = '{% archivefile "A.TXT" %}x{% endarchivefile %}'
        for char in ("\x1c", "\x1d", "\x1e", "\x1f"):
            with self.subTest(char=repr(char)):
                self.assertEqual(validate.archive_blocks(f"{{% comment{char}%}}" + block + "{% endcomment %}"),
                                 [("A.TXT", 1, "", False)])
        with self.subTest(char="'\\xa0'"):
            self.assertEqual(validate.archive_blocks("{% comment\xa0%}" + block + "{% endcomment %}"), [])

    def test_a_template_of_unclosed_comment_openers_scans_in_linear_time(self) -> None:
        """1 MiB de `{#` sem fecho lê em menos de 2 s, como o `noCloser` e os cursores do motor.

        A busca do `#}` e da quebra de linha, refeita a cada `{#`, era quadrática: 32 KiB levavam
        0,59 s, e 64 KiB não terminavam em 600 s. Roda num processo à parte, com limite, para que
        uma regressão reprove em vez de prender a suíte.
        """
        code = ("import sys, time\nsys.path.insert(0, sys.argv[1])\nimport validate\n"
                "text = '{#' * (1 << 19)\nstart = time.monotonic()\n"
                "validate._scan_tags(text); validate.archive_blocks(text)\n"
                "print(time.monotonic() - start)\n")
        try:
            proc = subprocess.run([sys.executable, "-c", code, str(TOOLS)], capture_output=True, text=True,
                                  check=False, timeout=30)
        except subprocess.TimeoutExpired:
            self.fail("1 MiB de `{#` sem fecho não terminou em 30 s")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertLess(float(proc.stdout), 2.0)

    def test_a_field_read_through_plain_is_the_field(self) -> None:
        """`c._plain.valor` é o campo `valor`: passa, e nenhuma recusa nomeia o template."""
        for label, data in (
            ("sozinho", read_through_plain(fixtures.bundle())),
            ("em toda forma de leiaute", read_through_plain(every_layout_form(fixtures.bundle()))),
        ):
            with self.subTest(label):
                code, out = _run(self._write(data))
                self.assertEqual(code, 0, out)
                self.assertNotIn("template usa", out)

    def test_filing_file_name_is_valid(self) -> None:
        """`filing.fileName`: o nome com que o arquivo é entregue, como o regulador o pede.

        Texto em [A-Za-z0-9._-] e marcadores de parâmetros escalares; a extensão é a de
        `metadata.output` em qualquer caixa (o PLANO sai em xml). Os limites também
        passam: 200 bytes exatos e o '_' no começo (o motor recusa só '.' e '-').
        """
        for label, template in (
            ("parâmetros e extensão em maiúscula", "{dataBase}_{tipoRemessa}_PLANO-1.XML"),
            ("200 bytes", "{dataBase}_" + "P" * 185 + ".xml"),
            ("começa com '_'", "_{dataBase}_PLANO.xml"),
        ):
            with self.subTest(label):
                data = file_name(fixtures.bundle(), PLANO, template)
                code, out = _run(self._write(data))
                self.assertEqual(code, 0, f"filing.fileName {template!r} deveria validar:\n{out}")

    def test_filing_excludes_over_a_derived_period_is_valid(self) -> None:
        """`filing.excludes` sem `filing.period`: o período derivado tem o recibo excluído.

        Sem `period`, o período é todo parâmetro menos o da remessa e a referência dela,
        o que inclui `reciboExcluido`. O motor carrega este contrato (a fixture, com
        `period` declarado, prova o outro ramo).
        """
        data = fixtures.bundle()
        data[FECHADO]["contract"]["filing"].pop("period")
        code, out = _run(self._write(data))
        self.assertEqual(code, 0, f"filing.excludes sobre o período derivado deveria validar:\n{out}")

    def test_filing_event_id_prefix_is_read_as_the_engine_reads_it(self) -> None:
        """`eventId.prefix` é qualquer escalar, lido como texto, de até 16 caracteres ASCII.

        O motor o lê por OptionalString, que aceita qualquer escalar: `prefix: 12` é o
        texto "12". 16 caracteres é o limite, e cabe; "" é nenhum prefixo.
        """
        for prefix in (12, "P" * 16, ""):
            with self.subTest(prefix=prefix):
                data = event_id(fixtures.bundle(), prefix=prefix)
                code, out = _run(self._write(data))
                self.assertEqual(code, 0, f"filing.eventId.prefix {prefix!r} deveria validar:\n{out}")

    def test_a_generated_field_lives_on_the_split_set(self) -> None:
        """O motor aceita o campo gerado no conjunto de `splitBy` (um valor por arquivo entregue).

        `instantSequence` tem as 19 posições do gerador e nenhuma outra; `timeOrderedId` vai de 18 a 64.
        """
        for generate, length, accepted in (
            ("timeOrderedId", 18, True), ("instantSequence", 19, True), ("instantSequence", 18, False),
        ):
            with self.subTest(generate=generate, length=length):
                data = fixtures.bundle()
                titulares = dataset(data[HIER]["contract"], "titulares")
                titulares["fields"].append(
                    {"name": "eventoId", "type": "string", "length": length, "required": True,
                     "generate": generate, "description": "Id do evento."})
                if isinstance(titulares.get("consolidation"), dict):
                    titulares["consolidation"].setdefault("columns", {})["eventoId"] = "first"
                code, out = _run(self._write(data))
                if accepted:
                    self.assertEqual(code, 0, f"{generate} de {length} posições deveria validar:\n{out}")
                else:
                    self.assertNotEqual(code, 0)
                    self.assertIn("exige length de 19 a 19", out)

    def test_an_instant_sequence_needs_the_document_timezone(self) -> None:
        """O motor lê o instante no fuso do documento e recusa `instantSequence` sem `metadata.timezone`."""
        data = fixtures.bundle()
        dataset(data[HIER]["contract"], "titulares")["fields"].append(
            {"name": "eventoId", "type": "string", "length": 19, "required": True,
             "generate": "instantSequence", "description": "Id do evento."})
        del data[HIER]["contract"]["metadata"]["timezone"]
        code, out = _run(self._write(data))
        self.assertNotEqual(code, 0)
        self.assertIn("declare metadata.timezone", out)

    def test_fixtures_are_valid(self) -> None:
        """A base é válida — sem isso, toda mutação passaria por acidente."""
        code, out = _run(self._write(fixtures.bundle()))
        self.assertEqual(code, 0, f"as fixtures deveriam validar:\n{out}")

    def test_a_generated_field_on_the_split_set_needs_no_event_id(self) -> None:
        """O campo gerado mora no conjunto dividido mesmo sem `filing.eventId`, e o prefixo é opcional.

        Cada linha do conjunto dividido é uma entrega, então o motor gera um valor por
        linha; nomear o campo para a resposta do regulador é outra declaração.
        """
        data = fixtures.bundle()
        data[SPLIT]["contract"]["filing"].pop("eventId")
        code, out = _run(self._write(data))
        self.assertEqual(code, 0, f"o gerado no conjunto dividido deveria validar sem eventId:\n{out}")

        data = fixtures.bundle()
        data[SPLIT]["contract"]["filing"]["eventId"].pop("prefix")
        code, out = _run(self._write(data))
        self.assertEqual(code, 0, f"eventId sem prefix deveria validar:\n{out}")

    def test_a_semester_edge_is_read_at_start_and_at_end(self) -> None:
        """`of: semester` vale nas duas pontas, como o motor (periodbound.Semester) a lê.

        A fixture já lê o start do semestre; aqui o fim também, com `lt`.
        """
        data = fixtures.bundle()
        query(data[SPLIT]["binding"], "movimentos")["filters"][1]["values"][0].update({"of": "semester"})
        code, out = _run(self._write(data))
        self.assertEqual(code, 0, f"of: semester no end deveria validar:\n{out}")

    def test_the_end_of_a_range_is_compared_with_gt_against_the_start(self) -> None:
        """`gt` contra o start vale: um intervalo que termina depois do primeiro instante alcança o período.

        É a coluna que guarda o fim exclusivo de um intervalo (o limite de uma unidade de partição).
        """
        data = gt_against_the_start(fixtures.bundle())
        code, out = _run(self._write(data))
        self.assertEqual(code, 0, f"gt contra o start deveria validar:\n{out}")

    def test_gt_against_the_start_loads_beside_what_is_not_the_same_column_and_parameter(self) -> None:
        """A regra da mesma coluna é estreita: outro parâmetro, `gte` com `lt`, outra coluna e os membros de um anyOf carregam."""
        def across_any_of(bundle: dict) -> dict:
            return an_unread_query(bundle, filters=[{"anyOf": [
                {"field": "data_mov", "operator": "gt", "values": [{"parameter": "mes", "at": "start"}]},
                dict(MES_END)]}])

        for builder in (gt_start_beside_other_parameter, gte_start_and_lt_end, gt_start_beside_other_column,
                        across_any_of):
            with self.subTest(builder=builder.__name__):
                code, out = _run(self._write(builder(fixtures.bundle())))
                self.assertEqual(code, 0, f"{builder.__name__} deveria validar:\n{out}")

    def test_count_measures_and_a_quarter_are_valid(self) -> None:
        """`count`, `countDistinct` e o início de um trimestre; o fim com `of: quarter` ao lado de `at: end`."""
        for builder in (count_and_quarter, quarter_at_the_end):
            with self.subTest(builder=builder.__name__):
                code, out = _run(self._write(builder(fixtures.bundle())))
                self.assertEqual(code, 0, out)

    def test_count_distinct_on_a_read_grouped_by_its_narrowed_column_is_valid(self) -> None:
        """Estreitada por `documento`, que está no `groupBy`, a leitura não dobra de novo: o `countDistinct` vale."""
        code, out = _run(self._write(count_distinct_on_its_narrowed_column(fixtures.bundle())))
        self.assertEqual(code, 0, out)

    def test_a_having_on_an_aggregated_table_read_is_valid(self) -> None:
        """A forma que o motor executa: um having sobre a leitura agregada de uma tabela, uma medida contra um número."""
        code, out = _run(self._write(having_on_a_table_read(fixtures.bundle())))
        self.assertEqual(code, 0, out)

        def count_having(saldos: dict) -> None:
            saldos["aggregate"]["measures"].append({"as": "linhas", "fn": "count", "of": "montante"})
            saldos["having"] = [{"field": "linhas", "operator": "gt", "values": ["1"]}]

        cases = {
            "um inteiro do YAML": lambda s: s.update({"having": [{"field": "valor", "operator": "gt", "values": [0]}]}),
            "um decimal negativo": lambda s: s.update({"having": [{"field": "valor", "operator": "gt", "values": ["-1.5"]}]}),
            "um número com espaços": lambda s: s.update({"having": [{"field": "valor", "operator": "gt", "values": [" 2 "]}]}),
            "o operador lte": lambda s: s.update({"having": [{"field": "valor", "operator": "lte", "values": ["0"]}]}),
            "uma contagem": count_having,
        }
        for label, change in cases.items():
            with self.subTest(caso=label):
                data = fixtures.bundle()
                change(query(data[PLANO]["binding"], "saldos_por_rubrica"))
                code, out = _run(self._write(data))
                self.assertEqual(code, 0, out)

    def test_a_having_value_is_read_as_written(self) -> None:
        """O valor do having vale pelo TEXTO escrito, como o motor o lê (model.ParseAmount).

        yaml.safe_load lê `0x1A` como 26, `1_000` como 1000 e `1:30` como 90; o motor lê o texto e
        recusa os três. Cada caso aqui vem sem aspas, como o cliente o escreveria; medido contra o
        motor de integração com o mesmo texto YAML.
        """
        refused = ["0x1A", "1_000", ".inf", "1:30", "1e1001"]
        valid = ["0", "1.5", "1e3", "-2", "5.", "+7", ".-5"]
        for text, code_expected in [(t, 1) for t in refused] + [(t, 0) for t in valid]:
            with self.subTest(texto=text):
                data = fixtures.bundle()
                query(data[PLANO]["binding"], "saldos_por_rubrica").update(
                    {"having": [{"field": "valor", "operator": "gt", "values": ["__VALOR__"]}]})
                root = self._write(data)
                example = root / PLANO / "binding.example.yaml"
                written = example.read_text(encoding="utf-8")
                for quoted in ("'__VALOR__'", '"__VALOR__"', "__VALOR__"):
                    if written.count(quoted) == 1:
                        break
                else:
                    self.fail("o marcador deveria aparecer uma vez")
                example.write_text(written.replace(quoted, text), encoding="utf-8")
                code, out = _run(root)
                self.assertEqual(code_expected, code, out)
                if code_expected:
                    self.assertIn("consulta 'saldos_por_rubrica' declara having, e o motor o executa só numa leitura agregada", out)

    def test_the_amount_reader_is_the_engine_s(self) -> None:
        """`_reads_as_amount` é a porta de model.ParseAmount: cada texto foi medido no motor de integração
        como valor de `valor gt` do PLANO (os verdadeiros rodam, os falsos ficam sem executar pelo having)."""
        true_texts = ["0", "1.5", "-2", "+7", "5.", ".-5", "+.5", "1e3", "1E3", "1e+3", "1e1000", "1e-1000",
                      "10e1000", "0.5e1001", " 2 ", "\u00a02"]
        false_texts = ["0x1A", "1_000", ".inf", "1:30", "1e1001", "1e-1001", "1e2147483648", "zero", "NaN",
                       "Inf", "", "-", ".", "1e", "e5", "1.2.3", "\u0661"]
        for text in true_texts:
            with self.subTest(texto=text, esperado=True):
                self.assertTrue(validate._reads_as_amount(text))
        for text in false_texts:
            with self.subTest(texto=text, esperado=False):
                self.assertFalse(validate._reads_as_amount(text))

    def test_the_amount_reader_judges_a_huge_exponent_without_overflow(self) -> None:
        """Um expoente de milhares de algarismos não estoura o int() do Python 3.11+ (limite de 4300): vale pelo
        valor, como no ParseInt de 32 bits do motor. Os zeros à esquerda não contam; um valor grande recusa."""
        self.assertTrue(validate._reads_as_amount("1e" + "0" * 5000 + "5"))
        self.assertTrue(validate._reads_as_amount("1e-" + "0" * 5000 + "5"))
        self.assertFalse(validate._reads_as_amount("1e" + "9" * 5000))
        self.assertFalse(validate._reads_as_amount("1e-" + "9" * 5000))
        self.assertFalse(validate._reads_as_amount("1e" + "0" * 5000 + "2147483648"))

    def test_a_warning_over_its_own_document_is_valid(self) -> None:
        """Um aviso pode olhar as entregas do próprio documento (já existe uma deste período), nas duas formas."""
        for kind in ("filing", "noFiling"):
            with self.subTest(forma=kind):
                code, out = _run(self._write(warning_over_its_own_document(fixtures.bundle(), kind)))
                self.assertEqual(code, 0, out)

    def test_a_top_level_open_set_empty_only_when_declared_is_valid(self) -> None:
        """Um conjunto aberto de topo com `emptyOnlyWhenDeclared: true`, e com `nonEmpty: false` ao lado: valida.

        Verde desde o início (o comportamento já existia): a recusa de todo conjunto de topo
        deixava os demais testes verdes.
        """
        for label, non_empty in (("sem nonEmpty", None), ("nonEmpty: false ao lado", False)):
            with self.subTest(forma=label):
                data = open_top_level_set_empty_only_when_declared(fixtures.bundle(), non_empty)
                code, out = _run(self._write(data))
                self.assertEqual(code, 0, out)

    def test_a_having_on_a_narrowed_read_is_valid(self) -> None:
        """Uma leitura estreitada por `narrowBy` não é fonte do conjunto dividido: o having roda depois da dobra."""
        code, out = _run(self._write(having_on_a_narrowed_read(fixtures.bundle())))
        self.assertEqual(code, 0, out)

    def test_no_shape_of_a_having_makes_the_tool_crash(self) -> None:
        """A varredura do binding, só sobre os caminhos do having: a forma errada reprova, nunca estoura."""
        shapes = {"lista": ["x"], "texto": "x", "inteiro": 7, "mapa": {"k": "v"}, "nulo": None, "lista vazia": []}
        crashes: list[str] = []
        root = self._write(having_on_a_table_read(fixtures.bundle()))
        previous = validate.ROOT
        validate.ROOT = root
        try:
            contract = fixtures.bundle()[PLANO]["contract"]
            example = root / PLANO / "binding.example.yaml"
            paths = sorted(p for p in _value_paths(having_on_a_table_read(fixtures.bundle())[PLANO]["binding"])
                           if ".having" in p)
            self.assertEqual(6, len(paths), paths)
            for path in paths:
                for name, shape in shapes.items():
                    data = having_on_a_table_read(fixtures.bundle())
                    if not _set_at(data[PLANO]["binding"], path, copy.deepcopy(shape)):
                        continue
                    example.write_text(yaml.safe_dump(data[PLANO]["binding"], sort_keys=False,
                                                      allow_unicode=True), encoding="utf-8")
                    try:
                        with contextlib.redirect_stdout(io.StringIO()):
                            validate.check_binding_example(root / PLANO, contract)
                    except Exception as exc:  # noqa: BLE001 — apanhar QUALQUER estouro é o objetivo
                        crashes.append(f"{path} = {name} -> {type(exc).__name__}: {exc}")
        finally:
            validate.ROOT = previous
            validate.FAILURES.clear()
            validate.WARNINGS.clear()
        self.assertEqual([], crashes, "a ferramenta ESTOUROU em vez de reprovar:\n  " + "\n  ".join(crashes))

    def test_a_partitioned_split_binding_without_narrowing_is_valid(self) -> None:
        """Só a partição, sem estreitar nada: toda outra leitura é feita inteira, uma vez."""
        data = fixtures.bundle()
        for name in ("contas", "movimentos"):
            query(data[SPLIT]["binding"], name).pop("narrowBy")
        code, out = _run(self._write(data))
        self.assertEqual(code, 0, f"a partição sem estreitamento deveria validar:\n{out}")

    def test_a_filing_with_no_period_is_valid(self) -> None:
        """`period: []` é o documento sem período: uma entrega por declarante.

        É declaração, não esquecimento — o motor a lê como o período do documento
        inteiro. Reprovar aqui impediria curar um cadastro, que se envia uma vez e
        depois só se retifica.
        """
        data = fixtures.bundle()
        data[PLANO]["contract"]["filing"]["period"] = []
        compara(data)["compare"]["documents"] = ["zz.fixture.compara"]  # o alcance declara o mesmo período
        code, out = _run(self._write(data))
        self.assertEqual(code, 0, f"period: [] deveria validar:\n{out}")

    def test_a_list_of_replacements_with_a_reference_is_valid(self) -> None:
        """`replacement` em lista e `reference` com `pattern`: a retificação que nomeia o recibo.

        É o que o cadastro da e-Financeira declara — duas retificações (a comum e a
        "a pedido") e o recibo da entrega retificada, com o formato fixo dele. O
        motor aceita; o validador também.
        """
        data = fixtures.bundle()
        with_reference(data[PLANO]["contract"])
        code, out = _run(self._write(data))
        self.assertEqual(code, 0, f"replacement em lista com reference deveria validar:\n{out}")

    def test_a_value_the_client_fills_once_in_the_mapping_is_valid(self) -> None:
        """Um campo obrigatório `manual` sem valor e com `pendingReason`, e uma lista pendente.

        É o que a referência entrega para o que a fonte não tem: o cliente preenche
        uma vez no mapeamento, e até lá o rascunho sai com a pendência, que impede
        aprovar e baixar. Não é um arquivo saindo sem o dado obrigatório.
        """
        data = fixtures.bundle()
        fields = data[FECHADO]["binding"]["datasets"]
        fields["institution"]["fields"]["cnpj8"] = {"from": "manual", "pendingReason": "a raiz do CNPJ"}
        fields["tipos"]["fields"]["tipo"] = {"from": "manual", "values": [], "pendingReason": "todo tipo"}
        code, out = _run(self._write(data))
        self.assertEqual(code, 0, f"manual a preencher pelo cliente deveria validar:\n{out}")

    def test_a_span_is_read_as_the_engine_reads_it(self) -> None:
        """O `span` é o texto do escalar, lido como strconv.Atoi o lê.

        `"6"` entre aspas, `+6` e `010` (dez, não o oito do YAML 1.1) são números para o
        motor, e o validador os aceita igual.
        """
        for written in ("6", "+6", "010"):
            with self.subTest(span=written):
                data = fixtures.bundle()
                parameter(data[HIER]["contract"], "dataBase")["span"] = written
                code, out = _run(self._write(data))
                self.assertEqual(code, 0, f"span {written!r} o motor aceita, e o validador também:\n{out}")

    def test_a_pending_reason_of_any_scalar_is_read_as_text(self) -> None:
        """`pendingReason: 5` é o motivo "5" para o motor (OptionalString lê o texto)."""
        data = fixtures.bundle()
        fields = data[FECHADO]["binding"]["datasets"]
        fields["institution"]["fields"]["cnpj8"] = {"from": "manual", "pendingReason": 5}
        code, out = _run(self._write(data))
        self.assertEqual(code, 0, f"um motivo numérico é um texto para o motor:\n{out}")

    def test_a_binding_not_generatable_may_list_what_the_client_fills(self) -> None:
        """`generatable: false` pode enumerar um `manual` simples obrigatório sem valor.

        O campo não obriga o binding a se declarar incompleto, mas listá-lo não deixa
        a lista desatualizada: é o que a referência ainda não tem. Um documento escrito
        quando esse `manual` bloqueava (o SCR 3040) continua válido.
        """
        data = fixtures.bundle()
        binding = data[FECHADO]["binding"]
        binding["datasets"]["institution"]["fields"]["cnpj8"] = {"from": "manual", "pendingReason": "a raiz do CNPJ"}
        binding["incompleteFields"] = list(binding.get("incompleteFields") or []) + ["institution.cnpj8"]
        code, out = _run(self._write(data))
        self.assertEqual(code, 0, f"o manual do cliente listado como incompleto deveria validar:\n{out}")

    def test_a_set_the_mapping_declares_empty_is_valid(self) -> None:
        """`emptyReason` num conjunto que pode ficar vazio: sem linha, de propósito.

        É o NIF no exterior de uma declarante que não o tem: o arquivo sai sem o
        grupo, e nada fica pendente.
        """
        data = fixtures.bundle()
        contract = data[FECHADO]["contract"]
        tipos = next(d for d in contract["datasets"] if d["name"] == "tipos")
        tipos.pop("nonEmpty")
        contract["rules"] = [r for r in contract["rules"] if r["id"] != "tipo-principal"]
        data[FECHADO]["binding"]["datasets"]["tipos"] = {"emptyReason": "a entidade não informa tipo"}
        code, out = _run(self._write(data))
        self.assertEqual(code, 0, f"conjunto declarado vazio deveria validar:\n{out}")

    def test_another_binding_example_is_checked_like_the_reference(self) -> None:
        """`binding.<nome>.example.yaml` ao lado do `binding.example.yaml`: outro mapeamento inteiro do mesmo
        documento (a receita de outra pilha de fontes), que o cliente aplica no lugar do de referência.

        Ele passa pelas mesmas conferências, e a reprovação nomeia o arquivo: um exemplo alternativo que
        ninguém confere apodrece e ensina errado. Uma cópia fiel do de referência valida.
        """
        root = self._write(fixtures.bundle())
        reference = root / PLANO / "binding.example.yaml"
        other = root / PLANO / "binding.jd.example.yaml"
        other.write_text(reference.read_text(encoding="utf-8"), encoding="utf-8")
        code, out = _run(root)
        self.assertEqual(code, 0, f"a cópia fiel do binding de exemplo deveria validar:\n{out}")

        broken = yaml.safe_load(reference.read_text(encoding="utf-8"))
        broken["contract"] = "zz.fixture.outro"
        broken["datasets"].pop("saldos")
        other.write_text(yaml.safe_dump(broken, sort_keys=False, allow_unicode=True), encoding="utf-8")
        code, out = _run(root)
        self.assertEqual(code, 1, f"o binding alternativo quebrado deveria reprovar:\n{out}")
        self.assertIn(f"{PLANO}/binding.jd.example.yaml: binding.jd.example aponta para 'zz.fixture.outro'", out)
        self.assertIn(f"{PLANO}/binding.jd.example.yaml: binding.jd.example não resolve o conjunto 'saldos'", out)
        # O de referência está inteiro: nenhuma reprovação o nomeia.
        self.assertNotIn(f"{PLANO}: binding.example", out)

    def test_a_query_check_in_another_binding_example_names_the_file(self) -> None:
        """As conferências das consultas (as mesmas do binding de referência) também nomeiam o arquivo
        alternativo, e não só a pasta do documento."""
        root = self._write(fixtures.bundle())
        reference = root / PLANO / "binding.example.yaml"
        broken = yaml.safe_load(reference.read_text(encoding="utf-8"))
        source = next(q for q in broken["queries"] if q.get("dataSource"))
        source.pop("dataSource")
        (root / PLANO / "binding.jd.example.yaml").write_text(
            yaml.safe_dump(broken, sort_keys=False, allow_unicode=True), encoding="utf-8")
        code, out = _run(root)
        self.assertEqual(code, 1, f"a consulta sem fonte no binding alternativo deveria reprovar:\n{out}")
        named = [line for line in out.splitlines() if line.startswith("erro: ")]
        self.assertTrue(named, out)
        self.assertTrue(all(f"{PLANO}/binding.jd.example.yaml: " in line for line in named), out)

    def test_a_binding_example_that_is_not_a_mapping_is_refused(self) -> None:
        """Um binding de exemplo vazio, `null`, lista ou texto solto reprova nomeando o arquivo.

        O vazio e o `null` passavam calados (nenhuma conferência rodava), e a lista ou o texto estouravam o
        validador sem mensagem. Vale para o de referência e para o alternativo, que também vai ao cliente.
        """
        for text in ("", "null\n", "- contract: zz.fixture.plano\n", "texto solto\n"):
            with self.subTest(text=text):
                root = self._write(fixtures.bundle())
                (root / PLANO / "binding.jd.example.yaml").write_text(text, encoding="utf-8")
                code, out = _run(root)
                self.assertEqual(code, 1, f"o binding alternativo {text!r} deveria reprovar:\n{out}")
                self.assertIn(f"{PLANO}/binding.jd.example.yaml: binding.jd.example não é um mapa YAML na raiz", out)
                self.assertNotIn("Traceback", out)

        root = self._write(fixtures.bundle())
        (root / PLANO / "binding.example.yaml").write_text("", encoding="utf-8")
        code, out = _run(root)
        self.assertEqual(code, 1, f"o binding de referência vazio deveria reprovar:\n{out}")
        self.assertIn(f"{PLANO}: binding.example não é um mapa YAML na raiz", out)

    def test_rows_written_by_hand_are_valid(self) -> None:
        """`rows` num conjunto aberto pendurado no singleton de topo: as linhas do cliente.

        Uma por item, na ordem escrita, com o grão distinto; o filho declarado vazio
        não precisa de chave a que se prender. O motor aceita; o validador também.
        """
        data = nifs_by_hand(fixtures.bundle(), [{"numero": "A1", "pais": "BR"}, {"numero": "B2"}])
        data[FECHADO]["contract"]["datasets"].append(
            {"name": "notas", "description": "Notas do NIF.", "grain": ["nota"], "childOf": {"dataset": "nifs"},
             "fields": [{"name": "nota", "type": "string", "required": False, "description": "Nota."}]})
        data[FECHADO]["binding"]["datasets"]["notas"] = {"emptyReason": "nenhuma nota"}
        data[FECHADO]["binding"]["datasets"]["tipos"] = {"rows": [{"tipo": "1"}, {"tipo": "3"}]}
        code, out = _run(self._write(data))
        self.assertEqual(code, 0, f"linhas escritas à mão deveriam validar:\n{out}")

    def test_child_of_a_top_level_singleton_reading_a_query_needs_no_parent_match(self) -> None:
        """Sob o singleton de topo, o filho que lê consulta não precisa de `parentMatch`.

        O pai é publicado como exatamente uma linha e é dono de toda linha filha: o
        motor dispensa o par (`checkParentShape`, `topLevelOneRow`), e o validador
        também. Sob um pai com chave ou sob um singleton que é ele mesmo filho, a falta
        do par continua reprovada: as mutações `childof-sem-parentmatch` e
        `childof-de-singleton-aninhado-sem-parentmatch`.
        """
        code, out = _run(self._write(nifs_from_query(fixtures.bundle())))
        self.assertEqual(code, 0, f"o filho do singleton de topo lendo consulta deveria validar:\n{out}")

    def test_rows_compare_the_grain_as_written(self) -> None:
        """O grão é comparado como escrito; o que só a normalização iguala fica com o motor.

        `123` e `"123"` são o mesmo texto para o motor (e aqui, lidos do nó YAML); `A1`
        e `a1` não, sem normalize. Duas raízes derivadas diferentes são duas linhas.
        """
        data = nifs_by_hand(fixtures.bundle(), [{"numero": "A1"}, {"numero": "a1"}, {"numero": "B1"}])
        dataset(data[FECHADO]["contract"], "nifs")["fields"].append(
            {"name": "raiz", "type": "string", "length": 1, "prefixOf": "numero", "description": "Raiz."})
        dataset(data[FECHADO]["contract"], "nifs")["grain"] = ["raiz"]
        code, out = _run(self._write(data))
        self.assertEqual(code, 0, f"raízes distintas como escritas deveriam validar:\n{out}")

        repeated = nifs_by_hand(fixtures.bundle(), [{"numero": 123}, {"numero": "123"}])
        code, out = _run(self._write(repeated))
        self.assertEqual(code, 1, f"123 e '123' são o mesmo texto e deveriam reprovar:\n{out}")
        self.assertIn("nifs.rows[1] traz o mesmo numero que rows[0] (123)", out)

    def test_a_set_rule_may_write_an_optional_field_blank(self) -> None:
        """`""` escreve o campo em branco; num campo opcional, é válido."""
        data = fixtures.bundle()
        set_unless(data)["set"]["representante"] = ""
        code, out = _run(self._write(data))
        self.assertEqual(code, 0, f"o branco num campo opcional deveria passar:\n{out}")

    def test_a_field_written_twice_in_a_set_rule_is_refused(self) -> None:
        """O mesmo campo duas vezes em `set`: o dicionário guardaria o último, calado.

        O motor recusa; aqui o `set` é lido do nó YAML para ver o que o dicionário apaga.
        """
        data = fixtures.bundle()
        set_unless(data)["set"]["zzrepetido"] = "1"
        root = self._write(data)
        contract = root / SPLIT / "contract.yaml"
        text = contract.read_text(encoding="utf-8")
        self.assertEqual(1, text.count("zzrepetido:"))
        contract.write_text(text.replace("zzrepetido:", "saldo:"), encoding="utf-8")
        code, out = _run(root)
        self.assertEqual(code, 1, f"o campo repetido deveria reprovar:\n{out}")
        self.assertIn("setUnless.set nomeia o campo 'saldo' duas vezes", out)

    def test_a_key_written_twice_in_a_row_is_refused(self) -> None:
        """A mesma chave duas vezes numa linha: o dicionário guardaria a última, calado.

        O motor recusa; aqui a linha é lida do nó YAML para ver o que o dicionário apaga.
        """
        data = nifs_by_hand(fixtures.bundle(), [{"numero": "A1", "zzrepetida": "B2"}])
        root = self._write(data)
        example = root / FECHADO / "binding.example.yaml"
        text = example.read_text(encoding="utf-8")
        self.assertEqual(1, text.count("zzrepetida:"))
        example.write_text(text.replace("zzrepetida:", "numero:"), encoding="utf-8")
        code, out = _run(root)
        self.assertEqual(code, 1, f"a chave repetida deveria reprovar:\n{out}")
        self.assertIn("nifs.rows[0].numero está escrito duas vezes na linha", out)

    def test_a_pending_rows_set_that_cannot_be_empty_is_a_client_fill(self) -> None:
        """`rows: []` com `pendingReason` num conjunto nonEmpty: a lacuna é do cliente.

        Como a lista manual pendente: o rascunho sai com a pendência, que impede
        aprovar e baixar, e a geração não é bloqueada. Um binding que gera não precisa
        se declarar incompleto por ela; um que não gera pode enumerá-la.
        """
        pending = {"rows": [], "pendingReason": "os tipos que a entidade é"}

        data = fechado_generatable(fixtures.bundle())
        data[FECHADO]["binding"]["datasets"]["tipos"] = dict(pending)
        code, out = _run(self._write(data))
        self.assertEqual(code, 0, f"a pendência do cliente não bloqueia um binding que gera:\n{out}")

        data = fixtures.bundle()
        data[FECHADO]["binding"]["datasets"]["tipos"] = dict(pending)
        data[FECHADO]["binding"]["incompleteFields"].append("tipos")
        code, out = _run(self._write(data))
        self.assertEqual(code, 0, f"um binding que não gera pode enumerar a pendência:\n{out}")

        data = fixtures.bundle()
        data[FECHADO]["binding"]["datasets"]["nifs"] = dict(pending)
        code, out = _run(self._write(data))
        self.assertEqual(code, 0, f"um conjunto que pode sair vazio também aceita a pendência:\n{out}")

    def test_a_set_empty_only_when_declared_with_pending_rows_is_a_client_fill(self) -> None:
        """`rows: []` com `pendingReason` num conjunto `emptyOnlyWhenDeclared`: a lacuna é do cliente.

        Como no conjunto nonEmpty: o rascunho sai com a pendência, que impede aprovar, e a
        geração não é bloqueada. Um binding que gera não precisa se declarar incompleto
        por ela; um que não gera pode enumerá-la.
        """
        pending = {"rows": [], "pendingReason": "as ocorrências do semestre"}

        data = ocorrencias(fixtures.bundle(), dict(pending))
        code, out = _run(self._write(data))
        self.assertEqual(code, 0, f"a pendência do cliente não bloqueia um binding que gera:\n{out}")

        data = ocorrencias(fixtures.bundle(), dict(pending), generatable=False,
                           incompleteReason="a fonte das ocorrências ainda não existe",
                           incompleteFields=["ocorrencias"])
        code, out = _run(self._write(data))
        self.assertEqual(code, 0, f"um binding que não gera pode enumerar a pendência:\n{out}")

    def test_a_set_empty_only_when_declared_with_its_rows_is_valid(self) -> None:
        """As linhas escritas à mão num conjunto `emptyOnlyWhenDeclared` são o conjunto: valida."""
        data = ocorrencias(fixtures.bundle(), {"rows": [{"codigo": "A1"}]})
        code, out = _run(self._write(data))
        self.assertEqual(code, 0, f"linhas escritas à mão deveriam validar:\n{out}")

    def test_a_municipality_table_edited_by_hand_is_refused(self) -> None:
        """A tabela de municípios é a que tools/tabelas_receita.py gera da tabela da
        Receita: um código a mais deixaria passar um município que a Receita recusa."""
        root = Path(tempfile.mkdtemp(dir=self._tmp)) / "catalog"
        shutil.copytree(TOOLS.parent, root, ignore=shutil.ignore_patterns(".git", "*.pdf"))
        table = root / "br" / "rfb" / "efinanceira-cad-declarante" / "municipios.yaml"
        table.write_text(table.read_text(encoding="utf-8") + '  "9999998": SP  # inventado\n', encoding="utf-8")
        code, out = _run(root)
        self.assertNotEqual(code, 0, f"a tabela editada à mão deveria reprovar:\n{out}")
        self.assertIn("não é a que tools/tabelas_receita.py gera", out)

    def test_twins_that_repeat_each_other_are_valid(self) -> None:
        """O 3042 que repete o corpo do 3040 e só acrescenta a ação passa na conferência."""
        data = fixtures.bundle()
        data.update(fixtures.twins())
        code, out = _run(self._write(data))
        self.assertEqual(code, 0, f"o par de gêmeos deveria validar:\n{out}")

    def test_real_catalog_is_valid(self) -> None:
        """E o catálogo de verdade também: a suíte não substitui a conferência dele."""
        code, out = _run(TOOLS.parent)
        self.assertEqual(code, 0, f"o catálogo real deveria validar:\n{out}")

    def test_every_mutation_is_caught(self) -> None:
        """Cada conferência reprova a quebra que ela existe para pegar.

        Um caso que deixa de falhar aqui é uma conferência que ficou frouxa — foi
        assim que quatro frouxidões em cadeia entraram neste validador antes de a
        suíte existir.
        """
        seen: set[str] = set()

        for mutation in MUTATIONS:
            with self.subTest(mutation=str(mutation)):
                self.assertNotIn(mutation.ident, seen, "identificador de mutação duplicado")
                seen.add(mutation.ident)

                data = fixtures.bundle()
                mutation.apply(data)
                code, out = _run(self._write(data))

                # Um traceback também sai com código 1, e o texto dele ecoa a linha
                # ofensora — então `code == 1` mais um fragmento esperado aceitaria um
                # CRASH como se fosse reprovação. Quatro destas mutações existem
                # justamente para provar que entrada malformada reprova EM VEZ DE
                # estourar; sem esta asserção elas provariam o contrário do que dizem.
                self.assertNotIn(
                    "Traceback", out,
                    f"{mutation.ident}: a ferramenta ESTOUROU em vez de reprovar:\n{out}")

                self.assertEqual(code, 1, f"{mutation.ident}: deveria REPROVAR e passou:\n{out}")
                self.assertIn(
                    mutation.expect, out,
                    f"{mutation.ident}: reprovou, mas sem nomear o problema.\n"
                    f"esperado conter: {mutation.expect!r}\nsaiu:\n{out}")

    def test_every_catalog_only_mutation_says_why(self) -> None:
        """Uma regra só do catálogo diz por que o motor não a recusa; as outras não dizem nada.

        É o que test_engine_parity.py lista ao lado do que o motor fez de cada uma. Uma
        marca sem motivo seria uma divergência com o motor que ninguém sabe justificar.
        """
        for mutation in MUTATIONS:
            with self.subTest(mutation=mutation.ident):
                self.assertIn(mutation.engine, (True, False, None))
                if mutation.engine is False:
                    self.assertTrue(mutation.catalog_only.strip(), "engine=False sem catalog_only")
                else:
                    self.assertFalse(mutation.catalog_only, "catalog_only numa mutação que o motor recusa")

    def test_no_shape_of_any_value_makes_the_tool_crash(self) -> None:
        """VARREDURA: troca cada valor do contrato por formas erradas e exige que
        nenhuma estoure.

        Existe porque a mesma classe de defeito voltou em TRÊS rodadas de revisão
        seguidas, e a terceira encontrou 84 combinações que estouravam. Corrigir uma
        por uma é o jogo que já se perdeu três vezes: guardei `declared_names` e
        esqueci o `by_name` ao lado; escrevi que `childOf` tinha dois leitores,
        corrigi para três, eram quatro; guardei um laço de `check_index` e o segundo
        laço DA MESMA FUNÇÃO tinha o mesmo defeito.

        A conferência não é sobre qual valor: é sobre a propriedade de que YAML
        entrega qualquer forma e a ferramenta REPROVA em vez de estourar. Uma
        construção nova acrescentada ao contrato entra nesta varredura sozinha, sem
        ninguém lembrar de escrever a mutação — que é o que ninguém lembrou três vezes.

        Não afirma que cada forma errada é RECUSADA: algumas são legitimamente
        ignoradas, como uma coleção opcional ausente. Afirma que nenhuma derruba a
        ferramenta.

        Roda EM PROCESSO, e é a única conferência daqui que não passa pelo executável:
        são milhares de combinações, e um subprocesso cada levaria a suíte de sete
        segundos para muitos minutos — uma suíte que ninguém espera é uma suíte que
        ninguém roda. A exceção é apanhada direto, o que também é uma asserção mais
        forte que procurar "Traceback" na saída.
        """
        shapes = {
            "lista": ["x"],
            "texto": "x",
            "inteiro": 7,
            "mapa": {"k": "v"},
            "nulo": None,
            "lista vazia": [],
        }

        crashes: list[str] = []

        for doc in (PLANO, FECHADO, HIER, JANELAS, SPLIT, SEMESTRAL, EXCLUSAO, ORIGINAL, TWIN):
            # Só o par de gêmeos precisa do outro documento junto; os demais não pagam por ele.
            base = _with_all_twins if doc in (ORIGINAL, TWIN) else fixtures.bundle
            # A árvore é escrita UMA vez e só o contrato mutado (e o índice, que
            # deriva dele) é reescrito por combinação. Escrever as cinco fixturas
            # inteiras mil e seiscentas vezes levava a suíte a mais de um minuto, e
            # suíte que ninguém espera é suíte que ninguém roda.
            root = self._write(base())

            for path in sorted(_value_paths(base()[doc]["contract"])):
                for name, shape in shapes.items():
                    data = base()

                    if not _set_at(data[doc]["contract"], path, copy.deepcopy(shape)):
                        continue

                    if not _rewrite_contract(root, doc, data):
                        continue

                    crash = _run_in_process(root)

                    if crash is not None:
                        crashes.append(f"{doc} :: {path} = {name} -> {crash}")

            _rewrite_contract(root, doc, base())

        self.assertEqual(
            [], crashes,
            "a ferramenta ESTOUROU em vez de reprovar para estes valores:\n  "
            + "\n  ".join(crashes))

    def test_no_shape_of_any_binding_value_makes_the_tool_crash(self) -> None:
        """VARREDURA do binding: a mesma propriedade da varredura do contrato, no outro arquivo.

        Cada valor de cada binding de fixture é trocado por cada forma errada, e a leitura
        do binding tem de reprovar em vez de estourar. Roda só check_binding_example, a
        porta por onde o binding entra, sobre o documento mutado: o validador inteiro por
        combinação levava minutos, e a suíte que ninguém espera é a que ninguém roda.
        """
        shapes = {
            "lista": ["x"],
            "texto": "x",
            "inteiro": 7,
            "mapa": {"k": "v"},
            "nulo": None,
            "lista vazia": [],
        }

        crashes: list[str] = []
        root = self._write(fixtures.bundle())
        previous = validate.ROOT
        validate.ROOT = root

        try:
            for doc in fixtures.DOCS:
                contract = fixtures.bundle()[doc]["contract"]
                example = root / doc / "binding.example.yaml"

                for path in sorted(_value_paths(fixtures.bundle()[doc]["binding"])):
                    for name, shape in shapes.items():
                        data = fixtures.bundle()
                        if not _set_at(data[doc]["binding"], path, copy.deepcopy(shape)):
                            continue
                        example.write_text(yaml.safe_dump(data[doc]["binding"], sort_keys=False,
                                                          allow_unicode=True), encoding="utf-8")
                        try:
                            with contextlib.redirect_stdout(io.StringIO()):
                                validate.check_binding_example(root / doc, contract)
                        except Exception as exc:  # noqa: BLE001 — apanhar QUALQUER estouro é o objetivo
                            crashes.append(f"{doc} :: {path} = {name} -> {type(exc).__name__}: {exc}")

                example.write_text(yaml.safe_dump(fixtures.bundle()[doc]["binding"], sort_keys=False,
                                                  allow_unicode=True), encoding="utf-8")
        finally:
            validate.ROOT = previous
            validate.FAILURES.clear()
            validate.WARNINGS.clear()

        self.assertEqual(
            [], crashes,
            "a ferramenta ESTOUROU em vez de reprovar para estes valores do binding:\n  "
            + "\n  ".join(crashes))

    def test_fixtures_exercise_every_contract_construct_the_tool_reads(self) -> None:
        """A cobertura da varredura é a cobertura das FIXTURAS.

        A varredura acima só alcança valor que alguma fixture declara. Quando ela
        passou verde e ainda havia um estouro no ramo do `via`, o defeito não era
        dela: era que fixture nenhuma usava `via`, então aquele ramo do validador
        nunca era executado — e um leitor que ninguém executa é um leitor que ninguém
        confere.

        Esta conferência lê o CÓDIGO do validador procurando toda chave de contrato
        que ele consulta, e exige que as fixturas declarem cada uma. Falhar aqui não
        quer dizer que o validador está errado: quer dizer que a rede que o confere
        acabou de ficar com um buraco, e o conserto é acrescentar a construção a uma
        fixture.
        """
        read = _keys_the_validator_reads()

        declared: set[str] = set()
        for parts in fixtures.bundle().values():
            _collect_keys(parts["contract"], declared)

        missing = sorted((read - declared) - _NOT_CONTRACT_KEYS)

        self.assertEqual(
            [], missing,
            "o validador lê estas construções de contrato e nenhuma fixture as "
            "declara, então a varredura não alcança os leitores delas:\n  "
            + "\n  ".join(missing))

    def test_a_single_problem_is_reported_once(self) -> None:
        """Um problema, uma linha — por mais leitores que tropecem nele.

        Agora que as leituras passam por portas, uma porta chamada por oito leitores
        reprovava oito vezes o MESMO valor. As sete cópias não acrescentam nada e
        empurram para fora da tela as outras reprovações, que são o que o curador
        precisa ver: com `fields` malformado, a saída trazia oito linhas iguais e
        escondia as três que diziam quais posições do template ficaram órfãs.
        """
        data = fixtures.bundle()
        dataset(data[PLANO]["contract"], "saldos")["fields"] = "codigo"

        code, out = _run(self._write(data))
        self.assertEqual(1, code)

        repeated = "fields é a lista dos campos"
        self.assertEqual(
            1, out.count(repeated),
            f"a mesma reprovação saiu {out.count(repeated)} vezes:\n{out}")

        # E as outras continuam visíveis, que é o ponto.
        self.assertIn("não declara campo nenhum", out)
        self.assertIn("template usa saldos.codigo", out)

    def test_missing_catalog_fails_without_crashing(self) -> None:
        """Árvore sem catalog.yaml reprova em vez de estourar.

        Ferramenta que quebra com entrada malformada não reprova nada — foi a lição
        de três achados desta sessão.
        """
        empty = Path(tempfile.mkdtemp(dir=self._tmp))
        code, out = _run(empty)
        self.assertEqual(code, 1, f"deveria reprovar:\n{out}")
        self.assertNotIn("Traceback", out, f"estourou em vez de reprovar:\n{out}")


def _git(root: Path, *args: str) -> None:
    """Git na árvore de teste, sem assinar: a config global de quem roda a suíte pode exigir GPG."""
    subprocess.run(["git", "-C", str(root), "-c", "user.name=fixture", "-c", "user.email=fixture@example.com",
                    "-c", "commit.gpgsign=false", "-c", "tag.gpgSign=false", *args],
                   check=True, capture_output=True)


class ReleasedVersions(unittest.TestCase):
    """A guarda de versão: documento publicado em alguma release não muda sem subir metadata.version.

    O Reporter recusa substituir a cópia do tenant por outro conteúdo sob a mesma versão
    (RPT-0154): uma correção publicada sem subir a versão nunca chega a quem já adotou.
    """

    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="catalog-releases-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def released(self, *, index_without_plano: bool = False, tag: str | None = "v1.0.0") -> Path:
        """As fixtures num repositório git, commitadas e com uma release (a estável v1.0.0, por padrão)."""
        root = self.tmp / "catalog"
        root.mkdir()
        fixtures.write(root, fixtures.bundle())
        index = root / "catalog.yaml"
        full = index.read_bytes()
        if index_without_plano:
            data = yaml.safe_load(full)
            data["documents"] = [d for d in data["documents"] if d.get("path") != PLANO]
            index.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")
        _git(root, "init", "-q")
        _git(root, "add", "-A")
        _git(root, "commit", "-q", "-m", "fixtures")
        if tag:
            _git(root, "tag", tag)
        index.write_bytes(full)
        return root

    def version(self, root: Path, value: str) -> None:
        """Troca a versão do PLANO no contrato, no binding de referência e no índice, que a conferência exige iguais."""
        contract = root / PLANO / "contract.yaml"
        data = yaml.safe_load(contract.read_text(encoding="utf-8"))
        data["metadata"]["version"] = value
        contract.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")
        binding = root / PLANO / "binding.example.yaml"
        mapped = yaml.safe_load(binding.read_text(encoding="utf-8"))
        mapped["contractVersion"] = value
        binding.write_text(yaml.safe_dump(mapped, allow_unicode=True, sort_keys=False), encoding="utf-8")
        index = yaml.safe_load((root / "catalog.yaml").read_text(encoding="utf-8"))
        for entry in index["documents"]:
            if entry.get("path") == PLANO:
                entry["version"] = value
        (root / "catalog.yaml").write_text(yaml.safe_dump(index, allow_unicode=True, sort_keys=False),
                                           encoding="utf-8")

    def edit_template(self, root: Path) -> None:
        with (root / PLANO / "template.tpl").open("a", encoding="utf-8") as fh:
            fh.write("\n")

    def run_validate(self, root: Path, require: bool = False) -> tuple[int, str]:
        previous = validate.ROOT
        validate.ROOT = root
        out, err = io.StringIO(), io.StringIO()
        try:
            # O ambiente de quem roda o teste não decide o resultado: a variável vale só quando pedida.
            with mock.patch.dict(os.environ, {validate.REQUIRE_RELEASES: "1"}), \
                    contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                if not require:
                    del os.environ[validate.REQUIRE_RELEASES]
                code = validate.main()
        finally:
            validate.ROOT = previous
        return code, out.getvalue() + err.getvalue()

    def test_mudanca_sem_subir_a_versao_reprova(self) -> None:
        root = self.released()
        self.edit_template(root)
        code, out = self.run_validate(root)
        self.assertEqual(1, code, out)
        self.assertIn("template.tpl mudou desde a release v1.0.0, que o publicou na versão 1.0.0", out)

    def test_mudanca_com_a_versao_subida_passa(self) -> None:
        root = self.released()
        self.edit_template(root)
        self.version(root, "1.0.1")
        code, out = self.run_validate(root)
        self.assertNotIn("mudou desde a release", out)
        self.assertEqual(0, code, out)

    def test_versao_menor_que_a_publicada_reprova(self) -> None:
        root = self.released()
        self.version(root, "0.9.0")
        code, out = self.run_validate(root)
        self.assertEqual(1, code, out)
        self.assertIn("é menor que a 1.0.0 que a release v1.0.0 publicou", out)

    def test_documento_ainda_nao_lancado_nao_e_conferido(self) -> None:
        root = self.released(index_without_plano=True)
        self.edit_template(root)
        code, out = self.run_validate(root)
        self.assertNotIn("mudou desde a release", out)
        self.assertEqual(0, code, out)

    def test_fora_de_um_checkout_git_so_avisa(self) -> None:
        root = self.tmp / "solto"
        root.mkdir()
        fixtures.write(root, fixtures.bundle())
        code, out = self.run_validate(root)
        self.assertEqual(0, code, out)
        self.assertIn("aviso: guarda de versão não rodou: a raiz do catálogo não é um checkout git", out)

    def test_ci_sem_tag_de_release_reprova(self) -> None:
        # Um clone raso não traz tag: sem esta exigência, a guarda passaria verde sobre nada.
        code, out = self.run_validate(self.released(tag=None), require=True)
        self.assertEqual(1, code, out)
        self.assertIn("nenhuma tag de release (vX.Y.Z, vX.Y.Z-rc.N, vX.Y.Z-beta.N) visível", out)

    def test_mudanca_sem_subir_a_versao_sobre_uma_beta_reprova(self) -> None:
        # O dev lê a beta: um tenant que assinou ali tem a cópia travada como na estável.
        root = self.released(tag="v1.1.0-beta.1")
        self.edit_template(root)
        code, out = self.run_validate(root)
        self.assertEqual(1, code, out)
        self.assertIn("template.tpl mudou desde a release v1.1.0-beta.1, que o publicou na versão 1.0.0", out)

    def test_mudanca_com_a_versao_subida_sobre_uma_beta_passa(self) -> None:
        root = self.released(tag="v1.1.0-beta.1")
        self.edit_template(root)
        self.version(root, "1.0.1")
        code, out = self.run_validate(root)
        self.assertNotIn("mudou desde a release", out)
        self.assertEqual(0, code, out)

    def test_toda_release_da_mesma_versao_e_conferida_nao_so_a_mais_nova(self) -> None:
        # A beta.1 publicou a 1.0.0 com um conteúdo; a beta.2 publicou a MESMA 1.0.0 com outro, e é
        # igual ao de agora. Quem assinou na beta.1 tem a cópia antiga travada: reprova contra ela.
        root = self.released(tag="v1.1.0-beta.1")
        self.edit_template(root)
        _git(root, "add", "-A")
        _git(root, "commit", "-q", "-m", "muda sem subir")
        _git(root, "tag", "v1.1.0-beta.2")
        code, out = self.run_validate(root)
        self.assertEqual(1, code, out)
        self.assertIn("mudou desde a release v1.1.0-beta.1", out)
        self.assertNotIn("mudou desde a release v1.1.0-beta.2", out)

    def test_versao_menor_que_a_maior_publicada_na_historia_reprova(self) -> None:
        root = self.released(tag="v1.1.0-beta.1")
        self.version(root, "1.0.1")
        _git(root, "add", "-A")
        _git(root, "commit", "-q", "-m", "sobe")
        _git(root, "tag", "v1.1.0-beta.2")
        self.version(root, "1.0.0")
        code, out = self.run_validate(root)
        self.assertEqual(1, code, out)
        self.assertIn("é menor que a 1.0.1 que a release v1.1.0-beta.2 publicou", out)

    def test_ordem_das_releases_e_numerica(self) -> None:
        tags = ["v1.1.0", "v1.1.0-beta.10", "v1.0.0", "v1.1.0-rc.1", "v1.1.0-beta.9", "v1.1.0-rc.2", "v1.0.10"]
        self.assertEqual(["v1.0.0", "v1.0.10", "v1.1.0-beta.9", "v1.1.0-beta.10", "v1.1.0-rc.1", "v1.1.0-rc.2",
                          "v1.1.0"], sorted(tags, key=validate.release_order))

    def test_ci_fora_de_um_checkout_git_reprova(self) -> None:
        root = self.tmp / "solto"
        root.mkdir()
        fixtures.write(root, fixtures.bundle())
        code, out = self.run_validate(root, require=True)
        self.assertEqual(1, code, out)
        self.assertIn("não é um checkout git", out)

    def test_o_publicado_e_o_mesmo_do_pacote(self) -> None:
        # A guarda compara o que a release publica; a pasta de curadoria fica fora nos dois lados.
        import release

        self.assertEqual(release.EXCLUDED_DIR, validate.CURATION_DIR)

    def plano_id(self, root: Path) -> str:
        return yaml.safe_load((root / PLANO / "contract.yaml").read_text(encoding="utf-8"))["metadata"]["id"]

    def exempt(self, root: Path, tags: list[str], **overrides: object) -> None:
        """Isenta o PLANO 1.0.0 nas `tags`, registrando o conteúdo de agora."""
        entry = {"document": self.plano_id(root), "version": "1.0.0", "tags": tags,
                 "contentSha256": validate.content_digest(validate._current_files(root / PLANO)),
                 "reason": "publicado com conteúdos diferentes antes da guarda", "date": "2026-11-21"}
        entry.update(overrides)
        entry = {k: v for k, v in entry.items() if v is not None}
        path = root / validate.EXEMPTIONS_FILE
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(yaml.safe_dump({"exemptions": [entry]}, allow_unicode=True, sort_keys=False),
                        encoding="utf-8")

    def test_isencao_registrada_passa(self) -> None:
        root = self.released()
        self.edit_template(root)
        self.exempt(root, ["v1.0.0"])
        code, out = self.run_validate(root, require=True)
        self.assertNotIn("mudou desde a release", out)
        self.assertEqual(0, code, out)

    def test_mudanca_depois_da_isencao_reprova(self) -> None:
        root = self.released()
        self.edit_template(root)
        self.exempt(root, ["v1.0.0"])
        self.edit_template(root)
        code, out = self.run_validate(root)
        self.assertEqual(1, code, out)
        self.assertIn("vale só para o conteúdo registrado, e o documento mudou desde ela", out)
        self.assertIn("template.tpl mudou desde a release v1.0.0", out)
        # A tag listada publicou a versão: o digest divergente reprova uma vez, sem "tag não usada".
        self.assertNotIn("lista a tag", out)

    def test_isencao_vale_so_para_as_tags_listadas(self) -> None:
        root = self.released(tag="v1.1.0-beta.1")
        self.edit_template(root)
        _git(root, "add", "-A")
        _git(root, "commit", "-q", "-m", "muda sem subir")
        _git(root, "tag", "v1.1.0-beta.2")
        self.edit_template(root)
        self.exempt(root, ["v1.1.0-beta.1"])
        code, out = self.run_validate(root)
        self.assertEqual(1, code, out)
        self.assertNotIn("mudou desde a release v1.1.0-beta.1", out)
        self.assertIn("mudou desde a release v1.1.0-beta.2", out)

    def test_isencao_sem_motivo_reprova(self) -> None:
        root = self.released()
        self.exempt(root, ["v1.0.0"], reason=None)
        code, out = self.run_validate(root)
        self.assertEqual(1, code, out)
        self.assertIn("sem reason", out)

    def test_isencao_de_documento_desconhecido_reprova(self) -> None:
        root = self.released()
        self.exempt(root, ["v1.0.0"], document="zz.fixture.nao-existe")
        code, out = self.run_validate(root)
        self.assertEqual(1, code, out)
        self.assertIn("cita 'zz.fixture.nao-existe', que não é documento deste catálogo", out)

    def test_isencao_de_versao_ja_subida_avisa_e_reprova_no_ci(self) -> None:
        # Isenção que não cala nada é isenção esquecida: no CI tem de sair no mesmo PR do bump.
        root = self.released()
        self.edit_template(root)
        self.exempt(root, ["v1.0.0"])
        self.version(root, "1.0.1")
        code, out = self.run_validate(root)
        self.assertEqual(0, code, out)
        self.assertIn("aviso: tools/release-guard-exemptions.yaml: a isenção de 'zz.fixture.plano' 1.0.0 não vale "
                      "mais (a versão é 1.0.1); tire-a", out)
        code, out = self.run_validate(root, require=True)
        self.assertEqual(1, code, out)
        self.assertIn("erro: tools/release-guard-exemptions.yaml: a isenção de 'zz.fixture.plano' 1.0.0 não vale "
                      "mais", out)

    def test_isencao_com_tag_que_nao_publicou_a_versao_avisa_e_reprova_no_ci(self) -> None:
        root = self.released()
        self.edit_template(root)
        self.exempt(root, ["v1.0.0", "v9.9.9"])
        code, out = self.run_validate(root)
        self.assertEqual(0, code, out)
        self.assertIn("lista a tag v9.9.9, que não publicou o documento nessa versão; tire a tag", out)
        self.assertNotIn("lista a tag v1.0.0", out)
        code, out = self.run_validate(root, require=True)
        self.assertEqual(1, code, out)
        self.assertIn("erro: tools/release-guard-exemptions.yaml: a isenção de 'zz.fixture.plano' 1.0.0 lista a "
                      "tag v9.9.9", out)

    def test_isencao_repetida_reprova(self) -> None:
        root = self.released()
        self.exempt(root, ["v1.0.0"])
        path = root / validate.EXEMPTIONS_FILE
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        data["exemptions"].append(dict(data["exemptions"][0]))
        path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")
        code, out = self.run_validate(root)
        self.assertEqual(1, code, out)
        self.assertIn("repete 'zz.fixture.plano' 1.0.0; junte as tags numa entrada só", out)

    def test_isencao_malformada_reprova_com_mensagem(self) -> None:
        # YAML entrega lista, número ou mapa onde o leitor espera texto: reprova nomeando, não estoura.
        casos = {
            "raiz que não é mapeamento": "- a\n",
            "exemptions que não é lista": "exemptions: 1\n",
            "document que é lista": ("exemptions:\n  - {document: [zz.fixture.plano], version: '1.0.0', tags: [v1.0.0],"
                                     " contentSha256: x, reason: r, date: '2026-11-21'}\n"),
            "tag que é lista": ("exemptions:\n  - {document: zz.fixture.plano, version: '1.0.0', tags: [[v1.0.0]],"
                                " contentSha256: x, reason: r, date: '2026-11-21'}\n"),
        }
        for caso, texto in casos.items():
            with self.subTest(caso):
                shutil.rmtree(self.tmp / "catalog", ignore_errors=True)
                root = self.released()
                path = root / validate.EXEMPTIONS_FILE
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(texto, encoding="utf-8")
                code, out = self.run_validate(root)
                self.assertEqual(1, code, out)
                self.assertIn("erro: tools/release-guard-exemptions.yaml", out)

    def test_id_repetido_em_duas_pastas_reprova(self) -> None:
        # Com o id repetido, a guarda leria uma pasta e o pacote levaria a outra (a do índice).
        root = self.released()
        shutil.copytree(root / PLANO, root / "zz/fixture/plano-copia")
        code, out = self.run_validate(root)
        self.assertEqual(1, code, out)
        self.assertIn("metadata.id 'zz.fixture.plano' repete o de", out)

    def side_release(self, root: Path, tag: str, change) -> None:
        """Corta `tag` num commit fora da história do HEAD, como uma beta da develop vista do PR rc → main."""
        _git(root, "checkout", "-q", "-b", "lateral")
        change(root)
        _git(root, "add", "-A")
        _git(root, "commit", "-q", "-m", "linha lateral")
        _git(root, "tag", tag)
        _git(root, "checkout", "-q", "--detach", "HEAD~1")

    def test_versao_maior_numa_tag_fora_da_historia_nao_barra(self) -> None:
        # A rc publicou 1.0.0; a develop subiu para 1.0.1 e cortou uma beta depois. O PR rc → main
        # não tem a beta na história e continua em 1.0.0: a promoção passa.
        root = self.released(tag="v1.1.0-rc.1")
        self.side_release(root, "v1.2.0-beta.1", lambda r: (self.edit_template(r), self.version(r, "1.0.1")))
        code, out = self.run_validate(root, require=True)
        self.assertNotIn("é menor que", out)
        self.assertEqual(0, code, out)

    def test_mesma_versao_com_outro_conteudo_numa_tag_fora_da_historia_reprova(self) -> None:
        # A colisão entre linhas continua: a mesma 1.0.0 com outro conteúdo, venha a tag de onde vier.
        root = self.released(tag="v1.1.0-rc.1")
        self.side_release(root, "v1.2.0-beta.1", self.edit_template)
        code, out = self.run_validate(root)
        self.assertEqual(1, code, out)
        self.assertIn("template.tpl mudou desde a release v1.2.0-beta.1, que o publicou na versão 1.0.0", out)

    def move_plano(self, root: Path, to: str) -> None:
        (root / PLANO).rename(root / to)
        index = yaml.safe_load((root / "catalog.yaml").read_text(encoding="utf-8"))
        for entry in index["documents"]:
            if entry.get("path") == PLANO:
                entry["path"] = to
        (root / "catalog.yaml").write_text(yaml.safe_dump(index, allow_unicode=True, sort_keys=False),
                                           encoding="utf-8")

    def test_documento_movido_e_comparado_pelo_caminho_da_release(self) -> None:
        # A release guarda o caminho dela no índice: o documento movido é comparado com o publicado.
        root = self.released()
        self.move_plano(root, "zz/fixture/plano-movido")
        code, out = self.run_validate(root)
        self.assertNotIn("mudou desde a release", out)
        self.assertEqual(0, code, out)
        with (root / "zz/fixture/plano-movido/template.tpl").open("a", encoding="utf-8") as fh:
            fh.write("\n")
        code, out = self.run_validate(root)
        self.assertEqual(1, code, out)
        self.assertIn("template.tpl mudou desde a release v1.0.0", out)

    def test_mudanca_so_na_pasta_de_curadoria_passa(self) -> None:
        # schema/ não sai na release (release.EXCLUDED_DIR): mudar ali não muda o que o tenant adotou.
        root = self.released()
        curation = root / PLANO / validate.CURATION_DIR
        curation.mkdir(exist_ok=True)
        (curation / "nota.md").write_text("curadoria\n", encoding="utf-8")
        code, out = self.run_validate(root)
        self.assertNotIn("mudou desde a release", out)
        self.assertEqual(0, code, out)

    def test_arquivo_removido_sem_subir_a_versao_reprova(self) -> None:
        root = self.released()
        (root / PLANO / "template.tpl").unlink()
        code, out = self.run_validate(root)
        self.assertEqual(1, code, out)
        self.assertIn("template.tpl mudou desde a release v1.0.0", out)

    def test_ambiente_de_quem_roda_nao_liga_a_exigencia(self) -> None:
        root = self.tmp / "solto"
        root.mkdir()
        fixtures.write(root, fixtures.bundle())
        with mock.patch.dict(os.environ, {validate.REQUIRE_RELEASES: "1"}):
            code, out = self.run_validate(root)
        self.assertEqual(0, code, out)

    def test_tirar_a_guarda_reprova_o_teste(self) -> None:
        with mock.patch.object(validate, "check_released_versions", lambda contracts, dirs: None):
            result = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(
                unittest.defaultTestLoader.loadTestsFromName("test_mudanca_sem_subir_a_versao_reprova",
                                                             ReleasedVersions))
        self.assertEqual(1, len(result.failures))


CCS_DOCS = ("ccs0002", "ccs0004", "accs005", "accs001")

# O XSD oficial de cada documento da família, como o BCB o publica (a cópia vive em br-ccs,
# `pkg/bacenlayout/schema/`). O sha256 fixa os BYTES: o XSD é ISO-8859-1 com CRLF, e um
# editor ou um merge que "conserte" o fim de linha ou a codificação o torna outro arquivo.
CCS_XSD_SHA256 = {
    "ccs0002": ("CCS0002.xsd", "c4f7d1e21fda43cd20aa277ea71a23c05433871f5b0e412b88fdadba69132456"),
    "ccs0004": ("CCS0004.xsd", "6e05312c5ed590ef2ef2300974e60ff3750ad144dd2cf66403feb4bda41390cf"),
    "accs001": ("ACCS001.xsd", "6e223ba540c32163ae4224ac2f14c71d3aac38888ebc7af3269245a7cba288fb"),
    "accs005": ("ACCS005.xsd", "be004ffc7d51b941eee923402aea08f53c7bdc43d347d83e8cd4a05dff4c2a8c"),
}


class CcsFamily(unittest.TestCase):
    """A família ccs: o validador aceita os quatro documentos publicados e recusa o contrato quebrado.

    A fixture é feita dos arquivos REAIS de `br/bcb/ccs/` e das entradas REAIS deles no
    `catalog.yaml`, copiados para uma árvore só com a família. Assim ela segue o catálogo
    quando o documento muda, e a conferência não depende de os outros 19 documentos estarem
    verdes. O caso negativo quebra uma coisa só e exige que a recusa a nomeie.
    """

    REPO = TOOLS.parent
    FAMILY = Path("br") / "bcb" / "ccs"

    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="catalog-ccs-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.root = self.tmp / "catalog"

    def build(self) -> None:
        """A árvore só com a família: os diretórios dos quatro documentos e as entradas deles no índice."""
        shutil.rmtree(self.root, ignore_errors=True)

        for doc in CCS_DOCS:
            shutil.copytree(self.REPO / self.FAMILY / doc, self.root / self.FAMILY / doc)

        real = yaml.safe_load((self.REPO / "catalog.yaml").read_text(encoding="utf-8"))
        entries = [d for d in real["documents"] if d["path"] in {f"{self.FAMILY.as_posix()}/{x}" for x in CCS_DOCS}]
        self.assertEqual(
            [f"br.bcb.ccs.{x}" for x in CCS_DOCS], [d["id"] for d in entries],
            "o catalog.yaml real deveria listar os quatro documentos da família ccs")

        (self.root / "catalog.yaml").write_text(
            yaml.safe_dump({**{k: v for k, v in real.items() if k != "documents"}, "documents": entries},
                           sort_keys=False, allow_unicode=True),
            encoding="utf-8")

    def mutate(self, doc: str, change: Callable[[dict], object], file: str = "contract.yaml") -> None:
        """Reescreve só o contrato (ou o binding de referência) de um documento depois de quebrar uma coisa nele."""
        path = self.root / self.FAMILY / doc / file
        contract = yaml.safe_load(path.read_text(encoding="utf-8"))
        change(contract)
        path.write_text(yaml.safe_dump(contract, sort_keys=False, allow_unicode=True), encoding="utf-8")

    def test_the_four_published_documents_are_valid(self) -> None:
        self.build()
        code, out = _run(self.root)
        self.assertEqual(0, code, f"os quatro documentos ccs deveriam validar:\n{out}")
        self.assertIn("4 documento(s) conferido(s), nenhum problema.", out)
        self.assertNotIn("erro:", out)

    # Os casos negativos de um contrato quebrado (campo sem `type`, título que diverge do índice) saíram
    # daqui: cada um cai no mesmo ramo que uma mutação genérica já cobre — `required_text` em
    # `tipo-de-campo-e-lista` e o laço de `mirrored` de `check_index` em `indice-divergente`.
    # O que é da família fica: os quatro documentos validam e os gêmeos CCS se conferem (abaixo).

    def test_each_document_ships_its_official_xsd_byte_for_byte(self) -> None:
        """O XSD de `schema/` é o do BCB, sem um byte alterado, e é XML bem formado."""
        import hashlib
        import xml.etree.ElementTree as ET

        self.assertEqual(set(CCS_DOCS), set(CCS_XSD_SHA256), "todo documento da família precisa de um XSD fixado")
        for doc, (name, sha256) in CCS_XSD_SHA256.items():
            with self.subTest(doc=doc):
                path = self.REPO / self.FAMILY / doc / "schema" / name
                self.assertTrue(path.is_file(), f"{path.relative_to(self.REPO)} deveria existir")
                data = path.read_bytes()
                self.assertEqual(sha256, hashlib.sha256(data).hexdigest(),
                                 f"{path.relative_to(self.REPO)} difere do XSD oficial")
                self.assertEqual("{http://www.w3.org/2001/XMLSchema}schema", ET.fromstring(data).tag)

    def test_the_template_root_is_the_element_and_namespace_its_xsd_declares(self) -> None:
        """O template emite a raiz e o namespace que o XSD do mesmo documento define.

        É o elo entre o `schema/` e o que o documento gera: um template que troca `DOC` por `CCSDOC`, ou
        aponta o namespace de outro leiaute, reprova aqui e não só na validação do BCB.
        """
        import xml.etree.ElementTree as ET

        xs = "{http://www.w3.org/2001/XMLSchema}"
        for doc, (name, _) in CCS_XSD_SHA256.items():
            with self.subTest(doc=doc):
                base = self.REPO / self.FAMILY / doc
                schema = ET.fromstring((base / "schema" / name).read_bytes())
                roots = [e.get("name") for e in schema.findall(f"{xs}element")]
                self.assertEqual(1, len(roots), f"o XSD de {doc} deveria definir um só elemento raiz: {roots}")

                template = (base / "template.tpl").read_bytes().decode("utf-8")
                found = re.findall(r'^<(\w+) xmlns="([^"]+)">', template, re.MULTILINE)
                self.assertEqual([(roots[0], schema.get("targetNamespace"))], found,
                                 f"o template de {doc} deveria abrir só com a raiz e o namespace do XSD")

    @staticmethod
    def fold_contas(consolidation: dict, rows: list[dict]) -> list[dict]:
        """Um modelo mínimo do que o motor faz com as linhas de UMA fonte de `contas` e de `vinculos`.

        O contrato não declara `withinSource`, então a consolidação não roda numa fonte só: as linhas ficam como
        vieram, e o motor as ordena pela chave, como texto, em ordem de bytes (reporter
        `pkg/reporter/binding/materialize.go`, `sortByKeys`; a linha sem valor numa chave vai primeiro). Uma chave
        repetida recusa a geração na conferência do grão (RPT-0138, `contract/rendercontext.go`). É um modelo do
        que o contrato declara, não o motor.
        """
        if "withinSource" in consolidation:
            raise ValueError("o contrato declara withinSource: este modelo não o conhece")
        key = consolidation["key"]
        seen: set[tuple] = set()
        for row in rows:
            identity = tuple(row[k] for k in key)
            if identity in seen:
                raise ValueError("this combination arrived more than once")
            seen.add(identity)
        return sorted(rows, key=lambda r: tuple("" if r[k] is None else str(r[k]) for k in key))

    def test_accs001_contas_keeps_an_account_re_registered_to_another_holder_apart(self) -> None:
        """Uma conta apagada do titular D1 e cadastrada de novo no titular D2 sai em duas linhas, sem recusar.

        O Midaz só confere unicidade entre instrumentos VIVOS, então o apagado e o vivo repartem participante e
        conta. Cada instrumento é uma linha (o id do instrumento é a primeira parte da chave), e o titular continua na
        chave, como o template do br-ccs, que lê um instrumento por vez.
        """
        contract = yaml.safe_load((self.REPO / self.FAMILY / "accs001" / "contract.yaml").read_text(encoding="utf-8"))
        contas = next(d for d in contract["datasets"] if d["name"] == "contas")
        consolidation = contas["consolidation"]

        def row(titular: str, removido: str | None, abertura: str | None, instrumento: str) -> dict:
            base = {name: None for name in (f["name"] for f in contas["fields"])}
            return {**base, "participante": "12345678", "conta": "123", "titularDocumento": titular,
                    "abertura": abertura, "criadaEm": abertura, "removidoEm": removido, "instrumentoId": instrumento}

        apagada = row("11111111111", "2026-03-01", "2020-01-01", "i1")
        nova = row("22222222222", None, None, "i2")
        folded = self.fold_contas(consolidation, [apagada, nova])
        self.assertEqual(
            [("11111111111", "2026-03-01"), ("22222222222", None)],
            sorted(((r["titularDocumento"], r["removidoEm"]) for r in folded), key=lambda t: t[0]),
            "o instrumento apagado de D1 e o vivo de D2 deveriam sair em duas linhas")
        self.assertEqual(contas["grain"], consolidation["key"], "o grain é a chave da consolidação")
        self.assertEqual("instrumentoId", consolidation["key"][0], "o id do instrumento é a primeira parte da chave")

        # A mesma conta do mesmo titular, apagada e cadastrada de novo: dois instrumentos, duas linhas. A chave pelo
        # número juntava as duas e o arquivo saía sem o fim do período antigo e o início do novo.
        same = self.fold_contas(consolidation, [apagada, row("11111111111", None, "2026-12-08", "i3")])
        self.assertEqual(["2026-03-01", None], sorted((r["removidoEm"] for r in same), key=lambda v: v or "z"),
                         "o apagado e o que o substituiu, do mesmo titular, são duas linhas")

        # A mesma linha de instrumento chegada duas vezes repete a chave e recusa a geração.
        with self.assertRaisesRegex(ValueError, "more than once"):
            self.fold_contas(consolidation, [apagada, dict(apagada)])

    def test_accs001_vinculos_keeps_the_bond_of_each_instrument_apart(self) -> None:
        """O vínculo da era do instrumento apagado sobrevive ao do instrumento vivo, mesmo com a mesma conta.

        O Midaz só confere unicidade entre instrumentos VIVOS: o instrumento apagado de D1 e o vivo de D2 (ou o
        apagado e o que o substituiu, do mesmo titular) repartem participante e conta, e a mesma parte ligada, com o
        mesmo papel e início, consta nos dois. Com o id do instrumento na chave de `vinculos`, cada instrumento
        tem o seu vínculo: o da era antiga (que o template de hoje, lendo um instrumento por vez, emite com o fim
        do apagamento) não some do arquivo. A chave espelha a de `contas`.
        """
        contract = yaml.safe_load((self.REPO / self.FAMILY / "accs001" / "contract.yaml").read_text(encoding="utf-8"))
        vinculos = next(d for d in contract["datasets"] if d["name"] == "vinculos")
        consolidation = vinculos["consolidation"]

        def row(titular: str, conta_removido: str | None, instrumento: str) -> dict:
            base = {name: None for name in (f["name"] for f in vinculos["fields"])}
            return {**base, "participante": "12345678", "conta": "123", "documento": "33333333333",
                    "inicio": "2021-01-01", "papel": "LEGAL_REPRESENTATIVE", "titularDocumento": titular,
                    "contaRemovidoEm": conta_removido, "instrumentoId": instrumento}

        era_d1 = row("11111111111", "2026-03-01", "i1")
        era_d2 = row("22222222222", None, "i2")
        folded = self.fold_contas(consolidation, [era_d1, era_d2])
        self.assertEqual(
            [("11111111111", "2026-03-01"), ("22222222222", None)],
            sorted(((r["titularDocumento"], r["contaRemovidoEm"]) for r in folded), key=lambda t: t[0]),
            "o vínculo da era de D1 e o da era de D2 deveriam sair em duas linhas")

        same = self.fold_contas(consolidation, [era_d1, row("11111111111", None, "i3")])
        self.assertEqual(["2026-03-01", None], sorted((r["contaRemovidoEm"] for r in same), key=lambda v: v or "z"),
                         "o vínculo do apagado e o do que o substituiu, do mesmo titular, são duas linhas")

        with self.assertRaisesRegex(ValueError, "more than once"):
            self.fold_contas(consolidation, [era_d1, dict(era_d1)])

        # A mesma pessoa, com o mesmo papel e início, ligada duas vezes ao MESMO instrumento: duas partes, com dois ids
        # (o Midaz grava um por parte), duas linhas. O template as escreve uma vez, como o de hoje (a prova byte a byte,
        # `fk-`, `fw-`, `fx-` e `fy-`). A mesma parte lida duas vezes (o mesmo id) continua recusada.
        first, second = {**era_d1, "parteId": "p1"}, {**era_d1, "parteId": "p2"}
        self.assertEqual(["p1", "p2"], [r["parteId"] for r in self.fold_contas(consolidation, [second, first])],
                         "a parte repetida são duas linhas, na ordem dos ids")
        with self.assertRaisesRegex(ValueError, "more than once"):
            self.fold_contas(consolidation, [first, dict(first)])

        # As partes de um instrumento saem na ordem dos ids, e não na do documento, do início e do papel: com o id da
        # parte antes deles na chave, a lista do cadastro (a ordem dos ids) é a ordem do arquivo.
        late = {**era_d1, "parteId": "p1", "documento": "33333333333", "inicio": "2026-12-07"}
        early = {**era_d1, "parteId": "p2", "documento": "33333333333", "inicio": "2026-12-02"}
        self.assertEqual(["2026-12-07", "2026-12-02"],
                         [r["inicio"] for r in self.fold_contas(consolidation, [early, late])])

    # --- ACCS001: a identidade da conta é o id do instrumento; a agência e o número levam o marcador do vazio ---

    # O marcador do vazio na agência e no número da conta. É o texto que o motor escreve no lugar do valor em branco
    # ANTES de unir as linhas pela chave (`whenBlank`). Nenhum dos dois chega ao arquivo: o template do ACCS001 não os
    # lê. O marcador não junta instrumentos: o id do instrumento (o `_id` do alias no CRM, `instrumentoId`) é a
    # primeira parte da chave e os distingue, como o arquivo de hoje do br-ccs, que lê um instrumento por vez.
    ACCS001_MARKER = "-"
    # Os campos que o CRM do Midaz guarda cifrados (`crmfields` do Reporter). O campo de uma tabela juntada não é aberto.
    CRM_ENCRYPTED_COLUMNS = frozenset({
        "document", "name", "contact.primary_email", "contact.secondary_email", "contact.mobile_phone",
        "contact.other_phone", "legal_person.representative.name", "legal_person.representative.document",
        "legal_person.representative.email", "natural_person.mother_name", "natural_person.father_name",
        "natural_person.monthly_gross_income.value", "banking_details.account", "banking_details.iban",
        "regulatory_fields.participant_document", "related_parties.document",
    })
    ACCS001_ACCOUNT_KEY = ["instrumentoId", "participante", "agencia", "conta", "titularDocumento"]
    ACCS001_BOND_KEY = ["instrumentoId", "participante", "agencia", "conta", "titularDocumento", "parteId", "documento", "inicio", "papel"]

    def _accs001_files(self) -> tuple[dict, dict, str]:
        base = self.REPO / self.FAMILY / "accs001"
        return (yaml.safe_load((base / "contract.yaml").read_text(encoding="utf-8")),
                yaml.safe_load((base / "binding.example.yaml").read_text(encoding="utf-8")),
                (base / "template.tpl").read_text(encoding="utf-8"))

    def _accs001_marker_findings(self, contract: dict, binding: dict, template: str) -> list[str]:
        """O que falta para o id do instrumento ser a identidade da conta, para a agência e o número entrarem na
        chave sem travar o arquivo do dia nem vazar para ele, e o que sobra no contrato."""
        found = []
        sets = {d["name"]: d for d in contract["datasets"]}
        for name, key in (("contas", self.ACCS001_ACCOUNT_KEY), ("vinculos", self.ACCS001_BOND_KEY)):
            dataset = sets[name]
            if dataset["consolidation"]["key"] != key:
                found.append(f"a chave de {name} é {dataset['consolidation']['key']}, e devia ser {key}")
            if dataset["grain"] != dataset["consolidation"]["key"]:
                found.append(f"o grain de {name} não é a chave da consolidação")
            if "withinSource" in dataset["consolidation"]:
                found.append(f"{name} declara withinSource: com o id na chave nenhuma fonte repete a chave de propósito")
            for field in ("agencia", "conta", "instrumentoId"):
                if field in dataset["consolidation"].get("columns", {}):
                    found.append(f"{name}.{field} é chave e não pode ser coluna dobrada")
            declared = {f["name"]: f for f in dataset["fields"]}
            for field in ("agencia", "conta", "instrumentoId"):
                if field not in declared:
                    found.append(f"{name} não declara o campo {field}")
                elif declared[field].get("required") is not True:
                    found.append(f"{name}.{field} é chave e é obrigatório")
            mapped = binding["datasets"][name]["fields"]
            for field in ("agencia", "conta"):
                if mapped.get(field, {}).get("whenBlank") != self.ACCS001_MARKER:
                    found.append(f"{name}.{field} do binding não escreve o marcador '{self.ACCS001_MARKER}' no vazio")
            if mapped.get("instrumentoId") != {"from": "query", "column": "_id"}:
                found.append(f"{name}.instrumentoId do binding não lê o `_id` do instrumento: {mapped.get('instrumentoId')}")
            if "whenBlank" in mapped.get("instrumentoId", {}):
                found.append(f"{name}.instrumentoId do binding tem marcador do vazio: o id não pode faltar")
            query = next(q for q in binding["queries"] if q["name"] == name)
            for column in ("_id", "banking_details.branch", "banking_details.account"):
                if column not in query["select"]:
                    found.append(f"a consulta {name} não lê {column}")
        # O id da parte: o `_id` da parte relacionada, lido pela consulta de vínculos, obrigatório e na chave depois do titular
        # (a mesma parte listada duas vezes são duas linhas, e as partes de um instrumento saem na ordem dos ids).
        bonds = sets["vinculos"]
        declared = {f["name"]: f for f in bonds["fields"]}
        if "parteId" not in declared:
            found.append("vinculos não declara o campo parteId")
        elif declared["parteId"].get("required") is not True:
            found.append("vinculos.parteId é chave e é obrigatório")
        if "parteId" in bonds["consolidation"].get("columns", {}):
            found.append("vinculos.parteId é chave e não pode ser coluna dobrada")
        mapped_party = binding["datasets"]["vinculos"]["fields"].get("parteId")
        if mapped_party != {"from": "query", "column": "related_parties._id"}:
            found.append(f"vinculos.parteId do binding não lê o `_id` da parte relacionada: {mapped_party}")
        vinculos_query = next(q for q in binding["queries"] if q["name"] == "vinculos")
        if "related_parties._id" not in vinculos_query["select"]:
            found.append("a consulta vinculos não lê related_parties._id")
        if "related_parties._id" in next(q for q in binding["queries"] if q["name"] == "contas")["select"]:
            found.append("a consulta contas lê related_parties._id: só os vínculos têm parte")
        if re.search(r"\.(agencia|conta|instrumentoId|parteId)\b", template):
            found.append("o template lê a agência, o número da conta, o id do instrumento ou o da parte: o marcador ou o id poderia chegar ao arquivo")
        return found

    def test_accs001_keys_carry_the_instrument_id_and_the_blank_agency_and_number_get_a_marker_that_never_reaches_the_file(self) -> None:
        contract, binding, template = self._accs001_files()
        self.assertEqual([], self._accs001_marker_findings(contract, binding, template))

    def test_accs001_key_and_marker_are_caught_when_one_of_them_is_dropped(self) -> None:
        def drop_key(name: str, field: str):
            def apply(c: dict, b: dict, t: str) -> str:
                dataset = next(d for d in c["datasets"] if d["name"] == name)
                dataset["consolidation"]["key"].remove(field)
                dataset["grain"].remove(field)
                return t
            return apply

        def drop_marker(name: str, field: str):
            def apply(c: dict, b: dict, t: str) -> str:
                del b["datasets"][name]["fields"][field]["whenBlank"]
                return t
            return apply

        def drop_select(name: str, column: str):
            def apply(c: dict, b: dict, t: str) -> str:
                next(q for q in b["queries"] if q["name"] == name)["select"].remove(column)
                return t
            return apply

        def unmap_id(name: str):
            def apply(c: dict, b: dict, t: str) -> str:
                del b["datasets"][name]["fields"]["instrumentoId"]
                return t
            return apply

        def id_from_another_column(name: str):
            def apply(c: dict, b: dict, t: str) -> str:
                b["datasets"][name]["fields"]["instrumentoId"]["column"] = "account_id"
                return t
            return apply

        def id_not_first(name: str):
            def apply(c: dict, b: dict, t: str) -> str:
                dataset = next(d for d in c["datasets"] if d["name"] == name)
                dataset["consolidation"]["key"].append(dataset["consolidation"]["key"].pop(0))
                dataset["grain"].append(dataset["grain"].pop(0))
                return t
            return apply

        def prefer_within_source(c: dict, b: dict, t: str) -> str:
            next(d for d in c["datasets"] if d["name"] == "contas")["consolidation"]["withinSource"] = {
                "prefer": {"field": "removidoEm", "order": "descending", "empty": "first"}}
            return t

        def leak(field: str):
            def apply(c: dict, b: dict, t: str) -> str:
                return t.replace("{{ c.titularRemovidoEm }};", "{{ c.titularRemovidoEm }}{{ c.%s }};" % field, 1)
            return apply

        def fold_agency(c: dict, b: dict, t: str) -> str:
            next(d for d in c["datasets"] if d["name"] == "contas")["consolidation"]["columns"]["agencia"] = "first"
            return t

        def party_id_from_another_column(c: dict, b: dict, t: str) -> str:
            b["datasets"]["vinculos"]["fields"]["parteId"]["column"] = "related_parties.document"
            return t

        def party_id_optional(c: dict, b: dict, t: str) -> str:
            next(f for d in c["datasets"] if d["name"] == "vinculos" for f in d["fields"] if f["name"] == "parteId")["required"] = False
            return t

        def party_id_before_the_holder(c: dict, b: dict, t: str) -> str:
            dataset = next(d for d in c["datasets"] if d["name"] == "vinculos")
            for part in (dataset["grain"], dataset["consolidation"]["key"]):
                part.remove("parteId")
                part.insert(part.index("titularDocumento"), "parteId")
            return t

        mutants = {
            "id da parte fora da chave de vínculos": drop_key("vinculos", "parteId"),
            "`_id` da parte fora do select de vínculos": drop_select("vinculos", "related_parties._id"),
            "id da parte sem mapeamento": lambda c, b, t: (b["datasets"]["vinculos"]["fields"].pop("parteId"), t)[1],
            "id da parte lido de outra coluna": party_id_from_another_column,
            "id da parte opcional": party_id_optional,
            "id da parte antes do titular": party_id_before_the_holder,
            "template que imprime o id da parte": leak("parteId"),
            "id fora da chave de contas": drop_key("contas", "instrumentoId"),
            "id fora da chave de vínculos": drop_key("vinculos", "instrumentoId"),
            "id no fim da chave de contas": id_not_first("contas"),
            "id no fim da chave de vínculos": id_not_first("vinculos"),
            "chave de contas sem a agência": drop_key("contas", "agencia"),
            "chave de vínculos sem a agência": drop_key("vinculos", "agencia"),
            "`_id` fora do select de contas": drop_select("contas", "_id"),
            "`_id` fora do select de vínculos": drop_select("vinculos", "_id"),
            "id de contas sem mapeamento": unmap_id("contas"),
            "id de vínculos sem mapeamento": unmap_id("vinculos"),
            "id de contas lido de outra coluna": id_from_another_column("contas"),
            "agência de contas sem marcador": drop_marker("contas", "agencia"),
            "número de contas sem marcador": drop_marker("contas", "conta"),
            "agência de vínculos sem marcador": drop_marker("vinculos", "agencia"),
            "número de vínculos sem marcador": drop_marker("vinculos", "conta"),
            "vínculos sem ler a agência": drop_select("vinculos", "banking_details.branch"),
            "contas com preferência dentro da fonte": prefer_within_source,
            "template que imprime a agência": leak("agencia"),
            "template que imprime o número": leak("conta"),
            "template que imprime o id": leak("instrumentoId"),
            "agência chave e coluna dobrada": fold_agency,
        }
        for label, mutate in mutants.items():
            with self.subTest(label=label):
                contract, binding, template = self._accs001_files()
                mutated = mutate(contract, binding, template)
                self.assertNotEqual(
                    [], self._accs001_marker_findings(contract, binding, mutated),
                    f"{label} deveria reprovar")
        # o mutante do vazamento só vale se a troca aconteceu
        _, _, template = self._accs001_files()
        self.assertIn("{{ c.titularRemovidoEm }};", template)

    # O participante vazio. O Midaz aceita o documento do participante do instrumento vazio, e o campo é obrigatório e
    # parte da chave: sem um marcador, uma linha só recusa o arquivo do dia inteiro. O marcador (`whenBlank`) é
    # alfanumérico, porque o campo se normaliza antes da chave, e tem menos de oito caracteres, porque a base de um
    # participante tem oito e o marcador não pode casar com o espelho nem com o conglomerado: o instrumento fica fora
    # do arquivo, como no de hoje. A prova byte a byte é a dos cenários `cg-`, `ch-`, `ci-` e `cj-`.
    ACCS001_PARTICIPANT_MARKER = "SEMPART"

    def _accs001_participant_findings(self, binding: dict) -> list[str]:
        found = []
        for name in ("contas", "vinculos"):
            marker = binding["datasets"][name]["fields"]["participante"].get("whenBlank")
            if marker != self.ACCS001_PARTICIPANT_MARKER:
                found.append(f"{name}.participante do binding não escreve o marcador '{self.ACCS001_PARTICIPANT_MARKER}' no vazio: "
                             f"{marker!r}")
                continue
            if not re.fullmatch(r"[0-9A-Za-z]{1,7}", marker):
                found.append(f"o marcador do participante de {name} não é alfanumérico de até 7 caracteres: {marker!r}")
        return found

    def test_accs001_blank_participant_gets_a_marker_that_matches_no_participant_base(self) -> None:
        _, binding, template = self._accs001_files()
        self.assertEqual([], self._accs001_participant_findings(binding))
        # o marcador não pode ser uma base de participante (8 caracteres), nem chegar ao arquivo pelo template
        self.assertLess(len(self.ACCS001_PARTICIPANT_MARKER), 8)
        self.assertNotIn(self.ACCS001_PARTICIPANT_MARKER, template)

    def test_accs001_blank_participant_marker_is_caught_when_dropped_or_changed(self) -> None:
        def drop(name: str):
            def apply(b: dict) -> None:
                del b["datasets"][name]["fields"]["participante"]["whenBlank"]
            return apply

        def change(name: str, marker: str):
            def apply(b: dict) -> None:
                b["datasets"][name]["fields"]["participante"]["whenBlank"] = marker
            return apply

        mutants = {
            "contas sem marcador": drop("contas"),
            "vínculos sem marcador": drop("vinculos"),
            "marcador de contas com a pontuação do campo": change("contas", "-"),
            "marcador de vínculos de oito caracteres": change("vinculos", "SEMPARTI"),
            "marcador de vínculos diferente do de contas": change("vinculos", "SEMBASE"),
        }
        for label, mutate in mutants.items():
            with self.subTest(label=label):
                _, binding, _ = self._accs001_files()
                mutate(binding)
                self.assertNotEqual([], self._accs001_participant_findings(binding), f"{label} deveria reprovar")

    # Os documentos das pessoas de um relacionamento. O Midaz grava o documento de uma parte como veio (só confere que
    # não é vazio) e o retrato de liminares traz o documento na forma canônica do br-ccs (letras em maiúsculas, nada
    # além de letras e dígitos). Se o contrato não normaliza o documento, uma parte protegida gravada em minúsculas, com
    # tab ou espaço sem quebra nas bordas ou com sublinhado no meio não casa com a liminar, e o arquivo imprime o nome
    # dela no lugar de `SitInfDettVincd` 01. O motor aplica o `normalize` do campo antes de a conferência do template ler
    # o valor, e as duas pontas de toda comparação (parte × liminar, pessoa consultada × titular, parte × titular) passam
    # a ter a mesma forma. A prova byte a byte é a dos cenários `ck-` a `cv-` (`tools/ccs_parity`).
    CANONICAL_DOCUMENTS = {
        "ccs0002": (("alvo", "documentoConsultado"), ("liminares", "documento"), ("contas", "titularDocumento"),
                    ("partes", "documento")),
        "accs005": (("alvo", "documentoConsultado"), ("liminares", "documento"), ("contas", "titularDocumento"),
                    ("partes", "documento")),
        "ccs0004": (("liminares", "documento"), ("contas", "titularDocumento"), ("titulares", "documento"),
                    ("partes", "documento")),
    }

    def _canonical_document_findings(self, doc: str, contract: dict) -> list[str]:
        found = []
        for dataset, field in self.CANONICAL_DOCUMENTS[doc]:
            declared = next((f for d in contract["datasets"] if d["name"] == dataset for f in d["fields"]
                             if f["name"] == field), None)
            if declared is None:
                found.append(f"{dataset}.{field} não existe no contrato")
            elif declared.get("normalize") != "alphanumeric":
                found.append(f"{dataset}.{field} não declara `normalize: alphanumeric`: {declared.get('normalize')!r}")
        return found

    def _contract_file(self, doc: str) -> dict:
        return yaml.safe_load((self.REPO / self.FAMILY / doc / "contract.yaml").read_text(encoding="utf-8"))

    def test_the_documents_of_the_people_of_a_relationship_are_canonical_before_the_injunction_is_checked(self) -> None:
        for doc in self.CANONICAL_DOCUMENTS:
            with self.subTest(doc=doc):
                self.assertEqual([], self._canonical_document_findings(doc, self._contract_file(doc)))

    def test_a_document_that_loses_its_normalization_is_caught(self) -> None:
        for doc, fields in self.CANONICAL_DOCUMENTS.items():
            for dataset, field in fields:
                with self.subTest(doc=doc, field=f"{dataset}.{field}"):
                    contract = self._contract_file(doc)
                    declared = next(f for d in contract["datasets"] if d["name"] == dataset for f in d["fields"]
                                    if f["name"] == field)
                    declared.pop("normalize", None)
                    self.assertNotEqual([], self._canonical_document_findings(doc, contract))
                    declared["normalize"] = "digits"
                    self.assertNotEqual([], self._canonical_document_findings(doc, contract),
                                        "`digits` apaga as letras do CNPJ alfanumérico")

    def test_accs001_contas_files_every_instrument_apart_whatever_its_number_and_agency(self) -> None:
        """Cada instrumento é uma linha: o mesmo número em duas agências, a conta sem agência, a conta sem número,
        duas vivas de mesmo número e a apagada ao lado da que a substituiu.

        O marcador entra ANTES da união pela chave (como `materialize` o escreve), então a conta sem agência e a sem
        número têm uma chave. O que decide é o id do instrumento: nenhum marcador junta duas contas. Quem prova que o
        arquivo sai como o de hoje são os cenários `t-`, `u-`, `x-`, `z-` e `fa-` a `fd-` da prova byte a byte
        (`tools/ccs_parity`).
        """
        contract, binding, _ = self._accs001_files()
        contas = next(d for d in contract["datasets"] if d["name"] == "contas")
        consolidation = contas["consolidation"]
        marker = binding["datasets"]["contas"]["fields"]["agencia"]["whenBlank"]
        self.assertEqual(marker, binding["datasets"]["contas"]["fields"]["conta"]["whenBlank"])

        def row(agencia, conta, instrumento: str, removido: str | None = None) -> dict:
            base = {name: None for name in (f["name"] for f in contas["fields"])}
            return {**base, "participante": "12345678", "titularDocumento": "11111111111", "removidoEm": removido,
                    "agencia": agencia or marker, "conta": conta or marker, "instrumentoId": instrumento}

        two = self.fold_contas(consolidation, [row("0001", "123", "i1"), row("0002", "123", "i2")])
        self.assertEqual(["0001", "0002"], sorted(r["agencia"] for r in two),
                         "o mesmo número em duas agências deveria sair em duas linhas")

        payment = self.fold_contas(consolidation, [row(None, "123", "i1"), row("0001", "123", "i2")])
        self.assertEqual(sorted([marker, "0001"]), sorted(r["agencia"] for r in payment),
                         "a conta sem agência deveria ter a sua linha, com o marcador")

        # A conta sem número, o marcador no lugar do número: com o id na chave, duas contas sem número da mesma
        # agência e titular, sejam vivas ou uma apagada e uma viva, ficam em duas linhas e o fim do apagado
        # continua no arquivo.
        numberless = self.fold_contas(consolidation, [row("0001", None, "i1", "2026-12-05"), row("0001", None, "i2")])
        self.assertEqual(["2026-12-05", None], sorted((r["removidoEm"] for r in numberless), key=lambda v: v or "z"),
                         "com o id na chave, o marcador no número não junta o apagado e o vivo")

        live = self.fold_contas(consolidation, [row("0001", "123", "i1"), row("0001", "123", "i2")])
        self.assertEqual(["i1", "i2"], [r["instrumentoId"] for r in live], "duas vivas de mesmo número são duas linhas")

        replaced = self.fold_contas(consolidation, [row("0001", "123", "i1", "2026-03-01"), row("0001", "123", "i2")])
        self.assertEqual(["2026-03-01", None], sorted((r["removidoEm"] for r in replaced), key=lambda v: v or "z"),
                         "o apagado e o que o substituiu, de mesmo número, são duas linhas")

        # A ordem das linhas é a da chave como texto, e o id é a primeira parte dela: as linhas saem na ordem dos ids,
        # a ordem em que o CRM guarda os instrumentos (o `_id` é um UUID v7, que cresce com a criação), e não na do
        # número da conta. Dois instrumentos de números diferentes, em ordem de texto inversa à dos ids, saem na ordem
        # dos ids; as operações de uma pessoa saem então na ordem do arquivo de hoje. Com os ids fora da ordem em que
        # o cadastro entrega os instrumentos, a ordem é a dos ids: é a diferença
        # `ordem-dos-periodos-por-id-do-instrumento` do manual.
        by_id = self.fold_contas(consolidation, [row("0001", "10001-1", "c9"), row("0001", "20002-2", "c1")])
        self.assertEqual(["c1", "c9"], [r["instrumentoId"] for r in by_id],
                         "o número da conta não ordena antes do id do instrumento")
        same_number = self.fold_contas(consolidation, [row("0001", "123", "c9"), row("0001", "123", "c1")])
        self.assertEqual(["c1", "c9"], [r["instrumentoId"] for r in same_number])

    @staticmethod
    def _field_sources(dataset: dict) -> list[tuple[str, dict]]:
        """Cada (campo, origem) de um conjunto do binding: a leitura principal e as de cada fonte adicional (`also`)."""
        out = [(field, source) for field, source in (dataset.get("fields") or {}).items()]
        for extra in dataset.get("also") or []:
            out += [(field, source) for field, source in extra["fields"].items()]
        return out

    ACCS001_REPORTER_FLOOR = "4.16.0-beta.5"
    ACCS001_FLOOR_GAP = "motor-sem-marcador-de-vazio"

    def _blank_marker_floor_findings(self, contract: dict, bindings: list[dict], manual: str) -> list[str]:
        """Quem escreve o marcador com `whenBlank`, em qualquer mapeamento de exemplo, diz, no contrato e no
        manual, o Reporter mínimo que o traz."""
        uses = [f"{name}.{field}" for binding in bindings for name, dataset in binding["datasets"].items()
                for field, source in self._field_sources(dataset) if "whenBlank" in source]
        if not uses:
            return []
        found = []
        gaps = {g["id"]: " ".join(g["description"].split()) for g in contract.get("knownGaps") or []}
        if self.ACCS001_FLOOR_GAP not in gaps:
            found.append(f"o contrato usa whenBlank ({uses[0]}) e não registra '{self.ACCS001_FLOOR_GAP}' em knownGaps")
        elif self.ACCS001_REPORTER_FLOOR not in gaps[self.ACCS001_FLOOR_GAP]:
            found.append(f"a lacuna '{self.ACCS001_FLOOR_GAP}' não diz o Reporter {self.ACCS001_REPORTER_FLOOR}")
        flat = " ".join(manual.split())
        if f"Versão mínima do Reporter: {self.ACCS001_REPORTER_FLOOR}" not in flat:
            found.append(f"o manual não diz 'Versão mínima do Reporter: {self.ACCS001_REPORTER_FLOOR}'")
        return found

    def test_accs001_states_the_reporter_version_that_has_the_blank_marker(self) -> None:
        contract, binding, _ = self._accs001_files()
        manual = self._manual("accs001")
        self.assertEqual([], self._blank_marker_floor_findings(contract, [binding], manual))
        # o que ele escreve é o marcador do `whenBlank`: sem ele a regra não vale, e com ele sem a lacuna reprova
        self.assertTrue(any("whenBlank" in s for d in binding["datasets"].values() for s in d["fields"].values()))
        without_gap = {**contract, "knownGaps": [g for g in contract["knownGaps"] if g["id"] != self.ACCS001_FLOOR_GAP]}
        self.assertNotEqual([], self._blank_marker_floor_findings(without_gap, [binding], manual))
        older = {**contract, "knownGaps": [
            {**g, "description": g["description"].replace(self.ACCS001_REPORTER_FLOOR, "4.15.0")}
            if g["id"] == self.ACCS001_FLOOR_GAP else g for g in contract["knownGaps"]]}
        self.assertNotEqual([], self._blank_marker_floor_findings(older, [binding], manual))
        self.assertNotEqual([], self._blank_marker_floor_findings(
            contract, [binding], manual.replace("Versão mínima do Reporter", "Reporter")))

    def test_accs001_contract_says_the_instrument_id_is_the_identity_and_what_is_left_of_the_old_refusals(self) -> None:
        contract, _, _ = self._accs001_files()
        gaps = {g["id"]: " ".join(g["description"].split()) for g in contract["knownGaps"]}
        # As duas lacunas da chave pelo número (a recusa do instrumento sem número e o recriado sem arquivo no meio)
        # deixaram de existir: com o id na chave, o arquivo sai como o de hoje nos dois casos.
        for gone in ("instrumento-sem-conta", "instrumento-recriado-sem-arquivo-no-meio"):
            self.assertNotIn(gone, gaps, f"a lacuna `{gone}` não vale mais")
        source = (self.REPO / self.FAMILY / "accs001" / "contract.yaml").read_text(encoding="utf-8")
        flat = " ".join(re.sub(r"(?m)^\s*#\s?", "", source).split())
        for needle in ("A IDENTIDADE DE UMA CONTA É O ID DO INSTRUMENTO", "o `_id` do alias", "o `account_id` pode ser reaproveitado",
                       "NÃO há `withinSource`", "conferência do grão", "id estável por instrumento",
                       "uma conta vive numa base só"):
            with self.subTest(needle=needle):
                self.assertIn(needle, flat)
        for needle in ("aprovado pelo produto em 2026-12-21 como temporário", "não habilitar este documento para um cliente",
                       "usar outra coluna quando vazia", "combinar com alerta"):
            self.assertNotIn(needle, flat, f"o contrato não fala mais de '{needle}'")
        # O que ainda vale: o piso do motor (whenBlank) e as três diferenças de ordem, aprovadas pelo produto em
        # 2026-12-22. A parte repetida no mesmo instrumento deixou de ser diferença: o id da parte, na chave, a
        # distingue, e o arquivo sai com a pessoa uma vez, como o de hoje.
        for gap in ("motor-sem-marcador-de-vazio", "ordem-dos-periodos-por-id-do-instrumento",
                    "contas-antes-das-partes-na-ordem-da-pessoa", "ordem-das-partes-no-instrumento",
                    "chave-da-conta-como-escrita"):
            self.assertIn(gap, gaps)
        self.assertNotIn("parte-repetida-no-instrumento", gaps, "a parte repetida sai como hoje: a lacuna não vale mais")
        for gap in ("ordem-dos-periodos-por-id-do-instrumento", "contas-antes-das-partes-na-ordem-da-pessoa",
                    "ordem-das-partes-no-instrumento"):
            self.assertIn("aprovada pelo produto em 2026-12-22", gaps[gap], f"`{gap}` consta como aprovada")
            self.assertNotIn("Ainda não aprovada", gaps[gap])
        self.assertIn("na agência e no número da conta", gaps["motor-sem-marcador-de-vazio"])
        # a fonte adicional: id estável por instrumento e uma conta numa base só
        self.assertIn("id estável por instrumento", gaps["chave-da-conta-como-escrita"])
        self.assertIn("uma conta vive numa base só", gaps["chave-da-conta-como-escrita"])
        contas = next(d for d in contract["datasets"] if d["name"] == "contas")
        self.assertNotIn("withinSource", contas["consolidation"])

    def test_the_accs001_manual_states_the_identity_the_markers_and_what_is_left_of_the_old_refusals(self) -> None:
        manual = self._manual("accs001")
        flat = " ".join(manual.split())
        needed = {
            "a chave nova": "`[instrumentoId, participante, agencia, conta, titularDocumento]`",
            "a identidade é o id": "A identidade da conta é o id do instrumento",
            "o `_id` do alias": "Só o `_id` do alias distingue o instrumento apagado da sua recriação",
            "por que o número não identifica": "o número da conta não é impresso",
            "o arquivo é por pessoa e participante": "O arquivo é por pessoa e participante",
            "o marcador": "marcador `-` (`whenBlank`",
            "o marcador não junta": "o marcador não junta nada",
            "o motor ordena pela chave": "ordena as linhas de `contas` e de `vinculos` pela chave, como texto",
            "a fonte adicional: id estável": "id estável por instrumento",
            "a fonte adicional: uma conta numa base só": "uma conta vive numa base só",
            "o id da parte na chave": "`[instrumentoId, participante, agencia, conta, titularDocumento, parteId, documento, inicio, papel]`",
            "a identidade da parte é o id dela": "A identidade da parte é o id dela",
            "a parte repetida sai uma vez": "ligada duas vezes ao mesmo instrumento, com o mesmo papel e início, que sai uma vez",
            "o piso do Reporter": "Versão mínima do Reporter: 4.16.0-beta.5",
        }
        for label, text in needed.items():
            with self.subTest(label=label):
                self.assertIn(text, flat, f"o manual não diz {label}")
        # As duas diferenças aprovadas como temporárias e a condição de uso deixaram de existir.
        for gone in ("conta-exigida-e-unica", "instrumento-recriado-sem-arquivo-no-meio", "TEMPORÁRIA",
                     "Antes de habilitar este documento para um cliente", "usar outra coluna quando vazia",
                     "combinar com alerta", "### Diferenças aprovadas como temporárias"):
            with self.subTest(gone=gone):
                self.assertNotIn(gone, manual)
        # As diferenças que sobram da chave nova são só de ordem das operações de uma pessoa (os instrumentos fora da
        # ordem dos ids, a conta antes das partes, as partes do instrumento), e o produto as aprovou em 2026-12-22:
        # nenhuma diferença do ACCS001 está entre as ainda não aprovadas, e a parte repetida no mesmo instrumento
        # não é diferença, o arquivo sai como o de hoje.
        self.assertNotIn(self.UNAPPROVED_HEADING, manual)
        self.assertNotIn("(id: `parte-repetida-no-instrumento`)", manual)
        for gap_id in ("ordem-dos-periodos-por-id-do-instrumento", "contas-antes-das-partes-na-ordem-da-pessoa",
                       "ordem-das-partes-no-instrumento"):
            at = manual.index(f"(id: `{gap_id}`)")
            ends = [i for i in (manual.find("**Diferença", at + 1), manual.find("Outras diferenças", at + 1)) if i > 0]
            block = manual[at:min(ends)]
            self.assertIn("aprovado pelo produto em 2026-12-22", " ".join(block.split()), f"`{gap_id}` consta como aprovada")
            self.assertNotIn("Aprovação**: nenhuma", block)

    # --- CCS0002 e ACCS005: o id do instrumento e o id da parte na chave, o marcador só na agência, e a abertura ---

    PERSON_DOCS = ("ccs0002", "accs005")
    PERSON_BINDINGS = ("binding.example.yaml", "binding.base-externa.example.yaml")
    PERSON_ACCOUNT_KEY = ["instrumentoId"]
    PERSON_PARTY_KEY = ["instrumentoId", "parteId"]

    def _person_files(self, doc: str) -> tuple[dict, dict[str, dict], str]:
        base = self.REPO / self.FAMILY / doc
        return (yaml.safe_load((base / "contract.yaml").read_text(encoding="utf-8")),
                {name: yaml.safe_load((base / name).read_text(encoding="utf-8")) for name in self.PERSON_BINDINGS},
                (base / "template.tpl").read_text(encoding="utf-8"))

    def _person_key_findings(self, contract: dict, bindings: dict[str, dict], template: str) -> list[str]:
        """O que falta para o id do instrumento e o id da parte serem a identidade da conta e da parte, sem travar a
        geração nem vazar para o arquivo, e o que sobra na agência e no número da conta, que não identificam ninguém."""
        found = []
        sets = {d["name"]: d for d in contract["datasets"]}
        for name, key in (("contas", self.PERSON_ACCOUNT_KEY), ("partes", self.PERSON_PARTY_KEY)):
            dataset = sets[name]
            if dataset["consolidation"]["key"] != key:
                found.append(f"a chave de {name} é {dataset['consolidation']['key']}, e devia ser {key}")
            if dataset["grain"] != dataset["consolidation"]["key"]:
                found.append(f"o grain de {name} não é a chave da consolidação")
            if "withinSource" in dataset["consolidation"]:
                found.append(f"{name} declara withinSource: com o id na chave nenhuma fonte repete a chave de propósito")
            columns = dataset["consolidation"].get("columns", {})
            declared = {f["name"]: f for f in dataset["fields"]}
            for field in key:
                if field in columns:
                    found.append(f"{name}.{field} é chave e não pode ser coluna dobrada")
                if declared.get(field, {}).get("required") is not True:
                    found.append(f"{name}.{field} é chave e é obrigatório")
            for field in ("agencia", "conta"):
                if field not in columns:
                    found.append(f"{name}.{field} não é chave e precisa de regra de coluna na consolidação")
            if declared["agencia"].get("required") is not True:
                found.append(f"{name}.agencia é obrigatória: o marcador garante o valor")
        if sets["contas"]["fields"][[f["name"] for f in sets["contas"]["fields"]].index("conta")].get("required") is True:
            found.append("contas.conta é obrigatória: a conta sem número deixaria de sair como hoje")
        # A parte leva a fonte, como a conta: os ids das duas fontes são espaços diferentes, e a parte se liga à conta pelo
        # id do instrumento E pela fonte. A fonte não é chave (a mesma parte do mesmo instrumento nas duas fontes é uma
        # linha só, a da primeira, como a conta) e entra na consolidação como `first`, no mesmo domínio fechado de `contas`.
        source = next((f for f in sets["partes"]["fields"] if f["name"] == "fonte"), None)
        if source is None:
            found.append("partes não tem o campo `fonte`: a parte da base externa se ligaria à conta do Midaz de mesmo id")
        elif source.get("required") is not True or source.get("domain") != ["midaz", "base-externa"]:
            found.append("partes.fonte deve ser obrigatória e de domínio fechado [midaz, base-externa], como contas.fonte")
        if "fonte" in sets["partes"]["consolidation"]["key"]:
            found.append("partes.fonte está na chave: a parte repetida nas duas fontes viraria duas linhas")
        if sets["partes"]["consolidation"].get("columns", {}).get("fonte") != "first":
            found.append("partes.fonte precisa da regra `first` na consolidação, como contas.fonte")
        for file, binding in bindings.items():
            for name, id_fields in (("contas", ("instrumentoId",)), ("partes", ("instrumentoId", "parteId"))):
                for field, source in self._field_sources(binding["datasets"][name]):
                    if field == "agencia" and source.get("whenBlank") != self.ACCS001_MARKER:
                        found.append(f"{file}: {name}.agencia de uma leitura não escreve o marcador "
                                     f"'{self.ACCS001_MARKER}' no vazio")
                    if field == "conta" and "whenBlank" in source:
                        found.append(f"{file}: {name}.conta tem marcador do vazio: não é o número que identifica a conta")
                    if field in id_fields and "whenBlank" in source:
                        found.append(f"{file}: {name}.{field} tem marcador do vazio: o id não pode faltar")
                mapped = dict(self._field_sources(binding["datasets"][name]))
                for field in id_fields:
                    if field not in mapped:
                        found.append(f"{file}: {name} não mapeia {field}")
                    for extra in binding["datasets"][name].get("also") or []:
                        if field not in extra["fields"]:
                            found.append(f"{file}: uma fonte adicional de {name} não mapeia {field}: sem id estável ela não entra")
            main = binding["datasets"]["contas"]["fields"]
            if main.get("instrumentoId") != {"from": "query", "column": "_id"}:
                found.append(f"{file}: contas.instrumentoId não lê o `_id` do instrumento: {main.get('instrumentoId')}")
            main_parts = binding["datasets"]["partes"]["fields"]
            if main_parts.get("fonte") != {"from": "constant", "value": "midaz"}:
                found.append(f"{file}: partes.fonte não é a constante `midaz`: {main_parts.get('fonte')}")
            for extra in binding["datasets"]["partes"].get("also") or []:
                if extra["fields"].get("fonte") != {"from": "constant", "value": "base-externa"}:
                    found.append(f"{file}: a parte da base externa não escreve a constante `base-externa` em `fonte`")
            if main_parts.get("instrumentoId") != {"from": "query", "column": "_id"}:
                found.append(f"{file}: partes.instrumentoId não lê o `_id` do instrumento")
            if main_parts.get("parteId") != {"from": "query", "column": "related_parties._id"}:
                found.append(f"{file}: partes.parteId não lê o `_id` da parte relacionada: {main_parts.get('parteId')}")
            for query, column in (("contas_dados", "_id"), ("partes_dados", "_id"), ("partes_dados", "related_parties._id")):
                if column not in next(q for q in binding["queries"] if q["name"] == query)["select"]:
                    found.append(f"{file}: a consulta {query} não lê {column}")
            for q in binding["queries"]:
                if q.get("dataSource") != "plugin_crm":
                    continue
                for j in q.get("join") or []:
                    for column in (j.get("columns") or {}).values():
                        if column in self.CRM_ENCRYPTED_COLUMNS:
                            found.append(f"{file}: {q['name']} traz `{column}` por um junte de tabela, e o campo é cifrado no CRM: "
                                         "o Reporter recusa a leitura porque o campo de uma tabela juntada não é aberto")
            joins = next(q for q in binding["queries"] if q["name"] == "contas_dados").get("join", [])
            if joins != [{"query": "titulares_das_contas", "match": {"holder_id": "titular_id"}, "type": "left"}]:
                found.append(f"{file}: contas_dados não traz o nome do titular por um junte de consulta, de esquerda, que casa "
                             f"`holder_id` com `titular_id`: {joins}")
            holders = next((q for q in binding["queries"] if q["name"] == "titulares_das_contas"), None)
            if holders is None:
                found.append(f"{file}: falta a consulta titulares_das_contas, que lê o nome do titular aberto")
            else:
                if holders.get("dataSource") != "plugin_crm" or holders.get("table") != "holders":
                    found.append(f"{file}: titulares_das_contas não lê a tabela holders do CRM")
                if "_id" in holders.get("select", []):
                    found.append(f"{file}: titulares_das_contas seleciona `_id`: o junte o traria no lugar do `_id` do instrumento")
                if holders.get("select") != ["name"]:
                    found.append(f"{file}: titulares_das_contas deve selecionar só `name`: {holders.get('select')}")
                if [c.get("as") for c in holders.get("compute", [])] != ["titular_id"] or \
                        holders["compute"][0]["case"]["column"] != "_id" or \
                        holders["compute"][0]["case"]["otherwise"] != {"column": "_id"}:
                    found.append(f"{file}: titulares_das_contas não expõe o `_id` do titular como `titular_id`")
            if binding["datasets"]["contas"]["fields"].get("titularNome") != {"from": "query", "column": "name"}:
                found.append(f"{file}: contas.titularNome não lê o `name` que o junte de consulta traz")
        flat = " ".join(template.split())
        if "{% macro branch(c) %}" not in flat.replace("{%- macro branch(c) -%}", "{% macro branch(c) %}"):
            found.append("o template não tem a macro branch(c), que tira o marcador da agência")
        if re.search(r"<AgIF>\{\{ c\.agencia", template):
            found.append("o template imprime a agência sem tirar o marcador: `<AgIF>-</AgIF>` iria ao arquivo")
        if "not c.agencia" in template or "{%- if c.agencia %}" in template:
            found.append("o template confere a agência sem tirar o marcador: a conta sem agência passaria como se tivesse")
        if re.search(r"\b[a-z]\.(agencia|conta) [!=]= [a-z]\.(agencia|conta)\b", template):
            found.append("uma parte se liga à conta pela agência ou pelo número: duas contas de mesmo número trocariam as partes")
        if template.count("p.instrumentoId == c.instrumentoId") == 0:
            found.append("o template não liga a parte à conta pelo id do instrumento")
        if template.count("p.instrumentoId == c.instrumentoId") != template.count("p.fonte == c.fonte and p.instrumentoId == c.instrumentoId"):
            found.append("o template liga a parte à conta pelo id do instrumento sem a fonte: o id de uma fonte pode ser o mesmo texto "
                         "que o da outra, e a parte da base externa sairia vinculada à conta do Midaz")
        return found

    def test_person_documents_key_account_and_party_by_id_with_a_marker_that_never_reaches_the_file(self) -> None:
        for doc in self.PERSON_DOCS:
            with self.subTest(doc=doc):
                self.assertEqual([], self._person_key_findings(*self._person_files(doc)))

    def test_person_key_and_marker_are_caught_when_one_of_them_is_dropped(self) -> None:
        def drop_key(name: str, field: str):
            def apply(c: dict, b: dict, t: str) -> str:
                dataset = next(d for d in c["datasets"] if d["name"] == name)
                dataset["consolidation"]["key"].remove(field)
                dataset["grain"].remove(field)
                return t
            return apply

        def key_by_number(c: dict, b: dict, t: str) -> str:
            for name, key in (("contas", ["agencia", "conta"]), ("partes", ["agencia", "conta", "documento", "papel", "inicio"])):
                dataset = next(d for d in c["datasets"] if d["name"] == name)
                dataset["consolidation"]["key"] = list(key)
                dataset["grain"] = list(key)
            return t

        def drop_marker(file: str, name: str, field: str, also: bool):
            def apply(c: dict, b: dict, t: str) -> str:
                dataset = b[file]["datasets"][name]
                target = dataset["also"][0]["fields"] if also else dataset["fields"]
                del target[field]["whenBlank"]
                return t
            return apply

        def put_marker_on_number(c: dict, b: dict, t: str) -> str:
            b["binding.example.yaml"]["datasets"]["contas"]["fields"]["conta"]["whenBlank"] = self.ACCS001_MARKER
            return t

        def fold_id(c: dict, b: dict, t: str) -> str:
            next(d for d in c["datasets"] if d["name"] == "contas")["consolidation"]["columns"]["instrumentoId"] = "first"
            return t

        def unfold_agency(c: dict, b: dict, t: str) -> str:
            del next(d for d in c["datasets"] if d["name"] == "contas")["consolidation"]["columns"]["agencia"]
            return t

        def optional_agency(c: dict, b: dict, t: str) -> str:
            next(f for d in c["datasets"] if d["name"] == "contas" for f in d["fields"] if f["name"] == "agencia")["required"] = False
            return t

        def optional_id(name: str, field: str):
            def apply(c: dict, b: dict, t: str) -> str:
                next(f for d in c["datasets"] if d["name"] == name for f in d["fields"] if f["name"] == field)["required"] = False
                return t
            return apply

        def require_number(c: dict, b: dict, t: str) -> str:
            next(f for d in c["datasets"] if d["name"] == "contas" for f in d["fields"] if f["name"] == "conta")["required"] = True
            return t

        def unmap(file: str, name: str, field: str):
            def apply(c: dict, b: dict, t: str) -> str:
                del b[file]["datasets"][name]["fields"][field]
                return t
            return apply

        def unmap_also(name: str, field: str):
            def apply(c: dict, b: dict, t: str) -> str:
                del b["binding.base-externa.example.yaml"]["datasets"][name]["also"][0]["fields"][field]
                return t
            return apply

        def id_from_another_column(c: dict, b: dict, t: str) -> str:
            b["binding.example.yaml"]["datasets"]["contas"]["fields"]["instrumentoId"]["column"] = "account_id"
            return t

        def drop_select(query: str, column: str):
            def apply(c: dict, b: dict, t: str) -> str:
                next(q for q in b["binding.example.yaml"]["queries"] if q["name"] == query)["select"].remove(column)
                return t
            return apply

        def holder_by_table_join(c: dict, b: dict, t: str) -> str:
            query = next(q for q in b["binding.example.yaml"]["queries"] if q["name"] == "contas_dados")
            query["join"] = [{"table": "holders", "match": {"holder_id": "_id"}, "columns": {"titular_nome": "name"}}]
            return t

        def holder_matched_by_id(c: dict, b: dict, t: str) -> str:
            query = next(q for q in b["binding.example.yaml"]["queries"] if q["name"] == "contas_dados")
            query["join"][0]["match"] = {"holder_id": "_id"}
            return t

        def holder_query_selects_id(c: dict, b: dict, t: str) -> str:
            query = next(q for q in b["binding.example.yaml"]["queries"] if q["name"] == "titulares_das_contas")
            query["select"] = ["_id", "name"]
            return t

        def leak(c: dict, b: dict, t: str) -> str:
            return t.replace("<AgIF>{{ branch(c) }}</AgIF>", "<AgIF>{{ c.agencia }}</AgIF>")

        def link_by_number(c: dict, b: dict, t: str) -> str:
            return t.replace("p.instrumentoId == c.instrumentoId and pd != hd", "p.conta == c.conta and pd != hd")

        def link_by_branch_and_number(c: dict, b: dict, t: str) -> str:
            return t.replace("p.instrumentoId == c.instrumentoId and pd != hd",
                             "p.agencia == c.agencia and p.conta == c.conta and pd != hd")

        def trust_agency(c: dict, b: dict, t: str) -> str:
            return t.replace("branch(c)|length == 0 or not c.conta", "not c.agencia or not c.conta")

        def link_without_source(c: dict, b: dict, t: str) -> str:
            return t.replace("p.fonte == c.fonte and p.instrumentoId == c.instrumentoId and pd != hd",
                             "p.instrumentoId == c.instrumentoId and pd != hd")

        def link_without_source_in_party_of(c: dict, b: dict, t: str) -> str:
            return t.replace("p.fonte == c.fonte and p.instrumentoId == c.instrumentoId and cd and p.documento == cd",
                             "p.instrumentoId == c.instrumentoId and cd and p.documento == cd")

        def drop_party_source(c: dict, b: dict, t: str) -> str:
            dataset = next(d for d in c["datasets"] if d["name"] == "partes")
            dataset["fields"] = [f for f in dataset["fields"] if f["name"] != "fonte"]
            del dataset["consolidation"]["columns"]["fonte"]
            return t

        def party_source_open_domain(c: dict, b: dict, t: str) -> str:
            next(f for d in c["datasets"] if d["name"] == "partes" for f in d["fields"] if f["name"] == "fonte").pop("domain")
            return t

        def party_source_in_key(c: dict, b: dict, t: str) -> str:
            dataset = next(d for d in c["datasets"] if d["name"] == "partes")
            dataset["consolidation"]["key"].append("fonte")
            dataset["grain"].append("fonte")
            return t

        def party_source_unfolded(c: dict, b: dict, t: str) -> str:
            del next(d for d in c["datasets"] if d["name"] == "partes")["consolidation"]["columns"]["fonte"]
            return t

        def party_source_label(c: dict, b: dict, t: str) -> str:
            b["binding.base-externa.example.yaml"]["datasets"]["partes"]["also"][0]["fields"]["fonte"]["value"] = "midaz"
            return t

        mutants = {
            "chave de contas sem o id do instrumento": drop_key("contas", "instrumentoId"),
            "chave de partes sem o id do instrumento": drop_key("partes", "instrumentoId"),
            "chave de partes sem o id da parte": drop_key("partes", "parteId"),
            "chave de contas e de partes pela agência e pelo número": key_by_number,
            "agência de contas sem marcador": drop_marker("binding.example.yaml", "contas", "agencia", False),
            "agência de partes sem marcador": drop_marker("binding.example.yaml", "partes", "agencia", False),
            "agência do titular da base externa sem marcador": drop_marker("binding.base-externa.example.yaml", "contas", "agencia", True),
            "agência das partes da base externa sem marcador": drop_marker("binding.base-externa.example.yaml", "partes", "agencia", True),
            "número da conta com marcador": put_marker_on_number,
            "id do instrumento chave e coluna dobrada": fold_id,
            "agência sem regra de coluna": unfold_agency,
            "agência de contas opcional": optional_agency,
            "id do instrumento de contas opcional": optional_id("contas", "instrumentoId"),
            "id da parte opcional": optional_id("partes", "parteId"),
            "número da conta obrigatório": require_number,
            "id do instrumento de contas sem mapeamento": unmap("binding.example.yaml", "contas", "instrumentoId"),
            "id do instrumento de partes sem mapeamento": unmap("binding.example.yaml", "partes", "instrumentoId"),
            "id da parte sem mapeamento": unmap("binding.example.yaml", "partes", "parteId"),
            "id do instrumento do titular da base externa sem mapeamento": unmap_also("contas", "instrumentoId"),
            "id da parte da base externa sem mapeamento": unmap_also("partes", "parteId"),
            "id do instrumento lido de outra coluna": id_from_another_column,
            "`_id` fora do select de contas": drop_select("contas_dados", "_id"),
            "`_id` da parte fora do select de partes": drop_select("partes_dados", "related_parties._id"),
            "nome do titular por junte de tabela": holder_by_table_join,
            "titular casado pelo `_id`, que tomaria o lugar do `_id` do instrumento": holder_matched_by_id,
            "consulta do titular que seleciona o `_id`": holder_query_selects_id,
            "template que imprime o marcador da agência": leak,
            "parte ligada à conta só pelo número": link_by_number,
            "parte ligada à conta pela agência e pelo número": link_by_branch_and_number,
            "obs 5 que aceita o marcador como agência": trust_agency,
            "parte ligada à conta sem a fonte, na lista de vinculados": link_without_source,
            "parte ligada à conta sem a fonte, na pessoa consultada": link_without_source_in_party_of,
            "partes sem o campo `fonte`": drop_party_source,
            "`fonte` de partes sem domínio fechado": party_source_open_domain,
            "`fonte` na chave de partes": party_source_in_key,
            "`fonte` de partes sem regra de coluna": party_source_unfolded,
            "`fonte` de partes do Midaz sem mapeamento": unmap("binding.example.yaml", "partes", "fonte"),
            "`fonte` das partes da base externa sem mapeamento": unmap_also("partes", "fonte"),
            "`fonte` das partes da base externa com o rótulo do Midaz": party_source_label,
        }
        for doc in self.PERSON_DOCS:
            for label, mutate in mutants.items():
                with self.subTest(doc=doc, label=label):
                    contract, bindings, template = self._person_files(doc)
                    original = template
                    mutated = mutate(contract, bindings, template)
                    if label.startswith(("template", "parte ligada", "obs 5")):
                        self.assertNotEqual(original, mutated, f"{label}: a troca no template não aconteceu")
                    self.assertNotEqual([], self._person_key_findings(contract, bindings, mutated), f"{label} deveria reprovar")

    def test_person_documents_file_two_accounts_of_the_same_number_apart_and_mark_the_blank_branch(self) -> None:
        """O mesmo número em duas agências, na mesma agência ou sem número são instrumentos, e cada um tem a sua linha.

        O marcador da agência entra ANTES da união pela chave (como `materialize` o escreve) e não entra na chave. A
        recusa de uma mesma linha chegada duas vezes é do motor, e quem prova o resto é a prova byte a byte
        (`tools/ccs_parity`, cenários `ai` a `an` e `ga` a `gh`).
        """
        for doc in self.PERSON_DOCS:
            contract, _, _ = self._person_files(doc)
            contas = next(d for d in contract["datasets"] if d["name"] == "contas")
            key = contas["consolidation"]["key"]

            def keys(*rows: tuple) -> list[tuple]:
                return [tuple(row[k] for k in key) for row in ({"instrumentoId": i, "agencia": a or self.ACCS001_MARKER,
                                                                 "conta": n} for i, a, n in rows)]

            with self.subTest(doc=doc):
                self.assertEqual(2, len(set(keys(("i1", "0001", "123"), ("i2", "0002", "123")))),
                                 "o mesmo número em duas agências deveria ter duas chaves")
                self.assertEqual(2, len(set(keys(("i1", "0001", "123"), ("i2", "0001", "123")))),
                                 "o mesmo número na mesma agência são dois instrumentos, e têm duas chaves")
                self.assertEqual(2, len(set(keys(("i1", None, "123"), ("i2", None, "123")))),
                                 "o mesmo número, sem agência, são dois instrumentos")
                self.assertEqual(2, len(set(keys(("i1", "0001", None), ("i2", "0001", None)))),
                                 "duas contas sem número na mesma agência são dois instrumentos")
                self.assertEqual(1, len(set(keys(("i1", "0001", "123"), ("i1", "0001", "123")))),
                                 "o mesmo instrumento lido duas vezes repete a chave, e o motor recusa")

    def test_person_templates_write_the_opening_with_the_date_filter_that_refuses_what_is_not_a_date(self) -> None:
        for doc in self.PERSON_DOCS:
            with self.subTest(doc=doc):
                template = (self.REPO / self.FAMILY / doc / "template.tpl").read_text(encoding="utf-8")
                self.assertIn('{{ c.aberturaDia|date:"2006-01-02" }}', template)
                self.assertNotIn('c.abertura|slice', template,
                                 "os 10 primeiros caracteres sem o `|date` deixam uma abertura que não é data ir ao arquivo")

    def test_the_opening_pattern_refuses_an_instant_without_a_zone_like_the_br_ccs_client(self) -> None:
        """O `|date` do Reporter lê o instante sem fuso, e o cliente do CRM do br-ccs de hoje recusa: o contrato recusa."""
        def openings(node: object) -> list[dict]:
            if isinstance(node, dict):
                found = [node] if node.get("name") == "abertura" and "type" in node else []
                return found + [x for v in node.values() for x in openings(v)]
            return [x for v in node for x in openings(v)] if isinstance(node, list) else []

        for doc in ("ccs0004", "ccs0002", "accs005"):
            with self.subTest(doc=doc):
                contract = yaml.safe_load((self.REPO / self.FAMILY / doc / "contract.yaml").read_text(encoding="utf-8"))
                (field,) = openings(contract)
                pattern = re.compile(field["pattern"])
                for ok in ("2026-12-08", "2026-12-08T10:00:00Z", "2026-12-08T22:00:00-03:00", "2026-12-08T01:00:00.123+03:00"):
                    self.assertTrue(pattern.fullmatch(ok), ok)
                for refused in ("2026-12-08T10:00:00", "2026-12-08T10:00:00.5", "hoje", "2026-12-08 10:00:00"):
                    self.assertIsNone(pattern.fullmatch(refused), refused)

    # Cada abertura e o campo que o motor corta dela: o `|date` lê só o corte.
    OPENING_DAYS = {
        "accs001": (("contas", "abertura", "aberturaDia"), ("vinculos", "contaAbertura", "contaAberturaDia")),
        "ccs0002": (("contas", "abertura", "aberturaDia"),),
        "accs005": (("contas", "abertura", "aberturaDia"),),
        "ccs0004": (("contas", "abertura", "aberturaDia"),),
    }

    def test_each_opening_is_cut_to_its_day_by_the_engine_and_the_date_filter_reads_only_the_cut(self) -> None:
        """O motor cerca (fence) todo texto que a limpeza de zeros reescreveria, e uma abertura escrita com fração
        que termina em zero (`2026-12-08T00:00:00.000Z`, o `toISOString` do JavaScript) é um deles: o `|date` não lê
        o texto cercado e recusa o dia que o arquivo de hoje escreve. O campo derivado (`prefixOf`) é cortado do
        texto sem a cerca, e o dia de 10 posições não tem ponto algum para limpar.
        """
        for doc, days in self.OPENING_DAYS.items():
            contract = yaml.safe_load((self.REPO / self.FAMILY / doc / "contract.yaml").read_text(encoding="utf-8"))
            template = (self.REPO / self.FAMILY / doc / "template.tpl").read_text(encoding="utf-8")
            for dataset, source, day in days:
                with self.subTest(doc=doc, field=f"{dataset}.{day}"):
                    field = self._contract_field(contract, dataset, day)
                    self.assertEqual(
                        {"type": "string", "length": 10, "prefixOf": source, "required": False},
                        {k: field.get(k) for k in ("type", "length", "prefixOf", "required")})
                    ds = next(d for d in contract["datasets"] if d["name"] == dataset)
                    self.assertNotIn(day, ds["consolidation"]["columns"], "o motor recorta o derivado depois de unir as linhas")
                    for name in self.CCS_BINDINGS[doc]:
                        binding = (self.REPO / self.FAMILY / doc / name).read_text(encoding="utf-8")
                        self.assertNotRegex(binding, rf"(?m)^\s*{day}:", "nenhum mapeamento preenche um campo derivado")
                    self.assertEqual([], re.findall(rf"\b\w+\.{source}\|", template),
                                     "o `|date` lê o texto cercado da abertura e recusa o que o arquivo de hoje escreve")
                    self.assertTrue(re.search(rf'\b\w+\.{day}\|date:"', template), "o `|date` lê o dia cortado")

    def test_the_opening_pattern_mirrors_what_the_date_filter_reads_since_the_template_reads_only_the_day(self) -> None:
        """Com o corte, o `|date` só confere o dia: a hora e o fuso quem confere é o padrão, e ele aceita o que o
        `|date` de hoje lê e recusa o que ele recusa (confrontado com o `time.Parse` do Go em 4 milhões de textos)."""
        accepted = ("2026-12-08", "2026-12-08T10:00:00Z", "2026-12-08T00:00:00.000Z", "2026-12-08T00:00:00.000-03:00",
                    "2026-12-08T00:00:00.123Z", "2026-12-08T1:02:03Z", "2026-12-08T10:00:00+24:00", "2026-12-08T10:00:59-03:00",
                    "2026-12-08T00:00:00,000Z", "2026-12-08T10:00:00,5Z", "2026-12-08T10:00:00,123456789-03:00")
        refused = ("2026-12-08T25:00:00Z", "2026-12-08T10:00:60Z", "2026-12-08T10:00Z", "2026-12-08t10:00:00z",
                   "2026-12-08T10:00:00+25:00", "2026-12-08 10:00:00", "hoje", "2026-12-08T10:00:00.Z", "2026-12-08T10:60:00Z",
                   "2026-12-08T10:00:00,Z")
        zoneless = ("2026-12-08T10:00:00", "2026-12-08T10:00:00.5", "2026-12-08T10:00:00,5")
        for doc, days in self.OPENING_DAYS.items():
            contract = yaml.safe_load((self.REPO / self.FAMILY / doc / "contract.yaml").read_text(encoding="utf-8"))
            for dataset, source, _ in days:
                with self.subTest(doc=doc, field=f"{dataset}.{source}"):
                    pattern = re.compile(self._contract_field(contract, dataset, source)["pattern"])
                    for ok in accepted:
                        self.assertTrue(pattern.fullmatch(ok), ok)
                    for bad in refused:
                        self.assertIsNone(pattern.fullmatch(bad), bad)
                    for text in zoneless:
                        # só o ACCS001 lê o instante sem fuso: o cliente do CRM do br-ccs recusa o cadastro dos outros
                        self.assertEqual(doc == "accs001", bool(pattern.fullmatch(text)), text)

    def test_person_documents_state_the_reporter_version_that_has_the_blank_marker(self) -> None:
        for doc in self.PERSON_DOCS:
            with self.subTest(doc=doc):
                contract, bindings, _ = self._person_files(doc)
                manual = self._manual(doc)
                self.assertEqual([], self._blank_marker_floor_findings(contract, list(bindings.values()), manual))
                without_gap = {**contract, "knownGaps": [g for g in contract["knownGaps"] if g["id"] != self.ACCS001_FLOOR_GAP]}
                self.assertNotEqual([], self._blank_marker_floor_findings(without_gap, list(bindings.values()), manual))
                self.assertNotEqual([], self._blank_marker_floor_findings(
                    contract, list(bindings.values()), manual.replace("Versão mínima do Reporter", "Reporter")))

    def test_person_contracts_say_what_the_id_key_means_for_two_sources_and_the_precondition_of_an_extra_source(self) -> None:
        for doc in self.PERSON_DOCS:
            contract, _, _ = self._person_files(doc)
            gaps = {g["id"]: " ".join(g["description"].split()) for g in contract["knownGaps"]}
            with self.subTest(doc=doc):
                key = gaps["chave-de-conta-entre-fontes"]
                for needle in ("id do instrumento", "id dela", "RPT-0138", "id estável por instrumento e por parte",
                               "`conta.id` e `vinculo.id`", "uma conta vive numa base só", "duas linhas", "o mesmo id"):
                    self.assertIn(needle, key)
                for retired in ("conta-sem-numero", "parte-sem-documento-na-chave"):
                    self.assertNotIn(retired, gaps, "o número da conta e o documento da parte não são chave: a lacuna saiu")
                    self.assertNotIn(retired, " ".join(gaps.values()))

    def test_person_manuals_say_the_id_key_and_its_precondition_and_hold_no_unapproved_key_difference(self) -> None:
        for doc in self.PERSON_DOCS:
            manual = self._manual(doc)
            unapproved = self._section(manual, self.UNAPPROVED_HEADING)
            flat = " ".join(manual.split())
            with self.subTest(doc=doc):
                for retired in ("conta-repetida-ou-sem-numero", "parte-sem-documento-na-chave", "conta-sem-numero"):
                    self.assertNotIn(retired, flat, f"a diferença `{retired}` saiu: a prova a dá como igual ao arquivo de hoje")
                self.assertNotIn("abertura-que-nao-e-data", unapproved,
                                 "a abertura que não é data recusa como hoje: a diferença saiu da lista")
                for needle in ("`[instrumentoId]`", "`[instrumentoId, parteId]`", "marcador `-`", "`whenBlank`",
                               "Pré-requisito de uma fonte adicional", "um id estável por conta e por vínculo",
                               "uma conta vive numa base só", "a abertura que não é data recusa a geração, nos dois"):
                    self.assertIn(needle, flat, f"o manual não diz {needle}")
                self.assertNotIn("**como gravados**", flat)

    # --- o dia dos instantes: UTC por paridade com o arquivo de hoje, exceção temporária ---

    # Os campos `date` que o motor lê de um INSTANTE (sem `civilDate`) na base do CRM, por documento, e o que
    # cada um é: a criação do cadastro ou a exclusão dele.
    CRM_INSTANTS = {
        "accs001": {
            ("titulares", "removidoEm"): "exclusão", ("contas", "criadaEm"): "criação",
            ("contas", "removidoEm"): "exclusão", ("contas", "titularRemovidoEm"): "exclusão",
            ("vinculos", "titularRemovidoEm"): "exclusão", ("vinculos", "contaCriadaEm"): "criação",
            ("vinculos", "contaRemovidoEm"): "exclusão",
            ("contas", "encerramento"): "encerramento", ("vinculos", "inicio"): "início da parte",
            ("vinculos", "fim"): "fim da parte", ("vinculos", "contaEncerramento"): "encerramento",
        },
        "accs005": {("contas", "criacao"): "criação", ("contas", "encerramento"): "encerramento",
                    ("partes", "inicio"): "início da parte", ("partes", "fim"): "fim da parte"},
        "ccs0002": {("contas", "criacao"): "criação", ("contas", "encerramento"): "encerramento",
                    ("partes", "inicio"): "início da parte", ("partes", "fim"): "fim da parte"},
        "ccs0004": {("contas", "criadoEm"): "criação", ("contas", "encerramento"): "encerramento",
                    ("partes", "inicio"): "início da parte", ("partes", "fim"): "fim da parte"},
    }

    # (instante, dia que o `|date` do template de hoje escreve, dia em America/Sao_Paulo). Os três primeiros
    # caem entre 00:00 e 03:00 UTC (21h a 24h de Brasília) e separam os dois fusos; os dois últimos caem no
    # mesmo dia nos dois e não provam nada, só marcam a borda.
    DAY_PROBES = (
        ("2026-03-02T00:00:00Z", "2026-03-02", "2026-03-01"),
        ("2026-03-02T01:30:00Z", "2026-03-02", "2026-03-01"),
        ("2026-03-02T02:59:59Z", "2026-03-02", "2026-03-01"),
        ("2026-03-02T03:00:00Z", "2026-03-02", "2026-03-02"),
        ("2026-03-02T23:30:00Z", "2026-03-02", "2026-03-02"),
    )

    def _crm_instants(self, doc: str) -> set:
        """Os campos `date` lidos de um instante da base do CRM no binding de referência de `doc`."""
        base = self.REPO / self.FAMILY / doc
        contract = yaml.safe_load((base / "contract.yaml").read_text(encoding="utf-8"))
        binding = yaml.safe_load((base / "binding.example.yaml").read_text(encoding="utf-8"))
        sources = {q["name"]: q["dataSource"] for q in binding["queries"]}
        found = set()
        for ds in contract["datasets"]:
            mapped = binding["datasets"][ds["name"]]
            if "emptyReason" in mapped:
                continue
            for f in ds["fields"]:
                src = mapped["fields"].get(f["name"], {})
                if (f["type"] == "date" and src.get("from") == "query" and not src.get("civilDate")
                        and sources[mapped["from"]["query"]] == "plugin_crm"):
                    found.add((ds["name"], f["name"]))
        return found

    def test_the_crm_instants_read_as_a_day_are_the_ones_the_day_rule_covers(self) -> None:
        """Cada documento lê como dia só os instantes conhecidos; um campo novo exige conferir o dia dele."""
        for doc, expected in self.CRM_INSTANTS.items():
            with self.subTest(doc=doc):
                self.assertEqual(
                    set(expected), self._crm_instants(doc),
                    "os campos `date` do CRM lidos de um instrumento, sem civilDate, mudaram: confira o dia de cada um")

    def test_each_ccs_contract_declares_the_timezone_that_cuts_the_crm_instants_on_the_utc_day(self) -> None:
        """O fuso que cada contrato declara corta um instante entre 00:00 e 03:00 UTC no dia UTC.

        O teste não gera arquivo, nem pelo motor nem pelo template: ele fixa o `metadata.timezone` de cada
        um dos quatro documentos. O motor corta um instante RFC 3339 que alimenta um campo `date` nesse fuso
        (`instant.In(location).Date()`), e o dia UTC é uma exceção temporária. As sondas ficam entre 00:00 e
        03:00 UTC, que em America/Sao_Paulo cairiam no dia anterior, e o dia esperado é escrito à mão, não
        recalculado: o contrato que voltasse a America/Sao_Paulo reprovaria aqui. As sondas das 03:00 e das
        23:30 UTC caem no mesmo dia nos dois fusos e ficam como controle.
        """
        from datetime import datetime
        from zoneinfo import ZoneInfo

        saopaulo = ZoneInfo("America/Sao_Paulo")
        for doc, fields in self.CRM_INSTANTS.items():
            contract = yaml.safe_load((self.REPO / self.FAMILY / doc / "contract.yaml").read_text(encoding="utf-8"))
            zone = ZoneInfo(contract["metadata"]["timezone"])
            for text, utc_day, saopaulo_day in self.DAY_PROBES:
                instant = datetime.fromisoformat(text.replace("Z", "+00:00"))
                self.assertEqual(
                    saopaulo_day, str(instant.astimezone(saopaulo).date()),
                    f"{text}: o dia de Brasília da sonda mudou; a sonda perdeu o poder de separar os fusos")
                for dataset, field in sorted(fields):
                    with self.subTest(doc=doc, field=f"{dataset}.{field}", instant=text):
                        self.assertEqual(
                            utc_day, str(instant.astimezone(zone).date()),
                            f"{doc}: {dataset}.{field} em {text} deveria sair no dia UTC {utc_day}, "
                            f"o que o `|date` do template de hoje escreve")

    def test_the_utc_day_is_declared_as_a_temporary_exception_with_no_official_source(self) -> None:
        """Contrato e manual dos quatro documentos dizem a verdade inteira sobre o dia UTC.

        O dia UTC é exceção temporária, aceita por paridade com o arquivo de hoje; o fuso do dia de um
        instante não tem fonte oficial; o resto do fluxo de envio conta o dia de Brasília; e o efeito é o
        evento entre 21h e 24h de Brasília sair com o dia seguinte. Nenhuma frase cita o UTC de outra
        mensagem do CCS como precedente.
        """
        base = self.REPO / self.FAMILY
        ids = {d: d.upper() for d in CCS_DOCS}
        for doc in CCS_DOCS:
            contract_text = (base / doc / "contract.yaml").read_text(encoding="utf-8")
            manual_text = (base / doc / "manual.md").read_text(encoding="utf-8")

            lines = contract_text.splitlines()
            at = next(i for i, line in enumerate(lines) if re.match(r"\s+timezone: UTC\s*$", line))
            first = at
            while first > 0 and lines[first - 1].lstrip().startswith("#"):
                first -= 1
            contract_passage = " ".join(line.lstrip("# ").strip() for line in lines[first:at])

            heading = re.search(r"^(#+) .*[Dd]ia UTC.*$", manual_text, re.MULTILINE)
            self.assertIsNotNone(heading, f"{doc}/manual.md: falta a seção do dia UTC dos instantes")
            rest = manual_text[heading.end():]
            following = re.search(rf"^#{{1,{len(heading.group(1))}}} ", rest, re.MULTILINE)
            manual_passage = re.sub(r"\s+", " ", rest[:following.start()] if following else rest)

            for name, passage in (("contract.yaml", contract_passage), ("manual.md", manual_passage)):
                with self.subTest(doc=doc, file=name):
                    for needle in ("exceção temporária", "sem fonte", "America/Sao_Paulo", "21h", "dia seguinte",
                                   "Brasília", "paridade"):
                        self.assertTrue(needle in passage, f"{doc}/{name}: falta '{needle}' na declaração do dia UTC")
            with self.subTest(doc=doc, file="manual.md", what="o que muda se o fuso for trocado"):
                self.assertTrue("major" in manual_passage and "CONTRIBUTING.md" in manual_passage,
                                f"{doc}/manual.md: falta o que muda se o fuso for trocado")

            for name, text in (("contract.yaml", contract_text), ("manual.md", manual_text)):
                for line in text.splitlines():
                    if re.search(r"UTC|fuso", line):
                        others = [i for d, i in ids.items() if d != doc and re.search(i, line, re.IGNORECASE)]
                        with self.subTest(doc=doc, file=name, what="sem precedente de outra mensagem"):
                            self.assertEqual(
                                [], others, f"{doc}/{name}: a linha cita o UTC de outra mensagem como precedente: "
                                            f"{line.strip()}")

    # --- o par ccs0002 x accs005 é conferido como gêmeos ---

    CCS_TWIN = "br.bcb.ccs.accs005"
    CCS_ORIGINAL = "br.bcb.ccs.ccs0002"

    def test_the_ccs_twin_pair_is_refused_when_the_bodies_drift_apart(self) -> None:
        """O ACCS005 repete o corpo do CCS0002: o que muda num, muda no outro, no contrato e no binding.

        Cada quebra mexe só no gêmeo, e a recusa nomeia o par. O que o XSD de cada um decide por si
        (o padrão do CNPJ base do cabeçalho) não entra na comparação, e o par publicado passa.
        """
        def field_of(contract: dict, dataset: str, name: str) -> dict:
            return CcsFamily._contract_field(contract, dataset, name)

        cases = {
            "um campo do corpo muda": (
                "contract.yaml", lambda c: field_of(c, "contas", "agencia").update({"length": 9}),
                "o conjunto 'contas' difere do br.bcb.ccs.ccs0002"),
            "um conjunto sai do gêmeo": (
                "contract.yaml", lambda c: c["datasets"].pop(),
                "falta o conjunto"),
            "um conjunto só existe no gêmeo": (
                "contract.yaml", lambda c: c["datasets"].append({"name": "extra", "grain": "singleton", "fields": []}),
                "o conjunto 'extra' não existe no br.bcb.ccs.ccs0002"),
            "a diferença permitida cobre só o padrão e a descrição": (
                "contract.yaml", lambda c: field_of(c, "cabecalho", "cnpjBaseEmissor").update({"length": 9}),
                "o conjunto 'cabecalho' difere do br.bcb.ccs.ccs0002"),
            "uma seção fora dos conjuntos muda": (
                "contract.yaml", lambda c: c["parameters"][0].update({"description": "outra"}),
                "a seção 'parameters' difere da do br.bcb.ccs.ccs0002"),
            "uma consulta do binding muda": (
                "binding.example.yaml", lambda b: b["queries"][0].update({"table": "outra"}),
                "as consultas do binding de referência diferem"),
            "o mapeamento do binding muda": (
                "binding.example.yaml", lambda b: next(iter(b["datasets"].values())).update({"rowKey": {"x": "y"}}),
                "o mapeamento dos conjuntos do binding de referência difere"),
            "uma consulta do binding da base externa muda": (
                "binding.base-externa.example.yaml", lambda b: b["queries"][-1].update({"table": "outra"}),
                "as consultas do binding.base-externa.example.yaml diferem"),
            "o mapeamento do binding da base externa muda": (
                "binding.base-externa.example.yaml",
                lambda b: b["datasets"]["contas"]["also"][0]["fields"]["agencia"].update({"column": "outra"}),
                "o mapeamento dos conjuntos do binding.base-externa.example.yaml difere"),
        }
        for what, (file, change, expected) in cases.items():
            with self.subTest(what=what):
                self.build()
                self.mutate("accs005", change, file)
                code, out = _run(self.root)
                self.assertEqual(1, code, f"{what}: o gêmeo desviado deveria reprovar:\n{out}")
                self.assertNotIn("Traceback", out, out)
                self.assertIn(f"erro: {self.CCS_TWIN}: ", out)
                self.assertIn(expected, out)

    def test_the_ccs_twin_pair_is_refused_when_one_of_them_lacks_the_external_base_binding(self) -> None:
        """Um mapeamento da base externa só de um dos dois deixa o outro sem o seu: o par o confere nos dois."""
        for gone, kept in (("accs005", "ccs0002"), ("ccs0002", "accs005")):
            with self.subTest(gone=gone):
                self.build()
                (self.root / self.FAMILY / gone / self.EXTERNAL).unlink()
                code, out = _run(self.root)
                self.assertEqual(1, code, out)
                self.assertNotIn("Traceback", out, out)
                self.assertIn("binding.base-externa.example.yaml só existe num dos dois", out)

    def test_the_ccs_twin_pair_names_an_unreadable_external_binding_as_unreadable_and_not_as_missing(self) -> None:
        """O mapeamento que existe e não se lê (YAML malformado, sem `datasets`) não é o que 'só existe num dos dois'."""
        unreadable = {
            "YAML malformado": "datasets: [unclosed\n",
            "sem datasets": "apiVersion: reporter.lerian.io/v1alpha1\nkind: DocumentBinding\n",
        }
        for label, text in unreadable.items():
            for broken in ("accs005", "ccs0002"):
                with self.subTest(label=label, broken=broken):
                    self.build()
                    (self.root / self.FAMILY / broken / self.EXTERNAL).write_text(text, encoding="utf-8")
                    code, out = _run(self.root)
                    self.assertEqual(1, code, out)
                    self.assertNotIn("Traceback", out, out)
                    self.assertNotIn("só existe num dos dois", out)
                    self.assertIn(f"o {self.EXTERNAL} do br.bcb.ccs.{broken} existe, mas não é um mapeamento legível", out)

    def test_the_ccs_twin_pair_is_green_on_a_copy_and_red_when_one_external_mapping_diverges(self) -> None:
        """A conferência dos gêmeos vale também para o mapeamento da base externa, pela mesma regra de diferença."""
        self.build()
        code, out = _run(self.root)
        self.assertEqual(0, code, out)
        self.mutate("ccs0002", lambda b: b["queries"][-1].update({"description": "outra"}), self.EXTERNAL)
        code, out = _run(self.root)
        self.assertEqual(1, code, out)
        self.assertIn("as consultas do binding.base-externa.example.yaml diferem", out)

    # --- padrão CNPJ do XSD, created_at harmonizado, nenhum binding fora do exemplo ---

    @staticmethod
    def _xsd_pattern(xsd: Path, type_name: str) -> str:
        """O `xs:pattern` do `xs:simpleType` nomeado, lido do XSD oficial (ISO-8859-1)."""
        text = xsd.read_bytes().decode("latin-1")
        block = re.search(
            rf"<xs:simpleType name=['\"]{type_name}['\"]>(.*?)</xs:simpleType>", text, re.DOTALL)
        assert block, f"{xsd}: sem simpleType {type_name}"
        found = re.findall(r"<xs:pattern value=['\"]([^'\"]+)['\"]", block.group(1))
        assert len(found) == 1, f"{xsd}: {type_name} tem {len(found)} patterns"
        return found[0]

    @staticmethod
    def _contract_field(contract: dict, dataset: str, field: str) -> dict:
        ds = next(d for d in contract["datasets"] if d["name"] == dataset)
        return next(f for f in ds["fields"] if f["name"] == field)

    def test_the_cnpj_base_patterns_follow_the_xsd_of_each_document(self) -> None:
        """O contrato tipa o CNPJ base como o XSD oficial do PRÓPRIO documento.

        CCS0002 v5.13 e CCS0004 tipam ISPB e CNPJBase como `[0-9A-Z]{8}`
        (`ccs0002/schema/CCS0002.xsd:491`, `:562`; `ccs0004/schema/CCS0004.xsd:392`, `:450`); o ACCS005
        v4.04 tipa CNPJBase como `[0-9]{8}` (`accs005/schema/ACCS005.xsd:94`) e fica assim.
        """
        base = self.REPO / self.FAMILY
        cases = {
            "ccs0002": ("schema/CCS0002.xsd", [("cabecalho", "cnpjBaseEmissor", "ISPB"),
                                               ("cabecalho", "cnpjBaseEmissor", "CNPJBase"),
                                               ("cabecalho", "cnpjBaseDestinatario", "ISPB")]),
            "ccs0004": ("schema/CCS0004.xsd", [("cabecalho", "emissor", "ISPB"),
                                               ("cabecalho", "emissor", "CNPJBase"),
                                               ("cabecalho", "destinatario", "ISPB"),
                                               ("alvo", "cnpjBasePart", "CNPJBase")]),
            "accs005": ("schema/ACCS005.xsd", [("cabecalho", "cnpjBaseEmissor", "CNPJBase"),
                                               ("cabecalho", "cnpjBaseDestinatario", "CNPJBase")]),
        }
        for doc, (xsd, fields) in cases.items():
            contract = yaml.safe_load((base / doc / "contract.yaml").read_text(encoding="utf-8"))
            for dataset, field, xsd_type in fields:
                with self.subTest(doc=doc, field=f"{dataset}.{field}", xsd_type=xsd_type):
                    expected = f"^{self._xsd_pattern(base / doc / xsd, xsd_type)}$"
                    self.assertEqual(expected, self._contract_field(contract, dataset, field)["pattern"])

    def test_the_created_at_of_the_midaz_has_the_same_typing_in_the_twins(self) -> None:
        """`created_at` do CRM é `date` nos três documentos, no mesmo dia: o dia UTC do template de hoje.

        O campo (`criacao` no CCS0002 e no ACCS005, `criadoEm` no CCS0004) lê o mesmo instante RFC 3339,
        sem `civilDate`; o motor o corta no `metadata.timezone`, que é UTC por paridade, e o template
        de hoje escreve o dia UTC (`reporter-templates/ccs0002.tpl:84`, `ccs0004.tpl:75`).
        """
        base = self.REPO / self.FAMILY
        for doc, field in (("ccs0002", "criacao"), ("accs005", "criacao"), ("ccs0004", "criadoEm")):
            with self.subTest(doc=doc):
                contract = yaml.safe_load((base / doc / "contract.yaml").read_text(encoding="utf-8"))
                binding = yaml.safe_load((base / doc / "binding.example.yaml").read_text(encoding="utf-8"))
                self.assertEqual("date", self._contract_field(contract, "contas", field)["type"])
                self.assertEqual("UTC", contract["metadata"]["timezone"])
                mapped = binding["datasets"]["contas"]["fields"][field]
                self.assertEqual({"from": "query", "column": "created_at"}, mapped)

    def test_the_accs001_reads_the_opening_as_written_and_the_other_dates_as_instants(self) -> None:
        """O ACCS001 imprime a abertura como o dia escrito e os outros instantes no dia UTC, como o arquivo de hoje.

        A abertura é texto livre no Midaz (AAAA-MM-DD ou RFC 3339, com ou sem deslocamento): o template de hoje a
        passa por `|date:"2006-01-02"`, que lê o texto no deslocamento que ele traz e escreve o dia escrito
        (`2026-12-08T22:00:00-03:00` é 2026-12-08, não o dia UTC). O catálogo lê o texto como veio (campo
        `string`, sem `civilDate`) e o template aplica o mesmo `|date` ao dia cortado dela (`aberturaDia`); um `civilDate` recusaria o instante fora
        da meia-noite UTC e um campo `date` o cortaria no dia UTC. Encerramento e datas das partes são instantes
        do CRM: sem `civilDate`, o motor os corta no fuso UTC do contrato, o dia que o `|date` de hoje escreve.
        """
        base = self.REPO / self.FAMILY / "accs001"
        contract = yaml.safe_load((base / "contract.yaml").read_text(encoding="utf-8"))
        binding = yaml.safe_load((base / "binding.example.yaml").read_text(encoding="utf-8"))
        for dataset, field in (("contas", "abertura"), ("vinculos", "contaAbertura")):
            with self.subTest(field=f"{dataset}.{field}"):
                self.assertEqual("string", self._contract_field(contract, dataset, field)["type"])
                self.assertEqual({"from": "query", "column": "banking_details.opening_date"},
                                 binding["datasets"][dataset]["fields"][field])
        for dataset, mapped in binding["datasets"].items():
            for field, source in mapped["fields"].items():
                with self.subTest(field=f"{dataset}.{field}"):
                    self.assertNotIn("civilDate", source, "nenhum campo do ACCS001 lê dia civil: o arquivo de hoje não recusa")
        template = (base / "template.tpl").read_text(encoding="utf-8")
        raw = re.findall(r'(?<!if )\b(?:c\.abertura|v\.contaAbertura)\b(?!\|date:"2006-01-02")', template)
        self.assertEqual([], raw, "o template lê a abertura sem o `|date` que o arquivo de hoje aplica")
        self.assertEqual(3, len(re.findall(r'\b(?:c\.aberturaDia|v\.contaAberturaDia)\|date:"2006-01-02"', template)))

    def test_no_ccs_binding_reads_a_crm_instant_as_a_civil_day(self) -> None:
        """O arquivo de hoje escreve o dia UTC do encerramento e das partes, qualquer que seja a hora: `civilDate`
        recusaria o instante fora da meia-noite UTC (RPT-0143), então nenhum mapeamento da família o usa."""
        for doc in ("ccs0002", "ccs0004", "accs005", "accs001"):
            for name in self.CCS_BINDINGS[doc]:
                with self.subTest(doc=doc, binding=name):
                    text = (self.REPO / self.FAMILY / doc / name).read_text(encoding="utf-8")
                    self.assertNotIn("civilDate: true", text)

    def test_the_ccs0004_template_reads_the_created_at_as_the_day(self) -> None:
        """O `criadoEm` já chega como dia: o template não o reformata com `|date`."""
        template = (self.REPO / self.FAMILY / "ccs0004" / "template.tpl").read_text(encoding="utf-8")
        self.assertNotIn("criadoEm|date", template)

    @staticmethod
    def _ccs0004_decision_findings(template: str) -> list[str]:
        """O corte que decide a resposta (SitCt 2, 4, c4) conta o titular como o br-ccs: sem início próprio nem abertura,
        desde sempre. A criação do instrumento só decide o que se imprime (`holder_link`), nunca a resposta."""
        found = []

        def body(name: str) -> str:
            match = re.search(rf"\{{%- macro {name}\([^)]*\) -%\}}(.*?)\{{%- endmacro -%\}}", template, re.S)
            return match.group(1) if match else ""

        counted = body("holder_counted")
        if "not c.abertura or c.aberturaDia|date:\"20060102\"|integer <= ref" not in counted or "start_day" in counted or "criadoEm" in counted:
            found.append("holder_counted não conta o titular sem abertura desde sempre")
        for name in ("reportable", "blocked"):
            if "holder_counted(c, from, ref)" not in body(name) or "holder_link" in body(name):
                found.append(f"{name} não decide pelo vínculo do titular que o br-ccs conta (holder_counted)")
        if "holder_counted" in body("visible_persons") or "holder_counted" in body("conta"):
            found.append("o que o arquivo imprime não pode usar o vínculo que decide a resposta")
        return found

    def test_the_ccs0004_answer_is_decided_by_the_holder_link_br_ccs_counts(self) -> None:
        template = (self.REPO / self.FAMILY / "ccs0004" / "template.tpl").read_text(encoding="utf-8")
        self.assertEqual([], self._ccs0004_decision_findings(template))
        mutants = {
            "reportable volta ao corte da criação": template.replace(
                "{{ holder_counted(c, from, ref) }}", "{{ holder_link(c, from, ref) }}"),
            "blocked volta ao corte da criação": template.replace(
                "holder_counted(c, from, ref)|length and under_injunction", "holder_link(c, from, ref)|length and under_injunction"),
            "o vínculo que decide lê a criação": template.replace(
                "(not c.abertura or c.aberturaDia|date:\"20060102\"|integer <= ref) and", "(start_day(c)|length == 0 or start_day(c)|cut:\"-\"|integer <= ref) and"),
            "a impressão usa o vínculo que decide": template.replace(
                "{%- if holder_link(a, from, ref)|length != 0 and under_injunction(hd)|length == 0 %}s{% endif -%}",
                "{%- if holder_counted(a, from, ref)|length != 0 and under_injunction(hd)|length == 0 %}s{% endif -%}"),
        }
        for label, mutant in mutants.items():
            with self.subTest(mutant=label):
                self.assertNotEqual(template, mutant, "o mutante não se aplica")
                self.assertNotEqual([], self._ccs0004_decision_findings(mutant))

    # Os bindings que cada documento da família publica. O de referência é o do Midaz; um segundo mapeamento
    # entra aqui só com o corte da instituição provado (`test_the_external_base_binding_...` para a conta,
    # `test_the_person_external_bindings_...` para o detalhamento por pessoa).
    CCS_BINDINGS = {
        "ccs0002": ["binding.base-externa.example.yaml", "binding.example.yaml"],
        "ccs0004": ["binding.base-externa.example.yaml", "binding.example.yaml"],
        "accs005": ["binding.base-externa.example.yaml", "binding.example.yaml"],
        "accs001": ["binding.example.yaml"],
    }

    def test_a_family_document_publishes_only_the_bindings_listed_for_it(self) -> None:
        """Um binding fora desta lista é um mapeamento que ninguém conferiu: entra aqui, com o seu teste."""
        base = self.REPO / self.FAMILY
        self.assertEqual(set(CCS_DOCS), set(self.CCS_BINDINGS))
        for doc in CCS_DOCS:
            with self.subTest(doc=doc):
                self.assertEqual(self.CCS_BINDINGS[doc], sorted(p.name for p in (base / doc).glob("binding*")))

    # --- o CCS0004 sobre a base externa do cliente: o corte pela raiz do CNPJ da instituição ---

    EXTERNAL = "binding.base-externa.example.yaml"
    EXTERNAL_SOURCE = "ccs_base_externa"
    # As colunas pelas quais uma tabela da base externa se acha: valor delas vem sempre da conta já cortada.
    EXTERNAL_KEYS = ("id", "conta_id", "pessoa_id", "documento", "numero_conta")

    def _external_binding(self) -> dict:
        path = self.REPO / self.FAMILY / "ccs0004" / self.EXTERNAL
        return yaml.safe_load(path.read_text(encoding="utf-8"))

    @staticmethod
    def _leaf_conditions(conditions: object) -> Iterator[dict]:
        """As condições folha de um `filters`, dentro de `anyOf`/`allOf` também."""
        for condition in conditions or []:
            if not isinstance(condition, dict):
                continue
            nested = condition.get("anyOf") or condition.get("allOf")
            if nested is not None:
                yield from CcsFamily._leaf_conditions(nested)
            else:
                yield condition

    @staticmethod
    def _value_kinds(condition: dict) -> list:
        """De onde vêm os valores de uma condição: ('query', consulta, coluna), ('parameter', nome) ou ('literal', valor)."""
        kinds = []
        for value in condition.get("values") or []:
            if isinstance(value, dict) and "query" in value:
                kinds.append(("query", value["query"], value.get("column")))
            elif isinstance(value, dict) and "parameter" in value:
                kinds.append(("parameter", value["parameter"]))
            else:
                kinds.append(("literal", value))
        return kinds

    def _account_state_findings(self, name: str, query: dict) -> list[str]:
        """A leitura da conta pede `excluida_em` e `migrada_em` vazios, cada um como condição própria do `filters`.

        É o que tira a conta lançada por engano e a migrada para o Midaz (que o Midaz já traz): sem o segundo a
        mesma conta sairia pelas duas fontes. Dentro de um `anyOf` o filtro deixa de cortar, então só vale o
        da raiz do `filters`.
        """
        found = []
        for field in self.ACCOUNT_NOT_READ:
            own = [c for c in query.get("filters") or [] if isinstance(c, dict) and c.get("field") == field]
            if len(own) != 1 or own[0].get("operator") != "isNull" or own[0].get("values"):
                found.append(f"{name}: a conta não é lida só com {field} isNull (a conta migrada ou a lançada por "
                             f"engano entraria)")
        return found

    def _external_findings(self, binding: dict) -> list[str]:
        """O que reprova no corte da base externa: vazio quando o mapeamento cumpre as duas regras.

        (1) A conta lida da base é cortada pela raiz do CNPJ da instituição, e a raiz vem de uma leitura da
        linha da tentativa que o br-ccs gravou (cortada só pelo `attemptId`), nunca de um valor livre.
        (2) Uma tabela da base sem coluna de instituição (pessoa, vínculo, identificação anterior) só é lida
        por chaves que vêm, em cadeia, da conta já cortada: nem o documento nem o número do pedido a alcançam.
        E toda consulta fixa lista as colunas que lê (`select`).
        """
        found: list[str] = []
        queries = {q["name"]: q for q in binding.get("queries") or []}
        external = {n: q for n, q in queries.items() if q.get("dataSource") == self.EXTERNAL_SOURCE}
        if not external:
            return [f"nenhuma consulta lê a fonte {self.EXTERNAL_SOURCE}"]

        for name, query in external.items():
            select = query.get("select")
            if not isinstance(select, list) or not select or "*" in select:
                found.append(f"{name}: a consulta não lista as colunas que lê")

        contas = [n for n, q in external.items() if q.get("table") == "conta"]
        if len(contas) != 1:
            return found + [f"esperava uma só leitura da tabela conta, achei {contas}"]
        conta = contas[0]
        found += self._account_state_findings(conta, external[conta])

        # (1) o corte pela raiz, e de onde a raiz vem
        cut = [c for c in self._leaf_conditions(external[conta].get("filters"))
               if c.get("field") == "instituicao_cnpj_base"]
        sources = [kind for c in cut if c.get("operator") in ("eq", "in") for kind in self._value_kinds(c)]
        if len(cut) != 1 or len(sources) != 1 or sources[0][0] != "query" or sources[0][2] != "cnpj_base_part":
            found.append(f"{conta}: a conta não é cortada pela raiz do CNPJ (cnpj_base_part) de uma consulta")
        else:
            origin = queries.get(sources[0][1], {})
            attempt = [c for c in self._leaf_conditions(origin.get("filters")) if c.get("field") == "attempt_id"]
            if (origin.get("dataSource") != "plugin_ccs" or origin.get("table") != "detail_scope_lookup"
                    or [self._value_kinds(c) for c in attempt] != [[("parameter", "attemptId")]]):
                found.append(f"{conta}: a raiz do CNPJ não vem da linha da tentativa (detail_scope_lookup por attemptId)")

        # (2) o resto da base só pelas chaves da conta cortada
        def ancestors(name: str, seen: frozenset = frozenset()) -> set[str]:
            out = set()
            for cond in self._leaf_conditions(queries[name].get("filters")):
                for kind in self._value_kinds(cond):
                    if kind[0] == "query" and kind[1] in external and kind[1] not in seen:
                        out |= {kind[1]} | ancestors(kind[1], seen | {name})
            return out

        for name, query in external.items():
            if name == conta:
                continue
            keyed = False
            for cond in self._leaf_conditions(query.get("filters")):
                kinds = self._value_kinds(cond)
                if any(k[0] == "parameter" for k in kinds):
                    found.append(f"{name}: filtra {cond.get('field')} por parâmetro do pedido")
                if any(k[0] == "query" and k[1] not in external for k in kinds):
                    found.append(f"{name}: filtra {cond.get('field')} por valor de uma consulta que não é da base externa")
                if cond.get("field") in self.EXTERNAL_KEYS:
                    if not kinds or any(k[0] != "query" for k in kinds):
                        found.append(f"{name}: a chave {cond.get('field')} só pode vir de uma consulta da base externa")
                    elif cond.get("operator") == "in":
                        keyed = True
            if not keyed:
                found.append(f"{name}: nenhuma chave (in) vinda de uma consulta da base externa")
            elif conta not in ancestors(name):
                found.append(f"{name}: a cadeia de chaves não passa pela conta cortada")
        return found

    # A conta migrada para o Midaz e a lançada por engano não são lidas da base externa: sem os dois filtros a
    # conta migrada chegaria pelas duas fontes e a retirada por engano sairia no arquivo.
    ACCOUNT_NOT_READ = ("excluida_em", "migrada_em")

    def _external_binding_of(self, doc: str) -> dict:
        return self._external_binding() if doc == "ccs0004" else self._person_binding(doc)

    def _findings_of(self, doc: str, binding: dict) -> list[str]:
        return self._external_findings(binding) if doc == "ccs0004" else self._person_findings(binding)

    def test_the_external_base_account_reading_is_caught_when_it_stops_skipping_the_migrated_and_the_deleted(self) -> None:
        """Cada filtro `isNull` de `ext_conta` é parte do contrato: sem um deles a conta repete ou sobra."""
        def conta(binding: dict) -> dict:
            return next(q for q in binding["queries"] if q["name"] == "ext_conta")

        def drop(field: str) -> Callable[[dict], None]:
            def apply(binding: dict) -> None:
                query = conta(binding)
                query["filters"] = [c for c in query["filters"] if c.get("field") != field]
            return apply

        def other_operator(field: str) -> Callable[[dict], None]:
            def apply(binding: dict) -> None:
                for c in conta(binding)["filters"]:
                    if c.get("field") == field:
                        c.update(operator="eq", values=["2026-01-01"])
            return apply

        def optional(field: str) -> Callable[[dict], None]:
            """O filtro dentro de um `anyOf`: a conta passa se qualquer um dos lados valer, e o filtro não corta."""
            def apply(binding: dict) -> None:
                query = conta(binding)
                kept = [c for c in query["filters"] if c.get("field") != field]
                query["filters"] = kept + [{"anyOf": [{"field": field, "operator": "isNull"},
                                                      {"field": "id", "operator": "isNull"}]}]
            return apply

        for doc in self.EXTERNAL_DOCS:
            self.assertEqual([], self._findings_of(doc, self._external_binding_of(doc)))
            for field in self.ACCOUNT_NOT_READ:
                for label, make in (("sem o filtro", drop), ("com outro operador", other_operator),
                                    ("dentro de um anyOf", optional)):
                    with self.subTest(doc=doc, field=field, label=label):
                        binding = self._external_binding_of(doc)
                        make(field)(binding)
                        found = self._findings_of(doc, binding)
                        self.assertTrue(any(field in f and "isNull" in f for f in found), found)

    def test_the_external_base_binding_cuts_the_account_by_the_cnpj_root_and_reads_the_rest_by_its_keys(self) -> None:
        self.assertEqual([], self._external_findings(self._external_binding()))

    def test_the_external_base_binding_is_caught_without_the_cnpj_root_filter(self) -> None:
        """Sem o filtro pela raiz do CNPJ a conta de outra instituição, de mesmo número, entra no arquivo."""
        binding = self._external_binding()
        conta = next(q for q in binding["queries"] if q.get("dataSource") == self.EXTERNAL_SOURCE and q["table"] == "conta")
        conta["filters"] = [c for c in conta["filters"] if c.get("field") != "instituicao_cnpj_base"]
        self.assertTrue(any("raiz do CNPJ" in f for f in self._external_findings(binding)))

    def test_the_external_base_binding_is_caught_when_the_root_is_not_from_the_attempt_row(self) -> None:
        binding = self._external_binding()
        conta = next(q for q in binding["queries"] if q.get("dataSource") == self.EXTERNAL_SOURCE and q["table"] == "conta")
        for c in conta["filters"]:
            if c.get("field") == "instituicao_cnpj_base":
                c["values"] = [{"parameter": "attemptId"}]
        self.assertTrue(any("raiz do CNPJ" in f for f in self._external_findings(binding)))

        binding = self._external_binding()
        conta = next(q for q in binding["queries"] if q.get("dataSource") == self.EXTERNAL_SOURCE and q["table"] == "conta")
        for c in conta["filters"]:
            if c.get("field") == "instituicao_cnpj_base":
                c["values"] = ["12345678"]
        self.assertTrue(any("raiz do CNPJ" in f for f in self._external_findings(binding)))

    def test_the_external_base_binding_is_caught_when_a_table_without_institution_is_read_by_the_request(self) -> None:
        """Pessoa, vínculo e identificação anterior não têm coluna de instituição: só a chave da conta cortada as alcança."""
        mutations = {
            "vínculo pelo número da conta do pedido": lambda q: q["filters"].append(
                {"field": "conta_id", "operator": "in", "values": [{"query": "alvo_externa", "column": "account_glued"}]}),
            "vínculo por parâmetro": lambda q: q["filters"].append(
                {"field": "pessoa_id", "operator": "in", "values": [{"parameter": "attemptId"}]}),
            "vínculo por literal": lambda q: q["filters"].append(
                {"field": "conta_id", "operator": "in", "values": ["1"]}),
            "vínculo sem chave": lambda q: q.update(
                filters=[c for c in q["filters"] if c.get("field") != "conta_id"]),
            "vínculo sem select": lambda q: q.pop("select"),
        }
        for label, mutate in mutations.items():
            with self.subTest(label):
                binding = self._external_binding()
                vinculo = next(q for q in binding["queries"]
                               if q.get("dataSource") == self.EXTERNAL_SOURCE and q["table"] == "vinculo")
                mutate(vinculo)
                self.assertNotEqual([], self._external_findings(binding))

    def test_the_external_base_binding_is_caught_when_the_previous_identification_is_read_by_the_request_number(self) -> None:
        binding = self._external_binding()
        binding["queries"].append({
            "name": "ext_numero_antigo", "dataSource": self.EXTERNAL_SOURCE, "table": "conta_identificacao_anterior",
            "filters": [{"field": "numero_conta", "operator": "in",
                         "values": [{"query": "alvo_externa", "column": "account_glued"}]}],
            "select": ["conta_id"]})
        self.assertNotEqual([], self._external_findings(binding))

    # --- CCS0002 e ACCS005 sobre a base externa: a pessoa consultada só é alcançada pela conta da instituição ---

    PERSON_DOCS = ("ccs0002", "accs005")
    # As colunas que o junte da conta e o da pessoa trazem para a leitura do vínculo, e a coluna de onde vêm.
    PERSON_JOINED_ROOT = "conta_instituicao"
    PERSON_JOINED_DOCUMENT = "pessoa_documento"

    def _person_binding(self, doc: str) -> dict:
        path = self.REPO / self.FAMILY / doc / self.EXTERNAL
        return yaml.safe_load(path.read_text(encoding="utf-8"))

    @staticmethod
    def _attempt_row(queries: dict, name: str, table: str) -> bool:
        """A consulta lê `table` do br-ccs só pelo `attemptId` do pedido."""
        query = queries.get(name, {})
        attempt = [c for c in CcsFamily._leaf_conditions(query.get("filters")) if c.get("field") == "attempt_id"]
        return (query.get("dataSource") == "plugin_ccs" and query.get("table") == table
                and [CcsFamily._value_kinds(c) for c in attempt] == [[("parameter", "attemptId")]])

    def _root_comes_from_the_header_of_the_attempt(self, queries: dict, kinds: list) -> bool:
        """A raiz do CNPJ é a do emissor do cabeçalho do pedido da tentativa (`issuer_cnpj_base`).

        O cabeçalho é lido pelo `detail_request_id` da linha da pessoa consultada, que só se acha pelo `attemptId`.
        """
        if len(kinds) != 1 or kinds[0][0] != "query" or kinds[0][2] != "issuer_cnpj_base":
            return False
        header = queries.get(kinds[0][1], {})
        by_request = [c for c in self._leaf_conditions(header.get("filters")) if c.get("field") == "detail_request_id"]
        origin = [self._value_kinds(c) for c in by_request]
        return (header.get("dataSource") == "plugin_ccs" and header.get("table") == "detail_request_header"
                and len(origin) == 1 and len(origin[0]) == 1 and origin[0][0][0] == "query"
                and origin[0][0][2] == "detail_request_id"
                and self._attempt_row(queries, origin[0][0][1], "detail_request_queried_party"))

    def _person_findings(self, binding: dict) -> list[str]:
        """O que reprova no CCS0002 e no ACCS005 sobre a base externa: vazio quando cumprem as duas regras.

        (1) A conta lida da base é cortada pela raiz do CNPJ da instituição, que vem do cabeçalho do pedido da
        tentativa (cortado só pelo `attemptId`), nunca de um valor livre.
        (2) A pessoa da base externa só é alcançada por um vínculo de conta da instituição: a leitura do vínculo
        que recebe o documento do pedido leva, na MESMA leitura, o corte pela raiz através do junte da conta, e a
        tabela `pessoa` nunca é lida pelo documento. As demais leituras vêm só por chaves (`in`) da conta cortada.
        E toda consulta fixa lista as colunas que lê (`select`).
        """
        found: list[str] = []
        queries = {q["name"]: q for q in binding.get("queries") or []}
        external = {n: q for n, q in queries.items() if q.get("dataSource") == self.EXTERNAL_SOURCE}
        if not external:
            return [f"nenhuma consulta lê a fonte {self.EXTERNAL_SOURCE}"]

        for name, query in external.items():
            select = query.get("select")
            if not isinstance(select, list) or not select or "*" in select:
                found.append(f"{name}: a consulta não lista as colunas que lê")

        contas = [n for n, q in external.items() if q.get("table") == "conta"]
        if len(contas) != 1:
            return found + [f"esperava uma só leitura da tabela conta, achei {contas}"]
        conta = contas[0]
        found += self._account_state_findings(conta, external[conta])

        # (1) o corte pela raiz, e de onde a raiz vem
        cut = [c for c in self._leaf_conditions(external[conta].get("filters"))
               if c.get("field") == "instituicao_cnpj_base"]
        root = [kind for c in cut if c.get("operator") in ("eq", "in") for kind in self._value_kinds(c)]
        if len(cut) != 1 or not self._root_comes_from_the_header_of_the_attempt(queries, root):
            found.append(f"{conta}: a conta não é cortada pela raiz do CNPJ (issuer_cnpj_base) do cabeçalho do pedido")

        # (2) quem recebe o documento do pedido carrega o corte; o resto só por chave da conta cortada
        entries: list[str] = []
        for name, query in external.items():
            if name == conta:
                continue
            outsiders = []
            for cond in self._leaf_conditions(query.get("filters")):
                kinds = self._value_kinds(cond)
                if any(k[0] == "parameter" for k in kinds):
                    found.append(f"{name}: filtra {cond.get('field')} por parâmetro do pedido")
                if any(k[0] == "query" and k[1] not in external for k in kinds):
                    outsiders.append((cond.get("field"), kinds))
            if outsiders:
                entries.append(name)
                found += self._entry_findings(name, query, outsiders, queries, root)

        for name, query in external.items():
            if name == conta or name in entries:
                continue
            keyed = False
            for cond in self._leaf_conditions(query.get("filters")):
                kinds = self._value_kinds(cond)
                if cond.get("field") in self.EXTERNAL_KEYS:
                    if not kinds or any(k[0] != "query" or k[1] not in external for k in kinds):
                        found.append(f"{name}: a chave {cond.get('field')} só pode vir de uma consulta da base externa")
                    elif cond.get("operator") == "in":
                        keyed = True
            if not keyed:
                found.append(f"{name}: nenhuma chave (in) vinda de uma consulta da base externa")

        if not entries:
            found.append("nenhuma leitura da base externa recebe o documento do pedido")
        keys = [k for c in self._leaf_conditions(external[conta].get("filters")) if c.get("field") == "id"
                for k in self._value_kinds(c)]
        if not keys or any(k[0] != "query" or k[1] not in entries for k in keys):
            found.append(f"{conta}: a conta só pode ser achada pelo id vindo das leituras do vínculo da pessoa")

        def ancestors(name: str, seen: frozenset = frozenset()) -> set[str]:
            out = set()
            for cond in self._leaf_conditions(queries[name].get("filters")):
                for kind in self._value_kinds(cond):
                    if kind[0] == "query" and kind[1] in external and kind[1] not in seen:
                        out |= {kind[1]} | ancestors(kind[1], seen | {name})
            return out

        for name in external:
            if name not in (conta, *entries) and conta not in ancestors(name):
                found.append(f"{name}: a cadeia de chaves não passa pela conta cortada")
        return found

    def _entry_findings(self, name: str, query: dict, outsiders: list, queries: dict, root: list) -> list[str]:
        """A leitura que recebe valor de fora da base: só o documento da pessoa consultada e a raiz, e só no vínculo."""
        found = []
        if query.get("table") != "vinculo":
            found.append(f"{name}: a tabela {query.get('table')} é lida por valor de fora da base externa; só o vínculo "
                         f"recebe o documento do pedido")
        for field, kinds in outsiders:
            if field == self.PERSON_JOINED_DOCUMENT:
                ok = (len(kinds) == 1 and kinds[0][2] == "consulted_document"
                      and self._attempt_row(queries, kinds[0][1], "detail_request_queried_party"))
            elif field == self.PERSON_JOINED_ROOT:
                ok = self._root_comes_from_the_header_of_the_attempt(queries, kinds)
            else:
                ok = False
            if not ok:
                found.append(f"{name}: filtra {field} por valor de uma consulta que não é da base externa")
        fields = [f for f, _ in outsiders]
        if self.PERSON_JOINED_DOCUMENT in fields and self.PERSON_JOINED_ROOT not in fields:
            found.append(f"{name}: a pessoa do pedido é lida sem o corte pela raiz do CNPJ na mesma leitura")
        joins = {j.get("table"): j for j in query.get("join") or []}
        for table, brought in (("conta", {self.PERSON_JOINED_ROOT: "instituicao_cnpj_base"}),
                               ("pessoa", {self.PERSON_JOINED_DOCUMENT: "documento"})):
            join = joins.get(table, {})
            columns = join.get("columns") or {}
            if (join.get("type") != "inner" or join.get("match") != ({"conta_id": "id"} if table == "conta"
                                                                    else {"pessoa_id": "id"})
                    or any(columns.get(k) != v for k, v in brought.items())):
                found.append(f"{name}: o junte inner da tabela {table} não traz {', '.join(brought)}")
        return found

    def test_the_person_external_bindings_cut_the_account_by_the_root_and_reach_the_person_through_it(self) -> None:
        for doc in self.PERSON_DOCS:
            with self.subTest(doc=doc):
                self.assertEqual([], self._person_findings(self._person_binding(doc)))

    def test_the_person_external_bindings_are_caught_when_a_rule_is_broken(self) -> None:
        """Cada quebra reprova: a conta de outra instituição, ou a pessoa de outra, entraria no arquivo."""
        def query(binding: dict, name: str) -> dict:
            return next(q for q in binding["queries"] if q["name"] == name)

        def drop(binding: dict, name: str, field: str) -> None:
            q = query(binding, name)
            q["filters"] = [c for c in q["filters"] if c.get("field") != field]

        def set_values(binding: dict, name: str, field: str, values: list) -> None:
            for c in query(binding, name)["filters"]:
                if c.get("field") == field:
                    c["values"] = values

        mutations = {
            "conta sem o corte pela raiz": lambda b: drop(b, "ext_conta", "instituicao_cnpj_base"),
            "raiz por parâmetro": lambda b: set_values(b, "ext_conta", "instituicao_cnpj_base", [{"parameter": "attemptId"}]),
            "raiz escrita": lambda b: set_values(b, "ext_conta", "instituicao_cnpj_base", ["12345678"]),
            "raiz do destinatário": lambda b: set_values(
                b, "ext_conta", "instituicao_cnpj_base", [{"query": "cabecalho_externa", "column": "destinatario_cnpj_base"}]),
            "raiz de um cabeçalho que não é o da tentativa": lambda b: drop(b, "alvo_externa", "attempt_id"),
            "vínculo da pessoa sem o corte da instituição": lambda b: drop(b, "ext_vinculo_titular", "conta_instituicao"),
            "vínculo da pessoa sem o junte da conta": lambda b: query(b, "ext_vinculo_parte").update(
                join=[j for j in query(b, "ext_vinculo_parte")["join"] if j["table"] != "conta"]),
            "vínculo da pessoa com o junte da conta à esquerda": lambda b: next(
                j for j in query(b, "ext_vinculo_parte")["join"] if j["table"] == "conta").update(type="left"),
            "pessoa lida pelo documento do pedido": lambda b: b["queries"].append({
                "name": "ext_pessoa", "dataSource": self.EXTERNAL_SOURCE, "table": "pessoa",
                "filters": [{"field": "documento", "operator": "in",
                             "values": [{"query": "alvo_externa", "column": "consulted_document"}]}],
                "select": ["id", "nome"]}),
            "identificação anterior pelo documento do pedido": lambda b: b["queries"].append({
                "name": "ext_antigo", "dataSource": self.EXTERNAL_SOURCE, "table": "conta_identificacao_anterior",
                "filters": [{"field": "conta_id", "operator": "in",
                             "values": [{"query": "alvo_externa", "column": "consulted_document"}]}],
                "select": ["conta_id"]}),
            "conta achada pelo documento do pedido": lambda b: set_values(
                b, "ext_conta", "id", [{"query": "alvo_externa", "column": "consulted_document"}]),
            "titular por parâmetro": lambda b: query(b, "ext_titular")["filters"].append(
                {"field": "pessoa_id", "operator": "in", "values": [{"parameter": "attemptId"}]}),
            "partes por literal": lambda b: query(b, "ext_partes")["filters"].append(
                {"field": "conta_id", "operator": "in", "values": ["1"]}),
            "partes sem chave": lambda b: drop(b, "ext_partes", "conta_id"),
            "titular sem select": lambda b: query(b, "ext_titular").pop("select"),
        }
        for doc in self.PERSON_DOCS:
            for label, mutate in mutations.items():
                with self.subTest(doc=doc, label=label):
                    binding = self._person_binding(doc)
                    mutate(binding)
                    self.assertNotEqual([], self._person_findings(binding))

    def test_the_person_external_bindings_only_differ_by_the_contract(self) -> None:
        """O ACCS005 é o CCS0002 em arquivo: o mapeamento da base externa é o mesmo, e só o `contract:` muda.

        Não repete a conferência de `tools/gemeos.py` nas consultas e nos conjuntos (os testes do par de gêmeos a
        fixam): compara só o que `gemeos.py` não lê, como `apiVersion`, `kind` e `contractVersion` do arquivo.
        """
        twin, original = (self._person_binding(d) for d in ("accs005", "ccs0002"))
        self.assertEqual("br.bcb.ccs.accs005", twin.pop("contract"))
        self.assertEqual("br.bcb.ccs.ccs0002", original.pop("contract"))
        for read_by_gemeos in ("queries", "datasets"):
            twin.pop(read_by_gemeos), original.pop(read_by_gemeos)
        self.assertEqual(original, twin)

    def test_the_person_manuals_state_the_cut_and_what_the_external_base_does_not_do(self) -> None:
        for doc in self.PERSON_DOCS:
            manual = (self.REPO / self.FAMILY / doc / "manual.md").read_text(encoding="utf-8")
            for needle in (self.EXTERNAL, self.EXTERNAL_SOURCE, "instituicao_cnpj_base", "issuer_cnpj_base", "RPT-0297",
                           "parceiro", "nunca é lida pelo documento"):
                with self.subTest(doc=doc, needle=needle):
                    self.assertIn(needle, manual)
            with self.subTest(doc=doc, what="não diz mais que o mapeamento falta"):
                self.assertNotIn("não traz o mapeamento de referência", manual)

    # --- uma fonte adicional (`also`) é conferida como o mapeamento do próprio conjunto ---

    def _validate_external_with(self, change: Callable[[dict], object]) -> tuple[int, str]:
        self.build()
        self.mutate("ccs0004", change, file=self.EXTERNAL)
        return _run(self.root)

    def test_an_additional_source_reading_a_column_its_query_does_not_deliver_is_refused(self) -> None:
        """Um nome de coluna trocado numa fonte adicional renderiza célula vazia num arquivo que parece completo."""
        def typo(binding: dict) -> None:
            binding["datasets"]["contas"]["also"][0]["fields"]["agencia"]["column"] = "conta_agenciaXX"

        code, out = self._validate_external_with(typo)
        self.assertNotEqual(0, code, out)
        self.assertIn("'conta_agenciaXX', que a consulta 'ext_titular' não entrega", out)

    def test_the_source_label_fonte_has_a_closed_domain_and_the_examples_write_only_its_values(self) -> None:
        """Os templates decidem por `fonte == "base-externa"`: um rótulo fora de `midaz` e `base-externa` (`legado`, uma
        grafia errada) ganharia as regras do Midaz em silêncio. O contrato fecha o domínio de todo campo `fonte`, o
        motor recusa o valor fora dele ao escrever o campo, e os exemplos só escrevem os dois."""
        domain = ["midaz", "base-externa"]
        for doc in ("ccs0002", "accs005", "ccs0004"):
            contract = yaml.safe_load((self.REPO / self.FAMILY / doc / "contract.yaml").read_text(encoding="utf-8"))
            fields = [(d["name"], f) for d in contract["datasets"] for f in d["fields"] if f["name"] == "fonte"]
            self.assertIn("contas", [name for name, _ in fields], doc)
            for name, field in fields:
                with self.subTest(doc=doc, dataset=name):
                    self.assertEqual(domain, field.get("domain"))
            for file in self.CCS_BINDINGS[doc]:
                binding = yaml.safe_load((self.REPO / self.FAMILY / doc / file).read_text(encoding="utf-8"))
                written = []
                for entry in binding["datasets"].values():
                    for source in validate._sources(entry):
                        spec = (source.get("fields") or {}).get("fonte")
                        if isinstance(spec, dict) and spec.get("from") == "constant":
                            written.append(spec.get("value"))
                with self.subTest(doc=doc, binding=file):
                    self.assertTrue(written, "o exemplo mapeia `fonte` por constante")
                    self.assertEqual([], [value for value in written if value not in domain])

    def test_an_additional_source_reading_a_query_that_is_not_declared_is_refused(self) -> None:
        def unknown(binding: dict) -> None:
            binding["datasets"]["titulares"]["also"][0]["from"]["query"] = "ext_nao_existe"

        code, out = self._validate_external_with(unknown)
        self.assertNotEqual(0, code, out)
        self.assertIn("'ext_nao_existe', que não está declarada em queries", out)

    def test_an_additional_source_mapping_a_field_the_set_does_not_map_is_refused(self) -> None:
        """O motor recusa (uma fonte adicional não mapeia campo a mais): o exemplo que o cliente copia não pode ensinar o contrário."""
        def beyond(binding: dict) -> None:
            binding["datasets"]["titulares"]["also"][0]["fields"]["campoDeMais"] = {"from": "constant", "value": "x"}

        code, out = self._validate_external_with(beyond)
        self.assertNotEqual(0, code, out)
        self.assertIn("mapeia 'campoDeMais', que o mapeamento do conjunto não mapeia", out)

    # --- o marcador, a constante e as chaves de uma origem valem também numa fonte adicional ---

    def _validate_accs005_external_with(self, change: Callable[[dict], object]) -> tuple[int, str]:
        """O ACCS005 é o que tem `whenBlank` dentro de `also`: a mutação quebra a primeira fonte adicional de `contas`."""
        self.build()
        self.mutate("accs005", change, file=self.EXTERNAL)
        return _run(self.root)

    @staticmethod
    def _also_fields(binding: dict) -> dict:
        return binding["datasets"]["contas"]["also"][0]["fields"]

    def test_additional_source_fields_with_keys_of_mixed_types_are_reported_and_do_not_crash(self) -> None:
        """`yaml.safe_load` mantém a chave inteira e a booleana: `sorted()` sobre chaves de tipos mistos estourava."""
        def mixed(binding: dict) -> None:
            self._also_fields(binding).update({7: {"from": "constant", "value": "x"}, True: {"from": "constant", "value": "y"},
                                               "campoDeMais": {"from": "constant", "value": "z"}})

        code, out = self._validate_accs005_external_with(mixed)
        self.assertNotIn("Traceback", out)
        self.assertNotEqual(0, code, out)
        for name in ("7", "True", "campoDeMais"):
            self.assertIn(f"mapeia '{name}', que o mapeamento do conjunto não mapeia", out)

    def test_a_binding_with_a_yaml_alias_that_refers_to_itself_is_refused_and_does_not_crash(self) -> None:
        """`whenBlank: &w [*w]` compõe uma lista que contém a si mesma: a caminhada dos `whenBlank` seguia para sempre e
        o traceback tomava o lugar da mensagem. YAML malformado reprova com mensagem, nunca derruba a ferramenta."""
        self.build()
        path = self.root / self.FAMILY / "accs005" / self.EXTERNAL
        text = path.read_text(encoding="utf-8")
        marker = 'agencia: {from: query, column: conta_agencia, whenBlank: "-"}'
        self.assertIn(marker, text)
        path.write_text(text.replace(marker, "agencia: {from: query, column: conta_agencia, whenBlank: &w [*w]}", 1),
                        encoding="utf-8")
        code, out = _run(self.root)
        self.assertNotIn("Traceback", out)
        self.assertNotIn("RecursionError", out)
        self.assertNotEqual(0, code, out)
        self.assertIn("whenBlank é ", out)

    def test_a_date_marker_written_as_an_instant_is_read_in_the_day_of_the_document_zone(self) -> None:
        """O motor passa o marcador por writeField, e o civilDay do Reporter troca o instante RFC 3339 de um campo
        `date` pelo dia do `metadata.timezone` (todo contrato ccs o declara): um instante é um marcador válido."""
        def instant(text: str) -> Callable[[dict], object]:
            return lambda b: (self._also_fields(b)["titularInicio"].update({"whenBlank": text}),
                              b["datasets"]["partes"]["fields"]["inicio"].update({"whenBlank": text}))

        for text in ("2026-01-01T03:00:00Z", "2026-01-01T00:00:00.000Z", "2026-01-01T00:00:00-03:00",
                     "2026-01-01T03:00:00,5Z"):
            with self.subTest(marker=text):
                _, out = self._validate_accs005_external_with(instant(text))
                # O gêmeo (ccs0002) não leva a mutação, e a recusa de "os dois bindings diferem" não é desta conferência.
                self.assertNotIn("whenBlank", out)

        with self.subTest(marker="uma data que não existe"):
            code, out = self._validate_accs005_external_with(instant("2026-02-30"))
            self.assertNotEqual(0, code, out)
            self.assertIn("contas.also[1].titularInicio.whenBlank escreve '2026-02-30'", out)

        with self.subTest(marker="um instante que o motor não lê"):
            code, out = self._validate_accs005_external_with(instant("2026-01-01 03:00:00"))
            self.assertNotEqual(0, code, out)
            self.assertIn("é date, e o valor não é uma data AAAA-MM-DD que existe", out)

    def test_a_date_marker_written_as_an_instant_is_refused_in_a_contract_with_no_timezone(self) -> None:
        """Sem `metadata.timezone` o motor não converte (civilDay devolve o texto), e o instante não é um dia."""
        def no_zone(binding: dict) -> None:
            self._also_fields(binding)["titularInicio"].update({"whenBlank": "2026-01-01T03:00:00Z"})
            path = self.root / self.FAMILY / "accs005" / "contract.yaml"
            contract = yaml.safe_load(path.read_text(encoding="utf-8"))
            del contract["metadata"]["timezone"]
            path.write_text(yaml.safe_dump(contract, sort_keys=False, allow_unicode=True), encoding="utf-8")

        code, out = self._validate_accs005_external_with(no_zone)
        self.assertIn("contas.also[1].titularInicio.whenBlank escreve '2026-01-01T03:00:00Z'", out)
        self.assertNotEqual(0, code, out)

    def test_the_whenblank_of_an_additional_source_is_checked_as_the_one_of_the_set(self) -> None:
        """O motor lê cada `also` pelo mesmo leitor do conjunto (readFields) e confere o marcador de todas as fontes
        (refuseBlankMarkersTheFieldRefuses sobre everySource): um marcador ruim ali passava no validador e o motor
        recusava o documento publicado."""
        cases = {
            "vazio": (lambda f: f["agencia"].update({"whenBlank": ""}),
                      "contas.also[1].agencia.whenBlank está vazio"),
            "lista": (lambda f: f["agencia"].update({"whenBlank": ["-"]}),
                      "contas.also[1].agencia.whenBlank é ['-']; é um texto"),
            "numa constante": (lambda f: f.update({"titularNome": {"from": "constant", "value": "X", "whenBlank": "-"}}),
                               "contas.also[1].titularNome.whenBlank está num campo que vem de 'constant'"),
            "ao lado de pendingReason": (lambda f: f["agencia"].update({"pendingReason": "a entidade informa"}),
                                         "contas.also[1].agencia.whenBlank está ao lado de pendingReason"),
            "que o tipo do campo recusa": (lambda f: f["titularInicio"].update({"whenBlank": "-"}),
                                           "contas.also[1].titularInicio.whenBlank escreve '-', que o campo "
                                           "'contas.titularInicio' recusa: é date"),
            "que o normalize apaga num obrigatório": (lambda f: f["titularDocumento"].update({"whenBlank": "-"}),
                                                       "contas.also[1].titularDocumento.whenBlank escreve '-', que o "
                                                       "campo 'contas.titularDocumento' recusa: o campo é obrigatório"),
        }
        for name, (change, expected) in cases.items():
            with self.subTest(marker=name):
                code, out = self._validate_accs005_external_with(lambda b: change(self._also_fields(b)))
                self.assertNotEqual(0, code, out)
                self.assertNotIn("Traceback", out)
                self.assertIn(expected, out)

    def test_the_whenblank_of_a_row_class_case_of_an_additional_source_is_checked(self) -> None:
        """O caminho gêmeo: cada caso de byRowClass de um campo de `also` é lido pelo mesmo leitor."""
        def case(binding: dict) -> None:
            self._also_fields(binding)["agencia"] = {"byRowClass": [
                {"when": {"column": "conta_tipo", "equals": "x"}, "from": "query", "column": "conta_agencia",
                 "whenBlank": ""}]}

        code, out = self._validate_accs005_external_with(case)
        self.assertNotEqual(0, code, out)
        self.assertIn("contas.also[1].agencia.byRowClass[0].whenBlank está vazio", out)

    def test_a_constant_with_no_value_in_an_additional_source_is_refused(self) -> None:
        """O motor recusa a constante sem valor (requireWhatTheOriginNeeds) em toda fonte, e o `""` é o mesmo vazio."""
        for name, written in {"sem value": {"from": "constant"}, "nulo": {"from": "constant", "value": None},
                              "vazio": {"from": "constant", "value": ""}}.items():
            with self.subTest(constant=name):
                code, out = self._validate_accs005_external_with(
                    lambda b: self._also_fields(b).update({"titularNome": dict(written)}))
                self.assertNotEqual(0, code, out)
                self.assertIn("contas.also[1].titularNome é uma constante sem valor", out)

    def test_an_origin_key_the_engine_does_not_read_in_an_additional_source_is_refused(self) -> None:
        """O motor recusa a chave que a origem de um campo não tem, em qualquer fonte (RefuseUnknownKeys)."""
        code, out = self._validate_accs005_external_with(
            lambda b: self._also_fields(b)["agencia"].update({"quandoVazio": "-"}))
        self.assertNotEqual(0, code, out)
        self.assertIn("contas.also[1].agencia declara 'quandoVazio', que a origem de um campo não tem", out)

    def test_an_additional_source_origin_the_engine_refuses_is_refused_as_the_one_of_the_set(self) -> None:
        """O motor aplica o bloco inteiro da origem a toda fonte (everySource) e recusa as quatro formas abaixo com
        RPT-0143 em `contas.also[1].agencia`; a conferência por campo é uma só, e roda nas fontes adicionais."""
        cases = {
            "from desconhecido": ({"from": "bogus"}, "contas.also[1].agencia resolve por 'bogus'; use query"),
            "byRowClass vazio": ({"byRowClass": []}, "contas.also[1].agencia.byRowClass está vazio"),
            "caso sem when": ({"byRowClass": [{"from": "constant", "value": "x"}]},
                              "contas.also[1].agencia.byRowClass[0] sem `when`"),
            "texto simples": ("x", "contas.also[1].agencia é 'x'; a origem de um campo é um mapa"),
        }
        for name, (written, expected) in cases.items():
            with self.subTest(origin=name):
                code, out = self._validate_accs005_external_with(lambda b: self._also_fields(b).update({"agencia": written}))
                self.assertNotEqual(0, code, out)
                self.assertNotIn("Traceback", out)
                self.assertIn(expected, out)

    def test_the_origins_of_the_published_additional_sources_stay_valid(self) -> None:
        """O que o catálogo publica em `also` (o `whenBlank: "-"` da agência do ACCS005) passa nas conferências novas."""
        self.build()
        code, out = _run(self.root)
        self.assertEqual(0, code, out)

    def test_an_additional_source_reads_the_computed_and_derived_columns_of_its_own_query(self) -> None:
        """O motor soma o que a consulta calcula e deriva às colunas dela (ownOutputsOf, addComputedAndDerived), listadas
        no `select` ou não: mapeá-las numa fonte adicional não é coluna que a consulta não entrega."""
        def own_outputs(binding: dict) -> None:
            query = next(q for q in binding["queries"] if q["name"] == "ext_titular")
            query["derive"] = [{"as": "mes_inicio", "from": "data_inicio", "apply": "month"}]
            query["compute"] = [{"as": "dobro", "case": {"column": "data_inicio", "when": {"x": {"column": "data_fim"}},
                                                         "otherwise": "refuse"}}]
            self._also_fields(binding).update({"titularNome": {"from": "query", "column": "mes_inicio"},
                                               "tipoConta": {"from": "query", "column": "dobro"}})

        code, out = self._validate_accs005_external_with(own_outputs)
        self.assertNotIn("não entrega", out)

    def test_a_filter_reads_the_computed_column_of_a_query_that_selects_without_listing_it(self) -> None:
        """O motor entrega o `select` e, ao lado dele, o que a consulta calcula e deriva (ownOutputsOf: o ramo do
        select soma addComputedAndDerived), e é isso que um filtro `{query, column}` lê antes do junte. A mutação
        que dizia o contrário para a derivada da própria origem que seleciona saiu: o motor a aceita."""
        def computed(binding: dict) -> None:
            query = next(q for q in binding["queries"] if q["name"] == "cabecalho_externa")
            query["compute"] = [{"as": "raiz", "case": {"column": "issuer_cnpj_base",
                                                       "when": {"x": {"column": "issuer_cnpj_base"}},
                                                       "otherwise": "refuse"}}]
            reader = next(q for q in binding["queries"] if q["name"] == "ext_vinculo_titular")
            reader["filters"][0]["values"] = [{"query": "cabecalho_externa", "column": "raiz"}]

        code, out = self._validate_accs005_external_with(computed)
        self.assertNotIn("não entrega antes do junte", out)

        def derived(binding: dict) -> None:
            query = next(q for q in binding["queries"] if q["name"] == "cabecalho_externa")
            query["derive"] = [{"as": "mes_cnpj", "from": "issuer_cnpj_base", "apply": "month"}]
            reader = next(q for q in binding["queries"] if q["name"] == "ext_vinculo_titular")
            reader["filters"][0]["values"] = [{"query": "cabecalho_externa", "column": "mes_cnpj"}]

        code, out = self._validate_accs005_external_with(derived)
        self.assertNotIn("não entrega antes do junte", out)

    def test_an_additional_source_still_refuses_a_column_its_query_does_not_deliver_beside_the_computed_ones(self) -> None:
        def with_own_and_a_typo(binding: dict) -> None:
            query = next(q for q in binding["queries"] if q["name"] == "ext_titular")
            query["derive"] = [{"as": "mes_inicio", "from": "data_inicio", "apply": "month"}]
            self._also_fields(binding).update({"titularNome": {"from": "query", "column": "mes_inicioXX"}})

        code, out = self._validate_accs005_external_with(with_own_and_a_typo)
        self.assertNotEqual(0, code, out)
        self.assertIn("'mes_inicioXX', que a consulta 'ext_titular' não entrega", out)

    def test_the_ccs0004_manual_states_what_the_external_base_does_not_do(self) -> None:
        """O manual diz o nome da fonte, a coluna do corte, e que o parceiro não gera por este mapeamento."""
        manual = (self.REPO / self.FAMILY / "ccs0004" / "manual.md").read_text(encoding="utf-8")
        for needle in (self.EXTERNAL, self.EXTERNAL_SOURCE, "instituicao_cnpj_base", "RPT-0297", "parceiro"):
            self.assertIn(needle, manual, f"manual do ccs0004 sem '{needle}'")

    # --- a conta sem titular vigente e o tipo das datas da base externa (os três mapeamentos) ---

    EXTERNAL_DOCS = ("ccs0004", "ccs0002", "accs005")
    LAST_HOLDER = "ext_titular_encerrado"
    # As colunas de data que o mapeamento lê, e a tabela de cada uma.
    EXTERNAL_DATE_COLUMNS = {"conta": ("data_abertura", "data_encerramento"), "vinculo": ("data_inicio", "data_fim")}

    def _holder_findings(self, binding: dict) -> list[str]:
        """O que reprova na leitura do titular: vazio quando a conta sem titular vigente sai com o último titular.

        O titular vigente (`data_fim` vazio) é lido sempre. A conta que NÃO tem um vem do último titular, lido só
        pelas contas de `ext_conta` que a leitura anterior não devolveu (`nin`): sem esse corte uma conta com o
        titular antigo e o atual sairia duas vezes, e sem a leitura a conta encerrada junto com o titular não
        chegaria a `contas` (o CCS0004 a responderia como inexistente). Cada leitura alimenta `contas` com o
        mesmo mapeamento, e a pessoa de cada uma é lida.
        """
        found: list[str] = []
        queries = {q["name"]: q for q in binding.get("queries") or []}
        current, last = queries.get("ext_titular"), queries.get(self.LAST_HOLDER)
        if current is None or last is None:
            return [f"falta ext_titular ou {self.LAST_HOLDER}"]

        def conds(query: dict, field: str, operator: str) -> list[dict]:
            return [c for c in self._leaf_conditions(query.get("filters"))
                    if c.get("field") == field and c.get("operator") == operator]

        if len(conds(current, "data_fim", "isNull")) != 1:
            found.append("ext_titular não lê só o titular vigente (data_fim isNull): uma conta com o titular antigo "
                         "e o atual sairia duas vezes")
        if conds(last, "data_fim", "isNull"):
            found.append(f"{self.LAST_HOLDER} lê só o titular vigente, que ext_titular já lê: nenhuma conta sem "
                         f"titular vigente chegaria a contas")
        for field, operator, expected in (
                ("conta_id", "in", [("query", "ext_conta", "id")]),
                ("conta_id", "nin", [("query", "ext_titular", "conta_id")]),
                ("tipo_vinculo", "eq", [("literal", "PRIMARY_HOLDER")]),
                ("excluido_em", "isNull", [])):
            found_here = conds(last, field, operator)
            if len(found_here) != 1 or self._value_kinds(found_here[0]) != expected:
                found.append(f"{self.LAST_HOLDER}: o filtro {field} {operator} {expected} não está como a conta "
                             f"sem titular vigente exige")
        for key in ("dataSource", "table", "join", "select"):
            if last.get(key) != current.get(key):
                found.append(f"{self.LAST_HOLDER} lê {key} diferente de ext_titular: a conta sairia com outro mapeamento")

        datasets = binding.get("datasets") or {}
        also = (datasets.get("contas") or {}).get("also") or []
        if [a.get("from", {}).get("query") for a in also] != ["ext_titular", self.LAST_HOLDER]:
            found.append(f"contas não lê ext_titular e {self.LAST_HOLDER}, nessa ordem, como fontes adicionais")
        elif also[0].get("fields") != also[1].get("fields"):
            found.append(f"contas mapeia {self.LAST_HOLDER} diferente de ext_titular")
        if "titulares" in datasets:
            people = queries.get("ext_pessoa_titular") or {}
            read = [kind for c in conds(people, "id", "in") for kind in self._value_kinds(c)]
            if sorted(read) != sorted([("query", "ext_titular", "pessoa_id"), ("query", self.LAST_HOLDER, "pessoa_id")]):
                found.append(f"ext_pessoa_titular não lê a pessoa de ext_titular e a de {self.LAST_HOLDER}")
        return found

    def test_the_external_base_reads_the_last_holder_of_an_account_with_no_current_one(self) -> None:
        for doc in self.EXTERNAL_DOCS:
            with self.subTest(doc=doc):
                self.assertEqual([], self._holder_findings(self._external_binding_of(doc)))

    def test_the_external_base_holder_reading_is_caught_when_a_rule_is_broken(self) -> None:
        """Cada quebra reprova: a conta some de `contas`, ou sai duas vezes, ou sai sem a pessoa dela."""
        def query(binding: dict, name: str) -> dict:
            return next(q for q in binding["queries"] if q["name"] == name)

        def drop(binding: dict, name: str, field: str, operator: str) -> None:
            q = query(binding, name)
            q["filters"] = [c for c in q["filters"] if not (c.get("field") == field and c.get("operator") == operator)]

        def retarget(binding: dict, column: str) -> None:
            for c in query(binding, self.LAST_HOLDER)["filters"]:
                if c.get("operator") == "nin":
                    c["values"] = [{"query": "ext_titular", "column": column}]

        mutations = {
            "o titular vigente lido sem o corte da data": lambda b: drop(b, "ext_titular", "data_fim", "isNull"),
            "o último titular lido sem tirar as contas que têm vigente": lambda b: drop(
                b, self.LAST_HOLDER, "conta_id", "nin"),
            "o último titular tirando outra coluna": lambda b: retarget(b, "pessoa_id"),
            "o último titular só do vigente": lambda b: query(b, self.LAST_HOLDER)["filters"].append(
                {"field": "data_fim", "operator": "isNull"}),
            "o último titular de qualquer papel": lambda b: drop(b, self.LAST_HOLDER, "tipo_vinculo", "eq"),
            "o último titular de contas fora de ext_conta": lambda b: drop(b, self.LAST_HOLDER, "conta_id", "in"),
            "o último titular sem o junte da pessoa": lambda b: query(b, self.LAST_HOLDER).update(
                join=query(b, self.LAST_HOLDER)["join"][:1]),
            "o último titular não alimenta contas": lambda b: b["datasets"]["contas"]["also"].pop(),
            "o último titular mapeado em outra coluna": lambda b: b["datasets"]["contas"]["also"][1]["fields"][
                "agencia"].update(column="conta_tipo"),
            "a leitura do último titular sem existir": lambda b: b["queries"].remove(query(b, self.LAST_HOLDER)),
        }
        for doc in self.EXTERNAL_DOCS:
            for label, mutate in mutations.items():
                with self.subTest(doc=doc, label=label):
                    binding = self._external_binding_of(doc)
                    mutate(binding)
                    self.assertNotEqual([], self._holder_findings(binding))
        # só o CCS0004 tem o conjunto `titulares`: a pessoa do último titular tem de ser lida também
        binding = self._external_binding()
        query(binding, "ext_pessoa_titular")["filters"][0]["values"].pop()
        self.assertNotEqual([], self._holder_findings(binding))

    # --- o vínculo de titular ENCERRADO: detectado e recusado, nunca respondido errado ---

    # O conjunto que carrega os vínculos de titular encerrados, a leitura da base externa que o alimenta e a recusa
    # do template, em cada documento. O conjunto só detecta: não vai ao arquivo.
    ENDED_HOLDER_SET = {"ccs0002": "titularesEncerrados", "accs005": "titularesEncerrados",
                        "ccs0004": "titularesAnteriores"}
    ENDED_HOLDER_READ = {"ccs0002": "ext_titular_encerrado_da_conta", "accs005": "ext_titular_encerrado_da_conta",
                         "ccs0004": "ext_titular_anterior"}
    # Nos documentos por pessoa, a leitura que diz em que contas a pessoa só foi titular por um vínculo encerrado: ela
    # não alimenta o arquivo nem `ext_conta`, só a leitura do histórico (`ENDED_HOLDER_READ`) lê as contas dela.
    ENDED_HOLDER_DISCOVERY = "ext_vinculo_titular_encerrado"
    ENDED_HOLDER_REFUSAL = {
        "ccs0002": "consulted person was the holder through a holder link that ended in the requested period",
        "accs005": "consulted person was the holder through a holder link that ended in the requested period",
        "ccs0004": "the account had a holder link that ended in the requested period"}
    ENDED_HOLDER_ACCOUNT_REFUSAL = "the account had a holder link that ended in the requested period"

    def _ended_holder_findings(self, doc: str, contract: dict, reference: dict, external: dict, template: str) -> list[str]:
        """O que reprova na detecção do vínculo de titular encerrado: vazio quando o caso é recusado e o Midaz não muda.

        O contrato declara o conjunto (chave pelo id do vínculo). O mapeamento do Midaz o declara vazio
        (`emptyReason`) e não lê nada da base externa: o arquivo dele sai com os mesmos bytes. O mapeamento da base
        externa o alimenta por uma fonte adicional (`also`) de uma leitura própria, que só traz `PRIMARY_HOLDER` COM
        `data_fim`, e que nenhum outro conjunto nem leitura aproveita: a conta que a pessoa só teve por um vínculo
        encerrado não pode chegar a `contas`, senão passaria a ser respondida sem o histórico que falta. Nos
        documentos por pessoa a leitura traz os vínculos encerrados de toda conta que a resposta pode trazer (as de
        `ext_conta` e as da leitura de descoberta, `ext_vinculo_titular_encerrado`, que leva o corte pela raiz do CNPJ e
        o documento, na mesma leitura, e sem a conta lançada por engano nem a migrada), com o documento do titular e o
        encerramento da conta; no CCS0004, só as contas que têm titular vigente (as outras são de
        `ext_titular_encerrado`). O template percorre o conjunto e recusa.
        """
        found: list[str] = []
        name, read, refusal = self.ENDED_HOLDER_SET[doc], self.ENDED_HOLDER_READ[doc], self.ENDED_HOLDER_REFUSAL[doc]
        discovery = self.ENDED_HOLDER_DISCOVERY
        declared = {d["name"]: d for d in contract["datasets"]}.get(name)
        if declared is None:
            return [f"o contrato não declara o conjunto {name}"]
        if "vinculoId" not in ((declared.get("consolidation") or {}).get("key") or []):
            found.append(f"{name} não tem o id do vínculo na chave de consolidação")
        if any(f.get("required") for f in declared["fields"]):
            found.append(f"{name} tem campo obrigatório: o mapeamento próprio do conjunto fica sem valor, e uma pendência "
                         f"obrigatória bloquearia a aprovação")
        if doc != "ccs0004":
            fields = {f["name"]: f for f in declared["fields"]}
            columns = (declared.get("consolidation") or {}).get("columns") or {}
            if fields.get("documento", {}).get("normalize") != "alphanumeric":
                found.append(f"{name}.documento não é canônico (normalize: alphanumeric) como o titularDocumento de `contas`")
            if fields.get("encerramento", {}).get("type") != "date":
                found.append(f"{name}.encerramento não é a data do encerramento da conta")
            for column in ("documento", "encerramento", "fonte"):
                if columns.get(column) != "first":
                    found.append(f"{name}.{column} não está na consolidação (first)")
            if "fonte" in ((declared.get("consolidation") or {}).get("key") or []):
                found.append(f"{name}.fonte está na chave: o vínculo é identificado pelo id dele")
            if fields.get("fonte", {}).get("domain") != ["midaz", "base-externa"]:
                found.append(f"{name}.fonte não tem o domínio fechado [midaz, base-externa] de contas.fonte: o vínculo se ligaria à "
                             f"conta de outra fonte de mesmo id")
        empty = (reference["datasets"] or {}).get(name)
        if not isinstance(empty, dict) or set(empty) != {"emptyReason"} or not str(empty.get("emptyReason")).strip():
            found.append(f"o mapeamento do Midaz não declara {name} vazio (emptyReason): ele não lê nada a mais")
        if any(q.get("dataSource") == "ccs_base_externa" for q in reference["queries"]):
            found.append("o mapeamento do Midaz lê a base externa")
        queries = {q["name"]: q for q in external["queries"]}

        def conds(query: dict, field: str, operator: str) -> list[dict]:
            return [c for c in self._leaf_conditions(query.get("filters")) if c.get("field") == field and c.get("operator") == operator]

        def check(read_name: str, required: list) -> None:
            query = queries.get(read_name)
            if query is None:
                found.append(f"falta a leitura {read_name} da base externa")
                return
            for field, operator, expected in required:
                here = conds(query, field, operator)
                if len(here) != 1 or self._value_kinds(here[0]) != expected:
                    found.append(f"{read_name}: o filtro {field} {operator} {expected} não está como a detecção exige")

        ended = [("tipo_vinculo", "eq", [("literal", "PRIMARY_HOLDER")]), ("data_fim", "notNull", []), ("excluido_em", "isNull", [])]
        if doc == "ccs0004":
            check(read, ended + [("conta_id", "in", [("query", "ext_titular", "conta_id")])])
        else:
            check(read, ended + [("conta_id", "in", [("query", "ext_conta", "id"), ("query", discovery, "conta_id")])])
            check(discovery, ended + [("conta_instituicao", "in", [("query", "cabecalho_externa", "issuer_cnpj_base")]),
                                      ("pessoa_documento", "in", [("query", "alvo_externa", "consulted_document")]),
                                      ("conta_excluida", "isNull", []), ("conta_migrada", "isNull", [])])
            if "conta_id" not in ((queries.get(discovery) or {}).get("select") or []):
                found.append(f"{discovery} não seleciona conta_id: a leitura do histórico não acha as contas dela")
        if read not in queries:
            return found
        also = (external["datasets"].get(name) or {}).get("also") or []
        if (external["datasets"].get(name) or {}).get("from"):
            found.append(f"{name} tem leitura própria: a base externa só entra como fonte adicional (sem o corte da instituição)")
        if [a.get("from", {}).get("query") for a in also] != [read]:
            found.append(f"{name} não lê {read} como a única fonte adicional")
        elif not external["datasets"][name].get("fields"):
            found.append(f"{name} não mapeia os campos do conjunto (a fonte adicional mapeia os mesmos)")
        elif doc != "ccs0004":
            mapped = also[0].get("fields") or {}
            for field, column in (("documento", "pessoa_documento"), ("encerramento", "conta_encerramento")):
                if (mapped.get(field) or {}).get("column") != column:
                    found.append(f"{name}.{field} não vem de {column}")
            if mapped.get("fonte") != {"from": "constant", "value": "base-externa"}:
                found.append(f"{name}.fonte não é a constante `base-externa` na fonte adicional: {mapped.get('fonte')}")
            if (external["datasets"][name].get("fields") or {}).get("fonte", {}).get("from") != "manual":
                found.append(f"{name}.fonte não tem o mapeamento próprio sem valor (`manual`) como os outros campos do conjunto")
            joins = {c for j in queries[read].get("join") or [] for c in (j.get("columns") or {})}
            if not {"pessoa_documento", "conta_encerramento"} <= joins:
                found.append(f"{read} não junta o documento da pessoa e o encerramento da conta")
        found.extend(self._instrument_comparison_findings(template))
        guarded_reads = (read, discovery) if doc != "ccs0004" else (read,)
        may_read = {discovery: {read}}
        for other in external["queries"]:
            for guarded in guarded_reads:
                if other["name"] != guarded and other["name"] not in may_read.get(guarded, set()) and any(
                        kind[:2] == ("query", guarded) for c in self._leaf_conditions(other.get("filters")) for kind in self._value_kinds(c)):
                    found.append(f"{other['name']} lê {guarded}: a conta do vínculo encerrado chegaria a `contas`")
        for other, dataset in external["datasets"].items():
            sources = [dataset.get("from")] + [a.get("from") for a in dataset.get("also") or []]
            for guarded in guarded_reads:
                if not (other == name and guarded == read) and any(isinstance(src, dict) and src.get("query") == guarded for src in sources):
                    found.append(f"{other} lê {guarded}: o vínculo encerrado iria ao arquivo")
        guard = [line for line in template.splitlines() if refusal in line]
        if len(guard) != 1:
            found.append(f"o template não recusa com '{refusal}' exatamente uma vez")
        elif "{% fail" not in guard[0] or f"for v in {name}" not in template:
            found.append(f"o template não recusa a partir do conjunto {name}")
        elif doc != "ccs0004":
            if len([line for line in template.splitlines() if self.ENDED_HOLDER_ACCOUNT_REFUSAL in line]) != 1:
                found.append(f"o template não recusa com '{self.ENDED_HOLDER_ACCOUNT_REFUSAL}' exatamente uma vez")
            if "under_injunction(cd)|length == 0" not in template.split(f"for v in {name} %}}\n")[1].splitlines()[0]:
                found.append("o template recusa a pessoa consultada sob liminar, que tem a resposta 01")
            for needle in ('former_end(v)|cut:"-"|integer >= from', "former_holder_answered(v)|length == 0",
                           "c.titularDocumento == v.documento", "former_holder_account_printed(v, cd, from, ref)|length != 0",
                           "v.documento == cd"):
                if needle not in template:
                    found.append(f"o template não confere {needle} na recusa do vínculo encerrado")
        else:
            if "former_end(v, c)" not in template:
                found.append("o template não limita o fim do vínculo anterior ao encerramento da conta (former_end)")
        return found

    def _ended_holder_inputs(self, doc: str) -> tuple:
        base = self.REPO / self.FAMILY / doc
        return (self._contract_of(doc), self._reference_of(doc), self._external_binding_of(doc),
                (base / "template.tpl").read_text(encoding="utf-8"))

    def test_the_ended_holder_links_are_read_only_to_detect_them_and_the_generation_is_refused(self) -> None:
        for doc in self.EXTERNAL_DOCS:
            with self.subTest(doc=doc):
                self.assertEqual([], self._ended_holder_findings(doc, *self._ended_holder_inputs(doc)))

    def test_the_ended_holder_detection_is_caught_when_a_rule_is_broken(self) -> None:
        """Cada quebra reprova: a leitura some, lê o que não devia, alimenta `contas`, ou o template deixa de recusar."""
        def query(binding: dict, name: str) -> dict:
            return next(q for q in binding["queries"] if q["name"] == name)

        def drop(read: str, field: str, operator: str) -> Callable[[dict], None]:
            def apply(binding: dict) -> None:
                q = query(binding, read)
                q["filters"] = [c for c in q["filters"] if not (c.get("field") == field and c.get("operator") == operator)]
            return apply

        for doc in self.EXTERNAL_DOCS:
            name, read, refusal = self.ENDED_HOLDER_SET[doc], self.ENDED_HOLDER_READ[doc], self.ENDED_HOLDER_REFUSAL[doc]
            account = "conta_id" if doc == "ccs0004" else "id"
            binding_mutations = {
                "a leitura dos encerrados removida": lambda b: b["queries"].remove(query(b, read)),
                "a leitura dos abertos também": drop(read, "data_fim", "notNull"),
                "a leitura de qualquer papel": drop(read, "tipo_vinculo", "eq"),
                "a leitura do vínculo lançado por engano": drop(read, "excluido_em", "isNull"),
                "o conjunto sem a fonte adicional": lambda b: b["datasets"][name].update(also=[]),
                "o conjunto lendo outra leitura": lambda b: b["datasets"][name]["also"][0]["from"].update(query="ext_conta"),
                "o conjunto no arquivo (lido pelo mapeamento próprio)": lambda b: b["datasets"][name].update(
                    **{"from": {"query": read}}),
            }
            if doc == "ccs0004":
                binding_mutations["a leitura das contas sem o corte de titular vigente"] = drop(read, "conta_id", "in")
            else:
                discovery = self.ENDED_HOLDER_DISCOVERY
                binding_mutations.update({
                    "a descoberta sem o corte pela raiz do CNPJ": drop(discovery, "conta_instituicao", "in"),
                    "a descoberta sem o documento da pessoa": drop(discovery, "pessoa_documento", "in"),
                    "a descoberta da conta lançada por engano": drop(discovery, "conta_excluida", "isNull"),
                    "a descoberta da conta migrada": drop(discovery, "conta_migrada", "isNull"),
                    "a descoberta sem a conta para ler o histórico": lambda b: query(b, discovery).update(
                        select=[c for c in query(b, discovery)["select"] if c != "conta_id"]),
                    "a descoberta alimenta ext_conta": lambda b: query(b, "ext_conta")["filters"][0]["values"].append(
                        {"query": discovery, "column": "conta_id"}),
                    "o histórico sem as contas de ext_conta": lambda b: query(b, read)["filters"][0]["values"].pop(0),
                    "o histórico sem as contas da descoberta": lambda b: query(b, read)["filters"][0]["values"].pop(1),
                    "o histórico alimenta ext_conta": lambda b: query(b, "ext_conta")["filters"][0]["values"].append(
                        {"query": read, "column": account}),
                    "o conjunto sem o documento do titular": lambda b: b["datasets"][name]["also"][0]["fields"].pop("documento"),
                    "o conjunto sem o encerramento da conta": lambda b: b["datasets"][name]["also"][0]["fields"].pop("encerramento"),
                    "o conjunto sem a fonte da base externa": lambda b: b["datasets"][name]["also"][0]["fields"].pop("fonte"),
                    "o conjunto com o rótulo do Midaz na fonte": lambda b: b["datasets"][name]["also"][0]["fields"]["fonte"].update(
                        value="midaz"),
                    "o histórico sem o encerramento da conta": lambda b: query(b, read)["join"][0]["columns"].pop("conta_encerramento"),
                })
            for label, mutate in binding_mutations.items():
                with self.subTest(doc=doc, label=label):
                    contract, reference, external, template = self._ended_holder_inputs(doc)
                    mutate(external)
                    self.assertNotEqual([], self._ended_holder_findings(doc, contract, reference, external, template))

            other_mutations = {
                "o Midaz sem declarar o conjunto vazio": lambda contract, reference: reference["datasets"].pop(name),
                "o Midaz lendo a base externa": lambda contract, reference: reference["queries"].append(
                    {"name": "x", "dataSource": "ccs_base_externa", "table": "vinculo"}),
                "o conjunto com campo obrigatório": lambda contract, reference: next(
                    d for d in contract["datasets"] if d["name"] == name)["fields"][0].update(required=True),
            }
            if doc != "ccs0004":
                def ended(contract: dict) -> dict:
                    return next(d for d in contract["datasets"] if d["name"] == name)

                other_mutations.update({
                    "o conjunto sem o campo fonte": lambda contract, reference: ended(contract).update(
                        fields=[f for f in ended(contract)["fields"] if f["name"] != "fonte"]),
                    "a fonte do conjunto sem domínio fechado": lambda contract, reference: next(
                        f for f in ended(contract)["fields"] if f["name"] == "fonte").pop("domain"),
                    "a fonte do conjunto na chave": lambda contract, reference: ended(contract)["consolidation"]["key"].append("fonte"),
                    "a fonte do conjunto sem regra de coluna": lambda contract, reference: ended(contract)["consolidation"][
                        "columns"].pop("fonte"),
                })
            for label, mutate in other_mutations.items():
                with self.subTest(doc=doc, label=label):
                    contract, reference, external, template = self._ended_holder_inputs(doc)
                    mutate(contract, reference)
                    self.assertNotEqual([], self._ended_holder_findings(doc, contract, reference, external, template))

            contract, reference, external, template = self._ended_holder_inputs(doc)
            guard = next(line for line in template.splitlines() if refusal in line)
            template_mutations = {
                "a recusa removida": template.replace(guard + "\n", ""),
                "a recusa de outra frase": template.replace(refusal, "outra frase"),
                "o laço de outro conjunto": template.replace(f"for v in {name}", "for v in contas"),
            }
            if doc != "ccs0004":
                template_mutations["a pessoa sob liminar recusada"] = template.replace(
                    "under_injunction(cd)|length == 0 and ", "")
                template_mutations["a recusa da conta da resposta removida"] = template.replace(
                    self.ENDED_HOLDER_ACCOUNT_REFUSAL, "outra frase")
                template_mutations["a conta que a resposta não imprime também recusa"] = template.replace(
                    "former_holder_account_printed(v, cd, from, ref)|length != 0", "true")
                template_mutations["o vínculo termina no fim gravado, sem o teto do encerramento"] = template.replace(
                    "former_end(v)|length == 0 or former_end(v)|cut", "v.fim|length == 0 or v.fim|cut")
                template_mutations["o titular de outra pessoa nunca é o da conta"] = template.replace(
                    "c.titularDocumento == v.documento", "c.titularDocumento == cd")
                template_mutations["o vínculo encerrado ligado à conta sem a fonte, no titular respondido"] = template.replace(
                    "c.fonte == v.fonte and c.instrumentoId == v.instrumentoId and c.titularDocumento", "c.instrumentoId == v.instrumentoId and c.titularDocumento")
                template_mutations["o vínculo encerrado ligado à conta sem a fonte, na conta impressa"] = template.replace(
                    "c.fonte == v.fonte and c.instrumentoId == v.instrumentoId %}{{ bdv_in_period", "c.instrumentoId == v.instrumentoId %}{{ bdv_in_period")
            else:
                template_mutations["o fim do vínculo anterior sem o teto do encerramento"] = template.replace(
                    "former_end(v, c)", "v.fim")
            for label, mutated in template_mutations.items():
                with self.subTest(doc=doc, label=label):
                    self.assertNotEqual(template, mutated)
                    self.assertNotEqual([], self._ended_holder_findings(doc, contract, reference, external, mutated))

    # --- nenhuma ligação entre conjuntos por id do instrumento dispensa a fonte, e a mesma conta nas duas bases recusa ---

    INSTRUMENT_COMPARISON = re.compile(r"\b(\w+)\.instrumentoId\s*==\s*(\w+)\.instrumentoId")
    SAME_ACCOUNT_REFUSAL = "the same account appears in both account bases"
    # O detector de premissa: a linha de `partes` ou de `titularesEncerrados` de uma fonte com o id de uma conta que ficou com
    # a outra fonte. A conta é o id do instrumento: com a fonte diferente e o mesmo id é a mesma conta, e a agência e o número
    # não entram na decisão. A macro devolve o BDV dessa conta no período, e a recusa só vale quando ele sai.
    SAME_ACCOUNT_MACRO_HEAD = "{%- macro bdv_of_the_same_account_in_other_source(x, cd, from, ref) -%}"
    SAME_ACCOUNT_MACRO = (
        "{%- for c in contas %}{% if c.fonte != x.fonte and c.instrumentoId == x.instrumentoId "
        "%}{{ bdv_in_period(c, c.titularDocumento, cd, from, ref) }}{% endif %}{% endfor -%}")
    # O que a cópia da conta da outra fonte imprimiria para a linha de `partes` (e, sem BDV da cópia, a linha do titular que a resposta perderia). No caso
    # titular (a pessoa consultada é o titular da cópia, `as_holder`) a linha de um terceiro é impressa no Grupo Vinculado quando o
    # BDV da cópia sai (o filtro `pd != hd`), e a do próprio titular nunca: com o BDV saindo ele é impresso uma vez, como titular, e
    # com o BDV não saindo nada dele sai da cópia, e a linha dele é o vínculo no período que a resposta deixaria de fora, dizendo
    # 02. No caso vinculado só a linha da própria pessoa consultada sai (o vínculo dela no BDV), e a de um terceiro nunca é
    # impressa. A linha da pessoa consultada é a que faria o BDV sair (a cópia da outra fonte ainda não o traz): descartada, a
    # resposta diria 02 para quem tem um vínculo no período.
    PRINTED_PARTY_MACRO_HEAD = "{%- macro printed_party_of_the_same_account_in_other_source(x, cd, from, ref) -%}"
    PRINTED_PARTY_MACRO = (
        "{%- for c in contas %}{% if c.fonte != x.fonte and c.instrumentoId == x.instrumentoId "
        "%}"
        "{% if as_holder(c, c.titularDocumento, cd, from, ref)|length != 0 %}"
        "{% if bdv_in_period(c, c.titularDocumento, cd, from, ref)|length != 0 %}"
        "{% if x.documento != c.titularDocumento %}s{% endif %}"
        "{% elif x.documento == c.titularDocumento %}s{% endif %}"
        "{% elif x.documento == cd %}s{% endif %}{% endif %}{% endfor -%}")
    # A recusa só vale quando a linha SAIRIA da resposta: a pessoa consultada fora de liminar, a linha no período pedido (a
    # parte pelas datas dela; o vínculo encerrado pelas condições da recusa do vínculo encerrado) e, na parte, a cópia da conta
    # a imprimiria (a macro acima); no vínculo encerrado, o BDV da conta que sai.
    SAME_ACCOUNT_PARTY_GATES = (
        "{% if under_injunction(cd)|length == 0 and party_in_period(p, from, ref)|length != 0 "
        "and printed_party_of_the_same_account_in_other_source(p, cd, from, ref)|length != 0 %}")
    SAME_ACCOUNT_LINK_GATES = (
        '{% if under_injunction(cd)|length == 0 and (v.inicio|length == 0 or v.inicio|cut:"-"|integer <= ref) '
        'and (former_end(v)|length == 0 or former_end(v)|cut:"-"|integer >= from) '
        "and bdv_of_the_same_account_in_other_source(v, cd, from, ref)|length != 0 %}")

    BRANCH_OR_NUMBER = re.compile(r"\.(agencia|conta)\b")
    BRANCH_OR_NUMBER_IN_THE_DECISION = ("a decisão de mesma conta entre as fontes olha a agência ou o número: a conta é o id do "
                                        "instrumento, e só ele")

    def _detector_span(self, template: str) -> range:
        """Onde ficam as macros do detector da mesma conta nas duas bases, o único lugar em que a fonte se compara com `!=`."""
        head = template.find(self.SAME_ACCOUNT_MACRO_HEAD)
        if head < 0:
            return range(0)
        end = template.find("{%- endmacro -%}", head)
        second = template.find(self.PRINTED_PARTY_MACRO_HEAD, end)
        if second >= 0 and template.find("{%- macro ", end + 1) == second:
            end = template.find("{%- endmacro -%}", second)
        return range(head, end)

    def _source_operators(self, template: str, position: int) -> str:
        """Os operadores que valem para a fonte ao lado de uma comparação de id: `==` numa ligação, `==` ou `!=` no detector."""
        return "==|!=" if position in self._detector_span(template) else "=="

    def _instrument_comparison_findings(self, template: str) -> list[str]:
        """Toda comparação de `instrumentoId` entre dois conjuntos, qualquer par de variáveis, leva a fonte ao lado.

        O id do instrumento de uma fonte pode ser o mesmo texto que o de outra (o `_id` do alias do Midaz e o `conta.id` da
        base externa são espaços de ids diferentes), então ligar duas linhas só por ele liga a linha de uma fonte à conta da
        outra. A fonte vem logo antes, nas duas ordens dos operandos, e a ligação a compara com `==`: só o detector da mesma
        conta nas duas bases compara com `!=`, de propósito, e uma ligação com a fonte invertida (`c.fonte != v.fonte`) ligaria
        a linha à conta da outra fonte.
        """
        found: list[str] = []
        for match in self.INSTRUMENT_COMPARISON.finditer(template):
            left, right = re.escape(match.group(1)), re.escape(match.group(2))
            operators = self._source_operators(template, match.start())
            before = template[:match.start()]
            if not re.search(rf"\b(?:{left}\.fonte\s*(?:{operators})\s*{right}\.fonte|{right}\.fonte\s*(?:{operators})\s*{left}\.fonte)\s+and\s+$", before):
                found.append(f"template.tpl:{before.count(chr(10)) + 1}: `{match.group(0)}` liga dois conjuntos pelo id do instrumento "
                             f"sem a fonte ao lado, ou com a fonte comparada com `!=` fora do detector da mesma conta: o id de uma fonte "
                             f"pode ser o mesmo texto que o da outra")
        return found

    def test_every_instrument_id_comparison_between_two_sets_carries_the_source(self) -> None:
        compared = 0
        for doc in CCS_DOCS:
            template = (self.REPO / self.FAMILY / doc / "template.tpl").read_text(encoding="utf-8")
            with self.subTest(doc=doc):
                self.assertEqual([], self._instrument_comparison_findings(template))
            compared += len(self.INSTRUMENT_COMPARISON.findall(template))
        self.assertGreater(compared, 0, "nenhuma comparação de instrumentoId achada: a guarda não olha nada")

    def test_an_instrument_id_comparison_without_the_source_is_caught_in_every_spelling(self) -> None:
        for doc in CCS_DOCS:
            template = (self.REPO / self.FAMILY / doc / "template.tpl").read_text(encoding="utf-8")
            for index, match in enumerate(self.INSTRUMENT_COMPARISON.finditer(template)):
                left, right = match.group(1), match.group(2)
                operators = self._source_operators(template, match.start())
                qualified = re.compile(rf"(?:{left}\.fonte\s*(?:{operators})\s*{right}\.fonte|{right}\.fonte\s*(?:{operators})\s*{left}\.fonte)\s+and\s+$")
                found = qualified.search(template[:match.start()])
                self.assertIsNotNone(found, f"{doc}: a comparação {index} não leva a fonte")
                for label, mutated in (
                        ("sem a fonte", template[:found.start()] + template[match.start():]),
                        ("com os operandos trocados e sem a fonte",
                         template[:found.start()] + f"{right}.instrumentoId == {left}.instrumentoId" + template[match.end():]),
                        ("com a fonte de outro par de variáveis",
                         template[:found.start()] + f"zz.fonte == yy.fonte and " + template[match.start():])):
                    with self.subTest(doc=doc, comparison=index, label=label):
                        self.assertNotEqual(template, mutated)
                        self.assertNotEqual([], self._instrument_comparison_findings(mutated))

    def test_a_join_with_the_source_compared_by_not_equal_is_caught_and_the_same_account_detector_is_not(self) -> None:
        """A ligação por id e fonte invertida (`c.fonte != v.fonte`) liga a linha à conta da outra fonte: a guarda a reprova.

        Só o detector da mesma conta nas duas bases compara a fonte com `!=`, e a guarda não o reprova.
        """
        inverted = 0
        for doc in CCS_DOCS:
            template = (self.REPO / self.FAMILY / doc / "template.tpl").read_text(encoding="utf-8")
            detector = self._detector_span(template)
            for index, match in enumerate(self.INSTRUMENT_COMPARISON.finditer(template)):
                if match.start() in detector:
                    continue
                source = re.search(r"(\w+\.fonte)\s*==\s*(\w+\.fonte)\s+and\s+$", template[:match.start()])
                self.assertIsNotNone(source, f"{doc}: a ligação {index} não leva a fonte com `==`")
                mutated = template[:source.start()] + f"{source.group(1)} != {source.group(2)} and " + template[match.start():]
                with self.subTest(doc=doc, join=index):
                    self.assertNotEqual(template, mutated)
                    self.assertNotEqual([], self._instrument_comparison_findings(mutated))
                inverted += 1
            if doc in self.PERSON_DOCS:
                in_detector = [m for m in self.INSTRUMENT_COMPARISON.finditer(template) if m.start() in detector]
                self.assertEqual(2, len(in_detector), f"{doc}: o detector da mesma conta tem duas comparações de id (o BDV e a parte impressa)")
                self.assertEqual(2, template.count("c.fonte != x.fonte and c.instrumentoId == x.instrumentoId"))
            self.assertEqual([], self._instrument_comparison_findings(template), f"{doc}: o detector, com `!=`, não é reprovado")
        self.assertGreater(inverted, 0, "nenhuma ligação por id e fonte achada: a guarda não olha nada")

    def _same_account_findings(self, template: str) -> list[str]:
        """A mesma conta nas duas bases recusa só o que sairia da resposta, antes da recusa do vínculo encerrado."""
        found: list[str] = []
        if self.SAME_ACCOUNT_MACRO not in template or self.SAME_ACCOUNT_MACRO_HEAD not in template:
            found.append("o template não tem a macro bdv_of_the_same_account_in_other_source: a fonte diferente e o mesmo id, e o BDV da "
                         "conta no período")
        if self.PRINTED_PARTY_MACRO not in template or self.PRINTED_PARTY_MACRO_HEAD not in template:
            found.append("o template não tem a macro printed_party_of_the_same_account_in_other_source: a mesma conta (a fonte diferente, o "
                         "mesmo id) na outra fonte, e o que a cópia dela imprimiria para a linha (no caso "
                         "titular, a linha de um terceiro com o BDV da cópia saindo e a do próprio titular com ele não saindo; no caso vinculado, "
                         "só a linha da pessoa consultada)")
        span = self._detector_span(template)
        decision = template[span.start:span.stop] + "".join(line for line in template.split("\n") if self.SAME_ACCOUNT_REFUSAL in line)
        if self.BRANCH_OR_NUMBER.search(decision):
            found.append(self.BRANCH_OR_NUMBER_IN_THE_DECISION)
        for dataset, var, gates in (("partes", "p", self.SAME_ACCOUNT_PARTY_GATES), ("titularesEncerrados", "v", self.SAME_ACCOUNT_LINK_GATES)):
            loop = f"{{%- for {var} in {dataset} %}}{gates}{{% fail \"{self.SAME_ACCOUNT_REFUSAL}"
            if loop not in template:
                found.append(f"o template não recusa a linha de {dataset} que é da mesma conta que ficou com a outra fonte só quando ela sairia "
                             f"da resposta: fora de liminar, no período pedido e, na parte, só o que a cópia da conta imprimiria")
        if template.count(self.SAME_ACCOUNT_REFUSAL) != 2:
            found.append(f"o template não recusa com '{self.SAME_ACCOUNT_REFUSAL}' exatamente duas vezes (partes e vínculos encerrados)")
        main = template.find("consulted person was the holder through a holder link that ended")
        if main < 0 or template.rfind(self.SAME_ACCOUNT_REFUSAL) > main:
            found.append("a recusa da mesma conta nas duas bases vem depois da recusa do vínculo encerrado: a mensagem dela não apareceria")
        used = template.find("{%- macro former_end(v) -%}")
        if used < 0 or template.find(self.SAME_ACCOUNT_REFUSAL) < used:
            found.append("a recusa da mesma conta nas duas bases usa `former_end` antes de a macro existir")
        return found

    def test_the_same_account_in_both_account_bases_refuses_before_the_ended_holder_refusal(self) -> None:
        for doc in self.PERSON_DOCS:
            template = (self.REPO / self.FAMILY / doc / "template.tpl").read_text(encoding="utf-8")
            with self.subTest(doc=doc):
                self.assertEqual([], self._same_account_findings(template))

    def _move_same_account_loops_after_the_ended_holder_refusal(self, template: str) -> str:
        lines = template.split("\n")
        loops = [line for line in lines if self.SAME_ACCOUNT_REFUSAL in line]
        rest = [line for line in lines if self.SAME_ACCOUNT_REFUSAL not in line]
        at = next(i for i, line in enumerate(rest) if line.startswith("{%- comment %}O titular sem data de início"))
        return "\n".join(rest[:at] + loops + rest[at:])

    def test_the_same_account_refusal_is_caught_when_one_of_its_conditions_is_dropped(self) -> None:
        mutations = {
            "a fonte diferente removida": lambda t: t.replace("c.fonte != x.fonte and ", "", 1),
            "a mesma fonte, que recusaria o caminho de uma fonte só": lambda t: t.replace("c.fonte != x.fonte", "c.fonte == x.fonte", 1),
            "o id removido no BDV da conta": lambda t: t.replace(
                " and c.instrumentoId == x.instrumentoId %}{{ bdv_in_period", " %}{{ bdv_in_period", 1),
            "o id removido na parte impressa": lambda t: t.replace(
                " and c.instrumentoId == x.instrumentoId %}{% if as_holder(", " %}{% if as_holder(", 1),
            "a recusa das partes removida": lambda t: t.replace(
                "{%- for p in partes %}{% if under_injunction(cd)|length == 0 and ", "{%- for p in partes %}{% if false and ", 1),
            "a recusa dos vínculos encerrados removida": lambda t: t.replace(
                "{%- for v in titularesEncerrados %}{% if under_injunction(cd)|length == 0 and ",
                "{%- for v in titularesEncerrados %}{% if false and ", 1),
            "a recusa das partes sob liminar": lambda t: t.replace(
                "{%- for p in partes %}{% if under_injunction(cd)|length == 0 and ", "{%- for p in partes %}{% if ", 1),
            "a recusa dos vínculos encerrados sob liminar": lambda t: t.replace(
                "{%- for v in titularesEncerrados %}{% if under_injunction(cd)|length == 0 and ", "{%- for v in titularesEncerrados %}{% if ", 1),
            "a parte fora do período": lambda t: t.replace(
                "party_in_period(p, from, ref)|length != 0 and printed_party_of_the_same", "printed_party_of_the_same", 1),
            "o vínculo encerrado antes do período": lambda t: t.replace(
                '(former_end(v)|length == 0 or former_end(v)|cut:"-"|integer >= from) and bdv_of_the_same', "bdv_of_the_same", 1),
            "o vínculo encerrado que começa depois do período": lambda t: t.replace(
                '(v.inicio|length == 0 or v.inicio|cut:"-"|integer <= ref) and ', "", 1),
            "a parte sem o que a cópia da conta imprimiria": lambda t: t.replace(
                " and printed_party_of_the_same_account_in_other_source(p, cd, from, ref)|length != 0 %}", " %}", 1),
            "a parte sem a linha da pessoa consultada": lambda t: t.replace(
                "{% elif x.documento == cd %}s{% endif %}", "{% endif %}", 1),
            "a linha da pessoa consultada de qualquer pessoa": lambda t: t.replace(
                "{% elif x.documento == cd %}s{% endif %}", "{% else %}s{% endif %}", 1),
            "a parte sem o caso titular da cópia": lambda t: t.replace(
                "{% if as_holder(c, c.titularDocumento, cd, from, ref)|length != 0 %}{% if bdv_in_period(",
                "{% if true %}{% if bdv_in_period(", 1),
            "a parte do caso titular que é a do próprio titular, impressa": lambda t: t.replace(
                "{% if x.documento != c.titularDocumento %}s{% endif %}{% elif", "s{% elif", 1),
            "a parte do caso titular sem o BDV da cópia": lambda t: t.replace(
                "{% if bdv_in_period(c, c.titularDocumento, cd, from, ref)|length != 0 %}{% if x.documento != c.titularDocumento %}s{% endif %}"
                "{% elif x.documento == c.titularDocumento %}s{% endif %}",
                "{% if x.documento != c.titularDocumento %}s{% elif bdv_in_period(c, c.titularDocumento, cd, from, ref)|length == 0 %}s{% endif %}", 1),
            "a linha do próprio titular sem o BDV da cópia, que não recusa": lambda t: t.replace(
                "{% elif x.documento == c.titularDocumento %}s{% endif %}{% elif x.documento == cd %}", "{% endif %}{% elif x.documento == cd %}", 1),
            "a linha de um terceiro sem o BDV da cópia, que recusa": lambda t: t.replace(
                "{% elif x.documento == c.titularDocumento %}s{% endif %}{% elif x.documento == cd %}", "{% else %}s{% endif %}{% elif x.documento == cd %}", 1),
            "o caso titular julgado pelo documento da parte": lambda t: t.replace(
                "{% if as_holder(c, c.titularDocumento, cd, from, ref)|length != 0 %}", "{% if as_holder(c, x.documento, cd, from, ref)|length != 0 %}", 1),
            "a parte impressa na mesma fonte": lambda t: t.replace(
                "{% if c.fonte != x.fonte and c.instrumentoId == x.instrumentoId %}{% if as_holder(",
                "{% if c.fonte == x.fonte and c.instrumentoId == x.instrumentoId %}{% if as_holder(", 1),
            "o vínculo encerrado sem o BDV da conta": lambda t: t.replace(
                " and bdv_of_the_same_account_in_other_source(v, cd, from, ref)|length != 0 %}", " %}", 1),
            "o BDV da conta sem a regra do período": lambda t: t.replace(
                "x.instrumentoId %}{{ bdv_in_period(c, c.titularDocumento, cd, from, ref) }}", "x.instrumentoId %}s", 1),
            "a recusa de outra frase": lambda t: t.replace(self.SAME_ACCOUNT_REFUSAL, "outra frase", 1),
            "a recusa depois da do vínculo encerrado": lambda t: self._move_same_account_loops_after_the_ended_holder_refusal(t),
        }
        for doc in self.PERSON_DOCS:
            template = (self.REPO / self.FAMILY / doc / "template.tpl").read_text(encoding="utf-8")
            for label, mutate in mutations.items():
                with self.subTest(doc=doc, label=label):
                    mutated = mutate(template)
                    self.assertNotEqual(template, mutated)
                    self.assertNotEqual([], self._same_account_findings(mutated))

    def test_the_branch_or_the_number_back_in_the_decision_of_the_same_account_is_caught(self) -> None:
        for doc in self.PERSON_DOCS:
            template = (self.REPO / self.FAMILY / doc / "template.tpl").read_text(encoding="utf-8")
            for after in ("{{ bdv_in_period", "{% if as_holder("):
                for column in ("agencia", "conta"):
                    with self.subTest(doc=doc, macro=after, column=column):
                        mutated = template.replace(f" and c.instrumentoId == x.instrumentoId %}}{after}",
                                                   f" and c.instrumentoId == x.instrumentoId and c.{column} == x.{column} %}}{after}", 1)
                        self.assertNotEqual(template, mutated)
                        self.assertIn(self.BRANCH_OR_NUMBER_IN_THE_DECISION, self._same_account_findings(mutated))

    # --- a pessoa com dois vínculos na mesma conta, e o titular sem início (só a base externa) ---

    # O que o template dos documentos por pessoa faz com a conta cujo titular a fonte guarda com datas próprias
    # (`fonte` `base-externa`). Todas as condições levam a fonte (ou o vínculo que falta), e não haver data no
    # vínculo, porque o `titularInicio` pode vir vazio (a coluna `data_inicio` aceita nulo): o Midaz segue a regra de
    # hoje, o titular é julgado pelo vínculo de titular, e a pessoa repetida na conta recusa qualquer que seja o período.
    PERSON_LINK_NEEDLES = (
        "{%- if cd and hd == cd and (c.fonte != \"base-externa\" or holder_in_period(c, from, ref)|length != 0) %}s{% endif -%}",
        "{%- if as_holder(c, hd, cd, from, ref)|length != 0 %}{{ holder_in_period(c, from, ref) }}"
        "{% else %}{{ party_cd_in_period(c, cd, from, ref) }}{% endif -%}",
        "and (c.fonte != \"base-externa\" or party_in_period(p, from, ref)|length != 0) %}s{% endif -%}",
        'holder_start(c)|length == 0 and not (holder_end(c)|length != 0 and holder_end(c)|cut:"-"|integer < from) '
        'and (hd == cd or party_cd_in_period(c, cd, from, ref)|length != 0) %}{% fail "holder link without a start date" %}',
    )

    def _person_link_findings(self, template: str) -> list[str]:
        return [f"o template não tem: {needle[:70]}..." for needle in self.PERSON_LINK_NEEDLES if template.count(needle) != 1]

    def test_the_person_templates_judge_the_links_of_the_account_base_each_by_its_own_period(self) -> None:
        for doc in ("ccs0002", "accs005"):
            template = (self.REPO / self.FAMILY / doc / "template.tpl").read_text(encoding="utf-8")
            with self.subTest(doc=doc):
                self.assertEqual([], self._person_link_findings(template))
            for number, needle in enumerate(self.PERSON_LINK_NEEDLES, 1):
                with self.subTest(doc=doc, mutant=number):
                    mutated = template.replace(needle, "")
                    self.assertNotEqual(template, mutated)
                    self.assertNotEqual([], self._person_link_findings(mutated))

    # --- o titular com o período do PRÓPRIO vínculo (os três documentos da família) ---

    # Os campos do titular que a base externa preenche, e a coluna do vínculo de onde cada um vem.
    HOLDER_DATES = {"titularInicio": "data_inicio", "titularFim": "data_fim"}
    HOLDER_LINK_READS = ("ext_titular", "ext_titular_encerrado")

    def _contract_of(self, doc: str) -> dict:
        return yaml.safe_load((self.REPO / self.FAMILY / doc / "contract.yaml").read_text(encoding="utf-8"))

    def _reference_of(self, doc: str) -> dict:
        return yaml.safe_load((self.REPO / self.FAMILY / doc / "binding.example.yaml").read_text(encoding="utf-8"))

    def _holder_dates_findings(self, contract: dict, reference: dict, external: dict) -> list[str]:
        """O que reprova no período do titular: vazio quando o vínculo próprio chega ao template e o Midaz não muda.

        O contrato declara, em `contas`, o início e o fim do vínculo do próprio titular como datas OPCIONAIS e os
        consolida por `first`: obrigatórias, o Midaz (que não as tem) recusaria a geração. O mapeamento de
        referência não as lê de consulta nenhuma (o titular do Midaz vale pela vida da conta, e o arquivo sai com
        os mesmos bytes de antes). O da base externa as lê do vínculo, nas duas leituras do titular (o vigente e o
        encerrado), e as duas leituras as selecionam.
        """
        found: list[str] = []
        contas = next((d for d in contract.get("datasets") or [] if d.get("name") == "contas"), {})
        fields = {f.get("name"): f for f in contas.get("fields") or []}
        columns = (contas.get("consolidation") or {}).get("columns") or {}
        for name in self.HOLDER_DATES:
            field = fields.get(name)
            if field is None or field.get("type") != "date" or field.get("required"):
                found.append(f"contas.{name} não é uma data opcional do contrato")
            if columns.get(name) != "first":
                found.append(f"contas.{name} não está na consolidação (first)")

        def own(binding: dict) -> dict:
            return ((binding.get("datasets") or {}).get("contas") or {}).get("fields") or {}

        for label, binding in (("o mapeamento de referência", reference), ("o mapeamento da base externa", external)):
            for name in self.HOLDER_DATES:
                spec = own(binding).get(name)
                if not (isinstance(spec, dict) and spec.get("from") == "manual" and "value" not in spec
                        and spec.get("pendingReason")):
                    found.append(f"{label} lê contas.{name} de uma fonte do Midaz: o titular do Midaz deixa de valer pela "
                                 f"vida da conta e o arquivo muda (deve ficar sem valor, como pendência)")

        queries = {q["name"]: q for q in external.get("queries") or []}
        also = ((external.get("datasets") or {}).get("contas") or {}).get("also") or []
        if [a.get("from", {}).get("query") for a in also] != list(self.HOLDER_LINK_READS):
            return found + [f"contas não lê {' e '.join(self.HOLDER_LINK_READS)} como fontes adicionais"]
        for source in also:
            query = source["from"]["query"]
            for name, column in self.HOLDER_DATES.items():
                if (source.get("fields") or {}).get(name) != {"from": "query", "column": column}:
                    found.append(f"{query}: contas.{name} não vem de {column}, a coluna do próprio vínculo")
                if column not in (queries.get(query, {}).get("select") or []):
                    found.append(f"{query} não seleciona {column}")
        return found

    def test_the_holder_carries_the_start_and_the_end_of_its_own_link_in_the_three_documents(self) -> None:
        for doc in self.EXTERNAL_DOCS:
            with self.subTest(doc=doc):
                external = self._external_binding_of(doc)
                self.assertEqual([], self._holder_dates_findings(self._contract_of(doc), self._reference_of(doc), external))

    def test_the_holder_dates_are_caught_when_the_contract_or_the_mappings_drop_the_own_link(self) -> None:
        """Cada quebra reprova: o titular volta às datas da conta, ou o Midaz deixa de sair como saía."""
        def field(contract: dict, name: str) -> dict:
            contas = next(d for d in contract["datasets"] if d["name"] == "contas")
            return next(f for f in contas["fields"] if f["name"] == name)

        def dataset(contract: dict) -> dict:
            return next(d for d in contract["datasets"] if d["name"] == "contas")

        def query(binding: dict, name: str) -> dict:
            return next(q for q in binding["queries"] if q["name"] == name)

        contract_mutations = {
            "o início obrigatório": lambda c, r, e: field(c, "titularInicio").update(required=True),
            "o fim como texto": lambda c, r, e: field(c, "titularFim").update(type="string"),
            "o início fora da consolidação": lambda c, r, e: dataset(c)["consolidation"]["columns"].pop("titularInicio"),
            "o campo do fim sumiu": lambda c, r, e: dataset(c)["fields"].remove(field(c, "titularFim")),
        }
        reference_mutations = {
            "o Midaz lendo o início de uma consulta": lambda c, r, e: r["datasets"]["contas"]["fields"].update(
                titularInicio={"from": "query", "column": "banking_details.opening_date"}),
            "o Midaz com o fim sem motivo": lambda c, r, e: r["datasets"]["contas"]["fields"]["titularFim"].pop(
                "pendingReason"),
            "o mapeamento externo sem o início do Midaz": lambda c, r, e: e["datasets"]["contas"]["fields"].pop(
                "titularInicio"),
        }
        external_mutations = {
            "o início vindo da abertura da conta": lambda c, r, e: e["datasets"]["contas"]["also"][0]["fields"].update(
                titularInicio={"from": "query", "column": "conta_abertura"}),
            "o fim vindo do encerramento da conta": lambda c, r, e: e["datasets"]["contas"]["also"][1]["fields"].update(
                titularFim={"from": "query", "column": "conta_encerramento"}),
            "o titular encerrado sem o fim do vínculo": lambda c, r, e: e["datasets"]["contas"]["also"][1][
                "fields"].pop("titularFim"),
            "o titular vigente sem selecionar o início": lambda c, r, e: query(e, "ext_titular")["select"].remove(
                "data_inicio"),
            "o titular encerrado sem selecionar o fim": lambda c, r, e: query(e, "ext_titular_encerrado")[
                "select"].remove("data_fim"),
        }
        mutations = {**contract_mutations, **reference_mutations, **external_mutations}
        for doc in self.EXTERNAL_DOCS:
            for label, mutate in mutations.items():
                with self.subTest(doc=doc, label=label):
                    contract, reference = self._contract_of(doc), self._reference_of(doc)
                    external = self._external_binding_of(doc)
                    mutate(contract, reference, external)
                    self.assertNotEqual([], self._holder_dates_findings(contract, reference, external))

    # A fonte da conta decide como o titular é julgado nos três documentos: a `base-externa` guarda um vínculo por
    # linha, com as datas dele (que podem vir vazias), e o Midaz vale pela vida da conta. Decidir por haver data no
    # vínculo erra a conta da base externa com o início vazio.
    SOURCE_MARKER_DOCS = ("ccs0002", "accs005")

    def _source_marker_findings(self, doc: str, contract: dict, reference: dict, external: dict) -> list[str]:
        found: list[str] = []
        contas = next((d for d in contract.get("datasets") or [] if d.get("name") == "contas"), {})
        field = next((f for f in contas.get("fields") or [] if f.get("name") == "fonte"), None)
        if field is None or field.get("type") != "string" or not field.get("required"):
            found.append("contas.fonte não é um texto obrigatório do contrato")
        columns = (contas.get("consolidation") or {}).get("columns") or {}
        if doc in self.SOURCE_MARKER_DOCS and columns.get("fonte") != "first":
            found.append("contas.fonte não está na consolidação (first)")

        def own(binding: dict) -> dict:
            return ((binding.get("datasets") or {}).get("contas") or {}).get("fields") or {}

        for label, binding in (("o mapeamento de referência", reference), ("o mapeamento da base externa", external)):
            if own(binding).get("fonte") != {"from": "constant", "value": "midaz"}:
                found.append(f"{label} não escreve contas.fonte como a constante midaz")
        for source in ((external.get("datasets") or {}).get("contas") or {}).get("also") or []:
            if (source.get("fields") or {}).get("fonte") != {"from": "constant", "value": "base-externa"}:
                found.append(f"{source.get('from', {}).get('query')}: contas.fonte não é a constante base-externa")
        return found

    def test_the_account_says_which_source_it_came_from_in_the_three_documents(self) -> None:
        for doc in self.EXTERNAL_DOCS:
            with self.subTest(doc=doc):
                self.assertEqual([], self._source_marker_findings(
                    doc, self._contract_of(doc), self._reference_of(doc), self._external_binding_of(doc)))

    def test_the_source_of_the_account_is_caught_when_the_contract_or_the_mappings_drop_it(self) -> None:
        def contas(contract: dict) -> dict:
            return next(d for d in contract["datasets"] if d["name"] == "contas")

        mutations = {
            "o campo sumiu": lambda c, r, e: contas(c)["fields"].remove(
                next(f for f in contas(c)["fields"] if f["name"] == "fonte")),
            "o campo opcional": lambda c, r, e: next(
                f for f in contas(c)["fields"] if f["name"] == "fonte").update(required=False),
            "fora da consolidação": lambda c, r, e: contas(c)["consolidation"]["columns"].pop("fonte", None),
            "o Midaz sem a constante": lambda c, r, e: r["datasets"]["contas"]["fields"].pop("fonte"),
            "o Midaz com outro valor": lambda c, r, e: r["datasets"]["contas"]["fields"].update(
                fonte={"from": "constant", "value": "base-externa"}),
            "o titular vigente da base sem a constante": lambda c, r, e: e["datasets"]["contas"]["also"][0]["fields"].pop(
                "fonte"),
            "o titular encerrado da base como Midaz": lambda c, r, e: e["datasets"]["contas"]["also"][1]["fields"].update(
                fonte={"from": "constant", "value": "midaz"}),
        }
        for doc in self.EXTERNAL_DOCS:
            for label, mutate in mutations.items():
                if doc == "ccs0004" and label == "fora da consolidação":
                    continue  # a fonte do CCS0004 é chave de `contas`, e não coluna consolidada
                with self.subTest(doc=doc, label=label):
                    contract, reference = self._contract_of(doc), self._reference_of(doc)
                    external = self._external_binding_of(doc)
                    mutate(contract, reference, external)
                    self.assertNotEqual([], self._source_marker_findings(doc, contract, reference, external))

    # O que cada template imprime do titular, e a variável da conta nele. O template não se renderiza neste
    # repositório: a regra se fixa pela estrutura (o titular imprime as datas do vínculo, com a conta como
    # fallback), e a renderização com dados foi exercitada fora do repositório contra o motor do Reporter.
    HOLDER_TEMPLATE_PRINTS = {
        "ccs0004": ("a", ("<DtIniVinc>{{ holder_start(a) }}</DtIniVinc>", "<DtFimVinc>{{ holder_end(a) }}</DtFimVinc>")),
        "ccs0002": ("c", ("<DtIni>{{ holder_start(c) }}</DtIni>", "<DtFim>{{ holder_end(c) }}</DtFim>",
                          "<DtIniVinc>{{ holder_start(c) }}</DtIniVinc>", "<DtFimVinc>{{ holder_end(c) }}</DtFimVinc>")),
        "accs005": ("c", ("<DtIni>{{ holder_start(c) }}</DtIni>", "<DtFim>{{ holder_end(c) }}</DtFim>",
                          "<DtIniVinc>{{ holder_start(c) }}</DtIniVinc>", "<DtFimVinc>{{ holder_end(c) }}</DtFimVinc>")),
    }

    # O fim do vínculo do titular: o próprio (`titularFim`) ou o encerramento da conta, o que vier primeiro.
    HOLDER_END_BODY = (
        '{{%- if {v}.titularFim and {v}.encerramento and {v}.encerramento|cut:"-"|integer < '
        '{v}.titularFim|cut:"-"|integer %}}{{{{ {v}.encerramento }}}}{{% elif {v}.titularFim %}}{{{{ {v}.titularFim }}}}'
        '{{% elif {v}.encerramento %}}{{{{ {v}.encerramento }}}}{{% endif -%}}')

    # A recusa de dado do vínculo do titular que sai no arquivo: sem início (só o CCS0004 o imprime vazio) ou com o
    # início depois do fim, com data própria no vínculo (`titularInicio` ou `titularFim`). Só a base externa tem essas
    # datas: o Midaz não alcança nenhuma das duas recusas.
    _HOLDER_INVERTED = ('{% fail "holder link starts after its end or after the account closing" %}{% endif')
    HOLDER_GUARDS = {
        "ccs0004": (
            '{%- if holder_link(a, from, ref)|length != 0 and under_injunction(hd)|length == 0 and '
            'holder_start(a)|length == 0 %}{% fail "holder link without a start date" %}{% endif -%}',
            '{%- if (a.titularInicio or a.titularFim) and holder_link(a, from, ref)|length != 0 and '
            'under_injunction(hd)|length == 0 and holder_end(a)|length != 0 and '
            'holder_start(a)|cut:"-"|integer > holder_end(a)|cut:"-"|integer %}'
            + _HOLDER_INVERTED + ' -%}'),
        "ccs0002": (
            '{%- if (c.titularInicio or c.titularFim) and holder_in_period(c, from, ref)|length != 0 and '
            'under_injunction(cd)|length == 0 and under_injunction(hd)|length == 0 and holder_end(c)|length != 0 and '
            'holder_start(c)|cut:"-"|integer > holder_end(c)|cut:"-"|integer %}' + _HOLDER_INVERTED + ' %}',),
    }
    HOLDER_GUARDS["accs005"] = HOLDER_GUARDS["ccs0002"]

    def _holder_template_findings(self, doc: str, template: str) -> list[str]:
        """O titular imprime o início e o fim do próprio vínculo, e o corte do período usa os mesmos."""
        var, prints = self.HOLDER_TEMPLATE_PRINTS[doc]
        found = []
        for line in prints:
            if template.count(line) != 1:
                found.append(f"o template não imprime {line} (uma vez)")
        if re.search(r"<DtIni(Vinc)?>\{\{ start_day\(", template):
            found.append("o titular imprime o início da conta (start_day) em vez do início do vínculo")
        if re.search(rf"<DtFim(Vinc)?>\{{{{ {var}\.encerramento", template):
            found.append("o titular imprime o encerramento da conta em vez do fim do vínculo")

        def macro(name: str) -> tuple[str, str]:
            """O parâmetro da conta e o corpo da macro; a conta se chama `a` num e `c` noutro."""
            body = re.search(rf"\{{%- macro {name}\((\w+)[^)]*\) -%\}}(.*?)\{{%- endmacro -%\}}", template, re.S)
            return (body.group(1), body.group(2)) if body else ("", "")

        (start_var, start), (end_var, end) = macro("holder_start"), macro("holder_end")
        if "titularInicio" not in start or f"start_day({start_var})" not in start:
            found.append("holder_start não lê titularInicio com a abertura da conta como fallback")
        if " ".join(end.split()) != self.HOLDER_END_BODY.format(v=end_var):
            found.append("holder_end não limita o fim do vínculo ao encerramento da conta (o que vier primeiro)")
        for guard in self.HOLDER_GUARDS[doc]:
            if template.count(guard) != 1:
                found.append(f"o template não recusa o vínculo do titular sem início ou invertido: falta {guard[:60]}... (uma vez)")
        cut = macro("holder_link" if doc == "ccs0004" else "holder_in_period")[1]
        needles = ("if c.titularInicio %}", "holder_end") if doc == "ccs0004" else ("holder_start", "holder_end")
        for needle in needles:
            if needle not in cut:
                found.append(f"o corte do período do titular não usa {needle}")
        # o corte pelo fim é o do vínculo, limitado ao encerramento (holder_end): nos dois ramos do CCS0004 (com e
        # sem início próprio) e na única condição dos gêmeos
        branches = 2 if doc == "ccs0004" else 1
        if cut.count("holder_end(c)|length == 0 or holder_end(c)|cut:\"-\"|integer >= from") != branches:
            found.append("o corte do período do titular não usa o fim do vínculo (holder_end) como esperado")
        if "c.encerramento" in cut:
            found.append("o corte do período do titular lê o encerramento da conta em vez de holder_end")
        # sem `titularInicio` o corte usa o dia de início da conta (a abertura, ou a criação sem abertura): o mesmo que o
        # `DtIniVinc` imprime. Sem data nenhuma o vínculo conta como do período, e a recusa de dado o barra.
        if doc == "ccs0004" and ('start_day(c)|length == 0 or start_day(c)|cut:"-"|integer <= ref' not in cut or "c.abertura" in cut):
            found.append("o corte do período do titular sem titularInicio não usa o dia de início da conta (start_day)")
        if doc != "ccs0004" and not re.search(r"\{%- comment %\}DR-22 regra 1: [^\n]*\{% endcomment -%\}\n\{%- macro holder_in_period\(", template):
            found.append("o comentário de holder_in_period perdeu a marca 'DR-22 regra 1' da regra do corte do período")
        return found

    def test_the_holder_templates_print_the_dates_of_the_own_link_and_cut_the_period_by_them(self) -> None:
        for doc in self.EXTERNAL_DOCS:
            with self.subTest(doc=doc):
                template = (self.REPO / self.FAMILY / doc / "template.tpl").read_text(encoding="utf-8")
                self.assertEqual([], self._holder_template_findings(doc, template))

    def test_the_holder_templates_are_caught_when_the_holder_goes_back_to_the_dates_of_the_account(self) -> None:
        for doc in self.EXTERNAL_DOCS:
            template = (self.REPO / self.FAMILY / doc / "template.tpl").read_text(encoding="utf-8")
            var, prints = self.HOLDER_TEMPLATE_PRINTS[doc]
            mutants = {}
            for line in prints:
                back = (line.replace("holder_start", "start_day") if "Ini" in line
                        else line.replace(f"holder_end({var})", f"{var}.encerramento"))
                mutants[f"{line} volta à conta"] = template.replace(line, back)
            cap = self.HOLDER_END_BODY.format(v="c")
            self.assertEqual(1, template.count(cap.split("{% elif c.titularFim %}")[0]))
            mutants["holder_end sem titularFim"] = template.replace("c.titularFim", "false")
            mutants["holder_end sem o limite do encerramento"] = template.replace(
                cap.split("{% elif c.titularFim %}")[0] + "{% elif c.titularFim %}", "{%- if c.titularFim %}")
            mutants["holder_end com o limite invertido"] = template.replace(
                'c.encerramento|cut:"-"|integer < c.titularFim', 'c.encerramento|cut:"-"|integer > c.titularFim')
            mutants["holder_end com a prioridade trocada"] = template.replace(
                "{{ c.encerramento }}{% elif c.titularFim %}{{ c.titularFim }}",
                "{{ c.titularFim }}{% elif c.titularFim %}{{ c.encerramento }}")
            mutants["holder_start sem titularInicio"] = template.replace(
                f"{{%- if {var}.titularInicio %}}{{{{ {var}.titularInicio }}}}{{% else %}}", "{% if true %}")
            for number, guard in enumerate(self.HOLDER_GUARDS[doc], 1):
                self.assertEqual(1, template.count(guard))
                mutants[f"sem a recusa do vínculo do titular ({number})"] = template.replace(guard, "")
            # a recusa do vínculo invertido vale também com só o fim próprio (`titularFim`), e compara o início que o
            # arquivo imprime (holder_start): voltar a exigir `titularInicio` deixa passar o fim antes da abertura da conta
            inverted = self.HOLDER_GUARDS[doc][-1]
            mutants["recusa do invertido só com titularInicio"] = template.replace(
                inverted, inverted.replace(f"({var}.titularInicio or {var}.titularFim)", f"{var}.titularInicio"))
            mutants["recusa do invertido sem o início que o arquivo imprime"] = template.replace(
                inverted, inverted.replace(f"holder_start({var})|cut", f"{var}.titularInicio|cut"))
            if doc != "ccs0004":
                clause = 'holder_end(c)|cut:"-"|integer >= from'
                self.assertEqual(1, template.count(clause))
                mutants["corte pelo encerramento da conta em vez do fim do vínculo"] = template.replace(
                    clause, 'c.encerramento|cut:"-"|integer >= from')
            if doc == "ccs0004":
                mutants["corte sem titularInicio"] = template.replace("{%- if c.titularInicio %}\n", "{%- if false %}\n")
                mutants["corte do titular sem abertura de volta a só a abertura"] = template.replace(
                    'start_day(c)|length == 0 or start_day(c)|cut:"-"|integer <= ref',
                    'not c.abertura or c.aberturaDia|date:"20060102"|integer <= ref')
                mutants["corte sem titularInicio pelo encerramento da conta"] = template.replace(
                    '(holder_end(c)|length == 0 or holder_end(c)|cut:"-"|integer >= from) %}s{% endif -%}\n{%- endmacro -%}\n'
                    '{%- comment %}Vínculo do titular que o br-ccs conta',
                    '(not c.encerramento or c.encerramento|cut:"-"|integer >= from) %}s{% endif -%}\n{%- endmacro -%}\n'
                    '{%- comment %}Vínculo do titular que o br-ccs conta')
            else:
                mutants["comentário sem a marca da regra do período"] = template.replace(
                    "{%- comment %}DR-22 regra 1: um vínculo", "{%- comment %}Um vínculo")
                mutants["corte pela conta"] = template.replace("holder_start(c)|length != 0 and holder_start(c)",
                                                               "start_day(c)|length != 0 and start_day(c)")
            for label, mutated in mutants.items():
                with self.subTest(doc=doc, label=label):
                    self.assertNotEqual(template, mutated)
                    self.assertNotEqual([], self._holder_template_findings(doc, mutated))

    # A frase dos manuais do CCS0002 e do ACCS005 sobre o corte do período; o `sem fonte` solto o bullet já tinha.
    PERIOD_CUT_SENTENCE = "Como o período do pedido corta os relacionamentos já encerrados nesta resposta é **sem fonte**"

    def _holder_period_manual_findings(self, doc: str, manual: str) -> list[str]:
        """O manual diz o período do titular, o que ficou de limite e, no CCS0004, a âncora oficial."""
        found = []
        flat = " ".join(manual.split())
        der = " ".join(self._section(manual, "### `vinculo`").split())
        for needle in ("`DtFimVinc`", "no encerramento da conta"):
            if needle not in der:
                found.append(f"o DER de `vinculo` não diz {needle} do titular")
        gaps = " ".join(self._section(manual, "### O que o modelo não cobre hoje").split())
        if "`titularInicio`" not in gaps or "O contrato não tem `titularInicio`" in gaps:
            found.append("'O que o modelo não cobre hoje' ainda diz que o contrato não tem o início do titular")
        limits = self._section(manual, "### O que o mapeamento não faz")
        bullet = re.search(r"^- \*\*Conta sem titular vigente.*?(?=^- |\Z)", limits, re.S | re.M)
        text = " ".join(bullet.group(0).split()) if bullet else ""
        for needle in ("do próprio vínculo", "`data_fim`", "Dois ou mais titulares encerrados", "recusam a geração",
                       "repetem a chave de `contas`", "uma linha por vínculo"):
            if needle not in text:
                found.append(f"o limite 'Conta sem titular vigente' não diz '{needle}'")
        if "não o `data_fim` do vínculo" in text:
            found.append("o limite ainda diz que o período do titular segue o da conta")
        if doc == "ccs0004":
            for needle in ("todos os relacionamentos ativos ou encerrados no período pesquisado devem ser informados",
                           "Vol_III_v513.txt:6042-6043", "`Vol_III_v513.txt:6065-6066`"):
                if needle not in flat:
                    found.append(f"o manual do CCS0004 não cita '{needle}'")
        else:
            if self.PERIOD_CUT_SENTENCE not in text:
                found.append("o limite 'Conta sem titular vigente' não diz que o corte do período nesta resposta é sem fonte")
            pessoa = " ".join(self._section(manual, "### O que o mapeamento não faz").split())
            if "Esta é a leitura da pessoa **consultada**" not in pessoa:
                found.append("o limite do vínculo de titular encerrado não separa a pessoa consultada do titular da conta")
        return found

    def test_the_manuals_state_the_own_period_of_the_holder_and_the_limit_left(self) -> None:
        for doc in self.EXTERNAL_DOCS:
            with self.subTest(doc=doc):
                self.assertEqual([], self._holder_period_manual_findings(doc, self._manual(doc)))

    def test_the_manuals_are_caught_when_the_own_period_of_the_holder_is_dropped(self) -> None:
        for doc in self.EXTERNAL_DOCS:
            manual = self._manual(doc)
            def swap(old: str, new: str) -> str:
                """Troca o texto mesmo quando o manual o quebra em linhas."""
                return re.sub(r"\s+".join(re.escape(word) for word in old.split()), new, manual)

            drops = {
                "o limite dos dois titulares encerrados": swap("repetem a chave de `contas`", "repetem a chave"),
                "o período do próprio vínculo": swap("do próprio vínculo", "da conta"),
                "o fim da conta no DER": swap("no encerramento da conta", "numa data"),
                "a troca de titular": swap("O titular carrega o início e o fim do próprio vínculo (`titularInicio`",
                                           "O contrato não tem `titularInicio`"),
            }
            if doc == "ccs0004":
                drops["a âncora oficial"] = swap("Vol_III_v513.txt:6042-6043", "Vol_III")
            else:
                drops["a leitura da pessoa consultada"] = swap(
                    "Esta é a leitura da pessoa **consultada**", "Esta é a leitura")
                drops["o corte do período sem fonte"] = swap(self.PERIOD_CUT_SENTENCE, "Como o período do pedido corta "
                                                             "os relacionamentos já encerrados nesta resposta é conhecido")
            for label, mutated in drops.items():
                with self.subTest(doc=doc, label=label):
                    self.assertNotEqual(manual, mutated)
                    self.assertNotEqual([], self._holder_period_manual_findings(doc, mutated))

    def _holder_combinations_findings(self, doc: str, manual: str, contract: dict) -> list[str]:
        """O manual diz o que cada combinação de `titularInicio` e `titularFim` faz, e o limite do titular anterior."""
        found = []
        heading = "### Datas e agência" if doc == "ccs0004" else "### O vínculo do titular no arquivo"
        text = " ".join(self._section(manual, heading).split())
        for needle in ("| nenhum (o Midaz) |", "| só `titularInicio` |", "| só `titularFim` |", "| os dois |",
                       "o `titularFim`, ou o encerramento da conta se ele vier antes", "o que vier primeiro",
                       "e **sem fonte** (o catálogo não diz o que o encerramento da conta faz com o vínculo da pessoa)",
                       "sem o limite do encerramento" if doc == "ccs0004" else "não leva o limite do encerramento",
                       "`holder link starts after its end or after the account closing`", "`inicio-do-titular-sem-abertura`",
                       *(("`holder link without a start date`",) if doc == "ccs0004" else ())):
            if needle not in text:
                found.append(f"'{heading}' não diz '{needle}'")
        limits = self._section(manual, "### O que o mapeamento não faz")
        bullet = re.search(r"^- \*\*Não informa o titular anterior.*?(?=^- |\Z)", limits, re.S | re.M)
        limit = " ".join(bullet.group(0).split()) if bullet else ""
        for needle in ("`titular-anterior-nao-informado`", "uma linha por vínculo", "`PRIMARY_HOLDER`", "Midaz"):
            if needle not in limit:
                found.append(f"o limite do titular anterior não diz '{needle}'")
        if "Vol_III_v513.txt:6042-6043" not in limit or (doc != "ccs0004" and "sem fonte" not in limit):
            found.append("o limite do titular anterior não cita a âncora oficial (CCS0004) nem diz 'sem fonte' (CCS0002 e ACCS005)")
        gaps = {gap["id"]: " ".join(gap["description"].split()) for gap in contract.get("knownGaps") or []}
        gap = gaps.get("titular-anterior-nao-informado", "")
        if not gap or "uma linha de `contas` por instrumento" not in gap:
            found.append("o contrato não registra o limite do titular anterior em knownGaps")
        if doc == "ccs0004":
            if "`ext_titular_anterior`" not in gap:
                found.append("o limite do titular anterior não diz a leitura do titular anterior (`ext_titular_anterior`)")
        elif "`ext_vinculo_titular`" not in gap or "ex-titular" not in gap or "`ext_vinculo_titular_encerrado`" not in gap:
            found.append("o limite do titular anterior não cobre a pessoa consultada que é ex-titular de vínculo encerrado")
        for needle in ("RECUSA a geração", "Vol_III_v513.txt:6042-6043", "resolucao-bcb-179-2022-ccs.txt:37",
                       "pré-requisito para adotar a base externa", "`emptyReason`"):
            if needle not in gap:
                found.append(f"o limite do titular anterior, no contrato, não diz '{needle}'")
        for needle in ("**detecta o caso e recusa a geração**", "resolucao-bcb-179-2022-ccs.txt:37",
                       "pré-requisito para adotar a base externa") if doc == "ccs0004" else (
                "**o template recusa a geração**", "resolucao-bcb-179-2022-ccs.txt:37", "pré-requisito para adotar a base externa"):
            if needle not in " ".join(limits.split()):
                found.append(f"o manual, em 'O que o mapeamento não faz', não diz '{needle}'")
        for gap_id in ("parte-sem-limite-do-encerramento", "inicio-do-titular-sem-abertura"):
            if not gaps.get(gap_id):
                found.append(f"o contrato não registra '{gap_id}' em knownGaps")
        party = re.search(r"^- \*\*Não limita o vínculo de uma parte ao encerramento da conta.*?(?=^- |\Z)", limits, re.S | re.M)
        party_text = " ".join(party.group(0).split()) if party else ""
        for needle in ("`parte-sem-limite-do-encerramento`", "**sem fonte**"):
            if needle not in party_text:
                found.append(f"o limite da parte sem o limite do encerramento não diz '{needle}'")
        if doc != "ccs0004":
            for needle in ("o Grupo Vinculado deve conter apenas o titular", "Vol_III_v513.txt:5921-5922", "sem o Grupo Vinculado"):
                if needle not in party_text:
                    found.append(f"o limite da parte sem o limite do encerramento não diz '{needle}'")
            if "`titular-anterior-nao-informado`" not in " ".join(limits.split()) or "situação 02" not in " ".join(limits.split()):
                found.append("o manual não diz que o ex-titular consultado sai com a situação 02")
        if doc == "ccs0004":
            holder = " ".join(re.search(r"^- \*\*Conta sem titular vigente.*?(?=^- |\Z)", limits, re.S | re.M).group(0).split())
            if "**não há recusa**" not in holder or "só com as partes, sem o titular" not in holder:
                found.append("o limite da conta sem titular vigente promete uma recusa que o template só faz sem outra pessoa no período")
            if "11 de 11" in manual or "Os dois cenários de recusa" in manual:
                found.append("o manual repete a contagem dos cenários, que a tabela já não tem")
            if "os últimos seis" in manual or "nos cenários acima" in manual:
                found.append("o manual aponta os cenários da base externa por posição, e a tabela mistura os do Midaz")
            for needle in ("começam por \"Base externa\"", "nenhuma outra pessoa no período"):
                if needle not in " ".join(manual.split()):
                    found.append(f"o manual não diz '{needle}'")
        return found

    def test_the_manuals_state_the_four_date_combinations_and_the_limit_of_the_previous_holder(self) -> None:
        for doc in self.EXTERNAL_DOCS:
            with self.subTest(doc=doc):
                self.assertEqual([], self._holder_combinations_findings(doc, self._manual(doc), self._contract_of(doc)))

    def test_the_manuals_are_caught_when_a_date_combination_or_the_previous_holder_limit_is_dropped(self) -> None:
        for doc in self.EXTERNAL_DOCS:
            manual = self._manual(doc)
            contract = self._contract_of(doc)

            def swap(old: str, new: str) -> str:
                """Troca o texto mesmo quando o manual o quebra em linhas."""
                return re.sub(r"\s+".join(re.escape(word) for word in old.split()), lambda _: new, manual)

            drops = {
                "a linha de só o fim": swap("| só `titularFim` |", "| outra |"),
                "o que vier primeiro": swap("o que vier primeiro", "o que o cliente quiser"),
                "o fim depois do encerramento sem fonte": swap("e **sem fonte** (o catálogo não diz o que o encerramento da conta faz com o vínculo da pessoa)",
                                                       "e certo"),
                "o limite do titular anterior": manual.replace("- **Não informa o titular anterior", "- **Outro limite"),
                "o registro do limite": swap("`titular-anterior-nao-informado`", "`outro-limite`"),
                "a recusa do vínculo invertido": swap("`holder link starts after its end or after the account closing`",
                                                      "`recusa`"),
                "o limite da parte": manual.replace("- **Não limita o vínculo de uma parte ao encerramento da conta.**",
                                                    "- **Outro limite.**"),
            }
            if doc == "ccs0004":
                drops["a recusa prometida"] = swap("**não há recusa**", "a geração recusa")
                drops["a contagem dos cenários"] = swap("conferindo o XML contra o `CCS0004.xsd` v5.13:", "conferindo o XML contra o `CCS0004.xsd` v5.13 (11 de 11 válidos):")
                drops["a posição dos cenários"] = swap("(as linhas da tabela abaixo que começam por", "(os últimos seis, que começam por")
                drops["a âncora do limite"] = swap("(`Vol_III_v513.txt:6042-6043`). A base externa lê só", "(`Vol_III`). A base externa lê só")
            for label, mutated in drops.items():
                with self.subTest(doc=doc, label=label):
                    self.assertNotEqual(manual, mutated)
                    self.assertNotEqual([], self._holder_combinations_findings(doc, mutated, contract))
            for gap_id in ("titular-anterior-nao-informado", "parte-sem-limite-do-encerramento", "inicio-do-titular-sem-abertura"):
                gaps = [gap for gap in contract["knownGaps"] if gap["id"] != gap_id]
                with self.subTest(doc=doc, label=f"o contrato sem {gap_id}"):
                    self.assertNotEqual([], self._holder_combinations_findings(doc, manual, {**contract, "knownGaps": gaps}))
            seen, unseen = ("`ext_titular_anterior`", "`outra_leitura`") if doc == "ccs0004" else ("ex-titular", "antigo titular")
            narrow = [{**gap, "description": gap["description"].replace(seen, unseen)}
                      if gap["id"] == "titular-anterior-nao-informado" else gap for gap in contract["knownGaps"]]
            with self.subTest(doc=doc, label="o limite do titular anterior sem a leitura que o detecta"):
                self.assertNotEqual([], self._holder_combinations_findings(doc, manual, {**contract, "knownGaps": narrow}))
            for label, needle in (("a recusa", "RECUSA a geração"), ("a âncora da Resolução", "resolucao-bcb-179-2022-ccs.txt:37"),
                                  ("o pré-requisito", "pré-requisito para adotar a base externa")):
                dropped = [{**gap, "description": gap["description"].replace(needle, "-")}
                           if gap["id"] == "titular-anterior-nao-informado" else gap for gap in contract["knownGaps"]]
                with self.subTest(doc=doc, label=f"o contrato sem {label}"):
                    self.assertNotEqual([], self._holder_combinations_findings(doc, manual, {**contract, "knownGaps": dropped}))
            for label, old_text, new_text in (
                    ("a recusa no manual", "**detecta o caso e recusa a geração**" if doc == "ccs0004" else "**o template recusa a geração**", "a geração"),
                    ("a Resolução no manual", "resolucao-bcb-179-2022-ccs.txt:37", "resolucao"),
                    ("o pré-requisito no manual", "pré-requisito para adotar a base externa", "melhoria")):
                with self.subTest(doc=doc, label=label):
                    mutated = re.sub(r"\s+".join(re.escape(w) for w in old_text.split()), lambda _: new_text, manual)
                    self.assertNotEqual(manual, mutated)
                    self.assertNotEqual([], self._holder_combinations_findings(doc, mutated, contract))

    def test_the_ccs_templates_stay_utf8_without_bom_and_with_no_carriage_return(self) -> None:
        """Os três templates da família não têm `\\r` nem BOM: editar em modo texto os alteraria sem erro."""
        for doc in self.EXTERNAL_DOCS:
            data = (self.REPO / self.FAMILY / doc / "template.tpl").read_bytes()
            with self.subTest(doc=doc):
                self.assertEqual(0, data.count(b"\r"))
                self.assertFalse(data.startswith(b"\xef\xbb\xbf"))
                data.decode("utf-8")

    # O papel da parte em TpVinc: PRIMARY_HOLDER numa parte é o cotitular (2, Co-Titular no Dicionário de Domínios);
    # o titular do instrumento não passa por aqui, porque sai com 1 pelo próprio documento (`titularDocumento`).
    TP_VINC_BODY = ('{%- if p.papel == "PRIMARY_HOLDER" %}2{% elif p.papel == "RESPONSIBLE_PARTY" or '
                    'p.papel == "LEGAL_REPRESENTATIVE" %}3{% endif -%}')
    # O que o template imprime com o código 1 (o titular), uma vez cada.
    HOLDER_ONE_PRINTS = {
        "ccs0004": ("<TpVincBDV>1</TpVincBDV>",),
        "ccs0002": ("<TpVincBDV>1</TpVincBDV>", "<TpVinc>1</TpVinc>"),
        "accs005": ("<TpVincBDV>1</TpVincBDV>", "<TpVinc>1</TpVinc>"),
    }
    # A condição que tira o titular da lista de partes impressas: sem ela o titular sairia também como cotitular.
    PARTY_PRINT_GUARD = {
        "ccs0004": '{%- if other_person(a, pd, hd, from, ref)|length != 0 and party_link(p, from, ref)|length != 0 and under_injunction(pd)|length == 0 %}',
        "ccs0002": '{%- if p.fonte == c.fonte and p.instrumentoId == c.instrumentoId and pd != hd and party_in_period(p, from, ref)|length != 0 %}',
        "accs005": '{%- if p.fonte == c.fonte and p.instrumentoId == c.instrumentoId and pd != hd and party_in_period(p, from, ref)|length != 0 %}',
    }

    def _tp_vinc_findings(self, doc: str, template: str) -> list[str]:
        """O papel PRIMARY_HOLDER de uma parte sai com TpVinc 2; o titular, com 1, e fora da lista de partes."""
        found = []
        body = re.search(r"\{%- macro tp_vinc\(p\) -%\}\n(.*?)\n\{%- endmacro -%\}", template, re.S)
        if body is None or body.group(1) != self.TP_VINC_BODY:
            found.append("tp_vinc não traduz PRIMARY_HOLDER em 2 (cotitular) e os outros dois papéis em 3")
        for line in self.HOLDER_ONE_PRINTS[doc]:
            if template.count(line) != 1:
                found.append(f"o titular não sai com o código 1 fixo: falta {line} (uma vez)")
        if template.count(self.PARTY_PRINT_GUARD[doc]) != 1:
            found.append("a lista de partes impressas não tira o titular (pd != hd): ele sairia também como cotitular")
        if doc == "ccs0004" and ('{%- if pd != hd or (a.fonte == "base-externa" and holder_link(a, from, ref)|length == 0) %}s{% endif -%}'
                                 not in template):
            found.append("other_person não tira o titular da lista de partes, nem o devolve quando o vínculo de titular está fora do período")
        return found

    def test_the_templates_send_the_co_holder_as_tp_vinc_2_and_the_holder_as_1(self) -> None:
        for doc in self.EXTERNAL_DOCS:
            with self.subTest(doc=doc):
                template = (self.REPO / self.FAMILY / doc / "template.tpl").read_text(encoding="utf-8")
                self.assertEqual([], self._tp_vinc_findings(doc, template))

    def test_the_templates_are_caught_when_the_co_holder_goes_back_to_1_or_the_holder_leaves_1(self) -> None:
        for doc in self.EXTERNAL_DOCS:
            template = (self.REPO / self.FAMILY / doc / "template.tpl").read_text(encoding="utf-8")
            mutants = {
                "o cotitular volta a 1": template.replace(
                    '{%- if p.papel == "PRIMARY_HOLDER" %}2{%', '{%- if p.papel == "PRIMARY_HOLDER" %}1{%'),
                "o cotitular sai com 3": template.replace(
                    '{%- if p.papel == "PRIMARY_HOLDER" %}2{%', '{%- if p.papel == "PRIMARY_HOLDER" %}3{%'),
                "o representante sai com 2": template.replace(
                    'p.papel == "LEGAL_REPRESENTATIVE" %}3{%', 'p.papel == "LEGAL_REPRESENTATIVE" %}2{%'),
                "o titular do BDV sai com 2": template.replace("<TpVincBDV>1</TpVincBDV>", "<TpVincBDV>2</TpVincBDV>"),
                "o titular vinculado sai com 2": template.replace("<TpVinc>1</TpVinc>", "<TpVinc>2</TpVinc>"),
                "o titular volta à lista de partes": template.replace(
                    self.PARTY_PRINT_GUARD[doc], self.PARTY_PRINT_GUARD[doc].replace("pd != hd and ", "").replace(
                        "other_person(a, pd, hd, from, ref)|length != 0 and ", "")),

            }
            if doc == "ccs0004":
                mutants["o titular sai da lista só pelo documento, sem o vínculo da parte no período"] = template.replace(
                    'pd != hd or (a.fonte == "base-externa" and holder_link(a, from, ref)|length == 0)', "pd != hd")
            for label, mutated in mutants.items():
                if doc == "ccs0004" and label == "o titular vinculado sai com 2":
                    continue  # o CCS0004 não tem o grupo vinculado: só o TpVincBDV
                with self.subTest(doc=doc, label=label):
                    self.assertNotEqual(template, mutated)
                    self.assertNotEqual([], self._tp_vinc_findings(doc, mutated))

    # A âncora oficial do código: o Dicionário de Domínios do BCB, e os três valores lidos nele.
    TPVINC_ANCHOR = ("`Dom20260508.xls`", "`Dicionário_de_Domínios`", "9361-9363", "`TpVinc`", "Titular",
                     "Co-Titular", "Outros (procurador, responsável ou representante)")

    def _cotitular_manual_findings(self, doc: str, manual: str) -> list[str]:
        """O manual diz a diferença aprovada para o arquivo de hoje, com a âncora, e o que a base externa não faz."""
        found = []
        today = {"ccs0004": "ccs0004.tpl", "ccs0002": "ccs0002.tpl", "accs005": "accs005.tpl"}[doc]
        diffs = " ".join(self._section(manual, f"## Diferenças para o `{today}` do br-ccs de hoje").split())
        if not diffs:
            found.append(f"o manual não tem a seção 'Diferenças para o `{today}` do br-ccs de hoje'")
        for needle in ("**Diferença aprovada: o cotitular sai com o código 2.**", "**Hoje**", "**Neste documento**",
                       "**Âncora oficial**", "`PRIMARY_HOLDER`", "o titular do instrumento", *self.TPVINC_ANCHOR):
            if needle not in diffs:
                found.append(f"a diferença do cotitular não traz {needle}")
        limits = " ".join(self._section(manual, "### O que o mapeamento não faz").split())
        bullet = re.search(r"- \*\*O cotitular não chega pela base externa\.\*\*.*?(?= - \*\*|\Z)", limits)
        text = bullet.group(0) if bullet else ""
        for needle in ("`ext_partes`", "`PRIMARY_HOLDER`", "papel de parte sem mapa", "Midaz"):
            if needle not in text:
                found.append(f"o limite 'O cotitular não chega pela base externa' não diz {needle}")
        role = re.search(r"- \*\*Não traduz o papel do vínculo\.\*\*.*?(?= - \*\*|\Z)", limits)
        if role is None or "cotitular" not in role.group(0):
            found.append("o limite 'Não traduz o papel do vínculo' não diz que o PRIMARY_HOLDER de uma parte sai como cotitular")
        return found

    def _cotitular_contract_findings(self, doc: str, contract: dict) -> list[str]:
        """O contrato descreve o papel com o código novo e não deixa o titular anterior sair como titular."""
        found = []
        parts = next(d for d in contract["datasets"] if d["name"] == "partes")
        role = " ".join(next(f for f in parts["fields"] if f["name"] == "papel")["description"].split())
        code = "TpVincBDV" if doc == "ccs0004" else "TpVinc"
        if f"PRIMARY_HOLDER é cotitular ({code} 2)" not in role or f"({code} 1)" in role:
            found.append(f"a descrição de `papel` não diz que PRIMARY_HOLDER é cotitular ({code} 2)")
        gap = next(g for g in contract["knownGaps"] if g["id"] == "titular-anterior-nao-informado")
        if f"sai como cotitular ({code} 2)" not in " ".join(gap["description"].split()):
            found.append(f"o limite do titular anterior não diz que ele sai como cotitular ({code} 2)")
        return found

    def test_the_manuals_and_contracts_state_the_co_holder_code_and_its_official_anchor(self) -> None:
        for doc in self.EXTERNAL_DOCS:
            with self.subTest(doc=doc):
                self.assertEqual([], self._cotitular_manual_findings(doc, self._manual(doc)))
                self.assertEqual([], self._cotitular_contract_findings(doc, self._contract_of(doc)))

    def test_the_manuals_and_contracts_are_caught_when_the_co_holder_text_is_dropped(self) -> None:
        for doc in self.EXTERNAL_DOCS:
            manual, contract = self._manual(doc), self._contract_of(doc)

            def swap(old: str, new: str) -> str:
                return re.sub(r"\s+".join(re.escape(word) for word in old.split()), lambda _: new, manual)

            drops = {
                "o título da diferença aprovada": swap("**Diferença aprovada: o cotitular sai com o código 2.**",
                                                        "**Outra diferença.**"),
                "a linha do dicionário": swap("9361-9363", "9361"),
                "o código do cotitular no dicionário": swap("Co-Titular", "Titular 2"),
                "o arquivo do dicionário": swap("`Dom20260508.xls`", "`dominios.xls`"),
                "o limite da base externa": swap("- **O cotitular não chega pela base externa.**", "- **Outro limite.**"),
                "a leitura das partes": swap("`ext_partes`", "`ext_x`"),
                "o papel sem tradução": swap("- **Não traduz o papel do vínculo.**", "- **Outro papel.**"),
            }
            for label, mutated in drops.items():
                with self.subTest(doc=doc, label=label):
                    self.assertNotEqual(manual, mutated)
                    self.assertNotEqual([], self._cotitular_manual_findings(doc, mutated))
            code = "TpVincBDV" if doc == "ccs0004" else "TpVinc"
            for gap in contract["knownGaps"]:
                if gap["id"] == "titular-anterior-nao-informado":
                    gap["description"] = gap["description"].replace("cotitular", "titular")
            with self.subTest(doc=doc, label="o contrato sem o código do cotitular"):
                self.assertNotEqual([], self._cotitular_contract_findings(doc, contract))
            contract = self._contract_of(doc)
            parts = next(d for d in contract["datasets"] if d["name"] == "partes")
            next(f for f in parts["fields"] if f["name"] == "papel")["description"] = (
                f"PRIMARY_HOLDER é cotitular ({code} 1)")
            with self.subTest(doc=doc, label="o contrato com o cotitular em 1"):
                self.assertNotEqual([], self._cotitular_contract_findings(doc, contract))

    def _manual(self, doc: str) -> str:
        return (self.REPO / self.FAMILY / doc / "manual.md").read_text(encoding="utf-8")

    @staticmethod
    def _section(manual: str, heading: str) -> str:
        """O texto de um título até o próximo do mesmo nível ou de nível acima; vazio se o título não existe."""
        level = len(heading) - len(heading.lstrip("#"))
        found = re.search(rf"^{re.escape(heading)}\n(.*?)(?=^#{{1,{level}}} |\Z)", manual, re.S | re.M)
        return found.group(1) if found else ""

    def _holder_manual_findings(self, manual: str) -> list[str]:
        """O manual diz a regra de dados do titular, o que a leitura faz sem titular vigente e o limite."""
        found = []
        der = self._section(manual, "### `vinculo`")
        if "fica aberto até a troca do titular" not in der:
            found.append("o DER de `vinculo` não diz que o vínculo do titular fica aberto até a troca do titular")
        reads = self._section(manual, "### O que ele lê")
        if self.LAST_HOLDER not in reads or "sem titular vigente" not in reads:
            found.append(f"'O que ele lê' não diz que {self.LAST_HOLDER} lê a conta sem titular vigente")
        limits = self._section(manual, "### O que o mapeamento não faz")
        bullet = re.search(r"^- \*\*Conta sem titular vigente.*?(?=^- |\Z)", limits, re.S | re.M)
        if bullet is None:
            found.append("'O que o mapeamento não faz' não tem o limite 'Conta sem titular vigente'")
        elif "sem fonte" not in bullet.group(0):
            found.append("o limite da conta sem titular vigente afirma o que a situação da conta significa sem a fonte "
                         "oficial: diga 'sem fonte' ou cite o trecho")
        return found

    def test_the_external_base_manuals_state_the_holder_rule_and_the_account_with_no_current_holder(self) -> None:
        for doc in self.EXTERNAL_DOCS:
            with self.subTest(doc=doc):
                self.assertEqual([], self._holder_manual_findings(self._manual(doc)))

    def test_the_external_base_manuals_are_caught_when_the_holder_rule_is_dropped(self) -> None:
        for doc in self.EXTERNAL_DOCS:
            manual = self._manual(doc)
            drops = {
                "a regra do vínculo do titular": manual.replace("fica aberto até a troca do titular", "fica como o cliente quiser"),
                "a leitura do último titular": manual.replace(self.LAST_HOLDER, "ext_outra"),
                "o limite da conta sem titular vigente": manual.replace("- **Conta sem titular vigente", "- **Outro limite"),
            }
            for label, mutated in drops.items():
                with self.subTest(doc=doc, label=label):
                    self.assertNotEqual(manual, mutated)
                    self.assertNotEqual([], self._holder_manual_findings(mutated))

    def _root_limit_findings(self, manual: str) -> list[str]:
        """O manual diz que a consulta por pessoa só traz as contas da raiz do participante.

        O CCS0004 corta pela raiz do participante nomeado (`cnpj_base_part`); o CCS0002 e o ACCS005 cortam pela
        do participante da instituição (`issuer_cnpj_base`), o mesmo termo do mapeamento: "emissor do pedido"
        se leria como o remetente do pedido. Numa base de várias raízes a pessoa com conta em outra raiz sai
        sem ela, e nada no arquivo avisa. O limite diz isso e não afirma o que o BACEN pede.
        """
        limits = self._section(manual, "### O que o mapeamento não faz")
        bullet = re.search(r"^- \*\*Só as contas da raiz do participante.*?(?=^- |\Z)", limits, re.S | re.M)
        if bullet is None:
            return ["'O que o mapeamento não faz' não tem o limite 'Só as contas da raiz do participante'"]
        text = bullet.group(0)
        found = [f"o limite da raiz do participante não cita {needle}" for needle in
                 ("issuer_cnpj_base", "cnpj_base_part", "outra raiz", "nada avisa") if needle not in text]
        if "emissor do pedido" in manual:
            found.append("o manual chama a raiz do participante de 'emissor do pedido'")
        return found

    def test_the_person_manuals_say_that_only_the_accounts_of_the_participant_root_are_read(self) -> None:
        for doc in self.PERSON_DOCS:
            with self.subTest(doc=doc):
                self.assertEqual([], self._root_limit_findings(self._manual(doc)))

    def test_the_person_manuals_are_caught_when_the_participant_root_limit_is_dropped(self) -> None:
        for doc in self.PERSON_DOCS:
            manual = self._manual(doc)
            mutated = {
                "o limite some": manual.replace("- **Só as contas da raiz do participante", "- **Outro limite"),
                "o termo volta a ser o emissor do pedido": manual.replace(
                    "raiz do CNPJ do participante (`issuer_cnpj_base`)", "raiz do CNPJ do emissor do pedido (`issuer_cnpj_base`)"),
            }
            for label, text in mutated.items():
                with self.subTest(doc=doc, label=label):
                    self.assertNotEqual(manual, text)
                    self.assertNotEqual([], self._root_limit_findings(text))

    def _date_findings(self, manual: str) -> list[str]:
        """O DER fixa DATE nas quatro colunas de data, e a tabela 'Colunas que o mapeamento lê' diz o tipo.

        O motor entrega um `TIMESTAMP` como texto `AAAA-MM-DDThh:mm:ss`, sem zona, e o template compara os dias
        como texto: o `abertura` do contrato (padrão AAAA-MM-DD, com zona se houver hora) recusa a geração, e o
        `|integer` da data de encerramento vira 0. Só um `DATE` chega como o dia.
        """
        found = []
        reads = self._section(manual, "## Modelo de dados da Base externa padrão do CCS (DER)")
        for table, columns in self.EXTERNAL_DATE_COLUMNS.items():
            row = re.search(rf"^\| `{table}` \|(.*)$", reads, re.M)
            der = self._section(manual, f"### `{table}`")
            for column in columns:
                if row is None or f"`{column}` (`DATE`)" not in row.group(1):
                    found.append(f"'Colunas que o mapeamento lê' não diz que {table}.{column} é DATE")
                described = re.search(rf"^\| `{column}` \|(.*)$", der, re.M)
                if described is None or "`DATE`" not in described.group(1):
                    found.append(f"o DER de `{table}` não fixa {column} como DATE")
        if "TIMESTAMP" not in reads:
            found.append("o DER não diz o que um TIMESTAMP faz nessas colunas")
        return found

    def test_the_external_base_manuals_fix_the_type_of_the_dates_it_reads(self) -> None:
        for doc in self.EXTERNAL_DOCS:
            with self.subTest(doc=doc):
                self.assertEqual([], self._date_findings(self._manual(doc)))

    def test_the_external_base_manuals_are_caught_when_a_date_has_no_type(self) -> None:
        for doc in self.EXTERNAL_DOCS:
            manual = self._manual(doc)
            for table, columns in self.EXTERNAL_DATE_COLUMNS.items():
                for column in columns:
                    drops = {
                        "o tipo na tabela de colunas": manual.replace(f"`{column}` (`DATE`)", f"`{column}`"),
                        "o tipo no DER": re.sub(rf"^(\| `{column}` \|[^\n]*?)`DATE`", r"\1data", manual, flags=re.M),
                    }
                    for label, mutated in drops.items():
                        with self.subTest(doc=doc, column=column, label=label):
                            self.assertNotEqual(manual, mutated)
                            self.assertNotEqual([], self._date_findings(mutated))
        manual = self._manual("ccs0004")
        self.assertNotEqual([], self._date_findings(manual.replace("TIMESTAMP", "tipo de data")))

    # --- a seção de diferenças para o arquivo de hoje, com um identificador estável por diferença ---
    # O template de hoje do br-ccs, lido em `origin/develop@07a3e457` e calculado com
    # `git show origin/develop:reporter-templates/<doc>.tpl | sha256sum` (e `wc -l`): o sha256 inteiro e o
    # número de linhas. A seção de cada manual cita as duas coisas, e as linhas que ela cita têm de existir.
    TODAY_COMMIT = "07a3e457"
    TODAY_TEMPLATE = {
        "ccs0002": ("de3c9944164c191160f53cb5c8a350b5c867ee922d730e225d480d110ec3fde1", 217),
        "accs005": ("c914614716e408c5d35e6c8d67aa44eccc840be010bcfc41eb3ff0f2ce65ee47", 241),
        "ccs0004": ("3ddbf22bcce750aec483c32c381fa258579f00fb6c312a853d3822ee661f002a", 159),
        "accs001": ("7571373b29bb76930d670d0438867fe462b41a5483b251aa50a7d21b40913381", 566),
    }
    # Cada diferença leva `(id: `slug`)` na linha do título (`**Diferença ...**`) ou no começo do item da lista
    # (`- (id: `slug`) ...`); uma ferramenta cita a diferença por esse slug. O mesmo slug vale nos manuais dos
    # gêmeos (CCS0002 e ACCS005) quando a diferença é a mesma.
    DIFF_ID = re.compile(r"\(id: `([a-z0-9]+(?:-[a-z0-9]+)*)`\)")
    UNAPPROVED_HEADING = "### Diferenças ainda não aprovadas"
    TWIN_DIFFS = {
        "cotitular-codigo-2", "contas-candidatas-sem-filtro-de-periodo", "dados-dos-conjuntos-do-contrato",
        "vinculo-do-titular-base-externa", "titular-encerrado-recusado-base-externa", "dia-utc-dos-instantes",
        "ordem-das-contas-e-partes", "titular-sem-nome", "parte-sem-documento-ou-inicio", "documentos-normalizados",
    }
    # (as diferenças aprovadas ou de mecânica, as ainda não aprovadas). O produto aprovou em 2026-12-21 a negativa
    # (situação 02 e situação 01) e a quebra de linha final da negativa, e em 2026-12-22 a ordem das contas e das partes
    # pelos ids do instrumento e da parte e os documentos normalizados pelo contrato: nenhum documento da família tem
    # diferença sem aprovação.
    TODAY_DIFF_IDS = {
        "ccs0002": (TWIN_DIFFS | {"negativa-sem-relacionamento", "negativa-sob-liminar",
                                  "quebra-de-linha-final-da-negativa"},
                    set()),
        "accs005": (TWIN_DIFFS | {"numremessaarq-obrigatorio", "negativa-sem-relacionamento", "negativa-sob-liminar"},
                    set()),
        "ccs0004": (
            {"cotitular-codigo-2", "sitct-2-e-4-pelo-template", "agencia-escolhida-no-template",
             "dados-dos-conjuntos-do-contrato", "conta-consultada-e-agencia-do-alvo",
             "titular-encerrado-recusado-base-externa",
             "dia-utc-dos-instantes", "ordem-das-partes", "quebra-de-linha-final-da-negativa",
             "parte-sem-documento-ou-inicio", "documentos-normalizados"},
            set()),
        "accs001": (
            {"conta-sem-registro-de-titular", "documentos-normalizados", "chave-da-conta",
             "titular-na-chave-da-conta", "dia-utc-dos-instantes", "desempate-no-mesmo-segundo", "ordem-das-pessoas",
             "mecanica-sem-efeito-na-saida", "ordem-dos-periodos-por-id-do-instrumento",
             "contas-antes-das-partes-na-ordem-da-pessoa", "ordem-das-partes-no-instrumento"},
            set()),
    }

    def _today_diff_findings(self, doc: str, manual: str) -> list[str]:
        """A seção diz o template de hoje (commit e sha256), dá um identificador único a cada diferença e põe à
        parte as que o produto ainda não aprovou; as linhas que ela cita existem nos dois templates."""
        today = f"{doc}.tpl"
        sha, today_lines = self.TODAY_TEMPLATE[doc]
        approved, unapproved = self.TODAY_DIFF_IDS[doc]
        section = self._section(manual, f"## Diferenças para o `{today}` do br-ccs de hoje")
        if not section:
            return [f"o manual não tem a seção 'Diferenças para o `{today}` do br-ccs de hoje'"]
        found = []
        flat = " ".join(section.split())
        ref = re.search(rf"Referência: `reporter-templates/{re.escape(today)}` do br-ccs "
                        rf"\(`origin/develop@{self.TODAY_COMMIT}`, sha256 `([0-9a-f]+)`\)", flat)
        if ref is None:
            found.append(f"a referência não diz `reporter-templates/{today}`, `origin/develop@{self.TODAY_COMMIT}` e o sha256")
        elif ref.group(1) != sha:
            found.append(f"o sha256 da referência ({ref.group(1)}) não é o do template de hoje ({sha})")
        ids = []
        for line in section.splitlines():
            marks = self.DIFF_ID.findall(line)
            titled = line.startswith("**Diferença") or line.startswith("- (id: ")
            if titled and len(marks) != 1:
                found.append(f"a diferença não traz exatamente um identificador: {line[:70]}")
            if marks and not titled:
                found.append(f"o identificador está fora do título ou do começo do item: {line[:70]}")
            ids += marks
        for dup in sorted({i for i in ids if ids.count(i) > 1}):
            found.append(f"o identificador `{dup}` se repete")
        held = set(self.DIFF_ID.findall(self._section(manual, self.UNAPPROVED_HEADING)))
        if unapproved and not self._section(manual, self.UNAPPROVED_HEADING):
            found.append(f"o manual não tem a subseção '{self.UNAPPROVED_HEADING}'")
        if not unapproved and self.UNAPPROVED_HEADING in manual:
            found.append(f"o manual tem a subseção '{self.UNAPPROVED_HEADING}' e nenhuma diferença está sem aprovação")
        if held != unapproved:
            found.append(f"as diferenças ainda não aprovadas são {sorted(held)}, e deviam ser {sorted(unapproved)}")
        if set(ids) - held != approved:
            found.append(f"as diferenças aprovadas ou de mecânica são {sorted(set(ids) - held)}, e deviam ser {sorted(approved)}")
        outside = section.replace(self._section(manual, self.UNAPPROVED_HEADING), "")
        if "ainda não aprovada**" in outside:
            found.append("uma diferença ainda não aprovada está fora da subseção própria")
        template = (self.REPO / self.FAMILY / doc / "template.tpl").read_text(encoding="utf-8").splitlines()
        current = None
        for code in re.findall(r"`([^`]*)`", section):
            cited = re.fullmatch(r"(?:([\w-]+)\.tpl)?:(\d+)(?:-(\d+))?", code)
            if cited is None:
                if re.search(r"\.[a-z]{2,4}(:|$)", code):
                    current = None  # outro arquivo (manual, XSD, planilha): o `:N` solto que vem depois não é de um template
                continue
            if cited.group(1):
                current = "today" if cited.group(1) == doc else "catalog" if cited.group(1) == "template" else None
            if current is None:
                continue
            first, top = int(cited.group(2)), int(cited.group(3) or cited.group(2))
            limit = today_lines if current == "today" else len(template)
            if first < 1 or top > limit or first > top:
                found.append(f"a linha citada `{code}` não existe no template {'de hoje' if current == 'today' else 'do catálogo'}")
            elif current == "catalog" and not template[first - 1].strip():
                found.append(f"a linha citada `{code}` do template do catálogo está em branco")
        return found

    @staticmethod
    def _in_section(manual: str, doc: str, change: Callable[[str], str]) -> str:
        """O manual com `change` aplicado só ao texto da seção de diferenças (e do que vem depois dela)."""
        start = manual.index(f"## Diferenças para o `{doc}.tpl` do br-ccs de hoje")
        return manual[:start] + change(manual[start:])

    def test_every_manual_lists_its_differences_for_todays_file_with_a_stable_id_each(self) -> None:
        for doc in CCS_DOCS:
            with self.subTest(doc=doc):
                self.assertEqual([], self._today_diff_findings(doc, self._manual(doc)))

    NORMALIZED_APPROVED_ON = "aprovado pelo produto em 2026-12-22"

    def _normalized_documents_findings(self, doc: str, manual: str) -> list[str]:
        """O produto aprovou em 2026-12-22 a diferença `documentos-normalizados`: o título diz que é aprovada, o bloco
        traz a aprovação com a data, e a lacuna declarada (a pessoa consultada × o titular gravado em outra forma não
        é exercitada pela prova) e a âncora oficial seguem no texto."""
        mark = "(id: `documentos-normalizados`)"
        at = manual.find(mark)
        if at < 0:
            return ["o manual não traz a diferença `documentos-normalizados`"]
        found = []
        title = manual[manual.rfind("\n", 0, at) + 1:at + len(mark)]
        if not title.startswith("**Diferença aprovada:"):
            found.append(f"a diferença não é titulada como aprovada: {title[:60]}")
        rest = manual[at:]
        end = [i for i in (rest.find("\n**Diferença", 1), rest.find("\n**Sem diferença", 1), rest.find("\n## ", 1)) if i > 0]
        block = " ".join(rest[:min(end)].split())
        if self.NORMALIZED_APPROVED_ON not in block:
            found.append(f"o bloco não diz '{self.NORMALIZED_APPROVED_ON}'")
        if "ainda não aprovada" in block:
            found.append("o bloco ainda diz que a diferença não está aprovada")
        if "**Âncora oficial**" not in block or "**sem fonte**" not in block:
            found.append("o bloco perdeu a âncora oficial e o que ela não diz (sem fonte)")
        if doc != "ccs0004" and "a prova não a exercita" not in block:
            found.append("o bloco perdeu a lacuna: a pessoa consultada × titular gravado em outra forma não é exercitada")
        return found

    def test_the_normalized_documents_difference_is_approved_by_the_product_in_the_three_person_manuals(self) -> None:
        for doc in ("ccs0002", "accs005", "ccs0004"):
            with self.subTest(doc=doc):
                manual = self._manual(doc)
                self.assertEqual([], self._normalized_documents_findings(doc, manual))
                self.assertNotIn(self.UNAPPROVED_HEADING, manual)
                self.assertNotIn("as **ainda não aprovadas** ficam à parte", " ".join(manual.split()))
                self.assertNotIn("ainda não aprovada**", manual)
                bad = manual.replace("**Diferença aprovada: os documentos", "**Diferença ainda não aprovada: os documentos", 1)
                self.assertNotEqual([], self._normalized_documents_findings(doc, bad))
                bad = manual.replace(self.NORMALIZED_APPROVED_ON, "aprovado pelo produto", 1)
                self.assertNotEqual([], self._normalized_documents_findings(doc, bad))

    # Cada âncora `arquivo:linha` que o manual cita no catálogo, e o que a linha (ou o trecho) tem de conter. `@campo`
    # é a âncora de um `normalize` no contrato: a linha é o `normalize: alphanumeric` do campo `campo`.
    CITED_LINES = {
        "ccs0002": {
            "binding.example.yaml:81": "consulted_document",
            "contract.yaml:115": "@documentoConsultado", "contract.yaml:191": "@documento",
            "contract.yaml:276": "@titularDocumento", "contract.yaml:406": "@documento",
            "template.tpl:14-16": "nenhum BDV no período", "template.tpl:32-33": "set ref",
            "template.tpl:46-48": "PRIMARY_HOLDER", "template.tpl:56-71": "macro party_hits",
            "template.tpl:73": 'aberturaDia|date:"2006-01-02"', "template.tpl:75-85": "macro holder_start",
            "template.tpl:91": "hd == cd", "template.tpl:112-117": "titularesEncerrados",
            "template.tpl:123-137": "As recusas de dado", "template.tpl:126": "bdv_in_period",
            "template.tpl:128": "without the holder", "template.tpl:131": "linked person without a document",
            "template.tpl:154-159": "SitInfDettPessoa", "template.tpl:157": "SitInfDettPessoa",
            "template.tpl:160": "for c in contas", "template.tpl:164-166": "<SitInfDettPessoa>01<",
            "template.tpl:169": "digits(c.cnpjParticipante)",
            "template.tpl:176": "CtPgto", "template.tpl:178": "CtCli",
            "template.tpl:183": "<TpVincBDV>1<", "template.tpl:184": "c.titularNome", "template.tpl:189": "for p in partes",
            "template.tpl:190": "set pd", "template.tpl:191": "pd != hd", "template.tpl:193": "under_injunction(pd)",
            "template.tpl:198": "tp_vinc(p)", "template.tpl:200": "NomPessoaVincd", "template.tpl:212": "party_tp",
            "template.tpl:213": "party_name", "template.tpl:220": "under_injunction(hd)", "template.tpl:224": "<TpVinc>1<",
            "template.tpl:226": "NomPessoaVincd", "template.tpl:244": "</DOC>",
        },
        "accs005": {
            "binding.example.yaml:81": "consulted_document",
            "contract.yaml:110": "@documentoConsultado", "contract.yaml:185": "@documento",
            "contract.yaml:270": "@titularDocumento", "contract.yaml:400": "@documento",
            "template.tpl:14": "numRemessaArq", "template.tpl:20-21": "set ref",
            "template.tpl:34-36": "PRIMARY_HOLDER", "template.tpl:44-59": "macro party_hits",
            "template.tpl:61": 'aberturaDia|date:"2006-01-02"', "template.tpl:63-73": "macro holder_start",
            "template.tpl:79": "hd == cd", "template.tpl:103-108": "titularesEncerrados",
            "template.tpl:114-128": "As recusas de dado", "template.tpl:117": "bdv_in_period",
            "template.tpl:119": "without the holder", "template.tpl:122": "linked person without a document",
            "template.tpl:144-149": "SitInfDettPessoa", "template.tpl:147": "SitInfDettPessoa",
            "template.tpl:150": "for c in contas", "template.tpl:154-156": "<SitInfDettPessoa>01<",
            "template.tpl:159": "digits(c.cnpjParticipante)",
            "template.tpl:166": "CtPgto", "template.tpl:168": "CtCli",
            "template.tpl:173": "<TpVincBDV>1<", "template.tpl:174": "c.titularNome", "template.tpl:181": "for p in partes",
            "template.tpl:182": "set pd", "template.tpl:183": "pd != hd", "template.tpl:185": "under_injunction(pd)",
            "template.tpl:190": "tp_vinc(p)", "template.tpl:192": "NomPessoaVincd", "template.tpl:207": "party_tp",
            "template.tpl:208": "party_name", "template.tpl:216": "under_injunction(hd)", "template.tpl:220": "<TpVinc>1<",
            "template.tpl:222": "NomPessoaVincd",
        },
        "ccs0004": {
            "contract.yaml:174": "@documento", "contract.yaml:218": "@titularDocumento",
            "contract.yaml:299": "@documento", "contract.yaml:334": "@documento",
            "template.tpl:23-37": "set ag", "template.tpl:37-41": "macro in_branch", "template.tpl:37": "set ag",
            "template.tpl:51": 'aberturaDia|date:"2006-01-02"', "template.tpl:78": "under_injunction(c.titularDocumento)",
            "template.tpl:81": "t.documento", "template.tpl:91-93": "PRIMARY_HOLDER", "template.tpl:102": "pd != hd",
            "template.tpl:116": "documentoParticipante", "template.tpl:121": "under_injunction(hd)",
            "template.tpl:125": "holder_name(a)", "template.tpl:126": "<TpVincBDV>1<", "template.tpl:133": "instrumentoId", "template.tpl:134": "set pd",
            "template.tpl:135": "under_injunction(pd)", "template.tpl:139": "p.nome", "template.tpl:140": "tp_vinc(p)",
            "template.tpl:154-157": "former_holder_in_period", "template.tpl:158-163": "n_branch(ag)",
            "template.tpl:176-181": "sit == 2 or sit == 4", "template.tpl:183": "in_branch(a, ag)",
            "template.tpl:188": "</DOC>",
        },
        "accs001": {
            "template.tpl:1": "output-encoding=utf-16be", "template.tpl:38-40": "newer-key",
            "template.tpl:51-53": "alias_rows", "template.tpl:53": 'aberturaDia|date:"2006-01-02"',
            "template.tpl:54-60": "for v in vinculos", "template.tpl:59": "tag_of(v.documento)",
            "template.tpl:107": "macro seen_start", "template.tpl:210": "seen_start(",
            "template.tpl:180-181": "ultimaRemessaAceita", "template.tpl:193": "cabecalho.destinatario",
            "template.tpl:194": "ACCS001", "template.tpl:195": "NumRemessaArq", "template.tpl:202": "macro emit_person",
            "template.tpl:208": "for ph in phases", "template.tpl:216": 'op("E"', "template.tpl:221": 'op("I", "N"',
            "template.tpl:224": 'op("A"', "template.tpl:225": 'op("E"', "template.tpl:251": 'op("A"',
            "template.tpl:256": 'op("A"', "template.tpl:262": "for t in titulares", "template.tpl:265": "hk",
            "template.tpl:267": "NATURAL_PERSON", "template.tpl:270-273": "for d in people",
            "template.tpl:271": "for d in people", "template.tpl:272": "qpt",
        },
    }
    CITED_ANCHOR = re.compile(
        r"`(template\.tpl|contract\.yaml|binding\.example\.yaml):(\d+(?:-\d+)?)`((?:(?:, | e )`:\d+(?:-\d+)?`)*)")

    def _cited_anchors(self, doc: str) -> set[str]:
        """As âncoras do catálogo que o manual cita com o nome do arquivo (e as que vêm encadeadas, `:N`, `:N`)."""
        found = set()
        for match in self.CITED_ANCHOR.finditer(self._manual(doc)):
            for rng in [match.group(2)] + re.findall(r":(\d+(?:-\d+)?)", match.group(3)):
                found.add(f"{match.group(1)}:{rng}")
        return found

    def _cited_line_findings(self, doc: str, cited: set[str], needles: dict[str, str]) -> list[str]:
        found = [f"a âncora `{c}` não está na tabela do teste" for c in sorted(cited - needles.keys())]
        found += [f"a tabela do teste cita `{c}` e o manual não" for c in sorted(needles.keys() - cited)]
        for anchor in sorted(cited & needles.keys()):
            name, rng = anchor.split(":")
            first, last = (int(n) for n in (rng.split("-") + [rng])[:2])
            lines = (self.REPO / self.FAMILY / doc / name).read_text(encoding="utf-8").splitlines()
            needle = needles[anchor]
            if last > len(lines):
                found.append(f"`{anchor}` passa do fim do arquivo ({len(lines)} linhas)")
            elif needle.startswith("@"):
                field = next((m.group(1) for i in range(first - 1, -1, -1)
                              if (m := re.match(r"\s*- name: (\w+)\s*$", lines[i]))), None)
                if "normalize: alphanumeric" not in lines[first - 1] or field != needle[1:]:
                    found.append(f"`{anchor}` devia ser o `normalize` de `{needle[1:]}`, e é `{lines[first - 1].strip()}` de `{field}`")
            elif not any(needle in lines[i] for i in range(first - 1, last)):
                found.append(f"`{anchor}` devia ter `{needle}`, e tem `{lines[first - 1].strip()[:60]}`")
        return found

    def test_every_template_and_contract_line_a_manual_cites_holds_what_the_sentence_says(self) -> None:
        for doc in CCS_DOCS:
            with self.subTest(doc=doc):
                self.assertEqual([], self._cited_line_findings(doc, self._cited_anchors(doc), self.CITED_LINES[doc]))

    def test_a_cited_line_that_moved_or_a_new_anchor_without_a_check_is_caught(self) -> None:
        doc = "ccs0002"
        cited = self._cited_anchors(doc)
        moved = dict(self.CITED_LINES[doc], **{"template.tpl:189": "for c in contas"})
        self.assertTrue(any("template.tpl:189" in f for f in self._cited_line_findings(doc, cited, moved)))
        self.assertTrue(any("não está na tabela" in f
                            for f in self._cited_line_findings(doc, cited | {"template.tpl:1"}, self.CITED_LINES[doc])))
        self.assertTrue(any("não o manual" in f or "e o manual não" in f
                            for f in self._cited_line_findings(doc, cited - {"template.tpl:244"}, self.CITED_LINES[doc])))

    def test_the_differences_section_is_caught_when_it_loses_its_reference_ids_or_unapproved_part(self) -> None:
        for doc in CCS_DOCS:
            manual = self._manual(doc)
            sha = self.TODAY_TEMPLATE[doc][0]
            first_id = next(iter(self.DIFF_ID.finditer(manual)))
            mutants = {
                "a seção some": manual.replace(f"## Diferenças para o `{doc}.tpl` do br-ccs de hoje", "## Outra seção"),
                "o sha256 da referência muda": manual.replace(sha, sha[:-1] + ("0" if sha[-1] != "0" else "1")),
                "o commit da referência some": manual.replace(f"origin/develop@{self.TODAY_COMMIT}", "origin/develop"),
                "um identificador some": manual.replace(first_id.group(0), "", 1),
                "um identificador se repete": manual.replace(
                    first_id.group(0), first_id.group(0) + " " + first_id.group(0), 1),
                **({"a subseção das não aprovadas some": manual.replace(self.UNAPPROVED_HEADING, "### Outras")}
                   if self.TODAY_DIFF_IDS[doc][1] else
                   {"uma subseção de não aprovadas aparece sem diferença não aprovada": manual.replace(
                       "## Dia UTC dos instantes", self.UNAPPROVED_HEADING + "\n\n## Dia UTC dos instantes", 1)}),
                "uma linha citada não existe": self._in_section(manual, doc, lambda t: t.replace("`template.tpl:", "`template.tpl:9", 1)),
            }
            for label, mutated in mutants.items():
                with self.subTest(doc=doc, label=label):
                    self.assertNotEqual(manual, mutated)
                    self.assertNotEqual([], self._today_diff_findings(doc, mutated))

    # --- a pessoa vinculada sem documento só recusa a geração quando iria para o arquivo ---
    # O produto decidiu em 2026-12-21: o documento da parte deixa de ser exigência do contrato; o template recusa só a
    # parte que ele imprime (no período, como vinculada do titular consultado), e a parte sem data de início segue
    # recusando, porque sem a data não se sabe se ela está no período.

    UNDOCUMENTED_REFUSAL = "linked person without a document in the requested period"
    APPROVED_ON = "aprovado pelo produto em 2026-12-21"

    def _party_document_findings(self, doc: str, contract: dict, bindings: dict[str, dict], template: str,
                                 manual: str) -> list[str]:
        found = []
        parts = next(d for d in contract["datasets"] if d["name"] == "partes")
        declared = {f["name"]: f for f in parts["fields"]}
        if declared["documento"].get("required") is not False:
            found.append("partes.documento é obrigatório no contrato: a parte sem documento fora do período travaria a geração")
        if declared["inicio"].get("required") is not True:
            found.append("partes.inicio não é obrigatório: a parte sem início deixaria de recusar")
        if doc in self.PERSON_DOCS:
            for file, binding in bindings.items():
                if any("whenBlank" in source for field, source in self._field_sources(binding["datasets"]["partes"])
                       if field == "documento"):
                    found.append(f"{file}: um marcador fixo no documento juntaria duas partes sem documento numa só")
            if "documento" in parts["consolidation"]["key"] or "documento" in parts["grain"]:
                found.append("o documento da parte é chave de `partes`: duas partes sem documento se juntariam ou travariam a geração")
            if parts["consolidation"]["key"] != ["instrumentoId", "parteId"]:
                found.append("a parte se identifica pelo id do instrumento e pelo id dela")
            refusal = [line for line in template.splitlines() if self.UNDOCUMENTED_REFUSAL in line]
            if len(refusal) != 1:
                found.append("o template não recusa a parte sem documento que ele imprime")
            else:
                for needle in ("as_holder(c, hd, cd, from, ref)|length != 0", "party_in_period(p, from, ref)|length != 0", "under_injunction(cd)|length == 0",
                               "p.documento|length == 0"):
                    if needle not in refusal[0]:
                        found.append(f"a recusa da parte sem documento não confere `{needle}`")
        flat = " ".join(manual.split())
        approved = flat[:flat.index("### Diferenças ainda não aprovadas")] if "### Diferenças ainda não aprovadas" in flat else flat
        ids = ["parte-sem-documento-ou-inicio"] + (["titular-sem-nome"] if doc in self.PERSON_DOCS else [])
        for diff_id in ids:
            at = approved.find(f"(id: `{diff_id}`)")
            if at < 0:
                found.append(f"o manual não traz a diferença `{diff_id}` entre as aprovadas")
                continue
            rest = approved[at:]
            nxt = rest.find("**Diferença", 1)
            block = rest[: nxt if nxt > 0 else len(rest)]
            if self.APPROVED_ON not in block:
                found.append(f"a diferença `{diff_id}` não diz '{self.APPROVED_ON}'")
        return found

    def _party_document_files(self, doc: str) -> tuple[dict, dict[str, dict], str, str]:
        base = self.REPO / self.FAMILY / doc
        names = self.PERSON_BINDINGS if doc in self.PERSON_DOCS else ()
        return (yaml.safe_load((base / "contract.yaml").read_text(encoding="utf-8")),
                {name: yaml.safe_load((base / name).read_text(encoding="utf-8")) for name in names},
                (base / "template.tpl").read_text(encoding="utf-8"), self._manual(doc))

    def test_a_linked_person_without_a_document_refuses_only_when_the_file_would_print_it(self) -> None:
        for doc in ("ccs0002", "accs005", "ccs0004"):
            with self.subTest(doc=doc):
                self.assertEqual([], self._party_document_findings(doc, *self._party_document_files(doc)))

    def test_the_party_document_rule_is_caught_when_one_of_its_pieces_is_undone(self) -> None:
        def document_required(c, b, t, m):
            next(f for d in c["datasets"] if d["name"] == "partes" for f in d["fields"]
                 if f["name"] == "documento")["required"] = True
            return t, m

        def start_optional(c, b, t, m):
            next(f for d in c["datasets"] if d["name"] == "partes" for f in d["fields"]
                 if f["name"] == "inicio")["required"] = False
            return t, m

        def document_in_the_key(c, b, t, m):
            parts = next(d for d in c["datasets"] if d["name"] == "partes")
            for part in (parts["grain"], parts["consolidation"]["key"]):
                part.append("documento")
            return t, m

        def marker_on_document(c, b, t, m):
            b["binding.example.yaml"]["datasets"]["partes"]["fields"]["documento"]["whenBlank"] = "-"
            return t, m

        def no_refusal(c, b, t, m):
            return re.sub(r"\{% if as_holder\(c, hd, cd, from, ref\)\|length != 0 and under_injunction\(cd\)\|length == 0 %\}\{% for p in partes %\}"
                          r"[^\n]*?" + re.escape(self.UNDOCUMENTED_REFUSAL) + r"[^\n]*?\{% endfor %\}\{% endif %\}", "", t), m

        def refuse_whatever_the_period(c, b, t, m):
            return t.replace("p.documento|length == 0 and party_in_period(p, from, ref)|length != 0",
                             "p.documento|length == 0"), m

        def unapproved(c, b, t, m):
            return t, m.replace(self.APPROVED_ON, "ainda sem aprovação")

        common = {"documento obrigatório de volta": document_required, "início opcional": start_optional,
                  "manual sem a aprovação": unapproved}
        twins = {"documento da parte de volta na chave": document_in_the_key, "marcador fixo no documento": marker_on_document,
                 "recusa da parte sem documento removida": no_refusal,
                 "recusa da parte sem documento fora do período": refuse_whatever_the_period}
        for doc in ("ccs0002", "accs005", "ccs0004"):
            for label, mutate in {**common, **(twins if doc in self.PERSON_DOCS else {})}.items():
                with self.subTest(doc=doc, label=label):
                    contract, bindings, template, manual = self._party_document_files(doc)
                    before = (copy.deepcopy(contract), copy.deepcopy(bindings), template, manual)
                    mutated = mutate(contract, bindings, template, manual)
                    self.assertNotEqual(before, (contract, bindings, *mutated), f"{label}: a troca não aconteceu")
                    self.assertNotEqual([], self._party_document_findings(doc, contract, bindings, *mutated),
                                        f"{label} deveria reprovar")

    def test_the_release_package_keeps_the_documents_and_leaves_the_xsd_out(self) -> None:
        """O pacote publica os quatro documentos e nenhum `schema/`: o XSD é fonte de curadoria."""
        import release

        self.build()
        with mock.patch.object(release, "ROOT", self.root):
            files = release.collect()

        for doc in CCS_DOCS:
            self.assertIn(f"{self.FAMILY.as_posix()}/{doc}/template.tpl", files)
        self.assertEqual([], sorted(p for p in files if "/schema/" in p or p.endswith(".xsd")))


if __name__ == "__main__":
    unittest.main(verbosity=2)
