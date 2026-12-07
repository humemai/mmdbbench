#!/usr/bin/env python3
# REMOVE WHEN: the jvector native-call-overhead PR (JVECTOR-PR-DRAFT.md) is opened, merged or dropped.
"""to_jsonl_jvcall.py DIR [--clean]: DIR/<arm>.<round>.json (JMH) + .meta -> DIR/fig-<bench>-<dim>-<A>-vs-<B>.jsonl, A = baseline (time per call, lower is better).
--clean also runs tools/ab.py --noise per figure and prints 'MINCLEAN n' then each figure's verdict lines."""
import glob, json, os, re, subprocess, sys
d = sys.argv[1]
PAIRS = [("base", "wrapper"), ("base", "head"), ("wrapper", "head"), ("panama", "base"), ("panama", "head")]
vals = {}  # (bench, dim) -> {(arm, round): (score, meta)}
for f in glob.glob(f"{d}/*.*.json"):
    arm, k = os.path.basename(f).split(".")[:2]
    if not os.path.exists(f[:-5] + ".meta"): continue
    try: res = json.load(open(f))
    except ValueError: continue
    meta = json.load(open(f[:-5] + ".meta"))
    for r in res:
        bench = r["benchmark"].rsplit(".", 1)[1]; dim = r["params"]["dim"]
        vals.setdefault((bench, dim), {})[(arm, int(k))] = (r["primaryMetric"]["score"], meta)
figs = []
for (bench, dim), v in sorted(vals.items()):
    for a, b in PAIRS:
        rows = [{"round": k, "arm": "A" if arm == a else "B", "value": s, **m} for (arm, k), (s, m) in sorted(v.items(), key=lambda x: x[0][1]) if arm in (a, b)]
        if rows:
            name = f"{d}/fig-{bench}-{dim}-{a}-vs-{b}.jsonl"
            with open(name, "w") as o:
                for r in sorted(rows, key=lambda r: (r["round"], r["arm"])): o.write(json.dumps(r) + "\n")
            figs.append(name)
if "--clean" in sys.argv:
    tools = os.path.expanduser("~/repos/humemai/arcadedb-embedded-python/.notes/bench/tools/ab.py")
    noise = os.path.expanduser("~/build-scratch/laptop_noise.jsonl"); mins = []; out = []
    for j in figs:
        r = subprocess.run([sys.executable, tools, j] + (["--noise", noise] if os.path.exists(noise) else []), capture_output=True, text=True).stdout
        m = re.search(r"clean pairs (\d+)", r); mins.append(int(m.group(1)) if m else 0)
        out.append(f"== {os.path.basename(j)[4:-6]}\n" + "\n".join(l for l in r.splitlines() if re.search(r"clean pairs|VERDICT|median|interval|ratio|COLLISION|OTHER-BENCH", l)))
    print(f"MINCLEAN {min(mins) if mins else 0}"); print("\n".join(out))
