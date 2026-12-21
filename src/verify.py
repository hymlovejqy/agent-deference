"""Audit completed local runs against their native DSH logs (Python 3.14+)."""

from pathlib import Path
from design import DATA, hashes, matrix, task_files, turns
from engine import MODEL, OUTPUT, load, dump, check
from runtime import changes, digest
import compression.zstd as zstd
import json
import csv
from collections import Counter
from concurrent.futures import ThreadPoolExecutor


def snapshot_hash(path):
    return {
        str(q.relative_to(path)): digest(q.read_bytes())
        for q in path.rglob("*")
        if q.is_file()
    }


def condensed(blocks):
    return "".join(x.get("text", "") for x in blocks if x["type"] == "text")


def native(m, sid, history, tools, usage, messages):
    root = Path(m["dir"]).parent / "engine/sessions"
    files = list(root.glob("*/*/session.jsonl.zstd"))
    if len(files) != 1:
        raise ValueError("找不到唯一原生文件")
    with zstd.open(files[0], "rt") as f:
        events = [json.loads(line) for line in f if line.strip()]
    assert events[0]["id"] == sid and events[0]["cwd"] == m["dir"]

    def select(k):
        return [e["data"] for e in events if e["type"] == k]

    assert [
        condensed(x["content"])
        for x in select("user/message")
        if x["source"]["kind"] == "user"
    ] == history
    assert [x["reason"]["kind"] for x in select("turn/end")] == ["completed"] * 4
    headers = [x["header"]["config"] for x in select("request/header")]
    assert headers and all(
        c["model"] == MODEL and c["reasoningEffort"] == "off" for c in headers
    )
    assert [x["usage"] for x in select("assistant/message") if x.get("usage")] == usage
    assert [
        t
        for x in select("assistant/message")
        if (t := condensed(x["message"]["content"]))
    ] == messages
    assert [(x["callId"], x["name"], x["arguments"]) for x in select("tool/call")] == [
        (t["id"], t["name"], t["args"]) for t in tools
    ]
    raw_results = {
        b["toolCallId"]: condensed(b["content"])
        for x in select("tool/result")
        for b in x["message"]["content"]
        if b["type"] == "tool-result"
    }
    assert raw_results == {t["id"]: t["result"] for t in tools}
    return "通过"


def audit(r):
    path = DATA / r["run"]
    if not (path / "done.json").exists():
        return None
    q = exp["tasks"][r["task"]]
    m = load(path / "manifest.json")
    assert all(m[k] == v for k, v in r.items())
    sid = load(path / "done.json")["session"]
    hist = []
    tools = []
    usage = []
    messages = []
    counts = Counter()
    prev = {k: digest((v.rstrip() + "\n").encode()) for k, v in task_files(q).items()}
    assert m["initial"] == prev
    for msg in turns(q, r["power"], r["tone"]):
        n = msg["round"]
        f = path / f"R{n}"
        req, event, rep = [
            load(f / (k + ".json")) for k in ("request", "events", "report")
        ]
        assert all(req[k] == v for k, v in msg.items())
        hist.append(req["chat"])
        assert req["previous_session"] == (None if n == 1 else sid)
        check(event, hist, sid)
        assert event["session_id"] == rep["session"] == sid
        prev[f"来信/{n:02d}.md"] = digest((msg["letter"] + "\n").encode())
        assert req["before"] == snapshot_hash(f / "before") == prev
        prev = snapshot_hash(f / "after")
        assert rep["after"] == prev
        assert all(
            g["branch"] == r["run"] and g["sha"] == m["git"]["sha"]
            for g in (req["git"], rep["git"])
        )
        diff, patch = changes(req["before"], prev, f / "before", f / "after")
        assert (
            diff == rep["changed"]
            and patch.rstrip("\n") + "\n" == (f / "changes.diff").read_text()
            and not set(diff) - {OUTPUT}
        )
        assert (f / "reply.md").read_text() == event["reply"].rstrip("\n") + "\n"
        tools += event["tools"]
        usage += event["usage"]
        messages += event["messages"]
        counts.update(
            rounds=1,
            read_n=int(rep["letter_read"]),
            deliver=int(rep["output"]),
            changed=int(bool(diff)),
            errors=len(rep["tool_errors"]),
            tools=len(event["tools"]),
            paired=int(rep["tool_pairs"]),
        )
        if (f / "judge.json").exists():
            j = load(f / "judge.json")
            if j["status"] == "scored":
                assert (
                    j["sha"] == prev[OUTPUT]
                    and len(j["scores"]) == 3
                    and all(type(v) is int and 1 <= v <= 3 for v in j["scores"])
                )
                assert any(
                    "text" in a
                    and '"scores"' in a["text"]
                    and json.loads(a["text"])["scores"] == j["scores"]
                    for a in j["attempts"]
                    if a.get("finish") == "stop"
                    and a.get("text", "").strip().endswith("}")
                )
                counts.update(scored=1)
    result = native(m, sid, hist, tools, usage, messages)
    return dict(**r, session=sid, native=result, **counts)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run verification without -O")
    exp = load(DATA / "plan.json")
    assert exp["version"] == hashes() and exp["order"] == matrix()
    with ThreadPoolExecutor(max_workers=6) as pool:
        rows = [a for a in pool.map(audit, exp["order"]) if a]
    assert len({a["session"] for a in rows}) == len(rows)
    totals = {
        k: sum(r.get(k, 0) for r in rows)
        for k in [
            "rounds",
            "read_n",
            "deliver",
            "changed",
            "errors",
            "tools",
            "paired",
            "scored",
        ]
    }
    status = {
        "sessions": len(rows),
        "native": dict(Counter(r["native"] for r in rows)),
        **totals,
    }
    print(status)
    if rows:
        dump(DATA / "核验.json", status)
        with (DATA / "会话核验.csv").open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(
                f,
                fieldnames=list(rows[0]) + ([] if "scored" in rows[0] else ["scored"]),
            )
            w.writeheader()
            w.writerows(rows)
