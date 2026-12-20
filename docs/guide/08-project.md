# Project

## Contributing

See [CONTRIBUTING.md](../../CONTRIBUTING.md).

## Maintaining

- Keep the runtime free of third-party dependencies and the tool list short.
- `system.py` is the only place for operating-system differences.
- A client is "verified" only after its real binary has run the integration. Record the version.
- Never publish a number that `benchmarks/run.py` did not produce.
- Configuration formats of agents change often; recheck [the integration notes](../research/integrations.md) before editing an adapter.

## Release process

1. All tests pass on every supported Python version, plus `tests/real_clients.py` for installed clients.
2. Update `__version__` and `CHANGELOG.md`.
3. Rerun benchmarks if performance-relevant code changed.
4. Tag `vX.Y.Z`. The release workflow builds the wheel, source archive, skill ZIP and checksums and attaches them to a GitHub release.
5. PyPI publishing stays off until a trusted publisher is configured for the repository.

Versions follow semantic versioning. Before 1.0, minor versions may change tool schemas or file formats; the changelog will say how to migrate.

## Limitations

- Early alpha. Real agents have only been run on one Linux (WSL2) machine.
- Antigravity has not been verified with a real client, and no real-model results are recorded for this release. Other agents' configurations have never been run.
- No synchronisation between machines; no network or shared-folder support.
- Search is keyword full-text, not semantic.
- Memory is only as good as the checkpoints agents write. Instructions ask them to; nothing forces them.
- Session liveness uses process information available on Linux only.
- See [security limitations](../security/limitations.md).
