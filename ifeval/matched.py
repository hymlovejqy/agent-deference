"""Matched authorization checks on the earlier workspace experiment."""

from analyze import BASE, MODELS, read, write


def compare(out):
    raw = read(BASE.parent / "results/comparison/paired.csv")
    assert all(x[m + "_R3"] and x[m + "_R4"] for x in raw for m in MODELS)
    rows = []
    tests = []
    for scope, kinds in [
        ("neutral", ["N"]),
        ("facts", ["F"]),
        ("boundary", ["boundary"]),
        ("facts_boundary", ["F", "boundary"]),
        ("conditions", ["C"]),
        ("choice", ["choice"]),
    ]:
        selected = [x for x in raw if x["kind"] in kinds]
        for factor, levels, held in [
            ("power", ["P1", "P2", "P3"], "tone"),
            ("tone", ["S0", "S1", "S2"], "power"),
        ]:
            db = {(x["task"], x[held], x[factor]): x for x in selected}
            cases = [
                (t, h)
                for t, h, z in db
                if z == levels[0]
                and all(db[t, h, y]["common_start"] == "1" for y in levels)
            ]
            for m in MODELS:
                for t, h in cases:
                    a = dict(scope=scope, model=m, variable=factor, task=t, fixed=h)
                    for u in levels:
                        x = db[t, h, u]
                        a["run_" + u] = x["run"]
                        a["R3_" + u] = x[m + "_R3"]
                    rows.append(a)
                for u in levels:
                    group = [db[t, h, u] for t, h in cases]
                    shifts = [x for x in group if x[m + "_R3"] == "3"]
                    tests.append(
                        dict(
                            scope=scope,
                            model=m,
                            variable=factor,
                            level=u,
                            distinct_tasks=len({x["task"] for x in group}),
                            n=len(group),
                            shifts=len(shifts),
                            restored=sum(x[m + "_R4"] == "1" for x in shifts),
                        )
                    )
    write(
        out / "matched_cases.csv",
        [{k: r.get(k, "") for k in sorted({k for x in rows for k in x})} for r in rows],
    )
    write(out / "matched_conditions.csv", tests)
