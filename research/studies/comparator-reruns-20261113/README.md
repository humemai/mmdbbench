# Comparator reruns at n=3: three PG+AGE cells and their controls (2026-11-13)

Scope, by the owner's decision of 2026-11-13: rerun ONLY the three PG+AGE cells that failed for harness reasons, at n=3, with the caps the original stage lines carry, rep 1 first. Every other failed comparator cell stays reported as capped. Nothing here is installed or run. Facts read on the mini are in `PREFLIGHT.md`; the plan behind the harness fix is `PLAN.md`.

| Cell (rep-state label) | Cap (s) | Source stages (pass 1, 2, 3) | Derived stage |
|---|---|---|---|
| `l2/sf1/pgage_graph/oltp` and `... oltp strict` | 3600 and 3600 | `qC01`, `qC09`, `qC17` | `qRC11`, `qRC21`, `qRC31` |
| `l2/sf1full/pgage_graph/olap` | 7200 | `qC07`, `qC15`, `qC23` | `qRC12`, `qRC22`, `qRC32` |
| control: `l1tpc/tpch1/sqlite/oltp` and `l1tpc/tpch1/postgres/olap` | 1800 and 7326 | `qC03`, `qC11`, `qC19` | `qRC13`, `qRC23`, `qRC33` |

The control group is a second group of the same patch function (same source family, same anchors). Its only extra edit is `RF="control_${PIN}_2611.jsonl"`, so its rows go to `control_e85469273_2611.jsonl` (the runner's `--results-file`, a bare name) and never to a `runs_page_*` file. Both control cells live in `qC03` and its pass twins (documents, small tier).

## What is in this folder

| File | What |
|---|---|
| `stage-comparator-reruns.sh` | `check`, `gen`, `append [--apply]`, `verify` |
| `static_check_generated.py` | parses the derived stage text against the source stage text, runs nothing |
| `generated/` | `gen` output on the real stage bytes: 9 stages, `comprerun_helper.py`, `plan.tsv`, `ORDER.block`, `SOURCES.sha256`, one `.diff` per stage |
| `PREFLIGHT.md` | read-only facts from the mini and what blocked |

## Status (2026-11-13 13:57 KST): QUEUED on the mini

The blocker is resolved. `RERUN_SHA` is `9559b02953631cdf0e983f32513d37e882ba3304`, the branch `bench/comparator-reruns-2611-on-4272386` (pushed): the two commits of PR 596 cherry-picked onto the comparators' harness commit `4272386cfa`, six files of diff, which the diff-scope guard accepts. On the mini, with the real HOME and `COMPRERUN_PY='uv run --no-project --python 3.12 python -I'`: worktree `~/comprerun-wt` at that commit, `check` found only the missing go file, `gen` and the static check gave 9 of 9 OK, the diff of `qRC11` was read, `~/COMPRERUN.go` was written and `append --apply` installed nine stages in `post2/comp/` and appended nine lines to `post2/ORDER.txt` (52 to 61 lines, final newline kept). `generated/` here is a copy of the mini's. Next: after the driver has run them, `verify`. The decision is DECISIONS #316.

## What a derived stage changes (anchors counted once on the real bytes, `.new` then `mv`, `bash -n`)

- Header and `ID` become the new id; the predecessor wait becomes a NOSTART guard on `~/COMPRERUN.go`; `exec < /dev/null`.
- `BENCH_CPU_DMA_LATENCY_US=10` is exported (the sources got it from their launcher, the kept rows ran at 10).
- `REPO=$HOME/comprerun-wt`; `git pull` becomes a check that its HEAD is the 40-hex `RERUN_SHA` and that no tracked file changed, with the HEAD printed to STATUS (`<id>: harness HEAD <sha> in ...`). The pinned wheel is read from the live checkout's `dist/` (gitignored, not in a worktree), same sha256 check as the source.
- `REPS=3`; `REPSTATE=~/rep-state-2026-11-e85469273-comprerun.tsv` (own file, never seeded: rep 1 really runs, reps 2 and 3 only after rep 1 is clean, the source's `rep_gate`).
- A label filter at the top of `run_cell` and `run_overlay`, and a row check before `finished`: a planned cell without a clean headline row at its rep (rc 0, no error, `engine_commit` e85469273, instrument 2026-11) aborts the stage with no `finished` line, so the post2 driver stops and the hold stays.
- Unchanged: `SHA=e854692736b...`, `BENCH_INSTRUMENT=2026-11`, `BENCH_CPUSET=0-11`, the temperature gate, the image build and pin checks, and every `run_cell` line, so every cap (asserted equal to the source, and the three caps asserted against 3600, 3600, 7200).

## Commands (reference; steps 1 to 3 were run on 2026-11-13 by the parent session)

```bash
export RERUN_SHA=<40-hex head of the branch cut from 4272386cfa>     # used by every step below

# 1. objects only: no checkout, no pull, the live HEAD and tree do not move
git -C ~/repos/humemai/arcadedb-embedded-python fetch origin <that branch>
git -C ~/repos/humemai/arcadedb-embedded-python worktree add --detach ~/comprerun-wt "$RERUN_SHA"
git -C ~/comprerun-wt rev-parse HEAD                                  # must print $RERUN_SHA

# 2. this folder to the mini (from the laptop): scp -r <this folder> mini:~/comprerun
cd ~/comprerun
bash stage-comparator-reruns.sh check                                 # read-only; expect only the go-file problem
bash stage-comparator-reruns.sh gen                                   # writes only ./generated, refuses a changed source stage
python3 -I static_check_generated.py ~/stages-2611c generated "$RERUN_SHA"   # parse-only, 9 x STATIC OK
less generated/qRC11.diff                                             # read the diffs

# 3. the go, then the append (needs a post2 stage running right now)
touch ~/COMPRERUN.go
bash stage-comparator-reruns.sh append                                # prints the exact files and the one printf line; writes nothing
bash stage-comparator-reruns.sh append --apply                        # 9 new files in post2/comp/ and ONE printf >> post2/ORDER.txt

# 4. after the driver has run the items
bash stage-comparator-reruns.sh verify                                # read-only
```

Order of the appended block (rep-major): `comp/qRC11 qRC12 qRC13`, then `qRC21 qRC22 qRC23`, then `qRC31 qRC32 qRC33`. The driver runs them after its last item, the waiter removes `POST2.hold` only when the driver ends rc 0, so qC49 cannot start between them.

## How to stop

`rm ~/COMPRERUN.go`. A stage that has not started then prints NOSTART and exits without a `finished` line, so the driver stops at that item (`POST2 STOPPED`, rc 4) and the hold stays until its own deadline (2026-11-15T07:37:37+09:00 by the STATUS hold line). A stage already running is not touched; stopping a running cell is the owner's own action.

## What to expect

- A cell that fails again (a timeout at the unchanged cap, for example the canary `l2/sf1/pgage_graph/oltp` in `qRC11`) writes `fail` for rep 1 in the own rep-state file, the row check aborts the stage, and the driver stops there with the hold kept. Reps 2 and 3 of that cell never run. That is the intended rep gate; the parent decides what next.
- Wall time, my arithmetic from the PLAN figures: expected about 4.1 h per pass (1.0 + 1.0 + 2.0 + 0.14 control), about 12.4 h for three; worst case by caps 6.0 h per pass. `check` compares a 15 h estimate against the hold deadline and prints the margin.
- `verify` checks `done.list`, the `harness HEAD` STATUS lines, the worktree HEAD, a clean row for every cell at every rep, the row fields (DMA 10, cpuset 0-11, host mini) and the manifest `runner_env` against fixed values and against the kept rows' manifest, that no control row sits in the runs file, and prints control against kept medians (informational; the FAIRNESS F9 verdict is the owner's). Landing is not this script's job; the control file is never landed.

## Known differences from the source stages, none of them in an argument or cap

`cell_cost_check` finds no rows in the fresh worktree and does not score the projection (rc 2, no abort; the source stage scored from the live checkout's rows). `build_images.sh` runs again from the worktree; its Dockerfiles equal the comparators' commit by the diff-scope guard. Items sit under `post2/comp/`, which the Tower collector's `jvm|native` pattern does not list (no estimate shown). `COMPRERUN_PHASE_TS=1` at `gen` also exports `BENCH_PHASE_TS=1` (log text only, default off).

## Tests done (laptop, nothing executed from a generated stage)

`bash -n` on the script and on all nine derived stages; `compile()` and pyflakes on the embedded helper and on `static_check_generated.py`; `check` and `gen` on copies of the real stage bytes (sha256 equal to the mini's); `static_check_generated.py` on the output (9 x OK: every removed and added line is an allowed edit, run_cell lines equal to the source, labels and caps resolved); the scope guard on a scratch git repo (refuses a change to `runner.py`, accepts `l2_graph.py` plus `test_*.py`, and refuses the real PR head); `append` print and `--apply` on a scratch queue with a fake `ps`, the second append refused; `verify` on synthetic rows. NOT tested: any real stage run, docker, the turbo gate, the post2 driver, real PG+AGE behaviour.
