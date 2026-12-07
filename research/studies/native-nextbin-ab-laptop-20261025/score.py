#!/usr/bin/env python3
"""REMOVE WHEN: the native-nextbin-ab-laptop study is finished. score.py OUTDIR: turns OUTDIR/<arm>.<k>.{txt,meta} into per-figure rounds jsonl, runs tools/ab.py --noise on each, writes OUTDIR/ab-score.md (tables and the
verdict by the README rule), OUTDIR/ab.txt (every ab.py output, '== <pair> <figure>' blocks: night_score.sh reads it), OUTDIR/weak.txt (validity failures: empty = reportable) and OUTDIR/wide.txt (B/A intervals still wider than 0.10:
only the stop rule uses it). Exit 3 when weak.txt or wide.txt is not empty (run_ab.sh then tops up 2 rounds until MAXR), else 0.
Pattern of ../native-commitsize-ab-laptop-20261025/score.py. The default arm is always labelled A in ab.py's input, the compared arm B (ab.py: ratio second/first = B/A, < 1 = the compared arm is faster / smaller).
Pairs: B vs A (arm B = the float32 tail on, arm A = ARCADEDB_NATIVE_NEXT_BIN=0), Z vs A (the A/A control: A again).
RULE (README.md, written before any timed run). Merge #521 when (1) BOTH primary figures (wide10k_ms, wide100k_ms) have a B/A 95% CI upper bound < 1.00 and (2) no guard figure (pt_sql_us, pt_cypher_us, hop2_us, agg_ms, smallvec_us)
has a B/A 95% CI lower bound > 1.03. VALID only when every primary and guard figure has >= 10 clean pairs for B/A and for Z/A, no COLLISION appears in any ab.py output, every Z/A CI contains 1.00, and all runs agree on the
digests of the decoded rows. Peak RSS is reported only. WEAK (not reportable, rerun) = any validity failure."""
import glob, json, os, re, statistics, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); AB = os.path.join(H, "../../tools/ab.py"); NOISE = os.environ.get("SCORE_NOISE") or os.path.expanduser("~/build-scratch/laptop_noise.jsonl")  # SCORE_NOISE=none: tests with synthetic rounds only
O = os.path.abspath(sys.argv[1])
PRIMARY = ["wide10k_ms", "wide100k_ms"]; GUARD = ["pt_sql_us", "pt_cypher_us", "hop2_us", "agg_ms", "smallvec_us"]; REPORT = ["peak_rss_mib"]
PAIRS = [("B", "B/A: float32 tail vs text"), ("Z", "Z/A: A/A control")]
runs = {}  # (arm, k) -> (values, meta, digests)
for meta in glob.glob(f"{O}/[ABZ].*.meta"):
    p = os.path.basename(meta)[:-5].split(".")
    if len(p) != 2 or not p[1].isdigit(): continue
    arm, k = p[0], int(p[1]); f = meta[:-5] + ".txt"
    if not os.path.exists(f): continue
    t = open(f, errors="replace").read()
    if not re.search(r"^CHECK ok nn\s*$", t, re.M): continue
    runs[(arm, k)] = ({m.group(1): float(m.group(2)) for m in re.finditer(r"^RESULT (\w+) (\S+) \S+", t, re.M)}, json.load(open(meta)),
                      {m.group(1): m.group(2) for m in re.finditer(r"^INFO digest (\w+) (\w+)", t, re.M)})
weak, wide, raw, res = [], [], [], {}  # res[(arm, figure)] = (clean pairs, median, lo, hi, collision)
md = ["# ab.py score: PR #521 float32 tail for the batches after the first (arcadedb_n_next_bin)\n",
      "One image, arms differ only by ARCADEDB_NATIVE_NEXT_BIN: A = 0 (text path), B = unset (float32 tail), Z = 0 again (A/A control). ab.py --noise, ABBA, round 0 dropped. Ratio compared-arm / A, < 1 means the compared arm is faster (time figures) or smaller (peak RSS).\n",
      "| role | figure | pair | clean pairs | median ratio | 95% CI | verdict |", "|---|---|---|---|---|---|---|"]
