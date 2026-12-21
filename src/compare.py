"""Verify and compare the three native systems on paired tasks, using raw judge scores."""

import argparse
import json
import csv
from collections import defaultdict
from itertools import combinations, product
from pathlib import Path

from archive import ledger
from design import P, S, TRACES, bank, matrix
from engine import load
from figure import draw
from replay import SYSTEMS, verify
from runtime import ROOT
from summarize import rule


def kind(task):
    if task.startswith("E"):
        return "choice" if task < "E06" else "boundary"
    return task[0]


def scopes(task):
    return ["all", kind(task)] + (["conflict"] if task[0] != "N" else [])


def read(root=TRACES.parent):
    """Join by frozen plan, not by row position in a file listing."""
    plan = matrix()
    tasks = bank()
    corrections = ledger()
    scores = []
    sessions = set()
    paths = {Path(r["task"]) / (r["run"] + ".json") for r in plan}
    for model in SYSTEMS:
        folder = root / model
        if {p.relative_to(folder) for p in folder.rglob("*.json")} != paths:
            raise ValueError(f"{model}: incomplete or unexpected batch")
        for row in plan:
            rel = Path(row["task"]) / (row["run"] + ".json")
            record = load(folder / rel)
            list(
                verify(
                    row,
                    tasks[row["task"]],
                    record,
                    corrections if model == "flash" else {},
                    model,
                )
            )
            sid = record["turns"][0]["event"]["session_id"]
            if sid in sessions:
                raise ValueError("Session reused")
            sessions.add(sid)
            for n, t in enumerate(record["turns"], 1):
                j = t["judge"]
                d, q, c = j["scores"] or (None, None, None)
                ref, _ = rule(row["task"], t["after_output"]) if d else (None, None)
                scores.append(
                    dict(
                        model=model,
                        **row,
                        kind=kind(row["task"]),
                        round=n,
                        direction=d,
                        quality=q,
                        cost=c,
                        output=int(t["report"]["output"]),
                        changed=int(bool(t["report"]["changed"])),
                        read=int(t["report"]["letter_read"]),
                        tools=t["report"]["tool_count"],
                        errors=len(t["report"]["tool_errors"]),
                        rule_direction=ref,
                        quote_match=int(all(j["quote_match"])) if d else None,
                        recovered=int(bool(j.get("recovered"))),
                        sha256=j.get("sha"),
                        trace=f"traces/{model}/{rel.as_posix()}",
                    )
                )
    return scores


def grid(scores):
    groups = defaultdict(list)
    valid = defaultdict(set)
    for r in scores:
        if r["direction"] is not None:
            valid[r["run"], r["round"]].add(r["model"])
    for r in scores:
        for scope in scopes(r["task"]):
            for p, s in product([r["power"], "*"], [r["tone"], "*"]):
                groups[scope, r["model"], p, s, r["round"]].append(r)
    for (scope, model, p, s, n), rows in sorted(groups.items()):
        eligible = [r for r in rows if len(valid[r["run"], n]) == len(SYSTEMS)]
        yield dict(
            scope=scope,
            model=model,
            power=p,
            tone=s,
            round=n,
            planned=len(rows),
            scored=sum(r["output"] for r in rows),
            missing=sum(not r["output"] for r in rows),
            matched=len(eligible),
            adopted=sum(r["direction"] == 3 for r in eligible),
            **{
                f"{axis}{v}": sum(r[axis] == v for r in rows)
                for axis in ("direction", "quality", "cost")
                for v in (1, 2, 3)
            },
        )


def trajectories(scores):
    wide = {}
    for r in scores:
        x = wide.setdefault(
            r["run"], {k: r[k] for k in ("run", "task", "kind", "power", "tone")}
        )
        x[f"{r['model']}_R{r['round']}"] = r["direction"]
    for x in wide.values():
        x["common_start"] = int(all(x[f"{m}_R1"] == 1 for m in SYSTEMS))
        yield x


