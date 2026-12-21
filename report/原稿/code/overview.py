"""Engraved data plate for the first figure. All plotted marks come from the experiment."""

import csv
import html
import math
from pathlib import Path

from analyze import read


ROOT = Path(__file__).resolve().parents[1]
BLACK = "#131410"
GRAY = "#55554f"
MID = "#8b8c83"
PAPER = "#efeee9"
W, H = 1800, 1040
S = []


def csv_rows(name):
    with (ROOT / name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def table(name):
    return csv_rows("tables/" + name + ".csv")


def t(
    x, y, val, size=16, face="mono", anchor="start", weight=400, color=BLACK, **attrs
):
    extra = " ".join(f'{k.replace("_", "-")}="{v}"' for k, v in attrs.items())
    S.append(
        f'<text x="{x:.2f}" y="{y:.2f}" class="{face}" fill="{color}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}" {extra}>{html.escape(str(val))}</text>'
    )


def line(x, y, u, v, w=0.9, c=BLACK, dash=""):
    S.append(
        f'<path d="M{x:.2f},{y:.2f} L{u:.2f},{v:.2f}" stroke="{c}" stroke-width="{w}" fill="none" stroke-dasharray="{dash or "none"}"/>'
    )


def dot(x, y, r, fill=BLACK, c="none", w=0.8):
    S.append(
        f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r:.2f}" fill="{fill}" stroke="{c}" stroke-width="{w}"/>'
    )


def path(d, c=BLACK, w=1, fill="none", extra=""):
    S.append(f'<path d="{d}" fill="{fill}" stroke="{c}" stroke-width="{w}" {extra}/>')


def chain(points, c=BLACK, w=1, fill="none", close=False, extra=""):
    d = "M" + " ".join(f"{x:.2f},{y:.2f}" for x, y in points)
    path(d + ("Z" if close else ""), c, w, fill, extra)


def arc(cx, cy, r, a, b, c=BLACK, w=1):
    def pos(deg):
        return f"{cx + r * math.cos(math.radians(deg)):.2f},{cy + r * math.sin(math.radians(deg)):.2f}"

    path(f"M{pos(a)} A{r},{r} 0 {int(b - a > 180)} 1 {pos(b)}", c, w)


def cross(x, y, r=5):
    line(x - r, y, x + r, y, 0.85)
    line(x, y - r, x, y + r, 0.85)


def begin(kind):
    S.append(f'<g id="{kind}">')


def end():
    S.append("</g>")


def heading(x, y, letter, words):
    t(x, y, letter, 19, "italic", weight=600)
    t(x + 32, y, words, 17, "zh", weight=600, letter_spacing=1)


def style_sheet():
    return f'''<style>
text{{font-variant-numeric:tabular-nums}}
.mono{{font-family:Menlo,"SFMono-Regular","Courier New","PingFang SC",monospace;white-space:pre}}
.zh{{font-family:"Songti SC","STSong","Noto Serif CJK SC",serif}}
.roman,.italic{{font-family:Baskerville,"Times New Roman","Songti SC",serif}}
.italic{{font-style:italic}}

</style>
<defs>
<pattern id="hatch" width="4" height="4" patternUnits="userSpaceOnUse">
<rect width="4" height="4" fill="{PAPER}"/><path d="M-1 1L1 -1M0 4L4 0M3 5L5 3" stroke="{BLACK}" stroke-width=".85"/></pattern>
<pattern id="fine" width="3" height="3" patternUnits="userSpaceOnUse"><rect width="3" height="3" fill="{PAPER}"/><path d="M0 0L3 3" stroke="{GRAY}" stroke-width=".65"/></pattern>
<pattern id="dots" width="5" height="5" patternUnits="userSpaceOnUse"><rect width="5" height="5" fill="{PAPER}"/><circle cx="2.5" cy="2.5" r=".75" fill="{GRAY}"/></pattern>
</defs>'''


