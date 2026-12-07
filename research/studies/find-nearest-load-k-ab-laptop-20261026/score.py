#!/usr/bin/env python3
"""REMOVE WHEN: the find-nearest-load-k-ab-laptop study is finished. score.py OUTDIR: OUTDIR/ab/<cell>.<arm>.<k>.{txt,meta} -> per-figure rounds jsonl -> tools/ab.py --noise -> OUTDIR/ab-score.md (tables + the verdict by the README rule),
OUTDIR/ab.txt ('== <cell> <arm> vs A <figure>' blocks; night_score.sh reads it), OUTDIR/weak.txt (one line per weakness; empty = not weak). Pattern of ../insert-many-temporal-ab-laptop-20261025/score.py.
Pairs per cell: B (#51 head) vs A (merge-base), Z (A again) vs A = the A/A control. Ratio B/A < 1 = #51 is faster (latency) or smaller (RSS). RULE: README.md "Rule" (written before any run). Exit 0 = evaluable (verdict printed), 3 = WEAK (rerun, never report)."""
import glob, json, os, re, statistics, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); AB = os.path.join(H, "../../tools/ab.py"); NOISE = os.environ.get("SCORE_NOISE") or os.path.expanduser("~/build-scratch/laptop_noise.jsonl")  # SCORE_NOISE=none: synthetic rounds only
O = os.path.abspath(sys.argv[1]); D = os.path.join(O, "ab")
TYPES = {"sift128": ["D1", "D4", "DD"], "dbp1536": ["DD"]}; MODES = ["fn_k10", "fn_k100", "sql_k10"]; HEAD = "DD_fn_k10_p50_ms"; SQLC = "DD_sql_k10_p50_ms"
def figs(cell):
    out = []
    for t in TYPES[cell]:
        for m in MODES:
            out.append(f"{t}_{m}_p50_ms")
            if m.startswith("fn"): out.append(f"{t}_{m}_p99_ms")
    return out + ["peak_rss_mib"]
runs, digests, failed = {}, {}, []
for meta in glob.glob(f"{D}/*.meta"):
    p = os.path.basename(meta)[:-5].split(".")
    if len(p) != 3 or not p[2].isdigit() or p[0] not in TYPES: continue
    cell, arm, k = p[0], p[1], int(p[2]); f = meta[:-5] + ".txt"
    if not os.path.exists(f): continue
    t = open(f, errors="replace").read()
    if not re.search(r"^CHECK ok " + cell + r"\s*$", t, re.M):
        m = re.search(r"^CHECK FAIL .*$", t, re.M); failed.append((cell, arm, k, m.group(0) if m else "no CHECK line")); continue
    runs[(cell, arm, k)] = ({m.group(1): float(m.group(2)) for m in re.finditer(r"^RESULT (\w+) (\S+) \S+", t, re.M)}, json.load(open(meta)))
    digests[(cell, k, arm)] = {(m.group(1), m.group(2)): m.group(3) for m in re.finditer(r"^DIGEST (\w+) (k\d+) (\w+)\s*$", t, re.M)}
weak, raw, res, bad = [], [], {}, []
md = ["# ab.py score: find_nearest, main at the merge-base vs #51 head\n", "ab.py --noise, ABBA, round 0 dropped. Ratio B / A (A = merge-base, B = #51 head): < 1 means #51 is faster (latency) or smaller (RSS). Z rows are the A/A control (A again against A).\n",
      "| cell | compared arm | figure | clean pairs | median ratio | 95% CI | verdict |", "|---|---|---|---|---|---|---|"]
for cell in TYPES:
    for arm, label in (("B", "#51"), ("Z", "A/A")):
        for name in figs(cell):
            rows = [{"round": k, "arm": "A" if a == "A" else "B", "value": vals[name], **meta} for (c, a, k), (vals, meta) in sorted(runs.items(), key=lambda kv: (kv[0][2], kv[0][1])) if c == cell and a in ("A", arm) and name in vals]
            if not rows: continue
            p = f"{D}/fig-{cell}-{arm}vA-{name}.jsonl"; open(p, "w").write("\n".join(json.dumps(r) for r in rows) + "\n")
            out = subprocess.run([sys.executable, AB, p] + ([] if NOISE == "none" else ["--noise", NOISE]), capture_output=True, text=True).stdout
            raw.append(f"== {cell} {arm} vs A ({label}) {name}\n{out}")
            n = int((re.search(r"clean pairs (\d+)", out) or [0, 0])[1]); med = re.search(r"median ratio B vs A ([\d.]+)  95% CI \[([\d.]+), ([\d.]+)\]", out)
            ver = (re.search(r"VERDICT: (.*)", out) or [0, "none"])[1]
            res[(cell, arm, name)] = (n, float(med.group(1)) if med else None, float(med.group(2)) if med else None, float(med.group(3)) if med else None, "COLLISION:" in out)
            md.append(f"| {cell} | {arm} ({label}) | {name} | {n} | {med.group(1) if med else '-'} | {'[%s, %s]' % (med.group(2), med.group(3)) if med else '-'} | {ver} |")
# ---- correctness ----
mm_runs = [x for x in failed if "MISMATCH" in x[3]]; wr_runs = [x for x in failed if "WRAPS" in x[3]]
comparable = xbad = 0
for (cell, k, arm), dA in sorted(digests.items()):
    if arm != "A": continue
    dZ, dB = digests.get((cell, k, "Z"), {}), digests.get((cell, k, "B"), {})
    for key, v in dA.items():
        if dZ.get(key) == v and key in dB:
            comparable += 1
            if dB[key] != v: xbad += 1; bad.append(f"{cell} round {k} {key[0]} {key[1]}: B's answers differ from A's although A and Z (two builds of A) agree")
