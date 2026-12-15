---
description: Hand a task to the local OpenCode agent, then verify its work
argument-hint: <task description>
---

Hand this task to the local OpenCode agent: $ARGUMENTS

1. Write `task.md` outside the repo: goal, rules and edge cases, test command, what not to touch.
2. If existing tests don't cover the change, write acceptance tests in a folder outside the repo.
3. From the repo, run `python scripts/delegate.py task.md --test "<test command>" --tests <tests>` (up to 30 minutes).
4. On FAIL, run it once more with `--retry`, then fix it yourself if it still fails.
5. Show me the result, the worktree path and the diff. Don't merge, push or commit.
