## #10560 issue-body cases (TIMESERIES type D1; twin = plain document type D2, same rows 1000, 2000, 3000; expected = exact decimal oracle)

| kind | WHERE | param | base TS | PR TS | expected | PR twin | fixed |
|---|---|---|---|---|---|---|---|
| SELECT | `ts >= 2000.5` | - | [2000, 3000] | [3000] | [3000] | [3000] | FIXED |
| SELECT | `ts = 2000.5` | - | [2000] | [] | [] | [] | FIXED |
| SELECT | `ts < 2000.5` | - | [1000] | [1000, 2000] | [1000, 2000] | [1000, 2000] | FIXED |
| DELETE leaves | `ts >= 2000.5` | - | [1000] | [1000, 2000] | [1000, 2000] | [1000, 2000] | FIXED |
| DELETE leaves | `ts = 2000.5` | - | [1000, 3000] | [1000, 2000, 3000] | [1000, 2000, 3000] | [1000, 2000, 3000] | FIXED |
| DELETE leaves | `ts < 2000.5` | - | [2000, 3000] | [3000] | [3000] | [3000] | FIXED |
| SELECT | `ts <= 2000.5` | - | [1000, 2000] | [1000, 2000] | [1000, 2000] | [1000, 2000] | right on both |
| SELECT | `ts <= 1e19` | - | [] | [1000, 2000, 3000] | [1000, 2000, 3000] | [1000, 2000, 3000] | FIXED |
| SELECT | `ts < 1e19` | - | [] | [1000, 2000, 3000] | [1000, 2000, 3000] | [1000, 2000, 3000] | FIXED |
| SELECT | `ts > -1e19` | - | [] | [1000, 2000, 3000] | [1000, 2000, 3000] | [1000, 2000, 3000] | FIXED |
| DELETE leaves | `ts <= 1e19` | - | refused(CommandExecutionException) [1000, 2000, 3000] | [] | [] | [] | FIXED |
| SELECT | `ts <= :p` | 1.7976931348623157E308(Double) | [] | [1000, 2000, 3000] | [1000, 2000, 3000] | [1000, 2000, 3000] | FIXED |
| SELECT | `ts <= :p` | Infinity(Float) | [] | [1000, 2000, 3000] | [1000, 2000, 3000] | [1000, 2000, 3000] | FIXED |
| SELECT | `ts <= :p` | NaN(Double) | [] | [1000, 2000, 3000] | n/a (NaN: unspecified) | [1000, 2000, 3000] | NaN: PR TS == twin |
| SELECT | `ts <= :p` | 9223372036854775808(BigDecimal) | [] | [1000, 2000, 3000] | [1000, 2000, 3000] | [1000, 2000, 3000] | FIXED |
| SELECT | `ts <= :p` | 9223372036854775808(BigInteger) | [] | [1000, 2000, 3000] | [1000, 2000, 3000] | [1000, 2000, 3000] | FIXED |
| SELECT | `1000 <> ts` | - | [1000, 2000, 3000] | [2000, 3000] | [2000, 3000] | [2000, 3000] | FIXED |
| SELECT | `ts <> 1000` | - | [2000, 3000] | [2000, 3000] | [2000, 3000] | [2000, 3000] | right on both |

## All other shapes in TsIssue (every operator, both sides, literals and parameter classes, BETWEEN/NOT/OR/AND residuals; SELECT and DELETE)

Counts over 201 shapes: FIXED 88, NOT FIXED 7, NaN: PR TS == twin 9, right on both 97

| kind | WHERE | param | base TS | PR TS | expected | PR twin | verdict |
|---|---|---|---|---|---|---|---|
| DELETE leaves | `ts <> 1000` | - | refused(CommandExecutionException) [1000, 2000, 3000] | refused(CommandExecutionException) [1000, 2000, 3000] | [1000] | [1000] | NOT FIXED |
| DELETE leaves | `1000 <> ts` | - | refused(CommandExecutionException) [1000, 2000, 3000] | refused(CommandExecutionException) [1000, 2000, 3000] | [1000] | [1000] | NOT FIXED |
| DELETE leaves | `ts <> 2000` | - | refused(CommandExecutionException) [1000, 2000, 3000] | refused(CommandExecutionException) [1000, 2000, 3000] | [2000] | [2000] | NOT FIXED |
| DELETE leaves | `2000 <> ts` | - | refused(CommandExecutionException) [1000, 2000, 3000] | refused(CommandExecutionException) [1000, 2000, 3000] | [2000] | [2000] | NOT FIXED |
| DELETE leaves | `NOT (ts >= 2000.5)` | - | refused(CommandExecutionException) [1000, 2000, 3000] | refused(CommandExecutionException) [1000, 2000, 3000] | [3000] | [3000] | NOT FIXED |
| DELETE leaves | `ts >= 2000.5 OR ts = 1000` | - | refused(CommandExecutionException) [1000, 2000, 3000] | refused(CommandExecutionException) [1000, 2000, 3000] | [2000] | [2000] | NOT FIXED |
| DELETE leaves | `ts <> :p` | 2000(Long) | refused(CommandExecutionException) [1000, 2000, 3000] | refused(CommandExecutionException) [1000, 2000, 3000] | [2000] | [2000] | NOT FIXED |

