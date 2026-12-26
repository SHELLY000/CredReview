# SPDX-License-Identifier: MIT
"""Run the shipped renderer on real fixtures and check atomic rejection of mixed runs."""
from importlib.util import spec_from_file_location, module_from_spec
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
import json
import shutil

from credreview.experiment_3to1 import run_experiment

ROOT = Path(__file__).resolve().parents[1]
spec = spec_from_file_location("refresh", ROOT / "scripts/render_experiment_3to1_demo.py")
refresh = module_from_spec(spec)
spec.loader.exec_module(refresh)


class DemoRefresh(TestCase):
    @classmethod
    def setUpClass(cls):
        storage = TemporaryDirectory()
        cls.addClassCleanup(storage.cleanup)
        cls.root = Path(storage.name)
        cls.good = cls.root / "original"
        run_experiment(cls.good)

    def setUp(self):
        self.data = self.root / self._testMethodName
        shutil.copytree(self.good,self.data)
        self.page = self.data / "demo.html"
        shutil.copyfile(ROOT / "CredReview_Reviewer_Demo.html",self.page)

    def reject(self, error):
        original = self.page.read_bytes()
        with self.assertRaisesRegex(ValueError, error):
            refresh.render(self.page,self.data)
        self.assertEqual(self.page.read_bytes(),original)

    def test_refresh_all_eight_cases(self):
        refresh.render(self.page,self.data)
        fixture = json.JSONDecoder().raw_decode(self.page.read_text(encoding="utf-8").split(refresh.MARKER)[1])[0]
        for key in ("rank","deny"):
            self.assertEqual(len(fixture["traces"][key]),4)
            for case in fixture["traces"][key].values():
                self.assertEqual(len(case["case_digest"]),64)

    def test_refresh_blocks_wrong_ledger_with_matching_checkpoint(self):
        for kind in ("ledger","checkpoint"):
            shutil.copyfile(self.good / f"material_error-{kind}.json",self.data / f"supported-{kind}.json")
        self.reject("supported.registered_candidate")

    def test_refresh_blocks_wrong_stance_even_with_equal_grades(self):
        for kind in ("ledger","checkpoint"):
            shutil.copyfile(self.good / f"deny-indeterminate-{kind}.json",self.data / f"indeterminate-{kind}.json")
        self.reject("indeterminate.events")

    def test_refresh_blocks_inconsistent_weights(self):
        summary = refresh.read(self.data,"summary")
        summary["cases"][1]["follow_on_weights"]["reviewer2"]["effective"] = "1"
        (self.data / "summary.json").write_text(json.dumps(summary),encoding="utf-8")
        self.reject("follow_on_weights.reviewer2.effective")

    def test_refresh_blocks_wrong_transcript(self):
        shutil.copyfile(self.good / "blocked-transcript.json",self.data / "supported-transcript.json")
        self.reject("supported.transcript")

    def test_refresh_rejects_a_valid_but_incomplete_checkpoint(self):
        cp = refresh.read(self.data,"blocked-checkpoint")
        cp["seq"] -= 1
        cp["head"] = refresh.read(self.data,"blocked-ledger")["events"][-2]["hash"]
        (self.data / "blocked-checkpoint.json").write_text(json.dumps(cp),encoding="utf-8")
        self.reject("blocked.checkpoint")
