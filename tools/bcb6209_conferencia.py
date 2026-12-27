#!/usr/bin/env python3
# Copyright (c) 2026 Lerian Studio Ltd.
# Use of this source code is governed by the Elastic License 2.0
# that can be found in the LICENSE file.
"""Confere um BACEN.ZIP do documento 6209 contra o manual v2.0.8 do BCB, sem o contrato e sem o motor.

O conferidor lê só os oito arquivos do zip e só conhece o manual: não importa o
validador, não lê `br/` nem o catálogo. A CI do catálogo roda o conferidor sobre todo
gabarito do 6209 (tools/test_bcb6209_gabaritos.py); também dá para rodá-lo à mão sobre um BACEN.ZIP.

ERRO (não envie):
  * arquivo do §4 item 1 que não está na raiz do zip, ou entrada que não é um dos
    oito (pasta, `pasta/X.TXT`, `__MACOSX/...`, nome em minúsculas);
  * arquivo com a marca de UTF-8, com caractere de controle (inclusive o TAB), com
    sequência de UTF-8 (o §4 item 2 pede ISO 8859-1), com quebra de linha depois do
    último registro ou com quebra diferente de CR LF entre os registros;
  * cabeçalho sem as posições do §3 (32; 30 no DATABASE) ou sem o nome do arquivo, com
    data de geração que não é AAAAMMDD de um dia que existe, com identificador que não
    tem oito letras ou dígitos, ou com quantidade diferente da de registros;
  * data de geração ou identificador diferentes entre os oito cabeçalhos (§4 item 4: o
    conglomerado leva o ISPB da líder nos oito), ou identificador diferente do pedido;
  * DATABASE com registro (§3.8), com data-base que não é o último mês de um trimestre
    desde 201812 (§4.2, VCRD0029) ou diferente do trimestre pedido;
  * registro com tamanho errado, com ano e trimestre diferentes dos do DATABASE, com
    número que não é só de dígitos (picture 9), com código fora da tabela do manual ou
    com a chave do arquivo repetida;
  * TRANSOPA com produto 07 e valor (§3.5), com acesso ao ATM 01 a 03 fora do canal 06 ou
    com 04 no canal 06; ESTATCRT com bandeira 00 fora da função S, ou função S sem ela;
  * CONGLOME com nome em branco ou alinhado à direita, com ISPB ou raiz do CNPJ fora do
    formato, ou com a instituição líder fora da primeira linha (§3.1);
  * data de geração que não passa do último dia do trimestre da data-base (leitura nossa: o VCRD5001,
    M p.27, cobre só o cabeçalho do DATABASE e diz só que a data nele é o dia do envio);
  * TRANSOPA com canal 99 (o registro é nomeado) num arquivo gerado antes de 01/04/2027 (a tabela da M p.16 vai
    até 31/03/2027, sem o 99; a nota 1 manda o caso ao 05);
  * USUREMOT com mais de um registro (§3.2);
  * entrada do zip fora do Deflate convencional (FAQ do STA, item 2.4: Deflate64, LZMA, BZIP2, PPMd...); só a
    entrada sem compressão é AVISO; quando o zipfile não lê o método, o conteúdo não é conferido;
  * CONTATOS fora do quadro do §3.7: um D, dois T e um I, e-mail fora do formato ou
    com maiúscula, linha I com nome, cargo ou telefone, linha D ou T sem eles, cargo do
    D que não é `Diretor de SPB`, campo alinhado à direita;
  * com `--lider SIM`, CONGLOME só com o cabeçalho; com `--lider NÃO`, CONGLOME com
    registro (nota (1) do §3.1).
AVISO (quem aprova decide):
  * TRANSOPA sem registro (pode ser erro de escopo do mapeamento; confirme que não houve operação no trimestre);
  * USUREMOT só com o cabeçalho, que a nota 1 da M p.8 reserva para quem não oferece o canal
    ao cliente; um aviso só, mais forte, quando o TRANSOPA tem quantidade no canal 01 ou 03 (leitura nossa: o 08,
    API, é o canal do sistema de um parceiro, não o canal remoto da instituição para o USUREMOT; o usuário
    do BaaS não tem posição no registro);
  * TRANSOPA com quantidade no acesso ATM 02 ou 03 (terminal de acesso aberto, M p.19, nota 5)
    sem terminal de compartilhamento 02 ou 03 com quantidade no ESTATATM (M p.13); a nota 5 só remete à tabela
    "Tipo de Compartilhamento", que chama o 02 de "Acesso Aberto" e descreve o 03 como terminais abertos a
    não-clientes por acordo bilateral; contar o 03 como aberto é leitura nossa;
  * ESTATATM sem registro quando o TRANSOPA tem quantidade no canal 06 (a rede pode ter fechado antes do
    fim do trimestre, FAQ 6.3.1; o saque em rede de terceiros não entra no TRANSOPA, FAQ 6.4.21, mas o
    terminal de terceiros sob outsourcing e não aberto entra no ESTATATM, FAQ 6.3.4);
  * canal 99 no TRANSOPA com data de geração desde 01/04/2027 e data-base até 2026-12: o manual
    não diz se a tabela de canal segue a data do envio ou a data-base; o CRD escolhe o leiaute
    pela data-base (VCRD0029, M p.27), e o 99 pode ser recusado;
  * identificador do cabeçalho com letras quando o CONGLOME tem registro: o cabeçalho leva o
    ISPB da líder (M p.25, item 4);
  * entrada do zip sem compressão (FAQ do STA, item 2.4), e arquivo com nome diferente de BACEN.ZIP,
    sem distinguir maiúscula de minúscula (o nome vem da M p.25, item 1; o FAQ do STA, item 2.4, pede só o final .zip);
  * CONTATOS com nome ou cargo que tem uma palavra começando com minúscula (iniciais em maiúsculas,
    M p.23), fora os artigos e as preposições a, o, as, os, e, em, no, na, nos, nas, para, por, com,
    ao, aos, à, às, de, da, do, das e dos (leitura nossa: o manual não lista exceções);
  * com `--esperado`, CONTATOS que difere do esperado: na retificação os contatos são os de hoje
    (leitura nossa, M p.22), e só os outros sete arquivos são comparados com erro;
  * data de geração dos cabeçalhos que não é a de hoje (a data de geração é a data do envio);
  * regra de conjunto que não foi conferida porque um registro falhou na largura (a regra
    da líder, quando o registro 1 falhou; o quadro do CONTATOS, quando qualquer linha falhou).

O home banking de PJ e o office banking de PF não têm posição no registro do USUREMOT
(§3.2): a conferência da largura do registro é a regra deles.

Uso:
  python3 tools/bcb6209_conferencia.py BACEN.ZIP [--trimestre 2027-03] [--identificador 12345678] [--lider SIM] [--esperado pasta]

  --trimestre     a data-base do DATABASE tem de ser a do trimestre (AAAA-MM, mês 03, 06, 09 ou 12);
  --identificador o ISPB (ou a raiz do CNPJ) dos oito cabeçalhos tem de ser este;
  --lider SIM     a instituição lidera um conglomerado: o CONGLOME tem registro;
  --lider NÃO     a instituição não participa de conglomerado: o CONGLOME só tem o cabeçalho (NAO vale);
  --esperado      a pasta com os oito TXT esperados, comparados só nos registros (e no cabeçalho sem a
                  data de geração), como conjunto de registros, sem importar a ordem; a diferença no
                  CONTATOS só avisa. Na retificação, use a pasta da cópia que o BCB aceitou, já com a correção que a retificação faz (M p.26, 4.1).

Saída: 0 sem erro; 1 com erro; 2 quando não consegue ler o zip, a pasta --esperado ou a chamada.

O relatório diz o arquivo, o registro e a regra. Ele nunca escreve o conteúdo do
CONTATOS (nome, telefone, e-mail e cargo são de pessoas) nem caractere de controle: o
código do caractere sai em hexadecimal. Valor de cabeçalho pode aparecer só como a
quantidade (regra da quantidade de registros) e a data de geração (aviso de data); o
identificador do cabeçalho nunca sai.
"""

