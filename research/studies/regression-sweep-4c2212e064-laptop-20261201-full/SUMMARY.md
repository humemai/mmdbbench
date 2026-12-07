# Regression watch full sweep: 0f3bb2238c (A) against 4c2212e064 (B)

Scored 2026-12-02 02:57:24. Ratio is B/A on every figure (all are lower-is-better): above 1, the newer upstream build is slower. A figure is a REGRESSION only with >= 10 clean pairs, no collision, a 95% CI above 1 and a median ratio >= 1.05; fewer pairs or a collision is WEAK (rerun, never a finding).

120 figures: 29 REGRESSION, 25 IMPROVED, 66 FLAT, 0 WEAK.

## Regressions
- traversecost jdk25: ('RESULT SQL MATCH maxDepth: <N> p<N> <N> ms answers ok #0', 0, 'ms') ratio 1.114 [1.088, 1.153] (11 clean pairs)
- traversecost jdk25: ('RESULT SQL MATCH while $depth < <N> p<N> <N> ms answers ok #0', 0, 'ms') ratio 1.192 [1.152, 1.231] (11 clean pairs)
- traversecost jdk25: ('RESULT SQL MATCH while, no where p<N> <N> ms differs <N>x (e.g. got <N> want <N>) #0', 0, 'ms') ratio 1.132 [1.095, 1.145] (11 clean pairs)
- watch-sql jdk25: ('RESULT SQL filter count (scan) p<N> <N> ms #0', 0, 'ms') ratio 1.065 [1.018, 1.102] (10 clean pairs)
- watch-lookup jdk25: ('RESULT SQL lookup first pass <N> ms #0', 0, 'ms') ratio 1.116 [1.083, 1.140] (12 clean pairs)
- watch-vector jdk25: ('RESULT vector index build <N> ms #0', 0, 'ms') ratio 1.077 [1.073, 1.094] (12 clean pairs)
- watch-vector jdk25: ('RESULT vector search top-<N> p<N> <N> ms #0', 0, 'ms') ratio 1.088 [1.064, 1.103] (12 clean pairs)
- cypherindexedcount jdk25: ('RESULT cypher count a < <N> median <N> us per call (min <N> max <N>) answer <N> #0', 0, 'us') ratio 1.454 [1.429, 1.467] (11 clean pairs)
- cypherindexedcount jdk21: ('RESULT cypher count a < <N> median <N> us per call (min <N> max <N>) answer <N> #0', 0, 'us') ratio 1.381 [1.369, 1.392] (12 clean pairs)
- minmaxsql jdk25: ('RESULT Cypher count WHERE a < <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms') ratio 1.376 [1.301, 1.443] (12 clean pairs)
- minmaxsql jdk25: ('RESULT Cypher max(a) index p<N> <N> ms <N> check <N> ok #0', 0, 'ms') ratio 1.092 [1.070, 1.142] (12 clean pairs)
- minmaxsql jdk25: ('RESULT Cypher min(a) WHERE a > <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms') ratio 1.195 [1.132, 1.257] (12 clean pairs)
- minmaxsql jdk25: ('RESULT Cypher min(a) index p<N> <N> ms <N> check <N> ok #0', 0, 'ms') ratio 1.153 [1.077, 1.229] (12 clean pairs)
- minmaxsql jdk25: ('RESULT SQL ORDER BY a LIMIT <N> WHERE a > <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms') ratio 1.161 [1.057, 1.208] (12 clean pairs)
- minmaxsql jdk25: ('RESULT SQL a ORDER BY a LIMIT <N> WHERE a > <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms') ratio 1.174 [1.093, 1.270] (12 clean pairs)
- minmaxsql jdk25: ('RESULT index API: entries in [<N> <N>] <N> in p<N> <N> ms; first key > <N>: <N> in p<N> <N> ms #0', 1, 'ms') ratio 1.167 [1.009, 1.381] (12 clean pairs)
- minmaxsql jdk25: ('RESULT max(a) WHERE a < <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms') ratio 1.170 [1.114, 1.196] (12 clean pairs)
- minmaxsql jdk25: ('RESULT min(a) WHERE a > <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms') ratio 1.219 [1.182, 1.246] (12 clean pairs)
- minmaxsql jdk21: ('RESULT Cypher count WHERE a < <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms') ratio 1.441 [1.337, 1.543] (11 clean pairs)
- minmaxsql jdk21: ('RESULT Cypher max(a) index p<N> <N> ms <N> check <N> ok #0', 0, 'ms') ratio 1.104 [1.061, 1.160] (11 clean pairs)
- minmaxsql jdk21: ('RESULT Cypher min(a) index p<N> <N> ms <N> check <N> ok #0', 0, 'ms') ratio 1.180 [1.120, 1.229] (11 clean pairs)
- minmaxsql jdk21: ('RESULT SQL ORDER BY a LIMIT <N> WHERE a > <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms') ratio 1.153 [1.134, 1.276] (11 clean pairs)
- minmaxsql jdk21: ('RESULT SQL a ORDER BY a LIMIT <N> WHERE a > <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms') ratio 1.157 [1.101, 1.296] (11 clean pairs)
- minmaxsql jdk21: ('RESULT max(a) WHERE a < <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms') ratio 1.191 [1.152, 1.200] (11 clean pairs)
- minmaxsql jdk21: ('RESULT min(a) WHERE a > <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms') ratio 1.174 [1.139, 1.215] (11 clean pairs)
- tsfieldpredicate jdk25: ('RESULT floor: double[] loop median <N> ms | <N> ns per candidate sample | <N> counted #0', 0, 'ms') ratio 1.095 [1.045, 1.095] (11 clean pairs)
- tsfieldpredicate jdk25: ('RESULT floor: double[] loop median <N> ms | <N> ns per candidate sample | <N> counted #0', 1, 'ns') ratio 1.125 [1.059, 1.125] (11 clean pairs)
- cypherpointlookupparams jdk25: ('SQL, embedded literal', 0, 'ms') ratio 1.107 [1.084, 1.177] (12 clean pairs)
- lsqbq4q7 jdk21: ('q<N> (view) n=<N> median <N> ms min <N> ms #1', 1, 'ms') ratio 1.141 [1.055, 1.403] (10 clean pairs)

