#!/usr/bin/env python3
"""REMOVE WHEN: the reopen-first-query-ab-laptop study is finished. score.py OUTDIR: turns OUTDIR/ab/<unit>.<arm>.<k>.<rep>.{txt,meta} into per-figure rounds jsonl, runs tools/ab.py --noise on each, writes OUTDIR/ab-score.md (the tables and the
verdicts by the README rule), OUTDIR/ab.txt (every ab.py output, '== <pair> <unit> <figure>' blocks: night_score.sh reads it), OUTDIR/weak.txt (one line per weakness; empty = not weak) and OUTDIR/heap-sweep.md (the untimed d4 heap sweep). The LAST line of ab-score.md is `ok` or `WEAK: ...`.
Arms: A = native (the reference), B = JVM, Z = native again (A/A). A ROUND's value of a figure for an arm = the MEDIAN of that arm's REPS fresh processes of the round (all REPS must have `CHECK ok`, else the arm's cell is missing and the round has no pair); its window is first start to last end
of the cell. ab.py is fed the reference as arm A and the compared arm as B, so its ratio is compared/A: JVM/native for B, native/native for Z. The REPORTED ratio is native/JVM = 1/(JVM/native), with the CI inverted: < 1 means native is faster (time figures) or smaller (RSS figures).
RULE (README.md, written before any timed run). Per figure, n = clean pairs after ab.py drops round 0 and flagged pairs, [lo, hi] = 95% CI of the median per-round ratio native/JVM, w = (hi - lo) / median:
  verdict: n < 10 -> too few pairs; CI contains 1.00, or lo >= 0.97 and hi <= 1.03 -> no difference; hi < 1.00 -> native faster (smaller); lo > 1.00 -> JVM faster (smaller).
  A/A: the same rule on Z vs A; clean = n >= 10 and verdict `no difference`.
GATING figures (GATE below) must have n >= 10, a relative width w <= 0.10 (accepted where the ratio is far from 1: the width is relative to the median) and no COLLISION; a verdict that claims a difference (native faster / JVM faster) needs a clean A/A of that figure unless its whole CI lies outside
[0.90, 1.10]. The runs of one backend must all have the same maximum heap. WEAK (exit 3) when any of these fails; exit 0 otherwise. Non-gating figures are reported with their verdicts and never make the study WEAK."""
import glob, json, math, os, re, statistics, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); AB = os.path.join(H, "../../tools/ab.py"); NOISE = os.environ.get("SCORE_NOISE") or os.path.expanduser("~/build-scratch/laptop_noise.jsonl")  # SCORE_NOISE=none: no noise log (tests with synthetic rounds)
O = os.path.abspath(sys.argv[1]); D = os.path.join(O, "ab")
G3 = ["open_s", "first_query_s", "peak_rss_mib"]
GATE = {"d1": G3, "d2": G3, "d3": G3, "d4": G3, "d4w": ["open_s", "warm_up_s", "first_query_s", "peak_rss_mib"]}
ORDER = ["d1", "d2", "d3", "d4", "d4w"]
NAME = {"d1": "D1 100k documents, UNIQUE index", "d2": "D2 1M documents, UNIQUE + NOTUNIQUE index", "d3": "D3 graph 100k V / 500k E (first 2-hop)", "d4": "D4 100k x 768-d vectors (first find_nearest)", "d4w": "D4 with warm_up() before the first find_nearest"}
units_txt = os.path.join(O, "units.txt")
UNITS = [u for u in ORDER if (not os.path.exists(units_txt) or u in open(units_txt).read().split())]
REPS = int(open(os.path.join(O, "reps.txt")).read().split()[0]) if os.path.exists(os.path.join(O, "reps.txt")) else int(os.environ.get("REPS", "3"))
reps = {}  # (unit, arm, k) -> [(rep, values, meta, heap)]
for meta in glob.glob(f"{D}/*.meta"):
    p = os.path.basename(meta)[:-5].split(".")
    if len(p) != 4 or not (p[2].isdigit() and p[3].isdigit()) or p[0] not in ORDER: continue
    wl, arm, k, r = p[0], p[1], int(p[2]), int(p[3]); f = meta[:-5] + ".txt"
    if not os.path.exists(f): continue
    t = open(f, errors="replace").read()
    if not re.search(r"^CHECK ok " + wl + r"\s*$", t, re.M): continue
    vals = {m.group(1): float(m.group(2)) for m in re.finditer(r"^RESULT (\w+) (\S+) \S+", t, re.M)}
    mh = re.search(r"heap_max_mib=([\d.]+)", t)
    reps.setdefault((wl, arm, k), []).append((r, vals, json.load(open(meta)), float(mh.group(1)) if mh else 0.0))
