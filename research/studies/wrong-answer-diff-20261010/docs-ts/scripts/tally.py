# REMOVE WHEN: this hunt (wrong-answer-diff-20261010) is closed. (copied from validity-docs-ts-20261008)
"""Totals over the logs: runs, queries compared, agreements, differences, grouped by scenario family and build, and every difference family that is not a known category."""
import re, glob, collections, sys
H = "$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/wrong-answer-diff-20261010/docs-ts"
rows = collections.defaultdict(lambda: [0, 0, 0, 0])
fam = collections.Counter()
pat = re.compile(r"^\[([a-z]+)[^\]]*-(main|off|pr)-(\d+)\] queries compared (\d+), agree (\d+), differences (\d+)")
fpat = re.compile(r"^\[([^\]]+)\] difference families: (\{.*\})")
seen = set()
for f in sorted(glob.glob(H + "/logs/*.log")):
    for l in open(f, errors="replace"):
        m = pat.match(l)
        if m:
            key = l.split("]")[0]
            if key in seen:
                continue
            seen.add(key)
            fam_name, build, jdk, n, ok, d = m.group(1), m.group(2), m.group(3), int(m.group(4)), int(m.group(5)), int(m.group(6))
            r = rows[(fam_name, build, jdk)]
            r[0] += 1; r[1] += n; r[2] += ok; r[3] += d
        m = fpat.match(l)
        if m:
            fam[(m.group(1).rsplit("-", 2)[0], m.group(2)[:300])] += 1
print("family, build, jdk: runs, queries compared, agree, differences")
tot = [0, 0, 0, 0]
for k in sorted(rows):
    print(" ", k, rows[k])
    for i in range(4):
        tot[i] += rows[k][i]
print("TOTAL runs, compared, agree, differences:", tot)
