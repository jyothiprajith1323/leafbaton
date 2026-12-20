# Reddit (draft; check each community's self-promotion rules first)

**Title:** I built an open-source MCP server so my coding agents can hand projects to each other

Each agent keeps its own history, so switching meant re-explaining everything. Leafbaton stores a per-project state in plain Markdown (opens in Obsidian) and passes it to the next session.

- local only, no dependencies, MIT
- locks and revision checks so two agents do not overwrite each other
- installer shows a diff before touching any config, and can undo itself

Early alpha: Claude Code and Codex CLI tested with the real programs and a scripted model; other integrations are partly or not yet verified. Feedback welcome: https://github.com/jyothiprajith1323/leafbaton
