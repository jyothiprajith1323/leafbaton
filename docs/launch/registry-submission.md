# PyPI and MCP Registry: publication procedure

Version 0.1.0a2 was published to [PyPI](https://pypi.org/project/leafbaton/) and the [official MCP Registry](https://registry.modelcontextprotocol.io/v0.1/servers/io.github.jyothiprajith1323%2Fleafbaton/versions/0.1.0a2).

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
5. After the build and tests pass, the GitHub prerelease and PyPI jobs can run independently. The PyPI job requires its variable
   and environment approval. The MCP Registry job requires a successful PyPI job and its own variable. It checks the publisher
   archive's SHA-256, validates `server.json`, signs in with GitHub OIDC and retries publication while PyPI propagates the files.

The 0.1.0a2 GitHub release carries the wheel, sdist, skill archive and `SHA256SUMS`. The [current manual](../guide/01-introduction.md)
is distributed as Markdown in the repository and sdist. The [standalone PDF from 0.1.0a1](https://github.com/jyothiprajith1323/leafbaton/releases/download/v0.1.0a1/leafbaton-manual.pdf)
remains available on its original GitHub release.

## Recover from partial publication

Keep the original tag and use the original run's `dist` and `extra` artifacts. Put them in one directory and run
`sha256sum --strict -c SHA256SUMS` before uploading anything. Compare existing asset names and SHA-256 digests with that manifest
and the hashes returned by PyPI for the exact version.

- **GitHub failed, PyPI succeeded.** Rerun the GitHub job only if the release does not exist. If it exists with missing assets, upload
  only the missing originals after verifying the assets already there. A checksum mismatch requires investigation before changing
  either release.
- **GitHub succeeded, PyPI failed.** Fix the trusted publisher or approval and rerun the PyPI job if PyPI received no files.
  If it accepted only one file, upload only the missing original through the approved PyPI publication path. PyPI does not allow
  filename reuse. If an accepted distribution has incorrect contents, yank the version and release a new version.
- **PyPI succeeded, MCP Registry failed or was skipped.** Verify that both PyPI files are available, that their hashes match and that
  the PyPI description contains `mcp-name: io.github.jyothiprajith1323/leafbaton`. Check whether the registry already lists the
  exact version. If absent, rerun only the registry job when eligible or use the procedure below.

## Verify

```bash
uvx leafbaton@0.1.0a2 --version
uvx leafbaton --version          # unpinned must also resolve while only pre-releases exist
pipx install leafbaton==0.1.0a2
curl -s "https://registry.modelcontextprotocol.io/v0.1/servers?search=io.github.jyothiprajith1323/leafbaton"
```

Download the GitHub release assets into one directory and run `sha256sum --strict -c SHA256SUMS`.
The registry query must list the server with version `0.1.0a2` and package `leafbaton`.

## If the registry job fails

Run it by hand from a checkout of the tag, after PyPI shows the version:

```bash
mcp-publisher validate server.json
mcp-publisher login github      # opens a device code; accept the registry's terms yourself
mcp-publisher publish server.json
```
