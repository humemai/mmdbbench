#!/usr/bin/env python3
# REMOVE WHEN: the jvector 4.0.2 bump to ArcadeDB is decided (PR opened or dropped).
"""to_jsonl_jv402.py DIR SETUP [--clean]: DIR/<SETUP>.<arm>.<round>.txt (+ .meta) -> DIR/fig-<SETUP>-<A>-vs-<B>.jsonl for the pairs below, A = baseline.
--metrics index_s[,p50]: which figures to write (default index_s; JvHD setups also print "RESULT search p50_ms=", figure prefix fig-p50-). --clean: also run tools/ab.py --noise per figure and print 'MINCLEAN n' (smallest clean-pair count over this setup's figures) then each figure's ab.py tail."""
import glob, json, os, re, subprocess, sys
d, setup = sys.argv[1], sys.argv[2]
PAIRS = [("u401", "u402"), ("u401", "u402off"), ("u402off", "u402")]
metrics = (sys.argv[sys.argv.index("--metrics") + 1] if "--metrics" in sys.argv else "index_s").split(",")
RX = {"index_s": r"RESULT build (?:load_s=[\d.]+ )?index_s=([\d.]+)", "p50": r"RESULT search p50_ms=([\d.]+)"}
figs = []
for metric in metrics:
    vals = {}
    for f in glob.glob(f"{d}/{setup}.*.*.txt"):
        parts = os.path.basename(f)[len(setup) + 1:].split(".")
        arm, k = parts[0], int(parts[1])
        t = open(f).read()
        m = re.search(RX[metric], t)
        if not m or "RESULT done" not in t or not os.path.exists(f[:-4] + ".meta"): continue
        vals[(arm, k)] = (float(m.group(1)), json.load(open(f[:-4] + ".meta")))
    for a, b in PAIRS:
        name = f"{d}/fig-{'' if metric == 'index_s' else metric + '-'}{setup}-{a}-vs-{b}.jsonl"; rows = []
        for (arm, k), (v, meta) in sorted(vals.items(), key=lambda x: x[0][1]):
            if arm in (a, b): rows.append({"round": k, "arm": "A" if arm == a else "B", "value": v, **meta})
        if rows:
            with open(name, "w") as o:
                for r in sorted(rows, key=lambda r: (r["round"], r["arm"])): o.write(json.dumps(r) + "\n")
            figs.append(name)
if "--clean" in sys.argv:
    tools = os.path.expanduser("~/repos/humemai/arcadedb-embedded-python/.notes/bench/tools/ab.py")
    noise = os.path.expanduser("~/build-scratch/laptop_noise.jsonl"); mins = []; out = []
    for j in figs:
        r = subprocess.run([sys.executable, tools, j, "--noise", noise], capture_output=True, text=True).stdout
        m = re.search(r"clean pairs (\d+)", r); mins.append(int(m.group(1)) if m else 0)
        out.append(f"== {os.path.basename(j)[4:-6]}\n" + "\n".join(l for l in r.splitlines() if re.search(r"clean pairs|VERDICT|median|interval|ratio", l)))
    print(f"MINCLEAN {min(mins) if mins else 0}"); print("\n".join(out))
