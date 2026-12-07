Thanks, that context helps. Below: our shortlist (desk research only, nothing measured yet, every fact checked against the project's own repo, release page, package index, or docs on 2026-11-04), how we would run the evaluation, and five constraints only you can set. The ranking, the independent benchmark evidence, the database-friendliness comparison, sources per candidate, and what we could not verify are in the folded sections at the end.

Timing: the library-level evaluation starts after 26.11.1 ships and our paper is submitted, so late November. Until then there are no timed numbers from us, only what is below.

| Candidate | License | Java access today | Deletes and storage | Our read |
|---|---|---|---|---|
| Lucene HNSW | Apache-2.0 | native, already a dependency (Java 21+) | live docs, graph rebuilt at merge; segments outside ArcadeDB's pages | measure first, 0.63x jvector p50 at matched recall |
| USearch | Apache-2.0 | JNI in the repo, fat JAR on GitHub releases, not Maven Central | remove, mmap view; the Java binding exposes no filter predicate | smallest native bridge to measure |
| FAISS | MIT | none official; Lucene's sandbox codec (FFM) and OpenSearch (JNI) show how | HNSW has no delete; custom IO writer for serialization | broadest menu, binding and C shim are ours |
| DiskANN (Rust) | MIT | none | in-place updates; a `DataProvider` trait puts vectors and edges in the host's own store | longer horizon, the best fit for pages and WAL |
| Zvec (new) | Apache-2.0 | `org.zvec:zvec-java` on Maven Central | own WAL and storage, deletes in place | sidecar index, young project |
| Voyager | Apache-2.0 | JNI, Maven Central, Java 8+ | deletes by marking | cheapest to try, same HNSW family |
| Lance | Apache-2.0 | JNI in the repo, `org.lance:lance-core` on Maven Central | IVF-based indexes inside its own file format, own transactions | side index like Zvec; no independent benchmark yet, so our run would give the first neutral numbers |

What the independent benchmarks say (ann-benchmarks, VIBE, and the big-ann challenges; none of their published results includes jvector, USearch, or Voyager). FAISS looks very strong in batched, multi-threaded, or GPU runs, and builds quickly. In single-query, single-core runs at recall 0.9 or higher, FAISS HNSW sits near hnswlib and below Glass, NGT-QG, and ScaNN, and FAISS IVF-flat is far behind graph indexes, so we expect no speed edge from FAISS for a database that serves one query at a time. Lance and LanceDB appear in none of those harnesses; the one third-party datapoint we found is weak, so we treat Lance as unproven until we run it. Lucene's own entry in ann-benchmarks is 2.8x to 3.8x slower than hnswlib there (an old harness, so not a statement about Lucene 10), which is one reason a native HNSW is worth measuring next to the 0.63x gap to jvector.

Lessons from Java databases that embed these libraries: OpenSearch had to build a native-memory cache and circuit breaker around its JNI faiss graphs and fixed a leaked lock that grew native memory without bound (k-NN#3372); Cassandra, Pinot, and Eclipse Store all use per-segment graphs and found that recall must be tested after merges. The only precedent for a graph inside the host database's own pages and WAL is pgvector; DuckDB's vss extension keeps its persistence experimental because WAL recovery for a custom index is not done.

Left out, with reasons: Milvus Knowhere (heavy dependency tree, no Windows in its documented list, no Maven artifact), Qdrant (usable only inside its server, or as the beta Edge crate with its own storage), SPTAG (no releases, two commits in 90 days), hnswlib, NGT, ScaNN, Annoy, Intel SVS, cuVS, and Elasticsearch's DiskBBQ (Elastic License, AGPL, or SSPL).

On license, our own line is Apache 2.0 friendly: we only consider permissive licenses compatible with it (Apache-2.0, MIT, BSD), never copyleft or source-available ones, which is why DiskBBQ is out. **Constraints only you can set**, so we do not measure the wrong thing:

1. License: Apache 2.0 compatible only, or are MIT and BSD fine too? (Everything above is Apache-2.0 or MIT.)
2. Platforms that must work: Linux x86_64 and aarch64, macOS arm64, Windows x64, anything else? (USearch, Voyager, FAISS, and Zvec cover those four.)
3. Must the bridge also work inside the GraalVM native image (the `arcadedb` Python wheel ships one), or is the JVM enough for a first version? (JNI works there if every bound class is listed in `reachability-metadata.json` and the shared object ships beside the executable; FFM downcalls are on by default from GraalVM 25.)
4. The JDK floor, which decides JNI against the FFM API (FFM is final only from JDK 22).
5. Must the index stay inside ArcadeDB's pages (transactions, WAL, recovery, HA), or is a rebuildable side index acceptable for a non-default option? (Lucene and the native libraries are side indexes first; only DiskANN documents a path into the host's own storage.)

Next step: given the evidence above, we propose two rounds after the late-November start. Round 1: Lucene HNSW and USearch (one Java, one native through JNI; both usable from Java today). Round 2: FAISS IVFPQ-fastscan (its strongest single-core index, for large memory-bound indexes), DiskANN (Rust), the best fit for pages and WAL, and Lance as a side index. Each round runs at library level (matched recall, interleaved rounds with 95% intervals, an A/A control, JDK 21 and 25, multi-threaded build, memory split into heap, mapped, and native), and we post the harness and Java repros. We can also prototype the batched scoring path for jvector in parallel; just say which you prefer.

<details><summary><b>Revised ranking and reasons</b></summary>

####  Revised ranking

Changes from round 1 and why:
- Lucene HNSW stays first. New: int8 and BBQ are one family in `Lucene104`, deletes are live docs with merge-time rebuild, and most Java databases that ship vectors (Elasticsearch, Solr, Neo4j, CrateDB, Pinot, the OpenSearch Lucene engine) run on it, the exceptions being Cassandra, Hazelcast and Eclipse Store (jvector). New caution: in ann-benchmarks (old harness, config grid) luceneknn is 2.8x (glove-100: 277 vs 781 QPS) to 3.8x (sift-128: 2076 vs 7935 QPS) slower than hnswlib at recall >= 0.9; a native HNSW may therefore beat Lucene by more than the 0.63x jvector gap, which makes the native bridge worth measuring. Lucene scales better with search threads than FAISS in the one independent paper.
- USearch stays second but loses points: no Java filter predicate, no independent benchmark anywhere, JNI under native image untested.
- FAISS stays third, with lowered speed expectations: independent single-query evidence puts FAISS HNSW near hnswlib and IVF-flat far behind; its strengths are batched and GPU throughput and cheap builds. HNSW cannot delete. Packaging news: upstream now builds the PyPI wheels, but they ship the C++ library only.
- DiskANN Rust moves up in database-friendliness (only `DataProvider` design, in-place updates), still no Java bridge and no macOS CI job.
- Zvec is new at fifth: Maven Central Java, WAL, deletes, four platforms, but a whole DB with its own storage and only months old.
- Voyager sixth. Dropped for good: Knowhere (build weight, Windows), Qdrant (server only; Edge beta without JVM binding), SPTAG, Elasticsearch DiskBBQ (license).

| Rank | Candidate | Why | Biggest open risk |
|---|---|---|---|
| 1 | Lucene HNSW | Java, large maintainer base, already a dependency, BBQ and int8, ACORN filters, measured 0.63x p50 vs jvector | segments and merges outside ArcadeDB's pages and WAL |
| 2 | USearch | smallest native bridge, JNI in repo, delete, mmap view, all four platforms | Java filter missing, native image untested, binding is one maintainer's |
| 3 | FAISS | widest index menu, IDSelector filters, custom IO, OpenSearch and Lucene precedents | HNSW cannot delete, C shim and packaging are ours, no speed edge in neutral single-query tests |
| 4 | DiskANN (Rust) | designed around a host store, in-place updates | no Java bridge, Rust toolchain, macOS unverified |
| 5 | Zvec | Maven Central Java, WAL, deletes, filters | sidecar DB with own storage, young, one Java maintainer |
| 6 | Voyager | cheapest to try, Maven Central | same HNSW family, deletes by marking, no filter in Java |

</details>

<details><summary><b>What the independent benchmarks say</b> (ann-benchmarks, VIBE, big-ann, VectorDBBench, papers)</summary>

####  What independent benchmarks say

Labels: INDEP = academic or neutral harness; SEMI = open source but run by a vendor; VENDOR.
- ann-benchmarks (INDEP, single query, one CPU saturated; the README says the project is no longer actively maintained and the site data date from 2024-12). Best QPS at recall >= 0.9, from the Chart.js data embedded in the site pages: glove-100: NGT-qg 5460, scann 5175, glass 3479, faiss-ivfpqfs 1796, Milvus(Knowhere) 1752, vamana(diskann) 1645, hnsw(faiss) 1152, hnswlib 781, faiss-ivf 484, luceneknn 277, qdrant 197. sift-128: glass 19526, Knowhere 12272, vamana 9121, hnswlib 7935, scann 7858, faiss-ivfpqfs 5458, hnsw(faiss) 3920, luceneknn 2076, faiss-ivf 1422. gist-960: glass 1063, scann 916, Knowhere 766, hnswlib 544, hnsw(faiss) 280, faiss-ivfpqfs 242, faiss-ivf 15. Not on the site: USearch, Voyager, Lance, jvector. Caveat: max over each engine's configuration grid; the Lucene entry is whatever the harness ships, so it is not a statement about current Lucene, and it does not contain jvector for a direct anchor to our 0.63x.
- VIBE (INDEP, JMLR 2026, arXiv 2505.17810; 11 embedding datasets, one core, one thread, k=100): normalized hypervolume over recall [0.9, 1]: glass 0.68, ngt-qg 0.66, symphonyqg 0.56, hnswlib 0.30, scann 0.23, nsg(faiss) 0.23, ivfpqfs(faiss) 0.22, vamana(diskann) 0.16, ivf(faiss) 0.05. Build time relative to fastest: faiss ivfpqfs 1.4, ivf 5.8, hnswlib 51.8, vamana 52.7. No USearch, Lucene, jvector, Voyager or Lance.
- big-ann-benchmarks (INDEP organizers; batched, all threads, so no single-query latency): FAISS was the baseline in the NeurIPS'21 T1 and T3 and NeurIPS'23 filtered tracks and was beaten by purpose-built entries in each (NeurIPS'21 T3 on GPU: FAISS baseline 3271 QPS at 90% recall on BIGANN against 80109 to 747421 for GPU entries; T1 recall at 10k QPS 0.6345 baseline against 0.7147 best; NeurIPS'23 filtered QPS: parlay 37902, faiss 3033).
- VectorDBBench (SEMI, Zilliz): reports max QPS, serial and concurrent latency, recall, load time; the repo has a `lancedb` client but the published result folders and leaderboard JSON have zero hits for "lance"; FAISS and USearch are not clients.
- Lucene vs FAISS HNSW (INDEP, Anserini paper arXiv 2304.12139, MS MARCO 8.8M x 768, 16 vCPU): "Using a single thread, Faiss is substantially faster, but Lucene appears to achieve better multi-threaded performance" (FAISS HNSW 60.5 QPS, optimized Lucene 35.8 QPS single thread, Lucene 33 to 373 QPS from 1 to 16 threads; Lucene 9.4.2, authors did not investigate why).
- FAISS "crazy good": it holds in these conditions only: batched queries (the FAISS paper, arXiv 2401.08281, reports "QPS (48 threads, batched)" and says batching beats calling search from many threads), GPU (T3 above), billion-scale memory-bound IVF-PQ, and build time (VIBE and Anserini: FAISS HNSW 3.8 h against Lucene 21.6 h). In neutral single-core, single-query, matched-recall settings FAISS HNSW sits near hnswlib and below Glass, NGT-QG and ScaNN; IVF-flat is 3x to 70x slower than graphs; IVFPQ-fastscan is its best single-core index. For a database serving one query at a time, the relevant FAISS numbers are the single-thread ones.
- Lance / LanceDB: absent from ann-benchmarks, VIBE, big-ann and VectorDBBench results. The only independent datapoint is arXiv 2608.12812 (2026-08, SIFT1M, library defaults, GCP n2-standard-8): LanceDB IVF-PQ recall@100 0.633 at 53 QPS (lowest of seven systems), build 42.8 s (FAISS 0.907 at 866 QPS, 13.8 s; recalls not matched, FAISS index type not stated). That paper is weak, so it neither confirms nor refutes. Every strong LanceDB claim found traces to lancedb.com (VENDOR). Lance is a storage format first; treat its vector index as unproven for ArcadeDB until our matched-recall run.
- Not found: any independent benchmark of USearch, Voyager, or jvector. The vendor numbers (USearch README, jvector README) are not used.
- Single-query latency at matched recall, multi-thread throughput, build time and memory: the neutral harnesses give single-core QPS at recall (ann-benchmarks, VIBE), batched multi-thread throughput (big-ann), build time ratios (VIBE) and index size (ann-benchmarks pages); none is a database-style concurrent single-query load, and none includes the Java libraries. That is the gap our library-level cells fill.

</details>

<details><summary><b>Database-friendliness, and lessons from Java systems that embed these libraries</b></summary>

####  Database-friendliness

| Candidate | Insert / delete without full rebuild | Reads during writes | Persistence and crash recovery | Memory outside the Java heap | Can it store through a host storage interface? |
|---|---|---|---|---|---|
| Lucene HNSW | Insert: new segment, merged later. Delete: live docs, graph keeps the node until a merge | Standard Lucene near-real-time readers over immutable segments | Own commit points and segment files; not coordinated with ArcadeDB's WAL | Vectors read through mapped files (round 1, discussion #11265) | Segments go through Lucene's `Directory` abstraction (not source-verified this pass); consistency with ArcadeDB transactions is the real engine work |
| jvector (reference) | Graph builder adds online; deletes handled by the host (Cassandra filters at query time until compaction, Eclipse Store serves a stale graph in one issue) | Cassandra: memtable index plus per-SSTable graphs | Host-owned; on-disk graph format changes between jvector major versions (CASSANDRA-21064) | Mostly heap for the in-memory builder | Writes through its own reader/writer interfaces (round 1 README read); not re-verified |
| FAISS | HNSW: add yes, delete no; IVF and Flat support `remove_ids` | Not verified for concurrent add and search; treat as unsafe | `write_index`/`read_index` to file, `FILE*` or custom `IOWriter`; no WAL | All of it (C++ heap) | Yes for serialization (custom IOWriter/IOReader), no for the live graph |
| USearch | add, remove, rename, `reserve` (README) | "thread-safe concurrent use" per the Java README | `save`, `load`, `view` one file; no WAL | All of it; `view` maps the file | No; file or buffer only |
| Voyager | add, `markDeleted`, `unmarkDeleted`, `resizeIndex` | not verified | save and load to file or stream (Java API) | All of it | Streams only |
| DiskANN (Rust) | Fresh-DiskANN and IP-DiskANN updates and deletes without merges (README) | The in-memory providers are described as volatile, "not intended for use in databases" | Provider's job (Garnet, Bf-tree examples) | Rust heap; providers decide | Yes, by design: `DataProvider` trait stores vectors and adjacency in the host's own store |
| Zvec | insert, upsert, update, delete by id or filter, "immediately visible" | not verified | Own WAL ("even on process crash or power failure") plus vendored RocksDB | All of it | No; it owns the directory |
| Knowhere | `Add` exists; deletes are query-time bitsets | not verified | `Serialize(BinarySet)`, mmap load; no WAL | All of it | Blobs only |
| Qdrant Edge | upsert and delete; HNSW only after manual `optimize()` | not verified | Own segments and WAL, replay on open | All of it | No |
| Lance | Fragment-based versioned table; index segments are immutable files | Snapshot reads (format property, not re-verified) | Own transactions and manifests | Rust heap | No; it is its own storage layer |

Host-database precedents: pgvector is the only one that stores the ANN graph in the host's pages and WAL (README: "uses the write-ahead log (WAL), which allows for replication and point-in-time recovery"; deletes leave dead tuples until VACUUM; filtering is post-index, with `hnsw.iterative_scan` since 0.8.0). DuckDB vss keeps HNSW in memory; persistence is behind `hnsw_enable_experimental_persistence` because WAL recovery "is not yet properly implemented for custom indexes", with a stated risk of data loss or corruption: the failure mode to avoid. sqlite-vec stores vectors in shadow tables (crash recovery is SQLite's) but has no graph.

