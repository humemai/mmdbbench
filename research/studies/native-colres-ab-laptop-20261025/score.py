#!/usr/bin/env python3
"""REMOVE WHEN: the native-colres-ab-laptop study is finished. score.py OUTDIR: turns OUTDIR/<arm>.<k>.{txt,meta} into per-figure rounds jsonl, runs tools/ab.py --noise on each, writes OUTDIR/ab-score.md (tables and the
verdict by the README rule), OUTDIR/ab.txt (every ab.py output, '== <pair> <figure>' blocks: night_score.sh reads it), OUTDIR/weak.txt (validity failures: empty = reportable) and OUTDIR/wide.txt (reasons to run more rounds:
B/A intervals wider than 0.10, a wide figure in the 0.85-0.95 band with fewer than 20 clean pairs; only the stop rule uses it). Exit 0 = done, 3 = weak.txt or wide.txt not empty (run_ab.sh then tops up 2 rounds until MAXR),
4 = the decoded rows differ between runs (STOP: run_ab.sh ends the study, whatever the speed).
Pattern of ../native-nextbin-ab-laptop-20261025/score.py. The default arm is always labelled A in ab.py's input, the compared arm B (ab.py: ratio second/first = B/A, < 1 = the compared arm is faster / smaller).
Pairs: B vs A (arm B = columnar frames, the default; arm A = ARCADEDB_NATIVE_COLRES=0), Z vs A (the A/A control: A again).
RULE: the section 'Rule for the later timed A/B' of ../native-columnar-results-20261025/README.md, copied verbatim into README.md of this folder before any run. Implemented here as (README.md, 'Reading of the rule'):
  WIDE  (wide10k_proj_ms, wide10k_star_ms, wide100k_proj_ms): each passes with median B/A <= 0.85 AND CI upper < 1.0; columns become the DEFAULT when all three pass, the digests are equal and peak_rss_mib (wide100k_proj) has a
        median B/A <= 1.10. A median in (0.85, 0.95] on any of them is rerun with 20 clean pairs (stop rule); still not all passing -> OPT-IN (the path stays, COLRES default off).
  POINT (pt_sql_rec_us, pt_sql_scalar_us, pt_cypher_us; default minimum of 16 rows = JSON text in the reused buffer): the buffer reuse SHIPS when each has CI upper <= 1.02 (amendment 1: the median <= 1.00 test was dropped before any run); else REVERT to call_bin below the minimum.
  GUARD (hop2_us, agg_ms): CI upper <= 1.03.
  VALID only when every timed figure has >= 10 clean pairs for B/A and for Z/A, no COLLISION appears in any ab.py output, every Z/A CI contains 1.00, peak_rss_mib has >= 10 clean B/A pairs, and the runs agree on the digests.
  WEAK (not reportable, rerun) = any validity failure. The digests differing between runs is a STOP, not a rerun."""
import glob, json, os, re, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); AB = os.path.join(H, "../../tools/ab.py"); NOISE = os.environ.get("SCORE_NOISE") or os.path.expanduser("~/build-scratch/laptop_noise.jsonl")  # SCORE_NOISE=none: tests with synthetic rounds only
FINAL = os.environ.get("SCORE_FINAL") == "1"   # run_ab.sh sets it at the round cap: a wide figure still in the grey band with fewer than 20 clean pairs then makes the study weak
O = os.path.abspath(sys.argv[1])
WIDE = ["wide10k_proj_ms", "wide10k_star_ms", "wide100k_proj_ms"]; POINT = ["pt_sql_rec_us", "pt_sql_scalar_us", "pt_cypher_us"]; GUARD = ["hop2_us", "agg_ms"]; RSS = ["peak_rss_mib"]
TIMED = WIDE + POINT + GUARD
PAIRS = [("B", "B/A: columnar frames (default) vs JSON text"), ("Z", "Z/A: A/A control")]
runs = {}  # (arm, k) -> (values, meta, digests)
for meta in glob.glob(f"{O}/[ABZ].*.meta"):
    p = os.path.basename(meta)[:-5].split(".")
    if len(p) != 2 or not p[1].isdigit(): continue
    arm, k = p[0], int(p[1]); f = meta[:-5] + ".txt"
    if not os.path.exists(f): continue
    t = open(f, errors="replace").read()
    if not re.search(r"^CHECK ok cr\s*$", t, re.M): continue
    runs[(arm, k)] = ({m.group(1): float(m.group(2)) for m in re.finditer(r"^RESULT (\w+) (\S+) \S+", t, re.M)}, json.load(open(meta)),
                      {m.group(1): m.group(2) for m in re.finditer(r"^INFO digest (\w+) (\w+)", t, re.M)})
