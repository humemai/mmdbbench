# SUMMARY: perf-ts-ts1000-20261008 (l4 per-host hourly and high-usage at ts1000)

Laptop, 2026-10-08, timed runs on P cores 0-3, JDK 25 bundled in the wheels, never mini. Corpus: the full ts1000 file (25,920,000 points, 1,000 hosts), streamed into both ArcadeDB shapes (DOCUMENT with the lane's UNIQUE (host, ts) index, 689 s; TIMESERIES, 1 HOURS compaction, default shards, 16 s, settled to 0 mutable samples). Heap 5g (-Xms=-Xmx). Queries are the lane's texts (q_groupby = per-host hourly, q_high = high-usage). Driver and raw rounds: driver/, data/, ab-verdicts.txt. Wheel A = official 26.10.1; wheel B = bindings of main 9b3e245 over the SAME 26.10.1 engine jar (sha256 e2e98691a6c3), so A/B isolates PR #286. Newest-main engine jars: CI run 37741950826, BUILD-INFO commit af4ce03048c4 (upstream main 2026-10-08 00:48Z).

## 1. Harness
- Embedded arms (doc and native) issue `db.query("sql", ...).to_list()` and read nothing else. Served arms POST with `limit=-1` and `r.json()`. DuckDB `fetchall()`, SQLite `fetchall()`, Mongo `list(cursor)`. DECISIONS #170 (amended) says large results use typed `to_arrow` against DuckDB `to_arrow_table()` at the 26.11.1 re-measure; HEAD l4_tsbs.py still uses `to_list()` everywhere, as designed (not mid-pass).
- Rows returned at ts1000: q_groupby 12,000 (1,000 hosts x 12 hours), q_high 393,793 (3 columns). The cells flagged in the triage are the doc SERVED arm (HTTP JSON, unaffected by the Python bindings); the embedded arms are where `to_list()` matters.

## 2. Engine vs read (medians of the interleaved rounds, ms; wall, CPU in brackets; answers identical across to_list, to_arrow, to_json_list: same digests, both arms, both wheels)
| arm, query | rows | engine part | read, 26.10.1 to_list | read, main to_list | read, to_arrow | read, to_json_list |
|---|---|---|---|---|---|---|
| native, q_groupby | 12,000 | ~3,050 | 143 | 13.5 | 5.6 | 12 |
| doc, q_groupby | 12,000 | ~1,700 | 114 | 10 | 2.6 | 11.7 |
| native, q_high | 393,793 | ~220 query() + streaming scan | 5,602 (wall total 5,925) | 1,593 (1,839) | 1,096-1,229 (1,492) | ~1,530 |
| doc, q_high | 393,793 | ~1,400 (a count(*) over the same filter: 1,483) | 3,966 (3,968) | 1,460 (1,461) | 1,366 (1,369) | 1,620 |
Engine part for q_high is not separable from the read (rows stream while read); the `count(*)` over the same subquery is the engine lower bound: 1.5 s on the doc arm, 1.54 s on native. CPU (all JVM threads): doc q_high to_list 7,849 vs 4,684; native 6,941 vs 2,762; groupby about 4,100-4,600 native, 6,600 doc.

- Per-host hourly is ENGINE: 3.0 to 3.1 s native, 1.7 s doc, read under 5 percent of it on every path and wheel. Not a harness read effect.
- High-usage: the old bindings' `to_list()` added about 2.5 s (doc) and 4.0 s (native) over the scan; with PR #286 the same call is within 1.07x (doc) to 1.2x (native) of `to_arrow`. The rest, 1.4 to 1.5 s, is the engine scan.

## 3. ab.py verdicts (A = official 26.10.1 bindings, B = main bindings; tool run with --noise; ratio B/A)
- doc q_high to_list wall: 0.366 [0.362, 0.377], B better by 62 to 64 percent (13 clean pairs); CPU 0.596 [0.589, 0.619], B better by 38 to 41 percent.
- native q_high to_list wall: 0.304 [0.285, 0.321], B better by 68 to 71 percent (7 clean pairs); CPU 0.381 [0.369, 0.431], B better by 57 to 63 percent.
- to_arrow: no detectable difference on doc (wall 1.003 [0.955, 1.013], CPU 0.988 [0.964, 1.007]); native wall 0.995 [0.987, 1.044] no difference, native CPU 1.039 [1.003, 1.066] B worse by 0 to 7 percent (immaterial, not chased).
- q_groupby, all paths, both arms: NO VERDICT. The laptop throttled during the 25 to 50 s runs and the tool dropped all but 1 to 4 pairs ("too few clean pairs"). Descriptive medians only (wall within 3 percent of each other apart from the to_list read, which is 143 vs 13.5 ms of 3 s). Not claimed.
- Caveat: the first, full-length native run (res-native.raw.try1-hot.jsonl) ran hot (throttle counts 3 to 29) and gave no clean pairs; kept for the descriptive medians only. Rounds in the 07:45Z-08:20Z call window: none were timed (the first timed run started after 08:20Z).

## 4. Why per-host hourly is slow on the native type (engine)
`SELECT ts.timeBucket('1h', ts) AS h, avg(uu) ... GROUP BY h` is `AGGREGATE FROM TIMESERIES` (1 ms at ts1000). Adding `host` to the SELECT and GROUP BY (`GROUP BY host, h`) falls to `FETCH FROM TIMESERIES` + `FILTER ITEMS` + generic `CALCULATE AGGREGATE PROJECTIONS`: `SelectExecutionPlanner.tryTimeSeriesAggregationPushDown` requires exactly one GROUP BY item and function-call projections only. JFR (4 cores, 8 runs, groupby.jfr): top frames HashMap.getNode/putVal/put, BasicCommandContext.getVariable, LocalDate.ofEpochDay, Type.convertOrNull, StringLatin1.toLowerCase; top com.arcadedb stacks FunctionCall.execute (per-row function lookup via SQLQueryEngine.getFunction), FilterStep (re-evaluates the pushed-down time range per row), ResultInternal.setProperty, AggregateProjectionCalculationStep; sealed-block decode (DeltaOfDeltaCodec BitReader) is about 10 percent. Sealed vs mutable: the type was settled to 0 mutable samples, so the mutable bucket is not a factor here.
Repro (java, 200 series x 4,320 samples, median of 7): main af4ce03048c4 JDK 25 + CompactObjectHeaders 0.46 ms vs 694.36 ms; main JDK 21 0.46 vs 700.78 ms; 26.10.1 JDK 25 0.98 vs 838.93 ms. Same plan shape on all. Upstream #9488 (late-append read failure) not hit: no appends after compaction.
No duplicate found upstream (searches listed in the draft).

## 5. Conclusions
- Harness: yes, a real part for the EMBEDDED q_high cells at 26.10.1 (old `to_list()` +2.5 s doc, +4.0 s native), and it is already fixed by PR #286 (now within 1.07 to 1.2x of `to_arrow`). It does not explain per-host hourly (engine) nor the served doc arm (HTTP; not measured here, its engine part alone is 1.4 to 1.7 s). Lane change: at the 26.11.1 re-measure follow #170: `to_arrow` headline for q_high (and q_groupby, 12k rows) against DuckDB `to_arrow_table()`, `to_list()` as the labelled sensitivity row; same care for every engine, consistent with PROTOCOL.md (each engine on its documented best path). Do not change mid-pass. The doc arm has no ts-only index (only UNIQUE (host, ts)), so q_high is a 25.9M-document scan; that is the lane's declared schema, a disclosure rather than a tuning.
- Engine: per-host hourly on the native type (3 s, 2.6x+ of the comparator median) is the missing GROUP BY tag push-down: draft-issue-ts-groupby-tag.md. q_high on both types is a row-at-a-time scan (1.4 to 1.5 s for 4.3M candidate rows), not drafted.
- Not done: served (HTTP) arms were not run; JFR was on the 26.10.1 engine with main bindings, the issue repro on both engines. Newest-main jars are upstream af4ce03 via fork CI, not a fresh dispatch.
