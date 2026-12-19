# Pre-registration: the cross-model lane, solo and parallel

Status: written before the first run of the harness on the study's data and before any timed row. Refs #335 (the lane's adapters), #47 (the third step is named "a record update", and each engine's native provision is stated), #118 (design, section 3.10 of `docs/next-design.md`, with 3.0 for the durability class and 6.5 for the matrix of forms), #239 (no choice that favours one engine), #195 (parallel method), #254 (run names). It contains no figure from any result. A constant changed after the first timed row makes it another study. It follows the time-series lane's registration (`experiments/time_series_lane/PREREG-time-series-lane.md`) and reuses the table lanes' harness.

Rows of this study are never pooled with rows of another study.

## 1. Question

For each operation of the cross-model lane (a vector search, a one-hop graph expansion from what it found, and a record update behind each hit, in one transaction, and the reads and writes that make up its parts): what does it cost in one engine, in what form does the engine answer it (`one`, `txn`, `glue`, `cannot`), and does a parallel run (two cells at once, each on half of the performance cores) give the same figure within a bound fixed from the anchor runs of the pass? Engines are compared inside the lane and only in the lane's own table. No figure of this study ranks the cross-model lane against another lane.

## 2. Data

- The registered data is the Caselaw cases (the vector lane's order, 1,536 dimensions) joined to the CourtListener citation map through the COLD Cases opinion ids: `caselaw-1536`, `caselaw-aux`, `cold-cases`, `courtlistener` and the derived set `caselaw-courtlistener-join` of `datasets/manifest.json` (the join measured on 2026-12-04; the lane keeps this join and drops Semantic Scholar, open point 18 of the design). Records are the cases with year, court and citation count from the Caselaw attributes; edges are the unique case-to-case citations with both ends in the set; vectors are the Caselaw vectors. The small size is the first 1,000,000 cases in the vector lane's order; the edge count and the density of that prefix are in the `note` of the manifest entry and are read from it, not repeated here.
- The real set is built by `generate --profile small --sources DIR` (`cross_model_real.py`) from five public files, each pinned by size and SHA-256 in `datasets/manifest.json`, which this study does not edit: `caselaw_base_metadata.jsonl` (entry `caselaw-aux`), `caselaw_base_prefix1M.bin`, `caselaw_query_embeddings.bin` and `caselaw_gt_1M.bin` (entry `caselaw-1536`), and `edges_1000000.u32` (entry `caselaw-courtlistener-join`, built by `experiments/tools/build_caselaw_join.py` from COLD Cases at its pinned revision and the CourtListener citation map of 2026-09-30). A source that is missing or differs from its pin stops the build before anything is written, naming the file. The rows: `id` is the row of the vector lane; `title` is `case <Caselaw case id>`; `year` is the year of `date_filed` (a Python proleptic ordinal); `court` is `court_full_name`; `cites` is the in-degree in the edge file; `views` and `valid` start at 0 (the source has neither). The vectors stay in the binary file of the vector lane (`load/vectors.bin`, a hard link or a copy), and the published queries and answers are linked into the root too. The build streams its inputs, resumes by stage (`load/build.json`) and is deterministic. `join_report.json` in the root holds the share of cases with an edge and the degree distribution, and every table of results prints the share of bindings whose hop was not empty (`hop_nonempty_share` in `params.json`).
- The oracle at this size (`RealCorpus`, `topk_batch`) reads the vectors through a memory map: a float32 scan in chunks keeps 24 candidates per query, which are re-scored in float64 and ordered by score and then id. The query vectors are published queries of the vector lane, drawn without repeat (five groups: CM01, CM03, CM04, CM07, CM02); `prepare` also compares the exact top-10 of every unfiltered query with the first 10 ids of the published top-100 (`published_gt` in `params.json`) and stops when the mean overlap is under 0.99. The loaders of the listed engines read the tables as streams in batches (records, edges and vectors through `iter_batches`, `iter_joined` and `iter_vector_chunks`, each engine on its own bulk path), so the harness holds at most one batch of 4,096 rows at a time; `CmBase.load_rows`, which reads every table into lists, stays only for the engines that left the list and refuses the real root with a message (section 11, item 2).
- The stand-in (`cross_model_data.py`, `STANDIN_VERSION`) is a seeded corpus of the same shape: clustered unit vectors (16 dimensions in `smoke`, 8 in `micro`), a citation graph where a case cites older cases, and the attributes year, court, citation count (the in-degree, stored and not maintained by the write operations, as the real count is), views and validity. The data root says `standin` and no row of a figure comes from it. `smoke` and `micro` exist for the tests and the adapter smoke only.
- Layout of a data root: `inputs.json` (the SHA-256 manifest, with the row count and an order-independent row hash per table) and `load/records.jsonl.gz`, `load/edges.jsonl.gz`, `load/vectors.jsonl.gz`. `check-data` verifies the root before any `prepare`, `load` or run; a difference stops the study before a row exists.
- Seeds: the bindings (query vectors, year ranges, ids of the write operations) are drawn from one seed and written to `params.json`; the exact top-10 of every vector step (brute force, ties by id) is written to `golden.json.gz`. A query vector is a record's vector plus seeded noise.

## 3. Engines, settings and what each provides natively

The third step of the operation is a record update: a document, a table row, or a node's properties (#47). An engine that keeps records as node properties passes it, and its row says so. Every adapter declares `MODELS` in a fixed vocabulary (`built in`, `extension (name)`, `separate process (name)`, `separate product (name)`, `none (what the cell does instead)`, and for the record `document`, `table row` or `node properties`), and the exporter puts the declaration on the row. The table is the plan for the roster (the matrix of design 6.5); every entry other than the first two engines is documentation or general knowledge and is *to verify before the run* for the pinned version, in a study of the kind of the document matrix (design 6.3). No cell is a published claim.

| Engine | Vector step | Graph hop | Record update | One transaction over the three |
|---|---|---|---|---|
| SQLite (stock Python build) | none: a client function over a BLOB column, exact scan (reference arm) | none: a join on the edge table | table row | yes, `txn` (in this kit) |
| DuckDB 2.0.1 | built in: list inner product, exact scan (reference arm; the VSS extension and its index are a separate arm) | none: a join on the edge table (DuckPGQ is a separate arm) | table row | yes, `txn` (in this kit) |
| PostgreSQL with pgvector (and AGE) | extension (pgvector) | none: a join on the edge table; extension (AGE) in the AGE arm | table row | yes, `txn` (design 6.5, D) |
| ArangoDB | built in (the vector index is opt-in, `--vector-index true`) | built in (traversal) | document | `txn` for the records; the 26.12 arms wrapped the update (`glue`, V) |
| SurrealDB (embedded and server) | built in | built in | document | `txn`; the 26.12 arms wrapped the update (`glue`, V) |
| MongoDB with `mongot` | separate process (`mongot`) | none: the hop is a `$lookup` join (a `$graphLookup` is the alternative form, tried and printed) | document | `txn` for the records only: the vector search cannot run inside a multi-document transaction (error text measured in 26.12); form `glue` for CM07 |
| Neo4j | built in (vector index: HNSW, cosine, fp32, built after the load, searched with `db.index.vector.queryNodes`) | built in (a pattern, and `*1..2` for the reach) | node properties | `txn` (an explicit transaction over Bolt, the vector search inside it for CM07); the seeds and the reach of CM04 are one statement; no relaxed durability setting, so the one cell is flagged `stricter than the class` |
| Memgraph | built in (vector index: `CREATE VECTOR INDEX`, cosine, fp32, built after the load, searched with `vector_search.search`) | built in (a pattern, and `*1..2` for the reach) | node properties | `txn` (an explicit transaction over Bolt, the vector search inside it for CM07, tested in the smoke job); the seeds and the reach of CM04 are one statement; `bounded` is the WAL on with `--storage-wal-file-flush-every-n-tx=100000` read back from `SHOW CONFIG`, the check cell is `1` |
| ArcadeDB (embedded and server) | built in (vector index: `LSM_VECTOR`, cosine, fp32, built after the load) | built in (`out('CITES')` and `TRAVERSE` in the engine's SQL; no ad hoc `JOIN`, design 6.2) | node properties | `txn` (one `sqlscript` with `BEGIN` and `COMMIT`, the vector search inside it for CM07); the seeds and the reach of CM04 are two statements, form `glue` |
| LadybugDB | extension (vector) | built in | node properties | `txn` (V in 26.12) |
| Qdrant with Neo4j and SQLite (composed) | separate product (Qdrant) | separate product (Neo4j) | table row (SQLite) | no: `glue`, the glue code is written once, published and shown to one maintainer of each product before the run |
| SQLite with Lance and LadybugDB (composed) | separate product (LanceDB) | separate product (LadybugDB) | table row | no: `glue`, as above |

SurrealDB embedded (`CmSurrealEmbedded`) is the Python SDK 3.0.0 (`surrealdb[embedded]`) on the SurrealKV store in the process (core 4.0.0) with the statements of the served class. The class is the `sync` option of the store path (`1s` at `bounded`, `every` at `strict`), set when the store opens and read back from the path it was opened with.

LadybugDB (`cross_model_ladybug.py`) is `ladybug==0.23.1` in the process: a node table `Doc` (`Case` is reserved in its grammar) with the vector as a `FLOAT[dim]` property, a rel table `CITES`, `COPY` from Arrow tables as the bulk path, the `vector` extension's HNSW (`CREATE_VECTOR_INDEX`, cosine, the extension's defaults) built after the load, the filtered cell as an exact scan, writes in `BEGIN TRANSACTION ... COMMIT`, CM04 in its `glue` form (two statements). It has no setting that loosens the commit, so it is `stricter than the class` and has only the one cell; the row reads back the checkpoint settings and the thread count.

The two composed stacks run through one piece of glue, written once (`cross_model_composed.py`, class `CmComposed`; the stacks differ only in the three stores they plug in): the records are SQLite in the client process in both, the vectors Qdrant (served, one container with Neo4j, the built image `dbbench:composed`) or LanceDB (embedded), the graph Neo4j (Bolt) or LadybugDB (embedded), one openCypher text for both graph stores. Every cross-model cell prints the form `glue` and the glue share, the part of the operations' wall time spent in the client outside the stores' calls (`glue_s`, `op_s`, `glue_share` on the row). Each write goes to the stores one after the other in the record store's own transaction; CM10 injects the failure after the record has committed, so a trial that tears leaves a record without its vector, and a run on the stand-in data counts 40 torn of 40 on the embedded stack. The glue is shown to one maintainer of each product before a timed run (design 3.10). The stack declares no row of 6.6: SQLite follows the cell's class and is read back, the other members' read-backs are on the row.

An engine that cannot express a step gets `cannot express` for the cell with what was tried, never a missing row. In-process and served engines are not ranked together: the class is on the row.

The SQL reference arms (SQLite and DuckDB here, PostgreSQL next) use one layout and one SQL text, written by us from the logical definitions: `records(id, title, year, court, cites, views, valid)`, `edges(src, dst)` with an index on `dst`, `vectors(id, v)`. Each other engine loads the corpus in its best form (document, row or node), the form is written down on its row, and nobody gets a layout built by one engine's author. The vector step of the reference arms is an exact scan (no vector index), so their vector recall is 1.0 by construction and their time is not a claim about the indexed engines.

Durability (design 3.0, 6.6): the writes (CM06 to CM09) run in the class `bounded` set explicitly by each client and read back, and CM06 runs once more in the class `strict` as the check cell (section 11, item 1). An engine flagged `stricter` (DuckDB, LadybugDB) has only the `bounded` cells. Every engine the lane runs is named in `ENGINE_DESIGN_ROW` (`cross_model_cells.py`), HumemDB included, so it has the `strict` check cell of CM06 like SQLite; a test fails for an engine with no entry. `qualify` reads the setting back from the running engine at each class and counts `fsync` calls against commits in a short untimed pass under a tracer for in-process engines; a served engine's calls are counted on the server side by `experiments/durability_audit`.

## 4. Forms and outcomes

Every (engine, operation) pair ends in one outcome of the design: `answered`, `rewrite`, `cannot express`, `error`, `wrong`, `over cap`, `not run`. The form of a cell is a printed property: `one` (one statement or pipeline), `txn` (several statements in one engine transaction), `glue` (several calls with no shared snapshot, which the client joins) or `cannot`.

- Each engine lists its forms of an operation in a fixed order (`FORMS` in `cross_model_engines.py`); the first that returns a right answer on the first binding is the engine's own (`answered`), a later one is a named `rewrite`. A syntax or unsupported-feature error from every form is `cannot express`.
- The choice of forms is written to `forms_<engine>.json` and frozen by its SHA-256 in the manifest. Timed runs only read it.
- A write operation is qualified on a copy of the loaded store and judged by its post-state, never by the absence of an error.
- Before any figure is published, the statements and errors of every engine that shows a gap or an unfavourable figure are shared with that engine's maintainers (design 3.0, "Before a result is published"), and the glue of the composed stacks with one maintainer of each product. That step is outside this harness.

## 5. Cells

Cell ids are `backend/lane/scale/workload@durability`; the scale is `caselaw_<profile>`. The lanes are `cross_model_read` (CM01 to CM04, class `-`) and `cross_model_write` (CM06 to CM09, class `bounded`, and CM06 at `strict`). Operations follow `docs/naming.md`: `CM01` to `CM10`, sequential, and the form is a property of the cell.

| id | operation | cell kind | answer check |
|---|---|---|---|
| CM01 | vector top-10 for a query vector, then title, year, court and citation count of the hits | timed read | seeds: 10 distinct existing ids, recall@10 at least 0.95 against the exact top-10; rows: the records of the returned seeds, exact |
| CM02 | the same restricted by a year range | timed read | as CM01, and every seed satisfies the range |
| CM03 | vector top-10, then the papers each hit cites (1 hop), with attributes | timed read | seeds as CM01; rows: the neighbour set the harness computes from the returned seeds, with attributes, exact |
| CM04 | vector top-10, 2 hops (the cited and the cited of the cited), year at least Y, the 10 most cited, not a seed | timed read | seeds as CM01; rows: computed from the returned seeds, order by citation count descending then id |
| CM05 | text and vector fused by reciprocal rank fusion | parked until the text lane runs (design 3.10) | not in this kit |
| CM06 | read a paper and its references, then update one counter (`views = views + 1`) and one validity field (`valid = 1`), in one transaction | timed write | the read equals the corpus's; post-state: the touched records changed once and nothing else changed |
| CM07 | vector top-10, one hop, `views = views + 1` on each touched paper (the seeds and their neighbours, once each), in one transaction | timed write | seeds as CM01; post-state against the oracle with the returned seeds applied |
| CM08 | insert a paper with its vector and five edges in one transaction | timed write | post-state; the new vector is returned by CM01 for its own vector |
| CM09 | delete a paper, its vector and its edges (out and in) in one transaction | timed write | post-state; CM01 and CM03 for the paper's own vector never return it |
| CM10 | atomicity trial: 40 trials of a failure between the record write and the vector write | untimed, run by `qualify`, a count | the torn count and the torn state, with a control write that must be visible so that a zero is not an engine that wrote nothing |

With and without a transaction: CM03 and CM04 are plain reads and CM07 adds the update inside a transaction, so the cost of atomicity is CM07 minus CM03 on the same engine. An engine that cannot put the vector step inside a transaction prints the form it used (`glue`) and its `txn_scope`. The list is the list: no operation is chosen or dropped after results are seen.

## 6. What one run measures

- A read cell: one cold execution of every binding (answers checked, the median printed as `cold_ms`), then 3 timed executions of every binding; the figure is the median of the end-to-end latency over all timed executions, in milliseconds, with the recall of the vector step (the lowest over the bindings) on the row. One stream, no concurrent clients.
- A write cell: every binding once, each in its own transaction, on a copy of the loaded store; the figure is the median latency, with the counts of committed, rolled back and error, and the post-state check. A write changes the state, so nothing repeats inside a run.
- Number of bindings per operation: 20 at the registered size (`small`), 3 in `smoke`, 1 in `micro`. A parameter of the code (`PROFILES`).
- Covariates, throttle and the row envelope are the table lanes' (`table_cells.run_envelope`).

## 7. Solo pass

Every cell runs alone, 5 times (`core.N_RUNS`), each run a child process pinned to the solo lane's cpus on a fresh copy of the store. The `strict` check cell (CM06) runs solo, 3 times, and is never part of the parallel pass.

## 8. Parallel pass

The shared queue of the table lanes (humemai/mmdbbench#378): two cells at once on equal pinned cpusets, a balanced shuffle, an A/A control, and a verdict per cell against a bound from the solo runs, as in the other lanes (`table_analyze`). No cell is excluded after results are seen. The pass refuses to start without `QUEUE_WORKERS`, `QUEUE_BUDGET_GB` and `QUEUE_MARGIN_MB`.

## 9. Answers (design 3.10, "Answers")

| Part | Must be equal | May differ | Check |
|---|---|---|---|
| vector step | every returned id exists, satisfies the CM02 filter and appears once | order, and which borderline ids come back | recall@10 at least 0.95 against the exact top-10 (brute force, ties by id, checksummed in `params.json`: Python on the stand-in, a numpy scan on the real set), at the engine's own smallest breadth; below the target the cell is `not reached` with its best recall (not in this kit yet: see section 11) |
| hop (CM03, CM04) | the neighbour set computed by the harness from the ids the engine returned as seeds | the seeds | the harness holds the adjacency and recomputes the expected rows for the returned seeds |
| record fetch, filter, order | exact values (all integers and text here) | none | the rows compared after the canonical order of the operation |
| transactions (CM06 to CM09) | the post-state: every touched record changed once, nothing else changed | none | state of the touched ids (record, out-edges, in-edges, vector present) and the totals of the three tables against the oracle's copy with the same operations applied |
| delete visibility (CM09) | after commit no read model returns the id | the lag of an index that applies a committed write later (the MongoDB vector index does) | the check reads at once; MongoDB's CM08 polls the vector search for the new paper after the commit (60 s deadline, an error past it), and a deleted paper is never returned because the server reads each hit's document by id |

A wrong answer is `wrong`, not a fast time.

## 10. Not claimed

- Nothing from the stand-in is a result. No figure ranks one engine's vector index against another's: the reference arms scan exactly.
- The 26.12 figures of the old harness (`experiments/e2_hybrid.py`) are not pooled with this study.
- Isolation anomalies across models, concurrent clients, CM05 and the text-and-record class are parked (design 3.10).
- The HumemDB and tiervec arms enter only under the rules for engines we maintain; none is registered here. (Change for the next pass, Refs #788; no timed run has used it yet: HumemDB has a class in this lane, `cross_model_engine_humemdb.py`. Its vector step is an exact scan by `vec1_cos_distance`, which ranks the lane's unit vectors as the inner product does. tiervec has none.)

## 11. Decisions of the harness author, to confirm

1. **Class of CM06 to CM09 (decided 2026-12-08).** CM06 to CM09 run in `bounded` and CM06 runs once more at `strict` as the lane's check cell, as design 3.0 and the durability decision of 2026-12-04 say; the stale sentence of design 3.10 was corrected. `WRITE_CLASS` in `cross_model_cells.py` is `bounded`. The reason is the one of the decision: one class for every write cell keeps the lanes comparable, and the check cell shows what waiting for the disk costs.
2. **The real data reader.** The builder, the numpy oracle and `prepare` for the real set are in (`cross_model_real.py`). The loaders are in too: every listed engine's `load` reads records, edges and vectors in batches (`data.iter_batches`, `iter_joined`, `iter_vector_chunks`; the vectors are 6.1 GB) on its own bulk path, and the stand-in goes through the same code. What is left is the qualification run of the served engines on a benchmark host with the real root, and the timed pass.
3. **CM02 candidate set.** The design asks for a digest of the sorted id set that satisfies the predicate. This kit checks that every returned id satisfies it and that recall against the exact filtered top-10 reaches the floor; the candidate-set digest needs a count hook per engine and is added with the first served engine.
4. **The fixed-seed variant of the hop** (a second variant that runs the hop from fixed exact seeds, so hop timing compares across engines) is not in this kit; the hop is checked from the returned seeds only.
5. **CM10 is a count, not a cell.** It is run and recorded by `qualify` (`forms_<engine>.json`, entry `CM10`), with the torn count and state; the outcome is `answered` whatever the count, because the count is the finding. A served engine's trial injects the failure on the client side between the two writes.
6. **Seeds per run.** 20 bindings per operation at `small`, 3 timed repetitions of the read bindings, 40 trials of CM10 (design). Parameters of the code.
7. **CM02 filter.** A year range only at first; a court filter (the vector lane's attribute filter) is added when the real attributes are read.
8. **Insert and delete targets.** CM08 inserts ids above the largest id, with five edges to seeded existing ids and a copy of an existing vector (the real set: the stored vector of a seeded case); CM09 deletes distinct seeded ids. The citation count is a stored attribute and is not maintained by CM08 and CM09.


## Amendment of 2026-12-18: every database starts from a dropped cache of its own files (Refs #799; added before any timed run of the next pass)

What changed: after the load, before the engine starts on a store, the files the cell works on (the cell's own copy of the loaded store) are dropped from the page cache with `posix_fadvise` DONTNEED, flushed file by file and never the whole host (rule T6 of the registration draft, `experiments/pagecache.py`). Files in a Docker volume are dropped from a helper container with the volume mounted. The row carries `cache_drop_outcome`, `cache_drop_pages_before`, `cache_drop_pages_after`, `cache_drop_bytes` and `cache_drop_restart_done`; a cell whose files did not leave, or sit on tmpfs or a container's own layer, has the outcome `cache drop failed` and runs no query. The restart is the engine process that starts after the drop; the restart and the drop are outside every timed window. Every cell works on its own copy of the loaded store, read-only cells included (they open the copy read-only), so a drop never reaches a neighbour and parallel cells do not share warm pages; the copy is removed with the cell's run directory. A cell whose engine records no drop of its files has the outcome `cache drop failed` (the engine is not wired yet), never a cold figure.

Why: cells run side by side on one host, so a host-wide drop would empty the neighbours' caches in the middle of their measurements. What stays: the published 26.12 rows and their data files.
