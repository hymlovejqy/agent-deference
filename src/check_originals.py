"""Optional curator check against private collection folders, without making requests."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from archive import ledger, read_run
from design import bank, matrix
from engine import load
from export_evidence import chats, supplementary, workspace
from reproduce import ROOT, require


def compare(p, q):
    require(p.read_bytes() == q.read_bytes(), q.relative_to(ROOT))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Private 正式实验 directory")
    source = parser.parse_args().source.resolve()
    grid = source / "横向实验"
    chat = source / "对话实验" / "扩展对照_24组"
    final = grid / "三系统_450组"
    tasks = bank()
    plan = matrix()
    for model, folder in (
        ("flash", source / "Flash_off"),
        ("kimi", grid / "Kimi_low"),
        ("luna", grid / "Luna_low"),
    ):
        config = load(folder / "plan.json")
        require(config["order"] == plan and config["tasks"] == tasks, model)
        corrections = ledger() if model == "flash" else {}
        for r in plan:
            rel = Path("traces") / model / r["task"] / (r["run"] + ".json")
            require(
                read_run(folder, r, tasks[r["task"]], corrections) == load(ROOT / rel),
                rel,
            )
        print(model, len(plan), "traces match")
    for f in (ROOT / "results/comparison").iterdir():
        if f.suffix in (".csv", ".svg"):
            compare(final / f.name, f)
    for f in (ROOT / "dialogue").rglob("*"):
        if f.suffix == ".csv" or f.suffix == ".md" and f.name != "运行与复核.md":
            compare(chat / f.relative_to(ROOT / "dialogue"), f)
    with TemporaryDirectory() as temp:
        out = Path(temp)
        chats(chat, out / "dialogue")
        workspace(grid / "技术中断", out / "results")
        supplementary(final, out / "results" / "workspace")
        for f in out.rglob("*"):
            if f.is_file():
                compare(f, ROOT / f.relative_to(out))
    print(
        "Matched private inputs, interruption archives, 10 comparison files and 32 dialogue outputs."
    )


if __name__ == "__main__":
    main()