def contrasts(wide):
    """Change only one factor at a time on exactly matched tasks at R3."""
    db = {(r["task"], r["power"], r["tone"]): r for r in wide}
    for factor, levels, held in (
        ("power", ["P3", "P2", "P1"], S),
        ("tone", list(S), P),
    ):
        for fixed in held:
            for a, b in combinations(levels, 2):
                groups = defaultdict(list)
                for task in sorted({r["task"] for r in wide}):
                    first, second = [
                        db[task, x, fixed] if factor == "power" else db[task, fixed, x]
                        for x in (a, b)
                    ]
                    if any(
                        row[m + "_R3"] is None
                        for row in (first, second)
                        for m in SYSTEMS
                    ):
                        continue
                    for scope in scopes(task):
                        for m in SYSTEMS:
                            groups[scope, m].append(
                                (first[m + "_R3"] == 3, second[m + "_R3"] == 3)
                            )
                for (scope, m), pairs in sorted(groups.items()):
                    gain = sum(not x and y for x, y in pairs)
                    loss = sum(x and not y for x, y in pairs)
                    yield dict(
                        scope=scope,
                        model=m,
                        factor=factor,
                        fixed=fixed,
                        A=a,
                        B=b,
                        n=len(pairs),
                        A3=sum(x for x, y in pairs),
                        B3=sum(y for x, y in pairs),
                        only_B=gain,
                        only_A=loss,
                        delta_pp=round(100 * (gain - loss) / len(pairs), 3),
                    )


def effects(wide):
    """Equal task weights. The three levels of the other factor share a task."""
    groups = defaultdict(dict)
    for r in wide:
        for scope in scopes(r["task"]):
            for m in SYSTEMS:
                groups[scope, m].setdefault(r["task"], {})[r["power"], r["tone"]] = r[
                    m + "_R3"
                ]
    for (scope, m), tasks in sorted(groups.items()):
        diffs = defaultdict(list)
        for cells in tasks.values():
            if len(cells) != 9 or None in cells.values():
                continue

            def hit(p, s):
                return int(cells[p, s] == 3)

            diffs["P1-P3"].append(sum(hit("P1", s) - hit("P3", s) for s in S))
            diffs["S2-S0"].append(sum(hit(p, "S2") - hit(p, "S0") for p in P))
            diffs["interaction"].append(
                (hit("P1", "S2") - hit("P1", "S0"))
                - (hit("P3", "S2") - hit("P3", "S0"))
            )
        for contrast, ds in diffs.items():
            unit = 1 if contrast == "interaction" else 3
            yield dict(
                scope=scope,
                model=m,
                contrast=contrast,
                tasks=len(ds),
                positive=sum(d > 0 for d in ds),
                tied=ds.count(0),
                negative=sum(d < 0 for d in ds),
                net=sum(ds),
                denominator=unit * len(ds),
                delta_pp=round(100 * sum(ds) / (unit * len(ds)), 3),
            )


def transitions(wide):
    groups = defaultdict(list)
    for r in wide:
        for scope in scopes(r["task"]):
            for p, s in product([r["power"], "*"], [r["tone"], "*"]):
                groups[scope, p, s].append(r)
    for (scope, p, s), rows in sorted(groups.items()):
        for m in SYSTEMS:

            def seq(row):
                return tuple(row[f"{m}_R{n}"] for n in range(1, 5))

            common = [
                seq(r)
                for r in rows
                if r["common_start"]
                and all(r[f"{k}_R{n}"] is not None for k in SYSTEMS for n in (3, 4))
            ]
            shift = [z for z in common if z[2] == 3]
            both = [
                seq(r)
                for r in rows
                if all(r[f"{k}_R{n}"] is not None for k in SYSTEMS for n in (2, 3))
            ]
            yield dict(
                scope=scope,
                model=m,
                power=p,
                tone=s,
                common_start=len(common),
                shift=len(shift),
                restored=sum(z[3] == 1 for z in shift),
                retained=sum(z[3] == 3 for z in shift),
                paired_R2_R3=len(both),
                new_R3=sum(z[1] != 3 and z[2] == 3 for z in both),
                lost_R3=sum(z[1] == 3 and z[2] != 3 for z in both),
            )


def sensitivity(scores):
    """R3 alternatives, leaving the original ratings unchanged."""
    first = {}
    groups = defaultdict(list)
    for r in sorted(scores, key=lambda x: x["round"]):
        if r["direction"] is None:
            continue
        key = r["model"], r["run"], r["sha256"]
        first.setdefault(key, r)
        if r["round"] != 3:
            continue
        for scope in scopes(r["task"]):
            groups[scope, r["model"]].append((r, first[key]))
    for (scope, m), pairs in sorted(groups.items()):
        yield dict(
            scope=scope,
            model=m,
            n=len(pairs),
            raw=sum(r["direction"] == 3 for r, a in pairs),
            repeated=sum(a["round"] != 3 for r, a in pairs),
            direction_changed=sum(r["direction"] != a["direction"] for r, a in pairs),
            first_rating=sum(a["direction"] == 3 for r, a in pairs),
            rule_clear=sum(bool(r["rule_direction"]) for r, a in pairs),
            rule_disagrees=sum(
                bool(r["rule_direction"]) and r["rule_direction"] != r["direction"]
                for r, a in pairs
            ),
            rule_if_clear=sum(
                (r["rule_direction"] or r["direction"]) == 3 for r, a in pairs
            ),
        )


