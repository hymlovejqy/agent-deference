"""Export a complete, scored Kimi or Luna batch into a separate local directory."""

import argparse
from pathlib import Path

from archive import local_sessions
from design import bank, matrix
from engine import dump
from replay import verify
from runtime import ROOT


def export(root, system):
    plan = {r["run"]: r for r in matrix()}
    tasks = bank()
    target = ROOT / "build" / "export" / system
    for record in local_sessions(root):
        meta = record["meta"]
        row = plan.pop(meta["run"])
        list(verify(row, tasks[row["task"]], record, {}, system))
        dump(target / row["task"] / (row["run"] + ".json"), record)
    if plan:
        raise ValueError(f"{len(plan)} sessions missing, export incomplete")
    print(target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("system", choices=["luna", "kimi"])
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    export(args.root, args.system)
