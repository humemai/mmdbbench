<!-- REMOVE WHEN: the study is finished and its verdicts are folded into the `which-package` page of the ArcadeData/arcadedb-python docs (bindings docs, which-package.adoc: the "What changes between them" table and the "Pick it for" column) and posted where the page is reviewed. PREPARED 2026-10-26, NOT STARTED until the queue line is in laptop-night-queue-20261022/queue.txt (the parent adds it at the end of preparation). -->
# Which package, native or JVM, on the shipped wheels: timed ab.py on the laptop night queue (prepared 2026-10-26)

Question: the docs page `which-package` tells a user when to pick `arcadedb` (native) and when `arcadedb-jvm` (JVM): native for scripts, notebooks, tests and small and medium data, the JVM for heavy, long-running, big or concurrent loads. That sentence was never A/B-tested on the merged wheels. The older twin `../native-ab-laptop-20261022` (the same question on the humemai-era wheels, `arcadedb-embedded` over JPype against `arcadedb-embedded-native`) measured cold start, a 100k OLTP set, a 1M-document SQL set and a 100k-vertex graph; this study does not repeat its numbers and does not reuse its code: it asks the question again on the SHIPPED code (ArcadeData/arcadedb-python main head, both wheels), with tiers (10k / 100k / 1M) so that the "small and medium against big" crossover is visible, with a concurrent unit and a long-run unit for the "heavy, long-running" and "concurrent" claims, and with an A/A control for every figure.

## WHAT IT DECIDES
Every row of the `which-package` decision table and its "Pick it for" column: **Start-up** (row text "milliseconds" against "about one second or more"), **Memory** ("small footprint" against "larger"), **Throughput on long loads** ("no JIT warm-up" against "the JIT makes long loads faster over time"), **Speed on your data** (today "measure on your own workload" on both sides: it becomes a number per workload and tier, or stays "no difference" where the interval says so), and the concurrent-use claim. The page can then state, per row, which package is faster or smaller by how much (an interval, never a single percentage), and which rows stay "no difference". It also decides whether the page's default advice ("if you are not sure, install `arcadedb`") needs a size or concurrency condition. No figure here is a public speed claim until it is on the benchmark page's protocol (`bindings/python/docs/benchmarks/protocol.md`). Vectors are covered by another study and are excluded here.

## Arms (A is the reference; the reported ratio is native / JVM, < 1 means native is faster or smaller)
| arm | what | wheel |
|---|---|---|
| A | native: dist `arcadedb`, GraalVM native-image library over ctypes, no JVM | `arcadedb-26.11.1.dev0-py3-none-manylinux_2_34_x86_64.whl` |
| B | JVM: dist `arcadedb-jvm`, JPype on the bundled JDK 25, G1 | `arcadedb_jvm-26.11.1.dev0-cp312-cp312-manylinux_2_34_x86_64.whl` |
| Z | native again: the A/A control (Z/A is native against native, same wheel, same script) | the same file as A |

ab.py is fed the reference (A) as its arm A and the compared arm (B or Z) as its arm B, so its ratio is compared / A (JVM / native for B); `score.py` reports the inverse, native / JVM, with the interval inverted. Both wheels import as `arcadedb`, so one process uses ONE wheel tree on `PYTHONPATH`; the workload script `wb.py` is the same for both and a process whose `arcadedb.__backend__` is not the arm's backend prints no `CHECK ok`.

