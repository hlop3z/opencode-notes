# Findings: local models behind OpenCode

Tested on 2026-12-14 with OpenCode 1.17.20, then once more with OpenCode 2.5.1, plus one task with MiMo 9B on OpenCode 2.5.1. Testing is finished; "Not tested" lists what was left out.

**Goal:** a portable Docker setup that runs an open model for OpenCode on one PC, and the model that comes closest to a top hosted model on real coding work.

## Recommendation

**Use Qwen4 35B A3B** (Unsloth UD-IQ4_XS, on llama.cpp). It is the only model kept and the default in `opencode.json`.

| Model       | Tasks solved                                                      | Writes             |
| ----------- | ----------------------------------------------------------------- | ------------------ |
| **Qwen4**   | **3 of 4 in each of three runs; 4 of 4 in one run on OpenCode 2** | about 114 tokens/s |
| Gemma 4 26B | 1 of 4 at best, in four runs                                      |                    |
| Qwen3.6 27B | 1 of 2; failed the language task both times                       | 30 to 40 tokens/s  |
| MiMo 9B     | 0 of 1; 7/12 on billing, which every other model passed           | about 139 tokens/s |

- **Good for:** everyday fixes, features and large repetitive changes. It solved billing and migration every time.
- **Review closely:** code that runs things in parallel (job runner solved 1 of 3 times), and any claim that everything works. Its own tests passed in runs that still had bugs.
- **Not proven:** Qwen3.6 never got to finish the job runner or the migration, so it is the less tested of the two. It was stopped because it could no longer beat Qwen4's result, not because it failed those tasks.
- On OpenCode 1 no model passed all four tasks in one run. On OpenCode 2 Qwen4 did, in its one run so far. The reference solutions, written by Claude, pass them all.
- Configuration mattered a lot. Several low scores came from limits or settings, not from the model alone.

## The PC

| Part      | Value                                                       |
| --------- | ----------------------------------------------------------- |
| GPU       | RTX 4090, 24 GB. Windows uses 1.5 to 1.9 GB of it           |
| CPU / RAM | Ryzen 7 5800X3D / 32 GB, about 16 GB available to Docker    |
| Software  | Windows 11, Docker with WSL2, vLLM 0.25.0, OpenCode 1.17.20 |

Only one model fits at a time. Close anything else that uses the GPU first.

## The tests

`e2e/run.py` gives OpenCode a real task in a clean folder outside the repo. Hidden tests are copied in only after the model has finished. A task counts as solved only if every hidden test passes.

| Task                  | What it checks                              | Hidden tests |
| --------------------- | ------------------------------------------- | ------------ |
| 1 billing bugs        | Find and fix three bugs                     | 12           |
| 2 expression language | Write a parser and evaluator from a spec    | 11           |
| 3 job runner          | Async scheduling, retries, cancellation     | 11           |
| 4 migration           | Change 40 similar but not identical modules | 3            |

`python e2e/run.py --self-test` checks the tests themselves: the untouched projects fail and the reference solutions, written by Claude, pass everything. The untouched projects already score 1/12, 0/11, 3/11 and 2/3, so a result at those levels means no progress. For the migration, only 3/3 means anything.

## Results: full tasks

| Run         | Setup                                            | 1       | 2         | 3           | 4       | Solved |
| ----------- | ------------------------------------------------ | ------- | --------- | ----------- | ------- | ------ |
| Gemma 1     | Thinking off, all tools, 64K context, 15 min     | 11/12   | 0/11      | 3/11        | 2/3     | 0      |
| Gemma 2     | Thinking on, duplicate file tools hidden, 15 min | 12/12   | 0/11      | 3/11        | 1/3     | 1      |
| Gemma 3     | 128K context, 32K replies, 30 min                | 12/12   | 1/11      | 9/11        | 2/3 (a) | 1      |
| Gemma 4     | `coder.md`, skills hidden                        | 12/12   | 0/11      | 9/11        | 2/3 (b) | 1      |
| Qwen3.6 1   | Intel build, 54K context, thinking limit, 30 min | 12/12   | 5/11 (c)  | stopped (d) | not run | 1 of 2 |
| **Qwen4 1** | llama.cpp, 128K context, thinking limit, 30 min  | 12/12   | 11/11     | 9/11 (e)    | 3/3     | **3**  |
| **Qwen4 2** | Same                                             | 12/12   | 10/11 (f) | 11/11       | 3/3     | **3**  |
| **Qwen4 3** | Same                                             | 12/12   | 11/11     | 10/11 (g)   | 3/3     | **3**  |
| Qwen3.6 2   | 64K context, 30 min                              | not run | 0/11 (h)  | stopped (i) | not run | 0 of 1 |
| **Qwen4 4** | **OpenCode 2.5.1**, same model and limits        | 12/12   | 11/11     | 11/11       | 3/3     | **4**  |
| MiMo 1      | OpenCode 2.5.1, 128K context, thinking on        | 7/12 (j) | not run  | not run     | not run | 0 of 1 |

