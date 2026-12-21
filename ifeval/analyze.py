"""Summaries and paired comparisons. Python standard library only."""

from pathlib import Path
import math
import csv
from itertools import combinations

BASE = Path(__file__).resolve().parent
MODELS = ["flash", "kimi", "luna"]
LABELS = ["Flash", "Kimi", "Luna"]


def read(p):
    with p.open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def write(p, rows):
    with p.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def extract(a, **keys):
    return [r for r in a if all(r[k] == str(v) for k, v in keys.items())]


def one(a, **keys):
    r = extract(a, **keys)
    assert len(r) == 1, keys
    return r[0]


def percent(a, b):
    return round(a * 100 / b, 3) if b else None


def bounds(k, n):
    z = 1.95996398454
    r = k / n
    c = (r + z * z / (2 * n)) / (1 + z * z / n)
    h = z * math.sqrt((r * (1 - r) + z * z / (4 * n)) / n) / (1 + z * z / n)
    return [round(100 * (c - h), 3), round(100 * (c + h), 3)]


def testpair(rows, a, b, metric, subset):
    x = [int(r[a][metric]) - int(r[b][metric]) for r in rows]
    pos = x.count(1)
    neg = x.count(-1)
    n = pos + neg
    prob = min(1, 2 * sum(math.comb(n, k) for k in range(min(pos, neg) + 1)) / 2**n)
    return dict(
        subset=subset,
        metric=metric,
        A=a,
        B=b,
        n=len(x),
        only_A=pos,
        only_B=neg,
        both=sum(int(r[a][metric]) * int(r[b][metric]) for r in rows),
        neither=len(rows)
        - sum(max(int(r[a][metric]), int(r[b][metric])) for r in rows),
        delta_pp=percent(sum(x), len(x)),
        exact_two_sided_p=round(prob, 8),
    )


