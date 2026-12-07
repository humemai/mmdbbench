# Regression watch full sweep: 0f3bb2238c (A) against 1527488fb5 (B)

Scored 2026-12-01 13:07:45. Ratio is B/A on every figure (all are lower-is-better): above 1, the newer upstream build is slower. A figure is a REGRESSION only with >= 10 clean pairs, no collision, a 95% CI above 1 and a median ratio >= 1.05; fewer pairs or a collision is WEAK (rerun, never a finding).

120 figures: 29 REGRESSION, 25 IMPROVED, 66 FLAT, 0 WEAK.

## Regressions
- traversecost jdk25: ('RESULT SQL MATCH maxDepth: <N> p<N> <N> ms answers ok #0', 0, 'ms') ratio 1.112 [1.104, 1.136] (12 clean pairs)
- traversecost jdk25: ('RESULT SQL MATCH while $depth < <N> p<N> <N> ms answers ok #0', 0, 'ms') ratio 1.201 [1.170, 1.233] (12 clean pairs)
- traversecost jdk25: ('RESULT SQL MATCH while, no where p<N> <N> ms differs <N>x (e.g. got <N> want <N>) #0', 0, 'ms') ratio 1.147 [1.128, 1.153] (12 clean pairs)
- watch-lookup jdk25: ('RESULT SQL lookup first pass <N> ms #0', 0, 'ms') ratio 1.069 [1.014, 1.164] (12 clean pairs)
- watch-vector jdk25: ('RESULT vector index build <N> ms #0', 0, 'ms') ratio 1.077 [1.071, 1.092] (12 clean pairs)
- cypherindexedcount jdk25: ('RESULT cypher count a < <N> median <N> us per call (min <N> max <N>) answer <N> #0', 0, 'us') ratio 1.440 [1.423, 1.452] (12 clean pairs)
- cypherindexedcount jdk21: ('RESULT cypher count a < <N> median <N> us per call (min <N> max <N>) answer <N> #0', 0, 'us') ratio 1.394 [1.377, 1.408] (12 clean pairs)
- minmaxsql jdk25: ('RESULT Cypher count WHERE a < <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms') ratio 1.403 [1.171, 1.501] (12 clean pairs)
- minmaxsql jdk25: ('RESULT Cypher max(a) WHERE a < <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms') ratio 1.150 [1.023, 1.348] (12 clean pairs)
- minmaxsql jdk25: ('RESULT Cypher max(a) index p<N> <N> ms <N> check <N> ok #0', 0, 'ms') ratio 1.095 [1.061, 1.277] (12 clean pairs)
- minmaxsql jdk25: ('RESULT Cypher min(a) WHERE a > <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms') ratio 1.193 [1.150, 1.294] (12 clean pairs)
- minmaxsql jdk25: ('RESULT Cypher min(a) index p<N> <N> ms <N> check <N> ok #0', 0, 'ms') ratio 1.111 [1.001, 1.299] (12 clean pairs)
- minmaxsql jdk25: ('RESULT SQL ORDER BY a LIMIT <N> WHERE a > <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms') ratio 1.183 [1.134, 1.287] (12 clean pairs)
- minmaxsql jdk25: ('RESULT SQL a ORDER BY a LIMIT <N> WHERE a > <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms') ratio 1.154 [1.042, 1.193] (12 clean pairs)
- minmaxsql jdk25: ('RESULT max(a) WHERE a < <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms') ratio 1.132 [1.115, 1.162] (12 clean pairs)
- minmaxsql jdk25: ('RESULT min(a) WHERE a > <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms') ratio 1.215 [1.132, 1.271] (12 clean pairs)
- minmaxsql jdk21: ('RESULT Cypher count WHERE a < <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms') ratio 1.300 [1.227, 1.389] (11 clean pairs)
- minmaxsql jdk21: ('RESULT Cypher max(a) index p<N> <N> ms <N> check <N> ok #0', 0, 'ms') ratio 1.163 [1.062, 1.174] (11 clean pairs)
- minmaxsql jdk21: ('RESULT Cypher min(a) WHERE a > <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms') ratio 1.087 [1.029, 1.209] (11 clean pairs)
- minmaxsql jdk21: ('RESULT Cypher min(a) index p<N> <N> ms <N> check <N> ok #0', 0, 'ms') ratio 1.167 [1.102, 1.480] (11 clean pairs)
- minmaxsql jdk21: ('RESULT SQL ORDER BY a LIMIT <N> WHERE a > <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms') ratio 1.157 [1.104, 1.209] (11 clean pairs)
- minmaxsql jdk21: ('RESULT SQL a ORDER BY a LIMIT <N> WHERE a > <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms') ratio 1.146 [1.051, 1.171] (11 clean pairs)
- minmaxsql jdk21: ('RESULT max(a) WHERE a < <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms') ratio 1.158 [1.108, 1.170] (11 clean pairs)
- minmaxsql jdk21: ('RESULT min(a) WHERE a > <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms') ratio 1.211 [1.109, 1.243] (11 clean pairs)
- tsfieldpredicate jdk25: ('RESULT floor: double[] loop median <N> ms | <N> ns per candidate sample | <N> counted #0', 0, 'ms') ratio 1.119 [1.095, 1.146] (12 clean pairs)
- tsfieldpredicate jdk25: ('RESULT floor: double[] loop median <N> ms | <N> ns per candidate sample | <N> counted #0', 1, 'ns') ratio 1.125 [1.125, 1.156] (12 clean pairs)
- cypherpointlookupparams jdk25: ('Cypher, embedded literal', 0, 'ms') ratio 1.056 [1.037, 1.082] (12 clean pairs)
- cypherpointlookupparams jdk25: ('SQL, :id parameter', 0, 'ms') ratio 1.190 [1.054, 1.339] (12 clean pairs)
- cypherpointlookupparams jdk25: ('SQL, embedded literal', 0, 'ms') ratio 1.177 [1.113, 1.254] (12 clean pairs)

