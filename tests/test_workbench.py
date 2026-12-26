# SPDX-License-Identifier: MIT
from copy import deepcopy
from datetime import date, datetime, timezone, timedelta
import os
from pathlib import Path
import json
import secrets
import subprocess
import sys
import tempfile
import unittest
from oversight_fixture import proof, clear, supervisors, draft
from unittest import mock

from fastapi.testclient import TestClient

from credreview.audit import replay_batch, verify_case_packet
from credreview.core import (RuleError, Store, WEIGHT_FORMULA, ZERO_SCORED_WEIGHT_FORMULA,
                             reliability, reliability_legacy, validate_transitions, verify_bundle)
from credreview.evidence import anchor_digest, make_keys, sign_checkpoint, verify_evm, verify_signature
from credreview.research import DEMO_PASSWORD, PANEL, configure, training_batch
from credreview.web import create_app


class WorkbenchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.path = Path(cls.temp.name)
        initial = cls.path / "initial.sqlite3"
        configure(Store(initial), DEMO_PASSWORD)
        supervisors(Store(initial))
        cls.initial = initial.read_bytes()

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def setUp(self):
        self.path.joinpath(f"{self._testMethodName}.sqlite3").write_bytes(self.initial)
        self.store = Store(self.path / f"{self._testMethodName}.sqlite3")
        self.store.open_batch("analyst", training_batch("B1", "Example batch"))

    def vote(self, name, candidate, supersedes=None):
        return self.store.ballot(name, "B1", {"candidate": candidate, "reason": "Reviewed the underlying evidence",
                                               "reference": "EVIDENCE-1", "supersedes": supersedes})

    def tally(self):
        self.vote(PANEL[0], "LC-012")
        self.vote(PANEL[1], "LC-012")
        self.vote(PANEL[2], "LC-018")
        return self.store.tally_batch("analyst", "B1")

    def authorise(self, actor="audit1", candidate="LC-018", action="correct"):
        return self.store.authorise(actor, "B1", {"candidate": candidate, "action": action,
            "reason": "Independent review of the submitted reasons", "reference": "AUDIT-1"})

    def register(self, seq):
        return self.store.release("analyst", "B1", {**proof(self.store,"B1"), "authorisation": seq, "reference": "REGISTER-1"})

    def test_roles_blindness_revision_budget(self):
        initial = self.vote(PANEL[0], "LC-018")
        self.vote(PANEL[0], "LC-012", initial["seq"])
        for actor in ("analyst", "audit1", PANEL[1]):
            self.assertNotIn(PANEL[0], self.store.batch(actor, "B1")["votes"])
        with self.assertRaisesRegex(RuleError, "Seal or cancel"):
            self.store.export("audit1")
        with self.assertRaisesRegex(RuleError, "not assigned"):
            self.vote(PANEL[4], "LC-012")
        with self.assertRaisesRegex(RuleError, "eligibility"):
            self.vote(PANEL[2], "LC-021")
        with self.assertRaisesRegex(RuleError, "Ballot changed"):
            self.vote(PANEL[0], None)
        with self.assertRaisesRegex(RuleError, "evidence reference"):
            self.store.ballot(PANEL[1], "B1", {"candidate":"LC-012", "reason":"Supporting document"})
        self.vote(PANEL[1], "LC-012")
        self.vote(PANEL[2], None)
        t = self.store.tally_batch("analyst", "B1")
        self.assertEqual(t["payload"]["proposed"], "LC-012")
        self.assertEqual(len(self.store.batch("audit1", "B1")["votes_history"][PANEL[0]]), 2)

    def test_review_and_stale_authorisation(self):
        self.tally()
        with self.assertRaisesRegex(RuleError, "current independent"):
            self.register(88)
        first = self.authorise()
        self.store.challenge("analyst", "B1", {"authorisation": first["seq"],
                          "reason": "New verified income evidence", "reference": "INCOME-1"})
        with self.assertRaisesRegex(RuleError, "different auditor"):
            self.authorise("audit1")
        second = self.authorise("audit2", "LC-012", "uphold")
        with self.assertRaisesRegex(RuleError, "changed"):
            self.register(first["seq"])
        clear(self.store, "B1")
        self.assertEqual(self.register(second["seq"])["payload"]["candidate"], "LC-012")
        with self.assertRaisesRegex(RuleError, "current independent"):
            self.register(second["seq"])

    def test_tie_recusal_and_cancellation(self):
        self.vote(PANEL[0], "LC-012")
        self.vote(PANEL[1], "LC-018")
        self.vote(PANEL[2], None)
        event = self.store.tally_batch("analyst", "B1")
        self.assertIsNone(event["payload"]["proposed"])
        authority = self.authorise(candidate=None, action="withhold")
        self.assertIsNone(self.register(authority["seq"])["payload"]["candidate"])
        self.store.open_batch("analyst", training_batch("B2", "Second batch"))
        self.store.cancel("analyst", "B2", {"reason":"An affected case has been removed"})
        self.assertEqual(self.store.batch("audit1", "B2")["phase"], "cancelled")
        self.store.export("audit1")

    def test_observation_day_in_both_zones_and_replay(self):
        self.store.cancel("analyst", "B1", {"reason":"Open controlled calendar fixtures"})
        china = timezone(timedelta(hours=8))
        for zone in ("UTC+08:00", "UTC"):
            for index, local in enumerate(("2026-12-26T00:01", "2026-12-26T07:59",
                                           "2026-12-26T08:00", "2026-12-26T15:30",
                                           "2027-01-01T00:00")):
                batch = ("CN" if zone == "UTC+08:00" else "UT") + str(index)
                moment = datetime.fromisoformat(local).replace(tzinfo=china)
                expected = moment.date() if zone == "UTC+08:00" else moment.astimezone(timezone.utc).date()
                with self.subTest(zone=zone, local=local), mock.patch("credreview.core.datetime", wraps=datetime) as clock:
                    clock.now.return_value = moment.astimezone(timezone.utc)
                    with mock.patch.dict(os.environ, CREDREVIEW_OBSERVATION_ZONE=zone):
                        self.store.open_batch("analyst", training_batch(batch, "Calendar check"))
                    for name in PANEL[:3]:
                        self.store.ballot(name, batch, {"candidate":"LC-018","reason":"Original ranking applies"})
                    self.store.tally_batch("analyst", batch)
                    authority = self.store.authorise("audit1", batch, {"candidate":"LC-018", "action":"uphold",
                        "reason":"Verified ranking and amount", "reference":"AUDIT-1"})
                    registration = self.store.release("analyst", batch, {"authorisation":authority["seq"], "reference":"REG-1"})
                    view = self.store.batch("analyst", batch)
                    self.assertEqual(view["observation_zone"], zone)
                    self.assertEqual(view["observation_limit"], expected.isoformat())
                    data = dict(decision=registration["seq"], candidate="LC-018", status="performing", reference="PAY-A")
                    before = self.store.export("audit1")
                    with self.assertRaisesRegex(RuleError, "Latest allowed"):
                        self.store.outcome("analyst", batch, dict(data, observed_on=str(expected+timedelta(days=1))))
                    self.assertEqual(before, self.store.export("audit1"))
                    for day in (expected, expected-timedelta(days=1)):
                        self.store.outcome("analyst", batch, dict(data, observed_on=str(day)))
        with mock.patch.dict(os.environ, CREDREVIEW_OBSERVATION_ZONE="invalid"):
            verify_bundle(self.store.export("audit1"))
            with self.assertRaisesRegex(RuleError, "CREDREVIEW_OBSERVATION_ZONE"):
                self.store.open_batch("analyst", training_batch("BAD", "Invalid configuration"))

    def test_compound_preview_api(self):
        with TestClient(create_app(self.store.path), base_url="http://localhost") as client:
            user = client.post("/api/login", json={"username":"analyst","password":DEMO_PASSWORD})
            headers = {"X-CredReview-CSRF":user.json()["csrf"]}
            for sep in (" & ", "/", ": "):
                response = client.post("/api/rules/preview", headers=headers,
                                       json={"clause":f"File documents{sep}verify invoices."})
                self.assertEqual(response.status_code, 409)
                self.assertIn("Split", response.json()["error"])
            self.assertEqual(client.post("/api/rules/preview", headers=headers,
                                         json={"clause":"File documents, invoices."}).status_code, 200)

    def test_assessment_replacement_and_outcome_separation(self):
        self.tally()
        decision = self.authorise()
        registration = self.register(decision["seq"])
        self.store.outcome("analyst", "B1", {"decision": registration["seq"], "candidate": "LC-018",
                                             "status": "performing", "observed_on": self.store.batch("analyst", "B1")["observation_limit"],
                                             "reference": "REPAY-1"})
        with self.store.tx() as db:
            untouched = reliability(self.store.history(db), "working-capital", PANEL[0])
        self.assertEqual(untouched["n"], 0)
        payload = {"reviewer": PANEL[0], "finding": "material_error",
                   "reason": "Submitted premise contradicted the audit record", "reference": "FIND-1"}
        with self.assertRaisesRegex(RuleError, "authorising auditor"):
            self.store.assess("audit1", "B1", payload)
        finding = self.store.assess("audit2", "B1", payload)
        self.store.add_user("admin", "audit3", "auditor", DEMO_PASSWORD)
        revision = {**payload, "finding": "indeterminate", "supersedes": finding["seq"],
                    "reason": "The original premise is disputed", "reference": "FIND-2"}
        with self.assertRaisesRegex(RuleError, "different assessor"):
            self.store.assess("audit2", "B1", revision)
        proposal = self.store.assess("audit3", "B1", revision)
        with self.store.tx() as db:
            self.assertEqual(reliability(self.store.history(db), "working-capital", PANEL[0])["n"], 1)
        confirmation = {**revision, "action":"confirm", "proposal":proposal["seq"]}
        with self.assertRaisesRegex(RuleError, "second assessor"):
            self.store.assess("audit3", "B1", confirmation)
        unresolved = self.store.assess("audit2", "B1", confirmation)
        with self.store.tx() as db:
            final = reliability(self.store.history(db), "working-capital", PANEL[0])
        self.assertEqual((final["n"], final["mean"], final["weight"]), (0, None, "1"))
        self.assertEqual(self.store.batch("audit3", "B1")["assessments"][PANEL[0]]["finding"], "indeterminate")
        new_evidence = {**payload, "finding": "supported", "supersedes": unresolved["seq"],
                        "reason": "Independent documents establish the original premise", "reference": "FIND-3"}
        proposal = self.store.assess("audit3", "B1", new_evidence)
        self.store.assess("audit2", "B1", {**new_evidence, "action":"confirm", "proposal":proposal["seq"]})
        next_batch = self.store.open_batch("analyst", training_batch("B2", "After evidence is verified"))
        self.assertEqual(next_batch["payload"]["weights"][PANEL[0]]["effective"], "37/36")

    def test_integrity_requires_independent_confirmation(self):
        original = self.store.integrity("audit1", {"action": "propose", "reviewer": PANEL[0],
                        "domain":"working-capital", "data_class":"synthetic", "reason":"Approved formal case finding", "reference":"CASE-1"})
        body = {"action":"confirm", "proposal":original["seq"], "reason":"Independent confirmation",
                "reference":"CASE-2"}
        with self.assertRaisesRegex(RuleError, "second auditor"):
            self.store.integrity("audit1", body)
        self.store.integrity("audit2", body)
        with self.store.tx() as db:
            restricted = reliability(self.store.history(db), "working-capital", PANEL[0])
            unaffected = reliability(self.store.history(db), "other-domain", PANEL[0])
        self.assertEqual(restricted["effective"], "3/4")
        self.assertEqual(unaffected["effective"], "1")
        self.store.integrity("audit1", {**body, "action":"propose_restore"})
        self.store.integrity("audit2", {**body, "action":"restore"})
        with self.store.tx() as db:
            self.assertFalse(reliability(self.store.history(db), "working-capital", PANEL[0])["restricted"])

    def test_internal_shadow_only(self):
        data = {**training_batch("B2", "Shadow"), "data_class":"internal-pseudonymous", "mode":"adaptive"}
        with self.assertRaisesRegex(RuleError, "research data"):
            self.store.open_batch("analyst", data)
        self.store.open_batch("analyst", {**data, "mode":"equal"})

    def test_formal_restriction_stops_operational_registration(self):
        self.store.cancel("analyst", "B1", {"reason":"Reopen as an internal test"})
        data = {**training_batch("B2", "Shadow"), "data_class":"internal-pseudonymous"}
        self.store.open_batch("analyst", data)
        for name in PANEL[:3]:
            self.store.ballot(name, "B2", {"candidate":"LC-018", "reason":"Supports the comparable baseline"})
        self.store.tally_batch("analyst", "B2")
        approval = self.store.authorise("audit1", "B2", {"action":"uphold", "candidate":"LC-018",
                     "reason":"Independent review of the baseline evidence", "reference":"CHECK-001"})
        event = self.store.integrity("audit1", {"action":"propose", "reviewer":PANEL[0],
                    "domain":"working-capital", "data_class":"internal-pseudonymous", "reason":"Approved integrity assessment", "reference":"CASE-001"})
        self.store.integrity("audit2", {"action":"confirm", "proposal":event["seq"],
                    "reason":"Independent evidence confirms a restriction", "reference":"CASE-002"})
        with self.assertRaisesRegex(RuleError, "formal restriction"):
            self.store.release("analyst", "B2", {"authorisation":approval["seq"], "reference":"REG-001"})
        with self.assertRaisesRegex(RuleError, "formal restriction"):
            self.store.open_batch("analyst", {**data, "id":"B3"})

    def test_checkpoint_detects_corruption_and_prefix(self):
        self.tally()
        bundle = self.store.export("audit1")
        private, public = self.path / "witness.pem", self.path / "public.pem"
        make_keys(private, public)
        signed = sign_checkpoint(bundle, private)
        trusted = verify_signature(signed, public)
        self.register(self.authorise()["seq"])
        newer = self.store.export("audit1")
        self.assertGreater(verify_bundle(newer, trusted)["seq"], trusted["seq"])
        broken = deepcopy(newer)
        broken["events"][-1]["payload"]["reference"] = "DAMAGED-RECORD"
        with self.assertRaisesRegex(RuleError, "Digest mismatch"):
            verify_bundle(broken, trusted)
        with self.assertRaises(RuleError):
            verify_bundle({**bundle, "events":bundle["events"][:-1]}, trusted)

    def test_weight_snapshot_survives_json_reserialisation(self):
        self.tally()
        self.register(self.authorise()["seq"])
        self.store.assess("audit2", "B1", {"reviewer": PANEL[0], "finding":"supported",
                          "reason":"Direct independent evidence supports the ballot", "reference":"FIND-1"})
        self.store.open_batch("analyst", training_batch("B2", "Next batch"))
        self.store.cancel("analyst", "B2", {"reason":"Complete evidence export check"})
        with TestClient(create_app(self.store.path), base_url="http://localhost") as client:
            login = client.post("/api/login", json={"username":"audit1", "password":DEMO_PASSWORD})
            self.assertEqual(login.status_code, 200)
            payload = client.get("/api/audit/bundle")
            self.assertEqual(payload.status_code, 200)
            copied = json.loads(json.dumps(payload.json(), ensure_ascii=False))
            self.assertEqual(verify_bundle(copied)["seq"], len(copied["events"]))
            snapshot = next(e for e in copied["events"] if e["batch"] == "B2")
            self.assertEqual(snapshot["payload"]["weights"][PANEL[0]]["mean"], "100")

    def test_data_environments_isolate_assessments_and_restrictions(self):
        self.tally()
        self.register(self.authorise()["seq"])
        self.store.assess("audit2", "B1", {"reviewer": PANEL[0], "finding": "supported",
                          "reason": "Synthetic case has independently recorded evidence", "reference": "SYN-1"})
        proposal = self.store.integrity("audit1", {"action":"propose", "reviewer":PANEL[0],
                   "domain":"working-capital", "data_class":"synthetic",
                   "reason":"Exercise environment restriction", "reference":"SYN-2"})
        self.store.integrity("audit2", {"action":"confirm", "proposal":proposal["seq"],
                             "reason":"Synthetic restriction confirmed", "reference":"SYN-3"})
        internal = self.store.open_batch("analyst", {**training_batch("INTERNAL", "Internal"),
                                        "data_class":"internal-pseudonymous"})
        historical = self.store.open_batch("analyst", {**training_batch("HISTORICAL", "Historical"),
                                          "data_class":"public-historical"})
        synthetic = self.store.open_batch("analyst", training_batch("SYN", "Synthetic"))
        for event in (internal, historical):
            snapshot = event["payload"]["weights"][PANEL[0]]
            self.assertEqual(snapshot["n"], 0)
            self.assertFalse(snapshot["restricted"])
        self.assertEqual(synthetic["payload"]["weights"][PANEL[0]]["n"], 1)
        self.assertTrue(synthetic["payload"]["weights"][PANEL[0]]["restricted"])

    def test_replay_recomputes_weights_at_opening(self):
        self.tally()
        self.register(self.authorise()["seq"])
        self.store.open_batch("analyst", training_batch("BEFORE", "Opened before later assessment"))
        self.store.assess("audit2", "B1", {"reviewer":PANEL[0], "finding":"supported",
                          "reason":"Independent recorded evidence supports this ballot", "reference":"SYN-1"})
        self.store.open_batch("analyst", training_batch("AFTER", "Opened after assessment"))
        for case in ("BEFORE", "AFTER"):
            self.store.cancel("analyst", case, {"reason":"Close the fixture for export"})
        bundle = self.store.export("audit1")
        self.assertTrue(replay_batch(bundle, "B1")["tallies_recalculated"])
        self.assertTrue(replay_batch(bundle, "BEFORE")["opening_weights_recalculated"])
        self.assertEqual(replay_batch(bundle, "BEFORE")["state"]["weights"][PANEL[0]]["n"], 0)
        self.assertEqual(replay_batch(bundle, "AFTER")["state"]["weights"][PANEL[0]]["n"], 1)

    def test_closed_case_export_during_unsealed_voting(self):
        self.tally()
        self.register(self.authorise()["seq"])
        trusted_before = self.store.checkpoint("audit1")
        self.store.open_batch("analyst", training_batch("PRIVATE", "Undisclosed batch title"))
        self.store.ballot(PANEL[0], "PRIVATE", {"candidate":"LC-018", "reason":"Undisclosed ballot text"})
        with self.assertRaisesRegex(RuleError, "Seal or cancel"):
            self.store.export("audit1")
        with self.assertRaisesRegex(RuleError, "Only closed"):
            self.store.export_case("audit1", "PRIVATE")
        with self.assertRaises(RuleError):
            self.store.export_case(PANEL[0], "B1")
        packet = self.store.export_case("audit1", "B1")
        text = json.dumps(packet)
        self.assertNotIn("Undisclosed", text)
        self.assertNotIn("PRIVATE", text)
        result = verify_case_packet(packet, trusted_before)
        self.assertTrue(result["all_disclosed_events_witnessed"])
        self.assertEqual(result["trusted_through"], trusted_before["seq"])
        self.assertEqual(result["state"]["release"]["candidate"], "LC-018")
        missing = deepcopy(packet)
        disclosed = next(item for item in missing["entries"] if "event" in item)
        disclosed.pop("event")
        with self.assertRaisesRegex(RuleError, "Missing or invalid case event"):
            verify_case_packet(missing, trusted_before)
 
    def legacy_restriction(self):
        """Insert a normal confirmed legacy record without a data-class tag."""
        with self.store.tx(write=True) as db:
            source = {"reviewer": PANEL[0], "domain": "working-capital",
                      "reason": "Legacy confirmed finding", "reference": "LEGACY-1"}
            proposal = self.store.append(db, "audit1", "integrity_proposed", None, source)
            self.store.append(db, "audit2", "integrity_confirmed", None, {
                **source, "proposal": proposal["seq"],
            })
        return proposal["seq"]

    def test_legacy_migration_blocks_opening_and_release_until_confirmed(self):
        internal = {**training_batch("INT", "Institution"), "data_class":"internal-pseudonymous"}
        self.store.open_batch("analyst", internal)
        for reviewer in PANEL[:3]:
            self.store.ballot(reviewer, "INT", {"candidate":"LC-018", "reason":"Supports the comparable baseline"})
        self.store.tally_batch("analyst", "INT")
        auth = self.store.authorise("audit1", "INT", {"candidate":"LC-018", "action":"uphold",
                    "reason":"Evidence supports the initial ranking", "reference":"AUTH-1"})
        legacy = self.legacy_restriction()
        release = {"authorisation":auth["seq"], "reference":"REG-1"}
        self.assertEqual(self.store.migration_status("analyst"), {"domains":{"working-capital":1}})
        self.assertEqual(self.store.migration_status("audit1")["restrictions"][0]["seq"],legacy)
        self.assertEqual(self.store.batch("analyst", "INT")["migration_pending"], 1)
        with self.assertRaisesRegex(RuleError, "migration pending"):
            self.store.open_batch("analyst", {**internal, "id":"INT-2"})
        with self.assertRaisesRegex(RuleError, "migration pending"):
            self.store.release("analyst", "INT", release)
        self.store.open_batch("analyst", {**internal, "id":"OTHER", "domain":"other-domain"})
        # SEC-002 behaviour change: the migration pause is domain-wide, so a
        # synthetic case in the affected domain is now blocked as well (this
        # previously succeeded and bypassed the promised domain-level pause).
        with self.assertRaisesRegex(RuleError, "migration pending"):
            self.store.open_batch("analyst", training_batch("TRAIN", "Use is isolated"))
        payload = {"legacy_proposal":legacy, "data_class":"internal-pseudonymous",
                   "reason":"Classify the original case using the reference archive", "reference":"MIG-1"}
        proposal = self.store.integrity("audit1", {**payload, "action":"reclassify"})
        competing = self.store.integrity("audit2", {**payload, "action":"reclassify"})
        with self.assertRaisesRegex(RuleError, "migration pending"):
            self.store.release("analyst", "INT", release)
        confirmed = {"action":"confirm", "proposal":proposal["seq"],
                     "reason":"Review record independently verified", "reference":"MIG-2"}
        with self.assertRaisesRegex(RuleError, "second auditor"):
            self.store.integrity("audit1", confirmed)
        result = self.store.integrity("audit2", confirmed)
        self.assertEqual(result["payload"]["legacy_proposal"], legacy)
        self.assertEqual(self.store.migration_status("analyst"), {"domains":{}})
        with self.assertRaisesRegex(RuleError, "formal restriction"):
            self.store.release("analyst", "INT", release)
        with self.assertRaisesRegex(RuleError, "formal restriction"):
            self.store.open_batch("analyst", {**internal, "id":"INT-3"})
        with self.assertRaisesRegex(RuleError, "no longer pending"):
            self.store.integrity("audit1", {**confirmed, "proposal":competing["seq"]})

    def test_legacy_training_classification_reopens_institution_domain(self):
        legacy = self.legacy_restriction()
        proposal = self.store.integrity("audit1", {
            "action":"reclassify", "legacy_proposal":legacy, "data_class":"synthetic",
            "reason":"The referenced restriction was a training exercise", "reference":"DEMO-OLD"})
        self.store.integrity("audit2", {"action":"confirm", "proposal":proposal["seq"],
                            "reason":"Training status independently confirmed", "reference":"DEMO-VERIFY"})
        institution = self.store.open_batch("analyst", {
            **training_batch("INT", "Institution"), "data_class":"internal-pseudonymous"})
        synthetic = self.store.open_batch("analyst", training_batch("TRAIN", "Training"))
        self.assertFalse(institution["payload"]["weights"][PANEL[0]]["restricted"])
        self.assertTrue(synthetic["payload"]["weights"][PANEL[0]]["restricted"])

    def test_dismissed_revision_preserves_effective_assessment(self):
        self.tally()
        self.register(self.authorise()["seq"])
        self.store.add_user("admin", "audit3", "auditor", DEMO_PASSWORD)
        rating = {"reviewer":PANEL[0], "finding":"supported",
                  "reason":"Independent archive supports the decision", "reference":"ASSESS-1"}
        initial = self.store.assess("audit2", "B1", rating)
        proposal = self.store.assess("audit3", "B1", {**rating, "finding":"material_error",
                    "supersedes":initial["seq"], "reference":"ASSESS-PROPOSAL"})
        self.store.assess("audit2", "B1", {**rating, "action":"dismiss",
                          "supersedes":initial["seq"], "proposal":proposal["seq"], "reference":"DISMISS-1"})
        state = self.store.batch("audit2", "B1")
        self.assertEqual(state["assessments"][PANEL[0]]["seq"], initial["seq"])
        self.assertFalse(state["pending_assessments"])
        events = self.store.export("audit2")["events"]
        self.assertTrue(any(event["type"] == "assessment_dismissed" for event in events))

    def test_evm_receipt_contract(self):
        self.tally()
        checkpoint = self.store.checkpoint("audit1")
        txid, signer, block = "0x"+"1"*64, "0x"+"2"*40, "0x"+"3"*64
        tx = {"hash":txid,"from":signer,"to":signer,"value":"0x0","input":anchor_digest(checkpoint),
              "blockHash":block,"blockNumber":"0x10"}
        values = {
            "eth_chainId":"0x7a69", "eth_getTransactionByHash":tx, "eth_blockNumber":"0x20",
            "eth_getTransactionReceipt":{"transactionHash":txid,"blockHash":block,"blockNumber":"0x10","status":"0x1"},
            "eth_getBlockByNumber":{"hash":block,"transactions":[txid]},
        }
        rpc = lambda method, params: values[method]
        self.assertEqual(verify_evm(checkpoint, txid, 31337, signer, 12, rpc)["confirmations"], 17)
        with self.assertRaisesRegex(RuleError, "too few"):
            verify_evm(checkpoint, txid, 31337, signer, 18, rpc)
        values["eth_getBlockByNumber"]["hash"] = "0x"+"4"*64
        with self.assertRaisesRegex(RuleError, "canonical"):
            verify_evm(checkpoint, txid, 31337, signer, 12, rpc)

    def test_browser_session_api_and_csrf(self):
        with TestClient(create_app(self.store.path), base_url="http://localhost") as client:
            self.assertEqual(client.get("/api/batches").status_code, 401)
            user = client.post("/api/login", json={"username": PANEL[0], "password": DEMO_PASSWORD})
            self.assertEqual(user.status_code, 200)
            self.assertIn("HttpOnly", user.headers["set-cookie"])
            payload = {"candidate":"LC-018", "reason":"Documented internal ranking"}
            endpoint = "/api/batches/B1/ballot"
            self.assertEqual(client.post(endpoint, json=payload).status_code, 403)
            csrf = {"X-CredReview-CSRF": user.json()["csrf"]}
            self.assertEqual(client.post(endpoint, json=payload, headers=csrf).status_code, 200)
            self.assertEqual(client.get("/api/audit/checkpoint").status_code, 403)
            self.assertEqual(client.post("/api/logout", json={}, headers=csrf).status_code, 200)
            self.assertEqual(client.get("/api/me").status_code, 401)

    def test_challenge_requires_third_auditor(self):
        self.tally()
        first = self.authorise()
        self.store.challenge("audit2", "B1", {"authorisation": first["seq"],
                          "reason": "New verified income evidence", "reference": "INCOME-1"})
        with self.assertRaisesRegex(RuleError, "third auditor"):
            self.authorise("audit2")
        self.store.add_user("admin", "audit3", "auditor", DEMO_PASSWORD)
        second = self.authorise("audit3", "LC-012", "uphold")
        clear(self.store, "B1")
        self.assertEqual(self.register(second["seq"])["payload"]["candidate"], "LC-012")

    @staticmethod
    def chain_events():
        def ev(seq, kind, payload=None, actor="audit1"):
            return {"seq": seq, "type": kind, "batch": "X1", "actor": actor, "payload": payload or {}}
        opened = ev(1, "batch_opened", {"reviewers": ["reviewer1", "reviewer2", "reviewer3"]})
        ballots = [ev(2, "ballot", {"candidate": "LC-018"}, "reviewer1"),
                   ev(3, "ballot", {"candidate": "LC-018"}, "reviewer2"),
                   ev(4, "ballot", {"candidate": "LC-012"}, "reviewer3")]
        tallied = ev(5, "tallied", {"proposed": "LC-018"})
        approved = ev(6, "authorised", {"action": "uphold", "candidate": "LC-018"}, "audit1")
        return opened, ballots, tallied, approved

    def test_transition_rejects_duplicate_authorisation(self):
        opened, ballots, tallied, approved = self.chain_events()
        twice = {"seq": 7, "type": "authorised", "batch": "X1", "actor": "audit2",
                 "payload": {"action": "uphold", "candidate": "LC-018"}}
        with self.assertRaisesRegex(RuleError, "Invalid event chain"):
            validate_transitions([opened, *ballots, tallied, approved, twice])

    def test_transition_rejects_orphan_and_mismatched_release(self):
        opened, ballots, tallied, approved = self.chain_events()
        orphan = {"seq": 6, "type": "released", "batch": "X1", "actor": "analyst",
                  "payload": {"authorisation": 6, "candidate": "LC-018"}}
        with self.assertRaisesRegex(RuleError, "Invalid event chain"):
            validate_transitions([opened, *ballots, tallied, orphan])
        wrong = {"seq": 7, "type": "released", "batch": "X1", "actor": "analyst",
                 "payload": {"authorisation": 99, "candidate": "LC-018"}}
        with self.assertRaisesRegex(RuleError, "Invalid event chain"):
            validate_transitions([opened, *ballots, tallied, approved, wrong])
        valid = {"seq": 7, "type": "released", "batch": "X1", "actor": "analyst",
                 "payload": {"authorisation": 6, "candidate": "LC-018"}}
        validate_transitions([opened, *ballots, tallied, approved, valid])

    def test_transition_rejects_events_after_cancellation(self):
        opened, ballots, tallied, approved = self.chain_events()
        cancelled = {"seq": 5, "type": "cancelled", "batch": "X1", "actor": "analyst",
                     "payload": {"reason": "An affected case has been removed"}}
        with self.assertRaisesRegex(RuleError, "Invalid event chain"):
            validate_transitions([opened, *ballots, cancelled, tallied])
        with self.assertRaisesRegex(RuleError, "Invalid event chain"):
            validate_transitions([opened, *ballots, tallied, approved, cancelled, approved])

    def test_open_batch_response_hides_scope_token(self):
        with TestClient(create_app(self.store.path), base_url="http://localhost") as client:
            login = client.post("/api/login", json={"username": "analyst", "password": DEMO_PASSWORD})
            self.assertEqual(login.status_code, 200)
            csrf = {"X-CredReview-CSRF": login.json()["csrf"]}
            response = client.post("/api/batches", json=training_batch("B9", "Hidden scope"), headers=csrf)
            self.assertEqual(response.status_code, 200)
            self.assertNotIn("scope_token", response.json()["payload"])

    def test_login_is_rate_limited_per_account(self):
        with TestClient(create_app(self.store.path), base_url="http://localhost") as client:
            for _ in range(10):
                attempt = client.post("/api/login", json={"username": PANEL[0], "password": "wrong-password-1"})
                self.assertEqual(attempt.status_code, 401)
            blocked = client.post("/api/login", json={"username": PANEL[0], "password": DEMO_PASSWORD})
            self.assertEqual(blocked.status_code, 429)
            other = client.post("/api/login", json={"username": PANEL[1], "password": DEMO_PASSWORD})
            self.assertEqual(other.status_code, 200)

    def test_password_reset_is_traced_and_keeps_the_chain_valid(self):
        # TRS-004: every administrator password reset leaves a ledger event that
        # names who reset whom, and the global event must stay compatible with
        # chain verification (it carries no batch and is not a batch event).
        with self.assertRaisesRegex(RuleError, "unavailable"):
            self.store.reset_password("analyst", PANEL[1], "a-brand-new-password-1")
        self.store.reset_password("admin", PANEL[0], "a-brand-new-password-1")
        with self.store.tx() as db:
            events = self.store.events(db)
        resets = [event for event in events if event["type"] == "password_reset"]
        self.assertEqual(len(resets), 1)
        self.assertEqual(resets[0]["actor"], "admin")
        self.assertEqual(resets[0]["payload"], {"username": PANEL[0]})
        self.assertIsNone(resets[0]["batch"])
        self.tally()
        self.register(self.authorise()["seq"])
        bundle = self.store.export("audit1")
        self.assertEqual(verify_bundle(bundle)["seq"], len(bundle["events"]))
        validate_transitions(bundle["events"])

    # --- COR2-001: legacy weight snapshots must stay replayable -------------

    def append_snapshot_batch(self, batch_id, weights, formula=None):
        """Append a batch_opened event with hand-written weights (replay fixtures)."""
        data = training_batch(batch_id, "Snapshot fixture")
        payload = {"title": data["title"], "policy": data["policy"], "domain": data["domain"],
                   "reviewers": data["reviewers"], "mode": data["mode"], "currency": data["currency"],
                   "candidates": data["candidates"], "baseline": ["LC-018"],
                   "budget_minor": data["budget_minor"], "data_class": data["data_class"],
                   "weights": weights, "method": "slot-1-v2", "scope_token": secrets.token_hex(32)}
        if formula is not None:
            payload["weight_formula"] = formula
        with self.store.tx(write=True) as db:
            self.store.append(db, "analyst", "batch_opened", batch_id, payload)

    def test_replay_respects_weight_formula_for_old_and_new_snapshots(self):
        self.tally()
        self.register(self.authorise()["seq"])
        self.store.assess("audit2", "B1", {"reviewer": PANEL[0], "finding": "indeterminate",
                          "reason": "The evidence is insufficient for a finding",
                          "reference": "FIND-1"})
        with self.store.tx() as db:
            history = self.store.history(db)
        legacy = {name: reliability_legacy(history, "working-capital", name, "synthetic")
                  for name in PANEL[:3]}
        previous = {name: reliability(history, "working-capital", name, "synthetic",
                                      formula=ZERO_SCORED_WEIGHT_FORMULA) for name in PANEL[:3]}
        current = {name: reliability(history, "working-capital", name, "synthetic")
                   for name in PANEL[:3]}
        self.assertEqual((legacy[PANEL[0]]["n"], legacy[PANEL[0]]["weight"]), (0, "1"))
        self.assertEqual((previous[PANEL[0]]["n"], previous[PANEL[0]]["weight"]), (1, "35/36"))
        self.assertEqual((current[PANEL[0]]["n"], current[PANEL[0]]["weight"]), (0, "1"))
        self.append_snapshot_batch("OLD", legacy)
        self.append_snapshot_batch("OLD-ZERO", previous)
        self.append_snapshot_batch("V2", previous, ZERO_SCORED_WEIGHT_FORMULA)
        self.append_snapshot_batch("V3", current, WEIGHT_FORMULA)
        self.append_snapshot_batch("V3-TAMPER", previous, WEIGHT_FORMULA)
        self.append_snapshot_batch("V2-TAMPER", current, ZERO_SCORED_WEIGHT_FORMULA)
        self.append_snapshot_batch("UNKNOWN", current, "unknown-formula")
        for case in ("OLD", "OLD-ZERO", "V2", "V3", "V3-TAMPER", "V2-TAMPER", "UNKNOWN"):
            self.store.cancel("analyst", case, {"reason": "Close the replay fixture"})
        bundle = self.store.export("audit1")
        for case, count in (("OLD", 0), ("OLD-ZERO", 1), ("V2", 1), ("V3", 0)):
            with self.subTest(case=case):
                result = replay_batch(bundle, case)
                self.assertTrue(result["opening_weights_recalculated"])
                self.assertEqual(result["state"]["weights"][PANEL[0]]["n"], count)
        for case in ("V3-TAMPER", "V2-TAMPER"):
            with self.subTest(case=case), self.assertRaisesRegex(RuleError, "Recorded weights"):
                replay_batch(bundle, case)
        with self.assertRaisesRegex(RuleError, "Unknown opening weight formula"):
            replay_batch(bundle, "UNKNOWN")

    # --- COR2-002/SEC2-003: orphan integrity references --------------------

    def test_orphan_integrity_event_is_rejected_on_verify_and_business_paths(self):
        self.tally()
        self.register(self.authorise()["seq"])
        with self.store.tx(write=True) as db:
            self.store.append(db, "audit1", "integrity_confirmed", None, {
                "reviewer": PANEL[0], "domain": "working-capital", "data_class": None,
                "reason": "Orphaned confirmation record", "reference": "ORPHAN-1",
                "proposal": 999})
        with self.assertRaisesRegex(RuleError, "missing proposal"):
            self.store.migration_status("analyst")
        with self.assertRaisesRegex(RuleError, "missing proposal"):
            self.store.open_batch("analyst", training_batch("B9", "Blocked by corruption"))
        with self.assertRaisesRegex(RuleError, "missing proposal"):
            verify_bundle(self.store.export("audit1"))

    # --- COR2-003/004: adversarial chains in the transition validator -------

    @staticmethod
    def released_chain():
        def ev(seq, kind, payload=None, actor="audit1"):
            return {"seq": seq, "type": kind, "batch": "X1", "actor": actor, "payload": payload or {}}
        opened = ev(1, "batch_opened", {"reviewers": ["reviewer1", "reviewer2", "reviewer3"]})
        ballots = [ev(2, "ballot", {"candidate": "LC-018"}, "reviewer1"),
                   ev(3, "ballot", {"candidate": "LC-018"}, "reviewer2"),
                   ev(4, "ballot", {"candidate": "LC-012"}, "reviewer3")]
        tallied = ev(5, "tallied", {"proposed": "LC-018"})
        approved = ev(6, "authorised", {"action": "uphold", "candidate": "LC-018"}, "audit1")
        released = ev(7, "released", {"authorisation": 6, "candidate": "LC-018"}, "analyst")
        return [opened, *ballots, tallied, approved, released]

    def test_transition_counts_only_latest_substantive_ballots(self):
        # COR2-003①: changing a substantive ballot into a recusal must remove
        # its quorum credit instead of counting both events.
        def ev(seq, kind, payload=None, actor="audit1"):
            return {"seq": seq, "type": kind, "batch": "X1", "actor": actor, "payload": payload or {}}
        opened = ev(1, "batch_opened", {"reviewers": ["reviewer1", "reviewer2", "reviewer3"]})
        changed_to_recusal = [opened,
                              ev(2, "ballot", {"candidate": "LC-018"}, "reviewer1"),
                              ev(3, "ballot", {"candidate": None}, "reviewer1"),
                              ev(4, "ballot", {"candidate": "LC-018"}, "reviewer2"),
                              ev(5, "ballot", {"candidate": None}, "reviewer3"),
                              ev(6, "tallied", {"proposed": "LC-018"})]
        with self.assertRaisesRegex(RuleError, "Invalid event chain"):
            validate_transitions(changed_to_recusal)
        validate_transitions([opened,
                              ev(2, "ballot", {"candidate": "LC-018"}, "reviewer1"),
                              ev(3, "ballot", {"candidate": "LC-018"}, "reviewer2"),
                              ev(4, "ballot", {"candidate": None}, "reviewer3"),
                              ev(5, "tallied", {"proposed": "LC-018"})])

    def test_transition_rejects_direct_reassessment(self):
        # COR2-003②: a changed finding must pass through another assessor's
        # proposal; assessed → assessed is not writable and must not verify.
        chain = self.released_chain() + [
            {"seq": 8, "type": "assessed", "batch": "X1", "actor": "audit2",
             "payload": {"reviewer": "reviewer1", "finding": "supported"}},
            {"seq": 9, "type": "assessed", "batch": "X1", "actor": "audit3",
             "payload": {"reviewer": "reviewer1", "finding": "material_error"}}]
        with self.assertRaisesRegex(RuleError, "Invalid event chain"):
            validate_transitions(chain)

    def test_transition_rejects_dismissal_without_pending_proposal(self):
        # COR2-003③: a dismissal must resolve an actual pending revision.
        chain = self.released_chain() + [
            {"seq": 8, "type": "assessment_dismissed", "batch": "X1", "actor": "audit2",
             "payload": {"reviewer": "reviewer1", "proposal": 99}}]
        with self.assertRaisesRegex(RuleError, "Invalid event chain"):
            validate_transitions(chain)

    def test_transition_rejects_self_confirmed_revision(self):
        # COR2-003④: the proposer of a revision may not confirm it.
        def revision(confirmer):
            return self.released_chain() + [
                {"seq": 8, "type": "assessed", "batch": "X1", "actor": "audit2",
                 "payload": {"reviewer": "reviewer1", "finding": "supported"}},
                {"seq": 9, "type": "assessment_proposed", "batch": "X1", "actor": "audit3",
                 "payload": {"reviewer": "reviewer1", "finding": "material_error"}},
                {"seq": 10, "type": "assessed", "batch": "X1", "actor": confirmer,
                 "payload": {"reviewer": "reviewer1", "finding": "material_error", "proposal": 9}}]
        with self.assertRaisesRegex(RuleError, "Invalid event chain"):
            validate_transitions(revision("audit3"))
        validate_transitions(revision("audit2"))

    def test_transition_rejects_authorisation_policy_violations(self):
        # COR2-004: action and candidate must satisfy the write-path require
        # rules against the tallied recommendation.
        opened, ballots, tallied, approved = self.chain_events()
        violations = [{"action": "uphold", "candidate": "LC-012"},
                      {"action": "correct", "candidate": "LC-018"},
                      {"action": "withhold", "candidate": "LC-018"},
                      {"action": "approve", "candidate": "LC-018"}]
        for payload in violations:
            event = {"seq": 6, "type": "authorised", "batch": "X1", "actor": "audit1",
                     "payload": payload}
            with self.assertRaisesRegex(RuleError, "Invalid event chain"):
                validate_transitions([opened, *ballots, tallied, event])
        validate_transitions([opened, *ballots, tallied, approved])
        withhold = {"seq": 6, "type": "authorised", "batch": "X1", "actor": "audit1",
                    "payload": {"action": "withhold", "candidate": None}}
        validate_transitions([opened, *ballots, tallied, withhold])

    # --- COR2-006 / -001 / 2 -------------------------------------------

    def test_set_active_checks_role_before_self_reference(self):
        # COR2-006: a non-administrator must receive 403, not the 400-level
        # self-change message.
        with self.assertRaises(RuleError) as caught:
            self.store.set_active("analyst", "analyst", False)
        self.assertEqual(caught.exception.status, 403)
        with self.assertRaisesRegex(RuleError, "own account"):
            self.store.set_active("admin", "admin", False)

    def test_reauthorised_case_clears_challenge_projection(self):
        # -001: the retires challenge must leave the projection while the
        # challenge event stays in the exported evidence.
        self.tally()
        first = self.authorise()
        self.store.challenge("analyst", "B1", {"authorisation": first["seq"],
                          "reason": "New verified income evidence", "reference": "INCOME-1"})
        second = self.authorise("audit2", "LC-012", "uphold")
        clear(self.store, "B1")
        self.register(second["seq"])
        self.assertIsNone(self.store.batch("audit2", "B1").get("challenge"))
        events = self.store.export("audit2")["events"]
        self.assertTrue(any(event["type"] == "challenge" for event in events))

    def test_cli_replay_requires_checkpoint_or_allow_prefix(self):
        # 2: replay/verify-case mirror the verify guard: without an external
        # checkpoint they exit non-zero unless --allow-prefix is given.
        from credreview.__main__ import cli
        self.tally()
        self.register(self.authorise()["seq"])
        bundle_path = self.path / "bundle.json"
        bundle_path.write_text(json.dumps(self.store.export("audit1")), encoding="utf-8")
        out = self.path / "replay.json"
        argv = ["credreview", "replay", str(bundle_path), "B1", "--out", str(out)]
        with mock.patch("sys.argv", argv):
            self.assertEqual(cli(), 1)
        self.assertFalse(out.exists())
        with mock.patch("sys.argv", [*argv, "--allow-prefix"]):
            self.assertEqual(cli(), 0)
        self.assertEqual(json.loads(out.read_text(encoding="utf-8"))["verification"],
                         "internal_chain_only")

    def test_cli_demo_writes_utf8_regardless_of_console_codepage(self):
        # Windows runners default to a legacy codepage (e.g. cp1252) when the
        # process output is captured; printing the Chinese training notice then
        # raised UnicodeEncodeError and aborted `demo`/`serve` startup. The CLI
        # must reconfigure its streams so training output is always UTF-8.
        db = self.path / "codepage-demo.sqlite3"
        env = {**os.environ, "PYTHONIOENCODING": "cp1252"}
        completed = subprocess.run(
            [sys.executable, "-m", "credreview", "--db", str(db), "demo"],
            capture_output=True, env=env, cwd=Path(__file__).resolve().parents[1])
        self.assertEqual(completed.returncode, 0,
                         completed.stderr.decode("utf-8", "replace"))
        self.assertIn("training only", completed.stdout.decode("utf-8"))

    def test_cookie_secure_is_deployment_level_not_host_header(self):
        # SEC2-002: a reverse proxy that forwards an arbitrary Host must not be
        # able to downgrade the cookie; only the deployment setting decides.
        body = {"username": PANEL[0], "password": DEMO_PASSWORD}
        with TestClient(create_app(self.store.path, allowed_hosts=["localhost", "pilot.example.internal"]),
                        base_url="http://pilot.example.internal") as client:
            login = client.post("/api/login", json=body)
            self.assertEqual(login.status_code, 200)
            self.assertNotIn("Secure", login.headers["set-cookie"])
        with TestClient(create_app(self.store.path, True), base_url="http://localhost") as client:
            login = client.post("/api/login", json=body)
            self.assertEqual(login.status_code, 200)
            self.assertIn("Secure", login.headers["set-cookie"])


if __name__ == "__main__":
    unittest.main()
