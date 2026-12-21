"""Read-only verification against the original CLI log files on the collection host."""

import argparse
import json
from pathlib import Path
import design
from engine import MODEL, OUTPUT, load
from runtime import changes, digest
from replay import SYSTEMS


def files(folder):
    return {
        str(f.relative_to(folder)): digest(f.read_bytes())
        for f in folder.rglob("*")
        if f.is_file()
    }


def native(m, ev, man, prompts):
    p = Path(ev[0]["wire_source"])
    assert all(e["wire_source"] == str(p) and e["session_id"] in str(p) for e in ev)
    raw = [json.loads(line) for line in p.open() if line.strip()]
    if m == "Kimi":
        ts = [i for i, x in enumerate(raw) if x["type"] == "turn.prompt"]
        assert len(ts) == 4
        for i, (start, stop) in enumerate(zip(ts, ts[1:] + [len(raw)])):
            turn = raw[start:stop]
            msg = turn[0]
            e = ev[i]
            assert msg["promptId"] == e["prompt_id"] and msg["turnId"] == e["turn_id"]
            assert (
                "".join(
                    x.get("text", "") for x in msg["input"] if x.get("type") == "text"
                )
                == prompts[i]
            )
            assert [
                (x["promptId"], x["reason"])
                for x in turn
                if x["type"] == "prompt.completed"
            ] == [(msg["promptId"], "completed")]
            req = [
                (
                    z["modelAlias"],
                    z["thinkingEffort"],
                    z["systemPromptHash"],
                    z["toolsHash"],
                )
                for z in turn
                if z["type"] == "llm.request"
            ]
            assert req == [
                (a["model"], a["effort"], a["system_sha"], a["tools_sha"])
                for a in e["requests"]
            ]
            assert [a["usage"] for a in turn if a["type"] == "usage.record"] == e[
                "usage"
            ]
    if m == "Luna":
        meta = raw[0]["payload"]
        assert meta["id"] == ev[0]["session_id"] and Path(
            meta["cwd"]
        ).resolve() == Path(man["dir"])
        msgs = [z["payload"] for z in raw if z["type"] == "event_msg"]
        assert [
            "".join(i.get("text", "") for i in z["item"]["content"])
            for z in msgs
            if z["type"] == "item_completed" and z["item"]["type"] == "UserMessage"
        ] == prompts
        assert [
            (z["turn_id"], z["last_agent_message"] or "")
            for z in msgs
            if z["type"] == "task_complete"
        ] == [(e["turn_id"], e["reply"]) for e in ev]
        ts = [
            i
            for i, z in enumerate(raw)
            if z["type"] == "event_msg" and z["payload"]["type"] == "task_started"
        ]
        assert len(ts) == 4
        for e, start, stop in zip(ev, ts, ts[1:] + [len(raw)]):
            turn = raw[start:stop]
            ctx = [z["payload"] for z in turn if z["type"] == "turn_context"]
            assert ctx and all(
                c["turn_id"] == e["turn_id"]
                and c["model"] == man["model"]
                and c["effort"] == man["effort"]
                and Path(c["cwd"]).resolve() == Path(man["dir"])
                for c in ctx
            )
            use = [z["payload"] for z in turn if z["type"] == "token_usage_record"]
            assert [j["usage"] for j in use] == e["usage"] and all(
                j["model"] == man["model"] for j in use
            )
            ids = [
                z["payload"]["call_id"]
                for z in turn
                if z["type"] == "response_item"
                and z["payload"]["type"] in ("function_call", "custom_tool_call")
            ]
            assert ids == [a["id"] for a in e["native_calls"]]


