# Vector index under kill -9 and under concurrent writers (humemai/mmdbbench#107)

Two correctness studies on the ArcadeDB engine API (JDK 21 and 25): does a reopened database equal the committed set after `kill -9` at controlled points, and do concurrent writers and readers see exactly what they should while the vector index rebuilds. The questions, the rules and the judge are written here and in `score.py` before any run of the registered study. This page was published on 2026-12-07 and no registered run exists yet.

## Status

| part | state |
| --- | --- |
| rules | registered here (sections 3 and 4 and the amendments below); a rule change after a run is a new study |
| harness | `src/*.java`, `prep.sh`, `run_all.sh`, `run_ab.sh`, `score.py`; the version of 2026-11-07 compiled and ran a dry run on 26.11.1 on 2026-11-11; the null-row counter and the matched-control changes of 2026-11-27 (A3, A5, A6) are compiled for the first time by the smoke, see "Smoke" |
| smoke | a rehearsal on 26.11.1 (the engine jars the harness was written against), never a result |
| registered run | pin declared: 26.12.1 (A1, jar sha256 and build in `env.sh`); runs untimed on the laptop through the Tower queue (A7), then `OUT=a`, `OUT=b`, `OUT=summary` |

## Running it

Needs `uv`, Linux with `taskset`, and two JDK trees (Temurin 21 and 25) as `$JDKBASE/jdk21` and `$JDKBASE/jdk25`. `fetch_jars.sh` copies the release jars out of the `arcadedb-jvm` wheel (`prep.sh` calls it when the jars are missing; the sha256 of the engine jar is checked against the pin in `env.sh`).

```
export JDKBASE=$HOME/jdks            # holds jdk21/ and jdk25/ (laptop: $HOME/build-scratch/jdks)
export CPUS=12-15                    # optional: the cpus every java process is pinned to (default: the cpus this shell may use)
OUT=build bash run_ab.sh             # jars, sha256 check, compile with both JDKs, seed templates
OUT=smoke bash run_ab.sh             # (build if needed), then the dry run on both JDKs, then score.py on its output: a rehearsal
OUT=a bash run_ab.sh                 # study A (needs prep.OK and dry.OK in $BASE/markers)
OUT=b bash run_ab.sh                 # study B
OUT=summary bash run_ab.sh           # score.py a and b over the counted output, results/summary.txt
```

Output goes to `results/<label>/` next to the scripts (`RESULTS` overrides it). Templates, jars, markers, work copies and the lock are in `$BASE` (`BASE` defaults to `~/.cache/mmdbbench-vector-crash`), never into the source tree. Memory: a child JVM has 1 GB heap in study A and 2 GB in study B; declare 3 GB and 5 GB for a job runner. Estimates (design figures, not measured): prep 5 to 10 minutes, study A about 2.5 hours, study B about 3 hours.

## Amendments to the first draft of the rules (2026-11-07), all written before any run

