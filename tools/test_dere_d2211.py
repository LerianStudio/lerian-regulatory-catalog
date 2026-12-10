#!/usr/bin/env python3
# Copyright (c) 2026 Lerian Studio Ltd.
# Use of this source code is governed by the Elastic License 2.0
# that can be found in the LICENSE file.
"""O evento D-2211 da DeRE (br/rfb/dere-d2211): o arquivo contra o XSD e contra as regras de cálculo.

Cada `testdata/*.xml` é a saída do renderer do Reporter (pongo2, com o filtro mod11_alnum) para o template e para as
linhas de `testdata/*.rows.json`, que são as linhas do dataset do Lender como o motor as entrega ao template. Os quatro primeiros são os exemplos do Manual
do Usuário v1.4.0 (item 2.4.3): 108,25 / 11,64, 115,92 / 12,46, 721,70 / 77,58 e 1.578,71 / 169,71.

Estes testes não renderizam: conferem o arquivo, e que o template não mudou desde que ele foi gerado
(`testdata/template.sha256`). Mudou o template: gere de novo os XML e grave o sha256 novo.

O XSD oficial exige ds:Signature, que o Reporter não escreve (schema/README.md); o arquivo é validado
contra uma cópia do XSD sem a assinatura. Sem xmllint no PATH a validação é pulada, salvo na CI (variável
CI), onde a falta do xmllint reprova o teste.

    python3 tools/test_dere_d2211.py
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import unittest
import xml.etree.ElementTree as ET
from decimal import ROUND_HALF_EVEN, Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "homologation"))

import homologate  # noqa: E402

DOC = Path(__file__).resolve().parent.parent / "br" / "rfb" / "dere-d2211"
DATA = DOC / "testdata"
NS = {"d": "http://www.dere.gov.br/schemas/evtOperFinanc/v1_0_0"}
CENT = Decimal("0.01")
ALIQUOTAS = Decimal("10.85")  # CBS 10,75 + IBS estadual 0,05 + IBS municipal 0,05 (MOD 4.2.5.5)


def dv(prefix: str) -> str:
    """O dígito verificador módulo 11 alfanumérico da chave (MOD Tabela 13), calculado de novo aqui."""
    total = sum((ord(c) - 48) * (2 + i % 8) for i, c in enumerate(reversed(prefix)))
    rest = total % 11
    return str(0 if rest < 2 else 11 - rest)


def base(gross: str, selic: str) -> Decimal:
    """Etapas 2 a 4 do MOD IV 2.4.3.2, sem ISS nem PIS/Cofins: (bruto - Selic) / 1,1085, meio para o par."""
    excess = max(Decimal(gross) - Decimal(selic), Decimal(0))
    return (excess / (1 + ALIQUOTAS / 100)).quantize(CENT, rounding=ROUND_HALF_EVEN)


def tax(value: Decimal, rate: str) -> Decimal:
    return (value * Decimal(rate) / 100).quantize(CENT, rounding=ROUND_HALF_EVEN)


class ChaveDeAgrupamento(unittest.TestCase):
    def test_o_exemplo_do_manual(self) -> None:
        # MOD Tabela 13: a chave de 50 posições termina em 2.
        self.assertEqual("2", dv("00123456BR100000012345678000195421020270401070001"))

    def test_o_exemplo_alfanumerico_do_leiaute(self) -> None:
        self.assertEqual("2", dv("1C345G7ZBR1000000" + "1G01J3A5000191102020260501050001"))


class ExemplosDoManual(unittest.TestCase):
    def test_a_base_e_os_tributos_dos_quatro_exemplos(self) -> None:
        # (juros e encargos recebidos, Selic do período, vBCApur, CBS, IBS estadual)
        for gross, selic, want_base, want_cbs, want_ibs in (
            ("300.00", "180.00", "108.25", "11.64", "0.05"),
            ("295.00", "166.50", "115.92", "12.46", "0.06"),
            ("3000.00", "2200.00", "721.70", "77.58", "0.36"),
            ("2700.00", "950.00", "1578.71", "169.71", "0.79"),
        ):
            got = base(gross, selic)
            self.assertEqual(Decimal(want_base), got)
            self.assertEqual(Decimal(want_cbs), tax(got, "10.75"))
            self.assertEqual(Decimal(want_ibs), tax(got, "0.05"))


class FixtureDoLender(unittest.TestCase):
    def test_a_base_e_os_tributos_das_linhas_que_o_lender_fixa(self) -> None:
        # lender-reporting-dataset-v1-dere-d2211-receipt.json: (gross, selicAmount, vBcApur, vIbsMun, vCbs)
        for gross, selic, want_base, want_ibs, want_cbs in (
            ("2500.00", "1168.12", "1201.52", "0.60", "129.16"),
            ("3000.00", "0", "2706.36", "1.35", "290.93"),  # a TAC não leva Selic
        ):
            got = base(gross, selic)
            self.assertEqual(Decimal(want_base), got)
            self.assertEqual(Decimal(want_ibs), tax(got, "0.05"))
            self.assertEqual(Decimal(want_cbs), tax(got, "10.75"))


class Arquivos(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.fixtures = sorted(DATA.glob("*.rows.json"))

    def test_ha_os_cinco_arquivos(self) -> None:
        self.assertEqual(5, len(self.fixtures))
        for rows in self.fixtures:
            self.assertTrue(rows.with_name(rows.name.replace(".rows.json", ".xml")).exists(), rows.name)

    def test_o_template_e_o_de_quando_os_arquivos_foram_gerados(self) -> None:
        pinned = (DATA / "template.sha256").read_text().strip()
        self.assertEqual(
            pinned,
            hashlib.sha256((DOC / "template.tpl").read_bytes()).hexdigest(),
            "o template mudou: gere de novo os XML de testdata e grave o sha256 novo em template.sha256",
        )

    @unittest.skipUnless(shutil.which("xmllint") or os.environ.get("CI"), "sem xmllint no PATH")
    def test_o_xsd_oficial_aceita_o_arquivo_sem_a_assinatura(self) -> None:
        schema = homologate.relaxed_schema(str(DOC / "schema" / "evtOperFinanc-v1_0_0.xsd"))
        for rows in self.fixtures:
            xml = rows.with_name(rows.name.replace(".rows.json", ".xml"))
            run = subprocess.run(["xmllint", "--noout", "--schema", schema, str(xml)], capture_output=True, text=True)
            self.assertEqual(0, run.returncode, f"{xml.name}: {run.stderr}")

    def test_o_arquivo_diz_o_que_as_linhas_dizem(self) -> None:
        for rows in self.fixtures:
            with self.subTest(rows.name):
                self.check(json.loads(rows.read_text()), ET.parse(rows.with_name(rows.name.replace(".rows.json", ".xml"))))

    def check(self, fx: dict, tree: ET.ElementTree) -> None:
        event = tree.getroot().find("d:evtOperFinanc", NS)
        text = lambda path: event.findtext(path, namespaces=NS)  # noqa: E731
        adq = fx["rows"]["adquirente"][0]
        root = fx["institution_cnpj"][:8]

        # id (MS1050): DeRE + 2211 + 1 + raiz em 14 posições (o template) + AAAAMMDDHHMMSS + sequência (o gerador).
        self.assertRegex(event.get("id"), rf"^DeRE22111{'0' * 6}{root}[0-9]{{14}}[0-9]{{5}}$")
        self.assertEqual(42, len(event.get("id")))
        self.assertEqual("11", text("d:ideEvento/d:finEvt"))
        self.assertEqual(root, text("d:ideContrib/d:nrInsc"))
        self.assertEqual(fx["params"]["perApur"], text("d:idePeriodo/d:perApur"))
        self.assertEqual(fx["params"]["subPer"], text("d:idePeriodo/d:subPer"))
        self.assertEqual(adq["cod_bc"], text("d:infoOper/d:gOper/d:codBC"))

        info = "d:infoOper/d:gOper/d:idePartes/d:infoAdq/"
        self.assertEqual(adq["document"], text(info + ("d:CPF" if adq["tp_insc_adq"] == "2" else "d:CNPJ")))

        details = event.findall("d:infoOper/d:gOper/d:dadosOper/d:detOper", NS)
        received = fx["rows"]["detOper"]
        self.assertEqual(len(received), len(details))

        # chAgrup (MOD Tabela 13), com D1 e D2 os dias reais do primeiro e do último recebimento.
        days = [row["dh_oper"][8:10] for row in received]
        ch = text("d:infoOper/d:gOper/d:chAgrup")
        want = (root + "BR" + adq["tp_insc_adq"] + adq["document"].rjust(20, "0") + adq["cod_bc"]
                + fx["params"]["perApur"].replace("-", "") + days[0] + days[-1] + "0001")
        self.assertEqual(want + dv(want), ch)
        self.assertEqual(50, len(ch))

        for index, (detail, row) in enumerate(zip(details, received), start=1):
            self.assertEqual(f"{index:03d}", detail.get("seq"))
            self.assertEqual(row["dh_oper"], detail.findtext("d:dhOper", namespaces=NS))
            self.assertEqual("0", detail.findtext("d:qualifOper/d:indMoedaEstr", namespaces=NS))
            value = detail.findtext("d:gBC/d:vBCApur", namespaces=NS)
            self.assertEqual(row["v_bc_apur"], value)
            gt = "d:gTributos/d:"
            self.assertEqual(value, detail.findtext(gt + "vBCTrib", namespaces=NS))  # MS1186
            for tag, rate, amount in (("IBSMun", "p_ibs_mun", "v_ibs_mun"), ("IBSUF", "p_ibs_uf", "v_ibs_uf"), ("CBS", "p_cbs", "v_cbs")):
                self.assertEqual(f"{Decimal(row[rate]):.6f}", detail.findtext(f"{gt}p{tag}Trib", namespaces=NS))
                shown = detail.findtext(f"{gt}v{tag}Trib", namespaces=NS)
                self.assertEqual(row[amount], shown)
                self.assertEqual(tax(Decimal(value), row[rate]), Decimal(shown))  # MS1187 a MS1189
        self.assertEqual(sorted(r["dh_oper"] for r in received), [r["dh_oper"] for r in received])


if __name__ == "__main__":
    unittest.main(verbosity=1)
