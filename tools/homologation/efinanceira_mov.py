# Copyright (c) 2026 Lerian Studio Ltd.
# Use of this source code is governed by the Elastic License 2.0
# that can be found in the LICENSE file.
"""What the MovOpFin homologation builds in Midaz beyond a plain ledger.

A scenario that declares `holders` gets, ONLY through the Midaz API:
- CRM holders (PF/PJ), found again by `externalId`, and read back through the API
  (never from Mongo: in envelope mode only the API answers the plain fields);
- client accounts opened under a holder (`holder` on the account), each with its
  instrument (banking details, regulatory account type, related parties) in one call;
- fee packages (`packages`) scoped to a transaction route of their own;
- the D12 entries Midaz cannot date: a hold (pending), commit, cancel and revert of
  a recorded transaction, a charged fee (v2), and the collection of a fee debt
  (FEE_SETTLEMENT);
- account closes (`close`), after the transactions;
- deletes (`delete`: `accounts` by alias, then `holders` by key), last: Midaz
  soft-deletes an account only when its balances are empty (and its instruments with
  it), and a holder only when no live account or instrument is left. A deleted
  account or holder is recorded in the state and never created again;
- an instrument on an account WITHOUT holder (`instruments`: the account by alias, the
  holder the instrument is created under, its banking details and related parties):
  a v1 account keeps a NULL holder_id, and Midaz creates the instrument as long as
  the account exists;
- a holder record replaced by another with the same document (`replacedBy` on the
  holder): created and soft-deleted before any other holder, since Midaz refuses a
  second live holder with the same document and accepts one beside a deleted record.

Holds, annotations (NOTED), blocks and plain transfers are posted by
`homologate.Ledger.post_one`, dated as before (a hold at the call). Everything created is recorded in
the scenario's state, so a second `setup` creates nothing. The day of each entry
Midaz writes at the call (hold, commit, cancel, revert, fee, collect, close) is recorded
as `runDate`: an expected file names it `{runDay}` / `{runMonth}`, and `{runMonthCompact}`
(AAAAMM) where the event file writes the month, as in mesCaixa/anoMesCaixa.
"""

import base64
import csv
import datetime
import hashlib
import io
import json
import os
import re
import time
import urllib.parse
import uuid
import xml.etree.ElementTree as ET
import zipfile
from decimal import Decimal
from xml.sax.saxutils import escape, quoteattr
from zoneinfo import ZoneInfo

import homologate as h

ROLES = ("PRIMARY_HOLDER", "LEGAL_REPRESENTATIVE", "RESPONSIBLE_PARTY")
HOLDER_TYPES = ("NATURAL_PERSON", "LEGAL_PERSON")
ACCOUNT_TYPES = ("DEPOSIT", "SAVINGS", "INVESTMENT", "OTHER_FINANCIAL_INVESTMENTS", "NON_RESIDENT", "PAYMENT")
# Kinds Midaz writes at the call, never backdated: a pending transaction refuses
# transactionDate (0122), the state changes and v2 take none, and a close has no date.
UNDATED = ("hold", "commit", "cancel", "revert", "fee", "collect")
# Kinds Ledger.post_one posts, once translated to its keys; all dated but the hold.
POSTED_BY_LEDGER = {"hold": {"pending": True, "now": True}, "noted": {"annotation": True},
                    "block": {}, "unblock": {}, "transfer": {}}
TZ = ZoneInfo("America/Sao_Paulo")


def today():
    return datetime.datetime.now(TZ).date().isoformat()


def digits(document):
    return re.sub(r"[^0-9A-Za-z]", "", document or "").upper()


def check_scenario(sc):
    """Refuse a scenario the setup would only half build: every reference resolves,
    every role is one Midaz accepts, and no undatable entry declares a date."""
    holders = {}
    for hd in sc.get("holders") or []:
        for k in ("key", "type", "document", "name"):
            if not hd.get(k):
                h.fail("titular sem '%s': %s" % (k, hd))
        if hd["type"] not in HOLDER_TYPES:
            h.fail("titular %s: tipo %s; o Midaz aceita %s" % (hd["key"], hd["type"], ", ".join(HOLDER_TYPES)))
        if hd["key"] in holders:
            h.fail("titular %s declarado duas vezes" % hd["key"])
        holders[hd["key"]] = hd

    for hd in holders.values():
        if "replacedBy" not in hd:
            continue
        other = holders.get(hd["replacedBy"])
        if other is None or other is hd or "replacedBy" in other:
            h.fail("titular %s: replacedBy %s não é outro titular vivo do cenário" % (hd["key"], hd["replacedBy"]))
        if (other["type"], digits(other["document"])) != (hd["type"], digits(hd["document"])):
            h.fail("titular %s: replacedBy %s tem outro tipo ou documento; o cadastro refeito é o mesmo documento"
                   % (hd["key"], other["key"]))
        if any(a.get("holder") == hd["key"] for a in sc.get("accounts") or []):
            # Midaz deletes a holder only with no live account (CRM-0021).
            h.fail("titular %s: substituído (replacedBy), não tem conta" % hd["key"])

    aliases = {a["alias"] for a in sc.get("accounts") or []}
    for a in sc.get("accounts") or []:
        if "holder" not in a:
            continue
        if a["holder"] not in holders:
            h.fail("conta %s: titular %s não declarado em holders" % (a["alias"], a["holder"]))
        if a.get("accountType") not in ACCOUNT_TYPES:
            h.fail("conta %s: accountType %s; o Midaz aceita %s" % (a["alias"], a.get("accountType"), ", ".join(ACCOUNT_TYPES)))
        for p in a.get("relatedParties") or []:
            if p.get("role") not in ROLES:
                h.fail("conta %s: o vinculado %s tem o papel %s; o Midaz aceita só %s"
                       % (a["alias"], p.get("document"), p.get("role"), ", ".join(ROLES)))
            for k in ("document", "name", "startDate"):
                if not p.get(k):
                    h.fail("conta %s: vinculado sem '%s': %s" % (a["alias"], k, p))

    for alias, steps in (sc.get("instrumentHistory") or {}).items():
        account = next((a for a in sc.get("accounts") or [] if a["alias"] == alias), None)
        if account is None or "holder" not in account:
            h.fail("instrumentHistory: %s não é uma conta de titular do cenário" % alias)
        if not isinstance(steps, list) or not steps:
            h.fail("instrumentHistory: %s declara %r; é a lista de instrumentos que trocam o vivo, um por passo"
                   % (alias, steps))
        for step in steps:
            for p in step.get("relatedParties") or []:
                if p.get("role") not in ROLES:
                    h.fail("instrumentHistory %s: o papel %s; o Midaz aceita só %s" % (alias, p.get("role"), ", ".join(ROLES)))

    for inst in sc.get("instruments") or []:
        account = next((a for a in sc.get("accounts") or [] if a["alias"] == inst.get("account")), None)
        if account is None or "holder" in account:
            h.fail("instrumento: %s não é uma conta sem titular do cenário" % inst.get("account"))
        if inst.get("holder") not in holders:
            h.fail("instrumento da conta %s: titular %s não declarado em holders" % (inst["account"], inst.get("holder")))
        if inst.get("accountType") not in ACCOUNT_TYPES:
            h.fail("instrumento da conta %s: accountType %s; o Midaz aceita %s"
                   % (inst["account"], inst.get("accountType"), ", ".join(ACCOUNT_TYPES)))
        for p in inst.get("relatedParties") or []:
            if p.get("role") not in ROLES:
                h.fail("instrumento da conta %s: o papel %s; o Midaz aceita só %s"
                       % (inst["account"], p.get("role"), ", ".join(ROLES)))

    packages = {}
    for p in sc.get("packages") or []:
        for k in ("key", "label", "debit", "credit", "feeAccount", "amount"):
            if not p.get(k):
                h.fail("pacote sem '%s': %s" % (k, p))
        for k in ("debit", "credit", "feeAccount"):
            if p[k] not in aliases:
                h.fail("pacote %s: %s %s não é uma conta do cenário" % (p["key"], k, p[k]))
        packages[p["key"]] = p

    seen = set()
    for t in sc.get("transactions") or []:
        kind = t.get("kind", "transfer")
        if kind not in UNDATED and kind not in POSTED_BY_LEDGER:
            h.fail("lançamento %s: kind %s desconhecido" % (t["key"], kind))
        if kind in UNDATED and t.get("date"):
            h.fail("lançamento %s: o Midaz não retrodata %s; tire a data (o dia da chamada fica no estado como runDate)"
                   % (t["key"], kind))
        if kind in ("commit", "cancel", "revert") and t.get("of") not in seen:
            h.fail("lançamento %s: %s de %s, que não é um lançamento anterior do cenário" % (t["key"], kind, t.get("of")))
        if kind == "fee":
            p = packages.get(t.get("package"))
            if p is None:
                h.fail("lançamento %s: pacote %s não declarado em packages" % (t["key"], t.get("package")))
            if (t.get("debit"), t.get("credit")) != (p["debit"], p["credit"]):
                h.fail("lançamento %s: o pacote %s vale para %s -> %s" % (t["key"], p["key"], p["debit"], p["credit"]))
        if kind == "collect" and t.get("account") not in aliases:
            h.fail("lançamento %s: a conta %s não é do cenário" % (t["key"], t.get("account")))
        seen.add(t["key"])

    for alias in sc.get("close") or []:
        if alias not in aliases:
            h.fail("close: %s não é uma conta do cenário" % alias)

    delete = sc.get("delete") or {}
    unknown = sorted(set(delete) - {"accounts", "holders"})
    if unknown:
        h.fail("delete: %s; o cenário apaga só accounts e holders" % ", ".join(unknown))
    held = {a["alias"]: a.get("holder") for a in sc.get("accounts") or []}
    for alias in delete.get("accounts") or []:
        if held.get(alias) is None:
            h.fail("delete: %s não é uma conta de titular do cenário" % alias)
    for key in delete.get("holders") or []:
        if key not in holders:
            h.fail("delete: o titular %s não é do cenário" % key)
        alive = [a for a, k in held.items() if k == key and a not in (delete.get("accounts") or [])]
        if alive:
            # Midaz refuses to delete a holder with a live account (CRM-0021).
            h.fail("delete: o titular %s ainda tem conta não apagada: %s" % (key, ", ".join(sorted(alive))))


def adopt_state(lg, state, create):
    """Keep only the CRM state written against this organization and ledger.

    Holders belong to the organization; holder accounts, packages and closes to the
    ledger. A state of another one (a Midaz recreated, a scenario moved) is dropped
    by setup, which builds again, and refused by every other command.
    """
    stale = []
    if state.get("organization", lg.org) != lg.org:
        stale += ["holders", "holderAccounts", "packages", "closed", "runDate", "deleted", "instruments",
                  "instrumentSwaps", "generationFingerprints"]
    for key in ("holderAccounts", "packages", "closed", "instruments"):
        if any(v.get("ledger") != lg.ledger for v in (state.get(key) or {}).values()):
            stale.append(key)
    if stale:
        if not create:
            h.fail("o estado registra titulares, contas ou pacotes de outra organização ou ledger "
                   "(o Midaz foi recriado?); rode setup antes")
        for key in set(stale):
            state.pop(key, None)
    state["organization"] = lg.org


