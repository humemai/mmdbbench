#!/usr/bin/env python3
"""REMOVE WHEN: the result-transport-ab-laptop study is finished. dry_report.py [DRYDIR] [ROUNDS_TYPICAL=15] [ROUNDS_CAP=21]: reads the UNTIMED dry run (DRYDIR/ab/<wl>.<arm>.<k>.{txt,meta}; dry.sh = one tenth of the full shape, counts 1k/10k/100k standing for 1k/100k/1M)
and prints (1) the per-run table (CHECK, wall s, timed phase s, peak RSS, heap), (2) a MODEL of the full-shape seconds per run and (3) the estimate line. The model is not a measurement:
 - a figure of the 100k and 1M columns is scaled by 10 (rows) from the dry value (cost per row assumed constant), a 1k figure is kept;
 - the number of calls per figure follows rt_ab.py's rule on the SCALED value (12 if < 0.02 s, 6 if < 0.2 s, 3 if < 2 s, else 1), time of a figure = value x calls;
 - fixed cost per run = (dry wall - dry timed phase) + copying the full template (dry template MB x 10 at 250 MB/s);
 - per timed run + 30 s for night_arm_gate / cool-down; a round = 4 widths x 3 arms; typical = 13 rounds + one top-up block of 2 = 15 rounds, cap = rounds 0..20 = 21.
It also projects the per-path peak RSS of the 1M column (dry 100k column x 10) and flags any above 12000 MiB: lower the caps in rt_ab.py (and re-pin SHA256SUMS) before queueing if any is flagged."""
import glob, json, os, re, statistics, sys
D = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "dry"))
RT = int(sys.argv[2]) if len(sys.argv) > 2 else 15; RC = int(sys.argv[3]) if len(sys.argv) > 3 else 21
SCALE = 10; GATE_S = 30; CP_MBPS = 250.0
tdir = os.path.expanduser("~/build-scratch/result-transport-ab/template-dry")
def tmpl_mb(wl):
    t = 0
    for r, _, fs in os.walk(os.path.join(tdir, wl, "db")): t += sum(os.path.getsize(os.path.join(r, f)) for f in fs)
    return t / 1048576.0
def reps(v): return 12 if v < 0.02 else 6 if v < 0.2 else 3 if v < 2 else 1
runs = {}
for meta in sorted(glob.glob(f"{D}/ab/*.meta")):
    p = os.path.basename(meta)[:-5].split(".")
    if len(p) != 3: continue
    wl, arm, k = p[0], p[1], int(p[2]); txt = open(meta[:-5] + ".txt", errors="replace").read(); m = json.load(open(meta))
    runs[(wl, arm, k)] = (bool(re.search(r"^CHECK ok " + wl, txt, re.M)), m["t1"] - m["t0"], {a: float(b) for a, b in re.findall(r"^RESULT (\w+) (\S+) \S+", txt, re.M)}, txt)
print("| width | arm | round | CHECK ok | wall s | timed phase s | peak RSS MiB | heap MiB | errors |\n|---|---|---|---|---|---|---|---|---|")
for (wl, arm, k), (ok, wall, v, txt) in sorted(runs.items()):
    print(f"| {wl} | {arm} | {k} | {'yes' if ok else 'NO'} | {wall:.0f} | {v.get('timed_phase_s', 0):.0f} | {v.get('peak_rss_mib', 0):.0f} | {v.get('heap_max_mib', 0):.0f} | {len(re.findall(r'^INFO error', txt, re.M))} |")
tot = 0.0; per = {}
for wl in ("narrow", "wide", "vec128", "vec768"):
    for arm in "ABZ":
        ks = [k for (w, a, k) in runs if w == wl and a == arm]
        if not ks: continue
        k = max(ks); ok, wall, v, txt = runs[(wl, arm, k)]; t = 0.0
        for name, val in v.items():
            m = re.match(r"^(?!rss_)(\w+)_(1k|100k|1M)$", name)
            if not m: continue
            full = val * (1 if m.group(2) == "1k" else SCALE); t += full * reps(full)
        fixed = max(0.0, wall - v.get("timed_phase_s", 0.0)) + tmpl_mb(wl) * SCALE / CP_MBPS
        per[(wl, arm)] = fixed + t + GATE_S
print("\nModel of the full shape, seconds per timed run (fixed + figures x calls + 30 s gate):")
for wl in ("narrow", "wide", "vec128", "vec768"): print(f"  {wl}: " + ", ".join(f"{a} {per[(wl, a)]:.0f}" for a in "ABZ" if (wl, a) in per))
rnd = sum(per.values())
if len(per) == 12:
    print(f"round = {rnd:.0f} s = {rnd / 60:.0f} min; typical {RT} rounds = {RT * rnd / 3600:.1f} h; cap {RC} rounds = {RC * rnd / 3600:.1f} h")
    print(f"Estimate: {RT * rnd / 3600:.0f} h typical (cap {RC * rnd / 3600:.0f} h)")
else: print("incomplete dry run (need 12 runs: 4 widths x 3 arms): no estimate")
print("\nProjected 1M-column peak RSS per path (dry 100k column x 10), top 6:")
rows = sorted(((v[f"rss_{p}_100k"] * SCALE, wl, arm, p) for (wl, arm, k), (ok, wall, v, txt) in runs.items() for p in {n[4:-5] for n in v if n.startswith("rss_") and n.endswith("_100k")}), reverse=True)[:6]
for r, wl, arm, p in rows: print(f"  {r:.0f} MiB  {wl} {arm} {p}" + ("   FLAG: above 12000 MiB" if r > 12000 else ""))
