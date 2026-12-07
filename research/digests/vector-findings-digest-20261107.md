# Vector search findings digest (exact kNN, ANN graph, jvector, LSM_VECTOR, comparators), 2026-11-07

Read-only digest of existing notes and result files. Written 2026-11-07 13:2x KST. Numbers are copied from the named source with its label and unit; where a source gives no CI or n, none is given here. Nothing was re-run. Hosts: "laptop" = Intel Core Ultra X9 388H, ab.py lane; "mini" = campaign machine, October/2026-11 instrument. Not read in this digest (no number quoted): `jvector-lucene-fp32-work-20261104` results, `vector-churn`, `vector-lifecycle`, `vector-filter-topk`, `vector-paths` results (never timed), `vector-quant-screen` layer 2.

## 1. Findings table

### 1a. Exact scan versus graph (LSM_VECTOR), agent-memory workload

Workload: 1 insert + 4 queries per turn, 768-d (first 768 coordinates of dbpedia-openai3 1536-d, renormalised), ab.py --noise, ratio B/A, A = graph G (explicit idle builds), B = exact SQL scan X (`vectorCosineSimilarity ... ORDER BY ... LIMIT 10`), Z = A/A control. Laptop, cores 6,7.

| claim | evidence | host | engine / package / pin | source |
|---|---|---|---|---|
| The graph answers faster than the exact SQL-function scan at every timed size (10k and up); decision GRAPH (X slower than G by more than 10 percent) | q_p99_ms X/G: n10000 7.409 [7.387, 7.48] (n 11 clean pairs); n30000 14.745 [14.463, 14.81] (n 10); n100000 27.511 [27.019, 28.301] (n 8). A/A (Z/G) p99 and p50 CIs contain 1.00 in all three units | laptop | native `arcadedb` 26.11.1, engine a3a5d12457 | `repros/exact-vs-graph-agent-memory-20261101/ab-native/ab-score.md`, DECISIONS #253 |
| Same, median latency | q_p50_ms X/G: n10000 8.346 [8.315, 8.39]; n30000 18.158 [18.069, 18.245]; n100000 50.243 [49.429, 50.684] | laptop | same | same |
| The scan has cheaper inserts and lower peak RSS (no index to maintain) | ins_p50_ms X/G: 0.65 [0.649, 0.651], 0.709 [0.705, 0.715], 0.78 [0.775, 0.787]; rss_mb X/G: 0.746 [0.744, 0.747], 0.619 [0.618, 0.62], 0.444 [0.434, 0.459] (rss_mb = peak RSS over process life, coarse) | laptop | same | same |
| Whole-loop wall time X/G (insert + queries) | loop_wall_s: 2.201 [2.183, 2.207], 2.483 [2.472, 2.503], 1.651 [1.633, 1.668] | laptop | same | same |
| "Exact is fast enough below 100k" is NOT supported for the SQL-function scan at 10k and above. Crossover below 10k not measured | reading in DECISIONS #253 | laptop | native 26.11.1 | DECISIONS #253 |
| SQL scan cost per row (12-turn probes, scan parallel inside the engine) | native: x_us_per_row 0.86965 / 0.826229 / 0.841093 us and q_p50_ms 8.70172 / 24.7918 / 84.1143 ms at n10000 / n30000 / n100000. JVM: 0.722015 / 0.583766 / 0.581587 us and q_p50_ms 7.22448 / 17.5165 / 58.1622 ms | laptop | native and `arcadedb-jvm` 26.11.1 | `repros/exact-vs-graph-agent-memory-20261101/probe-summary.txt` |
| JVM twin of the same study: at n10000 X/G q_p99_ms 9.407 [9.219, 9.935] (n 7, needs 10), q_p50_ms 6.035 [5.927, 6.142]; n30000 and n100000 X figures not evaluable (5 and 4 clean pairs). Score line: WEAK, not reportable. File last written 2026-11-07 10:18 KST, twin was still taking rounds per DECISIONS #253/#255 | partial; no verdict | laptop | `arcadedb-jvm` 26.11.1, engine a3a5d12457, bindings 2f28a328be | `.../ab-jvm/ab-score.md` |
| Engine rule (source reading of release a3a5d12457 and jar name strings, not a run): the engine cannot be forced onto its own exact path for a non-empty index. First query on a never-built graph builds it synchronously; under 1000 graph nodes it rebuilds on every query after a write; the delta scan runs on every search of an existing graph; `bruteForceScan` only for shortfall completion and narrow allow-lists. A small agent-memory collection pays a graph rebuild per write-then-query | source reading | n/a | release a3a5d12457 (corrects an earlier read of a main snapshot) | DECISIONS #255 |

