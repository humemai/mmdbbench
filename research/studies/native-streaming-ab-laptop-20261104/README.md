<!-- REMOVE WHEN: the study is finished and its verdict is posted on ArcadeData/arcadedb-python issue 239 / PR 242 and folded into DECISIONS (native streaming results). PREPARED 2026-11-04, NOT STARTED: no timed or dry run of this folder has run, and the step-0 probe (../native-streaming-rss-probe-20261104) has not run either; the queue lines are added by the parent. -->
# Native iter_json_batches: stream one batch at a time instead of draining the result: timed ab.py on the laptop (prepared 2026-11-04; DECISIONS #240 standard)

Written before the first timed run, as #240 requires. Every point below is fixed here; a change after any run is a new study (point 8).

## 1. Question and arms
Question: does PR 242 (draft, branch `perf/native-streaming-drain`, closes issue 239) lower the peak RSS of `db.query(...).iter_json_batches(batch_size=10_000)` over a 1M-row result on the native build, without making the whole read or the first batch slower? On main the method drains every reply into dicts, converts all rows, then slices (`_native/database.py:298`), so the peak holds the result twice; the PR holds one reply (2048 rows) and one batch. Python only: `libarcadedb.so` is byte-identical in all arms. No figure here is a public speed claim until it is on the benchmark page's protocol.

Arms (one-library overlay, as `../json-list-untagged-ab-laptop-20261104`):
- A = the unzipped main CI native wheel (`wheel.env`, pinned by `pin.sh`): built at 7e64c5e, whose `_native/*.py` equal origin/main 1b315c1, the base of the PR (`pin.sh` checks every file against both). Wheel `~/build-scratch/native-gb-binary-vectors-ab-20261104/dl-7e64c5e/arcadedb-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl`, CI run 41659112491.
- B = A's tree with ONLY `_native/database.py` replaced by the PR's file at head 5111419 (`env.sh` holds `PR_HEAD`, `DATABASE_B`; `pinned.env` holds both tree hashes; `prep.sh` proves every other file and `libarcadedb.so` identical).
- Z = A again (A/A control).
Each arm is pinned by sha256 and checked at run time: `sb_ab.py` compares `database.py`'s sha256 with `EXPECT_DATABASE_SHA`, requires the arm's tree directory in `arcadedb.__file__`, and requires the streaming method `_iter_dict_batches` to exist on B only; `release.sh` greps the arm identity lines.

