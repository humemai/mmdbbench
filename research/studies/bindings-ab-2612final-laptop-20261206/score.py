#!/usr/bin/env python3
"""REMOVE WHEN: the bindings speed study (README.md here) is finished and its tables are in bindings/python/docs.
score.py OUT: the scorer of README.md "Study standard (DECISIONS #240)" (points 1 to 5 and 9, and the A/A reporting rule of its amendment). OUT holds <package>/<pair>/ folders written by pair_ab.sh (arms.txt, A.k.txt, B.k.txt, *.meta).
For every pair it runs prog/to_jsonl.py, then tools/ab.py --noise on the GATING figure only (`total` for comparison ingest, `seconds` for udf and callbacks; the statistics are ab.py's, nothing is reimplemented here; every other figure keeps its
ab.py block in the pair's own ab.txt, written by pair_ab.sh). Writes OUT/ab-score.md (tables), OUT/ab.txt (every ab.py block, '== <package> <pair> <figure>'), OUT/weak.txt (one line per pair that is not reportable and why; empty = nothing weak),
OUT/ab-score.json (one record per pair). Last line of ab-score.md: `ok` or `WEAK <n>`. Exit 3 = something is INVALID, WEAK or not reported, 0 = ok. Never changes a pair folder except the fig-*.jsonl files to_jsonl.py writes.
Ratio B/A = median per-round ratio, > 1 means B costs more (ab.py). Per package, packages never pooled.
RULE (README, written before any timed run):
  INVALID (rerun, report nothing): a COLLISION in the gating figure's ab.py output; a run whose `INFO ... backend=` is not the package under test (or has none); 3 runs in a row without a RESULT line; the pair's A/A (same comparison, same package) is
    INVALID, or the A/A pair is missing.
  WEAK: fewer than 12 clean pairs on the gating figure (rounds present are printed; the cap is round 20), or the pair's A/A is WEAK.
  A/A pair (arm A == arm B, one per comparison and package: ingest = insert_columns for tiers 1 and 3, udf = python_function, callbacks = none): judged by the same INVALID/WEAK rules; its verdict is `A/A clean` if its CI lies inside [0.97, 1.03], else `A/A noisy`.
  Reporting rule: a valid, non-weak pair is REPORTED only if its comparison's A/A is clean or the pair's CI lies wholly outside the A/A CI; otherwise NOT REPORTED (it counts as weak: rerun).
  Verdict of a reported pair: `B faster` if hi < 1.00, `B slower` if lo > 1.00, `no difference` only if the whole CI is inside [0.97, 1.03], else `not resolved` (the CI is printed).
Env: SCORE_NOISE (default ~/build-scratch/laptop_noise.jsonl; `none` = no noise file, synthetic rounds only), SCORE_EXPECT (pairs expected per package; default = lines of `plan.sh list`; `none` = no check), MAX (round cap, default 20; only printed)."""
import glob, json, os, re, statistics, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); AB = os.path.join(H, "ab.py"); TOJ = os.path.join(H, "prog/to_jsonl.py")
NOISE = os.environ.get("SCORE_NOISE") or os.path.expanduser("~/build-scratch/laptop_noise.jsonl")
BAND = (0.97, 1.03); NMIN = 12; MAXR = os.environ.get("MAX", "20")
O = os.path.abspath(sys.argv[1])
GATE = {"ingest": "total", "udf": "seconds", "callbacks": "seconds"}


def arms_of(d):
    a = {}
    for l in open(os.path.join(d, "arms.txt")):
        k, _, v = l.rstrip("\n").partition(" "); a[k] = v
    return a


def scan(d):  # one record per finished run (txt and meta)
    runs = []
    for f in glob.glob(d + "/[AB].*.txt"):
        b = os.path.basename(f)[:-4]; arm, k = b.split(".")[:2]
        if not k.isdigit() or not os.path.exists(f[:-4] + ".meta"): continue
        t = open(f, errors="replace").read(); m = json.load(open(f[:-4] + ".meta")); bk = re.search(r"^INFO .*?backend=(\w+)", t, re.M)
        runs.append({"arm": arm, "k": int(k), "t0": m.get("t0", 0), "result": bool(re.search(r"^RESULT ", t, re.M)), "check": "CHECK ok" in t, "backend": bk.group(1) if bk else None})
    return sorted(runs, key=lambda r: r["t0"])


