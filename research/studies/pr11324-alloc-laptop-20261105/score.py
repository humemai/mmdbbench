#!/usr/bin/env python3
"""score.py selftest | smoke STUDY OUT | score STUDY OUT   (run as: uv run --no-project python -I score.py ...)

REMOVE WHEN: the verdict of the allocation study of PR 11324 is posted on ArcadeData/arcadedb#11323 and recorded in DECISIONS.md.

Scores pr11324-alloc-laptop-20261105 (README "Rule"): bytes allocated per Cypher indexed point lookup, merge (B) against its first parent (A), 6 fresh JVMs per arm per JDK.
  smoke STUDY OUT   checks the 1-JVM-per-arm smoke (4 runs: JDK 25 and 21, arms A and B); writes STUDY/smoke.OK (with the sha256 of SHA256SUMS and README.md at that time) only if every run is valid.
  score STUDY OUT   scores the full run; writes OUT/verdict.tsv, OUT/SUMMARY.md and (unless INVALID) OUT/comment.md. Every number in those files is computed from the run files; lvca's figures are
                    constants below (his PR thread) and are context only.
  selftest          synthetic runs: VERIFIED, NOT VERIFIED (overlap, B higher, control moved), a bimodal arm, INVALID cases, the smoke gate, the comment text.
Run files: OUT/jdk<J>/<arm>.<k>.txt (arm A or B, k = 1..6), written by run1-nowait.sh: a "# engine jar stamp" header, "# exit N", the probe's "# engine ..." line, CHECK, WINDOWS and RESULT lines.
"""
import datetime
import hashlib
import os
import re
import statistics
import sys
import tempfile

FULL = {"A": "efe93a598d007d9bb23225ba1dcd4998b088a2ea", "B": "74536eb676ea65f8a1d976b0446fdffcd613e6f8"}
SHORT = {"A": "efe93a598d", "B": "74536eb676"}
JDKS = ("25", "21")
K_RUN, K_SMOKE = 6, 1
N_VERT, W, NQ, R = 200000, 300000, 100000, 5
ARGS_TXT = "args: /w/disk/db %d %d %d %d |" % (N_VERT, W, NQ, R)
CY, SQ = "Cypher lookup bytes per op", "SQL lookup bytes per op"
CY_ALL, SQ_ALL = "Cypher lookup all-thread bytes per op", "SQL lookup all-thread bytes per op"
CONTROL_BAND = 0.02          # |median SQL B / median SQL A - 1| must be below this
CLUSTER_REL = 0.01           # bimodality: largest gap above 1% of the arm median and above 3x the within-cluster range
SPREAD_FLAG = 0.01           # info flag: window spread inside one JVM above 1% of its median
LVCA = {"jdk": "21", "A": 7295, "B": 6007, "base": 6087, "base_sha": "888b83c926"}   # lvca's comment on ArcadeData/arcadedb#11323 and PR 11324 table (same-JVM allocation probe, one run per state)
PROBE = "AllocProbe.java"


