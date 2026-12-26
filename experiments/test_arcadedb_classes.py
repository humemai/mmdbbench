"""What the two shared ArcadeDB engine classes do (`arcadedb_embedded.ArcadeEngine`, `arcadedb_server.ArcadeServerEngine`): the classes that the document and text-search lanes
build on."""

import os
import sys

import pytest

for _d in ("table_lanes", "text_search_lane"):
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), _d))

import table_engines as tl  # noqa: E402  (first: it puts experiments/ on the path)
import arcadedb_embedded as arc  # noqa: E402
import arcadedb_server as ads  # noqa: E402


def test_no_table_lane_class_is_an_arcadedb_class():
    assert not [n for n in tl.ENGINES if n.startswith("arcadedb")]
    assert not issubclass(arc.ArcadeEngine, tuple(tl.ENGINES.values()))


def test_the_default_class_is_bounded_and_strict_is_the_check_class():
    for cls in (arc.ArcadeEngine, ads.ArcadeServerEngine):
        assert cls(cpus="0", mem_gb=1).expected_settings() == {"txWalFlush": 0}
        assert cls(cpus="0", mem_gb=1, durability="strict").expected_settings() == {"txWalFlush": 1}
        assert cls.has_check_cell()


def test_arcadedb_runs_a_bare_statement_in_its_own_transaction():
    class Db:
        def __init__(self):
            self.calls = []

        def begin(self):
            self.calls.append("begin")

        def commit(self):
            self.calls.append("commit")

        def rollback(self):
            self.calls.append("rollback")

        def command(self, lang, sql, *p):
            self.calls.append(sql)
            if sql == "BOOM":
                raise RuntimeError("x")

    e = arc.ArcadeEngine()
    e.db = Db()
    e.exec("UPDATE t SET a = 1")
    assert e.db.calls == ["begin", "UPDATE t SET a = 1", "commit"]
    e.db.calls.clear()
    e.exec("BEGIN")
    e.exec("UPDATE t SET a = 2")
    e.exec("COMMIT")
    assert e.db.calls == ["begin", "UPDATE t SET a = 2", "commit"]
    e.db.calls.clear()
    with pytest.raises(RuntimeError):
        e.exec("BOOM")
    assert e.db.calls == ["begin", "BOOM", "rollback"]


def test_the_arcadedb_flag_follows_the_class_and_the_setting_is_read_from_the_opened_database():
    import bench_common

    for klass, flush in (("bounded", 0), ("strict", 1)):
        e = arc.ArcadeEngine(durability=klass)
        e.bc = bench_common
        assert f"-Darcadedb.txWalFlush={flush}" in e._kw()["jvm_kwargs"]["jvm_args"], klass

        class Row:
            def get(self, k):
                return [{"key": "arcadedb.txWalFlush", "value": str(flush)}]

        class Res:
            def first(self):
                return Row()

        class Db:
            def query(self, lang, sql):
                assert "schema:database" in sql
                return Res()

        e.db = Db()
        assert e.tx_wal_flush() == flush and e.settings_ok()[0], klass
    wrong = arc.ArcadeEngine(durability="bounded")
    wrong.bc = bench_common
    wrong.db = Db()  # answers 1 (the strict setting) at the class bounded
    assert wrong.settings_ok() == (False, {"txWalFlush": (1, 0)})
    assert (
        "ALTER DATABASE arcadedb" not in open(arc.__file__).read()
    )  # a read-back right after ALTER is not proof (design 6.6)


def test_the_server_class_runs_plain_sql_over_http():
    srv = ads.ArcadeServerEngine
    assert srv.klass == "served" and srv.has_txn and srv.IMAGE == ads.IMAGE and "@sha256:" in ads.IMAGE
    sql, params = ads.positional_to_named("UPDATE t SET a = ? WHERE b = ?", (1, 2))
    assert sql == "UPDATE t SET a = :p0 WHERE b = :p1" and params == {"p0": 1, "p1": 2}
    assert ads.flush_value([{"key": "x", "value": "1"}, {"key": "arcadedb.txWalFlush", "value": "0"}]) == 0
    e = srv(cpus="0-3", mem_gb=3)
    assert e.is_syntax_error(RuntimeError("HTTP 500: Syntax error: encountered JOIN")) and not e.is_syntax_error(
        RuntimeError("HTTP 401: unauthorized")
    )
    assert srv._row({"@rid": "#1:0", "a": 1, "b": 2}) == (1, 2)


def test_every_request_names_the_class_s_own_database(monkeypatch):
    """The text lane keeps its data in a database of its own: `begin`, the statements, and the close and open after a class change must name that one."""
    import text_search_engine_arcadedb_server as text

    asked = []
    e = text.TextArcadeServer.__new__(text.TextArcadeServer)
    e.sid = "s"
    monkeypatch.setattr(e, "_http", lambda path, *a, **kw: (asked.append(path), ({}, {"arcadedb-session-id": "s"}))[1])
    e.begin()
    e.commit()
    assert asked == ["/api/v1/begin/text", "/api/v1/commit/text"]


def test_an_embedded_arcadedb_class_says_whether_its_package_is_installed():
    """The preflight and every command of the text-search lane ask this before anything else."""
    import text_search_engines as te

    names = [n for n in te.ENGINES if n.startswith("arcadedb_embedded")]
    assert names
    for name in names:
        reason = te.ENGINES[name].unavailable_reason()
        assert reason is None or "is not installed" in reason, (name, reason)
