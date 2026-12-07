# BINARY rerank cost: Java repro and upstream issue draft (2026-11-05)

REMOVE WHEN: the issue is filed and answered upstream, or dropped.

## What

LSM_VECTOR with BINARY quantization on upstream main `614090f38f`: the rerank (`rerankOnStoredVectors`) reads each of `k * rerank` candidates through the record layer (`readRecordVectorArray`). This folder holds a one-file Java repro against the engine API, a runner, and a draft upstream issue. Nothing is posted and nothing has been run (no java, docker or javac on the laptop for this task).

| file | what |
|---|---|
| `BinaryRerankCost.java` | package-less repro: seeded random unit vectors, `CREATE DOCUMENT TYPE Doc` (id LONG, embedding ARRAY_OF_FLOATS, one bucket), `CREATE INDEX ... LSM_VECTOR METADATA {dimensions, COSINE, BINARY}`, close and reopen, then A `findNeighbors(k 10, ef 20, rerank 10)`, B the same with rerank 0, C only the `lookupByRID` + `get` of A's 100 candidates. Prints p50, mean and p99 per query. |
| `run.sh` | compiles and runs it against a CI jars dir in `eclipse-temurin:21-jdk` and `:25-jdk` containers (pattern of `../agg-parallel/run.sh` and `../agent-memory-20261028/run_java.sh`), cores from `CPUS`, `TIMED=1` holds the timed lock. Results go to `out-jdk21*.txt`, `out-jdk25*.txt`, `out-env*.txt` here. |
| `ISSUE-DRAFT.tmpl.md`, `build_draft.py`, `ISSUE-DRAFT.md` | the draft; every figure is filled by `build_draft.py` from `jvgap-official.md` and `summary.md` (no typed numbers). Rerun `uv run --no-project python -I build_draft.py` after editing the template. The "Repro results" section is a placeholder to fill from the queued run. |

## Evidence (read, not copied by hand)

- `../vector-quant-screen-20261025/jvgap-official.md` (1-bit row: ad-BINARY / jv-BQ p50 1.408 [1.390, 1.421], 12 clean pairs, build `614090f38f`).
- `../vector-quant-screen-20261025/README.md`, sections "jvgap follow-ups (1) to (3)" (efSearch equivalence, code path) and "jvgap follow-up (3) result: JFR of the 1-bit pair".
- `../vector-quant-screen-20261025/java-layer/jfr-jvgap-20261105/summary.md` and `out/*-top.txt`.
- Jars: `~/build-scratch/jars-614090f38f/arcadedb-lib` (`java-layer/MANIFEST-jvgap-614090f38f.txt`).

## Where each repro setting comes from

| setting | value | source |
|---|---|---|
| dimensions, similarity | 1536, COSINE | the dbpedia-openai3-1536-100000 cell; `AdArm.metadataJson` writes `{"dimensions", "similarity", "quantization"}` only |
| quantization | BINARY | `AdArm.metadataJson` (kind BINARY) |
| maxConnections, beamWidth | not set: engine defaults (32, 100) | `AdArm.metadataJson` passes neither; #10968 report lists the defaults |
| efSearch, rerank, k | 20, 10, 10 | calibrated ad-BINARY arm in `jvgap-official.md` |
| search call | `LSMVectorIndex.findNeighbors(q, 10, ef, rerank, null, WorkGuard.forCommandDeadline(null))` | `AdArm.open` (direct call, no SQL) |
| schema | document type `Doc`, one bucket (engine default `typeDefaultBuckets` 1) | `AdArm.ingest`; the task text said vertex type, the harness uses a document type, so the repro does too |
| ingest | batches of 5000, then `CREATE INDEX`, `buildVectorGraphIfPending(null)`, close, reopen | `AdArm.ingest`, `AdArm.index`, `AdArm.open` |
| JVM | `--add-modules jdk.incubator.vector --enable-native-access=ALL-UNNAMED`, `-Xmx5g` | `JFLAGS` of `env.sh`, heap of the 1536-d timed cell |