def sha256_file(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def probe16(study):
    with open(os.path.join(study, "SHA256SUMS")) as f:
        for line in f:
            h, _, name = line.strip().partition("  ")
            if name == PROBE:
                return h[:16]
    raise SystemExit("no %s line in SHA256SUMS" % PROBE)


def parse_run(path):
    d = {"path": path, "exit": None, "stamp": "", "engine": "", "checks": [], "res": {}, "win": {}}
    with open(path) as f:
        for line in f:
            line = line.rstrip("\n")
            if line.startswith("# engine jar stamp"):
                d["stamp"] = line
            elif line.startswith("# engine "):
                d["engine"] = line
            elif line.startswith("# exit "):
                d["exit"] = int(line.split()[2])
            elif line.startswith("CHECK "):
                d["checks"].append(line)
            elif line.startswith("RESULT "):
                m = re.match(r"RESULT (.+) (-?[0-9.]+) B$", line)
                if m:
                    d["res"][m.group(1)] = float(m.group(2))
            elif line.startswith("WINDOWS "):
                m = re.match(r"WINDOWS (SQL|Cypher) lookup bytes per op ((?:-?[0-9.]+ ?)+)$", line)
                if m:
                    d["win"][m.group(1) + " lookup"] = [float(x) for x in m.group(2).split()]
    return d


def problems_of(d, arm, jdk, p16):
    """Validity of one run file: arm identity, image, flags, probe, arguments, checks, figures. [] = valid."""
    p = []
    st, en = d["stamp"], d["engine"]
    if d["exit"] != 0:
        p.append("exit %s" % d["exit"])
    if "buildNumber = %s " % FULL[arm] not in st:
        p.append("header does not name the full commit of arm %s" % arm)
    if "image: eclipse-temurin:%s-jdk " % jdk not in st:
        p.append("image is not eclipse-temurin:%s-jdk" % jdk)
    if "-Xmx2g" not in st or "mem: 3g cpuset 14-15 " not in st:
        p.append("not -Xmx2g, 3g, cpuset 14-15")
    if ("UseCompactObjectHeaders" in st) != (jdk == "25"):
        p.append("compact object headers must be on for JDK 25 and off for JDK 21")
    if "source: %s sha256 %s" % (PROBE, p16) not in st:
        p.append("probe sha256 is not %s" % p16)
    if ARGS_TXT not in st:
        p.append("arguments are not '%s'" % ARGS_TXT)
    if not re.search(r"java %s\.\d" % jdk, en):
        p.append("probe line does not report java %s" % jdk)
    if FULL[arm] not in en:
        p.append("probe line does not name the commit of arm %s" % arm)
    if "warmup %d, window %d lookups x %d windows" % (W, NQ, R) not in en:
        p.append("probe line does not carry W/N/R")
    if len([c for c in d["checks"] if c.startswith("CHECK ok ")]) != 2 or any(c.startswith("CHECK BAD") for c in d["checks"]):
        p.append("CHECK lines: need exactly 2 ok and no BAD")
    for lab in (CY, SQ, CY_ALL, SQ_ALL):
        if not d["res"].get(lab, 0) > 0:
            p.append("no positive figure '%s'" % lab)
    for lab in ("Cypher lookup", "SQL lookup"):
        w = d["win"].get(lab)
        if w is None or len(w) != R or not all(x > 0 for x in w):
            p.append("WINDOWS line of '%s' is not %d positive values" % (lab, R))
        elif lab == "Cypher lookup" and abs(statistics.median(w) - d["res"].get(CY, -1)) > 0.01:
            p.append("RESULT Cypher figure is not the median of its WINDOWS")
    return p


def load(out, k_want, study):
    """-> runs {jdk: {arm: [(k, parsed)]}}, problems [str]"""
    p16, runs, probs = probe16(study), {}, []
    for jdk in JDKS:
        runs[jdk] = {}
        for arm in ("A", "B"):
            runs[jdk][arm] = []
            for k in range(1, k_want + 1):
                f = os.path.join(out, "jdk" + jdk, "%s.%d.txt" % (arm, k))
                if not os.path.isfile(f):
                    probs.append("JDK %s arm %s run %d: file missing" % (jdk, arm, k))
                    continue
                d = parse_run(f)
                pr = problems_of(d, arm, jdk, p16)
                if pr:
                    probs.append("JDK %s arm %s run %d: %s" % (jdk, arm, k, "; ".join(pr)))
                else:
                    runs[jdk][arm].append((k, d))
    return runs, probs


def clusters(vals):
    """Split at the largest gap when it is above CLUSTER_REL of the median and above 3x the larger within-cluster range; else one cluster."""
    v = sorted(vals)
    if len(v) < 2:
        return [v]
    gaps = [v[i + 1] - v[i] for i in range(len(v) - 1)]
    gi = max(range(len(gaps)), key=lambda i: gaps[i])
    left, right = v[:gi + 1], v[gi + 1:]
    within = max(left[-1] - left[0], right[-1] - right[0])
    if gaps[gi] > CLUSTER_REL * statistics.median(v) and gaps[gi] > 3 * within:
        return [left, right]
    return [v]


def fmt_clusters(cl):
    if len(cl) == 1:
        return "one cluster"
    return "TWO clusters: " + " | ".join("%d runs, %.1f to %.1f" % (len(c), c[0], c[-1]) for c in cl)


def classify(cA, cB, sA, sB):
    """-> (verdict, reason). The pre-registered rule: VERIFIED = max(B) < min(A) and |median SQL B / median SQL A - 1| < 2%; NOT VERIFIED otherwise."""
    ctl = statistics.median(sB) / statistics.median(sA) - 1
    if max(cB) >= min(cA):
        if min(cB) > max(cA):
            return "NOT VERIFIED", "B higher than A on every run"
        return "NOT VERIFIED", "the two sets of values overlap"
    if abs(ctl) >= CONTROL_BAND:
        return "NOT VERIFIED", "B below A on every run, but the SQL control moved by %.2f%% (limit %.0f%%)" % (100 * ctl, 100 * CONTROL_BAND)
    return "VERIFIED", "every B run below every A run, SQL control within %.0f%%" % (100 * CONTROL_BAND)


def figures(runs_jdk):
    """Per JDK: the sets and statistics (every number computed here)."""
    g = {}
    for arm in ("A", "B"):
        rs = [d for _, d in runs_jdk[arm]]
        g[arm] = {"cy": [d["res"][CY] for d in rs], "sql": [d["res"][SQ] for d in rs], "cy_all": [d["res"][CY_ALL] for d in rs], "sql_all": [d["res"][SQ_ALL] for d in rs],
                  "spread": max((max(d["win"]["Cypher lookup"]) - min(d["win"]["Cypher lookup"])) / statistics.median(d["win"]["Cypher lookup"]) for d in rs)}
    cA, cB = g["A"]["cy"], g["B"]["cy"]
    g["verdict"], g["reason"] = classify(cA, cB, g["A"]["sql"], g["B"]["sql"])
    g["medA"], g["medB"] = statistics.median(cA), statistics.median(cB)
    g["ratio"], g["diff"] = g["medB"] / g["medA"], g["medB"] - g["medA"]
    g["sqlratio"] = statistics.median(g["B"]["sql"]) / statistics.median(g["A"]["sql"])
    g["clA"], g["clB"] = clusters(cA), clusters(cB)
    return g


def overall(per):
    vs = [per[j]["verdict"] for j in JDKS]
    if all(v == "VERIFIED" for v in vs):
        return "VERIFIED"
    if any(v == "VERIFIED" for v in vs):
        return "PARTIAL"
    return "NOT VERIFIED"


def write_tsv(out, per, ov):
    cols = ["jdk", "verdict", "reason", "n_A", "n_B", "A_median", "B_median", "B_over_A", "B_minus_A", "A_min", "A_max", "B_min", "B_max", "SQL_A_median", "SQL_B_median", "SQL_B_over_A", "A_clusters", "B_clusters"]
    with open(os.path.join(out, "verdict.tsv"), "w") as f:
        f.write("\t".join(cols) + "\n")
        for j in JDKS:
            g = per[j]
            row = [j, g["verdict"], g["reason"], len(g["A"]["cy"]), len(g["B"]["cy"]), "%.3f" % g["medA"], "%.3f" % g["medB"], "%.4f" % g["ratio"], "%.3f" % g["diff"],
                   "%.3f" % min(g["A"]["cy"]), "%.3f" % max(g["A"]["cy"]), "%.3f" % min(g["B"]["cy"]), "%.3f" % max(g["B"]["cy"]),
                   "%.3f" % statistics.median(g["A"]["sql"]), "%.3f" % statistics.median(g["B"]["sql"]), "%.4f" % g["sqlratio"], fmt_clusters(g["clA"]), fmt_clusters(g["clB"])]
            f.write("\t".join(str(x) for x in row) + "\n")
        f.write("\t".join(["overall", ov] + [""] * (len(cols) - 2)) + "\n")


def lvca_line():
    return ("lvca's own probe (same-JVM bytes allocated per op, JDK %s, one run per state; his comment on #11323 and the PR table): %s -> %s B per Cypher lookup (ratio %.3f), the baseline %s allocated %s B. Context only, never a criterion."
            % (LVCA["jdk"], format(LVCA["A"], ","), format(LVCA["B"], ","), LVCA["B"] / LVCA["A"], LVCA["base_sha"], format(LVCA["base"], ",")))


def write_summary(out, runs, per, ov, probs, study):
    L = ["# SUMMARY: pr11324-alloc-laptop-20261105 (generated by score.py %s from the run files; no typed numbers except lvca's, marked)" % datetime.datetime.now().isoformat(timespec="seconds"), ""]
    if probs:
        L += ["**Overall: INVALID.** Nothing is reported from this run; the files stay on disk.", ""] + ["- " + x for x in probs] + [""]
        open(os.path.join(out, "SUMMARY.md"), "w").write("\n".join(L) + "\n")
        return
    L += ["**Overall: %s** (VERIFIED needs both JDKs VERIFIED; PARTIAL = one JDK VERIFIED; otherwise NOT VERIFIED). A = `%s` (first parent), B = `%s` (merge of #11324); B over A measures the whole merge, not one of its four changes." % (ov, SHORT["A"], SHORT["B"]), "",
          "Figure: bytes allocated per Cypher indexed point lookup on the lookup thread (`ThreadMXBean.getThreadAllocatedBytes`), per JVM the median of %d windows of %d lookups after %d warm-up lookups; 6 fresh JVMs per arm per JDK, alternating A,B,A,B." % (R, NQ, W), "",
          "| JDK | verdict | A median (B) | B median (B) | B / A | B minus A (B) | A range | B range | SQL control B / A |", "|---|---|---|---|---|---|---|---|---|"]
    for j in JDKS:
        g = per[j]
        L.append("| %s | %s | %.1f | %.1f | %.4f | %.1f | %.1f to %.1f | %.1f to %.1f | %.4f |" % (j, g["verdict"], g["medA"], g["medB"], g["ratio"], g["diff"], min(g["A"]["cy"]), max(g["A"]["cy"]), min(g["B"]["cy"]), max(g["B"]["cy"]), g["sqlratio"]))
    L += ["", "Reasons: " + "; ".join("JDK %s: %s" % (j, per[j]["reason"]) for j in JDKS), ""]
    for j in JDKS:
        g = per[j]
        L += ["## JDK %s: the full distribution (Cypher bytes per lookup, per JVM, in run order)" % j, "", "| run | A | B | SQL A | SQL B |", "|---|---|---|---|---|"]
        for i in range(len(g["A"]["cy"])):
            L.append("| %d | %.3f | %.3f | %.3f | %.3f |" % (i + 1, g["A"]["cy"][i], g["B"]["cy"][i], g["A"]["sql"][i], g["B"]["sql"][i]))
        L += ["", "Bimodality, arm A: %s. Arm B: %s. (Split at the largest gap when it is above %.0f%% of the median and above 3x the within-cluster range; the rule still uses the whole sets.)" % (fmt_clusters(g["clA"]), fmt_clusters(g["clB"]), 100 * CLUSTER_REL), "",
              "Info (never decides): all-thread Cypher figure, median A %.1f, median B %.1f, B / A %.4f; all-thread SQL B / A %.4f; largest window spread inside one JVM: A %.2f%%, B %.2f%%%s." % (
                  statistics.median(g["A"]["cy_all"]), statistics.median(g["B"]["cy_all"]), statistics.median(g["B"]["cy_all"]) / statistics.median(g["A"]["cy_all"]),
                  statistics.median(g["B"]["sql_all"]) / statistics.median(g["A"]["sql_all"]), 100 * g["A"]["spread"], 100 * g["B"]["spread"],
                  " (above the %.0f%% flag: warm-up may not have settled in some JVM)" % (100 * SPREAD_FLAG) if max(g["A"]["spread"], g["B"]["spread"]) > SPREAD_FLAG else ""), ""]
    L += ["## Context", "", lvca_line(), "", "Not reported by this study: any time, any claim about other JDKs, platforms or statements, and any attribution of the difference to one of the four changes of the merge.", ""]
    open(os.path.join(out, "SUMMARY.md"), "w").write("\n".join(L) + "\n")


def write_comment(out, per, ov):
    """Draft for #11323. ASCII only (no dashes beyond hyphens), one paragraph per line, code terms in backticks."""
    P = []
    P.append("<!-- DRAFT, not posted. Before posting: run numcheck.py on this text, check the SHAs against points.tsv of the timing study, and remember the probe source lives in a private .notes repo (attach it only with the owner's permission). Remove this comment. -->")
    P.append("Allocation check of the merge of #11324 (`%s`) against its first parent (`%s`), as promised above. The figure is bytes allocated per openCypher indexed point lookup (`MATCH (n:V {id: $id}) RETURN n.id AS id`, UNIQUE index on `id`, 200000 vertices, one fixed order of 100000 distinct ids), read with `ThreadMXBean.getThreadAllocatedBytes` on the lookup thread: %d warm-up lookups, then the median of %d windows of %d lookups, per JVM. We started 6 fresh JVMs per arm on each JDK, alternating the two arms (`eclipse-temurin:21-jdk`, and `eclipse-temurin:25-jdk` with compact object headers; `-Xmx2g`, 2 cores, same classpath, only the engine jar differs). The control is the same probe with the SQL lookup (`SELECT FROM V WHERE id = ?`)." % (SHORT["B"], SHORT["A"], W, R, NQ))
    P.append("")
    P.append("| JDK | first parent, median (range) | merge, median (range) | merge / first parent | difference | SQL control, merge / first parent |")
    P.append("|---|---|---|---|---|---|")
    for j in JDKS:
        g = per[j]
        P.append("| %s | %.0f B (%.0f to %.0f) | %.0f B (%.0f to %.0f) | %.3f | %.0f B | %.3f |" % (j, g["medA"], min(g["A"]["cy"]), max(g["A"]["cy"]), g["medB"], min(g["B"]["cy"]), max(g["B"]["cy"]), g["ratio"], g["diff"], g["sqlratio"]))
    P.append("")
    for j in JDKS:
        g = per[j]
        if g["verdict"] == "VERIFIED":
            s = "JDK %s: every one of the 6 merge JVMs allocates less than every one of the 6 first-parent JVMs, and the SQL control medians differ by %.2f%%." % (j, 100 * abs(g["sqlratio"] - 1))
        elif g["reason"].startswith("the two sets"):
            s = "JDK %s: the two sets of 6 overlap, so this check does not show a difference on this JDK." % j
        elif g["reason"].startswith("B higher"):
            s = "JDK %s: every merge JVM allocates more than every first-parent JVM." % j
        else:
            s = "JDK %s: the merge is below the first parent on every run, but the SQL control moved by %.2f%%, so we do not count it as verified (the merge also touches shared storage code that the SQL lookup reads)." % (j, 100 * abs(g["sqlratio"] - 1))
        for arm, cl in (("first parent", g["clA"]), ("merge", g["clB"])):
            if len(cl) > 1:
                s += " The %s values fall into two clusters (%s)." % (arm, fmt_clusters(cl).replace("TWO clusters: ", ""))
        P.append(s)
    P.append("")
    P.append("Overall: %s (the rule was fixed before the first run: VERIFIED on a JDK when no merge run is above or equal to any first-parent run and the SQL control medians differ by less than 2 percent). The comparison is of the whole merge, which also contains the changes for #11102, #11104 and #10820, so we do not attribute the difference to the `CypherEagernessAnalyzer` change alone." % ov)
    P.append("")
    P.append("For context, your probe measured %s -> %s B per lookup on JDK %s. Our JVMs, hardware and harness differ from yours, so the byte counts are not expected to match. If it helps, we can repeat this on GitHub's macOS and Windows runners or on a branch you name." % (format(LVCA["A"], ","), format(LVCA["B"], ","), LVCA["jdk"]))
    open(os.path.join(out, "comment.md"), "w").write("\n".join(P) + "\n")


def do_score(study, out):
    runs, probs = load(out, K_RUN, study)
    per, ov = None, "INVALID"
    if not probs:
        per = {j: figures(runs[j]) for j in JDKS}
        ov = overall(per)
        write_tsv(out, per, ov)
        write_comment(out, per, ov)
    else:
        with open(os.path.join(out, "verdict.tsv"), "w") as f:
            f.write("jdk\tverdict\treason\noverall\tINVALID\t%d problem(s), see SUMMARY.md\n" % len(probs))
        c = os.path.join(out, "comment.md")
        if os.path.exists(c):
            os.remove(c)
    write_summary(out, runs, per, ov, probs, study)
    print("overall", ov)
    for x in probs:
        print("PROBLEM", x)
    return ov


def do_smoke(study, out):
    runs, probs = load(out, K_SMOKE, study)
    ok_file = os.path.join(study, "smoke.OK")
    if os.path.exists(ok_file):
        os.remove(ok_file)
    for j in JDKS:
        for arm in ("A", "B"):
            for k, d in runs[j][arm]:
                v = d["res"][CY]
                print("smoke JDK %s arm %s run %d: Cypher %.1f B per lookup, SQL %.1f B (sanity only, not data)" % (j, arm, k, v, d["res"][SQ]))
                if not 1000 < v < 100000 or not 1000 < d["res"][SQ] < 100000:
                    probs.append("JDK %s arm %s run %d: figure outside the sanity range 1000..100000 B" % (j, arm, k))
    if probs:
        for x in probs:
            print("SMOKE PROBLEM", x)
        print("SMOKE FAILED")
        return 1
    with open(ok_file, "w") as f:
        f.write("smoke ok %s\nSHA256SUMS %s\nREADME.md %s\n" % (datetime.datetime.now().isoformat(timespec="seconds"), sha256_file(os.path.join(study, "SHA256SUMS")), sha256_file(os.path.join(study, "README.md"))))
    print("SMOKE OK")
    return 0


# ---------------------------------------------------------------- selftest

def synth(path, arm, jdk, cy, sql, p16, commit=None, windows=None, bad=False, exit_code=0, image=None):
    extra = "-XX:+UseCompactObjectHeaders" if jdk == "25" else ""
    commit = commit or FULL[arm]
    w = windows or [cy] * R
    lines = ["# engine jar stamp: version = 26.12.1-SNAPSHOT buildNumber = %s | lib: arcadedb-lib | image: %s (83f4a7fc27df) | flags: -Xmx2g %s  | mem: 3g cpuset 14-15 nice 19 | %s clib: none | source: %s sha256 %s" % (commit, image or "eclipse-temurin:%s-jdk" % jdk, extra, ARGS_TXT, PROBE, p16),
             "# exit %d" % exit_code,
             "# engine 26.12.1-SNAPSHOT %s, java %s.0.1, n=%d, warmup %d, window %d lookups x %d windows" % (commit, jdk, N_VERT, W, NQ, R),
             "CHECK ok SQL point lookup, every lookup returned its row", "WINDOWS SQL lookup bytes per op " + " ".join("%.3f" % sql for _ in range(R)), "RESULT %s %.3f B" % (SQ, sql), "RESULT %s %.3f B" % (SQ_ALL, sql + 10),
             ("CHECK BAD" if bad else "CHECK ok") + " Cypher point lookup, every lookup returned its row", "WINDOWS Cypher lookup bytes per op " + " ".join("%.3f" % x for x in w), "RESULT %s %.3f B" % (CY, statistics.median(w)), "RESULT %s %.3f B" % (CY_ALL, cy + 10)]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "w").write("\n".join(lines) + "\n")


