#!/usr/bin/env python3
"""REMOVE WHEN: the ingest-index-matrix-ab-laptop study is finished. score.py OUTDIR: turns OUTDIR/ab/<wheel>-<shape>.<arm>.<k>.{txt,meta} into per-figure rounds jsonl, runs tools/ab.py --noise on each, writes OUTDIR/ab-score.md (the tables and the
verdict by the README rule, per wheel), OUTDIR/ab.txt (every ab.py output, '== <pair> <figure>' blocks: night_score.sh reads it) and OUTDIR/weak.txt (one line per weakness; empty = not weak). The last line of ab-score.md is `ok` or `WEAK: ...`.
Exit 3 when weak (run_ab.sh then adds 2 rounds, up to MAXR), 0 otherwise. Pattern of ../jvm-commitsize-ab-laptop-20261026/score.py.
Units: wheel (jvm, native: scored separately, never compared to each other) x shape (narrow, wide, vec, graph). Arms: A = UNIQUE before (reference; always labelled A in ab.py's input), B = UNIQUE after, C = UNIQUE_HASH before, D = UNIQUE_HASH after,
Z = A again (the A/A control). The compared arm is labelled B in ab.py's input: ratio compared/A, < 1 = the compared arm is faster (time) or smaller (RSS, bytes).
Figures: total_s (load + index build: GATING), peak_rss_mib (part of the rule), reported: load_s, index_s, insert_s; db_bytes (deterministic: median of the per-round paired ratio, min and max shown, no CI).
RULE (README.md, written before any timed run). For a (wheel, shape) a strategy S in B, C, D becomes the RECOMMENDED one when ALL hold: (1) total_s: >= 10 clean pairs and the 95% CI upper bound of the S/A median ratio < 1.00;
(2) peak RSS: the median ratio S/A <= 1.10; (3) the A/A control (Z) of that unit has >= 10 clean pairs on total_s and its 95% CI contains 1.00; (4) no COLLISION. Among passing strategies the lowest median total_s ratio; otherwise A stays.
WEAK (exit 3) when a candidate total_s figure has < 10 clean pairs or a CI wider than 0.10, an A/A total_s control has < 10 clean pairs or a CI that excludes 1.00, the A/A median RSS ratio is outside [0.95, 1.05], a COLLISION shows, or the kept
JVM runs did not all get the same maximum heap."""
import glob, json, os, re, statistics, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); AB = os.path.join(H, "../../tools/ab.py"); NOISE = os.environ.get("SCORE_NOISE") or os.path.expanduser("~/build-scratch/laptop_noise.jsonl")  # SCORE_NOISE=none: no noise log (tests)
O = os.path.abspath(sys.argv[1]); D = os.path.join(O, "ab")
WHEELS = ("jvm", "native"); SHAPES = ("narrow", "shuf", "wide", "vec", "graph")
CAND = [("B", "UNIQUE after"), ("C", "UNIQUE_HASH before"), ("D", "UNIQUE_HASH after"), ("Z", "A/A")]
GATE, RSS = "total_s", "peak_rss_mib"; EXTRA = ["load_s", "index_s", "insert_s"]
runs = {}  # (unit, arm, k) -> (values, meta)
for meta in glob.glob(f"{D}/*.meta"):
    p = os.path.basename(meta)[:-5].split(".")
    if len(p) != 3 or not p[2].isdigit(): continue
    unit, arm, k = p[0], p[1], int(p[2]); f = meta[:-5] + ".txt"
    if not os.path.exists(f) or "-" not in unit: continue
    t = open(f, errors="replace").read()
    if not re.search(r"^CHECK ok " + unit.split("-", 1)[1] + r"\s*$", t, re.M): continue
    runs[(unit, arm, k)] = ({m.group(1): float(m.group(2)) for m in re.finditer(r"^RESULT (\w+) (\S+) \S+", t, re.M)}, json.load(open(meta)))