### 1b. Default recall and settings

| claim | evidence | host | engine / package / pin | source |
|---|---|---|---|---|
| At default beam (no efSearch), recall falls as the index grows; efSearch 100 repairs SIFT | SIFT 128-d EUCLIDEAN recall@10, 3 reps: n 10000 default 0.984, ef100 1.000, ef400 1.000; n 100000 default 0.929, ef100 0.998, ef400 1.000 | laptop | wheel 26.10.2.post1, max heap 4096 MiB | `repros/vector-default-recall-20261024/table.md` |
| On random unit 1024-d COSINE data (adversarial, not real embeddings) default beam is poor | stored-vector recall@10 at n 100000: default 0.154, ef100 0.267, ef400 0.400, `big` index ef100 0.544. Self-hit@1 at n 100000: default 174/300, ef100 282/300, ef400 300/300 | laptop | same | same |
| neighborOverflowFactor stays at engine default 1.2 (not tuned in our favour) | orphans (graph-unreachable) at 50k x 128, maxConnections 32: 1.2 -> 299, 1.5 -> 139, 2.0 -> 85; build 10.20 / 10.97 / 9.84 s; peak RSS 813 / 784 / 814 MiB. deep10m recall@10 0.9506 measured in-session where `mergeWithDeltaScan` covers the orphans (0 of 331 orphans missed their self-query before close) | Aug 2026 campaign host (not stated in the passage) | old pin (Aug 2026) | DECISIONS #45 |
| Dense server build cache: bounding it to 100,000 slowed server build 2.84x without moving recall or latency | small tier server build_s median 222.4 s (auto, 5 reps 213.1 to 226.7) vs 630.8 s (bounded, 3 reps 627.3 to 635.5); recall 0.9867 to 0.9884 vs 0.986 to 0.9884; p50 2.90 to 3.05 vs 2.87 to 3.09 ms. Dense lane now runs the engine default (0/auto) | campaign host (Aug 2026) | old pin | DECISIONS #48 amendment, #51, #52 |
| Rebuild cost after churn: full graph rebuild after about 20 percent churn | 285 s NONE, about 21 min PRODUCT at 100k x 1536-d on 2 cores | laptop | 26.10.2 | OPEN-ITEMS row 81 |
| jvector #777 merge check: merged graph recall within run-to-run noise of a fresh rebuild at about a third of the time, deletes dropped, ordinals honoured; suites pass on JDK 21 and 25 | no more figures in the note | laptop | jvector PR 777 | `repros/jvector-777-20261103/comment-5397-jvector-results.md`, OPEN-ITEMS row 86 |

### 1c. ArcadeDB vs jvector vs Lucene, quantizers (Java layer, 100k vectors)

