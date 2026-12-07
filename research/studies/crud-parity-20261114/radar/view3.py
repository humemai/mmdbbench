import json, statistics as st
SP="/tmp/claude-1000/-home-tk-repos-humemai/abf075fb-1ac0-4818-b275-508b780acf16/scratchpad/"
for f in ["agent-reps/fresh/runs_fourarm-wt_jvm.jsonl","agent-reps/fresh/runs_fourarm-wt_native.jsonl","mini/livres/runs_page_e85469273_2611.jsonl"]:
    for l in open(SP+f):
        r=json.loads(l)
        if r.get("rc")==0 and r["lane"]=="l1tpc" and r["workload"]=="olap" and r["scale"]=="tpch10":
            print(f.split("/")[-1][:22], r["backend"], r["rep"], {k:r.get(k) for k in ("q1_ms","q1_budget_s","q1_iters","q1_elapsed_s","q1_censored","q1_p99_ms","cold_q1_ms","warm_q1_p50_ms","q1_budget_source")})
