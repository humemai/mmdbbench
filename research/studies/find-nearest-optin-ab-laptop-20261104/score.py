#!/usr/bin/env python3
"""REMOVE WHEN: the find-nearest-optin-ab-laptop-20261104 study is finished. score.py OUTDIR: OUTDIR/ab/<unit>.<arm>.<k>.{txt,meta} -> per-figure rounds jsonl -> tools/ab.py --noise -> OUTDIR/ab-score.md (tables + the verdict by the README rule),
OUTDIR/ab.txt ('== <unit> <figure>' blocks), OUTDIR/weak.txt (one line per weakness; empty = not weak). Pattern of ../find-nearest-native-ab-laptop-20261103/score.py. Units `<dim>-<form>`, dims 1536 and 256, forms dft_none dft_id dft_vec opt_none opt_id opt_vec sql_id.
Pairs: B (tree A + PR #204's new-head files) against A (the main wheel's tree + PR #203's file). Ratio B/A < 1 means B is faster. Figures: p50_ms, p95_ms, qps (a rate: ab.py --higher-is-better, so the ratio is A/B of the rates and, like the times, > 1 means B is worse and "upper CI end" reads the same).
THE RULE (README "Pre-registration", written 2026-11-04 before any run; do not change it here):
 (1) every counted run printed CHECK ok (a run without it is not counted), the DIGEST of the first 100 answers equal between A and B and Z in every round, no PATH / HITS / ANSWERS / DBFILES failure;
 (2) opt-in speed (gating): opt_none and opt_id p50 on BOTH dims: n >= 10 clean pairs and upper CI end of B/A < 1.00; opt_vec p50, p95 and qps of every unit are reported, not gating;
 (3) default non-inferiority (gating): dft_none, dft_id, dft_vec p50 on BOTH dims: n >= 10 and the CI's LOWER end <= 1.03 (no gating interval with its lower end above 1.03);
 (4) control sql_id p50: n >= 10 and its CI contains 1.00 or lies inside [0.97, 1.03]; the A/A arm Z against A (timed OUT ab*): every unit's p50 with n >= 10 and a CI that contains 1.00 or lies inside [0.97, 1.03], else INVALID.
WEAK (exit 3, rerun on mini or a later night, never reported): any gating figure (2, 3) or control with n < 10, an opt headline p50 CI wider than 0.10 of its median, a failed control or A/A arm, a COLLISION.
Outcomes (DECISIONS #240 words), order: correctness failure NOT READY, WEAK, DROP (a default-path unit with lower end above 1.03: the opt-in design costs every default caller), GRAY (an opt headline interval does not exclude 1.00 in the opt-in's favour; "no difference" is said only when the interval lies inside [0.97, 1.03]), SHIP (as an explicit opt-in; default path non-inferior).
Exit 0 = evaluable, 3 = WEAK."""
import glob, json, os, re, statistics, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); AB = os.path.join(H, "../../tools/ab.py"); NOISE = os.environ.get("SCORE_NOISE") or os.path.expanduser("~/build-scratch/laptop_noise.jsonl")  # SCORE_NOISE=none: synthetic rounds only
O = os.path.abspath(sys.argv[1]); D = os.path.join(O, "ab")
HEAD = ["opt_none", "opt_id"]; NONINF = ["dft_none", "dft_id", "dft_vec"]; INFO = ["opt_vec"]; CONTROL = "sql_id"
DIMS = ["1536", "256"]
ORDER = HEAD + INFO + NONINF + [CONTROL]
UNITS = [f"{d}-{f}" for d in DIMS for f in ORDER]
ONLY = os.environ.get("UNITS_ONLY")
if ONLY: UNITS = [u for u in UNITS if u in ONLY.split()]
def dim_of(u): return u.split("-", 1)[0]
def form_of(u): return u.split("-", 1)[1]
FIGS = ["p50_ms", "p95_ms", "qps"]
runs, digests, failed = {}, {}, []
for meta in glob.glob(f"{D}/*.meta"):
    p = os.path.basename(meta)[:-5].split(".")
    if len(p) != 3 or not p[2].isdigit() or p[0] not in UNITS: continue
    unit, arm, k = p[0], p[1], int(p[2]); f = meta[:-5] + ".txt"
    if not os.path.exists(f): continue
    t = open(f, errors="replace").read()
    if not re.search(r"^CHECK ok " + re.escape(unit) + r"\s*$", t, re.M):
        m = re.search(r"^CHECK FAIL .*$", t, re.M); failed.append((unit, arm, k, m.group(0) if m else "no CHECK line")); continue
    runs[(unit, arm, k)] = ({m.group(1): float(m.group(2)) for m in re.finditer(r"^RESULT (\w+) (\S+) \S+", t, re.M)}, json.load(open(meta)))
    m = re.search(r"^DIGEST \S+ (\w+)\s*$", t, re.M); digests[(unit, arm, k)] = m.group(1) if m else None
