#!/usr/bin/env python3
"""REMOVE WHEN: the vector-wheels-ab-laptop study is finished. score.py OUTDIR: turns OUTDIR/ab/<unit>.<arm>.<k>.{txt,meta} into per-figure rounds jsonl, runs tools/ab.py --noise on each, writes OUTDIR/ab-score.md (the tables and the
verdicts by the README rule), OUTDIR/ab.txt (every ab.py output, '== <pair> <unit> <figure>' blocks: night_score.sh reads it) and OUTDIR/weak.txt (one line per weakness; empty = not weak). The LAST line of ab-score.md is `ok` or `WEAK: ...`.
Arms: A = native with the default provider (the reference), B = JVM, Z = native again (A/A), H = the same native wheel with ARCADEDB_VECTOR_PROVIDER=native (jvector Highway; amendment 2026-10-30). Pairs: native vs JVM (A, B), native-hwy vs native (A, H), native-hwy vs JVM (B, H), A/A (A, Z); the same rule for all. ab.py is fed the reference as arm A and the compared arm as B, so its ratio is compared/A: JVM/native for B, native/native for Z. The REPORTED ratio is native/JVM = 1/(JVM/native),
with the CI inverted: for a time or a size figure < 1 means native is faster / smaller; for a rate (qps) > 1 means native is faster.
RULE (README.md, written before any timed run). Per figure, n = clean pairs after ab.py drops round 0 and flagged pairs, [lo, hi] = 95% CI of the median per-round ratio native/JVM, w = (hi - lo) / median (relative width, accepted where the ratio is far from 1):
  verdict: n < 10 -> too few pairs; CI contains 1.00, or lo >= 0.97 and hi <= 1.03 -> no difference; otherwise native or JVM faster (smaller / higher rate) by the direction of the CI.
  A/A: the same rule on Z vs A; clean = n >= 10 and verdict `no difference`.
GATING figures (GATE below: build_s and the four search p50) must have n >= 10, w <= 0.10 and no COLLISION; a verdict that claims a difference needs a clean A/A of that figure unless its whole CI lies outside [0.90, 1.10]. The runs of one backend must all have
the same maximum heap. WEAK (exit 3) when any of these fails; exit 0 otherwise. Non-gating figures (p99, qps, load, RSS, safe-beam cost factors) are reported with their verdicts and never make the study WEAK; a p99 verdict is only claimed when w <= 0.25
(p99 of 2000 queries is its 20th largest value), otherwise it reads `p99 inconclusive (wide)`. recall10_* figures are not ratios: per arm median / min / max over the kept runs, native vs JVM difference reported."""
import glob, json, math, os, random, re, statistics, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); AB = os.path.join(H, "../../tools/ab.py"); NOISE = os.environ.get("SCORE_NOISE") or os.path.expanduser("~/build-scratch/laptop_noise.jsonl")  # SCORE_NOISE=none: no noise log (tests with synthetic rounds)
O = os.path.abspath(sys.argv[1]); D = os.path.join(O, "ab")
G = ["build_s", "fn_def_p50_ms", "fn_safe_p50_ms", "sql_def_p50_ms", "sql_safe_p50_ms"]
ORDER = ["vec128", "vec768", "vec1536"]; GATE = {u: G for u in ORDER}
DESC = {"vec128": "128-d SIFT, 100k", "vec768": "768-d clustered, 100k", "vec1536": "1536-d clustered, 100k"}
MODES = ["fn_def", "fn_safe", "sql_def", "sql_safe"]
units_txt = os.path.join(O, "units.txt")
UNITS = [u for u in ORDER if (not os.path.exists(units_txt) or u in open(units_txt).read().split())]
runs = {}  # (unit, arm, k) -> (values, meta)
provs = {}  # (unit, arm, k) -> (provider class, util class, isa) as the run reported it
for meta in glob.glob(f"{D}/*.meta"):
    p = os.path.basename(meta)[:-5].split(".")
    if len(p) != 3 or not p[2].isdigit(): continue
    wl, arm, k = p[0], p[1], int(p[2]); f = meta[:-5] + ".txt"
    if not os.path.exists(f): continue
    t = open(f, errors="replace").read()
    if not re.search(r"^CHECK ok " + wl + r"\s*$", t, re.M): continue
    vals = {m.group(1): float(m.group(2)) for m in re.finditer(r"^RESULT (\w+) (\S+) \S+", t, re.M)}
    mp = re.search(r"^INFO provider arm=\w+ provider=(\S+) util=(\S+) isa=(\S+)", t, re.M)
    provs[(wl, arm, k)] = mp.groups() if mp else ("MISSING", "-", "-")
    mh = re.search(r"heap_max_mib=([\d.]+)", t)
    if mh: vals["heap_max_mib"] = float(mh.group(1))
    runs[(wl, arm, k)] = (vals, json.load(open(meta)))
