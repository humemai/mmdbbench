#!/usr/bin/env python3
"""REMOVE WHEN: the jvm-aot-default-ab-laptop study is finished. score.py OUTDIR: turns OUTDIR/ab/<arm>.<k>.{txt,meta} into per-figure rounds jsonl (a round's figure = the MEDIAN of that arm's processes: COLD_N cold or STEADY_N steady),
runs tools/ab.py --noise on each pair, writes OUTDIR/ab-score.md (tables + the verdict by the README rule), OUTDIR/ab.txt ('== <pair> <figure>' blocks, night_score.sh reads it) and OUTDIR/weak.txt (empty = not weak). Exit 3 = weak (top-up rounds), 0 = reportable.
Arms: A = ARCADEDB_AOT unset (the default), B = ARCADEDB_AOT=1 + trained cache, Z = A again. ab.py gets A and the compared arm labelled B: ratio B/A < 1 = the compared arm is faster / smaller.
RULE (README.md, written before any timed run). SHIP default-on iff ALL: cold_total_ms B/A 95% CI upper end < 0.85; insert_300k_ms, lookups_ms, cypher_2hop_ms upper end <= 1.03; peak_rss_mib upper end <= 1.10; A/A clean (Z/A CI contains 1.00 for
every gated figure, >= 10 clean pairs); no COLLISION. Cold passes but a steady/RSS figure fails: KEEP OPT-IN. Cold fails: DO NOT SHIP. WEAK (exit 3) when a gated figure has < 10 clean pairs or is not resolved (CI wider than 0.10 AND the
bar inside the CI), an A/A figure has < 10 pairs or a CI excluding 1.00, or a COLLISION: INCONCLUSIVE, rerun, never report."""
import glob, json, os, re, statistics, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); AB = os.path.join(H, "../../tools/ab.py"); NOISE = os.environ.get("SCORE_NOISE") or os.path.expanduser("~/build-scratch/laptop_noise.jsonl")  # SCORE_NOISE=none: tests with synthetic rounds
O = os.path.abspath(sys.argv[1]); D = os.path.join(O, "ab")
COLD_N = int(os.environ.get("COLD_N", 5)); STEADY_N = int(os.environ.get("STEADY_N", 1))
GATED = [("cold_total_ms", "<", 0.85), ("insert_300k_ms", "<=", 1.03), ("lookups_ms", "<=", 1.03), ("cypher_2hop_ms", "<=", 1.03), ("peak_rss_mib", "<=", 1.10)]
REPORTED = ["first_cypher_ms", "first_sql_ms", "cold_open_ms", "cold_jvm_ms", "cold_import_ms", "cypher_2hop_warmup_ms", "cold_peak_rss_mib"]
runs = {}  # (arm, k) -> (figures, meta)
bad_expect = 0
for meta in glob.glob(f"{D}/*.meta"):
    p = os.path.basename(meta)[:-5].split(".")
    if len(p) != 2 or not p[1].isdigit(): continue
    arm, k = p[0], int(p[1]); f = meta[:-5] + ".txt"
    if not os.path.exists(f): continue
    t = open(f, errors="replace").read(); bad_expect += t.count("aot_expectation_failed")
    if len(re.findall(r"^CHECK ok cold\s*$", t, re.M)) != COLD_N or len(re.findall(r"^CHECK ok steady\s*$", t, re.M)) != STEADY_N: continue
    vals = {}
    for m in re.finditer(r"^RESULT (\w+) (\S+) \S+", t, re.M): vals.setdefault(m.group(1), []).append(float(m.group(2)))
    runs[(arm, k)] = ({n: statistics.median(v) for n, v in vals.items()}, json.load(open(meta)))
res, raw = {}, []  # res[(arm, figure)] = (pairs, median, lo, hi, collision)
def pair(arm, name, label):
    rows = [{"round": k, "arm": "A" if a == "A" else "B", "value": v[name], **meta} for (a, k), (v, meta) in sorted(runs.items(), key=lambda kv: (kv[0][1], kv[0][0])) if a in ("A", arm) and name in v]
    if not rows: return
    p = f"{D}/fig-{arm}vA-{name}.jsonl"; open(p, "w").write("\n".join(json.dumps(r) for r in rows) + "\n")
    out = subprocess.run([sys.executable, AB, p] + ([] if NOISE == "none" else ["--noise", NOISE]), capture_output=True, text=True).stdout
    raw.append(f"== {label} {name}\n{out}")
    n = int((re.search(r"clean pairs (\d+)", out) or [0, 0])[1]); med = re.search(r"median ratio B vs A ([\d.]+)  95% CI \[([\d.]+), ([\d.]+)\]", out)
    res[(arm, name)] = (n, float(med.group(1)) if med else None, float(med.group(2)) if med else None, float(med.group(3)) if med else None, "COLLISION:" in out, (re.search(r"VERDICT: (.*)", out) or [0, "none"])[1])
