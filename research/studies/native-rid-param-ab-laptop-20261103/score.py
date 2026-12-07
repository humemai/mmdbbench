#!/usr/bin/env python3
"""REMOVE WHEN: the study (README in this folder) is finished and its verdict is posted on ArcadeData/arcadedb-python PR 202 and folded into DECISIONS.
score.py OUTDIR: OUTDIR/ab/rc.<arm>.<k>.{txt,meta} -> per-figure jsonl -> tools/ab.py --noise -> OUTDIR/ab-score.md, ab.txt, weak.txt (exit 3 = weak). Pattern of ../native-save-token-ab-laptop-20261101/score.py.
RULE (README.md, written before any run), ratios B/A, below 1 = the PR is faster:
  SHIP    every headline figure has median B/A <= 0.97 and a 95% CI upper end < 1.00; no target or headline figure has a CI lower end > 1.00; every guard CI inside [0.97, 1.03]; not weak.
  DROP    every headline figure has a CI lower end >= 0.97 (a win under 3% at best), or some headline figure has a CI lower end > 1.00 (slower): close the PR.
  GRAY    anything else on a result that is not weak: rerun on mini or later, up to round 30; the median then decides with the interval quoted.
  WEAK    (exit 3, rerun, never reported) a B/A or A/A figure with < 10 clean pairs; a B/A CI wider than 0.08; more than 1 of the 6 A/A CIs excluding 1.00 or an A/A median outside [0.97, 1.03]; any COLLISION from ab.py.
SECOND RULE (README.md, "Second run, OUT=ab2", written 2026-11-03 before that run), used when basename(OUTDIR) starts with "ab2" or SCORE_RULE=2 (SCORE_RULE=1 forces the first rule); head 3256b013e5, narrowed PR:
  headlines out_edges_us, edge_ends_us, save_us; guards lookup_rid_us, ctl_first_us, ctl_count_us (each B/A CI inside [0.97, 1.03]).
  SHIP    every headline median B/A <= 0.97 and CI upper < 1.00, and every guard inside its band, not weak.
  DROP    some headline CI lower end >= 0.97 (this includes any headline that is slower), or some guard CI outside [0.97, 1.03].
  GRAY    anything else on a result that is not weak: extended to round 30, then the median decides with the interval quoted.
  WEAK    as above."""
import glob, json, os, re, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__))
AB = os.path.join(H, "../../tools/ab.py")
NOISE = os.environ.get("SCORE_NOISE") or os.path.expanduser("~/build-scratch/laptop_noise.jsonl")
O = os.path.abspath(sys.argv[1]); D = os.path.join(O, "ab")
RULE2 = {"1": False, "2": True}.get(os.environ.get("SCORE_RULE", ""), os.path.basename(O).startswith("ab2"))
if RULE2: FIGS = [('lookup_rid_us', 'guard'), ('out_edges_us', 'headline'), ('edge_ends_us', 'headline'), ('save_us', 'headline'), ('ctl_first_us', 'guard'), ('ctl_count_us', 'guard')]
else: FIGS = [('lookup_rid_us', 'headline'), ('out_edges_us', 'headline'), ('edge_ends_us', 'headline'), ('save_us', 'target'), ('ctl_first_us', 'guard'), ('ctl_count_us', 'guard')]
ROLE = dict(FIGS); NAMES = [n for n, _ in FIGS]
runs = {}
for meta in glob.glob(f"{D}/rc.*.meta"):
    p = os.path.basename(meta)[:-5].split(".")
    if len(p) != 3 or not p[2].isdigit(): continue
    arm, k = p[1], int(p[2]); f = meta[:-5] + ".txt"
    if not os.path.exists(f): continue
    t = open(f, errors="replace").read()
    if not re.search(r"^CHECK ok bench\s*$", t, re.M): continue
    runs[(arm, k)] = ({m.group(1): float(m.group(2)) for m in re.finditer(r"^RESULT (\w+) (\S+) \S+", t, re.M)}, json.load(open(meta)))
weak, raw, res, md = [], [], {}, ["# ab.py score: B (PR 202 head %s) against A (main 317ae30), rule %d\n" % ("3256b013e5" if RULE2 else "185ef1f", 2 if RULE2 else 1), "Ratio compared-arm / A, < 1 means faster (us per call). Z = A again (the A/A control).\n",
    "| pair | figure | role | clean pairs | median ratio | 95% CI | ab.py verdict |", "|---|---|---|---|---|---|---|"]
