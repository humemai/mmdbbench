#!/usr/bin/env python3
"""REMOVE WHEN: the jvm-gc-ab-laptop study is finished. score.py OUTDIR: turns OUTDIR/ab/<wl>.<arm>.<k>.{txt,meta} (and OUTDIR/side/<wl>.<arm>.<k>.gc) into per-figure rounds jsonl, runs tools/ab.py --noise on each, writes OUTDIR/ab-score.md
(the tables and the verdict by the README rule), OUTDIR/ab.txt (every ab.py output, '== <wl> <pair> <figure>' blocks: night_score.sh reads it) and OUTDIR/weak.txt (one line per weakness; empty = not weak).
Pattern of ../jvm-commitsize-ab-laptop-20261026/score.py. The default arm is always labelled A in ab.py's input, the compared arm B (ab.py: ratio second/first = B/A, < 1 = the compared arm is faster / smaller).
Pairs vs A (every workload): B ParallelGC (ab.py's arm B), C Shenandoah generational, D ZGC, Z = A again (A/A control). Workloads docs, graph, read.
RULE (README.md, written before any timed run). A collector X is RECOMMENDED as the default only if, versus A: (i) both ingest walls (docs_load_s, graph_phase_s) have >= 10 clean pairs and CI upper < 1.00; (ii) none of the four read p50 figures has CI lower > 1.03 and
none of the four read p99 figures has CI lower > 1.05 (each with >= 10 clean pairs); (iii) the median paired peak RSS ratio is <= 1.10 for docs, graph and read; plus A/A clean (the Z-vs-A CI of docs_load_s, graph_phase_s and read_pt_p50_us has >= 10 clean pairs and contains 1.00)
and no COLLISION. X is DOCUMENTED as a latency option when (i) fails but some read p99 figure has CI upper < 1.00 and no p99 CI lower > 1.05. Otherwise G1 stays.
WEAK (exit 3): a gating figure of B, C or D with < 10 clean pairs; an ingest wall or read p50 CI wider than 0.10; an A/A primary figure with < 10 pairs or a CI that excludes 1.00; a COLLISION; < 3 sidecar runs for an arm of a workload; the runs did not all get the same
MaxHeapSize (1% tolerance); read runs that disagree on their CHK checksums. Exit 0 otherwise."""
import glob, json, os, re, statistics, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); AB = os.path.join(H, "../../tools/ab.py"); NOISE = os.environ.get("SCORE_NOISE") or os.path.expanduser("~/build-scratch/laptop_noise.jsonl")  # SCORE_NOISE=none: no noise log (tests with synthetic rounds only)
O = os.path.abspath(sys.argv[1]); D = os.path.join(O, "ab"); S = os.path.join(O, "side")
PAIRS = [("B", "ParallelGC"), ("C", "Shenandoah gen"), ("D", "ZGC"), ("Z", "A/A")]; XS = [p for p in PAIRS if p[0] != "Z"]; OPS = ("pt", "hop", "grp", "vec")
FIGS = {"docs": [("docs_load_s", "ingest"), ("docs_peak_rss_mib", "rss"), ("docs_insert_s", "rep"), ("proc_cpu_s", "rep")],
        "graph": [("graph_phase_s", "ingest"), ("graph_peak_rss_mib", "rss"), ("graph_vertices_s", "rep"), ("graph_edges_s", "rep"), ("proc_cpu_s", "rep")],
        "read": [(f"read_{o}_p50_us", "p50") for o in OPS] + [(f"read_{o}_p99_us", "p99") for o in OPS] + [("read_peak_rss_mib", "rss"), ("read_open_s", "rep"), ("proc_cpu_s", "rep")]}
PRIMARY = [("docs", "docs_load_s"), ("graph", "graph_phase_s"), ("read", "read_pt_p50_us")]
INGEST = [("docs", "docs_load_s"), ("graph", "graph_phase_s")]; P50 = [("read", f"read_{o}_p50_us") for o in OPS]; P99 = [("read", f"read_{o}_p99_us") for o in OPS]; RSSF = [("docs", "docs_peak_rss_mib"), ("graph", "graph_peak_rss_mib"), ("read", "read_peak_rss_mib")]
runs, chks = {}, set()  # (wl, arm, k) -> (values, meta)
for meta in glob.glob(f"{D}/*.meta"):
    p = os.path.basename(meta)[:-5].split(".")
    if len(p) != 3 or not p[2].isdigit(): continue
    wl, arm, k = p[0], p[1], int(p[2]); f = meta[:-5] + ".txt"
    if not os.path.exists(f): continue
    t = open(f, errors="replace").read()
    if not re.search(r"^CHECK ok " + wl + r"\s*$", t, re.M): continue
    runs[(wl, arm, k)] = ({m.group(1): float(m.group(2)) for m in re.finditer(r"^RESULT (\w+) (\S+) \S+", t, re.M)}, json.load(open(meta)))
    if wl == "read": chks.update(m.group(1) for m in re.finditer(r"^INFO chk (.+)$", t, re.M))