runs = {}  # (unit, arm, k) -> (values: median of the reps, meta: the cell's window)
for key, lst in reps.items():
    if len({r for r, _, _, _ in lst}) < REPS: continue
    names = set.intersection(*[set(v) for _, v, _, _ in lst])
    vals = {n: statistics.median([v[n] for _, v, _, _ in lst]) for n in names}
    ms = [m for _, _, m, _ in lst]
    runs[key] = (vals, {"t0": min(m["t0"] for m in ms), "t1": max(m["t1"] for m in ms), "pkg_c": min(ms, key=lambda m: m["t0"])["pkg_c"], "throttle_ms": sum(m["throttle_ms"] for m in ms), "ncores": 2}, sorted({h for _, _, _, h in lst}))
weak = []
heaps = {"native": sorted({round(h) for (w, a, k), (v, m, hs) in runs.items() if a in "AZ" for h in hs}), "jvm": sorted({round(h) for (w, a, k), (v, m, hs) in runs.items() if a == "B" for h in hs})}
for b, hs in heaps.items():
    if len(hs) > 1: weak.append(f"the {b} runs did not all get the same maximum heap (heap_max_mib {hs}): the wheel default follows the RAM the process sees")
def abrun(wl, name, other):  # ab.py on reference A vs `other` (B or Z) for one figure; returns ((n, med_ab, lo_ab, hi_ab), collision, raw output)
    rows = []
    for (w, a, k), (vals, meta, _) in sorted(runs.items(), key=lambda kv: (kv[0][2], kv[0][1])):
        if w == wl and a in ("A", other) and name in vals: rows.append({"round": k, "arm": "A" if a == "A" else "B", "value": vals[name], **meta})
    if not rows: return None
    p = f"{D}/fig-{wl}-{other}vA-{name}.jsonl"; open(p, "w").write("\n".join(json.dumps(r) for r in rows) + "\n")
    out = subprocess.run([sys.executable, AB, p] + ([] if NOISE == "none" else ["--noise", NOISE]), capture_output=True, text=True).stdout
    n = int((re.search(r"clean pairs (\d+)", out) or [0, 0])[1]); m = re.search(r"median ratio B vs A ([\d.]+)  95% CI \[([\d.]+), ([\d.]+)\]", out)
    return (n, float(m.group(1)), float(m.group(2)), float(m.group(3))) if m else (n, None, None, None), "COLLISION:" in out, out
def verdict(n, med, lo, hi, rss):
    if n < 10 or med is None: return "too few pairs"
    if lo <= 1.0 <= hi or (lo >= 0.97 and hi <= 1.03): return "no difference"
    w = "smaller" if rss else "faster"
    return f"native {w}" if hi < 1.0 else f"JVM {w}"
def fmt(x): return "-" if x is None else ("%.3g" % x)
raw, res, aa = [], {}, {}
md = ["# ab.py score: reopening an existing database and the first queries, native `arcadedb` or `arcadedb-jvm` (release wheels 26.11.1, bindings 2f28a328be + engine a3a5d12457)\n",
      f"Maximum heap seen: native {heaps['native']} MiB, JVM {heaps['jvm']} MiB (0 = the native diag did not report one). Each round's value is the median of {REPS} fresh processes. ab.py --noise, ABBA, round 0 dropped. The reported ratio is native / JVM: < 1 native is faster (time) or smaller (RSS), > 1 the JVM is. "
      "gate = the figure feeds the stop rule. The A/A column is the same rule on native vs native (Z vs A). Files are hot in the OS page cache (no privilege to drop it).\n",
      "| unit | figure | gate | clean pairs | median native/JVM | 95% CI | verdict | A/A pairs | A/A median [CI] | A/A |", "|---|---|---|---|---|---|---|---|---|---|"]
