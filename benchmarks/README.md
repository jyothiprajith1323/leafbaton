# Benchmarks

```bash
python3 benchmarks/run.py --notes 100 1000 10000 --out benchmarks/results.json
```

Synthetic vaults of random words (about 200 words a note) across 10 projects, driven through the real stdio server. Raw output: [results.json](results.json).

**Machine:** Intel i5-7200U (2 cores visible), 6.8 GB RAM, **5400 rpm hard disk**, WSL2, Python 3.14.4. Other programs were running. An SSD should be faster wherever disk matters.

| Median unless noted | 100 notes | 1,000 | 10,000 |
| --- | --- | --- | --- |
| Server start to initialized | 96 ms | 96 ms | 95 ms |
| **Session-start hook**, whole process | 108 ms | 109 ms | 108 ms |
| `get_context` (running server) | 6.5 ms | 6.5 ms | 6.8 ms |
| First search (builds the index, once) | 0.9 s | 1.9 s | 3.2 s |
| Later searches | 3.9 ms | 16 ms | 143 ms |
| `save_checkpoint` (flushes to disk), median / worst of 7 | 264 / 572 ms | 247 / 614 ms | 182 / 1928 ms |
| Server memory (RSS) | 24 MB | 27 MB | 32 MB |
| Idle CPU over 10 s | 0.00 s | 0.00 s | 0.00 s |
| Dashboard redraw | 1.4 ms | 1.4 ms | 1.3 ms |
| `verify` (whole vault) | 40 ms | 0.3 s | 3.1 s |
| 3 processes, 45 appends to one note | 45 kept | 45 kept | 45 kept |

Projects are git repositories with one commit; a large repository may make git slower.

**Limits of these numbers:** one machine; warm disk cache (the notes had just been written), so a cold start after reboot will be slower; `verify` was run once per size.

## Checkpoint latency and its tail

`python3 benchmarks/profile_checkpoint.py --notes 100 10000 --sessions 0 300 --samples 200` calls `save_checkpoint` in-process and times each part of every call. Raw results: [checkpoint-profile.json](checkpoint-profile.json). Measured 2026-12-20 on the development laptop (i5-7200U, 5400 rpm HDD, WSL2). "Old sessions" are session records that never received an end event.

| Vault notes | Old sessions | p50 | p95 | p99 | bare 4 KB fsync p50 / p99 |
| --- | --- | --- | --- | --- | --- |
| 100 | 0 | 258 ms | 589 ms | 702 ms | 132 / 457 ms |
| 100 | 300 | 435 ms | 884 ms | 1016 ms | 150 / 611 ms |
| 10,000 | 0 | 380 ms | 784 ms | 1051 ms | 159 / 584 ms |
| 10,000 | 300 | 448 ms | 905 ms | 1350 ms | 118 / 650 ms |

- **The disk sets the floor.** A checkpoint makes two durable writes (the queued request, then the project state), and `fsync` is most of the time in every row. Both are kept. The differences between 100 and 10,000 notes are in `fsync` time; the checkpoint path does not scan notes.
- **One real bottleneck was fixed.** Liveness lookups reread every session file once per session, so 300 old sessions made one dashboard render take 6 to 8 s. It now takes about 0.07 s. A test guards the number of reads.
- The 1.9 s worst case reported for 0.1.0a1 was the maximum of 7 runs through `run.py`, which starts a process per call. It is not directly comparable with these in-process numbers, and nothing here shows that this disk's tail has shrunk.
