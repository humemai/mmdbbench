#!/usr/bin/env python3
"""score_confirm.py OUT REFLABEL [LABEL ...]: score a confirm.sh folder with the sweep's tools/ab.py.
Reads the "RESULT <name> median <value>" lines of every OUT/<label>.<round>.txt, writes one JSONL per (label, name) with
A = the reference label and B = the other label, and prints per name: median of each arm and ab.py's pairs, ratio, interval."""
import glob
import json
import os
import re
import statistics
import subprocess
import sys

out, ref = sys.argv[1], sys.argv[2]
here = os.path.dirname(os.path.abspath(__file__))
tool = os.path.join(here, "..", "..", "tools", "ab.py")
noise = os.path.expanduser("~/build-scratch/laptop_noise.jsonl")
runs = {}
for path in glob.glob(os.path.join(out, "*.txt")):
    label, k = os.path.basename(path)[:-4].rsplit(".", 1)
    meta_path = path[:-4] + ".meta"
    if not os.path.exists(meta_path):
        continue
    with open(meta_path) as fh:
        meta = json.load(fh)
    values = {}
    with open(path, errors="replace") as fh:
        for line in fh:
            m = re.match(r"RESULT (\S+) median ([0-9.]+)", line)
            if m:
                values[m.group(1)] = float(m.group(2))
            m = re.match(r"RESULT (.+?)\s+p50\s+([0-9.]+) ms", line)   # the sweep's TraverseCost.java lines
            if m:
                values[re.sub(r"[^A-Za-z0-9]+", "-", m.group(1)).strip("-")] = float(m.group(2))
            m = re.match(r"RESULT (vector .+?)\s+([0-9.]+) ms\s*$", line)   # the sweep's WatchProbe.java vector lines
            if m:
                values[re.sub(r"[^A-Za-z0-9]+", "-", m.group(1)).strip("-")] = float(m.group(2))
    runs[(label, int(k))] = (values, meta)
labels = sys.argv[3:] or sorted({label for label, _ in runs if label != ref})
names = []
for values, _ in runs.values():
    for name in values:
        if name not in names:
            names.append(name)
os.makedirs(os.path.join(out, "jsonl"), exist_ok=True)
for label in labels:
    print(f"#### {label} against {ref}")
    for name in sorted(names):
        path = os.path.join(out, "jsonl", f"{label}__{name}.jsonl")
        per_arm = {"A": [], "B": []}
        with open(path, "w") as fh:
            for (lab, k), (values, meta) in sorted(runs.items(), key=lambda x: (x[0][1], x[0][0])):
                if lab not in (ref, label) or name not in values:
                    continue
                arm = "A" if lab == ref else "B"
                if k > 0:
                    per_arm[arm].append(values[name])
                fh.write(json.dumps({"round": k, "arm": arm, "value": values[name], **meta}) + "\n")
        if not per_arm["A"] or not per_arm["B"]:
            continue
        res = subprocess.run([sys.executable, "-I", tool, path, "--noise", noise], capture_output=True, text=True).stdout
        keep = [l for l in res.splitlines() if re.match(r"(clean pairs|median ratio|COLLISION|VERDICT|dropped by)", l)]
        # a round ab.py dropped (noise, other load, temperature, throttle) is disturbed: leave it out of the medians too
        bad = {int(k) for k in re.findall(r"dropped round (\d+)", res)}
        for arm, lab in (("A", ref), ("B", label)):
            per_arm[arm] = [v[name] for (lb, k), (v, _) in runs.items() if lb == lab and k > 0 and k not in bad and name in v]
        if not per_arm["A"] or not per_arm["B"]:
            continue
        print(f"== {name}: {ref} median {statistics.median(per_arm['A']):.4g} (n={len(per_arm['A'])}), {label} median {statistics.median(per_arm['B']):.4g} (n={len(per_arm['B'])}), "
              f"ratio of medians {statistics.median(per_arm['B']) / statistics.median(per_arm['A']):.3f}")
        for l in keep:
            print("   " + l)
