<!-- REMOVE WHEN: the study is finished and its ratios are posted on the dev2 release issue (WORKLIST native-inline line). -->
# native-inline A/B on the laptop night queue (2026-10-23)
Question: does the jvector scalar force-inline (`-H:PriorityForceInline` on `ArrayVectorFloat.length/get`, `VectorUtil.squareL2Distance/dotProduct/cosine`, `DefaultVectorUtilSupport.squareDistance/squareDistanceUnrolled/dotProduct/cosine` in `native-image.properties`, branch `native-inline`, f284d9f12c + 178de4de2c) make the shipped native image faster, before a 26.10.2.dev2 release? The untimed profile said build 94.2 -> 76.1 s, search 1.07 -> 0.89 ms; this is the ab.py check (WORKLIST, native-inline line).

## Arms (hashes in `SHA256SUMS`, checked at every start; `prep.sh` checks the unzipped trees)
| arm | what | sha256 |
|---|---|---|
| A | published `arcadedb-embedded-native==26.10.2.dev1` from PyPI, manylinux_2_34 x86-64 (`pip download --no-deps --only-binary=:all:`) | `b9a486957bb578f1fcaf84671eb764048829f7d588d9b5d0271652029b7c2da6` |
| B | native-inline build, CI run 39807672763 (humemai/arcadedb-embedded-python, branch `native-inline`), artifact `native-wheel-linux-x86_64` (`gh run download`); same version string 26.10.2.dev1 | `02a48f1b37c33210feb9a0755266a82a6c9a0c923b49a60f712168ef421f8463` |

Both live in `~/build-scratch/native-inline-ab/wheels/{dev1,inline}/`. The two wheels differ only in `libarcadedb.so` (A `783a2e5d...`, B `1ffc907f...`) and `_build_info.py`; `libjvector-x86_64.so` and the Python bindings are identical. Both carry the version 26.10.2.dev1 and uv caches installs by name and version, so `prep.sh` unzips each wheel into `~/build-scratch/native-inline-ab/x/{A,B}` and each run puts its tree on `PYTHONPATH` (the wheel needs only numpy, pinned 2.5.0, from `uv run --offline --python 3.12`). Everything else is equal: `ARCADEDB_BACKEND=native`, isolate `-Xmx4g`, cores 6,7, nice 0, one fresh process per run.

## Workloads and figures
- **vec**: `../native-spike-20261021/vc7.py`, 100k x 128-d random vectors by row INSERT, `CREATE INDEX ... LSM_VECTOR` (EUCLIDEAN), 1000 `vectorNeighbors` searches. Figures `vec_build_s`, `vec_search_s` (gating), `vec_load_s` (reported). The first neighbour distance is printed for both arms (answer parity, in `ab-score.md`).
- **sql**: `../native-ab-laptop-20261022/probe.py sql`, 1M rows, 4 group-by / order-by / filter queries, 5 passes, warm = pass 5, `CHECK ok sql` against numpy. Gating: `sql_read_set_warm_ms` and the four `q_*_warm_ms` (these had CIs wider than 0.10 in `../native-ab-laptop-20261022`); reported only: 1st-pass figures, `load_1M_ms`, `peak_rss_sql_mib`.
Ratio B/A < 1 means native-inline is faster.

## Protocol
ABBA per workload (even rounds A,B, odd rounds B,A), round 0 dropped by ab.py, `tools/ab.py --noise ~/build-scratch/laptop_noise.jsonl`, cores 6,7. A round = vec A+B, sql A+B (4 timed processes) under `night_take` / `night_release`; `night_gate` before each process. Rounds 0..12, then +2 rounds until every gating figure has >= 10 clean pairs and 95% CI width <= 0.10 (`score.py`, exit 3 = weak), cap round 30 (`MAXR`). Deadline-aware (no round after `NIGHT_DEADLINE`, a round past DEADLINE + 30 min is deleted whole, exit 75) and resumable (an incomplete round is deleted at start). Queue line `native-inline-ab-laptop-20261023 OUT=ab`, ahead of `native-compat-ab-laptop-20261023 OUT=ab2`.

## Score
`ab/ab-score.md` (table: figure, gate, clean pairs, median B/A, 95% CI, verdict; last line says WEAK or ok), `ab/ab.txt` (every ab.py block; `night_score.sh native-inline-ab-laptop-20261023`), `ab/weak.txt`. Reportable only if DONE rc=0, no `COLLISION:`, and `ab-score.md` ends "ok". Weak at the cap = rerun with `OUT=ab2` on mini or on a later night; never report it. Quote the interval, not a single percentage.

## Dry run (untimed, no claims)
2026-10-23 10:17-10:31 through `quiet_build` on cores 14,15 (`NEED_GB=4 JOB_MEM_GB=6 HEAVY_CPUS=14,15 CPUS=14,15 NIGHT_DRY=1 NIGHT_FAKE_WINDOW=1 NROUNDS=1`, scratch lock/queue/state/status in `~/build-scratch/native-inline-dry/`, queue line `... OUT=dryab`) via `night_queue.sh`: rounds 0 and 1 ran (8 runs, 822 s wall including the queue and quiet_build start), DONE rc=0, `score.py` produced the table (0 clean pairs: round 0 is dropped, round 1 overlapped other benchmark load; as expected). Per run (s): vec A 178 / 181, vec B 166 / 164, sql A 29 / 25, sql B 26 / 30; every run had a valid result, `CHECK ok sql`, equal DIST0 in both arms. Output in `dryab/`. Honest NEED_GB = 4 (isolate heap cap 4 GB; the job fit the 6 GB scope cap).
