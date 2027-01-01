"""The TPC-C transactions of the table lane (humemai/mmdbbench#993) at 1 warehouse with few transactions: SQLite, HumemDB, DuckDB and embedded SurrealDB, and no network.

A database whose package is not installed is skipped. PostgreSQL, MongoDB, ArangoDB and served SurrealDB need their server or their JVM and are not run here.
"""

import argparse
import copy
import functools
import importlib.util
import json
import os
import sys
import time
import types

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "table_lanes"))
import table_analyze as analyze  # noqa: E402
import table_cells as cells  # noqa: E402
import table_cli as cli  # noqa: E402
import table_core as core  # noqa: E402
import table_driver as driver  # noqa: E402
import table_engines as engines  # noqa: E402
import table_tpcc as tpcc  # noqa: E402
import table_tpcc_docs as tpcc_docs  # noqa: E402

PACKAGE = {"sqlite": "sqlean", "humemdb": "humemdb", "duckdb": "duckdb", "surrealdb_embedded": "surrealdb_embedded"}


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
        (backend, workload)
        for backend in ("sqlite", "mongodb")
        for workload in ("tpcc.1clients", "tpcc.2clients", "tpcc.4clients")
    ]
    assert all(cells.is_write(c) and core.store_name(c) == f"{c['backend']}.tpcc_small" for c in on)
    assert {c["scale"] for c in on} == {"tpcc_small"} and core.size_of_scale(tpcc.scale_of(100)) == "large"
    import mixed_pass

    for c in on:  # every count, 1 included, runs in the same part of a mixed pass, so on the same CPU quota
        cid = core.cell_id(c)
        assert mixed_pass.in_part(cid, "clients") and not mixed_pass.in_part(cid, "one"), cid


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
        cell = {"workload": tpcc.workload_of(clients)}
        # the fixed stream, each run once; a refused write is sent again as in the lane (DuckDB refuses the writes that conflict)
        row = tpcc.run_cell(eng, cell, {}, transactions=200, warm=20, pilot=True, lane_retries=True)
        row.update(tpcc.verdict(eng, row.pop("pending_check")))
    finally:
        eng.close()
    assert row["answer_ok"], row["answer_note"]
    assert row["ops"] == 200 and row["failed_transactions"] == 0 and row["clients"] == clients
    assert all(row["transactions"][t]["count"] == n * 2 for t, n in tpcc.MIX.items())
    tails = [row, *row["transactions"].values()]  # 200 transactions: a p95, and no p99 of so few
    assert all(x["p95_ms"] > 0 and x["p99_ms"] is None for x in tails)


@pytest.mark.parametrize("clients", [1, 4])
def test_the_lane_cell_goes_round_the_stream_for_the_window_and_the_conditions_hold(loaded, clients, monkeypatch):
    monkeypatch.setenv(tpcc.client_runner.RUN_ENV, "10")  # long enough to go round the stream on a loaded machine
    # few deliveries: the small store of the test must not run out of new orders in a district while the short stream goes round
    monkeypatch.setattr(
        tpcc, "MIX", {"new_order": 86, "payment": 4, "order_status": 4, "delivery": 2, "stock_level": 4}
    )
    eng = _open(loaded, f"window-{clients}")
    try:
        # one deck of 100 has the exact mix, so every round of it repeats the same orders and deliveries
        row = tpcc.run_cell(eng, {"workload": tpcc.workload_of(clients)}, {}, transactions=100, warm=4)
        row.update(tpcc.verdict(eng, row.pop("pending_check")))
    finally:
        eng.close()
    assert row["answer_ok"], row["answer_note"]  # the check counts every run of a repeated transaction
    assert (
        row["ops"] > 100 and row["run_limit_s"] == 10 and row["total_s"] > 9.9
    )  # the window starts at the release, the wall figure at the first client
    assert sum(t["count"] for t in row["transactions"].values()) == row["ops"]


