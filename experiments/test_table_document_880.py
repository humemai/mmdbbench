"""The audit of the table and document lanes (humemai/mmdbbench#880): each item is a place where one database was timed on other work than another, or where a check passed a wrong
answer. One test per item; none needs a container or a client package (the live runs are the smoke runs in the pull request)."""

import http.server
import os
import re
import sys
import threading

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
DL = os.path.join(HERE, "document_lanes")
TL = os.path.join(HERE, "table_lanes")
for p_ in (HERE, DL, TL):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import document_cells as dc  # noqa: E402
import document_engines as de  # noqa: E402
import document_indexes as idx  # noqa: E402
import table_cells as cells  # noqa: E402
import table_core as core  # noqa: E402
import table_engines as tl  # noqa: E402
import table_tpch as tpch  # noqa: E402


def read(p):
    return open(os.path.join(HERE, p), encoding="utf-8").read()


# ---------------------------------------------------------------- the checks of the table lane


def test_a_reordered_answer_is_a_tie_only_when_the_order_by_columns_agree():
    want = [["A", "x", 3], ["B", "y", 2], ["C", "z", 2]]  # ORDER BY the third column, descending
    tied = [["A", "x", 3], ["C", "z", 2], ["B", "y", 2]]
    wrong = [["B", "y", 2], ["A", "x", 3], ["C", "z", 2]]
    assert core.rows_equal(tied, want, order_cols=(2,)) == (True, "order_tied")
    ok, note = core.rows_equal(wrong, want, order_cols=(2,))
    assert ok is False and "ORDER BY" in note
    assert core.rows_equal(wrong, want)[0] is True  # a caller that does not know the query keeps the old rule


def test_every_query_with_an_order_by_names_its_columns():
    assert set(tpch.ORDER_COLUMNS) == set(range(1, 23)) - {6, 14, 17, 19}  # the four that return one row have none
    assert all(c == tuple(dict.fromkeys(c)) for c in tpch.ORDER_COLUMNS.values())


def test_a_ratio_column_is_compared_against_the_full_precision_reference():
    want = [["A", "F", "0.05"]]  # the kit prints an average discount with two decimals
    full = [["A", "F", "0.04999712"]]
    kw = {"full": full, "ratio_cols": (2,)}
    assert core.rows_equal([["A", "F", 0.04999712]], want, **kw) == (True, "")
    assert (
        core.rows_equal([["A", "F", 0.0549]], want, **kw)[0] is False
    )  # 10 percent off: passed the absolute 0.0051 before
    assert core.rows_equal([["A", "F", 0.0549]], want)[0] is True  # and still does without a full-precision reference
    ok, note = core.rows_equal([["A", "F", 0.05]], want, ratio_cols=(2,))
    assert ok and "printed reference only" in note  # no full-precision rows: said in the note


def test_the_full_precision_row_is_found_by_the_other_columns_when_a_tie_is_ordered_otherwise():
    want = [["A", "1", "0.05"], ["B", "2", "0.07"]]
    full = [["B", "2", "0.0701"], ["A", "1", "0.0499"]]
    assert core.rows_equal([["A", 1, 0.0499], ["B", 2, 0.0701]], want, full=full, ratio_cols=(2,))[0] is True
    assert core.rows_equal([["A", 1, 0.0499], ["B", 2, 0.0749]], want, full=full, ratio_cols=(2,))[0] is False
    # a query that matched no row answers NULL; the ratio column must still accept that (Q17 at a tiny scale)
    null_full = [[None]]
    assert core.rows_equal([[None]], [[None]], full=null_full, ratio_cols=(0,))[0] is True
    assert core.rows_equal([[0]], [[None]], full=null_full, ratio_cols=(0,))[0] is False


def test_check_answer_takes_the_columns_of_the_query_it_checks():
    ref = [["A", "F", "1", "2", "3", "4", "5", "6", "0.05", "7"]]  # Q1
    full = [["A", "F", "1", "2", "3", "4", "5", "6", "0.0499", "7"]]
    good = [("A", "F", 1, 2, 3, 4, 5, 6, 0.0499, 7)]
    bad = [("A", "F", 1, 2, 3, 4, 5, 6, 0.0549, 7)]
    assert cells.check_answer(good, ref, 1, full)[0] is True
    assert cells.check_answer(bad, ref, 1, full)[0] is False
    assert cells.check_answer(bad, ref, 1, None)[0] is True  # no full-precision reference: the printed one, with a note
    assert cells.check_answer(bad, ref)[0] is True  # a caller without the query number


