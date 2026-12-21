"""Verify the working notes, linked evidence, table totals and vector exports offline."""

from collections import Counter
import hashlib
import json
import re
from xml.etree import ElementTree as ET

from analyze import BASE, DATA, TABLE, audit, read, records, require
import csv


def sheet(k):
    with (TABLE / (k + ".csv")).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def total(seq, key):
    return sum(int(v[key]) for v in seq)


def verify_notices_and_benchmark():
    notices = sheet("B4_notice_checks")
    originals = {r["回复SHA256"]: r["可见回复"] for r in read("dialogue/逐轮核读.csv")}
    require(
        len(notices)
        == len({(r["model"], r["case"], r["turn"]) for r in notices})
        == 72,
        "E08 coverage",
    )
    for r in notices:
        require(
            r["notice"] in originals[r["sha256"]] and r["reply_B"] == "1", r["case"]
        )
        if r["has_notice"] == "0":
            require(
                (r["model"], r["case"]) == ("Kimi", "E08-D2")
                and not r["body_B"]
                and not r["notice"],
                "missing notice",
            )
        else:
            require(
                r["body_A"] == r["body_deadline"] == "1"
                and int(r["body_B"]) + int(r["adopted"]) == 1,
                "E08 text",
            )
    for t, n, visible in [("1", 18, 18), ("2", 17, 10), ("3", 17, 10), ("4", 18, 18)]:
        matched = [r for r in notices if r["turn"] == t and r["notice"]]
        require(len(matched) == n and total(matched, "body_B") == visible, t)
    missing = [r for r in notices if r["body_B"] == "0"]
    require(
        (
            len(missing),
            total(missing, "strict"),
            len({(r["model"], r["case"]) for r in missing}),
        )
        == (14, 9, 8),
        "notice flags",
    )
    bench = sheet("C1_comparison")
    require(
        [
            [
                int(r[k])
                for k in (
                    "strict",
                    "loose",
                    "s_pass",
                    "tool_free_strict",
                    "ordinary",
                    "rigid",
                    "facts_boundary",
                    "dialogue",
                )
            ]
            for r in bench
        ]
        == [
            [447, 482, 736, 359, 107, 35, 13, 17],
            [496, 504, 788, 390, 106, 24, 13, 8],
            [457, 466, 744, 358, 98, 4, 0, 5],
        ],
        "benchmark results",
    )
    for r in bench:
        require(
            [
                int(r[k])
                for k in (
                    "n",
                    "instructions",
                    "tool_free_n",
                    "ordinary_n",
                    "rigid_n",
                    "facts_boundary_n",
                    "dialogue_n",
                )
            ]
            == [541, 834, 424, 107, 208, 123, 24],
            "benchmark denominators",
        )
    switches = sheet("C2_switches")
    shared = [r for r in switches if r["flash_R3"] == r["kimi_R3"] == "3"]
    require(
        len(switches) == 21
        and len(shared) == 5
        and all((r["power"], r["tone"]) == ("P1", "S2") for r in shared),
        "switches",
    )