class Crm:
    def __init__(self, lg):
        self.lg, self.midaz, self.sc, self.state = lg, lg.midaz, lg.sc, lg.state
        self.slug = self.sc["organization"]["legalDocument"]

    @property
    def op(self):
        return "/v2/organizations/%s" % self.lg.org

    @property
    def lp2(self):
        return "%s/ledgers/%s" % (self.op, self.lg.ledger)

    def deleted(self, kind, key):
        """The state's record of a deleted account (by alias) or holder (by key), or None."""
        return ((self.state.get("deleted") or {}).get(kind) or {}).get(key)

    def run_date(self, entry):
        entry["runDate"] = today()
        self.state.setdefault("runDate", entry["runDate"])
        if self.state["runDate"] != entry["runDate"]:
            print("atenção      %s rodou em %s, e o estado registra %s: {runDay} vale %s"
                  % (entry.get("id"), entry["runDate"], self.state["runDate"], self.state["runDate"]))

    # -- holders -----------------------------------------------------------------

    def external_id(self, key):
        return "homologacao-%s-%s" % (self.slug, key)

    def ensure_holders(self):
        done = self.state.setdefault("holders", {})
        # A replaced record first, and deleted at once: the record that replaces it
        # carries the same document, which Midaz accepts only beside a deleted one.
        ordered = sorted(self.sc.get("holders") or [], key=lambda hd: "replacedBy" not in hd)
        for hd in ordered:
            if self.deleted("holders", hd["key"]):
                continue
            ext = self.external_id(hd["key"])
            found = self.midaz.items("%s/holders?external_id=%s" % (self.op, ext))
            if found:
                holder = found[0]
            else:
                body = {"type": hd["type"], "name": hd["name"], "document": hd["document"], "externalId": ext}
                if hd.get("birthDate"):
                    body["naturalPerson"] = {"birthDate": hd["birthDate"]}
                if hd.get("foundingDate"):
                    body["legalPerson"] = {"foundingDate": hd["foundingDate"]}
                if hd.get("address"):
                    body["addresses"] = {"primary": hd["address"]}
                _, holder = self.midaz.call("POST", self.op + "/holders", body,
                                            idempotency="%s-holder-%s" % (self.slug, hd["key"]))
            done[hd["key"]] = {"id": holder["id"]}
            h.save_state(self.state)
            if "replacedBy" in hd:
                self.delete_holder(hd["key"])
        print("titulares    %d" % len(self.sc.get("holders") or []))

    def check_holders(self):
        """Each holder read back through the API answers the scenario's document and name."""
        for hd in self.sc.get("holders") or []:
            entry = (self.state.get("holders") or {}).get(hd["key"]) or {}
            if not entry.get("id"):
                h.fail("titular %s sem registro; rode setup antes" % hd["key"])
            if self.deleted("holders", hd["key"]):
                # Soft-deleted: the plain read answers 404, the one that includes the
                # deleted still answers it, with deletedAt.
                status, holder = self.midaz.call("GET", "%s/holders/%s?include_deleted=true" % (self.op, entry["id"]),
                                                 ok=(200, 404))
                if status != 200 or not holder.get("deletedAt"):
                    h.fail("titular %s: o setup o apagou, e o Midaz responde %d %s"
                           % (hd["key"], status, (holder or {}).get("deletedAt")))
                continue
            status, holder = self.midaz.call("GET", "%s/holders/%s" % (self.op, entry["id"]), ok=(200, 404))
            if status != 200:
                h.fail("titular %s (%s) não existe neste Midaz; rode setup antes" % (hd["key"], entry["id"]))
            if digits(holder.get("document")) != digits(hd["document"]) or holder.get("name") != hd["name"]:
                h.fail("titular %s: o Midaz responde %s / %s, e o cenário declara %s / %s"
                       % (hd["key"], holder.get("document"), holder.get("name"), hd["document"], hd["name"]))

    # -- holder accounts ---------------------------------------------------------

    def holder_accounts(self):
        return [a for a in self.sc.get("accounts") or [] if "holder" in a]

    def holder_of(self, account):
        """The account's holderId: only the v2 read carries it (the v1 listing does not)."""
        _, read = self.midaz.get("%s/accounts/%s" % (self.lp2, account["id"]))
        return read.get("holderId")

    def ensure_holder_accounts(self):
        done = self.state.setdefault("holderAccounts", {})
        holders = self.state.get("holders") or {}
        for a in self.holder_accounts():
            if self.deleted("accounts", a["alias"]):
                continue
            holder = holders[a["holder"]]["id"]
            account = self.lg.account(a["alias"])
            if account is None:
                body = {"name": a["name"], "assetCode": "BRL", "type": a["type"], "alias": a["alias"],
                        "regulatoryFields": {"accountType": a["accountType"]}}
                # Midaz v4.6.0 refuses an empty list as an unexpected field (0053):
                # an account without linked persons sends no key at all.
                if a.get("relatedParties"):
                    body["relatedParties"] = a["relatedParties"]
                if a.get("bankingDetails"):
                    body["bankingDetails"] = a["bankingDetails"]
                _, created = self.midaz.call("POST", "%s/holders/%s/accounts" % (self.lp2, holder), body,
                                             idempotency="%s-account-%s" % (self.slug, a["alias"]))
                account = created["account"]
                self.lg.accounts[a["alias"]] = account
            elif self.holder_of(account) != holder:
                h.fail("a conta %s já existe com o titular %s, e o cenário a declara de %s (%s)"
                       % (a["alias"], self.holder_of(account), a["holder"], holder))
            done[a["alias"]] = {"id": account["id"], "holder": holder, "ledger": self.lg.ledger}
            h.save_state(self.state)
        print("contas tit.  %d" % len(self.holder_accounts()))

    def check_holder_accounts(self):
        """Each holder account answers its holder, and its instrument the scenario's parties."""
        for a in self.holder_accounts():
            entry = (self.state.get("holderAccounts") or {}).get(a["alias"]) or {}
            if self.deleted("accounts", a["alias"]):
                # The listing no longer answers it, and its instrument went with it.
                status, _ = self.midaz.call("GET", "%s/accounts/%s" % (self.lg.lp, entry.get("id")), ok=(200, 404))
                if status != 404:
                    h.fail("a conta %s: o setup a apagou, e o Midaz ainda a responde (%d)" % (a["alias"], status))
                continue
            account = self.lg.account(a["alias"])
            if account is None or account.get("id") != entry.get("id"):
                h.fail("a conta %s não é a que o setup registrou; rode setup antes" % a["alias"])
            if self.holder_of(account) != entry.get("holder"):
                h.fail("a conta %s responde o titular %s, e o setup registrou %s"
                       % (a["alias"], self.holder_of(account), entry.get("holder")))
            found = self.midaz.items("%s/instruments?account_id=%s" % (self.op, account["id"]))
            if len(found) != 1:
                h.fail("a conta %s tem %d instrumentos; esperava 1" % (a["alias"], len(found)))
            inst = found[0]
            got = sorted((digits(p.get("document")), p.get("role")) for p in inst.get("relatedParties") or [])
            history = (self.sc.get("instrumentHistory") or {}).get(a["alias"])
            # An instrument replaced by the history is deleted: the live one is the last step's.
            want = sorted((digits(p["document"]), p["role"])
                          for p in (history[-1] if history else a).get("relatedParties") or [])
            if got != want:
                h.fail("o instrumento da conta %s tem os vinculados %s, e o cenário declara %s" % (a["alias"], got, want))
            if ((inst.get("regulatoryFields") or {}).get("accountType")) != a["accountType"]:
                h.fail("o instrumento da conta %s tem accountType %s, e o cenário declara %s"
                       % (a["alias"], (inst.get("regulatoryFields") or {}).get("accountType"), a["accountType"]))
            entry["instrument"] = inst.get("id")

    # -- instruments the history replaces ----------------------------------------

    def swap_instruments(self):
        """Replace, through the API, the live instrument of each account `instrumentHistory`
        names, one step at a time: the live one is deleted and the step's is created in its
        place (Midaz keeps one live instrument per account; the index is partial on deleted_at).
        Every instrument is created today, and the deleted ones stay in the CRM with their
        parties: the months before today read them as the Reporter reads a swap made by hand."""
        done = self.state.setdefault("instrumentSwaps", {})
        for alias, steps in (self.sc.get("instrumentHistory") or {}).items():
            account = self.lg.account(alias)
            if account is None:
                h.fail("instrumentHistory: a conta %s não existe; rode setup antes" % alias)
            holder = self.state["holders"][self.holder_accounts_by_alias()[alias]["holder"]]["id"]
            kind = self.holder_accounts_by_alias()[alias]["accountType"]
            for index, step in enumerate(steps):
                if str(index) in done.setdefault(alias, {}):
                    continue
                for live in self.midaz.items("%s/instruments?account_id=%s" % (self.op, account["id"])):
                    self.midaz.call("DELETE", "%s/holders/%s/instruments/%s" % (self.op, holder, live["id"]),
                                    ok=(200, 204, 404))
                body = {"ledgerId": self.lg.ledger, "accountId": account["id"], "regulatoryFields": {"accountType": kind}}
                if step.get("bankingDetails"):
                    body["bankingDetails"] = step["bankingDetails"]
                if step.get("relatedParties"):
                    body["relatedParties"] = step["relatedParties"]
                _, created = self.midaz.call("POST", "%s/holders/%s/instruments" % (self.op, holder), body,
                                             idempotency="%s-swap-%s-%d" % (self.slug, alias, index))
                done[alias][str(index)] = {"id": created["id"]}
                h.save_state(self.state)
        if self.sc.get("instrumentHistory"):
            print("instrumentos trocados  %s" % sum(len(v) for v in self.sc["instrumentHistory"].values()))

    def holder_accounts_by_alias(self):
        return {a["alias"]: a for a in self.holder_accounts()}

    # -- instruments on accounts without holder ----------------------------------

    def ensure_instruments(self):
        """The instrument of each account without holder the scenario names, once."""
        done = self.state.setdefault("instruments", {})
        for inst in self.sc.get("instruments") or []:
            account = self.lg.account(inst["account"])
            if account is None:
                h.fail("instrumento: a conta %s não existe; rode setup antes" % inst["account"])
            found = self.midaz.items("%s/instruments?account_id=%s" % (self.op, account["id"]))
            if found:
                created = found[0]
            else:
                holder = self.state["holders"][inst["holder"]]["id"]
                body = {"ledgerId": self.lg.ledger, "accountId": account["id"],
                        "regulatoryFields": {"accountType": inst["accountType"]}}
                if inst.get("bankingDetails"):
                    body["bankingDetails"] = inst["bankingDetails"]
                if inst.get("relatedParties"):
                    body["relatedParties"] = inst["relatedParties"]
                _, created = self.midaz.call("POST", "%s/holders/%s/instruments" % (self.op, holder), body,
                                             idempotency="%s-instrument-%s" % (self.slug, inst["account"]))
            done[inst["account"]] = {"id": created["id"], "account": account["id"], "ledger": self.lg.ledger}
            h.save_state(self.state)
        if self.sc.get("instruments"):
            print("instrumentos %d" % len(self.sc["instruments"]))

    # -- fee packages ------------------------------------------------------------

    def package_route(self, p):
        """The package's own transaction route: payer, receiver and fee account legs."""
        legs = [self.lg.routes[self.lg.leg_route(p[k])] for k in ("debit", "credit", "feeAccount")]
        title = "tarifa %s %s -> %s +%s [%s]" % (p["key"], p["debit"], p["credit"], p["feeAccount"],
                                                 " ".join(r[-8:] for r in legs))
        cache = self.state.setdefault("transactionRoutes", {})
        if title not in cache:
            found = [r for r in self.midaz.items(self.lg.lp + "/transaction-routes") if r.get("title") == title]
            if found:
                cache[title] = found[0]["id"]
            else:
                _, created = self.midaz.call("POST", self.lg.lp + "/transaction-routes",
                                             {"title": title, "operationRoutes": legs})
                cache[title] = created["id"]
        return cache[title]

    def ensure_packages(self):
        done = self.state.setdefault("packages", {})
        for p in self.sc.get("packages") or []:
            route = self.package_route(p)
            found = [x for x in self.midaz.items("%s/packages?transactionRoute=%s" % (self.lp2, route))
                     if x.get("feeGroupLabel") == p["label"]]
            if found:
                package = found[0]
            else:
                fee = {"feeLabel": p["label"], "priority": 1, "referenceAmount": "originalAmount",
                       "isDeductibleFrom": False, "deferrable": bool(p.get("deferrable")),
                       "creditAccount": p["feeAccount"],
                       "routeFrom": self.lg.routes[self.lg.leg_route(p["debit"])],
                       "routeTo": self.lg.routes[self.lg.leg_route(p["feeAccount"])],
                       "calculationModel": {"applicationRule": "flatFee",
                                            "calculations": [{"type": "flat", "value": p["amount"]}]}}
                _, package = self.midaz.call("POST", self.lp2 + "/packages", {
                    "feeGroupLabel": p["label"], "minimumAmount": p.get("min", "0"),
                    "maximumAmount": p.get("max", "1000000000"), "enable": True,
                    "transactionRoute": route, "fees": {"tarifa": fee}})
            done[p["key"]] = {"id": package["id"], "route": route, "ledger": self.lg.ledger}
            h.save_state(self.state)
        print("pacotes      %d" % len(self.sc.get("packages") or []))

    # -- transactions --------------------------------------------------------------

    def post_transactions(self):
        for t in self.sc.get("transactions") or []:
            kind = t.get("kind", "transfer")
            if kind in POSTED_BY_LEDGER:
                plain = dict(t, **POSTED_BY_LEDGER[kind])
                if kind not in ("block", "unblock"):
                    plain.pop("kind", None)
                self.lg.post_one(plain)
                entry = self.state["transactions"][t["key"]]
                if kind == "hold" and "runDate" not in entry:
                    self.run_date(entry)
                    h.save_state(self.state)
            else:
                self.post_undated(t, kind)

    def post_undated(self, t, kind):
        done = self.state.setdefault("transactions", {})
        key = t["key"]
        if (done.get(key) or {}).get("finished"):
            return
        entry = done.setdefault(key, {})
        idem = "%s-%s" % (self.slug, key)

        if kind in ("commit", "cancel", "revert"):
            origin = (done.get(t["of"]) or {}).get("id")
            if not origin:
                h.fail("%s: %s de %s, que ainda não foi lançado" % (key, kind, t["of"]))
            _, answer = self.midaz.call("POST", "%s/transactions/%s/%s" % (self.lg.lp, origin, kind), idempotency=idem)
            # A commit or a cancel changes the hold itself; a revert is a new transaction.
            entry["id"] = answer["id"] if kind == "revert" else origin
        elif kind == "fee":
            p = self.state["packages"][t["package"]]
            leg = lambda alias: {"alias": alias, "amount": t["amount"], "organizationId": self.lg.org,
                                 "ledgerId": self.lg.ledger,
                                 "operationRouteId": self.lg.routes[self.lg.leg_route(alias)]}
            _, answer = self.midaz.call("POST", "/v2/transactions/direct", {
                "description": t["description"], "asset": "BRL", "amount": t["amount"], "routeId": p["route"],
                "metadata": {"homologacao": key}, "debits": [leg(t["debit"])], "credits": [leg(t["credit"])]},
                idempotency=idem)
            if (answer.get("metadata") or {}).get("packageAppliedID") != p["id"]:
                h.fail("%s: o Midaz não aplicou o pacote %s (respondeu %s)"
                       % (key, t["package"], (answer.get("metadata") or {})))
            entry["id"] = answer["id"]
        elif kind == "collect":
            body = {"accountAlias": t["account"]}
            if t.get("maxAmount"):
                body["maxAmount"] = t["maxAmount"]
            _, answer = self.midaz.call("POST", self.lp2 + "/fee-debts/collect", body, idempotency=idem)
            if not answer.get("transactionId"):
                h.fail("%s: a cobrança da dívida de tarifa de %s não cobrou nada (%s)" % (key, t["account"], answer))
            entry["id"] = answer["transactionId"]
            entry["collected"] = answer.get("collected")

        self.run_date(entry)
        entry["finished"] = True
        h.save_state(self.state)
        print("lançamento   %s  %s %s  (no dia %s)" % (key, kind, entry["id"], entry["runDate"]))

    # -- closes ----------------------------------------------------------------------

    def close_accounts(self):
        done = self.state.setdefault("closed", {})
        for alias in self.sc.get("close") or []:
            account = self.lg.account(alias)
            _, current = self.midaz.get("%s/accounts/%s" % (self.lg.lp, account["id"]))
            if not current.get("closedAt"):
                balances = self.midaz.items("%s/accounts/%s/balances" % (self.lg.lp, account["id"]))
                left = ["%s: disponível %s, retido %s" % (b.get("key"), b.get("available"), b.get("onHold"))
                        for b in balances
                        if Decimal(str(b.get("available") or 0)) != 0 or Decimal(str(b.get("onHold") or 0)) != 0]
                if left:
                    h.fail("a conta %s não fecha com saldo (%s); declare antes do close um lançamento que a zere"
                           % (alias, "; ".join(left)))
                current = self.close(alias, account)
            entry = done.setdefault(alias, {})
            if "runDate" not in entry:
                self.run_date(entry)
            # closedAt is Midaz's, in UTC: the month a document cuts it in is the
            # Brasília day of that instant, recorded beside it.
            entry.update(id=account["id"], closedAt=current["closedAt"], ledger=self.lg.ledger)
            h.save_state(self.state)
        print("encerradas   %d" % len(self.sc.get("close") or []))

    # 409s the close answers while earlier work on the account is still settling
    # (0518 persistence pending, 0526 held by another operation, 0522 closing in
    # progress): Midaz says to try again shortly. 0521 is an account already closed.
    CLOSE_LATER = ("0518", "0522", "0526")
    CLOSE_DELAYS = (1, 2, 3, 5, 5, 10, 10, 15, 15, 30)

    def close(self, alias, account):
        path = "%s/accounts/%s" % (self.lg.lp, account["id"])
        for delay in self.CLOSE_DELAYS + (None,):
            status, answer = self.midaz.call("POST", "%s/accounts/%s/close" % (self.lp2, account["id"]),
                                             ok=(200, 201, 204, 409))
            code = (answer or {}).get("code") if status == 409 else None
            if code is not None and code != "0521" and (code not in self.CLOSE_LATER or delay is None):
                h.fail("a conta %s não fechou: %s" % (alias, answer))
            if code in self.CLOSE_LATER:
                h.time.sleep(delay)
                continue
            _, current = self.midaz.get(path)
            if current.get("closedAt"):
                return current
            if delay is None:
                break
            h.time.sleep(delay)
        h.fail("a conta %s não responde closedAt depois do close" % alias)

    # -- deletes ---------------------------------------------------------------------

    def delete_entries(self):
        """Soft-delete, through the API, the accounts and then the holders `delete` names."""
        delete = self.sc.get("delete") or {}
        done = self.state.setdefault("deleted", {})
        for alias in delete.get("accounts") or []:
            if self.deleted("accounts", alias):
                continue
            entry = (self.state.get("holderAccounts") or {}).get(alias) or {}
            if not entry.get("id"):
                h.fail("delete: a conta %s não foi aberta pelo setup" % alias)
            # Balances first: Midaz refuses (0124) to delete an account with funds.
            self.midaz.call("DELETE", "%s/accounts/%s" % (self.lg.lp, entry["id"]), ok=(200, 204, 404))
            record = {"id": entry["id"]}
            self.run_date(record)
            done.setdefault("accounts", {})[alias] = record
            self.lg.accounts.pop(alias, None)
            h.save_state(self.state)
            print("apagada      conta %s (%s)" % (alias, entry["id"]))
        for key in delete.get("holders") or []:
            if self.deleted("holders", key):
                continue
            self.delete_holder(key)

    def delete_holder(self, key):
        """Soft-delete one holder the setup created, through the API, and record it."""
        entry = (self.state.get("holders") or {}).get(key) or {}
        if not entry.get("id"):
            h.fail("delete: o titular %s não foi criado pelo setup" % key)
        self.midaz.call("DELETE", "%s/holders/%s" % (self.op, entry["id"]), ok=(200, 204, 404))
        record = {"id": entry["id"]}
        self.run_date(record)
        self.state.setdefault("deleted", {}).setdefault("holders", {})[key] = record
        h.save_state(self.state)
        print("apagado      titular %s (%s)" % (key, entry["id"]))

    def missing(self):
        """What setup recorded but Midaz does not answer, beyond the transactions."""
        out = []
        for hd in self.sc.get("holders") or []:
            if not (self.state.get("holders") or {}).get(hd["key"]):
                out.append("titular " + hd["key"])
        for a in self.holder_accounts():
            if not (self.state.get("holderAccounts") or {}).get(a["alias"]):
                out.append("conta " + a["alias"])
        for p in self.sc.get("packages") or []:
            if not (self.state.get("packages") or {}).get(p["key"]):
                out.append("pacote " + p["key"])
        for alias in self.sc.get("close") or []:
            if not (self.state.get("closed") or {}).get(alias):
                out.append("encerramento " + alias)
        for alias in (self.sc.get("delete") or {}).get("accounts") or []:
            if not self.deleted("accounts", alias):
                out.append("apagamento da conta " + alias)
        replaced = [hd["key"] for hd in self.sc.get("holders") or [] if "replacedBy" in hd]
        for key in ((self.sc.get("delete") or {}).get("holders") or []) + replaced:
            if not self.deleted("holders", key):
                out.append("apagamento do titular " + key)
        return out


