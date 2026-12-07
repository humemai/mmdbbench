"""analyze.py KIT_DIR OUT_DIR: apply the rules of README.md (rules 5 to 9) to the stage folders run_ab.sh wrote and print analysis.txt.

REMOVE WHEN: ArcadeData/arcadedb#13762 is closed. Reads OUT_DIR/score.json (score_bisect.py: ratio test/ref with ab.py's 95% interval and
clean pairs per figure and stage) and the run files OUT_DIR/<stage>-jdk<J>/<arm>.<round>.{txt,meta}. Prints the control, the labels, the answer
check, the medians per arm and a markdown table for the comment. Every number comes from the result files; nothing is typed.
"""

import glob
import json
import os
import re
import statistics
import sys

kit, out = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
score_path = os.path.join(out, "score.json")
if not os.path.exists(score_path):
    print("no score.json: nothing scored yet")
    sys.exit(0)
score = json.load(open(score_path))["stages"]

CLAIM = ("cypher-count", "cypher-sum")
ALL = ("cypher-count", "cypher-sum", "cypher-rows", "sql-count")
WANT = 7
CTL_LO, CTL_HI = 0.97, 1.03
HOLD_HI = 0.80
arms = {}
for ln in open(os.path.join(kit, "arms.tsv")):
    if ln.strip() and not ln.startswith("#"):
        p = ln.rstrip("\n").split("\t")
        arms[p[0]] = p[1][:10]


def fig(stage, name):
    st = score.get(stage)
    if not st:
        return None
    for f in st["figures"]:
        if name in f["name"] and f.get("ratio") is not None:
            return f
    return None


def runs(stage, arm):
    """(value per query in microseconds, round) of every finished run of the arm, with the answer text."""
    res = {}
    for p in glob.glob(os.path.join(out, stage, f"{arm}.*.txt")):
        k = int(p.rsplit(".", 2)[1])
        if not os.path.exists(p[:-4] + ".meta"):
            continue
        for ln in open(p, errors="replace"):
            m = re.match(r"RESULT (\S+) median ([0-9.]+) us per query, rows (\d+), last value (\d+)", ln)
            if m:
                res.setdefault(m.group(1), []).append((float(m.group(2)), k, f"rows {m.group(3)}, last value {m.group(4)}"))
    return res


def fmt(f):
    return f"{f['ratio']:.3f} [{f['lo']:.3f}, {f['hi']:.3f}] ({f['n']} clean pairs)"


