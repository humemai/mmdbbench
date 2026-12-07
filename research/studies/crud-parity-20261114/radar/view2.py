import csv, collections, json
S="/tmp/claude-1000/-home-tk-repos-humemai/abf075fb-1ac0-4818-b275-508b780acf16/scratchpad/radar/"
SP="/tmp/claude-1000/-home-tk-repos-humemai/abf075fb-1ac0-4818-b275-508b780acf16/scratchpad/"
# censored flags per arm in raw rows (ok rows)
import re
cnt=collections.Counter(); tot=collections.Counter()
for f in ["mini/livres/runs_page_e85469273_2611.jsonl","agent-reps/fresh/runs_fourarm-wt_jvm.jsonl","agent-reps/fresh/runs_fourarm-wt_native.jsonl","agent-reps/fresh/runs_fourarm-catchup-wt_jvm.jsonl","agent-reps/fresh/runs_fourarm-catchup-wt_native.jsonl"]:
    for l in open(SP+f):
        r=json.loads(l)
        if r.get("rc")!=0 or r.get("error"): continue
        for k,v in r.items():
            if k.endswith("_censored") and not k.startswith("warm_"):
                tot[(r["backend"],r["lane"],r["scale"],r.get("durability_class"))]+=1
                if v: cnt[(r["backend"],r["lane"],r["scale"],r.get("durability_class"),k)]+=1
print("censored metric flags true (ok rows), ADB:")
for k,v in sorted(cnt.items()):
    if k[0].startswith("arcadedb"): print(" ",k,v)
print("non-ADB total censored flags true:",sum(v for k,v in cnt.items() if not k[0].startswith("arcadedb")), "by backend:",collections.Counter(k[0] for k in cnt if not k[0].startswith("arcadedb")).most_common(12))
thin=list(csv.DictReader(open(S+"thin.csv")))
print("THIN ADB arms (not srv_official/other):")
c=collections.Counter()
for r in thin:
    if r["arm"].startswith("adb_") and r["metric"] in ("build_s","neworder_p50_ms","q1_ms","query_p50_ms","point_p50_ms","hybrid_p50_ms","friend_age_by_city_p50_ms"):
        c[(r["lane"],r["scale"],r["workload"],r["dclass"],r["arm"],r["n_clean"])]+=1
for k,v in sorted(c.items()): print(" ",k)
print("THIN peers count:",sum(not r["arm"].startswith("adb_") for r in thin),"; by arm:",collections.Counter(r["arm"] for r in thin if not r["arm"].startswith("adb_")).most_common(14))