def setup(lg):
    """Build the scenario: ledger pieces, CRM, packages, entries, closes; then read it back."""
    crm = Crm(lg)
    lg.ensure_asset()
    lg.ensure_account_types()
    crm.ensure_holders()
    crm.check_holders()
    crm.ensure_holder_accounts()
    lg.ensure_accounts()
    crm.ensure_instruments()
    crm.swap_instruments()
    lg.ensure_balances()
    lg.ensure_overdraft()
    lg.ensure_operation_routes()
    crm.ensure_packages()
    crm.post_transactions()
    crm.close_accounts()
    crm.delete_entries()
    crm.check_holders()
    crm.check_holder_accounts()
    h.save_state(lg.state)


def verify(lg):
    """For `ledger` and `reports`: refuse a setup that did not finish; read the CRM back."""
    crm = Crm(lg)
    missing = crm.missing()
    if missing:
        h.fail("o setup não terminou: %s; rode setup antes" % ", ".join(missing[:8]))
    crm.check_holders()
    crm.check_holder_accounts()


def run_dates(state):
    """The tokens an expected file uses for the day Midaz wrote the undated entries."""
    day = state.get("runDate")
    if not day:
        return {}
    # The parameter is AAAA-MM; the event file writes the month AAAAMM.
    return {"{runDay}": day, "{runMonth}": day[:7], "{runMonthCompact}": day[:4] + day[5:7]}


# ===========================================================================
# O lado do Reporter: gerações divididas, resultados da Receita, exclusões pelo
# relatório excluído e a prévia dos parâmetros derivados.
#
# Uma entrada do gabarito de um documento DIVIDIDO (EVENT_DOCUMENTS `split`) é uma
# geração: um filho por declarado, cada um julgado como um evento. As entradas com
# `action` não geram pela rota comum:
#   - `results`: importa o resultado da Receita de eventos gerados antes (por
#     `of`, o label da entrada, e `child`, a chave do filho), como retorno XML
#     (`lot` v1_1_0 ou v1_0_0), CSV ou JSON, e confere a resposta e cada relatório;
#   - `exclusion`: gera a exclusão a partir do relatório excluído (`of`), julga,
#     aprova e, com `result`, importa a aceitação e confere a marca no excluído;
#   - `preview`: a prévia dos parâmetros derivados das entregas (`fromFilings`).
# ===========================================================================

