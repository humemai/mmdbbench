# Bindings glue re-hunt, 2026-10-14

WORKLIST item 7. Scope: the commits since 2026-10-04 that rewrote the read and write transports in `bindings/python/src` (`git log --since=2026-10-04`: #151 to #295). Main at `708061d800`. The first hunt (2026-10-03, `../hunt-bindings-20261003/`, issues #110 to #127) was not repeated.

## Setup

The wheel in `bindings/python/dist` (built 2026-10-08) carried every Java class of main (its bridge jar was compared class by class with a recompile of `src/java`, 0 differences) and a `core.py` older than #295, so the probes ran against an overlay package: the wheel plus the current `src/arcadedb_embedded/*.py`. Cores 8-9 (`taskset`), helper compiles in docker on cores 10-11, JVM heap 2g, MemAvailable never below 11 GB. Python through `uv run`. Fix branches were tested against an overlay with their own sources and, for the Java change, a bridge jar compiled from them (corretto 25).

## Tested (probes in `probe/`, outputs in `out/`)

| Probe | What | Result |
|---|---|---|
| p01 | 2,660 random rows (None, ints at the 32 and 64 bit edges, -0.0, NaN, infinities, unicode and control characters, Decimal, date and datetime at year 1 and 9999, bytes, nested lists, maps, sets) read by `to_list`, `iter_dicts`, `iter_chunks`, and `Result.to_dict` against the per-row path, at 0, 1, 2, 999, 1000, 1001, 1999, 2000, 2001 and all rows | 0 mismatches in 40 comparisons. A lone surrogate cannot be written from Python at all (UnicodeEncodeError), so it was not reachable |
| p02 | `query()`/`command()` parameters: short path (`DbCalls`) against the general path (`_java_parameters`), 187 shapes: ints at the 32 and 64 bit edges, bool, float, NaN, infinities, str with NUL, None, lone and multiple positional, lone list and tuple, named, empty dict, missing and extra parameters, numpy scalars, Java arrays, non-str keys, SQL and openCypher | 0 mismatches in values and `.type()`; the two reported "mismatches" are the harness calling the plain path without the `ArcadeDBError` wrapper |
| p03, p04 | insert_many JSON chunk against its per-row fallback, stored values and types | Same values; Python ints are stored INTEGER by the JSON path and LONG by the per-row path (see Observations); GROUP BY, DISTINCT, and `=` treat the two alike |
| p05 | insert_many x N (0 to 30,000) x commit_every (-1, 0, 1, 3, 7, 1000 to 25,000) x failure position (duplicate key, plain and mixed with a per-row chunk), iterator raising, caller's own transaction: 201 cases | 1 inconsistency, an iterator that raises inside the first 10,000 rows (Observations); everything else exact |
| p06 | insert_columns against the per-value path, 37 column kinds (python, numpy of every kind, pandas nullable and categorical, tuple, range, generator) | Only the documented widening (int8 to LONG, float32 to DOUBLE) |
| p07 | Parallel mode of insert_many and insert_columns: success counts, duplicates in different chunks, a per-row chunk in the middle, iterator error | Counts exact on success; a rejected batch loses its neighbours, which the docs already say (upstream behaviour of the async writers) |
| p09 | 1,500 random sequences of read operations on one result set (`next`, `iter_dicts(k)`, `to_list`, `first`, `count`, `close`, `one`, `iter_chunks`, `to_json_list`) on 12 queries, TypedRows against the old route | 0 mismatches |
| p10 | 28 rich result shapes (graph functions, TRAVERSE, MATCH, shortestPath, LET subqueries, aggregates, schema:, openCypher nodes, relationships, paths, collect, maps, 2,500 UNWIND rows) through `to_list`, `iter_dicts`, row-wise, and the old route | 0 differences |
| p13 | `to_java_float_array` for 26 inputs (strided, reversed, big-endian, float16, 2-D slices, nan/inf, overflow) | Same as `float32(list)`; 0-d and 2-D arrays raise |
| p14 | 4 reader threads (to_list, iter_dicts, per-row, first, named and positional parameters) and a writer for 25 s | 40,868 reads, every row checked, 0 errors |
| p11, p12, p15, p08 | The three defects below | Found |

## Found

| Issue | PR | What |
|---|---|---|
| [#318](https://github.com/humemai/arcadedb-embedded-python/issues/318) | [#321](https://github.com/humemai/arcadedb-embedded-python/pull/321) | `GraphBatch.new_edges` with property dicts drops edges silently when the sequences differ in length (the call without properties raises); `create_vertices` stores `{1: "a"}` as a property named `1` |
| [#319](https://github.com/humemai/arcadedb-embedded-python/issues/319) | [#320](https://github.com/humemai/arcadedb-embedded-python/pull/320) | `to_list()` batches 1,000 rows into one JSON text whatever their size: 400 rows of 1 MiB raise OutOfMemoryError in a 1 GiB heap where `iter_dicts()` and the pre-#286 `to_list()` read them (regression of #286). Fix: batches end at 4 MiB, `drained` flag |
| [#322](https://github.com/humemai/arcadedb-embedded-python/issues/322) | [#323](https://github.com/humemai/arcadedb-embedded-python/pull/323) | `insert_columns(commit_every >= 2**31)` raises where `insert_many` accepts it; `lookup_by_key` docstring example is wrong |

Outputs of the main-branch run of every probe are `out/pNN_*.main.txt`. Each PR has its test first (fails on main, passes on the branch), the repository's pre-commit, and a strict docs build. CI state is in `issues-trail.md`.

## Profiler (`scripts/profile-python/profile_bindings.py`, last report 2026-04-20)

Same arguments as the April run (`--preset full --runs 3 --records 5000 --person-count 2000 --vector-records 1500 --vector-k 10 --query-runs 100`) except `--heap-size 2g` (April used 4g; the memory rule here caps the run at 4g), cores 8-9, nice 10. The April report was taken on another machine state: this run's `jvm_startup` is 2.3x slower and the unchanged lazy scan 1.15x, so ratios near 1.0 to 1.7 on scenarios whose path did not change are machine, not code. Table generated by `compare_profile.py` from the two JSON reports (`out/profile-comparison.md`):

| Scenario | 2026-04-20 mean (s) | 2026-10-14 mean (s) | ratio | new min-max (s) |
|---|---|---|---|---|
| jvm_startup | 0.169 | 0.390 | 2.31 | 0.245-0.674 |
| db_lifecycle | 0.571 | 0.983 | 1.72 | 0.959-1.025 |
| sql_projected_lazy_scan | 2.682 | 3.094 | 1.15 | 3.081-3.108 |
| sql_projected_to_list | 6.980 | 1.304 | 0.19 | 1.265-1.336 |
| sql_full_records_to_list | 27.507 | 3.723 | 0.14 | 3.658-3.759 |
| sql_full_records_to_list_no_convert | 30.623 | 42.116 | 1.38 | 40.829-44.340 |
| sql_full_records_wrapper_scan | 4.827 | 8.171 | 1.69 | 7.947-8.378 |
| sql_full_records_to_list_retained | 24.640 | 4.475 | 0.18 | 4.441-4.498 |
| sql_aggregate_first | 0.546 | 0.685 | 1.26 | 0.631-0.790 |
| sql_aggregate_one | 0.504 | 0.679 | 1.35 | 0.654-0.694 |
| opencypher_lazy_scan | 0.297 | 0.341 | 1.15 | 0.315-0.364 |
| opencypher_to_list | 0.343 | 0.352 | 1.02 | 0.325-0.392 |
| sql_vector_neighbors_extract_hits | 1.019 | 0.335 | 0.33 | 0.329-0.348 |
| sql_vector_neighbors_followup_query | 0.378 | 0.436 | 1.15 | 0.431-0.441 |
| async_query_callback | 0.461 | 0.137 | 0.30 | 0.126-0.147 |
| export_to_csv | 17.421 | 4.678 | 0.27 | 4.603-4.765 |

What changed: the five scenarios that read rows through the rewritten paths are faster by far more than the machine difference (`sql_projected_to_list` 0.19, `sql_full_records_to_list` 0.14, `sql_full_records_to_list_retained` 0.18, `export_to_csv` 0.27, `async_query_callback` 0.30, `sql_vector_neighbors_extract_hits` 0.33). `sql_full_records_wrapper_scan` (1.69) and `sql_full_records_to_list_no_convert` (1.38) are slower than the lazy scan's 1.15; their paths (the `Result` wrapper, and `to_list(convert_types=False)` through the per-row route) were not rewritten for speed, but `Result` gained the database reference and open check in between (#117), and I did not run April's commit on this machine, so I cannot say how much of the 1.69 and 1.38 is code. Not claimed either way.

## Observations (not filed)

- The first chunk of `insert_many` is read as 10,000 rows regardless of `commit_every`, later chunks are cut at commit boundaries: an iterator that raises at row 9,999 with `commit_every=1000` leaves 0 rows, one that raises at row 24,999 leaves 24,000 (`probe/p05_insert_many_fail.py`, line "ITER-MISMATCH"). The docs say "batches committed before it stay"; both readings fit. A one-line fix would read `min(chunk, commit_every)` first.
- A load whose chunk 2 holds one non-JSON value (a date) stores that chunk's Python ints as LONG and the others as INTEGER (`out/p03_insert_many_types.main.txt`, `out/p04_mixed_int_group.main.txt`). Before #295 it was all-or-nothing. No query answer differed (GROUP BY, DISTINCT, `=`); only `.type()` and storage.
- `to_list()` of 1 MiB strings: 3.9 s against 1.7 s for the old route (`out/p08-wide-rows-after.txt`), because `TypedRows.quote` escapes character by character.
- `to_json_list()` has the same bytes-not-rows batching as #319 (`out/p08-wide-rows-*.txt`), with a `batch_size` argument; documented in #320, not changed.
- Open since April on a flake: #99 (async bulk command loses a batch), upstream ArcadeData/arcadedb#9694, fixed in 26.11.1, awaiting an engine pick-up; not touched.

## Engine suspect, not filed (reported to the user)

`DatabaseAsyncExecutor.query(language, query, callback, args...)` binds the engine's own `ContextConfiguration` as the first parameter, for positional and for named parameters. `DatabaseAsyncCommand.execute` calls `database.query(language, command, configuration, parameters)`, `BasicDatabase` has `command(String, String, ContextConfiguration, ...)` overloads but no `query` twin, so the call resolves to `query(String, String, Object...)` with the configuration as the first element. `async.command(...)` is right (the overload exists). Java reproduction with no Python: `java-repro/AsyncQueryParams.java`, output `out/AsyncQueryParams.main.txt` (the wheel's engine jars, JDK 25: `SELECT ? AS a, ? AS b` with 1 and "x" answers `a=ContextConfiguration, b=Object[]` asynchronously and `a=1, b=x` synchronously; `SELECT :k AS a` answers a `ContextConfiguration` asynchronously and 5 synchronously). The bindings reach it through `AsyncExecutor.query(..., args=...)` and `**params` (`probe/p16_async_params.py`, `out/p16_async_params.main.txt`); the executor's own tests only bind parameters through `command()`. The same answer with the pre-#172 `async_executor.py`, so it is not a regression of the glue. Not checked: whether the upstream main branch has it too (this tree's `engine/` is upstream's).

## Not reached

Server mode and the wire protocols, the importer and exporter, `TimeSeriesBatcher` and `ColumnBatcher` (not in the rewrite), `to_arrow`/`to_columns` (not rewritten), vector search results through `GraphCalls.hits` beyond the existing tests (a missing-RID hit), async executor `_positional_parameters` beyond reading it, Windows and macOS behaviour, `Database.__del__` ordering. No engine bug suspected, so no Java repro for upstream.

## CI state when this was written

PR #320 and PR #321: 50 of 50 checks green (#320 after one re-run of one failed job: darwin/arm64 Python 3.11 died with a segmentation fault in `test_python_memory_does_not_grow_with_the_row_count`, in a thread with no Python frame; the same job passed on the re-run). PR #323: 50 of 50 green when last read. None of the three is merged: the merge is yours.
