#!/usr/bin/env python3
"""REMOVE WHEN: the vectorapi-native-ab-laptop study is finished. score.py OUTDIR: turns OUTDIR/ab/<unit>.<arm>.<k>.{txt,meta} into per-figure rounds jsonl, runs tools/ab.py --noise on each pair, writes OUTDIR/ab-score.md (the tables and the verdicts by the README rule),
OUTDIR/ab.txt (every ab.py output, '== <pair> <unit> <figure>' blocks), OUTDIR/weak.txt (one line per weakness; empty = not weak). The LAST line of ab-score.md is `ok` or `WEAK: ...`.
Arms: A = H0 (shipped image, Highway, the reference), B = P1 (master, Vector API on, compat, Panama), C = P3 (master, Vector API on, x86-64-v3, Panama), D = H1 (master, Vector API off, compat, Highway), Z = H0 again (A/A). Every arm is a fresh process on its own libarcadedb.so.
Pairs (ratio = compared / reference; < 1 means the compared arm is faster (time) / smaller (RSS) / cheaper (cost factor), for qps > 1 means the compared arm is faster; ab.py is fed the reference as its arm A and the compared arm as B, whose B/A is exactly this ratio):
  P1/H0, P3/H0 (the decision), H1/H0 (the GraalVM-version effect: Vector API off on both sides), P1/H1 (the Vector API effect: toolchain and -march fixed), P3/P1 (the -march effect, reported), Z/H0 (A/A).
RULE (README.md, written before any timed run). Per figure, n = clean pairs after ab.py drops round 0 and flagged pairs, [lo, hi] = 95% CI of the median per-round ratio, w = (hi - lo) / median:
  verdict: n < 10 -> too few pairs; CI contains 1.00, or lo >= 0.97 and hi <= 1.03 -> no difference; otherwise the compared arm or the reference is faster (smaller, cheaper, higher rate) by the direction of the CI.
  A/A: the same rule on Z vs A; clean = n >= 10 and verdict `no difference`.
GATING figures (build_s and the four search p50, per unit) of the four gating pairs (P1/H0, P3/H0, H1/H0, P1/H1) must have n >= 10, w <= 0.10 and no COLLISION; a verdict that claims a difference needs a clean A/A of that figure unless its whole CI lies outside [0.90, 1.10]. The A/A control itself needs
n >= 10 on every gating figure. Every kept run must report its arm's provider class and ONE libarcadedb.so sha256 per arm (A = Z, A B C D distinct). The runs must all have the same maximum heap. WEAK (exit 3) when any of these fails; exit 0 otherwise. Non-gating figures (p99, qps, load, RSS, safe-beam cost, P3/P1) are reported with
their verdicts and never make the study WEAK; a p99 verdict is only claimed when w <= 0.25. recall10_* figures are not ratios: per arm median / min / max over the kept runs, a difference of more than 0.01 to H0 is noted.
HEADLINE (per unit, per Vector-API arm P in {P1, P3}, against H0, on the five gating figures): `Vector API beats Highway` = build_s verdict says P faster AND at least 3 of the 4 p50 verdicts say P faster AND none says H0 faster; `Highway beats Vector API` = the mirror image; `no difference` = all five say no difference; any gating figure with
too few pairs = `inconclusive`; everything else = `mixed`. Version share (time figures only, both verdicts claim a difference in the same direction): ln(median H1/H0) / ln(median P1/H0), else `n/a`.
QUICK variant (OUT folder name starts with `quick-`, README "QUICK variant rule"; arms = those the OUT was started with, wheel.txt): n >= 7 (ab.py's minimum) instead of 10, no width rule; claim levels only `P slower by at least 2x` (CI lo >= 2.00), `P faster by at least 2x` (CI hi <= 0.50),
else `less than 2x apart, no finer claim`; A/A (Z/A) of every gating figure: CI contains 1.00 or lies inside [0.90, 1.10], else WEAK; COLLISION, identity (provider class, one sha256 per arm, A = Z, present non-Z arms distinct) and equal heap -> WEAK; headline `Highway is at least 2x faster` (build_s AND >= 3 of 4 p50 say P slower by at least 2x),
`the Vector API image is at least 2x faster` (mirror), else `mixed or under 2x`. Exit 3 (run_ab.sh tops up +2 rounds) only while a gating figure (pair or A/A) has fewer than 7 clean pairs; any other weakness is exit 0 with the WEAK line and weak.txt (more rounds do not repair it)."""
import glob, json, math, os, random, re, statistics, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); AB = os.path.join(H, "../../tools/ab.py"); NOISE = os.environ.get("SCORE_NOISE") or os.path.expanduser("~/build-scratch/laptop_noise.jsonl")  # SCORE_NOISE=none: no noise log (tests with synthetic rounds)
O = os.path.abspath(sys.argv[1]); D = os.path.join(O, "ab"); QUICK = os.path.basename(O).startswith("quick-"); NMIN = 7 if QUICK else 10   # QUICK: README "QUICK variant rule"
G = ["build_s", "fn_def_p50_ms", "fn_safe_p50_ms", "sql_def_p50_ms", "sql_safe_p50_ms"]
ORDER = ["vec128", "vec768", "vec1536"]; GATE = {u: G for u in ORDER}
DESC = {"vec128": "128-d SIFT, 100k", "vec768": "768-d clustered, 100k", "vec1536": "1536-d clustered, 100k"}
MODES = ["fn_def", "fn_safe", "sql_def", "sql_safe"]
ALLARMS = "ABCDZ"; ARMS = ALLARMS; NAME = {"A": "H0", "B": "P1", "C": "P3", "D": "H1", "Z": "H0-again"}
PROV = {"A": "NativeVectorizationProvider", "B": "PanamaVectorizationProvider", "C": "PanamaVectorizationProvider", "D": "NativeVectorizationProvider", "Z": "NativeVectorizationProvider"}
ROLE = {"A": "H0 shipped image, Highway", "B": "P1 master, Vector API on, compat, Panama", "C": "P3 master, Vector API on, x86-64-v3, Panama", "D": "H1 master, Vector API off, compat, Highway", "Z": "H0 again (A/A)"}
# key, title, reference arm, compared arm, (compared name, reference name), gating
PAIRS = [("p1_vs_h0", "P1 (Vector API on, compat, Panama) against H0 (shipped, Highway)", "A", "B", ("P1", "H0"), True),
         ("p3_vs_h0", "P3 (Vector API on, x86-64-v3, Panama) against H0 (shipped, Highway)", "A", "C", ("P3", "H0"), True),
         ("h1_vs_h0", "H1 (master, Vector API off, compat, Highway) against H0: the GraalVM-version effect", "A", "D", ("H1", "H0"), True),
         ("p1_vs_h1", "P1 against H1: the Vector API effect (same toolchain, same -march)", "D", "B", ("P1", "H1"), True),
         ("p3_vs_p1", "P3 against P1: the -march effect (reported, not gating)", "B", "C", ("P3", "P1"), False)]