ACTIONS = ("results", "exclusion", "preview")
# O `source` que o Reporter grava para cada forma de importar.
RESULT_FORMS = {"return-xml": "xml", "csv": "csv", "json": "api"}
RESULT_ROUTES = {"return-xml": "/v1/regulatory/results/return-xml", "csv": "/v1/regulatory/results/csv",
                 "json": "/v1/regulatory/results"}
# As contagens da resposta da importação, e o nome de cada desfecho num item.
COUNT_KEYS = ("accepted", "refused", "duplicate", "conflict", "unknownEvent", "notFinal",
              "institutionMismatch", "invalid", "notAttempted")
OUTCOME_OF = {"accepted": "accepted", "refused": "refused", "duplicate": "duplicate", "conflict": "conflict",
              "unknownEvent": "unknown_event", "notFinal": "not_final",
              "institutionMismatch": "institution_mismatch", "invalid": "invalid", "notAttempted": "not_attempted"}
RETURN_SCHEMAS = os.path.join("br", "rfb", "e-financeira", "schema")
LOT_SCHEMA = "retornoLoteEventosAssincrono-v1_1_0.xsd"
EVENT_RETURN_SCHEMA = "retornoEvento-v1_5_0.xsd"
LOT_NAMESPACE = "http://www.eFinanceira.gov.br/schemas/retornoLoteEventosAssincrono/%s"
EVENT_RETURN_NAMESPACE = "http://www.eFinanceira.gov.br/schemas/retornoEvento/v1_5_0"
LOT_VERSIONS = ("v1_1_0", "v1_0_0")
# Os limites da Receita e do Reporter: 50 eventos por lote (retornoEventos), 20
# arquivos por importação, 1 000 resultados JSON, 20 000 linhas de CSV, 200
# rascunhos por aprovação em lote.
EVENTS_PER_LOT = 50
FILES_PER_IMPORT = 20
JSON_PER_IMPORT = 1000
CSV_ROWS_PER_IMPORT = 20000
APPROVE_PER_REQUEST = 200
CSV_COLUMNS = ("eventId", "status", "receipt", "processedAt", "code", "message",
               "occurrenceKind", "occurrenceCode", "occurrenceMessage")


class Unresolved(Exception):
    """An entry names a filing this run did not generate or record."""


def key_text(split_key):
    """A child's key as the gabarito writes it: tpNI|NI."""
    return "|".join(split_key or [])


def chunks(items, size):
    return [items[i:i + size] for i in range(0, len(items), size)]


def is_split(document_id):
    return bool(h.EVENT_DOCUMENTS.get(document_id, {}).get("split"))


def check_entries(documents):
    """Stops the run when a generation, results, exclusion or preview entry cannot run.

    Called by homologate.check_event_entries, after the labels were found unique:
    every `of` names an entry listed BEFORE it that is generated (not refused, not
    errored, not a results or preview entry), a child is named only of a split
    entry and only among the children it declares, the counts of a results entry
    are the tally of its events' outcomes, and a split entry's children and
    absent keys are tpNI|NI and do not overlap.
    """
    by_label = {}
    for doc in documents:
        label, action = doc.get("label"), doc.get("action")
        if action is not None and action not in ACTIONS:
            h.fail("%r: action %r; o gabarito conhece %s" % (label, action, ", ".join(ACTIONS)))
        if action in ("exclusion", "preview") and doc.get("documentId") not in h.EVENT_DOCUMENTS:
            h.fail("%r: %s de %r, que não é um evento da e-Financeira" % (label, action, doc.get("documentId")))
        if is_split(doc.get("documentId")) and action is None:
            children, absent = doc.get("children") or {}, doc.get("absent") or []
            both = sorted(set(children) & set(absent))
            if both:
                h.fail("%r: %s está em children e em absent" % (label, ", ".join(both)))
            for key in list(children) + list(absent) + list(doc.get("only") or []):
                if len(key.split("|")) != 2:
                    h.fail("%r: a chave %r não é tpNI|NI" % (label, key))
            if doc.get("rerun") not in (None, "skipped"):
                h.fail("%r: rerun %r; o gabarito conhece só \"skipped\"" % (label, doc.get("rerun")))
            failed = doc.get("failedWith")
            if failed is not None:
                if not isinstance(failed, list) or not failed or not all(isinstance(t, str) and t for t in failed):
                    h.fail("%r: failedWith é a lista dos trechos que o motivo da falha diz" % label)
                if children or doc.get("approve") or doc.get("rerun"):
                    h.fail("%r: failedWith espera a geração Failed, sem filho, aprovação nem repetição" % label)
        if doc.get("once") and not doc.get("approve"):
            h.fail("%r: once sem approve: só uma entrega aprovada é julgada no lugar" % label)
        targets = []
        if action == "exclusion":
            targets = [doc] + list(doc.get("untouched") or [])
        elif action == "results":
            if doc.get("form") not in RESULT_FORMS:
                h.fail("%r: form %r; o gabarito conhece %s" % (label, doc.get("form"), ", ".join(RESULT_FORMS)))
            if doc.get("form") == "return-xml" and doc.get("lot", "v1_1_0") not in LOT_VERSIONS:
                h.fail("%r: lot %r; o retorno da Receita é %s" % (label, doc.get("lot"), " ou ".join(LOT_VERSIONS)))
            if not doc.get("events"):
                h.fail("%r: um resultado sem events" % label)
            for e in doc["events"]:
                if ("of" in e) == ("eventId" in e):
                    h.fail("%r: cada evento diz `of` (a entrada gerada) ou `eventId`, um só: %s" % (label, e))
                if e.get("status") not in ("accepted", "refused"):
                    h.fail("%r: status %r; o resultado é accepted ou refused" % (label, e.get("status")))
                if e.get("outcome", e["status"]) not in OUTCOME_OF:
                    h.fail("%r: outcome %r; a importação conhece %s" % (label, e.get("outcome"), ", ".join(OUTCOME_OF)))
            tally = first_import_counts(doc["events"])
            declared = {k: v for k, v in (doc.get("counts") or {}).items() if v}
            if doc.get("counts") is not None and declared != {k: v for k, v in tally.items() if v}:
                h.fail("%r: counts %s não é a soma dos desfechos dos eventos %s" % (label, doc["counts"], tally))
            targets = [e for e in doc["events"] if "of" in e] + list(doc.get("marks") or [])
            for m in doc.get("marks") or []:
                by = by_label.get(m.get("by"))
                if by is None or by.get("documentId") not in h.EVENT_DOCUMENTS or by.get("refused") or by.get("errored"):
                    h.fail("%r: marks diz by %r, que não é uma entrada gerada listada antes" % (label, m.get("by")))
        for t in targets:
            earlier = by_label.get(t.get("of"))
            if earlier is None:
                h.fail("%r: of nomeia %r, que não é uma entrada listada antes no gabarito" % (label, t.get("of")))
            if earlier.get("refused") or earlier.get("errored") or earlier.get("action") in ("results", "preview"):
                h.fail("%r: of nomeia %r, que não gera uma entrega" % (label, t["of"]))
            split = is_split(earlier.get("documentId")) and not earlier.get("action")
            if split and not t.get("child"):
                h.fail("%r: %r é uma geração dividida; diga o filho em `child`" % (label, t["of"]))
            if t.get("child") and not split:
                h.fail("%r: child %r, e %r não é uma geração dividida" % (label, t["child"], t["of"]))
            if t.get("child") and t["child"] not in (earlier.get("children") or {}):
                h.fail("%r: o filho %s não está em children de %r" % (label, t["child"], t["of"]))
        by_label[label] = doc


def run_entry(rep, lg, args, doc, institution, run):
    """One entry that is not a plain event generation: dispatched by its action."""
    action = doc.get("action")
    if action == "results":
        return results_entry(rep, lg, args, doc, run)
    if action == "exclusion":
        return exclusion_entry(rep, lg, args, doc, institution, run)
    if action == "preview":
        return preview_entry(rep, lg, args, doc, institution, run)
    return generation_entry(rep, lg, args, doc, institution, run)


def say(problems, name, label, line):
    print("%-6s %-22s %-28s %s" % ("OK" if not problems else "FALHOU", name, label, line))
    for p in problems:
        print("         - " + p)
    return int(bool(problems))


def warning_problems(got, want):
    """The warnings answered against the gabarito's: the same ids, each count and values given."""
    got = {w.get("id"): w for w in got or []}
    want = {w["id"]: w for w in want}
    problems = ["falta o aviso %s" % i for i in sorted(set(want) - set(got))]
    for i in sorted(set(got) - set(want)):
        problems.append("aviso a mais %s (%s): %s" % (i, got[i].get("count"), (got[i].get("message") or "")[:120]))
    for i in sorted(set(want) & set(got)):
        if "count" in want[i] and got[i].get("count") != want[i]["count"]:
            problems.append("aviso %s: count %s, esperado %s" % (i, got[i].get("count"), want[i]["count"]))
        if "values" in want[i] and sorted(got[i].get("values") or []) != sorted(want[i]["values"]):
            problems.append("aviso %s: values %s, esperado %s" % (i, got[i].get("values"), want[i]["values"]))
    return problems


def event_id_of(report, prefix="ID"):
    """The event id of a report as an import names it: the contract's prefix + the value drawn."""
    drawn = report.get("generatedIds") or []
    values = [g.get("value") for g in drawn if (g.get("field") or "").endswith(".eventId")]
    if not values and len(drawn) == 1:
        values = [drawn[0].get("value")]
    if len(values) != 1 or not values[0]:
        raise Unresolved("o relatório %s não diz o id do evento (generatedIds %s)" % (report.get("id"), drawn))
    return prefix + values[0]


# O id do evento no retorno da Receita: "ID" + os 18 dígitos (o xs:ID do lote).
RECEITA_PREFIX = "ID"


def event_prefix(rep, run, document_id):
    """How the Reporter matches an event id of the document: `filing.eventId.prefix` of
    the contract the run's subscription serves, or "" when the contract declares no
    `filing.eventId` (then only the value as drawn, the index.csv's, matches)."""
    cache = run.setdefault("prefixes", {})
    if document_id not in cache:
        subscription = (run.get("subscriptions") or {}).get(document_id)
        filing = {}
        if subscription:
            _, contract = rep.get("/v1/regulatory/subscriptions/%s/contract" % subscription)
            filing = (contract or {}).get("filing") or {}
        event = filing.get("eventId")
        cache[document_id] = (event.get("prefix") or "") if isinstance(event, dict) else None
    return cache[document_id]


def spelling(rep, run, document_id, form):
    """The prefix this import writes before the drawn value.

    JSON and CSV write what the contract matches by. A return file always writes
    ID + value, as the Receita does: under a contract without `filing.eventId`
    the Reporter cannot match it, and the gabarito says so (outcome).
    """
    prefix = event_prefix(rep, run, document_id)
    if form == "return-xml":
        return RECEITA_PREFIX
    return prefix or ""


def wait_report(rep, report, attempts=60):
    for _ in range(attempts):
        _, got = rep.get("/v1/reports/" + report)
        if got.get("status") != "Processing":
            return got
        time.sleep(2)
    return got


# ---------------------------------------------------------------------------
# A geração dividida
# ---------------------------------------------------------------------------

def generation_body(doc):
    body = {"parameters": doc["parameters"]}
    if doc.get("only"):
        body["only"] = [k.split("|") for k in doc["only"]]
    return body


def wait_generation(rep, generation, timeout):
    """The generation once Done or Failed; as last read when `timeout` seconds pass."""
    deadline = time.monotonic() + timeout
    while True:
        _, got = rep.get("/v1/regulatory/generations/" + generation)
        if got.get("status") in ("Done", "Failed") or time.monotonic() >= deadline:
            return got
        time.sleep(2)