## Improved
- traversecost jdk25: ('RESULT Cypher [*<N>..<N>] count(DISTINCT b) p<N> <N> ms (walk semantics, answer not compared) #0', 0, 'ms') ratio 0.695 [0.687, 0.722] (11 clean pairs)
- watch-lookup jdk25: ('RESULT Cypher lookup first pass <N> ms #0', 0, 'ms') ratio 0.943 [0.901, 0.990] (12 clean pairs)
- watch-lookup jdk25: ('RESULT Cypher lookup warm median latency <N> us #0', 0, 'us') ratio 0.875 [0.855, 0.905] (12 clean pairs)
- watch-lookup jdk25: ('RESULT Cypher lookup warm passes median <N> ms #0', 0, 'ms') ratio 0.880 [0.858, 0.914] (12 clean pairs)
- watch-insert jdk25: ('RESULT bulk insert with a unique index <N> ms #0', 0, 'ms') ratio 0.909 [0.868, 0.946] (11 clean pairs)
- cypherindexedcount jdk25: ('RESULT cypher count a = $p median <N> us per call (min <N> max <N>) answer <N> #0', 0, 'us') ratio 0.920 [0.890, 0.964] (11 clean pairs)
- cypherindexedcount jdk25: ('RESULT sql count a = <N> median <N> us per call (min <N> max <N>) answer <N> #0', 0, 'us') ratio 0.600 [0.590, 0.641] (11 clean pairs)
- cypherindexedcount jdk21: ('RESULT cypher count a = $p median <N> us per call (min <N> max <N>) answer <N> #0', 0, 'us') ratio 0.937 [0.920, 0.962] (12 clean pairs)
- cypherindexedcount jdk21: ('RESULT sql count a = <N> median <N> us per call (min <N> max <N>) answer <N> #0', 0, 'us') ratio 0.637 [0.590, 0.676] (12 clean pairs)
- minmaxsql jdk25: ('RESULT count(*) WHERE a = <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms') ratio 0.559 [0.362, 0.658] (12 clean pairs)
- minmaxsql jdk25: ('RESULT max(a) index p<N> <N> ms <N> check <N> ok #0', 0, 'ms') ratio 0.400 [0.262, 0.585] (12 clean pairs)
- minmaxsql jdk25: ('RESULT min(a) index p<N> <N> ms <N> check <N> ok #0', 0, 'ms') ratio 0.609 [0.597, 0.633] (12 clean pairs)
- minmaxsql jdk21: ('RESULT count(*) WHERE a = <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms') ratio 0.686 [0.403, 0.736] (11 clean pairs)
- minmaxsql jdk21: ('RESULT max(a) index p<N> <N> ms <N> check <N> ok #0', 0, 'ms') ratio 0.523 [0.239, 0.548] (11 clean pairs)
- minmaxsql jdk21: ('RESULT min(a) index p<N> <N> ms <N> check <N> ok #0', 0, 'ms') ratio 0.585 [0.582, 0.592] (11 clean pairs)
- tslastpoint jdk25: ('document ingest+index: <N> s #0', 0, 's') ratio 0.685 [0.676, 0.694] (10 clean pairs)
- lsqbq4q7 jdk25: ('q<N> n=<N> median <N> ms min <N> ms #1', 0, 'ms') ratio 0.930 [0.901, 0.989] (11 clean pairs)
- lsqbq4q7 jdk25: ('q<N> n=<N> median <N> ms min <N> ms #1', 1, 'ms') ratio 0.924 [0.886, 0.965] (11 clean pairs)
- lsqbq4q7 jdk25: ('q<N>_one_pattern n=<N> median <N> ms min <N> ms #0', 0, 'ms') ratio 0.887 [0.868, 0.972] (11 clean pairs)
- lsqbq4q7 jdk25: ('q<N>_one_pattern n=<N> median <N> ms min <N> ms #0', 1, 'ms') ratio 0.884 [0.875, 0.979] (11 clean pairs)
- lsqbq4q7 jdk21: ('q<N>_one_pattern n=<N> median <N> ms min <N> ms #0', 0, 'ms') ratio 0.949 [0.880, 0.995] (10 clean pairs)
- lsqbq4q7 jdk21: ('q<N>_one_pattern n=<N> median <N> ms min <N> ms #0', 1, 'ms') ratio 0.946 [0.883, 0.966] (10 clean pairs)
- gavlsqbshape jdk25: ('TIME gav replyknows nogav <N> ms view <N> ms ratio <N> #0', 0, 'ms') ratio 0.903 [0.838, 0.982] (10 clean pairs)
- gavlsqbshape jdk25: ('TIME gav+msg replyknows nogav <N> ms view <N> ms ratio <N> #0', 0, 'ms') ratio 0.903 [0.838, 0.982] (10 clean pairs)
- gavlsqbshape jdk25: ('TIME gav+msg replyknows nogav <N> ms view <N> ms ratio <N> #0', 1, 'ms') ratio 0.792 [0.741, 0.852] (10 clean pairs)

