"""Regression tests for registered corrections, policy scope and EVM evidence."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock

from credreview.audit import replay_batch, verify_case_packet
from credreview.core import (Store, RuleError, validate_transitions, verify_bundle, sha)
from credreview.evidence import read_json
from credreview.gate import Gate, verify_witnesses
from credreview.research import configure, DEMO_PASSWORD, training_batch

EVIDENCE = {"reason": "Confirmed seasonal receipts.", "reference": "CONTRACT-7"}
CHANGE = {**EVIDENCE, "kind": "decision", "topic": "Unanticipated receipts", "candidate": "LC-012"}
POLICY = {**EVIDENCE, "kind": "policy", "topic": CHANGE["topic"], "policy": "RANK-v2",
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
        return self.db.release("analyst", name, {"authorisation": auth["seq"], "reference": "R0"})

    def propose(self, data=CHANGE, name="A", actor="analyst"):
        base = self.db.batch(actor, name)["revision_head"]
        return self.db.propose_revision(actor, name, {"base": base, **data})

    def review(self, proposal, actor="audit2", approve=True):
        return self.db.review_revision(actor, proposal["batch"], {
            **EVIDENCE, "proposal": proposal["seq"], "approve": approve})

    def register(self, approval):
        return self.db.register_revision("analyst", approval["batch"], {
            "authorisation": approval["seq"], "reference": "R1"})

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
                bad[-2]["actor"] = "audit1"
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
        events[-2]["actor"] = "audit2"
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
        events[-2]["actor"] = "audit2"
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
        self.db.register_revision("analyst", "A", {"reference": "R2", "authorisation": a["seq"]})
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
        self.db.register_revision("analyst", "A", {"reference": "R2", "authorisation": a["seq"]})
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
        self.db.register_revision("analyst", "A", {"reference":"R2", "authorisation":b["seq"]})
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