def test_the_customer_of_a_last_name_is_the_middle_one_in_byte_order(loaded):
    eng = _open(loaded, "names")
    try:
        # byte order is Bbb, Zzz, aaa, so the middle one is Zzz; a locale order (aaa, Bbb, Zzz) would take Bbb
        session = tpcc.session(eng)
        for c, first in ((1, "aaa"), (2, "Bbb"), (3, "Zzz")):
            names = {"c_last": "MIXEDCASE", "c_first": first}
            if loaded[0] == "surrealdb_embedded":
                session.change("customer", {"c_w_id": 1, "c_d_id": 1, "c_id": c}, names)
            else:
                eng.exec(
                    f"UPDATE customer SET c_last = 'MIXEDCASE', c_first = '{first}' WHERE c_w_id = 1 AND c_d_id = 1 AND c_id = {c}"
                )
        if loaded[0] == "surrealdb_embedded":  # its transactions pick the customer inside their query
            vars = {"w": 1, "d": 1}
            picked = session._block([*session._pick({"c_last": "MIXEDCASE"}, "w", "d", vars), "$c"], vars)
            assert 3 in picked
        assert session._customer(1, 1, {"c_last": "MIXEDCASE"}) == 3
    finally:
        eng.close()


def test_a_new_order_with_an_unused_item_leaves_nothing(loaded):
    eng = _open(loaded, "rollback")
    try:
        txn = copy.deepcopy(next(x for x in tpcc.stream(1, 100) if x[0] == "new_order"))
        txn[1]["lines"][-1][0] = tpcc.tpcc_data.ITEMS + 1
        assert tpcc.session(eng).op(txn)[1] == "rolled back"
        assert tpcc.check(eng, 1) == []
        assert len(tpcc.session(eng).rows("orders", ["o_id"], {})) == 30000
    finally:
        eng.close()


class LostNextOrderId(tpcc.TpccSession):
    """A New-Order whose update of the district's next order id is lost: another writer put the old value back."""

    def new_order(self, p, done):
        super().new_order(p, done)
        self.x("UPDATE district SET d_next_o_id = d_next_o_id - 1 WHERE d_w_id = ? AND d_id = ?", (p["w"], p["d"]))


class LostNextOrderIdInDocuments(tpcc_docs.SurrealScriptSession):
    def new_order(self, p, done):
        super().new_order(p, done)
        self.change("district", {"d_w_id": p["w"], "d_id": p["d"]}, incs={"d_next_o_id": -1})


def test_a_lost_update_of_the_next_order_id_is_caught(loaded):
    eng = _open(loaded, "lost")
    try:
        txn = next(x for x in tpcc.stream(1, 100) if x[0] == "new_order" and not x[1].get("rollback"))
        broken = LostNextOrderIdInDocuments if loaded[0] == "surrealdb_embedded" else LostNextOrderId
        assert broken(eng).op(txn)[1] == "committed"
        assert any(b.startswith("2:") for b in tpcc.check(eng, 1))
    finally:
        eng.close()


def test_a_row_that_must_exist_and_is_missing_is_a_wrong_answer(loaded):
    """The oldest new order has no row in `orders` (ArcadeData/arcadedb#15998 gave such answers): the database answered wrongly, the harness did not crash."""
    if loaded[0] == "surrealdb_embedded":
        pytest.skip("its transaction is one script, with no read in the client")
    eng = _open(loaded, "missing")
    try:
        eng.exec("DELETE FROM orders WHERE o_w_id = 1 AND o_d_id = 1 AND o_id > 2100")
        with pytest.raises(tpcc.client_runner.WrongAnswer, match=r"no row in orders for the key \(1, 1, 2101\)"):
            tpcc.session(eng).op(("delivery", {"w": 1, "carrier": 1}))
    finally:
        eng.close()


@pytest.mark.parametrize("clients", [1, 4])
def test_a_wrong_answer_in_a_client_makes_the_row_wrong(loaded, clients, monkeypatch):
    name, work, store = loaded
    if name == "surrealdb_embedded":
        pytest.skip("its transaction is one script, with no read in the client")
    # the fixed stream once through, however long it takes: it holds the Delivery that reads the deleted orders, which a slow engine on a loaded machine
    # does not reach in a timed window; a refused write is sent again as in the lane
    monkeypatch.setattr(
        tpcc, "run_cell", functools.partial(tpcc.run_cell, transactions=200, warm=20, pilot=True, lane_retries=True)
    )
    cell = {
        "backend": name,
        "lane": "table_oltp",
        "scale": "tpcc_1w",
        "workload": tpcc.workload_of(clients),
        "durability_class": "bounded",
    }
    eng = engines.ENGINES[name](cpus="0", mem_gb=2)
    eng.schema = tpcc.SCHEMA
    rows = []

    def body(row, on_cap):
        eng.exec("DELETE FROM orders WHERE o_w_id = 1 AND o_id > 2100")
        row.update(cells.run_oltp(eng, cell, None, row))

    run_dir = str(work / f"wrong-{clients}")
    cells.run_envelope(cell, eng, store, run_dir, "0", lambda r, hard: rows.append(r), True, body, cold_start=False)
    (row,) = rows
    assert row["outcome"] == "wrong" and row["answer_ok"] is False, row.get("error")
    assert "which must have one" in row["answer_note"] and "pending_check" not in row and row["valid"]


