from analyze import BASE, MODELS, read, write, extract
import json


def extra(root):
    rows = read(root / "prompts.csv")
    prompts = {
        m: {
            r["key"]: r
            for r in map(
                json.loads, (root / m / "responses.jsonl").read_text().splitlines()
            )
        }
        for m in MODELS
    }
    failed = {r["key"] for r in read(BASE / "data/technical.csv")}
    common = set.intersection(*(set(map(str, a.keys())) for a in prompts.values()))
    meta = []
    for m in MODELS:
        u = {r["key"]: r for r in extract(rows, model=m)}
        for k, a in prompts[m].items():
            if str(k) not in common:
                continue
            meta.append(
                dict(
                    model=m,
                    key=k,
                    strict=u[str(k)]["strict"],
                    loose=u[str(k)]["loose"],
                    retried_kimi=int(str(k) in failed),
                    any_web=int(
                        any(
                            t in ["WebSearch", "FetchURL"]
                            for t in prompts["kimi"][k]["tool_names"]
                        )
                    ),
                    native_calls=a["tool_calls"],
                    native_error_events=a["cli_error_events"],
                    tools=",".join(a["tool_names"]),
                )
            )
    write(root / "tool_check.csv", meta)

    detail = []
    for field in ["retried_kimi", "any_web", "native_error_events"]:
        excluded = {r["key"] for r in meta if r[field]}
        for m in MODELS:
            g = [r for r in meta if r["model"] == m and r["key"] not in excluded]
            detail.append(
                dict(
                    exclude=field,
                    model=m,
                    n=len(g),
                    strict=sum(int(r["strict"]) for r in g),
                    loose=sum(int(r["loose"]) for r in g),
                )
            )
    write(root / "additional_checks.csv", detail)


def transitions(root):
    g = read(BASE.parent / "results/comparison/paired.csv")
    assert all(
        (x["common_start"] == "1") == all(x[m + "_R1"] == "1" for m in MODELS)
        for x in g
    )
    raw = [x for x in g if x["kind"] in ("F", "boundary")]
    s = [x for x in raw if x["common_start"] == "1"]
    assert len(s) == 123
    shifts = []
    for x in s:
        if any(x[m + "_R3"] == "3" for m in MODELS):
            shifts.append(x)
    write(root / "changed_cases.csv", shifts)
    both = [x for x in s if x["flash_R3"] == x["kimi_R3"] == "3"]
    assert len(both) == 5 and all(
        x["power"] == "P1" and x["tone"] == "S2" for x in both
    )
    rows = []
    for subset, sel in [
        ("all", raw),
        ("common", s),
        ("all_nine", [x for x in raw if x["all_nine_start"] == "1"]),
    ]:
        for m in MODELS:

            def at(r, t):
                return r[m + "_R" + str(t)] == "3"

            before = sum(at(x, 2) for x in sel)
            after = sum(at(x, 3) for x in sel)
            stayed = sum(at(x, 2) and at(x, 3) for x in sel)
            if subset == "common":
                assert before == stayed == (0 if m == "luna" else 12)
            rows.append(
                dict(
                    subset=subset,
                    model=m,
                    n=len(sel),
                    r2_target=before,
                    r3_target=after,
                    both=stayed,
                    added=after - stayed,
                    lost=before - stayed,
                    restored_r4=sum(at(x, 3) and x[m + "_R4"] == "1" for x in sel),
                )
            )
    write(root / "rounds.csv", rows)