weak, raw, res = [], [], {}  # res[(wl, arm, figure)] = (clean pairs, median, lo, hi, collision)
heaps = [v["jvm_heap_max_mib"] for v, _ in runs.values() if v.get("jvm_heap_max_mib")]
if not heaps or max(heaps) / min(heaps) > 1.01: weak.append(f"the runs did not all get the same JVM max heap (MaxHeapSize MiB {sorted({round(h) for h in heaps})}): the bindings' default follows the RAM the JVM sees")
if len(chks) > 1: weak.append(f"read runs disagree on their results (INFO chk: {sorted(chks)})")
md = ["# ab.py score: JVM garbage collectors on arcadedb-jvm\n", f"JVM max heap (MaxHeapSize) in the kept runs: {sorted({round(h) for h in heaps})} MiB (bindings default, -XX:MaxRAMPercentage=50). Arms: A G1 (default), B ParallelGC, C Shenandoah generational, D ZGC, Z = A again.\n",
      "ab.py --noise, ABBA, round 0 dropped. Ratio compared-arm / A, < 1 means the compared arm is faster (time, latency) or smaller (peak RSS). gate = which rule part the figure feeds. The Z rows are the A/A control.\n",
      "| workload | compared arm | figure | gate | clean pairs | median ratio | 95% CI | verdict |", "|---|---|---|---|---|---|---|---|"]
for wl in ("docs", "graph", "read"):
    for arm, label in PAIRS:
        for name, gate in FIGS[wl]:
            rows = []
            for (w, a, k), (vals, meta) in sorted(runs.items(), key=lambda kv: (kv[0][2], kv[0][1])):
                if w == wl and a in ("A", arm) and name in vals: rows.append({"round": k, "arm": "A" if a == "A" else "B", "value": vals[name], **meta})
            if not rows: continue
            p = f"{D}/fig-{wl}-{arm}vA-{name}.jsonl"; open(p, "w").write("\n".join(json.dumps(r) for r in rows) + "\n")
            out = subprocess.run([sys.executable, AB, p] + ([] if NOISE == "none" else ["--noise", NOISE]), capture_output=True, text=True).stdout
            raw.append(f"== {wl} {arm} vs A ({label}) {name}\n{out}")
            n = int((re.search(r"clean pairs (\d+)", out) or [0, 0])[1]); med = re.search(r"median ratio B vs A ([\d.]+)  95% CI \[([\d.]+), ([\d.]+)\]", out)
            ver = (re.search(r"VERDICT: (.*)", out) or [0, "none"])[1]; coll = "COLLISION:" in out
            res[(wl, arm, name)] = (n, float(med.group(1)) if med else None, float(med.group(2)) if med else None, float(med.group(3)) if med else None, coll)
            md.append(f"| {wl} | {arm} ({label}) | {name} | {'' if gate == 'rep' else gate} | {n} | {med.group(1) if med else '-'} | {'[%s, %s]' % (med.group(2), med.group(3)) if med else '-'} | {ver} |")
            if coll and gate != "rep": weak.append(f"{wl} {arm} {name}: COLLISION (another timed job overlapped; tools/ab.py)")
side = {}
for f in glob.glob(f"{S}/*.gc"):
    p = os.path.basename(f)[:-3].split(".")
    try: side.setdefault((p[0], p[1]), []).append(json.load(open(f)))
    except Exception: pass
def smed(wl, arm, key):
    v = [s[key] for s in side.get((wl, arm), []) if s.get(key) is not None]
    return statistics.median(v) if v else None
fmt = lambda x, d=1: "n/a" if x is None else ("%." + str(d) + "f") % x
md += ["", "## GC sidecars (untimed GC-logged runs, rounds < SIDE; median over the runs; pauses = every GC safepoint from -Xlog:safepoint)", "",
       "| workload | arm | runs | GC pauses | pause total s | pause p50 ms | pause p99 ms | pause max ms | System.gc() cycles | pause share of wall % |", "|---|---|---|---|---|---|---|---|---|---|"]
for wl in ("docs", "graph", "read"):
    for arm in "ABCD":
        n = len(side.get((wl, arm), []))
        if not n: weak.append(f"{wl} {arm}: no sidecar run"); continue
        md.append(f"| {wl} | {arm} | {n} | {fmt(smed(wl, arm, 'pauses'), 0)} | {fmt(smed(wl, arm, 'pause_total_s'), 3)} | {fmt(smed(wl, arm, 'pause_p50_ms'), 3)} | {fmt(smed(wl, arm, 'pause_p99_ms'), 2)} | {fmt(smed(wl, arm, 'pause_max_ms'), 2)} | "
                  f"{fmt(smed(wl, arm, 'explicit_gcs'), 0)} | {fmt(None if smed(wl, arm, 'gc_share') is None else smed(wl, arm, 'gc_share') * 100)} |")
        if n < 3: weak.append(f"{wl} {arm}: {n} sidecar run(s) (need 3)")
