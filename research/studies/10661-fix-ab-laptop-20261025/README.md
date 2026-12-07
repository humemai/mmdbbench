<!-- REMOVE WHEN: the upstream PR for #10661 is merged or withdrawn and the numbers are in it. Then `git worktree remove ~/build-scratch/wt-uf-*` and delete ~/build-scratch/uf-lib. -->
# A/B for the #10661 fix: capacity of the pending index-key map (prepared 2026-10-25, nothing timed yet)

What: a pending insert keeps small objects alive until commit and every young collection copies them (ArcadeData/arcadedb#10661, about 1.5 KB per record). `TransactionIndexContext.addIndexKeyLock` creates a `new HashMap<>()` per pending index key; its 16-slot table is allocated on the first put and most keys hold one entry. The only change low-hanging and safe enough for a PR is fix idea 1 of the issue: `new HashMap<>(2)` (a 2-slot table, 24 B instead of 80 B: 56 B of the 1.5 KB, 3.7% of the survivors, in a model). The other ideas (int-keyed `SlotRebaseBuffer`, dropping the property map after `save()`) touch the commit-time slot merge and are left to the maintainers. Branch `up-fix-10661` in `~/build-scratch/wt-up-10661` (commit in `pairs.txt`).

## Arms and program
A = upstream main `c5dc1111cc`, B = main + the commit. `PendingInsertGC.java` (`600000 10000`): 100,000 warm-up documents, `System.gc()`, then 600,000 documents `{id, grp, cat, val, txt}` through `newDocument(...).set(...).save()`, 10,000 per transaction, one UNIQUE index on `id`, one thread. JDK 21 as the issue, `-XX:+UseSerialGC -Xmn48m` (the native library's young generation), container 4g / `-Xmx3g`, cores 6-7. It prints the insert loop (ms), the young pauses (ms), the young collection count, the old-generation growth (MB) and the full collections (must be 0).

## Figures and rule (written before any run)
- Deterministic evidence first: `old generation growth` (the bytes that survived a young collection long enough to be promoted) and `young collections`, as the median of the per-round B/A in `summ.py`. The model says growth B/A about 0.96; the change is worth a PR only if the median is at most 0.98 over >= 10 clean pairs. At 0.99 or above the effect is below its own claim: withdraw (do not open the PR) and say so on the issue.
- `young GC pauses total` and `insert loop total` go through `tools/ab.py --noise` (rounds 0..14 then +2 until the young-pause figure has >= 10 clean pairs, at most 30). The pause effect expected is at most 4% and may sit inside the noise: it is claimed only if its CI excludes 1, otherwise the PR says "not measurable". The insert loop must not get slower: B/A upper CI bound <= 1.02, else withdraw.
- Void: any run with `full collections` not 0 (the growth would include a full collection's copy); a run without the five RESULT lines; fewer than 10 clean pairs (rerun `OUT=ab2`, never report); a round the thermal or collision gates flagged.
- Not claimed: anything about G1, the native library's GC (this is JDK 21 Serial with a 48 MB young generation, which models it), other record shapes, or the other fix ideas.

## How to run
Queue line: `10661-fix-ab-laptop-20261025 OUT=ab`. By hand: `NIGHT_DEADLINE=$(( $(date +%s) + 8*3600 )) bash run_ab.sh > run.log 2>&1`. Untimed dry run: `NIGHT_DRY=1 CORES=14-15 NROUNDS=1 MAXR=1 NIGHT_LOCK=$HOME/build-scratch/uf-dry.lock OUT=$PWD/dry bash run_ab.sh`. Output as in the 10704 study (`ab/summary.txt` has the unit-less lines).

## Estimates (a model)
A run is about 30-60 s (700k documents plus the container start); a round about 2-3 min; 16 rounds about 40-50 min, plus the two builds (the A build is shared with the 10704 study).
