#!/usr/bin/env python3
"""REMOVE WHEN: the vecparam-107-ab-laptop study is finished. score.py OUTDIR: OUTDIR/ab/<unit>.<arm>.<k>.{txt,meta} -> per-figure rounds jsonl -> tools/ab.py --noise -> OUTDIR/ab-score.md (tables + the verdict by the README rule),
OUTDIR/ab.txt ('== <unit> <figure>' blocks; night_score.sh reads it), OUTDIR/weak.txt (one line per weakness; empty = not weak). Pattern of ../find-nearest-load-k-ab-laptop-20261026/score.py.
Pairs: B (PR #107 head wheel) against A (base wheel, main 40ce107). Ratio B/A < 1 means the head is faster. Figures per unit: p50_ms (gating), p95_ms (reported), and for every TREATED form excess_p50_ms = p50 of the form MINUS p50 of the float32-array control
(<kind><dim>-ctl_pos_f32) of the SAME arm and round: the encode cost on top of an unchanged query, in which an engine difference between the two CI builds (the JVM wheels carry different engine jars) cancels to first order.
Exit 0 = evaluable (verdict printed), 3 = WEAK (rerun, never report)."""
import glob, json, os, re, statistics, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); AB = os.path.join(H, "../../tools/ab.py"); NOISE = os.environ.get("SCORE_NOISE") or os.path.expanduser("~/build-scratch/laptop_noise.jsonl")  # SCORE_NOISE=none: synthetic rounds only
O = os.path.abspath(sys.argv[1]); D = os.path.join(O, "ab")
DIMS = ["1536", "256"]
TREATED = {"jvm": ["pos_list", "named_list", "named_f64"], "native": ["pos_list32", "named_list32"]}
CONTROLS = {"jvm": ["ctl_pos_f32", "ctl_pos_f64"], "native": ["ctl_pos_list64", "ctl_pos_f32"]}
UNITS = [f"{k}{d}-{f}" for d in DIMS for k in ("jvm", "native") for f in TREATED[k] + CONTROLS[k]]
def kind_of(u): return u.split("-")[0].rstrip("0123456789")
def dim_of(u): return u.split("-")[0][len(kind_of(u)):]
def form_of(u): return u.split("-", 1)[1]
ONLY = os.environ.get("UNITS_ONLY");
if ONLY: UNITS = [u for u in UNITS if u in ONLY.split()]
runs, digests, proofs, failed = {}, {}, {}, []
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
    m = re.search(r"^PROOF .*$", t, re.M); proofs[(unit, arm, k)] = m.group(0) if m else ""
def value(unit, arm, k, name):
    r = runs.get((unit, arm, k))
    if r is None: return None
    if name == "excess_p50_ms":
        c = runs.get((f"{kind_of(unit)}{dim_of(unit)}-ctl_pos_f32", arm, k))
        return None if c is None or "p50_ms" not in r[0] else r[0]["p50_ms"] - c[0]["p50_ms"]
    return r[0].get(name)
def figs(u): return ["p50_ms", "p95_ms"] + (["excess_p50_ms"] if form_of(u) in TREATED[kind_of(u)] else [])
weak, raw, res = [], [], {}
md = ["# ab.py score: the query vector as a list / float64 array, base wheel (main 40ce107) vs PR #107 head wheel\n", "ab.py --noise, ABBA, round 0 dropped. Ratio B / A (A = base, B = head): < 1 means the head is faster. `excess_p50_ms` = the form's p50 minus the float32-array control's p50 of the same arm and round (encode cost on top of the query).\n",
      "| unit | figure | clean pairs | median ratio | 95% CI | verdict |", "|---|---|---|---|---|---|"]
