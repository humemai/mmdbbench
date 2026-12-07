import csv, collections, json, statistics as st
S="/tmp/claude-1000/-home-tk-repos-humemai/abf075fb-1ac0-4818-b275-508b780acf16/scratchpad/radar/"
rows=list(csv.DictReader(open(S+"rank.csv")))
for r in rows:
    for k in("adb_val","peer_val","ratio"): r[k]=float(r[k])
COMP={"index_s","ingest_s"}
SKIP_DUP={"oltp_ops_per_s","qps","matched_r090_p50_ms","matched_r095_p50_ms"}
main=[r for r in rows if r["metric"] not in COMP and r["metric"] not in SKIP_DUP]
groups=collections.defaultdict(list)
for r in main: groups[(r["lane"],r["workload"],r["metric"])].append(r)
out=[]
for g,v in groups.items():
    w=max(v,key=lambda r:r["ratio"])
    out.append((w["ratio"],g,v,w))
out.sort(key=lambda x:-x[0])
print("groups",len(out),"with worst>1.3:",sum(o[0]>1.3 for o in out))
for i,(ratio,g,v,w) in enumerate(out[:45],1):
    n13=sum(r["ratio"]>1.3 for r in v)
    print(f'{i:2d} {g[0]}/{g[1]}/{g[2]}: worst {w["scale"]}/{w["dclass"]} adb={w["adb_arm"]} {w["adb_val"]:.4g} vs {w["peer"]} {w["peer_val"]:.4g} x{ratio:.2f} rank {w["adb_rank"]}/{w["n_engines"]}; >1.3 in {n13}/{len(v)}; med x{st.median(r["ratio"] for r in v):.2f}; {w["digest"]} {w["flags"]} thinb={w["thin_peer_better"]} rec={w["rec_adb"]}/{w["rec_peer"]} adb_all={w["adb_all"]}')
# a2a
a2=list(csv.DictReader(open(S+"adb_vs_adb.csv")))
for r in a2:
    for k in("best_val","other_val","ratio"): r[k]=float(r[k])
sel=[r for r in a2 if r["metric"] not in COMP and r["ratio"]>1.3]
print("a2a >1.3:",len(sel),"of",len(a2))
pairs=collections.Counter()
for r in sel:
    kind=("native-vs-jvm same dep" if r["best"].replace("nat","jvm")==r["other"].replace("nat","jvm") else "srv-vs-emb" if ("srv" in r["other"])!=("srv" in r["best"]) else "other")
    pairs[(r["best"],r["other"])]+=1
print(pairs.most_common(20))
