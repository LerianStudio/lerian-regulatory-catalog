#!/usr/bin/env python3
# Copyright (c) 2026 Lerian Studio Ltd.
# Use of this source code is governed by the Elastic License 2.0
# that can be found in the LICENSE file.
"""O que os documentos do SIMBA (br/bcb/simba/<arquivo>/) têm de ter em comum.

Os cinco arquivos de um caso são gerados um a um, cada um pelo seu binding, e o
órgão os cruza (as contas do CONTAS são as do TITULARES e do EXTRATO). Duas
conferências que o validador, documento a documento, não faz:

  * a mesma consulta tem o mesmo texto em todo binding do SIMBA que a declara — a
    `contas_do_caso` reescrita num deles, com um filtro a menos, faz um arquivo falar
    de outras contas sem erro nenhum;
  * o conjunto `lancamentos` do EXTRATO e o do ORIGEM-DESTINO têm o mesmo grão, e todo
    campo do ORIGEM-DESTINO existe no EXTRATO com o mesmo tipo — os dois numeram os
    lançamentos igual (o campo 2 do ORIGEM-DESTINO é o campo 1 do EXTRATO);
  * todo cenário de gabarito do SIMBA (tools/homologation/simba/<cenário>/) traz o
    `mutants.json`: o teste do motor que lê os cenários pula as quebras quando o
    arquivo falta, e o gabarito passaria sem provar que pega alguma coisa;
  * toda consulta de lançamentos ou de saldo do razão deixa de fora as reservas e
    liberações do Midaz (ON_HOLD, RELEASE): a transferência que passou por reserva sai uma
    vez só, e o saldo não conta a reserva como débito;
  * as consultas que viram linha mantêm a operação de valor zero (o Midaz grava 0,00 na
    parte do disponível de um saque inteiro no cheque especial, e é ela que traz o saldo
    real da conta);
  * as somas de saldo do CONTAS contam a chave de sistema overdraft, onde o Midaz grava a
    parte de um saque tirada do cheque especial: sem ela, a conta nunca sai devedora;
  * toda consulta alcança o parâmetro `documentos`, direto ou pela cadeia de valores
    de consulta e de `from` — sem isso, uma lista opcional ausente (`contas`) deixa uma
    consulta ler todas as contas da instituição. A exceção é a que lê a própria
    instituição (a organização do Midaz), que não é dado de cliente;
  * o TITULARES escreve o nome do país (campo 15) pela tabela de países da Receita, e
    as duas consultas de titular traduzem o código ISO com o mesmo `case`, igual à
    tabela, em maiúscula e em minúscula (`br` é o Brasil, não o exterior); sigla de UF ou país sem tradução viram um marcador ("00", "-"), não uma
    recusa, porque quem mora no exterior não tem UF nossa e quem não tem país mora no
    Brasil;
  * o contrato do TITULARES recusa, nos dois conjuntos de titular, quem mora no Brasil
    sem UF da tabela (a IN só dá o 00 para o exterior) e o país informado que a tabela
    não tem;
  * o AGENCIAS, o CONTAS e o TITULARES não saem sem conta nenhuma (`nonEmpty` no conjunto
    das contas do caso: o investigado sem conta é respondido pelo atendimento, sem
    arquivo), e o EXTRATO e o ORIGEM-DESTINO não declaram isso, porque conta sem
    lançamento no período os deixa sem linha: eles declaram `filing.allowEmpty`, e o
    arquivo vazio é gerado e entregue;
  * o tipo de conta do pagador da TED recebida (ORIGEM-DESTINO campo 8) só vira código
    da IN onde o domínio TpCt do STR e a IN casam ao pé da letra (CC 1, PP 2, CI 3); os
    outros valores do domínio ficam com o próprio código, e o resto vira "-" (a TED enviada
    traduz no template, porque o tipo dela vem de um subcaminho JSON); no Pix lerian,
    pelo domínio do SPI (CACC 1, SVGS 2); no TED Lerian, pelo tipo que o plugin aceita (CACC 1,
    SVGS 2; SLRY e TRAN com o próprio código; na recebida o CACC também, porque o plugin grava
    CC, CD e CG do STR como CACC); no Pix JD, o código do fornecedor nunca vira
    código da IN;
  * nenhum `case` de fonte Postgres lê um subcaminho JSON (`a.b`): o motor o recusa na
    carga, e o documento inteiro deixaria de gerar;
  * o manual do TITULARES traz, na seção da receita, a receita dos campos 10 e 11 lidos de
    uma base do cliente (a consulta `documentos_banco` e a junção pelo documento com
    `normalize: alphanumeric`), que não entra no binding de exemplo porque lê a base inteira,
    e cada bloco yaml da seção é o texto que o cenário de gabarito da receita roda, com o recuo
    de cada linha contado a partir da primeira do bloco; a seção diz também que a fonte e a
    tabela da base entram no escopo da instituição (RPT-0181 sem isso) e como ele se edita;
  * a seção da receita no manual do TITULARES existe e nunca diz "só dígitos" (nem "só os
    dígitos", "somente números", "apenas algarismos" sem as letras): o CNPJ alfanumérico tem
    letras, e a chave da receita as aceita;
  * todo contrato do SIMBA declara o nome da entrega em `filing.fileName`, `{caso}_<ARQUIVO>.txt`:
    o memorando de leiaute do MPF fixa o prefixo do número do caso e a forma
    `999-XXX-999999-99_arquivo.txt` (MI 001 - ASSPA/PGR v2.2, item 1.5, b; o formato escreve
    `.txt`, os exemplos dele, `.TXT`); o arquivo em maiúsculas, ORIGEM_DESTINO com sublinhado, é
    escolha do catálogo. O arquivo baixado já sai com o nome que o órgão recebe;
  * nenhum binding de exemplo lê a metadata pelo nome antigo, `midaz_metadata`: a fonte é
    `midaz_transaction_mongodb`, o nome que o Reporter dá ao grant;
  * o binding de referência lê a stack Lerian: o Pix pelo `spi` (nunca pelo nome antigo,
    `pix_lerian`), a TED do ORIGEM-DESTINO pelo `plugin-br-ted-lerian`, e nenhuma fonte JD; o
    `binding.jd.example.yaml` do EXTRATO e do ORIGEM-DESTINO lê o Pix JD (`pix_jd`) e a TED via
    JD (`bank_transfer`), e nenhuma fonte da stack Lerian;
  * a receita JD do IMPLANTACAO.md, aplicada ao binding de referência (entram as consultas e os
    conjuntos JD do exemplo, os conjuntos do Pix Lerian e do TED Lerian ficam vazios e as
    consultas do `spi` e do `plugin-br-ted-lerian` saem), dá exatamente o
    `binding.jd.example.yaml`: uma consulta do Midaz mudada só num dos dois é pega;
  * as conferências de estrutura (mesmo texto, contas do caso, cotitular, investigados,
    reservas, valor zero, `case` em Postgres, nome da metadata, fontes e tabelas do manual)
    valem para os dois bindings que um cliente roda: o de referência e o da receita JD;
  * a seção "Fontes de dados" de cada manual cita, entre crases, toda fonte que o binding de
    exemplo lê;
  * o item de cada fonte, nessa seção, cita as tabelas (no MongoDB, as coleções) que o binding
    lê dela;
  * o IMPLANTACAO.md e os manuais do EXTRATO e do ORIGEM-DESTINO trazem o passo de adoção:
    trocar `midaz_metadata` por `midaz_transaction_mongodb` em `metadados_transacao` e
    `taxas_lancamento`, que a adoção não troca no mapeamento gravado;
  * o checklist "Antes de assinar os arquivos" do IMPLANTACAO.md e a seção "Fontes de dados"
    de cada manual dizem que toda tabela lida, inclusive por junção, entra no escopo da
    instituição (RPT-0181 sem isso; no CRM, filtrada por `organization_id`).

Só a biblioteca padrão e o pyyaml do validador:

    python3 tools/test_simba.py
"""

from __future__ import annotations

import copy
import datetime
import json
import shutil
import tempfile
import unittest
from pathlib import Path

import yaml

import tabelas_receita

ROOT = Path(__file__).resolve().parent.parent
FAMILY = Path("br") / "bcb" / "simba"
# A consulta que fixa as contas de um caso: todo documento a declara.
CASE_ACCOUNTS = "contas_do_caso"
# As contas em que o investigado é cotitular: toda consulta que lê as contas do caso lê as duas.
COHOLDER_ACCOUNTS = "contas_cotitular"
# O parâmetro que nomeia os investigados: toda consulta de cliente chega nele.
INVESTIGATED = "documentos"
# Quem lê a própria instituição não lê cliente: fica fora da conferência acima.
INSTITUTION_SOURCES = {("midaz_onboarding", "organization")}


def bindings(root: Path) -> dict[str, dict]:
    """O binding de exemplo de cada documento do SIMBA, pelo nome da pasta."""
    found = {}
    for path in sorted((root / FAMILY).glob("*/binding.example.yaml")):
        found[path.parent.name] = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return found


# O binding de referência lê a stack Lerian; a instituição que liquida o Pix pelo Pix JD e a TED
# pelo plugin de TED da JD aplica, no EXTRATO e no ORIGEM-DESTINO, o binding da receita JD.
JD_EXAMPLE = "binding.jd.example.yaml"
REFERENCE_STACK, JD_STACK = "referência", "receita JD"
# O Pix Lerian é a fonte `spi` (o nome antigo, `pix_lerian`, não existe mais); o Pix JD e a TED via
# JD são `pix_jd` e `bank_transfer`, só no binding da receita JD.
LERIAN_PIX_SOURCES = {"spi"}
# A TED da stack Lerian é o TED Lerian, fonte `plugin-br-ted-lerian`; só o ORIGEM-DESTINO lê TED.
LERIAN_TED_SOURCES = {"plugin-br-ted-lerian"}
# As fontes da stack Lerian que a receita JD tira do binding de referência.
LERIAN_SOURCES = LERIAN_PIX_SOURCES | LERIAN_TED_SOURCES
OLD_PIX_SOURCE = "pix_lerian"
JD_SOURCES = {"pix_jd", "bank_transfer"}


def jd_bindings(root: Path) -> dict[str, dict]:
    """O binding da receita JD de cada documento do SIMBA que o tem, pelo nome da pasta."""
    found = {}
    for path in sorted((root / FAMILY).glob(f"*/{JD_EXAMPLE}")):
        found[path.parent.name] = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return found


def binding_stacks(root: Path) -> dict[str, dict[str, dict]]:
    """Os bindings que um cliente roda: o de referência e o da receita JD, em que o EXTRATO e o
    ORIGEM-DESTINO são o binding.jd.example.yaml (os outros documentos não leem Pix nem TED)."""
    reference = bindings(root)
    return {REFERENCE_STACK: reference, JD_STACK: {**reference, **jd_bindings(root)}}


ENTRIES = "lancamentos"
GOLDEN = Path("tools") / "homologation" / "simba"
LEDGER = ("midaz_transaction", "operation")
HOLD_TYPES = {"ON_HOLD", "RELEASE"}
# Lida pelo id de uma entrada que já passou pelo filtro: não lista nem soma nada.
LOOKUP_QUERIES = {"lancamentos_descricao"}
# As consultas que viram linha do EXTRATO e do ORIGEM-DESTINO: a operação de 0,00 que o
# Midaz grava quando a parte do disponível de um saque no cheque especial é zero fica nelas;
# é ela que traz o saldo real da conta.
ENTRY_QUERIES = {"lancamentos_dados", "pernas_lancamento"}
# As somas de saldo do CONTAS.
BALANCE_QUERIES = {"saldo_inicial_caso", "saldo_final_caso", "saldo_inicial_contraparte", "saldo_final_contraparte"}


def _filters(query: dict) -> list[dict]:
    return [c for c in query.get("filters") or [] if isinstance(c, dict)]


def holds_not_excluded(found: dict[str, dict]) -> list[str]:
    """As consultas do razão que listam ou somam sem tirar as reservas e liberações."""
    problems = []
    for document, binding in found.items():
        for name, query in queries_of(binding).items():
            if (query.get("dataSource"), query.get("table")) != LEDGER or name in LOOKUP_QUERIES:
                continue
            if not any(c.get("field") == "type" and c.get("operator") == "nin" and HOLD_TYPES <= set(c.get("values") or [])
                       for c in _filters(query)):
                problems.append(f"{document}: a consulta '{name}' não tira ON_HOLD e RELEASE")
    return problems


def zero_entries_dropped(found: dict[str, dict]) -> list[str]:
    """As consultas de linha que filtram pelo valor, e perderiam a operação de 0,00."""
    problems = []
    for document, binding in found.items():
        for name, query in queries_of(binding).items():
            if name in ENTRY_QUERIES and any(c.get("field") == "amount" for c in _filters(query)):
                problems.append(f"{document}: a consulta '{name}' filtra o valor e perde a operação de 0,00")
    return problems


def overdraft_left_out(found: dict[str, dict]) -> list[str]:
    """As somas de saldo do CONTAS que deixam de fora a chave overdraft."""
    queries = queries_of(found.get("contas", {}))
    problems = [f"contas: a soma '{name}' não existe" for name in sorted(BALANCE_QUERIES - set(queries))]
    for name in sorted(BALANCE_QUERIES & set(queries)):
        if any(c.get("field") == "balance_key" for c in _filters(queries[name])):
            problems.append(f"contas: a soma '{name}' filtra a chave de saldo; a chave overdraft entra no saldo")
    return problems


HOLDER_QUERIES = ("cadastro_titulares", "cadastro_contraparte", "cadastro_partes", "cadastro_partes_contraparte")
HOLDER_SETS = ("titulares", "titulares_contraparte", "cadastro_partes", "cadastro_partes_contraparte")
# A data em que o binding leu as linhas vigentes da tabela de países (o comentário dele diz).
COUNTRIES_READ_ON = datetime.date(2026, 11, 19)
NO_UF, NO_COUNTRY = "00", "-"
# UF (sigla) -> código IBGE, a tabela do catálogo de onde o bloco de UF dos bindings é copiado.
UF_TABLE = ROOT / "br" / "bcb" / "simba" / "tabelas" / "uf-ibge.yaml"
LETTERS = [chr(c) for c in range(ord("A"), ord("Z") + 1)] + [chr(c) for c in range(ord("a"), ord("z") + 1)]
# A tabela de códigos que a regra uf-do-brasil consulta (equalsLookup), publicada pelo contrato.
UF_CODES_TABLE = ROOT / "br" / "bcb" / "simba" / "titulares" / "codigos-uf.yaml"
UF_RAW = {"column": "addresses.primary.state"}


def _compute(query: dict, name: str) -> dict:
    return next((c for c in query.get("compute") or [] if isinstance(c, dict) and c.get("as") == name), {})


def country_names_mismatch(found: dict[str, dict]) -> list[str]:
    """Onde as consultas de titular deixam de traduzir país e UF como a tabela e o contrato esperam."""
    # O motor compara o texto como está: o código vem nas duas grafias (BR e br).
    expected = {spelled: {"constant": name} for code, name in
                tabelas_receita.load("paises.txt", COUNTRIES_READ_ON).items() for spelled in (code, code.lower())}
    # A sigla vem nas duas grafias (SP e sp), como o país: o motor compara o texto como está.
    ufs = {spelled: {"constant": code} for sigla, code in yaml.safe_load(UF_TABLE.read_text(encoding="utf-8")).items()
           for spelled in (sigla, sigla.lower())}
    queries = queries_of(found.get("titulares", {}))
    problems = []
    for name in HOLDER_QUERIES:
        if name not in queries:
            problems.append(f"titulares: a consulta '{name}' não existe")
            continue
        country = _compute(queries[name], "nome_pais").get("case") or {}
        if country.get("column") != "addresses.primary.country":
            problems.append(f"titulares: '{name}' não traduz addresses.primary.country em nome_pais")
        when = country.get("when") or {}
        for code in sorted(set(expected) ^ set(when)):
            problems.append(f"titulares: '{name}' traduz o país {code!r}, que a tabela da Receita "
                            + ("não tem" if code in when else "tem e a consulta não"))
        for code in sorted(set(expected) & set(when)):
            if when[code] != expected[code]:
                problems.append(f"titulares: '{name}' escreve {when[code]} para {code}, e a tabela, {expected[code]}")
        if country.get("otherwise") != {"constant": NO_COUNTRY}:
            problems.append(f"titulares: '{name}' não marca o país sem tradução com {NO_COUNTRY!r}")
        uf = _compute(queries[name], "codigo_uf").get("case") or {}
        # Fora da tabela, a sigla crua: a regra separa a inválida (recusa) da ausente (nula, campo 14 em branco).
        if uf.get("otherwise") != UF_RAW:
            problems.append(f"titulares: '{name}' não marca a UF sem tradução com a sigla crua")
        if uf.get("column") != "addresses.primary.state":
            problems.append(f"titulares: '{name}' não traduz addresses.primary.state em codigo_uf")
        uf_when = uf.get("when") or {}
        for code in sorted(set(ufs) ^ set(uf_when)):
            problems.append(f"titulares: '{name}' traduz a UF {code!r}, que a tabela do IBGE "
                            + ("não tem" if code in uf_when else "tem e a consulta não"))
        for code in sorted(set(ufs) & set(uf_when)):
            if uf_when[code] != ufs[code]:
                problems.append(f"titulares: '{name}' escreve {uf_when[code]} para a UF {code}, e a tabela, {ufs[code]}")
    return problems


def domicile_rules_missing(found: dict[str, dict]) -> list[str]:
    """Os conjuntos de titular sem as recusas da UF de quem mora no Brasil e do país fora da tabela."""
    rules = [r for r in found.get("titulares", {}).get("rules") or [] if isinstance(r, dict)]

    def has(target: str, where: dict, field: str, values: list[str]) -> bool:
        return any(r.get("appliesTo") == target and r.get("severity") == "error"
                   and r.get("where") == where
                   and (r.get("check") or {}).get("notStartsWith") == {"field": field, "values": values}
                   for r in rules)

    problems = []
    for target in HOLDER_SETS:
        if not any(r.get("appliesTo") == target and r.get("severity") == "error"
                   and r.get("where") == {"field": "nomePais", "in": ["Brasil", NO_COUNTRY]}
                   and (r.get("check") or {}).get("equalsLookup") == {"field": "codigoUf", "table": "codigos-uf",
                                                                     "key": "codigoUf"} for r in rules):
            problems.append(f"titulares: '{target}' não recusa quem mora no Brasil com a sigla de UF fora da tabela")
        if not has(target, {"field": "nomePais", "equals": NO_COUNTRY}, "pais", LETTERS):
            problems.append(f"titulares: '{target}' não recusa o país informado que a tabela não tem")
    return problems


