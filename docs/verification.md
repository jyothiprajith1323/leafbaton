# Verification log

## 0.1.0a2 (2026-12-20)

| What | Result | How |
| --- | --- | --- |
| Claude Code 2.1.353, Codex CLI 0.177.4: handoff with hooks, scripted model | 8/8 | `python3 tests/real_clients.py handoff` (the test records hook approval in a throwaway `CODEX_HOME`) |
| Claude Code killed mid-turn, then resumed, scripted model | 5/5 | `python3 tests/real_clients.py interrupted` |
| Claude Code and Codex CLI, basic scripted-model checks, final code | 11/11 and 6/6 | `python3 tests/real_clients.py claude`, `codex` |
| Test suite, Linux, macOS, Windows × Python 3.10, 3.14 | pass in CI | Actions → CI |
| Clean `python:3.10-slim` container: published 0.1.0a1 upgraded to 0.1.0a2 with pipx, data and settings kept, uninstall, reinstall with uv | 14/14 | release assets were downloaded on the host and mounted |
| Documented `pipx install git+…` and `uv tool install git+…`, `main` and release branch, clean container | 4/4 | manual |
| Two builds of one commit with `SOURCE_DATE_EPOCH`; wheel built from the sdist | identical; same file list | manual |
| Lighthouse 13.9.1, this branch's site served on a GitHub runner, median of 5 | 100 in every category, mobile and desktop | Actions → Lighthouse |
| Lighthouse 13.9.1, live 0.1.0a1 site, one run | mobile performance 96, desktop 100 | same, on `main` |
| Real models | none recorded | `python3 scripts/live_verify.py prepare AGENT` |

### Interpreting the interactive verifier

Use the printed `scripts/live_verify.py launch` command for sign-in, hook approval and the test session. Each launch uses the
prepared home and a fresh synthetic phrase. The report distinguishes SessionStart, context generation, hook output and
observable MCP or client-tool activity. A matching phrase is inconclusive because hook output does not establish delivery
to the model and some retrieval paths are invisible to Leafbaton. The verifier records a digest and event flags. The test
note and temporary client history can contain the phrase. Follow the printed logout and cleanup steps when finished.

Still not verified: Antigravity, Gemini CLI, OpenCode, Cursor, VS Code, Claude Desktop.

## 0.1.0a1 (2026-12-20)

| Check | Result | How to repeat |
| --- | --- | --- |
| Test suite, Linux, macOS, Windows × Python 3.10, 3.14 | pass in CI | Actions → CI |
| Official MCP Python SDK client | pass | `tests/test_sdk_compat.py` |
| Claude Code 2.1.353, scripted model, Linux | 11/11 | `python3 tests/real_clients.py claude` |
| Codex CLI 0.177.4, MCP only, scripted model, Linux | 6/6 | `python3 tests/real_clients.py codex` |
| Install from GitHub in a clean `python:3.10-slim` container: setup, hook run, doctor, uninstall | pass (no `claude` or `codex` binaries present) | manual |
| Release assets against `SHA256SUMS` | 4/4 match | `sha256sum -c SHA256SUMS` |
| Lighthouse 13.9.1, live site, GitHub runner | mobile and desktop 100 in every category | Actions → Lighthouse |
| Lighthouse 13.9.1, same site, the slow development laptop (benchmarkIndex 38; runner: about 3,000) | desktop 100; mobile performance 75, other categories 100 | manual |
| Interactive `setup` wizard through a pseudo-terminal, temporary HOME (Cursor chosen) | pass | manual |
| Docker image with a named volume: state survives a new container | pass | see deployment guide |
| Benchmarks, 100 to 10,000 notes | see [benchmarks](../benchmarks/README.md) | `python3 benchmarks/run.py` |
| Pre-publication review of files and history for private data and unsupported claims | no blocking leaks; findings fixed before publication | by a separate AI agent; not a professional security audit |

Not verified in 0.1.0a1: Codex hooks, Antigravity, Gemini CLI, OpenCode, Cursor, VS Code, Claude Desktop, and any real model's behaviour.
