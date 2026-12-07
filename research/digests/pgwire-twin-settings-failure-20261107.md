# PG-wire twin settings-check failure on the mini four-arm pass (2026-11-07)

Read-only diagnosis. Harness commit eb7c767d97 (mini worktrees ~/fourarm-wt/jvm and /native). `git diff eb7c767d97 HEAD --stat` in wt-bench-import shows only PAGE-SPEC.md, export_web.py and test_page_disclosures.py, so runner.py is the mini's runner.py. Engine at a3a5d12457 (26.11.1).

## 1. The comparison that fails

Full message (from runs-20261107T083200Z.csv, cell l1tpc_arcadedb_server_oltp_clientpgwire_tpch1_r1, identical in all five failures):

```
setting arcadedb.postgres.debug was requested as false and the engine runs False; setting arcadedb.postgres.quotedIdentifiers was requested as true and the engine runs True; arcadedb.postgres.debug was written as false and the engine runs False; arcadedb.postgres.quotedIdentifiers was written as true and the engine runs True; the cell is not the one we specified
```

Cause: a type mismatch, not a value mismatch. Chain of events:

- `PGWIRE_SERVER_SETTINGS` (runner.py ~4572) writes `arcadedb.postgres.debug=false` and `arcadedb.postgres.quotedIdentifiers=true` as `-D` tokens, so the requested values are the strings `"false"` and `"true"`.
- `arcadedb_settings_readback` (runner.py:3082) reads `GET /api/v1/server?mode=default` and does `listed.update({x["key"]: x["value"] ...})` after `json.load`.
- The engine: `GetServerHandler.exportSettings` does `map.put("value", cfg.publishableValue(srvCfg.getValue(cfg)))`, and `GlobalConfiguration.publishableValue` returns the `Object` unchanged (a `Class` becomes its name, hidden settings become `*****`). `POSTGRES_DEBUG` and `POSTGRES_QUOTED_IDENTIFIERS` are `Boolean.class`, so the JSON carries `false` / `true` (JSON booleans), and `json.load` gives Python `False` / `True`.
- `setting_matches` (runner.py:2994) compares `str(have) == str(want)`: `"False" != "false"`. It fails for both settings, in `settings_problems` (generic path, line 3004) and again in `pgwire_settings_problems` (line 3267), hence the four clauses in the message.
- The saved rows confirm it: `server_settings` holds `'arcadedb.postgres.debug': False` (Python bool, repr `False`), `'arcadedb.postgres.quotedIdentifiers': True`, while port, host and ssl are strings and `queryMaxRows` is the int `1000000` (str matches). There is no second requested value that really differs. The strings are not a normalization the engine does either: every other twin setting matches.

Why this was never seen before: the headline and lean arms request only `arcadedb.server.mode`, `httpIncomingHost`, `httpIncomingPort` (strings) and `txWalFlush` (int). No Boolean setting was ever requested, so `setting_matches` had no boolean case. The unit test `test_a_setting_the_engine_does_not_list_or_reports_otherwise_fails_the_twin` (test_pgwire_twin.py:255) builds its `listed` dict from the `-D` token strings, i.e. it feeds `"false"`, which the engine never sends. It could not catch this.

## 2. Pass versus fail: there is no pass

The premise that some pgwire cells passed is a misreading. The rows file has exactly 4 pgwire rows in runs_page_a3a5d1245_2611.jsonl (arcadedb_server 3, arcadedb_dense_server 1) and all four are error rows (all carry the message above), plus 1 error row in mp_rows_small_a3a5d1245_2611.jsonl (the overlay). Every attempt fails, at the same step (readback, about 7 s after the container starts, before the client). Sibling cells in the same job list (clientlean and the headline) are `ok`, which is where the impression of "some passed" comes from.

The laptop dry run (`dry_laptop.sh --run`, qV04 micro, per DESIGN.md) is reported as passing its pgwire twin. I could not reproduce or explain that from here: nothing in the code path above is host dependent, and the engine at this commit sends JSON booleans. Candidates to check (not done, read-only scope): the dry run used a local engine or image whose `/server` reply stringifies booleans, the twin job was not built at micro scale in the way the note says, or the readback fell back to `listed={}` (the readback swallows exceptions and then `have is None` would make `pgwire_settings_problems` fail, so that is unlikely). Treat the dry-run pass as unexplained until its log is read.

Every pgwire attempt so far (STATUS.txt lines):

