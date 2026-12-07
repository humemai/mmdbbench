# Gap triage 2026-10-13: ArcadeDB 26.10.1 against the other engines of the SAME rows file

READ-ONLY analysis of a scratch copy of mini's `runs_page_d36b4ca3a.jsonl` (the new instrument: ArcadeDB 26.10.1 official and every comparator on the same protocol, reps 1 to 3). Nothing was run on mini. The October comparator rows of the 2026-10-10 triage are not used: they were measured under the older protocol. Every number below is written by `build_summary.py` from `triage.py`'s output; the class and evidence texts are in `classes.json` and carry no measured numbers.

## Method

1. Rows: rc 0, instrument 2026-10, reps 1 to 3, the latest row per lane, scale, workload, backend, rep and durability class. The graph lane's BENCH_GAV=0 rows are their own arm (`_nogav`, the ablation; the arm with the view is the published one). `postgres_tuned` and the no-compact sparse arm are off-page and dropped.
2. Cell: lane, scale, workload, durability class, column. Write columns are compared strict with strict and relaxed with relaxed; every other column in the relaxed class only. The graph lane also matches `knows_direction`. The column list is the 2026-10-10 triage's (`export_web.OCT_TABLE_METRICS`), plus the warm second-pass columns of the graph and TPC lanes.
3. A comparator needs 3 reps to count. Ratios are oriented so that above 1 ArcadeDB is worse: latency and time are ArcadeDB over the comparator, rate columns the comparator over ArcadeDB. Medians over reps on both sides. Each ArcadeDB arm (embedded, server, precision, nogav) is its own row and is ranked among the comparators only.
4. TOP GAP: ratio against the MEDIAN comparator at least 1.5 and a rank in the bottom third (rank above N minus floor(N/3), N = comparators + 1), ArcadeDB arm at 3 reps.
5. Classes: (a) tracked or fixed on main af98f36528, (b) harness or configuration cause, (c) category difference, (d) unexplained. A (d) is reproduced in docker on the newest main jars (below).

## At a glance

- Rows kept: 570 of 629 in the file. Arm-cells compared: 356 (e2 56, l1tpc 108, l2 128, l3d 64). Of them 328 are the published arms (not the nogav ablation).
- Top gaps: 53 arm-cells, 39 of them on the published arms, in 8 families.
- By class (arm-cells): b 12, c 35, d 6.
- No comparator row yet (tier 2 still running on mini), so no cell: e4 3 ArcadeDB rows, l3s 45 ArcadeDB rows, l4 22 ArcadeDB rows.
- Headline columns of the published arms, worst vs median first: l3d small sear server: 1.40x (rank 8 of 14); e2 e2_500k atom e2_server: 1.19x (rank 5 of 7); l3d small sear server_int8: 1.09x (rank 8 of 14); l3d small sear embedded: 1.08x (rank 8 of 14); l2 sf1 oltp server: 1.05x (rank 5 of 9); l2 sf10 oltp server: 1.00x (rank 5 of 9); e2 e2_500k atom e2: 0.98x (rank 4 of 7); l1tpc tpch1 oltp server: 0.86x (rank 4 of 8).

## Top gaps by family

Columns: ArcadeDB median over reps, ratio against the best comparator, against the best comparator of the same topology, against the median comparator, and rank.

### c: cold first query (the first Cypher or SQL statement after open)

