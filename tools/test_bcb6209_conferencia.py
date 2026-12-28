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
import struct
import subprocess
import sys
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


def _dois(inicio: int, fim: int) -> list[str]:
    return ["%02d" % i for i in range(inicio, fim + 1)]


UFS_DO_MANUAL = ("AC AL AM AP BA CE DF ES GO MA MG MS MT PA PB PE PI PR RJ RN RO RR RS SC SE SP TO").split()
# Cada tabela do manual, escrita aqui à mão: (arquivo, campo) -> (códigos válidos, um código inválido).
TABELAS = {
    ("ESTATCRT", "função"): (["S", "E"], "X"),
    ("ESTATCRT", "bandeira"): (["00", "01", "02", "03", "04", "99"], "05"),
    ("ESTATATM", "função"): (_dois(1, 8), "09"),
    ("ESTATATM", "localização"): (["01", "02", "04"], "03"),
    ("ESTATATM", "compartilhamento"): (["01", "02", "03"], "04"),
    ("ESTATATM", "UF"): (UFS_DO_MANUAL, "XX"),
    ("TRANSOPA", "canal"): (_dois(1, 8) + ["99"], "00"),
    ("TRANSOPA", "produto"): (_dois(1, 10), "11"),
    ("TRANSOPA", "acesso"): (_dois(1, 4), "05"),
    ("OPEINTRA", "operação"): (_dois(1, 10), "11"),
    ("CONTATOS", "tipo"): (["D", "T", "I"], "X"),
}


