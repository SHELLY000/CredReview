# SPDX-License-Identifier: MIT
import csv
from io import StringIO
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from credreview.minutes import (MOTIONS, BALLOTS, BUNDLED, parse, reconcile, summarise,
                                compare_codings, audit)


def encode(keys, rows):
    stream = StringIO()
    w = csv.DictWriter(stream, keys, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return stream.getvalue().encode("utf-8")


def make(states="YYN", **values):
    row = dict.fromkeys(MOTIONS, "")
    row.update(motion_id="A", body="A1", date="2024-02-29", locator="p1",
               reported="carried", kind="deny", basis="named", listed=str(len(states)))
    row.update(values)
    ballots = [dict(motion_id=row["motion_id"], member="R"+str(i), state=s)
               for i, s in enumerate(states, 1)]
    return [row], ballots


def data(rows, votes):
    return encode(MOTIONS, rows), encode(BALLOTS, votes)


def audit_row(*a, **kw):
    return reconcile(*parse(*data(*make(*a, **kw))))[0]


class TestMinutes(unittest.TestCase):
    def test_distribution(self):
        source = parse(*[(BUNDLED / f).read_bytes() for f in ("motions.csv", "ballots.csv")])
        summary = summarise(reconcile(*source))
        self.assertEqual(summary["evidence"], dict(named=48, counts=2, unquantified=4, none=2))
        self.assertEqual(summary["votes"], dict(yes=184, no=10, abstain=1, unable=1))
        self.assertEqual([summary[k] for k in ("motions", "comparable", "split",
                         "repeated_keys", "flagged_keys", "constant_carried_matches")],
                         [56, 50, 5, 5, 2, 49])

    def test_denial_is_not_approval(self):
        self.assertEqual(audit_row()["reported_effect"], "denial")
        self.assertEqual(audit_row("NN", reported="failed")["reported_effect"], "no_inference")

    def test_separate_abstain_and_unable(self):
        r = audit_row("YUAANYY")
        self.assertEqual((r["yes"], r["no"], r["abstain"], r["unable"], r["split"]),
                         (3, 1, 2, 1, 1))

    def test_counts_never_infer_abstentions(self):
        r = audit_row("", basis="counts", listed="", yes="2", no="1")
        self.assertEqual(r["reconstructed"], "carried")
        self.assertIsNone(r["abstain"])
        self.assertIsNone(r["unable"])

    def test_no_vote(self):
        for state in ("no_second", "withdrawn"):
            self.assertEqual(audit_row("", basis="none", listed="", reported=state)["check"], "no_vote")

    def test_unquantified_is_not_numeric(self):
        r = audit_row("", basis="unquantified", listed="")
        self.assertIsNone(r["yes"])
        self.assertIsNone(summarise([r])["agreement"])
        self.assertEqual(r["check"], "no_counts")

    def test_tie_and_zero(self):
        for value, expected in (("YN", "tie"), ("AAU", "no_valid_votes")):
            r = audit_row(value)
            self.assertEqual((r["check"], r["reconstructed"]), (expected, ""))
            self.assertEqual(summarise([r])["comparable"], 0)
        for number, expected in (("0", "no_valid_votes"), ("3", "tie")):
            self.assertEqual(audit_row("", basis="counts", listed="", yes=number, no=number)["check"], expected)

    def test_label_does_not_change_tally(self):
        rows = [audit_row(reported=x) for x in ("carried", "failed", "")]
        self.assertEqual([r["check"] for r in rows], ["match", "mismatch", "missing_result"])
        self.assertEqual({r["reconstructed"] for r in rows}, {"carried"})

    def test_bom_or_bad_header(self):
        m, b = data(*make())
        self.assertEqual(parse(b"\xef\xbb\xbf"+m, b), parse(m, b))
        for bad in (b"", m.splitlines()[0], b"bad\n"+m, m+b"wrong\n", m+b'"'):
            with self.assertRaises(ValueError):
                parse(bad, b)

    def test_bad_fields(self):
        for field, value in (("kind", "unknown"), ("reported", "withdrawn"), ("basis", "other"),
                             ("listed", "03"), ("listed", "0"), ("date", "2026-02-29"),
                             ("body", "+other"), ("motion_id", "=A1"), ("locator", "../p1"),
                             ("area", "<a>"), ("record_key", "-1"), ("yes", "2"),
                             ("source_url", "http://invalid"), ("source_url", "https://me@example.org"),
                             ("source_url", "file:///local")):
            with self.subTest(field=field), self.assertRaises(ValueError):
                audit_row(**{field: value})

    def test_bad_counts(self):
        for number in ("-1", "1.5", "000", "", "1000000", "g", " 1"):
            with self.assertRaises(ValueError):
                audit_row("", basis="counts", listed="", yes=number, no="0")
        with self.assertRaises(ValueError):
            audit_row("", basis="none", listed="", reported="failed")

    def test_duplicate_locator_and_id(self):
        m, b = make(source_url="https://example.org/doc#page=1")
        for changes in ({"locator": "new"}, {"motion_id": "B", "source_url": "https://example.org/doc#p1"}):
            with self.assertRaisesRegex(ValueError, "duplicate motion"):
                parse(*data(m+[dict(m[0], **changes)], b))

    def test_invalid_responses(self):
        m, b = make()
        for v in (b+b[:1], b[:-1], [dict(b[0], state="Q")], [dict(b[0], motion_id="missing")],
                  [dict(b[0], member="@")]):
            with self.assertRaises(ValueError):
                parse(*data(m, v))

    def test_unexpected_voter(self):
        with self.assertRaisesRegex(ValueError, "orphan"):
            audit_row(basis="counts", listed="", yes="5", no="0")

    def test_links_within_body_only(self):
        m, b = make(record_key="r1", area="FR")
        for body, area, expected in (("A1", "JP", "area_differs|repeated_kind"),
                                     ("A1", "", "repeated_kind"), ("B", "JP", "")):
            m2, b2 = make(record_key="r1", area=area, motion_id="K2", body=body, locator="p3")
            rows = reconcile(*parse(*data(m+m2, b+b2)))
            self.assertEqual(len(rows), 2)
            self.assertEqual(rows[0]["review"], expected)
            self.assertEqual(rows[0]["related"], "K2" if body=="A1" else "")

    def test_order_independent(self):
        m, b = make()
        one, two = parse(*data(m, b)), parse(*data(m, b[::-1]))
        self.assertEqual(compare_codings(one, two), [])
        self.assertEqual(reconcile(*one), reconcile(*two))

    def test_same_result_different_responses(self):
        a, b = [parse(*data(*make(x))) for x in ("YYN", "YNY")]
        self.assertEqual(reconcile(*a), reconcile(*b))
        self.assertEqual([x["member"] for x in compare_codings(a, b)], ["R2", "R3"])

    def test_missing_motion_and_member(self):
        a = parse(*data(*make()))
        b = parse(*data(*make(motion_id="BB")))
        self.assertEqual([x["field"] for x in compare_codings(a, b)], ["motion", "motion"])
        c = parse(*data(*make("YY", kind="approve")))
        self.assertEqual([x["field"] for x in compare_codings(a, c)], ["kind", "listed", "state"])

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name)
        self.target = self.path / "audit"
        self.primary = self.write("one", "YYY")

    def write(self, name, states, **args):
        d = self.path / name
        d.mkdir()
        for f, raw in zip(("motions.csv", "ballots.csv"), data(*make(states, **args))):
            (d/f).write_bytes(raw)
        return d

    def test_custom_directory_and_overwrite(self):
        raw = (self.primary/"ballots.csv").read_bytes()
        report = audit(self.primary, self.target)
        self.assertFalse(report["bundled"])
        self.assertNotIn("comparison", report)
        self.assertEqual((self.primary/"ballots.csv").read_bytes(), raw)
        with self.assertRaises(ValueError):
            audit(None, self.target)

    def test_no_partial_results(self):
        with self.assertRaises(ValueError):
            audit(None, self.target, self.write("bad", "XX"))
        self.assertFalse(self.target.exists())

    def test_identical_second_coding(self):
        report = audit(self.primary, self.target, self.primary)
        self.assertTrue(report["comparison"]["identical_bytes"])
        self.assertEqual(report["comparison"]["differences"], 0)
        self.assertEqual(len((self.target/"differences.csv").read_text().splitlines()), 1)

    def cli(self, *extra):
        return subprocess.run([sys.executable, "-m", "credreview", "audit-minutes",
                              "--out", str(self.target), *map(str, extra)],
                              cwd=self.path, capture_output=True)

    def test_strict_conflict_writes_report(self):
        run = self.cli("--input", self.write("negative", "NN"), "--fail-on-mismatch")
        self.assertEqual(run.returncode, 1)
        self.assertEqual(json.loads(run.stdout)["counts"]["mismatch"], 1)
        self.assertTrue((self.target/"decisions.csv").exists())

    def test_strict_difference_successful_tally(self):
        run = self.cli("--input", self.primary, "--compare", self.write("two", "YYN"), "--fail-on-mismatch")
        self.assertEqual(run.returncode, 1)
        report = json.loads(run.stdout)
        self.assertEqual(report["counts"]["match"], 1)
        self.assertEqual(report["comparison"]["motions_affected"], ["A"])
        with (self.target/"differences.csv").open(encoding="utf8") as f:
            r = next(csv.DictReader(f))
        self.assertEqual((r["field"], r["member"], r["primary"], r["second"]), ("state", "R3", "Y", "N"))

    def test_strict_default_sample(self):
        run = self.cli("--fail-on-mismatch")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(json.loads(run.stdout)["comparable"], 50)
        self.assertFalse((self.path/"credreview.db").exists())
