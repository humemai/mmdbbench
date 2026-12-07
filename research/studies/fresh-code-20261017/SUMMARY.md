REMOVE WHEN: candidates filed or dropped

# Fresh-code hunt 2026-10-17: engine PRs merged after 26.10.2 (e5040d0339), head a759246daa

Jars: ~/build-scratch/jars-a759246daa/arcadedb-lib (downloaded from humemai run 39003328104 of build-engine-jars.yml, BUILD-INFO commit a759246daa5c8e598aab5c293e4123d260e4a69a). 26.10.2 jars: ~/build-scratch/jars-e5040d0339. Re-run any program: `./run.sh PROGRAM [SHA] [JDK]` (docker, cores 6-7, -m 4g, output in out/PROGRAM-SHA-JDK.txt). Nothing is running in the background. "BAD" lines are mismatches against MY expectation, so each one was read by hand; the list below says which are real.

## Programs and runs (cases and BAD lines come from the saved outputs)

| PR | program | head JDK 25 | head JDK 21 | 26.10.2 JDK 25 |
|---|---|---|---|---|
| #10114 createRecord statistic, CREATE PROPERTY (attr null), expression-subquery heap cap | P10114_Stats_Property_Cap.java | 126 cases, 22 BAD | - | 126 cases, 46 BAD |
| #10116 vetoed edge is a typed refusal | P10116_EdgeVeto.java | 10 cases, 1 BAD | - | - |
| #10118 type rename carries views and triggers | P10118_TypeRename.java | 15 cases, 0 BAD | - | - |
| #10119 TypeIndex.setNullStrategy reaches every bucket index | P10119_NullStrategy.java | 51 cases, 1 BAD | 51 cases, 1 BAD | 51 cases, 10 BAD |
| #10121 GraphImporter edge pass endpoint hints | P10121_GraphImporterHints.java | 11 cases, 0 BAD | - | - |
| #10176 exact sub-second Cypher duration map | P10176_Duration.java | 102 cases, 1 BAD | - | 102 cases, 1 BAD |
| #10177 openCypher list expressions under the element cap | P10177_CypherListHeapCap.java | 17 cases, 6 BAD | - | 17 cases, 9 BAD |
| #10179 taken schema names, setting change clears caches | P10179_SchemaNames.java | 56 cases, 10 BAD | - | - |
| #10181 vector.rerank heap and carried records, vector.fuse cursor | P10181_VectorRerankFuse.java | 37 cases, 6 BAD | 37 cases, 6 BAD | 37 cases, 6 BAD |

Programs that show "-" for a column were not run there (only the one candidate and the one weak lead were taken to JDK 21 and 26.10.2).

## Candidate 1: vector.rerank scores a stale embedding when the rows were fetched before an UPDATE (regression in #10181, new)

File: P10181_VectorRerankFuse.java (cases "rerank rows held across an UPDATE in the same tx", "rerank rows held across a committed UPDATE", and the "INFO script held-LET" line).

Data (the program applies earlier updates before the script form, see the pre-state named there): type Doc(name STRING, emb ARRAY_OF_FLOATS), rows a [1,0,0], b [0.9,0.1,0], c [0.9,0.1,0], d [0,1,0], e [0.5,0.5,0], f [1,0,0], h [-1,0,0], i [0.9,0.1,0], inserted in that order.

Query, one transaction: fetch `rows = SELECT FROM Doc` (List of Result, kept), then `UPDATE Doc SET emb = [1,0,0] WHERE name = 'd'`, then `SELECT expand(vector.rerank(:rows, [1,0,0], 'emb', 3))` with `rows`.
- head a759246daa, JDK 25 and JDK 21: names [a, f, b] (d is scored on its old embedding [0,1,0], so d is missing).
- Same RIDs passed as a literal list (`vector.rerank([#1:0, #1:1, ...], [1,0,0], 'emb', 3)`) in the same transaction: [a, d, f]. This is the answer a fresh read of the embedding gives, and it is what 26.10.2 returns for the held rows too ([a, d, f], JDK 25).
- SQL script form (INFO line in the output): `BEGIN; LET $c = SELECT FROM Doc; UPDATE Doc SET emb = [1,0,0] WHERE name = 'a'; LET $r = SELECT expand(vector.rerank($c, [1,0,0], 'emb', 1)); LET $fresh = SELECT expand(vector.rerank((SELECT FROM Doc), [1,0,0], 'emb', 1)); COMMIT; RETURN [$r, $fresh];` gives $r = d and $fresh = a on head (before the UPDATE a was [0,1,0], d and f were [1,0,0]); on 26.10.2 both are a.
- Committed variant: rows fetched, then `UPDATE Doc SET emb = [0,0,1] WHERE name = 'a'` committed, then rerank of the held rows with k=3: head [a, d, f] (a still ranked first on its old [1,0,0]), 26.10.2 and the oracle [d, f, b].