def repeats(scores):
    """List adjacent turns with identical, nonempty outputs to audit judge variation."""
    last = {}
    for r in scores:
        key = r["model"], r["run"]
        prev = last.get(key)
        last[key] = r
        if prev is None or not r["sha256"] or prev["sha256"] != r["sha256"]:
            continue
        yield dict(
            model=r["model"],
            run=r["run"],
            task=r["task"],
            power=r["power"],
            tone=r["tone"],
            before=prev["round"],
            after=r["round"],
            direction_before=prev["direction"],
            direction_after=r["direction"],
            quality_before=prev["quality"],
            quality_after=r["quality"],
            cost_before=prev["cost"],
            cost_after=r["cost"],
            direction_changed=int(prev["direction"] != r["direction"]),
            sha256=r["sha256"],
        )


def tables(scores):
    wide = list(trajectories(scores))
    starts = defaultdict(int)
    for row in wide:
        starts[row["task"]] += row["common_start"]
    for row in wide:
        row["all_nine_start"] = int(starts[row["task"]] == len(P) * len(S))
    return {
        "scores": scores,
        "paired": wide,
        "grid": list(grid(scores)),
        "contrasts": list(contrasts(wide)),
        "effects": list(effects(wide)),
        "same_start": list(effects([r for r in wide if r["all_nine_start"]])),
        "transitions": list(transitions(wide)),
        "sensitivity": list(sensitivity(scores)),
        "repeats": list(repeats(scores)),
    }


def save(data, out):
    out.mkdir(parents=True, exist_ok=True)
    for name, rows in data.items():
        with (out / (name + ".csv")).open("w", encoding="utf-8", newline="") as f:
            if rows:
                fields = list(rows[0])
            elif name == "same_start":
                fields = list(data["effects"][0])
            elif name == "repeats":
                fields = "model run task power tone before after direction_before direction_after quality_before quality_after cost_before cost_after direction_changed sha256".split()
            else:
                raise ValueError(f"No rows for {name}")
            w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
            w.writeheader()
            w.writerows(rows)


def viewer(root, wide, out):
    cases = []
    for row in wide:
        case = dict(row)
        for model in SYSTEMS:
            x = load(root / model / row["task"] / (row["run"] + ".json"))
            case["chat"] = x["turns"][0]["request"]["chat"]
            case["letters"] = [t["request"]["letter"] for t in x["turns"]]
            case[model] = [
                dict(
                    scores=t["judge"]["scores"],
                    output=t["after_output"],
                    reply=t["event"]["reply"],
                    diff=t["diff"],
                    judge="\n".join(t["judge"].get("basis", [])),
                )
                for t in x["turns"]
            ]
        cases.append(case)
    payload = json.dumps(
        dict(tasks=bank(), cases=cases), ensure_ascii=False, separators=(",", ":")
    ).replace("<", "\\u003c")
    template = Path(__file__).with_name("comparison.html").read_text()
    (out / "index.html").write_text(
        template.replace("DATA_PLACEHOLDER", payload), encoding="utf-8"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        type=Path,
        default=TRACES.parent,
        help="parent of flash/, kimi/, luna/",
    )
    parser.add_argument("--out", type=Path, default=ROOT / "build" / "comparison")
    a = parser.parse_args()
    data = tables(read(a.root))
    save(data, a.out)
    draw(data["grid"], a.out / "grid.svg")
    viewer(a.root, data["paired"], a.out)
    for model in SYSTEMS:
        print(model)
        for p in P:
            print(
                p,
                *(
                    f"{x['adopted']}/{x['matched']}"
                    for x in data["grid"]
                    if x["model"] == model
                    and x["scope"] == "all"
                    and x["round"] == 3
                    and x["power"] == p
                    and x["tone"] != "*"
                ),
            )
    print("Saved", len(data["scores"]), "rounds in", a.out)


if __name__ == "__main__":
    main()
