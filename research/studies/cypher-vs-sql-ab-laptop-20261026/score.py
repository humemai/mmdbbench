#!/usr/bin/env python3
"""REMOVE WHEN: the cypher-vs-sql-ab-laptop study is finished. score.py OUTDIR: turns OUTDIR/ab/<wheel>.<arm>.<k>.{txt,meta} into per-figure rounds jsonl, runs tools/ab.py --noise on each, writes OUTDIR/ab-score.md (tables and verdicts by the
README rule), OUTDIR/ab.txt (every ab.py output, '== <wheel> <shape> <figure> <pair>' blocks: night_score.sh reads it), OUTDIR/findings.txt (result mismatches and statement errors: findings, never hidden) and OUTDIR/weak.txt (one line per weakness;
empty = not weak). Exit 3 when weak, 0 otherwise. Wheels (jvm, native) are scored separately; the ratio is never taken across wheels.
Arms (inside one wheel): A = SQL forms (ab.py's reference "A"), B = openCypher forms (ab.py's compared "B"), Z = SQL again (A/A control: Z is "B"). "median ratio B vs A" = Cypher / SQL per shape; < 1 means Cypher is faster.
RULE (README.md, written before any timed run). Figure per shape: `<shape>_ms` = mean ms per query over the timed count after warm-up (gating); `<shape>_p50_ms` is reported. Verdict: "no difference" when the 95% CI of the median per-round ratio contains
1.00 or lies inside 0.97..1.03; otherwise "SQL faster" (CI lower end > 1.00) or "Cypher faster" (CI upper end < 1.00). A gating figure is complete when it has >= 10 clean pairs (ab.py: round 0, noise, THROTTLE, TEMP, COLLISION drops), its CI is no
wider than 0.10 or no wider than 0.10 x the median ratio (far from 1 the relative width decides), its A/A (Z vs A) has >= 10 clean pairs and a CI that contains 1.00 or lies inside 0.97..1.03, and no COLLISION. Otherwise WEAK (weak.txt, not reportable).
A shape whose Cypher form raised in every Cypher run is 'form failed' (a finding, not weak). Outlier: Cypher slower with the CI lower end >= 1.50 (candidate upstream perf issue). All JVM runs must report the same maximum heap."""
import glob, json, os, re, statistics, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); AB = os.path.join(H, "../../tools/ab.py"); NOISE = os.environ.get("SCORE_NOISE") or os.path.expanduser("~/build-scratch/laptop_noise.jsonl")  # SCORE_NOISE=none: no noise log
O = os.path.abspath(sys.argv[1]); D = os.path.join(O, "ab")
WHEELS = ("jvm", "native"); READS = ("point", "hop1", "hop2", "varlen", "shortest", "scan", "groupby"); WRITES = ("create1", "upsert", "update", "batch"); SHAPES = READS + WRITES
LABEL = {"point": "point lookup by indexed key", "hop1": "1-hop neighbours", "hop2": "2-hop neighbours (distinct)", "varlen": "variable-length [*1..3] count", "shortest": "shortest path (3-4 hops)", "scan": "filter + ORDER BY + LIMIT 10 (1M docs)",
         "groupby": "GROUP BY over 1M docs", "create1": "single-vertex create", "upsert": "upsert (UPDATE..UPSERT vs MERGE)", "update": "small update", "batch": "batched create from a parameter list"}
runs, texts = {}, {}  # (wheel, arm, k) -> (values, meta); texts for findings
for meta in glob.glob(f"{D}/*.meta"):
    p = os.path.basename(meta)[:-5].split(".")
    if len(p) != 3 or not p[2].isdigit() or p[0] not in WHEELS: continue
    wl, arm, k = p[0], p[1], int(p[2]); f = meta[:-5] + ".txt"
    if not os.path.exists(f): continue
    t = open(f, errors="replace").read(); texts[(wl, arm, k)] = t
    if not re.search(r"^CHECK ok " + wl + r"\s*$", t, re.M): continue
    runs[(wl, arm, k)] = ({m.group(1): float(m.group(2)) for m in re.finditer(r"^RESULT (\w+) (\S+) \S+", t, re.M)}, json.load(open(meta)))
weak, raw, findings, res = [], [], [], {}
def run_ab(rows, tag):
    p = f"{D}/fig-{tag}.jsonl"; open(p, "w").write("\n".join(json.dumps(r) for r in rows) + "\n")
    out = subprocess.run([sys.executable, AB, p] + ([] if NOISE == "none" else ["--noise", NOISE]), capture_output=True, text=True).stdout
    n = int((re.search(r"clean pairs (\d+)", out) or [0, 0])[1]); m = re.search(r"median ratio B vs A ([\d.]+)  95% CI \[([\d.]+), ([\d.]+)\]", out)
    return out, n, (float(m.group(1)), float(m.group(2)), float(m.group(3))) if m else None, "COLLISION:" in out
