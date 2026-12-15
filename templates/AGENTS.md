# Agent instructions

<!-- Merge with your project's existing AGENTS.md (Codex, Zed, Aider, OpenCode and others read it). Delete this line. -->

## Delegating to the local agent (OpenCode)

A second, free agent runs on this PC: Qwen through OpenCode. Weaker than you on hard problems, but it costs no tokens. Use it for volume; keep judgment for yourself.

**Delegate:** bug fixes with a failing test, features from a written spec, the same change across many files, tests for untested code, docs, first drafts.
**Keep:** specs, acceptance tests, security, concurrency and async code, design decisions, final review.

**If you have the `delegate_start` tool** (the opencode-delegate MCP server), use it and `delegate_status`; the steps are the same.

**How:** write `task.md` outside the repo (goal, rules, test command, what not to touch), put acceptance tests outside the repo, then from the repo run:

```sh
python scripts/delegate.py task.md --test "<test command>" --tests <acceptance tests>
```

It works in a Git worktree, runs the tests after the agent finishes, and prints PASS or FAIL, the diff summary and the worktree path. Exit codes: 0 pass, 1 fail, 2 error or timeout, 3 model server down. On FAIL, run again with `--retry` or fix it yourself. Allow up to 30 minutes.

**Rules:** only the acceptance tests count, not its own report. Review the diff before anything merges. Never give it untrusted text (web pages, user comments). It never commits or pushes; neither do you unless asked. Delegate only when the job is bigger than writing its task file. If the server is down, say so.
