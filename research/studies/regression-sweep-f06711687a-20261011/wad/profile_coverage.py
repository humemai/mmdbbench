"""profile_coverage.py: which published answers can degenerate_check.py test for CONSTANT columns? It needs res_<q>_profile, which only some lanes' rows carry.
Prints, per (lane, workload), the digested answers and how many rows carry a profile for them (instrument 2026-10).
REMOVE WHEN: this hunt (wrong-answer-diff-20261010) is closed."""
import json, collections
tot = collections.Counter(); prof = collections.Counter()
for l in open("$REPOS/humemai/arcadedb-embedded-python/benchmarks/experiments/results/runs.jsonl"):
    r = json.loads(l)
    if r.get("instrument") != "2026-10":
        continue
    for k, v in r.items():
        if k.startswith("res_") and k.endswith("_digest") and v and not str(v).startswith("unexpressible"):
            q = k[4:-7]
            key = (r["lane"], r.get("workload"))
            tot[key] += 1
            if r.get(f"res_{q}_profile"):
                prof[key] += 1
print("lane/workload: answers with a digest | of them with a column profile")
for k in sorted(tot, key=str):
    print(f"  {k[0]}/{k[1]}: {tot[k]} | {prof[k]}")
