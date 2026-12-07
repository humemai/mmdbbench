import json, collections
base="/tmp/claude-1000/-home-tk-repos-humemai/abf075fb-1ac0-4818-b275-508b780acf16/scratchpad/"
for f in ["cell-paths/rows/post2_jvm.jsonl","cell-paths/rows/post2_native.jsonl","cell-paths/rows/base_jvm.jsonl"]:
    rows=[json.loads(l) for l in open(base+f) if l.strip()]
    print("==",f,len(rows), collections.Counter(r.get("engine_version") for r in rows), collections.Counter(r.get("engine_commit") for r in rows))
    print(collections.Counter((r.get("backend"),r.get("rc")) for r in rows))
    c=collections.Counter((r.get("lane"),r.get("scale"),r.get("backend"),r.get("workload"),r.get("durability_class")) for r in rows if r.get("rc")==0)
    print(len(c), collections.Counter(c.values()))
    print(max(str(r.get("ts_utc")) for r in rows))
# comparator reps
rows=[json.loads(l) for l in open(base+"mini/livres/runs_page_e85469273_2611.jsonl") if l.strip()]
print(collections.Counter(r.get("rep") for r in rows))
print(collections.Counter((r.get("lane"),r.get("scale")) for r in rows))
print(collections.Counter(r.get("tier") for r in rows), collections.Counter(r.get("bench_host") for r in rows))
a=json.loads(open(base+"agent-reps/fresh/runs_fourarm-wt_jvm.jsonl").readline())
print({k:a[k] for k in a if k in("arcadedb_http_client","arcadedb_client_wire","backend_arm","tier","bench_host","engine_version","mem_cap","topology","cpuset")})
# censored examples
cs=[(r["backend"],r["lane"],r["scale"],k) for r in rows for k,v in r.items() if k.endswith("_censored") and v]
print(len(cs), collections.Counter(c[0] for c in cs).most_common(8))
