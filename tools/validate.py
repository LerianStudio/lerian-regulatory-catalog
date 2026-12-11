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

import hashlib
import os
import re
import subprocess
import sys
from pathlib import Path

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
    avisa em vez de reprovar.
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

    if binding.get("contract") != contract.get("metadata", {}).get("id"):
        fail(
            f"{doc_dir.relative_to(ROOT)}: {label} aponta para "
            f"'{binding.get('contract')}', não para este contrato"
        )

    multiple = multiple_parameters(contract)

    check_binding_queries(doc_dir, binding)
    check_parent_match(doc_dir, contract, binding)
    check_column_survival(doc_dir, binding)
    _check_span_edges(doc_dir, contract, binding)
    _check_filter_values(doc_dir, contract, binding)
    raw_rows = _raw_rows(example)

    queries = {q.get("name") for q in query_list(binding)}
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

    # Um override só LIMPA a pendência se trouxer VALOR. Aceitar
    # `manualOverrides: [{field: x}]` sem valor reabria exatamente o furo que a regra
    # de manual pendente fechou, uma camada abaixo: o campo saía de `blocking` e o
    # arquivo seguia sem o dado obrigatório.
    overrides: set[str] = set()
    for i, override in enumerate(binding.get("manualOverrides") or []):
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

        # `emptyReason`: o conjunto não tem linha, de propósito, e o texto diz por
        # quê — o NIF no exterior de uma declarante que não o tem. Só num conjunto
        # que pode ficar vazio, e sozinho: com uma origem ao lado, nada diria qual vale.
        if isinstance(entry, dict) and "emptyReason" in entry:
            _check_empty_set(doc_dir, dataset, entry, by_name.get(dataset, {}))
            _check_children_of_empty_set(doc_dir, dataset, bound, by_name)
            continue

        # `rows`: o cliente escreve as linhas do conjunto à mão, uma a uma, e
        # `rows: []` com `pendingReason` enquanto não as escreveu. Num conjunto
        # nonEmpty a pendência é do cliente preencher, como a lista manual.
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
        if source is not None and source not in queries:
            fail(
                f"{doc_dir.relative_to(ROOT)}: conjunto '{dataset}' vem da consulta "
                f"'{source}', que não está declarada em queries"
            )

        resolved = entry.get("fields", {})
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

            valid = {"query", "constant", "parameter", "manual", "rowSet"}

            # byRowClass: um campo cuja origem depende da CLASSE da linha (no 4111, o
            # saldoDia vem da consulta para estoque e é manual para fluxo). Cada caso
            # é uma origem própria, e todo caso precisa declarar `when` e um `from`
            # válido — assim nenhuma linha fica sem origem em silêncio, que é
            # justamente como um regulatório sai a que faltam contas obrigatórias.
            cases = spec.get("byRowClass")
            if isinstance(cases, list):
                if not cases:
                    fail(f"{doc_dir.relative_to(ROOT)}: {dataset}.{field}.byRowClass está vazio")
                for i, case in enumerate(cases):
                    if not case.get("when"):
                        fail(f"{doc_dir.relative_to(ROOT)}: {dataset}.{field}.byRowClass[{i}] sem `when`")
                    if case.get("from") not in valid:
                        fail(
                            f"{doc_dir.relative_to(ROOT)}: {dataset}.{field}.byRowClass[{i}] "
                            f"resolve por {case.get('from')!r}; use {', '.join(sorted(valid))}"
                        )
                    if case.get("from") == "parameter":
                        _check_field_parameter(f"{doc_dir.relative_to(ROOT)}: {dataset}.{field}.byRowClass[{i}]",
                                               case.get("parameter"), multiple)
                    # A MESMA precondição do caminho direto: `rowSet` só significa
                    # algo se o conjunto declarar rowSet no contrato. Aplicá-la num
                    # caminho e não no outro é o furo de sempre — a origem existe em
                    # dois lugares, a conferência tem de existir nos dois.
                    if case.get("from") == "rowSet" and not contract_row_sets.get(dataset):
                        fail(
                            f"{doc_dir.relative_to(ROOT)}: {dataset}.{field}.byRowClass[{i}] "
                            f"resolve por rowSet, mas o contrato não declara rowSet no "
                            f"conjunto '{dataset}'"
                        )

                    if "values" in case:
                        fail(
                            f"{doc_dir.relative_to(ROOT)}: {dataset}.{field}.byRowClass[{i}] "
                            f"escreve `values`; uma lista preenche as linhas de um conjunto, e um "
                            f"caso de classe responde uma linha de conjunto fechado"
                        )

                    if case.get("from") == "manual" and case.get("value") is None:
                        if not pending_reason(case):
                            fail(
                                f"{doc_dir.relative_to(ROOT)}: {dataset}.{field}.byRowClass[{i}] "
                                f"é manual sem valor e sem `pendingReason`{_reason_shape(case)}"
                            )
                        if field in required_by_dataset.get(dataset, set()):
                            pending.add(f"{dataset}.{field}")
                continue

            how = spec.get("from")
            # rowSet: o valor da linha vem do conjunto fechado que o catálogo
            # declara (contas.yaml), não da consulta — é a origem própria de um
            # documento cujo conjunto de linhas é do catálogo e não do cliente.
            if how not in valid:
                fail(
                    f"{doc_dir.relative_to(ROOT)}: {dataset}.{field} resolve por "
                    f"{how!r}; use query, constant, parameter, manual, rowSet ou byRowClass"
                )

            # Mesma conferência do caso de classe acima: a origem existe nos dois caminhos.
            if how == "parameter":
                _check_field_parameter(f"{doc_dir.relative_to(ROOT)}: {dataset}.{field}",
                                       spec.get("parameter"), multiple)

            # `rowSet` só significa algo se o CONJUNTO declarar rowSet no contrato:
            # aceitar o nome da origem sem conferir a precondição deixa o campo
            # apontando para um conjunto de linhas que não existe.
            if how == "rowSet" and not contract_row_sets.get(dataset):
                fail(
                    f"{doc_dir.relative_to(ROOT)}: {dataset}.{field} resolve por rowSet, "
                    f"mas o contrato não declara rowSet no conjunto '{dataset}'"
                )

            if "values" in spec:
                # Uma LISTA: uma linha por valor, num conjunto pendurado num singleton.
                # Pendente, ela é do cliente preencher UMA vez no mapeamento (o
                # rascunho sai com a pendência até lá) — ver o campo manual abaixo.
                lists.setdefault(dataset, []).append(field)
                _check_list(doc_dir, contract, dataset, field, spec, entry)
                continue

            # Um campo `manual` sem valor e com `pendingReason` é o que o CLIENTE
            # preenche uma vez no mapeamento — o que a fonte não tem (o ambiente de
            # destino, a situação no CRS). Não bloqueia: o motor gera o rascunho com a
            # pendência, e uma pendência obrigatória impede aprovar e baixar até o
            # cliente preencher. O que bloqueia é o `manual` dentro de `byRowClass`
            # (acima): ele não é um valor que o cliente digita uma vez, e o motor nem o
            # leva ao recomeçar da referência.
            if how == "manual" and spec.get("value") is None:
                if not pending_reason(spec):
                    fail(
                        f"{doc_dir.relative_to(ROOT)}: {dataset}.{field} é manual sem "
                        f"valor e sem `pendingReason`{_reason_shape(spec)}"
                    )
                if field in required_by_dataset.get(dataset, set()):
                    client_fills.add(f"{dataset}.{field}")

    for dataset, names in sorted(lists.items()):
        if len(names) > 1:
            fail(f"{doc_dir.relative_to(ROOT)}: {dataset} tem duas listas ({', '.join(sorted(names))}); "
                 f"nada diz qual valor de uma vai com qual da outra")

    _verdict_on_pending(doc_dir, generatable, declared_incomplete, overrides, pending, client_fills)


