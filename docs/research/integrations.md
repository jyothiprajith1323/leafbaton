# Client integration research: local stdio MCP server + optional lifecycle hooks

Checked on 2026-12-20 against official documentation (plus, where stated, official source code). Every claim carries a bracketed source key that links to the list at the end. **UNVERIFIED** means no official statement was found; do not build on it without testing. Nothing here was tested against a running client.

## 0. Summary

### Support matrix

"Auto context" means a hook can add text to the model context without the model choosing to call a tool. "Auto capture" means a hook can run code on agent activity.

| Client | Local stdio MCP | Auto context injection | Auto progress capture | Instruction-only fallback |
| :- | :- | :- | :- | :- |
| Claude Code | Yes | Yes (session start, each prompt, after tools) | Yes (PostToolUse, Stop, SessionEnd, PreCompact) | CLAUDE.md / AGENTS.md |
| Codex CLI | Yes | Yes, after the user trusts the hooks | Yes, same condition | AGENTS.md |
| Antigravity (`agy`) | Yes | Yes (SessionStart, PreInvocation) | Yes (PostToolUse, Stop) | AGENTS.md / GEMINI.md |
| Gemini CLI | Yes | Yes (SessionStart, BeforeAgent, AfterTool) | Yes (AfterTool, AfterAgent) | GEMINI.md |
| OpenCode | Yes | Yes, through a JS/TS plugin only | Yes, through a plugin only | AGENTS.md |
| Cursor | Yes | Yes (sessionStart, postToolUse) | Yes (postToolUse, stop, sessionEnd) | AGENTS.md / .cursor/rules |
| VS Code (Copilot harness) | Yes | Yes (session start, after tools; per prompt only by rewriting the prompt, UNVERIFIED for command hooks) | Yes (postToolUse, agentStop, sessionEnd) | AGENTS.md / copilot-instructions.md |
| Claude Desktop (Chat) | Yes (config file or `.mcpb`) | No documented hook mechanism | No | MCP server `instructions`/tool descriptions, skills (UNVERIFIED how reliably applied) |

### Cross-client hazards

1. **One hook output format will not serve all clients.** Antigravity's native hooks reject unknown keys (section 3); Gemini CLI requires JSON only [GM-H]; Codex treats stdout starting with `{` or `[` as JSON [CX-SRC]; Claude Code treats only a `{...}` object as JSON [CC-H]; Copilot parses the whole stdout as JSON and ignores it otherwise [GH-H].
2. **Hooks can fire twice.** Cursor loads Claude Code hooks from `.claude/settings*.json` and `~/.claude/settings.json` by default [CU-3P]; Copilot reads a repository's `.claude/settings.json` and `.claude/settings.local.json` [VS-H]. Installing both a Claude hook and a native hook can run both.
3. **`.agents/skills/` is the most widely shared skill path** (Codex, Gemini CLI, Antigravity, OpenCode, Cursor) [CX-S] [GM-S] [AG-D] [OC-S] [CU-S]. Claude Code's documented locations are under `.claude/skills/` [CC-S].

---

## 1. Claude Code

### MCP
- Scopes and files: local (default) and user scope are stored in `~/.claude.json`; project scope is `.mcp.json` at the project root [CC-M]. Windows resolution of `~` for this file: UNVERIFIED (expected `%USERPROFILE%`).
- Shape [CC-M]:
```json
{ "mcpServers": { "name": { "type": "stdio", "command": "cmd", "args": [], "env": {} } } }
```
- CLI [CC-M]: `claude mcp add [--scope local|project|user] [--env K=V] --transport stdio <name> -- <command> [args...]`, `claude mcp remove <name>`, `claude mcp list`, `claude mcp get <name>`. Put another option between `--env` and the server name.
- Approval: interactive sessions prompt before using project `.mcp.json` servers. `claude -p`, Agent SDK and cloud sessions load them without asking [CC-M].
- `${VAR}` and `${VAR:-default}` expand in `.mcp.json` [CC-M].

### Instructions
- `CLAUDE.md` files. `AGENTS.md` is read directly (v2.1.277+) only when there is no `CLAUDE.md`, `.claude/CLAUDE.md` or `CLAUDE.local.md` in the working directory or above [CC-MEM].

### Hooks [CC-H]
- Files: `~/.claude/settings.json`, `.claude/settings.json`, `.claude/settings.local.json`, managed policy, plugin `hooks/hooks.json`, skill/subagent frontmatter.
- Events: SessionStart, Setup, UserPromptSubmit, UserPromptExpansion, PreSkillShellCommand, PreToolUse, PermissionRequest, PermissionDenied, PostToolUse, PostToolUseFailure, PostToolBatch, Notification, MessageDisplay, SubagentStart, SubagentStop, TaskCreated, TaskCompleted, Stop, StopFailure, Interrupt, TeammateIdle, InstructionsLoaded, ConfigChange, CwdChanged, DirectoryAdded, FileChanged, WorktreeCreate, WorktreeRemove, PreCompact, PostCompact, PreModelSwitch, PostModelSwitch, Elicitation, ElicitationResult, SessionEnd.
- Shape:
```json
{ "hooks": { "SessionStart": [ { "matcher": "startup|resume",
  "hooks": [ { "type": "command", "command": "my-hook", "timeout": 10 } ] } ] } }
```
- Handler types: `command`, `http`, `mcp_tool`, `prompt`, `agent`. SessionStart supports only `command` and `mcp_tool`.
- Common stdin: `session_id`, `prompt_id`, `transcript_path`, `cwd`, `scratchpad_dir`, `permission_mode`, `effort`, `hook_event_name`, `agent_id`, `agent_type` (not every field on every event).

| Event | Extra stdin |
| :- | :- |
| SessionStart | `source` (startup, resume, clear, compact, fork), `model`, `session_title`, resume cost fields |
| UserPromptSubmit | `prompt` |
| PostToolUse | `tool_name`, `tool_input`, `tool_response`, `tool_use_id`, `duration_ms` |
| Stop | `stop_hook_active`, `last_assistant_message`, `background_tasks`, `session_crons` |
| PreCompact | `trigger` (manual, auto), `custom_instructions` |
| SessionEnd | `reason` (clear, resume, logout, prompt_input_exit, other) |