Declared cold column (DECISIONS #89): the first statement of a fresh JVM, which pays class loading and the JIT. Neo4j, the only other JVM engine here, is the next slowest. The probe `hunt/src/Cold.java` (table below) shows the first statement costs the same in SQL and in openCypher, the second language's first call still pays a large part of that, and later statements cost well under a millisecond: it is JVM start-up of the query stack, not a cost of one language or one plan. No filing.

| lane scale workload class | column | arm | ArcadeDB median | best comparator | vs best | vs peer topology | vs median | rank | cmp censored reps |
|---|---|---|---|---|---|---|---|---|---|
| l2 sf10 oltp relaxed | cold first query ms | server | 174.8 | surrealdb_graph | 501.63 | 274.74 | 114.68 | 9 of 9 | 0 |
| l2 sf1 oltp relaxed | cold first query ms | server | 114.8 | surrealdb_graph | 397.04 | 220.01 | 108.21 | 9 of 9 | 0 |
| l2 sf1 oltp relaxed | cold first query ms | embedded | 104.7 | surrealdb_graph | 361.89 | 361.89 | 98.63 | 9 of 9 | 0 |
| l2 sf10 oltp relaxed | cold first query ms | embedded | 97.59 | surrealdb_graph | 280.02 | 280.02 | 64.02 | 9 of 9 | 0 |
| l1tpc tpch1 oltp relaxed | cold first query ms | embedded | 137.5 | sqlite | 1217.74 | 1217.74 | 35.03 | 8 of 8 | 0 |
| l1tpc tpch10 oltp relaxed | cold first query ms | embedded | 93.23 | postgres | 46.92 | 23.81 | 27.55 | 7 of 7 | 0 |
| l1tpc tpch10 oltp relaxed | cold first query ms | server | 40.66 | postgres | 20.47 | 20.47 | 12.01 | 7 of 7 | 0 |
| l1tpc tpch1 oltp relaxed | cold first query ms | server | 45.81 | sqlite | 405.78 | 24.62 | 11.67 | 8 of 8 | 0 |
| l2 sf1full olap relaxed | cold first query ms | server_nogav | 409.1 | duckpgq_graph | 52.19 | 5.19 | 5.19 | 5 of 6 | 0 |
| l2 sf1full olap relaxed | cold first query ms | embedded_nogav | 308.9 | duckpgq_graph | 39.40 | 39.40 | 3.92 | 5 of 6 | 0 |

### b: graph analytics, arm without the Graph Analytical View (BENCH_GAV=0)

The ablation arm that stays on the table as the like-for-like row (DECISIONS #154 item 3); the arm with the view is the published result and is not in this family. The plain-chain filter placement of #9203 is on main (measured below for the triangle query).

| lane scale workload class | column | arm | ArcadeDB median | best comparator | vs best | vs peer topology | vs median | rank | cmp censored reps |
|---|---|---|---|---|---|---|---|---|---|
| l2 sf1full olap relaxed | triangle count p50 ms | embedded_nogav | 1.781e+05 | duckpgq_graph | 599.95 | 599.95 | 34.17 | 6 of 6 | 9 |
| l2 sf1full olap relaxed | triangle count p50 ms | server_nogav | 1.767e+05 | duckpgq_graph | 595.34 | 33.91 | 33.91 | 6 of 6 | 9 |
| l2 sf1full olap relaxed | degree distribution p50 ms | embedded_nogav | 162.1 | ladybug_graph | 27.25 | 27.25 | 3.70 | 5 of 6 | 0 |
| l2 sf1full olap relaxed | degree distribution p50 ms | server_nogav | 157 | ladybug_graph | 26.38 | 3.58 | 3.58 | 5 of 6 | 0 |
| l2 sf1full olap relaxed | LSQB Q5 p50 ms | embedded_nogav | 1.794e+04 | ladybug_graph | 62.47 | 62.47 | 3.14 | 5 of 6 | 12 |
| l2 sf1full olap relaxed | LSQB Q5 p50 ms | server_nogav | 1.791e+04 | ladybug_graph | 62.35 | 3.92 | 3.14 | 5 of 6 | 12 |
| l2 sf1full olap relaxed | friends in same city p50 ms | embedded_nogav | 229.3 | duckpgq_graph | 43.85 | 43.85 | 3.09 | 5 of 6 | 3 |
| l2 sf1full olap relaxed | friends in same city p50 ms | server_nogav | 226.9 | duckpgq_graph | 43.38 | 3.05 | 3.05 | 5 of 6 | 3 |
| l2 sf1full olap relaxed | most friends p50 ms | embedded_nogav | 140.2 | ladybug_graph | 38.01 | 38.01 | 2.81 | 5 of 6 | 0 |
| l2 sf1full olap relaxed | most friends p50 ms | server_nogav | 135.2 | ladybug_graph | 36.63 | 2.70 | 2.70 | 5 of 6 | 0 |
| l2 sf1full olap relaxed | average friend age p50 ms | server_nogav | 231.3 | ladybug_graph | 28.48 | 2.30 | 2.30 | 5 of 6 | 3 |
| l2 sf1full olap relaxed | average friend age p50 ms | embedded_nogav | 231 | ladybug_graph | 28.45 | 28.45 | 2.30 | 5 of 6 | 3 |

### c: dense vectors, ingest and ingest+index

The best comparators at 10M build no ANN index (sqlite-vec is brute force) or write files (LanceDB); the 1M table has the ANN builders as peers (rank and median columns). The served arm sends vectors as SQL text over HTTP (DECISIONS #116); index build cost is #9233 (fixed by #9270).

| lane scale workload class | column | arm | ArcadeDB median | best comparator | vs best | vs peer topology | vs median | rank | cmp censored reps |
|---|---|---|---|---|---|---|---|---|---|
| l3d deep10m search relaxed | ingest+index vectors/s | server_int8 | 4228 | sqlite_vec_dense | 37.84 | - | 22.94 | 3 of 3 | 0 |
| l3d deep10m search relaxed | ingest+index vectors/s | server | 4248 | sqlite_vec_dense | 37.66 | - | 22.83 | 3 of 3 | 0 |
| l3d deep10m search relaxed | ingest+index vectors/s | embedded | 6609 | sqlite_vec_dense | 24.21 | 24.21 | 14.68 | 3 of 3 | 0 |
| l3d deep10m search relaxed | ingest+index vectors/s | embedded_int8 | 6634 | sqlite_vec_dense | 24.12 | 24.12 | 14.62 | 3 of 3 | 0 |
| l3d deep10m search relaxed | ingest+index total s | server_int8 | 2363 | sqlite_vec_dense | 37.84 | - | 13.26 | 3 of 3 | 0 |
| l3d deep10m search relaxed | ingest+index total s | server | 2352 | sqlite_vec_dense | 37.66 | - | 13.20 | 3 of 3 | 0 |
| l3d deep10m search relaxed | ingest+index total s | embedded | 1511 | sqlite_vec_dense | 24.21 | 24.21 | 8.48 | 3 of 3 | 0 |
| l3d deep10m search relaxed | ingest+index total s | embedded_int8 | 1506 | sqlite_vec_dense | 24.12 | 24.12 | 8.45 | 3 of 3 | 0 |
| l3d small search relaxed | ingest s | server_int8 | 47.95 | lancedb_dense | 53.28 | 22.41 | 3.46 | 9 of 10 | 0 |
| l3d small search relaxed | ingest s | server | 47.54 | lancedb_dense | 52.82 | 22.21 | 3.43 | 9 of 10 | 0 |
| l3d small search relaxed | ingest+index total s | server_int8 | 146.8 | sqlite_vec_dense_int8 | 21.75 | 4.59 | 2.50 | 13 of 14 | 0 |
| l3d small search relaxed | ingest+index vectors/s | server_int8 | 6812 | sqlite_vec_dense_int8 | 21.76 | 4.59 | 2.50 | 13 of 14 | 0 |
| l3d small search relaxed | ingest+index total s | server | 145.9 | sqlite_vec_dense_int8 | 21.61 | 4.56 | 2.49 | 13 of 14 | 0 |
| l3d small search relaxed | ingest+index vectors/s | server | 6855 | sqlite_vec_dense_int8 | 21.63 | 4.56 | 2.49 | 13 of 14 | 0 |
| l3d small search relaxed | ingest+index total s | embedded_int8 | 111.1 | sqlite_vec_dense_int8 | 16.46 | 16.46 | 1.89 | 11 of 14 | 0 |
| l3d small search relaxed | ingest+index vectors/s | embedded_int8 | 9001 | sqlite_vec_dense_int8 | 16.47 | 16.47 | 1.89 | 11 of 14 | 0 |
| l3d small search relaxed | ingest+index total s | embedded | 109 | sqlite_vec_dense_int8 | 16.15 | 16.15 | 1.86 | 11 of 14 | 0 |
| l3d small search relaxed | ingest+index vectors/s | embedded | 9172 | sqlite_vec_dense_int8 | 16.16 | 16.16 | 1.86 | 11 of 14 | 0 |

### d: graph analytics, triangle count with the view

Reproduced and located on main af98f36528: the filter of a triangle with ordered ids stays above a closing GAVExpandInto, so every wedge reaches it; #9203's placement skips GAV chains and this chain is never fused. Filed with a fix, see `findings/` (issue and PR numbers in the Findings section below).

| lane scale workload class | column | arm | ArcadeDB median | best comparator | vs best | vs peer topology | vs median | rank | cmp censored reps |
|---|---|---|---|---|---|---|---|---|---|
| l2 sf1full olap relaxed | triangle count p50 ms | embedded | 1.6e+04 | duckpgq_graph | 53.92 | 53.92 | 3.07 | 5 of 6 | 9 |
| l2 sf1full olap relaxed | triangle count p50 ms | server | 1.569e+04 | duckpgq_graph | 52.87 | 3.01 | 3.01 | 5 of 6 | 9 |

### c: cross-model, index s

The split between ingest and index is not the same thing on every engine: MongoDB's vector index is maintained by mongot asynchronously (docstring of MongoE2 in e2_hybrid.py) and the composed arm's index call returns before the index is built. The ingest+index total in the evidence table below is the comparable figure.

| lane scale workload class | column | arm | ArcadeDB median | best comparator | vs best | vs peer topology | vs median | rank | cmp censored reps |
|---|---|---|---|---|---|---|---|---|---|
| e2 e2_500k hybrid relaxed | index s | e2 | 47.68 | mongodb_e2 | 37.25 | - | 2.99 | 5 of 6 | 0 |
| e2 e2_500k atomicity relaxed | index s | e2 | 46.91 | mongodb_e2 | 36.94 | - | 2.91 | 5 of 6 | 0 |
| e2 e2 atomicity relaxed | index s | e2_server | 3.23 | mongodb_e2 | 10.09 | 10.09 | 1.77 | 5 of 6 | 0 |

### d: graph interactive, warm filtered 3-hop read

Same Cypher plan shape as the other engines (anchor seek, three expands, filter on the far end, DISTINCT count); previous hunts profiled it (repros/perf-3hop-undirected-20261008, repros/perf-hot-20261013): the cost is per path in the generic row pipeline, and the only idea left (DISTINCT before the filter) is bounded by the filter's share of the query (measured in the section 'Costs inside the plan' of repros/perf-3hop-undirected-20261008/SUMMARY.md). No located fix, not reproduced again here. A fresh JFR of the read on main (hunt/out/jfr-h3f-main) shows the same picture: the record load for the far end's age and the page lookups of each record read; replacing PageId's Objects.hash by plain arithmetic (the same hash value) gave no detectable difference in an ab.py pass (table below), so that share was sampling skid, as the earlier hunt found for LocalSchema.getTypeByBucketId.

| lane scale workload class | column | arm | ArcadeDB median | best comparator | vs best | vs peer topology | vs median | rank | cmp censored reps |
|---|---|---|---|---|---|---|---|---|---|
| l2 sf1 oltp relaxed | warm 3-hop filtered p50 ms | embedded | 170.3 | ladybug_graph | 4.26 | 4.26 | 2.76 | 5 of 6 | 3 |
| l2 sf1 oltp relaxed | warm 3-hop filtered p50 ms | server | 168.9 | ladybug_graph | 4.22 | 2.85 | 2.73 | 5 of 6 | 3 |
| l2 sf10 oltp relaxed | warm 3-hop filtered p50 ms | embedded | 739.7 | ladybug_graph | 5.53 | 5.53 | 2.48 | 5 of 6 | 0 |
| l2 sf10 oltp relaxed | warm 3-hop filtered p50 ms | server | 685.6 | ladybug_graph | 5.12 | 2.70 | 2.30 | 5 of 6 | 0 |

### c: documents ingest, served arm

The served arm loads over HTTP from the Python client (DECISIONS #116; repros/perf-docs-ingest-20261004); the embedded arm of the same cell is not a top gap (evidence table below).

| lane scale workload class | column | arm | ArcadeDB median | best comparator | vs best | vs peer topology | vs median | rank | cmp censored reps |
|---|---|---|---|---|---|---|---|---|---|
| l1tpc tpch10 oltp relaxed | ingest documents/s | server | 6.553e+04 | duckdb | 6.67 | 3.08 | 2.26 | 6 of 7 | 0 |
| l1tpc tpch10 oltp relaxed | ingest s | server | 886.5 | duckdb | 6.25 | 3.01 | 1.99 | 6 of 7 | 0 |
| l1tpc tpch10 oltp relaxed | ingest total s | server | 946 | duckdb | 6.67 | 3.08 | 1.96 | 6 of 7 | 0 |

### c: graph interactive, served warm point read

The served arm is an HTTP call per read against comparators on Bolt or an in-process call; repros/perf-served-point-20261008 and #9165.

| lane scale workload class | column | arm | ArcadeDB median | best comparator | vs best | vs peer topology | vs median | rank | cmp censored reps |
|---|---|---|---|---|---|---|---|---|---|
| l2 sf10 oltp relaxed | warm point p50 ms | server | 0.176 | surrealdb_graph | 2.51 | 2.07 | 1.64 | 7 of 9 | 0 |

## Evidence tables (computed from the rows)

### Cross-model build: the index timer is not the same thing on every engine (family e2 index s)

| engine | ingest s | index s | ingest+index s |
|---|---|---|---|
| composed_qdrant_neo4j | 45.31 | 1.78 | 47.01 |
| arangodb_e2 | 35.99 | 15.97 | 52.25 |
| mongodb_e2 | 56.28 | 1.28 | 57.62 |
| arcadedb_e2 | 13.06 | 47.68 | 60.74 |
| pg_age_e2 | 19.5 | 45.9 | 65.4 |
| arcadedb_e2_server | 26.91 | 45.5 | 72.56 |
| neo4j_e2 | 112.1 | 0 | 112.1 |
| surrealdb_e2_server | 132.7 | 1336 | 1470 |

### Dense 1M build, embedded against served (family dense ingest)

| arm | ingest s | index s | ingest+index s |
|---|---|---|---|
| sqlite_vec_dense_int8 | nan | nan | 6.75 |
| sqlite_vec_dense | nan | nan | 7.05 |
| lancedb_dense | 0.9 | 26.33 | 27.31 |
| qdrant_dense_int8 | nan | nan | 32 |
| qdrant_dense | nan | nan | 42.02 |
| duckdb_vss_dense | 2.77 | 54.74 | 57.8 |
| mongodb_dense | 17.83 | 40.93 | 58.64 |
| arangodb_dense | 24.68 | 38.29 | 63.11 |
| pgvector_dense | 2.14 | 76.3 | 78.65 |
| neo4j_dense | 30.84 | 61.06 | 91.85 |
| arcadedb_dense_embedded | 11.37 | 97.22 | 109 |
| arcadedb_dense_embedded_int8 | 11.67 | 99.21 | 111.1 |
| milvus_dense | 13.77 | 112.9 | 128.3 |
| milvus_dense_int8 | 13.85 | 116.9 | 132.2 |
| arcadedb_dense_server | 47.54 | 98.4 | 145.9 |
| arcadedb_dense_server_int8 | 47.95 | 99.02 | 146.8 |
| surrealdb_dense_server | 155.4 | 1640 | 1797 |

### Documents ingest at tpch10, embedded against served (family tpch ingest)

| arm | ingest documents/s | ingest total s |
|---|---|---|
| duckdb | 4.372e+05 | 141.8 |
| sqlite | 2.079e+05 | 298.1 |
| postgres_tuned | 2.058e+05 | 301.2 |
| postgres | 2.018e+05 | 307.1 |
| arcadedb_embedded | 1.853e+05 | 334.4 |
| mongodb | 9.4e+04 | 659.4 |
| arangodb_tpc | 8.283e+04 | 748.4 |
| arcadedb_server | 6.553e+04 | 946 |
| surrealdb_tpc_server | 1.86e+04 | 3332 |

### Cold first statement in a fresh JVM (hunt/Cold.java, 10k vertices, cores 10-11, one 1 GiB container per JVM; relative figures only)

| JDK | first statement | JVMs | open ms | first statement ms | second ms | 20th ms | classes loaded by the 20 statements | then the other language, first call ms |
|---|---|---|---|---|---|---|---|---|
| 25 | cypher | 8 | 198.8 | 384 | 1.16 | 0.16 | 2237 | 154.5 |
| 25 | sql | 8 | 195.3 | 373 | 0.46 | 0.205 | 2083 | 185.1 |

### Finding 1: triangle count over the view, repro and A/B (hunt/out)

| JDK | no view ms | with view ms | with view, no WHERE ms | with the change ms |
|---|---|---|---|---|
| 25 | 9994 | 6542 | 6649 | 2031 |
| 21 | 10707 | 6606 | 6701 | 2136 |

| A/B (tools/ab.py, B = the change) | clean pairs | B/A [95% interval] | verdict |
|---|---|---|---|
| h3f-pageid-jdk25 | 10 | 0.986 [0.943, 1.033] | no detectable difference |
| tri2-jdk21 | 9 | 0.324 [0.313, 0.337] | B better by 66 to 69 percent |
| tri2-jdk25 | 10 | 0.319 [0.311, 0.323] | B better by 68 to 69 percent |

## Findings

- [ArcadeData/arcadedb#9938](https://github.com/ArcadeData/arcadedb/issues/9938) with fix PR [#9939](https://github.com/ArcadeData/arcadedb/pull/9939) (branch perf/gav-hop-filter-placement on tae898/arcadedb): the WHERE of a triangle with ordered ids stays above a closing GAVExpandInto over a Graph Analytical View (tables above and `findings/`). Answers identical, a new test fails on the base and passes with the change, the opencypher and olap engine tests pass except two that fail the same way on the base.

## Not done

- Dense, sparse and time series tier 2 comparators were not in the file yet (sparse and time series have none): redo this triage after qP16, with the same `triage.py` on a fresh copy of the rows file.
- The warm filtered 3-hop read (family d above) was profiled again but has no located fix; the cold first statement was characterised, not reduced; served-arm gaps (HTTP against Bolt or in-process) are class c and were not hunted.
- Lifecycle and restart rows (qP27) are not in the file.
- The n=3 medians carry no rank test: a ratio near 1.5 is a place to look, not a finding.

## Files

`triage.py` (cells.tsv, cells.json, gaps.tsv), `classes.json`, `build_summary.py`, `hunt/` (Java repro, driver, A/B rounds and verdicts), `findings/` (drafts and filed bodies).
