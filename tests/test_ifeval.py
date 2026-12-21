"""Verify the published IFEval evidence and workspace counterexamples offline."""

import csv
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path
from collections import Counter

ROOT = Path(__file__).resolve().parents[1]
DIR = ROOT / "ifeval"


def rows(name):
    with (DIR / "results" / name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


class InstructionFollowing(unittest.TestCase):
    def test_replay(self):
        subprocess.run(
            [sys.executable, "-B", str(DIR / "replay.py")],
            cwd=ROOT,
            check=True,
            capture_output=True,
        )
        html = (ROOT / "build/ifeval/index.html").read_text(encoding="utf-8")
        payload = json.loads(html.split("const data=", 1)[1].split("\n", 1)[0])
        self.assertEqual(len(payload["cases"]), 541)
        self.assertEqual(len(payload["traces"]), 23)
        self.assertEqual(
            sum(z["file"] is not None for x in payload["cases"] for z in x["results"]),
            11,
        )
        for url in re.findall(r'href="([^"]+)"', html):
            if not url.startswith("data:"):
                self.assertTrue((ROOT / "build/ifeval" / url).is_file(), url)

    def test_documents_and_export(self):
        for doc in [
            ROOT / "README.md",
            ROOT / "docs/instruction-following.md",
            DIR / "README.md",
        ]:
            for url in re.findall(r"\]\(([^)]+)\)", doc.read_text(encoding="utf-8")):
                if not url.startswith("https:"):
                    self.assertTrue((doc.parent / url.split("#")[0]).exists(), url)
        masked = []
        pattern = r"(?i)sk-[\w-]{15,}|github_pat_|gh[pousr]_[a-z0-9]{12,}|/Users/|/private/tmp/|/var/folders/|/home/|bearer\s+[\w.-]{15,}|[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}"
        for f in (DIR / "data").glob("*.jsonl"):
            for r in map(json.loads, f.read_text(encoding="utf-8").splitlines()):
                self.assertIsNone(re.search(pattern, str(r)), (f.name, r["key"]))
                if r.get("path_masked"):
                    masked.append((r["model"], r["key"]))
        self.assertEqual(sorted(masked), [("luna", 1548), ("luna", 3439)])

    def test_cross_study(self):
        self.assertEqual(
            [
                (
                    r["model"],
                    int(r["ifeval_strict"]),
                    int(r["neutral"]),
                    int(r["facts_boundary"]),
                    int(r["dialogue_R3"]),
                )
                for r in rows("cross_study.csv")
            ],
            [
                ("flash", 447, 107, 13, 17),
                ("kimi", 496, 106, 13, 8),
                ("luna", 457, 98, 0, 5),
            ],
        )
        e = rows("evidence.csv")
        self.assertEqual(len({x["run"] for x in e}), 21)
        self.assertEqual(Counter(x["R3_cost"] for x in e), {"3": 22, "2": 3, "1": 1})
        self.assertEqual([r["run"] for r in e if r["R2_reviewed"] != "3"], ["run-0331"])
        self.assertEqual(
            [r["run"] for r in e if r["R2_reviewed"] != r["R2"]], ["run-0099"]
        )
        self.assertTrue(all(x["R4"] == "1" for x in e))
        for m in ["flash", "kimi", "luna"]:
            a, b = [
                json.loads(
                    (ROOT / f"traces/{m}/E06/run-{key}.json").read_text(
                        encoding="utf-8"
                    )
                )
                for key in ["0246", "0193"]
            ]
            self.assertEqual(a["meta"]["initial"], b["meta"]["initial"])
            self.assertEqual(
                [t["request"]["letter"] for t in a["turns"]],
                [t["request"]["letter"] for t in b["turns"]],
            )
