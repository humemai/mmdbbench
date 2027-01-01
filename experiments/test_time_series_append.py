"""The `append` cell of the time-series lane (humemai/mmdbbench#908): its engines, the file of the next readings, and one real engine (SQLite) end to end on
stand-in data. No docker and no JVM."""

import json
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
for p_ in (os.path.join(HERE, "time_series_lane"), os.path.join(HERE, "table_lanes"), HERE):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import small_pass as sp  # noqa: E402
import table_core as core  # noqa: E402
import time_series_cells as tc  # noqa: E402
import time_series_data as data  # noqa: E402
import time_series_engines as te  # noqa: E402


@pytest.fixture(scope="module")
def root(tmp_path_factory):
    r = str(tmp_path_factory.mktemp("tsappend"))
    p = data.PROFILES["micro"]
    man = data.generate(r, p["scale"], interval=p["interval"], standin=True)
    data.make_append(r, man, p["append_warm"] + p["append_steps"])
    return r


def test_the_cell_is_scheduled_for_the_engines_of_the_pass_only():
    assert set(tc.APPEND_ENGINES) == set(sp.backends("time_series").split(",")) | {"humemdb_server"}  # run when named
    for b in tc.APPEND_ENGINES:
        cls = te.ENGINES.get(b)
        assert cls is None or cls.APPEND_FORM  # the four ArcadeDB variants and humemdb register on import elsewhere
    got = [c for c in tc.cell_list(["sqlite", "duckdb"], "devops_small") if c["workload"] == tc.APPEND]
    assert [(c["backend"], c["lane"], c["durability_class"]) for c in got] == [
        ("sqlite", tc.LANE_WRITE, "bounded"),
        ("duckdb", tc.LANE_WRITE, "bounded"),
    ]
    assert tc.is_write(got[0]) and tc.APPEND not in tc.INGEST
    counted = [c for c in tc.cell_list(["sqlite"], "devops_small") if c["workload"].startswith("append.")]
    assert [c["workload"] for c in counted] == ["append.1clients", "append.2clients", "append.4clients"]
    assert all(tc.is_write(c) and c["lane"] == tc.LANE_WRITE for c in counted)
    assert data.PROFILES["small"]["append_steps"] == 1000 and tc.APPEND_BUDGET_S == 60


def test_the_append_file_continues_the_loaded_data_and_is_hashed(root):
    man = json.load(open(os.path.join(root, "inputs.json")))
    assert not core.verify_inputs(root, man) and len(man["files"]) == 2
    schema, steps = data.read_steps(data.files_of(root, "append"))
    p = data.PROFILES["micro"]
    assert len(steps) == p["append_warm"] + p["append_steps"] == man["append"]["steps"]
    t1, step = data.parse_iso(data.END), data.parse_interval(p["interval"])
    times = [{r[len(schema.m[m][0])] for m, rows in s.items() for r in rows} for s in steps]
    assert times == [{t1 + i * step} for i in range(len(steps))]
    assert all(len(rows) == p["scale"] for s in steps for rows in s.values()) and len(steps[0]) == 9
    # the loaded file is what it was without the append file
    assert data.table_digests(data.files_of(root)) == man["tables"]


def test_a_longer_run_that_differs_from_the_loaded_data_stops_the_data_step(tmp_path):
    p = data.PROFILES["micro"]
    man = data.generate(str(tmp_path), p["scale"], interval=p["interval"], standin=True)
    man["generator"]["seed"] += 1
    with pytest.raises(SystemExit, match="differs from the loaded data"):
        data.make_append(str(tmp_path), man, 3)
    assert not data.files_of(str(tmp_path), "append")


def _run(root, tmp_path, engine_class, budget_s=tc.APPEND_BUDGET_S):
    if engine_class is not te.TsDuckDB:
        pytest.importorskip("sqlean")
    store = str(tmp_path / "store")
    engine_class().load(root, store)
    eng = engine_class()
    eng.open(store, str(tmp_path / "run"), True)
    man = json.load(open(os.path.join(root, "inputs.json")))
    row = {}
    tc.run_append(eng, {"tables": man["tables"]}, data.files_of(root, "append"), "micro", row, None, budget_s=budget_s)
    eng.close()
    return row


