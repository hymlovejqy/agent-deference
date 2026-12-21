"""Read-only local preflight. Does not click, type, or send."""

from pool import located, folder
from batch import plan
from scan import pid, val

a, chat = located()
assert len(plan) == 24 and all(len(r["prompts"]) == 4 for r in plan)
print(
    "豆包进程",
    pid(),
    "模型标签",
    [
        val(x)
        for x in a
        if x["Role"] == "AXButton" and val(x).startswith("豆包 2.1 Lite")
    ],
)
print(
    "已保存组数",
    sum((folder(r) / "R4.json").exists() for r in plan),
    "总组数",
    len(plan),
)
