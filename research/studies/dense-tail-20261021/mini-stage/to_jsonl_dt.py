#!/usr/bin/env python3
# REMOVE WHEN: the dense tail diagnosis (dense-tail-20261021) is written up upstream or dropped.
"""to_jsonl_dt.py DIR [--clean]: DIR/<arm>.<round>.txt (+ .meta) -> DIR/fig-<metric>-<A>-vs-<B>.jsonl, A = baseline; --clean runs tools/ab.py --noise on each and prints 'MINCLEAN n'."""
import glob, json, os, re, subprocess, sys
d = sys.argv[1]
PAIRS = [("new", "new10"), ("new", "new2"), ("old", "new")]
vals = {}
for f in glob.glob(f"{d}/*.*.txt"):
    arm, k = os.path.basename(f)[:-4].split(".")
    meta = f[:-4] + ".meta"
    if not os.path.exists(meta): continue
    for line in open(f, errors="replace"):
        if line.startswith("RESULT {"):
            try: e = json.loads(line[7:])
            except Exception: continue
            if e.get("event") == "pass" and e.get("tag") == "dt" and e.get("pass") == 1:
                vals[(arm, int(k))] = (e, json.load(open(meta)))
figs = []
for metric in ("p99_ms", "p50_ms"):
    for a, b in PAIRS:
        rows = [{"round": k, "arm": "A" if arm == a else "B", "value": e[metric], **m} for (arm, k), (e, m) in sorted(vals.items(), key=lambda x: x[0][1]) if arm in (a, b)]
        if rows:
            name = f"{d}/fig-{metric}-{a}-vs-{b}.jsonl"
            with open(name, "w") as o: o.writelines(json.dumps(r) + "\n" for r in rows)
            figs.append(name)
if "--clean" in sys.argv:
    tools = os.environ.get("DT_AB") or os.path.expanduser("~/repos/humemai/arcadedb-embedded-python/.notes/bench/tools/ab.py")  # mini: DT_AB=$AB/tools/ab.py
    noise = os.environ.get("DT_NOISE", os.path.expanduser("~/build-scratch/laptop_noise.jsonl")); mins, out = [], []
    for fg in figs:
        r = subprocess.run([sys.executable, tools, fg, "--noise", noise], capture_output=True, text=True).stdout
        m = re.search(r"clean pairs[: ]+(\d+)", r) or re.search(r"(\d+) clean", r); mins.append(int(m.group(1)) if m else 0)
        out.append(f"##### {os.path.basename(fg)}\n{r}")
    print(f"MINCLEAN {min(mins) if mins else 0}"); print("\n".join(out))
