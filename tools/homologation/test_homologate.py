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
import io
import json
import os
import sys
import tempfile
import threading
import types
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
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
        for document_id, spec in homologate.EVENT_DOCUMENTS.items():
            folder = ROOT / homologate.document_dir(document_id)
            schema = (folder / spec["schema"]).read_text(encoding="utf-8-sig")
            self.assertIn('targetNamespace="%s"' % spec["namespace"], schema, document_id)
            template = (folder / "template.tpl").read_text(encoding="utf-8")
            self.assertIn('<eFinanceira xmlns="%s">' % spec["namespace"], template, document_id)
            self.assertIn("<%s id=" % spec["event"], template, document_id)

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

        for document_id, spec in homologate.EVENT_DOCUMENTS.items():
            with self.subTest(document=document_id):
                contract = yaml.safe_load((ROOT / homologate.document_dir(document_id) / "contract.yaml")
                                          .read_text(encoding="utf-8"))
                filing = contract.get("filing") or {}
                remittance = filing.get("remittance")
                if remittance is None:
                    self.assertNotIn("original", spec)
                else:
                    self.assertEqual(spec.get("original"), (remittance["parameter"], remittance["original"]))
                    self.assertEqual(tuple(spec.get("period") or ()), tuple(filing.get("period") or ()))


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
        self.posts = []
        self.seq = 0

    def new_id(self, prefix):
        self.seq += 1
        return "%s-%d" % (prefix, self.seq)

    def call(self, method, path, body=None, idempotency=None, ok=(200, 201), headers=None):
        status, payload = self.answer(method, path, body)
        if method == "POST":
            self.posts.append(path)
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
            return 200, {"items": [x for x in self.holders.values() if x["externalId"] == q.get("external_id")]}
        if route == V2O + "/holders" and method == "POST":
            holder = dict(body, id=self.new_id("holder"))
            self.holders[holder["id"]] = holder
            return 201, holder
        if route.startswith(V2O + "/holders/") and method == "GET":
            holder = self.holders.get(route.rsplit("/", 1)[1])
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
            return 200, self.accounts[route.rsplit("/", 1)[1]]
        if route.startswith(V2 + "/accounts/") and method == "GET":
            return 200, self.accounts[route.rsplit("/", 1)[1]]
        if route == V1 + "/accounts" and method == "GET":
            # The v1 listing does not carry holderId.
            return 200, {"items": [{k: v for k, v in x.items() if k != "holderId"} for x in self.accounts.values()]}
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

    def test_a_fee_off_its_package_route_is_refused(self):
        package = {"key": "tar", "label": "tarifa", "debit": "@ana", "credit": "@acme", "feeAccount": "@caixa",
                   "amount": "2.50"}
        sc = crm_scenario(packages=[package], transactions=[
            {"key": "T1", "kind": "fee", "package": "tar", "debit": "@acme", "credit": "@ana", "amount": "10",
             "description": "x"}])
        self.assertIn("@ana -> @acme", self.refused(sc))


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


if __name__ == "__main__":
    unittest.main(verbosity=1)
