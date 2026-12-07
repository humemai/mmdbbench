<!-- REMOVE WHEN: the TA-11 verdict (native streaming results) is recorded in BACKLOG-bindings.md and the study ../native-streaming-ab-laptop-20261104 is finished or dropped. WRITTEN 2026-11-04, NOT RUN: static checks only (compile, pyflakes, bash -n, shellcheck -S warning). -->
# native-streaming-rss-probe-20261104: step 0 of BACKLOG TA-11 (UNTIMED, peak RSS)

Question: do `iter_json_batches`, `to_columns`, `to_arrow` and `to_polars` on the native wheel hold the whole 1M-row result (dicts, then converted rows) at their peak, where the JVM wheel holds a bounded amount, so that `batch_size` bounds nothing (ArcadeData/arcadedb-python issue 239, PR 242)? This probe measures the figure; the change itself is the PR and the timed A/B in `../native-streaming-ab-laptop-20261104`.

## Drop rule (pre-written in BACKLOG TA-11 "Step 0", unchanged; `score.py` prints it)
If the native peak is not at least 1.5x the data size above the JVM wheel's, drop the change with the figure. Made exact before any run: gating path `ijb` (`iter_json_batches`, batch 10,000, 1M rows); `delta` = VmHWM peak (after `clear_refs`, at the end of the read, results still referenced) minus VmRSS just before the read; `excess` = median over the reps of native `delta` minus median of JVM `delta`; `data` = the stored payload of the rows (8 + 8 + 8 + len(`cat`) bytes each, 1M narrow rows, about 26 MiB). SURVIVE if `excess >= 1.5 x data` (about 39 MiB), else DROP and say so with `excess`. The other paths are reported (info), they do not decide. An engine difference between the wheels (native image vs JVM, different engine builds) is inside `excess`; that is why the unit is a difference of two deltas and not an absolute RSS. The result is orientation for a go or no-go, not a public figure.

## What is measured, and why not rt_ab
`../result-transport-ab-laptop-20261026/rt_ab.py` (held) does record a per-path peak (`rss_<path>_<label>`, VmHWM after `clear_refs` before each path), but all paths of one workload run in ONE process, so a later path starts on the heap and the glibc arenas an earlier path grew, and its peak can sit under the baseline it inherited. This probe runs every (path, rep) in a fresh process on a fresh copy of the database and reports the delta over the baseline of that process. It records no timing figure of its own (`wall_s` is info): the timed side stays with result-transport and the A/B.

| process | content |
|---|---|
| `load` (once per wheel) | creates `T(id INTEGER, grp INTEGER, val DOUBLE, cat STRING)` with N rows (the `narrow` rows of result-transport), closes; `CHECK load` |
| `read ... PATH` (`REPS`=3 per path and wheel) | opens a copy, warms one `LIMIT 1` query, `gc`, `clear_refs`, baseline VmRSS, reads `SELECT id, grp, val, cat FROM T` through PATH, reads VmHWM; `RESULT {...}`, `CHECK read.PATH` (row count, sum of `id`, sum of `len(cat)` as generated) |
| `read ... PATH tm` (`TMREPS`=1) | the same under `tracemalloc` (Python allocations only; slower, so its own process): `tm_peak_mib` |

PATH: `ijb` (batch 10,000, gating), `ijb1k` (batch 1,000: on a streaming build its peak must not grow with N, on main it equals `ijb`), `iter_dicts` (streams: the floor), `to_list`, `to_json_list`, `to_columns`, `to_arrow`, `to_polars`, `to_dataframe`. Both wheels get the same explicit heap flag (`-Xmx2g`: `ARCADEDB_NATIVE_ISOLATE_ARGS` for native, `ARCADEDB_JVM_ARGS` for JVM); cores 8-15 (MEASURE lane); `python -I`; numpy 2.5.4, pyarrow 26.0.0, pandas 3.1.0, polars 2.1.0 (all in the uv cache, `--offline`), JPype1 1.7.1 for the JVM wheel. Memory confounds (memory: benchmark-memory-confounds): `anon_mib` (RssAnon at the end) is in every RESULT, and both wheels run client-side in one process (no server split).

## Reading the result
`out-<date>/SUMMARY.txt` (written by `score.py`): per path the median `delta` of both wheels, `excess`, the tracemalloc peaks, the data size, and the `VERDICT survive|drop` line. `survive` goes on to the study (the queue lines are in its README); `drop` is recorded in BACKLOG TA-11 and DECISIONS with the `excess` figure, and PR 242 is closed. A `to_arrow` or `to_columns` excess far above the `ijb` one is the case for the follow-up (columns built per batch), not part of PR 242.

## Wheels (pinned by sha256 in `out-<date>/WHEELS.sha256`)
Native `~/build-scratch/bindings-discovery-413f54ffe1/native/arcadedb-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl`, JVM `~/build-scratch/bindings-discovery-413f54ffe1/jvm/arcadedb_jvm-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl` (both bindings main 413f54ffe1, whose `_native/database.py` is the pre-change code). `PINS` holds the hashes.

## MEASURE line (text; the parent adds it; MEASURE 1: it reports RSS, runs alone; no pipe inside the command)
`native-streaming-rss-probe | 1 | 6 | 6 | 8-15 | bash $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/native-streaming-rss-probe-20261104/run.sh $BUILD_SCRATCH/bindings-discovery-413f54ffe1/native/arcadedb-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl $BUILD_SCRATCH/bindings-discovery-413f54ffe1/jvm/arcadedb_jvm-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl > $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/native-streaming-rss-probe-20261104/queue.out 2>&1`

NEED_GB 6 and JOB_MEM_GB 6 (below the 8 GB heavy-lane gate): derived from the 1M-row dict result of about 0.4 GB per copy times two on native `to_json_list`, plus the 2 GB heap flag on the JVM wheel; not measured. Cost: 72 processes of 20 to 40 s, about 30 to 45 min (derived, not measured). Smoke first, by the lane only: `SMOKE=1` (N=20000, one rep) through a MEASURE line that sets it.