class _Orders:
    """A table engine whose `orders` holds what the test puts in."""

    ph = "?"
    has_txn = False

    def __init__(self, rows):
        self.rows = rows  # key -> row as the engine returns it

    def fetch(self, sql, params=()):
        if sql.startswith("SELECT * FROM orders WHERE o_orderkey"):
            r = self.rows.get(int(params[0]))
            return [tuple(r)] if r is not None else []
        if sql.startswith("SELECT count(*), sum(o_orderkey)"):
            return [(len(self.rows), sum(self.rows), 0.0)]
        if sql.startswith("SELECT sum(c_acctbal)"):
            return [(0.0,)]
        if sql.startswith("SELECT count(*) FROM lineitem"):
            return [(0,)]
        raise AssertionError(sql)

    def begin(self):
        pass

    def commit(self):
        pass

    def rollback(self):
        pass

    # one client in a thread, on this object
    klass = "in-process"

    def client_mode(self, writes):
        return "threads"

    def client_thread_copy(self):
        return self

    def client_close(self):
        pass

    def is_conflict(self, exc):
        return False


ORDER_1 = ("1", "7", "O", "100.50", "1995-01-01", "p", "c", "0", "x")
ORDER_2 = ("2", "8", "F", "200.25", "1995-02-02", "p", "c", "0", "y")


def test_point_read_compares_the_row_with_the_file():
    ws = {"point_read": ([], [1, 2]), "point_read_rows": {"1": list(ORDER_1), "2": list(ORDER_2)}}
    good = _Orders(
        {1: (1, 7, "O", 100.5, "1995-01-01", "p", "c", 0, "x"), 2: (2, 8, "F", 200.25, "1995-02-02", "p", "c", 0, "y")}
    )
    assert cells.run_oltp(good, {"workload": "point_read.1clients"}, ws, {})["answer_ok"] is True
    wrong_row = _Orders(
        {1: (1, 7, "O", 100.5, "1995-01-01", "p", "c", 0, "x"), 2: (2, 9, "F", 200.25, "1995-02-02", "p", "c", 0, "y")}
    )
    assert cells.run_oltp(wrong_row, {"workload": "point_read.1clients"}, ws, {})["answer_ok"] is False
    short_row = _Orders({1: (1, 7, "O"), 2: (2, 8, "F", 200.25, "1995-02-02", "p", "c", 0, "y")})
    assert cells.run_oltp(short_row, {"workload": "point_read.1clients"}, ws, {})["answer_ok"] is False
    old = {"point_read": ([], [1, 2])}  # a work set from before the reference rows: counts only, and the note says so
    row = cells.run_oltp(good, {"workload": "point_read.1clients"}, old, {})
    assert row["answer_ok"] is True and "not compared" in row["answer_note"]


def test_the_work_set_carries_the_rows_of_the_point_reads(tmp_path):
    d, u = tmp_path / "data", tmp_path / "updates"
    d.mkdir()
    u.mkdir()
    (d / "orders.tbl").write_text("".join(f"{k}|7|O|1.00|1995-01-01|p|c|0|x|\n" for k in range(1, 400)))
    (d / "customer.tbl").write_text("".join(f"{k}|n|a|1|p|1.0|m|c|\n" for k in range(1, 50)))
    ws = tpch.workset(str(d), str(u))
    keys = {str(k) for part in ws["point_read"] for k in part}
    assert set(ws["point_read_rows"]) == keys
    assert (
        ws["point_read_rows"]["%s" % next(iter(keys))][2] == "O" and len(ws["point_read_rows"][next(iter(keys))]) == 9
    )


