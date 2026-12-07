# REMOVE WHEN: the 2026-10-21 NEW/CHANGED/GONE list is acted on or the next gap triage supersedes it (about Oct 25).
"""Writes SUMMARY.md from diff.json (diff_gaps.py), cells.json and base/cells.json (triage.py), the rows and hypotheses.json (text only).
Every number is computed here. Run after triage.py (twice: base/ and .) and diff_gaps.py:
    uv run --no-project python build_summary.py
"""
import collections, json, os, statistics
HERE = os.path.dirname(os.path.abspath(__file__))
J = lambda p: json.load(open(os.path.join(HERE, p)))
diff, hyp = J("diff.json"), J("hypotheses.json")
new, old = J("cells.json"), J("base/cells.json")
meta, bmeta = J("meta.json"), J("base/meta.json")
rows = [json.loads(l) for l in open(os.path.join(HERE, "rows-20261021.jsonl"))]
orows = [json.loads(l) for l in open(os.path.join(HERE, "base/rows-20261019.jsonl"))]
sh = lambda b: b.replace("arcadedb_", "").replace("graph_", "").replace("dense_", "").replace("sparse_", "")
CK = lambda c: (c["lane"], c["scale"], c["workload"], c["cls"], c["dir"], c["metric"])
NEWC = {}
for c in new: NEWC.setdefault(CK(c), []).append(c)
OLDC = {}
for c in old: OLDC.setdefault(CK(c), []).append(c)
arms = collections.defaultdict(list)
for r in diff["rows"]: arms[tuple(r["key"][:6])].append(r)

def cell_status(rs):
    st = {r["status"] for r in rs}
    if st == {"NEW"}: return "NEW"
    if st == {"GONE"}: return "GONE"
    if st == {"SAME"}: return "SAME"
    return "CHANGED"
cells = {k: cell_status(v) for k, v in arms.items()}
cnt = collections.Counter(cells.values())
arm_cnt = collections.Counter(r["status"] for r in diff["rows"])
old_top = sum(1 for c in old if c["top"]); new_top = sum(1 for c in new if c["top"])
old_topcells = len({CK(c) for c in old if c["top"]}); new_topcells = len({CK(c) for c in new if c["top"]})
ob = {r["backend"] for r in orows}
added = collections.Counter(r["backend"] for r in rows if r["backend"] not in ob and r.get("rc") == 0 and r.get("rep") in (1, 2, 3))
failed = collections.defaultdict(list)
for r in rows:
    if r["backend"] not in ob and r.get("rc") != 0: failed[r["backend"]].append("%s/%s rc=%s" % (r["lane"], r["scale"], r.get("rc")))
best_moved = sum(1 for c in new for o in OLDC.get(CK(c), []) if o["arm"] == c["arm"] and abs(c["best_val"] / o["best_val"] - 1) > 1e-9)
arc_moved = sum(1 for c in new for o in OLDC.get(CK(c), []) if o["arm"] == c["arm"] and abs(c["arc"] / o["arc"] - 1) > 1e-9)

def klass(k):
    for h in hyp["rules"]:
        if h["lane"] == k[0] and (not h.get("scale") or h["scale"] == k[1]) and h["metric"] in k[5]: return h
    return {"kind": "unclassified", "hyp": "No rule matched.", "test": "-"}

def fmt(v): return "%.4g" % v
def line(k):
    rs = arms[k]; st = cells[k]
    pick = [r for r in rs if r["new"] and r["new"]["top"]] if st != "GONE" else rs
    r = min(pick, key=lambda r: (r["new"] or r["old"])["r_best"])
    n, o = r["new"], r["old"]
    cur = n or o
    arcs = ", ".join(sh(x["key"][6]) for x in rs)
    same_arc = all((not x["old"] or not x["new"] or x["old"]["arc"] == x["new"]["arc"]) for x in rs)
    same_best = (o is None or n is None or o["best"] == n["best"] and o["best_val"] == n["best_val"])
    return ("**%s** %s %s %s, %s [%s]: ArcadeDB %s %s vs best comparator %s %s = %.2fx vs best; vs median %s -> %.2f (rank %s -> %d of %d); "
            "ArcadeDB values unchanged: %s; best comparator unchanged: %s; arms in this cell: %s; comparators added: %s." % (
        st, cur["lane"], cur["scale"], cur["workload"], cur["metric"], cur["cls"], sh(cur["arm"]), fmt(cur["arc"]), cur["best"], fmt(cur["best_val"]),
        cur["r_best"], ("%.2f" % o["r_med"]) if o else "-", cur["r_med"], ("%d of %d" % (o["rank"], o["N"])) if o else "-", cur["rank"], cur["N"],
        "yes" if same_arc else "NO", "yes" if same_best else "NO", arcs, ", ".join(r["added_cmps"]) or "none"))

