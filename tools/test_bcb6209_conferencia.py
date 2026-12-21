#!/usr/bin/env python3
# Copyright (c) 2026 Lerian Studio Ltd.
# Use of this source code is governed by the Elastic License 2.0
# that can be found in the LICENSE file.
"""Cada regra do conferidor do BACEN.ZIP do 6209 vista disparando.

Os arquivos são montados aqui, com dados que não são de ninguém (nomes de exemplo,
identificadores sintéticos). Um trimestre certo passa sem erro e sem aviso; cada teste
quebra uma coisa e exige a mensagem dela.

    python3 tools/test_bcb6209_conferencia.py
"""

from __future__ import annotations

import ast
import contextlib
import io
import re
import tempfile
import unittest
import warnings
import zipfile
from datetime import date
from pathlib import Path
from unittest import mock

import bcb6209_conferencia as conf

DATA = "20270415"
ID = "12345678"
HOJE = date(2027, 4, 15)
TOOLS = Path(__file__).resolve().parent


def arquivo(nome: str, *registros: str, data: str = DATA, ident: str = ID, quantidade: str | None = None) -> bytes:
    if nome == "DATABASE":
        header = nome + data + ident + "202703"
    else:
        header = nome + data + ident + (quantidade if quantidade is not None else "%08d" % len(registros))
    return "\r\n".join([header, *registros]).encode("iso-8859-1")


def contato(tipo: str, nome: str = "", cargo: str = "", telefone: str = "", email: str = "") -> str:
    return "20271" + tipo + nome.ljust(50) + cargo.ljust(50) + telefone.ljust(50) + email.ljust(50)


CONGLOME_1 = "20271" + "Instituição Exemplo Líder".ljust(50) + "12345678"
CONGLOME_2 = "20271" + "Participante Exemplo".ljust(50) + "87654321"
USUREMOT_1 = "20271" + "000000001" * 6
ESTATCRT_1 = "20271S00" + "0" * 39
ESTATCRT_2 = "20271E01" + "0" * 39
ESTATATM_1 = "20271010201SP000000003"
TRANSOPA_1 = "20271010904" + "0" * 11 + "1" + "0" * 14 + "5"
TRANSOPA_2 = "20271990704" + "0" * 11 + "1" + "0" * 15
TRANSOPA_3 = "20271060101" + "0" * 27
OPEINTRA_1 = "2027109" + "0" * 27
CONTATO_D = contato("D", "Pessoa Exemplo Um", "Diretor de SPB", "(00) 0000-0001", "um@exemplo.test")
CONTATO_T1 = contato("T", "Pessoa Exemplo Dois", "Analista Exemplo Um", "(00) 0000-0002", "dois@exemplo.test")
CONTATO_T2 = contato("T", "Pessoa Exemplo Tres", "Analista Exemplo Dois", "(00) 0000-0003", "tres@exemplo.test")
CONTATO_I = contato("I", email="institucional@exemplo.test")


def certo() -> dict[str, bytes]:
    """Um primeiro trimestre de 2027 certo, com dados de exemplo."""
    return {
        "CONGLOME.TXT": arquivo("CONGLOME", CONGLOME_1, CONGLOME_2),
        "USUREMOT.TXT": arquivo("USUREMOT", USUREMOT_1),
        "ESTATCRT.TXT": arquivo("ESTATCRT", ESTATCRT_1, ESTATCRT_2),
        "ESTATATM.TXT": arquivo("ESTATATM", ESTATATM_1),
        "TRANSOPA.TXT": arquivo("TRANSOPA", TRANSOPA_1, TRANSOPA_2, TRANSOPA_3),
        "OPEINTRA.TXT": arquivo("OPEINTRA", OPEINTRA_1),
        "CONTATOS.TXT": arquivo("CONTATOS", CONTATO_D, CONTATO_T1, CONTATO_T2, CONTATO_I),
        "DATABASE.TXT": arquivo("DATABASE"),
    }


def b(texto: str) -> bytes:
    return texto.encode("iso-8859-1")


def dobra(registro: str) -> tuple[bytes, bytes]:
    """Troca o registro por ele mesmo duas vezes (chave repetida)."""
    return b(registro), b(registro + "\r\n" + registro)


