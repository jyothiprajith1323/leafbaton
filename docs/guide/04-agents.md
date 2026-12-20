# Connecting agents

`leafbaton setup --agent NAME` writes only its own entries, keeps a copy of each file it changes, and records what it added so `leafbaton uninstall` can remove exactly that.

| Agent | MCP tools | Automatic context | Automatic progress facts | How it was checked |
| --- | --- | --- | --- | --- |
| Claude Code | yes | yes | yes | real client, scripted model (2.1.353) |
| Codex CLI | yes | after `/hooks` approval | after approval | MCP: real client, scripted model (0.177.4). Hooks: **not verified with a real client** |
| Antigravity CLI | yes | yes | yes | config and hook format from official docs; **not verified with a real client** |
| Gemini CLI, OpenCode, Cursor, VS Code / Copilot, Claude Desktop | yes | no (instructions, or call the tool) | no | config written from official docs; **never run** |

"Automatic progress facts" means hooks record edited files, test commands and session status. Objectives, decisions and next steps still come from the agent calling `save_checkpoint`.

## Claude Code

`leafbaton setup --agent claude` adds the server to `~/.claude.json`, hooks to `~/.claude/settings.json` and a short instruction block to `~/.claude/CLAUDE.md`. Restart Claude Code, then check `/mcp` and `/hooks`.

## Codex CLI

`leafbaton setup --agent codex` adds `[mcp_servers.leafbaton]` to `config.toml`, hooks to `hooks.json` and a block to `AGENTS.md` under `CODEX_HOME` (default `~/.codex`). Restart Codex and approve the hooks in `/hooks`. Leafbaton never bypasses that approval. Until you approve them, Codex has the MCP tools and instructions only. Codex may ask before running tools that can overwrite notes.

## Antigravity CLI

`leafbaton setup --agent antigravity` writes `mcp_config.json`, `hooks.json` and `AGENTS.md` under `~/.gemini/config`. Antigravity asks before running MCP tools unless you allow them.

## Other agents

Use `--agent gemini`, `opencode`, `cursor`, `vscode` or `claude-desktop`. Gemini CLI and OpenCode also get an instruction file; the others only receive the server's built-in MCP instructions. For any other MCP client, add a stdio server:

```json
{ "mcpServers": { "leafbaton": { "command": "leafbaton", "args": ["mcp"] } } }
```

Use the absolute path to `leafbaton` if the client does not inherit your `PATH`. Claude Desktop has no lifecycle hooks, so nothing happens there unless the model calls a tool.

Cursor also runs hooks installed for Claude Code. Leafbaton recognises this and labels the session `cursor`.

## Agent Skill

[`skills/leafbaton/SKILL.md`](../../skills/leafbaton/SKILL.md) teaches an agent when to load context, save checkpoints and handle conflicts. Copy the folder into your agent's skills directory, for example `~/.claude/skills/` or `~/.agents/skills/`. It is optional.
