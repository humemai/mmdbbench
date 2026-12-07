#!/usr/bin/env python3
"""score.py: verdicts of the verify-on-merge study of ArcadeData/arcadedb#11324 (pr11324-cypher-lookup-ab-laptop-20261105).
(REMOVE WHEN: this folder is deleted.) The rules are the ones README.md pre-registers; nothing here is tuned after a run.
  score.py minclean AB_VERDICTS_LOG     smallest "clean pairs" over the figures in the log (0 when none); run_ab.sh's top-up loop reads it
  score.py score STUDY_DIR OUT_DIR      writes OUT_DIR/verdict.tsv and OUT_DIR/SUMMARY.md (and comment.md for an ab run with a SHIP, DROP or GRAY result); prints one line per JDK
  score.py selftest                     synthetic logs: parsing, classification, A/A validity, the verdict order
Ratio is B/A (every figure is lower-is-better): below 1.00 the merge is faster than its first parent.
Per JDK (25, 21), gating figure G = Cypher lookup warm median latency, control C = SQL lookup warm median latency, same probe, same run.
  figure class of G: faster = CI upper end < 1.00; slower = CI lower end > 1.00; unclear = anything else; WEAK = fewer than 10 clean pairs, a COLLISION or VERDICT: WEAK line, no data, or an interval wider than 0.06.
  control class of C: in-band = median in [0.95, 1.05]; MOVED = outside; WEAK = fewer than 10 clean pairs or no data.
  A/A (OUT aa, aa-r2): valid for a JDK = G with >= 10 clean pairs, no collision, CI inside [0.97, 1.03].
  per-JDK verdict, in this order: INVALID (no valid A/A for the JDK in aa or aa-r2), WEAK (G or C WEAK), SHIP (G faster and C in-band), DROP (G slower), GRAY (anything else).
  overall: INVALID if any JDK is INVALID, else WEAK if any is WEAK, else DROP if any is DROP, else SHIP if both are SHIP, else GRAY."""
import os
import re
import sys
import tempfile

MIN_PAIRS = 10
MAX_WIDTH = 0.06
CONTROL_BAND = (0.95, 1.05)
AA_BAND = (0.97, 1.03)
JDKS = ("25", "21")
G_NEEDLE = "Cypher lookup warm median latency"
C_NEEDLE = "SQL lookup warm median latency"
INFO = [("Cypher lookup first pass", "Cypher first pass"), ("Cypher lookup warm passes median", "Cypher warm passes median"),
        ("SQL lookup first pass", "SQL first pass"), ("SQL lookup warm passes median", "SQL warm passes median")]


def parse(log):
    figs, cur = [], None
    try:
        lines = open(log, errors="replace").read().splitlines()
    except OSError:
        return figs
    for line in lines:
        if line.startswith("== "):
            cur = {"name": line[3:], "n": 0, "ratio": None, "lo": None, "hi": None, "weak": False}
            figs.append(cur)
        elif cur is not None:
            m = re.match(r"clean pairs (\d+)", line)
            if m:
                cur["n"] = int(m.group(1))
            m = re.match(r"median ratio B vs A ([\d.]+)\s+95% CI \[([\d.]+), ([\d.]+)\]", line)
            if m:
                cur["ratio"], cur["lo"], cur["hi"] = float(m.group(1)), float(m.group(2)), float(m.group(3))
            if line.startswith("COLLISION:") or line.startswith("VERDICT: WEAK"):
                cur["weak"] = True
    return figs


def pick(figs, needle):
    hit = [f for f in figs if needle in f["name"]]
    return hit[0] if hit else None


def usable(f):
    return f is not None and f["ratio"] is not None and f["n"] >= MIN_PAIRS and not f["weak"]


def g_class(f):
    if not usable(f) or f["hi"] - f["lo"] > MAX_WIDTH:
        return "WEAK"
    if f["hi"] < 1.0:
        return "faster"
    if f["lo"] > 1.0:
        return "slower"
    return "unclear"


def c_class(f):
    if f is None or f["ratio"] is None or f["n"] < MIN_PAIRS or f["weak"]:
        return "WEAK"
    return "in-band" if CONTROL_BAND[0] <= f["ratio"] <= CONTROL_BAND[1] else "MOVED"