lines = ["# pr13762-head306a0c70e6-20261204: analysis (made by analyze.py from the result files)", ""]
lines.append("arms: " + ", ".join(f"{a} {c}" for a, c in arms.items()))
lines.append("")
answers_ok = True
verdicts = {}
table = []
for jdk in ("25", "21"):
    sA, sH, sB, sM = (f"aa-j{jdk}-jdk{jdk}", f"hvm-j{jdk}-jdk{jdk}", f"hvb-j{jdk}-jdk{jdk}", f"mvb-j{jdk}-jdk{jdk}")
    lines.append(f"## JDK {jdk}")
    # answers: one value per figure over every run of every arm of every stage of this JDK
    seen = {}
    for st in (sA, sH, sB, sM):
        for arm in arms:
            for name, vs in runs(st, arm).items():
                for _, _, ans in vs:
                    seen.setdefault(name, set()).add(ans)
    for name in ALL:
        if len(seen.get(name, ())) > 1:
            answers_ok = False
    lines.append("answers (rows, last value) per figure over all runs: " + "; ".join(f"{n}: {sorted(seen.get(n, []))}" for n in ALL))
    # control
    ctl_ok = True
    ctl_note = []
    for name in CLAIM:
        f = fig(sA, name)
        if f is None or f["n"] < WANT:
            ctl_ok = False
            ctl_note.append(f"{name}: " + ("not scored" if f is None else f"only {f['n']} clean pairs"))
            continue
        good = CTL_LO <= f["ratio"] <= CTL_HI and f["lo"] <= 1.0 <= f["hi"]
        ctl_ok = ctl_ok and good
        ctl_note.append(f"{name}: {fmt(f)} " + ("ok" if good else "OUTSIDE the rule"))
    lines.append("A/A control (main against the same jar, rule: median in [0.97, 1.03], interval holds 1.0, >= 7 clean pairs): "
                 + ("VALID" if ctl_ok else "INVALID") + " | " + "; ".join(ctl_note))
    for nm, st in (("A/A control, other figures", sA),):
        extra = [f"{n}: {fmt(f)}" for n in ALL if n not in CLAIM and (f := fig(st, n))]
        if extra:
            lines.append(f"{nm} (information): " + "; ".join(extra))
    # claim stages
    for title, st in (("head against main (the claim)", sH), ("head against the first base 185333f068", sB), ("main against the first base (context)", sM)):
        parts = [f"{n}: {fmt(f)}" for n in ALL if (f := fig(st, n))]
        lines.append(f"{title}: " + ("; ".join(parts) if parts else "not run"))
    # label of the claim
    fh = [fig(sH, n) for n in CLAIM]
    if not ctl_ok:
        label = "NO READING (the A/A control is invalid)"
    elif any(f is None or f["n"] < WANT for f in fh):
        label = "NOT READ (fewer than 7 clean pairs)"
    elif all(f["hi"] < HOLD_HI for f in fh):
        label = "HOLDS (both intervals end below 0.80)"
    elif all(f["hi"] < 1.0 for f in fh):
        label = "REDUCED (both intervals end below 1.0, one reaches 0.80 or more)"
    else:
        label = "NOT SHOWN (an interval reaches 1.0 or more)"
    verdicts[jdk] = label
    lines.append(f"label JDK {jdk}: {label}")
    # medians per arm (rounds 1 and later, runs ab.py may have dropped included): information
    med = {}
    for st, arm_names in ((sH, ("main", "head")), (sB, ("base0", "head")), (sM, ("base0", "main"))):
        for arm in arm_names:
            for name, vs in runs(st, arm).items():
                v = [x for x, k, _ in vs if k > 0]
                if v:
                    med[(st, arm, name)] = (statistics.median(v), min(v), max(v), len(v))
    for st, arm_names in ((sH, ("main", "head")), (sB, ("base0", "head"))):
        for arm in arm_names:
            row = [f"{n} {med[(st, arm, n)][0]:.1f} ({med[(st, arm, n)][1]:.1f}..{med[(st, arm, n)][2]:.1f}, n={med[(st, arm, n)][3]})" for n in ALL if (st, arm, n) in med]
            if row:
                lines.append(f"microseconds per query, {st} {arm}: " + "; ".join(row))
    thr = 0
    for p in glob.glob(os.path.join(out, f"*-jdk{jdk}", "*.meta")):
        try:
            thr += int(json.load(open(p)).get("throttle_ms", 0) or 0)
        except (ValueError, OSError):
            pass
    lines.append(f"core throttle over all finished runs of this JDK: {thr} ms")
    lines.append("")
    # comment table rows: head over main, head over first base
    for n, tag in (("cypher-count", "openCypher `count(*)`"), ("cypher-sum", "openCypher `sum(v.b)`"), ("cypher-rows", "openCypher `RETURN v.a`"), ("sql-count", "SQL `count(*)`")):
        a, b = fig(sH, n), fig(sB, n)
        mh, mm, mb = med.get((sH, "head", n)), med.get((sH, "main", n)), med.get((sB, "base0", n))
        if a and b and mh and mm and mb:
            table.append(f"| {tag} | {jdk} | {mm[0]:.1f} | {mh[0]:.1f} | {a['ratio']:.2f} [{a['lo']:.2f}, {a['hi']:.2f}] | {mb[0]:.1f} | {b['ratio']:.2f} [{b['lo']:.2f}, {b['hi']:.2f}] |")

lines.append("## Validity")
lines.append("answers identical in every run of every arm: " + ("yes" if answers_ok else "NO, INVALID (read before any timing)"))
lines.append("labels: " + "; ".join(f"JDK {j}: {v}" for j, v in verdicts.items()))
lines.append("")
lines.append("## Table for the comment (microseconds per query, medians of rounds 1 and later; ratios are ab.py's median of paired ratios with the 95% interval)")
lines.append("")
lines.append("| query | JDK | main (µs) | head (µs) | head / main | first base (µs) | head / first base |")
lines.append("|---|---:|---:|---:|---|---:|---|")
lines += table
print("\n".join(lines))
