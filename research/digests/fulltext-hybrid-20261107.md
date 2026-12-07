# Full-text and hybrid retrieval in ArcadeDB: engine today and landscape (2026-11-07)

Scope: research only. Source reading plus web. Nothing was run locally. Private notes, never push, no outreach drafted. For VECTOR-PROGRAM.md and DECISIONS #244 item 4.

## 0. Headline

The premise "add BM25 and a fusion function" is mostly already true at the release commit. ArcadeDB `a3a5d12457` has:

- a Lucene-analyzer FULL_TEXT index with BM25 as the default similarity;
- `$score` in SQL, and `SEARCH_INDEX` as an indexed function;
- `vector.fuse` with RRF, DBSF and LINEAR;
- a protocol-level `hybrid_search` (HTTP, gRPC, MCP) fusing vector, full-text and graph-expansion legs;
- a separate learned-sparse index (`LSM_SPARSE_VECTOR`) with memtable, sealed segments, compaction and block-max MaxScore.

So the real gaps are smaller and different: no positions (phrase queries are bags of terms), no top-k pruning in the full-text scorer, no stemming or language setting by default, no recency leg in `hybrid_search`, Cypher `SEARCH` is vector-only, and nobody has measured any of it for agent-memory shapes. The first step is therefore a measurement, not a feature.

## 1. Provenance and what I could not verify

- The clone `$BUILD_SCRATCH/arcadedb-main-33e4747` is checked out at `33e4747899` (2026-10-27), not the release. The release commit `a3a5d12457` (2026-11-04, "chore: removed unused files") is in its object store. I extracted the relevant directories with `git archive a3a5d12457 ...` into the session scratchpad and read them there. All `file:line` below are at `a3a5d12457`, paths relative to `engine/src/main/java/com/arcadedb/` unless noted. The two commits differ by about 1,700 lines in the full-text and sparse-vector code (`git diff --stat`), so do not use the 33e4747 checkout for line numbers.
- Not run: no query, no `CREATE INDEX`, no test. Everything about behavior is read from code and comments. In particular I did not confirm that a legacy index (created before BM25) reloads as BM25. The code shows the old coordination-count path still exists (LSMTreeFullTextIndex.java:422 branches on `isStoreTermFrequency()`).
- Not read: server module (HTTP/gRPC/MCP routes), docs site, Java tests beyond a few greps, `FullTextQueryExecutor` in full (951 lines), `SparseVectorEngine` internals, replication code.
- I did not grep the whole repo for recency or decay functions. "No recency leg" is claimed only for `HybridSearch` (leg names are a closed set, HybridSearch.java:105).
- The two repro dirs: `repros/fulltext-20261017` (a real full-text finding, see 2.7) and `repros/text-nonbmp-20261021` (UTF-16 handling in string functions such as `ltrim`, `text.capitalize`, `split`; it is not a search finding, only relevant if agent text is non-BMP, for example emoji or Deseret).
- Web: Lance FTS internals, Meilisearch, Tantivy block-WAND and the RRF paper could not be fetched or parsed this session (404s, a compressed PDF). Those rows are marked "not verified" or "from memory". Numbers from vendors are labelled.

## 2. Part A: the engine today

### 2.1 Mechanisms

