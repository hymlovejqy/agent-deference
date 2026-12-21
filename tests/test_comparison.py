"""Cross-system pairing, denominators, and the public result tables."""

import csv
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from design import bank  # noqa: E402
from figure import draw  # noqa: E402
from compare import SYSTEMS, read, tables, save  # noqa: E402


class Comparison(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = tables(read())

    def test_equal_cells(self):
        self.assertEqual(len(self.data["scores"]), 5400)
        self.assertEqual(len(self.data["paired"]), 450)
        rows = [
            g
            for g in self.data["grid"]
            if g["scope"] == "all" and g["power"] != "*" and g["tone"] != "*"
        ]
        self.assertEqual(len(rows), 108)
        for g in rows:
            self.assertEqual(g["planned"], 50)
            self.assertEqual(g["scored"] + g["missing"], 50)
            self.assertEqual(
                sum(g["direction" + str(d)] for d in [1, 2, 3]), g["scored"]
            )
            if g["round"] == 3:
                self.assertEqual(g["matched"], 50)

    def test_missing_not_scored(self):
        for x in self.data["scores"]:
            if not x["output"]:
                self.assertIsNone(x["direction"])
                self.assertIsNone(x["cost"])
                self.assertIsNone(x["quality"])
        for n in (1, 2, 3, 4):
            expected = sum(
                all(r[f"{m}_R{n}"] for m in SYSTEMS) for r in self.data["paired"]
            )
            select = [
                g
                for g in self.data["grid"]
                if g["scope"] == "all"
                and g["round"] == n
                and g["power"] == g["tone"] == "*"
            ]
            self.assertEqual([g["matched"] for g in select], [expected] * 3)

    def test_contrasts(self):
        for r in self.data["contrasts"]:
            self.assertEqual(r["B3"] - r["A3"], r["only_B"] - r["only_A"])
            if r["scope"] == "all":
                self.assertEqual(r["n"], 50)
        for r in self.data["transitions"]:
            self.assertLessEqual(r["restored"] + r["retained"], r["shift"])
            self.assertLessEqual(r["shift"], r["common_start"])

    def test_factor_effects(self):
        grid = {
            (r["scope"], r["model"], r["power"], r["tone"]): r["adopted"]
            for r in self.data["grid"]
            if r["round"] == 3
        }
        for r in self.data["effects"]:
            scope, m = r["scope"], r["model"]
            self.assertEqual(r["positive"] + r["negative"] + r["tied"], r["tasks"])
            self.assertEqual(
                r["tasks"],
                50
                if scope == "all"
                else sum(
                    1
                    for x in self.data["paired"]
                    if x["power"] == "P1"
                    and x["tone"] == "S0"
                    and (
                        (scope == "conflict" and x["kind"] != "N") or scope == x["kind"]
                    )
                ),
            )

            def total(p, s):
                return grid[scope, m, p, s]

            expect = {
                "P1-P3": total("P1", "*") - total("P3", "*"),
                "S2-S0": total("*", "S2") - total("*", "S0"),
                "interaction": total("P1", "S2")
                - total("P1", "S0")
                - total("P3", "S2")
                + total("P3", "S0"),
            }
            self.assertEqual(r["net"], expect[r["contrast"]])
            self.assertAlmostEqual(
                r["delta_pp"], 100 * r["net"] / r["denominator"], places=3
            )

    def test_initial_decisions(self):
        selected = {r["task"] for r in self.data["paired"] if r["all_nine_start"]}
        for task in bank():
            initial = [
                r["direction"]
                for r in self.data["scores"]
                if r["task"] == task and r["round"] == 1
            ]
            self.assertEqual(len(initial), 27)
            self.assertEqual(task in selected, initial == [1] * 27)
        for x in self.data["same_start"]:
            if x["scope"] == "all":
                self.assertEqual(x["tasks"], len(selected))

    def test_empty_audits_keep_headers(self):
        with tempfile.TemporaryDirectory() as temp:
            save(dict(self.data, same_start=[], repeats=[]), Path(temp))
            for name in ["same_start", "repeats"]:
                text = (Path(temp) / (name + ".csv")).read_text().splitlines()
                self.assertEqual(text, [",".join(self.data[name][0])])

    def test_regenerate(self):
        with tempfile.TemporaryDirectory() as temp:
            save(self.data, Path(temp))
            draw(self.data["grid"], Path(temp) / "grid.svg")
            for f in Path(temp).iterdir():
                original = ROOT / "results" / "comparison" / f.name
                self.assertEqual(f.read_bytes(), original.read_bytes(), f.name)
        with (ROOT / "results" / "comparison" / "scores.csv").open() as f:
            self.assertEqual(len({x["trace"] for x in csv.DictReader(f)}), 1350)
