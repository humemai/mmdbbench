# Page reads per vector query under a bounded page cache (OPEN-ITEMS #73 step 2)

Written 2026-10-30 before any run. Untimed probe: counts only, wall time is printed for information. Jars: upstream main 313f23e234 (`PINS`; includes #10975, the BINARY search over 1-bit codes, so BINARY is a real arm).

## Amendment 2026-10-30 (v2, written before any valid run): the first run is void

The first run (2026-10-30 10:30 to 11:08 KST, untimed, 54 cells, `run.out`) decides nothing, for two reasons.

1. The data was isotropic random Gaussian unit vectors (seed 7, 768-d). They have no neighbourhood structure: recall@10 was 0.164 (NONE), 0.160 (INT8) and 0.089 (BINARY), identical across cache sizes and paths. The walk's page reads and recall on such data describe nothing a user has. Under the pre-registered rule below ("recall ok" is required for every row of the table) that run cannot decide.
2. `run.sh` printed `CELLS-MISSING got 0 expected 54` and `STAMP-MISSING` although all 54 cells had run: the probe's `RESULT` lines were glued to the end of engine log lines (the engine logger writes to the same stream without a trailing newline), so `^RESULT` never matched.

What changed (probe and runner only; the question, the cells, the paths, the counters and the pre-registered outcome table are unchanged):

- Data: DBpedia entities, OpenAI text-embedding-3-large truncated to 768 dimensions and renormalised, COSINE, `vector-quant-screen/data/dbpedia-openai3-768-100000` (`PINS`, `path` line). All 100,000 base rows are loaded (the earlier 50,000 default is gone), streamed from `base.npy` into the database; `id` is the base row number. Truth is `gt.npy` as shipped: exact float64 top-10 over all 100,000 rows, so it is only valid for N = 100,000 and a 50k prefix is not offered. The truth step and its 8 GFLOP are gone. Queries come from `q.npy` (1,000 held-out rows): warm-up rows 800 to 999, measured rows 0 to 799, cycled if NQ exceeds 800. The default NQ is 800 (every measured query distinct), so the page cache sees no repeat of a query within the measured loop; recall@10 is on the first 200 measured queries against `gt.npy` rows 0 to 199.
- Parse: the probe prints a blank line before every `RESULT` line, and `run.sh` extracts `RESULT ...` from anywhere on a log line (`grep -o`), keeps the extracted lines in `$OUT/results.txt`, and requires 54 `RESULT arm=` lines and 54 stamp lines.
- Guard: `run.sh` exits 3 and prints `RECALL-LOW` when NONE's recall@10 on `api-search` is below 0.90 at any cache size or search-cache setting (and when it does not see exactly those 6 lines). The probe also fails (exit 4) on a data shape mismatch, a truth id out of range, or a database row count different from the base row count.
- Memory and heap: -Xmx5g in a 7 GB container (was -Xmx3g in 4 GB), because the corpus is twice the size and the three builds and the default search cache (auto-sized from the vector count, up to 25% of the heap) must not be decided by an out-of-memory.

The first run's log stays at `~/build-scratch/page-reads-bounded-73-20261030/run.log` until the v2 run overwrites it; its numbers are not reported.

## Question

#73 found that with an unbounded page cache INT8's saving (page cache 44 MiB against 230 MiB for NONE after 2000 queries, 50k x 768-d) exists only for consumers that never read result records, because SQL `vectorNeighbors` loads every neighbour record (ArcadeData/arcadedb#10973). Open question (2): with a small page cache, the setting a memory-bound user would set, how many pages does one query read, NONE vs INT8 vs BINARY, through the Java API and through SQL? If INT8 or BINARY read far fewer pages through the Java API but not through SQL, that is the engine cost worth a timed study. If all read the same, there is no default to change.

## Counters and settings (read from the engine source at 313f23e234)

- `PageManager.INSTANCE.getStats()` returns `PPageManagerStats`. `cacheMiss` (bumped in `PageManager.getCachedPage` when `readCache.get(pageId)` is null, then `loadPage` reads the page from disk) is the page-reads-from-disk count; `cacheHits` is an access answered by the cache; `pagesRead` (`totalPagesRead`, bumped in `loadPage`) is the physical load count and is printed as a cross-check (`pages_loaded_per_query`). The vector readers (`ContiguousPageReader`, `ArcadePageVectorValues`) go through `PageManager.getImmutablePage`, so graph and quantized pages are counted too.
- Page cache: `GlobalConfiguration.MAX_PAGE_RAM` (`arcadedb.maxPageRAM`, MB, scope DATABASE). `PageManager.startup()` reads it on the first database open, so the probe sets it before opening and then checks `getStats().maxRAM` equals the requested size; a mismatch exits 4 (SETTING-NOT-IN-FORCE). The eviction is throttled (`checkForPageDisposal`), so the cache can overshoot for a moment; `cache_ram_after_MiB` shows where it ended.
- Confound, measured on purpose: the per-index search cache (`arcadedb.vectorIndex.searchCacheSize`, 0 = auto-sized from the vector count, heap, survives across queries) can answer the beam-search hops without any page access. Every cell runs twice: `search_cache=default` (what a user gets) and `search_cache=off` (-1, so the walk has to read pages). A cell with zero counted accesses prints `zero_access=true`.
- The arm is verified from the opened index (`idx.getMetadata().quantizationType` must equal the arm label, else exit 4).

## Design

- Data (v2): 100,000 DBpedia/OpenAI-3 768-d unit vectors, COSINE (see the amendment), one bucket, type `Doc` (`id` INTEGER = base row, `title`, `score`, inline `embedding`), LSM_VECTOR COSINE, only `quantization` varied: NONE, INT8, BINARY. Built once per arm in an untimed prep JVM, graph built before close, reopened for every cell.
- Cells: 3 arms x page cache 16, 64, 256 MiB x search cache default, off x 3 paths = 54 cells, each in a fresh JVM (JDK 25, docker, 7 GB, -Xmx5g). 200 warm-up queries (q rows 800 to 999, the same path as the cell), then 800 measured queries (q rows 0 to 799, k = 10, efSearch 100); counters read before and after the measured loop, reported per query.
- Paths: `api-search` = `findNeighborsFromVector`, RIDs only; `api-read` = the same, then load each of the k records and read id/title/score; `sql-rid` = `SELECT @rid AS r FROM (SELECT expand(vectorNeighbors(...)))`.
- Recall: `gt.npy` rows 0 to 199 (exact top-10 over all 100,000 rows) for the first 200 measured queries, compared with each cell's result ids after the counters were read (resolving RIDs to ids reads records and must not count). `recall10` is printed on every line, so a page saving is never reported without it.
- Output: `RESULT arm=<q> cache_mib=<n> path=<p> reads_per_query=<x> hits_per_query=<y> recall10=<r> search_cache=<..> ...`, one `RESULT stamp` line per cell (engine version string, JVM version), `STAMP` lines from `run.sh` (jars dir, BUILD-INFO commit, date, data dir with sha256 and meta.json). Exit nonzero on any failed step, wrong row, missing counter, setting not in force, SQL cell with no page access, a cell count other than 54, or NONE recall@10 below 0.90 (`RECALL-LOW`).

## Pre-registered outcomes (before any run)

Ratio = `reads_per_query` of the arm divided by NONE's, same cache size, search cache and path. The deciding cells are 16 MiB, `api-search`, and both search-cache settings; "recall ok" means `recall10` within 0.02 of NONE's.

| Result | Decision |
|---|---|
| INT8 or BINARY ratio <= 0.5 at 16 MiB through `api-search`, recall ok | worth a timed study (ab.py, mini) and a docs note for memory-bound users, for that arm only |
| same, but recall10 drops by more than 0.02 | report as a recall cost; no docs note and no timed study without the recall column next to it |
| `api-search` ratio <= 0.5 and `sql-rid` ratio >= 0.9 | the engine cost is the SQL path loading records: add the numbers to ArcadeData/arcadedb#10973 (one comment, no new issue) |
| `api-search` and `sql-rid` ratios both <= 0.5 | the saving holds under a small cache through SQL too; docs note covers both |
| all ratios between 0.9 and 1.1 at every cache size | close step (2), no default change |
| ratio 0.5 to 0.9 | not decisive; no claim. Report it and top up the deciding cell with 3 more fresh JVMs before anything else |
| a ratio above 1.1 (INT8 or BINARY read more pages than NONE) | report as a finding for upstream with the cell lines; no default change |
| NONE `api-search` shows `zero_access=true` at `search_cache=default` | the default search cache hides the walk's page reads; decide on the `off` rows and say so; the heap the default cache needs becomes part of the memory comparison |
| any cell exits 4 or the count is not 54 | the run is void, not a result |

A ratio from one JVM per cell is a count, not a time, but eviction timing makes it vary slightly; the 0.5 to 0.9 band triggers the top-up for that reason.

## Cost estimate

Extrapolated from the void v1 run (50k x 768, 2000 queries per cell, 38 min wall including three builds and the truth step), not measured at 100k. Builds: roughly twice the rows, so 3 builds at about 6 to 12 min each (20 to 35 min). Cells: 54, each JVM start plus graph load (about twice v1) plus 200 + 800 + 200 queries (v1 ran 200 + 2000 + 200), roughly 15 to 30 s each (15 to 27 min). Estimate about 50 min, 1.5 h upper bound. Memory: container capped at 7 GB, heap -Xmx5g. Heap use at the first run was not recorded (a gap: no peak RSS was kept), so the heap is raised by margin, not by measurement: the 100k corpus is 307 MB fp32 (streamed from a mapped file during the build, never held as an array), the page cache is at most 256 MiB, the default search cache is auto-sized from the vector count (about 307 MB for NONE) with a cap of 25% of the heap, and the build graph and the LSM page buffers scale with N. The page cache and the search cache (default) are the only knobs this probe varies on purpose; the heap limit is not one of them and must not cut either. Disk: three databases, about 3 GB in `~/build-scratch/page-reads-bounded-73-20261030`, removed after a clean run. Cores 4,5 by default (`CPUS` env overrides; the queue line uses 14,15). Untimed: no ab.py, no timed lock, the numbers are counts.

## Run

`bash run.sh $BUILD_SCRATCH/jars-313f23e234/arcadedb-lib [NQ] [DATA_DIR]` (defaults 800 and the 100k DBpedia directory). Log: `$OUT/run.log`; extracted lines: `$OUT/results.txt`; stdout carries the `RESULT` lines.

**Amendment 2026-10-31 00:55 KST (written before any valid run; v1 is void, v2 has not run):** both JVM steps get `-XX:+UseCompactObjectHeaders`, the laptop practice on JDK 25 (the queue audit listed this study as flag drift). The study is HELD: its pins (engine 313f23e234) went stale with upstream #11006 (vector graph reader and flat search cache) and #11002 (page varint reads), the code it counts; it is re-pinned to the main that carries the follow-up of the #11003 capacity finding, then run. The question, cells, counters and outcome table are unchanged.