def registro_com_codigo(arq: str, campo: str, codigo: str) -> str:
    """Um registro certo do arquivo, com o código no campo; os outros campos acompanham as regras entre campos."""
    if arq == "ESTATCRT":
        if campo == "função":
            funcao, bandeira = codigo, ("00" if codigo == "S" else "01")
        else:
            funcao, bandeira = ("S" if codigo == "00" else "E"), codigo
        return "20271" + funcao + bandeira + "0" * 39
    if arq == "ESTATATM":
        v = {"função": "01", "localização": "02", "compartilhamento": "01", "UF": "SP"}
        v[campo] = codigo
        return "20271" + v["função"] + v["localização"] + v["compartilhamento"] + v["UF"] + "000000003"
    if arq == "TRANSOPA":
        canal, produto, acesso = "01", "09", "04"
        if campo == "canal":
            canal, acesso = codigo, ("01" if codigo == "06" else "04")
        elif campo == "produto":
            produto = codigo
        else:
            acesso, canal = codigo, ("06" if codigo in ("01", "02", "03") else "01")
        return "20271" + canal + produto + acesso + "0" * 27
    if arq == "OPEINTRA":
        return "20271" + codigo + "0" * 27
    if codigo == "D":
        return contato("D", "Pessoa Exemplo Um", "Diretor de SPB", "(00) 0000-0001", "um@exemplo.test")
    if codigo == "T":
        return contato("T", "Pessoa Exemplo Dois", "Analista Exemplo Um", "(00) 0000-0002", "dois@exemplo.test")
    return contato(codigo, email="institucional@exemplo.test")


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
    ("nome do CONGLOME em branco", "CONGLOME.TXT", b("Participante Exemplo".ljust(50)), b" " * 50, "nome em branco"),
    ("nome do CONGLOME à direita", "CONGLOME.TXT", b("Participante Exemplo".ljust(50)), b(" " + "Participante Exemplo".ljust(49)),
     "nome alinhado à direita"),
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

    # ------------------------------------------------------------ regras de conjunto julgam pela posição
    def test_usuremot_com_dois_registros_conta_o_de_largura_errada(self) -> None:
        # a regra 28 conta linhas, como a regra da quantidade: duas linhas são dois registros
        d = certo()
        d["USUREMOT.TXT"] = arquivo("USUREMOT", USUREMOT_1, USUREMOT_1 + "0")
        erros = conf.conferir(d, hoje=HOJE).errors
        self.assert_says(erros, "USUREMOT.TXT registro 2: tem 60 posições")
        self.assert_says(erros, "USUREMOT.TXT: tem mais de um registro")

    def test_nome_em_branco_nao_passa_pelo_ramo_do_alinhamento(self) -> None:
        d = certo()
        d["CONGLOME.TXT"] = d["CONGLOME.TXT"].replace(b("Participante Exemplo".ljust(50)), b" " * 50)
        erros = conf.conferir(d, hoje=HOJE).errors
        self.assertEqual(1, len(erros), erros)
        self.assertIn("CONGLOME.TXT registro 2: nome em branco", erros[0])
        self.assertNotIn("alinhado", erros[0])

    def test_lider_com_largura_errada_nao_gera_erro_de_lider(self) -> None:
        d = certo()
        self.assertIn(b"L\xedder", d["CONGLOME.TXT"])
        d["CONGLOME.TXT"] = d["CONGLOME.TXT"].replace(b"L\xedder", "Líder".encode("utf-8"))
        report = conf.conferir(d, identificador=ID, hoje=HOJE)
        self.assert_says(report.errors, "CONGLOME.TXT registro 1: tem 64 posições, e não 63")
        self.assert_says(report.errors, "parece UTF-8")
        self.assertFalse(any("instituição líder" in e for e in report.errors), report.errors)
        self.assertEqual(2, len(report.errors), report.errors)
        self.assertEqual(1, len(report.warnings), report.warnings)
        self.assert_says(report.warnings, "CONGLOME.TXT: a regra da instituição líder não foi conferida por causa do erro de largura do registro 1")

    def test_lider_e_lido_pela_posicao_mesmo_com_largura_errada_no_segundo(self) -> None:
        d = certo()
        d["CONGLOME.TXT"] = d["CONGLOME.TXT"].replace(b"87654321", b"876543210")
        report = conf.conferir(d, hoje=HOJE)
        self.assert_says(report.errors, "CONGLOME.TXT registro 2: tem 64 posições")
        self.assertEqual(1, len(report.errors), report.errors)

    def test_lider_errada_no_primeiro_e_julgada_mesmo_com_largura_errada_no_segundo(self) -> None:
        d = certo()
        d["CONGLOME.TXT"] = d["CONGLOME.TXT"].replace(b(CONGLOME_1), b(CONGLOME_1[:-8] + "11111111")).replace(b"87654321", b"876543210")
        report = conf.conferir(d, hoje=HOJE)
        self.assert_says(report.errors, "CONGLOME.TXT registro 2: tem 64 posições")
        self.assert_says(report.errors, "CONGLOME.TXT registro 1: o primeiro registro não é o da instituição líder")
        self.assertEqual(2, len(report.errors), report.errors)

    def test_largura_errada_no_contatos_nao_gera_erro_do_quadro(self) -> None:
        for nome, de, para in (("linha larga", CONTATO_T2, CONTATO_T2 + "X"), ("linha curta", CONTATO_I, CONTATO_I[:-1])):
            with self.subTest(nome):
                d = certo()
                self.assertIn(b(de), d["CONTATOS.TXT"])
                d["CONTATOS.TXT"] = d["CONTATOS.TXT"].replace(b(de), b(para))
                erros = conf.conferir(d, hoje=HOJE).errors
                self.assert_says(erros, "CONTATOS.TXT registro")
                self.assertFalse(any("um diretor, dois técnicos" in e for e in erros), erros)
                self.assertEqual(1, len(erros), erros)

    def test_regra_de_conjunto_pulada_por_largura_avisa(self) -> None:
        d = certo()
        d["CONTATOS.TXT"] = d["CONTATOS.TXT"].replace(b(CONTATO_I), b(CONTATO_I[:-1]))
        report = conf.conferir(d, hoje=HOJE)
        self.assertEqual(1, len(report.warnings), report.warnings)
        self.assert_says(report.warnings, "CONTATOS.TXT: as regras do conjunto não foram conferidas por causa dos erros de largura")

    # ------------------------------------------------------------ as tabelas de código do manual
    def test_as_tabelas_do_conferidor_sao_as_do_manual_nos_dois_sentidos(self) -> None:
        # a lista à mão é a fonte (o manual); o conferidor não pode aceitar um código a mais nem a menos
        do_conferidor = {(arq, campo): tabela for arq, campos in conf.FIELDS.items()
                         for campo, _, _, tabela in campos if tabela is not None}
        self.assertEqual(set(TABELAS), set(do_conferidor))
        for chave, (validos, _) in TABELAS.items():
            with self.subTest(chave):
                self.assertEqual(set(validos), set(do_conferidor[chave]))

    def test_cada_codigo_valido_de_cada_tabela_passa_e_um_invalido_nao(self) -> None:
        for (arq, campo), (validos, invalido) in TABELAS.items():
            for codigo in validos:
                with self.subTest(f"{arq} {campo} {codigo}"):
                    d = certo()
                    d[arq + ".TXT"] = arquivo(arq, registro_com_codigo(arq, campo, codigo))
                    erros = conf.conferir(d, hoje=HOJE).errors
                    self.assertFalse(any("fora da tabela" in e for e in erros), erros)
                    if arq != "CONTATOS":
                        self.assertEqual([], erros)
            with self.subTest(f"{arq} {campo} inválido {invalido}"):
                d = certo()
                d[arq + ".TXT"] = arquivo(arq, registro_com_codigo(arq, campo, invalido))
                self.assert_says(conf.conferir(d, hoje=HOJE).errors, f"{arq}.TXT registro 1: o campo {campo} tem código fora da tabela")

    # ------------------------------------------------------------ regra 19: o trimestre de cada registro
    def test_trimestre_de_cada_registro_em_cada_data_base(self) -> None:
        envio = {"202703": "20270415", "202706": "20270715", "202709": "20271015", "202712": "20280115"}
        for base, trimestre in (("202703", "1"), ("202706", "2"), ("202709", "3"), ("202712", "4")):
            with self.subTest(base):
                d = {n: c.replace(b"20271", b("2027" + trimestre)) for n, c in certo().items()}
                d["DATABASE.TXT"] = d["DATABASE.TXT"].replace(b"202703", b(base))
                d = {n: c.replace(b(DATA), b(envio[base])) for n, c in d.items()}
                self.assertEqual([], conf.conferir(d, trimestre=f"2027-{base[4:]}", hoje=HOJE).errors)
                for outro in "1234":
                    if outro == trimestre:
                        continue
                    errado = dict(d)
                    registro = b("2027" + trimestre + "09")
                    self.assertIn(registro, errado["OPEINTRA.TXT"])
                    errado["OPEINTRA.TXT"] = errado["OPEINTRA.TXT"].replace(registro, b("2027" + outro + "09"))
                    erros = conf.conferir(errado, hoje=HOJE).errors
                    self.assertEqual(1, len(erros), (base, outro, erros))
                    self.assert_says(erros, "OPEINTRA.TXT registro 1: o ano e o trimestre não são os do DATABASE")

    # ------------------------------------------------------------ regra 11: a quantidade são oito dígitos ASCII
    def test_quantidade_do_cabecalho_sao_oito_digitos_ascii(self) -> None:
        for nome, quantidade in (("espaço", "0000003 "), ("² não ASCII", "0000000\xb2"),
                                 ("sinal", "+0000003"), ("vazia", " " * 8)):
            with self.subTest(nome):
                d = certo()
                d["TRANSOPA.TXT"] = arquivo("TRANSOPA", TRANSOPA_1, TRANSOPA_2, TRANSOPA_3, quantidade=quantidade)
                erros = conf.conferir(d, hoje=HOJE).errors
                self.assertTrue(erros)
                self.assert_says(erros, "TRANSOPA.TXT:")
                self.assertFalse(any("o cabeçalho conta" in e and "quantidade" not in e for e in erros), erros)
                self.assert_says(erros, "quantidade que não são oito dígitos")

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
        for nome, fragmento in (("TRANSOPA", "TRANSOPA.TXT: não tem registro"), ("USUREMOT", "USUREMOT.TXT: só o cabeçalho")):
            with self.subTest(nome):
                d = certo()
                d[nome + ".TXT"] = arquivo(nome)
                self.assertIn(b"00000000", d[nome + ".TXT"])
                report = conf.conferir(d, hoje=HOJE)
                self.assertEqual([], report.errors)
                self.assertEqual(1, len(report.warnings))
                self.assert_says(report.warnings, fragmento)

    def test_usuremot_so_com_cabecalho_cita_a_nota_1_e_nao_pede_confirmacao(self) -> None:
        d = certo()
        d["TRANSOPA.TXT"] = arquivo("TRANSOPA", TRANSOPA_2)  # só o canal 99: sem 01, 03 ou 08
        d["USUREMOT.TXT"] = arquivo("USUREMOT")
        report = conf.conferir(d, hoje=HOJE)
        self.assertEqual([], report.errors)
        self.assertEqual(1, len(report.warnings))
        self.assert_says(report.warnings, "M p.8, nota 1")
        self.assertFalse(any("confirme que não houve operação" in t for t in report.warnings))

    def test_transopa_nos_canais_01_ou_03_sem_usuremot_avisa_uma_vez(self) -> None:
        for canal in ("01", "03"):
            with self.subTest(canal):
                d = certo()
                d["TRANSOPA.TXT"] = arquivo("TRANSOPA", "20271" + canal + "0904" + "0" * 11 + "1" + "0" * 15)
                d["USUREMOT.TXT"] = arquivo("USUREMOT")
                report = conf.conferir(d, hoje=HOJE)
                self.assertEqual([], report.errors)
                self.assertEqual(1, len(report.warnings), report.warnings)
                self.assert_says(report.warnings, "o TRANSOPA tem quantidade no canal 01 ou 03")

    def test_transopa_no_canal_08_sem_usuremot_nao_da_o_aviso_forte(self) -> None:
        # Leitura nossa: o 08 (API) é o canal do sistema de um parceiro, não o canal remoto da instituição para o USUREMOT; o usuário do BaaS fica sem posição no USUREMOT.
        d = certo()
        d["TRANSOPA.TXT"] = arquivo("TRANSOPA", "20271080904" + "0" * 11 + "1" + "0" * 15)
        d["USUREMOT.TXT"] = arquivo("USUREMOT")
        report = conf.conferir(d, hoje=HOJE)
        self.assertEqual([], report.errors)
        self.assertEqual(1, len(report.warnings), report.warnings)
        self.assertFalse(any("o TRANSOPA tem quantidade" in t for t in report.warnings), report.warnings)
        self.assert_says(report.warnings, "M p.8, nota 1")

    def test_canal_com_quantidade_zero_ou_outro_canal_nao_pede_usuremot(self) -> None:
        for registro in ("20271010904" + "0" * 27, "20271020904" + "0" * 11 + "1" + "0" * 15):
            with self.subTest(registro):
                d = certo()
                d["TRANSOPA.TXT"] = arquivo("TRANSOPA", registro)
                d["USUREMOT.TXT"] = arquivo("USUREMOT")
                report = conf.conferir(d, hoje=HOJE)
                self.assertEqual(1, len(report.warnings), report.warnings)
                self.assertFalse(any("o TRANSOPA tem quantidade" in t for t in report.warnings))

    def test_canal_06_sem_registro_no_estatatm_avisa(self) -> None:
        d = certo()
        d["ESTATATM.TXT"] = arquivo("ESTATATM")
        d["TRANSOPA.TXT"] = arquivo("TRANSOPA", TRANSOPA_1, TRANSOPA_2, TRANSOPA_3[:-27] + "0" * 11 + "1" + "0" * 15)
        report = conf.conferir(d, hoje=HOJE)
        self.assertEqual([], report.errors)
        self.assertEqual(1, len(report.warnings), report.warnings)
        self.assert_says(report.warnings, "ESTATATM.TXT: não tem registro, e o TRANSOPA tem o canal 06")

    def test_canal_06_com_quantidade_zero_nao_pede_estatatm(self) -> None:
        # Como a regra do USUREMOT: o registro do TRANSOPA com quantidade 0 não conta.
        d = certo()
        d["ESTATATM.TXT"] = arquivo("ESTATATM")
        self.assertIn(b(TRANSOPA_3), d["TRANSOPA.TXT"])
        report = conf.conferir(d, hoje=HOJE)
        self.assertEqual([], report.errors)
        self.assertEqual([], report.warnings)

    def test_estatatm_vazio_sem_canal_06_nao_avisa(self) -> None:
        d = certo()
        d["ESTATATM.TXT"] = arquivo("ESTATATM")
        d["TRANSOPA.TXT"] = arquivo("TRANSOPA", TRANSOPA_1, TRANSOPA_2)
        report = conf.conferir(d, hoje=HOJE)
        self.assertEqual([], report.errors)
        self.assertEqual([], report.warnings)

    def test_data_diferente_de_hoje_so_avisa(self) -> None:
        report = conf.conferir(certo(), hoje=date(2027, 4, 16))
        self.assertEqual([], report.errors)
        self.assertEqual(1, len(report.warnings))
        self.assert_says(report.warnings, "não é a de hoje")
        self.assert_says(report.warnings, "a data de geração do cabeçalho deve ser a data do envio")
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
                      "lzma", "struct", "subprocess", "sys", "tempfile", "unittest", "warnings", "zipfile", "zlib", "bcb6209_conferencia"}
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


