I am writing the rules of the confirmation study down before its first run on the benchmark host.

**Question.** Should the default merge policy become `maxSegments` 2, `mergeFan` 2, `mergeTriggerRatio` 0.10, `splitBeam` true, the candidate I named above on 2026-11-10? The study also reports the other arms that the issue asks for. The write amplification bound is the one above: at most 13 rebuilt vectors per inserted vector.

**Pins.**

| What | Pin |
| --- | --- |
| tiervec | commit `608880487b817e219eee75c270de3433cd7b3aaf` (the merge of #148, which adds the harness program `PacedWrites`, the L2 metric in the harness format, and the SIFT prep script) |
| JDK | Temurin `25.0.5+8-LTS`, compiles and runs |
| JVM flags, all arms | `-Xms8g -Xmx8g -XX:+UseG1GC`, Vector API module on |
| sift128 | the 1,000,000 vectors of `sift-128-euclidean.hdf5` (ann-benchmarks), 128 dimensions, with its native L2 metric: I added L2 to the harness format, and the vectors stay as they are. The first 1,000 test vectors are the queries |
| dbpedia768 | the real DBpedia embeddings of #106 (first 768 dimensions renormalised, cosine), 999,000 vectors, 1,000 held-out queries |
| Host | i9-12900HK, turbo off, governor `powersave`, the solo lane (cores 0 to 11, six performance cores), nothing else running |
| Build threads | the library default, which is 4 on this lane |

I use the solo lane because a two-core lane would build with one thread by default, and a rebuild of 100,000 vectors of 768 dimensions with two threads took 80 s there in #121, too slow for this policy at 100 inserts per second.

**Common settings.** The base is 100,000 rows, drawn in an order fixed by seed 42 and built with one `rebuildFrom`. One writer then adds 80,000 more rows, evenly paced, at 400 per second (sift128) or 100 per second (dbpedia768). One searcher runs at 100 searches per second while it writes, and alternates the full and the split beam. The same paced searches run for 60 s on the idle index before and after the stream. `tailLimit` 2000, `smallLimit` 1000, no seal by age (so the layout does not change while it is measured), `M` 16, `efConstruction` 200, float32, `k` 10.

**1. Arms.** Each run is a fresh JVM. A round runs every arm on both datasets, the order of the datasets alternates, and the arms rotate by one place per round.

| Arm | Policy | Role |
| --- | --- | --- |
| `def` | `maxSegments` 8, `mergeFan` 4, no ratio (the current default) | baseline |
| `defaa` | `def` again | A/A control |
| `r10` | `maxSegments` 2, `mergeFan` 2, ratio 0.10; judged with the split beam on | candidate |
| `ref` | one `rebuildFrom` over all 180,000 rows, no stream | sealed reference |
| `cap1` | `maxSegments` 1 | information |
| `cap2` | `maxSegments` 2, `mergeFan` 2, no ratio | information |
| `r05` | as `r10`, ratio 0.05 | information |
| `r20` | as `r10`, ratio 0.20 | information |

Every arm but `ref` is measured with the split beam off and on.

**2. Figures.** After the stream and after the tier is idle: recall at 10 and p50 and p99 at `ef` 100, and p50 at matched recall@10 of 0.95 and 0.99 (the first beam width of a fixed grid that reaches the target and the one before it, interpolated linearly in recall; when the narrowest width, 10, already reaches it, the latency at that width), one search thread, one warm-up pass and 5 timed passes, against exact answers that the harness computes (a tie at the 10th place counts). During the stream: the busy share (the part of the stream during which a seal or a merge ran), back-pressure waits, the write amplification of the window (rows built by merges over rows added, from the end of the first merge into the largest segment to the end of the last one while the writer ran, with at least 5 such merges so that at least 3 lie between), the amplification of the whole stream, and the latency of the paced searches by phase. Also build, merge, and seal seconds, the final layout, bytes held, and peak resident memory.

**3. Verdict rule.** Per dataset. Ratios are paired by round, as the median with its 95% percentile bootstrap interval (10,000 resamples, seed 1).

| Gate | Figure | PASS | FAIL |
| --- | --- | --- | --- |
| 1, recall and latency match the current default | p50 at matched recall, `r10` over `def`, at 0.95 and at 0.99 | upper end at most 1.05 | lower end above 1.05, or `r10` reaches the target in fewer than half of its runs while `def` does |
| 2, write amplification | the window value of every `r10` run | every value at most 13 | any value above 13 |
| 3, keeps up | busy share and back-pressure waits of every `r10` run | busy at most 0.8 and no wait in every run | otherwise |

Anything between is GRAY, as are a gate 1 target with fewer than 5 pairs in which both reach it, and a gate 2 with a run that has no window and no value above 13. A gate 1 target that `def` reaches in fewer than half of its runs is not judged, and at least one target must be judged. I read the issue's "matches the current default on recall and latency" as the latency at the same recall; recall at a fixed beam width is reported and not judged, because the policies search different numbers of graphs.

**The revert line** of my comment of 2026-11-10: an `r10` run fails it when its p50 at matched recall is above 1.3 times the sealed graph's at a target (or it does not reach a target that the sealed graph reaches), its recall at `ef` 100 is more than 0.01 below the sealed graph's, or it does not keep up (gate 3's figures). The line fires on a dataset when every clean run, at least 5, fails it. That comment also named `maxSegments` 1 for small collections as the way back. This study does not decide that: its `cap1` arm is information only, and such a change would need a study of its own.

**Decision.** The default may become the candidate only if gates 1, 2, and 3 pass on both datasets and the revert line fires on neither. Otherwise the default stays, and if the revert line fires, the policy stays opt-in. GRAY counts as not shown, and there is no confirmatory rerun. A default change goes through a pull request with the test suite green. The information arms change nothing by themselves: if one looks better, it is the candidate of a new study.

The p99 bar I set earlier (in-merge p99 at most 2.0 times the quiet p99) is scored against the paced idle baseline after the stream, and also reported against the stream searches with no seal or merge. It is information and not part of the decision.

**4. Validity before verdict.** The job refuses to start if a source, script, or data file differs from its sha256, or on another JDK, lane, or CPU setting. A run stops the job when a harness check fails (a wrong live count, a failed worker, a malformed answer, a tier that is not idle 30 minutes after the stream), when it ran outside the lane's cores, without the vector kernels, with other options, or with another number of build threads. The throttle rule: a run is unclean when the core throttle time of any core of the lane, or the package throttle time, rose by more than 1 percent of the run's wall time, or cannot be read. An unclean run is not read, and its round is not repeated by hand. A run starts when the package is at most 70 C, after at most 600 s of waiting. A dataset is INVALID when the A/A median (`defaa` over `def`, p50 at matched recall, either target) is outside [0.95, 1.05] or its runs did not see the same rows, and WEAK when `r10` over `def`, `r10` over `ref`, or `defaa` over `def` has fewer than 5 clean pairs at the round cap. An INVALID or WEAK dataset reports nothing, and there is no decision until it is valid.

**5. Stopping rule.** Rounds 1 to 5 with every arm. Then rounds 6 to 8, one at a time and only with `def`, `defaa`, `r10`, and `ref` of a dataset that still lacks pairs. No round is added because a result looks close.

**6. Reruns.** None after PASS, FAIL, or GRAY. After INVALID or WEAK, one unchanged rerun of that dataset replaces the runs that reported nothing.

**7. Smoke.** Before the study, a short run (20,000 inserts) of `def`, `r10`, `cap1`, and `ref` on both datasets runs once. It checks the setup and the heat, and is never read as a result. If a smoke run is unclean under the throttle rule, I write an amendment here before the first timed run.

**8. Changes after a run.** Any change of arms, cells, settings, thresholds, or pins after a timed run is a new study with a new section written first.

**9. Reporting.** Every number I post is printed by the report script from the result files. Intervals, never a single percentage. INVALID and WEAK runs stay on disk with their reason.

**Limits.** Two datasets, 100,000 to 180,000 rows, inserts only (no deletes or replacements), one writer and one searcher, on one host. The sweep of `smallLimit` and `tailLimit` that the issue also asks for is a second study. Memory figures are descriptive.

**Checksums**, recorded before any run. The kit (these rules, the scripts, and the sources of that commit) is listed in its `SHA256SUMS`, whose sha256 is `91a52113ceccc0066160f0791733e38b3c8a7f1e0d9f4e3aeaa530b24e971228`. The data:

```
d5027eb2de435733ca260ff41928c70d560fcd0d512525e1c676cf82fec2e33f  real1m/meta.properties
c59713cc28b51c530b88bdc235d157efeca10790ba2813dba8c9ab4e221b21a4  real1m/vectors.f32
0b4dec8e92804442dc336747314d6b61f5519d42da9e5c74049f3ad05a0e4bd6  real1m/queries.f32
3e4c9ab11fd03621355118ec6d8ad5aff6eb20bb775176bee75186bf1a2a3df2  real1m/truth.i32
02efc2ef8bc9afccffcfd9092cf3d9b1e8dd43579aa3fc5e5d2383440cf50a40  sift128-l2/meta.properties
ac8e11ed111b09e882bcf0ef1a77ebdd36c89f495bce8fd596603f69c35148e6  sift128-l2/vectors.f32
bd4faea0cbb6d80054ef3b7554cef8298001ee9c15ce798352b86bc1a206d598  sift128-l2/queries.f32
da40e6eb2fb16e36c4b51118c74e988053b421a6808ba02fdd766df3f7e8062c  sift128-l2/truth.i32
```
