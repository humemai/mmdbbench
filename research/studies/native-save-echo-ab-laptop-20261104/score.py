#!/usr/bin/env python3
"""REMOVE WHEN: the native-save-echo-ab-laptop-20261104 study is finished and its verdict is posted on ArcadeData/arcadedb-python issue 245 / PR 246. score.py OUTDIR: OUTDIR/ab/sve.<arm>.<k>.{txt,meta} -> per-figure rounds jsonl -> tools/ab.py --noise
-> OUTDIR/ab-score.md (tables + the verdict by the README rule), OUTDIR/ab.txt (every ab.py output), OUTDIR/weak.txt (one line per problem, prefixed INVALID: or WEAK:; empty = clean). Pattern of ../native-gc-ingest-ab-laptop-20261104/score.py.
Pairs: B (PR 246) vs A, Z (A again) vs A = the A/A control. Ratio compared arm / shipped arm (A): < 1 = the compared arm is faster. RULE (README.md, DECISIONS #240 point 3, pre-written):
  gating: save_us and save_medium_us (CI upper end < 1.00 on BOTH: the intersection rule); controls: insert_save_us, insert_save_medium_us, ctl_first_us (CI inside [0.97, 1.03]); info: save_vec_us (reported, never decides).
  SHIP only if both gating figures pass and every control is inside its band; DROP if a gating CI lower end is > 1.00 (clearly slower); otherwise GRAY. GRAY is final (README: no confirmatory rerun).
INVALID (exit 4, no top-up, rerun the whole study, report nothing): an A/A (Z/A) median outside [0.97, 1.03], more than one of the five A/A CIs (>= 10 pairs) excluding 1.00, a COLLISION, an arm-identity failure in any run output.
WEAK (exit 3, top-up rounds up to the cap, then rerun, report nothing): a gating or control figure of B with < 10 clean pairs, a gating CI wider than 0.08, a control CI wider than 0.08, an A/A figure with < 10 clean pairs. Exit 0 otherwise."""
import glob, json, os, re, statistics, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); AB = os.path.join(H, "../../tools/ab.py"); NOISE = os.environ.get("SCORE_NOISE") or os.path.expanduser("~/build-scratch/laptop_noise.jsonl")  # SCORE_NOISE=none: synthetic rounds only
O = os.path.abspath(sys.argv[1]); D = os.path.join(O, "ab"); PAIRS = [("B", "PR 246"), ("Z", "A/A")]
GATING = ["save_us", "save_medium_us"]; CONTROLS = ["insert_save_us", "insert_save_medium_us", "ctl_first_us"]; INFO = ["save_vec_us"]
ROLE = {**{n: "gating" for n in GATING}, **{n: "control" for n in CONTROLS}, **{n: "info" for n in INFO}}
RATIO_FIG = GATING + CONTROLS + INFO
BAR, BAND, WIDTH = 1.00, (0.97, 1.03), 0.08
runs, bad = {}, []
for meta in glob.glob(f"{D}/*.meta"):
    p = os.path.basename(meta)[:-5].split(".")
    if len(p) != 3 or not p[2].isdigit(): continue
    arm, k = p[1], int(p[2]); f = meta[:-5] + ".txt"
    if not os.path.exists(f): continue
    t = open(f, errors="replace").read()
    if re.search(r"^INFO FAILED \S+: ", t, re.M): bad.append(f"arm-identity or behaviour failure in {os.path.basename(f)}")
    if not re.search(r"^CHECK ok nativesave\s*$", t, re.M): continue
    runs[(arm, k)] = ({m.group(1): float(m.group(2)) for m in re.finditer(r"^RESULT (\w+) (\S+) \S+", t, re.M)}, json.load(open(meta)))
