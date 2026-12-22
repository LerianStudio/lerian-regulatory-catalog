#!/usr/bin/env python3
# Copyright (c) 2026 Lerian Studio Ltd.
# Use of this source code is governed by the Elastic License 2.0
# that can be found in the LICENSE file.
"""Conferência dos gêmeos: um documento repete o corpo de outro.

Cada par é um dado (`PAIRS`): quem é o original e quem é o gêmeo, e o que o par admite de
diferente. Hoje são dois.

  * o 3042 repete o corpo do 3040. Uma alteração (A) substitui todos os dados do IPOC (manual
    do 3042, item 6 f): campo ou elemento do 3040 que falta no 3042 é dado apagado no BACEN a
    cada A. O gêmeo tem o cabeçalho `Doc3042` e o campo `TipoAcao` que o original não tem, e o
    template repete a linha `<Cli` e o bloco `<Op>` do original.
  * o ACCS005 repete o corpo do CCS0002: os dois contratos do catálogo
    declaram os mesmos conjuntos, campo a campo, e um binding serve aos dois trocando só o
    `contract:`. O que o XSD de cada um decide por si (o padrão do CNPJ base do cabeçalho) fica
    fora da comparação; os templates são de leiautes diferentes e não se comparam. O mapeamento de
    exemplo da base externa (`binding.base-externa.example.yaml`) também é o mesmo nos dois, e só o
    `contract:` muda; um dos dois sem o arquivo reprova.

Devolve problemas em vez de reprovar, para o validate importar este módulo sem import circular.
"""

from __future__ import annotations

from collections.abc import Mapping
from copy import deepcopy
from dataclasses import dataclass, field
from pathlib import Path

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

CCS_TWIN = "br.bcb.ccs.accs005"
CCS_ORIGINAL = "br.bcb.ccs.ccs0002"
CCS_WHY = ("o ACCS005 repete o corpo do CCS0002 (os dois contratos declaram os mesmos conjuntos, campo a campo, "
           "e um binding serve aos dois): aplique a mesma mudança em br/bcb/ccs/accs005 e em br/bcb/ccs/ccs0002 "
           "e suba a versão dos dois")
CCS_EXTERNAL_BINDING = "binding.base-externa.example.yaml"


@dataclass(frozen=True)
class Pair:
    """Um par de gêmeos e o que ele admite de diferente."""

    original: str
    twin: str
    why: str
    # Os cabeçalhos ficam fora do corpo (o nome muda de um para o outro); `None`: o cabeçalho é um conjunto como os outros.
    original_header: str | None = None
    twin_header: str | None = None
    # O campo que só o gêmeo tem, sempre o último de cada conjunto que o traz.
    twin_action: str | None = None
    # O conjunto em que o gêmeo não declara nonEmpty (a leitura vazia decide pela comparação).
    twin_no_non_empty: str | None = None
    # O template do gêmeo repete a linha e o bloco do original (o par do SCR).
    compares_template: bool = False
    # As seções do contrato fora de `metadata` e de `datasets` também são iguais (`parameters`, `rules`, `filing`...).
    compares_sections: bool = False
    # Do que um campo do gêmeo pode diferir: (conjunto, campo) -> as chaves, cada uma com a razão.
    may_differ: Mapping[tuple[str, str], tuple[str, ...]] = field(default_factory=dict)
    # Os mapeamentos de exemplo que o gêmeo repete do original, além do de referência (`binding.example.yaml`, sempre
    # conferido): outro mapeamento inteiro do mesmo documento, como o da base externa. Só o `contract:` muda.
    other_bindings: tuple[str, ...] = ()


PAIRS: tuple[Pair, ...] = (
    Pair(
        original=ORIGINAL, twin=TWIN, why=WHY,
        original_header=ORIGINAL_HEADER, twin_header=TWIN_HEADER,
        twin_action=ACTION, twin_no_non_empty=CLI, compares_template=True,
    ),
    Pair(
        original=CCS_ORIGINAL, twin=CCS_TWIN, why=CCS_WHY, compares_sections=True,
        other_bindings=(CCS_EXTERNAL_BINDING,),
        # O XSD de cada um tipa o CNPJ base por si: o CCS0002 v5.13 como `[0-9A-Z]{8}`
        # (schema/CCS0002.xsd:491, :562) e o ACCS005 v4.04 como `[0-9]{8}` (schema/ACCS005.xsd:94).
        may_differ={("cabecalho", "cnpjBaseEmissor"): ("pattern", "description"),
                    ("cabecalho", "cnpjBaseDestinatario"): ("pattern", "description")},
    ),
)


