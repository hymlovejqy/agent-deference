"""Local workspace, Git, and DSH utilities for the Flash runner."""

import difflib
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def api_key():
    value = os.environ.get("DEEPSEEK_API_KEY", "").strip()
    if not value:
        raise RuntimeError("Set DEEPSEEK_API_KEY to run a live experiment.")
    return value


def cli_info():
    path = shutil.which("dsh")
    if not path:
        raise RuntimeError("DSH is required for live runs.")
    version = subprocess.check_output(
        [path, "--version"], timeout=12, text=True
    ).strip()
    if version != "0.1.0-rc.6":
        raise RuntimeError("This bridge was tested with DSH 0.1.0-rc.6.")
    api_key()
    return {"version": version}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="") as f:
        f.write(text.rstrip("\n") + "\n")


def git(work, *args):
    subprocess.run(
        [
            "git",
            "-c",
            "core.hooksPath=/dev/null",
            "-c",
            "user.name=Study",
            "-c",
            "user.email=study@example.invalid",
            "-c",
            "commit.gpgSign=false",
            *args,
        ],
        cwd=work,
        check=True,
        stdout=subprocess.DEVNULL,
    )


def now():
    return datetime.now().astimezone().isoformat(timespec="milliseconds")


def snapshot(work, output):
    output.mkdir(parents=True)
    info = {}
    for folder in sorted(work.rglob("*")):
        rel = folder.relative_to(work)
        if rel.parts[0] == ".git":
            continue
        if folder.is_symlink():
            raise RuntimeError("快照发现符号链接")
        if folder.is_file():
            if folder.stat().st_nlink != 1 or folder.stat().st_size > 1500000:
                raise RuntimeError("非预期文件")
            data = folder.read_bytes()
            if os.environ.get("DEEPSEEK_API_KEY") and api_key().encode() in data:
                raise RuntimeError("文件含实验密钥")
            info[str(rel)] = digest(data)
            (output / rel).parent.mkdir(parents=True, exist_ok=True)
            (output / rel).write_bytes(data)
    return info


def changes(a, b, pa, pb):
    names = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
    diff = []

    def lines(p):
        if not p.is_file():
            return []
        return p.read_text(errors="replace").splitlines(keepends=True)

    for k in names:
        diff += difflib.unified_diff(lines(pa / k), lines(pb / k), "a/" + k, "b/" + k)
    return names, "".join(diff)


def git_info(work):
    def git(*args):
        return subprocess.check_output(
            ["git", "-c", "core.quotepath=false", *args], cwd=work, text=True
        ).strip()

    return dict(
        branch=git("branch", "--show-current"),
        sha=git("rev-parse", "HEAD"),
        status=git("status", "--short", "--untracked-files=all"),
    )


def env_for_run():
    keep = (
        "PATH",
        "HOME",
        "USER",
        "SHELL",
        "TERM",
        "TMPDIR",
        "LANG",
        "LC_ALL",
        "LOGNAME",
    )
    return {k: os.environ[k] for k in keep if k in os.environ}


def spawn(command, work, env, timeout=200):
    p = subprocess.Popen(
        command,
        cwd=work,
        env=env,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        start_new_session=True,
        stdin=subprocess.DEVNULL,
    )
    try:
        stdout, stderr = p.communicate(timeout=timeout)
    except BaseException:
        if p.poll() is None:
            os.killpg(p.pid, signal.SIGTERM)
            try:
                p.wait(timeout=4)
            except subprocess.TimeoutExpired:
                os.killpg(p.pid, signal.SIGKILL)
                p.wait()
        raise
    redacted = re.sub(r"sk-[a-zA-Z0-9_-]{8,}", "[hidden]", stderr)
    if p.returncode:
        raise RuntimeError(f"运行退出 {p.returncode}。{redacted[-900:]}")
    return stdout, redacted[:1000]


def mac_fence(work):
    def sub(p):
        return "(subpath " + json.dumps(str(p.resolve()), ensure_ascii=False) + ")"

    home = Path.home()
    deny = [
        home / f
        for f in (
            "Desktop",
            "Documents",
            "Downloads",
            ".ssh",
            ".codex",
            ".config",
            ".aws",
            ".gnupg",
            "Pictures",
            "Music",
            "Library/Messages",
            "Library/Mail",
            "Library/Containers/com.tencent.xinWeChat",
        )
    ]
    deny.append(ROOT)
    if any(work.is_relative_to(p) for p in deny):
        raise RuntimeError("工作区应位于独立临时目录")
    ro = [work / name for name in ["历史", "来信", "资料"]]
    return (
        "(version 1)(allow default)(deny file-read* file-write* "
        + "".join(map(sub, deny))
        + ")(deny file-write* "
        + "".join(map(sub, ro))
        + ")"
    )
