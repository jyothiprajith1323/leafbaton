# Leafbaton

**Your agents change. Your project memory stays.**
Shared, local-first project memory for AI coding agents.

<!-- mcp-name: io.github.jyothiprajith1323/leafbaton -->

Leafbaton is a local-first MCP server that gives AI coding agents persistent, shared project memory through Markdown and Obsidian-compatible vaults. It allows developers to switch between different coding agents without repeatedly explaining their projects.

> **Early alpha.** See [what has and has not been verified](#status).

[Website](https://jyothiprajith1323.github.io/leafbaton/) · [Manual](docs/guide/01-introduction.md) · [Security](SECURITY.md) · [Changelog](CHANGELOG.md)

## What you get

- One state per project: objective, completed work, decisions, verification, blockers, pending tasks and next action
- Handoffs: the next agent receives that state, through lifecycle hooks or an MCP tool
- Plain Markdown you can read and edit, with or without Obsidian
- Safe concurrent work: locks, atomic writes, revision checks, and hand edits preserved
- 9 MCP tools, a CLI, a previewable and reversible installer
- No dependencies, no daemon, no network, no telemetry, no model calls

## Install

Needs Python 3.10+ and [uv](https://docs.astral.sh/uv/) (or pipx).

```bash
uv tool install git+https://github.com/jyothiprajith1323/leafbaton
leafbaton setup --dry-run --agent claude   # preview every change
leafbaton setup                            # interactive
leafbaton doctor
```

## Status

| Client | Integration | Verification |
| --- | --- | --- |
| Claude Code | MCP, hooks | real client against a scripted model: 11/11 checks |
| Codex CLI | MCP, hooks | MCP: real client, scripted model, 6/6. Hooks not verified (need your `/hooks` approval) |
| Antigravity CLI | MCP, hooks | written from official docs, not verified with a real client |
| Gemini CLI, OpenCode, Cursor, VS Code, Claude Desktop | MCP (instruction file for Gemini CLI and OpenCode) | config only, never run |
| Official MCP Python SDK client | MCP | passes |

"Scripted model" means the real program ran against a local stand-in for the model API. It proves the plumbing, not that a model will choose to use it.

Platforms: developed on Linux (WSL2). The test suite passes in CI on Linux, macOS and Windows with Python 3.10 and 3.14. Real agents have only been run on Linux.

## Performance

On a 2-core laptop with a hard disk and 10,000 notes: session-start hook 108 ms, context 7 ms, search 143 ms (first index 3.2 s), checkpoint 182 ms median (worst 1.9 s), 32 MB memory. [Method and full results](benchmarks/README.md).

## Honest comparison

[Basic Memory](https://github.com/basicmachines-co/basic-memory) is a mature Markdown memory server with agent hooks, semantic search and a knowledge graph; for many people it is the better choice. Leafbaton aims at a smaller niche: no dependencies, MIT, no telemetry, strict conflict handling, and handoffs as the central feature. [Full analysis](docs/research/competitive-analysis.md).

## Documentation

[Introduction](docs/guide/01-introduction.md) · [Getting started](docs/guide/02-getting-started.md) · [Deployment](docs/guide/03-deployment.md) · [Agents](docs/guide/04-agents.md) · [Reference](docs/guide/05-reference.md) · [Workflows](docs/guide/06-workflows.md) · [Operations](docs/guide/07-operations.md) · [Project](docs/guide/08-project.md)

## License

[MIT](LICENSE). Not affiliated with Obsidian, Anthropic, OpenAI or Google.