## Weak (rerun)
- none

## Flat
66 figures: CI inside 1 or ratio under 1.05.

## Trigger
629 hot-path commit(s) since 0f3bb2238c (manual pre-release sweep of main 4c2212e064, 26.12.1 due 2026-12-02; 1322 commits):
4c2212e064 fix(opencypher): parse in two stages (SLL then LL) so a nested searched CASE is not quadr
952802a7e7 fix(#13451): SET n = map and SET e = map also remove the @-prefixed properties (#13455)[s
39820ebbf1 fix(#14065): a label write whose moved vertex took a neighbour's freed RID is refused, no
a38c09c59e fix(#13513): FOREACH over an array value runs the body once per element (#13515)[skip ci]
1a20c87d86 fix(opencypher): answer SHOW PROCEDURES and SHOW FUNCTIONS from the registries (#13541) (
27e21191de fix(#13516): openCypher sum()/stdev()/stdevp() refuse a LIST or MAP operand (#14025)[skip
2831bb4a15 fix(opencypher): keep a WHERE on a named path variable off the anchor scan (#13470) (#134
87532e78b6 fix(#13514): percentileDisc/percentileCont honour DISTINCT (#13517) [skip ci]
88787058c2 fix(#13448): clamp the SIMD cosine similarity to [-1, 1] (#13454)[skip ci]
bff879b0ad fix(#13401): a null FROM or TO of CREATE EDGE is refused with a message, and out('E') CON
e8bc4ca045 feat(#12571): db.index.vector.queryRelationships, and the SEARCH clause binds a relations
3a96f0d174 fix: improved checks in the graph batch loader (buffer sizing) (#13893)
769aaa3d28 feat(#11439): opt-in automatic Graph Analytical View for small graphs (#13991)[skip ci]
79a0952ab1 fix(#13783): rewire lightweight edges in refactor.mergeNodes (#13960)
49bf0f2ea9 feat(#11890): seek the index for IN over a constant list expression such as range() (#139
9445d45317 feat(#11829): db.index.vector.queryNodes accepts efSearch and rerank options (#13970)]ski
1c362d4e37 feat(#13772): SQL LIMIT ALL and FETCH FIRST|NEXT n ROWS ONLY (#13965)
f28cee16df feat(#12344): cache traversal-filter verdicts per target record for one execution (#13964
ad77c90932 fix(opencypher): EXPLAIN of a CALL to a procedure nothing answers is refused with Procedu
76b925d455 fix(#13393): a hop that ends on its label-disjunction anchor keeps every alternative (#13
fa358ab0f3 perf(engine): RidSet allocates its bitmap in pages, only where a RID falls (#13951)
5d55335dc4 fix: improved checks in openCypher query execution (write results) (#13899)
10cdae7942 fix: improved checks in openCypher LOAD CSV options (#13891)
1a12c52bae fix: improved checks in openCypher LOAD CSV reading (#13862)
aa254ca738 fix: improved checks in the Bolt protocol (query admission) (#13837)
faaa1950d4 fix: improved checks in SQL index target reads and deletes (#13829)
d7564dfe3c fix: improved checks in vector search functions (#13823)
8c7a6123bb fix: improved checks in sparse vector search (#13796)
a622a1d164 fix: improved checks in the gRPC time-series write stream (#13637)
b54ff0a61f fix: improved checks in the vector, full-text and hybrid search index lookups (#13614)
b4f3a12904 fix: improved checks in SQL execution plan rendering (#13602)
f4bd2c0cdb fix: improved checks in the graph batch loader (vertex update grant) (#13547)
294f50700f fix: improved checks in Graph Analytical Views (#13428)
705437d4fd fix: improved checks in the query heap estimate (#13416)
0c8fa42e41 fix(#13925): an LSM range cursor walks a mutable page from the same read its seek searche
20984a3006 fix(engine): CHECK DATABASE COMPRESS honours the TYPE and BUCKET scope (#13948)
0b058e9853 perf(#13472): Cypher CONTAINS, ENDS WITH and STARTS WITH are answered by the TEXT index (
54f04e8e18 fix(#13392): MERGE and relationship inline maps compare an integer with a float or BigInt
6a7c3bd472 fix(#13350): REBUILD INDEX drops and creates again an LSM_VECTOR index that lacks bucket
cb946475f6 fix(#13347): a vector search refuses an index that lacks the bucket index of a bucket wit
...