Twin (plain document type) wrong against the oracle: base 0, PR 0.

## Plain DATETIME property (PR claims `2000 = dt` was wrong too; rows dt = 1970-01-01T00:00:01, :02, :03; shown as seconds)

| WHERE | base | PR | expected | fixed |
|---|---|---|---|---|
| `2000 = dt` | [] | [00:02] | [00:02] | yes |
| `dt = 2000` | [00:02] | [00:02] | [00:02] | right on both |
| `1000 <> dt` | [00:01, 00:02, 00:03] | [00:02, 00:03] | [00:02, 00:03] | yes |
| `dt <> 1000` | [00:02, 00:03] | [00:02, 00:03] | [00:02, 00:03] | right on both |
| `dt >= 2000.5` | [00:02, 00:03] | [00:03] | [00:03] | yes |
| `dt = 2000.5` | [00:02] | [] | [] | yes |
| `dt < 2000.5` | [00:01] | [00:01, 00:02] | [00:01, 00:02] | yes |
| `dt <= 2000` | [00:01, 00:02] | [00:01, 00:02] | [00:01, 00:02] | right on both |
| `2000 < dt` | [] | [00:03] | [00:03] | yes |
| `dt BETWEEN 1500 AND 2500` | [00:02] | [00:02] | [00:02] | right on both |

## TsBound differential (hunt harness: 450 SELECT and 422 DELETE shapes at and around the Long limits, TS vs plain-document twin)

- SELECT: base `SELECT compared 450 differ 64 TS-refused 12`; PR `SELECT compared 450 differ 32 TS-refused 12`
- DELETE: base `DELETE compared 422 differ 16 TS-refused 288`; PR `DELETE compared 422 differ 10 TS-refused 260`
- differing shapes: base 79, PR 41; fixed (in base, gone on PR) 38; still differing 41; new on PR 0

Still differing on the PR (first 60):

