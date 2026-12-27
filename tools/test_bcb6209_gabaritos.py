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
  * os livros que preenchem o canal são um conjunto explícito, `LIVROS_DO_CANAL` (`canal-atm` e
    `ted-devolucao`): neles só vale o erro de CONTATOS, e qualquer erro de canal, acesso ou ATM no TRANSOPA
    é defeito do gabarito;
  * nos outros livros, todo registro do TRANSOPA tem canal (bytes 6-7) e acesso (bytes 10-11) em branco, como
    a referência publicada os emite (guarda inversa: um registro preenchido é defeito); por isso os erros de
    canal, acesso e regra do acesso ATM, que a referência dá por esse branco, valem.
Qualquer outro erro (cabeçalho, tamanho, chave repetida...) é defeito do gabarito em todo livro.

Os gabaritos são:
  * `tools/homologation/cadoc6209-c/<cenario>/expected/cadoc-6209/`: o trimestre sai do `scenario.json`
    (`system.dataBase`); o identificador e a marca de líder saem da tabela do README; uma linha ausente é defeito;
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
# Os livros que preenchem o canal e o acesso do TRANSOPA: o `canal-atm` por edições sobre a referência, o
# `ted-devolucao` pelo próprio binding.yaml com o bloco `canal-coluna`.
LIVROS_DO_CANAL = frozenset({"canal-atm", "ted-devolucao"})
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
# As quatro formas de erro das lacunas abertas da referência; a regra de onde cada uma vale está na docstring do módulo.
FORMAS_DA_LACUNA = [
    re.compile(r"^TRANSOPA\.TXT registro \d+: o campo canal tem código fora da tabela do manual$"),
    re.compile(r"^TRANSOPA\.TXT registro \d+: o campo acesso tem código fora da tabela do manual$"),
    re.compile(r"^TRANSOPA\.TXT registro \d+: acesso ATM 01 a 03 só no canal 06, e 04 em todo outro canal$"),
    re.compile(r"^CONTATOS\.TXT: não tem um diretor, dois técnicos e um e-mail institucional$"),
]
REGISTRO_TRANSOPA = re.compile(r"^TRANSOPA\.TXT registro \d+: ")


class Gabarito(NamedTuple):
    nome: str
    pasta: Path
    trimestre: str
    ident: str
    lider: str
    defeito: str = ""


def canal_preenchido_fora_do_livro_do_canal(pasta: Path) -> list[str]:
    """Os registros do TRANSOPA com canal (bytes 6-7) ou acesso (bytes 10-11) preenchido, num livro fora de LIVROS_DO_CANAL."""
    linhas = (pasta / "TRANSOPA.TXT").read_bytes().splitlines()[1:]
    return [
        f"TRANSOPA.TXT registro {n}: canal ou acesso preenchido; um livro que preenche o canal entra em LIVROS_DO_CANAL"
        for n, linha in enumerate(linhas, 1)
        if linha[5:7].strip() or linha[9:11].strip()
    ]


def fora_da_lacuna(erros: list[str], livro_do_canal: bool) -> list[str]:
    fora: list[str] = []
    for e in erros:
        if not any(f.match(e) for f in FORMAS_DA_LACUNA):
            fora.append(e)
        elif livro_do_canal and REGISTRO_TRANSOPA.match(e):
            fora.append(e)
    return fora


def tabela_do_readme(readme: Path = README) -> dict[str, tuple[str, str, str]]:
    """Cenário -> (trimestre, identificador, líder) da tabela da seção do conferidor."""
    linha = re.compile(r"^\| `(c[0-9a-z-]+)` \| (\d{4}-\d{2}) \| ([0-9A-Z]{8}) \| (SIM|NÃO) \| \d+ \|$")
    out: dict[str, tuple[str, str, str]] = {}
    na_secao = False
    for texto in readme.read_text(encoding="utf-8").splitlines():
        if texto == "### Rodar o conferidor sobre um gabarito":
            na_secao = True
            continue
        if na_secao and re.match(r"^#{1,3} ", texto):
            break
        if not na_secao:
            continue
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
        else:
            defeito = f"{nome}: falta linha na tabela do README"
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