| claim | evidence | host | engine / pin | source |
|---|---|---|---|---|
| ArcadeDB NONE (fp32) is not slower than jvector FP32 at matched recall | lat50 ad-NONE / jv-FP32: sift128 0.910 [0.901, 0.926] (n 12; 211.7 us vs 233.0 us; recall 0.9907 vs 0.9896); dbpedia-1536 0.922 [0.915, 0.925] (n 11; 931.3 us vs 1010.2 us; recall 0.968 vs 0.967). A/A control 1.005 [0.991, 1.019] and 0.996 [0.994, 1.006] | laptop | ArcadeDB build 614090f38f, JDK 25.0.4.1 default object headers (no compact headers) | `repros/vector-quant-screen-20261025/jvgap-official.md` |
| 1-bit gap: ArcadeDB BINARY is 1.41x slower than jvector BQ; BINARY rerank reads each candidate with a record lookup | ad-BINARY / jv-BQ lat50 1.408 [1.390, 1.421] (n 12; 423.4 vs 592.9 us); ad-BINARY / ad-NONE 0.636 [0.632, 0.645]; jv-BQ / jv-FP32 0.421 [0.414, 0.422]. JFR estimate: rerank about 179 us per query (ArcadeDB) vs about 105 (jv-BQ). Filed as ArcadeData/arcadedb#11298, lvca PR #11319 | laptop | same | same; OPEN-ITEMS rows 117, 121 |
| jvector INT8 passes the pre-registered rule | INT8 / jv-FP32 p50 0.767 [0.760, 0.773] (sift128), 0.920 [0.906, 0.950] (1536-d); int8 12.8 MB vs fp32 51.2 MB (sift128); recall 0.95 at R=0 | laptop | jvector #709 head 934c13a151 | DECISIONS #233 |
| Lucene BBQ vs jvector PQ: no RaBitQ request to jvector | recall BBQ1 0.9748 vs PQ192 0.9629, BBQ2 0.9752 vs PQ384 0.9685 (bar +0.02 not met); Lucene p50 B/A 0.629 [0.624, 0.643] and 0.652 [0.645, 0.663]; 2-thread qps 0.601 [0.540, 0.626] and 0.643 [0.568, 0.651]; fp32 pair recall 0.9689 vs 0.9764, p50 B/A 0.635 [0.628, 0.643]. ONE timed cell (1536-d 100k). Amendment: the fp32 check pair is not like-for-like (COSINE vs DOT_PRODUCT, neighbours 64 vs 32, hierarchy vs flat, alpha), so the "fp32 search path gap" is not an engine statement | laptop | jvector vs Lucene 10.x | DECISIONS #236 |
| ArcadeDB BINARY recall fails on non-negative data (SIFT min 0, 76 percent components above 0; BINARY recall@10 0.25 at every efSearch, jvector BQ 0.119) | before #10975; after it BINARY/NONE p50 0.586 | laptop | main, Oct 2026 | OPEN-ITEMS rows 74, 93 (row 93 old PQ and INT8 figures marked SUPERSEDED) |
| Default quantization stays NONE; PQ for large read-heavy indexes: recommendation NOT written | 1.3x slower at 1536-d default after #11006 (1.295 JDK 25, 1.317 JDK 21), filed #11071 | laptop | main | OPEN-ITEMS row 93 |

### 1d. Native vs JVM wheel, vectors (superseded pin, to be re-run)

