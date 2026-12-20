# Security limitations

- Vault, state and backups are plain files without encryption. Protect them with disk encryption and account permissions.
- Agents with their own file tools can read or change the vault directly, bypassing redaction, locks, `--read-only` and `--project`. Those flags restrict the MCP server, not the agent.
- Redaction recognises common token formats only.
- Network and sync filesystems are unsupported: locks may not work there.
- Labelling stored text as data reduces, but cannot prevent, prompt injection.
- No independent security audit has been done.