for x in mm_runs: bad.append(f"{x[0]} arm {x[1]} round {x[2]}: {x[3]}")
for x in wr_runs: bad.append(f"{x[0]} arm {x[1]} round {x[2]}: {x[3]} (the arm is not running the code it is named for)")
# ---- rule ----
md += ["", "## Verdict by the rule (generated; README.md \"Rule\")", "", "| cell | headline pairs | headline B/A CI | 2 B wins (upper < 1.00) | A/A pairs, CI | SQL control pairs, CI |", "|---|---|---|---|---|---|"]
wins, guard_fail = {}, []
fmt = lambda r: "-" if not r or r[2] is None else "[%.3f, %.3f]" % (r[2], r[3])
for cell in TYPES:
    h, aa, sq = res.get((cell, "B", HEAD)), res.get((cell, "Z", HEAD)), res.get((cell, "B", SQLC))
    if h is None or h[0] < 10: weak.append(f"{cell} headline {HEAD}: {h[0] if h else 0} clean pairs (need 10)")
    elif (h[3] - h[2]) / h[1] > 0.10: weak.append(f"{cell} headline {HEAD}: CI [{h[2]}, {h[3]}] wider than 0.10 of its median")
    if aa is None or aa[0] < 10: weak.append(f"{cell} A/A control: {aa[0] if aa else 0} clean pairs (need 10)")
    elif not (aa[2] <= 1.0 <= aa[3]): weak.append(f"{cell} A/A control not clean: CI [{aa[2]}, {aa[3]}] excludes 1.00")
    if sq is None or sq[0] < 10: weak.append(f"{cell} SQL control {SQLC}: {sq[0] if sq else 0} clean pairs (need 10)")
    elif not ((sq[2] <= 1.0 <= sq[3]) or (sq[2] >= 0.97 and sq[3] <= 1.03)): weak.append(f"{cell} SQL control: CI [{sq[2]}, {sq[3]}] is not 1.00 +- 0.03 although #51 does not touch the SQL path")
    wins[cell] = bool(h and h[0] >= 10 and h[3] is not None and h[3] < 1.0)
    for name in figs(cell):
        if (name.endswith("p50_ms") and "_fn_" in name) or name == "peak_rss_mib":
            r = res.get((cell, "B", name)); lim = 1.10 if name == "peak_rss_mib" else 1.05
            if r is None or r[0] < 10: weak.append(f"{cell} guard {name}: {r[0] if r else 0} clean pairs (need 10)")
            elif r[3] > lim: guard_fail.append(f"{cell} {name}: upper CI end {r[3]:.3f} > {lim}")
    for arm in ("B", "Z"):
        for name in figs(cell):
            r = res.get((cell, arm, name))
            if r and r[4] and (name == HEAD or name == SQLC or ("_fn_" in name and name.endswith("p50_ms"))): weak.append(f"{cell} {arm} {name}: COLLISION (another timed job overlapped; tools/ab.py)")
    md.append(f"| {cell} | {h[0] if h else 0} | {fmt(h)} | {'pass' if wins[cell] else 'FAIL'} | {aa[0] if aa else 0}, {fmt(aa)} | {sq[0] if sq else 0}, {fmt(sq)} |")
md += ["", f"Correctness: {len(failed)} run(s) without CHECK ok ({len(mm_runs)} with a MISMATCH against the old algorithm, {len(wr_runs)} with wrong wrap counts); cross-build comparison: {comparable} (round, type, k) answers where A and Z agree, {xbad} where B differs.", ""]
md += ["Absolute medians of the find_nearest p50 (ms) over kept rounds >= 1 (context, not a figure of the rule):", "", "| cell | figure | A | Z | B |", "|---|---|---|---|---|"]
for cell in TYPES:
    for name in [n for n in figs(cell) if n.endswith("p50_ms") and "_fn_" in n]:
        med = {a: statistics.median([v[name] for (c, aa_, k), (v, _) in runs.items() if c == cell and aa_ == a and k >= 1 and name in v] or [float("nan")]) for a in "AZB"}
        md.append(f"| {cell} | {name} | {med['A']:.3f} | {med['Z']:.3f} | {med['B']:.3f} |")
md.append("")
if weak: outcome = "WEAK, not reportable: rerun on mini or a later night (" + "; ".join(weak) + ")."
elif bad: outcome = "DO NOT SHIP: #51's answers differ from the old algorithm's (" + "; ".join(bad[:4]) + (f"; and {len(bad) - 4} more" if len(bad) > 4 else "") + ")."
elif guard_fail: outcome = "DO NOT SHIP: regression guard (" + "; ".join(guard_fail) + ")."
elif all(wins.values()): outcome = "SHIP: identical answers, find_nearest k = 10 faster on every cell (upper CI end < 1.00), no regression, controls clean."
else: outcome = "DO NOT SHIP on speed: the headline interval does not exclude 1.00 in B's favour on " + ", ".join(c for c, w in wins.items() if not w) + "."
md.append("**Result: " + outcome + "**"); md.append("\n" + ("WEAK: " + "; ".join(weak) if weak else "ok"))
open(f"{O}/ab-score.md", "w").write("\n".join(md) + "\n"); open(f"{O}/ab.txt", "w").write("\n".join(raw)); open(f"{O}/weak.txt", "w").write("".join(x + "\n" for x in weak))
print("\n".join(md)); sys.exit(3 if weak else 0)
