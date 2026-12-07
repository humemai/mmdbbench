<!-- REMOVE WHEN: ArcadeData/arcadedb#11007 is closed (this file is evidence behind it; make_issue.py in repros/regression-replyknows-profile-20261030 reads it) -->

# Candidate commits for the gavlsqbshape replyknows regression

Scope: read-only preparation of the bisect for OPEN-ITEMS #87. Nothing was built, run or queued. Classification was done from the file lists of every first-parent commit (`git log --first-parent -m --name-only`) and, for the commits marked LIKELY, from the diffs of the engine files.

## Direction (read this first)

The task text says base = 888b83c926, head = e5040d0339. In git it is the other way round: **e5040d0339 is the OLDER commit** (26.10.2 release, 2026-10-15) and **888b83c926 is the NEWER one** (docs(bolt) commit on main, 2026-10-26). `git merge-base --is-ancestor e5040d0339 888b83c926` is true, `888b83c926..e5040d0339` is empty. The sweep agrees: `sweep.env` has A = e5040d0339 (older, arm `old`), B = 888b83c926 (newer, arm `new`), and ratio B/A = 1.074 means the newer build is slower. So the range to bisect is **e5040d0339..888b83c926: 406 commits, 250 on the first-parent line of main** (the "134 hot-path commits" of the sweep notes is the sweep tool's own filter of that range). Good state = e5040d0339 (step 0), bad state = 888b83c926 (step 250).

## What the query exercises

The timed figure is the first number of `TIME gav replyknows nogav X ms view Y ms` (index 0): the plain-Cypher time, measured **before** the view is created (`GavLsqbShape.java`: `nogav` baseline, then `view()`), so the Graph Analytical View code is not on this path. Both the `gav` and `gav+msg` figure lines repeat the same `nogav` number, which is why the summary lists the finding twice.

Query: `MATCH (c:Comment)-[:REPLY_OF]->(m:Post)-[:HAS_CREATOR]->(p:Person)-[:KNOWS]->(q:Person) RETURN count(*) AS n`. Dataset: 4,000 Person (10 KNOWS each, random targets, so about 40,000 KNOWS edges), 50 Tag, 20,000 Post, 20,000 Comment (Post and Comment extend the abstract Message), one HAS_CREATOR per Post and Comment, one REPLY_OF per Comment. No index of any kind. Result 200,000 rows (`RESULT nogav replyknows count=200000`). Median of 7 timed runs after a warm-up, JDK 25, `-Xmx2g`, cores 6-7. At about 26 ms for 200,000 result rows and 4 hops, one commit that costs 1.7 ms adds about 8.7 ns per result row (or about 40,000 to 60,000 edge-list walks at 30 to 40 ns each). That points at **per-edge or per-vertex code**, not per-statement code (parser, planner, plan cache cost microseconds). The control figure `knows2` (2 hops, 400k rows) did not regress (ratio 0.968), `tagcreator` is flat, so the cost is tied to the 4-hop shape.

Code paths: opencypher executor (typed expand over Comment, Post, Person), the edge-list walk (`EdgeLinkedList`, `EdgeIterator`, `ResettableIteratorBase`, filters), vertex/edge record load (`LocalBucket`, `ImmutableDocument`, page cache `PageManager`), `count(*)` aggregation, result row building. Not on the path: parser (plan cached after the warm-up), indexes, SQL, GAV, vector, time series, HA, server.

## Totals

250 first-parent commits (59 are merge commits of PR branches; their diff is the whole PR). LIKELY 16, POSSIBLE 70, UNLIKELY 164. 129 of the 250 change engine code or a dependency version (the others leave the engine jar bit-identical in behaviour: see `states.tsv`, and plan.md for how the bisect uses that).

## Top suspects (ordered by mechanism, per-row cost first)

| rank | commit | idx | why |
|---|---|---|---|
| 1 | 8b93bb7ee2 | 162 | `ResettableIteratorBase.walkable()` is called from the iterator constructor: one `getTransactionIfExists()` plus `getWrittenRecord(rid)` map lookup per edge-list walk, i.e. per expanded vertex (about 80,000 walks in this query) |
| 2 | 31dd92519c | 14 | merge #10176: `ResettableIteratorBase.lastEntryAt()` writes two fields for every entry `next()` returns, in the base class of every edge iterator, and the iterator objects grow by two fields |
| 3 | 48900c9919 | 18 | merge #10177: typed iterator filters now keep a `validatedRecord` for edges as well and run `takeValidatedRecord()` (identity compare) in every `next()`; REPLY_OF/HAS_CREATOR/KNOWS hops to typed vertices use these filters |
| 4 | 91810becd4 | 174 | `EdgeIterator.next()` gets a `deletedSelfLoops != null` branch and a new field on every entry (tiny, but in the hottest loop) |
| 5 | 39a05c7992 | 65 | `ProjectReturnStep`/`WithStep`/`GroupByAggregationStep`/`ParallelAggregation` rewritten around `GroupKeyValues`; our `count(*)` has no key so mostly the plan-time part applies |

The two ResettableIteratorBase changes (idx 14 and idx 162) and the filter change (idx 18) are the ones I would test first as A/B pairs, if the bisect does not reach them quickly.

## LIKELY and POSSIBLE commits (reason in a few words)

| idx | commit | class | jars on disk | subject | reason |
|---|---|---|---|---|---|
| 2 | 80244cb58c | POSSIBLE | no | Merge pull request #10114 from ArcadeData/worktree-arcadedb- | BinarySerializer, GlobalConfiguration, LocalDatabase (record (de)serializer) |
| 3 | 0f065731c2 | LIKELY | no | Merge pull request #10116 from ArcadeData/worktree-arcadedb- | ImmutableDocument.toMap/ResultInternal via BinarySerializer (record to map); count(*) reads no properties, so weak |
| 8 | 6507e07715 | POSSIBLE | no | Merge pull request #10118 from ArcadeData/worktree-arcadedb- | FileManager, LocalDatabase (file manager) |
| 9 | 9757f16967 | POSSIBLE | no | Merge pull request #10121 from ArcadeData/worktree-arcadedb- | LocalBucket (bucket record read/slot logic) |
| 12 | 0e6f4c6d3f | POSSIBLE | no | Merge pull request #10122 from ArcadeData/worktree-arcadedb- | LocalDatabase (query/lookup entry, engine-wide) |
| 14 | 31dd92519c | LIKELY | no | Merge pull request #10176 from ArcadeData/worktree-arcadedb- | ResettableIteratorBase.lastEntryAt(): two field writes per next() on every edge walk; new EdgeEntryRIDIterator; InterleavedIterator/MultiIterator |
| 17 | bfb8ce2da6 | LIKELY | no | Merge pull request #10179 from ArcadeData/worktree-arcadedb- | CypherPlanCache/StatementCache/OpenCypherQueryEngine/LiteralParameterizer: per-statement cache path (plan-time, not per row) |
| 18 | 48900c9919 | LIKELY | no | Merge pull request #10177 from ArcadeData/worktree-arcadedb- | IteratorFilterBase/EdgeIteratorFilter/VertexIteratorFilter: validatedRecord kept per entry, takeValidatedRecord() equals-check per next(); typed hops use these filters |
| 23 | 15958b48f0 | POSSIBLE | no | Merge pull request #10185 from ArcadeData/worktree-arcadedb- | LocalDatabase (query/lookup entry, engine-wide) |
| 26 | 6919aa3cec | POSSIBLE | no | Merge pull request #10211 from ArcadeData/worktree-arcadedb- | ResultInternal null handling for SQL (generic result class; Cypher count(*) result is one row) |
| 27 | ffc4de1c4c | POSSIBLE | no | perf(#9575): GraphBatch chains to its own edge segments with | MutableEdgeSegment (edge segment write) |
| 28 | b28fa820fc | POSSIBLE | no | fix(#10198, #10199, #10200, #10203): Cypher temporal semanti | ArithmeticExpression, ComparisonExpression (Cypher expression eval) |
| 30 | ec371ba37e | LIKELY | no | fix(opencypher): auto-commit statement atomicity, null write | CypherOptimizer + RIDIteratorFilter/IteratorFilterBase reset() changes; auto-commit wrapper in OpenCypherQueryEngine is write-only |
| 31 | 54e8f07156 | POSSIBLE | no | fix(#10145,#10207): implicit types are ensured, triggers cov | EdgeLinkedList write helpers (writeEdgeListHead), Labels composite types: edge-list code but write side only |
| 36 | a2c54ef20f | POSSIBLE | yes (no BUILD-INFO) | fix(#10192,#10196,#10214): INSERT FROM SELECT reads the star | GraphEngine (graph engine (edge list ops)) |
| 37 | f8f93a9a6c | POSSIBLE | yes (no BUILD-INFO) | fix(#10249, #10248, #10188): GAV changes arrive in commit or | GlobalConfiguration, TransactionContext (config defaults) |
| 38 | cdaade99c1 | LIKELY | no | fix(#10252, #10251, #10195): Cypher PROFILE raises the error | CypherExecutionPlan, PhysicalOperator (base of every operator), CypherOptimizer, new CypherEagernessAnalyzer: plan shape for every MATCH |
| 46 | b5b2feae79 | POSSIBLE | no | fix(#10124): a held database configuration is written again  | LocalDatabase (query/lookup entry, engine-wide) |
| 47 | 354f046948 | POSSIBLE | no | fix(engine): newEdges creates light edges for a LIGHTWEIGHT  | GraphEngine (graph engine (edge list ops)) |
| 50 | 1a8d72a72d | POSSIBLE | no | fix(#10135): a joined transaction() block that throws leaves | LocalDatabase (query/lookup entry, engine-wide) |
| 51 | c3a88812cc | POSSIBLE | no | fix(#10268): GraphEngine.newEdges() wires the IN list from t | GraphEngine (graph engine (edge list ops)) |
| 59 | 14ce29fb67 | POSSIBLE | no | fix(#10263): a concurrent edge delete no longer leaves an en | EdgeLinkedList/StripedEdgeList/ImmutableDocument: diff seen is the delete side (removeEdge) only |
| 60 | 52925c93d0 | POSSIBLE | no | fix(#10304): the committed edge-list check reads a multi-pag | GraphEngine, LocalBucket (graph engine (edge list ops)) |
| 62 | 0762d99b16 | POSSIBLE | no | fix(#10302): a lightweight edge delete read through a stale  | EdgeLinkedList/EdgeSegment/StripedEdgeList/TransactionContext: diff seen is the delete/conflict side only |
| 65 | 39a05c7992 | LIKELY | no | perf(#10255, #10254): single-MATCH triangle count push-down, | CypherExecutionPlan + ProjectReturnStep/WithStep/GroupByAggregationStep/ParallelAggregation: aggregation and projection (our count(*) has no grouping key, so GroupBy part weak) |
| 67 | bb6f593dab | POSSIBLE | no | fix(#10325,#10336,#10324): unidirectional edge to a missing  | GraphEngine, LocalBucket (graph engine (edge list ops)) |
| 72 | cdd5bdc0ef | POSSIBLE | no | fix(#10315): a concurrent lightweight edge delete is no long | GraphEngine, TransactionContext (graph engine (edge list ops)) |
| 73 | 02c5cc9a69 | POSSIBLE | no | fix(#10314): deleting one lightweight edge on a striped supe | StripedEdgeList: super-node delete only (no striped lists with 10 edges per vertex) |
| 100 | a945e0411e | POSSIBLE | no | perf(#10334): a UNIQUE index over a populated type takes the | DatabaseContext, GlobalConfiguration (per-thread context) |
| 101 | e99aadbaef | POSSIBLE | no | fix(#10194,#10264,#10269): UPDATE SET reads the row as it wa | BinarySerializer, LocalDatabase, TransactionContext (record (de)serializer) |
| 103 | f5b6f7d0fb | POSSIBLE | no | perf(#10234, #10218): WAL files and housekeeping on demand,  | GlobalConfiguration, TransactionManager, WALFile (config defaults) |
| 105 | 00b5c25608 | POSSIBLE | no | fix(#10350): algorithms read a Graph Analytical View from on | DenseNodeIdProvider, GraphTraversalProvider (GAV id provider) |
| 107 | a26f6bf014 | POSSIBLE | no | perf(cypher): seek the index for WHERE n.prop IN <list> on t | MatchNodeStep: IN-list index seek on the legacy MATCH path (no IN in this query) |
| 110 | b061c8904a | LIKELY | no | fix(#10384, #10385, #10386, #10388): plugin routes answer HE | OpenCypherQueryEngine + IsolationLevels/BeginStatement: per-statement entry path |
| 112 | 74282bfd9e | POSSIBLE | yes | fix(#10420, #10412, #10267): a sub-index names the type owni | GlobalConfiguration (config defaults) |
| 113 | 58e00054b1 | POSSIBLE | yes | fix(#10378, #10379, #10380): text functions and size() count | ComparisonExpression, LocalDatabase, TransactionContext (Cypher expression eval) |
| 114 | 8173cc6c43 | POSSIBLE | no | fix(#10372): sealed store read-lock entry points no longer r | PaginatedComponentFile (page file IO) |
| 118 | ffa66aba61 | POSSIBLE | no | fix(#10377): striped edge-list iterators support remove(), C | InterleavedIterator/MultiIterator remove() support: striped lists only |
| 119 | 8fde3cf4dd | POSSIBLE | no | fix(#10375): an iterator removal excludes the segment's page | ResettableIteratorBase/EdgeLinkedList: iterator removal path (updateRewrittenSegment), write side |
| 126 | c835d683b9 | LIKELY | no | fix(#10415, #10368, #10369, #10411): one view snapshot per s | CypherExecutionPlan + ResettableIteratorBase/EdgeLinkedList/StripedEdgeList + GraphViewPins: one view snapshot per statement, edge walk code |
| 127 | 7d8b472e9e | POSSIBLE | no | fix(#10407, #10406, #10416): RESTORE VERTEX and CHECK DATABA | GraphEngine, LocalDatabase, TransactionContext (graph engine (edge list ops)) |
| 128 | 03635fd1fb | POSSIBLE | yes | fix(#10392, #10394, #10395): IN-list seek order pinned and v | MatchNodeStep: IN-list seek order (no IN in this query) |
| 130 | 7b263ae3d3 | POSSIBLE | no | fix(#10441): ts.timeBucket() accepts Cypher datetime/localda | CypherASTBuilder, CypherExpressionBuilder (Cypher parse) |
| 131 | 216ca67261 | LIKELY | no | fix(#10440): a Cypher pattern naming a time-series type fail | CypherExecutionPlanner TimeSeriesPatternGuard + MatchNodeStep + Labels: extra check per pattern label (plan time, maybe per scan) |
| 139 | 194b9e35ad | POSSIBLE | no | fix(#10450): an index build joins the caller's transaction o | TransactionContext (transaction state, read path touches) |
| 141 | 6c6d05d406 | POSSIBLE | yes | fix(#10373,#10371,#10370): remote newEdge veto, refused cata | GraphEngine (graph engine (edge list ops)) |
| 142 | 107b1b2783 | POSSIBLE | yes | fix(#10147,#10149,#10159): one schema entry per CREATE TYPE, | GraphTraverser (traversal helper) |
| 143 | ba9ec1450c | POSSIBLE | no | fix(#10376,#10397): a deleted lightweight twin takes one twi | IncomingEdgeLookup, UnidirectionalEdgeChanges (edge lookup) |
| 144 | 890a7f4797 | POSSIBLE | no | fix(#10448, #10435, #10434, #10433, #10305): numeric list/ma | BinaryComparator, WhereClause (value comparison) |
| 145 | 3bcf7fb85a | POSSIBLE | yes | fix(#10476, #10473, #10471): insert into a TIMESERIES collec | DenseNodeIdProvider, GAVFusedChainOperator, GraphTraversalProvider (GAV id provider) |
| 147 | 83c93e6d84 | POSSIBLE | no | fix(#10488, #10489, #10490, #10491): nested numeric params,  | TransactionContext (transaction state, read path touches) |
| 148 | 7691ae7571 | POSSIBLE | yes | fix(#10483, #10482, #10478): JSONL round trip of typed links | GraphEngine, LocalDatabase, TransactionContext (graph engine (edge list ops)) |
| 149 | 0efb8be908 | POSSIBLE | no | fix(#10446): the low-ram profile keeps its page cache size t | GlobalConfiguration (config defaults) |
| 150 | 7050ef7978 | POSSIBLE | no | perf(#10499): Redis pipelining, in-memory keys skip the admi | GlobalConfiguration, LocalDatabase, MutablePage, PageManager (config defaults) |
| 152 | 2a493486a3 | POSSIBLE | no | fix(#10462): HA derives its cluster token from rootPasswordP | GlobalConfiguration (config defaults) |
| 155 | 046db7b20e | POSSIBLE | yes | fix(#10466): the sorted index build is refused only by pendi | DatabaseContext, GlobalConfiguration (per-thread context) |
| 160 | 6f09585b23 | POSSIBLE | no | fix(#10495, #10498, #10463): pg type lookups answered from P | GraphTraverser, IncomingEdgeLookup, SelfLoops (traversal helper) |
| 162 | 8b93bb7ee2 | LIKELY | no | fix(#10349, #10309): lazy Gremlin neighbor expansion, always | ResettableIteratorBase.walkable(): per edge-list walk, segment.getDatabase() cast, getTransactionIfExists() and getWrittenRecord(rid) lookup (copy only if written); runs for every vertex expanded |
| 163 | 1ba42268e8 | POSSIBLE | no | review: register procedure rows from the step, tidy CallStep | GraphEngine (graph engine (edge list ops)) |
| 164 | 5f16fa5409 | LIKELY | no | fix(#10541, #10537, #10535): an index lookup of a value the  | AnchorSelector + NodeIndexSeek + Labels + BinaryComparator: start-node choice and index seek (no index in this set, plan check only) |
| 165 | 09ac837288 | POSSIBLE | no | fix(#10525, #10526, #10527, #10528, #10524): group patterns  | CypherExpressionWalker, CypherSemanticValidator (Cypher AST walk) |
| 167 | c2703141be | POSSIBLE | no | fix(#10543): INT8/BINARY vector graph build keeps the quanti | GlobalConfiguration (config defaults) |
| 170 | fb6d4c0e68 | LIKELY | no | fix(#10512, #10513, #10515): batch-boundary sensitive writes | CypherExecutionPlan planner pass, RowAliases/TraversalPath/AggregationStep: write-after-read handling (SET path); read path only via plan-time analysis |
| 171 | 564fcc964f | POSSIBLE | yes | perf(#10509): group commit writes the WAL outside the commit | GlobalConfiguration, LockManager, MutablePage, TransactionContext (config defaults) |
| 173 | 8648175756 | LIKELY | no | perf(#10548): a distinct-endpoint variable-length hop walks  | CypherOptimizer/CypherExecutionPlan/PhysicalPlan: var-length push-down rule evaluated at plan time for every MATCH |
| 174 | 91810becd4 | LIKELY | no | fix(#10520): a vertex delete skips only the self-loops its o | EdgeIterator.next(): new deletedSelfLoops null check and nextVertexRID comparison per entry; ResettableIteratorBase/EdgeLinkedList |
| 175 | 54f1c391fa | POSSIBLE | no | fix(#10547): GraphBatch parallelFlush splits a bucket's edge | LocalBucket, TransactionContext (bucket record read/slot logic) |
| 178 | 088e2e9db8 | LIKELY | no | fix(#10182): a grouped count over (a)-[:R]->(a) is not answe | CypherExecutionPlan: count shortcut guard for grouped counts; our query ends in count(*) |
| 179 | 3daac72647 | POSSIBLE | no | fix(#10507): a READ_ONLY handle writes nothing to the databa | TransactionManager (tx/WAL manager) |
| 181 | 4c989d6919 | POSSIBLE | no | build(deps): bump jvector from 4.0.1 to 4.0.2, with its nati | GlobalConfiguration (config defaults) |
| 183 | ee04bd202a | POSSIBLE | no | perf(engine): a page a transaction keeps appending to keeps  | LocalBucket, MutablePage (bucket record read/slot logic) |
| 185 | 990b2127b1 | POSSIBLE | yes | fix(#10523, #10559, #10560): length() counts characters, gro | CypherBuiltinFunctions, CypherSemanticValidator (Cypher functions) |
| 186 | 93a5781ed5 | POSSIBLE | yes | fix(#10521, #10507, #10346): a failed statement inside a tra | GlobalConfiguration, LocalDatabase, MutableEdgeSegment, MutablePage (config defaults) |
| 189 | 5387b5716b | POSSIBLE | no | fix(#10588, #10589, #10595, #10596): CREATE INDEX beside an  | BinaryComparator, TransactionContext, TransactionManager (value comparison) |
| 191 | e382db4fbc | POSSIBLE | yes | fix(#10612, #10611, #10609): a page with holes keeps a summa | LocalBucket, MutablePage, TransactionContext (bucket record read/slot logic) |
| 192 | 91c537ec00 | POSSIBLE | yes | fix(#10590, #10598, #10599, #10605): a refused DROP of a vie | GlobalConfiguration (config defaults) |
| 193 | d8ea9ec589 | POSSIBLE | yes | fix(#10607, #10606, #10582): a Result is unwrapped once for  | BinarySerializer, BinaryTypes, RidHashSet (record (de)serializer) |
| 201 | 887b921692 | POSSIBLE | no | fix(#10569): a refused replacing CREATE INDEX restores the r | FileManager (file manager) |
| 202 | 1bfa7fecf0 | POSSIBLE | no | fix(#10617): a placeholder pointer is written only into a sl | LocalBucket (bucket record read/slot logic) |
| 207 | f689c894c3 | POSSIBLE | no | build(deps): bump com.fasterxml.jackson:jackson-bom from 2.2 | jackson bump |
| 221 | 57c55015e1 | POSSIBLE | no | perf(#10654): PageId.hashCode builds no varargs array and bo | PageId (page cache key) |
| 222 | ad9ebddead | POSSIBLE | no | chore(engine): review follow-ups for the bucket insert packe | LocalBucket, MutablePage (bucket record read/slot logic) |
| 224 | 9b8e1078a0 | POSSIBLE | no | fix(#10637): a small slot on a sealed page borrows the bytes | LocalBucket (bucket record read/slot logic) |
| 231 | d9faba8ca3 | POSSIBLE | yes | docs(engine): the cached record count may lag the published  | TransactionContext (transaction state, read path touches) |
| 237 | 24222630f5 | POSSIBLE | no | chore(deps): bump at.yawk.lz4:lz4-java from 1.12.0 to 1.12.1 | lz4-java bump (compression) |
| 245 | 4ecc6c32f9 | POSSIBLE | no | chore(deps): bump io.micrometer:micrometer-core from 1.17.1  | micrometer-core (engine pool metrics) |

## Finding (a): SQL `min(a) WHERE a > 500000`, 0.255 to 0.264 ms (ratio 1.054 [1.027, 1.084], JDK 25 only; JDK 21 flat)

No bisect planned. The statement is `SELECT min(a) AS c FROM V WHERE a > 500000` on 1,000,000 rows (`minmax-sql/MinMaxSql.java`), so a 9 microsecond difference is a per-statement or index-seek cost, not a scan cost. Commits that plausibly explain it, none of which is on the replyknows path except the shared ones noted:

| idx | commit | reason | also on replyknows path |
|---|---|---|---|
| 56 | a830b2114a | LSMTreeIndex/LSMTreeIndexCursor/TransactionIndexContext: index cursor on the range seek | no |
| 57 | 1e4c388285 | FetchFromIndexStep, GtOperator/IntegralKeyBound, QueryEngineManager, LSMTreeIndex: range condition path and per-statement engine lookup | no |
| 101 | e99aadbaef | SQLQueryEngine + LocalDatabase + TransactionContext: per-statement path | POSSIBLE |
| 113 | 58e00054b1 | LocalDatabase, QueryEngine, SQLScriptQueryEngine, TransactionContext: per-statement path | POSSIBLE |
| 144 | 890a7f4797 | QueryOperatorEquals/BinaryCondition/BinaryComparator: condition evaluation | POSSIBLE |
| 164 | 5f16fa5409 | FetchFromIndexStep, LSMTreeIndex, BinaryComparator, LocalDatabase: index lookup of a value the property cannot hold (new check per lookup) | LIKELY |
| 185 | 990b2127b1 | FetchFromIndexStep, GtOperator/IntegralKeyBound, SelectExecutionPlanner: range bound handling | POSSIBLE |
| 186 | 93a5781ed5 | LocalDatabase.query: StatementSavepoint beginStatement/endStatement per statement (a per-statement cost of microseconds fits 0.255 to 0.264 ms), SQLQueryEngine, TransactionContext | POSSIBLE |
| 187 | 4ffa8ca240 | SqlAstInspector (per-statement SQL AST walk for per-type permissions) + SecurityManager | no |
| 189 | 5387b5716b | QueryOperatorEquals, TransactionContext/TransactionIndexContext, TypeIndex | POSSIBLE |
| 193 | d8ea9ec589 | BinarySerializer/BinaryTypes/RidHashSet | POSSIBLE |

If a commit appears in both lists (idx 164 and idx 186 are the overlap), one bisect might explain both findings: run the gavlsqbshape bisect first, then check those commits as an A/B pair on the MinMaxSql set (`minmaxsql` row of `figures.tsv`, JDK 25, 12 rounds).

## All 250 first-parent commits, oldest first

idx 1 is the first commit after e5040d0339, idx 250 is 888b83c926. Class UNLIKELY reasons say what the commit touches instead.

| idx | commit | date | class | jars | merge | subject | reason |
|---|---|---|---|---|---|---|---|
| 1 | 96376e9479 | 2026-10-15 | UNLIKELY |  |  | Set next development version to 26.11.1-SNAPSHOT | pom comment/version/plugin only |
| 2 | 80244cb58c | 2026-10-15 | POSSIBLE |  | M | Merge pull request #10114 from ArcadeData/worktree-arcadedb-10099-1008 | BinarySerializer, GlobalConfiguration, LocalDatabase (record (de)serializer) |
| 3 | 0f065731c2 | 2026-10-15 | LIKELY |  | M | Merge pull request #10116 from ArcadeData/worktree-arcadedb-10084-1008 | ImmutableDocument.toMap/ResultInternal via BinarySerializer (record to map); count(*) reads no properties, so  |
| 4 | eaf0fe6530 | 2026-10-15 | UNLIKELY |  | M | Merge pull request #10112 from ArcadeData/worktree-arcadedb-10094-1009 | no engine/src/main change: gremlin/grpcw/mcp/network |
| 5 | ee6a5b88ff | 2026-10-15 | UNLIKELY |  | M | Merge pull request #10117 from ArcadeData/worktree-arcadedb-10091-1009 | no engine/src/main change: grpc-client/grpcw/ha-raft |
| 6 | a9ded38299 | 2026-10-15 | UNLIKELY |  | M | Merge pull request #10113 from ArcadeData/worktree-arcadedb-10103-1010 | pom comment/version/plugin only |
| 7 | 7764923a17 | 2026-10-15 | UNLIKELY |  | M | Merge pull request #10119 from ArcadeData/worktree-arcadedb-10081 | engine code off this path: index/TypeIndex.java |
| 8 | 6507e07715 | 2026-10-15 | POSSIBLE |  | M | Merge pull request #10118 from ArcadeData/worktree-arcadedb-10107-1010 | FileManager, LocalDatabase (file manager) |
| 9 | 9757f16967 | 2026-10-15 | POSSIBLE |  | M | Merge pull request #10121 from ArcadeData/worktree-arcadedb-9575-bound | LocalBucket (bucket record read/slot logic) |
| 10 | b528396be9 | 2026-10-16 | UNLIKELY |  |  | docs(bolt): refresh driver compatibility matrix [skip ci] | no engine/src/main change: bolt |
| 11 | e944f1bcd0 | 2026-10-16 | UNLIKELY |  |  | Update Python bindings from humemai/arcadedb-embedded-python (2026-10- | no engine/src/main change: bindings |
| 12 | 0e6f4c6d3f | 2026-10-16 | POSSIBLE |  | M | Merge pull request #10122 from ArcadeData/worktree-arcadedb-10108-1009 | LocalDatabase (query/lookup entry, engine-wide) |
| 13 | 165aeb7a98 | 2026-10-16 | UNLIKELY |  | M | Merge pull request #10123 from ArcadeData/worktree-arcadedb-7751-7752- | pom comment/version/plugin only |
| 14 | 31dd92519c | 2026-10-16 | LIKELY |  | M | Merge pull request #10176 from ArcadeData/worktree-arcadedb-10152-1015 | ResettableIteratorBase.lastEntryAt(): two field writes per next() on every edge walk; new EdgeEntryRIDIterator |
| 15 | 11a310d899 | 2026-10-16 | UNLIKELY |  | M | Merge pull request #10174 from ArcadeData/worktree-arcadedb-10158 | engine code off this path: exception/CauseChain.java, exception/ErrorCategory.java |
| 16 | 8bebc13f6b | 2026-10-16 | UNLIKELY | yes (no BUILD-INFO) |  | feat(#10134): run every workflow's Maven through the pinned wrapper (# | no engine/src/main change: .github/package |
| 17 | bfb8ce2da6 | 2026-10-16 | LIKELY |  | M | Merge pull request #10179 from ArcadeData/worktree-arcadedb-10153-1015 | CypherPlanCache/StatementCache/OpenCypherQueryEngine/LiteralParameterizer: per-statement cache path (plan-time |
| 18 | 48900c9919 | 2026-10-16 | LIKELY |  | M | Merge pull request #10177 from ArcadeData/worktree-arcadedb-10160-1016 | IteratorFilterBase/EdgeIteratorFilter/VertexIteratorFilter: validatedRecord kept per entry, takeValidatedRecor |
| 19 | fd7a62e7ff | 2026-10-16 | UNLIKELY |  |  | fix(#10110): declare the 404 the security admin routes answer in the O | no engine/src/main change: server |
| 20 | c646869f5e | 2026-10-16 | UNLIKELY |  |  | fix(http): answer wrong Basic credentials 401, not 403 (#10180) | no engine/src/main change: ha-raft/server |
| 21 | 80ef5d48dc | 2026-10-16 | UNLIKELY |  |  | perf(vector): vector.fuse / vector.rerank stop loading every match twi | engine code off this path: function/sql |
| 22 | a759246daa | 2026-10-16 | UNLIKELY | yes (no BUILD-INFO) |  | fix(#10164): commit naming an unknown or terminated session answers 40 | no engine/src/main change: console/server |
| 23 | 15958b48f0 | 2026-10-17 | POSSIBLE |  | M | Merge pull request #10185 from ArcadeData/worktree-arcadedb-10184-1017 | LocalDatabase (query/lookup entry, engine-wide) |
| 24 | 8ca6258ab4 | 2026-10-17 | UNLIKELY |  |  | docs(bolt): refresh driver compatibility matrix [skip ci] | no engine/src/main change: bolt |
| 25 | 4dc5030e9e | 2026-10-17 | UNLIKELY |  |  | fix(opencypher): path.elements(null) answers null like the other path  | engine code off this path: function/path |
| 26 | 6919aa3cec | 2026-10-17 | POSSIBLE |  | M | Merge pull request #10211 from ArcadeData/worktree-arcadedb-10186-sql- | ResultInternal null handling for SQL (generic result class; Cypher count(*) result is one row) |
| 27 | ffc4de1c4c | 2026-10-17 | POSSIBLE |  |  | perf(#9575): GraphBatch chains to its own edge segments without readin | MutableEdgeSegment (edge segment write) |
| 28 | b28fa820fc | 2026-10-17 | POSSIBLE |  |  | fix(#10198, #10199, #10200, #10203): Cypher temporal semantics aligned | ArithmeticExpression, ComparisonExpression (Cypher expression eval) |
| 29 | 4fc3a75d65 | 2026-10-17 | UNLIKELY |  |  | fix(gav): vertex sub-types in the view; ASYNCHRONOUS merges commits in | engine code off this path: graph/olap |
| 30 | ec371ba37e | 2026-10-17 | LIKELY |  |  | fix(opencypher): auto-commit statement atomicity, null write patterns, | CypherOptimizer + RIDIteratorFilter/IteratorFilterBase reset() changes; auto-commit wrapper in OpenCypherQuery |
| 31 | 54e8f07156 | 2026-10-17 | POSSIBLE |  |  | fix(#10145,#10207): implicit types are ensured, triggers cover subtype | EdgeLinkedList write helpers (writeEdgeListHead), Labels composite types: edge-list code but write side only |
| 32 | 5fbf2c0ff8 | 2026-10-17 | UNLIKELY | yes (no BUILD-INFO) |  | fix(#10209,#10215,#10216,#10217): full-text BY ITEM updates, MATCH rev | engine code off this path: function/sql, query/sql, database/DocumentIndexer.java |
| 33 | f7b8a07ec3 | 2026-10-17 | UNLIKELY |  |  | fix(studio): Copy to clipboard works on plain-http pages (#10239) (#10 | no engine/src/main change: studio |
| 34 | fc79059b3c | 2026-10-17 | UNLIKELY |  |  | fix(postgresw): psql \dt/\d and psqlodbc SQLColumns/SQLTables answer t | no engine/src/main change: docs/postgresw |
| 35 | b4c8be04e9 | 2026-10-17 | UNLIKELY |  |  | fix: incremental view sources, STRING over stored values, faithful JSO | engine code off this path: query/sql, database/DocumentValidator.java, database/ExistingRecordsCheck.java |
| 36 | a2c54ef20f | 2026-10-17 | POSSIBLE | yes (no BUILD-INFO) |  | fix(#10192,#10196,#10214): INSERT FROM SELECT reads the starting state | GraphEngine (graph engine (edge list ops)) |
| 37 | f8f93a9a6c | 2026-10-18 | POSSIBLE | yes (no BUILD-INFO) |  | fix(#10249, #10248, #10188): GAV changes arrive in commit order, SQL s | GlobalConfiguration, TransactionContext (config defaults) |
| 38 | cdaade99c1 | 2026-10-18 | LIKELY |  |  | fix(#10252, #10251, #10195): Cypher PROFILE raises the error, SET of a | CypherExecutionPlan, PhysicalOperator (base of every operator), CypherOptimizer, new CypherEagernessAnalyzer:  |
| 39 | 510389300f | 2026-10-18 | UNLIKELY |  |  | docs(bolt): refresh driver compatibility matrix [skip ci] | no engine/src/main change: bolt |
| 40 | d9739be63a | 2026-10-18 | UNLIKELY |  |  | fix(#10144): misdirected-request throttle slot ignores the unauthentic | no engine/src/main change: ha-raft |
| 41 | 5db75a719d | 2026-10-18 | UNLIKELY |  |  | fix(#10143): admin UNAVAILABLE answers reach the gRPC client as NeedRe | no engine/src/main change: grpc-client/grpcw |
| 42 | 72884cae66 | 2026-10-18 | UNLIKELY |  |  | fix(#10142): gRPC admin credential-read failure is logged at SEVERE, c | no engine/src/main change: grpcw |
| 43 | 565e4fe27e | 2026-10-18 | UNLIKELY |  |  | fix(#10141): the remote drivers count a delete only once the server co | no engine/src/main change: grpc-client/network/server |
| 44 | 7dee7c0efa | 2026-10-18 | UNLIKELY |  |  | fix(#10140): gRPC statements inside a client transaction carry their a | engine code off this path: query/sql |
| 45 | 98c3bd99c2 | 2026-10-18 | UNLIKELY |  |  | fix(#10132): ship a zero-net full-text corpus delta so a follower mark | engine code off this path: index/fulltext |
| 46 | b5b2feae79 | 2026-10-18 | POSSIBLE |  |  | fix(#10124): a held database configuration is written again once the v | LocalDatabase (query/lookup entry, engine-wide) |
| 47 | 354f046948 | 2026-10-18 | POSSIBLE |  |  | fix(engine): newEdges creates light edges for a LIGHTWEIGHT type (#101 | GraphEngine (graph engine (edge list ops)) |
| 48 | 9e50cc9864 | 2026-10-18 | UNLIKELY |  |  | fix(#10146): withBuckets on an empty list renders BUCKETS 0 (#10266) | engine code off this path: schema/TypeBuilder.java |
| 49 | cd71ae9f0e | 2026-10-18 | UNLIKELY |  |  | fix(#10137): INSERT INTO a TIMESERIES type no longer coerces a number  | engine code off this path: database/MutableDocument.java, schema/LocalTimeSeriesType.java |
| 50 | 1a8d72a72d | 2026-10-18 | POSSIBLE |  |  | fix(#10135): a joined transaction() block that throws leaves the calle | LocalDatabase (query/lookup entry, engine-wide) |
| 51 | c3a88812cc | 2026-10-18 | POSSIBLE |  |  | fix(#10268): GraphEngine.newEdges() wires the IN list from the edge ty | GraphEngine (graph engine (edge list ops)) |
| 52 | 216847d441 | 2026-10-18 | UNLIKELY |  |  | test(#10235): admission-gate conformance test for every surface (#1029 | no engine/src/main change: bolt/gremlin/grpcw/mcp |
| 53 | 7bd7017ff6 | 2026-10-18 | UNLIKELY |  |  | fix(#10225): a self-dial channel reset needs the request to come from  | no engine/src/main change: ha-raft |
| 54 | b212d59e9b | 2026-10-18 | UNLIKELY |  |  | fix(#10230): a remote delete of a missing or vetoed record throws inst | engine code off this path: exception/RecordVetoedException.java |
| 55 | 9837ce3392 | 2026-10-18 | UNLIKELY |  |  | fix(#10157): plugin HTTP routes answer only the method they declare (# | no engine/src/main change: PLUGINS.md/ha-raft/mcp/metrics |
| 56 | a830b2114a | 2026-10-18 | UNLIKELY | yes (no BUILD-INFO) |  | fix(#10265): a UNIQUE key moved off its holder can no longer be given  | engine code off this path: index/hash, index/lsm, database/TransactionIndexContext.java |
| 57 | 1e4c388285 | 2026-10-18 | UNLIKELY |  |  | fix(#10247,#10245,#10210,#10206): schema changes scale with the types, | engine code off this path: query/sql, function/sql, index/IntegralKeyBound.java |
| 58 | 7080129623 | 2026-10-18 | UNLIKELY |  |  | fix(#10166,#10165,#10223): sealed store reads survive other threads' i | engine code off this path: engine/timeseries |
| 59 | 14ce29fb67 | 2026-10-18 | POSSIBLE |  |  | fix(#10263): a concurrent edge delete no longer leaves an entry for a  | EdgeLinkedList/StripedEdgeList/ImmutableDocument: diff seen is the delete side (removeEdge) only |
| 60 | 52925c93d0 | 2026-10-18 | POSSIBLE |  |  | fix(#10304): the committed edge-list check reads a multi-page or place | GraphEngine, LocalBucket (graph engine (edge list ops)) |
| 61 | 4b99e9b4b4 | 2026-10-18 | UNLIKELY |  |  | feat(#10296): ServerPlugin.registerAPI hands plugins PluginRoutes inst | no engine/src/main change: PLUGINS.md/ha-raft/mcp/metrics |
| 62 | 0762d99b16 | 2026-10-18 | POSSIBLE |  |  | fix(#10302): a lightweight edge delete read through a stale edge list  | EdgeLinkedList/EdgeSegment/StripedEdgeList/TransactionContext: diff seen is the delete/conflict side only |
| 63 | 9873f9d31e | 2026-10-18 | UNLIKELY |  |  | fix(#10299): a self-dial is confirmed by a probe of this node's own ch | no engine/src/main change: ha-raft |
| 64 | b91b5fd0fd | 2026-10-18 | UNLIKELY |  |  | feat(#10295): declare the optional isolationLevel body of POST /api/v1 | no engine/src/main change: grpc/server |
| 65 | 39a05c7992 | 2026-10-18 | LIKELY |  |  | perf(#10255, #10254): single-MATCH triangle count push-down, list grou | CypherExecutionPlan + ProjectReturnStep/WithStep/GroupByAggregationStep/ParallelAggregation: aggregation and p |
| 66 | 6d7e4400a3 | 2026-10-18 | UNLIKELY | yes (no BUILD-INFO) |  | fix(#10238,#10233,#10232): TIMESERIES column constraints enforced on e | engine code off this path: engine/timeseries, database/ExistingRecordsCheck.java, query/sql |
| 67 | bb6f593dab | 2026-10-19 | POSSIBLE |  |  | fix(#10325,#10336,#10324): unidirectional edge to a missing vertex is  | GraphEngine, LocalBucket (graph engine (edge list ops)) |
| 68 | 6905b6d6c4 | 2026-10-19 | UNLIKELY |  |  | fix(#10340,#10339,#10338,#10335): Graph Analytical View overlay merge  | engine code off this path: graph/olap |
| 69 | e9216c694d | 2026-10-19 | UNLIKELY |  |  | feat(#10322): gRPC beginTransaction reports the effective isolation an | no engine/src/main change: grpc/grpcw |
| 70 | bae9c525cc | 2026-10-19 | UNLIKELY |  |  | fix(#10321): a server-users.jsonl parse error is reported and preserve | no engine/src/main change: server |
| 71 | f392c0b93b | 2026-10-19 | UNLIKELY |  |  | fix(#10320): the native image no longer ships a stale multi-line serve | no engine/src/main change: .github/.gitignore/native/package |
| 72 | cdd5bdc0ef | 2026-10-19 | POSSIBLE |  |  | fix(#10315): a concurrent lightweight edge delete is no longer lost wh | GraphEngine, TransactionContext (graph engine (edge list ops)) |
| 73 | 02c5cc9a69 | 2026-10-19 | POSSIBLE |  |  | fix(#10314): deleting one lightweight edge on a striped super-node rem | StripedEdgeList: super-node delete only (no striped lists with 10 edges per vertex) |
| 74 | 8392ba2606 | 2026-10-19 | UNLIKELY |  |  | fix(#10319): native images run as 1000:1000 and own their volumes, lik | no engine/src/main change: .github/docs/native/package |
| 75 | 1ef46f6a03 | 2026-10-19 | UNLIKELY |  |  | docs(bolt): refresh driver compatibility matrix [skip ci] | no engine/src/main change: bolt |
| 76 | 87f68057db | 2026-10-19 | UNLIKELY |  | M | build(deps): bump org.xerial.snappy:snappy-java from 1.1.10.11 to 1.1. | no engine/src/main change: server |
| 77 | 6f3a9b1138 | 2026-10-19 | UNLIKELY |  | M | build(deps-dev): bump org.apache.tomcat:tomcat-jdbc from 11.0.26 to 11 | no engine/src/main change: postgresw |
| 78 | 2ee8156411 | 2026-10-19 | UNLIKELY |  | M | build(deps): bump graalvm.version from 25.0.2 to 25.4.4.1.1 (#10289) [ | graalvm jars on classpath (not loaded here) |
| 79 | 1a33709334 | 2026-10-19 | UNLIKELY |  | M | build(deps): bump the go-modules group in /e2e-go with 5 updates (#102 | no engine/src/main change: e2e-go |
| 80 | a02b978a79 | 2026-10-19 | UNLIKELY |  | M | build(deps): bump https://github.com/rbubley/mirrors-prettier from v3. | no engine/src/main change: .pre-commit-config.yaml |
| 81 | 68f567070c | 2026-10-19 | UNLIKELY |  | M | build(deps-dev): bump org.codehaus.mojo:versions-maven-plugin from 2.2 | pom comment/version/plugin only |
| 82 | 311d6d7b27 | 2026-10-19 | UNLIKELY |  | M | build(deps-dev): bump the e2e-studio-deps group in /e2e-studio with 3  | no engine/src/main change: e2e-studio |
| 83 | 9cad58d05b | 2026-10-19 | UNLIKELY |  | M | build(deps): bump the pre-commit-hooks group with 2 updates (#10284) [ | no engine/src/main change: .pre-commit-config.yaml |
| 84 | bd503b8b05 | 2026-10-19 | UNLIKELY |  | M | build(deps): bump jline.version from 4.4.7 to 4.4.8 (#10281) [skip ci] | no engine/src/main change: console |
| 85 | 5a14586aef | 2026-10-19 | UNLIKELY |  | M | build(deps-dev): bump testcontainers from 12.2.0 to 12.2.1 in /e2e-js  | no engine/src/main change: e2e-js |
| 86 | d94cc8826d | 2026-10-19 | UNLIKELY |  | M | chore(studio-deps-dev)(deps-dev): bump electron-to-chromium from 1.5.4 | no engine/src/main change: studio |
| 87 | 57b63d3f7a | 2026-10-19 | UNLIKELY |  | M | build(deps): bump io.opentelemetry:opentelemetry-bom from 1.66.0 to 1. | opentelemetry BOM |
| 88 | 9bf60b431f | 2026-10-19 | UNLIKELY |  | M | chore(studio-deps)(deps): bump swagger-ui-dist from 5.33.1 to 5.33.2 i | no engine/src/main change: studio |
| 89 | 56cccbe886 | 2026-10-19 | UNLIKELY |  | M | chore(studio-deps-dev)(deps-dev): bump baseline-browser-mapping from 2 | no engine/src/main change: studio |
| 90 | 84e42d53bb | 2026-10-19 | UNLIKELY |  | M | chore(studio-deps-dev)(deps-dev): bump node-releases from 2.0.57 to 2. | no engine/src/main change: studio |
| 91 | acbd1d29e5 | 2026-10-19 | UNLIKELY |  | M | chore(studio-deps)(deps): bump apexcharts from 7.8.0 to 8.3.0 in /stud | no engine/src/main change: studio |
| 92 | 2fdd68078d | 2026-10-19 | UNLIKELY |  | M | chore(studio-deps-dev)(deps-dev): bump postcss from 8.5.29 to 8.5.30 i | no engine/src/main change: studio |
| 93 | 5b8d1c5a01 | 2026-10-19 | UNLIKELY |  | M | chore(studio-deps-dev)(deps-dev): bump @types/node from 26.6.4 to 26.6 | no engine/src/main change: studio |
| 94 | d8c2b2a276 | 2026-10-19 | UNLIKELY |  | M | chore(studio-deps)(deps): bump apex-commons from 0.8.1 to 0.8.2 in /st | no engine/src/main change: studio |
| 95 | 1fa84a8738 | 2026-10-19 | UNLIKELY |  | M | chore(studio-deps-dev)(deps-dev): bump caniuse-lite from 1.0.30001815  | no engine/src/main change: studio |
| 96 | dc9e864cc9 | 2026-10-19 | UNLIKELY |  | M | chore(studio-deps)(deps): bump the security-critical group in /studio  | no engine/src/main change: studio |
| 97 | 96342ae514 | 2026-10-19 | UNLIKELY |  |  | fix(#10326): a users-file reload that cannot load the file keeps the u | no engine/src/main change: server |
| 98 | b6e4bdb460 | 2026-10-19 | UNLIKELY |  |  | fix(#10330): custom-distribution image runs as 1000:1000 like the offi | no engine/src/main change: package/server |
| 99 | 44f29bcb5d | 2026-10-19 | UNLIKELY |  |  | docs(readme): add Java CI - test badge to the test status table (#1036 | no engine/src/main change: README.md |
| 100 | a945e0411e | 2026-10-19 | POSSIBLE |  |  | perf(#10334): a UNIQUE index over a populated type takes the sorted bu | DatabaseContext, GlobalConfiguration (per-thread context) |
| 101 | e99aadbaef | 2026-10-19 | POSSIBLE |  |  | fix(#10194,#10264,#10269): UPDATE SET reads the row as it was, explici | BinarySerializer, LocalDatabase, TransactionContext (record (de)serializer) |
| 102 | 9b7d0dc24c | 2026-10-19 | UNLIKELY |  |  | feat(studio): Add Index dialog offers the sorted build mode (#10363) ( | no engine/src/main change: studio |
| 103 | f5b6f7d0fb | 2026-10-19 | POSSIBLE |  |  | perf(#10234, #10218): WAL files and housekeeping on demand, HTTP opens | GlobalConfiguration, TransactionManager, WALFile (config defaults) |
| 104 | 93a5d3b7ee | 2026-10-19 | UNLIKELY |  |  | docs(readme): replace broken starchart.cc stargazers chart with star-h | no engine/src/main change: README.md |
| 105 | 00b5c25608 | 2026-10-19 | POSSIBLE |  |  | fix(#10350): algorithms read a Graph Analytical View from one pinned s | DenseNodeIdProvider, GraphTraversalProvider (GAV id provider) |
| 106 | d21784c4d8 | 2026-10-20 | UNLIKELY |  |  | fix(server): reject malformed begin payloads (#10345) | no engine/src/main change: server |
| 107 | a26f6bf014 | 2026-10-19 | POSSIBLE |  |  | perf(cypher): seek the index for WHERE n.prop IN <list> on the legacy  | MatchNodeStep: IN-list index seek on the legacy MATCH path (no IN in this query) |
| 108 | ea180479d7 | 2026-10-19 | UNLIKELY | yes |  | fix(schema): refuse a taken bucket before CREATE TYPE registers the ty | engine code off this path: index/TypeIndex.java, schema/LocalDocumentType.java, schema/LocalSchema.java |
| 109 | 4e9495b32a | 2026-10-19 | UNLIKELY |  |  | fix(#10382): a refused sorted UNIQUE index build names the duplicate k | engine code off this path: index/lsm, schema/TypeIndexBuilder.java |
| 110 | b061c8904a | 2026-10-19 | LIKELY |  |  | fix(#10384, #10385, #10386, #10388): plugin routes answer HEAD and ref | OpenCypherQueryEngine + IsolationLevels/BeginStatement: per-statement entry path |
| 111 | 22f68fadd6 | 2026-10-20 | UNLIKELY |  |  | fix(#10423): register spatial4j reflective constructors in the native  | no engine/src/main change: engine/native |
| 112 | 74282bfd9e | 2026-10-19 | POSSIBLE | yes |  | fix(#10420, #10412, #10267): a sub-index names the type owning its buc | GlobalConfiguration (config defaults) |
| 113 | 58e00054b1 | 2026-10-19 | POSSIBLE | yes |  | fix(#10378, #10379, #10380): text functions and size() count character | ComparisonExpression, LocalDatabase, TransactionContext (Cypher expression eval) |
| 114 | 8173cc6c43 | 2026-10-20 | POSSIBLE |  |  | fix(#10372): sealed store read-lock entry points no longer retry on th | PaginatedComponentFile (page file IO) |
| 115 | 0f9ceadcc2 | 2026-10-20 | UNLIKELY |  |  | fix(#10390): mongodbw tags every MongoBackend entry point, census pins | no engine/src/main change: mongodbw/server |
| 116 | 77675e1b56 | 2026-10-20 | UNLIKELY |  |  | fix(#10387): the custom-distribution image declares the same five volu | no engine/src/main change: package/server |
| 117 | dfb8b08201 | 2026-10-20 | UNLIKELY |  |  | fix(#10383): groups and API-token reloads keep what is in force and ne | no engine/src/main change: server |
| 118 | ffa66aba61 | 2026-10-20 | POSSIBLE |  |  | fix(#10377): striped edge-list iterators support remove(), CHECK DATAB | InterleavedIterator/MultiIterator remove() support: striped lists only |
| 119 | 8fde3cf4dd | 2026-10-20 | POSSIBLE |  |  | fix(#10375): an iterator removal excludes the segment's page from the  | ResettableIteratorBase/EdgeLinkedList: iterator removal path (updateRewrittenSegment), write side |
| 120 | aeb1e8ddee | 2026-10-20 | UNLIKELY |  |  | fix(#10374): self-dial probe covers every gRPC channel Ratis holds for | no engine/src/main change: ha-raft/native |
| 121 | 49573bbcf5 | 2026-10-20 | UNLIKELY |  |  | docs(bolt): refresh driver compatibility matrix [skip ci] | no engine/src/main change: bolt |
| 122 | 7e4e6b41fe | 2026-10-20 | UNLIKELY |  |  | Update Python bindings from humemai/arcadedb-embedded-python (2026-10- | no engine/src/main change: bindings |
| 123 | f96118f958 | 2026-10-20 | UNLIKELY |  |  | fix(native): add swap on the Linux legs so native-image stops killing  | no engine/src/main change: .github |
| 124 | c83c6be63a | 2026-10-20 | UNLIKELY |  |  | fix(#10389): the e2e assert-unconditionally guard counts an expect by  | no engine/src/main change: studio |
| 125 | c8712bbcd9 | 2026-10-20 | UNLIKELY | yes |  | fix(#10342, #10381, #10398, #10391): TIMESERIES samples can be deleted | engine code off this path: engine/timeseries, query/sql, database/async |
| 126 | c835d683b9 | 2026-10-20 | LIKELY |  |  | fix(#10415, #10368, #10369, #10411): one view snapshot per statement,  | CypherExecutionPlan + ResettableIteratorBase/EdgeLinkedList/StripedEdgeList + GraphViewPins: one view snapshot |
| 127 | 7d8b472e9e | 2026-10-20 | POSSIBLE |  |  | fix(#10407, #10406, #10416): RESTORE VERTEX and CHECK DATABASE FIX reb | GraphEngine, LocalDatabase, TransactionContext (graph engine (edge list ops)) |
| 128 | 03635fd1fb | 2026-10-20 | POSSIBLE | yes |  | fix(#10392, #10394, #10395): IN-list seek order pinned and visible to  | MatchNodeStep: IN-list seek order (no IN in this query) |
| 129 | 1f9bb7f059 | 2026-10-20 | UNLIKELY |  |  | test(ci) (#10454): run HA resilience and load suites against the nativ | no engine/src/main change: .github/docs/e2e-ha/load-tests |
| 130 | 7b263ae3d3 | 2026-10-20 | POSSIBLE |  |  | fix(#10441): ts.timeBucket() accepts Cypher datetime/localdatetime/dat | CypherASTBuilder, CypherExpressionBuilder (Cypher parse) |
| 131 | 216ca67261 | 2026-10-20 | LIKELY |  |  | fix(#10440): a Cypher pattern naming a time-series type fails instead  | CypherExecutionPlanner TimeSeriesPatternGuard + MatchNodeStep + Labels: extra check per pattern label (plan ti |
| 132 | bb18f781c1 | 2026-10-20 | UNLIKELY |  |  | fix(#10439): shortestPath() maxDepth bounds the edges on the path, not | engine code off this path: function/sql, query/opencypher |
| 133 | ae9ddb364b | 2026-10-20 | UNLIKELY |  |  | fix(#10438): a vector index created in the writing transaction covers  | engine code off this path: query/sql, schema/LocalDocumentType.java, schema/Schema.java |
| 134 | 179118b863 | 2026-10-20 | UNLIKELY |  |  | feat(#10404): one ReloadableSecurityArtifact for the users, groups and | no engine/src/main change: server |
| 135 | f336af2e3c | 2026-10-20 | UNLIKELY |  |  | fix(#10402): the compose quickstart mounts a named volume on every dir | no engine/src/main change: docker-compose.yml/docs/native/server |
| 136 | b4a6cb68a5 | 2026-10-20 | UNLIKELY |  |  | fix(#10403): the groups watcher keeps a replicated document whose writ | no engine/src/main change: server |
| 137 | 93a19b70e7 | 2026-10-20 | UNLIKELY |  |  | fix(#10451): the users watcher keeps a replicated user list whose writ | no engine/src/main change: server |
| 138 | 796370558b | 2026-10-20 | UNLIKELY |  |  | fix(#10452): the Kubernetes StatefulSet keeps config and backups on it | no engine/src/main change: package/server |
| 139 | 194b9e35ad | 2026-10-20 | POSSIBLE |  |  | fix(#10450): an index build joins the caller's transaction only when i | TransactionContext (transaction state, read path touches) |
| 140 | 66e6cadca0 | 2026-10-20 | UNLIKELY | yes |  | fix(#10442): Gremlin, GraphQL and MongoDB QL no longer answer nothing  | no engine/src/main change: graphql/gremlin/mongodbw |
| 141 | 6c6d05d406 | 2026-10-20 | POSSIBLE | yes |  | fix(#10373,#10371,#10370): remote newEdge veto, refused catalog querie | GraphEngine (graph engine (edge list ops)) |
| 142 | 107b1b2783 | 2026-10-20 | POSSIBLE | yes |  | fix(#10147,#10149,#10159): one schema entry per CREATE TYPE, ghost-awa | GraphTraverser (traversal helper) |
| 143 | ba9ec1450c | 2026-10-20 | POSSIBLE |  |  | fix(#10376,#10397): a deleted lightweight twin takes one twin out of t | IncomingEdgeLookup, UnidirectionalEdgeChanges (edge lookup) |
| 144 | 890a7f4797 | 2026-10-20 | POSSIBLE |  |  | fix(#10448, #10435, #10434, #10433, #10305): numeric list/map equality | BinaryComparator, WhereClause (value comparison) |
| 145 | 3bcf7fb85a | 2026-10-20 | POSSIBLE | yes |  | fix(#10476, #10473, #10471): insert into a TIMESERIES collection, the  | DenseNodeIdProvider, GAVFusedChainOperator, GraphTraversalProvider (GAV id provider) |
| 146 | e726b3d534 | 2026-10-20 | UNLIKELY |  |  | fix(#10484, #10485, #10486, #10487): text functions read characters, S | engine code off this path: function/text, database/async, engine/timeseries |
| 147 | 83c93e6d84 | 2026-10-20 | POSSIBLE |  |  | fix(#10488, #10489, #10490, #10491): nested numeric params, DATETIME o | TransactionContext (transaction state, read path touches) |
| 148 | 7691ae7571 | 2026-10-20 | POSSIBLE | yes |  | fix(#10483, #10482, #10478): JSONL round trip of typed links, edge con | GraphEngine, LocalDatabase, TransactionContext (graph engine (edge list ops)) |
| 149 | 0efb8be908 | 2026-10-21 | POSSIBLE |  |  | fix(#10446): the low-ram profile keeps its page cache size through the | GlobalConfiguration (config defaults) |
| 150 | 7050ef7978 | 2026-10-21 | POSSIBLE |  |  | perf(#10499): Redis pipelining, in-memory keys skip the admission gate | GlobalConfiguration, LocalDatabase, MutablePage, PageManager (config defaults) |
| 151 | 635fa9acb5 | 2026-10-21 | UNLIKELY |  |  | fix(#10464): mongodbw deletes TIMESERIES samples by time range and tag | no engine/src/main change: mongodbw |
| 152 | 2a493486a3 | 2026-10-21 | POSSIBLE |  |  | fix(#10462): HA derives its cluster token from rootPasswordPath, and t | GlobalConfiguration (config defaults) |
| 153 | 65f93c5599 | 2026-10-21 | UNLIKELY |  |  | fix(#10460): the users watcher no longer publishes a file read before  | no engine/src/main change: server |
| 154 | 3d2bed3a13 | 2026-10-21 | UNLIKELY |  |  | fix(#10465): Issue5606BuilderStateCarryOverTest treats builtInCallerTr | no engine/src/main change:  |
| 155 | 046db7b20e | 2026-10-21 | POSSIBLE | yes |  | fix(#10466): the sorted index build is refused only by pending writes  | DatabaseContext, GlobalConfiguration (per-thread context) |
| 156 | 7eefe420dc | 2026-10-21 | UNLIKELY |  |  | chore(studio-deps-dev)(deps-dev): bump watchpack in /studio (#10276) [ | no engine/src/main change: studio |
| 157 | 38837a4a18 | 2026-10-21 | UNLIKELY |  |  | build(deps): bump the github-actions group with 5 updates (#10292) [sk | no engine/src/main change: .github |
| 158 | 2eed9d4a93 | 2026-10-21 | UNLIKELY | yes |  | add security check to reviewer (#10511) [skip ci] | no engine/src/main change: .github |
| 159 | 502d1950e7 | 2026-10-21 | UNLIKELY |  |  | chore(k8s): remove the plain StatefulSet example, the Helm chart is th | no engine/src/main change: REUSE.toml/k8s/package/server |
| 160 | 6f09585b23 | 2026-10-21 | POSSIBLE |  |  | fix(#10495, #10498, #10463): pg type lookups answered from PostgresTyp | GraphTraverser, IncomingEdgeLookup, SelfLoops (traversal helper) |
| 161 | 8a9d936e40 | 2026-10-21 | UNLIKELY |  |  | fix(#10417, #10421, #10428): text distance functions compare character | engine code off this path: function/text, query/sql, engine/timeseries |
| 162 | 8b93bb7ee2 | 2026-10-21 | LIKELY |  |  | fix(#10349, #10309): lazy Gremlin neighbor expansion, always-empty fil | ResettableIteratorBase.walkable(): per edge-list walk, segment.getDatabase() cast, getTransactionIfExists() an |
| 163 | 1ba42268e8 | 2026-10-21 | POSSIBLE |  |  | review: register procedure rows from the step, tidy CallStep and Graph | GraphEngine (graph engine (edge list ops)) |
| 164 | 5f16fa5409 | 2026-10-21 | LIKELY |  |  | fix(#10541, #10537, #10535): an index lookup of a value the property c | AnchorSelector + NodeIndexSeek + Labels + BinaryComparator: start-node choice and index seek (no index in this |
| 165 | 09ac837288 | 2026-10-21 | POSSIBLE |  |  | fix(#10525, #10526, #10527, #10528, #10524): group patterns reach ever | CypherExpressionWalker, CypherSemanticValidator (Cypher AST walk) |
| 166 | a5661e9176 | 2026-10-21 | UNLIKELY |  |  | fix(#10514): PRODUCT quantization searches with its PQ codes, writes a | engine code off this path: query/select, index/vector, function/sql |
| 167 | c2703141be | 2026-10-21 | POSSIBLE |  |  | fix(#10543): INT8/BINARY vector graph build keeps the quantized rows i | GlobalConfiguration (config defaults) |
| 168 | 416a64a1e8 | 2026-10-21 | UNLIKELY |  |  | fix(#10536): the server seeds an empty configuration directory with th | no engine/src/main change: server |
| 169 | ae1d02ffa6 | 2026-10-21 | UNLIKELY |  |  | fix(#10533, #10532, #10531, #10534, #10529): wire protocols honour the | no engine/src/main change: README.md/bolt/gremlin/grpcw |
| 170 | fb6d4c0e68 | 2026-10-21 | LIKELY |  |  | fix(#10512, #10513, #10515): batch-boundary sensitive writes after a r | CypherExecutionPlan planner pass, RowAliases/TraversalPath/AggregationStep: write-after-read handling (SET pat |
| 171 | 564fcc964f | 2026-10-21 | POSSIBLE | yes |  | perf(#10509): group commit writes the WAL outside the commit locks, on | GlobalConfiguration, LockManager, MutablePage, TransactionContext (config defaults) |
| 172 | 4cb62b859b | 2026-10-22 | UNLIKELY |  |  | feat(#10554): bundle the seeded configuration defaults in the server j | no engine/src/main change: native/server |
| 173 | 8648175756 | 2026-10-22 | LIKELY |  |  | perf(#10548): a distinct-endpoint variable-length hop walks a ready Gr | CypherOptimizer/CypherExecutionPlan/PhysicalPlan: var-length push-down rule evaluated at plan time for every M |
| 174 | 91810becd4 | 2026-10-22 | LIKELY |  |  | fix(#10520): a vertex delete skips only the self-loops its outgoing wa | EdgeIterator.next(): new deletedSelfLoops null check and nextVertexRID comparison per entry; ResettableIterato |
| 175 | 54f1c391fa | 2026-10-22 | POSSIBLE |  |  | fix(#10547): GraphBatch parallelFlush splits a bucket's edges across t | LocalBucket, TransactionContext (bucket record read/slot logic) |
| 176 | 2eb829b7ec | 2026-10-22 | UNLIKELY |  |  | fix(#10530): pin setup-python to 3.13 in the seven steps that lost it  | no engine/src/main change: .github/.pre-commit-config.yaml |
| 177 | a003b96ee4 | 2026-10-22 | UNLIKELY |  |  | fix(#10506): a refused CREATE INDEX cleans its build up inside the sch | engine code off this path: schema/TypeIndexBuilder.java |
| 178 | 088e2e9db8 | 2026-10-22 | LIKELY |  |  | fix(#10182): a grouped count over (a)-[:R]->(a) is not answered by the | CypherExecutionPlan: count shortcut guard for grouped counts; our query ends in count(*) |
| 179 | 3daac72647 | 2026-10-22 | POSSIBLE |  |  | fix(#10507): a READ_ONLY handle writes nothing to the database directo | TransactionManager (tx/WAL manager) |
| 180 | d499b7e9c6 | 2026-10-22 | UNLIKELY |  |  | fix(#10568): a PRODUCT-quantized LSM_VECTOR index with nothing deleted | engine code off this path: index/vector |
| 181 | 4c989d6919 | 2026-10-22 | POSSIBLE |  |  | build(deps): bump jvector from 4.0.1 to 4.0.2, with its native vectori | GlobalConfiguration (config defaults) |
| 182 | 4561131188 | 2026-10-22 | UNLIKELY |  |  | fix(#10539): algo.bfs stops at maxDepth on every path, allocating by w | engine code off this path: query/opencypher, graph/olap |
| 183 | ee04bd202a | 2026-10-22 | POSSIBLE |  |  | perf(engine): a page a transaction keeps appending to keeps a summary  | LocalBucket, MutablePage (bucket record read/slot logic) |
| 184 | c0f96479da | 2026-10-22 | UNLIKELY | yes |  | fix(#10553, #10522, #10426): a held database is UNAVAILABLE on every w | engine code off this path: exception/ErrorCategory.java |
| 185 | 990b2127b1 | 2026-10-22 | POSSIBLE | yes |  | fix(#10523, #10559, #10560): length() counts characters, group pattern | CypherBuiltinFunctions, CypherSemanticValidator (Cypher functions) |
| 186 | 93a5781ed5 | 2026-10-22 | POSSIBLE | yes |  | fix(#10521, #10507, #10346): a failed statement inside a transaction i | GlobalConfiguration, LocalDatabase, MutableEdgeSegment, MutablePage (config defaults) |
| 187 | 4ffa8ca240 | 2026-10-22 | UNLIKELY | yes |  | Hardening: wire-protocol and HTTP authorization, schema changes under  | engine code off this path: query/sql, schema/LocalDocumentType.java, schema/LocalSchema.java |
| 188 | 98263fb1ad | 2026-10-22 | UNLIKELY | yes |  | fix(#10580, #10575): algo.dfs allocates by what it reaches, the schema | engine code off this path: query/opencypher, graph/olap, query/sql |
| 189 | 5387b5716b | 2026-10-22 | POSSIBLE |  |  | fix(#10588, #10589, #10595, #10596): CREATE INDEX beside an open write | BinaryComparator, TransactionContext, TransactionManager (value comparison) |
| 190 | 624c9e5ba9 | 2026-10-22 | UNLIKELY | yes |  | docs(bolt): refresh driver compatibility matrix [skip ci] | no engine/src/main change: bolt |
| 191 | e382db4fbc | 2026-10-22 | POSSIBLE | yes |  | fix(#10612, #10611, #10609): a page with holes keeps a summary of its  | LocalBucket, MutablePage, TransactionContext (bucket record read/slot logic) |
| 192 | 91c537ec00 | 2026-10-22 | POSSIBLE | yes |  | fix(#10590, #10598, #10599, #10605): a refused DROP of a view or an ag | GlobalConfiguration (config defaults) |
| 193 | d8ea9ec589 | 2026-10-22 | POSSIBLE | yes |  | fix(#10607, #10606, #10582): a Result is unwrapped once for every labe | BinarySerializer, BinaryTypes, RidHashSet (record (de)serializer) |
| 194 | 1e0507a522 | 2026-10-23 | UNLIKELY | yes |  | chore: remove the Python bindings, moved to ArcadeData/arcadedb-python | no engine/src/main change: .codacy.yml/.github/.pre-commit-config.yaml/README.md |
| 195 | 3ff2a7ce14 | 2026-10-23 | UNLIKELY | yes |  | fix(#10584): PQ codes record the graph they were built for, and the PR | engine code off this path: index/vector |
| 196 | 04cfdd9693 | 2026-10-23 | UNLIKELY |  |  | fix(#10579): Studio draws its charts with Apache ECharts instead of Ap | no engine/src/main change: .github/ATTRIBUTIONS.md/NOTICE/e2e-studio |
| 197 | 486af00a9f | 2026-10-23 | UNLIKELY |  |  | fix(#10573): the native image serves the whole OpenAPI document, not { | no engine/src/main change: native/server |
| 198 | e1aa2ba9b0 | 2026-10-23 | UNLIKELY |  |  | fix(#10562): the MongoDB protocol serves the instance a restore, a clo | no engine/src/main change: mongodbw |
| 199 | 8c0809cdd3 | 2026-10-23 | UNLIKELY |  |  | fix(#10502): a sample appended behind the watermark of a continuous ag | engine code off this path: engine/timeseries, schema/ContinuousAggregateImpl.java, schema/ContinuousAggregateR |
| 200 | a7d2a3e9cb | 2026-10-23 | UNLIKELY |  |  | docs(bolt): refresh driver compatibility matrix [skip ci] | no engine/src/main change: bolt |
| 201 | 887b921692 | 2026-10-23 | POSSIBLE |  |  | fix(#10569): a refused replacing CREATE INDEX restores the replaced in | FileManager (file manager) |
| 202 | 1bfa7fecf0 | 2026-10-23 | POSSIBLE |  |  | fix(#10617): a placeholder pointer is written only into a slot that ca | LocalBucket (bucket record read/slot logic) |
| 203 | a9d0dd382e | 2026-10-23 | UNLIKELY |  |  | feat(#10581): the native image states its CPU baseline (-march) instea | no engine/src/main change: .github/docs/native |
| 204 | a96c0683e2 | 2026-10-23 | UNLIKELY |  | M | chore(studio-deps-dev)(deps-dev): bump fast-uri from 3.1.8 to 3.1.9 in | no engine/src/main change: studio |
| 205 | 53fde9d0af | 2026-10-23 | UNLIKELY |  | M | chore(studio-deps-dev)(deps-dev): bump caniuse-lite from 1.0.30001816  | no engine/src/main change: studio |
| 206 | 69e7795609 | 2026-10-23 | UNLIKELY |  | M | chore(studio-deps)(deps): bump cytoscape from 3.34.3 to 3.34.4 in /stu | no engine/src/main change: studio |
| 207 | f689c894c3 | 2026-10-23 | POSSIBLE |  | M | build(deps): bump com.fasterxml.jackson:jackson-bom from 2.22.3 to 2.2 | jackson bump |
| 208 | c784fc6178 | 2026-10-23 | UNLIKELY |  | M | build(deps): bump org.jboss.threads:jboss-threads from 3.10.1 to 3.11. | jboss-threads (server) |
| 209 | 5b42fdc9ce | 2026-10-23 | UNLIKELY |  | M | chore(studio-deps)(deps): bump swagger-ui-dist from 5.33.2 to 5.34.0 i | no engine/src/main change: studio |
| 210 | ad9b8f154e | 2026-10-23 | UNLIKELY |  | M | chore(studio-deps-dev)(deps-dev): bump watchpack from 2.6.1 to 2.6.3 i | no engine/src/main change: studio |
| 211 | 331ebee921 | 2026-10-23 | UNLIKELY |  | M | chore(studio-deps-dev)(deps-dev): bump electron-to-chromium from 1.5.4 | no engine/src/main change: studio |
| 212 | f063fef623 | 2026-10-23 | UNLIKELY |  | M | chore(studio-deps-dev)(deps-dev): bump the build-tools group across 1  | no engine/src/main change: studio |
| 213 | 6d92c130de | 2026-10-23 | UNLIKELY |  | M | build(deps): bump github.com/ebitengine/purego from 0.11.1 to 0.11.2 i | no engine/src/main change: e2e-go |
| 214 | 45d94745a1 | 2026-10-23 | UNLIKELY |  | M | chore(studio-deps-dev)(deps-dev): bump baseline-browser-mapping from 2 | no engine/src/main change: studio |
| 215 | 4d3564ad9d | 2026-10-23 | UNLIKELY |  | M | build(deps): bump anthropics/claude-code-action from 1.0.251 to 1.0.25 | no engine/src/main change: .github |
| 216 | 1f49dfb794 | 2026-10-23 | UNLIKELY |  | M | chore(studio-deps-dev)(deps-dev): bump postcss from 8.5.30 to 8.5.31 i | no engine/src/main change: studio |
| 217 | 39a06a8e01 | 2026-10-23 | UNLIKELY |  | M | chore(studio-deps-dev)(deps-dev): bump browserslist from 4.29.3 to 4.2 | no engine/src/main change: studio |
| 218 | 7a258492fe | 2026-10-23 | UNLIKELY | yes | M | chore(studio-deps)(deps): bump pdfmake from 0.3.11 to 0.3.12 in /studi | no engine/src/main change: studio |
| 219 | 0692340baa | 2026-10-23 | UNLIKELY |  |  | test: PageSnapshotTest allows the commits in flight at the barrier (#1 | no engine/src/main change: engine |
| 220 | ed2a8b10e9 | 2026-10-23 | UNLIKELY |  |  | perf(#10655): PositionalParameter takes its lookup key from a table, n | engine code off this path: query/sql |
| 221 | 57c55015e1 | 2026-10-23 | POSSIBLE |  |  | perf(#10654): PageId.hashCode builds no varargs array and boxes no int | PageId (page cache key) |
| 222 | ad9ebddead | 2026-10-23 | POSSIBLE |  |  | chore(engine): review follow-ups for the bucket insert packed-scan sum | LocalBucket, MutablePage (bucket record read/slot logic) |
| 223 | 7edad98aa6 | 2026-10-23 | UNLIKELY |  |  | fix(#10638): Issue7089NaNTransparentSumAvgTest no longer wipes its own | no engine/src/main change: engine |
| 224 | 9b8e1078a0 | 2026-10-23 | POSSIBLE |  |  | fix(#10637): a small slot on a sealed page borrows the bytes for its p | LocalBucket (bucket record read/slot logic) |
| 225 | db5591736c | 2026-10-23 | UNLIKELY |  |  | fix(#10634): a late-sample record ships to the followers, an unset wat | engine code off this path: engine/timeseries, schema/ContinuousAggregateImpl.java, schema/ContinuousAggregateR |
| 226 | 9dd4111b1b | 2026-10-23 | UNLIKELY |  |  | fix(#10633): a sample appended while a continuous aggregate refreshes  | engine code off this path: schema/ContinuousAggregateImpl.java, schema/ContinuousAggregateRefresher.java |
| 227 | 81e86df440 | 2026-10-23 | UNLIKELY |  |  | fix(#10632): an INSERT into a TIMESERIES type with no transaction open | engine code off this path: query/sql, schema/ContinuousAggregateRefresher.java |
| 228 | 98f15fe171 | 2026-10-23 | UNLIKELY |  |  | fix(#10626): allow Zlib, BlueOak-1.0.0 and Font Awesome's font/icon li | no engine/src/main change: .github/ATTRIBUTIONS.md/CLAUDE.md/studio |
| 229 | 4b66457766 | 2026-10-23 | UNLIKELY |  |  | fix(#10677): a follower applies the aggregate record a delete of seale | no engine/src/main change: ha-raft |
| 230 | c5fc5cbfaf | 2026-10-23 | UNLIKELY |  |  | fix(#10676): zoned format() converts LocalDateTime, ZonedDateTime and  | engine code off this path: query/sql, utility/DateUtils.java |
| 231 | d9faba8ca3 | 2026-10-24 | POSSIBLE | yes |  | docs(engine): the cached record count may lag the published pages for  | TransactionContext (transaction state, read path touches) |
| 232 | c5dc1111cc | 2026-10-24 | UNLIKELY |  |  | docs(bolt): refresh driver compatibility matrix [skip ci] | no engine/src/main change: bolt |
| 233 | 26f0bf889b | 2026-10-25 | UNLIKELY |  |  | docs(bolt): refresh driver compatibility matrix [skip ci] | no engine/src/main change: bolt |
| 234 | 722f8fe09e | 2026-10-25 | UNLIKELY |  |  | chore(deps): bump the github-actions group with 5 updates (#10729) | no engine/src/main change: .github |
| 235 | cdf161f4c4 | 2026-10-25 | UNLIKELY |  |  | chore(deps): bump io.micrometer:micrometer-tracing-bom (#10727) | micrometer-tracing BOM |
| 236 | df3c33bdb6 | 2026-10-25 | UNLIKELY |  |  | chore(deps): bump org.jboss.threads:jboss-threads from 3.11.0 to 3.11. | jboss-threads (server) |
| 237 | 24222630f5 | 2026-10-25 | POSSIBLE |  |  | chore(deps): bump at.yawk.lz4:lz4-java from 1.12.0 to 1.12.1 (#10726) | lz4-java bump (compression) |
| 238 | 3eaff3754a | 2026-10-25 | UNLIKELY |  |  | chore(studio-deps-dev)(deps-dev): bump caniuse-lite in /studio (#10717 | no engine/src/main change: studio |
| 239 | b1e7a66b87 | 2026-10-25 | UNLIKELY |  |  | chore(deps-dev): bump serialize-javascript in /studio (#10733) | no engine/src/main change: studio |
| 240 | 55f4ae7904 | 2026-10-25 | UNLIKELY |  |  | chore(deps): bump org.graalvm.buildtools:native-maven-plugin (#10725) | no engine/src/main change: native |
| 241 | a1a09db6c7 | 2026-10-25 | UNLIKELY |  |  | chore(deps): bump github.com/neo4j/neo4j-go-driver/v5 (#10724) | no engine/src/main change: e2e-go |
| 242 | 8aa39ad5d1 | 2026-10-25 | UNLIKELY |  | M | chore(deps): bump micrometer.version from 1.17.1 to 1.17.2 (#10723) [s | no engine/src/main change: metrics |
| 243 | 8677df8830 | 2026-10-25 | UNLIKELY |  | M | chore(deps-dev): bump undici from 8.11.2 to 8.12.3 in /e2e-js (#10732) | no engine/src/main change: e2e-js |
| 244 | dbdd61dde9 | 2026-10-25 | UNLIKELY |  | M | chore(deps-dev): bump undici from 8.11.2 to 8.12.3 in /e2e-studio (#10 | no engine/src/main change: e2e-studio |
| 245 | 4ecc6c32f9 | 2026-10-25 | POSSIBLE |  | M | chore(deps): bump io.micrometer:micrometer-core from 1.17.1 to 1.17.2  | micrometer-core (engine pool metrics) |
| 246 | b20111908b | 2026-10-25 | UNLIKELY |  | M | chore(studio-deps-dev)(deps-dev): bump postcss-selector-parser from 7. | no engine/src/main change: studio |
| 247 | d38f3a02c3 | 2026-10-25 | UNLIKELY |  | M | chore(studio-deps-dev)(deps-dev): bump node-releases from 2.0.59 to 2. | no engine/src/main change: studio |
| 248 | 611f3e0ff8 | 2026-10-25 | UNLIKELY |  | M | chore(studio-deps-dev)(deps-dev): bump electron-to-chromium from 1.5.4 | no engine/src/main change: studio |
| 249 | 9b7cd9a5eb | 2026-10-26 | UNLIKELY |  |  | chore: CITATION.cff validates against CFF 1.2.0 (drop the unsupported  | no engine/src/main change: CITATION.cff |
| 250 | 888b83c926 | 2026-10-26 | UNLIKELY | yes |  | docs(bolt): refresh driver compatibility matrix [skip ci] | no engine/src/main change: bolt |
