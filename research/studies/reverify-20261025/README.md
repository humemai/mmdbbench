REMOVE WHEN: the two drafts (E07-comment-10712.md, E09-issue-fusedpq-sql.md) are posted or dropped and the hand-back of 2026-10-25 is read.

# Re-verification of five engine candidates, 2026-10-25

Untimed. Nothing posted, nothing pushed. Engines: the 26.10.2 release (wheel `arcadedb-embedded` 26.10.2.post1, jars of engine build `e854692736`; images `arcadedata/arcadedb:26.10.2` and `26.10.2-native-amd64`), the engine of our bindings main wheel (`~/build-scratch/wheel-main-78e97b1cff`, engine 26.11.1-SNAPSHOT, fork build `f8c5f24b0f`: an upstream-main merge of 2026-10-22 that is BEFORE the fixes of #10508 and #10572), and upstream main `d9faba8ca3` (CI-built jars in `~/build-scratch/jars-d9faba8ca3`; upstream HEAD `c5dc1111cc` is one docs-only commit later). JDK 25.0.4.1, cores 8-15 (E-08 through `quiet_build.sh`, HEAVY_CPUS=8-9).

| Candidate | Release | Bindings-main engine | Upstream main | Already filed | Draft |
|---|---|---|---|---|---|
| E-06 read-only close rewrites statistics.json / last-tx-id.bin | reproduces (count(*) 1000, scan 1500, CHECK DATABASE totalErrors 1, last-tx-id 4 -> 3) | reproduces (same numbers) | fixed (ro close rewrites no file, count(*) 1500, totalErrors 0, last-tx-id 4 -> 4) | #10507 (ours, closed), fixed by #10508 and #10572 (milestone 26.11.1) | none needed |
| E-07 count(*) under REPEATABLE_READ | reproduces (scan 100, count(*) 149) | reproduces | reproduces | not as such; related #10712 (ours, open) | E07-comment-10712.md (comment) |
| E-08 vector search misses records during COMPACT INDEX | filed repro (insert mode, N 50,000, M 500): 227 passes during the compaction, 0 with a record missing; not reproducing | not tested | not tested (lvca and we verified the fix on main `354396071e` in #9241) | #9241 (ours, closed), fixed by #9252 (26.10.1) | none needed |
| E-09 fusedPQ not read by SQL vectorNeighbors | n/a (26.10.2 has no `fusedPQ` setting: it always writes the codes and the reader is off, #10514) | not tested | shown by test (class-load log) | the 26.10.2 state is #10514 (ours, closed, fixed by #10545); the remaining gap is not filed | E09-issue-fusedpq-sql.md (public issue) |
| Native image SqlAstInspector hole | reproduces on `26.10.2-native-amd64`: `SELECT (INSERT ... a = 3)` and `LET $y = (INSERT ... a = 4)` return 200 and persist through `POST /api/v1/query` | not tested | fixed on `26.11.1-SNAPSHOT-native-amd64` (built from `d9faba8ca3`): all 5 nested shapes 400, state unchanged | reported privately: GHSA-84m7-76gh-rm42 (fixed, our reply of 2026-10-24 is in it) and addendum GHSA-ww64-52x2-w3x2 | none; the old public ISSUE-DRAFT.md in `native-inspector-20261022` must stay unposted |

Files here: `E06RoStale.java` (the repro of #10507, unchanged), `E07RrCount.java`, `E09FusedPq.java`, `native-inspector-repro.sh` (copy of the one in native-inspector-20261022), `make_drafts.py` (fills both drafts from `out/`), `out/` (raw outputs: `e06-*`, `e07-*`, `e08-release-26.10.2.txt`, `e09-run.txt`, `native-*.txt`). The E-08 harness is `../vector-under-load-20261005/src/VectorSearchDuringCompaction.java` (copied, unchanged). The under-load variant of E-08 (`CompactionUnderLoad.java`, the 29-42 s table) was not re-run: the filed table was measured before #9252 and no fix verification used it.

Notes that matter beyond the drafts:

- The bindings main wheel still carries the E-06 bug (its engine predates #10508). The bindings docs line "do not close a read-only handle that outlived another process's commit" stays true for the 26.10.2 release and for that wheel until the next engine sync; it becomes obsolete with the sync that brings in #10508.
- E-07 is consistent with the documented contract (the `TRANSACTION_ISOLATION_LEVEL` javadoc says page-level), which is why the draft is a documentation question on #10712 and not a bug report.
- E-09 evidence is one run on a tiny index (6,000 vectors, 64 dimensions, 16 subspaces); JFR was not available (`jfr` is not in the system JDK), so the proof is the class-load log: `FusedPQDecoder` is never loaded by 100 SQL queries and is loaded by 100 direct `findNeighborsFromVector` calls. The fallback when the heap PQ is not loaded was not tested.