def aa_valid(f):
    return usable(f) and AA_BAND[0] <= f["lo"] and f["hi"] <= AA_BAND[1]


def fmt(f):
    if f is None or f["ratio"] is None:
        return "no data"
    return f"{f['ratio']:.3f} [{f['lo']:.3f}, {f['hi']:.3f}] ({f['n']} pairs)"


def jdk_verdict(gc, cc, aa_ok):
    if not aa_ok:
        return "INVALID"
    if gc == "WEAK" or cc == "WEAK":
        return "WEAK"
    if gc == "faster" and cc == "in-band":
        return "SHIP"
    if gc == "slower":
        return "DROP"
    return "GRAY"


def overall(vs):
    for bad in ("INVALID", "WEAK", "DROP"):
        if bad in vs:
            return bad
    return "SHIP" if all(v == "SHIP" for v in vs) else "GRAY"


def read_jdk(out, jdk):
    figs = parse(os.path.join(out, "watch-lookup-jdk" + jdk, "ab-verdicts.log"))
    return pick(figs, G_NEEDLE), pick(figs, C_NEEDLE), {label: pick(figs, needle) for needle, label in INFO}


def is_aa(name):
    return re.match(r"^(dry-)?aa(-r\d+)?$", name) is not None


def aa_status(study):
    """per JDK: True when any aa / aa-r2 folder of the study has a valid A/A for it"""
    res = {j: False for j in JDKS}
    for d in sorted(os.listdir(study)):
        if re.match(r"^aa(-r\d+)?$", d) and os.path.isdir(os.path.join(study, d)):
            for j in JDKS:
                res[j] = res[j] or aa_valid(read_jdk(os.path.join(study, d), j)[0])
    return res


def score(study, out):
    point = os.path.basename(out)
    rows, verdicts, md_rows = [], {}, []
    aa_run = is_aa(point)
    aa_ok = {j: True for j in JDKS} if aa_run else aa_status(study)
    for j in JDKS:
        g, c, info = read_jdk(out, j)
        gc, cc = g_class(g), c_class(c)
        if aa_run:
            gc_out = "A/A-valid" if aa_valid(g) else "A/A-invalid"
            verdicts[j] = "VALID" if aa_valid(g) else "INVALID"
        else:
            gc_out = gc
            verdicts[j] = jdk_verdict(gc, cc, aa_ok[j])
        rows.append((j, "gating", "Cypher lookup warm median latency", g, gc_out))
        rows.append((j, "control", "SQL lookup warm median latency", c, cc))
        for needle, label in INFO:
            rows.append((j, "info", label, info[label], "info"))
        md_rows.append((j, g, c, gc, cc, verdicts[j]))
    with open(os.path.join(out, "verdict.tsv"), "w") as fh:
        fh.write("point\tjdk\trole\tfigure\tclean_pairs\tratio\tlo\thi\tclass\n")
        for j, role, label, f, cls in rows:
            ok = f is not None and f["ratio"] is not None
            fh.write("\t".join([point, "jdk" + j, role, label, str(f["n"] if f else 0)] + ([str(f["ratio"]), str(f["lo"]), str(f["hi"])] if ok else ["", "", ""]) + [cls]) + "\n")
    top = "VALID" if aa_run and all(v == "VALID" for v in verdicts.values()) else ("INVALID" if aa_run else overall(list(verdicts.values())))
    s = [f"# {point}: " + ("A/A control, A = efe93a598d on both arms" if aa_run else "A = efe93a598d (first parent) against B = 74536eb676 (merge of ArcadeData/arcadedb#11324)"), "",
         "Ratio is B/A on every figure (lower is better): below 1.00 the second arm is faster. Generated by score.py from ab-verdicts.log; rules in ../README.md.", "",
         "| JDK | role | figure | clean pairs | ratio B/A [95% CI] | class |", "|---|---|---|---|---|---|"]
    for j, role, label, f, cls in rows:
        s.append(f"| {j} | {role} | {label} | {f['n'] if f else 0} | {fmt(f)} | {cls} |")
    s.append("")
    if aa_run:
        s.append(f"A/A validity per JDK: {verdicts}. Rule: Cypher warm median latency CI inside {AA_BAND}, >= {MIN_PAIRS} clean pairs, no collision. INVALID: rerun as aa-r2, report nothing.")
    else:
        s.append(f"A/A valid (aa or aa-r2 in this folder): {aa_ok}. Verdict per JDK: {verdicts}. Overall: **{top}**.")
    s.append("")
    open(os.path.join(out, "SUMMARY.md"), "w").write("\n".join(s))
    if not aa_run and top in ("SHIP", "DROP", "GRAY"):
        c = ["We ran the same lookup probe (`LookupProbe`: 200000 vertices, a UNIQUE index on `id`, 10 passes of 100000 point lookups from one fixed-seed order, SQL and openCypher) on the merge of #11324 (`74536eb676`) against its first parent (`efe93a598d`), one engine jar swapped per arm, JDK 25 and JDK 21 in containers (`-Xmx2g`), laptop cores 6 and 7, ABBA rounds, `tools/ab.py` with its noise gate, round 0 dropped.", "",
             "Ratio B/A of the warm median latency per lookup (below 1.00 = the merge is faster), median of per-pair ratios with a bootstrap 95% interval:", "",
             "| JDK | Cypher indexed lookup | SQL lookup (control) |", "|---|---|---|"]
        for j, g, cc_, gc, ccl, v in md_rows:
            c.append(f"| {j} | {fmt(g)} | {fmt(cc_)} |")
        c += ["", f"A/A of the same arms (A against A again) was valid on both JDKs: {all(aa_ok.values())}. Result by the rule we wrote down before the run: **{top}** (per JDK: {', '.join(j + ' ' + v for j, v in verdicts.items())}).", ""]
        open(os.path.join(out, "comment.md"), "w").write("\n".join(c))
    for j in JDKS:
        print(f"{point} jdk{j}: {verdicts[j]} G {fmt(read_jdk(out, j)[0])} C {fmt(read_jdk(out, j)[1])}")
    print(f"{point}: {top}")
    return 0


