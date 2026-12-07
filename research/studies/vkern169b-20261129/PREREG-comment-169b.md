These are the pass and decision rules for timing a cheaper fixed lane order (PR #214), written before the first timed run of this study. I will not change them after a timed run. A change would be a new study, with new rules posted first.

**What is compared**

| Arm | Code | Role |
| --- | --- | --- |
| A | `cbc3be7`, the parent of the #105 merge | before |
| B | `9128fa7`, the merge of #105, with `VKern.java` of `e17a9d0` | the cheaper fixed order |
| Z | the same code as A, in its own JVMs | A/A control |

B adds the lanes in the same order as #105, so it returns the same result bits. `VKern.laneSum` adds the upper half to the lower half with a constant shuffle and then reads four lanes one by one, where #105 takes every step with `slice`. Only `VKern.java` differs between A and B under `src/main`. `VKernels` (flat search) and `NKernels` (native images) are unchanged.

I picked this shape from a rough screen on another machine. The screen only chose between shapes, and I report no figure from it.

**Same as the first study** ([rules](https://github.com/humemai/tiervec/issues/169#issuecomment-7224291468)): the 14 figures, the workloads, JDK 21.0.12 and 25.0.5, the machine and its conditions, the estimate (B/A over 24 rounds with a 95 percent bootstrap interval, Z/A the same way), the clean-round rule, the five verdicts and their limits, the number of rounds and the stop rules, the checks that stop the job, one short setup run that reports no figure, and one unchanged rerun of the whole study if any figure is WEAK or INVALID.

**Decision**

The study is valid when all 14 figures are read (COST, WITHIN, or AT THE MARGIN). The rules apply in this order.

| Outcome | Rule | What follows |
| --- | --- | --- |
| PASS | no figure is COST | I merge the pull request, and the next release has this order. |
| PASS FOR SEARCH | neither search figure is COST, and every kernel figure that is COST has the upper end of its interval below the lower end that #105 had for the same figure ([result](https://github.com/humemai/tiervec/issues/169#issuecomment-7257418051)) | I merge the pull request and write the remaining kernel cost here before the release. |
| FAIL | anything else | I do not merge on this result. I then decide between #105 as it is, this order although it costs, and another way to handle the one-ulp difference. |

If a figure is still unread after the rerun, nothing passes and I do not merge on this study. A merge also needs green checks on the merged head and a `VKern.java` identical to the one timed.

<details>
<summary>Limits</summary>

- The comparison with #105 in PASS FOR SEARCH is between two studies on the same machine with the same harness. It is not paired.
- The check that stops the job when B changes result bits inside one JVM cannot see `dotQ8`, in this study or the first one: the value it compares is zero for every `dotQ8` cell. `VKernFixedOrderTest` covers the bits of `dotQ8`.
- Not covered, as in the first study: aarch64, 16 float lanes, native images, other JDKs, search at 768 dimensions, SQ8 search, and concurrent search. Flat search is not timed and its code does not change. There is no correction for testing 14 figures.

</details>
