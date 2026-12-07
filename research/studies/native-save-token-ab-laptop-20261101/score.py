#!/usr/bin/env python3
"""REMOVE WHEN: the native-save-token-ab-laptop study (README in this folder) is finished and its verdict is posted on the ArcadeData/arcadedb-python issue and PR of the save() lost-update fix and folded into DECISIONS.
score.py OUTDIR: turns OUTDIR/ab/rc.<arm>.<k>.{txt,meta} into per-figure rounds jsonl, runs tools/ab.py --noise on each, writes OUTDIR/ab-score.md (the tables and the verdict by the README rule), OUTDIR/ab.txt (every ab.py output,
'== <pair> <figure>' blocks: night_score.sh reads it) and OUTDIR/weak.txt (one line per weakness; empty = not weak, exit 3 = weak). Pattern of ../native-point-read-ab-laptop-20261030/score.py.
The default arm is always labelled A in ab.py's input, the compared arm B (ab.py: ratio second/first = B/A, < 1 = the compared arm is faster). Pairs per figure: B (wheel of aabcbb1) vs A (wheel of main), and Z (A again) vs A = the A/A control.
Figures: 12 record figures (6 reads x small, medium) and 2 controls (proj10k small, medium: projection rows carry no record meta, so no token).
RULE (README.md, written before any timed run):
  SHIP        every record figure has median B/A <= 1.03 and a 95% CI upper end < 1.05, and the result is not weak, and no control is moved (control B/A CI inside [0.97, 1.03]).
  REDESIGN    some record figure has a CI LOWER end > 1.05 (the token costs more than 5% there, surely): compute the token lazily (at modify(), not on every read).
  GRAY        anything else on a result that is not weak (a record figure with median > 1.03 or an upper end >= 1.05 but a lower end <= 1.05, or a moved control): the token is not shipped as is; rerun on mini or to the cap, then the median decides (> 1.03 = redesign).
  WEAK        (exit 3, rerun, never reported) a B/A figure with < 10 clean pairs or a CI wider than 0.08; an A/A figure with < 10 clean pairs; more than 2 of the 14 A/A CIs excluding 1.00 (14 comparisons: one or two chance misses are expected) or an A/A median outside [0.97, 1.03]; a COLLISION.
SAVE FIGURES (second run, OUT=ab2; on when OUTDIR/arms.txt has the line "save figures: yes"; README "Second run, OUT=ab2"): save_small_us and save_medium_us are scored apart from the reads, with 16 figures instead of 14 in the WEAK rules.
  save path   ACCEPTABLE when both save figures have median B/A <= 1.5 and a 95% CI upper end < 1.6; otherwise GRAY for the save path (the PR stays draft; the save cost is discussed on the PR before any merge). WEAK as above (>= 10 clean pairs, CI width <= 0.08, A/A clean).
  verdict     one line with both parts: reads (SHIP / REDESIGN / GRAY, as the first run) and save path (ACCEPTABLE / GRAY); WEAK overrides both.
Arm labels come from OUTDIR/arms.txt ("label B: ..." lines, else "arm B: wheel of <x>"), never from this file."""
import glob, json, os, re, subprocess, sys

H = os.path.dirname(os.path.abspath(__file__))
AB = os.path.join(H, "../../tools/ab.py")
NOISE = os.environ.get("SCORE_NOISE") or os.path.expanduser("~/build-scratch/laptop_noise.jsonl")  # SCORE_NOISE=none: tests with synthetic rounds only
O = os.path.abspath(sys.argv[1]); D = os.path.join(O, "ab")
READS = ["lookup_rid", "lookup_key", "first", "select10k", "expand2", "cypher2"]
RECORD = [f"{r}_{s}_us" for s in ("small", "medium") for r in READS]
CONTROL = [f"proj10k_{s}_us" for s in ("small", "medium")]
SAVE_OF = lambda: os.path.exists(os.path.join(O, "arms.txt")) and re.search(r"^save figures: yes", open(os.path.join(O, "arms.txt"), errors="replace").read(), re.M) is not None
SAVEMODE = SAVE_OF()
SAVE = ["save_small_us", "save_medium_us"] if SAVEMODE else []
FIGS = RECORD + CONTROL + SAVE
NFIG = len(FIGS)


def arm_label(arm, default):
    t = open(os.path.join(O, "arms.txt"), errors="replace").read() if os.path.exists(os.path.join(O, "arms.txt")) else ""
    m = re.search(rf"^label {arm}: (.+)$", t, re.M) or re.search(rf"^arm {arm}: wheel of (\S+)", t, re.M)
    return m.group(1).strip() if m else default


LAB_A, LAB_B, LAB_Z = arm_label("A", "A"), arm_label("B", "B"), arm_label("Z", "A again")
runs = {}  # (arm, k) -> (values, meta)
for meta in glob.glob(f"{D}/rc.*.meta"):
    p = os.path.basename(meta)[:-5].split(".")
    if len(p) != 3 or not p[2].isdigit():
        continue
    arm, k = p[1], int(p[2]); f = meta[:-5] + ".txt"
    if not os.path.exists(f):
        continue
    t = open(f, errors="replace").read()
    if not re.search(r"^CHECK ok readcost\s*$", t, re.M) or (SAVEMODE and not re.search(r"^CHECK ok savecost\s*$", t, re.M)):
        continue
    runs[(arm, k)] = ({m.group(1): float(m.group(2)) for m in re.finditer(r"^RESULT (\w+) (\S+) \S+", t, re.M)}, json.load(open(meta)))
