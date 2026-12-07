# Standalone repro: jvector vs Lucene fp32 search cost (no harness classes)

Written 2026-11-04 02:18 KST. NOT RUN: static checks only (`javac --release 21` and `--release 25` in Temurin containers, `bash -n`, shellcheck, pyflakes, the `.npy` converter on a 7-row file). The first run is where a runtime error would show; `SMOKE=1` is the smallest run (see below). OPEN-ITEMS 117, DECISIONS #236 amendment 2. Draft upstream issue: `../DRAFT-ISSUE.md` (not posted).

## What it is

`JvectorLuceneWork.java` is one file. It reads two `.fvecs` files, normalises every vector to unit length, builds a jvector 4.0.1 graph and a Lucene 10.5.2 HNSW index, reopens both and measures the same queries on both at the same ef.

Settings, copied from our benchmark's `vq.JvArm` and `vq.LuArm`:

| | jvector 4.0.1 | Lucene 10.5.2 |
|---|---|---|
| build | `GraphIndexBuilder(bsp, dim, 32, 100, 1.2, 1.2, false, true, pool, pool)`: M 32, beamWidth 100, neighborOverflow 1.2, alpha 1.2, addHierarchy false, refineFinalGraph true, concurrent insertion on all available cores, then `cleanup()` | `Lucene99HnswVectorsFormat(32, 100)` through a `Lucene104Codec`, one thread, `forceMerge(1)`, no compound file, serial merge, a RAM buffer of 60% of the heap capped at 1900 MB |
| similarity | `VectorSimilarityFunction.COSINE` (and DOT_PRODUCT on the same graph as a second path) | `DOT_PRODUCT` on the unit vectors |
| index at search time | graph written with `InlineVectors(0)` (topology only) and reopened with `OnDiskGraphIndex.load`, as our arm does (so `OnDiskGraphIndex.View.processNeighbors` is the code that runs, not the on-heap graph's); fp32 vectors on the heap, scored through an `ExactScoreFunction` | the one segment, vectors read from the mapped `.vec` file; dimension limit raised to 4096 by a delegating `KnnVectorsFormat` wrapper (Lucene refuses more than 1024 by default; reading and writing are the stock format's) |
| search | `GraphSearcher.search(ssp, 10, ef, 0, 0, Bits.ALL)` | `IndexSearcher.search(KnnFloatVectorQuery(field, q, ef), ef)`, first 10 hits; second path `HnswGraphSearcher.search` directly |

Two settings are not the same recipe in the two engines and the program does not hide that: Lucene keeps up to 2 x M = 64 neighbours on level 0 and has a hierarchy, jvector (addHierarchy false) has one layer with 32. That is why it counts the work per query instead of only timing it.

## Run

Jars (Maven Central coordinates; jvector also declares commons-math3 3.6.1 and snakeyaml 2.4, unused here):

```
io.github.jbellis:jvector:4.0.1   org.apache.lucene:lucene-core:10.5.2   org.agrona:agrona:1.20.0   org.slf4j:slf4j-api:2.0.16
```

```
java --add-modules jdk.incubator.vector --enable-native-access=ALL-UNNAMED -Xmx4g \
  -cp jvector-4.0.1.jar:lucene-core-10.5.2.jar:agrona-1.20.0.jar:slf4j-api-2.0.16.jar \
  JvectorLuceneWork.java base.fvecs query.fvecs --work /path/to/scratch
```

JDK 21 or 25. Options: `--n N` first N base vectors, `--nq Q` first Q queries, `--ef 50`, `--work DIR` (about 1.3 GB at 100000 x 1536; the program deletes and rewrites `DIR/jv.vecgraph` and `DIR/lu` in the build phase), `--phase all|build|work|time|micro` (`all` is the default; for a measurement run each phase as its own JVM, like a JMH fork, because all-in-one lets the JIT profile of one path leak into the next), `--path jv-cos|jv-dot|lu-searcher|lu-direct` with `--phase time`, `--warm 3`, `--passes 7`. The `work`, `time` and `micro` phases need the same `--n` as the `build` phase.

Smallest smoke (a correctness check of the program, not a measurement): `--n 2000 --nq 50 --warm 1 --passes 1`, or `SMOKE=1 bash run_standalone.sh`.

## What it prints