## Pinned inputs
- Head: ArcadeData/arcadedb-python main `e60a748617` (2026-10-25 22:00 UTC; CI runs JVM 40238118924, native 40238118922, both success; version 26.11.1.dev0).
- JVM wheel sha256 `f4cd183562950a61725aa066412218bdccb10639e57d147556c227ac5be7f568`, unzipped tree hash `84698f66f9f5b02d6ab5eb01014da90db52feb8ca98f9e0c4196601fede5f31c`.
- native wheel sha256 `34110a839cff6f5fce4e5cad1465c5ce1b921ffe6e94657cfa6691ad63b7ec25`, unzipped tree hash `eb75c557e311111d58779e456bdf635377f130928e0c8a7fbc7c4eb68159b078`.
- Downloaded and hashed in `~/build-scratch/merged-wheels-e60a748617/` (`SHA256SUMS` there); `prep.sh` keeps private copies in `~/build-scratch/which-package-ab/wheels/`, unzips each once into `~/build-scratch/which-package-ab/x/{native,jvm}` and verifies both tree hashes at every start; `SHA256SUMS` in this folder pins the two wheel copies, `wb.py` and `run_one.sh` (`run_ab.sh` checks it).
- Python 3.12 through `uv run --no-project --offline` (numpy 2.5.4 for both arms, used only for the ingest vectors; JPype1 1.7.1 for the JVM arm only; both are in the uv cache). pyarrow and pandas are not used: this study has no dataframe path.
- Generators: pure Python seeded by `random.Random(1)` / `(2)` / `(100)` / `(100 + thread)` / `(phase)` and numpy `default_rng(7)` for the ingest vectors; the expected answers are recomputed from the generators in Python after the clock stops (see Workload).
- Heap: **each wheel's own default; no heap flag on any timed run.** JVM: `arcadedb/jvm.py` adds `-XX:MaxRAMPercentage=50` (G1, no `-Xms`) when nothing sets a maximum heap. Native: `arcadedb/_native/lib.py` adds `-XX:MaximumHeapSizePercent=50` (`HEAP_PERCENT`; Serial GC, no `-Xms`) of the memory the isolate sees. On this laptop (30.4 GiB) the smoke runs saw 15,544 MiB (JVM `Runtime.maxMemory`) and 15,540 MiB (native `diag()`); both default heaps follow the RAM they see, so every run prints `heap_max_mib=` in its INFO line (cold also as a RESULT) and `score.py` marks the study WEAK if the runs of one backend did not all get the same value. Dry runs under quiet_build's memory scope see the scope's limit and get half of it; `EXTRA_JVM` / `EXTRA_NATIVE` (dry runs only, refused on cores 6,7) exist for a cap. Also default on the JVM arm: the bindings' AOT cache (round 0 is dropped, so a cold first start is not scored), `--add-modules=jdk.incubator.vector`.

## Workload (`wb.py UNIT ARM`, one fresh process per arm per round; several RESULT figures per process)
Tiers: s = 10,000, m = 100,000, l = 1,000,000 documents. Peak RSS (`peak_rss_mib`) = VmHWM after `echo 5 > /proc/self/clear_refs` right after `create_database`, read right after the last timed phase (before the untimed answer checks), so it covers the load and the queries of the unit; `rss_base_mib` (RSS at the reset) is reported. Every unit prints `CHECK ok <unit>` only if all of its conditions hold; a run without it is left out of the score.

