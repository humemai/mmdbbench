#!/usr/bin/env python3
"""REMOVE WHEN: the python-gc-ingest-ab-laptop study is finished. score.py OUTDIR: turns OUTDIR/ab/<kind>.<arm>.<k>.{txt,meta} into per-figure rounds jsonl, runs tools/ab.py --noise on each, writes OUTDIR/ab-score.md (the tables and the
verdict by the README rule), OUTDIR/ab.txt (every ab.py output, '== <kind> <arm> vs A (<label>) <figure>' blocks: night_score.sh reads it) and OUTDIR/weak.txt (one line per weakness; empty = not weak). Pattern of
../native-commitsize-ab-laptop-20261025/score.py. The default arm is labelled A in ab.py's input, the compared arm B (ab.py: ratio second/first = compared/A, < 1 = the compared arm is faster / smaller).
Pairs per wheel (kind jvm | native): B (gc.disable() around the call) vs A, C (library-side pause) vs A, Z (the default again) vs A = the A/A control.
Figures per pair: docs_insert_s (GATE 1: time inside insert_many), docs_load_s (GATE 2: the whole slice loop, row building included), docs_peak_rss_mib (trade-off gate). Informational, raw medians per arm: docs_gc_s, docs_gc_insert_s, docs_gc_build_s.
RULE (README.md, written before any timed run). A candidate (B or C) of a wheel PASSES when ALL hold: (1) insert wall: >= 10 clean pairs and the 95% CI upper bound of the candidate/A ratio <= 0.95;
(2) load wall: >= 10 clean pairs and the CI upper bound of candidate/A <= 1.00 (the saving is not just moved out of the call); (3) peak RSS: CI upper bound of candidate/A <= 1.10; (4) the A/A control Z/A on BOTH wall figures has >= 10 clean pairs and
a 95% CI that contains 1.00; (5) no COLLISION. Outcome per wheel: C passes -> ship C there; else B passes -> documentation tip only; else (not weak) -> do not ship; weak -> inconclusive: rerun, never report.
WEAK (exit 3): a candidate insert-wall figure with < 10 clean pairs or a CI wider than 0.10, a candidate load or RSS figure with < 10 clean pairs, a candidate RSS figure whose CI is wider than 0.20 with its upper end above the gate (unresolved noise), an A/A control with < 10 clean pairs or a CI that excludes 1.00, a COLLISION. Exit 0 otherwise."""
import glob, json, os, re, statistics, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); AB = os.path.join(H, "../../tools/ab.py"); NOISE = os.environ.get("SCORE_NOISE") or os.path.expanduser("~/build-scratch/laptop_noise.jsonl")  # SCORE_NOISE=none: no noise log (tests with synthetic rounds only)
O = os.path.abspath(sys.argv[1]); D = os.path.join(O, "ab")
BAR_INSERT, BAR_LOAD, BAR_RSS = 0.95, 1.00, 1.10
PAIRS = [("B", "B: gc.disable() around the call"), ("C", "C: library-side pause"), ("Z", "Z: A/A control")]
INS, LOAD, RSS = "docs_insert_s", "docs_load_s", "docs_peak_rss_mib"; INFO = ["docs_gc_s", "docs_gc_insert_s", "docs_gc_build_s"]
runs = {}  # (kind, arm, k) -> (values, meta)
for meta in glob.glob(f"{D}/*.meta"):
    p = os.path.basename(meta)[:-5].split(".")
    if len(p) != 3 or not p[2].isdigit(): continue
    kd, arm, k = p[0], p[1], int(p[2]); f = meta[:-5] + ".txt"
    if not os.path.exists(f): continue
    t = open(f, errors="replace").read()
    if not re.search(r"^CHECK ok docs\s*$", t, re.M): continue
    runs[(kd, arm, k)] = ({m.group(1): float(m.group(2)) for m in re.finditer(r"^RESULT (\w+) (\S+) \S+", t, re.M)}, json.load(open(meta)))
