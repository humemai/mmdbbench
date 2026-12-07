# PG+AGE at sf10: the two OLTP cells that never ran (2026-11-14)

Two cells of the comparator pass were never run: `l2/sf10/pgage_graph/oltp` (relaxed) and `l2/sf10/pgage_graph/oltp strict`, PostgreSQL with Apache AGE, LDBC SNB interactive at scale factor 10, comparator pin `e85469273`. The mini STATUS says why (`qC01: l2/sf10/pgage_graph/oltp not run: censored at sf1, so censored here too (cap rule, DECISIONS #188)`, and `qC09: ... has no clean rep 1, rep 2 not run (rep 1 first)`). The sf1 cells it leaned on failed through our own harness defect (an unbudgeted untimed visited probe, `benchmark-failures-comparators-20261113.md` lines 41 to 65) and were rerun clean at n=3 by `repros/comparator-reruns-20261113/` (stages `qRC11` to `qRC33`, worktree `~/comprerun-wt` at `9559b02953631cdf0e983f32513d37e882ba3304`). The rule that skipped sf10 was triggered by that fault, so sf10 runs now. Rep 1 first, then reps 2 and 3 of a cell only after its own rep 1 is clean. Nothing here is installed or run. The kit of the sf1 rerun is copied and adapted, never changed.

## The cap, read from the rule (not guessed)