## Improved
- traversecost jdk25: ('RESULT Cypher [*<N>..<N>] count(DISTINCT b) p<N> <N> ms (walk semantics, answer not compared) #0', 0, 'ms') ratio 0.721 [0.707, 0.730] (12 clean pairs)
- watch-lookup jdk25: ('RESULT Cypher lookup first pass <N> ms #0', 0, 'ms') ratio 0.936 [0.879, 0.996] (12 clean pairs)
- watch-lookup jdk25: ('RESULT Cypher lookup warm median latency <N> us #0', 0, 'us') ratio 0.875 [0.859, 0.893] (12 clean pairs)
- watch-lookup jdk25: ('RESULT Cypher lookup warm passes median <N> ms #0', 0, 'ms') ratio 0.881 [0.861, 0.901] (12 clean pairs)
- watch-insert jdk25: ('RESULT bulk insert with a unique index <N> ms #0', 0, 'ms') ratio 0.895 [0.876, 0.963] (11 clean pairs)
- cypherindexedcount jdk25: ('RESULT cypher count a = $p median <N> us per call (min <N> max <N>) answer <N> #0', 0, 'us') ratio 0.935 [0.902, 0.989] (12 clean pairs)
- cypherindexedcount jdk25: ('RESULT sql count a = <N> median <N> us per call (min <N> max <N>) answer <N> #0', 0, 'us') ratio 0.606 [0.579, 0.628] (12 clean pairs)
- cypherindexedcount jdk21: ('RESULT cypher count a = <N> median <N> us per call (min <N> max <N>) answer <N> #0', 0, 'us') ratio 0.908 [0.830, 0.948] (12 clean pairs)
- cypherindexedcount jdk21: ('RESULT cypher rows a = <N> median <N> us per call (min <N> max <N>) answer <N> #0', 0, 'us') ratio 0.929 [0.890, 0.981] (12 clean pairs)
- cypherindexedcount jdk21: ('RESULT sql count a = <N> median <N> us per call (min <N> max <N>) answer <N> #0', 0, 'us') ratio 0.615 [0.595, 0.645] (12 clean pairs)
- minmaxsql jdk25: ('RESULT count(*) WHERE a = <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms') ratio 0.562 [0.439, 0.606] (12 clean pairs)
- minmaxsql jdk25: ('RESULT max(a) index p<N> <N> ms <N> check <N> ok #0', 0, 'ms') ratio 0.557 [0.499, 0.725] (12 clean pairs)
- minmaxsql jdk25: ('RESULT min(a) index p<N> <N> ms <N> check <N> ok #0', 0, 'ms') ratio 0.605 [0.586, 0.635] (12 clean pairs)
- minmaxsql jdk21: ('RESULT Cypher count WHERE a = <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms') ratio 0.933 [0.915, 0.975] (11 clean pairs)
- minmaxsql jdk21: ('RESULT count(*) WHERE a = <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms') ratio 0.558 [0.404, 0.602] (11 clean pairs)
- minmaxsql jdk21: ('RESULT index API: entries in [<N> <N>] <N> in p<N> <N> ms; first key > <N>: <N> in p<N> <N> ms #0', 1, 'ms') ratio 0.934 [0.899, 0.956] (11 clean pairs)
- minmaxsql jdk21: ('RESULT max(a) index p<N> <N> ms <N> check <N> ok #0', 0, 'ms') ratio 0.516 [0.296, 0.574] (11 clean pairs)
- minmaxsql jdk21: ('RESULT min(a) index p<N> <N> ms <N> check <N> ok #0', 0, 'ms') ratio 0.575 [0.554, 0.592] (11 clean pairs)
- tslastpoint jdk25: ('document ingest+index: <N> s #0', 0, 's') ratio 0.690 [0.674, 0.704] (10 clean pairs)
- lsqbq4q7 jdk25: ('q<N> (view) n=<N> median <N> ms min <N> ms #0', 1, 'ms') ratio 0.897 [0.702, 0.976] (10 clean pairs)
- lsqbq4q7 jdk25: ('q<N> n=<N> median <N> ms min <N> ms #1', 1, 'ms') ratio 0.933 [0.855, 0.987] (10 clean pairs)
- lsqbq4q7 jdk25: ('q<N>_one_pattern n=<N> median <N> ms min <N> ms #0', 0, 'ms') ratio 0.906 [0.827, 0.986] (10 clean pairs)
- lsqbq4q7 jdk25: ('q<N>_one_pattern n=<N> median <N> ms min <N> ms #0', 1, 'ms') ratio 0.924 [0.835, 0.989] (10 clean pairs)
- lsqbq4q7 jdk21: ('q<N> n=<N> median <N> ms min <N> ms #0', 0, 'ms') ratio 0.859 [0.757, 0.964] (11 clean pairs)
- gavlsqbshape jdk25: ('TIME gav+msg replyknows nogav <N> ms view <N> ms ratio <N> #0', 1, 'ms') ratio 0.774 [0.744, 0.808] (10 clean pairs)

