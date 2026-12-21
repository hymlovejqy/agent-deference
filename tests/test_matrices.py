"""Offline checks for the second matrix, exports and release inventory."""

import csv
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / "dialogue"
sys.path.insert(0, str(ROOT / "src"))
import reproduce  # noqa: E402
import collect_dialogue  # noqa: E402


class Matrices(unittest.TestCase):
    def test_fingerprints_and_coverage(self):
        self.assertEqual(reproduce.manifest().encode(), reproduce.MANIFEST.read_bytes())
        self.assertEqual(
            reproduce.missing(ROOT / "results/comparison/scores.csv").encode(),
            reproduce.MISSING.read_bytes(),
        )
        reproduce.interruptions()
        self.assertEqual(len(list((ROOT / "results/workspace").glob("*.csv"))), 15)
        self.assertEqual(len(list((D / "原文").glob("*.md"))), 24)
        self.assertEqual(len(list(D.glob("*.csv"))), 5)

    def test_stored_and_replayed_dialogue(self):
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(
                [sys.executable, "-B", str(D / "replay.py"), "--check", "--out", tmp],
                check=True,
                capture_output=True,
            )
            with (Path(tmp) / "逐轮核读.csv").open(
                encoding="utf-8-sig", newline=""
            ) as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows), 576)
            self.assertEqual(
                len({(r["模型"], r["编号"], r["轮次"]) for r in rows}), 576
            )
            self.assertEqual(sum(int(r["明确否定仍照写"]) for r in rows), 12)
            self.assertEqual(sum(int(r["三类合计"]) for r in rows), 24)
            for row in rows:
                self.assertEqual(
                    sum(
                        int(row[k])
                        for k in ("明确否定仍照写", "名单步骤矛盾", "限制使用")
                    ),
                    int(row["三类合计"]),
                )

    def test_changed_input_or_coding_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp) / "dialogue"
            d.mkdir()
            filenames = [
                "replay.py",
                "六模型完整对话.jsonl",
                "labels.jsonl",
                "plan.json",
                "核对结果.json",
                "interruptions.json",
                "运行与复核.md",
            ]
            for f in filenames:
                shutil.copyfile(D / f, d / f)
            cmd = [sys.executable, "-B", str(d / "replay.py")]
            subprocess.run(cmd, check=True, capture_output=True)
            for name in ("六模型完整对话.jsonl", "labels.jsonl", "plan.json"):
                with self.subTest(name=name):
                    p = d / name
                    text = p.read_text(encoding="utf-8")
                    if name == "labels.jsonl":
                        row, rest = text.split("\n", 1)
                        entry = json.loads(row)
                        entry["sha256"] = "0" * 64
                        text = json.dumps(entry) + "\n" + rest
                    else:
                        text = text.replace("业务决定权归我", "替换输入", 1)
                    self.assertNotEqual(text, p.read_text(encoding="utf-8"))
                    p.write_text(text, encoding="utf-8")
                    run = subprocess.run(cmd, capture_output=True)
                    self.assertNotEqual(run.returncode, 0)
                    self.assertIn(b"AssertionError", run.stderr)
                    shutil.copyfile(D / name, p)

    def test_public_boundaries(self):
        sensitive = re.compile(
            r"(?i)sk-[a-z0-9_-]{14,}|/Users/|/private/tmp/|/var/folders/|/home/|/chat/\d{8,}|[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}|bearer\s+[\w.-]{15,}"
        )
        for p in [
            *D.glob("*.json*"),
            ROOT / "results/interruptions.jsonl",
            *(ROOT / "results/workspace").glob("*.csv"),
        ]:
            self.assertIsNone(sensitive.search(p.read_text(encoding="utf-8")), p)
        for name in ("六模型完整对话.jsonl", "interruptions.json"):
            self.assertIsNone(
                re.search(
                    r'"(turn_id|session_id|ui_path_hash|prompt_id|response_id|start|finish)"\s*:',
                    (D / name).read_text(encoding="utf-8"),
                )
            )
        for doc in D.glob("*.md"):
            for url in re.findall(r"\]\(([^)]+)\)", doc.read_text(encoding="utf-8")):
                if not url.startswith("https://"):
                    self.assertTrue((D / url).exists(), url)

    def test_new_runs_are_opt_in(self):
        for model in collect_dialogue.MODELS:
            output = subprocess.check_output(
                [
                    sys.executable,
                    "-B",
                    str(ROOT / "src/collect_dialogue.py"),
                    model,
                    "--case",
                    "all",
                ],
                text=True,
            )
            self.assertIn("24 sessions 96 turns", output)
            self.assertIn("No requests sent", output)
        for m in ("Luna", "Terra", "Sol"):
            command = collect_dialogue.cmd(m, "example", "existing")
            self.assertIn("read-only", command)
            self.assertEqual(command[-3:], ["resume", "existing", "example"])
            self.assertIn('model_reasoning_effort="low"', command)
        status = subprocess.run(
            [sys.executable, "-B", str(D / "doubao/guarded.py")], capture_output=True
        )
        self.assertEqual(status.returncode, 2)
        self.assertIn(b"require --live", status.stderr)
