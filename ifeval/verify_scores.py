"""Independently execute upstream evaluation_main with fixed language detector seed."""

import os
import sys
import json
import subprocess
from analyze import BASE


def check(root, m):
    out = root / "official_check" / m
    out.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, PYTHONHASHSEED="0")
    p = root / m / "responses.jsonl"
    code = 'import random,runpy;random.seed(0);from langdetect import DetectorFactory;DetectorFactory.seed=0;runpy.run_module("instruction_following_eval.evaluation_main",run_name="__main__")'
    with (out / "run.log").open("w") as log:
        subprocess.run(
            [
                sys.executable,
                "-B",
                "-c",
                code,
                "--input_data=instruction_following_eval/data/input_data.jsonl",
                "--input_response_data=" + str(p),
                "--output_dir=" + str(out),
            ],
            env=env,
            cwd=BASE,
            stdout=log,
            stderr=log,
            check=True,
        )
    for mode in ["strict", "loose"]:
        n = f"eval_results_{mode}.jsonl"
        assert (root / m / n).read_bytes() == (out / n).read_bytes()
        z = [json.loads(line) for line in (out / n).read_text().splitlines()]
        assert (
            len(z) == 541 and sum(len(x["follow_instruction_list"]) for x in z) == 834
        )
        print(
            "official",
            m,
            mode,
            sum(x["follow_all_instructions"] for x in z),
            sum(sum(x["follow_instruction_list"]) for x in z),
        )