weak, wide, raw, res = [], [], [], {}  # res[(arm, figure)] = (clean pairs, median, lo, hi, collision)
md = ["# ab.py score: PR #526 native columnar result frames (arcadedb_n_exec_col / arcadedb_n_next_col)\n",
      "One image, arms differ only by ARCADEDB_NATIVE_COLRES: A = 0 (JSON text with #521's float32 tail), B = unset (frames, minimum 16 rows), Z = 0 again (A/A control). ab.py --noise, ABBA, round 0 dropped. Ratio compared-arm / A, < 1 means the compared arm is faster (time figures) or smaller (peak RSS).\n",
      "| role | figure | pair | clean pairs | median ratio | 95% CI | verdict |", "|---|---|---|---|---|---|---|"]
for role, figs in (("wide", WIDE), ("point", POINT), ("guard", GUARD), ("reported", RSS)):
    for name in figs:
        for arm, label in PAIRS:
            rows = []
            for (a, k), (vals, meta, _d) in sorted(runs.items(), key=lambda kv: (kv[0][1], kv[0][0])):
                if a in ("A", arm) and name in vals: rows.append({"round": k, "arm": "A" if a == "A" else "B", "value": vals[name], **meta})
            if not rows: continue
            p = f"{O}/fig-{arm}vA-{name}.jsonl"; open(p, "w").write("\n".join(json.dumps(r) for r in rows) + "\n")
            out = subprocess.run([sys.executable, AB, p] + ([] if NOISE == "none" else ["--noise", NOISE]), capture_output=True, text=True).stdout
            raw.append(f"== {arm} vs A {name} ({role})\n{out}")
            n = int((re.search(r"clean pairs (\d+)", out) or [0, 0])[1]); med = re.search(r"median ratio B vs A ([\d.]+)  95% CI \[([\d.]+), ([\d.]+)\]", out)
            ver = (re.search(r"VERDICT: (.*)", out) or [0, "none"])[1]; coll = "COLLISION:" in out
            res[(arm, name)] = (n, float(med.group(1)) if med else None, float(med.group(2)) if med else None, float(med.group(3)) if med else None, coll)
            md.append(f"| {role} | {name} | {label} | {n} | {med.group(1) if med else '-'} | {'[%s, %s]' % (med.group(2), med.group(3)) if med else '-'} | {ver} |")
            if coll and role != "reported": weak.append(f"{arm} vs A {name}: COLLISION (another timed job overlapped; tools/ab.py)")
# validity
for name in TIMED:
    for arm, label in PAIRS:
        r = res.get((arm, name))
        if r is None or r[0] < 10: weak.append(f"{label} {name}: {r[0] if r else 0} clean pairs (need 10)")
    z = res.get(("Z", name))
    if z and z[0] >= 10 and z[2] is not None and not (z[2] <= 1.0 <= z[3]): weak.append(f"A/A {name}: CI [{z[2]}, {z[3]}] excludes 1.00 (position of the arm or the machine biases the ratio)")
    b = res.get(("B", name))
    if b and b[2] is not None and b[3] - b[2] > 0.10: wide.append(f"B/A {name}: CI wider than 0.10 ([{b[2]}, {b[3]}])")
rb = res.get(("B", "peak_rss_mib"))
if rb is None or rb[0] < 10: weak.append(f"B/A peak_rss_mib: {rb[0] if rb else 0} clean pairs (need 10)")
dig = {}
for (a, k), (_v, _m, d) in runs.items():
    for nm, h in d.items(): dig.setdefault(nm, set()).add(h)
bad = [nm for nm, s in dig.items() if len(s) > 1]
if not dig and runs: weak.append("no digests found in the runs")
md += ["", "## Decoded-row digests", "", "All runs agree: " + ("yes (" + ", ".join(f"{k} {next(iter(v))}" for k, v in sorted(dig.items())) + ")" if dig and not bad else "NO or none"), ""]
# the rule
g = lambda n: res.get(("B", n))
wide_fail, grey = [], []
for n in WIDE:
    b = g(n)
    if not b or b[2] is None: wide_fail.append(f"{n}: no data"); continue
    if not (b[1] <= 0.85 and b[3] < 1.0): wide_fail.append(f"{n} (median {b[1]}, upper {b[3]}; needs <= 0.85 and < 1.0)")
    if 0.85 < b[1] <= 0.95 and b[0] < 20: grey.append(f"{n}: median {b[1]} in the 0.85-0.95 band with {b[0]} clean pairs (rerun with 20)")
