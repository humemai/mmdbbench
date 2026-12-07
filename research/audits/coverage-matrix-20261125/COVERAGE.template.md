# MMDBBench coverage matrix, 2026-11-25

Private notes. Question (owner, 2026-11-25): by February 2027 there may be a new mini and ArcadeDB 27.2.1 may support PostgreSQL, so will MMDBBench be a legitimate comparison of tables, graphs, vectors and time series for all multi-model databases, both OLAP and OLTP?

Every number below is computed by `build_coverage.py` (next to this file) from `experiments/results/runs_paper.csv`, `experiments/results/web_benchmarks.json`, `experiments/roster_2611.json`, `experiments/PROTOCOL.md`, the output of `experiments/equivalence_check.py` on the frozen rows (`equivalence_check.out`) and, for the pending lanes only, `.notes/bench/SUBSET-RERUN-ESTIMATE.md`. Language and API per engine come from the `query_language` row field where the lane records it, otherwise from COMPARATORS.md and PAGE-SPEC.md (typed in the script, marked "no row field" below). Nothing was run on the mini; nothing was queued; no pin or row was changed.

## 1. Answer

Not yet, and the answer does not depend on the new mini or on 27.2.1. What stands today is narrower than the question: {{V:n_rows}} frozen rows ({{V:instruments}} instrument, host `{{V:hosts}}`, ArcadeDB 26.11.1) cover four lanes (`{{V:lanes_with_rows}}`: tables, graphs, dense vectors, cross-model) at a small and a large size, three repetitions per cell, for five multi-model engines plus specialists. The page itself says "pending" for `{{V:pending}}`, so time series, sparse vectors, lifecycle and the deployment lane have no landed row at this version. OLTP is single-client only and the tables lane has no join. A claim that fits the evidence is: "five multi-model engines and their specialist rivals, on one host, for the lanes that have rows, single client". It does not fit "all multi-model databases" or "OLTP and OLAP" yet.

## 2. View 1: data model and workload by engine

Notation per cell: `S` a finished row at the small size, `L` a finished row at the large size, `F` the single full-network size of graph analytics. `(c)` censored by the per-cell budget, `(e)` envelope failure (memory cap), `(f)` failed inside budget; `L+(f)` means at least one arm of that engine finished at L and another failed. `xN`: N columns declared not expressible (a declared absence). `-`: no arm of that engine on that table. `pending`: the payload's `pending_tables` says "still being measured at this version". `no lane`: no lane in the repository measures it. `spec only`: PAGE-SPEC describes a table but the payload has none.

{{F:matrix_full}}

The five multi-model engines only, with the number of other engines that have a row on the same table:

{{F:matrix_compact}}

How many of the seven workloads on the page (Tables OLTP, Tables OLAP, Graph OLTP, Graph OLAP, Dense, Cross-model, Cross-model crash) each multi-model engine has at least one finished row for:

{{F:finished}}

### 2.1 Detail: size classes, version, language, durability class, repetitions

Size classes: small is `tpch1`, `sf1`, `e2`, `small`; large is `tpch10`, `sf10`, `e2_500k`, `deep10m`. Every row has instrument `{{V:instruments}}` on host `{{V:hosts}}`. Language is the row field `query_language` where the lane records it (lanes with that field: `{{V:ql_lanes}}`, {{V:rows_with_query_language}} rows); every other cell is "no row field" and comes from COMPARATORS.md.

{{F:detail}}

### 2.2 Cells with an outcome instead of a number ({{V:n_outcomes}} entries, `{{V:outcome_counts}}`)

{{F:outcomes}}

### 2.3 Declared absences that are not "cannot express" ({{V:declared_absences_total}} declared absences in all, by kind `{{V:declared_absence_kinds}}`)

{{F:absences}}

### 2.4 Arms with an entry at one size and none at the other

{{F:holes}}

