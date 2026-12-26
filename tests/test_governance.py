# SPDX-License-Identifier: MIT
"""Regression tests for registered corrections, policy scope and EVM evidence."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from oversight_fixture import assessment, proof, clear, supervisors, draft
from unittest.mock import Mock

from credreview.audit import replay_batch, verify_case_packet
from credreview.core import (Store, RuleError, validate_transitions, verify_bundle, sha)
from credreview.evidence import read_json
from credreview.gate import Gate, verify_witnesses
from credreview.research import configure, DEMO_PASSWORD, training_batch

EVIDENCE = {"reason": "Confirmed seasonal receipts.", "reference": "CONTRACT-7"}
CHANGE = {**EVIDENCE, "kind": "decision", "topic": "Unanticipated receipts", "candidate": "LC-012"}
POLICY = {**EVIDENCE, "operation": "add", "kind": "policy", "topic": CHANGE["topic"], "policy": "RANK-v2",
          "clause": "Review seasonal receipts for each comparable application."}


class Revisions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        cls.base = Path(cls.folder.name)
        db = Store(cls.base / "seed.db")
        configure(db, DEMO_PASSWORD)
        db.add_user("admin", "audit3", "auditor", DEMO_PASSWORD)
        db.add_user("admin", "audit4", "auditor", DEMO_PASSWORD)
        supervisors(db)
        cls.seed = (cls.base / "seed.db").read_bytes()

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def setUp(self):
        path = self.base / (self._testMethodName + ".db")
        path.write_bytes(self.seed)
        self.db = Store(path)
        self.open("A")

    def open(self, name, **updates):
        return self.db.open_batch("analyst", {**training_batch(name, "Seasonal"), **updates})

    def initial(self, name="A"):
        for i, candidate in enumerate(("LC-012", "LC-012", "LC-018"), 1):
            self.db.ballot(f"reviewer{i}", name, {**EVIDENCE, "candidate": candidate})
        self.db.tally_batch("analyst", name)
        auth = self.db.authorise("audit1", name, {**EVIDENCE, "action": "correct", "candidate": "LC-018"})
        return self.db.release("analyst", name, {"authorisation": auth["seq"], "reference": "R0",
            "standards_checked": {c["id"]: dict(reference="REF-"+c["id"], finding="Verified invoice against the dated receipt",locator="Schedule "+c["id"]) for c in self.db.batch("analyst", name)["candidates"]}})

    def propose(self, data=CHANGE, name="A", actor="analyst"):
        base = self.db.batch(actor, name)["revision_head"]
        return self.db.propose_revision(actor, name, {"base": base, **data})

    def review(self, proposal, actor="audit2", approve=True):
        return self.db.review_revision(actor, proposal["batch"], {
            **EVIDENCE, "proposal": proposal["seq"], "approve": approve})

    def register(self, approval):
        clear(self.db, approval["batch"])
        return self.db.register_revision("analyst", approval["batch"], {**proof(self.db, approval["batch"]),
            "authorisation": approval["seq"], "reference": "R1"})

    def pending_rule(self):
        self.initial()
        a = self.review(self.propose())
        data = draft(self.db.batch("analyst", "A"))
        return data, dict(authorisation=a["seq"], reference="REG-2")

    def opinion(self, actor, notice, value="approve"):
        return self.db.rule_opinion(actor, dict(compatibility=assessment(self.db,notice) if value=="approve" else {}, notice=notice, opinion=value,
            comment="Apply the same standard to all applications."))

    def opinion_token(self):
        state = self.db.batch("analyst","A")["oversight"]
        return {k:state[k] for k in ("seen_opinion","responding_to")}

    def approve_both(self, notice):
        for user in ("oversight1", "oversight2"):
            self.opinion(user, notice)

    def check_stale(self, data, reg, register):
        n = self.db.publish_rule("analyst", "A", data)["seq"]
        self.approve_both(n)
        stale = proof(self.db)
        self.opinion("reviewer1", n, "object")
        revised = self.db.publish_rule("analyst", "A", dict(data, previous=n, **self.opinion_token(),
            response="Added separate confirmation before the deadline.",
            clause="Buyer-confirmed receivables must count."))["seq"]
        self.approve_both(revised)
        fresh = proof(self.db)
        before = self.db.checkpoint("audit1")
        for bad in [{}, stale, *[dict(fresh, **{k:stale[k]}) for k in fresh],
                    *[{a:v for a,v in fresh.items() if a!=k} for k in fresh]]:
            with self.assertRaises(RuleError) as e:
                register("analyst", "A", dict(reg, **bad))
            self.assertEqual(e.exception.status, 409)
            self.assertEqual(self.db.checkpoint("audit1"), before)
        event = register("analyst", "A", dict(reg, **fresh))
        self.assertEqual(event["payload"]["rule_id"], revised)
        verify_bundle(self.db.export("audit1"))

    def test_notice_stale_first_registration(self):
        for i,c in enumerate(("LC-012","LC-012","LC-018"),1):
            self.db.ballot(f"reviewer{i}", "A", dict(EVIDENCE, candidate=c))
        self.db.tally_batch("analyst", "A")
        a = self.db.authorise("audit1", "A", dict(EVIDENCE,action="uphold",candidate="LC-012"))
        self.check_stale(draft(self.db.batch("analyst","A")),
                         dict(authorisation=a["seq"], reference="FIRST"), self.db.release)

    def test_notice_stale_correction(self):
        data, reg = self.pending_rule()
        self.check_stale(data, reg, self.db.register_revision)

    def refile(self, change, disposition):
        data, reg = self.pending_rule()
        n = self.db.publish_rule("analyst","A",data)["seq"]
        self.approve_both(n)
        self.opinion("reviewer1",n,"object")
        seq = self.db.batch("analyst","A")["pending_revision"]["seq"]
        self.db.withdraw_revision("analyst","A",dict(EVIDENCE,proposal=seq))
        a = self.review(self.propose())
        s = self.db.batch("analyst","A")
        self.assertEqual(s["oversight"]["previous"], n)
        updated = dict(draft(s), clause=change(data["clause"]))
        with self.assertRaises(RuleError):
            self.db.publish_rule("analyst","A",updated)
        updated["previous"] = n
        with self.assertRaises(RuleError):
            self.db.publish_rule("analyst","A",updated)
        second = self.db.publish_rule("analyst","A",dict(updated,
            response="Rechecked the disputed receipts against independent bank records."))["seq"]
        def approve(user, answer):
            return self.db.rule_opinion(user, dict(notice=second,opinion="approve",disposition=answer,
                comment="Verified the documented scope and the earlier objection."))
        with self.assertRaises(RuleError):
            approve("oversight1", None)
        if normalised := self.db.rule_board("admin")[0]["same_text"]:
            with self.assertRaises(RuleError):
                approve("oversight1", "unrelated")
        self.assertEqual(normalised, change(data["clause"]).split()==data["clause"].split())
        approve("oversight1", disposition)
        self.assertFalse(proof(self.db))
        if not normalised:
            with self.assertRaises(RuleError):
                approve("oversight2","addressed" if disposition=="unrelated" else "unrelated")
        approve("oversight2", disposition)
        self.db.register_revision("analyst","A",dict(reg,authorisation=a["seq"], **proof(self.db)))
        self.assertEqual(self.db.rule_board("admin")[0]["previous"], n)
        verify_bundle(self.db.export("audit1"))

    def test_notice_refile_exact(self):
        self.refile(lambda x:x, "addressed")

    def test_notice_refile_whitespace(self):
        self.refile(lambda x:x.replace(" ", "   "), "addressed")

    def test_notice_refile_amended(self):
        with self.assertRaisesRegex(RuleError, "One instruction"):
            self.refile(lambda x:x+" Confirm all dates.", "addressed")

    def test_notice_refile_dates(self):
        self.refile(lambda x:x.rstrip(".")+" using confirmed dates.", "addressed")

    def test_notice_refile_unrelated(self):
        self.refile(lambda x:"Check guarantee coverage on every application.", "unrelated")

    def test_notice_policy_limit(self):
        self.initial()
        for bad in ["s"*501, "s"*2000, "s"*2001, "Count LC-012 only."]:
            with self.assertRaises(RuleError):
                self.propose(dict(POLICY,clause=bad))
        a = self.review(self.propose(dict(POLICY,clause="Verify "+"s"*493)))
        self.register(a)
        verify_bundle(self.db.export("audit1"))

    def test_notice_private_support_and_threshold(self):
        data, reg = self.pending_rule()
        for text in ["Checked","N/A","Same evidence repeated"]:
            with self.assertRaises(RuleError):
                self.db.publish_rule("analyst","A",dict(data,checks=dict.fromkeys(data["checks"],text)))
        data["clause"]="Loans exactly CNY 90000 must count."
        with self.assertRaises(RuleError):
            self.db.publish_rule("analyst","A",data)
        self.db.publish_rule("analyst","A",dict(data,boundary="Amounts on either side would be excluded."))
        self.assertIn("either side",self.db.rule_board("admin")[0]["boundary"])

    def test_notice_wait_and_objection(self):
        from unittest.mock import patch
        data, reg = self.pending_rule()
        with patch.dict("os.environ",CREDREVIEW_NOTICE_MINUTES="60"):
            n = self.db.publish_rule("analyst","A",data)["seq"]
        self.approve_both(n)
        self.assertEqual(self.db.rule_board("admin")[0]["status"], "waiting")
        self.assertFalse(proof(self.db))
        with self.assertRaisesRegex(RuleError,"period"):
            self.db.register_revision("analyst","A",reg)
        end = self.db.rule_board("admin")[0]["deadline"]
        with patch("credreview.oversight.now",return_value=end):
            self.assertTrue(proof(self.db))
        self.opinion("reviewer1",n,"object")
        with patch("credreview.oversight.now",return_value=end):
            self.assertFalse(proof(self.db))

    def test_notice_replace_retire_and_snapshot(self):
        first = self.pending_rule()
        clear(self.db)
        old = self.db.register_revision("analyst","A",dict(first[1],**proof(self.db)))["payload"]["rule_id"]
        self.open("B")
        self.initial("B")
        clause = "Verify every buyer confirmation against the source invoice."
        for other in (None, 999):
            with self.assertRaises(RuleError):
                self.propose(dict(POLICY,operation="replace",replaces=other), "B")
        a = self.review(self.propose(dict(POLICY,operation="replace",replaces=old,clause=clause),"B"))
        data = draft(self.db.batch("analyst","B"))
        n = self.db.publish_rule("analyst","B",data)["seq"]
        self.approve_both(n)
        self.db.register_revision("analyst","B",dict(authorisation=a["seq"],reference="B1",**proof(self.db,"B")))
        self.open("C",policy="RANK-v2")
        self.assertEqual([x["id"] for x in self.db.batch("analyst","C")["standards"]],[n])
        self.open("RET",policy="RANK-v2")
        self.initial("RET")
        a = self.review(self.propose(dict(POLICY,operation="retire",replaces=n,policy="RANK-v3",
            clause="Retire the seasonal evidence addendum."),"RET"),"audit3")
        data = draft(self.db.batch("analyst","RET"))
        k = self.db.publish_rule("analyst","RET",data)["seq"]
        self.approve_both(k)
        self.db.register_revision("analyst","RET",dict(authorisation=a["seq"],reference="B2",**proof(self.db,"RET")))
        self.open("D",policy="RANK-v3")
        after = self.db.batch("analyst","D")
        self.assertEqual(after["standards"],[])
        self.assertNotIn("policy_revision",after)
        self.assertEqual(after["policy_history"]["rule_id"], k)
        self.assertEqual(self.db.batch("analyst","B")["standards"][0]["id"],old)
        self.assertEqual(self.db.batch("analyst","C")["standards"][0]["id"],n)
        self.initial("C")
        self.initial("D")
        verify_bundle(self.db.export("audit1"))

    def test_notice_concurrent_rule_change(self):
        _,reg = self.pending_rule()
        clear(self.db)
        old = proof(self.db)
        self.open("B")
        self.initial("B")
        self.register(self.review(self.propose(name="B")))
        self.assertTrue(self.db.batch("analyst","A")["oversight"]["stale"])
        with self.assertRaisesRegex(RuleError,"Notice changed"):
            self.db.register_revision("analyst","A",dict(reg,**old))

    def prepare_comparison(self):
        self.initial()
        original = dict(POLICY, clause="Buyer-confirmed receivables must count.")
        old = self.register(self.review(self.propose(original)))["payload"]["rule_id"]
        self.open("B", policy="RANK-v2")
        self.initial("B")
        a = self.review(self.propose(name="B"))
        return old, a, draft(self.db.batch("analyst","B"))

    def test_opposite_addition_never_published(self):
        old, _, request = self.prepare_comparison()
        before = self.db.checkpoint("audit1")
        for word in ("must not", "shall not", "MUST NOT"):
            with self.assertRaisesRegex(RuleError, f"Rule conflict #{old}"):
                self.db.publish_rule("analyst", "B", dict(request,
                    clause=f"Buyer-confirmed receivables {word} count."))
        self.assertEqual(before, self.db.checkpoint("audit1"))
        self.open("C",policy="RANK-v2")
        self.assertEqual([old], [r["id"] for r in self.db.batch("analyst","C")["standards"]])

    def test_retained_rules_need_explanations_and_two_reviews(self):
        old, a, data = self.prepare_comparison()
        data["clause"] = "Retain the buyer confirmation record."
        for val in ({}, {"999": "An incorrect notice number was referenced."}):
            with self.assertRaisesRegex(RuleError, "Compatibility"):
                self.db.publish_rule("analyst","B",dict(data,compatibility=val))
        n = self.db.publish_rule("analyst","B",data)["seq"]
        for user in ("oversight1", "oversight2"):
            for val in ({}, data["compatibility"]):
                with self.assertRaisesRegex(RuleError, "Compatibility"):
                    self.db.rule_opinion(user, dict(notice=n, opinion="approve",
                        comment="Compatible procedures",compatibility=val))
            self.opinion(user,n)
        self.register(a)
        self.open("C", policy="RANK-v2")
        self.assertEqual([old,n], [r["id"] for r in self.db.batch("analyst","C")["standards"]])
        board = self.db.rule_board("admin")[0]
        self.assertTrue(all(str(old) in o["compatibility"] for o in board["opinions"]))
        self.initial("C")
        verify_bundle(self.db.export("audit1"))

    def test_reverse_direction_and_unrelated_context(self):
        from credreview.oversight import check_addition, check_snapshot
        prior = [{"id":3,"clause":"Receipts must not count towards cash flow."}]
        with self.assertRaisesRegex(RuleError, "Rule conflict"):
            check_addition("Receipts MUST count towards cash flow.",prior)
        check_addition("Receipts must count towards cash flow.",prior,removed=3)
        check_addition("Invoices must count towards cash flow.",prior)
        with self.assertRaisesRegex(RuleError,"Rule conflict"):
            check_snapshot(prior+[{"id":6,"clause":"Receipts must count towards cash flow."}])

    def test_comparison_required_for_number_words_and_bounds(self):
        data, _ = self.pending_rule()
        for term in ("five","twelve","100","ten","seven","5"):
            with self.assertRaisesRegex(RuleError, "threshold comparison"):
                self.db.publish_rule("analyst","A",dict(data,clause="Verify "+term+" transactions."))
        for hint in ("at least","more than","no less than","at most"):
            with self.assertRaisesRegex(RuleError, "threshold comparison"):
                self.db.publish_rule("analyst","A",dict(data,clause="Verify "+hint+" 3 contracts."))

    def test_date_can_be_explained_without_changing_eligibility(self):
        data, reg = self.pending_rule()
        data.update(clause="Verify the 2026 contract form.",
                    boundary="This year identifies a form version only.")
        n = self.db.publish_rule("analyst","A",data)["seq"]
        for user in ("oversight1","oversight2"):
            self.db.rule_opinion(user, dict(notice=n,opinion="approve",comment="Verified the form version.",
                sample="Records before and after the revision use the same evidence."))
        self.db.register_revision("analyst","A",dict(reg,**proof(self.db)))
        verify_bundle(self.db.export("audit1"))

    def test_limit_objection_persists_on_republication(self):
        data, reg = self.pending_rule()
        n = self.db.publish_rule("analyst","A",data)["seq"]
        issue = self.db.rule_opinion("oversight1", dict(notice=n, opinion="object",
            request_limit=True,comment="Compare both sides of the eligibility boundary."))
        data.update(previous=n, responding_to=issue["seq"], seen_opinion=issue["seq"],
                    response="Added a comparison of adjacent cases.")
        with self.assertRaisesRegex(RuleError,"threshold comparison"):
            self.db.publish_rule("analyst","A",data)
        data["boundary"]="Both sides require a dated invoice and contract."
        m = self.db.publish_rule("analyst","A",data)["seq"]
        with self.assertRaisesRegex(RuleError, "supervisor boundary"):
            self.opinion("oversight2",m)
        for who in ("oversight1","oversight2"):
            self.db.rule_opinion(who, dict(notice=m,opinion="approve",comment="Reviewed the full record.",
                sample="Compared nearby values and found no additional restriction."))
        self.db.register_revision("analyst","A",dict(reg,**proof(self.db)))
        verify_bundle(self.db.export("audit1"))

    def test_same_document_needs_locations_for_numbered_repeats(self):
        data, reg = self.pending_rule()
        for prefix in ("Matched invoice total ","Buyer confirmation verified ","Verified the invoice "):
            for i, key in enumerate(data["checks"]):
                data["checks"][key] = dict(reference="000", finding=prefix+str(i))
            with self.assertRaises(RuleError):
                self.db.publish_rule("analyst","A",data)
        for row in data["checks"].values():
            row.update(reference="Shared-Contract", locator="Page 3")
        with self.assertRaisesRegex(RuleError,"Repeated finding"):
            self.db.publish_rule("analyst","A",data)
        for i, row in enumerate(data["checks"].values(),1):
            row["locator"] = f"Page 3 line {i}"
        n = self.db.publish_rule("analyst","A",data)["seq"]
        self.approve_both(n)
        self.db.register_revision("analyst","A",dict(reg,**proof(self.db)))
        snapshot = str(self.db.rule_board("oversight1"))
        self.assertNotIn("Page 3",snapshot)
        self.assertNotIn("Shared-Contract",snapshot)
        verify_bundle(self.db.export("audit1"))


    def test_rule_amount_matrix(self):
        from credreview.oversight import check_addition
        for left, right, stop in [
            ("<= CNY 50000","<= CNY 50000",True), ("<= CNY 50000",">= CNY 50000",True),
            ("<= CNY 50000","> CNY 50000",False), ("<= CNY 50000","over CNY 50000",False),
            ("<= CNY 50000","at most CNY 50000",True), ("= CNY 15000","= CNY 150000",False),
            ("= CNY 15000","equal to CNY 15000",True), ("below CNY 50000","at least CNY 50,000",False),
            (">= CNY 10000000","> CNY 2000000",True), ("<= CNY 50000","above CNY 49990",True),
            ("<= CNY 50000","= CNY 50000.01",False), ("<= CNY 50000","= CNY 50000.00",True)]:
            a = "Contracts "+left+" must count."
            b = "Contracts "+right+" must not count."
            for one,two in ((a,b),(b,a)):
                with self.subTest(one=one,two=two):
                    if stop:
                        with self.assertRaisesRegex(RuleError,"Rule conflict #23"):
                            check_addition(one,[dict(id=23,clause=two)])
                    else:
                        check_addition(one,[dict(id=23,clause=two)])

    def test_currency_english_and_different_objects(self):
        from credreview.oversight import check_addition
        rules = [dict(id=9,clause="Contracts over CNY 15,000 must count.")]
        check_addition("Contracts at most CNY 15000 must not count.", rules)
        check_addition("Invoices above CNY 15000 must not count.", rules)
        with self.assertRaises(RuleError):
            check_addition("Contracts above CNY 15000 must not count.", rules)

    def test_legacy_comparator_stays_available_for_replay(self):
        from credreview.oversight import check_snapshot
        old = [dict(id=23,clause="Contracts at most CNY 50000 must count."),
               dict(id=36,clause="Contracts <= CNY 50000 must not count.")]
        check_snapshot(old,protocol=4)
        with self.assertRaises(RuleError):
            check_snapshot(old)
        old[1]["clause"] = "Contracts above CNY 50000 must not count."
        check_snapshot(old)
        check_snapshot(old,protocol=9)

    def test_pair_publication_and_replay(self):
        from credreview.oversight import preflight

        def publish(batch, text):
            data = draft(self.db.batch("analyst", batch))
            data.update(clause=text,limited=True,boundary="Compare contracts for 50000 and 50001.")
            n = self.db.publish_rule("analyst", batch, data)["seq"]
            for actor in ("oversight1","oversight2"):
                self.db.rule_opinion(actor, dict(notice=n, opinion="approve",
                    compatibility=assessment(self.db,n),comment="The same contracts are in scope.",
                    sample="The higher amount exceeds the threshold."))
        self.initial()
        text = "Contracts at most CNY 50000 must count."
        a = self.review(self.propose(dict(POLICY,clause=text)))
        publish("A",text)
        self.register(a)
        self.open("B",policy="RANK-v2")
        self.initial("B")
        a = self.review(self.propose(name="B"))
        before = self.db.checkpoint("audit1")
        with self.assertRaisesRegex(RuleError, "Rule conflict"):
            publish("B","Contracts <= CNY 50000 must not count.")
        self.assertEqual(before,self.db.checkpoint("audit1"))
        publish("B","Contracts above CNY 50000 must not count.")
        self.register(a)
        self.open("C",policy="RANK-v2")
        self.assertEqual(len(self.db.batch("analyst","C")["standards"]),2)
        self.initial("C")
        info = preflight(self.db.export("audit1"))
        self.assertEqual(info["scopes"][0]["conflicts"],[])
        self.assertEqual(info["scopes"][0]["active"],2)

    def test_ambiguous_amount_requires_revision(self):
        data, reg = self.pending_rule()
        data.update(clause="Contracts near CNY 50000 must count.",boundary="Examine both adjacent intervals.")
        start=self.db.checkpoint("audit1")
        with self.assertRaises(RuleError):
            self.db.publish_rule("analyst","A",data)
        self.assertEqual(start,self.db.checkpoint("audit1"))

    def test_hierarchical_locator(self):
        data, reg = self.pending_rule()
        rows = list(data["checks"].values())
        for loc,row in zip(("Article 1.1","Article 11","Article 12"),rows):
            row.update(reference="DOC-SHARED",locator=loc,finding="Matched the invoice to the contract")
        with self.assertRaisesRegex(RuleError,"Repeated finding"):
            bad = deepcopy(data)
            next(iter(bad["checks"].values()))["locator"]="Article 11"
            self.db.publish_rule("analyst","A",bad)
        n = self.db.publish_rule("analyst","A",data)["seq"]
        self.approve_both(n)
        self.db.register_revision("analyst","A",dict(reg,**proof(self.db)))
        self.assertNotIn("Article 1.1",str(self.db.rule_board("admin")))
        verify_bundle(self.db.export("audit1"))

    def test_serial_templates(self):
        data,_ = self.pending_rule()
        for template in ("Verified document {}","{} document checked","Verified document ({})"):
            for seq in ("123","456"):
                for num,row in zip(seq,data["checks"].values()):
                    row.clear()
                    row.update(reference="DOC-SHARED",finding=template.format(num))
                with self.assertRaisesRegex(RuleError,"substantive"):
                    self.db.publish_rule("analyst","A",data)

    def test_preserve_factual_digits(self):
        from credreview.conditions import finding_key
        for template in ("Amount CNY {}","Receipt date 2026-10-0{}","Verified amount CNY 1.{}"):
            self.assertNotEqual(finding_key(template.format(1)),finding_key(template.format(2)))

    def test_policy_change_cannot_use_case_correction(self):
        self.initial()
        first = self.register(self.review(self.propose(POLICY)))["payload"]["rule_id"]
        self.open("B",policy="RANK-v2")
        self.initial("B")
        self.review(self.propose(name="B"))
        data = draft(self.db.batch("analyst","B"))
        for op in ("replace","retire"):
            with self.assertRaisesRegex(RuleError,"Policy review required"):
                self.db.publish_rule("analyst","B",dict(data,operation=op,replaces=first))
        self.open("C",policy="RANK-v2")
        self.assertEqual([r["id"] for r in self.db.batch("analyst","C")["standards"]],[first])

    def test_policy_replacement_across_labels_preserves_frozen_history(self):
        self.initial()
        prior = self.register(self.review(self.propose(POLICY)))["payload"]["rule_id"]
        self.open("EARLY",policy="RANK-v2")
        self.open("B",policy="OTHER")
        self.initial("B")
        new_text = "Require confirmation of expiry dates on source documents."
        req = self.propose(dict(POLICY,policy="OTHER-v2",operation="replace",
                                replaces=prior,clause=new_text),"B")
        self.assertEqual(req["payload"]["old_clause"], POLICY["clause"])
        current = self.register(self.review(req))["payload"]["rule_id"]
        self.open("LATE",policy="RANK-v2")
        late = self.db.batch("analyst","LATE")
        self.assertNotIn("policy_revision",late)
        self.assertEqual(late["policy_history"]["rule_id"],prior)
        self.assertEqual([x["id"] for x in late["standards"]],[current])
        self.assertEqual(self.db.batch("analyst","EARLY")["policy_revision"]["clause"], POLICY["clause"])
        board = {x["id"]:x["in_force"] for x in self.db.rule_board("admin")}
        self.assertEqual(board, {prior:False,current:True})
        for b in ("EARLY","LATE"):
            self.initial(b)
        verify_bundle(self.db.export("audit1"))

    def test_policy_approval_binds_operation_and_target(self):
        self.initial()
        old = self.register(self.review(self.propose()))["payload"]["rule_id"]
        self.open("B")
        self.initial("B")
        other = self.register(self.review(self.propose(name="B")))["payload"]["rule_id"]
        self.open("C")
        self.initial("C")
        a = self.review(self.propose(dict(POLICY,operation="replace",replaces=old),"C"))
        data = draft(self.db.batch("analyst","C"))
        for op, target in (("retire",old),("add",None),("replace",other)):
            with self.assertRaisesRegex(RuleError,"operation differs"):
                self.db.publish_rule("analyst","C",dict(data,operation=op,replaces=target))
        self.register(a)
        verify_bundle(self.db.export("audit1"))

    def test_policy_approved_add_cannot_become_retirement(self):
        self.initial()
        old = self.register(self.review(self.propose()))["payload"]["rule_id"]
        self.open("B")
        self.initial("B")
        a = self.review(self.propose(POLICY,"B"))
        data = draft(self.db.batch("analyst","B"))
        with self.assertRaisesRegex(RuleError,"operation differs"):
            self.db.publish_rule("analyst","B",dict(data,operation="retire",replaces=old))
        self.register(a)
        self.open("C",policy="RANK-v2")
        self.assertEqual(len(self.db.batch("analyst","C")["standards"]),2)

    def test_policy_obsolete_target_must_return_to_review(self):
        self.initial()
        old = self.register(self.review(self.propose()))["payload"]["rule_id"]
        for name in ("B","C"):
            self.open(name,policy=name)
            self.initial(name)
        data = dict(POLICY,operation="replace",replaces=old)
        q = self.propose(data,"B")
        self.register(self.review(self.propose(dict(data,policy="Other"),"C")))
        with self.assertRaisesRegex(RuleError,"target changed"):
            self.review(q)

    def test_republish_race_binds_latest_comment_and_objection(self):
        data, reg = self.pending_rule()
        n = self.db.publish_rule("analyst","A",data)["seq"]
        self.opinion("oversight1",n)
        stale = dict(data,previous=n,response="Clarified the original deadline.",**self.opinion_token())
        self.opinion("reviewer1",n,"object")
        before = self.db.checkpoint("audit1")
        fresh = dict(stale,**self.opinion_token())
        for bad in [stale, dict(fresh,responding_to=None),dict(fresh,seen_opinion=0)]:
            with self.assertRaises(RuleError) as cm:
                self.db.publish_rule("analyst","A",bad)
            self.assertEqual(cm.exception.status,409)
            self.assertEqual(self.db.checkpoint("audit1"), before)
        next_id = self.db.publish_rule("analyst","A",dict(fresh,response="Verified with the buyer."))["seq"]
        self.approve_both(next_id)
        self.db.register_revision("analyst","A",dict(reg, **proof(self.db)))
        events=self.db.export("audit1")["events"]
        validate_transitions(events)
        events[next_id-1]["payload"]["seen_opinion"] = 0
        with self.assertRaises(RuleError):
            validate_transitions(events)

    def test_numeric_hints_and_independent_boundary_review(self):
        data, reg = self.pending_rule()
        for text in ["Loans exactly CNY 90000 must count.","Minimum score twelve.",
                     "Count amounts above 90000 only.","Loans above CNY 10000 must count."]:
            with self.assertRaises(RuleError):
                self.db.publish_rule("analyst","A",dict(data,clause=text))
        with self.assertRaises(RuleError):
            self.db.publish_rule("analyst","A",dict(data,limited=None))
        with self.assertRaises(RuleError):
            self.db.publish_rule("analyst","A",dict(data,limited=True))
        data.update(clause="Loans exactly CNY 90000 must count.", limited=True,
                    boundary="Amounts on either side would be excluded.")
        n = self.db.publish_rule("analyst","A",data)["seq"]
        with self.assertRaises(RuleError):
            self.opinion("oversight1",n)
        for name in ("oversight1","oversight2"):
            self.db.rule_opinion(name,dict(opinion="approve", notice=n,
                sample="Verified both sides of the eligibility threshold.",comment="Verified the boundary."))
        self.db.register_revision("analyst","A",dict(reg,**proof(self.db)))
        self.assertNotIn("DOC-LC",str(self.db.rule_board("admin")))
        verify_bundle(self.db.export("audit1"))

    def test_evidence_fields_reject_numbered_placeholders(self):
        data, _ = self.pending_rule()
        for key in ("reference","finding"):
            rows = deepcopy(data["checks"])
            for i,row in enumerate(rows.values()):
                row[key] = "" if key=="reference" else f"Checked {i}"
            with self.assertRaises(RuleError):
                self.db.publish_rule("analyst","A",dict(data,checks=rows))
        with self.assertRaises(RuleError):
            self.db.publish_rule("analyst","A",dict(data,checks={k:f"Checked {i}" for i,k in enumerate(data["checks"])}))

    def test_oversight_objection_voids_both_consents(self):
        data, registration = self.pending_rule()
        def register():
            return self.db.register_revision("analyst", "A", dict(registration, **proof(self.db)))
        with self.assertRaises(RuleError):
            register()
        n = self.db.publish_rule("analyst", "A", data)["seq"]
        with self.assertRaises(RuleError):
            self.opinion("audit2", n)
        self.opinion("oversight1", n)
        with self.assertRaises(RuleError):
            self.opinion("oversight1", n)
        with self.assertRaises(RuleError):
            register()
        self.opinion("oversight2", n)
        self.opinion("reviewer3", n, "object")
        with self.assertRaises(RuleError):
            register()
        self.assertEqual(self.db.batch("analyst","A")["effective"]["candidate"], "LC-018")
        with self.assertRaises(RuleError):
            self.db.publish_rule("analyst", "A", dict(data, previous=n))
        new = self.db.publish_rule("analyst", "A", dict(data, previous=n, **self.opinion_token(),
            response="Specify buyer confirmation and retain the fixed budget.",
            clause="Require dated buyer confirmation of each omitted receivable."))["seq"]
        with self.assertRaises(RuleError):
            self.opinion("oversight1", n)
        self.opinion("oversight1", new)
        with self.assertRaises(RuleError):
            register()
        self.opinion("oversight2", new)
        event = register()
        self.assertEqual(event["payload"]["rule_id"], new)
        self.assertEqual([x["status"] for x in self.db.rule_board("admin")], ["adopted", "closed"])
        with self.assertRaises(RuleError):
            self.opinion("reviewer1", new, "object")
        verify_case_packet(self.db.export_case("audit1","A"))
        bundle = self.db.export("audit1")
        verify_bundle(bundle)
        bundle["events"][-1]["payload"]["rule_id"] = n
        with self.assertRaises(RuleError):
            validate_transitions(bundle["events"])

    def test_oversight_reject_and_private_checks(self):
        data, registration = self.pending_rule()
        for bad in (dict(data, checks={"LC-012":"Only this one"}),
                    dict(data, clause="Only LC-012 may count these receipts.")):
            with self.assertRaises(RuleError):
                self.db.publish_rule("analyst", "A", bad)
        n = self.db.publish_rule("analyst", "A", data)["seq"]
        self.opinion("oversight2", n, "reject")
        with self.assertRaises(RuleError):
            self.opinion("oversight1", n)
        with self.assertRaises(RuleError):
            self.db.register_revision("analyst", "A", dict(registration, **proof(self.db)))
        board = self.db.rule_board("reviewer1")
        self.assertEqual(board[0]["status"], "blocked")
        for private in ("LC-012","Source compared","CONTRACT-7"):
            self.assertNotIn(private, str(board))
        with self.assertRaises(RuleError):
            self.db.batch("oversight1", "A")

    def test_oversight_inactive_supervisor(self):
        _, registration = self.pending_rule()
        clear(self.db)
        self.db.set_active("admin","oversight1",False)
        self.assertFalse(self.db.batch("analyst","A")["oversight"]["ready"])
        with self.assertRaises(RuleError):
            self.db.register_revision("analyst", "A", dict(registration, **proof(self.db)))

    def test_oversight_carries_across_labels_without_retroactive_changes(self):
        self.open("OLD")
        data, registration = self.pending_rule()
        clear(self.db)
        e = self.db.register_revision("analyst", "A", dict(registration, **proof(self.db)))
        self.open("NEW", policy="DIFFERENT-LABEL")
        self.open("OTHER", domain="elsewhere")
        for batch in ("OLD","OTHER"):
            self.assertEqual(self.db.batch("analyst",batch)["standards"], [])
        state = self.db.batch("analyst","NEW")
        self.assertEqual(state["standards"], [dict(id=e["payload"]["rule_id"],
            clause=data["clause"], registered=e["seq"])])
        for i in range(1,4):
            self.db.ballot(f"reviewer{i}", "NEW", dict(EVIDENCE,candidate="LC-018"))
        self.db.tally_batch("analyst","NEW")
        a = self.db.authorise("audit1","NEW",dict(EVIDENCE,action="uphold",candidate="LC-018"))
        reg = dict(authorisation=a["seq"],reference="R3")
        with self.assertRaises(RuleError):
            self.db.release("analyst","NEW",reg)
        self.db.release("analyst","NEW",dict(reg,standards_checked=data["checks"]))
        for name in ("OLD", "OTHER"):
            self.db.cancel("analyst", name, EVIDENCE)
        events = self.db.export("audit1")["events"]
        validate_transitions(events)
        next(x for x in events if x["batch"]=="NEW")["payload"]["standards"]=[]
        with self.assertRaises(RuleError):
            validate_transitions(events)

    def test_new_reason_preserves_original_and_grade(self):
        original = self.initial()
        prior = self.db.checkpoint("audit1")
        prop = self.propose({**CHANGE, "file_sha256": sha("contract")})
        approval = self.review(prop)
        self.assertEqual(self.db.batch("analyst", "A")["effective"]["candidate"], "LC-018")
        self.register(approval)
        result = replay_batch(self.db.export("audit1"), "A", prior)
        state = result["state"]
        self.assertIn(original, result["batch_events"])
        self.assertEqual(state["release"]["candidate"], "LC-018")
        self.assertEqual(state["effective"]["candidate"], "LC-012")
        self.assertEqual(state["assessments"], {})
        self.assertEqual(verify_case_packet(self.db.export_case("audit1","A"))["state"], state)
        self.assertNotIn("revisions", self.db.batch("reviewer1", "A"))
        with self.assertRaises(RuleError):
            self.db.assess("audit2", "A", {**EVIDENCE, "reviewer": "reviewer1", "finding":"supported"})

    def test_independence_and_stale_authority(self):
        self.initial()
        prop = self.propose(actor="audit2")
        for actor in ("analyst", "reviewer1", "audit1", "audit2"):
            with self.assertRaises(RuleError):
                self.review(prop, actor)
        with self.assertRaises(RuleError):
            self.register(prop)
        approval = self.review(prop, "audit3")
        with self.assertRaises(RuleError):
            self.review(prop, "audit3")
        self.register(approval)
        with self.assertRaises(RuleError):
            self.register(approval)

    def test_dismissal_and_withdrawal_keep_audit_trail(self):
        self.initial()
        p = self.propose()
        self.review(p, approve=False)
        with self.assertRaises(RuleError):
            self.propose({**CHANGE, "base": p["payload"]["base"]})
        p = self.propose()
        authority = self.review(p)
        data = {**EVIDENCE, "proposal": p["seq"]}
        with self.assertRaises(RuleError):
            self.db.withdraw_revision("audit1", "A", data)
        self.db.withdraw_revision("analyst", "A", data)
        with self.assertRaises(RuleError):
            self.register(authority)
        case = replay_batch(self.db.export("audit1"), "A")["state"]
        self.assertIn("dismissal", case["revisions"][0])
        self.assertIn("withdrawal", case["revisions"][1])
        self.assertEqual(case["effective"]["candidate"], "LC-018")

    def test_rejected_attempt_is_private_and_not_a_vote(self):
        with self.assertRaises(RuleError):
            self.db.ballot("reviewer1", "A", {**EVIDENCE, "candidate": "LC-021"})
        for actor in ("reviewer1","analyst","audit1"):
            state = self.db.batch(actor,"A")
            self.assertNotIn("rejected_attempts", state)
            self.assertEqual(state["votes"], {})
        self.initial()
        case = replay_batch(self.db.export("audit1"), "A")["state"]
        self.assertEqual(len(case["rejected_attempts"]),1)
        self.assertEqual(len(case["votes_history"]["reviewer1"]),1)
        self.assertFalse(case["assessments"])

    def test_new_evidence_does_not_bypass_hard_limits(self):
        self.initial()
        for bad in ({"candidate":"LC-021"}, {"candidate":"LC-018"}, {"reference":""},
                    {"file_sha256":"invalid"}, {"reason":" "}, {"topic":""}, {"candidate": "NO-SUCH-ID"}):
            with self.assertRaises(RuleError):
                self.propose({**CHANGE, **bad})
        with self.assertRaises(RuleError):
            self.propose(actor="reviewer1")

    def test_policy_only_changes_future_batches_in_scope(self):
        self.initial()
        original = self.open("B")
        self.register(self.review(self.propose(POLICY)))
        with self.assertRaisesRegex(RuleError, "Retired policy"):
            self.open("C")
        other = self.open("D", data_class="public-historical")
        self.assertNotIn("policy_revision", other["payload"])
        new = self.open("E", policy=POLICY["policy"])
        self.assertEqual(new["payload"]["policy_revision"]["clause"], POLICY["clause"])
        self.assertEqual(self.db.batch("audit1", "B")["policy"], original["payload"]["policy"])
        for name in ("B","D","E"):
            self.db.cancel("analyst",name,EVIDENCE)
        verify_bundle(self.db.export("audit1"))

    def test_policy_signals_count_distinct_supported_cases(self):
        for name in ("A", "B"):
            if name == "B":
                self.open("B")
            self.initial(name)
            self.register(self.review(self.propose(name=name)))
            self.assertFalse(self.db.batch("audit1", "A")["policy_signals"])
            decision = self.db.batch("audit3", name)["effective"]["seq"]
            self.db.assess("audit3", name, {**EVIDENCE, "reviewer": "reviewer1", "finding":"supported",
                                           "supports_decision": decision})
        self.assertEqual(self.db.batch("audit1", "A")["policy_signals"][0]["count"], 2)
        self.assertIsNone(self.db.batch("audit1", "A")["retired_by"])

    def test_replay_rejects_self_review_and_substituted_candidate(self):
        self.initial()
        approval = self.review(self.propose())
        self.register(approval)
        log = self.db.export("audit1")["events"]
        for change in (1,2):
            bad = deepcopy(log)
            if change == 1:
                bad[approval["seq"]-1]["actor"] = "audit1"
            else:
                bad[-1]["payload"]["candidate"] = "LC-018"
            with self.assertRaises(RuleError):
                validate_transitions(bad)

    def test_gate_cannot_be_silently_removed(self):
        gate = Gate({"chain":31337, "depth":2, "rpc":"http://127.0.0.1:1",
                     "contract":"0x"+"1"*40, "runtime_sha256":"0"*64})
        path = self.base / "pinned.db"
        path.write_bytes(self.seed)
        gated = Store(path, gate)
        with self.assertRaises(RuleError):
            Store(path)
        gated.open_batch("analyst", training_batch("L","Live"))
        gate.call = Mock(side_effect=OSError())
        with self.assertRaisesRegex(RuleError, "unavailable"):
            gated.ballot("reviewer1","L",{**EVIDENCE,"candidate":"LC-012"})
        self.assertFalse(gated.batch("reviewer1","L")["votes"])

    def test_recorded_gate_proofs(self):
        root = Path(__file__).resolve().parents[1] / "reproduction/gate"
        bundle = read_json(root / "gate-ledger.json")
        report = read_json(root / "gate-run.json")
        verify_bundle(bundle, report["checkpoint"])
        wrong = Gate({**report["pin"], "rpc":"http://localhost:1", "chain":1})
        with self.assertRaisesRegex(RuleError, "outside the pinned gate"):
            verify_witnesses(bundle["events"], wrong)
        forged = deepcopy(bundle["events"])
        forged[-1]["payload"]["witness"]["digest"] = "0"*64
        with self.assertRaisesRegex(RuleError,"EVM evidence"):
            validate_transitions(forged)
    def grade(self, actor="audit2", name="A", **data):
        return self.db.assess(actor, name, {**EVIDENCE, "reviewer": "reviewer1",
                                          "finding": "supported", **data})

    def test_assessment_then_review_and_replay(self):
        self.initial()
        self.grade()
        p = self.propose()
        with self.assertRaisesRegex(RuleError, "assessor"):
            self.review(p)
        self.register(self.review(p, "audit3"))
        events = self.db.export("audit1")["events"]
        validate_transitions(events)
        next(e for e in events if e["type"] == "revision_reviewed")["actor"] = "audit2"
        with self.assertRaisesRegex(RuleError, "assessor"):
            validate_transitions(events)

    def test_pending_and_dismissed_proposer_stays_recused(self):
        self.initial()
        first = self.grade()
        change = self.grade("audit3", supersedes=first["seq"], finding="material_error")
        p = self.propose()
        for actor in ("audit2", "audit3"):
            with self.assertRaisesRegex(RuleError, "assessor"):
                self.review(p, actor)
        self.grade(action="dismiss", proposal=change["seq"], supersedes=first["seq"])
        with self.assertRaisesRegex(RuleError, "assessor"):
            self.review(p, "audit3")
        self.register(self.review(p, "audit4"))
        verify_case_packet(self.db.export_case("audit1", "A"))

    def test_approval_immediately_blocks_grading_before_registration(self):
        self.initial()
        a = self.review(self.propose())
        with self.assertRaisesRegex(RuleError, "authorising auditor"):
            self.grade()
        self.grade("audit3")
        self.register(a)
        events = self.db.export("audit1")["events"]
        validate_transitions(events)
        next(e for e in events if e["type"] == "assessed")["actor"] = "audit2"
        with self.assertRaisesRegex(RuleError, "role conflict"):
            validate_transitions(events)

    def test_shortage_then_reassignment_and_weight_repair(self):
        self.initial()
        self.db.set_active("admin", "audit4", False)
        with self.assertRaisesRegex(RuleError, "coverage"):
            self.propose()
        self.db.set_active("admin", "audit4", True)
        p = self.propose()
        self.db.set_active("admin", "audit3", False)
        with self.assertRaisesRegex(RuleError, "coverage"):
            self.review(p)
        self.db.set_active("admin", "audit3", True)
        a = self.review(p)
        self.db.set_active("admin", "audit4", False)
        with self.assertRaisesRegex(RuleError, "coverage"):
            self.register(a)
        self.db.set_active("admin", "audit4", True)
        self.register(a)
        first = self.grade("audit3", finding="material_error")
        edit = self.grade("audit4", supersedes=first["seq"], finding="indeterminate")
        self.grade("audit3", supersedes=first["seq"], proposal=edit["seq"], action="confirm")
        self.assertEqual(self.open("B")["payload"]["weights"]["reviewer1"]["weight"], "1")

    def test_multiple_corrections_keep_two_assessors(self):
        self.initial()
        self.register(self.review(self.propose()))
        first = self.grade("audit3")
        edit = self.grade("audit4", supersedes=first["seq"], finding="indeterminate")
        amended = {**CHANGE, "candidate": "LC-018"}
        with self.assertRaisesRegex(RuleError, "coverage"):
            self.propose(amended)
        self.db.add_user("admin", "audit5", "auditor", DEMO_PASSWORD)
        a = self.review(self.propose(amended), "audit5")
        clear(self.db)
        self.db.register_revision("analyst", "A", {**proof(self.db), "reference": "R2", "authorisation": a["seq"]})
        self.grade("audit3", supersedes=first["seq"], proposal=edit["seq"], action="confirm")
        self.assertEqual(self.db.batch("analyst", "A")["staffing"]["assessors"], ["audit3","audit4"])
        verify_bundle(self.db.export("audit1"))

    def test_old_or_unlinked_support_never_triggers_new_topic(self):
        for name in ("A", "B"):
            if name == "B":
                self.open(name)
            self.initial(name)
            self.grade("audit3", name)
            self.register(self.review(self.propose(name=name)))
            self.grade("audit4", name, reviewer="reviewer2")
        self.assertEqual(self.db.batch("analyst","A")["policy_signals"], [])
        self.assertNotIn("staffing", self.db.batch("reviewer1","A"))
        self.assertNotIn("assessment_actors", self.db.batch("reviewer1","A"))

    def test_explicit_support_matching_and_replay(self):
        self.initial()
        seq = self.register(self.review(self.propose()))["seq"]
        for bad in (dict(supports_decision=seq-1), dict(reviewer="reviewer3"),
                    dict(finding="indeterminate")):
            with self.assertRaises(RuleError):
                self.grade("audit3", **{"supports_decision": seq, **bad})
        self.grade("audit3", supports_decision=seq)
        events = self.db.export("audit1")["events"]
        validate_transitions(events)
        events[-1]["payload"]["support_link"]["topic"] = "different"
        with self.assertRaisesRegex(RuleError, "support link"):
            validate_transitions(events)

    def test_pending_support_cannot_move_to_new_decision(self):
        self.initial()
        seq = self.register(self.review(self.propose()))["seq"]
        first = self.grade("audit3", finding="indeterminate")
        pending = self.grade("audit4", supersedes=first["seq"], supports_decision=seq)
        self.db.add_user("admin", "audit5", "auditor", DEMO_PASSWORD)
        a = self.review(self.propose({**CHANGE, "candidate": "LC-018"}), "audit5")
        clear(self.db)
        self.db.register_revision("analyst", "A", {**proof(self.db), "reference": "R2", "authorisation": a["seq"]})
        args = dict(supersedes=first["seq"], proposal=pending["seq"])
        with self.assertRaisesRegex(RuleError, "Decision changed"):
            self.grade("audit3", action="confirm", **args)
        self.grade("audit3", action="dismiss", **args)
        verify_bundle(self.db.export("audit1"))

    def test_retirement_points_to_live_version(self):
        self.initial()
        self.register(self.review(self.propose(POLICY)))
        self.open("B", policy=POLICY["policy"])
        self.initial("B")
        self.register(self.review(self.propose({**POLICY, "policy":"RANK-v3"}, "B")))
        self.assertEqual(self.db.batch("analyst", "A")["retired_by"], "RANK-v3")
        with self.assertRaisesRegex(RuleError, "Use RANK-v3"):
            self.open("C")
        self.open("C", policy="RANK-v3")
        self.assertEqual(self.db.batch("analyst","C")["policy_revision"]["previous"], "RANK-v2")

    def test_registration_reference_unique_in_case(self):
        self.initial()
        a = self.review(self.propose())
        with self.assertRaisesRegex(RuleError, "new registration"):
            self.db.register_revision("analyst", "A", {"reference":" r0 ", "authorisation":a["seq"]})
        self.register(a)
        b = self.review(self.propose(POLICY), "audit3")
        with self.assertRaisesRegex(RuleError, "new registration"):
            self.register(b)
        clear(self.db)
        self.db.register_revision("analyst", "A", {**proof(self.db), "reference":"R2", "authorisation":b["seq"]})
        events = self.db.export("audit1")["events"]
        events[-1]["payload"]["reference"] = "R1"
        with self.assertRaisesRegex(RuleError, "new registration"):
            validate_transitions(events)


    def test_full_replay_detects_insufficient_coverage(self):
        self.initial()
        self.register(self.review(self.propose()))
        log = self.db.export("audit1")["events"]
        # Opaque case proofs have no staff roster. Full ledgers do.
        validate_transitions(log)
        reduced = [e for e in log if e["payload"].get("username") != "audit4"]
        with self.assertRaisesRegex(RuleError, "coverage"):
            validate_transitions(reduced)

    def observe(self, seq, candidate="LC-018"):
        return self.db.outcome("audit4", "A", dict(decision=seq, candidate=candidate,
            observed_on="2025-10-10", reference="REPAY-42", status="late"))

    def test_observation_requires_both_fields_and_replay_checks_version(self):
        seq = self.initial()["seq"]
        for bad, target in [(None, "LC-018"), (seq, None), (seq, "LC-012"), (str(seq), "LC-018")]:
            with self.assertRaisesRegex(RuleError, "Refresh"):
                self.observe(bad, target)
        with self.assertRaises(RuleError):
            self.db.outcome("analyst","A", dict(status="late", observed_on="2025-10-10", reference="MISSING"))
        self.assertEqual(self.db.batch("audit4", "A")["outcomes"], [])
        self.observe(seq)
        events = self.db.export("audit1")["events"]
        validate_transitions(events)
        events[-1]["payload"]["decision"] = seq-1
        with self.assertRaisesRegex(RuleError, "different registration"):
            validate_transitions(events)

    def test_observation_stale_even_when_same_candidate_returns(self):
        first = self.initial()["seq"]
        second = self.register(self.review(self.propose()))["seq"]
        with self.assertRaises(RuleError):
            self.observe(first)
        self.observe(second, "LC-012")
        self.db.add_user("admin", "audit5", "auditor", DEMO_PASSWORD)
        a = self.review(self.propose({**CHANGE, "candidate":"LC-018"}), "audit3")
        clear(self.db)
        third = self.db.register_revision("analyst", "A", {**proof(self.db), "reference":"R2", "authorisation":a["seq"]})
        with self.assertRaises(RuleError):
            self.observe(first)
        self.observe(third["seq"])
        state = verify_case_packet(self.db.export_case("audit1", "A"))["state"]
        self.assertEqual([o["decision"] for o in state["outcomes"]], [second, third["seq"]])
        verify_bundle(self.db.export("audit1"))

    def test_policy_update_preserves_observation_target(self):
        first = self.initial()["seq"]
        self.register(self.review(self.propose(POLICY)))
        self.assertEqual(self.observe(first)["payload"]["decision"], first)
        verify_bundle(self.db.export("audit1"))

    def test_withholding_refuses_an_open_observation_form(self):
        first = self.initial()["seq"]
        self.register(self.review(self.propose({**CHANGE, "candidate":None})))
        with self.assertRaises(RuleError):
            self.observe(first)
        self.assertEqual(self.db.batch("audit4","A")["outcomes"], [])

    def test_assessment_proposal_includes_registration_context(self):
        original = self.initial()
        first = self.grade()
        self.grade("audit3", supersedes=first["seq"], finding="indeterminate")
        pending = self.db.batch("audit4","A")["pending_assessments"]["reviewer1"]
        self.assertEqual(pending["decision_at_proposal"], original["seq"])
        events = self.db.export("audit1")["events"]
        events[-1]["payload"]["decision_at_proposal"] = original["seq"]-1
        with self.assertRaisesRegex(RuleError, "stale assessment"):
            validate_transitions(events)

    def test_initial_approval_needs_active_signer_at_registration(self):
        for n in (1,2,3):
            self.db.ballot("reviewer"+str(n), "A", dict(EVIDENCE,candidate="LC-018"))
        self.db.tally_batch("analyst", "A")
        a = self.db.authorise("audit1","A",dict(EVIDENCE,action="uphold",candidate="LC-018"))
        self.db.set_active("admin","audit1",False)
        self.assertFalse(self.db.batch("analyst","A")["approver_active"])
        with self.assertRaisesRegex(RuleError, "inactive"):
            self.db.release("analyst","A",dict(reference="A1",authorisation=a["seq"]))
        self.db.challenge("analyst","A",dict(EVIDENCE,authorisation=a["seq"]))
        new = self.db.authorise("audit2","A",dict(EVIDENCE,action="uphold",candidate="LC-018"))
        self.db.release("analyst","A",dict(reference="A2",authorisation=new["seq"]))
        verify_bundle(self.db.export("audit2"))

    def test_policy_inactive_signer_and_replay(self):
        self.initial()
        a = self.review(self.propose(POLICY))
        self.db.set_active("admin","audit2",False)
        with self.assertRaisesRegex(RuleError, "inactive"):
            self.register(a)
        self.assertIsNone(self.db.batch("analyst","A")["retired_by"])
        self.db.set_active("admin","audit2",True)
        self.register(a)
        events = self.db.export("audit1")["events"]
        validate_transitions(events)
        next(e for e in reversed(events) if e["type"] == "user_status")["payload"]["active"] = False
        with self.assertRaisesRegex(RuleError, "Inactive approver"):
            validate_transitions(events)

    def stranded(self, data=CHANGE):
        self.initial()
        p = self.propose(data)
        a = self.review(p)
        self.db.add_user("admin","substitute","analyst",DEMO_PASSWORD)
        self.db.set_active("admin","audit2",False)
        self.db.set_active("admin","analyst",False)
        request = dict(EVIDENCE, proposal=p["seq"], approval=a["seq"])
        return a,request

    def test_stranded_closure_needs_distinct_actors_and_new_authority(self):
        a,r = self.stranded()
        with self.assertRaisesRegex(RuleError, "inactive"):
            self.db.register_revision("substitute","A",dict(authorisation=a["seq"], reference="B"))
        with self.assertRaises(RuleError):
            self.db.request_revision_close("substitute","A",dict(r,approval=None))
        c = self.db.request_revision_close("substitute","A",r)
        decision = dict(EVIDENCE,proposal=r["proposal"], request=c["seq"], close=True)
        for who in ("substitute","audit1","audit2","reviewer1"):
            with self.assertRaises(RuleError):
                self.db.decide_revision_close(who,"A",decision)
        with self.assertRaises(RuleError):
            self.db.decide_revision_close("audit3","A",dict(decision,request=c["seq"]-1))
        self.db.decide_revision_close("audit3","A",decision)
        self.assertEqual(self.db.batch("substitute","A")["effective"]["candidate"], "LC-018")
        with self.assertRaises(RuleError):
            self.db.register_revision("substitute","A",dict(authorisation=a["seq"],reference="OLD"))
        self.db.add_user("admin","audit5","auditor",DEMO_PASSWORD)
        new = self.review(self.propose(actor="substitute"),"audit3")
        with self.assertRaises(RuleError):
            self.db.register_revision("substitute","A",dict(authorisation=a["seq"],reference="OLD"))
        clear(self.db, "A", "substitute")
        self.db.register_revision("substitute","A",dict(authorisation=new["seq"],reference="NEW", **proof(self.db,"A","substitute")))
        bundle = self.db.export("audit1")
        verify_bundle(bundle)
        state = verify_case_packet(self.db.export_case("audit1","A"))["state"]
        self.assertEqual(state["effective"]["candidate"],"LC-012")
        self.assertEqual(state["revisions"][0]["approval"]["seq"], a["seq"])
        self.assertTrue(state["revisions"][0]["closure_history"][0]["decision"]["close"])
        bad = deepcopy(bundle["events"])
        next(e for e in bad if e["type"] == "revision_close_decided")["actor"] = "audit1"
        with self.assertRaises(RuleError):
            validate_transitions(bad)

    def test_closure_denial_preserves_policy_and_blocks_pending_registration(self):
        a,r = self.stranded(POLICY)
        c = self.db.request_revision_close("substitute","A",r)
        self.db.set_active("admin","audit2",True)
        reg = dict(authorisation=a["seq"],reference="REGISTER")
        with self.assertRaises(RuleError):
            self.db.register_revision("substitute","A",reg)
        d = dict(EVIDENCE,proposal=r["proposal"],request=c["seq"],close=False)
        with self.assertRaises(RuleError):
            self.db.decide_revision_close("audit2","A",d)
        self.db.decide_revision_close("audit3","A",d)
        clear(self.db, "A", "substitute")
        self.db.register_revision("substitute","A",dict(reg, **proof(self.db,"A","substitute")))
        self.assertEqual(self.db.batch("audit3","A")["retired_by"],POLICY["policy"])
        verify_bundle(self.db.export("audit1"))

    def test_no_closure_for_active_proposer_and_no_review_during_closure(self):
        self.initial()
        p = self.propose(actor="audit2")
        data = dict(EVIDENCE,proposal=p["seq"],approval=None)
        with self.assertRaisesRegex(RuleError, "active proposer"):
            self.db.request_revision_close("analyst","A",data)
        self.db.set_active("admin","audit2",False)
        request = self.db.request_revision_close("analyst","A",data)
        with self.assertRaises(RuleError):
            self.review(p,"audit3")
        self.db.decide_revision_close("audit3","A",dict(data,request=request["seq"],close=True))
        self.assertNotIn("pending_revision",self.db.batch("audit4","A"))
        verify_bundle(self.db.export("audit1"))

    def observation_data(self):
        return dict(decision=self.initial()["seq"], candidate="LC-018", status="late",
                    observed_on="2025-10-10", reference="PAY-01", request_id="request-1")

    def test_payment_concurrent_retry_is_one_event(self):
        from threading import Barrier
        from concurrent.futures import ThreadPoolExecutor
        data = self.observation_data()
        wait = Barrier(2, timeout=10)
        def send(_):
            wait.wait()
            return self.db.outcome("audit3", "A", data)
        with ThreadPoolExecutor(2) as pool:
            one, two = pool.map(send, range(2))
        self.assertEqual(one, two)
        self.assertEqual(len(self.db.batch("audit3","A")["outcomes"]), 1)
        with self.assertRaisesRegex(RuleError, "Request ID"):
            self.db.outcome("audit3", "A", dict(data, reference="PAY-02"))
        self.assertEqual(self.db.outcome("audit3", "A", dict(data, request_id="fresh", reference=" pay-01 ")), one)
        verify_bundle(self.db.export("audit1"))

    def test_payment_corroboration_distinguishes_sources(self):
        data = self.observation_data()
        first = self.db.outcome("audit3","A",data)
        other = self.db.outcome("audit4","A",data)
        self.assertEqual(other["payload"]["corroborates"],first["seq"])
        self.assertEqual(self.db.outcome("audit4","A",dict(data,request_id="second")),other)
        self.db.outcome("audit4","A",dict(data,request_id="third",reference="PAY-01/2",status="performing"))
        self.db.outcome("audit4","A",dict(data,request_id="fourth",observed_on="2025-10-11"))
        rows = verify_case_packet(self.db.export_case("audit1","A"))["state"]["outcomes"]
        self.assertEqual([r["current"] for r in rows], [True,False,True,True])
        verify_bundle(self.db.export("audit1"))

    def test_payment_conflict_and_correction_chain(self):
        data = self.observation_data()
        first = self.db.outcome("audit3","A",data)
        update = dict(data,status="performing",request_id="change")
        with self.assertRaisesRegex(RuleError, "Conflicting"):
            self.db.outcome("audit3","A",update)
        update["supersedes"] = first["seq"]
        with self.assertRaisesRegex(RuleError, "reason"):
            self.db.outcome("audit3","A",update)
        update["reason"] = "Receipt date verified"
        with self.assertRaisesRegex(RuleError, "Observation changed"):
            self.db.outcome("audit3","A",dict(update,reference="PAY-02"))
        amended = self.db.outcome("audit3","A",update)
        self.assertEqual(self.db.outcome("audit3","A",update),amended)
        self.assertEqual(self.db.outcome("audit3","A",data),first)
        with self.assertRaisesRegex(RuleError, "Observation changed"):
            self.db.outcome("audit4","A",dict(update,status="unknown"))
        rows = verify_case_packet(self.db.export_case("audit1","A"))["state"]["outcomes"]
        self.assertEqual([r["current"] for r in rows],[False,True])
        self.assertEqual(rows[0]["replaced_by"],rows[1]["seq"])
        self.assertEqual(rows[1]["supersedes"],rows[0]["seq"])
        verify_bundle(self.db.export("audit1"))

    def test_payment_replay_checks_links_and_identifiers(self):
        data = self.observation_data()
        first = self.db.outcome("audit3","A",data)
        self.db.outcome("audit4","A",data)
        raw = self.db.export("audit1")["events"]
        for field in ("request_id","corroborates"):
            bad = deepcopy(raw)
            del bad[-1]["payload"][field]
            with self.assertRaises(RuleError):
                validate_transitions(bad)
        self.db.outcome("audit4","A",dict(data,request_id="new",status="performing",
                        supersedes=first["seq"],reason="Bank statement checked"))
        raw = self.db.export("audit1")["events"]
        raw[-1]["payload"]["supersedes"] += 1
        with self.assertRaisesRegex(RuleError, "Observation changed"):
            validate_transitions(raw)

    def test_closure_dismissal_requires_fresh_evidence_and_current_decision(self):
        _, req = self.stranded()
        submitted = self.db.request_revision_close("substitute","A",req)
        decision = self.db.decide_revision_close("audit3","A",dict(req,request=submitted["seq"],close=False))
        for stale in [req,dict(req,last_close=None),dict(req,last_close=decision["seq"]-1,reference="NEW")]:
            with self.assertRaisesRegex(RuleError, "history changed"):
                self.db.request_revision_close("substitute","A",stale)
        refreshed = dict(req,last_close=decision["seq"])
        with self.assertRaisesRegex(RuleError, "New closure evidence"):
            self.db.request_revision_close("substitute","A",dict(refreshed,reference=" contract-7 "))
        self.assertNotIn("closure", self.db.batch("audit3","A")["pending_revision"])
        self.db.request_revision_close("substitute","A",dict(refreshed,reference="NEW"))
        raw = self.db.export("audit1")
        verify_bundle(raw)
        verify_case_packet(self.db.export_case("audit1","A"))
        del raw["events"][-1]["payload"]["last_close"]
        with self.assertRaisesRegex(RuleError, "history changed"):
            validate_transitions(raw["events"])

    def test_legacy_conflicts_have_no_automatic_winner(self):
        from credreview.core import project
        data = self.observation_data()
        self.db.outcome("audit3","A",data)
        events = [e for e in self.db.export("audit1")["events"] if e["batch"]=="A"]
        del events[0]["payload"]["submission_checks"]
        del events[-1]["payload"]["request_id"]
        second = deepcopy(events[-1])
        second["seq"] += 1
        second["payload"]["status"] = "performing"
        rows = project(events + [second])["outcomes"]
        self.assertTrue(all(r["unresolved"] and not r["current"] for r in rows))
