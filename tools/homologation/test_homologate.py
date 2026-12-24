#!/usr/bin/env python3
# Copyright (c) 2026 Lerian Studio Ltd.
# Use of this source code is governed by the Elastic License 2.0
# that can be found in the LICENSE file.
"""How homologate.py puts an entry's binding on a subscription, and which path an
e-Financeira event entry takes (an original to look up, or a document without a
remittance that is just generated), against a fake Reporter: no Midaz and no
Reporter are needed.

    python3 tools/homologation/test_homologate.py
"""

from __future__ import annotations

import contextlib
import copy
import datetime
from decimal import Decimal
import csv
import io
import json
import os
import pathlib
import shutil
import sys
import tempfile
import threading
import types
import unittest
import zipfile
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
# The catalog whose documents and Receita XSDs the tests read: this checkout, or
# another one (a branch carrying documents this one does not have yet).
CATALOG = Path(os.environ.get("HOMOLOGATION_CATALOG") or ROOT)
sys.path.insert(0, str(HERE))

import homologate  # noqa: E402
import efinanceira_mov  # noqa: E402

DOCUMENT = "br.rfb.efinanceira-cad-declarante"
SUBSCRIPTION = "sub-1"
REFERENCE = (ROOT / "br" / "rfb" / "efinanceira-cad-declarante" / "binding.example.yaml").read_text(encoding="utf-8")
FILLS = json.loads((HERE / "scenario" / "j-efinanceira-completo.json").read_text(encoding="utf-8"))["fills"][DOCUMENT]
APOSTROPHE = {"declarante.nome": {"from": "constant", "value": "Declarante D'Oeste e-Financeira S.A."}}


class FakeReporter:
    """Holds one binding per subscription and answers GET/PUT on it."""

    def __init__(self, bindings):
        self.bindings = {k: v.encode("utf-8") for k, v in bindings.items()}

    def raw(self, method, path, body=None, headers=None, ok=(200, 201)):
        subscription = path.split("/")[4]
        if method == "PUT":
            self.bindings[subscription] = body
        return 200, {"ETag": "x"}, self.bindings[subscription]

    def binding(self, subscription=SUBSCRIPTION):
        return self.bindings[subscription].decode("utf-8")


class EntryBinding(unittest.TestCase):
    def test_a_replacement_does_not_leak_into_the_next_entry(self):
        rep = FakeReporter({SUBSCRIPTION: REFERENCE})
        bases = {}
        homologate.apply_filled_binding(rep, SUBSCRIPTION, None, FILLS, APOSTROPHE, bases)
        self.assertIn("D'Oeste", rep.binding())

        homologate.apply_filled_binding(rep, SUBSCRIPTION, None, FILLS, None, bases)
        self.assertNotIn("D'Oeste", rep.binding(), "the previous entry's nome stayed on the subscription")
        self.assertEqual(rep.binding(), homologate.fill_binding(REFERENCE, FILLS))

    def test_the_run_puts_back_the_binding_it_found(self):
        rep = FakeReporter({SUBSCRIPTION: REFERENCE})
        bases = {}
        homologate.apply_filled_binding(rep, SUBSCRIPTION, None, FILLS, APOSTROPHE, bases)
        with contextlib.redirect_stdout(io.StringIO()):
            homologate.restore_bindings(rep, bases)
        self.assertEqual(rep.binding(), REFERENCE)

    def test_a_restore_that_fails_does_not_stop_the_others(self):
        class Failing(FakeReporter):
            def raw(self, method, path, body=None, headers=None, ok=(200, 201)):
                if "/broken/" in path:
                    homologate.fail("PUT %s -> 500" % path)
                return super().raw(method, path, body, headers, ok)

        rep = Failing({"broken": "x\n", SUBSCRIPTION: "changed\n"})
        err, out = io.StringIO(), io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(out):
            homologate.restore_bindings(rep, {"broken": "a\n", SUBSCRIPTION: REFERENCE})
        self.assertIn("não voltou ao original", err.getvalue())
        self.assertEqual(rep.binding(), REFERENCE)

    def test_with_bindings_the_checkout_file_is_the_base(self):
        rep = FakeReporter({SUBSCRIPTION: "anything\n"})
        path = str(ROOT / "br" / "rfb" / "efinanceira-cad-declarante" / "binding.example.yaml")
        bases = {}
        homologate.apply_filled_binding(rep, SUBSCRIPTION, path, FILLS, None, bases)
        self.assertEqual(rep.binding(), homologate.fill_binding(REFERENCE, FILLS))

    def test_with_bindings_the_run_also_puts_back_the_binding_it_found(self):
        rep = FakeReporter({SUBSCRIPTION: "before the run\n"})
        path = str(ROOT / "br" / "rfb" / "efinanceira-cad-declarante" / "binding.example.yaml")
        bases = {}
        homologate.apply_filled_binding(rep, SUBSCRIPTION, path, FILLS, APOSTROPHE, bases)
        self.assertIn("D'Oeste", rep.binding())
        with contextlib.redirect_stdout(io.StringIO()):
            homologate.restore_bindings(rep, bases)
        self.assertEqual(rep.binding(), "before the run\n", "the last entry's replacement stayed on the subscription")


EXCLUSIONS = ("br.rfb.efinanceira-exclusao", "br.rfb.efinanceira-exclusao-efinanceira")


class EventDocuments(unittest.TestCase):
    def test_every_event_document_points_at_its_schema_and_template(self):
        missing = []
        for document_id, spec in homologate.EVENT_DOCUMENTS.items():
            folder = CATALOG / homologate.document_dir(document_id)
            if (folder / spec["schema"]).exists():
                schema = (folder / spec["schema"]).read_text(encoding="utf-8-sig")
                self.assertIn('targetNamespace="%s"' % spec["namespace"], schema, document_id)
            else:
                missing.append(str(folder / spec["schema"]))
            if (folder / "template.tpl").exists():
                template = (folder / "template.tpl").read_text(encoding="utf-8")
                self.assertIn('<eFinanceira xmlns="%s">' % spec["namespace"], template, document_id)
                self.assertIn("<%s id=" % spec["event"], template, document_id)
            else:
                missing.append(str(folder / "template.tpl"))
        if missing:
            self.skipTest("este checkout não tem %s (HOMOLOGATION_CATALOG aponta outro)" % ", ".join(missing))

    def test_an_exclusion_has_no_original(self):
        for document_id in EXCLUSIONS:
            self.assertNotIn("original", homologate.EVENT_DOCUMENTS[document_id])
            self.assertFalse(homologate.is_event_original(document_id, {"nrReciboEvento": "1-01-001-2026-1"}))
            self.assertFalse(homologate.is_event_original(document_id, {}))

    def test_the_registration_original_is_still_its_remittance(self):
        self.assertTrue(homologate.is_event_original(DOCUMENT, {"indRetificacao": "1"}))
        self.assertFalse(homologate.is_event_original(DOCUMENT, {"indRetificacao": "2", "nrRecibo": "1-01-001-2026-1"}))


ABERTURA = "br.rfb.efinanceira-abertura"
FECHAMENTO = "br.rfb.efinanceira-fechamento"
ABERTURA_REFERENCE = (ROOT / "br" / "rfb" / "efinanceira-abertura" / "binding.example.yaml").read_text(encoding="utf-8")
CONTACTS = [
    {"cpf": "52998224725", "nome": "Ana", "uf": "SP", "email": "ana@x.com.br"},
    {"cpf": "12312312387", "nome": "Bruno D'Ávila", "uf": "RJ", "email": "bruno@x.com.br"},
]


class RowsFill(unittest.TestCase):
    """A fill keyed by a set's name writes the rows the client types in the mapping."""

    def test_the_rows_replace_the_pending_set_in_order(self):
        import yaml

        text = homologate.fill_binding(ABERTURA_REFERENCE, {"respeFin": CONTACTS, "declarante.tpAmb": "2"})
        loaded = yaml.safe_load(text)
        respefin = loaded["datasets"]["respeFin"]
        self.assertEqual(respefin, {"rows": CONTACTS}, "the pendingReason must go: the engine refuses it beside rows")
        self.assertEqual(loaded["datasets"]["declarante"]["fields"]["tpAmb"]["value"], "2")
        # The other sets are untouched.
        self.assertEqual(loaded["datasets"]["represLegal"], yaml.safe_load(ABERTURA_REFERENCE)["datasets"]["represLegal"])

    def test_writing_the_rows_twice_gives_the_same_binding(self):
        once = homologate.fill_binding(ABERTURA_REFERENCE, {"respeFin": CONTACTS})
        self.assertEqual(homologate.fill_binding(once, {"respeFin": CONTACTS}), once)

    def test_block_rows_with_a_comment_inside_are_replaced_whole(self):
        import yaml

        block = (
            "  respeFin:\n"
            "    rows:\n"
            "      - cpf: \"11144477735\"\n"
            "        nome: Antigo\n"
            "    # a segunda pessoa, escrita depois\n"
            "      - cpf: \"39053344705\"\n"
            "        nome: Outro\n"
        )
        pending = ABERTURA_REFERENCE[ABERTURA_REFERENCE.index("  respeFin:\n"):ABERTURA_REFERENCE.index("\n\n", ABERTURA_REFERENCE.index("  respeFin:\n")) + 1]
        text = ABERTURA_REFERENCE.replace(pending, block)
        self.assertEqual(yaml.safe_load(text)["datasets"]["respeFin"]["rows"][1]["nome"], "Outro")
        filled = homologate.fill_binding(text, {"respeFin": CONTACTS})
        loaded = yaml.safe_load(filled)
        self.assertEqual(loaded["datasets"]["respeFin"], {"rows": CONTACTS},
                         "the old rows after the comment must go with the rows they belong to")
        self.assertNotIn("Antigo", filled)
        self.assertNotIn("Outro", filled)
        self.assertEqual(loaded["datasets"]["represLegal"], yaml.safe_load(ABERTURA_REFERENCE)["datasets"]["represLegal"])

    def test_row_keys_are_quoted(self):
        import yaml

        rows = [{"cpf": "52998224725", "nome: x": "Ana"}]
        loaded = yaml.safe_load(homologate.fill_binding(ABERTURA_REFERENCE, {"respeFin": rows}))
        self.assertEqual(loaded["datasets"]["respeFin"]["rows"], rows)

    def test_an_empty_or_malformed_list_stops_the_run(self):
        for rows in ([], [{}], ["52998224725"], {"cpf": "1"}):
            with self.subTest(rows=rows), self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                homologate.fill_binding(ABERTURA_REFERENCE, {"respeFin": rows})

    def test_a_value_nobody_writes_by_hand_stops_the_run(self):
        for value in (None, True, False, {"a": "b"}, ["x"]):
            with self.subTest(value=value), self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                homologate.fill_binding(ABERTURA_REFERENCE, {"respeFin": [{"cpf": "52998224725", "nome": value}]})

    def test_a_set_not_filled_by_rows_stops_the_run(self):
        for name in ("represLegal", "naoExiste"):
            with self.subTest(set=name), self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                homologate.fill_binding(ABERTURA_REFERENCE, {name: CONTACTS})


class ApprovedOriginal(unittest.TestCase):
    """Which approved original stands for an entry: same declarant and, for a
    document with a filing period, the same period; never one marked excluded."""

    def lookup(self, document_id, parameters, reports):
        rep = mock.Mock()
        rep.items.return_value = reports
        return homologate.approved_event_original(rep, document_id, "EF9J2K7A000114", parameters)

    @staticmethod
    def report(ident, semestre=None, **extra):
        out = {"id": ident, "status": "Final", "remittance": "original",
               "institution": {"cnpj": "EF9J2K7A000114"}, "parameters": {"indRetificacao": "1"}}
        if semestre:
            out["parameters"]["semestre"] = semestre
        out.update(extra)
        return out

    def test_the_opening_is_found_by_its_semester(self):
        reports = [self.report("dez", "2026-12"), self.report("jun", "2026-06")]
        self.assertEqual(self.lookup(ABERTURA, {"indRetificacao": "1", "semestre": "2026-06"}, reports)["id"], "jun")
        self.assertIsNone(self.lookup(ABERTURA, {"indRetificacao": "1", "semestre": "2027-06"}, reports))

    def test_a_report_marked_excluded_is_not_the_original(self):
        reports = [self.report("old", "2026-06", excludedAt="2026-11-12T00:00:00Z"), self.report("new", "2026-06")]
        self.assertEqual(self.lookup(ABERTURA, {"indRetificacao": "1", "semestre": "2026-06"}, reports)["id"], "new")

    def test_an_entry_excluded_later_judges_the_original_an_earlier_run_left_excluded(self):
        reports = [self.report("new"), self.report("old", excludedAt="2026-11-12T00:00:00Z")]
        rep = mock.Mock()
        rep.items.return_value = reports
        got = homologate.approved_event_original(rep, DOCUMENT, "EF9J2K7A000114", {"indRetificacao": "1"}, excluded=True)
        self.assertEqual(got["id"], "old")
        rep.items.return_value = [self.report("only")]
        got = homologate.approved_event_original(rep, DOCUMENT, "EF9J2K7A000114", {"indRetificacao": "1"}, excluded=True)
        self.assertEqual(got["id"], "only", "not excluded yet: the standing one")

    def test_the_registration_has_one_original_per_declarant(self):
        reports = [self.report("cad")]
        self.assertEqual(self.lookup(DOCUMENT, {"indRetificacao": "1"}, reports)["id"], "cad")

    def test_the_opening_original_is_its_remittance(self):
        self.assertTrue(homologate.is_event_original(ABERTURA, {"indRetificacao": "1", "semestre": "2026-06"}))
        self.assertFalse(homologate.is_event_original(ABERTURA, {"indRetificacao": "2", "semestre": "2026-06"}))

    def test_the_closing_is_found_by_its_semester_not_by_the_opening(self):
        reports = [self.report("dez", "2026-12"), self.report("jun", "2026-06")]
        self.assertEqual(self.lookup(FECHAMENTO, {"indRetificacao": "1", "semestre": "2026-12"}, reports)["id"], "dez")
        self.assertIsNone(self.lookup(FECHAMENTO, {"indRetificacao": "1", "semestre": "2027-06"}, reports))
        self.assertTrue(homologate.is_event_original(FECHAMENTO, {"indRetificacao": "1", "semestre": "2026-06"}))
        self.assertFalse(homologate.is_event_original(FECHAMENTO, {"indRetificacao": "2", "semestre": "2026-06"}))

    def test_every_event_document_mirrors_its_contract_filing(self):
        """`original` and `period` are the contract's filing.remittance and
        filing.period: a mismatch would judge another period's approved original."""
        import yaml

        missing = []
        for document_id, spec in homologate.EVENT_DOCUMENTS.items():
            path = CATALOG / homologate.document_dir(document_id) / "contract.yaml"
            if not path.exists():
                missing.append(str(path))
                continue
            with self.subTest(document=document_id):
                contract = yaml.safe_load(path.read_text(encoding="utf-8"))
                filing = contract.get("filing") or {}
                remittance = filing.get("remittance")
                if remittance is None:
                    self.assertNotIn("original", spec)
                else:
                    self.assertEqual(spec.get("original"), (remittance["parameter"], remittance["original"]))
                    self.assertEqual(tuple(spec.get("period") or ()), tuple(filing.get("period") or ()))
                self.assertEqual(bool(spec.get("split")), bool(filing.get("splitBy")))
                # `closed` is the period parameter's own `closed: true`: without it an
                # open period would be generated and judged, and fail as a refusal.
                period = (filing.get("period") or [None])[0]
                declared = {p["name"]: p for p in contract.get("parameters") or []}
                self.assertEqual(bool(spec.get("closed")), bool((declared.get(period) or {}).get("closed")))
        if missing:
            self.skipTest("este checkout não tem %s (HOMOLOGATION_CATALOG aponta outro)" % ", ".join(missing))


class OpenPeriod(unittest.TestCase):
    """A `closed` period still open is an expected refusal; the same entry is judged once it closes."""

    BRASILIA = __import__("zoneinfo").ZoneInfo("America/Sao_Paulo")

    def at(self, *moment):
        import datetime
        return datetime.datetime(*moment, tzinfo=self.BRASILIA)

    def test_the_closing_of_a_semester_still_open_expects_has_not_closed(self):
        doc = {"documentId": FECHAMENTO, "label": "x", "parameters": {"semestre": "2026-12", "indRetificacao": "1"}}
        pending = homologate.open_period_refusal(FECHAMENTO, doc, self.at(2026, 12, 31, 23, 59))
        self.assertEqual(pending["refused"], {"status": 400, "code": "RPT-0140", "detailContains": ["has not closed"]})
        self.assertEqual(pending["parameters"], doc["parameters"])
        self.assertNotIn("refused", doc, "the gabarito entry itself is left as written")
        self.assertIsNone(homologate.open_period_refusal(FECHAMENTO, doc, self.at(2027, 1, 1, 0, 0)))

    def test_the_opening_is_generated_before_its_semester_ends(self):
        doc = {"documentId": ABERTURA, "label": "x", "parameters": {"semestre": "2026-12", "indRetificacao": "1"}}
        self.assertIsNone(homologate.open_period_refusal(ABERTURA, doc, self.at(2026, 8, 1, 0, 0)))

    def test_the_movement_of_the_current_month_expects_has_not_closed(self):
        doc = {"documentId": "br.rfb.efinanceira-mov-op-fin", "label": "x",
               "parameters": {"anoMesCaixa": "2026-12", "indRetificacao": "1"}}
        self.assertIsNotNone(homologate.open_period_refusal(doc["documentId"], doc, self.at(2026, 12, 7, 12, 0)))
        self.assertIsNone(homologate.open_period_refusal(doc["documentId"], doc, self.at(2027, 1, 1, 0, 0)))


class EventRun(unittest.TestCase):
    """run_event against stubs: which path an entry takes, not what the file says."""

    def run_entry(self, document_id, doc, final=None, earlier=None, report=None, answer=None):
        """Runs one entry; `earlier` pre-seeds the reports remembered by the run,
        `report` is what GET /v1/reports/<id> answers and `answer` what the
        generation request answers (for a refused entry)."""
        rep = mock.Mock()
        rep.get.return_value = (200, report if report is not None else {"status": "Draft", "openGaps": []})
        rep.raw.return_value = (200, {}, b"<?xml version='1.0'?><x/>")
        rep.call.return_value = answer or (500, {})
        lg = types.SimpleNamespace(sc={"organization": {"legalDocument": "EF9J2K7A000114"}})
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        args = types.SimpleNamespace(bindings=None, catalog=str(ROOT), out=folder.name)
        run = {"subscriptions": {document_id: "sub-1"}, "ids": [], "bases": {}, "reports": dict(earlier or {})}
        out = io.StringIO()
        with mock.patch.object(homologate, "apply_filled_binding", return_value="inalterado"), \
                mock.patch.object(homologate, "approved_event_original", return_value=final) as lookup, \
                mock.patch.object(homologate, "request_report", return_value=("rep-1", {"status": "Draft"})) as request, \
                mock.patch.object(homologate, "judge_event", return_value=([], 7)), \
                mock.patch.object(homologate, "approve", return_value="Final") as approve, \
                contextlib.redirect_stdout(out):
            failures = homologate.run_event(rep, lg, args, doc, "inst-1", run)
        self.stdout = out.getvalue()
        return failures, lookup, request, approve, run

    def test_an_exclusion_marked_approve_is_generated_and_never_looked_up_as_an_original(self):
        for document_id in EXCLUSIONS:
            doc = {"documentId": document_id, "label": "x", "approve": True,
                   "parameters": {"nrReciboEvento": "1-01-001-2026-1"}, "elements": {}}
            failures, lookup, request, approve, _ = self.run_entry(document_id, doc, final={"id": "old"})
            self.assertEqual(failures, 0)
            lookup.assert_not_called()
            request.assert_called_once()
            approve.assert_called_once()

    def test_an_exclusion_marked_once_judges_the_approved_one_in_place(self):
        doc = {"documentId": EXCLUSIONS[0], "label": "digitada", "approve": True, "once": True,
               "parameters": {"nrReciboEvento": "1-01-001-2026-1"}, "elements": {}}
        with mock.patch.object(homologate, "approved_event_filing", return_value={"id": "old", "status": "Final"}) as found:
            failures, lookup, request, approve, _ = self.run_entry(EXCLUSIONS[0], doc)
        self.assertEqual(failures, 0, self.stdout)
        found.assert_called_once()
        lookup.assert_not_called()
        request.assert_not_called()
        approve.assert_not_called()

    def test_the_approved_typed_exclusion_is_found_by_its_parameters_not_one_filed_from_a_report(self):
        rep = mock.Mock()
        base = {"status": "Final", "documentId": EXCLUSIONS[0], "institution": {"cnpj": "EF9J2K7A000114"},
                "parameters": {"nrReciboEvento": "1-01-001-2026-1"}}
        rep.items.return_value = [dict(base, id="from-report", excludes={"reportId": "x"}),
                                  dict(base, id="refused", regulatorResult={"status": "refused"}),
                                  dict(base, id="typed")]
        got = homologate.approved_event_filing(rep, EXCLUSIONS[0], "EF9J2K7A000114", {"nrReciboEvento": "1-01-001-2026-1"})
        self.assertEqual(got["id"], "typed")

    def test_a_closing_of_an_open_semester_is_refused_and_never_generated(self):
        doc = {"documentId": FECHAMENTO, "label": "aberto", "approve": True,
               "parameters": {"semestre": "2999-12", "indRetificacao": "1"}, "elements": {}}
        answer = (400, {"code": "RPT-0140", "detail": "parameter semestre names a period that has not closed"})
        failures, lookup, request, approve, _ = self.run_entry(FECHAMENTO, doc, answer=answer)
        self.assertEqual(failures, 0, self.stdout)
        self.assertIn("recusa esperada", self.stdout)
        lookup.assert_not_called()
        request.assert_not_called()
        approve.assert_not_called()

    def test_the_registration_original_still_judges_the_approved_one(self):
        doc = {"documentId": DOCUMENT, "label": "original", "approve": True,
               "parameters": {"indRetificacao": "1"}, "elements": {}}
        failures, lookup, request, approve, _ = self.run_entry(DOCUMENT, doc, final={"id": "old", "status": "Final"})
        self.assertEqual(failures, 0)
        lookup.assert_called_once()
        request.assert_not_called()
        approve.assert_not_called()

    def test_an_entry_is_remembered_by_its_document_and_label(self):
        doc = {"documentId": EXCLUSIONS[0], "label": "primeira",
               "parameters": {"nrReciboEvento": "1-01-001-2026-1"}, "elements": {}}
        _, _, _, _, run = self.run_entry(EXCLUSIONS[0], doc)
        self.assertEqual(run["reports"], {(EXCLUSIONS[0], "primeira"): "rep-1"})

    def superseding(self, superseded_by):
        doc = {"documentId": EXCLUSIONS[0], "label": "segunda", "supersedes": "primeira",
               "parameters": {"nrReciboEvento": "1-01-001-2026-1"}, "elements": {}}
        return self.run_entry(EXCLUSIONS[0], doc, earlier={(EXCLUSIONS[0], "primeira"): "rep-0"},
                              report={"status": "Draft", "openGaps": [], "supersededBy": superseded_by})

    def test_supersedes_fails_when_the_earlier_draft_names_another_report(self):
        failures, _, _, _, _ = self.superseding("rep-other")
        self.assertEqual(failures, 1)
        self.assertIn("supersededBy rep-other, esperado rep-1", self.stdout)

    def test_supersedes_passes_when_the_earlier_draft_names_the_new_report(self):
        failures, _, _, _, run = self.superseding("rep-1")
        self.assertEqual(failures, 0, self.stdout)
        self.assertEqual(run["reports"][(EXCLUSIONS[0], "segunda")], "rep-1")

    def test_a_refused_entry_prints_its_own_event_name(self):
        doc = {"documentId": EXCLUSIONS[0], "label": "recusa", "parameters": {"nrReciboEvento": "x"},
               "refused": {"status": 400, "code": "RPT-0140", "detailContains": ["nrReciboEvento"]}}
        failures, _, request, _, _ = self.run_entry(EXCLUSIONS[0], doc,
                                                    answer=(400, {"code": "RPT-0140", "detail": "nrReciboEvento: formato"}))
        self.assertEqual(failures, 0, self.stdout)
        request.assert_not_called()
        self.assertRegex(self.stdout, r"^OK\s+evtExclusao\s+recusa\s")
        self.assertNotIn("evtCadDeclarante", self.stdout)


class EventEntries(unittest.TestCase):
    """check_event_entries: what makes the gabarito's event entries ambiguous."""

    def refuses(self, documents):
        err = io.StringIO()
        with contextlib.redirect_stderr(err), self.assertRaises(SystemExit):
            homologate.check_event_entries(documents)
        return err.getvalue()

    def entry(self, document_id, label, supersedes=None):
        doc = {"documentId": document_id, "label": label, "parameters": {}}
        if supersedes:
            doc["supersedes"] = supersedes
        return doc

    def test_a_repeated_label_stops_the_run(self):
        said = self.refuses([self.entry(EXCLUSIONS[0], "a"), self.entry(EXCLUSIONS[1], "a")])
        self.assertIn("repete o label 'a'", said)

    def test_supersedes_of_another_document_stops_the_run(self):
        said = self.refuses([self.entry(EXCLUSIONS[0], "a"), self.entry(EXCLUSIONS[1], "b", supersedes="a")])
        self.assertIn("de outro documento", said)

    def test_supersedes_of_an_entry_not_listed_before_stops_the_run(self):
        said = self.refuses([self.entry(EXCLUSIONS[0], "b", supersedes="a"), self.entry(EXCLUSIONS[0], "a")])
        self.assertIn("listada antes", said)

    def test_supersedes_of_a_refused_or_errored_entry_stops_the_run(self):
        for outcome in ("refused", "errored"):
            with self.subTest(outcome=outcome):
                earlier = self.entry(EXCLUSIONS[0], "a")
                earlier[outcome] = True
                said = self.refuses([earlier, self.entry(EXCLUSIONS[0], "b", supersedes="a")])
                self.assertIn("marcada %s" % outcome, said)

    def test_run_reports_checks_the_entries_before_generating(self):
        documents = [self.entry(EXCLUSIONS[0], "a"), self.entry(EXCLUSIONS[1], "a")]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "gabarito.json"
            path.write_text(json.dumps({"documents": documents}), encoding="utf-8")
            args = types.SimpleNamespace(expected=str(path), reporter="http://reporter.invalid")
            err = io.StringIO()
            with mock.patch.object(homologate, "Reporter") as reporter, \
                    mock.patch.object(homologate, "ensure_institution") as institution, \
                    mock.patch.object(homologate, "run_event") as event, \
                    mock.patch.object(homologate, "generate") as generate, \
                    contextlib.redirect_stderr(err), self.assertRaises(SystemExit):
                homologate.run_reports(mock.Mock(), args)
        self.assertIn("repete o label 'a'", err.getvalue())
        for called in (reporter, institution, event, generate):
            called.assert_not_called()

    def test_excluded_by_must_name_a_later_exclusion_of_the_entry(self):
        original = {"documentId": DOCUMENT, "label": "cad", "parameters": {"indRetificacao": "1"}, "approve": True,
                    "excludedBy": "exc"}
        exclusion = {"action": "exclusion", "documentId": EXCLUSIONS[0], "label": "exc", "of": "cad"}
        homologate.check_event_entries([original, exclusion])
        for documents in ([original], [exclusion, original],
                          [original, dict(exclusion, of="outra")]):
            with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                homologate.check_event_entries(documents)

    def test_supersedes_within_the_same_document_passes(self):
        homologate.check_event_entries([self.entry(EXCLUSIONS[0], "a"), {"document": "4111"},
                                        self.entry(EXCLUSIONS[0], "b", supersedes="a")])

    def test_every_gabarito_has_unique_labels(self):
        for path in sorted((HERE / "expected").glob("*.json")):
            documents = json.loads(path.read_text(encoding="utf-8"))["documents"]
            labels = [d["label"] for d in documents if "label" in d]
            self.assertEqual(len(labels), len(set(labels)), path.name)
            homologate.check_event_entries(documents)


