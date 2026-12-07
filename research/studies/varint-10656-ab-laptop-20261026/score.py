#!/usr/bin/env python3
"""REMOVE WHEN: the upstream PR for ArcadeData/arcadedb#10656 is merged or withdrawn (study varint-10656-ab-laptop-20261026).
score.py OUTDIR: turns OUTDIR/ab/<fam>.<arm>.<k>.{txt,meta} into per-figure rounds jsonl, runs tools/ab.py --noise on each, writes OUTDIR/ab-score.md (tables + verdict by the README rule), OUTDIR/ab.txt (every ab.py output),
OUTDIR/weak.txt (one line per weakness; empty = not weak). Last line printed: `ok` or `WEAK: ...`; exit 3 when weak, 0 otherwise. Pattern of ../jvm-commitsize-ab-laptop-20261026/score.py.
Arms: A = main, B = main + the fix, Z = main again (A/A control). ab.py input: arm A as "A", the compared arm (B, or Z for the control) as "B": ratio compared/A, < 1 = the compared arm is faster.
Families: g1 (JDK 25, default G1) and ser (JDK 21, Serial, -Xmn48m). Figures: wall_ms of five phases (sql_filter_scan, iterate_all = GATING, index_lookup, graph_walk, sql_2hop); info only: alloc_mb of every phase, gc_ms/gc_n of iterate_all.
RULE (README.md, written before any timed run):
  weak (not reportable, rerun) when: any B/A wall figure has < 10 clean pairs or a 95% CI wider than 0.10; the A/A control of iterate_all (Z/A) has < 10 clean pairs in a family or its CI excludes 1.00; any COLLISION; a run lacks `CHECK ok varint`.
  else the verdict: PR WITH A WALL CLAIM when iterate_all B/A has CI upper bound < 1.00 in at least one family AND no phase of either family has an upper bound > 1.02;
  NO PR AS IT STANDS when some phase has an upper bound > 1.02 (a possible slowdown; the table says where); otherwise ALLOCATION ONLY (every iterate_all CI includes 1.00 or lies above it, no phase above 1.02): the PR claim is allocation only, no measurable wall effect."""
import glob, json, os, re, statistics, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); AB = os.path.join(H, "../../tools/ab.py"); NOISE = os.environ.get("SCORE_NOISE") or os.path.expanduser("~/build-scratch/laptop_noise.jsonl")  # SCORE_NOISE=none: no noise log (synthetic tests)
O = os.path.abspath(sys.argv[1]); D = os.path.join(O, "ab")
FAMS = [("g1", "JDK 25, G1 default"), ("ser", "JDK 21, Serial, -Xmn48m")]; PHASES = ["sql_filter_scan", "iterate_all", "index_lookup", "graph_walk", "sql_2hop"]; GATE = "iterate_all"
PAIRS = [("B", "fix"), ("Z", "A/A")]
runs = {}  # (fam, arm, k) -> ({phase: {wall_ms, alloc_mb, gc_ms, gc_n}}, meta)
for meta in glob.glob(f"{D}/*.meta"):
    p = os.path.basename(meta)[:-5].split(".")
    if len(p) != 3 or not p[2].isdigit(): continue
    fam, arm, k = p[0], p[1], int(p[2]); f = meta[:-5] + ".txt"
    if not os.path.exists(f): continue
    t = open(f, errors="replace").read()
    if not re.search(r"^CHECK ok varint\s*$", t, re.M): continue
    ph = {m.group(1): {"wall_ms": float(m.group(2)), "alloc_mb": float(m.group(3)), "gc_ms": float(m.group(4)), "gc_n": float(m.group(5))}
          for m in re.finditer(r"^RESULT (\w+) wall_ms ([\d.]+) alloc_mb ([\d.]+) gc_ms (\d+) gc_n (\d+) ", t, re.M)}
    if all(x in ph for x in PHASES): runs[(fam, arm, k)] = (ph, json.load(open(meta)))
weak, raw, res = [], [], {}  # res[(fam, arm, phase)] = (clean pairs, median, lo, hi, collision, text)
md = ["# ab.py score: #10656 varint reads, wall time\n", "ab.py --noise, ABBA, round 0 dropped. Ratio compared-arm / A, < 1 = the compared arm is faster. gate = the figure that decides the PR claim (iterate_all). Z rows = A/A control (the base jar again).\n",
      "| family | compared | phase | gate | clean pairs | median ratio | 95% CI | width | verdict |", "|---|---|---|---|---|---|---|---|---|"]
for fam, flabel in FAMS:
    for arm, label in PAIRS:
        for ph in PHASES:
            rows = [{"round": k, "arm": "A" if a == "A" else "B", "value": v[ph]["wall_ms"], **meta} for (fm, a, k), (v, meta) in sorted(runs.items(), key=lambda kv: (kv[0][2], kv[0][1])) if fm == fam and a in ("A", arm)]
            if not rows: continue
            p = f"{D}/fig-{fam}-{arm}vA-{ph}.jsonl"; open(p, "w").write("\n".join(json.dumps(r) for r in rows) + "\n")
            out = subprocess.run([sys.executable, AB, p] + ([] if NOISE == "none" else ["--noise", NOISE]), capture_output=True, text=True).stdout
            raw.append(f"== {fam} {arm} vs A ({label}) {ph}\n{out}")
            n = int((re.search(r"clean pairs (\d+)", out) or [0, 0])[1]); med = re.search(r"median ratio B vs A ([\d.]+)  95% CI \[([\d.]+), ([\d.]+)\]", out)
            ver = (re.search(r"VERDICT: (.*)", out) or [0, "none"])[1]; coll = "COLLISION:" in out
            res[(fam, arm, ph)] = (n, float(med.group(1)) if med else None, float(med.group(2)) if med else None, float(med.group(3)) if med else None, coll)
            w = (float(med.group(3)) - float(med.group(2))) if med else None
            md.append(f"| {fam} | {arm} ({label}) | {ph} | {'yes' if ph == GATE else ''} | {n} | {med.group(1) if med else '-'} | {'[%s, %s]' % (med.group(2), med.group(3)) if med else '-'} | {'%.3f' % w if w is not None else '-'} | {ver} |")
            if coll: weak.append(f"{fam} {arm} {ph}: COLLISION (another timed job overlapped; tools/ab.py)")
