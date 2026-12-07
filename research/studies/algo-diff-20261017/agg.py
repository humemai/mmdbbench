# REMOVE WHEN: the algo-diff hunt is folded into issues-trail.md and its folder archived.
import sys, glob, json, collections
sub = sys.argv[1]; tot = collections.defaultdict(lambda: [0, 0, 0]); seen = collections.defaultdict(set)
for d in sorted(glob.glob(f"out/{sub}/g*")):
    try: lines = open(d + "/check.txt").read().split("\n")
    except Exception: continue
    for l in lines:
        p = l.split("\t")
        if len(p) == 3 and p[1].isdigit(): tot[p[0]][0] += int(p[1]); tot[p[0]][1] += int(p[2]); tot[p[0]][2] += 1
    if any("Traceback" in l for l in lines): print(d, "CHECK ERROR", lines[-3:])
    try:
        for c in json.load(open(d + "/cands.json")): seen[c["kind"]].add(c["why"][:110])
    except Exception: pass
for k, (a, b, g) in sorted(tot.items()): print(f"{k}\tcompared {a}\tcandidates {b}")
for k, v in sorted(seen.items()):
    print("==", k)
    for w in sorted(v)[:4]: print("   ", w)
