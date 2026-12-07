#!/usr/bin/env python3
"""resolve_post.py: the l3d rows of the four-arm pass and of the post reruns, resolved to one wheel per in-process ArcadeDB cell by the harness's own
post1_rows.resolve (the function land_stage --post1-reps calls), for any number of rerun files at once.

land_stage takes ONE --post-tag per run (post2 or post3). resolve() itself takes all the rows it is given: for a cell it picks the newest wheel that has
rows (the post3 full rows of l3d/small/native), and merges a build-only row (post2) into the 26.11.1 row of its cell and repetition where no newer wheel
has the cell. So the two reruns are handed to it together, here, and the decisions are printed per cell.

  resolve_post.py --exp-dir X --rows FOURARM.jsonl --post POST2.jsonl --post POST3.jsonl --lane l3d --reps 3 --out OUT.jsonl
"""
import argparse, json, sys
ap = argparse.ArgumentParser()
ap.add_argument("--exp-dir", required=True); ap.add_argument("--rows", required=True); ap.add_argument("--post", action="append", default=[])
ap.add_argument("--lane", default="l3d"); ap.add_argument("--reps", type=int, default=3); ap.add_argument("--out", required=True)
a = ap.parse_args()
sys.path.insert(0, a.exp_dir)
import post1_rows
def lane_rows(path):
    return [r for r in post1_rows.load_jsonl(path) if r.get("lane") == a.lane]
rows = lane_rows(a.rows)
for p in a.post:
    rows += lane_rows(p)
resolved, decisions, problems = post1_rows.resolve(rows, a.reps, orphans="refuse")
for d in decisions:
    print("  post1: " + d)
if problems:
    print("PROBLEMS:\n  " + "\n  ".join(problems)); sys.exit(1)
with open(a.out, "w") as f:
    for r in resolved:
        f.write(json.dumps(r) + "\n")
print(f"resolve_post: {len(rows)} {a.lane} rows in, {len(resolved)} out -> {a.out}")