`benchmarks/experiments/cap_rule_2610.json` (DECISIONS #188: cap = min(tier cap, max(1800 s, 10 x the slower of ArcadeDB's and the median engine's pass-1 median of that cell))) gives `l2|sf10|oltp|` cap 8685 s and `l2|sf10|oltp|strict` cap 9031 s. The `run_cell` lines of `qC01`, `qC09` and `qC17` carry the same numbers, and they are what the other engines' sf10 cells ran with. The derived stage keeps those lines byte for byte, and `patch` refuses to build when the stage line and the rule disagree. So the answer to "same cap as the sf1 rerun or the rule's value for sf10" is: the rule's value for sf10 (8685 and 9031). The sf1 rerun used 3600 because the sf1 source lines carry 3600 (below the rule's 3675 and 3977, so by the formula the tier cap holds it at 3600); carrying 3600 to sf10 would give PG+AGE a smaller budget than every other engine got there, against "same resource caps for all" (DECISIONS #327). The principle is the same in both reruns: the cap is the source stage line, which equals the rule.

## What is in this folder

| File | What |
|---|---|
| `pgage_sf10.py` | the generator and the checks (stdlib only): `plan`, `patch`, `count`, `verify`, `hours`, `static`; ships to the mini as `pgage_helper.py` |
| `stage-pgage-sf10.sh` | `check`, `gen`, `static`, `install`, `verify`, `hours` |
| `pgage_driver.sh` | the mini driver (pattern of `leanov_driver.sh`): runs `qPG01`, `qPG02`, `qPG03` in order |
| `after_lean_then_pgage.sh` | the waiter (pattern of `after_oltp_then_study.sh`) |
| `generated/` | `gen` output on the real stage bytes: three stages, helper, `ORDER.txt`, `plan.tsv`, `SOURCES.sha256`, `HOURS.txt`, one `.diff` per stage |
| `SHA256SUMS` | of every file here, checked after the copy to the mini |

## The stages and the rows

| Stage | Source (sha256 in `SOURCES.sha256`) | Rep |
|---|---|---|
| `qPG01` | `qC01` | 1 |
| `qPG02` | `qC09` | 2 |
| `qPG03` | `qC17` | 3 |

Each stage holds the two exact lines `run_cell "l2/sf10/$BE/oltp" sf10 8685 "$BE" oltp ""` and `run_cell "l2/sf10/$BE/oltp strict" sf10 9031 "$BE" oltp "" "--durability strict"` (the loop over engines is the source's; a label filter at the top of `run_cell` lets only the two PG+AGE labels run). Same edits as the sf1 kit: the predecessor wait becomes a NOSTART guard on the go file (`~/PGAGESF10.go`), `exec < /dev/null`, `BENCH_CPU_DMA_LATENCY_US=10`, `REPO=$HOME/comprerun-wt` with a HEAD check instead of `git pull`, the pinned wheel read from the live checkout's `dist/`, `REPS=3`, an own rep-state file `~/rep-state-2026-11-e85469273-pgagesf10.tsv` (never seeded), and a row check before `finished`. Two differences from the sf1 kit:

- **Own rows file**: `RF` is `runs_page_e85469273_2611_pgagesf10.jsonl`, written to `~/comprerun-wt/benchmarks/experiments/results/`. It holds only the six possible run ids `l2_pgage_graph_oltp_sf10_r{1,2,3}` and `..._dstrict`.
- **A cap miss is a result, not an abort.** The row check accepts a clean row and a row whose error is exactly `timeout_after_8685s` (relaxed) or `timeout_after_9031s` (strict). Anything else (no row, another error, an out-of-memory kill) aborts the stage with no `finished` line, the driver stops, and the owner decides (a fault of ours is rerun, DECISIONS #327). A capped rep 1 means no rep 2 or 3 for that cell (the source's rep gate); the other cell is independent. If both are capped, `qPG02` and `qPG03` are skipped by the driver with a STATUS line.

## Hours (by script: `bash stage-pgage-sf10.sh hours`; the block below is checked against it by `static`)

<!-- HOURS BEGIN -->
| What | Hours |
|---|---|
| l2/sf10/pgage_graph/oltp | cap 8685 s = 2.41 h |
| l2/sf10/pgage_graph/oltp strict | cap 9031 s = 2.51 h |
| both cells, one rep, both at their cap | 17716 s = 4.92 h |
| worst case A: each rep 1 hits its cap, so reps 2 and 3 never run (rep gate); caps + 2 temperature gates (900 s each, the gate's own cap) + 1 stage allowance (600 s) | 20116 s = 5.59 h |
| absolute bound B: every rep of both cells runs to its cap (rep 1 just under it, reps 2 and 3 on it); 3 x caps + 6 gates + 3 stage allowances | 60348 s = 16.76 h |
| dead-man (PGAGE_MAX_HOURS): ceil(B) + 1 | 18 h |
<!-- HOURS END -->

The expected time is not estimated: the sf1 rerun ran both cells in `qRC11` in 4365 s, and sf10 has about ten times the data, so a cap miss at rep 1 is plausible; if it happens the whole job is case A. Case B is the upper bound used for the dead-man; the temperature gates and the stage allowance are allowances, not measurements.

## Marker contract for the waiter behind this one (the lane qualification chain)

The file is `~/stages-2611c/pgagesf10/DONE`. It is written once, atomically, by `after_lean_then_pgage.sh`'s EXIT trap, only after the driver and everything it started has ended, as one line `<ISO time> <outcome> driver_rc=<n>`; the outcome is `finished`, `stopped`, `deadman`, `cancelled`, `expired` or `failed` (existence is the signal, the word says whether the rows are complete). `~/stages-2611c/pgagesf10/ARMED` is written when the waiter is armed. Rule for the other waiter: ARMED present and DONE absent means pending or running, so do not start; start when DONE exists or ARMED does not. Arming removes an old DONE. A `kill -9` of the waiter leaves no DONE. Two more facts the lane waiter must know: (1) it must not start at the same event as this one, because its `busy()` does not name `pgage_driver` or `after_lean_then_pgage`; starting this waiter with the absolute path makes the guard of every other waiter see it as "a script under a campaign stage folder" and refuse while it is armed, but only the marker is a contract; (2) the lean rerun's driver writes no `done.list` (grep of `~/stages-2611c/leanov` finds none), so `qLN03 in done.list` never fires; this waiter reads the driver's STATUS lines (`qLN03 done`, `finished`, `STOP`, `STOPPED`, `REFUSED`) as well, like `after_lean_then_lanes.sh` does.

## Commands (run on the laptop; the worktree `~/comprerun-wt` is at `9559b0295` with no tracked change and no process using it, read on 2026-11-14, so it is reused; `check` repeats both tests)

```bash
export SSH_AUTH_SOCK=/run/user/1000/gcr/.ssh
cd $REPOS/humemai/arcadedb-embedded-python/.notes/bench/research
scp -rq pgage-sf10-oltp-20261114 mini:pgagesf10-kit                       # copies only
ssh mini 'cd ~/pgagesf10-kit && sha256sum -c --quiet SHA256SUMS && echo copy-ok'
ssh mini 'cd ~/pgagesf10-kit && bash stage-pgage-sf10.sh check'            # read-only; expect no problem (the go is only a note)
ssh mini 'cd ~/pgagesf10-kit && bash stage-pgage-sf10.sh gen && bash stage-pgage-sf10.sh static'   # writes only ./generated
ssh mini 'cd ~/pgagesf10-kit && less generated/qPG01.diff'                 # read the diff, as for qRC11
ssh mini 'cd ~/pgagesf10-kit && bash stage-pgage-sf10.sh install'          # NEW files in ~/stages-2611c/pgagesf10, starts nothing
# the owner's word (the go), then arm the waiter (absolute path on purpose):
ssh mini 'touch ~/PGAGESF10.go'
ssh mini 'cd ~/stages-2611c/pgagesf10 && setsid nohup bash ~/stages-2611c/pgagesf10/after_lean_then_pgage.sh > waiter.out 2>&1 < /dev/null & echo $! > waiter.pid'
ssh mini 'grep -a "PGAGE" ~/STATUS.txt | tail -n 5'                        # one line per step
# after DONE exists:
ssh mini 'cd ~/pgagesf10-kit && bash stage-pgage-sf10.sh verify'           # read-only; prints the landing input
```

Stop: `ssh mini 'touch ~/stages-2611c/pgagesf10/AFTER.cancel'` (nothing starts; DONE says cancelled) before it starts, `ssh mini 'rm ~/PGAGESF10.go'` after (the running cell finishes, no next stage). If the dead-man fires, check `docker ps` for a stale cell container.

## How the result lands

1. Copy the rows file from the mini and check it by hash: `scp -q mini:comprerun-wt/benchmarks/experiments/results/runs_page_e85469273_2611_pgagesf10.jsonl DIR/` and compare `sha256sum` with the line `verify` prints (`landing input: --rows ...`).
2. One more input of the landing script: `bash land_round2.sh --dry --out DIR --rows runs_page_e85469273_2611_pgagesf10.jsonl:e85469273:<SHA256> [--rows ...the others]` (`research/landing-round2-20261114/`; its `filter_rows.py` screens pin, instrument and lanes like any other rows file). The sf1 rerun rows (`runs_page_e85469273_2611.jsonl` in the same results folder) are a separate input and are not touched here.
3. A cell that ends in the cap needs no new mechanism. A row with `error` = `timeout_after_<cap>s` at the comparator pin is read by the exporter (`dbbench/experiments/export_web.py`, `_censored_cells`, with `BENCH_COMPARATOR_PIN=e85469273`) as a censored cell, and the table gets a declared absence of kind `censored` ("the cell exceeded the budget every engine had"), the page's 'not making it'. Today these two cells are declared censored by the cap rule at report time (no row, `_rule_censored`: "censored at sf1"); a landed row of either kind (`key in taken or key in clean`) takes the cell out of that fallback, so the page then shows the measured value or the row's own cap miss, not the stale sf1 claim. If rep 1 is clean and a later rep is capped, the exporter reads the cell as clean (`k not in clean`) and drops the failed rep: report the n it shows. The shift report of the landing will list both cells as changed; that is expected.

## Tests done (laptop, nothing executed from a generated stage)

`gen` and `static` on copies of the real stage bytes (sha256 equal to the mini's, read 2026-11-14); `bash -n` on all shell files; `compile()` and pyflakes on `pgage_sf10.py`; `patch` refuses a changed cap (tested by editing a copy); `count` and `verify` on synthetic rows (clean, capped, failed, gated). NOT tested: any real stage run, docker, the turbo gate, the real PG+AGE behaviour at sf10, the waiter against the real guard.

## Amendment 2026-11-15 15:22 KST: the verify rule for the memory profile was wrong, corrected after the third rep (written before the landing used the rows)

`stage-pgage-sf10.sh verify` (pgage_sf10.py) demanded that `server_cmd` and `mem_cap` of every sf10 row equal the sf1 rerun row's, and so failed all six rows at the end of the run. The sf10 rows are right and the check was too strict: PROTOCOL.md fits the PostgreSQL memory knobs to the tier's server cap (the cap is 8g at sf1 and 24g at sf10, dbbench experiments/l2_graph.py), and the rows show exactly that (shared_buffers, effective_cache_size, maintenance_work_mem and work_mem at three times the sf1 rerun row's, every other option equal, both durability classes). The rule is now: the cap is the tier's, each memory knob is the sf1 value times the cap ratio, every other option is equal (`tier_config_problems`; planted faults of a wrong cap, a 5GB shared_buffers, another wal size, the other durability, a missing command and an unscaled work_mem are all caught). Only `pgage_sf10.py` (the verify tool) changed; `generated/pgage_helper.py` is the copy the stages ran and stays as it was, so it now differs from `pgage_sf10.py`. No row, no stage script and no result was touched. All six rows verify OK on the mini.

Read, not fixed here: the PG+AGE image digest differs between the three reps (rep 1 ed361976c76b, rep 2 5b10b1f8ae62, rep 3 4d2c43e79e2d) and from the sf1 rerun image (6c5baaa0bb89), while `server_image_ref` and `engine_version` are equal in every row. Why it differs is not known. Only the rep 3 image still exists on the mini (`dbbench:pg-age`, created 2026-10-26 02:48 UTC, ID 4d2c43e79e2d), so the images of rep 1, rep 2 and the sf1 rerun cannot be compared with it any more. What is equal in every row is `engine_version` (the version string the server reports) and `server_image_ref` (the tag), so the PostgreSQL and AGE versions agree; whether the layers are identical is unverified. Landing note: say it in the provenance of these rows.