| line | content |
|---|---|
| `INFO` | java version, jvector provider (`PanamaVectorizationProvider` expected), Lucene version, n, dim, nq, ef, cpus, heap |
| `BUILD` | build seconds and file bytes of each engine |
| `WORK settings`, `WORK recall@10` | recall@10 against a brute-force top 10 (dot product over the unit vectors), jvector COSINE and DOT_PRODUCT, Lucene |
| `WORK jvector similarity_computations`, `WORK lucene similarity_computations` | min, median, mean, p95, max per query. jvector: a counting wrapper around the `ExactScoreFunction`. Lucene: a replay of the search with `HnswGraphSearcher` and a counting `RandomVectorScorer` (score calls plus the sizes of `bulkScore` calls) |
| `WORK jvector expanded`, `WORK lucene expanded_level0`, `WORK lucene bulkScore_calls` | nodes expanded per query (jvector `SearchResult.getExpandedCount()`, Lucene `seek` calls on level 0) and `bulkScore` calls per query |
| `RATIO` | jvector / Lucene computations |
| `CHECK` (5) | jvector counter equals visited + 1; jvector COSINE and DOT_PRODUCT walks equal; Lucene totalHits, collector.visitedCount() and scorer calls equal; Lucene searcher ids equal replay ids; recall above 0.5. `CHECKS total=N failed=M`; exit code 3 when one fails |
| `TIME path=` | mean microseconds per pass, median of the pass means |
| `MICRO` | ns per compare on 200000 random nodes (memory bound) and on 64 hot nodes (cache resident): jvector COSINE and DOT_PRODUCT `compare`, Lucene `score(node)` and `bulkScore` over 32 nodes (per node) |
| `DERIVED` | time per query, microseconds per similarity computation (median pass mean / mean computations), micro ratios (`all` phase in Java; `run_standalone.sh` computes them with awk from the lines above) |

## Data

Our data: the first 100000 rows (base) and the 1000 held-out rows (queries) of the Qdrant dataset `dbpedia-entities-openai3-text-embedding-3-large-1536-1M` (OpenAI text-embedding-3-large vectors of DBpedia entities, 1536-d, unit length, MIT licence, source revision 4a9731217921bc476a0f03544f11f22ae4903fa5 per `meta.json`). Our copies are float32 `.npy` files in `~/build-scratch/vector-quant-screen/data/dbpedia-openai3-1536-100000/` (`base.npy` 614400128 bytes = 100000 x 1536 x 4 + header, `q.npy` 1000 rows, `meta.json`), prepared by `../../vector-quant-screen-20261025/prep_data.py`. `npy_to_fvecs.py` converts them: `uv run --no-project --with numpy python npy_to_fvecs.py base.npy base.fvecs` (4 + 1536 x 4 bytes per vector, so 614,800,000 bytes for the base file). `run_standalone.sh` does the conversion into `~/build-scratch/jvector-lucene-fp32-standalone/data/` when the `.fvecs` files are missing.

Public alternative (not fetched here): the SIFT1M corpus of the TEXMEX collection (`sift_base.fvecs`, `sift_query.fvecs`, 128-d, 1M and 10k vectors; INRIA; the address ftp.irisa.fr/local/texmex/corpora/ is from memory and was not checked). Use `--n 100000`. The program normalises the vectors, so COSINE and DOT_PRODUCT rank alike there too. We have not run it: at 128 dimensions a compare is short and the picture may differ, so a SIFT run is a separate measurement.

## run_standalone.sh and the queue line

`run_standalone.sh` runs the program in `eclipse-temurin:21-jdk` and `eclipse-temurin:25-jdk` containers (`--cpuset-cpus 8-15`, `--memory 7g`, `-Xmx4g`, no network, jars and data mounted read-only as resolved real directories, only `out-<stamp>/` writable, no symlinks into the containers). Per JDK: build, work, micro, then the four time paths twice (round 2 in reverse order), each in its own JVM; then the DERIVED lines and a presence test for every CHECK. The jars come from `~/.m2/repository` and are checked against the sha256 that the main probe verified (jvector 4.0.1 `1a3294c2...920950de`, the same file as the jar in our wheel; lucene-core 10.5.2 `39210e10...d8c635`). It deletes the work directories on success (`KEEP_WORK=1` keeps them). Runtime: not measured; the builds dominate (Lucene on one thread), two JDKs in sequence, expect tens of minutes. Memory: container cap 7g, heap 4g (the fp32 base alone is 586 MiB on the heap, the Lucene RAM buffer up to 1.9 GB).

Queue line (text only, not added; MEASURE 0 because the timing it prints is indicative):

```
jvector-lucene-fp32-standalone | 0 | 7 | 7 | 8-15 | cd $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/jvector-lucene-fp32-work-20261104/standalone && bash run_standalone.sh > run_standalone.out 2>&1
```

After the run: `python3 -I ../make_issue.py` reads `run_standalone.out` (refuses a SMOKE run, a failed run or a missing CHECK) for the Reproduce section of the issue.