weak, raw, res = [], [], {}  # res[(pair, figure)] = (clean pairs, median, lo, hi, collision)
md = [f"# ab.py score: {LAB_B} against {LAB_A}" + (" (reads and save())" if SAVEMODE else " (reads)") + "\n",
      "ab.py --noise, ABBA, round 0 dropped. Ratio compared-arm / A, < 1 means the compared arm is faster (us per operation; select10k and proj10k: per query of 10,000 rows; save: per lookup + modify + set + save). The Z rows are the A/A control (A again). record = reads of record rows; control = projection rows; save = save() of a saved record.\n",
      "| pair | figure | role | clean pairs | median ratio | 95% CI | ab.py verdict |", "|---|---|---|---|---|---|---|"]
for pair, label in (("B", f"B ({LAB_B}) / A ({LAB_A})"), ("Z", f"Z ({LAB_Z}) / A: A/A")):
    for name in FIGS:
        rows = [{"round": k, "arm": "A" if a == "A" else "B", "value": vals[name], **meta}
                for (a, k), (vals, meta) in sorted(runs.items(), key=lambda kv: (kv[0][1], kv[0][0])) if a in ("A", pair) and name in vals]
        if not rows:
            continue
        p = f"{D}/fig-{pair}vA-{name}.jsonl"; open(p, "w").write("\n".join(json.dumps(r) for r in rows) + "\n")
        out = subprocess.run([sys.executable, AB, p] + ([] if NOISE == "none" else ["--noise", NOISE]), capture_output=True, text=True).stdout
        raw.append(f"== {label} {name}\n{out}")
        n = int((re.search(r"clean pairs (\d+)", out) or [0, 0])[1])
        med = re.search(r"median ratio B vs A ([\d.]+)  95% CI \[([\d.]+), ([\d.]+)\]", out)
        ver = (re.search(r"VERDICT: (.*)", out) or [0, "none"])[1]; coll = "COLLISION:" in out
        res[(pair, name)] = (n, float(med.group(1)) if med else None, float(med.group(2)) if med else None, float(med.group(3)) if med else None, coll)
        md.append(f"| {label} | {name} | {'record' if name in RECORD else 'control' if name in CONTROL else 'save'} | {n} | {med.group(1) if med else '-'} | {'[%s, %s]' % (med.group(2), med.group(3)) if med else '-'} | {ver} |")
        if coll:
            weak.append(f"{label} {name}: COLLISION (another timed job overlapped; tools/ab.py)")
redesign, gray, savegray = [], [], []
zmiss = 0
for name in FIGS:
    b, z = res.get(("B", name)), res.get(("Z", name))
    if b is None or b[0] < 10:
        weak.append(f"B/A {name}: {b[0] if b else 0} clean pairs (need 10)")
    elif b[3] - b[2] > 0.08:
        weak.append(f"B/A {name}: CI wider than 0.08 ([{b[2]}, {b[3]}])")
    if z is None or z[0] < 10:
        weak.append(f"A/A {name}: {z[0] if z else 0} clean pairs (need 10)")
    elif not (z[2] <= 1.0 <= z[3]):
        zmiss += 1
        if not (0.97 <= z[1] <= 1.03):
            weak.append(f"A/A {name}: median {z[1]} outside [0.97, 1.03] (arm position or machine bias)")
    if b and b[2] is not None:
        if name in SAVE:
            if not (b[1] <= 1.5 and b[3] < 1.6):
                savegray.append(f"{name}: median {b[1]}, CI [{b[2]}, {b[3]}]")
        elif name in RECORD:
            if b[2] > 1.05:
                redesign.append(f"{name}: CI [{b[2]}, {b[3]}], lower end above 1.05")
            elif not (b[1] <= 1.03 and b[3] < 1.05):
                gray.append(f"{name}: median {b[1]}, CI [{b[2]}, {b[3]}]")
        elif not (0.97 <= b[2] and b[3] <= 1.03):
            gray.append(f"control {name} moved: CI [{b[2]}, {b[3]}] is not inside [0.97, 1.03]")
if zmiss > 2:
    weak.append(f"A/A: {zmiss} of {NFIG} figures have a CI that excludes 1.00 (more than 2)")
md += ["", "## Verdict by the rule (generated)", "",
       "Rule (README.md, written before any timed run): reads: SHIP when every record figure has median B/A <= 1.03 and a CI upper end < 1.05 and no control moved (CI inside [0.97, 1.03]); REDESIGN when a record figure has a CI lower end > 1.05; GRAY otherwise (rerun on mini or to the cap, then the median decides); " +
       ("save path: ACCEPTABLE when both save figures have median B/A <= 1.5 and a CI upper end < 1.6, otherwise GRAY (the PR stays draft, the save cost is discussed on it before any merge); " if SAVEMODE else "") + "a weak result is rerun, never reported.", ""]
reads = "**REDESIGN** (" + "; ".join(redesign) + ")" if redesign else "**GRAY, not shipped as is** (" + "; ".join(gray) + ")" if gray else "**SHIP**"
if weak:
    md.append("- VERDICT: none, the result is WEAK (rerun)")
elif SAVEMODE:
    save = "**GRAY** (" + "; ".join(savegray) + ")" if savegray else "**ACCEPTABLE**"
    md.append(f"- VERDICT: reads {reads}; save path {save}")
else:
    md.append("- VERDICT: " + reads)
md.append("\n**Result: " + ("WEAK, not reportable (" + "; ".join(weak) + ")." if weak else f"ok (all {NFIG} B/A figures have >= 10 clean pairs and CI width <= 0.08, the A/A control is clean).") + "**")
open(f"{O}/ab-score.md", "w").write("\n".join(md) + "\n"); open(f"{O}/ab.txt", "w").write("\n".join(raw)); open(f"{O}/weak.txt", "w").write("".join(w + "\n" for w in weak))
print("\n".join(md))
sys.exit(3 if weak else 0)
