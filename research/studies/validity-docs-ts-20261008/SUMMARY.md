# Validity hunt, documents and time series, newest main (2026-10-08)

Question: after about 30 engine fixes merged this week, do the lanes' published statements still answer right on the newest main, against DuckDB as the oracle?

## Result

- Wrong answers: none, on either build, either JDK.
- One real defect, main only (a regression from this week's #9421): a plain time series aggregate read fails with `TimeSeriesWalkCoarsenedException` when the engine's own merge of small blocks replaces a sealed block mid-read. Draft: `issue-draft-read-after-merge.md`. Bisected with CI jars: `e0ac1e253a` clean, `d0b8c6e0d0` (#9421 merge) fails, 26.10.1 clean.
- Everything else that differed is a known category (see below) or a defect of this hunt's harness (fixed, rerun clean).

## Builds, machine

- main `af4ce03048c4a352fd5e6b7de24f8e8075883bd0` (newest main at the start, merge of #9474; CI run 37719490437, BUILD-INFO names this commit; another session had already built exactly this commit, so no new run was started) and official 26.10.1 `d36b4ca3ae4c170abc73598e0dffa2bb58e06621`.
- Docker `eclipse-temurin:25-jdk` (`-XX:+UseCompactObjectHeaders`, 25.0.4) and `eclipse-temurin:21-jdk` (21.0.12); `--cpuset-cpus 10-11 -m 4g`, `-Xms2g -Xmx2g`, `--user $(id -u):$(id -g)`; one job at a time; mini untouched; no foreign container or image touched.
- Harness: the 20261006 round's (`scripts/`, `src/Hunt.java`), `hunt_lib.py` changed to run Java in docker. Batch: `scripts/batch_main.sh`, log `logs/batch_main.log`, per-run findings `out/*.findings.txt`, totals `logs/tally.txt`.

## What ran (each run on both builds, same data and ops)

JDK 25: documents LineItem (tpch, nulls, edge, skew; 4 seeds each at 50,000 rows with 1, 3, 7, 11 buckets; plus 2 seeds at 300,000 rows tpch, 11 buckets; about 757 statements each: Q1 with `l_tax`, Q6, top parts, ship mode, by month and about 90 more shapes, across no index, `l_shipdate` index, after DML, reopen, served over HTTP), OLTP (new-order, payment, crud; neg, seq, sparse keys; 3 seeds each), index and parameter-type lookups (6 seeds plus 3 reruns), model-based churn (4 seeds), time series native `TIMESERIES` (regular, edge, nulls, ooo, hot, dups, skew, irregular; 3 seeds each; plus 2 regular on the `Object[]` path; settled, reopened, late arrivals, served), time series document arm (2), merge of small blocks (3), SORTED index build (2), DECIMAL and double special values (1 each).
JDK 21: one seed of documents (4 flavors), OLTP (2), index, churn, time series (8 kinds), merge.
Totals (`logs/tally.txt`): 178 runs, 571,348 statement comparisons, 470 differences, per build about 285,000 comparisons (233,095 on JDK 25 and 53,439 on JDK 21 for main).

## Differences, all classified

| difference | builds | verdict |
|---|---|---|
| `HAVING` is a parse error | both | known (category 7 of the 20261006 round), not a wrong answer |
| `sum()` of no rows is Integer 0, oracle NULL | both | known (category 1; #9351 filed) |
| HTTP prints the 2^53-1 ms timestamp as `+287396-10-12 ...` text, oracle the number | both | known (category 5) |
| `idx` served lookups with `{"$int": n}`-style parameters returned 0 rows (225 on main, 3 on 26.10.1) | harness | HARNESS: `Hunt.java` posted the typed-parameter wrapper as a JSON object over HTTP; a one-entry map parameter is not a number. Fixed (`unwrapWire`), reruns of the three failing seeds (929, 931, 1001) agree 4,275 of 4,275 on both builds. Side observation, not filed: a one-entry map as a parameter equals the scalar on a scan and on 26.10.1 but not through the UNIQUE and UNIQUE_HASH index lookup on main; not valid client input |
| `TimeSeriesWalkCoarsenedException` on a read right after late appends (2 of 6 `Object[]`-path runs, main only) | main only | REAL, see below |

## Candidate 1 (drafted): read fails while the engine merges small blocks

- Repro `src/TsReadAfterLate.java` (run with `run-repro.sh`), draft `issue-draft-read-after-merge.md` (repro byte-identical to the file, checked), results `out/TsReadAfterLate-runs.txt`.
- main af4ce03048: 5 of 704 reads fail on JDK 25 and on JDK 21 (one per round); 26.10.1: 0 of 744 (25) and 0 of 704 (21); `e0ac1e253a`: 0 of 742; `d0b8c6e0d0`: 5 of 700.
- Cause as read from PR #9421's own text: the lazy `iterateRange` raises the exception for any block replaced mid-read; the repro uses no downsample, so the replacement is the maintenance merge of small blocks, which keeps every row.
- Duplicate search (open and closed, `gh search issues --repo ArcadeData/arcadedb`): `TimeSeriesWalkCoarsenedException`, "replaced by a downsample", "merge small blocks", "iterateQuery ... in flight", "streaming iterateQuery regression". Only #9420 (closed, the issue #9421 fixes) and #8166 (closed, the downsample case) are near; none covers the merge case. Pre-#9421 parent `f20eb036b3` was not built; the bracket is `e0ac1e253a` .. `d0b8c6e0d0`.

## Not covered

Real scale (tpch1 and up), concurrency with several clients, HA, the bindings stack (`lane_stack_diff.py` not rerun), the `crash_scn` and `stress_scn` families, 600,572-row SF0.1 file.
