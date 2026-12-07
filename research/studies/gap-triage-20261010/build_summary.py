"""Assemble SUMMARY.md from the files triage.py wrote. Prose is typed here; every number in the tables is
read from cells.tsv, gaps_evidence.tsv, family_table.md, gaps_table.md, failures.tsv, closed_since_dev_pin.tsv.
Run after triage.py:  cd /tmp && uv run --no-project python <this file>"""
import collections
import csv
import os

HERE = os.path.dirname(os.path.abspath(__file__))
rd = lambda n: open(os.path.join(HERE, n)).read()
rows = list(csv.DictReader(open(os.path.join(HERE, "cells.tsv")), delimiter="\t"))
ev = list(csv.DictReader(open(os.path.join(HERE, "gaps_evidence.tsv")), delimiter="\t"))
f = lambda x: float(x) if x else None
big = [r for r in rows if f(r["ratio_vs_best"]) > 2]
code_of = {(e["lane"], e["scale"], e["workload"], e["class"], e["column"]): e["code"] for e in ev}
by_code = collections.Counter()
for r in big:
    by_code[code_of[(r["lane"], r["scale"], r["workload"], r["class"], r["metric"])]] += 1
groups_by_code = collections.Counter(e["code"] for e in ev)
n_med = sum(1 for r in big if f(r["ratio_vs_median"]) >= 2)
by_src = collections.Counter(r["latest_src"] for r in rows)
by_lane = collections.Counter(r["lane"] for r in big)
lane_all = collections.Counter(r["lane"] for r in rows)
heads = [r for r in big if r["headline"] == "1"]
out = []
w = out.append
w("# Gap triage 2026-10-10: ArcadeDB against the best comparator, per comparable cell\n")
w("READ-ONLY analysis of `benchmarks/experiments/results/runs.jsonl` plus a labelled overlay (see caveat 1). Nothing was run, nothing was filed, no GitHub issue or PR was commented on, mini was not touched. Script: `triage.py` (run `cd /tmp && uv run --no-project python triage.py`), then `build_summary.py` for this file. Every ratio and count below is computed by those scripts from the rows; prose names issues, PRs and decisions.\n")
w("## Method\n")
w("""1. Row selection is the repo's own `make_paper_tables.load_canonical()` (October instrument, rc 0, serial cpuset 0-11, reps 1 to 5, latest row per lane/scale/workload/backend/rep/durability class, corpus and recall guards), called once per ArcadeDB pin; its output files are switched off. Off-page arms (`postgres_tuned`, `arcadedb_sparse_embedded_nocompact`) are dropped.
2. Columns are `export_web.OCT_TABLE_METRICS` (copied with a line reference, because `export_web` needs numpy to import); the first column of each lane and workload is its headline, marked (H). Rate columns are oriented so that every ratio above 1 means ArcadeDB is worse.
3. A cell is (lane, scale, workload, durability class, column). Write columns (`export_web.DURABILITY_WRITES`) are compared relaxed with relaxed and strict with strict; every other column in the relaxed class only.
4. Each ArcadeDB arm (embedded, server, fp32, int8) is its own row, as on the page, compared with every comparator; median over reps on both sides; best comparator = lowest (or highest) median among comparators with at least 3 reps.
5. Extra columns that keep the ratio honest: best comparator of the same topology (embedded or client-server), best comparator at recall within 0.05 of ArcadeDB's (search latency only), ratio against the median comparator and rank, and the same ratio at the October dev pin (417314c18), which is the like-for-like cross-engine comparison because comparators were measured in the same campaign.
6. Graph cells only compare rows that asked the same KNOWS question (`knows_direction`), so the re-pin's undirected text is never set against October's directed text. Index timers under 50 ms (an engine that builds no index) and zero build timers are dropped.
7. ArcadeDB source per cell: official 26.10.1 (`d36b4ca3a`) if present, else the October dev pin; the source is shown (new = runs.jsonl at d36b, ove = overlay, old = dev pin). Rows of the two pins are never pooled.
8. Failures are read from the raw log and the overlay (rc other than 0, error text, OOM) and set against comparator rows of the same cell.
9. Classification: (a) tracked upstream, (b) probably fixed on main after the pin, (c) explained by configuration, category or a declared decision, (d) unexplained. Evidence is per family in the table below and per group in `gaps_evidence.tsv`.
10. Upstream state was read with `gh issue view`, `gh issue list --search` and `gh pr list --state merged` (read-only); notes were searched with grep.
""")
w("## Caveats that decide how far to trust a ratio\n")
w("""1. **Where the 26.10.1 rows are.** `runs.jsonl` holds official d36b4ca3a ArcadeDB rows only for the graph lane (l2 oltp sf1 and sf10, l2 olap sf1full), 3 reps. The tier-1 rows for documents, dense, sparse, time series and cross-model (also 3 reps, mini) exist in a scratch copy of the landed rows (`runs_page_d36b4ca3a.jsonl`, 2026-10-08) and are used here as a labelled overlay (src = ove); they have not been merged into `runs.jsonl` yet (landing waits for later stages). The lifecycle lane and the sf1full/tpch10 cells are the October dev pin only.
2. **Comparator protocol is older than the 26.10.1 rows.** Only the graph comparators were re-run at the re-pin (8 backends with clean rows, 3 reps, undirected text; DuckPGQ failed and keeps its October directed rows, which the direction match excludes). For every other lane the comparators are October-campaign rows, while the 26.10.1 ArcadeDB rows carry the re-pin protocol: `oltp_warmup` (untimed warm-up before OLTP timing), `tpch_q1` (full Q1 against the comparators' partial Q1), `columnar_insert`, `sparse_result`, `arcadedb_add_hierarchy`. The column `protocol_stamp_mismatch` in `cells.tsv` lists them per cell. A ratio at src = ove therefore mixes an engine change with a protocol change; the dev-pin ratio (`old_ratio`) does not.
3. **n.** ArcadeDB 26.10.1 cells are 3 reps (graph, overlay); dev-pin and comparator cells are 5 (graph comparators at 26.10.1 era: 3). No cell is a single rep. The 2x line is not drawn around n=3 noise: the ratios that matter are 3x and above, and the repro ideas ask for more reps.
4. **Hardware and caps.** Every row in every cell is from mini, cpuset 0-11. The effective container cap (server container cap for served arms) is equal between ArcadeDB and the best comparator in every >2x cell (checked in `cells.tsv`, columns `arc_mem_cap` and `best_mem_cap`); ArcadeDB heap differs from comparator memory settings by design.
5. **Recall.** The best latency in the sparse lane is pgvector at recall far below ArcadeDB's; the recall-matched column is the fair one there.
6. **The best comparator is often a category.** In-process C libraries (SQLite, DuckDB, Chroma, sqlite-vec) win most cells; vs-median and rank are in every row.
""")
w("## Results at a glance\n")
w("- Arm-cells compared: %d (%s). ArcadeDB is more than 2x behind the best comparator in %d of them, in %d column groups (a group is one column at one scale and class; an arm counts when its own ratio exceeds 2)." % (len(rows), ", ".join("%s %d" % (k, v) for k, v in sorted(lane_all.items())), len(big), len(ev)))
w("- By class (arm-cells; groups in brackets): " + ", ".join("%s %d (%d)" % (k, by_code[k], groups_by_code[k]) for k in sorted(by_code)) + ". Only %d of the %d arm-cells are also at least 2x behind the MEDIAN comparator." % (n_med, len(big)))
w("- Source of the ArcadeDB number: " + ", ".join("%s %d" % (k, v) for k, v in sorted(by_src.items())) + " arm-cells (new = official 26.10.1 in runs.jsonl, overlay = official 26.10.1 tier-1 scratch rows, old = October dev pin).")
w("- Headline columns more than 2x behind (%d arm-cells): see rows marked (H) in the appendix; they are OLAP queries (class b), OLTP vs in-process SQLite (class c), cold dense p50 (class c), sparse p50 (a+b+c), newest-reading vs SQLite (class c) and the lifecycle open-and-close of an empty database (class c).\n" % len(heads))
w("## Where ArcadeDB failed and a comparator did not\n")
w("Raw failures of ArcadeDB rows, October instrument (`failures.tsv`):\n")
w("| source | lane scale workload | arm | rc / oom | class | what | verdict |\n|---|---|---|---|---|---|---|")
for r in csv.DictReader(open(os.path.join(HERE, "failures.tsv")), delimiter="\t"):
    verdict = {
        ("l1tpc", "tpch10"): "(b)/(c): 'Query heap budget exceeded' on both arms at 26.10.1 = #9402 (closed), fixed by #9415 (merged 2026-10-07, after the pin); declared not comparable (DECISIONS #175, #272). Comparators completed (DuckDB, PostgreSQL, SQLite, MongoDB, ArangoDB).",
        ("l4", "ts1000"): "(c) ours: the embedded document arm OOM-killed at its 32 GB cap during the load on the 26.10.1 wheel (insert_many path in our bindings; WORKLIST 2026-10-08, declared on /next by PR #296). Dev pin ran 5 of 5. Comparators completed.",
        ("l2", "sf10"): "no gap: rehearsal rep 1 (broken pipe during the batch load); runs.jsonl holds 3 clean official reps for the same cell.",
        ("l2", "sf1full"): "no gap: dev-pin timeout, superseded by clean official reps; no comparator has sf1full rows.",
    }[(r["lane"], r["scale"])]
    w("| %s | %s %s %s | %s | %s / %s | %s | %s | %s |" % (r["source"], r["lane"], r["scale"], r["workload"], r["backend"], r["rc"], r["oom"], r["class"], r["tail_of_error"][-70:].replace("|", "/"), verdict))
