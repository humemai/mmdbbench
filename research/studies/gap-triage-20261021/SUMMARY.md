# Gap triage redone 2026-10-21 on rows incl. tier 3 (qP28-qP31)

READ-ONLY, laptop only: nothing filed, nothing run on mini. New rows: scratch copy `rows-20261021.jsonl` of mini's `runs_page_d36b4ca3a.jsonl` (1185 rows, kept 774). Previous input: `base/rows-20261019.jsonl` (1088 rows, kept 684). Same `triage.py` logic as `../gap-triage-20261018/` (copied with an output-dir argument); on the old rows it reproduces `gaps-20261018.tsv` exactly (88 arm rows). Every number below is written by `build_summary.py`.

## Counts

- Arm-cells compared: 487 now, 487 before.
- Distinct cells (lane, scale, workload, class, column): 41 now with at least one ArcadeDB arm in the gap set, 43 before.
- Gap arm rows: 78 now, 88 before. By arm row: CHANGED 10, GONE 11, NEW 1, SAME 67.
- By cell: CHANGED 5, GONE 3, NEW 1, SAME 35 (compared over the union of old and new gap cells, 44 cells).
- ArcadeDB arm-cells whose value changed between the two row sets: 0 of 487. Arm-cells whose best comparator value changed (a new arm became best, or a rerun): 36.

## Filters: tier-3 rows need no new filter

Same filters as before (rc 0, instrument 2026-10, reps 1 to 3, latest row per key). Tier-3 comparator arms new in this file and kept: duckdb_e2 (18 rows), elasticsearch_dense (6 rows), elasticsearch_dense_int8 (6 rows), falkordb_dense (6 rows), ladybug_dense (6 rows), ladybug_e2 (18 rows), lancedb_dense_fp32 (3 rows), memgraph_e2 (18 rows), mongodb_dense_int8 (3 rows), neo4j_dense_int8 (6 rows). All are rc 0 with reps 1 to 3, so they enter the cells with 3 reps.
Tier-3 arms that failed and so are in NO cell: arangodb_dense_int8: l3d/small rc=-1; memgraph_dense: l3d/small rc=1, l3d/deep10m rc=1; memgraph_dense_int8: l3d/small rc=1; pgage_graph: l2/sf1 rc=-1, l2/sf1 rc=-1, l2/sf1full rc=-1. Two things to keep in mind: (1) the dense cells now mix fp32 and int8 comparators in one ranking, as the old cells already did; ArcadeDB's own int8 arms are separate arm-rows. (2) Nothing here is a harness filter problem; the failed arms are failed runs on mini.

## Result in one sentence

Every ArcadeDB value is identical between the two row sets (0 changed). The gap set moved only because 10 new comparator arms entered the same cells and shifted the MEDIAN and the rank; the ratio against the best comparator did not change in any gap cell (see the lines below). So NEW, CHANGED and GONE here are comparator-set effects, not ArcadeDB regressions or fixes.

## NEW and CHANGED cells (one line each)

- **NEW** l3d deep10m search, cold p99 ms [relaxed]: ArcadeDB embedded 16.93 vs best comparator qdrant_dense_int8 1.325 = 12.78x vs best; vs median 2.77 -> 2.08 (rank 9 of 13 -> 13 of 18); ArcadeDB values unchanged: yes; best comparator unchanged: yes; arms in this cell: embedded; comparators added: elasticsearch_dense, elasticsearch_dense_int8, falkordb_dense, ladybug_dense, neo4j_dense_int8.
  - Hypothesis (engine): Engine behaviour (tail latency). The ArcadeDB value is unchanged: the cell is new only because the tier-3 arms moved the median and rank. The p99 to p50 spread of the ArcadeDB arms (table below) is much wider than that of the in-memory ANN engines, so the tail looks like first-touch page reads, JVM GC or cache misses on the 10M index, not a comparator mode (the int8 arm exists on both sides). Server arm is the same shape.
  - Test: Probe, not an A/B first: laptop run of the dense search at 1M to 2M vectors with per-query latencies logged (cold vs after a warm-up pass, GC log on), through tools/ab.py --noise; if the tail disappears after one warm-up pass it is a cold-read effect; if it stays, GC or the search path.
