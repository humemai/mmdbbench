# Agent memory at 100,000 vectors on the release pair (humemai/mmdbbench#105): rules for the December run

Written 2026-11-27, before any run of this kit. Nothing queued, nothing copied to the host. The values under "Open points" are recommendations that the kit carries as defaults; they are not settled until someone says so, and the registration is posted only after that and after the pins are filled.

## Amendment A1, 2026-12-12 (pool claims; no run of this kit has happened)

humem-ops#971 replaced the lanes by whole-machine admission. Each claim of this study now declares `cpu` 12, `cpus` 0-11 (the six P cores with their threads, the same cores the solo lane had, so `nproc` is 12, the default build threads are 11 and `cap6` is the six physical cores), `memory_gb` 12 and `est_hours`. `run_ab.sh` no longer reads a lane: it refuses (exit 5) when the process is not confined to its claim's `cpus` or `nproc` is not `AM_NPROC` (12); `AM_LANE` is removed from `config.env`. Other jobs of the host run on the cores outside the claim (and beside it) and are recorded neighbours; only load outside every job, throttling over the 1 percent bound, an out-of-memory kill, a crash or a wrong answer voids a run. The throttle bound, the A/A bands, the arms, the rounds and the workload are unchanged. The six `PENDING` pins were filled the same day by `fill.py pypi 26.12.1 c55540759ba455cde88f8232567779a6142e9984` (the build of the 26.12.1 engine jar).

## What is left of the issue

| acceptance box | state on 2026-11-27 | host time |
| --- | --- | --- |
| exact-versus-graph extension, units from n500 up | run and scored; results in the comments of 2026-11-12 (JVM n100000 has no verdict: its A/A control is biased) | none |
| memory profile cells `main768` and `d1536` | ran on the laptop on 2026-11-11, `fail=0`; no score file in the study folder | none: run `score.py` and post |
| exact-scan micro study and its native probe | full, 999,000-row stage, and probe ran (2026-11-07 to 11-11); no score file for the timed stages; the probe's retirement is undecided | none: score, then decide |
| agent-memory study on the release pair at the larger unit | never run at 100,000 | **this kit** |

## Question

For an agent that writes one memory per turn and reads right after, at 100,000 preloaded 768-d vectors: which bindings-level settings change query p50 and p99, while reads stay complete and recall holds, on the 26.12.1 packages?

## Pins and inputs

- Packages: `arcadedb` (native) and `arcadedb-jvm`, 26.12.1, the linux x86_64 wheels of PyPI. Open until the release: `uv run --no-project --python 3.12 python -I -B fill.py pypi 26.12.1 <engine build>` writes url and sha256 from PyPI's metadata. The engine build is checked in every run against SQL `version()`.
- The two packages are separate claims with separate outputs, never pooled and never compared.
- `am.py` is the one of `agent-memory-20261028` with two edits: the arms below, and the arms that must show a rebuild. It has run only against the stand-in package, never against 26.12.1.
- Data: `data.sha256` pins the insert stream, query set, plan, and exact-truth pieces, built on the laptop on 2026-11-27 by `am.py data` (numpy only) from the same sources as 2026-10-28: rows 100,000 on of the 1M 1536-d set, first 768 coordinates, renormalised (largest difference to the 768-d set on rows 0 to 199: 1.49e-08); 40,000 inserts, 500 queries. The 1M set is not on the host, so these files are copied. `base768.sha256` pins `base.npy` of the 768-d set that is on the host.

## Arms (A = `default`)