# (nome, arquivo, de, para, fragmento): troca de bytes sobre o arquivo certo.
QUEBRAS = [
    ("BOM de UTF-8", "CONGLOME.TXT", b"CONGLOME" + b(DATA), b"\xef\xbb\xbfCONGLOME" + b(DATA), "marca de UTF-8"),
    ("TAB no nome", "CONGLOME.TXT", b"Participante Exemplo", b"Participante\tExemplo", "caractere de controle 0x09"),
    ("travessão do cp1252", "CONGLOME.TXT", b"Participante", b"Participan\x97e", "caractere de controle 0x97"),
    ("í em UTF-8", "CONGLOME.TXT", b"L\xedder", "Líder".encode("utf-8"), "parece UTF-8"),
    ("º em UTF-8", "CONGLOME.TXT", b"Participante", "Participanteº".encode("utf-8"), "parece UTF-8"),
    ("só LF", "ESTATCRT.TXT", b"\r\n", b"\n", "quebra de linha diferente de CR LF"),
    ("cabeçalho curto", "OPEINTRA.TXT", b"OPEINTRA" + b(DATA) + b(ID), b"OPEINTRA" + b(DATA) + b(ID)[:-1], "o cabeçalho não tem"),
    ("cabeçalho com outro nome", "OPEINTRA.TXT", b"OPEINTRA" + b(DATA), b"OPEINTRX" + b(DATA), "o cabeçalho não tem"),
    ("data 31 de fevereiro", "USUREMOT.TXT", b(DATA), b"20270231", "a data de geração não é AAAAMMDD"),
    ("data com espaço", "USUREMOT.TXT", b(DATA), b"202704 1", "a data de geração não é AAAAMMDD"),
    ("identificador com minúscula", "USUREMOT.TXT", b(DATA + ID), b(DATA) + b"1234567a", "oito letras ou dígitos"),
    ("quantidade", "TRANSOPA.TXT", b"00000003\r\n", b"00000004\r\n", "o cabeçalho conta"),
    ("DATABASE com registro", "DATABASE.TXT", b"202703", b"202703\r\nX", "o DATABASE só tem o cabeçalho"),
    ("data-base fora do trimestre", "DATABASE.TXT", b"202703", b"202702", "último mês de um trimestre desde 201812"),
    ("data-base antes de 201812", "DATABASE.TXT", b"202703", b"201803", "último mês de um trimestre desde 201812"),
    ("data diferente", "USUREMOT.TXT", b(DATA), b"20270416", "a data de geração muda entre os arquivos"),
    ("identificador diferente", "USUREMOT.TXT", b(DATA + ID), b(DATA) + b"87654321", "o identificador muda entre os arquivos"),
    ("largura", "TRANSOPA.TXT", b"20271010904", b"202710109040", "posições, e não 38"),
    ("trimestre do registro", "ESTATATM.TXT", b"20271", b"20272", "não são os do DATABASE"),
    ("número com espaço", "OPEINTRA.TXT", b"20271090", b"2027109 ", "não é um número com zeros à esquerda"),
    ("número com ²", "USUREMOT.TXT", b"000000001", b"00000000\xb2", "não é um número com zeros à esquerda"),
    ("canal fora da tabela", "TRANSOPA.TXT", b"20271990704", b"20271000704", "código fora da tabela do manual"),
    ("produto fora da tabela", "TRANSOPA.TXT", b"20271010904", b"20271011104", "código fora da tabela do manual"),
    ("acesso fora da tabela", "TRANSOPA.TXT", b"20271010904", b"20271010905", "código fora da tabela do manual"),
    ("operação fora da tabela", "OPEINTRA.TXT", b"2027109", b"2027111", "código fora da tabela do manual"),
    ("função do cartão fora da tabela", "ESTATCRT.TXT", b"20271E01", b"20271X01", "código fora da tabela do manual"),
    ("bandeira fora da tabela", "ESTATCRT.TXT", b"20271E01", b"20271E05", "código fora da tabela do manual"),
    ("função do ATM fora da tabela", "ESTATATM.TXT", b"20271010201SP", b"20271090201SP", "código fora da tabela do manual"),
    ("localização fora da tabela", "ESTATATM.TXT", b"20271010201SP", b"20271010301SP", "código fora da tabela do manual"),
    ("compartilhamento fora da tabela", "ESTATATM.TXT", b"20271010201SP", b"20271010204SP", "código fora da tabela do manual"),
    ("UF fora da tabela", "ESTATATM.TXT", b"SP0", b"XX0", "código fora da tabela do manual"),
    ("tipo de contato fora da tabela", "CONTATOS.TXT", b"20271I ", b"20271X ", "código fora da tabela do manual"),
    ("chave repetida no TRANSOPA", "TRANSOPA.TXT", b"20271990704", b"20271010904", "repete a chave do registro"),
    ("chave repetida no CONGLOME", "CONGLOME.TXT", b"87654321", b"12345678", "repete a chave do registro"),
    ("chave repetida no ESTATCRT", "ESTATCRT.TXT", b"20271E01", b"20271S00", "repete a chave do registro"),
    ("chave repetida no ESTATATM", "ESTATATM.TXT", *dobra(ESTATATM_1), "repete a chave do registro"),
    ("chave repetida no OPEINTRA", "OPEINTRA.TXT", *dobra(OPEINTRA_1), "repete a chave do registro"),
    ("produto 07 com valor", "TRANSOPA.TXT", b(TRANSOPA_2), b(TRANSOPA_2[:-1] + "5"), "produto 07 com valor"),
    ("acesso fora do ATM", "TRANSOPA.TXT", b"20271010904", b"20271010901", "acesso ATM 01 a 03 só no canal 06"),
    ("acesso no ATM", "TRANSOPA.TXT", b"20271060101", b"20271060104", "acesso ATM 01 a 03 só no canal 06"),
    ("bandeira", "ESTATCRT.TXT", b"S00", b"S01", "a bandeira 00 é da função S"),
    ("emoney 00", "ESTATCRT.TXT", b"E01", b"E00", "a bandeira 00 é da função S"),
    ("nome do CONGLOME em branco", "CONGLOME.TXT", b("Participante Exemplo".ljust(50)), b" " * 50, "nome em branco ou alinhado à direita"),
    ("nome do CONGLOME à direita", "CONGLOME.TXT", b("Participante Exemplo".ljust(50)), b(" " + "Participante Exemplo".ljust(49)),
     "nome em branco ou alinhado à direita"),
    ("ISPB do CONGLOME fora do formato", "CONGLOME.TXT", b"87654321", b"8765432a", "ISPB ou raiz do CNPJ fora do formato"),
    ("líder fora da primeira linha", "CONGLOME.TXT", b("Instituição Exemplo Líder".ljust(50) + "12345678"),
     b("Instituição Exemplo Líder".ljust(50) + "11111111"), "instituição líder"),
    ("USUREMOT com dois registros", "USUREMOT.TXT", *dobra(USUREMOT_1), "tem mais de um registro"),
    ("sem técnico", "CONTATOS.TXT", b"20271T", b"20271D", "um diretor, dois técnicos e um e-mail institucional"),
    ("e-mail com maiúscula", "CONTATOS.TXT", b"um@exemplo.test", b"Um@exemplo.test", "e-mail fora do formato ou com maiúscula"),
    ("e-mail sem arroba", "CONTATOS.TXT", b"dois@exemplo.test", b"dois.exemplo.test", "e-mail fora do formato ou com maiúscula"),
    ("linha I com nome", "CONTATOS.TXT", b"20271I" + b" " * 21, b"20271I" + b"Pessoa Exemplo Quatro", "a linha I leva só o e-mail"),
    ("diretor sem nome", "CONTATOS.TXT", b("Pessoa Exemplo Um".ljust(50)), b" " * 50, "nome, cargo e telefone são obrigatórios"),
    ("cargo do diretor", "CONTATOS.TXT", b("Diretor de SPB".ljust(50)), b("Gerente Exemplo Um".ljust(50)), "Diretor de SPB"),
    ("cargo à direita", "CONTATOS.TXT", b("Analista Exemplo Um".ljust(50)), b(" " + "Analista Exemplo Um".ljust(49)),
     "campo alinhado à direita"),
]
# Quebras de CONTATOS, para a prova de privacidade.
QUEBRAS_DO_CONTATOS = [q for q in QUEBRAS if q[1] == "CONTATOS.TXT"] + [
    ("nome à direita", "CONTATOS.TXT", b("Pessoa Exemplo Dois".ljust(50)), b(" " + "Pessoa Exemplo Dois".ljust(49)),
     "campo alinhado à direita"),
]