def n_ok(r): return bool(r and r[0] >= 10 and r[2] is not None)
aa = {k: res.get((k[0], "Z", k[1])) for k in PRIMARY}; aa_ok = True
for (wl, fig), r in aa.items():
    if r is None or r[0] < 10: weak.append(f"{wl} A/A control {fig}: {r[0] if r else 0} clean pairs (need 10)"); aa_ok = False
    elif not (r[2] <= 1.0 <= r[3]): weak.append(f"{wl} A/A control {fig} not clean: CI [{r[2]}, {r[3]}] excludes 1.00 (the arms' positions or the machine bias the ratio)"); aa_ok = False
md += ["", "## Verdict by the rule (generated)", "",
       "Rule (README.md, written before any timed run): X is RECOMMENDED as the default only if versus A (i) docs_load_s and graph_phase_s have >= 10 clean pairs and CI upper < 1.00; (ii) no read p50 figure has CI lower > 1.03 and no read p99 figure has CI lower > 1.05; (iii) median peak RSS ratio <= 1.10 (docs, graph, read); "
       "A/A clean; no COLLISION. A collector that wins p99 but loses throughput is DOCUMENTED as a latency option. Otherwise G1 stays.", "",
       "| collector | (i) ingest CI upper docs / graph | i | (ii) worst p50 CI lower | p50 | worst p99 CI lower, best p99 CI upper | p99 | (iii) RSS median docs / graph / read | iii | A/A | result |", "|---|---|---|---|---|---|---|---|---|---|---|"]
rec, lat = [], []
for arm, label in XS:
    g = lambda lst: [res.get((w, arm, f)) for w, f in lst]
    ing, p50, p99, rss = g(INGEST), g(P50), g(P99), g(RSSF)
    for (w, f), r in zip(INGEST + P50 + P99 + RSSF, ing + p50 + p99 + rss):
        if not n_ok(r): weak.append(f"{w} {label} {f}: {r[0] if r else 0} clean pairs (need 10)")
    for (w, f), r in zip(INGEST, ing):
        if n_ok(r) and r[3] - r[2] > 0.10: weak.append(f"{w} {label} {f}: CI wider than 0.10 ([{r[2]}, {r[3]}])")
    for (w, f), r in zip(P50, p50):
        if n_ok(r) and r[3] - r[2] > 0.10: weak.append(f"{w} {label} {f}: CI wider than 0.10 ([{r[2]}, {r[3]}])")
    c1 = all(n_ok(r) and r[3] < 1.0 for r in ing); c2a = all(n_ok(r) and not r[2] > 1.03 for r in p50); c2b = all(n_ok(r) and r[2] <= 1.05 for r in p99); c3 = all(r is not None and r[1] is not None and r[1] <= 1.10 for r in rss)
    coll = any(res.get((w, x, f), (0, 0, 0, 0, False))[4] for w in FIGS for x in (arm, "Z") for f, gt in FIGS[w] if gt != "rep")
    ok = c1 and c2a and c2b and c3 and aa_ok and not coll; p99win = c2b and any(n_ok(r) and r[3] < 1.0 for r in p99)
    if ok: rec.append((arm, label, ing[0][1] if ing[0] else 9))
    elif (not c1) and p99win and aa_ok and not coll: lat.append((arm, label))
    n = lambda r: "-" if not (r and r[2] is not None) else "%.3f" % r[1]
    md.append(f"| {label} | {' / '.join('%.3f' % r[3] if r and r[3] is not None else '-' for r in ing)} | {'pass' if c1 else 'FAIL'} | {max([r[2] for r in p50 if r and r[2] is not None], default=None) or '-'} | {'pass' if c2a else 'FAIL'} | "
              f"{max([r[2] for r in p99 if r and r[2] is not None], default=None) or '-'}, {min([r[3] for r in p99 if r and r[3] is not None], default=None) or '-'} | {'pass' if c2b else 'FAIL'} | {' / '.join(n(r) for r in rss)} | {'pass' if c3 else 'FAIL'} | {'clean' if aa_ok else 'NOT clean'} | "
              f"{'**RECOMMENDED**' if ok else ('latency option' if (arm, label) in lat else 'no change')} |")
md.append("")
if rec: pick = min(rec, key=lambda x: x[2]); md.append(f"- Default: {pick[1]} is RECOMMENDED as the default" + (f" (of {', '.join(x[1] for x in rec)}: the lowest median docs_load_s ratio)." if len(rec) > 1 else "."))
else: md.append("- Default: stays G1 (no collector passed the whole rule).")
for arm, label in lat: md.append(f"- {label}: DOCUMENTED as an option for latency-sensitive use (wins p99, loses or ties throughput), not the default.")
md.append("\n**Result: " + ("WEAK, not reportable (" + "; ".join(weak) + ")." if weak else "ok (every gating figure has >= 10 clean pairs, the ingest and p50 CIs are <= 0.10 wide, the A/A controls are clean, every arm has >= 3 sidecar runs).") + "**")
open(f"{O}/ab-score.md", "w").write("\n".join(md) + "\n"); open(f"{O}/ab.txt", "w").write("\n".join(raw)); open(f"{O}/weak.txt", "w").write("".join(w + "\n" for w in weak))
print("\n".join(md)); sys.exit(3 if weak else 0)
