#!/usr/bin/env python3
"""comment.py ab/ab.txt: print the PR #109 update comment with every number taken from ab.txt (ab.py output), never typed. Refuses a weak study."""
import re, sys
t = open(sys.argv[1]).read(); blocks = re.split(r"^== fig-", t, flags=re.M)[1:]; rows = []
for b in blocks:
    name = b.split("\n", 1)[0]
    m = re.search(r"median ratio B vs A ([\d.]+)\s+95% CI \[([\d.]+), ([\d.]+)\]", b); n = re.search(r"clean pairs (\d+)", b)
    weak = "COLLISION" in b and "VERDICT: WEAK" in b
    if not m or int(n.group(1)) < 10 or weak: sys.exit("weak or missing figure %s: rerun, do not report" % name)
    rows.append((name, float(m.group(1)), m.group(2), m.group(3), n.group(1)))
import os
ci = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ci_local.out")
if not os.path.exists(ci) or "CI-LOCAL OK head d364c11" not in open(ci).read():
    sys.exit("ci_local.out has no 'CI-LOCAL OK head d364c11': run ci_local.sh first")
lab = {"sql.read1": "SQL read", "cy.read1": "Cypher read", "sql.update1": "update by key"}
print("Rebased onto current main: head `d364c11` on `1584a8c`. Its `python/` tree is identical to `db9b10a`, the rebase onto `179f674` (after 0.3.0) that was measured, because main has only dependency bumps outside `python/` since. The `limit` on `command`, `query_tag` and `explain` changes are covered by the parity tests, and the Python CI steps (ruff check, ruff format, mypy, the codegen skip check and pytest) pass on the new head when run locally; the workflow runs for this fork PR are waiting for a maintainer's approval. Measured `db9b10a` against main `179f674` on ArcadeDB 26.10.2, sync, one pooled connection, loopback, interleaved A/B rounds:\n")
print(", ".join("%s %.3fx time [%s, %s] (%s pairs)" % (lab.get(n, n), r, lo, hi, p) for n, r, lo, hi, p in rows) + " for the branch against main (a ratio below 1 is faster; 95% bootstrap interval of the median of per-round ratios).\n")
print("The cost #108 describes is unchanged by 0.3.0, so this is still the same small change in the hand-written facade; ready for review whenever you want it. If you want more evidence, we can rerun the A/B on any later head, on async, or against a server and network you name.")