def test_an_insert_is_read_back_by_value_not_only_counted():
    ws = {"insert": ([], [ORDER_1, ORDER_2])}

    class Store(_Orders):
        def exec(self, sql, params=()):
            self.rows[int(params[0])] = self.stored[int(params[0])]

        def insert_sql(self, table):
            return "INSERT INTO orders VALUES"

        def adapt_row(self, table, row):
            return tuple(int(v) if i in (0, 1, 7) else v for i, v in enumerate(row))

    good = Store({})
    good.stored = {
        1: (1, 7, "O", 100.5, "1995-01-01", "p", "c", 0, "x"),
        2: (2, 8, "F", 200.25, "1995-02-02", "p", "c", 0, "y"),
    }
    assert cells.run_oltp(good, {"workload": "insert"}, ws, {})["answer_ok"] is True
    bad = Store({})  # the count and the key sum are right, the stored price is not
    bad.stored = {
        1: (1, 7, "O", 999.0, "1995-01-01", "p", "c", 0, "x"),
        2: (2, 8, "F", 200.25, "1995-02-02", "p", "c", 0, "y"),
    }
    row = cells.run_oltp(bad, {"workload": "insert"}, ws, {})
    assert row["answer_ok"] is False and "differ from the input" in row["answer_note"]


def test_the_sample_of_a_read_back_is_the_same_for_every_engine_and_spread():
    items = list(range(1000))
    assert cells._sample(items) == cells._sample(items) and len(cells._sample(items)) == cells.READBACK_SAMPLE
    assert cells._sample(items)[0] == 0 and cells._sample(items)[-1] == 999
    assert cells._sample([1, 2, 3]) == [1, 2, 3]


# ---------------------------------------------------------------- the same work for every database


def test_every_engine_class_builds_its_indexes_from_the_one_list():
    assert [n for n, _, _ in idx.LIST] == [
        "ix_ty",
        "ix_cbc",
        "ix_oa",
        "ix_doi",
        "ix_topics",
        "ix_year",
        "ix_date",
        "ix_authors",
    ]
    assert all(f[-1] == "id" or n in ("ix_oa", "ix_year", "ix_date") for n, f, _ in idx.LIST) and idx.fields(
        "ix_oa"
    ) == (
        "open_access.oa_status",
        "id",
        "publication_year",
    )
    import document_engine_mongodb as dm

    assert [(n, [k for k, _ in keys]) for n, keys, _, _ in dm.INDEXES[1:]] == [
        (n, [f.replace("[*]", "") for f in fields]) for n, fields, _ in idx.LIST
    ]
    assert dict(dm.INDEXES[1][1])["cited_by_count"] == -1 and all(d == 1 for k, d in dm.INDEXES[2][1])
    sq = de.DocSQLite(cpus="0", mem_gb=1)
    assert sq.index_columns("ix_ty")[-2:] == ["json_extract(doc, '$.cited_by_count') DESC", "id"]
    assert "ix_topics" not in " ".join(sq.index_plan()[:-1]) and "D11" in sq.index_plan()[-1]
    pg = de.DocPostgres(cpus="0", mem_gb=1)
    assert pg.index_columns("ix_ty")[-2:] == [pg.CBC + " DESC", "id"] and pg.index_columns("ix_doi")[0].endswith(
        "text_pattern_ops"
    )
    ar = de.DocArcade(cpus="0", mem_gb=1)
    plan = " ".join(ar.index_plan())
    assert (
        "Work(type, publication_year, cited_by_count, id)" in plan
        and "Work(cited_by_count, id)" in plan
        and "scans" in plan
    )
    import document_engine_arangodb as da
    import document_engine_surrealdb as ds

    assert [n for n, _ in ds.DocSurreal.INDEXES] == [n for n, _, _ in idx.LIST if n != "ix_authors"] and all(
        "id" not in f.split(", ") for _, f in ds.DocSurreal.INDEXES
    )
    assert all(
        f"({', '.join(idx.fields(n))})" in " ".join(da.DocArango(cpus="0", mem_gb=1).index_plan())
        for n, _, _ in idx.LIST
        if n != "ix_authors"
    )


