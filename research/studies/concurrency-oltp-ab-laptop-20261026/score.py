#!/usr/bin/env python3
"""REMOVE WHEN: the concurrency-oltp-ab-laptop study is finished. score.py OUTDIR: turns OUTDIR/ab/<wl>.<arm>.<k>.{txt,meta} into per-figure rounds jsonl, runs tools/ab.py --noise on each, writes OUTDIR/ab-score.md (the tables and the verdicts by the
README rule), OUTDIR/ab.txt (every ab.py output, '== <workload> <figure> <pair>' blocks: night_score.sh reads it) and OUTDIR/weak.txt (one line per weakness; empty = not weak). Exit 3 when weak, 0 otherwise.
Arms: A = native wheel, B = JVM wheel, Z = native again (A/A control). Main pair, in ab.py's labels: the JVM rows are its reference "A", the native rows its compared "B", so "median ratio B vs A" = native / JVM and > 1 means native is worse
(time and latency figures as they are; rate figures with --higher-is-better, which makes ab.py print reference/compared, i.e. the cost ratio). Control: arm A rows are the reference, arm Z rows the compared arm (Z / A).
RULE (README.md, written before any timed run). Per figure: clean pairs >= 10 (ab.py: round 0, noise, THROTTLE, TEMP, COLLISION drops). Verdict: "no difference" when the 95% CI of the median per-round ratio contains 1.00 or lies inside 0.97..1.03;
otherwise "native better" (CI upper end < 1.00) or "JVM better" (CI lower end > 1.00). A GATING figure is complete when it has >= 10 clean pairs, its CI is no wider than 0.10 or lies entirely outside 0.90..1.10 (decided; a tighter interval cannot change it),
its A/A (Z vs A) has >= 10 clean pairs and a CI that contains 1.00 or lies inside 0.97..1.03, and no COLLISION. Otherwise it is WEAK (listed in weak.txt, not reportable). All JVM runs must report the same maximum heap."""
import glob, json, os, re, statistics, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); AB = os.path.join(H, "../../tools/ab.py"); NOISE = os.environ.get("SCORE_NOISE") or os.path.expanduser("~/build-scratch/laptop_noise.jsonl")  # SCORE_NOISE=none: no noise log
O = os.path.abspath(sys.argv[1]); D = os.path.join(O, "ab")
T, R = "time", "rate"  # R: higher is better (ab.py --higher-is-better)
OLTP = [(f"oltp_{c}_s", T, True, f"{c} total s (20k ops)") for c in ("create", "update", "lookup", "select")] + \
       [(f"oltp_{c}_2h_s", T, False, f"{c} last 10k s") for c in ("create", "update", "lookup", "select")] + \
       [(f"oltp_{c}_{q}_us", T, False, f"{c} {q} us") for c in ("create", "update", "lookup", "select") for q in ("p50", "p99")] + \
       [("oltp_wall_s", T, False, "loop wall s"), ("oltp_cpu_s", T, False, "process CPU s"), ("oltp_peak_rss_mib", T, False, "peak RSS MiB")]
MIX = [("mix_total_ops_s", R, True, "total ops/s"), ("mix_reader_p50_ms", T, True, "reader p50 ms"), ("mix_reader_p99_ms", T, True, "reader p99 ms"), ("mix_writer_p50_ms", T, True, "writer p50 ms"),
       ("mix_writer_p99_ms", T, True, "writer p99 ms"), ("mix_reader_ops_s", R, False, "reader ops/s"), ("mix_writer_tx_s", R, False, "writer tx/s"), ("mix_cpu_us_per_op", T, False, "process CPU us/op"), ("mix_peak_rss_mib", T, False, "peak RSS MiB")]
