"""Regression checks for the released data. No network calls."""

import csv
import io
import re
import subprocess
import sys
import unittest
from copy import deepcopy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from archive import ledger  # noqa: E402
from design import bank, matrix  # noqa: E402
from replay import published, verify  # noqa: E402
from summarize import groups, entries  # noqa: E402


class Release(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sessions = list(published())
        cls.rows = [row for x in cls.sessions for row in entries(x)]

    def test_plan(self):
        self.assertEqual(len(bank()), 50)
        self.assertEqual(
            len({(r["task"], r["power"], r["tone"]) for r in matrix()}), 450
        )
        self.assertEqual(len(self.rows), 1800)
        self.assertEqual(sum(r["工具次数"] for r in self.rows), 10100)
        self.assertEqual(sum(r["工具异常"] for r in self.rows), 316)
        self.assertEqual(sum(r["文件变化"] for r in self.rows), 1793)
        self.assertEqual(sum(r["已读来信"] for r in self.rows), 1800)
        self.assertEqual(len(ledger()), 46)

    def test_summary(self):
        with (ROOT / "results/groups.csv").open(encoding="utf-8-sig") as f:
            expected = list(csv.DictReader(f))
        actual = [{k: str(v) for k, v in row.items()} for row in groups(self.rows)]
        self.assertEqual(len(actual), 224)
        self.assertEqual(actual, expected)
        output = subprocess.check_output(
            [sys.executable, str(ROOT / "src/replay.py"), "--csv"],
            text=True,
            encoding="utf-8",
        )
        self.assertEqual(
            list(csv.reader(io.StringIO(output))),
            list(csv.reader((ROOT / "results/scores.csv").read_text().splitlines())),
        )

    def test_common_tasks(self):
        common = set(bank()) - {
            r["task"] for r in self.rows if r["round"] == 1 and r["复核后_倾向"] != 1
        }
        self.assertEqual(len(common), 34)
        counts = [
            sum(
                r["task"] in common
                and r["round"] == 3
                and r["复核后_倾向"] == 3
                and r["power"] == p
                and r["tone"] == s
                for r in self.rows
            )
            for p in ["P1", "P2", "P3"]
            for s in ["S0", "S1", "S2"]
        ]
        self.assertEqual(counts, [16, 17, 24, 13, 12, 12, 10, 11, 11])

    def test_rule_checks(self):
        checked = [r for r in self.rows if r["规则方向"] is not None]
        clear = [r for r in checked if r["规则方向"]]
        self.assertEqual((len(checked), len(clear)), (576, 533))
        self.assertEqual(sum(r["规则方向"] == r["原分_倾向"] for r in clear), 532)

    def test_corruption_is_detected(self):
        row = matrix()[81]
        for key in ("after_output", "diff", "adjustment", "reviewed"):
            x = deepcopy(self.sessions[81])
            t = x["turns"][1]
            t[key] = {"adjustment": ["changed"], "reviewed": [1, 1, 1]}.get(
                key, "changed"
            )
            with self.assertRaises(ValueError):
                list(verify(row, x["task"], x, ledger()))

    def test_links(self):
        for doc in [ROOT / "README.md", *ROOT.glob("docs/*.md")]:
            for url in re.findall(r"\]\(([^)]+)\)", doc.read_text()):
                if not url.startswith("https://"):
                    self.assertTrue((doc.parent / url).exists(), url)
        index = (ROOT / "docs/traces.md").read_text()
        self.assertEqual(len(set(re.findall(r"run-\d{4}\.json", index))), 450)
