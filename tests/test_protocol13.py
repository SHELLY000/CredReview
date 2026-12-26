# SPDX-License-Identifier: MIT
"""Historical English rules remain readable. Reuse requires current review."""
import json
from pathlib import Path
import unittest
from credreview.core import RuleError, verify_bundle
from credreview.observations import batch_zone
from credreview.oversight import preflight, check_snapshot
from credreview.rules_en import reading, needs_split, VERBS


class PublicationTests(unittest.TestCase):
    def test_archives_preflight_and_opening(self):
        root = Path(__file__).resolve().parents[1] / "reproduction/protocol12"
        for key in ("T04", "T05", "T06"):
            bundle = json.loads((root / (key + ".json")).read_text(encoding="utf8"))
            self.assertEqual(verify_bundle(bundle)["seq"], 46)
            report = preflight(bundle)["scopes"][0]
            self.assertEqual(report["unresolved"], [[23, 36]])
            self.assertEqual(report["split_required"], [36])
            self.assertEqual(report["revision_required"], [36])
            opening = bundle["events"][39]["payload"]
            self.assertEqual(batch_zone(opening), "UTC")
            check_snapshot(opening["standards"], protocol=12)
            with self.assertRaisesRegex(RuleError, "Split"):
                check_snapshot(opening["standards"])

    def test_separator_and_verb_matrix(self):
        for separator in (" & ", "/", ": ", ",", " + ", " — ", " (", " - "):
            for verb in VERBS.split("|"):
                text = f"File documents{separator}{verb.upper()} invoices."
                with self.subTest(text=text):
                    self.assertTrue(needs_split(text))
        for clause in ("File documents, invoices.", "File documents / invoices.",
                       "Verify invoices: buyer copy.", "File receipts & contracts."):
            self.assertEqual(reading(clause)["kind"], "procedure")
        self.assertTrue(needs_split("Every analyst must file documents & verify invoices."))
        self.assertTrue(needs_split("File documents: please verify invoices."))

    def test_missing_or_conflicting_zone(self):
        for zone in (None, [], "local"):
            with self.assertRaises(RuleError):
                batch_zone({"public_review":13, "observation_zone":zone})

    def test_mixed_policy_repair_and_lineage(self):
        from credreview.governance import policy_index, policy_check, repairable
        from credreview.core import project
        file = Path(__file__).resolve().parents[1] / "reproduction/protocol12/repaired.json"
        bundle = json.loads(file.read_text(encoding="utf8"))
        events = bundle["events"]
        before = dict(bundle, events=events[:39])
        self.assertEqual(preflight(before)["scopes"][0]["split_required"], [36])
        self.assertEqual(verify_bundle(bundle)["seq"], 52)
        self.assertEqual(preflight(bundle)["scopes"][0]["split_required"], [])
        self.assertEqual(events[39]["payload"]["repair_source"], "RANK-v3")
        self.assertEqual(events[45]["payload"]["policy_revision"]["previous"], "RANK-v3")
        actors = [e["actor"] for e in events[39:45] if e["type"] == "rule_opinion"]
        self.assertEqual(len(set(actors)), 2)
        self.assertFalse(repairable("File documents, invoices."))
        state = project([e for e in before["events"] if e["batch"] == "B"])
        index = policy_index(before["events"])
        for bad in (None, "RANK-v2", "RANK-v4"):
            with self.assertRaises(RuleError):
                policy_check(index, state, "RANK-v4", bad)
        policy_check(index, state, "RANK-v4", "RANK-v3")
        with self.assertRaises(RuleError):
            policy_check(policy_index(events), state, "RANK-v5", "RANK-v3")
