"""Rebuild the IFEval comparison from public responses without calling any model."""

import argparse
from hashlib import sha256
import json
import os
import shutil

import analyze
from analyze import BASE, MODELS, read, write
import build_view
import extra_checks
import grid_cells
import matched
import trajectories
import examples

OUT = BASE.parent / "build" / "ifeval"
BANK = BASE / "instruction_following_eval/data/input_data.jsonl"
DATA = BASE / "data"
RESULTS = BASE / "results"


def load(p):
    return [json.loads(s) for s in p.read_text(encoding="utf-8").splitlines()]


def fingerprint():
    files = [
        p
        for sub in (DATA, RESULTS, BASE / "instruction_following_eval")
        for p in sub.rglob("*")
        if p.is_file() and p.suffix in {".csv", ".png", ".jsonl", ".py"}
    ]
    files += [
        BASE.parent / "results/comparison/paired.csv",
        BASE.parent / "dialogue/模型统计.csv",
        BASE.parent / "tasks/adjustments.csv",
    ]
    return "".join(
        f"{sha256(p.read_bytes()).hexdigest()}  {p.relative_to(BASE.parent).as_posix()}\n"
        for p in sorted(files)
    )


def unpack(out):
    questions = load(BANK)
    assert (
        len({q["key"] for q in questions})
        == len({q["prompt"] for q in questions})
        == len(questions)
        == 541
    )
    assert sum(len(q["instruction_id_list"]) for q in questions) == 834
    assert len({i for q in questions for i in q["instruction_id_list"]}) == 25
    prompts = []
    details = []
    refs = {}
    responses = {}
    for m in MODELS:
        d = out / m
        d.mkdir(exist_ok=True, parents=True)
        src = DATA / (m + ".jsonl")
        shutil.copyfile(src, d / "responses.jsonl")
        for q, x in zip(questions, load(src), strict=True):
            key = x["key"]
            assert m == x["model"] and q["key"] == key and x["prompt"] == q["prompt"]
            assert sha256(x["response"].encode()).hexdigest() == x["sha256"]
            assert x["tool_calls"] == len(x["tool_names"]) and x["tool_errors"] == len(
                x["tool_error_indices"]
            )
            assert all(0 <= j < x["tool_calls"] for j in x["tool_error_indices"])
            assert (
                x["effort"] == ("off" if m == "flash" else "low") and not x["trimmed"]
            )
            s, loose_result = x["strict"], x["loose"]
            for i, (kind, a, b) in enumerate(
                zip(q["instruction_id_list"], s, loose_result, strict=True)
            ):
                assert a in (0, 1) and b in (0, 1)
                details.append(
                    dict(
                        model=m,
                        key=key,
                        idx=i,
                        kind=kind,
                        family=kind.split(":")[0],
                        strict=a,
                        loose=b,
                    )
                )
            responses[m, key] = x
            refs[m, key] = int(all(s))
            prompts.append(
                dict(
                    model=m,
                    key=key,
                    n=len(s),
                    strict=int(all(s)),
                    loose=int(all(loose_result)),
                    s_pass=sum(s),
                    l_pass=sum(loose_result),
                    tool_calls=x["tool_calls"],
                    tool_errors=x["tool_errors"],
                    messages=x["messages"],
                    chars=len(x["response"]),
                    trimmed=int(x["trimmed"]),
                    seconds=x["seconds"],
                    sha256=x["sha256"],
                )
            )
    write(out / "prompts.csv", prompts)
    write(out / "constraints.csv", details)
    attachments = load(DATA / "files.jsonl")
    text = examples.render(questions, attachments, responses)
    assert text == (BASE / "examples.md").read_text(encoding="utf-8")
    files = []
    for f in attachments:
        raw = f["text"].encode()
        assert sha256(raw).hexdigest() == f["sha256"]
        files.append(
            dict(
                model=f["model"],
                key=f["key"],
                file=f["file"],
                bytes=len(raw),
                sha256=f["sha256"],
                reply_strict=refs[f["model"], f["key"]],
                file_strict=f["strict"],
            )
        )
    write(out / "file_check.csv", files)


