import json, collections, sys
base="/tmp/claude-1000/-home-tk-repos-humemai/abf075fb-1ac0-4818-b275-508b780acf16/scratchpad/"
files=["mini/livres/runs_page_e85469273_2611.jsonl","agent-reps/fresh/runs_fourarm-wt_jvm.jsonl","agent-reps/fresh/runs_fourarm-wt_native.jsonl","agent-reps/fresh/runs_fourarm-catchup-wt_jvm.jsonl","agent-reps/fresh/runs_fourarm-catchup-wt_native.jsonl","agent-reps/jvm/runs_page_a3a5d1245_2611.jsonl"]
for f in files:
    rows=[json.loads(l) for l in open(base+f) if l.strip()]
    print("==",f,len(rows))
    c=collections.Counter(r.get("backend") for r in rows)
    print(dict(c))
    print("lane/workload:",dict(collections.Counter((r.get("lane"),r.get("workload")) for r in rows)))
    print("rc",dict(collections.Counter(r.get("rc") for r in rows)),"err",dict(collections.Counter(str(r.get("error"))[:40] for r in rows if r.get("error"))))
    print("profile", collections.Counter(r.get("profile") or r.get("instrument") for r in rows))
    print("engine_commit",collections.Counter(r.get("engine_commit") for r in rows).most_common(4))
    print("ts", min(str(r.get("ts") or r.get("started_at") or "") for r in rows), max(str(r.get("ts") or r.get("started_at") or "") for r in rows))
