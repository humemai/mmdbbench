import json, sys, os
root = sys.argv[1]
R = ("out-0", "out-1"); ARMS = ("off", "auto", "explicit")
rows = {(r, a): json.load(open(os.path.join(root, r, f"row-{a}.json"))) for r in R for a in ARMS}
qs = [k[:-7] for k in rows[("out-0", "off")] if k.endswith("_p50_ms") and not k.startswith("warm_")]
for q in qs:
    ra = [rows[(r, "off")][f"{q}_p50_ms"] / rows[(r, "auto")][f"{q}_p50_ms"] for r in R]
    rx = [rows[(r, "off")][f"{q}_p50_ms"] / rows[(r, "explicit")][f"{q}_p50_ms"] for r in R]
    ax = [rows[(r, "auto")][f"{q}_p50_ms"] / rows[(r, "explicit")][f"{q}_p50_ms"] for r in R]
    print(f"{q:20s} off/auto {ra[0]:6.1f} {ra[1]:6.1f}   off/explicit {rx[0]:6.1f} {rx[1]:6.1f}   auto/explicit {ax[0]:5.2f} {ax[1]:5.2f}")