invalid = list(sorted(set(bad))); weak, raw, res = [], [], {}
if not runs: weak.append("no finished run with CHECK ok")
md = ["# ab.py score: native save() merges the changed values only (PR 246) vs main + PR 194\n",
      "ab.py --noise, ABBA, round 0 dropped. Ratio compared arm / shipped arm (A): < 1 means the compared arm is faster. Z rows = the A/A control (A again). Roles: gating = save_us (the #202 figure) and save_medium_us (the #194 workload: 20 properties and a 768-float vector, one property changed); controls = the insert saves (the insert reply is untouched) and a point read; info = save_vec_us (the changed property is the vector itself).\n",
      "| compared arm | figure | role | clean pairs | median ratio | 95% CI | verdict |", "|---|---|---|---|---|---|---|"]
for arm, label in PAIRS:
    for name in RATIO_FIG:
        rows = [{"round": k, "arm": "A" if a == "A" else "B", "value": vals[name], **meta} for (a, k), (vals, meta) in sorted(runs.items(), key=lambda kv: (kv[0][1], kv[0][0])) if a in ("A", arm) and name in vals]
        if not rows: continue
        p = f"{D}/fig-{arm}vA-{name}.jsonl"; open(p, "w").write("\n".join(json.dumps(r) for r in rows) + "\n")
        out = subprocess.run([sys.executable, AB, p] + ([] if NOISE == "none" else ["--noise", NOISE]), capture_output=True, text=True).stdout
        raw.append(f"== native {arm} vs A ({label}) {name}\n{out}")
        n = int((re.search(r"clean pairs (\d+)", out) or [0, 0])[1]); med = re.search(r"median ratio B vs A ([\d.]+)  95% CI \[([\d.]+), ([\d.]+)\]", out)
        ver = (re.search(r"VERDICT: (.*)", out) or [0, "none"])[1]; coll = "COLLISION:" in out
        res[(arm, name)] = (n, float(med.group(1)) if med else None, float(med.group(2)) if med else None, float(med.group(3)) if med else None, coll)
        md.append(f"| {arm} ({label}) | {name} | {ROLE[name]} | {n} | {med.group(1) if med else '-'} | {'[%s, %s]' % (med.group(2), med.group(3)) if med else '-'} | {ver} |")
        if coll: invalid.append(f"{arm} {name}: COLLISION (another timed job overlapped; tools/ab.py)")
def val(arm, name, kmin=1):
    v = [vals[name] for (a, k), (vals, _) in runs.items() if a == arm and k >= kmin and name in vals]
    return (statistics.median(v), min(v), max(v), len(v)) if v else None
fmt = lambda m, d=1: "n/a" if m is None else f"{m[0]:.{d}f} [{m[1]:.{d}f}-{m[2]:.{d}f}]"
md += ["", "## Raw medians per arm in us per call (rounds >= 1; min-max in brackets)", "", "| arm | runs | " + " | ".join(RATIO_FIG) + " |", "|---|---|" + "---|" * len(RATIO_FIG)]
for arm in "ABZ":
    m0 = val(arm, GATING[0])
    if m0 is None: continue
    md.append(f"| {arm} | {m0[3]} | " + " | ".join(fmt(val(arm, n)) for n in RATIO_FIG) + " |")
def inside_one(r): return bool(r and r[0] >= 10 and r[2] is not None and r[2] <= 1.0 <= r[3])
excl = 0
for nm in GATING + CONTROLS:
    r = res.get(("Z", nm))
    if r is None or r[0] < 10: weak.append(f"A/A control ({nm}): {r[0] if r else 0} clean pairs (need 10)")
    else:
        if r[1] is not None and not (0.97 <= r[1] <= 1.03): invalid.append(f"A/A control ({nm}) median {r[1]} outside [0.97, 1.03]")
        if not inside_one(r): excl += 1
if excl > 1: invalid.append(f"A/A control: {excl} of 5 CIs exclude 1.00 (at most 1 allowed: the arms' positions or the machine bias the ratio)")
for nm in GATING + CONTROLS:
    r = res.get(("B", nm))
    if r is None or r[0] < 10 or r[2] is None: weak.append(f"PR 246 {nm}: {r[0] if r else 0} clean pairs (need 10)")
    elif r[3] - r[2] > WIDTH: weak.append(f"PR 246 {nm}: CI wider than {WIDTH} ([{r[2]}, {r[3]}])")
