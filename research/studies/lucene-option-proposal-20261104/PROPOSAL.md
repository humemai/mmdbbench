**Proposal: evaluate Lucene's HNSW as a second vector index type next to jvector**

While benchmarking ArcadeDB's vector search we compared jvector 4.0.1 (what `LSM_VECTOR` uses) with Lucene 10.5.2 at the library level, with no ArcadeDB in the loop. Lucene came out ahead on query cost in that comparison, so this is an offer of measurements and of an evaluation, not a request to switch. The decision is yours.

**What we measured** (one dataset: 100,000 OpenAI text-embedding-3 vectors of 1536 dimensions, 1000 queries, top 10, M 32, beam 100, ef 50, single-threaded search; ratio Lucene/jvector of the p50 latency with a bootstrap 95% interval over interleaved rounds):

| pair (same code size) | recall@10 jvector / Lucene | p50 Lucene / jvector |
|---|---|---|
| fp32, no quantization | 0.9689 / 0.9764 | 0.635 [0.628, 0.643] |
| jvector PQ (192 subspaces, 208.5 code bytes) vs Lucene BBQ 1-bit (208.0 code bytes) | 0.9629 / 0.9748 | 0.629 [0.624, 0.643] |
| jvector PQ (384 subspaces, 401.2 code bytes) vs Lucene BBQ 2-bit (400.0 code bytes) | 0.9685 / 0.9752 | 0.652 [0.645, 0.663] |

The recall difference between the quantizers is small (+0.0119 and +0.0067 recall@10). The query-cost difference is mostly in how each library scores neighbours: per query jvector does fewer similarity computations (median ratio jvector/Lucene 0.761) but each costs about twice as much (0.7142 us against 0.3505 us on JDK 25, 0.7198 us against 0.3546 us on JDK 21), because jvector scores a node's neighbours one at a time while Lucene scores each expansion with one `bulkScore` call. We reported that to jvector with a standalone Java repro (datastax/jvector#785) and offered to prototype a batched path; if it lands, most of the fp32 query gap should close inside jvector, with no migration for ArcadeDB users.

**What we have not measured, and an evaluation would need:**

- Build time with both sides multi-threaded (our only build numbers are untimed single runs: jvector 36.1 s on 10 cpus, Lucene 177.5 s on 1 thread).
- Indexes larger than memory (jvector is DiskANN-style with compressed in-memory vectors; Lucene's HNSW reads vectors from mapped files).
- Filtered search, updates and deletes (relevant to the live vector updates of #5397), and other datasets and dimensions.
- Memory accounting: in our runs jvector held the fp32 vectors on the heap (604 MB after GC) while Lucene mapped them (11 MB of heap), so resident memory is not comparable without splitting heap and mapped pages.

**Integration questions only you can weigh:** Lucene keeps vectors in immutable segments with background merges and its own commit; `LSM_VECTOR` lives in ArcadeDB's pages, transactions, WAL and recovery. A Lucene-backed index would need its segments kept consistent with ArcadeDB transactions and recovery, which is real engine work. Both libraries are Apache 2.0.

**Offer.** If this is interesting, we can run the evaluation above at the library level on our machines (same protocol: interleaved rounds, intervals, A/A controls, JDK 21 and 25, Java repros you can rerun), and share the harness. If it is not a direction you want, the jvector side (datastax/jvector#785) is still worth doing for every ArcadeDB user, and we will keep pushing that.
