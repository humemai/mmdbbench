### Groups, hours per repetition from the landed rows (cell time = build_s + oltp_total_s, a lower bound)

| Group | Arms (backend keys) | h per rep, all small cells | h per rep, cells that fit a compare lane (cap <= 12g) | largest mem cap | cells over 12g |
|---|---|---|---|---|---|
| pg: PostgreSQL 18.7 family (pgvector, AGE) | postgres, postgres_tuned, pgvector_dense, pgage_graph, pg_age_e2 | 1.358 | 1.239 | 32g | pgage_graph/sf1full (32g), postgres/tpch1 (16g), postgres_tuned/tpch1 (16g) |
| sdb: SurrealDB server v3.2.6 | surrealdb_tpc_server, surrealdb_graph_server, surrealdb_e2_server | 1.284 | 0.962 | 16g | surrealdb_tpc_server/tpch1 (16g) |
| redis: Redis 8.12.0 | redis_tpc, redis_dense | 0.727 | 0.015 | 16g | redis_tpc/tpch1 (16g) |
| arango: ArangoDB 3.12.14 | arangodb_tpc, arangodb_graph, arangodb_dense, arangodb_e2 | 0.709 | 0.507 | 32g | arangodb_graph/sf1full (32g), arangodb_tpc/tpch1 (16g) |
| mongo: MongoDB 9.0.8 with mongot 1.79.1 | mongodb, mongodb_graph, mongodb_dense, mongodb_e2 | 0.612 | 0.469 | 32g | mongodb/tpch1 (16g), mongodb_graph/sf1full (32g) |
| neo4jq: Neo4j 2026.10.2 and Qdrant v1.20.2 | neo4j_graph, qdrant_dense, composed_qdrant_neo4j | 0.304 | 0.228 | 32g | neo4j_graph/sf1full (32g) |
| ladybug: LadybugDB 0.22.3 | ladybug_graph, ladybug_dense, ladybug_e2, composed_embedded_sqlite_lance_ladybug | 0.179 | 0.098 | 32g | ladybug_dense/small (16g), ladybug_graph/sf1full (32g) |
| crate: CrateDB 6.4.7 | cratedb_tpc | 0.155 | 0.000 | 16g | cratedb_tpc/tpch1 (16g) |
| duckdb: DuckDB 2.0.1 | duckdb, duckdb_vss_dense, duckpgq_graph, duckdb_e2 | 0.065 | 0.002 | 32g | duckdb/tpch1 (16g), duckdb_vss_dense/small (16g), duckpgq_graph/sf1full (32g) |
| total | | 5.392 (x3 reps = 16.18) | 3.521 (x3 reps = 10.56) | | |

Cross-check: the moved groups sum to 16.18 h over three reps (PR 178 and the audit say 16.2 h); the kept arms (memgraph, sqlite, sqlite-vec, SurrealDB embedded) sum to 6.83 h over three reps (the PR says 6.8 h not rerun).

### Cells, one line each (hours per rep)

| Group | backend | lane | scale | h per rep | mem cap | fits compare lane |
|---|---|---|---|---|---|---|
| pg | pg_age_e2 | e2 | e2 | 0.007 | 12g | yes |
| pg | pgage_graph | l2 | sf1 | 1.205 | 8g | yes |
| pg | pgage_graph | l2 | sf1full | 0.026 | 32g | no |
| pg | pgvector_dense | l3d | small | 0.026 | 8g | yes |
| pg | postgres | l1tpc | tpch1 | 0.047 | 16g | no |
| pg | postgres_tuned | l1tpc | tpch1 | 0.046 | 16g | no |
| sdb | surrealdb_e2_server | e2 | e2 | 0.136 | 12g | yes |
| sdb | surrealdb_graph_server | l2 | sf1 | 0.826 | 8g | yes |
| sdb | surrealdb_tpc_server | l1tpc | tpch1 | 0.321 | 16g | no |
| redis | redis_dense | l3d | small | 0.015 | 8g | yes |
| redis | redis_tpc | l1tpc | tpch1 | 0.712 | 16g | no |
| arango | arangodb_dense | l3d | small | 0.027 | 8g | yes |
| arango | arangodb_e2 | e2 | e2 | 0.017 | 12g | yes |
| arango | arangodb_graph | l2 | sf1 | 0.463 | 8g | yes |
| arango | arangodb_graph | l2 | sf1full | 0.094 | 32g | no |
| arango | arangodb_tpc | l1tpc | tpch1 | 0.108 | 16g | no |
| mongo | mongodb | l1tpc | tpch1 | 0.093 | 16g | no |
| mongo | mongodb_dense | l3d | small | 0.025 | 8g | yes |
| mongo | mongodb_e2 | e2 | e2 | 0.024 | 12g | yes |
| mongo | mongodb_graph | l2 | sf1 | 0.420 | 8g | yes |
| mongo | mongodb_graph | l2 | sf1full | 0.050 | 32g | no |
| neo4jq | composed_qdrant_neo4j | e2 | e2 | 0.008 | 12g | yes |
| neo4jq | neo4j_graph | l2 | sf1 | 0.204 | 8g | yes |
| neo4jq | neo4j_graph | l2 | sf1full | 0.076 | 32g | no |
| neo4jq | qdrant_dense | l3d | small | 0.016 | 8g | yes |
| ladybug | composed_embedded_sqlite_lance_ladybug | e2 | e2 | 0.005 | 12g | yes |
| ladybug | ladybug_dense | l3d | small | 0.064 | 16g | no |
| ladybug | ladybug_e2 | e2 | e2 | 0.009 | 12g | yes |
| ladybug | ladybug_graph | l2 | sf1 | 0.084 | 8g | yes |
| ladybug | ladybug_graph | l2 | sf1full | 0.017 | 32g | no |
| crate | cratedb_tpc | l1tpc | tpch1 | 0.155 | 16g | no |
| duckdb | duckdb | l1tpc | tpch1 | 0.021 | 16g | no |
| duckdb | duckdb_e2 | e2 | e2 | 0.002 | 12g | yes |
| duckdb | duckdb_vss_dense | l3d | small | 0.020 | 16g | no |
| duckdb | duckpgq_graph | l2 | sf1full | 0.021 | 32g | no |

