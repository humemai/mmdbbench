#!/usr/bin/env python3
"""Before/after GC table for the docs and graph phases of native-t1 and native-t8 (UNTIMED laptop probe: directions only).
before = ../native-scale-20261022/out (release-preview image), after = ./out (native-alloc image). Same gc_summary.py parser, same phase windows."""
import json, os, sys
H = os.path.dirname(os.path.abspath(__file__)); S = os.path.join(H, "..", "native-scale-20261022"); sys.path.insert(0, S)
from gc_summary import summarize
rows = []
for tag in ("native-t1", "native-t8"):
    for label, d in (("before", os.path.join(S, "out")), ("after", os.path.join(H, "out"))):
        j, g = os.path.join(d, tag + ".json"), os.path.join(d, tag + ".gc.log")
        if not (os.path.exists(j) and os.path.exists(g)): continue
        r = json.loads(open(j).read()); s = summarize(g, r["phases"])
        for ph in ("docs", "graph"):
            p = r["phases"][ph]; x = s[ph]
            rows.append((tag, ph, label, p["wall_s"], x["n"], x["total_s"], x["max_ms"], x["p99_ms"], x["full_n"], x["full_max_ms"], round(100 * x["total_s"] / p["wall_s"], 1)))
print("| run | phase | | wall s | pauses | pause total s | max ms | p99 ms | full GCs | max full ms | pause % of wall |")
print("|---|---|---|---|---|---|---|---|---|---|---|")
for r in rows: print("| " + " | ".join(str(c) for c in r) + " |")
