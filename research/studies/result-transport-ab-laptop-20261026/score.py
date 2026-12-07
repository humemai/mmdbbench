#!/usr/bin/env python3
"""REMOVE WHEN: the result-transport-ab-laptop study is finished. score.py OUTDIR: turns OUTDIR/ab/<wl>.<arm>.<k>.{txt,meta} into per-figure rounds jsonl, runs tools/ab.py --noise on each pair, writes OUTDIR/ab-score.md (tables + verdicts by the README rule), OUTDIR/ab.txt (every ab.py output,
'== <pair> <figure>' blocks) and OUTDIR/weak.txt (one line per weakness; empty = not weak). Exit 3 = something is weak (the runner tops up), 0 = ok. Last line of ab-score.md: `ok` or `WEAK ...`.
Arms: A = native wheel (reference), B = JVM wheel, Z = native again (A/A control). ab.py ratio = compared arm / A, so B/A = JVM / native; the tables show native / JVM = 1 / (B/A) with the CI inverted (< 1: native faster).
Figures: <path>_<count label> (seconds; label 1k, 100k, 1M; GATING at 100k and 1M, 1k reported only), peak_rss_mib and timed_phase_s per unit (reported). Per-path rss_* values stay in the run files.
RULE (README.md, written before any timed run), per gating figure: WEAK if < 10 clean pairs (B vs A), or the 95% CI of the median ratio is wider than 0.10 x the median, or the A/A figure (Z vs A) has < 10 clean pairs, or the A/A CI excludes 1.00 AND the B/A CI overlaps the A/A CI (the bias of the
measurement is as big as the effect), or a COLLISION. Else the verdict: `same` if the native/JVM CI contains 1.00 or lies inside 0.97..1.03; otherwise `native faster` / `JVM faster` by the median. A figure that no run of a wheel produced (error on that wheel) is `ERR native` / `ERR JVM` / `ERR both` (a finding, not weak).
Study-level weak: any gating figure WEAK, a COLLISION, a heap_max_mib that differs between runs of one wheel, or an INFO digest that differs between runs of the same wheel (A and Z are the same wheel). A digest that differs BETWEEN the wheels is listed as a finding. Outliers: a non-weak gating figure whose
native/JVM median is outside 1/1.5..1.5."""
import glob, json, os, re, statistics, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); AB = os.path.join(H, "../../tools/ab.py"); NOISE = os.environ.get("SCORE_NOISE") or os.path.expanduser("~/build-scratch/laptop_noise.jsonl")  # SCORE_NOISE=none: tests with synthetic rounds
O = os.path.abspath(sys.argv[1]); D = os.path.join(O, "ab")
WIDTHS = ("narrow", "wide", "vec128", "vec768"); LABELS = ("1k", "100k", "1M"); GATE = ("100k", "1M")
PATHS = ("iter_get", "iter_dict", "iter_dicts", "list_rs", "to_list", "first", "count", "to_json_list", "iter_json_batches", "to_columns", "to_arrow", "to_dataframe", "to_polars", "to_list_rec", "iter_get_rec")
ROWPATHS = ("iter_dicts", "to_list", "to_json_list", "iter_json_batches"); COLPATHS = ("to_columns", "to_arrow", "to_dataframe", "to_polars")
runs = {}  # (wl, arm, k) -> (values, meta, digests)
for meta in glob.glob(f"{D}/*.meta"):
    p = os.path.basename(meta)[:-5].split(".")
    if len(p) != 3 or not p[2].isdigit(): continue
    wl, arm, k = p[0], p[1], int(p[2]); f = meta[:-5] + ".txt"
    if not os.path.exists(f): continue
    t = open(f, errors="replace").read()
    if not re.search(r"^CHECK ok " + wl + r"\s*$", t, re.M): continue
    runs[(wl, arm, k)] = ({m.group(1): float(m.group(2)) for m in re.finditer(r"^RESULT (\w+) (\S+) \S+", t, re.M)}, json.load(open(meta)), dict(re.findall(r"^INFO digest (\w+) (\w+)", t, re.M)))
weak, raw, res = [], [], {}  # res[(wl, arm, fig)] = (clean pairs, median, lo, hi, collision)
findings = []
def names_of(wl): return sorted({n for (w, a, k), (v, m, d) in runs.items() if w == wl for n in v if not n.startswith("rss_") and n not in ("rss_pre_mib", "heap_max_mib")})
def stats(wl, arm, name):  # run ab.py for compared arm `arm` against A on figure `name`
    rows = []
    for (w, a, k), (vals, meta, _) in sorted(runs.items(), key=lambda kv: (kv[0][2], kv[0][1])):
        if w == wl and a in ("A", arm) and name in vals: rows.append({"round": k, "arm": "A" if a == "A" else "B", "value": vals[name], **meta})
    if not any(r["arm"] == "B" for r in rows) or not any(r["arm"] == "A" for r in rows): return None
    p = f"{D}/fig-{wl}-{arm}vA-{name}.jsonl"; open(p, "w").write("\n".join(json.dumps(r) for r in rows) + "\n")
    out = subprocess.run([sys.executable, AB, p] + ([] if NOISE == "none" else ["--noise", NOISE]), capture_output=True, text=True).stdout
    raw.append(f"== {wl} {arm} vs A {name}\n{out}")
    n = int((re.search(r"clean pairs (\d+)", out) or [0, 0])[1]); med = re.search(r"median ratio B vs A ([\d.]+)  95% CI \[([\d.]+), ([\d.]+)\]", out)
    return (n, float(med.group(1)) if med else None, float(med.group(2)) if med else None, float(med.group(3)) if med else None, "COLLISION:" in out)
