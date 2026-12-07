"""cmp.py: summarize out/*.txt of verify.sh.

For each run family (class, plus the time-zone variant of DateToJsonTimeZone) and arm, check that JDK 25 and JDK 21
printed the same lines apart from the Java version and the generated index name, then print the before -> after and
oct -> after differences. Also counts "Possible corrupted record" entries in each .raw (stderr). Reads files one by one.
"""

import difflib
import glob
import os
import re
import sys

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")


def norm(lines):
    res = []
    for line in lines:
        if line.startswith("# "):
            continue
        line = re.sub(r", Java \d+(\.\d+)*", ", Java N", line)
        line = re.sub(r"Person_\d+_\d+", "Person_<n>", line)
        line = re.sub(r"Person_<n>", "Person_<n>", line)
        res.append(line.rstrip("\n"))
    return res


def read(path):
    with open(path, encoding="utf-8", errors="replace") as fh:
        return fh.readlines()


def exit_code(path):
    for line in read(path)[:3]:
        if line.startswith("# exit"):
            return line.split()[-1]
    return "?"


def corrupted(raw):
    n = 0
    with open(raw, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if "Possible corrupted record" in line:
                n += 1
    return n


families = {}
for path in sorted(glob.glob(os.path.join(OUT, "*.txt"))):
    base = os.path.basename(path)[:-4]
    m = re.match(r"(.+)\.(before|after|oct)-(25|21)$", base)
    if not m:
        continue
    families.setdefault(m.group(1), {})[(m.group(2), m.group(3))] = path

ok = True
for fam, runs in families.items():
    print(f"=== {fam}")
    for arm in ("before", "oct", "after"):
        a, b = runs.get((arm, "25")), runs.get((arm, "21"))
        if not a or not b:
            print(f"  {arm}: missing {'25' if not a else ''} {'21' if not b else ''}")
            ok = False
            continue
        same = norm(read(a)) == norm(read(b))
        ca, cb = corrupted(a[:-4] + ".raw"), corrupted(b[:-4] + ".raw")
        print(f"  {arm}: exit 25={exit_code(a)} 21={exit_code(b)}; JDK 25 == JDK 21: {same}; 'Possible corrupted record' in stderr 25={ca} 21={cb}")
        if not same:
            ok = False
            for d in difflib.unified_diff(norm(read(a)), norm(read(b)), "jdk25", "jdk21", lineterm="", n=0):
                print("    " + d)
    for ref in ("before", "oct"):
        if (ref, "25") in runs and ("after", "25") in runs:
            diff = list(difflib.unified_diff(norm(read(runs[(ref, "25")])), norm(read(runs[("after", "25")])), ref, "after", lineterm="", n=0))
            print(f"  {ref} -> after (JDK 25): {'no difference' if not diff else ''}")
            for d in diff:
                print("    " + d)
print("ALL JDK PAIRS EQUAL" if ok else "SOME JDK PAIRS DIFFER OR ARE MISSING")
sys.exit(0 if ok else 1)
