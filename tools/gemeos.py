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

TWINS = [{
    "twin": "br.bcb.scr-3042",
    "original": "br.bcb.scr-3040",
    "twinHeader": "Doc3042",
    "originalHeader": "Doc3040",
    "action": "TipoAcao",
    "cliSnippet": ' TipoAcao="{% if cli.TipoAcao == "E" %}A{% else %}{{ cli.TipoAcao }}{% endif %}"',
    "opSnippet": ' TipoAcao="{{ op.TipoAcao }}"',
}]

WHY = ("o 3042 repete o corpo do 3040 (uma alteração substitui todos os dados do IPOC, manual do "
       "3042, item 6 f): aplique a mesma mudança em br/bcb/scr-3042 e suba a versão dos dois")


def _body(contract: dict, header: str, action: str | None, problems: list[str], who: str) -> list[dict]:
    sets = []

    for ds in contract.get("datasets") or []:
        if ds.get("name") == header:
            continue
        ds = deepcopy(ds)

        if action is not None:
            fields = ds.get("fields") or []
            names = [f.get("name") for f in fields]

            if action in names:
                if names[-1] != action:
                    problems.append(f"{who}: no conjunto '{ds['name']}', o campo {action} tem de ser o último")
                ds["fields"] = [f for f in fields if f.get("name") != action]
                (ds.get("consolidation") or {}).get("columns", {}).pop(action, None)
        sets.append(ds)

    return sets


def _op_block(template: str) -> str | None:
    lines = template.split("\n")
    start = next((i for i, l in enumerate(lines) if l.lstrip().startswith("<Op")), None)
    if start is None:
        return None
    end = next((i for i in range(start, len(lines)) if lines[i].strip() == "</Op>"), None)
    return None if end is None else "\n".join(lines[start:end + 1])


def _template_problems(t: dict, original: str, twin: str) -> list[str]:
    cli = next((l for l in original.split("\n") if l.lstrip().startswith("<Cli ")), None)
    op = _op_block(original)
    if cli is None or op is None:
        return [f"{t['original']}: o template não tem a linha <Cli ...> ou o bloco <Op>...</Op> que o "
                f"3042 repete; a conferência dos gêmeos precisa ser atualizada"]

    cleaned = twin
    for snippet in (t["cliSnippet"], t["opSnippet"]):
        cleaned = cleaned.replace(snippet, "", 1)

    problems = []
    if cli not in cleaned:
        problems.append(f"{t['twin']}: a linha <Cli do template não repete a do {t['original']}; {WHY}")
    if op not in cleaned:
        problems.append(f"{t['twin']}: o bloco <Op> do template não repete o do {t['original']}; {WHY}")
    return problems


def twin_problems(contracts: dict, dirs: dict) -> list[str]:
    problems: list[str] = []

    for t in TWINS:
        if t["twin"] not in contracts or t["original"] not in contracts:
            continue

        who = t["twin"]
        mine = _body(contracts[who], t["twinHeader"], t["action"], problems, who)
        theirs = _body(contracts[t["original"]], t["originalHeader"], None, problems, t["original"])
        mine_by = {s["name"]: s for s in mine}
        theirs_by = {s["name"]: s for s in theirs}

        for name in theirs_by.keys() - mine_by.keys():
            problems.append(f"{who}: falta o conjunto '{name}' do {t['original']}; {WHY}")
        for name in mine_by.keys() - theirs_by.keys():
            problems.append(f"{who}: o conjunto '{name}' não existe no {t['original']}; {WHY}")
        for name in [s["name"] for s in theirs if s["name"] in mine_by]:
            if mine_by[name] != theirs_by[name]:
                problems.append(f"{who}: o conjunto '{name}' difere do {t['original']}; {WHY}")

        try:
            tpl = {k: (dirs[k] / "template.tpl").read_text(encoding="utf-8") for k in (who, t["original"])}
        except OSError:
            continue

        problems += _template_problems(t, tpl[t["original"]], tpl[who])

    return problems