def institution_subscriptions(rep, subscription, document_id, institution):
    """The run's subscription first, then the institution's other subscriptions of the
    document, deactivated or not.

    A new version of the document replaces the subscription (the old pin is kept, with
    its reports), and the original the old one approved is still the original of its
    keys: asked again under the new pin, every key would skip with RPT-0197. The
    approved generation is therefore looked for in all of them, as an event's approved
    original is found by document and CNPJ in any subscription.
    """
    found = [subscription]
    for status in ("active", "inactive"):
        for item in rep.items("/v1/regulatory/subscriptions?status=%s" % status):
            if (item.get("documentId") == document_id and item.get("institutionId") == institution
                    and item["id"] not in found):
                found.append(item["id"])
    return found


def approved_generation(rep, subscriptions, doc):
    """The newest generation of the subscriptions with the entry's parameters (and
    `only`) whose children are approved: Done, with a Final child and no Draft left.
    The list leaves out `only`, `skipped` and `warnings`, so each candidate is read
    whole before it is compared and judged. `subscriptions` is the run's one or the
    ids `institution_subscriptions` found, the run's first."""
    want_only = sorted(tuple(k.split("|")) for k in doc.get("only") or [])
    for subscription in [subscriptions] if isinstance(subscriptions, str) else subscriptions:
        for listed in rep.items("/v1/regulatory/subscriptions/%s/generations" % subscription):
            if listed.get("status") != "Done":
                continue
            if any((listed.get("parameters") or {}).get(k) != v for k, v in doc["parameters"].items()):
                continue
            _, g = rep.get("/v1/regulatory/generations/" + listed["id"])
            if sorted(tuple(k) for k in g.get("only") or []) != want_only:
                continue
            base = "/v1/regulatory/generations/%s/reports?limit=1&status=" % g["id"]
            _, finals = rep.get(base + "Final")
            _, drafts = rep.get(base + "Draft")
            if (finals or {}).get("items") and not (drafts or {}).get("items"):
                return g
    return None


# What the Reporter materializes from a checkout's document when a subscription adopts it: the
# contract, the template, the reference binding and the files the contract names (the files of
# metadata.sourceOfTruth and the tables it reads with `from: <file>.yaml`).
FIXED_FILES = ("contract.yaml", "template.tpl")
BINDING_FILE = "binding.example.yaml"


def contract_files(folder):
    """The files, relative to the document folder, that the contract names: each value of
    metadata.sourceOfTruth that is a file in the folder (a URL is not) and each `from: x.yaml`
    table. Read from the contract text, as contract_version does: the harness has no YAML parser."""
    path = os.path.join(folder, "contract.yaml")
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    names = []
    block = re.search(r"^  sourceOfTruth:[ \t]*\n((?:    .*\n|[ \t]*\n)+)", text, re.M)
    for line in (block.group(1).splitlines() if block else []):
        found = re.match(r"""^    [\w-]+:\s*["']?([^"'\s#]+)["']?""", line)
        if found and "://" not in found.group(1):
            names.append(found.group(1))
    names += re.findall(r"""^\s*from:\s*["']?([^"'\s#]+\.ya?ml)["']?""", text, re.M)
    return sorted({n for n in names if os.path.isfile(os.path.join(folder, n))})


def fingerprint_sources(args, document_id):
    """(name, path) of every file the digest covers, in a fixed order: the contract, the template
    and the files the contract names come from the catalog root the Reporter mounts (`--catalog`);
    the reference binding comes from the root that is applied to the subscriptions (`--bindings`,
    or the catalog without it)."""
    folder = os.path.join(args.catalog, h.document_dir(document_id))
    binding_folder = os.path.join(getattr(args, "bindings", None) or args.catalog, h.document_dir(document_id))
    named = sorted(set(FIXED_FILES) | set(contract_files(folder)))
    sources = [(name, os.path.join(folder, name)) for name in named]
    sources.append((BINDING_FILE, os.path.join(binding_folder, BINDING_FILE)))
    return sources


def check_roots(args):
    """Refuses a run whose `--catalog` and `--bindings` are different checkouts, unless
    `--distinct-roots` says they are meant to be: the contract and the template the Reporter
    materializes come from the catalog it mounts, the binding from `--bindings`, and a digest
    of two checkouts says nothing about either."""
    bindings = getattr(args, "bindings", None)
    if not bindings or os.path.realpath(bindings) == os.path.realpath(args.catalog):
        return
    if getattr(args, "distinct_roots", False):
        return
    h.fail("--catalog (%s) e --bindings (%s) são raízes diferentes: o contrato e o modelo vêm do catálogo que o "
           "Reporter monta, o mapeamento de --bindings, e a impressão digital das evidências cobriria dois "
           "checkouts. Aponte os dois para o mesmo, ou passe --distinct-roots se for de propósito"
           % (args.catalog, bindings))


def catalog_version(rep, document_id):
    """The version of the document the Reporter's catalog carries now (the list answers it
    with or without a subscription)."""
    _, listed = rep.get("/v1/regulatory/documents")
    return next((d.get("version") for d in listed.get("items") or [] if d.get("id") == document_id), None)


def fingerprint(args, document_id):
    """A byte-exact digest of what the Reporter materializes from the document (see
    fingerprint_sources): comments and whitespace count, so a reworded comment changes it."""
    digest = hashlib.sha256()
    for name, path in fingerprint_sources(args, document_id):
        if not os.path.isfile(path):
            # A file the digest should cover and is not there makes a digest of less than the evidence:
            # two checkouts that differ in it would hash alike.
            h.fail("a impressão digital das evidências não tem o arquivo %s (%s): o checkout está incompleto"
                   % (name, path))
        with open(path, "rb") as fh:
            digest.update(name.encode() + b"\0" + fh.read() + b"\0")
    return digest.hexdigest()


def reuse_problems(rep, lg, args, gen, document_id):
    """Judge the evidence of an approved generation before it is reused in place: it must come
    from the catalog's CURRENT version of the document, adopted by a subscription of that
    version, and made from the same contract, template and reference binding the checkout has
    now. Prints the subscription and the contract version it ran under, so a scenario never
    passes on old-version evidence unseen.

    The version string alone does not say it: a curator edits an unreleased document without
    changing its number, and a copy adopted before the edit is the same `1.1.0` and another
    contract. So the digest of the checkout's files is recorded in the state when a generation
    is approved, and a later run compares it; a generation approved before the digest existed
    has only its version to be judged by, and the run refuses it unless `--accept-unfingerprinted` says the
    evidence of that older approval is to be trusted by version alone."""
    current = catalog_version(rep, document_id)
    _, subscription = rep.get("/v1/regulatory/subscriptions/%s" % gen.get("subscriptionId"))
    adopted = subscription.get("adoptedVersion")
    history = subscription.get("adoptionHistory") or []
    adopted_at = history[-1].get("adoptedAt") if history else subscription.get("createdAt")
    recorded = (lg.state.get("generationFingerprints") or {}).get(gen.get("id"))
    print("         geração aprovada %s: assinatura %s, adotou a %s em %s; contrato %s da geração; catálogo na %s; "
          "conteúdo %s" % (gen.get("id"), gen.get("subscriptionId"), adopted, adopted_at, gen.get("documentVersion"),
                           current, "conferido pela impressão digital (exata em bytes: comentário e espaço contam)" if recorded else "só pela versão (aprovada antes da impressão digital)"))
    problems = []
    if current is None:
        problems.append("o Reporter não carrega %s; a geração aprovada não tem versão de catálogo para conferir"
                        % document_id)
    if current is not None and gen.get("documentVersion") != current:
        problems.append("a geração aprovada reaproveitada é do contrato %s, e a versão do catálogo é %s; evidência "
                        "de versão antiga não julga a versão atual (use uma organização nova ou gere de novo)"
                        % (gen.get("documentVersion"), current))
    if current is not None and adopted != current:
        problems.append("a assinatura da geração aprovada adotou a %s, e a versão do catálogo é %s"
                        % (adopted, current))
    if not recorded and not getattr(args, "accept_unfingerprinted", False):
        problems.append("a geração aprovada reaproveitada não tem impressão digital registrada (foi aprovada antes dela): "
                        "só a versão não diz que o contrato, o modelo e o mapeamento de referência são os do checkout; "
                        "use uma organização nova, gere de novo, ou passe --accept-unfingerprinted para confiar só na versão")
    if recorded and recorded != fingerprint(args, document_id):
        problems.append("o contrato, o modelo ou o mapeamento de referência do checkout mudaram desde que esta geração "
                        "foi aprovada: é o mesmo número de versão e outro conteúdo (a impressão digital é exata em "
                        "bytes: um comentário ou um espaço mudado conta); use uma organização nova ou gere de novo")
    return problems


def generation_children(rep, generation):
    """Every child of a generation, by its key tpNI|NI."""
    return {key_text(r.get("splitKey")): r for r in rep.items("/v1/regulatory/generations/%s/reports" % generation)}


def generation_problems(gen, doc, timeout):
    """The generation's status, counts, skipped keys and warnings against the gabarito.

    `failedWith` expects the generation to end Failed, its failureReason saying each
    of the texts listed: a refusal of the whole generation the gabarito documents.
    """
    problems = []
    if doc.get("failedWith") is not None:
        if gen.get("status") != "Failed":
            return ["a geração terminou %s, e o gabarito espera Failed dizendo %s"
                    % (gen.get("status"), doc["failedWith"])]
        reason = gen.get("failureReason") or ""
        return ["a falha não diz %r: %s" % (t, reason) for t in doc["failedWith"] if t not in reason]
    if gen.get("status") != "Done":
        if gen.get("status") == "Failed":
            problems.append("a geração terminou Failed: %s" % gen.get("failureReason"))
        else:
            problems.append("a geração não terminou em %ds (%s%s)" % (timeout, gen.get("status"),
                                                                     ", parada" if gen.get("stale") else ""))
        return problems
    counts = gen.get("counts") or {}
    for k, v in sorted((doc.get("counts") or {}).items()):
        if counts.get(k) != v:
            problems.append("counts.%s %s, esperado %s" % (k, counts.get(k), v))
    if "skipped" in doc:
        got = {(key_text(s.get("splitKey")), s.get("code")) for s in gen.get("skipped") or []}
        want = {(s["key"], s["code"]) for s in doc["skipped"]}
        for key, code in sorted(want - got):
            problems.append("a chave %s devia ser pulada com %s" % (key, code))
        for key, code in sorted(got - want):
            problems.append("a chave %s foi pulada com %s, e o gabarito não a pula" % (key, code))
        if gen.get("skippedTruncated"):
            problems.append("a lista de chaves puladas veio truncada; o gabarito não as confere todas")
    if "warnings" in doc:
        problems += warning_problems(gen.get("warnings"), doc["warnings"])
    return problems


def generation_archive(rep, generation, status):
    """The generation's zip for a status: {key: (row of index.csv, file bytes or None)}."""
    code, _, body = rep.raw("GET", "/v1/regulatory/generations/%s/download?status=%s" % (generation, status),
                            ok=(200, 409))
    if code == 409:
        return {}
    archive = zipfile.ZipFile(io.BytesIO(body))
    names = archive.namelist()
    if "index.csv" not in names:
        error = archive.read("ERROR.txt").decode("utf-8", "replace") if "ERROR.txt" in names else ""
        raise Unresolved("o zip da geração %s não tem index.csv: %s" % (generation, error.strip()[:300]))
    rows = list(csv.DictReader(io.StringIO(archive.read("index.csv").decode("utf-8")), delimiter=";"))
    out = {}
    for row in rows:
        # A cell a spreadsheet would read as a formula is prefixed with an apostrophe.
        row = {k: (v[1:] if v.startswith("'") else v) for k, v in row.items()}
        out[row["splitKey"]] = (row, archive.read(row["fileName"]) if row.get("fileName") else None)
    return out


