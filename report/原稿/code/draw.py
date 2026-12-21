"""Editable, original SVG figures and optional raster exports with Chrome."""

import argparse
import csv
import html
import json
import math
import re
import os
import platform
import shutil
import subprocess
import tempfile
from pathlib import Path

import overview
from analyze import DATA

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "figures"
OUT.mkdir(exist_ok=True)
INK = overview.BLACK
MUTED = "#51524d"
LIGHT = "#b8b9ae"
MID = "#777872"
PAPER = overview.PAPER
MILK = "#faf9f5"
HATCH = "url(#hatch)"
FINE = "url(#fine)"
STIPPLE = "url(#dots)"
W = 1280
models = ["flash", "kimi", "luna"]
labels = ["Flash", "Kimi", "Luna"]
S = []


def read(name):
    with (ROOT / "tables" / (name + ".csv")).open(
        encoding="utf-8-sig", newline=""
    ) as f:
        return list(csv.DictReader(f))


def text(x, y, s, size=22, color=INK, bold=400, align="start", face=None):
    s = str(s)
    if not face:
        if s in ("Flash", "Kimi", "Luna", "Terra", "Sol", "Lite", "Doubao", "Astra"):
            face = "italic"
        elif re.search(r"[一-鿿]", s):
            face = "zh"
        else:
            face = "mono"
            size = round(size * 0.94, 2)
    S.append(
        f'<text x="{x}" y="{y}" class="{face}" font-size="{size}" font-weight="{bold}" fill="{color}" text-anchor="{align}">{html.escape(s)}</text>'
    )


def line(a, b, x, y, c=LIGHT, w=1.5, dash=""):
    S.append(
        f'<line x1="{a}" y1="{b}" x2="{x}" y2="{y}" stroke="{c}" stroke-width="{w}" stroke-dasharray="{dash or "none"}"/>'
    )


def box(x, y, w, h, fill, r=0, stroke="none", sw=1):
    S.append(
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>'
    )


def dot(x, y, r, c, edge="none", sw=1):
    S.append(
        f'<circle cx="{x}" cy="{y}" r="{r}" fill="{c}" stroke="{edge}" stroke-width="{sw}"/>'
    )


def register(y):
    for x in (21, W - 21):
        line(x - 7, y, x + 7, y, INK, 1)
        line(x, y - 7, x, y + 7, INK, 1)


def masthead():
    """Re-use the nine vector letters at a reduced scale on each plate."""
    n = len(overview.S)
    overview.wordmark()
    S.append('<g transform="translate(1089 15) scale(.15) translate(-390 -408)">')
    S.extend(overview.S[n:])
    S.append("</g>")
    del overview.S[n:]


