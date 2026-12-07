<!-- REMOVE WHEN: ArcadeData/arcadedb#11007 is closed (this file is evidence behind it; make_issue.py in repros/regression-replyknows-profile-20261030 reads it) -->
# Bisect plan: gavlsqbshape plain-Cypher `replyknows`, e5040d0339 (good) to 888b83c926 (bad)

Prepared read-only on 2026-10-30; nothing here was run, built or queued. Start it when the JDK 21 run (`regression-sweep-888b83c926-laptop-20261027-full OUT=ab-jdk21 SETS=gavlsqbshape JDKS_OVERRIDE=21`, queue line of 2026-10-29 21:43) agrees (ratio CI above 1 and median at least 1.05 on 21 as well). If JDK 21 is flat, stop: the finding is JDK 25 specific and this plan is not needed (memory: verify on both JDKs; a 1.07x effect needs at least 10 pairs on both).

Direction: the task text had base and head swapped. e5040d0339 (2026-10-15) is the older, good commit; 888b83c926 (2026-10-26) is the newer, bad one; ratio B/A above 1 means the newer build is slower. See candidates.md.

## Search space

250 first-parent commits (idx 1 to 250). Only 129 of them change engine code or a dependency version; the rest (studio, docs, server, bolt, e2e, CI, dependabot for other modules) leave the engine as it was, so a jar of any commit in such a run is a jar of the same state. `states.tsv` lists the 129 states (state 0 = e5040d0339 good, state 129 = 888b83c926 bad) with the commit to test and whether its jars already exist. The bisect runs on states, not on raw indices: the culprit is the first bad state among 1..129, so at most ceil(log2(129)) = **8 steps** (7 when lucky). Counting raw indices instead (250 commits) would also be 8 steps but would build jars for commits whose engine is identical to a neighbour.

Unit caveat: 59 first-parent commits are merges of PR branches (mostly idx 2 to 18, plus dependabot). If the culprit is a merge commit, the last stage is a second bisect over the commits of that PR (`git log <merge>^1..<merge>^2`, typically 2 to 5 commits, 1 to 3 more steps; the merge idx 14 and 18 candidates would need it).

## One step

Each step is one timed A/B of the gavlsqbshape set on JDK 25: A = e5040d0339 (always the same reference), B = the midpoint M. Same harness as the sweep (`run_ab.sh`, `figures.tsv` row `gavlsqbshape`: program `gav-lsqb-shape-20261009/GavLsqbShape.java`, `run1.sh`, container `-Xmx2g -m 3g`, cores 6-7, nice 0, ABBA rounds, `ab.py --noise`, shared timed lock). `run_ab.sh` takes its repros root from its own directory (`R=$(dirname $H)`, then `$R/laptop-night-queue-20261022/night_lib.sh`, `$R/../tools`), so a step folder must be a direct child of `repros/`, not a child of this folder.

1. Pick M: `LO` and `HI` are the last good and first known bad state; `awk -F'\t' -v m=$(( (LO+HI)/2 )) '$1==m' states.tsv` prints state, idx, test_sha10 and test_full. Start with LO=0, HI=129. Prefer a state whose `jars_on_disk` is yes when two neighbours are equally informative.
2. Jars for M (no timing, CI build, 25 to 45 min if missing; skipped when `~/build-scratch/jars-<sha10>/arcadedb-lib` or `tb-lib/<sha10>` exists): `bash $W/jars.sh <test_sha10> <test_full>` with `W=.../repros/regression-sweep-888b83c926-laptop-20261027-full`. Do not set `RW_NO_CI`; the local fallback is a heavy job (cap 8 GB, heavy lane only).
3. Make the step folder (shell, adapt `S`, `T10`, `TFULL`):

```
R=$HOME/repos/humemai/arcadedb-embedded-python/.notes/bench/repros
W=$R/regression-sweep-888b83c926-laptop-20261027-full
D=$R/bisect-gavlsq-s$S-$T10
mkdir "$D" && cp "$W/run_ab.sh" "$W/jars.sh" "$D/" \
 && grep -P '^gavlsqbshape\t' "$W/figures.tsv" > "$D/figures.tsv" \
 && sed -e "s/^B_SHA=.*/B_SHA=$T10/" -e "s/^B_FULL=.*/B_FULL=$TFULL/" \
        -e "s#^STATE_DIR=.*#STATE_DIR=$D/state#" -e "s#^QUEUE=.*#QUEUE=$D/queue.txt#" "$W/sweep.env" > "$D/sweep.env" \
 && cat > "$D/score.py" <<PY
import runpy, sys
if sys.argv[1] == "minclean":
    runpy.run_path("$W/score.py", run_name="__main__")   # prints the smallest clean-pair count, used for the top-up loop
sys.exit(0)                                              # the "score" call writes inbox events and regression-watch state: not wanted for a bisect
PY
bash -n "$D/run_ab.sh" "$D/jars.sh" && grep -c . "$D/figures.tsv"
```

   The `score.py` wrapper is deliberate: `run_ab.sh` ends with `score.py score`, which would write regression-watch inbox events and "last swept SHA" state, and `minclean` is still needed by the top-up loop. The A side stays e5040d0339 from `sweep.env`; only B changes. Check `grep -E '^(A|B)_' "$D/sweep.env"` shows A = e5040d0339 and B = M before the run.
