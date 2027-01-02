"""The settings of humemai/mmdbbench#1360 that must be the same between databases: the SNB index sets, the key-value load transaction and write retries,
Redis persistence, the PostgreSQL loads, and the TPC-C transaction forms."""

import inspect
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [
    HERE,
    *(os.path.join(HERE, d) for d in ("graph_lanes", "key_value_lane", "table_lanes", "time_series_lane")),
]

import graph_snb as snb  # noqa: E402
import graph_snb_bi as bi  # noqa: E402
import graph_snb_bi_arangodb as bi_arango  # noqa: E402
import graph_snb_bi_surrealdb as bi_surreal  # noqa: E402
import key_value_engines as kv  # noqa: E402
import table_tpcc  # noqa: E402
import time_series_engines as ts  # noqa: E402

# the names a schema gives a label, beside the label itself
SAME = {
    "place": "country",
    "organisation": "company",
    "person_knows_person": "knows",
    "post": "message",
    "comment": "message",
}
NAMES = {
    "pl_name": "name",
    "t_name": "name",
    "tc_name": "name",
    "p_firstname": "firstname",
    "m_creationdate": "creationdate",
}


def norm(pairs):
    return {(SAME.get(t.lower(), t.lower()), NAMES.get(c.lower(), c.lower())) for t, c in pairs}


def values(pairs):
    """The indexes on a name or a creation date; keys and traversal indexes are each database's own."""
    return {(t, c) for t, c in norm(pairs) if c in ("name", "firstname", "creationdate")}


def ddl(statements):
    """(table, column) of `... (n:Label) ON (n.prop)`, `ON Label (prop)`, and `Table (column)`."""
    out = []
    for s in statements:
        m = re.search(r"(?::(\w+)[^ ]* ON \(\w\.(\w+)\))|(?:(\w+) \((\w+)\)(?: NOTUNIQUE)?$)", s)
        if m:
            out.append((m[1] or m[3], m[2] or m[4]))
    return out


def test_interactive_index_sets():
    want = norm(snb.INDEXED)
    got = {
        "sqlite": [(t, c) for t, (_, _, cols) in snb.SQL_SCHEMA.items() for c in cols],
        "arcadedb": ddl(s for s in snb.SnbArcade.SCHEMA if s.startswith("CREATE INDEX")),
        "arangodb": snb.SnbArango.AQL_INDEXES,
        "surrealdb": snb.SnbSurreal.SQL_INDEXES,
        "mongodb": snb.SnbMongo.NAMED,
    }
    for name, pairs in got.items():
        assert values(pairs) == want, (name, values(pairs) ^ want)


def test_bi_index_sets():
    want = norm(bi.BI_INDEXED)
    extra = {"humemdb": [("Person", "creationDate")]}  # FAIRNESS.md F16
    got = {
        "sqlite": ddl(bi.SQL_INDEXES),
        "neo4j": ddl(bi.NEO4J_INDEXES),
        "arcadedb": ddl(s for s in bi.BiArcade.SCHEMA if s.startswith("CREATE INDEX")),
        "arangodb": [(t, f[0]) for t, f in bi_arango.INDEXES if len(f) == 1]
        + [("knows", f[0]) for t, f in bi_arango.INDEXES if t == "knows"],
        "surrealdb": [(t, c) for _, t, c in bi_surreal.INDEXES],
        "mongodb": [(t, f[0]) for t, f in bi.BiMongo.INDEXES if len(f) == 1],
        "humemdb": [*bi.BiHumemDB.NAME_INDEXED, *((t, "creationDate") for t in bi.BiHumemDB.DATE_INDEXED)],
    }
    for name, pairs in got.items():
        assert values(pairs) == want | values(extra.get(name, [])), (name, values(pairs) ^ want)
        if name in ("surrealdb", "humemdb"):  # a table per node label: a message is in two
            both = {("post", "creationdate"), ("comment", "creationdate")}
            assert both <= {(t.lower(), c.lower()) for t, c in pairs}, name


def test_kv_sqlite_and_humemdb_load_in_one_transaction():
    assert 'cx.execute("BEGIN")' in inspect.getsource(kv.KVSQLite.load)
    assert "with cx.transaction():" in inspect.getsource(kv.KVHumemDB.load)


class Conflict(Exception):
    error_code = 1200


def test_kv_arangodb_sends_a_conflicted_write_again():
    calls = []

    class Col:
        def update(self, doc, silent):
            calls.append(doc)
            if len(calls) < 3:
                raise Conflict()

    kv.ArangoSession(None, None, Col()).update("k", {"field0": "v"})
    assert len(calls) == 3


def test_kv_redis_starts_with_the_class_persistence(monkeypatch, tmp_path):
    seen = []
    for durability, fsync in (("bounded", "everysec"), ("strict", "always")):
        eng = kv.KVRedis(durability=durability)
        monkeypatch.setattr(eng, "_start", lambda data, flags, connect: seen.append(flags))
        eng._serve(str(tmp_path))
        assert seen[-1] == ("--appendonly", "yes", "--appendfsync", fsync)


def test_postgresql_and_timescale_loads_vacuum():
    for load in (ts.TsPostgres.load, kv.KVPostgres.load):
        assert "self.finish_load(" in inspect.getsource(load)
    assert ts.TsTimescale.load is ts.TsPostgres.load


def test_ladybug_reads_serially_only_a_file_with_a_line_break():
    assert snb.has_line_break([1, "a\nb"]) and snb.has_line_break(["a\rb"])
    assert not snb.has_line_break([1, "a, b", None])


def test_tpcc_read_only_transactions_and_isolation():
    said = []

    class Eng:
        def __init__(self, name):
            self.name = name

        def exec(self, sql):
            said.append(sql)

        def begin(self, read_only=False):
            said.append(("begin", read_only))

    for name in ("sqlite", "humemdb", "humemdb_server", "postgresql"):
        table_tpcc.dialect(name).begin(Eng(name), True)
    assert said == ["BEGIN", ("begin", True), ("begin", True), "BEGIN ISOLATION LEVEL REPEATABLE READ"]
