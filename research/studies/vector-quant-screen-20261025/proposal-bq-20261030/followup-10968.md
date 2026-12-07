Thanks for the fix in #10975 and for the explanation of why the search reads the codes the index pages already store. We re-ran the #10968 cell on the merge `2ccdf0c7c1` (26.11.1-SNAPSHOT), same harness and same data as the original report; the numbers are below. One correction to the original report: its runs used JDK 25.0.4.1 with the default object headers, not compact object headers as it said (the JMH logs of both runs have no `-XX:+UseCompactObjectHeaders`); I have corrected that sentence in the issue.

At p50, `BINARY` went from 1.208x `NONE` (main `f8ae3a8e7f`) to 0.586x, and from 3.125x jvector's BQ to 1.533x.

Setup: DBpedia entities embedded with OpenAI text-embedding-3-large (1536 dimensions), 100,000 base rows, 1,000 held-out queries, COSINE, top 10. ArcadeDB arms use the engine Java API with default `LSM_VECTOR` graph parameters and only `quantization` set; jvector arms use jvector 4.0.2 directly. Each arm runs at its own calibrated setting, the cheapest `efSearch` / rerank with recall@10 >= 0.95 on the 1,000 queries. Timing: JMH (1 fork, 3 warmup iterations of 2 s, 5 measured iterations of 2 s), one fresh JVM per run, interleaved ABBA rounds pinned to cores 6,7, JDK 25.0.4.1, heap 5g, 2 threads for the multi-thread figure. Ratios are medians of paired rounds, oriented so that above 1 means `BINARY` is slower: `BINARY` / other for the latency rows, other / `BINARY` for the two throughput rows.

**ArcadeDB `BINARY` against ArcadeDB `NONE`**

| Metric | `BINARY` vs ArcadeDB `NONE`, above 1 = `BINARY` slower (95% CI) | clean pairs | #10968, `f8ae3a8e7f` (95% CI) |
|---|---:|---:|---:|
| p50 latency | 0.586 [0.583, 0.590] | 11 | 1.208 [1.175, 1.222] |
| p95 latency | 0.530 [0.527, 0.537] | 11 | 1.132 [1.116, 1.155] |
| p99 latency | 0.505 [0.500, 0.516] | 11 | 1.117 [1.093, 1.138] |
| single-thread throughput | 0.600 [0.595, 0.609] | 12 | 1.191 [1.179, 1.217] |
| multi-thread throughput | 0.614 [0.598, 0.621] | 11 | 1.198 [1.179, 1.214] |

**ArcadeDB `BINARY` against jvector BQ**

| Metric | `BINARY` vs jvector BQ, above 1 = `BINARY` slower (95% CI) | clean pairs | #10968, `f8ae3a8e7f` (95% CI) |
|---|---:|---:|---:|
| p50 latency | 1.533 [1.484, 1.540] | 11 | 3.125 [3.041, 3.181] |
| p95 latency | 1.500 [1.438, 1.508] | 11 | 3.207 [3.127, 3.279] |
| p99 latency | 1.469 [1.357, 1.497] | 11 | 3.289 [3.181, 3.388] |
| single-thread throughput | 1.555 [1.541, 1.575] | 12 | 3.119 [3.090, 3.140] |
| multi-thread throughput | 1.573 [1.519, 1.594] | 11 | 3.164 [3.105, 3.209] |

**Setting and recall@10 per arm** (`rerank` is the multiplier on k; "reranked" is the number of candidates rescored on the stored vectors)

| Arm | `efSearch` | `rerank` | reranked | recall@10 |
|---|---:|---:|---:|---:|
| ArcadeDB `NONE` | 50 | 0 | none | 0.9680 |
| ArcadeDB `BINARY`, merge | 20 | 10 | 100 | 0.9810 |
| ArcadeDB `BINARY`, #10968 build | 20 | 0 | fixed `4 * k` | 0.9507 |
| jvector BQ | 50 | 10 | 100 | 0.9821 |
| jvector full precision | 50 | 0 | none | 0.9670 |

The two BQ arms rerank the same number of candidates but sit at different recall and different `efSearch`, so the latency ratio above compares matched-recall settings, not identical ones. Controls: jvector BQ / jvector full precision is 0.418 at p50 (0.417 in the original report) and ArcadeDB `NONE` / jvector full precision is 1.088.

`BINARY` is now faster than `NONE` and the remaining gap to jvector BQ is 1.533x at p50. Our reading, not something we profiled, is that part of it comes from scoring on the codes read through the index pages instead of a dedicated in-memory structure, which is a fair price for not changing the storage format.
