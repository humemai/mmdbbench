#!/usr/bin/env python3
"""REMOVE WHEN: the bulk-update-delete-ab-laptop study is finished. score.py OUTDIR: turns OUTDIR/ab/<wheel>-<wl>.<arm>.<k>.{txt,meta} into per-figure rounds jsonl, runs tools/ab.py --noise on each comparison, writes OUTDIR/ab-score.md (the tables and the verdict by the
README rule, per wheel), OUTDIR/ab.txt (every ab.py output, '== <unit> <ref> vs <arm> <figure>' blocks: night_score.sh reads it) and OUTDIR/weak.txt (one line per weakness; empty = not weak). The last line of ab-score.md is `ok` or `WEAK: ...`.
Exit 3 when weak (run_ab.sh then adds 2 rounds, up to MAXR), 0 otherwise. Pattern of ../ingest-index-matrix-ab-laptop-20261026/score.py. SCORE_NOISE=none: no noise log (the synthetic self-test).
Units: wheel (jvm, native: scored separately, never compared to each other) x workload (upd, del). Arms: A = ONE statement at 50% (the reference, always labelled A in ab.py's input), B = SQL loop by key (tx 10,000), C = record API loop (tx 10,000), D = UPSERT loop (upd), E = the B loop in ONE
transaction, Z = A again (A/A control), F/G/H = the statement at 1% / 10% / 100% (the share sweep). Compared arm is labelled B in ab.py's input: ratio compared/ref, < 1 = the compared arm is faster (time) or smaller (RSS, bytes).
Figures: wall_s (pattern + close: GATING), us_per_row (wall per touched row: the per-row normalised cost; GATING instead of wall_s when the compared arms did a different number of rows, e.g. capped loops), peak_rss_mib; reported: phase_s, close_s; db_bytes (deterministic: median of the per-round paired ratio, min and max).
RULE per comparison (README.md, written before any timed run): VERDICT for X vs ref: `no difference` if the 95% CI of the median ratio X/ref contains 1.00 or lies inside [0.97, 1.03]; else `ref faster` if its lower end is > 1.00, else `X faster`. WEAK (exit 3) when a gating comparison has < 10 clean pairs or a relative
CI width (hi - lo) / median > 0.10 (the A/A control Z: < 10 clean pairs or a CI that excludes 1.00), a COLLISION shows, or the kept JVM runs did not all get the same maximum heap. The share sweep (F, G, H) has no verdict word: its per-row ratio is labelled `cheaper per row`, `dearer per row` or `linear (inside 0.97..1.03)`."""
import glob, json, os, re, statistics, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); AB = os.path.join(H, "../../tools/ab.py"); NOISE = os.environ.get("SCORE_NOISE") or os.path.expanduser("~/build-scratch/laptop_noise.jsonl")
O = os.path.abspath(sys.argv[1]); D = os.path.join(O, "ab")
WHEELS = ("jvm", "native"); WLS = ("upd", "del"); ARMS = {"upd": "ABCDEZFGH", "del": "ABCEZFGH"}
NAME = {"A": "one statement (50%)", "B": "SQL loop by key, tx 10,000", "C": "record API loop, tx 10,000", "D": "UPSERT loop, tx 10,000", "E": "SQL loop by key, ONE tx", "Z": "A/A (statement again)", "F": "statement 1%", "G": "statement 10%", "H": "statement 100%"}
SHARE = {"F": 1, "G": 10, "A": 50, "H": 100}
COMPS = {"upd": [("A", "B"), ("A", "C"), ("A", "D"), ("A", "E"), ("A", "Z"), ("A", "F"), ("A", "G"), ("A", "H"), ("B", "C"), ("B", "D"), ("B", "E")],
         "del": [("A", "B"), ("A", "C"), ("A", "E"), ("A", "Z"), ("A", "F"), ("A", "G"), ("A", "H"), ("B", "C"), ("B", "E")]}
FIGS = ["wall_s", "us_per_row", "peak_rss_mib"]
runs = {}  # (unit, arm, k) -> (values, meta)
for meta in glob.glob(f"{D}/*.meta"):
    p = os.path.basename(meta)[:-5].split(".")
    if len(p) != 3 or not p[2].isdigit(): continue
    unit, arm, k = p[0], p[1], int(p[2]); f = meta[:-5] + ".txt"
    if not os.path.exists(f) or "-" not in unit: continue
    t = open(f, errors="replace").read()
    if not re.search(r"^CHECK ok " + unit.split("-", 1)[1] + r"\s*$", t, re.M): continue
    runs[(unit, arm, k)] = ({m.group(1): float(m.group(2)) for m in re.finditer(r"^RESULT (\w+) (\S+) \S+", t, re.M)}, json.load(open(meta)))