def band(ci): return ci is not None and (ci[1] <= 1.0 <= ci[2] or (ci[1] >= 0.97 and ci[2] <= 1.03))
def verdict(n, ci):
    if n < 10 or ci is None: return "too few clean pairs"
    if band(ci): return "no difference"
    return "Cypher faster" if ci[2] < 1.0 else "SQL faster"
def med(wl, arm, name):
    v = [runs[(wl, arm, k)][0][name] for (w, a, k) in runs if w == wl and a == arm and k > 0 and name in runs[(wl, arm, k)][0]]
    return statistics.median(v) if v else None
def pct(x): return f"{(x - 1) * 100:+.0f}%"
def rows_for(wl, name, arms):
    return [{"round": k, "arm": "A" if a == arms[0] else "B", "value": v[name], **m} for (w, a, k), (v, m) in sorted(runs.items(), key=lambda kv: (kv[0][2], kv[0][1])) if w == wl and a in arms and name in v]
# findings: statement errors, truth mismatches, arms that disagree
seenf = {}
for (wl, arm, k), t in sorted(texts.items()):
    for m in re.finditer(r"^FINDING (\w+) (\w+) (error|mismatch) (.*)$", t, re.M):
        key = (wl, m.group(1), m.group(2), m.group(3))
        if key not in seenf: seenf[key] = [0, m.group(4)[:240], arm, k]
        seenf[key][0] += 1
for (wl, sh, lang, kind), (c, msg, arm, k) in sorted(seenf.items()): findings.append(f"{wl} {sh} {lang} {kind} x{c} (first: arm {arm} round {k}): {msg}")
bform = {}  # (wl, sh): True when every kept Cypher run of the wheel has the shape's error
for wl in WHEELS:
    bk = [k for (w, a, k) in runs if w == wl and a == "B"]
    for sh in SHAPES: bform[(wl, sh)] = bool(bk) and all(f"{sh}_ms" not in runs[(wl, "B", k)][0] for k in bk)
disagree = {}
for wl in WHEELS:
    for sh in SHAPES:
        for k in sorted({k for (w, a, k) in runs if w == wl}):
            got = {a: (v.get(f"chk_{sh}_rows"), v.get(f"chk_{sh}_sum")) for (w, a, kk), (v, m) in runs.items() if w == wl and kk == k and f"chk_{sh}_rows" in v}
            if len(set(got.values())) > 1: disagree.setdefault((wl, sh), []).append(f"round {k}: " + ", ".join(f"{a}={g}" for a, g in sorted(got.items())))
            for (w, a, kk), (v, m) in runs.items():
                if w == wl and kk == k and v.get(f"chk_{sh}_truth", 1) == 0: disagree.setdefault((wl, sh, "truth"), []).append(f"round {k} arm {a}")
for key, lst in sorted(disagree.items(), key=lambda kv: str(kv[0])):
    findings.append(f"{key[0]} {key[1]} {'differs from the Python reference' if len(key) == 3 else 'arms return different rows/checksums'} in {len(lst)} run(s); first: {lst[0]}")
jh = sorted({round(v.get("jvm_heap_max_mib", 0)) for (w, a, k), (v, _) in runs.items() if w == "jvm"})
if len(jh) > 1 or 0 in jh: weak.append(f"the JVM runs did not all get the same maximum heap (jvm_heap_max_mib {jh}): the bindings' default follows the RAM the JVM sees")
md = ["# ab.py score: SQL vs openCypher through the Python API, per shape and wheel (arcadedb 26.11.1, native and jvm bindings 2f28a328be, engine a3a5d12457)\n",
      f"JVM max heap in every kept JVM run: {jh} MiB (bindings default 50% of RAM); native: explicit 50% of MemTotal (env.sh). Graph 100k vertices / mean out-degree 5, 1M documents; arms: A = SQL, B = openCypher, Z = SQL again (A/A).\n",
      "ab.py --noise, ABBA, round 0 dropped. **Ratio = Cypher / SQL of the mean ms per query; < 1 means Cypher is faster, > 1 means SQL is faster.** All shapes gate. A/A = Z vs A. The two wheels are scored separately.\n"]