def _check_empty_set(doc_dir: Path, dataset: str, entry: dict, declared: dict) -> None:
    """Um conjunto que o mapeamento declara vazio: `emptyReason`, e nada mais.

    O motor não lê nem cria pendência para ele, e o arquivo sai sem nenhuma linha
    do conjunto. Recusado onde o arquivo exige linha — `nonEmpty`, um singleton,
    linhas do catálogo — e ao lado de qualquer outra chave do conjunto.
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


def _check_manual_rows(doc_dir: Path, contract: dict, dataset: str, entry: dict, bound: dict,
                       by_name: dict, raw) -> bool:
    """Um conjunto que o mapeamento preenche à mão, linha a linha (`rows`).

    O motor recusa os mesmos casos ao ler e ao planejar o mapeamento
    (readManualRows, readManualRow, refuseRowsItCannotFill). Responde se o conjunto
    é uma pendência do CLIENTE: `rows: []` com `pendingReason` num conjunto nonEmpty
    — o rascunho sai com a lacuna, que impede aprovar e baixar até o cliente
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
        if declared.get("nonEmpty") is True and not reason:
            fail(f"{where} está vazio e sem pendingReason, e '{dataset}' não pode sair vazio (nonEmpty); "
                 f"quem completa o mapeamento não tem o que fazer. Escreva as linhas, ou diga por que "
                 f"ainda não estão lá")
            return False
        return declared.get("nonEmpty") is True and bool(reason)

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
    incompletos, campos obrigatórios `manual` simples sem valor (`client_fills`): eles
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


