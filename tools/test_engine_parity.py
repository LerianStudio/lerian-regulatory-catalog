#!/usr/bin/env python3
# Copyright (c) 2026 Lerian Studio Ltd.
# Use of this source code is governed by the Elastic License 2.0
# that can be found in the LICENSE file.
"""Prova pelo motor: o Reporter lê o que o validador aceita, e recusa o que ele recusa.

## Por que existe

`validate.py` é uma segunda leitura da gramática que o motor do Reporter carrega. A
suíte de mutações (`test_validate.py`) prova que o validador recusa cada quebra, mas
não que o motor também a recusa — nem que o motor aceita o catálogo de fixtures que o
validador aceita. Onde as duas leituras divergem nasce o pior defeito de catálogo: um
contrato que passa no CI daqui e é recusado na instalação, ou uma regra do validador
que o motor não tem e ninguém sabe que é só do catálogo.

## O que confere

Roda o `TestCatalogConformance` do Reporter (`pkg/reporter/binding`), que carrega cada
contrato com os arquivos que publica, lê e planeja o binding de referência sem nada
não executado, e julga o leiaute:

  1. sobre o catálogo de fixtures válido: o motor carrega todos os documentos;
  2. sobre cada mutação marcada `engine=True`: o motor recusa, nomeando o documento
     mutado;
  3. as mutações marcadas `engine=False` são regras só do catálogo: cada uma diz por quê
     (`catalog_only`), e a prova as lista com o que o motor fez delas, sem reprovar.

As mutações sem marca (`engine=None`) são de antes desta prova e não são conferidas.

## Como rodar

Opcional: precisa de um checkout do Reporter e de Go no PATH, e é pulada sem eles.

    REPORTER_CHECKOUT=~/caminho/do/reporter python3 tools/test_engine_parity.py -v

O binário de teste é compilado uma vez (`go test -c`) e cada catálogo mutado roda nele,
em paralelo. Roda em Python 3.9 ou mais novo.
"""

from __future__ import annotations

import copy
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import fixtures  # noqa: E402
import test_validate  # noqa: E402

CHECKOUT = os.environ.get("REPORTER_CHECKOUT", "")
PACKAGE = "./pkg/reporter/binding/"
FAILED_DOCUMENT = re.compile(r"--- FAIL: TestCatalogConformance/(\S+)")
ENGINE_REFUSAL = re.compile(r"(RPT-\d+ - .*|Should be empty, but was .*)")


def _fixture_ids() -> list[str]:
    return [contract["metadata"]["id"] for contract, *_ in fixtures.DOCS.values()]