md = ["# ab.py score: JDK 25 AOT cache default on the JVM wheel (main wheel)\n",
      "ab.py --noise, ABBA, round 0 dropped. Ratio B/A, B = ARCADEDB_AOT=1 with the trained cache, A = ARCADEDB_AOT unset (the shipped default); < 1 means B is faster (time) or smaller (RSS). Z = A again: the A/A control. "
      f"A round's figure is the median of its {COLD_N} cold processes (cold_*, first_*) or of its {STEADY_N} steady process(es). gate = part of the README rule.\n",
      "| figure | gate (B/A upper end) | pair | clean pairs | median ratio | 95% CI | verdict |", "|---|---|---|---|---|---|---|"]
for name, op, bar in GATED + [(n, "", None) for n in REPORTED]:
    for arm, label in (("B", "B vs A (cache on)"), ("Z", "Z vs A (A/A)")):
        if arm == "Z" and bar is None: continue
        pair(arm, name, label)
        r = res.get((arm, name))
        if r: md.append(f"| {name} | {(op + ' ' + str(bar)) if bar else 'reported'} | {arm} | {r[0]} | {'%.3f' % r[1] if r[1] is not None else '-'} | {'[%.3f, %.3f]' % (r[2], r[3]) if r[2] is not None else '-'} | {r[5]} |")
weak = []; fails = []
cold_ok = None; steady_ok = True
for name, op, bar in GATED:
    b = res.get(("B", name)); z = res.get(("Z", name))
    if z is None or z[0] < 10: weak.append(f"A/A {name}: {z[0] if z else 0} clean pairs (need 10)")
    elif z[2] is None or not (z[2] <= 1.0 <= z[3]): weak.append(f"A/A {name} not clean: Z/A CI [{z[2]}, {z[3]}] excludes 1.00 (arm positions or the machine bias the ratio)")
    if z and z[4] or b and b[4]: weak.append(f"{name}: COLLISION (another timed job overlapped; tools/ab.py)")
    if b is None or b[0] < 10: weak.append(f"B vs A {name}: {b[0] if b else 0} clean pairs (need 10)"); steady_ok = False if name != "cold_total_ms" else steady_ok; continue
    lo, hi = b[2], b[3]; passed = hi < bar if op == "<" else hi <= bar; failed_sure = lo >= bar if op == "<" else lo > bar
    if not (passed or failed_sure or hi - lo <= 0.10): weak.append(f"B vs A {name}: not resolved (CI [{lo}, {hi}] wider than 0.10 and the bar {bar} inside)")
    if name == "cold_total_ms": cold_ok = passed
    elif not passed: steady_ok = False; fails.append(f"{name} upper end {hi} > {bar}")
md += ["", "## Verdict by the rule (generated)", "",
       "Rule (README.md, written before any timed run): SHIP default-on iff cold_total_ms B/A upper end < 0.85 AND insert_300k_ms, lookups_ms, cypher_2hop_ms upper ends <= 1.03 AND peak_rss_mib upper end <= 1.10 AND the A/A control is clean AND no COLLISION. "
       "Cold passes but a steady or RSS figure fails: KEEP OPT-IN (document when to enable it). Cold fails: DO NOT SHIP (default stays off). Weak: INCONCLUSIVE, rerun, never report.", ""]
if weak: verdict = "INCONCLUSIVE (weak): rerun with another OUT, never report"
elif cold_ok and steady_ok: verdict = "SHIP: turn the AOT cache on by default"
elif cold_ok: verdict = "KEEP OPT-IN: document when to enable it (" + "; ".join(fails) + ")"
else: verdict = "DO NOT SHIP: the cold start gain is below the bar (upper end of cold_total_ms B/A >= 0.85); the default stays off"
cr = os.path.join(O, "arms.txt")
info = ["", "## One-time and size figures (informational, from the cache creation of this OUT directory)", ""] + (["    " + l for l in open(cr).read().split("--- cache creation (one-time, informational)\n")[-1].split("\n") if l and not l.startswith(("total", "-rw", "/home"))][:12] if os.path.exists(cr) else ["(arms.txt missing)"])
def ci(n):
    r = res.get(("B", n))
    return "[%.3f, %.3f]" % (r[2], r[3]) if r and r[2] is not None else "-"
gated_txt = "; ".join(f"{n} {ci(n)} vs {op} {bar}" for n, op, bar in GATED)
count = lambda a: sum(1 for k in runs if k[0] == a)
md += ["- Gated figures (B/A 95% CI): " + gated_txt, f"- Arm runs excluded because the arm did not look as expected (aot_expectation_failed): {bad_expect}", f"- Rounds scored (rows per arm): A {count('A')}, B {count('B')}, Z {count('Z')}"] + info
md.append("\n**Result: " + verdict + ("." if not weak else " (" + "; ".join(weak) + ").") + "**")
open(f"{O}/ab-score.md", "w").write("\n".join(md) + "\n"); open(f"{O}/ab.txt", "w").write("\n".join(raw)); open(f"{O}/weak.txt", "w").write("".join(w + "\n" for w in weak))
print("\n".join(md)); sys.exit(3 if weak else 0)