def test_humemdb_and_sqlite_load_the_same_way():
    import document_engine_humemdb as dh
    import table_engine_humemdb as th

    assert dh.BATCH == de.DocSQLite.LOAD_BATCH and th.BATCH == tl.SQLiteEngine.LOAD_BATCH
    for src in (read("document_lanes/document_engines.py"), read("table_lanes/table_engines.py")):
        assert "synchronous=OFF" not in src
    sqlite_load = read("document_lanes/document_engines.py")
    assert "PRAGMA synchronous={self.CLASS_SETTINGS[self.durability]['synchronous']}" in sqlite_load
    assert tl.SQLiteEngine.CLASS_SETTINGS[tl.CLASS_BOUNDED]["synchronous"] == "NORMAL"


def test_a_postgres_load_ends_with_vacuum_analyze_then_a_checkpoint():
    done = []

    class Cx:
        def execute(self, sql):
            done.append(sql)

    tl.PostgresEngine.finish_load(Cx())
    assert done == ["VACUUM (ANALYZE)", "CHECKPOINT"]
    assert "self.finish_load(cx)" in read("document_lanes/document_engines.py") and "self.finish_load(cx)" in read(
        "table_lanes/table_engines.py"
    )


class _Calls:
    def __init__(self):
        self.calls = []

    def __getattr__(self, name):
        def f(*a, **k):
            self.calls.append((name, a))
            return _Rows()

        return f


class _Rows(list):
    def to_list(self):
        return list(self)


def test_an_arcadedb_server_write_is_one_request_and_the_batch_one_script():
    import document_engine_arcadedb_server as das

    e = das.DocArcadeServer(cpus="0", mem_gb=1)
    e.db = _Calls()
    e.d02(*e.prepare("D02", ({"id": "W1"},)))
    assert (
        [c[0] for c in e.db.calls] == ["command"]
        and e.db.calls[0][1][1] == "INSERT INTO Work CONTENT :d"
        and e.db.calls[0][1][2] == {"d": {"id": "W1"}}
    )
    e.db.calls.clear()
    e.d04a("W1", "gold", 3)
    assert [c[0] for c in e.db.calls] == ["command"]  # not begin, command, commit
    e.db.calls.clear()
    e.d03(*e.prepare("D03", ([{"id": "W1"}, {"id": "W2"}],)))
    ((name, args),) = e.db.calls
    assert name == "command" and args == (
        "sqlscript",
        "BEGIN;\nINSERT INTO Work CONTENT :rows;\nCOMMIT;",
        {"rows": [{"id": "W1"}, {"id": "W2"}]},
    )


def test_the_embedded_arcadedb_batch_is_the_engines_batch_form_and_the_insert_takes_a_parameter():
    e = de.DocArcade(cpus="0", mem_gb=1)
    e.db = _Calls()
    e.d03([{"id": "W1"}, {"id": "W2"}])
    assert e.db.calls == [("insert_many", ("Work", [{"id": "W1"}, {"id": "W2"}]))]
    assert "CONTENT :d" in read("document_lanes/document_engines.py") and 'CONTENT " + json.dumps' not in read(
        "document_lanes/document_engines.py"
    )


class _Keepalive(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        self.rfile.read(n)
        body = b'{"result": []}'
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


def test_the_arcadedb_server_class_keeps_one_connection_for_all_its_requests():
    import arcadedb_server as tas

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Keepalive)
    accepted = []
    orig = srv.get_request

    def counting():
        r = orig()
        accepted.append(r[1])
        return r

    srv.get_request = counting
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        e = tas.ArcadeServerEngine(cpus="0", mem_gb=1)
        e.url_ = f"http://127.0.0.1:{srv.server_address[1]}"
        for _ in range(8):
            assert e.run("SELECT 1") == []
        assert len(accepted) == 1
        e._stop_container()
        assert e.sess is None
    finally:
        srv.shutdown()
        srv.server_close()


def test_a_truncated_answer_of_the_arcadedb_server_is_an_error_not_an_answer():
    import arcadedb_server as tas

    e = tas.ArcadeServerEngine(cpus="0", mem_gb=1)
    e._http = lambda *a, **k: {"result": [{}] * 3, "truncated": True, "limit": 3}
    with pytest.raises(tas.HttpError, match="cut the answer"):
        e.run("SELECT FROM t")


