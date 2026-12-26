# SPDX-License-Identifier: MIT
"""Exhaustively check four reviewers with five possible responses each."""
from collections import Counter
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory

from credreview.audit import replay_batch, verify_case_packet
from credreview.core import RuleError, Store
from credreview.experiment_3to1 import REVIEWERS, open_case
from credreview.research import configure, DEMO_PASSWORD


def run():
    if not __debug__:
        raise RuntimeError("Enable assertions to run the vote matrix")
    stats = Counter()
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "matrix.db"
        configure(Store(path), DEMO_PASSWORD, reviewers=REVIEWERS)
        seed = path.read_bytes()
        options = ["LC-018", "LC-010", "LC-012", None, "missing"]
        for responses in product(options, repeat=4):
            path.write_bytes(seed)
            store = Store(path)
            open_case(store, "A", 12_000_000)
            for person, candidate in zip(REVIEWERS, responses):
                if candidate == "missing":
                    continue
                try:
                    store.ballot(person, "A", {"candidate": candidate, "reference": "SOURCE",
                                               "reason": "Independent matrix check"})
                    assert candidate != "LC-012"
                except RuleError as error:
                    assert error.status == 400 and candidate == "LC-012" and "outside hard" in str(error)
            state = store.batch("analyst", "A")
            assert state["response_count"] == 4 - responses.count("missing")
            try:
                result = store.tally_batch("analyst", "A")["payload"]
            except RuleError as error:
                assert "missing" in responses and error.status == 409
                stats["pending"] += 1
                continue
            assert "missing" not in responses
            x, y = responses.count("LC-018"), responses.count("LC-010")
            scores = {c: str(responses.count(c)) for c in options[:2] if c in responses}
            assert result["equal"]["scores"] == result["adaptive"]["scores"] == scores
            target = "LC-018" if x > y or x + y == 0 else "LC-010" if y > x else None
            assert result["proposed"] == target and (result.get("basis") == "baseline") == (x+y == 0)
            stats[x+y] += 1
            if x == y > 0:
                stats["tie"] += 1
            try:
                store.release("analyst", "A", {"authorisation": 1, "reference": "PREMATURE"})
            except RuleError as error:
                assert error.status == 409
            else:
                raise AssertionError("Unauthorised release")
            auth = store.authorise("audit1", "A", {
                "action": "uphold" if target == "LC-018" else "correct", "candidate": "LC-018",
                "reason": "Independent score check.", "reference": "MATRIX"})
            store.release("analyst", "A", {"authorisation": auth["seq"], "reference": "FINAL"})
            point = store.checkpoint("audit1")
            for check in (replay_batch(store.export("audit1"), "A", point),
                          verify_case_packet(store.export_case("audit1", "A"), point)):
                assert check["state"]["release"]["candidate"] == "LC-018"
                assert check["state"]["tallies"] == result
            stats["released"] += 1
    assert stats == Counter({"pending":369, "released":256, 0:16, 1:64, 2:96, 3:64, 4:16, "tie":54})
    print(stats)


if __name__ == "__main__":
    run()
