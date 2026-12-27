#!/usr/bin/env python3
# Copyright (c) 2026 Lerian Studio Ltd.
# Use of this source code is governed by the Elastic License 2.0
# that can be found in the LICENSE file.
"""O conferidor do BACEN.ZIP do 6209 rodado sobre todo gabarito do catálogo.

O conferidor (`tools/bcb6209_conferencia.py`) é uma ferramenta do pipeline do catálogo, para avaliar o
catálogo; o cliente não o roda. Este teste monta o BACEN.ZIP (Deflate, os oito TXT na raiz) de cada
gabarito e roda o mesmo `main` da linha de comando. Todo gabarito de cenário dá 0 erro, menos o
`c03-referencia-como-publicada`, que dá os 4 erros das lacunas abertas que ele prova. Cada geração de livro do
ledger dá, no máximo, erros dessas mesmas quatro formas; os de canal e acesso só num registro do TRANSOPA
com canal e acesso em branco, como a referência publicada os emite. O `canal-atm` e o `ted-devolucao`
preenchem o canal e o acesso: neles um código errado é defeito do gabarito.

Os gabaritos são:
  * `tools/homologation/cadoc6209-c/<cenario>/expected/cadoc-6209/`: o trimestre sai do `scenario.json`
    (`system.dataBase`); o identificador e a marca de líder saem da tabela do README, e o que a tabela não
    lista usa 12345678 e NÃO;
  * `tools/homologation/cadoc6209-ledger/<livro>/expected/<trimestre>/`: o trimestre sai do nome da
    pasta; identificador 12345678 e NÃO. Os livros sem `expected` (o `guardas-emprestimo` só prova
    recusas) não geram arquivos e ficam fora.

    python3 tools/test_bcb6209_gabaritos.py
"""

from __future__ import annotations

import contextlib
import io
import json
import re
import tempfile
import unittest
import zipfile
from pathlib import Path

import bcb6209_conferencia as conf

TOOLS = Path(__file__).resolve().parent
HOMOLOGATION = TOOLS / "homologation"
CENARIOS = HOMOLOGATION / "cadoc6209-c"
LIVROS = HOMOLOGATION / "cadoc6209-ledger"
README = HOMOLOGATION / "README.md"
OITO = ["CONGLOME", "USUREMOT", "ESTATCRT", "ESTATATM", "TRANSOPA", "OPEINTRA", "CONTATOS", "DATABASE"]
PADRAO = ("12345678", "NÃO")
# Hoje há 22 cenários e 12 gerações de livro com os oito TXT. O piso trava um glob quebrado; ao
# acrescentar um gabarito, o piso sobe junto.
PISO_CENARIOS = 22
PISO_LIVROS = 12
REFERENCIA = "c03-referencia-como-publicada"
ERROS_DA_REFERENCIA = [
    "TRANSOPA.TXT registro 1: o campo canal tem código fora da tabela do manual",
    "TRANSOPA.TXT registro 1: o campo acesso tem código fora da tabela do manual",
    "TRANSOPA.TXT registro 1: acesso ATM 01 a 03 só no canal 06, e 04 em todo outro canal",
    "CONTATOS.TXT: não tem um diretor, dois técnicos e um e-mail institucional",
]
# A maioria dos livros do ledger roda o mapeamento de referência COMO PUBLICADO: sem o canal do TRANSOPA e
# sem os contatos, que o cliente preenche. O `canal-atm` e o `ted-devolucao` preenchem o canal e o acesso.
# O conferidor relata só as lacunas abertas da referência; as de canal e acesso valem apenas no registro
# cujo canal e acesso estão em branco (o que a referência publicada emite). Qualquer outro erro (código
# errado, cabeçalho, tamanho, chave repetida...) é defeito do gabarito.
FORMAS_DA_LACUNA = [
    re.compile(r"^TRANSOPA\.TXT registro \d+: o campo canal tem código fora da tabela do manual$"),
    re.compile(r"^TRANSOPA\.TXT registro \d+: o campo acesso tem código fora da tabela do manual$"),
    re.compile(r"^TRANSOPA\.TXT registro \d+: acesso ATM 01 a 03 só no canal 06, e 04 em todo outro canal$"),
    re.compile(r"^CONTATOS\.TXT: não tem um diretor, dois técnicos e um e-mail institucional$"),
]