- (a) The test runner ended this one after 22 seconds because of a permission prompt. Fixed since.
- (b) It went through the whole job and removed the old module, but at least one report returned the wrong result.
- (c) The best result on this task apart from Qwen4, but it ran out of context from about minute 21 on. See "Qwen's context loop".
- (d) Claude Code stopped all test jobs because the PC was low on memory. Not a model failure.
- (e) Two real bugs, see "Qwen4's code compared with the reference".
- (f) A lambda handed to a Python function from `env` can't be called, so `apply(x => x * 2)` fails. The spec implies this rule (lambdas and Python callables are both "functions") but doesn't spell it out.
- (g) The wrong start order from run 1 again.
- (h) Out of time in the middle of a larger edit, which left the file broken. Two minutes earlier about 6 of its own tests were failing, so 0/11 understates the work.
- (i) Stopped after 9 minutes, when testing ended. Not a model failure.
- (j) Fixed the money and invoice bugs but got proration wrong: all 5 proration tests failed (for example 0 instead of 990 when the price stays the same). It then reported that 200,000 random property tests confirmed its formula, which were checks of its own wrong formula. 246 seconds, 2 of 44 tool calls failed. The other tasks were not run, as agreed beforehand: below 9/12 on billing, stop.
- Qwen4 run 4 is the first run to solve all four tasks. It is one run, so it shows that OpenCode 2 works at least as well, not that it is better. Times: 140, 742, 800 and 305 seconds, 33 minutes in all. 1 of 155 tool calls failed. The language task peaked at 106K of the 127K context.
- Over its three runs Qwen4 solved billing 3 of 3 times, migration 3 of 3, language 2 of 3 and the job runner 1 of 3. After the other models were removed, billing alone was run once more on the final configuration: 12/12 in 235 seconds.
- Qwen4 needs 30 to 34 minutes for all four tasks. In run 1, 3 of its 186 tool calls failed, two of them refused by the test's own permission rule. Runs 2 and 3 had 1 and 2 failed calls.
- Each row is a single run, and results vary between runs. Small differences are not evidence. Only Qwen4 has been repeated with the same setup.
- On task 1 Qwen had 0 failed tool calls out of 20. Gemma had 5 out of 24.

## Results: one file, no tools

The same spec as task 2, answered in one reply. This separates the model from the tool setup.

| Model                                          | Complete files | Hidden tests passed |
| ---------------------------------------------- | -------------- | ------------------- |
| Gemma (`cyankiwi` QAT AWQ)                     | 6 of 8         | 0 to 2 of 11        |
| Gemma (Red Hat NVFP4)                          | not tested     |                     |
| Qwen3.6 (Intel AutoRound), no thinking limit   | 1 of 3         | 4 of 11             |
| Qwen4 (Unsloth UD-IQ4_XS), 8192 thinking limit | 4 of 4         | 0, 1, 5 and 7 of 11 |

Qwen4 scored 11/11 on the same spec when it could run and fix its code in OpenCode. Being able to test matters more than the first draft, so a low score in this table doesn't prove that a model is damaged.

Gemma's failures are real: most files can't evaluate `1 + 2 * 3`, and one calls its own functions with missing arguments.

## What went wrong, and what fixed it

| Problem                                     | Cause                                                                                               | Fix                                                  |
| ------------------------------------------- | --------------------------------------------------------------------------------------------------- | ---------------------------------------------------- |
| Gemma doesn't think                         | Off unless asked for                                                                                | `enable_thinking true` in its server options         |
| 19 of 24 failed tool calls in one Gemma run | The `filesystem` MCP server duplicates OpenCode's own file tools, with `path` instead of `filePath` | Hidden with `"filesystem_*": false`                  |
| Replies cut off, context full               | 16K replies and 64K context                                                                         | 32K and 128K for Gemma                               |
| Unattended runs end early                   | OpenCode waits for a permission answer                                                              | The test runner denies access outside the folder     |
| Qwen doesn't start                          | vLLM's compilation step takes 2 GiB and the weights 18.3 GiB                                        | Compilation off, plus Intel's build (16.8 GiB)       |
| Qwen writes 10 tokens/s                     | Turning compilation off silently turns CUDA graphs off too, so one CPU core sets the pace           | `cudagraph_mode FULL_DECODE_ONLY`: about 40 tokens/s |
| Qwen never writes the file                  | It used all 32,000 tokens drafting in its head                                                      | `thinking_token_budget` of 6144 in `opencode.json`   |
| OpenCode sends `top_p: 1` for Qwen          | OpenCode's own default for Qwen                                                                     | Set to 0.95 in `opencode.json`                       |

