"""usage: cmp.py RESULTS.jsonl [lane]. Digests are compared only within (lane, scale, tpch_sf, n_points, workload, durability_class)."""
import json, sys, collections
rows = [json.loads(l) for l in open(sys.argv[1])]
want = sys.argv[2] if len(sys.argv) > 2 else None
groups = collections.defaultdict(dict)
for r in rows:
    if want and r.get("lane") != want:
        continue
    key = (r.get("lane"), r.get("scale"), r.get("tpch_sf"), r.get("n_points"), r.get("workload"), r.get("durability_class"))
    groups[key][r.get("backend")] = r        # the latest row of an arm in a group wins
bad = 0
for key, arms in groups.items():
    print("==", key, sorted(arms))
    for be, r in arms.items():
        print("  ", be, "| rc", r.get("rc"), "|", r.get("durability"))
    ks = sorted({k for r in arms.values() for k in r if k.startswith("res_") and k.endswith("_digest")})
    for k in ks:
        d = {b: r[k] for b, r in arms.items() if k in r}
        ok = len(set(d.values())) == 1
        if len(d) > 1 and not ok:
            bad += 1
        print("  ", k, "AGREE" if ok else "DISAGREE", {b: v[:8] for b, v in d.items()})
print("DISAGREEMENTS:", bad)
