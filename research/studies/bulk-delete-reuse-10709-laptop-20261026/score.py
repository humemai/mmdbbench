#!/usr/bin/env python3
"""REMOVE WHEN: the bulk-delete-reuse-10709-laptop study is finished. score.py OUTDIR: turns OUTDIR/ab/<wheel>.<arm>.<k>.{txt,meta} into per-figure rounds jsonl, runs tools/ab.py --noise on each (TIMED figures), computes the
file-size medians (DETERMINISTIC figures, not through ab.py), writes OUTDIR/ab-score.md (tables and the verdict by the README rule), OUTDIR/ab.txt (every ab.py output, '== <pair> <figure>' blocks: night_score.sh reads it) and
OUTDIR/weak.txt (one line per weakness; empty = not weak). The last line of ab-score.md is `ok` or `WEAK ...`; exit 3 when weak, 0 otherwise.
Pattern of ../jvm-commitsize-ab-laptop-20261026/score.py. Families: native and jvm are scored separately and never compared to each other. The reference arm is A; ab.py's input labels the compared arm B (ratio compared/A, < 1 = the compared arm is faster).
RULE (README.md, written before any timed run), per wheel family:
  TIME (gating): reload_c25_s = the total insert time of cycles 2-5. ESCALATE-by-time when arm B (6 s pause) has >= 10 clean pairs and the 95% CI upper bound of B/A < 0.95.
  SIZE: bytes_total after cycle 5 (all files of the database directory except *.wal), median over the kept runs of each arm; ESCALATE-by-size when median(A) / median(B) >= 1.25.
  ESCALATE #10709 with numbers when either holds; otherwise the verdict is 'measured, small'. The docs verdicts: a pause is worth recommending when arm B meets either condition; COMPACT INDEX when arm C meets either (C/A upper < 0.95, or median(A)/median(C) >= 1.25).
  WEAK (exit 3, never reportable) when: B or C has < 10 clean pairs on reload_c25_s or a CI wider than 0.10; the A/A control (Z) has < 10 clean pairs or its CI excludes 1.00; a COLLISION; the runs of a family did not all get the same heap;
  an arm has < 3 kept runs for the size figure, the size of A or B after cycle 5 varies by more than 5% between runs (max-min over median), or the A/A size ratio median(Z)/median(A) is outside [0.97, 1.03]."""
import glob, json, os, re, statistics, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); AB = os.path.join(H, "../../tools/ab.py"); NOISE = os.environ.get("SCORE_NOISE") or os.path.expanduser("~/build-scratch/laptop_noise.jsonl")  # SCORE_NOISE=none: tests with synthetic rounds
O = os.path.abspath(sys.argv[1]); D = os.path.join(O, "ab")
WHEELS = ("native", "jvm"); PAIRS = [("B", "6 s pause"), ("C", "COMPACT INDEX"), ("Z", "A/A")]
GATE = "reload_c25_s"; REPORT = ["reload_all_s", "reload_c1_s", "reloadwall_c25_s", "delete_c25_s", "peak_rss_mib"]
CYC = range(0, 6)
runs = {}  # (wl, arm, k) -> (values, meta)
for meta in glob.glob(f"{D}/*.meta"):
    p = os.path.basename(meta)[:-5].split(".")
    if len(p) != 3 or not p[2].isdigit(): continue
    wl, arm, k = p[0], p[1], int(p[2]); f = meta[:-5] + ".txt"
    if not os.path.exists(f): continue
    t = open(f, errors="replace").read()
    if not re.search(r"^CHECK ok " + wl + r"\s*$", t, re.M): continue
    runs[(wl, arm, k)] = ({m.group(1): float(m.group(2)) for m in re.finditer(r"^RESULT (\w+) (\S+) \S+", t, re.M)}, json.load(open(meta)))
weak, raw, res = [], [], {}  # res[(wl, arm, figure)] = (clean pairs, median, lo, hi, collision)
md = ["# ab.py score: churn after bulk deletes (ArcadeData/arcadedb#10709), native and jvm wheels\n"]
for wl in WHEELS:
    heaps = sorted({round(v.get("heap_max_mib", 0)) for (w, _, _), (v, _) in runs.items() if w == wl})
    if len(heaps) > 1 or 0 in heaps: weak.append(f"{wl}: the runs did not all get the same heap (heap_max_mib {heaps})")
    md.append(f"{wl}: maximum heap in every kept run {heaps} MiB; {sum(1 for k in runs if k[0] == wl)} kept runs.")