for wl in UNITS:
    names = sorted({n for (w, a, k), (v, m, hs) in runs.items() if w == wl for n in v}, key=lambda n: (n not in GATE[wl], n))
    for name in names:
        r = abrun(wl, name, "B")
        if r is None: continue
        (n, med, lo, hi), coll, out = r; raw.append(f"== {wl} JVM vs native {name}\n{out}")
        gate = name in GATE[wl]; rss = name.endswith("_mib")
        if med is not None: m2, l2, h2 = 1 / max(med, 1e-9), 1 / max(hi, 1e-9), 1 / max(lo, 1e-9)   # native / JVM
        else: m2 = l2 = h2 = None
        v = verdict(n, m2, l2, h2, rss)
        z = abrun(wl, name, "Z"); zv = "-"; zc = False; zn = 0
        if z is not None:
            (zn, zm, zl, zh), zcoll, zout = z; raw.append(f"== {wl} native Z vs A (A/A) {name}\n{zout}"); zv = verdict(zn, zm, zl, zh, rss); zc = zn >= 10 and zv == "no difference"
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
        md.append(f"| {wl} | {name} | {'yes' if gate else ''} | {n} | {fmt(m2)} | {'[%s, %s]' % (fmt(l2), fmt(h2)) if m2 else '-'} | {v} | {zn if z else 0} | {zs} | {'clean' if zc else 'NOT clean'} |")
    for g in GATE[wl]:
        if (wl, g) not in res: weak.append(f"{wl} {g}: no figure yet (no clean-checked runs)")
# descriptive medians (absolute values, rounds >= 1, native = A and Z cells): what a user pays
FIG = ["open_s", "import_s", "open_only_s", "handle_s", "warm_up_s", "first_query_s", "q_med_s", "ready_s", "close_s", "total_s", "rss_open_mib", "rss_first_mib", "rss_end_mib", "peak_rss_mib", "vec_sql_med_s", "lookup_first_s", "lookup_med_s", "first_g_s", "g_med_s", "lookup_by_key_med_s"]
md += ["", "## What a user pays: median over rounds >= 1 of the per-round medians (absolute; seconds and MiB; descriptive, no interval)", "", "| unit | figure | native (A, Z) | JVM (B) |", "|---|---|---|---|"]
for wl in UNITS:
    for fg in FIG:
        nat = [v[fg] for (w, a, k), (v, m, hs) in runs.items() if w == wl and a in "AZ" and k >= 1 and fg in v]; jv = [v[fg] for (w, a, k), (v, m, hs) in runs.items() if w == wl and a == "B" and k >= 1 and fg in v]
        if nat or jv: md.append(f"| {wl} | {fg} | {fmt(statistics.median(nat)) if nat else '-'} | {fmt(statistics.median(jv)) if jv else '-'} |")
# the d4 heap sweep (untimed sidecar): per wheel and explicit -Xmx, runs with CHECK ok / runs, the median first_query_s and peak RSS of the ok ones, the smallest heap with every run ok
sw = {}
for f in glob.glob(f"{O}/side/heap.*.txt"):
    p = os.path.basename(f)[:-4].split("."); arm, hp = p[1], p[2]; t = open(f, errors="replace").read(); ok = bool(re.search(r"^CHECK ok d4\s*$", t, re.M))
    v = {m.group(1): float(m.group(2)) for m in re.finditer(r"^RESULT (\w+) (\S+) \S+", t, re.M)}; err = (re.findall(r"^(?:[A-Za-z.]*(?:Error|Exception)[^\n]*)", t, re.M) or [""])[0][:80]
    sw.setdefault((arm, hp), []).append((ok, v, err))
