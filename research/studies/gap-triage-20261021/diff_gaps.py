# REMOVE WHEN: the 2026-10-21 NEW/CHANGED/GONE list is acted on or the next gap triage supersedes it (about Oct 25).
"""Diff of two triage.py outputs: base/cells.json (rows through qP27, 2026-10-19) against cells.json (rows incl. qP28-qP31, 2026-10-21).
Writes diff.json (consumed by build_summary.py). Every number comes from cells.json. Run: uv run --no-project python diff_gaps.py
"""
import json, os
HERE = os.path.dirname(os.path.abspath(__file__))
old = json.load(open(os.path.join(HERE, "base", "cells.json")))
new = json.load(open(os.path.join(HERE, "cells.json")))
K = lambda c: (c["lane"], c["scale"], c["workload"], c["cls"], c["dir"], c["metric"], c["arm"])
CK = lambda c: (c["lane"], c["scale"], c["workload"], c["cls"], c["dir"], c["metric"])
O = {K(c): c for c in old}
N = {K(c): c for c in new}
THR = 0.20
def moved(a, b):
    return abs(b / a - 1) > THR if a else True
out = dict(old_cells=len(old), new_cells=len(new), rows=[])
for k in sorted(set(O) | set(N)):
    o, n = O.get(k), N.get(k)
    ot, nt = bool(o and o["top"]), bool(n and n["top"])
    if not (ot or nt):
        continue
    if nt and not ot:
        st = "NEW"
    elif ot and not nt:
        st = "GONE"
    else:
        st = "CHANGED" if (moved(o["r_med"], n["r_med"]) or moved(o["r_best"], n["r_best"])) else "SAME"
    oc = {x[0] for x in o["allcmp"]} if o else set()
    nc = {x[0] for x in n["allcmp"]} if n else set()
    out["rows"].append(dict(key=list(k), status=st, old=o, new=n, added_cmps=sorted(nc - oc), dropped_cmps=sorted(oc - nc)))
json.dump(out, open(os.path.join(HERE, "diff.json"), "w"), indent=1, default=str)
import collections
cell = collections.defaultdict(set)
for r in out["rows"]:
    cell[tuple(r["key"][:6])].add(r["status"])
print("arm rows by status:", collections.Counter(r["status"] for r in out["rows"]))
print("cells:", len(cell), collections.Counter("/".join(sorted(v)) for v in cell.values()))
for r in out["rows"]:
    if r["status"] == "SAME":
        continue
    o, n = r["old"], r["new"]
    f = lambda c: "-" if not c else "med %.2f best %.2f rank %d/%d arc %.4g best %s" % (c["r_med"], c["r_best"], c["rank"], c["N"], c["arc"], c["best"])
    print(r["status"], "|".join(r["key"]), "\n   OLD", f(o), "\n   NEW", f(n), "\n   +cmp", r["added_cmps"], "-cmp", r["dropped_cmps"])
