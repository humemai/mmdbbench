# Regression watch full sweep: e5040d0339 (A) against 888b83c926 (B)

Scored 2026-10-29 21:40:24. Ratio is B/A on every figure (all are lower-is-better): above 1, the newer upstream build is slower. A figure is a REGRESSION only with >= 10 clean pairs, no collision, a 95% CI above 1 and a median ratio >= 1.05; fewer pairs or a collision is WEAK (rerun, never a finding).

77 figures: 3 REGRESSION, 7 IMPROVED, 67 FLAT, 0 WEAK.

## Regressions
- minmaxsql jdk25: ('RESULT min(a) WHERE a > <N> index p<N> <N> ms <N> check <N> ok #0', 0, 'ms') ratio 1.054 [1.027, 1.084] (15 clean pairs)
- gavlsqbshape jdk25: ('TIME gav replyknows nogav <N> ms view <N> ms ratio <N> #0', 0, 'ms') ratio 1.074 [1.026, 1.111] (16 clean pairs)
- gavlsqbshape jdk25: ('TIME gav+msg replyknows nogav <N> ms view <N> ms ratio <N> #0', 0, 'ms') ratio 1.074 [1.026, 1.111] (16 clean pairs)

## Improved
- minmaxsql jdk21: ('RESULT min(a) index p<N> <N> ms <N> check <N> ok #0', 0, 'ms') ratio 0.939 [0.880, 0.994] (15 clean pairs)
- lsqbq4q7 jdk25: ('q<N> n=<N> median <N> ms min <N> ms #1', 0, 'ms') ratio 0.951 [0.880, 0.999] (15 clean pairs)
- lsqbq4q7 jdk25: ('q<N> n=<N> median <N> ms min <N> ms #1', 1, 'ms') ratio 0.942 [0.892, 0.982] (15 clean pairs)
- lsqbq4q7 jdk25: ('q<N>_one_pattern n=<N> median <N> ms min <N> ms #0', 0, 'ms') ratio 0.931 [0.878, 0.987] (15 clean pairs)
- lsqbq4q7 jdk25: ('q<N>_one_pattern n=<N> median <N> ms min <N> ms #0', 1, 'ms') ratio 0.928 [0.882, 0.986] (15 clean pairs)
- gavlifecycle jdk25: ('RESULT OFF mutated after reopen status at check STALE READY after <N> ms | answer ok | first <N> ms, second  ratio 0.937 [0.852, 0.971] (11 clean pairs)
- gavlifecycle jdk25: ('RESULT OFF mutated after reopen status at check STALE READY after <N> ms | answer ok | first <N> ms, second  ratio 0.870 [0.852, 0.946] (11 clean pairs)

## Weak (rerun)
- none

## Flat
67 figures: CI inside 1 or ratio under 1.05.

## Trigger
134 hot-path commit(s) since e5040d0339 (trigger 26.11.1):
d9faba8ca3 docs(engine): the cached record count may lag the published pages for a moment (#10618) (#10667)
c5fc5cbfaf fix(#10676): zoned format() converts LocalDateTime, ZonedDateTime and OffsetDateTime into the reques
81e86df440 fix(#10632): an INSERT into a TIMESERIES type with no transaction open refreshes its continuous aggr
db5591736c fix(#10634): a late-sample record ships to the followers, an unset watermark beside backing rows res
9b8e1078a0 fix(#10637): a small slot on a sealed page borrows the bytes for its pointer from another record (#1
ad9ebddead chore(engine): review follow-ups for the bucket insert packed-scan summary (#10576, #10577) (#10585)
57c55015e1 perf(#10654): PageId.hashCode builds no varargs array and boxes no ints (#10659)
ed2a8b10e9 perf(#10655): PositionalParameter takes its lookup key from a table, not String.valueOf per evaluati
1bfa7fecf0 fix(#10617): a placeholder pointer is written only into a slot that can hold it (#10639)
887b921692 fix(#10569): a refused replacing CREATE INDEX restores the replaced index inside its schema session,
8c0809cdd3 fix(#10502): a sample appended behind the watermark of a continuous aggregate reaches its bucket at
3ff2a7ce14 fix(#10584): PQ codes record the graph they were built for, and the PRODUCT ordinal-map reopen check
d8ea9ec589 fix(#10607, #10606, #10582): a Result is unwrapped once for every label, the BM25 length signature i
e382db4fbc fix(#10612, #10611, #10609): a page with holes keeps a summary of its record table, vectorNeighbors
5387b5716b fix(#10588, #10589, #10595, #10596): CREATE INDEX beside an open writer indexes its records, DROP IN
98263fb1ad fix(#10580, #10575): algo.dfs allocates by what it reaches, the schema row of a view with a pending
4ffa8ca240 Hardening: wire-protocol and HTTP authorization, schema changes under per-type permissions, security
93a5781ed5 fix(#10521, #10507, #10346): a failed statement inside a transaction is taken back and the transacti
990b2127b1 fix(#10523, #10559, #10560): length() counts characters, group patterns match a self-loop once and c
ee04bd202a perf(engine): a page a transaction keeps appending to keeps a summary of its record table, so a buck
4561131188 fix(#10539): algo.bfs stops at maxDepth on every path, allocating by what it reaches (#10583)
d499b7e9c6 fix(#10568): a PRODUCT-quantized LSM_VECTOR index with nothing deleted reopens through the ordinal m
3daac72647 fix(#10507): a READ_ONLY handle writes nothing to the database directory when it closes (#10508)
088e2e9db8 fix(#10182): a grouped count over (a)-[:R]->(a) is not answered by the per-node count shortcut (#101
54f1c391fa fix(#10547): GraphBatch parallelFlush splits a bucket's edges across the async slots instead of one
91810becd4 fix(#10520): a vertex delete skips only the self-loops its outgoing walk deleted (#10566)
8648175756 perf(#10548): a distinct-endpoint variable-length hop walks a ready Graph Analytical View and counts
564fcc964f perf(#10509): group commit writes the WAL outside the commit locks, on by default with a WAL flush (
fb6d4c0e68 fix(#10512, #10513, #10515): batch-boundary sensitive writes after a read of more than 100 rows (#10
c2703141be fix(#10543): INT8/BINARY vector graph build keeps the quantized rows instead of churning a float cac
a5661e9176 fix(#10514): PRODUCT quantization searches with its PQ codes, writes a small graph file and honours
09ac837288 fix(#10525, #10526, #10527, #10528, #10524): group patterns reach every pattern check, temporals and
5f16fa5409 fix(#10541, #10537, #10535): an index lookup of a value the property cannot hold matches nothing, on
1ba42268e8 review: register procedure rows from the step, tidy CallStep and GraphEngine layout, drop unused par
8b93bb7ee2 fix(#10349, #10309): lazy Gremlin neighbor expansion, always-empty filters stop the walk, deferred u
8a9d936e40 fix(#10417, #10421, #10428): text distance functions compare characters, refused schema statements c
6f09585b23 fix(#10495, #10498, #10463): pg type lookups answered from PostgresType, one UTC rule for an offset
046db7b20e fix(#10466): the sorted index build is refused only by pending writes to the buckets it scans (#1047
7050ef7978 perf(#10499): Redis pipelining, in-memory keys skip the admission gate, opt-in WAL group commit (#10
7691ae7571 fix(#10483, #10482, #10478): JSONL round trip of typed links, edge constraints and extreme dates; st
...