w("\nNo cell was found where ArcadeDB timed out or failed and a comparator completed, other than these two (tpch10 documents analytics, both arms; ts1000 embedded document time series).\n")
w("## Cells where one arm was above 2x at the dev pin and no arm is at 26.10.1\n")
w("| lane scale workload class column | arms: dev-pin ratio, latest ratio |\n|---|---|")
for l in open(os.path.join(HERE, "closed_since_dev_pin.tsv")):
    p = l.rstrip("\n").split("\t")
    w("| %s | %s |" % (" ".join(p[:5]), p[5]))
w("\n(Some arms moved the other way and stay under 2: the e2 strict transaction embedded arm went from 0.20 to 1.22. The dev-pin ratio of the graph cells is against the directed text, the latest against the undirected one; they differ in the comparator rows too.)\n")
w("## Families of >2x cells, with evidence\n")
w("Class codes: a tracked upstream, b probably fixed on main after the pin, c explained by configuration/category/decision, d unexplained (c+d? = explained in part, with a residual I could not explain; the cold-first-query and strict-commit families carry class c with a residual, see candidates 2 to 4). Ratio columns are the worst arm per group.\n")
w(rd("family_table.md"))
wd = {l.split("\t")[0]: [float(x) for x in l.split("\t")[1:6]] for l in list(open(os.path.join(HERE, "warm_dense.tsv")))[1:]}
best_emb = min(wd[k][4] for k in ("chroma", "duckvss", "lancedb"))
best_srv = min(wd[k][4] for k in ("qdrant", "milvus", "pgvector", "qdrant_int8", "milvus_int8"))
parts = []
for k in ("fp32", "int8", "arcsrv", "arcsrv_int8"):
    ref = best_emb if k in ("fp32", "int8") else best_srv
    parts.append("%s cold %.3g -> warm %.3g ms (%.2fx the best same-topology comparator, %.3g ms)" % (k, wd[k][0], wd[k][4], wd[k][4] / ref, ref))