weak, raw, res = [], [], {}  # res[(unit, arm, figure)] = (clean pairs, median, lo, hi, collision)
heaps = sorted({round(v.get("jvm_heap_max_mib", 0)) for (u, a, k), (v, _) in runs.items() if u.startswith("jvm-")})
if len(heaps) > 1 or (heaps and heaps[0] <= 0): weak.append(f"the kept JVM runs did not all get the same JVM heap (jvm_heap_max_mib {heaps}): the bindings' default follows the RAM the JVM sees")
md = ["# ab.py score: index strategy of a bulk load (insert_many / graph_batch defaults), per wheel\n",
      f"JVM wheel max heap in every kept run: {heaps} MiB (bindings default). Native wheel: explicit -Xmx = 50% of RAM (the wheel default written out). The two wheels are scored separately and never compared.\n",
      "ab.py --noise, ABBA, round 0 dropped. Ratio compared-arm / A (A = UNIQUE before), < 1 means the compared arm is faster (time figures) or smaller (peak RSS). gate = the figure feeds the stop rule. Z rows are the A/A control (A again).\n",
      "| wheel | shape | compared arm | figure | gate | clean pairs | median ratio | 95% CI | verdict |", "|---|---|---|---|---|---|---|---|---|"]
for w in WHEELS:
    for s in SHAPES:
        unit = f"{w}-{s}"
        for arm, label in CAND:
            for name in [GATE, RSS] + EXTRA:
                rows = []
                for (u, a, k), (vals, meta) in sorted(runs.items(), key=lambda kv: (kv[0][2], kv[0][1])):
                    if u == unit and a in ("A", arm) and name in vals: rows.append({"round": k, "arm": "A" if a == "A" else "B", "value": vals[name], **meta})
                if not rows: continue
                p = f"{D}/fig-{unit}-{arm}vA-{name}.jsonl"; open(p, "w").write("\n".join(json.dumps(r) for r in rows) + "\n")
                out = subprocess.run([sys.executable, AB, p] + ([] if NOISE == "none" else ["--noise", NOISE]), capture_output=True, text=True).stdout
                raw.append(f"== {unit} {arm} vs A ({label}) {name}\n{out}")
                n = int((re.search(r"clean pairs (\d+)", out) or [0, 0])[1]); med = re.search(r"median ratio B vs A ([\d.]+)  95% CI \[([\d.]+), ([\d.]+)\]", out)
                ver = (re.search(r"VERDICT: (.*)", out) or [0, "none"])[1]; coll = "COLLISION:" in out
                res[(unit, arm, name)] = (n, float(med.group(1)) if med else None, float(med.group(2)) if med else None, float(med.group(3)) if med else None, coll)
                md.append(f"| {w} | {s} | {arm} ({label}) | {name} | {'yes' if name == GATE else ''} | {n} | {med.group(1) if med else '-'} | {'[%s, %s]' % (med.group(2), med.group(3)) if med else '-'} | {ver} |")
                if coll: weak.append(f"{unit} {arm} {name}: COLLISION (another timed job overlapped; tools/ab.py)")
# file bytes: paired per round against A, deterministic
md += ["", "## File bytes of the closed database (deterministic; median of the per-round ratio compared/A [min, max])", "", "| wheel | shape | arm | rounds | ratio | A bytes (median) |", "|---|---|---|---|---|---|"]
for w in WHEELS:
    for s in SHAPES:
        unit = f"{w}-{s}"; ks = sorted({k for (u, a, k) in runs if u == unit and k >= 1})
        for arm, label in CAND:
            rt = [runs[(unit, arm, k)][0]["db_bytes"] / runs[(unit, "A", k)][0]["db_bytes"] for k in ks if (unit, arm, k) in runs and (unit, "A", k) in runs and runs[(unit, "A", k)][0].get("db_bytes")]
            ab = [runs[(unit, "A", k)][0]["db_bytes"] for k in ks if (unit, "A", k) in runs]
            if rt: md.append(f"| {w} | {s} | {arm} ({label}) | {len(rt)} | {statistics.median(rt):.4f} [{min(rt):.4f}, {max(rt):.4f}] | {statistics.median(ab):.0f} |")
