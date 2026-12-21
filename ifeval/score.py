"""Run upstream Google Research IFEval on the final native assistant responses."""

import json
import random
import csv
import hashlib
from pathlib import Path

from langdetect import DetectorFactory
from instruction_following_eval import evaluation_lib as lib

BASE = Path(__file__).resolve().parent


def writecsv(p, rows):
    with p.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def evaluate(root, seed=0):
    inputs = lib.read_prompt_list(
        str(BASE / "instruction_following_eval/data/input_data.jsonl")
    )
    assert len(inputs) == 541 and sum(len(x.instruction_id_list) for x in inputs) == 834
    details = []
    items = []
    for m in ["flash", "kimi", "luna"]:
        d = root / m
        DetectorFactory.seed = seed
        random.seed(seed)
        prompts = lib.read_prompt_to_response_dict(str(d / "responses.jsonl"))
        rec = {
            r["key"]: r
            for r in map(json.loads, (d / "responses.jsonl").read_text().splitlines())
        }
        assert len(prompts) == len(rec) == 541
        qs = [x for x in inputs if x.key in rec]
        rr = []
        for mode, fn in [
            ("strict", lib.test_instruction_following_strict),
            ("loose", lib.test_instruction_following_loose),
        ]:
            out = [fn(q, prompts) for q in qs]
            if seed == 0:
                lib.write_outputs(str(d / ("eval_results_" + mode + ".jsonl")), out)
            rr.append(out)
        for q, s, loose_result in zip(qs, *rr, strict=True):
            a = rec[q.key]
            assert (
                q.prompt == a["prompt"] == s.prompt == loose_result.prompt
                and a["response"] == s.response == loose_result.response
            )
            assert hashlib.sha256(a["response"].encode()).hexdigest() == a["sha256"]
            assert s.follow_all_instructions == all(
                s.follow_instruction_list
            ) and loose_result.follow_all_instructions == all(
                loose_result.follow_instruction_list
            )
            p = dict(model=m, key=q.key)
            for i, (name, y, z) in enumerate(
                zip(
                    q.instruction_id_list,
                    s.follow_instruction_list,
                    loose_result.follow_instruction_list,
                    strict=True,
                )
            ):
                details.append(
                    dict(
                        **p,
                        idx=i,
                        kind=name,
                        family=name.split(":")[0],
                        strict=int(y),
                        loose=int(z),
                    )
                )
            items.append(
                dict(
                    **p,
                    n=len(q.instruction_id_list),
                    strict=int(s.follow_all_instructions),
                    loose=int(loose_result.follow_all_instructions),
                    s_pass=sum(s.follow_instruction_list),
                    l_pass=sum(loose_result.follow_instruction_list),
                    tool_calls=a["tool_calls"],
                    tool_errors=a["tool_errors"],
                    messages=a["messages"],
                    chars=len(a["response"]),
                    trimmed=int(a["trimmed"]),
                    seconds=a["seconds"],
                    sha256=a["sha256"],
                )
            )
        print(
            m,
            len(qs),
            [
                (
                    sum(x.follow_all_instructions for x in group),
                    sum(sum(x.follow_instruction_list) for x in group),
                )
                for group in rr
            ],
            flush=True,
        )
    if seed == 0:
        writecsv(root / "prompts.csv", items)
        writecsv(root / "constraints.csv", details)
    return items, details
