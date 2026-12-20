# Instructions for coding agents working on this repository

- Python 3.10+, standard library only at runtime. Keep the MCP tool list short.
- Tests: `cd tests && python3 -m unittest discover -p 'test_*.py'`. Lint: `ruff check src tests benchmarks scripts`.
- Never run `leafbaton setup` or `uninstall` against a real home directory while developing; use a temporary `HOME`.
- Use synthetic data only. Do not commit anything from a real vault or agent configuration.
- Do not claim a client or platform works unless it was run there.