4. Run (this is the queue line the owner appends; the queue runner executes `<repros>/<study>/run_ab.sh` with these env settings, as for the 2026-10-29 lines):

```
bisect-gavlsq-s<S>-<T10> OUT=ab SETS=gavlsqbshape NROUNDS=16 MAXR=24
```

   By hand: `cd "$D" && SETS=gavlsqbshape NROUNDS=16 MAXR=24 OUT=ab bash run_ab.sh` (it takes the timed lock per round; exit 75 = paused for the deadline, rerun resumes; exit 0 = done; exit 2 = library missing). 16 rounds means rounds 0..16 with round 0 dropped, so 16 pairs, the same count as the sweep top-up (`NROUNDS=16 MAXR=22` there).
5. Read the verdict (separate command, after exit 0): `grep -A3 "^== ('TIME gav replyknows nogav <N> ms view <N> ms ratio <N> #0', 0, 'ms')" "$D/ab/gavlsqbshape-jdk25/ab-verdicts.log"`. It prints `clean pairs`, `median ratio B vs A` with the 95% CI, and the sign test. Also read the same block for `TIME gav+msg replyknows ... #0` (identical number, a cross-check that the log parsed) and for `knows2` index 0 (control, should stay about 0.97 to 1.0).
6. Decide: the full regression is 1.074, so the midpoint between good (1.00) and bad (1.074) is 1.037. Median ratio at least 1.04 and CI lower bound above 1.0: M is **BAD** (HI = M). Median below 1.04: M is **GOOD** (LO = M). If the CI straddles 1.037 within 0.02 of the median: top up once with `NROUNDS=24 MAXR=32` into the same `OUT` (resumable) before deciding. Three outcomes in a row inside noise (all medians between 1.02 and 1.05) mean the effect is spread over many small commits: stop bisecting and test the top suspects as pairs (shortcut plan below).
7. Record the step in a one-line log next to this file (`bisect.log`: step, state, sha10, ratio, CI, BAD/GOOD).

## First three levels (precomputed; deeper levels by the awk line above)

| step | after | state | idx | commit | jars on disk | class |
|---|---|---|---|---|---|---|
| 1 | start | 64 | 128 | 03635fd1fb | yes | POSSIBLE |
| 2 | step 1 BAD | 32 | 51 | c3a88812cc | no | POSSIBLE |
| 2 | step 1 GOOD | 96 | 178 | 088e2e9db8 | no | LIKELY |
| 3 | BAD, BAD | 16 | 28 | b28fa820fc | no | POSSIBLE |
| 3 | BAD, GOOD | 48 | 100 | a945e0411e | no | POSSIBLE |
| 3 | GOOD, BAD | 80 | 152 | 2a493486a3 | no | POSSIBLE |
| 3 | GOOD, GOOD | 112 | 199 | 8c0809cdd3 | no | UNLIKELY |

Steps 4 to 8 halve the remaining window each time (window sizes 16, 8, 4, 2, 1 states). The final step compares two adjacent states, so the last two or three steps are in effect commit-versus-parent A/B pairs. If a midpoint lies within one state of a LIKELY commit (candidates.md), test that LIKELY commit instead: it is equally informative and the search then ends on a suspect.

Step 1 has its jars. Level 2 and 3 jars are all missing: start `jars.sh` for **both** level-2 candidates (idx 51 and idx 178) as soon as the JDK 21 result agrees, and for the matching level-3 pair as soon as step 1 finishes, while step 2 or 3 is timing. CI builds are not timed work and need no cores, but each takes up to 45 min, so without prefetch the waits (not the timed runs) dominate. At most two `jars.sh` at once (each holds its own per-SHA flock; they do not block each other).

## Jars that already exist (`~/build-scratch/jars-<sha10>/arcadedb-lib`, or `tb-lib/<sha10>`)

