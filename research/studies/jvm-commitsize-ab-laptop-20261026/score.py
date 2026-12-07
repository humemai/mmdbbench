#!/usr/bin/env python3
"""REMOVE WHEN: the jvm-commitsize-ab-laptop study is finished. score.py OUTDIR: turns OUTDIR/ab/<wl>.<arm>.<k>.{txt,meta} (and OUTDIR/side/<wl>.<arm>.<k>.gc) into per-figure rounds jsonl, runs tools/ab.py --noise on each,
writes OUTDIR/ab-score.md (the tables and the verdict by the README rule), OUTDIR/ab.txt (every ab.py output, '== <pair> <figure>' blocks: night_score.sh reads it) and OUTDIR/weak.txt (one line per weakness; empty = not weak).
Pattern of ../native-columnar-ab-laptop-20261025/score.py; copy of ../native-commitsize-ab-laptop-20261025/score.py (same rule) for the JVM build, plus a check that every run got the same JVM heap (RESULT jvm_heap_max_mib). The default arm is always labelled A in ab.py's input, the compared arm B (ab.py: ratio second/first = B/A, < 1 = the compared arm is faster / smaller).
Pairs: docs: B (1000) vs A, C (5000) vs A, Z (the default again) vs A = the A/A control; graph: B (1000) vs A, Z vs A.
Figures per pair: the wall (docs_load_s | graph_phase_s: GATING), peak RSS (docs_peak_rss_mib | graph_peak_rss_mib: part of the rule), and reported only: docs_insert_s, graph_vertices_s, graph_edges_s.
Sidecars: copied MB = gcsum.py's copied_mb over the young pauses of an untimed GC-logged run (G1: Young+Old PLAB used + direct allocated, -Xlog:gc+plab=debug); the rule uses the MEDIAN over the sidecar runs of an arm.
RULE (README.md, written before any timed run). A size S becomes the new default of its API when ALL hold: (1) wall: >= 10 clean pairs and the 95% CI upper bound of the S/A ratio <= 1.00; (2) copied GB: median(S) <= 0.75 x median(A)
over the sidecar runs (>= 3 each); (3) peak RSS: the median paired ratio S/A <= 1.00; (4) the A/A control of that workload has >= 10 clean pairs and its 95% CI contains 1.00; (5) no COLLISION. Else keep the default.
If both docs sizes pass: the lower median wall ratio; if their wall CIs overlap, 5000 (the smaller departure from 10,000).
WEAK (exit 3) when a candidate wall figure has < 10 clean pairs or a CI wider than 0.10, an A/A control has < 10 clean pairs or a CI that excludes 1.00, a COLLISION, or fewer than 3 sidecar runs for an arm. Exit 0 otherwise."""
import glob, json, os, re, statistics, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); AB = os.path.join(H, "../../tools/ab.py"); NOISE = os.environ.get("SCORE_NOISE") or os.path.expanduser("~/build-scratch/laptop_noise.jsonl")  # SCORE_NOISE=none: no noise log (tests with synthetic rounds only)
O = os.path.abspath(sys.argv[1]); D = os.path.join(O, "ab"); S = os.path.join(O, "side")
PAIRS = {"docs": [("B", "1000"), ("C", "5000"), ("Z", "A/A")], "graph": [("B", "1000"), ("Z", "A/A")]}
WALL = {"docs": "docs_load_s", "graph": "graph_phase_s"}; RSS = {"docs": "docs_peak_rss_mib", "graph": "graph_peak_rss_mib"}
API = {"docs": "insert_many", "graph": "graph_batch"}
EXTRA = {"docs": ["docs_insert_s"], "graph": ["graph_vertices_s", "graph_edges_s"]}
runs = {}  # (wl, arm, k) -> (values, meta)
for meta in glob.glob(f"{D}/*.meta"):
    p = os.path.basename(meta)[:-5].split(".")
    if len(p) != 3 or not p[2].isdigit(): continue
    wl, arm, k = p[0], p[1], int(p[2]); f = meta[:-5] + ".txt"
    if not os.path.exists(f): continue
    t = open(f, errors="replace").read()
    if not re.search(r"^CHECK ok " + wl + r"\s*$", t, re.M): continue
    runs[(wl, arm, k)] = ({m.group(1): float(m.group(2)) for m in re.finditer(r"^RESULT (\w+) (\S+) \S+", t, re.M)}, json.load(open(meta)))
