#!/usr/bin/env python3
"""REMOVE WHEN: the native-server-o3-11106 study (this folder) is finished. Copy of ../server-jvm-native-ab-20261022/score.py, labels only: A = -O2 build, B = -O3 build, ratio = -O3 / -O2. score.py DIR [--noise FILE] [--ab PATH]: runs tools/ab.py (--noise) on every fig-*.jsonl (native vs JVM defaults) and figC-*.jsonl (native vs JVM matched heap),
writes DIR/ab.txt (`== figure` + ab.py's own output, the format lane_lib.sh's min_clean reads), DIR/abC.txt and DIR/summary.txt (one row per figure: medians per arm, ratio -O3/-O2 with its 95% interval, verdict, clean pairs).
Throughput figures (unit ops/s) are scored with --higher-is-better, so for EVERY row ratio > 1 means the -O3 build is worse. Round 0 is dropped by ab.py. Quote the interval, never one percentage."""
import glob, json, os, re, statistics, subprocess, sys
a = sys.argv; d = a[1]; noise = a[a.index("--noise") + 1] if "--noise" in a else None
ab = a[a.index("--ab") + 1] if "--ab" in a else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools", "ab.py")
def run(pre):
    txt = []; rows = []
    for j in sorted(glob.glob(f"{d}/{pre}-*.jsonl")):
        fig = os.path.basename(j)[len(pre) + 1:-6]; data = [json.loads(l) for l in open(j) if l.strip()]; unit = data[0]["unit"]
        cmd = [sys.executable, "-I", ab, j] + (["--noise", noise] if noise and os.path.exists(noise) else []) + (["--higher-is-better"] if unit == "ops/s" else [])
        out = subprocess.run(cmd, capture_output=True, text=True).stdout; txt.append(f"== {fig}\n{out}")
        med = lambda arm: statistics.median([r["value"] for r in data if r["arm"] == arm and r["round"] > 0] or [float("nan")])
        m = re.search(r"median ratio B vs A ([\d.]+)\s+95% CI \[([\d.]+), ([\d.]+)\]", out); v = re.search(r"VERDICT: (.*)", out); n = re.search(r"clean pairs (\d+)", out)
        cz = lambda arm: sum(1 for r in data if r["arm"] == arm and r["round"] > 0 and r.get("censored"))
        rows.append((fig, unit, med("A"), med("B"), f"{m.group(1)} [{m.group(2)}, {m.group(3)}]" if m else "-", (v.group(1) if v else "no verdict") + (f"  [CAPPED runs: -O2 {cz('A')}, -O3 {cz('B')}; a capped value is the cap, so the ratio is a lower bound]" if cz("A") + cz("B") else ""), n.group(1) if n else "0"))
    return "".join(txt), rows
for pre, name, lab in (("fig", "ab.txt", "-O2 build"),):
    txt, rows = run(pre); open(f"{d}/{name}", "w").write(txt)
    if rows:
        s = open(f"{d}/summary.txt", "a" if pre != "fig" else "w")
        s.write(f"\n{'-O3 build vs ' + lab} (ratio = -O3 / {lab}; > 1 = -O3 worse; lower-is-better figures use time or MiB, ops/s uses --higher-is-better)\n")
        s.write(f"{'figure':32}{'unit':7}{lab[:12] + ' median':>20}{'-O3 median':>16}  {'ratio [95% CI]':26}{'pairs':>6}  verdict\n")
        for r in rows: s.write(f"{r[0]:32}{r[1]:7}{r[2]:>20.2f}{r[3]:>16.2f}  {r[4]:26}{r[6]:>6}  {r[5]}\n")
        s.close()
if not os.path.exists(f"{d}/summary.txt"): open(f"{d}/summary.txt", "w").write("no figures yet\n")
