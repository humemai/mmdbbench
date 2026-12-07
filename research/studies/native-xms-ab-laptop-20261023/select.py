#!/usr/bin/env python3
"""REMOVE WHEN: the native-xms-ab-laptop study (README in this folder) is finished.
select.py STAGE_A_DIR: read stage-a/arms.tsv and the stage A outputs, write STAGE_A_DIR/table.md (one row per arm) and STAGE_A_DIR/candidates.txt (the stage B arms B and C: `B<TAB>isolate args<TAB>label`).
SELECTION RULE (written into the README before any stage A run; do not change after):
  default arm = d80 (no isolate args). best = the lowest large-workload GC time (gc_s of large) over all NATIVE arms.
  An arm is a CANDIDATE when it sets -Xms (xms_mb > 0, native only) [2026-10-23, before any stage A run: or -Xmn (xmn_mb > 0), the added young-generation arms] and
    (1) its large-workload gc_s <= 1.20 x best;
    (2) for each of cold, oltp, sql, graph (the small workloads): peak RSS <= 1.25 x the default arm's peak RSS of that workload;
    (3) for each of the five workloads: RSS after open (rss_open_*_mib) <= the default arm's + 64 MiB.
  Rank: smallest -Xms first (ties: lower large gc_s) [-Xmn arms: key = max(-Xms, -Xmn), the memory fixed up front; criteria unchanged]. Stage B carries the default arm A plus the top 2 candidates (B, C). Fewer than 2 candidates: fewer arms; none: candidates.txt holds the line `NONE`."""
import json, os, re, sys
d = sys.argv[1]; WLS = ["cold", "oltp", "sql", "graph", "large"]; SMALL = WLS[:4]
arms = []
for i, l in enumerate(open(os.path.join(d, "arms.tsv")).read().splitlines()):
    if i == 0: continue
    p = l.split("\t") + ["0"] * 6; arms.append(dict(name=p[0], be=p[1], xms=int(p[2]), mx=p[3], args=p[4], xmn=int(p[5] or 0)))
    arms[-1]["key"] = max(arms[-1]["xms"], arms[-1]["xmn"])
def load(a, wl):
    f = os.path.join(d, f"{a['name']}.{wl}.txt")
    if not os.path.exists(f): return None
    t = open(f, errors="replace").read(); r = {m.group(1): float(m.group(2)) for m in re.finditer(r"^RESULT (\w+) (\S+) ", t, re.M)}
    g = re.search(r"^GCSUM (\{.*\})", t, re.M)
    if not g or not re.search(r"^CHECK ok " + wl, t, re.M): return None
    return {"r": r, "gc": json.loads(g.group(1))}
for a in arms: a["w"] = {wl: load(a, wl) for wl in WLS}; a["complete"] = all(a["w"][wl] for wl in WLS)
ref = next((a for a in arms if a["name"] == "d80"), None)
def rss(a, wl, kind):
    r = a["w"][wl]["r"]; return r.get(f"peak_rss_{wl}_mib") if kind == "peak" else r.get(f"rss_open_{wl}_mib")
nat = [a for a in arms if a["be"] == "native" and a["complete"]]
best = min((a["w"]["large"]["gc"]["gc_s"] for a in nat), default=None)
for a in nat:
    a["why"] = []
    if a["key"] <= 0 or ref is None or not ref["complete"] or best is None: a["cand"] = False; a["why"].append("not an -Xms/-Xmn arm" if a["key"] <= 0 else "no default/best"); continue
    g = a["w"]["large"]["gc"]["gc_s"]
    if g > 1.2 * best: a["why"].append(f"gc {g:.1f}s > 1.2 x best {best:.1f}s")
    for wl in SMALL:
        if rss(a, wl, "peak") > 1.25 * rss(ref, wl, "peak"): a["why"].append(f"{wl} peak RSS {rss(a, wl, 'peak'):.0f} > 1.25 x {rss(ref, wl, 'peak'):.0f}")
    for wl in WLS:
        if rss(a, wl, "open") > rss(ref, wl, "open") + 64: a["why"].append(f"{wl} open RSS {rss(a, wl, 'open'):.0f} > default + 64 ({rss(ref, wl, 'open'):.0f})")
    a["cand"] = not a["why"]
cands = sorted([a for a in nat if a.get("cand")], key=lambda a: (a["key"], a["w"]["large"]["gc"]["gc_s"]))[:2]
f = lambda v, n=1: "-" if v is None else f"{v:.{n}f}"
rows = ["| arm | backend | max | -Xms MB | -Xmn MB | large docs s | large graph s | large young GCs | copied GB | GC s | GC share | eden max MB | large peak RSS MB | large end RSS MB | small peak RSS MB (cold/oltp/sql/graph) | open RSS MB (cold/oltp/sql/graph/large) | candidate |", "|" + "---|" * 17]
for a in arms:
    if not a["complete"]: rows.append(f"| {a['name']} | {a['be']} | {a['mx']} | {a['xms']} | {a['xmn']} | incomplete | | | | | | | | | | | |"); continue
    L = a["w"]["large"]; g = L["gc"]; r = L["r"]
    tag = "default" if a is ref else ("**yes**" if a in cands else ("no: " + "; ".join(a.get("why", [])) if a["be"] == "native" else "JVM (reference)"))
    rows.append(f"| {a['name']} | {a['be']} | {a['mx']} | {a['xms']} | {a['xmn']} | {f(r.get('large_docs_ms', 0) / 1000)} | {f(r.get('large_graph_ms', 0) / 1000)} | {g['young_gcs']} | {f(None if g['copied_mb'] is None else g['copied_mb'] / 1024, 2)} | {f(g['gc_s'])} | {f(100 * g['gc_share'])}% | {f(g['eden_max_mb'], 0)} | {f(r.get('peak_rss_large_mib'), 0)} | {f(r.get('rss_end_large_mib'), 0)} | "
                + "/".join(f(rss(a, wl, "peak"), 0) for wl in SMALL) + " | " + "/".join(f(rss(a, wl, "open"), 0) for wl in WLS) + f" | {tag} |")
sm = ["", "Small workloads, young GCs and GC share per arm (cold/oltp/sql/graph):", "", "| arm | young GCs | GC share % |", "|---|---|---|"]
for a in arms:
    if a["complete"]: sm.append(f"| {a['name']} | " + "/".join(str(a['w'][wl]['gc']['young_gcs']) for wl in SMALL) + " | " + "/".join(f(100 * (a['w'][wl]['gc']['gc_share'] or 0)) for wl in SMALL) + " |")
open(os.path.join(d, "table.md"), "w").write("\n".join(rows + sm) + f"\n\nbest large GC time over native arms: {f(best)} s; default arm d80. Candidates for stage B: " + (", ".join(a["name"] for a in cands) or "none") + "\n")
with open(os.path.join(d, "candidates.txt"), "w") as o:
    if not cands: o.write("NONE\n")
    for lab, a in zip("BC", cands): o.write(f"{lab}\t{a['args']}\t{a['name']}\n")
print(open(os.path.join(d, "table.md")).read())
