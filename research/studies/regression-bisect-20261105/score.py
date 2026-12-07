#!/usr/bin/env python3
"""score.py: per-point verdicts of the bisect of the two regressions of regression-sweep-07c0cc742b-laptop-20261105
(REMOVE WHEN: this folder is deleted). The rules are the ones the README pre-registers; nothing here is tuned after a run.
  score.py minclean AB_VERDICTS_LOG     smallest "clean pairs" over the figures in the log (0 when none); run_ab.sh's top-up loop reads it
  score.py score STUDY_DIR OUT_DIR      writes OUT_DIR/verdict.tsv and OUT_DIR/SUMMARY.md; prints one line per gating figure
  score.py table STUDY_DIR              one line per OUT folder found in points.tsv order (lookup and vector verdict side by side)
  score.py selftest                     synthetic logs: parsing, classification, A/A validity
Ratio is B/A (all figures are lower-is-better): above 1 the point is slower than A.
Per gating figure and point: slow = clean pairs >= 10, no collision, CI lower end > 1.05 (like B of the sweep); fast = same, CI upper end < 1.05 (like A);
unclear = anything else with >= 10 clean pairs; WEAK = < 10 clean pairs, a COLLISION or VERDICT: WEAK line, or no data (rerun, never reported)."""
import os
import re
import sys
import tempfile

THR = 1.05
MIN_PAIRS = 10
GATING = [("lookup", "watch-lookup-jdk25", "Cypher lookup warm median latency"), ("vector", "watch-vector-jdk25", "vector search top-<N> p<N>")]
CONTROLS = [("lookup-sql", "watch-lookup-jdk25", "SQL lookup warm median latency")]
INFO = [("lookup-first", "watch-lookup-jdk25", "Cypher lookup first pass"), ("lookup-passes", "watch-lookup-jdk25", "Cypher lookup warm passes median"),
        ("vector-total", "watch-vector-jdk25", "vector search top-<N> total of"), ("vector-build", "watch-vector-jdk25", "vector index build")]
CONTROL_BAND = (0.95, 1.05)            # control median must stay inside (SQL point lookup is not the regressed path; sweep: 0.980)
AA_BAND = {"lookup": (0.97, 1.03), "vector": (0.88, 1.12)}   # A/A: gating CI must lie inside (sweep half-widths: lookup 0.02, vector 0.13 at 10 pairs)


def parse(log):
    figs, cur = [], None
    try:
        lines = open(log, errors="replace").read().splitlines()
    except OSError:
        return figs
    for l in lines:
        if l.startswith("== "):
            cur = {"name": l[3:], "n": 0, "ratio": None, "lo": None, "hi": None, "weak": False}
            figs.append(cur)
        elif cur is not None:
            m = re.match(r"clean pairs (\d+)", l)
            if m:
                cur["n"] = int(m.group(1))
            m = re.match(r"median ratio B vs A ([\d.]+)\s+95% CI \[([\d.]+), ([\d.]+)\]", l)
            if m:
                cur["ratio"], cur["lo"], cur["hi"] = float(m.group(1)), float(m.group(2)), float(m.group(3))
            if l.startswith("COLLISION:") or l.startswith("VERDICT: WEAK"):
                cur["weak"] = True
    return figs


def classify(f):
    if f is None or f["n"] < MIN_PAIRS or f["weak"] or f["ratio"] is None:
        return "WEAK"
    if f["lo"] > THR:
        return "slow"
    if f["hi"] < THR:
        return "fast"
    return "unclear"


def pick(figs, needle):
    hit = [f for f in figs if needle in f["name"]]
    return hit[0] if hit else None


def aa_valid(role, f):
    if f is None or f["ratio"] is None or f["n"] < MIN_PAIRS or f["weak"]:
        return False
    lo, hi = AA_BAND[role]
    return lo <= f["lo"] and f["hi"] <= hi


def fmt(f):
    if f is None or f["ratio"] is None:
        return "no data"
    return f"{f['ratio']:.3f} [{f['lo']:.3f}, {f['hi']:.3f}] ({f['n']} pairs)"


