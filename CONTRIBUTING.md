# Contributing

Issues and pull requests are welcome.

```bash
git clone https://github.com/jyothiprajith1323/leafbaton && cd leafbaton
cd tests && python3 -m unittest discover -p 'test_*.py'
```

Tests use temporary homes and never touch your real configuration. `tests/test_sdk_compat.py` needs `pip install mcp`; `tests/real_clients.py claude|codex` needs that client installed.

- No runtime dependencies.
- Add a test that fails without your change.
- Never include real vault content, paths, tokens or session records in code, tests or issues.
- Say how you verified a client integration, and with which version.
- Lint with `ruff check src tests benchmarks scripts`.