- Stdout, exit 0: parsed as JSON only if it is a single JSON object. Arrays and other text are plain text. Text that starts with `{` and ends with `}` but is invalid JSON is a parse failure.
- Plain stdout becomes context on UserPromptSubmit, UserPromptExpansion, SessionStart and PostModelSwitch. On PreCompact it becomes compaction instructions.
- Structured context: `{"hookSpecificOutput":{"hookEventName":"<Event>","additionalContext":"..."}}`.
- Limits: 10,000 characters per field. Default timeout 600 s for command hooks, 30 s on UserPromptSubmit; SessionEnd hooks share a 1.5 s budget.
- Exit 2 blocks where the event can block; other non-zero codes do not block unless `onFailure: "block"`.
- Docs advise writing injected context as factual statements; imperative system-style text can trigger prompt-injection defenses.
- Windows: shell-form commands run in Git Bash, or PowerShell when Git Bash is absent.
- Trust: hooks from settings files, managed policy and plugins run automatically. Admins can block them (`allowManagedHooksOnly`).

### Skills and distribution
- `~/.claude/skills/<name>/SKILL.md`, `.claude/skills/<name>/SKILL.md`, `<plugin>/skills/<name>/SKILL.md` [CC-S].
- A plugin can bundle skills, hooks and `.mcp.json`; a marketplace is a repo with `.claude-plugin/marketplace.json` [CC-PL] [CC-MK].

---

## 2. OpenAI Codex CLI

Documentation is now served from `learn.chatgpt.com`.

### MCP [CX-M]
- `~/.codex/config.toml`, or project `.codex/config.toml` (trusted projects only). Shared with the ChatGPT desktop app and IDE extension.
```toml
[mcp_servers.name]
command = "cmd"
args = ["..."]
env = { KEY = "value" }
# optional: env_vars, cwd
```
- CLI: `codex mcp add <name> --env K=V -- <command> ...`, `codex mcp list` [CX-M]; `codex mcp remove <name>` [CX-CLI].
- Codex reads the server's MCP `instructions` field; keep the first 512 characters self-contained [CX-M].
- Windows path of `config.toml`: `%USERPROFILE%\.codex\` follows from the hooks page's statement for `hooks.json` [CX-H]; not stated for `config.toml` specifically (UNVERIFIED).

### Instructions [CX-A]
- Global `~/.codex/AGENTS.override.md` else `~/.codex/AGENTS.md` (`CODEX_HOME` overrides the directory). Project: `AGENTS.md` files from the root down to the working directory. Combined limit 32 KiB by default.

### Hooks [CX-H]
- Files: `~/.codex/hooks.json` or `[hooks]` in `~/.codex/config.toml`; `.codex/hooks.json` or `.codex/config.toml` in trusted projects; `/etc/codex/hooks.json`; `%ProgramData%\OpenAI\Codex\hooks.json`; plugin `hooks/hooks.json`.
- Events: SessionStart, SubagentStart, UserPromptSubmit, PreToolUse, PermissionRequest, PostToolUse, PreCompact, PostCompact, PreModelRequest, PostModelRequest, SubagentStop, Stop, Interrupt, SessionEnd.
- Shape is the Claude-style one:
```json
{ "hooks": { "SessionStart": [ { "matcher": "startup|resume",
  "hooks": [ { "type": "command", "command": "my-hook", "commandWindows": "my-hook.cmd",
               "additionalContextLimit": 5000 } ] } ] } }
