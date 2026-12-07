import csv, collections
S="/tmp/claude-1000/-home-tk-repos-humemai/abf075fb-1ac0-4818-b275-508b780acf16/scratchpad/radar/"
rows=list(csv.DictReader(open(S+"rank.csv")))
for r in rows:
    for k in("adb_val","peer_val","ratio"): r[k]=float(r[k])
print(len(rows), sum(r["ratio"]>1.3 for r in rows), "rank1:", sum(r["adb_rank"]=="1" for r in rows))
c=collections.Counter((r["lane"],r["workload"]) for r in rows); print(dict(c))
c=collections.Counter(r["metric"] for r in rows); print(dict(c))
rows.sort(key=lambda r:-r["ratio"])
for r in rows[:70]:
    print(f'{r["lane"]}/{r["scale"]}/{r["workload"]}/{r["dclass"]} {r["metric"]} adb={r["adb_arm"]} {r["adb_val"]:.4g}(n{r["adb_n"]}) peer={r["peer"]} {r["peer_val"]:.4g}(n{r["peer_n"]}) x{r["ratio"]:.2f} rank {r["adb_rank"]}/{r["n_engines"]} fl={r["flags"]} thinb={r["thin_peer_better"]} rec={r["rec_adb"]}/{r["rec_peer"]}')