weak = []
heaps = {"native": sorted({round(v.get("heap_max_mib", 0)) for (w, a, k), (v, m) in runs.items() if a in ("A", "Z", "H")}), "jvm": sorted({round(v.get("heap_max_mib", 0)) for (w, a, k), (v, m) in runs.items() if a == "B"})}
for b, hs in heaps.items():
    if len(hs) > 1: weak.append(f"the {b} runs did not all get the same maximum heap (heap_max_mib {hs}): the wheel default follows the RAM the process sees")
def kind(name):
    if name.endswith("_mib"): return "size"
    if name.endswith("_qps"): return "rate"
    if name.startswith("safe_cost"): return "cost"
    return "time"
def abrun(wl, name, other, ref="A"):  # ab.py on reference arm `ref` (labelled A in the file) vs `other` (labelled B) for one figure; ratio = other / ref; returns ((n, med_ab, lo_ab, hi_ab), collision, raw output)
    rows = []
    for (w, a, k), (vals, meta) in sorted(runs.items(), key=lambda kv: (kv[0][2], kv[0][1])):
        if w == wl and a in (ref, other) and name in vals: rows.append({"round": k, "arm": "A" if a == ref else "B", "value": vals[name], **meta})
    if not rows: return None
    p = f"{D}/fig-{wl}-{other}v{ref}-{name}.jsonl"; open(p, "w").write("\n".join(json.dumps(r) for r in rows) + "\n")
    out = subprocess.run([sys.executable, AB, p] + ([] if NOISE == "none" else ["--noise", NOISE]), capture_output=True, text=True).stdout
    n = int((re.search(r"clean pairs (\d+)", out) or [0, 0])[1]); m = re.search(r"median ratio B vs A ([\d.]+)  95% CI \[([\d.]+), ([\d.]+)\]", out)
    return (n, float(m.group(1)), float(m.group(2)), float(m.group(3))) if m else (n, None, None, None), "COLLISION:" in out, out
def verdict(n, med, lo, hi, kd, p99=False, names=("native", "JVM")):
    if n < 10 or med is None: return "too few pairs"
    if lo <= 1.0 <= hi or (lo >= 0.97 and hi <= 1.03): return "no difference"
    if p99 and (hi - lo) / med > 0.25: return "p99 inconclusive (wide)"
    w = {"time": "faster", "cost": "cheaper", "size": "smaller", "rate": "faster"}[kd]
    native = hi < 1.0 if kd != "rate" else lo > 1.0
    return f"{names[0]} {w}" if native else f"{names[1]} {w}"
def fmt(x): return "-" if x is None else ("%.3g" % x)
def boot(xs, seed=1):  # median and seeded percentile-bootstrap 95% interval of the median
    if len(xs) < 3: return (statistics.median(xs) if xs else None), None, None
    r = random.Random(seed); ms = sorted(statistics.median(r.choices(xs, k=len(xs))) for _ in range(5000)); return statistics.median(xs), ms[125], ms[4874]
raw, res, aa = [], {}, {}
md = ["# ab.py score: vector workloads, native `arcadedb` (default provider and with the Highway provider) or `arcadedb-jvm` (released pair, bindings 2f28a328be, engine a3a5d12457, 26.11.1)\n",
      f"Maximum heap seen: native {heaps['native']} MiB, JVM {heaps['jvm']} MiB (0 = the native diag did not report one). ab.py --noise, ABBA, round 0 dropped. The reported ratio is native / JVM: < 1 native is faster (time) / smaller (RSS) / cheaper (cost factor), "
      "> 1 the JVM is; for qps > 1 is native faster. gate = the figure feeds the stop rule. The A/A column is the same rule on native vs native (Z vs A). The native image links engine 26.10.2 and the JVM wheel ships 26.11.1-SNAPSHOT jars: a difference mixes runtime and engine version.\n",
      "| unit | figure | gate | clean pairs | median native/JVM | 95% CI | verdict | A/A pairs | A/A median [CI] | A/A |", "|---|---|---|---|---|---|---|---|---|---|"]
