# Pre-registration: the table lanes, small size, solo and parallel

Status: written and committed before the harness code and before any timed run. Refs #118 (design), #195 (parallel method), #266 (this harness). Nothing in this file has been timed. The constants below are the first-cut values; a run's own registration re-fixes them before its first row, and a change after the first timed row makes it another study.

## 1. Question

For each cell of the two table lanes (table OLTP and table OLAP) on TPC-H at scale factor 1: what is its figure when it runs alone, and does a parallel run (two cells at once, each on half of the performance cores) give the same figure within a bound fixed from the solo runs?

## 2. Data

- TPC-H SF1 from the official TPC-H tools 3.0.1, `dbgen` unmodified, default seed. Every input file (eight tables, 22 query texts, 22 answer files) is checked against its SHA-256 in `inputs_small.json` before a load. A mismatch stops the run before a row exists.
- Queries: the 22 `qgen` texts with the validation parameters, answers from the kit's own answer files. Update sets (`orders.tbl.uN`, `lineitem.tbl.uN`, `delete.N`) from `dbgen -U 150`.
- One load per engine, by the engine's documented bulk-load path, named on the load record (`ingest_path`). Every run opens the stored result of that load, never the source files. The write path is measured by the insert, update and refresh cells of section 5.
- Other scales (smoke at SF 0.01) have no kit answers. The reference answer there is the DuckDB result, and a smoke result is never a row of the study.
- Extension point: the OpenAlex tables are not ready. Adding them means one more dataset module that provides the same five things (`tables`, `load`, `olap_cells`, `oltp_cells`, `check`) and a new `inputs_*.json`; no rule below changes.

## 3. Engines and settings

| Engine | Version | Class | Settings |
|---|---|---|---|
| SQLite | the stock `sqlite3` of the Python build | in-process | WAL; `synchronous=NORMAL` (class `bounded`, set explicitly; `FULL` at the check cell) |
| DuckDB | 2.0.1 | in-process | `memory_limit` 80 percent of the cell's budget (the vendor's default proportion); fsync at commit, not configurable (`stricter` by construction) |
| HumemDB | `humemdb==0.2.0` from PyPI | in-process | `humemdb.connect(path, durability=...)`: `relaxed` (WAL, `synchronous=NORMAL`) for class `bounded`, `strict` (WAL, `synchronous=FULL`) for `strict`, set explicitly (the library default changed after 0.2.0) and read back with `PRAGMA journal_mode` and `PRAGMA synchronous`; the SQL is the SQLite class's; no memory setting, as shipped |
| PostgreSQL | 18, container, image pinned by digest | served | `shared_buffers` 25 percent and `effective_cache_size` 75 percent of the cell's budget (the vendor's recommended proportions), the rest as shipped; `synchronous_commit=off` and `fsync=on` (class `bounded`, set explicitly; `synchronous_commit=on` at the check cell), `wal_writer_delay` at 200 ms read back; one container per run on the slot's cpus |
| ArcadeDB embedded | the pinned `arcadedb-jvm` release | in-process | heap from the cell's memory cap, `txWalFlush=0` (class `bounded`; `1` at the check cell) set as a JVM argument at process start and read from the opened database |

Memory rule: every engine gets the same memory budget per cell (`--mem-gb`, 24 GB by default; two caps fit in 48 GB) and uses it in its vendor's recommended proportion: PostgreSQL `shared_buffers` 25 percent of the budget (and `effective_cache_size` 75 percent, the planner's estimate of the cache), DuckDB `memory_limit` 80 percent, ArcadeDB heap 75 percent. SQLite has no memory knob with a vendor proportion and stays as shipped (the page cache of the operating system). The rule is fixed here before the first timed row; PostgreSQL's other settings (`work_mem`, parallel workers, checkpoints) stay as shipped, and the container's memory limit is the budget itself.

Engine versions: ArcadeDB is 26.11.1, the release that is published; the 26.12.1 release is not published yet. When it is, a later run re-pins `arcadedb-jvm` in `run_ab.sh` and re-registers the study, and no 26.11.1 row of this study is labelled as a 26.12.1 row.

