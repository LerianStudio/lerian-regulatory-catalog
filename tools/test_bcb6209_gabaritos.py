#!/usr/bin/env python3
# Copyright (c) 2026 Lerian Studio Ltd.
# Use of this source code is governed by the Elastic License 2.0
# that can be found in the LICENSE file.
"""O conferidor do BACEN.ZIP do 6209 rodado sobre todo gabarito do catálogo.

O conferidor (`tools/bcb6209_conferencia.py`) é uma ferramenta do pipeline do catálogo, para avaliar o
catálogo; o cliente não o roda. Este teste monta o BACEN.ZIP (Deflate, os oito TXT na raiz) de cada
gabarito e roda o mesmo `main` da linha de comando. Todo gabarito de cenário dá 0 erro, menos o
`c03-referencia-como-publicada`, que dá os 4 erros das lacunas abertas que ele prova. Cada geração de livro do
ledger dá, no máximo, erros dessas mesmas quatro formas, com esta regra:
  * o erro de CONTATOS (sem diretor, técnicos e e-mail) vale em todo livro;
  * os de canal, acesso e regra do acesso ATM, no TRANSOPA, valem só num registro com canal e acesso em
    branco, como a referência publicada os emite, e só nos livros que não preenchem o canal;
  * os livros que preenchem o canal são os que usam o bloco `canal-coluna` no `ledger.yaml` (hoje o
    `canal-atm` e o `ted-devolucao`): neles só vale o erro de CONTATOS, e qualquer erro de canal, acesso ou
    ATM no TRANSOPA é defeito do gabarito, com o registro em branco ou não.
Qualquer outro erro (cabeçalho, tamanho, chave repetida...) é defeito do gabarito em todo livro.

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
from typing import NamedTuple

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
PISO = "piso"
REFERENCIA = "c03-referencia-como-publicada"
ERROS_DA_REFERENCIA = [
    "TRANSOPA.TXT registro 1: o campo canal tem código fora da tabela do manual",
    "TRANSOPA.TXT registro 1: o campo acesso tem código fora da tabela do manual",
    "TRANSOPA.TXT registro 1: acesso ATM 01 a 03 só no canal 06, e 04 em todo outro canal",
    "CONTATOS.TXT: não tem um diretor, dois técnicos e um e-mail institucional",
]
# A maioria dos livros do ledger roda o mapeamento de referência COMO PUBLICADO: sem o canal do TRANSOPA e
# sem os contatos, que o cliente preenche. O conferidor relata só as lacunas abertas da referência. O erro de
# CONTATOS vale em todo livro; os de canal e acesso valem apenas no registro cujo canal e acesso estão em
# branco (o que a referência publicada emite) e só nos livros que NÃO preenchem o canal. Os livros que
# preenchem o canal (os que usam o bloco `canal-coluna`) só aceitam o erro de CONTATOS. Qualquer outro erro
# (código errado, cabeçalho, tamanho, chave repetida...) é defeito do gabarito.
FORMAS_DA_LACUNA = [
    re.compile(r"^TRANSOPA\.TXT registro \d+: o campo canal tem código fora da tabela do manual$"),
    re.compile(r"^TRANSOPA\.TXT registro \d+: o campo acesso tem código fora da tabela do manual$"),
    re.compile(r"^TRANSOPA\.TXT registro \d+: acesso ATM 01 a 03 só no canal 06, e 04 em todo outro canal$"),
    re.compile(r"^CONTATOS\.TXT: não tem um diretor, dois técnicos e um e-mail institucional$"),
]
REGISTRO_TRANSOPA = re.compile(r"^TRANSOPA\.TXT registro (\d+): ")


class Gabarito(NamedTuple):
    nome: str
    pasta: Path
    trimestre: str
    ident: str
    lider: str
    defeito: str = ""


def livros_que_preenchem_o_canal(livros: Path = LIVROS) -> set[str]:
    """Os livros cujo `ledger.yaml` usa o bloco `canal-coluna`."""
    return {y.parent.name for y in livros.glob("*/ledger.yaml") if "canal-coluna" in y.read_text(encoding="utf-8")}


LIVROS_DO_CANAL = livros_que_preenchem_o_canal()


def em_branco_no_transopa(pasta: Path, registro: int) -> bool:
    """O registro N do TRANSOPA tem canal (bytes 6-7) e acesso (bytes 10-11) em branco."""
    linhas = (pasta / "TRANSOPA.TXT").read_bytes().splitlines()[1:]
    if not 1 <= registro <= len(linhas):
        return False
    linha = linhas[registro - 1]
    return linha[5:7].strip() == b"" and linha[9:11].strip() == b""


def fora_da_lacuna(erros: list[str], pasta: Path, livro_do_canal: bool) -> list[str]:
    fora: list[str] = []
    for e in erros:
        if not any(f.match(e) for f in FORMAS_DA_LACUNA):
            fora.append(e)
            continue
        achou = REGISTRO_TRANSOPA.match(e)
        if achou and (livro_do_canal or not em_branco_no_transopa(pasta, int(achou.group(1)))):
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


def pastas_de_gabarito(cenarios: Path = CENARIOS, livros: Path = LIVROS, readme: Path = README) -> list[Gabarito]:
    """Todo gabarito: nome, pasta dos TXT, trimestre, identificador, líder e o defeito achado ao montá-lo."""
    tabela = tabela_do_readme(readme)
    achados: list[Gabarito] = []
    # Todo cenário com `expected/` é um gabarito: se lhe falta `cadoc-6209` ou um dos oito TXT, o teste falha.
    # Os cenários de recusa não têm `expected/` e ficam fora.
    for esperado in sorted(cenarios.glob("*/expected")):
        pasta = esperado / "cadoc-6209"
        nome = esperado.parent.name
        scenario = json.loads((esperado.parent / "scenario.json").read_text(encoding="utf-8"))
        trimestre = scenario["system"]["dataBase"]
        ident, lider = PADRAO
        defeito = ""
        if nome in tabela:
            tab_trimestre, ident, lider = tabela[nome]
            if tab_trimestre != trimestre:
                defeito = f"{nome}: o README diz {tab_trimestre} e o scenario.json diz {trimestre} no trimestre"
        achados.append(Gabarito(nome, pasta, trimestre, ident, lider, defeito))
    for pasta in sorted(livros.glob("*/expected/*")):
        if pasta.is_dir():
            achados.append(Gabarito(f"{pasta.parents[1].name}/{pasta.name}", pasta, pasta.name[:7], *PADRAO))
    return achados


def monta_zip(pasta: Path, destino: Path) -> Path:
    zipado = destino / "BACEN.ZIP"
    with zipfile.ZipFile(zipado, "w", zipfile.ZIP_DEFLATED) as z:
        for nome in OITO:
            z.write(pasta / f"{nome}.TXT", f"{nome}.TXT")
    return zipado


def confere(pasta: Path, trimestre: str, ident: str, lider: str) -> tuple[int, list[str]]:
    with tempfile.TemporaryDirectory() as tmp:
        zipado = monta_zip(pasta, Path(tmp))
        saida = io.StringIO()
        with contextlib.redirect_stdout(saida):
            codigo = conf.main([str(zipado), "--trimestre", trimestre, "--identificador", ident, "--lider", lider])
    erros = [x[len("ERRO: "):] for x in saida.getvalue().splitlines() if x.startswith("ERRO: ")]
    return codigo, erros


def faltando(pasta: Path) -> list[str]:
    return [n for n in OITO if not (pasta / f"{n}.TXT").is_file()]


def veredito(nome: str, codigo: int, erros: list[str], pasta: Path) -> list[str]:
    """Os defeitos de um gabarito, vazio quando ele passa: a regra do teste, separada para os mutantes."""
    if nome == REFERENCIA:
        return [] if (codigo == 1 and erros == ERROS_DA_REFERENCIA) else [f"{REFERENCIA}: esperava os 4 erros, veio {erros}"]
    if "/" in nome:
        # O `main` só devolve 0 ou 1 quando leu o zip; 2 é zip ilegível, sem linha ERRO.
        fora = fora_da_lacuna(erros, pasta, nome.split("/")[0] in LIVROS_DO_CANAL)
        if codigo not in (0, 1):
            return [f"{nome}: o conferidor não leu o gabarito (saída {codigo})"]
        return [f"{nome}: erro fora das lacunas da referência: {fora}"] if fora else []
    return [] if (codigo == 0 and not erros) else [f"{nome}: esperava 0 erro, veio {erros}"]


def confere_todos(gabaritos: list[Gabarito], cenarios_min: int, livros_min: int) -> dict[str, list[str]]:
    """Os defeitos por gabarito, mais o piso de quantidade sob a chave `piso`: o caminho único dos testes e dos mutantes."""
    defeitos: dict[str, list[str]] = {}
    quantos_c = sum(1 for g in gabaritos if "/" not in g.nome)
    quantos_l = len(gabaritos) - quantos_c
    if quantos_c < cenarios_min or quantos_l < livros_min:
        defeitos[PISO] = [f"achou {quantos_c} cenários e {quantos_l} livros; o piso é {cenarios_min} e {livros_min}"]
    for g in gabaritos:
        if g.defeito:
            defeitos[g.nome] = [g.defeito]
        elif faltam := faltando(g.pasta):
            defeitos[g.nome] = [f"{g.nome}: faltam {faltam}"]
        else:
            codigo, erros = confere(g.pasta, g.trimestre, g.ident, g.lider)
            defeitos[g.nome] = veredito(g.nome, codigo, erros, g.pasta)
    return defeitos


def todos_os_defeitos(gabaritos: list[Gabarito], cenarios_min: int, livros_min: int) -> list[str]:
    return [d for ds in confere_todos(gabaritos, cenarios_min, livros_min).values() for d in ds]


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
    def test_quantos_gabaritos_foram_conferidos(self) -> None:
        cenarios = {g.nome for g in pastas_de_gabarito() if "/" not in g.nome}
        # O c03 está entre os cenários, e todo cenário da tabela do README tem gabarito.
        self.assertIn(REFERENCIA, cenarios)
        for nome in tabela_do_readme():
            self.assertIn(nome, cenarios, f"{nome} está na tabela do README e não tem gabarito")

    def test_conferidor_sobre_cada_gabarito(self) -> None:
        resultado = confere_todos(pastas_de_gabarito(), PISO_CENARIOS, PISO_LIVROS)
        self.assertEqual([], resultado.get(PISO, []))
        for nome, defeitos in resultado.items():
            with self.subTest(gabarito=nome):
                self.assertEqual([], defeitos)


class MutantesDoTeste(unittest.TestCase):
    """O teste do teste: cada mutante, numa cópia em pasta temporária, tem de ser pego."""

    def gabarito(self, nome: str) -> Gabarito:
        return next(g for g in pastas_de_gabarito() if g.nome == nome)

    def defeitos_do_mutante(self, g: Gabarito, muda: dict[str, tuple[bytes, bytes]], cenarios: int, livros: int) -> list[str]:
        with tempfile.TemporaryDirectory() as tmp:
            copia = copia_com(g.pasta, Path(tmp) / "x", muda)
            return todos_os_defeitos([g._replace(pasta=copia)], cenarios, livros)

    def test_livros_que_preenchem_o_canal_foram_achados(self) -> None:
        self.assertLessEqual({"canal-atm", "ted-devolucao"}, livros_que_preenchem_o_canal())
        self.assertLessEqual({"canal-atm", "ted-devolucao"}, LIVROS_DO_CANAL)
        self.assertNotIn("canal-atm", livros_que_preenchem_o_canal(Path(tempfile.gettempdir()) / "sem-livros-aqui"))

    def test_byte_errado_no_transopa_de_um_cenario(self) -> None:
        # O primeiro registro do TRANSOPA começa pelo ano e trimestre do DATABASE; 2027 vira 2028.
        defeitos = self.defeitos_do_mutante(self.gabarito("c01-trimestre-cheio"), {"TRANSOPA": (b"\r\n2027", b"\r\n2028")}, 1, 0)
        self.assertTrue(any("esperava 0 erro" in d for d in defeitos), defeitos)

    def test_cabecalho_com_quantidade_errada_num_livro(self) -> None:
        g = next(g for g in pastas_de_gabarito() if "/" in g.nome)
        antigo = (g.pasta / "TRANSOPA.TXT").read_bytes().split(b"\r\n", 1)[0]
        defeitos = self.defeitos_do_mutante(g, {"TRANSOPA": (antigo, antigo[:-8] + b"99999999")}, 0, 1)
        self.assertTrue(any("fora das lacunas" in d for d in defeitos), defeitos)

    def test_codigo_errado_nos_livros_que_preenchem_o_canal(self) -> None:
        casos = [
            ("canal-atm/2027-03", b"\r\n2027101", b"\r\n2027177"),
            ("canal-atm/2027-03", b"\r\n20271010904", b"\r\n20271010901"),
            ("canal-atm/2027-03", b"\r\n20271060302", b"\r\n20271060304"),
            ("ted-devolucao/2027-03", b"\r\n2027101", b"\r\n2027177"),
            # Canal (bytes 6-7) e acesso (bytes 10-11) do registro 1 em branco: a lacuna da referência, que
            # nestes livros é defeito.
            ("canal-atm/2027-03", b"\r\n20271010904", b"\r\n20271  09  "),
            ("ted-devolucao/2027-03", b"\r\n20271010304", b"\r\n20271  03  "),
        ]
        for nome, de, para in casos:
            with self.subTest(gabarito=nome, mutante=para):
                defeitos = self.defeitos_do_mutante(self.gabarito(nome), {"TRANSOPA": (de, para)}, 0, 1)
                self.assertTrue(any("fora das lacunas" in d for d in defeitos), defeitos)

    def test_c03_com_tres_erros_falha(self) -> None:
        pasta = Path(".")
        self.assertEqual([], veredito(REFERENCIA, 1, ERROS_DA_REFERENCIA, pasta))
        self.assertTrue(veredito(REFERENCIA, 1, ERROS_DA_REFERENCIA[:3], pasta))
        self.assertTrue(veredito(REFERENCIA, 0, [], pasta))

    def test_livro_com_saida_de_zip_ilegivel_falha(self) -> None:
        self.assertTrue(veredito("canal-atm/2027-03", 2, [], Path(".")))

    def test_glob_vazio_falha(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            vazio = Path(tmp)
            achados = pastas_de_gabarito(vazio, vazio)
        self.assertEqual([], achados)
        defeitos = todos_os_defeitos(achados, PISO_CENARIOS, PISO_LIVROS)
        self.assertTrue(any("o piso é" in d for d in defeitos), defeitos)

    def test_pasta_de_gabarito_incompleta_falha(self) -> None:
        g = self.gabarito("c01-trimestre-cheio")
        with tempfile.TemporaryDirectory() as tmp:
            copia = copia_com(g.pasta, Path(tmp) / "x", {})
            (copia / "OPEINTRA.TXT").unlink()
            defeitos = todos_os_defeitos([g._replace(pasta=copia)], 1, 0)
        self.assertTrue(any("faltam" in d for d in defeitos), defeitos)

    def test_trimestre_do_readme_diferente_do_scenario_falha(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            (raiz / "c99-x" / "expected" / "cadoc-6209").mkdir(parents=True)
            (raiz / "c99-x" / "scenario.json").write_text('{"system": {"dataBase": "2027-06"}}', encoding="utf-8")
            readme = raiz / "README.md"
            readme.write_text("| `c99-x` | 2027-03 | 12345678 | SIM | 3 |\n", encoding="utf-8")
            achados = pastas_de_gabarito(raiz, raiz / "sem-livros", readme)
            defeitos = todos_os_defeitos(achados, 1, 0)
        self.assertTrue(any("o README diz 2027-03" in d for d in defeitos), defeitos)


if __name__ == "__main__":
    unittest.main()
