# SPDX-License-Identifier: MIT
"""The custody policy changes only prospective interpretation."""
import json
import unittest
from pathlib import Path

from credreview.core import RuleError, verify_bundle
from credreview.oversight import check_addition, check_snapshot, preflight
from credreview.rules_en import conflict_state


class CustodyTests(unittest.TestCase):
    def test_opposite_custody_duties_are_ambiguous_in_both_orders(self):
        for forbidden, other, imperative in (("filed", "retained", "Keep"),
                                             ("retained", "filed", "Archive")):
            deny = f"Invoices must not be {forbidden}."
            for duty in [f"Invoices must be {other}.", f"{imperative} invoices."]:
                for a, b in ((deny, duty), (duty, deny)):
                    with self.subTest(a=a, b=b):
                        self.assertEqual(conflict_state(a, b), "unknown")
                        with self.assertRaises(RuleError) as exc:
                            check_addition(a, [{"id": 4, "clause": b}])
                        self.assertEqual(exc.exception.status, 409)

    def test_boundaries_and_compatible_actions(self):
        deny = "Invoices below CNY 10.01 must not be filed."
        for duty in ["Invoices at least CNY 10.01 must be retained.",
                     "Retain invoices at least CNY 10.01.", "Verify invoices.",
                     "Receipts must be retained.", "Invoices must not be retained."]:
            self.assertEqual(conflict_state(deny, duty), "compatible", duty)
        self.assertEqual(conflict_state(deny, "Invoices at most CNY 10.00 must be retained."), "unknown")
        self.assertEqual(conflict_state(deny, "Invoices must be filed."), "conflict")

    def test_qualifiers_and_modal_verbs(self):
        self.assertEqual(conflict_state("Foreign invoices must not be filed.",
                                        "Domestic invoices must be retained."), "compatible")
        self.assertEqual(conflict_state("Invoices may be filed.",
                                        "Invoices must not be retained."), "unknown")
        self.assertEqual(conflict_state("Invoices need not be filed.",
                                        "Invoices must be retained."), "unknown")
        self.assertEqual(conflict_state("Invoices must be filed.",
                                        "Invoices must be retained."), "compatible")

    def test_protocol11_still_replays_but_requires_repair(self):
        data = json.loads((Path(__file__).parents[1] / "reproduction/custody-v11.json").read_text(encoding="utf8"))
        self.assertEqual(verify_bundle(data)["seq"], 46)
        scope = preflight(data)["scopes"][0]
        self.assertEqual(scope["unresolved"], [[23, 36]])
        standards = [e["payload"]["standards"] for e in data["events"] if e["type"]=="batch_opened"][-1]
        check_snapshot(standards, protocol=11)
        with self.assertRaises(RuleError):
            check_snapshot(standards)

    def test_unrecognized_english_protocol_is_rejected(self):
        with self.assertRaises(RuleError):
            conflict_state("File receipts.", "File invoices.", protocol=15)
