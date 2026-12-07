#!/usr/bin/env python3
"""REMOVE WHEN: the find-nearest-native-ab-laptop-20261103 study is finished. score.py OUTDIR: OUTDIR/ab/<unit>.<arm>.<k>.{txt,meta} -> per-figure rounds jsonl -> tools/ab.py --noise -> OUTDIR/ab-score.md (tables + the verdict by the README rule),
OUTDIR/ab.txt ('== <unit> <figure>' blocks; night_score.sh reads it), OUTDIR/weak.txt (one line per weakness; empty = not weak). Pattern of ../vecparam-107-ab-laptop-20261028/score.py.
The sub-study (nd = #203, lz = #204) is the suffix of the OUTDIR name (ab-nd, ab-lz, dry-nd, ...), or env STUDY. Units `<dim>-<form>`, dims 1536 and 256.
Pairs: B (tree A + the PR's changed files) against A (the main wheel's tree). Ratio B/A < 1 means the PR is faster. Figures: p50_ms (gating), p95_ms, qps (a rate: ab.py --higher-is-better, so the ratio is A/B of the rates and, like the times, > 1 means the PR is worse and "upper CI end" reads the same).
THE RULE (README "Rule", written 2026-11-03 before any run; thresholds are the README's, do not change them here):
 (1) every counted run printed CHECK ok (a run without it is not counted), the DIGEST of the first 100 answers equal between A and B in every round, no PATH / HITS / ANSWERS / DBFILES failure;
 (2) speed: each headline form (nd: fn_f32, fn_f64; lz: hit_id, hit_none) on BOTH dims: p50 with n >= 10 clean pairs and upper CI end of B/A < 1.00;
 (3) no regression: every other figure (p50 of the other forms and of the control, p95 and qps of every form) upper CI end <= 1.05, EXCEPT every figure of hit_vec: <= 1.10 (above it the PR does not ship as the default: a design question for the user);
 (4) control (nd sql_f32, lz sql_id): p50 B/A with n >= 10 and its CI contains 1.00 or lies inside [0.97, 1.03].
WEAK (exit 3, rerun on mini or a later night, never reported): any figure of (2) to (4) with n < 10, a headline p50 CI wider than 0.10 of its median, a failed control, a COLLISION.
Outcomes (DECISIONS #240 words): SHIP / NOT READY (answers differ: a bug in the PR or the harness, not a speed verdict) / WEAK (rerun, report nothing) / DROP (a guard figure above its cap: regression) / GRAY (headline interval does not exclude 1.00 in the PR's favour; "no difference" is said only when the interval lies inside [0.97, 1.03]). Order: correctness failure, weak, DROP, GRAY, SHIP.
Arm Z (main again; ARMS=ABZ, the default of run_ab.sh) is the A/A control of DECISIONS #240 (README point 4): in a timed run (OUT ab*) its p50 against A must have n >= 10 and a CI that contains 1.00 or lies inside [0.97, 1.03] for every unit, else INVALID = weak (rerun, report nothing); a timed run without any arm Z is weak. Dry runs (OUT dry*) are not gated on it. Exit 0 = evaluable, 3 = WEAK."""
import glob, json, os, re, statistics, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); AB = os.path.join(H, "../../tools/ab.py"); NOISE = os.environ.get("SCORE_NOISE") or os.path.expanduser("~/build-scratch/laptop_noise.jsonl")  # SCORE_NOISE=none: synthetic rounds only
O = os.path.abspath(sys.argv[1]); D = os.path.join(O, "ab")
STUDY = os.environ.get("STUDY") or os.path.basename(O).rsplit("-", 1)[-1]
FORMS = {"nd": {"headline": ["fn_f32", "fn_f64"], "other": ["fn_list32", "fn_list64"], "control": "sql_f32", "relaxed": []},
         "lz": {"headline": ["hit_id", "hit_none"], "other": [], "control": "sql_id", "relaxed": ["hit_vec"]}}