The one durability class is `bounded` (design 3.0): no sync at commit, the engine or the operating system flushes in the background, and each engine's loss window is disclosed (design 6.6). It is set explicitly for every engine, never left at the engine's default. `strict` (an acknowledged commit is on stable storage before the acknowledgement) is registered only for the check cell, one small cell of the lane run solo beside its `bounded` twin. Durability of each engine of the study, in the words of design 6.6 (generated from it, never typed):

<!-- BEGIN GENERATED: durability rows (experiments/bounded_class.py, from design 6.6) -->

| Engine (design 6.6) | `bounded` setting (timed) | Loss window | Within 1 s | `strict` setting (check cell) | Flag |
|---|---|---|---|---|---|
| ArcadeDB (embedded and served) | `arcadedb.txWalFlush=0`, set explicitly at process start (`ARCADEDB_JVM_ARGS` for `arcadedb-jvm`, `ARCADEDB_NATIVE_ISOLATE_ARGS` for `arcadedb`, `JAVA_OPTS` for the server); the engine sets 1 in `production` server mode when it is not set | OS writeback, no time bound (the settings page lists no flush interval) | no | `txWalFlush=1`, data-only sync at every commit | none |
| DuckDB | none: no relaxed setting that is safe after a crash | none: syncs at every commit | not applicable | none: one cell only | stricter than the class |
| HumemDB | `humemdb.connect(path, durability="relaxed")`: WAL with `synchronous=NORMAL`; stated in `report.py`, not read from an audit result, until the HumemDB audit runs | not verified (the page says the commits since the last sync of the log may be lost at a power cut or an operating system crash; no interval is stated and none was counted) | not verified | `durability="strict"`: WAL with `synchronous=FULL` (`fullfsync=ON` on macOS) | none |
| PostgreSQL (all variants) | `synchronous_commit=off`, `fsync=on` | 600 ms (3 x `wal_writer_delay` of 200 ms, read back) | yes | `synchronous_commit=on` | none |
| SQLite (also under sqlite-vec) | WAL, `synchronous=NORMAL` | until the next WAL checkpoint: 1,000 pages by default (`wal_autocheckpoint`), about 4 MB of WAL; no time bound at a low write rate | no | WAL, `synchronous=FULL` | none |

<!-- END GENERATED: durability rows -->

The kit gives each engine the class of its cell. A `bounded` cell runs the engine at the setting of its row above. The check cell is `read_modify_write` at `strict` (solo, n=3, small size only, never in the parallel pass) for every engine that has a relaxed setting to compare with; DuckDB has no relaxed setting, runs its one setting in every write cell, has no check cell, and its rows carry the flag `stricter` (page text `stricter than the class`). An engine whose class cannot be reached would carry `class unreachable`; none of these five is. Every write row carries the class, the setting as read back, the loss window and the flag. The count of durability calls against commits is the untimed `durability` command: per class it reads the setting back and counts the calls per commit under `strace` for the in-process engines, well under one at `bounded` and at least one at `strict` (DuckDB, which is stricter than the class, is held to the strict rule); PostgreSQL is served and is counted on the server side by `experiments/durability_audit`. Every setting above is read back from the running engine into the row. A read-back that differs from this table makes the cell `not run`. The settings appendix of the main pre-registration is not frozen yet; where it differs from this table, it wins at freeze and this file is edited before the first timed row. The same indexes for every engine, as TPC-H allows (to verify against the specification before freeze): primary keys, foreign keys and date columns. After the load every engine gets its own settle step (`ANALYZE` for SQLite and PostgreSQL, `CHECKPOINT` for DuckDB and PostgreSQL), and the indexes are created after the load. Q15 creates and drops a view, so its run works on a copy of the store, like every write cell. HumemDB's bundled SQLite has no arm in this repository and is not part of the first cut.

## 4. Forms and outcomes

Every (engine, cell) pair ends in one outcome of the design: `answered`, `rewrite`, `cannot express`, `error`, `wrong`, `over cap`, `not run`.