WR = [("wr_total_ops_s", R, True, "total ops/s"), ("wr_p50_ms", T, True, "tx p50 ms"), ("wr_p99_ms", T, True, "tx p99 ms"), ("wr_cpu_us_per_op", T, False, "process CPU us/op"), ("wr_peak_rss_mib", T, False, "peak RSS MiB")]
FIGS = {"oltp1": OLTP, "mixed_r1": MIX, "mixed_r2": MIX, "mixed_r4": MIX, "writers_w1": WR, "writers_w2": WR, "writers_w4": WR}
COUNTS = {"oltp1": ["oltp_retried", "oltp_errors"], **{w: ["mix_retried", "mix_failed_tx", "mix_errors"] for w in ("mixed_r1", "mixed_r2", "mixed_r4")}, **{w: ["wr_retried", "wr_failed_tx", "wr_errors"] for w in ("writers_w1", "writers_w2", "writers_w4")}}
SCALE = [("mixed_r2", "mixed_r1", "mix_total_ops_s"), ("mixed_r4", "mixed_r1", "mix_total_ops_s"), ("writers_w2", "writers_w1", "wr_total_ops_s"), ("writers_w4", "writers_w1", "wr_total_ops_s")]
runs = {}  # (wl, arm, k) -> (values, meta)
for meta in glob.glob(f"{D}/*.meta"):
    p = os.path.basename(meta)[:-5].split(".")
    if len(p) != 3 or not p[2].isdigit(): continue
    wl, arm, k = p[0], p[1], int(p[2]); f = meta[:-5] + ".txt"
    if wl not in FIGS or not os.path.exists(f): continue
    t = open(f, errors="replace").read()
    if not re.search(r"^CHECK ok " + wl + r"\s*$", t, re.M): continue
    runs[(wl, arm, k)] = ({m.group(1): float(m.group(2)) for m in re.finditer(r"^RESULT (\w+) (\S+) \S+", t, re.M)}, json.load(open(meta)))
weak, raw, res = [], [], {}
def run_ab(rows, rate, tag):
    p = f"{D}/fig-{tag}.jsonl"; open(p, "w").write("\n".join(json.dumps(r) for r in rows) + "\n")
    out = subprocess.run([sys.executable, AB, p] + (["--higher-is-better"] if rate else []) + ([] if NOISE == "none" else ["--noise", NOISE]), capture_output=True, text=True).stdout
    n = int((re.search(r"clean pairs (\d+)", out) or [0, 0])[1]); m = re.search(r"median ratio B vs A ([\d.]+)  95% CI \[([\d.]+), ([\d.]+)\]", out)
    return out, n, (float(m.group(1)), float(m.group(2)), float(m.group(3))) if m else None, "COLLISION:" in out
def band(ci): return ci is not None and (ci[1] <= 1.0 <= ci[2] or (ci[1] >= 0.97 and ci[2] <= 1.03))
def verdict(n, ci):
    if n < 10 or ci is None: return "too few clean pairs"
    if band(ci): return "no difference"
    return "native better" if ci[2] < 1.0 else "JVM better"
def med(wl, arm, name):
    v = [runs[(wl, arm, k)][0][name] for (w, a, k) in runs if w == wl and a == arm and k > 0 and name in runs[(wl, arm, k)][0]]
    return statistics.median(v) if v else None
jh = sorted({round(v.get("jvm_heap_max_mib", 0)) for (w, a, k), (v, _) in runs.items() if a == "B"})
if len(jh) > 1 or 0 in jh: weak.append(f"the JVM runs did not all get the same maximum heap (jvm_heap_max_mib {jh}): the bindings' default follows the RAM the JVM sees")
md = ["# ab.py score: native wheel vs JVM wheel, concurrent and OLTP workloads (arcadedb 26.11.1, bindings 2f28a328be + engine a3a5d12457)\n",
      f"JVM max heap in every kept JVM run: {jh} MiB (bindings default 50% of RAM); native: explicit 50% of MemTotal (env.sh).\n",
      "ab.py --noise, ABBA, round 0 dropped. **Ratio = native / JVM; < 1 means native is better (faster, lower latency, smaller), > 1 means the JVM wheel is better.** Rate figures (ops/s) enter as cost per op, so the same reading holds. "
      "gate = the figure feeds the stop rule. A/A = Z vs A (the native arm twice).\n",
      "| workload | figure | gate | clean pairs | native / JVM | 95% CI | verdict | A/A pairs | A/A ratio [CI] | status |", "|---|---|---|---|---|---|---|---|---|---|"]
