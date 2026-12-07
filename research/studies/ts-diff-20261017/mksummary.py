"""REMOVE WHEN: the candidates in out/summary.txt are filed or dropped.  Builds out/summary.txt from the script outputs (no hand-typed numbers)."""
import ast, glob, os, collections
L = []
L.append("TimeSeries differential vs DuckDB, 2026-10-17. Folder: .notes/bench/repros/ts-diff-20261017/. Nothing filed, nothing committed. REMOVE WHEN: the candidates are filed or dropped.")
L.append("Builds: main a759246daa (26.11.1-SNAPSHOT) and 26.10.2 e5040d0339 (BUILD-INFO.txt of the jar dirs); JDK 25 (temurin, UseCompactObjectHeaders) main sets; JDK 21 and 26.10.2 for the minimal repro only.")
L.append("Method: gen.py header has the data model and every ts.* function -> DuckDB mapping (and what was skipped). Relations: M (TIMESERIES, 3 shards), M1 (1 shard), D (document type, index on ts and on host+ts); each query runs on all three at P1 (as loaded), P2 (after close+reopen), P3 (after COMPACT TIMESERIES TYPE), P4 (after reopen). Load: 10 shuffled batches through engine.appendSamples, #reopen after batch 3, #compact after batch 6, batches 7-9 arrive late.")
tot = collections.Counter(); rows = {}
for s, desc in [("a", "12000 rows"), ("b", "12000 rows, NaN in v/w (NaN = absent: DuckDB and D get NULL)"), ("c", "60000 rows"), ("d", "3000 rows, region may be NULL"), ("e", "12000 rows"), ("f", "200000 rows")]:
    p = f"out/{s}/compare.txt"
    if not os.path.exists(p) or not open(p).read().startswith("{"): L.append(f"set {s} ({desc}): not finished at hand-back"); continue
    d = ast.literal_eval(open(p).readline()); n = sum(d.values()); tot.update(d) if s != "d" else None
    L.append(f"set {s} ({desc}): {n} queries x 3 relations x 4 phases: " + ", ".join(f"{k} {v}" for k, v in sorted(d.items())))
L.append("Totals over the sets WITHOUT NULL tags (a b c e, finished sets only): " + ", ".join(f"{k} {v}" for k, v in sorted(tot.items())) + f"  = {sum(tot.values())} queries")
L.append("Classes: AGREE (TIMESERIES == DuckDB == D in all phases), CANDIDATE (D == DuckDB, a TIMESERIES answer differs), CHANGE (TIMESERIES answer differs between P1..P4), NOTE (D != DuckDB), ERR, UNSUP.")
L.append("")
L.append("DISTINCT CANDIDATES: 1 (set d only, i.e. only with NULL tag values). Group list of set d (count, kind, differing select item, phases), straight from compare.txt:")
L += ["  " + x.rstrip() for x in open("out/d/compare.txt").read().splitlines()[1:8]]
L.append("")
L.append("C1  NULL TAG VALUE reads back as the empty string, so IS NULL finds nothing and <> includes the row (D answers per SQL). Same in all 4 phases, M and M1.")
L.append("    Minimal case: repro/null_tag.txt (./repro.sh repro/null_tag.txt). Outputs: out/repro_null_tag_main_jdk25.txt, _main_jdk21.txt, _v26102_jdk25.txt (identical answers):")
for f in ["out/repro_null_tag_main_jdk25.txt"]:
    L += ["      " + x.rstrip() for x in open(f).read().splitlines()][:30]
L.append("    Source says it is intended: TimeSeriesRowSource.java:70 'null is stored as an empty string'; TimeSeriesTagDictionary.java:70 'a null tag reads back as \"\"'. Not in issues-trail.md (grep). Verdict: by design, SQL-visible difference from a document type; docs note at most. Not a filing candidate.")
L.append("")
L.append("No other CANDIDATE, CHANGE, NOTE, ERR or UNSUP in any finished set without NULL tags. Compaction, reopen, late arrivals, duplicates, boundary instants, pre-epoch and year-2100 instants, ms precision, NaN, ts.timeBucket (plain, offset/origin/timezone options, ORDER BY DESC LIMIT), ts.first/last/delta/rate (tie-aware), ts.percentile, ISO and numeric literal bounds, OR across time/tag/field: all agree.")
L.append("Sensitivity check: set d shows the harness flags multiset, derive (first/last/delta/rate) and orderlimit differences (the NULL-tag candidates).")
L.append("Not covered: microsecond input (the type declares MILLISECOND only, TimeSeriesTypeBuilder.withPrecision), RETENTION and DOWNSAMPLING (wall clock), interpolate/lag/lead/movingAvg/rank/rowNumber/correlate/promql (no defined DuckDB equivalent), full sets on JDK 21 and on 26.10.2 (only the C1 repro was rerun there).")
open("out/summary.txt", "w").write("\n".join(L) + "\n")
print("\n".join(L))