for wl in WHEELS:
    md += [f"## {wl} wheel\n", "| shape | clean pairs | Cypher / SQL | 95% CI | verdict | A/A pairs | A/A ratio [CI] | status | p50 ratio (reported) |", "|---|---|---|---|---|---|---|---|---|"]
    for sh in SHAPES:
        name = f"{sh}_ms"; rows_m = rows_for(wl, name, ("A", "B"))
        if bform[(wl, sh)]:
            res[(wl, sh)] = (0, None, "form failed", "form failed"); md.append(f"| {sh} | - | - | - | Cypher form failed (see findings) | - | - | form failed | - |"); continue
        if not any(r["arm"] == "B" for r in rows_m) or not any(r["arm"] == "A" for r in rows_m): weak.append(f"{wl} {sh}: no data"); md.append(f"| {sh} | 0 | - | - | no data | - | - | WEAK | - |"); res[(wl, sh)] = (0, None, "no data", "WEAK"); continue
        out, n, ci, coll = run_ab(rows_m, f"{wl}-{sh}-main"); raw.append(f"== {wl} {sh} {name} Cypher-vs-SQL\n{out}")
        oc, nc, cc, collc = run_ab(rows_for(wl, name, ("A", "Z")), f"{wl}-{sh}-aa"); raw.append(f"== {wl} {sh} {name} A/A\n{oc}")
        vd = verdict(n, ci); why = []
        if n < 10: why.append(f"{n} clean pairs")
        elif ci and not (ci[2] - ci[1] <= 0.10 or ci[2] - ci[1] <= 0.10 * ci[0]): why.append(f"CI width {ci[2] - ci[1]:.3f}")
        if nc < 10: why.append(f"A/A {nc} clean pairs")
        elif not band(cc): why.append(f"A/A not clean {cc[1:]}")
        if coll or collc: why.append("COLLISION")
        if why: weak.append(f"{wl} {sh}: " + ", ".join(why))
        if (wl, sh) in [(k[0], k[1]) for k in disagree if len(k) == 2 or True]: vd += " (results differ: see findings)"
        status = "WEAK" if why else "ok"; res[(wl, sh)] = (n, ci, vd, status)
        o5, n5, ci5, _ = run_ab(rows_for(wl, f"{sh}_p50_ms", ("A", "B")), f"{wl}-{sh}-p50"); raw.append(f"== {wl} {sh} {sh}_p50_ms Cypher-vs-SQL (reported)\n{o5}")
        md.append(f"| {sh} | {n} | {'%.3f' % ci[0] if ci else '-'} | {'[%.3f, %.3f]' % (ci[1], ci[2]) if ci else '-'} | {vd} | {nc} | {'%.3f [%.3f, %.3f]' % cc if cc else '-'} | {status} | {'%.3f [%.3f, %.3f]' % ci5 if ci5 else '-'} |")
    md.append("")
fmt = lambda x: "-" if x is None else f"{x:.4g}"
md += ["## Mean ms per query by arm (median over rounds >= 1, runs with CHECK ok)", "", "| shape | jvm SQL (A) | jvm Cypher (B) | jvm SQL again (Z) | native SQL (A) | native Cypher (B) | native SQL again (Z) |", "|---|---|---|---|---|---|---|"]
for sh in SHAPES: md.append(f"| {sh} | " + " | ".join(fmt(med(wl, a, f'{sh}_ms')) for wl in WHEELS for a in ("A", "B", "Z")) + " |")
md += ["", "## Language recommendation per shape (generated from the rows above; only status ok counts, WEAK rows are not reportable)", "", "| shape | jvm wheel | native wheel | outlier (Cypher / SQL CI lower end >= 1.50) |", "|---|---|---|---|"]
def rec(wl, sh):
    n, ci, vd, st = res.get((wl, sh), (0, None, "no data", "WEAK"))
    if st == "form failed": return "Cypher form failed: use SQL"
    if st != "ok" or ci is None: return "not reportable (WEAK)"
    if vd.startswith("no difference"): return "either (no difference, ratio %.3f [%.3f, %.3f])" % ci
    if vd.startswith("SQL faster"): return "SQL (Cypher %s [%s, %s])" % (pct(ci[0]), pct(ci[1]), pct(ci[2]))
    return "Cypher (SQL %s [%s, %s])" % (pct(1 / ci[0]), pct(1 / ci[2]), pct(1 / ci[1]))
outl = []
for sh in SHAPES:
    o = [wl for wl in WHEELS if res.get((wl, sh), (0, None, "", ""))[3] == "ok" and res[(wl, sh)][1] and res[(wl, sh)][1][1] >= 1.5]
    if o: outl.append(f"{sh} ({', '.join(o)})")
    md.append(f"| {sh}: {LABEL[sh]} | {rec('jvm', sh)} | {rec('native', sh)} | {', '.join(o) if o else '-'} |")
md += ["", "Outliers worth an upstream perf issue (ArcadeDB engine perf has priority): " + ("; ".join(outl) if outl else "none by the rule") + ".", "", "## Findings (result mismatches and statement errors; also in findings.txt)", ""] + ([f"- {f}" for f in findings] or ["- none"])
md.append("\n**Result: " + ("WEAK, not reportable (" + "; ".join(weak) + ")." if weak else "ok (every gating figure has >= 10 clean pairs, a decided or narrow CI and a clean A/A, no COLLISION, one JVM heap).") + "**")
open(f"{O}/ab-score.md", "w").write("\n".join(md) + "\n"); open(f"{O}/ab.txt", "w").write("\n".join(raw)); open(f"{O}/weak.txt", "w").write("".join(w + "\n" for w in weak)); open(f"{O}/findings.txt", "w").write("".join(f + "\n" for f in findings))
print("\n".join(md)); sys.exit(3 if weak else 0)