| kind | where | p | PR TS / DOC |
|---|---|---|---|
| SELECT-DIFF | `NOT (ts < 1e19)` | - | TS : [-9223372036854775807] / DOC: [] |
| SELECT-DIFF | `NOT (ts <= 1e19)` | - | TS : [-9223372036854775807] / DOC: [] |
| SELECT-DIFF | `NOT (ts > -1e19)` | - | TS : [-9223372036854775807] / DOC: [] |
| SELECT-DIFF | `NOT (ts >= -1e19)` | - | TS : [-9223372036854775807] / DOC: [] |
| SELECT-DIFF | `ts > '2000'` | - | TS : [9223372036854775806] / DOC: [3000, 9223372036854775806] |
| SELECT-DIFF | `'2000' > ts` | - | TS : [-9223372036854775807, -5000, -1, 0, 1, 1000, 2000, 3000] / DOC: [-9223372036854775807, -5000, -1, 0, 1, 1000] |
| SELECT-DIFF | `NOT (ts > '2000')` | - | TS : [-9223372036854775807, -5000, -1, 0, 1, 1000, 2000, 3000] / DOC: [-9223372036854775807, -5000, -1, 0, 1, 1000, 2000] |
| SELECT-DIFF | `ts >= '2000'` | - | TS : [9223372036854775806] / DOC: [2000, 3000, 9223372036854775806] |
| SELECT-DIFF | `'2000' >= ts` | - | TS : [-9223372036854775807, -5000, -1, 0, 1, 1000, 2000, 3000] / DOC: [-9223372036854775807, -5000, -1, 0, 1, 1000, 2000] |
| SELECT-DIFF | `NOT (ts >= '2000')` | - | TS : [-9223372036854775807, -5000, -1, 0, 1, 1000, 2000, 3000] / DOC: [-9223372036854775807, -5000, -1, 0, 1, 1000] |
| SELECT-DIFF | `ts < '2000'` | - | TS : [-9223372036854775807, -5000, -1, 0, 1, 1000, 2000, 3000] / DOC: [-9223372036854775807, -5000, -1, 0, 1, 1000] |
| SELECT-DIFF | `'2000' < ts` | - | TS : [9223372036854775806] / DOC: [3000, 9223372036854775806] |
| SELECT-DIFF | `NOT (ts < '2000')` | - | TS : [9223372036854775806] / DOC: [2000, 3000, 9223372036854775806] |
| SELECT-DIFF | `ts <= '2000'` | - | TS : [-9223372036854775807, -5000, -1, 0, 1, 1000, 2000, 3000] / DOC: [-9223372036854775807, -5000, -1, 0, 1, 1000, 2000] |
| SELECT-DIFF | `'2000' <= ts` | - | TS : [9223372036854775806] / DOC: [2000, 3000, 9223372036854775806] |
| SELECT-DIFF | `NOT (ts <= '2000')` | - | TS : [9223372036854775806] / DOC: [3000, 9223372036854775806] |
| SELECT-DIFF | `ts = '2000'` | - | TS : [] / DOC: [2000] |
| SELECT-DIFF | `'2000' = ts` | - | TS : [] / DOC: [2000] |
| SELECT-DIFF | `NOT (ts = '2000')` | - | TS : [-9223372036854775807, -5000, -1, 0, 1, 1000, 2000, 3000, 9223372036854775806] / DOC: [-9223372036854775807, -5000, -1, 0, 1, 1000, 3000, 9223372036854775806] |
| SELECT-DIFF | `ts <> '2000'` | - | TS : [-9223372036854775807, -5000, -1, 0, 1, 1000, 2000, 3000, 9223372036854775806] / DOC: [-9223372036854775807, -5000, -1, 0, 1, 1000, 3000, 9223372036854775806] |
| SELECT-DIFF | `'2000' <> ts` | - | TS : [-9223372036854775807, -5000, -1, 0, 1, 1000, 2000, 3000, 9223372036854775806] / DOC: [-9223372036854775807, -5000, -1, 0, 1, 1000, 3000, 9223372036854775806] |
| SELECT-DIFF | `NOT (ts <> '2000')` | - | TS : [] / DOC: [2000] |
| SELECT-DIFF | `true > ts` | - | TS : [] / DOC: [0] |
| SELECT-DIFF | `true >= ts` | - | TS : [] / DOC: [-9223372036854775807, -5000, -1, 0, 1, 1000, 2000, 3000, 9223372036854775806] |
| SELECT-DIFF | `true <= ts` | - | TS : [] / DOC: [-9223372036854775807, -5000, -1, 1, 1000, 2000, 3000, 9223372036854775806] |
| SELECT-DIFF | `true = ts` | - | TS : [] / DOC: [-9223372036854775807, -5000, -1, 1, 1000, 2000, 3000, 9223372036854775806] |
| SELECT-DIFF | `true <> ts` | - | TS : [-9223372036854775807, -5000, -1, 0, 1, 1000, 2000, 3000, 9223372036854775806] / DOC: [0] |
| SELECT-DIFF | `ts > :p` | 1000(String) | TS : [9223372036854775806] / DOC: [2000, 3000, 9223372036854775806] |
| SELECT-DIFF | `:p < ts` | 1000(String) | TS : [9223372036854775806] / DOC: [2000, 3000, 9223372036854775806] |
| SELECT-DIFF | `ts >= :p` | 1000(String) | TS : [9223372036854775806] / DOC: [1000, 2000, 3000, 9223372036854775806] |
| SELECT-DIFF | `ts <= :p` | 1000(String) | TS : [-9223372036854775807, -5000, -1, 0, 1, 1000, 2000, 3000] / DOC: [-9223372036854775807, -5000, -1, 0, 1, 1000] |
| DELETE-DIFF | `ts > '2000'` | - | TS : ok[-9223372036854775807, -5000, -1, 0, 1, 1000, 2000, 3000] / DOC: ok[-9223372036854775807, -5000, -1, 0, 1, 1000, 2000] |
| DELETE-DIFF | `'2000' > ts` | - | TS : ok[9223372036854775806] / DOC: ok[2000, 3000, 9223372036854775806] |
| DELETE-DIFF | `ts >= '2000'` | - | TS : ok[-9223372036854775807, -5000, -1, 0, 1, 1000, 2000, 3000] / DOC: ok[-9223372036854775807, -5000, -1, 0, 1, 1000] |
| DELETE-DIFF | `'2000' >= ts` | - | TS : ok[9223372036854775806] / DOC: ok[3000, 9223372036854775806] |
| DELETE-DIFF | `ts < '2000'` | - | TS : ok[9223372036854775806] / DOC: ok[2000, 3000, 9223372036854775806] |
| DELETE-DIFF | `'2000' < ts` | - | TS : ok[-9223372036854775807, -5000, -1, 0, 1, 1000, 2000, 3000] / DOC: ok[-9223372036854775807, -5000, -1, 0, 1, 1000, 2000] |
| DELETE-DIFF | `ts <= '2000'` | - | TS : ok[9223372036854775806] / DOC: ok[3000, 9223372036854775806] |
| DELETE-DIFF | `'2000' <= ts` | - | TS : ok[-9223372036854775807, -5000, -1, 0, 1, 1000, 2000, 3000] / DOC: ok[-9223372036854775807, -5000, -1, 0, 1, 1000] |
| DELETE-DIFF | `ts = '2000'` | - | TS : ok[-9223372036854775807, -5000, -1, 0, 1, 1000, 2000, 3000, 9223372036854775806] / DOC: ok[-9223372036854775807, -5000, -1, 0, 1, 1000, 3000, 9223372036854775806] |
| DELETE-DIFF | `'2000' = ts` | - | TS : ok[-9223372036854775807, -5000, -1, 0, 1, 1000, 2000, 3000, 9223372036854775806] / DOC: ok[-9223372036854775807, -5000, -1, 0, 1, 1000, 3000, 9223372036854775806] |

