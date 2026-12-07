# REMOVE WHEN: the gap-triage-20261013 findings are filed or closed.
"""finding_tables.py: writes extra_tables2.md (the reproduction and A/B tables of the findings, from hunt/out files) for build_summary.py."""
import glob, json, os, re, statistics
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "hunt", "out")
L = ["### Finding 1: triangle count over the view, repro and A/B (hunt/out)\n",
     "| JDK | no view ms | with view ms | with view, no WHERE ms | with the change ms |", "|---|---|---|---|---|"]
for jdk in ("25", "21"):
    g = lambda kind, pat: re.search(pat, open(os.path.join(OUT, "repro-%s-%s.txt" % (kind, jdk))).read()).group(1)
    L.append("| %s | %s | %s | %s | %s |" % (jdk, g("main", r"no view : answer=\d+  median of \d+ = (\d+)"), g("main", r"with view: answer=\d+  median of \d+ = (\d+)"),
                                              g("main", r"no WHERE.*?median of \d+ = (\d+)"), g("patch", r"with view: answer=\d+  median of \d+ = (\d+)")))
L += ["", "| A/B (tools/ab.py, B = the change) | clean pairs | B/A [95% interval] | verdict |", "|---|---|---|---|"]
for name in sorted(glob.glob(os.path.join(OUT, "*.verdict.txt"))):
    b = os.path.basename(name)[:-len(".verdict.txt")]
    if not (b.startswith("tri2-") or b.startswith("h3f-")):
        continue
    v = open(name).read()
    m = re.search(r"clean pairs (\d+)", v); r = re.search(r"median ratio B vs A ([\d.]+)\s+95% CI \[([\d.]+), ([\d.]+)\]", v)
    L.append("| %s | %s | %s | %s |" % (b, m.group(1) if m else "-", "%s [%s, %s]" % r.groups() if r else "-", (re.search(r"VERDICT: (.*)", v) or [0, "-"])[1]))
open(os.path.join(HERE, "extra_tables2.md"), "w").write("\n".join(L) + "\n")