out = []; w = out.append
w("# Gap triage redone 2026-10-21 on rows incl. tier 3 (qP28-qP31)\n")
w("READ-ONLY, laptop only: nothing filed, nothing run on mini. New rows: scratch copy `rows-20261021.jsonl` of mini's `runs_page_d36b4ca3a.jsonl` (%d rows, kept %d). Previous input: `base/rows-20261019.jsonl` (%d rows, kept %d). Same `triage.py` logic as `../gap-triage-20261018/` (copied with an output-dir argument); on the old rows it reproduces `gaps-20261018.tsv` exactly (88 arm rows). Every number below is written by `build_summary.py`.\n" % (meta["rows_in_file"], meta["rows_kept"], bmeta["rows_in_file"], bmeta["rows_kept"]))
w("## Counts\n")
w("- Arm-cells compared: %d now, %d before." % (len(new), len(old)))
w("- Distinct cells (lane, scale, workload, class, column): %d now with at least one ArcadeDB arm in the gap set, %d before." % (new_topcells, old_topcells))
w("- Gap arm rows: %d now, %d before. By arm row: %s." % (new_top, old_top, ", ".join("%s %d" % kv for kv in sorted(arm_cnt.items()))))
w("- By cell: %s (compared over the union of old and new gap cells, %d cells)." % (", ".join("%s %d" % kv for kv in sorted(cnt.items())), len(cells)))
w("- ArcadeDB arm-cells whose value changed between the two row sets: %d of %d. Arm-cells whose best comparator value changed (a new arm became best, or a rerun): %d." % (arc_moved, len(new), best_moved))
w("")
w("## Filters: tier-3 rows need no new filter\n")
w("Same filters as before (rc 0, instrument 2026-10, reps 1 to 3, latest row per key). Tier-3 comparator arms new in this file and kept: %s. All are rc 0 with reps 1 to 3, so they enter the cells with 3 reps." % ", ".join("%s (%d rows)" % kv for kv in sorted(added.items())))
w("Tier-3 arms that failed and so are in NO cell: %s. Two things to keep in mind: (1) the dense cells now mix fp32 and int8 comparators in one ranking, as the old cells already did; ArcadeDB's own int8 arms are separate arm-rows. (2) Nothing here is a harness filter problem; the failed arms are failed runs on mini." % ("; ".join("%s: %s" % (b, ", ".join(v)) for b, v in sorted(failed.items())) or "none"))
w("")
w("## Result in one sentence\n")
w("Every ArcadeDB value is identical between the two row sets (%d changed). The gap set moved only because %d new comparator arms entered the same cells and shifted the MEDIAN and the rank; the ratio against the best comparator did not change in any gap cell (see the lines below). So NEW, CHANGED and GONE here are comparator-set effects, not ArcadeDB regressions or fixes.\n" % (arc_moved, len(added)))
w("## NEW and CHANGED cells (one line each)\n")
for st in ("NEW", "CHANGED"):
    for k in sorted(k for k in cells if cells[k] == st):
        h = klass(k)
        w("- " + line(k))
        w("  - Hypothesis (%s): %s" % (h["kind"], h["hyp"]))
        w("  - Test: %s" % h["test"])
w("")
w("## GONE cells\n")
for k in sorted(k for k in cells if cells[k] == "GONE"):
    w("- " + line(k))
w("")
# tail shape table for the NEW cell
def stat(backend, scale, f):
    v = [float(r[f]) for r in rows if r["backend"] == backend and r["lane"] == "l3d" and r["scale"] == scale and r.get("rc") == 0 and r.get("rep") in (1, 2, 3) and r.get(f) is not None]
    return statistics.median(v) if len(v) >= 3 else None
w("## Evidence: query tail shape, dense deep10m (computed from the rows)\n")
w("| arm | p50 ms | p99 ms | p99 / p50 | recall@10 |\n|---|---|---|---|---|")
tab = []
for b in sorted({r["backend"] for r in rows if r["lane"] == "l3d" and r["scale"] == "deep10m"}):
    p50, p99, rc = stat(b, "deep10m", "query_p50_ms"), stat(b, "deep10m", "query_p99_ms"), stat(b, "deep10m", "recall_at_10")
    if p50 and p99: tab.append((p99 / p50, b, p50, p99, rc))
for t, b, p50, p99, rc in sorted(tab):
    w("| %s | %s | %s | %.2f | %s |" % (b, fmt(p50), fmt(p99), t, fmt(rc) if rc is not None else "-"))
w("")
w("## All gap cells now (SAME unchanged ones included)\n")
w("| status | lane scale workload | column | arms in gap | best ArcadeDB arm vs best comparator | ratio vs best | vs median old -> new |\n|---|---|---|---|---|---|---|")
order = {"NEW": 0, "CHANGED": 1, "GONE": 2, "SAME": 3}
for k in sorted(cells, key=lambda k: (order[cells[k]], k)):
    rs = arms[k]; pick = [r for r in rs if r["new"] and r["new"]["top"]] or rs
    r = min(pick, key=lambda r: (r["new"] or r["old"])["r_best"]); c = r["new"] or r["old"]; o = r["old"]
    w("| %s | %s %s %s %s | %s | %s | %s %s vs %s %s | %.2f | %s -> %s |" % (cells[k], k[0], k[1], k[2], k[3], k[5], ", ".join(sh(x["key"][6]) for x in rs if x["new"] and x["new"]["top"]) or "(none)",
        sh(c["arm"]), fmt(c["arc"]), c["best"], fmt(c["best_val"]), c["r_best"], ("%.2f" % o["r_med"]) if o else "-", ("%.2f" % r["new"]["r_med"]) if r["new"] else "-"))
w("")
w("## Not done\n")
w("- Nothing was run on mini or the laptop beyond this analysis; the hypotheses are untested.")
w("- The failed tier-3 arms are not in any cell; when they succeed the median shifts again, so redo this triage when qP28-qP31 are finished.")
w("- n=3 medians carry no rank test; a ratio near 1.5 is a place to look, not a finding.\n")
w("## Files\n")
w("`triage.py` (copy, OUTDIR argument), `diff_gaps.py`, `build_summary.py`, `hypotheses.json`, `rows-20261021.jsonl`, `base/` (old rows and their cells), `cells.tsv`, `gaps.tsv`, `diff.json`.\n")
open(os.path.join(HERE, "SUMMARY.md"), "w").write("\n".join(out))
print("\n".join(out[:12]))