from __future__ import annotations

import argparse
import re
import sys
import zipfile
import zlib
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path

# O zipfile também guarda esse import: um Python sem o módulo _lzma só não lê entradas LZMA.
try:
    import lzma
    _LZMA_ERRORS = (lzma.LZMAError,)
except ImportError:
    _LZMA_ERRORS = ()

# Os oito arquivos da raiz do zip, na ordem de filing.archive.files.
FILES = ["CONGLOME", "USUREMOT", "ESTATCRT", "ESTATATM", "TRANSOPA", "OPEINTRA", "CONTATOS", "DATABASE"]
UFS = set("AC AL AM AP BA CE DF ES GO MA MG MS MT PA PB PE PI PR RJ RN RO RR RS SC SE SP TO".split())
N, A = "N", "A"
HEADER_WIDTH = 32
DATABASE_WIDTH = 30
# Cada campo: (nome, tamanho, tipo, tabela do manual). Os cinco primeiros caracteres de
# todo registro são o ano (4) e o trimestre (1).
FIELDS = {
    "CONGLOME": [("nome", 50, A, None), ("ispb", 8, A, None)],
    "USUREMOT": [(n, 9, N, None) for n in ("internet PF", "internet PJ", "home PF", "office PJ", "mobile PF", "mobile PJ")],
    "ESTATCRT": [("função", 1, A, {"S", "E"}), ("bandeira", 2, A, {"00", "01", "02", "03", "04", "99"}),
                 ("cartões", 12, N, None), ("quantidade", 12, N, None), ("valor", 15, N, None)],
    "ESTATATM": [("função", 2, A, {"%02d" % i for i in range(1, 9)}), ("localização", 2, A, {"01", "02", "04"}),
                 ("compartilhamento", 2, A, {"01", "02", "03"}), ("UF", 2, A, UFS), ("quantidade", 9, N, None)],
    "TRANSOPA": [("canal", 2, A, {"%02d" % i for i in range(1, 9)} | {"99"}),
                 ("produto", 2, A, {"%02d" % i for i in range(1, 11)}),
                 ("acesso", 2, A, {"01", "02", "03", "04"}), ("quantidade", 12, N, None), ("valor", 15, N, None)],
    "OPEINTRA": [("operação", 2, A, {"%02d" % i for i in range(1, 11)}), ("quantidade", 12, N, None), ("valor", 15, N, None)],
    "CONTATOS": [("tipo", 1, A, {"D", "T", "I"}), ("nome", 50, A, None), ("cargo", 50, A, None),
                 ("telefone", 50, A, None), ("e-mail", 50, A, None)],
}
# A chave (grão) dos arquivos que a têm.
KEYS = {
    "CONGLOME": ["ispb"],
    "ESTATCRT": ["função", "bandeira"],
    "ESTATATM": ["função", "localização", "compartilhamento", "UF"],
    "TRANSOPA": ["canal", "produto", "acesso"],
    "OPEINTRA": ["operação"],
}
RECORD_WIDTHS = {name: 5 + sum(f[1] for f in fields) for name, fields in FIELDS.items()}
DIRECTOR_TITLE = "Diretor de SPB"
# Leitura nossa: artigos e preposições que o manual não lista como exceção à inicial maiúscula (M p.23).
PARTICLES = {"a", "o", "as", "os", "e", "em", "no", "na", "nos", "nas", "para", "por", "com", "ao", "aos",
             "à", "às", "de", "da", "do", "das", "dos"}
