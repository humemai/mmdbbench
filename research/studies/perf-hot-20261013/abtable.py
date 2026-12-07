#!/usr/bin/env python3
"""abtable.py LABEL=FILE.jsonl ... : run tools/ab.py (with --noise) on each file and print one markdown row per file (clean pairs, median ratio B/A, 95% interval, verdict, arm medians)."""
import subprocess, sys, json, re, statistics, os
AB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../tools/ab.py")
NZ = os.path.expanduser("~/build-scratch/laptop_noise.jsonl")
print("| case | clean pairs | median A ms | median B ms | ratio B/A [95% interval] | verdict |\n|---|---|---|---|---|---|")
for spec in sys.argv[1:]:
    label, f = spec.split("=", 1)
    out = subprocess.run(["python3", AB, f, "--noise", NZ], capture_output=True, text=True).stdout
    cp = re.search(r"clean pairs (\d+)", out); r = re.search(r"median ratio B vs A ([\d.]+)\s+95% CI \[([\d.]+), ([\d.]+)\]", out); v = re.search(r"VERDICT: (.*)", out)
    rows = [json.loads(l) for l in open(f)]
    a = statistics.median(x["value"] for x in rows if x["arm"] == "A" and x["round"] > 0); b = statistics.median(x["value"] for x in rows if x["arm"] == "B" and x["round"] > 0)
    print(f"| {label} | {cp[1] if cp else '?'} | {a:.1f} | {b:.1f} | {r[1] + ' [' + r[2] + ', ' + r[3] + ']' if r else 'n/a'} | {v[1] if v else '?'} |")
