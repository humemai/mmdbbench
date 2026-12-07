"""The solo runs and the anchors of the vector lane, fixed by script from a seed before any run (PREREG-vector-lane.md section 5).

The parallel pass is the shared queue of experiments/shared_queue.py (humemai/mmdbbench#378): the two-slot pairing is gone. 5 valid runs per cell are needed.
"""
import random

SEED = 20261203
NEEDED = 5
SOLO_REPS = 3


def build_schedule(cells, seed=SEED, solo_reps=SOLO_REPS):
    """The solo runs and the anchors, fixed from a seed before any run. The parallel pass is one shared queue (shared_queue.py, #378) that
    `run-plan --phase queue` builds from the cells, the peaks and the workers config; this holds what it is built from."""
    cells = sorted(cells)
    arng = random.Random(f"{seed}/anchors")
    aorder = list(cells)
    arng.shuffle(aorder)
    anchors = [{"cell": c} for c in aorder]
    solo = [{"cell": c, "rep": rep} for rep in range(1, solo_reps + 1) for c in cells]
    return {"seed": seed, "cells": cells, "solo": solo, "anchors": anchors, "needed": NEEDED}


def check_schedule(s):
    """Raise AssertionError unless every cell has its solo runs and one anchor. Used by the tests and by `plan`."""
    cells = s["cells"]
    assert sorted(a["cell"] for a in s["anchors"]) == cells, "one anchor per cell"
    for c in cells:
        assert sorted(r["rep"] for r in s["solo"] if r["cell"] == c) == list(range(1, SOLO_REPS + 1)), f"{c}: solo reps"
    return True


def solo_topups(solo, rows, valid, max_repeats=2):
    """The solo runs to repeat (PREREG section 7): a scheduled (cell, rep) with no valid row, in schedule order, and with fewer than
    1 + `max_repeats` rows so far (an invalid run is repeated at most twice). `valid(row)` is the verdict's rule for a solo row."""
    out = []
    for r in solo:
        arm, ds = split_cell(r["cell"])
        mine = [x for x in rows if x.get("mode") == "solo" and x.get("backend") == arm and x.get("dataset") == ds and x.get("rep") == r["rep"]]
        if not any(valid(x) for x in mine) and len(mine) < 1 + max_repeats:
            out.append(r)
    return out


def cell_id(arm, dataset):
    return f"{arm}/{dataset}"


def split_cell(cid):
    arm, dataset = cid.split("/", 1)
    return arm, dataset


def small_cells(arms_support):
    """The cells of the small size: every (arm, dataset) with size small where the arm offers the dataset's metric.

    `arms_support` is {arm: set of metrics}. tiervec is not scheduled.
    """
    from .datasets import SPECS
    out = []
    for arm, metrics in sorted(arms_support.items()):
        for ds, spec in sorted(SPECS.items()):
            if spec.size == "small" and spec.engine_metric in metrics:
                out.append(cell_id(arm, ds))
    return out


__all__ = ["SEED", "build_schedule", "check_schedule", "cell_id", "split_cell", "small_cells", "solo_topups", "NEEDED"]