units_txt = os.path.join(O, "units.txt")
UNITS = [u for u in ORDER if (not os.path.exists(units_txt) or u in open(units_txt).read().split())]
runs = {}   # (unit, arm, k) -> (values, meta)
info = {}   # (unit, arm, k) -> {"prov": class, "sha": lib sha256, "libok": str, "vmod": str}
for meta in glob.glob(f"{D}/*.meta"):
    p = os.path.basename(meta)[:-5].split(".")
    if len(p) != 3 or not p[2].isdigit() or p[1] not in ALLARMS: continue
    wl, arm, k = p[0], p[1], int(p[2]); f = meta[:-5] + ".txt"
    if not os.path.exists(f): continue
    t = open(f, errors="replace").read()
    if not re.search(r"^CHECK ok " + wl + r"\s*$", t, re.M): continue
    vals = {m.group(1): float(m.group(2)) for m in re.finditer(r"^RESULT (\w+) (\S+) \S+", t, re.M)}
    mp = re.search(r"^INFO provider arm=\w+ provider=(\S+) ", t, re.M); ml = re.search(r"^INFO lib arm=\w+ .*lib_ok=(\w+) lib_sha256=(\w+) vector_module=(\S+)", t, re.M)
    info[(wl, arm, k)] = {"prov": mp.group(1) if mp else "MISSING", "libok": ml.group(1) if ml else "MISSING", "sha": ml.group(2) if ml else "MISSING", "vmod": ml.group(3) if ml else "?"}
    mh = re.search(r"heap_max_mib=([\d.]+)", t)
    if mh: vals["heap_max_mib"] = float(mh.group(1))
    runs[(wl, arm, k)] = (vals, json.load(open(meta)))
