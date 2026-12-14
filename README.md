# Opencode Notes

## Config

File: `opencode.json`

```json
{
  "$schema": "https://opencode.ai/config.json",
  "mcp": {
    "context7": {
      "type": "remote",
      "url": "https://mcp.context7.com/mcp",
      "enabled": true
    },
    "fetch": {
      "type": "local",
      "command": "uvx",
      "args": ["mcp-server-fetch"],
      "enabled": true
    },
    "playwright": {
      "type": "local",
      "command": ["npx", "-y", "playwright-mcp"],
      "enabled": true
    },
    "memory": {
      "type": "local",
      "command": ["npx", "-y", "@modelcontextprotocol/server-memory"],
      "enabled": true
    },
    "sequential-thinking": {
      "type": "local",
      "command": [
        "npx",
        "-y",
        "@modelcontextprotocol/server-sequential-thinking"
      ],
      "enabled": true
    },
    "filesystem": {
      "type": "local",
      "command": ["npx", "-y", "@modelcontextprotocol/server-filesystem", "."],
      "enabled": true
    },
    "git": {
      "type": "local",
      "command": ["uvx", "mcp-server-git"],
      "enabled": true
    }
  }
}
```

The `filesystem` server repeats file tools that OpenCode already has, and local models mix the two up. This repo's `opencode.json` hides its tools.

## Local model

Runs Qwen4 35B A3B in Docker. It did best in the tests in [FINDINGS.md](FINDINGS.md).

Needs an NVIDIA GPU with 24 GB, about 16 GB of RAM for Docker, and 40 GB of disk space. Close Chrome and anything else that uses the GPU first.

```sh
docker compose --env-file models/qwen4.env up -d --wait   # start; the first time downloads 30 GB
docker compose --env-file models/qwen4.env down           # stop; keeps the download
```

OpenCode uses it automatically in this folder. To use it in other projects, point OpenCode at this config, then open a new terminal:

```powershell
setx OPENCODE_CONFIG "C:\path\to\opencode-notes\opencode.json"
```

Keep `coder.md` next to `opencode.json`; it holds the model's working instructions.

Review what it writes, above all code that runs things in parallel. It sometimes reports work as finished when bugs remain.

### Tests

```sh
python e2e/run.py               # four real coding tasks, about 35 minutes
python e2e/run.py --self-test   # check the tests themselves, no model needed
```