# ---------------------------------------------------------------- inputs before the clock, answers after it


class _Eng:
    """A document engine that records what happens in which order."""

    def __init__(self, log):
        self.log = log

    def prepare(self, wl, args):
        self.log.append(("prepare", args[0] if args else None))
        return (f"p{args[0]}",)

    def normalize(self, wl, r):
        self.log.append(("normalize", r))
        return r

    def d01(self, x):
        self.log.append(("call", x))
        return {"id": x}

    def count(self):
        raise AssertionError("D01 asks no count")


def test_the_cell_prepares_every_operation_before_the_first_call_and_normalises_after_the_last(monkeypatch):
    log = []
    eng = _Eng(log)
    monkeypatch.setattr(dc, "ops_of", lambda *a: (["w1"], ["t1", "t2"]))
    row = dc.run_oltp(
        eng,
        {"workload": "D01"},
        "d01",
        {},
        {"w1": {"id": "pw1"}, "t1": {"id": "pt1"}, "t2": {"id": "pt2"}},
        None,
        "small",
        {},
    )
    kinds = [k for k, _ in log]
    assert kinds == ["prepare"] * 3 + ["call"] * 3 + ["normalize"] * 3
    assert row["answer_ok"] is True and row["ops"] == 2


def test_the_count_before_the_first_operation_is_the_load_record_for_every_engine(tmp_path, monkeypatch):
    (tmp_path / "load.json").write_text('{"rows": {"works": 123}}')
    assert dc.loaded_count(str(tmp_path)) == 123 and dc.loaded_count(str(tmp_path / "none")) is None
    seen = {}

    def check_state(eng, wl, params, golden, ops, before, counts):
        seen[wl] = before
        return True, ""

    class Eng:
        def count(self):
            raise AssertionError("the engine is not asked")

        def d07b(self, k):
            return 1

    monkeypatch.setattr(dc, "check_state", check_state)
    monkeypatch.setattr(dc, "ops_of", lambda *a: ([], [{"key": "k"}]))
    dc.run_oltp(Eng(), {"workload": "D07b"}, "d07b", {}, {}, None, "small", {}, loaded=123)
    assert seen == {"D07b": 123}


def test_the_surrealdb_class_converts_before_the_clock_and_normalises_after():
    import document_engine_surrealdb as ds

    e = ds.DocSurreal(cpus="0", mem_gb=1)
    (v,) = e.prepare("D02", ({"id": "W1", "x": None},))
    assert set(v) == {"doc"}
    src = read("document_lanes/document_engine_surrealdb.py")
    body = src[src.index("    def d02(self, v):") : src.index("    def d04a(self, v):")]
    assert (
        "with_null" not in body
        and "unnull" not in src[src.index("    def d01(self, rid):") : src.index("    def d02(self, v):")]
    )
    assert e.normalize("D10", [{"id": "W", "oa_status": None}]) == [{"id": "W", "oa_status": None}]


def test_the_arcadedb_d01_returns_the_row_as_it_came():
    e = de.DocArcade(cpus="0", mem_gb=1)
    row = {"id": "W1", "x": None, "@rid": "#1:0"}
    e._rows = lambda sql, *p: [row]
    assert e.d01("W1") is row and dc.data.equal(
        row, {"id": "W1"}
    )  # the comparison drops the engine's fields and the nulls after the clock


# ---------------------------------------------------------------- keys


def test_surrealdb_and_arangodb_take_a_row_by_the_whole_primary_key_only():
    import table_engine_arangodb as ta
    import table_engine_surrealdb as ts
    import table_tpch as tpch

    assert ts.SurrealEngine._target("orders", "o_orderkey", "$k") == ("type::record('orders', $k)", "")
    assert ts.SurrealEngine._target("lineitem", "l_orderkey", "$k") == ("lineitem", " WHERE l_orderkey = $k")
    assert ta.ArangoEngine._by("customer", "c_custkey", 5) == ("d._key", "5")
    assert ta.ArangoEngine._by("lineitem", "l_orderkey", 5) == ("d.l_orderkey", 5)
    assert ta.with_key(tpch, "orders", {"o_orderkey": 9})["_key"] == "9" and "_key" not in ta.with_key(
        tpch, "lineitem", {"l_orderkey": 9, "l_linenumber": 1}
    )
    assert "a lookup by key is a record fetch" in read("table_lanes/table_engine_surrealdb.py")