- **CHANGED** l3d deep10m search, ingest+index total s [relaxed]: ArcadeDB server 2352 vs best comparator sqlite_vec_dense 62.44 = 37.66x vs best; vs median 2.72 -> 1.95 (rank 13 of 13 -> 14 of 18); ArcadeDB values unchanged: yes; best comparator unchanged: yes; arms in this cell: embedded, embedded_int8, server, server_int8; comparators added: elasticsearch_dense, elasticsearch_dense_int8, falkordb_dense, ladybug_dense, neo4j_dense_int8.
  - Hypothesis (category): Category difference plus comparator-set dilution. The best comparators (sqlite-vec) are brute-force tables with no ANN graph build; ArcadeDB builds a graph index. Ratio against the best is unchanged. The ratio against the median fell only because slow-to-build tier-3 arms (Elasticsearch, FalkorDB, ladybug, Neo4j int8) joined. Server arms add HTTP batch overhead on top of the embedded build (class c in the 10-18 triage).
  - Test: Already covered by the embedded-vs-served build table of the 10-18 triage. A new probe is only worth it for the graph build rate itself (laptop A/B of build parallelism or batch size with tools/ab.py --noise).
- **CHANGED** l3d deep10m search, ingest+index vectors/s [relaxed]: ArcadeDB server 4248 vs best comparator sqlite_vec_dense 1.6e+05 = 37.66x vs best; vs median 2.72 -> 1.95 (rank 13 of 13 -> 14 of 18); ArcadeDB values unchanged: yes; best comparator unchanged: yes; arms in this cell: embedded, embedded_int8, server, server_int8; comparators added: elasticsearch_dense, elasticsearch_dense_int8, falkordb_dense, ladybug_dense, neo4j_dense_int8.
  - Hypothesis (category): Category difference plus comparator-set dilution. The best comparators (sqlite-vec) are brute-force tables with no ANN graph build; ArcadeDB builds a graph index. Ratio against the best is unchanged. The ratio against the median fell only because slow-to-build tier-3 arms (Elasticsearch, FalkorDB, ladybug, Neo4j int8) joined. Server arms add HTTP batch overhead on top of the embedded build (class c in the 10-18 triage).
  - Test: Already covered by the embedded-vs-served build table of the 10-18 triage. A new probe is only worth it for the graph build rate itself (laptop A/B of build parallelism or batch size with tools/ab.py --noise).
- **CHANGED** l3d small search, ingest s [relaxed]: ArcadeDB server 47.54 vs best comparator lancedb_dense 0.9 = 52.82x vs best; vs median 3.43 -> 2.27 (rank 9 of 10 -> 13 of 15); ArcadeDB values unchanged: yes; best comparator unchanged: yes; arms in this cell: server, server_int8; comparators added: falkordb_dense, ladybug_dense, lancedb_dense_fp32, mongodb_dense_int8, neo4j_dense_int8.
  - Hypothesis (harness): Harness or topology: the served arm loads through HTTP batches while the best comparator (embedded columnar LanceDB) appends in process. Unchanged ArcadeDB value; ratio against the median moved only because new slow arms joined.
  - Test: Laptop A/B of the served ingest batch size and endpoint (tools/ab.py --noise); the embedded arm shows what the engine costs without the transport.