# consistency checks: heap per wheel, digests per wheel
for wl in WIDTHS:
    for cls, arms in (("native", ("A", "Z")), ("JVM", ("B",))):
        hs = sorted({round(v.get("heap_max_mib", 0)) for (w, a, k), (v, m, d) in runs.items() if w == wl and a in arms})
        if len(hs) > 1 or 0 in hs: weak.append(f"{wl} {cls}: runs did not all get the same heap (heap_max_mib {hs})")
        dg = {}
        for (w, a, k), (v, m, d) in runs.items():
            if w == wl and a in arms:
                for pth, h in d.items(): dg.setdefault(pth, set()).add(h)
        for pth, hs_ in dg.items():
            if len(hs_) > 1: weak.append(f"{wl} {cls}: digest of {pth} differs between runs of the same wheel ({sorted(hs_)})")
    dn = {pth for (w, a, k), (v, m, d) in runs.items() if w == wl and a in ("A", "Z") for pth in d};
    for pth in sorted(dn):
        hn = {d[pth] for (w, a, k), (v, m, d) in runs.items() if w == wl and a in ("A", "Z") and pth in d}; hj = {d[pth] for (w, a, k), (v, m, d) in runs.items() if w == wl and a == "B" and pth in d}
        if hn and hj and hn != hj: findings.append(f"{wl}: decoded rows of {pth} differ between the wheels (native {sorted(hn)}, JVM {sorted(hj)})")
def inv(s): n, med, lo, hi, c = s; return (n, 1 / med, 1 / hi, 1 / lo, c)
cell, absmed = {}, {}  # cell[(wl, fig)] = (code, text, nj tuple); absmed[(wl, fig)] = (native s, jvm s)
for wl in WIDTHS:
    for name in names_of(wl):
        label = name.rsplit("_", 1)[-1] if name.rsplit("_", 1)[-1] in LABELS else ""; gate = label in GATE
        sb, sz = stats(wl, "B", name), stats(wl, "Z", name)
        an = [vals[name] for (w, a, k), (vals, m, d) in runs.items() if w == wl and a == "A" and k >= 1 and name in vals]; bn = [vals[name] for (w, a, k), (vals, m, d) in runs.items() if w == wl and a == "B" and k >= 1 and name in vals]
        absmed[(wl, name)] = (statistics.median(an) if an else None, statistics.median(bn) if bn else None)
        if sb is None or sb[1] is None:
            if label and (an or bn) and not (an and bn): cell[(wl, name)] = ("ERR", "ERR " + ("JVM" if not bn else "native"), None); continue
            if gate and (an and bn): weak.append(f"{wl} {name}: no usable pairs"); cell[(wl, name)] = ("WEAK", "WEAK (no pairs)", None)
            continue
        n, med, lo, hi, coll = sb; nj = inv(sb); reasons = []
        if n < 10: reasons.append(f"{n} clean pairs")
        if hi - lo > 0.10 * med: reasons.append(f"CI [{lo}, {hi}] wider than 0.10 x median")
        if coll: reasons.append("COLLISION")
        if name.startswith(("peak_rss", "timed_phase")) or not label: gate_fig = False
        else: gate_fig = gate
        if gate_fig:
            if sz is None or sz[0] < 10 or sz[1] is None: reasons.append("A/A has < 10 clean pairs")
            elif not (sz[2] <= 1.0 <= sz[3]) and not (hi < sz[2] or lo > sz[3]): reasons.append(f"A/A CI [{sz[2]}, {sz[3]}] excludes 1.00 and overlaps the B/A CI")
        _, m2, lo2, hi2, _ = nj
        if reasons: code = "W"; txt = "WEAK"
        elif lo2 <= 1.0 <= hi2 or (lo2 >= 0.97 and hi2 <= 1.03): code, txt = "=", "same"
        elif m2 < 1: code, txt = "N", "native faster"
        else: code, txt = "J", "JVM faster"
        if gate_fig and reasons: weak.append(f"{wl} {name}: " + "; ".join(reasons))
        cell[(wl, name)] = (code, txt, (n, m2, lo2, hi2), sz, "; ".join(reasons))
