REMOVE WHEN: the fresh-code-20261018 findings are filed or closed.

# fresh-code-20261018: ArcadeDB PR #10185 and #10167 (merged after a759246daa)

Builds: new = ffc4de1c4c (main with both PRs), before = a759246daa, release = e5040d0339 (26.10.2). Run with `./run.sh PROGRAM [SHA] [JDK]` (docker, cores 12-15, -m 3g). Outputs in `out/PROGRAM-SHA-JDK.txt`; BAD = mismatch with the stated oracle.

## Candidate (1): vector.mmr and vector.fuse (and boost then mmr) answer a DELETED record and stale property values from rows held before the change (#10170)

Repro: `P10170_HeldRowDeleted.java` (SQL script: `LET $h = SELECT FROM Doc;` then `DELETE` / `UPDATE` in the same transaction, then `vector.mmr($h, ...)` / `vector.fuse($h, $h, ...)`). Before and release drop the deleted candidate and read the current values (they reload each RID); new keeps the carried record. Same class as the vector.rerank case of PR #10181 (rerank still shows it on before; release does not). The wider differential `P10170_Rerankers.java` shows the same rows in the TX cases and no other difference between new and before for 30+ queries (neighbors, SELECT, projected rows, boost, discover, fuse, groupBy, maps).

| program | build | BAD | lines |
|---|---|---|---|
| P10170_HeldRowDeleted | a759246daa-25 | 1 | 11 |
| P10170_HeldRowDeleted | e5040d0339-25 | 0 | 11 |
| P10170_HeldRowDeleted | ffc4de1c4c-21 | 7 | 11 |
| P10170_HeldRowDeleted | ffc4de1c4c-25 | 7 | 11 |
| P10169_NeighborsWhere | a759246daa-25 | 62 | 186 |
| P10169_NeighborsWhere | ffc4de1c4c-21 | 0 | 127 |
| P10169_NeighborsWhere | ffc4de1c4c-25 | 0 | 127 |
| P10169_NeighborsWhere20k | ffc4de1c4c-25 | 0 | 127 |
| P10184_Bm25Counters | a759246daa-25 | 10 | 180 |
| P10184_Bm25Counters | e5040d0339-25 | 0 | 180 |
| P10184_Bm25Counters | ffc4de1c4c-21 | 0 | 180 |
| P10184_Bm25Counters | ffc4de1c4c-25 | 0 | 180 |
| P10167_PathElementsNull | a759246daa-25 | 9 | 15 |
| P10167_PathElementsNull | e5040d0339-25 | 9 | 15 |
| P10167_PathElementsNull | ffc4de1c4c-25 | 0 | 15 |

(P10169 on before: every BAD is `Unknown option 'where'`, the option did not exist; P10184 on before: the BAD lines are the subtype + reopen/crash drift fixed by the PR; P10167 on before and release: path.elements(null) returns [].)

## Cases run, no mismatch on new

- #10169 where: map and SQL-condition predicates at 50%, 2.5%, 0.5% selectivity, parameters, NULL / missing property, @type of a subtype, numeric type coercion, filter AND where, maxDistance, groupBy, nothing-matches, tx UPDATE / DELETE / INSERT seen by where, rollback, committed update; 4000 and 20000 vectors, JDK 25 and 21. Oracle: brute force in Java. No violation, no shortfall, recall 1.00.
- #10184 BM25: five random workloads (insert / update to and from null / delete / rollback, multi-property, subtypes, clean reopen, kill()) compared with a fresh database holding the same final data, and with drop + rebuild. Scores identical on new, JDK 25 and 21.
- #10167: 13 cypher cases (literal and parameter null, OPTIONAL MATCH without a path, IS NULL, coalesce, UNWIND, CASE, WHERE). All as openCypher expects.
- #10171 (server commit retry): not run (server side, lower priority).