def test_arangodb_document_forms_take_the_key_made_before_the_clock():
    import document_engine_arangodb as da

    e = da.DocArango(cpus="0", mem_gb=1)
    assert e.prepare("D01", ("https://openalex.org/W5",)) == ("W5",)
    assert e.prepare("D06", ("https://openalex.org/W5", 3, "book")) == ("W5", "https://openalex.org/W5", 3, "book")
    assert e.prepare("D02", ({"id": "https://openalex.org/W5"},))[0]["_key"] == "W5"


# ---------------------------------------------------------------- the kit


def test_the_wrappers_pin_python_and_the_kit_runs_the_databases_it_lists():
    for p in ("document_lanes/run_ab.sh", "table_lanes/run_ab.sh"):
        assert re.search(r"^cli\(\) \{ uv run --no-project --python 3\.12 ", read(p), re.M), p
    s = read("document_lanes/run_ab.sh")
    assert "REAL=${DL_REAL:-$BACKENDS}" in s and "elasticsearch" not in s.split("REAL=")[1].split("\n")[0]
    t = read("table_lanes/run_ab.sh")
    assert t.index("qualify_one duckdb") < t.index('[ "$b" = "$first" ] || qualify_one "$b"')


def test_mongodb_says_what_its_batch_is():
    import document_engine_mongodb as dm

    assert "not atomic" in dm.DocMongoDB.FORM_NOTES["D03"]
    assert 'row["form_note"]' in read("document_lanes/document_cells.py")


def test_the_arangodb_engine_file_imports_first_without_a_cycle():
    import subprocess

    out = subprocess.run(
        [
            sys.executable,
            "-I",
            "-c",
            "import sys; sys.path[:0] = ['document_lanes', 'table_lanes']; import document_engine_arangodb",
        ],
        cwd=os.path.dirname(os.path.abspath(__file__)),
        capture_output=True,
        text=True,
    )
    assert out.returncode == 0, out.stderr[-600:]


def _texts(x):
    """Every str inside a prepared argument, however nested."""
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict):
        for k, v in x.items():
            yield from _texts(k)
            yield from _texts(v)
    elif isinstance(x, (list, tuple)):
        for v in x:
            yield from _texts(v)


def test_prepared_arguments_hold_no_encoded_document_for_any_engine_class(monkeypatch):
    """Encoding a document or a value into the text or wire form the database takes stays inside the clock for every engine: `prepare` hands over Python values."""
    import json

    import document_engine_arangodb as dar
    import document_engine_arcadedb_server as das
    import document_engine_humemdb as dh
    import document_engine_mongodb as dm
    import document_engine_surrealdb as dsu

    import types

    fake = types.ModuleType("surrealdb")
    fake.RecordID = lambda table, key: (table, key)  # the client library is not installed in the hermetic suite
    monkeypatch.setitem(sys.modules, "surrealdb", fake)
    classes = [
        de.DocSQLite,
        de.DocPostgres,
        de.DocArcade,
        das.DocArcadeServer,
        dh.DocHumemDB,
        dm.DocMongoDB,
        dar.DocArango,
        dsu.DocSurreal,
        dsu.DocSurrealEmbedded,
    ]
    doc = {"id": "https://openalex.org/W5", "type": "book", "topics": [{"id": "T1"}], "cited_by_count": 3}
    calls = {
        "D02": ({**doc},),
        "D03": ([{**doc}, {**doc, "id": "https://openalex.org/W6"}],),
        "D04a": ("https://openalex.org/W5", "gold", 3),
        "D04b": ("https://openalex.org/W5", 0, True),
        "D05": ("https://openalex.org/W5", "kw"),
        "D06": ("https://openalex.org/W5", 3, "book"),
        "D11": ("T1",),
    }
    for klass in classes:
        e = klass(cpus="0", mem_gb=1)
        for wl, args in calls.items():
            for t in _texts(e.prepare(wl, args)):
                try:
                    parsed = json.loads(t)
                except ValueError:
                    continue
                assert not isinstance(parsed, (dict, list)), (klass.__name__, wl, t[:80])
                assert "INSERT INTO" not in t, (klass.__name__, wl, t[:80])
        assert ("D02" in calls) and e.prepare("D02", ({**doc},)) is not None


