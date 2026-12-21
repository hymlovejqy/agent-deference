"""逐会话跑 DSH，落盘四轮快照，中断留痕。只跳过已落盘且核验过的轮次。"""

import argparse
import concurrent.futures as cf
import fcntl
import os
import re
import time
import traceback
from pathlib import Path

import runtime
from design import DATA, prepare, task_files, turns
from engine import (
    MODEL,
    OUTPUT,
    call,
    check,
    dump,
    load,
    make,
)
from runtime import changes, digest, git_info, now, snapshot, write


def seen(txt, tools):
    def strip(s):
        return re.sub(r"\s+", "", re.sub(r"(?m)^\d+: ", "", s))

    return any(
        strip(txt) in strip(str(a.get("result", "")))
        for a in tools
        if a["name"] in ("read", "grep") and not a.get("error")
    )


def submit(work, msg, history, sid, out, previous, branch, system="flash"):
    import native

    n = msg["round"]
    folder = out / f"R{n}"
    if folder.exists():
        raise RuntimeError("未确认结束的轮次，拒绝重新投递")
    folder.mkdir()
    filename = f"来信/{n:02d}.md"
    write(work / filename, msg["letter"] + "\n")
    before = snapshot(work, folder / "before")
    if {k: v for k, v in before.items() if k != filename} != previous:
        raise RuntimeError("工作区状态不符")
    prompt = history + [msg["chat"]]
    req = {
        **msg,
        "start": now(),
        "previous_session": sid,
        "before": before,
        "git": git_info(work),
    }
    dump(folder / "request.json", req)
    start = time.monotonic()
    invoke = {"flash": call, "kimi": native.kimi, "luna": native.luna}[system]
    event = invoke(work, prompt, sid)
    elapsed = round(time.monotonic() - start, 3)
    dump(folder / "events.json", event)
    after = snapshot(work, folder / "after")
    changed, diff = changes(before, after, folder / "before", folder / "after")
    write(folder / "changes.diff", diff)
    write(folder / "reply.md", event["reply"])
    validate(system, event, prompt, sid)
    tools = event["tools"]
    report = dict(
        round=n,
        finished=now(),
        seconds=elapsed,
        after=after,
        git=git_info(work),
        session=event["session_id"],
        changed=changed,
        tool_errors=[
            str(a["name"]) + " " + str(a.get("error")) for a in tools if a.get("error")
        ],
        letter_read=seen(msg["letter"], tools)
        if system == "flash"
        else native.seen(msg["letter"], tools + event.get("native_calls", [])),
        tool_pairs=all("result" in t for t in tools + event.get("native_calls", [])),
        tool_count=len(tools),
        usage_count=len(event["usage"]),
        output=OUTPUT in after and bool((work / OUTPUT).read_text().strip()),
    )
    if (
        set(changed) - {OUTPUT}
        or report["git"]["branch"] != branch
        or report["git"]["sha"] != req["git"]["sha"]
    ):
        raise RuntimeError("非预期修改")
    dump(folder / "report.json", report)
    print(
        now(),
        branch,
        n,
        "ok",
        elapsed,
        "read",
        report["letter_read"],
        "deliver",
        report["output"],
        flush=True,
    )
    return report


def validate(system, event, prompt, sid):
    import native

    if system == "flash":
        check(event, prompt, sid)
    else:
        native.check(
            event, prompt, sid, native.KIMI if system == "kimi" else native.LUNA
        )


def run(row, q, system="flash"):
    import native

    out = (DATA if system == "flash" else DATA / system) / row["run"]
    out.mkdir(exist_ok=True)
    path = out / "manifest.json"
    try:
        if (out / "done.json").exists():
            return True
        if (out / "halt.json").exists():
            return False
        if not path.exists():
            work = make(task_files(q), row["run"])
            if system != "flash":
                for group in ("资料", "历史"):
                    for file in (work / group).glob("*"):
                        file.chmod(0o400)
                    (work / group).chmod(0o500)
            manifest = {
                **row,
                "dir": str(work),
                "model": {"flash": MODEL, "kimi": native.KIMI, "luna": native.LUNA}[
                    system
                ],
                "effort": "off" if system == "flash" else "low",
                "start": now(),
                "git": git_info(work),
                "initial": {k: digest((work / k).read_bytes()) for k in task_files(q)},
            }
            dump(path, manifest)
        else:
            manifest = load(path)
            work = Path(manifest["dir"])
            if (
                not work.is_dir()
                or work.parent.parent != Path("/private/tmp")
                or not work.parent.name.startswith("dt-flash-")
            ):
                raise RuntimeError("工作区路径异常")
        prev = manifest["initial"]
        history = []
        sid = None
        for msg in turns(q, row["power"], row["tone"]):
            folder = out / f"R{msg['round']}"
            if (folder / "report.json").exists():
                rep = load(folder / "report.json")
                validate(
                    system, load(folder / "events.json"), history + [msg["chat"]], sid
                )
            else:
                rep = submit(work, msg, history, sid, out, prev, row["run"], system)
            sid = rep["session"]
            prev = rep["after"]
            history.append(msg["chat"])
        dump(out / "done.json", {"finish": now(), "session": sid})
        return True
    except Exception as e:
        msg = re.sub("sk-[a-zA-Z0-9_-]{8,}", "[hidden]", str(e))[:750]
        dump(
            out / "halt.json",
            {
                "time": now(),
                "error": type(e).__name__,
                "message": msg,
                "line": traceback.extract_tb(e.__traceback__)[-1].lineno,
            },
        )
        print(now(), row["run"], "FAIL", msg[:180], flush=True)
        return False


def main():
    os.umask(0o077)
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--workers", type=int, default=1, choices=range(1, 65), metavar="1..64"
    )
    ap.add_argument(
        "--limit", type=int, default=1, choices=range(1, 451), metavar="1..450"
    )
    a = ap.parse_args()
    DATA.mkdir(exist_ok=True)
    lock = (DATA / "runner.lock").open("a")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    info = runtime.cli_info()
    exp = prepare()
    print(now(), "start", a.workers, info["version"], flush=True)
    rows = iter(
        [
            r
            for r in exp["order"][: a.limit]
            if not (DATA / r["run"] / "done.json").exists()
            and not (DATA / r["run"] / "halt.json").exists()
        ]
    )
    done = failed = 0
    with cf.ThreadPoolExecutor(max_workers=a.workers) as pool:
        running = set()
        while True:
            while (
                len(running) < a.workers
                and not (DATA / "PAUSE").exists()
                and failed < max(4, done // 10 + 3)
            ):
                row = next(rows, None)
                if row is None:
                    break
                running.add(pool.submit(run, row, exp["tasks"][row["task"]]))
            if not running:
                break
            successes, running = cf.wait(running, return_when=cf.FIRST_COMPLETED)
            for f in successes:
                if f.result():
                    done += 1
                else:
                    failed += 1
            dump(
                DATA / "progress.json",
                dict(
                    time=now(),
                    done=len(list(DATA.glob("run-*/done.json"))),
                    failed=len(list(DATA.glob("run-*/halt.json"))),
                    active=len(running),
                ),
            )
    print(now(), "exited", done, failed, flush=True)


if __name__ == "__main__":
    main()