def confere(pasta: Path, trimestre: str, ident: str, lider: str) -> list[str]:
    with tempfile.TemporaryDirectory() as tmp:
        zipado = monta_zip(pasta, Path(tmp))
        saida = io.StringIO()
        with contextlib.redirect_stdout(saida):
            conf.main([str(zipado), "--trimestre", trimestre, "--identificador", ident, "--lider", lider])
    erros = [x[len("ERRO: "):] for x in saida.getvalue().splitlines() if x.startswith("ERRO: ")]
    return erros


def faltando(pasta: Path) -> list[str]:
    return [n for n in OITO if not (pasta / f"{n}.TXT").is_file()]


def veredito(nome: str, erros: list[str], pasta: Path) -> list[str]:
    """Os defeitos de um gabarito, vazio quando ele passa: a regra do teste, separada para os mutantes."""
    if nome == REFERENCIA:
        return [] if (erros == ERROS_DA_REFERENCIA) else [f"{REFERENCIA}: esperava os 4 erros, veio {erros}"]
    if "/" in nome:
        livro_do_canal = nome.split("/")[0] in LIVROS_DO_CANAL
        fora = fora_da_lacuna(erros, livro_do_canal)
        defeitos = [f"{nome}: erro fora das lacunas da referência: {fora}"] if fora else []
        if livro_do_canal and len((pasta / "TRANSOPA.TXT").read_bytes().splitlines()) <= 1:
            defeitos.append(f"{nome}: TRANSOPA sem registros")
        if not livro_do_canal:
            defeitos += [f"{nome}: {d}" for d in canal_preenchido_fora_do_livro_do_canal(pasta)]
        return defeitos
    return [] if (not erros) else [f"{nome}: esperava 0 erro, veio {erros}"]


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
            erros = confere(g.pasta, g.trimestre, g.ident, g.lider)
            defeitos[g.nome] = veredito(g.nome, erros, g.pasta)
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
    def test_c03_e_c41_e_tabela_do_readme_tem_gabaritos(self) -> None:
        cenarios = {g.nome for g in pastas_de_gabarito() if "/" not in g.nome}
        # O c03 está entre os cenários, e todo cenário da tabela do README tem gabarito.
        self.assertIn(REFERENCIA, cenarios)
        self.assertIn(REFERENCIA, tabela_do_readme())
        self.assertIn("c41-tabela-do-cliente", tabela_do_readme())
        for nome in tabela_do_readme():
            self.assertIn(nome, cenarios, f"{nome} está na tabela do README e não tem gabarito")

    def test_livros_do_canal_existem_com_geracao(self) -> None:
        for livro in LIVROS_DO_CANAL:
            with self.subTest(livro=livro):
                self.assertTrue((LIVROS / livro / "ledger.yaml").is_file(), f"{livro} não é um livro do ledger")
                self.assertTrue(any(g.nome.startswith(f"{livro}/") for g in pastas_de_gabarito()), f"{livro} sem geração")

    def test_conferidor_sobre_cada_gabarito(self) -> None:
        achados = pastas_de_gabarito()
        resultado = confere_todos(achados, PISO_CENARIOS, PISO_LIVROS)
        gabaritos = [g.nome for g in achados]
        self.assertEqual(sorted(gabaritos), sorted(k for k in resultado if k != PISO))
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

    def test_livros_do_canal_sem_registros_falham(self) -> None:
        for nome in ("canal-atm/2027-03", "ted-devolucao/2027-03"):
            with self.subTest(gabarito=nome), tempfile.TemporaryDirectory() as tmp:
                g = self.gabarito(nome)
                copia = copia_com(g.pasta, Path(tmp) / "x", {})
                arquivo = copia / "TRANSOPA.TXT"
                cabecalho = arquivo.read_bytes().splitlines()[0]
                arquivo.write_bytes(cabecalho[:-8] + b"00000000")
                defeitos = todos_os_defeitos([g._replace(pasta=copia)], 0, 1)
                self.assertTrue(any("sem registros" in d for d in defeitos), defeitos)

    def test_linha_fora_da_secao_do_conferidor_e_ignorada(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            readme = Path(tmp) / "README.md"
            readme.write_text("### Rodar o conferidor sobre um gabarito\n| `c01-x` | 2027-03 | 12345678 | NÃO | 3 |\n### Outra seção\n| `c99-x` | 2027-03 | 12345678 | NÃO | 3 |\n", encoding="utf-8")
            self.assertEqual({"c01-x"}, set(tabela_do_readme(readme)))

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
        self.assertEqual([], veredito(REFERENCIA, ERROS_DA_REFERENCIA, pasta))
        self.assertTrue(veredito(REFERENCIA, ERROS_DA_REFERENCIA[:3], pasta))
        self.assertTrue(veredito(REFERENCIA, [], pasta))

    def test_canal_ou_acesso_preenchido_fora_dos_livros_do_canal(self) -> None:
        # O registro 1 do TRANSOPA começa por b"\r\n20271  01  ": canal e acesso em branco.
        casos = [
            b"\r\n20271770177",  # canal e acesso com código fora da tabela
            b"\r\n20271  0177",  # só o acesso
            b"\r\n202717701  ",  # só o canal
            b"\r\n20271010104",  # um par válido
        ]
        for para in casos:
            with self.subTest(mutante=para):
                defeitos = self.defeitos_do_mutante(self.gabarito("t-contas/2027-03"), {"TRANSOPA": (b"\r\n20271  01  ", para)}, 0, 1)
                self.assertTrue(any("LIVROS_DO_CANAL" in d for d in defeitos), defeitos)

    def test_ultimo_registro_preenchido_fora_dos_livros_do_canal(self) -> None:
        g = self.gabarito("t-contas/2027-03")
        with tempfile.TemporaryDirectory() as tmp:
            copia = copia_com(g.pasta, Path(tmp) / "x", {})
            arquivo = copia / "TRANSOPA.TXT"
            linhas = arquivo.read_bytes().split(b"\r\n")
            self.assertEqual(7, len(linhas))
            ultimo = linhas[-1]
            self.assertEqual(b"  ", ultimo[5:7])
            self.assertEqual(b"  ", ultimo[9:11])
            linhas[-1] = ultimo[:5] + b"01" + ultimo[7:9] + b"04" + ultimo[11:]
            arquivo.write_bytes(b"\r\n".join(linhas))
            defeitos = todos_os_defeitos([g._replace(pasta=copia)], 0, 1)
        self.assertTrue(any("registro 6" in d and "LIVROS_DO_CANAL" in d for d in defeitos), defeitos)

    def test_livro_fora_do_canal_aceita_transopa_vazio(self) -> None:
        g = self.gabarito("t-tarifas-emprestimos/2026-12")
        self.assertEqual([], todos_os_defeitos([g], 0, 1))

    def test_cenario_sem_linha_do_readme_falha(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            (raiz / "c99-x" / "expected").mkdir(parents=True)
            (raiz / "c99-x" / "scenario.json").write_text('{"system": {"dataBase": "2027-03"}}', encoding="utf-8")
            readme = raiz / "README.md"
            readme.write_text("### Rodar o conferidor sobre um gabarito\n", encoding="utf-8")
            defeitos = todos_os_defeitos(pastas_de_gabarito(raiz, raiz / "sem-livros", readme), 1, 0)
        self.assertTrue(any("falta linha na tabela do README" in d for d in defeitos), defeitos)

    def test_gabarito_com_defeito_e_reportado_com_o_seu_nome(self) -> None:
        bom = self.gabarito("c01-trimestre-cheio")
        with tempfile.TemporaryDirectory() as tmp:
            quebrado = copia_com(bom.pasta, Path(tmp) / "x", {"TRANSOPA": (b"\r\n2027", b"\r\n2028")})
            resultado = confere_todos([bom, bom._replace(nome="c01-quebrado", pasta=quebrado)], 2, 0)
        self.assertEqual([], resultado[bom.nome])
        self.assertTrue(resultado["c01-quebrado"], resultado)

    def test_glob_vazio_falha(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            vazio = Path(tmp)
            achados = pastas_de_gabarito(vazio, vazio)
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
            readme.write_text("### Rodar o conferidor sobre um gabarito\n| `c99-x` | 2027-03 | 12345678 | SIM | 3 |\n", encoding="utf-8")
            achados = pastas_de_gabarito(raiz, raiz / "sem-livros", readme)
            defeitos = todos_os_defeitos(achados, 1, 0)
        self.assertTrue(any("o README diz 2027-03" in d for d in defeitos), defeitos)


if __name__ == "__main__":
    unittest.main()