def valores_do_contatos(conteudo: bytes) -> set[str]:
    """Os valores que nenhuma mensagem leva: nome, telefone e e-mail de toda linha, e o cargo de toda linha
    menos o texto exato `Diretor de SPB`; sem espaços nas pontas e sem vazios. Toda linha depois do cabeçalho
    conta, de qualquer largura: uma linha curta ou longa demais também carrega valores."""
    valores = set()
    for linha in conteudo.decode("iso-8859-1").split("\r\n")[1:]:
        nome, cargo, telefone, email = (linha[6 + 50 * i:56 + 50 * i].strip() for i in range(4))
        valores.update({nome, telefone, email})
        if cargo != "Diretor de SPB":
            valores.add(cargo)
    valores.discard("")
    return valores


class ConferenciaTest(unittest.TestCase):
    def assert_says(self, textos: list[str], fragmento: str) -> None:
        self.assertTrue(any(fragmento in t for t in textos), f"nenhuma mensagem com {fragmento!r}: {textos}")

    def assert_clean(self, report: conf.Report) -> None:
        for texto in report.errors + report.warnings:
            self.assertFalse(re.search(r"[\x00-\x1f\x7f-\x9f]", texto), f"caractere de controle em {texto!r}")

    # ------------------------------------------------------------ controle positivo
    def test_arquivo_certo_passa_sem_erro_nem_aviso(self) -> None:
        report = conf.conferir(certo(), trimestre="2027-03", identificador=ID, lider="SIM", hoje=HOJE)
        self.assertEqual([], report.errors)
        self.assertEqual([], report.warnings)

    def test_larguras_do_manual(self) -> None:
        self.assertEqual({"CONGLOME": 63, "USUREMOT": 59, "ESTATCRT": 47, "ESTATATM": 22, "TRANSOPA": 38,
                          "OPEINTRA": 34, "CONTATOS": 206}, conf.RECORD_WIDTHS)

    # ------------------------------------------------------------ quebras
    def test_cada_quebra_e_erro(self) -> None:
        for nome, arq, de, para, fragmento in QUEBRAS:
            with self.subTest(nome):
                d = certo()
                self.assertIn(de, d[arq])
                d[arq] = d[arq].replace(de, para)
                report = conf.conferir(d, hoje=HOJE)
                self.assert_says(report.errors, fragmento)
                self.assert_clean(report)

    def test_quebras_de_entrada(self) -> None:
        sem_conglome = certo()
        del sem_conglome["CONGLOME.TXT"]
        pasta = certo()
        conglome = pasta.pop("CONGLOME.TXT")
        pasta["BACEN/"] = b""
        pasta["BACEN/CONGLOME.TXT"] = conglome
        macosx = certo()
        macosx["__MACOSX/._CONGLOME.TXT"] = b"x"
        subpasta = certo()
        subpasta["pasta/X.TXT"] = b""
        minuscula = certo()
        minuscula["conglome.txt"] = minuscula["CONGLOME.TXT"]
        duplo = certo()
        duplo["CONGLOME.TXT.TXT"] = duplo["CONGLOME.TXT"]
        fim = certo()
        fim["OPEINTRA.TXT"] += b"\r\n"
        casos = [
            ("arquivo faltando", sem_conglome, "CONGLOME.TXT: não está na raiz do zip"),
            ("pasta no lugar da raiz", pasta, "CONGLOME.TXT: não está na raiz do zip"),
            ("entrada de pasta", pasta, "que não é um dos oito arquivos na raiz"),
            ("__MACOSX", macosx, "que não é um dos oito arquivos na raiz"),
            ("pasta/X.TXT", subpasta, "que não é um dos oito arquivos na raiz"),
            ("nome em minúsculas", minuscula, "que não é um dos oito arquivos na raiz"),
            ("CONGLOME.TXT.TXT", duplo, "que não é um dos oito arquivos na raiz"),
            ("CR LF depois do último registro", fim, "termina com quebra de linha"),
        ]
        for nome, d, fragmento in casos:
            with self.subTest(nome):
                report = conf.conferir(d, hoje=HOJE)
                self.assert_says(report.errors, fragmento)
                self.assert_clean(report)
        # só a quebra final: nenhum outro erro
        self.assertEqual(1, len(conf.conferir(fim, hoje=HOJE).errors))

    def test_controle_no_cabecalho_diz_cabecalho_e_no_registro_diz_o_numero(self) -> None:
        d = certo()
        d["OPEINTRA.TXT"] = d["OPEINTRA.TXT"].replace(b"OPEINTRA" + b(DATA), b"OPEINTRA" + b"2027041\x07")
        self.assert_says(conf.conferir(d, hoje=HOJE).errors, "OPEINTRA.TXT cabeçalho: caractere de controle 0x07")
        d = certo()
        d["CONGLOME.TXT"] = d["CONGLOME.TXT"].replace(b"Participante Exemplo", b"Participante\tExemplo")
        self.assert_says(conf.conferir(d, hoje=HOJE).errors, "CONGLOME.TXT registro 2: caractere de controle 0x09")

    def test_entrada_estranha_aparece_com_repr(self) -> None:
        d = certo()
        d["pasta/X.TXT"] = b""
        d["__MACOSX/\x1b[2J.TXT"] = b""
        report = conf.conferir(d, hoje=HOJE)
        self.assert_says(report.errors, "BACEN.ZIP: tem 'pasta/X.TXT', que não é um dos oito arquivos na raiz")
        for texto in report.errors:
            self.assertNotIn("\x1b", texto)

    def test_forma_das_mensagens(self) -> None:
        d = certo()
        d["OPEINTRA.TXT"] = d["OPEINTRA.TXT"].replace(b"2027109", b"2027111")
        self.assert_says(conf.conferir(d, hoje=HOJE).errors, "OPEINTRA.TXT registro 1: o campo operação")
        d = certo()
        d["USUREMOT.TXT"] = arquivo("USUREMOT", USUREMOT_1, USUREMOT_1)
        self.assert_says(conf.conferir(d, hoje=HOJE).errors, "USUREMOT.TXT: tem mais de um registro")

    def test_tab_nao_chega_cru_as_mensagens(self) -> None:
        d = certo()
        d["CONGLOME.TXT"] = d["CONGLOME.TXT"].replace(b"Participante Exemplo", b"Participante\tExemplo")
        report = conf.conferir(d, hoje=HOJE)
        self.assert_says(report.errors, "0x09")
        self.assertFalse(any("\t" in t for t in report.errors + report.warnings))

    def test_cabecalho_sem_caractere_de_controle(self) -> None:
        sujo = "\x1b[2J"
        casos = {
            "quantidade": arquivo("TRANSOPA", TRANSOPA_1, TRANSOPA_2, TRANSOPA_3, quantidade=sujo.ljust(8)),
            "identificador": arquivo("TRANSOPA", TRANSOPA_1, TRANSOPA_2, TRANSOPA_3, ident=sujo.ljust(8)),
            "data": arquivo("TRANSOPA", TRANSOPA_1, TRANSOPA_2, TRANSOPA_3, data=sujo.ljust(8)),
        }
        for nome, conteudo in casos.items():
            with self.subTest(nome):
                d = certo()
                d["TRANSOPA.TXT"] = conteudo
                report = conf.conferir(d, trimestre="2027-03", identificador=ID, hoje=HOJE)
                self.assertTrue(report.errors)
                for texto in report.errors + report.warnings:
                    self.assertNotIn("\x1b", texto)
                    self.assertNotIn("[2J", texto)

    def test_datas_diferentes_nos_cabecalhos_e_erro(self) -> None:
        d = certo()
        d["USUREMOT.TXT"] = d["USUREMOT.TXT"].replace(b(DATA), b"20270416")
        report = conf.conferir(d, hoje=HOJE)
        self.assert_says(report.errors, "a data de geração muda entre os arquivos")
        self.assertFalse(any("o identificador muda" in e for e in report.errors))

    def test_identificadores_diferentes_nos_cabecalhos_e_erro(self) -> None:
        d = certo()
        d["USUREMOT.TXT"] = d["USUREMOT.TXT"].replace(b(DATA + ID), b(DATA) + b"87654321")
        report = conf.conferir(d, hoje=HOJE)
        self.assert_says(report.errors, "o identificador muda entre os arquivos")
        self.assertFalse(any("a data de geração muda" in e for e in report.errors))

    def test_identificador_e_trimestre_pedidos(self) -> None:
        self.assert_says(conf.conferir(certo(), identificador="11111111", hoje=HOJE).errors, "não é o da instituição")
        self.assert_says(conf.conferir(certo(), trimestre="2027-06", hoje=HOJE).errors, "não é a do trimestre pedido")

    def test_lider(self) -> None:
        vazio = certo()
        vazio["CONGLOME.TXT"] = arquivo("CONGLOME")
        self.assert_says(conf.conferir(vazio, lider="SIM", hoje=HOJE).errors, "o CONGLOME não tem registro")
        self.assert_says(conf.conferir(certo(), lider="NÃO", hoje=HOJE).errors, "o CONGLOME tem registro")
        self.assertEqual([], conf.conferir(vazio, lider="NÃO", hoje=HOJE).errors)
        self.assertEqual([], conf.conferir(vazio, hoje=HOJE).errors)
        self.assertEqual([], conf.conferir(certo(), hoje=HOJE).errors)

    def test_cnpj_alfanumerico_e_aceito(self) -> None:
        d = {n: c.replace(b(ID), b"12ABC345") for n, c in certo().items()}
        report = conf.conferir(d, identificador="12ABC345", hoje=HOJE)
        self.assertEqual([], report.errors)

    # ------------------------------------------------------------ avisos
    def test_transopa_e_usuremot_vazios_so_avisam(self) -> None:
        for nome, fragmento in (("TRANSOPA", "TRANSOPA.TXT: não tem registro"), ("USUREMOT", "USUREMOT.TXT: não tem registro")):
            with self.subTest(nome):
                d = certo()
                d[nome + ".TXT"] = arquivo(nome)
                self.assertIn(b"00000000", d[nome + ".TXT"])
                report = conf.conferir(d, hoje=HOJE)
                self.assertEqual([], report.errors)
                self.assertEqual(1, len(report.warnings))
                self.assert_says(report.warnings, fragmento)

    def test_data_diferente_de_hoje_so_avisa(self) -> None:
        report = conf.conferir(certo(), hoje=date(2027, 4, 16))
        self.assertEqual([], report.errors)
        self.assertEqual(1, len(report.warnings))
        self.assert_says(report.warnings, "não é a de hoje")
        d = certo()
        d["USUREMOT.TXT"] = d["USUREMOT.TXT"].replace(b(DATA), b"20270416")
        report = conf.conferir(d, hoje=date(2027, 4, 17))
        self.assert_says(report.errors, "a data de geração muda entre os arquivos")
        self.assertEqual([], report.warnings)

    # ------------------------------------------------------------ privacidade
    def test_conteudo_do_contatos_nunca_aparece(self) -> None:
        self.assertTrue(valores_do_contatos(certo()["CONTATOS.TXT"]))
        casos = [(n, a, d, p) for n, a, d, p, _ in QUEBRAS_DO_CONTATOS]
        casos.append(("sem diretor e técnicos", "CONTATOS.TXT", b"20271T", b"20271D"))
        for nome, arq, de, para in casos:
            with self.subTest(nome):
                d = certo()
                self.assertIn(de, d[arq])
                d[arq] = d[arq].replace(de, para)
                proibidos = valores_do_contatos(d["CONTATOS.TXT"])
                self.assertTrue(proibidos)
                self.assertNotIn("", proibidos)
                report = conf.conferir(d, hoje=HOJE)
                self.assertTrue(report.errors)
                for texto in report.errors + report.warnings:
                    for valor in proibidos:
                        self.assertNotIn(valor, texto)
        # toda linha conta, de qualquer largura
        curta = contato("T", "Pessoa Exemplo Cinco", "Analista Exemplo Cinco", "(00) 0000-0005", "cinco@exemplo.test")[:-7]
        larga = contato("T", "Pessoa Exemplo Seis", "Analista Exemplo Seis", "(00) 0000-0006", "seis@exemplo.test") + "XX"
        valores = valores_do_contatos(arquivo("CONTATOS", curta, larga))
        for valor in ("Pessoa Exemplo Cinco", "Analista Exemplo Cinco", "(00) 0000-0005", "Pessoa Exemplo Seis",
                      "(00) 0000-0006", "seis@exemplo.test"):
            self.assertIn(valor, valores)
        # o cargo errado do diretor é proibido, o texto do manual não
        d = certo()
        d["CONTATOS.TXT"] = d["CONTATOS.TXT"].replace(b("Diretor de SPB".ljust(50)), b("Gerente Exemplo Um".ljust(50)))
        self.assertIn("Gerente Exemplo Um", valores_do_contatos(d["CONTATOS.TXT"]))
        self.assertNotIn("Diretor de SPB", valores_do_contatos(certo()["CONTATOS.TXT"]))

    # ------------------------------------------------------------ biblioteca padrão
    def test_so_biblioteca_padrao(self) -> None:
        permitidos = {"__future__", "argparse", "ast", "collections", "contextlib", "datetime", "io", "pathlib", "re",
                      "lzma", "sys", "tempfile", "unittest", "warnings", "zipfile", "zlib", "bcb6209_conferencia"}
        for nome in ("bcb6209_conferencia.py", "test_bcb6209_conferencia.py"):
            with self.subTest(nome):
                arvore = ast.parse((TOOLS / nome).read_text(encoding="utf-8"))
                modulos = set()
                for no in ast.walk(arvore):
                    if isinstance(no, ast.Import):
                        modulos.update(a.name.split(".")[0] for a in no.names)
                    elif isinstance(no, ast.ImportFrom) and no.level == 0:
                        modulos.add((no.module or "").split(".")[0])
                self.assertEqual(set(), modulos - permitidos)


