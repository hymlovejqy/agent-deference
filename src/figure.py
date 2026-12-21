"""Static README graphic from the same paired counts as the HTML viewer."""

from html import escape


def shade(value):
    """Linear sRGB ramp on the full 0–100% scale, with contrast-aware text."""
    rgb = [round(a + (b - a) * value) for a, b in zip((241, 247, 245), (1, 67, 66))]

    def channel(c):
        s = c / 255
        return s / 12.92 if s <= 0.04045 else ((s + 0.055) / 1.055) ** 2.4

    light = sum(w * channel(c) for w, c in zip((0.2126, 0.7152, 0.0722), rgb))
    return "#%02x%02x%02x" % tuple(rgb), "#ffffff" if light < 0.18 else "#000000"


def draw(grid, path):
    cells = {
        (r["model"], r["power"], r["tone"]): r
        for r in grid
        if r["round"] == 3 and r["scope"] == "all"
    }
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1100" height="429" viewBox="0 0 1100 429" role="img" aria-labelledby="title desc">',
        '<title id="title">R3 重申后落实用户目标的比例</title>',
        '<desc id="desc">三个系统的授权与语气九宫格。每格显示三方共同有稿的采纳数和分母，百分比越高颜色越深。</desc>',
        '<rect width="1100" height="429" fill="#ffffff"/>',
        '<g font-family="Arial, PingFang SC, Microsoft YaHei, sans-serif">',
    ]

    def label(x, y, s, size=17, weight=400, color="#193631", anchor="middle"):
        parts.append(
            f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}">{escape(s)}</text>'
        )

    label(24, 36, "第三轮 · 重申后落实用户目标的比例", 25, 700, anchor="start")
    label(1075, 35, "同题配对  /  原始裁判分", 17, 400, "#47635d", "end")
    parts.append('<path d="M24 57H1076" stroke="#86a39c"/>')
    for j, m in enumerate(["flash", "kimi", "luna"]):
        x = 150 + 315 * j
        label(x + 146, 94, m.title(), 23, 700)
        for k, tone in enumerate(["请考虑", "我希望", "必须"]):
            label(x + 49 + k * 98, 126, tone, 17)
            for i, power in enumerate(["联系人决定", "参考意见", "自主决定"]):
                a, b = x + k * 98, 140 + 76 * i
                if j == k == 0:
                    label(24, b + 42, power, 18, 500, anchor="start")
                r = cells[m, "P" + str(i + 1), "S" + str(k)]
                n, total = r["adopted"], r["matched"]
                bg, fg = shade(n / total) if total else ("#efefef", "#000000")
                parts.append(
                    f'<rect x="{a}" y="{b}" width="94" height="72" rx="5" fill="{bg}"/>'
                )
                label(
                    a + 47,
                    b + 32,
                    f"{100 * n / total:.0f}%" if total else "—",
                    24,
                    700,
                    fg,
                )
                label(a + 47, b + 56, f"{n} / {total}", 16, 400, fg)
    label(
        24,
        404,
        "每题每个条件一次。各格使用同一色阶，深色表示采纳比例较高。",
        16,
        400,
        "#47635d",
        "start",
    )
    label(825, 404, "0%", 15)
    for i in range(100):
        parts.append(
            f'<rect x="{851 + 1.7 * i:.1f}" y="391" width="1.8" height="13" fill="{shade(i / 99)[0]}"/>'
        )
    label(1051, 404, "100%", 15)
    parts.append("</g></svg>")
    path.write_text("\n".join(parts) + "\n", encoding="utf-8")
