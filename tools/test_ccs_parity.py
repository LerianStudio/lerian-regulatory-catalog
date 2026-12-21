#!/usr/bin/env python3
# Copyright (c) 2026 Lerian Studio Ltd.
# Use of this source code is governed by the Elastic License 2.0
# that can be found in the LICENSE file.
"""A prova byte a byte da família CCS: o arquivo do catálogo contra o arquivo de hoje do br-ccs.

A ferramenta (`tools/ccs_parity/`) renderiza cada cenário dos dois lados, com os mesmos dados, e compara os
bytes. Este teste não decide se a prova fechou (ela só fecha quando o produto aprovar cada diferença ainda não
aprovada, e a ferramenta sai com código diferente de zero até lá). Ele confere que a ferramenta funciona:

  1. compila, passa no `go vet` e nos testes da lógica de julgamento;
  2. roda todos os cenários dos quatro documentos, sem nenhuma falha (diferença não declarada, declarada que não
     ocorre, id fora do manual) e com todos os controles falhando como devem (fuso, mutante nos dois templates,
     id inexistente, diferença que não ocorre, ponte contra os goldens do br-ccs).

Opcional, como `test_engine_parity.py`: precisa de Go no PATH e dos checkouts, e é pulado sem eles.

    REPORTER_CHECKOUT=~/caminho/do/reporter BRCCS_CHECKOUT=~/caminho/do/br-ccs python3 tools/test_ccs_parity.py -v

O checkout do br-ccs é só lido. Roda em Python 3.9 ou mais novo.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

TOOL = Path(__file__).resolve().parent / "ccs_parity"
REPORTER = os.environ.get("REPORTER_CHECKOUT", "")
BRCCS = os.environ.get("BRCCS_CHECKOUT", "")
SUMMARY = re.compile(r"(\d+) cenário\(s\) × documento\(s\); (\d+) dependem de diferença não aprovada; (\d+) falhas; (\d+) controles falharam")


def _run(mode: str, work: str, timeout: int) -> subprocess.CompletedProcess:
    env = dict(os.environ, CCS_PARITY_WORK=work)
    return subprocess.run([str(TOOL / "run.sh"), mode], env=env, capture_output=True, text=True, check=False, timeout=timeout)


@unittest.skipUnless(REPORTER, "REPORTER_CHECKOUT não aponta um checkout do Reporter")
class CcsParityTool(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if shutil.which("go") is None:
            raise unittest.SkipTest("go não está no PATH")
        cls._work = tempfile.mkdtemp(prefix="ccs-parity-")

    @classmethod
    def tearDownClass(cls) -> None:
        shutil.rmtree(cls._work, ignore_errors=True)

    def test_the_tool_builds_and_its_own_tests_pass(self) -> None:
        proc = _run("test", self._work, 600)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    @unittest.skipUnless(BRCCS, "BRCCS_CHECKOUT não aponta um checkout do br-ccs")
    def test_every_scenario_runs_and_every_control_fails_as_it_should(self) -> None:
        proc = _run("run", self._work, 1800)
        out = proc.stdout + proc.stderr
        found = SUMMARY.search(out)
        self.assertIsNotNone(found, f"a ferramenta não chegou ao resumo:\n{out[-3000:]}")
        scenarios, pending, failures, controls = (int(n) for n in found.groups())
        self.assertGreater(scenarios, 0)
        self.assertEqual(failures, 0, f"cenários com falha:\n{out[-6000:]}")
        self.assertEqual(controls, 0, f"controles que não falharam como deviam:\n{out[-6000:]}")
        # A prova só fecha sem diferença pendente; enquanto houver, a ferramenta sai com 1, e só por isso.
        self.assertEqual(proc.returncode, 1 if pending else 0, out[-3000:])
        self.assertIn("IGUAL", out)


if __name__ == "__main__":
    unittest.main()
