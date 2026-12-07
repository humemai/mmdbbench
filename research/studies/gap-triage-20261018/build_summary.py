# REMOVE WHEN: the 26.10.1 pass-1 rows are landed in runs.jsonl and the gap triage is redone from the landed rows (about Oct 20-23).
"""Writes SUMMARY.md from cells.json (triage.py) and classes.json (the hand-written classification: text only, no numbers).
Every number in SUMMARY.md is computed here from the rows. Run: uv run --no-project python build_summary.py ROWS.jsonl
"""
import collections
import json
import os
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
cells = json.load(open(os.path.join(HERE, "cells.json")))
classes = json.load(open(os.path.join(HERE, "classes.json")))
rows = [json.loads(l) for l in open(sys.argv[1])]


def short(b):
    return b.replace("arcadedb_", "").replace("graph_", "").replace("dense_", "").replace("sparse_", "")


def key(c):
    return (c["lane"], c["scale"], c["workload"], c["metric"])


def klass(c):
    """classes.json: list of {lane, workload, metric (substring or *), arm_contains (optional), code, text}; first match wins."""
    for k in classes["rules"]:
        if k.get("lane") and k["lane"] != c["lane"]:
            continue
        if k.get("workload") and k["workload"] != c["workload"]:
            continue
        if k.get("scale") and c["scale"] not in k["scale"]:
            continue
        if k.get("metric") and not any(m in c["metric"] for m in k["metric"]):
            continue
        if k.get("arm") and not any(m in c["arm"] for m in k["arm"]):
            continue
        return k
    return {"code": "d", "text": "no rule matched", "id": "none", "title": "unclassified"}


tops = sorted((c for c in cells if c["top"]), key=lambda c: -c["r_med"])
by_id = collections.OrderedDict()
for c in tops:
    k = klass(c)
    by_id.setdefault(k["id"], dict(rule=k, cells=[]))["cells"].append(c)

out = []
w = out.append
n_cells = len(cells)
lanes = collections.Counter(c["lane"] for c in cells)
n_pub = sum(1 for c in cells if not c["arm"].endswith("_nogav"))
w("# Gap triage 2026-10-13: ArcadeDB 26.10.1 against the other engines of the SAME rows file\n")
w("READ-ONLY analysis of a scratch copy of mini's `runs_page_d36b4ca3a.jsonl` (the new instrument: ArcadeDB 26.10.1 official and every comparator on the same protocol, reps 1 to 3). Nothing was run on mini. The October comparator rows of the 2026-10-10 triage are not used: they were measured under the older protocol. Every number below is written by `build_summary.py` from `triage.py`'s output; the class and evidence texts are in `classes.json` and carry no measured numbers.\n")
w("## Method\n")
w("1. Rows: rc 0, instrument 2026-10, reps 1 to 3, the latest row per lane, scale, workload, backend, rep and durability class. The graph lane's BENCH_GAV=0 rows are their own arm (`_nogav`, the ablation; the arm with the view is the published one). `postgres_tuned` and the no-compact sparse arm are off-page and dropped.")
w("2. Cell: lane, scale, workload, durability class, column. Write columns are compared strict with strict and relaxed with relaxed; every other column in the relaxed class only. The graph lane also matches `knows_direction`. The column list is the 2026-10-10 triage's (`export_web.OCT_TABLE_METRICS`), plus the warm second-pass columns of the graph and TPC lanes.")
w("3. A comparator needs 3 reps to count. Ratios are oriented so that above 1 ArcadeDB is worse: latency and time are ArcadeDB over the comparator, rate columns the comparator over ArcadeDB. Medians over reps on both sides. Each ArcadeDB arm (embedded, server, precision, nogav) is its own row and is ranked among the comparators only.")
w("4. TOP GAP: ratio against the MEDIAN comparator at least 1.5 and a rank in the bottom third (rank above N minus floor(N/3), N = comparators + 1), ArcadeDB arm at 3 reps.")
w("5. Classes: (a) tracked or fixed on main af98f36528, (b) harness or configuration cause, (c) category difference, (d) unexplained. A (d) is reproduced in docker on the newest main jars (below).\n")
w("## At a glance\n")
tot_top = len(tops)
pub_top = [c for c in tops if not c["arm"].endswith("_nogav")]
meta = json.load(open(os.path.join(HERE, "meta.json")))
w("- Rows kept: %d of %d in the file. Arm-cells compared: %d (%s). Of them %d are the published arms (not the nogav ablation)." % (
    meta["rows_kept"], meta["rows_in_file"], n_cells, ", ".join("%s %d" % (k, v) for k, v in sorted(lanes.items())), n_pub))
w("- Top gaps: %d arm-cells, %d of them on the published arms, in %d families." % (tot_top, len(pub_top), len(by_id)))
code_counts = collections.Counter(klass(c)["code"] for c in tops)
w("- By class (arm-cells): " + ", ".join("%s %d" % (k, v) for k, v in sorted(code_counts.items())) + ".")
nocmp = collections.Counter()
for r in rows:
    if r["backend"].startswith("arcadedb") and r["lane"] in ("l3s", "l4", "e4"):
        nocmp[r["lane"]] += 1