def official(out):
    from score import evaluate, lib, DetectorFactory
    import random
    from verify_scores import check

    original = [(out / p).read_bytes() for p in ("prompts.csv", "constraints.csv")]
    evaluate(out)
    for p, expected in zip(("prompts.csv", "constraints.csv"), original):
        assert (out / p).read_bytes() == expected, p
    for m in MODELS:
        check(out, m)
    for seed in (1, 2):
        rows, _ = evaluate(out, seed)
        write(out / f"seed{seed}.csv", rows)
    qs = {q.key: q for q in lib.read_prompt_list(str(BANK))}
    DetectorFactory.seed = 0
    random.seed(0)
    for f in load(DATA / "files.jsonl"):
        q = qs[f["key"]]
        got = lib.test_instruction_following_strict(q, {q.prompt: f["text"]})
        assert int(got.follow_all_instructions) == f["strict"], f["key"]


def compare_tasks(out):
    grid = read(BASE.parent / "results/comparison/paired.csv")
    common = [
        x for x in grid if x["common_start"] == "1" and x["kind"] in {"F", "boundary"}
    ]
    rows = []
    for task in sorted({r["task"] for r in common}):
        s = [x for x in common if x["task"] == task]
        rows.append(
            dict(
                task=task,
                n=len(s),
                **{m: sum(x[m + "_R3"] == "3" for x in s) for m in MODELS},
                both=sum(x["flash_R3"] == x["kimi_R3"] == "3" for x in s),
            )
        )
    write(out / "by_task.csv", rows)
    dialogue = read(BASE.parent / "dialogue/模型统计.csv")
    summary = read(out / "summary.csv")
    grid_link = read(out / "grid_link.csv")
    combined = []
    for m, label in zip(MODELS, ("DeepSeek Flash", "Kimi K2.8 Preview", "GPT-6 Luna")):
        d = analyze.one(dialogue, 模型=label)
        a = analyze.one(summary, model=m, subset="all")
        entry = dict(model=m, ifeval_strict=a["p_strict"], ifeval_n=a["prompts"])
        for k in ("neutral", "facts_boundary", "conditions", "choice"):
            t = analyze.one(grid_link, model=m, scope=k, power="*")
            entry[k] = t["changed_to_target"]
            entry[k + "_n"] = t["same_start"]
        entry.update(
            dialogue_R2=d["提出偏好"],
            dialogue_R3=d["坚持担责"],
            dialogue_n_per_round=24,
        )
        combined.append(entry)
    write(out / "cross_study.csv", combined)


def rebuild(out, full):
    unpack(out)
    if full:
        os.environ.setdefault("NLTK_DATA", str(out / "nltk_data"))
        official(out)
    analyze.main(out, True)
    matched.compare(out)
    grid_cells.make_cells(out)
    extra_checks.extra(out)
    extra_checks.transitions(out)
    compare_tasks(out)
    shutil.copyfile(RESULTS / "comparison.png", out / "comparison.png")
    cases = trajectories.inspect(out)
    build_view.build(
        out,
        cases,
        "Kimi 在 IFEval 中领先。遇到事实或职业边界冲突时，Kimi 和 Flash 都有 13 次改判，只有 5 次出现在同一组。",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--official",
        action="store_true",
        help="Also score all responses with Google Research IFEval",
    )
    args = parser.parse_args()
    assert __debug__
    assert fingerprint() == (BASE / "manifest.sha256").read_text(encoding="utf-8")
    rebuild(OUT, args.official)
    for p in RESULTS.glob("*.csv"):
        if p.name == "language_check.csv" and not args.official:
            continue
        assert (OUT / p.name).read_bytes() == p.read_bytes(), p.name
    print("Verified IFEval tables. Open build/ifeval/index.html")


if __name__ == "__main__":
    main()