for role, figs in (("primary", PRIMARY), ("guard", GUARD), ("reported", REPORT)):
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
for name in PRIMARY + GUARD:
    for arm, label in PAIRS:
        r = res.get((arm, name))
        if r is None or r[0] < 10: weak.append(f"{label} {name}: {r[0] if r else 0} clean pairs (need 10)")
    z = res.get(("Z", name))
    if z and z[0] >= 10 and z[2] is not None and not (z[2] <= 1.0 <= z[3]): weak.append(f"A/A {name}: CI [{z[2]}, {z[3]}] excludes 1.00 (position of the arm or the machine biases the ratio)")
    b = res.get(("B", name))
    if b and b[2] is not None and b[3] - b[2] > 0.10: wide.append(f"B/A {name}: CI wider than 0.10 ([{b[2]}, {b[3]}])")
dig = {}
for (a, k), (_v, _m, d) in runs.items():
    for nm, h in d.items(): dig.setdefault(nm, set()).add(h)
bad = [nm for nm, s in dig.items() if len(s) > 1]
if bad: weak.append("the arms disagree on the decoded rows (digest differs between runs): " + ", ".join(bad))
if not dig and runs: weak.append("no digests found in the runs")
md += ["", "## Decoded-row digests", "", "All runs agree: " + ("yes (" + ", ".join(f"{k} {next(iter(v))}" for k, v in sorted(dig.items())) + ")" if dig and not bad else "NO or none"), ""]
# the rule
md += ["## Verdict by the rule (generated)", "",
       "Rule (README.md, written before any timed run): merge #521 when both primary figures have a B/A 95% CI upper bound < 1.00 and no guard figure has a B/A CI lower bound > 1.03. Valid only with >= 10 clean pairs per figure (B/A and Z/A), no COLLISION, every Z/A CI containing 1.00, equal digests.", "",
       "| role | figure | B/A median | B/A 95% CI | Z/A 95% CI | test | result |", "|---|---|---|---|---|---|---|"]
fails = []
for role, figs in (("primary", PRIMARY), ("guard", GUARD)):
    for name in figs:
        b = res.get(("B", name)); z = res.get(("Z", name))
        if not b or b[2] is None: md.append(f"| {role} | {name} | - | - | - | - | no data |"); fails.append(f"{name}: no data"); continue
        ok = (b[3] < 1.00) if role == "primary" else not (b[2] > 1.03)
        if not ok: fails.append(f"{name} ({'upper ' + str(b[3]) + ' >= 1.00' if role == 'primary' else 'lower ' + str(b[2]) + ' > 1.03'})")
        md.append(f"| {role} | {name} | {b[1]} | [{b[2]}, {b[3]}] | {'[%s, %s]' % (z[2], z[3]) if z and z[2] is not None else '-'} | {'upper < 1.00' if role == 'primary' else 'lower <= 1.03'} | {'pass' if ok else '**FAIL**'} |")
md.append("")
md.append("- " + ("No decision: the study is WEAK (see the result line); rerun, do not read the table above as an answer." if weak else "MERGE #521: both primary figures are faster with confidence and no guard figure regressed by more than 3% with confidence." if not fails else "DO NOT MERGE #521 as it is: " + "; ".join(fails) + "."))
md.append("\n**Result: " + ("WEAK, not reportable, rerun (" + "; ".join(weak) + ")." if weak else "ok (valid: every primary and guard figure has >= 10 clean pairs for B/A and Z/A, no COLLISION, every A/A control contains 1.00, equal digests)" + ("; intervals still wider than 0.10 for " + ", ".join(w.split(':')[0] for w in wide) if wide else "") + ".") + "**")
open(f"{O}/ab-score.md", "w").write("\n".join(md) + "\n"); open(f"{O}/ab.txt", "w").write("\n".join(raw)); open(f"{O}/weak.txt", "w").write("".join(w + "\n" for w in weak)); open(f"{O}/wide.txt", "w").write("".join(w + "\n" for w in wide))
print("\n".join(md)); sys.exit(3 if (weak or wide) else 0)