Differences from the study that a reader should know: random vectors instead of DBpedia (a timing fixture; recall is only printed with `recall=true`), a plain timing loop instead of JMH (so it shows the share, not a gated ratio), and C is a proxy for the read cost obtained through public calls, since the walk's candidate list is private.

## Queue lines for the queue's owner (MEASURE-QUEUE.txt; not added)

Memory figures are estimates: the container limit is 7 GB with a 5 GB heap, and the jvgap dbpedia-1536 prep line (same 100,000 x 1536 build) was queued with NEED_GB 6 and JOB_MEM_GB 7. Wall time is unknown (build of 100,000 x 1536 plus 10,000 queries of A, B and C per JDK; guess 10 to 20 minutes per JDK). The smoke is the first compile of the Java file: a compile error shows in `out-jdk21-smoke.txt` and the line exits 3.

```
binary-rerank-smoke | 0 | 3 | 3 | 14,15 | cd $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/binary-rerank-cost-20261105 && CPUS=14,15 MEM_GB=3 XMX=2g N=5000 Q=200 WARM=2 PASSES=2 RECALL=true TAG=-smoke bash run.sh > smoke.qb.out 2>&1
binary-rerank-timed | 1 | 6 | 7 | 6,7 | cd $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/binary-rerank-cost-20261105 && TIMED=1 CPUS=6,7 MEM_GB=7 XMX=5g bash run.sh > timed.qb.out 2>&1 | after=timed-deciding
```

(The timed line's `| after=...` is the queue's own trailing field, not part of the command; drop it if the smoke should not gate it. Smoke first, then check `out-jdk21-smoke.txt` and `out-jdk25-smoke.txt` for the three A, B, C lines and `C / A at p50` before releasing the timed line. Timed output: `out-jdk21.txt`, `out-jdk25.txt`. Both lines run both JDKs one after the other.)

## State and open points

- Not compiled, not run. The Java file was written against the signatures read at `614090f38f` (`findNeighbors`, `WorkGuard.forCommandDeadline`, `buildVectorGraphIfPending(null)`, `TypeIndex.getIndexesOnBuckets`, `Database.lookupByRID`), the same calls `AdArm.java` makes; the smoke is the check.
- Upstream check (2026-11-05, `gh search` issues and PRs, open and closed): no issue or PR on the cost of the rerank read. Related and closed: #10968 and #10975 (BINARY walk on the codes), #9633 and #9740 (rerank correctness), #11003 and #11006 (fp32 fetch). Main `07c0cc742b` has the same rerank code, 11 lines lower.
- The JFR summary says "mostly the rerank reading records", but the generated numbers say: of the 170 us gap about 74 us sit in the rerank block and about 55 us in the walk. The draft states that; the read itself is about 144 us of 593 us (an estimate from sample shares).
- `rerank 0` does not remove the reads: the engine still reranks `max(k, ef)` = 20 candidates, so B is not a no-read baseline. C is the direct measure.

State (2026-11-05 07:21 KST): smoke rc=0 on JDK 21 and 25 (N 5000, out-jdk21-smoke.txt, out-jdk25-smoke.txt; the Java file compiles and runs; timings of a 5000-vector fixture are not the measurement). Draft gained question 3: the rerank reads records even when storeVectorsInGraph keeps full vectors inline (checked in LSMVectorIndex.java at 614090f38f, :9348-9370 and :7445). Timed line binary-rerank-timed queued; the issue is posted after its results fill the placeholder.

State (2026-11-05 08:21 KST): timed run rc=0 on JDK 21 and 25 (out-jdk21.txt, out-jdk25.txt): A p50 740.1/737.6 us, C reads-only 72.0/71.1 us, C/A 0.097/0.096. POSTED ArcadeData/arcadedb#11298 (body generated by build_draft.py from the result files; ISSUE-BODY.md is the posted text).
