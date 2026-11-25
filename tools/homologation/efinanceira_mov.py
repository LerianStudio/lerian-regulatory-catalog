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
- account closes (`close`), after the transactions.

Holds, annotations (NOTED), blocks and plain transfers are posted by
`homologate.Ledger.post_one`, dated as before (a hold at the call). Everything created is recorded in
the scenario's state, so a second `setup` creates nothing. The day of each entry
Midaz writes at the call (hold, commit, cancel, revert, fee, collect, close) is recorded
as `runDate`: an expected file names it `{runDay}` / `{runMonth}`.
"""

import datetime
import re
from decimal import Decimal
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


def adopt_state(lg, state, create):
    """Keep only the CRM state written against this organization and ledger.

    Holders belong to the organization; holder accounts, packages and closes to the
    ledger. A state of another one (a Midaz recreated, a scenario moved) is dropped
    by setup, which builds again, and refused by every other command.
    """
    stale = []
    if state.get("organization", lg.org) != lg.org:
        stale += ["holders", "holderAccounts", "packages", "closed", "runDate"]
    for key in ("holderAccounts", "packages", "closed"):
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
        for hd in self.sc.get("holders") or []:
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
        print("titulares    %d" % len(self.sc.get("holders") or []))

    def check_holders(self):
        """Each holder read back through the API answers the scenario's document and name."""
        for hd in self.sc.get("holders") or []:
            entry = (self.state.get("holders") or {}).get(hd["key"]) or {}
            if not entry.get("id"):
                h.fail("titular %s sem registro; rode setup antes" % hd["key"])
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
            holder = holders[a["holder"]]["id"]
            account = self.lg.account(a["alias"])
            if account is None:
                body = {"name": a["name"], "assetCode": "BRL", "type": a["type"], "alias": a["alias"],
                        "regulatoryFields": {"accountType": a["accountType"]},
                        "relatedParties": a.get("relatedParties") or []}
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
            want = sorted((digits(p["document"]), p["role"]) for p in a.get("relatedParties") or [])
            if got != want:
                h.fail("o instrumento da conta %s tem os vinculados %s, e o cenário declara %s" % (a["alias"], got, want))
            if ((inst.get("regulatoryFields") or {}).get("accountType")) != a["accountType"]:
                h.fail("o instrumento da conta %s tem accountType %s, e o cenário declara %s"
                       % (a["alias"], (inst.get("regulatoryFields") or {}).get("accountType"), a["accountType"]))
            entry["instrument"] = inst.get("id")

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
    lg.ensure_balances()
    lg.ensure_overdraft()
    lg.ensure_operation_routes()
    crm.ensure_packages()
    crm.post_transactions()
    crm.close_accounts()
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
    return {"{runDay}": day, "{runMonth}": day[:7]} if day else {}
