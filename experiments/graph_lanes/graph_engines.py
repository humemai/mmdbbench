"""Engines of the graph lanes. One runs here, as the reference adapter of the lane (SQLite on plain tables: a hop is a join on
the `knows` table and a variable-length pattern is a recursive common table expression, design 3.5, "Who runs what"). They reuse the table lanes' engine classes
(open of a store, settings read-back). Every engine of the roster that this harness does not run yet is a stub whose cells are rows that say `not run` and why.

THE ADAPTER INTERFACE (what the harness calls; `GraphBase` documents the defaults):

  load(data_dir, store)          bulk-load the five tables into a store for the read cells; returns {build_s, rows, bulk_path, indexes}
  open(store, run_dir, writable) a store, or a copy of it
  settings(), settings_ok()      read back from the running engine, never assumed (design 3.0)
  analytics_arm()                {"option", "arm"} from `graph_options`: the analytics option of the engine and the arm this run is in (printed on the row)
  FORMS[cell id] -> [methods]    the first is the engine's own form, a later one a named rewrite; the default form is `sql`
  sql(cell id, binding)          the answer of one cell as a list of tuples of integers (the SQL text is `sql_text`, published by `print-queries`)

A graph engine's adapter (the next pull requests of #330) implements the same `FORMS` and returns the same tuples from its own language; it says `cannot
express` (a `NotImplementedError` with the reason from the vendor's documentation) for a cell its language cannot state.
"""

import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TL = os.path.join(os.path.dirname(HERE), "table_lanes")
for p_ in (HERE, TL, os.path.dirname(HERE)):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import memory_peak  # noqa: E402
import bounded_class as bc  # noqa: E402

import graph_data as data  # noqa: E402
import graph_options as options  # noqa: E402
from graph_base import GraphBase  # noqa: E402
import table_engines as tl  # noqa: E402
import time_limits  # noqa: E402

DEPTH = data.MAX_DEPTH

# The row of design 6.6 that each backend's durability class is read from (`bounded_class.ROWS`).
ENGINE_DESIGN_ROW = {
    "sqlite": "sqlite",
    "humemdb": "humemdb",
    "humemdb_server": "humemdb",
    "arangodb": "arangodb",
    "arcadedb_embedded": "arcadedb",
    "arcadedb_server": "arcadedb",
    "arcadedb_embedded_native": "arcadedb",
    "arcadedb_server_native": "arcadedb",
    "arcadedb_embedded_nogav": "arcadedb",
    "arcadedb_server_nogav": "arcadedb",
    "arcadedb_embedded_native_nogav": "arcadedb",
    "arcadedb_server_native_nogav": "arcadedb",
    "ladybugdb": "ladybugdb",
    "mongodb": "mongodb",
    "neo4j": "neo4j",
    "surrealdb_embedded": "surrealdb_embedded",
    "surrealdb_server": "surrealdb_served",
}

DDL = [
    "CREATE TABLE person (id BIGINT PRIMARY KEY, first_name TEXT NOT NULL, city BIGINT NOT NULL)",
    "CREATE TABLE knows (src BIGINT NOT NULL, dst BIGINT NOT NULL, since BIGINT NOT NULL)",
    "CREATE TABLE message (id BIGINT PRIMARY KEY, creator BIGINT NOT NULL)",
    "CREATE TABLE tag (id BIGINT PRIMARY KEY)",
    "CREATE TABLE has_tag (message BIGINT NOT NULL, tag BIGINT NOT NULL)",
]
INDEXES = [
    "CREATE INDEX ix_knows_src ON knows (src, dst)",
    "CREATE INDEX ix_knows_dst ON knows (dst)",
    "CREATE INDEX ix_message_creator ON message (creator)",
    "CREATE INDEX ix_has_tag_message ON has_tag (message)",
]


def _reach(depth):
    return f"WITH RECURSIVE r(id, d) AS (SELECT CAST(? AS BIGINT), 0 UNION SELECT k.dst, r.d + 1 FROM r JOIN knows k ON k.src = r.id WHERE r.d < {depth})"