| STATUS line | Stage | Cell | Rep | Time | Outcome |
|---|---|---|---|---|---|
| 94146 | qV03 | l1tpc_arcadedb_server_oltp_clientpgwire_tpch1_r1 | 1 | 6.9 s | FAILED, settings |
| 94180 | qV03 | l1tpc_arcadedb_server_oltp_clientpgwire_tpch1_r1_dstrict | 1 | 6.8 s | FAILED, settings |
| 94213 | qV03 | l1tpc_arcadedb_server_olap_clientpgwire_tpch1_r1 | 1 | 6.7 s | FAILED, settings |
| 94328 | qV04 | l3d_arcadedb_dense_server_search_clientpgwire_small_r1 | 1 | 6.8 s | FAILED, settings |
| 94361 | qV04 (multipass overlay) | l3d_arcadedb_dense_server_search_clientpgwire_small_r1 | 1 | 6.7 s | FAILED, settings |

Why the lane or class does not matter: the failing check runs for every cell that has `http_client == pgwire` (runner.py:3736), before any lane-specific code; strict durability (`dstrict`), oltp versus olap and dense versus tabular make no difference. The order of the settings in the readback does not matter either: `settings_problems` iterates sorted keys and `pgwire_settings_problems` iterates the tokens; both fail on the two boolean keys.

## 3. Minimal fix and test

File: `benchmarks/experiments/runner.py`, function `setting_matches` (line 2994). Add before the `str(have) == str(want)` line:

```python
    if isinstance(have, bool):   # the HTTP reply carries a Boolean setting as a JSON boolean: json.load gives True, the -D token says "true"
        have = "true" if have else "false"
```

This keeps the row's recorded `server_settings` untouched (still Python bool, as measured), fixes both callers (`settings_problems` at 3010 and `pgwire_settings_problems` at 3278), and a real difference still fails (False versus `true` is a mismatch).

Verification: I copied eb7c767d97's benchmarks/experiments to the scratchpad (`/tmp/claude-1000/-home-tk-repos-humemai/28458d0d-3dbd-4387-b9f0-4e185dd17555/scratchpad/exp`, not the harness tree) and ran the new test body there as a script. Current code: both functions return the two bool problems (the exact production message). With the patch: both return `[]`, and flipping either value to the wrong one still reports a problem. The laptop hook blocks pytest, so I did not run the pytest wrapper; the body below is what the checking script ran.

Test to add to `benchmarks/experiments/test_pgwire_twin.py` (after `test_a_setting_the_engine_does_not_list_or_reports_otherwise_fails_the_twin`):

```python
def test_a_boolean_the_engine_reports_as_a_json_boolean_is_the_value_written():
    """GET /api/v1/server?mode=default sends a Boolean setting as a JSON boolean (GlobalConfiguration.publishableValue returns the Object), so json.load
    gives Python True/False, whose str() is 'True'/'False', not the 'true'/'false' of the -D token. The first mini pass failed every twin cell on it."""
    listed = {t.split("=", 1)[0]: t.split("=", 1)[1] for t in runner.PGWIRE_SERVER_SETTINGS}
    listed.update({"arcadedb.postgres.debug": False, "arcadedb.postgres.quotedIdentifiers": True,
                   "arcadedb.postgres.queryMaxRows": 1000000, "arcadedb.postgres.port": "5432"})
    assert runner.pgwire_settings_problems(listed) == []
    asked = {"arcadedb.postgres.debug": "false", "arcadedb.postgres.quotedIdentifiers": "true"}
    assert runner.settings_problems(listed, asked) == []
    assert runner.pgwire_settings_problems(dict(listed, **{"arcadedb.postgres.debug": True}))          # a real difference still fails
    assert runner.settings_problems(dict(listed, **{"arcadedb.postgres.quotedIdentifiers": False}), asked)
```

It fails on the current code (first assert returns two problems) and passes with the fix. The existing tests keep passing (string `listed` values are untouched). Also worth doing in the same commit: make the existing `listed` in the plugin test carry a JSON-typed value so the next boolean cannot hide.

## 4. Consequence for the paper pass

Where the twins sit (DESIGN.md line 128, `pgwire_twin_check.py`; they are not text in the stage scripts, `grep clientpgwire` in the generated qV/qN scripts finds nothing, they are built in `runner.build_jobs`): small tier only.