- **CHANGED** l3d small search, ingest+index total s [relaxed]: ArcadeDB server 145.9 vs best comparator sqlite_vec_dense_int8 6.75 = 21.61x vs best; vs median 2.49 -> 1.71 (rank 13 of 14 -> 15 of 21); ArcadeDB values unchanged: yes; best comparator unchanged: yes; arms in this cell: embedded, embedded_int8, server, server_int8; comparators added: elasticsearch_dense, elasticsearch_dense_int8, falkordb_dense, ladybug_dense, lancedb_dense_fp32, mongodb_dense_int8, neo4j_dense_int8.
  - Hypothesis (category): Category difference plus comparator-set dilution. The best comparators (sqlite-vec) are brute-force tables with no ANN graph build; ArcadeDB builds a graph index. Ratio against the best is unchanged. The ratio against the median fell only because slow-to-build tier-3 arms (Elasticsearch, FalkorDB, ladybug, Neo4j int8) joined. Server arms add HTTP batch overhead on top of the embedded build (class c in the 10-18 triage).
  - Test: Already covered by the embedded-vs-served build table of the 10-18 triage. A new probe is only worth it for the graph build rate itself (laptop A/B of build parallelism or batch size with tools/ab.py --noise).
- **CHANGED** l3d small search, ingest+index vectors/s [relaxed]: ArcadeDB server 6855 vs best comparator sqlite_vec_dense_int8 1.482e+05 = 21.63x vs best; vs median 2.49 -> 1.72 (rank 13 of 14 -> 15 of 21); ArcadeDB values unchanged: yes; best comparator unchanged: yes; arms in this cell: embedded, embedded_int8, server, server_int8; comparators added: elasticsearch_dense, elasticsearch_dense_int8, falkordb_dense, ladybug_dense, lancedb_dense_fp32, mongodb_dense_int8, neo4j_dense_int8.
  - Hypothesis (category): Category difference plus comparator-set dilution. The best comparators (sqlite-vec) are brute-force tables with no ANN graph build; ArcadeDB builds a graph index. Ratio against the best is unchanged. The ratio against the median fell only because slow-to-build tier-3 arms (Elasticsearch, FalkorDB, ladybug, Neo4j int8) joined. Server arms add HTTP batch overhead on top of the embedded build (class c in the 10-18 triage).
  - Test: Already covered by the embedded-vs-served build table of the 10-18 triage. A new probe is only worth it for the graph build rate itself (laptop A/B of build parallelism or batch size with tools/ab.py --noise).

## GONE cells

- **GONE** e2 e2 atomicity, index s [relaxed]: ArcadeDB e2_server 3.23 vs best comparator mongodb_e2 0.32 = 10.09x vs best; vs median 1.77 -> 1.24 (rank 5 of 6 -> 6 of 9); ArcadeDB values unchanged: yes; best comparator unchanged: yes; arms in this cell: e2_server; comparators added: duckdb_e2, ladybug_e2, memgraph_e2.
- **GONE** e2 e2_500k atomicity, index s [relaxed]: ArcadeDB e2 46.91 vs best comparator mongodb_e2 1.27 = 36.94x vs best; vs median 2.91 -> 0.97 (rank 5 of 6 -> 5 of 9); ArcadeDB values unchanged: yes; best comparator unchanged: yes; arms in this cell: e2; comparators added: duckdb_e2, ladybug_e2, memgraph_e2.
- **GONE** e2 e2_500k hybrid, index s [relaxed]: ArcadeDB e2 47.68 vs best comparator mongodb_e2 1.28 = 37.25x vs best; vs median 2.99 -> 1.03 (rank 5 of 6 -> 6 of 9); ArcadeDB values unchanged: yes; best comparator unchanged: yes; arms in this cell: e2; comparators added: duckdb_e2, ladybug_e2, memgraph_e2.

## Evidence: query tail shape, dense deep10m (computed from the rows)

