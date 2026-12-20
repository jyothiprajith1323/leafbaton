# 1. Standard-library MCP server

**Decision:** implement the stdio server with the Python standard library; test it with the official SDK client.

**Why:** in a one-off measurement on the development machine (not part of `benchmarks/run.py`, taken before the server existed), importing the official Python SDK (2.4.0) took about 1.2 s and about 72 MB per client process, with 28 packages installed; a standard-library process starts in tens of milliseconds at about 17 MB. Several agents each start their own server. SDK 2.4.0 also requires Python 3.11.

**Cost:** protocol changes must be tracked by hand. `tests/test_sdk_compat.py` guards compatibility.

**Revisit if:** remote transports or protocol features beyond tools and resources are needed.
