"""Hand one task to the local OpenCode agent, then check its work with tests it never saw.

    python scripts/delegate.py task.md --test "python -m pytest -q"
    python scripts/delegate.py task.md --test "npm test" --tests acceptance/ --repo ../myproj
    python scripts/delegate.py task.md --test "..." --retry      # again, same worktree, with the last failure

Steps: check the model server, make a Git worktree next to the repo (branch qwen/<name>),
run OpenCode there with a time limit, copy in the acceptance tests, run the test command,
remove the copied tests again, and print a short report. It never commits, merges or pushes.

Exit codes: 0 tests pass, 1 tests fail, 2 OpenCode or setup error, 3 model server down.

Standalone, standard library only: copy this one file into any project. Needs git, opencode on
the PATH, and the local model server (set DELEGATE_SERVER if it isn't localhost:8000).
From https://github.com/hlop3z/opencode-notes (templates/).
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

SERVER = os.environ.get("DELEGATE_SERVER", "http://localhost:8000/v1/models")


def stop(process):
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(process.pid)], capture_output=True)
    process.kill()
    process.wait()


def summarize(log, ended):
    """One line on what OpenCode did, from its JSON event log."""
    tools = failed = output = peak = 0
    for line in log.read_text("utf-8").splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        part = event.get("part", {})
        if event.get("type") == "tool_use":
            tools += 1
            failed += part.get("state", {}).get("status") == "error"
        elif event.get("type") == "step_finish":
            used = part.get("tokens", {})
            output += used.get("output", 0) + used.get("reasoning", 0)
            peak = max(peak, used.get("input", 0) + used.get("cache", {}).get("read", 0) + used.get("output", 0))
        elif event.get("type") == "error":
            ended += f", error: {json.dumps(event.get('error'))[:200]}"
    return f"{tools} tool calls ({failed} failed), {output} tokens written, {peak} peak context, {ended}"


def git(*args, cwd):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)


def server_up():
    try:
        with urllib.request.urlopen(SERVER, timeout=5) as reply:
            return reply.status == 200
    except OSError:
        return False


def worktree_for(repo, name):
    """Return the worktree folder, creating it on first use."""
    top = Path(git("rev-parse", "--show-toplevel", cwd=repo).stdout.strip())
    folder = top.parent / f"{top.name}-qwen-{name}"
    if not folder.exists():
        made = git("worktree", "add", str(folder), "-b", f"qwen/{name}", cwd=top)
        if made.returncode:
            sys.exit(f"git worktree add failed:\n{made.stderr}")
    return folder


def run_opencode(folder, prompt, minutes):
    """Run OpenCode in the folder. Returns (log path, summary line)."""
    # Unattended: refuse access outside the worktree instead of asking a question nobody answers.
    unattended = {"permissions": [{"action": "external_directory", "resource": "*", "effect": "deny"}]}
    # Uses your normal OpenCode setup (OPENCODE_CONFIG or the global config), which must point at the local model.
    env = {**os.environ, "OPENCODE_CONFIG_CONTENT": json.dumps(unattended)}
    command = [shutil.which("opencode"), "run", "--standalone", "--archived", "--format", "json"]
    log = folder.parent / f"{folder.name}.jsonl"
    with log.open("w", encoding="utf-8") as out, log.with_suffix(".err").open("w") as err:
        process = subprocess.Popen(command, cwd=folder, env=env, stdout=out, stderr=err, stdin=subprocess.PIPE)
        process.stdin.write(prompt.encode("utf-8"))
        process.stdin.close()
        try:
            process.wait(minutes * 60)
            ended = f"exit {process.returncode}"
        except subprocess.TimeoutExpired:
            stop(process)
            ended = "out of time"
    return log, summarize(log, ended)


def run_tests(folder, command, tests, minutes):
    """Copy in the acceptance tests, run the command, remove the copies. Returns (passed, output)."""
    copied = []
    if tests:
        sources = [tests] if tests.is_file() else sorted(p for p in tests.rglob("*") if p.is_file())
        targets = [folder / (s.name if tests.is_file() else s.relative_to(tests.parent)) for s in sources]
        clash = [t for t in targets if t.exists()] + ([folder / tests.name] if tests.is_dir() and (folder / tests.name).exists() else [])
        if clash:
            return False, f"{clash[0]} already exists in the worktree; the agent may have seen or written it. Not run."
    try:
        for source, target in (zip(sources, targets) if tests else []):
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
            copied.append(target)
        done = subprocess.run(command, shell=True, cwd=folder, capture_output=True, text=True,
                              timeout=minutes * 60)
        passed, output = done.returncode == 0, done.stdout + done.stderr
    except subprocess.TimeoutExpired:
        passed, output = False, "test command timed out"
    finally:
        for target in copied:
            target.unlink(missing_ok=True)
        if tests and tests.is_dir():
            shutil.rmtree(folder / tests.name, ignore_errors=True)
    return passed, output


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("task", type=Path, help="task file: goal, rules, test command, what not to touch")
    parser.add_argument("--test", required=True, help="command that decides pass or fail, run in the worktree")
    parser.add_argument("--tests", type=Path, help="acceptance test file or folder, copied in only after the agent finishes")
    parser.add_argument("--repo", type=Path, default=Path.cwd(), help="Git repo to work on (default: here)")
    parser.add_argument("--name", help="worktree and branch name (default: the task file's name)")
    parser.add_argument("--minutes", type=float, default=30, help="time limit for the agent (default 30)")
    parser.add_argument("--retry", action="store_true", help="run again in the same worktree, sending the last failure")
    parser.add_argument("--lines", type=int, default=40, help="lines of test output to show (default 40)")
    args = parser.parse_args()

    if not server_up():
        print(f"Model server down: {SERVER} did not answer. Start it with "
              "`docker compose --env-file models/qwen4.env up -d --wait` in your opencode-notes clone.")
        return 3
    if not shutil.which("opencode"):
        print("opencode is not on the PATH.")
        return 2

    task = args.task.read_text("utf-8")
    folder = worktree_for(args.repo.resolve(), args.name or args.task.stem)
    failure = folder.parent / f"{folder.name}.failure.txt"
    prompt = task
    if args.retry:
        if not failure.exists():
            print(f"Nothing to retry: no {failure.name}.")
            return 2
        prompt += ("\n\n# Your previous attempt failed\n\nThe work so far is already in this folder. "
                   "These are the acceptance test results. Fix the cause, not the tests:\n\n"
                   + failure.read_text("utf-8"))

    log, summary = run_opencode(folder, prompt, args.minutes)
    passed, output = run_tests(folder, args.test, args.tests.resolve() if args.tests else None, 10)
    tail = "\n".join(output.strip().splitlines()[-args.lines:])
    if passed:
        failure.unlink(missing_ok=True)
    else:
        failure.write_text(tail, encoding="utf-8")

    changed = git("diff", "--stat", "HEAD", cwd=folder).stdout.strip()
    untracked = [p for p in git("ls-files", "--others", "--exclude-standard", cwd=folder).stdout.split()
                 if "__pycache__" not in p and not p.endswith(".pyc")]
    print(f"{'PASS' if passed else 'FAIL'}: {args.test}")
    print(f"Agent: {summary}")
    print(f"Worktree: {folder} (branch qwen/{args.name or args.task.stem})")
    print(f"Changed:\n{changed or '(no tracked changes)'}")
    if untracked:
        print("New files: " + ", ".join(untracked))
    if not passed:
        print(f"\nTest output (last {args.lines} lines):\n{tail}")
        print("\nNext: fix it yourself in the worktree, or run again with --retry.")
    print(f"\nFull agent log: {log}")
    print("Review the diff before merging. Nothing was committed.")
    return 0 if passed else (2 if "error" in summary or "out of time" in summary else 1)


if __name__ == "__main__":
    sys.exit(main())
