#!/usr/bin/env python3
"""cmp_rows_check.py EXPERIMENTS ROWS.jsonl: is a comparator rerun complete enough to land? Read only; run from the checkout that will land.

EXPERIMENTS is the checkout's experiments/ folder (its results/runs_paper.csv is the page's freeze BEFORE the landing). Exit 1 when anything would
keep an old version on a moved engine: a cell short of three clean repetitions that is not a censored repetition 1, a page cell of a moved arm with no
new row, or a censored new cell whose old rows are clean."""
import collections
import csv
import json
import sys

exp, rows_path = sys.argv[1:3]
sys.path.insert(0, exp)
import size_classes as S  # noqa: E402


def key(r):
    return (r["backend"], r["lane"], r["scale"], r["workload"], r.get("durability_class") or "relaxed")


new = collections.defaultdict(dict)
for line in open(rows_path):
    if line.strip():
        r = json.loads(line)
        new[key(r)][int(r["rep"])] = r
old = collections.defaultdict(list)
for r in csv.DictReader(open(f"{exp}/results/runs_paper.csv")):
    if S.row_size_class(r) == "small":
        old[key(r)].append(r)
moved = {k[0] for k in new}
bad = []
for k, reps in sorted(new.items()):
    errors = {n: str(r.get("error")) for n, r in reps.items() if r.get("error")}
    clean = sorted(n for n in reps if n not in errors)
    if clean == [1, 2, 3]:
        continue
    if 1 in errors:
        if old.get(k):
            bad.append(f"censored new cell with clean old rows (they stay, old version): {k}: {errors[1][:80]}")
        else:
            print(f"ok, censored at rep 1 and no old row: {k}")
        continue
    bad.append(f"not three clean repetitions: {k}: clean {clean}, errors {errors}")
for k in sorted(set(old) - set(new)):
    if k[0] in moved:
        bad.append(f"page cell of a moved arm with no new row (old version stays): {k}")
print(f"{len(new)} cells in the file, {len(moved)} arms")
for b in bad:
    print("BAD", b)
print("OK" if not bad else f"{len(bad)} problem(s)")
sys.exit(1 if bad else 0)
