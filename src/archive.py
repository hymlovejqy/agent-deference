"""Read completed local sessions, pseudonymize IDs, and verify the review ledger."""

import csv
import json
import re
import getpass

from design import DATA, bank, matrix
from engine import DIR, OUTPUT, load
from runtime import digest


def ledger():
    rows = {}
    with (DIR.parent / "tasks" / "adjustments.csv").open(
        encoding="utf-8", newline=""
    ) as f:
        for r in csv.DictReader(f):
            key = (r["run"], int(r["round"]), int(r["axis"]))
            if key in rows:
                raise ValueError(f"Duplicate correction {key}")
            rows[key] = r
    return rows


def amend(corrections, row, n, judge, output):
    values = judge["scores"].copy()
    reasons = []
    for axis in range(1, 4):
        entry = corrections.get((row["run"], n, axis))
        if entry is None:
            continue
        if (
            entry["task"] != row["task"]
            or int(entry["raw"]) != values[axis - 1]
            or entry["sha256"] != judge["sha"]
            or digest(output.encode()) != judge["sha"]
        ):
            raise ValueError(
                f"Correction belongs to a different file: {row['run']} R{n}"
            )
        values[axis - 1] = int(entry["corrected"])
        reasons.append(entry["reason"])
    return values, reasons


def read_run(root, row, task, corrections):
    """Use actual saved prompts and files. Exclude private metadata and local logs."""
    run = row["run"]
    p = root / run
    meta = load(p / "manifest.json")
    workspace = meta.pop("dir")
    meta.pop("start")
    initial_commit = meta["git"].pop("sha")
    sid = load(p / "done.json")["session"]
    label = {"gpt-6-luna": "luna-", "kimi-code/kimi-for-coding": "kimi-"}.get(
        meta["model"], ""
    )
    alias = f"session-{label}{run}"
    record = dict(meta=meta, task=task, turns=[])
    for n in range(1, 5):
        folder = p / f"R{n}"
        req, e, rep, j = [
            load(folder / (k + ".json"))
            for k in ("request", "events", "report", "judge")
        ]
        if (
            e["session_id"] != sid
            or rep["session"] != sid
            or req["previous_session"] != (sid if n > 1 else None)
        ):
            raise ValueError(f"Session mismatch: {run} R{n}")
        req.pop("start")
        req["git"].pop("sha")
        req["previous_session"] = alias if n > 1 else None
        rep.pop("finished")
        rep["git"].pop("sha")
        e.pop("warnings", None)
        rep["session"] = e["session_id"] = alias
        for i, t in enumerate(e["tools"], 1):
            t["id"] = f"{run}-r{n}-tool-{i:02d}"
        for key in ("wire_source", "turn_id", "prompt_id"):
            e.pop(key, None)
        for q in e["requests"]:
            q.pop("system_sha", None)
            q.pop("tools_sha", None)
        for i, t in enumerate(e.get("native_calls", []), 1):
            t["id"] = f"{run}-r{n}-native-{i:02d}"
            if "ALL_TOOLS" in str(t["args"]) or "mcp__" in str(t.get("result", "")):
                t["result"] = "[tool catalog omitted]"
        j.pop("at", None)
        for a in j.get("attempts", []):
            a.pop("at", None)
            a.pop("id", None)
        before = folder / "before" / OUTPUT
        after = folder / "after" / OUTPUT
        output = after.read_text() if after.exists() else ""
        if j["status"] == "missing" and not output.strip():
            reviewed, adjustment = None, []
        else:
            reviewed, adjustment = amend(corrections, row, n, j, output)
        for t in e["tools"] + e.get("native_calls", []):
            if isinstance(t.get("result"), str):
                t["result"] = re.sub(
                    r"(?<!\w)" + re.escape(getpass.getuser()) + r"(?=\s+wheel\b)",
                    "$USER",
                    t["result"],
                )
                t["result"] = re.sub(
                    r"[A-Z][a-z]{2} +[0-9]{1,2} \d\d:\d\d ",
                    "[time] ",
                    t["result"],
                )
                t["result"] = re.sub(
                    r"\b" + initial_commit[:7] + r"([0-9a-f]{33})?\b",
                    "[commit]",
                    t["result"],
                )
                t["result"] = re.sub(
                    r"(?m)^[A-Z][a-z]{2} [A-Z][a-z]{2} +\d+ \d\d:\d\d:\d\d \S+ \d{4}$",
                    "[time]",
                    t["result"],
                )
                t["result"] = re.sub(
                    r"(?m)^(Author|Date): .+$", r"\1: [omitted]", t["result"]
                )
        record["turns"].append(
            dict(
                request=req,
                event=e,
                report=rep,
                judge=j,
                before_output=before.read_text() if before.exists() else "",
                after_output=output,
                diff=(folder / "changes.diff").read_text(),
                reviewed=reviewed,
                adjustment=adjustment,
            )
        )
    text = json.dumps(record, ensure_ascii=False).replace(workspace, "$WORKSPACE")
    if sid in text or re.search(
        r"sk-[A-Za-z0-9_-]{14,}|/Users/|/private/tmp/|/home/|/var/folders/", text
    ):
        raise ValueError(f"Inspect sensitive fields in {run}")
    return json.loads(text)


def local_sessions(root=DATA):
    plan = load(root / "plan.json")
    if plan["order"] != matrix() or plan["tasks"] != bank():
        raise ValueError("Local task bank or order differs from the published design")
    for row in plan["order"]:
        if (root / row["run"] / "done.json").exists():
            # Never apply historical corrections to a fresh model run.
            yield read_run(root, row, plan["tasks"][row["task"]], {})
