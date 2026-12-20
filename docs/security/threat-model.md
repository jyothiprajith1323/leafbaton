# Threat model

**Assets:** your notes and source folders, agent configuration files, secrets that might appear in text.

**Trusted:** you, your operating system account, the installed package.
**Not trusted:** note contents, tool arguments from a model, hook payloads, project folders being worked on, backup archives.

| Threat | Mitigation | Residual risk |
| --- | --- | --- |
| Path traversal or symlink escape via note names | relative `.md` paths only, resolved and checked against the project folder | a local process racing to swap a folder for a symlink |
| Prompt injection from stored notes | context labelled as data; markup neutralised; no tool runs commands | a model may still follow text it reads |
| Secrets persisted to memory | pattern redaction on checkpoints and search snippets | unknown formats are not caught; hand-written notes are not filtered |
| Lost updates between agents | cross-process locks, atomic replace, revision checks | programs that ignore the locks |
| Hostile project folder shadowing the package | hooks and server start with `python -I` by absolute path | a compromised interpreter or installation |
| Resource exhaustion | limits on message, field, list, note and history sizes | a very large vault slows indexing |
| Cross-project access | `--project` restriction; `--read-only` | by default every registered project is readable by every connected agent |
| Config damage on install | parse before writing, refuse on conflict, backup, manifest | a client rewriting the same file at that instant |
| Malicious backup archive | only regular files with safe names, hash manifest, empty destination | the manifest is not signed: it detects corruption, not forgery |

Out of scope: an attacker who already runs code as you, and what your agent does with its own tools.
