# Regression watch short sweep: 07c0cc742b (A) against e0c278a054 (B)

Scored 2026-11-13 22:58:52. Ratio is B/A on every figure (all are lower-is-better): above 1, the newer upstream build is slower. A figure is a REGRESSION only with >= 10 clean pairs, no collision, a 95% CI above 1 and a median ratio >= 1.05; fewer pairs or a collision is WEAK (rerun, never a finding).

16 figures: 3 REGRESSION, 4 IMPROVED, 9 FLAT, 0 WEAK.

## Regressions
- traversecost jdk25: ('RESULT SQL MATCH maxDepth: <N> p<N> <N> ms answers ok #0', 0, 'ms') ratio 1.072 [1.054, 1.078] (12 clean pairs)
- traversecost jdk25: ('RESULT SQL MATCH while $depth < <N> p<N> <N> ms answers ok #0', 0, 'ms') ratio 1.103 [1.082, 1.117] (12 clean pairs)
- traversecost jdk25: ('RESULT SQL MATCH while, no where p<N> <N> ms differs <N>x (e.g. got <N> want <N>) #0', 0, 'ms') ratio 1.087 [1.073, 1.100] (12 clean pairs)

## Improved
- traversecost jdk25: ('RESULT Cypher [*<N>..<N>] count(DISTINCT b) p<N> <N> ms (walk semantics, answer not compared) #0', 0, 'ms') ratio 0.751 [0.729, 0.756] (12 clean pairs)
- watch-lookup jdk25: ('RESULT Cypher lookup first pass <N> ms #0', 0, 'ms') ratio 0.859 [0.807, 0.928] (12 clean pairs)
- watch-lookup jdk25: ('RESULT Cypher lookup warm median latency <N> us #0', 0, 'us') ratio 0.888 [0.871, 0.911] (12 clean pairs)
- watch-lookup jdk25: ('RESULT Cypher lookup warm passes median <N> ms #0', 0, 'ms') ratio 0.893 [0.873, 0.908] (12 clean pairs)

## Weak (rerun)
- none

## Flat
9 figures: CI inside 1 or ratio under 1.05.

## Trigger
61 hot-path commit(s) since 07c0cc742b (trigger hot):
70da1feac7 fix(#11537): an UNWIND operand that reads nothing the projection writes is evaluated against the rec
d874672d6d fix(#11543): a zero-row RETURN * or standalone CALL announces its columns over Bolt (#11559)
618f43fbf5 fix(#11550): per-record materialized views self-heal after a crash or a leader failover (#11558)
8e5883c9f6 fix(#11552): _sourceRID is a reserved column of a per-record materialized view; the link always wins
95a703e678 fix(#11549): Dictionary takes the database lock before its monitor when registering a name (#11553)
2b22d9cdd5 perf(#11475): REFRESH INCREMENTAL materialized views refresh only the changed rows (#11545)
de0cbb889d fix(#11386): PROFILE of a RETURN-less write answers no rows; a zero-row Bolt result announces its RE
e0de146f43 fix(#11442): UNWIND keeps its operand and alias instead of dropping anything but a bare field (#1153
3db17b7b79 fix(#11518): recheck the unavailable-unique-index and emptied-dictionary quarantine after a reopen,
a7888faf80 fix(#11523): EXPORT DATABASE reads the overwrite value and refuses settings it does not apply (#1152
5266d6c060 fix(#11526): a commit no longer releases its locks after the unique-key check (#11529)
7008b6663e fix(#11506): render CREATE EDGE's UNIDIRECTIONAL after the SET/CONTENT body, in the order the gramma
4dc44565cf fix(#11367): IMPORT DATABASE accepts a back-tick quoted setting name (#11441)
6b40050f7d fix(#11258): a Raft snapshot checkpoint forces the data files before its marker (#11519)
3eebb375c0 perf(#11514): a schema write flushes schema.json only; schema.prev.json is flushed at close and re-s
cb4e3f31b6 fix: multi-page reads on a follower no longer fail under back-to-back applies; timeseries load test
388a818196 fix: engine races and test races behind the flaky engine tests on main (#11513)
8964e4f3ce fix(#11501): SQL MATCH while:/maxDepth: streams its paths; LIMIT, command timeout and heap limits bo
77dc93d5b3 fix(#11497): a search-triggered vector graph build that does not fit the heap is shrunk or refused,
9413a60c4a fix(#11498): concurrent relationship inserts on shared vertices merge at commit instead of retrying
d5dfeff8ba fix(#11480, #11481, #11482): concurrent MERGE of a relationship stores it once; $param.field and eve
77f779cbf2 feat(#11472): scope the private view change stamp per file and charge the retained view to the budge
000b39fc8d perf(#11361): space the COLUMNAR half-floor page bound by the flush interval (#11478)
b8824ed068 fix(#11463): fold the reads of CALL bodies and pattern subqueries into the write-barrier footprint (
49be0ab3a8 feat(#11394): cache the private HIERARCHY view of a transaction by a change stamp (#11473)
9b28a03161 fix(#11388, #11390, #11392, #11393): GraphSON refused commit, MCP config persist-then-publish, Bolt/
50f5ce0e9a fix(#11459): close the plan when the first fetch of a result set fails (#11469)
b0025c72a9 fix(#11258): quarantine a database whose dictionary a power loss emptied (#11461)
754db51098 fix(#11455): wait out an open publication before validating a multi-page read (#11462) [skip ci]
dd9ccc2415 Improved validation of the database directory settings (#11409)
e10df4a5b2 fix(#11407, #11385, #11384): faithful SQL rendering, acknowledgement-only statements, missing object
39c71879a9 test: consolidate engine Issue<N> tests into meaningfully named classes (#11406)
57f0cdf448 test: consolidate timeseries Issue<N> tests into meaningfully named classes
25c68d3988 perf(#11354): cache the cross-bucket ordinal merge of restricted users per readable bucket set
3ec931449a address review: release the replaced view charge first, charge a private view until paid
d60e0c3dc2 fix(#11368): HIERARCHY facet node and depth caps, view heap charged to the facet memory budget
98a184da12 address review: fix Javadoc link, import order, clamp comment
180d894aed fix(#11352): gate retired WAL files on queued columnar marks per retire epoch, not database-wide
2ee9ab5914 fix(#11351): COLUMNAR background jobs no longer fire user before-read listeners
755e0ce9cc fix(#11364): a columnar committed read given up on an open publication no longer counts toward a cor
...
