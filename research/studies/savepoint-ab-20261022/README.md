<!-- REMOVE WHEN: the savepoint-ab study is finished and its figures are in the report (or the PR is merged and its release note carries the number). -->
## Merge state of #10572 (2026-10-22 15:30 KST)
Not merged: OPEN, head `ec9e868b19` (23 commits, MERGEABLE, no review decision, updated 2026-10-22 06:21 UTC); upstream main is still `564fcc964f`. The pin below is still `25ac27cc68`, 22 commits behind the head, so this study does NOT yet measure what would merge. Re-pin when the PR is merged (build the merge commit with `../verify-10572/build_head.sh SHA`, then `JAR=<jar> PR_SHA=<sha10> ./pin.sh` before `mini_launch.sh`). The study is not queued on mini: the lanes calibration failed (all lane jobs NOSTART); if it is queued, it goes the single-lane fallback way (`fallback_stage.sh savepoint-ab`, after qMA06) with the then-current pin.

# savepoint-ab: what do statement-level savepoints cost per statement? (ab.py study, prepared 2026-10-22, NOT yet run)

## Question
ArcadeData/arcadedb#10572 (#10346) gives every statement that runs inside a transaction the caller keeps a savepoint, so a failed statement is undone alone and the transaction goes on. It is on by default and off with `-Darcadedb.txStatementSavepointMaxEntries=0`. lvca measured about 1-2 us per statement in a Java loop (two warm rounds, same JVM, ms, on vs off): 20,000 single-row INSERT 140-159 vs 136-152; 5,000 indexed UPDATE 38-46 vs 32-37; 20,000 indexed SELECT 57-61 vs 59-76; one 10,000-row INSERT 74-78 vs 73-75. Question here: what does it cost a Python user of the bindings, with ab.py's interval, on a pinned lane of mini?

## Which paths take a savepoint (read from the PR diff)
- `LocalDatabase.command()` and `query()` (every overload): `callerTx.beginStatement()` before the engine call, `endStatement()` in `finally`, when `activeTransaction()` is not null, that is when the caller has a transaction open on the thread. A statement outside a transaction (auto-transaction) gets none and pays nothing. SQL, Cypher and the Gremlin in-call path share `TransactionContext.statementFailed`.
- While a statement runs, `MutablePage.updateModifiedRange()` (every page write) logs the bytes it overwrites on a page the transaction already held (`PageUndoLog`, granules of 256 bytes, before the write); the maps of the transaction (record caches, bucket deltas, index lanes, light-edge counters) are journaled in parallel arrays; a record an earlier statement updated and did not write yet is snapshotted when the statement reads it. Cost is bounded by the pages the statement re-touches; a statement over `txStatementSavepointMaxEntries` (100,000) abandons the journal.
- Not through `command()/query()`, so no savepoint: `insert_many`, `graph_batch`, record `save()`. Those are the controls below (the page hook costs a null check there).