# arms scored = the arms this OUT was started with (run_ab.sh wheel.txt: "... arms ABZ images ..."); no wheel.txt: all five (full) or the arms that have runs (quick)
wt = os.path.join(O, "wheel.txt"); mw = re.search(r" arms ([A-Z]+) images", open(wt).read()) if os.path.exists(wt) else None
ARMS = "".join(a for a in ALLARMS if (a in mw.group(1) if mw else (any(k[1] == a for k in runs) if QUICK else True)))
weak = []; short = False   # short: a gating figure has fewer than NMIN clean pairs (more rounds can repair that)
heaps = sorted({round(v.get("heap_max_mib", 0)) for (w, a, k), (v, m) in runs.items()})
if len(heaps) > 1: weak.append(f"the runs did not all get the same maximum heap (heap_max_mib {heaps}): the wheel default follows the RAM the process sees")
def kind(name):
    if name.endswith("_mib"): return "size"
    if name.endswith("_qps"): return "rate"
    if name.startswith("safe_cost"): return "cost"
    return "time"
def abrun(wl, name, other, ref):  # ab.py on the reference arm `ref` (labelled A in the file) vs `other` (labelled B) for one figure; ratio B/A = other/ref; returns ((n, med, lo, hi), collision, raw output) or None
    rows = []
    for (w, a, k), (vals, meta) in sorted(runs.items(), key=lambda kv: (kv[0][2], kv[0][1])):
        if w == wl and a in (ref, other) and name in vals: rows.append({"round": k, "arm": "A" if a == ref else "B", "value": vals[name], **meta})
    if not rows: return None
    p = f"{D}/fig-{wl}-{other}v{ref}-{name}.jsonl"; open(p, "w").write("\n".join(json.dumps(r) for r in rows) + "\n")
    out = subprocess.run([sys.executable, AB, p] + ([] if NOISE == "none" else ["--noise", NOISE]), capture_output=True, text=True).stdout
    n = int((re.search(r"clean pairs (\d+)", out) or [0, 0])[1]); m = re.search(r"median ratio B vs A ([\d.]+)  95% CI \[([\d.]+), ([\d.]+)\]", out)
    return (n, float(m.group(1)), float(m.group(2)), float(m.group(3))) if m else (n, None, None, None), "COLLISION:" in out, out
def verdict(n, med, lo, hi, kd, p99, names):  # names = (compared, reference)
    if QUICK:  # the only two claim levels of the quick variant (README): at least 2x either way, else no finer claim
        if n < NMIN or med is None: return "too few pairs"
        up, dn = {"time": ("slower", "faster"), "cost": ("costlier", "cheaper"), "size": ("larger", "smaller"), "rate": ("faster", "slower")}[kd]   # ratio compared / reference; for rates a high ratio is a faster compared arm
        if lo >= 2.00: return f"{names[0]} {up} by at least 2x"
        if hi <= 0.50: return f"{names[0]} {dn} by at least 2x"
        return "less than 2x apart, no finer claim"
    if n < 10 or med is None: return "too few pairs"
    if lo <= 1.0 <= hi or (lo >= 0.97 and hi <= 1.03): return "no difference"
    if p99 and (hi - lo) / med > 0.25: return "p99 inconclusive (wide)"
    w = {"time": "faster", "cost": "cheaper", "size": "smaller", "rate": "faster"}[kd]
    first = hi < 1.0 if kd != "rate" else lo > 1.0
    return f"{names[0]} {w}" if first else f"{names[1]} {w}"
def fmt(x): return "-" if x is None else ("%.3g" % x)
def boot(xs, seed=1):  # median and seeded percentile-bootstrap 95% interval of the median
    if len(xs) < 3: return (statistics.median(xs) if xs else None), None, None
    r = random.Random(seed); ms = sorted(statistics.median(r.choices(xs, k=len(xs))) for _ in range(5000)); return statistics.median(xs), ms[125], ms[4874]
