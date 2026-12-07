# DRAFT, not posted: pre-registration of the INSERT against REBUILD study (humemai/tiervec#16)

The kit is NOT built (section 6). The bounds are the ones approved on the issue on 2026-11-27. The choices marked MINE need no new word from the owner but must be in the posted text.

---

**Question.** Can `MergeMode.INSERT` replace `REBUILD` as the default? Only if all four bounds hold: recall at 10 within 0.01 of `REBUILD`, p50 at most 1.05 times, median merge time at 10 percent change at most half, and peak heap not higher.

**Data.** The real 768-dimension set of #106. 100,000 first, 999,000 in a second stage. A fail at 100,000 ends the question. A pass at 100,000 alone does not change the default: the 999,000 stage is registered in its own comment before it runs (MINE, because the set holds 999,000 rows, so the base and the added rows at that size have to be defined anew).

**Cells (100,000).** Base: 100,000 rows drawn with a fixed seed from the 999,000, built with one `rebuildFrom`. 10 generations. Each generation adds a percent of the base count from the unused rows and deletes d percent of the base count among the live rows, chosen with the seed (MINE: per generation), then seals the tail and calls `mergeNow()`. a is 1 or 10, d is 0 or 10: four cells. The worker never seals or merges by itself in this study (tail limit and segment cap out of reach, no merge throttle), so a timed merge is the one the harness calls (MINE).

**Arms.** `REBUILD`, `INSERT`, and `REBUILD` again as A/A control in the cell a=10, d=10 (MINE: the standard of my timed studies). Each run is a fresh JVM. 5 runs per arm and cell; a round runs every arm of every cell once, in an order rotated per round.

**Host.** `compare1` (cores 0 and 2), memory-bound class, no other lane job beside it, 2 build threads, same JVM flags in both arms, turbo off, governor `powersave`.

**Figures.** Per generation: seconds of `mergeNow()`; peak heap from the GC log (largest occupancy before a collection between the start of the merge and the first collection after its end); recall at 10 with `ef` 100 against an exact scan of the live rows (200 held-out queries). After generation 10: p50 at `ef` 100, one thread, one warm-up pass and 5 timed passes.

**Verdict, per cell.** Ratios INSERT over REBUILD paired by round, median with a 95 percent bootstrap interval (10,000 resamples, seed 1).
- recall: PASS when at every generation the median difference INSERT minus REBUILD is at least -0.01.
- p50: PASS when the upper end of the interval is at most 1.05; FAIL when the lower end is above 1.05.
- merge time (cells with a=10): PASS when the upper end of the interval of the median per-generation ratio is at most 0.50; FAIL when the lower end is above 0.50.
- peak heap: PASS when the upper end of the interval is at most 1.00; FAIL when the lower end is above 1.00.
Anything between is GRAY. INSERT becomes the default only if every figure passes in every cell. GRAY counts as not shown: the default stays, and there is no confirmatory rerun.

**Validity and the throttle rule, before any run.** A run stops the job when a harness check fails or it ran outside the lane's cores. A run is unclean when the throttle time of the lane's cores during it is above 1 percent of its wall time or cannot be read; an unclean run is not read and its round is not repeated by hand: rounds are added until every pair has 5 clean pairs, cap 8 rounds. The A/A median of p50 must lie in [0.95, 1.05] and of merge time in [0.90, 1.10], else INVALID. Fewer than 5 clean pairs at the cap: WEAK. INVALID and WEAK report nothing. Start gate 70 C, at most 600 s of waiting. Any change after a run is a new study.

**Reporting.** Every number is printed by the report script from the result files.

---

## 6. What is missing before this can run (the build list)

1. Harness, public pull request in tiervec: a new file in `src/bench/java/ai/humem/tiervec/` (so `Bench.java` stays as it is) with the generation loop and a merge-mode switch, reading only the selected rows of `vectors.f32`, printing one line per generation with the JVM uptime at merge start and end (for the GC log); a step in the CI job that compiles and smoke-runs it on generated data.
2. Kit folder `ins16-20261127` on the model of `jvh121-20261125` (`run_ab.sh`, `config.env`, `study.py`, `report.py`, `SHA256SUMS`, `data.sha256` copied from the checksums of #121, same JDK and data directory), with a dry-run mode.
3. Stopped by a refusal: the laptop queue guard blocked a read of the CI workflow and of the merge throttle code because the command held the word `java`. I did not retry it another way.

## 7. Claims and hours (estimates)

`smoke` (compare1, memory-bound, 10 GB; one run of each arm at 100,000 with 2 generations; about 0.3 h), then `main100k` (same lane; about 11 h: a rebuild of 100,000 with 2 threads took 80 s in #121, so a `REBUILD` run of 10 generations is 18 to 25 min and an `INSERT` run about 6 min; the harness itself is not measured). `main100k-r2` only after INVALID or WEAK.