def uf_codes_off() -> list[str]:
    """A tabela de códigos da regra uf-do-brasil traz os 27 códigos da tabela de UF, cada um apontando para si."""
    table = (yaml.safe_load(UF_CODES_TABLE.read_text(encoding="utf-8")) or {}).get("byPrefix") or {}
    codes = {str(v) for v in yaml.safe_load(UF_TABLE.read_text(encoding="utf-8")).values()}
    problems = [f"titulares: codigos-uf.yaml não tem o código {c} da tabela de UF" for c in sorted(codes - set(table))]
    problems += [f"titulares: codigos-uf.yaml tem {k}, que a tabela de UF não tem" for k in sorted(set(table) - codes)]
    problems += [f"titulares: codigos-uf.yaml aponta {k} para {v}" for k, v in sorted(table.items()) if str(v) != str(k)]
    return problems


# O que codigo_uf entrega para quem mora no Brasil e a regra precisa RECUSAR: sigla fora da tabela
# (crua), com espaço, pontuação, só pontuação, não ASCII, minúscula, e o "00" de um binding da 1.0.1;
# e o que ela deixa PASSAR: um código da tabela e o vazio da sigla ausente.
UF_REFUSED = ["XX", "sp", " SP", "(SP)", "-SP", "S P", "1X", "-", "...", "ＳＰ", "00", "35A"]
UF_PASSES = ["35", "53", ""]


def _equals_lookup(table: dict, value: str) -> bool:
    """O equalsLookup do motor (reporter pkg/reporter/contract/rules.go, checkLookup): vazio não é conferido; a
    chave é procurada pelo prefixo mais longo (match: longestPrefix) e o valor tem de ser o que a tabela publica."""
    if value == "":
        return True
    keys = [k for k in table if value.startswith(k)]
    return bool(keys) and value == str(table[max(keys, key=len)])


def uf_rule_lets_through(found: dict[str, dict]) -> list[str]:
    """Roda a regra uf-do-brasil de cada conjunto de titular, com a tabela publicada, contra valores reais."""
    contract = found.get("titulares", {})
    tables = {t.get("name"): t for t in contract.get("tables") or [] if isinstance(t, dict)}
    problems = []
    for target in HOLDER_SETS:
        rule = next((r for r in contract.get("rules") or [] if isinstance(r, dict) and r.get("appliesTo") == target
                     and (r.get("where") or {}).get("in")), None)
        lookup = ((rule or {}).get("check") or {}).get("equalsLookup") or {}
        spec = tables.get(lookup.get("table"))
        if not spec:
            problems.append(f"titulares: '{target}' não confere a UF numa tabela publicada")
            continue
        table = {str(k): str(v) for k, v in ((yaml.safe_load((UF_CODES_TABLE.parent / spec["from"]).read_text(
            encoding="utf-8")) or {}).get("byPrefix") or {}).items()}
        problems += [f"titulares: '{target}' deixa passar a sigla {raw!r}" for raw in UF_REFUSED
                     if _equals_lookup(table, raw)]
        problems += [f"titulares: '{target}' recusa {raw!r}" for raw in UF_PASSES if not _equals_lookup(table, raw)]
    return problems


# O conjunto das contas do caso de cada arquivo que não sai sem conta nenhuma.
CASE_SETS = {"agencias": "agencias_do_caso", "contas": "contas_investigadas", "titulares": "titulares"}
MOVEMENT_DOCUMENTS = ("extrato", "origem-destino")


def empty_case_rules_off(found: dict[str, dict]) -> list[str]:
    """Onde o `nonEmpty` dos conjuntos de contas do caso falta, ou aparece no EXTRATO e no ORIGEM-DESTINO."""
    def sets(document: str) -> dict[str, dict]:
        return {d.get("name"): d for d in found.get(document, {}).get("datasets") or [] if isinstance(d, dict)}

    problems = [f"{document}: '{name}' não é nonEmpty; sem conta nenhuma o arquivo sairia vazio"
                for document, name in sorted(CASE_SETS.items()) if sets(document).get(name, {}).get("nonEmpty") is not True]
    problems += [f"{document}: '{name}' é nonEmpty; conta sem lançamento no período deixa o arquivo sem linha"
                 for document in MOVEMENT_DOCUMENTS for name, d in sorted(sets(document).items()) if d.get("nonEmpty")]

    def allows_empty(document: str) -> bool:
        return ((found.get(document, {}).get("filing") or {}).get("allowEmpty")) is True

    problems += [f"{document}: não declara filing.allowEmpty; sem lançamento no caso o arquivo vazio seria recusado"
                 for document in MOVEMENT_DOCUMENTS if not allows_empty(document)]
    problems += [f"{document}: declara filing.allowEmpty; sem conta nenhuma ele não sai (nonEmpty)"
                 for document in sorted(CASE_SETS) if allows_empty(document)]
    return problems


# TpCt do STR -> código do campo 8 do ORIGEM-DESTINO (IN :209), só os casamentos literais;
# o domínio sem código na IN fica com o próprio código, para o motivo no campo 18.
TED_ACCOUNT_TYPES = {"CACC": "1", "SVGS": "2", "PP": "2", "CI": "3", "CPAY": "CPAY", "PG": "CPAY", "PAYMENT": "CPAY",
                     "TRAN": "CPAY", "4": "CPAY", "CD": "CD", "CG": "CG", "SLRY": "SLRY"}
# A TED enviada traduz no template: o tipo vem de um subcaminho JSONB, e o motor não aceita
# `case` sobre ele (ver plain_computes_off).
TED_ACCOUNT_QUERIES = {"ted_recebidas": ("sender_account_type", "tipo_conta_pagador")}
# As fontes Postgres do SIMBA: nelas o motor só aceita `case` sobre coluna da tabela ou trazida
# por join, nunca sobre um subcaminho (`a.b`) de uma coluna JSON. As fontes Mongo (CRM,
# metadata do Midaz) aceitam o caminho do documento. As da stack Lerian (Midaz, `spi` do Pix
# Lerian, `plugin-br-ted-lerian` da TED Lerian) e as da receita JD (`pix_jd`, `bank_transfer`).
POSTGRES_SOURCES = {"midaz_onboarding", "midaz_transaction", "spi", "plugin-br-ted-lerian", "pix_jd", "bank_transfer"}


# Domínio do tipo de conta do SPI -> código do campo 8, só os casamentos literais.
PIX_LERIAN_ACCOUNT_TYPES = {"CACC": "1", "SVGS": "2", "TRAN": "TRAN", "SLRY": "SLRY", "OTHR": "OTHR"}
# O tpConta da JDPI (ListaAPIs 5.5.0) tem as descrições do domínio do SPI: 0 e 2 viram 1 e 2,
# e 1, 3 e 4 ficam com o código SPI equivalente.
PIX_JD_ACCOUNT_TYPES = {"0": "1", "1": "SLRY", "2": "2", "3": "TRAN", "4": "OTHR"}
# Por binding: as consultas do Pix Lerian estão no de referência; as do Pix JD, no da receita JD.
PIX_ACCOUNT_QUERIES = {
    REFERENCE_STACK: {"pix_lerian_envios": ("destination_account_type", PIX_LERIAN_ACCOUNT_TYPES),
                      "pix_lerian_recebimentos": ("source_account_type", PIX_LERIAN_ACCOUNT_TYPES)},
    JD_STACK: {"pix_jd_envios": ("payee_account_type", PIX_JD_ACCOUNT_TYPES),
               "pix_jd_recebimentos": ("payer_account_type", PIX_JD_ACCOUNT_TYPES)},
}


# O tipo de conta que o TED Lerian aceita (CACC, SVGS, SLRY, TRAN; o CHECK da tabela) -> código do campo 8,
# só os casamentos literais: CACC conta corrente, SVGS poupança; SLRY e TRAN ficam com o próprio código.
TED_LERIAN_ACCOUNT_TYPES = {"CACC": "1", "SVGS": "2", "SLRY": "SLRY", "TRAN": "TRAN"}
# Na recebida o CACC fica com o próprio código: o plugin grava CC, CD e CG do STR como CACC, e só CC é 1.
TED_LERIAN_RECEIVED_ACCOUNT_TYPES = {**TED_LERIAN_ACCOUNT_TYPES, "CACC": "CACC"}
# O TED Lerian está só no binding de referência: o recebedor na enviada, o remetente na recebida.
TED_LERIAN_ACCOUNT_QUERIES = {"ted_lerian_enviadas": ("recipient_bank_account_type", TED_LERIAN_ACCOUNT_TYPES),
                              "ted_lerian_recebidas": ("sender_bank_account_type", TED_LERIAN_RECEIVED_ACCOUNT_TYPES)}


def pix_account_type_off(found: dict[str, dict], wanted: dict[str, tuple]) -> list[str]:
    """Onde a tradução do tipo de conta da contraparte do Pix (ou do TED Lerian) deixa de ser a decidida."""
    queries = queries_of(found.get("origem-destino", {}))
    problems = []
    for name, (column, expected) in sorted(wanted.items()):
        case = _compute(queries.get(name) or {}, "tipo_conta_od").get("case") or {}
        when = {str(k): (v or {}).get("constant") for k, v in (case.get("when") or {}).items()}
        if case.get("column") != column or when != expected or case.get("otherwise") != {"constant": "-"}:
            problems.append(f"origem-destino: '{name}' traduz {column} como {when}, e a decisão é {expected} (resto '-')")
    return problems


# Tipo da chave Pix -> código dos campos 24 do EXTRATO e 25 do ORIGEM-DESTINO (IN :193, :226):
# 1 CPF/CNPJ, 2 telefone, 3 e-mail, 4 aleatória. O Pix lerian grava o tipo do DICT; o Pix JD, o
# código do plugin (internal/transactions/domain/enums.go: 0 CPF, 1 CNPJ, 2 e-mail, 3 telefone,
# 4 aleatória). Fora do domínio, "-".
PIX_LERIAN_KEY_TYPES = {"CPF": "1", "CNPJ": "1", "PHONE": "2", "EMAIL": "3", "EVP": "4"}
PIX_JD_KEY_TYPES = {"0": "1", "1": "1", "2": "3", "3": "2", "4": "4"}
# Por binding e consulta: a coluna do tipo, a tradução e a coluna da chave que o trilho escreve.
PIX_KEY_QUERIES = {
    REFERENCE_STACK: {
        "extrato": {"pix_lerian_envios_txid": ("chave_tipo_informado", PIX_LERIAN_KEY_TYPES, "chave")},
        "origem-destino": {"pix_lerian_envios": ("chave_tipo_informado", PIX_LERIAN_KEY_TYPES, "chave")}},
    JD_STACK: {
        "extrato": {"pix_jd_envios_txid": ("payee_key_type", PIX_JD_KEY_TYPES, "payee_key"),
                    "pix_jd_recebimentos_txid": ("payee_key_type", PIX_JD_KEY_TYPES, "payee_key")},
        "origem-destino": {"pix_jd_envios": ("payee_key_type", PIX_JD_KEY_TYPES, "payee_key"),
                           "pix_jd_recebimentos": ("payer_key_type", PIX_JD_KEY_TYPES, "payer_key")}},
}


def pix_key_type_off(found: dict[str, dict], by_document: dict[str, dict]) -> list[str]:
    """Onde a tradução do tipo da chave Pix deixa de ser a decidida, a chave sai de outra coluna, ou a chave do
    Pix lerian não vem da iniciação."""
    problems = []
    for document, wanted in sorted(by_document.items()):
        queries = queries_of(found.get(document, {}))
        datasets = (found.get(document, {}).get("datasets") or {}).values()
        for name, (column, expected, key) in sorted(wanted.items()):
            query = queries.get(name) or {}
            trails = [d.get("fields") or {} for d in datasets if ((d or {}).get("from") or {}).get("query") == name]
            if not trails or key not in (query.get("select") or []) or any(
                    (f.get("chave") or {}).get("column") != key or (f.get("tipoChave") or {}).get("column") != "tipo_chave"
                    for f in trails):
                problems.append(f"{document}: a chave de '{name}' não sai de {key}")
            case = _compute(query, "tipo_chave").get("case") or {}
            when = {str(k): (v or {}).get("constant") for k, v in (case.get("when") or {}).items()}
            if case.get("column") != column or when != expected or case.get("otherwise") != {"constant": "-"}:
                problems.append(f"{document}: '{name}' traduz {column} como {when}, e a decisão é {expected} (resto '-')")
            if name.startswith("pix_lerian"):
                joins = [j for j in query.get("join") or [] if j.get("table") == "transfer_initiations"]
                if not joins or joins[0].get("match") != {"initiation_id": "id"} or joins[0].get("type") != "left" or \
                        (joins[0].get("columns") or {}).get("chave_tipo_informado") != "destination_key_type" or \
                        (joins[0].get("columns") or {}).get("chave") != "destination_key_value":
                    problems.append(f"{document}: '{name}' não traz a chave da iniciação do Pix "
                                    "(transfer_initiations por initiation_id, left)")
    return problems


def plain_computes_off(found: dict[str, dict]) -> list[str]:
    """Os `case` de fonte Postgres que leem um subcaminho JSON, que o motor recusa."""
    problems = []
    for document, binding in sorted(found.items()):
        for name, query in sorted(queries_of(binding).items()):
            if query.get("dataSource") not in POSTGRES_SOURCES:
                continue
            for compute in query.get("compute") or []:
                column = ((compute or {}).get("case") or {}).get("column")
                if isinstance(column, str) and "." in column:
                    problems.append(f"{document}: '{name}' ({query.get('dataSource')}) calcula sobre {column}, "
                                    "um subcaminho JSON que o motor recusa numa fonte Postgres")
    return problems


def ted_account_type_off(found: dict[str, dict]) -> list[str]:
    """Onde a tradução do tipo de conta do pagador da TED recebida deixa de ser a decidida."""
    problems = []
    for name, (column, computed) in sorted(TED_ACCOUNT_QUERIES.items()):
        query = queries_of(found.get("origem-destino", {})).get(name)
        if query is None:
            problems.append(f"origem-destino: a consulta '{name}' não existe")
            continue
        case = _compute(query, computed).get("case") or {}
        if case.get("column") != column:
            problems.append(f"origem-destino: '{name}' não traduz {column} em {computed}")
        when = {str(k): (v or {}).get("constant") for k, v in (case.get("when") or {}).items()}
        if when != TED_ACCOUNT_TYPES:
            problems.append(f"origem-destino: '{name}' traduz o tipo de conta como {when}, e a decisão é {TED_ACCOUNT_TYPES}")
        if case.get("otherwise") != {"constant": "-"}:
            problems.append(f"origem-destino: '{name}' não marca o tipo de conta fora do domínio com '-'")
    return problems


def scenarios_without_mutants(root: Path) -> list[str]:
    """Os cenários de gabarito do SIMBA sem o arquivo das quebras que eles têm de pegar."""
    return [d.name for d in sorted((root / GOLDEN).iterdir())
            if (d / "scenario.json").is_file() and not (d / "mutants.json").is_file()]


def contracts(root: Path) -> dict[str, dict]:
    """O contrato de cada documento do SIMBA, pelo nome da pasta."""
    found = {}
    for path in sorted((root / FAMILY).glob("*/contract.yaml")):
        found[path.parent.name] = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return found


def delivery_file_name_off(found: dict[str, dict]) -> list[str]:
    """Os contratos cujo `filing.fileName` não é o nome da entrega: `{caso}_<ARQUIVO>.txt`.

    O memorando de leiaute do MPF (MI 001 - ASSPA/PGR v2.2, item 1.5, b) pede o número do caso
    como prefixo, no formato `999-XXX-999999-99_arquivo.txt`; o arquivo é o nome da pasta em
    maiúsculas, com sublinhado no lugar do hífen (ORIGEM_DESTINO).
    """
    problems = []
    for document, contract in found.items():
        filing = contract.get("filing") if isinstance(contract.get("filing"), dict) else {}
        expected = "{caso}_" + document.upper().replace("-", "_") + ".txt"
        if filing.get("fileName") != expected:
            problems.append(f"{document}: filing.fileName é {filing.get('fileName')!r}, e o da entrega é {expected!r}")
    return problems


# Campos que o Midaz nao possui e so o ORIGEM-DESTINO escreve (documento da contraparte, boleto e
# cheque): manuais e opcionais, nao mudam a linha nem a numeracao que o EXTRATO e o OD dividem.
OD_ONLY_MANUAL = {"nomeDocIdentificacaoOd", "numeroDocIdentificacaoOd", "codigoBarras", "nomeEndossante",
                  "docEndossante", "beneficiarioBoleto", "pagadorBoleto", "cnpjEmissoraBoleto",
                  "nomeEmissoraBoleto", "valorNominalBoleto"}


def entries_mismatch(found: dict[str, dict]) -> list[str]:
    """Onde o `lancamentos` do ORIGEM-DESTINO deixa de ser o do EXTRATO."""
    def dataset(document: str) -> dict:
        for d in found.get(document, {}).get("datasets") or []:
            if isinstance(d, dict) and d.get("name") == ENTRIES:
                return d
        return {}

    extrato, od = dataset("extrato"), dataset("origem-destino")
    if not extrato or not od:
        return [f"{ENTRIES}: falta no EXTRATO ou no ORIGEM-DESTINO"]
    problems = []
    if extrato.get("grain") != od.get("grain"):
        problems.append(f"{ENTRIES}: grão {extrato.get('grain')} no EXTRATO e {od.get('grain')} no ORIGEM-DESTINO")
    types = {f.get("name"): f.get("type") for f in extrato.get("fields") or []}
    for f in od.get("fields") or []:
        if f.get("name") in OD_ONLY_MANUAL and f.get("name") not in types and not f.get("required"):
            continue
        if types.get(f.get("name")) != f.get("type"):
            problems.append(f"{ENTRIES}.{f.get('name')}: {f.get('type')} no ORIGEM-DESTINO e "
                            f"{types.get(f.get('name'))} no EXTRATO")
    return problems



# Campos que o template trata como sempre presentes: sem eles a linha cai num ramo errado
# (a TED enviada sem tipo no motivo de fora do domínio; o débito sem tipo de operação fora da
# devolução da TED recebida e a cobrança de dívida de tarifa fora da tarifa), e não na recusa.
REQUIRED_FIELDS = {("origem-destino", "trilho_ted_enviadas", "tipoContaInformado"),
                   ("origem-destino", ENTRIES, "tipoOperacao"), ("extrato", ENTRIES, "tipoOperacao")}


