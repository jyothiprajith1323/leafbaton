# PyPI and MCP Registry: ready to submit, not submitted

Both need the maintainer's own account and agreement to terms. `server.json` matches the published JSON schema; `mcp-publisher validate` has not been run.

## PyPI (first)
1. Sign in at pypi.org. In the account sidebar choose **Publishing** and add a pending publisher: project `leafbaton`, owner `jyothiprajith1323`, repository `leafbaton`, workflow `release.yml`, environment `pypi`. This does not reserve the name.
2. `gh variable set PYPI_PUBLISH --body true -R jyothiprajith1323/leafbaton`
3. Set the version to `0.1.0a2`, update the changelog, commit, tag `v0.1.0a2` and push the tag.
4. Check that `pip install leafbaton==0.1.0a2` works, then update the install instructions.

## Official MCP Registry (after PyPI)
The README already carries the required `mcp-name` line.

```bash
mcp-publisher validate
mcp-publisher login github
mcp-publisher publish
```

## Not done
No Docker image is published, and no directory or skill marketplace submission has been made.
