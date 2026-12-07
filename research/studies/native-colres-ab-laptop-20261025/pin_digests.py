#!/usr/bin/env python3
"""REMOVE WHEN: the native-colres-ab-laptop study is finished. pin_digests.py DRYDIR: read `INFO digest` of A.0, B.0, Z.0 in DRYDIR (all three must agree) and write them as the default of EXPECT_DIGEST in env.sh (atomic: .new + mv).
Prints the max hwm_all_mib of the runs (the process peak RSS, for the honest NEED_GB of the next dry run)."""
import os, re, sys
d = sys.argv[1]; H = os.path.dirname(os.path.abspath(__file__)); got = {}; hwm = 0.0
for a in "ABZ":
    t = open(f"{d}/{a}.0.txt").read(); assert re.search(r"^CHECK ok cr\s*$", t, re.M), a
    got[a] = dict(re.findall(r"^INFO digest (\w+) (\w+)", t, re.M)); hwm = max(hwm, float(re.search(r"hwm_all_mib=(\d+)", t).group(1)))
assert got["A"] == got["B"] == got["Z"] and len(got["A"]) == 10, got
pin = ",".join(f"{k}={v}" for k, v in got["A"].items()); s = open(f"{H}/env.sh").read()
new = re.sub(r"^EXPECT_DIGEST=\$\{EXPECT_DIGEST:-[^}]*\}", "EXPECT_DIGEST=${EXPECT_DIGEST:-" + pin + "}", s, flags=re.M); assert new != s
open(f"{H}/env.sh.new", "w").write(new); os.replace(f"{H}/env.sh.new", f"{H}/env.sh"); print(f"pinned {pin}", file=sys.stderr); print(int(hwm))