def evaluate(out):
    """rows: (role, figure label, fig dict or None, class); plus the A/A validity when out is the aa folder"""
    rows = []
    cache = {}
    for kind, specs in (("gating", GATING), ("control", CONTROLS), ("info", INFO)):
        for label, sub, needle in specs:
            if sub not in cache:
                cache[sub] = parse(os.path.join(out, sub, "ab-verdicts.log"))
            f = pick(cache[sub], needle)
            if kind == "gating":
                cls = classify(f)
            elif kind == "control":
                cls = "WEAK" if (f is None or f["ratio"] is None or f["n"] < MIN_PAIRS) else ("in-band" if CONTROL_BAND[0] <= f["ratio"] <= CONTROL_BAND[1] else "MOVED")
            else:
                cls = "info"
            rows.append((kind, label, f, cls))
    return rows


def score(study, out):
    point = os.path.basename(out)
    rows = evaluate(out)
    pt = re.sub(r"-r\d*$", "", point)
    with open(os.path.join(out, "verdict.tsv"), "w") as fh:
        fh.write("point\trole\tfigure\tclean_pairs\tratio\tlo\thi\tclass\n")
        for kind, label, f, cls in rows:
            fh.write("\t".join([point, kind, label, str(f["n"] if f else 0)] + ([f"{f['ratio']}", f"{f['lo']}", f"{f['hi']}"] if f and f["ratio"] is not None else ["", "", ""]) + [cls]) + "\n")
    s = [f"# Bisect point {point} (A = 888b83c926 against {pt})", "",
         "Ratio is B/A on every figure (lower-is-better): above 1 the point is slower than A. Generated by score.py from ab-verdicts.log; rules in ../README.md.", "",
         "| role | figure | clean pairs | ratio B/A [95% CI] | class |", "|---|---|---|---|---|"]
    for kind, label, f, cls in rows:
        s.append(f"| {kind} | {label} | {f['n'] if f else 0} | {fmt(f)} | {cls} |")
    if pt == "aa":
        ok = {role: aa_valid(role, f) for role, (_, _, _), (_, _, f, _) in zip(("lookup", "vector"), GATING, [r for r in rows if r[0] == "gating"])}
        verdict = "VALID" if all(ok.values()) else "INVALID (rerun, report nothing)"
        s += ["", f"A/A validity: {verdict}. Rule: lookup CI inside {AA_BAND['lookup']}, vector CI inside {AA_BAND['vector']}, each with >= {MIN_PAIRS} clean pairs and no collision. Per figure: {ok}."]
    s.append("")
    open(os.path.join(out, "SUMMARY.md"), "w").write("\n".join(s))
    for kind, label, f, cls in rows:
        if kind != "info":
            print(f"{point} {label}: {cls} {fmt(f)}")
    return 0


def table(study):
    pts = [l.split("\t")[0] for l in open(os.path.join(study, "points.tsv")) if l.strip() and not l.startswith("#") and not l.startswith("id\t")]
    for d in sorted(os.listdir(study)):
        if not os.path.isdir(os.path.join(study, d)) or re.sub(r"-r\d*$", "", d) not in pts:
            continue
        rows = evaluate(os.path.join(study, d))
        g = {label: (f, cls) for kind, label, f, cls in rows if kind == "gating"}
        print(f"{d:10s} lookup {g['lookup'][1]:8s} {fmt(g['lookup'][0]):40s} vector {g['vector'][1]:8s} {fmt(g['vector'][0])}")
    return 0


def synth(name, n, ratio, lo, hi, extra=""):
    return f"== ('RESULT {name} #0', 0, 'ms')\n{extra}clean pairs {n}, dropped 0 []\nmedian ratio B vs A {ratio:.3f}  95% CI [{lo:.3f}, {hi:.3f}]  (>1 = B worse)\nsign test: x\nVERDICT: y\n"