def required_fields_off(found: dict[str, dict]) -> list[str]:
    """Os campos de REQUIRED_FIELDS que o contrato não declara `required: true`."""
    problems = []
    for document, dataset, field in sorted(REQUIRED_FIELDS):
        fields = {f.get("name"): f for d in found.get(document, {}).get("datasets") or []
                  if isinstance(d, dict) and d.get("name") == dataset for f in d.get("fields") or []}
        if fields.get(field, {}).get("required") is not True:
            problems.append(f"{document}: '{dataset}.{field}' não é required: true")
    return problems


# O número da conta sai sem passar pela troca de TAB, CR e LF do macro ascii: um desses
# caracteres partiria o registro (TAB entre colunas, CR LF no fim da linha).
ACCOUNT_FIELDS = {"contas": "numeroConta", "titulares": "numeroConta", "extrato": "numeroConta",
                  "origem-destino": "numeroConta"}
DELIMITERS = ("\t", "\r", "\n")


def account_patterns_off(found: dict[str, dict]) -> list[str]:
    """Os padrões do número da conta que aceitam TAB, CR ou LF (ou recusam um número comum)."""
    import re

    problems = []
    for document, name in sorted(ACCOUNT_FIELDS.items()):
        for d in found.get(document, {}).get("datasets") or []:
            for f in d.get("fields") or []:
                if f.get("name") != name:
                    continue
                pattern = re.compile(f.get("pattern") or ".*")
                leaks = [repr(c) for c in DELIMITERS if pattern.fullmatch("123" + c + "4")]
                if leaks:
                    problems.append(f"{document}: '{d.get('name')}.{name}' aceita {', '.join(leaks)}")
                # Com normalize: digits o valor chega ao pattern já sem o hífen do DV.
                sample = "12345678" if f.get("normalize") == "digits" else "1234567-8"
                if not pattern.fullmatch(sample):
                    problems.append(f"{document}: '{d.get('name')}.{name}' recusa um número de conta comum")
    return problems


# A renda e o faturamento do TITULARES só saem em BRL: o catálogo não converte moeda. O campo 18
# leva o faturamento da pessoa jurídica (tipoPessoa 2) e a renda dos demais; só a figura que vai
# ao arquivo é conferida. Fora do formato ISO (três maiúsculas), a moeda recusa sempre. Nas
# partes, só o cotitular leva a renda (renda_cotitulares); o cadastro das demais partes
# (cadastro_partes) não tem moeda conferida, e um procurador em USD não recusa o arquivo.
HOLDER_CURRENCIES = ("titulares", "titulares_contraparte", "renda_cotitulares", "renda_cotitulares_contraparte")
PARTY_REGISTRIES = ("cadastro_partes", "cadastro_partes_contraparte")
COHOLDER_CURRENCY_QUERIES = {"renda_cotitulares": "cotitulares_documentos",
                             "renda_cotitulares_contraparte": "cotitulares_documentos_contraparte"}
FILED = {"moedaRenda": ("1", "2"), "moedaFaturamento": ("2", "1")}  # campo -> (tipo que imprime, tipo que não)


def _row_refused(contract_doc: dict, dataset: str, row: dict) -> bool:
    import re

    for d in contract_doc.get("datasets") or []:
        if d.get("name") != dataset:
            continue
        for f in d.get("fields") or []:
            value = row.get(f.get("name"))
            if value is not None and f.get("pattern") and not re.fullmatch(f["pattern"], value):
                return True
    for r in contract_doc.get("rules") or []:
        if not isinstance(r, dict) or r.get("appliesTo") != dataset or r.get("severity") != "error":
            continue
        where, check = r.get("where") or {}, (r.get("check") or {}).get("notStartsWith") or {}
        if check.get("field") not in FILED:
            continue
        held = row.get(where.get("field"), "")
        if "equals" in where and held != where["equals"]:
            continue
        if "in" in where and held not in where["in"]:
            continue
        if "notIn" in where and held in where["notIn"]:
            continue
        value = row.get(check["field"], "")
        if any(value.startswith(v) for v in check.get("values") or []):
            return True
    return False


def currency_rules_off(found: dict[str, dict]) -> list[str]:
    """Onde a moeda da figura impressa não é conferida, a da outra figura é, ou BRL e o vazio seriam recusados."""
    doc = found.get("titulares", {})
    problems = []
    for dataset in HOLDER_CURRENCIES:
        for field, (filed, other) in sorted(FILED.items()):
            def refused(tipo: str, value: str) -> bool:
                return _row_refused(doc, dataset, {"tipoPessoa": tipo, field: value})
            for value in ("USD", "BRA", "BZD"):
                if not refused(filed, value):
                    problems.append(f"titulares: '{dataset}.{field}' = {value!r} passaria com tipoPessoa {filed}")
            if refused(other, "USD"):
                problems.append(f"titulares: '{dataset}.{field}' = 'USD' recusaria tipoPessoa {other}, que não o imprime")
            for value in ("BRL", ""):
                if refused(filed, value):
                    problems.append(f"titulares: '{dataset}.{field}' = {value!r} seria recusado")
            for value in ("$BRL", " BRL", "brl"):
                if not refused(other, value):
                    problems.append(f"titulares: '{dataset}.{field}' = {value!r} passaria fora do formato ISO")
    return problems

def party_currency_scope_off(found: dict[str, dict], binding: dict) -> list[str]:
    """Onde a moeda de uma parte que não imprime a renda (L, R, P, O) ainda recusaria o arquivo."""
    doc = found.get("titulares", {})
    problems = []
    for dataset in PARTY_REGISTRIES:
        for field, (filed, _) in sorted(FILED.items()):
            if _row_refused(doc, dataset, {"tipoPessoa": filed, field: "USD"}):
                problems.append(f"titulares: '{dataset}.{field}' = 'USD' recusaria um procurador, que não imprime a renda")
    queries = queries_of(binding)
    for name, documents in sorted(COHOLDER_CURRENCY_QUERIES.items()):
        read = queries.get(name) or {}
        if not any(c.get("field") == "document" and any(isinstance(v, dict) and v.get("query") == documents
                                                         for v in c.get("values") or [])
                   for c in _filters(read)):
            problems.append(f"titulares: '{name}' não lê o cadastro pelos documentos de '{documents}'")
        if not any(c.get("field") == "related_parties.role" and c.get("operator") == "eq"
                   and c.get("values") == ["PRIMARY_HOLDER"] for c in _filters(queries.get(documents) or {})):
            problems.append(f"titulares: '{documents}' não se restringe aos cotitulares (PRIMARY_HOLDER)")
    return problems


def unregistered_agency_allowed(root: Path) -> list[str]:
    """Os dois laços do AGÊNCIAS recusam a geração quando o cadastro não traz a agência da conta.

    Sem a recusa, a linha sai só com o número e os campos 3 a 10 em branco, e o rascunho é aprovado:
    o cadastro é do mapeamento, e a aprovação só barra pendência de campo obrigatório. Com o cadastro
    ainda pendente (rows: []), a guarda não recusa: o rascunho sai e a pendência impede a aprovação.
    """
    text = (root / FAMILY / "agencias" / "template.tpl").read_text(encoding="utf-8")
    if text.count("{% if instituicao.cadastro_agencias and not instituicao.cadastro_agencias|where:kc %}{% fail ") != 2:
        return ["agencias: agência fora do cadastro de agências não recusa a geração nos dois laços"]
    return []


def exchange_refusal_off(root: Path) -> list[str]:
    """O campo 28 lê o contratoCambio da pessoa só com operaCambio "sim"; o pendente (vazio) sai 0.

    Seis registros: titular e titular de contraparte, e os dois de parte (cotitular e demais papéis)
    das contas do caso e das de contraparte. Nenhuma
    recusa: quem firma câmbio gera o arquivo, e o campo sem valor a conferência aponta.
    """
    text = (root / FAMILY / "titulares" / "template.tpl").read_text(encoding="utf-8")
    problems = []
    if text.count('{% if instituicao.operaCambio == "sim" %}') != 6 or "{% fail " in text:
        problems.append('titulares: o campo 28 não lê o contratoCambio só com operaCambio == "sim"')
    if "operaCambio !=" in text:
        problems.append("titulares: uma comparação com != recusaria o operaCambio pendente (vazio)")
    return problems


# O arquivo é ASCII (IN art. 3º). O macro ascii dos templates converte uma lista fixa de letras;
# todo campo de texto que passa por ele declara um pattern feito dessa mesma lista, e o que o
# macro não converte recusa a geração. Texto livre (a mensagem do Pix, a descrição do
# lançamento) fica fora até o Reporter transliterar: um emoji não pode recusar o arquivo.
ASCII_FIELDS = {
    "agencias": {("cadastro_agencias", f) for f in ("endereco", "nomeAgencia", "pais", "telefone")}
                | {("instituicao", "nomeUnicad")},
    "contas": {("instituicao", "nomeUnicad")},
    "titulares": {(ds, f) for ds in ("titulares", "titulares_contraparte", "cadastro_partes", "cadastro_partes_contraparte")
                  for f in ("nome", "nomeSocial", "logradouro", "complemento", "nomePais", "celular",
                            "outroTelefone", "emailPrincipal", "emailSecundario", "nomeDocIdentificacao",
                            "numeroDocIdentificacao", "dispositivos", "computadores")
                  if not (ds.startswith("cadastro_partes") and f == "nome")}
                 | {("partes", "nome"), ("partes_contraparte", "nome"), ("instituicao", "nomeUnicad")},
    "extrato": {("lancamentos", f) for f in ("infoLocal", "ip", "macAddress")}
               | {("instituicao", "nomeUnicad")},
    "origem-destino": {(ds, "nome") for ds in ("trilho_pix_lerian_envios", "trilho_pix_lerian_recebimentos",
                                               "trilho_pix_jd_envios", "trilho_pix_jd_recebimentos",
                                               "trilho_ted_enviadas", "trilho_ted_lerian_enviadas",
                                               "trilho_ted_lerian_recebidas", "titulares_od")}
                      | {("lancamentos", f) for f in ("nomeDocIdentificacaoOd", "numeroDocIdentificacaoOd",
                                                      "codigoBarras", "nomeEndossante", "docEndossante",
                                                      "beneficiarioBoleto", "pagadorBoleto", "nomeEmissoraBoleto")}
                      | {("instituicao", "nomeUnicad")},
}
# Argumentos do ascii que não são um campo com pattern: o parâmetro do próprio macro (s), os do
# macro trilho do OD (nome, comentario), a junção de campos do TITULARES (e) e o texto livre.
ASCII_ARGS_OUTSIDE = {"s", "e", "nome", "comentario", "descricao", "descricaoTransacao"}
NOT_ASCII = ("°", "’", "–", "ø", "ß", "🙏")


def _macro_letters(text: str) -> str:
    import re

    macro = re.search(r"\{% macro ascii\(s\) %\}(.*?)\{% endmacro %\}", text, re.S)
    if not macro:
        return ""
    return "".join(sorted({a for a, _ in re.findall(r'replace:"([^":]+):([^"]*)"', macro.group(1))
                           if any(ord(ch) > 126 for ch in a)}))


def ascii_fields_off(root: Path, found: dict[str, dict]) -> list[str]:
    """Campos que passam pelo ascii sem o pattern ASCII do macro, ou com um pattern diferente dele."""
    import re

    problems = []
    for document, wanted in sorted(ASCII_FIELDS.items()):
        text = (root / FAMILY / document / "template.tpl").read_text(encoding="utf-8")
        letters = _macro_letters(text)
        fields = {(d.get("name"), f.get("name")): f for d in found.get(document, {}).get("datasets") or []
                  for f in d.get("fields") or []}
        names = {f for _, f in wanted}
        for arg in sorted(set(re.findall(r"ascii\(([A-Za-z_.]+)\)", text))):
            name = arg.split(".")[-1]
            if name not in names and name not in ASCII_ARGS_OUTSIDE:
                problems.append(f"{document}: ascii({arg}) escreve um campo sem o pattern ASCII")
        for key in sorted(wanted):
            pattern = (fields.get(key) or {}).get("pattern")
            if not pattern:
                problems.append(f"{document}: '{key[0]}.{key[1]}' passa pelo ascii sem pattern")
                continue
            compiled = re.compile(pattern)
            if not compiled.fullmatch("Ab 09 ~!" + letters + "\t\r\n"):
                problems.append(f"{document}: '{key[0]}.{key[1]}' recusa o que o macro converte")
            leaks = [c for c in NOT_ASCII if compiled.fullmatch("a" + c)]
            if leaks:
                problems.append(f"{document}: '{key[0]}.{key[1]}' aceita {''.join(leaks)}, que o macro não converte")
    return problems


def reversed_period_allowed(found: dict[str, dict]) -> list[str]:
    """Os documentos cujo fim não declara notBefore: inicio."""
    problems = []
    for document in sorted(ASCII_FIELDS):
        fim = [p for p in found.get(document, {}).get("parameters") or [] if p.get("name") == "fim"]
        if not fim or fim[0].get("notBefore") != "inicio":
            problems.append(f"{document}: o fim não declara notBefore: inicio")
    return problems


# Os identificadores da metadata (EndToEndId de envio e de recebimento, id da TED do TED Lerian)
# chegam crus ao template, que liga por eles o lançamento ao trilho: a metadata do Midaz aceita TAB,
# CR e LF.
RAW_METADATA_FIELDS = ("e2eEnvio", "e2eRecebimento", "tedEnvio", "tedRecebimento")
# Uma transação é uma sessão do EXTRATO (campo 27): o motor ordena cada conjunto pelo grão, e
# só com a transação na frente as operações dela ficam juntas.
ENTRY_GRAIN = ["transacaoId", "operacaoId"]


def raw_metadata_unguarded(found: dict[str, dict]) -> list[str]:
    """Os identificadores da metadata que o EXTRATO lê sem um pattern que recuse TAB, CR e LF."""
    import re

    fields = {f.get("name"): f for d in found.get("extrato", {}).get("datasets") or []
              if d.get("name") == ENTRIES for f in d.get("fields") or []}
    problems = []
    for name in RAW_METADATA_FIELDS:
        pattern = (fields.get(name) or {}).get("pattern")
        if not pattern or any(re.fullmatch(pattern, "E2E" + c + "X") for c in ("\t", "\r", "\n")):
            problems.append(f"extrato: '{ENTRIES}.{name}' aceita TAB, CR ou LF")
    return problems


# O TxId sai cru no campo 26 do EXTRATO e no 28 do ORIGEM-DESTINO, como o plugin o grava.
TXID_DOCUMENTS = ("extrato", "origem-destino")


def txid_unguarded(found: dict[str, dict]) -> list[str]:
    """Os TxId dos trilhos de Pix sem um pattern que recuse TAB, CR e LF."""
    import re

    problems = []
    for document in TXID_DOCUMENTS:
        trails = [d for d in found.get(document, {}).get("datasets") or [] if d.get("name", "").startswith("trilho_pix_")]
        if not trails:
            problems.append(f"{document}: nenhum trilho de Pix com o TxId")
        for d in trails:
            pattern = next((f.get("pattern") for f in d.get("fields") or [] if f.get("name") == "txid"), None)
            if not pattern or any(re.fullmatch(pattern, "TX" + c + "ID") for c in ("\t", "\r", "\n")):
                problems.append(f"{document}: '{d.get('name')}.txid' aceita TAB, CR ou LF")
    return problems


def entry_grain_off(found: dict[str, dict]) -> list[str]:
    """Onde o grão (e a chave) dos lançamentos não põe a transação antes da operação."""
    problems = []
    for document in ("extrato", "origem-destino"):
        for d in found.get(document, {}).get("datasets") or []:
            if d.get("name") != ENTRIES:
                continue
            if d.get("grain") != ENTRY_GRAIN or (d.get("consolidation") or {}).get("key") != ENTRY_GRAIN:
                problems.append(f"{document}: '{ENTRIES}' não ordena por {ENTRY_GRAIN}")
    return problems

def queries_of(binding: dict) -> dict[str, dict]:
    return {q["name"]: q for q in binding.get("queries") or []
            if isinstance(q, dict) and isinstance(q.get("name"), str)}


def divergent_queries(found: dict[str, dict]) -> list[str]:
    """As consultas declaradas em mais de um documento com textos diferentes."""
    seen: dict[str, tuple[str, dict]] = {}
    problems = []
    for document, binding in found.items():
        for name, query in queries_of(binding).items():
            if name not in seen:
                seen[name] = (document, query)
            elif seen[name][1] != query:
                problems.append(f"{name}: {seen[name][0]} e {document} declaram textos diferentes")
    return problems


def missing_case_accounts(found: dict[str, dict]) -> list[str]:
    return [document for document, binding in found.items() if CASE_ACCOUNTS not in queries_of(binding)]


# Só o filtro de pertinência restringe a leitura ao conjunto: um `nin` pelos documentos lê
# todo cliente MENOS os investigados.
MEMBERSHIP = "in"


def _reads(query: dict) -> tuple[set[str], set[str]]:
    """Os parâmetros e as consultas que restringem por pertinência (`in`) o que a consulta lê."""
    parameters, sources = set(), set()
    for condition in query.get("filters") or []:
        if not isinstance(condition, dict) or condition.get("operator") != MEMBERSHIP:
            continue
        for value in condition.get("values") or []:
            if isinstance(value, dict) and isinstance(value.get("parameter"), str):
                parameters.add(value["parameter"])
            if isinstance(value, dict) and isinstance(value.get("query"), str):
                sources.add(value["query"])
    if isinstance(query.get("from"), str):
        sources.add(query["from"])
    return parameters, sources


# A cotitularidade entra se cruza o período pedido em um dia ao menos: start_date antes do primeiro instante depois
# do fim (ou ausente, registro antigo) e end_date ausente (vigente) ou a partir do primeiro instante do início. O
# motor não executa anyOf, então cada combinação é uma consulta e as contas de cotitular são a união delas.
COHOLDER_START = {"no período": ("lt", [{"parameter": "fim", "at": "end"}]), "ausente": ("isNull", None)}
COHOLDER_END = {"vigente": ("isNull", None), "no período": ("gte", [{"parameter": "inicio", "at": "start"}])}
# O resto de cada ramo: a parte é o documento da ordem como PRIMARY_HOLDER (sem o papel, um representante entraria), na
# conta da ordem, não apagada.
COHOLDER_SCOPE = [{"field": "related_parties.document", "operator": "in", "values": [{"parameter": "documentos"}]},
                  {"field": "related_parties.role", "operator": "eq", "values": ["PRIMARY_HOLDER"]},
                  {"field": "banking_details.account", "operator": "in", "values": [{"parameter": "contas"}]},
                  {"field": "deleted_at", "operator": "isNull"}]