Both ends: e5040d0339 (dir present, no BUILD-INFO.txt, it is the sweep's own A library, pinned by `jars.sha`) and 888b83c926 (BUILD-INFO present). In between, 31 of the 129 states have a jar of themselves or of a commit with the same engine behaviour: states 8 (8bebc13f6b), 11, 20, 22, 23, 34, 41 (these seven have no BUILD-INFO.txt, so check the commit with `unzip -p <engine jar> com/arcadedb/arcadedb.properties` before using), then 53, 56, 57, 61 (c8712bbcd9), 64 (03635fd1fb), 69, 70, 71, 74, 77, 81, 91, 102, 103 (990b2127b1), 104 (93a5781ed5), 105, 106, 107, 108, 109, 110, 111, 116 (7a258492fe, tb-lib), 125 (d9faba8ca3). `states.tsv` column `jars_on_disk` and `test_sha10` give the exact commit per state. None of the top suspects (idx 162, 14, 18, 174, 65) has a jar, nor does any of their parents.

## Time estimate (from the sweep's own log)

The sweep log (`night.log`, gavlsqbshape jdk25) shows one round (one run of each arm) every 20.3 s: rounds 8 to 16 took 21:31:46 to 21:34:49 (183 s for 9 rounds), and the first pass rounds 0 to 7 took 162 s (about 20 s per round). So 17 rounds (0..16) take about 5.8 min timed; the top-up to 25 rounds about 8.5 min. Assume one step in three needs the top-up: about 7 min per step on average.

| part | estimate |
|---|---|
| 8 bisect steps at 5.8 min, 2 or 3 of them topped up to 8.5 min | about 52 min (0.9 h) |
| sub-bisect inside a merge commit, if the culprit is one (up to 3 steps) | up to 0.3 h |
| confirmation: culprit against its parent, 24 rounds, JDK 25, and the same pair on JDK 21 | 2 x 8.5 min = 0.3 h |
| total timed | about 1.2 h typical, about 1.5 h worst case |

Not timed: CI jar builds, 25 to 45 min each, about 7 missing jars on the path of one bisect plus 2 for the confirmation pair; prefetched, they do not extend the timed hours. Wall clock if prefetch keeps up: about 1.5 to 2 h inside the timed lane, shared round by round with other queued studies (each step takes the timed lock per round, so other studies interleave and the wall clock can be longer).

## Shortcut plan: A/B pairs of the top suspects (commit against its parent)

Useful only if one commit carries the whole 7 percent. A single commit that costs 1 to 3 percent cannot be seen with 16 pairs (CI half-width is about 4 percent), so the shortcut cannot rule a suspect out, only catch a big one; the cumulative bisect above does not have that limit. Each pair is a normal step with A = parent and B = commit (set `A_SHA`/`A_FULL` and `B_SHA`/`B_FULL` in the copied `sweep.env`), 16 pairs, about 6 min.

| pair | B (suspect) | A (parent, first-parent) | jars needed |
|---|---|---|---|
| 1 | 8b93bb7ee2 (idx 162) | 8a9d936e40 (idx 161) | both missing |
| 2 | 31dd92519c (idx 14, merge) | 165aeb7a98 (idx 13, engine-equal to idx 12 0e6f4c6d3f) | both missing |
| 3 | 48900c9919 (idx 18, merge) | bfb8ce2da6 (idx 17, merge) | both missing |
| 4 | 91810becd4 (idx 174) | 8648175756 (idx 173) | both missing |
| 5 | 39a05c7992 (idx 65) | 0762d99b16 (idx 62; idx 63 to 64 do not change the engine) | both missing |

Ten jars, about 30 min timed. Recommendation: run the bisect, not the shortcut, because both need about the same timed hours and the bisect always converges; use the shortcut pairs only (a) for the last step when the final window contains one of these commits, or (b) after three inconclusive steps (see step 6). If the first two bisect steps point at idx 1 to 64 or idx 129 to 178, pairs 2 and 3 or pairs 1 and 4 are the matching confirmation pairs.

## After the culprit is found

1. Confirm: culprit state against its predecessor, 24 rounds, JDK 25 and JDK 21 (`JDKS_OVERRIDE=21`), reading figures with `ab.py` only.
2. Numbers into any issue come from the verdict logs by script (numcheck), never typed. Name the SHA that was measured (memory: name the commit you measured).
3. File upstream with a Java repro: `GavLsqbShape.java` is already Java against the engine API; trim it to the `replyknows` load plus the nogav timing. Issue first, PR only with the fix (memory: upstream issue before PR). A 7 percent effect on a 200,000-row 4-hop count is a real but small finding; attach the control (`knows2` flat) and the per-step ratio table.
4. Then check the finding (a) overlap (candidates.md, last section): idx 164 and idx 186 appear in both lists.
