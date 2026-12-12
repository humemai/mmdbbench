"""The parallel whole-host study of the vector lane, fixed by script from a seed before any run (PREREG-vector-lane.md section 12).

There are no solo or anchor runs. The study is the shared queue of experiments/shared_queue.py (humemai/mmdbbench#378): 5 valid runs are needed per cell, and one A/A control (a cell run against a second copy of itself) is part of the same permutation.
"""

SEED = 20261203
NEEDED = 5
RUN_CAP_S = 7200  # a run still going after this long is stopped: outcome "did not finish", never data
CONTROL_CELL = "duckdb_vss/sift1m"  # the A/A control: this cell and its copy `CONTROL_CELL@aa` are two cells of the queue that run the same arm and dataset
CONTROL_SUFFIX = "@aa"


def build_schedule(cells, seed=SEED, control=CONTROL_CELL):
    """The cells of the study and the control. The order of the runs is built from this by `run-plan --phase queue` (seed, cells, workers config).
    `control` is the registered one; another is for the smoke of the mixed pass on stand-in data (humemai/mmdbbench#648), never a study."""
    cells = sorted(cells)
    assert control in cells, f"the control cell {control} is not among the cells"
    return {
        "seed": seed,
        "cells": cells,
        "control": {"cell": control, "copy": control + CONTROL_SUFFIX},
        "needed": NEEDED,
        "run_cap_s": RUN_CAP_S,
    }


def check_schedule(s):
    """Raise AssertionError unless the control is one of the cells and the counts are the registered ones."""
    assert (
        s["control"]["cell"] in s["cells"]
        and s["control"]["copy"] == s["control"]["cell"] + CONTROL_SUFFIX
        and s["control"]["copy"] not in s["cells"]
    )
    assert (s["needed"], s["run_cap_s"]) == (NEEDED, RUN_CAP_S)
    return True


def queue_cells(s):
    """The cells the queue runs: every cell plus the control's copy."""
    return sorted(s["cells"] + [s["control"]["copy"]])


def real_cell(queue_cell):
    """The arm/dataset a queue cell runs: the control's copy runs the same as its original."""
    return queue_cell[: -len(CONTROL_SUFFIX)] if queue_cell.endswith(CONTROL_SUFFIX) else queue_cell


def cell_id(arm, dataset):
    return f"{arm}/{dataset}"


def split_cell(cid):
    arm, dataset = real_cell(cid).split("/", 1)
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


__all__ = [
    "SEED",
    "build_schedule",
    "check_schedule",
    "queue_cells",
    "real_cell",
    "cell_id",
    "split_cell",
    "small_cells",
    "NEEDED",
    "RUN_CAP_S",
    "CONTROL_CELL",
]