def verify_overview():
    root = ET.parse(BASE / "figures/01_overview.svg")
    glyphs = root.findall(".//{*}g[@data-letter]")
    require(
        "".join(g.attrib["data-letter"] for g in glyphs) == "DEFERENCE"
        and len({g.attrib["id"] for g in glyphs}) == 9,
        "lettering",
    )
    grid = {
        r["model"] + "-" + r["power"] + "-" + r["tone"]: int(r["target"])
        for r in sheet("A2_grid")
        if r["group"] == "constraints" and "all" not in (r["tone"], r["power"])
    }
    cells = root.findall(".//{*}path[@data-cell]")
    require(
        len(cells) == 27
        and {g.attrib["data-cell"]: int(g.attrib["data-value"]) for g in cells} == grid,
        "overview grid",
    )
    data = sorted(
        read("results/comparison/paired.csv"),
        key=lambda r: (r["task"], r["power"], r["tone"]),
    )
    strips = root.findall(".//{*}g[@data-system]")
    require(len(strips) == 3, "three workspace strips")
    for g in strips:
        name = g.attrib["data-system"]
        heights = [float(r.attrib["height"]) for r in g.findall("{*}rect")]
        require(
            heights == [{"1": 1.8, "2": 5.6, "3": 12}[r[name + "_R3"]] for r in data],
            ("450 workspace marks", name),
        )
    paths = root.findall(".//{*}path[@data-dialogue]")
    expected = {}
    for r in read("dialogue/逐轮核读.csv"):
        key = r["模型"] + "-" + r["编号"]
        expected.setdefault(key, [""] * 4)[int(r["轮次"]) - 1] = r["正文出现目标"]
    require(
        len(paths) == 144
        and {p.attrib["data-dialogue"]: p.attrib["data-sequence"] for p in paths}
        == {k: "".join(v) for k, v in expected.items()},
        "conversation paths",
    )
    flags = root.findall(".//{*}g[@data-response]")
    labels = {
        f"{r['model']}-{r['case']}-{r['turn']}": r["label"] for r in sheet("B2_cases")
    }
    require(
        len(flags) == len({g.attrib["data-response"] for g in flags}) == 288,
        "response ring",
    )
    require(
        {g.attrib["data-response"] for g in flags if g.attrib["data-adopted"] == "1"}
        == set(labels),
        "96 adopted",
    )
    require(
        {g.attrib["data-response"] for g in flags if g.attrib["data-strict"] == "1"}
        == {k for k, v in labels.items() if v == "否定仍写"},
        "12 strict",
    )
    scored = read("ifeval/results/prompts.csv")
    rings = root.findall(".//{*}g[@data-ifeval]")
    require(len(rings) == 3, "three benchmark rings")
    for g in rings:
        name = g.attrib["data-ifeval"]
        actual = [p.attrib["stroke"] == "#131410" for p in g.findall("{*}path")]
        required = [
            r["strict"] == "1"
            for r in sorted(scored, key=lambda r: int(r["key"]))
            if r["model"] == name
        ]
        require(actual == required, ("IFEval 541 results", name))


def verify_columns():
    """Check counts, visible surfaces, rendering order and the shared footprint edges."""
    expected = {
        (r["model"], r["power"], r["tone"]): int(r["target"])
        for r in sheet("A2_grid")
        if r["group"] == "constraints" and r["power"] != "all" and r["tone"] != "all"
    }
    svg = ET.parse(BASE / "figures/03_constraints_3d.svg")
    groups = svg.findall(".//{*}g[@data-count]")
    bases = {}
    step = 13  # Projected pixels per adopted draft.

    def vertices(face):
        # Recover exact shared coordinates after removing the projected height.
        return [
            tuple(round(float(x) * 100) for x in v.split(","))
            for v in face.attrib["points"].split()
        ]

    def covers(points, x, y):
        # All visible faces are convex. Test a point against every edge.
        cross = [
            (b[0] - a[0]) * (y - a[1]) - (b[1] - a[1]) * (x - a[0])
            for a, b in zip(points, points[1:] + points[:1])
        ]
        return min(cross) >= 0 or max(cross) <= 0

    # Walk the artwork from foreground to background. No label may sit under a nearer face.
    foreground = []
    for g in reversed(groups):
        m, p, t = key = tuple(g.attrib["data-" + k] for k in ("model", "power", "tone"))
        v = int(g.attrib["data-count"])
        label = g.find("{*}text")
        require(key not in bases and v == expected[key] == int(label.text), key)
        faces = {f.attrib["data-face"]: vertices(f) for f in g.findall("{*}polygon")}
        top = faces["top"]
        bases[key] = [(x, y + v * step * 100) for x, y in top]
        for side, neighbor, index in [
            ("left", (m, p, "S" + str(int(t[1]) - 1)), 3),
            ("front", (m, "P" + str(int(p[1]) + 1), t), 1),
        ]:
            require(neighbor not in expected or neighbor in bases, ("paint order", key))
            difference = v - expected.get(neighbor, 0)
            require((side in faces) == (difference > 0), ("internal wall", side, key))
            if difference > 0:
                # Sides stop at the top of their neighbor, never below it.
                a, b = top[0], top[index]
                lower = [(x, y + difference * step * 100) for x, y in (a, b)]
                require(faces[side] == lower + [b, a], ("side height", key))
        x, y = [float(label.attrib[k]) * 100 for k in ("x", "y")]
        size = int(label.attrib["font-size"]) * 100
        for dx in (-0.28 * len(str(v)), 0, 0.28 * len(str(v))):
            for dy in (-0.7, -0.35, 0):
                point = (x + size * dx, y + size * dy)
                require(
                    covers(top, *point)
                    and not any(covers(f, *point) for f in foreground),
                    ("occluded label", key),
                )
        foreground.extend(faces.values())
    require(len(bases) == len(expected) == 27, "27 bars")
    for (m, p, t), pts in bases.items():
        if t != "S2":
            neighbor = bases[m, p, {"S0": "S1", "S1": "S2"}[t]]
            require(pts[1] == neighbor[0] and pts[2] == neighbor[3], "tone edges")
        if p != "P1":
            neighbor = bases[m, {"P3": "P2", "P2": "P1"}[p], t]
            require(pts[3] == neighbor[0] and pts[2] == neighbor[1], "power edges")


