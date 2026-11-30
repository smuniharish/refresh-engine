# Benchmarks

[`benchmark_refresh.py`](benchmark_refresh.py) measures the engine's own overhead.
Sources, snapshots, operations, and state are in memory, so the numbers exclude the
I/O that a real application performs.

Every sample builds a fresh engine, runs an initial refresh as a baseline, applies a
change profile, and times the second refresh:

| Profile | Change before the measured refresh | Mode |
| --- | --- | --- |
| `unchanged` | none | incremental |
| `one` | 1 resource | incremental |
| `hundred` | 100 resources | incremental |
| `thousand` | 1,000 resources | incremental |
| `full` | none | full (every resource is refreshed) |

Resources report a reliable cheap indicator, so unchanged resources are recognized
without reading a snapshot. Each snapshot carries a `--payload-bytes` body (1 KiB by
default) and metadata, and the engine runs with `--concurrency` operations at a time
(10 by default). Timings are medians of `--repeat` samples taken without memory
tracing; peak memory comes from a separate `tracemalloc` pass. A sample fails if the
event publisher drops an event, so the numbers always include full event delivery.

```console
python benchmarks/benchmark_refresh.py
python benchmarks/benchmark_refresh.py --sizes 10000 --profiles unchanged full
python benchmarks/benchmark_refresh.py --repeat 5 --phases --json results.json
python benchmarks/benchmark_refresh.py --payload-bytes 4096 --concurrency 50
```

`--phases` subscribes an event handler that records the duration of discovery,
snapshots, detection and planning, execution, and persistence. Every run also
reports the cost of fingerprinting one snapshot. `--json` writes the results with
the package version, Git commit, Python version, operating system, processor,
logical CPU count, physical memory, and the options used.

## Results

Measured with refresh-engine 2.0.0 (commit `3ad430e`) on CPython 3.15.2, Windows 11
(10.0.26100), an Intel64 Family 6 Model 198 processor with 20 logical CPUs, and
64 GiB of memory, using `--repeat 3 --phases` and the default 1 KiB payload and
concurrency of 10. The raw report is
[`results/windows-python-3.15-2026-11-30.json`](results/windows-python-3.15-2026-11-30.json).

| Resources | Profile | Time | Peak memory |
| ---: | --- | ---: | ---: |
| 1,000 | unchanged | 0.004 s | 0.4 MB |
| 1,000 | one | 0.005 s | 0.4 MB |
| 1,000 | hundred | 0.008 s | 0.5 MB |
| 1,000 | thousand | 0.037 s | 1.6 MB |
| 1,000 | full | 0.035 s | 1.6 MB |
| 10,000 | unchanged | 0.040 s | 3.7 MB |
| 10,000 | one | 0.042 s | 3.7 MB |
| 10,000 | hundred | 0.041 s | 3.8 MB |
| 10,000 | thousand | 0.082 s | 4.8 MB |
| 10,000 | full | 0.381 s | 15.6 MB |
| 100,000 | unchanged | 0.553 s | 39.2 MB |
| 100,000 | one | 0.530 s | 41.6 MB |
| 100,000 | hundred | 0.473 s | 41.7 MB |
| 100,000 | thousand | 0.463 s | 42.8 MB |
| 100,000 | full | 5.965 s | 164.6 MB |

For the 100,000-resource full refresh, the engine spends 0.20 s discovering,
2.38 s reading and fingerprinting snapshots, 0.15 s detecting changes and
planning, 2.08 s running operations, and 0.13 s persisting state.
Fingerprinting one snapshot costs about 7.2 µs.

### One million resources

A single-sample stress run (`--sizes 1000000 --profiles unchanged thousand full
--repeat 1 --phases`) on the same machine; the raw report is
[`results/windows-python-3.15-2026-11-30-1m.json`](results/windows-python-3.15-2026-11-30-1m.json).

| Profile | Time | Peak memory | Discovery | Snapshots | Detection and planning | Execution | Persistence |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| unchanged | 5.6 s | 369 MB | 1.67 s | 3.10 s | 0.27 s | | |
| thousand | 8.1 s | 391 MB | 2.06 s | 4.19 s | 0.39 s | 0.02 s | 0.52 s |
| full | 63.0 s | 1,589 MB | 2.29 s | 25.02 s | 5.84 s | 19.24 s | 2.32 s |

These are single measurements of in-memory overhead, not a tested operating
envelope. Real sources, operations, and state stores add their own I/O and memory.

Results vary with hardware and load. Compare runs only on the same machine, the
same Python version, and the same options, and record the environment with
`--json`.