def figures(wl, arm): return sorted({n for (w, a, k), (v, m) in runs.items() if w == wl and a == arm for n in v if n != "heap_max_mib" and not n.startswith("recall10_")}, key=lambda n: (n not in GATE[wl], n))
raw, aa, res = [], {}, {}
md = ["# ab.py score: vector index build and query in the native package, Highway (H0, H1) against the Java Vector API (P1, P3); one wheel (bindings 4d012f3114, engine e353330c5c), four libarcadedb.so images\n",
      f"Maximum heap seen: {heaps} MiB (0 = the native diag did not report one). ab.py --noise, ABBA, round 0 dropped. Every ratio is compared / reference: < 1 the compared arm is faster (time) / smaller (RSS) / cheaper (cost factor), > 1 the reference is; for qps > 1 the compared arm is faster. gate = the figure feeds the stop rule. "
      "The A/A column is Z against A (H0 against H0, the same bytes in two directories). H0 = the shipped image (GraalVM CE 25.4.4.1.1, Vector API off), P1/P3/H1 are built by GraalVM CE master e9274fd5f8 (25.6.0-dev).\n"]
if QUICK: md += [f"QUICK variant (README \"QUICK variant rule\"): arms {' '.join(ARMS)}; n >= 7 clean pairs; claim levels only 'at least 2x slower', 'at least 2x faster' or 'less than 2x apart, no finer claim'; A/A must contain 1.00 or lie inside [0.90, 1.10]; no width rule.\n"]
# ---- the A/A control first (Z vs A), every figure
md += ["## A/A control: H0 again (Z) against H0 (A)", "", "| unit | figure | gate | clean pairs | median Z/A | 95% CI | verdict |", "|---|---|---|---|---|---|---|"]
for wl in UNITS:
    for name in figures(wl, "A"):
        z = abrun(wl, name, "Z", "A")
        if z is None: continue
        (zn, zm, zl, zh), zcoll, zout = z; raw.append(f"== {wl} A/A Z vs A {name}\n{zout}"); kd = kind(name); zv = verdict(zn, zm, zl, zh, kd, name.endswith("_p99_ms"), ("H0-again", "H0"))
        aa[(wl, name)] = (zn, zm, zl, zh, (zn >= NMIN and zm is not None and (zl <= 1.0 <= zh or (zl >= 0.90 and zh <= 1.10))) if QUICK else (zn >= 10 and zv == "no difference"))
        if zcoll and name in GATE[wl]: weak.append(f"{wl} {name} A/A: COLLISION")
        md.append(f"| {wl} | {name} | {'yes' if name in GATE[wl] else ''} | {zn} | {fmt(zm)} | {'[%s, %s]' % (fmt(zl), fmt(zh)) if zm else '-'} | {zv} |")
for wl in UNITS:
    for g in GATE[wl]:
        a_ = aa.get((wl, g))
        if a_ is None or a_[0] < NMIN: weak.append(f"{wl} {g} A/A: {a_[0] if a_ else 0} clean pairs (need {NMIN})"); short = True
        elif QUICK and not a_[4]: weak.append(f"{wl} {g} A/A: Z/A {fmt(a_[1])} [{fmt(a_[2])}, {fmt(a_[3])}] neither contains 1.00 nor lies inside [0.90, 1.10]")