KINDS = tuple(k for k in ("jvm", "native") if any(w == k for (w, _, _) in runs))   # only the wheels that ran (run_ab.sh KINDS: jvm by default)
weak, raw, res = [], [], {}
if not KINDS: weak.append("no finished run with CHECK ok")  # res[(kind, arm, figure)] = (clean pairs, median, lo, hi, collision)
md = ["# ab.py score: the Python cyclic GC during insert_many (500,000 dict rows, slices of 100,000)\n",
      "ab.py --noise, ABBA, round 0 dropped. Ratio compared-arm / default-arm (A), < 1 means the compared arm is faster (time figures) or smaller (peak RSS). gate = the figure feeds the rule. The Z rows are the A/A control (the default again).\n",
      "| wheel | compared arm | figure | gate | clean pairs | median ratio | 95% CI | verdict |", "|---|---|---|---|---|---|---|---|"]
for kd in KINDS:
    for arm, label in PAIRS:
        for name in (INS, LOAD, RSS):
            rows = []
            for (w, a, k), (vals, meta) in sorted(runs.items(), key=lambda kv: (kv[0][2], kv[0][1])):
                if w == kd and a in ("A", arm) and name in vals: rows.append({"round": k, "arm": "A" if a == "A" else "B", "value": vals[name], **meta})
            if not rows: continue
            p = f"{D}/fig-{kd}-{arm}vA-{name}.jsonl"; open(p, "w").write("\n".join(json.dumps(r) for r in rows) + "\n")
            out = subprocess.run([sys.executable, AB, p] + ([] if NOISE == "none" else ["--noise", NOISE]), capture_output=True, text=True).stdout
            raw.append(f"== {kd} {arm} vs A ({label}) {name}\n{out}")
            n = int((re.search(r"clean pairs (\d+)", out) or [0, 0])[1]); med = re.search(r"median ratio B vs A ([\d.]+)  95% CI \[([\d.]+), ([\d.]+)\]", out)
            ver = (re.search(r"VERDICT: (.*)", out) or [0, "none"])[1]; coll = "COLLISION:" in out
            res[(kd, arm, name)] = (n, float(med.group(1)) if med else None, float(med.group(2)) if med else None, float(med.group(3)) if med else None, coll)
            md.append(f"| {kd} | {arm} ({label}) | {name} | {'yes' if name != RSS else 'RSS gate'} | {n} | {med.group(1) if med else '-'} | {'[%s, %s]' % (med.group(2), med.group(3)) if med else '-'} | {ver} |")
            if coll and name == INS: weak.append(f"{kd} {arm} {name}: COLLISION (another timed job overlapped; tools/ab.py)")
md += ["", "## Raw medians per arm (rounds >= 1; min-max in brackets; GC figures are informational)", "",
       "| wheel | arm | runs | insert s | load s | peak RSS MiB | Python GC s (all) | GC s inside insert_many | GC s while building rows | GC share of insert wall % |", "|---|---|---|---|---|---|---|---|---|---|"]
def med(kd, arm, name):
    v = [vals[name] for (w, a, k), (vals, _) in runs.items() if w == kd and a == arm and k >= 1 and name in vals]
    return (statistics.median(v), min(v), max(v), len(v)) if v else None
fmt = lambda m, d=2: "n/a" if m is None else f"{m[0]:.{d}f} [{m[1]:.{d}f}-{m[2]:.{d}f}]"
for kd in KINDS:
    for arm in "ABCZ":
        mi = med(kd, arm, INS)
        if mi is None: continue
        gi = med(kd, arm, "docs_gc_insert_s"); share = (gi[0] / mi[0] * 100) if gi else None
        md.append(f"| {kd} | {arm} | {mi[3]} | {fmt(mi)} | {fmt(med(kd, arm, LOAD))} | {fmt(med(kd, arm, RSS), 0)} | {fmt(med(kd, arm, 'docs_gc_s'), 3)} | {fmt(gi, 3)} | {fmt(med(kd, arm, 'docs_gc_build_s'), 3)} | {'%.1f' % share if share is not None else 'n/a'} |")
md += ["", "## Verdict by the rule (generated)", "",
       f"Rule (README.md, written before any timed run): a candidate passes when (1) insert wall candidate/A: >= 10 clean pairs and the 95% CI upper bound <= {BAR_INSERT:.2f}; (2) load wall: >= 10 clean pairs and the CI upper bound <= {BAR_LOAD:.2f}; "
       f"(3) peak RSS CI upper bound <= {BAR_RSS:.2f}; (4) the A/A control on both wall figures has >= 10 clean pairs and its CI contains 1.00; (5) no COLLISION. C passes -> ship C on that wheel; else B passes -> documentation tip only; else do not ship.", "",
       "| wheel | candidate | insert pairs, CI | 1 insert | load CI | 2 load | RSS CI | 3 RSS | A/A (insert, load) | 4 A/A | result |", "|---|---|---|---|---|---|---|---|---|---|---|"]
