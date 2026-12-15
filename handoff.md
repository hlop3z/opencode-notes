# Handoff

State on 2026-12-14. The work is finished and merged into `main`. Nothing is half done.

## What this is

A portable Docker setup that runs an open model locally for OpenCode, plus tests that compare models on real coding work. **Qwen4 35B A3B won** and is the only model kept. The user accepted that result and ended testing, so don't restart the comparison unless asked.

## Completed

| Files | What they do |
| --- | --- |
| `docker-compose.yml`, `models/qwen4.env`, `models/start-llama.sh` | The model server, on `localhost:8000` |
| `opencode.json`, `coder.md` | OpenCode's model, limits, tools and working instructions |
| `e2e/` | Four coding tasks with hidden tests and reference solutions |
| `FINDINGS.md` | Every result, fix and failed attempt. Read this before trying another model |
| `checks.md` | The validation commands and what counts as a pass, in one home |
| `README.md` | How to start, use and test the model |
| `templates/scripts/delegate.py` | One task to OpenCode in a Git worktree, checked by acceptance tests it never saw. Standalone; the skill folder holds a copy |
| `templates/scripts/mcp_server.py` | The same as MCP tools (start, status, retry) for any MCP client. Standard library only |
| `templates/` | Files users copy into their own projects: a Claude Code skill, MCP setup and instruction files for Codex, Cursor, Copilot and Gemini. Only the Claude Code skill has been tried; see Validation |

Four downloads were deleted (71 GB): two builds each of Gemma 4 26B and Qwen3.6 27B. MiMo 9B was tried afterwards, scored 7/12 on billing and was deleted too. Their settings are in `FINDINGS.md` under "Removed models".

## Decisions

- **llama.cpp instead of vLLM for Qwen4.** The vLLM builds found were too large for 24 GB, and vLLM 0.25.0 doesn't list the model. The user was fine with either: results matter most.
- **One Compose service, one file per model.** The file in `models/` sets `IMAGE`, `SERVER` and `OPTIONS`, so another model needs a new file and an entry in `opencode.json`, not a new service.
- **The model is pinned, and downloaded only if missing.** `REVISION` in `models/qwen4.env` sets the exact upload. `models/start-llama.sh` drops the download link once every part is on disk, because with the link llama.cpp checks Hugging Face at each start and may download the same 30 GB again.
- **11 GiB of the model stays on disk** (`--load-mode mmap --lazy-mode on -ot per_layer_token_embd=CPU`). Without this it doesn't fit.
- **Thinking is limited to 8,192 tokens.** Qwen3.6 without a limit could spend a whole reply thinking.
- **`coder.md` replaces OpenCode's long default prompt, and skills are denied.** This frees about 6,000 tokens of context.
- **The `filesystem` server's tools are hidden.** They duplicate OpenCode's own with different argument names, which caused 19 of 24 failed tool calls in one run.
- **The port is open to this PC only**, because the API has no password.

## Configuration and dependencies

| Part | Value |
| --- | --- |
| Model | `unsloth/Qwen4-35B-A3B-GGUF:UD-IQ4_XS`, revision `3260a77d6f04ad2a5b227b1915b6a1d148140fad` |
| Server | llama.cpp build 13258, image pinned by digest |
| Context | Server 131072; OpenCode 126976, with 32768 for the reply. Keep OpenCode's lower than the server's |
| Downloads | Docker volume `opencode-models`, 30 GB |
| Tested with | OpenCode 2.5.1 (earlier runs 1.17.20), Docker 29.5.2, Compose 5.1.3, Python 3.14.5 (standard library only), Windows 11 |
| Hardware | RTX 4090 24 GB, 32 GB RAM |

`--alias` in `models/qwen4.env` must match the model name in `opencode.json`.

## Validation