COHOLDER_BRANCHES = {"cotitular_aberto": ("no período", "vigente"),
                     "cotitular_encerrado": ("no período", "no período"),
                     "cotitular_sem_inicio_aberto": ("ausente", "vigente"),
                     "cotitular_sem_inicio_encerrado": ("ausente", "no período")}


def coholder_period_off(found: dict[str, dict]) -> list[str]:
    """Onde as contas de cotitular deixam de ser as da cotitularidade que cruza o período pedido."""
    problems = []
    for document, binding in sorted(found.items()):
        queries = queries_of(binding)
        for name, (start, end) in sorted(COHOLDER_BRANCHES.items()):
            dates = {}
            for condition in (queries.get(name) or {}).get("filters") or []:
                if isinstance(condition, dict) and condition.get("field") in ("related_parties.start_date",
                                                                              "related_parties.end_date"):
                    dates.setdefault(condition["field"], []).append((condition.get("operator"), condition.get("values")))
            if dates != {"related_parties.start_date": [COHOLDER_START[start]],
                         "related_parties.end_date": [COHOLDER_END[end]]}:
                problems.append(f"{document}: '{name}' não lê o início {start} e o fim {end} da cotitularidade")
            rest = [c for c in (queries.get(name) or {}).get("filters") or []
                    if not (isinstance(c, dict) and c.get("field") in ("related_parties.start_date",
                                                                        "related_parties.end_date"))]
            if sorted(map(str, rest)) != sorted(map(str, COHOLDER_SCOPE)) or \
                    (queries.get(name) or {}).get("expand") != "related_parties":
                problems.append(f"{document}: '{name}' não é a parte PRIMARY_HOLDER com o documento da ordem, na conta "
                                "da ordem, não apagada")
        union = [(v.get("query"), v.get("column")) for c in (queries.get(COHOLDER_ACCOUNTS) or {}).get("filters") or []
                 if isinstance(c, dict) and c.get("field") == "account_id"
                 for v in c.get("values") or [] if isinstance(v, dict)]
        if sorted(union) != sorted((name, "account_id") for name in COHOLDER_BRANCHES):
            problems.append(f"{document}: '{COHOLDER_ACCOUNTS}' não é a união das contas de "
                            f"{', '.join(sorted(COHOLDER_BRANCHES))}")
    return problems


# A parte sem start_date (registro antigo) entra pela regra do período; o início do vínculo dela não pode ser
# obrigatório, ou a geração inteira do TITULARES é recusada por causa dessa parte.
PART_START = {("titulares", "partes", "dataInicio"), ("titulares", "partes_contraparte", "dataInicio")}


def part_start_required(found: dict[str, dict]) -> list[str]:
    """Os inícios de vínculo de parte que o contrato exige, e que recusariam a geração com a parte sem start_date."""
    problems = []
    for document, dataset, field in sorted(PART_START):
        fields = {f.get("name"): f for d in found.get(document, {}).get("datasets") or []
                  if isinstance(d, dict) and d.get("name") == dataset for f in d.get("fields") or []}
        if field not in fields or fields[field].get("required") is not False:
            problems.append(f"{document}: '{dataset}.{field}' não é opcional; a parte sem start_date recusa o arquivo")
    return problems


def coholder_accounts_missing(found: dict[str, dict]) -> list[str]:
    """As consultas que leem as contas do caso e deixam de fora as contas em que o investigado é cotitular."""
    problems = []
    for document, binding in sorted(found.items()):
        for name, query in sorted(queries_of(binding).items()):
            for condition in query.get("filters") or []:
                read = {(v.get("query"), v.get("column")) for v in condition.get("values") or [] if isinstance(v, dict)}
                if (CASE_ACCOUNTS, "account_id") in read and (COHOLDER_ACCOUNTS, "account_id") not in read:
                    problems.append(f"{document}: '{name}' lê as contas do caso ({CASE_ACCOUNTS}.account_id) sem as de "
                                    f"cotitular ({COHOLDER_ACCOUNTS}.account_id)")
    return problems


def unscoped_queries(found: dict[str, dict]) -> list[str]:
    """As consultas de cliente que não chegam ao parâmetro dos investigados."""
    problems = []
    for document, binding in found.items():
        queries = queries_of(binding)

        def reaches(name: str, path: tuple[str, ...] = ()) -> bool:
            if name in path or name not in queries:
                return False
            parameters, sources = _reads(queries[name])
            return INVESTIGATED in parameters or any(reaches(s, (*path, name)) for s in sources)

        for name, query in queries.items():
            if (query.get("dataSource"), query.get("table")) in INSTITUTION_SOURCES:
                continue
            if not reaches(name):
                problems.append(f"{document}: a consulta '{name}' não chega ao parâmetro {INVESTIGATED}")
    return problems


# A receita dos campos 10 e 11 do TITULARES lidos de uma base do cliente fica só no manual: a consulta
# lê a base inteira, sem filtro pelos `documentos`, e por isso não entra no binding de exemplo (ver
# unscoped_queries). O manual tem de mostrar a consulta, a junção pelo documento e o normalize da chave.
CLIENT_BASE_RECIPE = ("documentos_banco", "match: {document: cpf}", "normalize: alphanumeric")
# A consulta da base, mesmo só juntada pelas consultas de pessoas, é lida pela geração: a fonte e a tabela dela
# entram no escopo da instituição, ou toda geração e toda prévia do TITULARES são recusadas com RPT-0181, sem
# que salvar o mapeamento ou a readiness mostrem a falta. A receita diz o passo e como se edita o escopo.
RECIPE_SCOPE_LITERALS = ("escopo da instituição", "RPT-0181", "`PUT /v1/institutions/{institutionId}`")
RECIPE_HEADING = "## Documento de identificação de uma base sua"
RECIPE_MANUAL = FAMILY / "titulares" / "manual.md"
# O cenário de gabarito que roda a receita no motor (scenario.json diz o binding e as edições dele).
RECIPE_SCENARIO = Path("tools") / "homologation" / "simba" / "g-documento-de-base-do-cliente"


def apply_edits(text: str, edits: list[dict]) -> str:
    """O texto com as edições de um cenário, na ordem, como o motor as aplica: cada `old` ocorre exatamente
    `count` vezes, e toda ocorrência vira `new`."""
    for edit in edits:
        found = text.count(edit["old"])
        if found != edit["count"]:
            raise ValueError(f"a edição ocorre {found} vezes, e não {edit['count']}: {edit['old'][:60]!r}")
        text = text.replace(edit["old"], edit["new"])
    return text


def recipe_binding(root: Path) -> str:
    """O binding do TITULARES que o cenário da receita gera: o de exemplo com as edições do cenário, lidas
    agora (o cenário muda junto com a receita)."""
    bound = json.loads((root / RECIPE_SCENARIO / "scenario.json").read_text(encoding="utf-8"))["bindings"]
    spec = bound[str(FAMILY / "titulares")]
    base = (root / FAMILY / "titulares" / spec["from"]).read_text(encoding="utf-8")
    return apply_edits(base, json.loads((root / RECIPE_SCENARIO / spec["edits"]).read_text(encoding="utf-8")))


def _recipe_lines(text: str) -> list[tuple[int, str]]:
    """As linhas de YAML que a conferência compara, cada uma com o recuo (em espaços) e o conteúdo: sem o
    comentário depois de `#`, sem as vazias e sem as `description:`. A descrição é texto livre: a do passo 1
    no manual explica a consulta, e a do cenário descreve o gabarito; as duas podem diferir sem a receita
    mudar. O recuo é medido antes de tirar o comentário, que come o espaço do começo da linha."""
    import re

    lines = []
    for line in text.split("\n"):
        content = re.sub(r"(?:^|\s)#.*$", "", line).strip()
        if content and not content.startswith("description:"):
            lines.append((len(line) - len(line.lstrip(" ")), content))
    return lines


def _relative(lines: list[tuple[int, str]]) -> list[tuple[int, str]]:
    """As linhas com o recuo contado a partir da primeira: um bloco do manual fica com o recuo do binding
    (o item da junção dentro de `join`), mas só a estrutura interna dele é a do binding. A mesma chave um
    nível acima ou abaixo é outro YAML: o `select` recuado para dentro do último item da junção deixa de ser
    da consulta e passa a ser da junção."""
    return [(indent - lines[0][0], content) for indent, content in lines] if lines else []


def recipe_off(manual: str, bound: str) -> list[str]:
    """O que da receita da base do cliente o manual do TITULARES não cita, ou cita diferente do binding que
    o cenário da receita gera.

    Na seção da receita: os três literais, e cada bloco ```yaml``` como trecho seguido do binding do cenário
    (o de exemplo com as edições do cenário aplicadas, o texto que o motor carrega). O binding, e não um
    `new` das edições: o bloco de `titulares_dados` junta duas edições (a junção e o `document` que uma
    edição acrescenta no começo do `select`), e nenhum `new` sozinho o contém. A alternativa da base acima
    do teto (filtrar `documentos_banco`) fica em texto corrido, sem bloco: o cenário lê a base inteira.
    """
    import re

    section = section_of(manual, RECIPE_HEADING)
    if section is None:
        return [f"titulares: o manual não tem a seção {RECIPE_HEADING!r}"]
    heading = manual.count("\n", 0, manual.index("\n" + RECIPE_HEADING + "\n")) + 2
    # O literal de mais de uma palavra pode quebrar de linha no texto: compara-se com os espaços colapsados.
    flat = " ".join(section.split())
    problems = [f"titulares: o manual não cita {literal!r}"
                for literal in CLIENT_BASE_RECIPE + RECIPE_SCOPE_LITERALS if literal not in flat]
    target = _recipe_lines(bound)
    for block in re.finditer(r"^[ \t]*```yaml[ \t]*\n(.*?)^[ \t]*```", section, re.MULTILINE | re.DOTALL):
        lines = _relative(_recipe_lines(block.group(1)))
        if not lines or not any(_relative(target[i:i + len(lines)]) == lines
                                for i in range(len(target) - len(lines) + 1)):
            problems.append(f"titulares/manual.md:{heading + section.count(chr(10), 0, block.start())}: "
                            f"o bloco yaml não está no binding de {RECIPE_SCENARIO.name}")
    return problems


def recipe_missing_from_manual(root: Path) -> list[str]:
    """recipe_off sobre o manual e o binding do cenário da receita."""
    return recipe_off((root / RECIPE_MANUAL).read_text(encoding="utf-8"), recipe_binding(root))


# "só dígitos" e as variantes: só/somente/apenas, com ou sem "com" e "o(s)", dígito(s) com ou sem acento,
# algarismos, números. Não pega algarismos seguidos de letras ("apenas os algarismos e as letras
# maiúsculas"), que é a chave certa.
ONLY_DIGITS = (r"\b(?:s[óo]|somente|apenas)\s+(?:com\s+)?(?:os?\s+)?(?:d[ií]gitos?|algarismos|n[úu]meros)\b"
               r"(?!\s+e\s+(?:as\s+)?letras)")


def only_digits_in(manual: str) -> list[str]:
    """Onde a seção da receita do manual do TITULARES diz que o documento vai "só dígitos" (ou "só os
    dígitos", "somente números", "apenas algarismos" sem as letras), ou a seção que falta.

    O CNPJ alfanumérico tem letras (IN RFB 2.229/2024), e a chave da receita compara A-Z e 0-9: o texto que
    manda guardar só dígitos faz o cliente tirar as letras do CNPJ, e a pessoa não pareia. Só a seção: o
    parágrafo dos parâmetros é o mesmo nos cinco manuais e nos contratos, e muda junto com eles.
    """
    import re

    section = section_of(manual, RECIPE_HEADING)
    if section is None:
        return [f"titulares: o manual não tem a seção {RECIPE_HEADING!r}"]
    heading = manual.count("\n", 0, manual.index("\n" + RECIPE_HEADING + "\n")) + 2
    return [f"titulares/manual.md:{heading + section.count(chr(10), 0, m.start())}: {' '.join(m.group(0).split())!r}"
            for m in re.finditer(ONLY_DIGITS, section, re.IGNORECASE)]


def only_digits_in_recipe(root: Path) -> list[str]:
    """only_digits_in sobre o manual do TITULARES."""
    return only_digits_in((root / RECIPE_MANUAL).read_text(encoding="utf-8"))


# A metadata das transações do Midaz: no multi-tenant, a fonte embutida pelo grant do Tenant Manager é o
# módulo (`midaz_transaction`) mais o motor (`_mongodb`), e é por esse nome que a assinatura a encontra.
METADATA_SOURCE = "midaz_transaction_mongodb"
OLD_METADATA_SOURCE = "midaz_metadata"


def metadata_source_off(found: dict[str, dict]) -> list[str]:
    """As consultas de um binding de exemplo que ainda leem a metadata pelo nome antigo."""
    return [f"{document}: '{name}' lê `{OLD_METADATA_SOURCE}`; a metadata é `{METADATA_SOURCE}`, o nome que o "
            f"Reporter dá ao grant"
            for document, binding in found.items()
            for name, query in queries_of(binding).items() if query.get("dataSource") == OLD_METADATA_SOURCE]


def old_pix_source_off(found: dict[str, dict]) -> list[str]:
    """As consultas de um binding de exemplo que leem o Pix Lerian pelo nome antigo."""
    return [f"{document}: '{name}' lê `{OLD_PIX_SOURCE}`; o Pix Lerian é `{sorted(LERIAN_PIX_SOURCES)[0]}`"
            for document, binding in found.items()
            for name, query in queries_of(binding).items() if query.get("dataSource") == OLD_PIX_SOURCE]


def stack_sources_off(stacks: dict[str, dict[str, dict]]) -> list[str]:
    """O binding de referência que lê uma fonte JD ou deixa de ler o Pix Lerian (e, no ORIGEM-DESTINO, o TED
    Lerian), e o da receita JD que lê uma fonte da stack Lerian ou deixa de ler as fontes JD (só no EXTRATO e no
    ORIGEM-DESTINO, que leem Pix e TED)."""
    problems = []
    for document in MOVEMENT_DOCUMENTS:
        reference = binding_sources(stacks[REFERENCE_STACK].get(document, {}))
        jd = binding_sources(stacks[JD_STACK].get(document, {}))
        problems += [f"{document}: o binding de referência lê `{s}`, fonte da receita JD"
                     for s in sorted(reference & JD_SOURCES)]
        problems += [f"{document}: o binding de referência não lê o Pix Lerian (`{s}`)"
                     for s in sorted(LERIAN_PIX_SOURCES - reference)]
        if document == "origem-destino":
            problems += [f"{document}: o binding de referência não lê o TED Lerian (`{s}`)"
                         for s in sorted(LERIAN_TED_SOURCES - reference)]
        problems += [f"{document}: o {JD_EXAMPLE} lê `{s}`, da stack Lerian" for s in sorted(jd & LERIAN_SOURCES)]
        if not jd & JD_SOURCES:
            problems.append(f"{document}: o {JD_EXAMPLE} não lê fonte JD nenhuma")
    return problems


def apply_jd_recipe(reference: dict, jd: dict) -> dict:
    """O binding de referência de um documento com a receita JD do IMPLANTACAO.md aplicada: entram as
    consultas do binding.jd.example.yaml que leem uma fonte JD; cada conjunto que a referência declara vazio
    e que o exemplo JD preenche passa a ler como ele (`from` e `fields`); os conjuntos que liam a stack Lerian
    (o Pix Lerian e o TED Lerian) ficam vazios, com o motivo do exemplo, e as consultas dela saem. O resto
    (Midaz, CRM) fica como está na referência."""
    result = copy.deepcopy(reference)
    lerian = {name for name, q in queries_of(reference).items() if q.get("dataSource") in LERIAN_SOURCES}
    added = [copy.deepcopy(q) for q in jd.get("queries") or [] if isinstance(q, dict)
             and q.get("dataSource") in JD_SOURCES]
    result["queries"] = [q for q in result.get("queries") or [] if q.get("name") not in lerian] + added
    example = jd.get("datasets") or {}
    for name, entry in (result.get("datasets") or {}).items():
        if "emptyReason" in entry and "emptyReason" not in example.get(name, {"emptyReason": None}):
            result["datasets"][name] = copy.deepcopy(example[name])
        elif (entry.get("from") or {}).get("query") in lerian:
            result["datasets"][name] = {"emptyReason": (example.get(name) or {}).get("emptyReason")}
    return result


def jd_recipe_off(document: str, reference: dict, jd: dict) -> list[str]:
    """Onde a referência com a receita JD aplicada deixa de ser o binding.jd.example.yaml do documento: a
    consulta, o conjunto ou a chave de topo que difere; e a receita que não moveria nada (nenhum conjunto JD
    preenchido, nenhum conjunto da stack Lerian esvaziado)."""
    result = apply_jd_recipe(reference, jd)
    problems = []
    got, want = queries_of(result), queries_of(jd)
    problems += [f"{document}: a consulta '{name}' da referência com a receita não é a do {JD_EXAMPLE}"
                 for name in sorted(set(got) | set(want)) if got.get(name) != want.get(name)]
    got, want = result.get("datasets") or {}, jd.get("datasets") or {}
    problems += [f"{document}: o conjunto '{name}' da referência com a receita não é o do {JD_EXAMPLE}"
                 for name in sorted(set(got) | set(want)) if got.get(name) != want.get(name)]
    rest = sorted(k for k in set(result) | set(jd) if k not in ("queries", "datasets") and result.get(k) != jd.get(k))
    problems += [f"{document}: '{k}' da referência não é o do {JD_EXAMPLE}" for k in rest]
    # A receita move os dois lados: os conjuntos JD passam a ler uma consulta JD, os da stack Lerian ficam vazios.
    jd_read = {name for name, q in queries_of(result).items() if q.get("dataSource") in JD_SOURCES}
    lerian_read = {name for name, q in queries_of(reference).items() if q.get("dataSource") in LERIAN_SOURCES}
    before = reference.get("datasets") or {}
    filled = [n for n, e in before.items()
              if "emptyReason" in e and ((got.get(n) or {}).get("from") or {}).get("query") in jd_read]
    emptied = [n for n, e in before.items() if (e.get("from") or {}).get("query") in lerian_read]
    if not filled:
        problems.append(f"{document}: a receita não preenche nenhum conjunto JD")
    if not emptied:
        problems.append(f"{document}: a receita não esvazia nenhum conjunto da stack Lerian")
    problems += [f"{document}: o conjunto da stack Lerian '{n}' não fica só com emptyReason"
                 for n in emptied if set(got.get(n) or {}) != {"emptyReason"} or not got[n]["emptyReason"]]
    return problems