# ---- the pairs
res2 = {}
for key, title, ref, oth, nm, gating in PAIRS:
    if ref not in ARMS or oth not in ARMS: continue   # a subset of the arms (QUICK variant) scores the pairs it has
    md += ["", f"## {title}: ratio = {nm[0]} / {nm[1]}", "", f"| unit | figure | gate | clean pairs | median {nm[0]}/{nm[1]} | 95% CI | verdict | A/A (Z vs A) |", "|---|---|---|---|---|---|---|---|"]
    for wl in UNITS:
        for name in figures(wl, oth):
            x = abrun(wl, name, oth, ref)
            if x is None: continue
            (n, med, lo, hi), coll, out = x; raw.append(f"== {wl} {title} {name}\n{out}")
            gate = gating and name in GATE[wl]; kd = kind(name); v = verdict(n, med, lo, hi, kd, name.endswith("_p99_ms"), nm); a_ = aa.get((wl, name)); zc = bool(a_ and a_[4])
            res2[(key, wl, name)] = (n, med, lo, hi, v, coll, zc)
            if gate:
                if coll: weak.append(f"{wl} {name} [{key}]: COLLISION (another timed job overlapped; tools/ab.py)")
                if n < NMIN: weak.append(f"{wl} {name} [{key}]: {n} clean pairs (need {NMIN})"); short = True
                elif not QUICK and (hi - lo) / med > 0.10: weak.append(f"{wl} {name} [{key}]: relative CI width {(hi - lo) / med:.3f} > 0.10 ([{fmt(lo)}, {fmt(hi)}])")
                if not QUICK and v.startswith((nm[0] + " ", nm[1] + " ")) and not zc and not (hi < 0.90 or lo > 1.10): weak.append(f"{wl} {name} [{key}]: claims '{v}' [{fmt(lo)}, {fmt(hi)}] but the A/A control is not clean")
            md.append(f"| {wl} | {name} | {'yes' if gate else ''} | {n} | {fmt(med)} | {'[%s, %s]' % (fmt(lo), fmt(hi)) if med else '-'} | {v} | {'clean' if zc else 'NOT clean'} |")
    if gating:
        for wl in UNITS:
            for g in GATE[wl]:
                if (key, wl, g) not in res2: weak.append(f"{wl} {g} [{key}]: no figure yet (no clean-checked runs)"); short = True
# ---- the arms as they ran: provider class, library hash, Vector API module (from the INFO lines of every kept run)
md += ["", "## What each arm actually ran (kept runs; INFO provider and INFO lib lines)", "", "| arm | role | runs | provider class | libarcadedb.so sha256 | lib_ok | jdk.incubator.vector in the image |", "|---|---|---|---|---|---|---|"]
shas = {}
for arm in ARMS:
    seen = {}
    for (w, a, k), t in info.items():
        if a == arm and (w, a, k) in runs: seen.setdefault((t["prov"], t["sha"], t["libok"], t["vmod"]), []).append(k)
    for t, ks in sorted(seen.items()): md.append(f"| {arm} | {ROLE[arm]} | {len(ks)} | `{t[0]}` | `{t[1][:16]}...` | {t[2]} | {t[3]} |")
    shas[arm] = {t[1] for t in seen}
    if any(not t[0].endswith("." + PROV[arm]) for t in seen): weak.append(f"arm {arm}: a kept run did not use {PROV[arm]}")
    if any(t[2] != "True" for t in seen): weak.append(f"arm {arm}: a kept run did not map its own library (lib_ok)")
    if len(shas[arm]) > 1: weak.append(f"arm {arm}: the kept runs name more than one libarcadedb.so sha256")
if all(len(shas[a]) == 1 for a in ARMS):
    nz = [a for a in ARMS if a != "Z"]   # the arms that must be distinct images (all of A B C D in the full study, the present ones in a subset)
    if len({next(iter(shas[a])) for a in nz}) != len(nz): weak.append(f"arms {', '.join(nz)} did not run {({2: 'two', 3: 'three', 4: 'four'}).get(len(nz), len(nz))} distinct images")
    if "Z" in ARMS and "A" in ARMS and shas["Z"] != shas["A"]: weak.append("arm Z did not run the same bytes as arm A")
# ---- absolute figures per arm (kept runs, rounds >= 1; H0 = A and Z pooled)
def vals_of(wl, name, arms): return [v[name] for (w, a, k), (v, m) in sorted(runs.items()) if w == wl and a in arms and k >= 1 and name in v]
def cell(xs):
    m, lo, hi = boot(xs); return "-" if m is None else (f"{fmt(m)} [{fmt(lo)}, {fmt(hi)}] n={len(xs)}" if lo is not None else f"{fmt(m)} n={len(xs)}")