```
- Handlers: `command` and `mcp_tool` run; `prompt` and `agent` are parsed but skipped.
- Common stdin: `session_id`, `transcript_path` (nullable; format not stable), `cwd`, `hook_event_name`, `model`; `permission_mode` on most events. Event extras: SessionStart `source` (startup, resume, clear, compact, fork); UserPromptSubmit `turn_id`, `prompt`; Stop `turn_id`, `stop_hook_active`, `last_assistant_message`; PostToolUse `tool_name`, `tool_input`, `tool_use_id`, `tool_response`; SessionEnd `reason` (`other`).
- Stdout:
  - SessionStart, SubagentStart, UserPromptSubmit: plain text is added as developer context; or `{"hookSpecificOutput":{"hookEventName":"...","additionalContext":"..."}}`.
  - Stop: exit 0 requires JSON; plain text is invalid. `{"decision":"block","reason":"..."}` continues the turn.
  - PreToolUse/PermissionRequest: plain text ignored.
- **JSON sniffing (source code, not docs):** `looks_like_json` is true when trimmed stdout starts with `{` **or `[`**; if it then fails to parse as the event's schema, the SessionStart or UserPromptSubmit hook is marked failed [CX-SRC]. So plain-text context must not start with `[` (for example `[project] ...`). This is the `main` branch and may differ from a given release.
- Limits: about 2,500 tokens per model-visible message by default, then spilled to a file. Default timeout 600 s; SessionEnd and Interrupt default 1 s, max 3 s. `async: true` runs in the background.
- **Trust: non-managed hooks are skipped until the user reviews and trusts the exact definition (hash) via `/hooks`.** Changed hooks need review again; so do plugin updates that change a bundled script. Bypass flag: `--dangerously-bypass-hook-trust`.
- Disable: `[features] hooks = false`.

### Skills [CX-S]
- `.agents/skills` from the working directory up to the repo root; `$HOME/.agents/skills`; `/etc/codex/skills`. Plugins are the distribution unit. OpenAI plugin packaging accepts the portable Agent Plugins layout (`plugin.json` and `mcp.json` with agent-plugins.org 1.0.0 `$schema`) as well as the Codex-specific `.codex-plugin/plugin.json` and `.mcp.json` [CX-PB]; Antigravity also loads Agent Plugins packages [AG-BP], so one package may cover both (untested). Codex support for the 1.1.0 portable hooks format is UNVERIFIED.

---

## 3. Google Antigravity (CLI `agy`)

### MCP [AG-M]
- Global `~/.gemini/config/mcp_config.json` (on Windows `%USERPROFILE%\.gemini\config\` [AG-D]); workspace `.agents/mcp_config.json`; plugin `mcp_config.json`.
```json
{ "mcpServers": { "name": { "command": "cmd", "args": [], "env": {}, "cwd": "/path" } } }
```
- Remote servers use `serverUrl` (or `url`). Optional: `disabled`, `enabledTools`, `disabledTools`, `timeoutSeconds`.
- CLI: `agy mcp add [-t stdio|http] [-e K=V] <name> <command> [args...]` (writes the global file; use `--` before args starting with `-`), `agy mcp remove|list|enable|disable`.
- Unconfigured MCP tools default to Ask mode.
- Workspace MCP config and hooks are blocked in Restricted Mode until the folder is trusted: documented for the App [AG-M] [AG-D]; CLI behaviour UNVERIFIED.

### Instructions [AG-R]
- `AGENTS.md` / `GEMINI.md` in the workspace and parents up to the repo root (also inside `.agents/`), `.agents/rules/*.md` (needs `trigger` frontmatter); global `~/.gemini/AGENTS.md`, `~/.gemini/GEMINI.md`, `~/.gemini/config/{AGENTS,GEMINI}.md`. Per-file (24,000 bytes) and total token budgets apply [AG-R].

### Hooks, native format [AG-H]
- Files: `.agents/hooks.json`, `~/.gemini/config/hooks.json`, plugin `hooks.json`. Hooks in the CLI's `settings.json` are not loaded. `/hooks` lists them.
- Events: SessionStart, PreToolUse, PostToolUse, PreInvocation, PostInvocation, Stop. No native UserPromptSubmit or SessionEnd.
- Shape: top level is a **hook name**, not `hooks`:
```json
{ "my-hook": {
    "SessionStart": [ { "type": "command", "command": "my-hook start", "timeout": 10 } ],
    "PostToolUse": [ { "matcher": "run_command",
      "hooks": [ { "type": "command", "command": "my-hook tool" } ] } ] } }
```
- Commands run via `sh` (macOS/Linux) or `cmd.exe` (Windows); default timeout 30 s.
- Stdin (camelCase): `conversationId`, `workspacePaths`, `transcriptPath`, `artifactDirectoryPath`, `modelName`, `lastUserInput`, `hookEventName`, `cwd`, `rootConversationId` (CLI 1.5.22+). PostToolUse adds `toolCall{id,name,args}`, `stepIdx`, `result` (CLI 1.5.22+), `error`. PreInvocation adds `invocationNum`, `initialNumSteps`. Stop adds `executionNum`, `terminationReason`, `error`, `fullyIdle`, `continuationActive`.
- Context injection (SessionStart, PreInvocation, PostInvocation):
```json
{ "injectSteps": [ { "systemMessage": { "systemMessage": "..." } } ] }
```
- **PreInvocation fires before every model call**, and injected steps persist. Gate on `invocationNum == 0` and inject only when content changes.
- Stop: `{"decision":"continue","reason":"..."}` keeps the loop running.
- Failures (non-zero exit, timeout, invalid JSON) fail open for user/workspace hooks. Unknown output keys invalidate the whole output (stated in the hooks reference bundled with the CLI, built-in skill `agy-customizations`, `docs/hooks.md`; not found on the public page).

### Hooks, portable Agent Plugins 1.1.0 format [AG-BP]
- Documented for **Antigravity App v2.39.0+**; CLI support UNVERIFIED.
- Plugin `plugin.json` and `hooks.json` declare `$schema` URLs under `https://agent-plugins.org/schemas/1.1.0/`. Events: SessionStart, UserPromptSubmit, PreToolUse, PostToolUse, Stop. `command` is executed directly with `args`.
- snake_case I/O; context output is `{"additional_context":"..."}`; print nothing for no opinion (`{}` is not valid here).

### Skills and plugins
- `.agents/skills/<name>/SKILL.md`; global `~/.gemini/config/skills/`, `~/.agents/skills/`. The CLI also reads `~/.gemini/antigravity-cli/skills/` and `~/.gemini/skills/` [AG-D]. `description` is required, `name` optional [AG-S].
- Plugins bundle skills, MCP, rules, hooks: `.agents/plugins/` or `~/.gemini/config/plugins/` [AG-P].

---

## 4. Gemini CLI

**Status:** free-tier and Google AI Pro/Ultra access moved to Antigravity CLI on 2026-06-18; Gemini CLI is for Code Assist Standard/Enterprise and Code Assist for GitHub [GM-README].

### MCP [GM-M]
- `~/.gemini/settings.json` (user) or `.gemini/settings.json` (project). System settings: `/etc/gemini-cli/settings.json`, `C:\ProgramData\gemini-cli\settings.json`, `/Library/Application Support/GeminiCli/settings.json` [GM-C].
```json
{ "mcpServers": { "name": { "command": "cmd", "args": [], "env": {} } } }
```
- CLI: `gemini mcp add [-s user|project] [-e K=V] <name> <command> [args...]`, `gemini mcp remove [-s ...] <name>`, `gemini mcp list`. **Default scope is `project`.** `--trust` bypasses tool confirmations.

### Instructions [GM-MD]
- `~/.gemini/GEMINI.md`, workspace and parent `GEMINI.md`, just-in-time files. `context.fileName` can add `AGENTS.md`.

### Hooks [GM-H] [GM-HR]
- Configured under `hooks` in the settings files above, or in extensions.
- Events: SessionStart, SessionEnd, BeforeAgent, AfterAgent, BeforeModel, AfterModel, BeforeToolSelection, BeforeTool, AfterTool, PreCompress, Notification.
```json
{ "hooks": { "SessionStart": [ { "matcher": "startup",
  "hooks": [ { "name": "ctx", "type": "command", "command": "my-hook", "timeout": 5000 } ] } ] } }
```
- **Timeout is in milliseconds** (default 60000). Only `command` type.
- Stdin: `session_id`, `transcript_path`, `cwd`, `hook_event_name`, `timestamp`. Extras: SessionStart `source` (startup, resume, clear); SessionEnd `reason`; BeforeAgent `prompt`; AfterAgent `prompt`, `prompt_response`, `stop_hook_active`; AfterTool `tool_name`, `tool_input`, `tool_response`; PreCompress `trigger`.
- Stdout must be **only the final JSON**. Plain text breaks parsing; the CLI then allows the action and shows the output as a `systemMessage`.
- Context: `{"hookSpecificOutput":{"additionalContext":"..."}}` on SessionStart, BeforeAgent, AfterTool.
- SessionEnd is best effort (CLI does not wait); PreCompress is advisory.
- Env includes `GEMINI_PROJECT_DIR` and alias `CLAUDE_PROJECT_DIR`.
- Trust: project hooks are fingerprinted; a new or changed name/command causes a warning before execution. Folder trust is **disabled by default**; when enabled, untrusted folders ignore project settings and do not connect MCP servers [GM-T].

### Skills [GM-S]
- `~/.gemini/skills/` or `~/.agents/skills/`; `.gemini/skills/` or `.agents/skills/` (the `.agents` alias wins within a tier). Activation asks the user for consent. `gemini skills install <git-url|dir>`.

---

## 5. OpenCode

The current docs describe **V2**, which changed config keys and the plugin API. V1 plugins do not run in V2 [OC-MIG].

### MCP [OC-M] [OC-MIG]
- Global `~/.config/opencode/opencode.json(c)`; project `opencode.json(c)` or `.opencode/opencode.json(c)`; managed `/etc/opencode`, `/Library/Application Support/opencode`, `%ProgramData%\opencode` [OC-C]. Windows path of the user config: UNVERIFIED.
```jsonc
// V2
{ "mcp": { "servers": { "name": { "type": "local", "command": ["cmd", "arg"],
  "environment": { "K": "V" }, "disabled": false } } } }
// V1
{ "mcp": { "name": { "type": "local", "command": ["cmd", "arg"], "enabled": true } } }
```
- Installer choice: V2 still accepts supported V1 syntax (without warnings), including mixed V1/V2 members within `mcp`, so the **V1 entry shape is the one that loads on both V1 and V2** [OC-MIG]. Where both forms set the same value, V2 wins.
- `environment` adds variables to the inherited process environment; `{env:NAME}` substitutes [OC-M].
- CLI: `opencode mcp add <name> [--global] [--env K=V] -- <command> ...` (writes project config unless `--global`), `opencode mcp list`. A removal command: UNVERIFIED.

### Instructions [OC-I]
- `~/.config/opencode/AGENTS.md` and `AGENTS.md` files up the tree. Falls back to `CLAUDE.md` / `~/.claude/CLAUDE.md` when no `AGENTS.md`.

### Hooks: plugins, not shell commands [OC-PL] [OC-PS] [OC-PM]
- Files auto-loaded from `.opencode/plugins/` and `~/.config/opencode/plugins/`, or listed in `plugins` (npm packages or directories).
- No stdin/stdout protocol: a TypeScript/JavaScript module in the server process.
```ts
import { Plugin } from "@opencode/plugin"
export default Plugin.define({
  id: "example",
  async setup(ctx) {
    await ctx.session.hook("context", (event) => { event.system.push({ type: "text", text: "..." }) })
  },
})
```
- Relevant hooks: `ctx.session.hook("prompt" | "context" | "compaction" | ...)`, `ctx.tool.hook("execute.before" | "execute.after", ...)`, `ctx.event.subscribe()`, and keyed `session.instructions.entry.put` for persistent context.
- No per-hook trust prompt is documented (UNVERIFIED).

### Skills [OC-S]
- `.opencode/skills`, `.claude/skills`, `.agents/skills`; global `~/.config/opencode/skills`, `~/.claude/skills`, `~/.agents/skills`.

---

## 6. Cursor

`cursor.com/docs` pages now redirect to `docs.grok.com`, where the editor is documented as the Grok Build "Agents Window". Config paths remain `.cursor/`. The same docs describe a separate Grok Build **Terminal UI** with different configuration (`.grok/`, `config.toml`, `grok mcp add`) [CU-H] [CU-M]; this section covers the Agents Window.

### MCP [CU-M]
- Project `.cursor/mcp.json`; global `~/.cursor/mcp.json`. Windows `%USERPROFILE%` expansion: UNVERIFIED.
```json
{ "mcpServers": { "name": { "type": "stdio", "command": "cmd", "args": [], "env": {} } } }
```
- Variables such as `${workspaceFolder}` and `${env:NAME}` are resolved. Also `envFile` for stdio.
- No add/remove CLI is documented for this surface (UNVERIFIED); there are install links [CU-IL].
- Per-server or per-tool approval behaviour for individual users: UNVERIFIED.

### Instructions [CU-R]
- `.cursor/rules/*.mdc` (plain `.md` there is ignored) and `AGENTS.md` in the root and subdirectories.

### Hooks [CU-H]
- `.cursor/hooks.json`, `~/.cursor/hooks.json`; enterprise `/etc/cursor/hooks.json`, `/Library/Application Support/Cursor/hooks.json`, `C:\ProgramData\Cursor\hooks.json`.
```json
{ "version": 1, "hooks": { "sessionStart": [ { "command": "./hooks/start.sh" } ] } }
```
- User hooks run from `~/.cursor/`; project hooks from the project root.
- Events: sessionStart, sessionEnd, preToolUse, postToolUse, postToolUseFailure, subagentStart, subagentStop, beforeShellExecution, afterShellExecution, beforeMCPExecution, afterMCPExecution, beforeReadFile, afterFileEdit, beforeSubmitPrompt, preCompact, stop, afterAgentResponse, afterAgentThought, beforeTabFileRead, afterTabFileEdit, workspaceOpen.
- Common stdin: `conversation_id`, `generation_id`, `model`, `model_id`, `model_params`, `hook_event_name`, `cursor_version`, `workspace_roots`, `user_email`, `transcript_path`. Note that `user_email` is personal data: do not persist it.

| Event | Extra stdin | Output |
| :- | :- | :- |
| sessionStart | `session_id`, `is_background_agent`, `composer_mode` | `{"env":{},"additional_context":"..."}` (fire-and-forget) |
| beforeSubmitPrompt | `prompt`, `attachments` | `{"continue":true,"user_message":""}`; no context field |
| postToolUse | `tool_name`, `tool_input`, `tool_output`, `tool_use_id`, `cwd`, `duration` | `{"additional_context":"..."}` |
| stop | `status`, `loop_count` | `{"followup_message":"..."}` |
| sessionEnd | `session_id`, `reason`, `duration_ms`, `final_status` | ignored |
| preCompact | `trigger`, token counts | `user_message` only |

- Exit 0 uses JSON output; exit 2 blocks; other codes fail open. On permission hooks (for example preToolUse, beforeShellExecution) **invalid JSON blocks the action**.
- Trust: project hooks run in trusted workspaces, with no separate hook trust step (the Terminal UI requires `/hooks-trust`).
- Claude Code hooks are loaded too when third-party imports are enabled (default on) [CU-3P].

### Skills and plugins
- `.agents/skills/`, `.cursor/skills/`, `~/.agents/skills/`, `~/.cursor/skills/`; also reads `.claude/skills/` and `.codex/skills/` (project and user) [CU-S].
- Plugins bundle rules, skills, agents, commands, MCP servers and hooks [CU-PR].

---

## 7. VS Code (MCP client / Copilot agent)

VS Code now has several "harnesses" (Session Target: Copilot, Claude, Codex, and a deprecated Local one). The Copilot harness is shared with Copilot CLI. Claude and Codex targets use their own hook systems [VS-H].

### MCP [VS-MR] [VS-M]
- **Current (Copilot):** user `~/.copilot/mcp-config.json` (or `$COPILOT_HOME/mcp-config.json`); workspace-root `.mcp.json`. Top-level key **`mcpServers`**, `type` is `stdio`, `http` or `sse`; optional `tools` allowlist (`["*"]` for all). `${NAME}` / `${NAME:-default}` references.
```json
{ "mcpServers": { "name": { "type": "stdio", "command": "cmd", "args": [], "env": {} } } }
```
- **Editor-managed (deprecated Local harness):** `.vscode/mcp.json` or profile `mcp.json`, top-level key **`servers`**. Eligible entries are forwarded to Copilot. Per-OS profile paths: UNVERIFIED (use "MCP: Open User Configuration").
- CLI: `copilot mcp add <name> -- <command> ...` (user config), `copilot mcp list|get|remove` [GH-M]. `code --add-mcp '{"name":...}'` writes the editor-managed profile, not the Copilot file [VS-MR].
- Trust: workspace `.vscode/mcp.json` and `.mcp.json` inherit Workspace Trust; in a trusted workspace they start without a separate prompt [VS-MT].

### Instructions [VS-I]
- Copilot: `.github/copilot-instructions.md` or `AGENTS.md`; also `.github/instructions/*.instructions.md`.

### Hooks (Copilot harness) [VS-H] [GH-H]
- `.github/hooks/*.json`; user `~/.copilot/hooks/*.json` (`%USERPROFILE%\.copilot\hooks\`; `$COPILOT_HOME/hooks/`); inline `hooks` in `~/.copilot/settings.json`, `.github/copilot/settings(.local).json`; also repository `.claude/settings(.local).json`; plugins.
```json
{ "version": 1, "hooks": { "sessionStart": [ { "type": "command", "command": "my-hook", "timeoutSec": 10 } ] } }
```
- `bash` / `powershell` keys give per-platform commands. Default timeout 30 s.
- Events include sessionStart, sessionEnd, userPromptSubmitted, userPromptTransformed, preToolUse, postToolUse, postToolUseFailure, agentStop, subagentStart, subagentStop, preCompact, permissionRequest, notification (see reference for the full list).
- Two payload dialects, chosen by event-name casing: camelCase (`sessionId`, `timestamp` in ms, `cwd`, ...) or PascalCase (`hook_event_name`, `session_id`, ISO `timestamp`, `cwd`). Extras: sessionStart `source` (startup, resume, new), `initialPrompt`; userPromptSubmitted `prompt`; agentStop `transcriptPath`, `stopReason`; sessionEnd `reason`.
- Stdout is parsed with a single `JSON.parse` after removing progress lines; **non-JSON output counts as no output**, so plain text is never injected.
- Context: top-level `{"additionalContext":"..."}` on sessionStart, subagentStart, postToolUse (10 KB cap there). **userPromptSubmitted command hooks have their output dropped.** The separate `userPromptTransformed` event may return `modifiedTransformedPrompt`, replacing the model-facing text (persisted in history); this is the only documented per-prompt route, and its behaviour with command hooks is UNVERIFIED.
- Exit 2 is a warning, except deny on preToolUse/permissionRequest. Timeouts fail open.
- Trust: repository hooks require a trusted folder. `chat.useHooks: false` turns off repository and agent hooks, not user, policy or plugin hooks.

### Skills [VS-SR]
- Copilot: `.github/skills/`, `~/.copilot/skills/`. Claude target: `.claude/skills/`. Codex target: `.agents/skills/`. Local sessions also read `.claude/skills/` and `.agents/skills/`.

---

## 8. Claude Desktop

### MCP [MCPIO-L]
- Available for macOS, Windows and Linux.
  - macOS `~/Library/Application Support/Claude/claude_desktop_config.json`
  - Windows `%APPDATA%\Claude\claude_desktop_config.json`
  - Linux `~/.config/Claude/claude_desktop_config.json`
```json
{ "mcpServers": { "name": { "command": "/abs/path/cmd", "args": [], "env": {} } } }
```
- No CLI; edit the file (Settings, Developer, Edit Config), then quit and restart. Use absolute paths. Logs: `mcp.log` and `mcp-server-NAME.log`.
- `.mcpb` bundles (zip with `manifest.json`) give one-click install; the spec repo names Claude for macOS and Windows [MCPB]. `.mcpb` install on Linux: UNVERIFIED.

### Hooks, instructions, skills
- No lifecycle hooks and no project instruction file are documented for Desktop Chat (absence, so UNVERIFIED).
- Plugin components by surface [CL-PS]: skills load in Chat, Cowork and Claude Code. Hooks are ignored in Chat (except in the "unified Claude experience") and load in Cowork and Claude Code. Local MCP servers in a plugin are **ignored in Chat**, load in Cowork when the session runs on your computer, and load in Claude Code.

---

## 9. MCP Python SDK

- Package **`mcp`**, latest **2.4.0** (uploaded 2026-12-18), `Requires-Python >=3.11` [PYPI-MCP].
- Dependencies [PYPI-MCP]: `anyio>=4.9` (`>=4.10` on 3.14+), `httpx2>=2.10.0`, `jsonschema>=4.20.0`, `mcp-types==2.4.0`, `opentelemetry-api>=1.28.0`, `pydantic>=2.12.0` (`>=2.14.0` on 3.15+), `pyjwt[crypto]>=2.10.1`, `python-multipart>=0.0.9`, `pywin32` (Windows: `>=311`, `>=312` on 3.15+), `sse-starlette>=3.0.0`, `starlette>=0.27` (`>=0.48.0` on 3.14+), `typing-extensions>=4.13.0`, `typing-inspection>=0.4.1`, `uvicorn>=0.31.1` (not on Emscripten).
- Extras [PYPI-MCP]: `cli` (python-dotenv, typer), `rich`, `skills` (pyyaml).
- v2 server API is `from mcp.server import MCPServer` [PYSDK]; a migration guide exists for v1 code [PYSDK].

---

## 10. Publishing to the official MCP Registry

The Registry is **in preview**; breaking changes or data resets may occur. It hosts metadata only and does not support private servers [REG-Q] [REG-ABOUT].

### server.json (PyPI example) [REG-T]
```json
{
  "$schema": "https://static.modelcontextprotocol.io/schemas/2025-12-11/server.schema.json",
  "name": "io.github.USERNAME/server-name",
  "title": "Server Name",
  "description": "What it does (100 characters maximum).",
  "version": "1.0.0",
  "repository": { "url": "https://github.com/USERNAME/REPO", "source": "github" },
  "packages": [
    { "registryType": "pypi", "identifier": "pypi-package-name", "version": "1.0.0",
      "transport": { "type": "stdio" } }
  ]
}
```
The 100-character limit and `repository` block are from [REG-Q].

### Steps [REG-Q]
1. Publish the package first (PyPI).
2. Install `mcp-publisher` (release binary or `brew install mcp-publisher`).
3. `mcp-publisher init`, edit, `mcp-publisher validate`.
4. `mcp-publisher login github`, then `mcp-publisher publish`.

### Namespace ownership [REG-AUTH]
- GitHub login grants `io.github.<username>/*` by device-code flow. The name must match it.
- Organization namespaces need Owner role and, today, GitHub Actions OIDC (`mcp-publisher login github-oidc`, `permissions: id-token: write` [REG-GHA]) or a PAT with `read:org`; interactive login cannot.
- A domain namespace (`com.example.*`) uses DNS or HTTP proof.

### Package verification [REG-T]
- **PyPI** (only pypi.org): the README shown on PyPI must contain `mcp-name: io.github.USERNAME/server-name`, for example `<!-- mcp-name: io.github.USERNAME/server-name -->`, followed by whitespace, a newline or the comment close. It must be in the **published release's** description.
- **OCI**: accepted from Docker Hub, **GHCR**, Quay, Google Artifact Registry, Azure CR, Microsoft CR. `identifier` is `ghcr.io/user/app:1.0.0`; the image needs the annotation/label `io.modelcontextprotocol.server.name`.
- **GitHub releases**: accepted only as **MCPB** (`registryType: "mcpb"`, GitHub or GitLab release URL containing "mcp", `fileSha256` required; the Registry does not validate the hash, clients do). A wheel or tarball attached to a release is not a listed package type.
- Also: npm (`mcpName` in package.json), NuGet, Cargo.

---

## 11. PyPI Trusted Publishing: pending publisher

For a project that does not exist yet [PYPI-PEND]:
1. Sign in to PyPI, open **Publishing** in the **account** sidebar (not a project's).
2. In the GitHub Actions form, give the PyPI project name, repository owner, repository name, workflow filename (for example `release.yml`) and, optionally but strongly recommended, an environment name (for example `pypi`).
3. Select **Add**.
4. Run the workflow. On first use the project is created and the publisher becomes a normal one.

A pending publisher **does not reserve the name**; if someone else registers it first, it is invalidated [PYPI-PEND].

Workflow job [PYPI-USE]:
```yaml
pypi-publish:
  runs-on: ubuntu-latest
  environment: pypi
  permissions:
    id-token: write
  steps:
    # download the built distributions into dist/ first
    - uses: pypa/gh-action-pypi-publish@release/v1
```

---

## 12. Directories and skill marketplaces

| Where | How to get listed (current) |
| :- | :- |
| Official MCP Registry | Section 10. Aggregators are expected to pull from it [REG-ABOUT]. |
| `modelcontextprotocol/servers` README | Third-party list **retired**; use the Registry [MCP-SERVERS]. |
| Anthropic directory (claude.ai) | Portal `claude.ai/directory/manage`; paid plan required; "Plugin bundle" or "MCP connector" [CL-PUB]. **`.mcpb` desktop extension listings are deprecated**; a local server must be inside a plugin bundle [CL-PUB]. Run `claude plugin validate <dir> --strict` first [CC-PUB]. |
| Claude Code own marketplace | A repo with `.claude-plugin/marketplace.json`, no review [CC-MK]. `claude-plugins-official` does not take portal submissions [CC-PUB]. |
| OpenAI (ChatGPT + Codex) plugin directory | Upload a ZIP at `platform.openai.com/plugins`; verified identity; review [CX-SUB]. **Local stdio MCP plugins ("desktop-only") are limited to approved partners** [CX-DESK]. Own marketplaces: `codex plugin marketplace add owner/repo` [CX-CLI]. |
| Cursor Marketplace | Submit repo link at `cursor.com/marketplace/publish`; all plugins must be open source; manual review of each version [CU-PL] [CU-PR]. |
| Antigravity Marketplace | Curated Google and partner plugins [AG-MK]; publishing goes through a partner intake form or a Google partner contact [AG-BP]. Open self-serve submission: UNVERIFIED. |
| Gemini CLI extension gallery | Public repo with the GitHub topic `gemini-cli-extension`; crawled daily; must pass validation [GM-REL]. |
| Docker MCP Registry | PR adding `servers/<name>/server.yaml`; Dockerfile for local servers; permissive license (MIT/Apache; not GPL); Docker team review [DOCKER]. |
| Cline MCP Marketplace | GitHub issue with repo URL, 400x400 PNG logo and reason, after testing install from the README [CLINE]. |
| awesome-mcp-servers | PR; **requires a Glama listing backlink** [AWESOME]. |
| Glama | Has an "Add Server" action [GLAMA]; submission rules UNVERIFIED. |
| mcp.so | Paid submission (USD 69 or 99) [MCPSO]. |
| PulseMCP | Submissions paused (notice dated 2026-09-03); says it will ingest from the official Registry [PULSE]. |
| Smithery | Current submission rules UNVERIFIED (the docs URL tried returned 404). |
| skills.sh | Leaderboard built from anonymous telemetry of `npx skills add <owner/repo>` installs; no submission step documented [SKILLSSH]. |
| `anthropics/skills` | Usable as a Claude Code marketplace [ANTH-SK]; rules for third-party contributions UNVERIFIED. |

Portable skill format [AGSKILLS]: `SKILL.md` with `name` (1-64 characters, lowercase letters, digits, hyphens; no leading/trailing hyphen) and `description` (1-1024); optional `license`, `compatibility`, `metadata`, `allowed-tools`.

---

## Sources

- CC-H: <https://code.claude.com/docs/en/hooks>
- CC-M: <https://code.claude.com/docs/en/mcp>
- CC-MEM: <https://code.claude.com/docs/en/memory>
- CC-S: <https://code.claude.com/docs/en/skills>
- CC-PL: <https://code.claude.com/docs/en/plugins/overview>
- CC-MK: <https://code.claude.com/docs/en/plugins/create-marketplace>
- CC-PUB: <https://code.claude.com/docs/en/plugins/publish>
- CL-PUB: <https://claude.com/docs/directory/publish>
- CL-PS: <https://claude.com/docs/plugins/platform-support>
- CX-H: <https://learn.chatgpt.com/docs/hooks>
- CX-M: <https://learn.chatgpt.com/docs/extend/mcp?surface=cli>
- CX-CLI: <https://learn.chatgpt.com/docs/developer-commands?surface=cli>
- CX-A: <https://learn.chatgpt.com/docs/agent-configuration/agents-md>
- CX-S: <https://learn.chatgpt.com/docs/build-skills>
- CX-SRC: <https://github.com/openai/codex/blob/main/codex-rs/hooks/src/engine/output_parser.rs>
- CX-PB: <https://developers.openai.com/plugins/build/plugins>
- CX-SUB: <https://developers.openai.com/plugins/deploy/submission>
- CX-DESK: <https://developers.openai.com/plugins/deploy/desktop-only>
- AG-M: <https://antigravity.google/docs/mcp/>
- AG-H: <https://antigravity.google/docs/hooks/>
- AG-R: <https://antigravity.google/docs/rules/>
- AG-D: <https://antigravity.google/docs/customization-discovery/>
- AG-S: <https://antigravity.google/docs/skills/>
- AG-P: <https://antigravity.google/docs/plugins/>
- AG-BP: <https://antigravity.google/docs/build-plugins/>
- AG-MK: <https://antigravity.google/docs/marketplace/>
- GM-README: <https://github.com/google-gemini/gemini-cli/blob/main/README.md>
- GM-M: <https://github.com/google-gemini/gemini-cli/blob/main/docs/tools/mcp-server.md>
- GM-C: <https://github.com/google-gemini/gemini-cli/blob/main/docs/reference/configuration.md>
- GM-MD: <https://github.com/google-gemini/gemini-cli/blob/main/docs/cli/gemini-md.md>
- GM-H: <https://github.com/google-gemini/gemini-cli/blob/main/docs/hooks/index.md>
- GM-HR: <https://github.com/google-gemini/gemini-cli/blob/main/docs/hooks/reference.md>
- GM-T: <https://github.com/google-gemini/gemini-cli/blob/main/docs/cli/trusted-folders.md>
- GM-S: <https://github.com/google-gemini/gemini-cli/blob/main/docs/cli/skills.md>
- GM-REL: <https://github.com/google-gemini/gemini-cli/blob/main/docs/extensions/releasing.md>
- OC-M: <https://opencode.ai/docs/mcp-servers/>
- OC-C: <https://opencode.ai/docs/config/>
- OC-I: <https://opencode.ai/docs/instructions/>
- OC-S: <https://opencode.ai/docs/skills/>
- OC-PL: <https://opencode.ai/docs/plugins/>
- OC-PS: <https://opencode.ai/docs/build/plugins/server/>
- OC-PM: <https://opencode.ai/docs/build/plugins/migrate-v1/>
- OC-MIG: <https://opencode.ai/docs/migrate-v1/>
- CU-H: <https://docs.grok.com/build/agents-window/hooks>
- CU-M: <https://docs.grok.com/build/agents-window/mcp>
- CU-IL: <https://docs.grok.com/build/agents-window/mcp/install-links>
- CU-R: <https://docs.grok.com/build/agents-window/rules>
- CU-S: <https://docs.grok.com/build/agents-window/skills>
- CU-3P: <https://docs.grok.com/build/agents-window/reference/third-party-hooks>
- CU-PL: <https://docs.grok.com/build/agents-window/plugins>
- CU-PR: <https://docs.grok.com/build/agents-window/reference/plugins>
- VS-M: <https://code.visualstudio.com/docs/agent-customization/mcp-servers>
- VS-MR: <https://code.visualstudio.com/docs/agents/reference/mcp-configuration>
- VS-MT: <https://code.visualstudio.com/docs/agents/run/manage-mcp-servers>
- VS-H: <https://code.visualstudio.com/docs/agent-customization/hooks>
- VS-I: <https://code.visualstudio.com/docs/agent-customization/custom-instructions>
- VS-SR: <https://code.visualstudio.com/docs/agents/reference/agent-skills-reference>
- GH-H: <https://docs.github.com/en/copilot/reference/hooks-reference>
- GH-M: <https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-mcp-servers>
- MCPIO-L: <https://modelcontextprotocol.io/docs/develop/connect-local-servers>
- MCPB: <https://github.com/modelcontextprotocol/mcpb>
- PYPI-MCP: <https://pypi.org/pypi/mcp/json>
- PYSDK: <https://github.com/modelcontextprotocol/python-sdk>
- REG-Q: <https://modelcontextprotocol.io/registry/quickstart>
- REG-T: <https://modelcontextprotocol.io/registry/package-types>
- REG-AUTH: <https://modelcontextprotocol.io/registry/authentication>
- REG-GHA: <https://modelcontextprotocol.io/registry/github-actions>
- REG-ABOUT: <https://modelcontextprotocol.io/registry/about>
- PYPI-PEND: <https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/>
- PYPI-USE: <https://docs.pypi.org/trusted-publishers/using-a-publisher/>
- MCP-SERVERS: <https://github.com/modelcontextprotocol/servers/blob/main/CONTRIBUTING.md>
- DOCKER: <https://github.com/docker/mcp-registry/blob/main/CONTRIBUTING.md>
- CLINE: <https://github.com/cline/mcp-marketplace>
- AWESOME: <https://github.com/punkpeye/awesome-mcp-servers/blob/main/CONTRIBUTING.md>
- GLAMA: <https://glama.ai/mcp/servers>
- MCPSO: <https://mcp.so/submit>
- PULSE: <https://www.pulsemcp.com/submit>
- SKILLSSH: <https://skills.sh/docs>
- ANTH-SK: <https://github.com/anthropics/skills>
- AGSKILLS: <https://agentskills.io/specification>

Note on method: for Gemini CLI, VS Code, the MCP Registry and the skill specification, the Markdown source in the project's official GitHub repository was read; the links above point to it or to the corresponding published page, and published pages can differ slightly from the repository's main branch.

[CC-H]: https://code.claude.com/docs/en/hooks
[CC-M]: https://code.claude.com/docs/en/mcp
[CC-MEM]: https://code.claude.com/docs/en/memory
[CC-S]: https://code.claude.com/docs/en/skills
[CC-PL]: https://code.claude.com/docs/en/plugins/overview
[CC-MK]: https://code.claude.com/docs/en/plugins/create-marketplace
[CC-PUB]: https://code.claude.com/docs/en/plugins/publish
[CL-PUB]: https://claude.com/docs/directory/publish
[CL-PS]: https://claude.com/docs/plugins/platform-support
[CX-H]: https://learn.chatgpt.com/docs/hooks
[CX-M]: https://learn.chatgpt.com/docs/extend/mcp?surface=cli
[CX-CLI]: https://learn.chatgpt.com/docs/developer-commands?surface=cli
[CX-A]: https://learn.chatgpt.com/docs/agent-configuration/agents-md
[CX-S]: https://learn.chatgpt.com/docs/build-skills
[CX-SRC]: https://github.com/openai/codex/blob/main/codex-rs/hooks/src/engine/output_parser.rs
[CX-PB]: https://developers.openai.com/plugins/build/plugins
[CX-SUB]: https://developers.openai.com/plugins/deploy/submission
[CX-DESK]: https://developers.openai.com/plugins/deploy/desktop-only
[AG-M]: https://antigravity.google/docs/mcp/
[AG-H]: https://antigravity.google/docs/hooks/
[AG-R]: https://antigravity.google/docs/rules/
[AG-D]: https://antigravity.google/docs/customization-discovery/
[AG-S]: https://antigravity.google/docs/skills/
[AG-P]: https://antigravity.google/docs/plugins/
[AG-BP]: https://antigravity.google/docs/build-plugins/
[AG-MK]: https://antigravity.google/docs/marketplace/
[GM-README]: https://github.com/google-gemini/gemini-cli/blob/main/README.md
[GM-M]: https://github.com/google-gemini/gemini-cli/blob/main/docs/tools/mcp-server.md
[GM-C]: https://github.com/google-gemini/gemini-cli/blob/main/docs/reference/configuration.md
[GM-MD]: https://github.com/google-gemini/gemini-cli/blob/main/docs/cli/gemini-md.md
[GM-H]: https://github.com/google-gemini/gemini-cli/blob/main/docs/hooks/index.md
[GM-HR]: https://github.com/google-gemini/gemini-cli/blob/main/docs/hooks/reference.md
[GM-T]: https://github.com/google-gemini/gemini-cli/blob/main/docs/cli/trusted-folders.md
[GM-S]: https://github.com/google-gemini/gemini-cli/blob/main/docs/cli/skills.md
[GM-REL]: https://github.com/google-gemini/gemini-cli/blob/main/docs/extensions/releasing.md
[OC-M]: https://opencode.ai/docs/mcp-servers/
[OC-C]: https://opencode.ai/docs/config/
[OC-I]: https://opencode.ai/docs/instructions/
[OC-S]: https://opencode.ai/docs/skills/
[OC-PL]: https://opencode.ai/docs/plugins/
[OC-PS]: https://opencode.ai/docs/build/plugins/server/
[OC-PM]: https://opencode.ai/docs/build/plugins/migrate-v1/
[OC-MIG]: https://opencode.ai/docs/migrate-v1/
[CU-H]: https://docs.grok.com/build/agents-window/hooks
[CU-M]: https://docs.grok.com/build/agents-window/mcp
[CU-IL]: https://docs.grok.com/build/agents-window/mcp/install-links
[CU-R]: https://docs.grok.com/build/agents-window/rules
[CU-S]: https://docs.grok.com/build/agents-window/skills
[CU-3P]: https://docs.grok.com/build/agents-window/reference/third-party-hooks
[CU-PL]: https://docs.grok.com/build/agents-window/plugins
[CU-PR]: https://docs.grok.com/build/agents-window/reference/plugins
[VS-M]: https://code.visualstudio.com/docs/agent-customization/mcp-servers
[VS-MR]: https://code.visualstudio.com/docs/agents/reference/mcp-configuration
[VS-MT]: https://code.visualstudio.com/docs/agents/run/manage-mcp-servers
[VS-H]: https://code.visualstudio.com/docs/agent-customization/hooks
[VS-I]: https://code.visualstudio.com/docs/agent-customization/custom-instructions
[VS-SR]: https://code.visualstudio.com/docs/agents/reference/agent-skills-reference
[GH-H]: https://docs.github.com/en/copilot/reference/hooks-reference
[GH-M]: https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-mcp-servers
[MCPIO-L]: https://modelcontextprotocol.io/docs/develop/connect-local-servers
[MCPB]: https://github.com/modelcontextprotocol/mcpb
[PYPI-MCP]: https://pypi.org/pypi/mcp/json
[PYSDK]: https://github.com/modelcontextprotocol/python-sdk
[REG-Q]: https://modelcontextprotocol.io/registry/quickstart
[REG-T]: https://modelcontextprotocol.io/registry/package-types
[REG-AUTH]: https://modelcontextprotocol.io/registry/authentication
[REG-GHA]: https://modelcontextprotocol.io/registry/github-actions
[REG-ABOUT]: https://modelcontextprotocol.io/registry/about
[PYPI-PEND]: https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/
[PYPI-USE]: https://docs.pypi.org/trusted-publishers/using-a-publisher/
[MCP-SERVERS]: https://github.com/modelcontextprotocol/servers/blob/main/CONTRIBUTING.md
[DOCKER]: https://github.com/docker/mcp-registry/blob/main/CONTRIBUTING.md
[CLINE]: https://github.com/cline/mcp-marketplace
[AWESOME]: https://github.com/punkpeye/awesome-mcp-servers/blob/main/CONTRIBUTING.md
[GLAMA]: https://glama.ai/mcp/servers
[MCPSO]: https://mcp.so/submit
[PULSE]: https://www.pulsemcp.com/submit
[SKILLSSH]: https://skills.sh/docs
[ANTH-SK]: https://github.com/anthropics/skills
[AGSKILLS]: https://agentskills.io/specification
