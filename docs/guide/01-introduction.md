# Introduction

Leafbaton is a local-first MCP server that gives AI coding agents persistent, shared project memory through Markdown and Obsidian-compatible vaults. It allows developers to switch between different coding agents without repeatedly explaining their projects.

## The problem

Each coding agent keeps its own history. When you move from one to another, or start a fresh session, you re-explain what was built, why, what is broken and what comes next. Notes you keep by hand drift out of date, and two agents editing the same file can silently overwrite each other.

## What it does

- Keeps one **state** per project: objective, phase, completed work, decisions, verification results, open problems, pending tasks and the next action.
- Gives that state to the next agent, automatically where the client has hooks, or through an MCP tool call where it does not.
- Records what hooks can observe without any model: files edited, test commands and whether they failed, git branch and commit, session status.
- Stores everything as Markdown you can read, search and edit, with or without Obsidian.
- Protects concurrent work: locks, atomic writes and revision checks.

It does **not** summarise conversations, call any model, or send anything over the network.

## Is it for you?

Markdown memory for agents is not a new idea. [Basic Memory](https://github.com/basicmachines-co/basic-memory) offers Markdown notes, hooks for several agents and much richer search and knowledge-graph features, and may suit you better. Leafbaton is deliberately small: no dependencies, no database as a source of truth, no telemetry, MIT licensed, and built around handoffs with conflict checks. See [the comparison](../research/competitive-analysis.md).

## Architecture

```mermaid
flowchart LR
  A[Claude Code] -- MCP stdio --> S[leafbaton mcp]
  B[Codex CLI] -- MCP stdio --> S
  C[Other MCP clients] -- MCP stdio --> S
  A -- lifecycle hooks --> H[leafbaton hook]
  B -- lifecycle hooks --> H
  S --> E[memory engine: locks, revisions, redaction]
  H --> E
  E --> J[(state: JSON, outside the vault)]
  E --> V[(vault: Markdown)]
  V --- O[Obsidian or any editor]
```

There is no daemon. Each agent starts its own short-lived `leafbaton mcp` process, and hooks run as one-shot commands. Processes coordinate through file locks.

| Module | Job |
| --- | --- |
| `memory.py`, `projects.py`, `sessions.py` | state, project identity, session records |
| `storage.py`, `safety.py` | atomic writes, revisions, path confinement, redaction |
| `render.py`, `search.py`, `context.py` | Markdown views, full-text index, injected context |
| `mcp.py`, `hooks.py`, `cli.py`, `installer.py` | the ways in |
| `system.py` | the only operating-system specific code |

JSON state is the record of checkpoints. The generated Markdown is a view of it. Notes you write yourself are yours; the search index can be deleted at any time.
