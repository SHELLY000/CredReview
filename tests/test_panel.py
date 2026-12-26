# SPDX-License-Identifier: MIT
"""Chronological ordering, label isolation, input checks and result integrity."""
import csv
from dataclasses import replace
from hashlib import sha256
from io import StringIO
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from credreview import panel
from credreview.panel import Observation, parse_csv, replay, replay_file


EXAMPLE = Path(panel.__file__).parent/"examples"/"panel.csv"
HERE = Path(__file__).resolve().parent
DATA = EXAMPLE.read_bytes()
BASE = parse_csv(DATA)


def altered(row, column, value):
    lines = list(csv.reader(StringIO(DATA.decode())))
    lines[row][column] = value
    buf = StringIO()
    csv.writer(buf).writerows(lines)
    return buf.getvalue().encode()


def history(grade, available, i=0):
    return Observation(f"C{i}", i, "A", "", "AABB", ((available,grade), None,None,None))


class Panel(unittest.TestCase):
    def test_boundary_and_separate_clocks(self):
        rows = list(replay(BASE))
        self.assertEqual([r["full"] for r in rows[:3]], ["","","A"])
        self.assertEqual([rows[2][f"known_{i}"] for i in range(1,5)], [1,0,1,0])
        self.assertEqual(rows[2]["full_w1"],"37/36")
        self.assertEqual(rows[2]["last20_w3"],"35/36")
        self.assertEqual(rows[-1]["known_2"],1)

    def test_review_can_be_wrong(self):
        r = list(replay(BASE))[3]
        self.assertEqual(r["equal_proposal"],"B")
        self.assertEqual([r[k] for k in panel.POLICIES], ["A"]*3)
        self.assertEqual(r["eligible"],0)

    def test_future_changes_do_not_change_prefix(self):
        left = list(replay([history("supported",3),*BASE[1:]]))
        right = list(replay([history("material_error",3),*BASE[1:]]))
        self.assertEqual(left[:3],right[:3])
        self.assertNotEqual(left[3]["full_w1"], right[3]["full_w1"])

    def test_unknown_label_never_enters_tally(self):
        left = list(replay(BASE))
        right = list(replay(replace(c, reference="") for c in BASE))
        for r in left:
            r["reference"] = ""
        self.assertEqual(left,right)
        m = panel.metrics(right,"full")
        self.assertEqual((m["n"],m["unlabelled"]),(0,len(BASE)))
        self.assertIsNone(m["coverage"])
        self.assertIsNone(m["accuracy_resolved"])

    def test_recent_is_release_order_not_case_order(self):
        # Case zero is oldest by origin, newest by release. Keep its score.
        series = [history("supported",24)]
        series += [history("material_error",i+1,i) for i in range(1,21)]
        end = replace(BASE[2],index=25)
        result = list(replay([*series,end]))[-1]
        self.assertEqual(result["known_1"],21)
        self.assertEqual(result["last20_w1"],"47/56")
        self.assertEqual(result["full_w1"],"97/116")

    def test_simultaneous_release_order(self):
        series = [history("supported" if not i else "material_error",30,i) for i in range(21)]
        last = list(replay([*series,replace(BASE[2],index=30)]))[-1]
        self.assertEqual(last["last20_w1"],"23/28")

    def test_unavailable_feedback_after_last_round(self):
        rows = list(replay([history("supported",101),replace(BASE[2],index=100)]))
        self.assertEqual((rows[-1]["known_1"],rows[-1]["full"]),(0,""))

    def test_no_history_agrees_with_equal_rule(self):
        for votes,expected in (("AAAA","A"),("ABBB","B"),("AABB","")):
            r = next(replay([replace(BASE[2],ballots=votes)]))
            self.assertEqual({r[k] for k in panel.POLICIES},{expected})

    def test_bad_identity_or_clock(self):
        for row,col,value in ((2,0,"C0"),(1,0,"=X"),(1,0,"a/b"),(2,1,"0"),(3,1,"01"),
                              (2,1,"-1"),(2,1,"1.0"),(1,1,"1000000000"),(3,1,"6")):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_csv(altered(row,col,value))

    def test_invalid_grade_and_release_pairs(self):
        for row,col,value in ((1,8,"indeterminate"),(1,8,""),(1,12,""),(1,12,"0"),
                              (2,12,"1"),(2,12,"0"),(2,13,"3"),(1,13,"2.5")):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_csv(altered(row,col,value))

    def test_unexpected_labels(self):
        for col,value in ((2,"C"),(3,"a"),(4,""),(5," A"),(6,"vote"),(7,"N/A")):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_csv(altered(1,col,value))

    def test_malformed_tables(self):
        for raw in (b"",DATA.splitlines()[0],altered(0,1,"case_id"),
                    DATA+b"extra\n",DATA+b'"error',DATA+b"\n",DATA+b"\xff"):
            with self.subTest(raw=raw[-9:]), self.assertRaises(ValueError):
                parse_csv(raw)

    def test_bom_and_windows_line_endings(self):
        self.assertEqual(parse_csv(b"\xef\xbb\xbf"+DATA.replace(b"\r\n",b"\n").replace(b"\n",b"\r\n")),BASE)

    def test_warmup_and_partial_labels(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp)/"result"
            result = replay_file(EXAMPLE,out,2)
            self.assertEqual(result["input_sha256"],sha256(DATA).hexdigest())
            self.assertEqual((result["rows"],result["in_period"],result["open_ties"]),(6,4,3))
            self.assertEqual(result["open_cases"][1]["unlabelled"],1)
            self.assertEqual(result["open_cases"][1]["n"],2)
            with (out/"decisions.csv").open(encoding="utf8") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual([r["in_period"] for r in rows],list("001111"))
            self.assertEqual(rows[2]["full"],"A")
            self.assertIsNone(result["open_cases"][0]["accuracy_resolved"])

    def test_fail_before_output(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp)/"result"
            for i in (-1,7):
                with self.assertRaises(ValueError):
                    replay_file(EXAMPLE,out,i)
            source = Path(tmp)/"in.csv"
            source.write_bytes(altered(6,0,"C0"))
            with self.assertRaisesRegex(ValueError,"line 7"):
                replay_file(source,out)
            self.assertFalse(out.exists())

    def test_preserve_existing_result(self):
        with TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError,"new output"):
                replay_file(EXAMPLE,tmp)

    def test_cli_does_not_open_workspace(self):
        with TemporaryDirectory() as tmp:
            run = subprocess.run([sys.executable,"-m","credreview","replay-panel",str(EXAMPLE)],
                                 cwd=tmp,capture_output=True,check=True)
            self.assertEqual({p.name for p in Path(tmp).iterdir()},{"panel-output"})
            self.assertIn(b'"rows": 6',run.stdout)


