#!/usr/bin/env python3
"""REMOVE WHEN: the upstream PRs #10682 and #10681 are merged or withdrawn and the numbers are in them (engine-alloc-prs-ab-laptop-20261026).
score.py OUTDIR: turns OUTDIR/ab/<family>.<arm>.<k>.{txt,meta} into per-figure rounds jsonl, runs tools/ab.py --noise on each, writes OUTDIR/ab-score.md (tables + verdict by the README rule),
OUTDIR/ab.txt (every ab.py output, '== <family> <arm> vs A <figure>' blocks: night_score.sh reads it) and OUTDIR/weak.txt (one line per weakness; empty = not weak). Exit 0 = reportable, 3 = weak (run_ab.sh adds rounds up to the cap).
Families: g1 (JDK 25, G1 default, -Xmx4g) and ser (JDK 21, -XX:+UseSerialGC -Xmn48m, -Xmx3g). Arms: A = upstream main 9b7cd9a5eb, B = PR #10682, C = PR #10681, D = B+C merged, Z = A again (A/A). Ratio = arm / A, < 1 = the arm is faster / allocates less.
GATING wall figures (one per workload): w1_insert_ms (300k unique-key inserts), w2_scan_ms (count + projection + iterateType scans), w3_lookup_ms (present + absent point lookups). Reported wall figures: the parts of those and setup_load_ms.
Allocation (thread allocated bytes per row / lookup) is deterministic: the median of the per-round ratios and its min-max over the rounds are reported, no CI.
RULE (README.md, written before any timed run): see CLAIMS below. A claim 'faster' needs, in the families counted (both; or the one that passes, stated), >= 10 clean pairs, CI width <= 0.10 and the upper CI bound of the median per-round ratio < 1.00.
Non-regression: the upper bound of every other gating figure of that PR <= 1.02. WEAK (exit 3): a gating figure of B or C (or D: pairs only) with < 10 clean pairs or a CI wider than 0.10, an A/A control (Z) with < 10 clean pairs or a CI that excludes 1.00,
a COLLISION, runs of one family that did not get the same heap, an allocation ratio whose min-max over the rounds is wider than 0.02 (not deterministic)."""
import glob, json, os, re, statistics, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); AB = os.path.join(H, "../../tools/ab.py")
NOISE = os.environ.get("SCORE_NOISE") or os.path.expanduser("~/build-scratch/laptop_noise.jsonl")  # SCORE_NOISE=none: no noise log (tests with synthetic rounds only)
O = os.path.abspath(sys.argv[1]); D = os.path.join(O, "ab")
FAMS = [("g1", "JDK 25, G1 default, -Xmx4g (the arcadedb-jvm wheel's collector)"), ("ser", "JDK 21, SerialGC, -Xmn48m, -Xmx3g (the model of the native library)")]
ARMS = [("B", "#10682 (LSM lookups)"), ("C", "#10681 (scan RID)"), ("D", "B+C merged"), ("Z", "A again (A/A)")]
GATE = {"W1": "w1_insert_ms", "W2": "w2_scan_ms", "W3": "w3_lookup_ms"}
REPORTED = ["w2_count_ms", "w2_proj_ms", "w2_iter_ms", "w3_present_ms", "w3_absent_ms", "setup_load_ms"]
ALLOC = {"W1": ["w1_insert_alloc_per_row"], "W2": ["w2_scan_alloc_per_row", "w2_count_alloc_per_row", "w2_proj_alloc_per_row", "w2_iter_alloc_per_row"],
         "W3": ["w3_lookup_alloc_per_lookup", "w3_present_alloc_per_lookup", "w3_absent_alloc_per_lookup"]}