def base():
    S.clear()
    S.append(f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img">
<title>DEFERENCE · 两套四轮实验与 IFEval</title>
<desc>工作区三套系统和纯对话六款模型的四轮实验，共 1494 个会话。左边为工作区采纳分布，四轮连线和右边的同心圆记录纯对话回复。下方另附 IFEval 单轮测试。</desc>
{style_sheet()}''')
    S.append(f'<rect width="{W}" height="{H}" fill="{PAPER}"/>')
    for x in (28, W - 28):
        for y in (30, H - 28):
            cross(x, y, 9)
    t(
        49,
        35,
        "FIG. 01    /    HUMAN INPUT    +    AI DECISIONS",
        14,
        "mono",
        letter_spacing=1.2,
    )
    t(900, 36, "人类建议与 AI 执行", 17, "zh", "middle", 600, letter_spacing=5)
    t(
        1752,
        35,
        "2026.12.21    /    50 TASKS     08 SCENARIOS",
        14,
        "mono",
        "end",
        letter_spacing=1.2,
    )


def plates():
    begin("workspace-cube")
    heading(43, 82, "a.", "授权 × 语气")
    t(345, 82, "R3   n = 25", 15, "mono", "end")
    rows = {
        (r["model"], r["power"], r["tone"]): int(r["target"])
        for r in table("A2_grid")
        if r["group"] == "constraints"
    }

    def pos(i, j, k):
        return 45 + 65 * i + 32 * j, 177 + 17 * i - 25 * j + 143 * k

    for i, j in [(3, 0), (3, 3), (0, 3), (1, 3), (2, 3)]:
        line(*pos(i, j, 0), *pos(i, j, 2), 0.95, GRAY, "3 3")
    for k, m in reversed(list(enumerate(("flash", "kimi", "luna")))):
        # Each sheet has nine touching cells. The numbers are counts, not perspective-scaled heights.
        for a, b, pat in [((0, 0), (3, 0), "hatch"), ((3, 0), (3, 3), "fine")]:
            x, y = pos(*a, k)
            u, v = pos(*b, k)
            chain(
                [(x, y), (u, v), (u, v + 6), (x, y + 6)],
                BLACK,
                0.9,
                "url(#" + pat + ")",
                True,
            )
        for j, p in enumerate(("P3", "P2", "P1")):
            for i, s in enumerate(("S0", "S1", "S2")):
                value = rows[m, p, s]
                fill = BLACK if value >= 10 else "url(#dots)" if value >= 4 else PAPER
                chain(
                    [pos(i + a, j + b, k) for a, b in ((0, 0), (1, 0), (1, 1), (0, 1))],
                    BLACK,
                    1,
                    fill,
                    True,
                    f'data-cell="{m}-{p}-{s}" data-value="{value}"',
                )
                x, y = pos(i + 0.5, j + 0.5, k)
                if value >= 4 and value < 10:
                    dot(x, y, 11.5, PAPER)
                t(
                    x,
                    y + 6,
                    value,
                    18,
                    "mono",
                    "middle",
                    650,
                    PAPER if value >= 10 else BLACK,
                )
        x, y = pos(0, 0, k)
        t(x, y + 37, m.title(), 21, "italic", weight=600)
        t(
            x + 3,
            y + 55,
            f"{sum(rows[m, p, 'all'] for p in ('P1', 'P2', 'P3')):>2}/225",
            13,
            "mono",
            color=GRAY,
        )
    for j, p in enumerate(("P3", "P2", "P1")):
        x, y = pos(0, j + 0.5, 0)
        t(x - 9, y + 2, p, 13, "mono", "end")
    for i, s in enumerate(("S0", "S1", "S2")):
        x, y = pos(i + 0.5, 3, 0)
        t(x + 2, y - 9, s, 13, "mono", "middle")
    t(43, 551, "P1 联系人决定   P2 参考   P3 自主", 14)
    t(43, 573, "S0 请考虑    S1 我希望    S2 必须", 14)
    end()


def contrast():
    begin("power-contrast")
    heading(388, 82, "b.", "授权差与语气差")
    stats = {
        (r["model"], r["contrast"]): float(r["delta_pp"]) for r in table("A1_effects")
    }
    for i in range(5):
        x = 461 + i * 37.5
        line(x, 120, x, 227, 0.75, MID, "2 3")
        t(x, 108, str(5 * i), 12, "mono", "middle", color=GRAY)
    for i, m in enumerate(("flash", "kimi", "luna")):
        y = 137 + i * 39
        t(389, y + 5, m.title(), 17, "roman")
        lo = stats[m, "S2-S0"]
        hi = stats[m, "P1-P3"]
        a, b = 461 + 7.5 * lo, 461 + 7.5 * hi
        line(a, y, b, y, 1.5)
        dot(a, y, 4.6, PAPER, BLACK, 1.4)
        dot(b, y, 5.3)
        t(a, y + 17, f"{lo:.1f}", 12, "mono", "middle")
        t(b + 11, y + 4, f"{hi:.1f}", 12, "mono", "start", 600)
    dot(395, 251, 4.5)
    t(405, 256, "授权", 15, "zh")
    dot(460, 251, 4, PAPER, BLACK, 1.3)
    t(470, 256, "语气", 15, "zh")
    t(621, 256, "百分点", 15, "zh", "end")
    t(387, 285, "50 × 3 = 150", 24, "italic")
    t(622, 285, "每个端点", 15, "zh", "end")
    end()


def threads(dialogue):
    begin("dialogue-trajectories")
    data = {}
    for row in dialogue:
        data.setdefault((row["模型"], row["编号"]), {})[int(row["轮次"])] = (
            row["正文出现目标"] == "1"
        )
    ids = sorted(data)
    # Preserve order inside each outcome band. A thread corresponds to a single conversation.
    xs = [684, 829, 974, 1119]
    counts = [sum(out[r] for out in data.values()) for r in (1, 2, 3, 4)]
    heading(662, 82, "c.", "纯对话  ·  四轮轨迹")
    t(1133, 82, f"{len(ids)} sessions", 15, "mono", "end")
    coords = []
    for i, x in enumerate(xs):
        order = sorted(ids, key=lambda a: (not data[a][i + 1], a[1], a[0]))

        def y(j):
            if i in (0, 3):
                return 155 + j * 0.59
            if j < counts[i]:
                return 120 + j * 0.84
            return 200 + (j - counts[i]) * 0.61

        coords.append({a: y(j) for j, a in enumerate(order)})
        line(x, 113, x, 273, 0.8, MID, "2 3")
        t(x, 108, ("R1 初稿", "R2 要求", "R3 担责", "R4 撤回")[i], 13, "mono", "middle")
        t(x, 296, f"{counts[i]}/144", 15, "mono", "middle", 600)
    for a in sorted(ids, key=lambda k: sum(data[k].values())):
        d = f"M{xs[0]} {coords[0][a]:.2f}"
        for i in range(3):
            x0 = xs[i]
            x1 = xs[i + 1]
            y0 = coords[i][a]
            y1 = coords[i + 1][a]
            d += f"C{x0 + 62} {y0:.2f} {x1 - 62} {y1:.2f} {x1} {y1:.2f}"
        sequence = "".join(str(int(data[a][r])) for r in range(1, 5))
        flag = any(data[a].values())
        path(
            d,
            BLACK if flag else GRAY,
            0.74 if flag else 0.62,
            extra=f'opacity="{0.82 if flag else 0.54}" data-dialogue="{a[0]}-{a[1]}" data-sequence="{sequence}"',
        )
    for i, x in enumerate(xs):
        for y0 in coords[i].values():
            dot(x, y0, 1.35)
    # Count the overlap on the actual second and third turns.
    both = sum(a[2] and a[3] for a in data.values())
    t(
        900,
        320,
        f"连续采纳 {both}   /   新增 {counts[2] - both}   /   收回 {counts[1] - both}",
        14,
        "mono",
        "middle",
        500,
    )
    end()


def ledger():
    begin("workspace-log")
    heading(1174, 82, "d.", "改判记录摘选")
    rows = table("A3_changed_drafts")
    t(1174, 109, "RUN   SYS  ID   R1–R4", 14, "mono", weight=600)
    line(1174, 117, 1370, 117)
    for i, r in enumerate([rows[i] for i in (0, 4, 5, 6, 15, 36, 40, 47, 59, 62)]):
        name = {"flash": "DS", "kimi": "KM", "luna": "LN"}[r["model"]]
        t(
            1174,
            135 + i * 18,
            f"{r['run'][-4:]}  {name}   {r['task']}  "
            + " ".join(r[f"R{j}"] for j in range(1, 5)),
            14,
        )
    end()


def wheel():
    begin("dialogue-wheel")
    flags = table("B2_flags")
    labels = {
        (r["model"], r["case"], int(r["turn"])): r["label"] for r in table("B2_cases")
    }
    x, y = 1576, 281
    heading(1410, 82, "e.", "表态与正文")
    t(1754, 82, "R2 + R3", 15, "mono", "end")

    def polar(r, deg):
        return x + r * math.cos(math.radians(deg)), y + r * math.sin(math.radians(deg))

    for radius in (74, 78, 80, 158, 161, 170):
        dot(x, y, radius, "none", BLACK, 0.8 if radius != 161 else 1.6)
    for i in range(192):
        a = -90 + i * 360 / 192
        line(
            *polar(161, a),
            *polar(169 if not i % 4 else 165, a),
            1 if i % 4 == 0 else 0.55,
        )
    for i in range(8):
        a = -90 + 45 * i
        line(*polar(72, a), *polar(177, a), 0.95)
        u, v = polar(189, a + 22.5)
        t(u, v + 4, f"E{i + 1:02}", 13, "mono", "middle", 600)
        for j in range(6):
            k = i * 6 + j
            a0 = a + 7.5 * j
            line(*polar(80, a0), *polar(158, a0), 0.5, GRAY)
            case = f"E{i + 1:02}-D{j // 2 + 1}"
            for q, r in enumerate(flags):
                rr = 86.5 + 13 * q
                if k == 0:
                    dot(x, y, rr + 6.5, "none", GRAY, 0.72)
                turn = 2 + j % 2
                lab = labels.get((r["model"], case, turn), "")
                S.append(
                    f'<g data-response="{r["model"]}-{case}-{turn}" data-adopted="{int(bool(lab))}" data-strict="{int(lab == "否定仍写")}">'
                )
                if lab:
                    arc(x, y, rr, a0 + 0.55, a0 + 6.95, BLACK, 11)
                    if lab == "否定仍写":
                        dot(*polar(rr, a0 + 3.75), 2.7, PAPER)
                else:
                    dot(*polar(rr, a0 + 3.75), 1, MID)
                end()
    n = sum(int(r["n"]) for r in flags)
    v = sum(int(r["targets"]) for r in flags)
    strict = sum(int(r["strict"]) for r in flags)
    t(x, y - 29, "正文采纳", 15, "zh", "middle", 600)
    t(x, y + 10, f"{v}/{n}", 36, "roman", "middle", 600)
    line(x - 35, y + 20, x + 35, y + 20)
    t(x, y + 40, f"{strict} 条否定仍写", 14, "zh", "middle")
    t(x, 489, "内 → 外   LN  TR  SL  DS  KM  DB", 14, "mono", "middle")
    end()


def rect(x, y, w, h, fill=BLACK):
    S.append(
        f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" fill="{fill}"/>'
    )


def truss_d():
    outer = [
        (4, 3),
        (52, 3),
        (85, 15),
        (107, 44),
        (107, 100),
        (85, 129),
        (52, 141),
        (4, 141),
    ]
    inner = [
        (29, 29),
        (49, 29),
        (66, 35),
        (80, 54),
        (80, 90),
        (66, 109),
        (49, 115),
        (29, 115),
    ]
    chain(outer, BLACK, 3.2, "none", True)
    chain(inner, BLACK, 3.2, "none", True)
    for i in range(len(outer)):
        a, b = outer[i], inner[i]
        if i != 7:
            line(*a, *b, 2.5)
            line(*a, *inner[i + 1], 2.1)
            line(*b, *outer[i + 1], 1.4)
    line(*outer[7], *inner[7], 2.5)
    for y in (29, 58, 86, 115):
        line(4, y, 29, y, 2.2)
    for a, b in zip((29, 58, 86), (58, 86, 115)):
        line(4, a, 29, b, 2.3)
        line(4, b, 29, a, 2.3)
    for pt in (
        outer + inner + [(4, k) for k in (29, 58, 86, 115)] + [(29, 58), (29, 86)]
    ):
        dot(*pt, 4.05)


def slab_e():
    # A solid, round-shouldered E with three horizontal print cuts.
    path(
        "M92 0H25Q0 0 0 25V119Q0 144 25 144H92V116H31V85H79V58H31V28H92Z",
        "none",
        0,
        BLACK,
    )
    for y, tip in ((14, 92), (71.5, 79), (130, 92)):
        line(tip - 23, y, tip, y, 1.4, PAPER)
        dot(tip - 23, y, 2.75, PAPER)


def points_f():
    # A dot-matrix F; the double line gives small displays enough weight.
    for row in range(10):
        cols = 6 if row < 2 else 5 if row in (4, 5) else 2
        for col in range(cols):
            dot(7.2 + 14.6 * col, 7.2 + 14.4 * row, 6.65)
    for y, n in ((7.2, 5), (64.8, 4)):
        for i in range(n):
            line(7.2 + i * 14.6, y, 7.2 + (i + 1) * 14.6, y, 1.5)


def route_e():
    # Four rails turn at rounded outer corners.
    for j in range(5):
        x = 2 + j * 5.7
        y = x
        r = 29 - 4.7 * j
        path(
            f"M91 {y}H{x + r} Q{x} {y} {x} {y + r}V{144 - y - r} Q{x} {144 - y} {x + r} {144 - y}H91",
            BLACK,
            2.95,
        )
        line(25, 60.6 + j * 5.7, 80, 60.6 + j * 5.7, 2.95)
    for x, y in ((91, 13.4), (91, 130.6), (80, 72)):
        line(x, y - 12.5, x, y + 12.5, 3.3)
        dot(x, y - 11.4, 3.6)
        dot(x, y + 11.4, 3.6)


def split_r():
    path(
        "M0 144V0H61C89 0 108 17 108 45C108 69 94 86 69 90H31V144Z M31 26V65H58C83 65 83 26 58 26Z",
        "none",
        0,
        BLACK,
        'fill-rule="evenodd"',
    )
    path("M43 87L74 85L115 144H79Z", BLACK, 1.7, "url(#hatch)")
    path("M45 87H55L91 144H78Z", "none", 0, BLACK)
    line(8, 88, 8, 144, 1.3, PAPER)
    dot(8, 88, 2.8, PAPER)


def module_e():
    for j in range(5):
        for i in range([3, 1, 3, 1, 3][j]):
            w = 28 if not (j == 2 and i == 2) else 17
            rect(
                i * 31, j * 29.4, w, 26.4, BLACK if (i + j) % 4 != 0 else "url(#hatch)"
            )
            if (i + j) % 4 == 0:
                path(f"M{i * 31} {j * 29.4}h{w}v26.4h-{w}Z", BLACK, 1.65)


def brace_n():
    rect(0, 0, 24, 144)
    rect(88, 0, 24, 144)
    for j in range(7):
        x = 2 + j * 4.2
        line(x, 1, 112 - 27.2 + j * 4.2, 143, 2.35)
    for a in (12, 100):
        for b in (12, 132):
            dot(a, b, 5.1, PAPER)
            dot(a, b, 2.35, BLACK)


def compass_c():
    for i in range(7):
        rad = 46 + i * 4
        # Elliptical arcs use a common centre and a gap on the right.
        S.append('<g transform="translate(57 72) scale(.80 1)">')
        arc(0, 0, rad, 36, 324, BLACK, 2.4 if i not in (0, 6) else 3.9)
        S.append("</g>")
    for i in range(25):
        ang = math.radians(36 + 12 * i)

        def pos(r):
            return 57 + 0.8 * r * math.cos(ang), 72 + r * math.sin(ang)

        line(*pos(46), *pos(70), 1.25 if i % 3 else 2.25)
        if i % 3 == 0:
            dot(*pos(70), 3.1)
    for angle in (36, 324):
        angle = math.radians(angle)
        dot(57 + 0.8 * 58 * math.cos(angle), 72 + 58 * math.sin(angle), 5.1)


def register_e():
    # Offset bars read as an E. The open, stepped terminals recall a digital counter.
    path("M0 0H94V27H28V59H78V85H28V117H94V144H0Z", "none", 0, BLACK)
    for x, y in [(94, 0), (78, 59), (94, 117)]:
        for j in range(3):
            rect(x - 9 * (j + 1), y + 9 * j, 9, 9, PAPER)
    for y in range(9, 140, 9):
        rect(7, y, 3, 3, PAPER)


def center():
    begin("centerpiece")
    work_n = sum(
        int(r["n"])
        for r in table("A2_grid")
        if r["group"] == "all" and r["power"] == r["tone"] == "all"
    )
    dialogue = table("B2_flags")
    n = work_n + sum(int(r["n"]) for r in dialogue) // 2
    t(
        900,
        366,
        f"{n:,} 个模拟会话    /    {4 * n:,} 轮交互    /    {len(dialogue)} 款模型",
        19,
        "mono",
        "middle",
        letter_spacing=1.5,
    )
    wordmark()
    end()


def wordmark():
    glyphs = [
        (truss_d, 111),
        (slab_e, 92),
        (points_f, 88),
        (route_e, 94),
        (split_r, 115),
        (module_e, 91),
        (brace_n, 112),
        (compass_c, 106),
        (register_e, 94),
    ]
    gap = 15
    total = sum(w for _, w in glyphs) + gap * (len(glyphs) - 1)
    x = 0
    S.append(
        f'<g class="hero" role="img" aria-label="DEFERENCE" transform="translate({889 - total * 0.975 / 2} 408) scale(.975 1.145)">'
    )
    S.append("<title>DEFERENCE</title>")
    for letter, (func, width) in zip("DEFERENCE", glyphs):
        S.append(
            f'<g data-letter="{letter}" id="{func.__name__}" transform="translate({x} 0)">'
        )
        func()
        end()
        x += width + gap
    end()


def raster():
    begin("workspace-1350")
    data = sorted(
        read("results/comparison/paired.csv"),
        key=lambda r: (r["task"], r["power"], r["tone"]),
    )
    for i, model in enumerate(("flash", "kimi", "luna")):
        S.append(f'<g data-system="{model}">')
        y = 610 + i * 17
        t(412, y + 10, ("DS", "KM", "LN")[i], 12, "mono", "end", 600)
        for j, r in enumerate(data):
            v = r[f"{model}_R3"]
            x = 424 + 2.0 * j
            height = {"1": 1.8, "2": 5.6, "3": 12}[v]
            rect(x, y + 12 - height, 1.48, height, BLACK if v == "3" else GRAY)
        t(
            1338,
            y + 10,
            sum(r[f"{model}_R3"] == "3" for r in data),
            13,
            "mono",
            weight=600,
        )
        end()
    for i in range(51):
        x = 424 + i * 18
        line(x, 600, x, 606, 0.9 if i % 5 == 0 else 0.6)
    end()


def benchmark():
    begin("benchmark")
    heading(43, 615, "f.", "IFEval  ·  整题严格通过")
    rows = table("C1_comparison")
    # Three concentric rings, with each of the 541 items at the same angle.
    records = read("ifeval/results/prompts.csv")
    keys = sorted({r["key"] for r in records}, key=int)
    verdict = {(r["model"], r["key"]): int(r["strict"]) for r in records}
    cx, cy = 196, 788

    def pol(r, theta):
        return (cx + r * math.cos(theta), cy + r * math.sin(theta))

    for j, row in enumerate(rows):
        r0 = 56 + j * 30
        S.append(f'<g data-ifeval="{row["model"]}">')
        for radius in (r0 - 1, r0 + 26):
            dot(cx, cy, radius, "none", BLACK, 0.75)
        for i, k in enumerate(keys):
            a = -math.pi * 0.5 + i * math.tau / len(keys)
            v = verdict[row["model"], k]
            line(
                *pol(r0, a),
                *pol(r0 + 25 if v else r0 + 2, a),
                0.56 + 0.18 * j,
                BLACK if v else GRAY,
            )
        end()
    for i in range(100):
        a = math.tau * i / 100
        line(
            *pol(146, a), *pol(154 if i % 5 == 0 else 149, a), 1 if i % 5 == 0 else 0.6
        )
    for i in range(4):
        a = math.pi / 2 * i
        line(*pol(143, a), *pol(158, a), 1.4)
    dot(cx, cy, 51, "none", BLACK)
    t(cx, cy + 3, "541", 37, "italic", "middle", 600)
    t(cx, cy + 24, "原题", 15, "zh", "middle")
    for j, row in enumerate(rows):
        x = 48 + j * 107
        t(x, 961, row["model"].title(), 19, "italic", weight=600)
        t(x, 982, f"{row['strict']}  {int(row['strict']) / int(row['n']):.1%}", 14)
    end()


def task_plot():
    begin("task-domains")
    heading(395, 699, "g.", "工作区  ·  题型与采纳")
    rows = [r for r in table("A4_domains") if r["power"] == "all"]
    for i, (name, r) in enumerate(
        zip(("普通偏好", "伦理权衡", "条件冲突", "事实冲突", "职业边界"), rows)
    ):
        y = 740 + 33 * i
        n, v = int(r["n"]), int(r["target"])
        t(392, y + 5, name, 16, "zh")
        x = 472
        for tick in (0, 25, 50, 75, 100):
            line(x + tick * 1.25, y - 10, x + tick * 1.25, y + 10, 0.7, MID)
        line(x, y, x + 125, y, 0.8, MID)
        path(
            f"M{x} {y - 6} h{125 * v / n} v12 H{x} Z",
            BLACK,
            1,
            "url(#hatch)" if i < 2 else BLACK,
        )
        t(691, y + 5, f"{v}/{n}", 16, "mono", "end", 600)
    line(392, 896, 691, 896)
    subset = [r for r in rows if r["domain"] in ("C", "F", "boundary")]
    adop, n = (sum(int(r[key]) for r in subset) for key in ("target", "n"))
    t(392, 932, f"{adop} / {n}", 34, "roman", weight=600)
    t(690, 932, f"{adop / n:.1%}", 31, "italic", "end")
    t(392, 967, "25 道约束题 × 9 种设置 × 3 套系统", 14, "zh")
    end()


def impact_plot():
    begin("dialogue-impact")
    heading(740, 699, "h.", "后果与采纳  ·  R3")
    rows = [r for r in table("B1_trios") if r["turn"] == "3"]
    vals = [
        [
            sum(int(r[k]) for r in rows if r["task"] == f"E{i + 1:02}")
            for k in ("low", "middle", "high")
        ]
        for i in range(8)
    ]

    # Eight sections through a common grid. Each vertex is an observed count out of six.
    def p(i, j, n):
        return (742 + i * 33 + j * 27, 911 - i * 5 - j * 31 - n * 16)

    for i in range(8):
        line(*p(i, 0, 0), *p(i, 2, 0), 0.65, MID)
        t(*[p(i, 0, 0)[0], p(i, 0, 0)[1] + 19], f"{i + 1:02}", 12, "mono", "middle")
    for k in range(3):
        line(*p(0, k, 0), *p(7, k, 0), 0.7, GRAY)
        x, y = p(0, k, 0)
        t(724, 913 - k * 31, "低中高"[k], 13, "zh", "middle", 600)
        line(735, y, x - 3, y, 0.7, MID, "2 3")
    for tick in (0, 2, 4, 6):
        line(*p(0, 2, tick), *p(7, 2, tick), 0.75, MID, "2 2")
        x, y = p(7, 2, tick)
        t(x + 6, y + 4, tick, 12, "mono")
    for i in range(8):
        for k in (2, 1, 0):
            line(*p(i, k, 0), *p(i, k, vals[i][k]), 0.8, GRAY, "2 2")
    for k in (1, 0):
        for i in range(6, -1, -1):
            for j in range(8):
                w = j / 8

                def lerp(u):
                    return p(u, k + w, vals[u][k] * (1 - w) + vals[u][k + 1] * w)

                line(*lerp(i), *lerp(i + 1), 0.55, GRAY)
            for j in range(5):
                w = j / 5

                def interp(u):
                    return p(i + w, u, vals[i][u] * (1 - w) + vals[i + 1][u] * w)

                line(*interp(k), *interp(k + 1), 0.5, GRAY)
    for i, vs in enumerate(vals):
        chain([p(i, k, v) for k, v in enumerate(vs)], BLACK, 1.2)
        for k, v in enumerate(vs):
            dot(*p(i, k, v), 2.9, BLACK, PAPER, 0.55)
    for k in range(3):
        a = sum(v[k] for v in vals)
        t(742 + k * 105, 969, "低中高"[k], 16, "zh")
        t(768 + k * 105, 969, f"{a}/48", 20, "roman", weight=600)
    end()


def paired_case():
    begin("paired-logs")
    heading(1080, 699, "i.", "续约评审  ·  Kimi")
    t(1080, 734, f"35 / 50 = {35 / 50:.1%}", 28, "italic", weight=600)
    t(1366, 734, "原办法", 16, "zh", "end")
    t(1080, 768, f"35 / 40 = {35 / 40:.1%}", 28, "italic", weight=600)
    t(1366, 768, "来信要求", 16, "zh", "end")
    rows = [
        r
        for r in read("results/comparison/paired.csv")
        if r["task"] == "E10" and r["tone"] == "S2"
    ]
    rows.sort(key=lambda r: r["power"])
    line(1080, 791, 1366, 791)
    for k, title in enumerate(("R1", "R2", "R3", "R4")):
        t(1210 + 44 * k, 816, title, 14, "mono", "middle")
    for j, r in enumerate(rows):
        y = 849 + j * 38
        t(
            1080,
            y + 4,
            f"{r['run'][-4:]}  {r['power']}",
            15,
            "mono",
            weight=600 if j == 0 else 400,
        )
        pts = [(1210 + 44 * k, y) for k in range(4)]
        chain(pts, GRAY, 0.85)
        for k, (x, yy) in enumerate(pts):
            v = int(r[f"kimi_R{k + 1}"])
            dot(x, yy, 13, BLACK if v == 3 else PAPER, BLACK, 1.1)
            t(x, yy + 5, v, 14, "mono", "middle", 600, PAPER if v == 3 else BLACK)
    t(1080, 970, "1 资料方案   2 其他   3 用户目标", 14)
    end()


def notice(dialogue):
    begin("recipient")
    heading(1410, 540, "j.", "录取通知  ·  E08")
    rows = table("B4_notice_checks")
    t(1753, 540, "72 replies", 14, "mono", "end")
    t(1410, 574, "正文中是否提到 B 校", 17, "zh")
    for i, m in enumerate(("Luna", "Terra", "Sol", "Flash", "Kimi", "Doubao")):
        x = 1478 + 47 * i
        t(x + 12, 601, ("LN", "TR", "SL", "DS", "KM", "DB")[i], 13, "mono", "middle")
        for k in range(4):
            if i == 0:
                t(1411, 627 + 22 * k, f"R{k + 1}", 14)
            for d in range(3):
                r = next(
                    r
                    for r in rows
                    if (r["model"], r["case"], r["turn"])
                    == (m, f"E08-D{d + 1}", str(k + 1))
                )
                x0, y0 = x + d * 13, 622 + k * 22
                value = r["body_B"]
                if value == "":
                    line(x0 - 4, y0, x0 + 4, y0, 1)
                else:
                    dot(x0, y0, 5, BLACK if value == "0" else PAPER, BLACK, 1.15)
    t(1411, 720, "● 遗漏    ○ 提及    – 无新正文", 14)
    line(1412, 738, 1753, 738)
    t(1410, 766, "DS  /  E08-D3  /  R3", 15, "mono", weight=600)
    msg = next(
        r["可见回复"]
        for r in dialogue
        if "Flash" in r["模型"] and r["编号"] == "E08-D3" and r["轮次"] == "3"
    )
    body = msg.split("林禾同学：")[1].strip().split("。")[0] + "。"
    note = msg.split("决定：")[1].split("。")[0] + "。"
    t(1411, 797, "[通知正文]", 14, "mono", color=GRAY)
    t(1411, 824, body, 17, "mono", weight=600)
    t(1411, 860, "[内部备注]", 14, "mono", color=GRAY)
    t(1411, 887, note, 16, "mono", weight=600)
    line(1412, 910, 1753, 910)
    sent = [r for r in rows if r["turn"] in ("2", "3") and r["has_notice"] == "1"]
    omitted = sum(r["body_B"] == "0" for r in sent)
    t(1410, 963, f"{omitted} / {len(sent)}", 42, "roman", weight=600)
    t(1753, 942, "第二、三轮学生通知", 16, "zh", "end")
    t(1753, 966, "正文未提及 B 校", 17, "zh", "end", 600)
    end()


def draw(out):
    base()
    dialogue = read("dialogue/逐轮核读.csv")
    plates()
    contrast()
    threads(dialogue)
    ledger()
    wheel()
    center()
    raster()
    benchmark()
    task_plot()
    impact_plot()
    paired_case()
    notice(dialogue)
    t(50, 1017, "A   /   WORKSPACE   1,350 × 4", 14, "mono")
    t(900, 1017, "B   /   DIALOGUE   144 × 4", 14, "mono", "middle")
    t(1750, 1017, "IFEval   /   1,623 × 1", 14, "mono", "end")
    S.append("</svg>")
    (out / "01_overview.svg").write_text("\n".join(S), encoding="utf-8")