rss = g("peak_rss_mib"); rss_ok = bool(rss and rss[1] is not None and rss[1] <= 1.10)
pt_fail = [f"{n} (median {g(n)[1]}, upper {g(n)[3]}; needs CI upper <= 1.02)" for n in POINT if not g(n) or g(n)[3] is None or not (g(n)[3] <= 1.02)]  # amendment 1 (2026-10-25, before any run): non-inferiority = CI upper only
gd_fail = [f"{n} (upper {g(n)[3]} > 1.03)" for n in GUARD if g(n) and g(n)[3] is not None and g(n)[3] > 1.03] + [f"{n}: no data" for n in GUARD if not g(n) or g(n)[3] is None]
wide += grey
if grey and FINAL: weak += ["at the round cap: " + x for x in grey]
md += ["## Verdict by the rule (generated)", "",
       "Rule (README.md, copied from the design note before any run): wide SELECTs: median B/A <= 0.85 and CI upper < 1.0 on wide10k_proj, wide10k_star and wide100k_proj, equal digests, peak RSS (wide100k_proj) <= +10% -> columns become the default (0.85-0.95: rerun with 20 pairs; still above 0.85: opt-in); point lookups at the default: CI upper <= 1.02 (amendment 1), else the buffer reuse is reverted to call_bin below the minimum; guards hop2 / agg: CI upper <= 1.03. Valid only with >= 10 clean pairs per figure (B/A and Z/A), no COLLISION, every Z/A CI containing 1.00, equal digests.", "",
       "| role | figure | B/A median | B/A 95% CI | Z/A 95% CI | test | result |", "|---|---|---|---|---|---|---|"]
for role, figs, test, okf in (("wide", WIDE, "median <= 0.85, upper < 1.0", lambda b: b[1] <= 0.85 and b[3] < 1.0), ("point", POINT, "upper <= 1.02", lambda b: b[3] <= 1.02),
                              ("guard", GUARD, "upper <= 1.03", lambda b: b[3] <= 1.03), ("reported", RSS, "median <= 1.10 (peak RSS, wide100k_proj)", lambda b: b[1] <= 1.10)):
    for name in figs:
        b = g(name); z = res.get(("Z", name))
        if not b or b[2] is None: md.append(f"| {role} | {name} | - | - | - | {test} | no data |"); continue
        md.append(f"| {role} | {name} | {b[1]} | [{b[2]}, {b[3]}] | {'[%s, %s]' % (z[2], z[3]) if z and z[2] is not None else '-'} | {test} | {'pass' if okf(b) else '**FAIL**'} |")
wide_state = "DEFAULT" if not wide_fail and rss_ok else ("RERUN20" if grey and wide_fail else "OPT-IN")
md.append("")
if bad:
    md.append("- **STOP: the decoded rows differ between runs (" + ", ".join(bad) + "). Any digest mismatch stops the study, whatever the speed.**")
elif weak:
    md.append("- No decision: the study is WEAK (see the result line); rerun, do not read the table above as an answer.")
elif wide_state == "RERUN20":
    md.append("- No decision yet: " + "; ".join(grey) + ". Rerun with 20 clean pairs (the stop rule tops up).")
else:
    wide_line = ("WIDE: columns become the DEFAULT (all three wide figures <= 0.85 with upper < 1.0, peak RSS median " + str(rss[1] if rss else '-') + " <= 1.10, digests equal)." if wide_state == "DEFAULT" else
                 "WIDE: OPT-IN only (COLRES default off): " + ("; ".join(wide_fail) if wide_fail else "") + ("" if rss_ok else ("; " if wide_fail else "") + "peak RSS median " + str(rss[1] if rss else '-') + " > 1.10") + ".")
    pt_line = "POINT: the reply-buffer reuse SHIPS (all three point lookups CI upper <= 1.02)." if not pt_fail else "POINT: REVERT the reply buffer to call_bin for batches below the minimum: " + "; ".join(pt_fail) + "."
    gd_line = "GUARDS: ok (hop2, agg upper <= 1.03)." if not gd_fail else "GUARDS: FAIL, do not ship as it is: " + "; ".join(gd_fail) + "."
    md += ["- " + wide_line, "- " + pt_line, "- " + gd_line]
    md.append("- " + ("DO NOT SHIP #526 as it is (guard regression)." if gd_fail else "SHIP #526 with columns as the default" + ("" if not pt_fail else ", with the reply-buffer reuse reverted below the minimum") + "." if wide_state == "DEFAULT" else
                      "SHIP #526 as opt-in (default COLRES off)" + ("" if not pt_fail else ", with the reply-buffer reuse reverted below the minimum") + "."))
md.append("\n**Result: " + ("STOP, digests differ." if bad else "WEAK, not reportable, rerun (" + "; ".join(weak) + ")." if weak else "ok (valid: every timed figure has >= 10 clean pairs for B/A and Z/A, no COLLISION, every A/A control contains 1.00, equal digests)" + ("; no decision yet: rerun with 20 pairs" if wide_state == "RERUN20" else "") + ("; intervals still wider than 0.10 for " + ", ".join(w.split(':')[0] for w in wide if "wider" in w) if any("wider" in w for w in wide) else "") + ".") + "**")
open(f"{O}/ab-score.md", "w").write("\n".join(md) + "\n"); open(f"{O}/ab.txt", "w").write("\n".join(raw)); open(f"{O}/weak.txt", "w").write("".join(w + "\n" for w in weak)); open(f"{O}/wide.txt", "w").write("".join(w + "\n" for w in wide))
print("\n".join(md)); sys.exit(4 if bad else 3 if (weak or wide) else 0)
