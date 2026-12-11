# Index of studies

One row per study directory: the number of published files and the first line of its rules or README. Studies arrive in four parts; the final-wheel kits are described in [README.md](README.md).

| study | files | first line of README |
|---|---|---|
| `10661-fix-ab-laptop-20261025` | 7 | A/B for the #10661 fix: capacity of the pending index-key map (prepared 2026-10-25, nothing timed yet) |
| `10704-fix-ab-laptop-20261025` | 8 | A/B for the #10704 fix: LSM_VECTOR default search beam (prepared 2026-10-25, nothing timed yet) |
| `adb13766-fix-20261201` | 14 | 2026-12-01: loop bug fixed after round 14 |
| `age-2587-verify-20261019` | 3 |  |
| `agent-memory-20261028` | 17 | Agent memory through the Python bindings: which settings keep query latency low and reads complete while the vector graph rebuilds (timed ab |
| `agent-memory-2612-20261127` | 14 | Agent memory at 100,000 vectors on the release pair (humemai/mmdbbench#105): rules for the December run |
| `agg-parallel` | 5 |  |
| `algo-diff-20261017` | 23 |  |
| `alloc-rank-20261023` | 13 | Next ArcadeDB allocation hotspots after the RidHashSet fix (2026-10-23) |
| `arango-rehearsal-20261005` | 5 |  |
| `arrow-gate-20261021` | 2 |  |
| `arrow-vector-fix-ab-20261110` | 14 | Does the JVM Arrow vector-conversion fix close the post1 gap? (A/B of the fix against the released 26.11.1 JVM wheel, WAL matched both ways, |
| `arrow-vertex-durability-matched-20261110` | 10 | Arrow vertex loads on the JVM wheel: is the speed and memory gap the WAL or the glue? (matched-durability probe, prepared 2026-11-10) |
| `async-pending-20261103` | 3 |  |
| `async-proxy-probe-20261104` | 3 | Step 0 probe for BACKLOG TA-4 (J-16): does the JVM async executor build one JPype proxy class per callback? (prepared 2026-11-04) |
| `backup-diff` | 11 |  |
| `best-practice-20261004` | 6 |  |
| `binary-rerank-cost-20261105` | 4 | BINARY rerank cost: Java repro and upstream issue draft (2026-11-05) |
| `bind-318-validation-20261112` | 5 | ArcadeData/arcadedb-python#318: what the Python-side step before json.dumps costs, old against new |
| `bind-371-fix-20261112` | 6 |  |
| `bind316-319-2612dev2-laptop-20261207` | 14 | Kit bind316-319-2612dev2-laptop-20261207 (ArcadeData/arcadedb-python #316 and #319): a copy of bind316-319-laptop-20261127 (never run) with  |
| `bind316-319-laptop-20261127` | 12 |  |
| `bind316-319-laptop-20261207-2612final` | 12 | Kit bind316-319-laptop-20261207-2612final (ArcadeData/arcadedb-python #316 and #319), a copy of bind316-319-2612dev2-laptop-20261207 with th |
| `bindings-ab-20261021` | 32 | Bindings A/B study (2026-10-21): new Python-binding APIs against the recommended ones |
| `bindings-ab-2612dev2-laptop-20261205` | 22 | I am writing the rules of this measurement down before its first timed run. |
| `bindings-ab-2612dev2c-laptop-20261207` | 21 | Lanes: this kit accepts the laptop lanes compare1, compare2, compare3 and compare4 (run_ab.sh refuses any other lane, or a lane whose cores  |
| `bindings-ab-2612final-laptop-20261206` | 21 | Lanes: this kit accepts the laptop lanes compare1, compare2, compare3 and compare4 (run_ab.sh refuses any other lane, or a lane whose cores  |
| `bindings-ab-laptop-20261023` | 15 | bindings-ab-laptop (2026-10-23) |
| `bindings-ab-laptop-20261207-2612final` | 21 | Lanes: this kit accepts the laptop lanes compare1, compare2, compare3 and compare4 (run_ab.sh refuses any other lane, or a lane whose cores  |
| `bindings-defaults-audit-20261021` | 16 |  |
| `bindings-discovery-20261103` | 41 | bindings-discovery-20261103: D-2 crossing census and D-3 path profiles (UNTIMED) |
| `bindings-g1-regression-20261110` | 20 | bindings-g1-regression-20261110 |
| `bindings-ingest-20261020` | 2 |  |
| `bindings-ingest-profile-20261109` | 5 | Both wheels, ingest shapes of the paper campaign: how much of the load wall is Python glue, and where #318, #324 and #325 would help (untime |
| `bindings-move-20261023` | 2 |  |
| `bindings-native-memory-20261110` | 7 | Where does the extra anonymous memory of the post1 native wheel come from? (n_li_date, n_e2_ar) |
| `bindings-params-20261020` | 1 |  |
| `bindings-paths-20261020` | 2 |  |
| `bindings-post1-glue-ab-laptop-20261109` | 15 | Bindings 26.11.1 against the post1 candidate: the glue-fix figures (timed laptop A/B, `ab.py` ABBA, prepared 2026-11-09) |
| `bindings-profile-20261025` | 13 | bindings-profile-20261025: where does the wall go in the Python bindings (UNTIMED) |
| `bindings-readpath-profile-20261109` | 5 | Native wheel, large columnar reads: which cause dominates (untimed profile, prepared 2026-11-09) |
| `bindings-rehunt-20261014` | 25 |  |
| `bindings-robust-20261021` | 27 |  |
| `bisect-gavlsq-s1-03635fd1fb` | 5 |  |
| `bisect-gavlsq-s2-c3a88812cc` | 5 |  |
| `bisect-gavlsq-s3-a945e0411e` | 5 |  |
| `bisect-gavlsq-s4-39a05c7992` | 5 |  |
| `broad-prefilter-ab-20261030` | 6 | broad-prefilter-ab-20261030 |
| `bucket-freespace-20261022` | 7 | bucket-freespace-20261022: does the per-insert slot walk in LocalBucket.getFreeSpaceInPage cost real time on a JIT JVM? |
| `bucket-freespace-ab-20261022` | 109 | bucket-freespace-ab: what does ArcadeData/arcadedb#10577 gain a Python user? (ab.py study, prepared 2026-10-22, NOT yet run) |
| `bucket-freespace-ab-laptop-20261023` | 2 | bucket-freespace-ab-laptop (2026-10-23) |
| `build-graph-now-probes-20261102` | 5 | build_graph_now() probes on the native and the JVM package (untimed, 2026-11-02) |
| `build-scratch-scripts` | 120 | Scripts moved out of ~/build-scratch (2026-10-30) |
| `bulk-delete-reuse-10709-laptop-20261026` | 11 | What does ArcadeData/arcadedb#10709 cost a churn workload through the bindings? Timed ab.py plus file sizes, both wheels (prepared 2026-10-2 |
| `bulk-update-delete-20261204` | 11 | bulk-update-delete-20261204 (arcadedb-python #360): changing or removing many existing records, four shapes, both wheels |
| `bulk-update-delete-ab-laptop-20261026` | 19 | Changing or removing many existing records through the shipped Python API: one statement, a key loop, or the record API (timed ab.py on the  |
| `bulk-update-delete-laptop-20261207-2612final` | 11 | bulk-update-delete-laptop-20261207-2612final (arcadedb-python #360): changing or removing many existing records, four shapes, both wheels |
| `chunk181-20261128` | 9 | chunk181: graph chunks of 64 slots against 1,024 (tiervec#181) |
| `churn-space-20261026` | 7 | Churn space reuse: graph_batch never reuses freed pages (2026-10-26) |
| `close-hang-e382db4fbc-20261023` | 7 | Close hang at e382db4fbc (#10629): Issue6125SnapshotBarrierAndCapTest |
| `close-per-index` | 5 |  |
| `cmp-rerun-hold10-20261130` | 11 |  |
| `comparator-reruns-20261113` | 16 | Comparator reruns at n=3: three PG+AGE cells and their controls (2026-11-13) |
| `concurrency-20261004` | 22 |  |
| `concurrency-contract-20261024` | 18 | Concurrency contract of the embedded Python bindings (probes, 2026-10-24) |
| `concurrency-index-20261018` | 9 |  |
| `concurrency-index-20261019` | 4 |  |
| `concurrency-ladder-20261204` | 13 |  |
| `concurrency-oltp-ab-laptop-20261026` | 13 | Native vs JVM wheel under concurrent load and on single-thread OLTP: timed ab.py on the laptop night queue (prepared 2026-10-26) |
| `crash-consistency-20261017` | 21 |  |
| `crash-consistency-2eed9d4a93` | 22 | REMOVE WHEN: the 26.11.1 candidate crash matrix is read (2026-10-21 copy of crash-consistency-20261017 for newest main 2eed9d4a93; LIB point |
| `crash-consistency-7f65a6e642` | 22 | REMOVE WHEN: the 26.11.1 candidate crash matrix is read (2026-10-21 copy of crash-consistency-20261017 for newest main 2eed9d4a93; LIB point |
| `crash-recovery-20261010` | 2 |  |
| `cratedb-dense-timeout-audit-20261104` | 3 |  |
| `cratedb-oltp-2612-20261127` | 16 |  |
| `cratedb-oltp-2612-hold10-20261130` | 12 |  |
| `crud-group-readtimeout-20261104` | 4 |  |
| `crud-parity-20261114` | 28 | CRUD parity of the Python bindings, both wheels (2026-11-14) |
| `cypher-diff-20261017` | 35 |  |
| `cypher-listkey-20261018` | 4 |  |
| `cypher-min-range-20261129` | 7 |  |
| `cypher-subtype-index` | 4 |  |
| `cypher-temporal-20261017` | 12 |  |
| `cypher-vector-search-20261027` | 4 | cypher-vector-search-20261027 |
| `cypher-vs-sql-ab-laptop-20261026` | 13 | SQL or openCypher through the Python API: which language is faster for which query shape, on each wheel (timed ab.py on the laptop night que |
| `cypher-writes` | 4 |  |
| `cypher-writes-20261017` | 44 |  |
| `data-ldbc-20261204` | 5 |  |
| `data-text-vector-20261204` | 4 |  |
| `data-tpc-tsbs-20261204` | 8 |  |
| `date-json-20261019` | 1 |  |
| `ddl-cost` | 7 |  |
| `ddl-floor-20261111` | 4 | DDL floor: the per-statement schema write cost (2026-11-11) |
| `ddl-floor-pr11521-20261112` | 14 | Pre-verification of ArcadeData/arcadedb PR 11521 (fixes #11514), 2026-11-12 |
| `ddl-race` | 2 |  |
| `dense-rep1-20261103` | 4 | Why the dense large-tier cells of qC06 (rep 1) ran slow, 2026-11-03 |
| `dense-tail-20261021` | 25 |  |
| `diag-provider-order-20261031` | 3 | diag() picks jvector's provider before the engine does (prepared 2026-10-31 15:42 KST) |
| `discussion-9391-20261018` | 6 |  |
| `docs-sweep-20261104` | 1 |  |
| `document-lanes-mini-20261205` | 6 |  |
| `document-lanes-real-20261205` | 4 |  |
| `drill-harmless-20261120` | 2 | Harmless study for the real-process drills of humem-ops#252 (laptop) and #429 (mini). It sleeps 8 seconds and appends one row to ab/ab.txt.  |
| `drill-harmless-long-20261120` | 2 | Harmless study for the real-process drills of humem-ops#252 (laptop) and #429 (mini). It sleeps 8 seconds and appends one row to ab/ab.txt.  |
| `driver-hotpath-laptop-20261023` | 29 | Python driver hot path (arcadedb-drivers #108 / PR #109), re-measure on v0.3.0+ main, 2026-10-23 |
| `duckpgq-oom-20261025` | 4 |  |
| `durability-platforms-20261030` | 1 |  |
| `durability-wal-ab-laptop-20261026` | 13 | Durability and page-cache settings through the Python API: timed ab.py on the laptop night queue (backlog D-03, prepared 2026-10-26) |
| `e2-recall-point-20261025` | 4 | e2/e2atom vector step: one recall operating point (2026-10-25) |
| `eix-import-gc-20261125` | 13 | Native IMPORT DATABASE: does a larger initial heap cut the time, and the growth with size? |
| `eix-import-gc-20261125b` | 14 | Native IMPORT DATABASE: does a larger initial heap cut the time, and the growth with size? |
| `eix-import-prof-20261126` | 12 |  |
| `engine-alloc-prs-ab-laptop-20261026` | 11 | Do the two allocation PRs change engine speed? Timed A/B/C/D on the laptop night queue (prepared 2026-10-26, nothing timed yet) |
| `engine-ro-iso-20261021` | 6 |  |
| `equality-consistency` | 5 |  |
| `exact-scan-microbench-20261106` | 12 | Java exact scan versus graph search: what a SIMD brute force costs per query (jvector VectorUtil, 1 to 4 threads, JDK 21 and 25, laptop, pre |
| `exact-vs-graph-agent-memory-20261101` | 13 |  |
| `exact-vs-graph-extension-20261107` | 31 |  |
| `exact-vs-graph-memory-profile-20261106` | 7 | Memory of exact scan versus LSM_VECTOR graph search: an untimed paired profile (laptop heavy lane, native and JVM wheels of the release pair |
| `export-compression-java-20261112` | 16 | What a compression setting would save in EXPORT DATABASE, on the engine API (Java, JDK 21 and 25, directional, prepared 2026-11-12) |
| `export-compression-pr11540-20261112` | 18 | End-to-end verification of ArcadeData/arcadedb PR 11540 (lvca, "EXPORT DATABASE compresses on a thread pool, with compressionLevel and compr |
| `export-import-20261111` | 8 | Export and import of an ArcadeDB database: time, memory and exactness, native wheel and JVM wheel (untimed laptop study, prepared 2026-11-11 |
| `export-import-r3-20261112` | 7 | R3 again: do types, property names with declared types, and index definitions survive EXPORT then IMPORT, on both wheels? (untimed laptop ch |
| `export-overwrite-pr11524-20261112` | 9 | Pre-verification of ArcadeData/arcadedb PR 11524 (lvca, fixes #11523), 2026-11-12 |
| `export-overwrite-pr11524-head2-20261112` | 9 | Re-verification of ArcadeData/arcadedb PR 11524 at its second head (lvca, fixes #11523), 2026-11-12 |
| `export-overwrite-pr11524-head3-20261112` | 9 | Re-verification of ArcadeData/arcadedb PR 11524 at its third head (lvca, fixes #11523), 2026-11-12 |
| `export-profile-20261112` | 34 | Where the time goes in EXPORT DATABASE and IMPORT DATABASE for a vector-heavy database (untimed, directional, JFR profile, prepared 2026-11- |
| `external-cypher-20261018` | 5 |  |
| `external-prs-20261018` | 3 |  |
| `failure-triage-20261020` | 2 |  |
| `find-nearest-load-k-ab-laptop-20261026` | 15 | find_nearest: merge the bucket hits by score, then load only the final k (ArcadeData/arcadedb-python#51): timed ab.py on the laptop night qu |
| `find-nearest-native-ab-laptop-20261103` | 23 | Native find_nearest: query as one float32 array (#203) and hits without the indexed vector (#204): timed ab.py on the laptop (prepared 2026- |
| `find-nearest-optin-ab-laptop-20261104` | 17 | Native find_nearest: the explicit opt-in `include_vector=False` (PR #204 reworked, stacked on #203): timed ab.py on the laptop (prepared 202 |
| `first-batch-step0-20261031` | 1 |  |
| `first-rep-273-laptop-20261207` | 6 | First repetition slower than repetitions 2 and 3: which cause (humemai/mmdbbench#273) |
| `first-rep-273-laptop-20261212` | 6 | First repetition slower than repetitions 2 and 3: which cause (humemai/mmdbbench#273) |
| `fixture-5397-review` | 6 |  |
| `float-scan` | 5 |  |
| `footprint-agent-memory-20261024` | 6 | Footprint at agent-memory scale (2026-10-24) |
| `footprint-ladder-2612dev2-laptop-20261206` | 7 | footprint-ladder-2612dev2-laptop-20261206 (arcadedb-python #346, step 1 of its plan) |
| `footprint-ladder-laptop-20261207-2612final` | 7 | footprint-ladder-laptop-20261207-2612final (arcadedb-python #346, step 1 of its plan) |
| `free-threading-20261022` | 21 |  |
| `fresh-code-10258-20261019` | 9 |  |
| `fresh-code-10261-20261019` | 7 |  |
| `fresh-code-10344-20261020` | 3 |  |
| `fresh-code-20261017` | 11 |  |
| `fresh-code-20261018` | 11 |  |
| `fresh-code-20261018d` | 8 |  |
| `fresh-code-20261019` | 20 |  |
| `fresh-code-20261019-poly` | 3 |  |
| `fresh-code-2eed9d4a93-20261021` | 16 |  |
| `fresh-code-66e6cadca0-20261021` | 9 |  |
| `fresh-code-7f65a6e642-20261022` | 20 |  |
| `fresh-code-diff-20261010` | 15 |  |
| `fsync-per-commit` | 2 |  |
| `fulltext-20261017` | 5 |  |
| `fulltext-measure-20261107` | 16 | Step 0 of full-text and hybrid retrieval: measure what ArcadeDB already has (release 26.11.1, engine a3a5d12457, JDK 25 and 21, laptop cores |
| `gap-triage-20261010` | 10 |  |
| `gap-triage-20261013` | 22 |  |
| `gap-triage-20261018` | 6 |  |
| `gap-triage-20261021` | 6 |  |
| `gav-algo-fuzz-20261019` | 22 |  |
| `gav-bool-mid-20261020` | 4 |  |
| `gav-crossdelete-20261018` | 20 |  |
| `gav-edgeprop-race-20261020` | 2 |  |
| `gav-fuzz-20261019` | 8 |  |
| `gav-lifecycle-20261010` | 5 |  |
| `gav-lsqb-shape-20261009` | 2 |  |
| `gav-overlay-cost-20261020` | 5 |  |
| `gav-overlay-del-20261020` | 6 |  |
| `gav-per-edge` | 5 |  |
| `gav-restore-7f65a6e642` | 12 | GAV restore after reopen: example 21 Phase 6 fails on the synced engine (7f65a6e642) |
| `gav-schema-20261021` | 9 |  |
| `gav-stale-prop-20261019` | 2 |  |
| `gav-subtype-20261017` | 8 |  |
| `gav-triage-20261129` | 11 |  |
| `gav-triangle-rows-20261018` | 2 |  |
| `gav-view-26102-check-20261104` | 1 |  |
| `gav-write-load-20261020` | 4 |  |
| `gc-split-native-20261023` | 5 | Native Serial GC: young versus full share on the large workload (2026-10-23) |
| `gc-survivors-20261023` | 26 | What survives ArcadeDB's young collections in the bulk-load phases (2026-10-23) |
| `geo-20261017` | 6 |  |
| `geo-diff` | 2 |  |
| `ghost-edge-probe-10658-laptop-20261026` | 12 | What does #10458's ghost-edge probe cost real graph workloads? (ArcadeData/arcadedb#10658, prepared 2026-10-26, nothing timed yet) |
| `global-timer-teardown-20261102` | 4 | global-timer-teardown: GlobalConfiguration's eager daemon Timer and the native isolate teardown |
| `graal-g1-20261024` | 22 | Oracle's open G1 port for Native Image vs Serial, on ArcadeDB's bulk load (2026-10-24) |
| `graalmaster-vectorapi-ab-20261030` | 10 |  |
| `graph-olap` | 2 |  |
| `graph-olap-sf1-20261018` | 4 |  |
| `graphbatch-caller-tx-20261005` | 6 |  |
| `gremlin-diff-20261017` | 10 |  |
| `gremlin-writes-20261017` | 15 |  |
| `halloween` | 7 |  |
| `hash-diff` | 6 |  |
| `heap-default-robustness-20261022` | 4 |  |
| `heap-pin-ab-20261022` | 6 | heap-pin A/B (2026-10-22) |
| `hf-openalex-20261204` | 8 |  |
| `history-cost` | 16 |  |
| `hop3-cypher` | 4 |  |
| `http-isolation-20261019` | 3 |  |
| `hunt-acl-20261004` | 33 |  |
| `hunt-bindings-engine-20261003` | 34 |  |
| `hunt-crash-20261003` | 24 |  |
| `hunt-cypher-20261003` | 40 |  |
| `hunt-docs-20261003` | 87 |  |
| `hunt-graph-20261003` | 11 |  |
| `hunt-gremlin-20261004` | 38 |  |
| `hunt-mongo2-20261004` | 32 |  |
| `hunt-parser-20261003` | 31 |  |
| `hunt-plugins-20261003` | 50 |  |
| `hunt-protocol-20261003` | 40 |  |
| `hunt-schema-20261003` | 55 |  |
| `hunt-sqlagg-20261003` | 46 |  |
| `hunt-sqlmeta-20261003` | 35 |  |
| `hunt-tsvec-20261003` | 3 |  |
| `hunt-tx-20261003` | 56 |  |
| `hunt-vector-20261003` | 23 |  |
| `hx2-client-20261128` | 4 | hx2-client: client-only cost of a one-row query on httpx, httpx2, and http.client |
| `hx2-server-20261128` | 3 | hx2-server: what an `arcadedb-driver` user would feel from httpx2 against a real ArcadeDB server |
| `hygiene-20261013` | 1 |  |
| `idxread-357` | 6 | idxread-357: the read side of the index recommendation (ArcadeData/arcadedb-python #357) |
| `idxread-357-20261205` | 8 | idxread-357: the read side of the index recommendation (ArcadeData/arcadedb-python #357) |
| `idxread-357-laptop-20261207-2612final` | 6 | idxread-357: the read side of the index recommendation (ArcadeData/arcadedb-python #357) |
| `import-quoted-settings-20261112` | 14 | Verification of ArcadeData/arcadedb#11367 (quoted WITH setting names) on its merge commit, 2026-11-12 |
| `index-build-mode-20261018` | 14 |  |
| `index-build-unique-20261019` | 9 |  |
| `index-scan-matrix` | 6 |  |
| `index-types-read-ab-laptop-20261026` | 17 | What the index types buy at read time, on both wheels (timed ab.py on the laptop night queue; prepared 2026-10-26) |
| `ingest-crash-20261110` | 5 | Crash-mid-ingest check of the bindings (untimed, a CORRECTNESS study, no speed claim) |
| `ingest-index-matrix-ab-laptop-20261026` | 12 | Bulk-load index strategy on both wheels: index before or after the load, which type, what a wide row or a vector column costs (timed ab.py o |
| `ingest-integrity-stress-20261110` | 5 | Ingest integrity stress: do the ingest paths of both released wheels ever lose, duplicate or alter a row? (untimed, prepared 2026-11-09) |
| `ins16-20261127` | 6 | I am writing the rules of this study down before its first run on the benchmark host. |
| `insert-many-temporal-ab-laptop-20261025` | 16 | insert_many with a datetime per row: timed ab.py on the laptop night queue (prepared 2026-10-25) |
| `insert-many-temporal-ab-laptop-20261104` | 16 | Native insert_many with a datetime per row: timed ab.py on the laptop (prepared 2026-11-04) |
| `instrument-2612-smoke-20261103` | 3 | Instrument 2026-12 smoke on real cgroups (PR humemai/arcadedb-embedded-python#559) |
| `io-double-count-20261106` | 2 | io.stat double count (issue humemai/arcadedb-embedded-python#555) |
| `issue5596-check-20261022` | 3 | Issue5596MergeCoverageTest.aCleanAppendConflictIsStillMerged vs #10577 (2026-10-22) |
| `issue6655-check-20261023` | 1 | Issue6655StaleGraphPrefixReuseTest on ArcadeData/arcadedb PR #10586 (2026-10-23) |
| `jpype-crossings-20261022` | 4 |  |
| `jpype-glue-ab-20261022` | 12 | JPype glue A/B (2026-10-22) |
| `jpype-glue-ab-laptop-20261023` | 2 | jpype-glue-ab-laptop (2026-10-23) |
| `jpype180-20261129` | 18 |  |
| `json-list-untagged-ab-laptop-20261104` | 16 | Native to_json_list: skip the json_native walk when no reply was tagged: timed ab.py on the laptop (prepared 2026-11-04) |
| `jsonl-roundtrip-20261021` | 10 |  |
| `jv771-main-20261201` | 14 | jv771-main: native against Panama on jvector main, AVX2 laptop (2026-12-01) |
| `jv771-pr866-20261202` | 13 | jv771-pr866: native bulk scoring (PR 866) against Panama on jvector, AVX2 laptop (2026-12-02) |
| `jv863-20261201` | 11 |  |
| `jvector-402-20261021` | 21 |  |
| `jvector-777-20261103` | 6 |  |
| `jvector-call-laptop-20261022` | 6 | jvector-call-laptop-20261022 |
| `jvector-lucene-fp32-work-20261104` | 10 | jvector vs Lucene fp32: why does Lucene take 0.635x of jvector's p50? (per-query work probe) |
| `jvector-native-platforms-20261030` | 1 |  |
| `jvh121-20261125-results` | 2 |  |
| `jvm-aot-ab-20261022` | 20 | jvm-aot-ab: JDK 25 AOT cache vs no cache, ab.py study (queued 2026-10-22) |
| `jvm-aot-ab-laptop-20261022` | 10 |  |
| `jvm-aot-cache-20261022` | 9 |  |
| `jvm-aot-default-ab-laptop-20261025` | 14 | Should the JVM wheel turn the JDK 25 AOT cache on by default? Timed ab.py on the laptop night queue (prepared 2026-10-25) |
| `jvm-aot-robust-20261024` | 5 |  |
| `jvm-arrow-vector-conversion-20261110` | 21 |  |
| `jvm-async-proxy-ab-laptop-20261104` | 23 | JVM wheel: `AsyncExecutor` proxy classes defined once per process, timed ab.py on the laptop (prepared 2026-11-04, DECISIONS #240 pre-regist |
| `jvm-coldstart-313-2612dev2-laptop-20261207` | 19 | Kit of the JVM cold-start study (ArcadeData/arcadedb-python#313, the measurement half). Lanes: run_ab.sh accepts the laptop lanes compare1 t |
| `jvm-coldstart-313-laptop-20261207-2612final` | 15 | Kit of the JVM cold-start study (ArcadeData/arcadedb-python#313, the measurement half). Lanes: run_ab.sh accepts the laptop lanes compare1 t |
| `jvm-commitsize-ab-laptop-20261026` | 13 | Bulk-insert commit size on the JVM build: timed ab.py on the laptop night queue (backlog J-06, prepared 2026-10-26) |
| `jvm-create-vertices-jarray-ab-laptop-20261104` | 18 | JVM wheel: `GraphBatch.create_vertices` with `to_java_float_array` vectors, timed ab.py on the laptop (prepared 2026-11-04) |
| `jvm-crossings-concurrency-ab-laptop-20261104` | 18 | JVM wheel under concurrency: do the crossing cuts of PR 214 lower the cost of a mixed window of Python threads? Timed ab.py on the laptop (p |
| `jvm-crossings-concurrency-probe-20261104` | 5 | jvm-crossings-concurrency-probe-20261104: step 0 of BACKLOG TA-10 (UNTIMED, lock/futex share and ops/s of the mixed window at 1, 2 and 4 Pyt |
| `jvm-flags-ab-laptop-20261025` | 14 | JVM wheel: compact object headers and GC choice (prepared 2026-10-25, timed run queued, not run) |
| `jvm-gb-shapes-ab-laptop-20261104` | 17 | JVM wheel: `GraphBatch.create_vertices` and `new_edges` with list, dict and datetime properties, timed ab.py on the laptop (prepared 2026-11 |
| `jvm-gb-shapes-probe-20261104` | 3 | TA-6 step 0: GraphBatch property shapes, per-row cost (prepared 2026-11-04) |
| `jvm-gc-ab-laptop-20261026` | 12 | Garbage collector A/B on the JVM build: G1 vs ParallelGC vs Shenandoah vs ZGC, timed ab.py on the laptop night queue (prepared 2026-10-26) |
| `jvm-reader-crossings-ab-laptop-20261104` | 22 | JVM wheel: `Document.to_dict`, `Result.to_dict`, property names and `ResultSet` iteration, timed ab.py on the laptop (prepared 2026-11-04) |
| `jvm-readpath-glue-ab-laptop-20261025` | 11 | JVM wheel read path: fewer JPype crossings per call, timed ab.py on the laptop night queue (prepared 2026-10-25) |
| `jvm-readpath-glue-ab-laptop-20261103` | 15 | JVM wheel read path: fewer JPype crossings per call, timed ab.py on the laptop (prepared 2026-11-03, revives jvm-readpath-glue-ab-laptop-202 |
| `ladybug-vector-ext-20261025` | 4 | ladybug 0.21.2 cannot LOAD vector (2026-10-25): the #129 re-run on 0.22.0, and the re-pin |
| `ladybug0231-2612-hold10-20261130` | 11 |  |
| `landing-rehearsal-20261114` | 5 |  |
| `lane-layout-20261205` | 18 | lane-layout-20261205: pre-registration |
| `lane-layout-laptop-20261206` | 13 | lane-layout-laptop-20261206: pre-registration |
| `lane-layout-mini-e4-20261206` | 11 | lane-layout-mini-e4-20261206: pre-registration addendum |
| `lane-probe-laptop-20261124` | 3 |  |
| `lanes599-laptop-20261128` | 10 | Wider and more numerous compare lanes (tae898/humem-ops#599): rules, fixed before any run |
| `lanes599-mini-20261128` | 7 | Wider and more numerous compare lanes (tae898/humem-ops#599): rules, fixed before any run |
| `laptop-night-queue-20261022` | 5 | Laptop timed queue (2026-10-22, continuous since 2026-10-23, DECISIONS #209) |
| `limit-cancel-noise-20261026` | 3 |  |
| `limit-interrupt-close` | 2 |  |
| `list-index-matrix` | 8 |  |
| `literal-params` | 2 |  |
| `lookup-bisect-20261024` | 8 | Timed bisect of the indexed point-lookup regression (prepared 2026-10-24) |
| `lookup-regression-screen-20261024` | 4 | Lookup regression screen (2026-10-24) |
| `lsm-churn-growth-20261029` | 4 | LSM index file growth under a documents-only churn (2026-10-29) |
| `lucene-option-proposal-20261104` | 2 |  |
| `many-databases-20261018` | 2 |  |
| `many-small-indexes-20261107` | 1 | Many small vector indexes in one JVM (R2), DESIGN STUB 2026-11-07 |
| `matched-pair-dd45b53947-e353330c5c-20261101` | 18 | Matched dev pair: bindings dd45b53947 + engine e353330c5c (2026-11-01) |
| `matched-pair-post2-20261114` | 2 |  |
| `matched-pair-release-26111-20261106` | 20 |  |
| `matview-20261017` | 7 |  |
| `memory-envelope-20261022` | 1 | Memory-envelope audit of the 2026-11 passes (2026-10-22) |
| `mergepol4-20261127` | 6 | I am writing the rules of the confirmation study down before its first run on the benchmark host. |
| `mergepol4c-20261201` | 5 | mergepol4c: the confirmatory run of tiervec#4 |
| `metricmeter-first-ask` | 2 |  |
| `mini-lanes-aa-20261022` | 9 | Mini: can several ab.py lanes run at once without corrupting ratios? (A/A calibration, 2026-10-22) |
| `mini-qMA04-20261023` | 7 |  |
| `minmax-diff` | 2 |  |
| `minmax-sql` | 2 |  |
| `missing-http-reps-20261113` | 4 |  |
| `mixed-chunk-fix-20261025` | 9 | insert_many with date-times, Decimals, bytes, numpy scalars, pandas NA (backlog N-04 + J-04 + J-05), 2026-10-25 |
| `mv-subquery-20261018` | 4 |  |
| `native-ab-20261021` | 3 |  |
| `native-ab-20261022` | 14 | native-ab: native-image library vs JPype, ab.py study (queued 2026-10-22) |
| `native-ab-laptop-20261022` | 7 |  |
| `native-alloc-20261022` | 8 | Native preview bulk-load allocation (2026-10-22) |
| `native-batch-guard-20261025` | 2 |  |
| `native-build-graph-now-162-20261101` | 1 |  |
| `native-chunk-gc-20261025` | 9 | Does the bulk-insert commit size change GC work on the native wheel? (2026-10-25, UNTIMED) |
| `native-colres-ab-laptop-20261025` | 17 | Do columnar result frames pay for wide SELECTs, and cost nothing for point lookups? Timed ab.py on the laptop night queue (prepared 2026-10- |
| `native-columnar-ab-laptop-20261025` | 7 | Columnar bulk insert on the native wheel: dev1 against the prototype, ab.py on the laptop night queue (prepared 2026-10-25) |
| `native-columnar-faults-20261025` | 15 | Fault and concurrency probe of the native columnar bulk insert (PR #514), 2026-10-25 |
| `native-columnar-results-20261025` | 13 |  |
| `native-commitsize-ab-laptop-20261025` | 12 | Bulk-insert commit size on the native wheel: timed ab.py on the laptop night queue (prepared 2026-10-25) |
| `native-compat-ab-laptop-20261023` | 4 |  |
| `native-gb-binary-vectors-ab-laptop-20261104` | 16 | Native graph_batch vectors: wheel vs wheel, timed ab.py on the laptop (prepared 2026-11-04) |
| `native-gc-ingest-ab-laptop-20261104` | 14 | Native insert_many: pause Python's cyclic garbage collector for a list or tuple input: timed ab.py on the laptop (prepared 2026-11-04, backl |
| `native-inline-ab-laptop-20261023` | 7 | native-inline A/B on the laptop night queue (2026-10-23) |
| `native-inspector-20261022` | 1 |  |
| `native-json-transport-20261025` | 12 | How much of the native wheel's bulk-insert cost is the JSON text? (2026-10-25) |
| `native-maxheap50-ab-laptop-20261025` | 17 | Native default max heap: 80% (GraalVM default) or 50% of RAM (2026-10-25) |
| `native-merged-faults-20261026` | 19 | Fault and concurrency probe of the MERGED native build (ArcadeData/arcadedb-python main fa203a7a30), 2026-10-26 |
| `native-next-float-tail-20261025` | 8 | Do later result batches need the float32 tail? (N-R1, 2026-10-25) |
| `native-nextbin-ab-laptop-20261025` | 13 | Does the float32 tail for later result batches pay, and cost nothing elsewhere? Timed ab.py on the laptop night queue (prepared 2026-10-25) |
| `native-opt-ab-laptop-20261025` | 30 | Native image compiler levers: -O3 and -march=x86-64-v3 against the shipped -O2 -march=compatibility (prepared 2026-10-25) |
| `native-parity-audit-20261101` | 3 |  |
| `native-parity-probe-20261101` | 4 | native-parity-probe-20261101 |
| `native-parity-values-20261101` | 5 | native-parity-values-20261101 |
| `native-point-call-ab-laptop-20261025` | 17 | Native point reads, call path: dev1 against dev1 + the PR's Python files, ab.py on the laptop night queue (prepared 2026-10-25) |
| `native-point-op-glue-ab-laptop-20261104` | 14 | Native point operations: cut the repeated Python work: timed ab.py on the laptop (prepared 2026-11-04) |
| `native-point-read-ab-laptop-20261030` | 16 | Native point reads, call path: the matched native wheel against it + PR #147's Python files, ab.py on the laptop (prepared 2026-10-30) |
| `native-preview-20261022` | 21 | native-preview: arcadedb-embedded-native wheel (2026-10-22) |
| `native-result-transport-20261025` | 8 | How much of the native wheel's warm query time is the JSON text? (2026-10-25) |
| `native-rid-param-ab-laptop-20261103` | 18 | native-rid-param-ab-laptop-20261103: record ids go to the engine as a parameter, not in the statement text (one cached statement text instea |
| `native-save-echo-ab-laptop-20261104` | 16 | Native save(): merge the changed values only (TA-5, prepared 2026-11-04) |
| `native-save-echo-probe-20261104` | 6 | TA-5 step 0: what a native save() spends on the echo and on merging every value (untimed probe) |
| `native-save-token-ab-laptop-20261101` | 40 | Native record reads: what the CRC32C token of every record row costs (prepared 2026-11-01) |
| `native-scale-20261022` | 13 | Native preview vs JVM wheel at big heaps and many threads (2026-10-22) |
| `native-server-diff-20261022` | 12 | native-server-diff, 2026-10-22: upstream native-image ArcadeDB server vs the JVM server of the same version, same statements over HTTP |
| `native-server-heap-20261023` | 6 | Native server image: heap defaults under a bulk write load (2026-10-23) |
| `native-server-heap-20261113` | 2 |  |
| `native-server-o3-11106-20261102` | 10 | native-server-o3-11106: the native SERVER image at -O3 vs -O2 (ArcadeData/arcadedb#11106, issue #11070) |
| `native-shared-tests-20261101` | 1 |  |
| `native-soak-20261026` | 6 | Native wheel soak and leak test (2026-10-26) |
| `native-soak-rc-20261105` | 8 | Native soak re-run on the 26.11.1 release-candidate wheel (prepared 2026-11-05) |
| `native-sparse-columnar-ab-laptop-20261104` | 15 | Native insert_many sparse rows on the columnar entry: wheel vs wheel, timed ab.py on the laptop (prepared 2026-11-04) |
| `native-spike-20261021` | 60 |  |
| `native-streaming-ab-laptop-20261104` | 16 | Native iter_json_batches: stream one batch at a time instead of draining the result: timed ab.py on the laptop (prepared 2026-11-04; DECISIO |
| `native-streaming-rss-probe-20261104` | 5 | native-streaming-rss-probe-20261104: step 0 of BACKLOG TA-11 (UNTIMED, peak RSS) |
| `native-timeseries-binary-ab-laptop-20261104` | 14 | Native append_samples: wheel vs wheel, timed ab.py on the laptop (prepared 2026-11-04) |
| `native-tx-crossings-ab-laptop-20261103` | 14 | native-tx-crossings-ab-laptop-20261103: run_in_transaction takes the commit-count witness from the begin reply (4 to 3 crossings; a failing  |
| `native-tx-glue-20261104` | 4 | native-tx-glue-20261104: where the wall of a native transaction operation goes (UNTIMED probe) |
| `native-tx-glue-ab-laptop-20261104` | 17 | Native transactions: no JSON decode for a status the caller does not read: timed ab.py on the laptop (prepared 2026-11-04) |
| `native-update-bisect-20261114` | 39 | Native UPDATE through `command()`: which release made it slower? (timed laptop A/B bisect of ArcadeData/arcadedb-python#400, `ab.py` ABBA, p |
| `native-vectorapi-20261022` | 18 | Native image vector build: can the Vector API close the gap? (2026-10-22 15:05 KST) |
| `native-xms-ab-laptop-20261023` | 19 | Native default heap settings: a two-stage search (2026-10-23) |
| `new-edges-20261019` | 4 |  |
| `night1-hdb22-duckdb-20261201` | 2 |  |
| `night1-hdb22-duckdb-20261201-r2` | 3 |  |
| `night1-hdb96-overhead-20261201` | 4 |  |
| `night1-hdb96-overhead-20261201-r2` | 4 |  |
| `night1-tv280-scanbelow-20261201` | 51 |  |
| `night2-tv298-java-scanbelow-20261201` | 47 |  |
| `night3-hdb131-warm-20261201` | 4 |  |
| `night3-tv298w-java-20261201` | 47 |  |
| `night3-tv298w-rust-20261201` | 47 |  |
| `night4-tv169-lanesum-20261201` | 8 |  |
| `nik-parallel-gc-20261025` | 12 | Liberica NIK `--gc=parallel` vs Serial on ArcadeDB's native server (prepared 2026-10-25; stage 0 smoke done, probe not run) |
| `null-strategy-range` | 2 |  |
| `nvq-fusedpq-20261022` | 4 |  |
| `official-driver-protocol-20261107` | 29 | > **Rerun v2 (2026-11-08):** the first ab-native run is INVALID (answers differ: `Person.age` was rewritten by arm B and never restored). Th |
| `official-driver-transport-20261108` | 16 | official-driver-transport: does the http.client transport of the prototype close the gap of the official Python driver to lean HTTP (designe |
| `openalex-sample-20261202` | 6 |  |
| `openalex-sample-20261202-w12` | 6 |  |
| `openalex-small-20261204` | 9 |  |
| `openj9-ab-laptop-20261024` | 11 | openj9-ab-laptop-20261024: Temurin HotSpot against Semeru OpenJ9 + warm shared class cache, the JVM wheel as we would ship it |
| `openj9-wheel-20261024` | 14 | openj9-wheel-20261024: can Eclipse OpenJ9 (IBM Semeru open) replace the bundled Temurin JRE in the JVM wheel? |
| `oracle-ffm-buildtime-repro-20261101` | 8 | Oracle GraalVM 25.0.4 native-image crash on a build-time FFM downcall handle (repro, 2026-11-01) |
| `oracle-graalvm-eval-laptop-20261101` | 33 | Oracle GraalVM 25.0.4 native images against the GraalVM CE -O3 image (prepared 2026-11-01) |
| `oracle-shared-pgo-repro-20261102` | 4 | Does a `--shared --pgo-instrument` image write its PGO profile? |
| `order-alias` | 3 |  |
| `outside-sweep-20261020` | 1 |  |
| `own-vector-20261107` | 116 | Own Java vector index for ArcadeDB (one-day experiment, started 2026-11-07) |
| `p-slot-20261004` | 15 |  |
| `p05-param-binding-20261025` | 2 |  |
| `page-reads-bounded-73-20261030` | 3 | Page reads per vector query under a bounded page cache (OPEN-ITEMS #73 step 2) |
| `pagesnapshot-check-20261022` | 4 | PageSnapshotTest.barrierProducesAConsistentPointInTimeUnderConcurrentWriters vs #10577 / #10585 (2026-10-22/23) |
| `paper-ingest-probes-20261104` | 8 | paper-ingest-probes-20261104: float vectors in `create_vertices` and ragged lists in `insert_many` (UNTIMED) |
| `paper-read-probes-20261104` | 5 | paper-read-probes-20261104: `to_json_list` double walk (rank 2) and `append_samples` text path (rank 6) (UNTIMED) |
| `par195-lanes-20261202` | 24 | Pre-registration: the small comparator cells a second time, two at once, five runs each |
| `parallel-gc-ce-20261023` | 1 | Parallel GC in GraalVM CE Native Image: what it takes (2026-10-23) |
| `parallel-scan-limit-stall` | 3 |  |
| `pass2-draft-20261020` | 1 |  |
| `perf-10654-items23-20261023` | 2 |  |
| `perf-10655-item3-20261023` | 7 |  |
| `perf-10656-varint-20261026` | 7 |  |
| `perf-3hop-undirected-20261008` | 7 |  |
| `perf-commit-20261008` | 13 |  |
| `perf-dense-delete-20261008` | 5 |  |
| `perf-docs-ingest-20261004` | 14 |  |
| `perf-hot-20261013` | 18 |  |
| `perf-hunt-20261013` | 9 |  |
| `perf-lsqb-q9-20261004` | 38 |  |
| `perf-served-point-20261008` | 13 |  |
| `perf-sparse-20261004` | 20 |  |
| `perf-ts-ts1000-20261008` | 8 |  |
| `pilot164b-lanes-20261127` | 18 | New pre-registration of the lane pilot: five cells, this host only, stops on 2026-12-18 |
| `planner-probe` | 22 |  |
| `positional-param-null-20261101` | 3 | A positional `?` that gets no value binds NULL when the parameters are a Map |
| `post-voice-20261106` | 9 | Result (2026-11-06 01:47 KST) |
| `post3-candidate-local-20261114` | 4 |  |
| `post3-glue-ab-laptop-20261114` | 12 | Bindings 26.11.1.post2 against the post3 candidate: the glue-fix figures (timed laptop A/B, `ab.py` ABBA, prepared 2026-11-14) |
| `post3-rerun-set-20261114` | 3 |  |
| `post4-glue-ab-laptop-20261114` | 64 |  |
| `post4-glue-ab-mini-20261115` | 32 | post4 candidate A/B on the mini (the laptop study of repros/post4-glue-ab-laptop-20261114, run a second time on the mini's P cores) |
| `post4-release-20261115` | 9 | post4 release prep (2026-11-15) |
| `pq-diagnosis-20261021` | 20 |  |
| `pq-reopen-fastpath-20261022` | 13 |  |
| `pq-small-bucket-20261101` | 4 |  |
| `pq-speed-20261022` | 27 | Can ArcadeDB's PRODUCT (PQ) vector search be faster than fp32? NONE vs PRODUCT vs PRODUCT+fusedPQ at matched recall, in two memory regimes ( |
| `pq-verify-10545-20261022` | 4 |  |
| `pr-verify-20261019` | 18 |  |
| `pr10260-preverify-20261018` | 10 |  |
| `pr10303-preverify-20261019` | 1 |  |
| `pr10341-preverify-20261019` | 1 |  |
| `pr10343-preverify-20261019` | 1 |  |
| `pr10344-preverify-20261019` | 9 |  |
| `pr10345-preverify-20261019` | 2 |  |
| `pr10347-preverify-20261019` | 1 |  |
| `pr10348-preverify-20261019` | 1 |  |
| `pr10585-vector-test-20261023` | 2 | vector-unit-tests failure on ArcadeData/arcadedb#10585 (2026-10-23) |
| `pr11319-binary-rerank-ab-laptop-20261105` | 12 | PR 11319 timed A/B: does reading the BINARY rerank's vectors in place make `ad-BINARY` queries faster? (pre-registered 2026-11-05, written b |
| `pr11324-alloc-laptop-20261105` | 11 | PR 11324 verify-on-merge, allocation: does the merge allocate fewer bytes per Cypher indexed point lookup than its first parent? (pre-regist |
| `pr11324-cypher-lookup-ab-laptop-20261105` | 21 | PR 11324 verify-on-merge: is the Cypher indexed point lookup faster on the merge than on its first parent? (pre-registered 2026-11-05 14:4x  |
| `pr13762-head306a0c70e6-20261204` | 15 | pr13762-head306a0c70e6: does the read-once gain of PR #13762 hold on its new head (2026-12-04) |
| `pr13762-range-once-20261129` | 2 |  |
| `pr13786-20261129` | 10 |  |
| `prerelease-candidates-20261101` | 10 | REMOVE WHEN: this folder's four checks are run and read, and the 26.11.1 cut is out (milestone due 2026-11-04). |
| `profile-warn-20261020` | 5 |  |
| `protocol-diff-20261017` | 11 |  |
| `protocol-types-20261021` | 10 |  |
| `pv-10492` | 2 |  |
| `pv-10493` | 1 |  |
| `pv-10497` | 1 |  |
| `pv10347-20261019` | 1 |  |
| `pv10422-20261020` | 1 |  |
| `pv10432-20261020` | 2 |  |
| `python-gc-ingest-ab-laptop-20261025` | 16 | Python cyclic GC during insert_many: timed ab.py on the laptop night queue (prepared 2026-10-25, backlog row G-01) |
| `quant-matrix-20261023` | 29 | What does each ArcadeDB vector quantization save, and what does it cost? NONE vs ENC8 vs INT8 vs BINARY vs PRODUCT on SIFT-1M (prepared 2026 |
| `quiet-window-20261004` | 10 |  |
| `read-side-fixes-20261025` | 6 | read-side-fixes-20261025: B-01 (find_nearest), N-09 (RID parameter), P-02 (record id type) |
| `readonly-insert-20261103` | 2 |  |
| `refresh-pin-vs-main-20261004` | 17 |  |
| `regr-confirm-7b587f73bf-20261129` | 16 |  |
| `regression-bisect-20261105` | 24 | Bisect of two upstream regressions, 888b83c926 (A, 2026-10-26) to 07c0cc742b (B, 2026-11-04) |
| `regression-issue-20261105` | 1 |  |
| `regression-replyknows-profile-20261030` | 8 |  |
| `regression-scan-888b-4971-20261102` | 21 | Regression scan 888b83c926..4971f09ce2 (prepared 2026-11-02, NOT yet run) |
| `regression-sweep-07c0cc742b-laptop-20261105` | 9 |  |
| `regression-sweep-1527488fb5-laptop-20261201-full` | 9 |  |
| `regression-sweep-4971f09ce2-laptop-20261101-full` | 9 |  |
| `regression-sweep-4c2212e064-laptop-20261201-full` | 12 |  |
| `regression-sweep-66e6cadca0-20261021` | 104 |  |
| `regression-sweep-6d7e4400a3-20261019` | 102 |  |
| `regression-sweep-7b587f73bf-laptop-20261128-full` | 9 |  |
| `regression-sweep-888b83c926-laptop-20261027-full` | 18 |  |
| `regression-sweep-89100cb279-20261010` | 62 |  |
| `regression-sweep-964f2838e1-laptop-20261120` | 9 |  |
| `regression-sweep-a77e4fef37-20261015` | 98 |  |
| `regression-sweep-af98f36528-20261013` | 98 |  |
| `regression-sweep-cdaade99c1-20261018` | 100 |  |
| `regression-sweep-d9faba8ca3-laptop-20261024` | 8 |  |
| `regression-sweep-e0c278a054-laptop-20261112` | 9 |  |
| `regression-sweep-f06711687a-20261011` | 84 |  |
| `regression-sweep-fd407f1bc0-20261009` | 44 |  |
| `rehearsal-2611-20261009` | 14 |  |
| `release-26111-prep` | 2 |  |
| `reopen-first-query-2612-laptop-20261127` | 13 | I am writing the rules of this measurement down before its first run. |
| `reopen-first-query-2612dev2-laptop-20261205` | 15 | I am writing the rules of this measurement down before its first run. |
| `reopen-first-query-2612dev2-laptop-20261207-c2` | 16 | Lanes: this kit accepts the laptop lanes compare1, compare2, compare3 and compare4 (run_ab.sh refuses any other lane, or a lane whose cores  |
| `reopen-first-query-2612final-laptop-20261206` | 14 | Lanes: this kit accepts the laptop lanes compare1, compare2, compare3 and compare4 (run_ab.sh refuses any other lane, or a lane whose cores  |
| `reopen-first-query-ab-laptop-20261026` | 19 | Reopening an existing database and the first queries: native `arcadedb` against `arcadedb-jvm` (timed ab.py on the laptop night queue, prepa |
| `reopen-first-query-laptop-20261207-2612final` | 14 | Lanes: this kit accepts the laptop lanes compare1, compare2, compare3 and compare4 (run_ab.sh refuses any other lane, or a lane whose cores  |
| `reopen-vector-2612dev2-laptop-20261207-c3` | 16 | Lanes: this kit accepts the laptop lanes compare1, compare2, compare3 and compare4 (run_ab.sh refuses any other lane, or a lane whose cores  |
| `resource-profile-20261106` | 16 |  |
| `result-transport-2612-laptop-20261127` | 13 | I am writing the rules of this measurement down before its first run. |
| `result-transport-2612dev2-laptop-20261205` | 17 | I am writing the rules of this measurement down before its first run. |
| `result-transport-2612dev2b-laptop-20261206` | 16 | Lanes: this kit accepts the laptop lanes compare1, compare2, compare3 and compare4 (run_ab.sh refuses any other lane, or a lane whose cores  |
| `result-transport-2612final-laptop-20261206` | 14 | Lanes: this kit accepts the laptop lanes compare1, compare2, compare3 and compare4 (run_ab.sh refuses any other lane, or a lane whose cores  |
| `result-transport-ab-laptop-20261026` | 22 | Reading a result: native wheel vs JVM wheel, every public read path, three row counts, four row widths (timed ab.py on the laptop night queu |
| `result-transport-laptop-20261207-2612final` | 14 | Lanes: this kit accepts the laptop lanes compare1, compare2, compare3 and compare4 (run_ab.sh refuses any other lane, or a lane whose cores  |
| `reverify-20261025` | 5 | REMOVE WHEN: the two drafts (E07-comment-10712.md, E09-issue-fusedpq-sql.md) are posted or dropped and the hand-back of 2026-10-25 is read. |
| `rid-lookup-scaling` | 4 |  |
| `roundtrip-20261017` | 5 |  |
| `rwbisect-1527488fb5-20261201` | 15 | Timed follow-up of the regression-watch full sweep 0f3bb2238c..1527488fb5 (2026-12-01) |
| `rwmatch-bisect-20261201` | 14 | Timed bisect of the second SQL MATCH while:/maxDepth: slowdown, 8964e4f3ce..1527488fb5 (2026-12-01) |
| `rwrange-bisect-20261201` | 11 | Timed bisect of the indexed range query slowdown, 0f3bb2238c..1527488fb5 (2026-12-01) |
| `rwwatch-confirm-4c2212e064-20261202` | 10 | Warm confirmation of the new figures of the 4c2212e064 sweep (2026-12-02) |
| `s245-save-medium` | 10 | s245-save-medium (arcadedb-python #245) |
| `s245-save-small` | 10 | s245-save-small (arcadedb-python #245) |
| `samevar-count-20261017` | 2 |  |
| `savepoint-ab-20261022` | 15 | Merge state of #10572 (2026-10-22 15:30 KST) |
| `savepoint-ab-laptop-20261023` | 9 | savepoint-ab on the laptop, re-pinned to the #10572 merge commit (prepared 2026-10-23) |
| `scalar-array-floats-20261029` | 4 | scalar-array-floats-20261029 |
| `scaling-vector-gav-20261011` | 24 |  |
| `schema-change-20261017` | 6 |  |
| `schema-pattern-73-20261030` | 7 | Schema pattern for INT8 through SQL (OPEN-ITEMS #73 step 1) |
| `schema-scaling-20261018` | 7 |  |
| `sdb-lifecycle-2611-20261127` | 18 |  |
| `sdb-lifecycle-2611-hold10-20261130` | 12 |  |
| `search-10783-20261028` | 4 | search-10783-20261028 |
| `security-reload-20261024` | 3 | security-reload-20261024 (PRIVATE: post nothing anywhere) |
| `served-cold-20261018` | 8 |  |
| `served-xms-mem-20261022` | 1 |  |
| `server-jvm-native-ab-20261022` | 19 |  |
| `server-mode-size-20261022` | 12 | Server mode: what it adds to the JPype wheel and to the native library |
| `server-write-then-query-20261107` | 1 | Server write-then-query for vectors (R9), DESIGN STUB 2026-11-07 |
| `serverprofilingit-20261023` | 1 |  |
| `shipdate-index` | 3 |  |
| `sparse-layers` | 4 |  |
| `sq8screen-20261127` | 12 | SQ8 on the graph tier (humemai/tiervec#72): rules, written before any run |
| `sql-aggregation-overhead` | 10 |  |
| `sql-diff-20261017` | 30 |  |
| `sql-evidence-20261104` | 3 |  |
| `sql-list-eq-20261020` | 6 |  |
| `sql-path-memory-73-20261027` | 3 | sql-path-memory-73-20261027 |
| `sql-standard-core-20261106` | 3 |  |
| `sql-temporal-20261017` | 18 |  |
| `sql-writes-20261017` | 23 |  |
| `sqlmatch-diff-20261018` | 17 |  |
| `sqlmatch-gav-20261020` | 5 |  |
| `surreal-hnsw-334-20261021` | 4 |  |
| `surrealdb-334-delete-20261023` | 15 |  |
| `sweep-queue-20261017` | 1 |  |
| `sync-20261019` | 1 |  |
| `sysdate-zone` | 3 |  |
| `tablelanes-parallel-v3-20261203` | 3 |  |
| `text-nonbmp-20261021` | 5 |  |
| `tiervec-measure-20261112` | 9 | tiervec: the three measurements the README status table is missing (untimed claims, directional, prepared 2026-11-12) |
| `tiervec-night-20261129` | 10 | tvnight-20261129: many small collections (tiervec#165) on the laptop |
| `tiervec-vkern-order-ab-20261112` | 17 | tiervec: what the fixed-order lane sum costs in speed (PR 105, prepared 2026-11-12, nothing timed yet) |
| `traversal-bisect-20261023` | 8 | Bisect of the Cypher variable-length slowdown (prepared 2026-10-23, nothing timed yet) |
| `traverse-cost` | 3 |  |
| `triggers-20261017` | 4 |  |
| `ts-alter-delete-20261019` | 2 |  |
| `ts-async-20261021` | 2 |  |
| `ts-diff` | 5 |  |
| `ts-diff-20261017` | 11 |  |
| `ts-doc-oom-20261022` | 5 | l4 / ts1000 / arcadedb_ts_doc kernel kill (2026-10-08): what grew (2026-10-22) |
| `ts-field-predicate-20261010` | 4 |  |
| `ts-high-embedded-20261016` | 2 |  |
| `ts-last-order` | 10 |  |
| `ts-q-high-engine-20261019` | 2 |  |
| `turbo-audit-20261103` | 5 | Turbo audit of the mini 2026-11 paper pass (qC01..qC22), 2026-11-03 |
| `tv217f-20261130` | 7 | Rules for a second measurement: #217 with a fold after the long merge |
| `tv217m-20261130` | 10 | Rules for the measurement of #217: on by default (A) or opt-in (B) |
| `tv275-tiersize-20261202` | 9 | tiervec#275, ranks 2 and 6 of docs/TIER-POLICY.md: rules written on 2026-12-01, before any timed run |
| `tv283-theory-20261201` | 4 |  |
| `tx-atomic-20261021` | 8 |  |
| `tx-atomic-remote-20261021` | 3 |  |
| `tx-fastpath` | 6 |  |
| `unidirectional-reverse` | 2 |  |
| `upstream-ci-triage-20261022` | 5 | Upstream CI triage, 2026-10-22: ArcadeData/arcadedb PR #10577 and PR #10571 |
| `upstream-fixes-prep-20261025` | 2 |  |
| `validity-20261004` | 18 |  |
| `validity-docs-ts-20261008` | 45 |  |
| `validity-graph-20261008` | 14 |  |
| `varint-10656-ab-laptop-20261026` | 9 | Wall time of the #10656 fix: varint reads without a `long[2]` (prepared 2026-10-26, nothing timed yet) |
| `vecparam-107-ab-laptop-20261028` | 19 | Query vector as a list / float64 array: base wheel against PR #107 head wheel (ArcadeData/arcadedb-python#106, #107): timed ab.py on the lap |
| `vecrace-pr12087-laptop-20261126` | 10 |  |
| `vecrace-rel-control-laptop-20261126` | 6 |  |
| `vector-churn-20261020` | 7 |  |
| `vector-crash-concurrency-20261207b` | 1 |  |
| `vector-crash-concurrency-2612-20261127` | 14 | Vector index under kill -9 and under concurrent writers (humemai/mmdbbench#107): rules for the December run |
| `vector-default-recall-20261024` | 9 | LSM_VECTOR recall at default settings (2026-10-24) |
| `vector-default-recall-rerun-26111-20261107` | 1 | LSM_VECTOR recall at default settings on 26.11.1 (R5), DESIGN STUB 2026-11-07 |
| `vector-deleted-during-rebuild-20261028` | 3 | vector-deleted-during-rebuild-20261028 |
| `vector-diff` | 2 |  |
| `vector-diff-20261017` | 9 |  |
| `vector-double-build-20261028` | 4 |  |
| `vector-explicit-build-blocks-search-20261102` | 8 | buildVectorGraphNow() blocks every search on the index while inserts continue (Java repro, 2026-11-02) |
| `vector-filter-topk-20261024` | 6 |  |
| `vector-lib-shortlist-20261104` | 2 |  |
| `vector-lifecycle-20261010` | 2 |  |
| `vector-paths-20261028` | 9 | Per-path cost of a top-10 vector query, and where the plan must follow the filter selectivity (OPEN-ITEMS #83): timed ab.py study, laptop co |
| `vector-paths-capability-20261028` | 5 | vector-paths-capability-20261028 |
| `vector-plain-list-20261028` | 5 | vector-plain-list-20261028 |
| `vector-provider-screen-20261109` | 5 | Vector math provider of the dense index build, native wheel against JVM wheel (untimed screen, prepared 2026-11-09) |
| `vector-quant-screen-20261025` | 109 |  |
| `vector-rebuild-scaling-20261028` | 8 | vector-rebuild-scaling-20261028 |
| `vector-record-bytes-20261028` | 4 | vector-record-bytes-20261028 |
| `vector-stale-index-20261029` | 5 | vector-stale-index-20261029 |
| `vector-type-null-20261103` | 3 |  |
| `vector-under-load-20261005` | 10 |  |
| `vector-wheels-2612dev2-laptop-20261205` | 15 | I am writing the rules of this measurement down before its first run. |
| `vector-wheels-2612dev2b-laptop-20261206` | 16 | Lanes: this kit accepts the laptop lanes compare1, compare2, compare3 and compare4 (run_ab.sh refuses any other lane, or a lane whose cores  |
| `vector-wheels-2612final-laptop-20261206` | 14 | Lanes: this kit accepts the laptop lanes compare1, compare2, compare3 and compare4 (run_ab.sh refuses any other lane, or a lane whose cores  |
| `vector-wheels-ab-laptop-20261026` | 20 | Vector workloads on the two shipped wheels: native `arcadedb` against `arcadedb-jvm` (timed ab.py on the laptop night queue, prepared 2026-1 |
| `vector-wheels-laptop-20261207-2612final` | 14 | Lanes: this kit accepts the laptop lanes compare1, compare2, compare3 and compare4 (run_ab.sh refuses any other lane, or a lane whose cores  |
| `vectorapi-native-ab-laptop-20261031` | 14 | Java Vector API inside the native image against the Highway default (timed ab.py on the laptop, prepared 2026-10-31) |
| `verify-10562-20261022` | 1 | ArcadeData/arcadedb#10562 (MongoDB protocol, stale DatabaseInternal): recheck after #10564 |
| `verify-10565` | 17 | Verification of ArcadeData/arcadedb PR #10565 against our #10559 and #10560 repros |
| `verify-10572` | 11 | Verification of ArcadeData/arcadedb PR #10572 against our #10507 (and a cheap probe of its #10346 claim) |
| `verify-10586-20261023` | 6 |  |
| `verify-10654-20261028` | 3 |  |
| `verify-10683-20261027` | 8 | verify-10683-20261027 |
| `verify-10685-20261028` | 3 |  |
| `verify-10707-20261028` | 5 | verify-10707-20261028 |
| `verify-10713-20261028` | 3 |  |
| `verify-10721-20261028` | 4 | verify-10721-20261028 |
| `verify-10782-20261028` | 3 |  |
| `verify-10793-20261028` | 9 |  |
| `verify-10863-20261101` | 6 | verify-10863-20261101 |
| `verify-10894-20261029` | 5 | verify-10894-20261029 |
| `verify-10904-20261029` | 4 |  |
| `verify-10920-20261029` | 3 |  |
| `verify-10921-20261029` | 4 |  |
| `verify-11007-20261102` | 11 |  |
| `verify-11100-20261102` | 6 | verify-11100-20261102 |
| `verify-11103-20261102` | 8 | verify-11103-20261102 |
| `verify-11110-ci-20261102` | 1 |  |
| `verify-11125-20261102` | 8 | verify-11125-20261102 |
| `verify-11212-merge-20261104` | 2 |  |
| `verify-11217-20261104` | 3 |  |
| `verify-11298-11373-20261124` | 15 |  |
| `verify-8992-8995-20261004` | 6 |  |
| `verify-9155-20261004` | 6 |  |
| `verify-9158-20261004` | 15 |  |
| `verify-9160-20261004` | 4 |  |
| `verify-9163-20261004` | 8 |  |
| `verify-9218-20261005` | 19 |  |
| `verify-9219-9223-20261005` | 18 |  |
| `verify-9527-20261009` | 8 |  |
| `verify-batch3-20261004` | 10 |  |
| `verify-merged-20261027` | 2 |  |
| `verify-merges-20261022` | 9 |  |
| `verify-merges-20261023` | 17 | Verification of six merged ArcadeData/arcadedb fixes on their merge commits (2026-10-23) |
| `verify-merges-20261023b` | 11 | Verification of three ArcadeData/arcadedb merges (2026-10-23): #10627 04cfdd9693 (closes #10579), #10631 e1aa2ba9b0 (closes #10562), #10630  |
| `verify-wave-20261028` | 17 |  |
| `verify-wave2-20261028` | 4 |  |
| `view-light-fuzz-20261020` | 20 |  |
| `vkern169-20261128` | 8 | vkern169: what the fixed-order lane sum (tiervec#105) costs in speed |
| `vkern169b-20261129` | 8 | vkern169b: does a cheaper fixed lane order remove the cost of tiervec#105 |
| `vkern169b-screen-20261129` | 15 | Rough screen of lane-sum shapes for tiervec#169, 2026-11-29, laptop, one core, beside other work. It only chose a shape. Never a result; nev |
| `wal-flush-scope` | 4 |  |
| `which-package-ab-laptop-20261026` | 17 | Which package, native or JVM, on the shipped wheels: timed ab.py on the laptop night queue (prepared 2026-10-26) |
| `win-log-into-dbfile-20261026` | 2 | Windows: engine log text written into database files (2026-10-26) |
| `wire-followup-20261022` | 6 | Wire-protocol follow-up (2026-10-22), untimed |
| `wrapper-vs-dsl-load-2612dev2-laptop-20261205` | 15 | I am writing the rules of this measurement down before its first run. |
| `wrapper-vs-dsl-load-2612final-laptop-20261206` | 13 | Lanes: this kit accepts the laptop lanes compare1, compare2, compare3 and compare4 (run_ab.sh refuses any other lane, or a lane whose cores  |
| `wrapper-vs-dsl-load-ab-laptop-20261026` | 14 | Do `insert_many` and `graph_batch` earn their keep against plain SQL / Cypher statements? Both wheels (timed ab.py on the laptop night queue |
| `wrapper-vs-dsl-load-laptop-20261207-2612final` | 13 | Lanes: this kit accepts the laptop lanes compare1, compare2, compare3 and compare4 (run_ab.sh refuses any other lane, or a lane whose cores  |
| `wrong-answer-diff-20261010` | 31 |  |