CONDITION_OPS = {"equals", "in", "notIn", "is"}


# O que cada construção que aponta para outro lugar TEM de nomear. `via` é opcional
# em toda condição e por isso não está aqui.
REFERENCE_MEMBERS = {
    "refersTo": ("dataset", "field"),
    "equalsSumOf": ("dataset", "field"),
    "requiredWhen": ("field",),
    "forbiddenWhen": ("field",),
}


def reference_at(doc_dir: Path, where: str, field: dict, key: str) -> dict | None:
    """Lê uma construção que aponta para outro lugar: refersTo, equalsSumOf, uma
    condição.

    Todas são mapeamentos e todas eram lidas com `.get()` direto. Ausente responde
    None, que é "não declarou"; presente e malformado é RECUSA, porque o curador
    escreveu a construção e engoli-la é a seção sumir do arquivo sem nada acusar.
    """
    declared = optional_at(f"{doc_dir.relative_to(ROOT)}: {where}", field, key)
    if declared is None:
        return None

    at = f"{doc_dir.relative_to(ROOT)}: {where}.{key}"

    reference = mapping_at(at, declared, f"{key} é um mapeamento")
    if reference is None:
        return None

    # O MIOLO também, e aqui e não em cada uso: `dataset`, `field` e `via` são
    # nomes, e cada um vira busca em conjunto ou chave de dicionário logo adiante.
    # Conferir no uso seria a mesma conferência escrita seis vezes.
    #
    # Os OBRIGATÓRIOS são exigidos, e não apenas conferidos quando presentes. Um
    # `refersTo: {}` respondia mapeamento vazio, que é falso em Python, e o chamador
    # lia isso como "não declarou" e pulava a conferência inteira — o curador escreveu
    # a integridade referencial e ela não valia para nada.
    for inner in REFERENCE_MEMBERS[key]:
        if required_text(f"{at}.{inner}", reference.get(inner),
                         "aponta para um nome, escrito como texto") is None:
            return None

    for inner in ("via",):
        if inner in reference and required_text(f"{at}.{inner}", reference.get(inner),
                                                "aponta para um nome, escrito como texto") is None:
            return None

    return reference