New on the PR:

- (none)

## #10559 Cypher cases (graph: a:L{id:0} with a self-loop and an edge to b:L{id:1}); expected = Neo4j 2026.08.1-community

| case | statement | Neo4j (expected) | base fb6d4c0e68 | PR 140e609b4b | base ok | PR ok |
|---|---|---|---|---|---|---|
| i1.plain | `MATCH (a:L {id:0})-[:R]-(b) RETURN b.id AS b` | 2 rows (0) (1) | 2 rows (0) (1) | 2 rows (0) (1) | yes | yes |
| i1.varlen | `MATCH (a:L {id:0})-[:R*1]-(b) RETURN b.id AS b` | 2 rows (0) (1) | 2 rows (0) (1) | 2 rows (0) (1) | yes | yes |
| i1.qpp1 | `MATCH (a:L {id:0}) ((x)-[:R]-(y)){1} (b) RETURN b.id AS b` | 2 rows (0) (1) | 3 rows (0) (0) (1) | 2 rows (0) (1) | NO | yes |
| i1.qpp12.count | `MATCH (a:L {id:0}) ((x)-[:R]-(y)){1,2} (b) RETURN count(*) AS c` | 1 rows (3) | 1 rows (5) | 1 rows (3) | NO | yes |
| i1.countsub | `MATCH (a:L) RETURN a.id AS id, COUNT { (a) ((x)-[:R]-(y)){1} (b) } AS c` | 2 rows (1,1) (2,0) | 2 rows (1,1) (3,0) | 2 rows (1,1) (2,0) | NO | yes |
| x.qpp2.rows | `MATCH (a:L {id:0}) ((x)-[:R]-(y)){2} (b) RETURN b.id AS b, [n IN x / n.id] AS xs` | 1 rows (1,[0,0]) | 2 rows (1,[0,0]) (1,[0,0]) | 1 rows (1,[0,0]) | NO | yes |
| x.qpp13.count | `MATCH (a:L {id:0}) ((x)-[:R]-(y)){1,3} (b) RETURN count(*) AS c` | 1 rows (3) | 1 rows (5) | 1 rows (3) | NO | yes |
| x.qpp02.count | `MATCH (a:L {id:0}) ((x)-[:R]-(y)){0,2} (b) RETURN count(*) AS c` | 1 rows (4) | 1 rows (6) | 1 rows (4) | NO | yes |
| x.qpp1.from1 | `MATCH (a:L {id:1}) ((x)-[:R]-(y)){1,2} (b) RETURN b.id AS b` | 2 rows (0) (0) | 3 rows (0) (0) (0) | 2 rows (0) (0) | NO | yes |
| x.qpp1.nodir | `MATCH (a:L {id:0}) ((x)-[:R]->(y)){1,2} (b) RETURN b.id AS b` | 3 rows (0) (1) (1) | 3 rows (0) (1) (1) | 3 rows (0) (1) (1) | yes | yes |
| x.qpp1.in | `MATCH (a:L {id:0}) ((x)<-[:R]-(y)){1,2} (b) RETURN b.id AS b` | 1 rows (0) | 1 rows (0) | 1 rows (0) | yes | yes |
| x.qpp1.rels | `MATCH (a:L {id:0}) ((x)-[r:R]-(y)){1} (b) RETURN size(r) AS n, b.id AS b` | 2 rows (0,1) (1,1) | 3 rows (0,1) (0,1) (1,1) | 2 rows (0,1) (1,1) | NO | yes |
| x.qpp1.2groups | `MATCH (a:L {id:0}) ((x)-[:R]-(y)){1} ((u)-[:R]-(v)){1} (b) RETURN count(*) AS c` | 1 rows (1) | 1 rows (7) | 1 rows (3) | NO | NO |
| i2.qppundef | `MATCH (a:L {id:0}) ((x)-[:R]->(y) WHERE zz.id > 0){1,2} (b) RETURN count(*) AS c` | ERR CypherSyntaxError: {neo4j_code: Neo.ClientError.Statement.SyntaxError} | 1 rows (0) | ERR CommandSemanticException: UndefinedVariable: Variable 'zz' not defined | NO | yes |
| i2.plainundef | `MATCH (a:L {id:0})-[:R]->(y) WHERE zz.id > 0 RETURN count(*) AS c` | ERR CypherSyntaxError: {neo4j_code: Neo.ClientError.Statement.SyntaxError} | ERR CommandSemanticException: UndefinedVariable: Variable 'zz' not defined | ERR CommandSemanticException: UndefinedVariable: Variable 'zz' not defined | yes | yes |
| i3.qppagg | `MATCH (a:L {id:0}) ((x)-[:R]->(y) WHERE count(x) > 0){1,2} (b) RETURN count(*) AS c` | ERR CypherSyntaxError: {neo4j_code: Neo.ClientError.Statement.SyntaxError} | 1 rows (3) | ERR CommandParsingException: InvalidAggregation: Aggregation functions are | NO | yes |
| i3.plainagg | `MATCH (a:L {id:0})-[:R]->(y) WHERE count(a) > 0 RETURN count(*) AS c` | ERR CypherSyntaxError: {neo4j_code: Neo.ClientError.Statement.SyntaxError} | ERR CommandParsingException: InvalidAggregation: Aggregation functions are | ERR CommandParsingException: InvalidAggregation: Aggregation functions are | yes | yes |
| fp.inner | `MATCH (a:L {id:0}) ((x)-[:R]->(y) WHERE x.id >= 0 AND y.id >= 0){1,2} (b) RETURN count(*) AS c` | 1 rows (3) | 1 rows (3) | 1 rows (3) | yes | yes |
| fp.xy | `MATCH (a:L {id:0}) ((x)-[:R]->(y) WHERE x.id <= y.id){1,2} (b) RETURN count(*) AS c` | 1 rows (3) | 1 rows (3) | 1 rows (3) | yes | yes |
| fp.outer | `MATCH (a:L {id:0}) ((x)-[:R]->(y) WHERE a.id = 0){1,2} (b) RETURN count(*) AS c` | 1 rows (3) | 1 rows (3) | 1 rows (3) | yes | yes |
| fp.later | `MATCH (a:L {id:0}) ((x)-[:R]->(y) WHERE b.id >= 0){1,2} (b) RETURN count(*) AS c` | 1 rows (3) | 1 rows (0) | 1 rows (0) | NO | NO |
| fp.compr | `MATCH (a:L {id:0}) ((x)-[:R]->(y) WHERE all(z IN [1,2] WHERE z > x.id - 5)){1,2} (b) RETURN count(*) AS c` | 1 rows (3) | 1 rows (3) | 1 rows (3) | yes | yes |
| fp.listcomp | `MATCH (a:L {id:0}) ((x)-[:R]->(y) WHERE x.id IN [v IN [0,1] / v]){1,2} (b) RETURN count(*) AS c` | 1 rows (3) | 1 rows (3) | 1 rows (3) | yes | yes |
| fp.exists | `MATCH (a:L {id:0}) ((x)-[:R]->(y) WHERE EXISTS { (x)-[:R]->() }){1,2} (b) RETURN count(*) AS c` | 1 rows (3) | 1 rows (3) | 1 rows (3) | yes | yes |
| fp.countsubq | `MATCH (a:L {id:0}) ((x)-[:R]->(y) WHERE COUNT { (x)-[:R]->() } > 0){1,2} (b) RETURN count(*) AS c` | 1 rows (3) | 1 rows (3) | 1 rows (3) | yes | yes |
| fp.size | `MATCH (a:L {id:0}) ((x)-[:R]->(y) WHERE size([(x)-[:R]->(q) / q]) > 0){1,2} (b) RETURN count(*) AS c` | 1 rows (3) | 1 rows (3) | 1 rows (3) | yes | yes |
| fp.reduce | `MATCH (a:L {id:0}) ((x)-[:R]->(y) WHERE reduce(s = 0, v IN [1,2] / s + v) > x.id){1,2} (b) RETURN count(*) AS c` | 1 rows (3) | 1 rows (3) | 1 rows (3) | yes | yes |
| fp.undefinside | `MATCH (a:L {id:0}) ((x)-[:R]->(y) WHERE all(z IN [1,2] WHERE zz > 0)){1,2} (b) RETURN count(*) AS c` | ERR CypherSyntaxError: {neo4j_code: Neo.ClientError.Statement.SyntaxError} | 1 rows (0) | ERR CommandSemanticException: UndefinedVariable: Variable 'zz' not defined | NO | yes |
| fp.aggnested | `MATCH (a:L {id:0}) ((x)-[:R]->(y) WHERE size(collect(x)) > 0){1,2} (b) RETURN count(*) AS c` | ERR CypherSyntaxError: {neo4j_code: Neo.ClientError.Statement.SyntaxError} | 1 rows (0) | ERR CommandParsingException: InvalidAggregation: Aggregation functions are | NO | yes |
| fp.aggsub | `MATCH (a:L {id:0}) ((x)-[:R]->(y) WHERE COUNT { (x)-[:R]->() WHERE count(*) > 0 } > 0){1,2} (b) RETURN count(*) AS c` | ERR CypherSyntaxError: {neo4j_code: Neo.ClientError.Statement.SyntaxError} | ERR CommandParsingException: InvalidAggregation: Aggregation functions are | ERR CommandParsingException: InvalidAggregation: Aggregation functions are | yes | yes |


