REMOVE WHEN: the candidates are filed or dropped.

# Crash consistency hunt, ArcadeDB main 8bebc13f6b (26.11.1-SNAPSHOT), 2026-10-17

Nothing was filed or posted. Cores 10-11 only, nice 10, one container at a time, scratch data under ~/build-scratch/crash-consistency (removed).

## Result in one paragraph

Records, unique indexes, graph edge lists, the Graph Analytical View, the vector index and time series sample counts all survived kill -9 with whole-transaction atomicity in every run, with default flush, `txWalFlush=1` and `txWalFlush=2`. No committed transaction was ever lost (no LOSS-ALLOWED case observed, no sync-flush loss): `kill -9` of the JVM leaves the OS page cache intact, so this does not test power loss. Two things are not clean:

1. CANDIDATE 1 (new): a NOTUNIQUE LSM index ends with stale entries after background index compaction ran while documents were updated. `SELECT k FROM T ORDER BY k` (index order) then returns more rows than the table has. It needs no crash: it is present after a clean close and reopen, with one writer thread, one index, only updates.
2. KNOWN: time series rows of a transaction in flight at the kill are stored (the time series type is not transactional; same finding as crash-verify-20261011 TsPartialTx). Not re-reduced.

## Files

- `src/Crash.java`: the harness program (write / verify). `cycle.sh` (one kill cycle), `matrix.sh`, `matrix2.sh`, `matrix3.sh`, `chain2.sh`, `chain3.sh`, `hunt-ic.sh` (the sets), `build.sh`, `summarize.py` (the table, `python3 -I summarize.py`), `out/` (one `.txt` per cycle with the verify output, `.write.log` with the writer's stdout, `matrix.log`, `table.txt`).
- `repro/StaleKeyEntryMin2.java` (minimal repro of candidate 1), `repro/StaleKeyEntry.java` (the bigger one, 3 indexes), `repro/StaleKeyEntryMin.java` (sequential version: does NOT reproduce), `run-repro.sh`, `repro-loop.sh`, `repro-min2.sh`.
- Rerun a cycle: `./build.sh; ./cycle.sh doc 4 default 25 mytag 6 20` (WL doc|graph|vec|ts, threads, flush default|0|1|2, JDK 25|21, tag, kill after 6..20 s; env GAV=ASYNCHRONOUS for the view, XJ="-D..." extra JVM flags, LOGSYNC=0 for no fsync of the log, BIG=40 for 40x larger transactions, CLEAN=1 for a clean stop instead of kill, CLS=cls5 for the newest classes). Result: `out/mytag.txt`, last line `RESULT`.
- Rerun the whole matrix: `./matrix.sh 3 25` (about 45 min), then `python3 -I summarize.py`.

## What each cycle does

Writers (N = 1, 2, 4 threads, disjoint keys) run transactions of 1-8 operations. Before each commit the thread appends `P id ops` to its log file outside the database (write(2), survives kill -9); after commit() returned it appends `C id` and fsyncs (`A id` if the transaction failed). The container is killed with `docker kill --signal KILL` 6-20 s after READY. Verify reopens, replays the logs and compares per thread: the stored state must equal the committed state, optionally plus the one in-doubt transaction applied whole (CLEAN), or lack only whole last transactions (LOSS), anything else is CAND. Then index and structure checks, `CHECK DATABASE`, then a clean close and reopen with the same checks.

- doc: UNIQUE id, UNIQUE u (strings), NOTUNIQUE k (50 values); insert, update of k and u, delete, and "delete A, give B the u of A" in one transaction. Checks: count(*), record scan, `WHERE k = ?` (index) vs `WHERE k + 0 = ?` (scan) for each k, countEntries of all three indexes, every stored u/id found through the unique index to the right record, every removed u/id absent.
- graph: vertex type V (UNIQUE vid), edge type E (UNIQUE eid), 3 shared hubs that all threads add edges to; new vertex with 1-3 hub edges, edges between own vertices and hubs, edge delete, vertex delete (DETACH DELETE in Cypher or Vertex.delete). Checks: edge records vs per-vertex out/in lists (sets of edge RIDs), list entry counts vs `EdgeLinkedList.entryIterator`, dangling endpoints, totals, `CHECK DATABASE`, edge set vs log. `graphg` = the same with an ASYNCHRONOUS Graph Analytical View on V/E: after reopen wait for READY, compare Cypher 1-hop count and per-vertex out/in degrees with the record graph.
- vec: LSM_VECTOR index (16 dim, EUCLIDEAN) + UNIQUE pid; insert and delete. Checks: every live pid (all, or 2,500 sampled when large) is found first by its own exact vector; the neighbours of up to 1,500 deleted pids' vectors contain no pid that is not stored.
- ts: TIMESERIES type with a tag and a DOUBLE field, 2 shards, a compactor thread running `COMPACT TIMESERIES TYPE T` every 0.3-1.5 s. Checks: count(*), group-by-tag count/min/max vs rows, 20 random time windows, again after a COMPACT following the reopen.

## Table (python3 -I summarize.py; set = base: fsynced log, default config; ns: log not fsynced (more contention); sn: supernode threshold 300, 4 stripes; ic: indexCompactionMinPagesSchedule=2 + index page 16384; icd/icc: ic with kill / clean stop; tsk: ts with the final classifier; big: transactions 40x (doc) / 20x (graph) larger; vch: vector insert 50% (delete heavy); f2: txWalFlush=2). flush: default (txWalFlush 0), 1, 2.

Class counts per row (CLEAN, KNOWN-TS-NONATOMIC, CAND). No row has a LOSS.

```
set   wl      thr flush    jdk  runs  classes (committed txs logged over all runs)
base  doc       1 1        25      3  CLEAN 3  (3608 txs)
base  doc       1 default  25      3  CLEAN 3  (8202 txs)
base  doc       2 1        25      3  CLEAN 3  (4356 txs)
base  doc       2 default  25      3  CLEAN 3  (6574 txs)
base  doc       4 1        25      3  CLEAN 3  (2847 txs)
base  doc       4 default  25      3  CLEAN 3  (19208 txs)
base  graph     1 1        25      3  CLEAN 3  (4150 txs)
base  graph     1 default  25      3  CLEAN 3  (8056 txs)
base  graph     2 1        25      3  CLEAN 3  (4825 txs)
base  graph     2 default  25      3  CLEAN 3  (6055 txs)
base  graph     4 1        25      3  CLEAN 3  (3710 txs)
base  graph     4 default  25      3  CLEAN 3  (13272 txs)
base  graphg    1 1        25      3  CLEAN 3  (3838 txs)
base  graphg    1 default  25      3  CLEAN 3  (7950 txs)
base  graphg    2 1        25      3  CLEAN 3  (4959 txs)
base  graphg    2 default  25      3  CLEAN 3  (7023 txs)
base  graphg    4 1        25      3  CLEAN 3  (4533 txs)
base  graphg    4 default  25      3  CLEAN 3  (17373 txs)
base  ts        1 1        25      3  CAND 3  (90 txs)
base  ts        1 default  25      3  CLEAN 3  (5789 txs)
base  ts        2 1        25      3  CAND 3  (146 txs)
base  ts        2 default  25      3  CLEAN 3  (8103 txs)
base  ts        4 1        25      3  CAND 3  (183 txs)
base  ts        4 default  25      3  CLEAN 3  (9806 txs)
base  vec       1 1        25      3  CLEAN 3  (4346 txs)
base  vec       1 default  25      3  CLEAN 3  (8991 txs)
base  vec       2 1        25      3  CLEAN 3  (3920 txs)
base  vec       2 default  25      3  CLEAN 3  (6392 txs)
base  vec       4 1        25      3  CLEAN 3  (2549 txs)
base  vec       4 default  25      3  CLEAN 3  (20363 txs)
big   doc       2 1        25      2  CAND 1, CLEAN 1  (1663 txs)
big   doc       2 default  25      2  CAND 1, CLEAN 1  (2549 txs)
big   doc       4 1        25      2  CAND 2  (2342 txs)
big   doc       4 default  25      2  CAND 1, CLEAN 1  (2385 txs)
big   graph     2 1        25      2  CLEAN 2  (2631 txs)
big   graph     2 default  25      2  CLEAN 2  (7319 txs)
big   graph     4 1        25      2  CLEAN 2  (1997 txs)
big   graph     4 default  25      2  CLEAN 2  (5396 txs)
big   graphg    2 1        25      2  CLEAN 2  (3143 txs)
big   graphg    2 default  25      2  CLEAN 2  (8796 txs)
big   graphg    4 1        25      2  CLEAN 2  (1976 txs)
big   graphg    4 default  25      2  CLEAN 2  (3563 txs)
f2    doc       4 2        25      2  CLEAN 2  (5669 txs)
f2    graph     4 2        25      2  CLEAN 2  (4682 txs)
f2    graphg    4 2        25      2  CLEAN 2  (3360 txs)
f2    ts        4 2        25      2  KNOWN-TS-NONATOMIC 2  (79 txs)
f2    vec       4 2        25      2  CLEAN 2  (6032 txs)
ic    doc       1 1        25      3  CLEAN 3  (7919 txs)
ic    doc       1 default  25      3  CAND 1, CLEAN 2  (75346 txs)
ic    doc       2 1        25      3  CLEAN 3  (6194 txs)
ic    doc       2 default  25      3  CAND 1, CLEAN 2  (61001 txs)
ic    doc       4 1        25      3  CLEAN 3  (6804 txs)
ic    doc       4 default  25      3  CLEAN 3  (58810 txs)
icc   doc       1 default  25      6  CAND 1, CLEAN 5  (152567 txs)
icd   doc       1 default  25      6  CLEAN 6  (147884 txs)
ns    doc       2 1        25      3  CLEAN 3  (8249 txs)
ns    doc       2 default  25      3  CLEAN 3  (64312 txs)
ns    doc       4 1        25      3  CLEAN 3  (5433 txs)
ns    doc       4 default  25      3  CLEAN 3  (62163 txs)
ns    graph     2 1        25      3  CLEAN 3  (6965 txs)
ns    graph     2 default  25      3  CLEAN 3  (62855 txs)
ns    graph     4 1        25      3  CLEAN 3  (7933 txs)
ns    graph     4 default  25      3  CLEAN 3  (38587 txs)
ns    graphg    2 1        25      3  CLEAN 3  (4124 txs)
ns    graphg    2 default  25      3  CLEAN 3  (50371 txs)
ns    graphg    4 1        25      3  CLEAN 3  (4699 txs)
ns    graphg    4 default  25      3  CLEAN 3  (35984 txs)
ns    ts        2 1        25      3  CAND 3  (121 txs)
ns    ts        2 default  25      3  CAND 3  (33466 txs)
ns    ts        4 1        25      3  CAND 3  (106 txs)
ns    ts        4 default  25      3  CAND 3  (32410 txs)
ns    vec       2 1        25      3  CLEAN 3  (7522 txs)
ns    vec       2 default  25      3  CLEAN 3  (143648 txs)
ns    vec       4 1        25      3  CLEAN 3  (8727 txs)
ns    vec       4 default  25      3  CLEAN 3  (69709 txs)
sn    graph     2 1        25      3  CLEAN 3  (7283 txs)
sn    graph     2 default  25      3  CLEAN 3  (102925 txs)
sn    graph     4 1        25      3  CLEAN 3  (5006 txs)
sn    graph     4 default  25      3  CLEAN 3  (59866 txs)
sn    graphg    2 1        25      3  CLEAN 3  (6944 txs)
sn    graphg    2 default  25      3  CLEAN 3  (64703 txs)
sn    graphg    4 1        25      3  CLEAN 3  (7610 txs)
sn    graphg    4 default  25      3  CLEAN 3  (39296 txs)
tsk   ts        1 1        25      3  KNOWN-TS-NONATOMIC 3  (114 txs)
tsk   ts        1 default  25      3  CLEAN 1, KNOWN-TS-NONATOMIC 2  (7355 txs)
tsk   ts        2 1        25      3  KNOWN-TS-NONATOMIC 3  (143 txs)
tsk   ts        2 default  25      3  KNOWN-TS-NONATOMIC 3  (16459 txs)
tsk   ts        4 1        25      3  KNOWN-TS-NONATOMIC 3  (155 txs)
tsk   ts        4 default  25      3  KNOWN-TS-NONATOMIC 3  (9018 txs)
vch   vec       2 1        25      2  CLEAN 2  (5250 txs)
vch   vec       2 default  25      2  CLEAN 2  (119165 txs)
vch   vec       4 1        25      2  CLEAN 2  (3079 txs)
vch   vec       4 default  25      2  CLEAN 2  (97824 txs)
```

Reading the table: `base ts` / `ns ts` CAND rows are the old classifier before it knew about the time series non-atomicity: every one of them shows only extra rows from the in-flight transaction, none missing, none wrong (the `tsk` rows are the same workload with the final classifier). `big doc` and `ic doc` CAND rows are candidate 1 (only `T[k]` flagged, nothing else); `big doc` uses default settings only. Not covered by rows: with `txWalFlush=1` time series commits are about 40x slower (about 30 committed transactions in 10 s against about 1,500 with the default), noted only.

## CANDIDATE 1: stale entries in a NOTUNIQUE index after background compaction; ORDER BY returns too many rows

What: after updates of an indexed value run concurrently with the automatic compaction of the index, the non-unique LSM index keeps entries `(old key, rid)` for records whose value is now different, and entries for deleted records. `TypeIndex.iterator()` and `countEntries()` return them, and so does `SELECT k FROM T ORDER BY k` (the plan uses the index): 106,163 rows for a table of 100,000. `db.lookupByKey`, `SELECT ... WHERE k = ?` and `count(*) WHERE k >= 0` stayed correct in the runs (they do not return the stale entries). The unique indexes in the same type were never wrong.

Not crash related: present after a clean close and reopen (`icc` rows), after a kill (`ic`, `big`), and in the standalone repro with no crash. It needs the compaction to run while the writer runs: the sequential version (updates in rounds, `TypeIndex.compact()` called between rounds, or automatic compaction with a pause between rounds) never reproduced (`StaleKeyEntryMin`, 4 of 4 clean). One writer thread is enough.

How often: `repro/StaleKeyEntryMin2.java` (1 index, 50,000 documents, 1 update per transaction, 10 s, `indexCompactionMinPagesSchedule=2`, index page 16384): 5 of 5 runs BAD on JDK 25 (64 to 466 stale entries) and 5 of 5 on JDK 21 (see out/repro-min2.log). With ALL DEFAULT settings (index page 256 KB, min pages 10; 100,000 documents, 4 updates per transaction, 90 s): 1 of 1 on JDK 25 (6,118 stale entries), 2 of 2 on JDK 21 (9,790 and 18,528). The larger `StaleKeyEntry.java` (3 indexes, inserts, updates, deletes; 40 s): 23 of 24 runs BAD (JDK 25: 8 of 8 with the unique u index, 8 of 8 without it; JDK 21: 7 of 8). In the crash matrix with default settings (`big doc`, 40x larger transactions): 5 of 8 cycles. The size of the damage grows with how long compaction and updates overlap.

Minimal repro, steps: `./run-repro.sh repro/StaleKeyEntryMin2.java 25 mytag 10 1 16384 0 50000` (JDK 25; use 21 for JDK 21). It creates `T(k INTEGER)` with `CREATE INDEX ON T (k) NOTUNIQUE`, sets `indexCompactionMinPagesSchedule=2` and `indexDefaultPageSize=16384` in `GlobalConfiguration`, loads 50,000 documents, updates `k` of one random document per transaction for 10 s, waits 3 s, then compares `TypeIndex.iterator`, `countEntries()` and `SELECT k FROM T ORDER BY k` with the record scan and prints one `RESULT ... BAD|ok` line. Default-settings version: `./run-repro.sh repro/StaleKeyEntryMin2.java 25 mytag 90 4 0 0 100000 10`.

Suspicion (not checked in the engine source, not available locally): a removal entry written to the mutable index file while a compaction of that index is running is lost when the compacted file replaces the old ones. Also seen once in that setting at shutdown: `DatabaseMetadataException: Cannot flush pages on disk because file '...nuctidx' is closed` (compaction running while the database closes); not reduced.

## KNOWN (not a new candidate): time series rows of an uncommitted transaction survive kill -9

Same as crash-verify-20261011 TsPartialTx (rollback of a time series INSERT leaves the rows). In my cycles, killed during a transaction of 20-100 INSERTs, 3 to 60 of its rows were stored; committed samples were never missing; counts, per-tag min/max and window counts agreed with the stored rows, also after a COMPACT after the reopen. Seen with default flush (when the log is not fsynced and the writers run faster), `txWalFlush=1` and `=2`; `tsk` rows.

## Not tested

- Power loss or OS crash (only kill -9 of the JVM; the page cache survives, so `txWalFlush` modes could not show a difference).
- Hub deletion while others add edges to it (only vertices owned by one thread were deleted; the hubs are never deleted); DETACH DELETE of a vertex with edges from other threads.
- Vector index compaction on its own trigger (the delete-heavy `vch` set may or may not have reached the threshold; the logs were not checked for it); `COMPACT INDEX` explicit calls during a kill.
- Graph Analytical View with UPDATE MODE SYNCHRONOUS; only ASYNCHRONOUS.
- HA / server mode, remote transactions, and any engine other than this build.
- JDK 21 for the crash matrix (only the candidate's repro ran on JDK 21, as asked).
- Whether candidate 1 is already known upstream (one `gh search issues` for the words found nothing; not exhaustive).