w("- No comparator row yet (tier 2 still running on mini), so no cell: " + ", ".join("%s %d ArcadeDB rows" % (k, v) for k, v in sorted(nocmp.items())) + ".")
heads = [c for c in cells if c["headline"] and not c["arm"].endswith("_nogav") and c["cls"] == "relaxed"]
hb = sorted(heads, key=lambda c: -c["r_med"])[:8]
w("- Headline columns of the published arms, worst vs median first: " + "; ".join(
    "%s %s %s %s: %.2fx (rank %d of %d)" % (c["lane"], c["scale"], c["workload"][:4], short(c["arm"]), c["r_med"], c["rank"], c["N"]) for c in hb) + ".\n")

w("## Top gaps by family\n")
w("Columns: ArcadeDB median over reps, ratio against the best comparator, against the best comparator of the same topology, against the median comparator, and rank.\n")
for fid, g in by_id.items():
    k = g["rule"]
    w("### %s: %s\n" % (k["code"], k["title"]))
    w(k["text"] + "\n")
    w("| lane scale workload class | column | arm | ArcadeDB median | best comparator | vs best | vs peer topology | vs median | rank | cmp censored reps |")
    w("|---|---|---|---|---|---|---|---|---|---|")
    for c in g["cells"]:
        w("| %s %s %s %s | %s | %s | %.4g | %s | %.2f | %s | %.2f | %d of %d | %d |" % (
            c["lane"], c["scale"], c["workload"], c["cls"], c["metric"], short(c["arm"]), c["arc"], c["best"], c["r_best"],
            "%.2f" % c["r_peer"] if c["r_peer"] is not None else "-", c["r_med"], c["rank"], c["N"], c["cmp_cens"]))
    w("")

# ---- evidence tables computed from the rows ----
def med_rows(lane, scale, workload, field, cls="relaxed"):
    d = collections.defaultdict(list)
    for r in rows:
        if r.get("rc") == 0 and (r["lane"], r["scale"], r["workload"]) == (lane, scale, workload) and (r.get("durability_class") or "relaxed") == cls \
                and r.get(field) is not None and not (r.get("gav") is False):
            d[r["backend"]].append(float(r[field]))
    return {b: statistics.median(v) for b, v in d.items()}

w("## Evidence tables (computed from the rows)\n")
w("### Cross-model build: the index timer is not the same thing on every engine (family e2 index s)\n")
w("| engine | ingest s | index s | ingest+index s |\n|---|---|---|---|")
a, b, t = (med_rows("e2", "e2_500k", "hybrid", f) for f in ("ingest_s", "index_s", "build_s"))
for e in sorted(t, key=lambda x: t[x]):
    w("| %s | %.4g | %.4g | %.4g |" % (e, a.get(e, float("nan")), b.get(e, float("nan")), t[e]))
w("")
w("### Dense 1M build, embedded against served (family dense ingest)\n")
w("| arm | ingest s | index s | ingest+index s |\n|---|---|---|---|")
a, b, t = (med_rows("l3d", "small", "search", f) for f in ("ingest_s", "index_s", "build_s"))
for e in sorted(t, key=lambda x: t[x]):
    w("| %s | %.4g | %.4g | %.4g |" % (e, a.get(e, float("nan")), b.get(e, float("nan")), t[e]))
w("")
w("### Documents ingest at tpch10, embedded against served (family tpch ingest)\n")
w("| arm | ingest documents/s | ingest total s |\n|---|---|---|")
rr = collections.defaultdict(list)
for r in rows:
    if r.get("rc") == 0 and (r["lane"], r["scale"], r["workload"]) == ("l1tpc", "tpch10", "oltp") and (r.get("durability_class") or "relaxed") == "relaxed":
        n = (r.get("n_lineitem") or 0) + (r.get("n_part") or 0)
        if n and r.get("build_s"):
            rr[r["backend"]].append((n / r["build_s"], r["build_s"]))
for e, v in sorted(rr.items(), key=lambda kv: -statistics.median([x[0] for x in kv[1]])):
    w("| %s | %.4g | %.4g |" % (e, statistics.median([x[0] for x in v]), statistics.median([x[1] for x in v])))
w("")
for name in ("extra_tables.md", "extra_tables2.md"):
    extra = os.path.join(HERE, name)
    if os.path.exists(extra):
        w(open(extra).read())
fj = os.path.join(HERE, "findings.json")
if os.path.exists(fj):
    w("## Findings\n")
    for f in json.load(open(fj)):
        w("- %s" % f)
    w("")
w("## Not done\n")
w("- Dense, sparse and time series tier 2 comparators were not in the file yet (sparse and time series have none): redo this triage after qP16, with the same `triage.py` on a fresh copy of the rows file.")
w("- The warm filtered 3-hop read (family d above) was profiled again but has no located fix; the cold first statement was characterised, not reduced; served-arm gaps (HTTP against Bolt or in-process) are class c and were not hunted.")
w("- Lifecycle and restart rows (qP27) are not in the file.")
w("- The n=3 medians carry no rank test: a ratio near 1.5 is a place to look, not a finding.\n")
w("## Files\n")
w("`triage.py` (cells.tsv, cells.json, gaps.tsv), `classes.json`, `build_summary.py`, `hunt/` (Java repro, driver, A/B rounds and verdicts), `findings/` (drafts and filed bodies).\n")
open(os.path.join(HERE, "SUMMARY.md"), "w").write("\n".join(out))
print("SUMMARY.md written: %d lines" % len(out))
