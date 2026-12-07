<!-- REMOVE WHEN: the study is finished and its verdict is folded into DECISIONS (bulk-insert commit-size defaults) and posted where the candidates were raised. PREPARED 2026-10-25, NOT STARTED until the queue line is in laptop-night-queue-20261022/queue.txt (it is added at the end of preparation). -->
# Bulk-insert commit size on the native wheel: timed ab.py on the laptop night queue (prepared 2026-10-25)

Question: do smaller transactions make the native wheel's bulk inserts cheaper without making them slower? The untimed study `../native-chunk-gc-20261025` (README there, 60 runs, no speed claim) found that the in-flight transaction state is what each young GC copies, and that a smaller commit cuts the copied volume: `insert_many` at `commit_every` 1000 / 5000 copied 0.41x / 0.66x of the default 10,000 (peak RSS lower, untimed wall 0.87x / 0.97x), and the graph pattern at 1000 copied 0.58x of the default. This is the timed ab.py check of those three candidates. No figure here is a public speed claim until it is on the benchmark page's protocol (`bindings/python/docs/benchmarks/protocol.md`).

## Rule (written 2026-10-25, before any timed run; `score.py` implements it and prints the verdict)
A size becomes the new default of its API (`insert_many`: from 10,000 to 1000 or 5000; `graph_batch` and its vertex calls: from the default pattern to 1000) when ALL of these hold:
1. **Wall** (not slower): at least 10 clean pairs and the upper end of the 95% CI of the median per-round ratio S/A is <= 1.00. Gating figures: `docs_load_s` (the whole timed load, row building included, as in the columnar study's `rows` workload) and `graph_phase_s` (vertices + edges + the flush at close).
2. **Copied GB**: the median over the sidecar runs (>= 3 per arm) of the copied volume of S is <= 0.75x that of A.
3. **Peak RSS** not higher: the median paired ratio S/A of the peak RSS of the timed phase is <= 1.00.
4. **A/A clean**: the control arm Z (the default again) against A has at least 10 clean pairs and its 95% CI contains 1.00.
5. No `COLLISION:` in the workload's ab.py output.
Otherwise the default stays (10,000; the default pattern). If both docs sizes pass: the lower median wall ratio; if their wall CIs overlap, 5000 (the smaller departure from 10,000).
Reportable only if DONE rc=0, no `COLLISION:`, and `ab-score.md` ends "ok" (every candidate wall figure has >= 10 clean pairs and a CI width <= 0.10, both A/A controls are clean, every sidecar arm has >= 3 runs). Weak at the cap means rerun on mini or on a later night; never report it. Quote the interval, never a single percentage. The sizes are the three candidates of the untimed study, nothing else is tried here (20,000 and 100,000 failed its wall guard).

## Arms
| workload | arm | what |
|---|---|---|
| docs (`insert_many` of 1,000,000 mixed documents) | A | default: no `commit_every` argument (= 10,000) |
| | B | `commit_every=1000` |
| | C | `commit_every=5000` |
| | Z | the default again: the A/A control |
| graph (200,000 vertices + 500,000 random edges, `GraphBatch`, `parallel_flush=True`, one client thread) | A | default pattern: one `create_vertices` call (two transactions of 100,000 by the bindings' chunking), `graph_batch` with `commit_every` unset (one commit per flush) |
| | B | `create_vertices` in calls of 1000 rows and `graph_batch(commit_every=1000)` |
| | Z | the default again: the A/A control |

Ratios are compared arm / A (B/A, C/A, Z/A), < 1 means the compared arm is faster (time) or smaller (RSS). ab.py pairs a round's two arms; the compared arm is labelled B in its input.

## Wheel (one per OUT directory; `env.sh`, `prep.sh`)
- **Default, `WHEEL=colstr`**: the columnar prototype wheel `arcadedb_embedded_native-26.10.2.dev1+colstr-...whl` from `~/build-scratch/native-wheel-colstr/dist/` (sha256 `2543aa92...`, the same file as arm B of `../native-columnar-ab-laptop-20261025`; `prep.sh` copies it once to `~/build-scratch/native-commitsize-ab/wheels/colstr/` so a rebuild of the build dir cannot change the arm). This is the wheel that ships if the columnar A/B (queued first) passes its rule; the commit size should be decided on the wheel that ships.
- **Fallback, `WHEEL=dev1`**: the published `26.10.2.dev1` (`~/build-scratch/native-inline-ab/wheels/dev1/`, sha256 `b9a48695...`). Use it if the columnar A/B fails, with its own OUT directory: queue line `native-commitsize-ab-laptop-20261025 OUT=ab-dev1 WHEEL=dev1` and remove the `OUT=ab` line (or `touch skip/native-commitsize-ab-laptop-20261025@ab`) before it starts. `run_ab.sh` stores `wheel.txt` in the OUT directory and refuses to continue a directory on another wheel.
Each wheel is unzipped once into `~/build-scratch/native-commitsize-ab/x/<wheel>` (tree hashes pinned in `env.sh`), every run puts that tree on `PYTHONPATH` and imports `arcadedb_native` directly. Everything else is equal for all arms: `ARCADEDB_BACKEND=native`, isolate `-Xmx` = 80% of RAM and no `-Xms` (GraalVM's defaults written as explicit flags, as in the untimed study, so the dry run under `quiet_build` and the night run are the same), cores 6,7, nice 0, one fresh process per run, `uv run --offline` with numpy 2.5.4.

## Workloads
`commit_ab.py` (RESULT lines and `CHECK ok <workload>`; a run without the CHECK is left out of the score). docs: the generator and the `rows` loop of `../native-columnar-ab-laptop-20261025/bulk_load.py` (seed 7, UNIQUE index on `id`, dict rows built in 100,000-row slices and handed to `insert_many`), plus the commit size; the count and a stored record (cat, txt, vec of id 7) are checked. graph: the call pattern of `../native-xms-ab-laptop-20261023/large.py`; counts of V and E are checked. Figures: `docs_load_s`, `docs_insert_s` (time inside `insert_many` only, reported), `docs_peak_rss_mib`; `graph_phase_s`, `graph_vertices_s`, `graph_edges_s` (reported), `graph_peak_rss_mib`. Peak RSS = VmHWM after `echo 5 > /proc/self/clear_refs` just before the timed phase, read right after it (the Python side's data generation is not in it).

## Protocol
Same as `../native-inline-ab-laptop-20261023` and `../native-columnar-ab-laptop-20261025`: ABBA, round 0 dropped by ab.py, `tools/ab.py --noise ~/build-scratch/laptop_noise.jsonl`, cores 6,7, `night_take` / `night_release` per UNIT (one workload of one round, all its arms: 4 runs docs, 3 runs graph), `night_arm_gate` before every timed arm (`night_gate`, then the later arms of the unit cool to within 2 C of the first arm's start temperature, cap 120 s; DECISIONS #214), `NIGHT_DEADLINE` exit 75, resumable (an incomplete unit is deleted at start). Arm order in a unit: the arm string rotated by (round / 2) places and reversed on odd rounds, so every pair is in both orders in each block of two rounds. Rounds 0..12, then +2 rounds until every candidate wall figure has >= 10 clean pairs and a CI width <= 0.10, cap round 30 (`MAXR`). Queue line `native-commitsize-ab-laptop-20261025 OUT=ab`, right after the columnar line.
GC sidecars: in rounds 0..3 (`SIDE`), inside the unit's lock hold and after its timed runs, one untimed run per candidate arm and for A with `-XX:+PrintGC -XX:+VerboseGC`; `gcsum.py` (same parser as the untimed study) gives young and full GCs, pause seconds, GC share and the copied volume (Survivor after + Old growth, summed over the young GCs of the whole process). The timed runs carry no GC logging. The sidecar logs stay in `~/build-scratch/native-commitsize-ab/work/side-logs/`; the `.gc` JSON lines are in `OUT/side/`.

## Score
`OUT/ab-score.md` (wall, RSS and reported figures; the GC sidecar table; the verdict by the rule; the last line says WEAK or ok), `OUT/ab.txt` (every ab.py block; `night_score.sh native-commitsize-ab-laptop-20261025@ab`), `OUT/weak.txt`, `OUT/arms.txt`.

## Dry run (untimed, no claims)

2026-10-25 12:40-12:45 through `quiet_build` (`NEED_GB=4 JOB_MEM_GB=6 HEAVY_CPUS=14,15 ./dry.sh`: cores 14,15, `NIGHT_DRY=1`, throwaway lock `~/build-scratch/commitsize-dry.lock`, `NROUNDS=1 SIDE=1`, full shapes, colstr wheel), output in `dry/`. All 14 timed runs and the 5 sidecars of the full-shape dry run had a valid result (`CHECK ok`); the `.gc` lines carry the copied volume. ab.py scored 0 clean pairs, as expected for a dry run: round 0 is dropped as warm-up and every dry round overlaps the study's own process on the non-timed cores 14,15 (OTHER-BENCH). The run time per process gives the cost of a round on the timed cores: docs about 17-22 s per arm (4 arms), graph about 7-8 s per arm (3 arms), so a round is about 3 min plus the cool-downs of `night_arm_gate`.

| workload | arm | round 0 wall s | round 1 wall s | peak RSS MiB (round 1) | sidecar copied GB | sidecar young GCs |
|---|---|---|---|---|---|---|
| docs | A | 22.2 | 21.8 | 1050 | 4.25 | 174 |
| docs | B | 17.4 | 17.7 | 1033 | 2.15 | 190 |
| docs | C | 19.3 | 19.9 | 1060 | 3.00 | 184 |
| docs | Z | 21.2 | 21.5 | 1100 | - | - |
| graph | A | 8.0 | 8.2 | 502 | 1.51 | 48 |
| graph | B | 6.6 | 7.0 | 421 | 0.88 | 50 |
| graph | Z | 8.0 | 8.2 | 501 | - | - |

Sidecar copied volume against A in the full-shape dry run (one run per arm, indicative): docs B 0.51x, docs C 0.71x, graph B 0.58x (the untimed study: 0.41x, 0.66x, 0.58x on its smaller documents).
`score.py` was also run on synthetic rounds (14 rounds per arm with known ratios, `SCORE_NOISE=none`): the table, the sidecar medians, the A/A check and the verdict lines came out as constructed (a 0.77 copied ratio failed, a 0.75-or-lower one passed). A second dry run on the final scripts (`dry2/`, `NROUNDS=0`, shapes 200,000 documents / 40,000 vertices / 100,000 edges) passed with the run_one.sh guard in place (cores 6,7 only through `run_ab.sh`: exit 4 otherwise). The resume path (`sweep` deleting an incomplete unit) and exit 75 at a passed deadline were tested on a copy of `dry/`; the wheel switch is checked against `OUT/wheel.txt` (a mismatch exits 1). `tools/check_timed_runners.sh`: OK.

## Prepared, not run (state)
`bash -n` on the scripts, `py_compile` on `score.py` and `commit_ab.py`, the dry runs above. No timed round has run; the queue line is `native-commitsize-ab-laptop-20261025 OUT=ab` (added after the columnar line).

## Result (2026-10-26 01:02 KST, `score.py ab` -> ab/ab-score.md, ends "ok")
PASS on all three: insert_many 1000 wall [0.822, 0.831], copied 0.55x, RSS 0.955; insert_many 5000 wall [0.903, 0.914], copied 0.74x, RSS 0.971; graph_batch 1000 wall [0.853, 0.864], copied 0.63x, RSS 0.718; A/A controls clean (docs [0.994, 1.008], graph [0.990, 1.003]), 12 clean pairs each, no COLLISION. By the rule: native defaults become insert_many commit_every=1000 (lower median wall ratio of the two passing sizes) and graph_batch commit_every=1000 with create_vertices in chunks of 1000.
- Measured on the columnar wheel (the code that ships as ArcadeData/arcadedb-python#72), isolate -Xmx = 80% of RAM; the native default heap is now 50% (#74). Smaller commits lower the heap need, so the two changes point the same way; not re-measured together.
- The JVM build was NOT measured: its defaults stay until a JVM study passes the same rule (backlog J-06).
- Correction (2026-10-26 01:12 KST): the native create_vertices chunk of arm A was 10,000 (NativeGraphBatch._BULK_CHUNK since the port), not 100,000 (that is the JVM base class), so the graph comparison is native default 10,000 vs 1000; the measured figures stand. Implemented in ArcadeData/arcadedb-python#75: create_vertices chunks with the batch's commit_every (1000 by default); new_edges keeps 10,000 (not measured).