class Superseded(unittest.TestCase):
    def rep(self, answer):
        rep = mock.Mock()
        rep.get.return_value = (200, answer)
        return rep

    def run_with(self, reports):
        return {"reports": {(EXCLUSIONS[0], label): report for label, report in reports.items()}}

    def test_the_earlier_draft_names_the_newer_one(self):
        rep = self.rep({"status": "Draft", "supersededBy": "rep-2"})
        self.assertEqual(homologate.superseded_problems(rep, self.run_with({"a": "rep-1"}), EXCLUSIONS[0], "a", "rep-2"), [])
        rep.get.assert_called_once_with("/v1/reports/rep-1")

    def test_an_earlier_draft_not_superseded_fails(self):
        problems = homologate.superseded_problems(self.rep({"status": "Draft"}), self.run_with({"a": "rep-1"}),
                                                  EXCLUSIONS[0], "a", "rep-2")
        self.assertEqual(len(problems), 1)
        self.assertIn("supersededBy None", problems[0])

    def test_an_earlier_report_that_left_draft_fails(self):
        problems = homologate.superseded_problems(self.rep({"status": "Final", "supersededBy": "rep-2"}),
                                                  self.run_with({"a": "rep-1"}), EXCLUSIONS[0], "a", "rep-2")
        self.assertEqual(len(problems), 1)
        self.assertIn("ficou em Final", problems[0])

    def test_a_label_not_generated_before_fails(self):
        problems = homologate.superseded_problems(self.rep({}), self.run_with({}), EXCLUSIONS[0], "a", "rep-2")
        self.assertIn("não foi gerada antes", problems[0])

    def test_the_same_label_of_another_document_is_not_the_earlier_entry(self):
        run = {"reports": {(EXCLUSIONS[1], "a"): "rep-1"}}
        problems = homologate.superseded_problems(self.rep({}), run, EXCLUSIONS[0], "a", "rep-2")
        self.assertIn("não foi gerada antes", problems[0])


ORG, LEDGER = "org-1", "led-1"
V1 = "/v1/organizations/%s/ledgers/%s" % (ORG, LEDGER)
V2O = "/v2/organizations/%s" % ORG
V2 = "%s/ledgers/%s" % (V2O, LEDGER)


class FakeMidaz:
    """The CRM, account, transaction and close routes the MovOpFin setup calls, in memory."""

    def __init__(self):
        self.holders, self.accounts, self.instruments, self.balances = {}, {}, {}, {}
        self.deleted_instruments = []
        self.refuse_instrument_create = False
        self.instrument_error = None  # an account POST answers 201 with this block and no instrument
        self.posts, self.bodies = [], []
        self.seq = 0

    def new_id(self, prefix):
        self.seq += 1
        return "%s-%d" % (prefix, self.seq)

    def call(self, method, path, body=None, idempotency=None, ok=(200, 201), headers=None):
        status, payload = self.answer(method, path, body)
        if method == "POST":
            self.posts.append(path)
            self.bodies.append((path, body))
        if status not in ok:
            homologate.fail("%s %s -> %d" % (method, path, status))
        return status, payload

    def get(self, path, ok=(200,)):
        return self.call("GET", path, ok=ok)

    def items(self, path):
        return self.get(path)[1]["items"]

    def answer(self, method, path, body):
        route, _, query = path.partition("?")
        q = dict(x.split("=", 1) for x in query.split("&") if "=" in x)
        if route == V2O + "/holders" and method == "GET":
            return 200, {"items": [x for x in self.holders.values()
                                   if x["externalId"] == q.get("external_id") and not x.get("deletedAt")]}
        if route.startswith(V2O + "/holders/") and "/instruments/" in route and method == "DELETE":
            self.deleted_instruments.append(self.instruments.pop(
                next(k for k, v in self.instruments.items() if v["id"] == route.rsplit("/", 1)[1])))
            return 204, None
        if route.startswith(V2O + "/holders/") and route.endswith("/instruments") and method == "POST":
            if self.refuse_instrument_create:
                return 500, None
            self.instruments[body["accountId"]] = {"id": self.new_id("inst"), "accountId": body["accountId"],
                                                   "relatedParties": body.get("relatedParties"),
                                                   "bankingDetails": body.get("bankingDetails"),
                                                   "regulatoryFields": body.get("regulatoryFields")}
            return 201, self.instruments[body["accountId"]]
        if route.startswith(V2O + "/holders/") and method == "DELETE":
            holder = self.holders.get(route.rsplit("/", 1)[1])
            if any(a.get("holderId") == holder["id"] and not a.get("deletedAt") for a in self.accounts.values()):
                return 422, None  # Midaz refuses a holder with a live account
            holder["deletedAt"] = "2026-11-25T16:00:00Z"
            return 204, None
        if route.startswith(V1 + "/accounts/") and method == "DELETE":
            account = self.accounts[route.rsplit("/", 1)[1]]
            if any(b.get("available") not in ("0", 0) for b in self.balances[account["id"]]):
                return 422, None  # Midaz refuses an account with funds (0124)
            account["deletedAt"] = "2026-11-25T16:00:00Z"
            return 204, None
        if route == V2O + "/holders" and method == "POST":
            # Midaz keeps one live holder per document (the index is partial on deleted_at).
            if any(x.get("document") == body.get("document") and not x.get("deletedAt")
                   for x in self.holders.values()):
                return 409, None
            holder = dict(body, id=self.new_id("holder"))
            self.holders[holder["id"]] = holder
            return 201, holder
        if route.startswith(V2O + "/holders/") and method == "GET":
            holder = self.holders.get(route.rsplit("/", 1)[1])
            if holder and holder.get("deletedAt") and q.get("include_deleted") != "true":
                holder = None
            return (200, holder) if holder else (404, None)
        if route.startswith(V2 + "/holders/") and route.endswith("/accounts"):
            holder = route.split("/")[-2]
            account = {"id": self.new_id("acc"), "alias": body["alias"], "holderId": holder}
            self.accounts[account["id"]] = account
            self.balances[account["id"]] = [{"key": "default", "available": "0", "onHold": "0"}]
            self.instruments[account["id"]] = {"id": self.new_id("inst"), "accountId": account["id"],
                                               "relatedParties": body.get("relatedParties"),
                                               "regulatoryFields": body.get("regulatoryFields")}
            if self.instrument_error:
                del self.instruments[account["id"]]
                return 201, {"account": account, "instrumentError": self.instrument_error}
            return 201, {"account": account, "instrument": self.instruments[account["id"]]}
        if route == V2O + "/instruments":
            found = self.instruments.get(q.get("account_id"))
            return 200, {"items": [found] if found else []}
        if route.startswith(V1 + "/accounts/") and route.endswith("/balances"):
            return 200, {"items": self.balances[route.split("/")[-2]]}
        if route.startswith(V1 + "/accounts/") and method == "GET":
            account = self.accounts[route.rsplit("/", 1)[1]]
            return (404, None) if account.get("deletedAt") else (200, account)
        if route.startswith(V2 + "/accounts/") and method == "GET":
            return 200, self.accounts[route.rsplit("/", 1)[1]]
        if route == V1 + "/accounts" and method == "GET":
            # The v1 listing does not carry holderId.
            return 200, {"items": [{k: v for k, v in x.items() if k != "holderId"} for x in self.accounts.values()
                                   if not x.get("deletedAt")]}
        if route.startswith(V2 + "/accounts/") and route.endswith("/close"):
            self.accounts[route.split("/")[-2]]["closedAt"] = "2026-11-25T15:00:00Z"
            return 204, None
        if route.startswith(V1 + "/transactions/") and route.split("/")[-1] in ("commit", "cancel", "revert"):
            kind, origin = route.split("/")[-1], route.split("/")[-2]
            return 201, {"id": self.new_id("tx") if kind == "revert" else origin}
        return 404, None


def crm_scenario(**over):
    sc = {
        "organization": {"legalName": "Org", "legalDocument": "31415926000171"},
        "ledger": "Razão",
        "holders": [{"key": "ana", "type": "NATURAL_PERSON", "document": "31415926590", "name": "Ana"},
                    {"key": "acme", "type": "LEGAL_PERSON", "document": "27182818000129", "name": "Acme Ltda"}],
        "accounts": [
            {"alias": "@ana", "holder": "ana", "type": "passivo", "code": "4111000005", "name": "Ana",
             "accountType": "DEPOSIT", "bankingDetails": {"branch": "0001", "account": "1001"},
             "relatedParties": [{"document": "31415926590", "name": "Ana", "role": "PRIMARY_HOLDER",
                                 "startDate": "2026-01-01"}]},
            {"alias": "@acme", "holder": "acme", "type": "passivo", "code": "4111000005", "name": "Acme",
             "accountType": "PAYMENT",
             "relatedParties": [{"document": "27182818205", "name": "Rep", "role": "LEGAL_REPRESENTATIVE",
                                 "startDate": "2026-01-01"}]},
            {"alias": "@caixa", "type": "ativo", "code": "1110000009", "name": "Caixa"},
        ],
        "transactions": [],
    }
    sc.update(over)
    return sc


class MovOpFinSetup(unittest.TestCase):
    """efinanceira_mov against a fake Midaz: what it creates, and that a re-run creates nothing."""

    def setUp(self):
        self.real_save_state = homologate.save_state
        patcher = mock.patch.object(homologate, "save_state")
        patcher.start()
        self.addCleanup(patcher.stop)
        self.out = io.StringIO()
        redirect = contextlib.redirect_stdout(self.out)
        redirect.__enter__()
        self.addCleanup(redirect.__exit__, None, None, None)

    def ledger(self, midaz, sc, state=None):
        lg = homologate.Ledger(midaz, sc, {} if state is None else state)
        lg.org, lg.ledger = ORG, LEDGER
        return lg

    def stopped(self, fn, *args):
        err = io.StringIO()
        with contextlib.redirect_stderr(err), self.assertRaises(SystemExit):
            fn(*args)
        return err.getvalue()

    def test_a_second_run_creates_nothing(self):
        midaz, sc, state = FakeMidaz(), crm_scenario(close=["@ana"]), {}
        for _ in range(2):
            crm = efinanceira_mov.Crm(self.ledger(midaz, sc, state))
            crm.ensure_holders()
            crm.ensure_holder_accounts()
            crm.close_accounts()
            crm.check_holders()
            crm.check_holder_accounts()
            if _ == 0:
                first = list(midaz.posts)
        self.assertEqual(midaz.posts, first, "the second run posted again")
        self.assertEqual(len([p for p in first if p.endswith("/holders")]), 2)
        self.assertEqual(len([p for p in first if p.endswith("/accounts")]), 2)
        self.assertEqual(len([p for p in first if p.endswith("/close")]), 1)
        self.assertEqual(set(state["holderAccounts"]), {"@ana", "@acme"})
        acme = state["holders"]["acme"]["id"]
        self.assertEqual(state["holderAccounts"]["@acme"]["holder"], acme)
        self.assertIn("runDate", state["closed"]["@ana"])

    def test_an_account_without_linked_persons_sends_no_parties_key(self):
        midaz = FakeMidaz()
        sc = crm_scenario()
        del sc["accounts"][1]["relatedParties"]
        crm = efinanceira_mov.Crm(self.ledger(midaz, sc))
        crm.ensure_holders()
        crm.ensure_holder_accounts()
        bodies = {b["alias"]: b for p, b in midaz.bodies if p.endswith("/accounts")}
        # Midaz v4.6.0 refuses "relatedParties": [] as an unexpected field (0053).
        self.assertNotIn("relatedParties", bodies["@acme"])
        self.assertEqual(len(bodies["@ana"]["relatedParties"]), 1)

    def test_holders_are_found_again_by_external_id(self):
        midaz, sc = FakeMidaz(), crm_scenario()
        efinanceira_mov.Crm(self.ledger(midaz, sc)).ensure_holders()
        state = {}
        efinanceira_mov.Crm(self.ledger(midaz, sc, state)).ensure_holders()
        self.assertEqual(len(midaz.holders), 2, "a lost state created the holders again")
        self.assertEqual(len(state["holders"]), 2)

    def test_a_close_with_balance_stops_naming_the_account(self):
        midaz, sc = FakeMidaz(), crm_scenario(close=["@ana"])
        crm = efinanceira_mov.Crm(self.ledger(midaz, sc))
        crm.ensure_holders()
        crm.ensure_holder_accounts()
        account = crm.state["holderAccounts"]["@ana"]["id"]
        midaz.balances[account] = [{"key": "default", "available": "12.50", "onHold": "0"}]
        err = self.stopped(crm.close_accounts)
        self.assertIn("@ana", err)
        self.assertIn("12.50", err)
        self.assertFalse([p for p in midaz.posts if p.endswith("/close")])

    def test_a_held_amount_also_stops_the_close(self):
        midaz, sc = FakeMidaz(), crm_scenario(close=["@ana"])
        crm = efinanceira_mov.Crm(self.ledger(midaz, sc))
        crm.ensure_holders()
        crm.ensure_holder_accounts()
        midaz.balances[crm.state["holderAccounts"]["@ana"]["id"]] = [{"key": "default", "available": "0", "onHold": "5"}]
        self.assertIn("retido 5", self.stopped(crm.close_accounts))

    def test_an_account_of_another_holder_stops(self):
        midaz, sc = FakeMidaz(), crm_scenario()
        crm = efinanceira_mov.Crm(self.ledger(midaz, sc))
        crm.ensure_holders()
        crm.ensure_holder_accounts()
        swapped = crm_scenario()
        swapped["accounts"][0]["holder"] = "acme"
        state = crm.state
        err = self.stopped(efinanceira_mov.Crm(self.ledger(midaz, swapped, state)).ensure_holder_accounts)
        self.assertIn("@ana", err)

    def test_the_instrument_must_carry_the_declared_parties(self):
        midaz, sc = FakeMidaz(), crm_scenario()
        crm = efinanceira_mov.Crm(self.ledger(midaz, sc))
        crm.ensure_holders()
        crm.ensure_holder_accounts()
        midaz.instruments[crm.state["holderAccounts"]["@acme"]["id"]]["relatedParties"] = []
        self.assertIn("@acme", self.stopped(crm.check_holder_accounts))

    def setup_without_instrument(self):
        midaz, sc, state = FakeMidaz(), crm_scenario(), {}
        crm = efinanceira_mov.Crm(self.ledger(midaz, sc, state))
        crm.ensure_holders()
        crm.ensure_holder_accounts()
        ana = state["holderAccounts"]["@ana"]["id"]
        # Midaz committed the account and dropped its instrument (an instrument create that failed after the account).
        del midaz.instruments[ana]
        del midaz.posts[:], midaz.bodies[:]
        return midaz, sc, state, ana

    def test_setup_creates_the_missing_instrument_of_an_existing_holder_account(self):
        midaz, sc, state, ana = self.setup_without_instrument()
        crm = efinanceira_mov.Crm(self.ledger(midaz, sc, state))
        crm.ensure_holders()
        crm.ensure_holder_accounts()
        holder = state["holders"]["ana"]["id"]
        self.assertEqual(midaz.posts, ["%s/holders/%s/instruments" % (V2O, holder)])
        body = midaz.bodies[0][1]
        self.assertEqual(body, {"ledgerId": LEDGER, "accountId": ana, "regulatoryFields": {"accountType": "DEPOSIT"},
                                "bankingDetails": {"branch": "0001", "account": "1001"},
                                "relatedParties": sc["accounts"][0]["relatedParties"]})
        crm.check_holder_accounts()
        # A second setup finds the instrument and creates nothing.
        del midaz.posts[:]
        efinanceira_mov.Crm(self.ledger(midaz, sc, state)).ensure_holder_accounts()
        self.assertEqual(midaz.posts, [])

    def test_ledger_still_refuses_a_holder_account_without_its_instrument(self):
        midaz, sc, state, _ = self.setup_without_instrument()
        crm = efinanceira_mov.Crm(self.ledger(midaz, sc, state))
        self.assertIn("0 instrumentos", self.stopped(crm.check_holder_accounts))
        self.assertEqual(midaz.posts, [])

    def test_an_account_with_its_instrument_gets_no_create_on_setup(self):
        midaz, sc, state = FakeMidaz(), crm_scenario(), {}
        efinanceira_mov.Crm(self.ledger(midaz, sc, state)).ensure_holders()
        efinanceira_mov.Crm(self.ledger(midaz, sc, state)).ensure_holder_accounts()
        del midaz.posts[:]
        efinanceira_mov.Crm(self.ledger(midaz, sc, state)).ensure_holder_accounts()
        self.assertEqual(midaz.posts, [])

    def test_a_swap_stopped_between_its_delete_and_its_create_gets_no_extra_instrument(self):
        midaz = FakeMidaz()
        history = [{"bankingDetails": {"branch": "0001", "account": "1999"}},
                   {"bankingDetails": {"branch": "0001", "account": "2999"}}]
        sc = crm_scenario(instrumentHistory={"@ana": history})
        efinanceira_mov.check_scenario(sc)
        state = {}
        crm = efinanceira_mov.Crm(self.ledger(midaz, sc, state))
        crm.ensure_holders()
        crm.ensure_holder_accounts()
        crm.swap_instruments()
        ana = state["holderAccounts"]["@ana"]["id"]
        # The run stopped after step 1's DELETE and before its POST was recorded.
        del state["instrumentSwaps"]["@ana"]["1"]
        midaz.deleted_instruments.append(midaz.instruments.pop(ana))
        del midaz.posts[:], midaz.bodies[:]
        crm = efinanceira_mov.Crm(self.ledger(midaz, sc, state))
        crm.ensure_holder_accounts()
        self.assertEqual(midaz.posts, [])
        crm.swap_instruments()
        self.assertEqual(midaz.posts, ["%s/holders/%s/instruments" % (V2O, state["holders"]["ana"]["id"])])
        self.assertEqual(midaz.instruments[ana]["bankingDetails"]["account"], "2999")

    def test_a_swap_stopped_between_the_first_delete_and_create_gets_no_extra_instrument(self):
        midaz = FakeMidaz()
        history = [{"bankingDetails": {"branch": "0001", "account": "1999"}},
                   {"bankingDetails": {"branch": "0001", "account": "2999"}}]
        sc = crm_scenario(instrumentHistory={"@ana": history})
        efinanceira_mov.check_scenario(sc)
        state, saved = {}, []
        homologate.save_state.side_effect = lambda s: saved.append(copy.deepcopy(s))
        crm = efinanceira_mov.Crm(self.ledger(midaz, sc, state))
        crm.ensure_holders()
        crm.ensure_holder_accounts()
        # Midaz refuses the create: the run stops after step 0's DELETE, before its POST.
        midaz.refuse_instrument_create = True
        self.stopped(crm.swap_instruments)
        ana = state["holderAccounts"]["@ana"]["id"]
        self.assertNotIn(ana, midaz.instruments)
        midaz.refuse_instrument_create = False
        del midaz.posts[:], midaz.bodies[:]
        # The rerun starts from the last state the run SAVED, not from the live dict.
        crm = efinanceira_mov.Crm(self.ledger(midaz, sc, copy.deepcopy(saved[-1])))
        crm.ensure_holder_accounts()
        self.assertEqual(midaz.posts, [])
        crm.swap_instruments()
        self.assertEqual(midaz.posts, ["%s/holders/%s/instruments" % (V2O, state["holders"]["ana"]["id"])] * 2)
        self.assertEqual(midaz.instruments[ana]["bankingDetails"]["account"], "2999")

    def test_a_new_account_answering_instrument_error_gets_its_instrument_before_anything_else(self):
        midaz, sc, state = FakeMidaz(), crm_scenario(), {}
        midaz.instrument_error = {"status": "FAILED", "reason": "0007"}
        crm = efinanceira_mov.Crm(self.ledger(midaz, sc, state))
        crm.ensure_holders()
        del midaz.posts[:]
        with mock.patch.object(efinanceira_mov.time, "sleep"):
            # The fake drops the instrument of every account POST; the repair create succeeds.
            crm.ensure_holder_accounts()
        creates = [p for p in midaz.posts if p.endswith("/instruments")]
        self.assertEqual(len(creates), 2)
        self.assertEqual(len(midaz.instruments), 2)
        # The repair comes right after the account POST that dropped it.
        self.assertTrue(midaz.posts[1].endswith("/instruments"))
        crm.check_holder_accounts()

    def test_a_new_account_whose_instrument_cannot_be_repaired_stops_naming_the_reason_code(self):
        midaz, sc, state = FakeMidaz(), crm_scenario(), {}
        midaz.instrument_error = {"status": "FAILED", "reason": "0007"}
        crm = efinanceira_mov.Crm(self.ledger(midaz, sc, state))
        crm.ensure_holders()
        midaz.refuse_instrument_create = True
        with mock.patch.object(efinanceira_mov.time, "sleep"):
            err = self.stopped(crm.ensure_holder_accounts)
        self.assertIn("0007", err)

    def test_an_instrument_history_replaces_the_live_instrument_one_step_at_a_time_once(self):
        midaz = FakeMidaz()
        history = [{"bankingDetails": {"branch": "0001", "account": "1999"}},
                   {"bankingDetails": {"branch": "0001", "account": "1999"},
                    "relatedParties": [{"document": "27182818205", "name": "Rep", "role": "LEGAL_REPRESENTATIVE",
                                        "startDate": "2026-01-01"}]},
                   {"bankingDetails": {"branch": "0001", "account": "1999"}}]
        sc = crm_scenario(instrumentHistory={"@ana": history})
        efinanceira_mov.check_scenario(sc)
        state = {}
        for _ in range(2):
            crm = efinanceira_mov.Crm(self.ledger(midaz, sc, state))
            crm.ensure_holders()
            crm.ensure_holder_accounts()
            crm.swap_instruments()
        ana = state["holderAccounts"]["@ana"]["id"]
        # The account's own instrument and the first two steps are deleted, once; the last step is live.
        self.assertEqual(len(midaz.deleted_instruments), 3)
        self.assertEqual(midaz.instruments[ana]["bankingDetails"]["account"], "1999")
        self.assertFalse(midaz.instruments[ana].get("relatedParties"))
        self.assertEqual([r for r in midaz.deleted_instruments[2].get("relatedParties") or []][0]["role"],
                         "LEGAL_REPRESENTATIVE")
        # The live instrument is judged against the last step, not the account's own parties.
        efinanceira_mov.Crm(self.ledger(midaz, sc, state)).check_holder_accounts()

    def test_an_instrument_history_names_an_account_of_a_holder(self):
        err = io.StringIO()
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(err):
            efinanceira_mov.check_scenario(crm_scenario(instrumentHistory={"@caixa": [{}]}))
        self.assertIn("não é uma conta de titular", err.getvalue())

    def test_a_delete_runs_once_and_nothing_deleted_is_created_again(self):
        midaz = FakeMidaz()
        sc = crm_scenario(delete={"accounts": ["@acme"], "holders": ["acme"]})
        state = {}
        for _ in range(2):
            lg = self.ledger(midaz, sc, state)
            crm = efinanceira_mov.Crm(lg)
            crm.ensure_holders()
            crm.ensure_holder_accounts()
            crm.delete_entries()
            crm.check_holders()
            crm.check_holder_accounts()
        acme = state["holders"]["acme"]["id"]
        self.assertTrue(midaz.holders[acme].get("deletedAt"))
        self.assertTrue(midaz.accounts[state["holderAccounts"]["@acme"]["id"]].get("deletedAt"))
        self.assertEqual(len(midaz.holders), 2, "a deleted holder was created again")
        self.assertEqual(len([p for p in midaz.posts if p.endswith("/accounts")]), 2,
                         "a deleted account was created again")
        # The plain ledger setup skips it too: the listing no longer answers it.
        lg = self.ledger(midaz, dict(sc, accounts=[a for a in sc["accounts"] if a["alias"] == "@acme"]), state)
        with mock.patch.object(midaz, "call", wraps=midaz.call) as called:
            lg.ensure_accounts()
        self.assertFalse([c for c in called.call_args_list if c.args[0] == "POST"])
        self.assertEqual(set(state["deleted"]["accounts"]), {"@acme"})
        self.assertIn("runDate", state["deleted"]["holders"]["acme"])
        self.assertEqual(efinanceira_mov.Crm(self.ledger(midaz, sc, state)).missing(), [])

    def test_a_replaced_holder_is_created_and_deleted_before_its_replacement(self):
        midaz = FakeMidaz()
        sc = crm_scenario()
        # Declared after the record that replaces it: the setup still builds it first.
        sc["holders"].append({"key": "ana-antiga", "type": "NATURAL_PERSON", "document": "314.159.265-90",
                              "name": "Ana Antiga", "replacedBy": "ana"})
        state = {}
        for _ in range(2):
            crm = efinanceira_mov.Crm(self.ledger(midaz, sc, state))
            crm.ensure_holders()
            crm.ensure_holder_accounts()
            crm.check_holders()
            crm.check_holder_accounts()
        old, new = state["holders"]["ana-antiga"]["id"], state["holders"]["ana"]["id"]
        self.assertTrue(midaz.holders[old].get("deletedAt"))
        self.assertFalse(midaz.holders[new].get("deletedAt"))
        self.assertEqual(len(midaz.holders), 3, "a re-run created a holder again")
        self.assertEqual(state["holderAccounts"]["@ana"]["holder"], new)
        self.assertIn("ana-antiga", state["deleted"]["holders"])
        self.assertEqual(efinanceira_mov.Crm(self.ledger(midaz, sc, state)).missing(), [])

    def test_an_account_with_funds_is_not_deleted(self):
        midaz, sc = FakeMidaz(), crm_scenario(delete={"accounts": ["@ana"]})
        crm = efinanceira_mov.Crm(self.ledger(midaz, sc))
        crm.ensure_holders()
        crm.ensure_holder_accounts()
        midaz.balances[crm.state["holderAccounts"]["@ana"]["id"]] = [{"key": "default", "available": "7"}]
        self.stopped(crm.delete_entries)
        self.assertFalse((crm.state.get("deleted") or {}).get("accounts"))

    def test_a_commit_is_dated_on_the_run_day_and_not_posted_twice(self):
        midaz = FakeMidaz()
        sc = crm_scenario(transactions=[{"key": "H1", "kind": "commit", "of": "H0"}])
        state = {"transactions": {"H0": {"id": "hold-1", "finished": True}}}
        for _ in range(2):
            efinanceira_mov.Crm(self.ledger(midaz, sc, state)).post_undated(sc["transactions"][0], "commit")
        self.assertEqual(midaz.posts, [V1 + "/transactions/hold-1/commit"])
        self.assertEqual(state["transactions"]["H1"]["id"], "hold-1")
        self.assertEqual(state["transactions"]["H1"]["runDate"], efinanceira_mov.today())
        self.assertEqual(efinanceira_mov.run_dates(state)["{runMonth}"], efinanceira_mov.today()[:7])


