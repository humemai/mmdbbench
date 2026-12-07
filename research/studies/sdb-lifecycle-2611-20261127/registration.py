#!/usr/bin/env python3
"""registration.py OUT_DIR: writes registration-comment.md, the comment on humemai/mmdbbench#211. Every figure is read from this kit's files. Read only
apart from that."""
import csv
import json
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
out = Path(sys.argv[1])
(group,) = json.loads((HERE / "groups-s.json").read_text(encoding="utf-8"))["groups"].values()
walls = {}
with open(HERE / "october-cells.tsv", encoding="utf-8") as fh:
    for r in csv.DictReader(fh, delimiter="\t"):
        walls.setdefault((r["cell"], r["day"]), []).append(float(r["wall_s"]))
estimate = (HERE / "estimate.txt").read_text(encoding="utf-8").splitlines()


def med(scale, wl, day):
    return statistics.median(walls[(f"lifecycle/{scale}/surrealdb_lifecycle/{wl}", day)])


def passes(name):
    """{key: claim minutes} of one estimate variant, plus its hours for three passes."""
    start = next(i for i, x in enumerate(estimate) if x.startswith(f"cell times of {name}"))
    got = {}
    for line in estimate[start + 1:]:
        if not line.startswith("  "):
            break
        key, rest = line.strip().split(": ", 1)
        if key == "three passes":
            got[key] = float(rest.split()[0])
        else:
            got[key] = (float(rest.split("cell time ")[1].split()[0]), float(rest.split("claim ")[1].split()[0].rstrip(",")))
    return got


low, high = passes("2026-09-28"), passes("2026-10-17")
n_cells = len(group["expect_labels"])
cap = group["caps"]["lifecycle/lc100k/surrealdb_lifecycle/vector"]
assert group["caps"]["lifecycle/lc1m/surrealdb_lifecycle/graph"] == cap == group["caps"]["lifecycle/lc1m/surrealdb_lifecycle/doc_idx10"]
assert group["left_out"] == {"lifecycle/lc1m/surrealdb_lifecycle/vector": "lc100k"}
for day in ("2026-09-28", "2026-10-17"):
    assert med("lc100k", "vector", day) > cap and med("lc1m", "graph", day) > cap > med("lc1m", "doc_idx10", day)
sparse = med("lc1m", "sparse", "2026-09-29")
assert sparse < 5

hours = f"{low['three passes']:.1f} to {high['three passes']:.1f} h"
p1 = f"{low['pass 1'][0]:.0f} to {high['pass 1'][0]:.0f}"
p2 = f"{low['pass 2'][0]:.0f} to {high['pass 2'][0]:.0f}"
c1 = f"{low['pass 1'][1]:.0f} to {high['pass 1'][1]:.0f}"
c2 = f"{low['pass 2'][1]:.0f} to {high['pass 2'][1]:.0f}"

comment = f"""I am going to run this now, at the `26.11.1` comparator pins, so that the 2026-11-24 decision on #114 is met. This registers the run before it starts. Nothing is queued yet.

| Item | Value |
|---|---|
| Cells | SurrealDB embedded (`surrealdb-embedded:2.3.10`, SDK `2.0.0`), 8 workloads at `lc10k`, `lc100k`, and `lc1m` ({n_cells} cells), 3 repetitions, 5 timed iterations after 2 warm-ups |
| Host | the benchmark host's solo lane, cores 0 to 11, after a smoke of 9 cells that is never a result |
| Harness | `d0ae668cac` on `main`, the stage the generator makes |
| Chain pin on the rows | `a3a5d1245` (`26.11.1`), as on the other comparator rows |
| Cap | {cap:,} s per cell, as the stage carries it |
| Solo time, projected | {hours} for the three passes (pass 1 {c1} min, passes 2 and 3 {c2} min each) |

**Expected:** `lc100k` vector and `lc1m` graph reach the cap in repetition 1 and are not repeated, and `lc1m` vector is not run. `lc1m` `doc_idx10` could reach it too: it took {med("lc1m", "doc_idx10", "2026-09-28"):,.0f} s on 28 September and {med("lc1m", "doc_idx10", "2026-10-17"):,.0f} s on 17 October. A capped cell is a result and is not rerun with a longer cap.

**The rows are used only if** each run was undisturbed under the solo rule of #114, every cell that runs has its repetition 1, every cell that passes it has 3 clean repetitions with the same answer digest (the vector search has no exact digest, since it goes through an approximate index), and the version, iterations, and warm-ups on the rows are the ones above. A cell that fails for any other reason stays a failed row, and I read it before landing.

**Rehearsal** on my laptop with stand-in cells (this tests the run scripts and the merge, not the engine): the three runs covered the same cells, caps, and settings as the generator's own stage scripts, and the stand-in rows merged into a copy of the 2026-11-15 row store.

**Correction to the description:** `lc1m` sparse is not expected to reach the cap. SurrealDB has no sparse vector index, so the cell only records that, and it took about {sparse:.0f} s on 29 September. Pass 1 is {p1} minutes of cell time, and passes 2 and 3 are {p2} minutes each.
"""
assert "\u2014" not in comment and "\u2013" not in comment
(out / "registration-comment.md").write_text(comment, encoding="utf-8")
print("wrote registration-comment.md")
