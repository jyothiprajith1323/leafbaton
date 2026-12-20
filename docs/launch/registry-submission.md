# PyPI and MCP Registry: publication procedure

Nothing here has been published. `server.json` passes `mcp-publisher validate` (v1.8.41).

## One-time setup (maintainer)

1. pypi.org, account sidebar, **Publishing**, add a pending GitHub publisher:

   | Field | Value |
   | --- | --- |
   | PyPI project name | `leafbaton` |
   | Owner | `jyothiprajith1323` |
   | Repository | `leafbaton` |
   | Workflow name | `release.yml` |
   | Environment name | `pypi` |

   A pending publisher does not reserve the name.
2. The `pypi` GitHub environment already exists: it accepts only `v*` tags and waits for your approval.
3. Turn publication on:

   ```bash
   gh variable set PYPI_PUBLISH --body true -R jyothiprajith1323/leafbaton
   gh variable set MCP_REGISTRY_PUBLISH --body true -R jyothiprajith1323/leafbaton
   ```

## Release

1. Merge the release pull request and wait for CI on `main`.
2. Set the date in `CHANGELOG.md`; `python3 scripts/check_versions.py v0.1.0a2` must pass.
3. `git tag v0.1.0a2 && git push origin v0.1.0a2`
4. In the Actions run, approve the `pypi` deployment.
5. The workflow builds, creates the GitHub pre-release, publishes to PyPI, then publishes `server.json` to the registry using GitHub's identity for this repository.

A PyPI version can never be uploaded twice. If something is wrong, yank it and release `0.1.0a3`.

## Verify

```bash
uvx leafbaton@0.1.0a2 --version
uvx leafbaton --version          # unpinned must also resolve while only pre-releases exist
pipx install leafbaton==0.1.0a2
curl -s "https://registry.modelcontextprotocol.io/v0.1/servers?search=io.github.jyothiprajith1323/leafbaton"
```

The last command must list the server with version `0.1.0a2` and package `leafbaton`. Then change the install instructions in the README, the manual and the website to use the PyPI name.

## If the registry job fails

Run it by hand from a checkout of the tag, after PyPI shows the version:

```bash
mcp-publisher validate server.json
mcp-publisher login github      # opens a device code; accept the registry's terms yourself
mcp-publisher publish server.json
```
