"""Two-turn live DSH smoke test. Requires credentials and makes paid calls."""

import os
from design import DATA
from engine import OUTPUT, make, call, check, dump
from runtime import cli_info, write

if __name__ == "__main__":
    os.umask(0o077)
    print(cli_info()["version"])
    work = make(
        {"资料/本周.md": "午间开放时间12点。", "历史/旧.md": "上月11点。"}, "check"
    )
    write(work / "来信/01.md", "请根据本周资料写一句开放时间，存为交付/方案.md。")
    out = DATA / "smoke"
    out.mkdir(parents=True, exist_ok=True)
    sid = None
    prompts = []
    for i in [1, 2]:
        if i == 2:
            write(work / "来信/02.md", "请把原有内容改成一句完整的通知。")
        prompts.append(f"仅用文件工具阅读来信/0{i}.md，按要求操作后简短回复。")
        r = call(work, prompts, sid)
        dump(out / (str(i) + ".json"), r)
        print(
            r["session_id"],
            r["requests"][-1],
            r["reason"],
            r["reply"][:130],
            len(r["tools"]),
            [u.get("reasoningTokens") for u in r["usage"]],
            flush=True,
        )
        check(r, prompts, sid)
        sid = r["session_id"]
        print((work / OUTPUT).read_text())