w("\nDense warm-up check (`warm_dense.tsv`, dev-pin multipass rows, deep10m, median p50 of the 5th pass; embedded comparators Chroma, DuckDB-VSS, LanceDB; client-server comparators Qdrant, Milvus, pgvector): " + "; ".join(parts) + ". So the dense cold-p50 gaps above are mostly a cold/warm effect (first timed pass on a freshly built graph); the warm gap is under 2x for every ArcadeDB arm against the best comparator of its own topology (against in-process Chroma the served arms stay at 2.7 to 2.9x). No 26.10.1 warm multipass rows exist yet.\n")
w("## Candidate new issues, ranked (everything else is a, b or c)\n")
w("""Honest statement first: after removing category differences, cells already tracked and cells fixed on main, no family remains that I can call an engine defect from these rows alone. Four things remain unexplained; two have a draft. A draft is a draft: none has been reproduced, and each says what would make it a finding.

1. **TimeSeries field-predicate scan (high-usage, DRAFT-issue-1.md).** `WHERE ts-window AND uu > 90` over a compacted native type costs per candidate sample about what SQLite's B-tree scan costs and 13 to 17 times DuckDB and QuestDB (served arm, both corpus sizes; ratios in the appendix and in `draft_tables.md`). Not tracked: searched `timeseries` + filter/predicate/scan/high in issues and PRs; the nearest are #8945 (push-down and WHERE agreement) and #9503 (GROUP BY tags), neither covers a field predicate. A hunt on the laptop already concluded the scan is row-at-a-time and did not draft it. Repro needed: Java, native type, 4.32M samples, four queries (count with predicate, select with predicate, count with the time range only, plain-array loop) plus DuckDB JDBC as reference and JFR on the first; the finding is the predicate query at several hundred ns per candidate against the range-only count at a small fraction of it. Caveat: the served numbers include HTTP and JSON for 393,793 rows.
2. **Served native TimeSeries, first query after a 25.9M load (DRAFT-issue-2.md).** Two of three official reps took 1,680 ms and one 70 ms; the dev pin took about 70 ms in 5 of 5; the two slow values differ by 0.6 ms, which smells like a fixed wait. n=3, and the 26.10.1 rows ran with a declared compaction interval and a compaction wait that the dev rows did not have, so it may be harness timing. Repro needed: 10 fresh JVMs per build, first `ORDER BY ts DESC LIMIT 1` after a bulk load and compaction, thread dump at 0.5 s; kill the idea if the mode does not appear. Cheaper first step: ask mini's tier-2 stage to repeat this cell (n=5), after the owner agrees; I did not touch mini.
3. **Strict commit latency, 3.2 to 4.0x PostgreSQL and SQLite (DRAFT-issue-3.md, weak).** Three other engines that append to a log (DuckDB, SurrealDB, ArangoDB) commit as slowly as ArcadeDB, MongoDB sits between, and the graph strict update puts ArcadeDB in the middle of its table, so this is mostly the disk; the one open question is whether a preallocated WAL file would remove the extra metadata sync. Repro needed first, without ArcadeDB: `fio --fdatasync=1` appended file vs preallocated file on mini's filesystem (run by the owner, not by me), then strace -T of a commit loop.
4. **First query after open is 33 to 175 ms on every JVM arm (no draft).** Cold first query: documents embedded, graph embedded and served, time series; Neo4j (also JVM) is the only comparator in the same range at graph. Declared as a column (DECISIONS #89), cause not investigated (class loading, JIT, lazy initialization of the query engine or page loads?). Repro needed: Java, fresh JVM, open a database with one populated type, time query 1 vs query 2 vs query 20 with `-Xlog:class+load` count and JFR over the first query; if the first query is dominated by class loading it is a JVM floor (class c) and the lane should say so; if a lazy engine initialization shows up it is an upstream question. Ranked last because the like-for-like comparison does not exist.

Not candidates, with the reason: dense delete-from-index (harness, no id index; fix is DECISIONS #178), TPC-H and per-host hourly and sparse p99 (fixed or filed), graph undirected 3-hop (closed, per-path cost), served point/commit gaps (client path, #9165, #9483 fixed), ingest gaps (bulk-load category, #8660 fixed), lifecycle empty-database floor (JVM start), embedded OLTP vs SQLite (in-process category).
""")
w("## Follow-ups owed (not done here)\n")
w("""- Re-run `triage.py` after the tier-2 stage lands in `runs.jsonl`: documents, dense, sparse and time-series comparators will then be on the re-pin protocol and the `protocol_stamp_mismatch` column should empty out; classification (b) rows should then be re-measured on main.
- e4 and l2 olap (sf1full) have no comparator cells and are not in this table.
- Lifecycle has one comparator (SurrealDB embedded), dev pin only.

## Files

`triage.py` (method), `build_summary.py` (this file), `cells.tsv` / `cells.json` (every cell, all columns), `gaps_table.md` (all >2x groups), `gaps_evidence.tsv` (class and evidence per group), `family_table.md`, `failures.tsv`, `closed_since_dev_pin.tsv`, `warm_dense.tsv`, `draft_tables.md` (tables behind the drafts), `DRAFT-issue-1.md` to `DRAFT-issue-3.md`.

## Appendix: all column groups with an ArcadeDB arm more than 2x behind the best comparator

Columns: ratio vs best comparator per arm (src, n reps), best comparator (n), ratio vs the best comparator of the same topology, ratio vs the best comparator at matched recall, ratio vs the median comparator and ArcadeDB's rank, same ratio at the October dev pin, class.
""")
w(rd("gaps_table.md"))
open(os.path.join(HERE, "SUMMARY.md"), "w").write("\n".join(out) + "\n")
print("ok", len(big), len(ev))