The SurrealDB and CrateDB lines follow the cap rule (an arm censored at the small size is not run at the larger one). The Redis lines on both document tables have no declared outcome in the payload's `declared_absences` or `outcome` fields. The page may say it in prose, which I did not read; it is the one hole here that is not obviously declared.

### 2.5 Finished rows that carry a censored query

{{V:rows_with_a_censored_query}} of {{V:n_rows}} frozen rows carry at least one per-query censored flag (the row finished, one or more queries hit the per-query budget):

{{F:censored_rows}}

### 2.6 Not on the page at all

Registered arms outside the 26.11.1 subset (`make_2611_stages.OUTSIDE`): {{V:roster_outside_prefixes}}. The roster of the pass has {{V:roster_cells}} cells in the lanes `{{V:roster_lanes}}`; {{V:roster_outside_cells}} cells are registered but outside (`{{V:roster_outside_lanes}}`). {{V:roster_profile_dropped}} cells were dropped by profile (the quantized dense arms, reason `quantized-dense`). So the page has no Milvus, Elasticsearch, FalkorDB, QuestDB, TimescaleDB, Chroma or LanceDB arm of its own at this version.

## 3. View 2: OLTP-like and OLAP-like measures

Which measures exist per workload, read from the payload's column lists and the durability table (`present` when a column matches, `missing` when the measure applies and no column exists, `n/a` when the measure does not apply to that table, `pending` for the lanes without rows):

{{F:view2}}

Durability table (write latency at both classes), operations by engine family:

{{F:durability}}

What this says. OLTP has single-operation latency, a tail percentile on one operation, and write latency at both durability classes for documents, graph and cross-model. It has no throughput under concurrent clients: PAGE-SPEC section 7 states it ("concurrency and load: our own harness is censored above about 4 clients by GIL queueing"), and `OLTP ops/s` is one client. It has no mixed workload. The dense lane times insert and delete into a built index at the 1M size only and at the relaxed class only. OLAP has scans and aggregates (no join, one table), LSQB's nine pattern counts at the single full-network size, and bulk-load rates everywhere. It has no concurrent analytic queries, no join workload, no graph algorithms (Graphalytics is declared out of scope in COMPARATORS.md), and no OLAP over data that is being written.

## 4. View 3: fairness checks the protocol claims, against the frozen rows

