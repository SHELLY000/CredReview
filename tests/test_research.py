# SPDX-License-Identifier: MIT
"""Deterministic golden checks for the research pipeline (TRS-007).

`credreview.research` is exercised unmodified; only the module-level scenario
table is narrowed inside the tests so a run stays small (four-member panel) and
fast. The frozen count fields were captured from a deterministic run and pin
the simulator and the paired projection against silent drift.
"""
import random
import unittest
from unittest import mock

from credreview import research

FOUR_MEMBER = {"stable_four": research.SCENARIOS["stable_four"]}

# Golden rows for seeds 0-1 of the four-member stable scenario (three arms).
GOLDEN_SEED_ROWS = [
    {"scenario": "stable_four", "seed": 0, "arm": "fixed", "cases": 320,
     "right": 243, "resolved": 255, "unresolved": 65, "ties_in_proposal": 65,
     "supported_exception_missed": 8, "supported_exception_cases": 120,
     "supported_exception_preserved": 90, "unsupported_priority": 4,
     "incorrect_priority_proposed": 4, "incorrect_priority_corrected": 0,
     "changed_by_review": 0, "verified_cases": 259},
    {"scenario": "stable_four", "seed": 0, "arm": "fixed_review", "cases": 320,
     "right": 292, "resolved": 294, "unresolved": 26, "ties_in_proposal": 65,
     "supported_exception_missed": 2, "supported_exception_cases": 120,
     "supported_exception_preserved": 107, "unsupported_priority": 0,
     "incorrect_priority_proposed": 4, "incorrect_priority_corrected": 4,
     "changed_by_review": 49, "verified_cases": 259},
    {"scenario": "stable_four", "seed": 0, "arm": "adaptive_review", "cases": 320,
     "right": 314, "resolved": 320, "unresolved": 0, "ties_in_proposal": 0,
     "supported_exception_missed": 3, "supported_exception_cases": 120,
     "supported_exception_preserved": 117, "unsupported_priority": 3,
     "incorrect_priority_proposed": 10, "incorrect_priority_corrected": 7,
     "changed_by_review": 14, "verified_cases": 259},
    {"scenario": "stable_four", "seed": 1, "arm": "fixed", "cases": 320,
     "right": 233, "resolved": 241, "unresolved": 79, "ties_in_proposal": 79,
     "supported_exception_missed": 4, "supported_exception_cases": 108,
     "supported_exception_preserved": 78, "unsupported_priority": 4,
     "incorrect_priority_proposed": 4, "incorrect_priority_corrected": 0,
     "changed_by_review": 0, "verified_cases": 253},
    {"scenario": "stable_four", "seed": 1, "arm": "fixed_review", "cases": 320,
     "right": 286, "resolved": 287, "unresolved": 33, "ties_in_proposal": 79,
     "supported_exception_missed": 0, "supported_exception_cases": 108,
     "supported_exception_preserved": 98, "unsupported_priority": 1,
     "incorrect_priority_proposed": 4, "incorrect_priority_corrected": 3,
     "changed_by_review": 53, "verified_cases": 253},
    {"scenario": "stable_four", "seed": 1, "arm": "adaptive_review", "cases": 320,
     "right": 311, "resolved": 318, "unresolved": 2, "ties_in_proposal": 3,
     "supported_exception_missed": 0, "supported_exception_cases": 108,
     "supported_exception_preserved": 108, "unsupported_priority": 7,
     "incorrect_priority_proposed": 13, "incorrect_priority_corrected": 6,
     "changed_by_review": 15, "verified_cases": 253},
]

GOLDEN_PAIRED_STABLE_FOUR = {
    "paired_transition_counts": {"A:unresolved->A": 174, "A:unresolved->B": 34,
                                 "B:unresolved->A": 20, "B:unresolved->B": 118},
    "per_seed_delta_ranges": {
        "unresolved": {"min": -36, "max": -20,
                       "by_seed": [-26, -31, -29, -32, -32, -34, -28, -30, -20, -22, -26, -36]},
        "supported_exception_preserved": {"min": 5, "max": 14,
                                          "by_seed": [10, 10, 12, 9, 14, 9, 10, 12, 5, 8, 8, 11]},
        "supported_exception_missed": {"min": 0, "max": 5,
                                       "by_seed": [1, 0, 3, 1, 5, 2, 2, 2, 1, 1, 1, 1]},
        "unsupported_priority": {"min": 1, "max": 6,
                                 "by_seed": [3, 6, 3, 2, 1, 3, 3, 1, 2, 2, 4, 4]},
    },
}