md += ["", "## Absolute figures per arm (kept runs, rounds >= 1; H0 = A and Z pooled; median [bootstrap 95% CI of the median], n)", "", "| unit | figure | H0 | P1 | P3 | H1 |", "|---|---|---|---|---|---|"]
for wl in UNITS:
    for name in ["build_s", "vec_load_s", "peak_rss_build_mib", "peak_rss_mib"] + [f"{m}_{s}" for m in MODES for s in ("p50_ms", "p99_ms", "qps")]:
        xs = [vals_of(wl, name, a) for a in ("AZ", "B", "C", "D")]
        if any(xs): md.append(f"| {wl} | {name} | " + " | ".join(cell(x) for x in xs) + " |")
# ---- recall per arm (an arm whose answers differ from H0 is reported)
md += ["", "## recall@10 on 300 queries per arm (reported, not timed; median [min, max] over the kept runs)", "", "| unit | arm | fn default | fn safe | sql default | sql safe |", "|---|---|---|---|---|---|"]
rec_note = []
for wl in UNITS:
    base = {m: vals_of(wl, f"recall10_{m}", "AZ") for m in MODES}
    for arm, arms in (("H0", "AZ"), ("P1", "B"), ("P3", "C"), ("H1", "D")):
        rc = {m: vals_of(wl, f"recall10_{m}", arms) for m in MODES}
        if not rc["fn_def"]: continue
        md.append(f"| {wl} | {arm} | " + " | ".join(f"{fmt(statistics.median(rc[m]))} [{fmt(min(rc[m]))}, {fmt(max(rc[m]))}]" for m in MODES) + " |")
        if arm != "H0" and base["fn_safe"] and abs(statistics.median(rc["fn_safe"]) - statistics.median(base["fn_safe"])) > 0.01: rec_note.append(f"{wl} {arm}: recall10 fn safe differs from H0 by {statistics.median(rc['fn_safe']) - statistics.median(base['fn_safe']):+.3f}")
if rec_note: md += ["", "Recall notes (the arms are the same engine and data, so a difference means a different numeric path): " + "; ".join(rec_note)]
# ---- headline: per unit, per Vector-API arm against H0
if not QUICK:
    def headline(key, wl):
        xs = [res2.get((key, wl, g)) for g in G]
        if any(x is None for x in xs): return "no figure yet"
        vs = [x[4] for x in xs]
        if any(v == "too few pairs" for v in vs): return "inconclusive"
        nm = [p for p in PAIRS if p[0] == key][0][4]
        if all(v == "no difference" for v in vs): return "no difference"
        pf = [v == f"{nm[0]} faster" for v in vs]; hf = [v == f"{nm[1]} faster" for v in vs]
        if pf[0] and sum(pf[1:]) >= 3 and not any(hf): return "Vector API beats Highway"
        if hf[0] and sum(hf[1:]) >= 3 and not any(pf): return "Highway beats Vector API"
        return "mixed"
    md += ["", "## Headline (README rule): the Vector API image against the shipped Highway default, per unit", "", "| unit | P1 (compat) vs H0 | P3 (x86-64-v3) vs H0 | H1 vs H0 (version effect) | P1 vs H1 (Vector API effect) |", "|---|---|---|---|---|"]
    def hl_other(key, wl):  # same classifier text for the version / API rows, expressed in the pair's own names
        xs = [res2.get((key, wl, g)) for g in G]
        if any(x is None for x in xs): return "no figure yet"
        vs = [x[4] for x in xs]
        if any(v == "too few pairs" for v in vs): return "inconclusive"
        if all(v == "no difference" for v in vs): return "no difference"
        return "; ".join(f"{g.replace('_p50_ms', '')}: {v}" for g, v in zip(G, vs) if v != "no difference")
    for wl in UNITS: md.append(f"| {wl} | {headline('p1_vs_h0', wl)} | {headline('p3_vs_h0', wl)} | {hl_other('h1_vs_h0', wl)} | {hl_other('p1_vs_h1', wl)} |")
    # ---- version share (time figures, both claim a difference in the same direction)
    md += ["", "## Share of the P1-against-H0 effect that is the GraalVM version (ln(H1/H0) / ln(P1/H0); only where both verdicts claim a difference in the same direction)", "", "| unit | figure | P1/H0 | H1/H0 | P1/H1 | version share |", "|---|---|---|---|---|---|"]
    for wl in UNITS:
        for g in G:
            a, b, c = res2.get(("p1_vs_h0", wl, g)), res2.get(("h1_vs_h0", wl, g)), res2.get(("p1_vs_h1", wl, g))
            if not (a and b and a[1] and b[1]): continue
            both = a[4].endswith("faster") and b[4].endswith("faster") and ((a[1] < 1) == (b[1] < 1)) and a[1] != 1.0
            share = "%.0f%%" % (100 * math.log(b[1]) / math.log(a[1])) if both else "n/a"
            md.append(f"| {wl} | {g} | {fmt(a[1])} | {fmt(b[1])} | {fmt(c[1]) if c else '-'} | {share} |")
