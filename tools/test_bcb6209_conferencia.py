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
import re
import unittest
from datetime import date
from pathlib import Path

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
    menos o texto exato `Diretor de SPB`; sem espaços nas pontas e sem vazios."""
    valores = set()
    for linha in conteudo.decode("iso-8859-1").split("\r\n")[1:]:
        if len(linha) != 206:
            continue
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
        # o cargo errado do diretor é proibido, o texto do manual não
        d = certo()
        d["CONTATOS.TXT"] = d["CONTATOS.TXT"].replace(b("Diretor de SPB".ljust(50)), b("Gerente Exemplo Um".ljust(50)))
        self.assertIn("Gerente Exemplo Um", valores_do_contatos(d["CONTATOS.TXT"]))
        self.assertNotIn("Diretor de SPB", valores_do_contatos(certo()["CONTATOS.TXT"]))

    # ------------------------------------------------------------ biblioteca padrão
    def test_so_biblioteca_padrao(self) -> None:
        permitidos = {"__future__", "argparse", "ast", "collections", "contextlib", "datetime", "io", "pathlib", "re",
                      "sys", "tempfile", "unittest", "warnings", "zipfile", "zlib", "bcb6209_conferencia"}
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


if __name__ == "__main__":
    unittest.main(verbosity=1)