EMAIL = re.compile(r"[^\s@]+@[^\s@]+\.[^\s@]+")
CONTROL = re.compile(r"[\x00-\x09\x0b\x0c\x0e-\x1f\x7f-\x9f]")


class Report:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []

    def error(self, text: str) -> None:
        self.errors.append(text)

    def warn(self, text: str) -> None:
        self.warnings.append(text)


def today() -> date:
    """O dia em que o conferidor roda: a data local da máquina."""
    return date.today()


def conferir(files: dict[str, bytes], trimestre: str | None = None, identificador: str | None = None,
             lider: str | None = None, hoje: date | None = None) -> Report:
    """files: nome da entrada do zip -> bytes. trimestre é AAAA-MM; lider é "SIM" ou "NÃO"."""
    report = Report()
    hoje = hoje or today()
    expected = {name + ".TXT" for name in FILES}
    for missing in sorted(expected - set(files)):
        report.error(f"{missing}: não está na raiz do zip")
    for extra in sorted(set(files) - expected):
        report.error(f"BACEN.ZIP: tem {extra!r}, que não é um dos oito arquivos na raiz")

    headers: dict[str, tuple[str, str]] = {}  # arquivo -> (data, identificador)
    records: dict[str, list[str]] = {}
    base = ""
    for name in FILES:
        raw = files.get(name + ".TXT")
        if raw is None:
            continue
        file = name + ".TXT"
        if raw.startswith(b"\xef\xbb\xbf"):
            report.error(f"{file}: começa com a marca de UTF-8")
        if re.search(rb"[\xc2\xc3][\x80-\xbf]", raw):
            report.error(f"{file}: parece UTF-8, e o arquivo é ISO-8859-1")
        text = raw.decode("iso-8859-1")
        if text.endswith(("\r", "\n")):
            report.error(f"{file}: termina com quebra de linha")
            text = text[:-2] if text.endswith("\r\n") else text[:-1]
        lines = text.split("\r\n")
        if any("\r" in line or "\n" in line for line in lines):
            report.error(f"{file}: tem quebra de linha diferente de CR LF")
        for n, line in enumerate(lines):
            where = "cabeçalho" if n == 0 else f"registro {n}"
            for code in sorted(set(CONTROL.findall(line))):
                report.error(f"{file} {where}: caractere de controle 0x{ord(code):02X}")
        header = lines[0]
        width = DATABASE_WIDTH if name == "DATABASE" else HEADER_WIDTH
        if len(header) != width or header[:8] != name:
            report.error(f"{file}: o cabeçalho não tem {width} posições ou não começa com o nome do arquivo")
            continue
        date_text, ident = header[8:16], header[16:24]
        headers[name] = (date_text, ident)
        if not _valid_date(date_text):
            report.error(f"{file}: a data de geração não é AAAAMMDD")
        if not re.fullmatch(r"[0-9A-Z]{8}", ident):
            report.error(f"{file}: o ISPB ou raiz do CNPJ do cabeçalho não tem oito letras ou dígitos")
        if name == "DATABASE":
            if len(lines) > 1:
                report.error(f"{file}: tem registro, e o DATABASE só tem o cabeçalho")
            base = header[24:30]
            continue
        count = len(lines) - 1
        quantity = header[24:32]
        if not re.fullmatch(r"[0-9]{8}", quantity):
            report.error(f"{file}: o cabeçalho conta uma quantidade que não são oito dígitos, e o arquivo tem {count} registros")
        elif int(quantity) != count:
            report.error(f"{file}: o cabeçalho conta {int(quantity)} registros e o arquivo tem {count}")
        records[name] = lines[1:]

    dates = {h[0] for h in headers.values()}
    idents = {h[1] for h in headers.values()}
    if len(dates) > 1:
        report.error("BACEN.ZIP: a data de geração muda entre os arquivos")
    if len(idents) > 1:
        report.error("BACEN.ZIP: o identificador muda entre os arquivos")
    if identificador and any(i != identificador for i in idents):
        report.error("BACEN.ZIP: o identificador do cabeçalho não é o da instituição")
    if len(dates) == 1 and _valid_date(next(iter(dates))):
        sent = datetime.strptime(next(iter(dates)), "%Y%m%d").date()
        if sent != hoje:
            report.warn(f"BACEN.ZIP: a data de geração dos cabeçalhos ({sent.strftime('%d/%m/%Y')}) não é a de hoje "
                        f"({hoje.strftime('%d/%m/%Y')}); a data de geração do cabeçalho deve ser a data do envio")

    prefix = None
    if "DATABASE" in headers:
        if not re.fullmatch(r"[0-9]{4}(03|06|09|12)", base) or base < "201812":
            report.error("DATABASE.TXT: a data-base não é o último mês de um trimestre desde 201812")
        else:
            prefix = base[:4] + str(int(base[4:]) // 3)
        if trimestre and base != trimestre.replace("-", ""):
            report.error("DATABASE.TXT: a data-base não é a do trimestre pedido")

    _date_rules(headers, records, base, report)

    parsed: dict[str, list[dict[str, str] | None]] = {}
    for name, lines in records.items():
        values = _records(name, lines, prefix, report)
        parsed[name] = values
        _set_rules(name, values, headers[name][1], not lines, report)
        if name == "CONGLOME":
            if lider == "SIM" and not lines:
                report.error("CONGLOME.TXT: o CONGLOME não tem registro, e a instituição foi dada como líder de conglomerado")
            if lider == "NÃO" and lines:
                report.error("CONGLOME.TXT: o CONGLOME tem registro, e a instituição foi dada como fora de conglomerado")
    _cross_rules(parsed, report)
    return report


CHANNEL_99_FROM = "20270401"
DEFLATE64 = 9
# Métodos que o zipfile lê: stored, Deflate, BZIP2 e LZMA. Os demais (Deflate64, PPMd...) ficam de fora.
LEGIVEIS = (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED, zipfile.ZIP_BZIP2, zipfile.ZIP_LZMA)


def _date_rules(headers: dict[str, tuple[str, str]], records: dict[str, list[str]], base: str,
                report: Report) -> None:
    """Regras que cruzam a data de geração, a data-base, o canal 99 e o identificador do cabeçalho."""
    dates = {h[0] for h in headers.values()}
    if (len(dates) == 1 and _valid_date(next(iter(dates))) and re.fullmatch(r"[0-9]{4}(03|06|09|12)", base)
            and base >= "201812"):
        sent = next(iter(dates))
        # O último dia do trimestre da data-base: o dia 1 do mês seguinte menos um dia (dezembro: dia 31,
        # sem passar pelo ano seguinte, que estoura em 9999).
        year, month = int(base[:4]), int(base[4:])
        if month == 12:
            end = base + "31"
        else:
            end = (date(year, month + 1, 1) - timedelta(days=1)).strftime("%Y%m%d")
        if sent <= end:
            report.error("BACEN.ZIP: a data de geração dos cabeçalhos não passa do último dia do trimestre da data-base; "
                         "o VCRD5001 (M p.27) cobre só o cabeçalho do DATABASE.TXT e diz que a data nele é o dia do envio; que ela venha depois "
                         "do fim do trimestre, e em todos os cabeçalhos, é leitura nossa")
    transopa = headers.get("TRANSOPA")
    if transopa and _valid_date(transopa[0]):
        for n, line in enumerate(records.get("TRANSOPA", []), 1):
            if len(line) < 7 or line[5:7] != "99":
                continue
            where = f"TRANSOPA.TXT registro {n}"
            if transopa[0] < CHANNEL_99_FROM:
                report.error(f"{where}: tem canal 99 num arquivo gerado antes de 01/04/2027; até 31/03/2027 vale a "
                             "tabela de canal da M p.16, sem o 99; use o 05 (nota 1)")
            elif re.fullmatch(r"[0-9]{6}", base) and base <= "202612":
                report.warn(f"{where}: tem canal 99 com data-base até 2026-12; o manual não diz se a tabela de canal "
                            "segue a data do envio ou a data-base; o CRD escolhe o leiaute pela data-base "
                            "(VCRD0029, M p.27), e o 99 pode ser recusado")
    ident = next((h[1] for h in headers.values()), "")
    if records.get("CONGLOME") and re.search(r"[A-Z]", ident):
        report.warn("CONGLOME.TXT: o conglomerado tem registro e o identificador do cabeçalho tem letras; o cabeçalho "
                    "leva o ISPB da líder (M p.25, item 4), e a M p.6 também aceita os oito primeiros caracteres do CNPJ da líder")


def _valid_date(text: str) -> bool:
    # As duas: o strptime sozinho aceita "202704 1" como 2027-04-01.
    if not re.fullmatch(r"[0-9]{8}", text):
        return False
    try:
        datetime.strptime(text, "%Y%m%d")
    except ValueError:
        return False
    return True


def _records(name: str, lines: list[str], prefix: str | None, report: Report) -> list[dict[str, str] | None]:
    """Um item por linha, na ordem do arquivo; None na linha que não passou na largura."""
    file = name + ".TXT"
    width = RECORD_WIDTHS[name]
    seen: dict[tuple, int] = {}
    values = []
    for n, line in enumerate(lines, 1):
        if len(line) != width:
            report.error(f"{file} registro {n}: tem {len(line)} posições, e não {width}")
            values.append(None)
            continue
        if prefix and line[:5] != prefix:
            report.error(f"{file} registro {n}: o ano e o trimestre não são os do DATABASE")
        value: dict[str, str] = {}
        pos = 5
        for field, size, kind, table in FIELDS[name]:
            value[field] = line[pos:pos + size]
            pos += size
            if kind == N and not re.fullmatch(r"[0-9]+", value[field]):
                report.error(f"{file} registro {n}: o campo {field} não é um número com zeros à esquerda")
            if table and value[field] not in table:
                report.error(f"{file} registro {n}: o campo {field} tem código fora da tabela do manual")
        values.append(value)
        if name in KEYS:
            key = tuple(value[k] for k in KEYS[name])
            if key in seen:
                report.error(f"{file} registro {n}: repete a chave do registro {seen[key]}")
            seen.setdefault(key, n)
        _record_rules(name, n, value, report)
    return values


def _record_rules(name: str, n: int, v: dict[str, str], report: Report) -> None:
    where = f"{name}.TXT registro {n}"
    if name == "TRANSOPA":
        if (v["canal"] == "06") == (v["acesso"] == "04"):
            report.error(f"{where}: acesso ATM 01 a 03 só no canal 06, e 04 em todo outro canal")
        if v["produto"] == "07" and v["valor"].strip("0"):
            report.error(f"{where}: produto 07 com valor diferente de zero")
    if name == "ESTATCRT" and (v["função"] == "S") != (v["bandeira"] == "00"):
        report.error(f"{where}: a bandeira 00 é da função S, e só dela")
    if name == "CONGLOME":
        if not v["nome"].strip():
            report.error(f"{where}: nome em branco")
        elif v["nome"].startswith(" "):
            report.error(f"{where}: nome alinhado à direita")
        if not re.fullmatch(r"[0-9A-Z]{8}", v["ispb"]):
            report.error(f"{where}: ISPB ou raiz do CNPJ fora do formato")
    if name == "CONTATOS":
        email = v["e-mail"].rstrip()
        if not EMAIL.fullmatch(email) or email != email.lower():
            report.error(f"{where}: e-mail fora do formato ou com maiúscula")
        texts = [v["nome"].strip(), v["cargo"].strip(), v["telefone"].strip()]
        if v["tipo"] == "I" and any(texts):
            report.error(f"{where}: a linha I leva só o e-mail")
        if v["tipo"] in ("D", "T") and not all(texts):
            report.error(f"{where}: nome, cargo e telefone são obrigatórios")
        if v["tipo"] == "D" and texts[1] != DIRECTOR_TITLE:
            report.error(f"{where}: o cargo do diretor é o texto {DIRECTOR_TITLE}")
        if any(v[f].startswith(" ") and v[f].strip() for f in ("nome", "cargo", "telefone", "e-mail")):
            report.error(f"{where}: campo alinhado à direita")
        for field in ("nome", "cargo"):
            if any(w[0].islower() and w not in PARTICLES for w in v[field].split()):
                report.warn(f"{where}: uma palavra do {field} começa com minúscula; o manual pede iniciais em "
                            "maiúsculas (M p.23), fora artigos e preposições como de, da, do, em, para e com")


def _set_rules(name: str, values: list[dict[str, str] | None], ident: str, empty: bool, report: Report) -> None:
    """As regras do conjunto julgam os registros pela posição e pulam, com um aviso, o que não podem julgar:
    um registro que falhou na largura não tem campos."""
    file = name + ".TXT"
    if name == "CONTATOS":
        if None in values:
            report.warn(f"{file}: as regras do conjunto não foram conferidas por causa dos erros de largura")
        elif sorted(v["tipo"] for v in values) != ["D", "I", "T", "T"]:
            report.error(f"{file}: não tem um diretor, dois técnicos e um e-mail institucional")
    if name == "CONGLOME" and values:
        if values[0] is None:
            report.warn(f"{file}: a regra da instituição líder não foi conferida por causa do erro de largura do registro 1")
        elif values[0]["ispb"] != ident:
            report.error(f"{file} registro 1: o primeiro registro não é o da instituição líder, a do cabeçalho")
    if name == "USUREMOT" and len(values) > 1:
        report.error(f"{file}: tem mais de um registro")
    if name == "TRANSOPA" and empty:
        report.warn(f"{file}: não tem registro; um TRANSOPA vazio pode ser erro de escopo do mapeamento; "
                    "confirme que não houve operação no trimestre")


def _cross_rules(parsed: dict[str, list[dict[str, str] | None]], report: Report) -> None:
    """Avisos que cruzam dois arquivos do zip. Um registro que falhou na largura não tem campos e não entra."""
    transopa = [v for v in parsed.get("TRANSOPA", []) if v is not None]
    if "USUREMOT" in parsed and not parsed["USUREMOT"]:
        # Nota 1 da M p.8: o USUREMOT só com o cabeçalho é para quem não oferece o canal ao cliente.
        used = any(v["canal"] in ("01", "03") and v["quantidade"].strip("0") for v in transopa)
        if used:
            report.warn("USUREMOT.TXT: só o cabeçalho, mas o TRANSOPA tem quantidade no canal 01 ou 03 "
                        "(aplicativo ou navegador); a nota 1 da M p.8 reserva o arquivo só com o cabeçalho "
                        "para a instituição que não oferece o canal ao cliente")
        else:
            report.warn("USUREMOT.TXT: só o cabeçalho; vale para a instituição que não oferece o canal ao cliente "
                        "(M p.8, nota 1)")
    vazio_avisado = False
    if "ESTATATM" in parsed and not parsed["ESTATATM"] and any(
            v["canal"] == "06" and v["quantidade"].strip("0") for v in transopa):
        vazio_avisado = True
        primeiro = next(n for n, v in enumerate(parsed["TRANSOPA"], 1)
                        if v is not None and v["canal"] == "06" and v["quantidade"].strip("0"))
        report.warn(f"ESTATATM.TXT: não tem registro, e o TRANSOPA tem o canal 06 (caixa eletrônico; "
                    f"primeiro registro: TRANSOPA.TXT registro {primeiro}); "
                    "a rede pode ter fechado antes do fim do trimestre (FAQ 6.3.1); o saque em rede de terceiros "
                    "não entra no TRANSOPA, e quem informa é o dono do terminal (FAQ 6.4.21), mas o terminal de "
                    "terceiros contratado sob outsourcing, se não é aberto, entra no ESTATATM (FAQ 6.3.4; nota 4 da M p.19)")
    abertos = [n for n, v in enumerate(parsed.get("TRANSOPA", []), 1)
               if v is not None and v["acesso"] in ("02", "03") and v["quantidade"].strip("0")]
    # Com o ESTATATM vazio e o canal 06 no TRANSOPA, o aviso acima já disse o que falta: um aviso só.
    if "ESTATATM" in parsed and abertos and not vazio_avisado:
        # M p.19, nota 5: "acesso aberto" do TRANSOPA é o da tabela de compartilhamento do ESTATATM (M p.13).
        lidos = [v for v in parsed["ESTATATM"] if v is not None]
        opened = any(v["compartilhamento"] in ("02", "03") and v["quantidade"].strip("0") for v in lidos)
        if not opened:
            onde = f"primeiro registro: {abertos[0]}"
            if len(lidos) < len(parsed["ESTATATM"]):
                # Um registro do ESTATATM falhou na largura e não foi lido: não dá para dizer que o terminal falta.
                report.warn(f"TRANSOPA.TXT: tem transação no acesso ATM 02 ou 03 (terminal de acesso aberto, M p.19, "
                            f"nota 5; {onde}), e um registro do ESTATATM não passou na largura e não foi lido; "
                            "corrija o erro de largura e confira a rede de caixas")
            else:
                report.warn(f"TRANSOPA.TXT: tem transação no acesso ATM 02 ou 03 (terminal de acesso aberto, M p.19, "
                            f"nota 5; {onde}), e o ESTATATM não tem terminal de compartilhamento 02 ou 03 com "
                            "quantidade (M p.13); confira a rede de caixas")


class ReadError(Exception):
    """Uma entrada que o conferidor não consegue ler (saída 2)."""

    def __init__(self, reason: str, subject: str | None = None) -> None:
        super().__init__(reason)
        self.subject = subject


def _safe(text: str) -> str:
    """O texto sem caractere de controle: o código sai em hexadecimal."""
    return CONTROL.sub(lambda m: "\\x%02x" % ord(m.group()), text).replace("\n", "\\n").replace("\r", "\\r")


def read_zip(path: Path) -> dict[str, bytes]:
    """Lê toda entrada do zip, pasta inclusive (a regra da raiz as vê)."""
    try:
        with zipfile.ZipFile(path) as zf:
            names = zf.namelist()
            for name, times in sorted(Counter(names).items()):
                if times > 1:
                    raise ReadError(f"o nome {name!r} aparece mais de uma vez no zip")
            # Método que o zipfile não lê: a entrada fica de fora, e a regra do contêiner a recusa.
            return {i.filename: zf.read(i.filename) for i in zf.infolist() if i.compress_type in LEGIVEIS}
    except (OSError, EOFError, RuntimeError, ValueError, *_LZMA_ERRORS, zipfile.BadZipFile, zlib.error) as exc:
        raise ReadError(_safe(f"{type(exc).__name__}: {exc}")) from exc


def zip_methods(path: Path) -> list[tuple[str, int]]:
    """O nome e o método de compressão de cada entrada que não é pasta."""
    try:
        with zipfile.ZipFile(path) as zf:
            return [(i.filename, i.compress_type) for i in zf.infolist() if not i.is_dir()]
    except (OSError, EOFError, RuntimeError, ValueError, *_LZMA_ERRORS, zipfile.BadZipFile, zlib.error) as exc:
        raise ReadError(_safe(f"{type(exc).__name__}: {exc}")) from exc


def container_rules(path: Path, methods: list[tuple[str, int]], report: Report) -> bool:
    """O zip como contêiner (FAQ do STA, item 2.4). Devolve True quando há entrada que o conferidor não lê."""
    ilegivel = False
    for name, method in methods:
        if method == zipfile.ZIP_STORED:
            report.warn(f"BACEN.ZIP: a entrada {_safe(repr(name))} não está comprimida; o STA pede Deflate "
                        "(FAQ do STA, item 2.4)")
        elif method == DEFLATE64:
            ilegivel = True
            report.error(f"BACEN.ZIP: a entrada {_safe(repr(name))} está em Deflate64; o STA pede Deflate convencional "
                         "(FAQ do STA, item 2.4); compacte de novo com uma ferramenta padrão")
        elif method != zipfile.ZIP_DEFLATED:
            ilegivel = ilegivel or method not in LEGIVEIS
            report.error(f"BACEN.ZIP: a entrada {_safe(repr(name))} não está em Deflate convencional (método {method}); "
                         "o STA pede Deflate, não Deflate64, LZMA, BZIP2 ou outro (FAQ do STA, item 2.4); "
                         "compacte de novo com uma ferramenta padrão")
    if path.name.upper() != "BACEN.ZIP":
        report.warn(f"o arquivo se chama {_safe(repr(path.name))}, e o nome é BACEN.ZIP (M p.25, item 1); renomeie o "
                    "arquivo para BACEN.ZIP antes do envio; o STA pede só nome terminado em .zip (FAQ do STA, item 2.4)")
    return ilegivel


def read_expected(folder: Path) -> dict[str, bytes]:
    """Os oito TXT da pasta; outros arquivos da pasta não contam."""
    if not folder.is_dir():
        raise ReadError("a pasta não existe", f"--esperado {_safe(str(folder))}")
    files: dict[str, bytes] = {}
    for name in FILES:
        file = folder / (name + ".TXT")
        try:
            files[name + ".TXT"] = file.read_bytes()
        except OSError as exc:
            raise ReadError(f"{name}.TXT não está na pasta ({type(exc).__name__})",
                            f"--esperado {_safe(str(file))}") from exc
    return files


def _lines(records: list[str], surplus: Counter) -> list[int]:
    """Os números das linhas (a 1 é o cabeçalho) dos registros que sobram do outro lado."""
    left = Counter(surplus)
    numbers = []
    for number, record in enumerate(records, start=2):
        if left[record] > 0:
            left[record] -= 1
            numbers.append(number)
    return numbers


def _listing(label: str, numbers: list[int]) -> str:
    shown = ", ".join(str(n) for n in numbers[:20])
    return f"\n  {label}: {shown}" + (", ..." if len(numbers) > 20 else "")


def compare(files: dict[str, bytes], expected: dict[str, bytes], report: Report) -> None:
    """Cabeçalho sem a data de geração, e os registros como conjunto com repetição, sem ordem.

    A saída leva só contagens e números de linha, nunca o texto de um registro: decidir pelo nome do arquivo ou
    pelo cabeçalho não basta (um TRANSOPA.TXT pode guardar linhas do CONTATOS) e a conferência nunca imprime os valores."""
    for name in FILES:
        file = name + ".TXT"
        if file not in files:
            continue
        got = files[file].decode("iso-8859-1").split("\r\n")
        want = expected[file].decode("iso-8859-1").split("\r\n")
        # Na retificação os contatos são os de hoje (leitura nossa, M p.22): a diferença no CONTATOS só avisa.
        notify = report.warn if name == "CONTATOS" else report.error
        if got[0][:8] + got[0][16:] != want[0][:8] + want[0][16:]:
            notify(f"{file}: o cabeçalho difere do esperado")
        missing = Counter(want[1:]) - Counter(got[1:])
        extra = Counter(got[1:]) - Counter(want[1:])
        if not missing and not extra:
            continue
        text = f"{file}: difere do esperado: {sum(missing.values())} faltam e {sum(extra.values())} sobram"
        if missing:
            text += _listing("faltam, nas linhas do esperado", _lines(want[1:], missing))
        if extra:
            text += _listing("sobram, nas linhas do zip", _lines(got[1:], extra))
        notify(text)


def _quarter(text: str) -> str:
    if not re.fullmatch(r"[0-9]{4}-(03|06|09|12)", text):
        raise argparse.ArgumentTypeError("use AAAA-MM com o mês 03, 06, 09 ou 12")
    return text


def _identifier(text: str) -> str:
    if not re.fullmatch(r"[0-9A-Z]{8}", text):
        raise argparse.ArgumentTypeError("use oito letras maiúsculas ou dígitos")
    return text


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("arquivo", type=Path, help="o BACEN.ZIP")
    parser.add_argument("--trimestre", type=_quarter, help="a data-base pedida, AAAA-MM (03, 06, 09 ou 12)")
    parser.add_argument("--identificador", type=_identifier, help="o ISPB ou a raiz do CNPJ dos cabeçalhos")
    parser.add_argument("--lider", choices=["SIM", "NÃO", "NAO"], help="a instituição lidera um conglomerado (SIM) ou não (NÃO)")
    parser.add_argument("--esperado", type=Path, help="pasta com os oito TXT esperados, comparados só nos registros")
    args = parser.parse_args(argv)

    try:
        files = read_zip(args.arquivo)
        methods = zip_methods(args.arquivo)
        expected = read_expected(args.esperado) if args.esperado else None
    except ReadError as exc:
        subject = exc.subject or _safe(str(args.arquivo))
        print(f"não consegui ler {subject}: {exc}", file=sys.stderr)
        return 2
    lider = "NÃO" if args.lider == "NAO" else args.lider
    container = Report()
    if container_rules(args.arquivo, methods, container):
        report = container
        report.warn("BACEN.ZIP: não conferi o conteúdo, porque há entrada com método de compressão que o conferidor não lê")
    else:
        report = conferir(files, args.trimestre, args.identificador, lider)
        report.errors[:0] = container.errors
        report.warnings[:0] = container.warnings
        if expected is not None:
            compare(files, expected, report)
    for text in report.errors:
        print(f"ERRO: {text}")
    for text in report.warnings:
        print(f"AVISO: {text}")
    print(f"{len(report.errors)} erro(s), {len(report.warnings)} aviso(s).")
    return 1 if report.errors else 0


if __name__ == "__main__":
    sys.exit(main())