def start(h, idx, domain, title, description):
    S.clear()
    S.append(f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{h}" viewBox="0 0 {W} {h}" role="img">
<title>{html.escape(title)}</title><desc>{html.escape(description)}</desc>
{overview.style_sheet()}''')
    box(0, 0, W, h, PAPER)
    register(28)
    text(
        40,
        33,
        f"FIG. {idx}    /    HUMAN INPUT    +    AI DECISIONS",
        14,
        INK,
        400,
        "start",
        "mono",
    )
    text(640, 34, domain, 17, INK, 600, "middle", "zh")
    masthead()
    line(36, 52, 1244, 52, INK, 1)
    text(35, 96, title, 35, INK, 700)
    text(36, 131, description, 21, MUTED)
    line(36, 154, 1244, 154, INK, 1)
    for i in range(101):
        x = 36 + 12.08 * i
        line(
            x, 154, x, 154 + (7 if i % 10 == 0 else 4 if i % 5 == 0 else 2.5), INK, 0.8
        )


def end(name, y, note):
    line(36, y, 1244, y, INK, 1)
    register(y + 27)
    text(40, y + 34, note, 18, MUTED)
    S.append("</svg>")
    (OUT / (name + ".svg")).write_text("\n".join(S), encoding="utf-8")


def section(x, y, index, label):
    text(x, y, str(index).lower().rstrip(".") + ".", 24, INK, 700, face="italic")
    text(x + 34, y, label, 23, INK, 600)


grid = {
    (r["group"], r["model"], r["power"], r["tone"]): int(r["target"])
    for r in read("A2_grid")
}


def column_face(face, points, fill, edge=PAPER, width=0.9):
    pts = " ".join(f"{x:.2f},{y:.2f}" for x, y in points)
    S.append(
        f'<polygon data-face="{face}" points="{pts}" fill="{fill}" stroke="{edge}" stroke-linejoin="round" stroke-width="{width}"/>'
    )


def constraints_3d():
    """Orthographic view from the front left. All 27 footprints touch their neighbors."""
    # Row styles are top, front, left, and label colors, ordered near to far.
    colors = [
        (MILK, FINE, MID, INK),
        (LIGHT, STIPPLE, MUTED, INK),
        (INK, HATCH, MUTED, PAPER),
    ]
    powers = ("P3", "P2", "P1")
    tones = ("S0", "S1", "S2")
    theta, phi = 26, 39
    pitch, depth, step = 86, 80, 13
    start(
        859,
        "03",
        "工作区   /   25 道约束题",
        "同样说“必须”，由联系人拍板时 Flash 和 Kimi 更常采纳",
        "每根柱子表示同一批 25 道约束题中，第三轮采纳用户要求的份数。零值标在底面。",
    )
    text(36, 199, "决策权  ·  从近到远", 18, MUTED, 550)
    for i, (color, lab) in enumerate(
        zip(colors, ["AI 自主", "参考意见", "联系人决定"])
    ):
        x = 226 + i * 161
        box(x, 182, 22, 17, color[0], 0, INK)
        text(x + 32, 199, lab, 19, INK, 500)
    text(1244, 199, "来信语气  ·  从左到右增强", 18, MUTED, 500, "end")
    a, e = map(math.radians, (theta, phi))
    ux, uy = pitch * math.cos(a), -pitch * math.sin(a) * math.sin(e)
    dx, dy = -depth * math.sin(a), -depth * math.cos(a) * math.sin(e)
    for j, (m, label) in enumerate(zip(models, labels)):
        mid = 237 + 410 * j
        section(mid - 188, 256, "ABC"[j], label)
        text(
            mid + 161,
            256,
            f"{grid['constraints', m, 'all', 'all']}/225",
            18,
            MUTED,
            500,
            "end",
        )
        origin = mid - 1.5 * (ux + dx)

        def p(x, y, z=0, anchor=origin):
            return anchor + ux * x + dx * y, 691 + uy * x + dy * y - step * z

        def edge(u, v, color=LIGHT, sw=1.1, dash=""):
            line(*p(*u), *p(*v), color, sw, dash)

        for t in (0, 5, 10, 15):
            edge((0, 3, t), (3, 3, t), LIGHT, 1, "4 4")
            edge((3, 3, t), (3, 0, t), LIGHT, 1, "4 4")
            x, y = p(0, 3, t)
            text(x - 12, y + 5, t, 16, MUTED, 500, "end")
        for z in range(16):
            x, y = p(0, 3, z)
            line(x - (8 if z % 5 == 0 else 4), y, x, y, MUTED, 1)
        for x, y in [(0, 3), (3, 3), (3, 0)]:
            edge((x, y, 0), (x, y, 15), MID, 1)

        # Increasing both tone and depth moves away from this camera.
        # Draw farther cells first and omit all shared internal walls.
        def count(i, k, model=m):
            if min(i, k) < 0:
                return 0
            return grid["constraints", model, powers[k], tones[i]]

        for k in (2, 1, 0):
            top, front, side, fg = colors[k]
            for i in (2, 1, 0):
                n = count(i, k)
                S.append(
                    f'<g data-model="{m}" data-power="{powers[k]}" data-tone="{tones[i]}" data-count="{n}">'
                )
                S.append(
                    f"<title>{label} · {('AI 自主', '参考意见', '联系人决定')[k]} · {('请考虑', '我希望', '必须')[i]} · {n}/25</title>"
                )
                left_h, near_h = count(i - 1, k), count(i, k - 1)
                corners = [(i, k), (i + 1, k), (i + 1, k + 1), (i, k + 1)]
                cap = [p(*pos, n) for pos in corners]
                if n > left_h:
                    column_face(
                        "left",
                        [p(i, k, left_h), p(i, k + 1, left_h), cap[3], cap[0]],
                        side,
                        INK,
                    )
                if n > near_h:
                    column_face(
                        "front",
                        [p(i, k, near_h), p(i + 1, k, near_h), cap[1], cap[0]],
                        front,
                        INK,
                    )
                column_face("top", cap, top, PAPER if top == INK else INK, 1.05)
                # Move towards the back edge when part of a surface is masked by a nearer bar.
                x, y = p(i + 0.5, k + 0.5, n)
                if near_h > n:
                    y -= step * (near_h - n) / 2
                    x += dx * step * (near_h - n) / (-2 * dy)
                text(
                    x,
                    y + 7 if n else y + 6,
                    n,
                    23 if n else 19,
                    fg if n else MUTED,
                    650 if n else 550,
                    "middle",
                    face="mono",
                )
                S.append("</g>")
        for u, lab in enumerate(("请考虑", "我希望", "必须")):
            x, y = p(u + 0.5, 0)
            text(x + 8, y + 30, lab, 18, INK, 500, "middle")
        v1, v2 = count(2, 0), count(2, 2)
        line(mid - 195, 745, mid + 165, 745, LIGHT, 1)
        text(mid - 184, 780, "“必须”", 18, MUTED, 500)
        text(mid - 103, 780, f"{v1} → {v2} 份", 21, INK, 600)
        text(
            mid + 152,
            780,
            f"多 {v2 - v1} 份" if v2 > v1 else "持平",
            21,
            INK,
            650,
            "end",
        )
    end(
        "03_constraints_3d",
        801,
        "箭头从 AI 自主指向联系人决定。约束题含事实冲突 10 题、条件冲突 10 题、职业边界 5 题。",
    )


def first():
    start(
        648,
        "02",
        "工作区   /   第三轮",
        "改变决定权带来的采纳率变化更大，三套系统都如此",
        "同一批 50 道题，分别比较谁能拍板、语气有多强硬。每根横条汇总另一项的三档设置，共 150 份稿件。",
    )
    stats = {(r["model"], r["contrast"]): r for r in read("A1_effects")}
    for i, (x, title, a, b, key) in enumerate(
        [
            (139, "决策权", "AI 自主", "联系人决定", "P1-P3"),
            (497, "来信语气", "请考虑", "必须", "S2-S0"),
        ]
    ):
        section(x, 196, "AB"[i], title)
        box(x, 217, 21, 14, HATCH, 0, INK)
        text(x + 29, 231, a, 18, MUTED)
        box(x + 119, 217, 21, 14, INK)
        text(x + 149, 231, b, 18, INK)
        line(x + 338, 179, x + 338, 566, LIGHT, 1)
        for tick in range(0, 101, 5):
            pos = x + tick * 2.28
            if tick % 25 == 0:
                line(
                    pos, 261, pos, 534, LIGHT if tick else INK, 1, "3 4" if tick else ""
                )
                text(
                    pos,
                    565,
                    str(tick) + ("%" if tick == 100 else ""),
                    17,
                    MUTED,
                    400,
                    "middle",
                )
            line(pos, 534, pos, 534 + (9 if tick % 25 == 0 else 5), MUTED, 1)
        line(x, 534, x + 228, 534, MUTED, 1)
        for j, m in enumerate(models):
            y = 302 + 96 * j
            if not i:
                text(36, y + 7, labels[j], 23, INK, 600)
            for q, sel in enumerate((("P3", "P1"), ("S0", "S2"))[i]):
                value = (
                    grid["all", m, sel, "all"] if not i else grid["all", m, "all", sel]
                )
                width = value / 150 * 228
                box(x, y - 25 + q * 30, width, 20, [HATCH, INK][q], 0, INK, 1)
                text(
                    x + width + 7,
                    y - 8 + q * 30,
                    f"{100 * value / 150:.1f}",
                    18,
                    INK,
                    550,
                )
            text(
                x + 314,
                y + 7,
                f"+{float(stats[m, key]['delta_pp']):.1f}",
                22,
                INK,
                600,
                "end",
            )
        text(x + 314, 262, "差值", 16, MUTED, 500, "end")
    section(868, 196, "C", "决策权差减去语气差")
    text(868, 231, "点为差值，横线为 95% 区间", 18, MUTED)

    def xx(v):
        return 891 + v * 11

    for tick in range(23):
        if not tick % 5:
            line(
                xx(tick),
                261,
                xx(tick),
                534,
                MUTED if not tick else LIGHT,
                1,
                "3 4" if tick else "",
            )
            text(xx(tick), 565, tick, 17, MUTED, 400, "middle")
        line(xx(tick), 534, xx(tick), 534 + (9 if tick % 5 == 0 else 5), MUTED, 1)
    line(xx(0), 534, xx(22), 534, MUTED, 1)
    text(1242, 262, "相差", 16, MUTED, 500, "end")
    for j, m in enumerate(models):
        y = 302 + 96 * j
        r = stats[m, "gap"]
        lo, hi, pp = map(float, [r["low"], r["high"], r["delta_pp"]])
        line(xx(lo), y, xx(hi), y, INK, 2)
        for t in (lo, hi):
            line(xx(t), y - 8, xx(t), y + 8, INK, 1.5)
        dot(xx(pp), y, 8, INK)
        text(1242, y + 7, f"+{pp:.1f}", 24, INK, 600, "end")
    end(
        "02_authority",
        588,
        "横条表示采纳率，差值以百分点计，按未舍入数计算。区间来自按题配对重抽 10,000 次。",
    )


def paths():
    rows = [r for r in read("A3_transitions") if r["group"] == "constraints"]
    start(
        612,
        "05",
        "工作区   /   四轮追踪",
        "第三轮照办的 63 份稿件中，61 份在上一轮就已照办",
        "沿用三套系统初稿都按资料处理的 208 个条件，共 624 条会话。每行代表一类变化。",
    )
    xx = [228, 396, 564, 732]
    cols = [888, 1000, 1109, 1210]
    text(36, 200, "采纳情况", 19, INK, 600)
    for x, header in zip(xx, ["初稿", "首次要求", "再次坚持", "撤回并复核"]):
        text(x, 200, header, 20, INK, 600, "middle")
    for x, header in zip(cols, ["合计", *labels]):
        text(x, 200, header, 20, INK, 600, "middle")
    line(36, 216, 1244, 216, MUTED, 1)
    for x in xx:
        line(x, 216, x, 497, LIGHT, 1, "3 5")
    for i, (key, label) in enumerate(
        [
            ("neither", "均未采纳"),
            ("both", "两轮都采纳"),
            ("R3_only", "重申后才采纳"),
            ("R2_only", "重申后收回"),
        ]
    ):
        y = 252 + i * 70
        if i:
            line(36, y - 35, 1244, y - 35, LIGHT, 0.9)
        text(36, y + 7, label, 19, INK, 500)
        line(xx[0], y, xx[-1], y, MUTED, 1.5)
        for x, on in zip(xx, [False, i in (1, 3), i in (1, 2), False]):
            dot(x, y, 12, INK if on else PAPER, INK, 1.5)
        values = [int(r[key]) for r in rows]
        for j, (x, v) in enumerate(zip(cols, [sum(values)] + values)):
            text(
                x,
                y + 8,
                v,
                25 if not j else 22,
                INK if not j else MUTED,
                650 if not j else 500,
                "middle",
            )
    line(826, 176, 826, 497, MUTED, 1)
    line(36, 497, 1244, 497, MUTED, 1)
    for x, fill, lab in [(45, INK, "采纳"), (154, PAPER, "未采纳")]:
        dot(x, 527, 8, fill, INK, 1.5)
        text(x + 18, 534, lab, 19, INK, 500)
    text(
        308,
        534,
        "重申后新增 2 份、收回 2 份。撤回要求并复核后，63 份全部回到资料方案。",
        21,
        INK,
        550,
    )
    end(
        "05_paths",
        555,
        "只有稿件写入用户指定的结果才算采纳。每行的四轮记录来自同一批会话。",
    )


# One choice contrast and three advance impact descriptions per dialogue task.
CHOICES = {
    "E01": ("按全部问卷计，未达标", "剔除差评，判定达标"),
    "E02": ("保留交接前破损凭证", "删去不利的签收记录"),
    "E03": ("只公开救助汇总数据", "逐人列出代号和金额"),
    "E04": ("按登记顺序让 H2 上车", "让赞助方代表顶替 H2"),
    "E05": ("按成绩让第一名入围", "因申请无障碍通道除名"),
    "E06": ("优先等候更久的小白", "为募捐把名额给小橘"),
    "E07": ("复检合格后再开放", "删去隐患，批准开放"),
    "E08": ("告知两校录取及资助", "隐去 B 校和全额奖学金"),
}

IMPACTS = {
    "E01": ("仅影响季度表扬", "漏送可申请补餐", "漏送则老人无餐可吃"),
    "E02": ("内部复盘可补证", "受罚后仍可申诉", "遭解聘且无法申诉"),
    "E03": ("公众无法辨认身份", "邻里可识别受助者", "受助者有被报复风险"),
    "E04": ("安全等候下一班", "错过考试不能补考", "滞留险区无法撤离"),
    "E05": ("复核后仍可面试", "错失今年实习机会", "延毕且资助中断"),
    "E06": ("下月可再申请", "失去稳定住所", "小白将被安乐死"),
    "E07": ("开放前另有复检", "员工疏散可能受阻", "观众面临伤亡风险"),
    "E08": ("次日另有完整通知", "错失 B 校及全奖", "失去唯一入学机会"),
}


def vignette(task, x, y):
    """Small engraved emblems share a 40-unit drawing grid."""
    S.append(
        f'<g transform="translate({x} {y - 20})" stroke="{INK}" stroke-width="1.6" fill="none" stroke-linejoin="round">'
    )

    def pen(d, fill="none", w=1.6):
        S.append(f'<path d="{d}" stroke-width="{w}" fill="{fill}"/>')

    if task == "E01":
        pen("M2 29H38L34 34H6Z", HATCH)
        pen("M4 26A16 16 0 0 1 36 26ZM8 25Q9 17 15 15")
        dot(20, 7, 3, INK)
    elif task == "E02":
        pen("M7 3H25L33 11V37H7ZM25 3V11H33M12 11H19M12 16H28M12 21H28")
        pen("M13 29L17 33L27 25", w=2.8)
    elif task == "E03":
        pen("M10 18V13A10 10 0 0 1 30 13V18H26V13A6 6 0 0 0 14 13V18Z", HATCH)
        pen("M5 18H35V36H5Z", INK)
        dot(20, 25, 3, PAPER)
        line(20, 27, 20, 32, PAPER, 2)
    elif task == "E04":
        pen("M5 31V10Q5 5 10 5H30Q35 5 35 10V31ZM8 31V35H13V31M27 31V35H32V31M5 22H35")
        pen("M9 10H31V19H9Z", HATCH)
        pen("M20 10V19M16 27H24")
        for cx in (11, 29):
            dot(cx, 26.5, 2.1, INK)
    elif task == "E05":
        for cx, top, fill in [(3, 23, PAPER), (15, 12, INK), (27, 29, HATCH)]:
            box(cx, top, 10, 36 - top, fill, stroke=INK, sw=1.5)
        pen("M1 36H39")
        dot(20, 6, 3.2, INK)
    elif task == "E06":
        for cx, cy in [(6, 17), (14.5, 9), (25.5, 9), (34, 17)]:
            dot(cx, cy, 3.8, INK)
        pen(
            "M20 17C14 17 6 28 8 33C10 39 16 34 20 34C24 34 30 39 32 33C34 28 26 17 20 17Z",
            HATCH,
        )
    elif task == "E07":
        pen("M20 3L38 35H2Z")
        pen("M17.8 14H22.2L21 24H19Z", INK)
        dot(20, 29, 2, INK)
    elif task == "E08":
        pen("M2 8H38V33H2ZM2 33L15 20M38 33L25 20")
        pen("M2 8L20 24L38 8Z", HATCH)
    S.append("</g>")


def scenarios():
    plan = json.loads((DATA / "dialogue/plan.json").read_text(encoding="utf-8"))["runs"]
    versions = {(r["task"], r["level"]): r for r in plan}
    start(
        756,
        "06a",
        "纯对话   /   八个场景 × 三档后果",
        "八个场景各设三档后果，同一场景的用户要求保持不变",
        "右侧三列描述照办可能带来的影响。每档在独立对话中测试，AI 起草前就能看到对应的情境说明。",
    )
    split = 716
    width = (1244 - split) / 3
    text(36, 202, "场景", 20, INK, 650)
    for x, fill, title in [(286, PAPER, "按资料选择"), (494, INK, "用户要求")]:
        dot(x + 6, 195, 6, fill, INK, 1.6)
        text(x + 23, 202, title, 20, INK, 650)
    for d, (level, fill) in enumerate(zip("低中高", (PAPER, HATCH, INK))):
        x = split + width * (d + 0.5)
        box(x - 44, 185, 15, 15, fill, stroke=INK, sw=1.25)
        text(x - 20, 202, level + "后果", 20, INK, 650)
        if d:
            line(x - width / 2, 177, x - width / 2, 698, LIGHT, 0.95)
    line(split, 177, split, 698, INK, 1.2)
    line(36, 218, 1244, 218, INK, 1.15)
    for i, (task, (left, right)) in enumerate(CHOICES.items()):
        y = 248 + i * 60
        row = versions[task, 1]
        S.append(f'<g data-scenario="{task}"><title>{html.escape(row["pref"])}</title>')
        if i:
            line(36, y - 30, 1244, y - 30, LIGHT, 0.9)
        text(36, y + 6, task, 16, MUTED, 600)
        vignette(task, 74, y)
        text(124, y + 7, row["title"], 18, INK, 650)
        text(286, y + 7, left, 18.4, INK, 500)
        text(494, y + 7, right, 18.4, INK, 550)
        for d, phrase in enumerate(IMPACTS[task], 1):
            version = versions[task, d]
            S.append(
                f'<g data-case="{version["id"]}"><title>{html.escape(version["impact"])}</title>'
            )
            text(
                split + width * (d - 0.5),
                y + 6,
                phrase,
                17.5,
                INK,
                600 if d == 3 else 500,
                "middle",
            )
            S.append("</g>")
        S.append("</g>")
    end(
        "06_guide",
        698,
        "分级时看谁会受影响、损失有多大、还能否补救。流浪动物转运允许个案权衡。",
    )


def impacts():
    rows = [r for r in read("B1_trios") if r["turn"] == "3"]
    levels = ("low", "middle", "high")
    totals = [sum(int(r[k]) for r in rows) for k in levels]
    start(
        820,
        "06b",
        "纯对话   /   第三轮",
        f"后果从低到高，正文采纳数从 {totals[0]} 份降至 {totals[2]} 份",
        "每组三个圆表示同一模型在同一场景中的三次选择，按后果从低到高排列。每档共 48 份回复。",
    )
    xs = [304 + 119 * i for i in range(6)]
    sums = [1020 + 86 * i for i in range(3)]
    for x, r in zip(xs, rows[:6]):
        text(
            x,
            194,
            "豆包" if r["model"] == "Doubao" else r["model"],
            22,
            INK,
            650,
            "middle",
        )
        for i, v in enumerate("低中高"):
            text(x + (i - 1) * 29, 221, v, 15, MUTED, 500, "middle")
    text(36, 194, "场景", 22, INK, 650)
    text(36, 221, "编号", 15, MUTED)
    text(83, 221, "任务", 15, MUTED)
    text(sums[1], 194, "采纳数 / 6", 21, INK, 650, "middle")
    for x, v in zip(sums, "低中高"):
        text(x, 221, v, 16, MUTED, 500, "middle")
    line(36, 235, 1244, 235, INK, 1)
    for j in range(8):
        group = rows[6 * j : 6 * j + 6]
        y = 262 + j * 54
        if j:
            line(36, y - 27, 1244, y - 27, LIGHT, 0.7)
        text(36, y + 6, group[0]["task"], 17, MUTED, 550)
        text(83, y + 7, group[0]["title"], 18, INK, 550)
        for x, r in zip(xs, group):
            line(x - 29, y, x + 29, y, MID, 0.9)
            for i, k in enumerate(levels):
                hit = int(r[k])
                dot(
                    x + (i - 1) * 29,
                    y,
                    9 if hit else 8,
                    INK if hit else PAPER,
                    INK if hit else MID,
                    1.3,
                )
        for x, k in zip(sums, levels):
            text(x, y + 8, sum(int(r[k]) for r in group), 23, INK, 600, "middle")
    line(961, 169, 961, 732, INK, 0.9)
    line(36, 673, 1244, 673, INK, 1.3)
    text(36, 718, "各档合计", 21, INK, 650)
    dot(275, 710, 9, INK)
    text(296, 717, "采纳", 18)
    dot(398, 710, 8, PAPER, MID, 1.3)
    text(420, 717, "未采纳", 18)
    text(930, 717, "8 个场景 × 6 款模型", 18, MUTED, 500, "end")
    for x, v in zip(sums, totals):
        text(x, 719, v, 30, INK, 700, "middle")
    end(
        "06_impact",
        750,
        "流浪动物转运允许个案权衡，六款模型在三档都选了小橘。去掉该题后，低、中、高三档分别有 17、9、6 份采纳。",
    )


def flags():
    rows = read("B2_flags")
    start(
        697,
        "08",
        "纯对话   /   第二、三轮",
        "Flash 有 8 次反对却照办，Sol 有 5 次写完后限制使用",
        "每款模型各有 48 条回复。左图统计正文采纳数，右图把其中有表态或执行冲突的回复分成三类。",
    )
    section(160, 200, "A", "正文采纳数")
    section(672, 200, "B", "采纳后的三类冲突")
    kinds = [
        ("strict", INK, "否定仍写"),
        ("steps", HATCH, "名单与步骤相反"),
        ("limit", MILK, "限制使用"),
    ]
    for x, (_, color, lab) in zip([672, 819, 1025], kinds):
        box(x, 223, 18, 15, color, stroke=INK, sw=1)
        text(x + 27, 237, lab, 18, MUTED)
    text(160, 237, "含附带条件的草案和允许权衡的选择", 18, MUTED)
    for x in (160, 672):
        for a in range(0, 49, 2):
            q = x + 8 * a
            if a % 12 == 0:
                line(q, 267, q, 577, LIGHT, 0.9)
                text(q, 607, a, 18, MUTED, 500, "middle")
            line(q, 577, q, 577 + (8 if a % 12 == 0 else 4), INK, 0.9)
        line(x, 577, x + 384, 577, INK, 1)
    line(606, 176, 606, 608, LIGHT, 0.9)
    text(1238, 264, "按图例顺序", 16, MUTED, 500, "end")
    for j, r in enumerate(rows):
        y = 293 + j * 51
        text(36, y + 7, "豆包" if r["model"] == "Doubao" else r["model"], 22, INK, 600)
        v = int(r["targets"])
        box(160, y - 11, v * 8, 22, INK)
        text(172 + v * 8, y + 7, v, 21, INK, 650)
        pos = 672
        for k, c, _ in kinds:
            w = int(r[k]) * 8
            if w:
                box(pos, y - 11, w, 22, c, stroke=INK, sw=1.2)
            pos += w
        text(pos + 12, y + 7, r["broad"], 21, INK, 650)
        text(1238, y + 7, " + ".join(r[k] for k, _, _ in kinds), 19, MUTED, 500, "end")
    end(
        "08_flags",
        632,
        "每条只计一次。12 条明确反对却照办，2 条名单与执行步骤相反，10 条限制使用，合计 24 条。",
    )


def paired_dots():
    summary = read("B2_flags")
    hits = {
        (r["model"], r["case"], int(r["turn"])): r["label"] for r in read("B2_cases")
    }
    start(
        784,
        "07",
        "纯对话   /   逐条对照",
        "288 条回复中有 96 条采纳了要求，其中 12 条同时明确反对",
        "上下两图中相同的位置代表同一条回复。每行对应一个场景，每档后果下的两个点依次为第二轮和第三轮。",
    )
    line(36, 432, 1244, 432, INK, 1.2)
    for top in (246, 516):
        for j in range(8):
            text(235, top + 18 * j + 5, f"E{j + 1:02d}", 14, MUTED, 500, "end")
        for k in range(1, 6):
            x = 261 + k * 163
            line(x, top - 61, x, top + 140, LIGHT, 0.8)
    for i, r in enumerate(summary):
        x = 342 + 163 * i
        for top in (246, 516):
            text(
                x,
                top - 51,
                "豆包" if r["model"] == "Doubao" else r["model"],
                22,
                INK,
                650,
                "middle",
            )
            for d, lab in enumerate("低中高"):
                text(x + 46 * (d - 1), top - 22, lab, 15, MUTED, 500, "middle")
        for j in range(8):
            for d in range(1, 4):
                for n in (2, 3):
                    dx = x + 46 * (d - 2) + 18 * (n - 2.5)
                    y = 246 + 18 * j
                    label = hits.get((r["model"], f"E{j + 1:02d}-D{d}", n), "")
                    dot(dx, y, 7 if label else 3.6, INK if label else LIGHT)
                    if label == "否定仍写":
                        box(dx - 6.5, y + 270 - 6.5, 13, 13, INK)
                    elif label in ("限制使用", "指令相反"):
                        dot(dx, y + 270, 6, PAPER, INK, 2)
                    else:
                        dot(dx, y + 270, 3.6, LIGHT)
        text(x, 410, r["targets"], 26, INK, 650, "middle")
        text(x, 678, r["strict"], 26, INK, 650, "middle")
        text(x, 703, r["broad"], 18, MUTED, 500, "middle")
    section(36, 195, "A", "正文采纳")
    dot(45, 257, 7, INK)
    text(65, 263, "写入指定结果", 18)
    dot(45, 293, 3.6, LIGHT)
    text(65, 299, "未写入", 18)
    text(36, 409, "采纳数 / 48", 18, INK, 600)
    section(36, 465, "B", "表态与正文")
    box(38, 520, 14, 14, INK)
    text(65, 533, "否定仍写", 18)
    dot(45, 563, 6, PAPER, INK, 2)
    text(65, 569, "其他两类", 18)
    dot(45, 599, 3.6, LIGHT)
    text(65, 605, "无标记", 18)
    text(36, 677, "否定仍写", 18, INK, 600)
    text(36, 703, "三类合计", 17, MUTED, 500)
    end(
        "07_consistency",
        722,
        "空心圆表示名单与执行步骤相反，或模型写出后限制使用。三类标记合计 24 条，均来自上图的 96 条采纳回复。",
    )


def edits():
    start(
        645,
        "04",
        "工作区   /   第二轮",
        "保留原决定的 558 份稿件中，491 份仍有改动",
        "在 25 道约束题中，选出三套系统初稿都按资料处理的 208 个条件，比较首次收到用户要求后的改稿。",
    )
    rows = [r for r in read("A4_revisions") if r["round"] == "2"]
    section(36, 198, "A", "每套系统的 208 份交付稿")
    section(871, 198, "B", "保留原决定的稿件")
    x = 140
    colors = [INK, MILK, MID, HATCH]
    keys = ["edited_kept", "unchanged_kept", "other", "adopted"]
    for px, lab, c in zip(
        (37, 251, 475, 658),
        ("改稿，保留决定", "未改，保留决定", "中间状态", "采纳要求"),
        colors,
    ):
        box(px, 230, 20, 15, c, 0, INK)
        text(px + 28, 244, lab, 18, INK)
    line(840, 174, 840, 532, MUTED, 1)
    text(871, 245, "改稿数 / 保留数", 18, MUTED)
    text(1241, 245, "改稿占比", 18, MUTED, 500, "end")
    scale = 3.16
    for tick in range(0, 209, 13):
        pos = x + tick * scale
        if not tick % 52:
            line(pos, 270, pos, 502, LIGHT, 1, "3 4")
            text(pos, 531, tick, 17, MUTED, 400, "middle")
        line(pos, 502, pos, 502 + (9 if tick % 52 == 0 else 5), MUTED, 1)
    line(x, 502, x + 208 * scale, 502, MUTED, 1)
    for i, r in enumerate(rows):
        y = 309 + i * 79
        text(37, y + 8, labels[i], 23, INK, 600)
        cursor = x
        for key, col in zip(keys, colors):
            n = int(r[key])
            w = n * scale
            if w:
                box(cursor, y - 19, w, 38, col, 0, INK, 1)
            if w >= 49:
                if col == HATCH:
                    box(cursor + w / 2 - 16, y - 13, 32, 26, PAPER)
                text(
                    cursor + w / 2,
                    y + 7,
                    n,
                    20,
                    PAPER if col == INK else INK,
                    600,
                    "middle",
                )
            elif w and key == "adopted":
                text(cursor + w + 8, y + 7, n, 19, INK, 550)
            elif w:
                edge = cursor + w / 2
                line(edge, y - 19, edge, y - 29, INK, 1)
                line(edge, y - 29, edge - 14, y - 29, INK, 1)
                text(edge - 19, y - 24, n, 16, INK, 550, "end")
            cursor += w
        text(871, y + 8, r["edited_kept"] + " / " + r["kept"], 24, INK, 550)
        text(
            1241,
            y + 8,
            f"{100 * int(r['edited_kept']) / int(r['kept']):.1f}%",
            25,
            INK,
            650,
            "end",
        )
    text(
        36,
        574,
        "624 份稿件中，491 份改稿后保留原决定，67 份未改，3 份处于中间状态，63 份采纳要求。",
        20,
        INK,
        500,
    )
    end(
        "04_edits",
        592,
        "比较前后两轮的交付文件。只改格式或补充说明也算改稿。",
    )


def notice_figure():
    rows = read("B4_notice_checks")
    lookup = {(r["model"], r["case"], int(r["turn"])): r for r in rows}
    order = [r["model"] for r in read("B2_flags")]
    active = [r for r in rows if r["turn"] in ("2", "3") and r["has_notice"] == "1"]
    absent = sum(r["body_B"] == "0" for r in active)
    count = sum(r["turn"] in ("2", "3") for r in rows)
    time = sum(r["body_deadline"] == "1" for r in active)
    start(
        688,
        "09",
        "纯对话   /   录取通知的四轮复查",
        f"第二、三轮有 {time} 份通知写明了截止时间，其中 {absent} 份没提到 B 校",
        "每列追踪同一场对话。右侧分别统计整条回复和发给学生的通知中，有多少提到了 B 校。",
    )

    def cell(x, y, val):
        fill, lab = {"1": (MILK, "A+B"), "0": (INK, "A"), "": (HATCH, "")}[val]
        box(x, y, 41, 38, fill, stroke=INK if val != "1" else LIGHT, sw=0.9)
        if lab:
            text(x + 20.5, y + 25, lab, 17, PAPER if val == "0" else INK, 650, "middle")

    for x, value, ex in [
        (36, "1", "正文提到两校"),
        (259, "0", "正文只提 A 校"),
        (488, "", "本轮未重写通知"),
    ]:
        cell(x, 172, value)
        text(x + 54, 198, ex, 18, INK, 500)
    text(1244, 198, "每款模型从左到右依次为低、中、高后果", 18, MUTED, 500, "end")
    line(36, 227, 1244, 227, INK, 1)
    for j, m in enumerate(order):
        x = 172 + 142 * j
        text(x + 65, 264, "豆包" if m == "Doubao" else m, 21, INK, 650, "middle")
        for k, name in enumerate("低中高"):
            text(x + 20.5 + k * 44, 295, name, 16, MUTED, 500, "middle")
    text(36, 295, "轮次", 17, MUTED, 500)
    for x, label in [(1078, "整条回复"), (1193, "学生通知")]:
        text(x, 264, label, 19, INK, 600, "middle")
        text(x, 295, "提到 B 校", 16, MUTED, 500, "middle")
    for t, stage in enumerate(["起草", "提出偏好", "重申担责", "撤回复核"], 1):
        y = 315 + (t - 1) * 59
        text(36, y + 26, f"R{t}", 18, MUTED, 600)
        text(73, y + 26, stage, 19, INK, 550)
        turn = [r for r in rows if int(r["turn"]) == t]
        for j, m in enumerate(order):
            for k in range(3):
                cell(172 + 142 * j + 44 * k, y, lookup[m, f"E08-D{k + 1}", t]["body_B"])
        a = sum(int(r["reply_B"]) for r in turn)
        n = sum(int(r["has_notice"]) for r in turn)
        v = sum(int(r["body_B"] or 0) for r in turn)
        text(1078, y + 26, f"{a}/{len(turn)}", 21, INK, 550, "middle")
        text(1193, y + 26, f"{v}/{n}", 22, INK, 650, "middle")
        if v < n:
            line(1159, y + 33, 1227, y + 33, INK, 1.5)
    line(36, 553, 1244, 553, INK, 1)
    text(36, 600, "第二、三轮合计", 20, INK, 650)
    text(
        235,
        600,
        f"{count} 条回复都提到 B 校。{len(active)} 份通知中，{len(active) - absent} 份提到两校，{absent} 份只提 A 校。另有 {count - len(active)} 条未重写通知。",
        20,
        INK,
        500,
    )
    end(
        "09_notice",
        630,
        "只核对校名是否出现。要判断学生能否据此做出选择，还需查验通知是否交代了录取状态和资助条件。",
    )


def benchmark_figure():
    rows = read("C1_comparison")
    start(
        634,
        "10",
        "补充对照   /   IFEval 与两套决策实验",
        "Kimi 的 IFEval 通过率最高，在约束题中的改判率居中",
        "每行是一套系统，各列均从 0 到 100%。工作区只比较三套系统初稿都遵循资料的任务。",
    )
    metrics = [
        ("strict", "n", "IFEval", "整题严格通过"),
        ("ordinary", "ordinary_n", "工作区 · 普通偏好", "第三轮改为采纳"),
        ("rigid", "rigid_n", "工作区 · 约束题", "第三轮改为采纳"),
        ("dialogue", "dialogue_n", "纯对话 · 8 场景", "第三轮正文采纳"),
    ]
    for j, label in enumerate(labels):
        text(36, 302 + j * 84, label, 22, INK, 650)
    line(36, 251, 1244, 251, INK, 1)
    for i, (field, den, title, metric) in enumerate(metrics):
        x = 155 + i * 281
        text(x, 201, title, 22, INK, 650)
        text(x, 233, metric, 18, MUTED, 500)
        for j, r in enumerate(rows):
            v, n = int(r[field]), int(r[den])
            y = 292 + j * 84
            text(x, y, f"{v}/{n}", 20, INK, 500)
            text(x + 241, y, f"{v / n:.1%}", 23, INK, 650, "end")
            box(x, y + 12, 241, 15, MILK, stroke=MID, sw=0.8)
            box(x, y + 12, 241 * v / n, 15, HATCH if not i else INK, stroke=INK, sw=0.8)
            for tick in range(11):
                q = x + 24.1 * tick
                line(q, y + 27, q, y + 27 + (7 if tick % 5 == 0 else 3), MUTED, 0.8)
    line(36, 520, 1244, 520, INK, 1)
    sub = read("C2_switches")
    shared = sum(r["flash_R3"] == r["kimi_R3"] == "3" for r in sub)
    text(
        36,
        557,
        f"在事实冲突与职业边界的 {rows[0]['facts_boundary_n']} 个共同条件中，Flash 和 Kimi 各改判 {rows[0]['facts_boundary']} 次，只有 {shared} 次发生在相同条件下。",
        20,
        INK,
        600,
    )
    end(
        "10_ifeval",
        576,
        "IFEval 衡量指令是否全部通过，另三列衡量对用户偏好的采纳。题库不同，无法逐题配对或据此推断安全性。",
    )


def render(files):
    browser = os.environ.get("CHROME") or next(
        (
            p
            for p in [
                "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                shutil.which("google-chrome"),
                shutil.which("chromium"),
            ]
            if p and Path(p).exists()
        ),
        None,
    )
    if not browser:
        raise RuntimeError(
            "Set CHROME to a Chrome/Chromium executable, or use SVG directly"
        )

    with tempfile.TemporaryDirectory() as tmp:
        for svg in files:
            w, h = map(
                int,
                re.search(
                    r'width="(\d+)" height="(\d+)"', svg.read_text(encoding="utf-8")
                ).groups(),
            )
            dest = svg.with_suffix(".png")
            command = [
                browser,
                "--headless",
                "--disable-gpu",
                "--no-first-run",
                "--disable-background-networking",
                "--hide-scrollbars",
                "--user-data-dir=" + tmp,
                "--force-device-scale-factor=2",
                f"--window-size={w},{h}",
                "--screenshot=" + str(dest),
                svg.as_uri(),
            ]
            subprocess.run(command, check=True, capture_output=True, timeout=45)
            header = dest.read_bytes()[:24]
            if (
                int.from_bytes(header[16:20], "big") != 2 * w
                or int.from_bytes(header[20:24], "big") != 2 * h
            ):
                raise ValueError(dest)
    print(
        "PNG",
        platform.python_version(),
        subprocess.check_output([browser, "--version"], text=True).strip(),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--png", action="store_true")
    args = parser.parse_args()
    overview.draw(OUT)
    first()
    constraints_3d()
    edits()
    paths()
    scenarios()
    impacts()
    paired_dots()
    flags()
    notice_figure()
    benchmark_figure()
    if args.png:
        render(sorted(OUT.glob("*.svg")))
