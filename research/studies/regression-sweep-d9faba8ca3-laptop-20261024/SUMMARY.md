# Regression watch short sweep: e5040d0339 (A) against d9faba8ca3 (B)

Scored 2026-10-24 15:17:01. Ratio is B/A on every figure (all are lower-is-better): above 1, the newer upstream build is slower. A figure is a REGRESSION only with >= 10 clean pairs, no collision, a 95% CI above 1 and a median ratio >= 1.05; fewer pairs or a collision is WEAK (rerun, never a finding).

14 figures: 4 REGRESSION, 2 IMPROVED, 8 FLAT, 0 WEAK.

## Regressions
- traversecost jdk25: ('RESULT Cypher [*<N>..<N>] count(DISTINCT b) p<N> <N> ms (walk semantics, answer not compared) #0', 0, 'ms') ratio 1.276 [1.218, 1.338] (10 clean pairs)
- watch-lookup jdk25: ('RESULT Cypher point lookup by indexed id, total of <N> <N> ms #0', 0, 'ms') ratio 1.148 [1.023, 1.360] (11 clean pairs)
- watch-lookup jdk25: ('RESULT SQL point lookup by indexed id p<N> <N> us #0', 0, 'us') ratio 1.279 [1.196, 1.749] (11 clean pairs)
- watch-lookup jdk25: ('RESULT SQL point lookup by indexed id, total of <N> <N> ms #0', 0, 'ms') ratio 1.178 [1.053, 1.299] (11 clean pairs)

## Improved
- watch-vector jdk25: ('RESULT vector search top-<N> p<N> <N> ms #0', 0, 'ms') ratio 0.897 [0.860, 0.965] (10 clean pairs)
- watch-vector jdk25: ('RESULT vector search top-<N> total of <N> <N> ms #0', 0, 'ms') ratio 0.818 [0.709, 0.940] (10 clean pairs)

## Weak (rerun)
- none

## Flat
8 figures: CI inside 1 or ratio under 1.05.

## Trigger
134 hot-path commit(s) since e5040d0339 (trigger hot):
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

## Follow-up (2026-10-24 17:18): the three watch-lookup REGRESSION rows are a FALSE ALARM
The probe was too noisy (run-to-run CV 21-29%). A timed rerun of this pair with the old probe was inconclusive (SQL p50 1.188 [0.832, 1.579]); with the low-variance LookupProbe (CV 1.5%) the pair shows main FASTER: SQL warm 0.913 [0.904, 0.926], SQL warm median latency 0.898 [0.892, 0.916], Cypher warm 0.880 [0.847, 0.906], first pass SQL 1.003 [0.959, 1.092] (10 clean pairs each). repros/lookup-bisect-20261024/. Not filed. The traversecost row is #10658 (filed). The watch's lookup unit now uses LookupProbe.