for wl in UNITS:
    names = sorted({n for (w, a, k), (v, m) in runs.items() if w == wl for n in v if n != "heap_max_mib" and not n.startswith("recall10_")}, key=lambda n: (n not in GATE[wl], n))
    for name in names:
        r = abrun(wl, name, "B")
        if r is None: continue
        (n, med, lo, hi), coll, out = r; raw.append(f"== {wl} JVM vs native {name}\n{out}")
        gate = name in GATE[wl]; kd = kind(name); p99 = name.endswith("_p99_ms")
        if med is not None: m2, l2, h2 = 1 / max(med, 1e-9), 1 / max(hi, 1e-9), 1 / max(lo, 1e-9)   # native / JVM
        else: m2 = l2 = h2 = None
        v = verdict(n, m2, l2, h2, kd, p99)
        z = abrun(wl, name, "Z"); zv = "-"; zc = False; zn = 0
        if z is not None:
            (zn, zm, zl, zh), zcoll, zout = z; raw.append(f"== {wl} native Z vs A (A/A) {name}\n{zout}"); zv = verdict(zn, zm, zl, zh, kd); zc = zn >= 10 and zv == "no difference"
            aa[(wl, name)] = (zn, zm, zl, zh, zc)
            if zcoll and gate: weak.append(f"{wl} {name} A/A: COLLISION")
        res[(wl, name)] = (n, m2, l2, h2, v, coll, zc)
        if gate:
            if coll: weak.append(f"{wl} {name}: COLLISION (another timed job overlapped; tools/ab.py)")
            if n < 10: weak.append(f"{wl} {name}: {n} clean pairs (need 10)")
            elif (h2 - l2) / m2 > 0.10: weak.append(f"{wl} {name}: relative CI width {(h2 - l2) / m2:.3f} > 0.10 ([{fmt(l2)}, {fmt(h2)}])")
            if z is None or zn < 10: weak.append(f"{wl} {name} A/A: {zn if z else 0} clean pairs (need 10)")
            elif v.startswith(("native ", "JVM ")) and not zc and not (h2 < 0.90 or l2 > 1.10): weak.append(f"{wl} {name}: claims '{v}' [{fmt(l2)}, {fmt(h2)}] but the A/A control is not clean (Z/A median {fmt(zm)}, CI [{fmt(zl)}, {fmt(zh)}])")
        zs = "%s [%s, %s]" % (fmt(zm), fmt(zl), fmt(zh)) if z is not None and zm is not None else "-"
        md.append(f"| {wl} | {name} | {'yes' if gate else ''} | {n} | {fmt(m2)} | {'[%s, %s]' % (fmt(l2), fmt(h2))if m2 else '-'} | {v} | {zn if z else 0} | {zs} | {'clean' if zc else 'NOT clean'} |")
    for g in GATE[wl]:
        if (wl, g) not in res: weak.append(f"{wl} {g}: no figure yet (no clean-checked runs)")
# ---- amendment 2026-10-30: the two native paths. Pairs H vs A (native-hwy / native-default) and H vs B (native-hwy / JVM), the same rule, ratio = first / second = ab.py's B vs A with H as "other"
PAIRS = [("hwy_vs_native", "native-hwy against native (default scalar provider)", "A", "H", ("native-hwy", "native-default")),
         ("hwy_vs_jvm", "native-hwy against the JVM wheel", "B", "H", ("native-hwy", "JVM"))]