| Check | Result |
| --- | --- |
| Four tasks, three full runs on OpenCode 1.17.20 | 3 of 4 solved each time |
| Four tasks, one full run on OpenCode 2.5.1 | 4 of 4 solved, 33 minutes |
| Billing task on the final configuration | Pass, 12/12 in 235 s; with the pinned model, 12/12 in 254 s |
| First download, start without internet, missing part | Pass, with a tiny split model, not the real one |
| `python e2e/run.py --self-test` | Pass, in this repo and in a fresh clone |
| Compose setup from a fresh clone | Valid and identical to this repo's |
| `restart: unless-stopped` and the external volume, on the running server | Recreated without the volume warning, healthy, lists `qwen4-35b` |
| Claude Code skill `delegate-local`, two headless `claude -p` runs | Loads, but not chosen: Claude did both jobs itself (2 functions; 10 classes with 161 tests) |
| `opencode.json` used from another folder through `OPENCODE_CONFIG` | Pass, on a small file task |

Failures in the full runs:

- **Run 1, job runner 9/11:** a second cancel interrupts cleanup, and jobs can start in the wrong order.
- **Run 2, language 10/11:** a lambda passed to a Python function can't be called.
- **Run 3, job runner 10/11:** wrong start order again.

Not validated: a first start with an empty volume (the 30 GB download through this setup), a second PC, Linux, and repeated runs on OpenCode 2.

## Known issues and risks

- **Qwen4 claims success when bugs remain.** Its own tests passed in runs that failed the hidden ones. Review its work, above all concurrent code.
- **Memory is tight.** About 1 GB of GPU memory stays free. Windows ran low once and the test jobs were stopped. Close Chrome and other GPU programs first, or lower `-c` in `models/qwen4.env` and `context` in `opencode.json` together.
- **After a reboot the server comes back only if Docker Desktop starts at login.** The container has `restart: unless-stopped`, but Docker Desktop's `AutoStart` is off on this PC, by the user's choice: they start Docker when they want the model. Don't turn it on.
- **The volume `opencode-models` is external.** A new PC needs `docker volume create opencode-models` once before the first start. In return, `docker compose down -v` can't delete the download, and the old Compose warning is gone.
- **Scores are from a few runs** and vary. Qwen3.6 and Gemma were tested less evenly; see "Not tested" in `FINDINGS.md`.

## Outside this repo

- `OPENCODE_CONFIG` is set for the Windows user and points to this repo's `opencode.json`, so every project uses this model, `coder.md` and the skills block. Moving this repo breaks that.
- OpenCode 2.5.1 replaced 1.17.20 in `~/.opencode/bin` on 2026-12-14, at the user's request and without a backup. Its background service reads `OPENCODE_CONFIG` only at start; after changing it, run `opencode service restart`.
- `~/.opencode/opencode.json` holds the global MCP servers. Its `fetch` entry was fixed on 2026-12-14 (`command` as one list); all 7 servers now connect.
- `~/.config/opencode/opencode.jsonc` no longer lists Ollama. The old version is next to it as `opencode.jsonc.bak-2026-12-14`.
- The vLLM images `vllm/vllm-openai:latest` (28 GB) and `:gemma4-unified-cu129` (36 GB) belong to the user. This setup doesn't need them. Ask before deleting them.
- Windows may not show the freed 71 GB until Docker's virtual disk is compacted.
- Work from the test runs is in `%LOCALAPPDATA%\Temp\opencode-e2e`. It can be deleted.

## Next steps

Nothing is required. In order of use:

1. Start the server if needed and check that it answers:
   ```sh
   docker volume create opencode-models   # harmless if it exists
   docker compose --env-file models/qwen4.env up -d --wait
   curl http://localhost:8000/v1/models
   ```
2. On a second PC: clone, start the server, then run `python e2e/run.py -t 1`. Expect 12/12 in about 4 minutes.
3. To delegate from Claude Code, ask for the local agent by name. Left to its own judgment, Claude does the work itself.
4. Only if asked, and only after saying what it will cost: test the skill's full path under `claude -p` (a background `delegate.py` run, then `--retry`). Those sessions use the user's Claude plan; the two skill tests cost about $0.72 at API prices.
5. MiMo V2.6 Distill 9B was tried and failed billing (7/12), so it is no fallback for coding. Its settings are in `FINDINGS.md` if it's ever wanted again.
