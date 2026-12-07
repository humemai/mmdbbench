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
emb=[r for r in rows if "arcadedb" in str(r.get("backend","")) and "embedded" in str(r.get("backend","")) and r.get("build_s") is not None]
g=collections.defaultdict(lambda: collections.defaultdict(list))
for r in emb:
    k=(r.get("lane"),r.get("workload"),r.get("scale"))
    for f in ("build_s","ingest_s","index_s"):
        if r.get(f) is not None: g[k+(r["_wt"],)][f].append(float(r[f]))
def med(v): return statistics.median(v) if v else None
print("cell | chain | n | build_s | ingest_s | index_s")
for k in sorted(g, key=str):
    d=g[k]
    print(k[:3], k[3], len(d["build_s"]), "build %.0f"%med(d["build_s"]), "ingest %s"%("%.0f"%med(d["ingest_s"]) if d["ingest_s"] else "-"), "index %s"%("%.0f"%med(d["index_s"]) if d["index_s"] else "-"))
