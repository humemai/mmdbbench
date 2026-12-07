#!/usr/bin/env python3
"""REMOVE WHEN: the native-point-read-ab-laptop study (README in this folder) is finished and its verdict is posted on ArcadeData/arcadedb-python PR #147 and folded into DECISIONS. score.py OUTDIR: turns OUTDIR/ab/pc.<arm>.<k>.{txt,meta} into per-figure rounds jsonl, runs tools/ab.py --noise on each, writes OUTDIR/ab-score.md (the tables and the verdict by the README
rule), OUTDIR/ab.txt (every ab.py output, '== <pair> <figure>' blocks: night_score.sh reads it) and OUTDIR/weak.txt (one line per weakness; empty = not weak). Pattern of ../native-commitsize-ab-laptop-20261025/score.py (via ../native-point-call-ab-laptop-20261025/score.py).
The default arm is always labelled A in ab.py's input, the compared arm B (ab.py: ratio second/first = B/A, < 1 = the compared arm is faster). Pairs per figure: B (A + the PR's files) vs A, and Z (A again) vs A = the A/A control.
Figures: sql_by_id_first_us (the point-read figure that decides; lookup_by_key now calls the engine's lookupByKey), lookup_by_key_us, range_1000_rows_us and cypher_2hop_count_us (guards: they must not get slower).
RULE (README.md, written before any timed run): SHIP when (1) the point-read figure sql_by_id_first_us: the 95% CI upper end of B/A < 0.95; (2) no figure of the four has a B/A CI lower end > 1.03; (3) the A/A control is clean for all four figures (>= 10 clean pairs, its CI contains 1.00);
(4) no COLLISION. Not reportable (WEAK, exit 3, rerun): a B/A figure with < 10 clean pairs or a CI wider than 0.10, an A/A figure with < 10 clean pairs or a CI that excludes 1.00, or a COLLISION. Otherwise DO NOT SHIP."""
import glob, json, os, re, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); AB = os.path.join(H, "../../tools/ab.py"); NOISE = os.environ.get("SCORE_NOISE") or os.path.expanduser("~/build-scratch/laptop_noise.jsonl")  # SCORE_NOISE=none: tests with synthetic rounds only
O = os.path.abspath(sys.argv[1]); D = os.path.join(O, "ab")
POINT = ["sql_by_id_first_us"]; GUARD = ["lookup_by_key_us", "range_1000_rows_us", "cypher_2hop_count_us"]; FIGS = POINT + GUARD
runs = {}  # (arm, k) -> (values, meta)
for meta in glob.glob(f"{D}/pc.*.meta"):
    p = os.path.basename(meta)[:-5].split(".")
    if len(p) != 3 or not p[2].isdigit(): continue
    arm, k = p[1], int(p[2]); f = meta[:-5] + ".txt"
    if not os.path.exists(f): continue
    t = open(f, errors="replace").read()
    if not re.search(r"^CHECK ok pointcall\s*$", t, re.M): continue
    runs[(arm, k)] = ({m.group(1): float(m.group(2)) for m in re.finditer(r"^RESULT (\w+) (\S+) \S+", t, re.M)}, json.load(open(meta)))
weak, raw, res = [], [], {}  # res[(pair, figure)] = (clean pairs, median, lo, hi, collision)
md = ["# ab.py score: the call path of a native point read, the matched native wheel against it + the PR's Python files\n",
      "ab.py --noise, ABBA, round 0 dropped. Ratio compared-arm / A, < 1 means the compared arm is faster (us per operation). The Z rows are the A/A control (A again). point = decides the verdict; guard = must not get slower.\n",
      "| pair | figure | role | clean pairs | median ratio | 95% CI | ab.py verdict |", "|---|---|---|---|---|---|---|"]
for pair, label in (("B", "B (PR) / A"), ("Z", "Z (A again) / A: A/A")):
    for name in FIGS:
        rows = [{"round": k, "arm": "A" if a == "A" else "B", "value": vals[name], **meta} for (a, k), (vals, meta) in sorted(runs.items(), key=lambda kv: (kv[0][1], kv[0][0])) if a in ("A", pair) and name in vals]
        if not rows: continue
        p = f"{D}/fig-{pair}vA-{name}.jsonl"; open(p, "w").write("\n".join(json.dumps(r) for r in rows) + "\n")
        out = subprocess.run([sys.executable, AB, p] + ([] if NOISE == "none" else ["--noise", NOISE]), capture_output=True, text=True).stdout
        raw.append(f"== {label} {name}\n{out}")
        n = int((re.search(r"clean pairs (\d+)", out) or [0, 0])[1]); med = re.search(r"median ratio B vs A ([\d.]+)  95% CI \[([\d.]+), ([\d.]+)\]", out)
        ver = (re.search(r"VERDICT: (.*)", out) or [0, "none"])[1]; coll = "COLLISION:" in out
        res[(pair, name)] = (n, float(med.group(1)) if med else None, float(med.group(2)) if med else None, float(med.group(3)) if med else None, coll)
        md.append(f"| {label} | {name} | {'point' if name in POINT else 'guard'} | {n} | {med.group(1) if med else '-'} | {'[%s, %s]' % (med.group(2), med.group(3)) if med else '-'} | {ver} |")
        if coll: weak.append(f"{label} {name}: COLLISION (another timed job overlapped; tools/ab.py)")
fails, shipping = [], True
for name in FIGS:
    b, z = res.get(("B", name)), res.get(("Z", name))
    if b is None or b[0] < 10: weak.append(f"B/A {name}: {b[0] if b else 0} clean pairs (need 10)")
    elif b[3] - b[2] > 0.10: weak.append(f"B/A {name}: CI wider than 0.10 ([{b[2]}, {b[3]}])")
    if z is None or z[0] < 10: weak.append(f"A/A {name}: {z[0] if z else 0} clean pairs (need 10)")
    elif not (z[2] <= 1.0 <= z[3]): weak.append(f"A/A {name} not clean: CI [{z[2]}, {z[3]}] excludes 1.00 (arm position or machine bias)")
    if b and b[3] is not None:
        if name in POINT and not b[3] < 0.95: fails.append(f"{name}: upper CI end {b[3]} is not below 0.95"); shipping = False
        if b[2] > 1.03: fails.append(f"{name}: lower CI end {b[2]} is above 1.03 (slower)"); shipping = False
md += ["", "## Verdict by the rule (generated)", "",
       "Rule (README.md, written before any timed run): SHIP when sql_by_id_first_us has a B/A upper CI end < 0.95, no figure has a B/A lower CI end > 1.03, the A/A control is clean on all four figures (>= 10 clean pairs, CI contains 1.00) and there is no COLLISION. Otherwise DO NOT SHIP; a weak result is rerun, never reported.", ""]
if weak: md.append("- VERDICT: none, the result is WEAK (rerun)")
else: md.append("- VERDICT: **SHIP**" if shipping else "- VERDICT: **DO NOT SHIP** (" + "; ".join(fails) + ")")
md.append("\n**Result: " + ("WEAK, not reportable (" + "; ".join(weak) + ")." if weak else "ok (all four B/A figures have >= 10 clean pairs and CI width <= 0.10, all A/A controls are clean).") + "**")
open(f"{O}/ab-score.md", "w").write("\n".join(md) + "\n"); open(f"{O}/ab.txt", "w").write("\n".join(raw)); open(f"{O}/weak.txt", "w").write("".join(w + "\n" for w in weak))
print("\n".join(md)); sys.exit(3 if weak else 0)
