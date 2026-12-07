#!/usr/bin/env python3
"""ab_summary.py: read ab/*/ab-verdicts.log (written by ab_analyse.sh) and print (1) one line of verdict counts per figure set, (2) every figure whose verdict is 'B worse' or 'B better'
with its median ratio and 95% interval, as tools/ab.py printed them (A = O = 89100cb279, B = N = af98f36528; ratio > 1 means N is worse). Numbers are copied from the logs by this script."""
import glob, os, re, sys
S = os.path.dirname(os.path.abspath(__file__))
rows, notable = [], []
for lg in sorted(glob.glob(S + "/verdicts/*.log")):
    name = os.path.basename(lg)[:-4]
    figs = re.split(r"^== ", open(lg).read(), flags=re.M)[1:]
    cnt = {"worse": 0, "better": 0, "none": 0, "few": 0}
    pairs = []
    for f in figs:
        key = f.splitlines()[0]
        m = re.search(r"clean pairs (\d+)", f); pairs.append(int(m.group(1)) if m else 0)
        v = re.search(r"VERDICT: (.*)", f); v = v.group(1) if v else "?"
        mr = re.search(r"median ratio B vs A ([\d.]+)\s+95% CI \[([\d.]+), ([\d.]+)\]", f)
        k = "worse" if "B worse" in v else "better" if "B better" in v else "few" if "too few" in v else "none"
        cnt[k] += 1
        if k in ("worse", "better"):
            notable.append((name, key[:150], mr.groups() if mr else None, v, m.group(1) if m else "?"))
    rows.append((name, len(figs), min(pairs) if pairs else 0, max(pairs) if pairs else 0, cnt))
print("| figure set | figures | clean pairs (min..max) | main worse | main better | no difference | too few pairs |")
print("|---|---|---|---|---|---|---|")
for n, nf, lo, hi, c in rows:
    print(f"| {n} | {nf} | {lo}..{hi} | {c['worse']} | {c['better']} | {c['none']} | {c['few']} |")
print()
print("Figures with an interval excluding 1.0 (ratio main/26.10.2; > 1 means N is worse):")
print("| figure set | figure | clean pairs | median ratio main/26.10.2 | 95% interval | verdict |")
print("|---|---|---|---|---|---|")
for n, key, mr, v, cp in notable:
    print(f"| {n} | `{key}` | {cp} | {mr[0] if mr else '?'} | [{mr[1]}, {mr[2]}] | {v} |" if mr else f"| {n} | `{key}` | {cp} | ? | ? | {v} |")
