# Competitive analysis: local-first shared project memory for coding agents

Researched 2026-12-20. "The proposed tool" means an open-source, local-first MCP server that keeps shared project memory in Markdown (Obsidian-compatible), with structured checkpoints, agent handoffs, lifecycle hooks and concurrency-safe writes.

**Method.** Repository metadata, releases and issue lists came from the GitHub REST API; package data from PyPI and npm. Links point to the matching repository or issue pages. Where only an issue title was read, only the title is reported. Nothing was installed or benchmarked. "Not documented" means not found in the page cited, not proven absent. Stars are omitted because they say little about fit.

## Summary

- The core pitch is **not** new. [Basic Memory](https://github.com/basicmachines-co/basic-memory) already offers Markdown memory, lifecycle hooks for Claude Code and Codex, structured checkpoint notes and optional mandatory revision checks.
- The room left is narrower: a small, permissively licensed, offline-by-default tool where plain files are the only store, safety checks are on by default, and handoffs are a first-class protocol across agents, including those with weak hook support.

## 1. Closest competitors

### Basic Memory
- **What:** Markdown notes are the source of truth, with a database index and file watcher ([docs](https://docs.basicmemory.com/reference/technical-information)). Obsidian reads and writes the same files ([README](https://github.com/basicmachines-co/basic-memory#readme)).
- **Install / licence / release:** `uv tool install basic-memory`; AGPL-3.0; [v1.1.0, 2026-12-06](https://github.com/basicmachines-co/basic-memory/releases/tag/v1.1.0). Active.
- **Hooks:** SessionStart briefing and PreCompact checkpoint for [Claude Code](https://github.com/basicmachines-co/basic-memory/tree/main/plugins/claude-code). The [Codex plugin](https://github.com/basicmachines-co/basic-memory/tree/main/plugins/codex) asks for an agent-written checkpoint after compaction. Both have `bm-checkpoint` and `bm-orient` skills and note schemas. The README also covers Antigravity MCP setup.
- **Concurrency:** `expected_checksum` on edits, and a `require_note_checksum` setting, off by default, that refuses unpinned changes to existing notes ([doc](https://github.com/basicmachines-co/basic-memory/blob/main/docs/REQUIRE-CHECKSUM.md), [#2212](https://github.com/basicmachines-co/basic-memory/issues/2212)).
- **Open issues:** deleted note text remains in the local SQLite file ([#2405](https://github.com/basicmachines-co/basic-memory/issues/2405)); telling external restores from stale observations is unresolved ([#2130](https://github.com/basicmachines-co/basic-memory/issues/2130)); search misses Russian inflections ([#2364](https://github.com/basicmachines-co/basic-memory/issues/2364)).
- **Privacy:** anonymous cloud-promo and login events are sent to Umami; `BASIC_MEMORY_NO_PROMOS=1` disables promos and telemetry ([README, Telemetry](https://github.com/basicmachines-co/basic-memory#telemetry)). A paid cloud tier is promoted; local use does not require it.

### claude-mem
- **What:** hooks capture tool activity; a second "observer" model turns it into observations stored in SQLite, injected at the next session. Supports many agents including Claude Code, Codex and Antigravity CLI ([README](https://github.com/thedotmack/claude-mem#readme)).
- **Install / licence / release:** `npx claude-mem install`; Apache-2.0; [v17.16.1, 2026-12-20](https://github.com/thedotmack/claude-mem/releases/tag/v17.16.1). Very active.
- **Privacy:** local store; cloud sync opt-in; anonymous analytics **on by default**; `<private>` blocks are stripped from automatic capture (README).
- **Open issues:** promotional text injected into model context through hook output ([#6517](https://github.com/thedotmack/claude-mem/issues/6517)); leaked threads driving a Windows worker to many cores ([#7399](https://github.com/thedotmack/claude-mem/issues/7399)).
- **Limits:** memory lives in a database rather than editable Markdown; runs a background worker and spends model calls on summarising.

### Beads
- **What:** dependency-aware issue graph and memory for agents, stored in Dolt, a version-controlled SQL database. `bd remember`, `bd prime`, atomic task claiming; `bd setup` installs Claude Code and Codex integrations ([README](https://github.com/gastownhall/beads#readme)).
- **Install / licence / release:** Homebrew, npm or script; MIT; [v1.4.0, 2026-12-10](https://github.com/gastownhall/beads/releases/tag/v1.4.0). Very active.
- **Concurrency:** the default embedded mode is single-writer; multiple concurrent writers need server mode (README).
- **Open issues:** concurrent writers commit Dolt conflict artifacts ([#8590](https://github.com/gastownhall/beads/issues/8590)); read-only embedded opens wait for an exclusive lock ([#8814](https://github.com/gastownhall/beads/issues/8814)). Upgrading needs a one-way schema migration (README).

### MCP Agent Mail
- **What:** agent identities, inboxes, searchable threads and advisory file leases, backed by Git and SQLite. The [Python version](https://github.com/Dicklesworthstone/mcp_agent_mail) is superseded; the [Rust version](https://github.com/Dicklesworthstone/mcp_agent_mail_rust) documents a pre-commit guard. Open issues: not reviewed for Rust; the Python repo reports none, which may reflect its retirement (unverified).
- **Install / release:** shell installer; [Rust v0.3.41, 2026-11-21](https://github.com/Dicklesworthstone/mcp_agent_mail_rust/releases/tag/v0.3.41).
- **Licence:** MIT **plus a rider** denying all rights to OpenAI, Anthropic and anyone acting on their behalf ([LICENSE](https://github.com/Dicklesworthstone/mcp_agent_mail/blob/main/LICENSE)). It restricts fields of use, so treat it as not OSI open source and get legal advice before reusing anything.
- **Limits:** leases are advisory. The Python installer can replace an existing `bd` with a different tracker unless `--skip-beads` is passed (Python README).

## 2. Obsidian MCP servers

| Server | How it works | Licence, latest release | Notes |
|---|---|---|---|
| [MCPVault](https://github.com/bitbonsai/mcpvault) | `npx @bitbonsai/mcpvault <vault>`; direct files, Obsidian not needed | MIT, [v0.19.1, 2026-12-14](https://github.com/bitbonsai/mcpvault/releases/tag/v0.19.1) | General vault tools with BM25 search and path guards |
| [cyanheads/obsidian-mcp-server](https://github.com/cyanheads/obsidian-mcp-server) | `npx`; needs the Local REST API plugin | Apache-2.0, [v3.10.1, 2026-12-15](https://github.com/cyanheads/obsidian-mcp-server/releases/tag/v3.10.1) | Surgical section/frontmatter edits, folder permissions |
| [mcp-obsidian](https://github.com/MarkusPfundstein/mcp-obsidian) | `uvx`; needs the Local REST API plugin | MIT, no GitHub release; last push 2026-08-31 | Maintenance concern raised in open issue [#90](https://github.com/MarkusPfundstein/mcp-obsidian/issues/90) |
| [Local REST API plugin](https://github.com/coddingtonbear/obsidian-local-rest-api) | Obsidian plugin with a **built-in MCP server** and conditional writes (ETag / `ifMatch`) | MIT, [5.6.0, 2026-11-27](https://github.com/coddingtonbear/obsidian-local-rest-api/releases/tag/5.6.0) | Needs Obsidian running; API key and local certificate |

- **MCPVault concurrency:** temp-file-plus-rename writes and per-path locks, but the source says `instance-local locks only, add cross-process coordination if shared-vault writers need it` ([filesystem.ts](https://github.com/bitbonsai/mcpvault/blob/main/src/filesystem.ts), main on 2026-12-20). Two agents usually mean two processes. Hooks, checkpoints and handoffs are not documented in its README.
- **MCPVault open issues:** `move_note` leaves wikilinks pointing at the old name ([#274](https://github.com/bitbonsai/mcpvault/issues/274)); symlinked notes ([#73](https://github.com/bitbonsai/mcpvault/issues/73)); HTTP transport ([#49](https://github.com/bitbonsai/mcpvault/issues/49)).
- **cyanheads open issues (titles):** reads fail in wrong-case or dot folders ([#201](https://github.com/cyanheads/obsidian-mcp-server/issues/201)); list resume skips notes after a deletion ([#200](https://github.com/cyanheads/obsidian-mcp-server/issues/200)).
- **mcp-obsidian open issues (titles):** `patch_content` timeouts and validation errors ([#9](https://github.com/MarkusPfundstein/mcp-obsidian/issues/9)); broken Markdown structure ([#5](https://github.com/MarkusPfundstein/mcp-obsidian/issues/5)).
- The official [Obsidian CLI](https://obsidian.md/help/cli) also requires the app to be running.

## 3. Official MCP reference Memory server

- **What:** knowledge graph of entities, relations and observations in one JSONL file ([README](https://github.com/modelcontextprotocol/servers/tree/main/src/memory)).
- **Install / licence / release:** `npx -y @modelcontextprotocol/server-memory`; the repo is [moving from MIT to Apache-2.0](https://github.com/modelcontextprotocol/servers/blob/main/LICENSE); [npm 2.2.4, 2026-12-18](https://www.npmjs.com/package/@modelcontextprotocol/server-memory).
- **Concurrency:** atomic saves plus a cross-process lock file with stale-lock recovery; unsafe on network filesystems that do not honour exclusive creation (README). This followed a now-closed lost-write bug ([#4797](https://github.com/modelcontextprotocol/servers/issues/4797)).
- **Limits:** every write rewrites the whole file and every read loads it (README). The default file location can be deleted by package updates. Open issues matching "memory" were dependency upgrades only. Not Markdown; no hooks, checkpoints or handoffs documented.

## 4. General agent memory systems

| System | What and install | Licence, latest release | Limits for this use |
|---|---|---|---|
| [mem0](https://github.com/mem0ai/mem0) | Memory library, self-hosted server, cloud; `pip`/`npm`/Docker | Apache-2.0, [PyPI 2.2.1, 2026-09-25](https://pypi.org/project/mem0ai/) | Vector store, not Markdown. Open: concurrent writes corrupt a Qdrant index ([#4892](https://github.com/mem0ai/mem0/issues/4892)); silent loss on partial embedding failure ([#5245](https://github.com/mem0ai/mem0/issues/5245)). Telemetry unverified |
| OpenMemory MCP (was in mem0) | [Removed from the monorepo](https://github.com/mem0ai/mem0/commits/main/openmemory), 2026-07-29 | n/a | The name now belongs to a [session-porting CLI](https://github.com/mem0ai/openmemory) |
| [Cognee](https://github.com/topoteretes/cognee) | Graph and vector memory; `uv pip install cognee`; Claude Code and Codex plugins | Apache-2.0, [v1.6.17, 2026-12-18](https://github.com/topoteretes/cognee/releases/tag/v1.6.17) | Telemetry **on by default**; SQLite, LanceDB and Ladybug stores; stop it before copying them ([config](https://docs.cognee.ai/setup-configuration/overview)) |
| [Letta Code](https://github.com/letta-ai/letta-code) | Full agent harness (successor to the Letta server); `npm i -g @letta-ai/letta-code` | Apache-2.0, [v0.34.110, 2026-12-20](https://github.com/letta-ai/letta-code/releases) | Git-backed memory files ([docs](https://docs.letta.com/letta-code/memory)); it is its own agent, not a memory layer for others. Cross-agent write handling not documented there |

Open issues for Cognee and Letta Code were not reviewed.

## 5. Handoff tools

Open issues were not reviewed for any tool in this section.

**Shared-state MCP servers**
- [remember](https://github.com/avidianity/remember): Apache-2.0, [v0.3.1, 2026-09-30](https://github.com/avidianity/remember/releases); shell installer. SQLite, scoped memories, task briefs with **revision-checked writes**, agent presence and messaging. Very close in intent; not Markdown.
- [shared-memory-mcp](https://github.com/gamazyn/shared-memory-mcp): MIT, no GitHub release, last push 2026-07-15; from source with npm. JSON store, structured handoffs with acknowledge/reopen, atomic writes, process lock, optional redaction. Its handoff lifecycle is worth studying.
- Smaller: [agent-memory-engine](https://github.com/Ninadnj/agent-memory-engine), [shared-agent-memory](https://github.com/dan-calin/shared-agent-memory), [all-agent-shared-memory](https://github.com/phemonenon-sys/all-agent-shared-memory) (all MIT; the last keeps a `MEMORY.md`). The category is crowded.

**Transcript porters** convert or resume sessions rather than keep curated project memory.
- [cli-continues](https://github.com/yigitkonur/cli-continues): MIT, last push 2026-05-07.
- [cross_agent_session_resumer](https://github.com/Dicklesworthstone/cross_agent_session_resumer): MIT plus the same kind of rider, v0.5.0, 2026-11-21.
- [agent-session-bridge](https://github.com/connectwithprakash/agent-session-bridge): MIT, v0.5.0, 2026-08-03.
- [mem0ai/openmemory](https://github.com/mem0ai/openmemory): MIT, beta, install script.

## 6. Local-first knowledge tools

These are front ends for humans and can sit on the same files; none is a handoff protocol.
- [Obsidian](https://obsidian.md/help/cli): app plus CLI; its app licence was not checked.
- [Logseq](https://github.com/logseq/logseq/releases): AGPL-3.0; desktop 2.0.4 beta (DB version), released 04 Dec.
- [Foam](https://github.com/foambubble/foam): MIT VS Code extension; latest release date unverified.

## 7. Interoperability and host constraints

[AGENTS.md](https://agents.md/) is stewarded by the Agentic AI Foundation under the Linux Foundation and read by many agents. It carries instructions, not live state.

| Host | Instruction files | Hooks relevant to memory |
|---|---|---|
| Claude Code | `CLAUDE.md`; by default reads `AGENTS.md` only if no `CLAUDE.md` applies ([docs](https://code.claude.com/docs/en/memory)). Has its own auto memory | [SessionStart injects context; PreCompact output steers the summary; SessionEnd shares a 1.5 s budget](https://code.claude.com/docs/en/hooks) |
| Codex CLI | `AGENTS.md`, [32 KiB combined default](https://learn.chatgpt.com/docs/agent-configuration/agents-md). [Built-in memories](https://learn.chatgpt.com/docs/customization/memories) off by default | [SessionStart injects; PreCompact cannot; new or changed hooks need trust review](https://learn.chatgpt.com/docs/hooks) |
| Antigravity | `AGENTS.md`/`GEMINI.md`, [24 KB per file](https://antigravity.google/docs/rules.md) | [SessionStart, PreInvocation, Stop and others](https://antigravity.google/docs/hooks.md); no compaction event listed. A [user report](https://discuss.ai.google.dev/t/stop-and-posttooluse-hooks-in-agents-hooks-json-never-fire-antigravity-ide-1-107-0-windows/178288) of IDE hooks not firing (2026-08-14, v1.107.0, possibly stale) has no confirmed fix in the thread; a reply suggested upgrading to 2.5.5 |
| Gemini CLI | See [docs](https://geminicli.com/docs/hooks/) | SessionStart can inject. The same page says unpaid and Google One users were moved to Antigravity CLI on 2026-06-18 |

## 8. Comparison

This analysis was written before Leafbaton was built; "the proposed tool" below means Leafbaton. "Opt." = optional or off by default. "n/d" = not documented in the sources read.

| Tool | Human-readable store | Auto context via hooks | Checkpoint / handoff | Cross-process write safety | Telemetry default | Licence |
|---|---|---|---|---|---|---|
| Basic Memory | Markdown + DB index | Yes (Claude Code, Codex) | Checkpoint notes | Checksums; mandatory is opt. | Promo events on | AGPL-3.0 |
| claude-mem | No (SQLite) | Yes, many hosts | Automatic summaries | n/d | On | Apache-2.0 |
| Beads | No (Dolt) | Yes | Task graph, claims | Server mode for concurrency | n/d | MIT |
| Agent Mail | Markdown messages + SQLite | n/d | Messages, leases | Advisory leases | n/d | MIT + rider |
| MCPVault | Markdown | n/d | n/d | In-process locks only | n/d | MIT |
| MCP Memory | JSONL | n/d | n/d | Lock file | n/d | MIT/Apache-2.0 |
| remember | No (SQLite) | n/d | Task briefs, inbox | Revision checks | n/d | Apache-2.0 |
| Cognee | No | Yes (plugins) | Session memory | n/d | On | Apache-2.0 |
| *Leafbaton (this project)* | Markdown + JSON state | Claude Code; others partly verified | Checkpoints and handoffs | Lock + revision checks | None | MIT |

## 9. Where existing tools are better

- **Basic Memory** is actively maintained (v1.1.0 on 2026-12-06, pushes through 2026-12-18). It has semantic and full-text search, a knowledge graph, note schemas, shipped hook plugins (not run here), checksum enforcement, team and cloud sync, and documented setup for far more clients. For most people who want "Markdown memory for agents", it is the sensible choice today. An honest alternative to a new project is to contribute to it.
- **claude-mem** captures automatically, with no discipline required from the agent or user, supports far more hosts, and ships a web view. Curated checkpoints are lost if nobody writes them.
- **Beads** is much better at multi-agent task coordination: dependencies, "ready" work, atomic claims, history and merge across machines.
- **Agent Mail** and **remember** support live agent-to-agent messaging and, for Agent Mail, file leases. The proposed tool does neither unless designed to.
- **MCPVault** and **cyanheads** offer richer general vault editing. The Obsidian plugin can apply edits through the running app.
- **Databases** (SQLite, Dolt) give transactions, indexing and scale that a folder of Markdown files does not. Plain files make multi-note atomicity and fast search genuinely harder.
- **Built-in memory** in Claude Code and Codex needs no install.

## 10. Gaps and differentiation

These were design goals written before implementation, not claims of uniqueness. Not all are built: handoffs are not addressed or acknowledged, and there is no import from other layouts. The README states what exists.

1. **Safe by default.** Require a base revision for every change to an existing note. Basic Memory and remember show the mechanism exists; Basic Memory leaves it off by default.
2. **Real multi-process safety on plain files.** Hold a cross-process lock around compare-and-write, then atomically rename. Recover stale locks; say plainly that network and sync folders are not covered. Test with concurrent server processes. Editors and Obsidian do not take the lock, so detect external edits by content hash.
3. **Files as the only source of truth.** Any index is disposable and deleting a note removes its text from derived data. Keep reads and writes incremental.
4. **No network by default.** No telemetry, promos, accounts or model calls. Never put advertising or imperative text into model context.
5. **Permissive licence** (MIT or Apache-2.0), unlike AGPL Basic Memory.
6. **Handoff as a protocol:** versioned schema with goal, state, verification evidence, open errors, next action, git branch and commit; addressed, acknowledged and checked for drift on resume. Keep it readable as ordinary Markdown.
7. **Tiered host support:** hooks where they work, an `AGENTS.md` pointer plus an MCP tool where they do not. Publish a tested host/version matrix. Never rely on session end to save.
8. **Small injected context:** a bounded brief with links, framed as facts, not the whole vault.
9. **Easy removal and migration:** dry-run installer that does not replace other tools; import from Basic Memory-style Markdown.

**Open risks.** Basic Memory could flip its defaults and close much of the gap. Vendors are adding built-in memory and session import. Search was not exhaustive, so other projects may already combine these properties. Demand for a minimal, strict alternative is **unverified**.
