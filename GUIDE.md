# Guide: getting the most out of this setup

This repo runs Qwen4 35B A3B on your own GPU and gives it to OpenCode as a coding agent. This guide covers what you can do with that, through OpenCode first, then together with Claude, then on its own.

Checked on 2026-12-14 with OpenCode 2.5.1, llama.cpp build 13258, Claude Code 2.1.347, Windows 11 and an RTX 4090.

Every feature has a label:

| Label          | Meaning                                                        |
| -------------- | -------------------------------------------------------------- |
| **Tested**     | Run on this PC with this setup, and it worked                  |
| **Supported**  | Documented for the installed versions, but not run here        |
| **Needs work** | Needs a config change, a script or code that doesn't exist yet |

## Contents

1. [What you have](#1-what-you-have)
2. [OpenCode as the main way in](#2-opencode-as-the-main-way-in)
3. [What it's good for](#3-what-its-good-for)
4. [Working with Claude](#4-working-with-claude)
5. [Other tools](#5-other-tools)
6. [Without OpenCode](#6-without-opencode)
7. [Ideas worth trying](#7-ideas-worth-trying)
8. [Recipes](#8-recipes)
9. [Rules of thumb and pitfalls](#9-rules-of-thumb-and-pitfalls)

---

## 1. What you have

| Part                                           | What it gives you                                                                                                                                                                  |
| ---------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Model server (`docker-compose.yml`, `models/`) | Qwen4 on `http://localhost:8000`, about 110 to 130 tokens/s, 128K context, one request at a time. Speaks the OpenAI and Anthropic APIs. Text only.                                 |
| `opencode.json`                                | Makes Qwen OpenCode's default model, with its limits, sampling and thinking settings. Hides duplicate tools, denies skills, asks before leaving the project, turns on `todowrite`. |
| `coder.md`                                     | Qwen's working method: read everything, list the rules, write early, test against the rules, never claim untested success.                                                         |
| `e2e/`                                         | Four real tasks with hidden tests. Shows in about 35 minutes whether a change to the model, settings or OpenCode made things better or worse.                                      |
| `FINDINGS.md`                                  | Every result, fix and dead end so far.                                                                                                                                             |
| `checks.md`                                    | The validation commands and what counts as a pass.                                                                                                                                 |

What the tests show (`FINDINGS.md`):

- **Reliable:** fixing bugs (billing 4 of 4 runs), large repetitive changes across many files (migration 4 of 4), building from a written spec (language 3 of 4).
- **Weaker:** concurrent and async code (job runner 2 of 4).
- **Always:** it sometimes reports work as finished when bugs remain, even with its own tests passing. A check it didn't write must decide.
- **Best run:** 4 of 4 tasks in 33 minutes on OpenCode 2.5.1. That was one run.

Everything stays on this PC unless a tool reaches out: `fetch`, `context7`, `playwright` and web search use the internet. Signed out, OpenCode 2 shows no cloud models, so `opencode models` lists only `local/qwen4-35b`.

---

## 2. OpenCode as the main way in

### 2.1 Start of day

```sh
docker compose --env-file models/qwen4.env up -d --wait   # about 30 s once downloaded
opencode                                                  # in any project
```

`OPENCODE_CONFIG` points every project at this repo's `opencode.json` (set once with `setx`, see the README). OpenCode 2 runs a shared background service that reads that variable only when it starts, so run `opencode service restart` after changing it. After editing `opencode.json`, `opencode reload` reloads the settings without a restart.

Close Chrome and anything else that uses the GPU first: the model takes about 23 of the 24 GB of GPU memory.

### 2.2 The terminal UI **Supported**

From the OpenCode 2 docs. The leader key is Ctrl+X.

| Do this                                | To                                                           |
| -------------------------------------- | ------------------------------------------------------------ |
| `@src/file.py` or `@src/file.py#20-45` | Attach a file or a line range                                |
| `!git status`                          | Run a shell command; the output stays in the session         |
| Enter while it works                   | Steer the running task                                       |
| Ctrl+X, then Enter                     | Queue a prompt for after the current one                     |
| `/undo`, `/redo`                       | Revert the last prompt and its file changes, or restore them |
| `/btw why did step 2 fail?`            | Ask a side question that doesn't enter the conversation      |
| Shift+Tab or `/agents`                 | Switch agent, for example to `plan`, which can't edit files  |
| `/sessions`, Ctrl+O                    | Return to earlier sessions and projects                      |
| Ctrl+Tab                               | Move between session tabs                                    |
| `/automation`                          | Manage scheduled jobs (section 2.9)                          |

Undo and redo need the project to be a Git repository.

### 2.3 Scripted runs **Tested**

`opencode run` sends one prompt without the UI. This is how scripts, schedulers and Claude hand work to Qwen.

```sh
opencode run --standalone --archived --format json "Fix the failing test in tests/test_cart.py"
```

| Flag                            | Why                                                                                                                                         |
| ------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------- |
| `--standalone`                  | A private server for this run, so environment settings such as `OPENCODE_CONFIG_CONTENT` apply. The shared service would ignore them.       |
| `--archived`                    | Keeps scripted sessions out of your session list. They still exist in `opencode session list`.                                              |
| `--format json`                 | One JSON event per line: `step_start`, `tool_use`, `text`, `step_finish` (with token counts), `error`. `e2e/run.py` shows how to read them. |
| `--agent reviewer`              | Use a specific agent and its permissions (tested, section 2.4).                                                                             |
| `--file a.py --file b.py`       | Attach files. **Supported**                                                                                                                 |
| `--continue`, `--session ses_…` | Continue a conversation, for example after a review. **Supported**                                                                          |
| `--worktree`                    | Work in a new Git worktree so your checkout stays untouched (tested, section 2.10).                                                         |

The message can also come from standard input: `cat task.md | opencode run …` (this is what `e2e/run.py` does).

Things to know:

- **Slash commands don't work in `run`.** The message is sent as plain text. Use `--agent` and write the prompt out, or use the command in the UI.
- **Nobody answers questions in a scripted run.** Turn every `ask` into `deny` for the run, so the model gets an error and carries on:
  ```sh
  OPENCODE_CONFIG_CONTENT='{"permissions":[{"action":"external_directory","resource":"*","effect":"deny"}]}' \
    opencode run --standalone …
  ```
- **Use a time limit.** Once in testing a run hung before reaching the model and never recovered. `e2e/run.py` stops a task after 30 minutes; in a shell, use `timeout 1800 opencode run …`.
- **Git Bash rewrites arguments that start with `/`** into Windows paths, so `/review` becomes `C:/Program Files/Git/review`. Set `MSYS_NO_PATHCONV=1`, or use PowerShell.

### 2.4 Agents **Tested**

An agent is a named prompt plus permissions, and optionally its own model. Put it in `.opencode/agents/<name>.md` in a project, or in `~/.config/opencode/agents/` for every project.

A reviewer that reads and runs `git diff` but can't edit or run anything else (tested: its `python` call was refused and it still found the planted bug):

```markdown
---
description: Reviews changes for bugs without editing anything
mode: all
permissions:
  - { action: edit, resource: "*", effect: deny }
  - { action: shell, resource: "*", effect: deny }
  - { action: shell, resource: "git diff *", effect: allow }
  - { action: shell, resource: "git log *", effect: allow }
---

Review code. Report real bugs first, each with file, line and a failing example. Don't edit files.
```

- `mode: primary` shows it in the agent switcher, `subagent` makes it callable by other agents only, `all` allows both.
- The last matching permission rule wins, so put broad rules first.
- `steps: 20` caps how many model turns it takes before it must summarise. **Supported**
- `model: provider/model` gives one agent a different model, such as Claude (section 4.4).

Built-in agents: `build` (default, uses `coder.md`), `plan` (no edits), and the subagents `explore` (read-only search) and `general`.

**Subagents** **Tested**: ask for one by name, "Use the explore subagent to find…". It runs in the background in its own context and reports back, which keeps the main conversation small. That matters with a 128K window. By default a subagent can't start another one.

### 2.5 Commands **Supported**

A command is a saved prompt for the UI. Put it in `.opencode/commands/<name>.md`:

```markdown
---
description: Review uncommitted changes
agent: reviewer
---

Review this diff. $ARGUMENTS

!`git diff`
```

`/review-diff focus on error handling` then runs it. `` !`…` `` inserts a command's output before the prompt is sent, `$ARGUMENTS`, `$1`, `$2` take arguments, and `subagent: true` runs it in the background. The `!` blocks run outside the permission system, so only use commands you trust.

### 2.6 Project instructions

OpenCode reads `AGENTS.md` in the project and its parent folders. Where a folder has none, it reads `CLAUDE.md` instead. So a project that already has a `CLAUDE.md` gives Qwen the same project rules Claude gets.

Good things to put there for Qwen: the exact test command, what "done" means, files it must never touch, and traps a newcomer would fall into. Keep it short; it is sent with every request. OpenCode notices edits to it during a session.

### 2.7 Permissions for unattended work

`opencode.json` uses V2's ordered list. Useful additions per project:

```jsonc
{
  "permissions": [
    { "action": "shell", "resource": "git push *", "effect": "deny" },
    { "action": "shell", "resource": "git commit *", "effect": "ask" },
    { "action": "edit", "resource": "state/*", "effect": "deny" },
    { "action": "read", "resource": "*.env", "effect": "deny" },
  ],
}
```

For example, in a project that keeps a ledger of what it has published, a rule like the third one keeps an agent out of `state/ledger.json`. Denying `git push` everywhere is a sensible default for a local model.

### 2.8 Context: the main limit

OpenCode sees a 126,976-token window (the server has 131,072). OpenCode 2 sends about 5,500 tokens of instructions and tools before any work. The longest test task peaked at 106K.

- Keep one task per session. `/new` is cheap.
- Hand searches to the `explore` subagent instead of reading many files into the main session.
- Attach line ranges, not whole files: `@big.py#100-180`.
- When it does fill up, OpenCode summarises older history automatically (`compaction`). To keep more recent detail, raise `compaction.keep.tokens` (default 15,000). **Supported**
- Don't raise `limit.context` in `opencode.json` above the server's context: the server would refuse the request.

### 2.9 Scheduled jobs (automations) **Tested**

OpenCode 2 can run jobs on its own: a prompt, a script or a shell command, once, on an interval, on a cron, or when a tool server sends an event. They run in the background service, with this project's model.

Ask for one in plain words, or use `/automation` in the UI:

```text
Every weekday at 8:00, run the tests and write a summary of any failures to reports/tests.md.
```

Tested: Qwen created a one-off shell job, and it ran on time (`automation-ok`, exit 0). Manage them with `/automation`, or from a script:

```sh
MSYS_NO_PATHCONV=1 opencode api GET /api/experimental/automation
```

Limits: jobs run only while the background service is running (`opencode service status`). A shell job needs a session, so create jobs from inside OpenCode, not with a bare API call. The API is marked experimental.

### 2.10 Worktrees **Tested**

`opencode run --worktree "…"` makes a Git worktree and works there, so your checkout is untouched. Tested: the edit landed only in the worktree.

It goes under `~/.local/share/opencode/worktree/<id>/<name>` on a detached HEAD, and the name you pass may not be used. To merge the result, find it with `git worktree list`, then commit and merge from there. Remove it afterwards with `git worktree remove`.

For work you plan to merge, a worktree you create yourself is easier to follow:

```sh
git worktree add ../myproj-qwen -b qwen/fix-cart
cd ../myproj-qwen && opencode run --standalone "Fix the cart total bug"
```

### 2.11 Tool servers (MCP) **Tested**

Seven servers connect from `~/.opencode/opencode.json`. In OpenCode 2 they sit behind one `execute` tool ("Code Mode"): the model searches for a tool, then calls it from a short script. That keeps about 50 tool definitions out of every request.

| Server                | Good for                                                            | Reaches the internet     |
| --------------------- | ------------------------------------------------------------------- | ------------------------ |
| `context7`            | Current library docs, so Qwen doesn't rely on old training data     | Yes                      |
| `fetch`               | Reading one web page                                                | Yes                      |
| `playwright`          | Driving a browser: test a web UI, take screenshots                  | Yes, if pages are remote |
| `git`                 | Git operations as tools                                             | No                       |
| `memory`              | A small knowledge graph that lasts across sessions                  | No                       |
| `sequential-thinking` | Step-by-step reasoning scaffold                                     | No                       |
| `filesystem`          | Nothing: duplicates OpenCode's own tools, denied in `opencode.json` | No                       |

Add a server with `opencode mcp add <name> -- <command>`. Check them with `opencode mcp list`, without `--standalone`, which can say "No MCP servers configured" before servers have connected.

### 2.12 Checking what's going on

| Command                     | Shows                                                |
| --------------------------- | ---------------------------------------------------- |
| `opencode debug config`     | Every config file loaded, in order of precedence     |
| `opencode debug agents`     | Each agent's prompt and final permissions            |
| `opencode mcp list`         | Tool server status                                   |
| `opencode service status`   | The background service address (Windows: port 28894) |
| `opencode stats`            | Usage over time                                      |
| `curl localhost:8000/slots` | Whether the model is busy right now                  |
| `opencode debug paths log`  | Where the logs are                                   |

---

## 3. What it's good for

### Proven by the tests

| Kind of work                      | Evidence                                                   | How to ask                                                                |
| --------------------------------- | ---------------------------------------------------------- | ------------------------------------------------------------------------- |
| Bug fixing                        | 4 of 4 runs                                                | Give the failing behaviour and the test command                           |
| Building from a spec              | 3 of 4 runs; its parser was 688 lines against Claude's 247 | Put the spec in a file; tell it to write tests per rule                   |
| Changes across many similar files | 4 of 4 runs, 40 modules with traps                         | Say "look at every file first: they differ" (already in `coder.md`)       |
| Async, concurrency, cancellation  | 2 of 4 runs                                                | Use it for a first draft, then review closely or write the tests yourself |

### Everyday development

- Writing tests for untested code, then running them.
- Explaining a code base you haven't read: "Use the explore subagent to map how uploads work."
- Mechanical refactors: renames, API migrations, type hints, docstrings.
- Updating `README`s and docs after a change.
- Reading logs or stack traces and finding the cause.
- Review of your own diff with the reviewer agent before you commit.

### Semi-autonomous

- Overnight jobs (automations): run the tests, summarise failures, draft fixes in a worktree for you to review in the morning.
- Batch work: one `opencode run` per file or folder from a loop, each in its own session, so one bad result doesn't spoil the rest.

### Research and analysis

- Library questions with `context7`, which returns current docs instead of the model's memory.
- Reading one page with `fetch`. General web search needs an API key or Claude Agent (section 4.4).
- Data work in Python: Qwen writes and runs the analysis script, so the numbers come from code, not from the model.

### Fitting it to your own projects

| Situation                                  | Where Qwen fits                                                                                         | Status                                                  |
| ------------------------------------------ | ------------------------------------------------------------------------------------------------------- | ------------------------------------------------------- |
| A tool that publishes or uploads           | Qwen drafts text and classifies items; your own script, not the model, does the publishing              | **Needs work**: prompts and a check step                |
| A pipeline with a pluggable model call     | If it accepts any `complete(prompt, schema)` function, point one at `localhost:8000` with `json_schema` | **Needs work**: a small adapter                         |
| A scheduler                                | Can run `opencode run` on a timer, if you want those jobs in its history                                | **Supported** (shell tasks); OpenCode automations too   |
| Another local server on port 8000          | Run one of them on another port (`PORT=8001` for the model, plus `baseURL` in `opencode.json`)          | Conflict to avoid                                       |
| GPU-heavy work (image, video, audio) | Competes for the GPU. Stop the model first: `docker compose --env-file models/qwen4.env down`           | Conflict to avoid                                       |

---

## 4. Working with Claude

### 4.1 Who does what

| Claude                                   | Qwen through OpenCode             |
| ---------------------------------------- | --------------------------------- |
| Deciding what to build, writing the spec | Doing the work the spec describes |
| Writing the tests that decide "done"     | Making those tests pass           |
| Concurrency, security, anything subtle   | Bug fixes, features, bulk changes |
| Reviewing the result                     | Long, repetitive or private work  |
| Uses your Claude plan                    | Free to run, stays on this PC     |

Rule: the side that does the work doesn't judge it. Qwen's own "all tests pass" has been wrong several times (`FINDINGS.md`).

### 4.2 Claude hands work to Qwen **Tested** (the mechanics)

This is `e2e/run.py` applied to real work: Claude prepares, Qwen works, a check Qwen didn't write decides, Claude reviews.

1. Claude writes the task to a file: the goal, the rules, the test command, and what not to touch.
2. Claude writes acceptance tests and keeps them out of Qwen's folder, as `e2e` does with `hidden/`.
3. Claude makes a worktree and runs Qwen there:
   ```sh
   git worktree add ../proj-qwen -b qwen/task
   cd ../proj-qwen
   OPENCODE_CONFIG_CONTENT='{"permissions":[{"action":"external_directory","resource":"*","effect":"deny"}]}' \
     timeout 1800 opencode run --standalone --archived --format json < task.md > ../qwen-run.jsonl
   ```
4. Claude copies in the acceptance tests and runs them.
5. On failure, Claude sends the failing output back with `opencode run --continue …`, or fixes it itself.
6. Claude reviews the diff, then you merge.

[`templates/scripts/delegate.py`](templates/scripts/delegate.py), copied into the project's `scripts/`, does steps 3 to 5 in one command and prints a short report (**Tested**):

```sh
python scripts/delegate.py task.md --test "python -m pytest -q" --tests ../acceptance/
python scripts/delegate.py task.md --test "python -m pytest -q" --tests ../acceptance/ --retry   # again, with the failure
```

`templates/scripts/mcp_server.py` offers the same as tools (`delegate_start`, `delegate_status`, `delegate_retry`) to any MCP client: Claude Code, Codex, Cursor, Gemini CLI, Zed. Setup for each is in [templates/mcp/](templates/mcp/README.md).

To make this automatic, copy the matching file from [templates/](templates/README.md) into a project (`CLAUDE.md`, `AGENTS.md` and others), or the `/qwen` command. They tell Claude Code, Codex, Cursor, Copilot and Gemini when and how to delegate. The worktree keeps your checkout safe while Qwen works.

### 4.3 Claude Code on the local model **Tested** (small task)

llama.cpp also speaks Anthropic's API, so Claude Code itself can run on Qwen. Tested: it fixed a planted bug and checked it in 5 seconds; nothing went to Anthropic.

```sh
ANTHROPIC_BASE_URL=http://localhost:8000 \
ANTHROPIC_API_KEY=local-not-used \
ANTHROPIC_MODEL=qwen4-35b \
ANTHROPIC_SMALL_FAST_MODEL=qwen4-35b \
CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1 \
claude --bare --autocompact 110000 -p "Fix the bug in m.py and check it"
```

- `--bare` skips your plugins, hooks and `CLAUDE.md`, which keeps the prompt small, and makes Claude Code use `ANTHROPIC_API_KEY` instead of your Claude login. Without `--bare` it wasn't tested.
- Claude Code doesn't know this model and assumes a 1M-token window. Without `--autocompact`, it would not compact before the server's 131K limit. The value 110000 is untested.
- It warns `unrecognized_model` and prints a cost estimate. Nothing is billed.
- Claude Code's prompts are written for Claude. For coding with Qwen, OpenCode is the tested, tuned route; use this when you want Claude Code's own features offline.

### 4.4 Claude inside OpenCode (Claude Agent) **Supported**

OpenCode 2 can use Claude through your Claude Code login: Claude answers, OpenCode supplies the tools and permissions, and a subscription login shows no extra cost. You can mix models in one session, or give each agent its own model.

Connect once (needs Claude Code 2.1.248 or later; you have 2.1.347):

```sh
opencode auth login claude-agent
opencode models | grep claude-agent
```

Then, for example, Qwen builds and Claude reviews:

```markdown
---
description: Careful reviewer for subtle bugs, concurrency and security
mode: subagent
model: claude-agent/opus
permissions:
  - { action: edit, resource: "*", effect: deny }
---

Review the change. Report real bugs first, with a failing example for each.
```

Ask the `build` agent (Qwen) to "use the claude-review subagent on your change before you finish". Use a model ID that `opencode models` lists under `claude-agent/`. The connection also offers Claude's web search to every model (`"websearch": {"provider": "claude-agent"}`), billed to your Claude plan.

Not run here, because connecting would use your Claude plan.

### 4.5 Claude calls the model API directly **Tested**

For bulk text work, with no agent needed, Claude Code can write a script that sends each item to `localhost:8000` and forces the answer into a JSON schema (section 6). Good for classifying 1,000 records, drafting descriptions, or extracting fields from logs. Claude designs the prompt, the schema and the check; Qwen does the volume.

### 4.6 Shared ground

- **Instructions:** OpenCode reads `CLAUDE.md` where there's no `AGENTS.md`, so one file briefs both.
- **Hand-offs:** a `handoff.md` like this repo's lets either agent pick up the other's work.
- **Same repo, separate worktrees:** each agent edits its own, and Git merges.

### 4.7 Don't

- Don't trust Qwen's report of success. Run a check it didn't write.
- Don't give Qwen tools while it reads untrusted text, such as user comments or web pages. Send that text through the plain API (section 6), where it can't act.
- Don't let it push, publish or upload. Keep those in your own scripts.

---

## 5. Other tools

Only connections that add something:

| Tool                                                            | What it adds                                                                                   | Status                                                  |
| --------------------------------------------------------------- | ---------------------------------------------------------------------------------------------- | ------------------------------------------------------- |
| Claude Code                                                     | Planning, review, hard problems; can also run on Qwen                                          | **Tested** (section 4)                                  |
| llama.cpp web chat                                              | A plain chat page at `http://localhost:8000` for quick questions, no agent                     | **Tested** (page loads)                                 |
| OpenCode web and phone                                          | `opencode pair` prints a link and QR code to steer sessions from a browser or the OpenCode app | **Supported**                                           |
| Zed and other ACP editors                                       | Run OpenCode as the editor's agent with `opencode acp`                                         | **Supported**                                           |
| OpenCode desktop app                                            | Tabs, diffs and a built-in browser on Windows                                                  | **Supported**                                           |
| Any OpenAI-compatible client (Aider, Continue, Open WebUI, n8n) | Point it at `http://localhost:8000/v1`, model `qwen4-35b`                                      | **Supported** (the API is tested, these clients aren't) |
| `@opencode/client` (TypeScript)                                 | Drive the OpenCode service from your own code: sessions, prompts, events                       | **Supported**                                           |
| GitHub Actions                                                  | GitHub's runners can't reach your PC's `localhost`; only a self-hosted runner on this PC could | **Needs work**                                          |

Not worth it: a second local model server (the GPU is full), or wiring Qwen into something that already works without it, like an existing upload script.

---

## 6. Without OpenCode

The model server works on its own. Everything here is **Tested** unless marked.

| Endpoint                         | Use                                            | Result                                              |
| -------------------------------- | ---------------------------------------------- | --------------------------------------------------- |
| `POST /v1/chat/completions`      | OpenAI-style chat, tools, `json_schema` output | Works, 106 to 132 tokens/s                          |
| `POST /v1/messages`              | Anthropic-style chat, tool use                 | Works; returned a correct `tool_use`                |
| `POST /v1/messages/count_tokens` | Count tokens before sending                    | Works                                               |
| `POST /v1/responses`             | OpenAI Responses API                           | Works                                               |
| `POST /tokenize`                 | Token counts                                   | Works                                               |
| `GET /slots`                     | Whether a request is running                   | Works                                               |
| `GET /`                          | Web chat page                                  | Works                                               |
| `POST /infill`                   | Code completion between prefix and suffix      | Answers, but the output was wrong; don't rely on it |
| `POST /v1/embeddings`            | Embeddings                                     | Off; would need `--embeddings` and a free slot      |

Structured output, with thinking off for speed (2.7 s against 4.8 s with thinking):

```python
import json, urllib.request

body = {
    "model": "qwen4-35b",
    "messages": [{"role": "user", "content": "Classify: 'dembow drums, perreo, synth bass'. Write a one-line Spanish description."}],
    "chat_template_kwargs": {"enable_thinking": False},
    "response_format": {"type": "json_schema", "json_schema": {"name": "beat", "strict": True, "schema": {
        "type": "object",
        "properties": {"style": {"enum": ["reggaeton", "corridos_tumbados", "latin_trap"]}, "desc_es": {"type": "string"}},
        "required": ["style", "desc_es"], "additionalProperties": False}}},
}
request = urllib.request.Request("http://localhost:8000/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
answer = json.loads(urllib.request.urlopen(request).read())["choices"][0]["message"]["content"]
print(json.loads(answer))   # {'style': 'reggaeton', 'desc_es': '...'}
```

The schema makes the model produce only valid JSON with allowed values, so a script can trust the shape. It can't guarantee the content is right.

When to use the API instead of OpenCode:

- The job is text in, text out: classify, summarise, translate, extract.
- The input is untrusted, so it must not reach tools.
- You need thousands of small calls from a script.

Limits: one request at a time (others wait in line), text only, no password (the port is open only to this PC), and 128K context.

---

## 7. Ideas worth trying

All **Needs work** unless marked: none of these exist yet.

1. **Settings benchmark.** `e2e/run.py` measures any change: a new OpenCode version, a `coder.md` edit, a new model. Run it before and after. (**Tested**: this is how OpenCode 2 was checked.)
2. **Your own hidden-test tasks.** Add tasks from your own projects to `e2e/tasks/` (a prompt, a starting folder, hidden tests, a reference). Then you know how Qwen handles your code, not just the samples.
3. **Night shift.** An automation that runs every project's tests at night and, for each failure, has Qwen draft a fix in a worktree with a short note. Morning review only.
4. **Spec, tests, then Qwen.** For each new feature, Claude writes `SPEC.md` and hidden tests, Qwen builds, the tests decide. Claude spends tokens only on the parts it's best at.
5. **Second opinion on the cheap.** Before asking Claude to review a large diff, run the local reviewer agent first and fix what it finds.
6. **Text pipeline.** For each new batch of items: extract fields with a script, have Qwen pick a category from a fixed list with `json_schema`, check the result against rules in Python, write a review queue. A separate script publishes.
7. **Inbox triage.** Pull user comments or tickets, classify them through the API (spam, question, praise), draft replies to questions for you to approve. Never with tools, since the text is untrusted.
8. **Living docs.** A weekly automation that compares each repo's README and handoff with recent commits and lists what's out of date.
9. **Private code review.** Code you can't send to a cloud service can still get an AI review here.
10. **Offline work.** Once downloaded, the model runs without internet. OpenCode's core tools work offline; `fetch`, `context7` and web search don't.

---

## 8. Recipes

### Fix a bug in another project

```sh
cd ~/Documents/GitHub/<project>
opencode
```

```text
Tests fail with <error>. Find the cause, fix it, and run <test command>. Show me the failing test passing.
```

Then review the diff, or, once the project has the reviewer agent from section 2.4: `opencode run --agent reviewer "Review the uncommitted changes"`.

### Build a feature from a spec

1. Write `SPEC.md`: inputs, outputs, every rule, edge cases. Or have Claude write it.
2. `opencode` in the project: "Implement SPEC.md. Write a test for every rule first."
3. Check the result with tests you or Claude wrote, not only its own.

### Same change across many files

```text
Every module in reports/ must use the new Money type instead of float. Read every file first; they differ.
Change them all, then run the full test suite.
```

### A scripted batch

```sh
for f in services/*.py; do
  timeout 900 opencode run --standalone --archived --format json \
    "Add type hints to $f without changing behaviour. Run the tests." > "runs/$(basename "$f").jsonl"
done
```

Each file gets its own session, so one failure doesn't affect the others. Check each with `git diff` before keeping it.

### Schedule a check

In OpenCode, in the project:

```text
Create an automation that runs every day at 7:00: run the tests and, if any fail, write the failures and a likely cause to reports/morning.md.
```

### Measure a change to the setup

```sh
python e2e/run.py --self-test    # are the tests themselves still right?
python e2e/run.py -t 1           # quick check, about 4 minutes
python e2e/run.py                # all four tasks, about 35 minutes
```

Compare with the tables in `FINDINGS.md`. One run isn't proof; repeat before concluding.

---

## 9. Rules of thumb and pitfalls

**Rules of thumb**

- One task per session; small, clear tasks beat big vague ones.
- Put the test command and the definition of done in the prompt or in `AGENTS.md`.
- A check Qwen didn't write decides when it's done.
- Use worktrees for anything you might throw away.
- Review concurrency, security and money code yourself or with Claude.
- Keep publishing, pushing and deleting in your own scripts.

**Pitfalls seen while testing**

| Problem                                                        | Fix                                                                                                           |
| -------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------- |
| A tool server doesn't load                                     | `command` must be one list: `["uvx", "mcp-server-fetch"]`                                                     |
| `opencode mcp list --standalone` says none are configured      | Run it without `--standalone`, or wait for the servers to connect                                             |
| Settings in `OPENCODE_CONFIG_CONTENT` ignored                  | Use `--standalone`; the shared service started with other settings                                            |
| A changed `OPENCODE_CONFIG` has no effect                      | `opencode service restart`                                                                                    |
| `/command` or `/api/...` arrives as `C:/Program Files/Git/...` | `MSYS_NO_PATHCONV=1` in Git Bash, or PowerShell                                                               |
| A slash command in `opencode run` does nothing                 | Commands are for the UI; use `--agent` and a full prompt                                                      |
| A scripted run hangs                                           | Deny instead of ask for scripted runs, and use `timeout`                                                      |
| The model server won't start                                   | Close Chrome and other GPU programs, or lower `-c` in `models/qwen4.env` and `limit.context` in `opencode.json` together |
| Port 8000 already in use                                       | another local server uses it; move one of them                                                                   |
| Qwen says it's done, but it isn't                              | Expected now and then; that's why the checks exist                                                            |

For the full history of what was tried, see `FINDINGS.md`. For the current state and next steps, see `handoff.md`.