class MovOpFinScenario(unittest.TestCase):
    """What check_scenario refuses before anything reaches Midaz."""

    def refused(self, sc):
        err = io.StringIO()
        with contextlib.redirect_stderr(err), self.assertRaises(SystemExit):
            efinanceira_mov.check_scenario(sc)
        return err.getvalue()

    def test_the_example_passes(self):
        efinanceira_mov.check_scenario(crm_scenario())

    def test_a_role_outside_the_three_is_refused(self):
        sc = crm_scenario()
        sc["accounts"][0]["relatedParties"][0]["role"] = "PROCURADOR"
        err = self.refused(sc)
        self.assertIn("PROCURADOR", err)
        self.assertIn("LEGAL_REPRESENTATIVE", err)

    def test_an_undated_kind_with_a_date_is_refused(self):
        sc = crm_scenario(transactions=[
            {"key": "H0", "kind": "hold", "amount": "1", "debit": "@caixa", "credit": "@ana", "description": "x"},
            {"key": "H1", "kind": "commit", "of": "H0", "date": "2026-01-06T10:00:00-03:00"}])
        self.assertIn("não retrodata commit", self.refused(sc))
        sc["transactions"][0]["date"] = "2026-01-05T10:00:00-03:00"
        self.assertIn("não retrodata hold", self.refused(sc))

    def test_a_commit_of_a_later_or_unknown_entry_is_refused(self):
        sc = crm_scenario(transactions=[{"key": "H1", "kind": "cancel", "of": "H9"}])
        self.assertIn("H9", self.refused(sc))

    def test_an_unknown_holder_or_account_type_is_refused(self):
        sc = crm_scenario()
        sc["accounts"][0]["holder"] = "bia"
        self.assertIn("bia", self.refused(sc))
        sc = crm_scenario()
        sc["accounts"][0]["accountType"] = "CHECKING"
        self.assertIn("CHECKING", self.refused(sc))

    def test_a_delete_of_a_holder_with_a_live_account_is_refused(self):
        sc = crm_scenario(delete={"holders": ["acme"]})
        self.assertIn("@acme", self.refused(sc))
        sc = crm_scenario(delete={"accounts": ["@caixa"]})
        self.assertIn("@caixa", self.refused(sc))
        sc = crm_scenario(delete={"ledgers": ["x"]})
        self.assertIn("ledgers", self.refused(sc))
        efinanceira_mov.check_scenario(crm_scenario(delete={"accounts": ["@acme"], "holders": ["acme"]}))

    def test_a_replaced_holder_names_a_live_holder_of_the_same_document_and_has_no_account(self):
        def with_old(**over):
            sc = crm_scenario()
            sc["holders"].append(dict({"key": "ana-antiga", "type": "NATURAL_PERSON", "document": "31415926590",
                                       "name": "Ana Antiga", "replacedBy": "ana"}, **over))
            return sc
        efinanceira_mov.check_scenario(with_old())
        self.assertIn("bia", self.refused(with_old(replacedBy="bia")))
        self.assertIn("ana-antiga", self.refused(with_old(replacedBy="ana-antiga")))
        self.assertIn("outro tipo ou documento", self.refused(with_old(document="27182818205")))
        self.assertIn("outro tipo ou documento", self.refused(with_old(type="LEGAL_PERSON")))
        sc = with_old()
        sc["accounts"][0]["holder"] = "ana-antiga"
        self.assertIn("não tem conta", self.refused(sc))

    def test_an_instrument_names_an_account_without_holder(self):
        inst = {"account": "@caixa", "holder": "ana", "accountType": "PAYMENT",
                "relatedParties": [{"document": "31415926590", "name": "Ana", "role": "LEGAL_REPRESENTATIVE",
                                    "startDate": "2026-01-01"}]}
        efinanceira_mov.check_scenario(crm_scenario(instruments=[inst]))
        self.assertIn("não é uma conta sem titular", self.refused(crm_scenario(instruments=[dict(inst, account="@ana")])))
        self.assertIn("bia", self.refused(crm_scenario(instruments=[dict(inst, holder="bia")])))
        self.assertIn("CHECKING", self.refused(crm_scenario(instruments=[dict(inst, accountType="CHECKING")])))

    def test_a_fee_off_its_package_route_is_refused(self):
        package = {"key": "tar", "label": "tarifa", "debit": "@ana", "credit": "@acme", "feeAccount": "@caixa",
                   "amount": "2.50"}
        sc = crm_scenario(packages=[package], transactions=[
            {"key": "T1", "kind": "fee", "package": "tar", "debit": "@acme", "credit": "@ana", "amount": "10",
             "description": "x"}])
        self.assertIn("@ana -> @acme", self.refused(sc))

    def test_a_v1_transfer_may_carry_the_fc7_route_and_the_channel(self):
        route = {"name": "pix", "cadoc6209Produto": "09", "cadoc6209Operacao": "fora", "cadoc6209Emprestimo": "fora"}
        t = {"key": "P1", "date": "2026-07-10T10:00:00-03:00", "amount": "1", "debit": "@ana", "credit": "@acme",
             "description": "x", "route": route, "canal": "app"}
        efinanceira_mov.check_scenario(crm_scenario(transactions=[t]))
        fora = dict(route, cadoc6209Produto="fora")
        efinanceira_mov.check_scenario(crm_scenario(transactions=[dict(t, route=fora, canal=None, noCanal=True)]))

    def test_a_v1_transfer_route_is_checked_like_the_v2_one(self):
        route = {"name": "pix", "cadoc6209Produto": "09", "cadoc6209Operacao": "fora", "cadoc6209Emprestimo": "fora"}
        t = {"key": "P1", "date": "2026-07-10T10:00:00-03:00", "amount": "1", "debit": "@ana", "credit": "@acme",
             "description": "x", "route": route, "canal": "app"}
        self.assertIn("cadoc6209Produto", self.refused(crm_scenario(
            transactions=[dict(t, route=dict(route, cadoc6209Produto="77"))])))
        self.assertIn("canal", self.refused(crm_scenario(transactions=[dict(t, canal=None)])))

    def test_a_v1_transfer_without_route_is_still_accepted_and_route_stays_refused_elsewhere(self):
        """Compatibility: guards the v1 scenarios without route or canal."""
        t = {"key": "P1", "date": "2026-07-10T10:00:00-03:00", "amount": "1", "debit": "@ana", "credit": "@acme",
             "description": "x"}
        efinanceira_mov.check_scenario(crm_scenario(transactions=[t]))
        route = {"name": "x", "cadoc6209Produto": "fora", "cadoc6209Operacao": "fora", "cadoc6209Emprestimo": "fora"}
        sc = crm_scenario(transactions=[
            {"key": "H0", "kind": "hold", "amount": "1", "debit": "@caixa", "credit": "@ana", "description": "x"},
            {"key": "H1", "kind": "commit", "of": "H0", "route": route}])
        self.assertIn("route só vale", self.refused(sc))


class SplitLegs(unittest.TestCase):
    """An entry with several legs on a side (scenario R): every leg posted, one route
    per leg on the transaction route, and the legs must add up to the amount."""

    class Midaz:
        def __init__(self):
            self.bodies = []

        def items(self, path):
            return []

        def call(self, method, path, body=None, idempotency=None, ok=(200, 201)):
            self.bodies.append((path, body))
            return 201, {"id": "tr-%d" % len(self.bodies)}

    def lg(self):
        sc = crm_scenario()
        sc["accounts"].append({"alias": "@bia", "type": "passivo", "code": "4111000005", "name": "Bia"})
        lg = homologate.Ledger(self.Midaz(), sc, {})
        lg.org, lg.ledger = ORG, LEDGER
        lg.routes = {"@ana": "route-ana", "@acme": "route-acme", "@caixa": "route-caixa", "@bia": "route-bia"}
        return lg

    def test_both_credits_are_posted_on_one_route(self):
        lg = self.lg()
        t = {"key": "R6", "date": "2026-04-08T10:00:00-03:00", "amount": "200.00", "description": "x",
             "debit": "@ana", "credits": [{"account": "@acme", "amount": "100.00"}, {"account": "@bia", "amount": "100.00"}]}
        with mock.patch.object(homologate, "save_state"), contextlib.redirect_stdout(io.StringIO()):
            lg.post_one(t)
        (route_path, route), (path, body) = lg.midaz.bodies
        self.assertTrue(route_path.endswith("/transaction-routes"))
        self.assertEqual(route["operationRoutes"], ["route-ana", "route-acme", "route-bia"])
        self.assertTrue(path.endswith("/transactions/json"))
        self.assertEqual([p["accountAlias"] for p in body["send"]["source"]["from"]], ["@ana"])
        self.assertEqual([(p["accountAlias"], p["amount"]["value"], p["routeId"]) for p in body["send"]["distribute"]["to"]],
                         [("@acme", "100.00", "route-acme"), ("@bia", "100.00", "route-bia")])
        self.assertEqual(body["transactionDate"], t["date"])
        self.assertEqual(lg.state["transactions"]["R6"]["id"], "tr-2")

    class RouteMidaz(Midaz):
        """Keeps what a route was created with, so the read-back of its metadata finds it."""

        def __init__(self):
            super().__init__()
            self.routes = {}

        def call(self, method, path, body=None, idempotency=None, ok=(200, 201)):
            status, answer = super().call(method, path, body, idempotency, ok)
            if path.endswith("/transaction-routes"):
                self.routes[answer["id"]] = body
            return status, answer

        def get(self, path):
            return 200, {"metadata": self.routes[path.rsplit("/", 1)[1]].get("metadata")}

    def route_lg(self, prefix=None):
        lg = self.lg()
        lg.midaz = self.RouteMidaz()
        if prefix:
            lg.sc["homologacaoPrefix"] = prefix
        return lg

    ROUTE = {"name": "folha", "cadoc6209Produto": "03", "cadoc6209Operacao": "05", "cadoc6209Emprestimo": "fora"}

    def test_the_fc7_route_and_channel_reach_a_single_leg_entry(self):
        lg = self.route_lg("P")
        t = {"key": "T1", "date": "2026-07-15T11:00:00-03:00", "amount": "60.00", "description": "x",
             "debit": "@ana", "credit": "@acme", "route": self.ROUTE, "canal": "app"}
        with mock.patch.object(homologate, "save_state"), contextlib.redirect_stdout(io.StringIO()):
            lg.post_one(t)
        (_, route), (_, body) = lg.midaz.bodies
        self.assertEqual(route["metadata"], {"cadoc6209Produto": "03", "cadoc6209Operacao": "05",
                                             "cadoc6209Emprestimo": "fora"})
        self.assertTrue(route["title"].startswith("folha: "))
        self.assertEqual(body["metadata"], {"homologacao": "P-T1", "canal": "app"})

    def test_a_single_leg_entry_without_route_or_canal_posts_as_before(self):
        """Compatibility: guards the v1 scenarios without route or canal."""
        lg = self.route_lg()
        t = {"key": "T1", "date": "2026-07-15T11:00:00-03:00", "amount": "60.00", "description": "x",
             "debit": "@ana", "credit": "@acme"}
        with mock.patch.object(homologate, "save_state"), contextlib.redirect_stdout(io.StringIO()):
            lg.post_one(t)
        (_, route), (_, body) = lg.midaz.bodies
        self.assertNotIn("metadata", route)
        self.assertEqual(body["metadata"], {"homologacao": "T1"})

    def test_the_fc7_route_and_channel_reach_a_several_legs_entry(self):
        lg = self.route_lg("P")
        t = {"key": "FL", "date": "2026-09-05T08:00:00-03:00", "amount": "200.00", "description": "x",
             "debit": "@ana", "route": self.ROUTE, "canal": "api",
             "credits": [{"account": "@acme", "amount": "100.00"}, {"account": "@bia", "amount": "100.00"}]}
        with mock.patch.object(homologate, "save_state"), contextlib.redirect_stdout(io.StringIO()):
            lg.post_one(t)
        (_, route), (_, body) = lg.midaz.bodies
        self.assertEqual(route["metadata"]["cadoc6209Operacao"], "05")
        self.assertTrue(route["title"].startswith("folha: "))
        self.assertEqual(route["operationRoutes"], ["route-ana", "route-acme", "route-bia"])
        self.assertEqual(body["metadata"], {"homologacao": "P-FL", "canal": "api"})

    def test_a_several_legs_entry_without_route_posts_as_before(self):
        """Compatibility: guards the v1 scenarios without route or canal."""
        lg = self.route_lg()
        t = {"key": "R6", "date": "2026-04-08T10:00:00-03:00", "amount": "200.00", "description": "x",
             "debit": "@ana", "credits": [{"account": "@acme", "amount": "100.00"}, {"account": "@bia", "amount": "100.00"}]}
        with mock.patch.object(homologate, "save_state"), contextlib.redirect_stdout(io.StringIO()):
            lg.post_one(t)
        (_, route), (_, body) = lg.midaz.bodies
        self.assertEqual(set(route), {"title", "operationRoutes"})
        self.assertEqual(body["metadata"], {"homologacao": "R6"})

    def test_legs_that_do_not_add_up_stop(self):
        t = {"key": "R9", "date": "2026-04-14T10:00:00-03:00", "amount": "100.00", "description": "x",
             "debits": [{"account": "@ana", "amount": "60.00"}, {"account": "@acme", "amount": "30.00"}], "credit": "@bia"}
        err = io.StringIO()
        with contextlib.redirect_stderr(err), self.assertRaises(SystemExit):
            self.lg().post_one(t)
        self.assertIn("90.00", err.getvalue())


class MovOpFinState(unittest.TestCase):
    """A state written against another organization or ledger is dropped by setup, refused otherwise."""

    def lg(self):
        lg = homologate.Ledger(None, crm_scenario(), {})
        lg.org, lg.ledger = ORG, LEDGER
        return lg

    def test_holder_accounts_of_another_ledger_are_refused_outside_setup(self):
        state = {"organization": ORG, "holders": {"ana": {"id": "h"}},
                 "holderAccounts": {"@ana": {"id": "a", "ledger": "led-old"}}}
        err = io.StringIO()
        with contextlib.redirect_stderr(err), self.assertRaises(SystemExit):
            efinanceira_mov.adopt_state(self.lg(), state, create=False)
        self.assertIn("outra organização ou ledger", err.getvalue())

    def test_setup_drops_what_another_ledger_recorded_and_keeps_the_holders(self):
        state = {"organization": ORG, "holders": {"ana": {"id": "h"}},
                 "holderAccounts": {"@ana": {"id": "a", "ledger": "led-old"}}}
        efinanceira_mov.adopt_state(self.lg(), state, create=True)
        self.assertNotIn("holderAccounts", state)
        self.assertEqual(state["holders"], {"ana": {"id": "h"}})

    def test_setup_drops_the_holders_of_another_organization(self):
        state = {"organization": "org-old", "holders": {"ana": {"id": "h"}}, "runDate": "2026-11-01"}
        efinanceira_mov.adopt_state(self.lg(), state, create=True)
        self.assertEqual(state, {"organization": ORG})


class TransientMidaz(unittest.TestCase):
    """A ledger restarting answers 502 (or refuses the connection) for a while; the call waits it out."""

    def test_a_502_is_sent_again(self):
        answers = [502, 200]
        seen = []

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                seen.append(self.path)
                code = answers.pop(0)
                body = b'{"ok": true}'
                self.send_response(code)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        httpd = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        self.addCleanup(httpd.server_close)
        self.addCleanup(httpd.shutdown)
        midaz = homologate.Midaz("http://127.0.0.1:%d" % httpd.server_port)
        with mock.patch.object(homologate.Midaz, "RETRY_DELAYS", (0,)), contextlib.redirect_stderr(io.StringIO()):
            status, payload = midaz.get("/v1/organizations")
        self.assertEqual((status, payload), (200, {"ok": True}))
        self.assertEqual(len(seen), 2)

    def test_a_refused_connection_gives_up_with_a_message(self):
        midaz = homologate.Midaz("http://127.0.0.1:9")
        err = io.StringIO()
        with mock.patch.object(homologate.Midaz, "RETRY_DELAYS", (0,)), contextlib.redirect_stderr(err), \
                self.assertRaises(SystemExit):
            midaz.get("/v1/organizations")
        self.assertIn("não respondeu", err.getvalue())


TOKEN = "s3cr3t-t0k3n"


class Server:
    """A local HTTP server that records the Authorization header of each request."""

    def __init__(self, redirect_to=None):
        seen = self.seen = []

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                seen.append(self.headers.get("Authorization"))
                if redirect_to:
                    self.send_response(302)
                    self.send_header("Location", redirect_to + self.path)
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                body = b'{"ok": true}'
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        self.httpd = HTTPServer(("127.0.0.1", 0), Handler)
        self.url = "http://127.0.0.1:%d" % self.httpd.server_port
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()


class TokenFile(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def header_for(self, content=None, path=None):
        """The header midaz_header() reads from a file holding content, with the stderr it wrote."""
        if path is None:
            path = os.path.join(self.dir.name, "token")
            Path(path).write_bytes(content)
        err = io.StringIO()
        with mock.patch.dict(os.environ, {"MIDAZ_TOKEN_FILE": path}), contextlib.redirect_stderr(err):
            try:
                return homologate.midaz_header(), err.getvalue()
            except SystemExit as stop:
                self.assertEqual(stop.code, 1)
                return "stopped", err.getvalue()

    def test_the_header_arrives_when_the_variable_is_set(self):
        server = Server()
        self.addCleanup(server.close)
        header, _ = self.header_for(("Authorization: Bearer %s\n" % TOKEN).encode())
        homologate.Midaz(server.url, header).get("/v1/organizations")
        self.assertEqual(server.seen, ["Bearer " + TOKEN])

    def test_no_header_when_the_variable_is_unset(self):
        server = Server()
        self.addCleanup(server.close)
        with mock.patch.dict(os.environ):
            os.environ.pop("MIDAZ_TOKEN_FILE", None)
            header = homologate.midaz_header()
        homologate.Midaz(server.url, header).get("/v1/organizations")
        self.assertEqual(server.seen, [None])

    def test_a_bad_file_stops_with_a_message_that_names_the_variable_and_not_the_token(self):
        bad = {
            "empty": b"",
            "blank": b" \n",
            "no scheme": TOKEN.encode(),
            "basic scheme": ("Authorization: Basic %s" % TOKEN).encode(),
            "two lines": ("Authorization: Bearer %s\nX-Other: 1" % TOKEN).encode(),
            "token with a space": ("Authorization: Bearer %s extra" % TOKEN).encode(),
            "not utf-8": b"\xff\xfe" + TOKEN.encode(),
        }
        for name, content in bad.items():
            with self.subTest(name):
                header, err = self.header_for(content)
                self.assertEqual(header, "stopped")
                self.assertIn("MIDAZ_TOKEN_FILE", err)
                self.assertNotIn(TOKEN, err)

    def test_a_missing_or_unreadable_file_stops_with_a_message(self):
        header, err = self.header_for(path=os.path.join(self.dir.name, "nothing"))
        self.assertEqual(header, "stopped")
        self.assertIn("MIDAZ_TOKEN_FILE", err)
        header, err = self.header_for(path=self.dir.name)
        self.assertEqual(header, "stopped")
        self.assertIn("MIDAZ_TOKEN_FILE", err)

    def test_a_redirect_does_not_carry_the_header_to_the_other_host(self):
        other = Server()
        first = Server(redirect_to=other.url)
        self.addCleanup(other.close)
        self.addCleanup(first.close)
        header = ("Authorization", "Bearer " + TOKEN)
        homologate.Midaz(first.url, header).get("/v1/organizations")
        self.assertEqual(first.seen, ["Bearer " + TOKEN])
        self.assertEqual(other.seen, [None])

    def test_the_reporter_never_carries_the_header(self):
        server = Server()
        self.addCleanup(server.close)
        path = os.path.join(self.dir.name, "token")
        Path(path).write_text("Authorization: Bearer %s\n" % TOKEN)
        with mock.patch.dict(os.environ, {"MIDAZ_TOKEN_FILE": path}):
            homologate.Reporter(server.url).get("/v1/reports")
        self.assertEqual(server.seen, [None])



# ---------------------------------------------------------------------------
# The Reporter side of MovOpFin: split generations, regulator results,
# exclusions and the derived-parameter preview, against a fake Reporter.
# ---------------------------------------------------------------------------

MOV = "br.rfb.efinanceira-mov-op-fin"
CAD = "br.rfb.efinanceira-cad-declarante"
EXCLUSAO = "br.rfb.efinanceira-exclusao"
RETURN_SCHEMAS = CATALOG / "br" / "rfb" / "e-financeira" / "schema"


def artifact(number, value):
    """A child's file for the fake: its id and one value the fake judge compares."""
    return ('<?xml version="1.0"?><e id="ID%018d" v="%s"/>' % (number, value)).encode()


def fake_judge(document_id, data, expected, catalog_root, previous_ids):
    """judge_event's contract (problems, number) over the fake's files: `elements.v`."""
    import xml.etree.ElementTree as ET
    root = ET.fromstring(data)
    number = int(root.get("id")[2:])
    problems = []
    want = (expected.get("elements") or {}).get("v")
    if want is not None and root.get("v") != want:
        problems.append("v: gerado %s, esperado %s" % (root.get("v"), want))
    if previous_ids and number <= max(previous_ids):
        problems.append("id não é maior")
    return problems, number


def multipart_files(body, ctype):
    """The (field, filename, bytes) parts of a multipart body the tool sent."""
    boundary = ctype.split("boundary=")[1].encode()
    parts = []
    for chunk in body.split(b"--" + boundary)[1:]:
        if chunk.startswith(b"--"):
            break
        head, _, data = chunk.partition(b"\r\n\r\n")
        field = head.split(b'name="')[1].split(b'"')[0].decode()
        name = head.split(b'filename="')[1].split(b'"')[0].decode()
        parts.append((field, name, data[:-2]))
    return parts


class FakeRegulatory:
    """A Reporter that keeps reports, generations and results in memory."""

    def __init__(self, prefix="ID"):
        self.reports, self.generations, self.calls = {}, {}, []
        self.subscriptions = []  # {id, documentId, institutionId, status}: what the list answers
        self.version = "1.1.0"   # the document version the catalog carries and every generation ran under
        self.adopted_at = "2026-12-11T00:00:00Z"  # when a subscription not listed above adopted it
        self.prefix = prefix
        self.next_id = 100
        self.plan = {}          # what the next generation creates: {children: {key: v}, skipped, warnings, dropped}
        self.preview = {"derivedParameters": [], "warnings": []}
        self.answer_override = None

    # -- helpers the tests use --------------------------------------------
    def number(self):
        self.next_id += 1
        return self.next_id

    def add_report(self, document, status="Final", value="x", **extra):
        n = self.number()
        rid = "rep-%d" % n
        self.reports[rid] = dict({"id": rid, "documentId": document, "status": status, "draftVersion": 1,
                                  "generatedIds": [{"field": "evento.eventId", "value": "%018d" % n}],
                                  "_file": artifact(n, value)}, **extra)
        return rid

    def add_generation(self, subscription, parameters, children, status="Draft", only=None, skipped=None,
                       warnings=None, dropped=0):
        gid = "gen-%d" % self.number()
        kids = {}
        for key, value in children.items():
            kids[key] = self.add_report(MOV, status=status, value=value, splitKey=key.split("|"), generationId=gid)
        self.generations[gid] = {"id": gid, "subscriptionId": subscription, "parameters": dict(parameters),
                                 "documentVersion": self.version, "only": only, "status": "Done",
                                 "counts": {"kept": len(kids) + dropped, "dropped": dropped, "created": len(kids),
                                            "skipped": len(skipped or []), "failed": 0},
                                 "skipped": skipped or [], "warnings": warnings or [], "_children": kids}
        return gid

    def posts(self, prefix):
        return [c for c in self.calls if c[0] == "POST" and c[1].startswith(prefix)]

    # -- the Reporter client surface --------------------------------------
    def get(self, path, ok=(200,)):
        return self.call("GET", path, ok=ok)

    def items(self, path):
        return self.call("GET", path)[1]["items"]

    def raw(self, method, path, body=None, headers=None, ok=(200, 201)):
        self.calls.append((method, path, body))
        if path.endswith("/download") and path.startswith("/v1/reports/"):
            return 200, {}, self.reports[path.split("/")[3]]["_file"]
        if "/download?status=" in path:
            return self.archive(path.split("/")[4], path.split("status=")[1])
        if path.startswith("/v1/regulatory/results/"):
            return 200, {}, json.dumps(self.import_results(path, body, headers)).encode()
        raise AssertionError("rota não simulada: %s %s" % (method, path))

    def call(self, method, path, body=None, idempotency=None, ok=(200, 201), headers=None):
        self.calls.append((method, path, body))
        route = path.split("?")[0]
        parts = route.strip("/").split("/")
        if method == "GET" and route.startswith("/v1/reports/"):
            return 200, {k: v for k, v in self.reports[parts[2]].items() if not k.startswith("_")}
        if method == "GET" and route == "/v1/reports":
            document = urllib_parse_qs(path).get("document_id")
            return 200, {"items": [r for r in self.reports.values() if r["documentId"] == document]}
        if method == "GET" and route == "/v1/regulatory/subscriptions":
            status = urllib_parse_qs(path).get("status")
            return 200, {"items": [dict(s) for s in self.subscriptions if s["status"] == status]}
        if method == "GET" and route == "/v1/regulatory/documents":
            return 200, {"items": [{"id": MOV, "version": self.version}]}
        if method == "GET" and len(parts) == 4 and parts[:3] == ["v1", "regulatory", "subscriptions"]:
            known = next((dict(s) for s in self.subscriptions if s["id"] == parts[3]), {"id": parts[3]})
            known.setdefault("adoptedVersion", self.version)
            known.setdefault("adoptionHistory", [{"version": known["adoptedVersion"], "adoptedAt": self.adopted_at}])
            return 200, known
        if method == "GET" and route.endswith("/contract"):
            return 200, {"filing": {"eventId": {"field": "evento.eventId", "prefix": self.prefix}} if self.prefix else {}}
        if route.endswith("/generations") and method == "POST":
            gid = self.add_generation(parts[3], body["parameters"], self.plan.get("children", {}),
                                      only=body.get("only"), skipped=self.plan.get("skipped"),
                                      warnings=self.plan.get("warnings"), dropped=self.plan.get("dropped", 0))
            return 202, {"generation": self.public(self.generations[gid]), "openGaps": []}
        if route.endswith("/generations") and method == "GET":
            # Like the Reporter's list, the items leave out only, skipped, warnings and
            # derivedParameters: those are read from GET /v1/regulatory/generations/{id}.
            newest = sorted(self.generations.values(), key=lambda g: g["id"], reverse=True)
            listed = ("only", "skipped", "warnings", "derivedParameters")
            return 200, {"items": [{k: v for k, v in self.public(g).items() if k not in listed}
                                   for g in newest if g["subscriptionId"] == parts[3]]}
        if parts[:3] == ["v1", "regulatory", "generations"]:
            gen = self.generations[parts[3]]
            if len(parts) == 4:
                return 200, self.public(gen)
            if parts[4] == "reports":
                status = urllib_parse_qs(path).get("status")
                kids = [self.call("GET", "/v1/reports/" + r)[1] for r in gen["_children"].values()]
                return 200, {"items": [k for k in kids if status is None or k["status"] == status]}
            if parts[4] == "approve":
                results = []
                for item in body["reports"]:
                    self.reports[item["reportId"]]["status"] = "Final"
                    results.append({"reportId": item["reportId"], "status": "approved"})
                return 200, {"results": results, "approved": len(results), "refused": 0, "notAttempted": 0}
        if route.endswith("/exclusion-filing"):
            target = self.reports[parts[3]]
            rid = self.add_report(EXCLUSAO, status="Draft", value="exclusao",
                                  excludes={"reportId": parts[3], "receipt": target["regulatorResult"]["receipt"]})
            return 202, {"report": {"id": rid}, "openGaps": []}
        if route.endswith("/approve") and parts[2] == "reports":
            self.reports[parts[3]]["status"] = "Final"
            self.reports[parts[3]]["draftVersion"] += 1
            return 200, {}
        if route.endswith("/derived-parameters"):
            return 200, self.preview
        if route == "/v1/regulatory/results":
            return 200, self.import_results(route, body, None)
        raise AssertionError("rota não simulada: %s %s" % (method, path))

    def public(self, gen):
        return {k: v for k, v in gen.items() if not k.startswith("_")}

    def archive(self, gid, status):
        gen = self.generations[gid]
        kids = [self.reports[r] for r in gen["_children"].values() if self.reports[r]["status"].lower() == status]
        if not kids:
            return 409, {}, b"{}"
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w") as zf:
            rows = ["splitKey;reportId;eventId;status;checksum;fileName;refusal"]
            for k in kids:
                name = "%s-%s.xml" % ("|".join(k["splitKey"]), k["id"])
                zf.writestr(name, k["_file"])
                rows.append(";".join(["|".join(k["splitKey"]), k["id"], k["generatedIds"][0]["value"], k["status"],
                                      "", name, ""]))
            zf.writestr("index.csv", "\n".join(rows) + "\n")
        return 200, {}, out.getvalue()

    def import_results(self, route, body, headers):
        if route.endswith("/return-xml"):
            import xml.etree.ElementTree as ET
            items, files = [], []
            for _, name, data in multipart_files(body, headers["Content-Type"]):
                root = ET.fromstring(data)
                found = [e for e in root.iter() if e.tag.endswith("}retornoEvento")]
                files.append({"name": name, "events": len(found),
                              "declarant": next(e.text for e in root.iter() if e.tag.endswith("}cnpjDeclarante"))})
                for e in found:
                    receipt = [r.text for r in e.iter() if r.tag.endswith("}numeroRecibo")]
                    items.append({"eventId": e.get("id"), "status": "accepted" if receipt else "refused",
                                  "receipt": receipt[0] if receipt else None,
                                  "code": next(c.text for c in e.iter() if c.tag.endswith("}cdRetorno"))})
            source = "xml"
        elif route.endswith("/csv"):
            (_, _, data), = multipart_files(body, headers["Content-Type"])
            rows = list(csv.DictReader(io.StringIO(data.decode()), delimiter=";"))
            items, seen, files, source = [], set(), [], "csv"
            for r in rows:
                if r["eventId"] not in seen:
                    seen.add(r["eventId"])
                    items.append({"eventId": r["eventId"], "status": r["status"], "receipt": r["receipt"] or None,
                                  "code": r["code"] or None,
                                  "occurrences": [{"code": x["occurrenceCode"]} for x in rows
                                                  if x["eventId"] == r["eventId"] and x["occurrenceCode"]]})
        else:
            items, files, source = body["results"], [], "api"
        counts = {k: 0 for k in efinanceira_mov.COUNT_KEYS}
        out = []
        for i, item in enumerate(items):
            outcome = self.apply(item, source)
            key = {"unknown_event": "unknownEvent", "not_final": "notFinal"}.get(outcome, outcome)
            counts[key] += 1
            if outcome not in ("accepted", "refused", "duplicate"):
                out.append({"index": i, "eventId": item["eventId"], "outcome": outcome})
        answer = {"source": source, "received": len(items), "counts": counts, "items": out, "files": files,
                  "exclusions": {"marked": 0, "alreadyMarked": 0, "notMarked": 0}, "itemsTruncated": False}
        return self.answer_override(answer) if self.answer_override else answer

    def apply(self, item, source):
        target = next((r for r in self.reports.values()
                       if self.prefix + r["generatedIds"][0]["value"] == item["eventId"]), None)
        if target is None:
            return "unknown_event"
        if target["status"] != "Final":
            return "not_final"
        stored = target.get("regulatorResult")
        if stored and stored["status"] == item["status"] and stored.get("receipt") == item.get("receipt") \
                and stored.get("code") == item.get("code"):
            return "duplicate"
        if stored and stored["status"] == "accepted":
            return "conflict"
        target["regulatorResult"] = {"status": item["status"], "receipt": item.get("receipt"),
                                     "code": item.get("code"), "occurrences": item.get("occurrences") or [],
                                     "source": source}
        if item["status"] == "accepted" and target.get("excludes"):
            excluded = self.reports[target["excludes"]["reportId"]]
            excluded["excludedAt"], excluded["excludedByReportId"] = "2026-11-25T00:00:00Z", target["id"]
        return item["status"]


def urllib_parse_qs(path):
    import urllib.parse
    return {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlsplit(path).query).items()}


