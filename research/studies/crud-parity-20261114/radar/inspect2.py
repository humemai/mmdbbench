import json, collections
base="/tmp/claude-1000/-home-tk-repos-humemai/abf075fb-1ac0-4818-b275-508b780acf16/scratchpad/"
files=["mini/livres/runs_page_e85469273_2611.jsonl","agent-reps/fresh/runs_fourarm-wt_jvm.jsonl","agent-reps/fresh/runs_fourarm-wt_native.jsonl","cell-paths/rows/post2_jvm.jsonl","cell-paths/rows/post2_native.jsonl"]
rows=[]
for f in files:
    for l in open(base+f):
        if l.strip():
            r=json.loads(l); r["_f"]=f.split("/")[-1]; rows.append(r)
g=collections.defaultdict(list)
for r in rows: g[(r.get("lane"),r.get("workload"))].append(r)
for k,v in sorted(g.items(),key=str):
    c=collections.Counter()
    for r in v:
        if r.get("rc")==0:
            for f,x in r.items():
                if isinstance(x,(int,float)) and not isinstance(x,bool): c[f]+=1
    print(k,len(v),[ (f,n) for f,n in c.most_common() if (f.endswith("_ms") or f.endswith("_s") or "qps" in f or "per_s" in f or "recall" in f or f.startswith("q")) and n>=len(v)*0.2][:60])
print(collections.Counter(r.get("rep") for r in rows))
print(collections.Counter(r.get("durability_class") for r in rows))
print([k for k in rows[0].keys()][:80])
cens=[k for r in rows for k in r if "censor" in k.lower() or "timeout" in k.lower() or "dnf" in k.lower()]
print(collections.Counter(cens))