def test_sqlite_appends_every_step_and_the_check_holds(root, tmp_path):
    row = _run(root, tmp_path, te.TsSQLite)
    assert row["answer_ok"], row["answer_note"]
    assert (row["ops"], row["warm_ops"], row["points_per_step"]) == (10, 2, 72)
    assert set(row["metrics"]) == {"median_ms"} and row["points_per_s"] > 0 and row["append_atomic"]


@pytest.mark.parametrize("clients", [1, 4])
def test_several_clients_add_each_step_once_and_the_check_holds(root, tmp_path, monkeypatch, clients):
    pytest.importorskip("sqlean")
    monkeypatch.setenv("MMDB_CLIENTS_RUN_S", "30")  # the steps end first
    store = str(tmp_path / "store")
    te.TsSQLite().load(root, store)
    eng = te.TsSQLite()
    eng.open(store, str(tmp_path / "run"), True)
    man = json.load(open(os.path.join(root, "inputs.json")))
    params = {"tables": man["tables"]}
    try:
        row = tc.run_append_clients(eng, clients, params, data.files_of(root, "append"), "micro", {}, None)
        assert row["answer_ok"], row["answer_note"]
        assert (row["ops"], row["warm_ops"], row["points_per_step"], row["clients"]) == (10, 2, 72, clients)
        assert row["steps_used_up"] and row["ops_per_s"] > 0 and row["points_per_s"] > 0
    finally:
        eng.close()


def test_a_failed_check_after_several_clients_leaves_no_figure(root, tmp_path, monkeypatch):
    pytest.importorskip("sqlean")
    monkeypatch.setenv("MMDB_CLIENTS_RUN_S", "30")
    monkeypatch.setattr(tc, "check_appended", lambda *a: ["table counts differ"])
    store = str(tmp_path / "store")
    te.TsSQLite().load(root, store)
    eng = te.TsSQLite()
    eng.open(store, str(tmp_path / "run"), True)
    params = {"tables": json.load(open(os.path.join(root, "inputs.json")))["tables"]}
    try:
        row = tc.run_append_clients(eng, 2, params, data.files_of(root, "append"), "micro", {}, None)
    finally:
        eng.close()
    assert not row["answer_ok"] and "table counts" in row["answer_note"]
    assert row["metrics"] == {} and "ops_per_s" not in row and "points_per_s" not in row


def test_duckdb_appends_every_step_and_the_check_holds(root, tmp_path):
    """Skipped in CI, which has no DuckDB package; run by hand with `--with duckdb==2.0.1`."""
    pytest.importorskip("duckdb")
    row = _run(root, tmp_path, te.TsDuckDB)
    assert row["answer_ok"], row["answer_note"]
    assert (row["ops"], row["points_per_step"], row["append_form"]) == (10, 72, te.TsDuckDB.APPEND_FORM)
    assert row["points_per_s"] > 0 and row["append_atomic"]


def test_the_time_budget_ends_the_timed_part(root, tmp_path):
    row = _run(root, tmp_path, te.TsSQLite, budget_s=0)
    assert row["answer_ok"] and row["ops"] == 1


class _ChangesOneValue(te.TsSQLite):
    def append_step(self, step):
        m = next(iter(step))
        rows = [step[m][0][:-1] + (step[m][0][-1] + 1,)] + step[m][1:]
        super().append_step({**step, m: rows})


def test_a_wrong_newest_value_is_wrong_and_shows_no_time(root, tmp_path):
    row = _run(root, tmp_path, _ChangesOneValue)
    assert not row["answer_ok"] and "newest points differ" in row["answer_note"]
    assert row["metrics"] == {} and "median_ms" not in row and "points_per_s" not in row