# A seção do manual que diz de que fontes o documento lê. É o manual que o tenant vê no Console: uma fonte
# que falta nele é uma fonte que ninguém cadastra antes de assinar, e a consulta sai `dataSourceUnknown`.
SOURCES_HEADING = "## Fontes de dados"
# O checklist da implantação, compartilhado pelos cinco documentos. Fica fora das pastas de documento:
# não entra no pacote da release (tools/release.py, collect), então os manuais do EXTRATO e do
# ORIGEM-DESTINO levam também o passo de adoção.
IMPLANTATION = FAMILY / "IMPLANTACAO.md"
# Quem já assinou e adota a versão que lê a metadata pelo nome novo: a adoção mantém o mapeamento gravado,
# então as duas consultas da metadata continuam no nome antigo até alguém trocar a fonte.
ADOPTION_HEADING = "## Quem vem de uma versão anterior"
ADOPTION_FILES = (IMPLANTATION, FAMILY / "extrato" / "manual.md", FAMILY / "origem-destino" / "manual.md")
# A geração regulatória corta o escopo da instituição pelas tabelas que o plano lê, pelo nome da fonte, e
# recusa com RPT-0181 a tabela de uma fonte que o escopo não cobre. Trocar a fonte sem pôr a nova no escopo
# recusa toda geração, e nem salvar o mapeamento nem a readiness mostram a falta.
ADOPTION_LITERALS = ("`metadados_transacao`", "`taxas_lancamento`", f"`{OLD_METADATA_SOURCE}`",
                     f"`{METADATA_SOURCE}`", "escopo da instituição", "RPT-0181")
# Os passos de adoção, da lista numerada ao fim da seção: as três cópias têm de dizer a mesma coisa. A
# introdução de cada uma fica livre (o IMPLANTACAO.md fala dos dois documentos, cada manual do seu).
ADOPTION_STEPS_START = "\n1. "


def section_of(text: str, heading: str) -> str | None:
    """A seção de um markdown, do título até o próximo `## `; None quando o texto não a tem."""
    start = text.find("\n" + heading + "\n")
    if start < 0:
        return None
    end = text.find("\n## ", start + len(heading) + 1)
    return text[start + 1:] if end < 0 else text[start + 1:end + 1]


def binding_sources(binding: dict) -> set[str]:
    """Os `dataSource` das consultas de um binding (a que compõe, `from`, não tem fonte)."""
    return {q["dataSource"] for q in queries_of(binding).values() if isinstance(q.get("dataSource"), str)}


def sources_off(found: dict[str, dict], manuals: dict[str, str]) -> list[str]:
    """Para cada documento, as fontes do binding de exemplo que a seção "Fontes de dados" do manual não
    cita entre crases, ou a seção que falta."""
    import re

    problems = []
    for document, binding in sorted(found.items()):
        part = section_of(manuals.get(document, ""), SOURCES_HEADING)
        if part is None:
            problems.append(f"{document}: o manual não tem a seção {SOURCES_HEADING!r}")
            continue
        cited = set(re.findall(r"`([^`\n]+)`", part))
        problems += [f"{document}: a seção {SOURCES_HEADING!r} do manual não cita a fonte `{source}`"
                     for source in sorted(binding_sources(binding) - cited)]
    return problems


def sources_missing_from_manuals(root: Path) -> list[str]:
    """sources_off sobre os bindings de exemplo e os manuais do SIMBA, nos dois bindings que um cliente roda (o
    da receita JD lê o mesmo manual)."""
    problems: list[str] = []
    for found in binding_stacks(root).values():
        problems += sources_off(found, {document: (root / FAMILY / document / "manual.md").read_text(encoding="utf-8")
                                        for document in found})
    return list(dict.fromkeys(problems))


def binding_tables(binding: dict) -> dict[str, set[str]]:
    """As tabelas que as consultas de um binding leem, por fonte (nas fontes MongoDB, as coleções): a `table`
    da consulta e a de cada junção com tabela. A junção com outra consulta (`join[].query`) não lê tabela."""
    tables: dict[str, set[str]] = {}
    for query in queries_of(binding).values():
        if not isinstance(query.get("dataSource"), str):
            continue
        joined = [j.get("table") for j in query.get("join") or [] if isinstance(j, dict)]
        tables.setdefault(query["dataSource"], set()).update(
            t for t in [query.get("table"), *joined] if isinstance(t, str))
    return tables


def source_items(part: str) -> dict[str, str]:
    """Os itens de lista de uma seção, pela fonte que abre cada um entre crases (`` - `fonte` ``), com as linhas
    de continuação do item."""
    import re

    items: dict[str, str] = {}
    for m in re.finditer(r"^- `([^`\n]+)`.*(?:\n(?!- |\n).*)*", part, re.MULTILINE):
        items.setdefault(m.group(1), m.group(0))
    return items


def tables_off(found: dict[str, dict], manuals: dict[str, str]) -> list[str]:
    """Para cada documento, as tabelas que o binding de exemplo lê de uma fonte e que o item dessa fonte, na
    seção "Fontes de dados" do manual, não cita entre crases. Só o item da própria fonte vale: `transaction`
    citada no item de outra fonte não diz que a consulta a lê desta. A seção ou a fonte que falta ficam com
    sources_off."""
    import re

    problems = []
    for document, binding in sorted(found.items()):
        part = section_of(manuals.get(document, ""), SOURCES_HEADING)
        if part is None:
            continue
        cited = set(re.findall(r"`([^`\n]+)`", part))
        items = source_items(part)
        for source, tables in sorted(binding_tables(binding).items()):
            if source not in cited:
                continue
            if source not in items:
                problems.append(f"{document}: a seção {SOURCES_HEADING!r} do manual não tem um item da fonte "
                                f"`{source}`")
                continue
            listed = set(re.findall(r"`([^`\n]+)`", items[source]))
            problems += [f"{document}: o item da fonte `{source}` na seção {SOURCES_HEADING!r} do manual não cita "
                         f"a tabela `{table}`" for table in sorted(tables - listed)]
    return problems


def tables_missing_from_manuals(root: Path) -> list[str]:
    """tables_off sobre os bindings de exemplo e os manuais do SIMBA, nos dois bindings que um cliente roda."""
    problems: list[str] = []
    for found in binding_stacks(root).values():
        problems += tables_off(found, {document: (root / FAMILY / document / "manual.md").read_text(encoding="utf-8")
                                       for document in found})
    return list(dict.fromkeys(problems))


def adoption_off(texts: dict[str, str | None]) -> list[str]:
    """Os arquivos cujo passo de adoção não manda trocar a fonte de `metadados_transacao` e de
    `taxas_lancamento` para o nome novo, nem pôr a fonte nova no escopo da instituição antes (RPT-0181): o
    arquivo que falta, a seção que falta, o literal que falta."""
    problems = []
    for name, text in texts.items():
        if text is None:
            problems.append(f"{name}: não existe")
            continue
        part = section_of(text, ADOPTION_HEADING)
        if part is None:
            problems.append(f"{name}: não tem a seção {ADOPTION_HEADING!r}")
            continue
        # O literal de mais de uma palavra pode quebrar de linha no texto: compara-se com os espaços colapsados.
        flat = " ".join(part.split())
        problems += [f"{name}: o passo de adoção não cita {literal}" for literal in ADOPTION_LITERALS
                     if literal not in flat]
    return problems


def adoption_missing(root: Path) -> list[str]:
    """adoption_off sobre o IMPLANTACAO.md e os manuais do EXTRATO e do ORIGEM-DESTINO."""
    return adoption_off(adoption_texts(root))


def adoption_texts(root: Path) -> dict[str, str | None]:
    """O texto de cada arquivo que leva o passo de adoção, ou None quando o arquivo falta."""
    return {str(path): (root / path).read_text(encoding="utf-8") if (root / path).is_file() else None
            for path in ADOPTION_FILES}


def adoption_steps(text: str | None) -> str | None:
    """Os passos da seção de adoção, da lista numerada ao fim da seção; None sem a seção ou sem a lista."""
    part = section_of(text or "", ADOPTION_HEADING)
    start = -1 if part is None else part.find(ADOPTION_STEPS_START)
    return None if start < 0 else part[start + 1:]


def adoption_copies_off(texts: dict[str, str | None]) -> list[str]:
    """As cópias cujos passos de adoção não são, byte a byte, os do IMPLANTACAO.md: o manual do EXTRATO ou do
    ORIGEM-DESTINO que diz outra coisa, ou a cópia sem a lista numerada."""
    steps = {name: adoption_steps(text) for name, text in texts.items()}
    problems = [f"{name}: a seção {ADOPTION_HEADING!r} não tem a lista numerada dos passos"
                for name, found in steps.items() if found is None]
    reference = steps.get(str(IMPLANTATION))
    if reference is None:
        return problems
    return problems + [f"{name}: os passos de adoção diferem dos de {IMPLANTATION}"
                       for name, found in steps.items() if found is not None and found != reference]


def adoption_copies_differ(root: Path) -> list[str]:
    """adoption_copies_off sobre o IMPLANTACAO.md e os manuais do EXTRATO e do ORIGEM-DESTINO."""
    return adoption_copies_off(adoption_texts(root))


# O checklist da implantação, antes de assinar. A geração e a prévia de consulta cortam o escopo da instituição
# por TODA tabela que o plano lê, inclusive a lida por junção (`transfer_initiations` do Pix lerian) e a consulta
# só juntada por outra, e recusam com RPT-0181 a que ele não cobre; no CRM, o escopo nomeia a organização por
# `organization_id`. Nem salvar o mapeamento nem a readiness mostram a falta, então o checklist diz o item.
CHECKLIST_HEADING = "## Antes de assinar os arquivos"
CHECKLIST_SCOPE_LITERALS = ("escopo da instituição", "RPT-0181", "lidas por junção", "`transfer_initiations`",
                            "`organization_id`")
# A seção "Fontes de dados" de cada manual aponta para a mesma regra: cada fonte da lista entra no escopo, e
# como ele se edita (o AGENCIAS e o CONTAS não têm outro texto sobre o escopo, e o checklist não vai na release).
SOURCES_SCOPE_LITERALS = ("escopo da instituição", "RPT-0181", "`organization_id`",
                          "`PUT /v1/institutions/{institutionId}`")


def checklist_scope_off(text: str | None) -> list[str]:
    """O que o checklist "Antes de assinar os arquivos" do IMPLANTACAO.md não diz do escopo da instituição: o
    arquivo que falta, a seção que falta, o literal que falta."""
    if text is None:
        return [f"{IMPLANTATION}: não existe"]
    part = section_of(text, CHECKLIST_HEADING)
    if part is None:
        return [f"{IMPLANTATION}: não tem a seção {CHECKLIST_HEADING!r}"]
    flat = " ".join(part.split())
    return [f"{IMPLANTATION}: o checklist não cita {literal}" for literal in CHECKLIST_SCOPE_LITERALS
            if literal not in flat]


def checklist_scope_missing(root: Path) -> list[str]:
    """checklist_scope_off sobre o IMPLANTACAO.md."""
    path = root / IMPLANTATION
    return checklist_scope_off(path.read_text(encoding="utf-8") if path.is_file() else None)


def sources_scope_off(manuals: dict[str, str]) -> list[str]:
    """Os manuais cuja seção "Fontes de dados" não diz que as fontes entram no escopo da instituição. A seção
    que falta fica com sources_off."""
    problems = []
    for document, manual in sorted(manuals.items()):
        part = section_of(manual, SOURCES_HEADING)
        if part is None:
            continue
        flat = " ".join(part.split())
        problems += [f"{document}: a seção {SOURCES_HEADING!r} do manual não cita {literal}"
                     for literal in SOURCES_SCOPE_LITERALS if literal not in flat]
    return problems


def sources_scope_missing(root: Path) -> list[str]:
    """sources_scope_off sobre os manuais do SIMBA."""
    return sources_scope_off({document: (root / FAMILY / document / "manual.md").read_text(encoding="utf-8")
                              for document in bindings(root)})


class SimbaBindings(unittest.TestCase):
    def _in_every_stack(self, check) -> None:
        """A conferência vale para os dois bindings que um cliente roda: o de referência e o da receita JD."""
        for stack, found in binding_stacks(ROOT).items():
            with self.subTest(binding=stack):
                self.assertEqual([], check(found))

    def test_o_catalogo_tem_documentos_do_simba(self) -> None:
        # Controle positivo: sem documento nenhum, as conferências abaixo passariam vazias.
        self.assertEqual({"agencias", "contas", "titulares", "extrato", "origem-destino"}, set(bindings(ROOT)))
        # Sem o binding da receita JD, as conferências da receita passariam sobre a referência.
        self.assertEqual(set(MOVEMENT_DOCUMENTS), set(jd_bindings(ROOT)))

    def test_a_mesma_consulta_tem_o_mesmo_texto(self) -> None:
        self._in_every_stack(divergent_queries)

    def test_todo_documento_declara_as_contas_do_caso(self) -> None:
        self._in_every_stack(missing_case_accounts)

    def test_so_entra_a_cotitularidade_que_cruza_o_periodo(self) -> None:
        self._in_every_stack(coholder_period_off)

    def test_parte_sem_inicio_do_vinculo_nao_recusa_o_titulares(self) -> None:
        self.assertEqual([], part_start_required(contracts(ROOT)))

    def test_quem_le_as_contas_do_caso_le_as_de_cotitular(self) -> None:
        self._in_every_stack(coholder_accounts_missing)

    def test_toda_consulta_de_cliente_chega_aos_investigados(self) -> None:
        self._in_every_stack(unscoped_queries)

    def test_reservas_e_liberacoes_ficam_fora(self) -> None:
        self._in_every_stack(holds_not_excluded)

    def test_operacao_de_valor_zero_vira_linha(self) -> None:
        self._in_every_stack(zero_entries_dropped)

    def test_o_saldo_do_contas_conta_o_cheque_especial(self) -> None:
        self.assertEqual([], overdraft_left_out(bindings(ROOT)))

    def test_todo_cenario_de_gabarito_traz_as_quebras(self) -> None:
        self.assertTrue(any((ROOT / GOLDEN).glob("*/scenario.json")), "nenhum cenário de gabarito")
        self.assertEqual([], scenarios_without_mutants(ROOT))

    def test_pais_e_uf_do_titular_seguem_a_tabela(self) -> None:
        self.assertEqual([], country_names_mismatch(bindings(ROOT)))

    def test_o_contrato_recusa_uf_e_pais_sem_traducao(self) -> None:
        self.assertEqual([], domicile_rules_missing(contracts(ROOT)))

    def test_a_regra_da_uf_recusa_sigla_com_lixo_e_deixa_passar_a_ausente(self) -> None:
        self.assertEqual([], uf_rule_lets_through(contracts(ROOT)))

    def test_a_tabela_de_codigos_da_uf_segue_a_tabela_de_uf(self) -> None:
        self.assertEqual([], uf_codes_off())

    def test_sem_conta_nenhuma_o_cadastro_nao_sai(self) -> None:
        self.assertEqual([], empty_case_rules_off(contracts(ROOT)))

    def test_tipo_de_conta_da_ted_recebida_so_onde_a_in_casa(self) -> None:
        # A TED recebida da JD está só no binding da receita JD.
        self.assertEqual([], ted_account_type_off(binding_stacks(ROOT)[JD_STACK]))

    def test_case_em_fonte_postgres_le_coluna_simples(self) -> None:
        self._in_every_stack(plain_computes_off)

    def test_tipo_de_conta_da_ted_lerian_so_onde_a_in_casa(self) -> None:
        # O TED Lerian está só no binding de referência.
        self.assertEqual([], pix_account_type_off(binding_stacks(ROOT)[REFERENCE_STACK], TED_LERIAN_ACCOUNT_QUERIES))

    def test_tipo_de_conta_do_pix_so_onde_a_in_casa(self) -> None:
        for stack, found in binding_stacks(ROOT).items():
            with self.subTest(binding=stack):
                self.assertEqual([], pix_account_type_off(found, PIX_ACCOUNT_QUERIES[stack]))

    def test_tipo_da_chave_pix_no_codigo_da_in(self) -> None:
        for stack, found in binding_stacks(ROOT).items():
            with self.subTest(binding=stack):
                self.assertEqual([], pix_key_type_off(found, PIX_KEY_QUERIES[stack]))

    def test_referencia_le_a_stack_lerian_e_a_receita_jd_as_fontes_jd(self) -> None:
        self.assertEqual([], stack_sources_off(binding_stacks(ROOT)))

    def test_nenhum_binding_le_o_pix_lerian_pelo_nome_antigo(self) -> None:
        self._in_every_stack(old_pix_source_off)

    def test_a_receita_jd_reproduz_o_binding_jd(self) -> None:
        reference, jd = bindings(ROOT), jd_bindings(ROOT)
        self.assertEqual(set(MOVEMENT_DOCUMENTS), set(jd))
        for document in MOVEMENT_DOCUMENTS:
            with self.subTest(document=document):
                self.assertEqual([], jd_recipe_off(document, reference[document], jd[document]))

    def test_os_lancamentos_do_od_sao_os_do_extrato(self) -> None:
        self.assertEqual([], entries_mismatch(contracts(ROOT)))

    def test_campos_que_o_template_supoe_presentes_sao_obrigatorios(self) -> None:
        self.assertEqual([], required_fields_off(contracts(ROOT)))

    def test_numero_da_conta_nao_aceita_tab_cr_nem_lf(self) -> None:
        self.assertEqual([], account_patterns_off(contracts(ROOT)))

    def test_renda_e_faturamento_so_saem_em_brl(self) -> None:
        self.assertEqual([], currency_rules_off(contracts(ROOT)))

    def test_moeda_so_de_quem_imprime_a_renda(self) -> None:
        self.assertEqual([], party_currency_scope_off(contracts(ROOT), bindings(ROOT)["titulares"]))

    def test_moeda_do_procurador_que_recusa_e_pega(self) -> None:
        found = copy.deepcopy(contracts(ROOT))
        for r in found["titulares"]["rules"]:
            if r.get("id") == "moeda-do-faturamento-partes":
                r["appliesTo"] = "cadastro_partes"
        self.assertIn("titulares: 'cadastro_partes.moedaFaturamento' = 'USD' recusaria um procurador, que não imprime a renda",
                      party_currency_scope_off(found, bindings(ROOT)["titulares"]))

    def test_moeda_lida_de_todas_as_partes_e_pega(self) -> None:
        binding = copy.deepcopy(bindings(ROOT)["titulares"])
        for q in binding["queries"]:
            if q.get("name") == "cotitulares_documentos":
                q["filters"] = [c for c in q["filters"] if c.get("field") != "related_parties.role"]
        self.assertIn("titulares: 'cotitulares_documentos' não se restringe aos cotitulares (PRIMARY_HOLDER)",
                      party_currency_scope_off(contracts(ROOT), binding))

    def test_texto_que_passa_pelo_ascii_tem_o_pattern_do_macro(self) -> None:
        self.assertEqual([], ascii_fields_off(ROOT, contracts(ROOT)))

    def test_identificador_da_metadata_nao_parte_o_registro(self) -> None:
        self.assertEqual([], raw_metadata_unguarded(contracts(ROOT)))

    def test_txid_nao_parte_o_registro(self) -> None:
        self.assertEqual([], txid_unguarded(contracts(ROOT)))

    def test_lancamentos_ordenam_pela_transacao(self) -> None:
        self.assertEqual([], entry_grain_off(contracts(ROOT)))

    def test_periodo_invertido_e_recusado(self) -> None:
        self.assertEqual([], reversed_period_allowed(contracts(ROOT)))

    def test_agencia_fora_do_cadastro_recusa_a_geracao(self) -> None:
        self.assertEqual([], unregistered_agency_allowed(ROOT))

    def test_agencia_fora_do_cadastro_sem_recusa_e_pega(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / FAMILY / "agencias"
            target.mkdir(parents=True)
            text = (ROOT / FAMILY / "agencias" / "template.tpl").read_text(encoding="utf-8")
            (target / "template.tpl").write_text(text.replace("{% fail ", "{% comment ", 1), encoding="utf-8")
            self.assertEqual(["agencias: agência fora do cadastro de agências não recusa a geração nos dois laços"],
                             unregistered_agency_allowed(Path(tmp)))

    def test_so_o_cambio_declarado_sim_le_o_campo_da_pessoa(self) -> None:
        self.assertEqual([], exchange_refusal_off(ROOT))

    def test_titulares_manual_carries_the_client_base_recipe(self) -> None:
        self.assertEqual([], recipe_missing_from_manual(ROOT))

    def test_titulares_recipe_never_says_only_digits(self) -> None:
        self.assertEqual([], only_digits_in_recipe(ROOT))

    def test_every_simba_contract_declares_its_delivery_file_name(self) -> None:
        found = contracts(ROOT)
        self.assertEqual({"agencias", "contas", "titulares", "extrato", "origem-destino"}, set(found))
        self.assertEqual([], delivery_file_name_off(found))

    def test_no_simba_binding_reads_midaz_metadata(self) -> None:
        self._in_every_stack(metadata_source_off)

    def test_every_manual_cites_the_sources_of_its_binding(self) -> None:
        self.assertEqual([], sources_missing_from_manuals(ROOT))

    def test_every_manual_cites_the_tables_of_each_source(self) -> None:
        self.assertEqual([], tables_missing_from_manuals(ROOT))

    def test_adoption_tells_to_switch_the_metadata_source(self) -> None:
        self.assertEqual([], adoption_missing(ROOT))

    def test_adoption_steps_are_the_same_in_every_copy(self) -> None:
        # Controle positivo: as três cópias têm a lista, senão a comparação passaria vazia.
        self.assertTrue(all(adoption_steps(text) for text in adoption_texts(ROOT).values()))
        self.assertEqual([], adoption_copies_differ(ROOT))

    def test_checklist_puts_every_read_table_in_the_institution_scope(self) -> None:
        self.assertEqual([], checklist_scope_missing(ROOT))

    def test_every_manual_points_its_sources_to_the_institution_scope(self) -> None:
        self.assertEqual([], sources_scope_missing(ROOT))

    def test_a_chave_certa_da_receita_nao_e_pega(self) -> None:
        # Algarismos COM as letras é a chave certa (a seção diz isso duas vezes, na chave e na base acima
        # do teto): o padrão de "só dígitos" não pode pegar essas frases.
        section = " ".join(section_of((ROOT / RECIPE_MANUAL).read_text(encoding="utf-8"), RECIPE_HEADING).split())
        right = ("apenas os algarismos e as letras maiúsculas", "apenas algarismos e letras maiúsculas")
        for phrase in right:
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, section)
        self.assertEqual([], only_digits_in(f"\n{RECIPE_HEADING}\n\n" + "\n".join(right) + "\n"))


