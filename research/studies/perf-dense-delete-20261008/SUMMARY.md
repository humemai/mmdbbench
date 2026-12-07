# perf-dense-delete-20261008: SUMMARY

Verdict: the 8.1x is HARNESS-side. No engine bug found, so no upstream draft was written.

## Where it comes from
- The flagged cell is `arcadedb_dense_server` (0.955 ms/vector, rank 10/15), l3d_dense.py `ArcadeServer.delete_vectors`. The embedded arm uses the same statement.
- Shape: 1,000 victims, 5 batches of 200, one `DELETE FROM Article WHERE vid IN :ids` per batch, one transaction per batch (embedded) or one request per batch (served). Victims are ground-truth members, same set for every engine.
- `Article.vid` has NO index (only the LSM_VECTOR on embedding). Every batch is a full type scan: 5 scans of 1M vertices. The engine says so itself: `Attempt to scan type 'Article' ... 1 times. This operation is very expensive, consider using an index`. JFR (profile, 1M, lane path) top frames are record deserialization (Binary.getUnsignedNumberAndSize, BinarySerializer.deserializeValue, RecordFactory.newImmutableRecord); with a vid index the scan frames vanish and no vector-graph repair shows up.
- Comparators: Qdrant, Chroma, Milvus, Mongo, Arango, Surreal, ES delete by native id/key. pgvector, Neo4j, Memgraph, Falkor, LanceDB, DuckDB also have no id index (pgvector `vid INTEGER`, no PK), but their scans are cheaper; Kuzu has PRIMARY KEY(vid).
- Other ArcadeDB lanes already put `UNIQUE_HASH` on ids used only by equality (CAMPAIGN row 68, maintainers' answer on ArcadeData/arcadedb#9169, PR #9222; `fairness_check.ARCADEDB_HASH_ID_INDEXES`, pinned by `test_index_kinds.py` for four lane files). The dense lane was never added to that registry.

## Fix (harness, not applied)
`CREATE INDEX ON Article (vid) UNIQUE_HASH` in both ArcadeDB dense arms before the ingest (embedded `build`, served `build`), add `Article(vid)` to the registry and the `index_kinds` stamp, and the generated ingest-cost sentence under the dense table. This follows row 68 (vendor recommendation for the index kind, operating-point not a tuning knob, every other engine keeps its default or primary-key index). It costs ingest/index time, which the row must show (ingest not measured here). Batch size 200 stays. ArcadeDB docs (bindings/python/docs) have no vector-delete-specific guidance beyond the rebuild-ratio note in guide/vectors.md.

## A/B ratios (laptop, cores 12-15, random unit 128-d vectors, 1,000 deletes; A = lane path: Python, no vid index, batch 200; B = variant; ratio B/A, <1 is faster; ab.py 95% CI of the median per-round ratio)
Rounds 24-30 interleaved, round 0 warm-up, noise-filtered where the log existed. Ratios only.

| scale | B | wall | cpu |
|---|---|---|---|
| 1M | Python + UNIQUE_HASH on vid (b_1m_v1) | 0.238 [0.217, 0.256] | 0.412 [0.379, 0.446] |
| 1M | Python, batch 1000 (b_1m_v3) | 0.437 [0.394, 0.449] | 0.567 [0.546, 0.598] |
| 1M | Python, batch 50 (b_1m_v4) | 2.887 [2.833, 2.988] | 1.980 [1.908, 2.077] |
| 1M | Java 25 + hash index (d_1m_v8) | 0.185 [0.181, 0.204] | 0.353 [0.321, 0.367] |
| 1M | Java 25 delete by RID, vs Java lane (d_1m_rid) | 0.129 [0.123, 0.136] | 0.248 [0.235, 0.267] |
| 100k | Python + hash | 0.665 [0.614, 0.687] | 0.697 [0.678, 0.734] |
| 100k | Python by RID | 0.417 [0.348, 0.434] | 0.463 [0.416, 0.493] |
| 100k | Python batch 1000 / 50 | 0.653 / 1.852 | 0.687 / 1.319 |
| 100k | Java 21 / Java 25, no index | 0.878 / 0.905 | 0.905 / 0.909 |
| 100k | Java 21 / 25 + hash | 0.549 / 0.552 | 0.646 / 0.633 |

Python vs Java is a 9-12 percent effect at 100k, so the crossing is not the cause. The cost scales with scans (batch 50 = 4x the scans = 2.9x time at 1M). Python batch-50 vs lane time moves exactly as the scan count predicts.

Engine versions (Java driver, hash path, 1M, 30 rounds): official 26.10.1 vs newest main af4ce03048c4a352fd5e6b7de24f8e8075883bd0 (26.11.1-SNAPSHOT, BUILD-INFO.txt checked, run 37741950826): wall 0.963 [0.770, 1.014], cpu 0.967 [0.822, 1.019], no detectable difference. Without the index: wall 1.026 [0.993, 1.050], cpu 1.046 [1.032, 1.095] (main 3-10 percent worse on cpu, small, not pursued). Temurin 25 (CompactObjectHeaders) vs Temurin 21, hash path: wall 1.017 [0.853, 1.065], no difference. Both JDKs show the same scan cost without the index.

Remaining after the fix: Java 1M hash path about 0.3 s per 1,000 (about 0.3 ms/vector, JVM-warm cost incl.), against a comparator median of 0.118 ms/vector; the residual gap is perhaps 2-3x, and is for the served arm plus HTTP, not measured here.

## Caveats and what is not done
- Absolute numbers withheld (random vectors, not SIFT; laptop E cores). The served arm and the 1M embedded lane were not run through the real harness.
- Timing windows: runs inside the video-call window 07:45Z-08:20Z (16:45-17:20 KST) were discarded and re-run (the d_* files). The JFR run (about 08:02Z) is qualitative only. b_1m_v1-v4 finished before 07:45Z but predate the noise logger and ts; their drops were by ab.py's throttle/temperature rule only. Rounds before the t0/t1 fields (d_100k_*, d_1m_v8, d_1m_rid) were filtered by ts.
- Package ran at 98 C with throttling during the first matrix (another job on the cores); throttle-mismatched pairs were dropped by ab.py. Some earlier sets (1M Java no-index vs Python, v5-v7) had too few clean pairs and were replaced by the d_ sets.
- No Temurin JDKs were on the box; Temurin 21.0.12.1 and 25.0.4.1 were downloaded to ~/build-scratch/perf-dense-delete. Wheel JRE is Corretto 25.
- Not done: hash vs sorted UNIQUE on vid, the served arm A/B, ingest cost of the vid index, upstream duplicate search (no issue to file).
- Scripts copied here: build.py, run1.py, orch.py, DeleteBench.java; raw JSONL in ~/build-scratch/perf-dense-delete.
