#!/usr/bin/env python3
"""REMOVE WHEN: the native-columnar-ab-laptop study is finished. score.py OUTDIR: turns OUTDIR/ab/<wl>.<arm>.<k>.{log,meta} into per-figure rounds jsonl, runs tools/ab.py --noise on each,
writes OUTDIR/ab-score.md (the table), OUTDIR/ab.txt (every ab.py output, '== <figure>' blocks: night_score.sh reads it) and OUTDIR/weak.txt (one line per weakness; empty = not weak).
Pattern of ../native-inline-ab-laptop-20261023/score.py. A = published wheel dev1, B = the columnar prototype wheel (+colstr); ratio B/A < 1 means the prototype is faster.
Figures: rows_mixed_i1_load_s and frame_mixed_i1_load_s (bulk_load.py RESULT lines, only runs with `CHECK ok bulk`), both gating.
Exit 0: every gating figure has >= 10 clean pairs and CI width <= 0.10 and no COLLISION. Exit 3: weak."""
import glob, json, os, re, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); AB = os.path.join(H, "../../tools/ab.py"); NOISE = os.path.expanduser("~/build-scratch/laptop_noise.jsonl")
O = os.path.abspath(sys.argv[1]); D = os.path.join(O, "ab")
GATING = re.compile(r"^(rows|frame)_mixed_i1_load_s$")
def vals(wl, t):
    if "CHECK ok bulk" not in t: return {}
    return {m.group(1): float(m.group(2)) for m in re.finditer(r"RESULT (\w+) (\S+) s", t)}
weak, raw, fig, dist = [], [], {}, {}
for meta in glob.glob(f"{D}/*.meta"):
    wl, arm, k = os.path.basename(meta)[:-5].split("."); m = json.load(open(meta)); t = open(meta[:-5] + ".log", errors="replace").read()
    for name, v in vals(wl, t).items(): fig.setdefault(name, []).append({"round": int(k), "arm": arm, "value": v, **m})
md = ["# ab.py score: columnar prototype wheel (B) against the published dev1 wheel (A)\n", "ab.py --noise, ABBA, round 0 dropped. Ratio B vs A, < 1 means the prototype is faster. gate = the figure feeds the stop rule.\n",
      "| figure | gate | clean pairs | median B/A | 95% CI | verdict |", "|---|---|---|---|---|---|"]
if not fig: weak.append("no figures on disk")
for name in sorted(fig, key=lambda n: (not GATING.match(n), n)):
    p = f"{D}/fig-{name}.jsonl"; open(p, "w").write("\n".join(json.dumps(r) for r in sorted(fig[name], key=lambda r: (r["round"], r["arm"]))) + "\n")
    out = subprocess.run([sys.executable, AB, p, "--noise", NOISE], capture_output=True, text=True).stdout
    raw.append(f"== {name}\n{out}")
    n = int((re.search(r"clean pairs (\d+)", out) or [0, 0])[1]); med = re.search(r"median ratio B vs A ([\d.]+)  95% CI \[([\d.]+), ([\d.]+)\]", out)
    ver = (re.search(r"VERDICT: (.*)", out) or [0, "none"])[1]; g = bool(GATING.match(name))
    if g and "COLLISION:" in out: weak.append(f"{name}: COLLISION (another timed job overlapped; tools/ab.py, 2026-10-23)")
    md.append(f"| {name} | {'yes' if g else ''} | {n} | {med.group(1) if med else '-'} | {'[%s, %s]' % (med.group(2), med.group(3)) if med else '-'} | {ver} |")
    if g:
        if n < 10: weak.append(f"{name}: {n} clean pairs")
        elif med and float(med.group(3)) - float(med.group(2)) > 0.10: weak.append(f"{name}: CI wider than 0.10")
md.append("\n**Result: " + ("WEAK, not reportable (" + "; ".join(weak) + ")." if weak else "ok (every gating figure has >= 10 clean pairs and CI width <= 0.10).") + "**")
open(f"{O}/ab-score.md", "w").write("\n".join(md) + "\n"); open(f"{O}/ab.txt", "w").write("\n".join(raw)); open(f"{O}/weak.txt", "w").write("".join(w + "\n" for w in weak))
print("\n".join(md)); sys.exit(3 if weak else 0)
