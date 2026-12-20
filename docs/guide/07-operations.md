# Operations

## Security and privacy

No network connections, telemetry, account or model calls. No open ports. The server is not a general filesystem or shell tool: note access is limited to Markdown files inside one project's folder.

Read [SECURITY.md](../../SECURITY.md), [PRIVACY.md](../../PRIVACY.md), the [threat model](../security/threat-model.md), [data flow](../security/data-flow.md) and [limitations](../security/limitations.md). In short: anything an agent reads from the vault is sent to that agent's model provider, and secret redaction is pattern-based and can miss things.

## Performance tuning

Measured results and method are in [benchmarks](../../benchmarks/README.md). To keep things fast:

- Put the vault and state on a local disk, not a network or Windows mount.
- The first search after many new notes builds the index; later searches only read changed files.
- Saving a checkpoint flushes to disk for durability, so its speed follows your disk.
- Keep very large reference material out of `Projects/`. Notes over 400 KB are not indexed.

## Backup and restore

```bash
leafbaton backup                          # vault, state and configuration, newest 7 kept
leafbaton restore ARCHIVE ./restored      # unpack into an empty folder and verify hashes
```

Restore never writes over a live installation. Copy what you need back by hand. Archives are not encrypted.

## Updating and uninstalling

```bash
uv tool upgrade leafbaton                 # or: pipx upgrade leafbaton
leafbaton doctor
leafbaton uninstall --all --dry-run       # preview
leafbaton uninstall --all
uv tool uninstall leafbaton
```

Uninstall removes only the entries setup added; an entry you changed afterwards is reported and left. Your vault, state and backups stay. Delete those folders yourself if you want them gone. Run `leafbaton uninstall` **before** removing the package.

### Recover a failed setup or uninstall

Close the affected client before manual recovery. If setup reports a rollback failure, open the backup directory named in the
error. Its `files.json` maps each configuration path to the name of its private snapshot. A null value means the file did
not exist before the operation.

For Claude Code, open the snapshot for `.claude.json` and copy only the `mcpServers.leafbaton` entry back into the current file.
Keep all other current settings. If the current entry was edited after setup began, compare the two versions and choose
which one to keep. For other files, merge only the affected Leafbaton settings, hooks or instructions from the snapshots.
If a file had no snapshot, remove only the Leafbaton entries the operation created. Keep backups private because agent
configuration can contain credentials. Run `leafbaton doctor` after recovery. If setup subsequently refuses an old or
hand-edited registration, keep a copy of that entry, remove it explicitly, then run setup again.


## Troubleshooting

| Symptom | Check |
| --- | --- |
| `not configured yet` | run `leafbaton init`, or check `LEAFBATON_CONFIG_DIR` |
| Agent gets no context | `leafbaton doctor`: is *last hook run* "none observed"? Restart the agent; in Codex approve `/hooks` |
| Tools missing | the client's MCP list; `leafbaton doctor` should say the server starts |
| Project not registered | it must be inside a root and not excluded; `leafbaton register .` |
| `skipped <agent>` during setup | the file is not plain JSON, or already has a different `leafbaton` entry; edit it by hand |
| `(pending update)` file appeared | you edited a generated note; merge it, or delete your edit above the marker |
| Writes refused | `leafbaton enable`; check `read_only` |

## FAQ

**Do I need Obsidian?** No.

**Does it use tokens?** Hooks and server make no model calls. The context they add and tool results are read by your agent, so they count towards its usage.

**Where is my data?** In the vault and state folders on your machine.

**Will it remember conversations?** No. It stores what is written to it and a few observable facts.

**Can two agents work at once?** Yes, on one machine.