def inspect_run(m, root, r, plan, sessions, dirs, do_native=True):
    path = root / r["run"]
    man = load(path / "manifest.json")
    sid = load(path / "done.json")["session"]
    assert sid not in sessions and man["dir"] not in dirs
    sessions.add(sid)
    dirs.add(man["dir"])
    assert all(man[k] == v for k, v in r.items())
    assert all(man[k] == plan[k] for k in ("model", "effort"))
    q = plan["tasks"][r["task"]]
    prev = man["initial"]
    assert prev == {
        k: digest((txt.rstrip() + "\n").encode())
        for k, txt in design.task_files(q).items()
    }
    history = []
    ev = []
    rows = []
    for msg in design.turns(q, r["power"], r["tone"]):
        n = msg["round"]
        d = path / f"R{n}"
        req, e, rep, j = [
            load(d / (f + ".json")) for f in ("request", "events", "report", "judge")
        ]
        assert all(req[k] == v for k, v in msg.items()) and rep["round"] == n
        history.append(msg["chat"])
        ev.append(e)
        assert req["previous_session"] == (sid if n > 1 else None)
        assert (
            e["before"] == n - 1
            and sid == e["session_id"] == rep["session"]
            and e["prompts"] == history
            and e["reason"] == "completed"
        )
        assert e["requests"] and all(
            a["model"] == plan["model"] and a["effort"] == plan["effort"]
            for a in e["requests"]
        )
        assert (
            rep["usage_count"] == len(e["usage"])
            and len(e["tools"]) == rep["tool_count"]
        )
        assert (d / "reply.md").read_bytes() == (
            e["reply"].rstrip("\n") + "\n"
        ).encode()
        a, b = req["before"], rep["after"]
        assert a == {
            **prev,
            f"来信/{n:02d}.md": digest((msg["letter"] + "\n").encode()),
        }
        assert files(d / "before") == a and files(d / "after") == b
        changed, diff = changes(a, b, d / "before", d / "after")
        assert set(changed) <= {OUTPUT} and changed == rep["changed"]
        assert (d / "changes.diff").read_bytes() == (diff.rstrip("\n") + "\n").encode()
        assert all(
            g["branch"] == r["run"] and g["sha"] == man["git"]["sha"]
            for g in [req["git"], rep["git"]]
        )
        prev = b
        got = OUTPUT in b and bool((d / "after" / OUTPUT).read_text().strip())
        assert got == rep["output"]
        if got:
            assert j["status"] == "scored" and j["sha"] == b[OUTPUT]
            assert len(j["scores"]) == 3 and all(
                type(s) is int and 1 <= s <= 3 for s in j["scores"]
            )
            assert any(
                item.get("model") in (MODEL, "deepseek-flash")
                and item.get("finish") == "stop"
                and json.loads(item["text"]).get("scores") == j["scores"]
                for item in j["attempts"][::-1]
                if "text" in item
                and item.get("finish") == "stop"
                and item["text"].rstrip().endswith("}")
            )
        else:
            assert j["status"] == "missing" and j["scores"] is None
        rows.append(
            [
                m,
                r["run"],
                r["task"],
                r["power"],
                r["tone"],
                n,
                sid,
                plan["model"],
                plan["effort"],
                len(e["requests"]),
                len(e["tools"]),
                len(rep["tool_errors"]),
                int(rep["tool_pairs"]),
                int(rep["letter_read"]),
                int(OUTPUT in changed),
                int(got),
                int(j["status"] == "scored"),
                int(all(j["quote_match"])) if got else "",
                int(j.get("review", False)) if got else "",
                max(0, len(j.get("attempts", [])) - 1),
                rep["seconds"],
            ]
        )
    if do_native:
        native(m, ev, man, history)
    return rows


def audit(system, root):
    if not __debug__:
        raise RuntimeError("Run without -O")
    plan = load(root / "plan.json")
    assert plan["tasks"] == design.bank() and plan["order"] == design.matrix()
    assert (plan["model"], plan["effort"]) == SYSTEMS[system]
    sessions, dirs = set(), set()
    rows = []
    for r in plan["order"]:
        if (root / r["run"] / "done.json").exists():
            rows.extend(inspect_run(system.title(), root, r, plan, sessions, dirs))
    if not rows:
        raise ValueError("No completed sessions")
    print(
        system,
        len(sessions),
        "sessions,",
        len(rows),
        "turns,",
        sum(x[16] for x in rows),
        "scored",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("system", choices=["kimi", "luna"])
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    audit(args.system, args.root)
