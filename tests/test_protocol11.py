# SPDX-License-Identifier: MIT
"""Transition tests with archived synthetic ledgers and live transactions."""
import json
import unittest
from pathlib import Path
import test_governance as fixtures
from credreview.core import RuleError, verify_bundle
from credreview.oversight import preflight, check_snapshot
from credreview.rules_en import preview_digest

EVIDENCE = Path(__file__).resolve().parents[1] / "reproduction"


class ProtocolTransition(unittest.TestCase):
    def test_older_notices_are_replayed_before_preflight(self):
        paths = sorted((EVIDENCE / "protocol10").glob("*.json"))
        self.assertEqual(len(paths), 30)
        split = {"S2", "S3", "S4"}
        uncertain = {"D1b","D1c","D2b","D2c","D3b","D3c","D4a","D4b"}
        for path in paths:
            with self.subTest(record=path.stem):
                ledger = json.loads(path.read_text(encoding="utf-8"))
                scope = preflight(ledger)["scopes"][0]
                flagged = path.stem in uncertain | split
                self.assertEqual(scope["unresolved"], [[23,36]] if flagged else [])
                self.assertEqual(scope["split_required"], [36] if path.stem in split else [])
                if len(ledger["events"]) == 46:
                    standards = ledger["events"][39]["payload"]["standards"]
                    if flagged:
                        with self.assertRaises(RuleError) as exc:
                            check_snapshot(standards)
                        self.assertEqual(exc.exception.status, 409)
                    else:
                        check_snapshot(standards)

    def test_previous_browser_ledger(self):
        old = json.loads((EVIDENCE / "history-v0.3.12.json").read_text(encoding="utf-8"))
        self.assertEqual(verify_bundle(old)["seq"], 77)

    def test_mixed_protocol_exports(self):
        for name, expected in (("D1d",53), ("D1b",59), ("S2",59)):
            with self.subTest(case=name):
                path = EVIDENCE / f"transition-{name}.json"
                bundle = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual(verify_bundle(bundle)["seq"], expected)
                openings = [e["payload"]["public_review"] for e in bundle["events"]
                            if e["type"] == "batch_opened"]
                self.assertEqual(openings, [10,10,10,11])
                scope = preflight(bundle)["scopes"][0]
                for key in ("revision_required", "split_required", "unresolved", "conflicts"):
                    self.assertEqual(scope[key], [])

    def test_changed_preview_does_not_append_notice(self):
        fixtures.Revisions.setUpClass()
        self.addCleanup(fixtures.Revisions.tearDownClass)
        case = fixtures.Revisions("test_notice_policy_limit")
        case.setUp()
        data, _ = case.pending_rule()
        before = case.db.export("audit1")
        for stale in ("", preview_digest("Verify invoices.")):
            with self.assertRaises(RuleError) as exc:
                case.db.publish_rule("analyst","A",dict(data,clause_digest=stale))
            self.assertEqual(exc.exception.status, 409)
            self.assertEqual(case.db.export("audit1"), before)
        data["clause_digest"] = preview_digest(data["clause"])
        event = case.db.publish_rule("analyst", "A", data)
        self.assertEqual(event["payload"]["review_protocol"], 13)
        self.assertEqual(verify_bundle(case.db.export("audit1"))["seq"], len(before["events"]) + 1)