weak, raw, res = [], [], {}  # res[(wl, arm, figure)] = (clean pairs, median, lo, hi, collision)
heaps = sorted({round(v.get("jvm_heap_max_mib", 0)) for v, _ in runs.values()})
if len(heaps) > 1 or 0 in heaps: weak.append(f"the runs did not all get the same JVM heap (jvm_heap_max_mib {heaps}): the bindings' default follows the RAM the JVM sees")
md = ["# ab.py score: bulk-insert commit sizes on the JVM build (arcadedb-jvm)\n", f"JVM max heap in every kept run: {heaps} MiB (bindings default, -XX:MaxRAMPercentage=50). G1.\n",
      "ab.py --noise, ABBA, round 0 dropped. Ratio compared-arm / default-arm (A), < 1 means the compared arm is faster (time figures) or smaller (peak RSS). gate = the figure feeds the stop rule. The Z rows are the A/A control (the default again).\n",
      "| workload | compared arm | figure | gate | clean pairs | median ratio | 95% CI | verdict |", "|---|---|---|---|---|---|---|---|"]
for wl in ("docs", "graph"):
    for arm, label in PAIRS[wl]:
        for name in [WALL[wl], RSS[wl]] + EXTRA[wl]:
            rows = []
            for (w, a, k), (vals, meta) in sorted(runs.items(), key=lambda kv: (kv[0][2], kv[0][1])):
                if w == wl and a in ("A", arm) and name in vals: rows.append({"round": k, "arm": "A" if a == "A" else "B", "value": vals[name], **meta})
            if not rows: continue
            p = f"{D}/fig-{arm}vA-{name}.jsonl"; open(p, "w").write("\n".join(json.dumps(r) for r in rows) + "\n")
            out = subprocess.run([sys.executable, AB, p] + ([] if NOISE == "none" else ["--noise", NOISE]), capture_output=True, text=True).stdout
            raw.append(f"== {wl} {arm} vs A ({label}) {name}\n{out}")
            n = int((re.search(r"clean pairs (\d+)", out) or [0, 0])[1]); med = re.search(r"median ratio B vs A ([\d.]+)  95% CI \[([\d.]+), ([\d.]+)\]", out)
            ver = (re.search(r"VERDICT: (.*)", out) or [0, "none"])[1]; coll = "COLLISION:" in out
            res[(wl, arm, name)] = (n, float(med.group(1)) if med else None, float(med.group(2)) if med else None, float(med.group(3)) if med else None, coll)
            g = name == WALL[wl]
            md.append(f"| {wl} | {arm} ({label}) | {name} | {'yes' if g else ''} | {n} | {med.group(1) if med else '-'} | {'[%s, %s]' % (med.group(2), med.group(3)) if med else '-'} | {ver} |")
            if coll and g: weak.append(f"{wl} {arm} {name}: COLLISION (another timed job overlapped; tools/ab.py)")
# sidecars: copied MB per (wl, arm)
side = {}
for f in glob.glob(f"{S}/*.gc"):
    p = os.path.basename(f)[:-3].split(".")
    try: side.setdefault((p[0], p[1]), []).append(json.load(open(f)))
    except Exception: pass
def smed(wl, arm, key):
    v = [s[key] for s in side.get((wl, arm), []) if s.get(key) is not None]
    return (statistics.median(v), len(v), min(v), max(v)) if v else (None, 0, None, None)
md += ["", "## GC sidecars (untimed GC-logged runs, rounds < SIDE; median [min-max] over the runs)", "",
       "| workload | arm | runs | young GCs | full GCs | copied GB | GC pause s | GC share % |", "|---|---|---|---|---|---|---|---|"]
for wl, arms in (("docs", "ABC"), ("graph", "AB")):
    for arm in arms:
        n = len(side.get((wl, arm), []))
        if not n: continue
        c, nc, c0, c1 = smed(wl, arm, "copied_mb"); y = smed(wl, arm, "young_gcs")[0]; fu = smed(wl, arm, "full_gcs")[0]; gs = smed(wl, arm, "gc_s")[0]; sh = smed(wl, arm, "gc_share")[0]
        md.append(f"| {wl} | {arm} | {n} | {y} | {fu} | {'%.2f [%.2f-%.2f]' % (c / 1024, c0 / 1024, c1 / 1024) if c is not None else 'n/a'} | {gs} | {'%.1f' % (sh * 100) if sh is not None else 'n/a'} |")
        if nc < 3: weak.append(f"{wl} {arm}: {nc} sidecar run(s) with a copied figure (need 3)")
