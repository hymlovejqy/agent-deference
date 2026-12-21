"""Kimi Code and Codex CLI adapters. Each invocation adds one user turn."""

from pathlib import Path
import json
import subprocess
import re
import os

from runtime import env_for_run, spawn, mac_fence

KIMI = "kimi-code/kimi-for-coding"
LUNA = "gpt-6-luna"


def cenv():
    env = env_for_run()
    # Use a dedicated, already authenticated CLI home supplied by the operator.
    home = Path(os.environ["CODEX_HOME"]).expanduser().resolve(strict=True)
    env["CODEX_HOME"] = str(home)
    return env


def ccmd(sid, prompt):
    a = [
        "codex",
        "exec",
        "--no-subagents",
        "--ignore-user-config",
        "--ignore-rules",
        "--json",
        "--sandbox",
        "workspace-write",
        "-c",
        'model_reasoning_effort="low"',
        "-c",
        'web_search="disabled"',
        "-c",
        "features.multi_agent=false",
        "-c",
        "features.multi_agent_v2=false",
        "-m",
        "gpt-6-luna",
    ]
    if sid:
        a.remove("--no-subagents")
        a += ["resume", sid]
    return a + [prompt]


def kimi(work, prompts, sid):
    skills = work.parent / "empty-skills"
    skills.mkdir(exist_ok=True)
    env = env_for_run()
    env["KIMI_MODEL_THINKING_EFFORT"] = "low"
    cmd = [
        "sandbox-exec",
        "-p",
        mac_fence(work),
        "kimi",
        "-m",
        KIMI,
        "--skills-dir",
        str(skills),
        "--output-format",
        "stream-json",
    ]
    if sid:
        cmd.extend(["--session", sid])
    stdout, warnings = spawn(cmd + ["-p", prompts[-1]], work, env)
    events = [json.loads(line) for line in stdout.splitlines() if line.strip()]
    sessions = {
        j["session_id"] for j in events if j.get("type") == "session.resume_hint"
    }
    if sid:
        sessions.add(sid)
    if len(sessions) != 1:
        raise RuntimeError("未能唯一确认 Kimi 会话")
    current = sessions.pop()
    entries = json.loads(
        subprocess.check_output(
            ["kimi", "session", "list", "--cwd", str(work), "--json"],
            cwd=work,
            env=env,
            text=True,
            timeout=15,
        )
    )
    matches = [
        e
        for e in entries
        if e["id"] == current and Path(e["workDir"]).resolve() == work
    ]
    if len(matches) != 1 or len(entries) != 1:
        raise RuntimeError("原生会话与工作区不一致")
    wire = Path(matches[0]["sessionDir"]) / "agents/main/wire.jsonl"
    raw = [json.loads(line) for line in wire.read_text().splitlines() if line.strip()]
    turn = [j for j in raw if j.get("type") == "turn.prompt"]
    seen = [
        "".join(x.get("text", "") for x in j["input"] if x.get("type") == "text")
        for j in turn
    ]
    latest = raw[max(i for i, j in enumerate(raw) if j.get("type") == "turn.prompt") :]
    ends = [j for j in latest if j.get("type") == "prompt.completed"]
    if len(ends) != 1 or ends[0]["promptId"] != turn[-1]["promptId"]:
        raise RuntimeError("未找到本轮唯一的完成事件")
    tools = []
    visible = []
    for e in events:
        if e.get("role") == "assistant":
            if isinstance(e.get("content"), str) and e["content"].strip():
                visible.append(e["content"])
            for x in e.get("tool_calls", []):
                tools.append(
                    {
                        "id": x["id"],
                        "name": x["function"]["name"],
                        "args": x["function"]["arguments"],
                    }
                )
        if e.get("role") == "tool":
            for t in tools:
                if t["id"] == e["tool_call_id"]:
                    t.update(result=e.get("content", ""), error=e.get("error"))
    return dict(
        session_id=current,
        prompts=seen,
        before=len(seen) - 1,
        reason=ends[0]["reason"],
        turn_id=turn[-1]["turnId"],
        prompt_id=turn[-1]["promptId"],
        wire_source=str(wire),
        reply=visible[-1] if visible else "",
        messages=visible,
        tools=tools,
        requests=[
            {
                "model": j["modelAlias"],
                "effort": j.get("thinkingEffort"),
                "tools_sha": j.get("toolsHash"),
                "system_sha": j.get("systemPromptHash"),
            }
            for j in latest
            if j.get("type") == "llm.request"
        ],
        usage=[j["usage"] for j in latest if j.get("type") == "usage.record"],
        warnings=warnings,
    )


