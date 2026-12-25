"""Money and dates in each database's own type in the table lanes (humemai/mmdbbench#1001)."""

import datetime
import json
import os
import re
import sys
from decimal import Decimal

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "table_lanes"))

import surreal_common  # noqa: E402
import table_arcadedb_links as al  # noqa: E402
import table_cells as cells  # noqa: E402
import table_engines as tl  # noqa: E402
import table_mongo_queries as mq  # noqa: E402
import table_native as nat  # noqa: E402
import table_surreal_queries as sq  # noqa: E402
import table_tpcc as tpcc  # noqa: E402
import table_tpcc_docs as docs  # noqa: E402
import table_tpch as tpch  # noqa: E402

DAY = datetime.datetime(1996, 1, 2, tzinfo=datetime.timezone.utc)
ORDER = ("1", "2", "O", "173665.47", "1996-01-02", "5-LOW", "Clerk#1", "0", "c")  # a line of orders.tbl
EXACT = ["duckdb", "postgresql", "mongodb", "surrealdb", "surrealdb_embedded", "arcadedb_server", "arcadedb_embedded"]


def engine(name):
    return tl.ENGINES[name].__new__(tl.ENGINES[name])


@pytest.mark.parametrize("name", EXACT)
def test_exact_classes_bind_a_decimal_and_their_date_type(name):
    row = engine(name).adapt_row("orders", ORDER)
    assert row[3] == Decimal("173665.47") and isinstance(row[3], Decimal)
    assert row[4] == ("1996-01-02" if name.startswith("arcadedb") or name in ("duckdb", "postgresql") else DAY)


@pytest.mark.parametrize("name", ["sqlite", "arangodb"])
def test_classes_without_the_types_keep_float_and_text_and_say_so(name):
    row = engine(name).adapt_row("orders", ORDER)
    assert type(row[3]) is float and row[4] == "1996-01-02"
    assert "no exact decimal type" in engine(name).STORED_TYPES


def test_every_class_names_its_types():
    assert all("money" in c.STORED_TYPES and "dates" in c.STORED_TYPES for c in tl.ENGINES.values())


def test_arcadedb_declares_decimal_and_date_columns():
    for name in ("arcadedb_server", "arcadedb_embedded"):
        assert tl.ENGINES[name].TYPES["dec"] == "DECIMAL" and tl.ENGINES[name].TYPES["date"] == "DATE"
    doc = al.bind([("p", "dec"), ("d", "date"), ("s", "stamp")], (Decimal("0.10"), DAY, None))
    assert json.dumps(doc, default=str) == '{"p": "0.10", "d": "1996-01-02", "s": null}'


def test_arcadedb_server_reads_a_decimal_without_a_float():
    class Answer:
        status_code, content = 200, b'{"result": [{"s": 12345678901234.567891}]}'

    class Session:
        def request(self, *a, **kw):
            return Answer()

    e = engine("arcadedb_server")
    e.sess, e.url_, e.sid = Session(), "", None
    assert e.query("SELECT sum(p) AS s FROM t") == [(Decimal("12345678901234.567891"),)]


def test_a_stored_date_reads_back_as_iso_text_and_a_time_stamp_keeps_its_time():
    class PlainDate:  # the SDK's class is not a `datetime.date`
        def to_date(self):
            return datetime.date(1996, 1, 2)

    assert [nat.plain(v) for v in (DAY, DAY.date(), PlainDate(), 1)] == ["1996-01-02"] * 3 + [1]
    assert nat.plain(DAY.replace(hour=13)) == DAY.replace(hour=13)


def test_mongodb_get_returns_every_row_of_a_key():
    class Coll:
        def find(self, *a, **kw):
            return iter([{"o_orderkey": 1}, {"o_orderkey": 2}])

    e = engine("mongodb")
    e.schema, e.handles, e.sess = tpch, {"orders": Coll()}, None
    assert e.op_get("orders", "o_custkey", 7, "o_orderkey") == [(1,), (2,)]


