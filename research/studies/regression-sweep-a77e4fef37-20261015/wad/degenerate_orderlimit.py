"""degenerate_orderlimit.py: is the l4 q_orderlimit answer 'five hourly buckets, every max = 100'? Rebuilds that answer, digests it the way the lane does,
and compares with the digest in the published rows (results/runs.jsonl, instrument 2026-10) at both scales. Also lists every l4 row's q_orderlimit sample.
REMOVE WHEN: this hunt (wrong-answer-diff-20261010) is closed."""
import json, sys, collections
sys.path.insert(0, "$REPOS/humemai/arcadedb-embedded-python/benchmarks/experiments")
import bench_common as B, l4_tsbs as L
T0 = 1767225600   # first corpus instant (2026-01-01T00:00:00Z)
want = [{"_id": T0 + 3600 * h, "v": 100} for h in range(7, 12)]
spec = dict(L.Q_DIGEST["q_orderlimit"])
mine = B.result_digest(want, **spec)["digest"]
print("rebuilt answer (hours 7..11 of the window, max = 100):", mine)
seen = collections.Counter()
engines = collections.defaultdict(set)
for l in open("$REPOS/humemai/arcadedb-embedded-python/benchmarks/experiments/results/runs.jsonl"):
    r = json.loads(l)
    if r.get("instrument") == "2026-10" and r.get("lane") == "l4" and r.get("res_q_orderlimit_digest"):
        seen[(r["scale"], r["res_q_orderlimit_digest"])] += 1
        engines[r["scale"]].add(r["backend"])
for (sc, d), n in sorted(seen.items()):
    print(f"{sc}: published digest {d} on {n} rows; equal to the rebuilt all-100 answer: {d == mine}")
for sc in sorted(engines):
    print(f"{sc}: engines with this answer: {len(engines[sc])}")
print("T0 + 7h =", T0 + 7 * 3600, "(first sample row of the published answer: 1767250800)")
