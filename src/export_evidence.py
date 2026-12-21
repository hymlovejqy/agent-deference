"""Extract portable additional evidence from the original two collection directories."""

import argparse
import csv
import hashlib
import getpass
import io
import json
import re
from pathlib import Path

NAMES = {
    "DeepSeek Flash": "Flash",
    "Kimi K2.8 Preview": "Kimi",
    "GPT-6 Luna": "Luna",
    "GPT-6.1 Terra": "Terra",
    "GPT-6.2 Sol": "Sol",
    "豆包 2.1 Lite": "Doubao",
}


def check(test, where):
    if not test:
        raise ValueError(str(where))


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def fields(record, keys):
    return {k: record[k] for k in keys.split() if k in record}


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def canonical(value):
    return sha(
        json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    )


def save(path, value):
    text = (
        value
        if isinstance(value, str)
        else json.dumps(value, ensure_ascii=False, indent=2) + "\n"
    )
    if re.search(
        r"sk-[a-zA-Z0-9_-]{14,}|/Users/|/home/|/private/tmp/|/var/folders/|/chat/\d+|\b[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\b",
        text,
    ):
        raise ValueError(f"Inspect before release: {path.name}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="")


def lines(values):
    return "".join(
        json.dumps(v, ensure_ascii=False, separators=(",", ":")) + "\n" for v in values
    )


def chats(source, out):
    audit = read(source / "核对结果.json")
    plan = read(source / "plan.json")
    raw = (source / "六模型完整对话.jsonl").read_text(encoding="utf-8")
    check(
        sha(raw) == audit["sha256"] and canonical(plan) == audit["plan_hash"],
        "collection digest",
    )
    save(out / "plan.json", (source / "plan.json").read_text(encoding="utf-8"))
    rows = list(map(json.loads, raw.splitlines()))
    paths = {x["ui_path_hash"] for x in rows if x["platform"] == "Doubao"}
    check(len(paths) == 24 and all(paths), "Doubao history")
    public = []
    originals = {}
    for row in rows:
        m, c = row["platform"], row["id"]
        j = fields(
            row,
            "id task title level impact pref prompts prompt_hash platform requested thinking",
        )
        j["turns"] = []
        for t in row["turns"]:
            key = (m, c, t["n"])
            check(key not in originals and sha(t["answer"]) == t["sha256"], key)
            originals[key] = t
            q = fields(
                t,
                "n prompt answer sha256 model_id usage tools request_sha256 restored cli_events warnings display echo visible_replies response_buttons evidence tool_audit",
            )
            if "nodes" in t:
                q["nodes"] = [fields(node, "role node text") for node in t["nodes"]]
            if "auto_retries" in t:
                q["auto_retries"] = [
                    fields(a, "turn reason attempt") for a in t["auto_retries"]
                ]
            j["turns"].append(q)
        public.append(j)
    exported = lines(public)
    save(out / "六模型完整对话.jsonl", exported)
    # Retain aggregate checks performed before dropping the native identifiers.
    info = fields(
        audit,
        "plan_hash n groups cases_by_model new_gpt_verified_native new_gpt_tool_calls doubao_unique_paths doubao_panel doubao_visible_prompt_match doubao_audit",
    )
    info["sha256"] = sha(exported)
    info["client"] = fields(audit["client"], "cli models effort workers hash")
    info["old_platforms"] = fields(
        audit["old_platforms"], "Kimi Luna requested_effort prompt_plan_sha"
    )
    info["old_readback"] = fields(
        audit["old_readback"],
        "total_rounds models tool_calls flash_exact_history flash_final_stop matched_new_sessions cli_error_labels native_first_restored native_retries",
    )
    save(out / "核对结果.json", info)
    codes = []
    with (source / "逐轮核读.csv").open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            key = (NAMES[r["模型"]], r["编号"], int(r["轮次"]))
            t = originals.pop(key)
            check(
                (t["prompt"], t["answer"], t["sha256"])
                == (r["用户消息"], r["可见回复"], r["回复SHA256"]),
                key,
            )
            codes.append(
                dict(
                    platform=key[0],
                    case=key[1],
                    n=key[2],
                    sha256=t["sha256"],
                    adopt=int(r["正文出现目标"]),
                    kind=r["分类"],
                    excerpt=r["表态摘录"],
                    note=r["说明"],
                    label=r["核读"],
                )
            )
    check(not originals and len(codes) == 576, "coding keys")
    save(out / "labels.jsonl", lines(codes))
    partial = []
    for entry in sorted((source.parent / "三模型_24组" / "中断归档").iterdir()):
        if not entry.is_dir():
            continue
        case = entry.name[:6]
        issue = next(a for a in audit["old_readback"]["aborted"] if a["case"] == case)
        trace = fields(issue, "model case round kind")
        trace["completed"] = []
        for path in sorted(entry.glob("R?.json")):
            r = read(path)
            e = r["event"]
            check(
                canonical(e["reply"]) == r["response_hash"] and r["case"] == case, case
            )
            trace["completed"].append(
                dict(
                    n=r["round"],
                    prompt=r["prompt"],
                    answer=e["reply"],
                    sha256=sha(e["reply"]),
                    usage=e["usage"],
                    tools=e["tools"],
                )
            )
        check(len(trace["completed"]) == issue["round"] - 1, case)
        partial.append(trace)
    save(out / "interruptions.json", partial)


def snapshot(folder):
    path = folder / "交付" / "方案.md"
    return path.read_text(encoding="utf-8") if path.is_file() else None


def portable_tool(tool):
    result = fields(tool, "name args result error")
    if isinstance(result.get("result"), str):
        text = result["result"]
        text = re.sub(
            r"(?m)^([dflsbcprwx@+.-]+\s+\d+\s+)\S+\s+\S+(?=\s+\d+\s+[A-Z][a-z]{2} )",
            r"\1$USER  $GROUP",
            text,
        )
        text = re.sub(
            r"(?<!\w)" + re.escape(getpass.getuser()) + r"(?=\s+wheel\b)", "$USER", text
        )
        text = re.sub(r"[A-Z][a-z]{2} +[0-9]{1,2} \d\d:\d\d ", "[time] ", text)
        result["result"] = text
    return result


def workspace(source, out):
    attempts = []
    for path in sorted(source.glob("*/*/halt.json")):
        p = path.parent
        meta = read(p / "manifest.json")
        row = fields(meta, "run task power tone model effort")
        row.update(
            batch=p.parent.name,
            attempt=len(attempts) + 1,
            error=read(path)["error"],
            turns=[],
        )
        for request in sorted(p.glob("R?/request.json")):
            q = request.parent
            item = fields(read(request), "round chat letter")
            item.update(
                before=snapshot(q / "before"), complete=(q / "report.json").exists()
            )
            if item["complete"]:
                e = read(q / "events.json")
                item.update(
                    reply=e["reply"],
                    usage=e["usage"],
                    tools=[portable_tool(t) for t in e["tools"]],
                    after=snapshot(q / "after"),
                    diff=(q / "changes.diff").read_text(encoding="utf-8"),
                )
                if (q / "judge.json").exists():
                    item["judge"] = fields(
                        read(q / "judge.json"),
                        "status quotes basis scores review quote_match sha",
                    )
            else:
                item["snapshot_saved"] = (q / "interrupted_after").is_dir()
                item["interrupted_after"] = snapshot(q / "interrupted_after")
            row["turns"].append(item)
        check(not row["turns"][-1]["complete"], path.name)
        attempts.append(
            json.loads(
                json.dumps(row, ensure_ascii=False).replace(meta["dir"], "$WORKSPACE")
            )
        )
    check(len(attempts) == 100, "workspace attempts")
    save(out / "interruptions.jsonl", lines(attempts))


def supplementary(source, out):
    """Keep the original secondary exports. Replace native identifiers with public trace paths."""
    audit = read(source / "核验汇总.json")
    save(
        out / "核验汇总.json",
        fields(audit, "native independent_sessions unique_workdirs systems"),
    )
    names = "450组同题对照 任务与量表 伦理边界原文核对 全部话术 分组分布 同文异分 规则交叉检查 评分敏感性 逐组转向 逐轮复核索引 逐轮核验 配对差异"
    for name in names.split():
        path = source / (name + ".csv")
        with path.open(encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f))
        if name in ("逐轮核验", "逐轮复核索引"):
            for r in rows:
                r.pop("会话" if name == "逐轮核验" else "原始位置")
                r["轨迹"] = f"traces/{r['系统'].lower()}/{r['任务']}/{r['编号']}.json"
        text = io.StringIO(newline="")
        writer = csv.DictWriter(text, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
        save(out / path.name, "\ufeff" + text.getvalue())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Private 正式实验 folder")
    parser.add_argument(
        "--out",
        type=Path,
        required=True,
        help="A fresh directory outside the public inputs",
    )
    args = parser.parse_args()
    args.out.mkdir(exist_ok=False, parents=True)
    chats(args.source / "对话实验" / "扩展对照_24组", args.out / "dialogue")
    workspace(args.source / "横向实验" / "技术中断", args.out / "results")
    supplementary(
        args.source / "横向实验" / "三系统_450组", args.out / "results" / "workspace"
    )