weak, raw, res = [], [], {}  # res[(unit, ref, arm, figure)] = (clean pairs, median, lo, hi, collision, verdict text of ab.py)
heaps = sorted({round(v.get("jvm_heap_max_mib", 0)) for (u, a, k), (v, _) in runs.items() if u.startswith("jvm-")})
if len(heaps) > 1 or (heaps and heaps[0] <= 0): weak.append(f"the kept JVM runs did not all get the same JVM heap (jvm_heap_max_mib {heaps}): the bindings' default follows the RAM the JVM sees")
def same_rows(unit, ref, arm):
    ks = sorted({k for (u, a, k) in runs if u == unit and a == arm and k >= 1})
    return all((unit, ref, k) in runs and runs[(unit, ref, k)][0].get("rows_touched") == runs[(unit, arm, k)][0].get("rows_touched") for k in ks)
def gate_fig(unit, ref, arm): return "wall_s" if arm in "FGHZ" or same_rows(unit, ref, arm) else "us_per_row"
def compare(unit, ref, arm, name):
    rows = []
    for (u, a, k), (vals, meta) in sorted(runs.items(), key=lambda kv: (kv[0][2], kv[0][1])):
        if u == unit and a in (ref, arm) and name in vals: rows.append({"round": k, "arm": "A" if a == ref else "B", "value": vals[name], **meta})
    if not rows: return None
    p = f"{D}/fig-{unit}-{ref}v{arm}-{name}.jsonl"; open(p, "w").write("\n".join(json.dumps(r) for r in rows) + "\n")
    out = subprocess.run([sys.executable, AB, p] + ([] if NOISE == "none" else ["--noise", NOISE]), capture_output=True, text=True).stdout
    raw.append(f"== {unit} {arm} vs {ref} ({NAME[arm]} / {NAME[ref]}) {name}\n{out}")
    n = int((re.search(r"clean pairs (\d+)", out) or [0, 0])[1]); med = re.search(r"median ratio B vs A ([\d.]+)  95% CI \[([\d.]+), ([\d.]+)\]", out)
    r = (n, float(med.group(1)) if med else None, float(med.group(2)) if med else None, float(med.group(3)) if med else None, "COLLISION:" in out, (re.search(r"VERDICT: (.*)", out) or [0, "none"])[1])
    res[(unit, ref, arm, name)] = r
    if r[4]: weak.append(f"{unit} {arm} vs {ref} {name}: COLLISION (another timed job overlapped; tools/ab.py)")
    return r
def fmt(r): return "-" if not r or r[1] is None else "%.3f [%.3f, %.3f]" % (r[1], r[2], r[3])
def verdict(r, ref, arm):
    if not r or r[1] is None: return "no data"
    n, med, lo, hi = r[:4]
    if lo <= 1.0 <= hi or (lo >= 0.97 and hi <= 1.03): return "no difference"
    return f"{NAME[ref]} faster" if lo > 1.0 else f"{NAME[arm]} faster"
def scaling(r):
    if not r or r[1] is None: return "-"
    lo, hi = r[2], r[3]
    if lo <= 1.0 <= hi or (lo >= 0.97 and hi <= 1.03): return "linear (inside 0.97..1.03 or CI contains 1.00)"
    return "dearer per row than at 50%" if lo > 1.0 else "cheaper per row than at 50%"
def med_abs(unit, arm, name):
    v = [vals[name] for (u, a, k), (vals, _) in runs.items() if u == unit and a == arm and k >= 1 and name in vals]
    return statistics.median(v) if v else None
def bytes_ratio(unit, ref, arm):
    ks = sorted({k for (u, a, k) in runs if u == unit and k >= 1}); rt = [runs[(unit, arm, k)][0]["db_bytes"] / runs[(unit, ref, k)][0]["db_bytes"] for k in ks if (unit, arm, k) in runs and (unit, ref, k) in runs and runs[(unit, ref, k)][0].get("db_bytes")]
    return rt
md = ["# ab.py score: write patterns for changing or removing many records (statement, loops, record API), per wheel\n",
      f"JVM wheel max heap in every kept run: {heaps} MiB (bindings default). Native wheel: explicit -Xmx = 50% of RAM (the wheel default written out). The two wheels are scored separately and never compared. Each run is a fresh process on a fresh copy of the wheel's template database (copy not timed).\n",
      "ab.py --noise, ABBA, round 0 dropped. Ratio compared-arm / reference, < 1 means the compared arm is faster (time) or smaller (RSS, bytes). wall_s = pattern (last commit included) + db.close(); us_per_row = wall per touched row. gate = the figure that feeds the stop rule.\n"]
