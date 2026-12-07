# Regression watch short sweep: e0c278a054 (A) against 964f2838e1 (B)

Scored 2026-11-20 10:16:20. Ratio is B/A on every figure (all are lower-is-better): above 1, the newer upstream build is slower. A figure is a REGRESSION only with >= 10 clean pairs, no collision, a 95% CI above 1 and a median ratio >= 1.05; fewer pairs or a collision is WEAK (rerun, never a finding).

16 figures: 0 REGRESSION, 1 IMPROVED, 15 FLAT, 0 WEAK.

## Regressions
- none

## Improved
- watch-vector jdk25: ('RESULT vector search top-<N> total of <N> <N> ms #0', 0, 'ms') ratio 0.869 [0.828, 0.924] (12 clean pairs)

## Weak (rerun)
- none

## Flat
15 figures: CI inside 1 or ratio under 1.05.

## Trigger
156 hot-path commit(s) since e0c278a054 (trigger hot):
964f2838e1 fix(#11731): TRUNCATE reports a record a concurrent transaction deleted after the scan found it as a
4a458ba31d fix(#12558): a wide record is read once per property on the way out: the SQL projection and the Post
e710f472f2 fix(#11715): a far end keyed by an IN-list on a UNIQUE index is sought per key, or the bound end wal
91d66be84f fix(#11738): serialize a row backed by a record in one pass over the record, over HTTP and gRPC (#11
a0135dd1df fix(#11761): a bare node pattern over a null-bound variable cannot match (#12562) [skip ci]
a3c6943e4a test: named fail points in the commit protocol and the record writes, with failure, kill and concurr
669e73f00b fix(#11754): REMOVE through an expression target; SET/REMOVE refresh records held in lists and maps
29bdc6722c fix(#12557): a node pattern that binds every column of a composite index seeks the whole key (#12560
a587b14acb fix(#12527, #12528, #12520, #12518): numeric conversion on non-numeric receivers, MATCH literal copy
27f6ed139e fix(#12544): a search cache sized during a graph build is charged the build's cache (#12555)
fcc52e0f8e fix(native): BACKUP DATABASE keeps Backup.backupDatabase() in the native image (#12556) [skip ci]
46b6d51560 fix(#11815): SQL DROP INDEX IF EXISTS on a missing index changes nothing (#11817) [skip ci]
0556c69647 fix(#11820): openCypher plan text keeps the parentheses of an operand that binds looser (#11821) [sk
c77ed3360f fix(#12522): a node that names no single type is answered by the index of each bucket it reads (#125
d2a22a2ad3 fix(#12511): a vector graph build leaves the search caches' planned heap to them (#12545) [skip ci]
f23e7fe536 fix(#12391): the vector search caches of a database share one heap budget (#12392)
7f127149d8 fix(#12032, #12039): a Graph Analytical View stops serving the edges of a type that left its edge ty
fe841292a0 fix(#12254): read the MATCH to completion before a DETACH DELETE of a node its relationship pattern
d3c23768ba fix(#12101): a schema reload counts the pages the flush has not written yet, so it no longer drops a
ba67c81420 fix(#11684): openCypher FOREACH writes are visible in the same statement through collected lists and
3cffa8c185 fix(#11691): openCypher MERGE applies every repeated ON MATCH SET and ON CREATE SET clause, in order
5deec68dca fix(#11688): openCypher DETACH DELETE marks the relationships bound in the row that it removes with
76f518c9ae test(ha-raft): consolidate the 420 Issue*-named tests into themed classes (#12510)
5fc2bd576b fix compilaton (#12509)
b5442e4dd1 fix(#11767): a bound list of RID strings is a SELECT or TRAVERSE target, as a single bound RID strin
f99f79cc81 fix(#11765): a sub-index judges a vector.neighbors RID filter by the members in its own bucket, not
c1862799f8 fix(#12474): a full-text group excludes its MUST_NOT matches from its own positive matches, as Lucen
883fa1d8c9 perf(#12225): crash recovery checks the WAL chain of a page once, not once per older entry (#12237)
15d9d24b94 fix(#12035): a type rename moves the per-bucket LSM_VECTOR sub-indexes to the new type name (#12053)
e16c1e7dcc fix(#10614): a row written before a later row's label write is answered with the live records (#1248
68814cf31e fix(#11797): CHECK DATABASE FIX and COMPRESS require the updateSchema permission (#12486)
a4e74b64ec fix(#12472): a delete through a record read before a concurrent commit is refused instead of removin
985c49fe8a fix(#11782): a MERGE is refused at commit by a concurrent commit of the same relationship key, not o
6844916662 fix(#11790): a range lookup does not serve a record a concurrent commit moved out of the range (#117
163d9654b3 feat(#12462): a fuzzy term expands to at most fuzzyMaxExpansions terms, ranked as Lucene ranks them
e76b43bd58 fix(#12034): DROP PROPERTY ... FORCE validates everything before it drops anything (#12064)
fd18fce4f1 fix(#12234): label the dictionary of a database that writes fixed-width float arrays, so an older bu
ba4ced9eca fix(#12418): UPSERT is refused on an edge type, as the reference states, instead of writing an edge
d137d1b152 fix(#11921): order a compaction's locally published commit against the leader's validation of other
1e4653a870 fix(#11733): a delete cleans up the index entries of the record as it is now, not as it was read (#1
...
