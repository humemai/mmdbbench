#!/usr/bin/env python3
"""REMOVE WHEN: the index-types-read-ab-laptop study is finished. score.py OUTDIR: turns OUTDIR/ab/<wheel>.<arm>.<k>.{txt,meta} into per-figure rounds jsonl, runs tools/ab.py --noise on each, writes OUTDIR/ab-score.md (tables and the verdict by the README rule,
per wheel), OUTDIR/ab.txt (every ab.py output, '== <wheel> <arm> vs A (<label>) <figure>' blocks: night_score.sh reads it) and OUTDIR/weak.txt (one line per weakness; empty = not weak). The last line of ab-score.md is `ok` or `WEAK: ...`.
Exit 3 when weak (run_ab.sh then adds 2 rounds, up to MAXR), 0 otherwise. Pattern of ../ingest-index-matrix-ab-laptop-20261026/score.py; the 2 wheels (jvm, native) are scored separately and never compared.
Arms: A = UNIQUE (LSM, reference; always labelled A in ab.py's input), B = UNIQUE_HASH, C = NOTUNIQUE, D = no index, E = UNIQUE built after the load, F = UNIQUE_HASH built after the load, Z = A again (the A/A control). The compared arm is labelled B in ab.py's input.
Figures (one per shape, per-query mean in microseconds, ratio compared/A, < 1 = the compared arm is faster) + peak_rss_mib (ratio). Reported: open_s, query_s, wall_s, rss_open_mib, db_bytes, idx_bytes (levels per arm).
RULE (README.md, written before any timed run). Cell = (wheel, figure, compared arm). VERDICT: `faster` when the 95% CI of the median per-round ratio lies below 1.00 and not inside 0.97..1.03; `slower` when above 1.00 and not inside 0.97..1.03; otherwise `no difference`
(the CI contains 1.00 or lies inside 0.97..1.03). WEAK (exit 3) when a cell has < 10 clean pairs, a CI wider than 0.10 x max(1, median ratio) (relative width where the ratio is far from 1), a COLLISION shows, an A/A (Z) cell has a CI that neither contains 1.00 nor lies inside
0.97..1.03, the A/A peak RSS median ratio is outside [0.95, 1.05], or the kept JVM runs did not all get the same maximum heap. A figure that exists for A but not for the compared arm (the engine refused the call on every kept run) is not scored; the refusal is listed in the outcomes table.
A figure that exists for the compared arm but not for A (dupacc_us: the duplicate was ACCEPTED) is not scored either; it is listed in the levels table."""
import glob, json, os, re, statistics, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
H = os.path.dirname(os.path.abspath(__file__)); AB = os.path.join(H, "../../tools/ab.py"); NOISE = os.environ.get("SCORE_NOISE") or os.path.expanduser("~/build-scratch/laptop_noise.jsonl")  # SCORE_NOISE=none: no noise log (tests)
O = os.path.abspath(sys.argv[1]); D = os.path.join(O, "ab")
WHEELS = ("jvm", "native")
CAND = [("B", "UNIQUE_HASH"), ("C", "NOTUNIQUE"), ("D", "no index"), ("E", "UNIQUE after load"), ("F", "UNIQUE_HASH after load"), ("Z", "A/A")]
REPORTED = ["open_s", "query_s", "wall_s", "rss_open_mib", "db_bytes", "idx_bytes"]; RSS = "peak_rss_mib"
PLAN_NAMES = ["pt_int_sql", "pt_str_sql", "grp_eq", "in_int", "range_int", "order_asc", "like_str", "range_str"]
runs = {}; infos = {}  # (wheel, arm, k) -> (values, meta); -> (info line, {plan: 0/1})
for meta in glob.glob(f"{D}/*.meta"):
    p = os.path.basename(meta)[:-5].split(".")
    if len(p) != 3 or not p[2].isdigit() or p[0] not in WHEELS: continue
    w, arm, k = p[0], p[1], int(p[2]); f = meta[:-5] + ".txt"
    if not os.path.exists(f): continue
    t = open(f, errors="replace").read()
    if not re.search(r"^CHECK ok read\s*$", t, re.M): continue
    runs[(w, arm, k)] = ({m.group(1): float(m.group(2)) for m in re.finditer(r"^RESULT (\w+) (\S+) \S+", t, re.M)}, json.load(open(meta)))
    infos[(w, arm, k)] = ((re.search(r"^INFO .*", t, re.M) or [""])[0], {m.group(1): int(m.group(2)) for m in re.finditer(r"^PLAN (\w+) index=(\d)", t, re.M)})
