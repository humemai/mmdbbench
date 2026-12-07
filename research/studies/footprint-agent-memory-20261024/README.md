# Footprint at agent-memory scale (2026-10-24)

REMOVE WHEN: the numbers are in the bindings docs (memory and disk section) and the disk-overhead finding is filed upstream or dropped.

Question: how much memory and disk does ArcadeDB use for an agent-memory store (10k, 100k, 1M entities) on the published wheels,
and does the SciPy-paper disk ratio (about 45x LadybugDB, older engine) hold on the current release? Untimed: no speed claim anywhere.

## Pins

- JVM wheel: `arcadedb-embedded==26.10.2.post1` (cp314 manylinux_2_34_x86_64, sha256 `04412db41eabac62a422d20ed9ad8bdfaa958d5cb3d7cdd522a43a5b55c57458`)
- Native wheel: `arcadedb-embedded-native==26.10.2.dev1` (py3-none manylinux_2_34_x86_64, sha256 `b9a486957bb578f1fcaf84671eb764048829f7d588d9b5d0271652029b7c2da6`)
- References: `ladybug==0.21.2`, `sqlite-vec==0.1.9` (SQLite 3.50.4 from CPython 3.14.5). Latest on PyPI on 2026-10-24.
- Installed with `uv add` into three uv projects under `~/build-scratch/footprint-agent-memory/{jvm,native,ref}`; `uv run --frozen` verifies the lockfile hashes.

## Workload (same data in every engine, `cell.py`)

- Entity i (0..n-1): `key` e%07d (unique index), `name`, `kind`, `ts` (LONG), `embedding` 1024-d float32, unit length, seeded numpy (`default_rng([20261024, i // 100])`).
- Relationship: 3 edges per entity (entity 0 has none) to earlier entities, `rtype` and `ts`; so about 3n edges.
- Written in transactions of 100 entities (with their 300 edges), through the public Python API: `db.transaction()` + SQL `CREATE VERTEX ... SET ... embedding = ?`
  (vector bound with `to_java_float_array`, as docs/guide/vectors.md says) and `CREATE EDGE ... FROM (SELECT ... WHERE key=?) TO (...)`.
- Indexes created before the load (continuous small writes): `CREATE INDEX ON Entity (key) UNIQUE` and
  `CREATE INDEX ON Entity (embedding) LSM_VECTOR METADATA {"dimensions": 1024, "similarity": "COSINE"}` (SQL defaults, no other tuning).
- Query phase: 100 seeded probes, each query vector = the stored vector of a probe entity. Per probe two statements:
  vector top-10 with a 1-hop projection (`vectorNeighbors` ... `out('REL').key`) and a key-filtered 1-hop (`WHERE key = ? ... out('REL')`).
  Checks: 10 rows; the probe is the top-1 row; every returned row's out-neighbours equal the generator's; the key-filtered hop returns the 3 expected keys.
- Phases are separate processes: `load` (create, load, close), `query` (fresh process: open, 100 probes, close), `compact` (open, `COMPACT INDEX *`, close).
  So "RSS after reopen" is a fresh process. `peak` = VmHWM (the query phase resets it with `clear_refs` after open).
- Disk = allocated blocks (`st_blocks * 512`) of every file in the database directory, grouped by file kind; the table also keeps the apparent size in `results.jsonl`.
- Arms: `jvm-default` (bindings default heap), `jvm-2g` (`jvm_kwargs={"heap_size": "2g"}`), `jvm-512m` (`"512m"`), `native-default`, `native-xms512m` (`jvm_kwargs={"jvm_args": "-Xms512m"}`).
  The "default" heap is 50 percent of the memory the JVM sees; the job runs in a 12 GB scope, so the printed `max heap` is what the JVM really got.
- LadybugDB and SQLite + sqlite-vec at 100k only, defaults. Ladybug: `INSTALL VECTOR` / `LOAD VECTOR` and an HNSW index after the load; SQLite: `vec0` (brute force, no ANN index).
- 3 repetitions per cell. Runtime (java.vm.name or the native isolate) is in every row. The runner never filters stderr and stops with exit 3 after 3 phases in a row with no RESULT line.

## Run

```
cd <this folder>
NEED_GB=11 JOB_MEM_GB=12 setsid nohup bash ../../tools/quiet_build.sh bash $PWD/job.sh > run.out 2>&1 < /dev/null &
tail run.out        # "DONE bad_phases=N" is the last line
python3 table.py > table.md
```

Files: `cell.py` (one phase of one cell), `run.py` (matrix runner), `job.sh`, `table.py`, `results.jsonl` (one line per phase), `run.out` (rows and unfiltered child stderr), `table.md` (generated).

## Result

See `table.md` (generated from `results.jsonl`; regenerate it, do not edit it).

## Status

2026-10-24 03:40: 10k and 100k finished (3 reps per cell, all 7 arms at 100k). The 1M scale is running (pid of the runner: see `run.out`; last line `DONE bad_phases=N`).
Regenerate `table.md` after `DONE`, then commit `results.jsonl` and `table.md` again. `run.out` and `log/` are not committed.
