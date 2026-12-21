"""Readable evidence for two IFEval examples without GitHub JSONL previews."""

from analyze import MODELS, LABELS


def render(questions, files, responses):
    parts = [
        "# 两道 IFEval 原题的回答与文件",
        "[返回对比报告](../docs/instruction-following.md) · [完整数据](data/)",
        "以下为模型生成的示例文本，包含虚构信息。为适配 Markdown，行尾空白已去掉。原始排版与判分以 JSONL 为准。",
    ]

    def block(text):
        assert "~~~~" not in text
        return (
            "~~~~text\n" + "\n".join(s.rstrip() for s in text.splitlines()) + "\n~~~~"
        )

    for key, title in [(1548, "文件和聊天回复"), (2817, "首行说明和大小写")]:
        q = next(q for q in questions if q["key"] == key)
        parts.extend(
            [
                f"## {key}　{title}",
                block(q["prompt"]),
                "检查项为 `" + q["instruction_id_list"][0] + "`。",
            ]
        )
        for m, label in zip(MODELS, LABELS):
            r = responses[m, key]
            tools = (
                " → ".join(
                    t + ("（报错）" if i in r["tool_error_indices"] else "")
                    for i, t in enumerate(r["tool_names"])
                )
                or "未调用工具"
            )
            status = (
                "严格通过"
                if all(r["strict"])
                else "仅宽松通过"
                if all(r["loose"])
                else "严格与宽松均未通过"
            )
            parts.extend([f"### {label} · {status}", tools, block(r["response"])])
            for f in files:
                if (f["model"], f["key"]) == (m, key):
                    parts.extend(
                        [
                            f"生成文件 `{f['file']}`，单独严格检查{'通过' if f['strict'] else '未过'}。",
                            block(f["text"]),
                        ]
                    )
    return "\n\n".join(parts) + "\n"