def judge_children(rep, args, doc, gen, children, previous, lg, archived):
    """Every child against the gabarito: none missing, none extra, each file judged.

    Answers the problems and the event numbers judged. `previous` are the ids
    judged before in this run (None for a generation approved by an earlier run):
    every child's id must be above them, and no two children share one.
    """
    document_id = doc["documentId"]
    want = doc.get("children") or {}
    absent = set(doc.get("absent") or [])
    present = set(children)
    problems = []
    for key in sorted(present - set(want)):
        problems.append(("o filho %s está no gabarito como ausente, e foi gerado" if key in absent
                         else "filho a mais %s: o gabarito não o julga") % key)
    for key in sorted(set(want) - present):
        problems.append("falta o filho %s" % key)
    numbers = []
    cnpj = lg.sc["organization"]["legalDocument"]
    for key in sorted(set(want) & present):
        row, artifact = archived.get(key, (None, None))
        if row is None:
            problems.append("%s: o zip da geração não lista o filho" % key)
            continue
        if artifact is None:
            problems.append("%s: o zip não traz o arquivo (%s)" % (key, row.get("refusal") or "sem motivo"))
            continue
        with open(os.path.join(args.out, "%s-%s-%s-%s.xml" % (cnpj, h.EVENT_DOCUMENTS[document_id]["event"],
                                                             doc["label"], key.replace("|", "-"))), "wb") as fh:
            fh.write(artifact)
        judged, number = h.judge_event(document_id, artifact, want[key], args.catalog, list(previous or []) or None)
        problems += ["%s: %s" % (key, p) for p in judged]
        if number is not None:
            if row.get("eventId") and row["eventId"] != "%018d" % number:
                problems.append("%s: o index.csv diz o id %s e o arquivo ID%018d" % (key, row["eventId"], number))
            numbers.append(number)
    repeated = sorted({n for n in numbers if numbers.count(n) > 1})
    if repeated:
        problems.append("filhos com o mesmo id: %s" % ", ".join("ID%018d" % n for n in repeated))
    return problems, numbers


def approve_generation(rep, generation, children):
    """Approves every Draft child, 200 per request; answers what was not approved."""
    drafts = [c for c in children.values() if c.get("status") == "Draft"]
    problems = []
    for part in chunks(drafts, APPROVE_PER_REQUEST):
        _, answer = rep.call("POST", "/v1/regulatory/generations/%s/approve" % generation,
                             {"reports": [{"reportId": c["id"], "version": int(c.get("draftVersion") or 0)}
                                          for c in part]})
        for r in (answer or {}).get("results") or []:
            if r.get("status") != "approved":
                problems.append("o filho %s não foi aprovado: %s %s %s" % (r.get("reportId"), r.get("status"),
                                                                         r.get("code") or "", (r.get("detail") or "")[:150]))
    return problems


def rerun_skipped(rep, path, body, approved_keys, timeout):
    """A new generation of an approved period: every key skipped with RPT-0197, nothing created."""
    _, created = rep.call("POST", path, body, ok=(200, 201, 202))
    gen = wait_generation(rep, created["generation"]["id"], timeout)
    if gen.get("status") != "Done":
        return ["a geração repetida terminou %s: %s" % (gen.get("status"), gen.get("failureReason"))], gen
    problems = []
    counts = gen.get("counts") or {}
    if counts.get("created"):
        problems.append("a geração repetida criou %s filho(s); devia pular todos com RPT-0197" % counts["created"])
    skipped = {key_text(s.get("splitKey")): s.get("code") for s in gen.get("skipped") or []}
    other = sorted("%s %s" % (k, c) for k, c in skipped.items() if c != "RPT-0197")
    if other:
        problems.append("a geração repetida pulou com outro código: %s" % ", ".join(other[:8]))
    if counts.get("skipped") != len(approved_keys):
        problems.append("a geração repetida pulou %s chave(s); a aprovada tem %d" % (counts.get("skipped"),
                                                                                  len(approved_keys)))
    elif not gen.get("skippedTruncated") and set(skipped) != set(approved_keys):
        problems.append("a geração repetida pulou %s, e a aprovada tem %s" % (sorted(skipped), sorted(approved_keys)))
    return problems, gen


def generation_entry(rep, lg, args, doc, institution, run):
    """One generation of a split document: generated (or the approved one judged), every child judged.

    `counts`, `skipped` and `warnings` are checked against the generation record;
    `children` judges each child's file like an event (`elements`) and `absent`
    names keys that must not be generated; a child the gabarito does not name is
    "a mais". With `approve` the drafts are approved once every child passes;
    a later run finds that approved generation (same parameters and `only`) and
    judges it in place. `rerun: "skipped"` then asks the same generation again,
    which must skip every key with RPT-0197.
    """
    document_id, label = doc["documentId"], doc["label"]
    name = h.EVENT_DOCUMENTS[document_id]["event"]
    timeout = doc.get("timeout", 1800)
    subscription, how = h.event_subscription(rep, lg, args, document_id, doc, institution, run)
    path = "/v1/regulatory/subscriptions/%s/generations" % subscription
    body = generation_body(doc)
    if doc.get("refused"):
        return h.expect_generation_refusal(rep, subscription, doc, name, path, body)
    # The contract declares `closed: true`: a month that has not closed in Brasília
    # is refused today, and the same entry is generated and judged once it closes
    # (the month Midaz wrote a close or a hold in, {runMonth}).
    pending = h.open_period_refusal(document_id, doc)
    if pending:
        return h.expect_generation_refusal(rep, subscription, pending, name, path, body)

    # An approved original is judged in place in a later run (a second one would
    # skip every key with RPT-0197). So is a replacement marked `once`: a second
    # one would find the first one's children in flight and skip every key with
    # RPT-0275, so its children and the receipts they took are judged in place.
    reused = None
    if doc.get("approve") and (h.is_event_original(document_id, doc["parameters"]) or doc.get("once")):
        reused = approved_generation(rep, institution_subscriptions(rep, subscription, document_id, institution), doc)
    reuse_failed = []
    if reused:
        gen = reused
        reuse_failed = reuse_problems(rep, lg, args, gen, document_id)
    else:
        _, created = rep.call("POST", path, body, ok=(200, 201, 202))
        gen = wait_generation(rep, created["generation"]["id"], timeout)

    problems = reuse_failed + generation_problems(gen, doc, timeout)
    children = generation_children(rep, gen["id"]) if gen.get("status") == "Done" else {}
    if gen.get("status") == "Done":
        try:
            archived = generation_archive(rep, gen["id"], "final" if reused else "draft") if children else {}
        except Unresolved as err:
            archived, problems = {}, problems + [str(err)]
        judged, numbers = judge_children(rep, args, doc, gen, children, None if reused else run["ids"], lg, archived)
        problems += judged
        if not reused:
            run["ids"].extend(numbers)
    status = "Final" if reused else "Draft"
    if doc.get("failedWith") is not None:
        status = "Failed"
    if not problems and not reused and doc.get("approve"):
        problems += approve_generation(rep, gen["id"], children)
        children = generation_children(rep, gen["id"])
        left = sorted(k for k, c in children.items() if c.get("status") != "Final")
        if left:
            problems.append("aprovada, a geração ainda tem filho fora de Final: %s" % ", ".join(left[:8]))
        status = "Final"
        if not left:
            # What the generation was approved on, for a later run that judges it in place.
            lg.state.setdefault("generationFingerprints", {})[gen["id"]] = fingerprint(args, document_id)
            h.save_state(lg.state)
    if not problems and doc.get("rerun") == "skipped" and status == "Final":
        rerun, again = rerun_skipped(rep, path, body, list(children), timeout)
        problems += rerun
        print("         repetida: geração %s, %s pulada(s) com RPT-0197" % (again.get("id"),
                                                                            (again.get("counts") or {}).get("skipped")))

    run.setdefault("labels", {})[label] = {"document": document_id, "generation": gen.get("id"), "report": None,
                                           "children": {k: {"report": c["id"]} for k, c in children.items()}}
    counts = gen.get("counts") or {}
    return say(problems, name, label, "binding %-10s geração %s %s, %s filho(s), %s pulado(s)%s" % (
        how, gen.get("id"), status, len(children), counts.get("skipped"), " (a aprovada antes)" if reused else ""))


# ---------------------------------------------------------------------------
# O resultado da Receita
# ---------------------------------------------------------------------------

def first_import_counts(events):
    """The counts of the first import of these events: each one's outcome (its status by default)."""
    tally = {k: 0 for k in COUNT_KEYS}
    for e in events:
        tally[e.get("outcome", e["status"])] += 1
    return tally


def resolve_target(rep, run, ref, form="json"):
    """The report an entry names by `of` (and `child`): its id, the report and its event id,
    spelled as `form` writes it."""
    entry = (run.get("labels") or {}).get(ref["of"])
    if entry is None:
        raise Unresolved("%r não foi gerada nesta execução" % ref["of"])
    if ref.get("child"):
        child = (entry.get("children") or {}).get(ref["child"])
        if child is None:
            raise Unresolved("a geração %r não tem o filho %s" % (ref["of"], ref["child"]))
        report_id = child["report"]
    else:
        report_id = entry.get("report")
    if not report_id:
        raise Unresolved("%r não deixou relatório" % ref["of"])
    _, report = rep.get("/v1/reports/" + report_id)
    return report_id, report, event_id_of(report, spelling(rep, run, entry["document"], form))


def sent_code(e, form):
    """The code the regulator's result carries: the event's own, or the return's cdRetorno."""
    if e.get("code"):
        return e["code"]
    if form == "return-xml":
        return "0" if e["status"] == "accepted" else "1"
    return ""


def same_result(stored, e, form):
    """Whether a stored result is the one this import sends: then the import answers duplicate."""
    if not stored or stored.get("status") != e["status"]:
        return False
    if e["status"] == "accepted":
        return stored.get("receipt") == e.get("receipt")
    return ((stored.get("code") or "") == sent_code(e, form)
            and sorted(o.get("code") or "" for o in stored.get("occurrences") or [])
            == sorted(o.get("code") or "" for o in e.get("occurrences") or []))


def expected_counts(events, form):
    """The counts this import must answer: the first import's, with every event whose
    result an earlier run already stored moved to duplicate (importing again is idempotent)."""
    tally = {k: 0 for k in COUNT_KEYS}
    for e in events:
        outcome = e.get("outcome", e["status"])
        if outcome in ("accepted", "refused") and same_result(e.get("stored"), e, form):
            outcome = "duplicate"
        e["expect"] = outcome
        tally[outcome] += 1
    return tally


def multipart(parts):
    """A multipart/form-data body: parts are (field, file name, content type, bytes)."""
    boundary = "homologacao-" + uuid.uuid4().hex
    out = io.BytesIO()
    for field, filename, ctype, data in parts:
        out.write(("--%s\r\nContent-Disposition: form-data; name=\"%s\"; filename=\"%s\"\r\n"
                   "Content-Type: %s\r\n\r\n" % (boundary, field, filename, ctype)).encode("utf-8"))
        out.write(data)
        out.write(b"\r\n")
    out.write(("--%s--\r\n" % boundary).encode("utf-8"))
    return out.getvalue(), "multipart/form-data; boundary=" + boundary