| arm | what changes | why |
| --- | --- | --- |
| `default` | nothing | A |
| `defaa` | nothing | A/A control (timed study standard, rule 1) |
| `cap2` | `graphBuildParallelism` 2 | capped build threads |
| `cap6` | `graphBuildParallelism` 6 (the physical cores of the claim's cpus) | capped build threads |
| `ratio-low` | `rebuildGraphRatio` 0.05 (threshold 5,000) | another rebuild threshold |
| `explicit` | no automatic trigger; `build_graph_now()` every 10,000 turns | explicit build at idle |

Each setting is read back in the run; the run fails when it is not in force. Dropped against 2026-10-28: `mbr-high` (its floor of 40,000 exceeds the 24,000 turns, so no count-triggered rebuild falls inside the measured window; `explicit` covers "no automatic rebuild"). `par1` and `mbr-low` ran at 10,000 only by design. The engine-API arm `java-default` is not in this kit.

## Figures and rules (judge: `report.py`)

- Gating: `q_p50_ms`, `q_p99_ms`. Reported, never decide: `q_p95_ms`, `out_q_p99_ms`, `rb_q_p99_ms`, `turn_p99_ms`, `ins_p99_ms`, `loop_wall_s`, `cpu_s`. Per arm: read-your-writes misses, short reads, recall@10 against the exact top 10 of the live set, rebuild count.
- A round runs every arm once, in an order that rotates by `round // 2` and reverses on odd rounds. Round 0 is dropped. A pair is the A and B run of one round, both with `CHECK ok` and both clean.
- Clean run: core throttle time of every cpu of the claim and package throttle time each at most 1 percent of the run's wall time, and readable. Start gate: package at most 70 C, waiting at most 600 s. Turbo off, governor powersave.
- Ratio B/A: median over the clean pairs, with a bootstrap 95 percent interval (10,000 resamples, fixed seed). "B lower" or "B higher" only with at least 10 pairs and an interval that excludes 1.00; otherwise "no detectable difference". No equivalence is claimed.
- A win supports a recommendation only when reads are complete in B (no read-your-writes miss, no short read) and B's median recall@10 is not more than 0.01 below A's.
- INVALID: the A/A median ratio of `q_p50_ms` outside [0.95, 1.05] or of `q_p99_ms` outside [0.90, 1.10] (with at least 10 pairs).
- WEAK: a gating figure with fewer than 10 pairs; an arm other than the A/A control whose gating interval contains 1.00 and is wider than 0.10 of its median; any run without `CHECK ok`.
- Rounds 0 to 12, then two more at a time while WEAK, at most round 20.
- One rerun per package (`native-r2`, `jvm-r2`), only after INVALID or WEAK, with identical arms, pins, and rules; it is final and both runs are reported. A rule change after a timed run is a new study.

## Claims this study may support

On the named package 26.12.1, on the P cores 0-11 of the benchmark host (a pool claim, A1 below), 768-d cosine, 100,000 preloaded vectors, one insert and four k = 10 queries per turn at `efSearch` 100: setting X changes p50 or p99 query latency over the first 24,000 turns by ratio r (interval, pairs), reads complete or not, recall@10, rebuild count. Not claimed: native against JVM, other sizes or dimensions, concurrency, server mode, deletes and updates.

## Open points: settle before the registration is posted

| # | open | recommendation (the kit's default) |
| ---: | --- | --- |
| O1 | Lane. The 2026-10-28 design ran on 2 cpus, where the default is already 1 build thread and no cap below it exists. | 12 cpus, the P cores 0-11 (default 11 build threads), because the issue asks for capped threads. `compare1` (2 cpus) keeps the old core count but makes the cap arms meaningless. |
| O2 | Arms at this unit on this host: which caps, and whether a higher threshold stays. | The six above. |
| O3 | A/A band. The 2026-10-28 rule had no A/A arm. | p50 [0.95, 1.05] (as in the host's other study of 2026-11-27 on inserts), p99 [0.90, 1.10]. |
| O4 | Hours. The December re-plan has about 12 h for the issue. Rounds 0 to 12 of 6 arms at an assumed 13 minutes a run are about 17 h for one package and 27 h at the cap; both packages twice that. No run at this size was ever measured. | Keep the rounds (10 pairs need at least rounds 0 to 10). `native` first (the default install), `jvm` only if its smoke's projection fits the host's spare hours. Queue a main claim only after reading the projection. |
| O5 | The engine-API arm `java-default`. | Leave out: it needs a container and a compile step, and the bindings cost was measured at 10,000. |
| O6 | Engine version. | 26.12.1. |

## Claims, in order

`claims.tsv`. All on `mini`, pool claims `cpu` 12 and `cpus` 0-11 (A1 below), no cell class, 12 GB, no resource lock. Estimates: smoke 1.5 h (limit 4 h), main 17 h (limit 30 h). Labels `native-r2` and `jvm-r2` only after INVALID or WEAK.

## Before the first claim (none of this was done)

1. After the 26.12.1 release: `fill.py pypi 26.12.1 <engine build>`, then `bash standin/dryrun.sh <new scratch folder>`.
2. Post this file with the pins and `sha256sum SHA256SUMS` on the issue.
3. With the host idle: copy this folder to `mini:humem-drill/repros/agent-memory-2612-20261127/`, and `~/build-scratch/agent-memory-2612-20261127/data/` to the same path on the host.
4. On the host, in the folder: `bash preflight.sh` reads `PREFLIGHT OK`.
5. Queue claim 1; read `smoke-native/analysis.txt` (`SMOKE OK`, projected hours) before claim 2.

## Workload, carried unchanged from `agent-memory-20261028` (2026-10-28)

Read `arcadedb_embedded.to_java_float_array` in item 4 as `arcadedb.to_java_float_array` (the package rename of 2026-10-30). Of the unit sizes only 100,000 runs here.

1. Preload N0 vectors (unit `n100000`: N0 = 100,000; unit `n10000`: N0 = 10,000). The preload is a prebuilt database (untimed `prep.sh`: `CREATE INDEX ... LSM_VECTOR METADATA {dimensions: 768, similarity: COSINE}` over loaded rows, which builds the graph; the graph is NOT built twice) that every run COPIES and opens read-write; nothing is built inside a run. The preload is rows `0..N0-1` of the 768-d prep (`~/build-scratch/vector-quant-screen/data/dbpedia-openai3-768-100000/base.npy`, COSINE, unit norm), `id` = row index.
2. T turns. Each turn: ONE `INSERT INTO Memory SET id = ?, embedding = ?` in its own transaction, then Q = 4 queries (k = 10, `SELECT id FROM (SELECT expand(vectorNeighbors('Memory[embedding]', ?, 10, { efSearch: 100 })))`, the SQL-first path of `docs/guide/vectors.md`, efSearch fixed at 100 in every arm so the number that ran is stated): query 0 asks for the vector just inserted (read-your-writes check: its `id` must be in the 10 rows), queries 1..3 are drawn from a FIXED set of 500 queries (rows 0..499 of `q.npy`, the held-out queries) by a seeded plan (`plan.npy`, `default_rng(20261028)`, the same for every arm).
3. Inserted vectors: rows `100000 + t` of the 1M cell `dbpedia-openai3-1536-1000000` (never preloaded in either unit), first 768 coordinates, L2-renormalised in float64, stored float32: the method that made the 768-d prep (`prep.sh` checks that rows 0..199 reproduce the prep to 1e-5). `id = 100000 + t`.
4. Vectors cross as float32 Java arrays (`arcadedb_embedded.to_java_float_array`, built before the timer of each call); never a plain list as the lone SQL parameter.
5. T: `n100000` T = 24,000 turns (the default effective threshold is 0.2 x 100,000 = 20,000 mutations, so the default rebuild fires inside the run; `maxDeltaScanRatio` may fire it earlier), `n10000` T = 3,000 (threshold 2,000). **Stopping rule:** after turn T the run continues while a rebuild is in progress (polled), at most 16,000 (`n100000`) / 6,000 (`n10000`) more turns and 3,600 s of wall; hitting a cap is recorded as the figure `capped` = 1 and an `INFO CAPPED` line, and the run counts (amended 2026-10-28 18:38 KST, after the smoke and before any timed run: at a small threshold rebuilds chain back to back and the index never goes idle, so failing the run would drop exactly the arms that show that behaviour; the gating figures use the first T turns in every arm, so a cap does not change them). Whole-run figures use the first T turns only (the same window in every arm), rebuild-window figures use every turn issued while a rebuild was in progress. I did NOT lower the threshold with `mutations_before_rebuild`: it is only a floor (see Arms), so the 20% default stays.
6. Rebuild detection: `VectorIndex.get_stats()` every 10 turns (outside the query timers): `asyncRebuildInProgress` (1 while a rebuild runs), `graphRebuildCount`, `deltaVectorsCount`, `mutationsSinceRebuild`, `effectiveMutationsThreshold`, `graphState`. A turn counts as "in rebuild" when its last poll said 1 (resolution 10 turns). `graphState` is recorded in the INFO lines only (a rebuild that has finished leaves it unchanged; the in-progress flag is the signal).
7. Recorded per run (`RESULT name value unit`): `q_p50_ms q_p95_ms q_p99_ms q_mean_ms` (all 4 queries of the first T turns), `out_q_p99_ms` (queries outside a rebuild), `rb_q_p50_ms rb_q_p99_ms rb_recall10` (queries during a rebuild, only when there are >= 100), `ins_p50_ms ins_p99_ms`, `turn_p50_ms turn_p99_ms` (insert + 4 queries), `recall10` (queries 1..3 against the EXACT top-10 of the LIVE set at that turn, recomputed after the loop from `pre_top_<N0>.npz` and `ins_sims.npy`: preload top-10 merged with the similarities of every vector inserted so far, including this turn's), `ryw_miss` (turns whose own vector is missing from its 10 rows), `short_reads` (queries that returned fewer than 10 rows), `rebuilds` (`graphRebuildCount` delta), `rb_windows rb_total_s rb_turns rb_cores` (seconds and process CPU cores while rebuilds ran, 10-turn resolution), `explicit_builds stall_s` (explicit arm: `build_graph_now()` calls and the seconds they blocked the agent), `loop_wall_s cpu_s cpu_cores` (whole loop, `time.process_time()` = user + system of all threads), `rss_mb`.
