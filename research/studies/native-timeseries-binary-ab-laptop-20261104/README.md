<!-- REMOVE WHEN: the study is finished and its verdict is posted on ArcadeData/arcadedb-python issue 228 / PR 234 and folded into DECISIONS (native append_samples: numeric columns by address). PREPARED 2026-11-04, NOT STARTED: nothing in this folder has run on the real wheels (static checks only, no smoke: the laptop rule); the CI wheels are not downloaded and pinned yet (pin.sh); the queue lines and the skip marker are added by the parent. -->
# Native append_samples: wheel vs wheel, timed ab.py on the laptop (prepared 2026-11-04)

Standard: DECISIONS #240. All ten points are below and were written before any run.

## 1. Question and arms
Question: does PR 234 (`arcadedb_n_async_bin`: the numpy int and float columns and the integer timestamp array of `append_samples` cross by address instead of `.tolist()` plus one JSON text per chunk, issue 228) make the l4 time-series lane's whole ingest faster on the native wheel? Untimed orientation (`../paper-read-probes-20261104`, one run per cell): glue plus encode is 46.7% of the load wall. This study times it.

- A = the CI native wheel of main (`native-wheel-linux-x86_64`, push run 41659112491, source 7e64c5e5de, whose native/ and src/ trees equal origin/main 1b315c1, checked in PINS), already downloaded to `~/build-scratch/native-gb-binary-vectors-ab-20261104/dl-7e64c5e/`. B = the CI native wheel of the PR head (dispatch run of `test-native.yml` on `perf/native-timeseries-binary`, head 28b8cd7c1e), unzipped. Z = A again (A/A).
- The two wheels differ in `libarcadedb.so` (B has the new entry) and in the Python files of the PR. That is the design: the PR is the library plus the Python. Because of it the control matters (point 2).
- Each arm is pinned by sha256 (wheel, unzipped tree, libarcadedb.so) and the harness checks it at run time: `ts_ab.py` prints `INFO arm=... tree=... commit ... libarcadedb.so ... sha256 ...` and fails the run if the tree, `SOURCE_COMMIT` or the library hash is not the arm's, if the library's `arcadedb_n_async_bin` symbol is not B-only, or if `lib.TS_BIN` is not true on B and present on A or Z. `release.sh` greps those lines in a dry run before the study is released.

