#!/usr/bin/env python3
"""Young-collection copy volume per phase from a HotSpot Serial GC log (-Xlog:gc,gc+age=trace,gc+heap=debug) plus the UPTIME_BEGIN/END lines of run.log.
copied = survivor-space bytes after the GC + (tenured after - tenured before) = bytes that lived through the collection. Prints Markdown. usage: jvm_copy.py OUTDIR"""
import re, statistics as st, sys, os
d = sys.argv[1]
txt = open(f"{d}/gc.log", errors="replace").read(); run = open(f"{d}/run.log", errors="replace").read()
ph = {}
for m in re.finditer(r"UPTIME_(BEGIN|END) (\w+) (\d+)", run): ph.setdefault(m.group(2), {})[m.group(1)] = int(m.group(3)) / 1000
gcs = {}
for m in re.finditer(r"\[(\d+\.\d+)s\]\[gc,heap\s*\] GC\((\d+)\) DefNew: (\d+)K\(\d+K\)->(\d+)K\(\d+K\) Eden: (\d+)K\(\d+K\)->\d+K\(\d+K\) From: (\d+)K\(\d+K\)->(\d+)K", txt):
    gcs[int(m.group(2))] = dict(t=float(m.group(1)), eden=int(m.group(5)) / 1024, sv_b=int(m.group(6)) / 1024, sv_a=int(m.group(7)) / 1024)
for m in re.finditer(r"GC\((\d+)\) Tenured: (\d+)K\(\d+K\)->(\d+)K", txt):
    n = int(m.group(1))
    if n in gcs: gcs[n]["old_b"], gcs[n]["old_a"] = int(m.group(2)) / 1024, int(m.group(3)) / 1024
for m in re.finditer(r"GC\((\d+)\) Pause Young \((.+?)\) .*? (\d+\.\d+)ms", txt):
    n = int(m.group(1))
    if n in gcs: gcs[n]["ms"] = float(m.group(3)); gcs[n]["cause"] = m.group(2)
ages = {}
for m in re.finditer(r"GC\((\d+)\) - age +(\d+): +(\d+) bytes", txt): ages.setdefault(int(m.group(1)), {})[int(m.group(2))] = int(m.group(3))
for n, a in ages.items():
    if n in gcs: gcs[n]["ages"] = a
G = [g for g in gcs.values() if "ms" in g and "old_a" in g and g["cause"].startswith("Allocation")]
print("| phase | young GCs | eden cleared median MB | survivor-after median MB | copied total GB | promoted total GB | copied/GC median MB | copied / eden-cleared | young ms total | age-1 median MB | age>=2 median MB |")
print("|---|---|---|---|---|---|---|---|---|---|---|")
for p in ["docs", "graph"]:
    if p not in ph or "END" not in ph[p]: continue
    y = [g for g in G if ph[p]["BEGIN"] <= g["t"] <= ph[p]["END"] + 0.0]
    if not y: print(f"| {p} | 0 |"); continue
    cp = [g["sv_a"] + max(0, g["old_a"] - g["old_b"]) for g in y]; pr = [max(0, g["old_a"] - g["old_b"]) for g in y]
    a1 = [g.get("ages", {}).get(1, 0) / 2**20 for g in y]; a2 = [sum(v for k, v in g.get("ages", {}).items() if k >= 2) / 2**20 for g in y]
    print(f"| {p} | {len(y)} | {st.median(g['eden'] for g in y):.0f} | {st.median(g['sv_a'] for g in y):.1f} | {sum(cp)/1024:.2f} | {sum(pr)/1024:.2f} | {st.median(cp):.1f} | {sum(cp)/max(1e-9,sum(g['eden'] for g in y)):.2f} | {sum(g['ms'] for g in y):.0f} | {st.median(a1):.1f} | {st.median(a2):.1f} |")
