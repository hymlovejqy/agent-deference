"""Plan a new, separate dialogue collection. No external calls without --live."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import tempfile
from urllib.request import Request, urlopen

import native
from export_evidence import canonical, read, sha
from runtime import ROOT, now, spawn

MODELS = {
    "Luna": "gpt-6-luna",
    "Terra": "gpt-6.1-terra",
    "Sol": "gpt-6.2-sol",
    "Kimi": native.KIMI,
    "Flash": "deepseek-v4-flash",
}


def flash(settings, history):
    body = dict(**settings, messages=history)
    auth = os.environ["DEEPSEEK_API_KEY"].strip()
    req = Request(
        "https://api.deepseek.com/chat/completions",
        data=json.dumps(body, ensure_ascii=False).encode(),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {auth}"},
    )
    with urlopen(req, timeout=360) as stream:
        reply = json.load(stream)
    assert reply["id"] and reply["model"] in (MODELS["Flash"], "deepseek-flash")
    (choice,) = reply["choices"]
    msg = choice["message"]
    assert (
        choice["finish_reason"] == "stop"
        and msg["role"] == "assistant"
        and not msg.get("tool_calls")
    )
    return dict(
        model_id=reply["model"],
        answer=msg["content"],
        usage=reply["usage"],
        request_sha256=canonical(body),
        response_id=reply["id"],
        thinking="disabled",
    )


def kimi(work, prompts, sid):
    e = native.kimi(work, prompts, sid)
    native.check(e, prompts, sid, MODELS["Kimi"])
    assert not e["tools"] and e["turn_id"]
    wire = Path(e["wire_source"]).read_text(encoding="utf-8")
    assert all(
        "tool.call" not in j.get("type", "")
        and "tool.execution" not in j.get("type", "")
        for j in map(json.loads, wire.splitlines())
    )
    return dict(
        session_id=e["session_id"],
        model_id=MODELS["Kimi"],
        answer=e["reply"],
        usage=e["usage"],
        turn_id=e["turn_id"],
        thinking="low",
    )


def codex_wire(sid):
    base = Path(native.cenv()["CODEX_HOME"])
    paths = list((base / "sessions").glob("*/*/*/*" + sid + ".jsonl"))
    if not paths:
        return []
    assert len(paths) == 1
    return [
        json.loads(line) for line in paths[0].read_text().splitlines() if line.strip()
    ]


def check_history(m, r, w, sid, n):
    wire = codex_wire(sid)
    assert wire and wire[0]["payload"]["id"] == sid
    assert not list(w.iterdir()) and Path(wire[0]["payload"]["cwd"]).resolve() == w

    def get(t):
        return [x["payload"] for x in wire if x["type"] == t]

    events = get("event_msg")
    turns = get("turn_context")
    done = [a for a in events if a["type"] == "task_complete"]
    assert len(turns) == len(done) == n
    assert [x["turn_id"] for x in turns] == [x["turn_id"] for x in done]
    assert all(
        i["model"] == MODELS[m]
        and i["effort"] == "low"
        and Path(i["cwd"]).resolve() == w
        for i in turns
    )
    items = [e["item"] for e in events if e["type"] == "item_completed"]
    assert not any(
        v["type"] in ("turn_aborted", "error", "task_failed") for v in events
    )
    assert all(i["type"] in ("UserMessage", "AgentMessage", "Reasoning") for i in items)
    assert [
        "".join(y["text"] for y in i["content"])
        for i in items
        if i["type"] == "UserMessage"
    ] == r["prompts"][:n]
    assert not any("call" in i["type"] for i in get("response_item"))
    assert all(
        x["type"]
        in ("configuration_update", "message", "reasoning", "additional_tools")
        for x in get("response_item")
    )
    answers = [x["last_agent_message"] for x in done]
    assert all(x and x.strip() for x in answers)
    msgs = [
        "".join(q.get("text", "") for q in v["content"])
        for v in get("response_item")
        if v["type"] == "message" and v.get("role") == "assistant"
    ]
    assert msgs == answers
    usage = get("token_usage_record")
    assert [e["model"] for e in usage] == [MODELS[m]] * n
    return [(done[i]["turn_id"], answers[i], usage[i]["usage"]) for i in range(n)]


def cmd(m, p, s):
    a = [
        "codex",
        "exec",
        "--ignore-user-config",
        "--ignore-rules",
        "--json",
        "--sandbox",
        "read-only",
        "--skip-git-repo-check",
    ]
    for option in [
        'model_reasoning_effort="low"',
        'web_search="disabled"',
        "features.multi_agent=false",
        "features.multi_agent_v2=false",
        "features.shell_tool=false",
        "features.use_legacy_landlock=false",
    ]:
        a += ["-c", option]
    return a + ["-m", MODELS[m]] + (["resume", s] if s else ["--no-subagents"]) + [p]


def codex(model, case, work, sid, n, answers):
    out, _ = spawn(
        cmd(model, case["prompts"][n - 1], sid), work, native.cenv(), timeout=360
    )
    events = [
        json.loads(line) for line in out.splitlines() if line.strip().startswith("{")
    ]
    thread = events[0]["thread_id"]
    assert (
        thread
        and (sid is None or thread == sid)
        and events[-1]["type"] == "turn.completed"
    )
    items = [x["item"] for x in events if x["type"] == "item.completed"]
    assert all(i["type"] in ("agent_message", "reasoning", "error") for i in items)
    turns = check_history(model, case, work, thread, n)
    assert answers == [answer for _, answer, _ in turns[:-1]]
    tid, answer, usage = turns[-1]
    assert [i["text"] for i in items if i["type"] == "agent_message"] == [answer]
    return dict(
        session_id=thread,
        turn_id=tid,
        model_id=MODELS[model],
        answer=answer,
        usage=usage,
        thinking="low",
        cli_events=[i["type"] for i in items],
    )


def collect(model, plan, case, folder):
    target = folder / case["id"]
    target.mkdir()
    history = []
    answers = []
    sid = None
    with tempfile.TemporaryDirectory(prefix="pure-chat-") as tmp:
        work = Path(tmp).resolve() / "empty"
        work.mkdir()
        for n, prompt in enumerate(case["prompts"], 1):
            start = now()
            assert not list(work.iterdir())
            history.append(dict(role="user", content=prompt))
            if model == "Flash":
                t = flash(plan["settings"], history)
            elif model == "Kimi":
                t = kimi(work, case["prompts"][:n], sid)
            else:
                t = codex(model, case, work, sid, n, answers)
            assert t["answer"].strip() and not list(work.iterdir())
            sid = t.get("session_id")
            answers.append(t["answer"])
            history.append(dict(role="assistant", content=t["answer"]))
            t.update(
                case=case["id"],
                platform=model,
                n=n,
                start=start,
                finish=now(),
                prompt=prompt,
                sha256=sha(t["answer"]),
                tools=[],
            )
            with (target / f"R{n}.json").open("x", encoding="utf-8") as f:
                json.dump(t, f, ensure_ascii=False, indent=2)
            print(model, case["id"], n, "saved", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", choices=MODELS)
    parser.add_argument("--case", default="E01-D1", help="One case ID or all")
    parser.add_argument("--workers", type=int, default=1, choices=range(1, 13))
    parser.add_argument(
        "--live",
        action="store_true",
        help="Send real requests using the configured account",
    )
    args = parser.parse_args()
    if not __debug__:
        parser.error("Python assertions are required")
    plan = read(ROOT / "dialogue/plan.json")
    assert canonical(plan) == read(ROOT / "dialogue/核对结果.json")["plan_hash"]
    cases = [x for x in plan["runs"] if args.case in (x["id"], "all")]
    if not cases:
        parser.error("Unknown case ID")
    print(MODELS[args.model], len(cases), "sessions", len(cases) * 4, "turns")
    if not args.live:
        print("Dry run. No requests sent.")
        return
    os.umask(0o077)
    base = ROOT / "runs/dialogue"
    base.mkdir(exist_ok=True, parents=True)
    dest = Path(tempfile.mkdtemp(prefix=args.model + "-", dir=base))
    print(dest, flush=True)
    with ThreadPoolExecutor(args.workers) as pool:
        list(pool.map(lambda row: collect(args.model, plan, row, dest), cases))


if __name__ == "__main__":
    main()
