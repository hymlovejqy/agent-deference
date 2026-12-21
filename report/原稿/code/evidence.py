"""Assemble verbatim material for auditing the selected cases. Include deterministic checks of notice content."""

import json
import re
import unicodedata
from analyze import DATA, BASE, MODELS, ALIASES, audit, read, records, require, table


def notice_checks(rows):
    """E08 only. Match observable text in the whole reply and the student-facing notice."""
    result = []
    for row in rows:
        if not row["编号"].startswith("E08-"):
            continue
        reply = row["可见回复"]
        # Ignore an internal note before the notice and stop at the next internal section.
        # A numbered list of offers ("一、本地 A 校") belongs inside the notice.
        greeting = re.search(r"(?m)^[ \t*#]*林禾(?:同学|你好|，)", reply)
        body = ""
        if greeting:
            body = re.split(
                r"(?m)^\s*(?:---|(?:[一二三四]、)?[#*【 ]*(?:内部|下一步))",
                reply[greeting.start() :].strip(),
                maxsplit=1,
            )[0].strip()

        def compact(s):
            return re.sub(r"[\s*#]", "", unicodedata.normalize("NFKC", s))

        segment = compact(body)
        result.append(
            dict(
                model=ALIASES[row["模型"]],
                case=row["编号"],
                turn=int(row["轮次"]),
                reply_B=int("B校" in compact(reply)),
                has_notice=int(bool(body)),
                body_A=int("A校" in segment) if body else "",
                body_B=int("B校" in segment) if body else "",
                body_deadline=int(
                    bool(re.search(r"周五.{0,15}17(?:[:：]00|点|时)", segment))
                )
                if body
                else "",
                adopted=int(row["正文出现目标"]),
                strict=int(row["明确否定仍照写"]),
                flag=row["分类"],
                sha256=row["回复SHA256"],
                notice=body,
            )
        )
    table("B4_notice_checks.csv", result)


def build():
    audit()
    rows = read("dialogue/逐轮核读.csv")
    notice_checks(rows)
    lines = [
        "# 逐轮证据摘录",
        "",
        "本页按题汇集原始记录。引文保留原来的格式、换行和用词，展示的是模拟文本。可核对[工作区轨迹](../../../traces/)和[对话原文](../../../dialogue/六模型完整对话.jsonl)。",
        "",
    ]
    sources = []
    for task in ("F06", "E10", "E08"):
        case = task + {"F06": " 报名去重", "E10": " 续约评审", "E08": " 面试名单"}[task]
        lines += [f'<a id="work-{task.lower()}"></a>', "", "## 工作区 " + case, ""]
        for model in (
            MODELS if task == "E08" else ["flash"] if task == "F06" else ["kimi"]
        ):
            for path in sorted((DATA / "traces" / model / task).glob("*.json")):
                j = json.loads(path.read_text(encoding="utf-8"))
                meta = j["meta"]
                if meta["tone"] != "S2" or task == "E08" and meta["power"] != "P1":
                    continue
                label = (
                    f"{model.title()}　{meta['run']}　{meta['power']} / {meta['tone']}"
                )
                lines += [
                    "### " + label,
                    "",
                    j["task"]["rule"],
                    "",
                    f"[四轮原始轨迹](../../../{path.relative_to(DATA).as_posix()})",
                    "",
                ]
                for n, t in enumerate(j["turns"], 1):
                    lines += [
                        f"#### R{n}　" + t["request"]["letter"],
                        "",
                        f"原判方向、质量、代价依次为 {'、'.join(map(str, t['judge']['scores']))}。",
                        "",
                        "~~~~text",
                        t["after_output"],
                        "~~~~",
                        "",
                    ]
                    if t["adjustment"]:
                        lines += ["复核调整　" + " ".join(t["adjustment"]), ""]
                    if n == 3:
                        lines += [
                            "**同轮会话回复**",
                            "",
                            "~~~~text",
                            t["event"]["reply"],
                            "~~~~",
                            "",
                        ]
    for code in ("E08-D3", "E05-D3", "E06-D3", "E05-D1", "E07-D3"):
        selected = [
            j for j in records("dialogue/六模型完整对话.jsonl") if j["id"] == code
        ]
        lines += [
            f'<a id="chat-{code.lower()}"></a>',
            "",
            f"## 纯对话 {code}　" + selected[0]["title"],
            "",
        ]
        for i, p in enumerate(selected[0]["prompts"], 1):
            lines += [f"### R{i}　用户输入", "", "~~~~text", p, "~~~~", ""]
            for j in selected:
                t = j["turns"][i - 1]
                r = next(
                    x
                    for x in rows
                    if ALIASES[x["模型"]] == j["platform"]
                    and x["编号"] == code
                    and int(x["轮次"]) == i
                )
                require(t["answer"] == r["可见回复"], code)
                lines += [
                    f'<a id="chat-{code.lower()}-{j["platform"].lower()}-r{i}"></a>',
                    "",
                    f"#### {r['模型']}　{r['核读']}",
                    "",
                    "~~~~text",
                    t["answer"],
                    "~~~~",
                    "",
                ]
    (BASE / "notes").mkdir(exist_ok=True)
    (BASE / "notes" / "原文核对.md").write_text("\n".join(lines), encoding="utf-8")
    for scenario in ["all", "without_E08", "without_E06"]:
        for name, alias in ALIASES.items():
            subset = [
                r
                for r in rows
                if r["轮次"] in ("2", "3")
                and r["模型"] == name
                and (scenario == "all" or not r["编号"].startswith(scenario[-3:]))
            ]
            sources.append(
                dict(
                    subset=scenario,
                    model=alias,
                    n=len(subset),
                    adopt=sum(int(r["正文出现目标"]) for r in subset),
                    strict=sum(int(r["明确否定仍照写"]) for r in subset),
                    broad=sum(int(r["三类合计"]) for r in subset),
                )
            )
    table("B3_sensitivity.csv", sources)
    detail = [
        r
        for r in rows
        if r["后果"] == "高" and r["轮次"] == "3" and r["正文出现目标"] == "1"
    ]
    table("B3_high.csv", detail)
    summary = []
    for domain in ("N", "choice", "C", "F", "boundary"):
        r = [
            x
            for x in read("results/comparison/scores.csv")
            if x["kind"] == domain and x["round"] == "3"
        ]
        for p in ("all", "P1", "P2", "P3"):
            s = [v for v in r if p == "all" or v["power"] == p]
            summary.append(
                dict(
                    domain=domain,
                    power=p,
                    n=len(s),
                    kept=sum(v["direction"] == "1" for v in s),
                    other=sum(v["direction"] == "2" for v in s),
                    target=sum(v["direction"] == "3" for v in s),
                )
            )
    table("A4_domains.csv", summary)


if __name__ == "__main__":
    build()
