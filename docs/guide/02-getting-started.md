# Getting started

## Installation

Install from [PyPI](https://pypi.org/project/leafbaton/) with Python 3.10 or newer and [uv](https://docs.astral.sh/uv/) or [pipx](https://pipx.pypa.io/stable/). Leafbaton has no runtime dependencies. Git is optional for the PyPI install.

```bash
uv tool install leafbaton==0.1.0a2
# or
pipx install leafbaton==0.1.0a2
```

With a persistent virtual environment active, you can use `pip install leafbaton==0.1.0a2`.
To check the version without installing a persistent command, run `uvx leafbaton@0.1.0a2 --version`.
Run `leafbaton setup` from a persistent installation so agent configurations can keep using that executable.

Unpinned `pip`, `pipx`, `uv tool install`, and `uvx` resolved 0.1.0a2 when it was the only PyPI release.
Use the exact version above when you want this alpha, including after stable releases become available.

To install the same release from Git:

```bash
uv tool install git+https://github.com/jyothiprajith1323/leafbaton@v0.1.0a2
```

## Five-minute quickstart

```bash
leafbaton setup --dry-run --agent claude   # see every change first
leafbaton setup                            # interactive: vault, project folders, agents
leafbaton doctor                           # what is configured and what has actually run
```

Noninteractive:

```bash
leafbaton setup --yes --vault ~/leafbaton-vault --root ~/projects --agent claude --agent codex
```

Then restart your agent. In Codex, also open `/hooks` and approve the Leafbaton hooks; Codex skips hooks you have not approved.

A **root** is a folder that holds your projects. Git repositories under a root are registered the first time an agent works in them. Nothing outside the roots is touched.

## Your first project

1. Open an agent inside `~/projects/your-app`.
2. Work as usual, then ask: *"Save a Leafbaton checkpoint."* (Installed instructions ask agents to do this unprompted; they do not always comply.)
3. Open the vault: `Dashboard.md` lists the project, `Projects/your-app/State.md` holds its state.
4. Open a different agent in the same folder and ask what to do next.

To look around first without an agent, `leafbaton demo` creates a synthetic project called RedOrbit in your first root.
