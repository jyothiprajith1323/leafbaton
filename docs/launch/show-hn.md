# Show HN (draft)

Hacker News asks for no generated text: use this as a list of points and write the post yourself.

**Title:** Show HN: Leafbaton – local Markdown memory that coding agents hand to each other

I switch between coding agents and got tired of re-explaining my projects. Leafbaton is a small MCP server that keeps one state per project (what was done, how it was verified, what is blocked, what is next) as Markdown on your disk, and gives it to the next agent through lifecycle hooks or a tool call.

No dependencies, no daemon, no telemetry, no model calls. MIT.

It is early. I have run the integration, hooks included, with the real Claude Code and Codex programs against a scripted model, not yet with real models in this release; Antigravity is not verified. Basic Memory already does Markdown memory for agents and does more; this is a narrower take centred on handoffs and conflict safety.

https://github.com/jyothiprajith1323/leafbaton

I would like to hear where the handoff model breaks for you.
