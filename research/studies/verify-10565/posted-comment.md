Verified the head of this PR (140e609b4b68e48f373926d753a994acc64f4a57) against its merge base (fb6d4c0e68b9ccb76d3f52f5fdca13b319888459) with the repros from #10559 and #10560. Both engines were built from `git archive` of the two commits (engine jar only, tests not run), JDK 25, Neo4j 2026.08.1-community as the reference for Cypher, the same rows in a plain document type as the reference for TIMESERIES.

**#10559** (graph: `(a:L {id:0})` with a self-loop and an edge to `(b:L {id:1})`)

| case | base | PR | Neo4j | fixed |
|---|---|---|---|---|
| `(a:L {id:0}) ((x)-[:R]-(y)){1} (b) RETURN b.id` | 3 rows (0, 0, 1) | 2 rows (0, 1) | 2 rows (0, 1) | yes |
| `... ((x)-[:R]-(y)){1,2} (b) RETURN count(*)` | 5 | 3 | 3 | yes |
| `MATCH (a:L) RETURN a.id, COUNT { (a) ((x)-[:R]-(y)){1} (b) }` | (0, 3), (1, 1) | (0, 2), (1, 1) | (0, 2), (1, 1) | yes |
| undefined `zz` in the inner `WHERE` of a group | 1 row (0) | `UndefinedVariable` | refused | yes |
| `count(x)` in the inner `WHERE` of a group | 1 row (3) | `InvalidAggregation` | refused | yes |
| plain and variable-length pattern, directed group (controls) | agree | agree | | unchanged |

More shapes on the same graph that were wrong on base and now agree with Neo4j: `{2}` with the group list, `{1,3}`, `{0,2}`, a start at node 1, the relationship list of the hop, and an undefined name inside a list predicate in the group `WHERE`. The false-positive probes for the new inner-`WHERE` checks (inner variables, the outer variable, comprehension and reduce variables, `EXISTS {}`, `COUNT {}`, `size([pattern | ...])`) give the same answers as Neo4j and as base. The 418-statement differential on the 8-node graph (loop and parallel edges): 23 group-pattern statements differed from Neo4j on base (all undirected group shapes through the loop, the undefined variable and the aggregate), 0 on the PR, and no statement that agreed on base differs on the PR. The 25 remaining differences in that run are not this issue: 12 temporal `toString`, 9 top-level `((x)-[:R]->(y)){0,1}` with no outer node, 4 repeated relationship variable in a group and `SHORTEST 1` (the last two kinds are listed in #10559 as not part of it).

Two things the PR does not claim and does not change: two adjacent undirected groups, `(a:L {id:0}) ((x)-[:R]-(y)){1} ((u)-[:R]-(v)){1} (b) RETURN count(*)`, answer 7 on base and 3 on the PR where Neo4j answers 1 (we have not diagnosed it, it looks like relationship uniqueness is not applied across two groups); and an inner `WHERE` that names a variable bound later in the same `MATCH` (`((x)-[:R]->(y) WHERE b.id >= 0){1,2} (b)`) answers 0 on base and on the PR where Neo4j answers 3.

**#10560** (rows ts = 1000, 2000, 3000; every case checked against an exact decimal comparison of the sample with the bound, and against the plain document type, which agrees with it everywhere)

| case | base | PR | expected | fixed |
|---|---|---|---|---|
| `SELECT ... WHERE ts >= 2000.5` | 2000, 3000 | 3000 | 3000 | yes |
| `SELECT ... WHERE ts = 2000.5` | 2000 | none | none | yes |
| `SELECT ... WHERE ts < 2000.5` | 1000 | 1000, 2000 | 1000, 2000 | yes |
| `DELETE ... WHERE ts >= 2000.5` leaves | 1000 | 1000, 2000 | 1000, 2000 | yes |
| `DELETE ... WHERE ts = 2000.5` leaves | 1000, 3000 | 1000, 2000, 3000 | 1000, 2000, 3000 | yes |
| `DELETE ... WHERE ts < 2000.5` leaves | 2000, 3000 | 3000 | 3000 | yes |
| `ts <= 2000.5`, `ts > 2000.5` | right | right | | unchanged |
| `ts <= 1e19`, `ts < 1e19`, `ts > -1e19` | none | all 3 | all 3 | yes |
| `DELETE ... WHERE ts <= 1e19` | refused | deletes all 3 | all 3 | yes |
| `ts <= :p`, p = `Double.MAX_VALUE`, `Float.POSITIVE_INFINITY`, BigDecimal 2^63, BigInteger 2^63 | none | all 3 | all 3 | yes |
| `ts <= :p`, p = NaN | none | all 3 | the twin gives all 3 | same as the twin |
| `SELECT ... WHERE 1000 <> ts` | 1000, 2000, 3000 | 2000, 3000 | 2000, 3000 | yes |

Beyond the issue body, 201 SELECT and DELETE shapes (every operator, both sides, literal and parameter bounds of every numeric class, `BETWEEN`, `NOT`, `OR`, `AND`): 88 wrong on base and right on the PR, 97 right on both, 9 NaN shapes equal to the twin, none regressed. The 7 that look unchanged are TIMESERIES `DELETE` with a residual `<>`, `OR` or `NOT`, which is refused before and after (nothing is deleted). The plain `DATETIME` property claim also holds: `2000 = dt`, `1000 <> dt`, `2000 < dt`, `dt >= 2000.5`, `dt = 2000.5` and `dt < 2000.5` were wrong on base and are right on the PR. On the hunt's 450 SELECT and 422 DELETE shapes at and around the Long limits, the shapes that differ from the twin went from 79 to 41, none new.

Not claimed, not fixed: the 41 that remain are the quoted number (`ts = '2000'`, `:p = '1000'`, as the PR description says), a boolean constant (`true > ts`), and four numeric shapes under `NOT` on a sample at `Long.MIN_VALUE + 1`: `NOT (ts < 1e19)`, `NOT (ts <= 1e19)`, `NOT (ts > -1e19)` and `NOT (ts >= -1e19)` return that sample, the document type returns none (same on base).