def check_structure(doc_dir: Path, contract: dict) -> None:
    """As construções estruturais do contrato apontam para coisas que existem.

    Cada uma nasceu de uma exigência real e cada referência quebrada tem um modo de
    falha silencioso próprio: um childOf para pai errado é uma seção que o render
    nunca popula; um refersTo para campo inexistente é integridade referencial que
    ninguém confere; um equalsSumOf órfão é uma reconciliação que diz sempre sim; e
    um requiredWhen sobre campo fantasma é uma condicional que nunca dispara — o
    campo vira opcional de fato num arquivo em que era obrigatório.
    """
    datasets, _ = declared_names(contract)
    by_name = {ds["name"]: ds for ds in datasets_of(contract)}

    for ds in datasets_of(contract):
        name = ds["name"]

        parent = child_parent(ds)
        if parent is not None and parent not in datasets:
            fail(f"{doc_dir.relative_to(ROOT)}: {name} é childOf de '{parent}', que não existe")

        for field in fields_of(ds):
            fname = field["name"]

            ref = reference_at(doc_dir, f"{name}.{fname}", field, "refersTo")
            if ref:
                target = ref.get("dataset")
                if target not in datasets:
                    fail(f"{doc_dir.relative_to(ROOT)}: {name}.{fname} refersTo conjunto '{target}', que não existe")
                elif ref.get("field") not in datasets[target]:
                    fail(
                        f"{doc_dir.relative_to(ROOT)}: {name}.{fname} refersTo "
                        f"{target}.{ref.get('field')}, campo que não existe"
                    )

            sum_of = reference_at(doc_dir, f"{name}.{fname}", field, "equalsSumOf")
            if sum_of:
                target = sum_of.get("dataset")
                target_ds = by_name.get(target)
                if target_ds is None:
                    fail(f"{doc_dir.relative_to(ROOT)}: {name}.{fname} equalsSumOf conjunto '{target}', que não existe")
                else:
                    if child_parent(target_ds) != name:
                        fail(
                            f"{doc_dir.relative_to(ROOT)}: {name}.{fname} equalsSumOf "
                            f"'{target}', que não é childOf de {name} — uma soma de "
                            f"não-filhos reconcilia coisa nenhuma"
                        )
                    if sum_of.get("field") not in datasets.get(target, set()):
                        fail(
                            f"{doc_dir.relative_to(ROOT)}: {name}.{fname} equalsSumOf "
                            f"{target}.{sum_of.get('field')}, campo que não existe"
                        )

            for kind in ("requiredWhen", "forbiddenWhen"):
                cond = reference_at(doc_dir, f"{name}.{fname}", field, kind)
                if not cond:
                    continue

                ops = set(cond) & CONDITION_OPS
                if len(ops) != 1:
                    fail(
                        f"{doc_dir.relative_to(ROOT)}: {name}.{fname} {kind} precisa de "
                        f"exatamente uma condição dentre {sorted(CONDITION_OPS)}"
                    )

                via = cond.get("via")
                if via is not None:
                    via_field = next((f for f in fields_of(ds) if f["name"] == via), None)
                    # Pela mesma porta que as outras duas leituras de refersTo. Esta
                    # ficou de fora quando a porta foi criada, e a varredura não a
                    # denunciou porque fixture nenhuma usava `via` — o ramo inteiro
                    # nunca era executado por ela. A cobertura da varredura é a
                    # cobertura das fixturas.
                    ref = reference_at(doc_dir, f"{name}.{via}", via_field or {}, "refersTo")
                    if ref is None:
                        fail(
                            f"{doc_dir.relative_to(ROOT)}: {name}.{fname} {kind} usa "
                            f"via '{via}', que não é um campo com refersTo deste conjunto"
                        )
                    elif cond.get("field") not in datasets.get(ref.get("dataset"), set()):
                        fail(
                            f"{doc_dir.relative_to(ROOT)}: {name}.{fname} {kind} via "
                            f"{via} aponta para {ref.get('dataset')}.{cond.get('field')}, "
                            f"campo que não existe"
                        )
                elif cond.get("field") not in datasets[name]:
                    fail(
                        f"{doc_dir.relative_to(ROOT)}: {name}.{fname} {kind} condiciona "
                        f"em '{cond.get('field')}', campo que este conjunto não declara"
                    )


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
QUERY_VALUE_OPERATOR = "in"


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

    for measure in aggregate.get("measures") or []:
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


