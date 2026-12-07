#!/usr/bin/env python3
"""REMOVE WHEN: the which-package-ab-laptop study is finished. score.py OUTDIR: turns OUTDIR/ab/<unit>.<arm>.<k>.{txt,meta} into per-figure rounds jsonl, runs tools/ab.py --noise on each, writes OUTDIR/ab-score.md (the tables and the
verdicts by the README rule), OUTDIR/ab.txt (every ab.py output, '== <pair> <unit> <figure>' blocks: night_score.sh reads it) and OUTDIR/weak.txt (one line per weakness; empty = not weak). The LAST line of ab-score.md is `ok` or `WEAK: ...`.
Arms: A = native (the reference), B = JVM, Z = native again (A/A). ab.py is fed the reference as arm A and the compared arm as B, so its ratio is compared/A: JVM/native for B, native/native for Z. The REPORTED ratio is native/JVM = 1/(JVM/native),
with the CI inverted: < 1 means native is faster (time figures) or smaller (RSS figures).
RULE (README.md, written before any timed run). Per figure, n = clean pairs after ab.py drops round 0 and flagged pairs, [lo, hi] = 95% CI of the median per-round ratio native/JVM, w = (hi - lo) / median:
  verdict: n < 10 -> too few pairs; CI contains 1.00, or lo >= 0.97 and hi <= 1.03 -> no difference; hi < 1.00 -> native faster (smaller); lo > 1.00 -> JVM faster (smaller).
  A/A: the same rule on Z vs A; clean = n >= 10 and verdict `no difference`.
GATING figures (GATE below) must have n >= 10, w <= 0.10 and no COLLISION; a verdict that claims a difference (native faster / JVM faster) needs a clean A/A of that figure unless its whole CI lies outside [0.90, 1.10]. The runs of one backend must all
have the same maximum heap. WEAK (exit 3) when any of these fails; exit 0 otherwise. Non-gating figures are reported with their verdicts and never make the study WEAK."""
import glob, json, math, os, re, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); AB = os.path.join(H, "../../tools/ab.py"); NOISE = os.environ.get("SCORE_NOISE") or os.path.expanduser("~/build-scratch/laptop_noise.jsonl")  # SCORE_NOISE=none: no noise log (tests with synthetic rounds)
O = os.path.abspath(sys.argv[1]); D = os.path.join(O, "ab")
GATE = {"cold": ["cold_first_query_ms", "cold_rss_mib"], "ingest_docs": ["ingest_docs_insert_s", "peak_rss_mib"], "ingest_graph": ["ingest_graph_phase_s", "peak_rss_mib"], "long_m": ["long_p1_s", "long_p6_s", "peak_rss_mib"]}
for t in "sml":
    GATE[f"oltp_{t}"] = ["oltp_lookup_key_s", "oltp_select_id_s", "oltp_update_s", "oltp_create_s", "peak_rss_mib"]
    GATE[f"sqlg_{t}"] = ["sqlg_twohop_p1_s", "sqlg_twohop_p2_s", "sqlg_varlen_p1_s", "sqlg_varlen_p2_s", "peak_rss_mib"] + (["sqlg_groupby_p1_s", "sqlg_groupby_p2_s"] if t == "l" else [])   # GROUP BY over 10k / 100k documents takes milliseconds: reported with its interval, not gating
for t in "ml": GATE[f"conc_{t}"] = ["conc_read_s", "conc_select_s", "conc_update_s", "peak_rss_mib"]
ORDER = ["cold", "oltp_s", "oltp_m", "oltp_l", "sqlg_s", "sqlg_m", "sqlg_l", "ingest_docs", "ingest_graph", "conc_m", "conc_l", "long_m"]
ROW = {"cold": "Start-up; Memory (idle)", "ingest_docs": "Throughput on long loads (bulk insert); Memory", "ingest_graph": "Throughput on long loads (graph batch); Memory", "long_m": "Throughput on long loads (JIT over time); Memory",
       "conc_m": "Concurrent use (medium); Memory", "conc_l": "Concurrent use (large); Memory"}
for t, n in (("s", "small 10k"), ("m", "medium 100k"), ("l", "large 1M")): ROW[f"oltp_{t}"] = f"Speed on your data: OLTP, {n}; Memory"; ROW[f"sqlg_{t}"] = f"Speed on your data: SQL/graph, {n}; Memory"
units_txt = os.path.join(O, "units.txt")
UNITS = [u for u in ORDER if (not os.path.exists(units_txt) or u in open(units_txt).read().split())]
runs = {}  # (unit, arm, k) -> (values, meta)
for meta in glob.glob(f"{D}/*.meta"):
    p = os.path.basename(meta)[:-5].split(".")
    if len(p) != 3 or not p[2].isdigit(): continue
    wl, arm, k = p[0], p[1], int(p[2]); f = meta[:-5] + ".txt"
    if not os.path.exists(f): continue
    t = open(f, errors="replace").read()
    if not re.search(r"^CHECK ok " + wl + r"\s*$", t, re.M): continue
    vals = {m.group(1): float(m.group(2)) for m in re.finditer(r"^RESULT (\w+) (\S+) \S+", t, re.M)}
    mh = re.search(r"heap_max_mib=([\d.]+)", t)   # the maximum heap the runtime got, from the INFO line of every unit (cold also prints it as a RESULT)
    if mh: vals["heap_max_mib"] = float(mh.group(1))
    runs[(wl, arm, k)] = (vals, json.load(open(meta)))