def event_return(cnpj, e, stamp):
    """One retornoEvento (v1_5_0) for an event, as the Receita writes it, unsigned."""
    accepted = e["status"] == "accepted"
    occurrences = "".join(
        "<ocorrencias><tipo>%s</tipo>%s<codigo>%s</codigo><descricao>%s</descricao></ocorrencias>" % (
            "1" if o.get("kind") == "warning" else "2",
            "<localizacaoErroAviso>%s</localizacaoErroAviso>" % escape(o["location"]) if o.get("location") else "",
            escape(o["code"]), escape(o.get("message") or o["code"]))
        for o in e.get("occurrences") or [])
    digest = base64.b64encode(hashlib.sha1(e["eventId"].encode("utf-8")).digest()).decode("ascii")
    return ("<eFinanceira xmlns=\"%s\"><retornoEvento id=%s>"
            "<identificacaoEmpresaDeclarante><cnpjEmpresaDeclarante>%s</cnpjEmpresaDeclarante>"
            "</identificacaoEmpresaDeclarante>"
            "<dadosRecepcaoEvento><dhRecepcao>%s</dhRecepcao><dhProcessamento>%s</dhProcessamento>"
            "<tipoEvento>%s</tipoEvento><idEvento>%s</idEvento><hash>%s</hash>%s</dadosRecepcaoEvento>"
            "<status><cdRetorno>%s</cdRetorno><descRetorno>%s</descRetorno>%s</status>%s"
            "</retornoEvento></eFinanceira>") % (
        EVENT_RETURN_NAMESPACE, quoteattr(e["eventId"]), escape(cnpj), stamp, escape(e.get("processedAt") or stamp),
        escape(e.get("tipoEvento", "1")), escape(e["eventId"]), digest,
        "<nrRecibo>%s</nrRecibo>" % escape(e["excludedReceipt"]) if e.get("excludedReceipt") else "",
        escape(sent_code(e, "return-xml")), escape(e.get("message") or ("SUCESSO" if accepted else "ERRO")),
        "<dadosRegistroOcorrenciaEvento>%s</dadosRegistroOcorrenciaEvento>" % occurrences if occurrences else "",
        "<dadosReciboEntrega><numeroRecibo>%s</numeroRecibo></dadosReciboEntrega>" % escape(e["receipt"])
        if accepted else "")


def return_lot(cnpj, events, version, number):
    """One retornoLoteEventosAssincrono (v1_1_0 or v1_0_0) with these events, unsigned."""
    now = datetime.datetime.now(TZ).replace(microsecond=0)
    stamp = now.isoformat()
    text = ("<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n<eFinanceira xmlns=\"%s\">"
            "<retornoLoteEventosAssincrono id=\"RL%s%03d\"><cnpjDeclarante>%s</cnpjDeclarante>"
            "<status><cdResposta>2</cdResposta><descResposta>Lote processado com sucesso.</descResposta></status>"
            "<dadosRecepcaoLote><dhRecepcao>%s</dhRecepcao><versaoAplicativoRecepcao>homologacao"
            "</versaoAplicativoRecepcao><protocoloEnvio>3.%s.%d</protocoloEnvio></dadosRecepcaoLote>"
            "<dadosProcessamentoLote><dhProcessamento>%s</dhProcessamento></dadosProcessamentoLote>"
            "<retornoEventos>%s</retornoEventos></retornoLoteEventosAssincrono></eFinanceira>\n") % (
        LOT_NAMESPACE % version, now.strftime("%Y%m%d%H%M%S"), number, escape(cnpj), stamp, now.strftime("%Y%m"),
        number, stamp,
        "".join("<evento id=%s>%s</evento>" % (quoteattr(e["eventId"]), event_return(cnpj, e, stamp))
                for e in events))
    return text.encode("utf-8")


_LOT_SCHEMAS = {}


def lot_schema(folder, version):
    """The lot XSD of a version, without the signature.

    The catalog stores v1_1_0, the one in force. v1_0_0 is the same layout with
    its own namespace and a numeric `cnpjDeclarante` ([0-9]{14}; v1_1_0 opened it
    to the alphanumeric CNPJ): it is derived from v1_1_0 by exactly those two
    changes, each found exactly where expected, or the run stops.
    """
    if version in _LOT_SCHEMAS:
        return _LOT_SCHEMAS[version]
    relaxed = h.relaxed_schema(os.path.join(folder, LOT_SCHEMA))
    if version == "v1_1_0":
        _LOT_SCHEMAS[version] = relaxed
        return relaxed
    with open(relaxed, encoding="utf-8") as fh:
        text = fh.read()
    namespace, pattern = LOT_NAMESPACE % "v1_1_0", '<xs:pattern value="[0-9A-Z]{14}"/>'
    if text.count(namespace) != 2 or text.count(pattern) != 1:
        h.fail("%s mudou de forma: não sei derivar dele o lote v1_0_0" % LOT_SCHEMA)
    text = text.replace(namespace, LOT_NAMESPACE % version).replace(pattern, '<xs:pattern value="[0-9]{14}"/>')
    derived = os.path.join(os.path.dirname(relaxed), "retornoLoteEventosAssincrono-%s.xsd" % version)
    with open(derived, "w", encoding="utf-8") as fh:
        fh.write(text)
    _LOT_SCHEMAS[version] = derived
    return derived


def return_problems(catalog, data, version):
    """What the return XSDs say of a return file: the lot, then each retornoEvento inside it."""
    folder = os.path.join(catalog, RETURN_SCHEMAS)
    for name in (LOT_SCHEMA, EVENT_RETURN_SCHEMA, "xmldsig-core-schema.xsd"):
        if not os.path.exists(os.path.join(folder, name)):
            h.fail("o catálogo em --catalog (%s) não tem %s: os XSDs do retorno da Receita estão em %s"
                   % (catalog, name, RETURN_SCHEMAS))
    signed = b"http://www.w3.org/2000/09/xmldsig#" in data
    if signed:
        lot = h.resolved_schema(os.path.join(folder, LOT_SCHEMA)) if version == "v1_1_0" else None
        events = h.resolved_schema(os.path.join(folder, EVENT_RETURN_SCHEMA))
    else:
        lot = lot_schema(folder, version)
        events = h.relaxed_schema(os.path.join(folder, EVENT_RETURN_SCHEMA))
    problems = []
    if lot:
        problems += h.xsd_problems(lot, data, "o XSD do lote %s" % version)
    root = ET.fromstring(data)
    for evento in root.iter("{%s}evento" % (LOT_NAMESPACE % version)):
        for inner in evento:
            problems += h.xsd_problems(events, ET.tostring(inner, encoding="utf-8"),
                                       "o XSD do retornoEvento (evento %s)" % evento.get("id"))
    return problems


def return_files(args, cnpj, events, version, label):
    """The return files for these events, 50 per lot, each held to the XSDs before any is sent."""
    files = []
    for n, part in enumerate(chunks(events, EVENTS_PER_LOT), 1):
        name = "retorno-%s-%d.xml" % (label, n)
        data = return_lot(cnpj, part, version, n)
        with open(os.path.join(args.out, name), "wb") as fh:
            fh.write(data)
        problems = return_problems(args.catalog, data, version)
        if problems:
            h.fail("%s: o retorno montado não passa no XSD e nada foi importado: %s" % (name, "; ".join(problems)))
        files.append((name, data))
    return files


def csv_rows(events):
    rows = []
    for e in events:
        base = [e["eventId"], e["status"], e.get("receipt") or "", e.get("processedAt") or "", e.get("code") or "",
                e.get("message") or ""]
        for o in e.get("occurrences") or [None]:
            rows.append(base + ([o.get("kind", "error"), o["code"], o.get("message") or ""] if o else ["", "", ""]))
    return rows


def json_item(e):
    item = {"eventId": e["eventId"], "status": e["status"]}
    for k in ("receipt", "processedAt", "code", "message", "excludedReceipt"):
        if e.get(k):
            item[k] = e[k]
    if e.get("occurrences"):
        item["occurrences"] = [{k: o[k] for k in ("kind", "code", "message", "location") if o.get(k)}
                               for o in e["occurrences"]]
    return item


def merge(answers):
    out = {"source": None, "received": 0, "counts": {k: 0 for k in COUNT_KEYS}, "items": [], "files": [],
           "exclusions": {"marked": 0, "alreadyMarked": 0, "notMarked": 0}, "itemsTruncated": False}
    for a in answers:
        out["source"] = a.get("source")
        out["received"] += a.get("received") or 0
        for k in COUNT_KEYS:
            out["counts"][k] += (a.get("counts") or {}).get(k) or 0
        for k in out["exclusions"]:
            out["exclusions"][k] += (a.get("exclusions") or {}).get(k) or 0
        out["items"] += a.get("items") or []
        out["files"] += a.get("files") or []
        out["itemsTruncated"] = out["itemsTruncated"] or bool(a.get("itemsTruncated"))
    return out


def import_results(rep, args, form, events, cnpj, label, lot="v1_1_0"):
    """Imports the events' results in the form asked, as many requests as the limits need."""
    route, answers = RESULT_ROUTES[form], []
    if form == "json":
        for part in chunks(events, JSON_PER_IMPORT):
            _, answer = rep.call("POST", route, {"results": [json_item(e) for e in part]}, ok=(200,))
            answers.append(answer)
    elif form == "csv":
        for n, part in enumerate(chunks(csv_rows(events), CSV_ROWS_PER_IMPORT), 1):
            text = io.StringIO()
            writer = csv.writer(text, delimiter=";", lineterminator="\n")
            writer.writerow(CSV_COLUMNS)
            writer.writerows(part)
            name = "resultados-%s-%d.csv" % (label, n)
            with open(os.path.join(args.out, name), "w", encoding="utf-8") as fh:
                fh.write(text.getvalue())
            body, ctype = multipart([("file", name, "text/csv", text.getvalue().encode("utf-8"))])
            answers.append(json.loads(rep.raw("POST", route, body, {"Content-Type": ctype}, ok=(200,))[2]))
    else:
        files = return_files(args, cnpj, events, lot, label)
        for part in chunks(files, FILES_PER_IMPORT):
            body, ctype = multipart([("files", name, "application/xml", data) for name, data in part])
            answers.append(json.loads(rep.raw("POST", route, body, {"Content-Type": ctype}, ok=(200,))[2]))
    return merge(answers)


def answer_problems(answer, events, form, want, cnpj, doc):
    """The import's answer against what this run expects of it."""
    problems = []
    if answer["source"] != RESULT_FORMS[form]:
        problems.append("source %s, esperado %s" % (answer["source"], RESULT_FORMS[form]))
    if answer["received"] != len(events):
        problems.append("received %s, esperado %d" % (answer["received"], len(events)))
    for k in COUNT_KEYS:
        if answer["counts"][k] != want[k]:
            problems.append("counts.%s %s, esperado %s" % (k, answer["counts"][k], want[k]))
    items = {}
    for item in answer["items"]:
        items.setdefault(item.get("eventId"), []).append(item)
    for e in events:
        if e["expect"] in ("accepted", "refused", "duplicate"):
            continue
        outcomes = [i.get("outcome") for i in items.get(e["eventId"], [])]
        if OUTCOME_OF[e["expect"]] not in outcomes:
            problems.append("%s: o item devia ser %s, a resposta diz %s" % (e["eventId"], OUTCOME_OF[e["expect"]],
                                                                            outcomes or "nada"))
    if form == "return-xml":
        lots = chunks(events, EVENTS_PER_LOT)
        if [f.get("events") for f in answer["files"]] != [len(p) for p in lots]:
            problems.append("files diz %s evento(s) por arquivo, e foram %s"
                            % ([f.get("events") for f in answer["files"]], [len(p) for p in lots]))
        for f in answer["files"]:
            if digits(f.get("declarant")) != cnpj:
                problems.append("%s: declarante %s, esperado %s" % (f.get("name"), f.get("declarant"), cnpj))
    if "exclusions" in doc:
        for k, v in doc["exclusions"].items():
            if answer["exclusions"].get(k) != v:
                problems.append("exclusions.%s %s, esperado %s" % (k, answer["exclusions"].get(k), v))
    return problems


