#!/usr/bin/env python3
# Copyright (c) 2026 Lerian Studio Ltd.
# Use of this source code is governed by the Elastic License 2.0
# that can be found in the LICENSE file.
"""Conferência dos gêmeos: o 3042 repete o corpo do 3040.

Uma alteração (A) substitui todos os dados do IPOC (manual do 3042, item 6 f): campo ou
elemento do 3040 que falta no 3042 é dado apagado no BACEN a cada A. Devolve problemas em
vez de reprovar, para o validate importar este módulo sem import circular.
"""

from __future__ import annotations

from copy import deepcopy

import yaml

TWIN = "br.bcb.scr-3042"
ORIGINAL = "br.bcb.scr-3040"
TWIN_HEADER = "Doc3042"
ORIGINAL_HEADER = "Doc3040"
ACTION = "TipoAcao"
CLI = "Cli"
CLI_SNIPPET = ' TipoAcao="{% if cli.TipoAcao == "E" %}A{% else %}{{ cli.TipoAcao }}{% endif %}"'
OP_SNIPPET = ' TipoAcao="{{ op.TipoAcao }}"'

WHY = ("o 3042 repete o corpo do 3040 (uma alteração substitui todos os dados do IPOC, manual do "
       "3042, item 6 f): aplique a mesma mudança em br/bcb/scr-3042 e suba a versão dos dois")


def _datasets(contract: dict, header: str) -> list[dict]:
    """Os conjuntos bem formados, sem o cabeçalho; a forma errada é de check_dataset_shapes."""
    datasets = contract.get("datasets")
    if not isinstance(datasets, list):
        return []
    return [d for d in datasets if isinstance(d, dict) and isinstance(d.get("name"), str) and d["name"] != header]


def _fields(ds: dict) -> list[dict]:
    fields = ds.get("fields")
    return [f for f in fields if isinstance(f, dict)] if isinstance(fields, list) else []


def _body(contract: dict, header: str) -> list[dict]:
    return [deepcopy(ds) for ds in _datasets(contract, header)]


def _twin_body(contract: dict, problems: list[str]) -> list[dict]:
    """O corpo do 3042 sem a ação, que só ele tem; a ação tem de ser o último campo."""
    sets = _body(contract, TWIN_HEADER)

    for ds in sets:
        names = [f.get("name") for f in _fields(ds)]
        if ACTION not in names:
            continue
        if names[-1] != ACTION:
            problems.append(f"{TWIN}: no conjunto '{ds['name']}', o campo {ACTION} tem de ser o último")
        ds["fields"] = [f for f in _fields(ds) if f.get("name") != ACTION]
        columns = (ds.get("consolidation") or {}).get("columns") if isinstance(ds.get("consolidation"), dict) else None
        if isinstance(columns, dict):
            columns.pop(ACTION, None)

    return sets


def _op_block(template: str) -> str | None:
    lines = template.split("\n")
    start = next((i for i, l in enumerate(lines) if l.lstrip().startswith("<Op")), None)
    if start is None:
        return None
    end = next((i for i in range(start, len(lines)) if lines[i].strip() == "</Op>"), None)
    return None if end is None else "\n".join(lines[start:end + 1])


def _template_problems(original: str, twin: str) -> list[str]:
    cli = next((l for l in original.split("\n") if l.lstrip().startswith("<Cli ")), None)
    op = _op_block(original)
    if cli is None or op is None:
        return [f"{ORIGINAL}: o template não tem a linha <Cli ...> ou o bloco <Op>...</Op> que o "
                f"3042 repete; a conferência dos gêmeos precisa ser atualizada"]

    cleaned = twin
    for snippet in (CLI_SNIPPET, OP_SNIPPET):
        cleaned = cleaned.replace(snippet, "", 1)
    cleaned = cleaned.replace(f"{TWIN_HEADER}.", f"{ORIGINAL_HEADER}.")

    problems = []
    if cli not in cleaned:
        problems.append(f"{TWIN}: a linha <Cli do template não repete a do {ORIGINAL}; {WHY}")
    if op not in cleaned:
        problems.append(f"{TWIN}: o bloco <Op> do template não repete o do {ORIGINAL}; {WHY}")
    return problems


def _binding_problems(dirs: dict) -> list[str]:
    """As consultas e o mapeamento do binding de referência do 3042 são os do 3040 (a leitura atual repete).

    A base não tem consulta e TipoAcao nunca é mapeado: o motor os traz da comparação.
    """
    try:
        binds = {k: yaml.safe_load((dirs[k] / "binding.example.yaml").read_text(encoding="utf-8")) for k in (TWIN, ORIGINAL)}
    except (OSError, yaml.YAMLError):
        return []  # a falta do arquivo e o YAML malformado são de check_binding_example
    if not all(isinstance(b, dict) and isinstance(b.get("datasets"), dict) for b in binds.values()):
        return []

    mine = {(ORIGINAL_HEADER if k == TWIN_HEADER else k): v for k, v in binds[TWIN]["datasets"].items()}
    problems = []
    if binds[TWIN].get("queries") != binds[ORIGINAL].get("queries"):
        problems.append(f"{TWIN}: as consultas do binding de referência diferem das do {ORIGINAL}; {WHY}")
    if mine != binds[ORIGINAL]["datasets"]:
        problems.append(f"{TWIN}: o mapeamento dos conjuntos do binding de referência difere do {ORIGINAL}; {WHY}")
    return problems


def twin_problems(contracts: dict, dirs: dict) -> list[str]:
    if TWIN not in contracts or ORIGINAL not in contracts:
        return []

    problems: list[str] = []
    mine = {s["name"]: s for s in _twin_body(contracts[TWIN], problems)}
    theirs = {s["name"]: s for s in _body(contracts[ORIGINAL], ORIGINAL_HEADER)}

    # A leitura atual de uma correção pode sair vazia: quem decide é a comparação, não o nonEmpty do 3040.
    if "nonEmpty" in mine.get(CLI, {}):
        problems.append(f"{TWIN}: o conjunto '{CLI}' não pode declarar nonEmpty (uma leitura vazia vira E na "
                        f"comparação em vez de recusa); {WHY}")
    for ds in (mine.get(CLI), theirs.get(CLI)):
        if ds is not None:
            ds.pop("nonEmpty", None)

    for name in theirs.keys() - mine.keys():
        problems.append(f"{TWIN}: falta o conjunto '{name}' do {ORIGINAL}; {WHY}")
    for name in mine.keys() - theirs.keys():
        problems.append(f"{TWIN}: o conjunto '{name}' não existe no {ORIGINAL}; {WHY}")
    for name in theirs.keys() & mine.keys():
        if mine[name] != theirs[name]:
            problems.append(f"{TWIN}: o conjunto '{name}' difere do {ORIGINAL}; {WHY}")

    try:
        tpl = {k: (dirs[k] / "template.tpl").read_text(encoding="utf-8") for k in (TWIN, ORIGINAL)}
    except OSError:
        return problems

    return problems + _template_problems(tpl[ORIGINAL], tpl[TWIN]) + _binding_problems(dirs)