REGISTRO_TRANSOPA = re.compile(r"^TRANSOPA\.TXT registro (\d+): ")


def em_branco_no_transopa(pasta: Path, registro: int) -> bool:
    """O registro N do TRANSOPA tem canal (bytes 6-7) e acesso (bytes 10-11) em branco."""
    linhas = (pasta / "TRANSOPA.TXT").read_bytes().splitlines()[1:]
    if not 1 <= registro <= len(linhas):
        return False
    linha = linhas[registro - 1]
    return linha[5:7].strip() == b"" and linha[9:11].strip() == b""


def fora_da_lacuna(erros: list[str], pasta: Path) -> list[str]:
    fora: list[str] = []
    for e in erros:
        if not any(f.match(e) for f in FORMAS_DA_LACUNA):
            fora.append(e)
            continue
        achou = REGISTRO_TRANSOPA.match(e)
        if achou and not em_branco_no_transopa(pasta, int(achou.group(1))):
            fora.append(e)
    return fora


def tabela_do_readme(readme: Path = README) -> dict[str, tuple[str, str, str]]:
    """Cenário -> (trimestre, identificador, líder) da tabela da seção do conferidor."""
    linha = re.compile(r"^\| `(c[0-9a-z-]+)` \| (\d{4}-\d{2}) \| ([0-9A-Z]{8}) \| (SIM|NÃO) \| \d+ \|$")
    out: dict[str, tuple[str, str, str]] = {}
    for texto in readme.read_text(encoding="utf-8").splitlines():
        achou = linha.match(texto)
        if achou:
            out[achou.group(1)] = (achou.group(2), achou.group(3), achou.group(4))
    return out


def pastas_de_gabarito(cenarios: Path = CENARIOS, livros: Path = LIVROS) -> list[tuple[str, Path, str, str, str]]:
    """(nome, pasta dos TXT, trimestre, identificador, líder) de todo gabarito."""
    tabela = tabela_do_readme()
    achados: list[tuple[str, Path, str, str, str]] = []
    # Todo cenário com `expected/` é um gabarito: se lhe falta `cadoc-6209` ou um dos oito TXT, o teste falha.
    # Os cenários de recusa não têm `expected/` e ficam fora.
    for esperado in sorted(cenarios.glob("*/expected")):
        pasta = esperado / "cadoc-6209"
        nome = esperado.parent.name
        scenario = json.loads((esperado.parent / "scenario.json").read_text(encoding="utf-8"))
        trimestre = scenario["system"]["dataBase"]
        ident, lider = PADRAO
        if nome in tabela:
            tab_trimestre, ident, lider = tabela[nome]
            assert tab_trimestre == trimestre, f"{nome}: README e scenario.json divergem no trimestre"
        achados.append((nome, pasta, trimestre, ident, lider))
    for pasta in sorted(livros.glob("*/expected/*")):
        if pasta.is_dir():
            trimestre = pasta.name[:7]
            achados.append((f"{pasta.parents[1].name}/{pasta.name}", pasta, trimestre, *PADRAO))
    return achados


def monta_zip(pasta: Path, destino: Path) -> Path:
    zipado = destino / "BACEN.ZIP"
    with zipfile.ZipFile(zipado, "w", zipfile.ZIP_DEFLATED) as z:
        for nome in OITO:
            z.write(pasta / f"{nome}.TXT", f"{nome}.TXT")
    return zipado


def confere(pasta: Path, trimestre: str, ident: str, lider: str) -> tuple[int, list[str], list[str]]:
    with tempfile.TemporaryDirectory() as tmp:
        zipado = monta_zip(pasta, Path(tmp))
        saida = io.StringIO()
        with contextlib.redirect_stdout(saida):
            codigo = conf.main([str(zipado), "--trimestre", trimestre, "--identificador", ident, "--lider", lider])
    linhas = saida.getvalue().splitlines()
    erros = [x[len("ERRO: "):] for x in linhas if x.startswith("ERRO: ")]
    avisos = [x[len("AVISO: "):] for x in linhas if x.startswith("AVISO: ")]
    return codigo, erros, avisos


def faltando(pasta: Path) -> list[str]:
    return [n for n in OITO if not (pasta / f"{n}.TXT").is_file()]