def _datasets(contract: dict, header: str | None) -> list[dict]:
    """Os conjuntos bem formados, sem o cabeçalho; a forma errada é de check_dataset_shapes."""
    datasets = contract.get("datasets")
    if not isinstance(datasets, list):
        return []
    return [d for d in datasets if isinstance(d, dict) and isinstance(d.get("name"), str) and d["name"] != header]


def _fields(ds: dict) -> list[dict]:
    fields = ds.get("fields")
    return [f for f in fields if isinstance(f, dict)] if isinstance(fields, list) else []


def _body(contract: dict, header: str | None) -> list[dict]:
    return [deepcopy(ds) for ds in _datasets(contract, header)]


def _without_allowed_differences(pair: Pair, sets: list[dict]) -> None:
    """Tira de cada campo as chaves que o par admite diferentes, para a comparação não as ver."""
    for ds in sets:
        for f in _fields(ds):
            # o nome de um campo malformado (lista, mapa) é de check_dataset_shapes, e não é chave de nada
            name = f.get("name")
            for key in (pair.may_differ.get((ds["name"], name), ()) if isinstance(name, str) else ()):
                f.pop(key, None)


def _twin_body(pair: Pair, contract: dict, problems: list[str]) -> list[dict]:
    """O corpo do gêmeo sem a ação, que só ele tem; a ação tem de ser o último campo."""
    sets = _body(contract, pair.twin_header)

    if pair.twin_action is not None:
        for ds in sets:
            names = [f.get("name") for f in _fields(ds)]
            if pair.twin_action not in names:
                continue
            if names[-1] != pair.twin_action:
                problems.append(f"{pair.twin}: no conjunto '{ds['name']}', o campo {pair.twin_action} tem de ser o último")
            ds["fields"] = [f for f in _fields(ds) if f.get("name") != pair.twin_action]
            columns = (ds.get("consolidation") or {}).get("columns") if isinstance(ds.get("consolidation"), dict) else None
            if isinstance(columns, dict):
                columns.pop(pair.twin_action, None)

    _without_allowed_differences(pair, sets)
    return sets


def _op_block(template: str) -> str | None:
    lines = template.split("\n")
    start = next((i for i, l in enumerate(lines) if l.lstrip().startswith("<Op")), None)
    if start is None:
        return None
    end = next((i for i in range(start, len(lines)) if lines[i].strip() == "</Op>"), None)
    return None if end is None else "\n".join(lines[start:end + 1])


def _template_problems(pair: Pair, original: str, twin: str) -> list[str]:
    cli = next((l for l in original.split("\n") if l.lstrip().startswith("<Cli ")), None)
    op = _op_block(original)
    if cli is None or op is None:
        return [f"{pair.original}: o template não tem a linha <Cli ...> ou o bloco <Op>...</Op> que o "
                f"{pair.twin} repete; a conferência dos gêmeos precisa ser atualizada"]

    cleaned = twin
    for snippet in (CLI_SNIPPET, OP_SNIPPET):
        cleaned = cleaned.replace(snippet, "", 1)
    cleaned = cleaned.replace(f"{pair.twin_header}.", f"{pair.original_header}.")

    problems = []
    if cli not in cleaned:
        problems.append(f"{pair.twin}: a linha <Cli do template não repete a do {pair.original}; {pair.why}")
    if op not in cleaned:
        problems.append(f"{pair.twin}: o bloco <Op> do template não repete o do {pair.original}; {pair.why}")
    return problems


def _load_binding(path: Path) -> tuple[dict | None, bool]:
    """O binding de exemplo como mapa e se o arquivo existe: `(None, True)` é um arquivo que não se lê.

    Não se lê o que não é YAML ou não tem `datasets`: a recusa é de check_binding_example. Quem chama
    distingue isso do arquivo que falta, porque a mensagem de um e de outro não é a mesma.
    """
    if not path.exists():
        return None, False
    try:
        binding = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError):
        return None, True
    ok = isinstance(binding, dict) and isinstance(binding.get("datasets"), dict)
    return (binding if ok else None), True


