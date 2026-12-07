<!-- REMOVE WHEN: PR humemai/arcadedb-embedded-python#521 (arcadedb_n_next_bin) is merged or closed and the verdict is folded into the native result-path decision. PREPARED 2026-10-25, NOT STARTED until the queue line is in laptop-night-queue-20261022/queue.txt (it is added at the end of preparation). -->
# Does the float32 tail for later result batches pay, and cost nothing elsewhere? Timed ab.py on the laptop night queue (prepared 2026-10-25)

Question: PR #521 gives every result batch of the native wheel the float32 binary tail (`arcadedb_n_next_bin`; until now only the first 256-row reply had it, batches of 2048 rows after it sent `float[]` as number text). The untimed study `../native-next-float-tail-20261025` (README and `out/tables.md`; indicative, no ab.py) found `wide10k_proj` about 244-307 ms -> about 127 ms and `wide100k_proj` about 2.5-2.8 s -> about 1.5 s, with the decoded rows equal (sha256) across the unmodified wheel, the new image with `ARCADEDB_NATIVE_NEXT_BIN=0`, the new image with it on, and the JVM wheel. This is the timed check that decides whether the draft PR can merge. No figure here is a public speed claim until it is on the benchmark page's protocol (`bindings/python/docs/benchmarks/protocol.md`).

## Rule (written 2026-10-25, before any timed run; `score.py` implements it and prints the verdict)
**Merge #521** when ALL of these hold:
1. **Primary figures** `wide10k_ms` and `wide100k_ms` (wall of `SELECT id, grp, val, cat, txt, vec FROM D LIMIT 10000 / 100000` with a 32-float vector): the 95% CI of the median per-round ratio B/A has its **upper end < 1.00** for BOTH.
2. **Guard figures** (must not regress): `pt_sql_us` and `pt_cypher_us` (point lookup by indexed id, 1 row), `hop2_us` (2-hop Cypher, 100 rows), `agg_ms` (GROUP BY aggregation, 10 rows), `smallvec_us` (200 rows with vectors: one batch, the first batch already had the tail, so B must equal A): **no** guard has a B/A CI whose **lower end is > 1.03**.
3. **Valid**: every primary and guard figure has >= 10 clean pairs (ab.py, B/A and Z/A), no `COLLISION:` in any ab.py output, every **A/A** interval (Z/A) contains 1.00, and all runs agree on the digests of the decoded rows.

**Weak** (any failure of 3, including a guard whose own A/A interval excludes 1.00) means rerun on a later night or on mini and **never report it**. Peak RSS (`peak_rss_mib`) is reported with its interval and is not part of the rule. The stop rule tops up (+2 rounds, cap round 30) until every figure has >= 10 clean pairs and the B/A intervals are no wider than 0.10; an interval still wider at the cap is printed (`wide.txt`) but does not make the study weak by itself. Quote the interval, never a single percentage. If #521 does not pass, it stays a draft: nothing is tried here besides this one switch.

