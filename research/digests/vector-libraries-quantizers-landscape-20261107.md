# Vector libraries and quantizers landscape for an agent-memory workload (2026-11-07)

Private notes. Never push. Web research only, no local jobs. Every fact carries a source URL fetched in this session. Where a fact was not read from a source it is marked UNVERIFIED. "Vendor" means the project's own numbers, not independent. Statements marked (inference) are my reading, not a source claim.

Workload in mind: 1k to 1M vectors, a few inserts per turn then an immediate query, concurrent agents, durability, metadata filters, low memory, x86 Linux.

## 1. Candidates

### 1.1 jvector (current ArcadeDB engine)
- What: Java graph index, HNSW-style layers combined with Vamana (DiskANN) per layer; upper layers in memory, bottom layer on disk. Source: https://github.com/datastax/jvector
- License: Apache-2.0. Same source. Owner: the DataStax GitHub org.
- Activity: releases 4.0.2 (2026-10-19), 4.0.1 (2026-09-18), 4.0.0-rc.9 (2026-07-21), 4.0.0-rc.8-hf1 (2026-06-19). Source: https://api.github.com/repos/datastax/jvector/releases?per_page=4
- Quantization: first pass PQ (optionally anisotropic), BQ, or Fused PQ; second pass float32 or NVQ. Fused PQ embeds PQ codes in neighbor lists and needs a 256-cluster PQ and file format v6 (rc.8). Source: https://github.com/datastax/jvector and https://github.com/datastax/jvector/releases . Native SIMD (Google Highway) on Linux x86-64 and AArch64 with a Panama/Java Vector API fallback (README).
- Inserts/concurrency: "nonblocking concurrency control", construction scales with cores (README, vendor claim). In code, `addGraphNode` tracks in-progress inserts in a ConcurrentSkipListSet; `GraphIndexBuilder` Javadoc does not say whether search may run concurrently with inserts. Source: https://raw.githubusercontent.com/datastax/jvector/main/jvector-base/src/main/java/io/github/jbellis/jvector/graph/GraphIndexBuilder.java
- Deletes: soft `markNodeDeleted`; `removeDeletedNodes` and `cleanup()` do hard removal with FreshDiskANN-style neighbor repair but are "not threadsafe with respect to other modifications". `buildAndMergeNewNodes` is `@Experimental` with a TODO that ordinals are not remapped (can reduce recall). Same source file.
- Compaction: rc.9 added streaming N:1 compaction of on-disk segment indexes, dropping deleted nodes via live-node bitsets, retraining fused PQ codebooks; 4.0.2 reworked level-0 candidate compaction. Source: https://github.com/datastax/jvector/releases
- Filtered search: `usePruning` was disabled for TopK and filtered searches after a recall-loss issue (#678, rc.8-hf1). Same releases page. README does not describe filtering.
- Benchmarks: methodology in docs/benchmarking.md (https://github.com/datastax/jvector/blob/main/docs/benchmarking.md, not read). README charts are vendor numbers.
- Use from Java: native. Python: not applicable (our bindings via JPype).

### 1.2 Lucene HNSW with quantization (including BBQ)
- What: Java library, HNSW per segment, segment merge model. Lucene 10.6.0 released 2026-10-30; notes: HNSW merges reuse existing graphs, parallel graph repair, dedup of identical vectors in a sandboxed format, vectorized uint4 unpacking for scalar quantization. Source: https://api.github.com/repos/apache/lucene/releases/latest
- License: Apache project; license text not fetched. UNVERIFIED in this session.
- BBQ (Better Binary Quantization): in Elasticsearch 8.16 and Lucene, derived from RaBitQ with a single centroid; fully supports dot and max-inner-product; two stages (compressed scan with oversampling, then float32 rerank); ~32x compression. Sources: https://jmason.ie/2025/03/28/104002a.html (Lucene committer blog) and https://www.elastic.co/search-labs/blog/elasticsearch-9-1-bbq-acorn-vector-search (vendor). The Elastic post does not state bits per dimension (32x is consistent with 1 bit, my inference).
- Other Lucene quantization: int8 and int4 scalar quantization (int4 packs two values per byte, 8x smaller than float32 with compression). Source: https://www.elastic.co/search-labs/blog/int4-scalar-quantization-in-lucene (vendor blog, dated; not Lucene 10 Javadoc). The exact Lucene 10.x format class names were NOT verified.
- Filtered search: ACORN-1 shipped in Elasticsearch 9.1 (vendor: "typical speedups of 5x", higher for selective filters). Whether ACORN-1 is in Lucene core as of 10.6 was NOT verified. Source: the Elastic 9.1 post above.
- Inserts/deletes/concurrency: segment-based (new vectors land in a new small segment, merges rebuild graphs; deletes via live-docs, dropped at merge). This is the standard Lucene model, not quoted from a source in this session; UNVERIFIED here, but the 10.6.0 merge notes above are consistent with it.
- On-disk/mmap: not verified for the vector formats this session.
- Vendor ranking numbers (Elastic, e5-small, 10 BEIR datasets, NDCG@10): BBQ above float32 on 9 of 10; Elastic attributes the gain to wider traversal (larger num_candidates). No recall or latency values given. Source: Elastic post. Single model, k=10, vendor-chosen.
- Use from Java: native, in-process. Python: only through a server (Elasticsearch/OpenSearch/Solr) or JPype.

### 1.3 hnswlib
- C++ header library with Python bindings. Apache-2.0, pushed 2026-09-15, not archived, 312 open issues. Source: https://api.github.com/repos/nmslib/hnswlib
- add_items (existing label is updated), `mark_deleted`/`unmark_deleted`, `resize_index`, label filter function (slow multithreaded in Python), save/load, pickling. Concurrent `add_items` with each other and `knn_query` with each other are safe, but not mixed with each other (README statement). `resize_index` is not thread-safe. No quantization listed. Source: https://github.com/nmslib/hnswlib
- Java: README lists a Java port (jelmerk/hnswlib) and a JNA binding (stepstone-tech/hnswlib-jna). Same source. Maintenance of those two was not checked.
- Fit: the add/query mutual exclusion is a problem for "insert then immediately query" with concurrent agents unless wrapped in a lock (inference).

### 1.4 FAISS
- C++ with Python wrappers and a C API folder; MIT; developed mainly at Meta FAIR; 2,445 commits, 234 open issues. Source: https://github.com/facebookresearch/faiss
- Latest release v1.15.1, 2026-09-16 (notes only point to CHANGELOG.md). Source: https://api.github.com/repos/facebookresearch/faiss/releases/latest
- The README page did not mention Java, RaBitQ, remove_ids, IDSelector, or mmap. Those need the FAISS wiki/changelog; UNVERIFIED here.
- A 2026 paper integrates a GPU streaming IVF (SIVF) into Faiss with 4.07M vec/s ingestion and 108.5M vec/s deletion (author numbers, GPU, not relevant to x86 CPU). Source: https://arxiv.org/abs/2601.11808
- Java: no source found. Via C API + Panama FFM or a Python sidecar would be needed (inference).

### 1.5 USearch
- C++11 core, Apache-2.0, latest v2.26.6 (2026-10-25). Bindings: Python, C99, Java, JavaScript, Rust, Go, Swift, others. Sources: https://github.com/unum-cloud/usearch and https://api.github.com/repos/unum-cloud/usearch/releases/latest
- Quantization: f16/bf16, i8 (unit-normalized, cosine-like only), b1 (binary metrics only). Quantized vectors cannot be fully recovered via get. No PQ, no RaBitQ listed. Same README.
- Remove: "on-the-fly deletions", add/search/remove supported in Python and Java. Concurrent by design. Index can be saved, viewed via mmap, or restored with view=True. Same README.
- Filtered search: predicates during traversal, supported in C++, C, Rust, Swift; the table marks it unsupported in Python and Java. Same README.
- Vendor numbers (self-reported, Unum): "10x faster than FAISS HNSW" on Sapphire Rapids, 9.6 to 10.7x indexing at 100M x 96d. Source: README links to https://www.unum.cloud/blog/2023-11-07-scaling-vector-search-with-intel (not read).
- Fit: a Java binding exists, but no Java filtering (README table); filters would require the Rust or C++ route.

### 1.6 DiskANN (C++ legacy and Rust)
- microsoft/DiskANN main is now a Rust library (DiskANN3, `diskann-*` crates); C++ code lives on `cpp_main` and is "not actively developed or maintained". MIT licence; pushed 2026-11-06 (yesterday); about 2.0k stars, 109 open issues. Sources: https://github.com/microsoft/DiskANN and https://api.github.com/repos/microsoft/DiskANN
- Streaming: real-time updates based on IP-DiskANN and Fresh-DiskANN, stated stable recall over long update streams, no merges/rebuilds/patches (README claim, vendor). Filtered: attribute predicate hooks, range filters, pagination, diversity-aware top-k. Quantizers: PQ, MinMax, Scalar, Spherical (x86 and aarch64). RaBitQ not mentioned. Same README.
- Bindings: only `diskannpy` listed for the legacy C++; Rust Python bindings and Java not mentioned. Same README. No release listed on the page.
- Independent-ish evidence: Azure Cosmos DB uses DiskANN; Microsoft's blog reports recall stays high across BigANN streaming runbooks (insert/delete/replace), but gives no numbers in text, compares only against its own drop-only-delete control, and is vendor. Source: https://devblogs.microsoft.com/cosmosdb/azure-cosmos-db-with-diskann-part-4-stable-vector-search-recall-with-streaming-data/
- BigANN NeurIPS'23 streaming track baseline was DiskANN: 0.924 recall@10 in 23 min (10M) and 0.883 in 45 min (30M). Source: https://github.com/harsha-simhadri/big-ann-benchmarks/blob/main/neurips23/README.md

### 1.7 Qdrant (Rust)
- Server database. Latest v1.20.0, 2026-10-22. Notes: TurboQuant datatypes, faster HNSW build and healing, faster PQ training, less search slowdown during optimizations, inline vector storage option, configurable ID tracker memory placement. Source: https://api.github.com/repos/qdrant/qdrant/releases/latest
- Quantization: TurboQuant (since 1.18; bits8 4x, bits4 8x default, bits2 16x, bits1_5 ~21x, bits1 32x), scalar uint8 4x, binary 32x, 1.5-bit and 2-bit binary, asymmetric (binary storage, scalar8/4 query), product up to 64x; rescoring on by default for binary and low-bit TurboQuant; oversampling. Source: https://qdrant.tech/documentation/guides/quantization/ . Qdrant's own numbers (vendor): binary recall@100 0.98 on ada-002 1536d with 4x oversampling; 4-bit TurboQuant matches scalar recall and speed at 2x compression.
- License, filtered-search design (payload-aware HNSW), concurrency, WAL, and mmap: not fetched, UNVERIFIED. Note the 1.20.0 notes mention a WAL (Qdrant Edge WAL-less mode), indicating a WAL exists.
- Was not included in the 2025 attribute-filtering experimental study (only in related work). Source: https://arxiv.org/html/2508.16263v1
- Use from Java: separate server process, REST/gRPC (Java client existence not verified this session). Python: REST/gRPC client (not verified).

### 1.8 LanceDB / Lance
- Lance latest v14.0.2, 2026-10-29 (a bug-fix). Source: https://api.github.com/repos/lancedb/lance/releases/latest
- Indexes IVF_PQ (general default) and IVF_RQ (maximum compression, needs dimension divisible by 8); new rows are searched by flat scan merged with the index until `optimize()`; embedded opens warn at 1,000,000 unindexed rows; updates move rows out of the vector index and large update batches call for a rebuild. Sources: https://docs.lancedb.com/indexing/incremental-indexing and the search digest of https://docs.lancedb.com/performance.md (not fetched directly)
- Deletes: the incremental-indexing page does not discuss them. UNVERIFIED how deletes affect IVF indexes.
- License, Java SDK, concurrency semantics: UNVERIFIED.
- Fit: the "flat scan new rows plus index" pattern is the same as ArcadeDB's exact-scan buffer (inference), so it is a design comparator more than a graph competitor.

### 1.9 SPFresh / SPANN-style updatable indexes
- SPFresh (SOSP 2023, USTC and Microsoft Research Asia): LIRE protocol splits and merges partitions and reassigns only boundary vectors; billion-scale disk index; paper reports better latency/accuracy than global rebuild using 1% of DRAM and under 10% of cores at peak with 1% daily update (paper numbers). Sources: https://arxiv.org/html/2410.14452v1 and web search digest.
- Code: https://github.com/microsoft/SPFresh returned 404; the repo location was NOT confirmed (SPTAG possibly). Licence, bindings UNVERIFIED.
- Fit: target is billion-scale disk; at 1k to 1M it is likely overkill (inference). Useful as a design reference for partition split/merge.

### 1.10 ScaNN
- Google research code, "released for research purposes", licence NOT stated on the page; C++ core with Python API; anisotropic vector quantization; add/delete not mentioned; Java not mentioned; latest version mentioned 1.4.0. Source: https://github.com/google-research/google-research/tree/master/scann
- Fit: weak for incremental use. Not recommended for timed comparison.

### 1.11 Others the sources point to
- RaBitQ-Library (VectorDB-NTU): Apache-2.0, C++ with Python (`rabitqlib`, x86-64 needs AVX2/FMA), RaBitQ with 1 to 9 bit codes and an error bound; IVF-RaBitQ (add/remove) and HNSW-RaBitQ (add/remove, resize); SymphonyQG needs rebuild for updates; v0.8.3; adopted by txtai and zvec; Milvus, Faiss and Lucene use RaBitQ techniques but not necessarily this library. Source: https://github.com/VectorDB-NTU/RaBitQ-Library
- turbovec (RyanCodrai): Rust, MIT, Python bindings, TurboQuant 2 or 4 bit, brute-force scan (not a graph), add without retraining, remove by ID, ID allowlist filter, persistence with incremental `sync()`; author claims 4.4x faster than FAISS FastScan at 4-bit (author numbers). Source: https://github.com/RyanCodrai/turbovec . Fit: a quantized flat scan matches tiny-to-mid collections where a graph may not pay off (inference).
- Milvus, Vespa, Weaviate, pgvector, turbopuffer: a search for them returned only generic articles; NOT researched.

## 2. Quantization methods

| Method | Open implementation (source) | Notes |
|---|---|---|
| Scalar int8 | Lucene, Qdrant (uint8, 4x), USearch i8 | Qdrant claims error usually under 1% (vendor): https://qdrant.tech/documentation/guides/quantization/ |
| Int4 scalar | Lucene (8x with packing) | https://www.elastic.co/search-labs/blog/int4-scalar-quantization-in-lucene |
| Product quantization | jvector (also fused PQ, anisotropic), Qdrant (up to 64x), DiskANN-Rust, Lance IVF_PQ | Qdrant says PQ is slower and loses more accuracy than scalar |
| Binary (1 bit) with rerank | jvector BQ, Qdrant, Lucene BBQ, USearch b1 (binary metrics only) | Qdrant: needs high dimension and centered distribution |
| RaBitQ, extended RaBitQ | RaBitQ-Library (1 to 9 bit), Lance IVF_RQ (name suggests, not verified to be RaBitQ) | Extended RaBitQ paper: https://arxiv.org/abs/2409.09913 (preprint, Gao, Gou, Xu, Yang, Long, Wong; no code link on the abstract page) |
| BBQ | Lucene, Elasticsearch | RaBitQ-derived with a single centroid |
| TurboQuant | Qdrant 1.18+ (bits8 to bits1), turbovec | Google Research; arXiv 2504.19874; random rotation then fixed scalar codebook; dense rotation is O(d^2) so implementations use structured transforms; the data-oblivious label is disputed. Source: web search digest of https://research.google/blog/turboquant-redefining-ai-efficiency-with-extreme-compression/ and secondary posts (paper itself not opened) |
| Spherical, MinMax | DiskANN-Rust | Names only, no detail read |
| NVQ | jvector | Second-pass rerank format |

Streaming caveat: a 2025 paper states that state-of-the-art quantizers are "highly data-dependent, rendering them unable to handle point insertions and deletions", and proposes a provably dynamic quantizer. Source: https://arxiv.org/abs/2512.18335 (abstract only; which quantizers degrade was not read). Implication for ArcadeDB (inference): PQ codebooks trained on early data drift as agent memory changes; data-oblivious schemes (TurboQuant, rotation-based binary, int8) avoid retraining, and jvector rc.9 retrains PQ on compaction.

## 3. Benchmark practices worth copying

1. Streaming runbooks (BigANN NeurIPS'23): start empty, replay insert/delete/search steps roughly 4:4:1, bounded DRAM and time, ground truth at checkpoints, rank by mean recall over checkpoints, clustered data so inserts arrive one cluster at a time (distribution shift). Source: https://github.com/harsha-simhadri/big-ann-benchmarks/blob/main/neurips23/README.md
2. Recall over time per step, plus a control that drops deleted vectors without repair (Cosmos DB DiskANN post; code in AzureCosmosDB/VectorIndexScenarioSuite; 5,000 to 10,000 queries per search step; expiry-time and clustered runbooks). Source: https://devblogs.microsoft.com/cosmosdb/azure-cosmos-db-with-diskann-part-4-stable-vector-search-recall-with-streaming-data/ (vendor)
3. CANDOR-Bench (SIGMOD 2026, Proc. ACM Manag. Data 4(1), Art. 16, DOI 10.1145/3786630): built on Big-ANN, adds high-rate ingestion, drift, noise injection and concurrent query plus update; 12 datasets, 19 algorithms; finding: no algorithm wins on recall, throughput and update efficiency together. Source: search digest of https://shuhaozhangtony.github.io/contents/research_papers/2026/2026_candor_bench_sigmod_2026.pdf (PDF itself NOT read; algorithm list and numbers unverified). Code: intellistream CANDOR-Benchmark (repo URL not confirmed).
4. Filtered search: BigANN filter track (YFCC 10M, CLIP embeddings, 200,386-tag vocabulary, one or two tags per query, FAISS baseline 3,200 QPS at 90% recall on 8 vCPU). Source: neurips23 README above.
5. Filter selectivity sweeps (0.1%, 1%, 10%, 50% and up), target recall@10 = 0.9, single-thread QPS, distance comparisons, build time, index size, average of three runs; no method reliable across all settings; for arbitrary predicates ACORN, Faiss-HNSW above 50% selectivity, Milvus-HNSW below 1%. Source: https://arxiv.org/html/2508.16263v1 (code FANNBench per search digest). Also https://arxiv.org/abs/2507.21989 (2.7M arXiv-abstract embeddings, ACORN steady but not best; digest only) and https://arxiv.org/pdf/2509.07789 (unified benchmark, snippet only).
6. Take from these for agent memory (inference): small steady-state size with churn (insert, query, delete in one loop), "insert then query immediately" read-your-write check, recall after each step against exact ground truth, concurrent agents as threads, selectivity 0.1% to 100% on a per-agent id and time-range filter, report memory and durability (kill -9 then recovery) alongside recall, and a no-repair delete control.
7. HNSW degradation under churn (unreachable points after deletes): arXiv 2407.07871 https://arxiv.org/html/2407.07871v2 (digest only); in-place update study https://www.arxiv.org/pdf/2502.13826 (abstract level only).

## 4. Five candidates most worth a timed comparison

Cost estimates are my inference unless a source is given.

1. Lucene 10.6 HNSW with BBQ (and int4/int8 variants). Why: pure-Java, in-process like ArcadeDB, closest apples-to-apples for the embedded axis; segment merge model is the standard alternative design to jvector's graph; BBQ is the leading binary scheme in Java; ACORN-1 filtering (check if in Lucene core). Java cost: low (add the dependency, write an indexer around `KnnFloatVectorField`/`KnnFloatVectorQuery` with a filter query; a day or two). Must pin BBQ format class in 10.6 (unverified).
2. Qdrant 1.20.0 (HNSW, TurboQuant, binary, filters). Why: purpose-built payload-filtered HNSW with new TurboQuant, WAL and optimizer, concurrent clients; the reference for "agent memory vector DB" as a served system. Java cost: medium-low (Docker image plus gRPC/REST client; the client library was not verified; compare against ArcadeDB's server mode, not embedded, so the pair needs same-JVM-style fairness notes like our existing server/embedded axis).
3. DiskANN-Rust (microsoft/DiskANN main). Why: the only candidate whose README states streaming (IP-DiskANN/Fresh-DiskANN) stable recall, filter hooks and PQ/scalar/spherical quantizers, MIT, active (pushed 2026-11-06), same Vamana family as jvector so it isolates update policy. Java cost: high (no Java bindings found; need a small Rust server or a C ABI plus Panama FFM; a week or more, plus risk the API is in flux because DiskANN3 shows no release).
4. USearch 2.26.6 (HNSW, f16/i8/b1, mmap view, remove). Why: leanest HNSW with a Java binding, mmap serving and on-the-fly remove, good low-memory baseline. Caveat: Java table marks no filter predicates, so filtered tests need post-filter in Java or the Rust binding. Java cost: low to medium (JNI artifact; verify Maven availability and native packaging on x86 Linux, not checked here).
5. hnswlib or RaBitQ-Library HNSW/IVF-RaBitQ (choose one). Why: hnswlib is the most-used HNSW baseline, label filter, mark_deleted; RaBitQ-Library gives 1 to 9 bit RaBitQ with add/remove, the quantizer ArcadeDB lacks. Java cost: hnswlib medium (jelmerk Java port is pure Java but its currency is unchecked, or JNA binding); RaBitQ-Library high (C++ with Python only; needs a JNI/FFM shim or a Python sidecar). Runner-up if only cheap options matter: turbovec as a quantized flat-scan comparator for the exact-scan buffer (Rust/Python, no Java).

Not recommended: ScaNN (research licence, no incremental support documented), SPFresh (billion-scale disk, repo not found), LanceDB as a competitor (but useful as design comparison).

## 5. What I could not verify

- Whether jvector 4.x allows search concurrent with insert (Javadoc silent) and whether delete plus compaction preserve recall in our harness.
- Lucene: licence page, BBQ class names and defaults in 10.x, ACORN in Lucene core, quantized format on-disk/mmap behavior, Java docs.
- Qdrant: licence, Java client, concurrency and durability semantics, filter design, independent benchmarks.
- FAISS: Java bindings, RaBitQ and IDSelector support, remove_ids, mmap (README did not say).
- DiskANN-Rust: releases, API stability, any Python/Java bindings, independent recall numbers; Cosmos DB numbers are plots only.
- SPFresh repository location and licence.
- Lance/LanceDB licence, Java SDK, delete handling for vector indexes.
- CANDOR-Bench PDF (redirected; not read): algorithm list, workloads, numbers. Also arXiv 2509.07789, 2507.21989, 2407.07871, 2502.13826 were seen as snippets only. TurboQuant paper (2504.19874) and extended RaBitQ results not read beyond abstract.
- Milvus, Vespa, Weaviate, pgvector, turbopuffer were not researched (one search returned nothing specific).
- Independent (non-vendor) head-to-head recall/QPS numbers for any of these on streaming workloads: none found.
- Page-derived dates for GitHub rows come from the API where noted; star/issue counts are snapshots from 2026-11-07.