def synth_study(root, name, valsA, valsB, sqlA=5000.0, sqlB=5000.0, k=K_RUN, bad=None, **kw):
    study = os.path.join(root, name)
    os.makedirs(study)
    open(os.path.join(study, "README.md"), "w").write("readme\n")
    p16 = "0123456789abcdef"
    open(os.path.join(study, "SHA256SUMS"), "w").write("%s%s  %s\n" % (p16, "0" * 48, PROBE))
    out = os.path.join(study, "run")
    for j in JDKS:
        va, vb = (valsA[j], valsB[j]) if isinstance(valsA, dict) else (valsA, valsB)
        for i in range(k):
            synth(os.path.join(out, "jdk" + j, "A.%d.txt" % (i + 1)), "A", j, va[i], sqlA, p16, **kw.get("A", {}))
            synth(os.path.join(out, "jdk" + j, "B.%d.txt" % (i + 1)), "B", j, vb[i], sqlB, p16, **kw.get("B", {}))
    return study, out


def selftest():
    ok = True
    def check(name, cond):
        nonlocal ok
        print(("ok   " if cond else "FAIL ") + name)
        ok &= bool(cond)
    root = tempfile.mkdtemp(prefix="pr11324-selftest-", dir=os.environ.get("SELFTEST_TMP"))
    A = [7295.0 + 0.1 * i for i in range(6)]
    B = [6007.0 + 0.1 * i for i in range(6)]
    s, o = synth_study(root, "verified", A, B)
    check("VERIFIED", do_score(s, o) == "VERIFIED")
    check("verdict.tsv and SUMMARY.md written", os.path.getsize(os.path.join(o, "verdict.tsv")) > 0 and "Overall: VERIFIED" in open(os.path.join(o, "SUMMARY.md")).read())
    txt = open(os.path.join(o, "comment.md")).read()
    check("comment.md: ASCII, no em dash, no format leftovers", txt.isascii() and chr(0x2014) not in txt and "{0" not in txt and "%s" not in txt and "%d" not in txt and "%.1f" not in txt)
    check("comment.md names both SHAs and both JDKs", SHORT["A"] in txt and SHORT["B"] in txt and "JDK 21" in txt and "JDK 25" in txt)
    tsv = open(os.path.join(o, "verdict.tsv")).read().splitlines()
    check("verdict.tsv ratio computed from the files", tsv[1].split("\t")[7] == "%.4f" % (statistics.median(B) / statistics.median(A)))
    s, o = synth_study(root, "overlap", A, [7295.15, 6007.0, 6007.1, 6007.2, 6007.3, 6007.4])
    check("NOT VERIFIED on overlap", do_score(s, o) == "NOT VERIFIED" and "overlap" in open(os.path.join(o, "verdict.tsv")).read())
    s, o = synth_study(root, "touch", A, [7295.0] + B[1:])
    check("equal values count as overlap (max B >= min A)", do_score(s, o) == "NOT VERIFIED")
    s, o = synth_study(root, "higher", B, A)
    check("B higher on every run is NOT VERIFIED", do_score(s, o) == "NOT VERIFIED" and "B higher" in open(os.path.join(o, "verdict.tsv")).read())
    s, o = synth_study(root, "ctl", A, B, sqlA=5000.0, sqlB=5110.0)
    check("control moved 2.2% is NOT VERIFIED", do_score(s, o) == "NOT VERIFIED" and "control moved" in open(os.path.join(o, "verdict.tsv")).read())
    s, o = synth_study(root, "ctlok", A, B, sqlA=5000.0, sqlB=5099.0)
    check("control moved 1.98% is still VERIFIED", do_score(s, o) == "VERIFIED")
    Abi = [7295.0, 7295.1, 7295.0, 9100.0, 7295.2, 7295.1]
    s, o = synth_study(root, "bimodal", Abi, B)
    r = do_score(s, o)
    t = open(os.path.join(o, "verdict.tsv")).read()
    check("bimodal arm A reported as two clusters, rule still uses the sets (VERIFIED)", r == "VERIFIED" and "TWO clusters: 5 runs" in t and "1 runs, 9100.0" in t)
    check("bimodal arm in comment.md", "two clusters" in open(os.path.join(o, "comment.md")).read())
    Bbi = [6007.0, 6007.1, 7000.0, 6007.0, 6007.2, 6007.1]
    s, o = synth_study(root, "bimodalB", A, Bbi)
    check("bimodal B whose high mode is below every A is VERIFIED; high mode above min(A) would overlap", do_score(s, o) == "VERIFIED")
    s, o = synth_study(root, "bimodalB2", A, [6007.0, 6007.1, 7300.0, 6007.0, 6007.2, 6007.1])
    check("bimodal B reaching min(A) is NOT VERIFIED", do_score(s, o) == "NOT VERIFIED")
    check("a continuous spread is one cluster", len(clusters([100.0, 100.4, 100.8, 101.2, 101.6, 102.0])) == 1)
    s, o = synth_study(root, "short", A, B, k=5)
    check("INVALID with 5 runs per arm", do_score(s, o) == "INVALID" and not os.path.exists(os.path.join(o, "comment.md")))
    s, o = synth_study(root, "wrongcommit", A, B, B={"commit": FULL["A"]})
    check("INVALID when arm B names the first parent's commit", do_score(s, o) == "INVALID")
    s, o = synth_study(root, "badcheck", A, B, B={"bad": True})
    check("INVALID on CHECK BAD", do_score(s, o) == "INVALID")
    s, o = synth_study(root, "wrongimg", A, B, A={"image": "eclipse-temurin:17-jdk"})
    check("INVALID on a wrong image", do_score(s, o) == "INVALID")
    s, o = synth_study(root, "exitrc", A, B, A={"exit_code": 137})
    check("INVALID on exit 137", do_score(s, o) == "INVALID")
    per = {"25": {"verdict": "VERIFIED"}, "21": {"verdict": "NOT VERIFIED"}}
    check("overall PARTIAL", overall(per) == "PARTIAL")
    s, o = synth_study(root, "smoke", A, B, k=K_SMOKE)
    check("smoke passes and writes smoke.OK with both hashes", do_smoke(s, o) == 0 and "SHA256SUMS " + sha256_file(os.path.join(s, "SHA256SUMS")) in open(os.path.join(s, "smoke.OK")).read())
    s, o = synth_study(root, "smokebad", A, B, k=K_SMOKE, A={"commit": FULL["B"]})
    check("smoke fails on a wrong commit and leaves no smoke.OK", do_smoke(s, o) == 1 and not os.path.exists(os.path.join(s, "smoke.OK")))
    print("SELFTEST", "PASS" if ok else "FAIL", "(files in %s)" % root)
    return 0 if ok else 1


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["selftest"]:
        sys.exit(selftest())
    if len(a) == 3 and a[0] == "smoke":
        sys.exit(do_smoke(os.path.abspath(a[1]), os.path.abspath(a[2])))
    if len(a) == 3 and a[0] == "score":
        sys.exit(0 if do_score(os.path.abspath(a[1]), os.path.abspath(a[2])) != "INVALID" else 1)
    sys.exit(__doc__)