### The seeded order (seed 20261125 for phase S, 20261126 for phase P; Python `random.Random(seed).shuffle` of the group list, then three rows of a cyclic Latin square)

Seeded permutation, phase S: ladybug, crate, redis, duckdb, sdb, mongo, arango, neo4jq, pg.  Phase P: ladybug, redis, sdb, neo4jq, mongo, pg, arango, duckdb.

| Round (rep) | Phase S order (positions 1 to 9) | Phase P order |
|---|---|---|
| 1 | ladybug > crate > redis > duckdb > sdb > mongo > arango > neo4jq > pg | ladybug > redis > sdb > neo4jq > mongo > pg > arango > duckdb |
| 2 | arango > neo4jq > pg > ladybug > crate > redis > duckdb > sdb > mongo | pg > arango > duckdb > ladybug > redis > sdb > neo4jq > mongo |
| 3 | duckdb > sdb > mongo > arango > neo4jq > pg > ladybug > crate > redis | sdb > neo4jq > mongo > pg > arango > duckdb > ladybug > redis |

Position of each group in the three rounds, phase S (first and last of a round are never the same group twice):

| Group | round 1 | round 2 | round 3 |
|---|---|---|---|
| pg | 9 | 3 | 6 |
| sdb | 5 | 8 | 2 |
| redis | 3 | 6 | 9 |
| arango | 7 | 1 | 4 |
| mongo | 6 | 9 | 3 |
| neo4jq | 8 | 2 | 5 |
| ladybug | 1 | 4 | 7 |
| crate | 2 | 5 | 8 |
| duckdb | 4 | 7 | 1 |

### Hours and wall clock

| Plan | claims | lower bound h | central h (x1.5) | high h (x2.5) | wall clock |
|---|---|---|---|---|---|
| S, solo lane, one claim at a time | 27 | 16.2 | 24.3 | 40.4 | 24.3 h central (1.0 days), 40.4 h high |
| P, compare2 alone (one runner per host) | 24 | 10.6 | 15.8 | 26.4 | 15.8 h central, one claim at a time |

Per lane in phase P (central hours): compare2 15.8 h.

### Queue calls

| Batch (one `queue_add_many` call, at most 12 claims) | claims | first | last | lanes |
|---|---|---|---|---|
| S1 | 12 | cmp-small-2612-s-20261125-b4@s1-ladybug | cmp-small-2612-s-20261125-b4@s2-pg | solo |
| S2 | 12 | cmp-small-2612-s-20261125-b4@s2-ladybug | cmp-small-2612-s-20261125-b4@s3-pg | solo |
| S3 | 3 | cmp-small-2612-s-20261125-b4@s3-ladybug | cmp-small-2612-s-20261125-b4@s3-redis | solo |
| P1 | 12 | cmp-small-2612-p-20261126-b4@p1-ladybug | cmp-small-2612-p-20261126-b4@p2-ladybug | compare2 |
| P2 | 12 | cmp-small-2612-p-20261126-b4@p2-redis | cmp-small-2612-p-20261126-b4@p3-redis | compare2 |

5 calls for 51 claims (the limit is 10 write calls per hour per area, so one hour holds all of them with 5 to spare).
