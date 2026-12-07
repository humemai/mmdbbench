import json, glob, os, collections, statistics
rows=[]
for wt in ("jvm","native"):
    for p in glob.glob(os.path.expanduser(f"~/fourarm-wt/{wt}/benchmarks/experiments/results/runs_page_*_2611.jsonl")):
        for l in open(p):
            l=l.strip()
            if not l.startswith("{"): continue
            try: r=json.loads(l)
            except Exception: continue
            r["_wt"]=wt; rows.append(r)
print("rows",len(rows))
emb=[r for r in rows if "arcadedb" in str(r.get("backend","")) and "embedded" in str(r.get("backend","")) and r.get("build_s") is not None]
print("embedded rows with build_s",len(emb))
g=collections.defaultdict(list)
for r in emb:
    g[(r["_wt"],r.get("lane"),r.get("workload"),r.get("scale"),r.get("backend"))].append(float(r["build_s"]))
tot={}
for k,v in sorted(g.items()):
    print(k, "n=%d"%len(v), "build_s median %.1f"%statistics.median(v))
    tot.setdefault(k[0],0.0); tot[k[0]]+=statistics.median(v)
print("sum of median build_s per chain (one rep each cell above), hours:", {k: round(v/3600,2) for k,v in tot.items()})