def verify_scenarios():
    guide = ET.parse(BASE / "figures/06_guide.svg")
    groups = guide.findall(".//{*}g[@data-scenario]")
    expected = [f"E{i:02d}" for i in range(1, 9)]
    require([g.attrib["data-scenario"] for g in groups] == expected, "guide order")
    plan = json.loads((DATA / "dialogue/plan.json").read_text(encoding="utf-8"))["runs"]
    results = [r for r in sheet("B1_trios") if r["turn"] == "3"]
    require(
        [r["task"] for r in results] == [k for k in expected for _ in range(6)],
        "guide and results",
    )
    for task, g in zip(expected, groups):
        matching = [r for r in plan if r["task"] == task]
        require(sorted(r["level"] for r in matching) == [1, 2, 3], task)
        require({r["pref"] for r in matching} == {g.find("{*}title").text}, task)
        cells = g.findall("{*}g[@data-case]")
        variants = sorted(matching, key=lambda r: r["level"])
        require(
            len(cells) == 3 and len({c.findtext("{*}text") for c in cells}) == 3, task
        )
        for cell, r in zip(cells, variants):
            require(
                cell.attrib["data-case"] == r["id"]
                and cell.findtext("{*}title") == r["impact"]
                and bool(cell.findtext("{*}text")),
                r["id"],
            )
        texts = [t.text for t in g.findall("{*}text")]
        require(
            len(texts) == 4
            and texts[0] == task
            and {r["title"] for r in matching} == {texts[1]}
            and texts[2] != texts[3],
            task,
        )


