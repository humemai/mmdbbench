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
import table_analyze as analyze  # noqa: E402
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
    on = [c for c in cells.cell_list(["sqlite", "mongodb"], "tpch_small", 10) if tpcc.is_tpcc(c["workload"])]
    assert [(c["backend"], c["workload"]) for c in on] == [
        ("sqlite", "tpcc"),
        ("sqlite", "tpcc.4clients"),
        ("sqlite", "tpcc.16clients"),
    ]
    assert all(cells.is_write(c) and core.store_name(c) == "sqlite.tpcc_small" for c in on)
    assert {c["scale"] for c in on} == {"tpcc_small"} and core.size_of_scale(tpcc.scale_of(100)) == "large"
    assert [core.is_client_cell(core.cell_id(c)) for c in on] == [False, True, True]


@pytest.mark.parametrize("over", ["sqlite", "sqlite.tpcc_large"])
def test_a_load_over_its_limit_drops_the_rows_of_its_own_store_only(tmp_path, over):
    rows = [
        {"backend": "sqlite", "scale": "tpch_small", "workload": "insert"},
        {"backend": "sqlite", "scale": "tpcc_small", "workload": "tpcc"},
        {"backend": "sqlite", "scale": "tpcc_large", "workload": "tpcc.4clients"},
    ]
    core.write_json_atomic(
        core.load_over_cap_path(str(tmp_path), over), {"name": over, "scale": "x", "cap_s": 1, "error": "e"}
    )
    if "." in over:
        core.write_json_atomic(
            core.load_over_cap_path(str(tmp_path), over),
            {"name": over, "scale": "tpcc_large", "cap_s": 1, "error": "e"},
        )
    kept = core.without_over_cap_loads(str(tmp_path), rows)
    assert [r["scale"] for r in kept] == (["tpch_small", "tpcc_small"] if "." in over else ["tpcc_small", "tpcc_large"])
    with_forms = core.with_load_over_cap(str(tmp_path), [(dict(r, lane="table_oltp"), {}) for r in rows])
    assert [c["scale"] for c, f in with_forms if not f] == [r["scale"] for r in kept]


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
        row.pop("post_check")(row)
    finally:
        eng.close()
    assert row["answer_ok"], row["answer_note"]
    assert row["ops"] == 200 and row["failed_transactions"] == 0 and row["clients"] == clients
    assert all(row["transactions"][t]["count"] == n * 2 for t, n in tpcc.MIX.items())


def test_the_customer_of_a_last_name_is_the_middle_one_in_byte_order(loaded):
    eng = _open(loaded, "names")
    try:
        # byte order is Bbb, Zzz, aaa, so the middle one is Zzz; a locale order (aaa, Bbb, Zzz) would take Bbb
        for c, first in ((1, "aaa"), (2, "Bbb"), (3, "Zzz")):
            eng.exec(
                f"UPDATE customer SET c_last = 'MIXEDCASE', c_first = '{first}' WHERE c_w_id = 1 AND c_d_id = 1 AND c_id = {c}"
            )
        assert tpcc.TpccSession(eng)._customer(1, 1, {"c_last": "MIXEDCASE"}) == 3
    finally:
        eng.close()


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


def test_a_cell_with_a_failed_transaction_says_so_in_the_table():
    cell = {"outcome": "answered", "short": False, "index_mean": None, "failed_transactions": 2}
    assert "**2 transactions failed**" in analyze.table({"cells": {"sqlite/table_oltp/tpcc_small/tpcc@bounded": cell}})