class MovOpFinReporter(unittest.TestCase):
    PARAMS = {"anoMesCaixa": "2026-06", "indRetificacao": "1"}

    def setUp(self):
        self.rep = FakeRegulatory()
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        # The cases below that reuse an approved generation seed none with a digest: they say the
        # version is enough to trust, and the refusal of a generation with no digest has its own cases.
        self.args = types.SimpleNamespace(bindings=None, catalog=str(CATALOG), out=self.folder.name,
                                          accept_unfingerprinted=True)
        self.lg = types.SimpleNamespace(sc={"organization": {"legalDocument": "11444777000161"}}, state={})
        self.run_state = {"subscriptions": {}, "ids": [], "bases": {}, "reports": {}}

        def subscribe(rep, lg, args, document_id, doc, institution, run):
            run["subscriptions"][document_id] = "sub-" + document_id.split("-")[-1]
            return run["subscriptions"][document_id], "inalterado"

        for patch in (mock.patch.object(homologate, "save_state"),
                      mock.patch.object(homologate, "event_subscription", side_effect=subscribe),
                      mock.patch.object(homologate, "judge_event", side_effect=fake_judge),
                      mock.patch.object(efinanceira_mov.time, "sleep")):
            patch.start()
            self.addCleanup(patch.stop)

    def entry(self, doc):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            failures = efinanceira_mov.run_entry(self.rep, self.lg, self.args, doc, "inst-1", self.run_state)
        self.stdout = out.getvalue()
        return failures

    def generation(self, **extra):
        doc = {"documentId": MOV, "label": "junho", "parameters": dict(self.PARAMS), "approve": True,
               "children": {"1|11111111111": {"elements": {"v": "a"}}, "1|22222222222": {"elements": {"v": "b"}}}}
        doc.update(extra)
        return doc

    # -- generations -------------------------------------------------------
    def test_a_generation_is_judged_child_by_child_then_approved(self):
        self.rep.plan = {"children": {"1|11111111111": "a", "1|22222222222": "b"}}
        self.assertEqual(self.entry(self.generation(counts={"kept": 2, "skipped": 0})), 0, self.stdout)
        self.assertEqual(len(self.rep.posts("/v1/regulatory/subscriptions/sub-fin/generations")), 1)
        self.assertEqual(len(self.rep.posts("/v1/regulatory/generations/")), 1)  # the bulk approval
        children = self.run_state["labels"]["junho"]["children"]
        self.assertEqual(sorted(children), ["1|11111111111", "1|22222222222"])
        self.assertTrue(all(self.rep.reports[c["report"]]["status"] == "Final" for c in children.values()))
        self.assertEqual(len(self.run_state["ids"]), 2)

    def test_an_approved_generation_is_judged_in_place(self):
        self.rep.add_generation("sub-fin", self.PARAMS, {"1|11111111111": "a", "1|22222222222": "b"}, status="Final")
        self.assertEqual(self.entry(self.generation()), 0, self.stdout)
        self.assertEqual(self.rep.posts("/v1/regulatory/subscriptions/"), [])
        self.assertIn("(a aprovada antes)", self.stdout)
        self.assertTrue(any("status=final" in c[1] for c in self.rep.calls))
        self.assertEqual(self.run_state["ids"], [], "an earlier run's ids are not this run's")

    def test_an_approved_replacement_marked_once_is_judged_in_place(self):
        params = {"anoMesCaixa": "2026-06", "indRetificacao": "2"}
        self.rep.add_generation("sub-fin", params, {"1|11111111111": "a", "1|22222222222": "b"}, status="Final")
        self.assertEqual(self.entry(self.generation(parameters=dict(params), once=True)), 0, self.stdout)
        self.assertEqual(self.rep.posts("/v1/regulatory/subscriptions/"), [])
        self.assertIn("(a aprovada antes)", self.stdout)
        # Without once, a replacement is generated again.
        self.rep.plan = {"children": {"1|11111111111": "a", "1|22222222222": "b"}}
        self.assertEqual(self.entry(self.generation(parameters=dict(params))), 0, self.stdout)
        self.assertEqual(len(self.rep.posts("/v1/regulatory/subscriptions/sub-fin/generations")), 1)

    def test_an_approved_generation_of_an_earlier_subscription_is_judged_in_place(self):
        # A new version of the document replaced the subscription: the old pin is kept
        # deactivated with the generation it approved, which is still the original.
        self.rep.subscriptions = [
            {"id": "sub-old", "documentId": MOV, "institutionId": "inst-1", "status": "inactive"},
            {"id": "sub-other", "documentId": MOV, "institutionId": "inst-2", "status": "inactive"}]
        self.rep.add_generation("sub-old", self.PARAMS, {"1|11111111111": "a", "1|22222222222": "b"}, status="Final")
        self.rep.add_generation("sub-other", self.PARAMS, {"1|11111111111": "x"}, status="Final")
        self.assertEqual(self.entry(self.generation()), 0, self.stdout)
        self.assertEqual(self.rep.posts("/v1/regulatory/subscriptions/"), [], "nothing is generated again")
        self.assertIn("(a aprovada antes)", self.stdout)

    def test_a_reused_generation_prints_its_subscription_and_contract_version(self):
        self.rep.add_generation("sub-fin", self.PARAMS, {"1|11111111111": "a", "1|22222222222": "b"}, status="Final")
        self.assertEqual(self.entry(self.generation()), 0, self.stdout)
        self.assertIn("assinatura sub-fin, adotou a 1.1.0", self.stdout)
        self.assertIn("contrato 1.1.0 da geração; catálogo na 1.1.0", self.stdout)

    def test_a_reused_generation_of_an_old_contract_version_fails(self):
        self.rep.version = "1.0.2"
        self.rep.add_generation("sub-fin", self.PARAMS, {"1|11111111111": "a", "1|22222222222": "b"}, status="Final")
        self.rep.version = "1.1.0"
        self.assertEqual(self.entry(self.generation()), 1, self.stdout)
        self.assertIn("contrato 1.0.2 da geração; catálogo na 1.1.0", self.stdout)
        self.assertIn("é do contrato 1.0.2", self.stdout)

    def test_a_reused_generation_whose_subscription_pinned_an_old_version_fails(self):
        self.rep.subscriptions = [{"id": "sub-fin", "documentId": MOV, "institutionId": "inst-1", "status": "active",
                                   "adoptedVersion": "1.0.2"}]
        self.rep.add_generation("sub-fin", self.PARAMS, {"1|11111111111": "a", "1|22222222222": "b"}, status="Final")
        self.assertEqual(self.entry(self.generation()), 1, self.stdout)
        self.assertIn("a assinatura da geração aprovada adotou a 1.0.2", self.stdout)

    def test_a_reused_generation_with_no_digest_fails_unless_it_is_accepted(self):
        self.rep.add_generation("sub-fin", self.PARAMS, {"1|11111111111": "a", "1|22222222222": "b"}, status="Final")
        self.args.accept_unfingerprinted = False
        self.assertEqual(self.entry(self.generation()), 1, self.stdout)
        self.assertIn("não tem impressão digital registrada", self.stdout)
        self.assertIn("--accept-unfingerprinted", self.stdout)
        self.args.accept_unfingerprinted = True
        self.assertEqual(self.entry(self.generation()), 0, self.stdout)
        self.assertIn("só pela versão", self.stdout)

    def test_a_reused_generation_with_a_digest_needs_no_acceptance(self):
        self.rep.plan = {"children": {"1|11111111111": "a", "1|22222222222": "b"}}
        self.args.accept_unfingerprinted = False
        self.assertEqual(self.entry(self.generation()), 0, self.stdout)
        self.assertEqual(self.entry(self.generation()), 0, self.stdout)
        self.assertIn("conteúdo conferido pela impressão digital", self.stdout)

    def test_the_digest_refuses_a_source_file_that_is_missing(self):
        with tempfile.TemporaryDirectory() as root:
            folder = os.path.join(root, homologate.document_dir(MOV))
            shutil.copytree(os.path.join(str(CATALOG), homologate.document_dir(MOV)), folder)
            args = types.SimpleNamespace(bindings=None, catalog=root, accept_unfingerprinted=False)
            efinanceira_mov.fingerprint(args, MOV)  # complete: answers
            os.remove(os.path.join(folder, efinanceira_mov.BINDING_FILE))
            err = io.StringIO()
            with contextlib.redirect_stderr(err), self.assertRaises(SystemExit):
                efinanceira_mov.fingerprint(args, MOV)
            self.assertIn(efinanceira_mov.BINDING_FILE, err.getvalue())

    def test_the_digest_refuses_a_missing_file_the_contract_names(self):
        with tempfile.TemporaryDirectory() as root:
            folder = os.path.join(root, homologate.document_dir(MOV))
            shutil.copytree(os.path.join(str(CATALOG), homologate.document_dir(MOV)), folder)
            args = types.SimpleNamespace(bindings=None, catalog=root, accept_unfingerprinted=False)
            self.assertIn("dias-nao-uteis.yaml", efinanceira_mov.contract_files(folder))
            os.remove(os.path.join(folder, "dias-nao-uteis.yaml"))
            self.assertIn("dias-nao-uteis.yaml", efinanceira_mov.contract_files(folder))
            err = io.StringIO()
            with contextlib.redirect_stderr(err), self.assertRaises(SystemExit):
                efinanceira_mov.fingerprint(args, MOV)
            self.assertIn("dias-nao-uteis.yaml", err.getvalue())

    def test_a_generation_approved_here_records_the_digest_and_a_changed_checkout_fails_the_reuse(self):
        self.rep.plan = {"children": {"1|11111111111": "a", "1|22222222222": "b"}}
        self.assertEqual(self.entry(self.generation()), 0, self.stdout)
        gid = next(iter(self.rep.generations))
        recorded = self.lg.state["generationFingerprints"][gid]
        self.assertEqual(recorded, efinanceira_mov.fingerprint(self.args, MOV))
        # Judged in place by the next run: the same checkout, the same digest.
        self.assertEqual(self.entry(self.generation()), 0, self.stdout)
        self.assertIn("conteúdo conferido pela impressão digital", self.stdout)
        # The checkout changes under the same version number: the evidence is refused.
        self.lg.state["generationFingerprints"][gid] = "0" * 64
        self.assertEqual(self.entry(self.generation()), 1, self.stdout)
        self.assertIn("mudaram desde que esta geração foi aprovada", self.stdout)

    def test_the_digest_covers_the_files_the_contract_names_not_a_fixed_list(self):
        names = [name for name, _ in efinanceira_mov.fingerprint_sources(self.args, MOV)]
        self.assertEqual(names[-1], "binding.example.yaml")
        for expected in ("contract.yaml", "template.tpl", "dias-nao-uteis.yaml", "limites.yaml",
                         "numero-conta.yaml", "schema/evtMovOpFin-v1_5_0.xsd"):
            self.assertIn(expected, names)
        self.assertNotIn("http", " ".join(names))

    def test_the_digest_hashes_the_binding_of_bindings_and_the_rest_of_the_catalog(self):
        other = Path(self.folder.name) / "bindings"
        target = other / homologate.document_dir(MOV)
        target.mkdir(parents=True)
        (target / "binding.example.yaml").write_text("queries: []\n")
        before = efinanceira_mov.fingerprint(self.args, MOV)
        self.args.bindings = str(other)
        sources = dict(efinanceira_mov.fingerprint_sources(self.args, MOV))
        self.assertEqual(sources["binding.example.yaml"], str(target / "binding.example.yaml"))
        self.assertTrue(sources["contract.yaml"].startswith(str(CATALOG)), "the contract is the catalog's")
        self.assertNotEqual(efinanceira_mov.fingerprint(self.args, MOV), before)
        first = efinanceira_mov.fingerprint(self.args, MOV)
        (target / "binding.example.yaml").write_text("queries: []\n# a comment\n")
        self.assertNotEqual(efinanceira_mov.fingerprint(self.args, MOV), first)

    def test_the_digest_is_byte_exact_a_comment_changes_it(self):
        copy = Path(self.folder.name) / "catalog"
        shutil.copytree(CATALOG / homologate.document_dir(MOV), copy / homologate.document_dir(MOV))
        self.args.catalog = str(copy)
        before = efinanceira_mov.fingerprint(self.args, MOV)
        template = copy / homologate.document_dir(MOV) / "template.tpl"
        template.write_bytes(template.read_bytes() + b" ")
        self.assertNotEqual(efinanceira_mov.fingerprint(self.args, MOV), before)

    def test_different_catalog_and_bindings_roots_are_refused_unless_said_on_purpose(self):
        other = Path(self.folder.name) / "bindings"
        other.mkdir()
        self.args.bindings = str(other)
        with self.assertRaises(SystemExit):
            with contextlib.redirect_stderr(io.StringIO()) as err:
                efinanceira_mov.check_roots(self.args)
        self.assertIn("--distinct-roots", err.getvalue())
        self.assertIn(str(other), err.getvalue())
        self.assertIn(str(CATALOG), err.getvalue())
        self.args.distinct_roots = True
        efinanceira_mov.check_roots(self.args)
        self.args.distinct_roots = False
        self.args.bindings = str(CATALOG)
        efinanceira_mov.check_roots(self.args)

    def test_a_generation_approved_before_the_digest_is_judged_by_version_and_says_so(self):
        self.rep.add_generation("sub-fin", self.PARAMS, {"1|11111111111": "a", "1|22222222222": "b"}, status="Final")
        self.assertEqual(self.entry(self.generation()), 0, self.stdout)
        self.assertIn("só pela versão (aprovada antes da impressão digital)", self.stdout)

    def test_an_approved_generation_of_another_institution_is_not_reused(self):
        self.rep.subscriptions = [{"id": "sub-other", "documentId": MOV, "institutionId": "inst-2", "status": "active"}]
        self.rep.add_generation("sub-other", self.PARAMS, {"1|11111111111": "a", "1|22222222222": "b"}, status="Final")
        self.rep.plan = {"children": {"1|11111111111": "a", "1|22222222222": "b"}}
        self.assertEqual(self.entry(self.generation()), 0, self.stdout)
        self.assertEqual(len(self.rep.posts("/v1/regulatory/subscriptions/sub-fin/generations")), 1)

    def test_an_approved_generation_judged_in_place_keeps_its_warnings(self):
        warned = [{"id": "conta-sem-titular", "count": 1}]
        self.rep.add_generation("sub-fin", self.PARAMS, {"1|11111111111": "a", "1|22222222222": "b"}, status="Final",
                                warnings=warned)
        self.assertEqual(self.entry(self.generation(warnings=warned)), 0, self.stdout)
        self.assertIn("(a aprovada antes)", self.stdout)

    def test_a_newer_narrowed_generation_is_not_taken_for_the_whole_month(self):
        self.rep.add_generation("sub-fin", self.PARAMS, {"1|11111111111": "a", "1|22222222222": "b"}, status="Final")
        self.rep.add_generation("sub-fin", self.PARAMS, {"1|11111111111": "a"}, status="Final",
                                only=[["1", "11111111111"]])
        self.assertEqual(self.entry(self.generation()), 0, self.stdout)
        self.assertEqual(self.rep.posts("/v1/regulatory/subscriptions/"), [])
        self.assertIn("2 filho(s)", self.stdout)

    def test_a_narrowed_generation_is_not_reused_for_the_whole_month(self):
        self.rep.add_generation("sub-fin", self.PARAMS, {"1|11111111111": "a"}, status="Final",
                                only=[["1", "11111111111"]])
        self.rep.plan = {"children": {"1|11111111111": "a", "1|22222222222": "b"}}
        self.assertEqual(self.entry(self.generation()), 0, self.stdout)
        self.assertEqual(len(self.rep.posts("/v1/regulatory/subscriptions/")), 1)

    def test_rerun_skipped_asks_again_and_every_key_must_be_rpt_0197(self):
        self.rep.add_generation("sub-fin", self.PARAMS, {"1|11111111111": "a", "1|22222222222": "b"}, status="Final")
        self.rep.plan = {"children": {}, "skipped": [{"splitKey": ["1", "11111111111"], "code": "RPT-0197"},
                                                     {"splitKey": ["1", "22222222222"], "code": "RPT-0197"}]}
        self.assertEqual(self.entry(self.generation(rerun="skipped")), 0, self.stdout)
        self.assertEqual(len(self.rep.posts("/v1/regulatory/subscriptions/")), 1)

    def test_rerun_skipped_fails_when_a_key_is_created_again(self):
        self.rep.add_generation("sub-fin", self.PARAMS, {"1|11111111111": "a", "1|22222222222": "b"}, status="Final")
        self.rep.plan = {"children": {"1|22222222222": "b"},
                         "skipped": [{"splitKey": ["1", "11111111111"], "code": "RPT-0197"}]}
        self.assertEqual(self.entry(self.generation(rerun="skipped")), 1)
        self.assertIn("criou 1 filho(s)", self.stdout)

    def test_a_child_missing_from_the_gabarito_is_a_mais_and_nothing_is_approved(self):
        self.rep.plan = {"children": {"1|11111111111": "a", "1|22222222222": "b", "1|33333333333": "c"}}
        self.assertEqual(self.entry(self.generation()), 1)
        self.assertIn("filho a mais 1|33333333333", self.stdout)
        self.assertEqual(self.rep.posts("/v1/regulatory/generations/"), [])

    def test_a_child_the_gabarito_says_absent_fails_when_generated(self):
        self.rep.plan = {"children": {"1|11111111111": "a", "1|22222222222": "b", "1|33333333333": "c"}}
        self.assertEqual(self.entry(self.generation(absent=["1|33333333333"])), 1)
        self.assertIn("1|33333333333 está no gabarito como ausente", self.stdout)

    def test_a_missing_child_and_a_wrong_value_fail(self):
        self.rep.plan = {"children": {"1|11111111111": "z"}}
        self.assertEqual(self.entry(self.generation()), 1)
        self.assertIn("falta o filho 1|22222222222", self.stdout)
        self.assertIn("1|11111111111: v: gerado z, esperado a", self.stdout)

    def test_a_skipped_key_mismatch_fails(self):
        self.rep.plan = {"children": {"1|11111111111": "a", "1|22222222222": "b"},
                         "skipped": [{"splitKey": ["2", "99999999000199"], "code": "RPT-0275"}]}
        doc = self.generation(skipped=[{"key": "2|88888888000188", "code": "RPT-0275"}])
        self.assertEqual(self.entry(doc), 1)
        self.assertIn("a chave 2|88888888000188 devia ser pulada com RPT-0275", self.stdout)
        self.assertIn("a chave 2|99999999000199 foi pulada com RPT-0275, e o gabarito não a pula", self.stdout)

    def test_warnings_are_judged_by_id_count_and_values(self):
        self.rep.plan = {"children": {"1|11111111111": "a", "1|22222222222": "b"},
                         "warnings": [{"id": "conta-sem-titular", "count": 2, "values": ["b", "a"], "message": "m"},
                                      {"id": "sem-abertura", "count": 1, "message": "m"}]}
        doc = self.generation(warnings=[{"id": "conta-sem-titular", "count": 2, "values": ["a", "b"]}])
        self.assertEqual(self.entry(doc), 1)
        self.assertIn("aviso a mais sem-abertura", self.stdout)
        self.assertNotIn("conta-sem-titular", self.stdout.split("aviso a mais")[0].split("\n", 1)[1])

    def test_a_refused_generation_is_asked_on_the_generations_route(self):
        rep = mock.Mock()
        rep.call.return_value = (400, {"code": "RPT-0264", "detail": "only does not fit the grain"})
        doc = self.generation(only=["1|1", "1|1"], refused={"status": 400, "code": "RPT-0264"})
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            failures = efinanceira_mov.run_entry(rep, self.lg, self.args, doc, "inst-1", self.run_state)
        self.assertEqual(failures, 0, out.getvalue())
        method, path, body = rep.call.call_args[0][:3]
        self.assertEqual(path, "/v1/regulatory/subscriptions/sub-fin/generations")
        self.assertEqual(body["only"], [["1", "1"], ["1", "1"]])

    def test_a_month_not_closed_is_refused_until_it_closes(self):
        rep = mock.Mock()
        rep.call.return_value = (400, {"code": "RPT-0140", "detail": "'2099-01' names a period that has not closed"})
        doc = self.generation(parameters={"anoMesCaixa": "2099-01", "indRetificacao": "1"})
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            failures = efinanceira_mov.run_entry(rep, self.lg, self.args, doc, "inst-1", self.run_state)
        self.assertEqual(failures, 0, out.getvalue())
        self.assertIn("recusa esperada", out.getvalue())
        self.assertEqual(rep.call.call_args[0][1], "/v1/regulatory/subscriptions/sub-fin/generations")
        # Once the month closes, the same entry is generated and judged.
        self.rep.plan = {"children": {"1|11111111111": "a", "1|22222222222": "b"}}
        with mock.patch.object(homologate, "period_closed", return_value=True):
            self.assertEqual(self.entry(self.generation(parameters={"anoMesCaixa": "2099-01",
                                                                    "indRetificacao": "1"})), 0, self.stdout)
        self.assertEqual(len(self.rep.posts("/v1/regulatory/subscriptions/sub-fin/generations")), 1)

    # -- results -----------------------------------------------------------
    def cad_original(self, **extra):
        rid = self.rep.add_report(CAD, **extra)
        self.run_state["subscriptions"][CAD] = "sub-declarante"
        self.run_state.setdefault("labels", {})["original"] = {"document": CAD, "report": rid}
        return rid

    def test_a_json_result_is_imported_then_a_second_import_is_a_duplicate(self):
        rid = self.cad_original()
        doc = {"action": "results", "label": "json", "form": "json", "counts": {"accepted": 1},
               "events": [{"of": "original", "status": "accepted", "receipt": "1-01-001-2026-1"}]}
        self.assertEqual(self.entry(doc), 0, self.stdout)
        self.assertEqual(self.rep.reports[rid]["regulatorResult"]["source"], "api")
        self.assertEqual(self.entry(doc), 0, self.stdout)
        self.assertIn("duplicate 1", self.stdout)

    def test_an_answer_that_differs_from_the_gabarito_fails(self):
        self.cad_original(regulatorResult={"status": "accepted", "receipt": "9-01-001-2026-9", "source": "api"})
        doc = {"action": "results", "label": "json", "form": "json",
               "events": [{"of": "original", "status": "accepted", "receipt": "1-01-001-2026-1"}]}
        self.assertEqual(self.entry(doc), 1)
        self.assertIn("counts.conflict 1, esperado 0", self.stdout)
        self.assertIn("o relatório guarda", self.stdout)

    def test_an_expected_item_outcome_is_looked_up_in_the_answer(self):
        self.cad_original(status="Draft")
        doc = {"action": "results", "label": "json", "form": "json",
               "events": [{"of": "original", "status": "accepted", "receipt": "1-01-001-2026-1", "outcome": "notFinal"},
                          {"eventId": "ID000000000000000001", "status": "refused", "outcome": "unknownEvent"}]}
        self.assertEqual(self.entry(doc), 0, self.stdout)

    def test_a_csv_writes_one_row_per_occurrence(self):
        rid = self.cad_original()
        doc = {"action": "results", "label": "csv", "form": "csv",
               "events": [{"of": "original", "status": "refused", "code": "MS1212",
                           "occurrences": [{"code": "MS1005", "message": "a"}, {"kind": "warning", "code": "MS1009"}]}]}
        self.assertEqual(self.entry(doc), 0, self.stdout)
        text = Path(self.folder.name, "resultados-csv-1.csv").read_text().splitlines()
        self.assertEqual(text[0], "eventId;status;receipt;processedAt;code;message;occurrenceKind;occurrenceCode;"
                                  "occurrenceMessage")
        self.assertEqual([r.split(";")[6:8] for r in text[1:]], [["error", "MS1005"], ["warning", "MS1009"]])
        self.assertEqual(self.rep.reports[rid]["regulatorResult"]["source"], "csv")

    def test_without_filing_event_id_json_names_the_value_and_a_return_the_receita_id(self):
        self.rep.prefix = ""
        rid = self.cad_original()
        value = self.rep.reports[rid]["generatedIds"][0]["value"]
        self.assertEqual(efinanceira_mov.resolve_target(self.rep, self.run_state, {"of": "original"}, "json")[2], value)
        self.assertEqual(efinanceira_mov.resolve_target(self.rep, self.run_state, {"of": "original"}, "return-xml")[2],
                         "ID" + value)

    @unittest.skipUnless((RETURN_SCHEMAS / "retornoEvento-v1_5_0.xsd").exists(),
                         "os XSDs do retorno não estão em HOMOLOGATION_CATALOG")
    @unittest.skipUnless(homologate.shutil.which("xmllint"), "xmllint não está instalado")
    def test_return_files_of_both_lot_versions_pass_the_xsds_and_import(self):
        for lot in ("v1_1_0", "v1_0_0"):
            with self.subTest(lot=lot):
                self.rep = FakeRegulatory()
                rid = self.cad_original()
                doc = {"action": "results", "label": "xml-" + lot, "form": "return-xml", "lot": lot,
                       "events": [{"of": "original", "status": "accepted", "receipt": "1001-01-001-2026-1"}]}
                self.assertEqual(self.entry(doc), 0, self.stdout)
                self.assertEqual(self.rep.reports[rid]["regulatorResult"]["receipt"], "1001-01-001-2026-1")
                sent = Path(self.folder.name, "retorno-xml-%s-1.xml" % lot).read_text()
                self.assertIn("retornoLoteEventosAssincrono/%s" % lot, sent)

    @unittest.skipUnless((RETURN_SCHEMAS / "retornoEvento-v1_5_0.xsd").exists(),
                         "os XSDs do retorno não estão em HOMOLOGATION_CATALOG")
    @unittest.skipUnless(homologate.shutil.which("xmllint"), "xmllint não está instalado")
    def test_a_return_file_that_fails_the_xsd_stops_the_run_before_anything_is_imported(self):
        self.cad_original()
        doc = {"action": "results", "label": "ruim", "form": "return-xml",
               "events": [{"of": "original", "status": "accepted", "receipt": "sem-forma-de-recibo"}]}
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()) as err:
            self.entry(doc)
        self.assertIn("não passa no XSD", err.getvalue())
        self.assertEqual(self.rep.posts("/v1/regulatory/results"), [])

    @unittest.skipUnless((RETURN_SCHEMAS / "retornoEvento-v1_5_0.xsd").exists(),
                         "os XSDs do retorno não estão em HOMOLOGATION_CATALOG")
    @unittest.skipUnless(homologate.shutil.which("xmllint"), "xmllint não está instalado")
    def test_a_v1_0_0_lot_keeps_the_numeric_cnpj(self):
        events = [{"eventId": "ID000000000000000001", "status": "accepted", "receipt": "1-01-001-2026-1"}]
        data = efinanceira_mov.return_lot("EF9J2K7A000114", events, "v1_0_0", 1)
        self.assertTrue(efinanceira_mov.return_problems(str(CATALOG), data, "v1_0_0"))
        data = efinanceira_mov.return_lot("EF9J2K7A000114", events, "v1_1_0", 1)
        self.assertEqual(efinanceira_mov.return_problems(str(CATALOG), data, "v1_1_0"), [])

    # -- exclusions --------------------------------------------------------
    def test_an_exclusion_is_filed_approved_accepted_and_marks_the_excluded_filing(self):
        rid = self.cad_original(regulatorResult={"status": "accepted", "receipt": "1-01-001-2026-1", "source": "api"})
        doc = {"action": "exclusion", "documentId": EXCLUSAO, "label": "exclui", "of": "original", "approve": True,
               "elements": {"v": "exclusao"}, "result": {"form": "json", "receipt": "2-01-001-2026-2"}}
        self.assertEqual(self.entry(doc), 0, self.stdout)
        exclusion = self.run_state["labels"]["exclui"]["report"]
        self.assertEqual(self.rep.reports[rid]["excludedByReportId"], exclusion)
        self.assertEqual(self.rep.reports[exclusion]["status"], "Final")
        self.assertEqual(len(self.rep.posts("/v1/regulatory/reports/%s/exclusion-filing" % rid)), 1)
        # A second run finds the standing exclusion and files nothing.
        self.assertEqual(self.entry(doc), 0, self.stdout)
        self.assertEqual(len(self.rep.posts("/v1/regulatory/reports/%s/exclusion-filing" % rid)), 1)
        self.assertIn("(a aprovada antes)", self.stdout)

    def test_an_exclusion_whose_acceptance_does_not_mark_fails(self):
        rid = self.cad_original(regulatorResult={"status": "accepted", "receipt": "1-01-001-2026-1", "source": "api"})
        original_apply = self.rep.apply
        self.rep.apply = lambda item, source: (self.rep.reports[rid].pop("excludedAt", None),
                                               self.rep.reports[rid].pop("excludedByReportId", None),
                                               original_apply(item, source),
                                               self.rep.reports[rid].pop("excludedAt", None))[2]
        doc = {"action": "exclusion", "documentId": EXCLUSAO, "label": "exclui", "of": "original", "approve": True,
               "elements": {"v": "exclusao"}, "result": {"form": "json", "receipt": "2-01-001-2026-2"}}
        self.assertEqual(self.entry(doc), 1)
        self.assertIn("não ficou marcado", self.stdout)

    def test_marks_check_the_filing_an_accepted_typed_exclusion_names(self):
        target = self.cad_original(regulatorResult={"status": "accepted", "receipt": "1-01-001-2026-1"})
        exclusion = self.rep.add_report(EXCLUSAO)
        self.run_state["labels"]["digitada"] = {"document": EXCLUSAO, "report": exclusion}
        self.run_state["subscriptions"][EXCLUSAO] = "sub-exclusao"
        doc = {"action": "results", "label": "aceite", "form": "json", "counts": {"accepted": 1},
               "events": [{"of": "digitada", "status": "accepted", "receipt": "2-01-001-2026-2"}],
               "marks": [{"of": "original", "by": "digitada"}]}
        self.assertEqual(self.entry(doc), 1)
        self.assertIn("devia ficar marcado excluído por digitada", self.stdout)
        self.assertNotIn("counts.", self.stdout)
        self.rep.reports[target].update(excludedAt="2026-11-25T00:00:00Z", excludedByReportId=exclusion)
        self.assertEqual(self.entry(doc), 0, self.stdout)

    def test_untouched_fails_when_a_filing_the_exclusion_does_not_name_is_marked(self):
        rid = self.cad_original(regulatorResult={"status": "accepted", "receipt": "1-01-001-2026-1", "source": "api"})
        other = self.rep.add_report(CAD, excludedAt="2026-11-25T00:00:00Z", excludedByReportId="x")
        self.run_state["labels"]["depois"] = {"document": CAD, "report": other}
        doc = {"action": "exclusion", "documentId": EXCLUSAO, "label": "exclui", "of": "original", "approve": True,
               "elements": {"v": "exclusao"}, "result": {"form": "json", "receipt": "2-01-001-2026-2"},
               "untouched": [{"of": "depois"}]}
        self.assertEqual(self.entry(doc), 1)
        self.assertIn("ficou marcado excluído", self.stdout)
        self.rep.reports[other].pop("excludedAt")
        self.rep.reports[other].pop("excludedByReportId")
        self.assertEqual(self.entry(doc), 0, self.stdout)
        self.assertTrue(self.rep.reports[rid].get("excludedAt"))

    def test_from_report_of_names_the_report_of_this_run(self):
        rid = self.cad_original()
        self.rep.preview = {"derivedParameters": [{"name": "contasAReportarCRS", "derived": "0", "used": "0",
                                                   "fromReportId": rid}], "warnings": []}
        doc = {"action": "preview", "documentId": "br.rfb.efinanceira-fechamento", "label": "previa",
               "parameters": {"semestre": "2026-06"},
               "derivedParameters": [{"name": "contasAReportarCRS", "derived": "0", "fromReportOf": "original"}]}
        self.assertEqual(self.entry(doc), 0, self.stdout)
        self.rep.preview["derivedParameters"][0]["fromReportId"] = "another"
        self.assertEqual(self.entry(doc), 1)

    # -- preview -----------------------------------------------------------
    def test_the_preview_is_judged_by_name_value_basis_count_and_note(self):
        self.rep.preview = {"derivedParameters": [{"name": "fechamentoMovOpFin", "derived": "1", "used": "1",
                                                   "basis": "approved", "counted": 6, "overridden": False,
                                                   "note": "no regulator result imported in reach: approved filings counted"}],
                            "warnings": []}
        doc = {"action": "preview", "documentId": "br.rfb.efinanceira-fechamento", "label": "previa",
               "parameters": {"semestre": "2026-06"}, "warnings": [],
               "derivedParameters": [{"name": "fechamentoMovOpFin", "used": "1", "basis": "approved", "counted": 6,
                                      "overridden": False, "noteContains": "approved filings counted"}]}
        self.assertEqual(self.entry(doc), 0, self.stdout)
        doc["derivedParameters"][0]["basis"] = "accepted"
        doc["derivedParameters"].append({"name": "contasAReportarCRS", "used": "0"})
        self.assertEqual(self.entry(doc), 1)
        self.assertIn("fechamentoMovOpFin: basis 'approved', esperado 'accepted'", self.stdout)
        self.assertIn("falta o parâmetro derivado contasAReportarCRS", self.stdout)