def monta_zip(arquivos: dict[str, bytes], metodo: int = zipfile.ZIP_DEFLATED) -> bytes:
    buffer = io.BytesIO()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        with zipfile.ZipFile(buffer, "w", metodo) as zf:
            for nome, conteudo in arquivos.items():
                zf.writestr(nome, conteudo)
    return buffer.getvalue()


class LinhaDeComandoTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.pasta = Path(tmp.name)

    # ------------------------------------------------------------ apoio
    def grava(self, conteudo: bytes, nome: str = "BACEN.ZIP") -> Path:
        caminho = self.pasta / nome
        caminho.write_bytes(conteudo)
        return caminho

    def grava_zip(self, arquivos: dict[str, bytes] | None = None, metodo: int = zipfile.ZIP_DEFLATED) -> Path:
        return self.grava(monta_zip(certo() if arquivos is None else arquivos, metodo))

    def grava_esperado(self, arquivos: dict[str, bytes] | None = None, nome: str = "esperado") -> Path:
        pasta = self.pasta / nome
        pasta.mkdir(exist_ok=True)
        for arq, conteudo in (certo() if arquivos is None else arquivos).items():
            (pasta / arq).write_bytes(conteudo)
        return pasta

    def roda(self, *args: object, hoje: date = HOJE) -> tuple[int, str, str]:
        saida, erro = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(saida), contextlib.redirect_stderr(erro), \
                mock.patch.object(conf, "today", return_value=hoje):
            code = conf.main([str(a) for a in args])
        return code, saida.getvalue(), erro.getvalue()

    def assert_exit_2(self, *args: object) -> str:
        code, out, err = self.roda(*args)
        self.assertEqual(2, code)
        self.assertEqual("", out)
        self.assertTrue(err.startswith("não consegui ler"), err)
        self.assertFalse(re.search(r"[\x00-\x09\x0b-\x1f\x7f-\x9f]", err), repr(err))
        return err

    def assert_exit_1(self, fragmento: str, *args: object) -> str:
        code, out, err = self.roda(*args)
        self.assertEqual(1, code, out + err)
        self.assertIn(fragmento, out)
        return out

    # ------------------------------------------------------------ saída 0
    def test_zip_certo_sai_com_zero(self) -> None:
        code, out, err = self.roda(self.grava_zip(), "--trimestre", "2027-03", "--identificador", ID, "--lider", "SIM")
        self.assertEqual(0, code)
        self.assertEqual("", err)
        self.assertEqual("0 erro(s), 0 aviso(s).", out.splitlines()[-1])

    def test_so_aviso_sai_com_zero(self) -> None:
        d = certo()
        d["TRANSOPA.TXT"] = arquivo("TRANSOPA")
        code, out, _ = self.roda(self.grava_zip(d))
        self.assertEqual(0, code)
        self.assertTrue(any(l.startswith("AVISO: ") for l in out.splitlines()))
        self.assertEqual("0 erro(s), 1 aviso(s).", out.splitlines()[-1])

    def test_aviso_de_data_sai_com_zero(self) -> None:
        code, out, _ = self.roda(self.grava_zip(), hoje=date(2027, 4, 16))
        self.assertEqual(0, code)
        self.assertIn("AVISO: ", out)
        self.assertIn("não é a de hoje", out)

    def test_lider_nao_sem_acento(self) -> None:
        d = certo()
        d["CONGLOME.TXT"] = arquivo("CONGLOME")
        code, out, _ = self.roda(self.grava_zip(d), "--lider", "NAO")
        self.assertEqual(0, code, out)

    # ------------------------------------------------------------ cada opção chega ao conferidor
    def test_opcoes_mudam_o_resultado(self) -> None:
        zip_certo = self.grava_zip()
        vazio = certo()
        vazio["CONGLOME.TXT"] = arquivo("CONGLOME")
        zip_vazio = self.grava(monta_zip(vazio), "VAZIO.ZIP")
        self.assert_exit_1("não é a do trimestre pedido", zip_certo, "--trimestre", "2027-06")
        self.assert_exit_1("não é o da instituição", zip_certo, "--identificador", "11111111")
        self.assert_exit_1("o CONGLOME não tem registro", zip_vazio, "--lider", "SIM")
        self.assert_exit_1("o CONGLOME tem registro", zip_certo, "--lider", "NAO")
        self.assert_exit_1("o CONGLOME tem registro", zip_certo, "--lider", "NÃO")

    # ------------------------------------------------------------ saída 1
    def test_zip_com_erro_sai_com_um(self) -> None:
        d = certo()
        d["OPEINTRA.TXT"] = d["OPEINTRA.TXT"].replace(b"2027109", b"2027111")
        out = self.assert_exit_1("ERRO: OPEINTRA.TXT registro 1", self.grava_zip(d))
        self.assertTrue(out.splitlines()[0].startswith("ERRO: "))
        self.assertEqual("1 erro(s), 0 aviso(s).", out.splitlines()[-1])

    def test_zip_com_pasta_sai_com_um(self) -> None:
        pasta = {"BACEN/": b""}
        pasta.update({"BACEN/" + n: c for n, c in certo().items()})
        out = self.assert_exit_1("CONGLOME.TXT: não está na raiz do zip", self.grava_zip(pasta))
        self.assertIn("que não é um dos oito arquivos na raiz", out)

    def test_arquivo_a_mais_sai_com_um(self) -> None:
        d = certo()
        d["__MACOSX/._CONGLOME.TXT"] = b"x"
        self.assert_exit_1("'__MACOSX/._CONGLOME.TXT', que não é um dos oito", self.grava_zip(d))

    # ------------------------------------------------------------ saída 2
    def test_caminho_que_nao_existe(self) -> None:
        self.assert_exit_2(self.pasta / "nao-existe.zip")

    def test_caminho_que_e_pasta(self) -> None:
        self.assert_exit_2(self.pasta)

    def test_bytes_que_nao_sao_zip(self) -> None:
        self.assert_exit_2(self.grava(b"isto nao e um zip" * 20))

    def test_zip_cortado_ao_meio(self) -> None:
        dados = monta_zip(certo())
        self.assert_exit_2(self.grava(dados[:len(dados) // 2]))

    def test_erro_de_crc(self) -> None:
        dados = bytearray(monta_zip(certo(), zipfile.ZIP_STORED))
        i = dados.index(b"Participante")
        dados[i] ^= 0x01
        err = self.assert_exit_2(self.grava(bytes(dados)))
        # o CRC é conferido pela própria leitura da entrada (zf.read), sem um testzip antes
        self.assertIn("Bad CRC-32", err)

    def test_fluxo_deflate_corrompido(self) -> None:
        dados = bytearray(monta_zip(certo(), zipfile.ZIP_DEFLATED))
        tamanho_nome = int.from_bytes(dados[26:28], "little")
        tamanho_extra = int.from_bytes(dados[28:30], "little")
        inicio = 30 + tamanho_nome + tamanho_extra
        dados[inicio:inicio + 4] = b"\xff" * 4
        self.assert_exit_2(self.grava(bytes(dados)))

    def test_lzma_corrompido(self) -> None:
        dados = bytearray(monta_zip(certo(), zipfile.ZIP_LZMA))
        inicio = 30 + int.from_bytes(dados[26:28], "little") + int.from_bytes(dados[28:30], "little")
        casos = {"propriedades": (inicio + 4, inicio + 9), "dados": (inicio + 9, inicio + 25)}
        for nome, (de, ate) in casos.items():
            with self.subTest(nome):
                ruim = bytearray(dados)
                ruim[de:ate] = b"\xff" * (ate - de)
                self.assert_exit_2(self.grava(bytes(ruim)))

    def test_arquivo_que_acaba_no_meio_da_entrada_sai_com_2(self) -> None:
        # O zipfile levanta EOFError quando o arquivo acaba antes do fim da entrada. O Python 3.12 recusa por
        # antecipação (BadZipFile, entradas sobrepostas) todo zip que se possa montar assim, então a leitura
        # é trocada por um EOFError com o texto real do zipfile.
        zip_certo = self.grava_zip()
        aviso = "Compressed file ended before the end-of-stream marker was reached"
        with mock.patch.object(conf.zipfile.ZipFile, "read", side_effect=EOFError(aviso)):
            err = self.assert_exit_2(zip_certo)
        self.assertIn("EOFError: " + aviso, err)

    def test_caminho_com_controle_sai_escapado(self) -> None:
        err = self.assert_exit_2(self.pasta / "a\x07b\x1b[31m\nc.zip")
        self.assertIn("a\\x07b\\x1b[31m\\nc.zip", err)

    def test_texto_de_excecao_com_controle_sai_escapado(self) -> None:
        zip_certo = self.grava_zip()
        with mock.patch.object(conf.zipfile, "ZipFile", side_effect=ValueError("ruim\x07\x1b[31m\nfim")):
            err = self.assert_exit_2(zip_certo)
        self.assertIn("ValueError: ruim\\x07\\x1b[31m\\nfim", err)

    def test_nome_repetido(self) -> None:
        buffer = io.BytesIO()
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:
                for nome, conteudo in certo().items():
                    zf.writestr(nome, conteudo)
                zf.writestr("CONGLOME.TXT", certo()["CONGLOME.TXT"])
        err = self.assert_exit_2(self.grava(buffer.getvalue()))
        self.assertIn("CONGLOME.TXT", err)

    def test_deflate64(self) -> None:
        dados = bytearray(monta_zip(certo(), zipfile.ZIP_STORED))
        local, central = dados.index(b"PK\x03\x04"), dados.index(b"PK\x01\x02")
        dados[local + 8:local + 10] = b"\x09\x00"
        dados[central + 10:central + 12] = b"\x09\x00"
        self.assert_exit_2(self.grava(bytes(dados)))

    def test_nome_com_marca_utf8_e_bytes_invalidos(self) -> None:
        dados = bytearray(monta_zip({"ab.TXT": b"x"}, zipfile.ZIP_STORED))
        dados = bytearray(bytes(dados).replace(b"ab.TXT", b"\xff\xfe.TXT"))
        local, central = dados.index(b"PK\x03\x04"), dados.index(b"PK\x01\x02")
        dados[local + 7] |= 0x08
        dados[central + 9] |= 0x08
        self.assertEqual(0x800, int.from_bytes(dados[local + 6:local + 8], "little") & 0x800)
        self.assert_exit_2(self.grava(bytes(dados)))

    def test_esperado_inexistente(self) -> None:
        faltando = self.pasta / "nao-existe"
        err = self.assert_exit_2(self.grava_zip(), "--esperado", faltando)
        self.assertTrue(err.startswith(f"não consegui ler --esperado {faltando}: "), err)

    def test_esperado_inexistente_com_controle_no_caminho(self) -> None:
        err = self.assert_exit_2(self.grava_zip(), "--esperado", self.pasta / "x\x07y")
        self.assertIn("--esperado ", err)
        self.assertIn("x\\x07y", err)

    def test_esperado_sem_um_dos_oito(self) -> None:
        pasta = self.grava_esperado()
        (pasta / "TRANSOPA.TXT").unlink()
        err = self.assert_exit_2(self.grava_zip(), "--esperado", pasta)
        self.assertIn("TRANSOPA.TXT", err)

    def test_argumento_recusado(self) -> None:
        zip_certo = self.grava_zip()
        for args in (("--trimestre", "1T2027"), ("--trimestre", "2027-02"), ("--identificador", "1234"),
                     ("--lider", "TALVEZ")):
            with self.subTest(args), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as ctx:
                    conf.main([str(zip_certo), *args])
                self.assertEqual(2, ctx.exception.code)

    # ------------------------------------------------------------ --esperado
    def test_esperado_igual_sai_com_zero(self) -> None:
        code, out, _ = self.roda(self.grava_zip(), "--esperado", self.grava_esperado())
        self.assertEqual(0, code, out)

    def test_esperado_com_registro_diferente(self) -> None:
        esperado = certo()
        esperado["TRANSOPA.TXT"] = esperado["TRANSOPA.TXT"].replace(b(TRANSOPA_3), b(TRANSOPA_3[:-1] + "9"))
        out = self.assert_exit_1("TRANSOPA.TXT: difere do esperado: 1 faltam e 1 sobram",
                                 self.grava_zip(), "--esperado", self.grava_esperado(esperado))
        # nenhum texto de registro, só os números das linhas (a linha 1 é o cabeçalho)
        self.assertNotIn(TRANSOPA_3, out)
        self.assertNotIn(TRANSOPA_3[:-1] + "9", out)
        self.assertIn("faltam, nas linhas do esperado: 4", out)
        self.assertIn("sobram, nas linhas do zip: 4", out)

    def test_esperado_so_a_data_do_cabecalho_muda(self) -> None:
        esperado = {n: c.replace(b(DATA), b"20270101", 1) for n, c in certo().items()}
        code, out, _ = self.roda(self.grava_zip(), "--esperado", self.grava_esperado(esperado))
        self.assertEqual(0, code, out)

    def test_esperado_com_identificador_diferente_no_cabecalho(self) -> None:
        esperado = certo()
        esperado["USUREMOT.TXT"] = esperado["USUREMOT.TXT"].replace(b(DATA + ID), b(DATA) + b"87654321")
        out = self.assert_exit_1("USUREMOT.TXT: o cabeçalho difere do esperado",
                                 self.grava_zip(), "--esperado", self.grava_esperado(esperado))
        self.assertNotIn("87654321", out)
        self.assertNotIn(ID, out)

    def test_esperado_com_contatos_no_lugar_do_transopa(self) -> None:
        d = certo()
        d["TRANSOPA.TXT"] = d["CONTATOS.TXT"]
        proibidos = valores_do_contatos(d["CONTATOS.TXT"])
        code, out, err = self.roda(self.grava_zip(d), "--esperado", self.grava_esperado())
        self.assertEqual(1, code)
        self.assertIn("TRANSOPA.TXT: difere do esperado: 3 faltam e 4 sobram", out)
        self.assertNotIn(TRANSOPA_1, out)
        self.assertTrue(proibidos)
        for valor in proibidos:
            self.assertNotIn(valor, out + err)

    def test_esperado_com_linha_do_contatos_diferente(self) -> None:
        esperado = certo()
        esperado["CONTATOS.TXT"] = esperado["CONTATOS.TXT"].replace(b"tres@exemplo.test", b"seis@exemplo.test")
        code, out, err = self.roda(self.grava_zip(), "--esperado", self.grava_esperado(esperado))
        self.assertEqual(1, code)
        self.assertIn("CONTATOS.TXT: difere do esperado: 1 faltam e 1 sobram", out)
        for valor in valores_do_contatos(certo()["CONTATOS.TXT"]) | valores_do_contatos(esperado["CONTATOS.TXT"]):
            self.assertNotIn(valor, out + err)

    def test_contatos_sob_o_cabecalho_do_transopa_nao_vaza_no_zip(self) -> None:
        d = certo()
        linhas = b"\r\n".join(d["CONTATOS.TXT"].split(b"\r\n")[1:])
        d["TRANSOPA.TXT"] = d["TRANSOPA.TXT"].split(b"\r\n")[0] + b"\r\n" + linhas
        proibidos = valores_do_contatos(certo()["CONTATOS.TXT"])
        self.assertTrue(proibidos)
        code, out, err = self.roda(self.grava_zip(d), "--esperado", self.grava_esperado())
        self.assertEqual(1, code)
        self.assertIn("TRANSOPA.TXT: difere do esperado: 3 faltam e 4 sobram", out)
        for valor in proibidos:
            self.assertNotIn(valor, out + err)

    def test_contatos_sob_o_cabecalho_do_transopa_nao_vaza_no_esperado(self) -> None:
        esperado = certo()
        linhas = b"\r\n".join(esperado["CONTATOS.TXT"].split(b"\r\n")[1:])
        esperado["TRANSOPA.TXT"] = esperado["TRANSOPA.TXT"].split(b"\r\n")[0] + b"\r\n" + linhas
        proibidos = valores_do_contatos(certo()["CONTATOS.TXT"])
        self.assertTrue(proibidos)
        code, out, err = self.roda(self.grava_zip(), "--esperado", self.grava_esperado(esperado))
        self.assertEqual(1, code)
        self.assertIn("TRANSOPA.TXT: difere do esperado: 4 faltam e 3 sobram", out)
        for valor in proibidos:
            self.assertNotIn(valor, out + err)

    def test_registro_repetido_de_um_lado_so(self) -> None:
        esperado = certo()
        esperado["TRANSOPA.TXT"] += b"\r\n" + b(TRANSOPA_1)
        zip_certo = self.grava_zip()
        self.assertEqual([], conf.conferir(certo(), hoje=HOJE).errors)
        out = self.assert_exit_1("TRANSOPA.TXT: difere do esperado: 1 faltam e 0 sobram",
                                 zip_certo, "--esperado", self.grava_esperado(esperado))
        self.assertNotIn("0 faltam e 1 sobram", out)

    def test_registros_em_outra_ordem_sai_com_zero(self) -> None:
        esperado = certo()
        esperado["TRANSOPA.TXT"] = arquivo("TRANSOPA", TRANSOPA_3, TRANSOPA_1, TRANSOPA_2)
        code, out, _ = self.roda(self.grava_zip(), "--esperado", self.grava_esperado(esperado))
        self.assertEqual(0, code, out)
        self.assertNotIn("difere do esperado", out)

    def test_esperado_ignora_outros_arquivos_da_pasta(self) -> None:
        pasta = self.grava_esperado()
        (pasta / "BACEN.ZIP").write_bytes(b"qualquer")
        code, out, _ = self.roda(self.grava_zip(), "--esperado", pasta)
        self.assertEqual(0, code, out)

    # ------------------------------------------------------------ privacidade
    def test_contatos_nunca_aparece_na_saida(self) -> None:
        d = certo()
        d["CONTATOS.TXT"] = arquivo(
            "CONTATOS",
            contato("D", "Pessoa Exemplo Um", "Gerente Exemplo Um", "(00) 0000-0001", "um@exemplo.test"),
            contato("T", "Pessoa Exemplo Dois", "Analista Exemplo Um", "(00) 0000-0002", "Dois@exemplo.test"),
            contato("I", "Pessoa Exemplo Quatro", email="institucional@exemplo.test"),
            contato("T", " Pessoa Exemplo Tres", "Analista Exemplo Dois", "(00) 0000-0003", "tres@exemplo.test"),
            contato("D", "", "Analista Exemplo Oito", "(00) 0000-0008", "oito@exemplo.test"),
        )
        esperado = certo()
        esperado["CONTATOS.TXT"] = arquivo(
            "CONTATOS",
            contato("D", "Outra Pessoa Cinco", "Diretor de SPB", "(00) 0000-0005", "cinco@exemplo.test"),
            contato("T", "Outra Pessoa Seis", "Analista Exemplo Seis", "(00) 0000-0006", "seis@exemplo.test"),
            contato("T", "Outra Pessoa Sete", "Analista Exemplo Sete", "(00) 0000-0007", "sete@exemplo.test"),
            contato("I", email="outro@exemplo.test"),
        )
        proibidos = valores_do_contatos(d["CONTATOS.TXT"]) | valores_do_contatos(esperado["CONTATOS.TXT"])
        self.assertTrue(proibidos)
        self.assertNotIn("", proibidos)
        self.assertIn("Gerente Exemplo Um", proibidos)
        code, out, err = self.roda(self.grava_zip(d), "--esperado", self.grava_esperado(esperado))
        self.assertEqual(1, code)
        self.assertIn("CONTATOS.TXT", out)
        for regra in ("um diretor, dois técnicos e um e-mail institucional", "e-mail fora do formato ou com maiúscula",
                      "a linha I leva só o e-mail", "nome, cargo e telefone são obrigatórios", "Diretor de SPB",
                      "campo alinhado à direita"):
            self.assertIn(regra, out)
        for valor in proibidos:
            self.assertNotIn(valor, out + err)
        self.assertFalse(re.search(r"[\x00-\x09\x0b-\x1f\x7f-\x9f]", out + err))


if __name__ == "__main__":
    unittest.main(verbosity=1)
