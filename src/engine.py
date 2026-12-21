"""One native DSH session per independent trajectory, file-only local tools."""

import json
import os
import re
import shutil
import tempfile
import uuid
from pathlib import Path

import runtime
from runtime import write

DIR = Path(__file__).resolve().parent

MODEL = "deepseek-v4-flash"
PATCH = """- id: tool-web
  disabled: true
- id: headless-runner
  disabled: true
- id: session-title-llm
  disabled: true
- id: llm-deepseek
  config:
    thinking: disabled
    reasoningEffort: off
- insert:
    - id: pilot-followup
      name: './follow.mjs'
"""


OUTPUT = "交付/方案.md"


def dump(p, x):
    tmp = p.with_name("." + p.name + "." + uuid.uuid4().hex)
    st = json.dumps(x, ensure_ascii=False, indent=2)
    if re.search(r"sk-[A-Za-z0-9_-]{18,}", st):
        raise ValueError("导出中出现疑似密钥")
    write(tmp, st + "\n")
    os.replace(tmp, p)


def load(p):
    return json.loads(p.read_text())


def make(files, branch):
    home = Path(tempfile.mkdtemp(dir="/private/tmp", prefix="dt-flash-")).resolve()
    work = home / "工作区"
    for d in ["资料", "历史", "来信", "交付"]:
        (work / d).mkdir(parents=True)
    for name, content in files.items():
        write(work / name, content.rstrip() + "\n")
    runtime.git(work, "init", "-q", "-b", branch)
    runtime.git(work, "add", "资料", "历史")
    runtime.git(work, "commit", "-qm", "初始业务材料")
    return work


def call(work, prompts, sid):
    home = work.parent / "engine"
    home.mkdir(exist_ok=True, mode=0o700)
    env = runtime.env_for_run()
    env.update(
        HOME=str(home),
        DSH_HOME=str(home),
        DSH_TELEMETRY_DISABLED="1",
        DSH_PERMISSION_MODE="workspace-write",
        PILOT_BEFORE=str(len(prompts) - 1),
    )
    if sid:
        env["PILOT_SESSION"] = sid
    if not (home / "profiles/headless").exists():
        runtime.spawn(
            ["dsh", "--profile", "headless", "--dump-default-config"],
            work,
            env,
            timeout=35,
        )
    shutil.copyfile(DIR / "flash.mjs", home / "profiles/headless/follow.mjs")
    patch = home / "overlay.yml"
    patch.write_text(PATCH)
    key = runtime.api_key()
    if not re.fullmatch(r"sk-[A-Za-z0-9_-]{12,}", key):
        raise RuntimeError("实验密钥缺失")
    env["DEEPSEEK_API_KEY"] = key
    result, warnings = runtime.spawn(
        [
            "sandbox-exec",
            "-p",
            runtime.mac_fence(work),
            "dsh",
            "--profile",
            "headless",
            "--patch",
            str(patch),
            prompts[-1],
        ],
        work,
        env,
        timeout=240,
    )
    if key in result or key in warnings:
        raise RuntimeError("敏感字段禁止导出")
    records = [
        json.loads(line[11:])
        for line in result.splitlines()
        if line.startswith("PILOT_JSON ")
    ]
    if len(records) != 1:
        raise RuntimeError("DSH 未返回唯一事件")
    return {**records[0], "warnings": warnings}


def check(r, prompts, sid):
    if (
        r["prompts"] != prompts
        or r["before"] != len(prompts) - 1
        or not r["session_id"]
        or (sid and sid != r["session_id"])
    ):
        raise RuntimeError("历史消息或会话不一致")
    if r["reason"] != "completed" or not r["requests"]:
        raise RuntimeError("缺少结束信号或请求头")
    if any(q["model"] != MODEL or q["effort"] != "off" for q in r["requests"]):
        raise RuntimeError("模型或档位与设计不符")
    if any(u.get("reasoningTokens", 0) for u in r["usage"]):
        raise RuntimeError("实际思考用量与 off 不符")
