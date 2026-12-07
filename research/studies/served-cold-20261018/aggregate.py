#!/usr/bin/env python3
"""Aggregate runs/*.jsonl into tables (markdown on stdout). Usage: aggregate.py <runs-dir>"""
import sys, json, glob, statistics as st, os
d = sys.argv[1]
def ms(x): return x * 1000
def stat(v):
    v = sorted(v);
    return f"med {st.median(v):.0f} (min {v[0]:.0f}, max {v[-1]:.0f}, n={len(v)})"
rows = {}
for f in sorted(glob.glob(d + "/*.jsonl")):
    label = os.path.basename(f)[:-6]
    rows[label] = [json.loads(l) for l in open(f)]
    rows[label] = [r for r in rows[label] if "error" not in r]
print("## Client-side timings (ms, laptop, cores 12-15)\n")
print("| cell | first request | 2nd | 3rd | later (q4,q5 med) | first/later ratio |\n|---|---|---|---|---|---|")
for label, rs in rows.items():
    if not rs or rs[0].get("jfr") or label.endswith("pg"): continue
    firstk = [r["reqs"][0][1]["total"] * 1000 for r in rs]
    if label.endswith("-s") or label.startswith(("rel-s", "snap-s")):
        pass
    q1 = [next(v for k, v in r["reqs"] if k == "q1")["total"] * 1000 for r in rs]
    later = [(next(v for k, v in r["reqs"] if k == "q4")["total"] + next(v for k, v in r["reqs"] if k == "q5")["total"]) * 500 for r in rs]
    r2 = [r["reqs"][1][1]["total"] * 1000 for r in rs]; r3 = [r["reqs"][2][1]["total"] * 1000 for r in rs]
    ratio = [a / b for a, b in zip(q1, later)]
    print(f"| {label} | first={stat(firstk)} ; first SQL query (q1)={stat(q1)} | {stat(r2)} | {stat(r3)} | {stat(later)} | {stat(ratio)} |")
print("\n## PostgreSQL wire (ms)\n")
for label, rs in rows.items():
    if not label.endswith("pg") or not rs: continue
    print(f"- {label}: connect+auth {stat([r['reqs'][0][1]['connect_auth']*1000 for r in rs])}; first query {stat([r['reqs'][0][1]['query']*1000 for r in rs])}; 2nd query {stat([r['reqs'][1][1]['query']*1000 for r in rs])}; first HTTP query after pg {stat([r['reqs'][2][1]['total']*1000 for r in rs])}")
print("\n## Classes loaded (class+load log), first SQL query window\n")
print("| cell | classes loaded at server ready (before 1st request) | of which Truffle/GraalVM | classes loaded during first SQL query | by group (median count) | gap-attributed ms by group (median) |\n|---|---|---|---|---|---|")
for label, rs in rows.items():
    if not rs or rs[0].get("jfr") or label.endswith("pg"): continue
    key = "query_window" if label.split("-")[-1] in ("s", "w") else "first_window"
    ws = [r[key] for r in rs]
    gs = sorted({g for w in ws for g in w["cnt"]})
    gm = {g: st.median([w["cnt"].get(g, 0) for w in ws]) for g in gs}
    ga = sorted({g for w in ws for g in w["gap_ms"]})
    gt = {g: st.median([w["gap_ms"].get(g, 0) for w in ws]) for g in ga}
    tot = sum(gt.values())
    print(f"| {label} | {stat([r['classes_before'] for r in rs])} | {stat([r['poly_before'] for r in rs])} | {stat([w['n'] for w in ws])} | "
          + ", ".join(f"{g}={v:.0f}" for g, v in sorted(gm.items(), key=lambda x: -x[1])) + " | "
          + ", ".join(f"{g}={v:.0f} ({100*v/tot:.0f}%)" for g, v in sorted(gt.items(), key=lambda x: -x[1])) + " |")
print("\n## First HTTP request of any kind (mode s: GET /api/v1/server first), classes and ms\n")
for label, rs in rows.items():
    if label.split("-")[-1] not in ("s", "w") or not rs: continue
    ws = [r["first_window"] for r in rs]
    print(f"- {label}: first request (s: GET /api/v1/server, w: select 1) {stat([r['reqs'][0][1]['total']*1000 for r in rs])}; classes {stat([w['n'] for w in ws])}; gap-attributed ms by group (median) "
          + ", ".join(f"{g}={st.median([w['gap_ms'].get(g,0) for w in ws]):.0f}" for g in sorted({g for w in ws for g in w['gap_ms']})))
