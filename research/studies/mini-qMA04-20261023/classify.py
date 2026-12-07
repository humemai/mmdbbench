#!/usr/bin/env python3
"""classify.py: read verdicts/*.log (tools/ab.py output, A = 26.10.2, B = main 2eed9d4a93; ratio > 1 = main slower) and class every figure:
REAL-SLOWER / REAL-FASTER (>= 10 clean pairs, CI width <= 0.10, CI excludes 1), FLAT (>= 10 pairs, width <= 0.10, CI holds 1),
RERUN-sig (>= 10 pairs, CI excludes 1 but width > 0.10: indicated, not a finding), RERUN (< 10 pairs, or width > 0.10 and CI holds 1, or ab.py gave no number)."""
import glob, os, re, sys
S = os.path.dirname(os.path.abspath(__file__)); out = []; tot = {}
for lg in sorted(glob.glob(S + "/verdicts/*.log")):
    name = os.path.basename(lg)[:-4]
    for f in re.split(r"^== ", open(lg).read(), flags=re.M)[1:]:
        key = f.splitlines()[0]
        m = re.search(r"clean pairs (\d+)", f); pairs = int(m.group(1)) if m else 0
        r = re.search(r"median ratio B vs A ([\d.]+)\s+95% CI \[([\d.]+), ([\d.]+)\]", f)
        if not r: cls = "RERUN"; row = None
        else:
            ra, lo, hi = map(float, r.groups()); w = hi - lo; row = (ra, lo, hi)
            sig = lo > 1 or hi < 1
            if pairs < 10: cls = "RERUN"
            elif w <= 0.10: cls = ("REAL-SLOWER" if lo > 1 else "REAL-FASTER") if sig else "FLAT"
            else: cls = ("RERUN-sig-slower" if lo > 1 else "RERUN-sig-faster") if sig else "RERUN"
        tot.setdefault(name, {}).setdefault(cls, 0); tot[name][cls] += 1
        out.append((name, cls, pairs, row, key))
print("| set | REAL-SLOWER | REAL-FASTER | FLAT | RERUN-sig | RERUN |\n|---|---|---|---|---|---|")
for n, c in tot.items():
    print(f"| {n} | {c.get('REAL-SLOWER',0)} | {c.get('REAL-FASTER',0)} | {c.get('FLAT',0)} | {c.get('RERUN-sig-slower',0)+c.get('RERUN-sig-faster',0)} | {c.get('RERUN',0)} |")
for want in ("REAL-SLOWER", "REAL-FASTER", "RERUN-sig-slower", "RERUN-sig-faster"):
    print(f"\n{want}\n| set | figure | pairs | ratio | CI |\n|---|---|---|---|---|")
    for n, cls, p, row, key in out:
        if cls == want: print(f"| {n} | `{key[:110]}` | {p} | {row[0]:.3f} | [{row[1]:.3f}, {row[2]:.3f}] |")