def sql_text(qid):
    """The SQL of one cell. Parameters are `?` in the order of the binding. Written by us from the logical definitions
    of `graph_cells`; nothing here is specific to one engine."""
    if qid == "G01":
        return "SELECT dst, since FROM knows WHERE src = ? ORDER BY since DESC, dst"
    if qid == "G02":
        return (
            _reach(3)
            + " SELECT p.id, min(r.d) AS dist FROM r JOIN person p ON p.id = r.id WHERE p.first_name = ? AND p.id <> ? "
            "GROUP BY p.id ORDER BY dist, p.id LIMIT 20"
        )
    if qid == "G03":
        return _reach(DEPTH) + " SELECT coalesce(min(d), -1) FROM r WHERE id = ?"
    if qid == "G04":
        return _reach(4) + " SELECT count(DISTINCT id) FROM r WHERE id <> ?"
    if qid == "G05":
        return (
            "SELECT k.dst, count(m.id) AS c FROM knows k LEFT JOIN message m ON m.creator = k.dst WHERE k.src = ? GROUP BY k.dst "
            "ORDER BY c DESC, k.dst LIMIT 10"
        )
    if qid == "G06":
        return "SELECT count(*) FROM knows a JOIN knows b ON a.dst = b.src JOIN knows c ON c.src = a.src AND c.dst = b.dst WHERE a.src < a.dst AND b.src < b.dst"
    if qid == "G07":
        return "SELECT count(*) FROM knows a JOIN knows b ON a.dst = b.src WHERE a.src <> b.dst"
    if qid == "G08":
        return (
            "SELECT a.tag, b.tag, count(*) AS c FROM has_tag a JOIN has_tag b ON a.message = b.message AND a.tag < b.tag "
            "GROUP BY a.tag, b.tag ORDER BY c DESC, a.tag, b.tag LIMIT 10"
        )
    if qid == "G09":
        return "SELECT p.city, count(DISTINCT p.id), count(m.id) FROM person p LEFT JOIN message m ON m.creator = p.id GROUP BY p.city ORDER BY p.city"
    raise KeyError(qid)


def sql_params(qid, binding):
    """The parameters of the SQL text in order: G02 and G04 bind the person again (the person is excluded from its own answer)."""
    if qid == "G02":
        p, name = binding
        return [p, name, p]
    if qid == "G03":
        a, b = binding
        return [a, b]
    if qid == "G04":
        return [binding[0], binding[0]]
    return list(binding)


class SqlGraph(GraphBase):
    """The SQL forms of the reference engines: the five tables, the counts and the one SQL text of every cell."""

    def index_plan(self):
        return [
            "person(id), message(id) and tag(id): primary keys",
            "knows(src, dst) and knows(dst)",
            "message(creator)",
            "has_tag(message)",
            "created after the load, inside the clock of the load",
        ]

    def counts(self):
        return {t: int(self.fetch(f"SELECT count(*) FROM {t}")[0][0]) for t in data.TABLES}

    def sql(self, qid, binding):
        return [tuple(int(v) for v in r) for r in self.fetch(sql_text(qid), sql_params(qid, binding))]


