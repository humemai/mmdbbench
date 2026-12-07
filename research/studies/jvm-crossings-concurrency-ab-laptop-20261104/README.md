<!-- REMOVE WHEN: the verdict below is posted on ArcadeData/arcadedb-python PR 214 (or in BACKLOG TA-10) and folded into DECISIONS, or the study is dropped by its probe. CONDITION MET (2026-11-04 22:17 KST): the probe said survive, the timed run `ab` scored SHIP (`ab/ab-score.md`: gating `cut_t2_us` B/A 0.489 [0.475, 0.499], 10 clean pairs, A/A clean) and the verdict is posted on PR 214 (`comment-214.md`), recorded in DECISIONS #238 addenda and OPEN-ITEMS 114. Remaining open item: a docs line for the concurrency claim before PR 214 merges (BINDINGS-DOCS.md note). Files kept; prune when the user prunes the repros. The earlier "PREPARED, NOT STARTED, held, nothing queued" wording is superseded. -->
# JVM wheel under concurrency: do the crossing cuts of PR 214 lower the cost of a mixed window of Python threads? Timed ab.py on the laptop (prepared 2026-11-04, BACKLOG TA-10)

Question (one): at 2 Python threads (one reader, one writer) on the two timed cores, does the JVM wheel built from PR 214's head (ArcadeData/arcadedb-python, branch `perf/jvm-read-crossings`, TA-3: `lookup_by_key` without Java arrays, `ResultSet.one()` and `count()` in one crossing, `Document.get` in one crossing, the transaction-stack mark in one crossing) spend less time per operation of a mixed read/write window than the wheel of main, because fewer JPype crossings mean fewer GIL and lock hand-offs? Backlog: T-02 (D-1 profile: lock / futex frames were 17.7% of the Python-driven threads' CPU in the 3 readers + 1 writer window), TA-10. This study measures a concurrency CLAIM about PR 214; the decision on PR 214 itself is TA-3's (`../jvm-readpath-glue-ab-laptop-20261103`, ab3) and nothing here changes it. Not merged with `../concurrency-oltp-ab-laptop-20261026` (that one compares native against JVM and thread settings, not crossings).

Gate: the step-0 probe `../jvm-crossings-concurrency-probe-20261104` (untimed, cores 8-15, lock share at 1, 2 and 4 threads, a drop rule written before it runs). Only `VERDICT survive` in its `queue.out` releases this study (`release_if_survive.sh`).

## The ten points of DECISIONS #240 (all written before the first timed run)

### 1. Question and arms
| arm | wheel (reused from TA-3 by path, never re-downloaded or rebuilt) | role |
|---|---|---|
| A | `~/build-scratch/jvm-readpath-glue-ab-laptop-20261103/dl/a/arcadedb_jvm-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl`, sha256 `020f6de3de30cb708eb405cd490ba6a6edff4e62e3d611e0d440f25597a59643`, the `test-jvm.yml` run 41647422811 on main 413f54ffe1 | main |
| B | `.../dl/b/` the same file name, sha256 `4094ee9b09dda07b8f7433d64af961309c60bce15893db45780c842a2cbe1d83`, run 41647390268 on PR 214 head bfe397b0c2 | the PR |
| Z | A again | A/A control |
`prep.sh` unzips each wheel into THIS study's own tree (`~/build-scratch/jvm-crossings-concurrency-ab-laptop-20261104/x/armA`, `x/armB`; TA-3's trees are never touched) and checks: wheel sha256, tree sha256 equal to TA-3's pins (A `8c264ad12c1a...`, B `bcf2eda4bddaba...`, so the trees are byte-equal to the ones TA-3 times), the three changed `.py` files equal main's and the PR head's (sha256 in `env.sh`), the engine jars (`a6d9a1ee813d...`) and the JRE (`8754e4a79e54...`) byte-identical in both trees, the trees differ in nothing but `core.py`, `results.py`, `graph.py`, the bridge jar and RECORD, only B's bridge jar has `DbCalls.lookupFirstKey` and `RowAccess.upToTwoAndClose`. Arm identity at run time (the lines the release gate greps): every RESULT row ends `cfg=main` (A, Z) or `cfg=new` (B), read inside the process from the bridge jar; `INFO arm tree=` must be under the arm's own tree (exit 4 on a wrong `cfg=`; a run without `CHECK ok crossings` is left out); `arms.txt` records both tree hashes. `pin.sh` additionally proves `pinned.env` is a byte copy of TA-3's, and that PR 214's head is still bfe397b0c2 (checked 2026-11-04 08:50 KST: unchanged, draft, open). If the head moves, both studies need a re-dispatch and a re-pin: this study stops, it never pins another head by itself.
Engine, JRE, Python 3.12, numpy 2.5.0, JPype1 1.7.1 (`uv run --offline`), the wheel's own JVM defaults (G1, compact headers, `MaxRAMPercentage=50`), cores 6,7 (the JVM sees 2 CPUs), nice 0, one fresh process per run.

