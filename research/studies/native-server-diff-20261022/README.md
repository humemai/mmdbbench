<!-- REMOVE WHEN: the native-server question is answered in the native-image report and the drafts are filed or dropped -->
# native-server-diff, 2026-10-22: upstream native-image ArcadeDB server vs the JVM server of the same version, same statements over HTTP

Question: could a native server be trusted for benchmark numbers, and are there more silent reflection/metadata gaps like the SqlAstInspector one (GHSA-84m7-76gh-rm42)? Untimed. Nothing filed.
Servers (`servers.sh`, cores 4-7, 3 GB container limit, 1.5 GB heap cap on both, root password set, HTTP plus MCP and AutoBackup by default): `arcadedata/arcadedb:26.10.2-native-amd64` (build e5040d03) vs `arcadedata/arcadedb:26.10.2` (JVM, build e8546927). Repeated on the newest main images, `26.11.1-SNAPSHOT-native-amd64` (built from 7050ef7, 2026-10-21) vs `26.11.1-SNAPSHOT` (built from b061c89, two days older: image skew, see the `size()` note below). Gremlin is not in the native image (documented in docs/native-image.md), so there it is "language absent", not a difference.

## Counts (26.10.2 native vs JVM; `COUNTS.md` has the per-category tables and coverage)
| set | statements | agree | differ |
|---|---|---|---|
| srv | 60 | 55 | 5 |
| ro | 539 | 292 | 247 |
| misc | 2089 | 2055 | 34 |
| ts | 23 | 23 | 0 |
| vec | 94 | 30 | 64 |
| proc | 199 | 182 | 17 |
| fn | 3724 | 3421 | 303 |
| mt | 11906 | 11746 | 160 |
| cy | 8111 | 8111 | 0 |
| sqlT | 9032 | 9032 | 0 |
| sqlI | 9043 | 9043 | 0 |
| sqlB | 5167 | 5165 | 2 |
| ro2 | 893 | 775 | 118 |
| ro3 | 206 | 144 | 62 |
| **total, all sets** | **51086** | **50074** | **1012** |
| **total without `ro`** (its cascade is superseded by `ro2`/`ro3`) | **50547** | **49782** | **765** |

"Agree" = same HTTP status and exception class, and for a 200 the same rows (canonical form: sorted unless the query is ordered, ints exact, floats 9 significant digits, int equals integral float). Both servers answering the same error counts as agree: JVM answers ok / error per set: fn 1118 / 2606, mt 2626 / 9280 (most argument shapes are invalid on purpose), cy 8105 / 6, sqlT 8968 / 64, misc see `COUNTS.md`. Sets: `sqlT` `sqlI` `sqlB` = the 7f65a6e642 SQL differential queries (9000 + 9000 on indexed + 5000 on 30,000 rows), `cy` = the openCypher queries on the synthetic graph (the LDBC `l_*` templates are left out), `fn` = all 147 SQL functions x 22 argument shapes plus the reflective `math_*`, `mt` = all 62 SQL methods x 12 values x 16 argument shapes, `proc` = every Cypher procedure x 10 argument shapes, `ro`/`ro2`/`ro3` = the read-only door, `misc` = reflection-sensitive features (query engines by class name, 70 Lucene analyzers with stop-word probes in 8 languages, hash algorithms, `convert()` to Java classes, charsets, 22 time zones with DST edges, locales, bucket selection strategies by class name, triggers, `schema:*`, DDL and maintenance commands, EXPORT/IMPORT/BACKUP, serializers, number formatting), `srv` = endpoints and server commands, `vec` = vector index with recall against brute force, `ts` = time series.
Re-runs: a differing statement is run again on both servers (stateless sets); one that differs between two runs of the same server is `nondeterministic` (uuid, sysdate, random, five random-seeded graph algorithms, vector scores in the last digits).