def judge(pkg, d):  # INVALID / WEAK / OK for one pair folder, from its own files and ab.py
    a = arms_of(d); comp = a["comparison"]; fig = GATE[comp]; runs = scan(d); why_inv, why_weak = [], []
    bad = sorted({(r["arm"], r["k"], r["backend"]) for r in runs if r["result"] and r["backend"] != pkg}, key=str)
    if bad: why_inv.append(f"arm identity: {len(bad)} run(s) did not report backend={pkg} (first: {bad[0][0]}.{bad[0][1]} backend={bad[0][2]})")
    streak = best = 0
    for r in runs:
        streak = 0 if r["result"] else streak + 1; best = max(best, streak)
    if best >= 3: why_inv.append(f"{best} runs in a row without a RESULT line")
    subprocess.run([sys.executable, "-I", TOJ, d], check=True)
    jp = f"{d}/fig-{fig}.jsonl"; n, med, lo, hi, coll, out, absA, absB = 0, None, None, None, False, "", None, None
    if os.path.exists(jp):
        out = subprocess.run([sys.executable, AB, jp] + ([] if NOISE == "none" else ["--noise", NOISE]), capture_output=True, text=True).stdout
        rows = [json.loads(l) for l in open(jp) if l.strip()]
        n = int((re.search(r"clean pairs (\d+)", out) or [0, 0])[1]); mm = re.search(r"median ratio B vs A ([\d.]+)  95% CI \[([\d.]+), ([\d.]+)\]", out)
        if mm: med, lo, hi = float(mm.group(1)), float(mm.group(2)), float(mm.group(3))
        coll = "COLLISION:" in out
        absA = statistics.median([r["value"] for r in rows if r["arm"] == "A" and r["round"] >= 1] or [float("nan")]); absB = statistics.median([r["value"] for r in rows if r["arm"] == "B" and r["round"] >= 1] or [float("nan")])
    if coll: why_inv.append("COLLISION (another timed job overlapped; tools/ab.py)")
    if n < NMIN or med is None: why_weak.append(f"{n} clean pairs on {fig} (need {NMIN}; rounds present {max([r['k'] for r in runs], default=-1)}, cap {MAXR})")
    return {"package": pkg, "pair": os.path.basename(d.rstrip("/")), "comparison": comp, "A": a["A"], "B": a["B"], "args": a["args"], "aa": a["A"] == a["B"], "figure": fig, "n": n, "median": med, "lo": lo, "hi": hi,
            "absA": absA, "absB": absB, "rounds": max([r["k"] for r in runs], default=-1), "invalid": why_inv, "weak": why_weak, "ab_out": out}


recs = []
for pkg in ("native", "jvm"):
    for d in sorted(glob.glob(f"{O}/{pkg}/*/arms.txt")):
        d = os.path.dirname(d)
        try: recs.append(judge(pkg, d))
        except Exception as e: sys.exit(f"score.py: cannot judge {d}: {e!r}")
aa = {}
for r in recs:
    if r["aa"]: aa[(r["package"], r["comparison"])] = r
for r in sorted(recs, key=lambda r: not r["aa"]):  # A/A pairs first: the pairs read their status
    r["status"], r["verdict"], r["reason"] = None, "", []
    if r["invalid"]: r["status"], r["reason"] = "INVALID", r["invalid"]
    elif r["weak"]: r["status"], r["reason"] = "WEAK", r["weak"]
    if r["aa"]:
        if r["status"] is None:
            clean = BAND[0] <= r["lo"] and r["hi"] <= BAND[1]
            r["status"], r["verdict"] = "REPORTED", "A/A clean" if clean else "A/A noisy"; r["aa_clean"] = clean
        continue
    z = aa.get((r["package"], r["comparison"]))
    if r["status"] is None:
        if z is None: r["status"], r["reason"] = "INVALID", [f"no A/A pair of comparison {r['comparison']} on {r['package']} (plan.sh: tier 1, 2 or 5 A/A)"]
        elif z["status"] in ("INVALID", "WEAK"): r["status"], r["reason"] = z["status"], [f"its A/A pair ({z['pair']}) is {z['status']}: " + "; ".join(z["reason"])]
    if r["status"] is not None: continue
    outside = r["hi"] < z["lo"] or r["lo"] > z["hi"]
    if not z["aa_clean"] and not outside:
        r["status"], r["reason"] = "NOT REPORTED", [f"A/A CI [{z['lo']:.3f}, {z['hi']:.3f}] is outside [{BAND[0]}, {BAND[1]}] and the pair CI [{r['lo']:.3f}, {r['hi']:.3f}] overlaps it"]; continue
    r["status"] = "REPORTED"
    r["verdict"] = "B faster" if r["hi"] < 1.0 else "B slower" if r["lo"] > 1.0 else "no difference" if BAND[0] <= r["lo"] and r["hi"] <= BAND[1] else "not resolved"
    r["aa_ci"] = [z["lo"], z["hi"]]; r["aa_clean"] = z["aa_clean"]
