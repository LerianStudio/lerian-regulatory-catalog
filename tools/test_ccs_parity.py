#!/usr/bin/env python3
# Copyright (c) 2026 Lerian Studio Ltd.
# Use of this source code is governed by the Elastic License 2.0
# that can be found in the LICENSE file.
"""A prova byte a byte da família CCS: o arquivo do catálogo contra o arquivo de hoje do br-ccs.

A ferramenta (`tools/ccs_parity/`) renderiza cada cenário dos dois lados, com os mesmos dados, e compara os
bytes. Este teste não decide se a prova fechou (ela só fecha quando o produto aprovar cada diferença ainda não
aprovada, e a ferramenta sai com código diferente de zero até lá; a diferença aprovada como temporária está
aprovada e não impede o código 0). Ele confere que a ferramenta funciona:

  1. compila, passa no `go vet` e nos testes da lógica de julgamento;
  2. roda todos os cenários dos quatro documentos, sem nenhuma falha (diferença não declarada, declarada que não
     ocorre, id fora do manual) e com todos os controles falhando como devem (fuso, mutante nos dois templates,
     id inexistente, diferença que não ocorre, ponte contra os goldens do br-ccs);
  3. confere que o lado do catálogo reproduz o `expected` que o repositório entrega para os cenários que o têm, e
     que um `expected` que ele não reproduz (uma cópia com um byte trocado) faz a execução falhar por esse motivo.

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
# O título da diferença aprovada que os dois casos abaixo movem de subseção, numa cópia do manual do ACCS001.
APPROVED_DIFFERENCE = "**Diferença aprovada: a conta sem registro de titular entra no arquivo.**"
SUMMARY = re.compile(r"(\d+) cenário\(s\) × documento\(s\); (\d+) dependem de diferença não aprovada; (\d+) só com diferença aprovada como temporária; (\d+) falhas; (\d+) controles falharam")


def _run(mode: str, work: str, timeout: int, *flags: str) -> subprocess.CompletedProcess:
    env = dict(os.environ, CCS_PARITY_WORK=work)
    return subprocess.run([str(TOOL / "run.sh"), mode, *flags], env=env, capture_output=True, text=True, check=False, timeout=timeout)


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
        scenarios, pending, temporary, failures, controls = (int(n) for n in found.groups())
        self.assertGreater(scenarios, 0)
        self.assertEqual(failures, 0, f"cenários com falha:\n{out[-6000:]}")
        self.assertEqual(controls, 0, f"controles que não falharam como deviam:\n{out[-6000:]}")
        # A prova só fecha sem diferença pendente; enquanto houver, a ferramenta sai com 1, e só por isso. A diferença
        # aprovada como temporária está aprovada: não conta como pendente. Nenhum manual a usa hoje (o estado da
        # ferramenta fica, coberto pelos testes dela e pelos dois casos abaixo), então nenhum cenário depende dela.
        self.assertEqual(temporary, 0, "nenhum manual lista diferença aprovada como temporária")
        self.assertEqual(proc.returncode, 1 if pending else 0, out[-3000:])
        self.assertIn("IGUAL", out)

        # Todo cenário que o repositório entrega com `expected` é reproduzido pelo lado do catálogo (coluna "sim"),
        # e o controle que prova que isso falha a execução rodou e passou.
        rows = [line.split("|") for line in Path(self._work, "evidence", "tabela.md").read_text(encoding="utf-8").splitlines()[2:]]
        shipped = [cells[6].strip() for cells in rows]
        self.assertTrue(rows)
        self.assertIn("sim", shipped)
        self.assertEqual(sorted(set(shipped) - {"sim", "—"}), [], "o lado do catálogo não reproduz o expected do repositório")

        # Um cenário que o repositório entrega com `expected` tem de estar na prova, com o mesmo nome, e conferido
        # ("sim"): o "—" só vale para o cenário que o repositório não entrega. Sem isso, o expected entregue não
        # estaria preso ao arquivo de hoje do br-ccs.
        homologation = Path(__file__).resolve().parent / "homologation" / "ccs"
        checked = {(cells[1].strip(), cells[2].strip()): cells[6].strip() for cells in rows}
        shipped_expected = sorted((d.name, f.stem) for d in homologation.iterdir() if d.is_dir()
                                  for f in (d / "expected").glob("*.txt"))
        self.assertTrue(shipped_expected)
        unchecked = [f"{name} {doc}: {checked.get((name, doc), 'sem cenário na prova')}" for name, doc in shipped_expected
                     if checked.get((name, doc)) != "sim"]
        self.assertEqual([], unchecked, "cenário entregue pelo repositório que a prova byte a byte não confere")
        controls = Path(self._work, "evidence", "controles.md").read_text(encoding="utf-8")
        self.assertIn("- ok: expected do repositório que o lado do catálogo não reproduz falha a execução", controls)

    @unittest.skipUnless(BRCCS, "BRCCS_CHECKOUT não aponta um checkout do br-ccs")
    def test_an_only_that_selects_no_scenario_fails_the_run(self) -> None:
        # Um nome escrito errado não seleciona cenário: a execução comparava zero pares, rodava só os controles fixos e
        # saía com 0, e a exportação não escrevia nada e saía com 0. Sem cenário a prova não provou nada.
        for flags in (("-only", "nao-existe"), ("-only", "nao-existe", "-export", os.path.join(self._work, "exported"))):
            with self.subTest(flags=flags):
                proc = _run("run", os.path.join(self._work, "no-scenario"), 600, *flags)
                out = proc.stdout + proc.stderr
                self.assertNotEqual(proc.returncode, 0, out[-3000:])
                self.assertIn('-only "nao-existe" selects no scenario', out)
                self.assertIsNone(SUMMARY.search(out), "a ferramenta não deveria chegar ao resumo")
        self.assertFalse(Path(self._work, "exported").exists(), "a exportação recusada não escreve nada")

    @unittest.skipUnless(BRCCS, "BRCCS_CHECKOUT não aponta um checkout do br-ccs")
    def test_an_expected_file_the_catalog_side_does_not_reproduce_fails_the_run(self) -> None:
        scenario, doc = "d-pessoa-liminar-com-conta", "ccs0002"
        catalog = Path(self._work, "catalog-copy")
        root = Path(__file__).resolve().parent.parent
        for part in ("br/bcb/ccs", "tools/homologation/ccs"):
            shutil.copytree(root / part, catalog / part)

        # Sem a troca, o cenário é IGUAL e a execução sai com 0: a única razão da falha abaixo é o expected.
        expected = catalog / "tools" / "homologation" / "ccs" / scenario / "expected" / f"{doc}.txt"
        drifted = bytearray(expected.read_bytes())
        drifted[-1] ^= 0x01
        expected.write_bytes(bytes(drifted))

        proc = _run("run", os.path.join(self._work, "drift"), 600, "-catalog", str(catalog), "-only", scenario)
        out = proc.stdout + proc.stderr
        found = SUMMARY.search(out)
        self.assertIsNotNone(found, f"a ferramenta não chegou ao resumo:\n{out[-3000:]}")
        _, pending, temporary, failures, controls = (int(n) for n in found.groups())
        self.assertEqual(proc.returncode, 1, out[-3000:])
        self.assertEqual((pending, temporary, failures, controls), (0, 0, 1, 0), out[-3000:])
        self.assertIn(f"FALHA {scenario} {doc}: o lado do catálogo não reproduz o expected do repositório", out)
        self.assertNotIn(f"FALHA {scenario} accs005", out)

    def _catalog_copy(self, name: str, change_manual=None) -> Path:
        catalog = Path(self._work, name)
        root = Path(__file__).resolve().parent.parent
        for part in ("br/bcb/ccs", "tools/homologation/ccs"):
            shutil.copytree(root / part, catalog / part)
        if change_manual is not None:
            manual = catalog / "br" / "bcb" / "ccs" / "accs001" / "manual.md"
            text = manual.read_text(encoding="utf-8")
            changed = change_manual(text)
            self.assertNotEqual(text, changed, "a troca do manual não aconteceu")
            manual.write_text(changed, encoding="utf-8", newline="")
        return catalog

    @unittest.skipUnless(BRCCS, "BRCCS_CHECKOUT não aponta um checkout do br-ccs")
    def test_a_difference_approved_as_temporary_does_not_fail_the_run(self) -> None:
        # Nenhum manual traz a subseção das temporárias: a cópia do manual a abre antes da diferença aprovada da conta
        # sem registro de titular, e o cenário que a declara passa a depender só de uma diferença temporária.
        def as_temporary(text: str) -> str:
            return text.replace(APPROVED_DIFFERENCE, "### Diferenças aprovadas como temporárias\n\n" + APPROVED_DIFFERENCE, 1)

        scenario = "s-arquivo-conta-sem-registro-de-titular"
        catalog = self._catalog_copy("temporary-copy", as_temporary)
        proc = _run("run", os.path.join(self._work, "temporary"), 600, "-catalog", str(catalog), "-only", scenario)
        out = proc.stdout + proc.stderr
        found = SUMMARY.search(out)
        self.assertIsNotNone(found, f"a ferramenta não chegou ao resumo:\n{out[-3000:]}")
        _, pending, temporary, failures, controls = (int(n) for n in found.groups())
        self.assertEqual((pending, temporary, failures, controls), (0, 1, 0, 0), out[-3000:])
        self.assertEqual(proc.returncode, 0, out[-3000:])
        self.assertIn("IGUAL SÓ COM DIFERENÇAS APROVADAS, ALGUMA SÓ COMO TEMPORÁRIA", out)

    @unittest.skipUnless(BRCCS, "BRCCS_CHECKOUT não aponta um checkout do br-ccs")
    def test_a_difference_the_manual_lists_as_not_approved_still_fails_the_run(self) -> None:
        # O mesmo cenário, com o manual a listar a diferença entre as ainda não aprovadas: a única mudança é essa.
        def not_approved(text: str) -> str:
            return text.replace("### Diferenças ainda não aprovadas", "### Outras", 1).replace(
                APPROVED_DIFFERENCE, "### Diferenças ainda não aprovadas\n\n" + APPROVED_DIFFERENCE, 1)

        scenario = "s-arquivo-conta-sem-registro-de-titular"
        catalog = self._catalog_copy("pending-copy", not_approved)
        proc = _run("run", os.path.join(self._work, "pending"), 600, "-catalog", str(catalog), "-only", scenario)
        out = proc.stdout + proc.stderr
        found = SUMMARY.search(out)
        self.assertIsNotNone(found, f"a ferramenta não chegou ao resumo:\n{out[-3000:]}")
        _, pending, temporary, failures, controls = (int(n) for n in found.groups())
        self.assertEqual((pending, temporary, failures, controls), (1, 0, 0, 0), out[-3000:])
        self.assertEqual(proc.returncode, 1, out[-3000:])


if __name__ == "__main__":
    unittest.main()
