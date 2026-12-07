I am writing the rules of this study down before its first run on the benchmark host.

**Question.** Can `MergeMode.INSERT` replace `REBUILD` as the default? The bounds are the ones decided above on 2026-11-27. All of them must hold in every cell.

**Pins.**

| What | Pin |
| --- | --- |
| tiervec | commit `96f56d9c08a6c6e3c92446ca2e28e4f35123f1ce` (the merge of #145, which adds the harness program `MergeGenerations`) |
| JDK | Temurin `25.0.5+8-LTS`, compiles and runs |
| JVM flags, both modes | `-Xms6g -Xmx6g -Xmn512m -XX:+UseG1GC -XX:+AlwaysPreTouch`, Vector API module on. The young generation is fixed so that the heap figure follows what a merge keeps and not how G1 sizes its young generation |
| Data | the real DBpedia embeddings of #106 (first 768 dimensions renormalised, cosine): 999,000 vectors and 1,000 held-out queries (sha256 below) |
| Host | i9-12900HK, turbo off, governor `powersave`, a compare lane with cores 0 and 2, claimed as memory-bound, no other lane job beside it, 2 build threads |
| Graph | `M` 16, `efConstruction` 200, float32 |

**Cells.** The base is 100,000 rows, drawn from the 999,000 in an order fixed by seed 42 and built with one `rebuildFrom`. Then 10 generations. Each generation deletes d percent of the rows that are live at its start (chosen by the seed), adds a percent of the base count from unused rows, seals the tail, and calls `mergeNow()`. a is 1 or 10 and d is 0 or 10, so four cells. The worker never seals or merges by itself (tail limit and segment cap out of reach, no merge rate limit), so the timed merge is the one the harness calls. Both modes see the same writes. I read "10% of the rows deleted" as 10 percent of the live rows per generation: the cell a=10, d=10 stays at 100,000 rows, the cell a=1, d=10 shrinks to 41,381, and the hidden share of the large segment stays near 10 percent, below `deadFraction` 0.3, so an insert merge never falls back to a rebuild.

**1. Arms.** `REB` (rebuild), `INS` (insert), and `REBaa` (rebuild again, the A/A control, in the cell a=10, d=10). Each run is a fresh JVM. A round runs every arm of every cell once. The cells rotate by one place per round, and so do the arms inside a cell, so the two arms of a pair run next to each other.

**2. Figures.** Per generation: seconds of `mergeNow()`, peak heap of the merge from the GC log (the largest occupancy before a pause, from after the collection forced before the merge up to and including the collection forced after it), and recall at 10 with `ef` 100 against exact search over the live rows for 1,000 queries. After generation 10: p50 at `ef` 100, one search thread, one warm-up pass and 5 timed passes. Per run: that p50, the median merge seconds over the 10 generations, and the largest of the 10 merge peaks. Seal seconds, first-build seconds, memory, and the occupancy after pauses are information only.

**3. Verdict per cell.** Ratios `INS` over `REB`, paired by round, as the median with its 95% percentile bootstrap interval (10,000 resamples, seed 1).

| Figure | PASS | FAIL |
| --- | --- | --- |
| recall | at every generation the median over rounds of recall `INS` minus `REB` is at least -0.01 | otherwise |
| p50 | upper end at most 1.05 | lower end above 1.05 |
| merge seconds (cells with a=10) | upper end at most 0.50 | lower end above 0.50 |
| peak heap | upper end at most 1.00 | lower end above 1.00 |

Anything between PASS and FAIL is GRAY. `INSERT` may become the default only if every figure passes in every cell. GRAY counts as not shown: the default stays, and there is no confirmatory rerun. A pass at 100,000 alone does not change the default, because the 999,000 stage gets its own comment before it runs. A FAIL at 100,000 ends the question.

**4. Validity before verdict.** The job refuses to start if a source, script, or data file differs from its sha256, or on another JDK or lane. A run stops the job when a harness check fails (a merge that did not take the path of its mode, a wrong live count, a malformed or deleted answer, exact answers that do not match a full scan), when it ran outside the lane's cores, without the vector kernels, or with other flags, or when the GC log does not show the two forced collections where the harness has them (50 ms slack). The throttle rule: a run is unclean when the core throttle time of the lane's two cores, summed, rose by more than 1 percent of the run's wall time, or cannot be read. An unclean run is not read, and its round is not repeated by hand. A run starts when the package is at most 70 C, after at most 600 s of waiting. INVALID: the A/A median of p50 is outside [0.95, 1.05], of merge seconds outside [0.90, 1.10], or of peak heap outside [0.95, 1.05], or runs that should see the same rows did not. WEAK: fewer than 5 clean pairs for any pair at the round cap. INVALID and WEAK report nothing.

**5. Stopping rule.** Rounds 1 to 5, then one more round at a time until every pair has 5 clean pairs, cap 8 rounds. No round is added because a result looks close.

**6. Reruns.** None after PASS, FAIL, or GRAY. After INVALID or WEAK, one unchanged rerun replaces the run that reported nothing.

**7. Smoke.** Before the study, one round of every arm and cell with 2 generations runs once. It checks the setup and is never read as a result.

**8. Changes after a run.** Any change of arms, cells, settings, thresholds, or pins after a timed run is a new study with a new section written first.

**9. Reporting.** Every number I post is printed by the report script from the result files and GC logs. Intervals, never a single percentage. INVALID and WEAK runs stay on disk with their reason.

**Limits.** One real data set at 768 dimensions with cosine similarity, 100,000 base rows, one search thread, merges called by the harness and not picked by the merge policy, no writes or searches during a merge, and the heap only (the rows stay outside the heap, and process memory is not judged).

**Checksums**, recorded before any run. The kit (these rules, the scripts, and the sources of that commit) is listed in its `SHA256SUMS`, whose sha256 is `aacb5fb46ebe11b6a94a63045594b2a1bacda8782ddb255a2f5d3781ef53258e`. The data:

```
d5027eb2de435733ca260ff41928c70d560fcd0d512525e1c676cf82fec2e33f  real1m/meta.properties
c59713cc28b51c530b88bdc235d157efeca10790ba2813dba8c9ab4e221b21a4  real1m/vectors.f32
0b4dec8e92804442dc336747314d6b61f5519d42da9e5c74049f3ad05a0e4bd6  real1m/queries.f32
3e4c9ab11fd03621355118ec6d8ad5aff6eb20bb775176bee75186bf1a2a3df2  real1m/truth.i32
```