# TRS-002 /  12: golden paired projection for the non-common-mode review
# error scenario. Unlike imperfect_four's common-mode pairs (only
# unresolved->* transitions), the independent per-arm errors produce genuine
# decided-to-decided disagreements: 589 of them across seeds 0-11.
GOLDEN_PAIRED_INDEPENDENT_REVIEW_ERROR = {
    "paired_transition_counts": {"A:A->B": 185, "A:B->A": 191,
                                 "A:unresolved->A": 174, "A:unresolved->B": 34,
                                 "B:A->B": 102, "B:B->A": 111,
                                 "B:unresolved->A": 20, "B:unresolved->B": 118},
}


class SimulationGoldenTests(unittest.TestCase):
    """Small fixed-slice golden assertions over simulate() and paired_analysis()."""

    @classmethod
    def setUpClass(cls):
        # Four-member panels ("stable_four" and the M02 sensitivity), seeds 0-11
        # frozen by the fixed RNG seeds inside simulate().
        scenarios = {name: research.SCENARIOS[name]
                     for name in ("stable_four", "imperfect_four")}
        with mock.patch.object(research, "SCENARIOS", scenarios):
            cls.seed_rows, cls.decisions = research.simulate()
            cls.paired = research.paired_analysis(cls.seed_rows, cls.decisions)

    def test_simulate_shape(self):
        self.assertEqual(len(self.seed_rows), 72)
        self.assertEqual(len(self.decisions), 23040)

    def test_simulate_key_counts_for_seeds_0_and_1(self):
        expected = {(row["seed"], row["arm"]): row for row in GOLDEN_SEED_ROWS}
        for row in self.seed_rows:
            key = (row["seed"], row["arm"])
            if row["scenario"] == "stable_four" and key in expected:
                self.assertEqual(row, expected[key])
        found = {(row["seed"], row["arm"]) for row in self.seed_rows
                 if row["scenario"] == "stable_four" and (row["seed"], row["arm"]) in expected}
        self.assertEqual(found, set(expected))

    def test_paired_analysis_golden_for_stable_four(self):
        # New rate keys may be present alongside the frozen ones; only the
        # golden keys are compared (，).
        golden = GOLDEN_PAIRED_STABLE_FOUR
        for key, value in golden.items():
            self.assertEqual(self.paired["stable_four"][key], value)

    def test_imperfect_review_error_is_common_mode_in_the_pairs(self):
        # TRS-002: M02 flips both reviewed arms together, so the paired
        # statistics stay structurally identical to stable_four while the
        # marginal arm totals do change. This is not robustness to review error.
        # New rate-delta keys are excluded from the equality ():
        # common-mode errors preserve count deltas but not ratio deltas.
        stable = self.paired["stable_four"]
        imperfect = self.paired["imperfect_four"]
        for key in ("paired_transition_counts", "per_seed_delta_ranges"):
            self.assertEqual(imperfect[key], stable[key])
        stable_rows = {(row["seed"], row["arm"]): row for row in self.seed_rows
                       if row["scenario"] == "stable_four" and row["seed"] == 0}
        imperfect_rows = {(row["seed"], row["arm"]): row for row in self.seed_rows
                          if row["scenario"] == "imperfect_four" and row["seed"] == 0}
        self.assertNotEqual(stable_rows[(0, "fixed_review")]["right"],
                            imperfect_rows[(0, "fixed_review")]["right"])


class IndependentReviewErrorGoldenTests(unittest.TestCase):
    """ 12: independence goldens for the non-common-mode review error arm.

    TRS-002 draws per-arm review errors from separate substreams, so the paired
    projection must contain real decided-to-decided divergences (A:A->B and
    friends) rather than the lockstep unresolved->* pattern of imperfect_four.
    The counts below pin the current deterministic product (589 decided-to-
    decided disagreements over seeds 0-11).
    """

    @classmethod
    def setUpClass(cls):
        scenarios = {"independent_review_error": research.SCENARIOS["independent_review_error"]}
        with mock.patch.object(research, "SCENARIOS", scenarios):
            cls.seed_rows, cls.decisions = research.simulate()
            cls.paired = research.paired_analysis(cls.seed_rows, cls.decisions)

    def test_paired_transition_counts_golden(self):
        counts = self.paired["independent_review_error"]["paired_transition_counts"]
        self.assertEqual(counts, GOLDEN_PAIRED_INDEPENDENT_REVIEW_ERROR["paired_transition_counts"])
        decided = sum(counts[key] for key in ("A:A->B", "A:B->A", "B:A->B", "B:B->A"))
        self.assertEqual(decided, 589)

    def test_pairs_are_not_common_mode(self):
        # The independence structure itself: both arms can be wrong on decided
        # cases in either direction, which common-mode error never produces.
        counts = self.paired["independent_review_error"]["paired_transition_counts"]
        for key in ("A:A->B", "A:B->A", "B:A->B", "B:B->A"):
            self.assertIn(key, counts)
        ranges = self.paired["independent_review_error"]["per_seed_delta_ranges"]
        # Paired deltas move both ways instead of a one-sided common-mode shift.
        self.assertLess(ranges["supported_exception_preserved"]["min"], 0)
        self.assertGreater(ranges["supported_exception_missed"]["max"], 0)