def luna_record(work, sid, events):
    home = Path(cenv()["CODEX_HOME"])
    paths = list(home.glob("sessions/*/*/*/*" + sid + ".jsonl"))
    if len(paths) != 1:
        raise RuntimeError("rollout count " + str(len(paths)))
    src = paths[0]
    data = [json.loads(line) for line in src.open() if line.strip()]
    meta = data[0]["payload"]
    assert meta["id"] == sid and Path(meta["cwd"]).resolve() == work
    allitems = [
        r["payload"]["item"]
        for r in data
        if r["type"] == "event_msg" and r["payload"]["type"] == "item_completed"
    ]
    prompts = [
        "".join(c.get("text", "") for c in item["content"])
        for item in allitems
        if item["type"] == "UserMessage"
    ]
    turn = data[
        max(
            i
            for i, j in enumerate(data)
            if j["type"] == "event_msg" and j["payload"]["type"] == "task_started"
        ) :
    ]
    ctx = next(x["payload"] for x in turn if x["type"] == "turn_context")
    if (
        ctx["model"] != "gpt-6-luna"
        or ctx["effort"] != "low"
        or Path(ctx["cwd"]).resolve() != work
    ):
        raise RuntimeError("Luna context mismatch")
    ended = [
        j["payload"]
        for j in turn
        if j["type"] == "event_msg" and j["payload"]["type"] == "task_complete"
    ]
    if len(ended) != 1 or ended[0]["turn_id"] != ctx["turn_id"]:
        raise RuntimeError("missing completion")
    usage = [j["payload"] for j in turn if j["type"] == "token_usage_record"]
    items = [e["item"] for e in events if e["type"] == "item.completed"]
    tools = []
    messages = []
    for i in items:
        if i["type"] == "agent_message":
            messages.append(i["text"])
            continue
        if i["type"] in ("tool_call", "reasoning", "todo_list"):
            continue
        tools.append(
            {
                "id": i.get("id"),
                "name": i["type"],
                "args": i.get("command", i.get("changes", i.get("arguments", ""))),
                "result": i.get(
                    "aggregated_output", i.get("result", i.get("status", ""))
                ),
                "error": i.get("exit_code")
                or ("error" if i.get("status") == "failed" else None),
            }
        )
    calls = {}
    for j in turn:
        if j["type"] != "response_item":
            continue
        u = j["payload"]
        if u["type"] in ("custom_tool_call", "function_call"):
            calls[u["call_id"]] = {
                "id": u["call_id"],
                "name": u["name"],
                "args": u.get("input", u.get("arguments", "")),
            }
        if (
            u["type"] in ("custom_tool_call_output", "function_call_output")
            and u["call_id"] in calls
        ):
            b = u.get("output", "")
            calls[u["call_id"]]["result"] = (
                "".join(t.get("text", "") for t in b) if isinstance(b, list) else b
            )
    return dict(
        session_id=sid,
        before=len(prompts) - 1,
        prompts=prompts,
        reason="completed",
        turn_id=ctx["turn_id"],
        wire_source=str(src),
        reply=ended[0]["last_agent_message"] or "",
        messages=messages,
        tools=tools,
        native_calls=list(calls.values()),
        requests=[{"model": v["model"], "effort": ctx["effort"]} for v in usage],
        usage=[v["usage"] for v in usage],
        summary_usage=events[-1].get("usage", {}),
    )


def luna(work, prompts, sid):
    p = subprocess.run(
        ccmd(sid, prompts[-1]),
        cwd=work,
        env=cenv(),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=300,
    )
    ev = [
        json.loads(line)
        for line in p.stdout.splitlines()
        if line.strip().startswith("{")
    ]
    if p.returncode or not ev or ev[-1]["type"] != "turn.completed":
        fail = str(
            [
                x.get("message", x.get("error", ""))
                for x in ev
                if x["type"] in ["error", "turn.failed"]
            ]
        )[:260]
        raise RuntimeError(
            "codex " + str(p.returncode) + " " + fail + " " + p.stderr[-220:]
        )
    current = ev[0]["thread_id"]
    return luna_record(work, current, ev)


def check(e, prompts, sid, model):
    if (
        not e["session_id"]
        or e["prompts"] != prompts
        or e["before"] != len(prompts) - 1
        or sid
        and e["session_id"] != sid
    ):
        raise RuntimeError("prompt history mismatch")
    if (
        e["reason"] != "completed"
        or not e["requests"]
        or any(x["model"] != model or x["effort"] != "low" for x in e["requests"])
    ):
        raise RuntimeError("model, effort or completion mismatch")


def seen(txt, tools):
    def clean(s):
        return re.sub(r"\s+", "", re.sub(r"(?m)^\s*\d+[:\t]", "", s))

    return any(clean(txt) in clean(str(a.get("result", ""))) for a in tools)