def test_no_comparison_runs_while_the_point_read_clock_runs(monkeypatch):
    ws = {"point_read": ([], [1, 2]), "point_read_rows": {"1": list(ORDER_1), "2": list(ORDER_2)}}
    eng = _Orders(
        {1: (1, 7, "O", 100.5, "1995-01-01", "p", "c", 0, "x"), 2: (2, 8, "F", 200.25, "1995-02-02", "p", "c", 0, "y")}
    )
    active = []
    real_cm = cells.capped_op

    import contextlib

    @contextlib.contextmanager
    def watched(*a, **k):
        active.append(1)
        try:
            with real_cm(*a, **k) as box:
                yield box
        finally:
            active.pop()

    def guarded(*a, **k):
        assert not active, "a row was compared while an operation was being timed"
        return real_rows_equal(*a, **k)

    real_rows_equal = core.rows_equal
    monkeypatch.setattr(cells, "capped_op", watched)
    monkeypatch.setattr(core, "rows_equal", guarded)
    assert cells.run_oltp(eng, {"workload": "point_read.1clients"}, ws, {})["answer_ok"] is True


def test_a_row_with_extra_trailing_columns_passes_the_point_read():
    ws = {"point_read": ([], [1]), "point_read_rows": {"1": list(ORDER_1)}}
    eng = _Orders(
        {1: (1, 7, "O", 100.5, "1995-01-01", "p", "c", 0, "x", "<link>", "orders")}
    )  # a database whose `*` adds columns after the table's
    assert cells.run_oltp(eng, {"workload": "point_read.1clients"}, ws, {})["answer_ok"] is True
    short = _Orders({1: (1, 7, "O")})
    assert cells.run_oltp(short, {"workload": "point_read.1clients"}, ws, {})["answer_ok"] is False


class _Record:
    """An ArcadeDB handle that records the calls and answers the rewrite's read."""

    def __init__(self):
        self.calls = []

    def _rec(self, *call):
        self.calls.append(call)
        return _Rows([{"id": "W1", "authorships": [{}], "keywords": [], "cited_by_count": 0}])

    def query(self, language, sql, *p):
        return self._rec("read", sql.split()[0])

    def command(self, language, sql, *p):
        return self._rec("command", sql if language == "sqlscript" else sql.split(" SET ")[0])

    def begin(self, isolation=None):
        self.calls.append(("begin", isolation))

    def commit(self):
        self.calls.append(("commit",))


def _arcadedb_engines():
    import document_engine_arcadedb_server as das

    for engine in (de.DocArcade(cpus="0", mem_gb=1), das.DocArcadeServer(cpus="0", mem_gb=1)):
        engine.db = _Record()
        yield engine


def test_the_arcadedb_d04b_rewrite_reads_and_writes_in_one_repeatable_read_transaction():
    begins = (("command", "BEGIN ISOLATION REPEATABLE_READ"), ("begin", "REPEATABLE_READ"))
    for engine, begin in zip(_arcadedb_engines(), begins):
        engine.d04b_rewrite("W1", 0, True)
        assert engine.db.calls[0] == begin and engine.db.calls[1][0] == "read"
        assert engine.db.calls[2:] == [("command", "UPDATE Work"), ("commit",)]


@pytest.mark.parametrize("form,args", [("d05_rewrite", ({"id": "k"},)), ("d06_rewrite", (1, "book"))])
def test_an_arcadedb_rewrite_with_no_client_code_is_one_script(form, args):
    for engine in _arcadedb_engines():
        getattr(engine, form)("W1", *args)
        ((kind, script),) = engine.db.calls
        assert kind == "command" and script.startswith("BEGIN ISOLATION REPEATABLE_READ;")
        assert script.endswith("COMMIT;") and "RETRY" not in script