class Mutations(unittest.TestCase):
    """Cada conferência acima, vista recusando: uma quebra deliberada numa cópia."""

    def setUp(self) -> None:
        self.found = bindings(ROOT)
        self.assertIn("contas", self.found)
        # O binding da receita JD: as consultas do Pix JD e da TED via JD estão só nele.
        self.jd = binding_stacks(ROOT)[JD_STACK]
        self.assertIn("pix_jd_envios", queries_of(self.jd["origem-destino"]))

    def test_nome_da_entrega_com_extensao_maiuscula_e_pego(self) -> None:
        found = {"contas": {"filing": {"fileName": "{caso}_CONTAS.TXT"}}}
        self.assertEqual(["contas: filing.fileName é '{caso}_CONTAS.TXT', e o da entrega é '{caso}_CONTAS.txt'"],
                         delivery_file_name_off(found))

    def test_nome_da_entrega_com_hifen_no_origem_destino_e_pego(self) -> None:
        found = {"origem-destino": {"filing": {"fileName": "{caso}_ORIGEM-DESTINO.txt"}}}
        self.assertEqual(["origem-destino: filing.fileName é '{caso}_ORIGEM-DESTINO.txt', e o da entrega é "
                          "'{caso}_ORIGEM_DESTINO.txt'"], delivery_file_name_off(found))

    def test_contrato_sem_nome_da_entrega_e_pego(self) -> None:
        found = {"agencias": {"filing": {"period": ["caso"]}}}
        self.assertEqual(["agencias: filing.fileName é None, e o da entrega é '{caso}_AGENCIAS.txt'"],
                         delivery_file_name_off(found))

    def test_metadata_lida_pelo_nome_antigo_e_pega(self) -> None:
        found = copy.deepcopy(self.found)
        queries_of(found["origem-destino"])["taxas_lancamento"]["dataSource"] = OLD_METADATA_SOURCE
        self.assertEqual(["origem-destino: 'taxas_lancamento' lê `midaz_metadata`; a metadata é "
                          "`midaz_transaction_mongodb`, o nome que o Reporter dá ao grant"],
                         metadata_source_off({"origem-destino": found["origem-destino"]}))

    def test_pix_lerian_lido_pelo_nome_antigo_e_pego(self) -> None:
        found = copy.deepcopy(self.found)
        queries_of(found["extrato"])["pix_lerian_envios_txid"]["dataSource"] = OLD_PIX_SOURCE
        self.assertEqual(["extrato: 'pix_lerian_envios_txid' lê `pix_lerian`; o Pix Lerian é `spi`"],
                         old_pix_source_off(found))

    def test_consulta_jd_de_volta_na_referencia_e_pega(self) -> None:
        stacks = copy.deepcopy(binding_stacks(ROOT))
        stacks[REFERENCE_STACK]["origem-destino"]["queries"].append(queries_of(self.jd["origem-destino"])["ted_enviadas"])
        self.assertEqual(["origem-destino: o binding de referência lê `bank_transfer`, fonte da receita JD"],
                         stack_sources_off(stacks))

    def test_consulta_do_midaz_mudada_so_na_referencia_e_pega(self) -> None:
        # A receita copia da referência tudo o que não é Pix nem TED: uma consulta do Midaz que muda só num dos
        # dois arquivos faz o cliente JD ler outra coisa que o cliente Lerian.
        reference = copy.deepcopy(self.found["origem-destino"])
        queries_of(reference)["pernas_lancamento"]["filters"].append({"field": "status", "operator": "eq",
                                                                      "values": ["APPROVED"]})
        self.assertEqual(["origem-destino: a consulta 'pernas_lancamento' da referência com a receita não é a do "
                          f"{JD_EXAMPLE}"], jd_recipe_off("origem-destino", reference, self.jd["origem-destino"]))

    def test_conjunto_do_pix_lerian_preenchido_no_exemplo_jd_e_pego(self) -> None:
        jd = copy.deepcopy(self.jd["extrato"])
        jd["datasets"]["trilho_pix_lerian_recebimentos"] = copy.deepcopy(
            self.found["extrato"]["datasets"]["trilho_pix_lerian_recebimentos"])
        problems = jd_recipe_off("extrato", self.found["extrato"], jd)
        self.assertIn("extrato: o conjunto da stack Lerian 'trilho_pix_lerian_recebimentos' não fica só com emptyReason",
                      problems)

    def _manuals(self) -> dict[str, str]:
        return {document: (ROOT / FAMILY / document / "manual.md").read_text(encoding="utf-8")
                for document in self.found}

    def test_fonte_que_a_secao_do_manual_nao_cita_e_pega(self) -> None:
        # O `pix_jd` é lido pelo binding da receita JD, que usa o mesmo manual.
        manuals = self._manuals()
        part = section_of(manuals["origem-destino"], SOURCES_HEADING)
        self.assertIn("`pix_jd`", part)
        manuals["origem-destino"] = manuals["origem-destino"].replace(part, part.replace("`pix_jd`", "pix_jd"), 1)
        self.assertEqual([f"origem-destino: a seção {SOURCES_HEADING!r} do manual não cita a fonte `pix_jd`"],
                         sources_off(self.jd, manuals))

    def test_fonte_citada_so_fora_da_secao_e_pega(self) -> None:
        manuals = self._manuals()
        part = section_of(manuals["extrato"], SOURCES_HEADING)
        self.assertIn("`spi`", part)
        # A fonte continua citada no item 6 do mapeamento, fora da seção: só a da seção vale.
        manuals["extrato"] = manuals["extrato"].replace(part, part.replace("`spi`", "o Pix da Lerian"), 1)
        self.assertIn("`spi`", manuals["extrato"])
        self.assertEqual([f"extrato: a seção {SOURCES_HEADING!r} do manual não cita a fonte `spi`"],
                         sources_off(self.found, manuals))

    def test_manual_sem_a_secao_das_fontes_e_pego(self) -> None:
        manuals = self._manuals()
        manuals["agencias"] = manuals["agencias"].replace(SOURCES_HEADING + "\n", "## Fontes\n", 1)
        self.assertEqual([f"agencias: o manual não tem a seção {SOURCES_HEADING!r}"], sources_off(self.found, manuals))

    def test_fonte_nova_no_binding_sem_o_manual_e_pega(self) -> None:
        found = copy.deepcopy(self.found)
        queries_of(found["titulares"])["contas_do_caso"]["dataSource"] = "fonte_nova"
        self.assertEqual([f"titulares: a seção {SOURCES_HEADING!r} do manual não cita a fonte `fonte_nova`"],
                         sources_off(found, self._manuals()))

    def test_tabela_lida_por_juncao_que_o_item_nao_cita_e_pega(self) -> None:
        self.assertIn("transfer_initiations", {j.get("table") for q in queries_of(self.found["extrato"]).values()
                                               if q.get("dataSource") == "spi" for j in q.get("join") or []})
        manuals = self._manuals()
        part = section_of(manuals["extrato"], SOURCES_HEADING)
        item = source_items(part)["spi"]
        self.assertIn("`transfer_initiations`", item)
        mutated = part.replace(item, item.replace("`transfer_initiations`", "transfer_initiations"), 1)
        manuals["extrato"] = manuals["extrato"].replace(part, mutated, 1)
        self.assertEqual([f"extrato: o item da fonte `spi` na seção {SOURCES_HEADING!r} do manual não cita a "
                          "tabela `transfer_initiations`"], tables_off(self.found, manuals))

    def test_tabela_citada_so_no_item_de_outra_fonte_e_pega(self) -> None:
        manuals = self._manuals()
        part = section_of(manuals["origem-destino"], SOURCES_HEADING)
        item = source_items(part)["midaz_transaction"]
        self.assertIn("`transaction`", item)
        mutated = part.replace(item, item.replace("`transaction`", "transaction"), 1)
        # `transaction` continua citada na seção, nos itens de `midaz_transaction_mongodb` e de `pix_jd`.
        self.assertIn("`transaction`", mutated)
        manuals["origem-destino"] = manuals["origem-destino"].replace(part, mutated, 1)
        self.assertEqual([f"origem-destino: o item da fonte `midaz_transaction` na seção {SOURCES_HEADING!r} do "
                          "manual não cita a tabela `transaction`"], tables_off(self.found, manuals))

    def test_fonte_sem_item_proprio_na_secao_e_pega(self) -> None:
        manuals = self._manuals()
        part = section_of(manuals["agencias"], SOURCES_HEADING)
        self.assertIn("\n- `plugin_crm` ", part)
        mutated = part.replace("\n- `plugin_crm` ", "\n- O CRM do Midaz, em `plugin_crm` ", 1)
        manuals["agencias"] = manuals["agencias"].replace(part, mutated, 1)
        self.assertEqual([], sources_off(self.found, manuals))
        self.assertEqual([f"agencias: a seção {SOURCES_HEADING!r} do manual não tem um item da fonte `plugin_crm`"],
                         tables_off(self.found, manuals))

    def test_passo_de_adocao_sem_uma_das_consultas_e_pego(self) -> None:
        texts = {str(path): (ROOT / path).read_text(encoding="utf-8") for path in ADOPTION_FILES}
        name = str(IMPLANTATION)
        part = section_of(texts[name], ADOPTION_HEADING)
        self.assertIn("`taxas_lancamento`", part)
        texts[name] = texts[name].replace(part, part.replace("`taxas_lancamento`", "a outra consulta"), 1)
        self.assertEqual([f"{name}: o passo de adoção não cita `taxas_lancamento`"], adoption_off(texts))

    def test_passo_de_adocao_sem_o_nome_antigo_e_pego(self) -> None:
        texts = {str(path): (ROOT / path).read_text(encoding="utf-8") for path in ADOPTION_FILES}
        name = str(FAMILY / "origem-destino" / "manual.md")
        part = section_of(texts[name], ADOPTION_HEADING)
        self.assertIn(f"`{OLD_METADATA_SOURCE}`", part)
        texts[name] = texts[name].replace(part, part.replace(f"`{OLD_METADATA_SOURCE}`", "o nome antigo"), 1)
        self.assertEqual([f"{name}: o passo de adoção não cita `{OLD_METADATA_SOURCE}`"], adoption_off(texts))

    def test_manual_sem_o_passo_de_adocao_e_pego(self) -> None:
        texts = {str(path): (ROOT / path).read_text(encoding="utf-8") for path in ADOPTION_FILES}
        name = str(FAMILY / "extrato" / "manual.md")
        texts[name] = texts[name].replace(ADOPTION_HEADING + "\n", "## Versões anteriores\n", 1)
        self.assertEqual([f"{name}: não tem a seção {ADOPTION_HEADING!r}"], adoption_off(texts))

    def test_implantacao_que_falta_e_pega(self) -> None:
        self.assertEqual([f"{IMPLANTATION}: não existe"], adoption_off({str(IMPLANTATION): None}))

    def test_passo_de_adocao_sem_o_escopo_da_instituicao_e_pego(self) -> None:
        texts = adoption_texts(ROOT)
        name = str(FAMILY / "extrato" / "manual.md")
        part = section_of(texts[name], ADOPTION_HEADING)
        self.assertIn("RPT-0181", part)
        texts[name] = texts[name].replace(part, part.replace("RPT-0181", "um erro"), 1)
        self.assertEqual([f"{name}: o passo de adoção não cita RPT-0181"], adoption_off(texts))

    def test_passos_de_adocao_diferentes_numa_copia_sao_pegos(self) -> None:
        texts = adoption_texts(ROOT)
        name = str(FAMILY / "origem-destino" / "manual.md")
        steps = adoption_steps(texts[name])
        self.assertIn("RPT-0181", steps)
        # A cópia continua citando tudo o que adoption_off exige: só a identidade das cópias a pega.
        texts[name] = texts[name].replace(steps, steps.replace("RPT-0181", "RPT-0181 (ou outro erro)"), 1)
        self.assertEqual([], adoption_off(texts))
        self.assertEqual([f"{name}: os passos de adoção diferem dos de {IMPLANTATION}"], adoption_copies_off(texts))

    def test_copia_sem_a_lista_de_passos_de_adocao_e_pega(self) -> None:
        texts = adoption_texts(ROOT)
        name = str(FAMILY / "extrato" / "manual.md")
        steps = adoption_steps(texts[name])
        texts[name] = texts[name].replace(steps, steps.replace("1. ", "- ", 1), 1)
        self.assertEqual([f"{name}: a seção {ADOPTION_HEADING!r} não tem a lista numerada dos passos"],
                         adoption_copies_off(texts))

    def test_checklist_sem_o_escopo_da_instituicao_e_pego(self) -> None:
        text = (ROOT / IMPLANTATION).read_text(encoding="utf-8")
        part = section_of(text, CHECKLIST_HEADING)
        self.assertIn("RPT-0181", part)
        # O RPT-0181 segue citado nas outras seções do arquivo (ordem, adoção): só a do checklist conta.
        mutated = text.replace(part, part.replace("RPT-0181", "um erro"), 1)
        self.assertIn("RPT-0181", mutated)
        self.assertEqual([f"{IMPLANTATION}: o checklist não cita RPT-0181"], checklist_scope_off(mutated))

    def test_checklist_sem_a_tabela_lida_por_juncao_e_pego(self) -> None:
        text = (ROOT / IMPLANTATION).read_text(encoding="utf-8")
        part = section_of(text, CHECKLIST_HEADING)
        mutated = text.replace(part, part.replace("`transfer_initiations`", "a iniciação do Pix"), 1)
        self.assertEqual([f"{IMPLANTATION}: o checklist não cita `transfer_initiations`"],
                         checklist_scope_off(mutated))

    def test_implantacao_sem_o_checklist_e_pega(self) -> None:
        text = (ROOT / IMPLANTATION).read_text(encoding="utf-8").replace(
            CHECKLIST_HEADING + "\n", "## Antes de assinar\n", 1)
        self.assertEqual([f"{IMPLANTATION}: não tem a seção {CHECKLIST_HEADING!r}"], checklist_scope_off(text))
        self.assertEqual([f"{IMPLANTATION}: não existe"], checklist_scope_off(None))

    def test_fontes_sem_o_escopo_da_instituicao_e_pega(self) -> None:
        manuals = self._manuals()
        part = section_of(manuals["contas"], SOURCES_HEADING)
        self.assertIn("escopo da instituição", part)
        manuals["contas"] = manuals["contas"].replace(part, part.replace("escopo da instituição", "cadastro"), 1)
        self.assertEqual([f"contas: a seção {SOURCES_HEADING!r} do manual não cita escopo da instituição"],
                         sources_scope_off(manuals))

    def test_telefone_e_email_trocados_na_chave_do_pix_jd_sao_pegos(self) -> None:
        found = copy.deepcopy(self.jd)
        when = _compute(queries_of(found["origem-destino"])["pix_jd_envios"], "tipo_chave")["case"]["when"]
        when["2"], when["3"] = when["3"], when["2"]
        self.assertEqual(1, len(pix_key_type_off(found, PIX_KEY_QUERIES[JD_STACK])))

    def test_chave_do_pix_jd_lida_da_outra_parte_e_pega(self) -> None:
        found = copy.deepcopy(self.jd)
        queries_of(found["origem-destino"])["pix_jd_envios"]["select"].append("payer_key")
        found["origem-destino"]["datasets"]["trilho_pix_jd_envios"]["fields"]["chave"]["column"] = "payer_key"
        self.assertEqual(["origem-destino: a chave de 'pix_jd_envios' não sai de payee_key"],
                         pix_key_type_off(found, PIX_KEY_QUERIES[JD_STACK]))

    def test_chave_do_pix_lerian_sem_a_iniciacao_e_pega(self) -> None:
        found = copy.deepcopy(self.found)
        queries_of(found["extrato"])["pix_lerian_envios_txid"]["join"] = []
        self.assertEqual(["extrato: 'pix_lerian_envios_txid' não traz a chave da iniciação do Pix "
                          "(transfer_initiations por initiation_id, left)"],
                         pix_key_type_off(found, PIX_KEY_QUERIES[REFERENCE_STACK]))

    def test_um_filtro_a_menos_numa_copia_da_consulta_e_pego(self) -> None:
        found = copy.deepcopy(self.found)
        query = queries_of(found["contas"])[CASE_ACCOUNTS]
        query["filters"] = query["filters"][1:]
        self.assertTrue(any(p.startswith(CASE_ACCOUNTS) for p in divergent_queries(found)))

    def test_documento_sem_as_contas_do_caso_e_pego(self) -> None:
        found = copy.deepcopy(self.found)
        found["contas"]["queries"] = [q for q in found["contas"]["queries"] if q.get("name") != CASE_ACCOUNTS]
        self.assertIn("contas", missing_case_accounts(found))

    def test_consulta_que_perde_a_cadeia_ate_os_investigados_e_pega(self) -> None:
        # `lancamentos` chega a `documentos` pela consulta `contas_do_caso`; trocada pela
        # consulta da instituicao, que nao le cliente, a cadeia se perde.
        found = copy.deepcopy(self.found)
        query = queries_of(found["contas"])["lancamentos"]
        for condition in query["filters"]:
            for value in condition.get("values") or []:
                if isinstance(value, dict) and value.get("query") in (CASE_ACCOUNTS, COHOLDER_ACCOUNTS):
                    value["query"] = "declarante"
        self.assertTrue(any("'lancamentos'" in p for p in unscoped_queries(found)))

    def test_inicio_do_vinculo_obrigatorio_e_pego(self) -> None:
        found = contracts(ROOT)
        for d in found["titulares"]["datasets"]:
            if d.get("name") == "partes":
                for f in d["fields"]:
                    if f.get("name") == "dataInicio":
                        f["required"] = True
        self.assertEqual(["titulares: 'partes.dataInicio' não é opcional; a parte sem start_date recusa o arquivo"],
                         part_start_required(found))

    def test_ex_cotitular_de_antes_do_periodo_e_pego(self) -> None:
        found = copy.deepcopy(self.found)
        query = queries_of(found["contas"])["cotitular_encerrado"]
        query["filters"] = [c for c in query["filters"] if c.get("field") != "related_parties.end_date"]
        self.assertEqual(["contas: 'cotitular_encerrado' não lê o início no período e o fim no período da "
                          "cotitularidade"], coholder_period_off(found))

    def test_cotitularidade_vigente_fora_da_uniao_e_pega(self) -> None:
        found = copy.deepcopy(self.found)
        for condition in queries_of(found["extrato"])[COHOLDER_ACCOUNTS]["filters"]:
            if condition.get("field") == "account_id":
                condition["values"] = [v for v in condition["values"] if v.get("query") != "cotitular_aberto"]
        self.assertEqual(["extrato: 'contas_cotitular' não é a união das contas de cotitular_aberto, "
                          "cotitular_encerrado, cotitular_sem_inicio_aberto, cotitular_sem_inicio_encerrado"],
                         coholder_period_off(found))

    def test_borda_do_periodo_fora_do_dia_e_pega(self) -> None:
        # Quem começou no último dia e quem saiu no primeiro dia do período entram: o fim é o primeiro instante
        # depois do último dia, e o início é o primeiro instante do primeiro dia.
        for field, value in (("related_parties.start_date", {"parameter": "fim", "at": "start"}),
                             ("related_parties.end_date", {"parameter": "inicio", "at": "end"})):
            found = copy.deepcopy(self.found)
            for condition in queries_of(found["titulares"])["cotitular_encerrado"]["filters"]:
                if condition.get("field") == field:
                    condition["values"] = [value]
            self.assertEqual(["titulares: 'cotitular_encerrado' não lê o início no período e o fim no período da "
                              "cotitularidade"], coholder_period_off(found))

    def test_ramo_sem_o_papel_a_conta_ou_o_apagado_e_pego(self) -> None:
        # Sem o papel, um representante entraria; sem as contas da ordem, outra conta; sem deleted_at, a apagada.
        for field in ("related_parties.role", "banking_details.account", "deleted_at"):
            found = copy.deepcopy(self.found)
            query = queries_of(found["contas"])["cotitular_aberto"]
            query["filters"] = [c for c in query["filters"] if c.get("field") != field]
            self.assertEqual(["contas: 'cotitular_aberto' não é a parte PRIMARY_HOLDER com o documento da ordem, na "
                              "conta da ordem, não apagada"], coholder_period_off(found))

    def test_registro_sem_inicio_fora_da_uniao_e_pego(self) -> None:
        found = copy.deepcopy(self.found)
        found["agencias"]["queries"] = [q for q in found["agencias"]["queries"]
                                        if q.get("name") != "cotitular_sem_inicio_aberto"]
        self.assertIn("agencias: 'cotitular_sem_inicio_aberto' não lê o início ausente e o fim vigente da "
                      "cotitularidade", coholder_period_off(found))

    def test_consulta_que_esquece_as_contas_de_cotitular_e_pega(self) -> None:
        found = copy.deepcopy(self.found)
        for condition in queries_of(found["extrato"])["lancamentos_dados"]["filters"]:
            values = condition.get("values") or []
            condition["values"] = [v for v in values if not (isinstance(v, dict) and v.get("query") == COHOLDER_ACCOUNTS)]
        self.assertEqual(["extrato: 'lancamentos_dados' lê as contas do caso (contas_do_caso.account_id) sem as de "
                          "cotitular (contas_cotitular.account_id)"], coholder_accounts_missing(found))

    def test_consulta_que_volta_a_ler_reservas_e_pega(self) -> None:
        found = copy.deepcopy(self.found)
        query = queries_of(found["extrato"])["lancamentos_dados"]
        query["filters"] = [c for c in query["filters"] if c.get("field") != "type"]
        self.assertTrue(any("'lancamentos_dados'" in p for p in holds_not_excluded(found)))

    def test_filtro_que_perde_a_linha_de_valor_zero_e_pego(self) -> None:
        found = copy.deepcopy(self.found)
        queries_of(found["extrato"])["lancamentos_dados"]["filters"].append(
            {"field": "amount", "operator": "gt", "values": ["0"]})
        self.assertTrue(any("'lancamentos_dados'" in p for p in zero_entries_dropped(found)))

    def test_soma_que_volta_a_tirar_o_cheque_especial_e_pega(self) -> None:
        found = copy.deepcopy(self.found)
        queries_of(found["contas"])["saldo_final_caso"]["filters"].append(
            {"field": "balance_key", "operator": "nin", "values": ["overdraft"]})
        self.assertTrue(any("'saldo_final_caso'" in p for p in overdraft_left_out(found)))

    def test_cenario_sem_as_quebras_e_pego(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(ROOT / GOLDEN, root / GOLDEN)
            (root / GOLDEN / "a-saldo-e-contraparte" / "mutants.json").unlink()
            self.assertEqual(["a-saldo-e-contraparte"], scenarios_without_mutants(root))

    def test_um_campo_do_od_que_o_extrato_nao_tem_e_pego(self) -> None:
        found = copy.deepcopy(contracts(ROOT))
        for d in found["origem-destino"]["datasets"]:
            if d["name"] == ENTRIES:
                d["fields"].append({"name": "campoSoDoOd", "type": "string"})
        self.assertTrue(any("campoSoDoOd" in p for p in entries_mismatch(found)))

    def test_padrao_da_conta_que_aceita_cr_e_pego(self) -> None:
        found = copy.deepcopy(contracts(ROOT))
        for d in found["contas"]["datasets"]:
            for f in d.get("fields") or []:
                if f["name"] == "numeroConta":
                    f["pattern"] = "^.{1,20}$"
        self.assertTrue(any("aceita" in p and "\\r" in p for p in account_patterns_off(found)))

    def test_regra_de_moeda_que_deixa_passar_usd_e_pega(self) -> None:
        found = copy.deepcopy(contracts(ROOT))
        found["titulares"]["rules"] = [r for r in found["titulares"]["rules"]
                                       if not str(r.get("id", "")).startswith("moeda-da-renda")]
        problems = currency_rules_off(found)
        self.assertIn("titulares: 'titulares.moedaRenda' = 'USD' passaria com tipoPessoa 1", problems)
        self.assertIn("titulares: 'titulares_contraparte.moedaRenda' = 'USD' passaria com tipoPessoa 1", problems)

    def test_regra_de_moeda_que_recusa_brl_e_pega(self) -> None:
        found = copy.deepcopy(contracts(ROOT))
        for r in found["titulares"]["rules"]:
            if r.get("id") == "moeda-da-renda":
                r["check"]["notStartsWith"]["values"].append("B")
        self.assertIn("titulares: 'titulares.moedaRenda' = 'BRL' seria recusado", currency_rules_off(found))

    def test_regra_de_moeda_que_olha_a_figura_nao_impressa_e_pega(self) -> None:
        found = copy.deepcopy(contracts(ROOT))
        for r in found["titulares"]["rules"]:
            if r.get("id") == "moeda-do-faturamento":
                r["where"] = {"field": "moedaFaturamento", "notIn": ["BRL", ""]}
        self.assertIn("titulares: 'titulares.moedaFaturamento' = 'USD' recusaria tipoPessoa 1, que não o imprime",
                      currency_rules_off(found))

    def test_moeda_sem_o_formato_iso_e_pega(self) -> None:
        found = copy.deepcopy(contracts(ROOT))
        for d in found["titulares"]["datasets"]:
            for f in d.get("fields") or []:
                if f["name"] == "moedaRenda":
                    f.pop("pattern", None)
        self.assertIn("titulares: 'titulares.moedaRenda' = '$BRL' passaria fora do formato ISO", currency_rules_off(found))

    def test_campo_ascii_sem_o_pattern_e_pego(self) -> None:
        found = copy.deepcopy(contracts(ROOT))
        for d in found["titulares"]["datasets"]:
            for f in d.get("fields") or []:
                if d["name"] == "titulares" and f["name"] == "logradouro":
                    f.pop("pattern")
        self.assertEqual(["titulares: 'titulares.logradouro' passa pelo ascii sem pattern"],
                         ascii_fields_off(ROOT, found))

    def test_pattern_que_deixa_passar_o_grau_e_pego(self) -> None:
        found = copy.deepcopy(contracts(ROOT))
        for d in found["agencias"]["datasets"]:
            for f in d.get("fields") or []:
                if d["name"] == "cadastro_agencias" and f["name"] == "endereco":
                    f["pattern"] = "^.*$"
        self.assertIn("agencias: 'cadastro_agencias.endereco' aceita °’–øß🙏, que o macro não converte",
                      ascii_fields_off(ROOT, found))

    def test_ascii_num_campo_novo_sem_pattern_e_pego(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            for document in ASCII_FIELDS:
                target = Path(tmp) / FAMILY / document
                target.mkdir(parents=True)
                text = (ROOT / FAMILY / document / "template.tpl").read_text(encoding="utf-8")
                if document == "contas":
                    text += "{{ ascii(c.apelido) }}"
                (target / "template.tpl").write_text(text, encoding="utf-8")
            self.assertEqual(["contas: ascii(c.apelido) escreve um campo sem o pattern ASCII"],
                             ascii_fields_off(Path(tmp), contracts(ROOT)))

    def test_e2e_sem_o_pattern_e_pego(self) -> None:
        found = copy.deepcopy(contracts(ROOT))
        for d in found["extrato"]["datasets"]:
            for f in d.get("fields") or []:
                if d["name"] == ENTRIES and f["name"] == "e2eEnvio":
                    f.pop("pattern")
        self.assertEqual([f"extrato: '{ENTRIES}.e2eEnvio' aceita TAB, CR ou LF"], raw_metadata_unguarded(found))

    def test_txid_sem_o_pattern_e_pego(self) -> None:
        found = copy.deepcopy(contracts(ROOT))
        for d in found["extrato"]["datasets"]:
            for f in d.get("fields") or []:
                if d["name"] == "trilho_pix_jd_recebimentos" and f["name"] == "txid":
                    f.pop("pattern")
        self.assertEqual(["extrato: 'trilho_pix_jd_recebimentos.txid' aceita TAB, CR ou LF"], txid_unguarded(found))

    def test_grao_so_pela_operacao_e_pego(self) -> None:
        found = copy.deepcopy(contracts(ROOT))
        for d in found["origem-destino"]["datasets"]:
            if d["name"] == ENTRIES:
                d["grain"] = ["operacaoId"]
        self.assertEqual([f"origem-destino: '{ENTRIES}' não ordena por {ENTRY_GRAIN}"], entry_grain_off(found))

    def test_fim_sem_o_not_before_e_pego(self) -> None:
        found = copy.deepcopy(contracts(ROOT))
        for p in found["extrato"]["parameters"]:
            if p["name"] == "fim":
                p.pop("notBefore")
        self.assertEqual(["extrato: o fim não declara notBefore: inicio"], reversed_period_allowed(found))

    def test_cambio_comparado_com_nao_e_pego(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / FAMILY / "titulares"
            target.mkdir(parents=True)
            text = (ROOT / FAMILY / "titulares" / "template.tpl").read_text(encoding="utf-8")
            (target / "template.tpl").write_text(
                text.replace('operaCambio == "sim"', 'operaCambio != "nao"'), encoding="utf-8")
            self.assertEqual(['titulares: o campo 28 não lê o contratoCambio só com operaCambio == "sim"',
                              "titulares: uma comparação com != recusaria o operaCambio pendente (vazio)"],
                             exchange_refusal_off(Path(tmp)))

    def test_campo_obrigatorio_que_vira_opcional_e_pego(self) -> None:
        found = copy.deepcopy(contracts(ROOT))
        for d in found["origem-destino"]["datasets"]:
            for f in d.get("fields") or []:
                if (d["name"], f["name"]) in {("trilho_ted_enviadas", "tipoContaInformado"), (ENTRIES, "tipoOperacao")}:
                    f["required"] = False
        self.assertEqual(["origem-destino: 'lancamentos.tipoOperacao' não é required: true",
                          "origem-destino: 'trilho_ted_enviadas.tipoContaInformado' não é required: true"],
                         required_fields_off(found))

    def test_grao_diferente_e_pego(self) -> None:
        found = copy.deepcopy(contracts(ROOT))
        for d in found["origem-destino"]["datasets"]:
            if d["name"] == ENTRIES:
                d["grain"] = ["transacaoId"]
        self.assertTrue(any("grão" in p for p in entries_mismatch(found)))

    def test_consulta_sem_os_investigados_e_pega(self) -> None:
        found = copy.deepcopy(self.found)
        query = queries_of(found["contas"])[CASE_ACCOUNTS]
        query["filters"] = [c for c in query["filters"]
                            if not any(isinstance(v, dict) and v.get("parameter") == INVESTIGATED
                                       for v in c.get("values") or [])]
        self.assertTrue(any(f"'{CASE_ACCOUNTS}'" in p for p in unscoped_queries(found)))

    def test_consulta_que_exclui_os_investigados_e_pega(self) -> None:
        found = copy.deepcopy(self.found)
        for condition in queries_of(found["contas"])[CASE_ACCOUNTS]["filters"]:
            if any(isinstance(v, dict) and v.get("parameter") == INVESTIGATED for v in condition.get("values") or []):
                condition["operator"] = "nin"
        self.assertTrue(any(f"'{CASE_ACCOUNTS}'" in p for p in unscoped_queries(found)))

    def test_consulta_que_exclui_as_contas_do_caso_e_pega(self) -> None:
        found = copy.deepcopy(self.found)
        for condition in queries_of(found["contas"])["lancamentos"]["filters"]:
            if any(isinstance(v, dict) and v.get("query") == CASE_ACCOUNTS for v in condition.get("values") or []):
                condition["operator"] = "nin"
        self.assertTrue(any("'lancamentos'" in p for p in unscoped_queries(found)))

    def test_nome_de_pais_diferente_da_tabela_e_pego(self) -> None:
        found = copy.deepcopy(self.found)
        _compute(queries_of(found["titulares"])["cadastro_contraparte"], "nome_pais")["case"]["when"]["AR"] = {
            "constant": "Argentinia"}
        self.assertTrue(any("'cadastro_contraparte'" in p and "AR" in p for p in country_names_mismatch(found)))

    def test_pais_em_minuscula_sem_traducao_e_pego(self) -> None:
        found = copy.deepcopy(self.found)
        del _compute(queries_of(found["titulares"])["cadastro_titulares"], "nome_pais")["case"]["when"]["br"]
        self.assertTrue(any("'cadastro_titulares'" in p and "'br'" in p for p in country_names_mismatch(found)))

    def test_pais_sem_traducao_que_recusa_e_pego(self) -> None:
        found = copy.deepcopy(self.found)
        _compute(queries_of(found["titulares"])["cadastro_titulares"], "nome_pais")["case"]["otherwise"] = "refuse"
        self.assertTrue(any("marca o país" in p for p in country_names_mismatch(found)))

    def test_codigo_de_uf_diferente_da_tabela_e_pego(self) -> None:
        found = copy.deepcopy(self.found)
        _compute(queries_of(found["titulares"])["cadastro_contraparte"], "codigo_uf")["case"]["when"]["SP"] = {
            "constant": "33"}
        self.assertEqual(["titulares: 'cadastro_contraparte' escreve {'constant': '33'} para a UF SP, e a tabela, "
                          "{'constant': '35'}"], country_names_mismatch(found))

    def test_uf_que_falta_numa_consulta_e_pega(self) -> None:
        found = copy.deepcopy(self.found)
        del _compute(queries_of(found["titulares"])["cadastro_titulares"], "codigo_uf")["case"]["when"]["DF"]
        self.assertEqual(["titulares: 'cadastro_titulares' traduz a UF 'DF', que a tabela do IBGE tem e a consulta não"],
                         country_names_mismatch(found))

    def test_uf_em_minuscula_que_falta_numa_consulta_e_pega(self) -> None:
        found = copy.deepcopy(self.found)
        del _compute(queries_of(found["titulares"])["cadastro_partes"], "codigo_uf")["case"]["when"]["sp"]
        self.assertEqual(["titulares: 'cadastro_partes' traduz a UF 'sp', que a tabela do IBGE tem e a consulta não"],
                         country_names_mismatch(found))

    def test_uf_sem_traducao_que_recusa_e_pega(self) -> None:
        found = copy.deepcopy(self.found)
        _compute(queries_of(found["titulares"])["cadastro_contraparte"], "codigo_uf")["case"]["otherwise"] = "refuse"
        self.assertTrue(any("marca a UF" in p for p in country_names_mismatch(found)))

    def test_conjunto_sem_a_recusa_da_uf_e_pego(self) -> None:
        found = copy.deepcopy(contracts(ROOT))
        found["titulares"]["rules"] = [r for r in found["titulares"]["rules"]
                                       if not (r["appliesTo"] == "titulares_contraparte" and r["where"].get("in"))]
        self.assertEqual(["titulares: 'titulares_contraparte' não recusa quem mora no Brasil com a sigla de UF "
                          "fora da tabela"], domicile_rules_missing(found))

    def test_recusa_de_uf_por_outro_campo_e_pega(self) -> None:
        found = copy.deepcopy(contracts(ROOT))
        for r in found["titulares"]["rules"]:
            if r["appliesTo"] == "titulares" and r["where"].get("in"):
                r["check"]["equalsLookup"]["field"] = "pais"
        self.assertEqual(["titulares: 'titulares' não recusa quem mora no Brasil com a sigla de UF fora da tabela"],
                         domicile_rules_missing(found))

    def test_regra_da_uf_sem_tabela_e_pega(self) -> None:
        found = copy.deepcopy(contracts(ROOT))
        found["titulares"]["tables"] = []
        problems = uf_rule_lets_through(found)
        for target in HOLDER_SETS:
            self.assertIn(f"titulares: '{target}' não confere a UF numa tabela publicada", problems)

    def test_codigo_uf_que_volta_a_dar_00_e_pego(self) -> None:
        found = copy.deepcopy(self.found)
        _compute(queries_of(found["titulares"])["cadastro_contraparte"], "codigo_uf")["case"]["otherwise"] = {
            "constant": "00"}
        self.assertIn("titulares: 'cadastro_contraparte' não marca a UF sem tradução com a sigla crua",
                      country_names_mismatch(found))

    def test_recusa_de_pais_que_esquece_uma_letra_e_pega(self) -> None:
        found = copy.deepcopy(contracts(ROOT))
        for r in found["titulares"]["rules"]:
            if r["appliesTo"] == "titulares" and r["where"].get("field") == "nomePais" and r["where"].get("equals"):
                r["check"]["notStartsWith"]["values"].remove("z")
        self.assertEqual(["titulares: 'titulares' não recusa o país informado que a tabela não tem"],
                         domicile_rules_missing(found))

    def test_contas_sem_o_nonempty_e_pego(self) -> None:
        found = copy.deepcopy(contracts(ROOT))
        for d in found["contas"]["datasets"]:
            d.pop("nonEmpty", None)
        self.assertEqual(["contas: 'contas_investigadas' não é nonEmpty; sem conta nenhuma o arquivo sairia vazio"],
                         empty_case_rules_off(found))

    def test_od_sem_o_allow_empty_e_pego(self) -> None:
        found = copy.deepcopy(contracts(ROOT))
        found["origem-destino"]["filing"].pop("allowEmpty")
        self.assertEqual(["origem-destino: não declara filing.allowEmpty; sem lançamento no caso o arquivo vazio "
                          "seria recusado"], empty_case_rules_off(found))

    def test_contas_com_allow_empty_e_pego(self) -> None:
        found = copy.deepcopy(contracts(ROOT))
        found["contas"]["filing"]["allowEmpty"] = True
        self.assertEqual(["contas: declara filing.allowEmpty; sem conta nenhuma ele não sai (nonEmpty)"],
                         empty_case_rules_off(found))

    def test_pg_traduzido_por_interpretacao_e_pego(self) -> None:
        found = copy.deepcopy(self.jd)
        _compute(queries_of(found["origem-destino"])["ted_recebidas"], "tipo_conta_pagador")["case"]["when"]["CPAY"] = {
            "constant": "6"}
        self.assertTrue(any("'ted_recebidas'" in p and "a decisão é" in p for p in ted_account_type_off(found)))

    def test_case_sobre_subcaminho_json_em_postgres_e_pego(self) -> None:
        found = copy.deepcopy(self.jd)
        queries_of(found["origem-destino"])["ted_enviadas"].setdefault("compute", []).append(
            {"as": "tipo_conta_recebedor", "case": {"column": "recipient_details.accountType",
                                                    "when": {"CACC": {"constant": "1"}}, "otherwise": {"constant": "-"}}})
        self.assertEqual(["origem-destino: 'ted_enviadas' (bank_transfer) calcula sobre recipient_details.accountType, "
                          "um subcaminho JSON que o motor recusa numa fonte Postgres"], plain_computes_off(found))

    def test_case_sobre_subcaminho_json_no_spi_e_pego(self) -> None:
        # O `spi` é Postgres: o Pix Lerian do binding de referência também só calcula sobre coluna simples.
        found = copy.deepcopy(self.found)
        _compute(queries_of(found["origem-destino"])["pix_lerian_envios"], "tipo_conta_od")["case"]["column"] = \
            "destination_details.account_type"
        self.assertEqual(["origem-destino: 'pix_lerian_envios' (spi) calcula sobre destination_details.account_type, "
                          "um subcaminho JSON que o motor recusa numa fonte Postgres"], plain_computes_off(found))

    def test_case_sobre_subcaminho_json_na_ted_lerian_e_pego(self) -> None:
        # O `plugin-br-ted-lerian` é Postgres: o TED Lerian só calcula sobre coluna simples.
        found = copy.deepcopy(self.found)
        _compute(queries_of(found["origem-destino"])["ted_lerian_enviadas"], "tipo_conta_od")["case"]["column"] = \
            "recipient_details.accountType"
        self.assertEqual(["origem-destino: 'ted_lerian_enviadas' (plugin-br-ted-lerian) calcula sobre "
                          "recipient_details.accountType, um subcaminho JSON que o motor recusa numa fonte Postgres"],
                         plain_computes_off(found))

    def test_slry_da_ted_lerian_traduzido_por_interpretacao_e_pego(self) -> None:
        found = copy.deepcopy(self.found)
        _compute(queries_of(found["origem-destino"])["ted_lerian_recebidas"], "tipo_conta_od")["case"]["when"]["SLRY"] = {
            "constant": "1"}
        self.assertEqual(["origem-destino: 'ted_lerian_recebidas' traduz sender_bank_account_type como {'CACC': 'CACC', "
                          "'SVGS': '2', 'SLRY': '1', 'TRAN': 'TRAN'}, e a decisão é {'CACC': 'CACC', 'SVGS': '2', "
                          "'SLRY': 'SLRY', 'TRAN': 'TRAN'} (resto '-')"],
                         pix_account_type_off(found, TED_LERIAN_ACCOUNT_QUERIES))

    def test_cacc_da_ted_lerian_recebida_como_conta_corrente_e_pego(self) -> None:
        # Na recebida o CACC reúne CC, CD e CG do STR: traduzi-lo como 1 afirma depósito à vista sem saber.
        found = copy.deepcopy(self.found)
        _compute(queries_of(found["origem-destino"])["ted_lerian_recebidas"], "tipo_conta_od")["case"]["when"]["CACC"] = {
            "constant": "1"}
        self.assertEqual(["origem-destino: 'ted_lerian_recebidas' traduz sender_bank_account_type como {'CACC': '1', "
                          "'SVGS': '2', 'SLRY': 'SLRY', 'TRAN': 'TRAN'}, e a decisão é {'CACC': 'CACC', 'SVGS': '2', "
                          "'SLRY': 'SLRY', 'TRAN': 'TRAN'} (resto '-')"],
                         pix_account_type_off(found, TED_LERIAN_ACCOUNT_QUERIES))

    def test_ted_lerian_fora_da_referencia_e_pego(self) -> None:
        stacks = copy.deepcopy(binding_stacks(ROOT))
        od = stacks[REFERENCE_STACK]["origem-destino"]
        od["queries"] = [q for q in od["queries"] if q.get("dataSource") not in LERIAN_TED_SOURCES]
        self.assertEqual(["origem-destino: o binding de referência não lê o TED Lerian (`plugin-br-ted-lerian`)"],
                         stack_sources_off(stacks))

    def test_conjunto_do_ted_lerian_preenchido_no_exemplo_jd_e_pego(self) -> None:
        jd = copy.deepcopy(self.jd["origem-destino"])
        jd["datasets"]["trilho_ted_lerian_recebidas"] = copy.deepcopy(
            self.found["origem-destino"]["datasets"]["trilho_ted_lerian_recebidas"])
        problems = jd_recipe_off("origem-destino", self.found["origem-destino"], jd)
        self.assertIn("origem-destino: o conjunto da stack Lerian 'trilho_ted_lerian_recebidas' não fica só com "
                      "emptyReason", problems)

    def test_id_da_ted_lerian_lido_so_no_od_e_pego(self) -> None:
        # A metadados_transacao é a mesma consulta no EXTRATO e no ORIGEM-DESTINO: a coluna nova só num deles
        # faz os dois lerem lançamentos diferentes.
        found = copy.deepcopy(self.found)
        query = queries_of(found["extrato"])["metadados_transacao"]
        query["select"] = [c for c in query["select"] if c != "metadata.tedTransferId"]
        self.assertTrue(any(p.startswith("metadados_transacao") for p in divergent_queries(found)))

    def test_tran_traduzido_por_interpretacao_e_pego(self) -> None:
        found = copy.deepcopy(self.found)
        _compute(queries_of(found["origem-destino"])["pix_lerian_recebimentos"], "tipo_conta_od")["case"]["when"]["TRAN"] = {
            "constant": "6"}
        self.assertTrue(any("'pix_lerian_recebimentos'" in p
                            for p in pix_account_type_off(found, PIX_ACCOUNT_QUERIES[REFERENCE_STACK])))

    def test_conta_de_pagamento_do_fornecedor_traduzida_e_pega(self) -> None:
        found = copy.deepcopy(self.jd)
        _compute(queries_of(found["origem-destino"])["pix_jd_envios"], "tipo_conta_od")["case"]["when"]["3"] = {
            "constant": "6"}
        self.assertTrue(any("'pix_jd_envios'" in p for p in pix_account_type_off(found, PIX_ACCOUNT_QUERIES[JD_STACK])))

    def test_extrato_com_nonempty_e_pego(self) -> None:
        found = copy.deepcopy(contracts(ROOT))
        for d in found["extrato"]["datasets"]:
            if d["name"] == ENTRIES:
                d["nonEmpty"] = True
        self.assertEqual([f"extrato: '{ENTRIES}' é nonEmpty; conta sem lançamento no período deixa o arquivo sem linha"],
                         empty_case_rules_off(found))

    def test_receita_sem_o_titulo_da_secao_e_pega(self) -> None:
        manual = (ROOT / RECIPE_MANUAL).read_text(encoding="utf-8").replace(
            RECIPE_HEADING + "\n", "## Documento de uma base sua\n", 1)
        missing = [f"titulares: o manual não tem a seção {RECIPE_HEADING!r}"]
        self.assertEqual(missing, recipe_off(manual, recipe_binding(ROOT)))
        self.assertEqual(missing, only_digits_in(manual))

    def test_so_digitos_na_secao_da_receita_e_pego(self) -> None:
        manual = (ROOT / RECIPE_MANUAL).read_text(encoding="utf-8")
        anchor = "**Guarde o documento como texto.**"
        self.assertEqual(1, section_of(manual, RECIPE_HEADING).count(anchor))
        line = manual.count("\n", 0, manual.index(anchor)) + 1
        for phrase in ("só dígitos", "só os dígitos", "apenas os dígitos", "somente digitos", "só dígito",
                       "só com dígitos", "só algarismos", "somente números", "Só os Dígitos"):
            with self.subTest(phrase=phrase):
                mutated = manual.replace(anchor, f"Guarde {phrase}. {anchor}", 1)
                self.assertEqual([f"titulares/manual.md:{line}: {phrase!r}"], only_digits_in(mutated))

    def test_so_digitos_fora_da_secao_da_receita_nao_e_pego(self) -> None:
        manual = (ROOT / RECIPE_MANUAL).read_text(encoding="utf-8")
        mutated = manual.replace("## Período\n\n", "## Período\n\nO documento vai só dígitos, apenas os dígitos. ", 1)
        self.assertNotEqual(manual, mutated)
        self.assertEqual([], only_digits_in(mutated))

    def test_bloco_yaml_da_receita_diferente_do_manual_e_pego(self) -> None:
        manual = (ROOT / RECIPE_MANUAL).read_text(encoding="utf-8")
        old = "    select: [account_id, holder_id, document, banking_details.branch, tipo_conta,"
        self.assertEqual(1, section_of(manual, RECIPE_HEADING).count(old))
        line = manual.count("\n", 0, manual.rindex("```yaml", 0, manual.index(old))) + 1
        mutated = manual.replace(old, old.replace("document, ", ""), 1)
        self.assertEqual([f"titulares/manual.md:{line}: o bloco yaml não está no binding de {RECIPE_SCENARIO.name}"],
                         recipe_off(mutated, recipe_binding(ROOT)))

    def test_bloco_yaml_da_receita_com_outro_recuo_e_pego(self) -> None:
        # Só o recuo muda: o `select` desce para dentro do último item da junção (`documentos_banco`) e deixa
        # de ser da consulta. O YAML continua válido, as palavras são as mesmas, e a estrutura é outra.
        manual = (ROOT / RECIPE_MANUAL).read_text(encoding="utf-8")
        old = "\n    select: [account_id, holder_id, document, banking_details.branch, tipo_conta,"
        self.assertEqual(1, section_of(manual, RECIPE_HEADING).count(old))
        line = manual.count("\n", 0, manual.rindex("```yaml", 0, manual.index(old))) + 1
        mutated = manual.replace(old, old.replace("\n    select:", "\n        select:"), 1)
        self.assertNotEqual(manual, mutated)
        self.assertEqual(manual.split(), mutated.split())
        self.assertEqual([f"titulares/manual.md:{line}: o bloco yaml não está no binding de {RECIPE_SCENARIO.name}"],
                         recipe_off(mutated, recipe_binding(ROOT)))

    def test_bloco_yaml_da_receita_recuado_por_inteiro_nao_e_pego(self) -> None:
        # O recuo conta a partir da primeira linha do bloco: o bloco inteiro dois espaços à direita é o mesmo YAML.
        manual = (ROOT / RECIPE_MANUAL).read_text(encoding="utf-8")
        block = "```yaml\n      - query: documentos_banco\n        match: {document: cpf}\n        normalize: alphanumeric\n```"
        self.assertEqual(1, manual.count(block))
        shifted = block.replace("\n      -", "\n        -").replace("\n        m", "\n          m").replace(
            "\n        n", "\n          n")
        self.assertEqual([], recipe_off(manual.replace(block, shifted, 1), recipe_binding(ROOT)))

    def test_receita_sem_o_passo_do_escopo_e_pega(self) -> None:
        manual = (ROOT / RECIPE_MANUAL).read_text(encoding="utf-8")
        part = section_of(manual, RECIPE_HEADING)
        self.assertIn("RPT-0181", part)
        mutated = manual.replace(part, part.replace("RPT-0181", "um erro"), 1)
        self.assertEqual(["titulares: o manual não cita 'RPT-0181'"], recipe_off(mutated, recipe_binding(ROOT)))

    def test_escopo_da_receita_quebrado_de_linha_nao_e_pego(self) -> None:
        manual = (ROOT / RECIPE_MANUAL).read_text(encoding="utf-8")
        part = section_of(manual, RECIPE_HEADING)
        self.assertIn("escopo da instituição", part)
        mutated = manual.replace(part, part.replace("escopo da instituição", "escopo da\ninstituição"), 1)
        self.assertEqual([], recipe_off(mutated, recipe_binding(ROOT)))

    def test_edicao_do_cenario_diferente_do_bloco_yaml_e_pega(self) -> None:
        manual = (ROOT / RECIPE_MANUAL).read_text(encoding="utf-8")
        spec = json.loads((ROOT / RECIPE_SCENARIO / "scenario.json").read_text(encoding="utf-8"))["bindings"][
            str(FAMILY / "titulares")]
        edits = json.loads((ROOT / RECIPE_SCENARIO / spec["edits"]).read_text(encoding="utf-8"))
        for edit in edits:
            edit["new"] = edit["new"].replace("select: [cpf, tipo, numero]", "select: [cpf, tipo, numero, emissor]")
        bound = apply_edits((ROOT / FAMILY / "titulares" / spec["from"]).read_text(encoding="utf-8"), edits)
        self.assertNotEqual(recipe_binding(ROOT), bound)
        line = manual.count("\n", 0, manual.rindex("```yaml", 0, manual.index("  - name: documentos_banco\n"))) + 1
        self.assertEqual([f"titulares/manual.md:{line}: o bloco yaml não está no binding de {RECIPE_SCENARIO.name}"],
                         recipe_off(manual, bound))


if __name__ == "__main__":
    unittest.main(verbosity=1)