| Mechanism | What it is | Source |
|---|---|---|
| `FULL_TEXT` index | Index type over STRING properties (or LIST BY ITEM, multi-property, per type, and a logical index over several types). Not unique. Lucene analyzers and tokenizers, but the posting store is the engine's own LSM tree, not a Lucene directory. | LSMTreeFullTextIndex.java:83-98 (class doc), :140-165 (factory rejects unique and non-STRING) |
| Lucene dependency | Yes: `lucene-analysis-common`, `lucene-queryparser`, `lucene-spatial-extras` (core transitively), version 10.5.2. No `lucene-nori`, no `lucene-analysis-icu`. | engine/pom.xml:40, :187-200 |
| BM25 | Default `similarity` is BM25, `k1` 1.2, `b` 0.75, settable in `METADATA` (`similarity`, `bm25_k1`, `bm25_b`). `CLASSIC` is the other value. | schema/FullTextIndexMetadata.java:60-65, :81-83, :99-100, :116-118 |
| `SEARCH_INDEX('idx','query')` | SQL function, alias `search_index`, name `fulltext.searchIndex`. Exactly 2 args. Implements `IndexableSQLFunction`, so the planner fetches through the index and can push a `LIMIT` down. Use as `WHERE SEARCH_INDEX(...) = true`. | function/sql/text/SQLFunctionSearchIndex.java:41-60, :97-117 |
| `SEARCH_FIELDS([...],'q')` | Same for named properties. | function/sql/text/SQLFunctionSearchFields.java (315 lines; header not read in detail) |
| `$score` | Set per row in the command context, so `SELECT @rid, $score ... WHERE SEARCH_INDEX(...) = true` works, and `ORDER BY $score DESC` is possible. | function/sql/text/FullTextFunctionSearch.java:50, :114, :125 |
| `CONTAINSTEXT` | SQL operator, parsed in the grammar; routed to the same index path (a comment notes boost is applied there). | antlr4/.../SQLParser.g4:1315; FullTextQueryExecutor.java:572 |
| `*_MORE` functions | More-like-this variants (`SEARCH_INDEX_MORE`, `SEARCH_FIELDS_MORE`). | function/sql/text/SQLFunctionSearchIndexMore.java, MoreLikeThisConfig.java |
| Cypher full text | `CALL db.index.fulltext.queryNodes / queryRelationships`, "ranked by BM25 relevance score (Neo4j-compatible)", yields `node, score`. | query/opencypher/procedures/db/DbIndexFulltextQueryNodes.java:53-55, :89, :94 |
| Cypher 25 `SEARCH` (PR #10783 line of work, issue #10776) | Grammar: `SEARCH var IN (indexSpec FOR ... WHERE ... LIMIT n) SCORE AS s`. It is implemented only as `SEARCH VECTOR INDEX`: it becomes a `CALL` of `VectorSearchClauseProcedure`. There is no full-text form of the clause. | antlr4/.../Cypher25Parser.g4:177-178; query/opencypher/procedures/db/VectorSearchClauseProcedure.java:58; query/opencypher/ast/SearchCallClause.java (class doc) |
| Query syntax | Lucene `QueryParser`: AND/OR/NOT, `+`/`-`, phrases, wildcard, fuzzy, field:term, boosts, `defaultOperator`, `allowLeadingWildcard` (off by default). | index/fulltext/FullTextQueryExecutor.java:62-72 (class doc), schema/FullTextIndexMetadata.java:99-110 |
| Fusion | `vector.fuse(src1, src2, ..., {fusion:'RRF'\|'DBSF'\|'LINEAR', k:60, weights:[..], limit, groupBy, groupSize})`. Sources: `vector.neighbors`, `vector.sparseNeighbors`, `SEARCH_INDEX(...)`, or any `SELECT ... ORDER BY ... LIMIT`. | function/sql/vector/SQLFunctionVectorFuse.java:23-50 (class doc), :78 (enum), :88 (STRATEGIES) |
| Protocol hybrid | HTTP `POST /api/v1/vector/{db}/hybrid`, gRPC, MCP `hybrid_search`. Legs `vector`, `fulltext`, `expand` (graph expansion). Per-leg weights, strategy, leg over-fetch 4x, cap 1,000 candidates per leg. Fusion calls `vector.fuse`. | query/search/HybridSearch.java:72-73, :105, :639; query/search/FullTextQuery.java:57 (`MAX_LIMIT = 1000`) |
| Learned sparse | `LSM_SPARSE_VECTOR` index: two parallel array properties (int dim ids, float weights). Memtable plus sealed `.sparseseg` segments plus background merge, block-max MaxScore top-k. Usable as a hybrid leg via `vector.sparseNeighbors`. | index/sparsevector/LSMSparseVectorIndex.java:19-50 (class doc); BmwScorer.java:19-70 (class doc); Memtable.java |

### 2.2 Tokenization, analysis, languages

- Default analyzer: Lucene `StandardAnalyzer` (FullTextIndexMetadata.java:54). `new StandardAnalyzer()` has no stop words and no stemming. `StandardEnglishStopWordsAnalyzer` adds English stop words only and says "no stemming" (index/fulltext/StandardEnglishStopWordsAnalyzer.java:30-39).
- An analyzer is chosen by class name through `Class.forName(...).getDeclaredConstructor().newInstance()`, so it must have a public no-arg constructor (LSMTreeFullTextIndex.java:1922). Separate index and query analyzers and `<field>_analyzer` overrides exist (FullTextIndexMetadata.java:91-100).
- So stemming and languages are available only through a class name in `analysis-common` (for example `org.apache.lucene.analysis.en.EnglishAnalyzer`; I did not run it). There is no `language` setting. Korean (Nori) and ICU are not on the classpath (engine/pom.xml:187-200).
- Analysis is applied to LIST values per element (LSMTreeFullTextIndex.java:~1325-1345, issue #5181 in the code comments).
- Persisted: analyzers and BM25 settings plus the corpus counters survive restart (LSMTreeFullTextIndex.java:~1613). A changed analyzer is detected by a "length signature" and a drift warning (FullTextLengthSignature.java; LSMTreeFullTextIndex.java:~981-994).

### 2.3 Storage, visibility, deletes, concurrency, recovery

- Storage: one posting per (token, document). The key is the analyzed token, the value is a `FullTextPostingRID` that is a RID plus `tf` and `docLength` (index/lsm/FullTextPostingRID.java class doc). It lives in an ordinary `LSMTreeIndex` (mutable pages plus compacted pages), so it inherits ACID, WAL, background compaction, replication and HA (LSMTreeFullTextIndex.java:83-86). A type with several buckets has one index per bucket; type-wide scoring uses a shared `BM25ScoringContext` so scores are comparable (index/fulltext/BM25ScoringContext.java; FullTextSearch.java:~155-165).
- New documents: visible to other readers at commit (LSM pages publish at commit). Inside the writing transaction, `LSMTreeIndex.get` overlays the transaction's uncommitted index changes, so a transaction reads its own writes (index/lsm/LSMTreeIndex.java:738-793). There is no refresh step and no refresh interval: insert-to-searchable is the commit latency. This is read from code, not measured.
- Corpus counters (N, total length) for IDF and avgdl move at commit through `FullTextCorpusDeltas`, which is attached to the transaction and applied when pages publish, so a rollback or retry does not inflate them (issue #10018); the deltas are replicated in HA so followers apply the same counters (FullTextCorpusDeltas.java class doc). A drift check recounts and rescans when counters disagree with the live data (LSMTreeFullTextIndex.java:~963-994).
- Deletes and updates: remove-then-put of postings (`remove` paths at LSMTreeFullTextIndex.java:~1349-1420 and ~1522-1564). Deletions are LSM deletion markers with a negative bucket id; scoring skips them so they do not inflate df (:~559). `BM25Scorer.idf` says a stale `df > N` gives a small negative IDF until counters are recomputed (index/fulltext/BM25Scorer.java:~30-40).
- Concurrency: read paths are normal LSM reads; `FullTextQueryExecutor` is explicitly not thread-safe and is created per search (FullTextQueryExecutor.java:~75-80). Searches honor a statement deadline through `WorkGuard` (LSMTreeFullTextIndex.java:~425, issue #9894).
- Memory: the direct BM25 path streams each term's posting list twice (df then scoring) to keep peak memory bounded, with a design note that a per-key entry count at the LSM layer would allow one pass (LSMTreeFullTextIndex.java:478-505). Scoring accumulates a `HashMap<RID,double[1]>` per query. A cap of 4,096 expanded scoring terms for wildcard and fuzzy (FullTextQueryExecutor.java:100). A pure-negative query materializes the index (:106).
- Recovery and persistence: whatever the LSM tree gives (WAL, page files); counters persisted in schema metadata; rescan when they disagree. I did not read the recovery code beyond this.

### 2.4 Ranking

- Scoring is BM25: `idf = ln((N - df + 0.5)/(df + 0.5) + 1)`, `tf*(k1+1)/(tf + k1*(1-b+b*dl/avgdl))` (BM25Scorer.java:~36-70). With default k1 1.2 and b 0.75 this is the same parameterization as Lucene's and SQLite FTS5's defaults. Lucene encodes the doc length lossily in one byte and ArcadeDB stores the exact length; I expect small differences, not verified.
- Results are ordered best first by score with a bounded min-heap when a limit is given (LSMTreeFullTextIndex.java:680-707); the planner can push `LIMIT` down (FullTextFunctionSearch.java:139-156).
- Pruning: none. A grep of `index/fulltext` for WAND, block-max and top-k finds only the result heap. Every posting of every query term is read (LSMTreeFullTextIndex.java:506-560). Block-max MaxScore exists only in the sparse-vector engine (BmwScorer.java:19-70), including its measured note that WAND degenerated on SPLADE-shaped queries.
- Combination with other predicates: a `WHERE` with `SEARCH_INDEX(...) = true AND other` runs the index fetch and then evaluates the rest per row (SQLFunctionSearchIndex.java:77-82: it "must still execute per-row after the indexed fetch to set $score"). Combination with vector similarity: through `vector.fuse` only (below).
- The class Javadoc of `LSMTreeFullTextIndex` still describes the old "coordination count" scoring (:88-96). The code is BM25; the comment is stale.

### 2.5 Hybrid today (SQL, Cypher, protocol)

SQL, a three-leg query that needs no engine change, per the `vector.fuse` class doc and the tests (not executed by me):

```sql
SELECT expand(`vector.fuse`(
  (SELECT @rid, $score AS score FROM Mem WHERE SEARCH_INDEX('Mem[text]', :q) = true LIMIT 100),
  vector.neighbors('Mem[embedding]', :qvec, 100),
  (SELECT @rid FROM Mem ORDER BY ts DESC LIMIT 100),
  {fusion: 'RRF', k: 60, weights: [1.0, 1.0, 0.3], limit: 10}))
```

- The third source is a rank-only recency leg. RRF is rank-only, so it needs no score (SQLFunctionVectorFuse.java class doc: "any plain SELECT ... ORDER BY ... LIMIT N"). DBSF and LINEAR need a score on every row and refuse rank-only sources (HybridSearch.java:154-159 for the graph leg; SQLFunctionVectorFuse.java:122, :326).
- A distance-valued source must be wrapped to a similarity for LINEAR and DBSF (class doc), or use RRF.
- A test shows `SEARCH_INDEX` passed directly to `vector.fuse` with LINEAR carries its scores (engine/src/test/.../Issue10129FuseRerankRecordLoadTest.java:338-360).
- Protocol: `hybrid_search` legs are `vector`, `fulltext`, `expand` only (HybridSearch.java:105). No recency leg, no arbitrary SQL leg. Over-fetch is 4x and the cap is 1,000 candidates per leg (HybridSearch.java:72-73).
- Cypher: full text via `db.index.fulltext.queryNodes`; vector via `SEARCH VECTOR INDEX`. I found no Cypher fusion operator (not exhaustively searched). A Cypher user would call both procedures and fuse in the query, or go through SQL or the protocol route.

### 2.6 What the Stateloop/HumemAI repros already found

- `repros/fulltext-20261017`: a LIST BY ITEM full-text index lost a record on update when the old list held the same word in different case. After update the index returned `2` where the scan returned `1,2,3` (me/issue-body.md). Same on main `a759246daa` and 26.10.2, JDK 21 and 25. The harness run on build `ea180479d7` returns `1,2,3` (out/min2-ea180479d7-j25.txt), and its stress run reports 0 candidates (out/ea180479d7-j25-s2.txt) against 12 on main (out/main-j25-s2.txt). I read that as fixed in `ea180479d7`, but that commit is not in the local clone, so I did not confirm it is an ancestor of `a3a5d12457`. STRING indexes matched the scan in every run (single and two-property). Useful as an oracle: the harness (Ft.java) compares the index to a Lucene-tokenized scan under loads, updates, deletes, rollbacks, reopens and compaction. Re-run it at the release before relying on list indexes.
- `repros/text-nonbmp-20261021`: string functions (`ltrim`, `text.capitalize*`, `text.camelCase`, `split(s,'')`) read UTF-16 units. Relevant to agent text only through those functions, not through the index (Lucene analyzers work on code points).

### 2.7 Gaps for agent memory, ranked

Agent memory: small, constantly changing collections, keyword plus vector plus recency, per-agent or per-session scoping.

| # | Gap | Evidence | Why it matters |
|---|---|---|---|
| 1 | No measurement of any of this on agent-memory shapes (relevance, latency, insert-to-searchable, memory, churn). Nothing in the repo or notes is a baseline. | Section 6; the fulltext repro checks correctness only | Cannot choose among the gaps below without it |
| 2 | Phrase queries are bags of terms: all terms must appear, order is not checked. | FullTextQueryExecutor.java:631-633 ("We can't verify word order without position indexing") | Memory text is short and phrase-like ("deploy key", "not allergic to"); wrong hits rank high |
| 3 | No stemming, stop words or language by default; the only route is an analyzer class name with a no-arg constructor; no Korean or ICU. | FullTextIndexMetadata.java:54; StandardEnglishStopWordsAnalyzer.java:30-39; LSMTreeFullTextIndex.java:1922; engine/pom.xml:187-200 | Recall for "ran" vs "run"; the owner is Korean-speaking and agents mix languages |
| 4 | No recency or decay in the protocol hybrid; the closed leg set is vector, fulltext, expand. SQL can add a rank-only recency leg to RRF but cannot weight by age inside BM25 or LINEAR. | HybridSearch.java:105; SQLFunctionVectorFuse.java class doc | Agent memory needs recency as a first-class signal |
| 5 | Leg cap of 1,000 candidates and 4x over-fetch; no filter pushdown into legs is visible in `HybridSearch` (a per-session or per-agent filter has to be in the full-text query or applied after). Not verified for the vector leg. | HybridSearch.java:72-73; FullTextQuery.java:57 | Scoping by agent or session is the common case |
| 6 | No dynamic pruning in the BM25 scorer: every posting of every term is read; two passes on the direct path. Fine at small N, a cliff at large N. | LSMTreeFullTextIndex.java:478-505, :506-560; BmwScorer.java exists but only for sparse vectors | The program says small collections, so this ranks below 2 to 4; it decides the answer to a "large memory" question |
| 7 | Cypher `SEARCH` is vector-only; no full-text form and no fusion in Cypher. | Cypher25Parser.g4:177-178; VectorSearchClauseProcedure.java:58 | Cypher is the supported graph language; agents on Cypher must leave it to fuse |
| 8 | Stale class comment says the score is a coordination count. | LSMTreeFullTextIndex.java:88-96 vs BM25Scorer.java | Misleads contributors and users reading the source |
| 9 | `FULL_TEXT` is STRING-only and rejects other key types; a LIST needs `BY ITEM`; the list path had a real bug (fixed on `ea180479d7`, ancestry unconfirmed). | LSMTreeFullTextIndex.java:140-165; repros/fulltext-20261017 | Tags and message arrays are typical memory fields |
| 10 | Counters can go stale (small negative IDF) until a rescan; a rescan is O(corpus). | BM25Scorer.java:~30-40; LSMTreeFullTextIndex.java:~963-994 | Under constant churn on a small corpus this is cheap, but IDF drift is untested |
| 11 | Scores from `$score` are not comparable across queries or indexes; LINEAR and DBSF normalize per source. | SQLFunctionVectorFuse.java class doc | Fine with RRF; thresholds ("only if score > x") are not portable |

## 3. Part B: landscape

Sources are named per row. "Vendor" means the vendor's own claim. "Not verified" means I could not read it this session.

### 3.1 Comparison table

| Aspect | ArcadeDB `a3a5d12457` | Lucene 10.x | Tantivy | Lance FTS | SQLite FTS5 | ParadeDB pg_search |
|---|---|---|---|---|---|---|
| Ranking | BM25 default, k1/b settable (see 2.1) | BM25 default since Lucene 6; block-max WAND since 8.0 (Elastic blog, vendor, adrien grand) | "BM25 scoring (the same as Lucene)" (Tantivy README) | BM25 (LanceDB docs) | `bm25()`, k1 1.2 and b 0.75 hard-coded, lower is better, per-column weights (sqlite.org/fts5.html) | BM25 via embedded Tantivy (ParadeDB blog, vendor) |
| Top-k pruning | None in the full-text path; block-max MaxScore only in the sparse-vector index | Block-max WAND (Lucene 8.0), "3x-7x" term queries, "up to 15x" disjunctions on Lucene's benchmarks (Elastic, vendor) | Not verified from the README. I believe it has block-WAND; the file URL I tried 404ed | Module `wand` exists in `lance_index::scalar::inverted` (docs.rs, `mod wand;`); behaviour not read | None documented | Top-K optimization is shown by `TopKScanExecState` in EXPLAIN (ParadeDB RRF doc) |
| Phrase / positions | Not positional; phrase = all terms | Positional (standard) | Phrase queries supported (README) | Positions optional: `with_position=True` (LanceDB docs) | Phrase queries supported (FTS5 doc, not re-read) | Not verified |
| Stemming / languages | Via analyzer class name; default Standard, no stemming | Many language analyzers | "stemming available for 17 Latin languages", CJK third-party (README) | lowercase on, stemming off by default, ASCII folding option (LanceDB docs via search snippet) | `porter` wraps another tokenizer, "English language terms only"; `trigram` | Not verified |
| Incremental inserts | Postings go to LSM mutable pages at commit, background compaction | Per-segment writer buffers, flush to immutable segments, merge policy | Segments, LogMergePolicy with deletes (README) | New rows searchable via a flat scan of the unindexed part, "increased latency" until the index catches up (LanceDB docs snippet) | Each committed transaction writes a new b-tree; automerge default 4, crisismerge 16 (sqlite.org) | Not verified (ParadeDB blog did not say) |
| Visibility | At commit; same transaction sees own writes (LSMTreeIndex.java:738-793) | After a reader refresh (`SearcherManager.maybeRefresh`, "periodically") | Searchable after `commit` and a reader reload (README) | Immediately, with slower flat-scan part (above) | At commit (transactional) | Not verified |
| Deletes | Deletion markers in LSM, skipped when scoring; counters corrected at commit | Deletes buffered, applied on refresh when `applyAllDeletes` (SearcherManager javadoc) | Deletes handled by the merge policy (README) | Not verified | Part of the transaction's b-tree | Not verified |
| Global statistics | Type-wide `BM25ScoringContext` across buckets | Per-segment stats combined at the searcher | Per index | `build_global_bm25_scorer` aggregates across FTS index segments (docs.rs) | Computed by the table | Not verified |
| Hybrid fusion | RRF, DBSF, LINEAR in `vector.fuse`; protocol `hybrid_search` | Application level or Elasticsearch RRF (not read) | Application level | LanceDB rerankers (not verified which) | None built in | RRF as SQL recipe, `weight/(k+rank)`, k=60 default, branch LIMIT 100-200 (ParadeDB RRF doc) |
| Embedded in-process | Yes (JVM) | Yes (JVM) | Yes (Rust) | Yes (Rust) | Yes (C) | No, a Postgres extension |

PostgreSQL's built-in full text is not BM25: `ts_rank` "do[es] not use any global information" and so cannot normalize (postgresql.org textsearch-controls). Meilisearch: I could not fetch its docs; from memory it ranks with ordered rules (words, typo, proximity, attribute, exactness) and not BM25. Treat that as unverified.

### 3.2 Hybrid retrieval practice

- RRF: `score = sum_i weight_i / (k + rank_i)`; k=60 is the default used by ParadeDB's recipe (documented, tune 20-40 for one much stronger branch and 80-100 for similar branches) and by `vector.fuse` (DEFAULT_K, SQLFunctionVectorFuse.java:~63). The original paper (Cormack, Clarke, Buettcher, SIGIR 2009) introduced it; I could not parse the PDF here, so the k=60 origin is from memory.
- Elastic's own comparison, July 2023 blog (vendor): RRF (k=20, N=1000) of BM25 plus ELSER was +1.4% average nDCG@10 over ELSER alone and +18% over BM25 alone. A linear combination with per-dataset weights tuned on 300 annotated queries gave +6% over ELSER and +24% over BM25. Their conclusion: linear needs normalization and annotations and its optimal weight is model specific, so RRF is the safer default (the post's absolute tables were images and not readable here; parameter search used 9 BEIR datasets).
- BEIR (Thakur et al., arXiv 2104.08663; independent benchmark): 18 datasets, 10 systems; BM25 is a "robust baseline"; re-ranking and late-interaction models are best on average zero-shot at high cost; dense and sparse retrievers often underperform. This is the reason to keep BM25 beside dense retrieval, and to measure on BEIR-style sets.
- Learned sparse (SPLADE) is a third family: ArcadeDB already has the index for it (2.1) but needs a model and an external tokenizer; I did not read any SPLADE numbers this session.
- Implication for agent memory: with no labelled queries per agent, RRF is the default and `LINEAR` needs a labelled set. Recency is a rank-only third list or a weight, not a score to normalize.

### 3.3 Incremental inserts and the tiered shape

- Lucene and Tantivy: documents buffer in a writer, flush into immutable segments, a merge policy merges them, deletes are bitmaps applied at refresh or merge. Visibility is controlled by a reader reload. This is "memtable plus sealed segments plus merge".
- SQLite FTS5: every committed transaction writes a b-tree level; automerge merges levels of similar size (default 4) and crisismerge forces a merge at 16 (sqlite.org).
- Lance: indexed fragments plus a flat scan of unindexed rows, merged later (LanceDB docs snippet via search, the primary page 404ed).
- ArcadeDB full text is already one tier: an LSM tree with mutable pages and compacted pages, so it has the merge shape, but its postings are per (token, RID) with no block structure and no per-block upper bounds. The sparse-vector index already has the full tiered shape (Memtable.java; sealed segments with block-max metadata; `.sparseseg`).
- What this implies for our tiered design (tail plus sealed segments plus merge, same as vector tiering): the tail (memtable) can be searched exhaustively with exact BM25 because it is small; sealed segments need block-max upper bounds per block; global df and N must be shared across tail and segments or scores drift between them (Lance builds a global scorer for exactly this reason, `build_global_bm25_scorer`). A deleted-doc bitmap per segment, not in-place edits, is the standard delete path.

### 3.4 Pure-Java options for BM25 in the engine

- Lucene is already a dependency (`lucene-analysis-common`, `lucene-queryparser`, core transitive, 10.5.2; engine/pom.xml:40, :187-200). Adopting it for the index itself would add `lucene-core` index code (IndexWriter, segments, Directory), which is a second storage engine beside the LSM pages: duplicate WAL, duplicate recovery, duplicate replication. The current design deliberately avoids this (LSMTreeFullTextIndex.java:83-86). I rate it the wrong direction for ACID and HA.
- Keep the LSM tree and add block-max: the cheapest in-engine path is to reuse the sparse-vector engine (memtable, `.sparseseg`, `BmwScorer` MaxScore, posting log) with BM25 term weights as the posting weight. Cost: BM25 weights depend on N, df and avgdl, which change; the standard fix is to store tf and doc length in the posting and compute the bound at query time per block (what Lucene does: it stores block-level max tf and min doc length, Elastic blog, vendor). The sparse engine today stores a float weight, not (tf, dl). So this is an extension, not a drop-in. Estimated cost: not measured; the sparse engine is about 12,000 lines (`wc -l` of the extracted files), the BM25-specific part (tf/dl block metadata, bound, global stats feed) I would guess at 1,500-3,000 lines plus tests. This is my estimate, not a measurement.
- A small in-house inverted index (tail only, in memory, exact BM25, no pruning) is a few hundred lines and is enough for a collection of thousands of memories; the existing path already does this implicitly. Block-max WAND matters only when posting lists are long (large N, common terms); for agent memory at 10^3 to 10^5 documents, MaxScore or exhaustive scoring should be within milliseconds. That is a hypothesis for the measurement plan, not a finding.
- Java Vector API: little relevance. BM25 inner loops are decode and branch heavy, not dense float math; the only plausible gain is decoding delta-coded blocks (already done in `VarInt`, `WeightCodec`) or batch scoring of a block. I would not plan on it. The JDK note: the user runs JDK 25, where the API is still an incubator module (from memory, unverified).

## 4. Smallest useful first step

Step 0 (no engine change, this week): the measurement in section 5 on what already exists, with the three-leg SQL from 2.5. It answers whether gaps 2 to 6 matter at all.

Step 1 (first engine change, only if step 0 shows a gap): pick by the measured loss.

1. If phrase or stemming loses relevance: a `language` metadata key mapping to Lucene analyzers plus optional positions (opt-in, so existing postings stay small). Smallest piece is the `language` key; positions are larger (a postings format change).
2. If recency fusion is the loss: add a `recency` leg or time-decay weight to `hybrid_search` and a documented SQL recipe; `vector.fuse` already accepts a rank-only list, so the engine change is in `HybridSearch` (a new leg name plus validation, HybridSearch.java:105, :325-350).
3. If latency at 10^5+ documents is the loss: block-max for the full-text index (3.4), a larger project that needs the maintainers.

Not proposed: switching the index to Lucene's own storage (3.4), a new fusion function (it exists), and BM25 in SQL (it exists).

## 5. Measurement plan

Style of our studies (arm, run, n scaled to the claim). Pre-registered rules go in a later design (DECISIONS #240 rule goes in the README then). This is the list of what to measure.

- Relevance. Small public BEIR sets, chosen for size: SciFact and NFCorpus (a few thousand documents each; sizes from memory, check), FiQA as the larger one. Report nDCG@10 and Recall@100, with the BEIR qrels. Arms: ArcadeDB BM25 with Standard (default), with `StandardEnglishStopWordsAnalyzer`, with `EnglishAnalyzer` (stemming); Lucene 10.5.2 directly on the same documents and analyzers (control: should match ArcadeDB within noise, and it checks the b/length-encoding difference); SQLite FTS5 `bm25()` with `porter`; Tantivy optional. Hybrid: BM25 plus a fixed dense model through `vector.fuse` with RRF, DBSF and LINEAR, and the protocol route; then the same plus a synthetic recency leg on an agent-memory-shaped set (timestamps, session ids, mixed languages including Korean).
- Latency. Query p50 and p99 for k=10 and k=100, warm and cold, single thread and 8 threads; short (2 terms) versus long (10 terms) queries; common terms (high df) versus rare. Over N = 10^3, 10^4, 10^5, 10^6 documents to find where the missing pruning (gap 6) starts to hurt. Repetitions scale with the claim (memory file "Repetitions scale with the claim"): at least 3 runs per arm for 2x claims, more for small deltas. Pin the JVM and note it (pair-must-match-JVM rule); timed runs on JDK 25 on the mini, with the laptop only verifying.
- Insert-to-searchable delay. Time from `commit()` return to the first query that returns the new document: same thread, other thread, other process (embedded), and in the writing transaction before commit. Under a concurrent writer at 1, 10 and 100 documents per second, and during a compaction. Compare with Lucene NRT refresh at 1 s and 100 ms (for context, not as a target).
- Churn correctness. Reuse `repros/fulltext-20261017/Ft.java` as the oracle: updates, deletes, rollbacks, reopens and compaction, with a LIST BY ITEM index included, at the release and at main. Add a drift check: BM25 score of a fixed query before and after 10% of documents are updated and deleted, against a freshly rebuilt index.
- Memory. Heap and RSS after load and after N queries; allocation per query (several fresh JVMs, per "allocation checks need several JVMs"); posting size per document; index size on disk versus Lucene's.
- Throughput. Bulk-load documents per second with and without the index, and with the index created after load (the existing code builds it at creation).

## 6. Questions for the maintainers (at most 5)

1. Is BM25 meant to be the default for every `FULL_TEXT` index, including ones created before it landed? The class comment at LSMTreeFullTextIndex.java:84-96 still describes the coordination count and `get` still has that branch (:422).
2. Would you accept an opt-in positional postings format so phrase queries check order, or is "all terms present" the intended phrase semantics (FullTextQueryExecutor.java:631-633)?
3. Is block-max pruning for the full-text index in scope, and would you rather reuse the sparse-vector segment engine (`BmwScorer`) or extend the LSM postings?
4. Would a `language` metadata key (mapped to Lucene analyzers, including stemming) be preferred over analyzer class names, and is a Korean analyzer acceptable as an optional dependency?
5. For agent memory, is a recency or time-decay leg in `hybrid_search` (and a Cypher full-text or fusion form next to `SEARCH VECTOR INDEX`) something you would take as a PR, or do you prefer it stay a documented SQL recipe?

## 7. Source list

Code (all at `a3a5d12457` in `$BUILD_SCRATCH/arcadedb-main-33e4747`'s object store): engine/pom.xml; index/fulltext/{LSMTreeFullTextIndex,FullTextQueryExecutor,FullTextSearch,BM25Scorer,BM25ScoringContext,FullTextCorpusDeltas,StandardEnglishStopWordsAnalyzer}.java; index/lsm/{LSMTreeIndex,FullTextPostingRID}.java; schema/FullTextIndexMetadata.java; function/sql/text/{SQLFunctionSearchIndex,FullTextFunctionSearch}.java; function/sql/vector/SQLFunctionVectorFuse.java; query/search/{HybridSearch,FullTextQuery}.java; index/sparsevector/{LSMSparseVectorIndex,BmwScorer,Memtable}.java; query/opencypher/{ast/SearchCallClause,procedures/db/VectorSearchClauseProcedure,procedures/db/DbIndexFulltextQueryNodes}.java; antlr4 Cypher25Parser.g4:177-178, SQLParser.g4:1315; test Issue10129FuseRerankRecordLoadTest.java.

Web: sqlite.org/fts5.html; github.com/quickwit-oss/tantivy (README); paradedb.com/blog/elasticsearch-vs-postgres (vendor); api.pgxn.org pg_search 0.25.7 docs hybrid/rrf.mdx (vendor); docs.rs lance-index 7.0.0 scalar/inverted.rs; docs.lancedb.com/indexing.md and a search snippet of lancedb.github.io/lancedb/fts (primary page 404); elastic.co blog "Faster retrieval of top hits in Elasticsearch with block-max WAND" (vendor, read via search summary only); elastic.co search-labs "improving information retrieval in the Elastic Stack: hybrid" (vendor, July 2023); lucene.apache.org SearcherManager javadoc (10.0.0); arxiv.org/abs/2104.08663 (BEIR, independent); postgresql.org/docs/current/textsearch-controls.html. Not read: Cormack et al. SIGIR 2009 (PDF unreadable), Meilisearch docs (404), Lance FTS format page (404).