## Differences, classified (each also checked on the main snapshot pair)
| # | class | what | statements (26.10.2) | on newest main native? | where |
|---|---|---|---|---|---|
| 1 | **security-relevant, private only** | Writes pass the read-only `POST /api/v1/query` door on native: `PROFILE INSERT`, and INSERT / CREATE VERTEX nested in projection, LET, FROM, WHERE, ORDER BY, function argument, MATCH, TRAVERSE, sqlscript LET, the GET door, all serializers. Same root cause as the advisory, broader than the two shapes in it. UPDATE/DELETE/DDL nested forms are accepted by the door too (state unchanged in our runs) or crash with 500 `UnsupportedOperationException: Implement XStatement.refersToParent()` instead of the 400 | ro2: 46 of 177 shapes accepted by native and refused by JVM, 38 durable; ro3: 18 of 33, 3 durable; 44 answer 500 instead of 400 | yes, same counts (ro2M 46/38, ro3M 18/3) | `SECURITY-DRAFT-addendum.md`, `ro3-table.md`, `out/ro2.diff.jsonl` |
| 2 | plain bug, known, fixed on main | Every geospatial SQL function and method fails on the 26.10.2 native image: `geo.*`, `circle`, `rectangle`, `.iswithin()`, `.intersectswith()` answer 500 `NoClassDefFoundError: Could not initialize class ...geo.GeoUtils` (the first call is `ExceptionInInitializerError`, spatial4j `ShapeFactoryImpl` needs a constructor). #10423 / PR #10425 (closed) describe index creation; the function surface is the same cause | fn 252 + mt 160 | no: fixed (fnM and mtM have no geo difference) | `out/fn.diff.jsonl`, `out/mt.diff.jsonl`; nothing to file |
| 3 | plain bug, new | `GET /api/v1/openapi.json` answers 200 `{}` on native, the full OpenAPI document on JVM; the Swagger page at the same prefix is empty | srv 1 | yes | `ISSUE-DRAFT-openapi-json.md` |
| 4 | documented limit | Thai analyzer: `UnsupportedOperationException: This JRE does not have support for Thai segmentation` on insert and search (docs/native-image.md lists it); Gremlin language absent | misc 24 + 1 | yes | none |
| 5 | harness artifact / cosmetic | server `version`/build string (native reports branch `UNKNOWN`, JVM `main`), `languages` list (no gremlin), `instanceId`; error text only (JVM helpful NPE messages, `class X cannot be cast to class Y (... module)`, `Normalizer.Form` vs `Normalizer$Form`; outcome and class agree: fn 21, mt 106, cy 1, sql 99); `schema:*`/REBUILD INDEX/CHECK DATABASE ordering, index-name suffix and counters; thread bucket strategy; the snapshot pair's two images come from different commits, so `'héllo wörld 日本語 😀'.size()` is 17 on the newer native and 18 on the older JVM there (the 26.10.2 pair agree) | srv 4, misc ~10, mt/fn text only | n/a | none |
| 6 | unresolved, performance not correctness | sqlB: `SELECT count(*) FROM T WHERE i [NOT] IN (SELECT g FROM T WHERE id > 2990)` over 30,000 rows hit the 40 s socket timeout on native twice while the JVM answered; the native answer was not obtained | 2 | not run | `out/sqlB.diff.jsonl`; a timing question for ab.py |

Reflection reading of the sources (`engine/` and plugins, grep for `Class.forName`, `getDeclaredFields`, `getMethods`, `ServiceLoader`, `getConstructor().newInstance()`): the only reflective sites whose failure is silent are `SqlAstInspector` (the advisory), `SQLFunctionFactoryTemplate.probeFunctionInstance` (returns null, so alias names would vanish; the 62 class-registered functions and 0 class-registered methods all have constructor metadata, and the differential found no missing function or alias) and `QueryEngineManager.register` (logs at FINE; all of js, java, sql, sqlscript, opencypher, mongo, graphql, redis, cypher registered on native). `reachability-metadata.json` at 26.10.2 has 569 entries and none under `com.arcadedb.query.sql.parser`. No other silent behaviour change was found by the differential.

