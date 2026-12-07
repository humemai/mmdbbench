<!-- REMOVE WHEN: the bucket-freespace-ab study is finished and its figures are in the report (or #10577 is merged and its release note carries the number). -->
# bucket-freespace-ab: what does ArcadeData/arcadedb#10577 gain a Python user? (ab.py study, prepared 2026-10-22, NOT yet run)

## Question
#10577 (`perf(#10576)`: a bucket insert no longer walks every slot of the page it appends to) took the untimed JVM probe from 1.37 to 0.94 us/row (`../bucket-freespace-20261022/README.md`, tiny 4-field rows, ~1500 rows/page, one bucket). What is left of that through the bindings, with ab.py's interval, on mini?

## Arms (lower is better; ab.py ratio B/A below 1 = the fix is faster)
- A = merge base `564fcc964f` (`jars-564fcc964f`, no `packedScanEnd` in `MutablePage`); B = PR head `733686c048` (`freespace-733686c048/after-lib`, has it). Same wheel (the savepoint-ab one, bindings of 7f65a6e642), two hardlinked trees that differ only in the engine jar (`prep.sh`); sha256 of both in `pin/PIN.txt`, checked on mini before the first run. The probe refuses a run whose engine is not the arm's.
- If the PR head moves before the run: build it (`../bucket-freespace-20261022/engine-build.sh` or `../verify-10565/build_head.sh SHA`), `JAR_B=... ./pin.sh`, `./mini_launch.sh` (no `--start`); the waiting fallback runner picks the folder up when it starts.

## Figures (one fresh process per run, `probe.py ARM`, 3 passes: pass 1 = `*_1st_ms`, pass 3 = `*_warm_ms` decides; every type is `BUCKETS 1`; value = wall ms of the call including its commit)
| figure | what | expected |
|---|---|---|
| `ins_many_tiny` | `db.insert_many` 400,000 docs of 4 small fields (~1500 rows/page) | the headline |
| `ins_many_p30` | 200,000 docs with 30 B pad (~800 rows/page) | smaller gain |
| `ins_many_p600` | 100,000 docs with 600 B pad (~90 rows/page) | small |
| `save_tiny` | `new_document().set()...save()` x 100,000 in 10,000-row transactions | diluted by Python calls |
| `sql_tiny` | `INSERT INTO T SET ...` x 50,000 in 10,000-row transactions | diluted |
| `ins_many_p6400` | 20,000 docs of 6.4 KB (~8 rows/page) | CONTROL, page-bound |
| `reinsert_tiny` | delete 30% (`a % 10 < 3`), then `insert_many` 0.3*N: the hole path | CONTROL, not changed by the PR |
Checks before a run counts (`CHECK ok figures`, `CHECK ok integrity` = `CHECK DATABASE` 0 errors, `CHECK ok arm`); fewer than 3 `CHECK ok` and the run is dropped.

## Verdict rule (written before any run)
r = median of per-round ratios B/A with ab.py's 95% interval [lo, hi]; gain = 1 - r. Valid figure: >= 10 clean pairs (the driver tops up to round 24). (1) Controls (`ins_many_p6400_warm`, `reinsert_tiny_warm`): ab.py says "B better" or "B worse" and |r - 1| >= 2%: the arms differ by something else, no verdict, report the control first. (2) Headline `ins_many_tiny_warm`: "B better": quote gain with interval (and us/row = (median A - median B) / rows); "no detectable difference": quote the bound from the interval; "B worse": a regression, report it first. (3) The other figures are reported beside it; `_1st_ms` never decides. One study, one pair of commits, mini only, never pooled with laptop rows.

## Protocol and where it runs
ABBA (even rounds A,B; odd B,A), round 0 dropped, ROUNDS=12 then +2 up to cap 24, `tools/ab.py --noise ~/ab-2610/scratch/mini_noise.jsonl`; quiet gate and sampler before every timed process (`lane_lib.sh`, byte-identical copy). **Queued as the single-lane fallback stage `bucket-freespace`** (the lanes calibration FAILED 2026-10-22, no lane job may run beside qMA03): `fallback_stage.sh bucket-freespace` waits for `qMA06 ALL-DONE`, takes `lanes/fallback.lock` with the other fallback jobs, then runs `mini_driver.sh` with `LANE_MODE=stage` (lane 1, CPUs 2,4, wait_alone, 70 C cool-down before every timed process). Registered in `~/ab-2610/lanes/jobs.conf` (line `bucket-freespace|bucket-freespace-ab-20261022|...`). Cancel: `touch ~/ab-2610/conf/skip-bucket-freespace` or `touch ~/ab-2610/out/bucket-freespace-ab-20261022/abort`. Markers in that out dir: `NOSTART`/`DONE`, `driver.log`, `arms.txt`, `ab.txt`. Fetch and score: `bash mini_fetch.sh`.
Expected duration after its start: one process about 30-60 s on mini (estimate, see smoke.log for the laptop's untimed wall time), a pair with gates 2-3 min, 13 pairs 30-40 min, worst case about 1.5 h.

## Files
`probe.py`, `env.sh`, `prep.sh`, `pin.sh` (laptop), `to_jsonl.py`, `mini_env.sh`, `mini_driver.sh`, `mini_run_one.sh`, `lane_lib.sh` + `lane_check.py` (copies of savepoint-ab's), `mini_launch.sh` (copy to mini, niced and rate-limited; run on 2026-10-22), `mini_fetch.sh`, `run_one.sh` + `smoke.sh` (laptop, untimed; `smoke.log` is git-ignored; `smoke-scale20.log.txt` is a copy of the clean SCALE=20 run). Not committed: `pin/wheel`, `pin/engine-*`, `mini-results/`.
Not tested: the real stage-mode start on mini, anything timed. The driver code is the savepoint-ab driver with a second tree and the stage hook sourced in `mini_env.sh`.

Smoke 2026-10-22 (untimed, laptop): first run failed (`DELETE` needs an explicit transaction; fixed in probe.py), then clean on both arms at SCALE=20 (3.5 s) and at SCALE=1, one pass (A 14.0 s, B 12.2 s wall on a busy laptop, so about 40 s for 3 passes; CHECK ok figures, integrity, arm on both). Re-synced to mini 17 of 17 sha256 ok, 2026-10-22.