@unittest.skipUnless(CHECKOUT, "REPORTER_CHECKOUT não aponta um checkout do Reporter")
class EngineParity(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        checkout = Path(CHECKOUT).expanduser()
        if not (checkout / "pkg" / "reporter" / "binding").is_dir():
            raise unittest.SkipTest(f"REPORTER_CHECKOUT={CHECKOUT} não é um checkout do Reporter")
        if shutil.which("go") is None:
            raise unittest.SkipTest("go não está no PATH; a prova compila o teste de conformidade do Reporter")

        cls._tmp = tempfile.mkdtemp(prefix="engine-parity-")
        cls._binary = str(Path(cls._tmp) / "binding.test")
        cls._cwd = str(checkout / "pkg" / "reporter" / "binding")
        built = subprocess.run(["go", "test", "-c", "-o", cls._binary, PACKAGE], cwd=str(checkout),
                               capture_output=True, text=True, check=False)
        if built.returncode != 0:
            shutil.rmtree(cls._tmp, ignore_errors=True)
            raise RuntimeError(f"go test -c falhou em {checkout}:\n{built.stdout}{built.stderr}")

    @classmethod
    def tearDownClass(cls) -> None:
        shutil.rmtree(cls._tmp, ignore_errors=True)

    def _conform(self, data: dict, expect: list[str]) -> tuple[int, str]:
        """Escreve o catálogo e roda nele o TestCatalogConformance; devolve código e saída."""
        root = Path(tempfile.mkdtemp(dir=self._tmp)) / "catalog"
        root.mkdir()
        try:
            fixtures.write(root, data)
            env = dict(os.environ, REGULATORY_CATALOG_CONFORMANCE_DIR=str(root),
                       REGULATORY_CATALOG_CONFORMANCE_EXPECT=",".join(expect))
            try:
                proc = subprocess.run(
                    [self._binary, "-test.run", "^TestCatalogConformance$", "-test.v", "-test.count=1"],
                    cwd=self._cwd, env=env, capture_output=True, text=True, check=False, timeout=120)
            except subprocess.TimeoutExpired:
                return 124, "o teste de conformidade não terminou em 120s"
            return proc.returncode, proc.stdout + proc.stderr
        finally:
            shutil.rmtree(root.parent, ignore_errors=True)

    def _judge(self, mutation: test_validate.Mutation) -> tuple[bool, str]:
        """(o motor recusou o documento mutado, o que o motor disse)."""
        data = fixtures.bundle()
        original = copy.deepcopy(data)
        mutation.apply(data)

        changed = [path for path in data if data[path] != original[path]]
        if not changed:
            return False, "a mutação não mudou documento nenhum"

        # O subteste é nomeado pelo id do contrato, ou pelo caminho quando ele nem carrega.
        names = set(changed)
        for path in changed:
            for parts in (original[path], data[path]):
                metadata = parts["contract"].get("metadata") if isinstance(parts["contract"], dict) else None
                if isinstance(metadata, dict) and isinstance(metadata.get("id"), str):
                    names.add(metadata["id"])

        code, out = self._conform(data, [])
        refused = code != 0 and bool(names & set(FAILED_DOCUMENT.findall(out)))
        said = ENGINE_REFUSAL.search(out)
        return refused, (said.group(1)[:300] if said else out[-600:])

    def _judge_all(self, mutations: list) -> list[tuple[test_validate.Mutation, bool, str]]:
        with ThreadPoolExecutor(max_workers=max(2, os.cpu_count() or 2)) as pool:
            judged = list(pool.map(self._judge, mutations))
        return [(mutation, refused, said) for mutation, (refused, said) in zip(mutations, judged)]

    def test_the_fixture_catalog_loads_in_the_engine(self) -> None:
        """O catálogo de fixtures que o validador aceita, o motor também carrega."""
        code, out = self._conform(fixtures.bundle(), _fixture_ids())
        self.assertEqual(code, 0, f"o motor recusou o catálogo de fixtures:\n{out[-4000:]}")

    def test_the_archive_documents_load_in_the_engine(self) -> None:
        """O zip de `filing.archive` que o validador aceita, o motor também carrega.

        O SEMESTRAL (um arquivo no zip) e o PLANO entregue como zip (dois arquivos, e
        `validator` ao lado de `archive`), cada um sozinho: o catálogo inteiro falha em
        `zz.fixture.fechado`, que é de outro dono.
        """
        data = fixtures.bundle()
        code, out = self._conform({test_validate.SEMESTRAL: data[test_validate.SEMESTRAL]}, ["zz.fixture.semestral"])
        self.assertEqual(code, 0, f"o motor recusou o SEMESTRAL em zip:\n{out[-4000:]}")

        archived = test_validate.archived(fixtures.bundle())
        code, out = self._conform({test_validate.PLANO: archived[test_validate.PLANO]}, ["zz.fixture.plano"])
        self.assertEqual(code, 0, f"o motor recusou o PLANO em zip:\n{out[-4000:]}")

    def test_the_layout_forms_load_in_the_engine(self) -> None:
        """Toda forma de leiaute que o validador aceita, num template só, o motor também carrega."""
        data = test_validate.every_layout_form(fixtures.bundle())
        code, out = self._conform({test_validate.PLANO: data[test_validate.PLANO]}, ["zz.fixture.plano"])
        self.assertEqual(code, 0, f"o motor recusou as formas de leiaute:\n{out[-4000:]}")

    def test_a_field_read_through_plain_loads_in_the_engine(self) -> None:
        """`c._plain.valor`, em toda forma de leiaute, o motor também aceita (só a aceitação).

        Este teste não prova que o motor LÊ o `_plain`: um motor sem o leitor também o
        aceita, porque `resolveRead` não recusa nada quando sobra mais de um segmento. Quem
        prova o leitor é a mutação `plain-campo-nao-declarado`, que o motor só recusa porque
        tira o `_plain` e confere o campo que vem depois.
        """
        data = test_validate.read_through_plain(test_validate.every_layout_form(fixtures.bundle()))
        code, out = self._conform({test_validate.PLANO: data[test_validate.PLANO]}, ["zz.fixture.plano"])
        self.assertEqual(code, 0, f"o motor recusou o campo lido por _plain:\n{out[-4000:]}")

    def test_a_set_empty_only_when_declared_loads_in_the_engine(self) -> None:
        """A pendência de um conjunto `emptyOnlyWhenDeclared`, o motor também carrega: num binding que gera
        e num que não gera e a lista em `incompleteFields`."""
        pending = {"rows": [], "pendingReason": "as ocorrências do semestre"}
        for label, extra in (("um binding que gera", {}),
                             ("um binding que não gera", {"generatable": False,
                                                          "incompleteReason": "a fonte das ocorrências ainda não existe",
                                                          "incompleteFields": ["ocorrencias"]})):
            data = test_validate.ocorrencias(fixtures.bundle(), dict(pending), **extra)
            code, out = self._conform({test_validate.SEMESTRAL: data[test_validate.SEMESTRAL]}, ["zz.fixture.semestral"])
            self.assertEqual(code, 0, f"o motor recusou a pendência em {label}:\n{out[-4000:]}")

    def test_count_measures_and_a_quarter_load_in_the_engine(self) -> None:
        """`count`, `countDistinct` e `quarter`, o motor também lê: cada forma sozinha, num só documento."""
        for builder, path, doc_id in (
            (test_validate.count_and_quarter, test_validate.PLANO, "zz.fixture.plano"),
            (test_validate.quarter_at_the_end, test_validate.PLANO, "zz.fixture.plano"),
            (test_validate.count_distinct_on_its_narrowed_column, test_validate.SPLIT, "zz.fixture.split"),
        ):
            with self.subTest(builder=builder.__name__):
                data = builder(fixtures.bundle())
                code, out = self._conform({path: data[path]}, [doc_id])
                self.assertEqual(code, 0, out[-4000:])

    def test_gt_against_the_start_of_a_period_loads_in_the_engine(self) -> None:
        """`gt` contra o start (o fim exclusivo de um intervalo alcança o período), o motor também carrega."""
        data = test_validate.gt_against_the_start(fixtures.bundle())
        code, out = self._conform({test_validate.SPLIT: data[test_validate.SPLIT]}, ["zz.fixture.split"])
        self.assertEqual(code, 0, out[-4000:])

    def test_gt_against_the_start_and_the_end_on_one_column_is_refused_by_the_engine(self) -> None:
        """`gt` contra o start e uma ponta end do mesmo parâmetro, na mesma coluna: o motor também recusa."""
        data = test_validate.gt_start_and_end_on_one_column(fixtures.bundle())
        code, out = self._conform({test_validate.SPLIT: data[test_validate.SPLIT]}, ["zz.fixture.split"])
        self.assertNotEqual(code, 0, out[-4000:])
        self.assertIn("on one column", out)

    def test_gt_against_the_start_beside_what_is_not_the_same_column_and_parameter_loads_in_the_engine(self) -> None:
        """Outro parâmetro, `gte` com `lt` e outra coluna: o motor carrega o que o validador aceita."""
        for builder in (test_validate.gt_start_beside_other_parameter, test_validate.gte_start_and_lt_end,
                        test_validate.gt_start_beside_other_column):
            with self.subTest(builder=builder.__name__):
                data = builder(fixtures.bundle())
                code, out = self._conform({test_validate.SPLIT: data[test_validate.SPLIT]}, ["zz.fixture.split"])
                self.assertEqual(code, 0, out[-4000:])

    def test_a_having_on_a_table_read_loads_in_the_engine(self) -> None:
        """O having que o motor executa, numa leitura agregada e numa estreitada, também carrega: cada um num só documento."""
        for builder, path, doc_id in (
            (test_validate.having_on_a_table_read, test_validate.PLANO, "zz.fixture.plano"),
            (test_validate.having_on_a_narrowed_read, test_validate.SPLIT, "zz.fixture.split"),
        ):
            with self.subTest(builder=builder.__name__):
                data = builder(fixtures.bundle())
                code, out = self._conform({path: data[path]}, [doc_id])
                self.assertEqual(code, 0, out[-4000:])

    def test_a_warning_over_its_own_document_loads_in_the_engine(self) -> None:
        """O motor nunca recusou o aviso sobre o próprio documento (a regra era só do catálogo): carrega."""
        for kind in ("filing", "noFiling"):
            with self.subTest(forma=kind):
                data = test_validate.warning_over_its_own_document(fixtures.bundle(), kind)
                code, out = self._conform({test_validate.SPLIT: data[test_validate.SPLIT]}, ["zz.fixture.split"])
                self.assertEqual(code, 0, out[-4000:])

    def test_a_top_level_open_set_empty_only_when_declared_loads_in_the_engine(self) -> None:
        """O conjunto aberto de topo `emptyOnlyWhenDeclared`, com e sem `nonEmpty: false` ao lado, o motor também carrega."""
        for label, non_empty in (("sem nonEmpty", None), ("nonEmpty: false ao lado", False)):
            with self.subTest(forma=label):
                data = test_validate.open_top_level_set_empty_only_when_declared(fixtures.bundle(), non_empty)
                code, out = self._conform({test_validate.PLANO: data[test_validate.PLANO]}, ["zz.fixture.plano"])
                self.assertEqual(code, 0, out[-4000:])

    def test_every_engine_mutation_is_refused_by_the_engine(self) -> None:
        """Cada quebra marcada `engine=True` o motor também recusa, nomeando o documento."""
        mutations = [m for m in test_validate.MUTATIONS if m.engine is True]
        self.assertTrue(mutations, "nenhuma mutação marcada engine=True")

        accepted = [(m, said) for m, refused, said in self._judge_all(mutations) if not refused]
        self.assertFalse(accepted, "o motor aceitou o que o validador recusa — a regra é só do catálogo "
                         "(marque engine=False com o motivo) ou o validador recusa o que não devia:\n"
                         + "\n".join(f"  {m.ident}: {said}" for m, said in accepted))
        print(f"\n{len(mutations)} mutações engine=True, todas recusadas pelo motor", file=sys.stderr)

    def test_catalog_only_mutations_are_listed_with_their_reason(self) -> None:
        """As regras só do catálogo, com o motivo e com o que o motor fez de cada uma."""
        mutations = [m for m in test_validate.MUTATIONS if m.engine is False]
        lines = []
        for mutation, refused, said in self._judge_all(mutations):
            self.assertTrue(mutation.catalog_only, f"{mutation.ident}: engine=False sem catalog_only")
            seen = f"o motor também recusa, por outro caminho: {said}" if refused else "o motor aceita"
            lines.append(f"  {mutation.ident}: {mutation.catalog_only}\n      {seen}")
        print(f"\n{len(mutations)} regras só do catálogo (engine=False):\n" + "\n".join(lines), file=sys.stderr)


if __name__ == "__main__":
    unittest.main()