for w in WHEELS:
    for wl in WLS:
        unit = f"{w}-{wl}"
        for ref, arm in COMPS[wl]:
            for name in FIGS: compare(unit, ref, arm, name)
# 1. pattern table: X vs A
md += ["## 1. Pattern against the one statement (ref A, 50% of the rows)", "", "| wheel | workload | pattern | gate | clean pairs | wall_s X/A [95% CI] | us_per_row X/A [95% CI] | verdict (gate figure) | peak RSS X/A | db bytes X/A [min, max] |", "|---|---|---|---|---|---|---|---|---|---|"]
best = {}
for w in WHEELS:
    for wl in WLS:
        unit = f"{w}-{wl}"; aa = res.get((unit, "A", "Z", "wall_s")); aar = res.get((unit, "A", "Z", "peak_rss_mib"))
        aa_ok = bool(aa and aa[0] >= 10 and aa[2] is not None and aa[2] <= 1.0 <= aa[3])
        if aa is None or aa[0] < 10: weak.append(f"{unit} A/A control: {aa[0] if aa else 0} clean pairs on wall_s (need 10)")
        elif not aa_ok: weak.append(f"{unit} A/A control not clean: wall_s CI [{aa[2]}, {aa[3]}] excludes 1.00 (the arms' positions or the machine bias the ratio)")
        rss_trust = bool(aar and aar[1] is not None and 0.90 <= aar[1] <= 1.10)
        cands = []
        for ref, arm in COMPS[wl]:
            if ref != "A" or arm in "FGH": continue
            gf = gate_fig(unit, ref, arm); r = res.get((unit, ref, arm, gf)); rw = res.get((unit, ref, arm, "wall_s")); ru = res.get((unit, ref, arm, "us_per_row")); rr = res.get((unit, ref, arm, "peak_rss_mib")); br = bytes_ratio(unit, ref, arm)
            if arm == "Z": v = "A/A: " + ("clean" if aa_ok else "NOT clean")
            else:
                v = verdict(r, ref, arm)
                if r is None or r[0] < 10: weak.append(f"{unit} {NAME[arm]} vs A: {r[0] if r else 0} clean pairs on {gf} (need 10)")
                elif r[3] - r[2] > 0.10 * r[1]: weak.append(f"{unit} {NAME[arm]} vs A: {gf} CI relative width {(r[3] - r[2]) / r[1]:.3f} > 0.10 ([{r[2]}, {r[3]}])")
                if r and r[1] is not None and v.endswith("faster") and arm in "BCDE" and not v.startswith(NAME["A"]) : cands.append((r[1], arm))
            md.append(f"| {w} | {wl} | {arm} {NAME[arm]} | {gf} | {r[0] if r else 0} | {fmt(rw)} | {fmt(ru)} | {v} | {'%.3f' % rr[1] if rr and rr[1] is not None else '-'}{'' if rss_trust else ' (A/A RSS not within 0.90..1.10: not trusted)'} | "
                      f"{'%.4f [%.4f, %.4f]' % (statistics.median(br), min(br), max(br)) if br else '-'} |")
        best[(w, wl)] = min(cands) if cands else None
# 2. loop against loop
md += ["", "## 2. Loop against loop (ref B = SQL loop by key, tx 10,000)", "", "| wheel | workload | compared | gate | clean pairs | wall_s X/B [95% CI] | us_per_row X/B [95% CI] | verdict (gate figure) | peak RSS X/B |", "|---|---|---|---|---|---|---|---|---|"]
chunk = {}
for w in WHEELS:
    for wl in WLS:
        unit = f"{w}-{wl}"
        for ref, arm in COMPS[wl]:
            if ref != "B": continue
            gf = gate_fig(unit, ref, arm); r = res.get((unit, ref, arm, gf)); rw = res.get((unit, ref, arm, "wall_s")); ru = res.get((unit, ref, arm, "us_per_row")); rr = res.get((unit, ref, arm, "peak_rss_mib")); v = verdict(r, ref, arm)
            if r is None or r[0] < 10: weak.append(f"{unit} {NAME[arm]} vs B: {r[0] if r else 0} clean pairs on {gf} (need 10)")
            elif r[3] - r[2] > 0.10 * r[1]: weak.append(f"{unit} {NAME[arm]} vs B: {gf} CI relative width {(r[3] - r[2]) / r[1]:.3f} > 0.10 ([{r[2]}, {r[3]}])")
            if arm == "E": chunk[(w, wl)] = (v, r, rr)
            md.append(f"| {w} | {wl} | {arm} {NAME[arm]} | {gf} | {r[0] if r else 0} | {fmt(rw)} | {fmt(ru)} | {v} | {'%.3f' % rr[1] if rr and rr[1] is not None else '-'} |")
