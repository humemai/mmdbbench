<!-- REMOVE WHEN: the study is finished and its verdict is posted on PR humemai/arcadedb-embedded-python#525 (branch perf/native-point-call) and folded into DECISIONS. PREPARED 2026-10-25, NOT STARTED: the queue line is added by the parent. -->
# Native point reads, call path: dev1 against dev1 + the PR's Python files, ab.py on the laptop night queue (prepared 2026-10-25)

Question: does the shorter Python call path of PR #525 make the native wheel's point reads faster? Backlog row N-03: `lookup_by_key` 49.6 us and `SELECT ... WHERE id = ? .first()` 33.7 us per call in the untimed profile (`../bindings-profile-20261025`), 2.47x and 1.93x the JVM wheel. The untimed decomposition (`decomp_point_call.py`, `decomp.out`) put about 15 of 34 us and 21 of 53 us in Python outside the engine; the ctypes crossing itself is 0.6 us (call minus the image's own timers); the changes are in `point-call.patch`: one-parameter text in `encode_params`, `lib.exec_query`, `first()` fast path, `lookup_by_key` statement cache, record wrap without an import and an object per row. `decomp-after.out` / `decomp-before-after.md` are the untimed after-numbers. This study is the timed check; no figure is a public speed claim until it is on the benchmark page's protocol.

## Rule (written 2026-10-25, before any timed run; `score.py` implements it and prints the verdict)
Ratios are B/A (B = A + the PR's four Python files; A = the published dev1 tree); below 1 means B is faster. B WINS a point-read figure when the upper end of the 95% CI of the median per-round ratio is below 0.95 (`lookup_by_key_us`, `sql_by_id_first_us`). SHIP the PR when BOTH point-read figures win AND no figure of the four (`range_1000_rows_us`, `cypher_2hop_count_us` are the guards) has a lower CI end above 1.03 AND the A/A control Z/A is clean on all four figures (at least 10 clean pairs, its CI contains 1.00) AND ab.py reports no `COLLISION:`. Otherwise DO NOT SHIP (the PR stays open or is closed; the verdict says which figure failed). Reportable only if the run ends DONE (`ALLDONE`) and `ab-score.md` ends "ok": every B/A figure has at least 10 clean pairs and a CI width of at most 0.10, every A/A figure has at least 10 clean pairs. A result that is weak at the cap (round 30) means: rerun on mini or on a later night, never report it. Quote the interval, never a single percentage. Stop rule: rounds 0..12, then two more rounds at a time until all four B/A figures meet the above or round 30.

## Arms (`env.sh`, `prep.sh`; hashes in `SHA256SUMS`)
| arm | what |
|---|---|
| A | the published `26.10.2.dev1` wheel, unzipped to `~/build-scratch/native-point-call-ab/x/dev1` (wheel sha256 `b9a48695...`, tree sha pinned in `env.sh`) |
| B | A plus the four Python files `patched/{lib,codec,database,records}.py` (the diff of PR #525 applied to dev1's files; `database.py` hunk 5, `lookup_by_key`, by hand because native-preview's source has `# nosec` comment lines dev1 lacks; the tree of hard links is pinned in `env.sh`); the same `libarcadedb.so` inode as A |
| Z | A again: the A/A control |
Every run: a fresh process, `ARCADEDB_BACKEND=native`, isolate `-Xmx` = 80% of RAM (explicit), cores 6,7 only through the queue, `uv run --offline` Python 3.12 numpy 2.5.4, the two databases copied from `~/build-scratch/native-point-call-ab/db` into the arm's work directory first (docs = copy of the profile's ingest_docs full database, file-name+size manifest pinned; graph = `build_dbs.py`, 200,000 V + 500,000 E). `point_call.py` refuses to pass its CHECK if the arm's code is not the arm's (B has `lib.exec_query`, A and Z do not).

## Figures (one process, `point_call.py`; the `lookups` and `cypher_2hop` phases of the profile)
`lookup_by_key_us` (100,000 lookups + 2 `get`), `sql_by_id_first_us` (100,000 `query(...).first()` + 2 `get`), `range_1000_rows_us` (2,000 range queries of 1000 rows, `to_list()`), `cypher_2hop_count_us` (5,000 openCypher 2-hop counts on the graph database). 20,000 warm-up calls of each point-read kind first. Per-operation microseconds.

## Protocol
As `../native-commitsize-ab-laptop-20261025`: ABBA (arm string `ABZ` rotated by round/2 places, reversed on odd rounds), round 0 dropped by ab.py, `tools/ab.py --noise ~/build-scratch/laptop_noise.jsonl`, `night_take` / `night_release` per round (one unit = one round, 3 runs), `night_arm_gate` before every arm, `NIGHT_DEADLINE` exit 75, resumable. Queue line `native-point-call-ab-laptop-20261025 OUT=ab`. Outputs: `ab/ab-score.md`, `ab/ab.txt`, `ab/weak.txt`, `ab/arms.txt`.

## Dry run (untimed, no claims)
`NEED_GB=8 JOB_MEM_GB=10 HEAVY_CPUS=14,15 tools/quiet_build.sh ./repros/native-point-call-ab-laptop-20261025/dry.sh` (`dry.sh`: cores 14,15, `NIGHT_DRY=1`, throwaway lock, `NROUNDS=1 MAXR=1`, full databases and the study's op counts), output in `dry/` and `dry.run`. Finished: yes (ALLDONE). ab.py scores 0 clean pairs in a dry run by design (round 0 is dropped, round 1 overlaps the study's own process on the non-timed cores: OTHER-BENCH).

| arm | round | process s | lookup_by_key_us | sql_by_id_first_us | range_1000_rows_us | cypher_2hop_count_us | CHECK |
|---|---|---|---|---|---|---|---|
| A | 0 | 22 | 58.3 | 39.5 | 4740.0 | 52.9 | ok |
| B | 0 | 21 | 49.8 | 35.7 | 4715.9 | 52.1 | ok |
| Z | 0 | 22 | 58.6 | 39.9 | 4719.1 | 54.4 | ok |
| A | 1 | 22 | 59.0 | 40.1 | 4717.9 | 52.7 | ok |
| B | 1 | 21 | 49.8 | 35.6 | 4745.2 | 51.8 | ok |
| Z | 1 | 22 | 58.6 | 39.9 | 4739.4 | 53.9 | ok |

Time estimate: unit (3 arms) = 66 s from 2 dry rounds (process time incl. database copy and start-up; cores 14,15); the queue adds night_arm_gate cool-downs, assumed up to 120 s per round; rounds 0..12 = 13 rounds minimum -> about 0.7 h, cap round 30 = 31 rounds -> about 1.6 h (estimate).
