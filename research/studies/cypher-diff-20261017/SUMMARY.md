REMOVE WHEN: the candidates are filed or dropped.

# Cypher differential hunt, 2026-10-17 (ArcadeDB 26.10.2 e5040d0339 vs Neo4j 2026.08.1-community vs LadybugDB 0.21.2)

Folder: `$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/cypher-diff-20261017/`. Nothing filed, nothing committed.
Rerun everything: `./rerun.sh` (about 15 min, cores 12-15, nice 10; scratch DBs in `~/build-scratch/cypher-diff/`). One repro: `./repro.sh repro/g1b_samevar_aggregate_minimal.json 2`
(wipes the Neo4j DB; `run_neo4j.py build` restores it). Inspect: `show.py out/<run> <id>`, `diffrows.py out/<run> <template> N neo arc`, `out/candidates.jsonl` (all CANDIDATE and non-Ladybug NOTE rows).

Data (same in all three): LDBC SF1 Person (9,892) + KNOWS (180,623) with 7 and 1 properties; synthetic `N` (300 nodes: null/missing props, int/float, '' and unicode strings, bool, INT64[] and STRING[] lists, 20 isolated nodes) with `R` (750 edges: 10 self-loops, 40 parallel, null props) and `R2` (153 edges).
Skipped for Ladybug: mixed-type properties (typed schema), unlabeled nodes, `type()/startNode()/endNode()/toInteger/toFloat/toString/head/last/tail/split/reduce/stDev/percentile*`, list comprehensions, `COUNT{}/EXISTS{}` forms, `shortestPath()`, `WITH ... ORDER BY` without LIMIT, `round()` on ints: 2,008 queries where only Ladybug errors (counted ERROR, not a difference). Only-Ladybug INT128 sums come back as strings: converted in compare.py.

## Counts (25,977 queries: 4 seeded sets of 5,200 / 5,000 / 11,777 / 4,000)
AGREE 19,395 | CANDIDATE 52 | CAND_NEO_ONLY 2 | NOTE 4,216 | ERROR 2,083 (2,008 only-Ladybug unsupported, 73 Arc+Neo both error, 2 Neo+Ladybug) | ALLERR 214 (all three error: long overflow, /0) | SKIP 15 (>20,000 rows).
Where both ArcadeDB and Neo4j answer (25673 queries) ArcadeDB provably differs from Neo4j on at most 110 (the CANDIDATE/neo-differs/all-differ rows below; lad-differs rows have ArcadeDB equal to Neo4j). The 52 CANDIDATEs reduce to ONE wrong-answer group plus one serializer artifact.

## CANDIDATE groups (Neo4j == Ladybug != ArcadeDB)
1. WRONG ANSWER (38 of 52, Person and N, `->`/`<-`, typed/untyped/anonymous rel): a single-hop pattern that reuses the node variable, with a grouping key and `count(*)`, ignores the "same node" constraint and counts every edge of each node.
   `MATCH (a:N)-[r:R]->(a) RETURN a.id AS c0, count(*) AS c1`
   Minimal data: 2 nodes, 1 edge, no loop: `CREATE (:N{id:0}),(:N{id:1})`, `(0)-[:R]->(1)`. ArcadeDB `[{c0:0,c1:1}]`; Neo4j `[]`; Ladybug `[]`. Stable over 2 runs (`repro/g1b_samevar_aggregate_minimal.json`).
   On 4-node data with loops at 0 and 2 (`repro/g1_samevar_aggregate.json`) ArcadeDB gives `(0,2),(1,1),(2,1)` (out-degree), oracles `(0,1),(2,1)`. Same with the undirected `-[r]-(a)` (ArcadeDB `(0,1),(1,1)` on the minimal data, oracles `[]`; counted as NOTE because Neo4j and Ladybug differ on loop multiplicity, 23 queries).
   Not affected: `RETURN count(*)` without key, `count(r)`, `sum/collect/min/DISTINCT` with the key, `WITH a, count(*)`, `WHERE a = b`, two-hop cycles, `RETURN a.id` alone. Feature: node-variable reuse in one pattern + grouped `count(*)` (looks like a degree-count shortcut).
2. NOT a bug (14 of 52): `RETURN n.i ^ 0.5` for negative `n.i`: `Result.toJSON()` prints NaN as `null`; the Java value is NaN (`repro/g2_pow_nan.json`, raw column shows `NaN (Double)`), same as Neo4j/Ladybug.

## CAND_NEO_ONLY (Ladybug errors, ArcadeDB != Neo4j): 2, both Neo4j planner quirk, not ArcadeDB
`WHERE NOT (n.i IN [1] AND n.i IN [2])` and `n.i IN [2] AND n.i IN [1, 2.0, 3]`: Neo4j intersects the literal lists to `[]`, so it returns rows with NULL `n.i` (and none for the second); ArcadeDB and Ladybug follow three-valued logic (`repro/o1_oracle_quirks.json`). Same quirk explains 2 NOTE neo-differs and 1 all-differ.

## NOTE groups
- Ladybug differs (4,160): Ladybug MATCH reuses relationships inside one pattern (`(a)-[r1]->(b)<-[r2]-(a)`, 2-hop undirected, `*2..2`: 70-98% of those shapes differ; separate MATCH clauses agree) and counts undirected self-loops twice; aggregates over empty input give NULL not 0/[]; 1-based list indexing/slices; `toUpper('ß')`; implicit int/string casts; `n.b OR NOT n.b` keeps NULL rows.
- Neo4j differs (31): 29 are `n.id = '43'` (string against a LONG property): ArcadeDB and Ladybug coerce and return the row, Neo4j returns none. ArcadeDB coerces when the property is declared LONG (indexed or not; undeclared property: no coercion), also `{id: '1'}`, `IN ['1']` and `= 1.0` (`repro/n1_*.json`). Strict Cypher says false: a deviation to decide on, oracles split. Neo4j also rewrites `n.id = 1.0` to return `1.0`.
- All differ (25): 23 are group 1 undirected; 2 are Neo4j IN-list quirk / float-tie ORDER BY.

Minimized repros: `repro/*.json` with `*.result.json` (each engine's answer, 2 runs, ArcadeDB raw Java values). Harness limits: node-valued columns compared by id (ArcadeDB RID mapped via `id(n)`); `collect` lists compared sorted; ORDER BY nulls/mixed types only on typed columns; results over 20,000 rows skipped; 30 s per-query timeout (none hit).