else:  # QUICK headline (README): per unit and P against H0, from the five gating figures; the verdict strings carry the 2x claim levels
    def qsign(v, nm): return 1 if v == f"{nm[0]} slower by at least 2x" else -1 if v == f"{nm[0]} faster by at least 2x" else 0
    def qheadline(key, wl):
        xs = [res2.get((key, wl, g)) for g in G]
        if any(x is None for x in xs): return "no figure yet"
        vs = [x[4] for x in xs]
        if any(v == "too few pairs" for v in vs): return "inconclusive (too few pairs)"
        nm = [p for p in PAIRS if p[0] == key][0][4]; ss = [qsign(v, nm) for v in vs]
        if ss[0] == 1 and sum(s == 1 for s in ss[1:]) >= 3: return "Highway is at least 2x faster"
        if ss[0] == -1 and sum(s == -1 for s in ss[1:]) >= 3: return "the Vector API image is at least 2x faster"
        return "mixed or under 2x"
    qk = [(k, t) for k, t, r, o in (("p1_vs_h0", "P1 (compat) vs H0", "A", "B"), ("p3_vs_h0", "P3 (x86-64-v3) vs H0", "A", "C")) if r in ARMS and o in ARMS]
    md += ["", "## Headline (QUICK rule): the Vector API image against the shipped Highway default, per unit", "", "| unit | " + " | ".join(t for k, t in qk) + " |", "|---|" + "---|" * len(qk)]
    for wl in UNITS: md.append(f"| {wl} | " + " | ".join(qheadline(k, wl) for k, t in qk) + " |")
def line(key, wl, name):
    x = res2.get((key, wl, name)); return f"{DESC[wl]} {name}: " + (f"{fmt(x[1])} [{fmt(x[2])}, {fmt(x[3])}] n={x[0]}, **{x[4]}**" if x and x[1] else "no figure")
md += ["", "## Rows for the native default-provider decision (generated; ratio compared / reference, 95% CI, verdict)", ""]
for key, title, ref, oth, nm, gating in PAIRS[:4]:
    if ref not in ARMS or oth not in ARMS: continue
    md.append(f"- **{title}**")
    for ttl, names in (("Index build", ["build_s"]), ("p50 default beam", ["fn_def_p50_ms", "sql_def_p50_ms"]), ("p50 safe beam", ["fn_safe_p50_ms", "sql_safe_p50_ms"]), ("p99 (reported)", [f"{m}_p99_ms" for m in MODES]), ("serial qps (reported)", [f"{m}_qps" for m in MODES])):
        for wl in UNITS:
            for nmx in names: md.append(f"  - {ttl}: {line(key, wl, nmx)}")
if weak: md.append("\nWeak list:\n" + "\n".join("- " + w for w in weak))
open(f"{O}/ab.txt", "w").write("\n".join(raw)); open(f"{O}/weak.txt", "w").write("".join(w + "\n" for w in weak))
md.append("")
md.append("WEAK: " + "; ".join(weak[:6]) + (f"; ... ({len(weak)} items in weak.txt)" if len(weak) > 6 else "") if weak else "ok")
open(f"{O}/ab-score.md", "w").write("\n".join(md) + "\n"); print("\n".join(md)); sys.exit(3 if (short if QUICK else weak) else 0)   # QUICK: top up only while a gating figure has < 7 clean pairs; other weaknesses are final (exit 0, WEAK line, weak.txt)