- The first form tried is the suite's text (`suite`): the `qgen` text with the dialect step `limit` only (the Oracle `where rownum <= N;` line that `qgen` prints becomes `LIMIT N`) and the statements of Q15 run in order.
- If it errors or answers wrong, the engine's rewrite chain is tried in a fixed order. Each rewrite is a named, mechanical, deterministic text step (`interval-precision`, `fold-date-arith`, `extract-substring`, `fold-literal-arith`, `derived-column-names`) listed in `table_engines.py`; no other translation exists. The first form with a right answer wins and is named in the row (`form`), outcome `rewrite`.
- A query with no reference answer (smoke scales with no DuckDB answer for it) is `not run`, never `wrong`.
- Nothing is invented beyond that. A cell where no form works records the error text of every form it tried (`tried`) and ends `error`, `wrong` or `cannot express`. ArcadeDB has no ad hoc `JOIN`, no `EXISTS` subquery and no views: its cells that need them are `cannot express` with the engine's own error.
- Amendment of 2026-12-20 (humemai/mmdbbench#851; no timed run has used it yet): the standard SQL text alone answers 2 of the 22 queries in ArcadeDB. Its classes get one more form, sql-links (not a rewrite rule), tried after the standard forms: the load stores each foreign key also as a record link (the plain columns and the indexes stay), and the 20 other queries are written in ArcadeDB's own SQL over the links (`table_arcadedb_queries.py`). The answer must equal the oracle's like any form, the row names the form and the layout, and its load time and size include the links. The cells `insert` and `tpch_rf1` store the links of the inserted rows as well (each parent found by its unique key in the statement), so the write figures of these classes carry the cost of the layout.
- The choice of forms is made once, untimed, by `qualify`, written to `forms_<engine>.json` and frozen by its SHA-256 in the run manifest. Timed runs only read it.

## 5. Cells

Table OLAP: `q01` to `q22`, validation parameters, one binding, per engine.

Table OLTP, one client (the client counts of the design are open decision 8.2.2 and are not invented here), per engine, every write cell in the class `bounded` (the check cell at `strict`):

| cell | operation | ops per run | state check |
|---|---|---|---|
| `point_read` | `orders` by `o_orderkey` | 1000 | rows equal the golden rows |
| `insert` | one `orders` row per transaction, from update set 1 | 1000 | count and key sum |
| `update` | `customer.c_acctbal + 1` by key | 1000 | sum moved by the number of ops |
| `delete` | `orders` by key, keys of delete set 1 | 1000 | no key left |
| `read_modify_write` | read an order, update it and its customer in one transaction | 500 | both sums moved by the number of ops |
| `tpch_rf1` | refresh function 1, update set 2, one transaction per order with its lines | 1 set | row counts equal the set |
| `tpch_rf2` | refresh function 2, delete set 2, orders and lines | 1 set | rows gone |

Keys are drawn by a seeded generator (seed 20261203) from keys that exist. Each write cell runs on a fresh clone of the stored load. Before the timed ops, 10 percent of the ops run untimed on disjoint keys. An engine with no multi-statement transaction gets `cannot express` for `read_modify_write`, `tpch_rf1` and `tpch_rf2`.

## 6. What one run measures

A run is one fresh process (and for PostgreSQL one fresh container on a fresh clone), pinned by `taskset` to its cpus.

- Clock: query in to every row fetched into Python values (`list` of tuples), outside the clock the answer digest. Connect and open are outside the clock.
- OLAP run: one cold execution (also the warm-up, untimed in the figure and printed as `cold_ms`), then W=3 timed executions; the run's figure is their median. A cold execution above 60 s reduces W to 1; one above the cap of 300 s is `over cap`, the run is stopped, and the lower bound is printed. Same rule for every engine.
- OLTP run: the figure is the median per-op latency, with p95, and the throughput as ops divided by the timed wall time. RF1 and RF2 print their total seconds.
- Decision metrics per cell: OLAP `median_ms`; OLTP `median_ms` and `ops_per_s`; RF `total_s`.
- Solo bootstrap: the median and the 95 percent interval of the medians of the runs, 10000 resamples, generator seed 1 (the paired timing library of humem-ops).

## 7. Solo pass

n=5 data runs per cell, all cpus of the solo set (default 0-11), repetition-major (repetition 1 of every cell, then 2, ...), engine order shuffled per repetition with seed 20261203. A run is dropped and topped up (at most twice) when it is invalid (section 10).

## 8. Parallel pass (the layout of #195)

- One claim, two slots: slot A cpus 0-5, slot B cpus 6-11, at most two runs at once. Each cell keeps its own memory cap; two caps fit in 48 GB.
- Five neighbour classes by rank of the solo runs, in this order, each taking the top fifth of the cells not yet taken: memory (peak RSS), disk (bytes read and written per second), compute (busy cores), heat (package temperature rise, else CPU seconds), light (the rest).
- Five rounds, one data run per cell per round, in pairs; in round r a cell of class i is paired with a cell of class (r - i) mod 5, so each cell meets each class once. Partners are matched by solo duration with seeded jitter (sigma 0.3 on the log, seed 20261203). Each cell has 2 or 3 of its 5 runs in each slot. A class with no cell to match gets a stand-in neighbour that is not data.
- The cell that ends first runs again until the other ends, so the neighbour is present for the whole run. Those repeats are never data.
- Anchors: each cell with a solo median wall time of at most 15 minutes runs once alone in one slot (half in A, half in B).
- Drift checks, the A/A control: the ten shortest cells run alone on the solo cpus at the start and at the end of the pass, one run each. Per check the ratio to the cell's solo mean is taken on the cell's index; the pooled median of the ratios of the start checks, and of the end checks, gets a bootstrap interval (10000 resamples, seed 1). The control is clean when the interval contains 1.0 or lies inside 0.97 to 1.03. An unclean control marks every verdict of the pass `aa_unclean` and they are not reportable; the verdicts are not adjusted.

## 9. Index, bound and verdict (constants of #195, re-fixed per run)

- Index of one run: the mean over the cell's decision metrics of the log of the value, with the sign turned for a throughput. Ratio of a cell: exp(mean index of its parallel data runs minus mean index of its solo runs). Above 1 is slower in parallel.
- Bound B = max(0.03, exp(3.2 s) - 1), s the larger of the cell's own solo standard deviation of the index and the median of that deviation over the cells of its family (lane and engine). The same formula gives each metric its bound. All bounds are computed from the solo runs and written before the first parallel run.
- Intervals are Welch t intervals.
- Verdict, in this order. NOT-DECIDABLE: B above 0.10. FAIL: two or more data runs ended at the cap, or the 95 percent interval of the ratio lies wholly outside the bound, or that of one metric lies wholly outside its bound (needs at least 4 valid parallel and 3 solo runs). UNDECIDED: fewer than 4 valid parallel runs, fewer than 3 solo runs, or one run at the cap. PASS: the 90 percent interval of the ratio lies inside 1/(1+B) to 1+B. UNDECIDED otherwise.
- Class (of the target cell's neighbour class): FAIL when at least 20 percent of its decided cells FAIL; PASS when none FAIL and at least 80 percent PASS; UNDECIDED otherwise. A cell may run beside another only if its verdict is PASS and its class is not FAIL.
- What a PASS says: the solo figure was recovered within the bound in this layout. It does not say a neighbour has no effect, and a parallel figure is labelled as measured beside another cell.

## 10. Valid runs and noise drops

A solo, parallel, anchor or drift run is invalid, is not read and is topped up (at most twice, same slot, same neighbour) when any of these holds:

- the run errored or wrote no row (a run at the cap is a result, not invalid);
- foreign CPU outside the claim's cpus above 0.5 core (mean of the samples taken during the run);
- a container the study did not start was running;
- in a pair, the other slot had a process running less than 90 percent of the run's timed section (from the end of the engine's open to the end of the last timed operation), or the two data runs started more than 5 s apart;
- another study run overlapped an anchor or a drift check;
- the engine's settings read back differ.

Package throttle time and a failed temperature gate (at most 70 C, wait at most 900 s) void nothing; they are recorded per run as covariates with the package temperature, the CPU seconds, the peak resident memory and the bytes read and written.

## 11. Answers

Checked before any timed run (at `qualify`) and again from every timed run's own rows (digest taken after the clock stops). Integer, text and date columns equal exactly. Other numeric columns: absolute difference at most 0.0051 (the answer files print two decimals), or relative at most 1e-9. Rows compared in order; if only the order of rows differs, the answer is accepted and the row says `order_tied`. SF1 compares with the kit's answer files. A `wrong` cell gets a written harness audit before it is published.

## 12. Not claimed

No figure here is a benchmark row of a run until its own registration says so. The first-cut OLTP has one client. Cache state: a fresh process per run; the page cache is not dropped (open decision 15). PostgreSQL's memory is set by the rule of section 3; its other settings are as shipped, and a wider tuning is the settings appendix's decision. Nothing about sizes above SF1.


## Amendment of 2026-12-20: a rule for the column list after a derived table's alias (Refs #851; no timed run has used it yet)

What changed: a fifth rewrite rule, `derived-column-names`, is registered for SQLite and HumemDB. It moves a column list that follows a derived table's alias into the derived table as column aliases (`(select a, count(b) from t) as x (c1, c2)` becomes `(select a as c1, count(b) as c2 from t) as x`). It is a general textual step, applied only as a later form of the chain, so engines that run the standard text keep it. TPC-H Q13 is the query that needs it. Q13 on SQLite and HumemDB was `cannot express` (`near "(": syntax error`); it now ends `rewrite` when the answer equals the oracle's. The earlier sentence that SQLite keeps a `cannot express` q13 no longer holds for the next pass.

Why: the issue is a gap of the benchmark, not of the database, because SQLite can answer the query once the names sit inside the derived table. No timed run has used the change yet. The published 26.12 rows and figures stay as they are.

## Amendment of 2026-12-22: memory, disk, and CPU numbers that mean the same for every kind of database (Refs #901; added before any timed run of the next pass)

A row carries two memory figures, read inside the cell process once per second from `memory.stat` of the client scope and of every container of the cell, added at the same tick (`experiments/memory_peak.py`, `Meter`): `mem_owned_mib`, the peak of anonymous plus shared memory (heaps, buffers, `shared_buffers`), and `mem_file_mib`, the peak of the file cache (mapped and read files), never added to the first. A Java heap counts as the memory the JVM touched, not the live size; a mapped file counts as file. The peaks start after the harness's own work (the copy of the store, its hashes, the start of the engine), and the last sample is taken before the engine closes. The limits and the queue still use the cgroup peak with the cache (`cgroup_peak_mib`, what the kernel enforces); it is not called memory on a page. The heap or buffer-pool setting stays in `settings`, with the rule that chose it. `min_limit_mib` is the learned peak the cell's limit came from. Disk is one number, `store_bytes`: the blocks allocated after a clean close of the build, by one helper for files and for container volumes (`store_apparent_bytes` keeps the length where an engine had one). CPU is `cpu_window_s` (client plus server over the timed parts only, marked right outside the timed loops), `cores_used` and `cpu_ms_per_op` per timed operation; a lane with no clean timed loop (key-value, lifecycle, the ingest cells) prints none; `cpu_s` and `server_cpu_s` remain whole-run covariates. Where this file promised other memory, disk, or CPU figures, only the above are measured.

## Amendment of 2026-12-23: a served engine cannot swap, as an embedded engine cannot (Refs #957, #794; added before any timed run of the next pass)

Every container of a served engine, in a timed cell and in an untimed step, has `--memory-swap` equal to `--memory`, the rule of the embedded engine's cgroup scope (`MemorySwapMax=0`), where before many could use as much swap again as memory on a host with swap; a server over its limit now ends `out of memory` where it could have swapped, and a row that records the server's memory records the swap limit in force as `server_swap_max_bytes` (bytes, -1 for no limit), the record of a load as `load_server_swap_max_bytes`.