class MovOpFinEntries(unittest.TestCase):
    """check_entries stops a gabarito whose action entries cannot run, before anything is asked."""

    GEN = {"documentId": MOV, "label": "junho", "parameters": {"anoMesCaixa": "2026-06", "indRetificacao": "1"},
           "children": {"1|11111111111": {"elements": {}}}}

    def refuses(self, documents, says):
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()) as err:
            homologate.check_event_entries(documents)
        self.assertIn(says, err.getvalue())

    def results(self, *events, **extra):
        return dict({"action": "results", "label": "r", "form": "json", "events": list(events)}, **extra)

    def test_a_valid_gabarito_passes(self):
        homologate.check_event_entries([self.GEN, self.results({"of": "junho", "child": "1|11111111111",
                                                                "status": "accepted", "receipt": "1"},
                                                               counts={"accepted": 1})])

    def test_of_must_name_an_earlier_generated_entry(self):
        self.refuses([self.results({"of": "junho", "child": "1|11111111111", "status": "accepted"}), self.GEN],
                     "não é uma entrada listada antes")
        refused = dict(self.GEN, refused={"status": 400})
        self.refuses([refused, self.results({"of": "junho", "child": "1|11111111111", "status": "accepted"})],
                     "não gera uma entrega")

    def test_a_split_target_needs_a_declared_child(self):
        self.refuses([self.GEN, self.results({"of": "junho", "status": "accepted"})], "diga o filho em `child`")
        self.refuses([self.GEN, self.results({"of": "junho", "child": "1|99", "status": "accepted"})],
                     "não está em children")

    def test_counts_must_be_the_tally_of_the_outcomes(self):
        self.refuses([self.GEN, self.results({"of": "junho", "child": "1|11111111111", "status": "accepted"},
                                             counts={"accepted": 2})], "não é a soma")

    def test_children_and_absent_cannot_overlap_and_keys_are_tpni_ni(self):
        self.refuses([dict(self.GEN, absent=["1|11111111111"])], "está em children e em absent")
        self.refuses([dict(self.GEN, absent=["11111111111"])], "não é tpNI|NI")

    def test_an_unknown_action_or_form_stops(self):
        self.refuses([{"action": "delete", "label": "x"}], "action 'delete'")
        self.refuses([self.GEN, self.results({"of": "junho", "child": "1|11111111111", "status": "accepted"},
                                             form="pdf")], "form 'pdf'")


class ExpectedFailure(unittest.TestCase):
    """`failedWith`: a split entry whose whole generation the gabarito expects to end Failed."""

    GEN = {"documentId": MOV, "label": "novembro", "parameters": {"anoMesCaixa": "2026-11", "indRetificacao": "1"},
           "failedWith": ["has two kept rows with the same split key"]}

    def refuses(self, documents, says):
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()) as err:
            homologate.check_event_entries(documents)
        self.assertIn(says, err.getvalue())

    def test_the_gabarito_shape(self):
        homologate.check_event_entries([self.GEN])
        self.refuses([dict(self.GEN, failedWith=[])], "failedWith é a lista")
        self.refuses([dict(self.GEN, failedWith="has two")], "failedWith é a lista")
        self.refuses([dict(self.GEN, children={"1|11111111111": {"elements": {}}})], "sem filho")

    def test_a_failure_must_say_each_text(self):
        failed = {"status": "Failed", "failureReason": "dataset 'declarado' has two kept rows with the same split key"}
        self.assertEqual(efinanceira_mov.generation_problems(failed, self.GEN, 1), [])
        other = dict(failed, failureReason="something else")
        self.assertIn("a falha não diz", efinanceira_mov.generation_problems(other, self.GEN, 1)[0])
        done = {"status": "Done", "counts": {"kept": 1}}
        self.assertIn("espera Failed", efinanceira_mov.generation_problems(done, self.GEN, 1)[0])


class FakeV2Midaz(FakeMidaz):
    """The v2 transaction surface the CADOC 6209 scenario calls: create (direct, hold), commit,
    cancel, revert, the reversal read, the transaction read and PATCH, and the transaction routes."""

    PACKAGE_ROUTE = "tr-pacote"

    def __init__(self):
        super().__init__()
        self.txs, self.tx_routes, self.headers, self.patches = {}, {}, [], []
        self.version = "v4.7.0"
        self.fees_unavailable = 0  # the next N fee-list reads answer available false (deadline passed)
        self.fee_list = True  # False: TRANSACTION_FEE_ITEMS_ENABLED off, the fee list is never recorded
        # Rows of a PENDING hold, as Midaz v4.7.0 writes them: "routes" (validateRoutes on) a DEBIT and an
        # ON_HOLD credit, both on the debit account; "plain" (off) one ON_HOLD debit; "both" the old two-account shape.
        self.hold_layout = "routes"
        self.hold_rows = {}

    def call(self, method, path, body=None, idempotency=None, ok=(200, 201), headers=None):
        if method == "POST":
            self.headers.append((path, dict(headers or {}), idempotency))
        if method == "PATCH":
            self.patches.append((path, body))
        return super().call(method, path, body, idempotency, ok, headers)

    def posted(self, suffix):
        return [p for p in self.posts if p.endswith(suffix)]

    @staticmethod
    def principal(body):
        """The two principal rows, built from the legs the request carries (a revert carries none)."""
        if body.get("debits"):
            return [dict(type=kind, direction=side, accountAlias=leg["alias"], amount=leg["amount"],
                         routeId=leg["operationRouteId"])
                    for kind, side, legs in (("DEBIT", "debit", body["debits"]), ("CREDIT", "credit", body["credits"]))
                    for leg in legs]
        return [{"type": "DEBIT", "direction": "debit", "accountAlias": "@v2-ana", "amount": body.get("amount"), "routeId": "or-1"},
                {"type": "CREDIT", "direction": "credit", "accountAlias": "@external/BRL", "amount": body.get("amount"),
                 "routeId": "or-2"}]

    def make(self, body, status, parent=None):
        tx = {"id": self.new_id("tx"), "status": {"code": status}, "subType": (body.get("subType") or "").strip().lower() or None,
              "metadata": dict(body.get("metadata") or {}), "description": body.get("description"),
              "amount": body.get("amount"), "operations": self.principal(body)}
        if parent:
            tx["parentTransactionId"] = parent
        if body.get("routeId") == self.PACKAGE_ROUTE:
            tx["metadata"]["packageAppliedID"] = "pkg-1"
            tx["metadata"]["feeApplied"] = "true"
            tx["fees"] = {"items": [{"feeKey": "tarifa", "amount": "2.00", "outcome": "charged", "packageId": "pkg-1"}]}
            tx["amount"] = str(Decimal(body["amount"]) + 2)  # the total a fee answers, as Midaz does
            if not self.fee_list:
                tx["fees"] = {"recorded": False, "available": True, "items": []}
                tx["feesSkipped"] = False
                # Midaz v4.7.0 shape: operation amount is {value}, the total is an integer-style string.
                tx["amount"] = str(Decimal(body["amount"]) + 2)
                for o in tx["operations"]:
                    o["amount"] = {"value": str(Decimal(body["amount"]).normalize())}
                fee_amount = {"value": "2"}
            else:
                fee_amount = "2.00"
            tx["operations"] += [
                {"type": "DEBIT", "direction": "debit", "accountAlias": "@v2-ana", "amount": fee_amount, "routeId": "or-0-@v2-ana",
                 "metadata": {"feeLeg": "true"}},
                {"type": "CREDIT", "direction": "credit", "accountAlias": "@v2-receita", "amount": fee_amount,
                 "routeId": "or-2-@v2-receita", "metadata": {"feeLeg": "true", "source": "@v2-ana"}}]
        if status == "PENDING" and body.get("debits") and self.hold_layout != "both":
            alias, amount = body["debits"][0]["alias"], body["debits"][0]["amount"]
            route_id = body["debits"][0]["operationRouteId"]
            if self.hold_layout == "routes":
                tx["operations"] = [{"type": "DEBIT", "direction": "debit", "accountAlias": alias, "amount": amount, "routeId": route_id},
                                    {"type": "ON_HOLD", "direction": "credit", "accountAlias": alias, "amount": amount, "routeId": route_id}]
            else:
                tx["operations"] = [{"type": "ON_HOLD", "direction": "debit", "accountAlias": alias, "amount": amount, "routeId": route_id}]
        if body.get("debits"):
            # The v2 answer carries the submitted accounts as the debit and credit lists; a fee adds its two legs to them.
            tx["debit"] = [l["alias"] for l in body["debits"]]
            tx["credit"] = [l["alias"] for l in body["credits"]]
            if body.get("routeId") == self.PACKAGE_ROUTE:
                tx["debit"].append("@v2-ana")
                tx["credit"].append("@v2-receita")
        if status == "PENDING":
            self.hold_rows[tx["id"]] = len(tx["operations"])
        self.txs[tx["id"]] = tx
        return tx

    def answer(self, method, path, body):
        route = path.partition("?")[0]
        if route == "/version":
            return 200, {"version": self.version}
        if route == "/v2/transactions/direct" and method == "POST":
            return 201, self.make(body, "CREATED")
        if route == "/v2/transactions/hold" and method == "POST":
            return 201, self.make(body, "PENDING")
        if route.startswith(V1 + "/transaction-routes/") and method == "GET":
            return 200, self.tx_routes[route.rsplit("/", 1)[1]]
        if route == V1 + "/transactions" and method == "GET":
            return 200, {"items": list(self.txs.values())}
        if route == V1 + "/transaction-routes":
            if method == "GET":
                return 200, {"items": list(self.tx_routes.values())}
            created = dict(body, id=self.new_id("tr"))
            self.tx_routes[created["id"]] = created
            return 201, created
        if route.startswith(V2 + "/transactions/"):
            parts = route[len(V2 + "/transactions/"):].split("/")
            tx = self.txs[parts[0]]
            if len(parts) == 1 and method == "GET":
                # The create answers CREATED; the stored row of a direct is APPROVED.
                return 200, dict(tx, status={"code": "APPROVED"}) if tx["status"]["code"] == "CREATED" else tx
            if len(parts) == 1 and method == "PATCH":
                return self.patch(tx, body, v1=False)
            if parts[1] == "fees" and method == "GET":
                if self.fees_unavailable > 0:
                    self.fees_unavailable -= 1
                    return 200, {"recorded": False, "available": False, "items": []}
                return 200, tx.get("fees") or {"recorded": False, "available": True, "items": []}
            if parts[1] == "reversal":
                child = next((t for t in self.txs.values() if t.get("parentTransactionId") == tx["id"]), None)
                return 200, {"reverted": bool(child), "reversalTransactionId": child and child["id"]}
            if parts[1] in ("commit", "cancel") and method == "POST":
                tx["status"] = {"code": "APPROVED" if parts[1] == "commit" else "CANCELED"}
                # validateRoutes layout: a hold has 2 rows, its commit or cancel adds 2.
                tx["operations"] = tx["operations"][:self.hold_rows.get(tx["id"], 2)] + [
                    {"type": "ON_HOLD" if parts[1] == "commit" else "RELEASE", "direction": "debit",
                     "accountAlias": "@v2-ana", "amount": tx["amount"], "routeId": "or-1"},
                    {"type": "CREDIT", "direction": "credit", "accountAlias": "@external/BRL" if parts[1] == "commit" else "@v2-ana",
                     "amount": tx["amount"], "routeId": "or-2"}]
                return 201, tx
            if parts[1] == "revert" and method == "POST":
                child = self.make({"metadata": tx["metadata"], "subType": tx["subType"], "amount": tx["amount"]},
                                  "APPROVED", parent=tx["id"])
                child["operations"] = list(tx["operations"])
                return 201, child
        if route.startswith(V1 + "/transactions/") and method == "PATCH":
            return self.patch(self.txs[route.rsplit("/", 1)[1]], body, v1=True)
        if route.startswith(V1 + "/transactions/") and method == "GET":
            return 200, self.txs[route.rsplit("/", 1)[1]]
        return super().answer(method, path, body)

    def patch(self, tx, body, v1):
        """Midaz's merge patch: no metadata key leaves it; null clears it on v1 and leaves it on v2;
        a key sent as null is deleted."""
        if body.get("description"):
            tx["description"] = body["description"]
        if "metadata" in body:
            if body["metadata"] is None:
                if v1:
                    tx["metadata"] = {k: v for k, v in tx["metadata"].items() if k == "packageAppliedID"}
            else:
                merged = dict(tx["metadata"], **body["metadata"])
                tx["metadata"] = {k: v for k, v in merged.items() if v is not None}
        return 200, tx


def v2_scenario(**over):
    legs = {"debit": "@v2-ana", "credit": "@external/BRL"}
    route = lambda product, name=None: dict({"cadoc6209Produto": product, "cadoc6209Operacao": "fora",
                                             "cadoc6209Emprestimo": "fora"}, **({"name": name} if name else {}))
    canal = {"subType": "App ", "canal": "app"}
    sc = {
        "organization": {"legalName": "Org V2", "legalDocument": "62090410000128"},
        "ledger": "v2", "transactionApi": "v2", "homologacaoPrefix": "6209-V2-VR",
        "holders": [], "canalPatch": {"target": "M1", "probe": "F", "canal": "app", "flip": "k51-patch-teste"},
        "accounts": [{"alias": "@v2-ana", "type": "deposit", "code": "4111000005", "name": "Ana", "papel": "principal"},
                     {"alias": "@external/BRL", "type": "external", "code": "4993000003", "name": "Ext", "papel": "principal"},
                     {"alias": "@v2-receita", "type": "revenue", "code": "7179900003", "name": "Rec", "papel": "tarifa"}],
        "packages": [{"key": "tarifa-pix", "label": "tarifa", "debit": "@v2-ana", "credit": "@external/BRL",
                      "feeAccount": "@v2-receita", "amount": "2.00", "route": route("09")}],
        "transactions": [
            dict(key="F", kind="direct", amount="100.00", description="aporte", debit="@external/BRL", credit="@v2-ana",
                 route=route("fora", "aporte"), **canal),
            dict(key="M1", kind="fee", amount="10.00", description="pix", package="tarifa-pix", **dict(legs, **canal)),
            dict(key="M2", kind="fee", amount="3.00", description="pix 2", package="tarifa-pix", **dict(legs, **canal)),
            dict(key="M2r", kind="revert", of="M2"),
            dict(key="M3", kind="hold", amount="5.00", description="ted", route=route("03", "ted"), **dict(legs, **canal)),
            dict(key="M3c", kind="commit", of="M3"),
            dict(key="M4", kind="hold", amount="4.00", description="ted 2", route=route("03", "ted"), **dict(legs, **canal)),
            dict(key="M4x", kind="cancel", of="M4"),
            dict(key="M5", kind="hold", amount="1.00", description="pix 3", route=route("09", "pix"), **dict(legs, **canal)),
            dict(key="M5c", kind="commit", of="M5", notBefore="2027-01-04"),
        ],
    }
    sc.update(over)
    return sc


class V2Fixture:
    """The shared fixture of the V2 scenario tests. Not a TestCase: a TestCase subclass of the test classes would run their tests twice."""

    def setUp(self):
        self.real_save_state = homologate.save_state
        patcher = mock.patch.object(homologate, "save_state")
        patcher.start()
        self.addCleanup(patcher.stop)
        self.out = io.StringIO()
        redirect = contextlib.redirect_stdout(self.out)
        redirect.__enter__()
        self.addCleanup(redirect.__exit__, None, None, None)
        sleeper = mock.patch.object(homologate.time, "sleep")
        sleeper.start()
        self.addCleanup(sleeper.stop)
        self.midaz = FakeV2Midaz()
        self.state = {"packages": {"tarifa-pix": {"id": "pkg-1", "route": FakeV2Midaz.PACKAGE_ROUTE, "ledger": LEDGER}}}

    def day(self, iso):
        patcher = mock.patch.object(efinanceira_mov, "today", return_value=iso)
        patcher.start()
        self.addCleanup(patcher.stop)

    def run_posting(self, sc=None, state=None):
        sc = sc or v2_scenario()
        lg = homologate.Ledger(self.midaz, sc, self.state if state is None else state)
        lg.org, lg.ledger = ORG, LEDGER
        lg.routes = {a["alias"]: "or-%s-%s" % (i, a["alias"]) for i, a in enumerate(sc["accounts"])}
        efinanceira_mov.Crm(lg).post_transactions()
        return lg

    def entry(self, key):
        return self.state["transactions"][key]

    def refused(self, sc):
        err = io.StringIO()
        with contextlib.redirect_stderr(err), self.assertRaises(SystemExit):
            efinanceira_mov.check_scenario(sc)
        return err.getvalue()

    def patch_run(self):
        lg = homologate.Ledger(self.midaz, v2_scenario(), self.state)
        lg.org, lg.ledger = ORG, LEDGER
        efinanceira_mov.canal_patch(lg)

    def refuses(self, call, *args):
        err = io.StringIO()
        with contextlib.redirect_stderr(err), self.assertRaises(SystemExit):
            call(*args)
        return err.getvalue()