## Arms (ONE image, ONE Python tree, ONE database; the arms differ only by one environment variable)
| arm | `ARCADEDB_NATIVE_NEXT_BIN` | what |
|---|---|---|
| A | `0` | the text path for the batches after the first reply (the behaviour before #521, in the same image) |
| B | unset (on) | `arcadedb_n_next_bin`: float arrays of 8 or more elements in a float32 tail for every batch |
| Z | `0` | A again: the A/A control |

Ratios are compared arm / A: B/A and Z/A, < 1 means the compared arm is faster (time) or smaller (RSS). ab.py pairs a round's two arms; the compared arm is labelled B in its input (the default arm A twice: once against B, once against Z). Because both arms run the same `libarcadedb.so`, no build difference can leak into the ratio (the untimed study already showed the new image with the switch off is as fast as the old wheel: 244 vs 307 ms and 2.85 vs 2.54 s are within its run-to-run spread, which is why the A/A control exists).

## Pinned inputs (`env.sh`, `prep.sh`; checked at every start)
- **Image**: `~/build-scratch/native-lib/nnext/libarcadedb.so` (+ `libjvector-x86_64.so`), built by `../native-next-float-tail-20261025/build_nnext.sh` (`exit.code` 0 is checked), copied once to `~/build-scratch/native-nextbin-ab/lib/`. sha256 `12a64392...` (libarcadedb) and `323494d5...` (jvector), both in `SHA256SUMS`. Every run sets `ARCADEDB_NATIVE_LIB` to that copy.
- **Python tree**: the unmodified colstr wheel's tree (`~/build-scratch/native-columnar-ab/x/B`) plus the PR's `lib.py` / `database.py` diff (`../native-next-float-tail-20261025/prep_python.sh`), without the old image and without `*.orig`, copied once to `~/build-scratch/native-nextbin-ab/x/N`; tree hash pinned in `env.sh`. `diff -r` against x/B shows exactly two changed files (`database.py`, `lib.py`).
- **Database template**: `~/build-scratch/native-nextbin-ab/template/db`, built once, untimed, by `build_template.sh` (`tmpl_build.py`: the data of the untimed study's `probe.py`, seed 7: 100,000 documents D with `id` UNIQUE, grp, val, cat, txt and a 32-float vector; 5,000 vertices P with 10 random out-edges each); directory hash pinned in `env.sh`. Every run starts from a fresh `cp -r` of it (untimed, before the run's t0), so no run sees another's writes.
- Heap: `-Xmx` = 80% of RAM and no `-Xms` (GraalVM's defaults written as explicit flags, as in the commit-size study), cores 6,7, nice 0, one fresh process per run, `uv run --offline` with numpy 2.5.4, Python 3.12.

## Workload (`nn_ab.py`, one fresh process per run)
Per figure: warm-up iterations, `gc.collect()`, then the mean wall time of the timed iterations of `db.query(...).to_list()` (what a user pays). Order: guards first (small heap), then wide10k, then wide100k.

| figure | query | rows | iterations (warm-up) |
|---|---|---|---|
| `wide10k_ms` (primary) | `SELECT id, grp, val, cat, txt, vec FROM D LIMIT 10000` | 10,000 | 20 (3) |
| `wide100k_ms` (primary) | the same with `LIMIT 100000` | 100,000 | 6 (2) |
| `pt_sql_us` | `SELECT FROM D WHERE id = :id` | 1 | 20,000 (200) |
| `pt_cypher_us` | `MATCH (n:P {id: $id}) RETURN n.id, n.name, n.score` | 1 | 10,000 (200) |
| `hop2_us` | `MATCH (a:P {id: $id})-[:E]->(b)-[:E]->(c) RETURN c.id, c.name, c.score` | 100 | 1,500 (50) |
| `agg_ms` | `SELECT grp, count(*), avg(val), max(val) FROM D GROUP BY grp` | 10 | 40 (3) |
| `smallvec_us` | `SELECT id, grp, val, cat, txt, vec FROM D LIMIT 200` | 200 | 1,500 (20) |
| `peak_rss_mib` (reported) | VmHWM reset just before wide10k, read after wide100k | | |

Each run also checks (untimed, after the timed phase): every row count; `lib.NEXT_BIN` and the environment variable match the arm; the foreign calls of one wide10k run (A: `arcadedb_n_next` only, B: `arcadedb_n_next_bin` only, so the arms really took different paths); and prints `INFO digest <query> <sha256 prefix>` of the decoded rows (floats as the 8 bytes of the double). `CHECK ok nn` only when all of that is right; a run without it is left out of the score. `score.py` requires all runs to agree on every digest (and `EXPECT_DIGEST` in `env.sh`, when set, to match them).

## Protocol
Same as `../native-commitsize-ab-laptop-20261025` and `../native-columnar-ab-laptop-20261025`: ABBA, round 0 dropped by ab.py, `tools/ab.py --noise ~/build-scratch/laptop_noise.jsonl`, cores 6,7, `night_take` / `night_release` per ROUND (the three arms of one round under one lock hold), `night_arm_gate` before every timed arm (`night_gate`, then the later arms of the hold cool to within 2 C of the first arm's start temperature, cap 120 s; DECISIONS #214), `NIGHT_DEADLINE` exit 75, resumable (an incomplete round is deleted at start). Arm order in a round: `ABZ` rotated by (round / 2) places and reversed on odd rounds, so every pair is in both orders in each block of two rounds. Each run's `.meta` records `t0`, `t1`, `pkg_c`, `throttle_ms`, `ncores` (2, as the per-core THROTTLE RULE of `tools/ab.py` expects) and `own_pids` (empty: no server container). Rounds 0..12, then +2 rounds until the stop rule above holds, cap round 30 (`MAXR`). A run takes 15-30 s (dry run on a loaded laptop: A about 25-29 s, B about 14-19 s, Z about 27-36 s), so a round is about 1.5 min plus the cool-downs of `night_arm_gate` (at most 120 s per later arm), and the base 13 rounds take roughly 0.5-1 h. Queue line `native-nextbin-ab-laptop-20261025 OUT=ab`, right after the commit-size line. Nothing runs on cores 6,7 outside the lock (`run_one.sh` refuses without `run_ab.sh`; `tools/check_timed_runners.sh` stays OK).

## Score
`OUT/ab-score.md` (every figure's table, the digest line, the verdict by the rule; the last line says WEAK or ok), `OUT/ab.txt` (every ab.py block; `night_score.sh native-nextbin-ab-laptop-20261025@ab`), `OUT/weak.txt` (validity failures; empty = reportable), `OUT/wide.txt`, `OUT/arms.txt`. Reportable only if DONE rc=0, no `COLLISION:`, and `weak.txt` empty.

## Dry run (untimed, no claims)
2026-10-25 17:07-17:10, through `quiet_build` (`NEED_GB=4 JOB_MEM_GB=6 HEAVY_CPUS=14,15 ../../tools/quiet_build.sh ./dry.sh`: cores 14,15, `NIGHT_DRY=1`, throwaway lock `~/build-scratch/nextbin-dry.lock`, `NROUNDS=1`, full shapes), output in `dry/` (`dry.qb.out`). Sequence of the preparation: `build_template.sh` through quiet_build (`tmpl.qb.out`: 100,000 documents, 5,000 vertices, 50,000 edges, template 32 MB, hash pinned in `env.sh`), a first dry run `dry2/` (round 0 only) to read the digests, which are now pinned in `env.sh` as `EXPECT_DIGEST`, then the full dry run `dry/` with the pins in force. All 6 timed runs of `dry/` passed `CHECK ok nn` with the pinned digests; the foreign-call check saw `arcadedb_n_next` x5 and `arcadedb_n_next_bin` x0 in A and Z, the reverse in B; peak RSS of the timed phase about 0.49 GiB in every arm (declared `NEED_GB=4 JOB_MEM_GB=6`, as the commit-size study, a deliberate over-declaration).
ab.py scored 0 clean pairs, as expected for a dry run: round 0 is dropped as warm-up, and the dry runs overlap other agents' jobs on the non-timed cores (OTHER-BENCH); the per-run values in the dry are therefore noisy (wide10k 71-310 ms, pt_sql 40-58 us) and carry NO claim. The scorer printed `WEAK` and `No decision`, as it must.
Findings of the dry run that changed the scripts: (1) the digest of `agg` differed between runs of the SAME arm (the engine sums `avg(val)` in an order it does not fix, so the last bits of the double differ); the check caught it, and `agg` floats are now compared to 9 significant digits (all other queries are compared bit for bit). (2) `score.py` was also run on synthetic rounds (14 per arm, known ratios, `SCORE_NOISE=none`, in the session's scratch directory): ratios 0.50 / 0.55 on the primaries with 1.01 on `smallvec_us` gave MERGE and `ok`; `pt_sql_us` at 1.06 gave DO NOT MERGE (lower 1.06 > 1.03); `wide100k_ms` at 1.00 gave DO NOT MERGE (upper 1.016); an A/A ratio of 1.05 on `hop2_us` gave WEAK (exit 3); a differing digest gave WEAK. `bash -n` on the scripts, `py_compile` on the Python files, `sha256sum -c SHA256SUMS`, and `tools/check_timed_runners.sh` (OK) pass. The resume path and the deadline exit are the commit-size study's code unchanged in structure (round instead of unit).

## Prepared, not run (state)
Prepared 2026-10-25. No timed round has run. Queue line `native-nextbin-ab-laptop-20261025 OUT=ab`, directly after the commit-size line. If #521 is rebuilt (a new image), the pins in `env.sh` and `SHA256SUMS` must change and the old OUT directory must not be continued (`arms.txt` records the pins of a run).

## Result (2026-10-26 03:13 KST, `score.py ab`, ends "ok")
MERGE by the rule: wide10k_ms 0.431 [0.430, 0.433], wide100k_ms 0.456 [0.454, 0.458] (primary, upper < 1.00); guards pt_sql 1.005 [0.995, 1.010], pt_cypher 1.002 [0.998, 1.009], hop2 0.994 [0.991, 0.995], agg 1.001 [0.999, 1.003], smallvec 0.998 [0.990, 1.001] (none with lower > 1.03); every A/A interval contains 1.00; decoded digests equal in all runs; >= 10 clean pairs each. Native ships from ArcadeData/arcadedb-python now, so 'merge #521' = port it there (agent started 2026-10-26); #520 sits inside both arms and is not measured on its own.
