# perf-docs-ingest-20261004: SUMMARY

(Written by the coordinating session from the hunt agent's final report; the agent could not write files at hand-back. Details: `AUDIT.md`, `out/summary-balanced.txt`.)

**Which numbers.** October pin `417314c18` (`web_benchmarks_next.json`): tpch1 46.8k docs/s; tpch10 48.1k docs/s, 4.7x behind the upper-median comparator (PostgreSQL 223.7k; 3.4x against the midpoint of the two middle comparators), rank 6/7; index s at tpch10 59.84 against 11.94. Laptop ratios below: cores 4-5, balanced profile, p50 of 3, both JDKs where the code is Java.

**Main finding: newest main already closes the engine part; no upstream draft.**
- Pin against main, Java, the lane's single-thread write shape: 9.2x faster on main `ce107d0424` (21.58 s against 2.35 s per 1,000,000 documents, JDK 25), 9.6x on JDK 21.
- The commit: `62124466c9` ("keep reusing freed bucket pages", PR #8677, merged 2026-09-29), the fix for our #8660. Against its parent `aeb3a745f6`: 9.6x (JDK 25), 9.9x (JDK 21).
- Mechanism at the pin: 88.4% of the timed loop's JFR samples in `LocalBucket.findAvailableSpace`; the free-space map kept near-full pages until it held 100 entries.
- Through the lane's own Python path: 3.0x (67.04 s against 22.22 s for 2,000,000 SF1 line items).
- Index build: unchanged pin to main (1.05x to 1.1x).

| draft | kind | claim | ratio | control |
|---|---|---|---|---|
| draft-1-columnar-insert-for-the-documents-lane.md | own repo (bindings and l1_tpc), needs the user's fairness call | With the fixed engine about three quarters of the lane's ArcadeDB load is client side (feed 38-47%, JSON bridge about a third); a columnar insert (one Java array per column, documents built Java-side) removes the bridge | 2.24x on the lane's load (18.42 s to 8.21 s, 2,000,000 rows); SQLite's lane path 9.58 s on the same rows | same rows, engine, cores; every arm stored the same sums and count; cheaper row-wise bridges gain only 2-12% (tuples + dict(zip()) 1.02x, pandas to_json 1.12x, Java toMap/fromJSON 1.05x) |
| draft-2-parallel-insert-evidence-predates-the-allocator-fix.md | own repo (CAMPAIGN item 10, bindings docstring, import guide, example 22) | item 10's 1.6x, #8478's 2.5x, and the guide's partitioned 7.8 s vs 3.4 s were all measured on engines without `62124466c9`; there a multi-bucket load spread the per-bucket allocator cost. After the fix the engine is about 25% of the lane's path, so parallel loading gains at most about 1.3x on this harness, while 3 buckets cost the analytics 17-47% (item 10's own control) | pin vs main 9.2x / 9.6x; upper bound 18.71 s to about 14 s | `git merge-base --is-ancestor 62124466c9 c44f6604e8` fails; single bucket, parallel level 1: async 2.92 s vs sequential 2.35 s; multi-bucket not measurable on 2 cores, re-take at the re-pin |

**Not drafted:** residual `findAvailableSpace` 18.7% on main (257 samples, too thin); WAL 6% on main (2.21 s off vs 2.35 s on); declared-type conversion and validation about 20% (schema-less 1.86 s vs 2.35 s; the schema is part of the comparison); 100,000-record commits +38% / +46% per record over 10,000 on main (GC not ruled out; the lane commits at about 10,000); index build `CREATE INDEX ... (l_shipdate) NOTUNIQUE` on 1,000,000 rows 1.18-1.51 s on main, unchanged from the pin, 1.8-2.2x sqlite-jdbc's 0.65-0.66 s; JFR (110 samples): `LSMTreeIndex.build` adds each record through the transaction (`TransactionIndexContext$ComparableKey.compareTo` 17%, `String.checkIndex` 18%), a lead for the 5.0x index-s gap, too thin today; `DocumentBatcher.fill` with one lookup instead of three: 5%; async `createRecord` on one bucket: no gain on 2 cores.

**Run conditions.** First pass under power-saver (before 06:19Z) kept in `out/power-saver/`, not cited (one file straddles the switch). Host memory pressure not recorded on any run (rule arrived after the last run; `run.sh` now records it and sets `--memory-swap` equal to `-m`). All measurements ended 07:14:52Z, before the validity hunt started on cores 6-7.

**Files.** `AUDIT.md`, both drafts, `out/`, `src/` (DocIngestCost, DocIngestSqlite, DocIndexCost, DocJsonFill, perfdocs/ColumnBatcher, py_split, py_feed, jfr_hot, summarize), `run.sh`, `runall.sh`, `build-engine.sh`. Scratch `~/build-scratch/perf-docs/`: `lib-aeb3a745f6`, `lib-62124466c9`, `lib-ce10-sqlite`, `pyoct` (pin engine jar swapped in), `pycol` (columnar prototype jar).
