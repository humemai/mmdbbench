#!/usr/bin/env python3
"""Writes post1-rerun-hours-20261110.tsv for make_post1_rerun_stages.py --hours, from two read-only notes (nothing typed):
  h_full  = the per-cell hours of one pass, section 4 of post1-paper-cell-scope-20261109.md (scheduling facts from the mini's STATUS file)
  h_build = the median build_s of the cell from native-vs-jvm-ingest-pass1-20261109.txt (pass-1 rows, n=1..4 per cell), in hours;
            a strict twin and the GAV-off twin take the relaxed / GAV-on cell's build_s; e2 has no build_s in that file, so h_build = h_full
            (an UPPER bound, labelled in the column 'basis'); overlays are skipped by the generator and priced 0.
All figures are ESTIMATES, not measurements. Usage: python3 post1-rerun-hours-20261110.py > post1-rerun-hours-20261110.tsv"""
import re, ast, sys, os
D = os.path.dirname(os.path.abspath(__file__))
note = open(os.path.join(D, "post1-paper-cell-scope-20261109.md"), encoding="utf-8").read()
sec = note.split("Embedded cell hours per pass:")[1].split("Each cell includes its own load")[0]
ARM = {"l2": "arcadedb_graph_embedded", "e2": "arcadedb_e2", "l1tpc": "arcadedb_embedded", "l3d": "arcadedb_dense_embedded"}
full = {}
for ln in sec.splitlines():
    m = re.match(r"\| ([a-z0-9]+)/([a-z0-9_]+)/([a-z0-9_]+)( strict| multipass| BENCH_GAV=0)? \| q[VN]\d+ \| ([\d.]+) \| q[VN]\d+ \| ([\d.]+) \|", ln)
    if not m:
        continue
    lane, scale, wl, tag, hj, hn = m.groups()
    cls = "strict" if tag == " strict" else "relaxed"
    arm = "nogav" if tag == " BENCH_GAV=0" else "-"
    kind = "overlay" if tag == " multipass" else "lane"
    # in the note the e2 and l3d rows are named lane/scale/workload; l2 and l1tpc the same
    full[(lane, wl, scale, ARM[lane], cls, arm, kind)] = {"jvm": float(hj), "native": float(hn)}
bs = {}
for ln in open(os.path.join(D, "native-vs-jvm-ingest-pass1-20261109.txt"), encoding="utf-8"):
    m = re.match(r"\('(\w+)', '(\w+)', '(\w+)', '(\w+)', '(\w+)'\) n=\d+ build_s median ([\d.]+)", ln)
    if m:
        chain, lane, wl, scale, be, v = m.groups()
        bs[(chain, lane, wl, scale)] = float(v)
print("# ESTIMATES for make_post1_rerun_stages.py --hours: hours per ONE repetition. h_full from the scope note section 4, h_build from the pass-1 build_s medians (basis column)")
print("\t".join(["chain", "lane", "workload", "scale", "backend", "class", "arm", "kind", "h_full", "h_build", "basis"]))
for k, v in sorted(full.items()):
    lane, wl, scale, be, cls, arm, kind = k
    for chain in ("jvm", "native"):
        if kind == "overlay":
            hb, basis = 0.0, "overlay, skipped"
        else:
            src = (chain, lane, "olap" if arm == "nogav" else wl, scale)
            if src in bs:
                hb, basis = bs[src] / 3600, "build_s median" + (" (olap, GAV-on)" if arm == "nogav" else "") + (" (relaxed twin)" if cls == "strict" else "")
            else:
                hb, basis = v[chain], "h_full upper bound (no build_s row)"
        print("\t".join([chain, lane, wl, scale, be, cls, arm, kind, f"{v[chain]:.4f}", f"{hb:.4f}", basis]))