def run_ab(u, name, arm_b="B", tag=""):
    """tools/ab.py on figure NAME of unit U: arm_b (B, or Z relabelled B for the A/A figure) against A. Returns (n, median, lo, hi, collision, verdict)."""
    rows = []
    for (uu, a, k), (vals, meta) in sorted(runs.items(), key=lambda kv: (kv[0][2], kv[0][1])):
        if uu != u or a not in ("A", arm_b) or name not in vals or vals[name] <= 0: continue
        rows.append({"round": k, "arm": "A" if a == "A" else "B", "value": vals[name], **meta})
    if not rows: return None
    p = f"{D}/fig-{u}-{name}{tag}.jsonl"; open(p, "w").write("\n".join(json.dumps(r) for r in rows) + "\n")
    out = subprocess.run([sys.executable, AB, p] + (["--higher-is-better"] if name == "qps" else []) + ([] if NOISE == "none" else ["--noise", NOISE]), capture_output=True, text=True).stdout
    raw.append(f"== {u} {name}{tag}\n{out}")
    n = int((re.search(r"clean pairs (\d+)", out) or [0, 0])[1]); med = re.search(r"median ratio B vs A ([\d.]+)  95% CI \[([\d.]+), ([\d.]+)\]", out)
    ver = (re.search(r"VERDICT: (.*)", out) or [0, "none"])[1]
    return (n, float(med.group(1)) if med else None, float(med.group(2)) if med else None, float(med.group(3)) if med else None, "COLLISION:" in out, ver)
raw, res = [], {}
md = ["# ab.py score: native find_nearest, PR #203's code (A) vs the same tree with PR #204's new-head files (B): explicit opt-in include_vector=False\n",
      "ab.py --noise, ABBA, round 0 dropped. Ratio B / A: < 1 means the PR is faster (`qps` is scored with --higher-is-better: ratio of the rates A/B, also > 1 = the PR is worse).\n",
      "| unit | figure | clean pairs | median ratio B/A | 95% CI | verdict |", "|---|---|---|---|---|---|"]
for u in UNITS:
    for name in FIGS:
        r = run_ab(u, name)
        if r is None: continue
        res[(u, name)] = r
        md.append(f"| {u} | {name} | {r[0]} | {r[1] if r[1] is not None else '-'} | {'[%s, %s]' % (r[2], r[3]) if r[1] is not None else '-'} | {r[5]} |")
zrows, zres = [], {}
if any(a == "Z" for (_, a, _) in runs):
    for u in UNITS:
        r = run_ab(u, "p50_ms", "Z", ".AZ")
        if r: zres[u] = r; zrows.append(f"| {u} | {r[0]} | {r[1] if r[1] is not None else '-'} | {'[%s, %s]' % (r[2], r[3]) if r[1] is not None else '-'} |")
# ---- (1) correctness and the path ----
bad = []
for x in failed:
    if any(w in x[3] for w in ("ANSWERS", "PATH", "DBFILES", "HITS")): bad.append(f"{x[0]} arm {x[1]} round {x[2]}: {x[3]}")
