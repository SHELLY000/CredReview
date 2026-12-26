# SPDX-License-Identifier: MIT
"""v0.3.10 regression guards for F49, F50 and F51.

F49: an imperative evidence duty must not be silently treated as compatible.
F50: a comma before a second evidence verb is a second duty and must be split.
F51: the publication digest must bind the published clause to its preview.
"""
import unittest

from credreview.core import RuleError
from credreview.oversight import check_addition
from credreview.rules_en import conflict, conflict_state, reading, unresolved, preview_digest, check_preview


class F49ThreeState(unittest.TestCase):
    def test_opposed_full_sentences_conflict(self):
        self.assertEqual(conflict_state("Documents must not be filed.",
                                        "Documents must be filed."), "conflict")

    def test_imperative_is_unknown_not_compatible(self):
        self.assertEqual(conflict_state("Documents must not be filed.",
                                        "File documents."), "unknown")
        self.assertTrue(unresolved("Documents must not be filed.", "File documents."))

    def test_boolean_view_still_reports_conflict(self):
        self.assertTrue(conflict("Documents must not be filed.",
                                 "Documents must be filed."))
        self.assertFalse(conflict("Documents must not be filed.", "File documents."))

    def test_identical_clauses_are_compatible(self):
        self.assertEqual(conflict_state("Documents must be filed.",
                                        "Documents must be filed."), "compatible")

    def test_unrelated_evidence_check_stays_compatible(self):
        # A routine evidence check on a different action must not be blocked.
        self.assertEqual(conflict_state(
            "Buyer-confirmed receivables must count.",
            "Verify seasonal receipts for every shortlisted applicant."), "compatible")

    def test_imperative_restating_forbidden_action_is_unknown(self):
        self.assertEqual(conflict_state("Documents must not be filed.",
                                        "Archive documents."), "unknown")

    def test_custody_verbs_restating_forbidden_filing_are_unknown(self):
        # F52: filing and retention share a custody axis. A forbidden filing
        # duty cannot be restated with a different custody verb.
        for verb in ("Keep", "Preserve", "Retain", "Record", "Safeguard", "Photocopy"):
            with self.subTest(verb=verb):
                self.assertEqual(conflict_state("Documents must not be filed.",
                                                verb + " documents."), "unknown")

    def test_custody_axis_does_not_block_allowed_or_other_actions(self):
        self.assertEqual(conflict_state("Documents must be filed.",
                                        "Keep documents."), "compatible")
        self.assertEqual(conflict_state("Receipts must not count.",
                                        "Verify receipts."), "compatible")

    def test_check_addition_blocks_unknown(self):
        active = [{"id": 23, "clause": "Documents must not be filed."}]
        with self.assertRaisesRegex(RuleError, "cannot be compared"):
            check_addition("File documents.", active)
        with self.assertRaisesRegex(RuleError, "conflict"):
            check_addition("Documents must be filed.", active)


class F50Split(unittest.TestCase):
    SECOND_DUTY = (
        "Verify documents, archive invoices.",
        "Verify documents, inspect invoices.",
        "Verify documents, collect invoices.",
        "Verify documents and archive invoices.",
    )

    def test_second_duty_rejected(self):
        for clause in self.SECOND_DUTY:
            with self.subTest(clause=clause), self.assertRaises(RuleError):
                reading(clause)

    def test_plain_noun_list_still_accepted(self):
        reading_result = reading("Verify documents, invoices.")
        self.assertEqual(reading_result["action"], "verify")
        self.assertFalse(reading_result.get("additional"))


class F51Digest(unittest.TestCase):
    def test_digest_binds_clause(self):
        clause = "Domestic receipts must count."
        current = {"clause_digest": preview_digest(clause)}
        check_preview(current, clause)
        with self.assertRaises(RuleError) as exc:
            check_preview(current, "Foreign receipts must count.")
        self.assertEqual(exc.exception.status, 409)


if __name__ == "__main__":
    unittest.main()
