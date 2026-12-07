# Why X0 (an unchanged copy) differs from the real tier in the record-id reuse probe, and what oldRank1 and staleHits mean

Written 2026-11-08 21:12 KST. Read only: no java, no harness, no queue. Sources: the digest `research/own-vector-t23-t25-rid-reuse-20261108.md`, the raw outputs `$BUILD_SCRATCH/own-vector-20261107/ridreuse/results/REAL.out` and `X0.out`, the probe `repros/own-vector-20261107/src/harness-test/RidReuseProbe.java` (cited as PR), the runner `src/harness/test-ridreuse.sh`, the study copy `src/tier/main/TieredIndex.java` (TI-study) and the library `$REPOS/humemai/tiervec` main (TI-main, `src/main/java/com/humemai/vec/TieredIndex.java`). The per-checkpoint numbers below come from two small `uv run --no-project python -I` scripts over REAL.out and X0.out (the `hard+` delta of each `CK` line and the `CASE` lines).

## Verdict

**Both differences are explained, and neither is a new tiervec bug.** (a) `oldRank1` is a PROBE FLAW: it counts a chance rank 1, not a stale vector. (b) The X0 versus real differences (`lostDeletes` 1 in X0 seed 11, `staleHits` 1 in real seed 12) are a real, rare race in the study's copy of `TieredIndex.java`, which predates the fix in tiervec main: it is the already filed and closed issue humemai/tiervec #26 (fixed by commit `410694a`, 2026-11-08 02:51 KST, before the probe ran). X0 is also a bad control by construction: its case c1 runs a free-running reader thread beside a merge swap, so two runs of one seed cannot be bit-identical, and the code it copies has the race. No draft issue is written: the race is already public, filed, and fixed in main.

## (1) What the counters count

All in `RidReuseProbe.java`:

- `lostDeletes`: in `verifyHits` (PR:176), a hit whose id is dead in the model (`cu < 0`). It is incremented for every search result that is checked, in quiet checkpoints and in the concurrent reader.
- `staleHits`: in `verifyHits` (PR:183), a hit of a live id whose score is not the score of its current vector but equals the score of an older vector of the same id (loop PR:179-182). Same two callers.
- `oldRank1`: in `checkId` (PR:357-363) and in the reader (PR:451). The query is an OLD vector of id X (a random older generation, PR:357-359). `oldRank1` is incremented when the first hit has id X, whatever its score. A hit with X's current vector is a correct hit with the current score; any other score would already have raised `staleHits` or `wrongScore` in `verifyHits`, and both are 0 for these hits. The counter is part of the hard sum (PR:54-56) and so of the pass flag.

The old and the current vector of X are independent random unit vectors (`vec`, PR:113-124: the generation is part of the seed). The current vector of X is the nearest of the live ids to a random query with probability about 1 / live, in any dimension. That is what the counter counts.

## (2) Is the probe deterministic by design, and where it is not

Deterministic by design: the model and all vectors (`SplittableRandom` seeded from seed, id and generation: PR:114; the case rng `seed * 7919 + name.hashCode()`: PR:238, and String hashCode is fixed), the sample choice, the order of the writer operations, `detCfg` (PR:216-218: `tailLimit` 2^28, no age seal, `maxSegments` 1000, `deadFraction` 1.01, so only `sealNow` and `mergeNow` seal and merge). Evidence that this holds for everything quiet: for the three seeds `oldRank1` is identical in REAL and X0 (11, 4, 7), the `hard+` of every checkpoint of n3000d32c is identical in REAL.out and X0.out, and n3000d32 (L2) and n3000d32c (cosine) give the same `oldRank1` (11, 4, 7) in REAL.out, as expected for unit vectors of the same seed (same ranking).

Sources of nondeterminism, and whether each can change a counter between two runs of one seed:

