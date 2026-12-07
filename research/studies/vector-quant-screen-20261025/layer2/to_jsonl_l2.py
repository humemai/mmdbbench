#!/usr/bin/env python3
# REMOVE WHEN: the layer-2 timed stage is decided (see run_ab_l2.sh).
"""to_jsonl_l2.py DIR [--clean]: DIR/<kind>-<arm>.<metric>.<round>.json (l2_time.py) + .meta -> DIR/fig-<stat>-<A>-vs-<B>.jsonl for tools/ab.py (A = baseline).
Stats: lat50 / lat95 / lat99 (us, lower is better) and qps1 (ops/s, higher) from the `lat` runs, qpsN (higher) from the `qpsN` runs.
Pairs: <kind>-NONE vs every other arm of the same wheel; the A/A control (arm Z, DECISIONS #240 point 1, id <kind>Z-NONE = the same NONE database and setting again) as <kind>-NONE vs <kind>Z-NONE; native-<arm> vs jvm-<arm> (the same option on the two wheels; the ENGINES differ, 26.10.2 vs 26.11.1-SNAPSHOT: information, never a wheel verdict). --clean runs ab.py --noise per figure and prints 'MINCLEAN n'."""
import glob, json, os, re, subprocess, sys
d = sys.argv[1]; vals = {}
for f in glob.glob(f"{d}/*.*.*.json"):
    arm, metric, k = os.path.basename(f).split(".")[:3]
    if not os.path.exists(f[:-5] + ".meta"): continue
    try: res = json.load(open(f))
    except ValueError: continue
    meta = json.load(open(f[:-5] + ".meta"))
    for s in ("lat50", "lat95", "lat99", "qps1", "qpsN"):
        if s in res: vals.setdefault(s, {})[(arm, int(k))] = (res[s], meta)
arms = sorted({a for v in vals.values() for (a, _) in v})
pairs = [(f"{k}-NONE", a) for k in ("native", "jvm") for a in arms if a.startswith(k + "-") and a != f"{k}-NONE"] + [(f"{k}-NONE", f"{k}Z-NONE") for k in ("native", "jvm") if f"{k}Z-NONE" in arms] + [(f"native-{a[4:]}", a) for a in arms if a.startswith("jvm-") and f"native-{a[4:]}" in arms]
figs = []
for stat, v in sorted(vals.items()):
    for a, b in pairs:
        rows = [{"round": k, "arm": "A" if arm == a else "B", "value": s, **m} for (arm, k), (s, m) in sorted(v.items(), key=lambda x: x[0][1]) if arm in (a, b)]
        if any(r["arm"] == "A" for r in rows) and any(r["arm"] == "B" for r in rows):
            name = f"{d}/fig-{stat}-{a}-vs-{b}.jsonl"
            with open(name, "w") as o:
                for r in sorted(rows, key=lambda r: (r["round"], r["arm"])): o.write(json.dumps(r) + "\n")
            figs.append((name, stat))
if "--clean" in sys.argv:
    tools = os.path.expanduser("~/repos/humemai/arcadedb-embedded-python/.notes/bench/tools/ab.py"); noise = os.path.expanduser("~/build-scratch/laptop_noise.jsonl"); mins = []; out = []
    for j, stat in figs:
        r = subprocess.run([sys.executable, tools, j] + (["--noise", noise] if os.path.exists(noise) else []) + (["--higher-is-better"] if stat.startswith("qps") else []), capture_output=True, text=True).stdout
        m = re.search(r"clean pairs (\d+)", r); mins.append(int(m.group(1)) if m else 0)
        out.append(f"== {os.path.basename(j)[4:-6]}\n" + "\n".join(l for l in r.splitlines() if re.search(r"clean pairs|VERDICT|median|interval|ratio|COLLISION|OTHER-BENCH", l)))
    print(f"MINCLEAN {min(mins) if mins else 0}"); print("\n".join(out))