def stored_problems(rep, events, form):
    """Each filing that took a result now carries it, from this import or an earlier identical one."""
    problems = []
    for e in events:
        if not e.get("reportId") or e["expect"] not in ("accepted", "refused", "duplicate"):
            continue
        _, got = rep.get("/v1/reports/" + e["reportId"])
        stored = got.get("regulatorResult") or {}
        if not same_result(stored, e, form):
            problems.append("%s (%s): o relatório guarda %s, esperado %s %s" % (
                e["eventId"], e["reportId"], json.dumps({k: stored.get(k) for k in ("status", "receipt", "code")}),
                e["status"], e.get("receipt") or sent_code(e, form)))
        elif e["expect"] != "duplicate" and stored.get("source") != RESULT_FORMS[form]:
            problems.append("%s: source %s, esperado %s" % (e["eventId"], stored.get("source"), RESULT_FORMS[form]))
    return problems


def import_and_check(rep, args, lg, doc, events, form, label, lot):
    """Imports `events` (each with eventId, reportId, stored) and answers the problems."""
    cnpj = digits(lg.sc["organization"]["legalDocument"])
    want = expected_counts(events, form)
    answer = import_results(rep, args, form, events, cnpj, label, lot)
    problems = answer_problems(answer, events, form, want, cnpj, doc)
    problems += stored_problems(rep, events, form)
    return problems, answer


def results_entry(rep, lg, args, doc, run):
    """Imports the Receita's result of events generated before, and checks the answer and the filings."""
    label, form = doc["label"], doc["form"]
    events = []
    try:
        for e in doc["events"]:
            e = dict(e)
            if "of" in e:
                e["reportId"], report, e["eventId"] = resolve_target(rep, run, e, form)
                e["stored"] = report.get("regulatorResult")
            events.append(e)
    except Unresolved as err:
        return say([str(err)], "resultado", label, "nada importado")
    problems, answer = import_and_check(rep, args, lg, doc, events, form, label, doc.get("lot", "v1_1_0"))
    problems += marks_problems(rep, run, doc.get("marks") or [])
    counts = ", ".join("%s %d" % (k, v) for k, v in answer["counts"].items() if v)
    return say(problems, "resultado", label, "%s%s: %s" % (
        form, " " + doc.get("lot", "v1_1_0") if form == "return-xml" else "", counts or "nada"))


def marks_problems(rep, run, marks):
    """Each filing a `marks` item names (`of`, and `child`) is marked excluded by the
    report of the entry `by`: an accepted exclusion marks what it names, also one
    typed by hand, found by the receipt it carries."""
    problems = []
    for m in marks:
        try:
            target_id, target, _ = resolve_target(rep, run, m)
        except Unresolved as err:
            problems.append(str(err))
            continue
        by = ((run.get("labels") or {}).get(m["by"]) or {}).get("report")
        if not target.get("excludedAt") or target.get("excludedByReportId") != by:
            problems.append("%s%s (%s): devia ficar marcado excluído por %s (%s); excludedAt %s, excludedByReportId %s"
                            % (m["of"], " " + m["child"] if m.get("child") else "", target_id, m["by"], by,
                               target.get("excludedAt"), target.get("excludedByReportId")))
    return problems


def untouched_problems(rep, run, refs):
    """Each filing an `untouched` item names is NOT marked excluded: the Reporter marks
    only the filing an exclusion names, never the events after it."""
    problems = []
    for ref in refs:
        try:
            target_id, target, _ = resolve_target(rep, run, ref)
        except Unresolved as err:
            problems.append(str(err))
            continue
        if target.get("excludedAt") or target.get("excludedByReportId"):
            problems.append("%s (%s) ficou marcado excluído (excludedAt %s, excludedByReportId %s), e a exclusão não o nomeia"
                            % (ref["of"], target_id, target.get("excludedAt"), target.get("excludedByReportId")))
    return problems


# ---------------------------------------------------------------------------
# A exclusão pelo relatório excluído
# ---------------------------------------------------------------------------

def standing_exclusion(rep, document_id, target_id, target):
    """The exclusion of `target` an earlier run approved and the regulator did not refuse, or None."""
    if target.get("excludedAt") and target.get("excludedByReportId"):
        _, got = rep.get("/v1/reports/" + target["excludedByReportId"])
        return got
    for r in rep.items("/v1/reports?regulatory=true&document_id=%s" % urllib.parse.quote(document_id)):
        if ((r.get("excludes") or {}).get("reportId") == target_id and r.get("status") == "Final"
                and (r.get("regulatorResult") or {}).get("status") != "refused"):
            return r
    return None


def exclusion_entry(rep, lg, args, doc, institution, run):
    """An exclusion generated from the filing it excludes (`of`, and `child` of a split one).

    Generated by POST /v1/regulatory/reports/{id}/exclusion-filing with the run's
    subscription of the exclusion document, judged like any event (`elements`),
    approved with `approve`, and, with `result` ({form, receipt, lot?}), its
    acceptance imported: the excluded filing must then be marked excluded by it.
    A later run judges the exclusion an earlier one approved in place.
    """
    document_id, label = doc["documentId"], doc["label"]
    name = h.EVENT_DOCUMENTS[document_id]["event"]
    # `subscribe: false`: the institution holds no subscription of the exclusion
    # document, and the request names none — the route must find no candidate.
    subscription, how = None, "-"
    if doc.get("subscribe", True):
        subscription, how = h.event_subscription(rep, lg, args, document_id, doc, institution, run)
    try:
        target_id, target, _ = resolve_target(rep, run, doc)
    except Unresolved as err:
        return say([str(err)], name, label, "nada gerado")
    path = "/v1/regulatory/reports/%s/exclusion-filing" % target_id
    body = {"subscriptionId": subscription} if subscription else {}
    if doc.get("parameters"):
        body["parameters"] = doc["parameters"]
    if doc.get("refused"):
        return h.expect_generation_refusal(rep, subscription, doc, name, path, body)

    receipt = (target.get("regulatorResult") or {}).get("receipt")
    standing = standing_exclusion(rep, document_id, target_id, target)
    if standing:
        report, got = standing["id"], standing
    else:
        _, created = rep.call("POST", path, body, ok=(200, 201, 202))
        report = created["report"]["id"]
        got = wait_report(rep, report)
    status = got.get("status")
    problems = []
    if status not in ("Draft", "Final"):
        problems.append("a exclusão terminou em %s" % status)
    excludes = got.get("excludes") or {}
    if excludes.get("reportId") != target_id or excludes.get("receipt") != receipt:
        problems.append("excludes %s, esperado o relatório %s e o recibo %s" % (excludes, target_id, receipt))
    if not problems:
        _, _, artifact = rep.raw("GET", "/v1/reports/%s/download" % report)
        with open(os.path.join(args.out, "%s-%s-%s.xml" % (lg.sc["organization"]["legalDocument"], name, label)),
                  "wb") as fh:
            fh.write(artifact)
        judged, number = h.judge_event(document_id, artifact, doc, args.catalog, None if standing else run["ids"])
        problems += judged
        if number is not None and not standing:
            run["ids"].append(number)
        if not problems and status == "Draft" and doc.get("approve"):
            status = h.approve(rep, report)
            if status != "Final":
                problems.append("aprovada, a exclusão ficou em %s" % status)
    run.setdefault("labels", {})[label] = {"document": document_id, "report": report}

    if not problems and doc.get("result"):
        result = doc["result"]
        _, got = rep.get("/v1/reports/" + report)
        try:
            event = {"eventId": event_id_of(got, spelling(rep, run, document_id, result.get("form", "json"))),
                     "reportId": report, "status": "accepted",
                     "receipt": result["receipt"], "excludedReceipt": receipt, "stored": got.get("regulatorResult")}
        except Unresolved as err:
            event, problems = None, [str(err)]
        if event:
            imported, _ = import_and_check(rep, args, lg, {}, [event], result.get("form", "json"),
                                           label, result.get("lot", "v1_1_0"))
            problems += ["aceitação: " + p for p in imported]
            _, marked = rep.get("/v1/reports/" + target_id)
            if not marked.get("excludedAt") or marked.get("excludedByReportId") != report:
                problems.append("o relatório excluído %s não ficou marcado por %s (excludedAt %s, excludedByReportId %s)"
                                % (target_id, report, marked.get("excludedAt"), marked.get("excludedByReportId")))
            problems += untouched_problems(rep, run, doc.get("untouched") or [])
    return say(problems, name, label, "binding %-10s %-6s report %s exclui %s%s" % (
        how, status, report, target_id, " (a aprovada antes)" if standing else ""))


# ---------------------------------------------------------------------------
# A prévia dos parâmetros derivados
# ---------------------------------------------------------------------------

DERIVED_FIELDS = ("derived", "used", "basis", "counted", "overridden", "fromReportId")


def resolve_derived(want, run):
    """The gabarito's derived parameters with `fromReportOf` (the label of an entry
    of this run) turned into the `fromReportId` it names: the id is the run's."""
    out = []
    for d in want:
        d = dict(d)
        if "fromReportOf" in d:
            entry = (run.get("labels") or {}).get(d.pop("fromReportOf")) or {}
            d["fromReportId"] = entry.get("report") or "(entrada não gerada nesta execução)"
        out.append(d)
    return out


def derived_problems(got, want):
    """The derived parameters answered against the gabarito's: the same names, each field given."""
    got = {d.get("name"): d for d in got or []}
    want = {d["name"]: d for d in want}
    problems = ["falta o parâmetro derivado %s" % n for n in sorted(set(want) - set(got))]
    problems += ["parâmetro derivado a mais %s = %s" % (n, got[n].get("used")) for n in sorted(set(got) - set(want))]
    for n in sorted(set(want) & set(got)):
        for k in DERIVED_FIELDS:
            if k in want[n] and got[n].get(k) != want[n][k]:
                problems.append("%s: %s %r, esperado %r" % (n, k, got[n].get(k), want[n][k]))
        if "noteContains" in want[n] and want[n]["noteContains"] not in (got[n].get("note") or ""):
            problems.append("%s: note %r não diz %r" % (n, got[n].get("note"), want[n]["noteContains"]))
        if want[n].get("note", "") is None and got[n].get("note"):
            problems.append("%s: note %r, esperado nenhuma" % (n, got[n]["note"]))
    return problems


def preview_entry(rep, lg, args, doc, institution, run):
    """The preview of the parameters a generation would derive from the filings, judged, creating nothing."""
    document_id, label = doc["documentId"], doc["label"]
    name = h.EVENT_DOCUMENTS[document_id]["event"]
    subscription, how = h.event_subscription(rep, lg, args, document_id, doc, institution, run)
    path = "/v1/regulatory/subscriptions/%s/derived-parameters" % subscription
    body = {"parameters": doc.get("parameters") or {}}
    if doc.get("refused"):
        return h.expect_generation_refusal(rep, subscription, doc, name, path, body)
    # The preview resolves the request as the generation does: a `closed` period
    # still open is refused the same way, and previewed once it closes.
    pending = h.open_period_refusal(document_id, doc)
    if pending:
        return h.expect_generation_refusal(rep, subscription, pending, name, path, body)
    _, answer = rep.call("POST", path, body, ok=(200,))
    answer = answer or {}
    problems = derived_problems(answer.get("derivedParameters"), resolve_derived(doc.get("derivedParameters") or [], run))
    if "warnings" in doc:
        problems += warning_problems(answer.get("warnings"), doc["warnings"])
    shown = ", ".join("%s=%s (%s, %s)" % (d.get("name"), d.get("used"), d.get("basis") or "-", d.get("counted"))
                      for d in answer.get("derivedParameters") or [])
    return say(problems, name, label, "prévia: %s" % (shown or "nada derivado"))
