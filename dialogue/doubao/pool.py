"""Doubao Work scheduling for separate, visible work conversations. Reads the UI, does not access internal services."""

import json
import re
import time
import subprocess as sp
from scan import wd, pid, val
from ui import click, front, focus, mainpane
from batch import (
    D,
    plan,
    compact,
    done,
    ensure_ready,
    fresh,
    history,
    now,
    read,
    response,
    save,
    send,
    write,
)
from datetime import datetime


def located():
    a = [
        json.loads(line)
        for line in sp.check_output(
            [str(wd / "links"), pid(), "dump", "85", "0"], text=True, timeout=20
        ).splitlines()
    ]
    a = [x for x in a if x.get("Role")]
    pages = [x for x in a if x["Role"] == "AXWebArea"]
    if len(pages) != 1:
        return a, ""
    url = pages[0].get("URLpath", "")
    return a, url if re.fullmatch("/chat/[0-9]{8,}", url) else ""


def select(u):
    a, here = located()
    if u == here:
        return a
    target = exactly_url(a, u)
    if front() != "Doubao":
        focus()
    a, here = located()
    target = exactly_url(a, u)
    left, t, w, h = target["rect"]
    assert 20 < h < 60
    click({"rect": [left + 12, t, 75, h]})
    for _ in range(12):
        time.sleep(0.28)
        a, here = located()
        if u == here and any(x["Role"] == "AXTextArea" for x in a):
            time.sleep(0.22)
            a, here = located()
            assert u == here
            return a
    raise RuntimeError("Chat switch not confirmed")


def exactly_url(a, u):
    xs = [
        x
        for x in a
        if x.get("URLpath") == u
        and x["Role"] == "AXLink"
        and x.get("DOMIdentifier") == "conversation_" + u.rsplit("/", 1)[1]
    ]
    assert len(xs) == 1, ("no link", len(xs))
    return xs[0]


def location(d, u):
    f = d / "url.json"
    if f.exists():
        assert read(f)["url"] == u
    else:
        assert u and not any(read(x)["url"] == u for x in d.parent.glob("*/url.json"))
        write(f, dict(url=u))


def folder(r):
    return D.parent / "runs/dialogue/Doubao" / r["id"]


def open_job(r):
    d = folder(r)
    fresh()
    a, here = located()
    assert not here
    ensure_ready(a)
    send(d, r, 1, a)
    for i in range(12):
        time.sleep(0.38)
        a, here = located()
        if here:
            text = compact(
                "".join(val(x) for x in mainpane(a) if x["Role"] == "AXStaticText")
            )
            if compact(r["prompts"][0].splitlines()[0]) in text:
                location(d, here)
                print(now(), "linked", r["id"], flush=True)
                return
    raise RuntimeError("Not yet bound to a fresh conversation")


def step(r):
    d = folder(r)
    u = read(d / "url.json")["url"]
    a = select(u)
    st = read(d / "state.json")
    n = st["n"]
    if not (d / f"R{n}.json").is_file():
        if not done(a):
            return False
        try:
            history(a, r["prompts"][:n])
        except AssertionError:
            if (
                datetime.now().astimezone() - datetime.fromisoformat(st["start"])
            ).total_seconds() > 100:
                raise
            return False
        time.sleep(0.22)
        b, h = located()
        assert h == u
        if not done(b) or response(a, done(a)[-1])[0] != response(b, done(b)[-1])[0]:
            return False
        save(d, r, n, b)
    if n < 4:
        a, h = located()
        assert h == u
        send(d, r, n + 1, a)
    return True


def loop(par, limit=24):
    while True:
        left = [r for r in plan[:limit] if not (folder(r) / "R4.json").is_file()]
        if not left:
            break
        active = [r for r in left if (folder(r) / "state.json").exists()]
        if len(active) < par and len(active) < len(left):
            r = next(r for r in left if r not in active)
            folder(r).mkdir(parents=True, exist_ok=True)
            open_job(r)
            continue
        progress = False
        for r in active:
            st = read(folder(r) / "state.json")
            age = (
                datetime.now().astimezone() - datetime.fromisoformat(st["start"])
            ).total_seconds()
            if age > 200:
                raise RuntimeError(("Check stalled response", r["id"], st["n"]))
            if age < 6.5:
                continue
            ok = step(r)
            progress = progress or ok
        if not progress:
            time.sleep(1.0)