## 2. Figures by role (every figure is reported whatever its role)
Per process (`sb_ab.py run`, one fresh process per arm per round, a fresh copy of the 1M-row template database `T(id, grp, val, cat)`, the `narrow` rows of result-transport; native isolate `-Xmx` 50% of RAM written out, the wheel's default):
- GATING headline: `rss_ijb_mib` = VmHWM (after `clear_refs`, taken right after open + one warm query + gc) at the end of pass 1 of `iter_json_batches(10_000)` over the whole result. Measured first in the process so no earlier path has grown the heap.
- GATING guards: `wall_ijb_s` = median of three full passes (the first is the RSS pass); `first_batch_ms` = median of five times from `db.query(...)` to the first batch of 10,000 rows (the result closed after it).
- CONTROL: `ctl_tolist_small_us` = median microseconds of `db.query("SELECT id, grp, val, cat FROM T LIMIT 100").to_list()` (the PR does not change `to_list`).
- INFO: `rssd_ijb_mib` (peak minus the RSS before the read), `rss_base_mib`, `anon_mib`.
`to_arrow`, `to_columns` and `to_polars` are not changed by the PR and are not figures of this study; their peak is in the step-0 probe.

## 3. Verdict rule (`score.py` implements it and prints the verdict)
Ratio B/A of the median per-round ratio (`tools/ab.py --noise`, ABBA, round 0 dropped; < 1 means B is smaller or faster). 95% CI per figure.
- SHIP only if EVERY gating figure passes: `rss_ijb_mib` CI upper end < 1.00; `wall_ijb_s` CI upper end <= 1.05; `first_batch_ms` CI upper end <= 1.05; AND the control `ctl_tolist_small_us` CI lies within [0.97, 1.03].
- DROP if any gating figure is clearly worse: `rss_ijb_mib` CI lower end > 1.00, or `wall_ijb_s` or `first_batch_ms` CI lower end > 1.05.
- GRAY otherwise (report the intervals; do not call it a win or a loss). "No difference" is claimed only when an interval lies inside a stated band (the control's [0.97, 1.03]), never because it contains 1.00.
The output differential is part of the rule: B ships nowhere if `prep.sh`'s differential or any `CHECK` fails. Expected size of the effect (orientation, not a threshold): A's peak above its baseline is of the order of the result held twice (hundreds of MiB), B's of the order of one reply and one batch, so the headline ratio should be far below 1.00; the guards are the real risk (a per-batch loop in Python instead of one `extend`).

## 4. Validity before verdict
INVALID (rerun, report nothing): the A/A control (Z/A on the control figure) has fewer than 10 clean pairs or a CI that excludes 1.00; a `COLLISION:` in ab.py's output; an arm-identity check failed (`CHECK ok streaming` missing: wrong tree, wrong `database.py`, wrong streaming-method presence, cursor state after the first batch of 1000 rows not as the arm requires, rows not equal to the generated rows or to `to_json_list` cut at 7777). WEAK (rerun, report nothing): a gating or control figure with fewer than 10 clean pairs, or a CI wider than 0.10 at the round cap. Invalid and weak runs stay on disk with their reason (`weak.txt`, `score.out`), never deleted.

## 5. Stopping rule
Rounds 0..12 (round 0 is the warm-up, dropped), then +2 rounds at a time until every gating figure and the control have >= 10 clean pairs and a CI width <= 0.10 and the A/A control is clean, cap round 30. Applies only to WEAK; no extra rounds because a result looks close.

## 6. Confirmatory rerun (declared before the first run)
A GRAY gets at most ONE confirmatory rerun (identical arms, pins and rule, a new OUT folder `ab-rerun`, final); both runs are reported on the PR. Without a GRAY there is no rerun.

## 7. Non-speed adoption
This change is adopted for memory (the headline is a peak RSS, not a speed). By #240 point 7 it also needs a no-harm margin on the speed figures: no gating wall or first-batch interval with its lower end above 1.03 (non-inferiority), which the guards above (DROP above 1.05, SHIP needs the upper end <= 1.05) are written to satisfy; a result with a guard interval whose lower end lies in (1.03, 1.05] is GRAY by this rule and is not shipped as a no-harm result. No speed claim is made from this study.

## 8. Changes after a run
A rule change after any timed run is a new study (new OUT, a new README section written before it), never an edit of this rule. The step-0 probe's drop rule (below) was written in BACKLOG TA-11 before any run and is not changed here.

## 9. Reporting
Intervals, never single percentages; every number in the PR comment is generated by script from `ab-score.md` and the result files (`make_comment_242.py` style, then `numcheck.py`), never typed; the commits measured are named (main 7e64c5e = 1b315c1 for `src/` and `native/`, PR head 5111419 or the head at the release step); invalid and weak runs are kept on disk with their reason.

## 10. Precedent
PR 221's GRAY rerun (2026-11-04) was declared after the first run and made final on the PR; here the clause is in point 6 before any run (#240 point 10).

## Step 0 (the probe decides whether this study runs)
`../native-streaming-rss-probe-20261104` measures the peak RSS of a 1M-row read through each path on the native and the JVM wheel, untimed, with the BACKLOG drop rule: drop if the native peak is not at least 1.5x the data size above the JVM wheel's. If it prints `VERDICT drop`, this study is not run, PR 242 is closed with the figure, and the queue lines below are not added. If it prints `VERDICT survive`, the lines below go in.

## Workload and protocol
`sb_ab.py run` (above). Protocol as `../json-list-untagged-ab-laptop-20261104` (its `run_ab.sh`, `run_one.sh`, `dry.sh`, `release.sh`, `pin.sh`, `prep.sh`, `env.sh` adapted): `night_lib` gates, one lock hold per ROUND (3 arms), `night_arm_gate` before every arm, cores 6,7 only inside the real queue, exit 75 at the deadline, resumable. Arm order "ABZ" rotated by round/2 and reversed on odd rounds. Differences from that study: the template database (1M rows, built once on tree A by `prep.sh`, hash in `tmpl.env`, copied per run before the process starts and not timed); one file overlaid, not two; the figures. Score: `OUT/ab-score.md`, `OUT/ab.txt`, `OUT/weak.txt`, `OUT/arms.txt`. Output differential (`sb_ab.py diff`, run by `prep.sh` on cores 14,15, untimed): `iter_json_batches` against `to_json_list` at batch sizes 1, 7, 255, 256, 257, 2048, 2049, 9999, 20000 and 30000 on a 20,000-row database, rows, types and batch boundaries, arm A against arm B (the `INFO diff` lines must be identical).

## State (2026-11-04)
Prepared and statically checked (`bash -n`, `shellcheck -S warning`, `compile`, `pyflakes`). `pin.sh` ran (untimed: unzip, byte checks, trees, hashes). Nothing that starts the engine has run: no template build, no differential, no smoke, no dry run, no timed run (the laptop runs no engine from a session; the release step builds the template). Before the dry run: read the result of "Test native (arcadedb)" on the PR branch and of the tests-only run on `tmp/fails-on-main-239` (recorded on the PR). If the head of PR 242 moves, re-pin as PINS says.

## Queue lines (the parent adds them; format of `../json-list-untagged-ab-laptop-20261104`)
Skip marker first: `touch ../laptop-night-queue-20261022/skip/native-streaming-ab-laptop-20261104@ab` (release.sh removes it after its gate).
MEASURE-QUEUE.txt (P1 release step: prep with the template build and the differential, dry run on 14,15, gate):
`native-streaming-release | 0 | 6 | 6 | 14,15 | bash $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/native-streaming-ab-laptop-20261104/release.sh > $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/native-streaming-ab-laptop-20261104/release-queue.out 2>&1 | pins=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/native-streaming-ab-laptop-20261104`
Timed queue (cores 6,7, after the release line):
`native-streaming-ab-laptop-20261104 OUT=ab SCRIPT=run_ab.sh`
Cost: release step 10 to 20 min (template build of 1M rows, six dry processes; derived, not measured); timed pass 0.75 to 1.5 h (backlog estimate; a process reads 1M rows about six times).

2026-11-04 09:15 KST (parent): PR 242 CI green (run 41725183711); fails-on-main proof read (41725245718: 4 of 18 new tests fail on main, everything else passes; posted as issuecomment-6618894389; tmp/fails-on-main-239 deleted). FOLLOW-UP before the PR leaves draft: the buffer-bound test passes on main, so it does not catch the unbounded drain; give it a main-failing form (e.g. bound the peak number of materialised dicts during iteration) after this study scores, so the re-pin does not hit the running study.