| arm | p50 ms | p99 ms | p99 / p50 | recall@10 |
|---|---|---|---|---|
| sqlite_vec_dense | 923.7 | 939.2 | 1.02 | 1 |
| sqlite_vec_dense_int8 | 736 | 748.8 | 1.02 | 0.92 |
| milvus_dense | 1.558 | 1.815 | 1.16 | 0.9774 |
| milvus_dense_int8 | 1.617 | 1.903 | 1.18 | 0.9554 |
| lancedb_dense | 1.955 | 2.376 | 1.22 | 0.9378 |
| pgvector_dense | 2.976 | 3.912 | 1.31 | 0.9537 |
| ladybug_dense | 98.93 | 133.1 | 1.35 | 0.9391 |
| neo4j_dense | 958.9 | 1331 | 1.39 | 0.9728 |
| arangodb_dense | 6.879 | 9.961 | 1.45 | 0.9459 |
| qdrant_dense | 0.912 | 1.379 | 1.51 | 0.9804 |
| qdrant_dense_int8 | 0.856 | 1.325 | 1.55 | 0.9801 |
| falkordb_dense | 0.893 | 1.627 | 1.82 | 0.9329 |
| arcadedb_dense_server_int8 | 3.191 | 6.01 | 1.88 | 0.9432 |
| elasticsearch_dense_int8 | 3.646 | 7.284 | 2.00 | 0.8932 |
| neo4j_dense_int8 | 8.1 | 16.4 | 2.02 | 0.9563 |
| arcadedb_dense_embedded_int8 | 2.475 | 5.17 | 2.09 | 0.9427 |
| elasticsearch_dense | 3.411 | 8.139 | 2.39 | 0.9161 |
| duckdb_vss_dense | 2.63 | 8.306 | 3.16 | 0.9329 |
| arcadedb_dense_server | 4.317 | 16.16 | 3.74 | 0.9515 |
| mongodb_dense | 12.51 | 46.95 | 3.75 | 0.9455 |
| arcadedb_dense_embedded | 3.668 | 16.93 | 4.62 | 0.9522 |

## All gap cells now (SAME unchanged ones included)

