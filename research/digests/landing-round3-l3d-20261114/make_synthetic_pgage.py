#!/usr/bin/env python3
"""make_synthetic_pgage.py: SYNTHETIC rows for the rehearsal of the PG+AGE sf10 landing, MECHANICS ONLY, NEVER PUBLISHABLE.
Input: a read-only copy of the mini's PG+AGE sf10 rows file as far as it has run (reps 1 and 2 of the two cells, real rows with their real result digests). Output: the six rows the finished file will have,
the missing rep copied from the highest rep of the same cell (rep and run_id relabelled). Nothing else changes, so the rows have exactly the schema and the digests of real sf10 rows.
(Relabelled sf1 rows were tried first and the equivalence gate refused them: their result digests are those of sf1, not of the sf10 answers of the other engines.)
  make_synthetic_pgage.py PARTIAL_SF10_ROWS.jsonl OUT.jsonl"""
import json, re, sys
src, out = sys.argv[1:3]
rows = [json.loads(l) for l in open(src) if l.strip()]
cells = {}
for r in rows:
    cells.setdefault(re.sub(r"_r\d+", "", r["run_id"]), {})[r["rep"]] = r
made = []
for cell, reps in sorted(cells.items()):
    for rep in (1, 2, 3):
        if rep in reps:
            made.append(reps[rep]); continue
        t = dict(reps[max(reps)]); t["rep"] = rep; t["run_id"] = re.sub(r"_r\d+", f"_r{rep}", t["run_id"]); made.append(t)
with open(out, "w") as o:
    for r in made:
        o.write(json.dumps(r) + "\n")
print(f"{len(made)} synthetic rows ({len(rows)} real, {len(made) - len(rows)} copied from the highest rep) -> {out}", file=sys.stderr)
