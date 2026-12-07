#!/usr/bin/env python3
"""make_summary.py: print the coverage matrix of the wrong-answer differential hunt (2026-10-10) from the raw output files, so no number is typed by hand.
Reads out/*.txt (Java differential programs), docs-ts/logs/*.log and docs-ts/out/*.findings.txt (documents / time series against DuckDB), out/degenerate_orderlimit.txt.
REMOVE WHEN: this hunt (wrong-answer-diff-20261010) is closed.
"""
import collections, glob, os, re, sys

H = os.path.dirname(os.path.abspath(__file__))
rows = []   # (program, arm, jdk, tag, checks, mismatches)
for f in sorted(glob.glob(H + "/out/*.txt")):
    b = os.path.basename(f)
    m = re.match(r"(\w+?)\.(.+)\.(main|prev)-jdk(\d+)\.txt$", b)
    if not m:
        continue
    prog, tag, arm, jdk = m.groups()
    t = open(f, errors="replace").read()
    mism = len(re.findall(r"^MISMATCH", t, re.M))
    chk = None
    mt = re.search(r"TOTAL checks (\d+) mismatches (\d+)", t)
    if mt:
        chk, mism = int(mt.group(1)), int(mt.group(2))
    elif prog == "GraphLaneDiff":
        chk = sum(int(x) for x in re.findall(r"SUMMARY [^\n]*\| checked (\d+) \| mismatched \d+", t))
    elif prog == "LsqbDiff":
        mt = re.search(r"TOTAL mismatches and exceptions (\d+) over (\d+) seeds x (\d+) queries x (\d+) situations", t)
        if mt:
            mism = int(mt.group(1))
            chk = int(mt.group(2)) * int(mt.group(3)) * int(mt.group(4))
    stamp = re.search(r"build ([0-9a-f]{10})", t)
    rows.append((prog, arm, jdk, tag, chk, mism, stamp.group(1) if stamp else "?", "EXIT 0" in t))

print("| program | data (tag) | build | JDK | checks | mismatches against the Java oracle |")
print("|---|---|---|---|---|---|")
for prog, arm, jdk, tag, chk, mism, st, ok in rows:
    print(f"| {prog} | {tag} | {arm} {st} | {jdk} | {chk if chk is not None else '?'} | {mism}{'' if ok else ' (run did not finish)'} |")
tot = collections.defaultdict(lambda: [0, 0])
for prog, arm, jdk, tag, chk, mism, st, ok in rows:
    tot[arm][0] += chk or 0
    tot[arm][1] += mism
for arm, (c, m) in sorted(tot.items()):
    print(f"\nTotal {arm}: {c} checks, {m} mismatches")

# what the prev build shows that main does not (the known fixed self-loop shape)
for prog, arm, jdk, tag, chk, mism, st, ok in rows:
    if arm == "prev" and mism:
        t = open(glob.glob(f"{H}/out/{prog}.{tag}.prev-jdk{jdk}.txt")[0], errors="replace").read()
        fam = collections.Counter(re.findall(r"^MISMATCH [^|]*\| ([^|]*) \|", t, re.M)) or collections.Counter(re.findall(r"^MISMATCH [^\n]*? (\w+) ", t, re.M))
        print(f"\nprev {prog} {tag}: {mism} mismatches, by query: {dict(fam)}")

# documents / time series
print("\nDocuments and time series (DuckDB oracle):")
agg = collections.defaultdict(lambda: [0, 0, 0, 0])
seen = set()
pat = re.compile(r"^\[([a-z]+)[^\]]*-(main|off)-(\d+)\] queries compared (\d+), agree (\d+), differences (\d+)")
lines = []
for f in sorted(glob.glob(H + "/docs-ts/logs/*.log")):
    lines += [(f, l) for l in open(f, errors="replace")]
for f, l in lines:
    m = pat.match(l)
    if not m:
        continue
    key = l.split("]")[0]
    sd = re.search(r"-s(\d+)", key)
    if m.group(3) == "21" and sd and int(sd.group(1)) < 3100:
        continue   # the first batch's JDK 21 attempt: the driver classes were built by javac 25 and java 21 could not load them; rerun as seeds 3101 and up
    if key in seen or int(m.group(4)) == 0:
        continue   # a duplicate line, or a run that never produced output (the first JDK 21 attempt: driver class version)
    seen.add(key)
    a = agg[(m.group(1), "main 89100cb279" if m.group(2) == "main" else "prev fd407f1bc0", m.group(3))]
    a[0] += 1; a[1] += int(m.group(4)); a[2] += int(m.group(5)); a[3] += int(m.group(6))
print("| family | build | JDK | runs | statements compared | agree | differences |")
print("|---|---|---|---|---|---|---|")
for k, v in sorted(agg.items()):
    print(f"| {k[0]} | {k[1]} | {k[2]} | {v[0]} | {v[1]} | {v[2]} | {v[3]} |")
unk = collections.Counter()
for f in glob.glob(H + "/docs-ts/out/*.findings.txt"):
    sd = re.search(r"-s(\d+)", f)
    if f.endswith("-21.findings.txt") and sd and int(sd.group(1)) < 3100:
        continue
    for l in open(f, errors="replace"):
        if "\t" in l and not l.startswith("  sql"):
            name, kind = l.split("\t")[:2]
            if "x.having" in name or name.endswith("served.agg_all"):
                continue
            unk[(os.path.basename(f).rsplit("-", 2)[0], name, kind)] += 1
print("\nDifferences that are not the HAVING parse error or the served 2^53-1 ms timestamp text (both known):", len(unk))
for k, v in sorted(unk.items())[:20]:
    print("  ", k, v)