## Wire protocols (all five plugins start on both servers; `proto.py`, native 30xxx / JVM 31xxx)
| protocol | calls | native answers ok | JVM answers ok | identical |
|---|---|---|---|---|
| pg | 38 | 31 | 31 | 38 |
| redis | 60 | 14 | 14 | 60 |
| mongo | 31 | 0 | 0 | 31 |
| bolt | 26 | 24 | 24 | 26 |
| grpc | 1 | 1 | 1 | 1 |
| pg (main snapshot) | 38 | 31 | 31 | 38 |
| redis (main snapshot) | 60 | 14 | 14 | 60 |
| mongo (main snapshot) | 31 | 0 | 0 | 31 |
| bolt (main snapshot) | 26 | 24 | 24 | 26 |
| grpc (main snapshot) | 1 | 1 | 1 | 1 |
Postgres (psycopg, 38 calls incl. types, params, errors; 31 ok, 7 expected errors, all identical), Bolt (neo4j driver, 26 queries incl. nodes, relationships, paths, temporals, explicit transactions; 24 ok, 2 expected errors), gRPC (channel connect only; the service API was not exercised). Redis: 14 of 60 commands answer ok on both (most of the rest are `Command not found`, one times out, identically on both), so the Redis plugin is only lightly compared. MongoDB: no call succeeded on either server (`Command 'insert' requires authentication`, pymongo below 4.11 against the wire-version-8 plugin), so MongoDB is NOT compared: its 31 "identical" rows are 31 identical failures. The first Redis/Mongo run failed for client reasons (redis username `default`, pymongo >= 4.11 needs wire version 9); `stage4.sh` reran with username root and pymongo below 4.11 (cap reason: the plugin reports wire version 8); the first-run outputs are in `out/first-run-redis-mongo-failed-auth/`. Open item: a Mongo client that authenticates (SCRAM) against the plugin.
Vector search: recall@5 against brute force is 1.0 on both servers for COSINE, EUCLIDEAN and DOT_PRODUCT (12 queries each, `out/vec_check.json`); the answers are not byte-identical (score digits and order of ties).

## Judgement on benchmark numbers
For results, yes on the surface tested: native and JVM returned the same rows for 49782 of the 50547 statements outside the known classes, with no wrong answer in SQL on three database states, openCypher, the 147 functions and 62 methods, 70 analyzers, schema and server commands, and Postgres and Bolt; the differences are a classification hole (security), the geo functions (fixed on main), Gremlin and Thai (documented), and an empty OpenAPI document. The 26.10.2 native image is not fit for a geospatial lane and nothing that needs Gremlin, and "same engine" does not make the numbers comparable: this study says nothing about speed, the two timeouts on the 30,000-row set suggest some shapes are much slower, and earlier native work (no JIT, serial GC, Vector API without SIMD) says the same. Use native only as its own labelled lane, never mixed into JVM tables, and re-run this differential (`run_all.sh`, about 25 minutes) on every native image tag before using it. Coverage is weaker than the counts suggest where both servers answer the same error (about 70 percent of the fn and mt shapes), JS functions (3 ok statements) and locale/time-zone settings (`ALTER DATABASE TIMEZONE`/`LOCALE` mostly error on both) were barely exercised.

## 26.11.1-SNAPSHOT native after #10619 (2026-10-24)
lvca's fix (ArcadeData/arcadedb#10619, "Hardening: wire-protocol and HTTP authorization, schema changes under per-type permissions, security file reloads, native-image metadata", merge commit `4ffa8ca240f46ea589c2e5a38eb2c650a6f92c52`, merged 2026-10-22T16:26:08Z) re-verified on the freshly rebuilt images.

Images: `arcadedata/arcadedb:26.11.1-SNAPSHOT-native-amd64` (digest `sha256:388daa18957e78e2c707b1659b0b86356f68d968371ecdb411ec6f6c3ac3bf9e`, pulled 2026-10-24, rebuilt 2026-10-24T06:50Z) and `arcadedata/arcadedb:26.11.1-SNAPSHOT` (digest `sha256:a4f296a887f3ddcfb665815003046ecd0699374c97c4cbeedcfd237ce92f8a8c`, built 2026-10-23T16:54Z). Both servers log the same build commit on startup, `d9faba8ca314779a58cc4e267cbf7a2b2679468b` branch `main` (no image-skew this time). Ancestry check: `gh api repos/ArcadeData/arcadedb/compare/4ffa8ca240f46ea589c2e5a38eb2c650a6f92c52...d9faba8ca314779a58cc4e267cbf7a2b2679468b` → `status: ahead, ahead_by: 59, behind_by: 0`, so the fix commit is an ancestor of the image build and is included.

