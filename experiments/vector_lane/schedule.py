"""The parallel whole-host study of the vector lane, fixed by script from a seed before any run (PREREG-vector-lane.md section 12).

There are no solo or anchor runs. The study is the shared queue of experiments/shared_queue.py (humemai/mmdbbench#378): 3 valid runs are needed per cell, and one A/A control (a cell run against a second copy of itself) is part of the same permutation.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # experiments/: shared_queue.py
import client_runner  # noqa: E402
import shared_queue as sq  # noqa: E402
import time_limits  # noqa: E402

SEED = 20261203
NEEDED = sq.NEEDED
NEEDED_SPREAD = sq.NEEDED_SPREAD
SPREAD_LIMIT = sq.SPREAD_LIMIT
# The limits of a cell are the shared ones, enforced from outside the cell by `cmd_cell` (`limits.py`): 3,600 s for the load with its index build and 3,600 s for the whole cell at the
# small size, apart from each other (#881, #866). `RUN_CAP_S` is only the last resort of this driver, for a run that outlived its own supervisor: the whole-cell limit plus the
# supervisor's grace and the stop wait of `stop_group`. It is never the limit of a cell, and a run it stops is `over the limit` like any other.
RUN_CAP_S = time_limits.CELL_LIMIT_S_BY_SIZE["small"] + 10 + 120
LARGE_RUN_CAP_S = time_limits.CELL_LIMIT_S_BY_SIZE["large"] + 10 + 120


def run_cap(cells):
    from .datasets import SPECS

    sizes = {SPECS[ds].size for cid in cells if (ds := split_cell(cid)[1]) in SPECS}
    if len(sizes) > 1:
        raise ValueError("the vector schedule mixes sizes")
    return LARGE_RUN_CAP_S if "large" in sizes else RUN_CAP_S


CONTROL_CELL = "sqlite_vec1/sift1m"  # the A/A control: this cell and its copy `CONTROL_CELL@aa` are two cells of the queue that run the same arm and dataset
CONTROL_SUFFIX = "@aa"


def build_schedule(
    cells, seed=SEED, control=CONTROL_CELL, needed=NEEDED, needed_spread=NEEDED_SPREAD, spread_limit=SPREAD_LIMIT
):
    """The cells of the study and the control. The order of the runs is built from this by `run-plan --phase queue` (seed, cells, workers config).
    `control` is the registered one; another is for the smoke of the mixed pass on stand-in data (humemai/mmdbbench#648), never a study."""
    cells = sorted(cells)
    assert control in cells, f"the control cell {control} is not among the cells"
    return {
        "seed": seed,
        "cells": cells,
        "control": {"cell": control, "copy": control + CONTROL_SUFFIX},
        "needed": needed,
        "run_cap_s": run_cap(cells),
        **sq.rule_of(needed, needed_spread, spread_limit),
    }


def check_schedule(s):
    """Raise AssertionError unless the control is one of the cells and the counts are the registered ones."""
    assert (
        s["control"]["cell"] in s["cells"]
        and s["control"]["copy"] == s["control"]["cell"] + CONTROL_SUFFIX
        and s["control"]["copy"] not in s["cells"]
    )
    assert s["run_cap_s"] == run_cap(s["cells"]) and s["needed"] >= 1
    return True


def queue_cells(s):
    """The cells the queue runs: every cell plus the control's copy."""
    return sorted(s["cells"] + [s["control"]["copy"]])


def with_client_cells(cells):
    """Each cell, and the same search with each client count (`arm/dataset.4clients`, #1065), which is timed for its throughput."""
    return [
        c for cell in cells for c in (cell, *(client_runner.with_clients(cell, n) for n in client_runner.CLIENT_COUNTS))
    ]


def clients_of(cid):
    """The number of clients the id of a cell, or of its copy, names; None when it names none."""
    cell = real_cell(cid)
    return client_runner.split(cell)[1] if client_runner.counted(cell) else None


def real_cell(queue_cell):
    """The arm/dataset a queue cell runs: the control's copy runs the same as its original."""
    return queue_cell[: -len(CONTROL_SUFFIX)] if queue_cell.endswith(CONTROL_SUFFIX) else queue_cell


def cell_id(arm, dataset):
    return f"{arm}/{dataset}"


def split_cell(cid):
    """(arm, dataset) of a cell, without its client count: the cells of all counts have one data set, one store and one operating point."""
    arm, dataset = client_runner.split(real_cell(cid))[0].split("/", 1)
    return arm, dataset


def small_cells(arms_support):
    return cells_for_size(arms_support, "small")


def cells_for_size(arms_support, size):
    """Every arm offering the metric for a scheduled dataset of this size.

    `arms_support` is {arm: set of metrics}. tiervec is not scheduled.
    """
    from .datasets import SPECS

    out = []
    for arm, metrics in sorted(arms_support.items()):
        for ds, spec in sorted(SPECS.items()):
            if spec.size == size and spec.timed and spec.engine_metric in metrics:
                out.append(cell_id(arm, ds))
    return out


__all__ = [
    "SEED",
    "build_schedule",
    "check_schedule",
    "queue_cells",
    "with_client_cells",
    "clients_of",
    "real_cell",
    "cell_id",
    "split_cell",
    "small_cells",
    "cells_for_size",
    "NEEDED",
    "NEEDED_SPREAD",
    "SPREAD_LIMIT",
    "RUN_CAP_S",
    "CONTROL_CELL",
]