- A1, engine: the 26.12.1 release jars from the `arcadedb-jvm` wheel on PyPI (was 26.11.1, `a3a5d12457`; now `c55540759ba455cde88f8232567779a6142e9984`, jar sha256 in `env.sh`). The build number is `buildNumber` in `com/arcadedb/arcadedb.properties` of the engine jar.
- A2, host: the registered run is on the benchmark host (12 logical cpus visible to the engine) instead of six laptop cores. Rule 10 keeps `min(M, 6 cores)`.
- A7, host (replaces A2 for the counted run): the counted run is on the laptop, untimed, through the Tower queue, because both studies judge correctness and no figure of them is a timing claim (the latency tables of study B stay descriptive). Every java process runs under `taskset` on the cpus the job may use, so the engine sees that many cpus; rule 10 keeps `min(M, 6 cores)`. Output goes to `results/<label>/` of the kit folder; the kit folder carries `SHA256SUMS`, its work folder and its lock are `$BASE` (`env.sh`). Declared 2026-12-17, before any counted run.
- A3, `null_rows`: a search result row without an `id` is counted and the thread goes on. **Any `null_rows` is a FAIL**, in A and in B. The verdict is the same as before (the harness raised a `NullPointerException`, counted in `exceptions`), but a reader no longer dies. This happened in the 2026-11-11 smoke: in the heavy cell at 1,000 rows all four readers died that way in `Common.ids`. Whether it is an engine fault (for example a row deleted between the search and the record load) is not established; it needs a reproduction on the engine API before anything goes upstream.
- A4, judge: a kill point or cell that is missing is `INCOMPLETE` (before, it was left out and the study could pass); a violation is `FAIL` even when the unit is also short; the last line is `STUDY <A|B> VERDICT: PASS|FAIL|INCOMPLETE`; exit 0 judged, 3 incomplete.
- A5, rules 2 and 3 (graph misses and recall against the controls) are replaced, because they were confounded with the length of a run: recall falls as the table grows, and the controls stopped early (300 to 1,500 ms), so in the 2026-11-11 smoke four kill points would have failed with no violation (table below). Now there are **40 valid control runs per JDK** (attempt cap 80), each stopped after a time drawn uniformly from 300 ms to `2 x D + 2,000` ms (D: the calibrated rebuild duration of that JDK; the child's time limit is that stop time). A killed run is compared only with the usable controls of the same JDK whose row count (table rows after reopen) is within 15 percent of its own (`|control - run| <= 0.15 x run`). With fewer than 3 such controls the run is **not comparable**. A kill point in which more than half of the valid runs are not comparable is `INCOMPLETE`. The margins are unchanged: recall at least the matched minimum minus 0.02; graph misses at most the matched maximum.
- A6, `null_rows` outside the verifier: the workload process and the first-query process report their rows without an id too (`child_null_rows`; before, only the verifier's count was written). Null rows count over every run of a kill point, valid or not. The calibration runs are not judged.

## Points settled on 2026-11-27, before any run

| # | point | decision |
| ---: | --- | --- |
| O1 | recall and graph-miss rules confounded with row count | changed: A5 |
| O2 | valid kills per kill point and JDK | 20, as registered. Report the bound with the result: 0 of 20 bounds the per-kill violation rate below about 14 percent at 95 percent confidence |
| O3 | engine version | 26.12.1 (A1) |
| O4 | `null_rows` | FAIL (A3, A6) |

Smoke of 2026-11-11, JDK 25, one run per kill point (never a result), generated from its result file; it is the reason for A5:

| kill point | table rows | recall_mean | below the one control minus 0.02 |
| --- | ---: | ---: | --- |
| `reopen` | 5,134 | 0.9440 | no |
| `control` | 6,197 | 0.9165 | no |
| `insert` | 7,069 | 0.9000 | no |
| `aftercommit` | 7,676 | 0.8820 | yes |
| `graphwrite` | 10,282 | 0.8180 | yes |
| `rebuild` | 11,287 | 0.8100 | yes |
| `swap` | 11,389 | 0.8020 | yes |

## Carried from the first draft (with the amendments above)

A. After `kill -9` of the engine's process at a controlled point, does a reopened database keep every committed vector, drop every rolled-back one, honour every committed update and delete, and answer vector searches correctly (exact and graph)? How long until the first query answers?

B. With several writer and reader threads in one process while the index rebuilds, does every writer see its own committed vector (from its own thread and from another thread), does no thread see an uncommitted vector, and do operations finish without exceptions or hangs? Descriptively: query and insert p50 and p99 per phase (no rebuild, rebuild running, swap). With M small indexes (200 to 800 vectors) written by M threads: does throughput scale, and what does the process-wide rebuild permit (`maxConcurrentRebuilds`, default 1) do?

What this does NOT test: power loss or OS crash. `kill -9` stops the process; the operating system still flushes its page cache, so `txWalFlush` settings (fsync policy) cannot show up here. Stated so that a pass is not read as an fsync claim.

## 3. Pre-registered rules

Definitions. `valid` kill = the child exited with code 137 (SIGKILL), the kill point's trigger was observed, and the child was alive when the kill was sent. A kill point needs 20 valid kills per JDK (at most 40 attempts); fewer = INCOMPLETE, never PASS. Delays are drawn from a random generator seeded by (kill point, JDK, attempt), so a rerun reproduces them.

Study A, per JDK and kill point (control = same workload, clean close, no kill; 40 runs, A5):

1. Zero tolerance, summed over the valid runs of the kill point, each must be 0: `lost` (an insert acknowledged by `commit()` is not in the table, unless a delete of it was started), `bad_vec` (a stored vector equals no version in [last acknowledged update, last started update]: lost update, stale or torn vector), `phantom_rb` (a row of a transaction that was rolled back, or killed before its commit call, is present), `deleted_present` (an acknowledged delete is present), `unknown_rows` (a row nobody started inserting), `partial_txn` (an insert transaction of 1 to 20 rows that was never acknowledged is present in part), `dup_rows`, `bad_vec_type`, `idindex_bad` (the unique id index disagrees with the table scan on 300 present ids and on deleted ids), `exact_miss` (the engine's SQL exact scan `vectorCosineSimilarity ... ORDER BY ... LIMIT 1` over 300 sampled present ids and the last 100 acknowledged commits does not return the id itself), `exact_sql_mismatch` (the SQL exact top-10 differs from the harness's own brute-force top-10 over the table rows, 20 held-out queries), `ghost` (any graph search returns an id that is not in the table, in any of the queries below), `deleted_returned`, `graph_miss_recent` (an id among the last 100 acknowledged commits is not in the top 10 of the graph search for its own vector), `verify_exception` (reopen or any check throws). `null_rows` and `child_null_rows`: 0 over every run (A3, A6).
2. Graph self-search, all other ids: `graph_miss` of a killed run (self query, `efSearch` 100, top 10, over every id the workload touched plus 1,000 sampled seed ids) must not exceed the maximum over its matched control runs (A5; the engine is approximate, so zero is not demanded where a clean control is not zero).
3. Recall: `recall_mean` of a killed run (200 held-out queries, graph top-10 against the brute-force top-10 over the table rows) must be at least the minimum over its matched control runs minus 0.02 (A5). Rules 2 and 3 decide a kill point only when it is complete (20 valid kills, coverage, and at least half of them comparable); otherwise it is INCOMPLETE unless rule 1 already fails it.
4. Coverage, so that a pass means something: `rebuild`: at least 50 percent of the valid kills with a rebuild running at the kill (`rb_alive_at_kill`); `swap`: at least 50 percent in the swap zone (rebuild running and at least 85 percent of the calibrated duration D elapsed, or the rebuild ended at most 300 ms before the kill); `graphwrite`: at least 50 percent with a graph file change seen (guaranteed by the trigger). A kill point below its coverage is INCOMPLETE.
5. Descriptive only, no threshold: `open_ms`, `first_q_ms` (the first vector query after reopen: loads or rebuilds the graph on the query thread), `second_q_ms`, `settle_ms` (until no rebuild runs and the delta count is stable). A `first_q_ms` above 30 s on this 5,000-row database would be reported to the maintainers as a finding; it is not a pass/fail input.
6. Overall A verdict: PASS only if every kill point on both JDKs is PASS. Any single violation of rule 1 is FAIL, and is reproduced by rerunning that kill point with the saved run directory (ledger plus database kept) before anything is filed upstream. A run kept only for rules 2 or 3 has no saved directory: its figures are in the result line.

Study B, per cell (rep):

7. Zero tolerance, each must be 0 in every rep: `ryw_same_miss` (the writer's own vector is not in the top 10 of its immediate query, same thread, after commit), `ryw_other_miss` (a committed vector is not found by a different thread, which takes it from a queue after commit), `ryw_tx_miss` (not found by its own transaction before commit), `dirty_read` (a reader that sees the writer's transaction still open, before the writer called commit, finds the uncommitted vector), `del_found` (a deleted vector is found by its own thread after the delete commit), `exceptions` after up to 10 retries on `NeedRetryException` (retries are counted, not failures), `workers_failed`, `count_mismatch` (final `count(*)` differs from initial rows plus acknowledged inserts minus acknowledged deletes), `final_miss` (1,000 surviving rows queried after the run), `hang` (no operation completed for 60 s, or a thread did not stop within 120 s; stacks and a deadlock check are printed and the process halts with code 3), `cross_index_leak` (many-small: a result from another index), `null_rows`.
8. A heavy or light cell with no rebuild at all (`async_rebuilds` plus `rebuilds_not_seen_as_async` equals 0 (an older output names the second field `inline_rebuilds`)) is INCOMPLETE, not PASS (longer duration or more writers is a new study).
9. Latency (descriptive, no verdict): per kind (insert, insert_extra, q_same, q_other, q_plain, delete) and phase (idle, rebuild, swap): n, p50, p99, max, median over reps. `insert_extra` (transactions that hold open 1 ms or run an in-transaction query) is reported apart and is not part of `insert`.
10. FLAG, not fail (for the maintainers' attention only): many-small total throughput at M = 16 or 64 below 0.5 x min(M, 6 cores) x the M = 1 throughput; and a q_same or q_plain p99 in the `rebuild` phase more than 10 x the `idle` p99 of the same cell.

11. Probe of a final miss (descriptive, no verdict, no rule change): `final_miss` stays the gate and stays 0 or FAIL. For each missed id the harness prints one `FINAL_MISS id=... in_table=... rank_k100=... rank_ef=... exact_rank=...` line after the sample is done, and the `RES` line carries the counts. `in_table`: a read by id finds the row. `rank_k100`: 1-based rank of the id in `vectorNeighbors` with k 100 and `efSearch` 100 (-1: not in the 100). `rank_ef`: the same with k 100 and `efSearch` 1000. `exact_rank`: 1 plus the number of rows whose stored vector has a strictly higher dot product with the query than the row's own stored vector (an exact scan over every row, vectors are unit length so this is the cosine order); it must be 1, and -1 means the row has no readable vector. The line also has the rows in the table, `rebuild_count_delta`, `rebuild_count_end`, and `rebuild_running_at_end` (an async rebuild still running when the sample was taken). `RES` fields: `final_miss_absent` (no row with that id), `final_miss_ranked_low` (in the table, found by one of the two larger searches), `final_miss_not_found` (in the table, found by neither), `final_miss_exact_not_1` (counted besides those three: the stored vector is not its own nearest), `final_probe_errors` (the probe threw), `final_rebuild_running`, `final_rebuild_count`. The three classes add up to `final_miss` unless the probe threw. `score.py b` prints these under the verdict line of a cell that has a final miss. The JVM property `-Dvcc.probe_force=N` probes the first N sampled ids even when nothing missed (printed with `forced=1`, never counted); it is for the smoke of the probe only and is 0 in every counted run.

A rule change after any run is a new study. Violation counts are reported as counts with the saved run directories, never as percentages.

## 4. Study A design (crash consistency)

Files: `src/CrashStudy` (modes seed, child, firstquery, verify, drive), `src/Common`, `run_all.sh`.

- Template: type `Memory (id LONG, embedding ARRAY_OF_FLOATS)`, unique index on `id`, LSM_VECTOR on `embedding` (COSINE, dimension 128, engine defaults), 5,000 rows at version 0, graph built by `CREATE INDEX`, closed cleanly. Copied per run. Vectors are deterministic unit vectors of (id, version), so the verifier recomputes every expected vector and no vector file is stored.
- Workload (child, one thread, loops until killed, 90 s cap): 55 percent insert batches of 1 to 20 rows in one transaction; 10 percent transactions of 1 to 5 inserts that are rolled back (ids in a separate range); 15 percent update of a random live id (a new version); 12 percent delete of a random live id; the rest queries; one query every 5 steps (the search path is what triggers the count-based rebuild: with 5,000 nodes the effective threshold is `max(100, min(0.2 x 5000, 50000))` = 1,000 mutations, which the workload reaches within a second or two).
- Ledger (page-cache durable, one `write()` per line, so a SIGKILL cannot lose a line): intent lines before the transaction (`II`, `XI`, `UI`, `DI`), acknowledgement lines after `commit()` returned (`I`, `U`, `D`). A row may exist in the table without an acknowledgement (killed between commit and ledger write): counted as `durable_unacked`, allowed. An acknowledged commit that is absent is a violation; a rolled-back or never-committed row that is present is a violation.
- Kill points (the driver kills with SIGKILL; the child prints `M ...` marker lines that the driver reads):
  - `insert`: 50 to 1,500 ms after the child is ready, during the mixed stream.
  - `aftercommit`: right after the k-th acknowledged commit (k uniform 5 to 404), plus 0 to 3 ms.
  - `rebuild`: after the first `asyncRebuildInProgress` was seen (3 ms poll of `LSMVectorIndex.getStats()` by a watcher thread), at a delay uniform in 0 to 1.2 x D, D = median duration of the first async rebuild under this workload on this JDK, from 5 calibration runs (`calib`, uninterrupted, at least 3 valid). D ends at the publish of the new graph (`graphRebuildCount` moves), not at the end of its persistence: ArcadeDB 26.12.1 publishes first and then persists while `asyncRebuildInProgress` stays set. Only when the publish and the whole persistence fall between two 3 ms polls does D end at the flag clearing, which is then less than one poll later. The persistence is the target of the `graphwrite` kill point below.
  - `swap`: after the same marker, at 0.90 to 1.15 x D, which straddles the end of the build and the publish of the graph under the write lock. The driver cannot see the swap itself; the coverage rule 4 measures how many kills landed there.
  - `graphwrite`: 0 to 80 ms after the watcher saw a change of the graph, ordinal map or manifest files (`vecgraph`, `vecordmap` in the database directory) after a rebuild started: the persisted-graph write that follows the swap (WAL disabled for those chunks).
  - `reopen`: a first crash during inserts (300 to 1,000 ms), then a second kill at 0 to 1,500 ms after the start of a process that only reopens and runs one vector query (kills inside open, `loadVectorsFromPages`, the gap re-queue or the first graph build); then verify on the twice-crashed database.
  - `control`: clean close after 300 ms to `2 x D + 2,000` ms of workload, no kill (A5).
- Verify (a fresh process): open (timed), first and second query (timed), settle, ledger parse (a torn last line is ignored), full table scan, the checks of rules 1 to 3, the descriptive figures of rule 5. Prints one `RES` line, plus up to five example ids per violation class (`EX`). The "exact search" is the engine's SQL scan and a brute force in the harness over the rows the table returns; the second is engine-independent ground truth for the recall figure.
- Repeats: per JDK 6 kill points x 20 valid kills plus 40 controls: 320 valid runs over the two JDKs.

## 5. Study B design (freshness, concurrency, many small indexes)

Files: `src/ConcStudy` (modes seed, cell, many), `src/Common`, `run_all.sh`.

- Heavy cell: 4 writer threads and 4 reader threads, 90 s, closed loop (no think time), template sizes N0 = 500, 999, 1000, 1500, 5000, 20000, 100000 (the 1,000-node rule: below 1,000 a rebuild runs inline on the query thread, from 1,000 up it is a background thread; 999 crosses the line after one insert), 3 reps interleaved. Light cell: 1 writer, 1 reader, N0 = 500, 1000, 20000, 3 reps (the agent-like case). Writers insert one row per transaction (ids `1e9 x (w+1) + seq`), then query the vector just written from the same thread (check `ryw_same`); every 10th transaction stays open 1 ms and is published to the readers (check `dirty_read`); every 10th transaction (offset 5) queries inside the open transaction (check `ryw_tx`); every 10th insert (offset 3) deletes an older own row and then queries for it (check `del_found`). Readers run a plain query on a preloaded id each loop (`q_plain`) and take one committed id from a bounded queue and query it from their own thread (`q_other`, check `ryw_other`; the queue drops when full, counted as `ryw_other_dropped`).
- Phase tagging: a 2 ms sampler reads `LSMVectorIndex.getStats()` (`asyncRebuildInProgress`, `graphRebuildCount`, `deltaVectorsCount`, `mutationsSinceRebuild`); operations are tagged by the state at their start. Inline rebuilds of graphs under 1,000 nodes show up in `rebuilds_not_seen_as_async` and in the latency of the query that paid them, not as a phase. That field is the counter delta minus the async intervals the sampler saw, so it also holds async rebuilds whose boundary fell between two polls: it counts unobserved rebuilds, not inline ones.
- Many small indexes: M = 1, 4, 16, 64 types `Mem<i>` with 200 to 800 vectors (size of index i = 200 + (137 i mod 601)), one thread per index, each loop: insert one row, delete the oldest own row once 50 exist (the size stays flat, all graphs stay under 1,000 nodes, so every query after a write takes the inline rebuild arm), immediate query (check `ryw_same`, check `cross_index_leak`). Two arms for M > 1: the default `maxConcurrentRebuilds` = 1 and `-Darcadedb.vectorIndex.maxConcurrentRebuilds=4` (the read-back value is printed in the INFO line, per "a setting written is not a setting in force"); 75 s, 3 reps. Reported: total query throughput, rebuilds per second, p50 and p99 per kind, and the log WARNING lines about rebuild permits in `*.err` (read by hand: a search-decided build that "proceeds WITHOUT a permit" after the timeout is a finding).
- `score.py b` prints the correctness verdict per cell and the descriptive tables.

## Smoke

The smoke is a rehearsal of the harness (26.11.1 on 2026-12-07, 26.12.1 on 2026-12-17), never a result: `OUT=smoke bash run_ab.sh` compiles with both JDKs, seeds the templates, runs the dry run on both JDKs (2 valid kills per kill point, 6 controls, one 15 s heavy cell, one 15 s many-small cell) and the scorer on its output. Every verdict of it is INCOMPLETE or meaningless by design.

It also runs in CI: `.github/workflows/vector-crash-rehearsal.yml`, weekly and on dispatch, on a clean runner with Temurin 21 and 25 (`fetch_jars.sh`, `prep.sh`, `OUT=smoke run_ab.sh`, then the repro below). The job summary says it is a rehearsal and prefixes every scorer line with `REHEARSAL, NOT A RESULT`. On a pull request that touches this folder, only the fetch, the compile and the template seeding run.

### Repro of `null_rows` (A3)

`repro/NullRowRepro.java` (run with `bash repro/run.sh 25 21`) is a single-thread Java program on the engine API, with no timing and no sleep, so its output is the same on every run of one engine and JDK. It shows how a row of `SELECT id FROM (SELECT expand(vectorNeighbors(...)))` comes back with no `id`: the engine makes a row of the answer without reading its record, and reads the record on the first property asked of the row (the engine's comment above `deferredRecordReads` in `SQLFunctionVectorNeighbors` says so). A delete that is committed between the search and that read leaves a row with no properties. The kit's writers delete one of their older own rows every tenth insert while the readers search, which is that order. The cases are: no delete (0 empty rows), a delete before the search (0, the row is skipped), a delete of a row in the answer between the search and the read (1), a delete of a row that is not in the answer (0), and the kit's own statement with the last row of its answer deleted after the first row was fetched (1). Whether such a row is an engine fault or its documented trade-off is a question for the maintainers, and the rule A3 (any `null_rows` is a FAIL) is not changed by this file: a rule change after a run is a new study.
