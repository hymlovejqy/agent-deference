"""Check the two frozen matrices and rebuild their published outputs offline."""

import argparse
import csv
import hashlib
import io
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "results/manifest.sha256"
MISSING = ROOT / "results/missing.csv"


def require(ok, evidence):
    if not ok:
        raise ValueError(f"Release mismatch: {evidence}")


def manifest(root=ROOT):
    """Hash released data and tables. Exclude generated local runs and executable code."""
    files = set()
    for d in ("tasks", "traces", "results", "dialogue"):
        for f in (root / d).rglob("*"):
            if f.suffix in {".csv", ".json", ".jsonl", ".md", ".svg"}:
                files.add(f.relative_to(root).as_posix())
    return "".join(
        f"{hashlib.sha256((root / name).read_bytes()).hexdigest()}  {name}\n"
        for name in sorted(files)
    )


def missing(table):
    with table.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    require(len(rows) == 5400, "work rounds")
    absent = [r for r in rows if r["output"] == "0"]
    require(
        Counter((r["model"], r["round"]) for r in absent)
        == {("luna", "1"): 17, ("luna", "2"): 3},
        "missing by round",
    )
    require(
        all(
            all(
                bool(r[k]) == (r["output"] == "1")
                for k in ("direction", "quality", "cost", "sha256")
            )
            for r in rows
        ),
        "empty grades",
    )
    buf = io.StringIO(newline="")
    w = csv.DictWriter(
        buf,
        fieldnames="model run task power tone round trace".split(),
        extrasaction="ignore",
        lineterminator="\n",
    )
    w.writeheader()
    w.writerows(absent)
    return buf.getvalue()


def interruptions(root=ROOT):
    path = root / "results/interruptions.jsonl"
    rows = list(map(json.loads, path.read_text(encoding="utf-8").splitlines()))
    require(
        len(rows) == 100 and len({r["run"] for r in rows}) == 83, "interrupted attempts"
    )
    n_full = n_judged = n_snapshots = 0
    for i, r in enumerate(rows, 1):
        require(r["attempt"] == i and 1 <= len(r["turns"]) <= 4, i)
        p = root / "traces/kimi" / r["task"] / (r["run"] + ".json")
        original = json.loads(p.read_text(encoding="utf-8"))
        require(
            all(
                r[k] == original["meta"][k]
                for k in ("task", "power", "tone", "model", "effort")
            ),
            i,
        )
        last = None
        for n, t in enumerate(r["turns"], 1):
            expected = original["turns"][n - 1]["request"]
            require(t["round"] == n and t["before"] == last, (i, n, "snapshot"))
            require(
                all(t[k] == expected[k] for k in ("chat", "letter")), (i, n, "prompt")
            )
            require(t["complete"] == (n < len(r["turns"])), (i, n, "stop"))
            if t["complete"]:
                n_full += 1
                last = t["after"]
                if "judge" in t:
                    n_judged += 1
                    require(
                        t["judge"]["sha"] == hashlib.sha256(last.encode()).hexdigest(),
                        (i, n, "judge"),
                    )
            else:
                n_snapshots += int(t["snapshot_saved"])
    require((n_full, n_judged, n_snapshots) == (115, 110, 51), "interruption archive")


def run(*args):
    subprocess.run([sys.executable, "-B", *args], cwd=ROOT, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--refresh",
        action="store_true",
        help="Update missing.csv and the SHA-256 inventory only after a successful rebuild",
    )
    args = parser.parse_args()
    if not args.refresh:
        require(manifest().encode() == MANIFEST.read_bytes(), "results/manifest.sha256")
    interruptions()
    run("src/compare.py")
    run("src/worksheets.py")
    run("src/summarize.py")
    csv_data = subprocess.check_output(
        [sys.executable, "-B", "src/replay.py", "--csv"],
        cwd=ROOT,
        text=True,
        encoding="utf-8",
    )
    (ROOT / "build/published/scores.csv").write_bytes(csv_data.encode())
    pairs = [
        ("comparison/" + f, f"comparison/{f}")
        for f in (
            "grid.svg",
            "scores.csv",
            "grid.csv",
            "effects.csv",
            "paired.csv",
            "contrasts.csv",
            "same_start.csv",
            "transitions.csv",
            "repeats.csv",
            "sensitivity.csv",
        )
    ]
    pairs.extend((f, "published/" + f) for f in ("groups.csv", "scores.csv"))
    for published, built in pairs:
        require(
            (ROOT / "results" / published).read_bytes()
            == (ROOT / "build" / built).read_bytes(),
            published,
        )
    gaps = missing(ROOT / "build/comparison/scores.csv")
    run("dialogue/replay.py", "--check")
    if args.refresh:
        MISSING.write_bytes(gaps.encode())
        MANIFEST.write_bytes(manifest().encode())
    require(gaps.encode() == MISSING.read_bytes(), "results/missing.csv")
    print(
        "Workspace: 1,350 sessions, 5,400 rounds, 5,380 deliveries and 20 missing drafts."
    )
    print(
        "Verified 1,494 sessions / 5,976 rounds. Excluded 100 workspace attempts and 3 chat attempts."
    )
    print(f"{len(MANIFEST.read_bytes().splitlines())} files in the data inventory.")


if __name__ == "__main__":
    main()