g = [res.get(("B", n)) for n in GATING]; c = [res.get(("B", n)) for n in CONTROLS]
have = all(x and x[2] is not None for x in g + c)
gate_pass = [bool(x and x[0] >= 10 and x[3] < BAR) for x in g]
ctl_pass = [bool(x and x[0] >= 10 and x[2] is not None and BAND[0] <= x[2] and x[3] <= BAND[1]) for x in c]
ship = all(gate_pass) and all(ctl_pass)
drop = bool(have and any(x[2] > BAR for x in g))
verdict = "SHIP" if ship else ("DROP" if drop else "GRAY")
noeff = bool(have and all(BAND[0] <= x[2] and x[3] <= BAND[1] for x in g))
cf = lambda r: "-" if not r or r[2] is None else "[%.3f, %.3f]" % (r[2], r[3])
yn = lambda b: "pass" if b else "FAIL"
aa = "; ".join(f"{n} {cf(res.get(('Z', n)))}" for n in GATING + CONTROLS)
md += ["", "## Verdict by the rule (generated)", "",
       f"Rule (README.md, written before any timed run): SHIP only if the CI upper end of B/A is < {BAR:.2f} on BOTH gating figures ({', '.join(GATING)}) and every control ({', '.join(CONTROLS)}) has its CI inside [{BAND[0]}, {BAND[1]}]; "
       f"DROP if a gating CI lower end is > {BAR:.2f}; otherwise GRAY (final, no rerun). INVALID or WEAK: nothing is reported.", "",
       "| gate | figure | role | CI | result |", "|---|---|---|---|---|"]
for n, x, p_ in zip(GATING, g, gate_pass): md.append(f"| 1 | {n} | gating | {cf(x)} ({x[0] if x else 0} pairs) | {yn(p_)} |")
for n, x, p_ in zip(CONTROLS, c, ctl_pass): md.append(f"| 2 | {n} | control | {cf(x)} ({x[0] if x else 0} pairs) | {yn(p_)} |")
md += [f"| A/A | Z/A | check | {aa} | {'clean' if not [i for i in invalid if i.startswith('A/A')] else 'NOT clean'} |", ""]
note = ""
if verdict == "GRAY" and noeff: note = " (no effect: both gating CIs lie inside the equivalence band [0.97, 1.03])"
if verdict == "GRAY" and have and not all(ctl_pass): note += " (a control moved: " + ", ".join(n for n, p_ in zip(CONTROLS, ctl_pass) if not p_) + ")"
action = {"SHIP": "ship: PR 246 leaves draft after #194 merges (retarget to main), merge on green, a DECISIONS line (DECISIONS #239)",
          "DROP": "do not ship: close PR 246 and issue 245 with the measurements, DECISIONS line",
          "GRAY": "do not ship: speed is the only motive (DECISIONS #239), the code stays as #194 has it, close PR 246 with the measurements; GRAY is final"}[verdict]
status = "INVALID" if invalid else ("WEAK" if weak else "ok")
md += [f"**Verdict: {verdict}**{note}; action: {action}" + (" (not reportable while " + status + ")" if status != "ok" else ""), "",
       "**Result: " + (("INVALID, nothing reportable, rerun the whole study (" + "; ".join(invalid + weak) + ").") if invalid else ("WEAK, not reportable (" + "; ".join(weak) + ").") if weak else "ok (every gating and control figure has >= 10 clean pairs, the widths are within the rule, the A/A control is clean).") + "**"]
open(f"{O}/ab-score.md", "w").write("\n".join(md) + "\n"); open(f"{O}/ab.txt", "w").write("\n".join(raw))
open(f"{O}/weak.txt", "w").write("".join("INVALID: " + x + "\n" for x in invalid) + "".join("WEAK: " + x + "\n" for x in weak))
print("\n".join(md)); sys.exit(4 if invalid else (3 if weak else 0))