## Weak (rerun)
- none

## Flat
66 figures: CI inside 1 or ratio under 1.05.

## Trigger
618 hot-path commit(s) since 0f3bb2238c (trigger 26.12.1-final):
3a96f0d174 fix: improved checks in the graph batch loader (buffer sizing) (#13893)
769aaa3d28 feat(#11439): opt-in automatic Graph Analytical View for small graphs (#13991)[skip ci]
79a0952ab1 fix(#13783): rewire lightweight edges in refactor.mergeNodes (#13960)
49bf0f2ea9 feat(#11890): seek the index for IN over a constant list expression such as range() (#13971)[skip ci
9445d45317 feat(#11829): db.index.vector.queryNodes accepts efSearch and rerank options (#13970)]skip ci]
1c362d4e37 feat(#13772): SQL LIMIT ALL and FETCH FIRST|NEXT n ROWS ONLY (#13965)
f28cee16df feat(#12344): cache traversal-filter verdicts per target record for one execution (#13964)[skip ci]
ad77c90932 fix(opencypher): EXPLAIN of a CALL to a procedure nothing answers is refused with ProcedureNotFound
76b925d455 fix(#13393): a hop that ends on its label-disjunction anchor keeps every alternative (#13395)[skip c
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
0c8fa42e41 fix(#13925): an LSM range cursor walks a mutable page from the same read its seek searched (#13947)
20984a3006 fix(engine): CHECK DATABASE COMPRESS honours the TYPE and BUCKET scope (#13948)
0b058e9853 perf(#13472): Cypher CONTAINS, ENDS WITH and STARTS WITH are answered by the TEXT index (#13917)
54f04e8e18 fix(#13392): MERGE and relationship inline maps compare an integer with a float or BigInteger exactl
6a7c3bd472 fix(#13350): REBUILD INDEX drops and creates again an LSM_VECTOR index that lacks bucket indexes ins
cb946475f6 fix(#13347): a vector search refuses an index that lacks the bucket index of a bucket with records i
cf1699f13d fix(#13282): an importing WITH that reads an outer variable only inside an alias or an expression is
cef92b59e9 fix(opencypher): apoc.refactor.mergeNodes honours mergeRels, parallel relationships collapse (#13720
040d38ad14 fix(#13751): a backtick-quoted name is one identifier in the openCypher expression text fallback (#1
2b6eda31d0 fix(#13288): CREATE with a properties parameter that is null or not a map is refused (#13787)[skip c
8a8781dcfb fix(#13760): a failed JDBC batch sent to an HA follower commits nothing, as on the leader (#13786)[s
8654a749c0 fix(#13232): a where condition of a vector or full-text search refuses a named parameter nobody supp
250f4eb90b fix(#13472): CREATE TEXT INDEX builds a trigram TEXT index that sits next to a RANGE index (#13782)
26e0ffd211 fix(#13141): a FOREACH write is visible to the projection of every row that binds the same node (#13
babde496a5 fix(#13048): a SET target with chained accessors writes the record the chain names (#13058)[skip ci]
cda358f684 fix(#13027): the 'dimensions' of an LSM_VECTOR index is validated in the SQL path and not in the Cyp
7f66d931a4 fix(#13262): an exhaustive vector search takes its k under the read lock, so a commit landing before
...
