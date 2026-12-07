Follow-up to my earlier comment with the INT8 over FP32 numbers: the fourth dataset, DBpedia OpenAI embeddings at 256 dimensions (the first 256 coordinates of the 1536-d vectors, renormalised, cosine on unit vectors), has finished its timed run, so here are all four datasets in one table. Everything else is as before: head `575dcee1b` of this PR built as pushed, 100,000 base vectors, 1000 queries, the same graph parameters, host, JDK and procedure, and the same ratio convention (INT8 over FP32, below 1.00 means INT8 is faster; for the throughput rows it is FP32 QPS divided by INT8 QPS). The first three rows repeat the numbers above.

Ratio INT8 / FP32, median over paired runs with the 95% interval of that median:

| dimensions | p50 | p95 | p99 | throughput, 1 thread | throughput, 2 threads | clean pairs (p50) |
|---|---|---|---|---|---|---|
| 128 | 0.767 [0.760, 0.773] | 0.855 [0.845, 0.864] | 0.915 [0.896, 0.929] | 0.772 [0.762, 0.775] | 0.835 [0.799, 0.846] | 12 |
| 256 | 1.000 [0.987, 1.008] | 1.023 [1.008, 1.043] | 0.993 [0.977, 1.025] | 1.015 [1.009, 1.023] | 1.013 [0.951, 1.056] | 11 |
| 768 | 0.753 [0.746, 0.756] | 0.760 [0.754, 0.766] | 0.730 [0.713, 0.749] | 0.752 [0.746, 0.756] | 0.772 [0.764, 0.783] | 15 |
| 1536 | 0.920 [0.906, 0.950] | 0.951 [0.924, 0.976] | 0.970 [0.927, 0.986] | 0.929 [0.916, 0.938] | 0.943 [0.916, 0.966] | 10 |

Each arm is timed at the cheapest setting that reaches recall@10 of at least 0.95 for that arm. These are the settings and the recall at them:

| dimensions | FP32: `efSearch`, rerank | INT8: `efSearch`, rerank | recall@10 FP32 | recall@10 INT8 |
|---|---|---|---|---|
| 128 | 50, 0 | 50, 0 | 0.9906 | 0.9799 |
| 256 | 50, 0 | 20, 5 | 0.9577 | 0.9579 |
| 768 | 50, 0 | 50, 0 | 0.9699 | 0.9619 |
| 1536 | 50, 0 | 50, 0 | 0.9664 | 0.9593 |

The 256-d row is different from the other three, and my earlier text ("the same setting in every cell", "no rerank") does not describe it. INT8 with no rerank at `efSearch` 50 reached recall@10 of 0.9457 there, below 0.95, so the cheapest INT8 setting that reached it was `efSearch` 20 with rerank 5: an int8 walk whose top candidates are re-scored on the fp32 vectors, which our harness keeps on the heap. FP32 was timed at `efSearch` 50, rerank 0. So that row compares a hybrid INT8 setting with plain FP32, not int8 scoring end to end, and it needs the fp32 vectors. At `efSearch` 50 without rerank INT8 recall@10 is below FP32 by 0.0107 at 128 dimensions, 0.0120 at 256 dimensions, 0.0080 at 768 dimensions, 0.0071 at 1536 dimensions; we have not looked into where these gaps come from.

In that row the p50 ratio is 1.000 [0.987, 1.008] (no detectable difference) and the p95 ratio is 1.023 [1.008, 1.043] (INT8 slower by 1 to 4 percent); throughput ratios are 1.015 [1.009, 1.023] with 1 thread and 1.013 [0.951, 1.056] with 2. It has 11 clean pairs for latency and 10 for throughput. We did not time INT8 without rerank at 256 dimensions, because it does not reach the recall target there.

What we can do for this review: re-run the 256-d cell with more rounds or on another host, time INT8 without rerank at `efSearch` 50 in that cell as well (below the recall target, so as a labelled extra), re-run any of the four on a newer head of the branch or with another int8 scale, and test the PR's native and SIMD paths on the platforms our CI covers (Linux x86-64 and aarch64, macOS arm64, Windows x86-64). Tell us which of these would help and we will post the numbers here.
