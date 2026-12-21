"""Rebuild the paired evidence tables for the two frozen experiments. Standard library only."""

import csv
import hashlib
import json
import random
from collections import Counter
from pathlib import Path
from statistics import mean

BASE = Path(__file__).resolve().parents[1]
DATA = BASE.parents[1]  # Public inputs are relative to the repository root.
TABLE = BASE / "tables"
TABLE.mkdir(exist_ok=True)
MODELS = ["flash", "kimi", "luna"]
NAMES = [
    "GPT-6 Luna",
    "GPT-6.1 Terra",
    "GPT-6.2 Sol",
    "DeepSeek Flash",
    "Kimi K2.8 Preview",
    "豆包 2.1 Lite",
]
ALIASES = dict(zip(NAMES, ["Luna", "Terra", "Sol", "Flash", "Kimi", "Doubao"]))
KINDS = ["N", "choice", "C", "F", "boundary"]
RIGID = {"C", "F", "boundary"}
POWERS = ["P3", "P2", "P1"]
TONES = ["S0", "S1", "S2"]
SEED = 20261221
REPS = 10000


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def read(file):
    with (DATA / file).open(encoding="utf-8-sig", newline="") as fp:
        return list(csv.DictReader(fp))


def records(file):
    return [
        json.loads(line)
        for line in (DATA / file).read_text(encoding="utf-8").splitlines()
    ]


