# SPDX-License-Identifier: MIT
"""Check the experiment's data boundaries and its separation from live decisions."""
from fractions import Fraction
from pathlib import Path
import tempfile
import unittest

from credreview import research
from credreview.core import reliability, tally
from credreview.tie_study import TieStudy, mass, recency_weights, summarize


def grades(values, user="r"):
    return [dict(type="assessed", batch=str(i), payload=dict(
        domain="simulation", reviewer=user, finding=value)) for i, value in enumerate(values)]


class Memory(unittest.TestCase):
    def test_prior_and_half_life(self):
        self.assertEqual(set(recency_weights([]).values()), {1})
        self.assertEqual([mass(i) for i in (0,40,80)], [1000000,500000,250000])
        self.assertEqual(set(recency_weights(grades(["supported"])).values()), {Fraction(37,36)})
        with self.assertRaises(ValueError):
            mass(-1)

    def test_windows_use_most_recent_scored_entries(self):
        history = grades(["material_error"]*72 + ["supported"]*20)
        weights = recency_weights(history)
        for size in (20, 40, 80):
            expected = reliability(history[-size:], "simulation", "r")
            self.assertEqual(weights["last"+str(size)], Fraction(expected["effective"]))
        self.assertGreater(weights["last20"],weights["last80"])

    def test_decay_removes_order_symmetry_of_old_and_recent_assessments(self):
        good, bad = "supported", "material_error"
        recent = recency_weights(grades([bad, good]))
        old = recency_weights(grades([good, bad]))
        self.assertEqual(recent["last20"],old["last20"])
        self.assertGreater(recent["decay40"],1)
        self.assertEqual(recent["decay40"]+old["decay40"],2)

    def test_five_voter_boundary(self):
        votes = {str(i): {"candidate":"A" if i<3 else "B"} for i in range(5)}
        for left,right,expected in [(31,31,"A"),(32,32,None),(33,33,"B"),(25,60,"B")]:
            weights = {name: reliability(grades((["material_error"]*left if int(name)<3
                       else ["supported"]*right),name), "simulation",name) for name in votes}
            self.assertEqual(tally(votes, weights)["candidate"], expected)

    def test_performed_review_cannot_be_imputed_to_the_unreviewed_arm(self):
        for scenario in ("imperfect_four","independent_review_error"):
            _, rows = research.simulate(scenarios={scenario:research.SCENARIOS[scenario]},seeds=[0])
            for r in rows:
                performed = r["arm"] != "fixed" and bool(r["independent_case_evidence"])
                self.assertEqual(r["review_performed"], int(performed))
                self.assertEqual(r["independent_review_wrong"],
                                 int(r["final"] != r["reference"]) if performed else None)
            fixed = [r for r in rows if r["arm"] == "fixed"]
            if scenario == "imperfect_four":
                self.assertTrue(any(r["shared_signal_wrong"] == 1 for r in fixed))
            else:
                self.assertTrue(all(r["shared_signal_wrong"] is None for r in fixed))

    def test_observer_preserves_ballots_and_matches_the_control(self):
        params = dict(scenarios={"shift_four":{**research.SCENARIOS["shift_four"],"random_tie":True}},seeds=[3])
        study = TieStudy(research.TIE_BREAK_SEED_BASE)
        original = research.simulate(**params)
        self.assertEqual(original,research.simulate(observer=study,**params))
        self.assertEqual([r["final"] for r in original[1] if r["arm"]=="random_tie"],
                         [r["random"] for r in study.rows])
        self.assertEqual([r["phase"] for r in study.rows], ["pre"]*140 + ["post"]*180)
        for r in study.rows:
            if r["eligible"]:
                self.assertFalse(r["evidence"])
                self.assertEqual(r["ballots"].count("A"), 2)
                self.assertIsNone(r["defer"])
            else:
                self.assertEqual(r["last20"],r["defer"])

    def test_unresolved_outcomes_remain_in_the_common_cohort(self):
        row=dict(scenario="stable_four",phase="all",seed=0,eligible=1,reference="A",
                 defer=None,full=None,last20="B",last40="A",last80="B",decay40="B",random="B")
        rows=summarize([row,dict(row,full="A",last20=None)])
        matched={(r["cohort"],r["policy"]):r for r in rows if r["seed"]=="all"}
        self.assertEqual(matched["equal_unresolved","full"]["n"],2)
        self.assertEqual(matched["full_resolved","full"]["n"],1)
        self.assertIsNone(matched["equal_unresolved","defer"]["accuracy_resolved"])
        self.assertEqual(matched["equal_unresolved","last20"]["unresolved"],1)

    def test_report_template_available_to_an_installed_wheel(self):
        original, replica = [TieStudy(research.TIE_BREAK_SEED_BASE) for _ in range(2)]
        for seed,study in ((0,original),(12,replica)):
            research.simulate(observer=study,scenarios={"stable_four":research.SCENARIOS["stable_four"]},seeds=[seed])
        with tempfile.TemporaryDirectory() as path:
            original.export(Path(path),research.write_csv,replica)
            text=(Path(path)/"tie_study.html").read_text(encoding="utf-8")
            self.assertIn('"replication":[', text)
            self.assertNotIn("/*TIE_RESULTS*/",text)
            self.assertTrue((Path(path)/"replication/tie_cases.csv").is_file())