md += ["", "ab.py --noise, ABBA, round 0 dropped. Ratio compared-arm / A, < 1 = the compared arm is faster (time) or smaller (RSS). gate = feeds the stop rule. Z rows = the A/A control (A again).", "",
       "| wheel | compared arm | figure | gate | clean pairs | median ratio | 95% CI | verdict |", "|---|---|---|---|---|---|---|---|"]
for wl in WHEELS:
    for arm, label in PAIRS:
        for name in [GATE] + REPORT:
            rows = []
            for (w, a, k), (vals, meta) in sorted(runs.items(), key=lambda kv: (kv[0][2], kv[0][1])):
                if w == wl and a in ("A", arm) and name in vals: rows.append({"round": k, "arm": "A" if a == "A" else "B", "value": vals[name], **meta})
            if not rows: continue
            p = f"{D}/fig-{wl}-{arm}vA-{name}.jsonl"; open(p, "w").write("\n".join(json.dumps(r) for r in rows) + "\n")
            out = subprocess.run([sys.executable, AB, p] + ([] if NOISE == "none" else ["--noise", NOISE]), capture_output=True, text=True).stdout
            raw.append(f"== {wl} {arm} vs A ({label}) {name}\n{out}")
            n = int((re.search(r"clean pairs (\d+)", out) or [0, 0])[1]); med = re.search(r"median ratio B vs A ([\d.]+)  95% CI \[([\d.]+), ([\d.]+)\]", out)
            ver = (re.search(r"VERDICT: (.*)", out) or [0, "none"])[1]; coll = "COLLISION:" in out
            res[(wl, arm, name)] = (n, float(med.group(1)) if med else None, float(med.group(2)) if med else None, float(med.group(3)) if med else None, coll)
            md.append(f"| {wl} | {arm} ({label}) | {name} | {'yes' if name == GATE else ''} | {n} | {med.group(1) if med else '-'} | {'[%s, %s]' % (med.group(2), med.group(3)) if med else '-'} | {ver} |")
            if coll and name == GATE: weak.append(f"{wl} {arm} {name}: COLLISION (another timed job overlapped; tools/ab.py)")
def vals(wl, arm, key): return [v[key] for (w, a, _), (v, _) in runs.items() if w == wl and a == arm and key in v]
def med(wl, arm, key):
    v = vals(wl, arm, key); return statistics.median(v) if v else None
md += ["", "## File size per cycle (deterministic; median over the kept runs of each arm, round 0 included; MiB; cycle 0 = after the setup load)", ""]
size_res = {}
for wl in WHEELS:
    md += [f"### {wl}", "", "| arm | runs | " + " | ".join(f"c{c} total" for c in CYC) + " | c5 bucket | c5 bucket pages | c5 spread (max-min)/median | c5 total / A |", "|---|---|" + "---|" * (len(CYC) + 4)]
    mA = med(wl, "A", "bytes_total_c5")
    for arm in "ABCZ":
        n = len(vals(wl, arm, "bytes_total_c5"))
        if not n: continue
        row = [med(wl, arm, f"bytes_total_c{c}") for c in CYC]; b5 = med(wl, arm, "bytes_bucket_c5"); p5 = med(wl, arm, "pages_bucket_c5"); v5 = vals(wl, arm, "bytes_total_c5")
        spread = (max(v5) - min(v5)) / statistics.median(v5); size_res[(wl, arm)] = (n, med(wl, arm, "bytes_total_c5"), b5, spread)
        md.append(f"| {arm} | {n} | " + " | ".join("%.1f" % (x / 1048576) for x in row) + f" | {b5 / 1048576:.1f} | {p5:.0f} | {spread:.3f} | {(row[5] / mA) if mA else float('nan'):.3f} |")
        if arm in "AB" and n < 3: weak.append(f"{wl} {arm}: {n} kept run(s) for the size figure (need 3)")
        if arm in "AB" and spread > 0.05: weak.append(f"{wl} {arm}: size after cycle 5 varies by {spread:.3f} between runs (limit 0.05): not deterministic")
    md.append("")