### 2. Figures by role (every figure is reported, whatever its role; us per operation, lower is better)
| figure | what | role |
|---|---|---|
| `cut_t2_us` | the window of 1 reader + 1 writer, readers rotate `lookup_by_key` + `get`, `.one()`, `.count()`, `.first()`: window seconds x 1e6 / (reader ops + writer transactions) | GATING (the headline, the inverse of mixed ops/s) |
| `cut_t1_us` | the same reads on ONE thread, no writer: per-operation latency | GUARD (one-sided: single-thread latency must not get worse) |
| `d1_t2_us` | the D-1 profile's window (readers: Cypher 2-hop count and `.first()`) with 1 reader + 1 writer | CONTROL (a path PR 214 changes only by one crossing per writer transaction: it must not move) |
| `cut_t2_rd_us`, `cut_t2_wr_us`, `d1_t2_rd_us`, `d1_t2_wr_us` | the same windows per reader operation and per writer transaction | INFO |
Why the `cut` mix: the D-1 readers (Cypher `.to_list()`, `.first()`) use none of the five cuts, so the D-1 window alone cannot show an effect of crossings (the probe README has the diff); the writer, the graph (20,000 vertices, 40,000 edges, the D-1 ids and shape) and the window code are D-1's. Cypher is left out of `cut` because its engine time (about a millisecond) would hide the crossings.

### Thread counts on the two timed cores (why T = 1 and T = 2, no more)
Cores 6,7 are two CPUs. A window of T Python threads has T runnable threads plus the JVM's own (JIT, G1, engine pool). At T = 2 each Python thread can hold a core: the GIL is released and taken on every JPype crossing, so the two threads hand it off constantly (the thing under test), without more runnable Python threads than cores. At T = 4 (the D-1 shape, 3 readers + a writer) four runnable Python threads would share two cores: time slicing, GIL convoys (a thread descheduled while it holds the GIL) and scheduler noise would dominate the lock frames and the ops/s, and the A/B would measure CPU oversubscription, not crossings. So the timed study runs T = 1 (guard: latency without contention) and T = 2 (headline); T = 4 appears only in the probe, on cores 8-15 where it does not oversubscribe. The probe's `cut_t4` gate is therefore a statement about the effect with more hand-offs; the timed claim is about T = 2 only and is worded so.

