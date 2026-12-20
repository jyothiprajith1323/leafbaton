# Deployment

Each machine has its own vault and state. Installing Leafbaton on two machines does **not** synchronise them; see *Several machines* below.

| Platform | Status |
| --- | --- |
| Linux (developed and tested on Ubuntu under WSL2) | tested |
| Debian-based containers | see the Docker section |
| macOS | test suite passes in CI; no real agent run |
| Native Windows | test suite passes in CI; no real agent run |
| Amazon EC2, Lightsail, other cloud VMs | ordinary Linux; not separately tested |

## Obsidian configuration

Obsidian is optional. To browse the memory in it, choose *Open folder as vault* and select your Leafbaton vault. No plugin is needed. A vault separate from your personal one is recommended: agents write in it, and anything they can read can reach a model provider.

To use an existing vault, pass it as `--vault`. Leafbaton only writes `Dashboard.md` and files under `Projects/`.

## Headless installation

Everything works without a display. Use `--yes` with `--vault` and `--root`. Read notes with any editor, `leafbaton projects`, or `leafbaton context <folder>`.

## Amazon EC2

On Ubuntu:

```bash
sudo apt-get update && sudo apt-get install -y git
curl -LsSf https://astral.sh/uv/install.sh | sh      # read the script first if you prefer
uv tool install git+https://github.com/jyothiprajith1323/leafbaton
leafbaton setup --yes --vault ~/leafbaton-vault --root ~/projects --agent claude
```

Leafbaton opens no port, so no security-group change is needed. Agents run on the instance and talk to it over stdio. Back up the instance volume or run `leafbaton backup` and copy the archive off.

## Amazon Lightsail

The EC2 steps apply unchanged. The smallest plans have little memory; your agent will need far more of it than Leafbaton does.

## WSL2

Install inside the distribution where your agents run. Keep the vault on the Linux filesystem: `/mnt/c` is much slower and its file locking is less reliable. To read it in Obsidian for Windows, open `\\wsl.localhost\<distro>\home\<you>\leafbaton-vault`. Obsidian cannot watch that path reliably, so reopen a note to refresh it.

## Docker

Docker is useful for trying Leafbaton in isolation. The image runs as an unprivileged user; a named volume, as below, keeps its data writable. Because agents start the MCP server as a local process, running only the server in a container is rarely what you want.

```bash
docker build -t leafbaton -f examples/Dockerfile .
docker run -i --rm -v leafbaton-data:/data leafbaton mcp
```

## Several machines

Sync the **vault** with git or a file-sync tool if you only want to read it elsewhere. The authoritative state lives in the state folder, outside the vault, and file locks do not work across machines or sync services. Running agents on two machines against one synced folder is not supported.