# the rule
md += ["", "## Verdict by the rule (generated)", "",
       "Rule (README.md, written before any timed run): a size becomes the new default of its API if (1) wall S/A: >= 10 clean pairs and the 95% CI upper bound <= 1.00; (2) copied GB median S <= 0.75 x median A; (3) peak RSS median paired ratio S/A <= 1.00; (4) the A/A control has >= 10 clean pairs and its CI contains 1.00; (5) no COLLISION. Otherwise keep the default.", "",
       "| API | size | wall pairs | wall CI | 1 wall | copied S/A | 2 copied | RSS ratio | 3 RSS | A/A pairs, CI | 4 A/A | result |", "|---|---|---|---|---|---|---|---|---|---|---|---|"]
passed = {}
for wl in ("docs", "graph"):
    aa = res.get((wl, "Z", WALL[wl])); aa_ok = bool(aa and aa[0] >= 10 and aa[2] is not None and aa[2] <= 1.0 <= aa[3])
    if aa is None or aa[0] < 10: weak.append(f"{wl} A/A control: {aa[0] if aa else 0} clean pairs (need 10)")
    elif not aa_ok: weak.append(f"{wl} A/A control not clean: CI [{aa[2]}, {aa[3]}] excludes 1.00 (the arms' positions or the machine bias the ratio)")
    ca = smed(wl, "A", "copied_mb")[0]
    for arm, label in PAIRS[wl]:
        if arm == "Z": continue
        w = res.get((wl, arm, WALL[wl])); r = res.get((wl, arm, RSS[wl])); cs = smed(wl, arm, "copied_mb")[0]
        c1 = bool(w and w[0] >= 10 and w[3] is not None and w[3] <= 1.0)
        cr = (cs / ca) if (cs is not None and ca) else None; c2 = bool(cr is not None and cr <= 0.75)
        c3 = bool(r and r[1] is not None and r[1] <= 1.0)
        coll = any(res.get((wl, x, n), (0, 0, 0, 0, False))[4] for x in ("B", "C", "Z") for n in (WALL[wl], RSS[wl]))
        ok = c1 and c2 and c3 and aa_ok and not coll
        if w is None or w[0] < 10: weak.append(f"{wl} {label}: {w[0] if w else 0} clean pairs on the wall figure (need 10)")
        elif w[3] - w[2] > 0.10: weak.append(f"{wl} {label}: wall CI wider than 0.10 ([{w[2]}, {w[3]}])")
        if ok: passed.setdefault(wl, []).append((arm, label, w))
        md.append(f"| {API[wl]} | {label} | {w[0] if w else 0} | {'[%.3f, %.3f]' % (w[2], w[3]) if w and w[2] is not None else '-'} | {'pass' if c1 else 'FAIL'} | {'%.2f' % cr if cr is not None else 'n/a'} | {'pass' if c2 else 'FAIL'} | "
                  f"{'%.3f' % r[1] if r and r[1] is not None else '-'} | {'pass' if c3 else 'FAIL'} | {aa[0] if aa else 0}, {'[%.3f, %.3f]' % (aa[2], aa[3]) if aa and aa[2] is not None else '-'} | {'clean' if aa_ok else 'NOT clean'} | {'**PASS**' if ok else 'fail'} |")
md.append("")
for wl in ("docs", "graph"):
    pw = passed.get(wl, [])
    if not pw: md.append(f"- {API[wl]}: keep the default ({'10000' if wl == 'docs' else 'the default pattern'}).")
    elif len(pw) == 1: md.append(f"- {API[wl]}: new default {pw[0][1]} (rule passed).")
    else:
        a, b = sorted(pw, key=lambda x: x[2][1]); lo_hi = (a[2][3] >= b[2][2] and b[2][3] >= a[2][2])
        pick = max(pw, key=lambda x: int(x[1])) if lo_hi else a
        md.append(f"- {API[wl]}: sizes {', '.join(x[1] for x in pw)} passed; " + ("their wall CIs overlap: the smaller departure from 10000, " if lo_hi else "the lower median wall ratio: ") + f"new default {pick[1]}.")
md.append("\n**Result: " + ("WEAK, not reportable (" + "; ".join(weak) + ")." if weak else "ok (every candidate wall figure has >= 10 clean pairs and CI width <= 0.10, the A/A controls are clean, every arm has >= 3 sidecar runs).") + "**")
open(f"{O}/ab-score.md", "w").write("\n".join(md) + "\n"); open(f"{O}/ab.txt", "w").write("\n".join(raw)); open(f"{O}/weak.txt", "w").write("".join(w + "\n" for w in weak))
print("\n".join(md)); sys.exit(3 if weak else 0)
