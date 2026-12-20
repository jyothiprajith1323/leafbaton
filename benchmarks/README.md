# Benchmarks

```bash
python3 benchmarks/run.py --notes 100 1000 10000 --out benchmarks/results.json
```

Synthetic vaults of random words (about 200 words a note) across 10 projects, driven through the real stdio server. Raw output: [results.json](results.json).

**Machine:** Intel i5-7200U (2 cores visible), 6.8 GB RAM, **5400 rpm hard disk**, WSL2, Python 3.14.4. Other programs were running. An SSD should be faster wherever disk matters.

| Median unless noted | 100 notes | 1,000 | 10,000 |
| --- | --- | --- | --- |
| Server start to initialized | 96 ms | 109 ms | 100 ms |
| `get_context` | 1.4 ms | 1.6 ms | 1.5 ms |
| First search (builds the index, once) | 1.1 s | 1.3 s | 4.6 s |
| Later searches | 3.9 ms | 17 ms | 146 ms |
| `save_checkpoint` (flushes to disk) | 222 ms | 155 ms | 180 ms |
| Server memory (RSS) | 24 MB | 27 MB | 31 MB |
| Idle CPU over 10 s | 0.00 s | 0.00 s | 0.00 s |
| Dashboard redraw | 1.3 ms | 1.1 ms | 1.8 ms |
| `verify` (whole vault) | 41 ms | 0.3 s | 3.5 s |
| 3 processes, 45 appends to one note | 45 kept | 45 kept | 45 kept |

**Limits of these numbers:** one machine; warm disk cache (the notes had just been written), so a cold start after reboot will be slower; `verify` was run once per size.