def synth(name, n, ratio, lo, hi, extra=""):
    return f"== ('RESULT {name} #0', 0, 'ms')\n{extra}clean pairs {n}, dropped 0 []\nmedian ratio B vs A {ratio:.3f}  95% CI [{lo:.3f}, {hi:.3f}]  (>1 = B worse)\nsign test: x\nVERDICT: y\n"


def write_log(root, jdk, gr, cr, n=12, extra=""):
    d = os.path.join(root, "watch-lookup-jdk" + jdk)
    os.makedirs(d, exist_ok=True)
    open(os.path.join(d, "ab-verdicts.log"), "w").write(
        synth("Cypher lookup first pass <N> ms", n, 1.0, 0.9, 1.1) + synth("Cypher lookup warm passes median <N> ms", n, 1.0, 0.9, 1.1)
        + synth("Cypher lookup warm median latency <N> us", n, *gr, extra=extra) + synth("SQL lookup warm median latency <N> us", n, *cr))


def selftest():
    with tempfile.TemporaryDirectory() as t:
        assert g_class({"n": 12, "weak": False, "ratio": 0.92, "lo": 0.91, "hi": 0.93}) == "faster"
        assert g_class({"n": 12, "weak": False, "ratio": 1.00, "lo": 0.99, "hi": 1.01}) == "unclear"
        assert g_class({"n": 12, "weak": False, "ratio": 1.08, "lo": 1.05, "hi": 1.10}) == "slower"
        assert g_class({"n": 12, "weak": False, "ratio": 0.9, "lo": 0.8, "hi": 0.95}) == "WEAK"   # wider than 0.06
        assert g_class({"n": 9, "weak": False, "ratio": 0.9, "lo": 0.89, "hi": 0.91}) == "WEAK"
        assert g_class({"n": 12, "weak": True, "ratio": 0.9, "lo": 0.89, "hi": 0.91}) == "WEAK"
        assert g_class(None) == "WEAK"
        assert c_class({"n": 12, "weak": False, "ratio": 0.99, "lo": 0.9, "hi": 1.0}) == "in-band"
        assert c_class({"n": 12, "weak": False, "ratio": 0.93, "lo": 0.9, "hi": 0.95}) == "MOVED"
        assert aa_valid({"n": 12, "weak": False, "ratio": 1.0, "lo": 0.98, "hi": 1.02})
        assert not aa_valid({"n": 12, "weak": False, "ratio": 1.0, "lo": 0.96, "hi": 1.02})
        assert not aa_valid({"n": 9, "weak": False, "ratio": 1.0, "lo": 0.99, "hi": 1.01})
        assert jdk_verdict("faster", "in-band", False) == "INVALID" and jdk_verdict("WEAK", "in-band", True) == "WEAK"
        assert jdk_verdict("faster", "in-band", True) == "SHIP" and jdk_verdict("faster", "MOVED", True) == "GRAY"
        assert jdk_verdict("slower", "in-band", True) == "DROP" and jdk_verdict("unclear", "in-band", True) == "GRAY"
        assert overall(["SHIP", "SHIP"]) == "SHIP" and overall(["SHIP", "GRAY"]) == "GRAY" and overall(["SHIP", "DROP"]) == "DROP"
        assert overall(["SHIP", "WEAK"]) == "WEAK" and overall(["INVALID", "DROP"]) == "INVALID"
        # full path: a valid aa, then an ab that ships on 25 and is gray on 21 (control moved)
        for j in JDKS:
            write_log(os.path.join(t, "aa"), j, (1.002, 0.990, 1.012), (1.0, 0.99, 1.01))
        assert score(t, os.path.join(t, "aa")) == 0 and "VALID" in open(os.path.join(t, "aa", "SUMMARY.md")).read()
        write_log(os.path.join(t, "ab"), "25", (0.90, 0.88, 0.92), (0.99, 0.98, 1.00))
        write_log(os.path.join(t, "ab"), "21", (0.91, 0.89, 0.93), (0.93, 0.92, 0.94))
        assert score(t, os.path.join(t, "ab")) == 0
        txt = open(os.path.join(t, "ab", "verdict.tsv")).read()
        assert "jdk25\tgating\tCypher lookup warm median latency\t12\t0.9\t0.88\t0.92\tfaster" in txt and "jdk21\tcontrol" in txt and "MOVED" in txt
        sm = open(os.path.join(t, "ab", "SUMMARY.md")).read()
        assert "Overall: **GRAY**" in sm and os.path.exists(os.path.join(t, "ab", "comment.md"))
        # an invalid aa makes ab INVALID and writes no comment
        for j in JDKS:
            write_log(os.path.join(t, "aa"), j, (1.05, 1.02, 1.08), (1.0, 0.99, 1.01))
        assert score(t, os.path.join(t, "aa")) == 0 and not any(aa_status(t).values())
        os.remove(os.path.join(t, "ab", "comment.md"))
        assert score(t, os.path.join(t, "ab")) == 0 and "Overall: **INVALID**" in open(os.path.join(t, "ab", "SUMMARY.md")).read()
        assert not os.path.exists(os.path.join(t, "ab", "comment.md"))
        # aa-r2 valid rescues it
        for j in JDKS:
            write_log(os.path.join(t, "aa-r2"), j, (1.0, 0.99, 1.01), (1.0, 0.99, 1.01))
        assert all(aa_status(t).values())
        # parse: collision marks weak
        write_log(os.path.join(t, "x"), "25", (0.9, 0.88, 0.92), (1.0, 0.99, 1.01), extra="COLLISION: 1 round(s) overlapped another timed job\n")
        assert parse(os.path.join(t, "x", "watch-lookup-jdk25", "ab-verdicts.log"))[2]["weak"] is True
    print("selftest ok")
    return 0


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    if argv[0] == "minclean":
        print(min((f["n"] for f in parse(argv[1])), default=0))
        return 0
    if argv[0] == "score":
        return score(os.path.abspath(argv[1]), os.path.abspath(argv[2]))
    if argv[0] == "selftest":
        return selftest()
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