class Cadoc6209V2(V2Fixture, unittest.TestCase):
    """The V2 live scenario (K5.1): what the setup sends, that a rerun sends nothing twice, and the PATCH tests."""

    def test_the_example_scenarios_pass_the_check(self):
        for name in ("rotas", "sem-rotas"):
            sc = json.loads((HERE / "scenario" / ("cadoc6209-v2-%s.json" % name)).read_text(encoding="utf-8"))
            efinanceira_mov.check_scenario(sc)
            self.assertEqual(sc["validateRoutes"], name == "rotas")
            self.assertTrue(homologate.cnpj_check(sc["organization"]["legalDocument"]))

    def test_the_two_scenarios_are_two_organizations(self):
        docs = [json.loads((HERE / "scenario" / ("cadoc6209-v2-%s.json" % n)).read_text(encoding="utf-8")) for n in ("rotas", "sem-rotas")]
        for key in ("legalName", "legalDocument"):
            self.assertNotEqual(docs[0]["organization"][key], docs[1]["organization"][key])
        self.assertNotEqual(docs[0]["ledger"], docs[1]["ledger"])

    def test_cnpj_check_digits(self):
        self.assertTrue(homologate.cnpj_check("62090410000128"))
        self.assertFalse(homologate.cnpj_check("62090410000129"))
        self.assertFalse(homologate.cnpj_check("11111111111111"))
        self.assertFalse(homologate.cnpj_check("6209041000012"))

    def test_every_v2_create_sends_subtype_canal_and_the_ttl(self):
        self.day("2026-12-19")
        self.run_posting()
        creates = [(p, b) for p, b in self.midaz.bodies if p.startswith("/v2/transactions/")]
        self.assertEqual(len(creates), 6)  # F, M1, M2, M3, M4, M5
        for (path, body), key in zip(creates, ("F", "M1", "M2", "M3", "M4", "M5")):
            self.assertEqual(body["subType"], "App ", key)  # Midaz trims and lower-cases it
            self.assertEqual(body["metadata"]["canal"], "app", key)
            self.assertNotIn("transactionDate", body)
            self.assertEqual(body["metadata"]["homologacao"], "6209-V2-VR-" + key)
        self.assertTrue(all(h.get("X-TTL") == "3600" for p, h, i in self.midaz.headers if p.startswith("/v2/transactions/")))
        for key in ("M1", "M3", "M5"):
            self.assertEqual(self.entry(key)["subType"], "app")
            self.assertEqual(self.entry(key)["metadataCanal"], "app")

    def test_a_create_whose_answer_lacks_the_channel_fails(self):
        self.day("2026-12-19")
        original = self.midaz.make
        self.midaz.make = lambda body, status, parent=None: dict(original(body, status, parent), subType=None)
        err = io.StringIO()
        with contextlib.redirect_stderr(err), self.assertRaises(SystemExit):
            self.run_posting()
        self.assertIn("subType", err.getvalue())

    def test_holds_and_their_follow_ups_go_through_v2(self):
        self.day("2026-12-19")
        self.run_posting()
        self.assertEqual(len(self.midaz.posted("/hold")), 3)
        self.assertEqual(len(self.midaz.posted("/commit")), 1)
        self.assertEqual(len(self.midaz.posted("/cancel")), 1)
        self.assertEqual(len(self.midaz.posted("/revert")), 1)
        self.assertFalse([p for p in self.midaz.posts if p.startswith("/v1/") and "/transactions/" in p])
        self.assertEqual(self.midaz.txs[self.entry("M3")["id"]]["status"]["code"], "APPROVED")
        self.assertEqual(self.midaz.txs[self.entry("M4")["id"]]["status"]["code"], "CANCELED")
        self.assertEqual(self.entry("M2r")["parent"], self.entry("M2")["id"])

    def test_the_commit_of_the_last_hold_waits_for_its_day(self):
        self.day("2026-12-19")
        self.run_posting()
        self.assertEqual(self.midaz.txs[self.entry("M5")["id"]]["status"]["code"], "PENDING")
        self.assertNotIn("M5c", self.state["transactions"], "a commit not due is not recorded half done")
        self.assertEqual(len(self.midaz.posted("/commit")), 1, "only M3 committed")
        self.assertIn("adiado", self.out.getvalue())
        self.assertIn("2027-01-04", self.out.getvalue())

    def test_the_day_before_is_still_too_early_and_the_day_itself_commits_once(self):
        self.day("2027-01-03")
        self.run_posting()
        self.assertEqual(len(self.midaz.posted("/commit")), 1)
        self.day("2027-01-04")
        self.run_posting()
        self.assertEqual(len(self.midaz.posted("/commit")), 2)
        self.assertEqual(self.midaz.txs[self.entry("M5")["id"]]["status"]["code"], "APPROVED")
        self.assertTrue(self.entry("M5c")["finished"])
        self.assertEqual(self.entry("M5c")["id"], self.entry("M5")["id"])
        self.assertEqual(len(self.midaz.posted("/hold")), 3, "the January run held nothing again")
        self.assertEqual(len(self.midaz.txs), 7)

    def test_a_rerun_posts_nothing_twice(self):
        self.day("2026-12-19")
        self.run_posting()
        first = list(self.midaz.posts)
        self.run_posting()
        self.assertEqual(self.midaz.posts, first)

    def test_a_lost_finished_mark_does_not_commit_cancel_or_revert_again(self):
        self.day("2026-12-19")
        self.run_posting()
        first = list(self.midaz.posts)
        for key in ("M3c", "M4x", "M2r"):
            del self.state["transactions"][key]["finished"]
        self.run_posting()
        self.assertEqual(self.midaz.posts, first)
        self.assertEqual(self.entry("M2r")["id"], next(t["id"] for t in self.midaz.txs.values() if t.get("parentTransactionId")))

    def test_the_fee_goes_by_the_package_route_and_the_route_metadata_is_sent(self):
        self.day("2026-12-19")
        lg = self.run_posting()
        fee = next(b for p, b in self.midaz.bodies if b.get("metadata", {}).get("homologacao") == "6209-V2-VR-M1")
        self.assertEqual(fee["routeId"], FakeV2Midaz.PACKAGE_ROUTE)
        by_title = {r["title"]: r for r in self.midaz.tx_routes.values()}
        ted = next(r for t, r in by_title.items() if t.startswith("ted:"))
        self.assertEqual(ted["metadata"], {"cadoc6209Produto": "03", "cadoc6209Operacao": "fora", "cadoc6209Emprestimo": "fora"})
        pix = next(r for t, r in by_title.items() if t.startswith("pix:"))
        aporte = next(r for t, r in by_title.items() if t.startswith("aporte:"))
        self.assertEqual(pix["metadata"]["cadoc6209Produto"], "09")
        self.assertEqual(aporte["metadata"]["cadoc6209Produto"], "fora")
        self.assertEqual(len({ted["id"], pix["id"], aporte["id"]}), 3)

    def test_the_package_route_carries_its_metadata_and_an_operation_route_its_papel(self):
        class Routes(FakeV2Midaz):
            made = {}

            def answer(self, method, path, body):
                if path.endswith("/operation-routes") and method == "GET":
                    return 200, {"items": list(self.made.values())}
                if path.endswith("/operation-routes"):
                    self.made[body["title"]] = dict(body, id=self.new_id("or"))
                    return 201, self.made[body["title"]]
                if "/operation-routes/" in path and method == "GET":
                    return 200, next(r for r in self.made.values() if r["id"] == path.rsplit("/", 1)[1])
                return super().answer(method, path, body)
        midaz = Routes()
        sc = v2_scenario()
        lg = homologate.Ledger(midaz, sc, self.state)
        lg.org, lg.ledger = ORG, LEDGER
        lg.ensure_operation_routes()
        papeis = {b["title"].split()[1]: b["metadata"]["cadoc6209Papel"]
                  for p, b in midaz.bodies if p.endswith("/operation-routes")}
        self.assertEqual(papeis, {"@v2-ana": "principal", "@external/BRL": "principal", "@v2-receita": "tarifa"})
        self.assertEqual(set(self.state["operationRoutes"]), {"@v2-ana", "@external/BRL", "@v2-receita"})
        efinanceira_mov.Crm(lg).state["transactionRoutes"] = {}
        route = efinanceira_mov.Crm(lg).package_route(sc["packages"][0])
        self.assertEqual(midaz.tx_routes[route]["metadata"]["cadoc6209Produto"], "09")
        self.assertEqual(len(midaz.tx_routes[route]["operationRoutes"]), 3)

    def test_a_v2_create_without_subtype_or_canal_is_refused(self):
        for key in ("subType", "canal"):
            sc = v2_scenario()
            del sc["transactions"][1][key]
            self.assertIn(key, self.refused(sc))

    def test_fc7_values_are_checked_with_their_leading_zero(self):
        sc = v2_scenario()
        sc["transactions"][4]["route"]["cadoc6209Produto"] = "3"
        self.assertIn("cadoc6209Produto", self.refused(sc))
        sc = v2_scenario()
        sc["accounts"][0]["papel"] = "cliente"
        self.assertIn("papel", self.refused(sc))
        sc = v2_scenario()
        del sc["transactions"][0]["route"]
        self.assertIn("route", self.refused(sc))

    def test_not_before_is_a_date_on_a_follow_up_only(self):
        sc = v2_scenario()
        sc["transactions"][-1]["notBefore"] = "04/01/2027"
        self.assertIn("notBefore", self.refused(sc))
        sc = v2_scenario()
        sc["transactions"][0]["notBefore"] = "2027-01-04"
        self.assertIn("notBefore", self.refused(sc))

    def test_a_commit_not_due_yet_is_not_a_missing_transaction(self):
        self.day("2026-12-19")
        lg = self.run_posting()
        self.assertEqual(homologate.setup_missing(lg, self.state), [])
        self.day("2027-01-04")
        self.assertEqual(homologate.setup_missing(lg, self.state), ["M5c"])

    def test_the_postings_are_printed_with_the_fee_legs(self):
        self.day("2026-12-19")
        lg = self.run_posting()
        self.out.seek(0); self.out.truncate(0)
        efinanceira_mov.show_postings(lg)
        text = self.out.getvalue()
        self.assertIn("status APPROVED", text)
        self.assertIn("TARIFA pagador", text)
        self.assertIn("TARIFA receita", text)
        self.assertIn("or-2-@v2-receita", text)

    def test_the_version_and_the_ids_go_to_the_state(self):
        lg = homologate.Ledger(self.midaz, v2_scenario(), self.state)
        lg.org, lg.ledger = ORG, LEDGER
        efinanceira_mov.record_version(lg)
        efinanceira_mov.record_ids(lg)
        self.assertEqual(self.state["midazVersion"]["reported"], "v4.7.0")
        self.assertEqual((self.state["organization"], self.state["ledger"]), (ORG, LEDGER))
        self.assertIs(self.state["validateRoutes"], True)

    def test_the_patch_tests_run_apart_from_setup_and_record_each_read(self):
        self.day("2026-12-19")
        self.run_posting()
        self.assertEqual(self.midaz.patches, [], "setup patched a transaction")
        self.patch_run()
        rows = {r["step"]: r for r in self.state["patchTests"]}
        self.assertEqual(list(rows), ["alvo-troca", "alvo-volta", "sonda-escreve", "sonda-so-descricao",
                                      "sonda-metadata-nulo", "sonda-reescreve", "sonda-canal-nulo"])
        self.assertEqual(rows["alvo-troca"]["canalAfter"], "k51-patch-teste")
        self.assertEqual(rows["alvo-volta"]["canalAfter"], "app")
        self.assertEqual(rows["sonda-so-descricao"]["canalAfter"], "app")
        self.assertNotIn("canal", rows["sonda-metadata-nulo"]["metadataAfter"])
        self.assertTrue(rows["sonda-metadata-nulo"]["api"] == "v1" and rows["sonda-metadata-nulo"]["body"] == {"metadata": None})
        self.assertEqual(rows["sonda-reescreve"]["canalAfter"], "app", "the channel is written again before the null key")
        self.assertNotIn("canal", rows["sonda-canal-nulo"]["metadataAfter"])
        self.assertEqual(rows["sonda-canal-nulo"]["metadataAfter"]["homologacao"], "6209-V2-VR-F")
        self.assertTrue(all(r["match"] for r in rows.values()))
        self.assertEqual(self.midaz.patches[4][0], V1 + "/transactions/" + self.entry("F")["id"])

    def test_the_patch_tests_resume_and_never_repeat(self):
        self.day("2026-12-19")
        self.run_posting()
        calls = {"n": 0}
        real = self.midaz.patch
        def flaky(tx, body, v1):
            calls["n"] += 1
            if calls["n"] == 2:
                raise RuntimeError("the ledger restarted")
            return real(tx, body, v1)
        self.midaz.patch = flaky
        with self.assertRaises(RuntimeError):
            self.patch_run()
        self.assertEqual([r["step"] for r in self.state["patchTests"]], ["alvo-troca"])
        self.assertEqual(self.midaz.txs[self.entry("M1")["id"]]["metadata"]["canal"], "k51-patch-teste")
        self.midaz.patch = real
        self.patch_run()
        self.assertEqual(len(self.state["patchTests"]), 7)
        self.assertEqual(self.midaz.txs[self.entry("M1")["id"]]["metadata"]["canal"], "app")
        before = len(self.midaz.patches)
        self.patch_run()
        self.assertEqual(len(self.midaz.patches), before)