class SqlWrites:
    """The write cells (#896) of the SQLite reference: the five tables, one transaction per operation, the upsert of SQLite (https://www.sqlite.org/lang_upsert.html)."""

    def _tx(self, *statements):
        self.cx.execute("BEGIN IMMEDIATE")
        try:
            for sql, params in statements:
                self.cx.execute(sql, params)
        except BaseException:
            self.cx.execute("ROLLBACK")
            raise
        self.cx.execute("COMMIT")

    def w_add(self, op):
        self._tx(
            ("INSERT INTO message VALUES (?, ?)", (op["m"], op["creator"])),
            *[("INSERT INTO has_tag VALUES (?, ?)", (op["m"], t)) for t in op["tags"]],
        )

    def w_upsert(self, op):
        self._tx(
            (
                "INSERT INTO person VALUES (?, ?, ?) ON CONFLICT(id) DO UPDATE SET first_name = excluded.first_name, city = excluded.city",
                (op["id"], op["first_name"], op["city"]),
            )
        )

    def w_update(self, op):
        a, b = op["a"], op["b"]
        self._tx(
            ("UPDATE person SET city = ? WHERE id = ?", (op["city"], a)),
            (
                "UPDATE knows SET since = ? WHERE (src = ? AND dst = ?) OR (src = ? AND dst = ?)",
                (op["since"], a, b, b, a),
            ),
        )

    def w_unfriend(self, op):
        a, b = op["a"], op["b"]
        self._tx(("DELETE FROM knows WHERE (src = ? AND dst = ?) OR (src = ? AND dst = ?)", (a, b, b, a)))

    def w_delete(self, op):
        p = op["p"]
        self._tx(
            ("DELETE FROM has_tag WHERE message IN (SELECT id FROM message WHERE creator = ?)", (p,)),
            ("DELETE FROM message WHERE creator = ?", (p,)),
            ("DELETE FROM knows WHERE src = ?", (p,)),
            ("DELETE FROM knows WHERE dst = ?", (p,)),
            ("DELETE FROM person WHERE id = ?", (p,)),
        )

    def r_person(self, p):
        return self.fetch("SELECT first_name, city FROM person WHERE id = ?", (p,))

    def r_edge(self, a, b):
        return [r[0] for r in self.fetch("SELECT since FROM knows WHERE src = ? AND dst = ?", (a, b))]

    def r_message(self, m):
        creators = [r[0] for r in self.fetch("SELECT creator FROM message WHERE id = ?", (m,))]
        return len(creators), creators, [r[0] for r in self.fetch("SELECT tag FROM has_tag WHERE message = ?", (m,))]


class GraphSQLite(SqlWrites, SqlGraph, tl.SQLiteEngine):
    name = "sqlite"
    FILE = "graph_lanes.sqlite"
    BULK_PATH = (
        "batched `executemany` INSERT, one transaction (SQLite has no bulk-load tool), `synchronous=OFF` for the load"
    )
    DESIGN_ROW = "sqlite"

    def load(self, data_dir, store):
        import sqlean as sqlite3  # the pinned SQLite, sqlite_pin.py

        os.makedirs(store, exist_ok=True)
        path = os.path.join(store, self.FILE)
        for suffix in ("", "-wal", "-shm"):
            if os.path.exists(path + suffix):
                os.remove(path + suffix)
        tables = data.read_tables(data_dir)
        cx = sqlite3.connect(path, isolation_level=None, timeout=time_limits.QUERY_LIMIT_S)
        cx.execute("PRAGMA journal_mode=WAL")
        cx.execute("PRAGMA synchronous=OFF")
        t0 = time.time()
        memory_peak.stage("data")
        for s in DDL:
            cx.execute(s)
        cx.execute("BEGIN")
        for t, rows in tables.items():
            cx.executemany(f"INSERT INTO {t} VALUES ({', '.join('?' * len(data.TABLES[t]))})", rows)
        cx.execute("COMMIT")
        memory_peak.stage("index")
        for s in INDEXES:
            cx.execute(s)
        memory_peak.stage("finish")
        cx.execute("ANALYZE")
        cx.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        cx.close()
        return {
            "build_s": time.time() - t0,
            "rows": {t: len(r) for t, r in tables.items()},
            "store_apparent_bytes": os.path.getsize(path),
            "bulk_path": self.BULK_PATH,
            "indexes": self.index_plan(),
        }