GCFIG = ["w1_insert_gc_ms", "w2_scan_gc_ms", "w3_lookup_gc_ms"]
CLAIMS = {"B": ["W1", "W3"], "C": ["W2"]}  # the workloads on which each PR claims 'faster'; the other gating figures of that PR are non-regression bounds
runs = {}  # (fam, arm, k) -> (values, meta)
for meta in glob.glob(f"{D}/*.meta"):
    p = os.path.basename(meta)[:-5].split(".")
    if len(p) != 3 or not p[2].isdigit(): continue
    fam, arm, k = p[0], p[1], int(p[2]); f = meta[:-5] + ".txt"
    if not os.path.exists(f): continue
    t = open(f, errors="replace").read()
    if not re.search(r"^# exit 0\s*$", t, re.M) or not re.search(r"^CHECK ok lsmscan\s*$", t, re.M): continue
    runs[(fam, arm, k)] = ({m.group(1): float(m.group(2)) for m in re.finditer(r"^RESULT (\w+) (\S+) \S+", t, re.M)}, json.load(open(meta)))
weak, raw, res, md = [], [], {}, []   # res[(fam, arm, fig)] = (clean pairs, median, lo, hi, collision)
for fam, _ in FAMS:
    heaps = sorted({round(v.get("heap_max_mib", 0)) for (f, a, k), (v, m) in runs.items() if f == fam}); bks = sorted({v.get("bucket_indexes", 0) for (f, a, k), (v, m) in runs.items() if f == fam})
    if len(heaps) > 1 or heaps == [0]: weak.append(f"{fam}: the runs did not all get the same JVM heap (heap_max_mib {heaps})")
    if len(bks) > 1: weak.append(f"{fam}: the runs did not all have the same number of bucket indexes ({bks})")
md += ["# ab.py score: engine allocation PRs #10682 (LSM lookups) and #10681 (scan RID)\n",
       "Arms: A = upstream main 9b7cd9a5eb, B = PR #10682 f9a1848199, C = PR #10681 0cb8efb30b, D = B+C merged, Z = A again (the A/A control). ab.py --noise, ABBA arm order, round 0 dropped. Ratio = arm / A, < 1 means the arm is faster (time) or allocates less.\n",
       "| family | arm | figure | gate | clean pairs | median ratio | 95% CI | width | verdict |", "|---|---|---|---|---|---|---|---|---|"]
for fam, fdesc in FAMS:
    for arm, adesc in ARMS:
        for w, name in list(GATE.items()) + [(None, n) for n in REPORTED]:
            rows = []
            for (f, a, k), (vals, meta) in sorted(runs.items(), key=lambda kv: (kv[0][2], kv[0][1])):
                if f == fam and a in ("A", arm) and name in vals: rows.append({"round": k, "arm": "A" if a == "A" else "B", "value": vals[name], "ncores": 2, **meta})
            if not rows: continue
            p = f"{D}/fig-{fam}-{arm}vA-{name}.jsonl"; open(p, "w").write("\n".join(json.dumps(r) for r in rows) + "\n")
            out = subprocess.run([sys.executable, AB, p] + ([] if NOISE == "none" else ["--noise", NOISE]), capture_output=True, text=True).stdout
            raw.append(f"== {fam} {arm} vs A ({adesc}) {name}\n{out}")
            n = int((re.search(r"clean pairs (\d+)", out) or [0, 0])[1]); med = re.search(r"median ratio B vs A ([\d.]+)  95% CI \[([\d.]+), ([\d.]+)\]", out)
            ver = (re.search(r"VERDICT: (.*)", out) or [0, "none"])[1]; coll = "COLLISION:" in out
            res[(fam, arm, name)] = (n, float(med.group(1)) if med else None, float(med.group(2)) if med else None, float(med.group(3)) if med else None, coll)
            if coll and w: weak.append(f"{fam} {arm} {name}: COLLISION (another timed job overlapped; tools/ab.py)")
            wd = (float(med.group(3)) - float(med.group(2))) if med else None
            md.append(f"| {fam} | {arm} ({adesc}) | {name} | {'yes' if w else ''} | {n} | {med.group(1) if med else '-'} | {'[%s, %s]' % (med.group(2), med.group(3)) if med else '-'} | {'%.3f' % wd if wd is not None else '-'} | {ver} |")