## Arms (A = savepoints ON, B = OFF; every figure lower-is-better; ab.py ratio B/A below 1 means OFF is faster, i.e. the savepoints cost)
- Both arms run the SAME tree: `pin/wheel` (the wheel `bisect.sh` of `../gav-restore-7f65a6e642` unpacks: `~/build-scratch/sync-7f65a6e642/arcadedb_embedded-26.11.1.dev0-cp312-...whl`, bindings of 7f65a6e642) unpacked by `prep.sh` into a `cp -al` copy with `arcadedb-engine-*.jar` replaced by the PR-head engine jar (as `bisect.sh`).
- **Engine pin: PR head `25ac27cc68`** (`~/build-scratch/jars-25ac27cc68/arcadedb-lib/arcadedb-engine-26.11.1-SNAPSHOT.jar`, sha256 `d2529cbe21e8b1b89b8acc4daca39ca77ee3736fd0d57fa84155ebf73fa3c9d0`, contains `StatementSavepoint.class`; `pin/PIN.txt`). The PR head has moved since (`fee4977660`, `359a03c729`, `26a3409465` when this was written). To use a newer head: build its jar (`../verify-10572/build_head.sh SHA`), then `JAR=<jar> PR_SHA=<sha10> ./pin.sh` before `mini_launch.sh`; `PIN.txt` and `arms.txt` always name the sha the arms ran.
- A: `start_jvm(heap_size="4g")`. B: the same plus `jvm_args=["-Darcadedb.txStatementSavepointMaxEntries=0"]` (bindings' documented path, `docs/api/jvm.md`). `ARCADEDB_JVM_ARGS` is unset by `run_arm`. Python 3.12, JPype1 1.7.1 (uv warm-up with the network, `UV_OFFLINE=1` after).
- The probe asserts, before the clock: the engine jar sha256 equals the pinned one, `StatementSavepoint` loads, and the effective setting is 100000 (A) or 0 (B); and, after the clock, the arm's behaviour (a statement that fails in its middle row inside a kept transaction: A undoes it and commits the rest, keys 1,2,3,10,11; B refuses the commit, keys 1,2,3). A run needs `CHECK ok figures` and `CHECK ok semantics`, else it is dropped.

## Figures (one fresh process per run, `probe.py ARM`; per figure the 3rd pass is `*_warm_ms`, the 1st `*_1st_ms`; every pass uses fresh types; value = wall ms of the loop including its commit)
| figure | what | savepoint path |
|---|---|---|
| `insert1` | single-row `INSERT INTO T SET k=?,v=?,s=?` x 50,000 in ONE transaction, unique index on k | yes |
| `update1` | indexed `UPDATE T SET v=? WHERE k=?` x 50,000 in one transaction (random key order) | yes |
| `select_tx` | indexed `SELECT FROM T WHERE k=?` x 50,000 inside a transaction | yes (query() joins the caller's tx) |
| `select_auto` | the same SELECTs outside any transaction | no: CONTROL |
| `insertN` | one `INSERT ... VALUES` statement of 10,000 rows, x 5, one transaction each | yes (one per statement, many pages) |
| `mix_insert_many` | `db.insert_many` 20,000 docs, unique index | no: CONTROL |
| `mix_graph_batch` | `db.graph_batch`: 5,000 vertices + 10,000 buffered edges | no: CONTROL |
| `mix_sql_tx` | one `db.transaction()` with 5,000 SQL UPDATE, 2,000 SELECT, 1,000 INSERT, 500 `CREATE EDGE` | yes |
| `mix_total` | sum of the three mix parts (the dilution a realistic job sees) | partly |
JPype and Python call cost (tens of us per statement) is inside every figure: it dilutes the engine's 1-2 us, so expect single-digit percent at most. Sizes are not the PR's (50,000, not 5,000-20,000) so each figure runs about 1-2 s.

## Protocol (as ../native-ab-20261022 on mini)
ABBA (even rounds A,B; odd B,A), round 0 dropped by ab.py, 12 rounds then +2 until every figure has >= 10 clean pairs, cap round 24, `tools/ab.py --noise ~/ab-2610/scratch/mini_noise.jsonl`, JSON per run with value, t0, t1, pkg_c, throttle_ms (summed over the lane CPUs). Lane mode: lane 2 (CPUs 6,8; siblings 7,9 idle) unless `LANE=3` is set; thermal gate off, lane checks on (lane_lib.sh/lane_check.py are byte-identical copies of native-ab's: start rule from the calibration verdict of its lane and lane 1, yields to a stage at its alone gate, taints a run something pinned onto the lane); quiet gate `quiet_gate.py 30 900` and the sampler check before every timed process; helpers (uv warm-up, prep, analysis, sampler) on cores 16-19. Scratch under `~/ab-2610/scratch/savepoint-ab-work`, tree under `~/ab-2610/scratch/savepoint-ab-tree-20261022`.

## Verdict rule (written before any run; not changed afterwards)
Notation: r = the median of the per-round ratios B/A that ab.py prints with its 95% bootstrap interval [lo, hi]; cost = 1/r - 1 (interval ends inverted); per-statement cost in us = (median A - median B) / statements of the figure (50,000; 50,000; 50,000; 5; mix_sql_tx 8,500), from the per-arm medians.
1. Validity: a figure counts when it has >= 10 clean pairs after ab.py's noise and throttle drops (the driver tops up to round 24). Fewer: "too few pairs", no verdict for that figure.
2. Controls (`select_auto_warm`, `mix_insert_many_warm`, `mix_graph_batch_warm`): ab.py says "B better" or "B worse" AND |r - 1| >= 1% for any of them: the arms differ by something other than the savepoint path (flag side effect, order, thermal): NO VERDICT for the study, report the control first.
3. Headline figures (the five warm figures marked "yes" above plus `mix_total_warm`), each on its own:
   - ab.py "B better" and cost >= 5%: **material**;
   - "B better" and cost < 5%: **small but real** (quote cost, interval, us/statement);
   - "no detectable difference" and lo >= 0.97: **not detected, bounded** (cost <= 3%);
   - "no detectable difference" and lo < 0.97: **inconclusive** (interval too wide to bound the cost at 3%);
   - "B worse" (OFF slower) by >= 1%: anomaly, handled as a failed control (rule 2).
4. Study sentence: if no headline figure is material and the controls are clean: "statement savepoints cost at most X% on figure F through the bindings" with X from the worst headline upper bound of cost; otherwise name the material figures with their cost and us/statement. The `_1st_ms` figures (JIT-cold pass 1) are reported beside the warm ones and never decide.
5. Quote intervals, never a single percentage (ab.py rule). One study, one engine head: no claim about other heads.

## Expected duration
One unscaled process (3 passes) took about 32 s on the shared laptop (untimed smoke, `smoke.log`); on mini, which throttles, allow 40-50 s. One run pair about 1.5-2 min with the quiet gate. Rounds 0..12 = 13 pairs: about 25-35 min; top-up to the cap (24) at most 12 more pairs: worst case about 1.5 h. Add 2-3 min for prep and the uv warm-up, plus the wait for the lane (calibration DONE, lane free, no stage at its alone gate). Estimate, not a measurement.

## Files and commands
- Code: `probe.py`, `env.sh`, `prep.sh`, `pin.sh` (laptop), `to_jsonl.py`, `mini_env.sh`, `mini_driver.sh`, `mini_run_one.sh`, `lane_lib.sh`, `lane_check.py`, `mini_launch.sh` and `mini_fetch.sh` (laptop), `run_one.sh` and `smoke.sh` (laptop, untimed). Not committed: `pin/wheel`, `pin/engine` (rebuilt by `pin.sh`); committed: `pin/PIN.txt`, `pin/SHA256SUMS`.
- Copy to mini (laptop; the only allowed way while a stage runs; no start): `bash .notes/bench/repros/savepoint-ab-20261022/mini_launch.sh` (adds `--start` to also start the waiting driver). Refuses when `pin/` has no `StatementSavepoint`.
- Lane queue: `jobs.conf` line `savepoint-ab|savepoint-ab-20261022|savepoint-ab-20261022/mini_driver.sh|2|PR 10572 savepoint overhead (lane 2, P cores 6,8)`; the runner then executes `bash ~/ab-2610/repros/savepoint-ab-20261022/mini_driver.sh` in its foreground (TAG `savepoint-ab`, cancel file `~/ab-2610/conf/skip-savepoint-ab`, abort `~/ab-2610/out/savepoint-ab-20261022/abort`). Detached by hand: `setsid nohup bash ~/ab-2610/repros/savepoint-ab-20261022/mini_driver.sh > ~/ab-2610/repros/savepoint-ab-20261022/driver.out 2>&1 < /dev/null &`.
- Fetch and score (laptop): `bash .notes/bench/repros/savepoint-ab-20261022/mini_fetch.sh` (refuses until DONE or NOSTART; `--force` for partial) -> `mini-results/ab.txt`.
- Markers (under `~/ab-2610/out/savepoint-ab-20261022/`): `NOSTART` or `DONE` (`rc=N date note`), `driver.log`, `arms.txt`, `ab.txt`, `A|B.K.txt|.meta`, `fig-*.jsonl`, `noise-slice.jsonl`.

## Smoke (laptop, UNTIMED: `smoke.log`; the earlier chain on the merge-base engine without savepoints: `smoke-engine-without-savepoints.log`)
`smoke.sh` ran with the real pin (engine `25ac27cc68`): one unscaled process per arm (3 passes, CHECK ok figures + semantics, effective setting 100000 / 0), then the real `mini_driver.sh` on a simulated framework (copy of `mini-ab-prep/bundle`, HOME pointed at it, calibration verdict a stub, 2 s quiet window, pinned and busy checks relaxed, sizes /20, cores 12,13, helpers 14,15, ROUNDS=1): prep.sh, uv warm-up, rounds 0 and 1 (A,B then B,A), to_jsonl, ab.py --noise per figure (18 figures, 1 clean pair: "too few clean pairs" is the right answer), DONE `rc=0`. Not proved: the real calibration verdict and stage yield on mini (stubbed), mini's tools beyond the bundle copy, any timing.

## Not covered
The failure path (rollback of a failed statement), the journal-limit abandonment (> 100,000 entries), full-text, vector, Cypher and Gremlin statements, the HTTP/server path, several threads, heaps other than 4g, other heads than the pinned one.
