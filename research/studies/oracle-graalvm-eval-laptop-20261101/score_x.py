#!/usr/bin/env python3
"""REMOVE WHEN: the oracle-graalvm-eval-laptop study is finished. score_x.py LINE OUTDIR (LINE vec | wb): turns OUTDIR/ab/<unit>.<arm>.<k>.{txt,meta} of the follow-up lines into per-figure rounds jsonl, runs tools/ab.py --noise per pair and figure, writes OUTDIR/ab-score.md
(tables, VERDICT lines, image table; its LAST line is `ok` or `WEAK: ...`), OUTDIR/ab.txt (every ab.py output, '== <pair> <unit> <figure>' blocks), OUTDIR/weak.txt (one line per weakness; empty = not weak). Exit 3 = WEAK (run_ab_x.sh tops up +2 rounds to MAXR), 0 = ok.
Arms: A = CE -O3 Serial (the reference), R = CE -O3 with FfmKernels initialized at RUN time like every Oracle arm (vec line only), C = CE -O2 (shipped image), O = Oracle -O3 Serial, Q = Oracle -O3 + Java Vector API, provider panama (vec only; exploratory, absent when img/Q/SKIP), Z = A again (A/A control).
Pairs (ratio = second / first; ab.py gets the first arm as its arm A and the second as B; < 1 = the second arm is faster / smaller): GATING vs the reference A: O/A, C/A (wb line); on the vec line (README amendment 2026-11-01) O/R, R/A and C/A gate and O/A is reported only. REPORTED, never WEAK-making: Q/A and Q/O (vec). A/A: Z/A. (2026-11-02: P and G dropped, README 'Result 2026-11-02 09:3x': arms P and G and their pairs removed.)
RULE (README "Follow-up lines", written before any run). Per figure: n = clean pairs after ab.py drops round 0 and every flagged pair, [lo, hi] = 95% CI of the median per-round ratio, w = (hi - lo) / median.
  verdict: n < 10 -> too few pairs; CI contains 1.00, or lo >= 0.97 and hi <= 1.03 -> no difference; hi < 1.00 -> faster (RSS: smaller); lo > 1.00 -> slower (RSS: larger). No SHIP verdict.
  GATING figures (vec: build_s and the four p50 of every unit; wb: the which-package gating figures, GATE below) of the gating pairs: n >= 10, w <= 0.10, no COLLISION; a figure that claims a difference needs a clean A/A of that figure (Z/A: n >= 10 and no difference) unless its whole CI lies outside [0.90, 1.10];
  every gating figure needs n >= 10 on its A/A. All runs one maximum heap. Every kept run reports lib_ok=True and ONE libarcadedb.so sha256 per arm (A = Z, every other arm distinct).
  Unit label per gating pair (VERDICT lines): over the unit's gating TIME figures (not MiB): faster when the geomean of their medians is below 1.00, at least half of them (rounded up) say faster and none says slower; slower mirrored; no difference when none says either; else mixed.
Figures that are not gating (p99, qps, load, RSS of vec, recall, safe-beam cost, ...) are reported with their verdicts. recall10_* are not ratios: per arm median / min / max, a difference of more than 0.01 to A is noted.
SCORE_NOISE=none: no noise log (tests with synthetic rounds only). OGV_IMG: the img directory (tests)."""
import glob, json, math, os, re, statistics, subprocess, sys, importlib.util
H = os.path.dirname(os.path.abspath(__file__)); AB = os.path.join(H, "../../tools/ab.py"); NOISE = os.environ.get("SCORE_NOISE") or os.path.expanduser("~/build-scratch/laptop_noise.jsonl")
IMG = os.environ.get("OGV_IMG") or os.path.expanduser("~/build-scratch/oracle-graalvm-eval-e353330c5c/img")
_s = importlib.util.spec_from_file_location("imgtable", os.path.join(H, "imgtable.py")); imgtable = importlib.util.module_from_spec(_s); _s.loader.exec_module(imgtable)
LINE = sys.argv[1]; O = os.path.abspath(sys.argv[2]); D = os.path.join(O, "ab")
assert LINE in ("vec", "wb"), LINE
VG = ["build_s", "fn_def_p50_ms", "fn_safe_p50_ms", "sql_def_p50_ms", "sql_safe_p50_ms"]
if LINE == "vec":
    ORDER = ["vec128", "vec768", "vec1536"]; GATE = {u: VG for u in ORDER}