weak, raw, res, lv = [], [], {}, {}
heaps = sorted({round(v.get("jvm_heap_max_mib", 0)) for (w, a, k), (v, _) in runs.items() if w == "jvm"})
if len(heaps) > 1 or (heaps and heaps[0] <= 0): weak.append(f"the kept JVM runs did not all get the same JVM heap (jvm_heap_max_mib {heaps}): the bindings' default follows the RAM the JVM sees")
figs = {w: sorted({n for (ww, a, k), (v, _) in runs.items() if ww == w for n in v if n.endswith("_us")}) + [RSS] for w in WHEELS}
def verdict(med, lo, hi):
    if med is None or lo is None: return "none"
    if lo <= 1.0 <= hi or (lo >= 0.97 and hi <= 1.03): return "no difference"
    return "faster" if hi < 1.0 else "slower"
def one(task):
    w, arm, label, name = task; rows = []
    for (ww, a, k), (vals, meta) in sorted(runs.items(), key=lambda kv: (kv[0][2], kv[0][1])):
        if ww == w and a in ("A", arm) and name in vals: rows.append({"round": k, "arm": "A" if a == "A" else "B", "value": vals[name], **meta})
    if not any(r["arm"] == "B" for r in rows) or not any(r["arm"] == "A" for r in rows): return task, None, ""
    p = f"{D}/fig-{w}-{arm}vA-{name}.jsonl"; open(p, "w").write("\n".join(json.dumps(r) for r in rows) + "\n")
    out = subprocess.run([sys.executable, AB, p] + ([] if NOISE == "none" else ["--noise", NOISE]), capture_output=True, text=True).stdout
    return task, rows, out
tasks = [(w, arm, label, name) for w in WHEELS for name in figs[w] for arm, label in CAND]
with ThreadPoolExecutor(max_workers=4) as ex: outs = list(ex.map(one, tasks))
for (w, arm, label, name), rows, out in outs:
    if rows is None: continue
    raw.append(f"== {w} {arm} vs A ({label}) {name}\n{out}")
    n = int((re.search(r"clean pairs (\d+)", out) or [0, 0])[1]); med = re.search(r"median ratio B vs A ([\d.]+)  95% CI \[([\d.]+), ([\d.]+)\]", out); coll = "COLLISION:" in out
    res[(w, arm, name)] = (n, float(med.group(1)) if med else None, float(med.group(2)) if med else None, float(med.group(3)) if med else None, coll)
for w in WHEELS:
    for arm in "A" + "".join(x for x, _ in CAND):
        ks = sorted({k for (ww, a, k) in runs if ww == w and a == arm and k >= 1})
        for name in sorted({n for (ww, a, k), (v, _) in runs.items() if ww == w and a == arm for n in v}):
            vs = [runs[(w, arm, k)][0][name] for k in ks if name in runs[(w, arm, k)][0]]
            if vs: lv[(w, arm, name)] = (statistics.median(vs), min(vs), max(vs), len(vs))
md = ["# ab.py score: what the index types buy at read time (template databases, one process per run), per wheel\n",
      f"JVM wheel max heap in every kept run: {heaps} MiB (bindings default). Native wheel: explicit -Xmx = 50% of RAM (the wheel default written out). The two wheels are scored separately and never compared.\n",
      "ab.py --noise, ABBA, round 0 dropped. Ratio compared-arm / A (A = UNIQUE LSM), < 1 means the compared arm is faster (per-query mean, microseconds) or smaller (peak RSS). Z rows are the A/A control (A again). Cell text: median ratio [95% CI] verdict (clean pairs).\n"]