| Stage (jvm) | Stage (native) | Twin cells per stage |
|---|---|---|
| qV03, qV11, qV19 (l1tpc tpch1, small tier) | qN03, qN10, qN17 | 3: oltp relaxed, oltp strict (`_dstrict`), olap (`arcadedb_server`) |
| qV04, qV12, qV20 (l3d small, dense) | qN04, qN11, qN18 | 1 cell (`arcadedb_dense_server` search), run twice per stage: main and the multipass overlay |

Missing sensitivity rows if nothing changes (every attempt fails at the readback, as seen on the JVM chain; the native chain uses the same readback code and the same `/server` handler, so I expect the same failure, not yet observed because its stages have not run):

- Per chain per pass: 4 twin cell classes (oltp relaxed, oltp strict, olap, l3d search) and 5 attempts including the overlay.
- Passes 1 to 3, per chain: 12 twin rows (4 x 3) plus 3 overlay rows; both chains: 24 twin rows plus 6 overlay rows. Each is recorded as an error row, not silently dropped (twin rows are marked failed with a reason, DECISIONS #237 amendment 2), so the page would show 30 failed twin rows and no pgwire sensitivity numbers.
- The loss in time is small (about 7 s per attempt) but it also saves the estimated 0.85 to 1.2 h per pass per chain, so the pass gets shorter, not longer.
- The headline and lean-twin rows are unaffected. Within a pass the failed cell is "not repeating it", so there are no retries; each later pass retries and fails the same way.
- Already burned: pass 1 of the JVM chain, qV03 and qV04 (rep 1, 4 rows plus 1 overlay row).

When a fix could apply. `run.sh` constraints I read (~/stages-2611c/fourarm/run.sh and pins):

- `pins` carries one `HARNESS_SHA` (eb7c767d97...); the worktree helper `wt()` (run.sh:175-185) creates `$WT_ROOT/<build>` at that SHA only when the directory is absent, and `refuse`s when the existing worktree HEAD is another commit. Each stage script checks `git rev-parse HEAD == hsha` at its start. So a new harness commit cannot go into the running pass 1-3 (no pin bump while stages run, and the worktree is at the old SHA).
- Different SHAs per phase are possible in principle: `--passes 4` and `--passes 5` take their own work dir (`work-p4`, `work-p5`), go file and deadline (`DEADLINE_P4`, `DEADLINE_P5`), and the phase gate is only `FOURARM finished: ... (passes 1-3)` in STATUS (line 169). But `PINS`, `WT_ROOT` and `FOURARM_TREE_JVM`/`NATIVE` are env-overridable: a phase 4 with `FOURARM_PINS=<pins with the new HARNESS_SHA>` and a fresh `FOURARM_WT_ROOT` (new worktrees at the new SHA, each needs its own dist/ wheel since the manifest check requires ARCADEDB_WHEEL under a "fourarm" path) would pass the checks. With the default WT_ROOT, a changed HARNESS_SHA is refused. I did not test this; it needs a dry run (`--gen-only`) on the mini by the parent.
- Rows land in `runs_page_a3a5d1245_2611.jsonl` keyed by the engine pin, not the harness SHA, so a later-phase pgwire row would sit with the rest. Whether the page or the pass manifests record the harness SHA per row, and so would show two SHAs in one table, I did not check: the parent should read that before choosing (DECISIONS: "land changes before the campaign, a mid-run change splits rows"; here the twin is a sensitivity row, and the change is a comparison of a readback value that cannot change measured numbers).

Options for the parent (information, not a decision):

1. Commit the fix now, apply it at phase 4 (and 5) only via a new pins file and WT_ROOT. Twin rows exist for passes 4 and 5 only (2 of 5 passes per cell class), so a twin has n=2 per cell. n=2 is below the repetition standard for a sensitivity claim; for the page, twin rows would be reported with their n.
2. Same fix, plus a twin-only catch-up run after the pass for passes 1 to 3 (the 4 cell classes x 3 reps x 2 chains, about 1 h per pass per chain by the #563 estimate, about 6 h total): it needs the generator to emit a stage that runs only the `http_client == pgwire` jobs. I did not check whether one exists. Rows would then carry the later harness SHA and date.
3. Restart the pass at the new HARNESS_SHA: loses about 0.2 of one pass and every stage already finished on the JVM chain (qV00 to qV04 at the time of this note, plus whatever finished since); not recommended for a failure that costs only the sensitivity rows.

Lowest-cost recommendation from the evidence: option 1 or 2 depending on what the page needs for the twin, with the unit test and fix landed as one harness PR (no repin is needed for the running pass, which keeps running at eb7c767d97 and records its 30 failed twin rows as the explanation).

## Files read

- $BUILD_SCRATCH/wt-bench-import/benchmarks/experiments/runner.py (setting_matches 2994, settings_problems 3002, arcadedb_settings_readback 3082, pgwire_settings_problems 3267, PGWIRE_SERVER_SETTINGS ~4572, PGWIRE_CLIENT branch 3736)
- $BUILD_SCRATCH/wt-bench-import/benchmarks/experiments/test_pgwire_twin.py (line 255)
- engine a3a5d12457: server/src/main/java/com/arcadedb/server/http/handler/GetServerHandler.java (exportSettings, lines 314-340), engine/src/main/java/com/arcadedb/GlobalConfiguration.java (POSTGRES_DEBUG, POSTGRES_QUOTED_IDENTIFIERS as Boolean.class; publishableValue at 4883)
- mini: ~/STATUS.txt lines 94146 to 94365, results/runs_page_a3a5d1245_2611.jsonl, results/mp_rows_small_a3a5d1245_2611.jsonl, results/runs-20261107T083200Z.csv, stages-2611c/fourarm/run.sh, pins
- DECISIONS.md line 2533 (#237 amendment 2), mini-ab-prep/fourarm-2611/DESIGN.md line 128, pgwire_twin_check.py (not run: `uv run` failed on a missing find-links directory; I used DESIGN.md's recorded output)

## 5. Generator check and the `--clients pgwire` flag (2026-11-07 20:0x KST, DECISIONS #263)

Scope kept: nothing on the mini was written or changed (one read-only ssh: `seq49_waiter.sh`, `fourarm/pins`, the worktrees, STATUS lines). Everything below was generated on the laptop into scratch directories `~/build-scratch/fourarm-pgfix-{old,new,flag}-p{4,5,13}` by `mini-ab-prep/fourarm-2611/pgfix_gen.sh` (it runs the real `run.sh --passes N --gen-only` with the mini's pins and only HARNESS_SHA replaced, FOURARM_TREE_JVM/NATIVE pointing at one sibling worktree, scratch STATUS and pins, FOURARM_DRY=0, a `python3` shim that execs the interpreter `uv python find` returned, so no uv recursion). Worktrees: `fourarm-pgfix-base` (eb7c767d97, detached) and `fourarm-pgfix-wt` (branch `bench/pgwire-clients-flag`). `run.sh --gen-only` needs nothing that exists only on the mini (offline: no PyPI, no Docker, no turbo or host checks).

### Answers

- (a) Accepted. `run.sh --passes 4` and `--passes 5` returned rc 0 at 07d15cef72 as at eb7c767d97 (39 jvm and 36 native scripts, the generator lint passes). The generator never receives the harness SHA: `gen/` (the pre-patch generator output) and the generator logs are byte-identical at both commits. Only run.sh's `patch_stage` bakes HARNESS_SHA into each stage, as the `git rev-parse HEAD` check at its start. A real run is stricter: `wt()` refuses an existing worktree at another commit, so the default `~/fourarm-wt/{jvm,native}` (at eb7c767d97 now) would make a phase with a new HARNESS_SHA stop with `FOURARM REFUSED`. A new FOURARM_WT_ROOT is needed, and its worktrees need the pinned wheel in `bindings/python/dist/` (every non-pair stage aborts with "the pinned wheel ... is not in dist/" otherwise, and phases 4 and 5 run no pair stage to put it there).
- (b) Nothing. A row carries `engine_commit` (the engine pin), `ts_utc`, `run_id` and the rep; the manifest carries `runner_env` (the wheel path inside it names the worktree), `engine_config` and `images`. A grep of runner.py, bench_common.py, export_web.py and make_2611_stages.py for a git commit, sha or harness field finds none. The harness commit is recorded only in STATUS (`FOURARM generated: ... harness <sha9>`) and in the stage's own pin check. Rows of two harness commits are told apart only by `ts_utc` and the manifest's wheel path, and a twin row says it is a sensitivity row (`arcadedb_http_client_role`, `arcadedb_client_wire`).
- (c) Pass-4 stages at eb7c767d97 versus 07d15cef72 (jvm qV25 to qV31, native qN22 to qN28 are the PASS=4 ones): all 75 generated scripts differ, and in exactly two lines each: `REPO=<tree>` (my scratch path; the mini has `$WT_ROOT/<build>`) and the HEAD pin check with its ABORT text (the SHA). With path and SHA normalised, 0 of 75 differ. The two commits differ in PAGE-SPEC.md, export_web.py, runner.py (+2 lines), test_page_disclosures.py and test_pgwire_twin.py, none of them generator or template files, so the fix reaches a stage only through the tree it `cd`s into.
- (d) No. `swap_2611_v2.sh` reads STATUS markers, its `.v2.*` state files, the go files (`FOURARM.swap.go`, `FOURARM.p4.go`, `FOURARM.p5.go`, `PASS45.go`, `PASS5.go`) and whether `fourarm/run.sh` is executable, then runs `bash fourarm/run.sh --passes N`. `seq49_waiter.sh` only greps STATUS for `PASS45.go written` and then execs `seq_relaunch49.sh`. Neither reads `pins` or a harness SHA. The way a new pin would take effect is `run.sh` itself: it re-reads the shared `~/stages-2611c/fourarm/pins` at every start (each phase, and a resume of passes 1 to 3). Editing HARNESS_SHA there would make phase 4 refuse (worktrees at the old commit), and `four_phase` in the controller ignores run.sh's rc: it consumes the go file and marks the phase done, so a refused phase 4 is skipped silently and the comparators go on (only the REFUSED and `four-arm finished rc=2` lines in STATUS). Do not edit `fourarm/pins` or `fourarm/run.sh` in place (run.sh is running: bash reads by offset; file.new and mv). `FOURARM.p4.go` and `FOURARM.p5.go` already exist on the mini (empty), so phase 4 starts right after `qC64 ALL-DONE` with whatever pins and run.sh say at that moment.

### The flag

- Branch `bench/pgwire-clients-flag`, commit `5f169bd8ed` (parent 07d15cef72 on the PR 554 branch, which is untouched), worktree `~/build-scratch/fourarm-pgfix-wt`, local only, not pushed.
- runner.py: `--clients all|pgwire` (default all, behaviour unchanged); `keep_clients()` filters what `build_jobs` built, so it adds no job (none at a large-tier scale). A selection with no twin prints `[clients] ...: nothing to run` and exits 0 (a stage runs every cell of its table, most of them without a twin; exit 1 would write a fail note and, in pass 1, a cap-rule censor). The other choice is exit 1, which I rejected for that reason.
- make_2611_stages.py (template): `FOURARM_CLIENTS=pgwire` appends `--clients pgwire` to both runner calls (`run_cell`, `run_overlay`) and moves REPSTATE to `...-pgwire.tsv` (the headline's rep-state says every rep is clean, so the gate would skip the twin); any other value aborts the stage; unset changes nothing (checked in bash: REPSTATE and the argument for unset, pgwire and lean). Every draft gains these lines, so `stage_drafts_2611.sha256` is rewritten in the same commit (228 of 229 lines; the pair stage is unchanged). The committed list matched the unmodified generator before the rewrite.
- Tests in test_pgwire_twin.py (4 tests, 3 large-tier parameters): the filter keeps exactly the wire twins and nothing else, selects nothing at a large-tier scale, the runner refuses other values as an invalid choice, the template hands the flag to both runner calls. Executed as plain Python (the guard blocks the test runner): all 6 pass on 5f169bd8ed, all 6 fail on 07d15cef72 with the same test file. The full suite (this file, the sha list, the bash-for-real repmajor tests) is the queue line `harness-pgflag-test` (untimed, cores 8-11, 3 GB, one line after `harness-page-test`); it has not run yet. Compile, pyflakes (no new warnings; the five existing ones are unchanged) and the pre-commit hooks passed; `bash -n` passed on pgfix_gen.sh and on all 75 pass-4 stage scripts generated at the flag commit (jvm 39, native 36; the pass 1 to 3 generation there also ran and linted clean).

### Recommendation for the catch-up

Do the twin-only catch-up, as the last timed job on the mini, covering passes 1 to 5 of both chains, from a new worktree pair at the flag commit; leave phases 4 and 5 at eb7c767d97 and untouched.

- Why all five and not only 1 to 3: phases 4 and 5 run the same unfixed harness and would add 20 more failed twin attempts (5 per chain per pass, 2 passes, 2 chains, about 7 s each) and no pgwire row. A re-pin of phases 4 and 5 is the risky route (answer d: refusal marks the phase done, new WT_ROOT, wheel in dist/, go files already written). One catch-up from one harness commit gives every twin cell the same n as its headline (5) and no table split across two commits. Scaling the given 6 h for three passes, five passes is about 10 h (an assumption, not measured).
- Schedule (ETA tables of passes: central and high case of the four-arm n=5 finish; paper deadline 2026-11-24 AoE is 2026-11-25 11:59 UTC): central, n=5 at 2026-11-18 20:37 UTC, catch-up ends 2026-11-19 02:37 UTC for passes 1 to 3 or 2026-11-19 06:37 UTC for 1 to 5. High case, n=5 at 2026-11-22 11:47 UTC: 2026-11-22 17:47 UTC or 2026-11-22 21:47 UTC, which leaves 66 h or 62 h before the deadline. Passes 1 to 3 of the four-arm chains finish about Nov 11 to 13 KST, so the catch-up never competes with them. If the high case shows by about Nov 21, cut to passes 1 to 3 (6 h): that still matches the paper's N=3 target.
- Not earlier: putting it between pass 3 and the comparators' pass 4 delays n=4 and n=5 by the same 6 to 10 h for no gain, with 62 h or more of slack in the high case.
- Still to build before it can run (none of it done, none touches a live file): merge or cherry-pick `5f169bd8ed` onto the line the catch-up tree uses; a driver (a run.sh variant or flag: passes in order 1 to 5 because `rep_gate` wants rep 1 first in the new `-pgwire` state file, its own work dir, go file, deadline, WT_ROOT, the pinned wheel copied into each `dist/` and checked by sha256, FOURARM_CLIENTS exported); the first manifest's runner_env check as in run.sh; a count of `clientpgwire` rows per cell after landing (the exit-0 rule means a mistyped selection would not fail by itself); the page shows the catch-up rows with their later date.
- Housekeeping: the worktree `fourarm-pgfix-wt` must stay while `harness-pgflag-test` is queued (its command `cd`s there and checks HEAD). Remove the scratch worktrees and `fourarm-pgfix-*` outputs with `git worktree remove` after the decision.

**Findings** (catch-up, checked against `mini-ab-prep/fourarm-2611/catchup/INSTALL.md` on 2026-11-07; INSTALL.md itself is unchanged)

- The live `fourarm/run.sh` first-manifest check is a no-op in the four-arm passes. It globs the main repo's `results/`, but each four-arm worktree has its own tracked `results/`. `manifest-check-jvm.txt` is empty and STATUS has no `first jvm manifest runner_env matches` line, so the live four-arm passes ran without that check. The catch-up driver checks the right directory; the same logic run read-only against the live JVM worktree's first manifest returned OK. The native chain has no manifest yet: check it when its first manifest lands. Never edit `fourarm/run.sh` or `fourarm/pins` in place (live passes read them at every stage start).
- The catch-up rows land in the NEW worktrees' own results directories (`~/fourarm-catchup-wt/{jvm,native}/benchmarks/experiments/results/`), not the live ones. Change required before the catch-up counts, not yet made:
  - `benchmarks/experiments/land_stage.py` pulls `runs_page_<pin>_2611.jsonl` and the overlay files `mp_<ARM>_b*.json` from one directory (`REMOTE`, the main repo's results on the mini). It needs both catch-up directories as extra sources.
  - The pulled rows need de-duplication by `run_id`. The twin ids end `_clientpgwire_<scale>_r<N>` (plus `_dstrict` for the strict cell). Whether `merge_campaign.py` already de-duplicates has not been read.
  - The catch-up rows carry no harness field. Either tell them apart by `arcadedb_client_wire = pgwire` and the `ts_utc` range, or have the driver write a tag into the rows. Decide before the first landing.
  - `benchmarks/experiments/export_web.py` reads only `results/runs.jsonl` (and the pinned frozen CSV), so it needs no change once landing has merged the rows. Checked by grep, not read in full.
- The catch-up stage ids repeat the live ones (`qV03` and so on), so each stage's `<id> ALL-DONE` marker is written a second time (comment at line 19 of `catchup_driver.sh`). Each stage also prints `TEMP GATE` lines for every cell, including the cells with no twin (`waited 0 s`); the line format is unchanged. The mini wear tracker parses that line, so its session must be told before the catch-up starts. INSTALL.md mentions this in its Run section, not in the pre-start checklist, which has no item for it.
- The flag commit `5f169bd8ed` and its parent `07d15cef72` are not on the mini clone (checked 2026-11-07; the branch `bench/pgwire-clients-flag` is local to the laptop and not pushed). INSTALL.md steps 1 and 2 bundle them and fetch the bundle into `refs/catchup/pgwire-clients-flag` on the mini.