else:   # the gating figures of ../which-package-ab-laptop-20261026/score.py
    GATE = {"cold": ["cold_first_query_ms", "cold_rss_mib"], "ingest_docs": ["ingest_docs_insert_s", "peak_rss_mib"], "ingest_graph": ["ingest_graph_phase_s", "peak_rss_mib"], "long_m": ["long_p1_s", "long_p6_s", "peak_rss_mib"]}
    for t in "sml":
        GATE[f"oltp_{t}"] = ["oltp_lookup_key_s", "oltp_select_id_s", "oltp_update_s", "oltp_create_s", "peak_rss_mib"]
        GATE[f"sqlg_{t}"] = ["sqlg_twohop_p1_s", "sqlg_twohop_p2_s", "sqlg_varlen_p1_s", "sqlg_varlen_p2_s", "peak_rss_mib"] + (["sqlg_groupby_p1_s", "sqlg_groupby_p2_s"] if t == "l" else [])
    for t in "ml": GATE[f"conc_{t}"] = ["conc_read_s", "conc_select_s", "conc_update_s", "peak_rss_mib"]
    ORDER = ["cold", "oltp_s", "oltp_m", "oltp_l", "sqlg_s", "sqlg_m", "sqlg_l", "ingest_docs", "ingest_graph", "conc_m", "conc_l", "long_m"]
units_txt = os.path.join(O, "units.txt")
UNITS = [u for u in ORDER if (not os.path.exists(units_txt) or u in open(units_txt).read().split())]
NMIN, MAXW, AA_OUT = 10, 0.10, (0.90, 1.10)
# (second, first, meaning, gating)
# 2026-11-02: P and G dropped, README 'Result 2026-11-02 09:3x': pairs P/A, G/A, P/O, G/P (and P/R, G/R on vec) removed
PAIRS = [("O", "A", "Oracle -O3 Serial vs CE -O3 reference", True), ("C", "A", "CE -O2 (shipped) vs CE -O3 reference", True),
         ("Q", "A", "Oracle -O3 + Java Vector API (panama) vs CE -O3 reference, exploratory", False), ("Q", "O", "Vector API effect (Oracle -O3, Highway vs panama)", False)]
if LINE == "vec":   # amendment 2026-11-01 (README, oracle/graal#14860): O runs FfmKernels initialized at run time, so on the vector line it is gated against R (CE -O3 with the same run-time init); against A it is reported only. R/A = the cost of the run-time init (gating: same precision rule).
    _conf = {("O", "A")}
    PAIRS = [(s, f, m + " (differs from A in the run-time FfmKernels init too: reported, not gating)" if (s, f) in _conf else m, False if (s, f) in _conf else g) for s, f, m, g in PAIRS]
    PAIRS = [("O", "R", "Oracle -O3 Serial vs CE -O3 with run-time FfmKernels init (R)", True),
             ("R", "A", "CE -O3 with run-time FfmKernels init (R) vs the shipped build-time init (A): the cost of the run-time init", True), ("Q", "R", "Oracle -O3 + Java Vector API (panama) vs R, exploratory", False)] + PAIRS
runs, ident = {}, {}
for meta in glob.glob(f"{D}/*.meta"):
    p = os.path.basename(meta)[:-5].split(".")
    if len(p) != 3 or not p[2].isdigit(): continue
    wl, arm, k = p[0], p[1], int(p[2]); f = meta[:-5] + ".txt"
    if not os.path.exists(f) or wl not in ORDER: continue
    t = open(f, errors="replace").read()
    if not re.search(r"^CHECK ok " + wl + r"\s*$", t, re.M): continue
    vals = {m.group(1): float(m.group(2)) for m in re.finditer(r"^RESULT (\w+) (\S+) \S+", t, re.M)}
    mh = re.search(r"heap_max_mib=([\d.]+)", t)
    if mh: vals["heap_max_mib"] = float(mh.group(1))
    ml = re.search(r"^INFO lib arm=\w+ .*lib_ok=(\w+) lib_sha256=(\w+)", t, re.M); ident[(wl, arm, k)] = (ml.group(1), ml.group(2)) if ml else ("MISSING", "MISSING")
    runs[(wl, arm, k)] = (vals, json.load(open(meta)))
arms = [a for a in "ACROQZ" if any(k[1] == a for k in runs)]
weak, raw = [], []
if LINE == "vec" and "R" not in arms: weak.append("vec line without arm R: the Oracle arms have no matched reference (README amendment 2026-11-01)")
heaps = sorted({round(v.get("heap_max_mib", 0)) for (w, a, k), (v, m) in runs.items()})
if len(heaps) > 1: weak.append(f"the runs did not all get the same maximum heap (heap_max_mib {heaps})")
shas = {}
for (w, a, k), (lo_ok, sh) in ident.items():
    if lo_ok != "True": weak.append(f"{w} {a} round {k}: lib_ok={lo_ok}")
    shas.setdefault(a, set()).add(sh)
for a, s in shas.items():
    if len(s) != 1: weak.append(f"arm {a}: {len(s)} different libarcadedb.so sha256 across its runs")
