# Regression watch full sweep: 0f3bb2238c (A) against 7b587f73bf (B)

Scored 2026-11-29 18:36:57. Ratio is B/A on every figure (all are lower-is-better): above 1, the newer upstream build is slower. A figure is a REGRESSION only with >= 10 clean pairs, no collision, a 95% CI above 1 and a median ratio >= 1.05; fewer pairs or a collision is WEAK (rerun, never a finding).

41 figures: 4 REGRESSION, 7 IMPROVED, 30 FLAT, 0 WEAK.

## Regressions
- gavlifecycle jdk25: ('RESULT OFF mutated after reopen status at check STALE READY after <N> ms | answer ok | first <N> ms, second  ratio 1.059 [1.022, 1.098] (10 clean pairs)
- gavplancache jdk25: ('RESULT after READY again: <N> ms <N> ms <N> ms <N> ms <N> ms <N> ms #0', 0, 'ms') ratio 1.079 [1.026, 1.270] (11 clean pairs)
- gavplancache jdk25: ('RESULT after READY again: <N> ms <N> ms <N> ms <N> ms <N> ms <N> ms #1', 1, 'ms') ratio 1.054 [1.026, 1.250] (11 clean pairs)
- gavplancache jdk25: ('RESULT after READY again: <N> ms <N> ms <N> ms <N> ms <N> ms <N> ms #1', 4, 'ms') ratio 1.154 [1.026, 1.237] (11 clean pairs)

## Improved
- lsqbq4q7 jdk25: ('q<N> n=<N> median <N> ms min <N> ms #0', 1, 'ms') ratio 0.937 [0.894, 0.951] (11 clean pairs)
- lsqbq4q7 jdk25: ('q<N> n=<N> median <N> ms min <N> ms #1', 0, 'ms') ratio 0.935 [0.921, 0.950] (11 clean pairs)
- lsqbq4q7 jdk25: ('q<N> n=<N> median <N> ms min <N> ms #1', 1, 'ms') ratio 0.936 [0.924, 0.948] (11 clean pairs)
- lsqbq4q7 jdk25: ('q<N>_one_pattern n=<N> median <N> ms min <N> ms #0', 0, 'ms') ratio 0.930 [0.888, 0.939] (11 clean pairs)
- lsqbq4q7 jdk25: ('q<N>_one_pattern n=<N> median <N> ms min <N> ms #0', 1, 'ms') ratio 0.928 [0.899, 0.936] (11 clean pairs)
- lsqbq4q7 jdk21: ('q<N> (view) n=<N> median <N> ms min <N> ms #0', 1, 'ms') ratio 0.888 [0.800, 0.986] (11 clean pairs)
- gavlsqbshape jdk25: ('TIME gav+msg replyknows nogav <N> ms view <N> ms ratio <N> #0', 1, 'ms') ratio 0.795 [0.774, 0.855] (11 clean pairs)

## Weak (rerun)
- none

## Flat
30 figures: CI inside 1 or ratio under 1.05.

## Trigger
548 hot-path commit(s) since 0f3bb2238c (trigger 26.12.1):
247fe0d1c4 fix(#13572): a read of the own page image made before any concurrent commit no longer refuses the pa
33c5d9aef2 fix(#13621): openCypher walks a multi-hop pattern back from its bound last node (#13671) [skip ci]
64a068a536 fix(#13622): seek the uncorrelated start of a pattern comprehension and bound its walk by the comman
23a08506f9 fix(#13653): read the rows of a per-row CALL subquery that reads the graph before a DELETE applies t
c3cbd52e85 fix(#13574): a WHERE on a shortestPath() path variable restricts the search, not the one path found
00bd85de2b fix(opencypher): a ZonedDateTime/LocalTime/OffsetTime parameter is the Cypher temporal its literal i
2cab7f3b4b fix(#13582): id() and elementId() of an entity deleted by the same statement answer the id it had (#
d0561efa23 fix: improved checks in the backup statement (#13658)
96092c9815 fix: improved checks in schema metadata listings (#13651)
db75167881 fix: improved checks in the Postgres catalog expressions (trim of a character set) (#13643)
da8c27c29c fix: improved checks in the file manager (#13642)
233ac749da fix: improved checks in SQL command execution (#13638)
16e37767fa fix(#12957): algo.pagerank, algo.louvain and algo.maxKCut refuse a negative, NaN or infinite edge we
58468d4e7b fix: improved checks in the script and java query engines (#13624)
5989c6561f fix: improved checks in openCypher query execution (#13623)
6e5c58232d fix: improved checks in bucket scans (#13620)
e24095fc48 fix: improved checks in explicit transaction locks (#13619)
f7fcb595d8 fix: improved checks in time series type creation (shard count) (#13610)
1a2328350e fix(#12865): fail a database drop that leaves its files behind (#13609)
90b97f9f3c fix: improved checks in the SQL SLEEP statement (#13606)
5135198784 fix: improved checks in SQL aggregate functions (#13420)
960e467438 fix(#12983): CALL IN TRANSACTIONS refuses a batch size below 1 and clamps one beyond the int range (
009cf4e14e perf(#13005): a transaction starts its per-file maps at 16 slots, not 1024 (#13006)
9dd1c7bdc7 fix(#12981): a MERGE action writes a value of the other numeric kind over a stored one (#13000)
0341be886c fix(#12975): a list literal used as a predicate is refused in every predicate position (#12987)
fb42c20109 fix(#12984): numbersEqual reads the two zeros of a Float pair as one value (#12985)
6738d8bef8 perf(#12979): propertiesOf reads a stored record in one pass, without the name set and the second ma
cd22988192 perf(#12976): a WHERE with an OR that has an unindexed branch is one scan of the type, not one scan
2f9423d2d4 fix(#12960): the left filter of a backwards MATCH walk drops the conditions that read $depth (#12962
31472c3a73 fix(#12945): the pathAlias of a while hop walked from its target is reported from the source to the
253ee4f649 fix(#12943): a MATCH schedule pass that schedules no edge no longer leaves its start visited (#12951
680b97b665 fix(#12936): an indexed DATETIME or DECIMAL comparison answers what the scan answers for a numeric s
84001eb123 fix(#12937): a forward MATCH hop takes the type, bucket and rid the pattern gives its target alias (
94766ff546 fix(#12932): CREATE PROPERTY refuses a collection or embedded declaration that existing stored value
6100b644f2 fix(#12930): ALTER PROPERTY ... NAME refuses a rename that would leave existing records violating th
bc6bad6824 fix(#12921): SQL comparisons of a typed property with a literal answer the same whichever side the l
2cfb8a2864 fix(#12927): algo config options of the wrong type and a negative voteRank topK are refused by name
a1acae4b84 fix(#12914): UPDATE REMOVE l[a..b] removes the range and an index outside the list no longer answers
29794bf7a4 fix(#12916): SQL compound assignment on a map key or list element combines with the current value in
2a07605adc fix(#12904): four caller mistakes answer 4xx instead of 500, and CREATE TRIGGER refuses an SQL body
...