for wl, figs in FIGS.items():
    for name, kind, gate, label in figs:
        rows_m = [{"round": k, "arm": "A" if a == "B" else "B", "value": v[name], **m} for (w, a, k), (v, m) in sorted(runs.items(), key=lambda kv: (kv[0][2], kv[0][1])) if w == wl and a in ("A", "B") and name in v]
        if not rows_m: continue
        out, n, ci, coll = run_ab(rows_m, kind == R, f"{wl}-{name}-main"); raw.append(f"== {wl} {name} native-vs-JVM\n{out}")
        vd = verdict(n, ci); status = ""; aa_txt = ("", "")
        if gate:
            rows_c = [{"round": k, "arm": "A" if a == "A" else "B", "value": v[name], **m} for (w, a, k), (v, m) in sorted(runs.items(), key=lambda kv: (kv[0][2], kv[0][1])) if w == wl and a in ("A", "Z") and name in v]
            oc, nc, cc, collc = run_ab(rows_c, kind == R, f"{wl}-{name}-aa"); raw.append(f"== {wl} {name} A/A\n{oc}")
            aa_ok = nc >= 10 and band(cc); aa_txt = (str(nc), f"{cc[0]:.3f} [{cc[1]:.3f}, {cc[2]:.3f}]" if cc else "-")
            why = []
            if n < 10: why.append(f"{n} clean pairs")
            elif ci and not (ci[2] - ci[1] <= 0.10 or ci[2] < 0.90 or ci[1] > 1.10): why.append(f"CI width {ci[2] - ci[1]:.3f}")
            if nc < 10: why.append(f"A/A {nc} clean pairs")
            elif not aa_ok: why.append(f"A/A not clean {cc[1:]}")
            if coll or collc: why.append("COLLISION")
            status = "WEAK" if why else "ok"
            if why: weak.append(f"{wl} {name}: " + ", ".join(why))
        res[(wl, name)] = (n, ci, vd, status)
        mv = [med(wl, a, name) for a in ("A", "B", "Z")]
        md.append(f"| {wl} | {name} ({label}) | {'yes' if gate else ''} | {n} | {'%.3f' % ci[0] if ci else '-'} | {'[%.3f, %.3f]' % (ci[1], ci[2]) if ci else '-'} | {vd} | {aa_txt[0]} | {aa_txt[1]} | {status} |")
# absolute medians per arm
md += ["", "## Medians per arm (rounds >= 1, runs with CHECK ok)", "", "| workload | figure | native A | JVM B | native Z |", "|---|---|---|---|---|"]
fmt = lambda x: "-" if x is None else f"{x:.4g}"
for wl, figs in FIGS.items():
    for name, kind, gate, label in figs:
        if gate or "p99" in name or "total" in name or "rss" in name: md.append(f"| {wl} | {name} | " + " | ".join(fmt(med(wl, a, name)) for a in ("A", "B", "Z")) + " |")
md += ["", "## Retried conflicts, failed transactions, errors (median [max] over rounds >= 1)", "", "| workload | count | native A | JVM B | native Z |", "|---|---|---|---|---|"]
for wl, names in COUNTS.items():
    for name in names:
        cells = []
        for a in ("A", "B", "Z"):
            v = [runs[(wl, a, k)][0][name] for (w, aa, k) in runs if w == wl and aa == a and k > 0 and name in runs[(wl, a, k)][0]]
            cells.append(f"{statistics.median(v):g} [{max(v):g}]" if v else "-")
        md.append(f"| {wl} | {name} | " + " | ".join(cells) + " |")
