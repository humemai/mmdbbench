# Footprint ladder

How much resident memory does an embedded engine hold at each step of a small life: process start, import, an empty database, the first rows, a count, more rows, indexed point queries, and after close? This is step 1 of [ArcadeData/arcadedb-python#346](https://github.com/ArcadeData/arcadedb-python/issues/346). It measures memory only. No speed is judged.

Engines: bare Python (the reference row), SQLite (standard library), DuckDB 2.0.1, ArcadeDB native (`arcadedb`) and ArcadeDB JVM (`arcadedb-jvm`), both 26.12.1.dev2 (the newest on PyPI on 2026-12-06; the final 26.12.1 is a new pin and a new run).

## Workload

Table `T` with an integer `id` (primary key, or a `UNIQUE` index in ArcadeDB) and a 100 byte string `v`. 10,000 rows, one count, 100,000 more rows, 200 point reads by `id`, close. ArcadeDB rows go in with `INSERT INTO T SET id = ?, v = ?` in transactions of 10,000. SQLite uses `executemany`. DuckDB uses one `INSERT ... SELECT FROM range()` per batch, because a row loop takes minutes there and nobody loads it that way. No engine option is set: the defaults are what a user gets (the JVM wheel's default heap maximum is half of the RAM).

Each (repetition, engine) is one fresh process (`uv run --no-project --python 3.12`, `python -I`) with an empty database folder. The engine order rotates by the repetition number, so no engine always runs first. A run counts only when its row count and its point reads are right.

## Figures

At each stage the process reads `VmRSS` and `RssAnon` from `/proc/self/status`, and `VmHWM` (the peak) at the end. `score.py` prints the median over the valid runs with min and max. A figure is flagged `UNSTABLE` when (max - min) / median is above 0.10. There is no pass or fail rule: the table is the result.

## Run it

```
uv run --no-project --python 3.12 python -I benchmarks/footprint-ladder/run.py --out /path/to/out
```

Options: `--reps` (default 5), `--rows-first` (10000), `--rows-more` (100000), `--points` (200). It needs Linux (it reads `/proc`), `uv`, a Java runtime for the JVM wheel, and about 1 GB of free memory. It downloads the two wheels from PyPI and checks their sha256 against the pins in `run.py`.

The GitHub workflow `footprint-ladder.yml` runs it on a hosted runner: by hand (`workflow_dispatch`, with the repetitions as an input) at full size, and on a pull request that changes this folder at a small size (one repetition, 1,000 and 2,000 rows) as a check that it still runs.

## What a CI run says

Hosted runners are shared and their neighbours change from run to run, so read the figures of a CI run as memory, not as timings, and as one run on one runner type (ubuntu-24.04, x86_64). Resident memory does not depend much on speed, but it does depend on the machine through the JVM's default heap size (a fraction of the RAM), the page cache and the kernel. The reference for the study is the timed run on a pinned laptop lane (same files, same pins). Compare the two by their rows, not by their totals.

Limits: page cache is warm for the wheel files; no service stack is imported (the Python start row is the bare interpreter); LadybugDB, the server image at idle and a breakdown inside ArcadeDB are later steps of #346, not part of this.
