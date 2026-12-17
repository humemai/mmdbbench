"""A restart reads the first valid runs of a cell in the order the verdict does: the order they finished, not the order they started (humemai/mmdbbench#731).
If runs of one cell finish out of start order across the first-three boundary, the restart's three-versus-five spread decision must see the figures the verdict will read."""

import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _d in (HERE, os.path.join(HERE, "table_lanes")):
    if _d not in sys.path:
        sys.path.insert(0, _d)

import table_core as core  # noqa: E402
import table_driver as driver  # noqa: E402
from vector_lane import __main__ as vl  # noqa: E402
from vector_lane import verdict as vv  # noqa: E402

# five valid runs of one cell: (name, start, end, figure). The first run to start finishes last, so start order and finish order differ in the first three.
RUNS = [
    ("a", 1.0, 50.0, 8.0),
    ("b", 2.0, 10.0, 2.0),
    ("c", 3.0, 11.0, 3.0),
    ("d", 4.0, 12.0, 4.0),
    ("e", 5.0, 13.0, 5.0),
]
FINISH = [r[0] for r in sorted(RUNS, key=lambda r: r[2])]
FIG = {r[0]: r[3] for r in RUNS}


def _write(path, rows):
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")


def test_table_restart_figures_follow_finish_order(tmp_path):
    cell = {"backend": "x", "lane": "table_olap", "scale": "s", "workload": "q1", "durability_class": "-"}
    rows = [
        dict(
            cell,
            mode="parallel",
            role="data",
            valid=True,
            run="r1",
            mixed_pass=None,
            t0=t0,
            t1=t1,
            metrics={"p50_ms": fig},
        )
        for _, t0, t1, fig in RUNS
    ]
    _write(tmp_path / "rows.jsonl", rows)
    ctx = {"work": str(tmp_path), "run_name": "r1"}
    got = driver.have_figures(ctx, {core.cell_id(cell)})[core.cell_id(cell)]
    want = [core.run_figure(r) for r in sorted(rows, key=lambda r: r["t1"])]
    assert got == want
    assert got[0] != core.run_figure(rows[0])  # the slow-finishing first starter is not first
    # the verdict's own ordering (`table_analyze.verdicts`): the same list
    assert got == [core.run_figure(r) for r in sorted(rows, key=lambda r: r.get("t1") or r.get("t0", 0.0))]


def test_vector_restart_figures_follow_finish_order(tmp_path):
    rows, log = [], []
    for name, start, end, fig in RUNS:
        rows.append(
            {
                "exec_id": name,
                "mode": "parallel",
                "role": "data",
                "outcome": "ok",
                "mixed_pass": None,
                "p50_ms": fig,
                "qps": 1.0,
                "ingest_s": 1.0,
            }
        )
        log.append(
            {"exec_id": name, "cell": "c1", "start": start, "end": end, "foreign_busy_cores": 0.0, "mixed_pass": None}
        )
    _write(tmp_path / "rows.jsonl", rows)
    _write(tmp_path / "queue.jsonl", log)
    got = vl.valid_figures(str(tmp_path / "rows.jsonl"), str(tmp_path / "queue.jsonl"))["c1"]
    want = [vv.run_figure(next(r for r in rows if r["exec_id"] == n)) for n in FINISH]
    assert all(math.isclose(a, b) for a, b in zip(got, want)) and len(got) == len(want)
    start_order = [vv.run_figure(r) for r in rows]
    assert got != start_order