nfail = len(bad); cmp_n = xbad = 0
for (u, a, k), dg in sorted(digests.items()):
    if a != "A": continue
    for other in ("B", "Z"):
        dB = digests.get((u, other, k))
        if dB is None: continue
        cmp_n += 1
        if dB != dg: xbad += 1; bad.append(f"{u} round {k}: the 10 ids and distances of the first 100 queries differ between A and {other}")
# ---- (2) to (4) ----
fmt = lambda r: "-" if not r or r[2] is None else "[%.3f, %.3f] (%d)" % (r[2], r[3], r[0])
weak, headline_fail, noninf_fail, control_moved = [], [], [], []
md += ["", "## Verdict by the rule (generated; README.md \"Pre-registration\")", "", "| unit | role | p50 B/A CI (n) | p95 B/A CI (n) | qps B/A CI (n) | gate | verdict |", "|---|---|---|---|---|---|---|"]
for u in UNITS:
    form = form_of(u); role = {"opt_none": "headline (opt-in, hits not read)", "opt_id": "headline (opt-in, id read)", "opt_vec": "info (opt-in, vector read)", "dft_none": "default, non-inferior", "dft_id": "default, non-inferior", "dft_vec": "default, non-inferior", "sql_id": "control"}[form]
    r50 = res.get((u, "p50_ms"))
    gating = form in HEAD or form in NONINF or form == CONTROL
    if gating and (r50 is None or r50[0] < 10): weak.append(f"{u} p50_ms: {r50[0] if r50 else 0} clean pairs (need 10)")
    elif gating and r50[4]: weak.append(f"{u} p50_ms: COLLISION (another timed job overlapped; tools/ab.py)")
    gate = "-"; verdict = "-"
    if form in HEAD:
        win = bool(r50 and r50[0] >= 10 and r50[3] is not None and r50[3] < 1.0)
        if r50 and r50[1] and (r50[3] - r50[2]) / r50[1] > 0.10: weak.append(f"{u} p50_ms: CI [{r50[2]}, {r50[3]}] wider than 0.10 of its median {r50[1]}")
        if not win: headline_fail.append(u)
        gate = "upper < 1.00: " + ("yes" if win else "NO"); verdict = "faster" if win else "no measurable win"
    elif form in NONINF:
        ok = bool(r50 and r50[0] >= 10 and r50[2] is not None and r50[2] <= 1.03)
        if r50 and r50[0] >= 10 and not ok: noninf_fail.append(f"{u} p50: lower CI end {r50[2]:.3f} > 1.03")
        gate = "lower <= 1.03: " + ("yes" if ok else "NO")
        verdict = "no difference (inside [0.97, 1.03])" if r50 and r50[2] is not None and r50[2] >= 0.97 and r50[3] <= 1.03 else "non-inferior" if ok else "SLOWER"
    elif form == CONTROL:
        if r50 and r50[0] >= 10 and r50[2] is not None:
            same = (r50[2] <= 1.0 <= r50[3]) or (r50[2] >= 0.97 and r50[3] <= 1.03)
            if not same: control_moved.append(f"{u} [{r50[2]:.3f}, {r50[3]:.3f}]"); weak.append(f"{u} control p50 B/A CI [{r50[2]}, {r50[3]}] neither contains 1.00 nor lies inside [0.97, 1.03]")
            verdict = "unchanged" if same else "MOVED"; gate = "in band: " + ("yes" if same else "NO")
    for name in FIGS:
        r = res.get((u, name))
        if r and r[4] and not (gating and name == "p50_ms"): weak.append(f"{u} {name}: COLLISION (another timed job overlapped; tools/ab.py)")
    md.append(f"| {u} | {role} | {fmt(r50)} | {fmt(res.get((u, 'p95_ms')))} | {fmt(res.get((u, 'qps')))} | {gate} | {verdict} |")
