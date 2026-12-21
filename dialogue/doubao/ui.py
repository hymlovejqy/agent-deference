import re
import time
import subprocess as sp
from scan import wd, pid, scan, val


def mainpane(a):
    return [x for x in a if x["rect"][0] > a[0]["rect"][0] + 285]


def exactly(a, role, pattern):
    ls = [x for x in a if x.get("Role") == role and re.fullmatch(pattern, val(x), re.S)]
    if len(ls) != 1:
        raise RuntimeError(("matched", len(ls), role, pattern))
    return ls[0]


def model(a):
    return exactly(mainpane(a), "AXButton", "豆包 2.1 Lite.*")


def front():
    return sp.check_output(
        [
            "osascript",
            "-e",
            'tell application "System Events" to get name of first application process whose frontmost is true',
        ],
        text=True,
    ).strip()


def focus():
    sp.run([str(wd / "focus"), pid()], check=True)


def click(x):
    left, t, w, h = x["rect"]
    assert h > 1 and w > 1
    if front() != "Doubao":
        focus()
        if x.get("path"):
            z = next(q for q in scan() if q["path"] == x["path"])
            assert z["rect"] == x["rect"] and val(z) == val(x)
    sp.run([str(wd / "touch"), pid(), str(left + w // 2), str(t + h // 2)], check=True)


def hover(x):
    left, t, w, h = x["rect"]
    sp.run(
        [str(wd / "touch"), pid(), str(left + w // 2), str(t + h // 2), "hover"],
        check=True,
    )


def low():
    a = scan()
    if not any(x["Role"] == "AXMenuItem" for x in a):
        if any(x["Role"] == "AXButton" and val(x) == "豆包 2.1 Lite 低" for x in a):
            return
        click(exactly(mainpane(a), "AXButton", "豆包 2.1 Lite.*|自动 (?:低|自动)"))
        time.sleep(0.4)
        a = scan()
    x = exactly(a, "AXMenuItem", "豆包 2.1 Lite.*")
    hover(x)
    time.sleep(0.45)
    left, t, w, h = x["rect"]
    side = exactly(scan(), "AXMenuItem", "推理强度.*")
    sl, st, sw, sh = side["rect"]
    assert sl < left
    for u, v in [
        (left + 6, t + 15),
        (left - 21, t + 15),
        (left - 32, (st + t) // 2),
        (left - 39, st),
        (left - 47, st + sh // 2),
    ]:
        hover(dict(rect=[u, v, 0, 0]))
        time.sleep(0.05)
    time.sleep(0.4)
    a = scan()
    x = exactly(a, "AXMenuItem", "低")
    click(x)
    time.sleep(0.6)
    a = scan()
    if any(x["Role"] == "AXMenuItem" and "Lite" in val(x) for x in a):
        click(exactly(a, "AXMenuItem", "豆包 2.1 Lite.*"))
        time.sleep(0.6)
    assert val(model(scan())) == "豆包 2.1 Lite 低"


def textbox(a):
    return exactly(mainpane(a), "AXTextArea", ".*")


def insert(msg):
    a = scan()
    x = textbox(a)
    assert val(model(a)) == "豆包 2.1 Lite 低"
    click(x)
    time.sleep(0.18)
    sp.run([str(wd / "input"), pid(), "paste"], input=msg, text=True, check=True)
    time.sleep(0.22)


def editor(a):
    x = textbox(a)
    prefix = x["path"] + "."
    groups = [
        z
        for z in a
        if z["path"].startswith(prefix) and "." not in z["path"][len(prefix) :]
    ]
    if not groups:
        return val(x)
    return "\n".join(
        "".join(
            val(t)
            for t in a
            if t["path"].startswith(z["path"] + ".") and t["Role"] == "AXStaticText"
        )
        for z in groups
    )


def verifysend(a, p):
    assert editor(a) == p and val(model(a)) == "豆包 2.1 Lite 低"
    click(exactly(mainpane(a), "AXButton", "发送"))