expect = os.environ.get("SCORE_EXPECT")
if expect is None:
    try: expect = str(len(subprocess.run([os.path.join(H, "plan.sh"), "list"], capture_output=True, text=True, check=True).stdout.strip().splitlines()))
    except Exception: expect = "none"
weak = []
for r in recs:
    if r["status"] not in ("REPORTED",): weak.append(f"{r['package']} {r['comparison']} {r['A']} vs {r['B']} [{r['args']}]: {r['status']}: " + "; ".join(r["reason"]))
if expect != "none":
    for pkg in ("native", "jvm"):
        have = sum(1 for r in recs if r["package"] == pkg)
        if have != int(expect): weak.append(f"{pkg}: {have} pair folders present, plan.sh list has {expect} (study incomplete)")
f2 = lambda x: "-" if x is None else f"{x:.3f}"
fa = lambda x: "-" if x is None or x != x else f"{x:.4g}"
md = ["# score: bindings A/B on the released 26.11.1 pair (bindings 2f28a328be, engine a3a5d12457), one laptop compare lane (two pinned cores, see env.txt)\n",
      f"Gating figure per pair: `total` (ingest) or `seconds` (udf, callbacks), ab.py --noise, ABBA, round 0 dropped, n >= {NMIN} clean pairs, B/A > 1 = B costs more. Packages are scored separately. Reported = valid, not weak, and the pair's A/A is clean (CI inside [{BAND[0]}, {BAND[1]}]) or the pair CI lies wholly outside the A/A CI. No difference only if the whole CI is inside the band.\n"]
for pkg in ("native", "jvm"):
    pr = [r for r in recs if r["package"] == pkg]
    if not pr: continue
    md += [f"\n## {pkg}\n", "| comparison | A -> B | args | n | median B/A | 95% CI | A/A CI | median A, B | status | verdict |", "|---|---|---|---|---|---|---|---|---|---|"]
    for r in sorted(pr, key=lambda r: (not r["aa"], r["comparison"], r["A"], r["B"], r["args"])):
        z = aa.get((pkg, r["comparison"])); zc = "-" if r["aa"] or z is None or z["lo"] is None else f"[{z['lo']:.3f}, {z['hi']:.3f}]"
        ci = "-" if r["lo"] is None else f"[{r['lo']:.3f}, {r['hi']:.3f}]"
        md.append(f"| {r['comparison']} | {r['A']} -> {r['B']}{' (A/A)' if r['aa'] else ''} | {r['args']} | {r['n']} | {f2(r['median'])} | {ci} | {zc} | {fa(r['absA'])}, {fa(r['absB'])} s | {r['status']} | {r['verdict'] or '; '.join(r['reason'])} |")
cnt = {k: sum(1 for r in recs if r["status"] == k) for k in ("REPORTED", "WEAK", "INVALID", "NOT REPORTED")}
rep = [r for r in recs if r["status"] == "REPORTED" and not r["aa"]]
md += ["", "## Summary", "", f"Pairs scored {len(recs)}: reported {cnt['REPORTED']} (of which A/A {sum(1 for r in recs if r['aa'] and r['status'] == 'REPORTED')}), WEAK {cnt['WEAK']}, INVALID {cnt['INVALID']}, NOT REPORTED {cnt['NOT REPORTED']}.",
       f"Reported verdicts: B faster {sum(1 for r in rep if r['verdict'] == 'B faster')}, B slower {sum(1 for r in rep if r['verdict'] == 'B slower')}, no difference {sum(1 for r in rep if r['verdict'] == 'no difference')}, not resolved {sum(1 for r in rep if r['verdict'] == 'not resolved')}.", ""]
md.append("**Result: " + (f"{len(weak)} item(s) not reportable (first: " + "; ".join(weak[:4]) + "): rerun, report nothing for them." if weak else "ok (every pair is valid, has >= %d clean pairs and a reportable A/A rule outcome)." % NMIN) + "**")
md.append("ok" if not weak else f"WEAK {len(weak)}")
open(f"{O}/ab-score.md", "w").write("\n".join(md) + "\n"); open(f"{O}/weak.txt", "w").write("".join(w + "\n" for w in weak))
open(f"{O}/ab.txt", "w").write("\n".join(f"== {r['package']} {r['pair']} {r['figure']}\n{r['ab_out']}" for r in recs))
open(f"{O}/ab-score.json", "w").write(json.dumps([{k: v for k, v in r.items() if k != "ab_out"} for r in recs], indent=1) + "\n")
print("\n".join(md)); sys.exit(3 if weak else 0)