| unit | measures | figures (GATING marked *) | CHECK ok conditions |
|---|---|---|---|
| `cold` | process start to first row: `import arcadedb`, `create_database`, `SELECT 1`; idle RSS 1 s after | `cold_first_query_ms`*, `cold_rss_mib`* (idle), `cold_import_ms`, `cold_create_ms`, `cold_query_ms`, `cold_process_ms` (process age from /proc, 10 ms resolution), `cold_rss_first_mib`, `peak_rss_mib` | backend is the arm's; the row is 1 |
| `oltp_s/m/l` | N documents D(k UNIQUE, v, s) preloaded by `insert_many` (reported); 20k `lookup_by_key`; 20k `SELECT FROM D WHERE k = ?`; 5k `run_in_transaction` single UPDATEs; 5k `run_in_transaction` of `CREATE VERTEX` + `CREATE EDGE` from one of 1000 anchor vertices | `oltp_lookup_key_s`*, `oltp_select_id_s`*, `oltp_update_s`*, `oltp_create_s`*, `peak_rss_mib`*, `load_docs_s` | both read sums equal the sums of 7k over the keys; D count N; count of v = -1 equals the number of distinct updated keys; V = 1000 + 5000, E = 5000 |
| `sqlg_s/m/l` | N documents T(id, grp, cat, val) and a graph of N/5 vertices, 2.5 x N/5 edges (large: 1M documents, 200k V, 500k E) loaded once (`insert_many`, `graph_batch`; reported); 2000 SQL `MATCH` two-hops; 400 openCypher `[:E*1..3]` queries; `GROUP BY grp` over the N documents; every query phase twice (p1 first pass, p2 second pass) | `sqlg_twohop_p{1,2}_s`*, `sqlg_varlen_p{1,2}_s`*, `sqlg_groupby_p{1,2}_s` (* at tier l only: over 10k / 100k documents it takes milliseconds, so it is reported with its interval and verdict but does not gate), `peak_rss_mib`*, `load_docs_s`, `load_graph_s` | two-hop (rows, id sum) equals the Python walk count, with or without self-loop repeats; var-length (rows, id sum) equals one of three Python path counts (walks / distinct edges / distinct vertices; the smoke run showed distinct edges on both wheels); passes 1 and 2 agree; every group's count and sum equal the Python values; counts T, V, E |
| `ingest_docs` | `insert_many` of 1,000,000 mixed documents (id, grp, val, cat, txt, vec of 32 float32), UNIQUE index on id, rows built in 100k slices (the model's `rows` pattern) | `ingest_docs_insert_s`* (time inside `insert_many`), `ingest_docs_load_s` (whole load incl. row building), `peak_rss_mib`* | count = N; stored record id 7 (cat, txt, vec) equals the generator |
| `ingest_graph` | `graph_batch` 200k vertices + 500k random edges, `parallel_flush=True`, default pattern | `ingest_graph_phase_s`*, `ingest_graph_vertices_s`, `ingest_graph_edges_s`, `peak_rss_mib`* | counts V and E |
| `conc_m/l` | the oltp preload, then 4 Python threads: 5000 `lookup_by_key` each, 5000 SELECT-by-key each, 500 `run_in_transaction` UPDATEs each (disjoint key stripes, so no conflicts) | `conc_read_s`*, `conc_select_s`*, `conc_update_s`*, `peak_rss_mib`*, `load_docs_s` | per-thread sums equal 7k sums; no thread error; count of v = -1 equals the distinct updated keys; D count N |
| `long_m` | 100k documents; 6 phases of 100k `lookup_by_key` + 20k SELECT by key + 10k `run_in_transaction` UPDATEs: the page's "JIT makes long loads faster over time" claim | `long_p1_s`*, `long_p6_s`*, `long_p2_s` .. `long_p5_s`, `long_total_s`, `long_p6_over_p1` (within-process ratio), `peak_rss_mib`*, `load_docs_s` | every lookup returned its key (6 x 100k) and every SELECT too (6 x 20k); count of v < 0 equals the distinct updated keys; D count N |

The 2 cores pinned (6,7) are shared by the Python thread and, on the JVM arm, the JVM's compiler and GC threads; that is the user's situation on a small machine and is part of what is compared. `conc_*` and `long_m` are additions to the workload list of the task (the page's "big / concurrent / long-running" claims need them); `UNITS` can leave them out.

## Decision rule (written 2026-10-26, before any timed run; `score.py` implements it and prints the verdicts)
Per figure: n = clean pairs after ab.py drops round 0 and every flagged pair (noise log, COLLISION, OTHER-BENCH, throttle, temperature); `[lo, hi]` = the 95% CI (bootstrap, ab.py) of the median per-round ratio **native / JVM** (the inverse of ab.py's JVM / native, interval inverted); width w = (hi - lo) / median.
- **Verdict:** n < 10: too few pairs. CI contains 1.00, or lo >= 0.97 and hi <= 1.03: **no difference**. hi < 1.00: **native faster** (RSS figures: native smaller). lo > 1.00: **JVM faster** (JVM smaller).
- **Gating figures** (marked * above): n >= 10, w <= 0.10 (relative to the median, which equals the absolute width for ratios near 1 and stays meaningful for ratios far from 1, such as start-up), no `COLLISION:` in the ab.py output; otherwise the figure is WEAK.
- **A/A control** (Z against A, the same rule): clean when n >= 10 and its verdict is "no difference". Every gating figure needs n >= 10 on its A/A. A verdict that claims a difference (native faster / JVM faster) with an A/A that is not clean is WEAK, unless the whole CI lies outside [0.90, 1.10] (a bias the control could hide is far smaller than that). This is stated per figure because 50+ gating figures make an occasional 5% miss certain; it is not waved away: the miss and its figure are listed in `weak.txt`.
- **Heap:** the runs of one backend all got the same `heap_max_mib`, else WEAK.
- **Rows of the page** (generated in `ab-score.md`): Start-up = `cold_first_query_ms`; Memory = `cold_rss_mib` and `peak_rss_mib` per unit; Throughput on long loads = `ingest_docs_insert_s`, `ingest_graph_phase_s`, `long_p1_s`, `long_p6_s`; Speed on your data = the OLTP and SQL/graph figures per tier; Concurrent use = the `conc_*` figures. A row stays "no difference" on the page only if every gating figure of it says so.
- **Reportable** only if DONE rc=0, no `COLLISION:`, and `ab-score.md` ends `ok`. Weak at the cap means rerun (`OUT=ab2`, on a later night or on mini); never report it. Quote the interval, never a single percentage.
- **Rounds:** 0..12, then +2 rounds until the stop rule holds (all gating figures: n >= 10, w <= 0.10, A/A conditions), cap round 24 (`MAXR`). Round 0 is warm-up (dropped).

## Protocol
ABBA arm order per unit (the arm string `ABZ` rotated by round/2 places, reversed on odd rounds, so each pair of arms is in both orders in each block of two rounds), round 0 dropped by ab.py, `tools/ab.py --noise ~/build-scratch/laptop_noise.jsonl`, cores 6,7 (`taskset`), nice 0, `night_take` / `night_release` per UNIT (one workload unit of one round, all three arms), `night_arm_gate` before every timed arm (the later arms of a unit cool to within 2 C of the first arm's start temperature, cap 120 s; DECISIONS #214), resumable (a unit with only some of its runs is deleted at start and redone), `exit 75` at `NIGHT_DEADLINE` (a unit that cannot finish by deadline + 30 min is deleted whole), exit 0 = ALLDONE, 1 = refused or three runs in a row without `CHECK ok`, 2 = round 0 failed its checks. Units run in the order `cold oltp_s oltp_m oltp_l sqlg_s sqlg_m sqlg_l ingest_docs ingest_graph conc_m conc_l long_m` inside a round. Queue line `which-package-ab-laptop-20261026 OUT=ab`. `UNITS=a,b,c` (comma list, no spaces: the queue passes `KEY=VALUE` words) runs a subset into its own `OUT` (the subset is written to `OUT/units.txt` and may not change in an OUT): the planned split, if the estimate is too long for the nights available, is `OUT=ab UNITS=cold,oltp_s,oltp_m,sqlg_s,sqlg_m,conc_m,long_m` (small and medium, long run) and `OUT=abB UNITS=oltp_l,sqlg_l,ingest_docs,ingest_graph,conc_l` (big), each scored on its own and each answering its rows of the table.

## Score
`OUT/ab-score.md` (every figure with n, native/JVM median, CI, verdict, A/A; the rows of the page; the weak list; the last line is `ok` or `WEAK: ...`), `OUT/ab.txt` (every ab.py block; `night_score.sh which-package-ab-laptop-20261026@ab`), `OUT/weak.txt`, `OUT/arms.txt`, `OUT/units.txt`, `OUT/wheel.txt`.

## Dry run (untimed, no claims)
2026-10-26 10:22:47-10:49:05 through `quiet_build` (`NEED_GB=8 JOB_MEM_GB=10 HEAVY_CPUS=14,15 bash ../../tools/quiet_build.sh ./dry.sh`, cores 14,15, `NIGHT_DRY=1`, throwaway lock `~/build-scratch/which-package-dry.lock`; it queued from 09:50 to 10:22 behind other agents' jobs). Phase 1 (`dry/`): every unit at SCALE=20 (every size divided by 20), rounds 0..1 (72 runs). Phase 2 (`dry-full/`): `ingest_docs`, `oltp_l`, `sqlg_l`, `long_m` at the FULL shape, round 0 (12 runs). Output of `drytab.py`-style counting from the meta/txt files:

```
## dry: 72 of 72 runs have CHECK ok
| unit | A r0 | A r1 | Z r0 | Z r1 | B r0 | B r1 |
| cold | 1.5 | 2.4 | 2.6 | 1.4 | 5.0 | 4.3 |
| conc_l | 2.1 | 1.7 | 2.4 | 5.3 | 7.6 | 8.1 |
| conc_m | 1.3 | 3.4 | 4.1 | 1.4 | 11.0 | 6.9 |
| ingest_docs | 2.5 | 1.9 | 2.8 | 1.8 | 10.3 | 10.2 |
| ingest_graph | 1.5 | 4.8 | 6.1 | 1.0 | 5.8 | 5.4 |
| long_m | 4.5 | 4.9 | 3.5 | 4.1 | 12.6 | 12.4 |
| oltp_l | 2.5 | 3.7 | 2.5 | 5.9 | 11.5 | 19.2 |
| oltp_m | 1.3 | 2.1 | 1.8 | 3.8 | 21.9 | 10.4 |
| oltp_s | 2.3 | 2.2 | 2.9 | 3.1 | 13.5 | 6.4 |
| sqlg_l | 2.7 | 2.4 | 2.4 | 2.0 | 17.6 | 11.3 |
| sqlg_m | 1.0 | 0.7 | 2.3 | 0.7 | 12.8 | 31.7 |
| sqlg_s | 1.0 | 0.8 | 1.6 | 2.3 | 8.4 | 16.3 |
## dry-full: 12 of 12 runs have CHECK ok
| unit | A s | Z s | B s | A MiB | B MiB |
| ingest_docs | 19.6 | 20.0 | 21.5 | 800.183 | 1472.20 |
| long_m | 49.5 | 47.2 | 27.6 | 177.851 | 563.558 |
| oltp_l | 22.0 | 22.2 | 18.0 | 286.980 | 1167.91 |
| sqlg_l | 16.5 | 16.2 | 18.2 | 531.328 | 1443.52 |
```

Every arm of every unit printed its `CHECK ok` (the backend was the arm's, counts and stored records right; the openCypher `[:E*1..3]` answer matched the Python count with distinct edges on both wheels). Both runtimes saw quiet_build's 10 GB scope and got a 5120 MiB maximum heap (JVM `Runtime.maxMemory`, native `diag()['max_heap']`); on the timed laptop run both default heaps are about 15.5 GiB (smoke, below). ab.py scored 0 clean pairs, as expected (round 0 is dropped and there is one round after it), and `ab-score.md` ends `WEAK`, which is the intended behaviour of a dry run. The dry exposed one scorer bug, fixed before this README was finished: heaps were read from a RESULT line that only `cold` prints; `score.py` now reads `heap_max_mib=` from every unit's INFO line. The seconds are per PROCESS (uv start, import, load, queries, checks) on cores 14,15 while other agents' jobs ran in the other quiet_build slots, so they are plumbing numbers, not claims; the phase 1 seconds are start-up bound.

Also, before the 2026-10-26 scheduling rule (CORES.md: nothing outside quiet_build), a 14-run smoke at SCALE=100 ran directly on cores 14,15 (cold, oltp_s, sqlg_s, ingest_docs, ingest_graph, conc_m, long_m on both wheels): every run printed `CHECK ok`; it was started before the rule and has not been repeated.

**Changed after the dry run (so not covered by it):** the SQL/graph query counts were raised from 500 two-hops and 100 variable-length queries to 2000 and 400 (the full-shape dry showed the native phases at 12-80 ms, too short for a relative CI width of 0.10), and `sqlg_groupby_p{1,2}_s` gate only at tier l. The code path is unchanged (two loop lengths). Re-dry of `sqlg_s` and `sqlg_l` with the new counts and a plumbing check of `score.py` on synthetic rounds (`selftest.sh`: the dry run could not exercise the numeric path of `score.py`, because ab.py had 0 clean pairs) were QUEUED through quiet_build on 2026-10-26 11:05 and had NOT started when this README was written (the laptop was held by a MEASURE job until about 15:32): read `selftest.log` (expects `native faster` on `cold_first_query_ms`, `no difference` on `oltp_select_id_s`, last line `ok` or `WEAK`) and `dry-sqlg.log` / `dry-sqlg/` (both sqlg units, 3 arms, `CHECK ok`) before the first timed round; if they never ran, run `NEED_GB=8 JOB_MEM_GB=10 HEAVY_CPUS=14,15 bash ../../tools/quiet_build.sh ./postcheck.sh > postcheck.log 2>&1`.

Other checks on the final scripts: `bash -n` on every shell script, `py_compile` on `wb.py` and `score.py`, `run_one.sh` refuses cores 6,7 without `CS_FROM_RUN_AB` (exit 4) and `EXTRA_JVM` / `EXTRA_NATIVE` on cores 6,7, `sha256sum -c SHA256SUMS`, `bash ../../tools/check_timed_runners.sh` (OK: `run_ab.sh` and `run_one.sh` mention `night_lib.sh`). The resume path and the exit-75 path were not exercised by this study's dry run; they are the model's code (`../jvm-commitsize-ab-laptop-20261026/run_ab.sh`) with the unit list and the arms changed.

## Estimate
**Estimate: 5.7 h typical (cap 10.9 h).** Arithmetic (a model scaled from the dry run, not a measurement): per-run seconds at the full shape from `dry-full/` for `ingest_docs`, `oltp_l`, `sqlg_l`, `long_m` (cores 14,15, native = mean of A and Z, JVM = B), the other units scaled from them (the preload and the load/aggregation parts divided by 10 or 100 for tiers m and s, the fixed query and process parts kept; `conc_*` assumed to cost the oltp operations plus the preload; `ingest_graph` = the `load_graph_s` of `sqlg_l` plus half of its non-timed rest; `cold` from dry round 1):

```
| unit | native s (mean of A, Z) | JVM s | source |
| cold | 1.9 | 4.3 | dry round 1 (SCALE=20; start-up bound) |
| oltp_s | 7.5 | 9.3 | scaled from the full-shape unit |
| oltp_m | 8.8 | 10.1 | scaled from the full-shape unit |
| oltp_l | 22.1 | 18.0 | measured at full shape |
| sqlg_s | 1.1 | 4.2 | scaled from the full-shape unit |
| sqlg_m | 2.5 | 5.5 | scaled from the full-shape unit |
| sqlg_l | 16.4 | 18.2 | measured at full shape |
| ingest_docs | 19.8 | 21.5 | measured at full shape |
| ingest_graph | 7.4 | 8.7 | scaled from the full-shape unit |
| conc_m | 8.8 | 10.1 | scaled from the full-shape unit |
| conc_l | 22.1 | 18.0 | scaled from the full-shape unit |
| long_m | 48.3 | 27.6 | measured at full shape |
```

Per round: sum over units of (2 x native + 1 x JVM) = 489 s of runs, plus 36 timed runs x 30 s of `night_gate` / cool-down = 1080 s, = 1569 s = 0.44 h. Typical = rounds 0..12 = 13 rounds = 13 x 0.436 = 5.7 h; with the +2-round top-up that is 15 rounds = 6.5 h; cap = round 24 = 25 rounds = 10.9 h. If the gates cost 60 s per run instead of 30 s (the cool-down cap is 120 s) the same rounds are 9.6 h typical and 18.4 h at the cap. The `score.py` runs between rounds (about 100 ab.py calls) add minutes, and the raised SQL/graph query counts add about 1.5 s (native) and 12 s (JVM) per round, both below 1% of the round. No sidecars. This is shorter than the 28 h the task aimed at, and the shortfall is honest: the engines are fast (a process is 2-50 s at the largest tier) so 69% of a round is gate and cool-down, and 13 rounds already give the >= 10 clean pairs the rule needs. Making it longer would need more rounds than the rule asks for or sizes beyond the three tiers fixed by the task; it is not inflated. If the nights are short, the planned split (Protocol) cuts it into a small/medium/long part and a big part.

## Prepared, not run (state)
`bash -n` on every script, `py_compile` on `wb.py` and `score.py`, the dry run above (84 of 84 runs `CHECK ok`; two post-dry changes and two QUEUED post-checks, see the dry-run section). No timed round has run. The queue line the parent adds is `which-package-ab-laptop-20261026 OUT=ab`.

**Amendment 2026-10-30:** re-pinned to the matched dev pair (native and arcadedb-jvm, bindings 4d012f3114, engine e353330c5c), the user's decision 2026-10-30; rule otherwise unchanged; written before any timed run on this pair. Native: `arcadedb` 26.11.1.dev0, sha256 `88bd63d53368a07968d2a62dffda2f079f7f33006cfc45d2408367bff52fd68e`, tree `105adcb14923104fb50e3fa73b958a8e5340b9dc55618815949d48dba7b6e9a4`, from `$BUILD_SCRATCH/native-e353330c5c/dist/arcadedb-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl`. JVM: `arcadedb-jvm` 26.11.1.dev0, sha256 `a829d465dacd387ef78def80fb96311be8e5277047f367f6a9ef9fbb623943d1`, tree `c763f5ab659672cff7b5f14bf20ca30b48aebf82f574e81060d176ce5fe30a09`, from `$BUILD_SCRATCH/merged-wheels-4d012f3114/jvm-e353330c5c/arcadedb_jvm-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl`. Both are copied by prep.sh from `$BUILD_SCRATCH/merged-wheels-pair-4d012f3114-e353330c5c`. Before: both wheels from arcadedb-python main e60a748617 (CI runs 40238118922 / 40238118924, version 26.11.1.dev0). The earlier dry run was renamed to `dry-e60a748617/` and a new dry run on this pair must pass before the skip marker is removed.

**Result of `ab` (2026-10-30 18:46 KST):** DONE rc=0 at the round cap, on the re-pinned pair (wheel sha256s in `ab/wheel.txt` match the amendment; the `e60a748617` label in `ab/arms.txt` and the first `ab-score.md` header was a stale string, fixed in run_ab.sh and score.py, ab rescored with the same seed: only the header changed). `ab-score.md` ends WEAK: 16 gating figures above the 0.10 relative CI width (`ab/weak.txt`), every A/A clean. By the rule above this is not reportable; the rerun `OUT=ab2` is queued (queue.txt, P1 block, after agent-memory). Direction only, not a claim: native is faster or smaller on almost every figure; the JVM is faster on the long run's later passes and on the large-tier document load. The concurrency figures ran on 2 cores (6,7); concurrency-oltp is the study for the concurrent row.