def test_answer_rows_are_normalised_after_the_clock(monkeypatch):
    clock = [0.0]

    def slow_plain(v, real=nat.plain):
        clock[0] += 1  # a second of the fake clock for every value: a timed conversion would show
        return real(v)

    class Stub:
        def script(self, stmts):
            return [(DAY, 1)]

    monkeypatch.setattr(nat, "plain", slow_plain)
    monkeypatch.setattr(cells.time, "perf_counter", lambda: clock[0])
    row = cells.run_olap(Stub(), {"workload": "q1"}, "suite", {1: {"stmts": ["SELECT 1"]}}, [["1996-01-02", "1"]], {})
    assert row["answer_ok"] is True and row["answer_cold_ok"] is True, row["answer_note"]
    assert row["max_ms"] == 0 and row["cold_ms"] == 0 and clock[0] > 0
    assert cells._same_row((DAY, 1), ["1996-01-02", "1"])  # the read-backs of the write cells
    assert nat.to_rows([{"d": DAY}], ["d"]) == [(DAY,)]  # an engine hands on what its driver gave


def test_surrealdb_nulls_are_converted_after_the_clock(monkeypatch):
    class Null:  # stands for the client's singleton, which is matched by name
        pass

    clock = [0.0]

    def slow_unnull(v, real=surreal_common.unnull):
        clock[0] += 1
        return real(v)

    class Client:
        def __init__(self, result):
            self.result = result

        def query(self, *a):
            return self

        def execute(self):
            return [self.result]

    monkeypatch.setattr(surreal_common, "unnull", slow_unnull)
    monkeypatch.setattr(cells.time, "perf_counter", lambda: clock[0])
    monkeypatch.setattr(nat, "check_params", lambda *a: None)
    cols = mq.QUERIES[1][2]
    e = engine("surrealdb")
    e.cx = Client([{c: Null() for c in cols}])
    want = {1: {"stmts": ["SELECT 1"]}}
    row = cells.run_olap(e, {"workload": "q1"}, "suite", want, [[None] * len(cols)], {})
    assert row["answer_ok"] is True and row["answer_cold_ok"] is True, row["answer_note"]
    assert row["max_ms"] == 0 and row["cold_ms"] == 0 and clock[0] > 0
    # TPC-C: a transaction's reads come as the client gave them, the rows of the check are converted
    session = docs.SurrealSession.__new__(docs.SurrealSession)
    session.eng = e
    e.cx, before = Client([{"o_carrier_id": Null()}]), clock[0]
    assert isinstance(session.where("orders", {}, ["o_carrier_id"])[0]["o_carrier_id"], Null) and clock[0] == before
    assert session.rows("orders", ["o_carrier_id"], {}) == [(None,)]


def _leaves(v):
    if isinstance(v, dict):
        v = [x for k, x in v.items() if k != "$regex"]
    if isinstance(v, (list, tuple)):
        for x in v:
            yield from _leaves(x)
    else:
        yield v


def test_mongodb_pipelines_compare_with_decimals_and_dates():
    for n, (_, pipeline, *_rest) in mq.QUERIES.items():
        for x in _leaves(pipeline):
            assert not isinstance(x, float), (n, x)
            assert not (isinstance(x, str) and re.fullmatch(r"\d{4}-\d\d-\d\d", x)), (n, x)


def test_surrealql_uses_decimal_and_date_literals():
    for n, text in sq.SURREALQL.items():
        assert not re.search(r"(?<!pd)'\d{4}-\d\d-\d\d'", text), n
        assert not re.search(r"(?<![\w.])\d+\.\d+(?![\w.])", text), n


def test_surrealdb_stores_a_date_column_as_its_date_type():
    surrealdb = pytest.importorskip("surrealdb")
    import table_engine_surrealdb as ts

    doc = ts.with_id(
        tpch, "orders", dict(zip([c for c, _ in tpch.TABLES["orders"]], engine("surrealdb").adapt_row("orders", ORDER)))
    )
    assert doc["o_orderdate"] == surrealdb.PlainDate(1996, 1, 2)


@pytest.mark.parametrize("name", ["arcadedb_server", "duckdb", "postgresql"])
def test_tpcc_binds_exact_money(name):
    money = tpcc.dialect(name).money(0.1 + 0.2)
    assert isinstance(money, Decimal) and money == Decimal("0.30")


def test_tpcc_binds_a_float_where_money_is_a_float():
    assert type(tpcc.dialect("sqlite").money(0.3)) is float