### Qwen3.6 27B memory, with a 92% GPU limit

| Build and setup                            | Left for context | Largest context |
| ------------------------------------------ | ---------------- | --------------- |
| `cyankiwi` AWQ, defaults                   | 0.24 GiB         | doesn't start   |
| `cyankiwi` AWQ, small batches              | 0.28 GiB         | doesn't start   |
| `cyankiwi` AWQ, no compilation or graphs   | 2.32 GiB         | about 32K       |
| Intel AutoRound, no compilation or graphs  | 3.82 to 3.92 GiB | 57K to 58K      |
| Intel AutoRound, no compilation, graphs on | 3.74 GiB         | set to 54K      |
| **Same, with Chrome closed (last used)**   | 4.47 GiB         | set to 64K      |

In its last run the server had 64,000 tokens and OpenCode was told 58,880, so that it would summarise before the server refused a request. 16K of that was kept for the reply, which left about 42K. With Chrome open only about 55K fits.

### Qwen's context loop

On task 2 Qwen was down to 18 failures out of 139 in its own tests after 15 minutes. From minute 21 it made no more progress: it read its 750-line file, its tests and the spec, ran out of context, had its history summarised, and started over. That happened six times.

- Instructions and tool definitions take about 14K of the 54K before any work, and 16K is kept free for the reply.
- OpenCode noticed too late: the request was refused instead of being summarised in time, so the limit in `opencode.json` was set too high.
- A larger server context (64K) and a wider gap between it and the limit OpenCode is told did not fix it. In run 2 the history was still summarised three times, at about 12, 24 and 28 minutes. The first time, about 6 minutes of planning were lost before any code was saved.

### Qwen4 35B A3B on llama.cpp

It loads with 128K of context, using 22.9 GiB of GPU memory and about 6 GiB of RAM in the container. It writes about 114 tokens/s on a short request, against about 40 for Qwen3.6. In a small OpenCode trial all 6 tool calls worked and it finished in 31 seconds.

- Build: Unsloth UD-IQ4_XS, llama.cpp build 13258.
- Options that make it fit: `-c 131072 -np 1 -ngl 99 --load-mode mmap --lazy-mode on -ot per_layer_token_embd=CPU`. The last three keep the 11 GiB lookup table on disk.
- Thinking limit: `--reasoning-budget 8192`.
- Sampling, from its model card: temperature 1.0, top_p 0.95, top_k 20.
- Measured with Chrome closed. With Chrome open there may be too little GPU memory for 128K.

It starts in about 30 seconds once downloaded: `docker compose --env-file models/qwen4.env up -d --wait`. The file in `models/` picks the server program, vLLM or llama.cpp.

### Qwen4's code compared with the reference

Read by Claude, who also wrote the reference solutions. The table covers run 1; for runs 2 and 3 only the failed tasks were looked at.

| Task       | Verdict                                                                                                                                             |
| ---------- | --------------------------------------------------------------------------------------------------------------------------------------------------- |
| Billing    | On par. Correct, exact integer arithmetic, 31 tests                                                                                                 |
| Language   | Correct, but 688 lines against 247. Clear and conventional. It catches `BaseException`, which would also swallow Ctrl+C                             |
| Job runner | Cleanly organised, but has two real bugs                                                                                                            |
| Migration  | Passed, including the traps where reports differ. It says it recorded the old behaviour in a test first. Judged by its tests, not read line by line |

The two job runner bugs:

1. **Cleanup is interrupted on cancel.** `asyncio.gather` already cancels the jobs, and the code then cancels them again, which cuts off their cleanup.
2. **Wrong start order.** A job that has just become ready can lose its place to a later one.

It reported both rules as working, and its own tests missed them. Run 3 had the second bug again: waiting jobs get a slot first come, first served instead of in the order of `jobs`. Run 3 also reported that rule as working, with 34 of its own tests passing. The same happened in run 2 on the language task, with 159 passing tests.