outcome = {}
cf = lambda r: "-" if not r or r[2] is None else "[%.3f, %.3f]" % (r[2], r[3])
for kd in KINDS:
    ai, al = res.get((kd, "Z", INS)), res.get((kd, "Z", LOAD))
    def clean(r): return bool(r and r[0] >= 10 and r[2] is not None and r[2] <= 1.0 <= r[3])
    aa_ok = clean(ai) and clean(al)
    for nm, r in (("insert", ai), ("load", al)):
        if r is None or r[0] < 10: weak.append(f"{kd} A/A control ({nm}): {r[0] if r else 0} clean pairs (need 10)")
        elif not clean(r): weak.append(f"{kd} A/A control ({nm}) not clean: CI [{r[2]}, {r[3]}] excludes 1.00 (the arms' positions or the machine bias the ratio)")
    passed = []
    for arm in ("B", "C"):
        wi, wl, rr = res.get((kd, arm, INS)), res.get((kd, arm, LOAD)), res.get((kd, arm, RSS))
        c1 = bool(wi and wi[0] >= 10 and wi[3] is not None and wi[3] <= BAR_INSERT); c2 = bool(wl and wl[0] >= 10 and wl[3] is not None and wl[3] <= BAR_LOAD); c3 = bool(rr and rr[0] >= 10 and rr[3] is not None and rr[3] <= BAR_RSS)
        coll = any(res.get((kd, x, n), (0, 0, 0, 0, False))[4] for x in ("B", "C", "Z") for n in (INS, LOAD, RSS))
        if wi is None or wi[0] < 10: weak.append(f"{kd} {arm}: {wi[0] if wi else 0} clean pairs on the insert wall (need 10)")
        elif wi[3] - wi[2] > 0.10: weak.append(f"{kd} {arm}: insert-wall CI wider than 0.10 ([{wi[2]}, {wi[3]}])")
        if wl is None or wl[0] < 10: weak.append(f"{kd} {arm}: {wl[0] if wl else 0} clean pairs on the load wall (need 10)")
        if rr is None or rr[0] < 10: weak.append(f"{kd} {arm}: {rr[0] if rr else 0} clean pairs on peak RSS (need 10)")
        elif rr[3] > BAR_RSS and rr[3] - rr[2] > 0.20: weak.append(f"{kd} {arm}: peak-RSS gate unresolved (CI [{rr[2]}, {rr[3]}] wider than 0.20 and above {BAR_RSS:.2f}: noise, not a verdict)")
        ok = c1 and c2 and c3 and aa_ok and not coll
        if ok: passed.append(arm)
        md.append(f"| {kd} | {arm} | {wi[0] if wi else 0}, {cf(wi)} | {'pass' if c1 else 'FAIL'} | {cf(wl)} | {'pass' if c2 else 'FAIL'} | {cf(rr)} | {'pass' if c3 else 'FAIL'} | {ai[0] if ai else 0} {cf(ai)}; {al[0] if al else 0} {cf(al)} | {'clean' if aa_ok else 'NOT clean'} | {'**PASS**' if ok else 'fail'} |")
    outcome[kd] = passed
md.append("")
for kd in KINDS:
    p = outcome[kd]
    md.append(f"- {kd} wheel: " + ("ship C (library-side pause in insert_many; the README's semantic risk applies)." if "C" in p else "documentation tip only (B: gc.disable() around insert_many); C did not pass." if "B" in p else "do not ship (neither candidate passed)."))
md.append("\n**Result: " + ("WEAK, not reportable: rerun (" + "; ".join(weak) + ")." if weak else "ok (every candidate insert-wall figure has >= 10 clean pairs and a CI width <= 0.10, the A/A controls are clean).") + "**")
open(f"{O}/ab-score.md", "w").write("\n".join(md) + "\n"); open(f"{O}/ab.txt", "w").write("\n".join(raw)); open(f"{O}/weak.txt", "w").write("".join(w + "\n" for w in weak))
print("\n".join(md)); sys.exit(3 if weak else 0)
