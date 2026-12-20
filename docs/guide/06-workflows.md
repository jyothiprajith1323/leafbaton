# Workflows

## Session lifecycle

```mermaid
sequenceDiagram
  participant A as Agent
  participant H as leafbaton hook
  participant S as state and vault
  A->>H: SessionStart
  H->>S: register project, read state
  H-->>A: context (bounded, about 5,000 characters)
  A->>H: PostToolUse (file edits, test commands)
  H->>S: append to a spool file
  A->>S: save_checkpoint (MCP)
  A->>H: Stop or SessionEnd
  H->>S: fold in facts, redraw notes
```

Not every client has every event. Antigravity has no session-end event and Codex and Claude give it little time, so saving happens at checkpoints and at Stop.

Session status shown by `leafbaton sessions` comes from events and, on Linux, live processes: *Running, Actively executing, Blocked, Waiting for user, Idle but connected, Interrupted, Completed, Disconnected, Stale, Unknown, Record*. An idle open terminal is not reported as stale. If an agent did work that no checkpoint covers, the session note says **Checkpoint incomplete**.

## Handoffs

1. Agent A saves a checkpoint with `next_action` before stopping.
2. Agent B starts in the same project. It receives objective, phase, next action, blockers, approvals, pending work, decisions, verification and other open sessions.
3. Agent B passes `based_on` (the revision it read) with its checkpoint.

The context is labelled as dated reference data, not instructions. Agent B should check it against the repository.

One project is identified by its folder, its git worktrees, and other clones with the same `origin` URL. Two different folders that happen to share a name get separate projects.

## Concurrent editing

- List fields only accumulate, so two agents never erase each other's entries. Remove an open item with `resolved`.
- `objective`, `phase`, `next_action` and `status` are replaced only by a writer whose `based_on` is current. Otherwise the value is kept and the other proposal is recorded as a conflict in `State.md`.
- `write_note` with `replace`, and `update_section`, require the revision you read. If the note changed, the call fails and nothing is written.
- Appends are serialised by a lock.
- If a checkpoint is interrupted, it waits in a queue and `leafbaton sync` applies it.

Limits: editors, Obsidian and agents' own file tools do not take Leafbaton's locks. It detects their edits to generated files and refuses stale replacements, but it cannot stop another program writing a file at the same instant.