def veredito(nome: str, codigo: int, erros: list[str], pasta: Path | None = None) -> list[str]:
    """Os defeitos de um gabarito, vazio quando ele passa: a regra do teste, separada para os mutantes."""
    if nome == REFERENCIA:
        return [] if (codigo == 1 and erros == ERROS_DA_REFERENCIA) else [f"{REFERENCIA}: esperava os 4 erros, veio {erros}"]
    if "/" in nome:
        fora = fora_da_lacuna(erros, pasta) if pasta else list(erros)
        return [f"{nome}: erro fora das lacunas da referência: {fora}"] if fora or codigo != (1 if erros else 0) else []
    return [] if (codigo == 0 and not erros) else [f"{nome}: esperava 0 erro, veio {erros}"]


def confere_todos(gabaritos: list[tuple[str, Path, str, str, str]], cenarios_min: int, livros_min: int) -> list[str]:
    """Defeitos de um conjunto de gabaritos, com o piso de quantidade."""
    defeitos: list[str] = []
    quantos_c = sum(1 for g in gabaritos if "/" not in g[0])
    quantos_l = len(gabaritos) - quantos_c
    if quantos_c < cenarios_min or quantos_l < livros_min:
        defeitos.append(f"achou {quantos_c} cenários e {quantos_l} livros; o piso é {cenarios_min} e {livros_min}")
    for nome, pasta, trimestre, ident, lider in gabaritos:
        if faltando(pasta):
            defeitos.append(f"{nome}: faltam {faltando(pasta)}")
            continue
        codigo, erros, _ = confere(pasta, trimestre, ident, lider)
        defeitos.extend(veredito(nome, codigo, erros, pasta))
    return defeitos


def copia_com(pasta: Path, destino: Path, muda: dict[str, tuple[bytes, bytes]]) -> Path:
    """Copia os oito TXT; `muda[arquivo] = (de, para)` troca a primeira ocorrência."""
    destino.mkdir(parents=True)
    for arquivo in OITO:
        dados = (pasta / f"{arquivo}.TXT").read_bytes()
        if arquivo in muda:
            de, para = muda[arquivo]
            assert de in dados, f"o mutante não acha {de!r} em {arquivo}"
            dados = dados.replace(de, para, 1)
        (destino / f"{arquivo}.TXT").write_bytes(dados)
    return destino


class GabaritosDoConferidor(unittest.TestCase):
    def test_todo_gabarito_tem_os_oito_arquivos(self) -> None:
        gabaritos = pastas_de_gabarito()
        for nome, pasta, *_ in gabaritos:
            with self.subTest(gabarito=nome):
                self.assertEqual([], faltando(pasta))

    def test_quantos_gabaritos_foram_conferidos(self) -> None:
        gabaritos = pastas_de_gabarito()
        cenarios = [g for g in gabaritos if "/" not in g[0]]
        livros = [g for g in gabaritos if "/" in g[0]]
        self.assertGreaterEqual(len(cenarios), PISO_CENARIOS)
        self.assertGreaterEqual(len(livros), PISO_LIVROS)
        # Todo cenário da tabela do README com gabarito é conferido, e o c03 está entre eles.
        nomes = {g[0] for g in cenarios}
        self.assertIn(REFERENCIA, nomes)
        for nome in tabela_do_readme():
            self.assertIn(nome, nomes, f"{nome} está na tabela do README e não tem gabarito")

    def test_conferidor_sobre_cada_gabarito(self) -> None:
        gabaritos = pastas_de_gabarito()
        conferidos = 0
        for nome, pasta, trimestre, ident, lider in gabaritos:
            with self.subTest(gabarito=nome):
                codigo, erros, _ = confere(pasta, trimestre, ident, lider)
                self.assertEqual([], veredito(nome, codigo, erros, pasta))
            conferidos += 1
        self.assertEqual(len(gabaritos), conferidos)
        self.assertGreaterEqual(conferidos, PISO_CENARIOS + PISO_LIVROS)