def com(data: str, base: str = "202703", ident: str = ID, prefixo: str | None = None) -> dict[str, bytes]:
    """O trimestre certo, regerado com a data de geração, a data-base e o identificador dados."""
    prefixo = prefixo or (base[:4] + str(int(base[4:]) // 3))
    d = certo()
    for nome, conteudo in list(d.items()):
        linhas = conteudo.decode("iso-8859-1").split("\r\n")
        cab = linhas[0]
        cab = cab[:8] + data + ident + cab[24:]
        if nome == "DATABASE.TXT":
            cab = cab[:24] + base
        regs = [prefixo + r[5:] for r in linhas[1:]]
        if nome == "CONGLOME.TXT" and ident != ID:
            regs = [r.replace(ID, ident) for r in regs]
        d[nome] = "\r\n".join([cab, *regs]).encode("iso-8859-1")
    return d


class DatasECanalTest(unittest.TestCase):
    def says(self, textos: list[str], fragmento: str) -> bool:
        return any(fragmento in t for t in textos)

    def test_canal_99_antes_de_01_04_2027_e_erro_e_manda_ao_05(self) -> None:
        d = com("20270331", base="202612")
        report = conf.conferir(d, hoje=date(2027, 3, 31))
        self.assertTrue(self.says(report.errors, "canal 99"), report.errors)
        self.assertTrue(self.says(report.errors, "use o 05"), report.errors)
        self.assertTrue(self.says(report.errors, "M p.16"), report.errors)

    def test_canal_99_ate_a_vespera_vale_para_toda_data_anterior(self) -> None:
        for data in ("20270101", "20270215"):
            with self.subTest(data):
                report = conf.conferir(com(data, base="202612"), hoje=date(2027, 3, 31))
                self.assertTrue(self.says(report.errors, "canal 99"), report.errors)

    def test_sem_canal_99_a_data_anterior_nao_da_erro_de_canal(self) -> None:
        d = com("20270331", base="202612")
        d["TRANSOPA.TXT"] = d["TRANSOPA.TXT"].replace(b"20264990704", b"20264010704")
        report = conf.conferir(d, hoje=date(2027, 3, 31))
        self.assertFalse(self.says(report.errors, "canal 99"), report.errors)

    def test_canal_99_a_partir_de_01_04_2027_passa_em_data_base_nova(self) -> None:
        report = conf.conferir(com("20270401", base="202703"), hoje=date(2027, 4, 1))
        self.assertEqual([], report.errors)
        self.assertEqual([], report.warnings)

    def test_canal_99_a_partir_de_01_04_2027_com_data_base_ate_2026_12_e_aviso(self) -> None:
        report = conf.conferir(com("20270401", base="202612"), hoje=date(2027, 4, 1))
        self.assertEqual([], report.errors)
        self.assertTrue(self.says(report.warnings, "canal 99"), report.warnings)
        self.assertTrue(self.says(report.warnings, "VCRD0029"), report.warnings)
        self.assertTrue(self.says(report.warnings, "pela data-base"), report.warnings)

    def test_data_de_geracao_que_nao_passa_do_fim_do_trimestre_e_erro(self) -> None:
        for data in ("20270331", "20270315"):
            with self.subTest(data):
                report = conf.conferir(com(data, base="202703"), hoje=date(2027, 4, 15))
                self.assertTrue(self.says(report.errors, "não passa do último dia do trimestre"), report.errors)
                self.assertTrue(self.says(report.errors, "VCRD5001"), report.errors)
                self.assertTrue(self.says(report.errors, "da data-base; o VCRD5001 (M p.27) cobre só"), report.errors)
                self.assertFalse(self.says(report.errors, " ;"), report.errors)
                self.assertTrue(self.says(report.errors, "dia do envio; que ela venha depois"), report.errors)

    def test_data_de_geracao_no_dia_seguinte_ao_trimestre_passa(self) -> None:
        report = conf.conferir(com("20270401", base="202703"), hoje=date(2027, 4, 1))
        self.assertFalse(self.says(report.errors, "trimestre"), report.errors)

    def test_data_de_geracao_do_quarto_trimestre_usa_o_fim_do_ano(self) -> None:
        report = conf.conferir(com("20261231", base="202612", prefixo="20264"), hoje=date(2027, 1, 5))
        self.assertTrue(self.says(report.errors, "não passa do último dia do trimestre"), report.errors)

    def test_aviso_de_data_que_nao_e_a_de_hoje_continua(self) -> None:
        report = conf.conferir(com("20270415"), hoje=date(2027, 4, 16))
        self.assertTrue(self.says(report.warnings, "não é a de hoje"), report.warnings)

    def test_identificador_com_letra_e_conglomerado_com_registro_e_aviso(self) -> None:
        report = conf.conferir(com("20270415", ident="1234ABCD"), hoje=HOJE)
        self.assertEqual([], report.errors)
        self.assertTrue(self.says(report.warnings, "ISPB da líder"), report.warnings)
        self.assertTrue(self.says(report.warnings, "M p.25"), report.warnings)

    def test_identificador_so_de_digitos_nao_avisa(self) -> None:
        report = conf.conferir(com("20270415"), hoje=HOJE)
        self.assertEqual([], report.warnings)

    def test_identificador_com_letra_sem_registro_no_conglome_nao_avisa(self) -> None:
        d = com("20270415", ident="1234ABCD")
        d["CONGLOME.TXT"] = arquivo("CONGLOME", ident="1234ABCD")
        report = conf.conferir(d, hoje=HOJE)
        self.assertFalse(self.says(report.warnings, "ISPB da líder"), report.warnings)


    def test_canal_99_diz_o_registro_no_erro_e_no_aviso(self) -> None:
        erro = conf.conferir(com("20270331", base="202612"), hoje=date(2027, 3, 31))
        self.assertTrue(self.says(erro.errors, "TRANSOPA.TXT registro 2: tem canal 99"), erro.errors)
        aviso = conf.conferir(com("20270401", base="202612"), hoje=date(2027, 4, 1))
        self.assertTrue(self.says(aviso.warnings, "TRANSOPA.TXT registro 2: tem canal 99"), aviso.warnings)

    def test_erro_e_aviso_do_canal_99_nunca_saem_juntos_para_o_mesmo_registro(self) -> None:
        # Cada combinação diz o que sai no registro 2 (o do canal 99): exatamente um dos dois, ou nenhum.
        # Os registros 1 e 3 não têm canal 99 e não levam nem um nem outro.
        for data in ("20270101", "20270331", "20270401", "20270415"):
            for base in ("202603", "202612", "202703"):
                with self.subTest(data=data, base=base):
                    report = conf.conferir(com(data, base=base), hoje=date(2027, 4, 15))
                    marca = "TRANSOPA.TXT registro %d: tem canal 99"
                    erros = [n for n in (1, 2, 3) if self.says(report.errors, marca % n)]
                    avisos = [n for n in (1, 2, 3) if self.says(report.warnings, marca % n)]
                    esperado_erro = [2] if data < "20270401" else []
                    esperado_aviso = [2] if data >= "20270401" and base <= "202612" else []
                    self.assertEqual(esperado_erro, erros, (report.errors, report.warnings))
                    self.assertEqual(esperado_aviso, avisos, (report.errors, report.warnings))
                    self.assertFalse(set(erros) & set(avisos), (report.errors, report.warnings))

    def test_data_base_com_ano_zero_nao_derruba_o_conferidor(self) -> None:
        d = certo()
        d["DATABASE.TXT"] = d["DATABASE.TXT"].replace(b"202703", b"000003")
        report = conf.conferir(d, hoje=HOJE)
        self.assertTrue(self.says(report.errors, "último mês de um trimestre desde 201812"), report.errors)

    def test_data_base_999912_nao_derruba_o_conferidor_e_a_geracao_nao_passa_dela(self) -> None:
        d = certo()
        d["DATABASE.TXT"] = d["DATABASE.TXT"].replace(b"202703", b"999912")
        report = conf.conferir(d, hoje=HOJE)
        self.assertTrue(self.says(report.errors, "não passa do último dia do trimestre"), report.errors)

    def test_data_base_ano_zero_e_999912_saem_com_1_sem_traceback(self) -> None:
        for base in (b"000003", b"999912"):
            with self.subTest(base):
                d = certo()
                d["DATABASE.TXT"] = d["DATABASE.TXT"].replace(b"202703", base)
                with tempfile.TemporaryDirectory() as tmp:
                    zip_ = Path(tmp) / "BACEN.ZIP"
                    zip_.write_bytes(monta_zip(d))
                    r = subprocess.run([sys.executable, str(TOOLS / "bcb6209_conferencia.py"), str(zip_)],
                                       capture_output=True, text=True, stdin=subprocess.DEVNULL)
                self.assertEqual(1, r.returncode, r.stdout + r.stderr)
                self.assertNotIn("Traceback", r.stderr)


class CrossRulesTest(unittest.TestCase):
    def says(self, textos: list[str], fragmento: str) -> bool:
        return any(fragmento in t for t in textos)

    def test_registro_de_largura_errada_nao_derruba_as_regras_entre_arquivos(self) -> None:
        # Pina o filtro `v is not None`: sem ele, o conferidor cai no registro que falhou na largura.
        d = certo()
        d["USUREMOT.TXT"] = arquivo("USUREMOT")
        d["ESTATATM.TXT"] = arquivo("ESTATATM")
        d["TRANSOPA.TXT"] = arquivo("TRANSOPA", TRANSOPA_1[:-1], TRANSOPA_3[:-27] + "0" * 11 + "1" + "0" * 15)
        report = conf.conferir(d, hoje=HOJE)
        self.assertTrue(self.says(report.errors, "TRANSOPA.TXT registro 1: tem 37 posições"), report.errors)
        self.assertTrue(self.says(report.warnings, "ESTATATM.TXT: não tem registro"), report.warnings)

    def atm(self, acesso: str) -> str:
        """Um registro do TRANSOPA no canal 06, com quantidade 1 e o acesso dado."""
        return "20271" + "06" + "01" + acesso + "0" * 11 + "1" + "0" * 15

    def relata(self, acesso: str, *estatatm: str) -> conf.Report:
        d = certo()
        d["ESTATATM.TXT"] = arquivo("ESTATATM", *estatatm)
        d["TRANSOPA.TXT"] = arquivo("TRANSOPA", self.atm(acesso))
        return conf.conferir(d, hoje=HOJE)

    def test_estatatm_de_largura_errada_nao_derruba_a_regra_do_acesso_aberto(self) -> None:
        report = self.relata("02", ESTATATM_1[:-1])
        self.assertTrue(self.says(report.warnings, "acesso ATM 02 ou 03"), report.warnings)
        # O registro não foi lido: o aviso não diz que o ESTATATM não tem terminal aberto.
        self.assertFalse(self.says(report.warnings, "não tem terminal de compartilhamento"), report.warnings)
        self.assertTrue(self.says(report.warnings, "não passou na largura"), report.warnings)
        self.assertTrue(self.says(report.warnings, "primeiro registro: 1"), report.warnings)

    def test_estatatm_vazio_com_acesso_aberto_no_canal_06_avisa_uma_vez(self) -> None:
        report = self.relata("02")
        self.assertEqual([], report.errors)
        self.assertEqual(1, len(report.warnings), report.warnings)
        self.assertTrue(self.says(report.warnings, "ESTATATM.TXT: não tem registro"), report.warnings)

    def test_aviso_do_estatatm_vazio_nomeia_o_transopa_e_guarda_a_excecao_do_outsourcing(self) -> None:
        report = self.relata("01")
        self.assertEqual(1, len(report.warnings), report.warnings)
        aviso = report.warnings[0]
        self.assertIn("o saque em rede de terceiros não entra no TRANSOPA", aviso)
        self.assertIn("FAQ 6.4.21", aviso)
        self.assertIn("outsourcing", aviso)
        self.assertIn("FAQ 6.3.4", aviso)
        self.assertIn("entra no ESTATATM", aviso)

    def test_aviso_do_estatatm_vazio_nomeia_o_primeiro_registro_do_canal_06(self) -> None:
        d = certo()
        d["USUREMOT.TXT"] = arquivo("USUREMOT")
        d["ESTATATM.TXT"] = arquivo("ESTATATM")
        # O registro 1 falhou na largura e o 2 é o primeiro lido no canal 06.
        d["TRANSOPA.TXT"] = arquivo("TRANSOPA", TRANSOPA_1[:-1], self.atm("01"))
        report = conf.conferir(d, hoje=HOJE)
        aviso = [t for t in report.warnings if "ESTATATM.TXT: não tem registro" in t]
        self.assertEqual(1, len(aviso), report.warnings)
        self.assertIn("TRANSOPA.TXT registro 2", aviso[0])

    def test_aviso_do_acesso_aberto_nomeia_o_registro_do_transopa(self) -> None:
        d = certo()
        d["ESTATATM.TXT"] = arquivo("ESTATATM", ESTATATM_1)
        d["TRANSOPA.TXT"] = arquivo("TRANSOPA", TRANSOPA_1, self.atm("03"))
        report = conf.conferir(d, hoje=HOJE)
        self.assertTrue(self.says(report.warnings, "primeiro registro: 2"), report.warnings)

    def test_sem_estatatm_no_zip_a_regra_do_acesso_aberto_nao_derruba_nem_avisa(self) -> None:
        # Pina o `"ESTATATM" in parsed`: sem ele, o conferidor cai quando o zip não tem o ESTATATM.
        d = certo()
        del d["ESTATATM.TXT"]
        d["TRANSOPA.TXT"] = arquivo("TRANSOPA", self.atm("02"))
        report = conf.conferir(d, hoje=HOJE)
        self.assertFalse(self.says(report.warnings, "acesso ATM 02 ou 03"), report.warnings)

    def test_acesso_aberto_sem_terminal_aberto_no_estatatm_avisa(self) -> None:
        # Caso de acesso 02 com caixa só restrito (compartilhamento 01).
        for acesso in ("02", "03"):
            with self.subTest(acesso):
                report = self.relata(acesso, ESTATATM_1)
                self.assertEqual([], report.errors)
                self.assertEqual(1, len(report.warnings), report.warnings)
                self.assertTrue(self.says(report.warnings, "TRANSOPA.TXT: tem transação no acesso ATM 02 ou 03"),
                                report.warnings)
                self.assertTrue(self.says(report.warnings, "M p.19, nota 5"), report.warnings)

    def test_acesso_aberto_com_terminal_aberto_no_estatatm_nao_avisa(self) -> None:
        for compartilhamento in ("02", "03"):
            with self.subTest(compartilhamento):
                aberto = ESTATATM_1[:9] + compartilhamento + ESTATATM_1[11:]
                report = self.relata("02", ESTATATM_1, aberto.replace("20271010", "20271020"))
                self.assertEqual([], report.errors)
                self.assertEqual([], report.warnings)

    def test_acesso_aberto_com_terminal_aberto_de_quantidade_zero_avisa(self) -> None:
        zero = ESTATATM_1[:9] + "02" + ESTATATM_1[11:-9] + "0" * 9
        report = self.relata("02", zero)
        self.assertTrue(self.says(report.warnings, "acesso ATM 02 ou 03"), report.warnings)

    def test_acesso_restrito_ou_nao_aplicavel_nao_pede_terminal_aberto(self) -> None:
        for acesso in ("01", "04"):
            with self.subTest(acesso):
                d = certo()
                d["TRANSOPA.TXT"] = arquivo("TRANSOPA", self.atm("01") if acesso == "01" else TRANSOPA_1)
                report = conf.conferir(d, hoje=HOJE)
                self.assertFalse(self.says(report.warnings, "acesso ATM 02 ou 03"), report.warnings)

    def test_acesso_aberto_com_quantidade_zero_nao_avisa(self) -> None:
        d = certo()
        d["TRANSOPA.TXT"] = arquivo("TRANSOPA", "20271060102" + "0" * 27)
        report = conf.conferir(d, hoje=HOJE)
        self.assertFalse(self.says(report.warnings, "acesso ATM 02 ou 03"), report.warnings)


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
        # Um zip real que faz o zipfile levantar EOFError (sem texto) no Python 3.9 e no 3.12: dois registros do
        # diretório central dividem o deslocamento 0 e o primeiro declara mais bytes do que o arquivo tem.
        # O 3.12 só avisa da sobreposição (UserWarning).
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_STORED) as zf:
            zf.writestr("CONGLOME.TXT", b"a" * 40)
            zf.writestr("USUREMOT.TXT", b"b" * 40)
        dados = bytearray(buffer.getvalue())
        central_1 = dados.index(b"PK\x01\x02")
        central_2 = dados.index(b"PK\x01\x02", central_1 + 4)
        dados[central_1 + 20:central_1 + 28] = struct.pack("<II", 4000, 4000)
        dados[central_2 + 42:central_2 + 46] = struct.pack("<I", 0)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            err = self.assert_exit_2(self.grava(bytes(dados)))
        self.assertIn("EOFError", err)

    def test_import_sem_o_modulo_lzma_nao_quebra(self) -> None:
        codigo = ("import sys; sys.modules['_lzma'] = None; sys.path.insert(0, sys.argv[1]); "
                  "import bcb6209_conferencia")
        proc = subprocess.run([sys.executable, "-c", codigo, str(TOOLS)], capture_output=True, text=True,
                              stdin=subprocess.DEVNULL)
        self.assertEqual(0, proc.returncode, proc.stderr)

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
        # Deflate64 é ERRO (FAQ do STA, item 2.4: Deflate convencional): sai com 1, e o conteúdo não é conferido.
        dados = bytearray(monta_zip(certo(), zipfile.ZIP_STORED))
        local, central = dados.index(b"PK\x03\x04"), dados.index(b"PK\x01\x02")
        dados[local + 8:local + 10] = b"\x09\x00"
        dados[central + 10:central + 12] = b"\x09\x00"
        out = self.assert_exit_1("ERRO: BACEN.ZIP: a entrada 'CONGLOME.TXT' está em Deflate64", self.grava(bytes(dados)))
        self.assertIn("não conferi o conteúdo", out)

    def test_metodo_que_nao_e_deflate_e_erro(self) -> None:
        # Só Deflate convencional serve (FAQ do STA, item 2.4): LZMA e BZIP2 são lidos e recusados.
        for nome, metodo in {"lzma": zipfile.ZIP_LZMA, "bzip2": zipfile.ZIP_BZIP2}.items():
            with self.subTest(nome):
                self.assert_exit_1("ERRO: BACEN.ZIP: a entrada 'CONGLOME.TXT' não está em Deflate convencional",
                                   self.grava_zip(metodo=metodo))

    def test_metodo_que_o_zipfile_nao_le_e_erro(self) -> None:
        # PPMd (98) o zipfile não lê: também é ERRO de contêiner, e o conteúdo não é conferido.
        dados = bytearray(monta_zip(certo(), zipfile.ZIP_STORED))
        local, central = dados.index(b"PK\x03\x04"), dados.index(b"PK\x01\x02")
        dados[local + 8:local + 10] = b"\x62\x00"
        dados[central + 10:central + 12] = b"\x62\x00"
        out = self.assert_exit_1("ERRO: BACEN.ZIP: a entrada 'CONGLOME.TXT' não está em Deflate convencional",
                                 self.grava(bytes(dados)))
        self.assertIn("não conferi o conteúdo", out)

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
        self.assertTrue(err.startswith(f"não consegui ler --esperado {pasta / 'TRANSOPA.TXT'}: "), err)
        self.assertIn("TRANSOPA.TXT não está na pasta", err)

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

    def test_listagem_de_linhas_para_em_vinte_e_nao_traz_texto(self) -> None:
        cabecalho = "OPEINTRA" + DATA + ID + "%08d" % 25
        recebido = "\r\n".join([cabecalho] + ["recebido%02d" % i for i in range(25)]).encode("iso-8859-1")
        esperado = "\r\n".join([cabecalho] + ["esperado%02d" % i for i in range(25)]).encode("iso-8859-1")
        report = conf.Report()
        conf.compare({"OPEINTRA.TXT": recebido}, {"OPEINTRA.TXT": esperado}, report)
        self.assertEqual(1, len(report.errors), report.errors)
        texto = report.errors[0]
        self.assertIn("25 faltam e 25 sobram", texto)
        for rotulo in ("faltam, nas linhas do esperado: ", "sobram, nas linhas do zip: "):
            linha = next(l for l in texto.split("\n") if rotulo in l)
            lista = linha.split(rotulo)[1]
            self.assertTrue(lista.endswith(", ..."), lista)
            self.assertEqual([str(n) for n in range(2, 22)], lista[:-len(", ...")].split(", "))
        self.assertNotIn("recebido", texto)
        self.assertNotIn("esperado0", texto)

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

    def test_esperado_com_linha_do_contatos_diferente_so_avisa(self) -> None:
        # Na retificação os contatos são os de hoje, não os do arquivo aceito (leitura nossa, M p.22): só o CONTATOS avisa.
        esperado = certo()
        esperado["CONTATOS.TXT"] = esperado["CONTATOS.TXT"].replace(b"tres@exemplo.test", b"seis@exemplo.test")
        code, out, err = self.roda(self.grava_zip(), "--esperado", self.grava_esperado(esperado))
        self.assertEqual(0, code, out)
        self.assertIn("AVISO: CONTATOS.TXT: difere do esperado: 1 faltam e 1 sobram", out)
        self.assertNotIn("ERRO", out)
        for valor in valores_do_contatos(certo()["CONTATOS.TXT"]) | valores_do_contatos(esperado["CONTATOS.TXT"]):
            self.assertNotIn(valor, out + err)

    def test_esperado_com_cabecalho_do_contatos_diferente_so_avisa(self) -> None:
        esperado = certo()
        esperado["CONTATOS.TXT"] = esperado["CONTATOS.TXT"].replace(b(DATA + ID), b(DATA) + b"87654321", 1)
        code, out, _ = self.roda(self.grava_zip(), "--esperado", self.grava_esperado(esperado))
        self.assertEqual(0, code, out)
        self.assertIn("AVISO: CONTATOS.TXT: o cabeçalho difere do esperado", out)
        self.assertNotIn("87654321", out)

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


class ContainerETextoTest(unittest.TestCase):
    """O zip como contêiner (FAQ do STA, item 2.4) e o texto dos contatos (M p.23)."""

    setUp = LinhaDeComandoTest.setUp
    grava = LinhaDeComandoTest.grava
    grava_zip = LinhaDeComandoTest.grava_zip
    roda = LinhaDeComandoTest.roda
    assert_exit_1 = LinhaDeComandoTest.assert_exit_1
    assert_says = ConferenciaTest.assert_says

    def avisos(self, out: str) -> list[str]:
        return [l for l in out.splitlines() if l.startswith("AVISO: ")]

    def test_entrada_sem_compressao_avisa(self) -> None:
        code, out, _ = self.roda(self.grava_zip(metodo=zipfile.ZIP_STORED))
        self.assertEqual(0, code, out)
        self.assertIn("AVISO: BACEN.ZIP: a entrada 'CONGLOME.TXT' não está comprimida", out)

    def test_zip_em_deflate_nao_avisa_de_compressao(self) -> None:
        code, out, _ = self.roda(self.grava_zip())
        self.assertEqual(0, code, out)
        self.assertEqual([], self.avisos(out))

    def test_nome_do_zip_diferente_de_bacen_zip_avisa(self) -> None:
        code, out, _ = self.roda(self.grava(monta_zip(certo()), "RASCUNHO_BACEN.ZIP"))
        self.assertEqual(0, code, out)
        self.assertIn("AVISO: o arquivo se chama 'RASCUNHO_BACEN.ZIP', e o nome é BACEN.ZIP (M p.25, item 1)", out)
        self.assertIn("renomeie o arquivo para BACEN.ZIP antes do envio", out)
        self.assertIn("só nome terminado em .zip (FAQ do STA, item 2.4)", out)

    def test_nome_do_zip_sem_diferenca_de_caixa_nao_avisa(self) -> None:
        for nome in ("BACEN.zip", "bacen.zip", "Bacen.Zip"):
            with self.subTest(nome):
                code, out, _ = self.roda(self.grava(monta_zip(certo()), nome))
                self.assertEqual(0, code, out)
                self.assertNotIn("o arquivo se chama", out)

    def test_nome_bacen_zip_nao_avisa(self) -> None:
        _, out, _ = self.roda(self.grava_zip())
        self.assertNotIn("o arquivo se chama", out)

    def test_contato_com_minuscula_no_inicio_avisa(self) -> None:
        d = certo()
        d["CONTATOS.TXT"] = d["CONTATOS.TXT"].replace(b("Pessoa Exemplo Dois"), b("pessoa Exemplo Dois")) \
            .replace(b("Analista Exemplo Um"), b("analista Exemplo Um"))
        report = conf.conferir(d, hoje=HOJE)
        self.assertEqual([], report.errors)
        self.assert_says(report.warnings, "CONTATOS.TXT registro 2: uma palavra do nome começa com minúscula")
        self.assert_says(report.warnings, "CONTATOS.TXT registro 2: uma palavra do cargo começa com minúscula")
        for texto in report.warnings:
            self.assertNotIn("pessoa", texto)
            self.assertNotIn("analista", texto)

    def test_particula_em_minuscula_no_contato_nao_avisa(self) -> None:
        d = certo()
        d["CONTATOS.TXT"] = arquivo(
            "CONTATOS",
            contato("D", "Maria da Silva e Souza dos Santos", "Diretor de SPB", "(00) 0000-0001", "um@exemplo.test"),
            contato("T", "Pessoa Exemplo Dois", "Analista de Redes das Filiais", "(00) 0000-0002", "dois@exemplo.test"),
            CONTATO_T2, CONTATO_I)
        report = conf.conferir(d, hoje=HOJE)
        self.assertEqual([], report.errors)
        self.assertEqual([], report.warnings)

    def test_artigos_e_preposicoes_em_minuscula_no_contato_nao_avisam(self) -> None:
        # Leitura nossa: a lista de partículas vai além de "de, da, do, das, dos e e".
        for particula in ("a", "o", "as", "os", "e", "em", "no", "na", "nos", "nas", "para", "por", "com",
                          "ao", "aos", "\xe0", "\xe0s", "de", "da", "do", "das", "dos"):
            with self.subTest(particula):
                d = certo()
                d["CONTATOS.TXT"] = arquivo(
                    "CONTATOS", CONTATO_D,
                    contato("T", "Pessoa %s Exemplo Dois" % particula, "Analista Exemplo Um", "(00) 0000-0002",
                            "dois@exemplo.test"),
                    CONTATO_T2, CONTATO_I)
                report = conf.conferir(d, hoje=HOJE)
                self.assertEqual([], report.errors)
                self.assertEqual([], report.warnings)

    def test_minuscula_com_acento_inicial_avisa(self) -> None:
        d = certo()
        d["CONTATOS.TXT"] = d["CONTATOS.TXT"].replace(b("Pessoa Exemplo Tres"), b("Pessoa \xe9xemplo Tres"))
        report = conf.conferir(d, hoje=HOJE)
        self.assert_says(report.warnings, "registro 3: uma palavra do nome começa com minúscula")


if __name__ == "__main__":
    unittest.main(verbosity=1)
