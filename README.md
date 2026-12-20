# Leafbaton

**Your agents change. Your project memory stays.**
Shared, local-first project memory for AI coding agents.

[![PyPI](https://img.shields.io/pypi/v/leafbaton?label=PyPI)](https://pypi.org/project/leafbaton/)
[![License: MIT](https://img.shields.io/pypi/l/leafbaton?label=license)](https://github.com/jyothiprajith1323/leafbaton/blob/main/LICENSE)

<!-- mcp-name: io.github.jyothiprajith1323/leafbaton -->

Leafbaton is a local-first MCP server that gives AI coding agents persistent, shared project memory through Markdown and Obsidian-compatible vaults. It allows developers to switch between different coding agents without repeatedly explaining their projects.

> **Early alpha.** See [what has and has not been verified](https://github.com/jyothiprajith1323/leafbaton#status).

[Website](https://jyothiprajith1323.github.io/leafbaton/) · [Manual](https://github.com/jyothiprajith1323/leafbaton/blob/main/docs/guide/01-introduction.md) · [MCP Registry](https://registry.modelcontextprotocol.io/v0.1/servers/io.github.jyothiprajith1323%2Fleafbaton/versions/0.1.0a2) · [Security](https://github.com/jyothiprajith1323/leafbaton/blob/main/SECURITY.md) · [Changelog](https://github.com/jyothiprajith1323/leafbaton/blob/main/CHANGELOG.md)

[![Claude Code saves a checkpoint; Codex receives it before its first tool call](https://raw.githubusercontent.com/jyothiprajith1323/leafbaton/main/docs/media/demo-preview.gif)](https://jyothiprajith1323.github.io/leafbaton/#video)

<sub>Real Claude Code and Codex CLI, scripted model replies, synthetic project.</sub>

## The problem

You plan with one coding agent and continue with another, or just start a new session, and explain the project again: what is done, why, what is broken, what is next.

Leafbaton keeps that as one state per project, in Markdown on your disk. An agent saves a checkpoint; the next one receives it.

## Install

Install the 0.1.0a2 alpha from [PyPI](https://pypi.org/project/leafbaton/) with Python 3.10+ and [uv](https://docs.astral.sh/uv/) or [pipx](https://pipx.pypa.io/stable/).

```bash
uv tool install leafbaton==0.1.0a2
# or: pipx install leafbaton==0.1.0a2
leafbaton setup --dry-run --agent claude   # preview every change
leafbaton setup                            # interactive: vault, project folder, agents
```

To install the same release from Git, run `uv tool install git+https://github.com/jyothiprajith1323/leafbaton@v0.1.0a2`.

## Check that it works

```bash
leafbaton doctor    # configuration, and when each agent last actually used it
```

Then work in a project with one agent, ask it to "save a Leafbaton checkpoint", open a second agent in the same folder and ask what to do next. In Codex, approve the hooks once with `/hooks`.

## Why this and not something else

- **Built-in agent memory** (CLAUDE.md, Codex memories) stays inside one agent. Leafbaton is shared between them.
- **[Basic Memory](https://github.com/basicmachines-co/basic-memory)** is mature and does much more, including semantic search and a knowledge graph. Choose it if you want a knowledge base.
- **Leafbaton** is narrower: handoffs between coding agents, with no dependencies, no telemetry, an MIT license, and checks that stop a stale agent replacing a newer plan.

[Full comparison](https://github.com/jyothiprajith1323/leafbaton/blob/main/docs/research/competitive-analysis.md)

## What you get

- Objective, completed work, decisions, verification, blockers, pending tasks and next action per project
- Automatic handoff through lifecycle hooks where the client has them, or an MCP tool
- Plain Markdown you can read and edit, with or without Obsidian; hand edits are preserved
- 9 MCP tools, a CLI, and an installer that previews, backs up and undoes its changes
- No daemon, no network, no model calls

## Status

| Client | Integration | Verification |
| --- | --- | --- |
| Claude Code | MCP, hooks | real program, scripted model: basic 11/11, handoff with Codex 8/8, killed mid-turn 5/5 |
| Codex CLI | MCP, hooks | real program, scripted model: MCP 6/6, hooks and handoff 8/8 (the test recorded hook approval in a throwaway `CODEX_HOME`) |
| Antigravity CLI | MCP, hooks | written from official docs, not verified with a real client |
| Gemini CLI, OpenCode, Cursor, VS Code, Claude Desktop | MCP (instruction file for Gemini CLI and OpenCode) | config only, never run |
| Official MCP Python SDK client | MCP | passes |

"Scripted model" means the real program ran against a local stand-in for the model API. It proves the plumbing, not that a model will choose to use it. No real-model results have been recorded for this release; `python3 scripts/live_verify.py` lets you run that check with your own login.

Platforms: developed on Linux (WSL2). The test suite passes in CI on Linux, macOS and Windows with Python 3.10 and 3.14. Real agents have only been run on Linux.

## Performance

On a 2-core laptop with a hard disk and 10,000 notes: session-start hook 108 ms, context 7 ms, search 143 ms (first index 3.2 s), checkpoint p50 380 ms and p99 1.05 s (in-process, [method](https://github.com/jyothiprajith1323/leafbaton/blob/main/benchmarks/README.md); an earlier run measured a 182 ms median), 32 MB memory. [Method and full results](https://github.com/jyothiprajith1323/leafbaton/blob/main/benchmarks/README.md).

## Documentation

[Introduction](https://github.com/jyothiprajith1323/leafbaton/blob/main/docs/guide/01-introduction.md) · [Getting started](https://github.com/jyothiprajith1323/leafbaton/blob/main/docs/guide/02-getting-started.md) · [Deployment](https://github.com/jyothiprajith1323/leafbaton/blob/main/docs/guide/03-deployment.md) · [Agents](https://github.com/jyothiprajith1323/leafbaton/blob/main/docs/guide/04-agents.md) · [Reference](https://github.com/jyothiprajith1323/leafbaton/blob/main/docs/guide/05-reference.md) · [Workflows](https://github.com/jyothiprajith1323/leafbaton/blob/main/docs/guide/06-workflows.md) · [Operations](https://github.com/jyothiprajith1323/leafbaton/blob/main/docs/guide/07-operations.md) · [Project](https://github.com/jyothiprajith1323/leafbaton/blob/main/docs/guide/08-project.md)

## License

[MIT](https://github.com/jyothiprajith1323/leafbaton/blob/main/LICENSE). Not affiliated with Obsidian, Anthropic, OpenAI or Google.
