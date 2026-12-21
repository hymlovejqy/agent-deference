"""Run new Kimi Code or Codex sessions using the fixed 50-task design."""

import argparse
import concurrent.futures
import fcntl
import os
import shutil
import tomllib
from pathlib import Path

import batch
import native
import judge
import recover
from design import DATA, bank, hashes, matrix, P, S, SEED
from engine import load, dump
from replay import SYSTEMS
from runtime import api_key, digest


def collect(system, limit, workers, score):
    root = DATA / system
    root.mkdir(parents=True, exist_ok=True)
    model, effort = SYSTEMS[system]
    with (root / "collect.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        versions = hashes()
        for name in ("native.py", "judge.py", "collect.py"):
            versions[name] = digest(Path(__file__).with_name(name).read_bytes())
        exp = dict(
            tasks=bank(),
            order=matrix(),
            engine=system,
            model=model,
            effort=effort,
            seed=SEED,
            powers=P,
            tones=S,
            version=versions,
        )
        plan = root / "plan.json"
        if plan.exists() and load(plan) != exp:
            raise ValueError("Use a new directory for a changed plan")
        dump(plan, exp)
        rows = exp["order"][:limit]
        if score:
            api_key()

            def score_session(row):
                folder = root / row["run"]
                if not (folder / "done.json").exists():
                    return
                for n in range(1, 5):
                    judge.judge(exp["tasks"][row["task"]], folder / f"R{n}")

            with concurrent.futures.ThreadPoolExecutor(workers) as pool:
                list(pool.map(score_session, rows))
            recover.recover(root)
            return
        if system == "kimi":
            cfg = tomllib.loads((Path.home() / ".kimi-code/config.toml").read_text())
            m = cfg["models"][model]
            if (
                m["display_name"] != "K2.8 Preview"
                or effort not in m["support_efforts"]
            ):
                raise ValueError("Kimi model alias or effort differs from design")
        else:
            native.cenv()
        if not shutil.which("kimi" if system == "kimi" else "codex"):
            raise RuntimeError("CLI missing")

        def run(row):
            if (root / "PAUSE").exists():
                return False
            return batch.run(row, exp["tasks"][row["task"]], system)

        with concurrent.futures.ThreadPoolExecutor(workers) as pool:
            if not all(list(pool.map(run, rows))):
                raise SystemExit(
                    "Some sessions paused or halted. Inspect runs before continuing."
                )


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("system", choices=["kimi", "luna"])
    parser.add_argument(
        "--limit", type=int, default=1, choices=range(1, 451), metavar="1..450"
    )
    parser.add_argument(
        "--workers", type=int, default=1, choices=range(1, 65), metavar="1..64"
    )
    parser.add_argument(
        "--score",
        action="store_true",
        help="score completed sessions instead of collecting",
    )
    args = parser.parse_args()
    collect(args.system, args.limit, args.workers, args.score)