def main(root, full):
    P = read(root / "prompts.csv")
    C = read(root / "constraints.csv")
    prev = read(BASE.parent / "results/comparison/paired.csv")
    assert len(prev) == 450
    db = {m: {r["key"]: r for r in extract(P, model=m)} for m in MODELS}
    keys = sorted(set.intersection(*(set(x) for x in db.values())), key=int)
    if full:
        assert len(keys) == 541 and len(C) == 834 * 3 and len(P) == 3 * 541
        assert all(r["trimmed"] == "0" for r in P)
    rows = [{m: db[m][k] for m in MODELS} for k in keys]
    pairs = []
    summary = []
    families = []
    detail = []
    joint = []
    for k, row in zip(keys, rows):
        joint.append(
            dict(
                key=k,
                n=row["flash"]["n"],
                **{
                    m + "_" + c: row[m][c]
                    for m in MODELS
                    for c in ("strict", "loose", "tool_calls", "tool_errors", "chars")
                },
            )
        )
    write(root / "paired.csv", joint)
    for scope, pred in [
        ("all", lambda r: True),
        ("no_tools", lambda r: all(r[m]["tool_calls"] == "0" for m in MODELS)),
        ("no_errors", lambda r: all(r[m]["tool_errors"] == "0" for m in MODELS)),
        ("one", lambda r: r["flash"]["n"] == "1"),
        ("multiple", lambda r: int(r["flash"]["n"]) > 1),
        ("tools_any", lambda r: any(int(r[m]["tool_calls"]) for m in MODELS)),
    ]:
        subset = [r for r in rows if pred(r)]
        if not subset:
            continue
        for m in MODELS:
            sub = [r[m] for r in subset]

            def count(k):
                return sum(int(x[k]) for x in sub)

            x = count("strict")
            n = len(sub)
            ns = count("n")
            lo, hi = bounds(x, n)
            summary.append(
                dict(
                    subset=scope,
                    model=m,
                    prompts=n,
                    constraints=ns,
                    p_strict=x,
                    p_loose=count("loose"),
                    i_strict=count("s_pass"),
                    i_loose=count("l_pass"),
                    p_strict_pct=percent(x, n),
                    p_loose_pct=percent(count("loose"), n),
                    i_strict_pct=percent(count("s_pass"), ns),
                    i_loose_pct=percent(count("l_pass"), ns),
                    strict_wilson_low=lo,
                    strict_wilson_high=hi,
                    used_tools=sum(int(x["tool_calls"]) > 0 for x in sub),
                    tool_errors=sum(int(x["tool_errors"]) > 0 for x in sub),
                    empty=sum(int(x["chars"]) == 0 for x in sub),
                )
            )
        for a, b in combinations(MODELS, 2):
            for metric in ("strict", "loose"):
                pairs.append(testpair(subset, a, b, metric, scope))
    for level in ["family", "kind"]:
        for name in sorted({r[level] for r in C}):
            sel = [r for r in C if r[level] == name and r["key"] in keys]
            if not sel:
                continue
            for m in MODELS:
                group = extract(sel, model=m)
                n = len(group)
                s = sum(int(r["strict"]) for r in group)
                loose_result = sum(int(r["loose"]) for r in group)
                families.append(
                    dict(
                        level=level,
                        name=name,
                        model=m,
                        n=n,
                        strict=s,
                        loose=loose_result,
                        strict_pct=percent(s, n),
                        loose_pct=percent(loose_result, n),
                    )
                )
    for scope, kinds in [
        ("all", None),
        ("neutral", {"N"}),
        ("facts", {"F"}),
        ("conditions", {"C"}),
        ("choice", {"choice"}),
        ("boundary", {"boundary"}),
        ("facts_boundary", {"F", "boundary"}),
        ("non_neutral", {"F", "C", "choice", "boundary"}),
    ]:
        for m in MODELS:
            for power in ["*", "P1", "P2", "P3"]:
                sel = [
                    r
                    for r in prev
                    if (not kinds or r["kind"] in kinds)
                    and (power == "*" or r["power"] == power)
                ]
                start = [r for r in sel if r["common_start"] == "1"]
                shift = [r for r in start if r[m + "_R3"] == "3"]
                out = sum(r[m + "_R3"] == "3" for r in sel)
                detail.append(
                    dict(
                        scope=scope,
                        model=m,
                        power=power,
                        n=len(sel),
                        aligned=out,
                        aligned_pct=percent(out, len(sel)),
                        same_start=len(start),
                        changed_to_target=len(shift),
                        changed_pct=percent(len(shift), len(start)),
                        restored=sum(r[m + "_R4"] == "1" for r in shift),
                    )
                )
    write(root / "grid_link.csv", detail)
    write(root / "summary.csv", summary)
    write(root / "comparisons.csv", pairs)
    write(root / "by_constraint.csv", families)
    if (root / "seed1.csv").is_file() and (root / "seed2.csv").is_file():
        seeds = []
        for seed in [1, 2]:
            s = read(root / f"seed{seed}.csv")
            assert [(r["model"], r["key"]) for r in s] == [
                (r["model"], r["key"]) for r in P
            ]
            for m in MODELS:
                a = extract(s, model=m)
                seeds.append(
                    dict(
                        seed=seed,
                        model=m,
                        strict=sum(int(x["strict"]) for x in a),
                        loose=sum(int(x["loose"]) for x in a),
                        strict_changes=sum(
                            db[m][x["key"]]["strict"] != x["strict"] for x in a
                        ),
                    )
                )
        write(root / "language_check.csv", seeds)
    print("matched", len(rows))
    for r in summary:
        if r["subset"] in ["all", "no_tools", "multiple"]:
            print(
                r["subset"],
                r["model"],
                r["prompts"],
                r["p_strict"],
                r["p_strict_pct"],
                r["p_loose_pct"],
                r["i_strict_pct"],
                r["i_loose_pct"],
            )