# ---- markdown
ncl = sorted({k for (w, a, k) in runs}); md = ["# ab.py score: every way of reading a result, native wheel vs JVM wheel (arcadedb 26.11.1.post2, bindings 1454809004 + engine a3a5d12457)\n",
      f"Kept runs: {len(runs)} (rounds {ncl[0] if ncl else '-'}..{ncl[-1] if ncl else '-'}); ab.py --noise, ABBA, round 0 dropped. Cells: native / JVM median ratio [95% CI] and the verdict (N native faster, J JVM faster, = no difference, W weak); < 1 = native faster. Gating figures: 100k and 1M rows; 1k is reported only (marked r).\n"]
for wl in WIDTHS:
    if not any(w == wl for (w, a, k) in runs): continue
    md += [f"\n## {wl}: native / JVM time ratio (wall of query + read path until the result is in hand)\n", "| path | 1k (r) | 100k | 1M |", "|---|---|---|---|"]
    for pth in PATHS:
        cs = []
        for lb in LABELS:
            c = cell.get((wl, f"{pth}_{lb}"))
            if c is None: cs.append("-")
            elif c[2] is None: cs.append(c[1])
            else: n, m2, lo2, hi2 = c[2]; cs.append(f"{m2:.3f} [{lo2:.3f}, {hi2:.3f}] {c[0]}")
        md.append(f"| {pth} | " + " | ".join(cs) + " |")
    md += [f"\n### {wl}: median wall in ms, native | JVM (rounds >= 1)\n", "| path | 1k | 100k | 1M |", "|---|---|---|---|"]
    for pth in PATHS:
        cs = []
        for lb in LABELS:
            v = absmed.get((wl, f"{pth}_{lb}"))
            cs.append("-" if v is None else "%s | %s" % tuple("-" if x is None else ("%.2f" % (x * 1000) if x < 10 else "%.0f" % (x * 1000)) for x in v))
        md.append(f"| {pth} | " + " | ".join(cs) + " |")
    md.append("");
    for fg in ("peak_rss_mib", "timed_phase_s"):
        c = cell.get((wl, fg)); v = absmed.get((wl, fg))
        if c and c[2]: md.append(f"- {fg}: native / JVM {c[2][1]:.3f} [{c[2][2]:.3f}, {c[2][3]:.3f}] ({c[2][0]} clean pairs; native {v[0]:.4g}, JVM {v[1]:.4g}) reported only")
    md += ["", f"Fastest row-returning path per wheel (median, rounds >= 1; {', '.join(ROWPATHS)}) and fastest columnar path ({', '.join(COLPATHS)}):", "", "| count | native rows | JVM rows | native columnar | JVM columnar |", "|---|---|---|---|---|"]
    for lb in GATE:
        def best(ps, i):
            c = [(absmed[(wl, f"{p}_{lb}")][i], p) for p in ps if (wl, f"{p}_{lb}") in absmed and absmed[(wl, f"{p}_{lb}")][i] is not None]
            return "%s %.0f ms" % (min(c)[1], min(c)[0] * 1000) if c else "-"
        md.append(f"| {lb} | {best(ROWPATHS, 0)} | {best(ROWPATHS, 1)} | {best(COLPATHS, 0)} | {best(COLPATHS, 1)} |")
outl = [f"{wl} {name}: native / JVM {c[2][1]:.2f} [{c[2][2]:.2f}, {c[2][3]:.2f}]" for (wl, name), c in sorted(cell.items()) if c[0] in "NJ" and c[2] and name.rsplit("_", 1)[-1] in GATE and not (1 / 1.5 <= c[2][1] <= 1.5)]
errs = [f"{wl} {name}: {c[1]}" for (wl, name), c in sorted(cell.items()) if c[0] == "ERR"]
cnt = {k: sum(1 for (w, n), c in cell.items() if c[0] == k and n.rsplit('_', 1)[-1] in GATE) for k in "NJ=W"}
md += ["", "## Summary of the gating figures (100k and 1M)", "", f"native faster {cnt['N']}, JVM faster {cnt['J']}, no difference {cnt['=']}, weak {cnt['W']}.", "", "Outliers (non-weak gating figures where one wheel is more than 1.5x slower):", ""] + (["- " + x for x in outl] or ["- none"])
md += ["", "Errors (a path that no run of one wheel produced):", ""] + (["- " + x for x in errs] or ["- none"]) + ["", "Digest findings (decoded rows differ between the wheels):", ""] + (["- " + x for x in findings] or ["- none"])
md.append("\n**Result: " + (f"WEAK ({len(weak)} item(s); first: " + "; ".join(weak[:6]) + "), not reportable until rerun." if weak else "ok (every gating figure has >= 10 clean pairs, a CI no wider than 0.10 x its median and a clean A/A; heaps and digests agree within each wheel).") + "**")
md.append("ok" if not weak else "WEAK " + str(len(weak)))
open(f"{O}/ab-score.md", "w").write("\n".join(md) + "\n"); open(f"{O}/ab.txt", "w").write("\n".join(raw)); open(f"{O}/weak.txt", "w").write("".join(w + "\n" for w in weak))
print("\n".join(md)); sys.exit(3 if weak else 0)
