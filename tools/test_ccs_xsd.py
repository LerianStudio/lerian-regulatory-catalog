#!/usr/bin/env python3
# Copyright (c) 2026 Lerian Studio Ltd.
# Use of this source code is governed by the Elastic License 2.0
# that can be found in the LICENSE file.
"""A família CCS: o arquivo que cada cenário de homologação espera passa no XSD oficial do BCB.

Os cenários de `tools/homologation/ccs/<cenario>/` são renderizados pelo motor do Reporter
(`TestCatalogHomologationBinding`, que compara os bytes de `expected/<documento>.txt`). Este teste cobre a outra
metade: cada `expected` é validado, como o Reporter o entrega, contra o XSD do documento em
`br/bcb/ccs/<documento>/schema/`. Juntos, os dois provam que o motor gera exatamente o arquivo esperado e que o
arquivo esperado é válido para o BCB. Este teste não tem Go nem o código do Reporter.

Codificação: o motor entrega UTF-16BE com BOM (marca `reporter:output-encoding=utf-16be` do template). O `xmllint`
detecta o UTF-16 pelo BOM e lê o arquivo como está, sem decodificar (um teste abaixo confere isso), então o que se valida são os
mesmos bytes que o Reporter guarda.

Sem `xmllint` no PATH o teste REPROVA, não é pulado: um validador ausente não pode passar por validação feita.

    python3 tools/test_ccs_xsd.py
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CCS = ROOT / "br" / "bcb" / "ccs"
SCENARIOS = ROOT / "tools" / "homologation" / "ccs"

# documento -> XSD oficial do documento no catálogo
DOCUMENTS = {
    "accs001": CCS / "accs001" / "schema" / "ACCS001.xsd",
    "accs005": CCS / "accs005" / "schema" / "ACCS005.xsd",
    "ccs0002": CCS / "ccs0002" / "schema" / "CCS0002.xsd",
    "ccs0004": CCS / "ccs0004" / "schema" / "CCS0004.xsd",
}

BOM = b"\xfe\xff"

# O que cada caso diz, lido do arquivo decodificado: protege o `expected` de ser regravado às cegas.
# (cenário, documento) -> trechos que o arquivo tem de conter
CASES = {
    ("a-pessoa-resposta-normal", "ccs0002"): ["<TpVinc>2</TpVinc>", "<TpVinc>3</TpVinc>"],
    ("a-pessoa-resposta-normal", "accs005"): ["<TpVinc>2</TpVinc>", "<TpVinc>3</TpVinc>"],
    ("b-pessoa-varias-contas-e-partes", "ccs0002"): ["<TpVincBDV>2</TpVincBDV>", "<TpVincBDV>3</TpVincBDV>", "<TpBDV>6</TpBDV>"],
    ("b-pessoa-varias-contas-e-partes", "accs005"): ["<TpVincBDV>2</TpVincBDV>", "<TpVincBDV>3</TpVincBDV>", "<TpBDV>6</TpBDV>"],
    ("c-pessoa-negativa", "ccs0002"): ["<SitInfDettPessoa>02</SitInfDettPessoa>"],
    ("c-pessoa-negativa", "accs005"): ["<SitInfDettPessoa>02</SitInfDettPessoa>"],
    ("d-pessoa-liminar-com-conta", "ccs0002"): ["<SitInfDettPessoa>01</SitInfDettPessoa>"],
    ("d-pessoa-liminar-com-conta", "accs005"): ["<SitInfDettPessoa>01</SitInfDettPessoa>"],
    ("e-pessoa-liminar-sem-conta", "ccs0002"): ["<SitInfDettPessoa>01</SitInfDettPessoa>"],
    ("e-pessoa-liminar-sem-conta", "accs005"): ["<SitInfDettPessoa>01</SitInfDettPessoa>"],
    ("f-pessoa-liminar-de-vinculado", "ccs0002"): ["<SitInfDettVincd>01</SitInfDettVincd>"],
    ("f-pessoa-liminar-de-vinculado", "accs005"): ["<SitInfDettVincd>01</SitInfDettVincd>"],
    ("g-conta-ativa", "ccs0004"): ["<SitCt>1</SitCt>", "<TpVincBDV>2</TpVincBDV>", "<TpVincBDV>3</TpVincBDV>"],
    ("h-conta-inexistente", "ccs0004"): ["<SitCt>2</SitCt>"],
    ("i-conta-encerrada", "ccs0004"): ["<SitCt>3</SitCt>", "<DtFimVinc>2026-06-30</DtFimVinc>"],
    ("j-conta-sob-liminar", "ccs0004"): ["<SitCt>4</SitCt>"],
    ("k-conta-com-um-vinculado-sob-liminar", "ccs0004"): ["<SitCt>1</SitCt>", "<TpVincBDV>2</TpVincBDV>"],
    # Conta sem abertura criada depois do período (2024): o titular não entra, e só o procurador do período sai.
    ("y-conta-sem-abertura-criada-depois-da-referencia", "ccs0004"): [
        "<SitCt>1</SitCt>",
        "<TpVincBDV>3</TpVincBDV>",
        "<DtIniVinc>2024-03-01</DtIniVinc>",
    ],
    # A mesma conta, sem parte alguma e com o titular sob liminar: o vínculo do titular conta desde sempre para decidir a
    # resposta, e ela é SitCt 4, sem pessoa.
    ("az-conta-sem-abertura-criada-depois-da-referencia-titular-sob-liminar", "ccs0004"): ["<SitCt>4</SitCt>"],
    # O encerramento às 03:00 UTC e as datas da parte (03:00 e 01:00 UTC) saem no dia UTC, e nada recusa a geração.
    ("bd-pessoa-datas-em-instante-fora-da-meia-noite-utc", "ccs0002"): [
        "<DtFim>2026-03-05</DtFim>", "<DtIniVinc>2026-03-02</DtIniVinc>", "<DtFimVinc>2026-03-09</DtFimVinc>"],
    ("bd-pessoa-datas-em-instante-fora-da-meia-noite-utc", "accs005"): [
        "<DtFim>2026-03-05</DtFim>", "<DtIniVinc>2026-03-02</DtIniVinc>", "<DtFimVinc>2026-03-09</DtFimVinc>"],
    ("be-conta-datas-em-instante-fora-da-meia-noite-utc", "ccs0004"): [
        "<SitCt>3</SitCt>", "<DtFimVinc>2026-03-05</DtFimVinc>", "<DtIniVinc>2026-03-02</DtIniVinc>", "<DtFimVinc>2026-03-09</DtFimVinc>"],
    ("l-arquivo-inclusao-encerramento-e-exclusao", "accs001"): [
        "<TpOpCCS>I</TpOpCCS>",
        "<TpOpCCS>A</TpOpCCS>",
        "<TpOpCCS>E</TpOpCCS>",
    ],
    ("m-arquivo-evento-entre-meia-noite-e-3h-utc", "accs001"): ["<DtIni>2026-12-09</DtIni>", "<DtFim>2026-12-09</DtFim>"],
    # As datas escritas de várias formas: a abertura com fuso sai no dia escrito (2026-12-08, e não o dia UTC), o
    # encerramento às 03:00 UTC e o fim da parte às 01:00 UTC saem no dia UTC, e nada recusa a geração.
    ("aa-arquivo-datas-escritas-de-varias-formas", "accs001"): [
        "<DtIni>2026-12-08</DtIni>",
        "<DtIni>2026-12-06</DtIni>",
        "<DtIni>2026-12-07</DtIni>",
        "<DtFim>2026-12-05</DtFim>",
        "<DtFim>2026-12-09</DtFim>",
        "<QtdOpCCS>5</QtdOpCCS>",
    ],
    # O mesmo número em duas agências são duas contas, e as três pessoas entram.
    ("n-arquivo-mesmo-numero-em-duas-agencias", "accs001"): [
        "<CNPJ_CPFPessoa>12345678901</CNPJ_CPFPessoa>",
        "<CNPJ_CPFPessoa>33333333333</CNPJ_CPFPessoa>",
        "<CNPJ_CPFPessoa>44444444444</CNPJ_CPFPessoa>",
        "<QtdOpCCS>3</QtdOpCCS>",
    ],
    # A conta de pagamento sem agência tem o marcador na chave da agência, e a pessoa entra no arquivo.
    ("o-arquivo-conta-de-pagamento-sem-agencia", "accs001"): [
        "<CNPJ_CPFPessoa>12345678901</CNPJ_CPFPessoa>",
        "<CNPJ_CPFPessoa>33333333333</CNPJ_CPFPessoa>",
        "<CNPJ_CPFPessoa>55555555555</CNPJ_CPFPessoa>",
        "<QtdOpCCS>3</QtdOpCCS>",
    ],
}

# O id da parte na chave de `vinculos` do ACCS001: a mesma pessoa, com o mesmo papel e início, ligada várias vezes ao mesmo
# instrumento (duas, três, com papéis diferentes, com inícios diferentes) sai uma vez, como no arquivo de hoje: duas operações
# no arquivo, a de Maria e a de Joao (`QtdOpCCS` 2). As partes de um instrumento saem na ordem do cadastro: o representante de
# 2026-12-07 a 2026-12-08, listado antes, sai antes do cotitular de 2026-12-02 a 2026-12-03.
for _name in ("fk-arquivo-parte-repetida-no-mesmo-instrumento", "fw-arquivo-parte-repetida-tres-vezes-no-mesmo-instrumento",
              "fx-arquivo-parte-repetida-com-papeis-diferentes", "fy-arquivo-parte-repetida-com-inicios-diferentes"):
    CASES[(_name, "accs001")] = ["<CNPJ_CPFPessoa>33333333333</CNPJ_CPFPessoa>", "<DtIni>2026-12-04</DtIni>", "<QtdOpCCS>2</QtdOpCCS>"]
CASES[("fj-arquivo-pessoa-com-dois-papeis-no-mesmo-instrumento", "accs001")] = [
    "<DtIni>2026-12-07</DtIni>\n          <DtFim>2026-12-08</DtFim>", "<DtIni>2026-12-02</DtIni>\n          <DtFim>2026-12-03</DtFim>",
    "<QtdOpCCS>3</QtdOpCCS>"]

# A conta pelo id do instrumento no CCS0002 e no ACCS005 (os dois leem os mesmos cenários de pessoa): o mesmo número em
# duas agências, na mesma agência ou sem agência são dois BDVs, cada um com as pessoas da sua conta; a conta sem agência não
# imprime AgIF; a conta sem número sai sem CtCli, uma ou duas; e a abertura vazia vale a criação da conta.
for _doc in ("ccs0002", "accs005"):
    CASES[("ai-pessoa-mesmo-numero-em-duas-agencias", _doc)] = [
        "<AgIF>0001</AgIF>", "<AgIF>0002</AgIF>", "<TpVinc>2</TpVinc>", "<TpVinc>3</TpVinc>"]
    CASES[("aj-pessoa-conta-sem-agencia-e-mesmo-numero-em-outra-agencia", _doc)] = [
        "<TpBDV>6</TpBDV>", "<CtPgto>123456</CtPgto>", "<AgIF>0001</AgIF>", "<TpVinc>2</TpVinc>"]
    CASES[("ak-pessoa-parte-em-duas-contas-de-mesmo-numero", _doc)] = [
        "<AgIF>0001</AgIF>", "<AgIF>0002</AgIF>", "<TpVincBDV>3</TpVincBDV>", "<TpVincBDV>2</TpVincBDV>"]
    CASES[("al-pessoa-uma-conta-sem-numero", _doc)] = ["<TpBDV>4</TpBDV>", "<AgIF>0001</AgIF>"]
    CASES[("an-pessoa-duas-contas-sem-numero-em-agencias-diferentes", _doc)] = [
        "<TpBDV>4</TpBDV>", "<AgIF>0001</AgIF>", "<AgIF>0002</AgIF>"]
    CASES[("ao-pessoa-conta-sem-numero-e-sem-agencia", _doc)] = ["<TpBDV>4</TpBDV>"]
    CASES[("ar-pessoa-abertura-vazia", _doc)] = ["<DtIni>2020-01-02</DtIni>"]
    CASES[("am-pessoa-duas-contas-sem-numero-na-mesma-agencia", _doc)] = ["<TpBDV>4</TpBDV>", "<AgIF>0001</AgIF>", "<DtIni>2020-01-02</DtIni>", "<DtIni>2021-03-04</DtIni>"]
    CASES[("ga-pessoa-duas-contas-com-a-mesma-agencia-e-o-mesmo-numero", _doc)] = [
        "<AgIF>0001</AgIF>", "<CtCli>123456</CtCli>", "<TpVinc>2</TpVinc>", "<TpVinc>3</TpVinc>", "<DtIni>2020-01-02</DtIni>", "<DtIni>2021-03-04</DtIni>"]
    CASES[("gb-pessoa-duas-contas-sem-agencia-com-o-mesmo-numero", _doc)] = [
        "<TpBDV>6</TpBDV>", "<CtPgto>123456</CtPgto>", "<TpVinc>2</TpVinc>", "<TpVinc>3</TpVinc>", "<DtIni>2020-01-02</DtIni>", "<DtIni>2021-03-04</DtIni>"]
    CASES[("gc-pessoa-conta-apagada-e-cadastrada-de-novo-com-o-mesmo-numero", _doc)] = [
        "<AgIF>0001</AgIF>", "<CtCli>123456</CtCli>", "<TpVinc>2</TpVinc>", "<DtIni>2026-12-08</DtIni>"]
    # `gd-`, `gf-` e `gh-` não estão aqui: o que elas dizem é uma repetição e uma ordem, e `SEQUENCES` (abaixo) as prende.
    CASES[("bm-pessoa-duas-partes-sem-documento-fora-do-periodo", _doc)] = ["<TpVinc>3</TpVinc>", "<CNPJ_CPFPessoaVincd>44444444444</CNPJ_CPFPessoaVincd>"]

# O que o caso NÃO pode imprimir: o número da conta que não há, a agência que não há, e o marcador dela.
ABSENT = {}
for _doc in ("ccs0002", "accs005"):
    ABSENT[("aj-pessoa-conta-sem-agencia-e-mesmo-numero-em-outra-agencia", _doc)] = ["<AgIF>-", "<AgIF></AgIF>"]
    ABSENT[("al-pessoa-uma-conta-sem-numero", _doc)] = ["<CtCli>", "<CtPgto>"]
    ABSENT[("an-pessoa-duas-contas-sem-numero-em-agencias-diferentes", _doc)] = ["<CtCli>", "<CtPgto>"]
    ABSENT[("ao-pessoa-conta-sem-numero-e-sem-agencia", _doc)] = ["<CtCli>", "<CtPgto>", "<AgIF>"]
    ABSENT[("am-pessoa-duas-contas-sem-numero-na-mesma-agencia", _doc)] = ["<CtCli>", "<CtPgto>"]
    ABSENT[("gb-pessoa-duas-contas-sem-agencia-com-o-mesmo-numero", _doc)] = ["<AgIF>"]
    ABSENT[("gc-pessoa-conta-apagada-e-cadastrada-de-novo-com-o-mesmo-numero", _doc)] = ["<DtIni>2020-01-02</DtIni>"]
    ABSENT[("bm-pessoa-duas-partes-sem-documento-fora-do-periodo", _doc)] = ["Sem Documento", "<CNPJ_CPFPessoaVincd></CNPJ_CPFPessoaVincd>"]

# A parte sem documento fora do período não trava a geração nem vai ao arquivo: sai a parte com documento (Pedro, o
# procurador), e nem o nome da parte sem documento nem um documento vazio aparecem. Na pessoa consultada que é parte
# (Pedro), a parte sem documento da mesma conta também não é impressa.
for _doc in ("ccs0002", "accs005"):
    for _name in ("bf-pessoa-parte-sem-documento-fora-do-periodo", "bh-pessoa-parte-sem-documento-fora-do-periodo-com-documento-nulo"):
        CASES[(_name, _doc)] = ["<TpVinc>3</TpVinc>", "<CNPJ_CPFPessoaVincd>44444444444</CNPJ_CPFPessoaVincd>"]
        ABSENT[(_name, _doc)] = ["Sem Documento", "<CNPJ_CPFPessoaVincd></CNPJ_CPFPessoaVincd>"]
    CASES[("bl-pessoa-consultada-e-parte-e-outra-parte-sem-documento-no-periodo", _doc)] = ["<TpVincBDV>3</TpVincBDV>", "<TpVinc>1</TpVinc>"]
    ABSENT[("bl-pessoa-consultada-e-parte-e-outra-parte-sem-documento-no-periodo", _doc)] = [
        "Sem Documento", "<CNPJ_CPFPessoaVincd></CNPJ_CPFPessoaVincd>"]
CASES[("bg-conta-parte-sem-documento-fora-do-periodo", "ccs0004")] = ["<SitCt>1</SitCt>", "<CNPJ_CPFPessoa>44444444444</CNPJ_CPFPessoa>"]
ABSENT[("bg-conta-parte-sem-documento-fora-do-periodo", "ccs0004")] = ["Sem Documento", "<CNPJ_CPFPessoa></CNPJ_CPFPessoa>"]

# O documento de uma pessoa chega canônico (`normalize: alphanumeric`): uma pessoa sob liminar que o CRM grava em minúsculas, com
# tab e espaço sem quebra nas bordas ou com sublinhado no meio sai como protegida (`SitInfDettVincd` 01 no CCS0002 e no
# ACCS005, omitida no CCS0004), e o nome e o documento dela, como gravados, nunca vão ao arquivo. O CCS0004 não imprime o
# nome de quem está sob liminar, e o documento que sai de quem não está é o canônico.
LOWER = "12abc34501de35"
UNDERSCORED = "444444_44444"
for _doc in ("ccs0002", "accs005"):
    CASES[("ck-pessoa-parte-sob-liminar-em-minusculas", _doc)] = ["<SitInfDettVincd>01</SitInfDettVincd>", "<NomPessoa>Maria Silva</NomPessoa>"]
    ABSENT[("ck-pessoa-parte-sob-liminar-em-minusculas", _doc)] = ["Empresa Alfa", LOWER]
    for _name in ("cl-pessoa-parte-sob-liminar-com-tab-e-nbsp", "cm-pessoa-parte-sob-liminar-com-sublinhado"):
        CASES[(_name, _doc)] = ["<SitInfDettVincd>01</SitInfDettVincd>", "<NomPessoa>Maria Silva</NomPessoa>"]
    ABSENT[("cl-pessoa-parte-sob-liminar-com-tab-e-nbsp", _doc)] = ["Pedro Lima", "\t", "\u00a0"]
    ABSENT[("cm-pessoa-parte-sob-liminar-com-sublinhado", _doc)] = ["Pedro Lima", UNDERSCORED]
    CASES[("cn-pessoa-titular-sob-liminar-em-minusculas", _doc)] = ["<SitInfDettVincd>01</SitInfDettVincd>", "<NomPessoa>Pedro Lima</NomPessoa>"]
    ABSENT[("cn-pessoa-titular-sob-liminar-em-minusculas", _doc)] = ["Empresa Alfa", LOWER]
    CASES[("cp-pessoa-parte-igual-ao-titular-em-minusculas", _doc)] = [
        "<NomPessoa>Empresa Alfa Ltda</NomPessoa>", "<NomPessoaVincd>Pedro Lima</NomPessoaVincd>"]
    ABSENT[("cp-pessoa-parte-igual-ao-titular-em-minusculas", _doc)] = ["<NomPessoaVincd>Empresa Alfa", LOWER]
    CASES[("cx-pessoa-parte-sem-liminar-gravada-com-sublinhado", _doc)] = [
        "<CNPJ_CPFPessoaVincd>44444444444</CNPJ_CPFPessoaVincd>", "<NomPessoaVincd>Pedro Lima</NomPessoaVincd>"]
    ABSENT[("cx-pessoa-parte-sem-liminar-gravada-com-sublinhado", _doc)] = [UNDERSCORED, "<SitInfDettVincd>"]
CASES[("cw-pessoa-parte-sem-liminar-gravada-em-minusculas", "ccs0002")] = [
    "<CNPJ_CPFPessoaVincd>12ABC34501DE35</CNPJ_CPFPessoaVincd>", "<NomPessoaVincd>Empresa Alfa Ltda</NomPessoaVincd>"]
ABSENT[("cw-pessoa-parte-sem-liminar-gravada-em-minusculas", "ccs0002")] = [LOWER, "<SitInfDettVincd>"]
CASES[("cv-conta-parte-repetida-gravada-de-duas-formas", "ccs0004")] = ["<SitCt>1</SitCt>"]  # a repetição de Pedro: `SEQUENCES`
CASES[("cq-conta-parte-sob-liminar-em-minusculas", "ccs0004")] = ["<SitCt>1</SitCt>", "<NomPessoa>Maria Silva</NomPessoa>"]
ABSENT[("cq-conta-parte-sob-liminar-em-minusculas", "ccs0004")] = ["Empresa Alfa", LOWER]
for _name in ("cr-conta-parte-sob-liminar-com-tab-e-nbsp", "cs-conta-parte-sob-liminar-com-sublinhado"):
    CASES[(_name, "ccs0004")] = ["<SitCt>1</SitCt>", "<NomPessoa>Maria Silva</NomPessoa>"]
ABSENT[("cr-conta-parte-sob-liminar-com-tab-e-nbsp", "ccs0004")] = ["Pedro Lima", "\t", "\u00a0"]
ABSENT[("cs-conta-parte-sob-liminar-com-sublinhado", "ccs0004")] = ["Pedro Lima", UNDERSCORED]
CASES[("ct-conta-titular-sob-liminar-em-minusculas", "ccs0004")] = ["<SitCt>1</SitCt>", "<NomPessoa>Pedro Lima</NomPessoa>"]
ABSENT[("ct-conta-titular-sob-liminar-em-minusculas", "ccs0004")] = ["Empresa Alfa", LOWER]
CASES[("cy-conta-parte-sem-liminar-gravada-em-minusculas", "ccs0004")] = [
    "<SitCt>1</SitCt>", "<CNPJ_CPFPessoa>12ABC34501DE35</CNPJ_CPFPessoa>"]
ABSENT[("cy-conta-parte-sem-liminar-gravada-em-minusculas", "ccs0004")] = [LOWER]
CASES[("cz-conta-parte-sem-liminar-gravada-com-sublinhado", "ccs0004")] = [
    "<SitCt>1</SitCt>", "<CNPJ_CPFPessoa>44444444444</CNPJ_CPFPessoa>"]
ABSENT[("cz-conta-parte-sem-liminar-gravada-com-sublinhado", "ccs0004")] = [UNDERSCORED]

# O ACCS001 de uma conta sem número, de número repetido, de número apagado e cadastrado de novo, de instrumentos lidos em outra
# ordem, de participante vazio e de abertura escrita com fração. Os grupos saem na ordem de leitura (a dos ids), e cada trecho
# abaixo é uma sequência de grupos como o arquivo os escreve, para o teste pegar a ordem e não só a presença.
_MARIA, _JOAO, _PEDRO = "12345678901", "33333333333", "44444444444"
_GROUP_BREAK = "\n        </Grupo_ACCS001_Pessoa><Grupo_ACCS001_Pessoa>\n          "


def _group(op: str, document: str, start: str, end: str | None = None) -> str:
    group = (f"<TpOpCCS>{op}</TpOpCCS>\n          <QualifdrOpCCS>N</QualifdrOpCCS>\n          <TpPessoa>F</TpPessoa>\n"
             f"          <CNPJ_CPFPessoa>{document}</CNPJ_CPFPessoa>\n          <DtIni>{start}</DtIni>")
    return group + (f"\n          <DtFim>{end}</DtFim>" if end else "")


def _groups(*groups: str) -> str:
    return _GROUP_BREAK.join(groups)


# O que o caso diz com a ORDEM e a REPETIÇÃO de um elemento: (cenário, documento) -> [(elemento, valores na ordem em que o
# arquivo os escreve)]. É a lista inteira do elemento no arquivo, não trechos soltos (que passam com a ordem trocada e com a
# repetição colapsada): as contas lidas fora da ordem dos ids saem na ordem dos ids, as partes fora da ordem da lista saem na
# ordem dos ids, e a mesma pessoa ligada duas vezes à mesma conta (ou escrita de duas formas) sai duas vezes.
SEQUENCES = {}
for _doc in ("ccs0002", "accs005"):
    SEQUENCES[("gf-pessoa-contas-lidas-fora-da-ordem-dos-ids", _doc)] = [
        ("CtCli", ["200022", "100011"]), ("TpVinc", ["2", "3"]), ("CNPJ_CPFPessoaVincd", [_JOAO, _PEDRO])]
    SEQUENCES[("gh-pessoa-partes-com-ids-fora-da-ordem-da-lista", _doc)] = [
        ("CNPJ_CPFPessoaVincd", [_JOAO, _PEDRO]), ("NomPessoaVincd", ["Joao Souza", "Pedro Lima"])]
    SEQUENCES[("gd-pessoa-parte-vinculada-repetida-na-conta", _doc)] = [
        ("CNPJ_CPFPessoaVincd", [_JOAO, _JOAO]), ("NomPessoaVincd", ["Joao Souza", "Joao Souza"]), ("TpVinc", ["3", "3"])]
SEQUENCES[("cv-conta-parte-repetida-gravada-de-duas-formas", "ccs0004")] = [
    ("CNPJ_CPFPessoa", [_MARIA, _PEDRO, _PEDRO]), ("NomPessoa", ["Maria Silva", "Pedro Lima", "Pedro Lima"]), ("TpVincBDV", ["1", "3", "3"])]


def sequence_problems(text: str, sequences: list[tuple[str, list[str]]]) -> list[str]:
    """O que difere, por elemento, entre os valores que o arquivo escreve (na ordem) e os que o caso exige."""
    problems = []
    for tag, wanted in sequences:
        found = re.findall(rf"<{tag}>([^<]*)</{tag}>", text)
        if found != wanted:
            problems.append(f"<{tag}>: o arquivo escreve {found}, o caso exige {wanted}")
    return problems


# Um instrumento sem número, ou dois de mesmo número, ou dois sem número, e o de participante vazio de quem está no espelho:
# o arquivo é o da conta comum (a inclusão de Maria em 2026-12-08, uma operação), porque o id do instrumento os distingue e o
# que não vai ao arquivo não deixa rastro. O expected é o mesmo, byte a byte, nesses quatro e nos dois de abertura escrita com
# fração do ACCS001, então o trecho não os separa uns dos outros: pega a conta que some ou que se imprime duas vezes.
for _name in ("t-arquivo-conta-sem-numero", "u-arquivo-numero-repetido", "z-arquivo-duas-contas-sem-numero",
              "cj-arquivo-participante-vazio-de-pessoa-que-esta-no-espelho"):
    CASES[(_name, "accs001")] = [_groups(_group("I", _MARIA, "2026-12-08")), "<QtdOpCCS>1</QtdOpCCS>"]
ABSENT[("cj-arquivo-participante-vazio-de-pessoa-que-esta-no-espelho", "accs001")] = [_JOAO, _PEDRO]

# O número apagado e cadastrado de novo com dias de intervalo (e o instrumento sem número apagado ao lado de um vivo): o fim do
# antigo (A, com DtFim) vem antes do início do novo (I). Com o titular e o cotitular, o par vale para cada um, na ordem do
# cadastro. No mesmo dia o período segue contínuo: nenhuma operação, nem fim nem início.
_ENDED_AND_BORN_AGAIN = _groups(_group("A", _MARIA, "2020-05-01", "2026-12-05"), _group("I", _MARIA, "2026-12-08"))
for _name in ("fa-arquivo-numero-apagado-e-recriado-com-dias-de-intervalo", "x-arquivo-sem-numero-apagada-e-viva"):
    CASES[(_name, "accs001")] = [_ENDED_AND_BORN_AGAIN, "<QtdOpCCS>2</QtdOpCCS>"]
CASES[("fb-arquivo-numero-apagado-e-recriado-no-mesmo-dia", "accs001")] = ["<QtdOpCCS>0</QtdOpCCS>"]
ABSENT[("fb-arquivo-numero-apagado-e-recriado-no-mesmo-dia", "accs001")] = ["<TpOpCCS>", "<DtFim>"]
CASES[("fc-arquivo-vinculo-de-conta-recriada", "accs001")] = [
    _groups(_group("A", _MARIA, "2020-05-01", "2026-12-05"), _group("I", _MARIA, "2026-12-08"),
            _group("A", _JOAO, "2020-05-01", "2026-12-05"), _group("I", _JOAO, "2026-12-08")),
    "<QtdOpCCS>4</QtdOpCCS>"]

# A ordem de leitura dos instrumentos é a dos ids (c1 e depois c9), não a do texto dos números, e os períodos de cada pessoa saem
# nessa ordem: o de c1 (de 2026-12-04 a 2026-12-06) vem antes do de c9 (desde 2026-12-08).
_C1_THEN_C9 = _groups(_group("I", _MARIA, "2026-12-04", "2026-12-06"), _group("I", _MARIA, "2026-12-08"))
CASES[("ff-arquivo-numeros-diferentes-com-ids-na-ordem-de-leitura", "accs001")] = [_C1_THEN_C9, "<QtdOpCCS>2</QtdOpCCS>"]
CASES[("fd-arquivo-mesmo-numero-com-ids-na-ordem-de-leitura", "accs001")] = [
    _groups(_group("I", _MARIA, "2026-12-04", "2026-12-06"), _group("I", _MARIA, "2026-12-08"),
            _group("I", _JOAO, "2026-12-04", "2026-12-06"), _group("I", _PEDRO, "2026-12-08")),
    "<QtdOpCCS>4</QtdOpCCS>"]
CASES[("fg-arquivo-parte-em-dois-instrumentos-de-numeros-diferentes", "accs001")] = [
    _groups(_group("I", _MARIA, "2026-12-04", "2026-12-06"), _group("I", _MARIA, "2026-12-08"),
            _group("I", _JOAO, "2026-12-04", "2026-12-06"), _group("I", _JOAO, "2026-12-08")),
    "<QtdOpCCS>4</QtdOpCCS>"]
# Os dois participantes saem na ordem em que o arquivo de hoje lê o primeiro instrumento de cada um (99999999, o c1, antes do
# 12345678, o c9), e não na ordem de texto da base.
CASES[("fh-arquivo-participantes-em-ordem-de-texto-inversa-a-dos-ids", "accs001")] = [
    "<CNPJBasePart>99999999</CNPJBasePart><Grupo_ACCS001_Pessoa>\n          " + _group("I", _MARIA, "2026-12-04")
    + "\n        </Grupo_ACCS001_Pessoa>\n      </Repet_ACCS001_Pessoa>\n      <Repet_ACCS001_Pessoa>\n"
    "        <CNPJBasePart>12345678</CNPJBasePart><Grupo_ACCS001_Pessoa>\n          " + _group("I", _MARIA, "2026-12-08"),
    "<QtdOpCCS>2</QtdOpCCS>"]

# O instrumento de participante só com espaços fica fora do arquivo com o procurador dele (Joao e Pedro não saem), e o de Maria
# entra com a outra pessoa dela.
CASES[("ch-arquivo-instrumento-com-participante-so-com-espacos", "accs001")] = [
    _groups(_group("I", _MARIA, "2026-12-08"), _group("I", "55555555555", "2026-12-08")), "<QtdOpCCS>2</QtdOpCCS>"]
ABSENT[("ch-arquivo-instrumento-com-participante-so-com-espacos", "accs001")] = [_JOAO, _PEDRO]

# A abertura escrita com fração (zero ou em vírgula) sai no dia escrito, 2026-12-08, nos quatro documentos: nem o dia UTC de
# outro instante, nem o início da parte (2026-12-01 no arquivo, 2020-01-02 nos outros) o substitui.
CASES[("ca-arquivo-abertura-escrita-com-fracao-zero", "accs001")] = ["<DtIni>2026-12-08</DtIni>"]
CASES[("da-arquivo-abertura-escrita-com-fracao-em-virgula", "accs001")] = ["<DtIni>2026-12-08</DtIni>"]
CASES[("ca-conta-abertura-escrita-com-fracao-zero", "ccs0004")] = ["<DtIniVinc>2026-12-08</DtIniVinc>"]
CASES[("da-conta-abertura-escrita-com-fracao-em-virgula", "ccs0004")] = ["<DtIniVinc>2026-12-08</DtIniVinc>"]
for _doc in ("ccs0002", "accs005"):
    CASES[("ca-pessoa-abertura-escrita-com-fracao-zero", _doc)] = ["<DtIni>2026-12-08</DtIni>"]
    CASES[("da-pessoa-abertura-escrita-com-fracao-em-virgula", _doc)] = ["<DtIni>2026-12-08</DtIni>"]

# O marcador do vazio na agência da conta (`whenBlank` do binding: ACCS001, CCS0002 e ACCS005) é só da chave: nenhum
# elemento de arquivo algum leva só ele. O ACCS001 não lê a agência, e os outros dois a imprimem só depois de tirar o
# marcador (`branch(c)`); este teste pega o dia em que um deles o deixar passar.
BLANK_MARKER = re.compile(r"<(\w+)>\s*-\s*</\1>")


def expected_files() -> list[tuple[str, str, Path]]:
    """(cenário, documento, caminho) de cada `expected/<documento>.txt` dos cenários da família."""
    found = []
    for path in sorted(SCENARIOS.glob("*/expected/*.txt")):
        found.append((path.parent.parent.name, path.stem, path))
    return found


def xmllint(schema: Path, file: Path) -> subprocess.CompletedProcess:
    # Bytes, não texto: a saída do xmllint não é parte do que se compara, e nada aqui converte quebra de linha.
    return subprocess.run(["xmllint", "--noout", "--schema", str(schema), str(file)], capture_output=True)


class CcsExpectedAgainstXsd(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.files = expected_files()

    def test_xmllint_is_installed(self) -> None:
        # Reprova, não pula: sem o validador, "o XSD aceita" nunca foi verificado (na CI: libxml2-utils).
        self.assertIsNotNone(shutil.which("xmllint"), "xmllint ausente: instale libxml2-utils")

    def test_the_four_documents_have_scenarios(self) -> None:
        # Uma pasta renomeada ou apagada não pode fazer o teste passar sobre nada.
        for document in DOCUMENTS:
            with self.subTest(document):
                self.assertTrue(DOCUMENTS[document].is_file(), f"sem o XSD {DOCUMENTS[document]}")
                mine = [name for _, name, _ in self.files if name == document]
                self.assertGreaterEqual(len(mine), 2, f"menos de dois cenários de {document} em {SCENARIOS}")

    def test_every_expected_is_declared_by_its_scenario(self) -> None:
        for scenario, document, path in self.files:
            with self.subTest(f"{scenario}/{document}"):
                self.assertIn(document, DOCUMENTS, f"{path} não é de um documento da família")
                meta = json.loads((SCENARIOS / scenario / "scenario.json").read_text(encoding="utf-8"))
                self.assertIn(f"br/bcb/ccs/{document}", meta["documents"])

    def test_every_expected_is_utf16be_with_a_bom(self) -> None:
        for scenario, document, path in self.files:
            with self.subTest(f"{scenario}/{document}"):
                data = path.read_bytes()
                self.assertTrue(data.startswith(BOM), "o Reporter entrega UTF-16BE com BOM")
                text = data[2:].decode("utf-16-be")
                self.assertTrue(text.startswith("<?xml"), "o arquivo começa pela declaração XML")
                self.assertEqual(0, text.count("\r"), "sem CR: o template da família é LF")

    def test_xmllint_reads_the_utf16_file_as_it_is(self) -> None:
        # Sem decodificar: o xmllint detecta o UTF-16 (pelo BOM) e valida os bytes do Reporter. O controle é um
        # arquivo cujo conteúdo foi lido de fato: a mesma cópia em UTF-8 com outro nome de elemento raiz é recusada.
        scenario, document, path = self.files[0]
        ok = xmllint(DOCUMENTS[document], path)
        self.assertEqual(0, ok.returncode, ok.stderr.decode(errors="replace"))
        text = path.read_bytes()[2:].decode("utf-16-be")
        with tempfile.TemporaryDirectory() as tmp:
            wrong = Path(tmp) / "outro-documento.xml"
            wrong.write_bytes(text.replace("<DOC ", "<DOCX ").replace("</DOC>", "</DOCX>").replace("<CCSDOC ", "<CCSDOCX ").replace("</CCSDOC>", "</CCSDOCX>").encode("utf-8"))
            refused = xmllint(DOCUMENTS[document], wrong)
        self.assertNotEqual(0, refused.returncode, "o xmllint aceitou um documento de outro elemento raiz")

    def test_every_expected_passes_the_official_xsd(self) -> None:
        self.assertTrue(self.files, f"nenhum expected em {SCENARIOS}")
        for scenario, document, path in self.files:
            with self.subTest(f"{scenario}/{document}"):
                run = xmllint(DOCUMENTS[document], path)
                self.assertEqual(0, run.returncode, run.stderr.decode(errors="replace"))

    def test_a_corrupted_copy_is_refused(self) -> None:
        # Controle negativo: a mesma cópia com a data de movimento fora do formato do XSD (xs:date) tem de ser
        # recusada por validade de esquema, não por XML malformado, senão o teste acima nunca teria como falhar.
        for scenario, document, path in self.files:
            with self.subTest(f"{scenario}/{document}"):
                data = path.read_bytes()
                text = data[2:].decode("utf-16-be")
                start = text.index("<DtMovto>") + len("<DtMovto>")
                day = text[start : text.index("</DtMovto>")]
                old = f"<DtMovto>{day}</DtMovto>".encode("utf-16-be")
                new = "<DtMovto>31/12/2026</DtMovto>".encode("utf-16-be")
                self.assertEqual(1, data.count(old), "a data de movimento aparece uma vez")
                with tempfile.TemporaryDirectory() as tmp:
                    bad = Path(tmp) / "corrompido.xml"
                    bad.write_bytes(data.replace(old, new))
                    run = xmllint(DOCUMENTS[document], bad)
                self.assertNotEqual(0, run.returncode, "o XSD aceitou a cópia corrompida")
                self.assertIn(b"Schemas validity error", run.stderr, run.stderr.decode(errors="replace"))

    def test_each_case_says_what_it_is_named_for(self) -> None:
        seen = set()
        for scenario, document, path in self.files:
            wanted = CASES.get((scenario, document))
            if wanted is None:
                continue
            seen.add((scenario, document))
            with self.subTest(f"{scenario}/{document}"):
                text = path.read_bytes()[2:].decode("utf-16-be")
                for snippet in wanted:
                    self.assertIn(snippet, text)
        self.assertEqual(set(CASES), seen, "um caso listado aqui não tem expected")

    def test_each_case_keeps_the_order_and_the_repetition_it_is_named_for(self) -> None:
        seen = set()
        for scenario, document, path in self.files:
            wanted = SEQUENCES.get((scenario, document))
            if wanted is None:
                continue
            seen.add((scenario, document))
            with self.subTest(f"{scenario}/{document}"):
                text = path.read_bytes()[2:].decode("utf-16-be")
                self.assertEqual([], sequence_problems(text, wanted))
        self.assertEqual(set(SEQUENCES), seen, "um caso listado aqui não tem expected")

    def test_the_sequence_check_sees_a_swap_and_a_collapse(self) -> None:
        # Controle do próprio teste: a ordem trocada e a repetição colapsada são problemas, e o arquivo verdadeiro não.
        file = "<CtCli>200022</CtCli><CtCli>100011</CtCli><NomPessoa>Pedro</NomPessoa><NomPessoa>Pedro</NomPessoa>"
        true_sequences = [("CtCli", ["200022", "100011"]), ("NomPessoa", ["Pedro", "Pedro"])]
        self.assertEqual([], sequence_problems(file, true_sequences))
        swapped = file.replace("200022", "@").replace("100011", "200022").replace("@", "100011")
        self.assertEqual(1, len(sequence_problems(swapped, true_sequences)))
        collapsed = file.replace("<NomPessoa>Pedro</NomPessoa>", "", 1)
        self.assertEqual(1, len(sequence_problems(collapsed, true_sequences)))

    def test_each_case_leaves_out_what_it_must_not_print(self) -> None:
        seen = set()
        for scenario, document, path in self.files:
            unwanted = ABSENT.get((scenario, document))
            if unwanted is None:
                continue
            seen.add((scenario, document))
            with self.subTest(f"{scenario}/{document}"):
                text = path.read_bytes()[2:].decode("utf-16-be")
                for snippet in unwanted:
                    self.assertNotIn(snippet, text)
        self.assertEqual(set(ABSENT), seen, "um caso listado aqui não tem expected")

    def test_the_blank_marker_of_the_account_key_never_reaches_a_file(self) -> None:
        for scenario, document, path in self.files:
            with self.subTest(f"{scenario}/{document}"):
                text = path.read_bytes()[2:].decode("utf-16-be")
                self.assertIsNone(BLANK_MARKER.search(text), "um elemento do arquivo leva só o marcador do vazio")

    def test_the_marker_check_sees_a_marker_in_an_element(self) -> None:
        self.assertIsNotNone(BLANK_MARKER.search("<DtIni>2026-12-08</DtIni><CNPJ_CPFPessoa> - </CNPJ_CPFPessoa>"))
        self.assertIsNone(BLANK_MARKER.search("<DtIni>2026-12-08</DtIni>"))


if __name__ == "__main__":
    unittest.main()