# 3. share sweep
md += ["", "## 3. Share sweep of the statement (ref A = 50%)", "", "| wheel | workload | share | rows touched | clean pairs | median wall s | median us/row | wall X/A [95% CI] | us_per_row X/A [95% CI] | per-row cost vs 50% |", "|---|---|---|---|---|---|---|---|---|---|"]
for w in WHEELS:
    for wl in WLS:
        unit = f"{w}-{wl}"
        for arm in "FGAH":
            if arm == "A":
                md.append(f"| {w} | {wl} | 50% | {med_abs(unit, 'A', 'rows_touched') and int(med_abs(unit, 'A', 'rows_touched'))} | - | {med_abs(unit, 'A', 'wall_s') and '%.3f' % med_abs(unit, 'A', 'wall_s')} | {med_abs(unit, 'A', 'us_per_row') and '%.2f' % med_abs(unit, 'A', 'us_per_row')} | 1 (reference) | 1 (reference) | - |"); continue
            rw = res.get((unit, "A", arm, "wall_s")); ru = res.get((unit, "A", arm, "us_per_row"))
            for r_, nm in ((rw, "wall_s"), (ru, "us_per_row")):
                if r_ is None or r_[0] < 10: weak.append(f"{unit} sweep {NAME[arm]} {nm}: {r_[0] if r_ else 0} clean pairs (need 10)")
                elif r_[3] - r_[2] > 0.10 * r_[1]: weak.append(f"{unit} sweep {NAME[arm]} {nm}: CI relative width {(r_[3] - r_[2]) / r_[1]:.3f} > 0.10")
            mt, mw, mu = med_abs(unit, arm, "rows_touched"), med_abs(unit, arm, "wall_s"), med_abs(unit, arm, "us_per_row")
            md.append(f"| {w} | {wl} | {SHARE[arm]}% | {int(mt) if mt else '-'} | {rw[0] if rw else 0} | {'%.3f' % mw if mw else '-'} | {'%.2f' % mu if mu else '-'} | {fmt(rw)} | {fmt(ru)} | {scaling(ru)} |")
# 4. absolute medians
md += ["", "## 4. Absolute figures (median of the kept runs of rounds >= 1; not a ratio, no CI)", "", "| wheel | workload | arm | runs | rows touched | wall s | phase s | close s | us/row | peak RSS MiB | db bytes |", "|---|---|---|---|---|---|---|---|---|---|---|"]
for w in WHEELS:
    for wl in WLS:
        unit = f"{w}-{wl}"
        for arm in ARMS[wl]:
            n = sum(1 for (u, a, k) in runs if u == unit and a == arm and k >= 1)
            if not n: continue
            g_ = lambda nm, f="%.3f": (f % med_abs(unit, arm, nm)) if med_abs(unit, arm, nm) is not None else "-"
            md.append(f"| {w} | {wl} | {arm} {NAME[arm]} | {n} | {g_('rows_touched', '%.0f')} | {g_('wall_s')} | {g_('phase_s')} | {g_('close_s')} | {g_('us_per_row', '%.2f')} | {g_('peak_rss_mib', '%.0f')} | {g_('db_bytes', '%.0f')} |")
# 5. recommendation
md += ["", "## 5. Recommendation table (generated by the rule; per wheel and workload)", "", "| wheel | workload | recommended pattern | median wall X/A [CI] | record API loop vs SQL loop (C/B) | transaction size (E/B): verdict, RSS E/B |", "|---|---|---|---|---|---|"]
for w in WHEELS:
    for wl in WLS:
        unit = f"{w}-{wl}"; b = best[(w, wl)]; cb = res.get((unit, "B", "C", gate_fig(unit, "B", "C"))); ck = chunk.get((w, wl))
        pat = f"{b[1]} {NAME[b[1]]}" if b else "A one statement (no loop passed the rule as faster)"
        wr = res.get((unit, "A", b[1], "wall_s")) if b else None
        md.append(f"| {w} | {wl} | {pat} | {fmt(wr) if b else '-'} | {fmt(cb)}: {verdict(cb, 'B', 'C')} | " + (f"{ck[0]}; RSS {'%.3f' % ck[2][1] if ck[2] and ck[2][1] is not None else '-'} |" if ck else "- |"))
md += ["", "ok" if not weak else "WEAK: " + "; ".join(weak)]
open(f"{O}/ab-score.md", "w").write("\n".join(md) + "\n"); open(f"{O}/ab.txt", "w").write("\n".join(raw)); open(f"{O}/weak.txt", "w").write("".join(x + "\n" for x in weak))
print("\n".join(md)); sys.exit(3 if weak else 0)