if "A" in shas and "Z" in shas and shas["A"] != shas["Z"]: weak.append("A and Z ran different libarcadedb.so bytes")
one = {a: next(iter(s)) for a, s in shas.items() if len(s) == 1 and a != "Z"}
if len(set(one.values())) != len(one): weak.append("two different arms ran the same libarcadedb.so bytes")
def kind(name): return "size" if name.endswith("_mib") else "rate" if name.endswith("_qps") else "cost" if name.startswith("safe_cost") else "time"
def abrun(wl, name, second, first):
    rows = []
    for (w, a, k), (vals, meta) in sorted(runs.items(), key=lambda kv: (kv[0][2], kv[0][1])):
        if w == wl and a in (first, second) and name in vals: rows.append({"round": k, "arm": "A" if a == first else "B", "value": vals[name], **meta})
    if not rows: return None
    p = f"{D}/fig-{wl}-{second}v{first}-{name}.jsonl"; open(p, "w").write("\n".join(json.dumps(r) for r in rows) + "\n")
    out = subprocess.run([sys.executable, AB, p] + ([] if NOISE == "none" else ["--noise", NOISE]), capture_output=True, text=True).stdout
    n = int((re.search(r"clean pairs (\d+)", out) or [0, 0])[1]); m = re.search(r"median ratio B vs A ([\d.]+)  95% CI \[([\d.]+), ([\d.]+)\]", out)
    return (n, float(m.group(1)), float(m.group(2)), float(m.group(3))) if m else (n, None, None, None), "COLLISION:" in out, out
def verdict(n, med, lo, hi, kd):
    if n < NMIN or med is None: return "too few pairs"
    if lo <= 1.0 <= hi or (lo >= 0.97 and hi <= 1.03): return "no difference"
    if kd == "rate": return "faster" if lo > 1.0 else "slower"
    if kd == "size": return "smaller" if hi < 1.0 else "larger"
    return "faster" if hi < 1.0 else "slower"
def fmt(x): return "-" if x is None else ("%.3g" % x)
def figures(wl): return sorted({n for (w, a, k), (v, m) in runs.items() if w == wl for n in v if n != "heap_max_mib" and not n.startswith("recall10_")}, key=lambda n: (n not in GATE[wl], n))
res, aa = {}, {}
md = [f"# ab.py score: line {LINE} of the Oracle GraalVM 25.0.4 (GFTC) evaluation, one native wheel, only libarcadedb.so differs per arm (internal evaluation, not what the arcadedb wheels ship)\n",
      f"Arms scored: {' '.join(arms)}; maximum heap seen: {heaps} MiB. ab.py --noise, ABBA, round 0 dropped. Ratio = second / first arm of the pair, < 1 = the second arm is faster (time) / smaller (RSS) / cheaper (cost); for qps > 1 the second is faster. gate = the figure feeds the stop rule. "
      "A = CE -O3 (reference), C = CE -O2 (shipped), O = Oracle -O3, Q = Oracle -O3 + Vector API (panama), Z = A again (A/A).\n", "## A/A control: Z against A", "", "| unit | figure | gate | clean pairs | median Z/A | 95% CI | verdict |", "|---|---|---|---|---|---|---|"]
if "Z" in arms and "A" in arms:
    for wl in UNITS:
        for name in figures(wl):
            z = abrun(wl, name, "Z", "A")
            if z is None: continue
            (zn, zm, zl, zh), zcoll, zout = z; raw.append(f"== ZvA {wl} {name}\n{zout}"); zv = verdict(zn, zm, zl, zh, kind(name)); aa[(wl, name)] = (zn, zm, zl, zh, zn >= NMIN and zv == "no difference")
            if zcoll and name in GATE[wl]: weak.append(f"{wl} {name} A/A: COLLISION")
            md.append(f"| {wl} | {name} | {'yes' if name in GATE[wl] else ''} | {zn} | {fmt(zm)} | {'[%s, %s]' % (fmt(zl), fmt(zh)) if zm else '-'} | {zv} |")
else: weak.append("no Z or no A arm: no A/A control")
for wl in UNITS:
    for g in GATE[wl]:
        a_ = aa.get((wl, g))
        if a_ is None or a_[0] < NMIN: weak.append(f"{wl} {g} A/A: {a_[0] if a_ else 0} clean pairs (need {NMIN})")