| Source | Where | Can change a counter? |
|---|---|---|
| Free-running reader thread: it searches as often as the CPU allows, a random id each time; its counters are folded into the case at `finish()` | PR:404-475; started in c1 (PR:631), c2 (PR:672), f (PR:778) | YES. The number and timing of its searches against the merge swap decide whether a search overlaps the swap. This is the one that matters. |
| Merge on a helper thread (`mergeNow`), throttled by `mergeRatePerSec` (`parkNanos`, `System.nanoTime`); `Mrg.start` polls `activity == 2` and sleeps 250 ms | PR:480-540; throttle in TI-study `build` | YES, through wall time: when the swap happens relative to the reader. The window is confirmed (`windowGroupsConfirmed`), but the moment of the swap is not fixed. |
| Background worker `tiered-worker` | TI-study:345; it does real work only in f_fuzz_background (the other cases have no due task) | In f only: which operations fall inside a seal or merge changes. The final quiet checkpoint does not depend on it. |
| `buildThreads` 2 (parallel graph build) | PR:213 (last argument of `tcfg`); TI-study:833 | Possible for the ANN results of plain searches; not shown. Quiet checkpoints had identical `hard+` in REAL and X0. |
| JIT warm-up and GC: REAL runs its 13 runs in one JVM (n3000d32c seeds are runs 7 to 9), X0 starts a fresh JVM | runner `run_probe` | Only through timing, so only through the reader and the merge thread. |
| `HashSet` order in `verifyHits` | PR:158 | No (membership only). |
| `System.nanoTime` deadlines (20 s wait for the merge, 120 s `awaitIdle`) | PR:503, PR:294 | Only as timeouts (0 in all runs). |
| JDK, flags, jars | runner `JAVA_FLAGS`, `JDK` | No: the same for REAL and X0 (java 25.0.5 in both outputs). |

## (3) Why X0 differs from the real run on the same seed

Same JDK, same flags, same sources, same probe class. The runner differs only in the class path prefix (X0: `mutants/X0/classes`, REAL: `harness/classes`) and in the matrix (`mut`, 3 runs, versus `full`, 13 runs). The differing counters are not in a quiet check. From REAL.out and X0.out (script), n3000d32c:

| seed | c1 checkpoint `hard+` sum, REAL / X0 | c1 `CASE violations`, REAL / X0 | left over (the reader), REAL / X0 | counter that differs |
|---|---|---|---|---|
| 11 | 6 / 6 | 8 / 9 | 2 / 3 | X0 `lostDeletes` 1 (RUN rows: REAL 0, X0 1) |
| 12 | 2 / 2 | 4 / 3 | 2 / 1 | REAL `staleHits` 1 (RUN rows: REAL 1, X0 0) |
| 13 | 0 / 0 | 0 / 0 | 0 / 0 | none |

The attribution to the reader is inferred by the checkpoint arithmetic above: the probe prints no line for a wrong answer, so the hit itself is not in the output. It matches what tiervec recorded for #26 (a deleted id and an older vector of a re-added id, both in `c1_reuse_in_merge`).

The mechanism, in TI-study. `searchImpl` reads `view` once (TI-study:466) and decides per row, at scan time, whether a segment copy is hidden by the floor map (`segFilter`, TI-study:507-515). `doMerge` swaps in the new view (TI-study:786) and calls `cleanupFloor` (TI-study:787, body 816-827) in the same locked block; the cleanup drops every floor entry that no segment of the NEW view needs. A search that took the old view before the swap and still scans an old segment after the cleanup finds no floor entry, so the hidden copy is valid again: a deleted id (`lostDeletes`) or the older vector of a re-added id (`staleHits`) comes back. `grep -c "held\|readers"` on TI-study gives 0, so the study copy has no protection. TI-main has it: `enter` raises a reader count on the view and re-reads the view (TI-main:630-650), `publish` holds a replaced view that has readers (TI-main:740-744), `settleFloor` keeps the entries a held view needs (TI-main:751-756). Public record: issue humemai/tiervec #26 (closed 2026-11-07 18:55 UTC) with the deterministic test `RidReuseSwapRaceTest`, and a CI rate of 1 in 8 runs of the fast variant. In this study the race showed in 2 of 16 c1 runs (13 real plus 3 X0), all with the same reader.

This also explains why T24 holds: its cases (c2, s, f) showed no `lostDeletes` or `staleHits` in 13 of 13 runs, and the case that shows them, c1 (old copies in the segments that a merge replaces, with a reader), is a T23 case.