class MutantesDoTeste(unittest.TestCase):
    """O teste do teste: cada mutante, numa cópia em pasta temporária, tem de ser pego."""

    def gabarito(self, nome: str) -> tuple[str, Path, str, str, str]:
        return next(g for g in pastas_de_gabarito() if g[0] == nome)

    def test_byte_errado_no_transopa_de_um_cenario(self) -> None:
        nome, pasta, trimestre, ident, lider = self.gabarito("c01-trimestre-cheio")
        with tempfile.TemporaryDirectory() as tmp:
            # O primeiro registro do TRANSOPA começa pelo ano e trimestre do DATABASE; 2027 vira 2028.
            copia = copia_com(pasta, Path(tmp) / "x", {"TRANSOPA": (b"\r\n2027", b"\r\n2028")})
            defeitos = confere_todos([(nome, copia, trimestre, ident, lider)], 1, 0)
        self.assertTrue(any("esperava 0 erro" in d for d in defeitos), defeitos)

    def test_cabecalho_com_quantidade_errada_num_livro(self) -> None:
        nome, pasta, trimestre, ident, lider = next(g for g in pastas_de_gabarito() if "/" in g[0])
        with tempfile.TemporaryDirectory() as tmp:
            antigo = (pasta / "TRANSOPA.TXT").read_bytes().split(b"\r\n", 1)[0]
            novo = antigo[:-8] + b"99999999"
            copia = copia_com(pasta, Path(tmp) / "x", {"TRANSOPA": (antigo, novo)})
            defeitos = confere_todos([(nome, copia, trimestre, ident, lider)], 0, 1)
        self.assertTrue(any("fora das lacunas" in d for d in defeitos), defeitos)

    def test_codigo_errado_nos_livros_que_preenchem_o_canal(self) -> None:
        casos = [
            ("canal-atm/2027-03", b"\r\n2027101", b"\r\n2027177"),
            ("canal-atm/2027-03", b"\r\n20271010904", b"\r\n20271010901"),
            ("canal-atm/2027-03", b"\r\n20271060302", b"\r\n20271060304"),
            ("ted-devolucao/2027-03", b"\r\n2027101", b"\r\n2027177"),
        ]
        for nome, de, para in casos:
            with self.subTest(gabarito=nome, mutante=para):
                _, pasta, trimestre, ident, lider = self.gabarito(nome)
                with tempfile.TemporaryDirectory() as tmp:
                    copia = copia_com(pasta, Path(tmp) / "x", {"TRANSOPA": (de, para)})
                    defeitos = confere_todos([(nome, copia, trimestre, ident, lider)], 0, 1)
                self.assertTrue(any("fora das lacunas" in d for d in defeitos), defeitos)

    def test_c03_com_tres_erros_falha(self) -> None:
        self.assertEqual([], veredito(REFERENCIA, 1, ERROS_DA_REFERENCIA))
        self.assertTrue(veredito(REFERENCIA, 1, ERROS_DA_REFERENCIA[:3]))
        self.assertTrue(veredito(REFERENCIA, 0, []))

    def test_glob_vazio_falha(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            vazio = Path(tmp)
            achados = pastas_de_gabarito(vazio, vazio)
        self.assertEqual([], achados)
        defeitos = confere_todos(achados, PISO_CENARIOS, PISO_LIVROS)
        self.assertTrue(any("o piso é" in d for d in defeitos), defeitos)

    def test_pasta_de_gabarito_incompleta_falha(self) -> None:
        nome, pasta, trimestre, ident, lider = self.gabarito("c01-trimestre-cheio")
        with tempfile.TemporaryDirectory() as tmp:
            copia = copia_com(pasta, Path(tmp) / "x", {})
            (copia / "OPEINTRA.TXT").unlink()
            defeitos = confere_todos([(nome, copia, trimestre, ident, lider)], 1, 0)
        self.assertTrue(any("faltam" in d for d in defeitos), defeitos)


class PastaIncompleta(unittest.TestCase):
    def test_cenario_com_menos_de_oito_arquivos_e_visto(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            pasta = Path(tmp) / "c99" / "expected" / "cadoc-6209"
            pasta.mkdir(parents=True)
            (pasta / "DATABASE.TXT").write_bytes(b"x")
            self.assertEqual(7, len(faltando(pasta)))
            self.assertEqual([], faltando(next(g[1] for g in pastas_de_gabarito() if g[0] == "c01-trimestre-cheio")))


if __name__ == "__main__":
    unittest.main()