class GraphHumemDBSql(SqlGraph, tl.HumemDBEngine):
    """HumemDB: the same five tables and the same SQL texts as `GraphSQLite`, through `humemdb.connect` (SQLite SQL on a SQLite file). Its Cypher form over the same tables
    ("tables as a graph", docs/mapping.md of the library) is not a cell of this class: the graph cells of the reference engines are SQL, and the kit runs the Cypher forms of the engines that have
    only Cypher."""

    name = "humemdb_sql"  # the SQL form of 26.12, when this class was `humemdb`; not registered (the Cypher class is `humemdb`, graph_engine_humemdb.py), kept as the code of those rows
    ANALYTICS_KEY = "humemdb"
    FILE = "graph_lanes.humemdb"
    BULK_PATH = "`executemany` INSERT in one call per table (one transaction each), the class set on the connection"
    DESIGN_ROW = "humemdb"

    def load(self, data_dir, store):
        os.makedirs(store, exist_ok=True)
        path = os.path.join(store, self.FILE)
        for suffix in ("", "-wal", "-shm"):
            if os.path.exists(path + suffix):
                os.remove(path + suffix)
        tables = data.read_tables(data_dir)
        self._connect(path)
        cx = self.cx
        t0 = time.time()
        memory_peak.stage("data")
        for s in DDL:
            cx.execute(s)
        for t, rows in tables.items():
            cx.executemany(f"INSERT INTO {t} VALUES ({', '.join('?' * len(data.TABLES[t]))})", rows)
        memory_peak.stage("index")
        for s in INDEXES:
            cx.execute(s)
        memory_peak.stage("finish")
        cx.execute("ANALYZE")
        cx.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchall()
        cx.close()
        self.cx = None
        return {
            "build_s": time.time() - t0,
            "rows": {t: len(r) for t, r in tables.items()},
            "store_apparent_bytes": os.path.getsize(path),
            "bulk_path": self.BULK_PATH,
            "indexes": self.index_plan(),
        }


# ---------------------------------------------------------------- the roster's other engines


class StubEngine(tl.Engine):
    """An engine of the roster whose class is not written yet. Every cell ends `not run` with this reason (a result, not a missing row)."""

    STUB = True
    reason = "the engine class is a stub: not implemented in this harness (humemai/mmdbbench#330)"
    FORMS, SCAN_CELLS, CANNOT = {}, set(), {}
    DESIGN_ROW = None
    ANALYTICS_KEY = None

    def __init__(self, cpus="0-5", mem_gb=6, durability=bc.DEFAULT_CLASS, **kw):
        bc.check_class(durability)
        super().__init__(cpus, mem_gb, **kw)
        self.durability = durability

    def class_flag(self):
        return bc.flag_of(self.DESIGN_ROW)

    def analytics_arm(self):
        return options.arm_row(self.ANALYTICS_KEY or self.name)

    def load(self, data_dir, store):
        raise NotImplementedError(self.reason)

    open = load


def _stub(name, klass, reason=None, cannot=None):
    attrs = {
        "name": name,
        "klass": klass,
        "CANNOT": cannot or {},
        "DESIGN_ROW": ENGINE_DESIGN_ROW[name],
        "ANALYTICS_KEY": "surrealdb" if name.startswith("surrealdb") else name,
    }
    if reason:
        attrs["reason"] = reason
    return type("Stub_" + name, (StubEngine,), attrs)


import graph_engine_arangodb as arango  # noqa: E402
import graph_engine_arcadedb as arcadedb  # noqa: E402
import graph_engine_bolt as bolt  # noqa: E402
import graph_engine_embedded as embedded  # noqa: E402
import graph_engine_humemdb as humemdb  # noqa: E402
import graph_engine_mongodb as mongo  # noqa: E402
import graph_engine_surrealdb as surreal  # noqa: E402

ENGINES = {
    c.name: c
    for c in (
        GraphSQLite,
        *bolt.CLASSES,
        *arango.CLASSES,
        *embedded.CLASSES,
        *arcadedb.CLASSES,
        *surreal.CLASSES,
        *mongo.CLASSES,
        *humemdb.CLASSES,  # `GraphHumemDBSql` (the SQL form of 26.12) is not registered: its rows are data, and the roster is the Cypher class
    )
}
STUBS = {}
