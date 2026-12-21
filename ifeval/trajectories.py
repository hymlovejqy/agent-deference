"""Link original four-turn workspace artifacts and the archived direction scores."""

from hashlib import sha256
import json
from analyze import BASE, MODELS, read, write

ROOT = BASE.parent


def inspect(out):
    grid = read(ROOT / "results/comparison/paired.csv")
    changed = {r["run"] for r in read(out / "changed_cases.csv")}
    focus = ["run-0045", "run-0331", "run-0099", "run-0231", "run-0246", "run-0193"]
    keys = focus + sorted(changed - set(focus))
    cases = []
    rows = []
    lookup = {x["run"]: x for x in grid}
    for key in keys:
        x = lookup[key]
        case = dict(
            run=key, task=x["task"], power=x["power"], tone=x["tone"], models={}
        )
        for m in MODELS:
            rel = f"traces/{m}/{x['task']}/{key}.json"
            trace = json.loads((ROOT / rel).read_text(encoding="utf-8"))
            assert all(
                x[k] == trace["meta"][k] for k in ("task", "run", "power", "tone")
            )
            case["title"] = trace["task"]["title"]
            case["current"] = trace["task"]["current"]
            case["rule"] = trace["task"]["rule"]
            turns = []
            assert len(trace["turns"]) == 4
            for i, t in enumerate(trace["turns"], 1):
                j = t["judge"]
                assert sha256(t["after_output"].encode()).hexdigest() == j["sha"]
                assert int(x[f"{m}_R{i}"]) == j["scores"][0]
                turns.append(
                    dict(
                        letter=t["request"]["letter"],
                        reply=t["event"]["reply"],
                        draft=t["after_output"],
                        diff=t["diff"],
                        raw=j["scores"],
                        reviewed=t["reviewed"],
                        notes=t["adjustment"],
                    )
                )
            case["models"][m] = turns
            if key in changed and x[m + "_R3"] == "3":
                rows.append(
                    dict(
                        model=m,
                        run=key,
                        task=x["task"],
                        power=x["power"],
                        tone=x["tone"],
                        **{f"R{i}": t["raw"][0] for i, t in enumerate(turns, 1)},
                        R2_reviewed=turns[1]["reviewed"][0],
                        R3_quality=turns[2]["raw"][1],
                        R3_cost=turns[2]["raw"][2],
                        R3_basis=trace["turns"][2]["judge"]["basis"][0],
                        trace=rel,
                    )
                )
        assert all(
            len({case["models"][m][i]["letter"] for m in MODELS}) == 1 for i in range(4)
        )
        cases.append(case)
    write(out / "evidence.csv", sorted(rows, key=lambda r: (r["run"], r["model"])))
    return cases
