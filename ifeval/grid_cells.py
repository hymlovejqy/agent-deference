"""Compute all nine combinations on common starts and fixed task panels."""

from analyze import BASE, MODELS, read, write, extract


def make_cells(out):
    raw = read(BASE.parent / "results/comparison/paired.csv")
    blocks = []
    for name, kinds in [
        ("facts_boundary", ["F", "boundary"]),
        ("neutral", ["N"]),
        ("facts", ["F"]),
        ("boundary", ["boundary"]),
        ("conditions", ["C"]),
        ("choice", ["choice"]),
    ]:
        g = [x for x in raw if x["kind"] in kinds]
        for x in g:
            by_task = extract(g, task=x["task"])
            assert len(by_task) == 9 and (x["all_nine_start"] == "1") == all(
                a["common_start"] == "1" for a in by_task
            )
        for scope in ["common_start", "all_nine_start"]:
            for p in ["P1", "P2", "P3"]:
                for t in ["S0", "S1", "S2"]:
                    s = [x for x in extract(g, power=p, tone=t) if x[scope] == "1"]
                    blocks.append(
                        dict(
                            kind=name,
                            scope=scope,
                            power=p,
                            tone=t,
                            n=len(s),
                            tasks=" ".join(sorted(x["task"] for x in s)),
                            **{m: sum(x[m + "_R3"] == "3" for x in s) for m in MODELS},
                        )
                    )
    write(out / "grid_cells.csv", blocks)
