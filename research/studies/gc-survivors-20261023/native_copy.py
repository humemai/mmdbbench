#!/usr/bin/env python3
"""Young-collection copy volume per phase from the native Serial GC logs of gc-split-native-20261023 (-XX:+PrintGC -XX:+VerboseGC).
Per young GC: copied = Survivor after + (Old after - Old before)  [bytes that live through the collection: kept in survivor space or promoted].
usage: native_copy.py LOG JSON"""
import json, re, statistics as st, sys
log, js = sys.argv[1], sys.argv[2]
txt = open(log, errors="replace").read()
ph = json.load(open(js))
PAUSE = re.compile(r"\[(\d+\.\d+)s\] GC\((\d+)\) Pause (Incremental|Full) GC \(.+?\) (\d+\.\d+)M->(\d+\.\d+)M (\d+\.\d+)ms")
SP = re.compile(r"\[(\d+\.\d+)s\] GC\((\d+)\)   (Eden|Survivor|Old): (\d+\.\d+)M->(\d+\.\d+)M")
sp = {}
for m in SP.finditer(txt): sp.setdefault(int(m.group(2)), {})[m.group(3)] = (float(m.group(4)), float(m.group(5)))
gcs = []
for m in PAUSE.finditer(txt):
    n = int(m.group(2)); d = sp.get(n, {})
    if m.group(3) != "Incremental" or len(d) < 3: continue
    gcs.append(dict(t=float(m.group(1)), ms=float(m.group(6)), eden=d["Eden"][0], sv_b=d["Survivor"][0], sv_a=d["Survivor"][1], old_b=d["Old"][0], old_a=d["Old"][1]))
names = [p for p in ["docs", "graph", "reads", "vec_load", "vec_build", "vec_search"] if p in ph["phases"]] if "phases" in ph else None
print("keys", list(ph)[:12], file=sys.stderr)
phases = ph["phases"] if "phases" in ph else {}
order = [p for p in ["docs", "graph", "reads", "vec_load", "vec_build", "vec_search"] if p in phases]
starts = [phases[p]["start_s"] for p in order]
res = {p: [] for p in order}
for g in gcs:
    i = 0
    for j, s in enumerate(starts):
        if g["t"] >= s: i = j
    res[order[i]].append(g)
print("| phase | young GCs | eden before median MB | survivor-after median MB | copied total GB | promoted total GB | copied per GC median MB | copied / eden-cleared | young ms total |")
print("|---|---|---|---|---|---|---|---|---|")
for p in order:
    y = res[p]
    if not y: continue
    cp = [g["sv_a"] + max(0, g["old_a"] - g["old_b"]) for g in y]; pr = [max(0, g["old_a"] - g["old_b"]) for g in y]
    print(f"| {p} | {len(y)} | {st.median(g['eden'] for g in y):.0f} | {st.median(g['sv_a'] for g in y):.1f} | {sum(cp)/1024:.2f} | {sum(pr)/1024:.2f} | {st.median(cp):.1f} | {sum(cp)/max(1e-9,sum(g['eden'] for g in y)):.2f} | {sum(g['ms'] for g in y):.0f} |")