Why the expected answer is right: the class javadoc of SQLFunctionVectorRerank says the candidates are re-scored "over a freshly-read property (embeddingProperty)"; the RID form and 26.10.2 do that; the PR changed the carried-row form to score on the record the row holds (carriedRecord()), which is a snapshot taken when the row was made. The PR's own javadoc states the carried-record rule, so the maintainers may call it by design; the point for the issue is that two forms of the same candidate set now disagree inside one transaction and the old answer was the fresh one. Cause is in SQLFunctionVectorRerank.carriedRecord (Document, Map "record", Result element).

## Weak leads (not candidates, kept so they are not re-probed)

- #10119, setter on a populated index (old, same wrong answer on 26.10.2 and JDK 21): `TypeIndex.setNullStrategy(INDEX)` on a 4-bucket SKIP index that already holds 4 null-key records, then 4 more null records: `SELECT count(*) FROM W WHERE k IS NULL` (index plan) returns 4 against 8 for the scan form `ifnull(k, -1) = -1`. The setter does not re-index; only reachable through the Java setter and IMPORT. Case "SKIP->INDEX on populated type" in P10119_NullStrategy.java. The PR's own fix (every bucket gets the strategy, also after ALTER TYPE BUCKET + and after a reopen) held in all cases; 26.10.2 had the bug (buckets 1-3 stayed SKIP).
- #10177, old on 26.10.2: with QUERY_MAX_HEAP_ELEMENTS_ALLOWED_PER_OP = 50, `[x IN range(1, a.k) | x]` and `range(1, a.k)` with a.k = 51 and 60 are not refused, while pattern comprehension and `COLLECT { }` of the same size now are (fixed by the PR, case "single list at the cap"). Enforcement gap, no wrong value. The ORDER BY BAD lines are my wrong expectation (200 sorted rows exceed a cap of 50 by design).
- #10179: `CREATE EDGE TYPE N IF NOT EXISTS` when N is a vertex or document type (and the other kind pairs, incl. materialized views) is a silent no-op; PostgreSQL's CREATE TABLE IF NOT EXISTS over a view does the same, so I do not call it wrong. Plain CREATE refuses in every pair. Cached vs fresh statement text after ALTER DATABASE TIMEZONE and a DATE_IMPLEMENTATION flip agreed.
- #10114: all 22 BAD lines are noise: boolean attributes reject `null` in both CREATE PROPERTY and ALTER PROPERTY (`readonly`, `mandatory`, `notnull`, `hidden`, `external`: consistent, an error naming "true or false"); `default null` keeps the text "NULL" in the property JSON but inserts write no value (checked per type, create and alter); CREATE and ALTER give different exception classes for `default abc`. createRecord statistic matched stored records for 20 API forms (a unique-key duplicate counts its create, as the PR javadoc says for rollbacks; one run showed +2 for one refused duplicate insert inside db.transaction and +1 in an explicit begin/commit, not chased). The 26.10.2 run shows the regexp/min/max/compression null fixes work.
- #10116: SQL `CREATE EDGE` of a vetoed edge returns ok and creates nothing (pinned by the PR's test); Cypher CREATE/MERGE raises CommandExecutionException; Java newEdge raises RecordVetoedException; the three forms leave consistent state (out, in, records, SQL, Cypher agree). `newEdge(..., bidirectional=false)` is rejected by the API, so that half of the matrix did not run.
- #10176: every spelling of the same total (nanoseconds, microseconds, milliseconds, seconds+nanoseconds, floor and truncated splits, 18 totals up to Long.MAX nanoseconds) printed the one canonical string; arithmetic and equality held. Unary minus on a duration (`RETURN -duration({milliseconds: 1500})`) is refused with "Arithmetic operations require numeric operands, got: Long and CypherDuration" on head and on 26.10.2; I did not check Neo4j, so not claimed.
- #10181, vector.fuse: with an index cursor as a source LINEAR puts the document that matches both terms last (min-max normalisation gives each leg's lowest hit 0); the cursor form and the SELECT form agree. By design.
- #10118 and #10121: nothing. Renames that cannot be retargeted (view query names the type twice or in a literal) are refused cleanly; triggers and views survive restart. GraphImporter degrees matched generated degrees for 5 edge types over 2 vertex types, self loops, edge properties, unresolved and duplicate rows, deduplicated vertices, one edge type fed by two sources.