# the rule
md += ["", "## Verdict by the rule (generated)", "",
       "Rule (README.md, written before any timed run): S in B, C, D is the recommended strategy of a (wheel, shape) if (1) total_s S/A: >= 10 clean pairs and the 95% CI upper bound < 1.00; (2) peak RSS median ratio S/A <= 1.10; (3) the A/A control has >= 10 clean pairs on total_s and its CI contains 1.00; (4) no COLLISION. Lowest median total_s ratio among the passing ones, otherwise A (UNIQUE before) stays.", "",
       "| wheel | shape | strategy | total_s pairs | total_s ratio [CI] | (1) | RSS ratio | (2) | A/A pairs, CI | (3) | result |", "|---|---|---|---|---|---|---|---|---|---|---|"]
rec = {}
for w in WHEELS:
    for s in SHAPES:
        unit = f"{w}-{s}"; aa = res.get((unit, "Z", GATE)); aar = res.get((unit, "Z", RSS))
        aa_ok = bool(aa and aa[0] >= 10 and aa[2] is not None and aa[2] <= 1.0 <= aa[3])
        if aa is None or aa[0] < 10: weak.append(f"{unit} A/A control: {aa[0] if aa else 0} clean pairs on total_s (need 10)")
        elif not aa_ok: weak.append(f"{unit} A/A control not clean: total_s CI [{aa[2]}, {aa[3]}] excludes 1.00 (the arms' positions or the machine bias the ratio)")
        if aar is None or aar[1] is None or not (0.95 <= aar[1] <= 1.05): weak.append(f"{unit} A/A peak RSS median ratio {aar[1] if aar else None} outside [0.95, 1.05]")
        passed = []
        for arm, label in CAND[:3]:
            wl_ = res.get((unit, arm, GATE)); r = res.get((unit, arm, RSS))
            c1 = bool(wl_ and wl_[0] >= 10 and wl_[3] is not None and wl_[3] < 1.0); c2 = bool(r and r[1] is not None and r[1] <= 1.10)
            coll = any(res.get((unit, x, n), (0, 0, 0, 0, False))[4] for x in ("B", "C", "D", "Z") for n in (GATE, RSS))
            ok = c1 and c2 and aa_ok and not coll
            if wl_ is None or wl_[0] < 10: weak.append(f"{unit} {label}: {wl_[0] if wl_ else 0} clean pairs on total_s (need 10)")
            elif wl_[3] - wl_[2] > 0.10: weak.append(f"{unit} {label}: total_s CI wider than 0.10 ([{wl_[2]}, {wl_[3]}])")
            if ok: passed.append((arm, label, wl_, r))
            md.append(f"| {w} | {s} | {arm} ({label}) | {wl_[0] if wl_ else 0} | {'%.3f [%.3f, %.3f]' % (wl_[1], wl_[2], wl_[3]) if wl_ and wl_[2] is not None else '-'} | {'pass' if c1 else 'FAIL'} | "
                      f"{'%.3f' % r[1] if r and r[1] is not None else '-'} | {'pass' if c2 else 'FAIL'} | {aa[0] if aa else 0}, {'[%.3f, %.3f]' % (aa[2], aa[3]) if aa and aa[2] is not None else '-'} | {'clean' if aa_ok else 'NOT clean'} | {'**PASS**' if ok else 'fail'} |")
        rec[(w, s)] = min(passed, key=lambda x: x[2][1]) if passed else None
md += ["", "## Recommendation table (generated; per wheel, A = UNIQUE before stays unless a strategy passed)", "", "| wheel | shape | recommended | total_s ratio vs A [CI] | peak RSS ratio vs A |", "|---|---|---|---|---|"]
for w in WHEELS:
    for s in SHAPES:
        b = rec[(w, s)]
        md.append(f"| {w} | {s} | " + (f"{b[0]} ({b[1]}) | {b[2][1]:.3f} [{b[2][2]:.3f}, {b[2][3]:.3f}] | {b[3][1]:.3f} |" if b else "A (UNIQUE before, the default pattern) | - | - |"))
md += ["", "ok" if not weak else "WEAK: " + "; ".join(weak)]
open(f"{O}/ab-score.md", "w").write("\n".join(md) + "\n"); open(f"{O}/ab.txt", "w").write("\n".join(raw)); open(f"{O}/weak.txt", "w").write("".join(x + "\n" for x in weak))
print("\n".join(md)); sys.exit(3 if weak else 0)
