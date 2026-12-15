# Templates

Copy what you need into your own project. These files make Claude Code, Codex, Cursor, Copilot and Gemini hand bulk, well-specified work to the free local OpenCode agent and keep judgment and review for themselves: fewer paid tokens, and a second agent working in parallel.

The folder mirrors a project root: each file goes to the same path in your project. Nothing points back to this repo.

## Pick one per tool

| Tool                          | Copy into your project                                                 | Why                                                                                                                             |
| ----------------------------- | ---------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------- |
| Claude Code                   | `.claude/skills/delegate-local/` (the folder, `delegate.py` included)   | Only its one-line description loads each session. It runs `delegate.py` in the background and is notified at the end, so waiting costs no tokens. For every project, copy it to `~/.claude/skills/` instead. |
| Codex, Cursor, Gemini, others | `scripts/delegate.py` and `scripts/mcp_server.py`, then the [MCP setup](mcp/README.md) | No instruction file needed. Waiting means polling `delegate_status`, a small turn about every 50 seconds.                       |
| A tool with neither           | `scripts/delegate.py` and the tool's instruction file (below)           | Loaded in full every session, about 370 tokens                                                                                  |

| Instruction file                  | Read by                                |
| --------------------------------- | -------------------------------------- |
| `AGENTS.md`                       | Codex, Zed, Aider, OpenCode and others |
| `CLAUDE.md`                       | Claude Code (the skill is cheaper)     |
| `GEMINI.md`                       | Gemini CLI                             |
| `.cursor/rules/opencode.mdc`      | Cursor                                 |
| `.github/copilot-instructions.md` | GitHub Copilot                         |
| `.claude/commands/qwen.md`        | Claude Code, as a `/qwen …` command    |

If your project already has one of these files, paste the brief in as a section instead of overwriting. Don't stack routes for one tool: the skill plus `CLAUDE.md`, or the skill plus the MCP server in Claude Code, only adds tokens.

## What each part does

- **`scripts/delegate.py`** runs one task: it checks the model server, makes a Git worktree on branch `qwen/<name>`, runs OpenCode there with a time limit, then copies in your acceptance tests, runs your test command, removes the tests again and prints a short report. `--retry` runs again and sends the agent its failure. It never commits or pushes. One file, standard library only.
- **`scripts/mcp_server.py`** offers the same as three MCP tools. It needs `delegate.py` next to it.
- **The skill** carries its own copy of `delegate.py`, so its folder works on its own.
- **`core-brief.md`** is the source of the text in the instruction files. If you change it, copy the change into them; if you change `scripts/delegate.py`, copy it into the skill folder.

## Needs

- The local model server from this repo, running (`docker compose --env-file models/qwen4.env up -d --wait`). Set `DELEGATE_SERVER` if it isn't on `localhost:8000`.
- `opencode` on the PATH, set up to use that model (this repo's README).
- Git and Python 3.

The full method and its evidence are in [GUIDE.md](../GUIDE.md), section 4.

## Status

- `delegate.py`: **Tested** on the local model. A bug fix passed; a failing run was retried; a run in Claude Code's background passed.
- `mcp_server.py`: **Tested** over the protocol (start, status, retry, one job at a time), not yet inside a client.
- Instruction files and the skill: **Supported**. No tool has been checked loading them yet.
