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
