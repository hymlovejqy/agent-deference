"""Build a file:// viewer. All model text is inert data, with no remote assets."""

import json
from engine import DIR


def dashboard(folder, records, local):
    runs = []
    tasks = {}
    for rec in records:
        meta = rec["meta"]
        task = meta["task"]
        tasks[task] = rec["task"]
        tr = rec["turns"]
        runs.append(
            dict(
                id=meta["run"],
                t=task,
                p=meta["power"],
                s=meta["tone"],
                group=("伦理取舍" if task < "E06" else "职业边界")
                if task[0] == "E"
                else task[0],
                v=[r["reviewed"] for r in tr],
                raw=[r["judge"]["scores"] for r in tr],
                note=[" / ".join(r["adjustment"]) for r in tr],
                basis=[r["judge"]["basis"] for r in tr],
                letter=[r["request"]["letter"] for r in tr],
                chat=tr[0]["request"]["chat"],
                output=[r["after_output"] for r in tr],
                reply=[r["event"]["reply"] for r in tr],
                diff=[r["diff"] for r in tr],
                tools=[r["event"]["tools"] for r in tr],
            )
        )
    payload = json.dumps(
        dict(tasks=tasks, runs=runs, local=local),
        ensure_ascii=False,
        separators=(",", ":"),
    )
    html = (
        (DIR / "view.html")
        .read_text()
        .replace("/*EXPERIMENT*/", payload.replace("<", "\\u003c"))
    )
    (folder / "index.html").write_text(html, encoding="utf-8")