def mib(h): return float(h[:-1]) * (1024 if h.endswith("g") else 1)
hs_md = ["# d4 heap sweep (untimed sidecar, information only; explicit -Xmx on both wheels; d4 = 100k x 768-d vectors, LSM_VECTOR index with the SQL defaults)", "", "| wheel | -Xmx | runs ok / runs | median first_query_s (ok runs) | median peak_rss_mib (ok runs) | first error line of a failed run |", "|---|---|---|---|---|---|"]
for arm, nm in (("A", "native"), ("B", "JVM")):
    for hp in sorted({h for (a, h) in sw if a == arm}, key=mib):
        L = sw[(arm, hp)]; okv = [v for ok, v, e in L if ok]; errs = [e for ok, v, e in L if not ok and e]
        hs_md.append(f"| {nm} | {hp} | {len(okv)} / {len(L)} | {fmt(statistics.median([v['first_query_s'] for v in okv])) if okv else '-'} | {fmt(statistics.median([v['peak_rss_mib'] for v in okv])) if okv else '-'} | {errs[0] if errs else ''} |")
    allok = [hp for hp in {h for (a, h) in sw if a == arm} if all(ok for ok, v, e in sw[(arm, hp)])]
    hs_md.append(f"| {nm} | smallest heap with every run ok | {min(allok, key=mib) if allok else 'none'} | | | |")
open(f"{O}/heap-sweep.md", "w").write("\n".join(hs_md) + "\n")
def med(wl, fg, arms):
    x = [v[fg] for (w, a, k), (v, m, hs) in runs.items() if w == wl and a in arms and k >= 1 and fg in v]; return statistics.median(x) if x else None
md += ["", "## Warm-up reading (descriptive medians; the README rule: worth it if d4 first > 3 x median AND d4w first <= 1.5 x median AND warm_up + first within 20% of d4 first)", ""]
for b, arms in (("native", "AZ"), ("JVM", "B")):
    f4, q4, f4w, q4w, wu = med("d4", "first_query_s", arms), med("d4", "q_med_s", arms), med("d4w", "first_query_s", arms), med("d4w", "q_med_s", arms), med("d4w", "warm_up_s", arms)
    if None in (f4, q4, f4w, q4w, wu): md.append(f"- {b}: not enough d4 / d4w rounds yet"); continue
    md.append(f"- {b}: d4 first / median = {f4 / q4:.1f}; d4w warm_up_s = {fmt(wu)} s, first query after it / median = {f4w / q4w:.1f}; warm_up + first = {fmt(wu + f4w)} s against d4 first = {fmt(f4)} s -> warm-up worth it: {'yes' if f4 > 3 * q4 and f4w <= 1.5 * q4w and abs(wu + f4w - f4) <= 0.2 * f4 else 'no'}")
md += ["", "## Rows of the `which-package` / agent-memory docs tables (generated; native / JVM, 95% CI, verdict)", ""]
def line(wl, name):
    x = res.get((wl, name))
    return f"{wl} {name}: " + (f"{fmt(x[1])} [{fmt(x[2])}, {fmt(x[3])}] n={x[0]}, **{x[4]}**" if x and x[1] else "no figure")
for title, items in [("Open an existing database (import to open_database)", [(w, "open_s") for w in ORDER]), ("First query", [(w, "first_query_s") for w in ORDER]), ("Warm-up call (d4w)", [("d4w", "warm_up_s")]),
                     ("Time to the first answer", [(w, "ready_s") for w in ORDER]), ("Median of 100 further queries", [(w, "q_med_s") for w in ORDER]), ("Memory: peak RSS of the whole process", [(w, "peak_rss_mib") for w in ORDER])]:
    md.append(f"- **{title}**")
    for wl, name in items:
        if wl in UNITS: md.append(f"  - {line(wl, name)}")
if weak: md.append("\nWeak list:\n" + "\n".join("- " + w for w in weak))
open(f"{O}/ab.txt", "w").write("\n".join(raw)); open(f"{O}/weak.txt", "w").write("".join(w + "\n" for w in weak))
md.append("")
md.append("WEAK: " + "; ".join(weak[:6]) + (f"; ... ({len(weak)} items in weak.txt)" if len(weak) > 6 else "") if weak else "ok")
open(f"{O}/ab-score.md", "w").write("\n".join(md) + "\n"); print("\n".join(md)); sys.exit(3 if weak else 0)