res2 = {}
for key, title, ref, oth, nm in PAIRS:
    md += ["", f"## {title} (amendment 2026-10-30): ratio = {nm[0]} / {nm[1]}; < 1 means {nm[0]} is faster (time) / smaller (RSS) / cheaper (cost factor), qps > 1 means {nm[0]} is faster; the A/A column is Z against A (the same control for every pair)", "",
           f"| unit | figure | gate | clean pairs | median {nm[0]}/{nm[1]} | 95% CI | verdict | A/A (Z vs A) |", "|---|---|---|---|---|---|---|---|"]
    for wl in UNITS:
        names = sorted({n for (w, a, k), (v, m) in runs.items() if w == wl and a == oth for n in v if n != "heap_max_mib" and not n.startswith("recall10_")}, key=lambda n: (n not in GATE[wl], n))
        for name in names:
            x = abrun(wl, name, oth, ref)
            if x is None: continue
            (n, med, lo, hi), coll, out = x; raw.append(f"== {wl} {title} {name}\n{out}")
            gate = name in GATE[wl]; kd = kind(name); p99 = name.endswith("_p99_ms")
            v = verdict(n, med, lo, hi, kd, p99, nm); a_ = aa.get((wl, name)); zc = bool(a_ and a_[4])
            res2[(key, wl, name)] = (n, med, lo, hi, v, coll, zc)
            if gate:
                if coll: weak.append(f"{wl} {name} [{key}]: COLLISION (another timed job overlapped; tools/ab.py)")
                if n < 10: weak.append(f"{wl} {name} [{key}]: {n} clean pairs (need 10)")
                elif (hi - lo) / med > 0.10: weak.append(f"{wl} {name} [{key}]: relative CI width {(hi - lo) / med:.3f} > 0.10 ([{fmt(lo)}, {fmt(hi)}])")
                if v.startswith((nm[0] + " ", nm[1] + " ")) and not zc and not (hi < 0.90 or lo > 1.10): weak.append(f"{wl} {name} [{key}]: claims '{v}' [{fmt(lo)}, {fmt(hi)}] but the A/A control is not clean")
            md.append(f"| {wl} | {name} | {'yes' if gate else ''} | {n} | {fmt(med)} | {'[%s, %s]' % (fmt(lo), fmt(hi)) if med else '-'} | {v} | {'clean' if zc else 'NOT clean'} |")
    for wl in UNITS:
        for g in GATE[wl]:
            if (key, wl, g) not in res2: weak.append(f"{wl} {g} [{key}]: no figure yet (no clean-checked runs)")
# the provider each arm actually used (from the INFO provider line of every kept run): the arms are defined by it
md += ["", "## Provider actually used per arm (kept runs; from `arcadedb_n_diag` on native, `VectorizationProvider.getInstance()` on the JVM)", "", "| arm | role | runs | provider class | util support | isa |", "|---|---|---|---|---|---|"]
ROLE = {"A": "native, default provider", "Z": "native, default provider (A/A)", "H": "native, ARCADEDB_VECTOR_PROVIDER=native", "B": "JVM wheel"}
for arm in "AZHB":
    seen = {}
    for (w, a, k), t in provs.items():
        if a == arm and (w, a, k) in runs: seen.setdefault(t, []).append(k)
    for t, ks in sorted(seen.items()): md.append(f"| {arm} | {ROLE[arm]} | {len(ks)} | `{t[0]}` | `{t[1]}` | `{t[2]}` |")
    if arm == "H" and any(not t[0].endswith(".NativeVectorizationProvider") for t in seen): weak.append("arm H: a kept run did not use jvector's NativeVectorizationProvider")
    if arm in "AZ" and any(t[0].endswith(".NativeVectorizationProvider") or t[0] == "MISSING" for t in seen): weak.append(f"arm {arm}: a kept run used the Highway provider or reported none")
# absolute values per wheel (kept runs after round 0; native = A and Z pooled) and the safe-beam cost per wheel
def vals_of(wl, name, arms): return [v[name] for (w, a, k), (v, m) in sorted(runs.items()) if w == wl and a in arms and k >= 1 and name in v]
md += ["", "## Absolute figures per wheel (kept runs, rounds >= 1; native = A and Z pooled; median [bootstrap 95% CI of the median], n)", "",
       "| unit | figure | native (default provider) | native-hwy | JVM |", "|---|---|---|---|---|"]
def cell(xs):
    m, lo, hi = boot(xs); return "-" if m is None else (f"{fmt(m)} [{fmt(lo)}, {fmt(hi)}] n={len(xs)}" if lo is not None else f"{fmt(m)} n={len(xs)}")
for wl in UNITS:
    for name in ["build_s", "vec_load_s", "peak_rss_build_mib", "peak_rss_mib"] + [f"{m}_{s}" for m in MODES for s in ("p50_ms", "p99_ms", "qps")]:
        xn, xj, xh = vals_of(wl, name, "AZ"), vals_of(wl, name, "B"), vals_of(wl, name, "H")
        if xn or xj or xh: md.append(f"| {wl} | {name} | {cell(xn)} | {cell(xh)} | {cell(xj)} |")
md += ["", "## Safe beam (efSearch 100) against the default beam, inside one wheel: cost factor and recall@10 on 300 queries (reported, not timed)", "",
       "| unit | wheel | fn p50 cost factor (safe / default) | sql p50 cost factor | recall10 fn default | fn safe | sql default | sql safe | recall gain fn (safe - default) | recommended setting (rule in README) |", "|---|---|---|---|---|---|---|---|---|---|"]
