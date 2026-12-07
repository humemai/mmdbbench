These are the pass rules for measuring what #105 costs in speed, written before the first run of this study. I will not change them after a timed run. A change would be a new study, with new rules posted first.

**What is compared**

| Arm | Code | Role |
| --- | --- | --- |
| A | `cbc3be7`, the parent of the #105 merge | before |
| B | `9128fa7`, the merge of #105 | after |
| Z | the same code as A, in its own JVMs | A/A control |

I compare the merge with its parent because only `VKern.java` differs between them under `src/main`, so a difference belongs to #105. Current `main` has other changes there, but its `VKern`, `VKernels`, `Kern`, and `Kernels` files are the same as in B.

**14 figures, and every one counts**

On each of JDK 21.0.12 and JDK 25.0.5: nanoseconds per call of `dot`, `l2`, and `dotQ8` at 768 and at 128 dimensions, and the p50 of single-thread search at the default `efSearch` (100).

**Estimate**

Every run is a fresh JVM, and A, B, and Z run next to each other in rotating order. One round has 6 JVMs per arm for the kernels and 2 per arm for the search, and an arm's value in a round is the geometric mean of its JVMs. A figure is the geometric mean of B/A over the rounds (above 1 means the fixed order is slower), with a 95 percent bootstrap interval over rounds (10,000 resamples, seed 1). Z/A is computed the same way. There are 24 rounds. More run only while a figure has fewer than 20 clean rounds, up to 28 rounds, and no new work starts after 11.5 hours. A round is clean for a figure when all its runs finished, passed their checks, and lost at most 1 percent of their time to thermal throttling.

**Verdict of a figure, applied in this order**

| Verdict | Rule |
| --- | --- |
| INVALID | Z/A is outside 0.97 to 1.03, or (search only) recall B/A or Z/A is outside 0.995 to 1.005 |
| WEAK | fewer than 20 clean rounds, or the upper end of the interval divided by its lower end is above 1.15, or the interval contains 1.03 and that quotient is above 1.05 |
| COST | the lower end is above 1.03 |
| WITHIN | the upper end is at most 1.03 (also marked as faster when it is below 1) |
| AT THE MARGIN | everything else: a narrow interval that contains 1.03 |

**Why these limits**

- 3 percent is the margin I allow a change made for correctness. It is the margin of the earlier run, unchanged.
- If the same code against itself moves by more than that margin, the figure cannot decide anything at it.
- The width is a quotient and not a difference, because a fixed difference on a ratio asks for more precision the further the ratio is from 1.
- Away from the margin the interval only has to size the cost, and about plus or minus 7 percent separates a few percent from tens of percent. At the margin it has to be within about plus or minus 2.5 percent to say anything.
- 20 clean rounds is twice the 10 runs per arm that I ask for when an effect is small.
- #105 changes only rounding, so a different recall would mean the two searches are not comparable.

**Reading the study**

- It is a valid A/B when all 14 figures are COST, WITHIN, or AT THE MARGIN.
- A WEAK or INVALID figure reports no ratio. If the first run leaves any, the whole study runs once more, unchanged, and the second run is the one I report for all 14 figures. A figure that is still WEAK or INVALID then stays unreported. There is no other rerun.
- The job stops and reports nothing if a run loads another `VKern.class` than its arm's, uses another JDK, other cores, or other settings, does not use the Vector API kernels with 8 float lanes, misses a figure, or if B returns different result bits early and late in the same JVM.
- One short setup run comes first. It reports no figure.
- These rules measure the cost. The decision on the sum is a separate step, made from the intervals.

<details>
<summary>Workloads, conditions, and what is not covered</summary>

- Kernels: about 2 million warm-up calls per kernel and length, then 15 timed blocks. The value of a run is total time divided by calls, so garbage collection is included. The data stays in cache, the calls are independent of each other, and the vector offsets change from call to call, so one JVM covers many alignments.
- Search: 20,000 clustered synthetic vectors of dimension 128, cosine, default parameters, built with one thread; 1,000 queries, `k` = 10; 10 warm-up passes, then 10 timed passes.
- Conditions: one x86-64 machine with AVX2 (8 float lanes), turbo off, every JVM on the same two cores, `-Xms1g -Xmx1g -XX:+AlwaysPreTouch --add-modules jdk.incubator.vector`. The JDK 21 compiler builds both arms, and both JDKs run the same class files.
- Not covered: aarch64, 16 float lanes, native images, other JDKs, search at 768 dimensions, SQ8 search, and concurrent search. There is no correction for testing 14 figures.

</details>