# scaling: cost growth factor rate(base)/rate(wl) per arm and round (> 1 = fewer ops/s than the 1-thread baseline); lower = scales better
md += ["", "## Scaling (reported, not gating): cost growth = ops/s at 1 thread divided by ops/s at N threads, per arm and round (lower scales better)", "",
       "| pair | median native A | median JVM B | clean pairs | native / JVM | 95% CI | verdict |", "|---|---|---|---|---|---|---|"]
for wl, base, name in SCALE:
    rows, per = [], {"A": [], "B": []}
    for (w, a, k), (v, m) in sorted(runs.items(), key=lambda kv: (kv[0][2], kv[0][1])):
        if w != wl or a not in ("A", "B") or name not in v or (base, a, k) not in runs or name not in runs[(base, a, k)][0]: continue
        f = runs[(base, a, k)][0][name] / v[name]; rows.append({"round": k, "arm": "A" if a == "B" else "B", "value": f, **m})
        if k > 0: per[a].append(f)
    if not rows: continue
    out, n, ci, coll = run_ab(rows, False, f"{wl}-scaling"); raw.append(f"== {wl} scaling-vs-{base} native-vs-JVM\n{out}")
    md.append(f"| {wl} vs {base} | {fmt(statistics.median(per['A'])) if per['A'] else '-'} | {fmt(statistics.median(per['B'])) if per['B'] else '-'} | {n} | {'%.3f' % ci[0] if ci else '-'} | {'[%.3f, %.3f]' % (ci[1], ci[2]) if ci else '-'} | {verdict(n, ci)} |")
# the table rows the study decides
md += ["", "## What the study decides (generated from the rows above; only figures with status ok count; WEAK rows are not reportable)", "", "| row | workload | gating figures: JVM better / no difference / native better / weak | reading |", "|---|---|---|---|"]
def reading(wl):
    vs = [(n, res[(wl, n)]) for n, k, g, l in FIGS[wl] if g and (wl, n) in res]
    if not vs: return "-", "no data"
    jb = sum(1 for _, r in vs if r[3] == "ok" and r[2] == "JVM better"); nd = sum(1 for _, r in vs if r[3] == "ok" and r[2] == "no difference")
    nb = sum(1 for _, r in vs if r[3] == "ok" and r[2] == "native better"); wk = sum(1 for _, r in vs if r[3] != "ok")
    if wk: txt = "incomplete (WEAK figures): not reportable"
    elif jb and not nb: txt = "JVM wheel better" + ("" if not nd else " (and no difference elsewhere)")
    elif nb and not jb: txt = "native wheel better" + ("" if not nd else " (and no difference elsewhere)")
    elif jb and nb: txt = "split: " + "; ".join(f"{n} {r[2]}" for n, r in vs)
    else: txt = "no difference on every gating figure"
    return f"{jb} / {nd} / {nb} / {wk}", txt
for row, wls in (("single-thread OLTP", ["oltp1"]), ("concurrent: 1 writer + N readers", ["mixed_r1", "mixed_r2", "mixed_r4"]), ("concurrent: N parallel writers", ["writers_w1", "writers_w2", "writers_w4"])):
    for wl in wls:
        c, t = reading(wl); md.append(f"| {row} | {wl} | {c} | {t} |")
md.append("\n**Result: " + ("WEAK, not reportable (" + "; ".join(weak) + ")." if weak else "ok (every gating figure has >= 10 clean pairs, a decided or narrow CI and a clean A/A, no COLLISION, one JVM heap).") + "**")
open(f"{O}/ab-score.md", "w").write("\n".join(md) + "\n"); open(f"{O}/ab.txt", "w").write("\n".join(raw)); open(f"{O}/weak.txt", "w").write("".join(w + "\n" for w in weak))
print("\n".join(md)); sys.exit(3 if weak else 0)
