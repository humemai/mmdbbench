# Pre-registration: the text-search lane, small size, solo and parallel

Status: written before the first run of the harness on the study's data and before any timed row. Refs #118 (design, section 3.7 of `docs/next-design.md`, with 3.0 for the durability class and the load path, 6.1 for the roster, 6.4 for the text search matrix and 6.6 for the durability settings), #239 (no choice that favours one engine), #195 (parallel method), #254 (run names). It contains no figure from any result. A constant changed after the first timed row makes it another study. It follows the registrations of the key-value, time-series and document lanes (`experiments/key_value_lane/PREREG-key-value-lane.md`, `experiments/time_series_lane/PREREG-time-series-lane.md`, `experiments/document_lanes/PREREG-document-lanes.md`) and through them the table lanes' (`experiments/table_lanes/PREREG-pass-1.md`, `PREREG-pass-2.md`, `PREREG-pass-3.md`) and says what is the same and what is new; every rule of those files that this file does not replace holds here, and the code that runs the passes is theirs (imported, not copied).

Rows of this study are never pooled with rows of another study.

The values that the design left open were decided on 2026-12-07 and are listed in section 12. Statements that this kit could not check are collected in section 12 too. They are parameters of the code, and the registration freezes them: a later change is a dated entry in `docs/decisions.md`.

## 1. Question

For each cell of the text-search lane (the query classes T01 to T08, the load by the bulk path, and the two write cells), in each of the two configurations of the design (aligned and vendor idiom): what is its latency or build time when it runs alone, how relevant are the answers of the scored classes (nDCG@10 and recall@100), and does a parallel run (two cells at once, each on half of the performance cores) give the same figure within a bound fixed from the anchor runs of the pass? Engines are compared inside the lane and only in the lane's own table. In-process and served engines are separate deployment classes and are never merged. Relevance and speed are never combined into one score (design 3.7, "Metrics"). No figure of this study ranks the text lane against another lane.

## 2. Data