for u in UNITS:
    for name in figs(u):
        rows = []
        for (uu, a, k), (vals, meta) in sorted(runs.items(), key=lambda kv: (kv[0][2], kv[0][1])):
            if uu != u: continue
            v = value(u, a, k, name)
            if v is not None and v > 0: rows.append({"round": k, "arm": a, "value": v, **meta})
        if not rows: continue
        p = f"{D}/fig-{u}-{name}.jsonl"; open(p, "w").write("\n".join(json.dumps(r) for r in rows) + "\n")
        out = subprocess.run([sys.executable, AB, p] + ([] if NOISE == "none" else ["--noise", NOISE]), capture_output=True, text=True).stdout
        raw.append(f"== {u} {name}\n{out}")
        n = int((re.search(r"clean pairs (\d+)", out) or [0, 0])[1]); med = re.search(r"median ratio B vs A ([\d.]+)  95% CI \[([\d.]+), ([\d.]+)\]", out)
        ver = (re.search(r"VERDICT: (.*)", out) or [0, "none"])[1]
        res[(u, name)] = (n, float(med.group(1)) if med else None, float(med.group(2)) if med else None, float(med.group(3)) if med else None, "COLLISION:" in out)
        md.append(f"| {u} | {name} | {n} | {med.group(1) if med else '-'} | {'[%s, %s]' % (med.group(2), med.group(3)) if med else '-'} | {ver} |")
# ---- correctness and the path ----
bad = []
for x in failed:
    if "ANSWERS" in x[3] or "PATH" in x[3] or "DBFILES" in x[3]: bad.append(f"{x[0]} arm {x[1]} round {x[2]}: {x[3]}")
units_done = sorted({u for (u, a, k) in runs})
cmp_n = xbad = 0; pbad = []
for (u, a, k), dg in sorted(digests.items()):
    if a != "A": continue
    dB = digests.get((u, "B", k))
    if dB is None: continue
    cmp_n += 1
    if dB != dg: xbad += 1; bad.append(f"{u} round {k}: the 10 ids of the first 100 queries differ between base and head")
    pa, pb = proofs.get((u, "A", k), ""), proofs.get((u, "B", k), "")
    sa = re.search(r"values_sha256 (\S+)", pa); sb = re.search(r"values_sha256 (\S+)", pb)
    if form_of(u) in TREATED[kind_of(u)]:
        if kind_of(u) == "jvm" and sa and sb and sa.group(1) != sb.group(1): pbad.append(f"{u} round {k}: the Java object differs (values_sha256)")
    elif sa and sb and sa.group(1) != sb.group(1): pbad.append(f"{u} round {k}: a control's parameter object changed between base and head")
bad += pbad
# ---- rule ----
md += ["", "## Verdict by the rule (generated; README.md \"Rule\")", "", "| unit | role | p50 B/A CI (n) | excess B/A CI (n) | wins (upper CI < 1.00) | verdict |", "|---|---|---|---|---|---|"]
fmt = lambda r: "-" if not r or r[2] is None else "[%.3f, %.3f] (%d)" % (r[2], r[3], r[0])
wins, headline_fail, guard_fail, control_moved = {}, [], [], []
for u in UNITS:
    kind, dim, form = kind_of(u), dim_of(u), form_of(u); treated = form in TREATED[kind]
    r50, rex = res.get((u, "p50_ms")), res.get((u, "excess_p50_ms"))
    for nm, r in (("p50_ms", r50),) + ((("excess_p50_ms", rex),) if treated else ()):
        if r is None or r[0] < 10: weak.append(f"{u} {nm}: {r[0] if r else 0} clean pairs (need 10)")
        elif r[4]: weak.append(f"{u} {nm}: COLLISION (another timed job overlapped; tools/ab.py)")
        elif (r[3] - r[2]) / r[1] > 0.10 and r[3] >= 0.95: weak.append(f"{u} {nm}: CI [{r[2]}, {r[3]}] wider than 0.10 of its median")
    if treated:
        w = bool(r50 and r50[0] >= 10 and r50[3] < 1.0 and rex and rex[0] >= 10 and rex[3] < 1.0); wins[u] = w
        if r50 and r50[3] is not None and r50[3] > 1.05: guard_fail.append(f"{u}: p50 upper CI end {r50[3]:.3f} > 1.05")
        if not w and dim == "1536": headline_fail.append(u)
        v = "faster" if w else ("no measurable win" if r50 and r50[0] >= 10 else "not evaluable")
        md.append(f"| {u} | treated | {fmt(r50)} | {fmt(rex)} | {'yes' if w else 'NO'} | {v} |")
    else:
        if r50 and r50[0] >= 10:
            same = (r50[2] <= 1.0 <= r50[3]) or (r50[2] >= 0.97 and r50[3] <= 1.03)
            if r50[3] > 1.05: guard_fail.append(f"{u} (control): p50 upper CI end {r50[3]:.3f} > 1.05")
            if not same: control_moved.append(f"{u} [{r50[2]:.3f}, {r50[3]:.3f}]")
            md.append(f"| {u} | control | {fmt(r50)} | - | - | {'unchanged' if same else 'MOVED (not 1.00 +- 0.03)'} |")
        else: md.append(f"| {u} | control | {fmt(r50)} | - | - | not evaluable |")