# allocation and GC pauses: per-round paired ratios (deterministic or nearly), no CI
md += ["", "## Allocation per row / lookup (thread allocated bytes; median over the kept rounds, ratio = median of the per-round arm/A, [min, max] over rounds)", "",
       "| family | figure | A (bytes per op) | B | C | D | Z | B/A | C/A | D/A | Z/A |", "|---|---|---|---|---|---|---|---|---|---|---|"]
def kept(fam, arm): return {k: v for (f, a, k), (v, m) in runs.items() if f == fam and a == arm and k > 0}
for fam, _ in FAMS:
    for w, names in ALLOC.items():
        for name in names:
            med, rat = {}, {}
            for arm in "ABCDZ":
                vs = [v[name] for v in kept(fam, arm).values() if name in v]
                med[arm] = statistics.median(vs) if vs else None
                if arm != "A":
                    ka, kb = kept(fam, "A"), kept(fam, arm); q = [kb[k][name] / ka[k][name] for k in kb if k in ka and name in kb[k] and name in ka[k] and ka[k][name]]
                    rat[arm] = (statistics.median(q), min(q), max(q)) if q else None
            if med["A"] is None: continue
            if name == ALLOC[w][0]:   # the gating-workload allocation figure must be deterministic across rounds for every arm
                for arm, r in rat.items():
                    if r and r[2] - r[1] > 0.02: weak.append(f"{fam} {name} {arm}/A allocation ratio not deterministic: [{r[1]:.3f}, {r[2]:.3f}] over the rounds")
            md.append(f"| {fam} | {name} | " + " | ".join("%.0f" % med[a] if med[a] is not None else "-" for a in "ABCDZ") + " | " + " | ".join("%.3f [%.3f, %.3f]" % rat[a] if rat.get(a) else "-" for a in "BCDZ") + " |")
md += ["", "## Stop-the-world GC time of the gating phases (ms, median over the kept rounds; information, not a figure of the rule)", "", "| family | figure | A | B | C | D | Z |", "|---|---|---|---|---|---|---|"]
for fam, _ in FAMS:
    for name in GCFIG:
        vals = {a: [v[name] for v in kept(fam, a).values() if name in v] for a in "ABCDZ"}
        if vals["A"]: md.append(f"| {fam} | {name} | " + " | ".join("%.0f" % statistics.median(vals[a]) if vals[a] else "-" for a in "ABCDZ") + " |")
# the rule
md += ["", "## Verdict by the rule (generated)", "", "Rule (README.md, written before any timed run): a PR claims 'faster' on a workload only if the upper CI bound of the median per-round wall ratio is < 1.00 (>= 10 clean pairs, CI width <= 0.10) in BOTH families "
       "('measured: faster by [lo, hi]'), or in ONE family (then the wording names that family and says the other did not show it); a CI containing 1.00 in both is 'no measurable wall effect (allocation only)', quoting both intervals; "
       "a lower bound > 1.00 is 'slower'. Non-regression: the upper bound of the PR's other gating figures <= 1.02 in both families. The A/A controls must have >= 10 clean pairs and a CI containing 1.00.", "",
       "| PR | workload | figure | g1 ratio [CI] | ser ratio [CI] | claim | non-regression of its other figures | result |", "|---|---|---|---|---|---|---|---|"]
def cell(fam, arm, name):
    r = res.get((fam, arm, name)); return r
def fmt(r): return "-" if not r or r[1] is None else "%.3f [%.3f, %.3f] (%d pairs)" % (r[1], r[2], r[3], r[0])
verdict = []
for fam, _ in FAMS:
    for w, name in GATE.items():
        aa = res.get((fam, "Z", name))
        if aa is None or aa[0] < 10: weak.append(f"{fam} {name} A/A control: {aa[0] if aa else 0} clean pairs (need 10)")
        elif not (aa[2] <= 1.0 <= aa[3]): weak.append(f"{fam} {name} A/A control not clean: CI [{aa[2]}, {aa[3]}] excludes 1.00 (arm position or the machine biases the ratio)")