## Cypher differential vs Neo4j (hunt harness; Neo4j answers reused from the hunt, same pinned image)

| query set | base summary | PR summary | differ on base, agree on PR | agree on base, differ on PR (new) |
|---|---|---|---|---|
| issue559 | AGREE 14 DIFF 10 ERRDIFF 4 BOTHERR 3 of 31 | AGREE 23 DIFF 1 ERRDIFF 0 BOTHERR 7 of 31 | fp.aggnested, fp.later, fp.undefinside, i1.countsub, i1.qpp1, i1.qpp12.count, i2.qppundef, i3.qppagg, x.qpp02.count, x.qpp1.from1, x.qpp1.rels, x.qpp13.count, x.qpp2.rows | - |
| min | AGREE 3 DIFF 4 ERRDIFF 2 BOTHERR 2 of 11 | AGREE 7 DIFF 0 ERRDIFF 0 BOTHERR 4 of 11 | qpp1, qpp12, qpp2, qppagg, qppundef, qppvar | - |
| min2 | AGREE 6 DIFF 5 ERRDIFF 0 BOTHERR 0 of 11 | AGREE 11 DIFF 0 ERRDIFF 0 BOTHERR 0 of 11 | count_qpp, qpp1, qpp1_loopmid, qpp1_pair, qpp_plus | - |
| cy | AGREE 358 DIFF 31 ERRDIFF 17 BOTHERR 12 of 418 | AGREE 377 DIFF 12 ERRDIFF 13 BOTHERR 16 of 418 | g.inneragg.{1,2}, g.inneragg.{2}, g.undef.{1,2}, g.undef.{2}, q.un.{0,2}.cnt, q.un.{0,2}.lists, q.un.{0,2}.pairs, q.un.{1,2}.cnt, q.un.{1,2}.free, q.un.{1,2}.lists, q.un.{1,2}.pairs, q.un.{1,3}.cnt, q.un.{1,3}.lists, q.un.{1,3}.pairs, q.un.{2}.cnt, q.un.{2}.free, q.un.{2}.lists, q.un.{2}.pairs, q.un.{3}.cnt, q.un.{3}.lists, q.un.{3}.pairs, u.undirected.l.{1,3}, u.undirected.{1,3} | - |