Lessons from Java databases that embed ANN libraries:
1. OpenSearch k-NN: native-memory graphs need their own cache (LRU), a circuit breaker (`knn.memory.circuit_breaker.limit` default 50%), and clean-up threads; a leaked read lock in that cache caused unbounded native memory growth and OOM (https://github.com/opensearch-project/k-NN/issues/3372).
2. OpenSearch builds graphs per segment through a Lucene codec and rebuilds at force merge; `index.knn.advanced.approximate_threshold` delays graph building for small segments; the plugin changes merge policy defaults for knn indices; a force-merge latency regression followed a codec writer switch (#2134); an RFC for "segments-free vector search" is open (#2538).
3. OpenSearch's memory-optimized search (3.1) memory-maps only faiss HNSW, not IVF or PQ, so even JNI libraries end up leaning on the OS page cache.
4. Cassandra SAI builds per-SSTable jvector graphs and filters obsolete rows at query time until compaction; recall assertions failed across multi-segment tests (CASSANDRA-19095); it still pins jvector 1.0.2 while upstream is at 4.x, and the 4.0 on-disk format change needs a migration ticket (CASSANDRA-21064).
5. Segment-per-flush designs (Cassandra, Pinot, Eclipse Store, OpenSearch, Lucene) are the common pattern; test recall after merges, not on one fresh graph.
6. Several jvector embeddings rebuild or go stale on update (LangChain4j jvector store rebuilds on next search; Hazelcast keeps dead nodes until optimization; Eclipse Store #847).
7. Elasticsearch moved its low-RAM tier to an IVF-style format (DiskBBQ, not under an open license) and says HNSW wins at 99%+ recall.

</details>

<details><summary><b>Sources per candidate</b> (checked 2026-11-04)</summary>

- **1. Apache Lucene HNSW**: <https://github.com/apache/lucene>, <https://github.com/apache/lucene/releases>, <https://github.com/apache/lucene/blob/main/lucene/core/src/java/org/apache/lucene/codecs/lucene99/Lucene99HnswVectorsFormat.java>, <https://github.com/apache/lucene/blob/main/lucene/core/src/java/org/apache/lucene/util/quantization/OptimizedScalarQuantizer.java>, <https://github.com/apache/lucene/blob/main/lucene/core/src/java/org/apache/lucene/util/hnsw/FilteredHnswGraphSearcher.java>, <https://lucene.apache.org/core/10_6_0/SYSTEM_REQUIREMENTS.html>
- **2. FAISS**: <https://github.com/facebookresearch/faiss>, <https://github.com/facebookresearch/faiss/releases/latest>, <https://github.com/facebookresearch/faiss/blob/main/faiss/IndexHNSW.h>, <https://github.com/facebookresearch/faiss/tree/main/c_api>, <https://github.com/facebookresearch/faiss/wiki/Special-operations-on-indexes>, <https://forum.opensearch.org/t/removing-items-from-k-nn-index/17289>
- **3. USearch**: <https://github.com/unum-cloud/usearch>, <https://github.com/unum-cloud/usearch/releases/latest>, <https://github.com/unum-cloud/usearch/blob/main/README.md>, <https://github.com/unum-cloud/usearch/blob/main/java/README.md>, <https://repo1.maven.org/maven2/cloud/unum/usearch/maven-metadata.xml>
- **4. Spotify Voyager**: <https://github.com/spotify/voyager>, <https://github.com/spotify/voyager/blob/main/README.md>, <https://github.com/spotify/voyager/blob/main/java/src/main/java/com/spotify/voyager/jni/Index.java>, <https://repo1.maven.org/maven2/com/spotify/voyager/voyager/maven-metadata.xml>
- **5. DiskANN (Microsoft; Rust "DiskANN3") and other Rust DiskANN work**: <https://github.com/microsoft/DiskANN>, <https://github.com/microsoft/DiskANN/blob/main/README.md>, <https://crates.io/crates/diskann>, <https://crates.io/api/v1/crates?q=diskann>
- **Zvec (round 2)**: <https://github.com/alibaba/zvec>, Maven Central artifact `org.zvec:zvec-java`
- **6. hnswlib (nmslib)**: <https://github.com/nmslib/hnswlib>, <https://github.com/nmslib/hnswlib/blob/master/README.md>, <https://github.com/jelmerk/hnswlib>
- **7. NGT (Yahoo Japan, now NGT-labs org)**: <https://github.com/yahoojapan/NGT>, <https://github.com/yahoojapan/NGT/blob/main/README.md>
- **8. ScaNN (Google)**: <https://github.com/google-research/google-research/tree/master/scann>, <https://pypi.org/project/scann/#files>
- **9. Annoy (Spotify)**: <https://github.com/spotify/annoy>, <https://github.com/spotify/annoy/blob/main/README.rst>
- **10. Lance / LanceDB**: <https://github.com/lance-format/lance>, <https://docs.lancedb.com/indexing/vector-index>, <https://github.com/lance-format/lance/tree/main/java>, <https://repo1.maven.org/maven2/org/lance/lance-core/maven-metadata.xml>
- **11. cuVS / CAGRA (GPU note)**: <https://github.com/rapidsai/cuvs>, <https://github.com/rapidsai/cuvs/blob/main/java/README.md>, <https://search.maven.org/solrsearch/select?q=g:com.nvidia.cuvs>, <https://github.com/rapidsai/cuvs/blob/main/java/cuvs-lucene/README.md>
- **12. Other serious ones found**: <https://github.com/intel/ScalableVectorSearch>, <https://github.com/VectorDB-NTU/RaBitQ-Library>, <https://github.com/qdrant/qdrant>, <https://github.com/vespa-engine/vespa>, <https://github.com/microsoft/SPTAG>

</details>

<details><summary><b>What we could not verify yet</b></summary>

#### Still unverified
- Lucene: `Directory` abstraction and commit recovery pages (standard, not opened); Lucene HNSW concurrent read-write semantics beyond NRT readers.
- FAISS: concurrent add and search safety; the serialized byte layout.
- USearch: JNI under GraalVM native image (needs a test); whether the fat JAR contains every platform in practice.
- DiskANN: macOS arm64 build; on-disk byte format; release artifacts.
- Voyager and Zvec: concurrency during writes; Zvec's other platform jars (only linux-arm64 confirmed in the listing); Zvec GraalVM.
- Independent benchmarks of USearch, Voyager, jvector, Zvec: none found.
- OpenSearch Lucene-on-Faiss numbers (blog, not opened); Cassandra SAI crash recovery; Astra and HCD internals (docs seen only through search summaries).
- ann-benchmarks run date (HTTP header 2024-12-09 against README "April 2025"); Wang et al. VLDB 2021 table 7 winners.


</details>

_Edit 2026-11-04: merged our three comments in this thread (plan and questions, shortlist, Lance addendum) into this one._