- Two scored datasets, used exactly as published, and one unscored corpus (design 3.7). BEIR NQ (small, 2,681,468 passages, 3,452 test queries) and BEIR HotpotQA (large, 5,233,329 passages, 7,405 test queries) are the published zips: `corpus.jsonl`, `queries.jsonl` and `qrels/test.tsv`, no subset. The Cohere Wikipedia text (the first 1,000,000 passages of the English configuration of `CohereLabs/wikipedia-2023-11-embed-multilingual-v3`, written by `cohere_corpus.py`; the text of the vector lane's own rows is not downloadable, design 3.7, so it is not aligned with them) carries no queries and is unscored. This study's first data root holds NQ and that corpus; HotpotQA waits for the large size.
- Nothing is downloaded by this kit. `make-inputs --zip KEY=PATH` takes a BEIR zip that the caller already holds, refuses it when its md5 is not the one the design records (NQ `d4d3d2e48787a744b6f6e691ff534307`, HotpotQA `f412724f78b0d91183a0e86805e16114`, from the BEIR README, to be verified at the source before the run), writes the three files under `<root>/<key>/`, and records the md5 beside our SHA-256 of the zip in `inputs.json`. `make-inputs --adopt KEY` records files that are already unpacked. `inputs.json` holds the bytes and SHA-256 of every file, and `check-data` verifies the root before any `prepare`, `load` or run; a difference stops the study before a row exists.
- Reading. `corpus.jsonl` has one object per line with `_id`, `title` and `text`; `queries.jsonl` has `_id` and `text`; `qrels/test.tsv` has the header `query-id`, `corpus-id`, `score` and tab-separated rows. The scored queries are the judged ones, the queries of `queries.jsonl` whose id is in the qrels, in file order. A passage is indexed as its title, a line break and its text in the aligned configuration (one field, the flat run of the Pyserini baselines), and as two fields in the vendor idiom.
- The engine-independent tokenizer is the regex `[^\W_]+` over the lowercased text: letters and digits of any script, with the underscore as a separator. Query lists and expected sets are made with it and with no engine's index, so no engine is the oracle (design 3.7).
- Query lists (`prepare`, one seeded program, seed 20261203, one stream per class from the string `<seed>/<class>`). The rules are fixed here before any engine runs:

| Class | Binding | Source |
|---|---|---|
| T01 | one term, top 10 | 20 terms from each decile (1 rarest to 10 commonest) of the distinct tokens with at least 2 documents, ranked by document frequency, then by the token |
| T02 | the OR of the distinct tokens of a BEIR query, top 10 | every judged query, in file order |
| T03 | two terms AND, top 10 | two distinct tokens of one pivot passage, both in deciles 4 to 9 |
| T04 | a two-word phrase, top 10 | two adjacent tokens of one pivot passage, both with at least 2 documents |
| T05 | two terms OR, top 10 and the exact total | two distinct tokens of one pivot passage, both in deciles 6 to 10 |
| T06 | one term and the synthetic attribute below a bound, top 10 | one token of one pivot passage in deciles 5 to 9, `share_key` below 10 (a tenth of the ids) |
| T07 | a prefix of 3 characters, top 10 | the first 3 characters of a token of 4 or more characters of one pivot passage, distinct prefixes |
| T08 | the T02 query, BM25 top 60 and vector top 60 fused, top 10 | every judged query, with the row of its query vector |

- Pivot passages are the passages with the lowest SHA-256 of `<seed>:<id>`, a stable function of the id and not of the file order (design 3.0, determinism rule 3). 100 bindings per class for T03 to T07.
- Expected answers. For every binding of T01 and T03 to T07, and for a sample of T02, our own program computes the exact set of matching passages from the corpus (postings of the needed terms, adjacency checked in the candidate passages for a phrase, prefix as the union of the postings of every token that starts with it). A set up to 5,000 ids is stored in full, a larger one as its count and the SHA-256 of its sorted ids. The sample is 10 bindings per class, whose whole match set an engine returns untimed and compares by hash; the count is compared for every binding.
- The attribute of T06 is `share_key(id)`, a number from 0 to 99 taken from SHA-256 of `<seed>:<id>`, labelled synthetic. Decided 2026-12-07: the design names a `share_key` (3.6: SHA-256 of the seed and the id, read as a number in [0, 1)); this lane uses its own integer form of the same idea, the first 8 hex digits of that hash modulo 100, so that a bound of 10 is a share of 0.1, one of the shares of the design. It is synthetic, uniform and uncorrelated with the text, and it is not the vector lane's column.
- The passages of the write cells (section 5) are copies of the 1,000 passages with the lowest SHA-256 of `<seed>/ins:<id>`, each with a new id `ins-<n>` and a marker token appended to the text. A marker is letters only (the vendor idiom of DuckDB drops digits), starts with `zqx`, ends with `q` and carries the index in base 16 written with the letters `a` to `p`, so that no corpus word equals it and English stemming cannot merge two of them. The scored corpus is never altered: the write cells work on a copy of the store.
- The vector side of T08 needs the document and query vectors in a raw little-endian float32 layout (`vectors/corpus.f32`, `vectors/queries.f32`, rows in corpus and query order). Decided 2026-12-07: the published BGE-base-en-v1.5 vectors arrive as a Pyserini index (`beir-v1.0.0-nq.bge-base-en-v1.5`); the conversion step that writes this layout is outside this harness and not part of the registration. T08 runs only when the data root holds the two files and their SHA-256 is in `inputs.json` before the first timed row; without them its cells are rows with the recorded error, never missing rows. The dimension is 768: read on 2026-12-07 from the model's own files, `hidden_size` 768 in `config.json` and `word_embedding_dimension` 768 in `1_Pooling/config.json` of huggingface.co/BAAI/bge-base-en-v1.5.
- A tiny synthetic BEIR-shaped data root (`make-inputs --synthetic`, profile `smoke`) exists for the tests and the smoke only: made-up words, passages and judgements, with a few accented words, digits, an underscore and stop words to exercise the tokenizers. Its manifest says `synthetic`. A row made on it is never data of the study.

## 3. Engines, configurations and settings

Same tuning rules for every engine, fixed here. The design's two configurations are published for every engine and the second never replaces the first.

| Configuration | Analyzer | BM25 parameters | Fields |
|---|---|---|---|
| aligned | lowercase, Unicode word tokens, no stop words, no stemming | k1 1.2 and b 0.75 where the engine allows them | one |
| vendor idiom | what the vendor's guide gives (English stemming and stop words where that is the documented path) | the engine's default | title and text where the engine takes several |

| Engine | Aligned configuration | Vendor idiom | BM25 | Class |
|---|---|---|---|---|
| SQLite (the stock `sqlite3` of the Python build) | `fts5(id UNINDEXED, share UNINDEXED, contents, tokenize='unicode61 remove_diacritics 0')` | `fts5(id UNINDEXED, share UNINDEXED, title, text, tokenize='porter unicode61')`; FTS5 has no stop word list | `bm25()` with k1 1.2 and b 0.75 fixed in the source, not settable | in-process |
| DuckDB 2.0.1 `fts` (when the package and the extension are available) | `create_fts_index` with `stemmer='none'`, `stopwords='none'`, `ignore='[^\p{L}\p{N}]+'`, `strip_accents=0`, `lower=1` | the defaults of `create_fts_index` on `title` and `text` (Porter, English stop words, ASCII letters only) | `match_bm25(..., k := 1.2, b := 0.75)` per query (aligned), its defaults (vendor idiom) | in-process |

- The memory budget, the pinned cpus, the durability classes and the read-back of every setting are those of the table lanes (`PREREG.md` section 3) and of design 6.6. A read-back that differs makes the cell `not run`. DuckDB flushes at commit and has no setting to turn that off, so it is flagged `stricter` in the one class, `bounded` (design 3.0, 6.6). Durability class: the class of every timed write is `bounded`, with a small `strict` check cell per write lane (design 3.0 and 6.6). The settings of each engine are in section 10, generated from 6.6.
- Indexes: each engine gets the index its own vendor documents for text search, created at the load, and publishes it (`index_plan()` and the load record). No index is added or removed after results are seen (design 3.0, #239).
- A query is a binding, a list of terms and an operator built by one program, and each engine writes its own statement from it (design 3.7). The exact statement text lives in the adapter (`text_search_engines.py`) and is printed by the row's form and the engine's `ANALYZER` record; a statement text per cell is not stored in the row (decided 2026-12-07: the harness commit that ran pins the adapter and so the statements).
- ArcadeDB (embedded, `arcadedb-jvm` 26.11.1) runs a `FULL_TEXT` index with BM25 (`bm25_k1` 1.2 and `bm25_b` 0.75 set in the index metadata), searched with `SEARCH_INDEX` and `SEARCH_FIELDS`; T08 uses an `LSM_VECTOR` index. No documented analyzer of the engine splits on every character that is not a letter or a digit, so the aligned configuration is a named rewrite: the client writes the lane's own tokens into a second property that the index (`WhitespaceAnalyzer`) reads, the counterpart of PostgreSQL's generated `tsvector` column. T04 is `cannot express` for both configurations at 26.11.1: a phrase matches a record that holds all its terms in any order before v26.12.1 (https://docs.arcadedb.com/arcadedb/how-to/data-modeling/full-text-index). The served arm (backend `arcadedb_server`, the pinned image `arcadedata/arcadedb:26.11.1` by digest, SQL over HTTP) runs the same statements and the same two configurations; its bulk path is a `sqlscript` of `INSERT` statements with named parameters, 1,000 documents per request, then the index. T04 is not copied from the embedded arm: on the pinned image the class runs the phrase form on two scratch documents `a b` and `b a` when a store is opened, and the cell is `cannot express` only if the form returns both (the probe result is in the row's message); when it returns only `a b`, the phrase form runs and is checked against the expected set. Backend `arcadedb_embedded` is the former `arcadedb` (a hard cut: no alias).
- ArangoDB (3.12.14, the table lanes' pinned container, `python-arango` over HTTP) runs ArangoSearch: an `arangosearch` view with a link on one collection `docs`, searched in AQL with `SEARCH`, `ANALYZER`, `PHRASE` and `STARTS_WITH` and ranked by `BM25(d, 1.2, 0.75)`, with k1 and b given in every query (ArangoSearch takes them per query). The aligned configuration is a named rewrite: the documented analyzers of the pinned version keep ICU word segmentation or break on one fixed delimiter, so the client writes the lane's own tokens into a second attribute `tokens` and the view indexes it with a `delimiter` analyzer on a space. The vendor configuration is the built-in `text_en` analyzer on `title` and `text`. The view is built after the load and waited for with `OPTIONS {waitForSync: true}`; a later write is searchable after the view's commit interval, which T09 polls. T08 uses the AQL function `COSINE_SIMILARITY` over a stored `vec` attribute (an exact scan), because ArangoSearch has no vector operator. The load is `POST /_api/import` through `import_bulk`. The class is the collection property `waitForSync` (`false` at `bounded`, `true` at `strict`), read back from the collection and from the server options.
- MongoDB `$text` runs as the table lanes' pinned `mongod` 9.0.8 container (standalone), backend `mongodb_text`: one collection, `mongoimport` as the bulk path, a text index after the load. Aligned is a rewrite named in the row (the client writes the lane's tokens into `tokens`, indexed with `default_language: none`, `$diacriticSensitive` true), vendor is `english` on `title` and `text`. Scores are `textScore`, not BM25 (the arm is shown `not BM25`); only sets and counts are compared. T07 (prefix) is `cannot express` when the form `term*` returns no row on the pinned server, and T08's vector side is `cannot express` when the pinned `mongod` refuses `$vectorSearch` without `mongot`: both are run on the server before the outcome is written.
- MongoDB Search runs as `mongodb_search`: the pinned `dbbench:mongo-search` image (`mongod` 9.0.8 with `mongot` 1.79.1, built from `Dockerfile.mongosearch`, access control on), `$search` over a search index built by `mongot` after the load (the index build is the wait until it is READY; a write is searchable when `mongot` has applied it, which T09 polls and `settle` waits for). Aligned is native, no rewrite: a custom analyzer (`regexCaptureGroup` on `[\p{L}\p{N}]+` and `lowercase`); vendor is the default `lucene.standard`. T04 is the `phrase` operator and T07 the `wildcard` operator with `allowAnalyzedField` ([documentation](https://www.mongodb.com/docs/atlas/atlas-search/wildcard/)); `autocomplete` is not used because it needs a second field mapping with gram limits. T08 takes its vector side from `$vectorSearch` over a `vectorSearch` index on a stored `vec` field. k1 and b are fixed: the field option `similarity` takes only `type` and the pinned server refuses k1 and b (capability `bm25_params`). Every cell answers on the stand-in data, none is `cannot express`. A store is two volumes (`/data/db` and `/mongot-state`), both cloned for every run. `$text` is the other MongoDB arm and stays shown `not BM25`.
- SurrealDB runs as a container of the pinned v3.2.6 image (the table lanes' digest) with the vendor's Python SDK over the WebSocket RPC: one schemaless table `docs`, a `FULLTEXT` index on one field built after the load (`CONCURRENTLY`, polled until `ready`) with `BM25(1.2, 0.75)` set explicitly, matches operator `@0,OR@` and `@0,AND@`, `search::score(0)`, bulk path `INSERT INTO docs $docs RETURN NONE` in batches of 1,000 inside the clock. Aligned: `TOKENIZERS blank, punct FILTERS lowercase`; vendor: the same with `snowball(english)` over a computed field joining `title` and `text`. T04 (phrase) and T07 (prefix) are `cannot express`: the full-text search page of v3.2.6 documents no operator for either and the forms tried in design 6.4 returned 0 rows. T08 uses an `HNSW` index (cosine) and `<|k,ef|>`. The class is the RocksDB path option `sync` (`1s` at `bounded`, `every` at `strict`), read back from the server's startup log. A write is in the index when its transaction commits, so T09 finds the document at its first poll.
- Neo4j runs as a container of the pinned 2026.10.2 community image (the graph lanes' digest) with the vendor's Python driver over Bolt: one label `Doc`, a Lucene fulltext index (`fulltext.eventually_consistent` false, so a committed write is in the index at commit) built after the load and polled with `db.awaitIndexes`, the procedure `db.index.fulltext.queryNodes` with a Lucene query string built from the binding (`a b`, `+a +b`, `"a b"`, `abc*`), `{limit: k}` where there is no filter, score as rank (Lucene's default BM25; the index definition has no k1 or b option, which `capabilities` tries and records). Aligned is a named rewrite: the client writes the lane's tokens into a second property indexed with the `whitespace` analyzer, because no listed analyzer splits on every non-letter, non-digit character. Vendor: the `english` analyzer on `title` and `text`. The bulk path is `UNWIND` batches of 1,000 over Bolt inside the clock. Neo4j has no relaxed setting: it is flagged `stricter than the class`, has the one cell, and its row reads back the settings whose names hold `tx_log`, `checkpoint`, `sync` or `flush`. T04 and T07 are tried in the CI job on the pinned version and are declared only if the job shows them refused.
- An engine of the design's roster (6.1) that has no class is a stub (none is left at this writing): every one of its cells is a row with outcome `not run` and the reason, never filled in from documentation by this harness. PostgreSQL core is shown `partial`, as the design says (3.7). An engine whose package or extension is missing in the environment gets the same rows with that reason.
- The check of the class (design 3.0) is a count of `fsync` and `fdatasync` calls against commits in a short untimed pass of single-document inserts under `strace`: at `bounded` the calls per commit must be well under one, at `strict` at least one. It is the `durability` command, run in the `qualify` phase for the engines that run in-process here (SQLite, DuckDB and ArcadeDB), and writes `durability_<engine>.json` with the setting read back at each class and the count; where no tracer runs here the file says `not run` and why. An engine flagged `stricter` (DuckDB) is held to the strict rule, because it has no other setting. The roster's engines that run in a server are stubs and have no count in this kit.

## 4. Forms and outcomes

Every (engine, class) pair ends in one outcome of the design: `answered`, `rewrite`, `cannot express`, `error`, `wrong`, `over cap`, `not run`.

- Each engine lists its forms of a class in a fixed order (`FORMS` in `text_search_engines.py`; the first is the engine's own form, a later one is a named rewrite). `qualify` runs once, untimed, on the first binding (a query class) or on passages outside the timed set (a write cell), and the first form with a right answer wins and is named in the row. A later form is outcome `rewrite`. A syntax or unsupported-feature error from every form is `cannot express`; a form that ran and returned a different answer is `wrong`; any other error is `error`.
- Hybrid (T08) is composed in the client by one program (`text_search_cells.hybrid`): the engine's BM25 top 60, the engine's vector top 60, reciprocal rank fusion with k 60 (`text_search_data.rrf`, ties by id). An engine with no vector top-k raises `NotImplementedError` and T08 is `cannot express` with what was tried. Neither reference adapter has a vector index, so T08 is `cannot express` for both here. The fusion rule, the pool and the BM25 call are tested with a test-only adapter.
- Expected `cannot express` cells, from the adapters as written: DuckDB phrase (T04) and prefix (T07), because `match_bm25` has a bag-of-terms query only; DuckDB T09, because its index is static and a single inserted passage is not searchable without a rebuild of the whole index (design 3.7, "Cannot run"). DuckDB's insert-in-batches cell is a `rewrite`: insert, then rebuild the index.
- The choice of forms is written to `forms_<engine>.<config>.<dataset>.json` and frozen by its SHA-256 in the manifest. Timed runs only read it.
- Capabilities are reported as works or cannot with the statement and are not timed: BM25 parameter control, analyzer choice and an engine's own fusion feature (`capabilities`).
- Before any figure is published, the statements and errors of every engine that shows a gap or an unfavourable figure are shared with that engine's maintainers (design 3.0, "Before a result is published"). That step is outside this harness.

## 5. Cells

Cell ids are `backend/lane/scale/workload@durability`. The scale is the dataset (`beir_nq_small`, `beir_hotpotqa_large`, `cohere_text`) and the workload is the class and the configuration, `T02.aligned`, `T02.vendor`, `bulk-load.aligned`. Queries and the bulk load have no durability class (`-`); the write cells run at `bounded`. The check cell `T09.aligned@strict` runs the same operation at `strict`, at `beir_nq_small` only, solo with n=3 and never in the parallel pass, beside its `@bounded` twin. An engine flagged `stricter` has only its `@bounded` cell and no `@strict` one.

| cell | lane | datasets | what is timed | answer check |
|---|---|---|---|---|
| T01 | `text_search_query` | Cohere text | one term, top 10, per document-frequency decile | aligned: count of matches equal for every binding, whole set equal on the sample |
| T02 | `text_search_query` | NQ, HotpotQA | the judged BEIR queries as an OR, top 10 | scored: nDCG@10 and recall@100 from an untimed top-100 pass; the OR count and set on a sample (aligned) |
| T03 | `text_search_query` | Cohere text | two terms AND, top 10 | as T01 |
| T04 | `text_search_query` | Cohere text | two-word phrase, top 10 | as T01 |
| T05 | `text_search_query` | Cohere text | two terms OR, top 10 and the exact total | the total equals the expected total |
| T06 | `text_search_query` | Cohere text | one term and the attribute filter, top 10 | as T01 |
| T07 | `text_search_query` | Cohere text | 3-character prefix, top 10 | as T01 |
| T08 | `text_search_query` | NQ | BM25 top 60, vector top 60 and fusion in the client, top 10 | scored; the vector top 60 equals brute force on a sample |
| bulk-load | `text_search_load` | every dataset | the corpus through the documented bulk path, index build included | state: count and digest equal the oracle's |
| insert-batch | `text_search_write` | every dataset | 1,000 new passages in batches of 100, index current | state: count is before plus inserted, every marker found once |
| T09 | `text_search_write` | every dataset | one passage inserted, then the wait until its marker is searchable; 200 passages | state as insert-batch; the design says design only until a harness exists, so no figure of it is a result |

- The load is one cell per configuration, by the bulk path only (design 3.0). The index step is timed inside each load and reported apart (`index_build_s`, `load_s`); the figure of the cell (`build_s`) is the whole load with the index build.
- Each query cell runs on the stored load of its engine and configuration, read only. Each write cell runs on a copy of the stored load; each load cell builds a fresh database in its own run directory. So no cell depends on the cells run before it.
- A scored class (T02, T08) carries nDCG@10 and recall@100, the number of judged queries and the SHA-256 of the TREC run file it wrote (`runs/<cell>.run`, the first run of a cell writes it, top 100 per query, `query Q0 doc rank score tag`).

## 6. What one run measures

A run is one fresh process pinned by `taskset` to its cpus, as in the table lanes.

- Query cells: one cold execution of every binding is the stated warm-up (answers kept, its median printed as `cold_ms`), then W=3 timed executions of every binding. The decision metric is `median_ms` over all timed executions. The row also carries p50, p95 and p99, the median result size and, where the class returns it, the median hit count, so that a class that returns 3 rows is not read beside one that returns 10,000 (design 3.7, "Metrics"). One client; throughput with N clients is not built (decided 2026-12-07: design 3.7 says N clients for throughput, and this lane registers one client, so no throughput figure with N clients is a result of this study).
- A timed execution is one engine call from the binding to the ids as Python values. Checks run after the clock has stopped. The cap of one execution is 300 s through the watchdog of the shared envelope; a cold execution above 60 s leaves one timed execution (`COLD_REDUCE_S`).
- Load cells: the passages are read and prepared before the clock, and for a bulk path that reads a file, that file is written before the clock. The clock covers the inserts or the bulk path and the index build. The cap of one load is 3,600 s, equal for every engine. The decision metric is `build_s`.
- Write cells: the first 10 percent of the operations are untimed, then the timed ones, one clock pair per operation. The decision metrics are `median_ms` and, for the batches, `ops_per_s` (passages per second). After the clock the count and every marker are checked.
- Covariates, the host-state record, foreign CPU and the `foreign_top` names are those of the table lanes. The row also carries the configuration, the analyzer text, the BM25 setting, the ingest path, the form, the class flag (`stricter`) where it applies and the settings read back. A row carries its durability class, the setting asked in the words of design 6.6, the setting read back from the running engine, the loss window and whether it is within 1 s (`durability_setting`, `durability_readback`, `loss_window`, `loss_window_fits_1s`).
- Index size: the load record carries `store_bytes`; it is not a decision metric.

## 7. Solo pass

n=5 data runs per cell on the solo cpus, repetition-major, engine order shuffled per repetition (seed 20261203), invalid runs topped up at most twice. Cells without a form are written as rows with their outcome and error.

## 8. Parallel pass

The pass is the table lanes' third pass, run by the same code (`table_driver`, `table_core`, `table_analyze`) with the lane names set to `text_search_query`, `text_search_load` and `text_search_write`:

- Two slots of 6 cpus, five neighbour classes (memory, disk, compute, heat, light) assigned from the solo runs, Latin squares of five rounds, anchors in every round, drift checks at the start and the end, fillers, the filler gap gate of 15 ms after round 1.
- n per side: 5 (one square) for the query and load cells, the design's n=5; 20 (four squares) for the write cells of `text_search_write`, which the shared code treats as the lane's OLTP cells, as the table lanes' registration does for OLTP cells. The design page says n=5 for every cell; see section 11.
- Constants: `W=3`, cap 300 s, `K_BOUND` 3.2, bound floor 0.03, NOT-DECIDABLE limit 0.10, `AA_BAND` 0.03, 10000 bootstrap resamples, seed 20261203, validity rules of section 10 of the table lanes' `PREREG.md` (90 percent presence, foreign CPU 0.5 core).
- Baseline: the cell alone on the same 6 cpus (anchor). The solo column (12 cpus) is reported and carries no verdict. A cell on 6 cpus is a narrower layout than the same cell alone on 12; the narrower cpu set is part of what is measured, as the design says.
- The A/A control that gates the pass is the anchors' later half over earlier half, pooled over all cells and over each lane's cells (`PREREG-pass-3.md` section 4). An unclean control marks every verdict `aa_unclean`; verdicts are not adjusted.
- Verdicts, the class rule and the rule that a cell may run beside another only if its verdict is PASS and its class is not FAIL are those of `PREREG.md` section 9 and `PREREG-pass-2.md` sections 3 and 6.

## 9. Answers and relevance (design 3.7, "How answers are compared")

Applied before any timing (at `qualify` and at `load`) and again from every timed run's own answers, outside the clock.

| Item | Rule here |
|---|---|
| Set of matching passages for term, AND, OR, phrase, prefix and filtered (aligned) | the count equals the expected count for every binding, and the whole set (by hash) equals the expected set on the sample |
| Total hit count | equal and exact (T05 returns it in the timed call); an engine that caps or estimates it is listed |
| Scores | not compared |
| Order of the top 10 | not compared; judged by the metrics |
| Returned ids | distinct, at most k, as many as `min(k, expected count)`, and inside the expected set where that set is stored in full |
| Vendor idiom | the answer must be well formed; the agreement of the counts with the aligned expectation is reported (`count_agreement`) and not judged, because stemming and stop words change the sets by design |

- Relevance is computed by our own function (`text_search_data.evaluate`): nDCG@10 with linear gain (DCG of the first 10 distinct ranked ids over the DCG of the best ordering of the judged ids, as `ndcg_cut` of `trec_eval`) and recall@100 (judged-relevant ids, judgement of at least 1, among the first 100 distinct ranked ids over all of them), averaged over the judged queries; a judged query that a run lacks scores 0. A test checks it against a hand-computed fixture. The design also names `pytrec_eval` and a cross-check of one engine with `trec_eval` through Pyserini: that cross-check is not built here (decided 2026-12-07: not part of this registration; the TREC run files are written so that it can be run). BEIR's evaluator averages over the queries present in both the run and the qrels; the two are equal when a run answers every judged query, and they differ only for a run that omits a query.
- A `wrong` cell gets a written harness audit before anything is published.

## 10. Durability class and load path (design 3.0)

- Every cell that writes runs in one class, `bounded`: no sync at commit, a background flush, the engine's loss window disclosed; `T09`, the smallest write operation, also runs at `strict` (the check cell). It is configured explicitly for each engine from the `bounded` table of design 6.6 and the real setting is read back from the running engine onto the row, not the one asked for. Read-only query cells commit nothing and have no class. The write cells here are the incremental inserts and T09.
- Every engine loads its data by one path, the engine's documented bulk-load path, timed on its own and named on the row (SQLite: `executemany` in one transaction; DuckDB: `COPY` from a CSV file). The path takes no class; the row says so, the engine is configured `bounded` and the setting read back is on the row. The transactional write path is measured by the insert cells (`insert-batch`, T09), not by a second load. Index build time is counted in the load: SQLite's step is the FTS5 `optimize` command after the inserts, DuckDB's is `create_fts_index` after the load.

Durability of each engine of the roster, in the words of design 6.6. MongoDB Search and `$text` are one server and one row. SurrealDB has two rows in 6.6, embedded and served; this lane runs the served one. A cell that says `not verified` in 6.6 says so here and on the page.

<!-- BEGIN GENERATED: durability rows (experiments/bounded_class.py, from design 6.6) -->

| Engine (design 6.6) | `bounded` setting (timed) | Loss window | Within 1 s | `strict` setting (check cell) | Flag |
|---|---|---|---|---|---|
| ArangoDB | `waitForSync=false` (collection), `rocksdb.sync-interval` at its default | 100 ms (`rocksdb.sync-interval`, read back) | yes | `waitForSync=true` | none |
| ArcadeDB (embedded and served) | `arcadedb.txWalFlush=0`, set explicitly at process start (`ARCADEDB_JVM_ARGS` for `arcadedb-jvm`, `ARCADEDB_NATIVE_ISOLATE_ARGS` for `arcadedb`, `JAVA_OPTS` for the server); the engine sets 1 in `production` server mode when it is not set | OS writeback, no time bound (the settings page lists no flush interval) | no | `txWalFlush=1`, data-only sync at every commit | none |
| CrateDB | `translog.durability='ASYNC'`, `translog.sync_interval='1s'` | 1 s (configured; the default is 5 s); the audit counted the 5 s interval, not 1 s | yes | translog `REQUEST` | none |
| DuckDB | none: no relaxed setting | none: syncs at every commit | not applicable | none: one cell only | stricter than the class |
| Elasticsearch | `index.translog.durability=async`, `index.translog.sync_interval=1s` | 1 s (configured; the default is 5 s, the minimum 100 ms); the audit counted the 5 s interval, not 1 s | yes | `index.translog.durability=request` | none |
| MongoDB | write concern `{w: 1, j: false}`, `storage.journal.commitIntervalMs` 100 | 100 ms (journal synced every `commitIntervalMs`, also at 128 kB of buffered records and at a new journal file) | yes | `w=1, j=true` | none |
| Neo4j | none: no relaxed setting found | none: syncs at every commit | not applicable | none: one cell only | stricter than the class |
| PostgreSQL (all variants) | `synchronous_commit=off`, `fsync=on` | 600 ms (3 x `wal_writer_delay` of 200 ms, read back) | yes | `synchronous_commit=on` | none |
| SQLite (also under sqlite-vec) | WAL, `synchronous=NORMAL` | until the next WAL checkpoint: 1,000 pages by default (`wal_autocheckpoint`), about 4 MB of WAL; no time bound at a low write rate | no | WAL, `synchronous=FULL` | none |
| SurrealDB served | RocksDB path option `sync=1s` (a duration; `never` is the counted variant) | 1 s (documented: periodic background flush at the given interval); the duration form is not counted in the audit | yes | `sync=every` | none |

<!-- END GENERATED: durability rows -->

- Before any timing the state that the load produces is checked: count and an order-independent digest of (id, share, flat text) must equal the digest that `prepare` computed from the corpus (the `load` command does it), so a read cell does not depend on the load.

## 11. Decisions of the harness author, confirmed 2026-12-07

1. n per side is 5 for the query and load cells (the design) and 20 for the write cells (the shared code's OLTP rule, as the table, document, time-series and key-value lanes). The design says n=5 for every cell.
2. The timed query is the top-10 request. The top-100 pass that the run file needs is untimed and after the clock. The design says "BM25 top-10" for T02 and a top-100 run file; the two are one cell here.
3. Query lists: the decile cut (over distinct tokens with at least 2 documents), the pivot-passage rule, two-word phrases, two-term OR for T05, the 3-character prefix from a token of 4 or more characters, and one query list per dataset. The design gives "terms by document-frequency decile, phrases, prefixes" and a seeded program, not these rules.
4. Large match sets are stored as a count and a hash, and only a sample of whole sets is compared (section 2). An exact comparison of every set would hold a list as large as half the corpus for a frequent term.
5. The configurations differ in the fields too: aligned indexes one flat field, vendor idiom two. This follows the flat and multifield runs of the Pyserini baselines in the design; the design table lists the analyzer and the BM25 parameters only.
6. In the vendor idiom the harness sends the same lowercase tokens as in the aligned one and the engine's own analyzer stems them; the harness does not stem or remove stop words itself. A query whose terms are all stop words returns nothing.
7. Duplicate tokens of a query are sent once.
8. The write cells use copies of seeded corpus passages with a marker token (section 2), so that the scored corpus is not altered and a passage can be found by one rare token.
9. SQLite's index step is `optimize` and DuckDB's is the pragma that builds the index; each is counted as `index_build_s`. DuckDB is flagged `stricter`.
10. The cap of one load is 3,600 s (the time-series lane's). The cap of one write operation is 300 s.
11. The vector oracle of T08 is exact brute force on a sample of queries and must equal the engine's top 60 as a set. Ties at the 60th place are broken by the id in the oracle only.
12. The ids returned by an engine are compared as text; BEIR ids are strings.

## 12. Placeholders and unverified statements

Values the design left open, decided on 2026-12-07 (parameters of the code; the registration freezes them):

| Item | Value in the code | Where |
|---|---|---|
| terms per decile (T01) | 20 | `text_search_data.PROFILES["small"]["per_decile"]` |
| bindings per class (T03 to T07) | 100 | `per_class` |
| attribute bound of T06 | `share_key` below 10, this lane's own integer form (section 2) | `share_lt`, `share_key` |
| sample of whole sets compared | 10 bindings per class | `sample` |
| passages inserted, batch size, T09 operations | 1,000, 100, 200 | `inserts`, `insert_batch`, `t09_ops` |
| cap of one load | 3,600 s | `INGEST_CAP_S` |
| the BGE-base-en-v1.5 vectors | layout only, 768 dimensions; no converter in this harness (section 2) | `VECTORS`, `read_f32` |
| client counts and throughput with N clients | one client registered | section 6 |
| anchor run at k1 0.9 and b 0.4 with the aligned analyzer | not built (design 3.7, "a check, not a third configuration") | none |
| the `pytrec_eval` and `trec_eval` cross-check | not built; run files are written | section 9 |
| the fsync count for the engines that run in a server | not built: only the in-process engines are counted | section 3 |
| the statement text of every cell in its row | not stored | section 3 |

Statements this kit could not check (none is a claim):

- The exact analyzer equivalence across engines. The aligned configuration is meant to give every engine the same tokens as our regex. The pieces that could differ are the case folding (FTS5 folds with its own simple table, Python `lower()` is the full Unicode lowercase, DuckDB `lower` is its own), the character classes (FTS5 `unicode61` treats categories L*, N* and Co as token characters; our regex takes `isalnum`; DuckDB's `ignore` uses RE2 `\p{L}\p{N}`), combining marks, and the underscore. The only evidence is the aligned set check on the tiny synthetic root, which includes accented words, digits, an underscore and mixed case and which both adapters pass. It says nothing about the 2.7 million real passages, where the set check at `load` and `qualify` is the test, and a `wrong` cell there is a tokenizer difference to report with its statement, as the design says.
- Engine versions. The design's matrix names SQLite 3.46.1 and DuckDB 1.5.6; the kit uses the SQLite of the Python build in the environment and DuckDB 2.0.1 as the other lanes' scripts do. The fts extension of DuckDB is installed from the extension repository at the first use and its version is not pinned here.
- The scoring formulas of the two engines (SQLite `bm25()` with its IDF floor and sign, DuckDB `match_bm25`) were not read against the source; the design says scores may differ and are not compared, and a relevance figure is reported as measured.
- The vendor idiom of each engine is the one in this file's table. The vendor's own guide was not read for either engine in this task, so "what the vendor's guide gives" is our reading: Porter stemming for SQLite (the FTS5 documentation's stemming tokenizer; it has no stop word list), and the defaults of the pragma for DuckDB.
- The design's published anchors (Pyserini baselines), the BEIR licences, md5 values and passage counts are the design page's text and are verified at the source before the run, not here.
- The behaviour of the harness on the real sizes. The expected-set program reads the corpus three times in Python and holds the postings of the needed terms; its time and memory on 2.7 million passages are not measured. A load cell prepares all passages in memory before the clock, which for NQ is a few gigabytes.
- Whether a DuckDB bulk `COPY` with `STRICT_MODE false` reads every real passage as written (passages with stray quotes or carriage returns); the state digest after the load is the check, and it passed on the synthetic root only.

## 13. Not claimed

No figure here is a row of a run until its own registration says so. Nothing about sizes above the small size, and nothing about production search: the text suites and nightly benchmarks are kept by engine authors, no production share per query class exists for full text, and the only query-log study found is from 1998 and is web search (design 3.7, "Evidence"). A PASS says that the baseline figure was recovered within the bound beside a neighbour in this layout. Cache state: a fresh process per run; the page cache is not dropped. A relevance figure of an engine at the aligned configuration is not expected to equal a published Pyserini figure, which uses k1 0.9, b 0.4 and its own analyzer.


## Amendment of 2026-12-08: one whole-host parallel pass, no solo reference, no anchors (Refs #195, #378; added before any row of it exists)

The owner decided on 2026-12-08 that the small size gets no solo passes. The parallel pass of this registration is therefore the measurement itself, as in `PREREG-vector-lane.md` section 12, and it replaces the anchors, the drift checks, the solo column, the two-slot pairing and the ratio-to-baseline verdicts of the sections above. What stands: the data, the cells, the settings, the durability classes and the check cell (which is not part of the pass).

- **Queue:** one shared queue (`experiments/shared_queue.py`) on six equal pinned workers (`0,1` `2,3` `4,5` `6,7` `8,9` `10,11`), one memory budget of 56 GB, a margin of 1024 MiB; every cell needs 5 valid runs (6 queued, the driver adds runs for cells that lack them); a run is valid only when all workers were busy for at least 90 percent of it.
- **Figure:** per cell, the mixed-load figure of its first 5 valid runs in queue order (geometric mean of each metric, mean and standard deviation of the run index). There is no PASS or FAIL per cell and no ratio to a solo figure.
- **A/A control:** the queued cell with the shortest wall time is queued twice, once under the id of its copy (`~aa`), permuted with all the others. The control is read with `vector_lane/verdict.py` (the same code as the vector lane): the ratio of the copy to the cell, the bound `max(3 percent, exp(3.2 s) - 1)` with the pooled standard deviation, PASS, FAIL, NOT-DECIDABLE or UNDECIDED. A FAIL says that two identical runs differ by more than the noise bound in this placement.
- **Memory:** the need of a cell is its measured solo peak where an earlier pass has one, otherwise a calibration run, as the kit says; every run has a cgroup limit equal to its need.