class Cadoc6209V2Guards(V2Fixture, unittest.TestCase):
    """What keeps a rerun, a lost state or a wrong target from posting twice or in the wrong place."""

    def test_a_v2_scenario_refuses_any_midaz_but_its_own(self):
        sc = v2_scenario(midaz="http://localhost:3002")
        homologate.v2_target_guard(sc, "http://localhost:3002/")
        self.assertIn("localhost:3002", self.refuses(homologate.v2_target_guard, sc, homologate.DEFAULT_MIDAZ))
        self.assertIn("\"midaz\"", self.refuses(homologate.v2_target_guard, v2_scenario(), "http://localhost:3002"))
        homologate.v2_target_guard({"ledger": "x"}, homologate.DEFAULT_MIDAZ)  # a scenario that names no Midaz is not bound

    def test_a_v1_scenario_that_names_its_midaz_is_bound_to_it(self):
        sc = {"ledger": "x", "midaz": "http://localhost:3002"}
        homologate.v2_target_guard(sc, "http://localhost:3002/")
        self.assertIn("localhost:3002", self.refuses(homologate.v2_target_guard, sc, homologate.DEFAULT_MIDAZ))

    def test_a_v1_scenario_with_check_cnpj_does_not_adopt_an_organization_with_another_cnpj(self):
        base = {"organization": {"legalName": "Org V1", "legalDocument": "62090410000128"}, "ledger": "x"}
        other = [{"id": "o-1", "legalName": "Org V1", "legalDocument": "11111111000111"}]
        for sc, adopts in ((dict(base, checkCnpj=True), False), (dict(base), True)):
            lg = homologate.Ledger(self.midaz, sc, {})
            lg.midaz = mock.Mock()
            lg.midaz.items.return_value = other
            if adopts:
                lg.ensure_organization(True)
                self.assertEqual(lg.org, "o-1")
            else:
                self.assertIn("já existe com o CNPJ 11111111000111, e o cenário declara 62090410000128; não a adoto",
                              self.refuses(lg.ensure_organization, True))

    def test_a_v1_lost_state_on_a_ledger_that_has_the_entries_is_refused(self):
        sc = {"ledger": "x", "homologacaoPrefix": "6209-V1-NR", "listFrom": "2026-07-01",
              "transactions": [{"key": "F", "debit": "@a", "credit": "@b"}, {"key": "P1", "debit": "@a", "credit": "@b"}]}
        lg = homologate.Ledger(mock.Mock(), sc, {})
        lg.org, lg.ledger = ORG, LEDGER
        self.assertIn("start_date=2026-07-01", lg.tx_list_path())
        entry = lambda i, key: {"id": i, "metadata": {"homologacao": "6209-V1-NR-" + key}}
        lg.midaz.items.return_value = [entry("tx-1", "F"), entry("tx-2", "P1"), {"id": "tx-9", "metadata": {"homologacao": "outro"}}]
        guard = lambda state: homologate.v2_existing_postings_guard(lg, state, sc)
        self.assertIn("perdido", self.refuses(guard, {}))
        said = self.refuses(guard, {"transactions": {"F": {"id": "tx-1", "finished": True}}})
        self.assertIn("perdido", said)
        # The message names the unknown entries (tag and id) and the two ways out.
        self.assertIn("6209-V1-NR-P1 (tx-2)", said)
        self.assertNotIn("tx-1)", said)
        self.assertIn("registre esses ids nele", said)
        self.assertIn("restaure a cópia de segurança", said)
        # Every unknown entry is listed, however many there are.
        lg.midaz.items.return_value = [entry("tx-%d" % i, "K%d" % i) for i in range(13)]
        said = self.refuses(guard, {})
        for i in range(13):
            self.assertIn("6209-V1-NR-K%d (tx-%d)" % (i, i), said)
        lg.midaz.items.return_value = [entry("tx-1", "F"), entry("tx-2", "P1"), {"id": "tx-9", "metadata": {"homologacao": "outro"}}]
        # The rerun the seed needs: the state records every entry the ledger holds.
        guard({"transactions": {"F": {"id": "tx-1"}, "P1": {"id": "tx-2"}}})
        lg.midaz.items.return_value = []
        guard({})  # an empty ledger passes

    def test_the_version_gate_refuses_another_version_unless_allowed(self):
        sc = v2_scenario(midazVersion="v4.7.0")
        homologate.v2_version_guard(self.midaz, sc, False)
        self.assertIn("v4.6.0", self.refuses(homologate.v2_version_guard, self.midaz, v2_scenario(midazVersion="v4.6.0"), False))
        homologate.v2_version_guard(self.midaz, v2_scenario(midazVersion="v4.6.0"), True)

    def test_a_dev_build_is_judged_by_the_tracer_flow_not_by_its_version_text(self):
        self.midaz.version = "dev"
        sc = v2_scenario(midazVersion="v4.7.0")
        self.assertEqual(homologate.v2_version_guard(self.midaz, sc, False), "dev")
        lg = homologate.Ledger(self.midaz, sc, self.state)
        lg.settings = {"accounting": {"validateRoutes": True}, "tracer": {"flow": "reserve"}}
        evidence = homologate.v2_version_fingerprint(lg, sc, "dev", False)
        self.assertEqual(evidence, {"reported": "dev", "declared": "v4.7.0", "fingerprint": "tracer.flow=reserve"})
        efinanceira_mov.record_version(lg)
        self.assertEqual(self.state["midazVersion"], evidence)
        # A ledger rolled back to v4.6.0 has no tracer.flow: it does not pass.
        old = homologate.Ledger(self.midaz, sc, {})
        old.settings = {"accounting": {"validateRoutes": True}}
        self.assertIn("tracer.flow", self.refuses(homologate.v2_version_fingerprint, old, sc, "dev", False))
        homologate.v2_version_fingerprint(old, sc, "dev", True)

    def test_expected_posting_follows_the_mode_and_the_follow_up(self):
        for routes, want in ((False, {"open": (1, "PENDING"), "commit": (3, "APPROVED"), "cancel": (2, "CANCELED")}),
                             (True, {"open": (2, "PENDING"), "commit": (4, "APPROVED"), "cancel": (4, "CANCELED")})):
            sc = v2_scenario(validateRoutes=routes)
            by_key = {t["key"]: t for t in sc["transactions"]}
            for hold, commit, cancel in (("M5", "M5c", None), ("M3", "M3c", None), ("M4", None, "M4x")):
                step = commit or cancel
                self.assertEqual(efinanceira_mov.expected_posting(sc, by_key[hold], by_key, {}), want["open"], (routes, hold))
                got = efinanceira_mov.expected_posting(sc, by_key[hold], by_key, {step: {"finished": True}})
                self.assertEqual(got, want["commit" if commit else "cancel"], (routes, hold))
            # before M5c runs the hold is open; once it ran, it is committed
            self.assertEqual(efinanceira_mov.expected_posting(sc, by_key["M5"], by_key, {"M5c": {}}), want["open"])

    def test_read_stable_reads_again_while_the_answer_is_cached(self):
        tx = {"id": "t1", "status": {"code": "APPROVED"}, "operations": [{}, {}]}
        reads = []

        class Fake:
            last_headers = {}

            def call(inner, method, path, *a, **k):
                reads.append(path)
                inner.last_headers = {"X-Cache-Hit": "true" if len(reads) <= 3 else "false"}
                return 200, tx

        crm = mock.Mock(midaz=Fake(), lp2="/lp2")
        got, complete = efinanceira_mov.read_stable(crm, "t1", 2, status="APPROVED")
        self.assertTrue(complete)
        self.assertEqual(len(reads), 4)  # 3 cached reads, then a clean one that agrees with the last count

    def test_the_version_evidence_is_kept_per_run(self):
        lg = homologate.Ledger(self.midaz, v2_scenario(), self.state)
        lg.org, lg.ledger = ORG, LEDGER
        times = [datetime.datetime(2026, 12, 19, 10, 0, tzinfo=datetime.timezone.utc),
                 datetime.datetime(2026, 12, 19, 11, 0, tzinfo=datetime.timezone.utc),
                 datetime.datetime(2027, 1, 4, 10, 0, tzinfo=datetime.timezone.utc)]
        for moment in times:
            with mock.patch.object(efinanceira_mov.datetime, "datetime", wraps=datetime.datetime) as fake:
                fake.now.return_value = moment
                efinanceira_mov.record_version(lg)
        runs = self.state["midazVersions"]
        self.assertEqual([r["runAt"][:10] for r in runs], ["2026-12-19", "2027-01-04"])
        self.assertEqual(self.state["midazVersion"]["reported"], "v4.7.0")
        self.state["midazVersion"] = None
        self.assertEqual(len(self.state["midazVersions"]), 2)

    def test_the_funding_has_no_channel_and_the_patch_flip_is_no_real_channel(self):
        base = pathlib.Path(__file__).parent / "scenario"
        for name in ("rotas", "sem-rotas", "ensaio-rotas", "ensaio-sem-rotas"):
            sc = json.loads((base / ("cadoc6209-v2-%s.json" % name)).read_text())
            funding = next(t for t in sc["transactions"] if t["key"] == "F")
            self.assertTrue(funding.get("noCanal"))
            self.assertNotIn("canal", funding)
            self.assertNotIn(sc["canalPatch"]["flip"], ("internet", "app", "01", "03"))

    def test_the_printout_names_every_difference_from_the_d3_matrix(self):
        self.day("2026-12-19")
        lg = self.run_posting()
        tx = self.midaz.txs[self.entry("M1")["id"]]
        for o in tx["operations"]:
            if (o.get("metadata") or {}).get("feeLeg") == "true":
                o["routeId"] = "or-errada"
        tx["status"] = {"code": "PENDING"}
        self.out.seek(0); self.out.truncate(0)
        efinanceira_mov.show_postings(lg)
        text = self.out.getvalue()
        self.assertIn("DIFERENÇA M1: status PENDING, o D3 espera APPROVED", text)
        self.assertIn("DIFERENÇA M1: perna de tarifa de @v2-receita com rota or-errada", text)

    def test_an_organization_with_the_name_but_another_cnpj_is_not_adopted(self):
        sc = v2_scenario()
        lg = homologate.Ledger(self.midaz, sc, {})
        lg.midaz = mock.Mock()
        lg.midaz.items.return_value = [{"id": "o-1", "legalName": "Org V2", "legalDocument": "11111111000111"}]
        self.assertIn("já existe com o CNPJ 11111111000111, e o cenário declara 62090410000128; não a adoto",
                              self.refuses(lg.ensure_organization, True))

    def test_the_state_is_written_whole_or_not_at_all(self):
        with tempfile.TemporaryDirectory() as d:
            old = homologate.STATE_PATH
            homologate.STATE_PATH = os.path.join(d, "x.state.json")
            real = self.real_save_state
            try:
                real({"a": 1})
                self.assertEqual(json.load(open(homologate.STATE_PATH)), {"a": 1})
                self.assertEqual(os.listdir(d), ["x.state.json"])
            finally:
                homologate.STATE_PATH = old

    def test_a_state_with_postings_is_never_cleared(self):
        text = self.refuses(homologate.v2_state_loss_guard, {"transactions": {"F": {"id": "tx-1", "finished": True}}})
        self.assertIn("F", text)
        homologate.v2_state_loss_guard({"transactions": {}})
        homologate.v2_state_loss_guard({})

    def test_a_lost_state_on_a_ledger_that_has_the_postings_is_refused(self):
        self.day("2026-12-19")
        lg = self.run_posting()
        guard = lambda state: homologate.v2_existing_postings_guard(lg, state, v2_scenario())
        self.assertIn("perdido", self.refuses(guard, {}))
        self.assertNotIn("outro prefixo", self.refuses(guard, {}))
        guard({"transactions": {"F": {"id": "tx-1"}}})  # a state with postings is not scanned
        other = homologate.Ledger(FakeV2Midaz(), v2_scenario(), {})
        other.org, other.ledger = ORG, LEDGER
        homologate.v2_existing_postings_guard(other, {}, v2_scenario())  # an empty ledger passes

    def test_after_the_cut_off_only_the_dated_commit_is_posted(self):
        self.day("2026-12-19")
        sc = v2_scenario(postBy="2026-12-31T21:00:00-03:00")
        late = datetime.datetime(2027, 1, 1, 0, 0, 1, tzinfo=datetime.timezone.utc)
        early = datetime.datetime(2026, 12, 31, 23, 0, tzinfo=datetime.timezone.utc)
        with mock.patch.object(efinanceira_mov, "now_utc", return_value=early):
            self.run_posting(sc)
        self.day("2027-01-04")
        with mock.patch.object(efinanceira_mov, "now_utc", return_value=late):
            self.run_posting(sc)
        self.assertTrue(self.entry("M5c")["finished"])
        # an unfinished December entry is refused, and named
        del self.state["transactions"]["M4x"]["finished"]
        del self.state["transactions"]["M5c"]
        self.midaz.txs[self.entry("M4")["id"]]["status"] = {"code": "PENDING"}
        with mock.patch.object(efinanceira_mov, "now_utc", return_value=late):
            text = self.refuses(self.run_posting, sc)
        self.assertIn("M4x", text)
        self.assertEqual(self.midaz.txs[self.entry("M4")["id"]]["status"]["code"], "PENDING")
        # the unfinished December entry does not block the dated commit
        self.assertTrue(self.entry("M5c")["finished"])
        self.assertEqual(self.midaz.txs[self.entry("M5")["id"]]["status"]["code"], "APPROVED")

    def late_rerun(self, sc, unfinish):
        """Run in December, forget `finished` of the given keys, rerun after the cut-off: the posts it sends."""
        self.day("2026-12-19")
        early = datetime.datetime(2026, 12, 31, 23, 0, tzinfo=datetime.timezone.utc)
        late = datetime.datetime(2027, 1, 1, 0, 0, 1, tzinfo=datetime.timezone.utc)
        with mock.patch.object(efinanceira_mov, "now_utc", return_value=early):
            self.run_posting(sc)
        for key in unfinish:
            del self.state["transactions"][key]["finished"]
        before = list(self.midaz.posts)
        self.day("2027-01-04")
        with mock.patch.object(efinanceira_mov, "now_utc", return_value=late):
            lg = self.run_posting(sc)
        return lg, self.midaz.posts[len(before):]

    def test_after_the_cut_off_an_entry_that_has_its_id_is_finished_by_reads_only(self):
        sc = v2_scenario(postBy="2026-12-31T21:00:00-03:00")
        _, sent = self.late_rerun(sc, ("F", "M1", "M3"))
        for key in ("F", "M1", "M3"):
            self.assertTrue(self.entry(key)["finished"], key)
        self.assertEqual([p for p in sent if not p.endswith("/commit")], [])  # only the dated M5c commit is sent

    def test_after_the_cut_off_a_commit_or_cancel_already_applied_is_recorded_not_posted(self):
        sc = v2_scenario(postBy="2026-12-31T21:00:00-03:00")
        _, sent = self.late_rerun(sc, ("M3c", "M4x"))
        self.assertTrue(self.entry("M3c")["finished"])
        self.assertTrue(self.entry("M4x")["finished"])
        self.assertEqual(self.entry("M3c")["id"], self.entry("M3")["id"])
        # the only commit sent is the dated one (M5c); the applied M3c and M4x sent nothing
        self.assertEqual([p for p in sent if p.endswith("/commit")], [p for p in sent if self.entry("M5")["id"] in p])
        self.assertEqual(len([p for p in sent if p.endswith("/commit")]), 1)
        self.assertEqual([p for p in sent if p.endswith("/cancel")], [])

    LATE = datetime.datetime(2027, 1, 1, 0, 0, 1, tzinfo=datetime.timezone.utc)

    def posted_in_december_and_january(self, sc):
        """Run in December, then in January (the dated commit goes out): the base of a late rerun."""
        self.day("2026-12-19")
        early = datetime.datetime(2026, 12, 31, 23, 0, tzinfo=datetime.timezone.utc)
        with mock.patch.object(efinanceira_mov, "now_utc", return_value=early):
            self.run_posting(sc)
        self.day("2027-01-04")
        with mock.patch.object(efinanceira_mov, "now_utc", return_value=self.LATE):
            self.run_posting(sc)

    def late_run(self, sc):
        with mock.patch.object(efinanceira_mov, "now_utc", return_value=self.LATE):
            return self.run_posting(sc)

    def test_after_the_cut_off_a_create_whose_id_was_never_saved_is_adopted_with_no_post(self):
        sc = v2_scenario(postBy="2026-12-31T21:00:00-03:00")
        self.posted_in_december_and_january(sc)
        posts = list(self.midaz.posts)
        lost = self.entry("M3")["id"]
        for key in ("M3", "M3c"):
            self.state["transactions"].pop(key)
        self.late_run(sc)
        self.assertEqual(self.midaz.posts, posts)
        self.assertEqual(self.entry("M3")["id"], lost)
        self.assertTrue(self.entry("M3")["finished"])
        self.assertTrue(self.entry("M3c")["finished"])
        self.assertIn("adotado", self.out.getvalue())

    def test_after_the_cut_off_a_create_that_is_not_in_midaz_is_named_late_and_not_posted(self):
        sc = v2_scenario(postBy="2026-12-31T21:00:00-03:00")
        self.posted_in_december_and_january(sc)
        posts = list(self.midaz.posts)
        gone = self.entry("M3")["id"]
        del self.midaz.txs[gone]
        for key in ("M3", "M3c"):
            self.state["transactions"].pop(key)
        text = self.refuses(self.late_run, sc)
        self.assertEqual(self.midaz.posts, posts)
        self.assertIn("M3", text)
        self.assertNotIn("que ainda não foi lançado", text)  # M3c is named late too, the run does not stop on it

    def test_after_the_cut_off_a_follow_up_whose_origin_has_no_id_is_named_late(self):
        sc = v2_scenario(postBy="2026-12-31T21:00:00-03:00")
        self.posted_in_december_and_january(sc)
        del self.midaz.txs[self.entry("M4")["id"]]
        for key in ("M4", "M4x"):
            self.state["transactions"].pop(key)
        text = self.refuses(self.late_run, sc)
        self.assertIn("M4x", text)
        self.assertNotIn("que ainda não foi lançado", text)

    def test_before_the_cut_off_a_follow_up_whose_origin_has_no_id_stops_the_run(self):
        self.day("2026-12-19")
        sc = v2_scenario(postBy="2026-12-31T21:00:00-03:00")
        sc["transactions"] = [t for t in sc["transactions"] if t["key"] != "M3"]
        early = datetime.datetime(2026, 12, 31, 23, 0, tzinfo=datetime.timezone.utc)
        with mock.patch.object(efinanceira_mov, "now_utc", return_value=early):
            self.assertIn("que ainda não foi lançado", self.refuses(self.run_posting, sc))

    def test_an_entry_finished_by_reads_after_the_cut_off_keeps_the_day_midaz_created_it(self):
        sc = v2_scenario(postBy="2026-12-31T21:00:00-03:00")
        self.posted_in_december_and_january(sc)
        december = self.state["runDate"]
        self.assertEqual(december, "2026-12-19")
        self.midaz.txs[self.entry("M3")["id"]]["createdAt"] = "2027-01-01T01:00:00.123456789Z"  # 22:00 of 31/12 in São Paulo
        del self.state["transactions"]["M3"]["finished"]
        del self.state["transactions"]["M3"]["runDate"]
        self.late_run(sc)
        self.assertEqual(self.entry("M3")["runDate"], "2026-12-31")
        self.assertEqual(self.state["runDate"], december)
        # without createdAt in the answer, a late finish still leaves the state's runDate alone
        self.state.pop("runDate")
        del self.state["transactions"]["F"]["finished"]
        self.late_run(sc)
        self.assertNotIn("runDate", self.state)

    def test_sp_date_reads_any_fraction_length_and_survives_a_zero_time(self):
        for frac in ("", ".1", ".12", ".1234", ".12345", ".123456789"):
            self.assertEqual(efinanceira_mov.sp_date("2027-01-01T01:00:00%sZ" % frac), "2026-12-31", frac)
        self.assertIsNone(efinanceira_mov.sp_date("0001-01-01T00:00:00Z"))

    def test_a_late_finish_with_a_five_digit_fraction_keeps_the_december_day(self):
        sc = v2_scenario(postBy="2026-12-31T21:00:00-03:00")
        self.posted_in_december_and_january(sc)
        self.midaz.txs[self.entry("M3")["id"]]["createdAt"] = "2027-01-01T01:00:00.12345Z"
        del self.state["transactions"]["M3"]["finished"]
        del self.state["transactions"]["M3"]["runDate"]
        self.late_run(sc)
        self.assertEqual(self.entry("M3")["runDate"], "2026-12-31")

    def test_after_the_cut_off_a_revert_already_made_is_adopted_and_one_not_made_is_not_posted(self):
        sc = v2_scenario(postBy="2026-12-31T21:00:00-03:00")
        _, sent = self.late_rerun(sc, ("M2r",))
        self.assertTrue(self.entry("M2r")["finished"])
        self.assertEqual([p for p in sent if p.endswith("/revert")], [])
        self.assertEqual(self.entry("M2r")["parent"], self.entry("M2")["id"])
        # now the reversal is gone: nothing is sent, and M2r is named late
        self.state["transactions"]["M2r"].pop("finished")
        child = next(i for i, t in self.midaz.txs.items() if t.get("parentTransactionId") == self.entry("M2")["id"])
        del self.midaz.txs[child]
        before = list(self.midaz.posts)
        text = self.refuses(self.late_run, sc)
        self.assertEqual(self.midaz.posts, before)
        self.assertIn("M2r", text)
        self.assertNotIn("finished", self.entry("M2r"))

    def test_the_ledger_report_without_routes_nets_a_canceled_hold_to_zero(self):
        sc = v2_scenario(validateRoutes=False)
        for t in sc["transactions"]:
            t["amount"] = {"M3": "1000.00", "M4": "500.00", "M5": "80.00"}.get(t["key"], t.get("amount"))
        state = {"transactions": {k: {"id": "tx-" + k, "finished": True} for k in ("M3", "M3c", "M4", "M4x")}}
        state["transactions"]["M5"] = {"id": "tx-M5"}
        op = lambda typ, direction, value, tx: {"type": typ, "direction": direction, "amount": {"value": value},
                                               "routeCode": "R", "transactionId": tx, "status": {"code": "APPROVED"}}
        ops = [op("ON_HOLD", "debit", "1000.00", "tx-M3"), op("DEBIT", "debit", "1000.00", "tx-M3"),
               op("CREDIT", "credit", "1000.00", "tx-M3"),
               op("ON_HOLD", "debit", "500.00", "tx-M4"), op("RELEASE", "credit", "500.00", "tx-M4"),
               op("ON_HOLD", "debit", "80.00", "tx-M5")]
        lg = mock.Mock(sc=sc, state=state)
        with mock.patch.object(homologate, "operations", return_value=ops):
            homologate.report_ledger(lg)
        text = self.out.getvalue()
        self.assertIn("a soma esperada é menos a soma dessas retenções: -1080.00", text)
        self.assertIn("soma créd-déb de todas as rubricas: -1080.00", text)
        self.assertIn("sem as linhas ON_HOLD e RELEASE: 0.00 (deve ser zero)", text)
        self.assertNotIn("DIFERENÇA", text)

    def test_a_third_version_read_of_the_day_with_another_fingerprint_adds_an_entry(self):
        lg = homologate.Ledger(self.midaz, v2_scenario(), self.state)
        lg.org, lg.ledger = ORG, LEDGER
        moments = [datetime.datetime(2026, 12, 19, h, 0, tzinfo=datetime.timezone.utc) for h in (10, 11, 12)]
        evidence = [{"reported": "dev", "declared": "v4.7.0", "fingerprint": "tracer.flow=reserve"}] * 2 + [
            {"reported": "dev", "declared": "v4.7.0", "fingerprint": "tracer.flow=other"}]
        for moment, item in zip(moments, evidence):
            lg.version_evidence = item
            with mock.patch.object(efinanceira_mov.datetime, "datetime", wraps=datetime.datetime) as fake:
                fake.now.return_value = moment
                efinanceira_mov.record_version(lg)
        runs = self.state["midazVersions"]
        self.assertEqual([r["fingerprint"] for r in runs], ["tracer.flow=reserve", "tracer.flow=other"])
        self.assertEqual(self.state["midazVersion"]["fingerprint"], "tracer.flow=other")

    def fee_legs(self, key="M1"):
        tx = self.midaz.txs[self.entry(key)["id"]]
        return tx, [o for o in tx["operations"] if (o.get("metadata") or {}).get("feeLeg") == "true"]

    def test_flag_off_the_fee_is_proven_by_the_legs(self):
        self.day("2026-12-19")
        self.midaz.fee_list = False
        self.run_posting()
        for key in ("M1", "M2"):
            self.assertTrue(self.entry(key)["finished"])
            self.assertEqual(self.entry(key)["feeProof"], "legs")
            self.assertIs(self.entry(key)["feeListRecorded"], False)
        self.assertIn("tarifa provada pelas pernas", self.out.getvalue())
        self.assertTrue(self.entry("M2r")["finished"])  # the revert needs no fee list

    def test_flag_off_an_unavailable_fee_list_is_retried_before_the_legs_proof(self):
        self.day("2026-12-19")
        self.midaz.fee_list = False
        self.midaz.fees_unavailable = 1
        self.run_posting()
        self.assertEqual(self.entry("M1")["feeProof"], "legs")
        self.assertIs(self.entry("M1")["feeListAvailable"], True)
        self.assertEqual(self.midaz.fees_unavailable, 0)

    def test_flag_off_a_fee_leg_without_value_fails_cleanly(self):
        self.day("2026-12-19")
        self.midaz.fee_list = False
        original = self.midaz.make

        def novalue(body, status, parent=None):
            tx = original(body, status, parent)
            for o in tx["operations"]:
                if (o.get("metadata") or {}).get("feeLeg") == "true":
                    o["amount"] = None
            return tx
        self.midaz.make = novalue
        self.assertIn("sem valor", self.refuses(self.run_posting))

    def test_flag_on_the_fee_is_proven_by_the_items(self):
        self.day("2026-12-19")
        self.run_posting()
        self.assertEqual(self.entry("M1")["feeProof"], "items")
        self.assertIs(self.entry("M1")["feeListRecorded"], True)

    def test_flag_off_a_wrong_revenue_route_fails(self):
        self.day("2026-12-19")
        self.midaz.fee_list = False
        original = self.midaz.make

        def wrong(body, status, parent=None):
            tx = original(body, status, parent)
            for o in tx["operations"]:
                if (o.get("metadata") or {}).get("feeLeg") == "true" and o["direction"] == "credit":
                    o["routeId"] = "or-outra"
            return tx
        self.midaz.make = wrong
        self.assertIn("rota or-outra", self.refuses(self.run_posting))
        self.assertNotIn("finished", self.entry("M1"))

    def test_flag_off_a_missing_payer_fee_leg_fails(self):
        self.day("2026-12-19")
        self.midaz.fee_list = False
        original = self.midaz.make

        def missing(body, status, parent=None):
            tx = original(body, status, parent)
            tx["operations"] = [o for o in tx["operations"]
                                if not ((o.get("metadata") or {}).get("feeLeg") == "true" and o["direction"] == "debit")]
            tx["operations"].append({"type": "DEBIT", "direction": "debit", "accountAlias": "@v2-ana", "amount": "0.01",
                                     "routeId": "or-1"})
            return tx
        self.midaz.make = missing
        self.assertIn("perna(s) de tarifa do pagador", self.refuses(self.run_posting))
        self.assertNotIn("finished", self.entry("M1"))

    def test_flag_off_the_rerun_of_an_entry_with_an_id_finishes_by_reads(self):
        self.day("2026-12-19")
        self.midaz.fee_list = False
        original = self.midaz.make

        def wrong(body, status, parent=None):
            tx = original(body, status, parent)
            for o in tx["operations"]:
                if (o.get("metadata") or {}).get("feeLeg") == "true" and o["direction"] == "credit":
                    o["routeId"] = "or-outra"
            return tx
        self.midaz.make = wrong
        self.refuses(self.run_posting)
        self.assertTrue(self.entry("M1").get("id"))
        self.assertNotIn("finished", self.entry("M1"))
        posts = list(self.midaz.posts)
        _, legs = self.fee_legs()
        for o in legs:
            if o["direction"] == "credit":
                o["routeId"] = "or-2-@v2-receita"
        self.midaz.make = original
        self.run_posting()
        self.assertEqual([p for p in self.midaz.posts[:len(posts)]], posts)
        self.assertEqual(len([b for p, b in self.midaz.bodies if p == "/v2/transactions/direct"
                              and b["metadata"]["homologacao"] == "6209-V2-VR-M1"]), 1)
        self.assertTrue(self.entry("M1")["finished"])
        self.assertEqual(self.entry("M1")["feeProof"], "legs")

    def test_a_failed_check_never_posts_again_even_after_the_idempotency_window(self):
        self.day("2026-12-19")
        original = self.midaz.make

        def zero(body, status, parent=None):
            tx = original(body, status, parent)
            if tx.get("fees"):
                tx["fees"] = {"items": [{"amount": "0.00", "outcome": "exempt"}]}
            return tx
        self.midaz.make = zero
        self.refuses(self.run_posting)
        posts = len(self.midaz.posted("/v2/transactions/direct"))
        self.day("2026-12-27")  # eight days later: Midaz would post a repeated key again
        self.refuses(self.run_posting)
        self.assertEqual(len(self.midaz.posted("/v2/transactions/direct")), posts, "the rerun sent a second POST")
        self.midaz.make = original
        for tx in self.midaz.txs.values():
            if tx.get("fees"):
                tx["fees"] = {"items": [{"feeKey": "tarifa", "amount": "2.00", "outcome": "charged", "packageId": "pkg-1"}]}
        self.run_posting()
        sent = [b["metadata"]["homologacao"] for p, b in self.midaz.bodies if p == "/v2/transactions/direct"]
        self.assertEqual(sent.count("6209-V2-VR-M1"), 1)
        self.assertTrue(self.entry("M1")["finished"])

    def test_a_create_whose_id_was_never_saved_is_adopted_by_its_tag(self):
        self.day("2026-12-19")
        self.run_posting()
        posts = list(self.midaz.posts)
        lost = self.entry("M3")["id"]
        self.state["transactions"].pop("M3")
        self.state["transactions"].pop("M3c")
        self.run_posting()
        self.assertEqual(self.midaz.posts, posts, "nothing was posted again")
        self.assertEqual(self.entry("M3")["id"], lost)
        self.assertTrue(self.entry("M3")["finished"])
        self.assertIn("adotado", self.out.getvalue())

    def test_two_transactions_with_the_same_tag_are_refused(self):
        self.day("2026-12-19")
        self.run_posting()
        twin = dict(self.midaz.txs[self.entry("M3")["id"]], id="tx-twin")
        self.midaz.txs["tx-twin"] = twin
        self.state["transactions"].pop("M3")
        self.assertIn("2 lançamentos", self.refuses(self.run_posting))

    def test_an_adopted_revert_is_recorded_like_a_made_one(self):
        self.day("2026-12-19")
        self.run_posting()
        made = dict(self.entry("M2r"))
        self.state["transactions"]["M2r"] = {}
        self.run_posting()
        for k in ("parent", "status", "subType", "metadataCanal", "id"):
            self.assertEqual(self.entry("M2r").get(k), made.get(k), k)

    def test_a_package_found_by_label_must_match_the_scenario(self):
        class Pkgs(FakeV2Midaz):
            def answer(self, method, path, body):
                if "/packages" in path and method == "GET":
                    return 200, {"items": [{"id": "pkg-9", "feeGroupLabel": "tarifa", "fees": {"tarifa": {
                        "routeFrom": "or-0-@v2-ana", "routeTo": "or-2-@v2-receita", "creditAccount": "@v2-receita",
                        "calculationModel": {"applicationRule": self.rule,
                                             "calculations": [{"type": self.kind, "value": self.value}]}}}}]}
                return super().answer(method, path, body)
        # (value, applicationRule, calculation type, passes): a percentage fee of 2 would charge 20.00 on 10.00.
        for value, rule, kind, passes in (("2.00", "flatFee", "flat", True), ("5.00", "flatFee", "flat", False),
                                          ("2", "percentual", "percentage", False), ("2.00", "percentual", "flat", False),
                                          ("2.00", "flatFee", "percentage", False)):
            midaz = Pkgs()
            midaz.value, midaz.rule, midaz.kind = value, rule, kind
            sc = v2_scenario()
            lg = homologate.Ledger(midaz, sc, {})
            lg.org, lg.ledger = ORG, LEDGER
            lg.routes = {a["alias"]: "or-%s-%s" % (i, a["alias"]) for i, a in enumerate(sc["accounts"])}
            crm = efinanceira_mov.Crm(lg)
            crm.state["operationRoutes"] = lg.routes
            if passes:
                crm.check_package(sc["packages"][0], midaz.answer("GET", "/packages", None)[1]["items"][0])
            else:
                self.assertIn("difere", self.refuses(crm.check_package, sc["packages"][0],
                                                     midaz.answer("GET", "/packages", None)[1]["items"][0]))

    def test_the_state_is_copied_out_with_an_index_of_both_organizations(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as dest:
            for name, org in (("a", "org-a"), ("b", "org-b")):
                path = pathlib.Path(tmp) / ("cenario-%s.state.json" % name)
                path.write_text(json.dumps({"organization": org, "ledger": "led-" + name, "validateRoutes": name == "a"}))
                with mock.patch.object(homologate, "STATE_PATH", str(path)), \
                        mock.patch.dict(os.environ, {homologate.STATE_COPY_ENV: dest}):
                    homologate.copy_state_out()
            index = json.loads((pathlib.Path(dest) / "index.json").read_text())
            self.assertEqual({v["organization"] for v in index.values()}, {"org-a", "org-b"})
            self.assertTrue((pathlib.Path(dest) / "cenario-a.state.json").exists())

    def test_the_fee_must_be_one_charged_item_of_the_package_amount(self):
        self.day("2026-12-19")
        original = self.midaz.make

        def zero(body, status, parent=None):
            tx = original(body, status, parent)
            if tx.get("fees"):
                tx["fees"] = {"items": [{"amount": "0.00", "outcome": "exempt"}]}
            return tx
        self.midaz.make = zero
        self.assertIn("tarifa", self.refuses(self.run_posting))
        self.assertFalse(self.state["transactions"]["M1"].get("finished"))
        self.assertTrue(self.state["transactions"]["M1"].get("id"), "the id is kept for the rerun")

    def test_a_refused_target_patch_is_not_recorded_and_the_channel_is_checked_at_the_end(self):
        self.day("2026-12-19")
        self.run_posting()
        real = self.midaz.patch
        self.midaz.patch = lambda tx, body, v1: (422, tx)
        self.assertIn("alvo-troca", self.refuses(self.patch_run))
        self.assertEqual(self.state.get("patchTests", []), [])
        self.midaz.patch = real
        self.patch_run()
        self.assertEqual(len(self.state["patchTests"]), 7)
        self.state["patchTests"] = [r for r in self.state["patchTests"] if r["step"] != "alvo-volta"]
        self.midaz.txs[self.entry("M1")["id"]]["metadata"]["canal"] = "k51-patch-teste"
        self.midaz.patch = lambda tx, body, v1: (200, tx)  # accepted, applied nowhere
        self.assertIn("termina com metadata.canal", self.refuses(self.patch_run))

    def test_the_posting_printout_waits_for_the_rows_and_says_when_they_do_not_come(self):
        self.day("2026-12-19")
        lg = self.run_posting()
        tx = self.midaz.txs[self.entry("M1")["id"]]
        full = list(tx["operations"])
        tx["operations"] = full[:1]
        self.out.seek(0); self.out.truncate(0)
        efinanceira_mov.show_postings(lg)
        self.assertIn("OPERAÇÕES INCOMPLETAS", self.out.getvalue())
        tx["operations"] = full
        self.out.seek(0); self.out.truncate(0)
        efinanceira_mov.show_postings(lg)
        self.assertNotIn("OPERAÇÕES INCOMPLETAS", self.out.getvalue())

    def test_a_fee_leg_is_labelled_by_its_account(self):
        self.day("2026-12-19")
        lg = self.run_posting()
        reversal = self.midaz.txs[self.entry("M2r")["id"]]
        reversal["operations"] = [
            {"type": "DEBIT", "direction": "debit", "accountAlias": "@v2-receita", "amount": "2.00", "routeId": "or-receita",
             "metadata": {"feeLeg": "true"}}] * 4
        self.out.seek(0); self.out.truncate(0)
        efinanceira_mov.show_postings(lg)
        self.assertNotIn("TARIFA pagador", self.out.getvalue().split("M2r")[1].split("M3")[0])
        self.assertIn("TARIFA receita", self.out.getvalue())

    def test_a_route_whose_metadata_differs_from_the_scenario_is_refused(self):
        self.day("2026-12-19")
        lg = self.run_posting()
        route = next(r for r in self.midaz.tx_routes.values() if r["title"].startswith("ted:"))
        route["metadata"]["cadoc6209Produto"] = "09"
        lg2 = homologate.Ledger(self.midaz, v2_scenario(), self.state)
        lg2.org, lg2.ledger, lg2.routes = ORG, LEDGER, lg.routes
        m3 = next(t for t in v2_scenario()["transactions"] if t["key"] == "M3")
        text = self.refuses(lg2.transaction_route, lg2.leg_route("@v2-ana"), lg2.leg_route("@external/BRL"), m3["route"])
        self.assertIn("cadoc6209Produto", text)

    def test_the_reversal_is_found_by_its_parent_when_the_read_does_not_exist(self):
        self.day("2026-12-19")
        self.run_posting()
        first = list(self.midaz.posts)
        real = self.midaz.answer
        self.midaz.answer = lambda m, p, b: (404, None) if p.endswith("/reversal") else real(m, p, b)
        del self.state["transactions"]["M2r"]["finished"]
        self.run_posting()
        self.assertEqual(self.midaz.posts, first)


    def test_the_id_is_on_disk_before_the_fee_check_fails(self):
        self.day("2026-12-19")
        with tempfile.TemporaryDirectory() as d, mock.patch.object(homologate, "STATE_PATH", os.path.join(d, "x.state.json")), \
                mock.patch.object(homologate, "save_state", self.real_save_state), \
                mock.patch.object(efinanceira_mov.Crm, "check_fee", side_effect=SystemExit(1)):
            with self.assertRaises(SystemExit):
                self.run_posting()
            with open(homologate.STATE_PATH) as fh:
                on_disk = json.load(fh)
        entry = on_disk["transactions"]["M1"]
        self.assertTrue(entry["id"] in self.midaz.txs)
        self.assertEqual(entry["homologacao"], "6209-V2-VR-M1")
        self.assertNotIn("finished", entry)
        # A fresh run that reads only the file posts nothing again for M1.
        self.run_posting(state=json.loads(json.dumps(on_disk)))
        self.assertEqual([b["metadata"]["homologacao"] for p, b in self.midaz.bodies
                          if p.startswith("/v2/transactions/") and b["metadata"]["homologacao"].endswith("-M1")],
                         ["6209-V2-VR-M1"])

    def test_the_id_is_on_disk_when_the_create_answer_is_unusable(self):
        # The create answer of the fee entry lacks packageAppliedID: the failure comes before the fee branch's own save.
        self.day("2026-12-19")
        real = self.midaz.answer

        def answer(method, path, body):
            status, out = real(method, path, body)
            if method == "POST" and path.startswith("/v2/transactions/") and body["metadata"]["homologacao"].endswith("-M1"):
                out = dict(out, metadata={k: v for k, v in out["metadata"].items() if k != "packageAppliedID"})
            return status, out

        self.midaz.answer = answer
        with tempfile.TemporaryDirectory() as d, mock.patch.object(homologate, "STATE_PATH", os.path.join(d, "x.state.json")), \
                mock.patch.object(homologate, "save_state", self.real_save_state):
            with self.assertRaises(SystemExit):
                self.run_posting()
            with open(homologate.STATE_PATH) as fh:
                on_disk = json.load(fh)
        entry = on_disk["transactions"]["M1"]
        self.assertTrue(entry["id"] in self.midaz.txs)
        self.assertNotIn("finished", entry)
        self.midaz.answer = real
        self.run_posting(state=json.loads(json.dumps(on_disk)))
        self.assertEqual([b["metadata"]["homologacao"] for p, b in self.midaz.bodies
                          if p.startswith("/v2/transactions/") and b["metadata"]["homologacao"].endswith("-M1")],
                         ["6209-V2-VR-M1"])

    def test_each_v2_create_sends_the_legs_of_its_entry(self):
        self.day("2026-12-19")
        sc = v2_scenario()
        self.run_posting(sc)
        by_tag = {"6209-V2-VR-" + t["key"]: t for t in sc["transactions"]}
        creates = [b for p, b in self.midaz.bodies if p.startswith("/v2/transactions/")]
        self.assertEqual(len(creates), 6)
        for body in creates:
            t = by_tag[body["metadata"]["homologacao"]]
            self.assertEqual([(l["alias"], l["amount"]) for l in body["debits"]], [(t["debit"], t["amount"])], t["key"])
            self.assertEqual([(l["alias"], l["amount"]) for l in body["credits"]], [(t["credit"], t["amount"])], t["key"])
            self.assertEqual(body["amount"], t["amount"])
        # The aporte runs the other way round: the external account is debited.
        aporte = next(b for b in creates if b["metadata"]["homologacao"].endswith("-F"))
        self.assertEqual(aporte["debits"][0]["alias"], "@external/BRL")
        self.assertEqual(aporte["credits"][0]["alias"], "@v2-ana")

    def copy_to(self, dest, required, state="{\"organization\": \"o\"}"):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        path = pathlib.Path(d) / "c.state.json"
        path.write_text(state)
        return mock.patch.object(homologate, "STATE_PATH", str(path)), \
            mock.patch.object(homologate, "STATE_COPY_REQUIRED", required), \
            mock.patch.dict(os.environ, {homologate.STATE_COPY_ENV: dest})

    def test_a_v2_run_stops_when_the_state_copy_cannot_be_written(self):
        with tempfile.NamedTemporaryFile() as not_a_folder:
            for target in (not_a_folder.name, os.path.join(not_a_folder.name, "inside")):
                a, b, c = self.copy_to(target, True)
                with a, b, c:
                    text = self.refuses(homologate.copy_state_out)
                self.assertIn("cópia do estado", text)
            # save_state itself stops after writing the state file.
            a, b, c = self.copy_to(not_a_folder.name, True)
            with a, b, c:
                self.refuses(self.real_save_state, {"organization": "o"})
            # Outside a v2 run the same failure only warns.
            a, b, c = self.copy_to(not_a_folder.name, False)
            with a, b, c, contextlib.redirect_stderr(io.StringIO()) as err:
                homologate.copy_state_out()
            self.assertIn("aviso", err.getvalue())

    def test_the_state_copy_replaces_the_last_good_one_atomically(self):
        dest = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, dest, True)
        a, b, c = self.copy_to(dest, True, state='{"organization": "new"}')
        (pathlib.Path(dest) / "c.state.json").write_text('{"organization": "good"}')
        with a, b, c:
            with mock.patch.object(homologate.os, "replace", side_effect=OSError("disk")):
                self.refuses(homologate.copy_state_out)
            # The failed replace left the last good copy whole.
            self.assertEqual(json.loads((pathlib.Path(dest) / "c.state.json").read_text()), {"organization": "good"})
            homologate.copy_state_out()
        self.assertEqual(json.loads((pathlib.Path(dest) / "c.state.json").read_text()), {"organization": "new"})
        self.assertEqual(json.loads((pathlib.Path(dest) / "index.json").read_text())["c.state.json"]["organization"], "new")
        self.assertEqual(sorted(os.listdir(dest)), ["c.state.json", "index.json"], "no temporary file left behind")

    def test_a_route_found_by_title_is_checked_against_each_entrys_metadata(self):
        sc = v2_scenario()
        lg = homologate.Ledger(self.midaz, sc, {})
        lg.org, lg.ledger = ORG, LEDGER
        lg.routes = {a["alias"]: "or-%s-%s" % (i, a["alias"]) for i, a in enumerate(sc["accounts"])}
        meta = lambda product: {"name": "ted", "cadoc6209Produto": product, "cadoc6209Operacao": "fora", "cadoc6209Emprestimo": "fora"}
        first = lg.transaction_route("@v2-ana", "@external/BRL", meta("03"))
        self.assertEqual(lg.transaction_route("@v2-ana", "@external/BRL", meta("03")), first)
        self.assertIn("metadata diferente", self.refuses(lg.transaction_route, "@v2-ana", "@external/BRL", meta("09")))

    def test_a_recovered_transaction_must_match_the_entry(self):
        self.day("2026-12-19")
        self.run_posting()
        for forget_id in (False, True):
            for change in ("amount", "account"):
                state = json.loads(json.dumps(self.state))
                del state["transactions"]["M3"]["finished"]
                if forget_id:
                    del state["transactions"]["M3"]["id"]
                sc = v2_scenario()
                m3 = next(t for t in sc["transactions"] if t["key"] == "M3")
                if change == "amount":
                    m3["amount"] = "6.00"
                else:
                    m3["credit"] = "@v2-receita"
                posts = [p for p in self.midaz.posts if p.startswith("/v2/")]
                text = self.refuses(self.run_posting, sc, state)
                self.assertIn("difere do cenário", text, (forget_id, change))
                self.assertEqual([p for p in self.midaz.posts if p.startswith("/v2/")], posts,
                                 "no transaction is posted when a recovered entry differs")

    def edited_run(self, key, forget_id, edit, fee_list=True, layout="routes"):
        """A first run, then the entry `key` unfinished and the scenario edited by `edit(entry)`.
        Returns the refusal text; nothing new may be posted."""
        self.midaz = FakeV2Midaz()
        self.midaz.fee_list, self.midaz.hold_layout = fee_list, layout
        self.state = {"packages": {"tarifa-pix": {"id": "pkg-1", "route": FakeV2Midaz.PACKAGE_ROUTE, "ledger": LEDGER}}}
        self.day("2026-12-19")
        self.run_posting()
        state = json.loads(json.dumps(self.state))
        del state["transactions"][key]["finished"]
        if forget_id:
            del state["transactions"][key]["id"]
        sc = v2_scenario()
        edit(next(t for t in sc["transactions"] if t["key"] == key))
        posts = [p for p in self.midaz.posts if "/transactions/" in p and "/transaction-routes" not in p]
        text = self.refuses(self.run_posting, sc, state)
        self.assertEqual([p for p in self.midaz.posts if "/transactions/" in p and "/transaction-routes" not in p], posts)
        return text

    def test_a_recovered_transaction_is_compared_account_by_account_side(self):
        for forget_id in (False, True):
            swap = lambda t: t.update(debit=t["credit"], credit=t["debit"])
            for key in ("F", "M3"):
                self.assertIn("difere do cenário", self.edited_run(key, forget_id, swap), (key, forget_id))
            # A fee whose credit was edited to the fee account: its revenue leg must not satisfy it.
            for fee_list in (True, False):
                text = self.edited_run("M1", forget_id, lambda t: t.update(credit="@v2-receita"), fee_list)
                self.assertIn("difere do cenário", text, (forget_id, fee_list))

    def recovered(self, sc, key, answer):
        """check_recovered on an answer with no operation rows yet: the refusal text, or "" when it passes."""
        lg = homologate.Ledger(self.midaz, sc, self.state)
        lg.org, lg.ledger = ORG, LEDGER
        t = next(x for x in sc["transactions"] if x["key"] == key)
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            try:
                efinanceira_mov.Crm(lg).check_recovered(t, t["kind"], answer)
            except SystemExit:
                pass
        return err.getvalue()

    def test_a_recovered_fee_without_rows_compares_its_lists_as_multisets(self):
        live = {"id": "tx-1", "status": {"code": "APPROVED"}, "amount": "12.00",
                "debit": ["@v2-ana", "@v2-ana"], "credit": ["@external/BRL", "@v2-receita"]}
        nothing = dict(live, amount="10.00", debit=["@v2-ana"], credit=["@external/BRL"])
        self.assertEqual(self.recovered(v2_scenario(), "M1", live), "")
        self.assertEqual(self.recovered(v2_scenario(), "M1", nothing), "")  # a fee that charged nothing
        # The fee account edited into the credit: the fee leg is not a second credit of the scenario's.
        edited = v2_scenario()
        next(t for t in edited["transactions"] if t["key"] == "M1")["credit"] = "@v2-receita"
        self.assertIn("difere do cenário", self.recovered(edited, "M1", live))
        # The amount edited to exactly the old total: the fee is in the lists, so the total is principal plus fee.
        edited = v2_scenario()
        next(t for t in edited["transactions"] if t["key"] == "M1")["amount"] = "12.00"
        self.assertIn("difere do cenário", self.recovered(edited, "M1", live))
        # A second payer leg missing, or a leg on another account.
        self.assertIn("difere do cenário", self.recovered(v2_scenario(), "M1", dict(live, debit=["@v2-ana", "@external/BRL"])))
        self.assertIn("difere do cenário", self.recovered(v2_scenario(), "M1", dict(live, credit=["@external/BRL", "@external/BRL"])))

    def test_a_recovered_pending_hold_in_the_real_answer_shape_refuses_a_credit_edit(self):
        live = {"id": "tx-5", "status": {"code": "PENDING"}, "amount": "100.00", "debit": ["@v2-ana"], "credit": ["@external/BRL"],
                "operations": [{"type": "ON_HOLD", "direction": "debit", "accountAlias": "@v2-ana", "amount": "100.00"}]}
        t = next(x for x in v2_scenario()["transactions"] if x["key"] == "M5")
        live["amount"] = t["amount"]
        live["debit"], live["credit"] = [t["debit"]], [t["credit"]]
        live["operations"][0]["accountAlias"] = t["debit"]
        self.assertEqual(self.recovered(v2_scenario(), "M5", live), "")
        edited = v2_scenario()
        next(x for x in edited["transactions"] if x["key"] == "M5")["credit"] = "@v2-receita"
        self.assertIn("difere do cenário", self.recovered(edited, "M5", live))

    def test_a_recovered_pending_hold_checks_its_destination_in_both_layouts(self):
        for layout in ("routes", "plain", "both"):
            for forget_id in (False, True):
                text = self.edited_run("M5", forget_id, lambda t: t.update(credit="@v2-receita"), layout=layout)
                self.assertIn("difere do cenário", text, (layout, forget_id))

    def test_a_recovered_fee_checks_its_principal_on_both_fee_proof_paths(self):
        for fee_list in (True, False):
            for forget_id in (False, True):
                text = self.edited_run("M1", forget_id, lambda t: t.update(amount="9.00"), fee_list)
                self.assertIn("difere do cenário", text, (fee_list, forget_id))

    def test_a_recovered_transaction_must_be_of_the_kind_the_entry_says(self):
        for forget_id in (False, True):
            # A direct posted, the entry edited to a hold; a hold posted, the entry edited to a direct.
            text = self.edited_run("F", forget_id, lambda t: t.update(kind="hold"))
            self.assertIn("não é uma retenção", text)
            for layout in ("routes", "plain"):
                text = self.edited_run("M5", forget_id, lambda t: t.update(kind="direct"), layout=layout)
                self.assertIn("é uma retenção", text)
            text = self.edited_run("M4", forget_id, lambda t: t.update(kind="direct"))
            self.assertIn("é uma retenção", text)

    def test_every_real_posting_shape_is_taken_up_again_unchanged(self):
        """The strict check accepts what Midaz shows for each real posting, in both layouts, with and
        without the fee list: an unfinished entry, by id or by tag, is adopted and nothing is posted."""
        for layout in ("routes", "plain"):
            for fee_list in (True, False):
                for forget_id in (False, True):
                    for key in ("F", "M1", "M3", "M4", "M5"):
                        with self.subTest(layout=layout, fee_list=fee_list, forget_id=forget_id, key=key):
                            self.midaz = FakeV2Midaz()
                            self.midaz.fee_list, self.midaz.hold_layout = fee_list, layout
                            self.state = {"packages": {"tarifa-pix": {"id": "pkg-1", "route": FakeV2Midaz.PACKAGE_ROUTE, "ledger": LEDGER}}}
                            self.day("2026-12-19")
                            self.run_posting()
                            state = json.loads(json.dumps(self.state))
                            del state["transactions"][key]["finished"]
                            if forget_id:
                                del state["transactions"][key]["id"]
                            posts = list(self.midaz.posts)
                            self.run_posting(state=state)
                            self.assertEqual(self.midaz.posts, posts)
                            self.assertTrue(state["transactions"][key]["finished"])

    def test_the_january_rerun_posts_only_the_commit_of_the_held_m5(self):
        for layout in ("routes", "plain"):
            for fee_list in (True, False):
                with self.subTest(layout=layout, fee_list=fee_list):
                    self.midaz = FakeV2Midaz()
                    self.midaz.fee_list, self.midaz.hold_layout = fee_list, layout
                    self.state = {"packages": {"tarifa-pix": {"id": "pkg-1", "route": FakeV2Midaz.PACKAGE_ROUTE, "ledger": LEDGER}}}
                    self.day("2026-12-19")
                    self.run_posting()
                    state = json.loads(json.dumps(self.state))
                    self.assertNotIn("M5c", state["transactions"])
                    self.assertTrue(all(e.get("finished") for e in state["transactions"].values()))
                    posts = list(self.midaz.posts)
                    # The real January run: past postBy, so the cutoff path (check_post_by, may_post, run_date)
                    # is taken; the finished entries are not read again, and only M5c is posted.
                    january = datetime.datetime(2027, 1, 4, 12, 0, tzinfo=datetime.timezone.utc)
                    with mock.patch.object(efinanceira_mov, "today", return_value="2027-01-04"), \
                            mock.patch.object(efinanceira_mov, "now_utc", return_value=january), \
                            mock.patch.object(efinanceira_mov.Crm, "check_recovered", side_effect=AssertionError("re-read")):
                        out = io.StringIO()
                        with contextlib.redirect_stdout(out):
                            self.run_posting(sc=v2_scenario(postBy="2026-12-31T21:00:00-03:00"), state=state)
                    self.assertEqual(self.midaz.posts[len(posts):],
                                     [V2 + "/transactions/%s/commit" % state["transactions"]["M5"]["id"]])
                    # Only the cutoff path of run_date holds these: the January entry is dated by the January run,
                    # the state's runDate stays December's, and no "runs on another day" warning is printed.
                    self.assertEqual(state["transactions"]["M5c"]["runDate"], "2027-01-04")
                    self.assertEqual(state["runDate"], "2026-12-19")
                    self.assertNotIn("atenção", out.getvalue())
                    self.assertTrue(state["transactions"]["M5c"]["finished"])

    def test_an_interrupted_hold_is_taken_up_again_in_both_ledger_layouts(self):
        for layout in ("routes", "plain"):
            for key in ("M5", "M4"):  # M5 stays pending, M4 is cancelled
                for forget_id in (False, True):
                    with self.subTest(layout=layout, key=key, forget_id=forget_id):
                        self.midaz = FakeV2Midaz()
                        self.midaz.hold_layout = layout
                        self.state = {"packages": {"tarifa-pix": {"id": "pkg-1", "route": FakeV2Midaz.PACKAGE_ROUTE, "ledger": LEDGER}}}
                        self.day("2026-12-19")
                        self.run_posting()
                        state = json.loads(json.dumps(self.state))
                        del state["transactions"][key]["finished"]
                        if forget_id:
                            del state["transactions"][key]["id"]
                        posts = list(self.midaz.posts)
                        self.run_posting(state=state)
                        self.assertEqual(self.midaz.posts, posts)
                        self.assertIn("finished", state["transactions"][key])

    def test_a_revert_expects_the_rows_of_what_it_reverts(self):
        sc = v2_scenario()
        sc["transactions"] += [dict(key="Fr", kind="revert", of="F")]
        by_key = {t["key"]: t for t in sc["transactions"]}
        self.assertEqual(efinanceira_mov.expected_posting(sc, by_key["Fr"], by_key, {}), (2, "APPROVED"))
        self.assertEqual(efinanceira_mov.expected_posting(sc, by_key["M2r"], by_key, {}), (4, "APPROVED"))


