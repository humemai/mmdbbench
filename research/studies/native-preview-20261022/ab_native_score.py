#!/usr/bin/env python3
"""Turns ab/<set>/*.log + .meta into per-figure rounds jsonl, runs tools/ab.py --noise on each, writes ab-score.md and the weak/ok verdict.
Exit 0: every A/B figure has >= 10 clean pairs, CI width <= 0.10, and every A/A says 'no detectable difference'. Exit 3: weak (rerun at night, do not report).
A = x86-64-v3 reference, B = compatibility: 'B worse' = compatibility costs."""
import glob, json, os, re, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); AB = os.path.join(H, "../../tools/ab.py"); NOISE = os.path.expanduser("~/build-scratch/laptop_noise.jsonl")
def vals(wl, t):
    if wl == "vec":
        m = re.search(r"LOAD_S=([\d.]+) BUILD_S=([\d.]+) SEARCH_S=([\d.]+)", t)
        return dict(zip(("vec_load_s", "vec_build_s", "vec_search_s"), map(float, m.groups()))) if m else {}
    m = re.search(r"NVRESULT (\{.*\})", t)
    return {f"{wl}_{k}": v for k, v in json.loads(m.group(1)).items() if k.endswith("_s")} if m else {}
res, weak, md = {}, [], ["# ab.py score: -march=compatibility (B) against x86-64-v3 (A)\n", "Untimed-run notes do not apply here: ab.py --noise, ABBA, round 0 dropped. Ratio B vs A, >1 means compatibility is slower.\n"]
for st in ("ab", "aa"):
    fig = {}
    for meta in glob.glob(f"{H}/ab/{st}/*.meta"):
        wl, arm, k = os.path.basename(meta)[:-5].split("."); m = json.load(open(meta))
        for name, v in vals(wl, open(meta[:-5] + ".log", errors="replace").read()).items():
            fig.setdefault(name, []).append({"round": int(k), "arm": arm, "value": v, **m})
    md.append(f"\n## {'A/B: v3 (A) vs compatibility (B)' if st == 'ab' else 'A/A control: compatibility vs compatibility'}\n\n| figure | clean pairs | median B/A | 95% CI | verdict |\n|---|---|---|---|---|")
    for name in sorted(fig):
        p = f"{H}/ab/{st}/fig-{name}.jsonl"; open(p, "w").write("\n".join(json.dumps(r) for r in fig[name]) + "\n")
        out = subprocess.run([sys.executable, AB, p, "--noise", NOISE], capture_output=True, text=True).stdout
        n = int((re.search(r"clean pairs (\d+)", out) or [0, 0])[1]); med = re.search(r"median ratio B vs A ([\d.]+)  95% CI \[([\d.]+), ([\d.]+)\]", out)
        ver = (re.search(r"VERDICT: (.*)", out) or [0, "none"])[1]
        if "COLLISION:" in out: weak.append(f"{'A/A ' if st == 'aa' else ''}{name}: COLLISION (another timed job overlapped; tools/ab.py, 2026-10-23)")
        md.append(f"| {name} | {n} | {med.group(1) if med else '-'} | {'[%s, %s]' % (med.group(2), med.group(3)) if med else '-'} | {ver} |")
        if st == "ab":
            if n < 10: weak.append(f"{name}: {n} clean pairs")
            elif med and float(med.group(3)) - float(med.group(2)) > 0.10: weak.append(f"{name}: CI wider than 0.10")
        elif ver != "no detectable difference": weak.append(f"A/A {name}: {ver}")
md.append("\n**Result: " + ("WEAK, not reportable (" + "; ".join(weak) + "); rerun at night." if weak else "ok (every figure has >= 10 clean pairs, CI width <= 0.10, A/A clean).") + "**")
open(f"{H}/ab-score.md", "w").write("\n".join(md) + "\n"); print("\n".join(md)); sys.exit(3 if weak else 0)