def _check_parameter_values(doc_dir: Path, qname: str, filters: object) -> None:
    """Um valor de filtro lido de um parâmetro: um só, e a ponta certa do período."""
    if not isinstance(filters, list):
        return

    edges = {"start": "gte", "end": "lt"}
    for condition in filters:
        if not isinstance(condition, dict):
            continue
        values = condition.get("values")
        if not isinstance(values, list):
            continue
        references = [v for v in values if isinstance(v, dict)]
        if not references:
            continue
        if any(is_query_value(v) for v in references):
            continue  # _check_filter_values confere o valor de consulta, em todo caminho

        where = f"{doc_dir.relative_to(ROOT)}: filtro '{condition.get('field')}' de '{qname}'"
        if len(values) != 1:
            fail(f"{where}: lê um parâmetro e outros valores; uma condição lê valores escritos ou um parâmetro")
            continue

        reference = references[0]
        if set(reference) - PARAMETER_VALUE_KEYS or not isinstance(reference.get("parameter"), str):
            fail(f"{where}: um valor de parâmetro é parameter, e opcionalmente at, of e calendar")
            continue

        at = reference.get("at")
        if at is None:
            if "of" in reference or "calendar" in reference:
                fail(f"{where}: descreve um período sem dizer a ponta (`at`)")
            continue
        if not isinstance(at, str) or at not in edges:
            fail(f"{where}: at é {at!r}; um período tem start e end")
        elif condition.get("operator") != edges[at]:
            fail(f"{where}: compara o {at} do período com {condition.get('operator')!r}; use {edges[at]!r}")
        if reference.get("of") not in (None, "day", "month", "year"):
            fail(f"{where}: of é {reference.get('of')!r}; um período é day, month ou year")
        if reference.get("calendar") not in (None, "business"):
            fail(f"{where}: calendar é {reference.get('calendar')!r}; o calendário publicado é business")


def _check_span_edges(doc_dir: Path, contract: dict, binding: dict) -> None:
    """Um filtro não corta pela ponta (`at`) de um parâmetro que declara `span`.

    As pontas são cortadas por dia, mês ou ano; o período de N meses que o `span`
    declara não é nenhuma delas, então a leitura delimitaria um período diferente
    do que o leiaute imprime. O motor recusa o binding nos mesmos casos
    (refuseUnresolvableParameters), em filters e em having, a qualquer profundidade
    de anyOf e allOf.
    """
    spans = span_parameters(contract)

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
                if not isinstance(value, dict) or not value.get("at"):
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
        if condition.get("operator") != QUERY_VALUE_OPERATOR:
            fail(f"{where}: lê os valores de uma consulta com {condition.get('operator')!r}; "
                 f"só {QUERY_VALUE_OPERATOR} lê um conjunto")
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

    names = [q["name"] for q in query_list(binding) if q.get("name")]

    for duplicate in {n for n in names if names.count(n) > 1}:
        fail(f"{doc_dir.relative_to(ROOT)}: consulta '{duplicate}' declarada duas vezes")

    known = set(names)

    # Ciclo em `from`: produced_columns o detecta e responde "não sei", que
    # esconderia um binding quebrado atrás de uma conferência que se cala. Uma
    # varredura só, FORA do laço: dentro dele o mapa era reconstruído por consulta e
    # um ciclo de k consultas saía reportado k vezes, uma por rotação da cadeia.
    by_name = {q["name"]: q for q in query_list(binding) if q.get("name")}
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

    # Este laço lê a lista CRUA de propósito: query_list() já exclui a consulta com
    # join malformado, e quem tem de DENUNCIAR essa forma não pode recebê-la
    # filtrada. A porta serve aos consumidores; o guardião olha o que entra.
    for query in raw_queries:
        if not isinstance(query, dict):
            continue

        qname = query.get("name", "<sem nome>")

        base = query.get("from")
        if base is not None and base not in known:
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

        _check_removed_grammar(doc_dir, qname, query)
        _check_computes(doc_dir, qname, query)
        _check_parameter_values(doc_dir, qname, query.get("filters"))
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
        entry = bound.get(name)
        if entry is None:
            continue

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

        for parent_field in parent_match:
            if parent_field not in declared.get(parent, set()):
                fail(
                    f"{doc_dir.relative_to(ROOT)}: {name}.parentMatch aninha por "
                    f"'{parent_field}', que o conjunto pai {parent} não declara"
                )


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


