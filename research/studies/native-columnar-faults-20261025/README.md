# Fault and concurrency probe of the native columnar bulk insert (PR #514), 2026-10-25

Owner rule: a bindings best practice needs many `ab.py` runs (speed, queued separately) AND fault/concurrency probes (robustness). This folder is the second half for humemai/arcadedb-embedded-python#514 (branch `native-columnar-strings`). Method: the one of `../concurrency-contract-20261024` (separate child process, `kill -9`, reopen, verify).

Wheel: `arcadedb_embedded_native-26.10.2.dev1+colstr` (prototype, sha256 in `envs/SHA256SUMS`; pinned by `envs/native/uv.lock`). Both paths run from this one wheel: **columnar** is the default, **json** is `ARCADEDB_NATIVE_BULK=0` (the old per-chunk JSON entry). Every difference between the two columns is therefore the path's.

## Pass rule (written before any run; fixed)

Units are (case, API, shape, path). APIs: `insert_many` (rows, `commit_every=C`) and `insert_arrow` (the entry `insert_dataframe` also ends in; `batch_size=C`). Shapes: `onecall` = one API call for the whole load, chunk commits inside it; `calls` = one API call per chunk of C rows (one transaction each). Data are a pure function of the row id (int, int, double, 2 strings with unicode, a nullable string, a bool, an 8-float32 vector), so a verifier rebuilds any row from its id.

A unit is **VOID** (re-run, never PASS) when: the columnar runs sent no `arcadedb_n_insert_colp` crossing, or the json runs sent one (the crossing counts are logged with every ack); or fewer than 90 % of its kill runs were killed mid-load.

Case 1, kill -9 mid bulk load, 20 kills per unit, a fresh database per kill (so the verifier can scan all of it), reopened after the kill. In **every** run of **every** unit of both paths:
- the database reopens; `CHECK DATABASE` has no flag; it is writable afterwards;
- every chunk the writer acked (side file, fsync before the print; `calls`: after the API call returned, `onecall`: when a reader thread of the writer saw the rows committed) is present, exactly once: 0 acked chunks lost;
- 0 partial chunks: the rows of the run are the contiguous ids `base..base+m-1` and `m` is a multiple of C (or the full load);
- 0 torn documents: every stored row has every column, equal to the source;
- 0 duplicate ids; the unique-index range count equals the scan count.

Case 2, failure mid-way (duplicate key under UNIQUE in chunk k, three variants, plus a wrong-typed value in chunk k): the call raises `ArcadeDBError`; rows `0..k*C-1` are committed, the failing chunk left 0 rows, no transaction is left active; the next load works; the same counts after reopen. The outcome tuple (raised class, error marker, counts) is identical on both paths.

Case 3, malformed input: public calls with ragged or empty columns write 0 rows and give the same outcome on both paths; on the columnar path the packer's lower-level entry (the test helper `_send` of `test_native_columnar_insert.py`: a bad address table, bad offsets, short bitmap, unknown kind, wrong sizes, a bad value late in a table whose commit interval is smaller than the table) returns `ok: false`, stores 0 rows, and leaves the process and database usable. The JSON path has no such entry: marked n/a.

