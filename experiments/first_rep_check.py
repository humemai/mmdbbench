"""How much slower is repetition 1 than repetitions 2 and 3, per cell and metric (#273, rule T9 of docs/preregistration-draft.md).

Run from this directory:

    uv run --no-project --with pandas python first_rep_check.py results/runs_paper.csv [--threshold 2]

A cell is one arm of one engine on one suite at one size (the key columns below). For every `*_p50_ms` metric of a cell with a clean row (rc 0) in
repetitions 1, 2 and 3, the ratio is the value of repetition 1 over the median of repetitions 2 and 3. A ratio above the threshold (2, T9) marks
the cell "first repetition slower". The script prints the share of marked cell-metrics overall and per backend. It reads rows only and is the same for every engine.
"""

import argparse
import sys

import numpy as np
import pandas as pd

KEY = ["lane", "backend", "workload", "scale", "durability_class", "engine_version", "instrument"]
THRESHOLD = 2.0


def first_rep_ratios(df, metric_suffix="_p50_ms"):
    """One row per (cell, metric): the key columns, `metric` and `ratio`. Cells without clean rows in repetitions 1, 2 and 3 are skipped."""
    key = [k for k in KEY if k in df.columns]
    metrics = [c for c in df.columns if c.endswith(metric_suffix)]
    rows = []
    for k, g in df[df["rc"] == 0].groupby(key, dropna=False):
        if not {1, 2, 3} <= set(g["rep"]):
            continue
        g = g.drop_duplicates("rep").set_index("rep")
        for m in metrics:
            v = pd.to_numeric(g[m], errors="coerce")
            if v.loc[[1, 2, 3]].notna().all() and v.loc[[2, 3]].min() > 0:
                rows.append((*k, m, float(v.loc[1] / np.median(v.loc[[2, 3]]))))
    return pd.DataFrame(rows, columns=key + ["metric", "ratio"])


def summary(r, threshold=THRESHOLD):
    """Share of cell-metrics above the threshold, overall and per backend (largest share first)."""
    r = r.assign(marked=r["ratio"] > threshold)
    per_backend = (
        r.groupby("backend")
        .agg(
            cell_metrics=("ratio", "size"),
            marked=("marked", "sum"),
            share=("marked", "mean"),
            median_ratio=("ratio", "median"),
        )
        .sort_values(["share", "cell_metrics"], ascending=False)
    )
    return {
        "cell_metrics": int(len(r)),
        "marked": int(r["marked"].sum()),
        "share": float(r["marked"].mean()) if len(r) else 0.0,
        "backends_with_a_mark": int((per_backend["marked"] > 0).sum()),
        "backends": int(len(per_backend)),
    }, per_backend


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    ap.add_argument("--threshold", type=float, default=THRESHOLD)
    ap.add_argument("--top", type=int, default=12)
    a = ap.parse_args(argv)
    r = first_rep_ratios(pd.read_csv(a.csv, low_memory=False))
    total, per_backend = summary(r, a.threshold)
    print(total)
    print(per_backend.head(a.top).round(3).to_string())
    return 0


if __name__ == "__main__":
    sys.exit(main())
