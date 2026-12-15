"""End-to-end test: OpenCode + the local model solve real coding tasks.

    python e2e/run.py                       # every task, with the default model
    python e2e/run.py -m local/qwen4-35b -t 2 -t 3
    python e2e/run.py --self-test           # check the tasks themselves, no model

Each task runs in a fresh folder in the system's temp folder, away from the
answers. The hidden tests are copied in only after the model has finished.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONFIG = HERE.parent / "opencode.json"


def prepare(task, folder, solved=False):
    folder.mkdir(parents=True)
    if (task / "build.py").exists():
        subprocess.run([sys.executable, task / "build.py", folder, *(["--solved"] if solved else [])], check=True)
    if (task / "workspace").exists():
        shutil.copytree(task / "workspace", folder, dirs_exist_ok=True)
    if solved and (task / "reference").exists():
        shutil.copytree(task / "reference", folder, dirs_exist_ok=True)
    # Its own git repo, so OpenCode treats this folder as the project.
    subprocess.run(["git", "init", "-q"], cwd=folder, check=True)


def grade(task, folder):
    """Return (passed, total, output) for the hidden tests."""
    shutil.copy(task / "hidden/test_hidden.py", folder)
    if (task / "build.py").exists():
        shutil.copy(task / "build.py", folder)
    try:
        done = subprocess.run([sys.executable, "-m", "unittest", "-v", "test_hidden"],
                              cwd=folder, capture_output=True, text=True, timeout=90)
        output = done.stderr + done.stdout
    except subprocess.TimeoutExpired as stuck:
        # Keep the tests that finished before one got stuck.
        partial = stuck.stderr or ""
        output = (partial if isinstance(partial, str) else partial.decode(errors="replace")) + "\nhidden tests timed out"
    total = len(re.findall(r"^    (?:async )?def test_", (task / "hidden/test_hidden.py").read_text("utf-8"), re.M))
    return len(re.findall(r"\.\.\. ok$", output, re.M)), total, output


def solve(task, folder, model, minutes):
    """Let OpenCode work on the task. Returns a summary of what it did."""
    # Nobody is here to answer questions, and an unanswered one ends the run. Refuse
    # access outside the folder instead, so the model sees the error and carries on.
    unattended = {"permissions": [{"action": "external_directory", "resource": "*", "effect": "deny"}]}
    env = {**os.environ, "OPENCODE_CONFIG": str(CONFIG), "OPENCODE_CONFIG_CONTENT": json.dumps(unattended)}
    # A private server, so these settings apply: OpenCode's shared background
    # service keeps the settings it started with. --archived keeps test runs
    # out of the session list.
    command = [shutil.which("opencode"), "run", "--standalone", "--archived", "--format", "json", "-m", model]
    log = folder.with_suffix(".jsonl")
    with log.open("w", encoding="utf-8") as out, folder.with_suffix(".err").open("w") as err:
        process = subprocess.Popen(command, cwd=folder, env=env, stdout=out, stderr=err, stdin=subprocess.PIPE)
        process.stdin.write((task / "prompt.md").read_bytes())
        process.stdin.close()
        try:
            process.wait(minutes * 60)
            ended = f"exit {process.returncode}"
        except subprocess.TimeoutExpired:
            stop(process)
            ended = "out of time"
    tools = failed = output = peak = 0
    for line in log.read_text("utf-8").splitlines():
        event = json.loads(line)
        part = event.get("part", {})
        if event["type"] == "tool_use":
            tools += 1
            failed += part["state"]["status"] == "error"
        elif event["type"] == "step_finish":
            used = part["tokens"]
            output += used["output"] + used.get("reasoning", 0)
            peak = max(peak, used["input"] + used["cache"]["read"] + used["output"])
        elif event["type"] == "error":
            ended += f", error: {json.dumps(event.get('error'))[:200]}"
    return f"{tools} tool calls ({failed} failed), {output} tokens written, {peak} peak context, {ended}"


def stop(process):
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(process.pid)], capture_output=True)
    process.kill()
    process.wait()


def self_test(tasks, root):
    """The untouched project must fail the hidden tests and the reference must pass."""
    good = True
    for task in tasks:
        for solved in (False, True):
            folder = root / f"{task.name}-{'reference' if solved else 'untouched'}"
            prepare(task, folder, solved)
            passed, total, output = grade(task, folder)
            fine = (passed == total) == solved
            good &= fine
            print(f"{'ok ' if fine else 'BAD'} {folder.name}: {passed}/{total}")
            if not fine:
                print(output)
    return good


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("-m", "--model", default=json.loads(CONFIG.read_text("utf-8"))["model"])
    parser.add_argument("-t", "--task", action="append", help="task number, e.g. 2 (repeatable)")
    parser.add_argument("--minutes", type=float, default=20, help="time limit per task")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()

    tasks = sorted(t for t in (HERE / "tasks").iterdir() if not args.task or t.name.split("-")[0] in args.task)
    label = "self-test" if args.self_test else args.model.split("/")[-1]
    root = Path(tempfile.gettempdir()) / "opencode-e2e" / f"{datetime.now():%Y%m%d-%H%M%S}-{label}"
    if args.self_test:
        return 0 if self_test(tasks, root) else 1

    solved = 0
    for task in tasks:
        folder = root / task.name
        prepare(task, folder)
        start = time.monotonic()
        summary = solve(task, folder, args.model, args.minutes)
        seconds = time.monotonic() - start
        passed, total, output = grade(task, folder)
        folder.with_suffix(".grade.txt").write_text(output, encoding="utf-8")
        solved += passed == total
        print(f"{'PASS' if passed == total else 'FAIL'} {task.name}: {passed}/{total} hidden tests, {seconds:.0f}s, {summary}", flush=True)
    print(f"\n{solved}/{len(tasks)} tasks solved by {args.model}. Work is in {root}")
    return 0 if solved == len(tasks) else 1


if __name__ == "__main__":
    sys.exit(main())
