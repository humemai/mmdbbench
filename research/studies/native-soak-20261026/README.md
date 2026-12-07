# Native wheel soak and leak test (2026-10-26)

A long run of the native `arcadedb` wheel from `ArcadeData/arcadedb-python` main, to catch what only shows over hours (the async callback-id leak fixed in #80 was one). Untimed: nothing here is a speed claim, the fixed query is compared only with itself.

## Wheel under test

- CI artifact `native-wheel-linux-x86_64` of the newest successful `test-native.yml` run on main: run 40238118922, 2026-10-25T22:00:22Z, "Merge pull request #80 from ArcadeData/native-async-callback-release".
- main head commit: `e60a748617a581727d2c7e481106ab804d70554e` (`arcadedb.SOURCE_COMMIT` of the wheel is the same).
- `arcadedb-26.11.1.dev0-py3-none-manylinux_2_34_x86_64.whl`, sha256 `34110a839cff6f5fce4e5cad1465c5ce1b921ffe6e94657cfa6691ad63b7ec25` (also in every `meta.json`).
- Pinned uv env: `pyproject.toml` + `uv.lock` here (CPython 3.12.13, numpy 2.5.4, scipy 1.18.1; the wheel is a path source under `~/build-scratch/native-soak-20261026/wheel/`, not committed). Run with `UV_PROJECT_ENVIRONMENT=~/build-scratch/native-soak-20261026/venv uv run --frozen python -I soak.py ...`.

## Workload (`soak.py`)

One process, deterministic seed (`random.Random("<seed>:<round>")`, vectors from `RandomState(seed*7919+vid)`), a loop of rounds. Every type is a sliding window of 60 rounds, so the database is flat once the window is full, and the row counts are checked exactly every round (a mismatch is an error).

Each round: `insert_many` of 200 documents (default commit size), 25 updates, delete of the oldest round; `graph_batch` with 30 vertices and about 90 edges, one vertex update, delete of the oldest vertices with their edges; 20 vectors into a vector index (default quantization) with the oldest deleted, plus one `find_nearest` (hit rate on a stored vector is counted); SQL point lookups, a LIKE scan, a 2-hop `expand`, a `GROUP BY`; Cypher point lookup, 2-hop, aggregation; a registered Python function called from SQL (100 calls, re-registered with `replace=True` every 5th round); async executor work with callbacks (10 `create_record`, 10 `command`, 1 `transaction`, `on_ok`/`on_error` re-set every round, a deliberately failing duplicate-key command every 10th round whose error callback must fire exactly once), `wait_completion`; then the fixed query `SELECT count(*) AS c FROM Doc WHERE grp = 3` ten times, each timed.

- Variant A: one database open for the run, closed and reopened every 40 rounds (functions, executor and vector index handle are re-created after each open).
- Variant B: a fresh open and close every round (short-lived use). Sampled after the close.
- Variant A is sampled with the database open, B with it closed.

## Measured every 60 s (`samples.jsonl`, fsynced; `checkpoint.json` holds the latest)

RSS (and anon/file/HWM/swap), Python object count after `gc.collect()`, open fds (`/proc/self/fd`), threads, `len(arcadedb._native.extras._callbacks)`, `lib.diag()` fields (this build exposes only the max heap, CPUs and provider, no heap used; the best-effort `log_heap_used_mb` is the last `heap=used/max` figure the engine printed to the log), database directory bytes, file count and WAL bytes, p50 and p99 of the fixed query and of the round time in the minute, error count, vector self-hit count, function-call count, number of opens.

## Pass rule (written before the long run, applied literally by `analyze.py`)

Per variant. The first 10% of the planned run (18 min of 3 h) is warm-up and is dropped, and so is the shutdown sample. On the remaining per-minute samples a least-squares line is fitted (time in hours) with the classical 95% interval `b +- t(0.975, n-2) * SE(b)` (a constant series: slope 0, interval [0, 0]).

| Metric | PASS when |
|---|---|
| open fds | the slope interval does not lie above 0 |
| threads | the slope interval does not lie above 0 |
| callback table size | the slope interval does not lie above 0 |
| RSS | the slope interval does not lie above 0, OR the fitted rise over the evaluation window is at most 5% of the warm-up level (the median RSS of the second half of the warm-up window) |
| fixed query p50 | the median per-minute p50 of the last 10% of the evaluation samples is within +-10% of the median of the first 10% (at least 3 samples each) |
| errors | the run ended `complete` with 0 errors in `errors.jsonl` (any exception, a failed exact-count or callback check, or the disk guard: database over 10 GB or under 3 GB free) |
| run length | at least 98% of the planned time ran |

The variant passes when every row passes. INFO only, no verdict: Python object count, anon/file RSS, database bytes/files/WAL, log heap, p99 of the fixed query, round time, vector self-hit rate. The classical interval ignores autocorrelation of the samples, so it flags earlier than a robust one would; `analyze.py` prints the slope, interval and fitted rise next to every verdict so a borderline FAIL can be read, but the verdict stays the rule above.

## Run

The clean rerun is the `MEASURE-QUEUE.txt` line `soak-clean` (`MEASURE 1`: alone on the laptop, cores 8,9, 6 h; it waits for the engine-perf block of the timed queue, global order P3, `../../CORES.md`). Do not start it by hand. The line runs `SOAK_CPUS=8,9 ./run_all.sh run-clean`: `run_all.sh TAG` runs A then B one after the other, `SOAK_SECONDS` each (default 10800), under `systemd-run --user --scope -p MemoryMax=4G -p MemorySwapMax=0` + `taskset -c $SOAK_CPUS` (default 8,9) + `nice -n 19`, so the timed pair 6,7 and the user's cores 0-3 are never used. Smoke (plumbing only), through plain `quiet_build`: `HEAVY_CPUS=8,9 NEED_GB=2 JOB_MEM_GB=6 bash ../../tools/quiet_build.sh env SOAK_SECONDS=150 SOAK_SAMPLE_S=5 ./run_all.sh smoke`.

- Markers: `run/markers.log` (start/end of each variant), `run/<V>/DONE` (JSON status, rounds, errors, end time), `run/ALL_DONE` (both DONE files), `run/<V>/checkpoint.json` (latest sample, `"status":"running"`).
- Wait: `./wait_done.sh run` blocks until `ALL_DONE`, prints one line.
- Verdict: `uv run --frozen python -I analyze.py run` (also writes `run/verdict.json`; run it any time on the partial data, the warm-up and the planned length come from `meta.json`).
- Engine log (about 15 KB/s): `~/build-scratch/native-soak-20261026/logs/<TAG>-<V>.log`, gzipped when the variant ends.

## Status

Smoke (`SOAK_SECONDS=150 SOAK_SAMPLE_S=5`, results in `smoke/`, 2026-10-26 09:26-09:31 local): both variants completed with 0 errors (A 1284 rounds, B 848 rounds), every exact-count, callback and error-callback check held, the vector self-hit rate was 1.0, the callback table sat at 3 entries in A (function, on_ok, on_error) and 0 in B, and `analyze.py` prints the verdicts. The smoke verdict itself is FAIL, which is a property of the first 150 s and not of the harness: in A the fd count followed the database file count (+4.8 in 150 s), RSS was still ramping, and the fixed query p50 rose in both variants (A 0.39 to 0.86 ms, B 0.33 to 1.24 ms) while the row counts stayed exactly flat; the database directory grew about 1.5 to 2.4 GB per hour at this round rate (about 9 rounds/s on two niced cores). The real run's first 18 minutes are warm-up, so the long run decides whether this levels off.

Long run: `./run_all.sh run` started 2026-10-26T00:31:43Z (09:31:43 local), A ends about 03:31:45Z, B follows and ends about 06:32Z (15:32 local), `run/ALL_DONE` appears then. Both variants use the rule above unchanged.

Result status (2026-10-26): both variants of the run above (tag `run`, cores 0,1) overlapped other jobs (A from 09:37 to 10:09, B from 12:45 when queued heavy jobs started), so only part of the pass rule stands from this run: the leak criteria (open fds, threads, callback table, RSS slope, errors) count; the fixed-query p50 criterion is void. `soak-clean` reruns both variants alone and decides that criterion (OPEN-ITEMS #35, DECISIONS #220).

Result status (2026-10-29 10:33 KST, `run-clean`, alone on cores 8,9 through `soak-clean`, 2026-10-29 04:23-10:23 local): both variants complete, 0 errors (A 20,604 rounds, B 18,002). `uv run --frozen python -I analyze.py run-clean`: OVERALL FAIL. A fails open fds (steps 39, 43, 45, 47, 49 in the first 0.47 h as data files appeared, then flat at 49 for 2.5 h; the fit sees the steps inside the evaluation window). B fails RSS (fitted rise +17.3% of the 259.8 MiB warm-up level, together with log heap used 135 to 297 MB) and the fixed-query p50 criterion (-12.3%, faster late). INFO: the database grew to about 1.3 GB (A) and 1.2 GB (B) and from 25 to 51 files although every type is a 60-round window, and round p50 rose about 4x (A 0.18 to 0.73 s). A 70 s smoke of `growth_probe.sh` had `Link_0` (the edge bucket) at 35 MB, the largest file. Next: `growth_probe.sh 1200 growth` (MEASURE-QUEUE `soak-growth-probe`), per-file sizes every 5 min with the database kept (OPEN-ITEMS #35).

Correction (2026-10-29 10:56 KST): `growth_probe.sh 1200 growth` attributed the growth to `Link_0`: 4,018 pages for 4,018 rounds (one 64 KiB page per `graph_batch` flush), 0.22% used, 5,257 live edges (the window). That is ArcadeData/arcadedb#10746, which we filed from the first run of this soak on 2026-10-26 and which #10836 fixed on 2026-10-28 (verified on 6ed5af5354). The wheel under test embeds engine 26.10.2 (native dev builds pin it), so run-clean measured a known, fixed bug. The B RSS rise and the round-time rise have to be judged again on a wheel whose engine has #10836. The probe database was deleted after the check (sizes stay in growth/files.txt).
