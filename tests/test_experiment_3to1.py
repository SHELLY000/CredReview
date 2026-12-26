# SPDX-License-Identifier: MIT
import tempfile
import unittest
from pathlib import Path

from credreview.audit import replay_batch
from credreview.evidence import read_json
from credreview.experiment_3to1 import BASELINE, EXCEPTION, REVIEWER, run_experiment


class MatchedGovernanceTests(unittest.TestCase):
    def test_matched_vote_intentions_and_follow_on_weights(self):
        expected = (
            ("blocked", 1, 3, BASELINE, None, "1", "3"),
            ("supported", 4, 0, EXCEPTION, "supported", "37/36", "37/12"),
            ("material_error", 4, 0, BASELINE, "material_error", "35/36", "35/12"),
            ("indeterminate", 4, 0, BASELINE, "indeterminate", "1", "3"),
        )
        with tempfile.TemporaryDirectory() as scratch:
            path = Path(scratch)
            result = run_experiment(path)
            self.assertEqual(read_json(path / "summary.json"), result)
            for case, values in zip(result["cases"], expected, strict=True):
                name, accepted, rejected, candidate, finding, weight, adaptive_votes = values
                with self.subTest(case=name):
                    self.assertEqual(case["scenario"], name)
                    self.assertEqual(list(case["intended_ballots"].values()), [EXCEPTION] * 3 + [BASELINE])
                    self.assertEqual(case["accepted_ballots"], accepted)
                    self.assertEqual(case["rejected_ballots"], rejected)
                    self.assertEqual(case["registered_candidate"], candidate)
                    self.assertEqual(case["findings"].get(REVIEWER), finding)
                    self.assertNotIn("assessed_reviewer", case)
                    self.assertNotIn("finding", case)
                    self.assertEqual(case["assessment_status"]["reviewer4"], "unscored")
                    for person in ("reviewer1", "reviewer2", "reviewer3"):
                        self.assertEqual(case["assessment_status"][person], "not_assessed" if name == "blocked"
                                         else "unscored" if name == "indeterminate" else "scored")
                    self.assertEqual(case["original_weights"][REVIEWER]["effective"], "1")
                    self.assertEqual(case["follow_on_weights"][REVIEWER]["effective"], weight)
                    self.assertEqual(case["follow_on_weights"][REVIEWER]["n"], int(weight != "1"))
                    self.assertEqual(case["follow_on_tallies"]["mode"], "equal")
                    self.assertEqual(case["follow_on_tallies"]["adaptive"]["scores"][EXCEPTION], adaptive_votes)
                    transcript = read_json(path / f"{name}-transcript.json")
                    packet = read_json(path / f"{name}-ledger.json")
                    point = read_json(path / f"{name}-checkpoint.json")
                    replay = replay_batch(packet, transcript["case"], point)
                    self.assertEqual(replay["tallies_recalculated"], bool(candidate))
                    self.assertEqual(len(replay["state"]["votes"]), accepted)
                    self.assertEqual(transcript["rejected_actions"]["register_before_authorisation"]["status"], 409)
                    for reviewer in ("reviewer1", "reviewer2", "reviewer3"):
                        self.assertEqual(case["follow_on_weights"][reviewer]["effective"], weight)
                    self.assertEqual(case["follow_on_weights"]["reviewer4"]["effective"], "1")
                    if name == "blocked":
                        self.assertEqual(case["first_equal_tally"], {BASELINE: "1"})
                        self.assertEqual(case["findings"], {"reviewer4": "indeterminate"})
                    if name == "supported":
                        self.assertEqual(case["authorised_by"], "audit2")
                        self.assertEqual(transcript["rejected_actions"]["stale_authorisation"]["status"], 409)
                    if finding:
                        self.assertEqual(replay["state"]["assessments"][REVIEWER]["actor"], "audit3")