class TimeoutOnWrites(unittest.TestCase):
    def run_timeout(self, method, path, headers=None):
        import socket
        calls = []

        class Answer:
            status = 200
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self): return b'{"ok": true}'

        def urlopen(request, timeout=None):
            calls.append(request.full_url)
            if len(calls) == 1:
                raise socket.timeout("timed out")
            return Answer()

        midaz = homologate.Midaz("http://midaz.invalid")
        err = io.StringIO()
        with mock.patch.object(homologate.Midaz, "RETRY_DELAYS", (0,)), mock.patch.object(homologate.urllib.request, "urlopen", urlopen), \
                contextlib.redirect_stderr(err):
            try:
                midaz.call(method, path, {} if method != "GET" else None, headers=headers)
            except SystemExit:
                pass
        return len(calls)

    def test_a_create_without_a_key_is_not_sent_again_after_a_timeout(self):
        self.assertEqual(self.run_timeout("POST", "/v1/organizations"), 1)
        self.assertEqual(self.run_timeout("POST", "/v2/organizations/o/ledgers/l/packages"), 1)

    def test_a_dropped_connection_is_treated_like_a_timeout_on_a_write_without_a_key(self):
        import http.client
        calls = []

        def urlopen(request, timeout=None):
            calls.append(1)
            raise http.client.RemoteDisconnected("closed")

        for method, path, expected in (("POST", "/v2/organizations/o/ledgers/l/packages", 1),
                                       ("GET", "/v1/organizations", 2)):
            del calls[:]
            with mock.patch.object(homologate.Midaz, "RETRY_DELAYS", (0,)), \
                    mock.patch.object(homologate.urllib.request, "urlopen", urlopen), \
                    contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                homologate.Midaz("http://midaz.invalid").call(method, path, {} if method == "POST" else None)
            self.assertEqual(len(calls), expected, method)

    def test_a_safe_call_is_sent_again_after_a_timeout(self):
        self.assertEqual(self.run_timeout("GET", "/v1/organizations"), 2)
        self.assertEqual(self.run_timeout("PATCH", "/v1/organizations/o"), 2)
        self.assertEqual(self.run_timeout("POST", "/v2/organizations/o/ledgers/l/transactions/t/revert"), 2)

    def test_a_create_with_a_key_is_sent_again_after_a_timeout(self):
        import socket
        calls = []

        class Answer:
            status = 200
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self): return b'{}'

        def urlopen(request, timeout=None):
            calls.append(1)
            if len(calls) == 1:
                raise socket.timeout("timed out")
            return Answer()

        with mock.patch.object(homologate.Midaz, "RETRY_DELAYS", (0,)), mock.patch.object(homologate.urllib.request, "urlopen", urlopen), \
                contextlib.redirect_stderr(io.StringIO()):
            homologate.Midaz("http://midaz.invalid").call("POST", "/v2/transactions/direct", {}, idempotency="k",
                                                           headers={"X-TTL": "3600"})
        self.assertEqual(len(calls), 2)

    def test_a_key_that_may_expire_before_the_retries_end_is_not_trusted(self):
        # No X-TTL: Midaz keeps a completed key for 300 s only, shorter than the retry budget (about 16 min).
        # A TTL that does not outlast the budget is refused the same way.
        for headers in (None, {"X-TTL": "300"}, {"X-TTL": "soon"}):
            calls = []

            def urlopen(request, timeout=None):
                import socket
                calls.append(1)
                raise socket.timeout("timed out")

            with mock.patch.object(homologate.urllib.request, "urlopen", urlopen), \
                    contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                homologate.Midaz("http://midaz.invalid").call("POST", "/v1/transactions", {}, idempotency="k", headers=headers)
            self.assertEqual(len(calls), 1, headers)


class TimeoutRetry(unittest.TestCase):
    def test_a_read_timeout_is_sent_again(self):
        import socket
        calls = []

        class Answer:
            status = 200
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self): return b'{"ok": true}'

        def urlopen(request, timeout=None):
            calls.append(request.full_url)
            if len(calls) == 1:
                raise socket.timeout("timed out")
            return Answer()

        midaz = homologate.Midaz("http://midaz.invalid")
        with mock.patch.object(homologate.Midaz, "RETRY_DELAYS", (0,)), mock.patch.object(homologate.urllib.request, "urlopen", urlopen), \
                contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(midaz.get("/v1/organizations")[1], {"ok": True})
        self.assertEqual(len(calls), 2)


class LedgerRoutes(unittest.TestCase):
    """ensure_ledger turns route validation on, or leaves it off when the scenario says so."""

    class Settings:
        def __init__(self):
            self.patched, self.settings = [], {}

        def items(self, path):
            return [{"id": "led-1", "name": "Razão"}]

        def call(self, method, path, body=None, **_):
            self.patched.append(body)
            self.settings = body
            return 200, body

        def get(self, path):
            return 200, self.settings

    def run_with(self, **over):
        midaz = self.Settings()
        lg = homologate.Ledger(midaz, dict({"ledger": "Razão"}, **over), {})
        lg.org = ORG
        with contextlib.redirect_stdout(io.StringIO()):
            lg.ensure_ledger()
        return midaz.patched[-1]["accounting"]

    def test_routes_are_validated_by_default_and_off_on_request(self):
        self.assertEqual(self.run_with(), {"validateRoutes": True, "validateAccountType": True})
        self.assertEqual(self.run_with(validateRoutes=False), {"validateRoutes": False, "validateAccountType": True})
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            self.run_with(validateRoutes="no")


class RunDayTokens(unittest.TestCase):
    """{runDay}/{runMonth} in an event entry's parameters and elements."""

    def load(self, doc, dates):
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fh:
            json.dump({"documents": [doc]}, fh)
        self.addCleanup(os.unlink, fh.name)
        return homologate.load_expected(types.SimpleNamespace(expected=fh.name, dates=dates))

    def entry(self):
        return {"documentId": MOV, "label": "encerramento", "parameters": {"anoMesCaixa": "{runMonth}"},
                "children": {"1|11111111111": {"elements": {"x/dtEncerramentoConta": ["{runDay}"]}}}}

    def test_the_tokens_are_filled_from_the_run_day(self):
        doc = self.load(self.entry(), {"{runDay}": "2026-11-25", "{runMonth}": "2026-11"})["documents"][0]
        self.assertEqual(doc["parameters"]["anoMesCaixa"], "2026-11")
        self.assertEqual(doc["children"]["1|11111111111"]["elements"]["x/dtEncerramentoConta"], ["2026-11-25"])

    def test_the_file_month_is_filled_as_the_file_writes_it(self):
        entry = self.entry()
        entry["children"]["1|11111111111"]["elements"]["mesCaixa/anoMesCaixa"] = "{runMonthCompact}"
        dates = efinanceira_mov.run_dates({"runDate": "2026-11-25"})
        doc = self.load(entry, dates)["documents"][0]
        self.assertEqual(doc["parameters"]["anoMesCaixa"], "2026-11")
        self.assertEqual(doc["children"]["1|11111111111"]["elements"]["mesCaixa/anoMesCaixa"], "202611")

    def test_the_file_month_without_a_recorded_run_day_stops_the_run(self):
        entry = {"documentId": MOV, "label": "mes", "parameters": {"anoMesCaixa": "2026-11"},
                 "children": {"1|11111111111": {"elements": {"mesCaixa/anoMesCaixa": "{runMonthCompact}"}}}}
        err = io.StringIO()
        with contextlib.redirect_stderr(err), self.assertRaises(SystemExit):
            self.load(entry, {})

    def test_a_token_without_a_recorded_run_day_stops_the_run(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err), self.assertRaises(SystemExit):
            self.load(self.entry(), {})


class InstitutionScope(unittest.TestCase):
    """The institution of a scenario with CRM holders scopes the CRM and the accounts too."""

    def scope(self, sc):
        rep = mock.Mock()
        rep.items.return_value = []
        rep.call.return_value = (201, {"id": "inst-1"})
        homologate.ensure_institution(rep, sc, "org-9")
        return rep.call.call_args[0][2]["scope"]

    def test_holders_bring_the_crm_and_the_accounts_into_the_scope(self):
        scope = self.scope(crm_scenario())
        org = {"organization_id": {"eq": ["org-9"]}}
        self.assertEqual(scope["plugin_crm"]["tables"]["holders"]["conditions"], org)
        self.assertEqual(scope["plugin_crm"]["tables"]["aliases"]["conditions"], org)
        for table in ("account", "ledger"):
            self.assertEqual(scope["midaz_onboarding"]["tables"][table]["conditions"], org)
        self.assertEqual(scope["midaz_transaction"]["tables"]["transaction"]["conditions"], org)
        # The fee mark: metadata documents carry no organization, read by the org's operation ids.
        self.assertEqual(scope["midaz_transaction_metadata"]["tables"]["operation"], {"shared": True})

    def test_a_scenario_without_holders_keeps_the_plain_scope(self):
        sc = crm_scenario()
        del sc["holders"]
        scope = self.scope(sc)
        self.assertNotIn("plugin_crm", scope)
        self.assertNotIn("midaz_transaction_metadata", scope)
        self.assertEqual(sorted(scope["midaz_onboarding"]["tables"]), ["organization"])


class SchemaImports(unittest.TestCase):
    """The event XSDs import the XMLDSig from ../../Comum/, the return XSDs from ../comum/."""

    def schema(self, folder, location):
        xmldsig = (ROOT / "br" / "rfb" / "efinanceira-cad-declarante" / "schema" / "xmldsig-core-schema.xsd")
        Path(folder, "xmldsig-core-schema.xsd").write_bytes(xmldsig.read_bytes())
        path = Path(folder, "x.xsd")
        path.write_text(
            '<?xml version="1.0" encoding="UTF-8"?>\r\n'
            '<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema" xmlns:ds="http://www.w3.org/2000/09/xmldsig#"'
            ' xmlns="urn:x" targetNamespace="urn:x" elementFormDefault="qualified">\r\n'
            '  <xs:import namespace="http://www.w3.org/2000/09/xmldsig#" schemaLocation="%sxmldsig-core-schema.xsd"/>\r\n'
            '  <xs:element name="e"><xs:complexType><xs:sequence>\r\n'
            '    <xs:element name="a" type="xs:string"/>\r\n'
            '    <xs:element ref="ds:Signature"/>\r\n'
            '  </xs:sequence></xs:complexType></xs:element>\r\n'
            '</xs:schema>\r\n' % location, encoding="utf-8")
        return str(path)

    @unittest.skipUnless(homologate.shutil.which("xmllint"), "xmllint não está instalado")
    def test_both_spellings_are_relaxed_and_resolved(self):
        signed = (b'<e xmlns="urn:x"><a>1</a><Signature xmlns="http://www.w3.org/2000/09/xmldsig#"><SignedInfo>'
                  b'<CanonicalizationMethod Algorithm="c"/><SignatureMethod Algorithm="s"/><Reference URI="">'
                  b'<DigestMethod Algorithm="d"/><DigestValue>AA==</DigestValue></Reference></SignedInfo>'
                  b'<SignatureValue>AA==</SignatureValue></Signature></e>')
        for location in ("../../Comum/", "../comum/"):
            with self.subTest(location=location), tempfile.TemporaryDirectory() as folder:
                official = self.schema(folder, location)
                relaxed = homologate.relaxed_schema(official)
                self.assertEqual(homologate.xsd_problems(relaxed, b'<e xmlns="urn:x"><a>1</a></e>', "x"), [])
                resolved = homologate.resolved_schema(official)
                self.assertEqual(homologate.xsd_problems(resolved, signed, "x"), [])
                self.assertTrue(homologate.xsd_problems(resolved, b'<e xmlns="urn:x"><a>1</a></e>', "x"))


if __name__ == "__main__":
    unittest.main(verbosity=1)
