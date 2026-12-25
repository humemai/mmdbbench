"""The TPC-C transactions of the table lane (humemai/mmdbbench#993) at 1 warehouse with few transactions: SQLite, HumemDB and DuckDB, and no network.

A database whose package is not installed is skipped. PostgreSQL and ArcadeDB need their server or their JVM and are not run here.
"""

import copy
import importlib.util
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "table_lanes"))
import table_cells as cells  # noqa: E402
import table_core as core  # noqa: E402
import table_engines as engines  # noqa: E402
import table_tpcc as tpcc  # noqa: E402

PACKAGE = {"sqlite": "sqlean", "humemdb": "humemdb", "duckdb": "duckdb"}


def test_the_streams_are_the_published_ones():
    for warehouses, want in tpcc.STREAM_SHA256.items():
        assert tpcc.stream_sha256(warehouses) == want


def test_the_stream_follows_the_mix_and_the_input_rules():
    s = tpcc.stream(10, 10000)
    assert {t: sum(k == t for k, _ in s) for t in tpcc.MIX} == {t: n * 100 for t, n in tpcc.MIX.items()}
    orders = [p for k, p in s if k == "new_order"]
    lines = [(p["w"], line) for p in orders for line in p["lines"]]
    assert 0.005 < sum(bool(p.get("rollback")) for p in orders) / len(orders) < 0.015
    assert 0.005 < sum(w != line[1] for w, line in lines) / len(lines) < 0.015
    paid = [p for k, p in s if k == "payment"]
    assert 0.12 < sum(p["c_w"] != p["w"] for p in paid) / len(paid) < 0.18
    load = tpcc.tpcc_data.c_load(tpcc.SEED)
    delta = abs(tpcc.c_run(tpcc.SEED) - load)
    assert 65 <= delta <= 119 and delta not in (96, 112)


def test_the_tpcc_cells_are_off_by_default():
    assert not [c for c in cells.cell_list(["sqlite"], "tpch_small") if tpcc.is_tpcc(c["workload"])]
    on = [c for c in cells.cell_list(["sqlite", "mongodb"], "tpch_small", True) if tpcc.is_tpcc(c["workload"])]
    assert [(c["backend"], c["workload"]) for c in on] == [
        ("sqlite", "tpcc"),
        ("sqlite", "tpcc.4clients"),
        ("sqlite", "tpcc.16clients"),
    ]
    assert all(cells.is_write(c) and core.store_name(c) == "sqlite.tpcc" for c in on)


@pytest.fixture(scope="module", params=list(PACKAGE))
def loaded(request, tmp_path_factory):
    name = request.param
    if importlib.util.find_spec(PACKAGE[name]) is None:
        pytest.skip(f"{PACKAGE[name]} is not installed")
    work = tmp_path_factory.mktemp(f"tpcc-{name}")
    eng = engines.ENGINES[name](cpus="0", mem_gb=2)
    eng.schema = tpcc.SCHEMA
    store = str(work / "store")
    eng.load(tpcc.data_dir(str(work), 1), store)
    return name, work, store


def _open(loaded, tag):
    name, work, store = loaded
    eng = engines.ENGINES[name](cpus="0", mem_gb=2)
    eng.open(store, str(work / tag), True)
    return eng


@pytest.mark.parametrize("clients", [1, 4])
def test_a_cell_runs_the_mix_and_the_conditions_hold(loaded, clients):
    eng = _open(loaded, f"cell-{clients}")
    try:
        row = tpcc.run_cell(eng, {"workload": tpcc.workload_of(clients)}, {}, transactions=200, warm=20)
    finally:
        eng.close()
    assert row["answer_ok"], row["answer_note"]
    assert row["ops"] == 200 and row["failed_transactions"] == 0 and row["clients"] == clients
    assert all(row["transactions"][t]["count"] == n * 2 for t, n in tpcc.MIX.items())


def test_a_new_order_with_an_unused_item_leaves_nothing(loaded):
    eng = _open(loaded, "rollback")
    try:
        txn = copy.deepcopy(next(x for x in tpcc.stream(1, 100) if x[0] == "new_order"))
        txn[1]["lines"][-1][0] = tpcc.tpcc_data.ITEMS + 1
        assert tpcc.TpccSession(eng).op(txn)[1] == "rolled back"
        assert tpcc.check(eng, 1) == []
        assert eng.fetch("SELECT count(*) FROM orders")[0][0] == 30000
    finally:
        eng.close()


class LostNextOrderId(tpcc.TpccSession):
    """A New-Order whose update of the district's next order id is lost: another writer put the old value back."""

    def new_order(self, p, done):
        super().new_order(p, done)
        self.x("UPDATE district SET d_next_o_id = d_next_o_id - 1 WHERE d_w_id = ? AND d_id = ?", (p["w"], p["d"]))


def test_a_lost_update_of_the_next_order_id_is_caught(loaded):
    eng = _open(loaded, "lost")
    try:
        txn = next(x for x in tpcc.stream(1, 100) if x[0] == "new_order" and not x[1].get("rollback"))
        assert LostNextOrderId(eng).op(txn)[1] == "committed"
        assert any(b.startswith("2:") for b in tpcc.check(eng, 1))
    finally:
        eng.close()
