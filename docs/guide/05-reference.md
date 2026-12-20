# Reference

## MCP tools

Transport is stdio. Protocol versions 2024-11-05 to 2025-11-25 are accepted.

| Tool | Writes | Arguments (required in **bold**) |
| --- | --- | --- |
| `get_context` | no | `path` or `project`, `agent`, `session_id` |
| `save_checkpoint` | adds | **`agent`**, `path` or `project`, `session_id`, `based_on`, `objective`, `phase`, `next_action`, `status`, `completed`, `files`, `decisions`, `verification`, `problems`, `pending`, `acceptance`, `approvals`, `resolved` |
| `list_projects` | no | none |
| `get_history` | no | **`project`**, `limit`, `offset` |
| `list_sessions` | no | `project` |
| `search_memory` | no | **`query`**, `project`, `limit`, `offset` |
| `read_note` | no | **`project`**, **`note`** |
| `write_note` | can overwrite | **`project`**, **`note`**, **`content`**, `mode` (`create`, `append`, `replace`), `base_revision` |
| `update_section` | can overwrite | **`project`**, **`note`**, **`heading`**, **`content`**, **`base_revision`** |

Failures come back as tool results with `isError: true` and a message saying what to do. Unknown arguments are rejected. Each project's state is also a resource: `leafbaton://project/NAME/state`.

Flags: `leafbaton mcp --read-only` hides the writing tools. `leafbaton mcp --project NAME` restricts every tool to one project.

## Command line

| Command | Purpose |
| --- | --- |
| `init` | create configuration and vault (`--vault`, `--root`, `--yes`) |
| `setup` | connect agents (`--agent`, `--all`, `--dry-run`, `--yes`) |
| `uninstall` | remove what setup added (`--agent`, `--all`, `--dry-run`) |
| `doctor` | configuration checks, and when each agent's hooks and MCP calls were last seen |
| `status`, `projects`, `sessions` | what is connected and recorded |
| `context [folder]` | print what an agent would receive |
| `register [folder]` | register a project now (`--name`) |
| `checkpoint` | save a checkpoint from JSON on standard input |
| `search WORDS` | search notes (`--project`) |
| `sync` | apply queued checkpoints and redraw notes |
| `verify` | check links, secrets, hand edits and queued work |
| `backup`, `restore ARCHIVE FOLDER` | see Operations |
| `disable`, `enable` | switch hooks and writes off and on |
| `demo` | create the synthetic RedOrbit project |
| `mcp`, `hook` | used by agents |

## Configuration

`~/.config/leafbaton/config.json` (Windows: `%APPDATA%\leafbaton`). Override the folder with `LEAFBATON_CONFIG_DIR`.

```json
{ "vault": "/home/you/leafbaton-vault", "roots": ["/home/you/projects"], "exclude": [] }
```

| Key | Default | Meaning |
| --- | --- | --- |
| `vault` | required | Markdown folder |
| `roots` | `[]` | folders whose projects may be registered |
| `exclude` | `[]` | folders inside the roots to ignore |
| `state` | `~/.local/state/leafbaton` | records, queue, locks, search index |
| `backups` | next to the state folder, `leafbaton-backups` | backup archives |
| `keep_backups` | `7` | how many to keep |
| `stale_hours` | `6` | when a silent session counts as stale |
| `read_only` | `false` | no writes at all from agents |

## Vault structure

```
vault/
  Dashboard.md                  all projects and connected sessions
  Projects/<name>/
    Overview.md                 yours after creation
    Agent Handoff.md            yours; standing notes for the next agent
    State.md                    generated from checkpoints
    Sessions/<date> <agent> <id>.md
```

Generated files end their own part with a marker line. Text below it is kept. If you edit above it, Leafbaton stops overwriting that file and writes `<name> (pending update).md` beside it.
