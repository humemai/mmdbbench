# Harness audit, LSQB q9 (step 1 of HUNT-PLAN Tier 0)

Read at main `fea27c5f1a` (`benchmarks/experiments`, unchanged since `8a0b3b9bc0` for `graph_common.py`); the re-pin branch `~/wt-repin` (`50ad034dae`) carries the same four texts.

| what | the lane | LSQB's own (github.com/ldbc/lsqb at `242cb2fd31`) | upstream's LSQB runner (ArcadeData/ldbc_graphalytics_platforms_arcadedb at `cdbda3259b`) |
|---|---|---|---|
| ArcadeDB q9 text | `graph_common.LSQB_QUERIES["lsqb_q9"]`: `... WHERE NOT (person1)-[:KNOWS]-(person3) AND person1.id <> person3.id RETURN count(*) AS n` | `cypher/q9.cypher`: `... WHERE NOT (person1)-[:KNOWS]-(person3) AND person1 <> person3 RETURN count(*) AS count` | `lsqb/ArcadeDBEmbeddedLSQB.java`: `... WHERE NOT (p1)-[:KNOWS]-(p3) AND p1 <> p3 RETURN count(*) AS count` |
| q5, q6, q8 | `tag1.id <> tag2.id`, `person1.id <> person3.id`, `tag1.id <> tag2.id` | `tag1 <> tag2`, `person1 <> person3`, `tag1 <> tag2` | `t1 <> t2`, `p1 <> p3`, `t1 <> t2` |
| Neo4j, Memgraph, FalkorDB | the same shared texts (Memgraph overrides q3, FalkorDB q1) | Neo4j: `cypher/`; Memgraph: `memgraph/q9.cypher` uses `OPTIONAL MATCH ... WHERE k IS NULL` and `person1 <> person2` | `_common.py` CYPHER_QUERIES, node inequality, for Neo4j, Memgraph, FalkorDB |
| LadybugDB | its own typed-rel text, `-[:KNOWS]-` undirected over one stored direction, `person1.id <> person3.id` | `ladybug/q9.cypher`: directed `->` over `Person_knows_Person_bidirectional` (both directions loaded), `id(person1) <> id(person3)` | `kuzu.py` (not read) |
| KNOWS storage and direction | stored once per friendship, smaller id to larger (BUGS F169); every LSQB text matches it undirected (`-[:KNOWS]-`) | Neo4j loads `Person_knows_Person.csv` once and matches undirected; LadybugDB loads both directions and matches directed: the same answer | `Person_knows_Person.csv` loaded once (`loadEdgeTable`, line 138), matched undirected |
| ArcadeDB view | `l2gav`: `VERTEX TYPES (Person) EDGE TYPES (KNOWS)`, "LSQB's nine reach labels the view does not carry" | n/a | every vertex type and every edge type of the corpus |
| what the timer covers | `run_olap` -> `run_cypher` -> `db.query("opencypher", text).to_json_list()`: the whole query and one result row; the first touch is timed as `cold_*` inside a 300 s per-query budget | | |
| answer | `count(*)`, one row, digest column `n` | | |
| indexes | UNIQUE on `id` for Person and every message-half label; none on edges | | |
| configuration (skeleton row) | heap 4g, `txWalFlush=0`, cpuset 0-11, view built (`gav=True`, 1.1 s) | | |

Findings of the audit:

1. **The q9 text is not LSQB's.** The node inequality was moved onto the `id` property (2026-09-18, `d1fe3183a0`), for all four queries that have one. The comment's reason is that the property form is accepted by every Cypher engine of the lane; ArcadeDB accepts the node form too (pin and main, measured), and so do Neo4j and Memgraph (LSQB's own texts). The rewrite does not change an answer, and it does change ArcadeDB's plan: `CypherExecutionPlan.extractInequalityFromComparison` and `extractSimpleInequality` require a variable on both sides, so the count push-downs (`COUNT ANTI-JOIN CHAIN` for q8 and q9, `COUNT CHAIN PATHS` for q5 and q6) decline and the row pipeline runs.
2. **The view cannot serve any LSQB query.** It covers Person and KNOWS; q9 also reads HAS_INTEREST and Tag. The docs make coverage a condition of use.
3. **KNOWS direction is right for LSQB.** One stored direction matched undirected is LSQB's own Neo4j semantics; the DuckDB reference (both orientations of each stored edge) agrees with every ArcadeDB answer here. F169 concerns the five hand-written questions, not LSQB's nine.
4. **The timer and the answer are sound.** One row, no per-row materialisation cost in the binding; the skeleton's 602 s is the cold pass alone (the budget allowed no warm pass).
5. **SQL MATCH cannot serve as a control.** Its NOT pattern answers wrongly (127 or 124 rows for a two-hop NOT count of 56,950 on the config A slice), an engine defect, drafted separately.