| status | lane scale workload | column | arms in gap | best ArcadeDB arm vs best comparator | ratio vs best | vs median old -> new |
|---|---|---|---|---|---|---|
| NEW | l3d deep10m search relaxed | cold p99 ms | embedded | embedded 16.93 vs qdrant_dense_int8 1.325 | 12.78 | 2.77 -> 2.08 |
| CHANGED | l3d deep10m search relaxed | ingest+index total s | server, server_int8 | server 2352 vs sqlite_vec_dense 62.44 | 37.66 | 2.72 -> 1.95 |
| CHANGED | l3d deep10m search relaxed | ingest+index vectors/s | server, server_int8 | server 4248 vs sqlite_vec_dense 1.6e+05 | 37.66 | 2.72 -> 1.95 |
| CHANGED | l3d small search relaxed | ingest s | server, server_int8 | server 47.54 vs lancedb_dense 0.9 | 52.82 | 3.43 -> 2.27 |
| CHANGED | l3d small search relaxed | ingest+index total s | server, server_int8 | server 145.9 vs sqlite_vec_dense_int8 6.75 | 21.61 | 2.49 -> 1.71 |
| CHANGED | l3d small search relaxed | ingest+index vectors/s | server, server_int8 | server 6855 vs sqlite_vec_dense_int8 1.482e+05 | 21.63 | 2.49 -> 1.72 |
| GONE | e2 e2 atomicity relaxed | index s | (none) | e2_server 3.23 vs mongodb_e2 0.32 | 10.09 | 1.77 -> 1.24 |
| GONE | e2 e2_500k atomicity relaxed | index s | (none) | e2 46.91 vs mongodb_e2 1.27 | 36.94 | 2.91 -> 0.97 |
| GONE | e2 e2_500k hybrid relaxed | index s | (none) | e2 47.68 vs mongodb_e2 1.28 | 37.25 | 2.99 -> 1.03 |
| SAME | l1tpc tpch1 oltp relaxed | cold first query ms | embedded, server | server 45.81 vs sqlite 0.1129 | 405.78 | 11.67 -> 11.67 |
| SAME | l1tpc tpch10 oltp relaxed | cold first query ms | embedded, imgdefaults_server, server | server 40.66 vs postgres 1.987 | 20.47 | 12.01 -> 12.01 |
| SAME | l1tpc tpch10 oltp relaxed | index s | imgdefaults_server | imgdefaults_server 82.66 vs postgres 12.21 | 6.77 | 2.09 -> 2.09 |
| SAME | l1tpc tpch10 oltp relaxed | ingest documents/s | imgdefaults_server, server | server 6.553e+04 vs duckdb 4.372e+05 | 6.67 | 2.26 -> 2.26 |
| SAME | l1tpc tpch10 oltp relaxed | ingest s | imgdefaults_server, server | server 886.5 vs duckdb 141.8 | 6.25 | 1.99 -> 1.99 |
| SAME | l1tpc tpch10 oltp relaxed | ingest total s | imgdefaults_server, server | server 946 vs duckdb 141.8 | 6.67 | 1.96 -> 1.96 |
| SAME | l2 sf1 oltp relaxed | cold first query ms | embedded, server | embedded 104.7 vs surrealdb_graph 0.2892 | 361.89 | 98.63 -> 98.63 |
| SAME | l2 sf1 oltp relaxed | warm 3-hop filtered p50 ms | embedded, server | server 168.9 vs ladybug_graph 40 | 4.22 | 2.73 -> 2.73 |
| SAME | l2 sf10 oltp relaxed | cold first query ms | embedded, server | embedded 97.59 vs surrealdb_graph 0.3485 | 280.02 | 64.02 -> 64.02 |
| SAME | l2 sf10 oltp relaxed | warm 3-hop filtered p50 ms | embedded, server | server 685.6 vs ladybug_graph 133.8 | 5.12 | 2.30 -> 2.30 |
| SAME | l2 sf10 oltp relaxed | warm point p50 ms | server | server 0.176 vs surrealdb_graph 0.07 | 2.51 | 1.64 -> 1.64 |
| SAME | l2 sf1full olap relaxed | LSQB Q5 p50 ms | embedded_nogav, server_nogav | server_nogav 1.791e+04 vs ladybug_graph 287.2 | 62.35 | 3.14 -> 3.14 |
| SAME | l2 sf1full olap relaxed | average friend age p50 ms | embedded_nogav, server_nogav | embedded_nogav 231 vs ladybug_graph 8.12 | 28.45 | 2.30 -> 2.30 |
| SAME | l2 sf1full olap relaxed | cold first query ms | embedded_nogav, server_nogav | embedded_nogav 308.9 vs duckpgq_graph 7.84 | 39.40 | 3.92 -> 3.92 |
| SAME | l2 sf1full olap relaxed | degree distribution p50 ms | embedded_nogav, server_nogav | server_nogav 157 vs ladybug_graph 5.95 | 26.38 | 3.58 -> 3.58 |
| SAME | l2 sf1full olap relaxed | friends in same city p50 ms | embedded_nogav, server_nogav | server_nogav 226.9 vs duckpgq_graph 5.23 | 43.38 | 3.05 -> 3.05 |
| SAME | l2 sf1full olap relaxed | most friends p50 ms | embedded_nogav, server_nogav | server_nogav 135.2 vs ladybug_graph 3.69 | 36.63 | 2.70 -> 2.70 |
| SAME | l2 sf1full olap relaxed | triangle count p50 ms | embedded, embedded_nogav, server, server_nogav | server 1.569e+04 vs duckpgq_graph 296.8 | 52.87 | 3.01 -> 3.01 |
| SAME | l3d deep10m search relaxed | index s | embedded, embedded_int8, server, server_int8 | server 1380 vs lancedb_dense 286.8 | 4.81 | 1.77 -> 1.50 |
| SAME | l3d deep10m search relaxed | ingest s | server, server_int8 | server 975.8 vs lancedb_dense 6.55 | 148.98 | 5.27 -> 4.27 |
| SAME | l3s medium search relaxed | p99 ms | embedded_fp32 | embedded_fp32 144.1 vs pgvector_sparse 9.047 | 15.93 | 3.12 -> 3.12 |
| SAME | l3s tiny search relaxed | p99 ms | embedded, embedded_fp32, server, server_fp32 | embedded_fp32 12.09 vs qdrant_sparse 0.866 | 13.96 | 5.24 -> 5.24 |
| SAME | l4 ts100 ingest relaxed | cold first query ms | ts_doc, ts_doc_server, ts_native, ts_native_server | ts_doc_server 33.59 vs sqlite 0.3344 | 100.44 | 6.79 -> 6.79 |
| SAME | l4 ts100 ingest relaxed | high-usage p50 ms | ts_native | ts_native 563.4 vs questdb 8.405 | 67.03 | 6.75 -> 6.75 |
| SAME | l4 ts100 ingest relaxed | ingest points/s | ts_doc_server | ts_doc_server 6.776e+04 vs duckdb 1.851e+06 | 27.31 | 4.74 -> 4.74 |
| SAME | l4 ts100 ingest relaxed | ingest s | ts_doc_server | ts_doc_server 38.22 vs duckdb 1.1 | 34.75 | 4.07 -> 4.07 |
| SAME | l4 ts100 ingest relaxed | ingest total s | ts_doc_server | ts_doc_server 38.25 vs duckdb 1.4 | 27.32 | 3.83 -> 3.83 |
| SAME | l4 ts100 ingest relaxed | newest reading p99 ms | ts_native | ts_native 4.359 vs sqlite 0.0465 | 93.74 | 1.64 -> 1.64 |
| SAME | l4 ts1000 ingest relaxed | cold first query ms | ts_doc_server, ts_native, ts_native_server | ts_doc_server 33.43 vs sqlite 0.4226 | 79.10 | 6.52 -> 6.52 |
| SAME | l4 ts1000 ingest relaxed | high-usage p50 ms | ts_native | ts_native 7118 vs questdb 104.1 | 68.39 | 7.54 -> 7.54 |
| SAME | l4 ts1000 ingest relaxed | ingest points/s | ts_doc_server | ts_doc_server 5.04e+04 vs duckdb 1.957e+06 | 38.84 | 8.00 -> 8.00 |
| SAME | l4 ts1000 ingest relaxed | ingest s | ts_doc_server | ts_doc_server 514.2 vs duckdb 9.91 | 51.89 | 10.55 -> 10.55 |
| SAME | l4 ts1000 ingest relaxed | ingest total s | ts_doc_server | ts_doc_server 514.3 vs duckdb 13.24 | 38.84 | 8.00 -> 8.00 |
| SAME | l4 ts1000 ingest relaxed | newest reading p50 ms | ts_doc_server | ts_doc_server 1.562 vs sqlite 0.0172 | 90.84 | 2.17 -> 2.17 |
| SAME | l4 ts1000 ingest relaxed | newest reading p99 ms | ts_native, ts_native_server | ts_native_server 4.447 vs sqlite 0.0461 | 96.46 | 1.66 -> 1.66 |

## Not done

- Nothing was run on mini or the laptop beyond this analysis; the hypotheses are untested.
- The failed tier-3 arms are not in any cell; when they succeed the median shifts again, so redo this triage when qP28-qP31 are finished.
- n=3 medians carry no rank test; a ratio near 1.5 is a place to look, not a finding.

## Files

`triage.py` (copy, OUTDIR argument), `diff_gaps.py`, `build_summary.py`, `hypotheses.json`, `rows-20261021.jsonl`, `base/` (old rows and their cells), `cells.tsv`, `gaps.tsv`, `diff.json`.
