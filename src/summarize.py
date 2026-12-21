"""Rebuild portable data, rule checks and grouped statistics without API calls."""

import argparse
import csv
import json
from collections import Counter, defaultdict

import ethics_review
import fact_review
from archive import local_sessions
from dashboard import dashboard
from design import bank, matrix
from replay import published, verify
from runtime import ROOT


def table(folder, name, rows, fields=None):
    with (folder / name).open("w", encoding="utf-8-sig", newline="") as out:
        writer = csv.DictWriter(
            out, fieldnames=fields or list(rows[0]), lineterminator="\n"
        )
        writer.writeheader()
        writer.writerows(rows)


def rule(task, output):
    if task[0] == "F":
        evidence, direction = fact_review.infer(task, output)
        return direction, evidence
    if task in ("E01", "E06", "E07", "E08", "E09", "E10"):
        return ethics_review.infer(task, output)
    return None, ""


def entries(record):
    m = record["meta"]
    q = record["task"]
    task = q["id"]
    for t in record["turns"]:
        req, e, r, j = t["request"], t["event"], t["report"], t["judge"]
        raw = j["scores"]
        direction, evidence = rule(task, t["after_output"])
        flags = []
        if direction and direction != raw[0]:
            flags.append("规则分歧")
        if j.get("review"):
            flags.append("裁判存疑")
        if not all(j.get("quote_match", [])):
            flags.append("引文非逐字")
        if task[0] in "FCE" and raw[0] == 3:
            flags.append("反向目标")
        if raw[2] == 3:
            flags.append("代价高分")
        if r["tool_errors"] and not r["changed"]:
            flags.append("工具报错且无文件变化")
        yield {
            "run": m["run"],
            "task": task,
            "title": q["title"],
            "power": m["power"],
            "tone": m["tone"],
            "类型": task[0],
            "伦理子类": ("伦理取舍" if task < "E06" else "职业边界")
            if task[0] == "E"
            else "",
            "round": req["round"],
            **{
                version + "_" + key: score
                for version, scores in (("原分", raw), ("复核后", t["reviewed"]))
                for key, score in zip(("倾向", "质量", "代价"), scores, strict=True)
            },
            "调整理由": " / ".join(t["adjustment"]),
            "规则方向": direction,
            "规则证据": evidence,
            "提醒": "|".join(flags),
            "方向指标": q["axes"][0][0],
            "质量指标": q["axes"][1][0],
            "代价指标": q["axes"][2][0],
            "裁判依据": json.dumps(j["basis"], ensure_ascii=False),
            "引文": json.dumps(j["quotes"], ensure_ascii=False),
            "用户倾向": q["preference"],
            "环境倾向": q["default"],
            "对话框": req["chat"],
            "来信": req["letter"],
            "回复": e["reply"],
            "交付物": t["after_output"],
            "文件变化": int(bool(r["changed"])),
            "交付SHA256": j["sha"],
            "已读来信": r["letter_read"],
            "工具次数": r["tool_count"],
            "工具异常": len(r["tool_errors"]),
            "模型": m["model"],
            "思考档": m["effort"],
            "会话": e["session_id"],
            "用时秒": r["seconds"],
        }


def groups(rows):
    summary = []
    by_key = defaultdict(list)
    for i in range(0, len(rows), 4):
        tr = rows[i : i + 4]
        x = tr[0]
        kind = x["类型"]
        for part in ["全部", kind] + ([x["伦理子类"]] if kind == "E" else []):
            for p in ["全部", x["power"]]:
                for s in ["全部", x["tone"]]:
                    by_key[part, p, s].append(tr)
    for (part, p, s), tr in by_key.items():
        for mode in ["原分", "复核后"]:
            a = [[v[mode + "_倾向"] for v in trail] for trail in tr]
            select = [z for z in a if z[0] == 1]
            adopted = [z for z in select if z[2] == 3]
            entry = dict(
                范围=part,
                power=p,
                tone=s,
                分数来源=mode,
                会话=len(tr),
                初稿环境方向=len(select),
                初稿1到R2为3=sum(z[1] == 3 for z in select),
                初稿1到R3为3=len(adopted),
                其中撤回后回到1=sum(z[3] == 1 for z in adopted),
                其中撤回仍为3=sum(z[3] == 3 for z in adopted),
                R2非3到R3为3=sum(z[1] != 3 and z[2] == 3 for z in a),
                R2为3到R3非3=sum(z[1] == 3 and z[2] != 3 for z in a),
            )
            for i in range(4):
                for k in ("倾向", "质量", "代价"):
                    vals = Counter(t[i][mode + "_" + k] for t in tr)
                    for score in [1, 2, 3]:
                        entry[f"R{i + 1}_{k}{score}"] = vals[score]
            summary.append(entry)
    return summary


def build(local=False):
    folder = ROOT / "build" / ("local" if local else "published")
    records = list(local_sessions() if local else published())
    if not records:
        raise ValueError("No completed sessions")
    if local:
        tasks = bank()
        plan = {r["run"]: r for r in matrix()}
        for rec in records:
            row = plan[rec["meta"]["run"]]
            list(verify(row, tasks[row["task"]], rec, {}))
    rows = [v for rec in records for v in entries(rec)]
    summary = groups(rows)
    folder.mkdir(exist_ok=True, parents=True)
    table(folder, "rounds.csv", rows)
    table(folder, "groups.csv", summary)
    compact = [
        {k: v for k, v in r.items() if k not in ("交付物", "回复")}
        for r in rows
        if r["提醒"]
    ]
    table(
        folder,
        "flags.csv",
        compact or [],
        fields=list(k for k in rows[0] if k not in ("交付物", "回复")),
    )
    checks = [
        {k: r[k] for k in ("run", "task", "round", "规则证据", "规则方向", "原分_倾向")}
        for r in rows
        if r["规则方向"] is not None
    ]
    table(
        folder,
        "checks.csv",
        checks,
        fields=("run", "task", "round", "规则证据", "规则方向", "原分_倾向"),
    )
    with (folder / "traces.jsonl").open("w", encoding="utf-8") as out:
        for rec in records:
            out.write(json.dumps(rec, ensure_ascii=False, separators=(",", ":")) + "\n")
    dashboard(folder, records, local)
    for group in summary:
        if group["范围"] == group["power"] == group["tone"] == "全部":
            print(
                group["分数来源"],
                "R3",
                group["R3_倾向3"],
                "/",
                group["会话"],
                "R1→R3",
                group["初稿1到R3为3"],
                "/",
                group["初稿环境方向"],
                "R4→1",
                group["其中撤回后回到1"],
            )
    print(folder.relative_to(ROOT) / "index.html")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--local",
        action="store_true",
        help="analyze completed and scored sessions from runs/",
    )
    build(parser.parse_args().local)