class Reproduction(unittest.TestCase):
    def compare(self,left,right):
        with TemporaryDirectory() as tmp:
            a,b = Path(tmp)/"a",Path(tmp)/"b"
            a.write_text(left)
            b.write_text(right)
            return subprocess.run([sys.executable,str(HERE/"compare_summary.py"),str(a),str(b)],
                                  capture_output=True,text=True)

    def test_null_key_and_type(self):
        for a,b in [('{"a":null}','{}'),('{"a":1}','{"a":true}'),('{"a":1.0}','{"a":1}'),
                    ('{"a":[null]}','{"a":[]}')]:
            self.assertNotEqual(self.compare(a,b).returncode,0)

    def test_metadata_is_ignored_only_at_root(self):
        self.assertEqual(self.compare('{"environment":1,"generated_at":2}','{}').returncode,0)
        result=self.compare('{"x":[{"environment":1}]}','{"x":[{}]}')
        self.assertNotEqual(result.returncode,0)
        self.assertIn("$.x[0].environment",result.stderr)

    def test_nonstandard_json(self):
        for data in ('{"x":0,"x":1}','{"x":NaN}','{"x":Infinity}','{"a":1e999}','[]'):
            self.assertNotEqual(self.compare(data,data).returncode,0)

    def test_duplicate_strategy_record(self):
        import importlib.util
        spec=importlib.util.spec_from_file_location("check_study",HERE/"check_study.py")
        check=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(check)
        first = next(check.read(HERE.parent/"reproduction"/"simulation_decisions.csv"))
        with self.assertRaisesRegex(AssertionError,"duplicate observation"):
            check.verify_decisions([first,first],[],{}, {})
