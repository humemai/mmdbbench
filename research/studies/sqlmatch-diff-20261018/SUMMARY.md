# SQL MATCH vs openCypher MATCH differential (ArcadeDB), 2026-10-18

Pairs run: **1480** (each in SQL MATCH and openCypher), on 4 configs: main (6919aa3cec, 26.11.1-SNAPSHOT) and release 26.10.1, each with and without indexes (V.id unique; V.g/i/s, R.w, R2.w non-unique). Graph: 300 vertices (types V > A > B, V > C), 1,000-ish edges of R/R2/R3 with parallel edges and self-loops; properties i, s (missing for ~20%), g.
Every result is checked against a brute-force Python oracle (separate oracle per language: Cypher enforces relationship uniqueness and counts an undirected self-loop once; SQL MATCH does neither).

Pairs per shape: chain1 271, chain2 296, chain3 133, edgealias 150, not 150, not_anon 80, optional 120, optional2 60, varlen_maxDepth 110, varlen_while 110

## Results per run (rows vs oracle)

| run | ok | mismatch | error |
|---|---|---|---|
| main_idx|cy | 1480 | 0 | 0 |
| main_idx|sql | 1358 | 122 | 0 |
| main_noidx|cy | 1480 | 0 | 0 |
| main_noidx|sql | 1358 | 122 | 0 |
| rel_idx|cy | 1479 | 1 | 0 |
| rel_idx|sql | 1358 | 122 | 0 |
| rel_noidx|cy | 1479 | 1 | 0 |
| rel_noidx|sql | 1358 | 122 | 0 |

(a) Documented semantic differences: 209 of 1480 pairs have different SQL and Cypher expected answers by spec (relationship uniqueness, undirected self-loop, optional/dup handling): chain2 82, chain3 37, chain1 30, optional 21, varlen_while 21, varlen_maxDepth 18. Both engines match their own oracle on these, so none is a finding.

## (b) SQL MATCH wrong vs brute force (main_noidx)

- **Cand1** edge alias: 24 edgealias mismatches; in 24 of them every sampled extra row carries an edge of a different type than the one named in outE()/inE(). All 24 have a typed target node after the edge. Repro: `repro/Cand1.java`.
- **Cand2** while/maxDepth with typed target and `$depth` in where: 98 varlen mismatches, 98 with a typed target, 98 returned 0 rows. Of 134 typed-target varlen queries, 98 are wrong (the rest expect 0 rows or nothing was reachable); the 86 untyped ones are all correct. Repro: `repro/Cand2.java`.
- Other SQL shapes with a mismatch: 0 (chains 1-3 hops, DISTINCT, count, ORDER/SKIP/LIMIT, optional, optional2, not, not_anon are all clean on every config).

## (c) openCypher wrong vs brute force

- rel_idx|cy: q0623 `MATCH (a:A)-[:R3]-(b:A) RETURN count(*) AS cnt` got [[118]] expected [[115]] (undirected pattern over a self-loop counted twice; main is correct; same family as closed upstream #9540/#9283). `repro/Cand3.java`.
- rel_noidx|cy: q0623 `MATCH (a:A)-[:R3]-(b:A) RETURN count(*) AS cnt` got [[118]] expected [[115]] (undirected pattern over a self-loop counted twice; main is correct; same family as closed upstream #9540/#9283). `repro/Cand3.java`.

## Index self-oracle

Queries whose answer differs with vs without the index: {'main|sql': 8}. All of them are in the Cand1/Cand2 shapes (planner-dependent manifestation of those bugs); no index-only wrong answer. Cypher: 0 differences on both jars.

## Errors

Runs with an engine error: 0 (the earlier 367 'Type V not defined' errors were a harness issue, fixed by creating a root type V).

## Repro output (repro/run.sh CandN.java 100; main then 26.10.1)

```
# Cand1
26.11.1-SNAPSHOT rows=102 (expected 1) (1,2) (109,3) (108,3) (107,3) (106,3)   MATCH {type: V, as: a}.outE('R2'){as: e}.inV(){type: A, as: b} RETURN a.id as a, b.id as b
26.11.1-SNAPSHOT rows=1 (expected 1) (1,2)   MATCH {type: V, as: a}.outE('R2'){as: e}.inV(){as: b} RETURN a.id as a, b.id as b
26.10.1 rows=102 (expected 1) (1,2) (109,3) (108,3) (107,3) (106,3)   MATCH {type: V, as: a}.outE('R2'){as: e}.inV(){type: A, as: b} RETURN a.id as a, b.id as b
26.10.1 rows=1 (expected 1) (1,2)   MATCH {type: V, as: a}.outE('R2'){as: e}.inV(){as: b} RETURN a.id as a, b.id as b
# Cand2
26.11.1-SNAPSHOT rows=1   MATCH {type: A, as: a}.out('R'){type: C, as: b, while: ($depth < 2)} RETURN a.id as a, b.id as b
26.11.1-SNAPSHOT rows=1   MATCH {type: A, as: a}.out('R'){as: b, while: ($depth < 2), where: ($depth >= 1)} RETURN a.id as a, b.id as b
26.11.1-SNAPSHOT rows=0   MATCH {type: A, as: a}.out('R'){type: C, as: b, while: ($depth < 2), where: ($depth >= 1)} RETURN a.id as a, b.id as b
26.11.1-SNAPSHOT rows=0   MATCH {type: A, as: a}.out('R'){type: C, as: b, maxDepth: 2, where: ($depth >= 1)} RETURN a.id as a, b.id as b
26.10.1 rows=1   MATCH {type: A, as: a}.out('R'){type: C, as: b, while: ($depth < 2)} RETURN a.id as a, b.id as b
26.10.1 rows=1   MATCH {type: A, as: a}.out('R'){as: b, while: ($depth < 2), where: ($depth >= 1)} RETURN a.id as a, b.id as b
26.10.1 rows=0   MATCH {type: A, as: a}.out('R'){type: C, as: b, while: ($depth < 2), where: ($depth >= 1)} RETURN a.id as a, b.id as b
26.10.1 rows=0   MATCH {type: A, as: a}.out('R'){type: C, as: b, maxDepth: 2, where: ($depth >= 1)} RETURN a.id as a, b.id as b
# Cand3
26.11.1-SNAPSHOT 1 (expected 1)   MATCH (a:A)-[:R3]-(b:A) RETURN count(*) AS c
26.11.1-SNAPSHOT 1 (expected 1)   MATCH (a:A)-[:R3]-(b) RETURN count(*) AS c
26.11.1-SNAPSHOT 1 (expected 1)   MATCH (a)-[r:R3]-(b) RETURN count(*) AS c
26.10.1 2 (expected 1)   MATCH (a:A)-[:R3]-(b:A) RETURN count(*) AS c
26.10.1 2 (expected 1)   MATCH (a:A)-[:R3]-(b) RETURN count(*) AS c
26.10.1 1 (expected 1)   MATCH (a)-[r:R3]-(b) RETURN count(*) AS c
```
