#!/usr/bin/env python3
"""REMOVE WHEN: the native-timeseries-binary-ab-laptop-20261104 study is finished. score.py OUTDIR: OUTDIR/ab/tsb.<arm>.<k>.{txt,meta} -> per-figure rounds jsonl -> tools/ab.py --noise -> OUTDIR/ab-score.md (tables + the verdict by the README rule),
OUTDIR/ab.txt ('== <arm> vs A <figure>' blocks; night_score.sh reads it), OUTDIR/weak.txt (one line per weakness; empty = not weak). Pattern of ../insert-many-temporal-ab-laptop-20261104/score.py.
Pairs: B (the PR's CI wheel) vs A (main's CI wheel), Z (A again) vs A = the A/A control. The shipped-today arm is labelled A in ab.py's input, the compared arm B: ratio B/A < 1 = the compared arm is faster (the *_load_s figures) or smaller (peak_rss_mib).
RULE (README.md, written before any timed run). Gating figure: ts_ingest_wall_s (the whole ingest of the l4 lane's chunk shape, wait_completion included). Control: doc_insert_s (a plain document insert; the two wheels differ in libarcadedb.so, so it says whether the library alone moves the numbers). Reported: append_calls_s, prep_s, wait_s, peak_rss_mib.
SHIP when the gating figure's 95% CI upper end of B/A is < 0.90 AND the control's 95% CI of B/A lies inside [0.97, 1.03]. DROP when the gating figure's CI lower end is > 1.00. Otherwise GRAY. Evaluable (not weak) = the gating figure and the control have >= 10 clean pairs, the gating CI is no wider than 0.10, the A/A control (Z/A) of both has >= 10 clean pairs and a CI containing 1.00, and no COLLISION. Not evaluable: WEAK (exit 3: rerun, never report)."""
import glob, json, os, re, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); AB = os.path.join(H, "../../tools/ab.py"); NOISE = os.environ.get("SCORE_NOISE") or os.path.expanduser("~/build-scratch/laptop_noise.jsonl")  # SCORE_NOISE=none: synthetic rounds only
O = os.path.abspath(sys.argv[1]); D = os.path.join(O, "ab"); PAIRS = [("B", "PR 234"), ("Z", "A/A")]
GATING = ["ts_ingest_wall_s"]; CONTROL = "doc_insert_s"; FIG = GATING + [CONTROL, "append_calls_s", "prep_s", "wait_s", "peak_rss_mib"]; SHIP_UPPER = 0.90
runs = {}
for meta in glob.glob(f"{D}/*.meta"):
    p = os.path.basename(meta)[:-5].split(".")
    if len(p) != 3 or not p[2].isdigit() or p[0] != "tsb": continue  # was "gbv" (copied from the gbv study): every run was skipped (2026-11-04)
    arm, k = p[1], int(p[2]); f = meta[:-5] + ".txt"
    if not os.path.exists(f): continue
    t = open(f, errors="replace").read()
    if not re.search(r"^CHECK ok tsbinary\s*$", t, re.M): continue
    runs[(arm, k)] = ({m.group(1): float(m.group(2)) for m in re.finditer(r"^RESULT (\w+) (\S+) \S+", t, re.M)}, json.load(open(meta)))
if not runs:  # 2026-11-04: zero readable runs is an error, never a WEAK (a wrong file prefix made every round look missing)
    sys.exit(f"score.py: no tsb.<arm>.<k>.txt with CHECK ok under {D}: wrong folder or prefix")
weak, raw, res = [], [], {}
md = ["# ab.py score: native append_samples binary columns, main CI wheel vs PR 234 CI wheel\n", "ab.py --noise, ABBA, round 0 dropped. Ratio compared arm / shipped arm (A): < 1 means the compared arm is faster (timed figures) or smaller (peak_rss_mib). Z rows = the A/A control (A again).\n",
      "| compared arm | figure | role | clean pairs | median ratio | 95% CI | verdict |", "|---|---|---|---|---|---|---|"]
