# MCP server: one delegate tool for every client

`scripts/mcp_server.py` (copy it and `scripts/delegate.py` into your project's `scripts/`) gives any MCP client three tools: `delegate_start`, `delegate_status` and `delegate_retry`. They wrap [`delegate.py`](../scripts/delegate.py). The tools describe themselves, so a client that has them needs no instruction file: they cost tokens only when the tool list is loaded or a tool is called.

Standard library only: it runs with plain `python`, nothing to install. The project-level configs below use the path relative to the project root. For a user-wide config, put the two files somewhere fixed and give the full path, with forward slashes.

A task takes minutes, so `delegate_start` returns at once and the client polls `delegate_status`, which waits up to 50 seconds per call. That keeps every call under the usual client timeouts. One job runs at a time, because the model serves one request at a time.

## Claude Code

Not recommended: use the skill in `templates/.claude/skills/` instead, which waits in the background for free. The MCP tools add about 500 tokens to every session, and each poll is a turn. If you still want it:

```sh
claude mcp add opencode-delegate --scope project -- python scripts/mcp_server.py
```

Or per project, in `.mcp.json`:

```json
{
  "mcpServers": {
    "opencode-delegate": { "command": "python", "args": ["scripts/mcp_server.py"] }
  }
}
```

## Codex

```sh
codex mcp add opencode-delegate -- python /full/path/to/scripts/mcp_server.py
```

Or in `~/.codex/config.toml`:

```toml
[mcp_servers.opencode-delegate]
command = "python"
args = ["/full/path/to/scripts/mcp_server.py"]   # Codex config is user-wide: use the full path
```

## Cursor

`.cursor/mcp.json` in the project, or `~/.cursor/mcp.json` for all projects: the same `mcpServers` block as Claude Code's `.mcp.json`.

## Gemini CLI

`.gemini/settings.json` in the project, or `~/.gemini/settings.json`: the same `mcpServers` block.

## Others

Any client that starts stdio MCP servers takes the command `python` with the argument `scripts/mcp_server.py`. Zed calls them `context_servers`.

Not for OpenCode itself: there, Qwen would be delegating to itself.
