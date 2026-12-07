import csv, collections, statistics as st, json
S="/tmp/claude-1000/-home-tk-repos-humemai/abf075fb-1ac0-4818-b275-508b780acf16/scratchpad/radar/"
SP="/tmp/claude-1000/-home-tk-repos-humemai/abf075fb-1ac0-4818-b275-508b780acf16/scratchpad/"
# pairwise arm ratios from tidy.csv (R1)
t=list(csv.DictReader(open(S+"tidy.csv")))
d={}
for r in t:
    if r["direction"] in("lower","higher") and r["arm"] in("adb_jvm_emb","adb_nat_emb","adb_jvm_srv","adb_nat_srv") and int(r["n_clean"])>=2:
        d[(r["lane"],r["scale"],r["workload"],r["durability_class"],r["metric"],r["arm"])]=(float(r["median"]),r["direction"])
COMP={"index_s","ingest_s"}
pairs={"native/JVM embedded":("adb_nat_emb","adb_jvm_emb"),"native/JVM server":("adb_nat_srv","adb_jvm_srv"),"server/embedded JVM":("adb_jvm_srv","adb_jvm_emb"),"server/embedded native":("adb_nat_srv","adb_nat_emb")}
out=[]
for name,(x,y) in pairs.items():
    g=collections.defaultdict(list)
    for k,(v,dr) in d.items():
        if k[5]!=x: continue
        o=d.get(k[:5]+(y,))
        if not o or k[4] in COMP: continue
        ratio=v/o[0] if dr=="lower" else o[0]/v   # >1 means x is worse
        g[(k[0],k[2],k[4])].append((ratio,k[1],k[3],v,o[0]))
    for kk,v in g.items():
        out.append((name,kk,st.median(r[0] for r in v),max(v),len(v)))
out.sort(key=lambda x:-x[2])
with open(S+"a2a_summary.csv","w",newline="") as f:
    w=csv.writer(f); w.writerow(["pair(x/y; ratio>1: x worse)","lane","workload","metric","median_ratio","worst_ratio","worst_scale","worst_class","x_val","y_val","n_instances"])
    for name,kk,m,mx,n in out: w.writerow([name,*kk,f"{m:.2f}",f"{mx[0]:.2f}",mx[1],mx[2],f"{mx[3]:.4g}",f"{mx[4]:.4g}",n])
for name in pairs:
    sel=[o for o in out if o[0]==name]
    print(name,"groups",len(sel),"median_ratio>1.3:",sum(o[2]>1.3 for o in sel))
    for o in sel[:5]: print("   ",o[1],f"med x{o[2]:.2f} worst x{o[3][0]:.2f} {o[3][1]}/{o[3][2]} {o[3][3]:.4g} vs {o[3][4]:.4g} n{o[4]}")
# targeted raw-row checks
rows=[json.loads(l) for l in open(SP+"mini/livres/runs_page_e85469273_2611.jsonl")]
print("--- cratedb tpch10 olap")
for r in rows:
    if r["backend"]=="cratedb_tpc" and r["scale"]=="tpch10" and r["workload"]=="olap":
        print(r["rep"],r.get("rc"),{k:r.get(k) for k in ("ship_mode_ms","ship_mode_iters","ship_mode_rows","ship_mode_censored","q6_ms","top_parts_ms","by_month_ms","q1_ms","build_s","res_ship_mode_digest","engine_version")})
print("--- redis/sqlite_vec deep10m")
for r in rows:
    if r["lane"]=="l3d" and r["scale"]=="deep10m" and r["backend"] in("redis_dense","sqlite_vec_dense","qdrant_dense","pgvector_dense") and r.get("rc")==0:
        print(r["backend"],r["rep"],{k:r.get(k) for k in ("build_s","ingest_s","index_s","query_p50_ms","qps","recall_at_10","matched_r095_p50_ms","matched_r095_recall_at_10","mem_cap","topology")})