Re-ran the inspector repro (`../native-inspector-20261022/repro.sh 30480`) and the full `ro2`/`ro3` differential (`srvdiff.py`, `NSD_TAG=F`, servers pinned `--cpuset-cpus 8-9`/`10-11`, 3 GB container cap each, untimed) against the paired JVM image on the same build commit.

| set | statements | agree | differ | accepted-when-should-refuse | durable |
|---|---|---|---|---|---|
| ro2 (before, 26.10.2 and 26.11.1-SNAPSHOT native built 2026-10-21/7050ef7) | 177 shapes (of 893 ops) |, |, | 46 | 38 |
| ro2 (after, this run, `out/ro2F.diff.jsonl`) | 893 | 893 | **0** | **0** | **0** |
| ro3 (before) | 33 shapes (of 206 ops) |, |, | 18 | 3 |
| ro3 (after, this run, `out/ro3F.diff.jsonl`) | 206 | 206 | **0** | **0** | **0** |

Both diff files are empty: native and JVM agree on every one of the 893 + 206 statements, including the 44 shapes that previously answered `500 UnsupportedOperationException: ...refersToParent()` instead of `400`, those now also answer `400 QueryNotIdempotentException` on native, matching JVM.

Specific cases re-checked directly on a fresh database (`insp2`), outside the differential, with row count read back after each call:
- `PROFILE INSERT INTO T SET a = 106` (top-level PROFILE wrapper, the #9313-shaped case the advisory did not cover): native now answers `400 QueryNotIdempotentException`; row count unchanged (1).
- `PROFILE CREATE VERTEX T SET a = 108`: same, `400`, row count unchanged.
- The addendum's nested-insert cascade, `SELECT FROM T WHERE $parent.$current.a IN (SELECT a FROM (INSERT INTO T SET a = 34))`: native now answers `400 QueryNotIdempotentException`; row count stayed at 1 (previously this shape grew a 2-row table past 48,000 rows).
- `../native-inspector-20261022/repro.sh` against native on port 30480: every one of its seven write-nested-in-read shapes (`INSERT`, `CREATE VERTEX TYPE`, `SELECT FROM (CREATE VERTEX TYPE ...)`, `SELECT (INSERT ...) AS r FROM T LIMIT 1`, two `LET $y = (...)` forms) now answers `400 QueryNotIdempotentException`; state after (row count, type list) unchanged from before the calls.

Remaining shapes accepted on native but refused on JVM: **none found** in ro2, ro3, or the specific cases above.

Note: `out/ro2.ops.jsonl` (the untagged, 26.10.2-baseline ops file) was incidentally regenerated by this run before `NSD_TAG=F` was exported; ops generation is deterministic (statement list only, no server interaction) and `cmp` confirmed the regenerated file is byte-identical to the original, so the 26.10.2 baseline diff/result files (`out/ro2.diff.jsonl` etc.) are unaffected.

## Files
`srvdiff.py` (ops, run, compare), `servers.sh`, `run_all.sh` (+ `stage2.sh`, `stage3.sh`, `stage4.sh`, all in one quiet_build slot), `proto.py`, `vec_check.py`, `extract_names.py` + `names.json` (function and method names from the sources), `meta-26102.json` (the 26.10.2 reachability metadata), `summarize.py`, `finalize.py`, `COUNTS.md`, `ro3-table.md`, `out/*.diff.jsonl` (every difference with both answers), `out/counts.jsonl`, `out/proto*.jsonl`, `log/` (startup logs of both servers, stage logs). Full per-server result files (`out/SET.native.jsonl`, `.jvm.jsonl`, `.ops.jsonl`, 168 MB) are not committed; `run_all.sh` regenerates them. Upstream search before drafting (ArcadeData/arcadedb, including comments and ruispereira's issues): #9313 and #9628 (JVM classification, closed), #10423/#10425 (spatial4j, closed), #9495/#9524 (reflection-free copy, closed), #10072 (native Vector API, closed), #10246 and #10554 (native config, open): none covers items 1 (native part), 3 or 6.
