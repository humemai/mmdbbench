#!/usr/bin/env python3
"""summ.py DIR: the RESULT lines of the arms, round 0 dropped, A (old) against B (new): per line the median of A, the median of B and the median of the per-round ratios B/A.
Lines without a time unit (counts, MB, recall) are not figures for ab.py; this shows them, so the PR table can quote them. Reads DIR/old.K.txt and DIR/new.K.txt."""
import glob, os, re, statistics, sys
D = sys.argv[1]; num = re.compile(r"\d[\d,]*(?:\.\d+)?"); runs = {}
for f in sorted(glob.glob(os.path.join(D, "*.txt"))):
    b = os.path.basename(f)
    m = re.match(r"(old|new)\.(\d+)\.txt$", b)
    if not m or int(m.group(2)) == 0: continue
    for l in open(f, errors="replace"):
        if not l.startswith("RESULT"): continue
        nums = [float(x.replace(",", "")) for x in num.findall(l)]
        key = num.sub("<N>", l).strip()
        runs.setdefault(key, {}).setdefault(int(m.group(2)), {})[m.group(1)] = nums
print("%-70s %12s %12s %8s %s" % ("RESULT line (numbers masked)", "A median", "B median", "B/A", "pairs"))
for key, rounds in runs.items():
    pairs = [(r["old"], r["new"]) for r in rounds.values() if "old" in r and "new" in r and r["old"] and r["new"] and len(r["old"]) == len(r["new"])]
    if not pairs: continue
    for i in range(len(pairs[0][0])):
        a = [p[0][i] for p in pairs]; b = [p[1][i] for p in pairs]; q = [y / x for x, y in zip(a, b) if x]
        print("%-70s %12.4g %12.4g %8.3f %d  (number %d)" % (key[:70], statistics.median(a), statistics.median(b), statistics.median(q) if q else float("nan"), len(pairs), i + 1))