Case 4, readers during a bulk load (4 reader threads on the writer's Database): 0 torn documents; the visible ids are always the contiguous `0..m-1`; `m` is a multiple of C (0 partial chunks visible); `m` never decreases per reader; `calls` shape only: `m` is never above the rows of the chunk whose call has begun (no uncommitted chunk visible) and never below the rows of the last chunk whose call has returned (no committed chunk invisible); 0 reader errors.

Comparison: a metric that breaks the rule on the columnar path is a FAIL of the columnar path, whatever the json path does. A break on the json path only is recorded as a json-path finding and does not fail columnar. Any difference between the two paths in a deterministic outcome tuple (cases 2, 3) is a FAIL of the columnar path. The probe **PASSES** only if every unit of every case is PASS, no unit is VOID, and `results/DONE` exists.

## Run

Environment: `~/build-scratch/native-columnar-faults-20261025/env` is a `uv` project (`envs/native/pyproject.toml` + `uv.lock`, wheel copied to `../wheels/`, sha256 in `envs/SHA256SUMS`; if PR #514 is rebuilt, copy the new wheel there, edit the path and `uv lock`).

Full run (resumable: a unit with a `results/<unit>.json` is skipped; ends with `results/DONE` holding the verdict, and `results/RESULT.md`), cores 0-3, memory-gated:

```
cd $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/native-columnar-faults-20261025 && HEAVY_CPUS=0-3 NEED_GB=4 bash ../../tools/quiet_build.sh bash $PWD/run_all.sh
```

It holds the quiet flag (no new timed A/B starts) for its whole run, about 30-35 minutes: 1 control, 2 deterministic units (cases 2, 3), 8 reader units (case 4: 5 reps, 4 readers, 300k rows, C=10k), 8 kill units (case 1: 20 kills each, 400k rows, C=10k; 160 kills at about 8 s). `run_all.sh smoke` (10k rows) and `smoke2` (kill units only, 3 kills at full size) are the smoke runs kept in `results/smoke`, `results/smoke2`.

## Amendments (after the 10k-row smoke, before the full run)

The smoke tests the probe, not the engine. Findings of the smoke and what changed:

1. Case 4: a reader scan sometimes sees a partial chunk (`m % C != 0`) while a chunk commits, on **both** paths (about 0.03 % of scans: an engine READ_COMMITTED scan against a multi-page commit; torn documents, gaps, lost visibility and uncommitted rows were 0). The rule "0 partial chunks visible" cannot be a property of the path, so it is now judged comparatively: **columnar fails only if its count is above 0 while the json count for the same API and shape is 0**; if both show it, it is reported as an engine-level finding. All other case 4 counters stay at 0 on both paths.
2. Case 2 `wrong_type` through Arrow is refused whole by the API (`TypeError`, nothing written) before any chunk: the expectation is 0 new rows for a refusal before the first write (the outcome must still be equal on both paths).
3. Case 3 public calls: `commit_every` is 10 (one chunk), so a refusal stores 0 rows; the late bad value call keeps `commit_every=4` and expects the 8 rows of the two earlier chunks.
4. A negative control (`kill.py control`, unit `control`) was added: the verifier must accept a clean load and flag a deleted row, half a chunk, a changed text, a changed vector and a removed column. A probe that cannot fail proves nothing.
5. The kill window is calibrated per unit (one uninterrupted writer; the window is 90 % of its first-ack-to-exit time).

## Smoke results (2026-10-25, this wheel, cores 0-3)

- `smoke` (10k rows, 1-2 kills per unit): control PASS (clean load accepted, deleted row, half a chunk, changed text, changed vector, removed column all flagged); cases 2 and 3: all subcases ok on both paths, outcomes equal, packer-level corrupt tables refused with 0 rows stored; case 4: no torn document, gap, regression or uncommitted row on any unit (partial chunk visible on both paths, see amendment 1). Three onecall kill units are VOID at this size only (a 10k load ends before a kill can land).
- `smoke2` (kill units at 400k rows, 3 kills each, mid-load 3/3 everywhere): 8 of 8 PASS, 0 lost acked chunks, 0 partial, 0 torn, 0 duplicates; columnar runs sent only `arcadedb_n_insert_colp`, json runs none.
- This is a smoke, not the result: the rule needs the full run (20 kills per unit, 5 reader reps).

## Follow-up 2026-10-25: does REPEATABLE_READ stop the partial chunk? No (ISSUE-DRAFT.md written, not posted)

Question: is "a reader scan sees part of a concurrent multi-page commit" (case 4, amendment 1) just READ_COMMITTED behaviour? Setup: `isolation.py` (case 4 reader, one writer committing 30 chunks of C=10k, 300k rows, 4 readers, 5 reps; each scan in its own transaction `BEGIN ISOLATION <level>` or outside any; a pre-flight per database checks the level is in effect: a second read repeats at RR, differs at RC), run by `run_isolation.sh` / `run_isolation_main.sh`, cores 8-15 via quiet_build; results in `results/isolation/`, table by `summarize_isolation.py`. Raw rate outside a transaction is 0.10-0.16 % of scans (the 0.03 % of amendment 1 came from the 10k-row smoke).

| engine | outside a tx | READ_COMMITTED | REPEATABLE_READ |
|---|---|---|---|
| JVM wheel 26.10.2.post1 | 183 / 165,351 | 331 / 91,386 | 405 / 139,102 |
| JVM wheel 26.11.1.dev0 (humemai main 2817fd1c3f, engine of ArcadeData main 2026-10-22) | 193 / 119,150 | 293 / 89,839 | 297 / 75,100 |
| native prototype 26.10.2.dev1+colstr | 191 / 189,276 | 343 / 85,851 | 334 / 65,331 |

Plain SQL INSERT writer (no bulk API), JVM 26.10.2.post1, 3 reps: 94 / 407,787 outside, 308 / 327,896 at RR. `SELECT count(*)` as the scan: 0 / 1,549,058 outside, 0 / 951,437 at RR. Every other counter (uncommitted visible, committed invisible, gaps, regressions, errors) is 0. `repro_partial_commit_scan.py` (20 commits of 10k plain INSERTs, 4 readers): RC 71 / 56,118, RR 74 / 49,446, outside 37 / 81,943. T has ONE bucket; the same `m` come back every run (chunk boundary + 100-odd rows more per chunk), which fits a scan that sees the first published page of the commit and not the rest.

Decision: REPEATABLE_READ does NOT remove it (it pins a page only when first read; a scan reaches later pages after the commit published them). The engine javadoc of `TRANSACTION_ISOLATION_LEVEL` documents partial observation of a multi-page commit under READ_COMMITTED, and upstream #9369 (closed, fixed in #9385) says "a commit makes its pages visible one at a time" and excludes range scans; no issue covers a type scan. So the draft is a question plus a request (scan gets the ConsistentKeyLookup-style publication-sequence check, or the docs say a scan can see part of a commit at both levels), not a claim of corruption. Expect "documented" as the likely answer. For the columnar PR #514 nothing changes: the effect is engine-level and equal on all paths.