def selftest():
    with tempfile.TemporaryDirectory() as t:
        os.makedirs(os.path.join(t, "watch-lookup-jdk25"))
        os.makedirs(os.path.join(t, "watch-vector-jdk25"))
        open(os.path.join(t, "watch-lookup-jdk25", "ab-verdicts.log"), "w").write(
            synth("Cypher lookup first pass <N> ms", 12, 1.158, 1.081, 1.262) + synth("Cypher lookup warm median latency <N> us", 12, 1.127, 1.110, 1.147)
            + synth("SQL lookup warm median latency <N> us", 12, 0.980, 0.974, 0.991))
        open(os.path.join(t, "watch-vector-jdk25", "ab-verdicts.log"), "w").write(
            synth("vector index build <N> ms", 10, 0.96, 0.94, 0.98) + synth("vector search top-<N> p<N> <N> ms", 10, 1.246, 1.109, 1.377)
            + synth("vector search top-<N> total of <N> <N> ms", 10, 1.245, 1.159, 1.395))
        rows = {label: cls for kind, label, f, cls in evaluate(t)}
        assert rows["lookup"] == "slow" and rows["vector"] == "slow", rows
        assert rows["lookup-sql"] == "in-band" and rows["vector-build"] == "info", rows
        assert parse(os.path.join(t, "watch-lookup-jdk25", "ab-verdicts.log"))[1]["n"] == 12
        # fast, unclear, weak, collision
        assert classify({"n": 12, "weak": False, "ratio": 1.00, "lo": 0.99, "hi": 1.04}) == "fast"
        assert classify({"n": 12, "weak": False, "ratio": 1.05, "lo": 1.03, "hi": 1.08}) == "unclear"
        assert classify({"n": 12, "weak": False, "ratio": 1.10, "lo": 1.0501, "hi": 1.2}) == "slow"
        assert classify({"n": 9, "weak": False, "ratio": 1.3, "lo": 1.2, "hi": 1.4}) == "WEAK"
        assert classify({"n": 12, "weak": True, "ratio": 1.3, "lo": 1.2, "hi": 1.4}) == "WEAK"
        assert classify(None) == "WEAK"
        open(os.path.join(t, "watch-vector-jdk25", "ab-verdicts.log"), "a").write("== ('RESULT vector extra #0', 0, 'ms')\nCOLLISION: 1 round(s) overlapped another timed job\nclean pairs 11, dropped 0 []\nmedian ratio B vs A 1.5  95% CI [1.4, 1.6]  (>1 = B worse)\nVERDICT: WEAK\n")
        assert parse(os.path.join(t, "watch-vector-jdk25", "ab-verdicts.log"))[-1]["weak"] is True
        # A/A validity
        assert aa_valid("lookup", {"n": 12, "weak": False, "ratio": 1.0, "lo": 0.98, "hi": 1.02, "name": ""})
        assert not aa_valid("lookup", {"n": 12, "weak": False, "ratio": 1.04, "lo": 1.02, "hi": 1.06, "name": ""})
        assert not aa_valid("vector", {"n": 9, "weak": False, "ratio": 1.0, "lo": 0.95, "hi": 1.05, "name": ""})
        # the full score() path on the synthetic folder (point name s072) and the table
        os.makedirs(os.path.join(t, "s072"))
        for sub in ("watch-lookup-jdk25", "watch-vector-jdk25"):
            os.makedirs(os.path.join(t, "s072", sub))
            os.replace(os.path.join(t, sub, "ab-verdicts.log"), os.path.join(t, "s072", sub, "ab-verdicts.log"))
        open(os.path.join(t, "points.tsv"), "w").write("id\tx\ns072\t72\n")
        assert score(t, os.path.join(t, "s072")) == 0
        assert "slow" in open(os.path.join(t, "s072", "verdict.tsv")).read()
        assert table(t) == 0
        import shutil
        shutil.copytree(os.path.join(t, "s072"), os.path.join(t, "aa"))
        assert score(t, os.path.join(t, "aa")) == 0
        assert "INVALID" in open(os.path.join(t, "aa", "SUMMARY.md")).read()   # the slow synthetic ratios are not an A/A
        for sub in ("watch-lookup-jdk25", "watch-vector-jdk25"):
            lg = os.path.join(t, "aa", sub, "ab-verdicts.log")
            txt = open(lg).read()
            txt = txt.replace("1.127  95% CI [1.110, 1.147]", "1.001  95% CI [0.985, 1.016]").replace("1.246  95% CI [1.109, 1.377]", "1.010  95% CI [0.930, 1.090]")
            open(lg, "w").write(txt)
        assert score(t, os.path.join(t, "aa")) == 0
        assert "A/A validity: VALID" in open(os.path.join(t, "aa", "SUMMARY.md")).read()
    print("selftest ok")
    return 0


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    if argv[0] == "minclean":
        figs = parse(argv[1])
        print(min((f["n"] for f in figs), default=0))
        return 0
    if argv[0] == "score":
        return score(os.path.abspath(argv[1]), os.path.abspath(argv[2]))
    if argv[0] == "table":
        return table(os.path.abspath(argv[1]))
    if argv[0] == "selftest":
        return selftest()
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