weak = []
heaps = {"native": sorted({round(v.get("heap_max_mib", 0)) for (w, a, k), (v, m) in runs.items() if a in "AZ"}), "jvm": sorted({round(v.get("heap_max_mib", 0)) for (w, a, k), (v, m) in runs.items() if a == "B"})}
for b, hs in heaps.items():
    if len(hs) > 1: weak.append(f"the {b} runs did not all get the same maximum heap (heap_max_mib {hs}): the wheel default follows the RAM the process sees")
def abrun(wl, name, other):  # ab.py on reference A vs `other` (B or Z) for one figure; returns (n, med_ab, lo_ab, hi_ab, collision, verdict text, raw output)
    rows = []
    for (w, a, k), (vals, meta) in sorted(runs.items(), key=lambda kv: (kv[0][2], kv[0][1])):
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
md = ["# ab.py score: which package, native `arcadedb` or `arcadedb-jvm` (the matched dev pair (bindings 4d012f3114, engine e353330c5c), 26.11.1.dev0)\n",
      f"Maximum heap seen: native {heaps['native']} MiB, JVM {heaps['jvm']} MiB (0 = the native diag did not report one). ab.py --noise, ABBA, round 0 dropped. The reported ratio is native / JVM: < 1 native is faster (time) or smaller (RSS), > 1 the JVM is. "
      "gate = the figure feeds the stop rule. The A/A column is the same rule on native vs native (Z vs A).\n",
      "| unit | figure | gate | clean pairs | median native/JVM | 95% CI | verdict | A/A pairs | A/A median [CI] | A/A |", "|---|---|---|---|---|---|---|---|---|---|"]
for wl in UNITS:
    names = sorted({n for (w, a, k), (v, m) in runs.items() if w == wl for n in v if n != "heap_max_mib"}, key=lambda n: (n not in GATE[wl], n))
    for name in names:
        r = abrun(wl, name, "B")
        if r is None: continue
        (n, med, lo, hi), coll, out = r; raw.append(f"== {wl} JVM vs native {name}\n{out}")
        gate = name in GATE[wl]; rss = name.endswith("_mib")
        if med is not None: m2, l2, h2 = 1 / max(med, 1e-9), 1 / max(hi, 1e-9), 1 / max(lo, 1e-9)   # native / JVM
        else: m2 = l2 = h2 = None
        v = verdict(n, m2, l2, h2, rss)
        z = abrun(wl, name, "Z"); zv = "-"; zc = False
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
# the docs-table rows: one line per row, from the gating figures
md += ["", "## Rows of the `which-package` decision table (generated; native / JVM, 95% CI, verdict)", ""]
def line(wl, name):
    x = res.get((wl, name))
    return f"{wl} {name}: " + (f"{fmt(x[1])} [{fmt(x[2])}, {fmt(x[3])}] n={x[0]}, **{x[4]}**" if x and x[1] else "no figure")
rows = [("Start-up", [("cold", "cold_first_query_ms")]), ("Memory, idle", [("cold", "cold_rss_mib")]),
        ("Memory, peak per workload", [(w, "peak_rss_mib") for w in ORDER if w in UNITS])]
rows.append(("Throughput on long loads", [("ingest_docs", "ingest_docs_insert_s"), ("ingest_graph", "ingest_graph_phase_s"), ("long_m", "long_p1_s"), ("long_m", "long_p6_s")]))
rows.append(("Speed on your data: OLTP (small / medium / large)", [(f"oltp_{t}", f) for f in ("oltp_lookup_key_s", "oltp_select_id_s", "oltp_update_s", "oltp_create_s") for t in "sml"]))
rows.append(("Speed on your data: SQL and graph (small / medium / large)", [(f"sqlg_{t}", f) for f in ("sqlg_twohop_p1_s", "sqlg_varlen_p1_s", "sqlg_groupby_p1_s", "sqlg_groupby_p2_s") for t in "sml"]))
rows.append(("Concurrent use (medium / large)", [(f"conc_{t}", f) for f in ("conc_read_s", "conc_select_s", "conc_update_s") for t in "ml"]))
for title, items in rows:
    md.append(f"- **{title}**")
    for wl, name in items:
        if wl in UNITS: md.append(f"  - {line(wl, name)}")
if weak: md.append("\nWeak list:\n" + "\n".join("- " + w for w in weak))
open(f"{O}/ab.txt", "w").write("\n".join(raw)); open(f"{O}/weak.txt", "w").write("".join(w + "\n" for w in weak))
md.append("")
md.append("WEAK: " + "; ".join(weak[:6]) + (f"; ... ({len(weak)} items in weak.txt)" if len(weak) > 6 else "") if weak else "ok")
open(f"{O}/ab-score.md", "w").write("\n".join(md) + "\n"); print("\n".join(md)); sys.exit(3 if weak else 0)