for arm, label in PAIRS:
    for name in FIG:
        rows = [{"round": k, "arm": "A" if a == "A" else "B", "value": vals[name], **meta} for (a, k), (vals, meta) in sorted(runs.items(), key=lambda kv: (kv[0][1], kv[0][0])) if a in ("A", arm) and name in vals]
        if not rows: continue
        p = f"{D}/fig-{arm}vA-{name}.jsonl"; open(p, "w").write("\n".join(json.dumps(r) for r in rows) + "\n")
        out = subprocess.run([sys.executable, AB, p] + ([] if NOISE == "none" else ["--noise", NOISE]), capture_output=True, text=True).stdout
        raw.append(f"== {arm} vs A ({label}) {name}\n{out}")
        n = int((re.search(r"clean pairs (\d+)", out) or [0, 0])[1]); med = re.search(r"median ratio B vs A ([\d.]+)  95% CI \[([\d.]+), ([\d.]+)\]", out)
        ver = (re.search(r"VERDICT: (.*)", out) or [0, "none"])[1]; coll = "COLLISION:" in out
        res[(arm, name)] = (n, float(med.group(1)) if med else None, float(med.group(2)) if med else None, float(med.group(3)) if med else None, coll)
        role = "gating" if name in GATING else "control" if name == CONTROL else "reported"
        md.append(f"| {arm} ({label}) | {name} | {role} | {n} | {med.group(1) if med else '-'} | {'[%s, %s]' % (med.group(2), med.group(3)) if med else '-'} | {ver} |")
        if coll and name in GATING + [CONTROL]: weak.append(f"{arm} {name}: COLLISION (another timed job overlapped; tools/ab.py)")
for name in GATING + [CONTROL]:
    b = res.get(("B", name)); z = res.get(("Z", name))
    if b is None or b[0] < 10: weak.append(f"B/A {name}: {b[0] if b else 0} clean pairs (need 10)")
    elif name in GATING and b[3] - b[2] > 0.10: weak.append(f"B/A {name}: CI wider than 0.10 ([{b[2]}, {b[3]}])")
    if z is None or z[0] < 10: weak.append(f"A/A {name}: {z[0] if z else 0} clean pairs (need 10)")
    elif not (z[2] <= 1.0 <= z[3]): weak.append(f"A/A {name} not clean: CI [{z[2]}, {z[3]}] excludes 1.00")
gate = [res.get(("B", n)) for n in GATING]; ctl = res.get(("B", CONTROL))
have = all(g is not None and g[2] is not None for g in gate) and ctl is not None and ctl[2] is not None
ship_g = have and all(g[3] < SHIP_UPPER for g in gate); drop_g = have and any(g[2] > 1.00 for g in gate); ctl_in = bool(have and 0.97 <= ctl[2] and ctl[3] <= 1.03)
if weak or not have: result = "WEAK (no verdict)"
elif drop_g: result = "DROP"
elif ship_g and ctl_in: result = "SHIP"
else: result = "GRAY"
md += ["", "## Verdict by the rule (generated)", "", "Rule (README.md, written before any timed run): SHIP if every gating figure's B/A CI upper end < 0.90 and the control's B/A CI lies inside [0.97, 1.03]; DROP if any gating figure's CI lower end > 1.00; else GRAY. WEAK (not evaluable) = rerun.", "",
       "| figure | role | B/A median | 95% CI | test | result |", "|---|---|---|---|---|---|"]
for n in GATING:
    g = res.get(("B", n))
    md.append(f"| {n} | gating | {g[1] if g and g[1] is not None else '-'} | {'[%.3f, %.3f]' % (g[2], g[3]) if g and g[2] is not None else '-'} | upper < 0.90: {'pass' if g and g[3] is not None and g[3] < SHIP_UPPER else 'no'}; lower > 1.00: {'yes' if g and g[2] is not None and g[2] > 1.00 else 'no'} | |")
md.append(f"| {CONTROL} | control | {ctl[1] if ctl and ctl[1] is not None else '-'} | {'[%.3f, %.3f]' % (ctl[2], ctl[3]) if ctl and ctl[2] is not None else '-'} | inside [0.97, 1.03]: {'yes' if ctl_in else 'no'} | **{result}** |")
md += ["", "**Result: " + (f"WEAK, not reportable ({'; '.join(weak)})." if weak else f"{result}" + (" (every figure has >= 10 clean pairs, gating CI widths <= 0.10, the A/A controls are clean)." if have else " (a figure is missing).")) + "**"]
open(f"{O}/ab-score.md", "w").write("\n".join(md) + "\n"); open(f"{O}/ab.txt", "w").write("\n".join(raw)); open(f"{O}/weak.txt", "w").write("".join(x + "\n" for x in weak))
print("\n".join(md)); sys.exit(3 if weak else 0)