## (4) Verdict and what to change

PROBE FLAW for `oldRank1` and for the control. Not a new TIERVEC BUG. For `lostDeletes` and `staleHits` it is a known TIERVEC BUG that the study's copy still contains.

What tiervec already did (public code): `$REPOS/humemai/tiervec/src/test/java/com/humemai/vec/RidReuseProbe.java:443` counts `oldRank1` only when the rank 1 hit has the score of the old vector against itself (`close(score, score(qo, qo))`), which is a resurrected ghost and nothing else. Its commit message (`2f86157`) says that about 14000 such queries per run on 3000 live ids give 3 to 17 chance rank 1 hits, the same on JDK 21 and 25.

Chance check on this study's data (script): per n=3000 run the checkpoints check at most 22290 dead plus touched ids (41 `CK` lines each), so at most about 22290 / 2820 = 7.9 chance rank 1 hits are expected per run with 2820 to 3000 live ids. The 9 n=3000 real runs have `oldRank1` between 3 and 11, mean 6.3 (57 in 9 runs, REAL.out RUN rows). The n=20000 runs: at most 19000 / 20000 = 0.95 expected per run, observed 1 in 4 runs (sum 1). The counts fit chance, and the repeat of the same count for the same seed in REAL and X0 fits a deterministic sample, not a tier fault.

Changes that make X0 bit-identical to the real run and the probe a valid test:

1. `oldRank1` counts a rank 1 only with the old vector's own score (as in tiervec `RidReuseProbe.java:443`). This changes a pre-registered rule: record it as an amendment in `PREREGISTRATION.md` and `CHANGELOG.md`, keep the 20:31 KST digest as the scored result of the rule as written, and score new runs under the amendment. The old logs cannot be rescored: they do not print the score of the rank 1 hit.
2. Add a probe flag that turns the reader off, and run the T25 variants (X0, M1 to M3) without it, as tiervec did (reader a parameter, fast variant without it). Then the merge window cases are deterministic, X0 and the real run have equal counters in every case, and "X0 passes" is a testable claim. Keep the reader for the T24 survival rows and report it as a race probe with a rate, not as an exact counter.
3. Port the #26 fix (reader count on views, held views, deferred floor cleanup) to the study copy, or state in the pre-registration that the study copy is the pre-#26 import and that `lostDeletes` and `staleHits` in c1 with a reader are the known race. This is a decision about what the study tests; the library is already fixed.
4. Run the real tier and X0 in the same way (each in a fresh JVM with the same matrix), so that they do not differ in warm-up.

## (5) What oldRank1 58 in 10 of 13 runs means for a user

Benign. The 58 hits are queries equal to an old vector of a reused id where the id's CURRENT vector, with its correct current score, happens to be the nearest of about 3000 ids. A user gets correct results: the old vector is gone and the id only appears with the vector it has now. The three T23 rates agree (allow-one, plain self and top 10 all 0 of 190790 reused ids, digest). The harmful part is the other one: `staleHits` 1 and `lostDeletes` 1 are user-visible wrong answers, in a rare window (a search that overlaps a merge swap), fixed in tiervec main.

## Extra run (optional, not needed for the verdict)

The verdict needs none: it comes from the checkpoint arithmetic, the unchanged code, and the public #26. To confirm that an X0 with the reader off is bit-identical, the probe edits 1 and 2 above come first (the queue guard denies java in a session shell), then a new runner `test-ridreuse-v2.sh` (a copy of `test-ridreuse.sh` with the reader off in the `mut` runs and X0 run twice). The line, to add only after those edits exist (format of `MEASURE-QUEUE.txt` line 36):

```
ownvec-tier-ridreuse-test-v2 | 0 | 3 | 3 | 8-11 | bash $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/own-vector-20261107/src/harness/test-ridreuse-v2.sh > $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/own-vector-20261107/logs/ridreuse-test-v2.out 2>&1
```

Pass condition to pre-register before it runs: X0 run 1 and X0 run 2 have equal values in all 9 exact counters and equal `CASE` lines for seeds 11, 12, 13, and both pass under the amended `oldRank1`.