| claim | evidence | host | pin | source |
|---|---|---|---|---|
| On the old pair the JVM wheel was faster for vector build and search; native used less memory | native/JVM, n 12 to 14 clean pairs: build_s 1.62 [1.6, 1.64] (128-d), 3 [2.99, 3] (768-d), 3.25 [3.22, 3.26] (1536-d); fn_def_p50_ms 1.42 / 2.09 / 2.38; sql_def_p50_ms 1.21 [1.18, 1.23] / 1.49 [1.47, 1.51] / 1.75 [1.72, 1.85]; peak_rss_mib 0.505 / 0.621 / 0.66 | laptop | native image linked engine 26.10.2 vs JVM wheel 26.11.1-SNAPSHOT jars (mixes runtime and engine version); stale, re-pinned to the 26.11.1 pair and queued | `repros/vector-wheels-ab-laptop-20261026/ab/ab-score.md` |
| Highway (native library) provider vs scalar in the native wheel | docs_numbers.py: HWY_BUILD_X 2.2 to 2.5, HWY_QUERY_PCT 14 to 30 (at 768 and 1536-d), 128-d 6 percent; Highway default for the native wheel on Linux x86_64 and aarch64 (ArcadeData/arcadedb-python#154). Native wheel default is scalar `DefaultVectorizationProvider`; JVM wheel uses the Vector API | laptop | old pair | `docs_numbers.out`, DECISIONS #226, `repros/exact-scan-microbench-20261106/README.md` |

### 1e. Comparators' dense lane (l3d), mini

Only the non-ArcadeDB engines' deep10m (9.99M vectors) rows were read; ArcadeDB's 26.11.1 dense rows do not exist yet. Source: `repros/dense-rep1-20261103/output.md`, a thermal audit of qC06 (rep 1), qC14 (rep 2, excluded as turbo-affected, DECISIONS #228) and qC22 (rep 3, turbo guarded). Rep 1 ran slow (clock inferred 735 to 872 MHz), so these numbers are NOT campaign values; they show the spread only. search p50 ms, rep 1 / rep 2 / rep 3: pgvector 5.4 / 3.5 / 3.6; duckdb_vss 5.4 / 3.6 / 3.8; mongodb 36.8 / 32.5 / 13.9; ladybug 129.5 / 93.0 / 156.7; sqlite_vec (brute force, no ANN index) 1766.6 / 1584.3 / 1862.1 (build_s 103 / 103 / 152). pgvector build_s 3690 / 1986 / 1084.

Other comparator facts: ladybug 0.22.0 small (1M vectors) index 111.58 s, recall 0.9763, whole mutation pass 677.6 s, crash of 0.20.4 gone (`repros/ladybug-vector-ext-20261025/README.md`). CrateDB dense small timed out at the 1800 s cap on its first rep (OPEN-ITEMS row 120). Neo4j's vector index was BINARY-quantized, withheld and fixed (DECISIONS #135). pgvector uses binary COPY (#174). Engines that ship both fp32 and int8 run both (DECISIONS #53 area; Qdrant, Milvus, ArcadeDB, sqlite-vec int8, LanceDB IVF_HNSW_SQ). `small` = 1M vectors (ladybug note: "small (1M vectors)"), `deep10m` = 9.99M.

## 2. Settled, hypothesis, not measured

Settled (measured, CIs given, A/A clean):
- Native 26.11.1, 768-d, 10k to 100k: the graph beats the SQL exact scan on query latency by 7.4x to 27.5x p99 (table 1a). The SQL scan's insert and RSS are cheaper.
- ArcadeDB fp32 search is not slower than jvector fp32 at matched recall (0.91 and 0.92 lat50); the 1-bit gap is the BINARY rerank record reads (PR #11319 open).
- jvector INT8 passes the pre-registered rule; Lucene BBQ vs PQ gave no request (one cell).
- The default beam under-recalls on large indexes; efSearch 100 fixes SIFT (table 1b). Engine default stays; recommendation to upstream, not a local change.
- Default quantization NONE; the dense lane runs the engine default build cache.

Hypothesis (not yet tested or only partly):
- The graph may lose below a crossover under 10k vectors (not measured), and a small-graph rebuild per write-then-query (under 1000 nodes, #255) is expected to hurt n500; this is source reading only.
- The fp32 Lucene vs jvector gap may be harness settings (#236 amendment); a work probe was queued, its result was not read here.
- The numpy exact scan being "fast even to 1M" (a user report) is a hypothesis; the micro study measures it.
- SIMD brute force in Java (jvector `VectorUtil`) could be a viable exact path; no number exists yet.
- Whether the JVM twin repeats the native verdict (partial: 9.407 at n10000 on 7 pairs, WEAK).

Not measured yet (queued or held; states as read 2026-11-07):
- `exact-vs-graph@ab-jvm`: in flight, WEAK; rescored after score.py n2000 fix (pinned file, refresh SHA256SUMS after the twin ends).
- `exact-vs-graph-extension-20261107`: units n500, n1000, n3000 plus arm D (graph over a 1000-row prefix plus the engine's own delta scan), after the JVM twin; estimate native about 4.4 h typical, 15.7 h at cap, JVM about 3.7 h, 13.3 h at cap (ESTIMATE.md, n500 rebuild cost is the largest assumption). Rule for n500: GRAPH needs CI lower end above 2.0, EXACT-OK needs CI upper end at or below 0.50. n300000 deferred.
- `exact-scan-microbench-20261106`: Java and numpy scan arms at N 1k to 300k plus 1M scan-only stage (`exact-scan-micro-big`, about 40 min, kept); information study, no verdict; native-image Vector API probe (`exact-scan-micro-native-probe`) waits on markers. Dry runs of Java and numpy arms passed; full stage run state not verified here.
- `exact-vs-graph-memory-profile-20261106`: untimed memory/disk profile, 768-d 1k to 300k, 1536-d, 1M; README said nothing run at writing; `evg-mem-m1` (1M, 14 GB, about 2 h) HELD by `~/build-scratch/measure-queue/evg-mem-m1.stale` (DECISIONS #254: 1M only if 100k exact path looks promising).
- Timed 1M vector cells (sift128-1M, dbpedia-1536-1M): wait for the end of the 2611 pass on mini (OPEN-ITEMS row 76); timed cells are 100k only.
- `vector-paths-20261028` (Java API vs find_nearest vs SQL vs Cypher SEARCH, with filters): never timed (row 83).
- Quant screen layer 2 (Python/SQL, 26.11.1 pair, sift128 12 timed arms about 2.2 h at 13 rounds, 3.5 h at cap; 1536-d after its prep) and reopen / cold first query cells (row 42, held).
- Three-way Lucene, jvector, ArcadeDB A/B program and library evaluation on discussion 11265: after the paper (DECISIONS #242).
- Agent-memory cap-threads arm (needs mini); live-graph inserts PR (#5397, after lvca answers and 26.11.1).
- Native 26.11.1 vs JVM vector A/B on the released pair (`vector-wheels-ab-laptop`): re-pinned, pending its release dry run.

## 3. What it means for agent-memory use

Evidence says: for the SQL-function exact scan, graph search wins from 10k up (7.4x p99 at 10k), so "exact below 100k" is not a good default for that path. Evidence does NOT yet cover the regime that matters for agents: collections of hundreds to a few thousand vectors with new vectors arriving every turn. The engine already combines the two: the graph covers the settled bulk and a delta scan covers rows not yet in the graph (the delta scan runs on every search of an existing graph, #255), but it rebuilds the graph on every query after a write while under 1000 nodes. So the practical reading, pending the extension study:
- Small N (under 1000): the engine rebuilds per write-then-query; an exact path (arm X, or the Java SIMD scan if the micro study supports it) is plausibly cheaper. Hypothesis, to be decided by n500 (G, X, Z only).
- New vectors arriving: delta scan (arm D, graph over a 1000-row prefix plus exact delta) is the design under test at n1000, n3000 and up. No result yet.
- Settled bulk: use the graph (LSM_VECTOR), efSearch 100 on large or high-dimensional collections; default quantization NONE.
- Rebuild cost after churn and rebuild-blocks-search behaviours (explicit `buildVectorGraphNow()` blocked a concurrent search until the build ended, 19.0 s and 16.3 s builds, Python probes; engine-API repro written, not run) are the other agent-memory risks; the live-graph insert proposal (#5397) targets them.
Do not claim "exact for delta and small N, ANN for the bulk" as a measured result yet; it is the design the extension study tests.

## 4. The mini's role (four-arm pass: qV04, qN04, qV06, qN06)

Cells (from `mini-ab-prep/fourarm-2611/DESIGN.md` and `passorder/eta_fourarm_passes_20261106.md`): qV04 and qN04 = lane l3d dense fp32 plus multipass overlay, small tier (1M vectors), embedded and server arms (2 cells plus overlays), JVM chain (qV) and native chain (qN, `BENCH_SERVER_BUILD=native`). qV06 and qN06 = same at deep10m (9.99M vectors). Priced hours per pass: small 0.32, large 3.82 (ETA model, not measured; drift factor l3d search x1.74 to x1.89 vs the October instrument). The small-tier server arm also gets the PostgreSQL-wire twin (`arcadedb_dense_server`, estimate from #563, not measured). N=3 for everything about Nov 13 to 15 UTC, central Nov 14 (#247, upper bounds in the older draft table); then n=4, n=5. One timed job at a time; deep10m cells can be censored by the cap rule (#188, three comparator deep10m cells already skipped).

What each will tell us:
- qV04 / qN04 (1M, embedded and server, JVM and native): ArcadeDB dense build_s (ingest and index parts, close phase from #223), warm search p50 and recall at the engine defaults (build cache 0/auto), memory and disk per phase, on the release pair. The embedded/server and JVM/native axes at 1M. First like-for-like set of ArcadeDB dense numbers against the comparators on the same mini instrument. The overlay is a second independent build of the same cell (repeatability, same-stage main vs mp builds, section 8 of the dense-rep1 audit); in the earlier campaign the int8 numbers came from the overlay (DECISIONS 2026-08-30 passage); whether the 2611 overlay carries int8 is not stated in the files I read.
- qV06 / qN06 (9.99M): same figures at 10x, deployment axis and heap/page-cache pressure, build time at scale (the October server build at 10M ran past 17,511 s at one point before the cache fix, DECISIONS #51). Whether ArcadeDB completes within the cap at all is itself a result.
Will NOT tell us: exact vs graph crossover, small-N or delta behaviour (l3d has no exact arm for ArcadeDB; sqlite_vec is the only exact comparator), jvector/Lucene differences, quantizer ranking, or timed 1M ab.py cells. Those are laptop studies (section 2) or the later 1M mini jobs (row 76).

Caveats: the l3d medians come from a single mini instrument with rep-to-rep spread from thermal state (dense-rep1 audit); reps 3 and later use the turbo guard and idle-state hold fixes (#228, #234).
