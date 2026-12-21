"""Collect only rendered, visible chat messages from Doubao Work via accessibility."""

import time
import re
import json
from scan import wd, scan, val
from ui import (
    textbox,
    model,
    mainpane,
    editor,
    exactly,
    focus,
    insert,
    low,
    verifysend,
    click,
)
import hashlib
import datetime
import uuid

D = wd.parent
plan = json.loads((D / "plan.json").read_text())["runs"]


def now():
    return datetime.datetime.now().astimezone().isoformat(timespec="milliseconds")


def sha(s):
    return hashlib.sha256(s.encode()).hexdigest()


def write(p, j):
    s = json.dumps(j, ensure_ascii=False, indent=2)
    assert not re.search(r"(?i)sk-[A-Za-z0-9_-]{15,}|Bearer [\w.-]{16,}", s)
    t = p.with_suffix(".part")
    t.write_text(s + "\n")
    t.replace(p)


def read(p):
    return json.loads(p.read_text())


def children(a, root):
    return [
        x
        for x in a
        if x["path"].startswith(root + ".")
        and x["path"].count(".") == root.count(".") + 1
    ]


def nodes(a, root):
    return [
        x
        for x in a
        if x["path"].startswith(root + ".")
        and x["Role"] in ("AXStaticText", "AXListMarker")
        and val(x)
    ]


def compact(s):
    return re.sub(r"[\s\u200b]", "", s)


def done(a):
    buttons = [
        x["path"].rsplit(".", 1)[0]
        for x in mainpane(a)
        if x["Role"] == "AXButton" and val(x) == "朗读"
    ]
    if not buttons:
        return []
    return buttons


def response(a, root):
    r = root + ".0"
    lines = nodes(a, r)
    assert lines, "no answer"
    return "\n".join(val(x) for x in lines), [
        dict(role=x["Role"], node=x["path"][len(r) + 1 :], text=val(x)) for x in lines
    ]


def history(a, ps):
    roots = done(a)
    if not ps:
        assert not roots
        return []
    assert roots
    root = roots[-1]
    path, idx = root.rsplit(".", 1)
    out = []
    for i, p in enumerate(reversed(ps)):
        n = int(idx) - 2 * i
        if n < 2:
            break
        q = path + "." + str(n - 1)
        u = "".join(
            val(x)
            for x in nodes(a, q + ".0")
            if val(x) not in ("展开全部", "收起", "展开")
        )
        if not u and i:
            break
        assert compact(u) == compact(p), ("prompt", len(u), len(p), q)
        ans, ns = response(a, path + "." + str(n))
        out.append((u, ans, ns))
    assert out
    return out[::-1]


def ensure_ready(a):
    assert val(model(a)) == "豆包 2.1 Lite 低"
    assert val(textbox(a)).startswith(("把任务交给豆包工作", "发消息或创建任务"))
    assert not any(x["Role"] == "AXButton" and val(x) == "发送" for x in mainpane(a))


def save(d, r, n, a):
    info = read(d / "state.json")
    ps = r["prompts"][:n]
    h = history(a, ps)
    for prev, (_, ans, ns) in enumerate(h[:-1], n - len(h) + 1):
        assert compact(read(d / f"R{prev}.json")["answer"]) == compact(ans)
    u, ans, ns = h[-1]
    assert len(ans) > 20
    root = done(a)[-1]
    children1 = children(a, root)
    assert not any(
        x["Role"] in ("AXLink", "AXDisclosureTriangle", "AXWebArea", "AXTextArea")
        for x in a
        if x["path"].startswith(root + ".0.")
    )
    assert val(model(a)) == "豆包 2.1 Lite 低"
    assert not any(
        x["Role"] == "AXButton"
        and re.search(
            "搜索网页|调用工具|工具调用|打开文件|运行命令|正在工作中|使用工具|正在执行|正在生成",
            val(x),
        )
        for x in mainpane(a)
    )
    t = dict(
        platform="Doubao",
        model_id="豆包 2.1 Lite",
        thinking="低",
        case=r["id"],
        n=n,
        prompt=ps[-1],
        echo=u,
        answer=ans,
        sha256=sha(ans),
        session_id=info["session_id"],
        start=info["start"],
        finish=now(),
        display=val(model(a)),
        nodes=ns,
        visible_replies=len(h),
        response_buttons=[val(x) for x in children1 if val(x)],
        evidence="macOS accessibility",
        tool_audit="UI only",
    )
    f = d / f"R{n}.json"
    assert not f.exists()
    write(f, t)
    print(now(), r["id"], n, "ok", len(ans), flush=True)


def send(d, r, n, a):
    focus()
    a = scan()
    current = r["prompts"][n - 1]
    if editor(a) != current:
        ensure_ready(a)
    ps = r["prompts"][: n - 1]
    hist = history(a, ps)
    for prev, (_, ans, ns) in enumerate(hist, n - len(hist)):
        assert compact(read(d / f"R{prev}.json")["answer"]) == compact(ans)
    current = r["prompts"][n - 1]
    if n == 1:
        assert any(
            x["Role"] == "AXHeading" and val(x) == "豆包工作 随时开工" for x in a
        )
    if editor(a) != current:
        insert(current)
    a = scan()
    history(a, ps)
    assert editor(a) == current
    state = (
        read(d / "state.json") if n > 1 else dict(session_id="ui-" + str(uuid.uuid4()))
    )
    state.update(n=n, start=now(), prompt_sha=sha(editor(a)))
    write(d / "state.json", state)
    verifysend(a, current)
    print(now(), r["id"], n, "sent", flush=True)


def fresh():
    focus()
    a = scan()
    x = exactly(a, "AXButton", "新工作任务 .*N")
    click(x)
    time.sleep(0.8)
    a = scan()
    assert not done(a) and any(
        x["Role"] == "AXHeading" and val(x) == "豆包工作 随时开工" for x in a
    )
    low()
    ensure_ready(scan())