if STUDY not in FORMS: raise SystemExit(f"score.py: study {STUDY!r} (suffix of {O}) is not nd or lz")
F = FORMS[STUDY]; PR = {"nd": "#203", "lz": "#204"}[STUDY]
DIMS = ["1536", "256"]
ORDER = F["headline"] + F["other"] + F["relaxed"] + [F["control"]]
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
md = [f"# ab.py score: native find_nearest, main wheel tree (A) vs the same tree with PR {PR}'s files overlaid (B), sub-study {STUDY}\n",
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
weak, headline_fail, reg_fail, vec_fail, control_moved = [], [], [], [], []
md += ["", "## Verdict by the rule (generated; README.md \"Rule\")", "", "| unit | role | p50 B/A CI (n) | p95 B/A CI (n) | qps B/A CI (n) | speed (upper CI < 1.00) | verdict |", "|---|---|---|---|---|---|---|"]
def upper(name, r): return r[3]  # ab.py reports every figure as "> 1 = the PR is worse" (qps through --higher-is-better)
for u in UNITS:
    form = form_of(u); role = "headline" if form in F["headline"] else "control" if form == F["control"] else "hit_vec (relaxed 1.10)" if form in F["relaxed"] else "other (must not regress)"
    cap = 1.10 if form in F["relaxed"] else 1.05
    for name in FIGS:
        r = res.get((u, name))
        if r is None or r[0] < 10: weak.append(f"{u} {name}: {r[0] if r else 0} clean pairs (need 10)")
        elif r[4]: weak.append(f"{u} {name}: COLLISION (another timed job overlapped; tools/ab.py)")
    r50 = res.get((u, "p50_ms")); win = bool(r50 and r50[0] >= 10 and r50[3] is not None and r50[3] < 1.0)
    if form in F["headline"]:
        if r50 and r50[1] and (r50[3] - r50[2]) / r50[1] > 0.10: weak.append(f"{u} p50_ms: CI [{r50[2]}, {r50[3]}] wider than 0.10 of its median {r50[1]}")
        if not win: headline_fail.append(u)
    if form == F["control"]:
        if r50 and r50[0] >= 10 and r50[2] is not None:
            same = (r50[2] <= 1.0 <= r50[3]) or (r50[2] >= 0.97 and r50[3] <= 1.03)
            if not same: control_moved.append(f"{u} [{r50[2]:.3f}, {r50[3]:.3f}]"); weak.append(f"{u} control p50 B/A CI [{r50[2]}, {r50[3]}] neither contains 1.00 nor lies inside [0.97, 1.03]")
    for name in FIGS:
        r = res.get((u, name))
        if r is None or r[0] < 10 or r[2] is None: continue
        if form in F["headline"] and name == "p50_ms": continue     # gated by (2)
        if upper(name, r) > cap + 1e-12:
            (vec_fail if form in F["relaxed"] else reg_fail).append(f"{u} {name}: upper CI end {upper(name, r):.3f} > {cap:.2f}")
    verdict = ("faster" if win else "no measurable win") if form in F["headline"] else ("unchanged" if form == F["control"] and not any(u in c for c in control_moved) else "MOVED" if form == F["control"] else "-")
    md.append(f"| {u} | {role} | {fmt(r50)} | {fmt(res.get((u, 'p95_ms')))} | {fmt(res.get((u, 'qps')))} | {('yes' if win else 'NO') if form in F['headline'] else '-'} | {verdict} |")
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
elif reg_fail or vec_fail: outcome = "DROP, regression: " + "; ".join(reg_fail + vec_fail) + (" (hit_vec above 1.10: the PR does not ship as the default; design question for the user)" if vec_fail else "") + "."
elif headline_fail:
    eq = all(res[(u, "p50_ms")][2] >= 0.97 and res[(u, "p50_ms")][3] <= 1.03 for u in headline_fail)
    outcome = "GRAY: " + ", ".join(headline_fail) + " (the p50 interval does not exclude 1.00 in the PR's favour; " + ("every such interval lies inside [0.97, 1.03]: no difference at the 3% level may be said" if eq else "not every interval lies inside [0.97, 1.03]: say the intervals, claim no equivalence") + "). README: at most ONE confirmatory rerun, final."
else: outcome = f"SHIP {PR} as a speed change: identical answers, every headline form faster on both dims (upper CI end < 1.00), no regression, control unchanged."
ni = [u for u in UNITS if form_of(u) in F["headline"] and res.get((u, "p50_ms")) and res[(u, "p50_ms")][2] is not None and res[(u, "p50_ms")][2] > 1.03]
md.append("Non-inferiority line (only for adoption for a non-speed reason, README point 7; no speed claim then): headline p50 intervals with lower end above 1.03: " + (", ".join(ni) if ni else "none") + ".\n")
md.append("**Result: " + outcome + "**"); md.append("\n" + ("WEAK: " + "; ".join(weak) if weak else "ok"))
open(f"{O}/ab-score.md", "w").write("\n".join(md) + "\n"); open(f"{O}/ab.txt", "w").write("\n".join(raw)); open(f"{O}/weak.txt", "w").write("".join(x + "\n" for x in weak))
print("\n".join(md)); sys.exit(3 if weak else 0)