class _Refusing:
    """A dialect whose first commit is refused: what an optimistic engine does with a transaction that read what another one was changing."""

    def __init__(self):
        self.commits = 0

    def open(self, eng):
        pass

    def begin(self, eng, read_only):
        pass

    def rollback(self, eng):
        pass

    def commit(self, eng):
        self.commits += 1
        if self.commits == 1:
            raise RuntimeError("conflict")

    def is_conflict(self, eng, exc):
        return "conflict" in str(exc)


def test_a_missing_row_in_a_transaction_that_is_refused_and_run_again_is_not_a_wrong_answer(monkeypatch):
    monkeypatch.setattr(tpcc, "dialect", lambda name: _Refusing())

    class Once(tpcc.TpccSession):
        tries = 0

        def delivery(self, p, done):
            self.tries += 1
            if self.tries == 1:
                self.found([], "orders", (1, 1, 2101))

    session = Once(types.SimpleNamespace(name="x"))
    assert session.op(("delivery", {}))[1:3] == ("committed", 1) and session.tries == 2


def test_a_document_read_that_must_find_a_row_says_which_key():
    with pytest.raises(tpcc.client_runner.WrongAnswer, match=r"no row in orders for the key \(1, 2, 3\)"):
        tpcc_docs.DocSession.must(None, [], "orders", {"o_w_id": 1, "o_d_id": 2, "o_id": 3})


@pytest.mark.parametrize("total", [None, 0, 0.0])
def test_a_delivered_order_without_an_amount_is_a_wrong_answer(total):
    class NoLines(tpcc_docs.DocSession):
        stamp = "now"

        def __init__(self):
            pass

        def where(self, table, eq, cols, order=None, desc=False, limit=None):
            return [{c: 1 for c in cols}]

        drop = change = lambda self, *a, **k: None

        def total(self, table, eq, col):
            return total

    with pytest.raises(tpcc.client_runner.WrongAnswer, match="no row in order_line"):
        NoLines().delivery({"w": 1, "carrier": 2}, [])


def test_a_cell_with_a_failed_transaction_says_so_in_the_table():
    cell = {"outcome": "answered", "short": False, "index_mean": None, "failed_transactions": 2}
    assert "**2 transactions failed**" in analyze.table({"cells": {"sqlite/table_oltp/tpcc_small/tpcc@bounded": cell}})


def test_the_check_runs_after_the_cell_on_the_store_the_cell_left(loaded, monkeypatch, capsys):
    """`run_envelope` leaves the run's copy of the store and no verdict; `check-one`, the driver's second process, opens that copy and gives it."""
    name, work, store = loaded
    monkeypatch.setattr(tpcc, "run_cell", functools.partial(tpcc.run_cell, transactions=100, warm=10))
    cell = {
        "backend": name,
        "lane": "table_oltp",
        "scale": "tpcc_1w",
        "workload": "tpcc",
        "durability_class": "bounded",
    }
    eng = engines.ENGINES[name](cpus="0", mem_gb=2)
    eng.schema = tpcc.SCHEMA
    run_dir = str(work / "envelope")
    rows = []

    def body(row, on_cap):
        row.update(cells.run_oltp(eng, cell, None, row))

    cells.run_envelope(cell, eng, store, run_dir, "0", lambda r, hard: rows.append(r), True, body, cold_start=False)
    (row,) = rows
    assert row["outcome"] == "not checked" and "answer_ok" not in row, row.get("error")
    a = argparse.Namespace(
        cell_json=json.dumps(cell), pending=json.dumps(row["pending_check"]), cpus="0", mem_gb=2, durability="bounded"
    )
    capsys.readouterr()
    assert cli.cmd_check_one(a) == 0
    res = json.loads(capsys.readouterr().out.split("CHECK ", 1)[1])
    assert res == {"answer_ok": True, "answer_note": ""}


# a stand-in for the lane's CLI: `run-one` prints a row that waits for its check, `check-one` uses 600 MiB and some seconds
STAND_IN = """
import json, sys, time
arg = lambda name: sys.argv[sys.argv.index(name) + 1]
if sys.argv[1] == "run-one":
    print("ROW " + json.dumps({**json.loads(arg("--cell-json")), "outcome": "not checked", "error": "x", "metrics": {"ops_per_s": 1.0}, "pending_check": {"seconds": SECONDS}}))
    time.sleep(0.5)
else:
    open(arg("--work") + "/checking", "w").close()
    used = b"x" * (600 * 1024 * 1024)
    time.sleep(json.loads(arg("--pending"))["seconds"])
    print("CHECK " + json.dumps({"answer_ok": True, "answer_note": ""}))
"""