def own_columns(query: dict, queries: dict[str, dict]) -> set[str] | None:
    """As colunas que uma consulta tem ANTES dos juntes: o que um valor de consulta lê.

    O motor resolve o conjunto de um `{query, column}` quando lê as consultas, e só
    depois junta as linhas; a coluna que a origem recebe de uma parceira de junte
    ainda não existe ali, e o `in` sairia vazio. Por isso não é produced_columns,
    que soma as parceiras.

    Como o motor (ownOutputs): segue a cadeia de `from` até a consulta que seleciona
    (`select`) ou agrega, somando as derivadas do caminho. Agregada: groupBy e medidas;
    com `select`: as colunas selecionadas. Colunas de `compute` não entram por conta
    própria: o motor só as entrega se o `select` as nomeia. Sem `select` nem agregação
    na cadeia o esquema é o da tabela, que este repositório não conhece; forma
    malformada também: None, "não confira" (a forma é recusada onde é conferida).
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
            return {g for g in group if isinstance(g, str)} | measures | names | derived

        # O `select` fecha o que a consulta entrega antes das derivadas dela: as que
        # contam são as das consultas de cima, que compõem sobre esta (resolveSelected).
        select = cursor.get("select")
        if isinstance(select, list) and select:
            return {c for c in select if isinstance(c, str)} | derived

        derived |= names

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

    derived = {d["as"] for d in query.get("derive") or [] if d.get("as")}

    aggregate = _aggregation(query)
    if aggregate:
        columns = set(aggregate.get("groupBy") or [])
        columns |= {m["as"] for m in aggregate.get("measures") or [] if m.get("as")}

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

    return base | derived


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
    queries = {q["name"]: q for q in query_list(binding) if q.get("name")}

    for name, query in queries.items():
        base_name = query.get("from")
        available = (
            produced_columns(queries[base_name], queries)
            if base_name in queries
            else None
        )

        if available is not None:
            aggregate = query.get("aggregate", {}) or {}
            used = set(aggregate.get("groupBy", []) or [])
            used |= {m["of"] for m in aggregate.get("measures", []) or [] if m.get("of")}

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

    for name, entry in (binding.get("datasets") or {}).items():
        if not isinstance(entry, dict):
            continue

        raw_from = entry.get("from")
        if not isinstance(raw_from, dict):
            continue

        own = raw_from.get("query")
        if own not in queries:
            continue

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

        for f in (entry.get("fields") or {}).values():
            if not isinstance(f, dict):
                continue

            _read(f)

            for case in f.get("byRowClass") or []:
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
                delivered[by] = produced if produced is not None else None

            if delivered[by] is None or column in delivered[by]:
                continue

            fail(
                f"{doc_dir.relative_to(ROOT)}: conjunto '{name}' mapeia a coluna "
                f"'{column}', que a consulta '{by}' não entrega"
            )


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
    filing = contract.get("filing")
    split_set = filing.get("splitBy") if isinstance(filing, dict) else None
    for ds in datasets_of(contract):
        name = ds.get("name", "<sem nome>")
        for field in fields_of(ds):
            _check_field_shape(doc_dir, name, field)
        _check_derivations(doc_dir, name, ds)
        _check_generated_set(doc_dir, name, ds, split_set)
        _check_not_after(doc_dir, name, ds)

    # O instante gerado é lido no fuso do documento; sem ele o motor recusa o contrato.
    metadata = contract.get("metadata")
    if not (isinstance(metadata, dict) and metadata.get("timezone")):
        for ds in datasets_of(contract):
            for f in fields_of(ds):
                if f.get("generate") == "instantSequence":
                    fail(f"{doc_dir.relative_to(ROOT)}: {ds.get('name')}.{f.get('name')}.generate é instantSequence, "
                         f"que se lê no fuso do documento; declare metadata.timezone")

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


def _check_generated_set(doc_dir: Path, dataset: str, ds: dict, split_set: object = None) -> None:
    """Um campo gerado mora num conjunto de UMA linha, ou no conjunto cuja linha é entregue à parte
    (`splitBy`): o motor gera um valor por entrega."""
    if ds.get("grain") == "singleton" and ds.get("childOf") is None:
        return
    if split_set is not None and ds.get("name") == split_set:
        return
    for field in fields_of(ds):
        if isinstance(field, dict) and field.get("generate") is not None:
            fail(
                f"{doc_dir.relative_to(ROOT)}: {dataset}.{field.get('name')}.generate está num conjunto "
                f"que não é singleton nem o conjunto de `splitBy`; o motor gera um valor por entrega, então o "
                f"campo gerado mora num conjunto de uma linha ou no que se entrega linha a linha"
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


def _check_field_shape(doc_dir: Path, dataset: str, field: dict) -> None:
    where = f"{doc_dir.relative_to(ROOT)}: {dataset}.{field.get('name', '<sem nome>')}"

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

    _check_pattern(f"{where}.format.pattern", optional_at(f"{where}.format", fmt, "pattern"))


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
        _check_non_empty(doc_dir, ds, name,
                         {d["name"]: d for d in datasets_of(contract)
                          if isinstance(d, dict) and isinstance(d.get("name"), str)})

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
FILING_KEYS = {"period", "remittance", "approve", "allowEmpty", "splitBy", "eventId", "excludes", "fileName"}
EVENT_ID_KEYS = {"field", "prefix"}
EXCLUDES_KEYS = {"parameter", "documents"}
# `filing.fileName`: o tamanho máximo do nome, em bytes, e o que um valor de parâmetro tem de
# ser para entrar nele (pkg/reporter/contract/filing_file_name.go, maxFileNameBytes e
# safeFileNamePiece).
FILE_NAME_MAX_BYTES = 200
FILE_NAME_PIECE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")
# Um caractere do texto de `fileName`, fora dos marcadores (isFileNameRune).
FILE_NAME_CHAR = re.compile(r"[A-Za-z0-9._-]")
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
                        "eventId, excludes e fileName")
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

    split_by = _read_split_by(where, filing)
    metadata = contract.get("metadata") if isinstance(contract.get("metadata"), dict) else {}
    _check_split_set(where, contract, filing, params, split_by)
    _check_file_name(where, filing, params, metadata.get("output"), split_by)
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

    at = f"{where}.fileName"
    if not isinstance(template, str):
        fail(f"{at} é {template!r}, que não é texto; é o nome com que o arquivo é entregue, como "
             "{caso}_CONTAS.txt")
        return
    if not template:
        fail(f"{at} está vazio; é o nome com que o arquivo é entregue, como {{caso}}_CONTAS.txt")
        return

    size = len(template.encode("utf-8"))
    if size > FILE_NAME_MAX_BYTES:
        fail(f"{at} tem {size} bytes; um nome de arquivo tem no máximo {FILE_NAME_MAX_BYTES}")
        return

    parts, problem = _parse_file_name(template)
    if problem:
        fail(f"{at} é {template!r}, e {problem}")
        return

    problem = _file_name_marker_refusal(at, parts, params)
    if problem:
        fail(problem)
        return

    if template[0] in ".-":
        fail(f"{at} é {template!r}, e começa com {template[0]!r}; um nome de arquivo começa com letra, "
             "algarismo, '_' ou um marcador")
        return

    if isinstance(output, str) and output:
        extension = "." + output.lower()
        if not template.lower().endswith(extension):
            fail(f"{at} é {template!r}, que não termina em {extension!r}; o arquivo é entregue no formato "
                 f"de metadata.output ({output!r}), e o nome termina nessa extensão")
            return

    if split_by is not None:
        fail(f"{at} num documento dividido por {split_by!r}; a entrega dividida sai em um arquivo por linha "
             "do conjunto, e um nome só não os distingue")

CONSOLIDATION_KEYS = {"key", "whenKeyRepeats", "columns"}
CONSOLIDATION_MODES = {"combine", "refuse"}
CONSOLIDATION_RULES = {"sum", "equal", "first"}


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


RULE_KEYS = {"id", "severity", "appliesTo", "message", "where", "transform", "check"}
TRANSFORM_KINDS = {"negateWhen"}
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

    for rule in rules_of(contract):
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
