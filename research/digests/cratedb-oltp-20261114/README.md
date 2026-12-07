# CrateDB documents OLTP: the missing single-record cells (prepared 2026-11-14, NOTHING RUN, nothing written to the mini)

The owner: "we can easily run cratedb oltp for what's missing so that it compares to other dbs". CrateDB has no multi-statement transaction, so the l1tpc OLTP table had no CrateDB column (COMPARATORS.md; `runner.ARM_RUNS` kept the arm on `olap`). Its insert, read, update and delete are one statement each, by primary key, and the other SQL engines run exactly those. This folder prepares the cells `l1tpc/tpch1/cratedb_tpc/oltp`, `... oltp strict`, `l1tpc/tpch10/cratedb_tpc/oltp`, `... oltp strict` at n=3, rep-major, rep 1 first. The analytics rows that exist (n=3 at both sizes) are not touched and not rerun.

## Harness: branch `bench/cratedb-oltp-crud-on-4272386`, commit `2875be60bd1a6894350160529214cfade032ce8e` (pushed, no PR, main untouched)

From `4272386cfa`, four files (`l1_tpc.py`, `runner.py`, `COMPARATORS.md`, new `test_cratedb_oltp.py`). `CrateTPC` gets a `crud` table (`ckey BIGINT PRIMARY KEY`, one shard like `part`), the four operations by primary key (a real-time get: no refresh in any timer), an untimed scan that refreshes first, the translog class of the cell on the new table (read back: `cratedb_crud_translog_durability`), and `preflight`: an untimed BEGIN / INSERT / ROLLBACK probe on a scratch table, its answer on the row (`cratedb_txn_probe`) and in the declared reason (DECISIONS #92 wants evidence, not an opinion); a ROLLBACK that works stops the cell. `l1_tpc.main` runs no new-order and no payment for an arm with `UNEXPRESSIBLE` (not in the warm-up, not timed), records `res_neworder_digest`, `res_stock_digest`, `res_payment_digest`, `res_payments_digest` as `unexpressible: <reason>` (DECISIONS #88), and draws the skipped loops' numbers from the seeded streams so the crud rows carry the same part keys as every other engine's (the digest reads `pkey`). `ARM_RUNS["cratedb_tpc"]["l1tpc"]` is `("oltp", "olap")` at `tpch1`, `tpch10`; no `durability` key, so both classes are owed (F10). Tests: 14 plain functions, all pass; 12 fail on `4272386cfa`; the key-stream test fails under a mutation that drops the draws (the other of the two old-code passes is a regression guard for normal engines). The lane's other arms run unchanged code (the transaction block is only re-indented under `else:`).

## Durability classes on CrateDB (FAIRNESS F10, from the COMPARATORS settings table, nothing new)

Relaxed: `translog.durability = ASYNC`, `translog.sync_interval` 5 s (the engine default), the PostgreSQL `synchronous_commit=off` and MongoDB `j=false` equivalent. Strict: `REQUEST` (the engine default), the translog is fsynced before each acknowledged request, the `synchronous_commit=on` and `j=true` equivalent. Both are set on every table by `cratedb_common.with_clause`, read back from `information_schema.tables`, stamped on the row (`durability`, `durability_class`, `cratedb_translog_durability`, `cratedb_crud_translog_durability`), and a table that did not take the class stops the build. So CrateDB DOES have a strict equivalent, and the lane runs both classes for it as for every other write cell.

## Files

| File | What |
|---|---|
| `cratedb_oltp.py`, `stage-cratedb-oltp.sh` | `gen-only`, `gen`, `static`, `check`, `install [--apply]`, `verify`, `plan`, `count` (in-stage row check). stdlib, python 3.8+ |
| `run_crateoltp.sh` | the driver: ORDER.txt in order, needs the go file, waits for idle, stops at the first stage without `finished` |
| `sources/` | the six live comparator stages it derives from (qC28/qC31, qC36/qC39, qC44/qC47, read on the mini 2026-11-14, sha256 in the generator) |
| `generated-gen-only/` | `gen-only` output with an all-zero harness sha: six stages, diffs against the sources, plan, ORDER.txt; `check`, `install`, `verify` refuse it |
| `laptop-tests/test_helper.py` | 8 plain tests: row check, rep-major plan, refusals without `HARNESS_SHA`, driver refusal without the go |
| `cratedb_oltp_estimate.py`, `l1tpc_rows_kept-20261114.jsonl`, `estimate-20261114.txt` | the hour estimate from logged durations |

## How the stages are made

Derived from the live CrateDB stages, so the comparator pin `e854692736b4...`, the CrateDB image `crate@sha256:e7bded34...` (6.4.6), the pinned wheel (sha256 `d42bf5c4...`), the gates and `run_cell` are the ones the comparators ran. Edits, anchors counted once on the real bytes: the predecessor wait becomes a guard on `~/CRATEOLTP.go`; `REPO` is the worktree `~/crateoltp-wt` pinned at `HARNESS_SHA` (no `git pull`; the stage aborts if HEAD moved or tracked files changed); `REPS=3`; own rep state `~/rep-state-2026-11-e85469273-crateoltp.tsv` (rep 1 really runs, later reps only after a clean rep 1); own rows file `results/runs_page_e85469273_2611_crateoltp.jsonl` (the chain's `runs_page_e85469273_2611.jsonl` is never opened for writing); the `olap` run_cell line is replaced by `oltp` and `oltp strict` with the other engines' caps for the same cells (tpch1 1800 and 2809 s, tpch10 7200 and 7200 s; `check` asserts them against live qC03 and qC05); a row check before `finished` (rc 0, engine_commit, instrument, class, both translog read-backs, the four digests declared absent, no printed transaction field, four crud medians, the probe). Stage ids `qOC11 qOC12 qOC21 qOC22 qOC31 qOC32` (rep 1 tpch1, rep 1 tpch10, ...), none starts with `qC`.

## Runbook (the parent runs it after the owner's go; every mini step is marked)

```bash
export HARNESS_SHA=2875be60bd1a6894350160529214cfade032ce8e
export CRATEOLTP_PY='uv run --no-project --python 3.12 python -I'
cd ~/repos/humemai/arcadedb-embedded-python/.notes/bench/research/cratedb-oltp-20261114

# 1. LAPTOP, no mini: the dry check (ends "static: OK (6 stage(s), nothing run)")
bash stage-cratedb-oltp.sh gen-only

# 2. MINI READ-ONLY: what runs now (the post3 driver and the held chain stage were in flight at 06:53 UTC)
ssh mini 'ps -eo pid,stat,etimes,args | grep -E "[s]eq_relaunch|[q]C[0-9]+\.sh|[r]un_post|[r]unner\.py"; tail -n 5 ~/STATUS.txt; ls -d ~/crateoltp-wt ~/stages-2611c/crateoltp ~/CRATEOLTP.go ~/rep-state-*crateoltp* 2>&1'   # all four paths: No such file

# 3. MINI WRITE (objects only, never pull or checkout in the live checkout)
ssh mini "git -C ~/repos/humemai/arcadedb-embedded-python fetch -q --no-tags origin bench/cratedb-oltp-crud-on-4272386 && git -C ~/repos/humemai/arcadedb-embedded-python worktree add -q --detach ~/crateoltp-wt $HARNESS_SHA && git -C ~/crateoltp-wt rev-parse HEAD"   # must print $HARNESS_SHA
rsync -a --exclude generated-gen-only ./ mini:~/crateoltp/
ssh mini "cd ~/crateoltp && export HARNESS_SHA=$HARNESS_SHA CRATEOLTP_PY='uv run --no-project --python 3.12 python -I' && bash stage-cratedb-oltp.sh gen && bash stage-cratedb-oltp.sh static && bash stage-cratedb-oltp.sh check"   # check must end "check: no problem"
ssh mini "cd ~/crateoltp && export HARNESS_SHA=$HARNESS_SHA CRATEOLTP_PY='uv run --no-project --python 3.12 python -I' && bash stage-cratedb-oltp.sh install && bash stage-cratedb-oltp.sh install --apply"   # new dir ~/stages-2611c/crateoltp/

# 4. OWNER'S WORD: the go is a file only he writes
ssh mini 'touch ~/CRATEOLTP.go'

# 5. AFTER the post3 driver has ended (it releases its hold), with his OK to signal the chain: hold the in-flight chain stage the post3 way, then start the driver
ssh mini 'cd ~/stages-2611c/post3 && POST3_LOOP_SCRIPT=qC<nn>.sh POST3_HOLD_MAX_S=43200 bash post3_hold.sh hold --apply && bash post3_hold.sh status'   # <nn> = the stage in flight; status must show stat T
ssh mini 'cd ~/stages-2611c/crateoltp && setsid nohup bash run_crateoltp.sh > driver.out 2>&1 < /dev/null & echo $! > ~/stages-2611c/crateoltp/driver.pid'
# the driver waits (poll 30 s, cap 6 h) until the cell in flight has ended, refuses when a chain loop is alive and no stage is held, then runs ORDER.txt

# 6. WATCH (read-only): STATUS shows "CRATEOLTP driver: starting qOC11", the stage's TEMP GATE and cell lines, "CRATEOLTP driver: qOC11 done", ... "finished: every stage of ORDER.txt ran"
# 7. AFTER the driver ended: release the chain, then verify
ssh mini 'cd ~/stages-2611c/post3 && POST3_LOOP_SCRIPT=qC<nn>.sh POST3_FORCE_RELEASE=1 bash post3_hold.sh release --apply'
ssh mini "cd ~/crateoltp && HARNESS_SHA=$HARNESS_SHA CRATEOLTP_PY='uv run --no-project --python 3.12 python -I' bash stage-cratedb-oltp.sh verify"
```

Read the usage of `post3_hold.sh` once before step 5 (I read only its environment names, not the script). A canary look before the big cell: `rm ~/CRATEOLTP.go` while `qOC11` runs (about 12 minutes); the driver stops before `qOC12`; `touch` it and start the driver again (`done.list` skips the finished stage). Stop: `rm ~/CRATEOLTP.go` (the next stage does not start; the running cell is not touched); never kill a stage. `verify` refuses when `HARNESS_SHA` is unset and checks, per cell and rep: the clean row, class and both translog read-backs, the declared absences, the crud digests equal to the kept PostgreSQL row of the same size and class (a differential on the answers), `cratedb_crud_read_plan` starts with `Get` (the read was a primary-key get), the comparator image digest, cpuset, DMA latency and host; it prints the CrateDB medians beside the kept PostgreSQL, MongoDB and SQLite medians for a sanity read.

## Estimate (by script from logged durations: `estimate-20261114.txt`)

3 reps x 2 sizes x 2 classes = 12 cells, 3.60 h (low) to 3.91 h (high), 3.67 h mid, plus up to 3.0 h of temperature-gate wait at the worst case (900 s per cell cap; the gate is normally seconds to minutes). The load dominates: CrateDB's build is 185 s at tpch1 and 1,694 s at tpch10 (its own analytics rows, n=3) and every oltp cell loads again, so the strict class doubles it (about 1.9 h of the 3.7 h is the strict class). Relaxed only would be about 1.8 h. The 120 s per cell for the container start is an assumption; the OLTP phase is read from the other SQL engines' warm-up times.

## What the page must learn (not changed now; the landing generator and `export_web` are separate work)

1. The landing branch carries `runner.ARM_RUNS` of commit `2875be60bd` (cherry-pick), so the roster gate owes CrateDB the oltp cells at both sizes and both classes, not only the olap cells; and `land_stage` reads the second rows file `runs_page_e85469273_2611_crateoltp.jsonl` from `~/crateoltp-wt/benchmarks/experiments/results/` (it pulls only the exact chain name today).
2. The documents OLTP table (`export_web.py` columns near lines 1417 to 1426 and 3088): CrateDB's insert, read, update and delete p50 and p99 come from `crud_*_p50_ms` and `crud_*_p99_ms` as for every engine. Its new-order, payment and OLTP ops/s cells are empty by declaration: the generator reads `res_neworder_digest` and `res_payment_digest` (`unexpressible: <reason>`), prints "not expressible" with a footnote, and does not treat the empty cell as a missing measurement. Suggested sentence: "CrateDB has no multi-statement transaction (a statement is its unit), so new-order and payment, each one ACID transaction over three statements, cannot be written for it; on this run the engine accepted BEGIN, INSERT and ROLLBACK and kept the rolled-back row." (the probe text is on every row, `cratedb_txn_probe`).
3. Sentences that say CrateDB runs "the analytics workload only" (DECISIONS #333: the six `page_check` findings and the display-name follow-up) change to the declared absence above. `equivalence_check` already lists `unexpressible:` digests as declared absences with their reason; `degenerate_check` skips them; `resource_check` would skip a whole row that has a field ending in `_unexpressible`, which these rows deliberately do not have.
4. F15 and the override stamps for `cratedb_tpc`: the new fields are `cratedb_crud_shards`, `cratedb_crud_translog_durability`, `cratedb_crud_refresh_interval_ms`, `cratedb_crud_read_plan`, `cratedb_txn_probe`; the landing agent checks whether F15 wants the crud table's stamps in its allowlist.
5. The rows are reps 1 to 3 at harness `2875be60bd`, comparator pin `e85469273`; the other engines' OLTP rows have up to n=5 in the chain, the page shows n=3 (DECISIONS #333), so n=3 matches.

## Owner decisions and assumptions (read before the go)

Decided before: both classes for every write cell (F10); the translog settings of the COMPARATORS table; the analytics rows stay; n=3. Needs the owner: (a) the strict class is `REQUEST`, the engine default and the strongest translog mode; there is no stronger setting to prefer. (b) The `crud` table has one shard, like `part` (the settings table says one per CPU for scan tables; a 1,000-row primary-key table gains nothing from sharding); say so if he wants one per CPU. (c) Strict cells reload the 60M-row table (1,694 s each at tpch10): 1.9 h of the estimate. (d) The probe leaves a scratch table `txn_probe` in the cell's database (the cell's container is discarded afterwards). (e) When to run: the machine is busy (post3, then the comparator chain for days); the hold is a SIGSTOP of his chain's in-flight stage, as for post3.
Assumed, not tested (no container on the laptop): that `WHERE ckey = %s` with psycopg's integer parameter on a BIGINT primary key is a get (the row stamps the plan and `verify` checks it starts with `Get`); that `INSERT ... (ckey, pkey, qty, price) VALUES (...)`, `REFRESH TABLE`, `BEGIN` and `ROLLBACK` are accepted over the PostgreSQL wire as the existing adapter's other statements are; that the plan read-back text begins with `Get[` (only `verify` reads it, no cell depends on it); the doc URL for BEGIN cited in the declared reason was not re-read. Rep 1 is the canary for all of it: a bad assumption stops the driver after one cell. Reps 4 and 5 are not prepared (the generator knows only the pass 1 to 3 source stages).

## Not tested

Any real stage, docker, the driver beside real processes (only its refusal without the go file), `install --apply`, `check` on the mini, `verify` on real rows (only its refusals), the temperature gate, the CrateDB statements against a real CrateDB. Tested: `gen-only` (static OK, six stages, `bash -n` on each), the row check on synthetic rows (8 tests), the harness tests (14) against a recording fake connection and the real lane on SQLite, `compile` and pyflakes on every file. The existing test files of the harness (about 80, mostly pytest fixtures) were not run: the laptop queue guard blocks the test runner; run them in CI or on the mini before any PR. The repo's pre-commit hooks that apply to `benchmarks/` (whitespace, end of file, line endings, secrets) ran at commit and passed; black and isort do not cover that folder.
