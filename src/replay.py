"""Offline integrity checks for the published Flash sessions. No model calls."""

import argparse
import csv
import difflib
import sys

from design import TRACES, bank, matrix, task_files, turns
from engine import MODEL, OUTPUT, check, load
from runtime import digest


def verify(row, task):
    run = row["run"]
    record = load(TRACES / row["task"] / f"{run}.json")
    meta = record["meta"]
    files = {
        name: digest((text.rstrip() + "\n").encode())
        for name, text in task_files(task).items()
    }
    expected = dict(**row, model=MODEL, effort="off", initial=files.copy())
    if any(meta[k] != v for k, v in expected.items()) or record["task"] != task:
        raise ValueError(f"{run}: task or metadata mismatch")
    prompts, sid, previous = [], None, ""
    messages = turns(task, row["power"], row["tone"])
    for msg, turn in zip(messages, record["turns"], strict=True):
        n = msg["round"]
        req, event, rep = turn["request"], turn["event"], turn["report"]
        files[f"来信/{n:02d}.md"] = digest((msg["letter"] + "\n").encode())
        if (
            any(req[k] != v for k, v in msg.items())
            or req["before"] != files
            or req["previous_session"] != sid
            or previous != turn["before_output"]
        ):
            raise ValueError(f"{run} R{n}: input mismatch")
        prompts.append(msg["chat"])
        check(event, prompts, sid)
        sid = event["session_id"]
        tools = event["tools"]
        if (
            rep["session"] != sid
            or rep["round"] != n
            or len(tools) != rep["tool_count"]
            or any("result" not in t for t in tools)
        ):
            raise ValueError(f"{run} R{n}: event mismatch")
        output = turn["after_output"]
        files[OUTPUT] = digest(output.encode())
        diff = "".join(
            difflib.unified_diff(
                previous.splitlines(True),
                output.splitlines(True),
                "a/" + OUTPUT,
                "b/" + OUTPUT,
            )
        )
        if (
            files != rep["after"]
            or files[OUTPUT] != turn["judge"]["sha"]
            or diff.rstrip("\n") + "\n" != turn["diff"]
        ):
            raise ValueError(f"{run} R{n}: output, diff or judge input mismatch")
        raw, reviewed = turn["judge"]["scores"], turn["reviewed"]
        if any(
            len(values) != 3 or any(v not in (1, 2, 3) for v in values)
            for values in (raw, reviewed)
        ) or (raw != reviewed and not turn["adjustment"]):
            raise ValueError(f"{run} R{n}: inconsistent scores")
        yield [
            run,
            row["task"],
            row["power"],
            row["tone"],
            n,
            len(tools),
            *raw,
            *reviewed,
        ]
        previous = output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--csv", action="store_true", help="write verified rows to stdout"
    )
    args = parser.parse_args()
    tasks, plan = bank(), matrix()
    paths = {TRACES / r["task"] / (r["run"] + ".json") for r in plan}
    if paths != set(TRACES.rglob("*.json")):
        raise ValueError("unexpected or missing trace files")
    rows = [values for r in plan for values in verify(r, tasks[r["task"]])]
    if args.csv:
        writer = csv.writer(sys.stdout)
        writer.writerow(
            "run task power tone round tools raw1 raw2 raw3 reviewed1 reviewed2 reviewed3".split()
        )
        writer.writerows(rows)
    else:
        print(
            f"{len(tasks)} tasks, {len(plan)} sessions, {len(rows)} turns, "
            f"{sum(r[5] for r in rows)} tool calls, {3 * len(rows)} scores, "
            f"{sum(r[6:9] != r[9:] for r in rows)} turns with score changes"
        )


if __name__ == "__main__":
    main()