md += ["", f"Correctness: {len(failed)} run(s) without CHECK ok ({nfail} of them answer/path/hits/dbfiles failures); {cmp_n} (unit, round) arm pairs compared by DIGEST: {xbad} differ.", ""]
if zrows: md += ["A/A control, arm Z (main again) against A, p50 (README point 4: must be clean in a timed run, else INVALID):", "", "| unit | clean pairs | median ratio Z/A | 95% CI |", "|---|---|---|---|"] + zrows + [""]
md += ["Absolute medians over kept rounds >= 1 (ms; context, not a figure of the rule):", "", "| unit | A p50 | B p50 | A p95 | B p95 |", "|---|---|---|---|---|"]
for u in UNITS:
    med = lambda a, nm: statistics.median([v[0][nm] for (uu, aa, k), v in runs.items() if uu == u and aa == a and k >= 1 and nm in v[0]] or [float("nan")])
    md.append(f"| {u} | {med('A','p50_ms'):.3f} | {med('B','p50_ms'):.3f} | {med('A','p95_ms'):.3f} | {med('B','p95_ms'):.3f} |")
md.append("")
if os.path.basename(O).startswith("ab"):
    if not zres: weak.append("INVALID: no arm Z (A/A control) in this run (README point 4: ARMS=ABZ)")
    for u, r in zres.items():
        if r[0] < 10: weak.append(f"INVALID: A/A {u} p50 Z/A has {r[0]} clean pairs (need 10)")
        elif r[2] is not None and not ((r[2] <= 1.0 <= r[3]) or (r[2] >= 0.97 and r[3] <= 1.03)): weak.append(f"INVALID: A/A {u} p50 Z/A CI [{r[2]}, {r[3]}] is not clean (neither contains 1.00 nor inside [0.97, 1.03])")
if bad: outcome = "NOT READY (answers or the claimed path differ: a bug in the PR or the harness): " + "; ".join(bad[:4]) + (f"; and {len(bad) - 4} more" if len(bad) > 4 else "") + "."
elif weak: outcome = "WEAK, not reportable: rerun on mini or a later night (" + "; ".join(weak[:6]) + (f"; and {len(weak) - 6} more" if len(weak) > 6 else "") + ")."
elif noninf_fail: outcome = "DROP, the default path got slower: " + "; ".join(noninf_fail) + " (a default caller pays for the opt-in design; fix the default path or close)."
elif headline_fail:
    eq = all(res[(u, "p50_ms")][2] >= 0.97 and res[(u, "p50_ms")][3] <= 1.03 for u in headline_fail)
    outcome = "GRAY: " + ", ".join(headline_fail) + " (the p50 interval does not exclude 1.00 in the opt-in's favour; " + ("every such interval lies inside [0.97, 1.03]: no difference at the 3% level may be said" if eq else "not every interval lies inside [0.97, 1.03]: say the intervals, claim no equivalence") + "). README: at most ONE confirmatory rerun, final."
else: outcome = "SHIP as an explicit opt-in: identical answers, the default path non-inferior (no lower CI end above 1.03 on dft_none, dft_id, dft_vec, both dims), opt_none and opt_id faster on both dims (upper CI end < 1.00), control unchanged, A/A clean."
ni = [u for u in UNITS if form_of(u) in NONINF and res.get((u, "p50_ms")) and res[(u, "p50_ms")][2] is not None and res[(u, "p50_ms")][2] > 1.03]
md.append("Non-inferiority line (default path, README point 3): default-call p50 intervals with lower end above 1.03: " + (", ".join(ni) if ni else "none") + ".\n")
md.append("Reported, not gating: opt_vec (the opt-in followed by reading every vector: one lookup per hit) and every p95 and qps figure above.\n")
md.append("**Result: " + outcome + "**"); md.append("\n" + ("WEAK: " + "; ".join(weak) if weak else "ok"))
open(f"{O}/ab-score.md", "w").write("\n".join(md) + "\n"); open(f"{O}/ab.txt", "w").write("\n".join(raw)); open(f"{O}/weak.txt", "w").write("".join(x + "\n" for x in weak))
print("\n".join(md)); sys.exit(3 if weak else 0)
