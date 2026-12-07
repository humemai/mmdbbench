# Regression watch short sweep: 888b83c926 (A) against 07c0cc742b (B)

Scored 2026-11-05 10:54:25. Ratio is B/A on every figure (all are lower-is-better): above 1, the newer upstream build is slower. A figure is a REGRESSION only with >= 10 clean pairs, no collision, a 95% CI above 1 and a median ratio >= 1.05; fewer pairs or a collision is WEAK (rerun, never a finding).

16 figures: 5 REGRESSION, 0 IMPROVED, 11 FLAT, 0 WEAK.

## Regressions
- watch-lookup jdk25: ('RESULT Cypher lookup first pass <N> ms #0', 0, 'ms') ratio 1.158 [1.081, 1.262] (11 clean pairs)
- watch-lookup jdk25: ('RESULT Cypher lookup warm median latency <N> us #0', 0, 'us') ratio 1.127 [1.110, 1.147] (11 clean pairs)
- watch-lookup jdk25: ('RESULT Cypher lookup warm passes median <N> ms #0', 0, 'ms') ratio 1.127 [1.107, 1.153] (11 clean pairs)
- watch-vector jdk25: ('RESULT vector search top-<N> p<N> <N> ms #0', 0, 'ms') ratio 1.246 [1.109, 1.377] (10 clean pairs)
- watch-vector jdk25: ('RESULT vector search top-<N> total of <N> <N> ms #0', 0, 'ms') ratio 1.245 [1.159, 1.395] (10 clean pairs)

## Improved
- none

## Weak (rerun)
- none

## Flat
11 figures: CI inside 1 or ratio under 1.05.

## Trigger
130 hot-path commit(s) since 888b83c926 (trigger hot):
3dfb904e0d Improved full-text search and statistics with per-type security
8eb68b7d68 fix(#10622): a bounded algo.dfs reports every node within maxDepth, whatever order the edges are rea
13a4ab6b04 fix(#11201): waitCompletion() goes around again only for the cascades of work submitted before it be
e3e9ef6ebc feat(#11000): opt-in setting makes the chunk-chain link writers store -(position + 1) (#10949) (#112
2ea8591203 fix(#11230): an opaque map write that can rewrite a MATCH lookup key waits for the MATCH of every ro
a0f3ff9198 fix(#11250): quarantine and resync a database whose crash recovery did not complete (#11259) [skip c
450dfeaf32 fix(#11257): HA followers answer sparse postings the leader has not sealed, and a new leader keeps t
4d4b2d4b5c feat: REBUILD INDEX and CHECK DATABASE FIX rebuild LSM_VECTOR indexes in place (#11268)
8ec983d4e9 feat: REBUILD INDEX and CHECK DATABASE FIX rebuild full-text, geo and hash indexes in place (#11266)
71890c3398 fix: crash durability of vector and sparse index writes, HA compaction published before it is persis
9a07378bf0 fix(#11219): a SQL MATCH whose index is dropped before the first row is planned again, as a SELECT i
9d046a3ea2 test: the WAL rotation hook drops only a WAL whose pages reached the disk, as the timer does (#11244
4e4cf2f637 fix: a parallel scan fails with the error its unit raised, whichever thread scanned it (#11245)
559609498b fix(#11206): MOVE VERTEX to a bucket another type owns moves the vertex to that type (#11235)
443ad3e8bc fix: REBUILD INDEX rebuilds an LSM_TREE index in place, blocks no other type and survives a crash (#
d42b0a45bb fix: a user's resultSetLimit and readTimeout apply to that user's execution only (#11248)
fce9f92ffe fix(#11234): a walk of an edge list goes on past the segments its own transaction deleted (#11242)
98aa02ccd4 fix(#11173): a MATCH filter reads the graph before a later write of the key it filters on (#11228) [
28e0bbacfe fix(#11141): putBatch derives the dimensions from held vectors before a batch sizes the index (#1122
23635edb41 fix(#11211, #11197, #11206): Cypher type errors are client errors, bytecode schema-walk census over
614090f38f fix(#11212): the async executor counts as idle once waitCompletion() returns (#11217)
62e2e4f9e7 fix(#11192): a GAV compaction checks a change delivered after its swap against what its scan read (#
a759a28f3d feat(#11137): SEARCH_INDEX_MORE, search tools and schema:indexes resolve the logical multi-type inde
0852a3d6c5 fix(#11152): WARN on unrepairable WAL chain gaps in crash recovery, cover non-dictionary pages (#111
2995b85004 fix(#11142): CHECK DATABASE reports and FIX prunes adjacency entries of a dropped edge type (#11159)
1188038a85 fix(#11155): async waitCompletion() returns under a steady producer: it goes around again only for c
dca7a0e6bf fix(#11187): MATCH planning survives a concurrent DROP INDEX, a fenced database keeps its non-WAL pa
289ef95608 Improved security of wire-protocol connections and schema listings (#11185)
633f9c395a fix(#11004, #11005): projected property values survive a later write of the same key; CALL IN TRANSA
2305f96835 fix(#11020, #11022, #11023): backing types written by their refresh only, narrowing census over the
abb9a6d629 fix(#11024, #11025, #11028, #11035): write-now update classification, one DATE number reading, empty
d8a3c34724 fix(#11151): crash recovery repairs torn pages whose earlier versions are still in the WAL (#11153)
4bc577f11c fix(#10923): DROP TYPE refuses an edge type that still has lightweight edges (#11143)
79ff674e67 fix(#11145, #11146, #11051, #11029): labelpropagation seeds, personalizedPageRank direction/weights,
8e3db119bd perf(#11149): arcadedb.fileSync skips every fsync, off in the unit-test lanes (#11150)
c65ba9aac5 fix(#11144): algo.hashgnn no longer answers all-zero or identical vectors (#11147)
0cc1774ddc fix(#11131): @type answers off a row that wraps no record, ORDER BY @type orders, $var.@type/@rid re
13d9fb3bee fix(#10987): a read that meets freed tails behind an intact head reports the record deleted (#11140)
36fdc9a816 test(#10993): LSM_VECTOR index sized on its first vector under HA and with PRODUCT quantization (#11
262693cace fix(#11016): Cypher projection rows carry a type hint for non-finite values (#11135) [skip ci]
...
