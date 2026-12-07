# Regression watch full sweep: e5040d0339 (A) against 4971f09ce2 (B)

Scored 2026-11-03 00:25:09. Ratio is B/A on every figure (all are lower-is-better): above 1, the newer upstream build is slower. A figure is a REGRESSION only with >= 10 clean pairs, no collision, a 95% CI above 1 and a median ratio >= 1.05; fewer pairs or a collision is WEAK (rerun, never a finding).

120 figures: 9 REGRESSION, 14 IMPROVED, 56 FLAT, 41 WEAK.

## Regressions
- traversecost jdk25: ('RESULT Cypher [*<N>..<N>] count(DISTINCT b) p<N> <N> ms (walk semantics, answer not compared) #0', 0, 'ms') ratio 1.341 [1.303, 1.365] (11 clean pairs)
- watch-vector jdk25: ('RESULT vector search top-<N> p<N> <N> ms #0', 0, 'ms') ratio 1.170 [1.113, 1.248] (12 clean pairs)
- watch-vector jdk25: ('RESULT vector search top-<N> total of <N> <N> ms #0', 0, 'ms') ratio 1.135 [1.038, 1.261] (12 clean pairs)
- minmaxsql jdk25: ('RESULT Cypher count WHERE a = <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms') ratio 1.065 [1.010, 1.122] (11 clean pairs)
- minmaxsql jdk25: ('RESULT count(*) WHERE a = <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms') ratio 1.089 [1.060, 1.130] (11 clean pairs)
- minmaxsql jdk25: ('RESULT index API: entries in [<N> <N>] <N> in p<N> <N> ms; first key > <N>: <N> in p<N> <N> ms #0', 1, 'ms') ratio 1.333 [1.200, 1.520] (11 clean pairs)
- minmaxsql jdk21: ('RESULT index API: entries in [<N> <N>] <N> in p<N> <N> ms; first key > <N>: <N> in p<N> <N> ms #0', 1, 'ms') ratio 1.212 [1.025, 1.281] (12 clean pairs)
- minmaxsql jdk21: ('RESULT max(a) index p<N> <N> ms <N> check <N> ok #0', 0, 'ms') ratio 1.745 [1.128, 2.368] (12 clean pairs)
- tsfieldpredicate jdk25: ('RESULT count, window only median <N> ms | <N> ns per candidate sample | <N> counted (expected <N>) #0', 0, ' ratio 1.500 [1.500, 1.500] (11 clean pairs)

## Improved
- watch-lookup jdk25: ('RESULT Cypher lookup warm median latency <N> us #0', 0, 'us') ratio 0.880 [0.849, 0.898] (12 clean pairs)
- watch-lookup jdk25: ('RESULT Cypher lookup warm passes median <N> ms #0', 0, 'ms') ratio 0.879 [0.851, 0.907] (12 clean pairs)
- watch-lookup jdk25: ('RESULT SQL lookup warm median latency <N> us #0', 0, 'us') ratio 0.893 [0.858, 0.905] (12 clean pairs)
- watch-lookup jdk25: ('RESULT SQL lookup warm passes median <N> ms #0', 0, 'ms') ratio 0.890 [0.853, 0.904] (12 clean pairs)
- watch-insert jdk25: ('RESULT bulk insert with a unique index <N> ms #0', 0, 'ms') ratio 0.936 [0.912, 0.966] (11 clean pairs)
- cypherindexedcount jdk25: ('RESULT cypher count a = $p median <N> us per call (min <N> max <N>) answer <N> #0', 0, 'us') ratio 0.877 [0.852, 0.965] (12 clean pairs)
- cypherindexedcount jdk25: ('RESULT cypher count a = <N> median <N> us per call (min <N> max <N>) answer <N> #0', 0, 'us') ratio 0.911 [0.881, 0.966] (12 clean pairs)
- cypherindexedcount jdk25: ('RESULT sql count a = <N> median <N> us per call (min <N> max <N>) answer <N> #0', 0, 'us') ratio 0.924 [0.905, 0.939] (12 clean pairs)
- cypherindexedcount jdk21: ('RESULT cypher count a = $p median <N> us per call (min <N> max <N>) answer <N> #0', 0, 'us') ratio 0.923 [0.889, 0.959] (11 clean pairs)
- minmaxsql jdk21: ('RESULT Cypher min(a) index p<N> <N> ms <N> check <N> ok #0', 0, 'ms') ratio 0.929 [0.846, 0.980] (12 clean pairs)
- minmaxsql jdk21: ('RESULT count(*) WHERE a BETWEEN <N> AND <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms') ratio 0.933 [0.876, 0.987] (12 clean pairs)
- tslastpoint jdk25: ('document ingest+index: <N> s #0', 0, 's') ratio 0.902 [0.892, 0.909] (12 clean pairs)
- tsfieldpredicate jdk25: ('RESULT rows (host,ts,uu), window + uu><N> median <N> ms | <N> ns per candidate sample | <N> rows (expected < ratio 0.551 [0.527, 0.731] (11 clean pairs)
- tsfieldpredicate jdk25: ('RESULT rows (host,ts,uu), window + uu><N> median <N> ms | <N> ns per candidate sample | <N> rows (expected < ratio 0.551 [0.528, 0.731] (11 clean pairs)

## Weak (rerun)
- lsqbq4q7 jdk25: ('q<N> (view) n=<N> median <N> ms min <N> ms #0', 0, 'ms') ratio 1.013 [0.631, 1.209] (7 clean pairs)
- lsqbq4q7 jdk25: ('q<N> (view) n=<N> median <N> ms min <N> ms #0', 1, 'ms') ratio 1.008 [0.408, 1.128] (7 clean pairs)
- lsqbq4q7 jdk25: ('q<N> (view) n=<N> median <N> ms min <N> ms #1', 0, 'ms') ratio 0.789 [0.670, 1.031] (7 clean pairs)
- lsqbq4q7 jdk25: ('q<N> (view) n=<N> median <N> ms min <N> ms #1', 1, 'ms') ratio 0.793 [0.669, 1.221] (7 clean pairs)
- lsqbq4q7 jdk25: ('q<N> n=<N> median <N> ms min <N> ms #0', 0, 'ms') ratio 0.960 [0.919, 1.252] (7 clean pairs)
- lsqbq4q7 jdk25: ('q<N> n=<N> median <N> ms min <N> ms #0', 1, 'ms') ratio 0.874 [0.820, 0.902] (7 clean pairs)
- lsqbq4q7 jdk25: ('q<N> n=<N> median <N> ms min <N> ms #1', 0, 'ms') ratio 0.863 [0.854, 0.899] (7 clean pairs)
- lsqbq4q7 jdk25: ('q<N> n=<N> median <N> ms min <N> ms #1', 1, 'ms') ratio 0.865 [0.846, 0.889] (7 clean pairs)
- lsqbq4q7 jdk25: ('q<N>_one_pattern n=<N> median <N> ms min <N> ms #0', 0, 'ms') ratio 0.853 [0.840, 0.886] (7 clean pairs)
- lsqbq4q7 jdk25: ('q<N>_one_pattern n=<N> median <N> ms min <N> ms #0', 1, 'ms') ratio 0.853 [0.851, 0.898] (7 clean pairs)
- lsqbq4q7 jdk21: ('q<N> (view) n=<N> median <N> ms min <N> ms #0', 0, 'ms') ratio 1.003 [0.631, 1.578] (7 clean pairs)
- lsqbq4q7 jdk21: ('q<N> (view) n=<N> median <N> ms min <N> ms #0', 1, 'ms') ratio 1.311 [0.388, 1.925] (7 clean pairs)
- lsqbq4q7 jdk21: ('q<N> (view) n=<N> median <N> ms min <N> ms #1', 0, 'ms') ratio 0.555 [0.384, 0.914] (7 clean pairs)
- lsqbq4q7 jdk21: ('q<N> (view) n=<N> median <N> ms min <N> ms #1', 1, 'ms') ratio 0.752 [0.236, 0.861] (7 clean pairs)
- lsqbq4q7 jdk21: ('q<N> n=<N> median <N> ms min <N> ms #0', 0, 'ms') ratio 1.082 [0.807, 1.329] (7 clean pairs)
- lsqbq4q7 jdk21: ('q<N> n=<N> median <N> ms min <N> ms #0', 1, 'ms') ratio 0.967 [0.878, 1.090] (7 clean pairs)
- lsqbq4q7 jdk21: ('q<N> n=<N> median <N> ms min <N> ms #1', 0, 'ms') ratio 0.938 [0.851, 1.025] (7 clean pairs)
- lsqbq4q7 jdk21: ('q<N> n=<N> median <N> ms min <N> ms #1', 1, 'ms') ratio 0.942 [0.856, 1.008] (7 clean pairs)
- lsqbq4q7 jdk21: ('q<N>_one_pattern n=<N> median <N> ms min <N> ms #0', 0, 'ms') ratio 0.942 [0.844, 0.985] (7 clean pairs)
- lsqbq4q7 jdk21: ('q<N>_one_pattern n=<N> median <N> ms min <N> ms #0', 1, 'ms') ratio 0.970 [0.834, 0.992] (7 clean pairs)
- gavlifecycle jdk25: ('RESULT OFF mutated after reopen status at check STALE READY after <N> ms | answer ok | first <N> ms, second  ratio 1.000 [1.000, 1.000] (8 clean pairs)
- gavlifecycle jdk25: ('RESULT OFF mutated after reopen status at check STALE READY after <N> ms | answer ok | first <N> ms, second  ratio 0.993 [0.920, 1.032] (8 clean pairs)
- gavlifecycle jdk25: ('RESULT OFF mutated after reopen status at check STALE READY after <N> ms | answer ok | first <N> ms, second  ratio 0.890 [0.868, 0.946] (8 clean pairs)
- gavlsqbshape jdk25: ('TIME gav replyknows nogav <N> ms view <N> ms ratio <N> #0', 0, 'ms') ratio 0.981 [0.897, 0.996] (7 clean pairs)
- gavlsqbshape jdk25: ('TIME gav replyknows nogav <N> ms view <N> ms ratio <N> #0', 1, 'ms') ratio 0.886 [0.723, 1.015] (7 clean pairs)
- gavlsqbshape jdk25: ('TIME gav+msg knows<N> nogav <N> ms view <N> ms ratio <N> #0', 0, 'ms') ratio 0.985 [0.960, 1.063] (7 clean pairs)
- gavlsqbshape jdk25: ('TIME gav+msg knows<N> nogav <N> ms view <N> ms ratio <N> #0', 1, 'ms') ratio 0.931 [0.857, 0.956] (7 clean pairs)
- gavlsqbshape jdk25: ('TIME gav+msg replyknows nogav <N> ms view <N> ms ratio <N> #0', 0, 'ms') ratio 0.981 [0.897, 0.996] (7 clean pairs)
- gavlsqbshape jdk25: ('TIME gav+msg replyknows nogav <N> ms view <N> ms ratio <N> #0', 1, 'ms') ratio 1.018 [0.920, 1.064] (7 clean pairs)
- gavplancache jdk25: ('RESULT after READY again: <N> ms <N> ms <N> ms <N> ms <N> ms <N> ms #0', 0, 'ms') ratio 0.796 [0.745, 1.229] (7 clean pairs)
- gavplancache jdk25: ('RESULT after READY again: <N> ms <N> ms <N> ms <N> ms <N> ms <N> ms #0', 1, 'ms') ratio 1.000 [0.905, 1.086] (7 clean pairs)
- gavplancache jdk25: ('RESULT after READY again: <N> ms <N> ms <N> ms <N> ms <N> ms <N> ms #0', 2, 'ms') ratio 1.056 [0.974, 1.086] (7 clean pairs)
- gavplancache jdk25: ('RESULT after READY again: <N> ms <N> ms <N> ms <N> ms <N> ms <N> ms #0', 3, 'ms') ratio 1.056 [0.973, 1.083] (7 clean pairs)
- gavplancache jdk25: ('RESULT after READY again: <N> ms <N> ms <N> ms <N> ms <N> ms <N> ms #0', 4, 'ms') ratio 1.028 [0.973, 1.056] (7 clean pairs)
- gavplancache jdk25: ('RESULT after READY again: <N> ms <N> ms <N> ms <N> ms <N> ms <N> ms #0', 5, 'ms') ratio 1.054 [1.000, 1.057] (7 clean pairs)
- gavplancache jdk25: ('RESULT after READY again: <N> ms <N> ms <N> ms <N> ms <N> ms <N> ms #1', 0, 'ms') ratio 1.088 [1.013, 1.294] (7 clean pairs)
- gavplancache jdk25: ('RESULT after READY again: <N> ms <N> ms <N> ms <N> ms <N> ms <N> ms #1', 1, 'ms') ratio 1.178 [0.932, 1.490] (7 clean pairs)
- gavplancache jdk25: ('RESULT after READY again: <N> ms <N> ms <N> ms <N> ms <N> ms <N> ms #1', 2, 'ms') ratio 1.288 [0.904, 1.568] (7 clean pairs)
- gavplancache jdk25: ('RESULT after READY again: <N> ms <N> ms <N> ms <N> ms <N> ms <N> ms #1', 3, 'ms') ratio 1.590 [0.986, 1.919] (7 clean pairs)
- gavplancache jdk25: ('RESULT after READY again: <N> ms <N> ms <N> ms <N> ms <N> ms <N> ms #1', 4, 'ms') ratio 1.162 [0.917, 1.892] (7 clean pairs)
- gavplancache jdk25: ('RESULT after READY again: <N> ms <N> ms <N> ms <N> ms <N> ms <N> ms #1', 5, 'ms') ratio 1.027 [0.929, 1.306] (7 clean pairs)

## Flat
56 figures: CI inside 1 or ratio under 1.05.

## Trigger
206 hot-path commit(s) since e5040d0339 (trigger 26.11.1-final):
e5b00e907d fix(ci): green the red tests of main run 41108716748 (#11039)
2eedec3a54 fix(#11008, #11009): relationship read only by CALL is bound, YIELD WHERE sees the outer row; RETURN
bb0cedfaa2 fix(#10905): Java HTTP client reads a non-finite number with no schema type back as the number (#109
21d2a0eb38 fix(#11011): a view is built and restored in about its own size, a failed build ends FAILED, the alg
e9fdb3c257 fix(#10909): remote client reads LIST OF DATE items as LocalDate (#10995) [skip ci]
3bbb4e5abc feat(#10914): CREATE VECTOR/FULLTEXT INDEX over several labels or relationship types (#10994)
23bc3d9ed9 feat(#10917): openCypher vector(v, n, T) builds the array of its coordinate type (#10991) [skip ci]
65e0044608 fix(#10955): refuse an update of a record with an undecodable property (#10983) [skip ci]
2940064d75 perf(#11003): vector search scores nodes in place in a flat cache, graph reader reads neighbour list
670eafefd1 feat(#10915): a vector index created before any vector is written takes its dimensions from the firs
490e48c345 fix(#10941): a replicated apply publishes its pages under the publication sequence protocol (#10989)
675d315e32 fix(#10944): a scan skips a multi-page record deleted while it is being read (#10986) [skip ci]
dccd51ee77 fix(#10970): timeseries append conflict stays retryable; load test retries 503 and waits for the dat
dbad3be700 fix(#10930,#10931,#10934,#10976): position-free page varint reads, bytecode narrowing scan, read-onl
fa4576fc66 fix(#10974, #10956, #10940): a restore holds its target against replica entries, HA peer readers use
313f23e234 fix(#10938): ARRAY_OF_* properties refuse non-array values; a vector index build reports the records
2ccdf0c7c1 perf(#10968): BINARY search walks its one-bit codes and reranks k * rerankOversample candidates (#10
c4fe96b069 fix(#10857): a refresh does not move the watermark past the samples of an append in flight under HA
fd708122c3 fix(#10881): an overwrite restore waits for an HA leader commit already replicating (#10966)[skip ci
e742cbc4ac fix(#10850): Cypher-style functions read INTEGER arguments as whole numbers instead of truncating or
4810f3f53f feat(#10853): every chunk-chain reader decodes next-chunk links in the -(position + 1) form (#10951)
e058d521d0 fix(#10929, #10927): a vertex save never unlinks edges appended through another handle; LIST OF BINA
9b171025bb fix(#10921): vector where pre-filter takes the pre-filter plan for selective indexed predicates (#10
f107a15d8e fix(#10859): a small slot takes its bytes from several records or a placeholder's content, records a
b467ce2fe3 feat(#10862): openCypher property type constraint accepts IS :: VECTOR<T>(n) and enforces the dimens
b0d8940567 feat(#10863): openCypher vector index WITH filtering properties, dimensions from the data, 'standard
10e31b5bfe fix(#10865): an inherited DATE is encoded as epoch days, a DATE written with the millis of a UTC mid
393584d233 fix(#10875): freeChunkChain proves a slot holds a continuation chunk before it frees it (#10907) [sk
e2f1c2c913 fix(#10899): Java HTTP client reads a non-finite FLOAT/DOUBLE back as the number (#10906) [skip ci]
e353330c5c fix(#10919): start a full LSM compaction once range scans have paid for the dead entries (#10920)
482cf6fe24 fix(#10856, #10847, #10756, #10861): fixed-width float arrays, PQ codebook kept across rebuilds, one
021c7c61ed fix(#10870, #10869, #10868, #10867, #10866): Postgres array literals, catalog column types, TIMESERI
b7818d0203 fix(#10878, #10877, #10874, #10873, #10872): one numeric-codec definition, getDatabaseInfo names wha
65b0ad7d33 fix(#10898, #10897, #10880): vector rows list the record once, a retired vector index refuses to ans
48bdd47d03 fix(#10892, #10891, #10890, #10889, #10886): openCypher LIMIT after aggregation, CALL WITH *, FOREAC
a0a6842101 feat(discussion #10893): CREATE VECTOR INDEX takes vector.quantization.type and ArcadeDB's own setti
9d9aa076ab fix(#10879, #10876, #10871): one row extractor for every vector function, a bucket page holds at lea
a686a13be5 fix(#10686): every ingest path refreshes the continuous aggregates, not only a SQL statement (#10805
81c30122fc feat(#10685): db.index.vector.queryNodes takes an optional {where, filter} pre-filter (#10808) [skip
3548e25fa5 fix(#10673): the late-sample record of a continuous aggregate ships to the followers before the samp
...
