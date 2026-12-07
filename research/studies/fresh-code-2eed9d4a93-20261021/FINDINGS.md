# Fresh-code probe of main 2eed9d4a93 (2026-10-21)

Scope: ArcadeData/arcadedb PRs merged since 2026-10-19 that earlier probes did not cover. Jars: 2eed9d4a93 (CI run 39598631416), 7691ae7571, 26.10.2 e5040d0339. Containers on cores 12-15 behind quiet_build.sh.

## Filed
- #10541 (https://github.com/ArcadeData/arcadedb/issues/10541): an indexed property compared with a value of another kind throws (ClassCastException BOOLEAN/DECIMAL, IllegalArgumentException DATE/DATETIME), SQL `p > ?` on indexed INTEGER/DOUBLE returns a row the scan does not, Cypher `IN <non-list>` answers [] with the index and an error without. Same output on 2eed9d4a93 and 26.10.2, JDK 25 and 21 (IdxOperand.java: 528 cases, 127 differ; IdxOperandMin.java; gen_issue.py). Found while probing #10353; not caused by it.

## Probed, clean
- #10353 Cypher IN-list index seek (legacy MATCH): InSeek.java (property types x index kinds x list shapes, 537 comparisons), InSeek2.java (hierarchy, multi-label, row-dependent lists, OPTIONAL MATCH, UNWIND, uncommitted and same-statement writes, FULL_TEXT / BY ITEM / composite indexes, 600 abandoned seeks), PredDiff.java. The seek answers like the unindexed twin; the only differences are the older ones in #10541.
- #10429 TIMESERIES DELETE / TRUNCATE, async append: TsFuzz.java, 150 seeds x 60-120 steps (appends, compactions, deletes by range and tag, refused shapes, truncate, reopen) against a Java model, rows plus windowed aggregates, JDK 25; 60 seeds on JDK 21. 0 divergences.
- #10477 MongoDB deleteMany over TIMESERIES: MongoTsDelete.java, 2,400 random filters, exact Mongo-style oracle. 215 accepted deletes exact, 2,185 refused with nothing removed.
- #10500 WAL group commit: crash-matrix.sh (kill -9, flush 1 and 2, doc / graph / ts / vec, 1/2/4 threads, 2 reps = 48 cycles): 0 acknowledged commits lost (36 CLEAN, 12 ts CAND with losses=0, the known non-atomic time-series class). GroupCommit.java (8 and 16 threads: transfers with snapshot sum readers, counter retries, unique inserts, reopen): 13 of 13 OK, group commit active.

## Near misses
- MongoDB deleteMany with {f: -0.0} on a FLOAT tag deletes 0 samples where MongoDB matches 0.0 (SQL equality is bitwise on -0.0): under-delete, safe side, not filed.
- Not probed: #10470 PostgreSQL catalog metadata, #10260 HTTP open on request, #10500 Redis pipelining, HA, security watchers, docker and native image changes.

## Next main
Rerun InSeek, InSeek2, PredDiff, TsFuzz (0 120), MongoTsDelete (0 2400), crash-matrix.sh 2 25 (edit LIB), gc-run.sh (JDK 21 arms were not all finished).