cell = lambda r: "-" if r is None or r[1] is None else f"{r[1]:.3f} [{r[2]:.3f}, {r[3]:.3f}] {verdict(*r[1:4])} ({r[0]})"
tally = {}
for w in WHEELS:
    md += [f"## {w} wheel: per-query mean of every shape (A level in microseconds, then ratio vs A per compared arm)\n", "| figure | A level (us; MiB for peak_rss_mib) | " + " | ".join(f"{x} {l}" for x, l in CAND) + " |", "|---|---|" + "---|" * len(CAND)]
    for name in figs[w]:
        a_lv = lv.get((w, "A", name)); md.append(f"| {name} | {'%.4g' % a_lv[0] if a_lv else '-'} | " + " | ".join(cell(res.get((w, x, name))) for x, _ in CAND) + " |")
        for x, _ in CAND:
            r = res.get((w, x, name))
            if r is None: continue
            n, med, lo, hi, coll = r
            if n < 10: weak.append(f"{w} {x} {name}: {n} clean pairs (need 10)")
            elif med is None or hi - lo > 0.10 * max(1.0, med): weak.append(f"{w} {x} {name}: CI [{lo}, {hi}] wider than 0.10 x max(1, median {med})")
            if coll: weak.append(f"{w} {x} {name}: COLLISION (another timed job overlapped; tools/ab.py)")
            v = verdict(med, lo, hi)
            if x == "Z":
                if v != "no difference": weak.append(f"{w} Z {name}: A/A control not clean (CI [{lo}, {hi}] neither contains 1.00 nor lies inside 0.97..1.03)")
            elif name != RSS: tally.setdefault((w, x), {}).setdefault(v, 0); tally[(w, x)][v] += 1
    zr = res.get((w, "Z", RSS))
    if zr is None or zr[1] is None or not (0.95 <= zr[1] <= 1.05): weak.append(f"{w} A/A peak RSS median ratio {zr[1] if zr else None} outside [0.95, 1.05]")
    md.append("")
md += ["## Summary: how many shapes each arm wins or loses against A (A/A row = what noise alone does)\n", "| wheel | arm | faster | slower | no difference | other |", "|---|---|---|---|---|---|"]
for w in WHEELS:
    for x, l in CAND[:-1]:
        t = tally.get((w, x), {}); md.append(f"| {w} | {x} {l} | {t.get('faster', 0)} | {t.get('slower', 0)} | {t.get('no difference', 0)} | {t.get('none', 0)} |")
    zt = {}
    for name in figs[w]:
        if name != RSS and (w, "Z", name) in res: v = verdict(*res[(w, "Z", name)][1:4]); zt[v] = zt.get(v, 0) + 1
    md.append(f"| {w} | Z A/A | {zt.get('faster', 0)} | {zt.get('slower', 0)} | {zt.get('no difference', 0)} | {zt.get('none', 0)} |")
md += ["", "## Levels per arm (median over kept rounds >= 1 [min, max], runs)\n", "| wheel | arm | figure | median | min | max | runs |", "|---|---|---|---|---|---|---|"]
for w in WHEELS:
    for arm in "ABCDEFZ":
        for name in REPORTED + [n for n in sorted({n for (ww, a, n) in lv if ww == w and a == arm}) if n.startswith(("dupacc", "jvm_heap")) or n == RSS]:
            m = lv.get((w, arm, name))
            if m: md.append(f"| {w} | {arm} | {name} | {m[0]:.6g} | {m[1]:.6g} | {m[2]:.6g} | {m[3]} |")
md += ["", "## Outcomes (the last kept round of each arm: what the engine did; a finding, not an error)\n", "| wheel | arm | refused/ran shapes | dup behaviour | grp index | plans (1 = index) |", "|---|---|---|---|---|---|"]
for w in WHEELS:
    for arm in "ABCDEFZ":
        ks = sorted(k for (ww, a, k) in infos if ww == w and a == arm)
        if not ks: continue
        line, plans = infos[(w, arm, ks[-1])]; oc = re.search(r"outcomes=(\{.*?\}) nq=", line)
        outc = json.loads(oc.group(1)) if oc else {}; refused = [f"{n}={v}" for n, v in outc.items() if v != "ran"]
        de = re.search(r"dup_error=(.*?) grp_index=", line); gi = re.search(r"grp_index=(\S+)", line)
        md.append(f"| {w} | {arm} | {'; '.join(refused) or 'all ran'} | {(de.group(1)[:90] if de else '-')} | {gi.group(1) if gi else '-'} | " + " ".join(f"{p}={plans.get(p, '-')}" for p in PLAN_NAMES) + " |")
md += ["", "ok" if not weak else f"WEAK: {len(weak)} weak cell(s): " + "; ".join(weak[:10]) + (" ..." if len(weak) > 10 else "")]
open(f"{O}/ab-score.md", "w").write("\n".join(md) + "\n"); open(f"{O}/ab.txt", "w").write("\n".join(raw)); open(f"{O}/weak.txt", "w").write("".join(x + "\n" for x in weak))
print("\n".join(md)); sys.exit(3 if weak else 0)