### 3. Verdict rule (`score.py` implements it and prints the verdict; numbers are exactly these)
Ratio = B/A per round (every figure is a time per operation: below 1, the PR is faster), median over clean pairs, bootstrap 95% interval of `tools/ab.py --noise ~/build-scratch/laptop_noise.jsonl`.
- **Gating passes** (WIN): `cut_t2_us` upper interval end < 0.98 (a gain of at least 2% is certain; 2% is the size a lock-share drop of the probe's 2-point margin can buy at most).
- **Guard passes**: `cut_t1_us` lower interval end <= 1.03 (not clearly worse).
- **Control passes**: `d1_t2_us` median in [0.97, 1.03].
- **SHIP** (the concurrency claim may be attached to PR 214, with the interval): valid, gating passes, guard passes, control passes.
- **DROP** (no concurrency claim): valid and `cut_t2_us` or `cut_t1_us` has its lower interval end > 1.03 (clearly worse).
- **GRAY**: valid, neither SHIP nor DROP (gating not shown, or the control outside its band). No speed claim either way. "No difference" is never claimed because an interval contains 1.00; the equivalence band is [0.97, 1.03] and no figure here is declared equivalent.

### 4. Validity before verdict
INVALID (rerun, report nothing): the A/A control is not clean (the ZvA intervals of `cut_t2_us`, `cut_t1_us` and `d1_t2_us` must each contain 1.00), a `COLLISION:` in `ab.txt`, or an arm-identity check failed (`cfg=`, tree). WEAK (rerun, report nothing): a deciding figure (gating, guard, control) has fewer than 10 clean pairs in BvA or ZvA, or a BvA interval wider than 0.06, at the round cap. Interval width 0.06 because the win bar is 0.98: an interval wider than 0.06 cannot separate 0.98 from 1.00 at its middle.

### 5. Stopping rule (fixed now, applies only to WEAK)
Rounds 0..12 (round 0 dropped by ab.py), then +2 rounds while `score.py` returns 3 (a deciding figure not yet valid), at most round 24 (`MAXR=24`). No extra rounds because a result looks close.

### 6. Confirmatory rerun
A first run that ends GRAY gets at most ONE confirmatory rerun, declared here before the first run: the owner queues `jvm-crossings-concurrency-ab-laptop-20261104 OUT=ab_confirm` with the identical arms, pins, rule and plan (no skip marker: the release has already happened); the rerun is final, and both runs are reported with their intervals. A second GRAY means no claim. SHIP, DROP, INVALID and WEAK get no confirmatory rerun (an INVALID or WEAK run is rerun under a new OUT, as a first run, and kept on disk with its reason).

### 7. Non-speed adoption
None is claimed. If this study's result were ever used to adopt PR 214's concurrency behaviour for a reason other than speed (DECISIONS #239), it would need the no-harm margin: no gating or guard interval with its lower end above 1.03, and no speed claim. TA-3's study, not this one, decides whether PR 214 ships.

### 8. Changes after a run
A rule, threshold, unit, arm or window change after any timed run of this study is a new study (new folder or new OUT with a new README section written before it), never an edit of this rule. WEAK and INVALID reruns change nothing but the OUT name.

### 9. Reporting
Every number in a post comes from `ab/ab-score.md` and `ab/ab.txt` by script (the run's `numcheck` before posting), with intervals, never a single percentage; the commits measured are named (main 413f54ffe1, PR 214 head bfe397b0c2); WEAK, INVALID and GRAY runs stay on disk (`ab`, `ab2`, `ab_confirm`) with their reason. The verdict goes to PR 214 as a comment, with the offer of a re-run on the branch (the standing issue-offer rule).

### 10. Precedent
PR 221's GRAY rerun (2026-11-04) was declared after the first run; here the clause is above, before the first run.

## Workload (`bench.py`; one process per run, all three units in it in this order, each unit = a 5 s untimed warm-up window of the same unit, then a 20 s timed window)
Setup (untimed, main thread): V(id UNIQUE, grp) of 20,000 vertices, E of 40,000 edges. Units `cut_t1`, `cut_t2`, `d1_t2` (naming `<mix>_t<T>`, `bench.py` docstring has the exact operations). The writer is one thread running transactions of 10 x [vertex INSERT + CREATE EDGE]; readers sample ids below 20,000 only (the writer uses ids from 20,000 up), so every read has a known answer and is verified. The graph grows with every writer window (the same for all arms; a faster arm writes slightly more, a second-order effect shared by the three units' order). `CHECK ok crossings` only when: the package came from the arm's tree, JVM backend, every unit ran, no thread error and no wrong answer, every window with a writer committed at least once, the vertex count equals 20,000 + committed.

## Protocol
Same skeleton as `../jvm-readpath-glue-ab-laptop-20261103`: ABBA (arm order A B Z in even rounds, Z B A in odd), one round inside one hold of the shared timed lock (`night_take`/`night_release`), `night_arm_gate` before every timed arm, resumable (an incomplete round is deleted at start), exit 75 at the queue deadline, exit 1 on a changed pinned file or wheel or 3 runs in a row without `CHECK ok`, 2 when round 0 fails its checks, 4 on a wrong `cfg=`. `run_one.sh` refuses cores 6,7 unless `run_ab.sh` called it. `run_ab.sh` runs `prep.sh` at every start and checks `SHA256SUMS`. Score: `ab/ab-score.md` (table, verdict, last line `ok` or `WEAK`), `ab/ab.txt`, `bash ../laptop-night-queue-20261022/night_score.sh jvm-crossings-concurrency-ab-laptop-20261104@ab`.

## Estimate (model, NOT measured at full shape)
One run: graph build about 25 s, 3 x (5 + 20) s windows, JVM start and exit: about 110 s. A round (3 arms, with the arm cool-downs) about 6 to 7 min: rounds 0..12 about 1.3 to 1.5 h, the cap (round 24) about 2.6 h; a GRAY rerun doubles the cost. The dry run (small graph, 1 s warm-up, 3 s windows) a few minutes.

## Queue lines (text; the owner adds them; none is added, no skip marker is touched)
1. The probe lines (smoke, then the probe) are in `../jvm-crossings-concurrency-probe-20261104/README.md`.
2. The release line, in MEASURE-QUEUE.txt AFTER the probe line (file order; `release_if_survive.sh` exits 3 and keeps the marker unless the probe printed `VERDICT survive`; on survive it runs pin.sh, prep.sh, the dry run on the real trees at cores 14,15, the dry report, `tools/release_gated.py`):
`jvm-crossings-concurrency-release | 0 | 3 | 4 | 14,15 | bash $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/jvm-crossings-concurrency-ab-laptop-20261104/release_if_survive.sh > $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/jvm-crossings-concurrency-ab-laptop-20261104/release-queue.out 2>&1 | pins=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/jvm-crossings-concurrency-ab-laptop-20261104`
3. The skip marker the owner creates with the timed line (the release removes it): `$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/laptop-night-queue-20261022/skip/jvm-crossings-concurrency-ab-laptop-20261104@ab`
4. The timed line in `queue.txt`, after TA-3's `jvm-readpath-glue-ab-laptop-20261103 OUT=ab3 MAXR=36` (the #238 addendum starts TA-10 after the TA-3 verdict; the two studies share the wheels and trees by hash but not files, so they cannot disturb each other): `jvm-crossings-concurrency-ab-laptop-20261104 OUT=ab`
If PR 214 is closed or its head moves before the timed line runs, `pin_check` (the `pr` line of `PINS`) skips the study; do not re-pin without re-doing TA-3's pins.

## Files
`bench.py`, `env.sh`, `pinned.env` (byte copy of TA-3's), `pin.sh`, `prep.sh`, `py.sh`, `run_one.sh`, `run_ab.sh`, `to_jsonl.py`, `score.py`, `dry.sh`, `dry_report.py`, `release.sh`, `release_if_survive.sh`, `PINS`, `SHA256SUMS`. Plumbing copied from `../jvm-readpath-glue-ab-laptop-20261103` (run_ab, prep, to_jsonl, py, run_one) and `../jvm-async-proxy-ab-laptop-20261104` and `../native-streaming-ab-laptop-20261104` (release pattern); changes: own trees from TA-3's wheels, units per process, cx. file prefix, cap 24, `CX_JVM_ARGS` passthrough in `py.sh` for the probe only.
Static checks done 2026-11-04: `compile(src, name, "exec")` and pyflakes on `bench.py`, `score.py`, `to_jsonl.py`, `dry_report.py`; `bash -n` on every script; `pin.sh` and `prep.sh` RUN (identity ok; trees ok: unzip and sha256 only, the tree hashes equal TA-3's); `to_jsonl.py`, `tools/ab.py` and `score.py` on synthetic rounds (planted 5% gain, a planted control shift printed GRAY with the right reason). `bench.py`, `run_ab.sh`, `dry.sh` and `release.sh` have NOT been run: the probe's smoke line is the first run of `bench.py`, the release line's dry run the first of the rest.

## Dry run result (release_gated.py 2026-11-04 09:22)
The untimed dry run ended (dry.log / dry.qb.out); 6 of 6 runs CHECK ok; `bash ../../tools/check_timed_runners.sh` OK. Report in `dry_report.out`. Skip marker removed.

## Result and close-out (2026-11-04 22:17 KST, internal note)
Timed run `ab`: SHIP (generated table in `ab/ab-score.md`; the post is `comment-214.md`, generated by `make_comment_214.py`). The claim is the one of point 1 (mixed window at 2 Python threads) with its interval, not a general speed claim for PR 214. The sentences "TA-3's study, not this one, decides whether PR 214 ships" and "nothing here changes it" describe the preparation: TA-3's ab3 ended WEAK and stopped (nothing reported), so PR 214 is adopted on this SHIP and joins the merge batch (OPEN-ITEMS 114). Before its merge: add the docs line for the concurrency claim and dispatch full CI on its head (draft).