md += ["## Verdict by the rule (generated)", "",
       "Rule (README.md, written before any timed run): per wheel, ESCALATE #10709 with numbers when median(A)/median(B) of the total size after cycle 5 >= 1.25, or arm B (6 s pause) has >= 10 clean pairs and the 95% CI upper bound of B/A on reload_c25_s < 0.95; otherwise 'measured, small'. "
       "The A/A control must be clean (>= 10 clean pairs, CI contains 1.00; size ratio Z/A within [0.97, 1.03]).", "",
       "| wheel | size A/B (c5 total) | size cond (>= 1.25) | B/A reload c2-5: pairs, CI | time cond (upper < 0.95) | A/A reload: pairs, CI | A/A size Z/A | C/A reload: pairs, CI | size A/C | verdict |", "|---|---|---|---|---|---|---|---|---|---|"]
verdicts = []
for wl in WHEELS:
    g = lambda arm: res.get((wl, arm, GATE)); fmt = lambda r: "%d, %s" % (r[0], "[%.3f, %.3f]" % (r[2], r[3]) if r[2] is not None else "-") if r else "0, -"
    aa, b, c = g("Z"), g("B"), g("C"); sA, sB, sC, sZ = (size_res.get((wl, x)) for x in "ABCZ")
    aa_ok = bool(aa and aa[0] >= 10 and aa[2] is not None and aa[2] <= 1.0 <= aa[3])
    if aa is None or aa[0] < 10: weak.append(f"{wl} A/A control: {aa[0] if aa else 0} clean pairs on {GATE} (need 10)")
    elif not aa_ok: weak.append(f"{wl} A/A control not clean: CI [{aa[2]}, {aa[3]}] excludes 1.00")
    for arm, r in (("B", b), ("C", c)):
        if r is None or r[0] < 10: weak.append(f"{wl} {arm}/A: {r[0] if r else 0} clean pairs on {GATE} (need 10)")
        elif r[3] - r[2] > 0.10: weak.append(f"{wl} {arm}/A: CI wider than 0.10 ([{r[2]}, {r[3]}])")
    sab = (sA[1] / sB[1]) if sA and sB else None; sac = (sA[1] / sC[1]) if sA and sC else None; zr = (sZ[1] / sA[1]) if sA and sZ else None
    if zr is None or not 0.97 <= zr <= 1.03: weak.append(f"{wl} A/A size ratio Z/A = {zr}: outside [0.97, 1.03]")
    s_cond = bool(sab is not None and sab >= 1.25); t_cond = bool(b and b[0] >= 10 and b[3] is not None and b[3] < 0.95)
    c_cond = bool((c and c[0] >= 10 and c[3] is not None and c[3] < 0.95) or (sac is not None and sac >= 1.25))
    esc = s_cond or t_cond
    verdicts.append((wl, esc, s_cond, t_cond, c_cond, sab, b))
    f2 = lambda x: "%.3f" % x if x is not None else "-"
    md.append(f"| {wl} | {f2(sab)} | {'yes' if s_cond else 'no'} | {fmt(b)} | {'yes' if t_cond else 'no'} | {fmt(aa)} | {f2(zr)} | {fmt(c)} | {f2(sac)} | {'**ESCALATE #10709 with numbers**' if esc else 'measured, small'} |")
md.append("")
for wl, esc, s_cond, t_cond, c_cond, sab, b in verdicts:
    why = ", ".join(x for x, f in (("file growth A/B %.3f >= 1.25" % sab if sab else "", s_cond), ("reload B/A CI upper bound < 0.95", t_cond)) if f)
    md.append(f"- {wl}: " + (f"ESCALATE ({why}); docs: recommend a pause of more than 5 s after a bulk delete." if esc else "comment on #10709 'measured, small'; docs: no pause recommendation needed.") + f" COMPACT INDEX {'meets' if c_cond else 'does not meet'} the same bar (C arm). REBUILD TYPE is not measured by this study.")
if not weak: md.append("\nok")
else: md.append("\nWEAK, not reportable: " + "; ".join(weak))
open(f"{O}/ab-score.md", "w").write("\n".join(md) + "\n"); open(f"{O}/ab.txt", "w").write("\n".join(raw)); open(f"{O}/weak.txt", "w").write("".join(w + "\n" for w in weak))
print("\n".join(md)); sys.exit(3 if weak else 0)