**Its own tests passing is not proof. Review what it writes, above all concurrent code.**

### PC memory

On 2026-12-14 the test jobs were stopped when Windows had 1.8 GB left of its 63 GB memory allowance (RAM plus page file), with 3.8 GB of RAM free. Docker's Linux VM held 14.6 GB of RAM and Chrome 7.9 GB. Stopping the model server freed about 10 GB of the allowance. Close Chrome and other large programs before long runs.

## Things that did not help

- **vLLM's own Gemma 4 chat template.** It looked like the cause of Gemma's broken saves, because the built-in template doesn't prompt for thinking after a tool result. In 8 replays each, the built-in template broke or ran away 1 time and vLLM's 5 times. Reverted.
- **Lower temperature (0.6) for Gemma**, tested with vLLM's template: 3 of 8 still broke.
- **Shorter instructions.** OpenCode's instructions went from 28,755 to 4,466 characters by hiding skills and using `coder.md`. Gemma's score didn't change. It does free about 6,000 tokens, which matters more for Qwen.
- **Fewer tools for Gemma.** With 7 core tools instead of 45, 2 of 8 replies still ran away.

## OpenCode settings worth knowing

The tests above ran on OpenCode 1.17.20. This repo now uses OpenCode 2 (2.5.1), and `opencode.json` is in its format.

- `~/.opencode/opencode.json` overrides a file passed through `OPENCODE_CONFIG`. `OPENCODE_CONFIG_CONTENT` overrides both. Check the order with `opencode debug config`.
- A project file can't switch off an MCP server that `~/.opencode/opencode.json` defines, because that file has the higher precedence. A `deny` rule on its tools, such as `filesystem_*`, works.
- `compatibility.reasoningField: "reasoning_content"` sends the model's thinking back to it between tool calls (V1: `interleaved`).
- Extra request values such as `temperature` go in the model's `body` (V1: `options`).
- `coder.md` must sit next to `opencode.json`, because the config points to it.
- The `filesystem` server in the global file causes failed calls; this repo's config denies its tools.

### Changes in OpenCode 2 that matter here

- **Tool names and arguments changed.** `bash` is now `shell`, and the file tools take `path` instead of `filePath`. `coder.md` names the arguments, so it was updated.
- **`todowrite` is off by default.** `coder.md` relies on it, so `experimental.todo` turns it back on.
- **Access outside the project is allowed by default.** V1 asked first. `opencode.json` restores the question, and the test runner denies it.
- **A background service** handles every run and reads environment variables when it starts. The test runner passes its settings through `OPENCODE_CONFIG_CONTENT`, so it uses `--standalone` for a private server. `run` no longer has `--dir`.
- **MCP tools sit behind one `execute` tool** ("Code Mode") instead of being listed one by one. The model sees 12 tools.
- **Smaller prompt.** Instructions and tool definitions take about 5,500 tokens with Qwen4, against about 14,000 noted with Qwen3.6 on V1 (see "Qwen's context loop").

## Other models considered

Download sizes checked on Hugging Face on 2026-12-14.

| Model                    | Size                                 | Fits this PC?                                                                                         |
| ------------------------ | ------------------------------------ | ----------------------------------------------------------------------------------------------------- |
| Kimi K3.1 Pro            | 1,454 GiB                            | No                                                                                                    |
| GLM 5.3 / 5.3 Flash      | 704 / 306 GiB                        | No                                                                                                    |
| Amazon Ergo              | 583 GiB                              | No                                                                                                    |
| MiMo V2.6 Pro            | 534 GiB                              | No                                                                                                    |
| DeepSeek V4.1 Flash      | 475 GiB                              | No                                                                                                    |
| **Qwen4 35B A3B**        | about 106 GiB, about 30 GiB at 4-bit | **Should.** About 19 GiB goes on the GPU; the other 11 GiB is a lookup table that can stay on the SSD |
| **MiMo V2.6 Distill 9B** | 17.5 GiB, less when compressed       | **Should.** Qwen3.5 9B with extra training for coding agents                                          |

- Qwen4 needs llama.cpp here. The vLLM builds found were mostly around 40 GiB, and vLLM 0.25.0 doesn't list the model as supported.
- Xiaomi reports 44.6 on SWE Pro for its 9B, against 32.0 for plain Qwen3.5 9B. That is the maker's own figure and hasn't been checked here.

