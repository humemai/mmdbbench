I have written the study kit and the rules for this screen. Nothing has run on the benchmark host and nothing is queued. These are the rules, set before any run.

**Decision rule**

- A speed claim is made only at matched recall@10 (0.95 and 0.99). Per cell and target, the p50 ratio of `sq8` to float32 is paired over 5 runs. The faster side must be at 0.90 or lower, and the 95% bootstrap interval of the median ratio must exclude 1.00. This holds in both directions (`sq8` faster or slower). Anything else is "no speed claim".
- A target is not judged when either arm does not reach it, or when the narrowest beam width is already above it.
- Memory has no verdict: bytes held and resident memory (after the build, and peak) are reported as medians.
- p99, recall at `ef` 100, and build time are reported without a verdict.

| What | Value |
| --- | --- |
| Commit | `9b9ce79` (harness `Bench`) |
| Cells | sift128 and dbpedia768, at 100k and 1M (999,000 vectors for dbpedia768), on the JVM (Temurin 25.0.5) and as a native image (GraalVM Community 25.0.2) |
| Graph and search | one sealed graph, `M` 16, `efConstruction` 200, 4 build threads, one search thread, 1,000 queries |
| Runs | a fresh process each; 5 clean pairs per cell, with up to 8 rounds to replace throttled runs; fewer than 5 clean pairs means no verdict for that cell |

One difference from the issue text: this harness scores only the cosine, so sift128 is scaled to unit length and run with the cosine. A result there says nothing about L2.

A smoke run comes first and is never a result. It is also the first native image build of this harness. If it forces a change, I will write it here before the first timed run.