class PairedAnalysisContractTests(unittest.TestCase):
    """Handcrafted two-batch fixture ( 2) pinning the paired projection math."""

    @staticmethod
    def two_batch_fixture():
        rows, decisions = [], []
        for seed in range(12):
            rows.append({"scenario": "stable_four", "seed": seed, "arm": "fixed_review",
                         "cases": 2, "right": 0, "resolved": 0, "unresolved": 2,
                         "ties_in_proposal": 2, "supported_exception_missed": 0,
                         "supported_exception_cases": 1, "supported_exception_preserved": 0,
                         "unsupported_priority": 0, "incorrect_priority_proposed": 0,
                         "incorrect_priority_corrected": 0, "changed_by_review": 0,
                         "verified_cases": 2})
            rows.append({"scenario": "stable_four", "seed": seed, "arm": "adaptive_review",
                         "cases": 2, "right": 2, "resolved": 2, "unresolved": 0,
                         "ties_in_proposal": 0, "supported_exception_missed": 0,
                         "supported_exception_cases": 1, "supported_exception_preserved": 1,
                         "unsupported_priority": 0, "incorrect_priority_proposed": 0,
                         "incorrect_priority_corrected": 0, "changed_by_review": 0,
                         "verified_cases": 2})
            for index, reference in ((0, "A"), (1, "B")):
                decisions.append({"scenario": "stable_four", "seed": seed, "index": index,
                                  "arm": "fixed_review", "reference": reference,
                                  "proposed": None, "final": None})
                decisions.append({"scenario": "stable_four", "seed": seed, "index": index,
                                  "arm": "adaptive_review", "reference": reference,
                                  "proposed": reference, "final": reference})
        return rows, decisions

    def test_two_batch_transition_counts_and_deltas(self):
        rows, decisions = self.two_batch_fixture()
        with mock.patch.object(research, "SCENARIOS", FOUR_MEMBER):
            result = research.paired_analysis(rows, decisions)
        stable = result["stable_four"]
        self.assertEqual(stable["paired_transition_counts"],
                         {"A:unresolved->A": 12, "B:unresolved->B": 12})
        ranges = stable["per_seed_delta_ranges"]
        self.assertEqual(ranges["unresolved"],
                         {"min": -2, "max": -2, "by_seed": [-2] * 12})
        self.assertEqual(ranges["supported_exception_preserved"],
                         {"min": 1, "max": 1, "by_seed": [1] * 12})
        self.assertEqual(ranges["supported_exception_missed"],
                         {"min": 0, "max": 0, "by_seed": [0] * 12})
        self.assertEqual(ranges["unsupported_priority"],
                         {"min": 0, "max": 0, "by_seed": [0] * 12})


class EvaluationNoiseTests(unittest.TestCase):
    """TRS-001: deterministic checks for the assessment-layer confusion."""

    def test_zero_noise_matches_legacy_finding_and_draws_nothing(self):
        rng = random.Random(12345)
        before = rng.getstate()
        for candidate, reference in (("A", "A"), ("A", "B"), ("B", "A"), ("B", "B")):
            legacy = "supported" if candidate == reference else "material_error"
            self.assertEqual(research.evaluation_finding(candidate, reference, 0.0, rng), legacy)
        self.assertEqual(rng.getstate(), before)

    def test_full_noise_flips_every_finding(self):
        rng = random.Random(20261208)
        for candidate, reference in (("A", "A"), ("A", "B"), ("B", "A"), ("B", "B")):
            finding = research.evaluation_finding(candidate, reference, 1.0, rng)
            legacy = "supported" if candidate == reference else "material_error"
            self.assertEqual(finding, "material_error" if legacy == "supported" else "supported")


class TieBreakDeterminismTests(unittest.TestCase):
    """TRS-003: the random_tie arm must be reproducible from its seed."""

    @staticmethod
    def run_tiny(scenarios):
        with mock.patch.object(research, "SCENARIOS", scenarios):
            return research.simulate()

    def test_random_tie_arm_resolves_proposal_ties_deterministically(self):
        scenario = {"stable_four": {**research.SCENARIOS["stable_four"], "random_tie": True}}
        first_rows, first_decisions = self.run_tiny(scenario)
        second_rows, second_decisions = self.run_tiny(scenario)
        self.assertEqual(first_rows, second_rows)
        self.assertEqual(first_decisions, second_decisions)
        tie_rows = [row for row in first_rows if row["arm"] == "random_tie"]
        self.assertEqual(len(tie_rows), research.PER_SEED)
        for row in tie_rows:
            # A deterministic tie-break never leaves a proposal unresolved.
            self.assertEqual(row["ties_in_proposal"], 0)
            self.assertEqual(row["unresolved"], 0)


if __name__ == "__main__":
    unittest.main()
