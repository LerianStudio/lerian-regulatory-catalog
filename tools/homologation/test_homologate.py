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
import csv
import io
import json
import os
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
