## Pass rules for the timed comparison of 64 against 1,024 slots, written before any run

These rules decide the timed condition of this issue. I will not change them after a timed run. A change would be a new study, with new rules posted first.

**What is compared**

| Arm | Code | `CHUNK_SHIFT` | Role |
| --- | --- | --- | --- |
| A | `9754ef8` | 10 (1,024 slots) | now |
| B | `570cfcc`, idea S3 of `docs/SCREEN-IDEAS.md` | 6 (64 slots) | the change |
| Z | the same code as A, in its own JVMs | 10 | A/A control |

A and B differ in that one line of `GraphIndex.java`. `GraphIndex` and the distance kernels of A are the same files as in `main` at `eec68b4`.

**8 figures, and every one counts**

On the live graph (`GraphIndex`) at dimension 768, on JDK 21.0.12 and JDK 25.0.5:

| Figure | What is measured |
| --- | --- |
| write at 10,000 and at 100,000 rows | time per row of single-thread `add` while an empty graph grows to that size, garbage collection included |
| search at 10,000 and at 100,000 rows | p50 of single-thread search on that graph, `k` = 10, `efSearch` 100 |

**Estimate**

Every run is a fresh JVM, and A, B, and Z run next to each other in rotating order. One round has, for each JDK, 2 JVMs per arm at 10,000 rows and 1 at 100,000, and an arm's value in a round is the geometric mean of its JVMs. A figure is the geometric mean of B/A over the rounds (above 1 means 64 slots are slower), with a 95 percent bootstrap interval over rounds (10,000 resamples, seed 1). Z/A is computed the same way. There are 18 rounds. More run only while a figure has fewer than 15 clean rounds, up to 22 rounds. A round is clean for a figure when all its runs finished, passed their checks, and lost at most 1 percent of their time to thermal throttling.

**Verdict of a figure, applied in this order**

| Verdict | Rule |
| --- | --- |
| INVALID | Z/A is outside 0.97 to 1.03 |
| WEAK | fewer than 15 clean rounds, or the upper end of the interval divided by its lower end is above 1.15, or the interval contains 1.03 and that quotient is above 1.05 |
| COST | the lower end is above 1.03 |
| WITHIN | the upper end is at most 1.03 (also marked as faster when it is below 1) |
| AT THE MARGIN | everything else: a narrow interval that contains 1.03 |

**The decision**

- 64 slots passes the timed condition of this issue when no figure is COST. AT THE MARGIN passes: it means no harm was shown, and it supports no speed claim.
- With any COST figure, 64 slots does not pass as it is. I report the intervals, and another chunk size is a new study with its own rules.
- A WEAK or INVALID figure reports no ratio. If the first run leaves any, the whole study runs once more, unchanged, and the second run is the one that I report and that decides, for all 8 figures. If the second run still leaves a figure unread, a COST figure among the read ones still fails 64 slots, and otherwise the condition stays open. There is no other rerun.
- The library tests are the other condition of this issue and are not part of this study.

**Why these limits**

- 3 percent is the margin of my rule for a change that is made for a reason other than speed, here lower memory: it is adopted when no figure has its lower end above 1.03. At 10,000 rows the screen shows only about 2 percent less memory with 64 slots, so a larger cost at that size or above would buy almost nothing.
- If the same code against itself moves by more than that margin, the figure cannot decide anything at it.
- The width is a quotient and not a difference, because a fixed difference on a ratio asks for more precision the further the ratio is from 1.
- Away from the margin the interval only has to size the cost. At the margin it has to be within about plus or minus 2.5 percent to say anything.
- 15 clean rounds are one and a half times the 10 runs per arm that I ask for when an effect is small.

<details>
<summary>Workloads, conditions, checks, and what is not covered</summary>

- Data: clustered synthetic vectors of dimension 768, cosine, default parameters (M 16, efConstruction 200, alpha 1.0).
- Each JVM first builds a graph of 10,000 rows that is not timed. At 10,000 rows it then times 2 builds, each from an empty graph after a garbage collection, and searches the second. At 100,000 rows it times 1 build and searches it. Search: 1,000 queries, 10 warm-up passes, then 10 timed passes.
- Conditions: one x86-64 machine with AVX2 (8 float lanes), turbo off, every JVM on the same two cores, `-Xms4g -Xmx4g -XX:+AlwaysPreTouch --add-modules jdk.incubator.vector`, G1. The JDK 21 compiler builds both arms, and both JDKs run the same class files.
- The job stops and reports nothing if a run loads the chunk class of another arm, reads another chunk length from the graph object than its arm's, uses another JDK, other cores, or other settings, does not use the Vector API kernels with 8 float lanes, loses a row, or returns answers that differ in one bit from the other runs of the same size and JDK (A, B, and Z alike).
- A launch that runs out of time before the 18 rounds are done prints no figure and is continued, keeping the finished runs.
- One setup run comes first. It reports no figure.
- Not covered: the small collections where the memory is saved (their speed is not timed), other sizes and dimensions, replace, delete, and consolidation, concurrent writers or search during writes, filters, SQ8, seals and merges of the tier as such, aarch64, 16 float lanes, and native images. There is no correction for testing 8 figures.

</details>
