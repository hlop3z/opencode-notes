"""MCP server: lets any MCP client (Claude Code, Codex, Cursor, Gemini CLI, Zed, OpenCode...)
hand coding tasks to the local OpenCode agent through delegate.py, which must sit next to this file.

    python scripts/mcp_server.py          # speaks MCP over stdin/stdout; clients start it

Tools:
  delegate_start   start a task in a Git worktree; returns a job id at once
  delegate_status  wait for a job (up to 50 s per call) and return its report
  delegate_retry   run a failed job again, sending the agent its failure

A task takes minutes, longer than many clients wait for one tool call, so work runs in the
background and the client polls. One job at a time: the model serves one request at a time.
Standard library only. Copy it with delegate.py into scripts/ in any project.
"""
import json
import re
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
DELEGATE = HERE / "delegate.py"
JOBS_DIR = Path(tempfile.gettempdir()) / "opencode-delegate"
VERSION = "1.0.0"

jobs = {}  # job id -> {"args": [...], "process": Popen, "out": Path, "started": float}

TOOLS = [
    {
        "name": "delegate_start",
        "description": (
            "Hand a well-specified coding task (bug fix, feature from a spec, the same change across many files, "
            "tests, docs) to the free local OpenCode agent. It works in a new Git worktree next to the repo; "
            "afterwards test_command runs there, with the acceptance tests copied in. Returns a job id at once; "
            "then call delegate_status until it finishes (usually 1 to 30 minutes). Keep security, concurrency, "
            "design and review for yourself. Only the acceptance tests count, not the agent's own report."),
        "inputSchema": {
            "type": "object",
            "properties": {
                "task": {"type": "string", "description": "Everything the agent gets: goal, rules and edge cases, the test command, what not to touch."},
                "repo": {"type": "string", "description": "Absolute path of the Git repo to work on."},
                "test_command": {"type": "string", "description": "Command that decides pass or fail, run in the worktree, e.g. 'python -m pytest -q'."},
                "tests": {"type": "string", "description": "Absolute path of an acceptance test file or folder outside the repo, copied in only after the agent finishes. Optional."},
                "name": {"type": "string", "description": "Short name for the worktree and branch qwen/<name>. Optional."},
                "minutes": {"type": "number", "description": "Time limit for the agent. Default 30."},
            },
            "required": ["task", "repo", "test_command"],
        },
    },
    {
        "name": "delegate_status",
        "description": "Wait up to wait_seconds for a delegated job, then return 'running' or its final report: PASS or FAIL, changed files, worktree path, failing test output.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "job": {"type": "string"},
                "wait_seconds": {"type": "number", "description": "0 to 50. Default 45."},
            },
            "required": ["job"],
        },
    },
    {
        "name": "delegate_retry",
        "description": "Run a FAILED job again in the same worktree; the agent gets the acceptance test failure. Returns at once; poll with delegate_status.",
        "inputSchema": {"type": "object", "properties": {"job": {"type": "string"}}, "required": ["job"]},
    },
]


def running():
    return [j for j, info in jobs.items() if info["process"].poll() is None]


def launch(job, args):
    JOBS_DIR.mkdir(exist_ok=True)
    out = JOBS_DIR / f"{job}.txt"
    with out.open("w", encoding="utf-8") as handle:
        process = subprocess.Popen([sys.executable, str(DELEGATE), *args], stdout=handle,
                                   stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
    jobs[job] = {"args": args, "process": process, "out": out, "started": time.monotonic()}


def start(task, repo, test_command, tests=None, name=None, minutes=30):
    if running():
        return f"Job {running()[0]} is still running; the model serves one task at a time. Wait for it with delegate_status.", True
    repo_path = Path(repo)
    if not (repo_path.is_absolute() and repo_path.is_dir()):
        return f"repo must be an absolute path to an existing folder: {repo}", True
    if tests and not Path(tests).is_absolute():
        return f"tests must be an absolute path: {tests}", True
    slug = re.sub(r"[^a-z0-9]+", "-", (name or " ".join(task.split()[:4])).lower()).strip("-")[:30] or "task"
    job = f"{slug}-{datetime.now():%H%M%S}"
    JOBS_DIR.mkdir(exist_ok=True)
    task_file = JOBS_DIR / f"{job}.task.md"
    task_file.write_text(task, encoding="utf-8")
    args = [str(task_file), "--repo", str(repo_path), "--name", job, "--test", test_command, "--minutes", str(minutes)]
    if tests:
        args += ["--tests", tests]
    launch(job, args)
    return f"Started job {job} (branch qwen/{job}). Call delegate_status with job={job}.", False


def status(job, wait_seconds=45):
    info = jobs.get(job)
    if not info:
        return f"Unknown job {job}. Known: {', '.join(jobs) or 'none'}.", True
    try:
        code = info["process"].wait(max(0, min(float(wait_seconds), 50)))
    except subprocess.TimeoutExpired:
        minutes = (time.monotonic() - info["started"]) / 60
        return f"running ({minutes:.0f} min so far). Call delegate_status again.", False
    report = info["out"].read_text("utf-8", errors="replace").strip()
    meaning = {0: "tests pass", 1: "tests fail; delegate_retry or fix it yourself", 2: "OpenCode error or timeout", 3: "model server down; tell the user"}
    return f"{report}\n\nExit {code}: {meaning.get(code, 'unexpected')}.", code not in (0, 1)


def retry(job):
    info = jobs.get(job)
    if not info:
        return f"Unknown job {job}.", True
    if running():
        return f"Job {running()[0]} is still running.", True
    launch(job, [*info["args"], "--retry"] if "--retry" not in info["args"] else info["args"])
    return f"Retrying job {job}. Call delegate_status with job={job}.", False


HANDLERS = {"delegate_start": start, "delegate_status": status, "delegate_retry": retry}


def handle(message):
    method, params = message.get("method"), message.get("params") or {}
    if method == "initialize":
        return {"protocolVersion": params.get("protocolVersion", "2025-06-18"),
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "opencode-delegate", "version": VERSION}}
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": TOOLS}
    if method == "tools/call":
        handler = HANDLERS.get(params.get("name"))
        if not handler:
            raise LookupError(f"unknown tool {params.get('name')}")
        try:
            text, error = handler(**(params.get("arguments") or {}))
        except TypeError as wrong:
            text, error = f"Bad arguments: {wrong}", True
        return {"content": [{"type": "text", "text": text}], "isError": error}
    raise LookupError(f"unknown method {method}")


def main():
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            message = json.loads(line)
        except json.JSONDecodeError:
            continue
        if "id" not in message:  # a notification: nothing to answer
            continue
        reply = {"jsonrpc": "2.0", "id": message["id"]}
        try:
            reply["result"] = handle(message)
        except LookupError as missing:
            reply["error"] = {"code": -32601, "message": str(missing)}
        except Exception as broken:  # keep serving; report the problem to the client
            reply["error"] = {"code": -32603, "message": f"{type(broken).__name__}: {broken}"}
        sys.stdout.write(json.dumps(reply) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    sys.stdin.reconfigure(encoding="utf-8")
    main()