# info: allocation and GC per arm (deterministic or nearly so; medians over rounds >= 1)
md += ["", "## Allocation and GC (information; median over rounds 1.., per run)", "", "| family | phase | alloc MB A | alloc MB B | B/A | wall ms A (median) | wall ms B (median) | gc ms A | gc ms B | gc n A | gc n B |", "|---|---|---|---|---|---|---|---|---|---|---|"]
def med(fam, arm, ph, key):
    v = [x[ph][key] for (fm, a, k), (x, _) in runs.items() if fm == fam and a == arm and k >= 1]
    return statistics.median(v) if v else None
for fam, _ in FAMS:
    for ph in PHASES:
        aa, ab_ = med(fam, "A", ph, "alloc_mb"), med(fam, "B", ph, "alloc_mb")
        f = lambda x, fmt="%.1f": fmt % x if x is not None else "-"
        md.append(f"| {fam} | {ph} | {f(aa)} | {f(ab_)} | {f(ab_ / aa if aa and ab_ else None, '%.3f')} | {f(med(fam, 'A', ph, 'wall_ms'), '%.0f')} | {f(med(fam, 'B', ph, 'wall_ms'), '%.0f')} | {f(med(fam, 'A', ph, 'gc_ms'), '%.0f')} | {f(med(fam, 'B', ph, 'gc_ms'), '%.0f')} | {f(med(fam, 'A', ph, 'gc_n'), '%.0f')} | {f(med(fam, 'B', ph, 'gc_n'), '%.0f')} |")
# the rule
gate_pass, harm, aa_notes = [], [], []
for fam, flabel in FAMS:
    aa = res.get((fam, "Z", GATE))
    if aa is None or aa[0] < 10: weak.append(f"{fam} A/A control (iterate_all): {aa[0] if aa else 0} clean pairs (need 10)")
    elif aa[2] is None or not (aa[2] <= 1.0 <= aa[3]): weak.append(f"{fam} A/A control (iterate_all) not clean: CI [{aa[2]}, {aa[3]}] excludes 1.00 (the arms' positions or the machine bias the ratio)")
    for ph in PHASES:
        b = res.get((fam, "B", ph)); z = res.get((fam, "Z", ph))
        if b is None or b[0] < 10: weak.append(f"{fam} {ph}: {b[0] if b else 0} clean pairs on B/A (need 10)"); continue
        if b[3] is None: weak.append(f"{fam} {ph}: no B/A interval"); continue
        if b[3] - b[2] > 0.10: weak.append(f"{fam} {ph}: B/A CI wider than 0.10 ([{b[2]}, {b[3]}])")
        if ph == GATE and b[3] < 1.00: gate_pass.append((fam, b))
        if b[3] > 1.02: harm.append((fam, ph, b))
        if ph != GATE and z and z[0] >= 10 and z[2] is not None and not (z[2] <= 1.0 <= z[3]): aa_notes.append(f"{fam} {ph}: A/A CI [{z[2]}, {z[3]}] excludes 1.00 (caution for this phase, not a weakness by the rule)")
for fam, flabel in FAMS:  # a run that lacked its CHECK is not in `runs`: count the arms per round
    have = {k for (fm, a, k) in runs if fm == fam}
    allk = {int(os.path.basename(m)[:-5].split(".")[2]) for m in glob.glob(f"{D}/{fam}.*.*.meta")}
    if allk - {k for k in have if all((fam, a, k) in runs for a in "ABZ")}: weak.append(f"{fam}: round(s) {sorted(allk - {k for k in have if all((fam, a, k) in runs for a in 'ABZ')})} have an arm without CHECK ok varint (void)")
if weak: verdict = "NOT REPORTABLE (weak): rerun with OUT=ab2; no claim."
elif harm: verdict = "NO PR AS IT STANDS: " + "; ".join(f"{f} {p} upper bound {b[3]} > 1.02 (median {b[1]})" for f, p, b in harm) + "."
elif gate_pass: verdict = "PR WITH A WALL CLAIM: iterate_all B/A " + "; ".join(f"{f} median {b[1]} CI [{b[2]}, {b[3]}]" for f, b in gate_pass) + " (upper bound < 1.00); no phase above 1.02."
else: verdict = "ALLOCATION ONLY: every iterate_all CI includes 1.00 (or lies above it) and no phase has an upper bound > 1.02; the PR claim is allocation only, no measurable wall effect (quote the intervals)."
md += ["", "## Verdict by the rule (generated)", "", verdict, ""] + ([f"- {x}" for x in aa_notes] if aa_notes else [])
md.append("\n**Result: " + ("WEAK, not reportable (" + "; ".join(weak) + ")." if weak else "ok.") + "**")
open(f"{O}/ab-score.md", "w").write("\n".join(md) + "\n"); open(f"{O}/ab.txt", "w").write("\n".join(raw)); open(f"{O}/weak.txt", "w").write("".join(w + "\n" for w in weak))
print("\n".join(md)); print("WEAK: " + "; ".join(weak) if weak else "ok"); sys.exit(3 if weak else 0)
