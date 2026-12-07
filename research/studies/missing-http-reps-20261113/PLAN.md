# Missing HTTP reps 2 and 3 of seven served ArcadeDB cells (OPEN-ITEMS row 158)

Written 2026-11-13 from a read-only investigation on the mini (nothing written there, nothing killed, no benchmark run). Companion draft: `stage-catchup-reps.sh` in this folder (NOT installed, NOT run; `bash -n`, `compile()`, pyflakes and a laptop smoke of `gen` on copies of the real stage bytes only).

## 0. Answer

The hypothesis is right. In rep 1 of the four-arm pass the PostgreSQL-wire twin failed its settings check, the runner exited nonzero because 1 of its 3 cell-runs failed, the stage wrote `<label> TAB 1 TAB fail`, and the rep gate then refused reps 2 and 3 of the whole cell (lean and official included) with "has no clean rep 1, rep N not run (rep 1 first)". The generated chain's passes 2 and 3 skipped these cells for exactly that reason. The data of the lean and official series at rep 1 is clean (rc 0, no error).

Two corrections to the brief: the dates are 2026-11-07 (JVM, stages qV03 and qV04) and 2026-11-08 (native, qN03 and qN04), not 11-08 and 11-09; and there are 9 cells, not 7: the `search multipass` overlay of the dense server cell has the same single rep in `mp_rows_small_a3a5d1245_2611.jsonl`, which `tools/rows_audit.py` does not read.

## 1. Evidence

All STATUS line numbers are from `~/STATUS.txt` (105710 lines when read).

JVM, stage qV03 (pass 1, 2026-11-07), the first server cell (lines 94144 to 94151):

```
[1/3] l1tpc_arcadedb_server_oltp_clientlean_tpch1_r1 167.3s (0-11) -> ok
[2/3] l1tpc_arcadedb_server_oltp_tpch1_r1 180.3s (0-11) -> ok
[3/3] l1tpc_arcadedb_server_oltp_clientpgwire_tpch1_r1 6.9s (0-11) -> setting arcadedb.postgres.debug was requested as false and the engine runs False; ...
1 of 3 cell-runs FAILED
[2026-11-07T08:37:55+00:00] qV03: l1tpc/tpch1/arcadedb_server/oltp rep 1 failed, not repeating it
```

