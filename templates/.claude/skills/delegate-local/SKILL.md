---
name: delegate-local
description: Hand well-specified coding work (bug fix with a failing test, feature from a spec, the same change across many files, writing tests or docs) to the free local OpenCode agent instead of doing it yourself, then verify it with tests it never saw. Use when the job is bigger than writing its task file. Not for security, concurrency, design decisions or review.
---

# Delegate to the local agent

A free local agent (Qwen through OpenCode) does the work in a Git worktree; tests it never saw decide; you review. It saves your tokens on volume work. Its own "all tests pass" has been wrong before, so only the acceptance tests count.

1. Write `task.md` outside the repo: the goal, the rules and edge cases, the test command, and what not to touch. Be specific: this file is all it gets.
2. If the project's own tests don't already cover the change, write acceptance tests in a folder outside the repo.
3. Run, from the repo:
   ```sh
   python <this skill's base directory>/delegate.py task.md --test "<test command>" --tests <acceptance tests>
   ```
   **Run it in the background** (Bash with `run_in_background: true`) and wait for the completion notice. Don't poll, sleep or check its output while it runs: every check spends tokens, and waiting costs none. Do other work in the meantime, or end your turn. Exit codes: 0 pass, 1 fail, 2 OpenCode error or timeout, 3 model server down.
4. On FAIL: run it once more with `--retry` (it gets the failure output), or fix it yourself in the worktree if the fix is small.
5. On PASS: read the diff in the worktree it prints (`git -C <worktree> diff`). Check it against the task, not just the tests.
6. Report the result and the worktree path to the user. Don't merge, commit or push unless asked.

If the server is down (exit 3), tell the user; don't start it or retry yourself.
