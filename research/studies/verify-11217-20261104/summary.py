#!/usr/bin/env python3
"""summary.py (2026-11-04): one table from out-jdk21.txt and out-jdk25.txt (run.sh), every number read from the files.
Refuses when an arm's build line does not name its expected commit (head 444191929d, base b34a11bc75)."""
import os
import re
import sys

H = os.path.dirname(os.path.abspath(__file__))
EXPECT = {"head": "444191929d", "base": "b34a11bc75"}


def main():
    rows = []
    for jdk in ("21", "25"):
        t = open(os.path.join(H, "out-jdk%s.txt" % jdk)).read()
        if "ALLDONE" not in t:
            sys.exit("out-jdk%s.txt incomplete" % jdk)
        for blk in re.split(r"^== ", t, flags=re.M)[1:]:
            m = re.match(r"engine=(\w+) parallel=(\d+)", blk)
            arm, par = m.group(1), m.group(2)
            b = re.search(r"\(build ([0-9a-f]{10})", blk)
            if not b or b.group(1) != EXPECT[arm]:
                sys.exit("jdk%s %s: build line %s, expected %s" % (jdk, arm, b.group(1) if b else None, EXPECT[arm]))
            jv = re.search(r"^java (\S+)", blk, re.M).group(1)
            r0 = re.search(r"right after waitCompletion\(\): (\d+) of (\d+)", blk)
            r1 = re.search(r"1 ms after waitCompletion\(\):\s+(\d+) of (\d+)", blk)
            rows.append((jdk, jv, arm, b.group(1), par, r0.group(1), r0.group(2), r1.group(1), r1.group(2)))
    print("| JDK | engine build | parallel | isProcessing() true right after waitCompletion() | 1 ms later |")
    print("|---|---|---|---|---|")
    for jdk, jv, arm, sha, par, a, n, b, n2 in rows:
        print("| %s | %s `%s` | %s | %s of %s | %s of %s |" % (jv, arm, sha, par, a, n, b, n2))
    head_bad = sum(int(r[5]) for r in rows if r[2] == "head")
    base_bad = sum(int(r[5]) for r in rows if r[2] == "base")
    print()
    print("TOTAL head %d of %d, base %d of %d" % (head_bad, sum(int(r[6]) for r in rows if r[2] == "head"),
                                                base_bad, sum(int(r[6]) for r in rows if r[2] == "base")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
