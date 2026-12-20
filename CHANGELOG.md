# Changelog

## 0.1.0a2 (unreleased)

Upgrading from 0.1.0a1: install the new version over the old one, then run `leafbaton setup` again with the same agents. Your vault and state need no migration.

- Fixed: `leafbaton mcp` exited before answering when nothing was configured, so a registry-style launch failed silently. Tools now explain how to set up.
- Fixed: running setup after an upgrade or reinstall replaces older hook and server entries instead of adding a second copy or refusing.
- `doctor` reports configured interpreters or scripts that no longer exist.
- Package metadata, README and release workflow prepared for PyPI and the MCP Registry.

## 0.1.0a1 (2026-12-20)

First public alpha: MCP server with 9 tools and state resources, lifecycle hooks for Claude Code, Codex and Antigravity, installer with preview, backup and uninstall, CLI, backup and restore, Agent Skill.