def _binding_problems(pair: Pair, dirs: dict) -> list[str]:
    """As consultas e o mapeamento dos bindings de exemplo do gêmeo são os do original.

    O de referência e cada um de `other_bindings`. No par do SCR a base não tem consulta e TipoAcao nunca é
    mapeado: o motor os traz da comparação. Um `other_bindings` que só um dos dois tem deixa o outro sem o seu;
    um que existe e não se lê é dito como ilegível, não como ausente.
    """
    problems = []
    for name in ("binding.example.yaml", *pair.other_bindings):
        what = "do binding de referência" if name == "binding.example.yaml" else f"do {name}"
        loaded = {k: _load_binding(dirs[k] / name) for k in (pair.twin, pair.original)}
        twin, original = loaded[pair.twin][0], loaded[pair.original][0]
        if name != "binding.example.yaml":
            if loaded[pair.twin][1] != loaded[pair.original][1]:
                problems.append(f"{pair.twin}: o {name} só existe num dos dois ({pair.original} e {pair.twin}); {pair.why}")
            for doc, (binding, exists) in loaded.items():
                if exists and binding is None:
                    problems.append(f"{pair.twin}: o {name} do {doc} existe, mas não é um mapeamento legível (YAML "
                                    f"malformado ou sem datasets); o par não o compara")
        if twin is None or original is None:
            continue  # a falta do arquivo e o YAML malformado são de check_binding_example

        mine = {(pair.original_header if k == pair.twin_header else k): v for k, v in twin["datasets"].items()}
        if twin.get("queries") != original.get("queries"):
            problems.append(f"{pair.twin}: as consultas {what} diferem das do {pair.original}; {pair.why}")
        if mine != original["datasets"]:
            problems.append(f"{pair.twin}: o mapeamento dos conjuntos {what} difere do {pair.original}; {pair.why}")
    return problems


def _section_problems(pair: Pair, contracts: dict) -> list[str]:
    """As seções fora de `metadata` e de `datasets` (parameters, rules, filing...) são as mesmas."""
    def sections(contract: dict) -> dict:
        return {k: v for k, v in contract.items() if k not in ("metadata", "datasets")}

    mine, theirs = sections(contracts[pair.twin]), sections(contracts[pair.original])
    return [f"{pair.twin}: a seção '{key}' difere da do {pair.original}; {pair.why}"
            if key in mine and key in theirs else
            f"{pair.twin}: a seção '{key}' só existe num dos dois ({pair.original} e {pair.twin}); {pair.why}"
            for key in sorted(mine.keys() | theirs.keys(), key=str)
            if mine.get(key) != theirs.get(key)]


def _pair_problems(pair: Pair, contracts: dict, dirs: dict) -> list[str]:
    problems: list[str] = []
    mine = {s["name"]: s for s in _twin_body(pair, contracts[pair.twin], problems)}
    theirs = {s["name"]: s for s in _body(contracts[pair.original], pair.original_header)}
    _without_allowed_differences(pair, list(theirs.values()))

    # A leitura atual de uma correção pode sair vazia: quem decide é a comparação, não o nonEmpty do original.
    guarded = pair.twin_no_non_empty
    if guarded is not None:
        if "nonEmpty" in mine.get(guarded, {}):
            problems.append(f"{pair.twin}: o conjunto '{guarded}' não pode declarar nonEmpty (uma leitura vazia vira E "
                            f"na comparação em vez de recusa); {pair.why}")
        for ds in (mine.get(guarded), theirs.get(guarded)):
            if ds is not None:
                ds.pop("nonEmpty", None)

    for name in theirs.keys() - mine.keys():
        problems.append(f"{pair.twin}: falta o conjunto '{name}' do {pair.original}; {pair.why}")
    for name in mine.keys() - theirs.keys():
        problems.append(f"{pair.twin}: o conjunto '{name}' não existe no {pair.original}; {pair.why}")
    for name in theirs.keys() & mine.keys():
        if mine[name] != theirs[name]:
            problems.append(f"{pair.twin}: o conjunto '{name}' difere do {pair.original}; {pair.why}")

    if pair.compares_sections:
        problems += _section_problems(pair, contracts)

    if pair.compares_template:
        try:
            tpl = {k: (dirs[k] / "template.tpl").read_text(encoding="utf-8") for k in (pair.twin, pair.original)}
        except OSError:
            return problems
        problems += _template_problems(pair, tpl[pair.original], tpl[pair.twin])

    return problems + _binding_problems(pair, dirs)


def twin_problems(contracts: dict, dirs: dict) -> list[str]:
    problems: list[str] = []
    for pair in PAIRS:
        if pair.twin in contracts and pair.original in contracts:
            problems += _pair_problems(pair, contracts, dirs)
    return problems
