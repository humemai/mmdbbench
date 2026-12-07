#!/usr/bin/env python3
"""Eden size and GC spacing per phase from a native Serial GC log (-XX:+PrintGC -XX:+VerboseGC). usage: eden_stats.py LOG JSON"""
import json, re, statistics as st, sys
txt = open(sys.argv[1], errors="replace").read(); ph = json.load(open(sys.argv[2]))["phases"]
PAUSE = re.compile(r"\[(\d+\.\d+)s\] GC\((\d+)\) Pause (Incremental|Full) GC \(.+?\) (\d+\.\d+)M->(\d+\.\d+)M (\d+\.\d+)ms")
SP = re.compile(r"\[(\d+\.\d+)s\] GC\((\d+)\)   (Eden|Survivor|Old): (\d+\.\d+)M->(\d+\.\d+)M")
sp = {}
for m in SP.finditer(txt): sp.setdefault(int(m.group(2)), {})[m.group(3)] = (float(m.group(4)), float(m.group(5)))
g = []
for m in PAUSE.finditer(txt):
    n = int(m.group(2)); d = sp.get(n, {})
    if m.group(3) == "Incremental" and len(d) == 3:
        g.append(dict(t=float(m.group(1)), ms=float(m.group(6)), eden=d["Eden"][0], sv=d["Survivor"][1], old=(d["Old"][0], d["Old"][1])))
order = [p for p in ["docs", "graph"] if p in ph]
print("| phase | young GCs | eden min / median / max MB | median ms between collections (log stamps) | median pause ms | young GC s | copied GB | copied per GC MB |")
print("|---|---|---|---|---|---|---|---|")
for i, p in enumerate(order):
    a = ph[p]["start_s"]; b = ph[order[i + 1]]["start_s"] if i + 1 < len(order) else 1e9
    y = [x for x in g if a <= x["t"] < b]
    if len(y) < 3: continue
    gaps = [(y[j]["t"] - y[j - 1]["t"]) * 1000 for j in range(1, len(y))]
    cp = [x["sv"] + max(0, x["old"][1] - x["old"][0]) for x in y]
    e = [x["eden"] for x in y]
    print(f"| {p} | {len(y)} | {min(e):.0f} / {st.median(e):.0f} / {max(e):.0f} | {st.median(gaps):.0f} | {st.median(x['ms'] for x in y):.1f} | {sum(x['ms'] for x in y)/1000:.1f} | {sum(cp)/1024:.2f} | {st.median(cp):.1f} |")
