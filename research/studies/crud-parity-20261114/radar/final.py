import csv, collections, json, statistics as st
S="/tmp/claude-1000/-home-tk-repos-humemai/abf075fb-1ac0-4818-b275-508b780acf16/scratchpad/radar/"
def load(f):
    rows=list(csv.DictReader(open(S+f)))
    for r in rows:
        for k in("adb_val","peer_val","ratio"): r[k]=float(r[k])
    return rows
r1=load("rank.csv"); r2=load("r2_rank.csv")
key=lambda r:(r["lane"],r["scale"],r["workload"],r["dclass"],r["metric"])
k1={key(r) for r in r1}
rows=[dict(r,src="R1 clean") for r in r1]
# R2 rows replace R1 rows only when R1 had none; also keep R2 rows where truncation was used but R1 had a different pair
for r in r2:
    if key(r) not in k1: rows.append(dict(r,src="R2 TRUNC"))
COMP={"index_s","ingest_s"}; DUP={"oltp_ops_per_s","qps","matched_r090_p50_ms","matched_r095_p50_ms"}
main=[r for r in rows if r["metric"] not in COMP and r["metric"] not in DUP]
g=collections.defaultdict(list)
for r in main: g[(r["lane"],r["workload"],r["metric"])].append(r)
out=sorted(((max(v,key=lambda r:r["ratio"]),v) for v in g.values()),key=lambda x:-x[0]["ratio"])
with open(S+"final_groups.csv","w",newline="") as f:
    w=csv.writer(f); w.writerow(["rank","lane","workload","metric","worst_scale","worst_class","adb_arm","adb_val","adb_n","peer","peer_val","peer_n","ratio","adb_rank","n_engines","inst_gt1.3","inst","digest","flags","src","rec_adb","rec_peer"])
    for i,(w0,v) in enumerate(out,1):
        w.writerow([i,w0["lane"],w0["workload"],w0["metric"],w0["scale"],w0["dclass"],w0["adb_arm"],f'{w0["adb_val"]:.6g}',w0["adb_n"],w0["peer"],f'{w0["peer_val"]:.6g}',w0["peer_n"],f'{w0["ratio"]:.2f}',w0["adb_rank"],w0["n_engines"],sum(r["ratio"]>1.3 for r in v),len(v),w0["digest"],w0["flags"],w0["src"],w0["rec_adb"],w0["rec_peer"]])
for i,(w0,v) in enumerate(out[:34],1):
    print(f'{i:2d} {w0["lane"]}/{w0["workload"]}/{w0["metric"]} {w0["scale"]}/{w0["dclass"]}: {w0["adb_arm"]} {w0["adb_val"]:.4g}(n{w0["adb_n"]}) vs {w0["peer"]} {w0["peer_val"]:.4g}(n{w0["peer_n"]}) x{w0["ratio"]:.1f} r{w0["adb_rank"]}/{w0["n_engines"]} gt1.3 {sum(r["ratio"]>1.3 for r in v)}/{len(v)} {w0["src"]} {w0["digest"]} trunc a{w0["adb_trunc"]}p{w0["peer_trunc"]}')
print("components (ingest_s/index_s) worst:")
comp=sorted((r for r in rows if r["metric"] in COMP),key=lambda r:-r["ratio"])
for r in comp[:0]: pass
