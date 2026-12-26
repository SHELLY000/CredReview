# SPDX-License-Identifier: MIT
"""All responses are required, even when few ballots count."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from credreview.audit import replay_batch, verify_case_packet
from credreview.core import RuleError, Store, validate_transitions
from credreview.experiment_3to1 import BASELINE, CASE, CANDIDATES, EXCEPTION, REVIEWERS, authorise, release
from credreview.research import configure, DEMO_PASSWORD


class ValidVoteTests(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.store = Store(Path(work.name) / "votes.sqlite")
        configure(self.store, DEMO_PASSWORD, reviewers=REVIEWERS)

    def start(self, tie=False):
        candidates = deepcopy(CANDIDATES)
        if tie:
            candidates[2]["score"] = candidates[0]["score"]
        self.store.open_batch("analyst", {
            "id": CASE, "title": "Valid ballots", "policy": "POLICY-1",
            "reviewers": list(REVIEWERS), "candidates": candidates, "budget_minor": 12000000,
            "mode": "equal", "domain": "credit", "data_class": "internal-pseudonymous",
        })

    def vote(self, reviewer, candidate, previous=None):
        return self.store.ballot(reviewer, CASE, {
            "candidate": candidate, "reason": "Recorded ballot reason", "reference": "DOCUMENT-1",
            "supersedes": previous,
        })

    def rejected(self, reviewers):
        for reviewer in reviewers:
            with self.assertRaisesRegex(RuleError, "outside hard"):
                self.vote(reviewer, EXCEPTION)

    def tally(self):
        return self.store.tally_batch("analyst", CASE)["payload"]

    def finish(self, action="uphold"):
        with self.assertRaises(RuleError):
            release(self.store, 1)
        event = authorise(self.store, "audit1", action, BASELINE, "Independent check of rank", "RANK-1")
        release(self.store, event["seq"])
        bundle = self.store.export("audit1")
        point = self.store.checkpoint("audit1")
        replay = replay_batch(bundle, CASE, point)
        scoped = verify_case_packet(self.store.export_case("audit1", CASE), point)
        for result in (replay, scoped):
            self.assertEqual(result["state"]["release"]["candidate"], BASELINE)
        return replay["batch_events"]

    def test_all_rejected_uses_baseline_without_inventing_votes(self):
        self.start()
        self.rejected(REVIEWERS)
        result = self.tally()
        self.assertEqual(result["basis"], "baseline")
        self.assertEqual(result["proposed"], BASELINE)
        for name in ("adaptive", "equal"):
            self.assertEqual(result[name]["scores"], {})
            self.assertIsNone(result[name]["candidate"])
        events = self.finish()
        next(e for e in events if e["type"] == "tallied")["payload"]["proposed"] = "LC-010"
        with self.assertRaises(RuleError):
            validate_transitions(events)

    def test_sole_exception_requires_review(self):
        self.start()
        self.rejected(REVIEWERS[:3])
        self.vote(REVIEWERS[3], "LC-010")
        self.assertEqual(self.tally()["proposed"], "LC-010")
        self.finish("correct")

    def test_missing_response_and_duplicate_rejection(self):
        self.start()
        self.rejected([*REVIEWERS[:3], REVIEWERS[0]])
        state = self.store.batch("analyst", CASE)
        self.assertEqual(state["response_count"], 3)
        self.assertNotIn("rejected_attempts", state)
        with self.assertRaisesRegex(RuleError, "Every reviewer"):
            self.tally()
        self.vote(REVIEWERS[3], BASELINE)
        self.assertEqual(self.tally()["equal"]["scores"], {BASELINE: "1"})
        self.finish()

    def test_retry_and_recusal_count_only_latest_accepted_vote(self):
        self.start()
        self.rejected(REVIEWERS)
        first = self.vote(REVIEWERS[0], "LC-010")
        self.vote(REVIEWERS[0], None, first["seq"])
        self.vote(REVIEWERS[2], BASELINE)
        self.rejected([REVIEWERS[2]])
        self.assertEqual(self.tally()["equal"]["scores"], {BASELINE: "1"})
        self.finish()

    def test_no_votes_with_tied_baseline(self):
        self.start(tie=True)
        self.rejected(REVIEWERS)
        self.assertIsNone(self.tally()["proposed"])
        with self.assertRaises(RuleError):
            authorise(self.store, "audit1", "uphold", BASELINE, "No automatic choice", "RANK-1")
        self.finish("correct")

    def test_all_recused(self):
        self.start()
        for who in REVIEWERS:
            self.vote(who, None)
        self.assertEqual(self.tally()["basis"], "baseline")
        self.finish()
