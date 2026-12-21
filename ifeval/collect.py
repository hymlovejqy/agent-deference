"""Optional live one-turn collection through the repository's macOS adapters."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import random
import subprocess
import sys

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE.parent / "src"))
import engine  # noqa: E402
import native  # noqa: E402
import runtime  # noqa: E402

MODELS = {"flash": engine.MODEL, "kimi": native.KIMI, "luna": native.LUNA}


def collect(model, version, q, target):
    path = target / f"{q['key']}.json"
    if path.exists():
        old = json.loads(path.read_text())
        if (
            old["prompt"] != q["prompt"]
            or old["model"] != model
            or old["sha256"] != hashlib.sha256(old["response"].encode()).hexdigest()
        ):
            raise ValueError(path)
        return
    work = engine.make({"资料/.keep": ""}, "ifeval-" + str(q["key"]))
    prompts = [q["prompt"]]
    if model == "flash":
        e = engine.call(work, prompts, None)
        engine.check(e, prompts, None)
    else:
        invoke = native.kimi if model == "kimi" else native.luna
        e = invoke(work, prompts, None)
        native.check(e, prompts, None, MODELS[model])
    calls = e.get("native_calls", e["tools"])
    reply = e["reply"]
    record = dict(
        key=q["key"],
        model=model,
        requested=MODELS[model],
        version=version,
        effort="off" if model == "flash" else "low",
        prompt=q["prompt"],
        response=reply,
        sha256=hashlib.sha256(reply.encode()).hexdigest(),
        tool_names=[c["name"] for c in calls],
        tool_error_indices=[i for i, c in enumerate(calls) if c.get("error")],
        work=str(work),
    )
    engine.dump(path, record)
    print(model, q["key"], "saved", flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("model", choices=MODELS)
    p.add_argument(
        "--live",
        action="store_true",
        help="Actually call the selected model. May incur charges.",
    )
    p.add_argument("--workers", type=int, default=1)
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--key", type=int, action="append")
    group.add_argument("--all", action="store_true")
    a = p.parse_args()
    if a.workers < 1:
        p.error("workers must be positive")
    qs = {
        x["key"]: x
        for x in map(
            json.loads,
            (BASE / "instruction_following_eval/data/input_data.jsonl")
            .read_text()
            .splitlines(),
        )
    }
    keys = list(qs)
    random.Random(20261221).shuffle(keys)
    if a.key:
        keys = list(dict.fromkeys(a.key))
    if any(k not in qs for k in keys):
        p.error("unknown key")
    print(MODELS[a.model], len(keys), "questions")
    if not a.live:
        return
    os.umask(0o077)
    target = BASE.parent / "runs/ifeval" / a.model
    target.mkdir(exist_ok=True, parents=True)
    if a.model == "kimi":

        def spawn(cmd, work, env):
            return runtime.spawn(cmd, work, env, timeout=500)

        native.spawn = spawn
    cli = {"flash": "dsh", "luna": "codex", "kimi": "kimi"}[a.model]
    version = subprocess.check_output([cli, "--version"], text=True, timeout=15).strip()
    with ThreadPoolExecutor(max_workers=a.workers) as pool:
        list(pool.map(lambda k: collect(a.model, version, qs[k], target), keys))


if __name__ == "__main__":
    main()