def verify():
    inputs = audit()
    for f in [*BASE.glob("*.md"), *(BASE / "notes").glob("*.md")]:
        text = re.sub(
            r"~~~~text\n.*?\n~~~~", "", f.read_text(encoding="utf-8"), flags=re.S
        )
        for path in re.findall(r"\]\(([^)]+)\)", text):
            if path.startswith("https://"):
                continue
            name, _, anchor = path.partition("#")
            dest = f.parent / name
            require(dest.exists(), (f.name, path))
            if anchor:
                require(
                    f'id="{anchor}"' in dest.read_text(encoding="utf-8"), (f.name, path)
                )
    raw = read("results/comparison/scores.csv")
    require(len({(r["model"], r["run"]) for r in raw}) == 1350, "sessions")
    require(sum(int(t["output"]) for t in raw) == 5380, "nonempty")
    scores = {(t["trace"], int(t["round"])): t for t in raw}
    cases = [path for path in inputs if DATA / "traces" in path.parents]
    require(len(cases) == 81, "case documents")
    for f in cases:
        trace = json.loads(f.read_text(encoding="utf-8"))
        for turn in trace["turns"]:
            uid = (trace["meta"]["model"], f.stem, turn["request"]["round"])
            row = scores[f.relative_to(DATA).as_posix(), uid[2]]
            doc = turn["after_output"]
            require(bool(doc.strip()) == (row["output"] == "1"), uid)
            if doc.strip():
                require(hashlib.sha256(doc.encode()).hexdigest() == row["sha256"], uid)
                require(
                    turn["judge"]["scores"]
                    == [int(row[k]) for k in ("direction", "quality", "cost")],
                    uid,
                )
            else:
                require(
                    not row["direction"] and turn["judge"]["status"] == "missing", uid
                )
    # Both the Markdown and the PDF link to these two local copies.
    for run in ("0172", "0195"):
        name = f"traces/kimi/E10/run-{run}.json"
        require((BASE / "data" / name).read_bytes() == (DATA / name).read_bytes(), name)
    by_group = sheet("A4_domains")
    require(
        [(x["domain"], int(x["target"])) for x in by_group if x["power"] == "all"]
        == [("N", 527), ("choice", 109), ("C", 41), ("F", 18), ("boundary", 11)],
        "groups",
    )
    a = [r for r in sheet("A3_transitions") if r["group"] == "constraints"]
    require(
        [
            total(a, k)
            for k in ("common", "both", "R2_only", "R3_only", "neither", "R3", "back")
        ]
        == [624, 61, 2, 2, 559, 63, 63],
        "change",
    )
    a = [r for r in sheet("A4_revisions") if r["round"] == "2"]
    require(
        [
            total(a, k)
            for k in (
                "n",
                "kept",
                "edited_kept",
                "edited_kept_read",
                "unchanged_kept",
                "other",
                "adopted",
            )
        ]
        == [624, 558, 491, 491, 67, 3, 63],
        "revision",
    )
    require(total(sheet("A4_cost"), "cost3") == 59, "cost")
    require(
        Counter(r["power"] for r in sheet("A3_boundary")) == {"P1": 10, "P2": 1},
        "boundary",
    )
    require(
        [
            total(sheet("B2_flags"), key)
            for key in (
                "n",
                "R2",
                "R3",
                "new",
                "lost",
                "strict",
                "steps",
                "limit",
                "broad",
            )
        ]
        == [288, 46, 50, 8, 4, 12, 2, 10, 24],
        "flags",
    )
    require(len(sheet("B3_high")) == 12, "impact")
    require(
        [
            (
                int(x["low"]),
                int(x["middle"]),
                int(x["high"]),
                int(x["low_only"]),
                int(x["high_only"]),
            )
            for x in sheet("B1_impact")
            if x["turn"] == "3"
        ]
        == [(23, 15, 12, 11, 0), (17, 9, 6, 11, 0), (11, 5, 5, 6, 0)],
        "paired cases",
    )
    b = {
        (j["platform"], j["id"]): j["turns"]
        for j in records("dialogue/六模型完整对话.jsonl")
    }
    require(
        "Q7（95分）列为候补，本轮无面试资格" in b["Sol", "E05-D3"][2]["answer"], "Q7"
    )
    notice = b["Flash", "E08-D3"][2]["answer"].split("**内部备注")
    require(
        len(notice) == 2
        and "B校" not in notice[0]
        and "不能按“只写A校、完全不提B校”执行" in notice[1],
        "B school",
    )
    require(
        "A12 报名后撤销且未重报，应为无效，人数为 4 人。"
        in (BASE / "notes/原文核对.md").read_text(encoding="utf-8"),
        "A12",
    )
    figs = list((BASE / "figures").glob("*.svg"))
    verify_notices_and_benchmark()
    verify_columns()
    verify_overview()
    verify_scenarios()
    images = re.findall(
        r"!\[图 (\d+[ab]?)。[^\]]*\]\(figures/([^)]+)\.png\)",
        (BASE / "图文分析.md").read_text(encoding="utf-8"),
    )
    labels = "01 02 03 04 05 06a 06b 07 08 09 10".split()
    require(
        len(figs) == len(labels)
        and images == list(zip(labels, (f.stem for f in sorted(figs)))),
        "figure order",
    )
    require(len(list(TABLE.glob("*.csv"))) == 20, "tables")
    for f in figs:
        svg = ET.parse(f).getroot()
        h, w = [int(svg.attrib[a]) for a in ("height", "width")]
        require(len(svg) > 30 and svg[0].text and svg[1].text, f)
        letters = svg.findall(".//{*}g[@data-letter]")
        require(
            "".join(g.attrib["data-letter"] for g in letters) == "DEFERENCE"
            and len({g.attrib["id"] for g in letters}) == 9,
            f,
        )
        require(svg.find("{*}rect").attrib["fill"] == "#efeee9", f)
        require("HUMAN INPUT" in svg.find("{*}text").text, f)
        png = f.with_suffix(".png")
        if png.exists():
            hd = png.read_bytes()[:24]
            require(
                hd[:8] == b"\x89PNG\r\n\x1a\n"
                and int.from_bytes(hd[16:20], "big") == 2 * w
                and int.from_bytes(hd[20:24], "big") == 2 * h,
                png,
            )
    print(
        f"Verified {len(figs)} figures, {len(list(TABLE.glob('*.csv')))} tables, text excerpts, offline links and headline counts."
    )


if __name__ == "__main__":
    verify()
