#!/usr/bin/env python3
# Copyright (c) 2026 Lerian Studio Ltd.
# Use of this source code is governed by the Elastic License 2.0
# that can be found in the LICENSE file.
"""Confere a integridade do catálogo.

Existe porque a disciplina que o CONTRIBUTING descreve não se sustenta só na
revisão humana: as verificações abaixo são justamente as que passam despercebidas
numa leitura, e cada uma corresponde a um erro que produz arquivo regulatório
errado com aparência de certo.

Não confere o CONTEÚDO regulatório — se a rubrica está no elenco, se a regra
reflete o manual. Isso é revisão humana contra a fonte primária, e nenhum script
substitui.
"""

from __future__ import annotations

import datetime
import hashlib
import os
import re
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import NamedTuple

import yaml

import gemeos

# A raiz do catálogo. Sobrescrevível por CATALOG_ROOT para a suíte de teste poder
# apontar a ferramenta para uma árvore de fixtures — sem isso, as provas de mutação
# só existiriam como comandos digitados à mão, que é como elas nasceram.
ROOT = Path(os.environ.get("CATALOG_ROOT", Path(__file__).resolve().parent.parent)).resolve()

# O marcador de formato de um conjunto fechado, escrito como o motor o lê
# (pkg/reporter/yamldoc). Um arquivo que se anuncia como outra coisa não é lido como
# conjunto — nem lá, nem aqui.
ROW_SET_KIND = "DocumentRowSet"


FAILURES: list[str] = []
WARNINGS: list[str] = []


def fail(msg: str) -> None:
    """Registra uma reprovação, uma vez.

    Repetição é descartada porque toda mensagem daqui NOMEIA seu ponto — o arquivo, o
    conjunto, o campo —, então duas mensagens idênticas são o mesmo problema contado
    duas vezes, nunca dois problemas. E contar duas vezes acontece o tempo todo agora
    que as leituras passam por portas: uma porta chamada por oito leitores reprova
    oito vezes, e as sete cópias empurram para fora da tela as outras reprovações,
    que são justamente o que o curador precisa ver.
    """
    if msg not in FAILURES:
        FAILURES.append(msg)


def warn(msg: str) -> None:
    WARNINGS.append(msg)


# A pasta de material de curadoria de um documento. Um arquivo dentro dela nunca é
# o contrato do documento, nem o de outro, mesmo que se chame contract.yaml.
CURATION_DIR = "schema"
# As profundidades de um contract.yaml, contando o próprio arquivo: sem e com a pasta
# de família. Um contrato mais fundo não é documento: o Reporter monta o caminho pelo
# id e lê só estes dois níveis.
CONTRACT_DEPTHS = (4, 5)


def contract_paths(root: Path) -> list[Path]:
    """Todo contrato do catálogo, em `<país>/<regulador>/<documento>/` ou dentro de uma
    pasta de família (`<país>/<regulador>/<família>/<documento>/`).

    A varredura era de três níveis fixos, e um documento do SIMBA (br/bcb/simba/agencias)
    ficava de fora sem aviso: o índice o anunciava, nada do contrato era conferido. Uma
    porta só, lida pelo validador, por tools/natureza.py e por tools/tabelas_receita.py,
    para os três não divergirem.
    """
    return sorted(
        path for path in root.rglob("contract.yaml")
        if len(path.relative_to(root).parts) in CONTRACT_DEPTHS
        and CURATION_DIR not in path.relative_to(root).parts[:-1]
    )


def load(path: Path):
    """Lê um YAML do catálogo, reprovando em vez de estourar.

    Arquivo ausente é reprovação e não exceção: a ferramenta é a rede que impede um
    contrato errado de entrar, e uma rede que quebra não reprova nada.
    """
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        try:
            shown = path.relative_to(ROOT)
        except ValueError:
            shown = path
        fail(f"{shown}: não foi possível ler — {exc.strerror}")
        return None

    try:
        return yaml.safe_load(text)
    except yaml.YAMLError as exc:
        fail(f"{path.relative_to(ROOT)}: YAML inválido — {exc}")
        return None


def sequence_at(where: str, value: object, requirement: str) -> list:
    """Lê um valor que TEM de ser uma lista, reprovando em vez de estourar.

    A terceira porta, e ela fecha o último jeito de YAML surpreender um leitor:
    `datasets:` sem nada embaixo não é lista vazia, é `null` — e `for ds in None`
    estoura. Vale para os quatro lugares onde um contrato tem coleção: datasets,
    fields, parameters e rules.

    Ausente e nulo são a mesma resposta, LISTA VAZIA, porque é o que
    `.get(k, [])` já queria dizer: quem exige que a coleção exista é a conferência
    de conteúdo, não o leitor. Já um valor que existe e não é lista é recusa: o
    curador escreveu alguma coisa ali, e ignorá-la seria conferir um contrato
    diferente do que ele escreveu.
    """
    if value is None:
        return []

    if isinstance(value, list):
        return value

    fail(f"{where} é {value!r}; {requirement}")

    return []


def parameters_of(contract: dict) -> list:
    """Os parâmetros de geração declarados, como lista."""
    return sequence_at("parameters", contract.get("parameters"),
                       "parameters é a lista dos parâmetros com que o documento é gerado")


def rules_of(contract: dict) -> list:
    """As regras declaradas, como lista."""
    return sequence_at("rules", contract.get("rules"),
                       "rules é a lista das conferências sobre o arquivo pronto")


def tables_of(contract: dict) -> list:
    """As tabelas que o contrato publica, ou nenhuma quando a chave não é lista."""
    tables = contract.get("tables") or []
    return tables if isinstance(tables, list) else []


def fields_read_by_rules(contract: dict) -> set[tuple[str, str]]:
    """Os campos que uma regra estruturada lê, por (conjunto, campo)."""
    read: set[tuple[str, str]] = set()

    for rule in rules_of(contract):
        if not isinstance(rule, dict) or not isinstance(rule.get("appliesTo"), str):
            continue

        for block in (rule.get("transform"), rule.get("check")):
            if not isinstance(block, dict):
                continue

            for spec in block.values():
                if isinstance(spec, dict) and isinstance(spec.get("field"), str):
                    read.add((rule["appliesTo"], spec["field"]))

    # Uma regra keepWhen lê campos do próprio conjunto e, num exceeds, os do conjunto
    # somado: a evidência que nenhum template leva existe para essa regra ler.
    for target, condition in _keep_conditions(contract):
        kind, body = next(iter(condition.items())) if len(condition) == 1 else (None, None)
        if not isinstance(body, dict):
            continue
        if kind == "field" and isinstance(body.get("name"), str):
            read.add((target, body["name"]))
        if kind != "exceeds":
            continue
        summed = body.get("set") if isinstance(body.get("set"), str) else None
        match = body.get("match") if isinstance(body.get("match"), dict) else {}
        for summed_field, kept in match.items():
            if isinstance(kept, str):
                read.add((target, kept))
            if summed:
                read.add((summed, str(summed_field)))
        over = body.get("over")
        if isinstance(over, dict) and isinstance(over.get("key"), str):
            read.add((target, over["key"]))
        group_by = body.get("groupBy")
        for name in (group_by if isinstance(group_by, list) else []) + [body.get("sum")]:
            if summed and isinstance(name, str):
                read.add((summed, name))

    return read


def source_of_truth(contract: dict, key: str) -> str | None:
    """O arquivo que o contrato ANUNCIA sob metadata.sourceOfTruth.

    Porta porque `metadata` e `sourceOfTruth` eram encadeados com `.get({}).get()`
    em dois lugares, e esse encadeamento só funciona quando cada degrau é mapeamento:
    `sourceOfTruth: []` levantava AttributeError, e um caminho que não é texto
    chegava inteiro ao operador `/` de Path.
    """
    metadata = contract.get("metadata")
    if not isinstance(metadata, dict):
        return None

    declared = metadata.get("sourceOfTruth")
    if not isinstance(declared, dict):
        return None

    value = declared.get(key)

    return value if isinstance(value, str) and value else None


def child_parent(ds: dict, where: str = "um conjunto") -> str | None:
    """O conjunto de que este pende, quando ele pende de algum.

    Uma porta, e deliberadamente sem dizer quantos leitores ela serve. Escrevi
    "dois" aqui e estava errado; corrigi para "três" e estava errado de novo; eram
    quatro. Todos tomavam `.get("dataset")` na fé de que `childOf` fosse um
    mapeamento, e `childOf: []` estourava em todos.

    Contar de cabeça é o que falha. Um número no comentário envelhece no primeiro
    leitor novo e ainda dá a quem lê a impressão de que alguém conferiu — a porta
    existe para que ninguém precise contar.
    """
    childof = optional_at(where, ds, "childOf")
    if childof is None:
        return None

    if not isinstance(childof, dict):
        return None

    parent = childof.get("dataset")

    return parent if isinstance(parent, str) and parent else None


def required_text(where: str, value: object, requirement: str) -> str | None:
    """Lê um valor que TEM de ser texto, reprovando em vez de estourar.

    A segunda porta guardada deste arquivo, e ela existe pelo mesmo motivo da
    primeira: YAML entrega listas e mapas onde o leitor esperava uma palavra, e
    Python NÃO reclama disso educadamente — `["a"] in {"string"}` levanta
    `unhashable type`, e uma lista usada como chave de dicionário faz o mesmo. O
    resultado é traceback, e ferramenta que estoura com entrada malformada não
    reprova nada.

    Nove lugares deste arquivo assumiam texto: nome de conjunto, nome de campo,
    `type` e `normalize` de campo, nome e `type` de parâmetro, item de
    `allowedMonths`, a própria regra e o `appliesTo` dela. Guardar um por um seria
    escrever a mesma conferência nove vezes e esquecê-la na décima — que é
    literalmente o que aconteceu quando guardei `declared_names` e esqueci o
    `by_name` ao lado.

    Devolve None quando não é texto, e a recusa já foi registrada.
    """
    if isinstance(value, str) and value:
        return value

    fail(f"{where} é {value!r}; {requirement}")

    return None


def optional_at(where: str, node: dict, key: str) -> object:
    """Lê uma construção OPCIONAL, separando ausente de escrita-e-vazia.

    A quarta porta. As três anteriores guardam a FORMA de um valor; esta guarda a
    diferença entre não escrever nada e escrever `chave:` sem nada embaixo — que em
    YAML é `null`, e que `.get(chave)` devolve idêntico a ausente.

    A diferença importa porque as duas vêm de pessoas diferentes. Ausente é o curador
    dizendo "este documento não tem isso". Escrita e vazia é o curador tendo começado
    a escrever e parado: ele declarou `refersTo:` e foi cuidar de outra coisa, e o
    contrato entrou no catálogo com a integridade referencial que ele quis e que
    ninguém confere.

    Nenhum contrato curado usa `null` explícito para dizer "nenhum" — ausência é como
    isso se diz aqui —, então uma chave escrita e vazia é sempre um trabalho pela
    metade, nunca uma escolha.

    Devolve None nos dois casos; a recusa da segunda já foi registrada.
    """
    if key not in node:
        return None

    value = node[key]
    if value is None:
        fail(f"{where}.{key} foi escrita e está vazia; ou declare o que ela diz, ou tire a linha")
        return None

    return value


def mapping_at(where: str, value: object, requirement: str) -> dict | None:
    """Idem para um valor que TEM de ser um mapeamento."""
    if isinstance(value, dict):
        return value

    fail(f"{where} é {value!r}; {requirement}")

    return None


def datasets_of(contract: dict) -> list[dict]:
    """A única porta por onde os conjuntos de um contrato são LIDOS.

    Existe como porta e não como conveniência porque o mesmo defeito entrou duas
    vezes: um leitor que toma `ds["name"]` na fé ESTOURA num contrato que não o tem,
    e uma ferramenta que estoura com entrada malformada não reprova nada. Guardei
    declared_names, esqueci o `by_name` de check_structure, e a suíte de mutação
    encontrou o gêmeo — que é exatamente o que ela existe para fazer.

    Quem DENUNCIA a ausência é check_dataset_shapes, que lê a forma crua e roda
    primeiro. Todo o resto lê por aqui.
    """
    datasets = sequence_at("datasets", contract.get("datasets"),
                           "datasets é a lista dos conjuntos de que o documento é escrito")

    return [ds for ds in datasets if isinstance(ds, dict) and isinstance(ds.get("name"), str) and ds["name"]]


def fields_of(ds: dict) -> list[dict]:
    """Idem para os campos de um conjunto."""
    fields = sequence_at(f"os fields de {ds.get('name', '<sem nome>')!r}", ds.get("fields"),
                         "fields é a lista dos campos do conjunto")

    return [f for f in fields if isinstance(f, dict) and isinstance(f.get("name"), str) and f["name"]]

def declared_names(contract: dict) -> tuple[dict[str, set[str]], set[str]]:
    """Conjuntos e seus campos, mais os parâmetros de geração.

    O que não tem nome é OMITIDO, e não tomado na fé de que exista: quase toda
    conferência abaixo lê por aqui, então um conjunto sem `name` fazia a ferramenta
    ESTOURAR — e uma ferramenta que estoura com entrada malformada não reprova nada.
    Quem denuncia a ausência é check_dataset_shapes, que roda primeiro.
    """
    datasets = {
        ds["name"]: {f["name"] for f in fields_of(ds) if isinstance(f, dict) and f.get("name")}
        for ds in datasets_of(contract)
        if isinstance(ds, dict) and ds.get("name")
    }
    parameters = {
        p["name"]
        for p in parameters_of(contract)
        if isinstance(p, dict) and isinstance(p.get("name"), str) and p["name"]
    }
    return datasets, parameters


def derived_fields(contract: dict) -> dict[tuple[str, str], str]:
    """Os campos DERIVADOS de cada conjunto: (conjunto, campo) -> campo de onde são cortados.

    Um campo com `prefixOf` não vem de origem nenhuma: o motor o corta de outro campo
    da mesma linha. Nenhum binding o mapeia, e o campo de onde ele é cortado conta
    como posicionado sempre que o derivado é.
    """
    out: dict[tuple[str, str], str] = {}
    for ds in datasets_of(contract):
        for field in fields_of(ds):
            if isinstance(field, dict) and isinstance(field.get("prefixOf"), str):
                out[(ds.get("name"), field.get("name"))] = field["prefixOf"]
    return out


def generated_fields(contract: dict) -> set[tuple[str, str]]:
    """Os campos GERADOS de cada conjunto: (conjunto, campo).

    Um campo com `generate` não vem de origem nenhuma: o motor escreve o valor a
    cada geração. Nenhum binding o mapeia, e nenhum binding o deixa pendente.
    """
    return {
        (ds.get("name"), field.get("name"))
        for ds in datasets_of(contract)
        for field in fields_of(ds)
        if isinstance(field, dict) and field.get("generate") is not None
    }


def query_list(binding: dict) -> list[dict]:
    """As consultas de um binding, só as bem formadas.

    UMA porta de leitura, e não uma guarda repetida em cada leitor: três funções
    diferentes liam `binding["queries"]` e eu blindei duas, deixando a terceira
    estourar. Caminho gêmeo esquecido é o defeito que mais se repetiu neste
    validador — a resposta estrutural é não ter caminhos gêmeos.

    Quem precisa REPROVAR a forma malformada faz isso explicitamente
    (check_binding_queries); os demais leitores só querem a lista utilizável.
    """
    raw = binding.get("queries")
    if not isinstance(raw, list):
        return []

    usable = []
    for q in raw:
        if not isinstance(q, dict):
            continue

        # Não basta a CONSULTA ser mapa: um `join` malformado dentro dela chega
        # intacto a quem consome a lista, e produced_columns percorre os joins de uma
        # consulta composta sem agregação. A porta só entrega o que é utilizável de
        # ponta a ponta; quem REPROVA a forma é check_binding_queries, num lugar só.
        join = q.get("join")
        if join is not None and (
            not isinstance(join, list) or any(not isinstance(j, dict) for j in join)
        ):
            continue

        usable.append(q)

    return usable


def check_template(doc_dir: Path, contract: dict) -> None:
    """A salvaguarda: template e contrato não podem divergir.

    Um campo que o template posiciona e o contrato não declara pede um dado que
    ninguém definiu, e o cliente não tem onde amarrá-lo — a célula sai vazia num
    arquivo que parece completo. O caminho inverso é mais brando: um campo
    declarado que nenhum template usa é provavelmente contrato adiantado, então
    avisa em vez de reprovar. `x._plain.campo` é lido como o campo `campo`: o valor sem
    a formatação que o contrato declara.
    """
    template = doc_dir / "template.tpl"
    if not template.exists():
        fail(f"{doc_dir.relative_to(ROOT)}: falta template.tpl")
        return

    body = template.read_text(encoding="utf-8")
    body = re.sub(r"\{#.*?#\}", "", body, flags=re.DOTALL)  # comentários não contam
    datasets, parameters = declared_names(contract)
    children = {
        ds["name"]: child_parent(ds)
        for ds in datasets_of(contract)
        if child_parent(ds) is not None
    }
    # Multimapa, não dict: `dict(findall(...))` guardaria só a ÚLTIMA ocorrência de
    # cada nome de iterador, e dois `for r in ...` em blocos irmãos — comum — passariam
    # a resolver ambos pelo último iterável, aprovando ou reprovando a referência
    # errada em silêncio.
    loops: dict[str, list[str]] = {}
    for head, iterable in re.findall(r"\{%-?\s*for\s+(\w+)\s+in\s+([\w.]+)", body):
        loops.setdefault(head, []).append(iterable)

    def dataset_of(head: str, depth: int = 0) -> str | None:
        """Resolve um iterador até o conjunto que ele percorre.

        Um conjunto childOf é alcançado como lista aninhada na linha do pai
        (`{% for d in r.operacoesDiarias %}`), então o iterável pode ser
        `<iterador-pai>.<conjunto-filho>` — e o filho só é legítimo se o contrato
        declara exatamente essa filiação. Um `.filho` sobre o pai errado é um
        conjunto que o render nunca vai popular, e a seção sai vazia num arquivo
        que parece completo.
        """
        if depth > 8 or head not in loops:
            return head if head in datasets else None

        # Um nome de iterador pode ser reusado; aceita se QUALQUER um dos iteráveis
        # resolver, para não reprovar um template legítimo por homonímia.
        for iterable in loops[head]:
            if "." not in iterable:
                if iterable in datasets:
                    return iterable
                continue

            parent_iter, child = iterable.split(".", 1)
            parent_ds = dataset_of(parent_iter, depth + 1)

            if child in children and children[child] == parent_ds:
                return child

        return None

    # `linha._plain.campo` é o mesmo campo, sem a marca que o motor põe no valor formatado
    # (contract.PlainKey). O motor tira o `_plain` só logo depois de um conjunto que ele
    # resolveu (document-reads.go, resolveRead), com `system` já posto de lado; em outro
    # lugar o render não tem `_plain`, e a leitura continua recusada como qualquer nome
    # que o contrato não declara.
    def read_plain(match: re.Match) -> str:
        head = match.group(1)
        if head == "system" or dataset_of(head) is None:
            return match.group(0)
        return f"{head}."

    body = re.sub(r"(?<![\w.])([A-Za-z_]\w*)\._plain\.(?=[A-Za-z_])", read_plain, body)

    refs = set(re.findall(r"\{\{\s*([A-Za-z_]\w*)\.(\w+)", body))

    # Um campo também é posicionado DENTRO de uma expressão: argumento de macro
    # (`{{ ascii(t.nome) }}`), condição (`{% if t.dataFim %}`) ou `with`. Só o começo
    # do `{{` contava, e o campo posto assim aparecia como "nenhum template o
    # posiciona" — e um nome trocado ali passava calado. Strings saem antes (um
    # `"a.b"` não é campo), e a tag `for` só liga nomes (o iterável é conjunto, não
    # campo). Numa tag `{% %}` uma cabeça que não é laço sobre conjunto (forloop, um
    # nome do `with`) é ignorada; num `{{ }}` ela é conferida como sempre.
    tag_refs: set[tuple[str, str]] = set()
    for opener, inner in re.findall(r"(\{\{|\{%)-?(.*?)-?(?:\}\}|%\})", body, flags=re.DOTALL):
        expr = re.sub(r"\"[^\"]*\"|'[^']*'", "", inner)
        if opener == "{%" and re.match(r"\s*(for|endfor|macro|endmacro)\b", expr):
            continue
        for head, field in re.findall(r"(?<![\w.])([A-Za-z_]\w*)\.([A-Za-z_]\w*)", expr):
            if head in ("forloop", "parentloop"):
                continue
            if opener == "{{":
                refs.add((head, field))
            else:
                tag_refs.add((head, field))
    for head, field in tag_refs - refs:
        # `{% if Op.Venc %}` pergunta se o conjunto filho tem linha: Venc é conjunto,
        # não campo de Op.
        if head != "system" and field not in datasets and dataset_of(head) is not None:
            refs.add((head, field))

    # As pontas de um período (`span`) chegam ao template como
    # system.periods.<parâmetro>.start/.end (o motor publica `periods` em `system`, e
    # por isso o nome é reservado). Só um parâmetro que declara span tem período: um
    # outro, ou uma ponta que não é start nem end, imprime vazio num arquivo que parece
    # completo.
    spans = span_parameters(contract)
    for name, edge in sorted(set(re.findall(r"system\.periods\b(?:\.(\w+))?(?:\.(\w+))?", body))):
        if name not in spans:
            fail(
                f"{doc_dir.relative_to(ROOT)}: template lê system.periods.{name}"
                f"{'.' + edge if edge else ''}, e '{name}' não é um parâmetro que declara span; "
                f"o motor só publica o período de um month com span "
                f"({', '.join(sorted(spans)) or 'nenhum neste contrato'})"
            )
        elif edge not in ("start", "end"):
            fail(
                f"{doc_dir.relative_to(ROOT)}: template lê system.periods.{name}"
                f"{'.' + edge if edge else ''}; de um período o template lê só .start e .end"
            )

    placed: set[tuple[str, str]] = set()
    for head, field in sorted(refs):
        if head == "system" and field == "periods" and spans:
            continue
        if head == "system":
            if field not in parameters:
                fail(
                    f"{doc_dir.relative_to(ROOT)}: template usa system.{field}, "
                    f"que o contrato não declara em parameters"
                )
            continue

        dataset = dataset_of(head)
        if dataset is None:
            fail(
                f"{doc_dir.relative_to(ROOT)}: template lê {head}.{field}, e "
                f"'{head}' não resolve para nenhum conjunto do contrato "
                f"(loop aninhado só alcança um conjunto childOf do pai certo)"
            )
            continue

        if field not in datasets[dataset]:
            fail(
                f"{doc_dir.relative_to(ROOT)}: template usa {dataset}.{field}, "
                f"que o contrato não declara"
            )
            continue

        placed.add((dataset, field))

    # O campo de onde um derivado é cortado está no arquivo através dele.
    for (dataset, field), source in derived_fields(contract).items():
        if (dataset, field) in placed:
            placed.add((dataset, source))

    # Um campo que existe para uma regra conferir não vai ao arquivo.
    for dataset, field in fields_read_by_rules(contract):
        placed.add((dataset, field))

    # Nem o de um conjunto que só um aviso lê: o grão conta as linhas, e o `show` as lista.
    for dataset, field in fields_read_by_warnings(contract):
        placed.add((dataset, field))

    for dataset, fields in datasets.items():
        for field in sorted(fields):
            if (dataset, field) not in placed:
                warn(
                    f"{doc_dir.relative_to(ROOT)}: {dataset}.{field} é declarado no "
                    f"contrato e nenhum template o posiciona"
                )


def check_formatting_not_duplicated(doc_dir: Path) -> None:
    """Formato é propriedade do campo, então mora no contrato — nunca nos dois.

    A mesma decisão em dois lugares pode divergir, e não existe árbitro para dizer
    qual vence: o arquivo sai errado com as duas conferências passando.
    """
    template = doc_dir / "template.tpl"
    if not template.exists():
        return

    body = re.sub(r"\{#.*?#\}", "", template.read_text(encoding="utf-8"), flags=re.DOTALL)

    for filter_name in ("decimal", "cosif_signed", "strip_zeros", "floatformat"):
        if re.search(rf"\|\s*{filter_name}\b", body):
            fail(
                f"{doc_dir.relative_to(ROOT)}: template aplica |{filter_name}. "
                f"Formato e sinal são propriedades do campo e pertencem ao "
                f"contrato; o template apenas posiciona"
            )


EXTRACTION_KEYS = {
    "aggregation": "agregação depende da forma da origem",
    "aggregate": "agregação depende da forma da origem",
    "measure": "medida é cálculo sobre a origem",
    "accumulation": "acumulação depende do que a origem entrega",
    "accumulate": "acumulação depende do que a origem entrega",
    "statedIn": "reexpressão é transformação sobre a origem",
    "dataSource": "fonte de dados é do cliente",
    "table": "tabela é do cliente",
    "column": "coluna é do cliente",
    "signColumn": "a coluna de sinal é do cliente",
}


def check_no_extraction_in_contract(doc_dir: Path, contract: dict) -> None:
    """Regra de EXTRAÇÃO não pode voltar para o contrato.

    O teste que separa as duas: a resposta muda de cliente para cliente? Se muda,
    é binding. Um cliente que já mantém tabela de saldos por rubrica não acumula
    nada — lê — e o contrato dos dois é o mesmo. Uma regra de extração aqui
    congelaria a forma da origem de UM cliente dentro de um arquivo que serve
    todos, e o próximo cliente com origem diferente não teria como usar o
    documento.
    """

    def walk(node, path: str) -> None:
        if isinstance(node, dict):
            for key, value in node.items():
                # As regras e as tabelas são o vocabulário do PRÓPRIO contrato: uma
                # regra cita a `table` que o contrato publica, não uma do cliente.
                if not path and key in ("rules", "tables"):
                    continue
                if key in EXTRACTION_KEYS:
                    fail(
                        f"{doc_dir.relative_to(ROOT)}: contrato usa '{key}' em "
                        f"{path or '<raiz>'} — {EXTRACTION_KEYS[key]}, então "
                        f"pertence ao binding"
                    )
                walk(value, f"{path}.{key}" if path else key)
        elif isinstance(node, list):
            for index, item in enumerate(node):
                walk(item, f"{path}[{index}]")

    walk(contract, "")


def check_binding_example(doc_dir: Path, contract: dict) -> None:
    """O exemplo de binding tem de resolver todo campo que o contrato declara.

    Ele orienta o cliente, então um exemplo incompleto ensina errado. Também
    confere que campo resolvido por consulta nomeia uma consulta que existe: um
    nome trocado renderiza célula vazia num arquivo que parece completo.

    Um `binding.<nome>.example.yaml` ao lado é outro mapeamento inteiro do mesmo
    documento, que o cliente de outra pilha de fontes aplica no lugar do de
    referência (o da receita JD do SIMBA): passa pelas mesmas conferências, e as
    mensagens dele nomeiam o arquivo. Só a falta do `binding.example.yaml` avisa.
    """
    example = doc_dir / "binding.example.yaml"
    if not example.exists():
        warn(f"{doc_dir.relative_to(ROOT)}: sem binding.example.yaml para orientar o cliente")
    else:
        _check_binding_file(doc_dir, contract, example)

    for other in sorted(doc_dir.glob("binding.*.example.yaml")):
        _check_binding_file(other, contract, other)


def _check_binding_file(doc_dir: Path, contract: dict, example: Path) -> None:
    """As conferências de um binding de exemplo. `doc_dir` é para onde as mensagens
    apontam: a pasta do documento no `binding.example.yaml` (as mensagens de sempre),
    o próprio arquivo num `binding.<nome>.example.yaml`."""
    label = example.name.removesuffix(".yaml")
    binding = load(example)
    if not isinstance(binding, dict):
        fail(f"{doc_dir.relative_to(ROOT)}: {label} não é um mapa YAML na raiz")
        return
    _when_blank_as_written(example, binding)
    if not isinstance(binding, dict):
        fail(f"{doc_dir.relative_to(ROOT)}: binding.example não é um mapeamento")
        return

    # A forma de `datasets` antes de qualquer leitor: um mapa do nome do conjunto ao
    # mapeamento dele. Normalizada aqui, para os leitores abaixo não estourarem.
    if binding.get("datasets") is not None and not isinstance(binding.get("datasets"), dict):
        fail(f"{doc_dir.relative_to(ROOT)}: `datasets` do binding é {binding.get('datasets')!r}; "
             f"é um mapa do nome de cada conjunto ao mapeamento dele")
    if not isinstance(binding.get("datasets"), dict):
        binding["datasets"] = {}

    if binding.get("contract") != contract.get("metadata", {}).get("id"):
        fail(
            f"{doc_dir.relative_to(ROOT)}: {label} aponta para "
            f"'{binding.get('contract')}', não para este contrato"
        )

    _check_contract_version(doc_dir, contract, binding, label)

    multiple = multiple_parameters(contract)

    check_binding_queries(doc_dir, binding)
    _check_query_joins(doc_dir, binding)
    # Só compõe o YAML de novo quando alguma consulta declara having (nenhum documento real declara).
    queries_written = binding.get("queries")
    declares_having = isinstance(queries_written, list) and any(
        isinstance(q, dict) and "having" in q for q in queries_written)
    written = _having_as_written(example) if declares_having else {}
    _check_unexecuted_constructs(doc_dir, contract, binding, written)
    check_parent_match(doc_dir, contract, binding)
    check_column_survival(doc_dir, binding)
    _check_additional_source_fields(doc_dir, binding)
    _check_additional_source_origins(doc_dir, contract, binding)
    _check_span_edges(doc_dir, contract, binding)
    _check_filter_values(doc_dir, contract, binding)
    _check_row_calendar(doc_dir, contract, binding)
    _check_civil_dates(doc_dir, contract, binding)
    _check_running(doc_dir, contract, binding)
    partitioned = _check_partition(doc_dir, contract, binding)
    _check_narrow_by(doc_dir, contract, binding, partitioned)
    if partitioned:
        _check_partitioned_reads(doc_dir, contract, binding)
    raw_rows = _raw_rows(example)

    queries = {q.get("name") for q in query_list(binding) if isinstance(q.get("name"), str)}
    declared, _ = declared_names(contract)
    bound = binding.get("datasets", {})

    # Um campo OBRIGATÓRIO resolvido por `manual` sem valor é um regulatório saindo a
    # que faltam dados obrigatórios. A regra tem de ser EXECUTÁVEL: dizer em
    # comentário que "o motor deve bloquear" não bloqueia nada — era o que este
    # repositório fazia.
    #
    # Um binding pode declarar-se `generatable: false` — o caso de um exemplo que
    # exercita o formato antes de a fonte existir. Aí a incompletude tem de ser
    # ENUMERADA (incompleteFields) e justificada (incompleteReason). Sem essa
    # declaração, manual pendente em campo obrigatório REPROVA.
    required_by_dataset = {
        ds["name"]: {f["name"] for f in fields_of(ds) if f.get("required") is True}
        for ds in datasets_of(contract)
    }
    contract_row_sets = {ds["name"]: ds.get("rowSet") for ds in datasets_of(contract)}
    generatable = binding.get("generatable", True)
    zone = _document_zone(contract)

    # Um override só LIMPA a pendência se trouxer VALOR. Aceitar
    # `manualOverrides: [{field: x}]` sem valor reabria exatamente o furo que a regra
    # de manual pendente fechou, uma camada abaixo: o campo saía de `blocking` e o
    # arquivo seguia sem o dado obrigatório.
    overrides: set[str] = set()
    raw_overrides = binding.get("manualOverrides") or []
    if not isinstance(raw_overrides, list):
        fail(f"{doc_dir.relative_to(ROOT)}: `manualOverrides` não é uma lista")
        raw_overrides = []
    for i, override in enumerate(raw_overrides):
        if not isinstance(override, dict):
            fail(f"{doc_dir.relative_to(ROOT)}: manualOverrides[{i}] não é um mapa")
            continue

        field_ref = override.get("field")
        if not isinstance(field_ref, str) or not field_ref.strip():
            fail(f"{doc_dir.relative_to(ROOT)}: manualOverrides[{i}] não nomeia um `field`")
            continue

        value = override.get("value")
        if value is None or (isinstance(value, str) and not value.strip()):
            fail(
                f"{doc_dir.relative_to(ROOT)}: manualOverrides de '{field_ref}' não traz "
                f"`value` — um override sem valor não preenche o campo e não pode "
                f"dispensar a pendência"
            )
            continue

        overrides.add(field_ref)

    # incompleteFields tem de ser lista de nomes: um aninhamento acidental
    # (`[[campo]]`) fazia set() estourar em vez de reprovar.
    raw_incomplete = binding.get("incompleteFields") or []
    declared_incomplete: set[str] = set()
    if not isinstance(raw_incomplete, list):
        fail(f"{doc_dir.relative_to(ROOT)}: `incompleteFields` não é uma lista")
    else:
        for i, item in enumerate(raw_incomplete):
            if not isinstance(item, str) or not item.strip():
                fail(
                    f"{doc_dir.relative_to(ROOT)}: incompleteFields[{i}] não é um nome de "
                    f"campo: {item!r}"
                )
                continue
            declared_incomplete.add(item)

    pending: set[str] = set()
    client_fills: set[str] = set()
    lists: dict[str, list[str]] = {}
    by_name = {d["name"]: d for d in datasets_of(contract) if isinstance(d, dict) and isinstance(d.get("name"), str)}

    if generatable is False and not binding.get("incompleteReason"):
        fail(
            f"{doc_dir.relative_to(ROOT)}: binding declara generatable: false sem "
            f"`incompleteReason` — a incompletude precisa ser justificada"
        )

    for dataset, fields in declared.items():
        entry = bound.get(dataset)
        if entry is None:
            fail(f"{doc_dir.relative_to(ROOT)}: {label} não resolve o conjunto '{dataset}'")
            continue
        if not isinstance(entry, dict):
            fail(f"{doc_dir.relative_to(ROOT)}: o conjunto '{dataset}' do binding é {entry!r}; "
                 f"é um mapa de onde vêm as linhas e os campos")
            continue

        # `emptyReason`: o conjunto não tem linha, de propósito, e o texto diz por
        # quê — o NIF no exterior de uma declarante que não o tem. Só num conjunto
        # que pode ficar vazio, e sozinho: com uma origem ao lado, nada diria qual vale.
        if isinstance(entry, dict) and "emptyReason" in entry:
            _check_empty_set(doc_dir, dataset, entry, by_name.get(dataset, {}))
            _check_children_of_empty_set(doc_dir, dataset, bound, by_name)
            continue

        # `rows`: o cliente escreve as linhas do conjunto à mão, uma a uma, e
        # `rows: []` com `pendingReason` enquanto não as escreveu. Num conjunto
        # nonEmpty ou emptyOnlyWhenDeclared a pendência é do cliente preencher, como a lista
        # manual; sem motivo, `rows: []` num emptyOnlyWhenDeclared é recusado (o vazio se
        # declara com `emptyReason`).
        if isinstance(entry, dict) and "rows" in entry:
            if _check_manual_rows(doc_dir, contract, dataset, entry, bound, by_name, raw_rows.get(dataset)):
                client_fills.add(dataset)
            continue

        if isinstance(entry, dict) and "pendingReason" in entry:
            fail(f"{doc_dir.relative_to(ROOT)}: o conjunto '{dataset}' declara pendingReason e não escreve "
                 f"linhas; o pendingReason de um conjunto diz por que as linhas escritas à mão ainda não "
                 f"estão lá, então vai ao lado de `rows: []`")

        raw_from = entry.get("from")
        if raw_from is not None and not isinstance(raw_from, dict):
            fail(
                f"{doc_dir.relative_to(ROOT)}: o `from` do conjunto '{dataset}' não é um "
                f"mapa: {raw_from!r}"
            )
            raw_from = None

        source = (raw_from or {}).get("query")
        if source is not None and not isinstance(source, str):
            fail(
                f"{doc_dir.relative_to(ROOT)}: conjunto '{dataset}' vem da consulta "
                f"{source!r}, que não é um nome"
            )
            source = None
        if source is not None and source not in queries:
            fail(
                f"{doc_dir.relative_to(ROOT)}: conjunto '{dataset}' vem da consulta "
                f"'{source}', que não está declarada em queries"
            )

        resolved = entry.get("fields")
        if resolved is not None and not isinstance(resolved, dict):
            fail(f"{doc_dir.relative_to(ROOT)}: os `fields` do conjunto '{dataset}' são {resolved!r}; "
                 f"são um mapa de cada campo à origem dele")
        if not isinstance(resolved, dict):
            resolved = {}
        derived = derived_fields(contract)
        generated = generated_fields(contract)
        marks = mark_fields(contract)
        for field in sorted(fields):
            spec = resolved.get(field)
            if (dataset, field) in generated:
                # Escrito pelo motor a cada geração: o motor recusaria um binding
                # que o mapeasse. Pela PRESENÇA da chave, como no derivado.
                if isinstance(resolved, dict) and field in resolved:
                    fail(
                        f"{doc_dir.relative_to(ROOT)}: {label} mapeia {dataset}.{field}, que o "
                        f"motor gera (generate); tire o campo do binding"
                    )
                continue
            if (dataset, field) in marks:
                # A marca é escrita pelo motor da comparação com a entrega aceita.
                if isinstance(resolved, dict) and field in resolved:
                    fail(
                        f"{doc_dir.relative_to(ROOT)}: {label} mapeia {dataset}.{field}, que o "
                        f"motor escreve da comparação com a entrega aceita (change); tire o campo do binding"
                    )
                continue
            if (dataset, field) in derived:
                # Calculado pelo motor a partir de outro campo: o binding mapeia a
                # ORIGEM, nunca o derivado — o motor recusaria o binding. Pela
                # PRESENÇA da chave: `cnpj8:` sem valor também é um mapeamento.
                if isinstance(resolved, dict) and field in resolved:
                    fail(
                        f"{doc_dir.relative_to(ROOT)}: {label} mapeia {dataset}.{field}, que o "
                        f"contrato deriva de '{derived[(dataset, field)]}' (prefixOf); mapeie a origem"
                    )
                continue
            if spec is None:
                # Um campo INCONDICIONALMENTE obrigatório sem origem é erro: toda
                # geração falharia. Um condicional/opcional pode legitimamente não se
                # resolver quando o binding torna a condição impossível (marca com
                # terminalProprio fixo em 0) — mas fica em aviso, para o exemplo ser
                # omisso por decisão e não por esquecimento.
                if field in required_by_dataset.get(dataset, set()):
                    fail(f"{doc_dir.relative_to(ROOT)}: {label} não resolve {dataset}.{field}, que é obrigatório incondicional")
                else:
                    warn(f"{doc_dir.relative_to(ROOT)}: {label} não resolve o condicional {dataset}.{field} — confirme que a condição nunca vale neste binding")
                continue

            declared_field = next((f for f in fields_of(by_name.get(dataset, {}))
                                   if isinstance(f, dict) and f.get("name") == field), None)
            origin = _check_field_origin(f"{doc_dir.relative_to(ROOT)}: {dataset}.{field}", dataset, field, spec,
                                         declared_field, zone, multiple, bool(contract_row_sets.get(dataset)))
            if origin.listed:
                # Uma LISTA: uma linha por valor, num conjunto pendurado num singleton.
                # Pendente, ela é do cliente preencher UMA vez no mapeamento (o
                # rascunho sai com a pendência até lá) — ver o campo manual abaixo.
                lists.setdefault(dataset, []).append(field)
                _check_list(doc_dir, contract, dataset, field, spec, entry)
            if field in required_by_dataset.get(dataset, set()):
                if origin.manual_case:
                    pending.add(f"{dataset}.{field}")
                if origin.manual_direct:
                    client_fills.add(f"{dataset}.{field}")

    for dataset, names in sorted(lists.items()):
        if len(names) > 1:
            fail(f"{doc_dir.relative_to(ROOT)}: {dataset} tem duas listas ({', '.join(sorted(names))}); "
                 f"nada diz qual valor de uma vai com qual da outra")

    _verdict_on_pending(doc_dir, generatable, declared_incomplete, overrides, pending, client_fills)


# O que uma origem de valor pode carregar (sourceKeys do motor, load-datasets.go). O campo ainda
# aceita `byRowClass`, e o caso de classe `when`; o motor recusa qualquer outra chave, e aceitá-la
# aqui era um binding que passava no CI e parava na instalação.
SOURCE_KEYS = {"from", "column", "query", "value", "values", "parameter", "pendingReason", "civilDate",
               "whenBlank"}


def _check_source_keys(where: str, spec: dict, extra: str) -> None:
    """Uma origem só carrega as chaves que o motor lê (readField e readRowClasses: RefuseUnknownKeys)."""
    allowed = SOURCE_KEYS | {extra}
    for key in sorted((str(k) for k in spec if k not in allowed), key=str):
        fail(f"{where} declara '{key}', que a origem de um campo não tem; ela declara {', '.join(sorted(allowed))}")


def _check_when_blank(where: str, spec: dict, declared: dict | None = None, target: str = "",
                      zone: str | None = None) -> None:
    """O `whenBlank` de uma origem, com as regras que o motor aplica ao carregar o binding.

    Espelha readWhenBlank e requireWhatABlankMarkerNeeds: o marcador é o texto escrito no lugar do
    valor que a consulta deixa vazio, então escrito ele tem de ser um texto que diga algo (o motor
    apara), só vale num valor lido de consulta, e não ao lado de `pendingReason`, que diz que o
    vazio abre uma lacuna para a pessoa preencher. Um nulo (`whenBlank:` sem valor) o motor lê
    como não escrito. É o mesmo leitor do campo e do caso de byRowClass.

    O marcador é escrito na linha como foi digitado, então o campo do contrato o confere como confere
    qualquer valor escrito no mapeamento (refuseBlankMarkersTheFieldRefuses e Populator.CheckMarker): o
    motor o recusa ao salvar o mapeamento, e não na primeira geração que encontra um vazio.

    Um marcador escrito como número ou booleano (`whenBlank: 0`) o motor lê pelo texto escrito, e é esse
    texto que se confere (ver _when_blank_as_written).

    `zone` é o `metadata.timezone` do contrato: num campo `date` o motor troca um instante RFC 3339 pelo dia dele
    nesse fuso antes de julgar o texto (Populator.civilDay, em writeField), e o marcador é julgado depois da troca.
    """
    marker = spec.get("whenBlank")
    if marker is None:
        return

    if isinstance(marker, (dict, list)):
        fail(f"{where}.whenBlank é {marker!r}; é um texto")
        return
    if str(marker).strip() == "":
        fail(f"{where}.whenBlank está vazio, então não escreve nada no lugar do vazio e não avisa; "
             f"escreva o texto que o representa")
        return

    how = spec.get("from")
    if isinstance(how, str) and how != "query":
        fail(f"{where}.whenBlank está num campo que vem de {how!r}; só um valor lido de consulta pode vir vazio "
             f"para uma linha")
    reason = spec.get("pendingReason")
    if reason is not None and not isinstance(reason, (dict, list)) and str(reason) != "":
        fail(f"{where}.whenBlank está ao lado de pendingReason; um vazio não abre uma lacuna para a pessoa e é "
             f"escrito como valor ao mesmo tempo, fique com um")

    # O texto escrito no YAML: _when_blank_as_written troca o número ou o booleano que o YAML leu (`true`,
    # `0`, `0.50`) pelo texto como foi digitado, que é o que o motor lê. Sem o nó (um alias), o escalar lido.
    text = marker if isinstance(marker, str) else _scalar_text(marker)
    if text is not None and declared is not None:
        # Como Populator.CheckMarker: o marcador passa pelo `normalize` e pelas conferências do campo, e num
        # campo obrigatório não pode sobrar nada (um "-" sob `normalize: digits` deixaria a posição vazia).
        # O dígito verificador e o declarante ficam para o motor, como nos valores do mapeamento.
        judged = _civil_day(declared, text, zone)
        refusal = _constant_refusal(declared, judged, normalized=True)
        if refusal is not None:
            fail(f"{where}.whenBlank escreve '{text}', que o campo '{target}' recusa: {refusal}")
        elif declared.get("required") is True and _normalized_text(declared, judged) == "":
            fail(f"{where}.whenBlank escreve '{text}', que o campo '{target}' recusa: o campo é obrigatório e o "
                 f"marcador não deixa nada depois do normalize; um marcador do vazio tem de deixar um valor que "
                 f"o arquivo leve, ou a posição sai vazia")


class _FieldOrigin(NamedTuple):
    """O que a conferência da origem de um campo deixa para quem a chamou decidir.

    `listed`: a origem é uma lista (`values`), que o conjunto confere à parte. `manual_case`: algum caso de
    byRowClass é manual sem valor. `manual_direct`: a origem é manual sem valor, e é o cliente quem o preenche.
    """

    listed: bool = False
    manual_case: bool = False
    manual_direct: bool = False


def _check_field_origin(at: str, dataset: str, field: str, spec: object, declared_field: dict | None,
                        zone: str | None, multiple: set[str], dataset_has_row_set: bool) -> _FieldOrigin:
    """A origem de UM campo do mapeamento, como o motor a lê (readField, readRowClasses, readFieldSource).

    O motor lê toda fonte de um conjunto, a própria e cada `also`, pelo mesmo leitor (everySource); aqui a conferência
    é uma só e roda uma vez por fonte, com `at` dizendo de qual (`conjunto.campo` ou `conjunto.also[1].campo`).
    O que depende só do mapeamento do conjunto (o campo que o motor gera ou deriva, o obrigatório sem origem, a
    lista, a pendência que bloqueia a aprovação) fica com quem chama.
    """
    valid = {"query", "constant", "parameter", "manual", "rowSet"}
    target = f"{dataset}.{field}"

    if not isinstance(spec, dict):
        fail(f"{at} é {spec!r}; a origem de um campo é um mapa com `from` (ou `byRowClass`)")
        return _FieldOrigin()

    # byRowClass: um campo cuja origem depende da CLASSE da linha (no 4111, o
    # saldoDia vem da consulta para estoque e é manual para fluxo). Cada caso
    # é uma origem própria, e todo caso precisa declarar `when` e um `from`
    # válido — assim nenhuma linha fica sem origem em silêncio, que é
    # justamente como um regulatório sai a que faltam contas obrigatórias.
    cases = spec.get("byRowClass")
    _check_source_keys(at, spec, "byRowClass")
    if isinstance(cases, list):
        manual_case = False
        if not cases:
            fail(f"{at}.byRowClass está vazio")
        for i, case in enumerate(cases):
            where = f"{at}.byRowClass[{i}]"
            if not isinstance(case, dict):
                fail(f"{where} é {case!r}; um caso é um mapa com `when` e `from`")
                continue
            _check_source_keys(where, case, "when")
            _check_when_blank(where, case, declared_field, target, zone)
            if "values" not in case:
                _check_constant_has_value(where, case)
            if not case.get("when"):
                fail(f"{where} sem `when`")
            if not (isinstance(case.get("from"), str) and case.get("from") in valid):
                fail(f"{where} resolve por {case.get('from')!r}; use {', '.join(sorted(valid))}")
            if case.get("from") == "parameter":
                _check_field_parameter(where, case.get("parameter"), multiple)
            # A MESMA precondição do caminho direto: `rowSet` só significa
            # algo se o conjunto declarar rowSet no contrato. Aplicá-la num
            # caminho e não no outro é o furo de sempre — a origem existe em
            # dois lugares, a conferência tem de existir nos dois.
            if case.get("from") == "rowSet" and not dataset_has_row_set:
                fail(f"{where} resolve por rowSet, mas o contrato não declara rowSet no conjunto '{dataset}'")
            if "values" in case:
                fail(f"{where} escreve `values`; uma lista preenche as linhas de um conjunto, e um "
                     f"caso de classe responde uma linha de conjunto fechado")
            if case.get("from") == "manual" and case.get("value") is None:
                if not pending_reason(case):
                    fail(f"{where} é manual sem valor e sem `pendingReason`{_reason_shape(case)}")
                manual_case = True
        return _FieldOrigin(manual_case=manual_case)

    how = spec.get("from")
    # rowSet: o valor da linha vem do conjunto fechado que o catálogo
    # declara (contas.yaml), não da consulta — é a origem própria de um
    # documento cujo conjunto de linhas é do catálogo e não do cliente.
    if not (isinstance(how, str) and how in valid):
        fail(f"{at} resolve por {how!r}; use query, constant, parameter, manual, rowSet ou byRowClass")

    _check_when_blank(at, spec, declared_field, target, zone)

    # Mesma conferência do caso de classe acima: a origem existe nos dois caminhos.
    if how == "parameter":
        _check_field_parameter(at, spec.get("parameter"), multiple)

    # `rowSet` só significa algo se o CONJUNTO declarar rowSet no contrato:
    # aceitar o nome da origem sem conferir a precondição deixa o campo
    # apontando para um conjunto de linhas que não existe.
    if how == "rowSet" and not dataset_has_row_set:
        fail(f"{at} resolve por rowSet, mas o contrato não declara rowSet no conjunto '{dataset}'")

    if "values" in spec:
        return _FieldOrigin(listed=True)

    _check_constant_has_value(at, spec)

    # Um campo `manual` sem valor e com `pendingReason` é o que o CLIENTE
    # preenche uma vez no mapeamento — o que a fonte não tem (o ambiente de
    # destino, a situação no CRS). Não bloqueia: o motor gera o rascunho com a
    # pendência, e uma pendência obrigatória impede aprovar e baixar até o
    # cliente preencher. O que bloqueia é o `manual` dentro de `byRowClass`
    # (acima): ele não é um valor que o cliente digita uma vez, e o motor nem o
    # leva ao recomeçar da referência.
    if how == "manual" and spec.get("value") is None:
        if not pending_reason(spec):
            fail(f"{at} é manual sem valor e sem `pendingReason`{_reason_shape(spec)}")
        return _FieldOrigin(manual_direct=True)

    return _FieldOrigin()


def _check_constant_has_value(where: str, spec: dict) -> None:
    """Uma constante tem valor: sem ele não escreve nada e não avisa (requireWhatTheOriginNeeds).

    O motor lê `value` como texto, e o ausente, o nulo e o `""` são o mesmo vazio dele; um texto só
    de espaços ele aceita, e aqui também. A lista de valores (`values`) tem a conferência própria.
    """
    if spec.get("from") != "constant":
        return
    value = spec.get("value")
    if value is None or value == "":
        fail(f"{where} é uma constante sem valor, então não escreveria nada e não avisaria")


# Um instante RFC 3339 como o time.Parse(time.RFC3339) do Go o lê: a fração de segundo é opcional (com ponto ou vírgula), e o fuso é Z ou +hh:mm.
RFC3339_INSTANT = re.compile(
    r"([0-9]{4}-[0-9]{2}-[0-9]{2})T([01][0-9]|2[0-3]):([0-5][0-9]):([0-5][0-9])([.,][0-9]+)?(Z|[+-][0-9]{2}:[0-9]{2})")


def _document_zone(contract: dict) -> str | None:
    """O `metadata.timezone` do contrato, ou None quando ele não declara um."""
    metadata = contract.get("metadata")
    zone = metadata.get("timezone") if isinstance(metadata, dict) else None
    return zone if isinstance(zone, str) and zone else None


def _civil_day(field: dict, text: str, zone: str | None) -> str:
    """O texto que o motor julga num campo `date`: o dia do fuso do documento quando o valor é um instante.

    Espelha Populator.civilDay: só um campo `date` de um contrato com fuso troca um instante RFC 3339 pelo dia
    dele naquele fuso; todo outro texto (um dia, um texto qualquer, o instante sem fuso) segue como veio, para a
    conferência do tipo julgar. Sem o banco de fusos da máquina (zoneinfo) vale o dia escrito no instante.
    """
    if field.get("type") != "date" or zone is None:
        return text
    found = RFC3339_INSTANT.fullmatch(text)
    if found is None:
        return text
    day, hour, minute, second, fraction, offset = found.groups()
    micro = ((fraction or ".")[1:] + "000000")[:6]
    try:
        instant = datetime.datetime.fromisoformat(
            f"{day}T{hour}:{minute}:{second}.{micro}{'+00:00' if offset == 'Z' else offset}")
    except ValueError:
        return text
    try:
        import zoneinfo

        return instant.astimezone(zoneinfo.ZoneInfo(zone)).date().isoformat()
    except (ImportError, KeyError, ValueError, OSError):
        return day


def _check_additional_source_origins(doc_dir: Path, contract: dict, binding: dict) -> None:
    """A origem de cada campo de uma fonte adicional (`also`) é conferida como a do mapeamento do conjunto.

    O motor lê cada `also` pelo mesmo leitor do conjunto (readFields, readFieldSource) e confere o marcador de todas
    as fontes (refuseBlankMarkersTheFieldRefuses, sobre everySource). A conferência por campo é a mesma
    (_check_field_origin) e roda uma vez por fonte; o que só vale para o mapeamento do próprio conjunto fica em
    _check_binding_file. Conferida só no mapeamento do conjunto, uma origem ruim numa fonte adicional passava no
    validador e o motor recusava o documento publicado.
    """
    declared = {d["name"]: {f["name"]: f for f in fields_of(d) if isinstance(f, dict) and isinstance(f.get("name"), str)}
                for d in datasets_of(contract) if isinstance(d, dict) and isinstance(d.get("name"), str)}
    row_sets = {d["name"]: d.get("rowSet") for d in datasets_of(contract)
                if isinstance(d, dict) and isinstance(d.get("name"), str)}
    zone = _document_zone(contract)
    multiple = multiple_parameters(contract)
    datasets = binding.get("datasets")
    for name, entry in (datasets if isinstance(datasets, dict) else {}).items():
        for position, source in enumerate(_sources(entry)):
            if position == 0:
                continue  # o mapeamento do próprio conjunto é conferido em _check_binding_file
            fields = source.get("fields")
            for field, spec in (fields.items() if isinstance(fields, dict) else ()):
                declared_field = declared.get(str(name), {}).get(field) if isinstance(field, str) else None
                _check_field_origin(f"{doc_dir.relative_to(ROOT)}: {name}.also[{position}].{field}", str(name), str(field),
                                    spec, declared_field, zone, multiple, bool(row_sets.get(str(name))))


def _check_contract_version(doc_dir: Path, contract: dict, binding: dict, label: str) -> None:
    """O binding de referência diz a versão do contrato que ele mapeia, e é a que o contrato publica.

    O motor lê `contractVersion` como texto opcional e só o guarda no plano. O exemplo do catálogo é o
    que o cliente copia: numa versão que o contrato já deixou ele ensina um mapeamento que ninguém
    conferiu contra o contrato de hoje. Quem sobe a versão do contrato sobe a do binding.
    """
    where = f"{doc_dir.relative_to(ROOT)}: {label}"
    written = binding.get("contractVersion")
    version = contract.get("metadata", {}).get("version") if isinstance(contract.get("metadata"), dict) else None

    if written is None:
        fail(f"{where} não declara contractVersion; diga contra que versão do contrato o exemplo foi escrito "
             f"({version})")
    elif isinstance(written, (dict, list)):
        fail(f"{where}: contractVersion é {written!r}; é a versão do contrato, escrita como texto")
    elif str(written) != str(version):
        fail(f"{where}: contractVersion '{written}' difere da versão do contrato '{version}'; o binding de "
             f"referência acompanha a versão do contrato que ele mapeia")


def _check_empty_set(doc_dir: Path, dataset: str, entry: dict, declared: dict) -> None:
    """Um conjunto que o mapeamento declara vazio: `emptyReason`, e nada mais.

    O motor não lê nem cria pendência para ele, e o arquivo sai sem nenhuma linha
    do conjunto. Recusado onde o arquivo exige linha — `nonEmpty`, um singleton,
    linhas do catálogo — e ao lado de qualquer outra chave do conjunto.

    `emptyReason` é também como se declara vazio um conjunto `emptyOnlyWhenDeclared`:
    a chave não é recusada nele (só onde o arquivo exige linha).
    """
    where = doc_dir.relative_to(ROOT)
    reason = entry.get("emptyReason")
    if not isinstance(reason, str) or not reason.strip():
        fail(f"{where}: o conjunto '{dataset}' declara emptyReason vazio; diga por que ele não tem linha")

    others = sorted(str(key) for key in entry if key != "emptyReason")
    if others:
        fail(f"{where}: o conjunto '{dataset}' declara emptyReason junto com {others}; "
             f"um conjunto vazio não tem origem nem campos")

    if declared.get("nonEmpty") is True:
        fail(f"{where}: o conjunto '{dataset}' é nonEmpty e o binding o declara vazio (emptyReason)")
    if declared.get("grain") == "singleton":
        fail(f"{where}: o conjunto '{dataset}' é de uma linha (singleton) e o binding o declara vazio (emptyReason)")
    if declared.get("rowSet"):
        fail(f"{where}: as linhas do conjunto '{dataset}' são do catálogo (rowSet) e o binding o declara vazio (emptyReason)")


def _check_children_of_empty_set(doc_dir: Path, dataset: str, bound: dict, by_name: dict) -> None:
    """Um conjunto pendurado (a qualquer profundidade) num conjunto declarado vazio
    também é declarado vazio: sem linha no pai, não há onde pendurar as dele, e um
    filho não mapeado deixaria pendências que bloqueiam a aprovação."""
    for name in _hanging_from(by_name, dataset):
        entry = bound.get(name)
        if not (isinstance(entry, dict) and "emptyReason" in entry):
            fail(f"{doc_dir.relative_to(ROOT)}: o conjunto '{dataset}' é declarado vazio e "
                 f"'{name}' pendura nele sem ser declarado vazio também")


def _check_list(doc_dir: Path, contract: dict, dataset: str, field: str, spec: dict, entry: dict) -> bool:
    """Uma lista (`values`) que o motor consegue transformar em linhas.

    Responde se a lista está PENDENTE (manual, vazia); hoje ninguém precisa da
    resposta, porque a lista pendente é do cliente preencher e não bloqueia.
    O motor recusa os mesmos casos ao salvar o mapeamento.
    """
    where = f"{doc_dir.relative_to(ROOT)}: {dataset}.{field}.values"
    values = spec.get("values")
    how = spec.get("from")
    by_name = {d["name"]: d for d in datasets_of(contract) if isinstance(d, dict) and isinstance(d.get("name"), str)}
    ds = by_name.get(dataset, {})
    child_of = ds.get("childOf")
    parent_name = child_of.get("dataset") if isinstance(child_of, dict) else None
    parent = by_name.get(parent_name) if isinstance(parent_name, str) else None

    if not isinstance(values, list) or not all(isinstance(v, str) for v in values):
        fail(f"{where} é {values!r}; uma lista de valores é uma lista de textos")
        return False
    if how not in ("constant", "manual"):
        fail(f"{where} está num campo que vem de {how!r}; uma lista de valores é constante ou manual")
        return False
    if spec.get("value") is not None:
        fail(f"{where} está ao lado de `value`; um campo é um valor ou uma lista deles")
        return False
    if parent is None or ds.get("grain") == "singleton" or "rowSet" in ds or \
            parent.get("grain") != "singleton" or "childOf" in parent:
        fail(f"{where} é uma lista, e '{dataset}' não é um conjunto pendurado num singleton de topo")
        return False
    if isinstance(entry.get("from"), dict) and entry["from"].get("query"):
        fail(f"{where} é uma lista num conjunto que lê a consulta '{entry['from']['query']}'; as linhas são dela")
        return False
    if how == "constant" and not values:
        fail(f"{where} é uma lista vazia numa constante: não escreveria linha nenhuma")
        return False
    if how == "manual" and not values and not pending_reason(spec):
        fail(f"{where} é uma lista manual vazia e sem `pendingReason`{_reason_shape(spec)}")
        return False

    declared = next((f for f in fields_of(ds) if isinstance(f, dict) and f.get("name") == field), {})
    seen: set[str] = set()
    for value in values:
        if value.strip() == "":
            fail(f"{where} lista um valor vazio")
        elif value in seen:
            fail(f"{where} lista '{value}' duas vezes")
        elif (refusal := _value_refusal(declared, value)) is not None:
            fail(f"{where} lista '{value}'{refusal}")
        seen.add(value)

    return how == "manual" and not values


def _value_refusal(declared: dict, value: str) -> str | None:
    """Por que o campo recusa um valor escrito no mapeamento, ou None.

    Confere o domain, o length e o pattern, como o motor (Populator.CheckValue).
    O motor confere o valor ESCRITO, depois de normalize e format; sem aplicá-los
    aqui, o domain, o length e o pattern ficam para o motor nesses campos.
    """
    if declared.get("normalize") is not None or declared.get("format") is not None:
        return None
    if isinstance(declared.get("domain"), list) and value not in [str(d) for d in declared["domain"]]:
        return ", que o domain do campo recusa"
    if isinstance(declared.get("length"), int) and len(value) != declared["length"]:
        return f", e o campo tem {declared['length']} posições"
    # The engine checks the value against the GROUPED pattern. One that does not
    # compile is reported by _check_field_shape; the values are not judged by it.
    if isinstance(declared.get("pattern"), str):
        try:
            pattern = re.compile(f"(?:{declared['pattern']})")
        except re.error:
            return None
        if not pattern.fullmatch(value):
            return ", que o pattern do campo recusa"
    return None


def pending_reason(entry: object) -> str | None:
    """O `pendingReason` como o motor o lê (yamldoc.OptionalString), ou None.

    O motor lê o texto de qualquer escalar: `pendingReason: 5` é o motivo "5". Um
    mapa ou uma lista ele recusa; um nulo ou um texto em branco não dizem motivo.
    Mais estrito que o motor de propósito: só o motivo de um conjunto de `rows` o
    motor apara; num campo, numa lista ou num caso de byRowClass ele aceita um
    motivo só de espaços, que não diz nada a quem preenche, e aqui ele é recusado.
    """
    if not isinstance(entry, dict):
        return None
    reason = entry.get("pendingReason")
    if reason is None or isinstance(reason, (dict, list)):
        return None
    text = str(reason).strip()
    return text or None


def _reason_shape(entry: dict) -> str:
    """O complemento da recusa quando o `pendingReason` escrito não é um escalar."""
    reason = entry.get("pendingReason") if isinstance(entry, dict) else None
    if isinstance(reason, dict):
        return " (o pendingReason escrito é um mapa, e o motor o recusa: é um texto)"
    if isinstance(reason, list):
        return " (o pendingReason escrito é uma lista, e o motor o recusa: é um texto)"
    return ""


def _raw_rows(example: Path) -> dict[str, object]:
    """As `rows` de cada conjunto do binding, lidas do NÓ YAML e não do dicionário.

    Duas coisas que o dicionário de yaml.safe_load apaga e o motor vê: a mesma
    chave escrita duas vezes numa linha (o dicionário guarda a última, calado) e o
    texto do valor como escrito (`1.50` vira o número 1.5, e o motor lê "1.50").

    Responde, por conjunto, o nó de `rows`; quem o lê é _check_manual_rows.
    """
    try:
        root = yaml.compose(example.read_text(encoding="utf-8"), Loader=yaml.SafeLoader)
    except (OSError, yaml.YAMLError):
        return {}  # load() já reprovou

    out: dict[str, object] = {}
    datasets = _node_child(root, "datasets")
    if not isinstance(datasets, yaml.MappingNode):
        return out
    for key, entry in datasets.value:
        rows = _node_child(entry, "rows")
        if isinstance(key, yaml.ScalarNode) and rows is not None:
            out[key.value] = rows
    return out


def _node_child(node: object, key: str) -> object:
    """O nó sob `key` num mapeamento YAML, ou None."""
    if not isinstance(node, yaml.MappingNode):
        return None
    for k, v in node.value:
        if isinstance(k, yaml.ScalarNode) and k.value == key:
            return v
    return None


YAML_NULL = "tag:yaml.org,2002:null"


def _having_as_written(example: Path) -> dict[int, list]:
    """Os textos dos valores de cada condição de having, lidos do NÓ YAML.

    yaml.safe_load lê `0x1A` como 26, `1_000` como 1000 e `1:30` como 90; o motor lê o
    texto do escalar (`HavingConditions` passa `Values[0]` a model.ParseAmount) e recusa os
    três. Responde, pela POSIÇÃO da consulta na lista `queries` escrita (a mesma de
    `binding["queries"]`, não a de query_list, que descarta as malformadas), uma lista com,
    por condição e na ordem, os textos dos `values`; None quando a condição não tem `values`
    como lista de escalares não nulos. Uma forma errada dá None ou nenhuma entrada, nunca um estouro.
    """
    try:
        root = yaml.compose(example.read_text(encoding="utf-8"), Loader=yaml.SafeLoader)
    except (OSError, yaml.YAMLError):
        return {}  # load() já reprovou

    out: dict[int, list] = {}
    queries = _node_child(root, "queries")
    if not isinstance(queries, yaml.SequenceNode):
        return out
    for position, node in enumerate(queries.value):
        having = _node_child(node, "having")
        if not isinstance(having, yaml.SequenceNode):
            continue
        texts: list = []
        for condition in having.value:
            values = _node_child(condition, "values")
            if (isinstance(values, yaml.SequenceNode)
                    and all(isinstance(v, yaml.ScalarNode) and v.tag != YAML_NULL for v in values.value)):
                texts.append([v.value for v in values.value])
            else:
                texts.append(None)
        out[position] = texts
    return out


def _check_manual_rows(doc_dir: Path, contract: dict, dataset: str, entry: dict, bound: dict,
                       by_name: dict, raw) -> bool:
    """Um conjunto que o mapeamento preenche à mão, linha a linha (`rows`).

    O motor recusa os mesmos casos ao ler e ao planejar o mapeamento
    (readManualRows, readManualRow, refuseRowsItCannotFill). Responde se o conjunto
    é uma pendência do CLIENTE: `rows: []` com `pendingReason` num conjunto nonEmpty ou
    `emptyOnlyWhenDeclared` — o rascunho sai com a lacuna, que impede aprovar e baixar até o cliente
    escrever as linhas. Não bloqueia a geração, como a lista manual pendente.
    """
    where = f"{doc_dir.relative_to(ROOT)}: {dataset}.rows"
    declared = by_name.get(dataset, {})

    # As linhas são o conjunto inteiro: ao lado de uma consulta, de um campo ou de
    # outra origem, o conjunto teria duas respostas para as mesmas linhas.
    others = sorted(str(key) for key in entry if key not in ("rows", "pendingReason"))
    if others:
        fail(f"{doc_dir.relative_to(ROOT)}: o conjunto '{dataset}' declara rows junto com {others}; "
             f"um conjunto preenchido à mão é as linhas e nada mais, então rows e pendingReason são "
             f"suas únicas chaves")

    rows = entry.get("rows")
    if not isinstance(rows, list):
        fail(f"{where} é {rows!r}; rows é a lista das linhas do conjunto, cada uma um mapa de campo a valor")
        return False

    reason = pending_reason(entry)
    if "pendingReason" in entry and reason is None:
        fail(f"{doc_dir.relative_to(ROOT)}: {dataset}.pendingReason está vazio ou não é um texto"
             f"{_reason_shape(entry)}; um conjunto sem linha escrita ainda diz por quê, ou fica igual "
             f"a um conjunto que ninguém preencheu")
    if rows and "pendingReason" in entry:
        fail(f"{doc_dir.relative_to(ROOT)}: {dataset}.pendingReason está ao lado de linhas escritas; ele "
             f"diz por que nenhuma linha está escrita ainda, então sai quando as linhas entram")

    # Onde linhas escritas à mão cabem: um conjunto aberto de várias linhas,
    # pendurado no singleton de topo — são linhas da única entrega, como as da lista.
    if declared.get("grain") == "singleton":
        fail(f"{where} preenche '{dataset}' linha a linha, e ele é de uma linha (singleton): a linha "
             f"dele é a da própria entrega, então mapeie os campos")
    elif "rowSet" in declared:
        fail(f"{where} preenche '{dataset}' linha a linha, e as linhas dele são do catálogo (rowSet): "
             f"toda linha que o conjunto fechado publica é escrita")
    elif "childOf" not in declared or not _hangs_from_top_singleton(declared, by_name):
        fail(f"{where} preenche '{dataset}' linha a linha, e ele não pende de um singleton de topo; "
             f"linhas escritas à mão são linhas da única entrega, então pendem da linha dela")

    # Uma linha escrita à mão não carrega chave a que a linha de um filho se prenda.
    # Um filho declarado vazio não escreve linha, então não precisa de onde se prender.
    for child in _hanging_from(by_name, dataset):
        child_entry = bound.get(child)
        if not (isinstance(child_entry, dict) and "emptyReason" in child_entry):
            fail(f"{where} preenche '{dataset}' linha a linha, e '{child}' pende dele; uma linha escrita "
                 f"à mão não carrega chave a que as linhas do filho se prendam, então declare '{child}' "
                 f"vazio ou mapeie '{dataset}' de outro jeito")

    if not rows:
        only_declared = declared.get("emptyOnlyWhenDeclared") is True
        if only_declared and not reason:
            fail(f"{where} está vazio e sem pendingReason, e '{dataset}' só sai vazio quando o mapeamento o "
                 f"declara vazio; escreva as linhas, diga por que ainda não estão lá, ou declare o "
                 f"conjunto vazio (emptyReason)")
            return False
        if declared.get("nonEmpty") is True and not reason:
            fail(f"{where} está vazio e sem pendingReason, e '{dataset}' não pode sair vazio (nonEmpty); "
                 f"quem completa o mapeamento não tem o que fazer. Escreva as linhas, ou diga por que "
                 f"ainda não estão lá")
            return False
        return (declared.get("nonEmpty") is True or only_declared) and bool(reason)

    fields = {f["name"]: f for f in fields_of(declared)}
    derived = {f: s for (d, f), s in derived_fields(contract).items() if d == dataset}
    generated = {f for (d, f) in generated_fields(contract) | mark_fields(contract) if d == dataset}

    # `raw` é o nó das mesmas `rows`, lido do mesmo arquivo que `rows`, então o
    # comprimento bate sempre; o caso contrário é inalcançável hoje (só se _raw_rows
    # não tivesse lido o arquivo, que load() já teria reprovado). Se acontecer, cada
    # linha é recusada como não lida em vez de julgada sem o texto como escrito.
    nodes = raw.value if isinstance(raw, yaml.SequenceNode) and len(raw.value) == len(rows) \
        else [None] * len(rows)
    written_rows = [
        _check_manual_row(f"{where}[{index}]", dataset, row, node, fields, derived, generated)
        for index, (row, node) in enumerate(zip(rows, nodes))
    ]

    _check_rows_grain(where, dataset, declared, fields, written_rows)
    return False


def _check_manual_row(where: str, dataset: str, row, node, fields: dict, derived: dict,
                      generated: set) -> dict[str, str] | None:
    """Uma linha escrita à mão: cada campo que ela nomeia e o valor simples que carrega.

    Responde o texto de cada valor COMO ESCRITO, ou None quando a linha não é lida.
    Um campo que a linha deixa de fora não tem valor nela, então um valor vazio é
    recusado em vez de lido como valor.
    """
    if not isinstance(row, dict) or not isinstance(node, yaml.MappingNode):
        fail(f"{where} é {row!r}; uma linha é um mapa de cada campo do conjunto ao seu valor")
        return None
    if not node.value:
        fail(f"{where} não escreve campo nenhum; uma linha sem nada escreveria uma linha de brancos")
        return None

    written: dict[str, str] = {}
    for key_node, value_node in node.value:
        key = key_node.value if isinstance(key_node, yaml.ScalarNode) else None
        if not isinstance(key, str):
            fail(f"{where} tem uma chave que não é o nome de um campo")
            continue
        if key in written:
            fail(f"{where}.{key} está escrito duas vezes na linha; o valor seria o último lido")
            continue
        if not isinstance(value_node, yaml.ScalarNode):
            kind = "uma lista" if isinstance(value_node, yaml.SequenceNode) else "um mapa"
            fail(f"{where}.{key} é {kind}, e uma linha escreve um valor simples por campo")
            continue
        if value_node.tag == YAML_NULL or not value_node.value.strip():
            fail(f"{where}.{key} está vazio; tire o campo da linha e ele fica sem valor nela")
            continue
        written[key] = value_node.value

    for key in sorted(written):
        if key not in fields:
            fail(f"{where} nomeia '{key}', que não é campo de '{dataset}'. Ele declara "
                 f"{', '.join(sorted(fields))}")
        elif key in derived or key in generated:
            fail(f"{where} escreve '{key}', que o motor preenche (derivado pelo contrato, gerado "
                 f"na geração ou marcado pela comparação), então uma linha não o escreve")

    for name, declared in fields.items():
        if name in derived or name in generated:
            continue
        if name not in written:
            if declared.get("required") is True:
                fail(f"{where} deixa de fora '{name}', que o contrato exige em toda linha de '{dataset}'")
            continue
        if (refusal := _value_refusal(declared, written[name])) is not None:
            fail(f"{where}.{name} traz '{written[name]}'{refusal}")

    return written


def _check_rows_grain(where: str, dataset: str, declared: dict, fields: dict,
                      rows: list[dict[str, str] | None]) -> None:
    """Duas linhas escritas à mão com os mesmos valores do grão: o arquivo levaria a
    mesma linha duas vezes. O motor recusa o mesmo (refuseRepeatedGrain).

    Compara o texto COMO ESCRITO, porque este validador não aplica normalize nem
    format: o motor compara depois deles, então "111.111.111-11" e "11111111111" sob
    `normalize: digits` são uma linha lá e duas aqui. Valor igual como escrito é igual
    depois de normalizado, então o que se recusa aqui o motor também recusa; o que
    só a normalização iguala fica para o motor. Uma chave derivada (prefixOf) é
    comparada pelo corte da origem quando a origem não normaliza, e pela origem
    inteira quando normaliza — origem igual dá derivado igual.
    """
    keys = declared.get("grain")
    if not isinstance(keys, list) or not keys or not all(isinstance(k, str) for k in keys):
        return

    def token(row: dict[str, str], key: str) -> str:
        field = fields.get(key, {})
        source = field.get("prefixOf")
        if not isinstance(source, str):
            return row.get(key, "")
        value = row.get(source, "")
        origin = fields.get(source, {})
        length = field.get("length")
        if origin.get("normalize") is not None or origin.get("format") is not None \
                or not isinstance(length, int) or isinstance(length, bool):
            return value
        return value[:length]

    seen: dict[tuple[str, ...], int] = {}
    for index, row in enumerate(rows):
        if row is None:
            continue
        identity = tuple(token(row, key) for key in keys)
        if identity in seen:
            fail(f"{where}[{index}] traz o mesmo {', '.join(keys)} que rows[{seen[identity]}] "
                 f"({', '.join(identity)}); '{dataset}' é uma linha por {', '.join(keys)}, então o "
                 f"arquivo a levaria duas vezes")
            continue
        seen[identity] = index


def _hanging_from(by_name: dict, ancestor: str) -> list[str]:
    """Os conjuntos que pendem, a qualquer profundidade, do conjunto nomeado."""
    out = []
    for name in by_name:
        parent, seen = name, set()
        while True:
            child_of = (by_name.get(parent) or {}).get("childOf")
            parent = child_of.get("dataset") if isinstance(child_of, dict) else None
            if not isinstance(parent, str) or parent in seen:
                break
            seen.add(parent)
            if parent == ancestor:
                out.append(name)
                break
    return out


def check_closed_account_set(doc_dir: Path, contract: dict) -> None:
    """Um documento de conjunto FECHADO declara suas linhas num arquivo do catálogo,
    e esse arquivo tem de existir e bater com o contrato.

    Diferente do balancete, onde as linhas são do cliente, aqui elas são do catálogo
    (contas.yaml). Um arquivo ausente é um documento que sai VAZIO em silêncio; um
    código no conjunto que não bate com o pattern do campo é a deriva 8-vs-10 dígitos
    entrando pela porta dos fundos.
    """
    set_path = source_of_truth(contract, "accountSet")

    row_datasets = [
        ds for ds in datasets_of(contract)
        if isinstance(optional_at(f"{doc_dir.relative_to(ROOT)}: {ds['name']}", ds, "rowSet"), dict)
    ]

    if not set_path and not row_datasets:
        return

    if set_path and not (doc_dir / set_path).exists():
        fail(f"{doc_dir.relative_to(ROOT)}: metadata.accountSet cita {set_path}, que não existe")

    for ds in row_datasets:
        ref = ds["rowSet"].get("from")
        if not isinstance(ref, str) or not ref:
            fail(f"{doc_dir.relative_to(ROOT)}: {ds['name']}.rowSet não declara `from`")
            continue

        # rowSet sem accountSet: a consistência abaixo só roda quando o contrato
        # ANUNCIA o conjunto em metadata; sem isso a conferência se apaga e o
        # conjunto usado nunca é confrontado com o declarado. Um rowSet obriga o
        # accountSet.
        if not set_path:
            fail(
                f"{doc_dir.relative_to(ROOT)}: {ds['name']} tem rowSet mas o contrato "
                f"não declara metadata.sourceOfTruth.accountSet — o conjunto usado "
                f"precisa ser o anunciado"
            )

        # accountSet e rowSet.from têm de ser o MESMO conjunto: dois arquivos válidos
        # mas diferentes passariam cada um em sua conferência isolada enquanto o
        # binding resolve um conjunto e o contrato anuncia outro.
        if set_path and ref != set_path:
            fail(
                f"{doc_dir.relative_to(ROOT)}: {ds['name']}.rowSet.from é '{ref}' e "
                f"metadata.accountSet é '{set_path}' — o conjunto anunciado e o usado "
                f"têm de ser o mesmo arquivo"
            )

        ref_file = doc_dir / ref
        if not ref_file.exists():
            fail(f"{doc_dir.relative_to(ROOT)}: {ds['name']}.rowSet.from cita {ref}, que não existe")
            continue

        # Robustez de forma: um conjunto com raiz que não é mapa, `rows` que não é
        # lista, ou uma linha que não é mapa faria os .get() abaixo estourarem em vez
        # de reprovar. Um validador que quebra com entrada malformada é pior que um
        # que reprova.
        loaded = load(ref_file)
        if not isinstance(loaded, dict):
            fail(f"{doc_dir.relative_to(ROOT)}: {ref} não é um mapa YAML na raiz")
            continue

        # O conjunto se anuncia. O motor aceita o marcador ausente porque lê também
        # fixtura escrita à mão; um arquivo CURADO não tem essa desculpa — sem o
        # marcador, um contrato ou um binding colocado neste caminho seria lido como
        # conjunto e publicaria o que quer que seu primeiro mapa carregasse.
        kind = loaded.get("kind")
        if kind != ROW_SET_KIND:
            fail(
                f"{doc_dir.relative_to(ROOT)}: {ref} declara kind {kind!r} — um conjunto "
                f"curado se anuncia como {ROW_SET_KIND!r}"
            )

        rows = loaded.get("rows")
        if not isinstance(rows, list):
            fail(f"{doc_dir.relative_to(ROOT)}: {ref} não tem uma lista `rows`")
            continue

        malformed = [r for r in rows if not isinstance(r, dict)]
        for r in malformed:
            fail(f"{doc_dir.relative_to(ROOT)}: {ref} tem uma conta que não é mapa: {r!r}")
        rows = [r for r in rows if isinstance(r, dict)]

        # A COLUNA QUE IDENTIFICA A LINHA É A QUE O CONTRATO DECLARA, e é lida daqui
        # em vez de fixada no validador: o motor exige que cada linha carregue a
        # coluna nomeada em `rowSet.key`, e um segundo nome escrito aqui passaria a
        # conferir uma coluna que o motor não olha.
        key = ds["rowSet"].get("key")
        if not isinstance(key, str) or not key:
            fail(f"{doc_dir.relative_to(ROOT)}: {ds['name']}.rowSet não declara `key`")
            continue
        key_field = next((f for f in fields_of(ds) if f["name"] == key), None)

        # A CHAVE NOMEIA UM CAMPO DO CONJUNTO. Sem esta conferência, `key` com erro
        # de digitação passa desde que as linhas carreguem uma propriedade com esse
        # nome — e aí `key_field` é None, o pattern do campo não é conferido, e a
        # identidade aceita é uma que o documento não declara.
        if key_field is None:
            fail(
                f"{doc_dir.relative_to(ROOT)}: {ds['name']}.rowSet.key é '{key}', que "
                f"não é campo declarado do conjunto — a identidade da linha tem de ser "
                f"um campo do documento"
            )

        pattern = key_field.get("pattern") if key_field else None
        if pattern is not None and not isinstance(pattern, str):
            # _check_field_shape já recusa isto nomeando o campo; aqui só não se
            # pode ENTREGÁ-LO ao motor de expressões regulares.
            pattern = None

        for r in rows:
            code = str(r.get(key, ""))
            if not code:
                fail(
                    f"{doc_dir.relative_to(ROOT)}: em {ref}, uma linha não carrega "
                    f"`{key}` — é a coluna que identifica a linha do conjunto"
                )

            # O código de dez dígitos é o mascarado sem pontuação. Conferir isso é o
            # que pega a transcrição manual errada — que já aconteceu (um código de
            # controle e os cinco de fluxo saíram trocados na primeira versão). Por
            # isso `masked` é OBRIGATÓRIO: sem ele o code não tem contra o que ser
            # conferido e a conta escapa exatamente da checagem que mais importa.
            masked = r.get("masked")
            if not masked:
                fail(
                    f"{doc_dir.relative_to(ROOT)}: em {ref}, a conta '{code}' não tem "
                    f"`masked` — o código fica sem a forma oficial contra a qual conferir"
                )
            elif code != re.sub(r"[.\-]", "", str(masked)):
                fail(
                    f"{doc_dir.relative_to(ROOT)}: em {ref}, {key} '{code}' não é o "
                    f"masked '{masked}' sem pontuação — transcrição do código diverge"
                )

            if pattern and not re.fullmatch(pattern, code):
                fail(
                    f"{doc_dir.relative_to(ROOT)}: conta '{code}' em {ref} não bate com o "
                    f"pattern de {ds['name']}.{key} — deriva de formato do código"
                )

        codes = [str(r.get(key)) for r in rows]
        for dup in {c for c in codes if codes.count(c) > 1}:
            fail(f"{doc_dir.relative_to(ROOT)}: conta '{dup}' duplicada em {ref}")



def _verdict_on_pending(doc_dir: Path, generatable, declared_incomplete, overrides, pending,
                        client_fills=frozenset()) -> None:
    """O veredito de gerabilidade: campo obrigatório `manual` sem valor dentro de
    `byRowClass` bloqueia (o `manual` simples e a lista são do cliente preencher).

    É a regra que a prosa do binding descrevia e nada impunha.

    Um binding que se declara `generatable: false` pode ainda ENUMERAR, entre os
    incompletos, campos obrigatórios `manual` simples sem valor e conjuntos `nonEmpty` ou
    `emptyOnlyWhenDeclared` com `rows: []` e `pendingReason` (`client_fills`): eles
    não o obrigam a se declarar incompleto, mas também não tornam a lista
    desatualizada — é o que a referência ainda não tem e o cliente preenche.
    """
    blocking = {f for f in pending if f not in overrides}
    may_list = blocking | {f for f in client_fills if f not in overrides}

    if generatable is False:
        for field in sorted(blocking - declared_incomplete):
            fail(
                f"{doc_dir.relative_to(ROOT)}: {field} é obrigatório e está manual sem "
                f"valor, mas não consta em `incompleteFields` — a incompletude precisa "
                f"ser enumerada, não vaga"
            )
        for field in sorted(declared_incomplete - may_list):
            fail(
                f"{doc_dir.relative_to(ROOT)}: `incompleteFields` lista {field}, que não "
                f"é campo obrigatório que bloqueia (manual sem valor em byRowClass) — lista desatualizada"
            )
        return

    for field in sorted(blocking):
        fail(
            f"{doc_dir.relative_to(ROOT)}: {field} é obrigatório e resolve por manual sem "
            f"valor: este binding NÃO gera documento válido. Forneça o valor em "
            f"`manualOverrides`, ou declare `generatable: false` com `incompleteReason` e "
            f"`incompleteFields`"
        )


def check_structure(doc_dir: Path, contract: dict) -> None:
    """Todo `childOf` pende de um conjunto que existe.

    Um childOf para pai errado é uma seção que o render nunca popula. As outras
    construções que apontavam para outro lugar (`refersTo`, `equalsSumOf`,
    `requiredWhen`, `forbiddenWhen` num campo) saíram daqui: o motor recusa o campo
    que as declara (readField), e _check_field_shape também.
    """
    datasets, _ = declared_names(contract)

    for ds in datasets_of(contract):
        parent = child_parent(ds)
        if parent is not None and parent not in datasets:
            fail(f"{doc_dir.relative_to(ROOT)}: {ds['name']} é childOf de '{parent}', que não existe")


REMOVED_QUERY_KEYS = {
    "accumulate": "o período é um filtro na data-base: `{parameter: dataBase, at: end}`",
}
REMOVED_MEASURE_KEYS = {
    "sign": "o sinal é uma coluna calculada (`compute`)",
    "statedIn": "a natureza é regra do contrato (`rules`, tabela `natureza`)",
}
PARAMETER_VALUE_KEYS = {"parameter", "at", "of", "calendar"}
# O valor de filtro lido de OUTRA consulta do binding (o filtro encadeado): os valores
# de uma coluna dela. Grafia da gramática do motor, ainda provisória: os nomes
# vivem só aqui para trocar num lugar quando ela fixar.
QUERY_VALUE_KEYS = ("query", "column")
QUERY_VALUE_OPERATORS = ("in", "nin")


def is_query_value(value: object) -> bool:
    """O valor de filtro que nomeia uma consulta, bem ou mal formado."""
    return isinstance(value, dict) and QUERY_VALUE_KEYS[0] in value


def _check_removed_grammar(doc_dir: Path, qname: str, query: dict) -> None:
    """A gramática que saiu do motor: ele a recusa como chave desconhecida, e aqui
    ela é recusada dizendo o que a substitui."""
    aggregate = _aggregation(query) or {}

    for key, instead in REMOVED_QUERY_KEYS.items():
        if key in aggregate or key in query:
            fail(f"{doc_dir.relative_to(ROOT)}: consulta '{qname}' usa `{key}`, que o motor não tem mais; {instead}")

    measures = aggregate.get("measures")
    for measure in measures if isinstance(measures, list) else []:
        if not isinstance(measure, dict):
            continue
        for key, instead in REMOVED_MEASURE_KEYS.items():
            if key in measure:
                fail(f"{doc_dir.relative_to(ROOT)}: a medida '{measure.get('as')}' de '{qname}' usa `{key}`, que o motor não tem mais; {instead}")


def _check_computes(doc_dir: Path, qname: str, query: dict) -> None:
    """Uma coluna calculada é um `case` fechado sobre uma coluna, com `otherwise`."""
    computes = query.get("compute")
    if computes is None:
        return

    where = f"{doc_dir.relative_to(ROOT)}: consulta '{qname}'"
    if not isinstance(computes, list):
        fail(f"{where}: compute não é uma lista")
        return

    names: set[str] = set()
    for compute in computes:
        if not isinstance(compute, dict) or set(compute) != {"as", "case"}:
            fail(f"{where}: cada coluna calculada é um mapeamento de as e case")
            continue

        name = compute.get("as")
        if not isinstance(name, str) or not name:
            fail(f"{where}: uma coluna calculada tem as {name!r}; as é o nome da coluna, em texto")
            continue
        if name in names:
            fail(f"{where}: calcula '{name}' duas vezes")
        names.add(name)

        case = compute.get("case")
        if not isinstance(case, dict) or set(case) - {"column", "when", "otherwise"}:
            fail(f"{where}: o case de '{name}' é um mapeamento de column, when e otherwise")
            continue
        if not isinstance(case.get("column"), str) or not case["column"]:
            fail(f"{where}: o case de '{name}' não diz que coluna escolhe o caso")
        when = case.get("when")
        if not isinstance(when, dict) or not when:
            fail(f"{where}: o case de '{name}' não lista caso nenhum em `when`")
            when = {}
        for value, answer in when.items():
            _check_case_answer(where, name, f"when {value!r}", answer)
        if "otherwise" not in case:
            fail(f"{where}: o case de '{name}' não tem otherwise; diga o que um valor não listado vira — refuse ou {{constant: ...}}")
        elif case["otherwise"] != "refuse":
            _check_case_answer(where, name, "otherwise", case["otherwise"])


def _check_case_answer(where: str, name: str, which: str, answer: object) -> None:
    if not isinstance(answer, dict) or len(answer) != 1 or not set(answer) <= {"column", "negate", "constant"}:
        fail(f"{where}: {which} de '{name}' responde com exatamente um de column, negate ou constant")
        return

    # O motor lê a resposta como texto e recusa a vazia (readCaseResult): a coluna, o negate ou a
    # constante em branco escreveria nada num valor que o case existe para decidir.
    (written,) = answer.values()
    if isinstance(written, (dict, list)):
        fail(f"{where}: {which} de '{name}' responde com {written!r}; a resposta é um texto")
    elif written is None or written == "":
        fail(f"{where}: {which} de '{name}' responde com um valor vazio; diga a coluna ou o valor")


def _check_source_version(doc_dir: Path, qname: str, query: dict) -> None:
    """A versão da fonte é da tabela que a consulta lê: `column` obrigatória, `digest` opcional, nada mais.

    A declaração não entra na leitura; quem confere que as colunas existem é o Reporter.
    """
    if "sourceVersion" not in query:
        return

    where = f"{doc_dir.relative_to(ROOT)}: consulta '{qname}'"
    if "from" in query or not query.get("table"):
        fail(f"{where}: declara sourceVersion e não lê uma tabela; a versão é de uma tabela da fonte, e só uma consulta com dataSource e table, sem from, a declara")

    declared = query["sourceVersion"]
    if not isinstance(declared, dict) or set(declared) - {"column", "digest"}:
        fail(f"{where}: sourceVersion é um mapeamento de column e, opcionalmente, digest; traz {declared!r}")
        return

    for key in ("column", "digest"):
        if key != "column" and key not in declared:
            continue
        value = declared.get(key)
        if not isinstance(value, str) or not value.strip():
            fail(f"{where}: sourceVersion tem {key} {value!r}; {key} é o nome de uma coluna da tabela, em texto")


def _check_parameter_values(doc_dir: Path, qname: str, query: dict) -> None:
    """Um valor de filtro lido de um parâmetro: um só, e a ponta certa do período.

    Como o motor, em todo lugar onde ele lê uma condição: filters e having, a qualquer
    profundidade de anyOf e allOf.
    """
    edges = {"start": "gte", "end": "lt"}

    def check_leaf(condition: dict, place: str) -> None:
        values = condition.get("values")
        if not isinstance(values, list):
            return
        references = [v for v in values if isinstance(v, dict)]
        if not references:
            return
        if any(is_query_value(v) for v in references):
            return  # _check_filter_values confere o valor de consulta, em todo caminho
        if any("column" in v and "parameter" not in v for v in references):
            return  # _check_row_calendar confere a coluna da mesma linha, em todo caminho

        where = f"{doc_dir.relative_to(ROOT)}: filtro '{condition.get('field')}' em {place} de '{qname}'"
        if len(values) != 1:
            fail(f"{where}: lê um parâmetro e outros valores; uma condição lê valores escritos ou um parâmetro")
            return

        reference = references[0]
        if set(reference) - PARAMETER_VALUE_KEYS or not isinstance(reference.get("parameter"), str):
            fail(f"{where}: um valor de parâmetro é parameter, e opcionalmente at, of e calendar")
            return

        at = reference.get("at")
        if at is None:
            if "of" in reference or "calendar" in reference:
                fail(f"{where}: descreve um período sem dizer a ponta (`at`)")
            return
        if not isinstance(at, str) or at not in edges:
            fail(f"{where}: at é {at!r}; um período tem start e end")
        # espelha refuseMisalignedEdge: o start se compara com gte, lt (o que vem antes) ou gt (o fim exclusivo de um intervalo); o end só com lt.
        elif not (condition.get("operator") == edges[at]
                  or (at == "start" and condition.get("operator") in ("lt", "gt"))):
            fail(f"{where}: compara o {at} do período com {condition.get('operator')!r}; use {edges[at]!r}"
                 + (", ou 'lt' para o que vem antes dele, ou 'gt' para o fim de um intervalo que passa dele"
                    if at == "start" else ""))
        # espelha periodbound.Granularities
        if reference.get("of") not in (None, "day", "month", "quarter", "semester", "year"):
            fail(f"{where}: of é {reference.get('of')!r}; um período é day, month, quarter, semester ou year")
        if reference.get("calendar") not in (None, "business"):
            fail(f"{where}: calendar é {reference.get('calendar')!r}; o calendário publicado é business")

    def check_one_column(conditions: list, place: str) -> None:
        # espelha refuseStartAndEndOnOneColumn: numa lista em que todas valem, `gt start` e uma
        # ponta end do mesmo parâmetro na mesma coluna erram nas duas leituras (uma coluna de
        # instante toma `gte` no start; o fim exclusivo de um intervalo não toma ponta end).
        starts: set = set()
        ends: set = set()
        for condition in conditions:
            values = condition.get("values")
            if not isinstance(values, list) or len(values) != 1 or not isinstance(values[0], dict):
                continue
            field_name, parameter = condition.get("field"), values[0].get("parameter")
            if not isinstance(field_name, str) or not isinstance(parameter, str):
                continue
            key = (field_name, parameter)
            if values[0].get("at") == "start" and condition.get("operator") == "gt":
                starts.add(key)
            elif values[0].get("at") == "end":
                ends.add(key)
        for field_name, parameter in sorted(starts & ends):
            fail(f"{doc_dir.relative_to(ROOT)}: filtro '{field_name}' em {place} de '{qname}' lê o start e o end do "
                 f"parâmetro '{parameter}' na mesma coluna; uma coluna de instante toma 'gte' contra o "
                 f"start, e o fim exclusivo de um intervalo não toma ponta end")

    def walk(conditions: object, conjunctive: bool, place: str) -> None:
        if not isinstance(conditions, list):
            return
        if conjunctive:
            check_one_column([c for c in conditions if isinstance(c, dict)], place)
        for index, condition in enumerate(conditions):
            if not isinstance(condition, dict):
                continue
            here = f"{place}[{index}]"
            walk(condition.get("anyOf"), False, f"{here}.anyOf")
            walk(condition.get("allOf"), True, f"{here}.allOf")
            check_leaf(condition, here)

    walk(query.get("filters"), True, "filters")
    walk(query.get("having"), True, "having")


def _check_span_edges(doc_dir: Path, contract: dict, binding: dict) -> None:
    """Um filtro não corta pela ponta (`at`) de um parâmetro que declara `span`.

    As pontas são cortadas por dia, mês ou ano; o período de N meses que o `span`
    declara não é nenhuma delas, então a leitura delimitaria um período diferente
    do que o leiaute imprime. O motor recusa o binding nos mesmos casos
    (refuseUnresolvableParameters), em filters e em having, a qualquer profundidade
    de anyOf e allOf.
    """
    spans = span_parameters(contract)
    calendar = source_of_truth(contract, "calendar")

    def walk(qname: str, conditions: object) -> None:
        if not isinstance(conditions, list):
            return
        for condition in conditions:
            if not isinstance(condition, dict):
                continue
            walk(qname, condition.get("anyOf"))
            walk(qname, condition.get("allOf"))
            values = condition.get("values")
            for value in values if isinstance(values, list) else []:
                if not isinstance(value, dict):
                    continue
                # espelha refuseUnresolvableIn: o corte por dia útil lê o calendário que o
                # contrato publica, e sem ele não há dia útil a cortar.
                if value.get("calendar") == "business" and calendar is None:
                    fail(
                        f"{doc_dir.relative_to(ROOT)}: filtro '{condition.get('field')}' de '{qname}' "
                        f"corta o parâmetro '{value.get('parameter')}' por dias úteis, e o contrato não "
                        f"publica calendário (metadata.sourceOfTruth.calendar)"
                    )
                if not value.get("at"):
                    continue
                name = value.get("parameter")
                span = spans.get(name) if isinstance(name, str) else None
                if span is not None:
                    fail(
                        f"{doc_dir.relative_to(ROOT)}: filtro '{condition.get('field')}' de '{qname}' "
                        f"lê o {value.get('at')} do parâmetro '{name}', que nomeia um período de {span} "
                        f"meses (span); o motor ainda não corta a extração por esse período"
                    )

    for query in query_list(binding):
        qname = query.get("name", "<sem nome>")
        walk(qname, query.get("filters"))
        walk(qname, query.get("having"))


def _check_filter_values(doc_dir: Path, contract: dict, binding: dict) -> None:
    """De onde um filtro lê os seus valores, conferido em todo caminho.

    Um parâmetro `multiple` é uma lista: só se lê como o conjunto de um `in` ou `nin`,
    e nunca pela ponta (`at`) de um período, que uma lista não tem.

    Um valor de consulta (`{query, column}`) é o conjunto de valores de uma coluna de
    outra consulta, lido só por `in` e só no nível de cima de filters (nunca em having nem
    dentro de anyOf/allOf). Uma condição lê um valor de consulta ou vários, a união deles
    (o motor junta os valores de cada um, uma vez cada), nunca ao lado de um literal ou de
    um parâmetro, e não nomeia a mesma origem duas vezes. A consulta existe, não é a
    própria, seleciona ou agrega, e entrega a coluna antes dos juntes. Um nome trocado não
    falharia na escrita: o `in` sairia vazio e o documento, sem linha, com cara de certo.

    Como em _check_span_edges, em filters e em having, a qualquer profundidade de anyOf
    e allOf.
    """
    multiple = multiple_parameters(contract)
    queries = {q["name"]: q for q in query_list(binding) if isinstance(q.get("name"), str)}
    # Arestas de valor de consulta, para o ciclo: a origem tem de ser extraída antes.
    reads: dict[str, set[str]] = {}

    def check_query_value(where: str, qname: str, condition: dict, values: list, value: dict) -> None:
        if set(value) != set(QUERY_VALUE_KEYS):
            fail(f"{where}: um valor de consulta é exatamente {' e '.join(QUERY_VALUE_KEYS)}; "
                 f"traz {sorted(map(str, value))}")
            return
        source, column = (value.get(key) for key in QUERY_VALUE_KEYS)
        for key, written in zip(QUERY_VALUE_KEYS, (source, column)):
            if not isinstance(written, str) or not written:
                fail(f"{where}: o valor de consulta tem {key} {written!r}; query e column são nomes, em texto")
                return
        if condition.get("operator") not in QUERY_VALUE_OPERATORS:
            fail(f"{where}: lê os valores de uma consulta com {condition.get('operator')!r}; "
                 f"só {' e '.join(QUERY_VALUE_OPERATORS)} leem um conjunto")
        if any(not (isinstance(v, dict) and is_query_value(v)) for v in values):
            fail(f"{where}: lê os valores de uma consulta e outros valores; a condição lê uma coisa só")
        same = [v for v in values if v == value]
        if len(same) > 1:  # fail() diz a repetição uma vez só
            fail(f"{where}: lê a coluna '{column}' de '{source}' duas vezes; cada origem entra uma vez")
        if source == qname:
            fail(f"{where}: lê os valores da própria consulta; um filtro lê de outra")
            return
        if source not in queries:
            fail(f"{where}: lê os valores da consulta '{source}', que não existe")
            return
        if isinstance(qname, str):  # um name que não é texto já foi recusado; não vira chave
            reads.setdefault(qname, set()).add(source)
        produced = own_columns(queries[source], queries)
        if produced is None:
            fail(f"{where}: lê a coluna '{column}' de '{source}', que não seleciona nem agrega; "
                 f"a consulta de origem declara no select a coluna que entrega")
        elif column not in produced:
            fail(f"{where}: lê a coluna '{column}' de '{source}', que ela não entrega antes do junte "
                 f"(entrega {sorted(produced)})")

    def walk(qname: str, conditions: object, nested: bool = False, having: bool = False) -> None:
        if not isinstance(conditions, list):
            return
        for condition in conditions:
            if not isinstance(condition, dict):
                continue
            walk(qname, condition.get("anyOf"), True, having)
            walk(qname, condition.get("allOf"), True, having)
            values = condition.get("values")
            where = f"{doc_dir.relative_to(ROOT)}: filtro '{condition.get('field')}' de '{qname}'"
            operator = condition.get("operator")
            for value in values if isinstance(values, list) else []:
                if not isinstance(value, dict):
                    continue
                if is_query_value(value):
                    # O motor recusa na carga o valor de consulta em having e dentro de
                    # anyOf/allOf: ele estreita as linhas lidas, antes de agrupar, e é uma
                    # condição própria em filters.
                    if having:
                        fail(f"{where}: lê os valores da consulta '{value.get(QUERY_VALUE_KEYS[0])}' em "
                             f"having; um filtro lido de outra consulta estreita as linhas lidas, antes "
                             f"de agrupar, e vai em filters")
                    elif nested:
                        fail(f"{where}: lê os valores da consulta '{value.get(QUERY_VALUE_KEYS[0])}' dentro "
                             f"de anyOf ou allOf; um filtro lido de outra consulta é uma condição própria "
                             f"em filters, nunca combinada com outras")
                    else:
                        check_query_value(where, qname, condition, values, value)
                    continue
                name = value.get("parameter")
                if not isinstance(name, str) or name not in multiple:
                    continue
                if "at" in value:
                    fail(f"{where}: lê o {value.get('at')} do parâmetro '{name}', que é uma lista (multiple); "
                         f"uma lista não tem ponta de período")
                elif operator not in MULTIPLE_OPERATORS:
                    fail(f"{where}: lê o parâmetro '{name}', que é uma lista (multiple), com {operator!r}; "
                         f"uma lista se lê com {' ou '.join(MULTIPLE_OPERATORS)}")

    for query in query_list(binding):
        qname = query.get("name", "<sem nome>")
        walk(qname, query.get("filters"))
        walk(qname, query.get("having"), having=True)

    _check_query_value_cycles(doc_dir, queries, reads)


# espelha civilDateOperators: as comparações que um dia tem, ordem e igualdade.
CIVIL_DATE_OPERATORS = ("eq", "gt", "gte", "lt", "lte", "between", "in", "nin")


def _is_civil_day(value: object) -> bool:
    """Um dia escrito AAAA-MM-DD, como binding.CivilDay o lê (yaml.safe_load já o traz
    como data quando não vem entre aspas)."""
    if isinstance(value, datetime.datetime):
        return False
    if isinstance(value, datetime.date):
        return True
    if not isinstance(value, str):
        return False
    try:
        datetime.date.fromisoformat(value.strip())
    except ValueError:
        return False
    return len(value.strip()) == 10


def _check_civil_dates(doc_dir: Path, contract: dict, binding: dict) -> None:
    """`civilDate: true` numa folha de filtro: a coluna guarda um dia à meia-noite UTC.

    Espelha refuseMisplacedCivilDate e refuseCivilDatesOutsideFilters (na carga) e
    refuseUnresolvableIn (no plano): a marca é um booleano, vai numa folha do nível de
    cima de filters, com um operador que compara dias, e compara um dia escrito
    (AAAA-MM-DD), um parâmetro `date` lido inteiro, ou a ponta (`at`) de um período.
    Nunca num combinador, em having, dentro de anyOf/allOf, nem ao lado dos valores de
    outra consulta, que chegam como ela os lê.
    """
    types = {p["name"]: p.get("type") for p in parameters_of(contract)
             if isinstance(p, dict) and isinstance(p.get("name"), str)}

    def walk(qname: str, conditions: object, place: str | None) -> None:
        if not isinstance(conditions, list):
            return
        for condition in conditions:
            if not isinstance(condition, dict):
                continue
            nested = "anyOf" in condition or "allOf" in condition
            walk(qname, condition.get("anyOf"), place or "nested")
            walk(qname, condition.get("allOf"), place or "nested")
            if "civilDate" not in condition:
                continue
            field = condition.get("field")
            where = f"{doc_dir.relative_to(ROOT)}: filtro '{field}' de '{qname}'"
            marked = condition["civilDate"]
            if not isinstance(marked, bool):
                fail(f"{where}: civilDate é {marked!r}; é true ou false")
                continue
            if not marked:
                continue
            if nested:
                fail(f"{doc_dir.relative_to(ROOT)}: um combinador de '{qname}' marca civilDate; civilDate diz "
                     f"o que guarda a coluna que um teste lê, então vai em cada teste que lê uma")
                continue
            if place == "having":
                fail(f"{where}: compara um dia civil em having; civilDate estreita as linhas lidas, antes de "
                     f"agrupar, e vai em filters")
                continue
            if place == "nested":
                fail(f"{where}: compara um dia civil dentro de anyOf ou allOf, que o motor não executa; "
                     f"escreva-o como uma condição própria em filters")
                continue
            operator = condition.get("operator")
            if operator not in CIVIL_DATE_OPERATORS:
                fail(f"{where}: compara '{field}' como dia civil com {operator!r}; um dia se compara com "
                     f"{', '.join(CIVIL_DATE_OPERATORS)}")
                continue
            values = condition.get("values")
            for value in values if isinstance(values, list) else []:
                if is_query_value(value):
                    fail(f"{where}: compara '{field}' como dia civil com os valores da consulta "
                         f"'{value.get(QUERY_VALUE_KEYS[0])}'; eles chegam como ela os lê, e civilDate "
                         f"compara um dia escrito ou o dia de um parâmetro")
                elif isinstance(value, dict):
                    name = value.get("parameter")
                    if not value.get("at") and isinstance(name, str) and name in types \
                            and types[name] != "date":
                        fail(f"{where}: compara um dia civil com o parâmetro '{name}', um {types[name]}; "
                             f"um dia civil se compara com um parâmetro date, ou com o início ou o fim "
                             f"de um mês ou de uma data (at)")
                elif not _is_civil_day(value):
                    fail(f"{where}: compara '{field}' como dia civil com {value!r}; um dia civil se compara "
                         f"com um dia, escrito AAAA-MM-DD")

    for query in query_list(binding):
        qname = query.get("name", "<sem nome>")
        walk(qname, query.get("filters"), None)
        walk(qname, query.get("having"), "having")


def _check_query_value_cycles(doc_dir: Path, queries: dict[str, dict], reads: dict[str, set[str]]) -> None:
    """Ciclo que passa por um valor de consulta, pelas arestas de `from` e de valor.

    O junte fica fora: ele não ordena a extração. Só o ciclo com ao menos uma aresta
    de valor é dito aqui; o de `from` puro já sai, uma vez, em check_binding_queries.
    Cada ciclo sai uma vez, por mais arestas de valor que tenha.
    """
    def edges(name: str) -> list[str]:
        base = queries[name].get("from")
        out = sorted(reads.get(name, set()))
        return out + [base] if isinstance(base, str) and base in queries else out

    reported: set[frozenset[str]] = set()
    for reader in sorted(reads):
        for source in sorted(reads[reader]):
            # Um caminho de volta de `source` até `reader` fecha o ciclo.
            paths, visited = [[source]], {source}
            while paths:
                path = paths.pop(0)
                if path[-1] == reader:
                    cycle = frozenset(path)
                    if cycle not in reported:
                        reported.add(cycle)
                        fail(f"{doc_dir.relative_to(ROOT)}: consultas em ciclo por `from` e valor de "
                             f"consulta: {' -> '.join([reader, *path])}")
                    break
                for nxt in edges(path[-1]):
                    if nxt not in visited:
                        visited.add(nxt)
                        paths.append([*path, nxt])


def check_binding_queries(doc_dir: Path, binding: dict) -> None:
    """Consultas compostas e joins apontam para consultas que existem.

    Um `from` para consulta inexistente, ou um join por nome trocado, não falha na
    escrita — falha na geração, do jeito silencioso: conjunto vazio, arquivo
    completo na aparência.
    """
    # Forma antes do uso: `queries` que não é lista, ou item que não é mapa, faria
    # todo `.get` abaixo estourar. A ferramenta é a rede que impede um contrato errado
    # de entrar; rede que quebra não reprova nada.
    raw_queries = binding.get("queries") or []
    if not isinstance(raw_queries, list):
        fail(f"{doc_dir.relative_to(ROOT)}: `queries` não é uma lista")
        return

    for index, query in enumerate(raw_queries):
        if not isinstance(query, dict):
            fail(f"{doc_dir.relative_to(ROOT)}: queries[{index}] não é um mapa")
            continue
        if not query.get("name"):
            fail(f"{doc_dir.relative_to(ROOT)}: consulta #{index + 1} não declara name")
        elif not isinstance(query.get("name"), str):
            fail(f"{doc_dir.relative_to(ROOT)}: consulta #{index + 1} tem name {query.get('name')!r}; "
                 f"o nome de uma consulta é texto")

    names = [q["name"] for q in query_list(binding) if isinstance(q.get("name"), str) and q.get("name")]

    for duplicate in {n for n in names if names.count(n) > 1}:
        fail(f"{doc_dir.relative_to(ROOT)}: consulta '{duplicate}' declarada duas vezes")

    known = set(names)

    # Ciclo em `from`: produced_columns o detecta e responde "não sei", que
    # esconderia um binding quebrado atrás de uma conferência que se cala. Uma
    # varredura só, FORA do laço: dentro dele o mapa era reconstruído por consulta e
    # um ciclo de k consultas saía reportado k vezes, uma por rotação da cadeia.
    by_name = {q["name"]: q for q in query_list(binding) if isinstance(q.get("name"), str) and q.get("name")}
    reported: set[frozenset[str]] = set()

    for start in by_name:
        chain: list[str] = []
        cursor = start

        while cursor in by_name:
            if cursor in chain:
                cycle = frozenset(chain[chain.index(cursor):])
                if cycle not in reported:
                    reported.add(cycle)
                    fail(
                        f"{doc_dir.relative_to(ROOT)}: consultas em ciclo por `from`: "
                        f"{' -> '.join([*chain, cursor])}"
                    )
                break

            chain.append(cursor)
            cursor = by_name[cursor].get("from")
            if not isinstance(cursor, str):
                break

    # Este laço lê a lista CRUA de propósito: query_list() já exclui a consulta com
    # join malformado, e quem tem de DENUNCIAR essa forma não pode recebê-la
    # filtrada. A porta serve aos consumidores; o guardião olha o que entra.
    for query in raw_queries:
        if not isinstance(query, dict):
            continue

        qname = query.get("name", "<sem nome>")

        base = query.get("from")
        if base is not None and not isinstance(base, str):
            fail(f"{doc_dir.relative_to(ROOT)}: consulta '{qname}' compõe sobre {base!r}, que não é um nome")
        elif base is not None and base not in known:
            fail(f"{doc_dir.relative_to(ROOT)}: consulta '{qname}' compõe sobre '{base}', que não existe")

        # Toda consulta precisa de ANCORAGEM: ou uma fonte de dados própria, ou outra
        # consulta sobre a qual compor. Sem nenhuma das duas, ela não extrai de lugar
        # nenhum e o conjunto que dela depende sai vazio.
        if base is None and not query.get("dataSource"):
            fail(
                f"{doc_dir.relative_to(ROOT)}: consulta '{qname}' não tem nem dataSource "
                f"nem from — não extrai de lugar nenhum"
            )

        aggregate = query.get("aggregate")
        if aggregate is not None and not isinstance(aggregate, dict):
            fail(
                f"{doc_dir.relative_to(ROOT)}: a agregação de '{qname}' não é um mapa: "
                f"{aggregate!r}"
            )

        # espelha readSelect: o resultado de uma consulta que agrega são os grupos e as medidas,
        # e um select ao lado seria uma segunda resposta à mesma pergunta.
        if query.get("select") is not None and aggregate is not None:
            fail(f"{doc_dir.relative_to(ROOT)}: consulta '{qname}' declara select e agrega; o que ela "
                 f"entrega são os grupos e as medidas, e nada além")

        _check_removed_grammar(doc_dir, qname, query)
        _check_computes(doc_dir, qname, query)
        _check_measure_fns(doc_dir, qname, query)
        _check_derive_apply(doc_dir, qname, query)
        _check_parameter_values(doc_dir, qname, query)
        _check_source_version(doc_dir, qname, query)

        raw_join = query.get("join")
        if raw_join is not None and not isinstance(raw_join, list):
            fail(
                f"{doc_dir.relative_to(ROOT)}: o `join` de '{qname}' não é uma lista: "
                f"{raw_join!r}"
            )
            raw_join = []

        for join_index, join in enumerate(raw_join or []):
            if not isinstance(join, dict):
                fail(f"{doc_dir.relative_to(ROOT)}: join[{join_index}] de '{qname}' não é um mapa")
                continue

            target_query = join.get("query")
            if target_query is not None and not isinstance(target_query, str):
                fail(f"{doc_dir.relative_to(ROOT)}: consulta '{qname}' junta com {target_query!r}, que não é um nome")
                continue
            if target_query is not None and target_query not in known:
                fail(f"{doc_dir.relative_to(ROOT)}: consulta '{qname}' junta com '{target_query}', que não existe")

            if target_query is None and not join.get("table"):
                fail(f"{doc_dir.relative_to(ROOT)}: join de '{qname}' não nomeia nem table nem query")

            # Junte que volta a si por `from` ou por outro junte (o auto-junte incluso) não
            # tem conjunto de colunas: produced_columns responde "não sei" e a conferência se cala.
            if target_query in by_name and _reaches(by_name, target_query, qname):
                fail(
                    f"{doc_dir.relative_to(ROOT)}: consultas em ciclo por `join`: '{qname}' junta com "
                    f"'{target_query}', que depende dela de volta"
                )

            # O que um join de TABELA traz: só as colunas nomeadas, com o nome que a
            # consulta lê. Sem `columns` ele não traz nada; num join de consulta as
            # colunas já são dela. É a mesma recusa do motor (readJoinColumns).
            columns = join.get("columns")
            if join.get("table") and (not isinstance(columns, dict) or not columns
                                      or not all(isinstance(k, str) and isinstance(v, str) and k and v
                                                 for k, v in columns.items())):
                fail(
                    f"{doc_dir.relative_to(ROOT)}: join de '{qname}' com a tabela "
                    f"'{join.get('table')}' não diz que colunas traz (`columns`: nome → coluna)"
                )
            if target_query is not None and columns is not None:
                fail(f"{doc_dir.relative_to(ROOT)}: join de '{qname}' com uma consulta declara `columns`; as colunas já são dela")

            # `match`, não `on`: YAML 1.1 lê `on` como booleano — inclusive como
            # CHAVE — e a cláusula sumiria no parse sem erro nenhum.
            if not join.get("match"):
                fail(f"{doc_dir.relative_to(ROOT)}: join de '{qname}' sem cláusula match")
            # YAML 1.1 converte a chave `on` no booleano True, então `"on" in join`
            # nunca é verdadeiro. Testar a PRESENÇA da chave True e não o valor: um
            # `on:` sem valor produziria True->None e escaparia de um teste por valor.
            if True in join or "on" in join:
                fail(
                    f"{doc_dir.relative_to(ROOT)}: join de '{qname}' usa a chave 'on', "
                    f"que YAML 1.1 lê como booleano — use 'match'"
                )


def _reaches(by_name: dict[str, dict], start: str, goal: str) -> bool:
    """`goal` é `start` ou algo de que `start` depende, por `from` ou por junte de consulta."""
    pending, visited = [start], set()

    while pending:
        current = pending.pop()
        if current == goal:
            return True
        if current in visited or current not in by_name:
            continue

        visited.add(current)
        query = by_name[current]
        joins = query.get("join")
        pending.append(query.get("from"))
        if isinstance(joins, list):
            pending.extend(j.get("query") for j in joins if isinstance(j, dict))

    return False


def check_ispb_block(doc_dir: Path) -> None:
    """O trecho que troca ISPB por código COMPE é EXATAMENTE o que tools/ispb_compe.py
    gera da lista de participantes do STR publicada em br/bcb/simba/tabelas/.

    Escrito ou retocado à mão, ele erra em silêncio: um código trocado manda a
    contraparte para outro banco, e a guarda de ISPB vazio removida faz o vazio virar
    00000000, que é o Banco do Brasil.
    """
    path = doc_dir / "template.tpl"
    if not path.is_file():
        return
    with path.open(encoding="utf-8", newline="") as handle:
        text = handle.read()
    if "ISPB_COMPE_BLOCK" not in text:
        return

    import ispb_compe

    if ispb_compe.malformed_markers(text):
        fail(f"{doc_dir.relative_to(ROOT)}: o template menciona ISPB_COMPE_BLOCK fora de uma marca bem escrita "
             f"(`{{# ISPB_COMPE_BLOCK: <expressao> #}}` ... `{ispb_compe.END}`); o trecho ao lado nao seria conferido")
        return

    try:
        expected = ispb_compe.expected_template(text, ispb_compe.read_codes())
    except (OSError, ispb_compe.TableError) as problem:
        fail(f"{doc_dir.relative_to(ROOT)}: o trecho ISPB→COMPE não pôde ser conferido contra a tabela do STR: {problem}")
        return
    if text != expected:
        fail(f"{doc_dir.relative_to(ROOT)}: o trecho ISPB→COMPE do template não é o que tools/ispb_compe.py "
             "gera da tabela do STR; regere")


def check_cnpj_block(doc_dir: Path) -> None:
    """Os trechos que trocam ISPB pelo CNPJ da instituição (campo 19) e escrevem o motivo do
    CNPJ em branco (campo 18) são EXATAMENTE o que tools/ispb_cnpj.py gera da lista de
    participantes do Pix publicada em br/bcb/simba/tabelas/.

    Escrito ou retocado à mão, o trecho erra em silêncio: um CNPJ trocado põe a contraparte
    em outra instituição, e um ISPB fora da lista sairia em branco sem o motivo.
    """
    path = doc_dir / "template.tpl"
    if not path.is_file():
        return
    with path.open(encoding="utf-8", newline="") as handle:
        text = handle.read()

    import ispb_cnpj

    if not any(token in text for token in ispb_cnpj.TOKENS):
        return
    if ispb_cnpj.malformed_markers(text):
        fail(f"{doc_dir.relative_to(ROOT)}: o template menciona ISPB_CNPJ_BLOCK ou ISPB_CNPJ_REASON fora de uma marca "
             f"bem escrita (`{{# ISPB_CNPJ_BLOCK: <expressao> #}}` ... `{ispb_cnpj.END}`, "
             f"`{{# ISPB_CNPJ_REASON: <expressao> <observacao> #}}` ... `{ispb_cnpj.END_REASON}`); "
             "o trecho ao lado nao seria conferido")
        return

    try:
        expected = ispb_cnpj.expected_template(text, ispb_cnpj.read_cnpjs())
    except (OSError, ispb_cnpj.TableError) as problem:
        fail(f"{doc_dir.relative_to(ROOT)}: o trecho ISPB→CNPJ não pôde ser conferido contra a lista do Pix: {problem}")
        return
    if text != expected:
        fail(f"{doc_dir.relative_to(ROOT)}: o trecho ISPB→CNPJ do template não é o que tools/ispb_cnpj.py "
             "gera da lista de participantes do Pix; regere")


def check_template_parses(doc_dir: Path) -> None:
    """Regras do MOTOR de template que uma leitura por regex não pega.

    Existe porque um template pode passar em toda conferência desta ferramenta e
    ser irreceptível pelo motor. Aconteceu: o pongo2 não aceita salto de linha
    dentro de `{# ... #}`, e os dois primeiros templates deste repositório foram
    commitados com cabeçalho multi-linha — ilegíveis pelo renderer, com o CI verde,
    porque a conferência apenas REMOVIA os comentários por regex sem nunca parsear.

    Não é um parser: é a lista das regras do motor que já nos morderam. Cada nova
    entra aqui quando morder.
    """
    template = doc_dir / "template.tpl"
    if not template.exists():
        return

    body = template.read_text(encoding="utf-8")

    for match in re.finditer(r"\{#.*?#\}", body, flags=re.DOTALL):
        if "\n" in match.group(0):
            line = body[: match.start()].count("\n") + 1
            fail(
                f"{doc_dir.relative_to(ROOT)}: comentário multi-linha na linha {line} — "
                f"o pongo2 recusa salto de linha dentro de {{# #}} "
                f'("Newline not permitted in a single-line comment"). '
                f"Use um comentário por linha."
            )

    # Um `{#` sem fechamento leva o resto do arquivo embora, silenciosamente.
    if body.count("{#") != body.count("#}"):
        fail(
            f"{doc_dir.relative_to(ROOT)}: comentários desbalanceados "
            f"({body.count('{#')} aberturas, {body.count('#}')} fechamentos)"
        )


def check_parent_match(doc_dir: Path, contract: dict, binding: dict) -> None:
    """Todo filho que lê consulta sob pai que não é singleton de topo declara COM QUE COLUNA se aninha.

    Sem isso o motor tem linhas filhas soltas e nenhum critério para colocá-las sob
    a linha certa do pai: o arquivo sai com a hierarquia embaralhada, cada bloco
    somando o que não é dele — e a adjacência que o leiaute exige é impossível de
    produzir. O exemplo original tinha três consultas planas sem chave de ligação,
    e nenhuma conferência daqui reclamou.
    """
    declared, _ = declared_names(contract)
    by_name = {d["name"]: d for d in datasets_of(contract)}
    bound = binding.get("datasets", {})

    for ds in datasets_of(contract):
        parent = child_parent(ds)
        if parent is None:
            continue

        name = ds["name"]
        entry = bound.get(name) if isinstance(bound, dict) else None
        if not isinstance(entry, dict):
            continue  # a forma do conjunto é recusada em check_binding_example

        parent_match = entry.get("parentMatch")
        # Como no motor: só um filho que LÊ consulta precisa dizer com que coluna se
        # aninha. Um sem consulta (uma lista sob o singleton) tem as linhas do
        # próprio mapeamento, todas sob a única linha do pai.
        reads = entry.get("from") if isinstance(entry, dict) else None
        if not parent_match and not (isinstance(reads, dict) and reads.get("query")):
            continue
        # Como no motor (checkParentShape): um pai singleton de topo é dono de toda linha filha.
        if not parent_match and _hangs_from_top_singleton(ds, by_name):
            continue
        if not parent_match:
            fail(
                f"{doc_dir.relative_to(ROOT)}: {name} é childOf de {parent} e o "
                f"binding não declara parentMatch — as linhas filhas não têm como "
                f"ser aninhadas sob a linha certa do pai"
            )
            continue

        if not isinstance(parent_match, dict):
            fail(f"{doc_dir.relative_to(ROOT)}: {name}.parentMatch é {parent_match!r}; é um mapa de cada "
                 f"chave do pai à coluna que a carrega")
            continue

        for parent_field in parent_match:
            if parent_field not in declared.get(parent, set()):
                fail(
                    f"{doc_dir.relative_to(ROOT)}: {name}.parentMatch aninha por "
                    f"'{parent_field}', que o conjunto pai {parent} não declara"
                )

        # espelha o laço sobre parent.Grain.Keys em plan.go (checkParentMatch): a linha do pai é
        # identificada pelo grão INTEIRO, e um pareamento que omite uma chave pendura as linhas
        # filhas num pai que ninguém escolheu.
        parent_ds = next((d for d in datasets_of(contract) if d.get("name") == parent), None)
        grain = parent_ds.get("grain") if isinstance(parent_ds, dict) else None
        if isinstance(parent_match, dict) and isinstance(grain, list):
            for key in grain:
                if isinstance(key, str) and not parent_match.get(key):
                    fail(
                        f"{doc_dir.relative_to(ROOT)}: {name}.parentMatch não diz que coluna carrega "
                        f"'{key}', e uma linha de {parent} é identificada por {', '.join(map(str, grain))}, "
                        f"todas; um pareamento sem uma das chaves pendura as linhas num pai que ninguém escolheu"
                    )
                elif isinstance(key, str) and not _pairing_field(ds, entry, key, parent_match.get(key)):
                    # espelha pairingField: o pareamento nomeia uma coluna, e as linhas pareadas
                    # carregam campos; sem um campo do filho que leia a coluna, nenhuma linha
                    # carrega a chave e todas ficam sem pai.
                    fail(
                        f"{doc_dir.relative_to(ROOT)}: {name}.parentMatch pareia '{key}' de {parent} pela "
                        f"coluna {parent_match.get(key)!r}, e nenhum campo de {name} é essa coluna nem a lê "
                        f"da consulta do conjunto; mapeie um campo de {name} dessa coluna"
                    )


def _check_query_joins(doc_dir: Path, binding: dict) -> None:
    """Um junte de consulta lê o que os dois lados entregam, e nenhum nome sai dos dois.

    espelha refuseUnjoinableQueries e claimBroughtNames: a consulta que junta tem de
    saber o que as suas linhas carregam (seleciona, agrupa, ou compõe sobre uma que o
    faz), a parceira também, e um nome que a parceira traz e a consulta já entrega,
    sem ser o par do junte, seria lido do lado errado.
    """
    queries = {q["name"]: q for q in query_list(binding) if isinstance(q.get("name"), str)}

    for qname, query in queries.items():
        joins = [j for j in query.get("join") or [] if isinstance(j, dict) and isinstance(j.get("query"), str)] \
            if isinstance(query.get("join"), list) else []
        if not joins:
            continue
        at = f"{doc_dir.relative_to(ROOT)}: consulta '{qname}'.join"

        base = query.get("from")
        if base is None:
            own = own_columns(query, queries)
        else:
            own = _readable_columns(base, queries) if isinstance(base, str) else None
            if own is not None:
                own = own | (_as_names(query.get("compute")) or set()) | (_as_names(query.get("derive")) or set())
        if own is None:
            if base is not None:
                fail(f"{at} junta uma consulta, e o que a consulta sobre a qual ela compõe entrega não é "
                     f"conhecido; acrescente um select a '{base}'")
            else:
                fail(f"{at} junta uma consulta mas nem seleciona nem agrupa, então o que ela entrega não é "
                     f"conhecido; acrescente um select a '{qname}'")
            continue

        # O que o motor devolve com ou sem select: as colunas dos juntes de tabela e os computes.
        engine_names = set(own) | (_as_names(query.get("compute")) or set())
        for join in query.get("join"):
            if isinstance(join, dict) and isinstance(join.get("columns"), dict):
                engine_names |= {c for c in join["columns"] if isinstance(c, str)}

        brought: dict[str, str] = {}
        for join in joins:
            partner = join["query"]
            if partner == qname or partner not in queries:
                continue  # o auto-junte e a parceira inexistente já são recusados em check_binding_queries
            theirs = _readable_columns(partner, queries)
            if theirs is None:
                fail(f"{at} traz '{partner}', que nem seleciona nem agrupa, então o que ela traz não é "
                     "conhecido; acrescente um select a ela")
                continue
            match = join.get("match") if isinstance(join.get("match"), dict) else {}
            for name in sorted(theirs):
                if name in brought:
                    fail(f"{at} traz '{name}' de '{brought[name]}' e de '{partner}'; um nome, um valor")
                    continue
                brought[name] = partner
                if name in engine_names and match.get(name) != name:
                    fail(f"{at} traz '{name}' de '{partner}', que '{qname}' também entrega; um nome, um valor")


def _queries_read_by_sets(binding: dict) -> set[str]:
    """Toda consulta cujas linhas algum conjunto usa (espelha queriesReadBySets).

    A de cada fonte e as que os campos leem; depois, pelas que essas leem, toda consulta
    sobre a qual uma compõe, que junta, que abre um total corrido, que a estreita, ou
    de cujos valores um filtro lê, a qualquer profundidade.
    """
    queries = {q["name"]: q for q in query_list(binding) if isinstance(q.get("name"), str)}
    bound = binding.get("datasets")
    pending: list[str] = []
    read: set[str] = set()

    def mark(name: object) -> None:
        if isinstance(name, str) and name and name not in read:
            read.add(name)
            pending.append(name)

    for entry in bound.values() if isinstance(bound, dict) else []:
        for source in _sources(entry):
            mark(_source_query(source))
            fields = source.get("fields")
            for spec in fields.values() if isinstance(fields, dict) else []:
                if not isinstance(spec, dict):
                    continue
                classes = spec.get("byRowClass")
                for item in [spec] + (classes if isinstance(classes, list) else []):
                    if isinstance(item, dict) and item.get("from") == "query":
                        mark(item.get("query"))

    def upstreams(conditions: object) -> None:
        for condition in conditions if isinstance(conditions, list) else []:
            if not isinstance(condition, dict):
                continue
            upstreams(condition.get("anyOf"))
            upstreams(condition.get("allOf"))
            values = condition.get("values")
            for value in values if isinstance(values, list) else []:
                if isinstance(value, dict) and "query" in value:
                    mark(value.get("query"))

    while pending:
        query = queries.get(pending.pop())
        if query is None:
            continue
        mark(query.get("from"))
        for join in query.get("join") if isinstance(query.get("join"), list) else []:
            if isinstance(join, dict):
                mark(join.get("query"))
        aggregate = _aggregation(query)
        running = aggregate.get("running") if aggregate else None
        for total in running if isinstance(running, list) else []:
            opening = total.get("opening") if isinstance(total, dict) else None
            if isinstance(opening, dict):
                mark(opening.get("query"))
        narrow = query.get("narrowBy")
        if isinstance(narrow, dict):
            mark(narrow.get("query"))
        upstreams(query.get("filters"))

    return read


def _check_unexecuted_constructs(doc_dir: Path, contract: dict, binding: dict, written: dict) -> None:
    """Um binding de referência usa só o que o motor executa (espelha unsupportedIn).

    O motor carrega e guarda o que ainda não executa, e o diz no plano; numa consulta
    que um conjunto lê, a geração para nele. O binding de referência é o que o cliente
    copia, então ele não pode ensinar o que não roda: o motor de conformidade o recusa.
    Uma consulta que nenhum conjunto lê não é extraída, e o que só ela usa não para nada.
    O having é a exceção que roda, e só numa forma (`_having_is_executed`); qualquer outra
    o motor guarda e não executa. O valor dele vale pelo texto escrito (`written`).
    """
    read = _queries_read_by_sets(binding)
    split_sources = _split_source_queries(contract, binding)
    raw = binding.get("queries")
    positions = {id(q): i for i, q in enumerate(raw)} if isinstance(raw, list) else {}

    for query in query_list(binding):
        qname = query.get("name")
        if not isinstance(qname, str) or qname not in read:
            continue
        at = f"{doc_dir.relative_to(ROOT)}: consulta '{qname}'"
        if query.get("having") and not _having_is_executed(
                query, split_sources, written.get(positions.get(id(query)), [])):
            fail(f"{at} declara having, e o motor o executa só numa leitura agregada de uma tabela, "
                 "comparando uma medida (sum, count ou countDistinct) da própria consulta com um número "
                 "escrito, por eq, gt, gte, lt ou lte, e não numa fonte do conjunto dividido; um conjunto "
                 "lê esta consulta, e a geração pararia nela. Reduza os grupos numa composição sobre a leitura")
        filters = query.get("filters")
        if isinstance(filters, list) and any(
                isinstance(c, dict) and ("anyOf" in c or "allOf" in c) for c in filters):
            fail(f"{at} combina condições num filtro (anyOf/allOf), e o motor ainda não executa um filtro "
                 "combinado; escreva cada condição à parte")
        if query.get("from") is not None:
            joins = query.get("join") if isinstance(query.get("join"), list) else []
            if any(isinstance(j, dict) and j.get("table") for j in joins) or query.get("select"):
                fail(f"{at} compõe sobre '{query.get('from')}' e junta uma tabela ou seleciona; uma composição "
                     "lê as linhas de outra consulta, não tem tabela a juntar, e o select sobre elas o motor "
                     "ainda não executa")


# O que strings.TrimSpace corta e `unicode.IsSpace` chama de espaço (a palavra de uma tag parte aqui): não é o
# str.strip() nem o str.isspace() do Python, que também leem \x1c a \x1f como espaço.
GO_TRIM_SPACE = "\t\n\v\f\r \x85\xa0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000"
# O que strconv.ParseInt (base 10) aceita: sinal ASCII opcional e algarismos ASCII, sem `_` nem `0x`.
GO_INTEGER = re.compile(r"[+-]?[0-9]+", re.ASCII)
MAX_AMOUNT_EXPONENT = 1000


def _reads_as_amount(text: str) -> bool:
    """Se o motor lê o texto como número (porta exata de model.ParseAmount e BoundAmount).

    `decimal.NewFromString(strings.TrimSpace(texto))`: o primeiro `e` ou `E` separa o expoente, que
    cabe em 32 bits e é um inteiro de base 10; o resto tem no máximo um `.`, e sem ele sobram algarismos
    com sinal opcional (`5.` e `.-5` valem; `.`, `-` e `1_000` não). O expoente do decimal, o escrito
    menos as casas depois do `.`, fica em ±1000 (`1e1001` recusa). Nada de int(), float() ou Decimal():
    cada um aceita o que o motor recusa (`_`, algarismos Unicode, `inf`, `nan`).
    """
    value = text.strip(GO_TRIM_SPACE)
    exponent = 0
    for index, char in enumerate(value):
        if char in "eE":
            written = value[index + 1:]
            if not GO_INTEGER.fullmatch(written):
                return False
            digits = written.lstrip("+-").lstrip("0")
            if len(digits) > 10:  # além de 32 bits sem montar o int (o Python 3.11+ recusa mais de 4300 algarismos)
                return False
            exponent = -int(digits or "0") if written.startswith("-") else int(digits or "0")
            if not -2**31 <= exponent < 2**31:
                return False
            value = value[:index]
            break
    if value.count(".") > 1:
        return False
    if "." in value:
        point = value.index(".")
        exponent -= len(value) - point - 1
        value = value[:point] + value[point + 1:]
    if not GO_INTEGER.fullmatch(value):
        return False
    return -MAX_AMOUNT_EXPONENT <= exponent <= MAX_AMOUNT_EXPONENT


def _having_is_executed(query: dict, split_sources: set[str], texts: list) -> bool:
    """Se o motor executa o having desta consulta (espelha executedHaving e HavingConditions).

    Roda numa consulta sem `from` (uma composição nunca o roda) que não é fonte do conjunto
    dividido, com `aggregate`, e cada condição uma folha de UM valor, número, num operador
    de HAVING_OPERATORS, sobre o `as` de uma medida do MESMO aggregate que não é `only`.
    O valor é um número pelo texto como foi ESCRITO (`texts`, de _having_as_written), como o motor
    o lê (model.ParseAmount): `0x1A` não é número, mesmo que o YAML o leia como 26. Condição sem
    texto não executa. Qualquer forma errada é "não executa", nunca um estouro.
    """
    having = query.get("having")
    aggregate = _aggregation(query)
    if (aggregate is None or query.get("from") is not None or not isinstance(having, list) or not having
            or (isinstance(query.get("name"), str) and query["name"] in split_sources)):
        return False
    measures = aggregate.get("measures")
    if not isinstance(measures, list):
        return False
    runnable = {m.get("as") for m in measures
                if isinstance(m, dict) and isinstance(m.get("as"), str) and m.get("fn") != "only"}

    for position, condition in enumerate(having):
        if not isinstance(condition, dict) or "anyOf" in condition or "allOf" in condition:
            return False
        values = condition.get("values")
        text = texts[position] if position < len(texts) else None
        field, operator = condition.get("field"), condition.get("operator")
        if (not isinstance(operator, str) or operator not in HAVING_OPERATORS
                or not isinstance(field, str) or field not in runnable
                or not isinstance(values, list) or len(values) != 1
                or not isinstance(text, list) or len(text) != 1 or not _reads_as_amount(text[0])):
            return False

    return True


def _pairing_field(ds: dict, entry: dict, key: str, column: object) -> bool:
    """Se um campo do filho carrega nas linhas a coluna que o parentMatch nomeia (espelha pairingField)."""
    if not isinstance(column, str):
        return True  # a forma da coluna é recusada pela sobrevivência de colunas, não aqui
    declared = {f.get("name") for f in fields_of(ds) if isinstance(f, dict)}
    own = _source_query(entry)
    if column in declared or own is None:
        return True
    fields = entry.get("fields") if isinstance(entry.get("fields"), dict) else {}
    for name, spec in fields.items():
        if (name in declared and isinstance(spec, dict) and spec.get("from") == "query"
                and spec.get("column") == column and spec.get("query") in (None, "", own)):
            return True
    return False


def _aggregation(query: object) -> dict | None:
    """A agregação de uma consulta, ou None quando não há uma LEGÍVEL.

    Três leitores precisam dela e o YAML entrega qualquer forma. A RECUSA vive num
    só lugar — `check_binding_queries`, que tem o nome da consulta para dizer de qual
    se trata; aqui e nos demais a forma errada vira ausência, e a ferramenta reprova
    em vez de estourar.
    """
    if not isinstance(query, dict):
        return None

    aggregate = query.get("aggregate")

    return aggregate if isinstance(aggregate, dict) else None


def _check_field_parameter(where: str, name: object, multiple: set[str]) -> None:
    """Um campo `from: parameter` nomeia UM parâmetro, e ele não é uma lista.

    Uma lista (`multiple`) é o conjunto de um filtro, nunca o valor de um campo:
    escrita numa célula, viraria o texto da lista inteira. A forma vem antes: um
    nome que não é texto não pode nem ser procurado entre as listas.
    """
    if not isinstance(name, str) or not name:
        fail(f"{where} resolve por parameter com parameter {name!r}; parameter é o nome de um parâmetro, em texto")
    elif name in multiple:
        fail(f"{where} escreve o parâmetro '{name}', que é uma lista (multiple); um campo recebe um valor só")


def _as_names(items: object) -> set[str] | None:
    """Os `as` de uma lista de colunas calculadas; None se a forma não é uma lista de mapas."""
    if items is None:
        return set()
    if not isinstance(items, list):
        return None
    return {i["as"] for i in items if isinstance(i, dict) and isinstance(i.get("as"), str) and i["as"]}


MEASURE_KEYS = {"as", "fn", "of"}
# As funções que o motor calcula numa medida (dataset.IsMeasureFn): soma, o valor único,
# a contagem das linhas com `of` não nulo e a dos valores diferentes e não nulos.
MEASURE_FNS = ("sum", "only", "count", "countDistinct")
# Os operadores com que o motor executa um having (HavingOperators).
HAVING_OPERATORS = ("eq", "gt", "gte", "lt", "lte")
DERIVE_REQUIRED = ("as", "from", "apply")
DERIVE_KEYS = set(DERIVE_REQUIRED) | {"civilDate"}
# As transformações que o motor EXECUTA numa derivada (binding.DeriveApplyMonth e
# DeriveApplyPreviousBusinessDayEnd). O motor guarda outra e a nomeia não suportada; o
# catálogo a recusa, porque um binding de referência executa.
DERIVE_APPLY = ("month", "previousBusinessDayEnd")
# A que só uma composição executa, e que lê o calendário de dias úteis do contrato.
DERIVE_COMPOSITION_ONLY = ("previousBusinessDayEnd",)
RUNNING_KEYS = {"as", "of", "along", "span", "opening"}
RUNNING_SPAN_KEYS = {"parameter", "of"}
RUNNING_SPANS = ("semester", "year")
OPENING_KEYS = {"query", "match", "column"}
PARTITION_KEYS = {"column"}
NARROW_BY_KEYS = {"column", "query", "as"}


def _texts(items: object) -> list[str]:
    """Os itens de texto de uma lista; nada quando não é lista."""
    return [item for item in items if isinstance(item, str)] if isinstance(items, list) else []


def _check_measure_fns(doc_dir: Path, qname: str, query: dict) -> None:
    """Uma medida é as, fn e of, e fn é uma função que o motor calcula (as de MEASURE_FNS: `sum`, `only`, `count`, `countDistinct`).

    espelha readMeasure e dataset.Spec.Validate: uma função desconhecida seria
    ignorada, e o arquivo levaria uma soma com o nome de outra coisa.
    """
    aggregate = _aggregation(query)
    measures = aggregate.get("measures") if aggregate else None
    where = f"{doc_dir.relative_to(ROOT)}: consulta '{qname}'"
    if measures is not None and not isinstance(measures, list):
        fail(f"{where}: as medidas são {measures!r}; aggregate.measures é a lista das medidas")
    if not isinstance(measures, list):
        return

    seen: set[str] = set()
    for index, measure in enumerate(measures):
        if not isinstance(measure, dict):
            fail(f"{where}: a medida #{index + 1} é {measure!r}; uma medida é um mapeamento de as, fn e of")
            continue
        unknown = sorted(str(key) for key in set(measure) - MEASURE_KEYS - set(REMOVED_MEASURE_KEYS))
        if unknown:
            fail(f"{where}: a medida #{index + 1} declara {unknown}, que o motor não conhece; uma medida é as, fn e of")
        name = measure.get("as")
        if not isinstance(name, str) or not name:
            fail(f"{where}: a medida #{index + 1} tem as {name!r}; o nome da medida é o que um campo lê")
            name = f"#{index + 1}"
        elif name in seen:
            fail(f"{where}: calcula a medida '{name}' duas vezes; a segunda substituiria a primeira")
        seen.add(name)
        fn = measure.get("fn")
        if not isinstance(fn, str) or fn not in MEASURE_FNS:
            fail(f"{where}: a medida '{name}' tem fn {fn!r}; o motor calcula {list(MEASURE_FNS)}, e uma função "
                 "que ele não conhece seria ignorada, saindo uma soma com o nome de outra coisa")
        if not isinstance(measure.get("of"), str) or not measure.get("of"):
            fail(f"{where}: a medida '{name}' tem of {measure.get('of')!r}; of é a coluna sobre que ela é calculada")


def _check_derive_apply(doc_dir: Path, qname: str, query: dict) -> None:
    """Uma derivada é as, from e apply (e civilDate, opcional), e apply é o que o motor
    executa: `month` ou `previousBusinessDayEnd`.

    espelha readDerives; o motor guarda outro `apply` e o nomeia não suportado, e o
    catálogo o recusa de vez: um binding de referência é um que gera. Onde cada um pode
    estar, e o calendário que o segundo lê, é de _check_row_calendar.
    """
    if "derive" not in query:
        return

    where = f"{doc_dir.relative_to(ROOT)}: consulta '{qname}'"
    derives = query.get("derive")
    if not isinstance(derives, list):
        fail(f"{where}: derive é {derives!r}; derive é a lista das colunas calculadas de outras")
        return

    for index, derive in enumerate(derives):
        if not isinstance(derive, dict):
            fail(f"{where}: a derivada #{index + 1} é {derive!r}; uma derivada é um mapeamento de as, from e apply")
            continue
        unknown = sorted(str(key) for key in set(derive) - DERIVE_KEYS)
        if unknown:
            fail(f"{where}: a derivada #{index + 1} declara {unknown}, que o motor não conhece; uma derivada é "
                 "as, from e apply (e civilDate)")
        for key in DERIVE_REQUIRED:
            value = derive.get(key)
            if not isinstance(value, str) or not value:
                fail(f"{where}: a derivada #{index + 1} tem {key} {value!r}; as, from e apply são texto")
        if "civilDate" in derive and not isinstance(derive["civilDate"], bool):
            fail(f"{where}: a derivada #{index + 1} tem civilDate {derive['civilDate']!r}; é true ou false")
        apply = derive.get("apply")
        if isinstance(apply, str) and apply and apply not in DERIVE_APPLY:
            fail(f"{where}: a derivada '{derive.get('as')}' aplica {apply!r}; o motor executa só "
                 f"{list(DERIVE_APPLY)} (o mês de um instante e o fim do dia útil anterior), e um binding de "
                 "referência gera")


COLUMN_VALUE_OPERATORS = ("eq", "gt", "gte", "lt", "lte", "nin")
# A família de valor que cada derivada escreve (derivedFamily): o mês é texto, e o fim do
# dia útil é um instante que guarda o fuso.
DERIVE_FAMILY = {"month": "texto", "previousBusinessDayEnd": "instante"}


def _derived_months_along_the_chain(queries: dict[str, dict], query: dict) -> set[str]:
    """Os nomes que são um mês derivado na consulta ou ao longo da sua cadeia `from`.

    espelha derivedAlongTheChain: só `month` guarda um mês; `previousBusinessDayEnd` guarda um instante.
    """
    months: set[str] = set()
    seen: set[object] = set()
    walking: object = query
    while isinstance(walking, dict) and walking.get("name") not in seen:
        seen.add(walking.get("name"))
        for derive in walking.get("derive") if isinstance(walking.get("derive"), list) else []:
            if isinstance(derive, dict) and derive.get("apply") == "month" and isinstance(derive.get("as"), str):
                months.add(derive["as"])
        following = walking.get("from")
        walking = queries.get(following) if isinstance(following, str) else None
    return months


def _check_row_calendar(doc_dir: Path, contract: dict, binding: dict) -> None:
    """O que o motor confere na derivada por linha e na comparação de duas colunas.

    espelha refuseDerivesWithoutACalendar, refuseColumnValuesOutOfPlace e
    refuseIncomparableDerivedColumns:

    - `previousBusinessDayEnd` só numa composição (numa leitura de tabela, o motor a nomeia
      não suportada) e só num contrato que publica calendário (metadata.sourceOfTruth.calendar);
    - `civilDate` numa derivada só numa composição;
    - `values: [{column: x}]` compara uma coluna com outra da mesma linha: só numa
      composição, só em filters, sem anyOf/allOf, sem civilDate, um valor só, e com eq, gt,
      gte, lt, lte ou nin; duas derivadas de famílias diferentes (um mês e um instante) não
      se comparam.
    """
    where = doc_dir.relative_to(ROOT)
    calendar = source_of_truth(contract, "calendar")
    queries = {q["name"]: q for q in query_list(binding) if isinstance(q.get("name"), str)}

    for qname, query in queries.items():
        at = f"{where}: consulta '{qname}'"
        derives = query.get("derive")
        months = _derived_months_along_the_chain(queries, query)
        named: set[str] = set()
        for derive in derives if isinstance(derives, list) else []:
            if not isinstance(derive, dict):
                continue
            # espelha refuseAmbiguousDerives: um nome, um valor; e um mês não é lido como instante.
            as_name = derive.get("as")
            if isinstance(as_name, str) and as_name:
                if as_name in named:
                    fail(f"{at}: a derivada '{as_name}' é derivada duas vezes; um nome, um valor")
                named.add(as_name)
                for join in query.get("join") if isinstance(query.get("join"), list) else []:
                    brought = join.get("columns") if isinstance(join, dict) else None
                    if isinstance(brought, dict) and as_name in brought:
                        fail(f"{at}: a derivada '{as_name}' é também uma coluna que o junte de "
                             f"'{join.get('table')}' traz; um nome, um valor")
            source = derive.get("from")
            if isinstance(source, str) and source in months:
                fail(f"{at}: a derivada '{as_name}' deriva de '{source}', que já é um mês derivado: ela guarda "
                     "um mês, não um instante; derive do instante de que '" + source + "' foi derivada")
            if isinstance(derive.get("apply"), str) and derive["apply"] in DERIVE_COMPOSITION_ONLY:
                if query.get("from") is None:
                    fail(f"{at}: a derivada '{derive.get('as')}' aplica {derive.get('apply')!r} numa leitura de "
                         "tabela; só uma composição (from) a executa, sobre as linhas da base")
                if calendar is None:
                    fail(f"{at}: a derivada '{derive.get('as')}' deriva o fim do dia útil anterior, e o contrato "
                         "não publica calendário (metadata.sourceOfTruth.calendar)")
            if derive.get("civilDate") is True and query.get("from") is None:
                fail(f"{at}: a derivada '{derive.get('as')}' marca civilDate numa leitura de tabela; só uma "
                     "composição a executa")

        def walk(conditions: object, nested: bool, having: bool) -> None:
            for condition in conditions if isinstance(conditions, list) else []:
                if not isinstance(condition, dict):
                    continue
                walk(condition.get("anyOf"), True, having)
                walk(condition.get("allOf"), True, having)
                values = condition.get("values")
                columns = [v for v in values if isinstance(v, dict) and "column" in v and "query" not in v
                           and "parameter" not in v] if isinstance(values, list) else []
                if not columns:
                    continue
                here = f"{at}: filtro '{condition.get('field')}'"
                if len(columns) > 1 or len(columns) != len(values):
                    fail(f"{here} compara com uma coluna da linha e com outros valores (ou com duas colunas); "
                         "uma condição lê uma coluna da linha, e só ela")
                if set(columns[0]) != {"column"} or not isinstance(columns[0]["column"], str) or not columns[0]["column"]:
                    fail(f"{here}: um valor lido de outra coluna é só column, o nome dela, em texto")
                if query.get("from") is None:
                    fail(f"{here} compara com a coluna '{columns[0].get('column')}' da mesma linha numa leitura de "
                         "tabela, que filtra antes de juntar e derivar; compare as duas colunas numa composição "
                         "sobre a leitura (from)")
                elif having:
                    fail(f"{here} compara com uma coluna da linha em having; a comparação de duas colunas é "
                         "feita antes de agrupar, e vai em filters")
                elif nested:
                    fail(f"{here} compara com uma coluna da linha dentro de anyOf ou allOf; é uma condição "
                         "própria em filters")
                elif condition.get("civilDate") is True:
                    fail(f"{here} compara um dia civil com uma coluna da linha; civilDate compara um dia escrito "
                         "ou o de um parâmetro")
                if condition.get("operator") not in COLUMN_VALUE_OPERATORS:
                    fail(f"{here} compara com {condition.get('operator')!r} com uma coluna da linha; uma coluna se "
                         f"compara com outra com {', '.join(COLUMN_VALUE_OPERATORS)}")

        walk(query.get("filters"), False, False)
        walk(query.get("having"), False, True)

        if query.get("from") is None:
            continue
        families: dict[str, str] = {}
        walking, seen = query, set()
        while isinstance(walking, dict) and walking.get("name") not in seen:
            seen.add(walking.get("name"))
            for derive in walking.get("derive") if isinstance(walking.get("derive"), list) else []:
                if (isinstance(derive, dict) and isinstance(derive.get("apply"), str)
                        and isinstance(derive.get("as"), str) and derive["apply"] in DERIVE_FAMILY):
                    families.setdefault(derive["as"], DERIVE_FAMILY[derive["apply"]])
            following = walking.get("from")
            walking = queries.get(following) if isinstance(following, str) else None
        for condition in query.get("filters") if isinstance(query.get("filters"), list) else []:
            values = condition.get("values") if isinstance(condition, dict) else None
            if not isinstance(values, list) or len(values) != 1 or not isinstance(values[0], dict):
                continue
            field, other = condition.get("field"), values[0].get("column")
            left = families.get(field) if isinstance(field, str) else None
            right = families.get(other) if isinstance(other, str) else None
            if left and right and left != right:
                fail(f"{at}: filtro '{condition.get('field')}' compara com a coluna '{values[0].get('column')}' da "
                     f"linha, e uma é {left} e a outra {right}; duas famílias de valor que não querem dizer a "
                     "mesma leitura não se comparam")


def _readable_columns(name: str, queries: dict[str, dict], walking: frozenset[str] = frozenset()) -> set[str] | None:
    """O que as linhas finais de uma consulta carregam, quando ela seleciona ou agrupa
    (ou compõe sobre uma que o faz), mais o que os juntes de consulta trazem; None
    quando não se sabe.

    espelha readableOutputs: um junte de consulta não soma nada a uma composição que
    agrupa, porque ele acontece antes de agrupar.
    """
    query = queries.get(name)
    if query is None or name in walking:
        return None
    walking = walking | {name}

    columns = own_columns(query, queries)
    if columns is None:
        return None

    if query.get("from") is None or _aggregation(query) is None:
        joins = query.get("join") if isinstance(query.get("join"), list) else []
        for join in joins:
            partner = join.get("query") if isinstance(join, dict) else None
            if isinstance(partner, str):
                brought = _readable_columns(partner, queries, walking)
                if brought is not None:
                    columns = columns | brought

    return columns


def _check_running(doc_dir: Path, contract: dict, binding: dict) -> None:
    """Um total corrido (`aggregate.running`) é carregado como o motor o carrega.

    O total corrido soma, mês a mês ao longo de um período (`span`), uma medida `sum`
    da mesma agregação, ao longo da ÚLTIMA coluna do groupBy (a do mês), a partir de
    um saldo de abertura opcional lido de outra consulta. O motor o carrega em
    memória, então só numa composição. Cada recusa aqui é uma do motor: sem ela o
    binding passaria no CI e pararia na primeira geração.
    """
    queries = {q["name"]: q for q in query_list(binding) if isinstance(q.get("name"), str)}
    params = {p["name"]: p for p in parameters_of(contract)
              if isinstance(p, dict) and isinstance(p.get("name"), str)}

    for qname, query in queries.items():
        aggregate = _aggregation(query)
        if aggregate is None or "running" not in aggregate:
            continue

        where = f"{doc_dir.relative_to(ROOT)}: consulta '{qname}': aggregate.running"
        running = aggregate.get("running")
        if running is None:
            continue
        if not isinstance(running, list):
            fail(f"{where} é {running!r}; running é a lista dos totais carregados ao longo dos meses de um período")
            continue

        # espelha readRunning: a forma de cada total, antes do que ele significa
        totals = [total for index, total in enumerate(running) if _running_shape(f"{where}[{index}]", total)]
        if len(totals) != len(running) or not totals:
            continue

        # espelha refuseUnrunnableTotals
        if query.get("from") is None:
            fail(f"{where} carrega um total corrido sobre uma consulta lida de tabela; calcule-o numa composição "
                 "sobre ela, porque o motor carrega totais corridos em memória")
            continue

        group = _texts(aggregate.get("groupBy"))
        measures = [m for m in aggregate.get("measures") or [] if isinstance(m, dict)] \
            if isinstance(aggregate.get("measures"), list) else []
        names = group + [m.get("as") for m in measures] + [t["as"] for t in totals]
        sums = {m["as"] for m in measures if m.get("fn") == "sum" and isinstance(m.get("as"), str)}

        for total in totals:
            at = f"{where}.{total['as']}"
            span = total["span"]
            # espelha refuseRunningShape
            if names.count(total["as"]) > 1:
                fail(f"{at} é um nome que a agregação já dá; o segundo substituiria o primeiro em silêncio")
            elif total["of"] not in sums:
                fail(f"{at} carrega '{total['of']}', que não é uma medida 'sum' desta agregação")
            elif not group or group[-1] != total["along"]:
                fail(f"{at} é carregado ao longo de '{total['along']}', e um total corrido é carregado ao longo da "
                     "ÚLTIMA coluna do groupBy, a que tem o mês")
            elif span["parameter"] not in params:
                fail(f"{at} percorre o período do parâmetro '{span['parameter']}', que o contrato não declara")
            elif params[span["parameter"]].get("type") not in ("month", "date"):
                fail(f"{at} percorre o período do parâmetro '{span['parameter']}', do tipo "
                     f"{params[span['parameter']].get('type')!r}; só um month ou um date nomeia o mês em que o "
                     "período fecha")
            elif span["of"] not in RUNNING_SPANS:
                fail(f"{at} abre o período com {span['of']!r}; um total corrido anda desde o início de "
                     f"{' ou '.join(repr(s) for s in RUNNING_SPANS)}")
            elif span != totals[0]["span"]:
                fail(f"{at} percorre outro período que o de '{totals[0]['as']}'; os totais corridos de uma "
                     "agregação preenchem um período só")
            elif total.get("opening") is not None:
                _check_opening(at, qname, group[:-1], total["opening"], queries)


def _running_shape(at: str, total: object) -> bool:
    """A forma de um total corrido, como o motor a lê; False quando foi recusada."""
    if not isinstance(total, dict):
        fail(f"{at} é {total!r}; um total corrido é um mapeamento de as, of, along, span e opening")
        return False

    ok = True
    unknown = sorted(str(key) for key in set(total) - RUNNING_KEYS)
    if unknown:
        fail(f"{at} declara {unknown}, que o motor não conhece; um total corrido é as, of, along, span e opening")
        ok = False
    for key in ("as", "of", "along"):
        if not isinstance(total.get(key), str) or not total.get(key):
            fail(f"{at}.{key} é {total.get(key)!r}; as nomeia o total, of a medida 'sum' que ele carrega e along "
                 "a coluna do mês")
            ok = False

    span = total.get("span")
    if span is None:
        fail(f"{at} não nomeia span, então os meses ao longo dos quais ele é carregado não são conhecidos")
        ok = False
    elif not isinstance(span, dict):
        fail(f"{at}.span é {span!r}; span é um mapeamento de parameter e of")
        ok = False
    else:
        unknown = sorted(str(key) for key in set(span) - RUNNING_SPAN_KEYS)
        if unknown:
            fail(f"{at}.span declara {unknown}, que o motor não conhece; span é parameter e of")
            ok = False
        for key in sorted(RUNNING_SPAN_KEYS):
            if not isinstance(span.get(key), str) or not span.get(key):
                fail(f"{at}.span.{key} é {span.get(key)!r}; o período fecha no mês de um parâmetro (parameter) e "
                     "abre no início de um semestre ou ano (of)")
                ok = False

    if "opening" in total:
        opening = total.get("opening")
        if not isinstance(opening, dict):
            fail(f"{at}.opening é {opening!r}; opening é um mapeamento de query, match e column")
            return False
        unknown = sorted(str(key) for key in set(opening) - OPENING_KEYS)
        if unknown:
            fail(f"{at}.opening declara {unknown}, que o motor não conhece; opening é query, match e column")
            ok = False
        for key in ("query", "column"):
            if not isinstance(opening.get(key), str) or not opening.get(key):
                fail(f"{at}.opening.{key} é {opening.get(key)!r}; a abertura nomeia a consulta e a coluna de que "
                     "o valor é lido")
                ok = False
        match = opening.get("match")
        if (not isinstance(match, dict) or not match
                or not all(isinstance(k, str) and k and isinstance(v, str) and v for k, v in match.items())):
            fail(f"{at}.opening.match é {match!r}; match pareia cada coluna de partição desta agregação com a "
                 "coluna da consulta de abertura")
            ok = False

    return ok


def _check_opening(at: str, qname: str, partition: list[str], opening: dict, queries: dict[str, dict]) -> None:
    """A abertura nomeia a partição e tem valor (espelha refuseUnpairableOpening)."""
    at = f"{at}.opening"
    source = opening["query"]
    if source not in queries:
        fail(f"{at} aponta para a consulta '{source}', que o binding não declara")
        return
    if source == qname:
        fail(f"{at} abre o total corrido da própria consulta; ele abre das linhas de outra")
        return

    match = opening["match"]
    for mine in match:
        if mine not in partition:
            fail(f"{at} pareia '{mine}', que não é coluna de partição desta agregação; ela pareia {partition}")
            return
    for column in partition:
        if column not in match:
            fail(f"{at} não pareia a coluna de partição '{column}', então uma linha de abertura não nomeia partição")
            return

    theirs = _readable_columns(source, queries)
    if theirs is None:
        fail(f"{at} lê '{source}', que nem seleciona nem agrupa, então o que ela entrega não é conhecido; "
             "acrescente um select a ela")
        return
    for column in sorted(set(match.values())) + [opening["column"]]:
        if column not in theirs:
            fail(f"{at} lê '{column}' da consulta '{source}', que entrega {sorted(theirs)}")


def _sources(entry: object) -> list[dict]:
    """As fontes de um conjunto do binding: o próprio mapeamento e cada `also`."""
    if not isinstance(entry, dict):
        return []
    also = entry.get("also")
    return [entry] + ([source for source in also if isinstance(source, dict)] if isinstance(also, list) else [])


def _source_query(source: dict) -> str | None:
    raw = source.get("from")
    name = raw.get("query") if isinstance(raw, dict) else None
    return name if isinstance(name, str) and name else None


def _not_of_the_table(qname: str, query: dict, column: str, queries: dict[str, dict]) -> str | None:
    """Por que uma coluna não é da tabela da consulta; None quando nada diz que não é.

    espelha notOfTheTable: o que a consulta calcula, deriva, traz por um junte ou
    produz como medida não existe na tabela, e um `in` empurrado a ela não casa nada.
    """
    if column in (_as_names(query.get("compute")) or set()):
        return f"que a consulta '{qname}' calcula"
    if column in (_as_names(query.get("derive")) or set()):
        return f"que a consulta '{qname}' deriva"
    joins = query.get("join") if isinstance(query.get("join"), list) else []
    for join in joins:
        if not isinstance(join, dict):
            continue
        brought = join.get("columns")
        if isinstance(brought, dict) and column in brought:
            return f"que a consulta '{qname}' traz por um junte da tabela '{join.get('table')}'"
    if column in _query_joined_names(query, queries):
        return f"que um junte de consulta traz à consulta '{qname}'"
    aggregate = _aggregation(query)
    if aggregate and column in (_as_names(aggregate.get("measures")) or set()):
        return f"que a consulta '{qname}' produz como medida"
    return None


def _query_joined_names(query: dict, queries: dict[str, dict]) -> set[str]:
    """O que os juntes de consulta trazem, além do que cada um pareia com o mesmo nome."""
    names: set[str] = set()
    joins = query.get("join") if isinstance(query.get("join"), list) else []
    for join in joins:
        partner = join.get("query") if isinstance(join, dict) else None
        if not isinstance(partner, str):
            continue
        match = join.get("match") if isinstance(join.get("match"), dict) else {}
        for name in _readable_columns(partner, queries) or set():
            if match.get(name) != name:
                names.add(name)
    return names


def _not_returned(qname: str, query: dict, column: str) -> str | None:
    """Por que o resultado da leitura não carrega a coluna (espelha notReturned)."""
    aggregate = _aggregation(query)
    if aggregate is not None:
        if column not in _texts(aggregate.get("groupBy")):
            return f"pela qual a consulta '{qname}' não agrupa; uma leitura que agrega entrega os seus grupos"
        return None
    select = _texts(query.get("select"))
    computed = (_as_names(query.get("compute")) or set()) | (_as_names(query.get("derive")) or set())
    if select and column not in select and column not in computed:
        return f"que a consulta '{qname}' não seleciona"
    return None


def _check_partition(doc_dir: Path, contract: dict, binding: dict) -> bool:
    """`datasets.<conjunto dividido>.partition` corta a leitura do conjunto dividido em grupos
    de chaves, e só onde a passada de chaves lê tudo o que o corte precisa.

    Uma geração particionada primeiro lê, de cada fonte do conjunto dividido, a coluna
    da partição e as do grão — essa leitura sozinha, sem nada juntado depois — e corta
    as chaves em partições. Todo valor que o corte usa sai dessa leitura: um grão lido
    de constante, parâmetro, outra consulta ou de um junte de consulta não é lido ali,
    e um corte feito sem ele poria as linhas de uma entrega em duas partições. O motor
    recusa o mesmo (refuseUnpartitionable). Responde se o conjunto dividido é
    particionado.
    """
    where = doc_dir.relative_to(ROOT)
    split = split_set_name(contract)
    datasets = binding.get("datasets") if isinstance(binding.get("datasets"), dict) else {}
    queries = {q["name"]: q for q in query_list(binding) if isinstance(q.get("name"), str)}

    # espelha readPartition e refusePartitionsOutsideTheSplitSet
    partitioned = False
    for name, entry in datasets.items():
        for position, source in enumerate(_sources(entry)):
            if "partition" not in source:
                continue
            at = f"{where}: {name}{'' if position == 0 else f'.also[{position}]'}.partition"
            block = source.get("partition")
            if not isinstance(block, dict):
                fail(f"{at} é {block!r}; partition é um mapeamento que nomeia a coluna cujos valores uma partição lista")
                continue
            unknown = sorted(str(key) for key in set(block) - PARTITION_KEYS)
            if unknown:
                fail(f"{at} declara {unknown}, que o motor não conhece; partition é column")
            if not isinstance(block.get("column"), str) or not block.get("column"):
                fail(f"{at}.column é {block.get('column')!r}; a partição nomeia a coluna da consulta da fonte cujos "
                     "valores cada partição lista")
            if split is None:
                fail(f"{at} está num conjunto de um documento entregue uma vez por período; só o conjunto dividido "
                     "de um documento dividido é lido um grupo de chaves por vez")
            elif name != split:
                fail(f"{at} está num conjunto que não é o conjunto dividido do contrato; só '{split}' é lido um "
                     "grupo de chaves por vez")
            else:
                partitioned = True

    if not partitioned:
        return False

    # espelha refuseUnreadablePartitions e refuseUnreadableGrain
    grain = next((ds.get("grain") for ds in datasets_of(contract) if ds["name"] == split), None)
    read: set[str] = set()
    for position, source in enumerate(_sources(datasets.get(split))):
        label = f"{where}: {split}{'' if position == 0 else f'.also[{position}]'}"
        qname = _source_query(source)
        block = source.get("partition")
        if qname is None:
            fail(f"{label}.partition está num conjunto dividido mapeado sem consulta; uma partição lista valores "
                 "de uma coluna que uma consulta lê, e esta fonte não lê nenhuma")
            continue
        if qname in read:
            fail(f"{label}.partition está numa fonte cuja consulta '{qname}' outra fonte do conjunto dividido já "
                 "lê; cada fonte é cortada pelos seus valores, e uma consulta lida por duas seria lida duas vezes")
            continue
        read.add(qname)
        if block is None:
            fail(f"{label} lê o conjunto dividido sem partition, ao lado de outra fonte dele que a declara; toda "
                 "fonte de um conjunto dividido particionado declara a sua, ou as linhas de uma fonte lida inteira "
                 "se repetiriam em toda partição")
            continue
        query = queries.get(qname)
        if query is None or not isinstance(block, dict) or not isinstance(block.get("column"), str):
            continue
        if query.get("from") is not None:
            fail(f"{label}.partition está numa fonte cuja consulta '{qname}' compõe sobre '{query.get('from')}'; "
                 "uma partição estreita a leitura de uma tabela, e uma composição não lê nenhuma")
            continue
        joins = query.get("join") if isinstance(query.get("join"), list) else []
        partner = next((j.get("query") for j in joins if isinstance(j, dict) and j.get("query")), None)
        if partner is not None:
            fail(f"{label}.partition está numa fonte cuja consulta '{qname}' junta a consulta '{partner}'; a "
                 "passada de chaves lê a fonte sozinha, antes de qualquer junte de consulta, então uma fonte lida "
                 "em partições só junta tabelas")
            continue
        column = block["column"]
        reason = _not_of_the_table(qname, query, column, queries) or _not_returned(qname, query, column)
        if reason:
            fail(f"{label}.partition.column nomeia '{column}', {reason}; a partição é empurrada à tabela como um `in`")
            continue
        fields = source.get("fields") if isinstance(source.get("fields"), dict) else {}
        for key in _texts(grain):
            spec = fields.get(key)
            column = spec.get("column") if isinstance(spec, dict) else None
            own = spec.get("query") if isinstance(spec, dict) else None
            if (not isinstance(spec, dict) or spec.get("from") != "query" or not isinstance(column, str)
                    or not column or (own is not None and own != qname)):
                fail(f"{label}.fields.{key} é campo do grão do conjunto dividido e não é lido de uma coluna da "
                     f"consulta '{qname}'; as partições são cortadas pelo grão como essa consulta sozinha o lê, "
                     "então um valor de grão de constante, parâmetro, outra consulta ou junte de consulta não é lido ali")
                continue
            if column in _query_joined_names(query, queries):
                reason = "que um junte de consulta traz depois da leitura"
            else:
                reason = _not_returned(qname, query, column)
            if reason:
                fail(f"{label}.fields.{key} é campo do grão do conjunto dividido lido de '{column}', {reason}; as "
                     f"partições são cortadas pelo grão como a consulta '{qname}' sozinha o lê")

    return True


def _split_source_queries(contract: dict, binding: dict) -> set[str]:
    """As consultas das fontes particionadas do conjunto dividido."""
    split = split_set_name(contract)
    datasets = binding.get("datasets") if isinstance(binding.get("datasets"), dict) else {}
    return {
        _source_query(source) for source in _sources(datasets.get(split))
        if source.get("partition") is not None and _source_query(source) is not None
    } if split else set()


def _narrow_by(query: dict) -> dict | None:
    narrow = query.get("narrowBy")
    return narrow if isinstance(narrow, dict) else None


def _stage_edges(query: dict, through_narrowing: bool = True) -> list[str]:
    """As consultas cujas linhas finais a leitura de uma consulta precisa: sobre a que
    compõe, as que junta, as de que abre um total corrido e a que a estreita."""
    edges: list[str] = []
    if isinstance(query.get("from"), str):
        edges.append(query["from"])
    for join in query.get("join") if isinstance(query.get("join"), list) else []:
        if isinstance(join, dict) and isinstance(join.get("query"), str):
            edges.append(join["query"])
    aggregate = _aggregation(query) or {}
    for total in aggregate.get("running") if isinstance(aggregate.get("running"), list) else []:
        opening = total.get("opening") if isinstance(total, dict) else None
        if isinstance(opening, dict) and isinstance(opening.get("query"), str):
            edges.append(opening["query"])
    narrow = _narrow_by(query)
    if through_narrowing and narrow is not None and isinstance(narrow.get("query"), str):
        edges.append(narrow["query"])
    return edges


def _check_narrow_by(doc_dir: Path, contract: dict, binding: dict, partitioned: bool) -> None:
    """`queries[].narrowBy` estreita uma leitura às linhas que a partição referencia.

    Numa geração particionada, uma consulta estreitada é lida, em cada partição, só
    pelos valores que a consulta nomeada produziu naquela partição: as contas das
    pessoas da partição, os movimentos daquelas contas. Por isso só existe num binding
    particionado, numa leitura de tabela que não é fonte do conjunto dividido, sobre
    uma coluna da tabela, e lê uma coluna que a consulta nomeada produz. O motor recusa
    o mesmo (readNarrowBy, resolveQueryReferences, refuseUnexecutableNarrowing,
    refuseStageCycles).
    """
    where = doc_dir.relative_to(ROOT)
    queries = {q["name"]: q for q in query_list(binding) if isinstance(q.get("name"), str)}
    sources = _split_source_queries(contract, binding)

    for qname, query in queries.items():
        if "narrowBy" not in query:
            continue
        at = f"{where}: consulta '{qname}'.narrowBy"
        narrow = query.get("narrowBy")
        # espelha readNarrowBy
        if not isinstance(narrow, dict):
            fail(f"{at} é {narrow!r}; narrowBy é um mapeamento da coluna estreitada, da consulta cujas linhas a "
                 "estreitam e da coluna dessas linhas")
            continue
        unknown = sorted(str(key) for key in set(narrow) - NARROW_BY_KEYS)
        if unknown:
            fail(f"{at} declara {unknown}, que o motor não conhece; narrowBy é column, query e as")
        if not all(isinstance(narrow.get(key), str) and narrow.get(key) for key in NARROW_BY_KEYS):
            fail(f"{at} não nomeia column, query e as em texto; um estreitamento sem um deles não diz nada que "
                 "uma leitura execute")
            continue

        # espelha resolveQueryReferences
        if narrow["query"] not in queries:
            fail(f"{at}.query aponta para a consulta '{narrow['query']}', que o binding não declara")
            continue
        if narrow["query"] == qname:
            fail(f"{at}.query estreita a consulta pelas próprias linhas; uma leitura é estreitada pelas linhas que "
                 "outra consulta produziu antes dela")
            continue

        # espelha refuseUnexecutableNarrowing
        if not partitioned:
            fail(f"{at} está num binding cujo conjunto dividido não declara partition; uma leitura é estreitada "
                 "pelas linhas da mesma partição, e este binding lê tudo de uma vez")
            continue
        if query.get("from") is not None:
            fail(f"{at} está numa consulta que compõe sobre '{query.get('from')}'; uma composição lê as linhas da "
                 "base, já estreitadas, e estreitá-la de novo não diz nada")
            continue
        if qname in sources:
            fail(f"{at} está numa consulta que é fonte do conjunto dividido particionado; a leitura dela já é "
                 "cortada pela partição")
            continue
        reason = _not_of_the_table(qname, query, narrow["column"], queries)
        if reason:
            fail(f"{at}.column nomeia '{narrow['column']}', {reason}; o estreitamento é empurrado à tabela como "
                 "um `in`, então nomeia uma coluna da tabela")
            continue
        # espelha refusesRefoldedCountDistinct: a leitura estreitada por uma coluna que os grupos dela
        # não trazem é dobrada de novo, e uma contagem distinta não se refaz das partes
        aggregate = query.get("aggregate")
        # um total sem groupBy não tem grupo algum: a ausência vale lista vazia, como no motor
        grouped = aggregate.get("groupBy") if isinstance(aggregate, dict) else None
        grouped = grouped if isinstance(grouped, list) else []
        if isinstance(aggregate, dict) \
                and narrow["column"] not in grouped and isinstance(aggregate.get("measures"), list) \
                and any(isinstance(m, dict) and m.get("fn") == "countDistinct" for m in aggregate["measures"]):
            fail(f"{at}.column: a consulta '{qname}' se divide por '{narrow['column']}', que os grupos dela não "
                 "trazem, então as partes são dobradas de novo; um countDistinct não se refaz das partes (um valor "
                 "visto em duas contaria duas vezes). Agrupe a consulta pela coluna, ou conte os valores "
                 "diferentes numa composição sobre a leitura")
            continue
        produced = _readable_columns(narrow["query"], queries)
        if produced is not None and narrow["as"] not in produced:
            fail(f"{at}.as nomeia '{narrow['as']}', que a consulta '{narrow['query']}' não produz; ela produz "
                 f"{sorted(produced)}")

    # espelha refuseStageCycles, no caso que as conferências de ciclo de from e join não
    # alcançam: um anel fechado por um estreitamento ou por uma abertura
    reported: set[frozenset[str]] = set()
    for start in queries:
        ring = _stage_ring(queries, start, [])
        if ring is None or frozenset(ring) in reported:
            continue
        reported.add(frozenset(ring))
        if any(_narrow_by(queries[a]) is not None and _narrow_by(queries[a]).get("query") == b
               for a, b in zip(ring, ring[1:])):
            fail(f"{where}: consulta '{ring[0]}' depende de si mesma pelas consultas sobre que compõe, que junta e "
                 f"por que é estreitada: {' -> '.join(ring)}; cada consulta é lida depois das que ela lê, e a "
                 "estreitada depois da que a estreita, então um anel não tem primeira")


def _stage_ring(queries: dict[str, dict], name: str, walked: list[str]) -> list[str] | None:
    """O anel que um caminho a partir de `name` fecha, escrito de onde ele fecha."""
    if name in walked:
        return walked[walked.index(name):] + [name]
    query = queries.get(name)
    if query is None:
        return None
    for following in _stage_edges(query):
        ring = _stage_ring(queries, following, walked + [name])
        if ring is not None:
            return ring
    return None


def _check_partitioned_reads(doc_dir: Path, contract: dict, binding: dict) -> None:
    """Num binding particionado, o que é lido uma partição por vez não alimenta leitura inteira.

    Uma consulta cortada (fonte particionada do conjunto dividido, ou estreitada) só
    tem as linhas de uma partição. Um filtro pelos valores dela entregaria a cada
    partição só os seus, e o conjunto que não pende do dividido (lido para a geração
    inteira) perderia as linhas das outras partições. A exceção é a evidência de uma
    regra de manter linhas (contract.IsEvidenceSet), que pode ler leituras estreitadas
    e nunca uma fonte particionada. O motor recusa o mesmo
    (refusePartitionedUpstreams, refuseCutReadsOutsideTheSplitFamily).
    """
    where = doc_dir.relative_to(ROOT)
    queries = {q["name"]: q for q in query_list(binding) if isinstance(q.get("name"), str)}
    sources = _split_source_queries(contract, binding)
    narrowed = {name for name, query in queries.items() if _narrow_by(query) is not None}
    cut = sources | narrowed

    def _reaches_cut(name: str) -> bool:
        """espelha reachesCutQuery: a consulta é calculada, pelo que compõe, junta, abre, a estreita
        ou pelos valores de que uma composição filtra, de uma consulta cortada."""
        seen: set[str] = set()

        def reaches(current: str) -> bool:
            if current in seen:
                return False
            seen.add(current)
            if current in cut:
                return True
            query = queries.get(current)
            if query is None:
                return False
            edges = _stage_edges(query)
            if query.get("from") is not None:  # numa composição, o filtro lê as linhas da origem antes do estágio

                def upstreams(conditions: object) -> None:
                    # espelha upstreamsOf: percorre anyOf e allOf
                    for condition in conditions if isinstance(conditions, list) else []:
                        if not isinstance(condition, dict):
                            continue
                        for value in condition.get("values") if isinstance(condition.get("values"), list) else []:
                            if is_query_value(value) and isinstance(value.get(QUERY_VALUE_KEYS[0]), str):
                                edges.append(value[QUERY_VALUE_KEYS[0]])
                        upstreams(condition.get("anyOf"))
                        upstreams(condition.get("allOf"))

                upstreams(query.get("filters"))
            return any(reaches(edge) for edge in edges)

        return reaches(name)

    # espelha refusePartitionedUpstreams
    def walk(qname: str, conditions: object) -> None:
        for condition in conditions if isinstance(conditions, list) else []:
            if not isinstance(condition, dict):
                continue
            walk(qname, condition.get("anyOf"))
            walk(qname, condition.get("allOf"))
            values = condition.get("values")
            for value in values if isinstance(values, list) else []:
                upstream = value.get(QUERY_VALUE_KEYS[0]) if is_query_value(value) else None
                if not isinstance(upstream, str):
                    continue
                if condition.get("operator") == "nin":
                    # Uma exclusão não se estreita (narrowBy lista o que ler, e nin o que deixar fora), e
                    # uma consulta calculada sobre uma cortada entrega, em cada partição, só os valores
                    # da sua: cada partição deixaria fora só os seus.
                    if upstream in cut or _reaches_cut(upstream):
                        fail(f"{where}: consulta '{qname}' deixa fora de '{condition.get('field')}' os valores da "
                             f"consulta '{upstream}', que uma geração particionada lê, ou calcula de uma que lê, "
                             "uma partição por vez; cada partição deixaria fora só os seus valores, e a leitura "
                             "seria outra que a feita sobre tudo. Deixe fora os valores de uma consulta lida inteira")
                elif upstream in cut:
                    fail(f"{where}: consulta '{qname}' filtra '{condition.get('field')}' pelos valores da consulta "
                         f"'{upstream}', que uma geração particionada lê uma partição por vez; cada partição "
                         "entregaria só os seus valores. Filtre por uma consulta lida inteira, ou estreite esta "
                         f"com narrowBy em '{upstream}'")

    for qname, query in queries.items():
        walk(qname, query.get("filters"))

    # espelha refuseCutReadsOutsideTheSplitFamily
    split = split_set_name(contract)
    by_name = {ds["name"]: ds for ds in datasets_of(contract)}
    datasets = binding.get("datasets") if isinstance(binding.get("datasets"), dict) else {}
    for name, entry in datasets.items():
        root = _root_set(by_name, name)
        if root is None or root == split:
            continue
        evidence = by_name[root].get("grain") != "singleton" and "rowSet" not in by_name[root]
        reached: list[str] = []

        def visit(qname: str) -> None:
            if qname in reached or qname not in queries:
                return
            reached.append(qname)
            for following in _stage_edges(queries[qname], through_narrowing=not evidence):
                visit(following)

        for source in _sources(entry):
            visit(_source_query(source) or "")
            fields = source.get("fields") if isinstance(source.get("fields"), dict) else {}
            for spec in fields.values():
                if isinstance(spec, dict) and isinstance(spec.get("query"), str):
                    visit(spec["query"])

        for qname in reached:
            if qname in narrowed and not evidence:
                fail(f"{where}: consulta '{qname}'.narrowBy está numa consulta que o conjunto '{name}' lê, e "
                     f"'{name}' não é o conjunto dividido nem pende dele; uma leitura estreitada tem as linhas de "
                     f"uma partição, e '{name}' é lido para a geração inteira")
            elif qname in sources:
                fail(f"{where}: {split}.partition está numa fonte cuja consulta '{qname}' o conjunto '{name}' também "
                     f"lê, e '{name}' não é o conjunto dividido nem pende dele; uma leitura particionada tem as "
                     f"linhas de uma partição, e '{name}' é lido para a geração inteira")


def _root_set(by_name: dict[str, dict], name: str) -> str | None:
    """O conjunto de topo de que um conjunto pende; None quando o caminho não fecha."""
    seen: set[str] = set()
    while name in by_name and name not in seen:
        seen.add(name)
        parent = child_parent(by_name[name])
        if parent is None:
            return name
        name = parent
    return None


def own_columns(query: dict, queries: dict[str, dict]) -> set[str] | None:
    """As colunas que uma consulta tem ANTES dos juntes: o que um valor de consulta lê.

    O motor resolve o conjunto de um `{query, column}` quando lê as consultas, e só
    depois junta as linhas; a coluna que a origem recebe de uma parceira de junte
    ainda não existe ali, e o `in` sairia vazio. Por isso não é produced_columns,
    que soma as parceiras.

    Como o motor (ownOutputsOf): segue a cadeia de `from` até a consulta que seleciona
    (`select`) ou agrega, somando o que cada consulta do caminho calcula (`compute`) e
    deriva (`derive`). Agregada: groupBy e medidas; com `select`: as colunas selecionadas
    e, ao lado delas, as calculadas e derivadas da própria consulta que seleciona, listadas
    ou não. Sem `select` nem agregação na cadeia o esquema é o da tabela, que este
    repositório não conhece; forma malformada também: None, "não confira" (a forma é
    recusada onde é conferida).
    """
    derived: set[str] = set()
    seen: set[str] = set()
    cursor = query

    while isinstance(cursor, dict):
        name = cursor.get("name")
        if isinstance(name, str):
            if name in seen:
                return None  # ciclo de `from`: já recusado em check_binding_queries
            seen.add(name)

        names = _as_names(cursor.get("derive"))
        if names is None:
            return None

        aggregate = _aggregation(cursor)
        if aggregate:
            group = aggregate.get("groupBy") or []
            measures = _as_names(aggregate.get("measures"))
            if not isinstance(group, list) or measures is None:
                return None
            running = _as_names(aggregate.get("running"))
            if running is None:
                return None
            return {g for g in group if isinstance(g, str)} | measures | running | names | derived

        # O `select` fecha o que a consulta lista, e o motor entrega ao lado dele o que ela calcula e
        # deriva (o ramo do select soma addComputedAndDerived); as consultas de cima, que compõem sobre
        # esta, somam as delas (resolveSelected).
        computed = _as_names(cursor.get("compute"))
        if computed is None:
            return None

        select = cursor.get("select")
        if isinstance(select, list) and select:
            return {c for c in select if isinstance(c, str)} | derived | names | computed

        derived |= names | computed

        base = cursor.get("from")
        if not isinstance(base, str) or base not in queries:
            return None
        cursor = queries[base]

    return None


def produced_columns(
    query: dict,
    queries: dict[str, dict],
    seen: frozenset[str] = frozenset(),
) -> set[str] | None:
    """As colunas que uma consulta ENTREGA a quem se apoia nela.

    Resolve a cadeia de `from` inteira, e não um nível. Uma consulta SEM agregação
    no meio do caminho repassa a origem: parar nela devolvia None e apagava a
    conferência de tudo o que viesse depois — uma coluna descartada três consultas
    atrás passava sem sinal.

    Uma consulta AGREGADA entrega exatamente o groupBy mais as medidas nomeadas
    mais as derivadas, independentemente do que a base entregue: agregar é projetar,
    então o conjunto é conhecido mesmo sobre origem desconhecida.

    Responde None — "não sei, não confira" — quando a raiz é uma tabela crua, cujo
    esquema este repositório não conhece, ou quando um join reintroduz esquema cru.
    Conservador de propósito: um None a mais deixa passar um erro, um falso positivo
    reprova um binding correto e ensina a ignorar a ferramenta.
    """
    name = query.get("name")

    # Proteção de ciclo: um `from` circular não tem conjunto de colunas.
    if name and name in seen:
        return None

    if name:
        seen = seen | {name}

    # Pela porta de `as`: uma derivada ou medida malformada responde "não sei", e a
    # forma é recusada em _check_derive_apply e _check_measure_fns.
    derived = _as_names(query.get("derive"))
    if derived is None:
        return None

    aggregate = _aggregation(query)
    if aggregate:
        measures = _as_names(aggregate.get("measures"))
        if measures is None or not isinstance(aggregate.get("groupBy") or [], list):
            return None
        columns = set(_texts(aggregate.get("groupBy"))) | measures
        # O total corrido é carregado depois de agrupar, ao lado das medidas.
        columns |= _as_names(aggregate.get("running")) or set()

        # Um junte de CONSULTA depois da agregação soma o que a parceira entrega (o Reporter o
        # executa sobre as linhas agrupadas). Parceira de esquema cru não tem conjunto conhecido.
        for join in query.get("join") or []:
            if not join.get("query"):
                continue

            partner = queries.get(join["query"])
            joined_columns = produced_columns(partner, queries, seen) if partner else None
            if joined_columns is None:
                return None

            columns |= joined_columns

        return columns | derived

    base_name = query.get("from")
    if base_name is None or base_name not in queries:
        return None

    base = produced_columns(queries[base_name], queries, seen)
    if base is None:
        return None

    # Um join que traz TABELA crua reintroduz esquema desconhecido; um que traz
    # outra consulta soma o que ela entrega.
    for join in query.get("join") or []:
        if join.get("table"):
            return None

        joined = queries.get(join.get("query"))
        if joined is None:
            return None

        joined_columns = produced_columns(joined, queries, seen)
        if joined_columns is None:
            return None

        base = base | joined_columns

    # O compute de uma composição entrega a coluna calculada, como o motor a devolve.
    return base | derived | (_as_names(query.get("compute")) or set())


def condition_fields(node: object) -> tuple[set[str], list[object]]:
    """Todo `field` de uma árvore de condições, mais o que não é nome de campo.

    Devolve os malformados em vez de estourar: `field: [valor]` fazia `set.add`
    levantar TypeError e a ferramenta MORRIA no meio da conferência, em vez de
    reprovar a condição e seguir. Um validador que quebra com entrada malformada é
    pior que um que reprova — quem escreveu não descobre o que estava errado.
    """
    fields: set[str] = set()
    malformed: list[object] = []

    if isinstance(node, dict):
        if "field" in node:
            if isinstance(node["field"], str):
                fields.add(node["field"])
            else:
                malformed.append(node["field"])

        for value in node.values():
            nested_fields, nested_malformed = condition_fields(value)
            fields |= nested_fields
            malformed += nested_malformed
    elif isinstance(node, list):
        for value in node:
            nested_fields, nested_malformed = condition_fields(value)
            fields |= nested_fields
            malformed += nested_malformed

    return fields, malformed


def check_column_survival(doc_dir: Path, binding: dict) -> None:
    """Uma coluna referenciada tem de sobreviver até o ponto onde é usada.

    Esta é a conferência que faltava, e a ausência dela custou duas rodadas de
    revisão na MESMA classe de erro: primeiro o having comparava uma coluna com
    outro nome, depois comparava o nome certo de uma coluna que duas agregações já
    haviam descartado. Nos dois casos o modo de falha é o mesmo e é silencioso — sem
    discriminador, ou a consulta quebra, ou todas as linhas passam e o arquivo sai
    com recebedor que devia estar fora.

    Uma coluna só sobrevive a um groupBy se entrar nele. A regra estava escrita em
    comentário no exemplo e violada duas linhas abaixo; agora é executável.
    """
    # Mesma guarda de forma de check_binding_queries: esta função lê as MESMAS
    # estruturas, e blindar um leitor e não o outro é o caminho gêmeo esquecido —
    # o padrão que mais me pegou neste validador.
    queries = {q["name"]: q for q in query_list(binding) if isinstance(q.get("name"), str) and q.get("name")}

    for name, query in queries.items():
        base_name = query.get("from")
        available = (
            produced_columns(queries[base_name], queries)
            if isinstance(base_name, str) and base_name in queries
            else None
        )

        if available is not None:
            # A composição deriva e calcula as colunas dela ANTES de agrupar: o mês
            # derivado de um instante entra no groupBy sem vir da base.
            available = available | (_as_names(query.get("derive")) or set()) \
                | (_as_names(query.get("compute")) or set())
            # Pela porta de _aggregation e _texts: um aggregate em lista ou uma medida
            # que não é mapeamento é recusado em check_binding_queries, e aqui vira
            # ausência em vez de estourar.
            aggregate = _aggregation(query) or {}
            group_by = aggregate.get("groupBy")
            measures = aggregate.get("measures")
            used = set(_texts(group_by)) if isinstance(group_by, list) else set()
            used |= {m["of"] for m in (measures if isinstance(measures, list) else [])
                     if isinstance(m, dict) and isinstance(m.get("of"), str) and m["of"]}

            for column in sorted(used - available):
                fail(
                    f"{doc_dir.relative_to(ROOT)}: consulta '{name}' usa a coluna "
                    f"'{column}', que '{base_name}' não entrega — uma coluna só "
                    f"sobrevive ao groupBy se entrar nele"
                )

        having_fields, malformed = condition_fields(query.get("having", []))

        for value in malformed:
            fail(
                f"{doc_dir.relative_to(ROOT)}: o having de '{name}' tem um `field` "
                f"que não é nome de coluna: {value!r}"
            )

        own = produced_columns(query, queries)
        if own is not None:
            for column in sorted(having_fields - own):
                fail(
                    f"{doc_dir.relative_to(ROOT)}: o having de '{name}' compara "
                    f"'{column}', que a própria consulta não entrega após agregar"
                )

    datasets = binding.get("datasets")
    for set_name, set_entry in (datasets if isinstance(datasets, dict) else {}).items():
        if not isinstance(set_entry, dict):
            continue

        # O PRÓPRIO MAPEAMENTO E CADA FONTE ADICIONAL (`also`) são conferidos do mesmo jeito, cada um
        # contra a consulta que ele lê: uma coluna trocada numa fonte adicional renderiza célula vazia
        # num arquivo que parece completo, como no mapeamento do conjunto.
        for position, entry in enumerate(_sources(set_entry)):
            name = set_name if position == 0 else f"{set_name}.also[{position}]"
            raw_from = entry.get("from")
            if not isinstance(raw_from, dict):
                continue

            own = raw_from.get("query")
            if position > 0 and isinstance(own, str) and own not in queries:
                fail(
                    f"{doc_dir.relative_to(ROOT)}: o `also[{position}]` do conjunto '{set_name}' lê a "
                    f"consulta '{own}', que não está declarada em queries"
                )
                continue

            if not isinstance(own, str) or own not in queries:
                continue

            _check_source_columns(doc_dir, name, entry, own, queries, listed=position > 0)


def _check_source_columns(
    doc_dir: Path, name: str, entry: dict, own: str, queries: dict[str, dict], listed: bool = False,
) -> None:
    """As colunas que UMA fonte de um conjunto (o mapeamento dele, ou um `also`) lê, cada uma contra a
    consulta que a origem nomeia (a da própria fonte quando não nomeia nenhuma).

    `listed`: a fonte é um `also`, e uma consulta de tabela crua que lista as colunas (`select`) entrega só
    elas e as do junte de tabela. O mapeamento do próprio conjunto não é conferido assim: os documentos
    publicados mapeiam colunas calculadas e do esquema da tabela sem listá-las, e o motor as aceita."""

    # CADA ORIGEM É CONFERIDA CONTRA A CONSULTA QUE ELA LÊ. Uma origem pode
    # nomear outra consulta (`query:`), e é o que o 4111 faz: a janela pertence à
    # consulta, e as duas classes de conta acumulam em janelas diferentes.
    # Conferir tudo contra a consulta do conjunto reprovaria a coluna que a outra
    # entrega — recusando binding válido, que é pior que não conferir.
    #
    # Só as colunas que uma CONSULTA deve entregar entram aqui. Um campo
    # resolvido por `rowSet` vem do conjunto fechado do catálogo, e conferi-lo
    # contra a consulta acusaria falso positivo.
    used: set[tuple[str, str]] = set()

    def _read(spec: dict) -> None:
        if spec.get("from") != "query" or not spec.get("column"):
            return

        named = spec.get("query")
        if named is not None and (not isinstance(named, str) or not named.strip()):
            fail(
                f"{doc_dir.relative_to(ROOT)}: conjunto '{name}' nomeia uma consulta "
                f"que não é um nome: {named!r}"
            )
            return

        if named is not None and named not in queries:
            fail(
                f"{doc_dir.relative_to(ROOT)}: conjunto '{name}' lê a consulta "
                f"'{named}', que não está declarada em queries"
            )
            return

        used.add((str(spec["column"]), str(named or own)))

    fields = entry.get("fields")
    for f in (fields if isinstance(fields, dict) else {}).values():
        if not isinstance(f, dict):
            continue

        _read(f)

        cases = f.get("byRowClass")
        for case in cases if isinstance(cases, list) else []:
            if isinstance(case, dict):
                _read(case)

    # parentMatch e a chave da linha são casados contra a consulta do CONJUNTO:
    # é ela que entrega as linhas a casar.
    # A chave da linha estava NO COMENTÁRIO e não no código, então
    # `rowKey: {codigo: colunaInexistente}` passava — e o motor depois não casa
    # resultado nenhum com as linhas do conjunto fechado.
    #
    # As duas são lidas por `_paired`, que recusa a forma errada em vez de
    # estourar em `.values()`: YAML entrega qualquer forma, e uma ferramenta que
    # quebra com entrada malformada é pior que uma que reprova.
    used |= _paired(doc_dir, name, "parentMatch", entry.get("parentMatch"), own)
    used |= _paired(doc_dir, name, "rowKey", entry.get("rowKey"), own)

    delivered: dict[str, set] = {}
    for column, by in sorted(used):
        if by not in delivered:
            produced = produced_columns(queries[by], queries)
            delivered[by] = produced if produced is not None or not listed else _selected_columns(by, queries)

        if delivered[by] is None or column in delivered[by]:
            continue

        fail(
            f"{doc_dir.relative_to(ROOT)}: conjunto '{name}' mapeia a coluna "
            f"'{column}', que a consulta '{by}' não entrega"
        )


def _selected_columns(name: str, queries: dict[str, dict]) -> set[str] | None:
    """O que uma consulta de tabela crua entrega quando ela LISTA as colunas (`select`): as listadas e as que
    um junte de tabela traz (`join[].columns`, o nome que a linha leva). None quando não lista nenhuma: o
    esquema da tabela não é conhecido aqui.

    O que a consulta calcula (`compute`) e deriva (`derive`) chega ao leitor sem constar do `select`, também o da
    cadeia de `from` até o `select` (ownOutputsOf: o `select` entrega o que lista, o que o junte de tabela traz e
    `addComputedAndDerived`). Só a cadeia que agrega não os soma: ela entrega o groupBy, as medidas e os totais.
    """
    readable = _readable_columns(name, queries)
    if readable is None:
        return None
    for join in queries[name].get("join") or []:
        brought = join.get("columns") if isinstance(join, dict) else None
        if isinstance(brought, dict):
            readable = readable | {str(alias) for alias in brought}
    return readable


def _check_additional_source_fields(doc_dir: Path, binding: dict) -> None:
    """Cada fonte adicional (`also`) não mapeia campo que o mapeamento do próprio conjunto não mapeia.

    Espelha `noFieldBeyond` do motor: um campo que só a fonte adicional preenche teria o valor de uma base e
    nada com que uni-lo. O exemplo é o que o cliente copia, então um campo a mais reprova aqui e não só na
    instalação. A conferência é só dessa direção: um campo que a fonte adicional deixa de mapear não reprova
    aqui.
    """
    datasets = binding.get("datasets")
    for name, entry in (datasets if isinstance(datasets, dict) else {}).items():
        sources = _sources(entry)
        primary = sources[0].get("fields") if sources else None
        primary_names = set(primary) if isinstance(primary, dict) else set()
        for position, source in enumerate(sources[1:], start=1):
            fields = source.get("fields")
            # `yaml.safe_load` mantém a chave inteira e a booleana: ordenar pelo texto, e não pelo tipo misto.
            for field in sorted((set(fields) - primary_names if isinstance(fields, dict) else ()), key=str):
                fail(f"{doc_dir.relative_to(ROOT)}: o `also[{position}]` do conjunto '{name}' mapeia '{field}', "
                     f"que o mapeamento do conjunto não mapeia; uma fonte adicional não mapeia campo a mais")


def _paired(doc_dir: Path, name: str, what: str, value: object, own: str) -> set:
    """As colunas que um mapa de pareamento casa contra a consulta do conjunto."""
    if value is None:
        return set()

    if not isinstance(value, dict):
        fail(f"{doc_dir.relative_to(ROOT)}: o `{what}` de '{name}' não é um mapa: {value!r}")

        return set()

    return {(str(column), str(own)) for column in value.values()}


def check_references(doc_dir: Path, contract: dict) -> None:
    """Todo arquivo que o contrato cita tem de existir."""
    schema = source_of_truth(contract, "schema")
    if schema and not (doc_dir / schema).exists():
        fail(f"{doc_dir.relative_to(ROOT)}: contrato cita {schema}, que não existe")

    # O catálogo publica tabela de natureza só quando o CONTRATO a declara em
    # `tables`: é a natureza do plano do REGULADOR (o elenco COSIF), conferida em
    # check_tables. Uma tabela solta, que nenhum contrato lê, não é regra de
    # documento nenhum.
    declared = {t.get("from") for t in tables_of(contract)
                if isinstance(t, dict) and isinstance(t.get("from"), str)}
    for stray in sorted(doc_dir.glob("*natur*.yaml")):
        if stray.name not in declared:
            fail(
                f"{doc_dir.relative_to(ROOT)}: {stray.name} é uma tabela de natureza que o "
                f"contrato não declara em `tables`"
            )



NATURE_SIDES = {"debit", "credit"}
SHA256 = re.compile(r"^[0-9a-f]{64}$")

# Conteúdo de cada tabela de natureza publicada, por nome de arquivo e documento,
# para a conferência de que as cópias são a MESMA tabela.
NATURE_COPIES: dict[str, dict[str, str]] = {}


def published_charts() -> dict[str, Path]:
    """Os elencos de contas do regulador que o catálogo publica, por sha256."""
    import hashlib

    return {
        hashlib.sha256(path.read_bytes()).hexdigest(): path
        for path in sorted(ROOT.glob("*/*/cosif/*.pdf"))
    }


TABLE_KEYS = {"name", "from", "match"}
TABLE_FILE_KEYS = {"byPrefix", "source", "sha256"}


def check_tables(doc_dir: Path, contract: dict) -> None:
    """As tabelas que o contrato publica existem, são legíveis pelo motor e — a de
    natureza — vêm do elenco do regulador que o catálogo publica.

    A natureza de cada rubrica decide o SINAL de cada saldo no arquivo. Uma tabela
    errada sai bem formada e com o sinal trocado — o pior defeito, porque nada a
    jusante o distingue de um arquivo certo. Por isso ela não é escrita à mão: é
    gerada do elenco (tools/natureza.py), e o sha256 no cabeçalho amarra cada cópia
    ao PDF publicado em br/<regulador>/cosif/.
    """
    where = doc_dir.relative_to(ROOT)
    seen: set[str] = set()

    for index, table in enumerate(tables_of(contract)):
        if mapping_at(f"{where}: tables[{index}]", table, "uma tabela é um mapeamento de name, from e match") is None:
            continue

        unknown = set(table) - TABLE_KEYS
        if unknown:
            fail(f"{where}: tables[{index}] declara {sorted(unknown)}; uma tabela é name, from e match")

        name = table.get("name")
        if not isinstance(name, str) or not name:
            fail(f"{where}: tables[{index}] não tem name; uma regra a procura pelo nome")
            continue
        if name in seen:
            fail(f"{where}: a tabela '{name}' é declarada duas vezes")
        seen.add(name)

        if table.get("match") != "longestPrefix":
            fail(f"{where}: a tabela '{name}' tem match {table.get('match')!r}; o motor casa por longestPrefix")

        source = table.get("from")
        if not isinstance(source, str) or not source or "/" in source or "\\" in source or source in {".", ".."}:
            fail(f"{where}: a tabela '{name}' tem from {source!r}; é um arquivo ao lado do contrato, nomeado sem diretório")
            continue

        path = doc_dir / source
        if not path.exists():
            fail(f"{where}: a tabela '{name}' cita {source}, que não existe")
            continue

        published = load(path)
        if not isinstance(published, dict):
            fail(f"{where}: {source} não é um mapeamento com byPrefix")
            continue

        extra = set(published) - TABLE_FILE_KEYS
        if extra:
            fail(f"{where}: {source} declara {sorted(extra)}; uma tabela é byPrefix, e opcionalmente source e sha256")

        entries = published.get("byPrefix")
        if not isinstance(entries, dict) or not entries:
            fail(f"{where}: {source} não declara byPrefix, ou declara vazio; a tabela não responderia nada")
            continue

        for key, value in entries.items():
            if not isinstance(key, str) or not key.strip() or not isinstance(value, str) or not value.strip():
                fail(f"{where}: {source}: a entrada {key!r}: {value!r} não é texto → texto")

        # espelha Contract.refuseLimitsThatAreNotNumbers: um limite que não é número
        # recusaria a geração na primeira linha comparada com ele.
        if name in tables_read_by_keep_limits(contract):
            for key, value in entries.items():
                if isinstance(value, str) and value.strip() and not DECIMAL_TEXT.fullmatch(value.strip()):
                    fail(f"{where}: a tabela '{name}' dá limites a uma regra keepWhen, e a entrada "
                         f"{key!r} é {value!r}; um limite é um número")

        # A tabela de NATUREZA, desta curadoria: gerada do elenco, amarrada ao PDF e
        # idêntica em todo documento que a leva.
        if source == "natureza.yaml":
            _check_nature_table(where, source, path, published)
        if source == "municipios.yaml":
            _check_municipality_table(where, source, path)


def _check_nature_table(where: Path, source: str, path: Path, table: dict) -> None:
    NATURE_COPIES.setdefault(source, {})[str(where)] = path.read_text(encoding="utf-8")

    digest = table.get("sha256")
    if not isinstance(digest, str) or not SHA256.match(digest):
        fail(f"{where}: {source} não traz o sha256 do elenco de que foi gerada; gere com tools/natureza.py")
    elif digest not in published_charts():
        fail(f"{where}: {source} foi gerada de um elenco (sha256 {digest[:12]}…) que o catálogo não publica em */*/cosif/; regere com tools/natureza.py")

    if not isinstance(table.get("source"), str) or not table.get("source"):
        fail(f"{where}: {source} não diz de onde o elenco foi lido (source)")

    for prefix, side in (table.get("byPrefix") or {}).items():
        if not isinstance(prefix, str) or not prefix.isdigit():
            fail(f"{where}: {source}: o prefixo {prefix!r} não é texto de dígitos; o razão carrega o código sem pontuação, e o motor nunca casaria este")
        if not isinstance(side, str) or side not in NATURE_SIDES:
            fail(f"{where}: {source}: o prefixo {prefix!r} é {side!r}; a natureza é debit ou credit")


def _check_municipality_table(where: Path, source: str, path: Path) -> None:
    """A tabela de municípios é EXATAMENTE a que tools/tabelas_receita.py gera da tabela
    que a Receita publica em br/rfb/e-financeira/tabelas/ — byte a byte, e portanto
    com o sha256 dela no cabeçalho e uma cópia igual em todo documento que a leva.

    Um código a mais deixaria passar um município que a Receita recusa; um a menos, ou
    a UF errada, recusaria um endereço certo.
    """
    import tabelas_receita

    try:
        expected = tabelas_receita.render_municipalities(tabelas_receita.AS_OF)
    except (OSError, tabelas_receita.TableError) as problem:
        fail(f"{where}: {source} não pôde ser conferida contra a tabela da Receita: {problem}")
        return

    if path.read_text(encoding="utf-8") != expected:
        fail(f"{where}: {source} não é a que tools/tabelas_receita.py gera da tabela publicada; regere")


def check_nature_copies() -> None:
    """Toda cópia de uma tabela de natureza é a MESMA tabela.

    Cada documento leva a sua cópia, porque cada um é materializado sozinho; o
    elenco é um só. Duas cópias diferentes dariam a uma rubrica um sinal no 4010 e
    outro no 4111, e o 4111 tem de fechar com o 4010 no último dia do mês.
    """
    for source, copies in NATURE_COPIES.items():
        if len(set(copies.values())) > 1:
            fail(f"{source}: as cópias de {', '.join(sorted(copies))} diferem; regere todas com tools/natureza.py")


# O vocabulário que o MOTOR aceita. Cada nome aqui é um nome que
# pkg/reporter/contract sabe aplicar; um contrato que use outro é aceito por este
# validador e recusado lá, que é a divergência que estas conferências existem para
# fechar — ver check_engine_parity abaixo.
FIELD_TYPES = {"string", "integer", "decimal", "boolean", "date", "month"}
NORMALIZATIONS = {"digits", "alphanumeric"}
CHECK_DIGITS = {"cnpj"}
# Cada gerador e as posições que o campo declara. O número ordenado (59 bits) tem 18 dígitos no
# maior valor, e o preenchimento é escrito a cada geração, então nenhum arquivo precisa de mais de 64.
# O instante e a sequência têm as 19 posições que o gerador escreve.
GENERATORS = {"timeOrderedId": (18, 64), "instantSequence": (19, 19)}
# O identificador da instituição que o motor confere contra a declarante.
MAX_SCALE = 34
MONTHS_OF_YEAR = {f"{m:02d}" for m in range(1, 13)}

# Construções que a biblioteca `re` do Python aceita e a RE2 do Go não tem. Um
# `pattern` que use qualquer uma delas compila aqui e é recusado pelo motor, então o
# contrato passa no CI do catálogo e para na primeira geração.
#
# É uma lista das construções que faltam na RE2, e não um parser dela: a alternativa
# seria reimplementar a RE2 em Python para conferir contratos que ninguém escreveu
# ainda. Estas quatro mais as retrorreferências cobrem tudo que um curador
# plausivelmente escreveria sem saber.
RE2_MISSING = (
    ("(?=", "lookahead"),
    ("(?!", "lookahead negativo"),
    ("(?<=", "lookbehind"),
    ("(?<!", "lookbehind negativo"),
)
# Uma barra que NÃO é ela mesma escapada, seguida de dígito: `\1` é
# retrorreferência e `\\1` é uma barra literal seguida do algarismo um.
#
# O `(?:\\\\)*` no meio é o que faz a conta com barras EMPILHADAS. Em `\\\\\\1` são três
# barras: as duas primeiras são uma barra literal escapada, e a terceira abre a
# retrorreferência — ela é retrorreferência e a RE2 a recusa. Sem esse trecho, o
# olhar-para-trás via a barra anterior e desistia, e o padrão passava.
BACKREFERENCE = re.compile(r"(?<!\\)(?:\\\\)*\\[1-9]")


def check_engine_parity(doc_dir: Path, contract: dict) -> None:
    """O contrato usa apenas o vocabulário que o MOTOR sabe aplicar.

    Por que existe: este validador e o carregador do Reporter
    (pkg/reporter/contract) leem o mesmo arquivo, e onde um lê menos que o outro
    nasce a pior categoria de defeito de catálogo — um contrato que passa no CI
    daqui e é recusado na primeira geração, ou pior, aceito pelos dois e aplicado
    diferente.

    A mais perigosa das divergências que fecharam aqui era `normalize`: este
    validador aceitava qualquer string e o motor só sabe aplicar `digits`. Uma
    normalização desconhecida escreveria o campo SEM normalizar num arquivo dado
    como concluído.
    """
    for ds in datasets_of(contract):
        name = ds.get("name", "<sem nome>")
        for field in fields_of(ds):
            _check_field_shape(doc_dir, name, field)
        _check_derivations(doc_dir, name, ds)
        _check_hierarchy(doc_dir, name, ds)
        _check_generated_set(doc_dir, name, ds, split_set_name(contract))
        _check_not_after(doc_dir, name, ds)

    # O instante gerado é lido no fuso do documento; sem ele o motor recusa o contrato.
    metadata = contract.get("metadata")
    if not (isinstance(metadata, dict) and metadata.get("timezone")):
        for ds in datasets_of(contract):
            for f in fields_of(ds):
                if f.get("generate") == "instantSequence":
                    fail(f"{doc_dir.relative_to(ROOT)}: {ds.get('name')}.{f.get('name')}.generate é instantSequence, "
                         f"que se lê no fuso do documento; declare metadata.timezone")

    _check_calendar(doc_dir, contract)

    # Uma entrega é declarada por uma instituição: dois campos marcados poderiam
    # ser conferidos e ainda assim nomear duas.
    marked = [
        f"{ds.get('name')}.{f.get('name')}"
        for ds in datasets_of(contract)
        for f in fields_of(ds)
        if isinstance(f, dict) and f.get("identifiesInstitution") is not None
    ]
    if len(marked) > 1:
        fail(f"{doc_dir.relative_to(ROOT)}: identifiesInstitution em {', '.join(marked)}; "
             f"uma entrega é declarada por uma instituição, então um campo carrega a identidade dela")


def _check_calendar(doc_dir: Path, contract: dict) -> None:
    """O calendário que o contrato anuncia é um arquivo publicado, e é um calendário.

    espelha Contract.CatalogFiles e LoadCalendar: o motor carrega o arquivo com o
    contrato, e um que falta ou que não é calendário recusa o documento inteiro.
    """
    metadata = contract.get("metadata")
    declared = metadata.get("sourceOfTruth") if isinstance(metadata, dict) else None
    if not isinstance(declared, dict) or "calendar" not in declared:
        return
    at = f"{doc_dir.relative_to(ROOT)}: metadata.sourceOfTruth.calendar"
    name = source_of_truth(contract, "calendar")
    if name is None or "/" in name or name.startswith("."):
        fail(f"{at} é {declared.get('calendar')!r}; é o nome do arquivo de calendário, na pasta do documento")
        return
    path = doc_dir / name
    if not path.is_file():
        fail(f"{at} cita {name}, que não existe na pasta do documento")
        return
    loaded = load(path)
    if loaded is None:
        return
    if not isinstance(loaded, dict) or loaded.get("kind") != "BusinessCalendar":
        kind = loaded.get("kind") if isinstance(loaded, dict) else loaded
        fail(f"{at} cita {name}, que declara kind {kind!r}; um calendário é 'BusinessCalendar'")
        return
    covers = loaded.get("covers")
    if not isinstance(covers, dict) or not all(
            isinstance(covers.get(edge), str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", covers[edge])
            for edge in ("from", "until")):
        fail(f"{at} cita {name}, cujo covers é {covers!r}; um calendário diz os dias por que responde, "
             "com from e until escritos AAAA-MM-DD")


HIERARCHY_KEYS = {"levels", "checkDigit", "checkDigitWeights", "checkDigitModulus"}


def _whole(value: object) -> int | None:
    """Um número inteiro como o motor o lê (strconv.Atoi sobre o escalar); None se não é."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str) and re.fullmatch(r"[+-]?[0-9]+", value):
        return int(value)
    return None


def _check_hierarchy(doc_dir: Path, dataset: str, ds: dict) -> None:
    """A hierarquia de um conjunto aberto descreve um código que o motor sabe soletrar.

    espelha readHierarchy, Hierarchy.Validate e readOpenHierarchy: as larguras dos
    níveis, o dígito verificador e, quando há dígito, os pesos que o calculam. Sem os
    pesos as linhas de cima (as contas-mãe) seriam códigos que ninguém escreveu, e o
    motor recusa o contrato na carga.
    """
    if "hierarchy" not in ds:
        return
    at = f"{doc_dir.relative_to(ROOT)}: {dataset}.hierarchy"
    block = ds.get("hierarchy")
    if not isinstance(block, dict):
        fail(f"{at} é {block!r}; uma hierarquia é um mapeamento das larguras dos níveis e do dígito verificador")
        return
    for key in sorted(str(k) for k in block if k not in HIERARCHY_KEYS):
        fail(f"{at} declara '{key}', que uma hierarquia não tem; ela declara {', '.join(sorted(HIERARCHY_KEYS))}")

    levels = block.get("levels")
    if not isinstance(levels, list) or not levels:
        fail(f"{at}.levels é {levels!r}; é a lista da largura de cada nível, do mais externo ao mais interno")
        return
    widths = [_whole(level) for level in levels]
    if any(width is None or width <= 0 for width in widths):
        fail(f"{at}.levels é {levels!r}; cada nível tem ao menos uma posição, escrita como número inteiro")
        return

    check_digit = 0
    if block.get("checkDigit") is not None:
        check_digit = _whole(block.get("checkDigit"))
        if check_digit is None or check_digit < 0:
            fail(f"{at}.checkDigit é {block.get('checkDigit')!r}; é quantos caracteres finais não são posição, um inteiro de 0 para cima")
            return

    raw_weights = block.get("checkDigitWeights")
    weights: list[int | None] = []
    if raw_weights is not None:
        if not isinstance(raw_weights, list):
            fail(f"{at}.checkDigitWeights é {raw_weights!r}; é a lista de um peso por posição, do nível mais externo ao mais interno")
            return
        weights = [_whole(weight) for weight in raw_weights]
        if any(weight is None for weight in weights):
            fail(f"{at}.checkDigitWeights é {raw_weights!r}; cada peso é um número inteiro")
            return

    modulus = 10
    if block.get("checkDigitModulus") is not None:
        modulus = _whole(block.get("checkDigitModulus"))
        if modulus is None:
            fail(f"{at}.checkDigitModulus é {block.get('checkDigitModulus')!r}; o módulo é um número inteiro")
            return

    if weights:
        positions = sum(widths)
        if check_digit != 1:
            fail(f"{at} declara checkDigitWeights para {check_digit} dígitos verificadores; a soma ponderada escreve exatamente um")
        elif len(weights) != positions:
            fail(f"{at} declara {len(weights)} checkDigitWeights para {positions} posições; é um peso por posição")
        elif not 2 <= modulus <= 10:
            fail(f"{at} declara checkDigitModulus {modulus}; o módulo fica entre 2 e 10, e o resto é um dígito só")

    # readOpenHierarchy: a hierarquia de um conjunto aberto.
    if "rowSet" in ds:
        fail(f"{at} está ao lado de um rowSet; um conjunto fechado declara a hierarquia no rowSet, cujas linhas ela descreve")
    grain = ds.get("grain")
    keys = len(grain) if isinstance(grain, list) else 0
    if "rowSet" not in ds and keys != 1:
        fail(f"{at} precisa de um grão de exatamente uma chave, o código que ela descreve, e o grão deste conjunto tem {keys}")
    if check_digit > 0 and not weights:
        fail(f"{at} tem dígito verificador e nenhum checkDigitWeights; as linhas de cima seriam códigos que "
             "ninguém escreveu, e o motor tem de soletrá-los")


def _check_derivations(doc_dir: Path, dataset: str, ds: dict) -> None:
    """Um derivado é cortado de um campo de texto do MESMO conjunto, que não é derivado.

    O motor recusa o contrato nos mesmos casos; aqui a recusa chega antes da release.
    """
    by_name = {f.get("name"): f for f in fields_of(ds) if isinstance(f, dict)}
    for name, field in by_name.items():
        source = field.get("prefixOf")
        if not isinstance(source, str) or not source:
            continue
        where = f"{doc_dir.relative_to(ROOT)}: {dataset}.{name}.prefixOf"
        if field.get("type") != "string":
            fail(f"{where} está num campo do tipo {field.get('type')!r}; o corte produz texto, então o derivado é string")
        elif source == name:
            fail(f"{where} nomeia o próprio campo")
        elif source not in by_name:
            fail(f"{where} nomeia '{source}', que o conjunto não declara")
        elif by_name[source].get("prefixOf"):
            fail(f"{where} nomeia '{source}', que também é derivado")
        elif by_name[source].get("type") != "string":
            fail(f"{where} nomeia '{source}', do tipo {by_name[source].get('type')!r}; só texto é cortado em posições")


def _check_generated_set(doc_dir: Path, dataset: str, ds: dict, split: str | None) -> None:
    """Um campo gerado mora num conjunto de UMA linha, ou no conjunto dividido: o motor
    gera um valor por entrega, e cada linha do conjunto dividido é uma entrega.

    espelha refuseGeneratedOutsideSingleton
    """
    if ds.get("grain") == "singleton" and ds.get("childOf") is None:
        return
    if split is not None and dataset == split:
        return
    for field in fields_of(ds):
        if isinstance(field, dict) and field.get("generate") is not None:
            fail(
                f"{doc_dir.relative_to(ROOT)}: {dataset}.{field.get('name')}.generate está num conjunto "
                f"que não é singleton nem o conjunto dividido da entrega (filing.splitBy); o motor gera um "
                f"valor por entrega, então o campo gerado mora num conjunto de uma linha ou no conjunto "
                f"cuja linha é uma entrega"
            )


def _check_generate(where: str, field: dict, ftype, length) -> None:
    """`generate`: o motor escreve o campo, então nada mais o molda ou preenche."""
    generate = optional_at(where, field, "generate")
    if generate is None:
        return
    at = f"{where}.generate"
    if not isinstance(generate, str) or generate not in GENERATORS:
        fail(f"{at} é {generate!r}; o motor gera {sorted(GENERATORS)}")
        return
    low, high = GENERATORS[generate]
    if ftype != "string":
        fail(f"{at} está num campo do tipo {ftype!r}; o número gerado é escrito como texto, com zeros à esquerda")
        return
    if (not isinstance(length, int) or isinstance(length, bool)
            or not low <= length <= high):
        fail(f"{at} exige length de {low} a {high}; o campo declara {length!r}")
        return
    for conflict in ("prefixOf", "identifiesInstitution", "expects", "normalize", "checkDigit", "domain", "pattern"):
        if field.get(conflict) is not None:
            fail(f"{at} está declarado com `{conflict}`; só o motor escreve um campo gerado")
            return


def _check_not_after(doc_dir: Path, dataset: str, ds: dict) -> None:
    """notAfter compara duas datas do MESMO conjunto; o motor recusa o contrato nos mesmos casos."""
    by_name = {f.get("name"): f for f in fields_of(ds) if isinstance(f, dict)}
    for name, field in by_name.items():
        other = field.get("notAfter")
        if other is None:
            continue
        where = f"{doc_dir.relative_to(ROOT)}: {dataset}.{name}.notAfter"
        if not isinstance(other, str):
            fail(f"{where} é o nome de um campo do conjunto, não {type(other).__name__}")
        elif other not in by_name:
            fail(f"{where} nomeia '{other}', que o conjunto não declara")
        elif other == name:
            fail(f"{where} nomeia o próprio campo")
        elif field.get("type") != "date" or by_name[other].get("type") != "date":
            fail(f"{where} compara '{name}' com '{other}'; os dois são datas")


# O bloco de um campo é fechado (espelha readField, pkg/reporter/contract/load.go).
FIELD_KEYS = {"name", "type", "required", "length", "pattern", "format", "domain", "normalize",
              "checkDigit", "prefixOf", "notAfter", "identifiesInstitution", "generate",
              "description", "means", "expects", "change"}
# Da gramática e ainda não executados num campo: o motor recusa o campo que os declara.
NOT_EXECUTED_FIELD_KEYS = {"refersTo", "equalsSumOf", "requiredWhen", "forbiddenWhen"}


def _check_field_shape(doc_dir: Path, dataset: str, field: dict) -> None:
    where = f"{doc_dir.relative_to(ROOT)}: {dataset}.{field.get('name', '<sem nome>')}"

    # espelha readField (RefuseUnknownKeys): uma chave que o motor não lê é recusada na
    # carga, e aceitá-la aqui era um contrato que passava no CI e parava na instalação.
    for key in sorted((str(k) for k in field if k not in FIELD_KEYS), key=str):
        why = (" — é da gramática, e o motor ainda não a executa num campo"
               if key in NOT_EXECUTED_FIELD_KEYS else "")
        fail(f"{where} declara '{key}', que um campo não tem{why}; um campo declara "
             f"{', '.join(sorted(FIELD_KEYS))}")

    ftype = required_text(f"{where} type", field.get("type"),
                          f"o tipo de um campo é uma palavra: {sorted(FIELD_TYPES)}")
    if ftype is not None and ftype not in FIELD_TYPES:
        fail(f"{where} tem type {ftype!r}; o motor aplica {sorted(FIELD_TYPES)}")

    if optional_at(where, field, "normalize") is not None:
        normalize = required_text(f"{where} normalize", field.get("normalize"),
                                  f"uma normalização é uma palavra: {sorted(NORMALIZATIONS)}")
        if normalize is not None and normalize not in NORMALIZATIONS:
            fail(
                f"{where} tem normalize {normalize!r}, que o motor não sabe aplicar "
                f"({sorted(NORMALIZATIONS)}) — o campo sairia SEM normalizar num arquivo "
                f"dado como concluído"
            )

    length = optional_at(where, field, "length")
    if length is not None and (not isinstance(length, int) or isinstance(length, bool) or length < 1):
        fail(f"{where} tem length {length!r}; é o número de posições que o arquivo dá ao campo, então é ao menos 1")

    check_digit = optional_at(where, field, "checkDigit")
    if check_digit is not None:
        if not isinstance(check_digit, str) or check_digit not in CHECK_DIGITS:
            fail(f"{where} tem checkDigit {check_digit!r}; o motor conhece {sorted(CHECK_DIGITS)}")
        elif ftype != "string":
            fail(f"{where} declara checkDigit e é do tipo {ftype!r}; um CNPJ é texto")

    identifies = optional_at(where, field, "identifiesInstitution")
    if identifies is not None:
        if identifies is not True:
            fail(f"{where} tem identifiesInstitution {identifies!r}; o campo identifica a instituição (`true`) ou não leva a marca")
        elif ftype != "string":
            fail(f"{where} declara identifiesInstitution e é do tipo {ftype!r}; um identificador é texto")
        elif field.get("prefixOf"):
            fail(f"{where} declara identifiesInstitution num derivado; marque o campo de onde ele é cortado")

    prefix_of = optional_at(where, field, "prefixOf")
    if prefix_of is not None:
        if not isinstance(prefix_of, str) or not prefix_of:
            fail(f"{where} tem prefixOf {prefix_of!r}; é o nome do campo de onde o valor é cortado")
        elif length is None:
            fail(f"{where} declara prefixOf sem length; o derivado são as primeiras `length` posições da origem")

    _check_pattern(f"{where}.pattern", optional_at(where, field, "pattern"))
    _check_generate(where, field, ftype, length)

    fmt = optional_at(where, field, "format")
    if not isinstance(fmt, dict):
        return

    scale = optional_at(f"{where}.format", fmt, "scale")
    if scale is not None and (not isinstance(scale, int) or isinstance(scale, bool) or not 0 <= scale <= MAX_SCALE):
        fail(
            f"{where}.format.scale é {scale!r}; uma escala é quantas casas decimais o "
            f"arquivo carrega, então está entre 0 e {MAX_SCALE} — acima disso é um "
            f"número que fonte nenhuma responde, e o motor a converte para int32"
        )
        scale = None

    # espelha readScale: "exatamente quantas casas" sem dizer quantas. Lido ao pé da
    # letra seria zero casas, e a outra leitura (as que o valor traz) é o que a
    # ausência de scaleIsExact já faz; as duas diferem pelos centavos.
    exact = optional_at(f"{where}.format", fmt, "scaleIsExact")
    if exact is not None and not isinstance(exact, bool):
        fail(f"{where}.format.scaleIsExact é {exact!r}; é true ou false")
    elif exact is True and "scale" not in fmt:
        fail(f"{where}.format.scaleIsExact é true e nenhuma scale é declarada; quantas casas o arquivo "
             "carrega exatamente fica sem dizer")

    pattern = optional_at(f"{where}.format", fmt, "pattern")
    _check_pattern(f"{where}.format.pattern", pattern)
    _check_format_pattern(where, fmt, ftype, scale, exact is True)


# Os valores com que a conferência do formato escreve um decimal: o zero, um valor com
# milhar e fração curta, e o mesmo negativo quando o pattern declara um sinal.
FORMAT_PROBES = ("0", "1234.5")
FORMAT_NEGATIVE_PROBE = "-1234.5"


def _render_decimal(amount: str, scale: int | None, exact: bool, decimal_separator: str, group_separator: str) -> str:
    """O texto que o motor escreve para um decimal (espelha writeFormatted e applySeparators).

    Com scale e scaleIsExact, exatamente `scale` casas; com scale sem scaleIsExact,
    arredondado a `scale` e sem os zeros à direita (o String do shopspring); sem scale,
    as casas que o valor traz. Depois o sinal, o milhar agrupado de três em três e o
    separador decimal (o ponto, quando nenhum é declarado).
    """
    from decimal import ROUND_HALF_UP, Decimal

    value = Decimal(amount)
    if scale is not None:
        value = value.quantize(Decimal(1).scaleb(-scale), rounding=ROUND_HALF_UP)
        digits = f"{value:f}" if exact else f"{value.normalize():f}"
    else:
        digits = f"{value:f}"

    sign = ""
    if digits.startswith("-"):
        sign, digits = "-", digits[1:]
    whole, dot, fraction = digits.partition(".")
    if group_separator and len(whole) > 3:
        lead = len(whole) % 3 or 3
        whole = whole[:lead] + "".join(group_separator + whole[i:i + 3] for i in range(lead, len(whole), 3))
    if not dot:
        return sign + whole
    return sign + whole + (decimal_separator or ".") + fraction


def _declares_a_sign(pattern: str) -> bool:
    """Se o pattern escreve um hífen literal em algum lugar: o campo admite valor negativo.

    Dentro de colchetes, um hífen entre dois caracteres é um intervalo (`0-9`), não um
    sinal; escapado, no começo ou no fim dos colchetes, ou fora deles, é literal.
    """
    i, size = 0, len(pattern)
    while i < size:
        char = pattern[i]
        if char == "\\":
            if pattern[i + 1:i + 2] == "-":
                return True
            i += 2
            continue
        if char == "[":
            j = i + 1
            if pattern[j:j + 1] == "^":
                j += 1
            first = j
            if pattern[j:j + 1] == "]":
                j += 1
            while j < size and pattern[j] != "]":
                if pattern[j] == "\\":
                    if pattern[j + 1:j + 2] == "-":
                        return True
                    j += 2
                    continue
                if pattern[j] == "-" and (j == first or pattern[j + 1:j + 2] == "]"):
                    return True
                j += 1
            i = j + 1
            continue
        if char == "-":
            return True
        i += 1
    return False


def _check_format_pattern(where: str, fmt: dict, ftype: str | None, scale: int | None, exact: bool) -> None:
    """O `format.pattern` de um decimal aceita o que o próprio formato escreve.

    O motor escreve o valor (escala, separadores, milhar) e DEPOIS o confere contra o
    `format.pattern`, valor a valor, na geração: um pattern que recusa o que o formato
    escreve (`[0-9]+\\.[0-9]{2}` com o separador vírgula) recusa toda linha, e só na
    primeira geração. Regra do catálogo — o motor recusa por valor, na hora de escrever —
    que escreve o zero, `1234.5` e, quando o pattern declara um sinal, `-1234.5`.
    """
    pattern = fmt.get("pattern")
    decimal_separator = fmt.get("decimalSeparator", "")
    group_separator = fmt.get("groupSeparator", "")
    if (ftype != "decimal" or not isinstance(pattern, str) or not pattern
            or not isinstance(decimal_separator, str) or not isinstance(group_separator, str)):
        return
    try:
        compiled = re.compile(f"(?:{pattern})")
    except re.error:
        return  # já recusado em _check_pattern

    probes = FORMAT_PROBES + ((FORMAT_NEGATIVE_PROBE,) if _declares_a_sign(pattern) else ())
    for amount in probes:
        text = _render_decimal(amount, scale, exact, decimal_separator, group_separator)
        if not compiled.fullmatch(text):
            fail(f"{where}.format.pattern: o formato escreve '{text}' (o valor {amount}) e o pattern "
                 f"{pattern!r} o recusa; toda linha com um valor assim seria recusada na geração")


def _check_pattern(where: str, pattern) -> None:
    """Um pattern compila, e compila também na RE2 que o motor usa."""
    if pattern is None:
        return

    if not isinstance(pattern, str):
        fail(f"{where} é {pattern!r}; um pattern é uma expressão regular escrita como texto")
        return

    try:
        re.compile(pattern)
    except re.error as exc:
        fail(f"{where} não compila: {exc}")
        return

    for construct, spelled in RE2_MISSING:
        if construct in pattern:
            fail(
                f"{where} usa {spelled} ({construct}), que a RE2 do Go não tem — "
                f"compila aqui e é recusado pelo motor"
            )

    if BACKREFERENCE.search(pattern):
        fail(f"{where} usa retrorreferência, que a RE2 do Go não tem — compila aqui e é recusado pelo motor")


def check_dataset_shapes(doc_dir: Path, contract: dict) -> None:
    """Cada conjunto tem nome, tem campos, não repete nome de campo e não gira.

    Um conjunto sem nome fazia esta ferramenta ESTOURAR em vez de reprovar, que é o
    modo de falha que a suíte de mutação existe para não deixar voltar. Um conjunto
    sem campos é uma seção do arquivo que nada popula. Dois campos de mesmo nome não
    podem ambos ser alcançados, e uma referência a ele resolve para o que foi lido
    por último. E um childOf que fecha ciclo trava a montagem do contexto de render.
    """
    declared = sequence_at("datasets", contract.get("datasets"),
                           "datasets é a lista dos conjuntos de que o documento é escrito")

    # O motor recusa isto diretamente, e aqui só era pego de lado — pela conferência
    # do template, que reclamava de cada leitura solta em vez de dizer a coisa óbvia.
    if not declared:
        fail(
            f"{doc_dir.relative_to(ROOT)}: datasets está vazio; um contrato que não "
            f"declara conjunto nenhum não declara nada de que o arquivo possa ser escrito"
        )

    seen_datasets: set[str] = set()

    for ds in declared:
        if not isinstance(ds, dict):
            fail(f"{doc_dir.relative_to(ROOT)}: um conjunto é um mapeamento de name, grain e fields")
            continue

        name = required_text(f"{doc_dir.relative_to(ROOT)}: o name de um conjunto", ds.get("name"),
                             "um conjunto é nomeado por texto, para que template e binding possam referi-lo")
        if name is None:
            continue

        if name in seen_datasets:
            fail(f"{doc_dir.relative_to(ROOT)}: conjunto '{name}' declarado duas vezes")
        seen_datasets.add(name)

        fields = ds.get("fields")
        if not isinstance(fields, list) or not fields:
            fail(f"{doc_dir.relative_to(ROOT)}: conjunto '{name}' não declara campo nenhum, então nada o popula")
            continue

        seen_fields: set[str] = set()
        for field in fields:
            if mapping_at(f"{doc_dir.relative_to(ROOT)}: um campo de '{name}'", field,
                          "um campo é um mapeamento de name, type e o que mais o declara") is None:
                continue

            fname = required_text(f"{doc_dir.relative_to(ROOT)}: o name de um campo de '{name}'",
                                  field.get("name"), "um campo é nomeado por texto")
            if fname is None:
                continue

            if fname in seen_fields:
                fail(
                    f"{doc_dir.relative_to(ROOT)}: {name}.{fname} declarado duas "
                    f"vezes; os dois não podem ser alcançados e uma referência resolve "
                    f"para o último lido"
                )
            seen_fields.add(fname)

        _check_grain(doc_dir, ds, name, seen_fields)
        _check_childof_shape(doc_dir, ds, name)
        parents = {d["name"]: d for d in datasets_of(contract)
                   if isinstance(d, dict) and isinstance(d.get("name"), str)}
        _check_non_empty(doc_dir, ds, name, parents)
        _check_empty_only_when_declared(doc_dir, ds, name, parents)

    _check_childof_cycles(doc_dir, contract)


def _check_grain(doc_dir: Path, ds: dict, name: str, fields: set[str]) -> None:
    """As chaves do grão são campos que o conjunto declara.

    Um grão sobre campo inexistente é a exigência de uma linha por combinação que
    nunca é conferida: o arquivo sai com a mesma rubrica duas vezes e nada acusa.
    """
    grain = optional_at(f"{doc_dir.relative_to(ROOT)}: {name}", ds, "grain")

    if grain is None or grain == "singleton":
        return

    if not isinstance(grain, list):
        fail(f"{doc_dir.relative_to(ROOT)}: {name}.grain é {grain!r}; é 'singleton' ou uma lista de campos")
        return

    for key in grain:
        if not isinstance(key, str) or key not in fields:
            fail(f"{doc_dir.relative_to(ROOT)}: {name}.grain nomeia {key!r}, campo que o conjunto não declara")


def _check_non_empty(doc_dir: Path, ds: dict, name: str, parents: dict) -> None:
    """`nonEmpty` é booleano e vale num conjunto aberto de topo ou pendurado num
    singleton de topo.

    O motor recusa o mesmo: num singleton não diz nada (é sempre uma linha), num
    conjunto fechado o motor já recusa a leitura que não alcançou linha nenhuma, e
    num conjunto aninhado num pai de várias linhas "vazio" poderia ser sob um pai ou
    sob todos.
    """
    if "nonEmpty" not in ds:
        return

    where = f"{doc_dir.relative_to(ROOT)}: {name}.nonEmpty"
    value = ds.get("nonEmpty")

    if not isinstance(value, bool):
        fail(f"{where} é {value!r}; é true ou false")
        return

    if not value:
        return

    if ds.get("grain") == "singleton":
        fail(f"{where} declarado num singleton, que é sempre exatamente uma linha")
    elif "rowSet" in ds:
        fail(f"{where} declarado num conjunto fechado; a leitura que não alcança linha nenhuma já é recusada")
    elif "childOf" in ds and not _hangs_from_top_singleton(ds, parents):
        fail(f"{where} declarado num conjunto aninhado num pai que não é singleton de topo, onde vazio "
             f"poderia ser sob um pai ou sob todos")


def _check_empty_only_when_declared(doc_dir: Path, ds: dict, name: str, parents: dict) -> None:
    """`emptyOnlyWhenDeclared` é booleano e vale onde `nonEmpty` vale, e não ao lado dele.

    O conjunto que só sai vazio quando o mapeamento o declara vazio (`emptyReason`) não
    tem sentido num singleton (é sempre uma linha), num conjunto fechado (a leitura que
    não alcança linha nenhuma já é recusada) nem sob um pai de várias linhas ("vazio"
    poderia ser sob um pai ou sob todos); e ao lado de `nonEmpty: true` ele diria o
    mesmo duas vezes: um conjunto que nunca sai vazio não tem vazio a declarar.
    O motor recusa o mesmo (readEmptyOnlyWhenDeclared, resolveChildOf).
    """
    if "emptyOnlyWhenDeclared" not in ds:
        return

    where = f"{doc_dir.relative_to(ROOT)}: {name}.emptyOnlyWhenDeclared"
    value = ds.get("emptyOnlyWhenDeclared")

    if not isinstance(value, bool):
        fail(f"{where} é {value!r}; é true ou false")
        return

    if not value:
        return

    if ds.get("grain") == "singleton":
        fail(f"{where} declarado num singleton, que é sempre exatamente uma linha")
    elif "rowSet" in ds:
        fail(f"{where} declarado num conjunto fechado; a leitura que não alcança linha nenhuma já é recusada")
    elif ds.get("nonEmpty") is True:
        fail(f"{where} ao lado de nonEmpty; um conjunto que nunca sai vazio não tem vazio a declarar")
    elif "childOf" in ds and not _hangs_from_top_singleton(ds, parents):
        fail(f"{where} declarado num conjunto aninhado num pai que não é singleton de topo, onde vazio "
             f"poderia ser sob um pai ou sob todos")


def _hangs_from_top_singleton(ds: dict, parents: dict) -> bool:
    """O conjunto pende de um singleton de topo: lá, "vazio" tem um só sentido."""
    child_of = ds.get("childOf")
    name = child_of.get("dataset") if isinstance(child_of, dict) else None
    parent = parents.get(name) if isinstance(name, str) else None
    return isinstance(parent, dict) and parent.get("grain") == "singleton" and "childOf" not in parent


def _check_childof_shape(doc_dir: Path, ds: dict, name: str) -> None:
    """A declaração de childOf tem a forma que os leitores esperam.

    Denunciado AQUI, no leitor cru, porque `child_parent` responde None para uma
    declaração malformada — o que os leitores precisam para não estourar, e que
    sozinho leria como "este conjunto não pende de ninguém". Um curador que escreveu
    `childOf` e teve a linha ignorada em silêncio é a falha que este arquivo inteiro
    existe para não ter: a seção sai do arquivo e nada acusa.
    """
    if "childOf" not in ds:
        return

    childof = mapping_at(f"{doc_dir.relative_to(ROOT)}: {name}.childOf", ds.get("childOf"),
                         "childOf é um mapeamento que nomeia o conjunto de que este pende")
    if childof is None:
        return

    required_text(f"{doc_dir.relative_to(ROOT)}: {name}.childOf.dataset", childof.get("dataset"),
                  "childOf nomeia o conjunto pai por texto")


def _check_childof_cycles(doc_dir: Path, contract: dict) -> None:
    parents = {ds["name"]: child_parent(ds) for ds in datasets_of(contract)}

    for start in parents:
        seen = {start}
        current = parents.get(start)

        while current is not None:
            if current in seen:
                fail(
                    f"{doc_dir.relative_to(ROOT)}: childOf fecha um ciclo em '{current}' — "
                    f"nenhum desses conjuntos tem raiz, então nenhum é publicado"
                )
                break

            seen.add(current)
            current = parents.get(current)



# As chaves que o motor lê em `filing` (pkg/reporter/contract/filing.go, filingKeys).
FILING_KEYS = {"period", "remittance", "approve", "allowEmpty", "splitBy", "eventId", "excludes", "fileName", "validator",
               "archive"}
# `filing.validator`: o nome do validador do regulador (filing_validator.go, validatorNamePattern).
VALIDATOR_NAME = re.compile(r"[a-z0-9-]{1,40}")
EVENT_ID_KEYS = {"field", "prefix"}
EXCLUDES_KEYS = {"parameter", "documents"}
# `filing.fileName`: o tamanho máximo do nome, em bytes, e o que um valor de parâmetro tem de
# ser para entrar nele (pkg/reporter/contract/filing_file_name.go, maxFileNameBytes e
# safeFileNamePiece).
FILE_NAME_MAX_BYTES = 200
FILE_NAME_PIECE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")
# Um caractere do texto de `fileName`, fora dos marcadores (isFileNameRune).
FILE_NAME_CHAR = re.compile(r"[A-Za-z0-9._-]")
# `filing.archive`: o documento entregue como um zip (pkg/reporter/contract/filing_archive.go):
# as chaves que ele lê, o formato de saída que pede, quantos arquivos o zip leva e o que um
# nome de arquivo na raiz do zip é (archiveFileNamePattern).
ARCHIVE_KEYS = {"fileName", "files"}
ARCHIVE_OUTPUT = "zip"
ARCHIVE_MAX_FILES = 100
ARCHIVE_FILE_NAME = re.compile(r"[A-Za-z0-9_][A-Za-z0-9._-]{0,99}")
# `filing.eventId.prefix`: no máximo tantos caracteres (filing_event_id.go, maxEventIDPrefix).
EVENT_ID_PREFIX_MAX = 16
# Quais gerações de uma entrega podem ser aprovadas: qualquer uma (o padrão, igual a
# não escrever) ou só a que nada mais novo da mesma entrega substitui.
FILING_APPROVE = ("any", "newest")
REMITTANCE_KEYS = {"parameter", "original", "replacement", "reference"}


def check_multiple_period(doc_dir: Path, contract: dict) -> None:
    """Um parâmetro `multiple` nunca faz parte do período da entrega.

    O período é congelado em cada relatório e repetido na leitura de quem substitui
    quem; uma lista de até 1000 valores iria junto em cada um. O motor recusa o
    contrato na carga quando o período tem um parâmetro `multiple`, nomeado em
    `filing.period` ou derivado: sem `period` (com ou sem bloco `filing`), o período é
    todo parâmetro menos o da remessa e a referência dela. `period: []` declara um
    documento sem período.
    """
    filing = contract.get("filing") if isinstance(contract.get("filing"), dict) else {}
    params = {p["name"]: p for p in parameters_of(contract)
              if isinstance(p, dict) and isinstance(p.get("name"), str)}
    if "period" in filing and not isinstance(filing["period"], list):
        return  # a forma, check_filing a recusa
    _, period = _period_parameters(filing, params)
    if "period" in filing:
        how = "filing.period nomeia"
    else:
        how = "sem filing.period, o período é todo parâmetro menos o da remessa, e inclui"
    for name in period:
        if params.get(name, {}).get("multiple") is True:
            fail(f"{doc_dir.relative_to(ROOT)}: {how} {name!r}, que é multiple; o período é um valor por "
                 "parâmetro, e o motor recusa a lista nele: declare filing.period só com parâmetros escalares, "
                 "ou `period: []` para um documento sem período")


def check_filing(doc_dir: Path, contract: dict) -> None:
    """O bloco `filing` diz o que faz duas gerações serem a MESMA entrega, nas palavras do contrato.

    O motor é genérico: não sabe o que é data-base nem que, no BCB, "I" é inclusão e
    "S" é substituição. Ele aplica três regras — uma original aprovada por período,
    substituição só depois da original aprovada, e a geração mais nova do mesmo
    período e da mesma remessa substitui a anterior não aprovada — sobre os
    parâmetros que este bloco nomeia. Um nome errado aqui desliga a regra em
    silêncio, ou a aplica sobre o parâmetro errado; por isso é conferido.

    As outras chaves do motor também são lidas aqui: `fileName` (o nome com que o
    arquivo é entregue), `splitBy`, `eventId` e `excludes`, com as recusas que o
    motor faz na carga e que só pedem parâmetros, metadata e conjuntos.
    """
    if "filing" not in contract:
        return

    where = f"{doc_dir.relative_to(ROOT)}: filing"
    filing = mapping_at(where, contract.get("filing"),
                        "filing é um mapeamento de period, remittance, approve, allowEmpty, splitBy, "
                        "eventId, excludes, fileName, validator e archive")
    if filing is None:
        return

    for key in sorted(set(filing) - FILING_KEYS):
        fail(f"{where} declara {key!r}, que o motor não conhece; filing aceita {sorted(FILING_KEYS)}")

    # O motor recusa na carga qualquer outra grafia, inclusive "" e true: a regra de
    # aprovar só a mais nova não pode ficar desligada por um valor que parece certo.
    if "approve" in filing and filing.get("approve") not in FILING_APPROVE:
        fail(f"{where}.approve é {filing.get('approve')!r}; aceita {list(FILING_APPROVE)}")

    # `allowEmpty: true` deixa o motor congelar um arquivo de 0 byte (o documento que, num
    # caso legítimo, não tem linha); sem a chave, o vazio é recusado. O motor recusa na
    # carga um valor que não seja booleano.
    if "allowEmpty" in filing and not isinstance(filing.get("allowEmpty"), bool):
        fail(f"{where}.allowEmpty é {filing.get('allowEmpty')!r}; é true ou false")

    params = {}
    for param in parameters_of(contract):
        if isinstance(param, dict) and isinstance(param.get("name"), str):
            params[param["name"]] = param

    period: list = []
    if "period" in filing:
        raw = filing.get("period")
        period = sequence_at(f"{where}.period", raw,
                             "period é a lista dos parâmetros que fazem duas gerações serem a mesma entrega")
        # `period: []` ESCRITO é declaração: o documento não tem período, e toda
        # geração do documento para um declarante é a mesma entrega — uma original,
        # depois só substituições (um cadastro enviado uma vez e retificado quando
        # muda). O motor grava esse período como `*`. Vazio sem lista nenhuma
        # (`period:`) continua reprovado: não diz nem uma coisa nem outra.
        if raw is None:
            fail(f"{where}.period está vazio; omita-o (todo parâmetro, menos o da remessa), "
                 "nomeie ao menos um ou escreva [] para um documento sem período")
        seen: set = set()
        for name in period:
            if not isinstance(name, str):
                fail(f"{where}.period tem {name!r}; cada item é o nome de um parâmetro")
                continue
            if name in seen:
                fail(f"{where}.period nomeia {name!r} duas vezes")
            seen.add(name)
            if name not in params:
                fail(f"{where}.period nomeia {name!r}, que não é parâmetro deste contrato")

    if "validator" in filing and not (isinstance(filing["validator"], str) and VALIDATOR_NAME.fullmatch(filing["validator"])):
        fail(f"{where}.validator é {filing['validator']!r}; é um nome de 1 a 40 letras minúsculas, dígitos e hífens")

    split_by = _read_split_by(where, filing)
    metadata = contract.get("metadata") if isinstance(contract.get("metadata"), dict) else {}
    _check_split_set(where, contract, filing, params, split_by)
    _check_file_name(where, filing, params, metadata.get("output"), split_by)
    _check_archive(where, filing, params, metadata.get("output"), split_by)
    _check_event_id(where, contract, filing)
    _check_excludes(where, filing, params, metadata.get("id"), split_by)

    if "remittance" not in filing:
        return

    rwhere = f"{where}.remittance"
    remittance = mapping_at(rwhere, filing.get("remittance"),
                            "remittance é um mapeamento de parameter, original e replacement")
    if remittance is None:
        return

    for key in sorted(set(remittance) - REMITTANCE_KEYS):
        fail(f"{rwhere} declara {key!r}, que o motor não conhece; remittance aceita {sorted(REMITTANCE_KEYS)}")

    name = required_text(f"{rwhere}.parameter", remittance.get("parameter"),
                         "parameter nomeia o parâmetro que diz se a entrega é original ou substituição")
    original = required_text(f"{rwhere}.original", remittance.get("original"),
                             "original é o valor do parâmetro que marca a entrega original do período")
    replacements = _replacement_values(rwhere, remittance.get("replacement"))

    if name is not None:
        if name not in params:
            fail(f"{rwhere}.parameter nomeia {name!r}, que não é parâmetro deste contrato")
        elif name in period:
            fail(f"{rwhere}.parameter {name!r} também está em period; a remessa não é parte do período")
        elif params[name].get("multiple") is True:
            # A remessa é UM valor, o da original ou o de uma substituição; numa lista as
            # regras de original e substituição deixariam de valer sem aviso.
            fail(f"{rwhere}.parameter nomeia {name!r}, que é uma lista (multiple); a remessa é um valor só")
        else:
            domain = params[name].get("domain")
            values = domain if isinstance(domain, list) else []
            labelled = [("original", original)] + [("replacement", value) for value in replacements]
            for label, value in labelled:
                if value is not None and value not in values:
                    fail(f"{rwhere}.{label} {value!r} está fora do domain do parâmetro {name!r} ({values})")

    if original is not None and original in replacements:
        fail(f"{rwhere} usa {original!r} para original e para replacement; as duas remessas precisam ser distintas")

    # `reference` nomeia o parâmetro que carrega o identificador da entrega que a
    # substituição substitui — o recibo que o regulador devolveu. É exigido na
    # substituição e recusado na original, então não pode ser obrigatório nem ter
    # default (os dois o poriam em toda original), nem ser a remessa, nem fazer
    # parte do período: recibo não é período.
    reference = None
    if "reference" in remittance:
        reference = required_text(f"{rwhere}.reference", remittance.get("reference"),
                                  "reference nomeia o parâmetro que carrega o que a substituição substitui")
    if reference is not None:
        if reference not in params:
            fail(f"{rwhere}.reference nomeia {reference!r}, que não é parâmetro deste contrato")
        elif reference == name:
            fail(f"{rwhere}.reference nomeia {reference!r}, o próprio parâmetro da remessa; "
                 "a referência é um valor à parte")
        elif reference in period:
            fail(f"{rwhere}.reference {reference!r} também está em period; o que a substituição substitui "
                 "não faz o período")
        elif params[reference].get("required") is True:
            fail(f"{rwhere}.reference nomeia {reference!r}, que é obrigatório, então toda original o "
                 "carregaria; declare-o não obrigatório e a remessa o exige na substituição")
        elif "default" in params[reference]:
            fail(f"{rwhere}.reference nomeia {reference!r}, que tem default, então toda original o "
                 "carregaria; remova o default")
        elif not params[reference].get("pattern"):
            # Uma substituição que carrega a referência dispensa original aprovada no
            # Reporter, então a referência faz as vezes da original: o mínimo é ter o
            # formato escrito do que o regulador devolve.
            fail(f"{rwhere}.reference nomeia {reference!r}, que não declara pattern; a referência faz as "
                 "vezes da original, então declare o formato do que o regulador devolve")

    # Remessa sobre um período feito de nada: sem `period` e com a remessa como
    # único parâmetro, o período derivado não tem parâmetro nenhum e o motor o
    # grafaria como o de um relatório anterior ao registro de períodos — que as
    # regras de original e substituição deixam de lado. O motor recusa; aqui
    # também. Documento sem período escreve `period: []`.
    if name is not None and "period" not in filing and params and set(params) <= {name, reference}:
        fail(f"{where}.period foi omitido e todo parâmetro é {name!r} ou a sua referência, então nenhum "
             "parâmetro faria o período e as regras de original e substituição não se aplicariam; escreva "
             "period: [] para um documento sem período")


def split_set_name(contract: dict) -> str | None:
    """O conjunto dividido do contrato: cada linha dele é uma entrega à parte.

    None quando o contrato não nomeia um em texto; a forma errada é recusada em
    _read_split_by e _check_split_set.
    """
    filing = contract.get("filing")
    name = filing.get("splitBy") if isinstance(filing, dict) else None
    return name if isinstance(name, str) and name else None


def excluded_documents(contract: dict) -> list[str]:
    """Os documentos que `filing.excludes.documents` nomeia, em texto; nenhum quando a forma é outra."""
    filing = contract.get("filing")
    block = filing.get("excludes") if isinstance(filing, dict) else None
    documents = block.get("documents") if isinstance(block, dict) else None
    return [d for d in documents if isinstance(d, str)] if isinstance(documents, list) else []


def _replacement_values(where: str, raw) -> list:
    """`replacement` é um valor ou uma lista deles: ao menos um, nenhum repetido.

    Um regulador com mais de um tipo de substituição (a retificação "a pedido" da
    Receita ao lado da comum) lista todos; cada um é gravado como substituição.
    """
    if not isinstance(raw, list):
        value = required_text(f"{where}.replacement", raw,
                              "replacement é o valor do parâmetro que marca a substituição, ou a lista deles")
        return [value] if value is not None else []

    if not raw:
        fail(f"{where}.replacement é uma lista vazia; uma remessa tem ao menos um valor de substituição")
        return []

    values: list = []
    for item in raw:
        if not isinstance(item, str) or not item:
            fail(f"{where}.replacement lista {item!r}; cada valor de substituição é um texto que o parâmetro aceita")
            continue
        if item in values:
            fail(f"{where}.replacement lista {item!r} duas vezes")
            continue
        values.append(item)

    return values


def _read_split_by(where: str, filing: dict) -> str | None:
    """`splitBy` na forma que o motor lê: o nome, não vazio, do conjunto dividido.

    Escrita e vazia é recusa, como nas outras construções opcionais. Devolve o nome
    escrito, ou None.
    """
    split_by = optional_at(where, filing, "splitBy")
    if split_by is not None and (not isinstance(split_by, str) or not split_by):
        fail(f"{where}.splitBy é {split_by!r}; nomeia o conjunto cuja linha é entregue uma a uma")
        split_by = None

    return split_by


def _period_parameters(filing: dict, params: dict) -> tuple[bool, list]:
    """O período da entrega como o motor o responde (Contract.PeriodParameters).

    Devolve (sem período, nomes): `period: []` escrito é o documento sem período;
    `period` com nomes é a lista escrita; sem `period`, todo parâmetro menos o da
    remessa e a referência dela.
    """
    raw = filing.get("period")
    if isinstance(raw, list):
        if not raw:
            return True, []
        return False, [name for name in raw if isinstance(name, str)]

    remittance = filing.get("remittance") if isinstance(filing.get("remittance"), dict) else {}
    outside = [remittance.get("parameter"), remittance.get("reference")]

    return False, [name for name in params if name not in outside]


def _check_split_set(where: str, contract: dict, filing: dict, params: dict, split_by: str | None) -> None:
    """O conjunto de `splitBy` divide a entrega: o resolveSplit do motor, na mesma ordem.

    Um conjunto declarado, num documento com período, de muitas linhas, aberto, de
    topo e com grain: cada linha dele é uma entrega à parte, e os valores do grain a
    distinguem da outra. Só a primeira recusa, como o motor.
    """
    if split_by is None:
        return

    at = f"{where}.splitBy"
    ds = next((d for d in datasets_of(contract) if d["name"] == split_by), None)
    no_period, period = _period_parameters(filing, params)

    if ds is None:
        fail(f"{at} nomeia {split_by!r}, que não é conjunto deste contrato; nomeia o conjunto cuja linha "
             "é entregue uma a uma")
    elif no_period:
        fail(f"{at} está declarado com `period: []`; o período de cada entrega dividida estende o período "
             "do documento, então um documento dividido declara um")
    elif not period:
        fail(f"{at} está declarado e nenhum parâmetro faz o período da entrega: `period` foi omitido e o "
             "contrato não tem parâmetro de onde derivá-lo. O período de cada entrega dividida estende o do "
             "documento, então um documento dividido o declara em filing.period")
    elif ds.get("grain") == "singleton":
        fail(f"{at} nomeia {split_by!r}, um singleton; a divisão entrega cada linha à parte, então o conjunto "
             "dividido tem muitas linhas")
    elif ds.get("rowSet") is not None:
        fail(f"{at} nomeia {split_by!r}, um conjunto fechado, cujas linhas são do catálogo; a divisão entrega "
             "uma linha dos dados do cliente por entrega, então o conjunto dividido é aberto")
    elif ds.get("childOf") is not None:
        parent = child_parent(ds)
        fail(f"{at} nomeia {split_by!r}, que pende de {parent if parent else 'outro conjunto'!r}; cada linha "
             "do conjunto dividido é uma entrega à parte, então o conjunto dividido é de topo")
    elif not (isinstance(ds.get("grain"), list) and ds.get("grain")):
        fail(f"{at} nomeia {split_by!r}, que não declara grain; os valores do grain distinguem uma entrega "
             "dividida da outra, então o conjunto dividido declara os campos que fazem a linha única")


def _check_event_id(where: str, contract: dict, filing: dict) -> None:
    """`filing.eventId`: o campo gerado que a resposta do regulador nomeia, e o prefixo dela.

    Um mapeamento de `field` (obrigatório) e `prefix`. O prefixo é qualquer escalar,
    lido como texto (o motor o lê por OptionalString): até 16 caracteres de ASCII
    imprimível, sem espaço. O campo é `<conjunto>.<campo>`, de um conjunto e de um
    campo declarados, e gerado (`generate`). A ordem é a do motor (readEventID,
    refuseEventIDPrefix, resolveEventID), e só a primeira recusa.
    """
    raw = optional_at(where, filing, "eventId")
    if raw is None:
        return

    at = f"{where}.eventId"
    block = mapping_at(at, raw, "eventId é um mapeamento de field e prefix: o campo gerado que a resposta "
                                "do regulador nomeia")
    if block is None:
        return

    unknown = sorted(set(block) - EVENT_ID_KEYS, key=str)
    for key in unknown:
        fail(f"{at} declara {key!r}, que o motor não conhece; eventId aceita {sorted(EVENT_ID_KEYS)}")
    if unknown:
        return

    written = required_text(f"{at}.field", block.get("field"), "field é obrigatório em eventId")
    if written is None:
        return

    prefix = optional_at(at, block, "prefix")
    if isinstance(prefix, (list, dict)):
        fail(f"{at}.prefix é {prefix!r}; é o texto que a resposta do regulador escreve antes do valor gerado")
        return
    text = "" if prefix is None else str(prefix)
    if len(text) > EVENT_ID_PREFIX_MAX:
        fail(f"{at}.prefix tem {len(text)} caracteres; um prefixo tem no máximo {EVENT_ID_PREFIX_MAX}: os "
             "poucos caracteres que a resposta do regulador escreve antes do valor gerado")
        return
    if any(char <= " " or char > "~" for char in text):
        fail(f"{at}.prefix tem um espaço, um caractere de controle ou um caractere fora do ASCII imprimível; "
             "a resposta do regulador grafa o id do evento como o prefixo e o valor juntos, então o prefixo "
             "é ASCII imprimível sem espaço")
        return

    set_name, dot, field_name = written.partition(".")
    ds = next((d for d in datasets_of(contract) if d["name"] == set_name), None)
    if not dot or not set_name or not field_name or "." in field_name:
        fail(f"{at}.field é {written!r}, que não é <conjunto>.<campo>; nomeia o campo gerado que a resposta "
             "do regulador nomeia pelo conjunto e pelo campo, unidos por um ponto")
    elif ds is None:
        fail(f"{at}.field nomeia {written!r}, e {set_name!r} não é conjunto deste contrato")
    elif not any(f["name"] == field_name for f in fields_of(ds)):
        fail(f"{at}.field nomeia {written!r}, e o conjunto {set_name!r} não declara o campo {field_name!r}")
    elif all(f.get("generate") is None for f in fields_of(ds) if f["name"] == field_name):
        fail(f"{at}.field nomeia {written!r}, que o motor não gera; a resposta do regulador nomeia um evento "
             "pelo valor que o motor gerou para ele, então o campo declara `generate:`")


def _check_excludes(where: str, filing: dict, params: dict, self_id: object, split_by: str | None) -> None:
    """`filing.excludes`: o parâmetro com o recibo da entrega excluída e os documentos que ela exclui.

    O readExcludes do motor, na mesma ordem e só a primeira recusa: o parâmetro é
    declarado, string, nem o da remessa nem a referência dela, e faz o período (uma
    exclusão é uma entrega por recibo excluído); `documents` lista ao menos um
    documento, nenhum vazio, nenhum duas vezes, nunca o próprio; e o documento não é
    dividido. Que os documentos nomeados existem, o motor confere com o catálogo
    inteiro, e não é refeito aqui.
    """
    raw = optional_at(where, filing, "excludes")
    if raw is None:
        return

    at = f"{where}.excludes"
    block = mapping_at(at, raw, "excludes é um mapeamento de parameter e documents: o que a entrega deste "
                                "documento exclui")
    if block is None:
        return

    unknown = sorted(set(block) - EXCLUDES_KEYS, key=str)
    for key in unknown:
        fail(f"{at} declara {key!r}, que o motor não conhece; excludes aceita {sorted(EXCLUDES_KEYS)}")
    if unknown:
        return

    name = required_text(f"{at}.parameter", block.get("parameter"), "parameter é obrigatório em excludes")
    if name is None:
        return

    pat = f"{at}.parameter"
    remittance = filing.get("remittance") if isinstance(filing.get("remittance"), dict) else {}
    no_period, period = _period_parameters(filing, params)
    if name not in params:
        fail(f"{pat} nomeia {name!r}, que não é parâmetro deste contrato")
        return
    if params[name].get("type") != "string":
        fail(f"{pat} nomeia {name!r}, do tipo {params[name].get('type')!r}; ele carrega o recibo da entrega "
             "excluída, que é string")
        return
    if remittance and name == remittance.get("parameter"):
        fail(f"{pat} nomeia {name!r}, o parâmetro da remessa; o recibo da entrega excluída é um valor à parte, "
             "e não qual entrega do período esta é")
        return
    if remittance and name == remittance.get("reference"):
        fail(f"{pat} nomeia {name!r}, a referência da remessa; a referência carrega o que a substituição "
             "substitui, e o recibo da entrega excluída é um parâmetro à parte")
        return
    if no_period or name not in period:
        how = "e filing.period é []" if no_period else "que filing.period deixa de fora"
        fail(f"{pat} nomeia {name!r}, {how}; uma exclusão é uma entrega por recibo excluído, então o recibo "
             f"faz o período: nomeie {name!r} em filing.period")
        return

    documents = optional_at(at, block, "documents") if "documents" in block else []
    if documents is None:
        return
    problem = _excludes_documents_refusal(f"{at}.documents", documents, self_id)
    if problem:
        fail(problem)
        return

    if split_by is not None:
        fail(f"{at} num documento dividido por {split_by!r}; uma exclusão é uma entrega por recibo excluído, "
             "então sai inteira")


def _excludes_documents_refusal(dat: str, documents: object, self_id: object) -> str:
    """A primeira recusa do readExcludes do motor a `excludes.documents`, ou "" quando a lista serve."""
    if not isinstance(documents, list):
        return (f"{dat} é {documents!r}; documents é a lista dos documentos cujas entregas este documento pode "
                "excluir")
    if not documents:
        return (f"{dat} não nomeia documento nenhum; uma exclusão nomeia os documentos cujas entregas ela pode "
                "excluir")
    for index, document in enumerate(documents):
        if document is None or isinstance(document, (list, dict)):
            return f"{dat} lista {document!r}; cada item é o id de um documento cujas entregas este pode excluir"
        if document == "":
            return f"{dat} lista um nome vazio; cada item é o id de um documento cujas entregas este pode excluir"
        if document in documents[:index]:
            return f"{dat} nomeia {document!r} duas vezes"
        if document == self_id:
            return (f"{dat} nomeia {document!r}, o próprio documento deste contrato; uma exclusão exclui as "
                    "entregas de outro documento")
    return ""


def _parse_file_name(template: str) -> tuple[list[tuple[str, str]], str]:
    """O nome em pedaços: ("texto", ...) e ("marcador", nome do parâmetro).

    Devolve também o primeiro motivo que impede a leitura, como o resto da frase da
    recusa, ou "" quando lê. É o parseFileName do motor, na mesma ordem.
    """
    parts: list[tuple[str, str]] = []
    current = ""
    opened = False

    for char in template:
        if char == "{" and opened:
            return [], "abre um marcador dentro de outro; um marcador é o nome de um parâmetro, como {caso}"
        if char == "{":
            if current:
                parts.append(("texto", current))
            current = ""
            opened = True
        elif char == "}" and not opened:
            return [], "fecha com '}' um marcador que não abriu"
        elif char == "}":
            if not current:
                return [], "tem um marcador vazio {}; um marcador nomeia um parâmetro, como {caso}"
            parts.append(("marcador", current))
            current = ""
            opened = False
        elif not opened and not FILE_NAME_CHAR.fullmatch(char):
            return [], (f"{char!r} não cabe num nome de arquivo; o texto é letra, algarismo, '.', '_' e '-', "
                        "e um parâmetro se escreve {nome}")
        else:
            current += char

    if opened:
        return [], "abre um marcador com '{' e não o fecha"
    if current:
        parts.append(("texto", current))

    return parts, ""


def _file_name_marker_refusal(at: str, parts: list[tuple[str, str]], params: dict) -> str:
    """A primeira recusa a um marcador do nome, na ordem dos marcadores, ou "" quando todos servem."""
    unsafe = ("que um nome de arquivo não leva: um valor num nome de arquivo é uma letra ou um algarismo "
              "seguido de até 63 letras, algarismos, '.', '_' ou '-'")
    # O YAML daqui já converteu o que não está entre aspas (`.5` é 0.5, `+1` é 1), e o motor
    # lê o texto escrito: só um valor escrito como texto é conferido igual nos dois.
    not_text = ("que não é texto; escreva entre aspas: o motor lê o texto escrito, e o que o YAML "
                "converteu já não é ele")
    for kind, name in parts:
        if kind != "marcador":
            continue
        param = params.get(name)
        if param is None:
            return f"{at} nomeia '{{{name}}}', e {name!r} não é parâmetro deste contrato"
        if param.get("multiple") is True:
            return (f"{at} nomeia '{{{name}}}', e {name!r} é multiple; um nome de arquivo leva um valor só, "
                    "então o marcador nomeia um parâmetro de um valor")
        default = param.get("default")
        if default is not None and not isinstance(default, str):
            return f"{at} nomeia '{{{name}}}', e o default de {name!r} é {default!r}, {not_text}"
        if default is not None and not FILE_NAME_PIECE.fullmatch(default):
            return f"{at} nomeia '{{{name}}}', e o default de {name!r} é {default!r}, {unsafe}"
        domain = param.get("domain") if isinstance(param.get("domain"), list) else []
        for value in domain:
            if value is not None and not isinstance(value, str):
                return f"{at} nomeia '{{{name}}}', e o domain de {name!r} lista {value!r}, {not_text}"
            if value is not None and not FILE_NAME_PIECE.fullmatch(value):
                return f"{at} nomeia '{{{name}}}', e o domain de {name!r} lista {value!r}, {unsafe}"
    return ""


def _check_file_name(where: str, filing: dict, params: dict, output: object, split_by: str | None) -> None:
    """`filing.fileName`: o nome com que o arquivo é entregue, que o motor sabe preencher.

    Texto e marcadores `{parametro}`. O motor recusa na carga
    (pkg/reporter/contract/filing_file_name.go) o que não é texto, o vazio, o maior que
    200 bytes, o marcador mal escrito, o texto fora de [A-Za-z0-9._-], o marcador de
    parâmetro que não existe ou é `multiple`, o parâmetro cujo default ou valor do
    domain não cabe num nome de arquivo, o nome que começa com '.' ou '-', o que não
    termina na extensão de `metadata.output` (sem caixa) e o nome num documento
    dividido (`splitBy`). Na mesma ordem, e só a primeira recusa, como ele.

    Duas recusas são só daqui, mais estritas que o motor: `fileName: ~`, que ele lê
    como ausente (optional_at), e o default ou valor do domain do parâmetro de um
    marcador que não é texto, porque o PyYAML já o converteu e o motor lê o escrito.
    """
    template = optional_at(where, filing, "fileName")
    if template is None:
        return

    if not _delivered_name_is_usable(f"{where}.fileName", template, params, output):
        return

    if split_by is not None:
        fail(f"{where}.fileName num documento dividido por {split_by!r}; a entrega dividida sai em um arquivo por "
             "linha do conjunto, e um nome só não os distingue")


def _check_archive(where: str, filing: dict, params: dict, output: object, split_by: str | None) -> None:
    """`filing.archive`: o documento entregue como um zip, e os arquivos que ele leva.

    O motor recusa na carga (pkg/reporter/contract/filing_archive.go) a chave que não
    conhece, o `filing.fileName` ao lado, o `metadata.output` que não é zip, o zip sem
    nome ou sem a extensão .zip, a lista com menos de 1 ou mais de 100 arquivos, o nome
    que não serve na raiz de um zip, o nome repetido (sem caixa) e o documento dividido.
    Na mesma ordem, e só a primeira recusa, como ele. O zip sem `archive` não é daqui:
    vale também sem o bloco `filing`, e é de `check_archive_output`.

    Só uma recusa é do catálogo e não do motor, e não muda o que ele aceita: aqui cada chave
    desconhecida é dita, uma recusa por chave, e o motor diz só a primeira. O resto é dele,
    na mesma ordem; o documento dividido é a última, que no motor é `refuseArchiveMismatch`.
    """
    block = optional_at(where, filing, "archive")
    if block is None:
        return

    at = f"{where}.archive"
    if not isinstance(block, dict):
        fail(f"{at} é {block!r}; archive é um mapeamento de fileName e files")
        return

    unknown = sorted(set(block) - ARCHIVE_KEYS)
    for key in unknown:
        fail(f"{at} declara {key!r}, que o motor não conhece; archive aceita {sorted(ARCHIVE_KEYS)}")
    if unknown:
        return

    if filing.get("fileName"):
        fail(f"{where}.fileName ao lado de filing.archive, que dá nome ao zip em archive.fileName; o arquivo "
             "entregue tem um nome só")
        return

    if not isinstance(output, str) or output.lower() != ARCHIVE_OUTPUT:
        fail(f"{at} com metadata.output {output!r}; o documento entregue como um zip tem metadata.output zip")
        return

    if "fileName" not in block:
        fail(f"{at}.fileName está ausente; é o nome com que o zip é entregue, como ENTREGA.ZIP")
        return
    template = optional_at(at, block, "fileName")
    if template is None or not _delivered_name_is_usable(f"{at}.fileName", template, params, output):
        return

    files = block.get("files")
    if not isinstance(files, list) or not 1 <= len(files) <= ARCHIVE_MAX_FILES:
        fail(f"{at}.files é {files!r}; é a lista dos arquivos do zip, de 1 a {ARCHIVE_MAX_FILES}, na ordem")
        return
    for index, name in enumerate(files):
        if not isinstance(name, str) or not ARCHIVE_FILE_NAME.fullmatch(name):
            fail(f"{at}.files lista {name!r}; um arquivo fica na raiz do zip, e o nome é uma letra, um algarismo ou "
                 "'_' seguido de até 99 letras, algarismos, '.', '_' ou '-'")
            return
        if name.lower() in [other.lower() for other in files[:index]]:
            fail(f"{at}.files lista {name!r} duas vezes")
            return

    if split_by is not None:
        fail(f"{at} num documento dividido por {split_by!r}; a entrega dividida sai em um arquivo por linha do "
             "conjunto, e o zip é um arquivo para a entrega inteira")


def check_archive_output(doc_dir: Path, contract: dict) -> None:
    """`metadata.output: zip` sem `filing.archive`: o zip não diz quais arquivos leva.

    É a recusa de `refuseArchiveMismatch` (pkg/reporter/contract/filing_archive.go), que
    vale em todo documento, também no que não tem o bloco `filing`. Um `archive` presente
    e malformado é de `_check_archive`: aqui só a falta da chave.
    """
    metadata = contract.get("metadata") if isinstance(contract.get("metadata"), dict) else {}
    filing = contract.get("filing") if isinstance(contract.get("filing"), dict) else {}
    output = metadata.get("output")
    if isinstance(output, str) and output.lower() == ARCHIVE_OUTPUT and "archive" not in filing:
        fail(f"{doc_dir.relative_to(ROOT)}: metadata.output é zip, e filing.archive não diz quais arquivos o zip leva")


def archive_files(contract: dict) -> list[str]:
    """Os arquivos que `filing.archive` declara; [] no documento de um arquivo só."""
    filing = contract.get("filing") if isinstance(contract.get("filing"), dict) else {}
    block = filing.get("archive") if isinstance(filing.get("archive"), dict) else {}
    files = block.get("files")
    return [name for name in files if isinstance(name, str)] if isinstance(files, list) else []


# As codificações de saída que o motor escreve (pongo.OutputEncodings) e os blocos que decidem
# se, ou quantas vezes, o corpo de um archivefile roda (templateutils/archive-blocks.go, deciders).
OUTPUT_ENCODINGS = ("utf-8", "ascii", "iso-8859-1", "utf-16be")
ARCHIVE_DECIDERS = {"for", "if", "ifequal", "ifnotequal", "ifchanged", "macro", "archivefile"}

# O `\s` do Go é exatamente estes cinco caracteres; o do Python também leva `\v` e os espaços
# Unicode. Cada expressão do motor entra como ele a escreve, e `_go_regex` troca o `\s`.
GO_REGEX_SPACE = "[\\t\\n\\f\\r ]"


def _go_regex(pattern: str, flags: int = 0) -> re.Pattern:
    """Uma expressão do motor (RE2), com `\\s` como o Go o lê e o resto em ASCII."""
    return re.compile(pattern.replace("\\s", GO_REGEX_SPACE), flags | re.ASCII)


# Onde o motor vê um marcador, escrito como estiver (OutputEncodingMarkers, outputEncodingWords),
# e o que ele de fato lê como marcador (pongo.ReadsOutputEncodingMarker, outputEncodingRegex).
OUTPUT_ENCODING_WORDS = _go_regex(r"\{#-?\s*reporter\s*:\s*output[-_ ]?encoding\b\s*=?\s*([^#]*?)\s*#\}", re.IGNORECASE)
OUTPUT_ENCODING_READ = _go_regex(r"\{#\s*reporter:output-encoding\s*=\s*([\w-]+)\s*#\}")
# O fecho de um `{% comment %}` (templateutils/template.go, commentCloseRegex).
COMMENT_CLOSE = _go_regex(r"\{%-?\s*endcomment\s*-?%\}")
ARCHIVE_TAG_KEYWORD = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
ARCHIVE_TAG_NAME = re.compile(r"\"([^\"]*)\"|'([^']*)'")


def _scan_tags(template: str) -> list[tuple[int, str]]:
    """As tags `{% %}` que o motor RODA, em ordem: (posição, corpo sem espaço e sem marca de corte).

    Port de `scanTemplate` (pkg/reporter/templateutils/template.go), numa passada só: um `{#` é
    comentário só quando o `#}` está na mesma linha, senão seus dois bytes são texto; o
    `{% verbatim %}` vai até o `{% endverbatim %}` literal; um `{% comment %}` vai até o
    `{% endcomment %}`; uma tag acaba no primeiro `%}` (sem ele, a leitura para); um `{{` sem
    `}}` é texto e faz de texto todo `{{` depois, enquanto as tags seguem rodando.
    """
    tags: list[tuple[int, str]] = []
    size = len(template)
    expression_open = False
    # Como o motor, a passada é LINEAR: `no_closer` marca até onde uma busca de `#}` que falhou já
    # chegou (um `{#` antes dele está numa linha sem fecho), e `next_line` e `next_closer` são
    # cursores que só andam para a direita (templateutils/template.go, noCloser e commentEnd).
    no_closer = 0
    next_line = next_closer = -1
    i = 0
    while i < size:
        if template.startswith("{#", i):
            if i < no_closer:
                i += 2
                continue
            if next_line < i + 2:
                found = template.find("\n", i + 2)
                next_line = size if found < 0 else found
            if next_closer < i + 2:
                found = template.find("#}", i + 2)
                next_closer = size if found < 0 else found
            if next_closer >= size:
                no_closer = size
                i += 2
            elif next_closer > next_line:
                no_closer = next_line
                i += 2
            else:
                i = next_closer + 2
        elif template.startswith("{% verbatim %}", i):
            end = template.find("{% endverbatim %}", i + len("{% verbatim %}"))
            i = size if end < 0 else end + len("{% endverbatim %}")
        elif template.startswith("{%", i):
            closer = template.find("%}", i + 2)
            if closer < 0:
                break
            body = template[i + 2:closer].strip(" \t\n\r\v\f-")
            end = closer + 2
            keyword = body
            for at, char in enumerate(body):
                if char in GO_TRIM_SPACE:
                    keyword = body[:at]
                    break
            if keyword == "comment":
                after = COMMENT_CLOSE.search(template, end)
                i = size if after is None else after.end()
                continue
            tags.append((i, body))
            i = end
        elif template.startswith("{{", i):
            if expression_open:
                i += 2
                continue
            closer = template.find("}}", i + 2)
            if closer < 0:
                expression_open = True
                i += 2
            else:
                i = closer + 2
        else:
            nxt = template.find("{", i + 1)
            if nxt < 0:
                break
            i = nxt
    return tags


def _archive_tag_name(body: str) -> tuple[str, str]:
    """A palavra da tag (identificador ASCII) e o argumento, sem " \\t\\r" nas pontas (archiveTagName)."""
    word = ARCHIVE_TAG_KEYWORD.match(body)
    if word is None:
        return "", body.strip(" \t\r")
    return word.group(0), body[word.end():].strip(" \t\r")


def archive_blocks(template: str) -> list[tuple[str, int, str, bool]]:
    """Os blocos `{% archivefile %}` do leiaute, na ordem em que ele os escreve.

    Cada bloco é `(nome, linha, inside, not_literal)`, na ordem dos campos de `ArchiveBlock`
    do motor (templateutils/archive-blocks.go): `inside` é o bloco que decide se, ou quantas
    vezes, este roda (for, if, macro, outro archivefile), vazio quando roda uma vez só; uma tag
    que não é um nome literal tem `not_literal` e `nome` vazio. Lê só as tags que o motor roda
    (`_scan_tags`); a decisão R1-c é cobrir o que uma pessoa digita, sem refazer o lexer do pongo2.
    """
    blocks: list[tuple[str, int, str, bool]] = []
    opened: list[str] = []
    for start, body in _scan_tags(template):
        keyword, argument = _archive_tag_name(body)
        if keyword.startswith("end") and keyword[3:] in ARCHIVE_DECIDERS:
            if opened:
                opened.pop()
            continue
        if keyword == "archivefile":
            line = 1 + template.count("\n", 0, start)
            inside = opened[-1] if opened else ""
            literal = ARCHIVE_TAG_NAME.fullmatch(argument)
            if literal is None:
                blocks.append(("", line, inside, True))
            else:
                blocks.append(((literal.group(1) or "") + (literal.group(2) or ""), line, inside, False))
        if keyword in ARCHIVE_DECIDERS:
            opened.append(keyword)
    return blocks


def _encoding_refusal(template: str) -> str:
    """A primeira recusa do motor ao marcador de codificação (refuseUnknownEncoding), ou "".

    Lê o texto cru: um marcador num `{# #}`, num `{% comment %}` ou num `{% verbatim %}` conta.
    """
    names = ", ".join(OUTPUT_ENCODINGS)
    markers = [(match.group(1), 1 + template.count("\n", 0, match.start()), OUTPUT_ENCODING_READ.search(match.group(0)))
               for match in OUTPUT_ENCODING_WORDS.finditer(template)]
    if len(markers) > 1:
        return (f"tem {len(markers)} marcadores output-encoding, nas linhas {markers[0][1]} e {markers[1][1]}; "
                "a saída inteira tem uma codificação só")
    for value, line, read in markers:
        if read is None:
            return (f"declara a codificação {value!r} na linha {line} numa forma que o motor não lê, e o arquivo "
                    "sairia em UTF-8; escreva {# reporter:output-encoding=NOME #}; "
                    f"as codificações são {names}")
        if value.lower() not in OUTPUT_ENCODINGS:
            return f"declara a codificação {value!r} na linha {line}, que o motor não escreve; as codificações são {names}"
    return ""


def _archive_blocks_refusal(blocks: list[tuple[str, int, str, bool]], files: list[str]) -> str:
    """A primeira recusa do motor aos blocos archivefile (refuseArchiveBlocks), ou "" quando servem."""
    printed: set[str] = set()
    for name, line, inside, not_literal in blocks:
        if not_literal:
            return (f"tem uma tag archivefile na linha {line} que não é um nome de arquivo literal; "
                    'escreva {% archivefile "NOME" %}')
        if not files:
            return f"escreve o arquivo {name!r} na linha {line}, e o contrato não declara filing.archive"
        if name not in files:
            return f"escreve o arquivo {name!r} na linha {line}, que filing.archive.files não lista"
        if name in printed:
            return f"escreve o arquivo {name!r} de novo na linha {line}"
        if inside:
            return (f"escreve o arquivo {name!r} na linha {line} dentro de um bloco {inside!r}; todo arquivo sai "
                    "exatamente uma vez, então o bloco vai dentro do archivefile e não em volta dele")
        printed.add(name)
    for name in files:
        if name not in printed:
            return f"não tem bloco archivefile para {name!r}, que filing.archive.files lista"
    return ""


def check_layout_output(doc_dir: Path, contract: dict) -> None:
    """Como o leiaute escreve a saída: o marcador de codificação e os blocos archivefile.

    É o `RefuseUnwritableCuratedLayout` do motor (pkg/reporter/contract/layout_output.go), que a
    instalação da release, o worker e o teste de conformidade perguntam: a recusa de codificação
    antes da dos blocos, e só a primeira, como ele. O texto fora dos blocos só se recusa na
    renderização, e aqui não se confere. Sem template, `check_template` já reprova.
    """
    template = doc_dir / "template.tpl"
    if not template.exists():
        return
    # Os bytes, não `read_text`: o Go conta só `\n` e lê o `\r` como ele vem.
    body = template.read_bytes().decode("utf-8")
    problem = _encoding_refusal(body) or _archive_blocks_refusal(archive_blocks(body), archive_files(contract))
    if problem:
        fail(f"{doc_dir.relative_to(ROOT)}: template.tpl {problem}")


def _delivered_name_is_usable(at: str, template: object, params: dict, output: object) -> bool:
    """As recusas do motor a um nome de entrega (readFileName); registra a primeira e diz se o nome serve."""
    if not isinstance(template, str):
        fail(f"{at} é {template!r}, que não é texto; é o nome com que o arquivo é entregue, como "
             "{caso}_CONTAS.txt")
        return False
    if not template:
        fail(f"{at} está vazio; é o nome com que o arquivo é entregue, como {{caso}}_CONTAS.txt")
        return False

    size = len(template.encode("utf-8"))
    if size > FILE_NAME_MAX_BYTES:
        fail(f"{at} tem {size} bytes; um nome de arquivo tem no máximo {FILE_NAME_MAX_BYTES}")
        return False

    parts, problem = _parse_file_name(template)
    if problem:
        fail(f"{at} é {template!r}, e {problem}")
        return False

    problem = _file_name_marker_refusal(at, parts, params)
    if problem:
        fail(problem)
        return False

    if template[0] in ".-":
        fail(f"{at} é {template!r}, e começa com {template[0]!r}; um nome de arquivo começa com letra, "
             "algarismo, '_' ou um marcador")
        return False

    if isinstance(output, str) and output:
        extension = "." + output.lower()
        if not template.lower().endswith(extension):
            fail(f"{at} é {template!r}, que não termina em {extension!r}; o arquivo é entregue no formato "
                 f"de metadata.output ({output!r}), e o nome termina nessa extensão")
            return False

    return True


CONSOLIDATION_KEYS = {"key", "whenKeyRepeats", "withinSource", "columns"}
CONSOLIDATION_MODES = {"combine", "refuse"}
CONSOLIDATION_RULES = {"sum", "equal", "first"}
WITHIN_SOURCE_KEYS = {"prefer"}
PREFER_KEYS = {"field", "order", "empty"}
PREFER_ORDERS = ("ascending", "descending")
PREFER_EMPTY = ("first", "last")


COMPARE_KEYS = {"documents", "period", "whenNone"}
COMPARE_PERIODS = ("same", "any")
COMPARE_WHEN_NONE = ("refuse", "empty")
CHANGE_KEYS = {"added", "changed", "removed", "removedWhen"}
REMOVED_WHEN_KEYS = {"field", "equals"}


def mark_fields(contract: dict) -> set[tuple[str, str]]:
    """Os campos de MARCA de cada conjunto: (conjunto, campo).

    Um campo com `change` não vem de origem nenhuma: o motor escreve o valor da
    comparação com a entrega aceita. Nenhum binding o mapeia e nenhuma linha à mão o escreve.
    """
    return {
        (ds["name"], f["name"])
        for ds in datasets_of(contract)
        for f in fields_of(ds)
        if "change" in f
    }


def _mark_of(ds: dict) -> dict | None:
    return next((f for f in fields_of(ds) if "change" in f), None)


def _change_of(mark: dict) -> dict:
    return mark["change"] if isinstance(mark.get("change"), dict) else {}


def _removal_mode(mark: dict) -> str:
    """Como o conjunto exclui: `absence`, `explicit` (removedWhen) ou `never` (sem removed)."""
    change = _change_of(mark)
    if not change.get("removed"):
        return "never"
    return "explicit" if change.get("removedWhen") is not None else "absence"


def _check_change_shape(where: str, mark: dict) -> None:
    """A forma de `change` e do campo que o carrega: o readChange do motor, na mesma ordem."""
    at = f"{where}.change"
    change = mapping_at(at, mark.get("change"), "change é um mapeamento de added, changed, removed e removedWhen")
    if change is None:
        return

    for key in sorted(set(change) - CHANGE_KEYS, key=str):
        fail(f"{at} declara {key!r}, que o motor não conhece; change aceita {sorted(CHANGE_KEYS)}")

    values = [required_text(f"{at}.{key}", change.get(key), why) for key, why in (
        ("added", "added é o texto da marca de uma linha que a entrega aceita não tem"),
        ("changed", "changed é o texto da marca de uma linha que difere da entrega aceita"))]
    if "removed" in change:
        values.append(required_text(f"{at}.removed", change.get("removed"),
                                    "removed é o texto da marca de uma linha excluída"))

    if "removedWhen" in change:
        _check_removed_when(f"{at}.removedWhen", change)

    ftype = mark.get("type")
    if ftype != "string":
        fail(f"{at} está num campo do tipo {ftype!r}; a marca é escrita como texto")
    elif mark.get("required") is True:
        fail(f"{at} está num campo required; uma linha que a comparação deixa sem marca não tem o que escrever")
    elif mark.get("prefixOf") is not None or mark.get("generate") is not None:
        fail(f"{at} está num campo que o contrato deriva (prefixOf) ou que o motor gera (generate); "
             "uma posição, uma resposta")
    else:
        domain = mark.get("domain")
        listed = {str(v) for v in domain} if isinstance(domain, list) else set()
        for value in values:
            if value is not None and value not in listed:
                fail(f"{at} escreve {value!r}, que o `domain` do campo não lista")


def _check_removed_when(at: str, change: dict) -> None:
    block = mapping_at(at, change.get("removedWhen"), "removedWhen é um mapeamento de field e equals")
    if block is None:
        return
    if not change.get("removed"):
        fail(f"{at} está declarado sem `removed`; a condição de excluir precisa da marca com que exclui")
        return
    for key in sorted(set(block) - REMOVED_WHEN_KEYS, key=str):
        fail(f"{at} declara {key!r}, que o motor não conhece; removedWhen aceita {sorted(REMOVED_WHEN_KEYS)}")
    required_text(f"{at}.field", block.get("field"), "field nomeia o campo do conjunto que diz que a linha foi excluída")
    required_text(f"{at}.equals", block.get("equals"), "equals é o texto com que esse campo é escrito numa linha excluída")


def _read_compare(rel: str, contract: dict) -> dict | None:
    """O bloco `compare`: as três chaves são obrigatórias, porque `whenNone` ausente decidiria em silêncio."""
    if "compare" not in contract:
        return None

    at = f"{rel}: compare"
    block = mapping_at(at, contract["compare"], "compare é um mapeamento de documents, period e whenNone")
    if block is None:
        return None

    for key in sorted(set(block) - COMPARE_KEYS, key=str):
        fail(f"{at} declara {key!r}, que o motor não conhece; compare aceita {sorted(COMPARE_KEYS)}")

    documents = block.get("documents")
    if not isinstance(documents, list) or not documents:
        fail(f"{at}.documents é {documents!r}; é a lista, não vazia, dos documentos cujas entregas podem ser a base")
    else:
        for index, document in enumerate(documents):
            if not isinstance(document, str) or not document:
                fail(f"{at}.documents lista {document!r}; cada item é o id de um documento")
            elif document in documents[:index]:
                fail(f"{at}.documents nomeia {document!r} duas vezes")

    for key, options in (("period", COMPARE_PERIODS), ("whenNone", COMPARE_WHEN_NONE)):
        if block.get(key) not in options:
            fail(f"{at}.{key} é {block.get(key)!r}; é um de {list(options)}")

    return block


def _is_carried(by_name: dict, ds: dict) -> bool:
    """Sem marca e pendurado, em qualquer fundura, de um conjunto marcado: as linhas viajam com a marcada."""
    if _mark_of(ds) is not None:
        return False
    seen = {ds["name"]}
    parent = child_parent(ds)
    while parent in by_name and parent not in seen:
        seen.add(parent)
        if _mark_of(by_name[parent]) is not None:
            return True
        parent = child_parent(by_name[parent])
    return False


def _has_grain(ds: dict) -> bool:
    return isinstance(ds.get("grain"), list) and bool(ds["grain"]) and "rowSet" not in ds


def check_compare(doc_dir: Path, contract: dict) -> None:
    """`compare`, `newestBy` e `change`: as regras de carga do motor (resolveCompare), na mesma ordem.

    Um contrato que passa aqui e o motor recusa na primeira geração é o defeito que este
    validador existe para impedir; por isso cada recusa daqui é uma recusa de
    pkg/reporter/contract/compare-load.go.
    """
    rel = doc_dir.relative_to(ROOT)
    datasets = datasets_of(contract)
    by_name = {d["name"]: d for d in datasets}

    for ds in datasets:
        for f in fields_of(ds):
            if "change" in f:
                _check_change_shape(f"{rel}: {ds['name']}.{f['name']}", f)

    compare = _read_compare(rel, contract)
    marked = [(ds, mark) for ds in datasets if (mark := _mark_of(ds)) is not None]

    if marked and compare is None:
        ds, mark = marked[0]
        fail(f"{rel}: {ds['name']}.{mark['name']}.change está declarado e o contrato não tem bloco `compare` "
             "para dar base a ele")
    elif compare is not None and not marked:
        fail(f"{rel}: compare está declarado e nenhum conjunto tem um campo com `change` para levar a marca")

    if compare is not None:
        _check_compare_filing(rel, contract, compare)

    for ds, mark in marked:
        _check_mark_placement(rel, ds, mark)
    for ds, mark in marked:
        _check_marked_hierarchy(rel, by_name, ds, mark)
    for ds in datasets:
        if _is_carried(by_name, ds) and not _has_grain(ds):
            fail(f"{rel}: {ds['name']} pende de um conjunto marcado e não declara chaves de grain; "
                 "as linhas dele casam pelo grain")
    for ds in datasets:
        _check_newest_by(rel, by_name, ds)
    _check_contains_on_compared(rel, contract, by_name)


def _check_compare_filing(rel: str, contract: dict, compare: dict) -> None:
    filing = contract.get("filing")
    if not isinstance(filing, dict) or filing.get("splitBy") is not None:
        fail(f"{rel}: compare precisa de um bloco `filing` que não seja dividido (splitBy): "
             "a base é uma entrega de uma entrega")
    metadata = contract.get("metadata") if isinstance(contract.get("metadata"), dict) else {}
    documents = compare.get("documents")
    if compare.get("period") == "any" and isinstance(documents, list):
        for document in documents:
            if document != metadata.get("id"):
                fail(f"{rel}: compare.documents lista {document!r} com `period: any`; entre períodos só o "
                     f"próprio documento do contrato ({metadata.get('id')!r}) é coberto")


def _check_mark_placement(rel: str, ds: dict, mark: dict) -> None:
    at = f"{rel}: {ds['name']}.{mark['name']}.change"
    marks = [f for f in fields_of(ds) if "change" in f]
    grain = ds.get("grain")
    if grain == "singleton" or "rowSet" in ds or not _has_grain(ds):
        fail(f"{at} está num conjunto de uma linha, fechado (rowSet) ou sem chaves de grain; as linhas casam pelo grain")
    elif mark["name"] in grain:
        fail(f"{at} está num campo do grain; o motor escreve a marca, então ela não identifica a linha")
    elif len(marks) > 1:
        fail(f"{rel}: {ds['name']} tem dois campos com `change`; um conjunto tem uma marca")
    elif any(f.get("prefixOf") == mark["name"] for f in fields_of(ds)):
        fail(f"{at} é a origem de um campo derivado (prefixOf), que leria a marca escrita depois da linha")

    when = _change_of(mark).get("removedWhen")
    if isinstance(when, dict) and isinstance(when.get("field"), str):
        named = next((f for f in fields_of(ds) if f["name"] == when["field"]), None)
        if named is None or named is mark or any(
                named.get(key) is not None for key in ("prefixOf", "generate", "change")):
            fail(f"{at}.removedWhen.field é {when['field']!r}; é outro campo de '{ds['name']}' que uma origem preenche")


def _check_marked_hierarchy(rel: str, by_name: dict, ds: dict, mark: dict) -> None:
    parent = by_name.get(child_parent(ds) or "")
    if parent is None:
        return
    parent_mark = _mark_of(parent)
    if parent_mark is None and parent.get("grain") != "singleton":
        fail(f"{rel}: {ds['name']} é marcado e pende de {parent['name']!r}, que não é de uma linha nem marcado; "
             "as linhas que ele exclui não teriam pai no arquivo")
    elif parent_mark is not None and _removal_mode(mark) == "absence" and _removal_mode(parent_mark) != "absence":
        fail(f"{rel}: {ds['name']} exclui uma linha pela ausência sob {parent['name']!r}, que não exclui assim; "
             "a linha de um pai que fica não tem base de onde sair")


def _check_newest_by(rel: str, by_name: dict, ds: dict) -> None:
    if "newestBy" not in ds:
        return
    at = f"{rel}: {ds['name']}.newestBy"
    newest = optional_at(f"{rel}: {ds['name']}", ds, "newestBy")
    if not isinstance(newest, str) or not newest:
        if newest is not None:
            fail(f"{at} é {newest!r}; é o nome do campo date ou month que ordena as linhas do conjunto")
        return
    field = next((f for f in fields_of(ds) if f["name"] == newest), None)
    if _mark_of(ds) is None and not _is_carried(by_name, ds):
        fail(f"{at} está num conjunto que a comparação nem marca nem carrega")
    elif field is None:
        fail(f"{at} nomeia {newest!r}, que o conjunto não declara")
    elif any(field.get(key) is not None for key in ("prefixOf", "generate", "change")) or newest in (
            ds.get("grain") if isinstance(ds.get("grain"), list) else []):
        fail(f"{at} nomeia {newest!r}, que o motor preenche ou o grain guarda; a ordem é um campo que a origem dá")
    elif field.get("type") not in ("date", "month"):
        fail(f"{at} nomeia {newest!r}, do tipo {field.get('type')!r}; a ordem é uma data ou um mês")


def _check_contains_on_compared(rel: str, contract: dict, by_name: dict) -> None:
    """Uma regra `contains` sobre conjunto comparado recusaria o arquivo em que nada mudou."""
    for rule in rules_of(contract):
        if not isinstance(rule, dict) or not isinstance(rule.get("appliesTo"), str):
            continue
        check = rule.get("check")
        target = by_name.get(rule["appliesTo"])
        if isinstance(check, dict) and "contains" in check and target is not None and (
                _mark_of(target) is not None or _is_carried(by_name, target)):
            fail(f"{rel}: a regra {rule.get('id')!r} tem uma checagem `contains` sobre {target['name']!r}, que a "
                 "comparação preenche com o que mudou; um arquivo em que nada mudou seria recusado")


def check_compare_scope(contracts: dict[str, dict]) -> None:
    """Os documentos de `compare.documents` existem e declaram o mesmo período de entrega.

    O `same` do motor casa pelo `filingPeriod` gravado ("nome=valor"): com outro nome o
    documento não acha a base, e com `whenNone: empty` o arquivo sairia inteiro sem aviso.
    """
    for doc_id, contract in contracts.items():
        compare = contract.get("compare")
        documents = compare.get("documents") if isinstance(compare, dict) else None
        if not isinstance(documents, list):
            continue
        own = _filing_period(contract)
        for other in documents:
            if not isinstance(other, str) or other == doc_id:
                continue
            if other not in contracts:
                fail(f"{doc_id}: compare.documents lista {other!r}, que não é documento do catálogo")
            elif (theirs := _filing_period(contracts[other])) != own:
                fail(f"{doc_id}: compare.documents lista {other!r}, que declara o período {sorted(theirs)} e "
                     f"este documento declara {sorted(own)}; os documentos do alcance declaram os mesmos "
                     "parâmetros de período, com os mesmos nomes, ou o `same` não acha a entrega base")


def _filing_period(contract: dict) -> set[str]:
    filing = contract.get("filing") if isinstance(contract.get("filing"), dict) else {}
    params = {p["name"]: p for p in parameters_of(contract) if isinstance(p, dict) and isinstance(p.get("name"), str)}
    return set(_period_parameters(filing, params)[1])


def check_consolidation(doc_dir: Path, contract: dict) -> None:
    """A consolidação de um conjunto é decidida e executável como escrita — a mesma regra que o motor confere.

    Os dados de uma mesma instituição podem estar em mais de uma base (vários
    ledgers, um core em migração, um ERP): um conjunto de várias linhas pode ser
    lido de cada uma, e as linhas se unificam pela chave que o curador nomeia, cada
    coluna pela sua regra. Por isso todo conjunto de várias linhas que não pende de
    outro DECLARA a sua consolidação — a regra é do documento, e só quem cura sabe
    qual é; um conjunto sem ela não poderia ser lido de outra base por esquecimento.

    O carregador do Reporter (pkg/reporter/contract, readConsolidation) recusa o que
    não executaria; este validador recusa o mesmo, para que nenhum contrato passe
    aqui e seja recusado na primeira geração.
    """
    for ds in datasets_of(contract):
        if "consolidation" not in ds:
            if ds.get("grain") != "singleton" and "childOf" not in ds:
                fail(f"{doc_dir.relative_to(ROOT)}: {ds.get('name', '<sem nome>')} é um conjunto de várias linhas "
                     f"sem consolidation; declare por qual chave as linhas de mais de uma base se unificam e o "
                     f"que acontece com cada campo (CONTRIBUTING.md, Consolidação)")
            continue

        name = ds.get("name", "<sem nome>")
        where = f"{doc_dir.relative_to(ROOT)}: {name}.consolidation"
        block = mapping_at(where, ds.get("consolidation"),
                           "consolidation é um mapeamento de key, whenKeyRepeats e columns")
        if block is None:
            continue

        for key in sorted(set(block) - CONSOLIDATION_KEYS):
            fail(f"{where} declara {key!r}, que o motor não conhece; consolidation aceita {sorted(CONSOLIDATION_KEYS)}")

        if ds.get("grain") == "singleton":
            fail(f"{where} está num conjunto de uma linha só, que não tem o que consolidar")
            continue
        if "childOf" in ds:
            fail(f"{where} está num conjunto aninhado; consolidar um conjunto que pende de outro não é executado")
            continue

        fields = {f.get("name"): f for f in fields_of(ds) if isinstance(f, dict)}
        key = block.get("key")
        if not isinstance(key, list) or not key:
            fail(f"{where}.key não nomeia campo; as linhas se unificam pelos campos que o curador nomeia aqui")
            key = []
        elif len(set(map(str, key))) != len(key):
            fail(f"{where}.key nomeia um campo duas vezes")
        for item in key:
            if not isinstance(item, str):
                fail(f"{where}.key tem {item!r}; cada item é o nome de um campo")
            elif item not in fields:
                fail(f"{where}.key nomeia {item!r}, que o conjunto não declara")
        key = [item for item in key if isinstance(item, str)]

        rowset = ds.get("rowSet")
        identity = [rowset.get("key")] if isinstance(rowset, dict) else (
            ds.get("grain") if isinstance(ds.get("grain"), list) else [])
        if identity and key and sorted(map(str, key)) != sorted(map(str, identity)):
            fail(f"{where}.key é {key}, e uma linha deste conjunto é identificada por {identity}; "
                 f"unificadas por outra chave, sairiam duas linhas da mesma identidade")

        mode = block.get("whenKeyRepeats", "combine")
        if not isinstance(mode, str) or mode not in CONSOLIDATION_MODES:
            fail(f"{where}.whenKeyRepeats é {mode!r}; é 'combine' ou 'refuse'")
        elif mode == "refuse" and (isinstance(rowset, dict) or "hierarchy" in ds):
            fail(f"{where}.whenKeyRepeats é 'refuse' num conjunto em que toda fonte escreve as mesmas "
                 f"linhas (as do catálogo, ou as contas-mãe dos níveis): uma chave seria sempre achada duas vezes")

        columns = block.get("columns")
        if columns is None:
            columns = {}
        elif not isinstance(columns, dict):
            fail(f"{where}.columns é um mapeamento de cada campo para sum, equal ou first")
            columns = {}

        for column, rule in columns.items():
            field = fields.get(column)
            if not isinstance(rule, str):
                fail(f"{where}.columns.{column} é {rule!r}; a regra de uma coluna é sum, equal ou first")
            elif field is None:
                fail(f"{where}.columns.{column} nomeia um campo que o conjunto não declara")
            elif column in key:
                fail(f"{where}.columns.{column} é chave; a chave unifica as linhas, não é valor a combinar")
            elif field.get("prefixOf"):
                fail(f"{where}.columns.{column} é derivado e é recalculado depois de unificar; nunca é combinado")
            elif rule not in CONSOLIDATION_RULES:
                fail(f"{where}.columns.{column} é {rule!r}; a regra de uma coluna é sum, equal ou first")
            elif rule == "sum" and field.get("type") not in ("decimal", "integer"):
                fail(f"{where}.columns.{column} é 'sum', e só número se soma; este campo é {field.get('type')}")

        for column, field in fields.items():
            if column in key or field.get("prefixOf") or column in columns:
                continue
            fail(f"{where}.columns não diz nada de {column!r}; todo campo que não é chave diz o que "
                 f"acontece com os seus valores: sum, equal ou first")

        if "withinSource" in block:
            _check_within_source(where, ds, fields, key, block["withinSource"])


def _check_within_source(where: str, ds: dict, fields: dict, key: list, within) -> None:
    """`withinSource.prefer`: qual linha vale quando UMA fonte repete a chave — a mesma recusa do motor.

    Uma fonte pode guardar de propósito mais de uma linha para a mesma chave (um registro
    apagado ao lado do que o substituiu). O curador diz qual vale: o campo do conjunto
    que ordena as linhas, a ordem, e onde vai a linha sem valor nele (um ORDER BY com o
    NULLS). A primeira vale e as outras se dobram nela pelas regras das colunas; duas
    linhas que a ordem não distingue o motor recusa na geração. O motor não sabe o que o
    campo significa.
    """
    at = f"{where}.withinSource"
    block = mapping_at(at, within, "withinSource é um mapeamento de prefer: a linha que vale quando uma fonte repete a chave")
    if block is None:
        return

    for name in sorted(set(block) - WITHIN_SOURCE_KEYS):
        fail(f"{at} declara {name!r}, que o motor não conhece; withinSource aceita {sorted(WITHIN_SOURCE_KEYS)}")

    # Toda fonte de um conjunto fechado ou de níveis escreve cada linha uma vez: nenhuma repete a chave.
    if isinstance(ds.get("rowSet"), dict) or "hierarchy" in ds:
        fail(f"{at} está num conjunto em que toda fonte escreve cada linha uma vez (as do catálogo, ou as "
             f"que os níveis derivam), então nenhuma fonte repete a chave")
        return

    if "prefer" not in block:
        fail(f"{at}.prefer não está declarado, e ele diz qual linha vale: o campo que ordena as linhas, a ordem, "
             f"e onde vai a linha sem valor")
        return

    prefer = mapping_at(f"{at}.prefer", block["prefer"], "prefer é um mapeamento de field, order e empty")
    if prefer is None:
        return

    for name in sorted(set(prefer) - PREFER_KEYS):
        fail(f"{at}.prefer declara {name!r}, que o motor não conhece; prefer aceita {sorted(PREFER_KEYS)}")

    name = prefer.get("field")
    if not isinstance(name, str) or not name:
        fail(f"{at}.prefer.field não nomeia o campo do conjunto que ordena as linhas")
    elif name not in fields:
        fail(f"{at}.prefer.field nomeia {name!r}, que o conjunto não declara")
    elif name in key:
        fail(f"{at}.prefer.field nomeia {name!r}, que é chave; toda linha que ele ordena tem a mesma chave")
    else:
        field = fields[name]
        if field.get("prefixOf") or field.get("generate") is not None or "change" in field:
            fail(f"{at}.prefer.field nomeia {name!r}, que o motor escreve depois de unificar as linhas; "
                 f"a ordem é um campo que a fonte dá")

    for option, choices in (("order", PREFER_ORDERS), ("empty", PREFER_EMPTY)):
        value = prefer.get(option)
        if value is None:
            fail(f"{at}.prefer.{option} não está declarado; diz {' ou '.join(map(repr, choices))}")
        elif not isinstance(value, str) or value not in choices:
            fail(f"{at}.prefer.{option} é {value!r}; diz {' ou '.join(map(repr, choices))}")


def check_parameters(doc_dir: Path, contract: dict) -> None:
    """Os parâmetros de geração são declarações que o motor consegue satisfazer.

    Um parâmetro é respondido pela requisição, então uma declaração impossível — tipo
    desconhecido, default que o próprio domínio recusa, mês que não existe — só é
    descoberta quando alguém tenta gerar o documento, na véspera do prazo.
    """
    seen: set[str] = set()

    for param in parameters_of(contract):
        if mapping_at(f"{doc_dir.relative_to(ROOT)}: um parâmetro", param,
                      "um parâmetro é um mapeamento de name, type e o que mais o declara") is None:
            continue

        name = required_text(f"{doc_dir.relative_to(ROOT)}: o name de um parâmetro", param.get("name"),
                             "um parâmetro é nomeado por texto, que é como a requisição o responde")
        if name is None:
            continue

        where = f"{doc_dir.relative_to(ROOT)}: parâmetro '{name}'"

        if name in seen:
            fail(f"{where} declarado duas vezes")
        seen.add(name)

        ptype = required_text(f"{where} type", param.get("type"),
                              f"o tipo de um parâmetro é uma palavra: {sorted(FIELD_TYPES)}")
        if ptype is not None and ptype not in FIELD_TYPES:
            fail(f"{where} tem type {ptype!r}; o motor aceita {sorted(FIELD_TYPES)}")

        domain = optional_at(where, param, "domain")
        default = optional_at(where, param, "default")

        # `required` é true ou false. Texto ou número aqui seria lido pelo motor com
        # outra regra (`"true"` e `1` viram verdadeiro, `sim` é recusado), e o que
        # depende de ser obrigatório — a referência da substituição — mudaria de
        # sentido sem ninguém ver.
        required = param.get("required")
        if "required" in param and not isinstance(required, bool):
            fail(f"{where} tem required {required!r}; é true ou false")

        _check_multiple(where, param, ptype, default)

        if domain is not None and not isinstance(domain, list):
            fail(f"{where} tem domain {domain!r}; um domínio é a lista fechada de valores aceitos")
            domain = None

        if default is not None and domain and default not in domain:
            fail(f"{where} tem default {default!r} fora do próprio domain {domain!r} — nunca poderia ser satisfeito")

        # `pattern` é o formato escrito de um parâmetro texto — um recibo, um
        # protocolo —, conferido inteiro na requisição. Só texto tem formato: mês,
        # data e número já são julgados pelo tipo. Um default ou um valor do domain
        # que o próprio pattern recusa é declaração impossível.
        pattern = optional_at(where, param, "pattern")
        if pattern is not None:
            _check_pattern(f"{where} pattern", pattern)
            if ptype != "string":
                fail(f"{where} declara pattern e não é do tipo string; só texto tem formato escrito")
            elif isinstance(pattern, str):
                try:
                    re.compile(pattern)
                    bare = True
                except re.error:
                    bare = False  # _check_pattern já reprovou
                whole = None
                if bare:
                    try:
                        whole = re.compile(f"(?:{pattern})")
                    except re.error as exc:
                        # O motor confere o valor inteiro com o pattern AGRUPADO; um
                        # pattern que só compila solto (uma flag global no meio, por
                        # exemplo) não pode ser conferido aqui como lá.
                        fail(f"{where} pattern {pattern!r} não compila agrupado, como o motor o confere: {exc}")
                if whole is not None:
                    # O YAML pode trazer `default: 123`; o motor o lê como o texto "123".
                    if default is not None and not whole.fullmatch(str(default)):
                        fail(f"{where} tem default {default!r} que o próprio pattern {pattern!r} recusa")
                    for value in domain or []:
                        if not whole.fullmatch(str(value)):
                            fail(f"{where} tem domain com {value!r}, que o próprio pattern {pattern!r} recusa")

        closed = optional_at(where, param, "closed")
        if closed is not None and not isinstance(closed, bool):
            fail(f"{where} tem closed {closed!r}; é true ou false")
        elif closed and ptype not in ("month", "date"):
            fail(f"{where} declara closed e não é do tipo month nem date, então não nomeia período que feche")

        # O limite conta meses para trás a partir do último mês fechado (RPT-0140).
        back = optional_at(where, param, "maxMonthsBack")
        if back is not None:
            if ptype != "month" or closed is not True:
                fail(f"{where} declara maxMonthsBack e não é um month closed, então não há último mês fechado de onde contar")
            elif isinstance(back, bool) or not isinstance(back, int) or back < 1:
                fail(f"{where} tem maxMonthsBack {back!r}; é um inteiro positivo, o número de meses antes do último mês fechado")

        # `periods` é a chave sob a qual o motor publica ao template os limites dos
        # períodos (system.periods.<nome>.start/end); um parâmetro com esse nome
        # sombrearia os períodos ou seria sombreado por eles.
        if name == RESERVED_PARAMETER:
            fail(f"{where} usa um nome reservado: o template lê os limites dos períodos do contrato "
                 f"sob system.{RESERVED_PARAMETER}")

        _check_relation_keys(where, param, ptype)

        months = optional_at(where, param, "allowedMonths")
        if months is None:
            continue

        if ptype != "month":
            fail(f"{where} declara allowedMonths e não é do tipo month, então a restrição não se aplica a nada")

        if not isinstance(months, list) or not months:
            fail(f"{where} tem allowedMonths {months!r}; é a lista dos meses aceitos, como ['06', '12']")
            continue

        for month in months:
            if not isinstance(month, str) or month not in MONTHS_OF_YEAR:
                fail(f"{where} tem allowedMonths com {month!r}; um mês é de '01' a '12', com dois dígitos")

    _check_parameter_relations(doc_dir, contract)


# Um parâmetro `multiple` é uma LISTA de valores do `type`, que é o tipo de cada um.
MULTIPLE_TYPES = ("string", "integer")
# Quantos valores uma lista aceita (`maxItems`); ausente, o motor aceita o máximo.
MIN_ITEMS, MAX_ITEMS = 1, 1000
# Os operadores com que um filtro do binding lê uma lista, na grafia do motor
# (pkg/reporter/filterval/operators.go). Não confundir com o `notIn` de `where`.
MULTIPLE_OPERATORS = ("in", "nin")
# O que um parâmetro `multiple` não declara, e por quê. `allowedMonths`, `span`,
# `within` e `notBefore` não estão aqui: o tipo de uma lista é string ou integer, e
# cada uma delas já é recusada fora de month ou date. `closed` está, porque
# `closed: false` passa pela regra de tipo. `businessDay` e `appliesTo` não são lidas
# em mais nenhum ponto deste validador: aqui só a combinação com `multiple` é recusada.
MULTIPLE_EXCLUDES = {
    "closed": "fechar um período é de um month ou de uma date, e uma lista não nomeia período",
    "businessDay": "dia útil é de uma date, e uma lista não é um dia",
    "appliesTo": "uma lista de valores não nomeia o período que fecha",
    "pattern": "o pattern confere UM valor escrito inteiro, e uma lista traz vários",
}


def _check_multiple(where: str, param: dict, ptype, default) -> None:
    """`multiple` e `maxItems` lidos sozinhos: a forma e onde valem.

    `list: true` foi a primeira grafia proposta, e o formato adotou `multiple`
    (`list` já tem outro sentido no binding). O motor não a lê, então a lista pedida viraria um parâmetro de um valor
    só sem ninguém ver: aqui ela é recusada nomeando a chave que a substitui.
    """
    if "list" in param:
        fail(f"{where} declara list, que saiu do formato; uma lista de valores é `multiple: true`")

    multiple = optional_at(where, param, "multiple")
    if multiple is not None and not isinstance(multiple, bool):
        fail(f"{where} tem multiple {multiple!r}; é true ou false")
    elif multiple is True:
        if ptype is not None and ptype not in MULTIPLE_TYPES:
            fail(f"{where} declara multiple e é do tipo {ptype!r}; uma lista é de {' ou '.join(MULTIPLE_TYPES)}, "
                 f"e type é o tipo de cada valor")
        if default is not None:
            fail(f"{where} declara multiple e default; uma lista vem inteira da requisição, sem valor padrão")
        for key, why in MULTIPLE_EXCLUDES.items():
            if key in param:
                fail(f"{where} declara multiple e {key}; {why}")

    if "maxItems" not in param:
        return
    # Antes de qualquer comparação: bool é int em Python, e `maxItems: true` passaria como 1.
    limit = optional_at(where, param, "maxItems")
    if limit is None:
        pass  # optional_at já reprovou a chave escrita e vazia
    elif multiple is not True:
        fail(f"{where} declara maxItems sem multiple: true; o limite é de quantos valores uma lista aceita")
    elif isinstance(limit, bool) or not isinstance(limit, int) or not MIN_ITEMS <= limit <= MAX_ITEMS:
        fail(f"{where} tem maxItems {limit!r}; é quantos valores a lista aceita, um inteiro de "
             f"{MIN_ITEMS} a {MAX_ITEMS} (ausente, {MAX_ITEMS})")


def multiple_parameters(contract: dict) -> set[str]:
    """Os parâmetros que o contrato declara como lista (`multiple: true`)."""
    return {
        p["name"] for p in parameters_of(contract)
        if isinstance(p, dict) and isinstance(p.get("name"), str) and p.get("multiple") is True
    }


# O nome que o motor reserva para os limites dos períodos (pongo.PeriodsContextKey).
RESERVED_PARAMETER = "periods"
# Quantos meses um período (`span`) cobre, como o carregador do motor aceita.
MIN_SPAN, MAX_SPAN = 1, 12


# O que strconv.Atoi aceita: sinal opcional e algarismos ASCII. É como o motor lê o
# `span` (yamldoc.OptionalInt): pelo TEXTO do escalar, com aspas ou sem.
WHOLE_NUMBER = re.compile(r"[+-]?[0-9]+")


def _when_blank_as_written(path: Path, binding: dict) -> None:
    """Troca cada `whenBlank` escalar do binding pelo texto como foi escrito.

    O motor lê o marcador com Mapping.OptionalString: qualquer escalar não nulo vale, pelo TEXTO do nó
    (`true` é "true", `0` é "0", `0000000000` é "0000000000"). yaml.safe_load o lê como booleano ou número,
    e o `str()` desse valor não é o que o motor escreve na linha. Um nulo, uma lista ou um mapa ficam como o
    dicionário os leu: _check_when_blank os trata (nulo é "não escrito"; lista e mapa, recusa).
    """
    try:
        root = yaml.compose(path.read_text(encoding="utf-8"), Loader=yaml.SafeLoader)
    except (OSError, yaml.YAMLError):
        return  # load() já reprovou

    # Um alias (`a: &x [*x]`) compõe um nó que contém a si mesmo, e o mesmo nó lido por dois caminhos vira o mesmo
    # objeto: cada nó se caminha uma vez, pelo id.
    seen: set[int] = set()

    def walk(node: object, value: object) -> None:
        if isinstance(node, (yaml.MappingNode, yaml.SequenceNode)):
            if id(node) in seen:
                return
            seen.add(id(node))
        if isinstance(node, yaml.MappingNode) and isinstance(value, dict):
            last: dict[str, object] = {}
            for key, child in node.value:
                if isinstance(key, yaml.ScalarNode):
                    last[key.value] = child
            for key, child in last.items():
                if key not in value:
                    continue
                if key == "whenBlank" and isinstance(child, yaml.ScalarNode) and child.tag != YAML_NULL:
                    value[key] = child.value
                else:
                    walk(child, value[key])
        elif isinstance(node, yaml.SequenceNode) and isinstance(value, list) and len(node.value) == len(value):
            for child, item in zip(node.value, value):
                walk(child, item)

    walk(root, binding)


def _span_as_written(path: Path, contract: dict) -> None:
    """Troca o `span` de cada parâmetro pelo texto do escalar como escrito.

    yaml.safe_load lê `span: 0x6` como 6, `span: 1_2` como 12 e `span: 010` como 8
    (YAML 1.1); o motor lê o texto e o passa a strconv.Atoi, que recusa os dois
    primeiros e lê o terceiro como 10. `span: "6"` é o texto "6", que o motor aceita.
    Um nulo, uma lista ou um mapa ficam como o dicionário os leu: optional_at e
    _check_relation_keys os recusam.
    """
    try:
        root = yaml.compose(path.read_text(encoding="utf-8"), Loader=yaml.SafeLoader)
    except (OSError, yaml.YAMLError):
        return  # load() já reprovou
    params = _node_child(root, "parameters")
    if not isinstance(params, yaml.SequenceNode) or not isinstance(contract.get("parameters"), list):
        return
    for node, param in zip(params.value, contract["parameters"]):
        span = _node_child(node, "span")
        if isinstance(param, dict) and isinstance(span, yaml.ScalarNode) and span.tag != YAML_NULL:
            param["span"] = span.value


def _span_number(span: object) -> int | None:
    """O número que o motor lê de um `span`, ou None quando ele o recusaria."""
    if isinstance(span, bool):
        return None
    if isinstance(span, int):
        return span
    if isinstance(span, str) and WHOLE_NUMBER.fullmatch(span):
        return int(span)
    return None


def declared_span(param: object) -> int | None:
    """O `span` que um parâmetro declara, só quando é um número que o motor aceita."""
    if not isinstance(param, dict):
        return None
    span = _span_number(param.get("span"))
    if span is not None and MIN_SPAN <= span <= MAX_SPAN:
        return span
    return None


def span_parameters(contract: dict) -> dict[str, int]:
    """Os parâmetros que declaram um `span` que o motor aceita, com quantos meses cobrem."""
    return {
        p["name"]: span for p in parameters_of(contract)
        if isinstance(p, dict) and isinstance(p.get("name"), str)
        and (span := declared_span(p)) is not None
    }


def _check_relation_keys(where: str, param: dict, ptype) -> None:
    """`span`, `within` e `notBefore` lidos sozinhos: a forma e o tipo onde valem.

    O motor recusa os mesmos casos ao carregar o contrato (readRelationKeys e
    validateRelationDeclaration). Um `span: 0` ou um `within: ""` escritos são
    recusados em vez de lidos como ausentes: zero e vazio são como o motor guarda
    a relação não declarada, e o curador que os escreveu quis dizer outra coisa.
    """
    if "span" in param:
        written = optional_at(where, param, "span")
        span = _span_number(written)
        if written is None:
            pass  # optional_at já reprovou a chave escrita e vazia
        elif span is None:
            fail(f"{where} tem span {written!r}; é quantos meses o período cobre, um número inteiro de "
                 f"{MIN_SPAN} a {MAX_SPAN} (algarismos, como o motor lê)")
        elif ptype != "month":
            fail(f"{where} declara span e é do tipo {ptype!r}; só um month nomeia um período de meses")
        elif not MIN_SPAN <= span <= MAX_SPAN:
            fail(f"{where} tem span {span}; um período cobre de {MIN_SPAN} a {MAX_SPAN} meses")

    for key, means in (("within", "nomeia o parâmetro month com span em cujo período a data cai"),
                       ("notBefore", "nomeia o parâmetro date antes do qual esta data não pode vir")):
        if key not in param:
            continue
        named = optional_at(where, param, key)
        if named is None:
            continue
        if not isinstance(named, str) or not named.strip():
            fail(f"{where} tem {key} {named!r} vazio ou que não é um nome; {key} {means}, ou tire a chave")
        elif ptype != "date":
            fail(f"{where} declara {key} e é do tipo {ptype!r}; só uma date se relaciona com um "
                 f"período ou com outro dia")


def _check_parameter_relations(doc_dir: Path, contract: dict) -> None:
    """O que `within` e `notBefore` nomeiam existe, tem o tipo certo e não fecha ciclo.

    Resolvido depois de todo parâmetro lido, como o motor (resolveParameterRelations):
    a relação nomeia OUTRO parâmetro. Uma cadeia de `notBefore` que volta ao começo
    só se satisfaz com o mesmo dia em todos, o que nenhum curador quis declarar.
    """
    params = {p["name"]: p for p in parameters_of(contract)
              if isinstance(p, dict) and isinstance(p.get("name"), str) and p["name"]}

    for name, param in params.items():
        where = f"{doc_dir.relative_to(ROOT)}: parâmetro '{name}'"
        if param.get("type") != "date":
            continue  # _check_relation_keys já recusou a relação fora de uma date

        within = param.get("within")
        if isinstance(within, str) and within.strip():
            period = params.get(within)
            if within == name:
                fail(f"{where} tem within que nomeia o próprio parâmetro; within nomeia um month com span")
            elif period is None:
                fail(f"{where} tem within '{within}', que não é parâmetro deste contrato")
            elif period.get("type") != "month":
                fail(f"{where} tem within '{within}', do tipo {period.get('type')!r}; uma data cai "
                     f"dentro de um month que declara span")
            elif "span" not in period:
                fail(f"{where} tem within '{within}', um month que não declara span; declare quantos "
                     f"meses o período dele cobre")

        floor = param.get("notBefore")
        if isinstance(floor, str) and floor.strip():
            other = params.get(floor)
            if floor == name:
                fail(f"{where} tem notBefore que nomeia o próprio parâmetro; não relaciona o dia a nada")
            elif other is None:
                fail(f"{where} tem notBefore '{floor}', que não é parâmetro deste contrato")
            elif other.get("type") != "date":
                fail(f"{where} tem notBefore '{floor}', do tipo {other.get('type')!r}; um dia se "
                     f"compara com outra date")

    # Cada parâmetro nomeia no máximo um outro, então a cadeia a partir de um deles é
    # um caminho, e é ciclo exatamente quando volta ao começo. Um ciclo mais adiante
    # é encontrado a partir de um de seus membros.
    for start in params:
        chain, cursor = [start], params[start].get("notBefore")
        while isinstance(cursor, str) and cursor in params and len(chain) <= len(params):
            chain.append(cursor)
            if cursor == start:
                if len(chain) > 2:  # o auto-notBefore já foi recusado acima
                    fail(f"{doc_dir.relative_to(ROOT)}: parâmetro '{start}' tem notBefore em ciclo "
                         f"({' -> '.join(chain)}); cada dia teria de vir depois do seguinte, o que só "
                         f"o mesmo dia em todos responde")
                break
            cursor = params[cursor].get("notBefore")


# ---------------------------------------------------------------------------
# O que vem das outras entregas: o parâmetro derivado (`fromFilings`) e os avisos
# (`warnWhen`). Os dois leem o MESMO alcance (documento, período, resultado), com o
# mesmo conferidor, como o motor (readFilingReach e Contract.resolveFilingReach).
# ---------------------------------------------------------------------------

FILING_REACH_KEYS = ("document", "within", "covering", "result", "fallback")
FROM_FILINGS_KEYS = FILING_REACH_KEYS + ("yields",)
FILING_YIELD_KEYS = ("exists", "none", "field", "map")
FILING_RESULTS = ("accepted", "approved")
FILING_RELATIONS = ("within", "covering")
WARNING_KEYS = ("id", "message", "noFiling", "filing", "hasRows")
WARNING_CONDITIONS = ("noFiling", "filing", "hasRows")
ROWS_REACH_KEYS = ("set", "show")
WARNING_ID = re.compile(r"[a-z0-9-]{1,64}")
MAX_WARNING_MESSAGE = 300
# O que strconv.ParseBool lê como booleano.
GO_BOOLEANS = {"1", "t", "T", "TRUE", "true", "True", "0", "f", "F", "FALSE", "false", "False"}
MONTH_TEXT = re.compile(r"[0-9]{4}-(0[1-9]|1[0-2])")


def _scalar_text(value: object) -> str | None:
    """O texto de um valor escalar como o leitor do motor o vê, ou None para lista, mapa ou nulo.

    O motor lê o valor escrito no YAML; um `true` sai "true", e não o "True" do Python.
    """
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (str, int, float)):
        return str(value)
    return None


def _written(block: dict, key: str) -> bool:
    """A chave está escrita com valor: nulo é ausente para o motor (Mapping.Child)."""
    return block.get(key) is not None


def _reach_text(where: str, block: dict, key: str, requirement: str) -> str:
    """Um texto opcional do alcance: "" quando ausente; lista ou mapa é recusa (Mapping.OptionalString)."""
    if not _written(block, key):
        return ""
    text = _scalar_text(block[key])
    if text is None:
        fail(f"{where}.{key} é {block[key]!r}; {requirement}")
        return ""
    return text


def _unknown_keys(where: str, block: dict, known: tuple[str, ...]) -> None:
    """Uma chave fora da gramática é recusada (refuseUnknownKeys)."""
    unknown = sorted(str(k) for k in block if k not in known)
    if unknown:
        fail(f"{where} declara {unknown}, que o motor não conhece; aceita {list(known)}")


def _parameter_value_requirement(param: dict, value: str) -> str | None:
    """Por que o parâmetro recusa um valor, ou None (espelha Parameter.yieldRequirement).

    O domain, o tipo, os meses aceitos e o pattern, nesta ordem, como na requisição.
    """
    domain = param.get("domain")
    if isinstance(domain, list) and domain:
        accepted = [_scalar_text(d) for d in domain]
        if value not in accepted:
            return f"está fora do domain {accepted}"

    ptype = param.get("type")
    if ptype == "integer" and not re.fullmatch(r"[+-]?[0-9]+", value):
        return "não é um número inteiro, e o parâmetro é integer"
    if ptype == "decimal" and not DECIMAL_TEXT.fullmatch(value):
        return "não é um número com ponto decimal, e o parâmetro é decimal"
    if ptype == "boolean" and value not in GO_BOOLEANS:
        return "não é true nem false, e o parâmetro é boolean"
    if ptype == "date":
        try:
            datetime.date.fromisoformat(value)
            ok = re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value) is not None
        except ValueError:
            ok = False
        if not ok:
            return "não é uma data AAAA-MM-DD que existe, e o parâmetro é date"
    if ptype == "month" and not MONTH_TEXT.fullmatch(value):
        return "não é um mês AAAA-MM, e o parâmetro é month"

    months = param.get("allowedMonths")
    if isinstance(months, list) and months and (len(value) < 7 or value[5:7] not in months):
        return f"não é um mês dos allowedMonths {months}"

    pattern = param.get("pattern")
    if isinstance(pattern, str):
        try:
            whole = re.compile(f"(?:{pattern})")
        except re.error:
            whole = None  # check_parameters já reprovou o pattern
        if whole is not None and not whole.fullmatch(value):
            return f"o pattern {pattern!r} do parâmetro o recusa"

    return None


def _check_filing_reach(where: str, block: dict, params: dict[str, dict]) -> dict:
    """O alcance de entregas que um parâmetro derivado e um aviso leem.

    Espelha readFilingReach (o documento, within ou covering, o resultado, o
    fallback) e Contract.resolveFilingReach (o período é um parâmetro month ou date
    deste contrato, respondido pela requisição e não derivado). Devolve o que leu,
    para a conferência entre documentos (_check_named_documents).
    """
    document = _reach_text(where, block, "document", "é o id do documento cujas entregas contam")
    if not document.strip():
        fail(f"{where}.document está em branco; é o id do documento cujas entregas contam, do mesmo declarante")

    within = _reach_text(where, block, "within", "within nomeia o parâmetro em cujo período as entregas cabem")
    covering = _reach_text(where, block, "covering", "covering nomeia o parâmetro cujo período as entregas contêm")
    if within and covering:
        fail(f"{where} declara within e covering; as entregas alcançadas cabem no período de um parâmetro "
             "ou o contêm, não as duas coisas")

    result = _reach_text(where, block, "result", "result é accepted ou approved")
    if result not in FILING_RESULTS:
        fail(f"{where}.result é {result!r}; é accepted (as entregas que o regulador aceitou) ou approved "
             "(as Finais nem excluídas nem recusadas)")

    fallback = _reach_text(where, block, "fallback", "fallback é approved")
    if fallback and fallback != "approved":
        fail(f"{where}.fallback é {fallback!r}; o único fallback é approved: as entregas aprovadas contam "
             "quando nenhuma alcançada tem resultado do regulador")
    elif fallback and result == "approved":
        fail(f"{where}.fallback é declarado com result approved, que já conta as aprovadas; "
             "o fallback é para result accepted")

    relation, name = ("within", within) if within else ("covering", covering) if covering else (None, "")
    if relation is not None and not (within and covering):
        reached = params.get(name)
        if reached is None:
            fail(f"{where}.{relation} nomeia '{name}', que não é parâmetro deste contrato")
        elif reached.get("type") not in ("month", "date"):
            fail(f"{where}.{relation} nomeia '{name}', do tipo {reached.get('type')!r}; o alcance é o período "
                 "de um parâmetro month ou date")
        elif reached.get("fromFilings") is not None:
            fail(f"{where}.{relation} nomeia '{name}', que também é derivado das entregas; o alcance é o período "
                 "que a requisição responde, e um derivado não é conhecido quando a derivação o lê")

    return {"where": where, "document": document}


def _check_filing_yield(where: str, block: dict) -> tuple[list[tuple[str, str | None, str]], str]:
    """`yields`: exists e none, ou field com map opcional (espelha readFilingYield).

    Devolve os valores que a derivação pode dar — (caminho, chave do map ou None,
    valor) — e o `field` lido, para a conferência entre documentos.
    """
    where = f"{where}.yields"
    yields = block.get("yields")
    if yields is not None and not isinstance(yields, dict):
        fail(f"{where} é {yields!r}; yields é um mapeamento: exists e none, ou field e map")
        return [], ""
    yields = yields or {}
    _unknown_keys(where, yields, FILING_YIELD_KEYS)

    values: list[tuple[str, str | None, str]] = []
    for key in ("exists", "none"):
        if not _written(yields, key):
            continue
        text = _scalar_text(yields[key])
        if text is None:
            fail(f"{where}.{key} é {yields[key]!r}; {key} é o valor que o parâmetro toma")
            continue
        values.append((f"{where}.{key}", None, text))

    field = _reach_text(where, yields, "field", "field nomeia um campo da entrega mais nova, como <conjunto>.<campo>")
    if field:
        set_name, dot, field_name = field.partition(".")
        if not dot or not set_name or not field_name or "." in field_name:
            fail(f"{where}.field é {field!r}, que não é <conjunto>.<campo>; nomeia um campo de um conjunto de uma "
                 "linha do documento alcançado, pelo conjunto e pelo campo, unidos por um ponto")
            field = ""

    if _written(yields, "map"):
        pairs = yields["map"]
        if not isinstance(pairs, dict):
            fail(f"{where}.map é {pairs!r}; map é um mapeamento dos valores do campo para os valores do parâmetro")
        elif not pairs:
            fail(f"{where}.map não pareia valor nenhum; map lista os valores do campo e o valor do parâmetro "
                 "para cada um")
        else:
            for key, value in pairs.items():
                text = _scalar_text(value)
                if text is None:
                    fail(f"{where}.map.{key} é {value!r}; um valor de map é o valor que o parâmetro toma")
                    continue
                values.append((f"{where}.map", _scalar_text(key) or str(key), text))

    by_existence = _written(yields, "exists") or _written(yields, "none")
    by_field = _written(yields, "field")
    mapped = _written(yields, "map")
    if by_existence and by_field:
        fail(f"{where} declara exists/none e field; um parâmetro derivado responde por haver entrega que conte, "
             "ou por um campo da mais nova, não pelos dois")
    elif not by_existence and not by_field and mapped:
        fail(f"{where} declara map sem field; map traduz o valor do campo que a entrega mais nova leva")
    elif by_existence and mapped:
        fail(f"{where} declara map ao lado de exists/none; map traduz o valor de um campo, e exists e none "
             "já são os valores")
    elif not by_existence and not by_field:
        fail(f"{where} não declara exists/none nem field; um parâmetro derivado responde por haver entrega que "
             "conte (exists, none) ou por um campo da mais nova (field, com map opcional)")

    return values, field


def _check_from_filings(doc_dir: Path, contract: dict) -> list[dict]:
    """Um parâmetro derivado das entregas é um que o motor deriva (espelha readFromFilings,
    refuseFromFilingsDeclaration e Contract.resolveFromFilings).

    Sem esta conferência, um `fromFilings` passava sem ser lido, o que é pior que
    recusá-lo: o motor do Reporter o recusa na carga, e o catálogo publicaria um
    contrato que nenhum Reporter abre.
    """
    params = {p["name"]: p for p in parameters_of(contract)
              if isinstance(p, dict) and isinstance(p.get("name"), str) and p["name"]}
    filing = contract.get("filing") if isinstance(contract.get("filing"), dict) else None
    period = _period_parameters(filing or {}, params)[1]
    remittance = filing.get("remittance") if filing is not None else None
    remittance = remittance if isinstance(remittance, dict) else {}
    reaches: list[dict] = []

    for name, param in params.items():
        if not _written(param, "fromFilings"):
            continue

        where = f"{doc_dir.relative_to(ROOT)}: parâmetro '{name}' fromFilings"
        block = param["fromFilings"]
        if not isinstance(block, dict):
            fail(f"{where} é {block!r}; fromFilings é um mapeamento de document, alcance, result e yields: "
                 "de onde o parâmetro é derivado")
            continue

        _unknown_keys(where, block, FROM_FILINGS_KEYS)
        reach = _check_filing_reach(where, block, params)
        values, field = _check_filing_yield(where, block)
        reach["field"] = field
        reaches.append(reach)

        # A derivação é o default do parâmetro; um segundo a contradiria.
        if _written(param, "default"):
            fail(f"{where} é declarado ao lado de um default {param['default']!r}; o que as entregas dão é o "
                 "default do parâmetro, e um segundo o contradiria")
        if param.get("multiple") is True:
            fail(f"{where} é declarado num parâmetro multiple; a derivação dá um valor, e um parâmetro "
                 "multiple é respondido por uma lista")

        for path, key, value in values:
            requirement = _parameter_value_requirement(param, value)
            if requirement is None:
                continue
            if key is None:
                fail(f"{path} é {value!r}, que o próprio parâmetro recusa: {requirement}")
            else:
                fail(f"{path} pareia {key!r} com {value!r}, que o próprio parâmetro recusa: {requirement}")

        # Um valor derivado nunca move a entrega: o período, a remessa e a referência
        # são da requisição (refuseDerivedFiling).
        if name == remittance.get("parameter"):
            fail(f"{where} é declarado em '{name}', o parâmetro da remessa; original ou substituição é a "
                 "requisição que responde, e um valor derivado não pode mover a entrega")
        elif name == remittance.get("reference"):
            fail(f"{where} é declarado em '{name}', a referência da remessa; o que a substituição substitui é a "
                 "requisição que responde, e um valor derivado não pode mover a entrega")
        elif name in period:
            if filing is not None and isinstance(filing.get("period"), list) and filing["period"]:
                fail(f"{where} é declarado em '{name}', que faz o período da entrega; o período é a requisição "
                     "que responde, e um valor derivado não pode mover a entrega")
            else:
                fail(f"{where} é declarado em '{name}', e filing.period está omitido, então todo parâmetro menos "
                     "a remessa e a referência faz o período; declare filing.period nomeando os parâmetros que "
                     "a requisição responde")

    return reaches


def _dataset_by_name(contract: dict) -> dict[str, dict]:
    return {ds["name"]: ds for ds in datasets_of(contract)}


def _check_rows_reach(where: str, block: dict, contract: dict) -> None:
    """`hasRows`: um conjunto aberto, com grão, que a geração lê (espelha readRowsReach e refuseRowsSet)."""
    _unknown_keys(where, block, ROWS_REACH_KEYS)
    set_name = _reach_text(where, block, "set", "set nomeia o conjunto cujas linhas avisam")
    show = _reach_text(where, block, "show", "show nomeia um campo do conjunto cujos valores o aviso lista")

    by_name = _dataset_by_name(contract)
    ds = by_name.get(set_name)
    if ds is None:
        fail(f"{where}.set nomeia {set_name!r}, que não é conjunto deste contrato; um aviso de linhas é sobre "
             "as linhas de um conjunto declarado")
        return

    grain = ds.get("grain")
    if not (grain == "singleton" or (isinstance(grain, list) and grain)):
        fail(f"{where}.set nomeia '{set_name}', que não declara grain; o aviso conta as linhas pelo grão, então "
             "o conjunto declara os campos que distinguem uma linha da outra")
        return

    split = split_set_name(contract)
    if split is not None:
        top, seen = set_name, set()
        while top not in seen and child_parent(by_name.get(top, {})) in by_name:
            seen.add(top)
            top = child_parent(by_name[top])
        if set_name == split:
            fail(f"{where}.set nomeia '{set_name}', o conjunto dividido; cada linha dele é uma entrega à parte, "
                 "então as linhas são de cada entrega filha, e não da geração")
            return
        if top == split:
            fail(f"{where}.set nomeia '{set_name}', que pende do conjunto dividido '{split}'; as linhas dele são "
                 "cortadas com as do dividido, então são de cada entrega filha, e não da geração")
            return

    if show and show not in {f["name"] for f in fields_of(ds)}:
        fail(f"{where}.show nomeia {show!r}, que não é campo de '{set_name}'; o aviso lista os valores de um "
             "campo do conjunto")


def check_warn_when(doc_dir: Path, contract: dict) -> list[dict]:
    """Os avisos que uma geração dá sem ser recusada (espelha readWarnWhen).

    Um aviso nunca bloqueia: diz a quem gera um fato sobre as outras entregas do
    declarante (`noFiling`, `filing`) ou sobre linhas lidas num conjunto à parte
    (`hasRows`). Devolve os alcances de entregas, para a conferência entre documentos.
    """
    if not _written(contract, "warnWhen"):
        return []

    here = f"{doc_dir.relative_to(ROOT)}: warnWhen"
    items = contract["warnWhen"]
    if not isinstance(items, list):
        fail(f"{here} é {items!r}; warnWhen é a lista dos avisos que uma geração pode dar sem ser recusada")
        return []

    params = {p["name"]: p for p in parameters_of(contract)
              if isinstance(p, dict) and isinstance(p.get("name"), str) and p["name"]}
    reaches: list[dict] = []
    seen: set[str] = set()

    for index, item in enumerate(items):
        where = f"{here}[{index}]"
        if not isinstance(item, dict):
            fail(f"{where} é {item!r}; um aviso é um mapeamento de id, message e uma condição: noFiling, "
                 "filing ou hasRows")
            continue

        _unknown_keys(where, item, WARNING_KEYS)

        ident = _reach_text(where, item, "id", "um id nomeia o aviso")
        if not ident.strip():
            fail(f"{where}.id está em branco; um aviso é nomeado por um id de letras minúsculas, dígitos e "
                 "hífens, de 1 a 64")
        elif not WARNING_ID.fullmatch(ident):
            fail(f"{where}.id é {ident!r}; um id de aviso tem letras minúsculas, dígitos e hífens, de 1 a 64")
        elif ident in seen:
            fail(f"{where}.id é {ident!r}, que um aviso anterior já é; um aviso é reportado pelo id, e dois com "
                 "o mesmo id não se distinguem")
        seen.add(ident)

        message = _reach_text(where, item, "message", "a mensagem é a frase que a pessoa lê")
        if not message.strip():
            fail(f"{where}.message está em branco; é a frase que a pessoa lê quando o aviso sai")
        elif "\r" in message or "\n" in message:
            fail(f"{where}.message tem mais de uma linha; a mensagem de um aviso é uma linha, mostrada ao lado "
                 "da geração")
        elif len(message) > MAX_WARNING_MESSAGE:
            fail(f"{where}.message tem {len(message)} caracteres, e a mensagem de um aviso tem no máximo "
                 f"{MAX_WARNING_MESSAGE}")

        declared = [key for key in WARNING_CONDITIONS if _written(item, key)]
        if len(declared) != 1:
            fail(f"{where} declara {len(declared)} de noFiling, filing e hasRows, e um aviso declara exatamente "
                 "um: nenhuma entrega alcançada, uma entrega alcançada, ou linhas num conjunto")
            continue

        kind = declared[0]
        block = item[kind]
        if not isinstance(block, dict):
            fail(f"{where}.{kind} é {block!r}; {kind} é um mapeamento")
            continue

        if kind == "hasRows":
            _check_rows_reach(f"{where}.hasRows", block, contract)
            continue

        _unknown_keys(f"{where}.{kind}", block, FILING_REACH_KEYS)
        reach = _check_filing_reach(f"{where}.{kind}", block, params)
        reach["_warning"] = True  # marca estruturada: _check_named_documents deixa o aviso olhar o próprio documento
        reaches.append(reach)

    return reaches


def fields_read_by_warnings(contract: dict) -> set[tuple[str, str]]:
    """Os campos que um aviso de linhas lê: o grão, que conta as linhas, e o `show`, que ele lista."""
    read: set[tuple[str, str]] = set()
    items = contract.get("warnWhen")
    by_name = _dataset_by_name(contract)
    for item in items if isinstance(items, list) else []:
        block = item.get("hasRows") if isinstance(item, dict) else None
        if not isinstance(block, dict) or not isinstance(block.get("set"), str):
            continue
        ds = by_name.get(block["set"])
        if ds is None:
            continue
        grain = ds.get("grain")
        for name in (grain if isinstance(grain, list) else []) + [block.get("show")]:
            if isinstance(name, str) and name:
                read.add((block["set"], name))
    return read


def _check_named_documents(catalog: dict, contracts: dict[str, dict],
                           reaches: dict[str, list[dict]]) -> None:
    """Os documentos que um contrato nomeia existem no catálogo.

    Regra só do catálogo: o motor não sabe, na carga, que documentos existem — ele
    julga o documento alcançado no pedido, e o `yields.field` contra o contrato a que
    a entrega lida foi fixada (Parameter.ResolveYieldField). Aqui, com a árvore
    inteira à mão, um id errado ou um campo que não existe aparece antes de qualquer
    cliente gerar. Um aviso (`warnWhen`) pode nomear o próprio documento; um parâmetro derivado,
    não.
    """
    documents = catalog.get("documents") if isinstance(catalog, dict) else None
    indexed = {e["id"] for e in documents if isinstance(e, dict) and isinstance(e.get("id"), str)} \
        if isinstance(documents, list) else set()

    for doc_id, found in reaches.items():
        for reach in found:
            where, document = reach["where"], reach["document"]
            if not document.strip():
                continue  # já reprovado como em branco
            # Um AVISO pode olhar as entregas do próprio documento (já existe uma deste período);
            # um parâmetro derivado não: ele leria a entrega que está nascendo.
            if document == doc_id and not reach.get("_warning"):
                fail(f"{where}.document é o próprio documento ('{doc_id}'); o alcance lê as entregas de OUTRO "
                     "documento do mesmo declarante")
                continue
            if document not in indexed:
                fail(f"{where}.document é '{document}', que não é id de documento do catalog.yaml")
                continue

            field = reach.get("field") or ""
            reached = contracts.get(document)
            if not field or reached is None:
                continue
            set_name, _, field_name = field.partition(".")
            ds = _dataset_by_name(reached).get(set_name)
            if ds is None:
                fail(f"{where}.yields.field nomeia '{field}', e o contrato de '{document}' não declara o conjunto "
                     f"'{set_name}'; o campo é lido de um conjunto de uma linha do documento alcançado")
            elif ds.get("grain") != "singleton":
                fail(f"{where}.yields.field nomeia '{field}', e '{set_name}' de '{document}' é um conjunto de "
                     "várias linhas; o campo é lido de um conjunto de uma linha, que tem um valor só a dar")
            elif field_name not in {f["name"] for f in fields_of(ds)}:
                fail(f"{where}.yields.field nomeia '{field}', e '{set_name}' de '{document}' não declara o campo "
                     f"'{field_name}'")

    # O que uma exclusão exclui. O motor recusa na carga o nome vazio, o repetido e o
    # do próprio documento (_excludes_documents_refusal); que o id exista é só daqui. Um
    # documento nomeado sem remessa nem eventId é aceito: o Reporter exclui qualquer
    # entrega final com resultado aceito.
    for doc_id, contract in contracts.items():
        where = f"{doc_id}: filing.excludes.documents"
        for document in excluded_documents(contract):
            if document and document != doc_id and document not in indexed:
                fail(f"{where} nomeia '{document}', que não é id de documento do catalog.yaml")


RULE_KEYS = {"id", "severity", "appliesTo", "message", "where", "transform", "check"}
TRANSFORM_KINDS = {"negateWhen", "keepWhen", "setUnless"}
CHECK_KINDS = {"unique", "notStartsWith", "existsIn", "equalsLookup", "contains"}
# Definidos na gramática e ainda não executados pelo motor: um contrato que os use
# é recusado lá, e aqui também, em vez de carregar uma regra que ninguém roda.
DEFINED_NOT_IMPLEMENTED = {"requiredWhen", "forbiddenWhen", "refersTo", "equalsSumOf"}
WHERE_KEYS = {"field", "rowSet", "equals", "in", "notIn"}


def check_rules(doc_dir: Path, contract: dict) -> None:
    """Toda regra do documento é uma que o motor EXECUTA.

    Uma regra é uma transformação (`transform`) ou uma conferência (`check`) do
    vocabulário fechado do motor, sobre um conjunto que o contrato declara, lendo
    campos dele e tabelas publicadas. Uma regra em texto livre (`assert`) aparece no
    contrato, é lida em revisão como se protegesse alguma coisa, e não confere nada.
    """
    where = doc_dir.relative_to(ROOT)
    datasets, _ = declared_names(contract)
    row_sets = {
        ds.get("name"): ds["rowSet"].get("from")
        for ds in datasets_of(contract)
        if isinstance(ds.get("rowSet"), dict) and isinstance(ds.get("name"), str)
    }
    tables = {t.get("name") for t in tables_of(contract)
              if isinstance(t, dict) and isinstance(t.get("name"), str)}
    seen: set[str] = set()

    for index, rule in enumerate(rules_of(contract)):
        if mapping_at(f"{where}: uma regra", rule, "uma regra é um mapeamento de id, appliesTo e transform ou check") is None:
            continue

        rule_id = rule.get("id")
        if not isinstance(rule_id, str) or not rule_id:
            fail(f"{where}: há regra sem id, que nada pode citar")
            rule_id = "<sem id>"

        if rule_id in seen:
            fail(f"{where}: regra '{rule_id}' duplicada")
        seen.add(rule_id)

        label = f"{where}: regra '{rule_id}'"

        if "assert" in rule:
            fail(f"{label} é escrita em texto livre (`assert`), que o motor não executa; use transform ou check")
            continue

        unknown = set(rule) - RULE_KEYS
        if unknown:
            fail(f"{label} declara {sorted(unknown)}; uma regra é {', '.join(sorted(RULE_KEYS))}")

        target = rule.get("appliesTo")
        if not isinstance(target, str) or target not in datasets:
            fail(f"{label} aplica-se a {target!r}, que não é um conjunto do contrato")
            continue

        fields = datasets[target]
        transform, check = rule.get("transform"), rule.get("check")

        if (transform is None) == (check is None):
            fail(f"{label} precisa de exatamente um de transform ou check")
            continue

        severity = rule.get("severity")
        if transform is not None and severity is not None:
            fail(f"{label} é uma transformação e declara severity; uma transformação não falha")
        if check is not None and severity != "error":
            fail(f"{label} é uma conferência com severity {severity!r}; o motor executa error (warning e info estão definidos e não implementados)")

        block = transform if transform is not None else check
        allowed = TRANSFORM_KINDS if transform is not None else CHECK_KINDS
        if not isinstance(block, dict) or len(block) != 1:
            fail(f"{label} precisa nomear exatamente um tipo: {', '.join(sorted(allowed))}")
            continue

        kind, spec = next(iter(block.items()))
        if kind in DEFINED_NOT_IMPLEMENTED:
            fail(f"{label} é '{kind}', definido e ainda não implementado no motor")
            continue
        if kind not in allowed:
            fail(f"{label} é '{kind}'; use {', '.join(sorted(allowed))}")
            continue

        # Como no motor: um conjunto que tem de conter um valor não pode ser vazio.
        if kind == "contains":
            _check_contains_target(label, contract, target, spec)

        if kind == "keepWhen":
            # espelha refuseWhereOnKeep e a primeira recusa de Contract.resolveKeepWhen
            if "where" in rule:
                fail(f"{label} declara where numa regra keepWhen; as condições dela já dizem quais "
                     "linhas ficam, então tire o where")
            if target in row_sets:
                fail(f"{label} mantém linhas de '{target}', um conjunto fechado cujas linhas são do "
                     "catálogo; uma regra keepWhen descarta linhas de um conjunto aberto")
            named_fields, named_tables = _check_keep_when(label, contract, target, spec)
        elif kind == "setUnless":
            # espelha refuseWhereOnKeep e a primeira recusa de Contract.resolveSetUnless
            if "where" in rule:
                fail(f"{label} declara where numa regra setUnless; as condições dela já dizem em quais "
                     "linhas os campos são escritos, então tire o where")
            if target in row_sets:
                fail(f"{label} escreve campos de '{target}', um conjunto fechado cujas linhas são do "
                     "catálogo; uma regra setUnless escreve linhas de um conjunto aberto")
            named_fields, named_tables = _check_set_unless(label, doc_dir, contract, target, spec, index)
        else:
            named_fields, named_tables = _rule_names(label, kind, spec, row_sets.get(target))
        where_clause = rule.get("where")
        if where_clause is not None:
            named_fields |= _rule_where(label, where_clause, row_sets.get(target))

        for field in sorted(named_fields - fields):
            fail(f"{label} lê o campo '{field}', que '{target}' não declara")
        # As transformações rodam antes de o motor gerar os seus valores: uma que
        # lesse um campo gerado leria nada. As conferências rodam depois.
        if transform is not None:
            for field in sorted(named_fields & {f for d, f in generated_fields(contract) if d == target}):
                fail(f"{label} é uma transformação que lê '{field}', que o motor gera depois das transformações")
        for table in sorted(named_tables - tables):
            fail(f"{label} consulta a tabela '{table}', que o contrato não publica em `tables`")


def _check_contains_target(label: str, contract: dict, target: str, spec: object) -> None:
    """Como no motor: o conjunto não pode ser vazio, e um valor pedido cabe no domain do campo."""
    ds = next((d for d in datasets_of(contract) if isinstance(d, dict) and d.get("name") == target), {})
    if ds.get("nonEmpty") is not True:
        fail(f"{label} diz que '{target}' contém um dos valores, e o conjunto pode ser vazio; declare `nonEmpty`")
    if not isinstance(spec, dict) or not isinstance(spec.get("values"), list):
        return
    field = next((f for f in fields_of(ds) if isinstance(f, dict) and f.get("name") == spec.get("field")), {})
    domain = field.get("domain")
    if isinstance(domain, list):
        allowed = [str(d) for d in domain]
        for value in spec["values"]:
            if isinstance(value, str) and value not in allowed:
                fail(f"{label} pede '{value}', que o domain de '{spec.get('field')}' não permite; nenhum arquivo passaria")


KEEP_KINDS = ("parameter", "field", "exceeds", "hasRows")
KEEP_PARTS = {"month", "year"}
# O que shopspring/decimal.NewFromString lê: sinal opcional, dígitos com um ponto, expoente.
DECIMAL_TEXT = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")


def _keep_scalar(value: object) -> bool:
    """Um valor escrito que o motor lê como texto: qualquer escalar que não seja nulo."""
    return isinstance(value, (str, int, float, bool))


def _keep_values(where: str, block: dict) -> None:
    """`in` lista os valores comparados, não vazia (espelha readKeepValues e keepNoValues)."""
    values = block.get("in")
    if not isinstance(values, list) or not all(_keep_scalar(v) for v in values):
        fail(f"{where}.in é {values!r}; in lista os valores com que se compara")
    elif not values:
        fail(f"{where}.in não lista valor nenhum; a condição vale quando o valor é um dos listados")


def _check_keep_when(label: str, contract: dict, target: str, spec: object) -> tuple[set[str], set[str]]:
    """Uma regra `keepWhen` é uma que o motor executa (espelha readKeepWhen e Contract.resolveKeepWhen).

    Mantém uma linha do conjunto quando QUALQUER condição vale e descarta a linha, e
    tudo o que pende dela, quando nenhuma vale. Cada condição é exatamente uma de
    `parameter` (o valor, ou a parte mês/ano, de um parâmetro de geração), `field`
    (um campo da linha escrito, ou com um dos valores), `exceeds` (uma soma agrupada
    de outro conjunto acima do limite que uma tabela publica) e `hasRows` (a linha
    ainda tem linhas num conjunto pendurado nela).

    Devolve os campos do PRÓPRIO conjunto que a regra lê e as tabelas que consulta,
    para as conferências comuns a toda regra (campo declarado, campo gerado, tabela
    publicada). Os campos do conjunto somado são conferidos aqui.
    """
    at = f"{label}: keepWhen"

    if not isinstance(spec, dict):
        fail(f"{at} é {spec!r}; keepWhen é um mapeamento com anyOf, as condições que mantêm uma linha")
        return set(), set()

    extra = set(spec) - {"anyOf"}
    if extra:
        fail(f"{at} declara {sorted(extra)}; keepWhen é só anyOf")

    return _check_conditions(at, contract, target, spec.get("anyOf"), KEEP_KINDS,
                             "anyOf lista as condições que mantêm uma linha",
                             "uma linha fica quando uma das condições vale, então uma regra sem nenhuma "
                             "descartaria toda linha")


def _check_conditions(at: str, contract: dict, target: str, conditions: object, kinds: tuple[str, ...],
                      expected: str, none: str) -> tuple[set[str], set[str]]:
    """O `anyOf` de uma regra que julga linhas por condições (espelha readKeepConditions e
    Contract.resolveKeepConditions): keepWhen as lê todas; setUnless, todas menos hasRows.

    Devolve os campos do PRÓPRIO conjunto que as condições leem e as tabelas que consultam.
    """
    by_name = {ds["name"]: ds for ds in datasets_of(contract)}
    params = {p["name"]: p for p in parameters_of(contract)
              if isinstance(p, dict) and isinstance(p.get("name"), str)}
    own: set[str] = set()
    tables: set[str] = set()

    if conditions is not None and not isinstance(conditions, list):
        fail(f"{at}.anyOf é {conditions!r}; {expected}")
        return own, tables
    if not conditions:
        fail(f"{at}.anyOf não lista condição nenhuma; {none}")
        return own, tables

    for index, condition in enumerate(conditions):
        where = f"{at}.anyOf[{index}]"
        if not isinstance(condition, dict):
            fail(f"{where} é {condition!r}; uma condição é um mapeamento que nomeia um de {', '.join(KEEP_KINDS)}")
            continue
        if len(condition) != 1:
            fail(f"{where} nomeia {len(condition)} tipos de condição; uma condição é exatamente um de "
                 f"{', '.join(KEEP_KINDS)}")
            continue

        kind, body = next(iter(condition.items()))
        if kind not in KEEP_KINDS:
            fail(f"{where} é {kind!r}; uma condição é um de {', '.join(KEEP_KINDS)}")
            continue
        if kind not in kinds:
            # espelha readSetUnless: um valor escrito não depende do que uma regra seguinte mantém
            fail(f"{where} é {kind}, que lê linhas que uma regra seguinte ainda pode descartar; um valor "
                 f"escrito não depende do que uma regra seguinte mantém. Uma condição de setUnless é um de "
                 f"{', '.join(kinds)}")
            continue

        where = f"{where}.{kind}"
        if kind == "hasRows":
            _keep_has_rows(where, by_name, target, body)
        elif kind == "parameter":
            _keep_parameter(where, params, body)
        elif kind == "field":
            own |= _keep_field(where, body)
        else:
            read_own, read_tables = _keep_exceeds(where, by_name, target, body)
            own |= read_own
            tables |= read_tables

    return own, tables


def _keep_has_rows(where: str, by_name: dict[str, dict], target: str, child: object) -> None:
    """espelha Contract.resolveKeepHasRows: um conjunto pendurado DIRETAMENTE no conjunto da regra."""
    if not isinstance(child, str) or not child:
        fail(f"{where} é {child!r}; hasRows nomeia um conjunto pendurado no conjunto da regra")
    elif child not in by_name or child_parent(by_name[child]) != target:
        fail(f"{where} nomeia '{child}', que não é um conjunto pendurado diretamente em '{target}'; "
             "hasRows lê as linhas que a linha mantida tem num conjunto pendurado nela")


def _keep_parameter(where: str, params: dict[str, dict], body: object) -> None:
    """espelha readKeepParameter e Contract.resolveKeepParameter."""
    if not isinstance(body, dict):
        fail(f"{where} é {body!r}; parameter é um mapeamento de name, part e in")
        return

    extra = set(body) - {"name", "part", "in"}
    if extra:
        fail(f"{where} declara {sorted(extra)}; parameter é name, part e in")

    part = body.get("part")
    known_part = isinstance(part, str) and part in KEEP_PARTS
    if part is not None and not known_part:
        fail(f"{where}.part é {part!r}; part é month ou year, ou fica de fora para comparar o valor inteiro")
    _keep_values(where, body)

    name = body.get("name")
    if not isinstance(name, str) or not name:
        fail(f"{where}.name é {name!r}; parameter nomeia um parâmetro de geração")
    elif name not in params:
        fail(f"{where} nomeia o parâmetro '{name}', que o contrato não declara")
    elif known_part and params[name].get("type") not in ("month", "date"):
        fail(f"{where} lê o {'mês' if part == 'month' else 'ano'} do parâmetro '{name}', do tipo "
             f"{params[name].get('type')!r}; uma parte se lê de um month ou de um date")


def _keep_field(where: str, body: object) -> set[str]:
    """espelha readKeepField: name, e exatamente um de present ou in."""
    if not isinstance(body, dict):
        fail(f"{where} é {body!r}; field é um mapeamento de name, e present ou in")
        return set()

    extra = set(body) - {"name", "present", "in"}
    if extra:
        fail(f"{where} declara {sorted(extra)}; field é name, e present ou in")
    if ("present" in body) == ("in" in body):
        fail(f"{where} compara com present ou in, exatamente um dos dois")
    elif "present" in body and not isinstance(body["present"], bool):
        fail(f"{where}.present é {body['present']!r}; present é true ou false")
    elif "in" in body:
        _keep_values(where, body)

    name = body.get("name")
    if not isinstance(name, str) or not name:
        fail(f"{where}.name é {name!r}; field nomeia um campo do conjunto da regra")
        return set()
    return {name}


def _keep_exceeds(where: str, by_name: dict[str, dict], target: str, body: object) -> tuple[set[str], set[str]]:
    """espelha readKeepExceeds e Contract.resolveKeepExceeds.

    Os pares de `match` ligam um campo do conjunto somado (a chave) a um campo da
    linha mantida (o valor); `groupBy` e `sum` são do conjunto somado, `over.key` da
    linha mantida. Os campos do conjunto somado são conferidos aqui, como
    keepFieldDeclared: declarados, e não gerados (a regra roda antes de o motor
    gerar os valores).
    """
    if not isinstance(body, dict):
        fail(f"{where} é {body!r}; exceeds é um mapeamento de set, match, groupBy, sum e over")
        return set(), set()

    extra = set(body) - {"set", "match", "groupBy", "sum", "over"}
    if extra:
        fail(f"{where} declara {sorted(extra)}; exceeds é set, match, groupBy, sum e over")

    own: set[str] = set()
    tables: set[str] = set()
    summed_fields: list[tuple[str, str]] = []

    match = body.get("match")
    if not isinstance(match, dict):
        fail(f"{where}.match é {match!r}; match pareia campos do conjunto somado com campos da linha mantida")
    elif not match:
        fail(f"{where}.match não pareia campo nenhum; exceeds soma as linhas do seu conjunto que carregam, "
             "nos campos que match pareia, os valores da linha mantida")
    else:
        for summed, kept in match.items():
            summed_fields.append(("pareia", str(summed)))
            if not isinstance(kept, str) or not kept:
                fail(f"{where}.match.{summed} é {kept!r}; um par liga um campo do conjunto somado a um da linha mantida")
            else:
                own.add(kept)

    group_by = body.get("groupBy")
    if group_by is not None and (not isinstance(group_by, list) or not all(_keep_scalar(g) for g in group_by)):
        fail(f"{where}.groupBy é {group_by!r}; groupBy lista os campos por que uma soma é feita")
    elif group_by:
        summed_fields += [("agrupa por", str(g)) for g in group_by]

    total = body.get("sum")
    if not isinstance(total, str) or not total:
        fail(f"{where}.sum é {total!r}; sum nomeia o campo do conjunto que é somado")
        total = None
    else:
        summed_fields.append(("soma", total))

    over = body.get("over")
    if not isinstance(over, dict):
        fail(f"{where}.over é {over!r}; over nomeia a tabela em que o limite é procurado e o campo por que é procurado")
    else:
        extra = set(over) - {"table", "key"}
        if extra:
            fail(f"{where}.over declara {sorted(extra)}; over é table e key")
        if isinstance(over.get("table"), str) and over["table"]:
            tables.add(over["table"])
        else:
            fail(f"{where}.over.table é {over.get('table')!r}; over nomeia a tabela que publica o limite")
        if isinstance(over.get("key"), str) and over["key"]:
            own.add(over["key"])
        else:
            fail(f"{where}.over.key é {over.get('key')!r}; over nomeia o campo da linha mantida por que o limite é procurado")

    name = body.get("set")
    if not isinstance(name, str) or not name:
        fail(f"{where}.set é {name!r}; exceeds nomeia o conjunto cujas linhas são somadas")
        return own, tables
    if name not in by_name:
        fail(f"{where} soma o conjunto '{name}', que o contrato não declara")
        return own, tables

    declared = {f["name"]: f for f in fields_of(by_name[name])}
    for verb, field_name in summed_fields:
        found = declared.get(field_name)
        if found is None:
            fail(f"{where} {verb} '{name}.{field_name}', um campo que esse conjunto não declara")
        elif found.get("generate") is not None:
            fail(f"{where} {verb} '{name}.{field_name}', que o motor gera depois das transformações")
        elif verb == "soma" and found.get("type") != "decimal":
            fail(f"{where} soma '{name}.{field_name}', um campo {found.get('type')!r}; uma soma lê um campo decimal")

    return own, tables


SET_UNLESS_KINDS = ("parameter", "field", "exceeds")


def _check_set_unless(label: str, doc_dir: Path, contract: dict, target: str, spec: object,
                      index: int) -> tuple[set[str], set[str]]:
    """Uma regra `setUnless` é uma que o motor executa (espelha readSetUnless e Contract.resolveSetUnless).

    Escreve cada campo de `set` com o valor dele em toda linha do conjunto para a qual
    NENHUMA condição de `anyOf` vale, e deixa como estão as outras linhas e os outros
    campos. As condições são as de keepWhen, lidas pela mesma conferência, menos
    `hasRows`: um valor escrito não pode depender de linhas que uma regra seguinte
    ainda pode descartar.
    """
    at = f"{label}: setUnless"

    if not isinstance(spec, dict):
        fail(f"{at} é {spec!r}; setUnless é um mapeamento com set, os valores escritos, e anyOf, as condições "
             "que poupam uma linha")
        return set(), set()

    extra = set(spec) - {"set", "anyOf"}
    if extra:
        fail(f"{at} declara {sorted(str(k) for k in extra)}; setUnless é set e anyOf")

    ds = next((d for d in datasets_of(contract) if d.get("name") == target), {})
    _check_set_values(f"{at}.set", doc_dir, target, ds, spec.get("set"), index)

    return _check_conditions(at, contract, target, spec.get("anyOf"), SET_UNLESS_KINDS,
                             "anyOf lista as condições que poupam uma linha",
                             "os campos são escritos nas linhas para as quais nenhuma condição vale, então uma "
                             "regra sem nenhuma os escreveria em toda linha")


def _set_entries(doc_dir: Path, index: int, written: dict) -> list[tuple[str, str, str]]:
    """Os pares de `set` como escritos: (campo, forma, texto), forma null, scalar ou other.

    Lidos do NÓ YAML, como o motor os lê: o dicionário de yaml.safe_load guarda só a
    última de uma chave repetida, e o texto do valor como escrito (`0.00` viraria o
    número 0.0). Sem o nó (o YAML não compõe ou a forma não é a esperada), do dicionário.
    """
    try:
        root = yaml.compose((doc_dir / "contract.yaml").read_text(encoding="utf-8"), Loader=yaml.SafeLoader)
    except (OSError, yaml.YAMLError):
        root = None

    rules = _node_child(root, "rules")
    node = None
    if isinstance(rules, yaml.SequenceNode) and index < len(rules.value):
        node = _node_child(_node_child(_node_child(rules.value[index], "transform"), "setUnless"), "set")

    if isinstance(node, yaml.MappingNode):
        out = []
        for key, value in node.value:
            name = key.value if isinstance(key, yaml.ScalarNode) else str(key)
            if isinstance(value, yaml.ScalarNode):
                out.append((name, "null", "") if value.tag == YAML_NULL else (name, "scalar", value.value))
            else:
                out.append((name, "other", ""))
        return out

    out = []
    for name, value in written.items():
        text = _scalar_text(value)
        out.append((str(name), "null" if value is None else "other" if text is None else "scalar", text or ""))
    return out


def _check_set_values(at: str, doc_dir: Path, target: str, ds: dict, written: object, index: int) -> None:
    """espelha readSetValues e Contract.resolveSetValue."""
    if written is not None and not isinstance(written, dict):
        fail(f"{at} é {written!r}; set é um mapeamento de cada campo ao valor em que ele é escrito")
        return
    if not written:
        fail(f"{at} não escreve campo nenhum; uma regra setUnless escreve ao menos um campo nas linhas para as "
             "quais nenhuma condição vale")
        return

    fields = {f.get("name"): f for f in fields_of(ds) if isinstance(f, dict)}
    grain = ds.get("grain") if isinstance(ds.get("grain"), list) else []
    seen: set[str] = set()

    for name, shape, text in _set_entries(doc_dir, index, written):
        if name in seen:
            fail(f"{at} nomeia o campo '{name}' duas vezes; um campo é escrito com um valor só")
            continue
        seen.add(name)
        if shape == "null":
            fail(f"{at}.{name} não escreve valor; escreva o valor, ou \"\" para escrever o campo em branco")
            continue
        if shape == "other":
            fail(f"{at}.{name} não é um valor só; um valor é o texto em que o campo é escrito")
            continue

        field = fields.get(name)
        if field is None:
            fail(f"{at} escreve '{target}.{name}', um campo que o conjunto não declara")
        elif field.get("generate") is not None:
            fail(f"{at} escreve '{target}.{name}', que o motor gera depois das transformações")
        elif field.get("prefixOf") is not None:
            fail(f"{at} escreve '{target}.{name}', que o motor corta de '{field.get('prefixOf')}' ao popular as "
                 "linhas")
        elif name in grain:
            fail(f"{at} escreve '{target}.{name}', um campo do grão do conjunto; um valor em muitas linhas faria "
                 "das linhas que o grão distingue uma linha só")
        elif not text.strip():
            if field.get("required") is True:
                fail(f"{at}.{name} escreve '{target}.{name}' em branco, e o campo é obrigatório; um campo "
                     "obrigatório nunca é escrito em branco")
        else:
            refusal = _constant_refusal(field, text)
            if refusal is not None:
                fail(f"{at}.{name} escreve '{text}', que o campo '{target}.{name}' recusa: {refusal}")


def _normalized_text(field: dict, text: str) -> str:
    """O texto que o motor escreve depois do `normalize` do campo (normalize, em populate.go).

    `digits` fica só com 0-9; `alphanumeric` com 0-9 e A-Z, e passa a-z para maiúscula. O resto (espaço,
    hífen, ponto, letra acentuada) cai. Um campo sem esses dois valores fica com o texto como veio.
    """
    mode = field.get("normalize")
    if mode not in ("digits", "alphanumeric"):
        return text
    kept = []
    for char in text:
        if "0" <= char <= "9":
            kept.append(char)
        elif mode == "alphanumeric" and "a" <= char <= "z":
            kept.append(char.upper())
        elif mode == "alphanumeric" and "A" <= char <= "Z":
            kept.append(char)
    return "".join(kept)


def _constant_refusal(field: dict, text: str, normalized: bool = False) -> str | None:
    """Por que um campo recusa um valor que o contrato escreve, ou None (espelha Contract.checkConstant).

    Como o motor ao popular a linha: o tipo, o formato de um número, e então o domain,
    o pattern, o format.pattern e o length sobre o texto escrito. Um campo com
    `normalize` fica para o motor, como o dígito verificador e o declarante, a menos que
    quem chama peça `normalized`: aí o valor passa pelo `normalize` antes das conferências,
    como em Populator.writeField (o marcador de `whenBlank`, que o motor confere assim).
    """
    if normalized:
        text = _normalized_text(field, text)
    elif field.get("normalize") is not None:
        return None

    ftype = field.get("type")
    if ftype == "integer" and not re.fullmatch(r"[+-]?[0-9]+", text):
        return "é integer, e o valor não é um número inteiro"
    if ftype == "decimal" and not DECIMAL_TEXT.fullmatch(text):
        return "é decimal, e o valor não é um número com ponto decimal"
    if ftype == "boolean" and text not in GO_BOOLEANS:
        return "é boolean, e o valor não é true nem false"
    if ftype == "date":
        try:
            datetime.date.fromisoformat(text)
            ok = re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", text) is not None
        except ValueError:
            ok = False
        if not ok:
            return "é date, e o valor não é uma data AAAA-MM-DD que existe"
    if ftype == "month" and not MONTH_TEXT.fullmatch(text):
        return "é month, e o valor não é um mês AAAA-MM"

    written = text
    fmt = field.get("format") if isinstance(field.get("format"), dict) else None
    if fmt is not None and ftype in ("decimal", "integer"):
        scale = fmt.get("scale")
        scale = scale if isinstance(scale, int) and not isinstance(scale, bool) and 0 <= scale <= MAX_SCALE else None
        separators = (fmt.get("decimalSeparator", ""), fmt.get("groupSeparator", ""))
        if not all(isinstance(sep, str) for sep in separators):
            return None
        try:
            written = _render_decimal(text, scale, fmt.get("scaleIsExact") is True, *separators)
        except (ArithmeticError, ValueError):
            return None

    domain = field.get("domain")
    if isinstance(domain, list) and domain and written not in [_scalar_text(d) for d in domain]:
        return f"permite só {[_scalar_text(d) for d in domain]}"

    for pattern, what in ((field.get("pattern"), "o pattern"),
                          (fmt.get("pattern") if fmt is not None else None, "o format.pattern")):
        if not isinstance(pattern, str) or not pattern:
            continue
        try:
            compiled = re.compile(f"(?:{pattern})")
        except re.error:
            continue  # já recusado em _check_pattern
        if not compiled.fullmatch(written):
            return f"{what} {pattern!r} recusa o texto escrito '{written}'"

    length = field.get("length")
    if isinstance(length, int) and not isinstance(length, bool) and len(written) != length:
        return f"ocupa exatamente {length} posições, e o valor ocupa {len(written)}"

    return None


def tables_read_by_keep_limits(contract: dict) -> set[str]:
    """As tabelas de onde uma regra keepWhen lê limites (`exceeds.over.table`)."""
    out: set[str] = set()
    for _, condition in _keep_conditions(contract):
        body = condition.get("exceeds")
        over = body.get("over") if isinstance(body, dict) else None
        if isinstance(over, dict) and isinstance(over.get("table"), str):
            out.add(over["table"])
    return out


def _keep_conditions(contract: dict) -> Iterator[tuple[str, dict]]:
    """Cada condição bem formada de toda regra keepWhen ou setUnless: (conjunto da regra, condição)."""
    for rule in rules_of(contract):
        if not isinstance(rule, dict) or not isinstance(rule.get("appliesTo"), str):
            continue
        transform = rule.get("transform")
        for kind in ("keepWhen", "setUnless"):
            spec = transform.get(kind) if isinstance(transform, dict) else None
            conditions = spec.get("anyOf") if isinstance(spec, dict) else None
            for condition in conditions if isinstance(conditions, list) else []:
                if isinstance(condition, dict):
                    yield rule["appliesTo"], condition


def _rule_names(label: str, kind: str, spec: object, row_set: str | None) -> tuple[set[str], set[str]]:
    """Os campos e as tabelas que um tipo de regra lê, conferindo a forma dele."""
    if kind == "unique":
        if not isinstance(spec, list) or not spec or not all(isinstance(f, str) for f in spec):
            fail(f"{label}: unique é uma lista de campos")
            return set(), set()
        return set(spec), set()

    if not isinstance(spec, dict):
        fail(f"{label}: {kind} é um mapeamento")
        return set(), set()

    required = {
        "negateWhen": {"field", "table", "key", "equals"},
        "notStartsWith": {"field", "values"},
        "contains": {"field", "values"},
        "existsIn": {"field"},
        "equalsLookup": {"field", "table", "key"},
    }[kind]
    optional = {"existsIn": {"rowSet", "table"}}.get(kind, set())

    missing = required - set(spec)
    extra = set(spec) - required - optional
    if missing:
        fail(f"{label}: {kind} não declara {sorted(missing)}")
    if extra:
        fail(f"{label}: {kind} declara {sorted(extra)}, que ele não tem")

    fields = {spec[k] for k in ("field", "key") if isinstance(spec.get(k), str)}
    tables = {spec["table"]} if isinstance(spec.get("table"), str) else set()

    if kind in ("notStartsWith", "contains") and (not isinstance(spec.get("values"), list) or not spec["values"]):
        fail(f"{label}: {kind} não lista valores")
    elif kind == "contains" and not all(isinstance(v, str) and v.strip() for v in spec["values"]):
        fail(f"{label}: contains lista um valor vazio ou que não é texto; qualquer linha em branco o satisfaria")
    if kind == "existsIn":
        if ("rowSet" in spec) == ("table" in spec):
            fail(f"{label}: existsIn nomeia um rowSet ou uma tabela, exatamente um dos dois")
        elif "rowSet" in spec and spec["rowSet"] != row_set:
            fail(f"{label}: existsIn lê o rowSet {spec['rowSet']!r}, e o conjunto publica {row_set!r}")

    return fields, tables


def _rule_where(label: str, clause: object, row_set: str | None) -> set[str]:
    """Os campos que um `where` lê, conferindo a forma dele."""
    if not isinstance(clause, dict):
        fail(f"{label}: where é um mapeamento")
        return set()

    extra = set(clause) - WHERE_KEYS
    if extra:
        fail(f"{label}: where declara {sorted(extra)}")
    if ("field" in clause) == ("rowSet" in clause):
        fail(f"{label}: where nomeia um campo ou uma coluna publicada, exatamente um dos dois")
    if sum(1 for k in ("equals", "in", "notIn") if k in clause) != 1:
        fail(f"{label}: where compara com exatamente um de equals, in ou notIn")
    if "rowSet" in clause and row_set is None:
        fail(f"{label}: where lê uma coluna publicada, e o conjunto não publica linhas")

    return {clause["field"]} if isinstance(clause.get("field"), str) else set()


def check_index(catalog: dict, contracts: dict[str, dict]) -> None:
    """O índice repete o metadata do contrato, então pode divergir dele.

    A duplicação é deliberada — o índice existe para filtrar sem baixar tudo — mas
    divergir significa mostrar ao cliente um documento que não é o que ele recebe.
    """
    mirrored = ("country", "regulator", "document", "title", "version", "periodicity", "family")

    documents = sequence_at("catalog.yaml: documents", catalog.get("documents"),
                            "documents é a lista dos documentos do catálogo")

    for entry in documents:
        if mapping_at("catalog.yaml: uma entrada de documents", entry,
                      "cada entrada é um mapeamento de id, path e o que mais o índice anuncia") is None:
            continue

        doc_id = required_text("catalog.yaml: o id de uma entrada", entry.get("id"),
                               "o id de um documento é texto")
        if doc_id is None:
            continue

        contract = contracts.get(doc_id)

        if contract is None:
            fail(f"catalog.yaml: '{doc_id}' não tem contrato em {entry.get('path')}")
            continue

        metadata = contract.get("metadata", {})
        for key in mirrored:
            if entry.get(key) != metadata.get(key):
                fail(
                    f"catalog.yaml: '{doc_id}'.{key} = {entry.get(key)!r} diverge do "
                    f"contrato ({metadata.get(key)!r}); o contrato é a fonte"
                )

        if entry.get("appliesTo") != metadata.get("appliesTo"):
            fail(f"catalog.yaml: '{doc_id}'.appliesTo diverge do contrato")

    indexed = {e["id"] for e in documents if isinstance(e, dict) and isinstance(e.get("id"), str)}
    for doc_id in contracts:
        if doc_id not in indexed:
            fail(f"catalog.yaml: contrato '{doc_id}' existe e não está no índice")


# A tag de uma release do catálogo, de qualquer canal: estável (vX.Y.Z), rc (-rc.N) ou beta
# (-beta.N). Toda release chega a algum tenant — o dev lê a beta, o staging a rc —, e a cópia
# que ele adotou trava o conteúdo daquela versão do documento.
RELEASE_TAG = re.compile(r"^v(\d+)\.(\d+)\.(\d+)(?:-(rc|beta)\.(\d+))?$")
# Na mesma X.Y.Z, a estável vem depois da rc, que vem depois da beta; o número compara como
# número (beta.10 depois de beta.9), nunca como texto.
CHANNEL_RANK = {"beta": 0, "rc": 1, None: 2}
# A versão de um documento, como o contrato a declara.
DOCUMENT_VERSION = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")
# No CI a guarda de versão TEM de rodar: um clone raso não traz tag nenhuma, e sem tag a
# guarda passaria verde sobre nada.
REQUIRE_RELEASES = "CATALOG_REQUIRE_RELEASES"


# As isenções datadas da guarda de versão: documento+versão que já saíram com conteúdos
# diferentes antes da guarda existir. Cada uma vale só para as tags listadas e só enquanto o
# conteúdo for o registrado; qualquer mudança nova sem subir a versão volta a reprovar.
EXEMPTIONS_FILE = Path("tools") / "release-guard-exemptions.yaml"


def _git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, check=False)


def release_order(tag: str) -> tuple[int, ...]:
    """A ordem de uma tag de release: X.Y.Z numérico, depois o canal, depois o número do pré-lançamento."""
    major, minor, patch, channel, number = RELEASE_TAG.match(tag).groups()
    return int(major), int(minor), int(patch), CHANNEL_RANK[channel], int(number or 0)


def released_tags() -> list[str] | None:
    """As tags de release do catálogo, de qualquer canal, da mais velha para a mais nova; None fora do git."""
    try:
        inside = _git("rev-parse", "--is-inside-work-tree")
    except OSError:
        return None
    if inside.returncode != 0 or inside.stdout.strip() != b"true":
        return None
    tags = [t for t in _git("tag", "-l", "v*").stdout.decode().split() if RELEASE_TAG.match(t)]
    return sorted(tags, key=release_order)


def merged_tags() -> set[str]:
    """As tags de release que estão na história do HEAD (o merge do PR, no CI)."""
    return set(_git("tag", "--merged", "HEAD", "-l", "v*").stdout.decode().split())


def _published_files(tag: str, path: str) -> dict[str, bytes]:
    """Os arquivos que a release `tag` publicou para o documento em `path`, pelo caminho dentro dele."""
    listed = [n for n in _git("ls-tree", "-r", "-z", "--name-only", tag, "--", path).stdout.decode().split("\0") if n]
    files = {}
    for name in listed:
        relative = name[len(path):].lstrip("/")
        if CURATION_DIR in Path(relative).parts:
            continue
        files[relative] = _git("show", f"{tag}:{name}").stdout
    return files


def _current_files(doc_dir: Path) -> dict[str, bytes]:
    return {item.relative_to(doc_dir).as_posix(): item.read_bytes() for item in sorted(doc_dir.rglob("*"))
            if item.is_file() and CURATION_DIR not in item.relative_to(doc_dir).parts}


def _version(text: str) -> tuple[int, int, int] | None:
    match = DOCUMENT_VERSION.match(text)
    return tuple(int(n) for n in match.groups()) if match else None


def content_digest(files: dict[str, bytes]) -> str:
    """O sha256 do que se publica de um documento: cada caminho e o seu conteúdo, em ordem."""
    digest = hashlib.sha256()
    for name in sorted(files):
        digest.update(name.encode() + b"\0" + files[name] + b"\0")
    return digest.hexdigest()


def _published_index(tag: str) -> dict[str, dict]:
    raw = _git("show", f"{tag}:catalog.yaml").stdout
    try:
        documents = (yaml.safe_load(raw) or {}).get("documents") or []
    except yaml.YAMLError:
        warn(f"guarda de versão: o catalog.yaml da release {tag} não se lê; os documentos dela não foram conferidos")
        return {}
    return {e["id"]: e for e in documents if isinstance(e, dict) and isinstance(e.get("id"), str)}


def load_exemptions(contracts: dict[str, dict]) -> dict[tuple[str, str], dict]:
    """As isenções do arquivo versionado, por (documento, versão); reprova uma entrada malformada."""
    path = ROOT / EXEMPTIONS_FILE
    if not path.exists():
        return {}
    data = mapping_at(str(EXEMPTIONS_FILE), load(path) or {}, "o arquivo é um mapeamento com a lista exemptions")
    if data is None:
        return {}
    exemptions: dict[tuple[str, str], dict] = {}
    for entry in sequence_at(f"{EXEMPTIONS_FILE}: exemptions", data.get("exemptions"),
                             "exemptions é a lista das isenções"):
        where = f"{EXEMPTIONS_FILE}: uma isenção"
        if mapping_at(where, entry, "cada isenção é um mapeamento") is None:
            continue
        missing = [k for k in ("document", "version", "tags", "contentSha256", "reason", "date") if not entry.get(k)]
        if missing:
            fail(f"{where} ({entry.get('document')!r}) sem {', '.join(missing)}; "
                 "cada isenção diz o documento, a versão, as tags, o conteúdo, o motivo e a data")
            continue
        # Texto, e não só presente: o documento e a versão viram chave, e as tags viram conjunto.
        texts = [required_text(f"{where}: {k}", entry[k], f"{k} é texto")
                 for k in ("document", "version", "contentSha256", "reason", "date")]
        tags = [required_text(f"{where}: uma tag", tag, "cada tag é o nome de uma release, em texto")
                for tag in sequence_at(f"{where}: tags", entry["tags"], "tags é a lista das releases isentas")]
        if None in texts or None in tags or not isinstance(entry["tags"], list):
            continue
        if entry["document"] not in contracts:
            fail(f"{where} cita '{entry['document']}', que não é documento deste catálogo")
            continue
        key = (entry["document"], str(entry["version"]))
        if key in exemptions:
            fail(f"{where} repete '{key[0]}' {key[1]}; junte as tags numa entrada só")
            continue
        exemptions[key] = entry
    return exemptions


def released_version_problems(contracts: dict[str, dict], dirs: dict[str, Path], tags: list[str],
                              exemptions: dict[tuple[str, str], dict] | None = None,
                              merged: set[str] | None = None,
                              used: set[tuple[str, str, str]] | None = None) -> list[str]:
    """As violações da guarda de versão, contra as releases que publicaram cada documento.

    Duas regras. (1) Toda release que publicou o documento com a versão de agora, em qualquer
    linha, publicou o MESMO conteúdo: um tenant que adotou aquela versão em qualquer delas tem
    a cópia travada, e o Reporter recusa outro conteúdo sob o mesmo número (RPT-0154). (2) A
    versão de agora não é menor que a maior que uma release da história do HEAD (`merged`;
    None = todas) já publicou. Só a história: uma beta cortada da develop depois da rc não
    barra a promoção da rc para a main. `used` recebe cada (documento, versão, tag) que uma
    isenção de fato calou.
    """
    problems = []
    indexes = {tag: _published_index(tag) for tag in tags}
    for doc_id, contract in sorted(contracts.items()):
        current_text = str((contract.get("metadata") or {}).get("version"))
        current = _version(current_text)
        published = [(tag, indexes[tag][doc_id]) for tag in tags if doc_id in indexes[tag]]
        if not published:
            continue
        if current is None:
            problems.append(f"{doc_id}: metadata.version {current_text!r} não é X.Y.Z; a guarda de versão não compara")
            continue
        after = _current_files(dirs[doc_id])
        exemption = (exemptions or {}).get((doc_id, current_text))
        listed = set(exemption["tags"]) if exemption is not None else set()
        if exemption is not None and exemption.get("contentSha256") != content_digest(after):
            problems.append(f"{doc_id}: a isenção da versão {current_text} ({EXEMPTIONS_FILE}) vale só para o "
                            "conteúdo registrado, e o documento mudou desde ela; suba a versão")
            exemption = None
        highest = None
        for tag, entry in published:
            released_text = str(entry.get("version"))
            released = _version(released_text)
            if released is None:
                problems.append(f"{doc_id}: a release {tag} o publicou com a versão {released_text!r}, que não é X.Y.Z")
                continue
            if (merged is None or tag in merged) and (highest is None or released > highest[0]):
                highest = (released, released_text, tag)
            if released != current:
                continue
            if tag in listed and used is not None:
                used.add((doc_id, current_text, tag))
            if exemption is not None and tag in exemption["tags"]:
                continue
            before = _published_files(tag, str(entry.get("path", "")).strip("/"))
            changed = sorted(name for name in set(before) | set(after) if before.get(name) != after.get(name))
            if changed:
                problems.append(
                    f"{doc_id}: {', '.join(changed)} mudou desde a release {tag}, que o publicou na versão "
                    f"{released_text}, e metadata.version continua {current_text}. Suba a versão (CONTRIBUTING.md, "
                    "Versionar: patch, minor ou major): o Reporter recusa conteúdo novo sob uma versão que o "
                    "tenant já adotou, e a mudança nunca chegaria a ele")
        if highest is not None and current < highest[0]:
            problems.append(f"{doc_id}: metadata.version {current_text} é menor que a {highest[1]} que a release "
                            f"{highest[2]} publicou")
    return problems


def check_released_versions(contracts: dict[str, dict], dirs: dict[str, Path]) -> None:
    """Documento já publicado em alguma release que muda de conteúdo sem subir metadata.version."""
    tags = released_tags()
    required = os.environ.get(REQUIRE_RELEASES) == "1"
    if tags is None:
        message = "guarda de versão não rodou: a raiz do catálogo não é um checkout git"
        (fail if required else warn)(message)
        return
    if not tags:
        message = ("guarda de versão não rodou: nenhuma tag de release (vX.Y.Z, vX.Y.Z-rc.N, vX.Y.Z-beta.N) "
                   "visível; um clone raso não traz tags — no CI, checkout com fetch-depth: 0")
        (fail if required else warn)(message)
        return
    exemptions = load_exemptions(contracts)
    used: set[tuple[str, str, str]] = set()
    for problem in released_version_problems(contracts, dirs, tags, exemptions, merged_tags(), used):
        fail(problem)
    # Isenção que não cala nada é isenção esquecida: no CI reprova, para sair no mesmo PR.
    for (doc_id, version), entry in sorted(exemptions.items()):
        current = str((contracts[doc_id].get("metadata") or {}).get("version"))
        if current != version:
            (fail if required else warn)(
                f"{EXEMPTIONS_FILE}: a isenção de '{doc_id}' {version} não vale mais (a versão é {current}); tire-a")
            continue
        for tag in entry["tags"]:
            if (doc_id, version, tag) not in used:
                (fail if required else warn)(
                    f"{EXEMPTIONS_FILE}: a isenção de '{doc_id}' {version} lista a tag {tag}, que não publicou "
                    f"o documento nessa versão; tire a tag")


def main() -> int:
    FAILURES.clear()
    WARNINGS.clear()
    NATURE_COPIES.clear()

    catalog = load(ROOT / "catalog.yaml")
    if catalog is None:
        print("\n".join(FAILURES), file=sys.stderr)
        return 1

    contracts: dict[str, dict] = {}
    dirs: dict[str, Path] = {}
    reaches: dict[str, list[dict]] = {}

    for path in contract_paths(ROOT):
        contract = load(path)
        if contract is None:
            continue
        _span_as_written(path, contract)

        doc_dir = path.parent
        metadata = contract.get("metadata")
        doc_id = metadata.get("id") if isinstance(metadata, dict) else None

        # Texto, e não apenas presente: o id vira CHAVE de dicionário uma linha
        # abaixo, e uma lista ali levanta unhashable antes de qualquer conferência.
        if not isinstance(doc_id, str) or not doc_id:
            fail(f"{path.relative_to(ROOT)}: metadata.id é {doc_id!r}; é o identificador do documento, escrito como texto")
            continue

        # A guarda de versão lê a pasta de cada id; com o id repetido, ela leria uma pasta e o
        # pacote levaria a outra (a do índice), e a mudança passaria sem subir a versão.
        if doc_id in dirs:
            fail(f"{path.relative_to(ROOT)}: metadata.id '{doc_id}' repete o de "
                 f"{dirs[doc_id].relative_to(ROOT)}; cada documento tem um id só")
            continue

        contracts[doc_id] = contract
        dirs[doc_id] = doc_dir
        check_dataset_shapes(doc_dir, contract)
        check_template(doc_dir, contract)
        check_formatting_not_duplicated(doc_dir)
        check_no_extraction_in_contract(doc_dir, contract)
        check_closed_account_set(doc_dir, contract)
        check_engine_parity(doc_dir, contract)
        check_parameters(doc_dir, contract)
        check_filing(doc_dir, contract)
        check_archive_output(doc_dir, contract)
        check_layout_output(doc_dir, contract)
        reaches[doc_id] = _check_from_filings(doc_dir, contract) + check_warn_when(doc_dir, contract)
        check_multiple_period(doc_dir, contract)
        check_compare(doc_dir, contract)
        check_consolidation(doc_dir, contract)
        check_structure(doc_dir, contract)
        check_template_parses(doc_dir)
        check_ispb_block(doc_dir)
        check_cnpj_block(doc_dir)
        check_binding_example(doc_dir, contract)
        check_references(doc_dir, contract)
        check_tables(doc_dir, contract)
        check_rules(doc_dir, contract)

    for problem in gemeos.twin_problems(contracts, dirs):
        fail(problem)

    check_nature_copies()
    check_compare_scope(contracts)
    check_index(catalog, contracts)
    _check_named_documents(catalog, contracts, reaches)
    check_released_versions(contracts, dirs)

    for warning in WARNINGS:
        print(f"aviso: {warning}")

    if FAILURES:
        print()
        for failure in FAILURES:
            print(f"erro: {failure}", file=sys.stderr)
        print(f"\n{len(FAILURES)} problema(s).", file=sys.stderr)
        return 1

    print(f"{len(contracts)} documento(s) conferido(s), nenhum problema.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