for pair in ("B", "Z"):
    for name in NAMES:
        rows = [{"round": k, "arm": "A" if a == "A" else "B", "value": vals[name], **meta}
                for (a, k), (vals, meta) in sorted(runs.items(), key=lambda kv: (kv[0][1], kv[0][0])) if a in ("A", pair) and name in vals]
        if not rows: continue
        p = f"{D}/fig-{pair}vA-{name}.jsonl"; open(p, "w").write("\n".join(json.dumps(r) for r in rows) + "\n")
        out = subprocess.run([sys.executable, AB, p] + ([] if NOISE == "none" else ["--noise", NOISE]), capture_output=True, text=True).stdout
        raw.append(f"== {pair}vA {name}\n{out}")
        n = int((re.search(r"clean pairs (\d+)", out) or [0, 0])[1])
        med = re.search(r"median ratio B vs A ([\d.]+)  95% CI \[([\d.]+), ([\d.]+)\]", out)
        ver = (re.search(r"VERDICT: (.*)", out) or [0, "none"])[1]
        res[(pair, name)] = (n, float(med.group(1)) if med else None, float(med.group(2)) if med else None, float(med.group(3)) if med else None)
        md.append(f"| {pair}/A | {name} | {ROLE[name]} | {n} | {med.group(1) if med else '-'} | {'[%s, %s]' % (med.group(2), med.group(3)) if med else '-'} | {ver} |")
        if "COLLISION:" in out: weak.append(f"{pair}/A {name}: COLLISION (another timed job overlapped)")
zmiss = 0
for name in NAMES:
    b, z = res.get(("B", name)), res.get(("Z", name))
    if b is None or b[0] < 10: weak.append(f"B/A {name}: {b[0] if b else 0} clean pairs (need 10)")
    elif b[3] - b[2] > 0.08: weak.append(f"B/A {name}: CI wider than 0.08 ([{b[2]}, {b[3]}])")
    if z is None or z[0] < 10: weak.append(f"A/A {name}: {z[0] if z else 0} clean pairs (need 10)")
    else:
        if not (z[2] <= 1.0 <= z[3]): zmiss += 1
        if not (0.97 <= z[1] <= 1.03): weak.append(f"A/A {name}: median {z[1]} outside [0.97, 1.03]")
if zmiss > 1: weak.append(f"A/A: {zmiss} of {len(NAMES)} figures have a CI that excludes 1.00 (more than 1)")
head = [res.get(("B", n)) for n in NAMES if ROLE[n] == "headline"]
ok = all(h and h[1] is not None for h in head)
gray = []
if ok:
    ship = all(h[1] <= 0.97 and h[3] < 1.00 for h in head)
    drop = any(h[2] >= 0.97 for h in head) if RULE2 else (all(h[2] >= 0.97 for h in head) or any(h[2] > 1.00 for h in head))
    for n in NAMES:
        b = res.get(("B", n))
        if not b or b[1] is None: continue
        if ROLE[n] == "target" and b[2] > 1.00: ship = False; gray.append(f"target {n} slower: CI [{b[2]}, {b[3]}]")
        if ROLE[n] == "guard" and not (0.97 <= b[2] and b[3] <= 1.03):
            ship = False; gray.append(f"guard {n} moved: CI [{b[2]}, {b[3]}]")
            if RULE2: drop = True
    verdict = "SHIP" if ship else ("DROP" if drop else "GRAY (" + "; ".join(gray) + ")" if gray else "GRAY")
else:
    verdict = "none"
md += ["", "## Verdict by the rule (generated)", "", "- VERDICT: " + ("none, the result is WEAK (rerun)" if weak else verdict),
       "\n**Result: " + ("WEAK, not reportable (" + "; ".join(weak) + ")." if weak else f"ok (all {len(NAMES)} B/A figures have >= 10 clean pairs and CI width <= 0.08, the A/A control is clean).") + "**"]
open(f"{O}/ab-score.md", "w").write("\n".join(md) + "\n"); open(f"{O}/ab.txt", "w").write("\n".join(raw)); open(f"{O}/weak.txt", "w").write("".join(w + "\n" for w in weak))
print("\n".join(md)); sys.exit(3 if weak else 0)
