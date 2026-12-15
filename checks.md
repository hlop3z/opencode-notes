# Checks

The validation commands for this repo, and what counts as a pass. Before claiming a change
works, run the checks that apply. Use the commands as written; don't improvise an
equivalent. A check you could not run is unverified: report it as such, never as passed
(the rule in `coder.md`). One home: other documents point here instead of listing commands.

| Check                   | Command                                                                                                                        | Pass when                                                                                                                                  |
| ----------------------- | ------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------ |
| Model server answers    | `docker compose --env-file models/qwen4.env up -d --wait`, then `curl http://localhost:8000/v1/models`                          | it lists `qwen4-35b`                                                                                                                       |
| e2e tests are sound     | `python e2e/run.py --self-test`                                                                                                | all eight folders print `ok`: the untouched project fails a hidden test, the reference passes all                                        |
| One task, quickly       | `python e2e/run.py -t 1`                                                                                                        | 12/12 hidden tests, in about 4 minutes                                                                                                    |
| All four tasks          | `python e2e/run.py`                                                                                                             | about 35 minutes; compare with the tables in `FINDINGS.md`, and repeat before concluding — one run is not proof                          |
| OpenCode sees the model | `opencode models`                                                                                                               | `local/qwen4-35b` is listed; signed out, no cloud models appear                                                                          |
| Config is the intended  | `opencode debug config`                                                                                                         | this repo's `opencode.json` is loaded, and `OPENCODE_CONFIG` points here                                                                |
| MCP servers connect     | `opencode mcp list`                                                                                                             | all seven connect; run it without `--standalone`                                                                                         |
| Delegation works        | in a scratch Git repo with a known bug: `python templates/scripts/delegate.py task.md --test "python -m unittest -q" --tests <hidden test>` | `PASS`, exit 0, the hidden test is gone from the worktree afterwards, nothing committed |
| MCP server answers      | send `initialize` then `tools/list` as JSON lines to `python templates/scripts/mcp_server.py` | it lists `delegate_start`, `delegate_status`, `delegate_retry` |
| Skill copy is current    | `cmp templates/scripts/delegate.py templates/.claude/skills/delegate-local/delegate.py` | no output |
| A fresh clone works     | clone the repo, start the server, then `python e2e/run.py --self-test`                                                          | the same pass as on the machine this was built on                                                                                         |

A check this repo does not define is reported as unverified, not skipped silently.