Every one-rep cell shows the same pattern: JVM oltp 94151 (08:37:55), oltp strict 94185 (08:48:47), olap 94218 (09:18:37), qV04 search 94333 (09:38:30), search multipass overlay 94366 (09:46:17); native oltp 95819 (2026-11-08T09:46:27), olap 95888 (10:42:47), qN04 search 96009 (11:17:27), multipass 96043 (11:35:25). Native oltp strict at 95846 to 95855 failed for another reason (`server_not_ready`, the strict native argv bug fixed by PR #574); it is the catch-up's strict stage (DECISIONS #268), not part of this plan.

The rows agree: in `fourarm-wt/<arm>/.../runs_page_a3a5d1245_2611.jsonl` each of the cells has three rep-1 rows: `lean_http` (rc 0), `arcadedb-driver` (rc 0) and the pgwire row with the settings error (no rc). `rows_audit.py` (needed one fix in a scratch copy: it lacks `import json, collections`) reproduced the 7 cells on fresh copies of the four files. The multipass rows (`mp_rows_small_a3a5d1245_2611.jsonl`, fourarm-wt) hold two clean rep-1 rows and one failed pgwire row for `arcadedb_dense_server` in both arms.

The skipped passes 2 and 3, same text each time, for pass 2 and pass 3 of the generated chain (the stage ids are those of `catchup/work/done.list`):

| Stage | Cells | STATUS lines | Time (UTC) |
|---|---|---|---|
| qV11 (jvm, pass 2) | tpch1 oltp, oltp strict, olap | 97325 to 97327 | 2026-11-09T11:28:25 |
| qV12 (jvm, pass 2) | dense search, multipass | 97417, 97418 | 2026-11-09T11:35:05 |
| qN10 (native, pass 2) | tpch1 oltp, oltp strict, olap | 98633 to 98635 | 2026-11-10T05:58:57 |
| qN11 (native, pass 2) | dense search, multipass | 98731, 98732 | 2026-11-10T06:09:19 |
| qV19 (jvm, pass 3) | tpch1 three cells | 99919 to 99921 | 2026-11-10T23:13:47 |
| qV20 (jvm, pass 3) | dense search, multipass | 100011, 100012 | 2026-11-10T23:24:00 |
| qN17 (native, pass 3) | tpch1 three cells | 101433 to 101435 | 2026-11-11T17:59:09 |
| qN18 (native, pass 3) | dense search, multipass | 101531, 101532 | 2026-11-11T18:10:23 |

The 2026-11-12 catch-up did not repair the HTTP series: its twin stages run `--clients pgwire` with their own rep-state `...-pgwire.tsv` (template lines 296 to 301 of `catchup/work/run/jvm/qV11.sh`), and its strict stages (own `...-native-strict.tsv`, `catchup_strict.py`) ran all clients but only for strict native cells. That is why native `oltp strict` at tpch1 has three HTTP reps and the PG-wire twins have three.

## 2. The gate and the smallest change

Gate code, in the generated stage (`~/stages-2611c/fourarm/work/run/jvm/qV03.sh`, lines 295 to 304; generator: `benchmarks/experiments/make_2611_stages.py` lines 1494 and 1525 to 1528 in the catch-up worktree):

```
REPSTATE=$HOME/rep-state-2026-11-$PIN-jvm.tsv                                   # line 295
rep_done() { grep -qxF -- "$1"$'\t'"$2"$'\t'ok "$REPSTATE" 2>/dev/null; }       # 296-298
rep_note() { printf '%s\t%s\t%s\n' "$1" "$2" "$3" >> "$REPSTATE"; }             # 299-301
rep_gate() { ...
  if [ "$PASS" -gt 1 ] && ! rep_done "$1" 1; then say "$ID: $1 has no clean rep 1, rep $PASS not run (rep 1 first)"; return 1; fi   # line 305
```

`run_cell` (lines 364 to 387) writes `rep_note ... fail` whenever the runner exits nonzero (lines 378 to 383) and, for pass 1, the STATUS line "rep 1 failed, not repeating it" (line 382). The only "do not repeat" marker is the absence of a `<label> TAB 1 TAB ok` line; there is no counter and no marker file (`CENSORED_AT` is in memory and only for timeouts). The lines that hold the cells back:

| File | Lines | Content |
|---|---|---|
| `~/rep-state-2026-11-a3a5d1245-jvm.tsv` (125 lines, last written 2026-11-11 13:55 UTC) | 24, 25, 26, 29, 30 | `<label> TAB 1 TAB fail` for oltp, oltp strict, olap, search, search multipass |
| `~/rep-state-2026-11-a3a5d1245-native.tsv` (109 lines, last written 2026-11-12 07:06 UTC) | 25, 27, 30, 31 (26 is native strict, not a target) | the same for oltp, olap, search, search multipass |

The smallest change is to give those labels a rep-1 `ok`. Two ways:

- A (smallest edit, not chosen): copy each file to `<file>.bak-20261113`, build `<file>.new` with the live content plus `<label> TAB 1 TAB ok` for the 5 JVM and 4 native labels (appending is enough: the gate greps for `ok` only, the `fail` lines can stay), check, `mv`; then rerun the live stages. Rejected, because the live harness `eb7c767d97` still fails the pgwire settings check, so every rerun of these stages writes a failed twin row, returns nonzero and marks rep 2 `fail` again, and it writes the live stage ids' `ALL-DONE` marker a third time.
- B (chosen, what the draft does): leave the live files untouched. A derived stage per generated stage of passes 2 and 3 (same pattern as `catchup_strict.py`) with (1) its own rep-state `~/rep-state-2026-11-a3a5d1245-<arm>-httpreps.tsv`, seeded with `<label> TAB 1 TAB ok` only after the rows prove rep 1 clean (headline and lean row, rc 0, no error, engine_commit a3a5d1245), (2) a label filter at the top of `run_cell` and `run_overlay` (after `local dur=${7:-}`), (3) `REPS=3` (the live value, so the runner command line equals the live one), (4) a new id (`qHV11` for `qV11`) and no predecessor wait. It runs in the catch-up worktrees at harness `defe8f18ac`, where the settings check is fixed, so the runner exits 0 and the rep-state is honest. The `.bak-<date>` copy applies to the `-httpreps` files if they exist already; `gen` makes it.

Cost of B: with `--clients all` (the only other choice is `pgwire`, so there is no HTTP-only switch) the PG-wire twin of each of these cells runs again. Its reps 2 and 3 already exist from the catch-up, so they would be duplicate rows with the same `run_id` (the native `oltp strict` tpch1 cell already has such duplicates: its catch-up twin stage and its strict stage both wrote pgwire rows). Whether landing de-duplicates by run_id is not read (OPEN-ITEMS row 142, item 2 left it open). Avoiding it needs a new harness commit (`--clients http`), which is a different pin: not drafted.

## 3. The command line of one cell for one rep

From the derived stage (tested with a stub runner on the real stage bytes; identical to the live stage's call except `$CLIENTS_ARG`, which is empty), run in `$REPO/benchmarks/experiments`:

```
env BENCH_TPC_SF=1 python3 runner.py --lanes l1tpc --scale tpch1 --backends arcadedb_server \
  --workloads oltp --tier paper --workers 1 --timeout 1800 --only-reps 2 --reps 3 \
  --results-file runs_page_a3a5d1245_2611.jsonl
```

| Choice | Flag |
|---|---|
| scale | `--scale tpch1` plus `BENCH_TPC_SF=1` in the env; dense: `--lanes l3d --scale small` with `BENCH_DENSE_DATA=/data/dense` |
| backend | `--backends arcadedb_server` (dense: `arcadedb_dense_server`) |
| build (jvm or native) | no flag: the worktree, its one wheel in `dist/` and the images the stage exports (section 4) |
| workload | `--workloads oltp` or `olap` (dense: `search`) |
| durability class | `--durability strict` as a CLI flag (default relaxed; an env variable is overwritten by the runner). Caps: oltp 1800 s, oltp strict 2809 s, olap 7326 s |
| rep | `--only-reps N` (the stage's PASS) with `--reps 3` |
| clients | `--clients all` (default) runs three jobs per call: `_clientlean`, the headline `arcadedb-driver`, `_clientpgwire`; `--clients pgwire` only the twin |
| rows | `--results-file runs_page_a3a5d1245_2611.jsonl` in the worktree's `results/` |

## 4. Worktree and environment (same engine pin for both arms)

| Item | JVM | Native |
|---|---|---|
| worktree for the new rows | `~/fourarm-catchup-wt/jvm`, HEAD `defe8f18ac7cef45799f03d627b73150693e3d80` (clean) | `~/fourarm-catchup-wt/native`, same commit |
| engine pin | `a3a5d124572608412aa187f9c4b290e071699473` (`a3a5d1245`), release 26.11.1 | same |
| wheel (the only file in `dist/`) | `arcadedb_jvm-26.11.1-py3-none-manylinux_2_28_x86_64.whl`, sha256 `fb88664a...b8934` | `arcadedb-26.11.1-py3-none-manylinux_2_28_x86_64.whl`, sha256 `3baccb35...c8c54` |
| server image | `ARCADEDB_SERVER_IMAGE=arcadedb-c25:a3a5d1245` | `ARCADEDB_NATIVE_SERVER_IMAGE=arcadedata/arcadedb@sha256:2a8460b1...af836d`, `BENCH_SERVER_BUILD=native`, `NATIVE_SERVER_EQUIV_SHAS=0f3bb223...` exported by the driver from the pins after the equivalence doc check |
| work dir | `C25_WORK=$HOME/engine-builds/fourarm-jvm` | `C25_WORK=$HOME/engine-builds/fourarm-native` |
| env the stage sets | `BENCH_CPU_DMA_LATENCY_US=10`, `BENCH_INSTRUMENT=2026-11`, `ARCADEDB_ENGINE_COMMIT=a3a5d1245`, `BENCH_DATA=$HOME/bench-data`, `BENCH_HOST=mini`, `BENCH_CPUSET=0-11`, `BENCH_GRAPH_SOURCE=ldbc`; needs `~/conf/go-arcadedb-2611` | same |
| pair proof (STATUS, column 0) | `PAIR VERIFIED a3a5d1245  jars=image+wheel+embedded-image  jvm=25  jpype=1.7.1  image=arcadedb-c25:a3a5d1245  embedded=dbbench:arcadedb-26.11.1-jvm  repo=~/fourarm-catchup-wt/jvm  wheel=.../arcadedb_jvm-26.11.1-...whl` (line 103734, 2026-11-12) | the same with `jvm=n/a  jpype=n/a  embedded=dbbench:arcadedb-26.11.1-native  repo=~/fourarm-catchup-wt/native` (line 104355) |

The live pins (`~/stages-2611c/fourarm/pins`, sha256 `9c1cd752...ab2ad`) equal `catchup/live-pins.sha256` today. The live harness pin is `eb7c767d97` (the rep-1 rows) and the catch-up's is `defe8f18ac`; `git diff eb7c767d97 defe8f18ac -- runner.py` changes only (a) the strict native `-D` token, (b) the Boolean readback of the settings check (the bug here), (c) the `--clients` filter. Nothing in the path of a relaxed or JVM-strict HTTP cell changes, but the pin of the three reps of the series then differs (rep 1 at `eb7c767d97`, reps 2 and 3 at `defe8f18ac`), as it already does for the twin and native strict rows: the paper's harness line must say so. The draft refuses unless both worktrees are at `defe8f18ac` with no tracked change, `dist/` holds exactly the pinned wheel, the images exist, and after each stage the STATUS lines contain `PAIR VERIFIED a3a5d1245 ... repo=$CWT/<arm>` and the first manifest's `runner_env` matches (as `catchup_driver.sh` `check_manifest`).

## 5. How the earlier catch-up was done, and where the new stage goes

- `~/stages-2611c/catchup/`: `catchup_driver.sh` (worktrees at the flag commit, generated stages at `--reps 5`, `FOURARM_CLIENTS=pgwire`, `run_stage` with a STATUS offset, `ALL-DONE` and `ABORT` checks, `done.list`, counts per pass), `catchup_strict.py` (the derived-stage pattern: anchors counted once, own rep-state file, `.new` then `os.replace`), `catchup_after13.sh` (waits for the live chain, runs the driver, hands over), `CATCHUP.go` (the go file, used and renamed).
- Handover lines of 2026-11-12: `CATCHUP finished` 22:37:34, `CATCHUP AFTER13 HANDOVER done: seq_relaunch49.sh ... started as pid 1916198` 22:37:37, `RELAUNCH HOLD: ~/stages-2611c/POST2.hold present, qC49 waits for the post2 rerun (max 172800 s)` 22:37:37, `POST2 WAITER handover seen` 22:38:16, `POST2 driver: jvm/qPV00` 22:38:16.
- The hold: `seq_relaunch49.sh` lines 4 to 14 loop `while [ -e "$HOLD" ] && elapsed < HMAX; sleep 60`, so the comparators start within 60 s of `post2_after_handover.sh` (`rm -f "$HOLD"` on rc 0; running as pid 2338309, so not to be edited) and in any case at 2026-11-14T22:37:37Z (hold line plus 48 h).
- State when read (2026-11-13 00:36 UTC): the post2 driver at stage 13 of 44 (`done.list` 13 lines, `qPV13` running, 118 min for 13 stages), `POST2.go` present, the waiter and `run_post2.sh` alive. Rough guess, not measured: 31 stages at the average 9 min is about 4.7 h more.
- The draft inserts the new stage after post2 and before the comparators by re-creating `POST2.hold` right after the waiter removes it (`arm` polls the hold every 0.2 s during the last post2 stage; the relaunch loop checks every 60 s, so the window is well under 1 percent). If it loses the race it runs nothing and says `LOST THE HOLD RACE`; the owner then decides (the comparators are a timed job; nothing runs beside it). A race-free alternative that is the owner's call: stop the idle hold loop (pid 1916198, no cell in flight) and start a copy of `seq_relaunch49.sh` that also waits for a second hold file. The new stage ends by removing the hold it created (`HTTPREPS finished` ... `hold released`) and on any failure KEEPS it until its own deadline; `arm` refuses when the 10 h estimate would pass the hold's expiry.

## 6. Time estimate (an ESTIMATE from measured stage durations, not a measurement)

Method (script `est.py`, from the `[n/m] <run_id> <s>s ... -> ok` lines in STATUS): per rep, the sum of the lean and the official job of each cell in the original pass 1 (JVM 2026-11-07, native 2026-11-08), plus 2 min per stage (images, pair check; the catch-up stage qV11 took 20 min for 18.7 min of cells) and 1 min of temperature-gate wait per cell (0 to 131 s in the catch-up). The band is x0.8 to x1.3 because the twin cell times drifted between reps by up to 1.3x (JVM olap twin 535.9 s, 628.4 s, 719.1 s). Two reps, both arms, eight stages in the order pass 2 jvm, native, pass 3 jvm, native.

```
pass-1 lean+official seconds per rep (original chain, sum of the two HTTP jobs)
  jvm {'oltp': 347.6, 'oltp strict': 644.6, 'olap': 1781.8, 'search': 466.1, 'search multipass': 459.3}
  native {'oltp': 518.5, 'olap': 2994.7, 'search': 1102.0, 'search multipass': 1055.5}
twin (pgwire) mean seconds per rep, reps 2 and 3 of the catch-up {'jvm': {'oltp': 168.8, 'oltp strict': 322.0, 'olap': 673.8, 'search': 237.6}, 'native': {'oltp': 254.6, 'oltp strict': 412.6, 'olap': 1513.6, 'search': 531.6}}
jvm: cells 54.0 min + overhead 8.0 min = 62.0 min per rep
native: cells 76.9 min + overhead 7.0 min = 83.9 min per rep
both arms, one rep: 146 min; two reps: 292 min = 4.9 h; band x0.8 to x1.3: 3.9 to 6.3 h
multipass overlays (lean+official, two reps, both arms): +50 min = +0.8 h
pgwire twin run again (duplicates, --clients all), two reps, both arms: +123 min = +2.1 h; total 6.9 h, band 5.5 to 9.0 h
```

So the seven cells with the HTTP clients only would take about 4.9 h (3.9 to 6.3 h); with the PG-wire twin running again, which `--clients all` cannot avoid, about 6.9 h (5.5 to 9.0 h); the two multipass overlays add 0.8 h. OPEN-ITEMS row 158's "1 to 2 h" is too low by this measure (the olap cells alone take 30 and 50 minutes per rep for the two clients).

## 7. Order of use (the draft's header says the same)

1. `check` (read-only), `gen` (derived stages in `~/stages-2611c/httpreps/work/run`, the two `-httpreps` rep-state files with a `.bak-<date>`, one STATUS line); read the derived stages with `diff` against `catchup/work/run`.
2. The user decides: the twin duplicates (section 2), the multipass overlays (`HTTPREPS_MULTIPASS=1`), the hold takeover, and writes `~/HTTPREPS.go`.
3. `arm` (waits for post2 to end, takes the hold, runs) or, after post2 and before the comparators, `run`.
4. After `HTTPREPS finished`: land the rows (`land_stage.py` with both catch-up directories as sources), re-run `rows_audit.py` (fix its imports) and read the strict native, deep10m and multipass rows. The wear-tracker session should hear of the new ids `qHV..`/`qHN..` (the TEMP GATE line is unchanged).

## 8. What I could not determine

- Whether landing and `merge_campaign.py` de-duplicate the twin rows by `run_id` (decides how bad the duplicates of section 2 are).
- Whether the runner's exit code is nonzero exactly when a cell-run fails (inferred from the STATUS order "1 of 3 cell-runs FAILED" then "rep 1 failed"; the runner's `main` end was not read).
- The post2 end time (guess in section 5), and whether the relaunch loop runs with the default `POST2_HOLD_MAX_S` (read from its source, not from `/proc/<pid>/environ`).
- Whether the live passes 4 and 5 will run these labels: this plan leaves the live rep-state files untouched, so they stay gated.
- `arm` and `run` were not run anywhere (no mini access to write, no second host); `gen`, the label filters (stub runner), the post2 and timed-stage process detection (`ps` awk on the mini, read-only) and `check` (laptop, read-only, STATUS unchanged) were tested.

## 9. Follow-up: run the new stages inside the post2 driver (append to ORDER.txt) instead of re-creating the hold

Question: could the new stages be APPENDED to `post2/ORDER.txt` (with NEW stage files in `post2/<arm>/`) instead of `arm` re-creating `POST2.hold`? Yes, and it is the better way. The draft is `stage-catchup-reps-v2.sh` (v1 is unchanged). Read-only on the mini; the rest on copies on the laptop.

1. Does `while read ... done < ORDER.txt` pick up appended lines? Yes (bash 5.3.9 on the mini and on the laptop). Evidence: `/proc/1916870/fdinfo/0` of the running driver says `pos: 345`, which is exactly the 14 lines of qPV00 to qPV13 (20 + 13 x 25 bytes), so bash leaves the offset right after the line it took and reads nothing ahead. Laptop tests with a copy of the loop: a line appended while an earlier item runs is read; a line appended while the LAST item runs is read; a line appended after the loop reached EOF is never read (the driver then writes `POST2 driver finished` and the waiter removes the hold). So the one rule is: append only while a post2 stage runs (the draft refuses otherwise). Also tested: the driver gives every stage `ORDER.txt` as stdin (no redirect on `bash "$HERE/$item.sh"`), and a stage that reads stdin eats the next lines, so the derived stage starts with `exec < /dev/null`. An ORDER.txt without a final newline would glue the new line to the last one (it ends with `\n` today; checked).
2. What the driver needs from an item: the file `post2/<build>/<id>.sh`, a `] <id> finished` line in the last 200 STATUS lines, then it appends `<build>/<id>` to done.list (restartable: items in done.list are skipped). No finished line: `POST2 STOPPED at <item>` rc 4, and the waiter keeps the hold. The driver accepts a stage whose cells failed (it only greps `finished`), so the derived stage runs the row check itself before `finished` and ABORTs without that line when a planned cell has no clean headline and lean row. The driver's environment (`POST2_GO` only) has neither `C25_WORK` nor `NATIVE_SERVER_EQUIV_SHAS`, which the catch-up driver exported and `verify_native_server_image.sh` needs: the derived stages export them themselves (the native one from the live pins).
3. Other watchers. `POST2 WAITER` and `seq_relaunch49.sh` never read ORDER.txt: the hold goes away only when the driver ends rc 0, i.e. after the last appended item, so there is no race at all. The Tower collector (`src/controlplane/collectors/mini_queue.py` on origin/main) reads ORDER.txt and done.list with `_ITEM = ^(jvm|native)/(q[A-Z]+[0-9]+)$` (`jvm/qHV11` matches), and the script header with `^# (q[A-Z][A-Z]*[0-9][0-9]*)\. `. I ran its `Reader.plan` on a copy of the real ORDER.txt and done.list plus 8 appended items: pending jobs 31 to 39, the 8 appear, and with the old header comment it would note `the header names qV11, not used` for each (so the derived stage renames the header to the new id: no note). Its START and finished patterns only cover the families `q[VN]` and `qP[VN]`, so the `qH..` stages show no estimate hours; nothing breaks.
4. Recommendation: v2. v1 `arm` has a window (the relaunch loop checks every 60 s, `arm` re-creates the hold within 0.2 s: about 0.3 percent) in which qC49 starts beside nothing but ahead of the new stages, and the new stages then wait behind about 32 comparator stages or run beside a timed job. v2 has no such window; its failure modes are (a) a line appended in the milliseconds around the last item's end is never read (the guard requires a running post2 stage; `verify` and STATUS show it; the hold is gone and the comparators start), (b) a failing new stage stops the driver after all 44 original items, hold KEPT until its own deadline (2026-11-14T22:37Z), the parent decides, (c) the derived stages are new files in `post2/<arm>/` and 8 more lines in ORDER.txt (the user's go for an append must be explicit: `POST2.go` covered the 44 items). The minimal change from v1 is the file `stage-catchup-reps-v2.sh`: modes `check|gen|append|verify` (no `arm`, `run`, hold handling), the derived-stage patches above plus `httpreps_helper.py` written by `gen`, an all-or-nothing install of the stage files (`.new`, check, `mv`), one `printf >>` of the block, and a read-only `verify`.

Tested on the laptop: `bash -n`, `compile()`, pyflakes, `gen` on the real stage bytes (anchors once, native equivalence SHA taken from the pins), the derived stage tail with a stub helper (rc 0 gives `finished`, rc 1 gives `ABORT` and no `finished`), and `append` against a fake driver (a copy of `run_post2.sh`, two stub stages): appended during the first stage, the driver ran all 8 items in order and wrote done.list; a second append, an append after the driver ended, and an append with no `native/` directory (nothing left behind) were all refused. The preflight was skipped in that test through a test-only hook (`HTTPREPS_TEST_NO_PREFLIGHT=1`, which logs a STATUS line; never set it on the mini). Not tested: the real post2 driver, the real stages, the hold.