| claim (PROTOCOL / FAIRNESS) | what the {{V:n_rows}} frozen rows show | exception or violation |
|---|---|---|
| Same data, same answers (F11, DECISIONS #88) | `equivalence_check.py` on `runs_paper.csv`: {{V:eq_failures}} failures, {{V:eq_groups_ok}} groups checked and agreeing, {{V:eq_unchecked}} unchecked, {{V:eq_declared}} lanes declared checked by other means (dense by recall, cross-model crash by torn state) | {{V:eq_known}} KNOWN disagreements, all `{{V:eq_known_engines}}` graph write read-backs (apache/age#2587), published with a note |
| Same cpuset (F1) | `cpuset` values: `{{V:cpuset_values}}` | none in the rows |
| Same memory envelope per lane and size (F3) | one effective cap per (lane, size) after normalising served rows to the server cap: {{V:envelope_pairs}} (lane, size) pairs, {{V:envelope_nonuniform_n}} with more than one cap (the map is in `computed.json`) | JVM heap differs by design: ArcadeDB `-Xmx` comes from the cell's memory budget (half the cap in most cells, two thirds at `deep10m`) with `-Xms` unset, others keep the vendor's initial heap (F3, F3d); heap per lane and size is in `computed.json` (`heap_by_lane_scale`) |
| Same durability class per table, both classes on every timed write (F10, #90) | write cells (documents, graph, cross-model): {{V:both_class_write_arms}} of {{V:write_arms}} arms carry both classes; relaxed-only write arms: {{V:relaxed_only_write_arms}} | engines with no knob (DuckDB, LadybugDB, Neo4j and arms built on them) run once and declare it; reads, search and bulk ingest are relaxed only by design; the strict class is a fixed device tax, so strict numbers converge |
| Stock settings, defaults first (PROTOCOL 7, #114 "no workaround flag, no tuning for ArcadeDB") | PROTOCOL section 7 lists {{V:overrides_total}} override rows, {{V:overrides_arcadedb}} of them naming ArcadeDB; by category `{{V:overrides_by_category}}` | ArcadeDB rows that carry a non-stock setting field: `server_query_max_heap_elements` on {{V:rows_with_server_query_max_heap_elements}} of {{V:rows_arcadedb}} ArcadeDB rows, `server_http_body_max_bytes` on {{V:rows_with_server_http_body_max_bytes}}, `addHierarchy=true` on {{V:rows_add_hierarchy_true}} (dense). They are disclosed and sanctioned in PROTOCOL 7 as escape hatch, transport limit or operating point. #114 says "no workaround flag and no tuning for ArcadeDB" for the final numbers; whether these three count as workaround flags is the owner's call, and today the two texts are only consistent if each is argued as sanctioned |
| Each engine in its best native language | `query_language` is recorded only on the graph lane ({{V:rows_with_query_language}} rows); every other lane does not record it per row | ArcadeDB graph runs openCypher although the engine has its own SQL (DECISIONS #113); MongoDB graph runs chained `$lookup`, never `$graphLookup` (PROTOCOL 7); PG+AGE runs Cypher through `cypher()` in SQL; DuckPGQ is the one SQL/PGQ arm and has no finished OLTP row; "best" is a decision of the harness authors, not a measurement |
| n and intervals | rep ids `{{V:rep_ids}}`, so every cell has exactly 3 repetitions (rep ids are only 1, 2, 3, so a cell with 6 or 12 rows holds two or four arms that share a backend key, for example the JVM and native builds); medians with min and max, no interval | p50 cells with n of 3 or more whose max over min exceeds 1.3: see table below; a ratio under about 1.3x is not decidable from three runs |
| Pinned artifacts | {{V:served_rows}} served rows: {{V:served_ref_kinds}} by `server_image_ref`; comparators by sha256 digest, ArcadeDB and the composed stacks by a locally built image tag (`{{V:local_tags}}`), pinned by commit or by Dockerfile digests | ArcadeDB's two images: the native server reports commit 0f3bb2238c, every other build a3a5d1245, 68 changed lines, all version strings (disclosed in the page conditions) |
| Same host, same pass, compare within a pass | one host; rows span {{V:ts_first}} to {{V:ts_last}} ({{V:pass_days}} days); {{V:excluded_windows}} excluded windows; pre-cell temperature gate: {{V:precell_temp_rows}} rows record it, {{V:precell_temp_over_70}} above 70 C (max {{V:precell_temp_max}}) | the host throttles under load and drifts between passes (PROTOCOL 2); old-mini rows are history from February 2027 |
| Warm queries disjoint from cold (PROTOCOL) | not checkable from rows | "knowingly violated for l3d" (PROTOCOL): the dense driver replays the test set after 20 untimed warmups drawn from it |
| Serial only (F2) | no partial-cpuset rows; `pgwire` twin rows: {{V:pgwire_rows}} | none |

Spread of the small-run medians (this is the n=3 weakness in numbers):

{{F:spread}}

## 5. Ranked gaps

Rank is by how much the gap weakens the sentence "MMDBBench is a credible comparison of tables, graphs, vectors and time series, OLTP and OLAP". Host time comes from the rows: the four landed lanes cost {{V:hours_small}} h at the small size ({{V:n_arms_small}} arm-lane combinations; ArcadeDB arms alone {{V:hours_small_arcadedb}} h, which is the #121 table) and {{V:hours_large}} h at the large and full-network sizes ({{V:hours_large_arcadedb}} h for ArcadeDB), build plus the OLTP phase, three repetitions, a lower bound because the timed query phases are not in it.

{{F:hours}}

| # | gap | kind | what it takes |
|---|---|---|---|
| 1 | Time series has no landed row at this version; sparse vectors, lifecycle, restart and the deployment lane have none either | missing workload (the page says "pending" for these) | First measurements, not a rerun: the October pass is retired by the instrument rule, so the comparators of these lanes need a 2026-11 pass too, and QuestDB, TimescaleDB, Elasticsearch and Milvus are outside the 26.11.1 subset. No 26.11.1 row prices it. Reference only: October pass 1 (superseded, one repetition, all sizes, `.notes` only) took {{V:pend_lane_h}}; three repetitions is the upper reading. #114 reruns them "as far as ready, small size only" |
| 2 | OLTP is single client; no throughput under concurrent clients, no mixed read and write, no concurrent analytic query | missing workload and weakness of the method (Python harness is GIL-censored above about 4 clients) | A non-Python load generator and a concurrency design (client counts, think time, steady state) before any run. Cost cannot be read from the rows; the existing OLTP phase is inside the {{V:hours_small}} h. This is the gap that decides whether "OLTP" may be said at all |
| 3 | The tables lane has no join: TPC-H Q1, Q6 and three line-item scans over one table, and TPC-C on the same tables; "documents" are the same rows, with no nested-document workload | missing workload (#118) | Load all TPC-H tables, add join queries (multi-table TPC-H subset, a foreign-key TPC-C variant), keep the comparators that already speak SQL (PostgreSQL, DuckDB, SQLite, CrateDB). Reference cost of the current tables lane: see the `l1tpc` lines of the hours table (`tpch1`, `tpch10`) |
| 4 | Everything is on the old mini; the large size reruns in February 2027 on the new host and 2026 rows become labelled history, never compared with new-host rows | weakness of the method (host change) | The whole small pass again on the new host (#174 step 3) before the large pass; canary cells (#165) tie the hosts. At 26.11.1 cost: {{V:hours_small}} h small, {{V:hours_large}} h large and full-network, one cell at a time, so a serial large pass is at least the large figure before the query phases (#174 expects weeks) |
| 5 | Engine holes: SurrealDB (a multi-model engine) has a finished row for {{V:surreal_finished}} of the seven workloads (ArcadeDB, ArangoDB, MongoDB and PostgreSQL: all seven); DuckPGQ no graph OLTP row; Redis no SF10 row with no declared outcome; one ArcadeDB arm failed at 9.99M (#99); {{V:roster_outside_cells}} registered cells outside the subset | missing engine and missing size | Caps decided in advance for the large size (#174 step 4), so a censored cell is a pre-registered result; fix the #99 cell; declare the Redis hole; decide whether the specialists outside the subset return. Little extra host time, mostly the caps themselves |
| 6 | n=3 with min and max, no interval; {{V:spread_min_pct}} to {{V:spread_max_pct}} of p50 cells spread by more than 1.3x between runs | weakness of the method | n=5 on the headline cells gives 5/3 of the time: {{V:hours_small_n5}} h instead of {{V:hours_small}} h for the four small lanes, {{V:hours_small_arcadedb_n5}} h instead of {{V:hours_small_arcadedb}} h for the ArcadeDB arms. #164 and #165 plan n=5 for the pilot and the canaries only |
| 7 | Scale and shape limits: graph analytics at one size (10k people, full network), graph OLTP up to 66k people, dense vectors at 96 and 128 dimensions and k=10, fp32 only on the page, no filtered vector search except inside the cross-model lane | missing size and workload | Modern embedding dimensions (768 and up), a larger graph, int8 arms back (the {{V:roster_profile_dropped}} dropped cells), filtered search: new datasets and caps; host time unknown until the new host is qualified |
| 8 | Operations are not measured: import and export, backup and restore, replication, network, lifecycle and restart (pending or spec only) | missing workload | Lifecycle and restart specs exist and have arms; backup, restore, replication need new drivers. Needed only if the claim covers operations |
| 9 | No full-text or hybrid text workload; sparse vectors pending | missing workload | The sparse lane (pending) covers learned sparse retrieval; BM25 and hybrid would be new |
| 10 | Claim scope: "all multi-model databases" | weakness of the claim | Wording, not hours: "five multi-model engines (ArcadeDB, ArangoDB, MongoDB, SurrealDB, PostgreSQL with AGE and pgvector) and their specialist rivals". Engines not on the page, for example Couchbase and the commercial multi-model engines, are not covered; OrientDB (ancestor) and the cloud-only engines are excluded by decision (COMPARATORS.md, "Not added") |

## 6. The PostgreSQL question

What exists now. ArcadeDB has a PostgreSQL wire protocol plugin (a transport: psycopg talks to ArcadeDB's own SQL). The benchmark has a labelled sensitivity twin for it (CAMPAIGN.md section 7, row 6) and the frozen rows carry {{V:pgwire_rows}} of those twin rows (its mini run is still open). That is not PostgreSQL-flavoured SQL. The language (a separate `postgresql` language with joins, in the fork `humemai/arcadedb`, branch `feat/postgresql-prototype`) is a prototype whose upstream status is the maintainers' decision (discussion 11292), nothing is upstream, and owner rule since 2026-11-23: nothing upstream before numbers. Whether 27.2.1 contains it is therefore not something the benchmark can plan on.

What an arm would be, and the rule that decides it. #114 says final numbers use stock settings of the released engine. A fork build is not a released engine. So the first arm is a PREVIEW arm: a fork build pinned by commit and by image digest, labelled "preview, not a release" on its row and on the page, kept in its own block, never mixed into the rows of released engines in one comparison, never in the multi-model coverage table as a measured cell, and never described as ArcadeDB 27.2.1. If 27.2.1 (or a later stable) ships the language, the arm becomes a released arm with stock settings and sits beside "ArcadeDB (SQL)" as "ArcadeDB (PostgreSQL SQL)", the same engine and the same data in two languages, which is the point of #118. The row must record language, commit and digest like every other arm.

Which lanes it enters. First the tables lane of #118, where JOIN is the missing workload (gap 3) and where PostgreSQL 18.6, DuckDB, SQLite and CrateDB already speak SQL. Second, as a labelled sensitivity arm on graph OLTP, because the fork turns a join through an edge table into a traversal and the question "SQL join against Cypher on the same records" is answerable there. Third, optionally, the dense lane through the pgvector operators the fork already accepts. Not time series and not cross-model until a single transaction can span the languages. It cannot change gaps 1, 2 and 4: the PostgreSQL language arm does not give the page a time-series row, a concurrent client or a new host.

## 7. What is solid

- The four landed lanes have exactly three repetitions on every cell, one instrument, one host, one cpuset, one memory envelope per lane and size, and the repo's own equivalence gate passes on the frozen rows (zero failures, {{V:eq_groups_ok}} groups agreeing, no unchecked group, six known and disclosed PG+AGE read-back disagreements).
- Both durability classes on every timed write of documents, graph and cross-model for {{V:both_class_write_arms}} arms; the durability table shows what waiting for the disk costs.
- A failed or censored cell stays a printed outcome with its cap named ({{V:n_outcomes}} such entries), and absences are declared with a reason ({{V:declared_absences_total}}).
- Overrides are listed and disclosed ({{V:overrides_total}} rows in PROTOCOL section 7), comparators are pinned by digest, and the rows carry engine commit, image reference and configuration fields.
- The ArcadeDB small-size cost is known from the rows: {{V:hours_small_arcadedb}} h for the ArcadeDB arms, {{V:hours_small}} h for all arms.

## 8. How this was made

`build_coverage.py` reads the files named at the top and writes `computed.json` and this file from `COVERAGE.template.md`. Run it with `uv run --no-project python -I build_coverage.py` in this directory. `equivalence_check.out` is the saved output of `python equivalence_check.py --rows results/runs_paper.csv` from `experiments/` at the commit that holds the frozen rows. The old-pass hours per lane (`lane_h`) come from a superseded October snapshot in `.notes` and are used only as an order of magnitude for the pending lanes.