## 2. Figures by role
- Gating (one): `ts_ingest_wall_s`, the whole ingest of the lane's shape (`benchmarks/experiments/l4_tsbs.py` `ArcadeNativeTS.ingest`, :597-622): 2,000,000 points, 100 hosts, chunks of 100,000, columns built inside the timer from the list of `(host, epoch_s, uu, us, ui)` tuples as the lane builds them (`ts_col` list then `numpy.asarray` int64, three float64 columns, a list of host strings), `append_samples("Point", ts_col, host_col, uu, us, ui, primitive=True)` per chunk, then one `wait_completion()`. The timer ends after the wait.
- Control (one): `doc_insert_s`, a plain document insert of the same five values, 1,000,000 documents (half the points), `db.insert_many` in chunks of 100,000, rows built inside the timer. It crosses neither async entry on any arm (the columnar insert entry), so a B/A ratio away from 1.00 says the new library alone (or the `NativeExtras.async` refactor into `asyncImpl`) moved something.
- Info (reported, never decide): `append_calls_s` (the `append_samples` calls alone), `prep_s` (the harness's own column building, not bindings), `wait_s` (the final wait), `peak_rss_mib`, `rss_pre_mib`.
- Every figure is reported in `ab-score.md`, whatever its role.

## 3. Verdict rule (score.py implements it and prints the verdict)
Ratio B/A of the median per-round ratio (ab.py, `--noise`, ABBA, round 0 dropped; < 1 means B is faster or smaller).
- **SHIP** if the gating figure's 95% CI upper end of B/A is < 0.90 AND the control's B/A 95% CI lies inside [0.97, 1.03].
- **DROP** if the gating figure's 95% CI lower end of B/A is > 1.00.
- **GRAY** otherwise (report the figures, no claim; point 6 applies).
- "No difference" is claimed only if the interval lies inside [0.97, 1.03]; a CI that contains 1.00 is never read as no difference.

## 4. Validity before verdict
- **INVALID** (rerun, report nothing): the A/A control (Z/A) of the gating figure or of the control has a CI that excludes 1.00, a COLLISION is flagged by ab.py, or an arm-identity check failed (a run without `CHECK ok tsbinary` does not count; three in a row stop the script).
- **WEAK** (rerun, report nothing): fewer than 10 clean pairs for the gating figure, the control or either A/A figure, or a gating CI wider than 0.10 at the round cap.
- Invalid and weak outputs stay on disk with their reason (`weak.txt`), not deleted.

## 5. Stopping rule
Rounds 0..12, then +2 rounds at a time until the rule is evaluable (not WEAK), cap round 30. This applies only to WEAK. No extra rounds because a result looks close.

## 6. Confirmatory rerun (decided now)
A GRAY gets at most ONE confirmatory rerun, decided here before the first run: the identical arms, pins, workload and rule, into a new output folder (`OUT=ab-rerun`), rounds 0..12 with the same WEAK extension and cap. The rerun is final. Both runs are reported on the PR, the first one first. A rerun that is itself GRAY stays GRAY (no claim). Without a rerun slot (queue, cores) a GRAY is final. A SHIP or DROP of the first run is never rerun to see whether it holds.

## 7. Non-speed adoption
Not applicable: the change is adopted for speed only. If it were adopted without a SHIP (#239), the no-harm margin applies: no gating or control interval with its lower end above 1.03, and no speed claim.

## 8. Changes after a run
Any change to the rule, thresholds, figures, workload or arms after a timed run is a new study: a new `OUT`, and a new README section written before it. This folder's rule is never edited after the first timed run.

## 9. Reporting
Intervals, never single percentages. Every number in the PR comment is generated by script from the result files (`ab-score.md`, `ab.txt`). The commits measured are named: A = main 7e64c5e5de (CI run 41659112491), B = the PR head in `env.sh` (its CI run id is in `wheel.env`). The two dry-run folders and any invalid or weak runs are kept.

## 10. Precedent
PR #221's GRAY rerun (2026-11-04) was declared after the first run. From now on the clause is in the README first: point 6.

## Workload details (`ts_ab.py`, one fresh process per arm and round)
- Data: the probe's `make_points` (`../paper-read-probes-20261104/probe_timeseries.py`): hosts `host_0..host_99`, instants 10 s apart from T0 = 2026-01-01Z, integer readings 0 to 100, ordered by instant then host. Built outside every timer.
- Schema: `CREATE TIMESERIES TYPE Point TIMESTAMP ts TAGS (host STRING) FIELDS (uu DOUBLE, us DOUBLE, ui DOUBLE) COMPACTION_INTERVAL 1 HOURS` (SHARDS default), as the lane.
- Read back after the timer, a run counts only if all hold: count equals the points, the three sums equal the source sums exactly, ten instants of `host_7` (instants 100 to 109) equal the source values, the arm's own entry was crossed (B: `arcadedb_n_async_bin` once per chunk and `arcadedb_n_async` never for `append_samples`; A and Z: `arcadedb_n_async` only), and the control crossed no async entry and holds the right count.
- Isolate `-Xmx` = 80% of RAM, no `-Xms`; Python 3.12, numpy 2.5.4; cores 6,7 inside the real queue only (`run_one.sh` refuses without `run_ab.sh`).
- Estimate: about 20 to 25 s per process (data generation, a ts load of about 2 s, the control of several seconds), three processes per round, 13 to 20 rounds: roughly 15 to 25 minutes plus the gates.

## Buffer format (the PR; head 28b8cd7c1e)
- Python: `src/arcadedb/_native/codec.py:229` `sample_array` picks the int64 or float64 array per column (or None: the column keeps its JSON text); `src/arcadedb/_native/extras.py:609-669` `NativeAsyncExecutor.append_samples` builds the table (`_np.zeros(2 * (1 + ncols), int64)`, `:641`) and calls `arcadedb_n_async_bin(handle, op, json, table_address, n_table)` (`:656`); the flag and the probe are `src/arcadedb/_native/lib.py:35` (`TS_BIN`, `ARCADEDB_NATIVE_TS_BIN=0` turns it off), the signature `lib.py:248`, the missing-entry fallback `lib.py:290`.
- Java: `native/src/main/java/org/humemai/nativelib/NativeExtras.java:587` the entry `arcadedb_n_async_bin`, `:594` `TS_SLOTS = 2`, `:597` `sampleAddress` (checks the kind, the count and the table), `:614` `sampleColumn`, `:628` `sampleLongs`, `:637` `asyncImpl` (the old body of `async`), `:787` `case "append_samples"`.
- Layout: the table is `n_table` int64 values, two per slot: the data address and the element count; slot 0 is the timestamps, slot 1 + i the column i. The JSON of the call is `{"type": T, "n": N, "ts": "q" | [ints], "cols": [ "q" | "d" | [values], ... ]}`: a string entry points into the table (`"q"` int64, `"d"` float64, native byte order, the same process), a list entry is the text it always was (the host tag column). Python keeps every array alive until the call returns.

## Static checks (2026-11-04)
`bash -n` and `shellcheck -S warning` (shellcheck-py; env.sh with `-s bash -e SC2034`) on every .sh, `compile()` and pyflakes of `ts_ab.py` and `score.py`: clean. Nothing was run: no smoke of `ts_ab.py`, no `score.py` on synthetic rounds, no `pin.sh` or `prep.sh` (laptop rule for this session: no engines, no benchmarks). Their first execution is the release step's dry run (`release.sh`, queue cores 14,15), which stops with the skip marker kept if anything is wrong; a bug in `ts_ab.py` or `score.py` shows there first. `score.py` is the model's (`../native-gb-binary-vectors-ab-laptop-20261104/score.py`) with the figures and the SHIP threshold changed; the model's synthetic-round check of SHIP, DROP and GRAY should be repeated on it (`SCORE_NOISE=none`) when a core is free.

## What remains (the parent)
1. Read the CI of PR 234 (the dispatch run on the branch and the pull_request runs): if a test fails or the head moves, `PR_HEAD` (env.sh), `LABEL_B`, the `pr` line of PINS and SHA256SUMS must be re-pinned before pinning wheels. If PR 224 merges first, main moves: re-check the PR on the new main, and arm A must then be re-downloaded from a main wheel (the pin and PINS say how).
2. Download `native-wheel-linux-x86_64` of the dispatch run to `~/build-scratch/native-timeseries-binary-ab-20261104/dl-<head>/` (`gh run download RUN -R ArcadeData/arcadedb-python -n native-wheel-linux-x86_64 -D <folder>`).
3. `bash pin.sh <wheel A> 7e64c5e5de29e12665015cab4dd7865230e4a131 41659112491 <wheel B> <PR head, 40 chars> <run B>` (untimed, seconds; see the pin command in the hand-back).
4. The release step and the timed line through the queue (below). The skip marker `../laptop-night-queue-20261022/skip/native-timeseries-binary-ab-laptop-20261104@ab` holds the timed line until `release.sh` passes; a rerun (point 6) uses `OUT=ab-rerun` and its own marker id `...@ab-rerun`.

## Queue lines (for the parent; this folder added none)
See the hand-back message; the format is copied from the native-gb-binary-vectors release line and has no `|` inside the command.

2026-11-04 08:45 KST (parent): head moved to 8c5f106 (test-only fix: the longdouble case of test_sample_array_picks_the_columns_whose_tolist_it_reproduces expected None on every platform, but longdouble is float64 on Windows MSVC and Apple arm64; library and Python unchanged). env.sh, PINS and the env.sh checksum updated; wheel B comes from dispatch run 41741554269.

## Scoring note (2026-11-04 22:31 KST, a log note after the run; no rule, figure or threshold changed)

The run finished at round 30 with `ab/ab.txt` empty and every figure at 0 clean pairs. Cause: `score.py` was copied from the GraphBatch-vectors study and kept its file-prefix check (`gbv`), while this study's runner writes `tsb.<arm>.<k>.*`, so every run was skipped. Each analysis pass therefore read WEAK, and the stopping rule of point 5 (rounds 0..12, then +2 while WEAK) kept extending to the cap. The runs themselves were valid (every one prints `CHECK ok tsbinary`). Fix: the prefix check reads `tsb`, and zero readable runs is now an error, not a WEAK. Scoring replays the stopping rule exactly: rounds 0..12 scored first, and since that is not WEAK the study stops there. The official result (`ab/ab-score.md`, `ab/ab.txt`, `ab/weak.txt`, `ab/score.out`, `ab/ab/fig-*.jsonl`) uses rounds 0..12 only; the raw files of rounds 13..30 stay on disk unused. Replay folders: `~/build-scratch/tmp/sql-evidence/ta9-replay/`.
