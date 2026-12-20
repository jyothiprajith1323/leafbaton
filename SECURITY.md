# Security policy

## Reporting a vulnerability

Use **Report a vulnerability** on the repository's Security tab (GitHub private vulnerability reporting). Please do not open a public issue. This is a small volunteer project; expect a first reply within two weeks.

Supported: the latest release only.

## Design summary

- stdio only; no listening sockets, network requests, telemetry or accounts
- no shell or general filesystem tool; note paths are confined to one project's Markdown files
- stored text is returned to agents labelled as data, not instructions
- known secret formats are redacted from what agents write through the MCP tools and checkpoints (pattern-based, not a guarantee; files you or an agent edit directly are not filtered)
- hooks fail open: they never block an agent
- installer changes are previewable, backed up and reversible

See [docs/security](docs/security/threat-model.md).