rec_note = []
for wl in UNITS:
    for wheel, arms in (("native", "AZ"), ("native-hwy", "H"), ("JVM", "B")):
        c1, c2 = vals_of(wl, "safe_cost_fn_p50", arms), vals_of(wl, "safe_cost_sql_p50", arms)
        rc = {m: vals_of(wl, f"recall10_{m}", arms) for m in MODES}
        if not c1 and not rc["fn_def"]: continue
        med = lambda xs: statistics.median(xs) if xs else None
        gain = (med(rc["fn_safe"]) - med(rc["fn_def"])) if rc["fn_safe"] and rc["fn_def"] else None
        rcm = "safe beam recommended" if gain is not None and gain >= 0.02 else ("default adequate" if gain is not None else "-")
        md.append(f"| {wl} | {wheel} | {cell(c1)} | {cell(c2)} | " + " | ".join(f"{fmt(med(rc[m]))}" + (f" [{fmt(min(rc[m]))}, {fmt(max(rc[m]))}]" if rc[m] else "") for m in MODES) + f" | {fmt(gain)} | {rcm} |")
    nn, jj = vals_of(wl, "recall10_fn_safe", "AZ"), vals_of(wl, "recall10_fn_safe", "B")
    if nn and jj and abs(statistics.median(nn) - statistics.median(jj)) > 0.01: rec_note.append(f"{wl}: recall10 fn safe differs between the wheels by {statistics.median(nn) - statistics.median(jj):+.3f} (native - JVM): runtime or engine version (26.10.2 vs 26.11.1-SNAPSHOT), see the table")
if rec_note: md += ["", "Recall notes: " + "; ".join(rec_note)]
md += ["", "## Rows of the `which-package` decision table, vector part (generated; native / JVM, 95% CI, verdict)", ""]
def line(wl, name):
    x = res.get((wl, name))
    return f"{DESC[wl]} {name}: " + (f"{fmt(x[1])} [{fmt(x[2])}, {fmt(x[3])}] n={x[0]}, **{x[4]}**" if x and x[1] else "no figure")
for title, names in (("Index build", ["build_s"]), ("Search latency p50, default beam", ["fn_def_p50_ms", "sql_def_p50_ms"]), ("Search latency p50, safe beam (efSearch 100)", ["fn_safe_p50_ms", "sql_safe_p50_ms"]),
                     ("Search latency p99 (reported)", [f"{m}_p99_ms" for m in MODES]), ("Search throughput, serial (reported)", [f"{m}_qps" for m in MODES]),
                     ("Peak memory (reported)", ["peak_rss_build_mib", "peak_rss_mib"]), ("Cost factor of the safe beam, native / JVM (reported)", ["safe_cost_fn_p50", "safe_cost_sql_p50"])):
    md.append(f"- **{title}**")
    for wl in UNITS:
        for nm in names: md.append(f"  - {line(wl, nm)}")
md += ["", "## Native-hwy rows (generated; ratio native-hwy / native-default and native-hwy / JVM, 95% CI, verdict)", ""]
for key, title, ref, oth, nm in PAIRS:
    md.append(f"- **{title}**")
    for ttl, names in (("Index build", ["build_s"]), ("p50 default beam", ["fn_def_p50_ms", "sql_def_p50_ms"]), ("p50 safe beam", ["fn_safe_p50_ms", "sql_safe_p50_ms"]), ("p99 (reported)", [f"{m}_p99_ms" for m in MODES]), ("serial qps (reported)", [f"{m}_qps" for m in MODES])):
        for wl in UNITS:
            for nmx in names:
                x = res2.get((key, wl, nmx)); md.append(f"  - {ttl}: {DESC[wl]} {nmx}: " + (f"{fmt(x[1])} [{fmt(x[2])}, {fmt(x[3])}] n={x[0]}, **{x[4]}**" if x and x[1] else "no figure"))
if weak: md.append("\nWeak list:\n" + "\n".join("- " + w for w in weak))
open(f"{O}/ab.txt", "w").write("\n".join(raw)); open(f"{O}/weak.txt", "w").write("".join(w + "\n" for w in weak))
md.append("")
md.append("WEAK: " + "; ".join(weak[:6]) + (f"; ... ({len(weak)} items in weak.txt)" if len(weak) > 6 else "") if weak else "ok")
open(f"{O}/ab-score.md", "w").write("\n".join(md) + "\n"); print("\n".join(md)); sys.exit(3 if weak else 0)
