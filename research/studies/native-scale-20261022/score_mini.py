#!/usr/bin/env python3
"""score_mini.py: score the mini native-scale cells (turbo off, fetched read-only into mini-results/) with the LAPTOP's tools/ab.py.

Usage (from .notes/bench): python3 repros/native-scale-20261022/score_mini.py [SCRATCH_DIR]
For each cell (mid-t8 mid-t4 mid-t1 big-t8 big-t1): copy the per-run files to SCRATCH_DIR/<cell>, run mini-study/to_jsonl.py (one ab.py input per
figure), run tools/ab.py on every figure with --noise mini-results/noise-slice.jsonl (mini's own sampler samples: the laptop sampler says nothing
about mini) and --higher-is-better on the rate figures, and print a markdown table. A = JVM wheel, B = native wheel, ratio B/A, >1 = native worse.
Rule (the README, "Mini ab.py study"): at least 10 clean pairs (MINC 10), else the cell/figure is WEAK and needs a rerun; ab.py's own WEAK verdict is kept.
POST-HOC (labelled, not the rule as written): tools/ab.py computes the throttled share as throttle_ms / wall, summed over the timed cores; it was written for the laptop's
2 timed cores (6,7). Mini's meta files sum SIX counters (cores 0,2,4,6,8,10), so the 1-point rule effectively fires at about 1/6 point per core. The second table divides
throttle_ms by 6 (the per-core share the README defines) and runs the same ab.py; it is a deviation from the tool's rule and is printed as such.
The *_per_s figures are the inverses of the *_s figures (same pairs), so the table lists the *_s figures, total_s, peak RSS and the GC figures."""
import os, re, shutil, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); B = os.path.abspath(H + "/../..")
R = H + "/mini-results"; SP = sys.argv[1] if len(sys.argv) > 1 else "/tmp/native-scale-score"
CELLS = ["mid-t8", "mid-t4", "mid-t1", "big-t8", "big-t1"]
FIGS = ["total_s", "docs_s", "graph_s", "reads_s", "vec_load_s", "vec_build_s", "vec_search_s", "peak_rss_mb", "gc_total_s", "gc_max_ms", "gc_p99_ms", "gc_pauses"]
RATE = {"docs_rows_per_s", "graph_rows_per_s", "reads_per_s", "vec_search_per_s"}
MINC = 10
def score(cell, scale=1.0):
    d = f"{SP}/{cell}-{scale:g}"; shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
    for f in os.listdir(f"{R}/{cell}"):
        if re.match(r"[AB]\.\d+\.(txt|meta|full|gc)$", f) or f == "arms.txt": shutil.copy(f"{R}/{cell}/{f}", d)
    subprocess.run([sys.executable, "-I", f"{H}/mini-study/to_jsonl.py", d], check=True)
    if scale != 1.0:
        import json, glob
        for j in glob.glob(d + "/fig-*.jsonl"):
            rows = [json.loads(l) for l in open(j)]
            for r in rows: r["throttle_ms"] = r["throttle_ms"] * scale
            open(j, "w").write("".join(json.dumps(r) + "\n" for r in rows))
    out = {}
    for fig in FIGS:
        j = f"{d}/fig-{fig}.jsonl"
        if not os.path.exists(j): out[fig] = None; continue
        cmd = [sys.executable, f"{B}/tools/ab.py", j, "--noise", f"{R}/noise-slice.jsonl"] + (["--higher-is-better"] if fig in RATE else [])
        t = subprocess.run(cmd, capture_output=True, text=True).stdout
        m = re.search(r"clean pairs (\d+), dropped (\d+)", t); r = re.search(r"median ratio B vs A ([\d.]+)\s+95% CI \[([\d.]+), ([\d.]+)\]", t)
        s = re.search(r"sign test: B worse in (\d+), better in (\d+) of (\d+) pairs, p = ([\d.e-]+)", t); v = re.search(r"VERDICT: (.*)", t)
        out[fig] = dict(n=int(m.group(1)) if m else 0, drop=int(m.group(2)) if m else 0, med=r.group(1) if r else "", lo=r.group(2) if r else "", hi=r.group(3) if r else "",
                        sign=(f"{s.group(1)}/{s.group(2)} p={s.group(4)}" if s else ""), verdict=v.group(1).strip() if v else "no verdict")
    return out
def short(v):
    if v.startswith("WEAK"): return "WEAK"
    if "worse" in v: return "native worse"
    if "better" in v: return "native better"
    if "no detectable" in v.lower() or "no difference" in v.lower(): return "no difference"
    return v[:40]
def table(scale):
    print("| cell | figure | clean pairs | dropped | B/A (native / JVM) | 95% CI | sign (worse/better) | verdict |"); print("|---|---|---|---|---|---|---|---|")
    for c in CELLS:
        res = score(c, scale)
        for fig in FIGS:
            x = res.get(fig)
            if x is None: print(f"| {c} | {fig} | | | | | | no data |"); continue
            weak = x["n"] < MINC or x["verdict"].startswith("WEAK")
            print(f"| {c} | {fig} | {x['n']} | {x['drop']} | {x['med']} | [{x['lo']}, {x['hi']}] | {x['sign']} | {'WEAK: ' if weak else ''}{short(x['verdict'])} |")

print("### As written: tools/ab.py unchanged (throttled share = throttle_ms summed over the 6 counters / wall)\n"); table(1.0)
print("\n### POST-HOC, not the rule as written: throttle_ms / 6 (per-core share), same ab.py\n"); table(1.0 / 6)