def _driven(tmp_path, monkeypatch, seconds, extra):
    script = tmp_path / "stand_in.py"
    script.write_text(STAND_IN.replace("SECONDS", str(seconds)))
    monkeypatch.setattr(driver, "CLI", str(script))
    cell = {
        "backend": "sqlite",
        "lane": "table_oltp",
        "scale": "tpcc_1w",
        "workload": "tpcc",
        "durability_class": "bounded",
    }
    ctx = {"work": str(tmp_path), "data_root": str(tmp_path), "mem_gb": 1, "allow_foreign": True}
    cpu = str(min(os.sched_getaffinity(0)))
    run = driver.Run(cell, cpu, cpu, ctx, "data", "solo", extra)
    while not run.poll():
        time.sleep(0.05)
    return run.finish(ctx)


@pytest.mark.parametrize("real_scope", [False, True])
def test_a_large_and_slow_check_changes_neither_the_peak_nor_the_outcome(tmp_path, monkeypatch, real_scope):
    if real_scope and not core.can_scope():
        pytest.skip("no systemd scope can be made here")
    if not real_scope:  # the peak is read from a stand-in: 100 MiB while the cell runs, 900 once the check has started
        monkeypatch.setattr(driver.sq, "cgroup_prefix", lambda *a: [])
        read = lambda pid: 900.0 if (tmp_path / "checking").exists() else 100.0  # noqa: E731
        monkeypatch.setattr(driver.memory_peak, "Watch", functools.partial(driver.memory_peak.Watch, read=read))
    monkeypatch.setenv("MMDB_CELL_LIMIT_S", "1")  # the check takes longer than the limit of the whole cell
    row = _driven(tmp_path, monkeypatch, 2, {"need_mb": 2000, "cgroup": True})
    assert row["outcome"] == "answered" and row["answer_ok"] and "error" not in row and "pending_check" not in row, row
    assert row["cgroup_peak_mib"] is not None and row["cgroup_peak_mib"] < 500
    assert row["check_s"] >= 2 and row["t1"] - row["t0"] < row["check_s"] + 1.5


def test_a_check_over_its_own_limit_says_so_and_is_not_over_cap(tmp_path, monkeypatch):
    monkeypatch.setenv(core.CHECK_LIMIT_ENV, "0.5")
    row = _driven(tmp_path, monkeypatch, 60, {})
    assert row["outcome"] == "error" and "the check after the cell was stopped" in row["error"], row
    assert row["metrics"] == {} and row["check_s"] < 10


def test_a_damaged_data_folder_is_refused(tmp_path):
    out = tpcc.data_dir(str(tmp_path), 1)
    assert tpcc.data_dir(str(tmp_path), 1) == out and os.listdir(tmp_path) == ["tpcc-data-1"]
    with open(os.path.join(out, "item.tbl"), "a") as fh:
        fh.write("x\n")
    with pytest.raises(SystemExit, match="item.tbl does not have the SHA-256"):
        tpcc.data_dir(str(tmp_path), 1)


def test_only_the_two_study_sizes_take_their_scale_names():
    assert [tpcc.scale_of(n) for n in (1, 10, 100, 1000)] == ["tpcc_1w", "tpcc_small", "tpcc_large", "tpcc_1000w"]
    assert core.is_client_cell("a/table/s/tpcc.4clients@bounded") and core.is_client_cell("a/key_value/s/C.1clients@-")


def test_a_database_with_exact_types_stores_money_and_dates_in_them(loaded):
    if loaded[0] != "surrealdb_embedded":
        pytest.skip("the SQL engines' types are humemai/mmdbbench#1001")
    eng = _open(loaded, "types")
    try:
        txn = next(x for x in tpcc.stream(1, 100) if x[0] == "payment")
        assert tpcc.session(eng).op(txn)[1] == "committed"
        got = eng.cx.query(
            "RETURN (SELECT type::of(h_amount) AS money, type::of(h_date) AS date FROM history LIMIT 1)[0]"
        ).execute()[-1]
        assert got == {"money": "decimal", "date": "datetime"}
        assert tpcc.check(eng, 1) == []
    finally:
        eng.close()