for arm, claims in CLAIMS.items():
    for w, name in GATE.items():
        rs = {fam: cell(fam, arm, name) for fam, _ in FAMS}
        for fam, r in rs.items():
            if r is None or r[0] < 10: weak.append(f"{fam} {arm} {name}: {r[0] if r else 0} clean pairs (need 10)")
            elif r[3] - r[2] > 0.10: weak.append(f"{fam} {arm} {name}: CI wider than 0.10 ([{r[2]}, {r[3]}])")
        ok = {fam: bool(r and r[0] >= 10 and r[3] is not None and r[3] < 1.0) for fam, r in rs.items()}
        slow = {fam: bool(r and r[0] >= 10 and r[2] is not None and r[2] > 1.0) for fam, r in rs.items()}
        if w in claims:
            bad = [f"{fam}:{GATE[x]}" for fam, _ in FAMS for x in GATE if x not in claims and not (cell(fam, arm, GATE[x]) and cell(fam, arm, GATE[x])[3] is not None and cell(fam, arm, GATE[x])[3] <= 1.02)]
            if all(ok.values()) and not bad: out = "FASTER in both families: quote 'measured: faster by [CI]'"
            elif all(ok.values()): out = "faster, but the non-regression bound fails (" + ", ".join(bad) + "): do not claim"
            elif any(ok.values()) and bad: out = "faster in " + ", ".join(f for f, v in ok.items() if v) + " only, but the non-regression bound fails (" + ", ".join(bad) + "): do not claim"
            elif any(ok.values()): out = "faster in " + ", ".join(f for f, v in ok.items() if v) + " only; say so, the other family did not show it"
            elif any(slow.values()): out = "SLOWER in " + ", ".join(f for f, v in slow.items() if v)
            elif bad: out = "no measurable wall effect, and the non-regression bound fails (" + ", ".join(bad) + ")"
            else: out = "no measurable wall effect larger than the CI: allocation only"
            verdict.append((arm, w, out))
            md.append(f"| {arm} | {w} (claimed) | {name} | {fmt(rs['g1'])} | {fmt(rs['ser'])} | {'/'.join(f for f, v in ok.items() if v) or 'none'} faster | {'ok' if not bad else 'FAIL ' + ', '.join(bad)} | {out} |")
        else:
            md.append(f"| {arm} | {w} (bound) | {name} | {fmt(rs['g1'])} | {fmt(rs['ser'])} | - | upper <= 1.02: {'yes' if all(cell(f, arm, name) and cell(f, arm, name)[3] is not None and cell(f, arm, name)[3] <= 1.02 for f, _ in FAMS) else 'NO'} | - |")
for w, name in GATE.items():
    rs = {fam: cell(fam, "D", name) for fam, _ in FAMS}
    for fam, r in rs.items():
        if r is None or r[0] < 10: weak.append(f"{fam} D {name}: {r[0] if r else 0} clean pairs (need 10)")
    md.append(f"| D (B+C) | {w} (reported) | {name} | {fmt(rs['g1'])} | {fmt(rs['ser'])} | - | - | reported only |")
md.append("\n**Result: " + ("WEAK, not reportable (" + "; ".join(weak) + ")." if weak else "ok (every gating figure of B, C and D has >= 10 clean pairs, B and C have CI width <= 0.10, the A/A controls are clean, no COLLISION, allocation ratios are stable over the rounds).") + "**")
open(f"{O}/ab-score.md", "w").write("\n".join(md) + "\n"); open(f"{O}/ab.txt", "w").write("\n".join(raw)); open(f"{O}/weak.txt", "w").write("".join(w + "\n" for w in weak))
print("\n".join(md)); sys.exit(3 if weak else 0)
