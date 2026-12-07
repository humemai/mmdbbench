#!/usr/bin/env python3
"""Screen and filter one rows file the way land_stage does, before it is merged (landing round 2).

    uv run --no-project --python 3.12 python -I filter_rows.py --rows R.jsonl --pin a3a5d1245 --lanes e2,l1tpc,l2 \
        --max-rep 3 --exp-dir <harness>/benchmarks/experiments --out filtered.jsonl --summary summary.json

It imports land_stage from the harness copy it is given and calls the landing tool's own functions (screen_pulled_rows,
drop_reps_above, load_windows, excluded_by_window), so the rehearsal cannot drift from the tool. It writes the two files named
by --out and --summary and nothing else. Exit 0 written; a refusal of the landing tool is its SystemExit text and exit 1.
"""
import argparse
import collections
import hashlib
import json
import os
import sys
from pathlib import Path


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rows", required=True)
    ap.add_argument("--pin", required=True)
    ap.add_argument("--lanes", default="")
    ap.add_argument("--max-rep", type=int, default=3)
    ap.add_argument("--exp-dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--summary", required=True)
    a = ap.parse_args()
    os.environ.setdefault("BENCH_LAND_SITE", str(Path(a.exp_dir) / "no-site-here"))
    sys.dont_write_bytecode = True
    sys.path.insert(0, a.exp_dir)
    import land_stage as L  # noqa: E402  (the landing tool of the snapshot under test)
    import arm_identity as AI  # noqa: E402

    raw = [json.loads(line) for line in open(a.rows, encoding="utf-8") if line.strip()]
    n_in = len(raw)
    bo = [r for r in raw if r.get("row_kind") == "build_only"]
    if bo:
        sys.exit(f"REFUSING: {len(bo)} build-only row(s) in {a.rows}; they land with --post1-reps, never as cells")
    rows, late = L.drop_reps_above(raw, a.max_rep, a.rows)
    L.screen_pulled_rows(rows, a.pin, os.path.basename(a.rows))
    lanes = {x.strip() for x in a.lanes.split(",") if x.strip()}
    windows = L.load_windows()
    keep, held, in_window = [], [], []
    for r in rows:
        if L.excluded_by_window(r, windows):
            in_window.append(r)
        elif lanes and str(r.get("lane") or "") not in lanes:
            held.append(r)
        else:
            keep.append(r)

    def cell(r):
        return {"lane": r.get("lane"), "backend": r.get("backend"), "scale": r.get("scale"), "workload": r.get("workload"),
                "durability_class": r.get("durability_class") or "relaxed", "build": AI.build_of(r),
                "engine_version": r.get("engine_version"), "wheel_label": r.get("wheel_label")}

    def cells(rs):
        c = collections.OrderedDict()
        for r in sorted(rs, key=lambda r: (str(r.get("lane")), str(r.get("backend")), str(r.get("scale")), str(r.get("workload")), r.get("rep") or 0)):
            k = json.dumps(cell(r), sort_keys=True)
            c.setdefault(k, []).append(r.get("rep"))
        return [dict(json.loads(k), reps=v) for k, v in c.items()]

    Path(a.out).write_text("".join(json.dumps(r) + "\n" for r in keep), encoding="utf-8")
    summary = {"rows_file": os.path.basename(a.rows), "rows_sha256": sha256_file(a.rows), "pin": a.pin, "lanes": sorted(lanes),
               "rows_in": n_in, "late_reps_dropped": sum(late.values()), "rows_in_excluded_windows": len(in_window),
               "rows_held_for_other_lanes": len(held), "held_lanes": sorted({str(r.get("lane")) for r in held}),
               "rows_kept": len(keep), "filtered_sha256": sha256_file(a.out), "cells_kept": cells(keep), "cells_held": cells(held),
               "failed_rows_kept": sum(1 for r in keep if r.get("error") or r.get("rc") not in (0, None))}
    Path(a.summary).write_text(json.dumps(summary, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"  {os.path.basename(a.rows)}: {n_in} rows in, {len(keep)} kept ({len(summary['cells_kept'])} cells), "
          f"{len(held)} held for other lanes {summary['held_lanes']}, {len(in_window)} in excluded windows, "
          f"{summary['late_reps_dropped']} late reps dropped, {summary['failed_rows_kept']} failed rows kept")
    return 0


if __name__ == "__main__":
    sys.exit(main())