Sources: [Qwen4 35B A3B](https://huggingface.co/Qwen/Qwen4-35B-A3B), [Unsloth's Qwen4 guide](https://unsloth.ai/docs/models/qwen4), [Unsloth's builds](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF), [MiMo 9B](https://huggingface.co/XiaomiMiMo/MiMo-V2.6-Distill-Qwen-9B)

### MiMo V2.6 Distill 9B on llama.cpp

Tried on 2026-12-14 to see whether a much smaller model could serve as a light fallback. It can't, for coding: it failed the easiest task (see run MiMo 1).

- Build: bartowski's Q4_K_M, 5.4 GiB, revision `4371da10c84fb26da3592d4cf312d24aa82b7b65`, llama.cpp build 13258.
- With 128K of context the whole GPU used 10.8 GiB, against 23.3 with Qwen4. It writes about 139 tokens/s.
- Tool calls came back correctly from the start.
- **Thinking:** by default the model decides for itself and often skips it. `"chat_template_kwargs": {"enable_thinking": true}` in its `body` in `opencode.json` makes it think every time; the run used this.
- Sampling, from its `generation_config.json`: temperature 0.6, top_p 0.95, top_k 20.

## Removed models

Deleted on 2026-12-14, 71 GB in total: both builds of Gemma 4 26B (`cyankiwi` and Red Hat) and of Qwen3.6 27B (`cyankiwi` and Intel), with their files in `models/` and entries in `opencode.json`. MiMo 9B (5.4 GB) was deleted the same day, after its test.

To bring one back, copy `models/qwen4.env`, change these values, and add the model to `opencode.json`. It downloads again on first start. Both use:

```
IMAGE=vllm/vllm-openai@sha256:fc56161ee42a011aeee78b65d0a81b6683c7d04402fd40503d14d4d6c98f07cb
SERVER=vllm serve
```

Gemma 4 26B (`context` 126976, `output` 32768):

```
OPTIONS=cyankiwi/gemma-4-26B-A4B-it-qat-AWQ-INT4 --served-model-name gemma-4-26b --host 0.0.0.0 --port 8000 --max-model-len 131072 --gpu-memory-utilization 0.92 --max-num-seqs 4 --enable-prefix-caching --enable-auto-tool-choice --tool-call-parser gemma4 --reasoning-parser gemma4 --default-chat-template-kwargs.enable_thinking true --limit-mm-per-prompt.image 0 --limit-mm-per-prompt.video 0
```

Qwen3.6 27B (`context` 58880, `output` 16384, and the options `temperature` 0.6, `top_p` 0.95, `thinking_token_budget` 6144):

```
OPTIONS=Intel/Qwen3.6-27B-int4-AutoRound --served-model-name qwen3.6-27b --host 0.0.0.0 --port 8000 --max-model-len 64000 --gpu-memory-utilization 0.92 --max-num-seqs 1 --enable-prefix-caching --enable-auto-tool-choice --tool-call-parser qwen3_coder --reasoning-parser qwen3 --language-model-only --max-num-batched-tokens 1024 --compilation-config.mode 0 --compilation-config.cudagraph_mode FULL_DECODE_ONLY
```

MiMo 9B runs on llama.cpp, so keep `IMAGE` and `SERVER` from `models/qwen4.env` and change the rest (`context` 126976, `output` 32768, and the options `temperature` 0.6, `top_p` 0.95, `chat_template_kwargs` `{"enable_thinking": true}`):

```
REVISION=4371da10c84fb26da3592d4cf312d24aa82b7b65
OPTIONS=-m /models/pinned/${REVISION}/MiMo-V2.6-Distill-Qwen-9B-Q4_K_M.gguf -mu https://huggingface.co/bartowski/MiMo-V2.6-Distill-Qwen-9B-GGUF/resolve/${REVISION}/MiMo-V2.6-Distill-Qwen-9B-Q4_K_M.gguf --alias mimo-9b --host 0.0.0.0 --port 8000 -c 131072 -np 1 -ngl 99 --fit off --temp 0.6 --top-p 0.95 --top-k 20 --min-p 0.0 --reasoning-budget 8192
```

## Not tested

1. Qwen3.6 on the migration, and a full run of the job runner.
2. Whether the compressed copy of Gemma was damaged. Red Hat's build was downloaded but never tested.
3. Gemma with a thinking limit. Both Qwens had one, so the comparison isn't fully even.
4. Qwen3.6 at its default temperature of 1.0 instead of 0.6.
5. MiMo 9B on the other three tasks. It stopped after failing billing.