verd = []
for second, first, meaning, gating in PAIRS:
    if second not in arms or first not in arms: continue
    pair = f"{second}v{first}"
    md += ["", f"## {pair}: {meaning} (ratio = {second} / {first}){'' if gating else ' (reported, not gating)'}", "", "| unit | figure | gate | clean pairs | median | 95% CI | verdict | A/A (Z vs A) |", "|---|---|---|---|---|---|---|---|"]
    for wl in UNITS:
        lab = []
        for name in figures(wl):
            x = abrun(wl, name, second, first)
            if x is None: continue
            (n, med, lo, hi), coll, out = x; raw.append(f"== {pair} {wl} {name}\n{out}"); kd = kind(name); v = verdict(n, med, lo, hi, kd); a_ = aa.get((wl, name)); zc = bool(a_ and a_[4]); gate = gating and name in GATE[wl]
            res[(pair, wl, name)] = (n, med, lo, hi, v)
            if gate:
                if coll: weak.append(f"{pair} {wl} {name}: COLLISION (another timed job overlapped)")
                if n < NMIN: weak.append(f"{pair} {wl} {name}: {n} clean pairs (need {NMIN})")
                elif (hi - lo) / med > MAXW: weak.append(f"{pair} {wl} {name}: relative CI width {(hi - lo) / med:.3f} > {MAXW} ([{fmt(lo)}, {fmt(hi)}])")
                if v in ("faster", "slower", "smaller", "larger") and not zc and not (hi < AA_OUT[0] or lo > AA_OUT[1]): weak.append(f"{pair} {wl} {name}: claims '{v}' [{fmt(lo)}, {fmt(hi)}] but the A/A control is not clean")
            if name in GATE[wl] and kd == "time": lab.append((name, med, v))
            zs = "%s [%s, %s]" % (fmt(a_[1]), fmt(a_[2]), fmt(a_[3])) + (" clean" if zc else " NOT clean") if a_ and a_[1] else "-"
            md.append(f"| {wl} | {name} | {'yes' if gate else ''} | {n} | {fmt(med)} | {'[%s, %s]' % (fmt(lo), fmt(hi)) if med else '-'} | {v} | {zs} |")
        if lab:
            nf, ns = sum(1 for _, _, v in lab if v == "faster"), sum(1 for _, _, v in lab if v == "slower"); meds = [m for _, m, _ in lab if m]
            g = math.exp(sum(math.log(m) for m in meds) / len(meds)) if len(meds) == len(lab) else None; need = (len(lab) + 1) // 2
            overall = "n/a (not enough data)" if g is None else "faster" if (g < 1.0 and nf >= need and ns == 0) else "slower" if (g > 1.0 and ns >= need and nf == 0) else "no difference" if (nf == 0 and ns == 0) else "mixed (see the per-figure labels)"
            verd.append(f"VERDICT {pair} {wl} ({meaning}{'' if gating else ', reported, not gating'}): {overall}; geomean of the {len(lab)} gating time medians {'%.3f' % g if g else 'n/a'} (" + ", ".join(f"{n} {v}" for n, _, v in lab) + ")")
md += ["", "## Verdicts (generated; per unit and gating pair; no SHIP verdict: Oracle GraalVM output cannot be shipped by us)", ""] + [f"- {v}" for v in verd]
if LINE == "vec":
    md += ["", "## recall10 (not a ratio): per arm median [min, max] over the kept runs", "", "| unit | figure | " + " | ".join(arms) + " | note |", "|---|---|" + "---|" * len(arms) + "---|"]
    for wl in UNITS:
        for name in sorted({n for (w, a, k), (v, m) in runs.items() if w == wl for n in v if n.startswith("recall10_")}):
            cell, med = [], {}
            for a in arms:
                xs = [v[name] for (w, aa_, k), (v, m) in runs.items() if w == wl and aa_ == a and name in v]
                if xs: med[a] = statistics.median(xs); cell.append("%.4f [%.4f, %.4f]" % (med[a], min(xs), max(xs)))
                else: cell.append("-")
            note = ", ".join(f"{a} differs from A by {med[a] - med['A']:+.4f}" for a in med if "A" in med and a not in "AZ" and abs(med[a] - med["A"]) > 0.01)
            md.append(f"| {wl} | {name} | " + " | ".join(cell) + f" | {note} |")
md += ["", "## Images (read at report time from img/<arm>/info.txt and the image files; deflated = what a wheel would store, ZIP_DEFLATED default level)", ""] + imgtable.table(IMG, [a for a in "ACROQZ" if a in "ACOZ" or a == "R" and a in arms or a == "Q" and (a in arms or os.path.isdir(f"{IMG}/Q"))], f"{O}/zsize.cache.json")
md += ["", "**Result: " + ("WEAK, not reportable (%d items)." % len(weak) if weak else "ok (every gating figure has >= %d clean pairs, relative CI width <= %.2f, A/A conditions hold, no COLLISION)." % (NMIN, MAXW)) + "**", ""]
md.append("WEAK: " + "; ".join(weak[:6]) + (f"; ... ({len(weak)} items in weak.txt)" if len(weak) > 6 else "") if weak else "ok")
open(f"{O}/ab-score.md", "w").write("\n".join(md) + "\n"); open(f"{O}/ab.txt", "w").write("\n".join(raw)); open(f"{O}/weak.txt", "w").write("".join(w + "\n" for w in weak))
print("\n".join(md)); sys.exit(3 if weak else 0)
