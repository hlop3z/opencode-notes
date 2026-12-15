# Opencode Notes

How to use all of this day to day, with OpenCode, with Claude and on its own: [GUIDE.md](GUIDE.md).

Instruction files that make Claude Code, Codex, Cursor, Copilot and Gemini delegate bulk work to it: [templates/](templates/README.md). Copy what you need into your project; the files are self-contained.

## OpenCode

Needs OpenCode 2 (tested with 2.5.1). Windows has no package for it; install it from Git Bash:

```sh
curl -fsSL https://opencode.ai/v2/install | bash
```

## Tool servers (MCP)

These go in the global config, here `~/.opencode/opencode.json`, so every project gets them:

```json
{
  "$schema": "https://opencode.ai/config.json",
  "mcp": {
    "servers": {
      "context7": { "type": "remote", "url": "https://mcp.context7.com/mcp" },
      "fetch": { "type": "local", "command": ["uvx", "mcp-server-fetch"] },
      "playwright": {
        "type": "local",
        "command": ["npx", "-y", "playwright-mcp"]
      },
      "memory": {
        "type": "local",
        "command": ["npx", "-y", "@modelcontextprotocol/server-memory"]
      },
      "sequential-thinking": {
        "type": "local",
        "command": [
          "npx",
          "-y",
          "@modelcontextprotocol/server-sequential-thinking"
        ]
      },
      "filesystem": {
        "type": "local",
        "command": ["npx", "-y", "@modelcontextprotocol/server-filesystem", "."]
      },
      "git": { "type": "local", "command": ["uvx", "mcp-server-git"] }
    }
  }
}
```

`command` is one list: the program, then its arguments. Written as a string with a separate `args` list, `fetch` didn't load in OpenCode 1.17.

The `filesystem` server repeats file tools that OpenCode already has, and local models mix the two up. This repo's `opencode.json` hides its tools.

Check them with `opencode mcp list`. Through the background service it shows each server's status; with `--standalone` it can say "No MCP servers configured" before they have connected.

## Local model

Runs Qwen4 35B A3B in Docker. It did best in the tests in [FINDINGS.md](FINDINGS.md).

Needs an NVIDIA GPU with 24 GB, about 16 GB of RAM for Docker, and 40 GB of disk space. Close Chrome and anything else that uses the GPU first.

```sh
docker volume create opencode-models                      # once; holds the download
docker compose --env-file models/qwen4.env up -d --wait   # start; the first time downloads 30 GB
docker compose --env-file models/qwen4.env down           # stop; keeps the download
```

Once started, the server comes back by itself whenever Docker starts, until you stop it with `down`. To have it ready after a reboot, turn on "Start Docker Desktop when you sign in" in Docker Desktop's settings.

OpenCode uses it automatically in this folder. To use it in other projects, point OpenCode at this config, then open a new terminal:

```powershell
setx OPENCODE_CONFIG "C:\path\to\opencode-notes\opencode.json"
```

Keep `coder.md` next to `opencode.json`; it holds the model's working instructions.

OpenCode 2 runs a background service, and it reads `OPENCODE_CONFIG` only when it starts. After changing that variable, run `opencode service restart`.

Review what it writes, above all code that runs things in parallel. It sometimes reports work as finished when bugs remain.

### Tests

```sh
python e2e/run.py               # four real coding tasks, about 35 minutes
python e2e/run.py --self-test   # check the tests themselves, no model needed
```

Every validation command, with what counts as a pass, is in [checks.md](checks.md).