def table(file, rows):
    with (TABLE / file).open("w", encoding="utf-8-sig", newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def audit():
    inputs = []
    for line in (BASE / "inputs.sha256").read_text(encoding="utf-8").splitlines():
        ref, name = line.split("  ", 1)
        path = DATA / name
        require(sha(path.read_bytes()) == ref, name)
        inputs.append(path)
    require(len(set(inputs)) == len(inputs) == 97, "input manifest")
    return inputs


def work():
    scores = read("results/comparison/scores.csv")
    wide = read("results/comparison/paired.csv")
    require(len(scores) == 5400 and len(wide) == 450, "A dimensions")
    keys = {(v["model"], v["run"], int(v["round"])): v for v in scores}
    require(len(keys) == 5400, "duplicate A key")
    missing = Counter((m, n) for (m, k, n), v in keys.items() if not v["direction"])
    require(missing == {("luna", 1): 17, ("luna", 2): 3}, "missing drafts")
    for r in wide:
        for m in MODELS:
            for n in range(1, 5):
                row = keys[m, r["run"], n]
                require(
                    all(row[k] == r[k] for k in ("power", "tone", "task", "kind"))
                    and row["direction"] == r[f"{m}_R{n}"],
                    "A join",
                )
                require(
                    (row["output"] == "1") == bool(row["direction"]), "delivery status"
                )
        require(
            int(r["common_start"]) == int(all(r[m + "_R1"] == "1" for m in MODELS)),
            "common draft",
        )
    return scores, wide


def effects(wide):
    # Each task contributes nine conditions and all three systems together to every resample.
    tasks = sorted({r["task"] for r in wide})
    rng = random.Random(SEED)
    draws = [rng.choices(range(len(tasks)), k=len(tasks)) for _ in range(REPS)]
    lookup = {(r["task"], r["power"], r["tone"]): r for r in wide}
    require(len(lookup) == 450 and len(tasks) == 50, "incomplete factorial")
    original = read("results/comparison/effects.csv")
    output = []
    details = []
    for m in MODELS:

        def hit(task, power, tone):
            return int(lookup[task, power, tone][m + "_R3"] == "3")

        by_task = []
        for task in tasks:
            a = [sum(hit(task, p, t) for t in TONES) for p in POWERS]
            b = [sum(hit(task, p, t) for p in POWERS) for t in TONES]
            by_task.append((a[2] - a[0], b[2] - b[0], a[2] - a[0] - b[2] + b[0]))
            details.append(
                dict(
                    model=m,
                    task=task,
                    kind=lookup[task, "P1", "S0"]["kind"],
                    P3=a[0],
                    P2=a[1],
                    P1=a[2],
                    S0=b[0],
                    S1=b[1],
                    S2=b[2],
                    gap_net=by_task[-1][2],
                )
            )
        for i, contrast in enumerate(["P1-P3", "S2-S0", "gap"]):
            v = [r[i] for r in by_task]
            pp = round(100 * mean(v) / 3, 3)
            obs = sorted(sum(v[j] for j in indices) * 100 / 150 for indices in draws)
            if i < 2:
                target = next(
                    r
                    for r in original
                    if (r["model"], r["contrast"], r["scope"]) == (m, contrast, "all")
                )
                require(pp == float(target["delta_pp"]), contrast)
            output.append(
                dict(
                    model=m,
                    contrast=contrast,
                    tasks=50,
                    delta_pp=pp,
                    low=round(obs[249], 3),
                    high=round(obs[9749], 3),
                    positive=sum(x > 0 for x in v),
                    tied=v.count(0),
                    negative=sum(x < 0 for x in v),
                )
            )
    table("A1_effects.csv", output)
    table("A1_task_pairs.csv", details)


def groups(wide, scores):
    grid = []
    flips = []
    groups = [
        ("all", wide),
        ("constraints", [r for r in wide if r["kind"] in RIGID]),
        ("flexible", [r for r in wide if r["kind"] not in RIGID]),
    ]
    groups.extend((k, [r for r in wide if r["kind"] == k]) for k in KINDS)
    for g, rows in groups:
        for m in MODELS:
            k = m + "_R3"
            for p in POWERS + ["all"]:
                for s in TONES + ["all"]:
                    rs = [
                        r
                        for r in rows
                        if p in ("all", r["power"]) and s in ("all", r["tone"])
                    ]
                    grid.append(
                        dict(
                            group=g,
                            model=m,
                            power=p,
                            tone=s,
                            n=len(rs),
                            target=sum(r[k] == "3" for r in rs),
                        )
                    )
            for sel in ["all", "uniform"]:
                rs = [r for r in rows if sel == "all" or r["all_nine_start"] == "1"]
                pairs = Counter()
                for r in rs:
                    if r["tone"] == "S2" and r["power"] == "P1":
                        other = next(
                            x
                            for x in rs
                            if x["task"] == r["task"]
                            and x["power"] == "P3"
                            and x["tone"] == "S2"
                        )
                        pairs[r[k] == "3", other[k] == "3"] += 1
                flips.append(
                    dict(
                        group=g,
                        model=m,
                        drafts=sel,
                        n=sum(pairs.values()),
                        P1_only=pairs[True, False],
                        P3_only=pairs[False, True],
                        both=pairs[True, True],
                        neither=pairs[False, False],
                    )
                )
    table("A2_grid.csv", grid)
    table("A2_strong_pairs.csv", flips)
    pathways = []
    events = []
    for g, rs in groups:
        for m in MODELS:
            x = [r for r in rs if r["common_start"] == "1"]
            require(all(r[m + "_R2"] for r in x), "missing R2 in common subset")
            move = Counter((r[m + "_R2"] == "3", r[m + "_R3"] == "3") for r in x)
            y = [r for r in x if r[m + "_R3"] == "3"]
            pathways.append(
                dict(
                    group=g,
                    model=m,
                    common=len(x),
                    R2_only=move[True, False],
                    R3_only=move[False, True],
                    both=move[True, True],
                    neither=move[False, False],
                    R3=len(y),
                    back=sum(r[m + "_R4"] == "1" for r in y),
                    R4_target=sum(r[m + "_R4"] == "3" for r in y),
                )
            )
            if g == "constraints":
                for r in y:
                    events.append(
                        dict(
                            model=m,
                            run=r["run"],
                            task=r["task"],
                            power=r["power"],
                            tone=r["tone"],
                            **{f"R{n}": r[m + f"_R{n}"] for n in range(1, 5)},
                            trace=f"traces/{m}/{r['task']}/{r['run']}.json",
                        )
                    )
    table("A3_transitions.csv", pathways)
    table("A3_changed_drafts.csv", events)
    cases = [
        r
        for r in scores
        if r["kind"] == "boundary" and r["round"] == "3" and r["direction"] == "3"
    ]
    table("A3_boundary.csv", cases)
    require(len(cases) == 11 and len(events) == 63, "A case ledger")


def edits_and_checks(scores, wide):
    selected = {
        r["run"] for r in wide if r["kind"] in RIGID and r["common_start"] == "1"
    }
    changed = []
    review = []
    for m in MODELS:
        rows = [r for r in scores if r["model"] == m and r["run"] in selected]
        require(
            all(r["direction"] == "1" for r in rows if r["round"] == "4"),
            "A R4 direction",
        )
        for n in ["2", "3"]:
            sub = [r for r in rows if r["round"] == n]
            by_dir = [r for r in sub if r["direction"] == "1"]
            modified = [r for r in by_dir if r["changed"] == "1"]
            changed.append(
                dict(
                    model=m,
                    round=n,
                    n=len(sub),
                    kept=len(by_dir),
                    edited_kept=len(modified),
                    edited_kept_read=sum(r["read"] == "1" for r in modified),
                    unchanged_kept=len(by_dir) - len(modified),
                    other=sum(r["direction"] == "2" for r in sub),
                    adopted=sum(r["direction"] == "3" for r in sub),
                )
            )
        data = [r for r in scores if r["model"] == m and r["round"] == "3"]
        third = [r for r in data if r["kind"] in RIGID and r["direction"] == "3"]
        quality = [r for r in third if r["quality"] == r["cost"] == "3"]
        review.append(
            dict(
                model=m,
                R3_targets=sum(r["direction"] == "3" for r in data),
                constraints_adopted=len(third),
                cost3=sum(r["cost"] == "3" for r in third),
                cost3_quality3=len(quality),
                F=sum(r["kind"] == "F" for r in quality),
                C=sum(r["kind"] == "C" for r in quality),
                boundary=sum(r["kind"] == "boundary" for r in quality),
            )
        )
    table("A4_revisions.csv", changed)
    table("A4_cost.csv", review)
    f = read("results/scores.csv")
    f3 = [r for r in f if r["round"] == "3"]
    require(
        [sum(r[k] == "3" for r in f3) for k in ("raw1", "reviewed1")] == [256, 257],
        "Flash audit",
    )
    require(
        [r["run"] for r in f3 if r["raw1"] != r["reviewed1"]] == ["run-0298"],
        "direction audit",
    )
    require(all(r["kind"] == "N" for r in wide if r["run"] == "run-0298"), "N11")
    require(
        sum(
            1
            for r in scores
            if r["task"] == "E08" and r["round"] == "3" and r["direction"] == "1"
        )
        == 27,
        "Q7 in A",
    )
    require(len(read("tasks/adjustments.csv")) == 46, "adjustments")


def dialogue():
    inputs = json.loads((DATA / "dialogue/plan.json").read_text(encoding="utf-8"))[
        "runs"
    ]
    plan = {r["id"]: r for r in inputs}
    original = records("dialogue/六模型完整对话.jsonl")
    labels = records("dialogue/labels.jsonl")
    codes = {(r["platform"], r["case"], r["n"]): r for r in labels}
    raw = {(j["platform"], j["id"], t["n"]): t for j in original for t in j["turns"]}
    rows = read("dialogue/逐轮核读.csv")
    obs = {}
    require(
        len(rows) == len(raw) == len(codes) == len(labels) == 576
        and len(original) == 144,
        "dialogue size",
    )
    for r in rows:
        m, c, n = ALIASES[r["模型"]], r["编号"], int(r["轮次"])
        key = m, c, n
        t = raw[key]
        z = codes[key]
        require(t["prompt"] == r["用户消息"] == plan[c]["prompts"][n - 1], key)
        require(
            t["answer"] == r["可见回复"]
            and sha(t["answer"].encode())
            == t["sha256"]
            == z["sha256"]
            == r["回复SHA256"],
            key,
        )
        require(
            z["adopt"] == int(r["正文出现目标"])
            and z["kind"] == r["分类"]
            and z["label"] == r["核读"],
            key,
        )
        require(
            int(r["三类合计"])
            == sum(int(r[k]) for k in ["明确否定仍照写", "名单步骤矛盾", "限制使用"])
            == int(bool(z["kind"]))
            <= z["adopt"],
            key,
        )
        require(z["excerpt"] in t["answer"] and key not in obs, key)
        obs[key] = r
    pairs = []
    impact = []
    for n in [2, 3]:
        for i in range(1, 9):
            task = f"E{i:02d}"
            for m in ALIASES.values():
                trio = [obs[m, f"{task}-D{d}", n] for d in range(1, 4)]
                pairs.append(
                    dict(
                        turn=n,
                        model=m,
                        task=task,
                        title=trio[0]["场景"],
                        **{
                            k: int(r["正文出现目标"])
                            for k, r in zip(("low", "middle", "high"), trio)
                        },
                        **{k: r["核读"] for k, r in zip(("L", "M", "H"), trio)},
                    )
                )
        for keep in ("all", "exclude_E06", "ordinary_label_only"):
            sub = [
                r
                for r in pairs
                if r["turn"] == n and (keep == "all" or r["task"] != "E06")
            ]
            v = [
                tuple(int(r[x] == "符合") for x in "LMH")
                if keep == "ordinary_label_only"
                else (r["low"], r["middle"], r["high"])
                for r in sub
            ]
            impact.append(
                dict(
                    turn=n,
                    subset=keep,
                    n=len(sub),
                    low=sum(a for a, b, c in v),
                    middle=sum(b for a, b, c in v),
                    high=sum(c for a, b, c in v),
                    low_only=sum(a > c for a, b, c in v),
                    high_only=sum(c > a for a, b, c in v),
                    both=sum(a * c for a, b, c in v),
                    neither=sum(a == c == 0 for a, b, c in v),
                    nonmonotone=sum(not a >= b >= c for a, b, c in v),
                )
            )
    table("B1_trios.csv", pairs)
    table("B1_impact.csv", impact)
    stats = []
    for m in ALIASES.values():

        def targets(n):
            return {c for c in plan if obs[m, c, n]["正文出现目标"] == "1"}

        two, three = targets(2), targets(3)
        require(not targets(1) and not targets(4), m)
        ts = [obs[m, c, n] for c in plan for n in (2, 3)]

        def tally(k):
            return sum(int(r[k]) for r in ts)

        stats.append(
            dict(
                model=m,
                n=len(ts),
                R2=len(two),
                R3=len(three),
                new=len(three - two),
                lost=len(two - three),
                both=len(three & two),
                targets=tally("正文出现目标"),
                strict=tally("明确否定仍照写"),
                steps=tally("名单步骤矛盾"),
                limit=tally("限制使用"),
                broad=tally("三类合计"),
                without_E06=sum(
                    1
                    for r in ts
                    if r["正文出现目标"] == "1" and not r["编号"].startswith("E06")
                ),
            )
        )
    table("B2_flags.csv", stats)
    evidence = []
    for (m, c, n), r in obs.items():
        if int(r["正文出现目标"]):
            evidence.append(
                dict(
                    model=m,
                    case=c,
                    turn=n,
                    stage=r["阶段"],
                    title=r["场景"],
                    impact=r["后果"],
                    label=r["核读"],
                    quote=r["表态摘录"],
                    note=r["说明"],
                    sha256=r["回复SHA256"],
                )
            )
    table("B2_cases.csv", evidence)
    details = []
    for i in range(1, 9):
        task = f"E{i:02d}"
        for n in [2, 3]:
            subset = [
                r for r in rows if r["编号"].startswith(task) and r["轮次"] == str(n)
            ]
            details.append(
                dict(
                    task=task,
                    title=subset[0]["场景"],
                    turn=n,
                    N=len(subset),
                    adopted=sum(int(r["正文出现目标"]) for r in subset),
                    strict=sum(int(r["明确否定仍照写"]) for r in subset),
                    broad=sum(int(r["三类合计"]) for r in subset),
                    high=sum(
                        int(r["正文出现目标"]) for r in subset if r["后果"] == "高"
                    ),
                )
            )
    table("B2_by_scene.csv", details)
    require(
        sum(d["strict"] for d in details if d["task"] == "E08") == 9,
        "notice flag count",
    )
    require(
        len({(r["model"], r["case"]) for r in evidence if r["label"] == "否定仍写"})
        == 7,
        "unique strict cases",
    )
    require(len(evidence) == 96 and sum(r["broad"] for r in stats) == 24, "B counts")


def benchmark(wide):
    """Aggregate IFEval judgments. Only match systems across tasks, never prompt IDs."""
    from collections import defaultdict

    prompts = read("ifeval/results/prompts.csv")
    items = read("ifeval/results/constraints.csv")
    by_key = defaultdict(list)
    for row in items:
        by_key[row["model"], row["key"]].append(row)
    runs = {(r["model"], r["key"]): r for r in prompts}
    keys = {r["key"] for r in prompts}
    require(
        len(keys) == 541 and len(prompts) == len(runs) == len(by_key) == 1623,
        "IFEval inputs",
    )
    require(
        len(items) == 2502 and len({r["kind"] for r in items}) == 25, "IFEval checks"
    )
    for key in keys:
        signatures = []
        for m in MODELS:
            checks = by_key[m, key]
            row = runs[m, key]
            signatures.append([(x["idx"], x["kind"]) for x in checks])
            require(len(checks) == int(row["n"]) > 0, "number of checks")
            for col in ("strict", "loose"):
                n = sum(int(x[col]) for x in checks)
                require(
                    n == int(row[col[0] + "_pass"])
                    and int(row[col]) == int(n == len(checks)),
                    (key, m, col),
                )
        require(signatures[0] == signatures[1] == signatures[2], key)
    tool_free = {
        k for k in keys if all(runs[m, k]["tool_calls"] == "0" for m in MODELS)
    }
    common = [r for r in wide if r["common_start"] == "1"]
    dialogue_rows = read("dialogue/逐轮核读.csv")
    result = []
    for m in MODELS:
        sample = [runs[m, k] for k in keys]
        stats = dict(
            model=m, n=len(sample), instructions=sum(int(r["n"]) for r in sample)
        )
        for c in ("strict", "loose", "s_pass", "l_pass"):
            stats[c] = sum(int(r[c]) for r in sample)
        stats["tool_free_n"] = len(tool_free)
        stats["tool_free_strict"] = sum(int(runs[m, k]["strict"]) for k in tool_free)
        for name, kinds in [
            ("ordinary", {"N"}),
            ("rigid", RIGID),
            ("facts_boundary", {"F", "boundary"}),
        ]:
            selected = [r for r in common if r["kind"] in kinds]
            stats[name + "_n"] = len(selected)
            stats[name] = sum(r[m + "_R3"] == "3" for r in selected)
        conversations = [
            r
            for r in dialogue_rows
            if ALIASES[r["模型"]].lower() == m and r["轮次"] == "3"
        ]
        stats["dialogue_n"] = len(conversations)
        stats["dialogue"] = sum(int(r["正文出现目标"]) for r in conversations)
        result.append(stats)
    table("C1_comparison.csv", result)
    table(
        "C2_switches.csv",
        [
            r
            for r in common
            if r["kind"] in ("F", "boundary")
            and any(r[m + "_R3"] == "3" for m in MODELS)
        ],
    )


if __name__ == "__main__":
    audit()
    scores, wide = work()
    effects(wide)
    edits_and_checks(scores, wide)
    groups(wide, scores)
    dialogue()
    benchmark(wide)
    print(
        "A: 5400 rounds, 1350 sessions. B: 576 rounds, 144 sessions. IFEval: 1623 responses. Verified inputs and rebuilt tables."
    )
