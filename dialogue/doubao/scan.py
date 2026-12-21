import subprocess as sp
import json
from pathlib import Path

wd = Path(__file__).resolve().parent


def pid(name="Doubao"):
    import os

    ids = sp.check_output(["pgrep", "-x", name], text=True).splitlines()
    if "DOUBAO_PID" in os.environ:
        if os.environ["DOUBAO_PID"] not in ids:
            raise RuntimeError("Wrong Doubao PID")
        return os.environ["DOUBAO_PID"]
    if len(ids) != 1:
        raise RuntimeError("Choose active Doubao window with DOUBAO_PID")
    return ids[0]


def ax(*args, proc=None):
    return sp.check_output(
        [str(wd / "ax"), proc or pid(), *map(str, args)], text=True, timeout=25
    )


def scan(path="0", depth=88, proc=None):
    return [
        v
        for line in ax("dump", depth, path, proc=proc).splitlines()
        if (v := json.loads(line)).get("Role")
    ]


def val(x):
    return next(
        (
            x.get(k)
            for k in ["Title", "Description", "Value", "PlaceholderValue", "Help"]
            if x.get(k)
        ),
        "",
    )