md += ["", f"Correctness: {len(failed)} run(s) without CHECK ok ({len(bad) - xbad - len(pbad)} of them answer/path/dbfiles failures); {cmp_n} (unit, round) pairs compared: the 10 ids of the first 100 queries differ in {xbad}; Java-object / side-buffer digests that differ: {len(pbad)}.", ""]
if control_moved: md += ["Controls that moved (the PR does not touch these forms; for the JVM pair the two CI wheels also carry different engine jars, so read the treated forms through `excess_p50_ms`): " + "; ".join(control_moved), ""]
md += ["Absolute medians over kept rounds >= 1 (ms; context, not a figure of the rule):", "", "| unit | A p50 | B p50 | A p95 | B p95 |", "|---|---|---|---|---|"]
for u in UNITS:
    med = lambda a, nm: statistics.median([v[0][nm] for (uu, aa, k), v in runs.items() if uu == u and aa == a and k >= 1 and nm in v[0]] or [float("nan")])
    md.append(f"| {u} | {med('A','p50_ms'):.3f} | {med('B','p50_ms'):.3f} | {med('A','p95_ms'):.3f} | {med('B','p95_ms'):.3f} |")
md.append("")
if weak: outcome = "WEAK, not reportable: rerun on mini or a later night (" + "; ".join(weak[:6]) + (f"; and {len(weak) - 6} more" if len(weak) > 6 else "") + ")."
elif bad: outcome = "NOT READY: " + "; ".join(bad[:4]) + (f"; and {len(bad) - 4} more" if len(bad) > 4 else "") + " (answers or the claimed path differ: a bug in the PR or the harness)."
elif guard_fail: outcome = "NOT READY, regression: " + "; ".join(guard_fail) + "."
elif headline_fail: outcome = "NO WIN on the headline (1536-d): " + ", ".join(headline_fail) + " (the interval does not exclude 1.00 in the head's favour)."
else: outcome = "READY: identical answers, the fast path taken on the head only, every treated form faster at 1536-d" + ("" if all(wins.values()) else " (not at 256-d: " + ", ".join(u for u, w in wins.items() if not w) + ")") + ", no regression" + ("; controls moved: see above" if control_moved else ", controls unchanged") + "."
md.append("**Result: " + outcome + "**"); md.append("\n" + ("WEAK: " + "; ".join(weak) if weak else "ok"))
open(f"{O}/ab-score.md", "w").write("\n".join(md) + "\n"); open(f"{O}/ab.txt", "w").write("\n".join(raw)); open(f"{O}/weak.txt", "w").write("".join(x + "\n" for x in weak))
print("\n".join(md)); sys.exit(3 if weak else 0)
