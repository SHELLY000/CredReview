# SPDX-License-Identifier: MIT
"""Controlled English, scope intersections and append-only upgrade checks."""
import unittest, json, itertools
from pathlib import Path
from credreview.rules_en import compose, reading, source, conflict, valid, SUBJECTS, SCOPE, EFFECTS, WORDS
from credreview.core import RuleError,verify_bundle
from credreview.oversight import check_addition,check_snapshot,preflight
from credreview.conditions import finding_key
from check_amount_matrix import rows
import test_governance as g

BASE="Receipts (domestic) must count."
ROOT=Path(__file__).resolve().parents[1]/"reproduction"

class Rules(unittest.TestCase):
    def test_enumerations(self):
        for subject,scope,effect,op in itertools.product(SUBJECTS,SCOPE,EFFECTS,["",*WORDS]):
            amount="20.50" if op else ""
            spec=dict(subject=subject,scope=scope,action=effect,operator=op,amount=amount)
            r=reading(compose(spec))
            self.assertEqual((subject,scope,op,amount),(r["subject"],r["scope"],r["operator"],r["amount"]))
            self.assertEqual(r["action"],"count" if effect in ("include","exclude") else effect)
            self.assertEqual(r["direction"],"deny" if effect=="exclude" else "must")

    def test_schema(self):
        base=dict(subject="loans",action="include")
        for delta in [dict(scope="local"),dict(action="approve"),dict(subject=[]),dict(amount="9"),
                      dict(operator=">"),dict(operator="=",amount=1.2),dict(operator="<",amount="0"),
                      dict(operator="=",amount="0.001"),dict(operator="=",amount="-1"),dict(extra=True)]:
            with self.assertRaises(RuleError): compose({**base,**delta})
        with self.assertRaises(RuleError):source(dict(rule=base,clause=BASE))
        self.assertEqual(source(dict(rule=base)),"Loans must count.")

    def test_foreign_script_rejected(self):
        for text in [chr(0x56de)*10,"Verify "+chr(0x6b3e),"Verify receipts"+chr(0x3002)]:
            self.assertFalse(valid(text))

    def test_compound(self):
        for text in ["Contracts must count and loans must count.","Retain the original. File a copy.",
                     "Check receipts, but ignore loans.","Verify payment then archive the invoice.",
                     "File the contract and receipts must not count."]:
            self.assertFalse(valid(text))

    def test_scope_intersection(self):
        for q,expected in [('all',True),('domestic',True),('foreign',False),('matured',True)]:
            deny=compose(dict(subject='receipts',scope=q,action='exclude'))
            self.assertEqual(conflict(BASE,deny),expected)
            self.assertEqual(conflict(deny,BASE),expected)

    def test_cent_precision(self):
        x="Contracts above CNY 10 must count."
        self.assertFalse(conflict(x,"Contracts below CNY 10.01 must not count."))
        self.assertTrue(conflict(x,"Contracts at most CNY 10.01 must not count."))
        self.assertFalse(valid("Contracts < CNY 0 must count."))
        self.assertFalse(valid("Contracts above CNY 1.002 must count."))

    def test_permissions(self):
        self.assertTrue(conflict("Loans may count.","Loans must not count."))
        self.assertFalse(conflict("Loans may count.","Loans need not count."))
        self.assertTrue(conflict("Loans shall count.","Loans need not count."))

    def test_different_actions(self):
        for clause in ("Every analyst shall archive the supporting invoices.",
                       "Contracts signed by the supplier must be verified.",
                       "Invoices submitted by the applicant, shall be retained."):
            self.assertEqual(reading(clause)["kind"],"procedure")
        self.assertFalse(valid("Each applicant must retain a copy and loans must not count."))
        self.assertFalse(conflict(BASE,"Receipts must be retained."))
        self.assertFalse(conflict(BASE,"Verify all receipts."))
        self.assertTrue(conflict("Documents must be filed.","Documents must not be filed."))

    def test_replacement(self):
        prior=[dict(id=23,clause=BASE)]
        with self.assertRaisesRegex(RuleError,"Rule conflict #23"):
            check_addition("Domestic receipts must not count.",prior)
        check_addition("Domestic receipts must not count.",prior,removed=23)

    def test_amount_grid(self):
        result=list(rows())
        self.assertEqual(len(result),625)
        self.assertEqual(sum(r[3]=='conflict' for r in result),395)
        self.assertTrue(all(r[6]=='pass' for r in result))

    def test_historical_snapshot(self):
        for file in [ROOT/'M196.json',*(ROOT/'protocol9'/f'{x}.json' for x in ('A3','A7','A8','A9'))]:
            bundle=json.loads(file.read_text(encoding='utf8'))
            self.assertEqual(verify_bundle(bundle)['seq'],46)
            scope=preflight(bundle)['scopes'][0]
            self.assertEqual(scope['conflicts'],[[23,36]])
            self.assertTrue(scope['revision_required'])
            with self.assertRaises(RuleError):check_snapshot(bundle['events'][39]['payload']['standards'])

    def test_facts(self):
        for symbol,phrase in [('>=','at least'),('<=','at most'),('>','above'),('<','below'),('=','equal to')]:
            self.assertEqual(finding_key("Invoice amount "+symbol+" CNY 50,000"),finding_key("Invoice amount "+phrase+" CNY 50,000"))
        self.assertNotEqual(finding_key("Net margin -5%"),finding_key("Net margin 5%"))

    def test_api_rule_and_reading(self):
        g.Revisions.setUpClass()
        case=g.Revisions('test_notice_policy_limit')
        case.setUp()
        self.addCleanup(case.doCleanups)
        data,reg=case.pending_rule()
        data.pop("clause")
        data["rule"]=dict(subject="receipts",scope="domestic",action="include")
        record=case.db.publish_rule("analyst","A",data)
        self.assertEqual(record["payload"]["clause"],BASE)
        self.assertEqual(record["payload"]["reading"],reading(BASE))
        case.approve_both(record["seq"])
        case.db.register_revision("analyst","A",dict(reg,**g.proof(case.db)))
        verify_bundle(case.db.export("audit1"))
