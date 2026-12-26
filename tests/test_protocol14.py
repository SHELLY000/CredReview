# SPDX-License-Identifier: MIT
"""Protocol 14 review and interoperability with archived protocol 13 notices."""
import json
from pathlib import Path
import unittest

from fastapi.testclient import TestClient
import test_governance as g
from credreview.core import RuleError, verify_bundle
from credreview.governance import repairable
from credreview.rules_en import VERBS, reading, needs_split
from credreview.oversight import check_snapshot, preflight
from credreview.web import create_app

CASES = (
    "File documents & immediately verify invoices.",
    "File documents, promptly verify invoices.",
    "File documents before you verify invoices.",
    "File documents plus verify invoices.",
)
FIXTURES = Path(__file__).resolve().parents[1] / "reproduction" / "protocol13"


class Protocol14(unittest.TestCase):
    def test_archived_notices_replay_without_reuse(self):
        for i, text in enumerate(CASES, 1):
            with self.subTest(case=i):
                data = json.loads((FIXTURES / f"U{i:02}.json").read_bytes())
                self.assertEqual(verify_bundle(data)["seq"], 46)
                opening = data["events"][39]["payload"]
                self.assertEqual(opening["public_review"], 13)
                self.assertEqual(opening["standards"][1]["clause"], text)
                check_snapshot(opening["standards"], protocol=13)
                report = preflight(data)["scopes"][0]
                self.assertEqual(report["revision_required"], [36])
                self.assertEqual(report["split_required"], [36])
                self.assertTrue(repairable(text))
                with self.assertRaisesRegex(RuleError, "Split"):
                    check_snapshot(opening["standards"])

    def test_modifiers_and_connectors(self):
        for link in (" & immediately ", ", promptly ", " plus ", " before you ",
                     " once ready, carefully ", " after you ", " / independently ",
                     " : in addition, ", " — now ", " to ", " (please promptly "):
            for verb in VERBS.split("|"):
                with self.subTest(link=link, verb=verb):
                    self.assertTrue(needs_split(f"File documents{link}{verb.upper()} invoices."))

    def test_qualifiers_and_lists(self):
        for phrase in ("File documents, invoices.", "File receipts & contracts.",
                       "File documents before the deadline.", "Retain the buyer confirmation record.",
                       "Verify documents after receipt.", "File documents promptly."):
            self.assertEqual(reading(phrase)["kind"], "procedure")
            self.assertEqual(reading(phrase), reading(phrase, protocol=13))

    def test_preview_and_direct_publication_agree(self):
        g.Revisions.setUpClass()
        self.addCleanup(g.Revisions.tearDownClass)
        c = g.Revisions("test_notice_policy_limit")
        c.setUp()
        draft, _ = c.pending_rule()
        with TestClient(create_app(c.db.path), base_url="http://localhost") as api:
            user = api.post("/api/login", json={"username":"analyst","password":g.DEMO_PASSWORD})
            headers = {"X-CredReview-CSRF":user.json()["csrf"]}
            before = c.db.export("audit1")
            for text in CASES:
                r = api.post("/api/rules/preview", headers=headers, json={"clause":text})
                self.assertEqual(r.status_code,409)
                self.assertIn("Split",r.json()["error"])
                with self.assertRaisesRegex(RuleError, "Split"):
                    c.db.publish_rule("analyst","A",dict(draft,clause=text,review_protocol=13))
                self.assertEqual(before,c.db.export("audit1"))
            event = c.db.publish_rule("analyst","A",draft)
            self.assertEqual(event["payload"]["review_protocol"],14)

    def test_mixed_version_repair(self):
        bundle=json.loads((FIXTURES/"repaired.json").read_bytes())
        original=bundle["events"][:39]
        before=dict(bundle, events=original)
        self.assertEqual(preflight(before)["scopes"][0]["split_required"], [36])
        self.assertEqual(verify_bundle(bundle)["seq"],52)
        self.assertEqual(bundle["events"][45]["payload"]["public_review"],14)
        self.assertEqual(preflight(bundle)["scopes"][0]["revision_required"],[])
        self.assertEqual(len({e["actor"] for e in bundle["events"][39:45] if e["type"]=="rule_opinion"}),2)
