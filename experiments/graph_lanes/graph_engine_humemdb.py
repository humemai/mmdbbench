"""HumemDB in the graph lanes, in Cypher (humemai/mmdbbench#788): the graph is declared with HumemDB's own statements and every cell is the same openCypher text as the other Cypher engines.

Until 26.12 the class `humemdb` sent the SQL texts of the SQLite class to HumemDB, so its graph row did not test a graph language. That class is kept, unchanged and unregistered, as `humemdb_sql` (`GraphHumemDBSql` in
`graph_engines.py`), so the code of the published rows of the SQL form stays readable; this class is `humemdb` from now on, and its rows say `graph_form` `cypher`.

The graph: `CREATE NODE TABLE Person(id INT64, first_name STRING, city INT64, PRIMARY KEY (id))`, `Message(id)`, `Tag(id)`, and `CREATE REL TABLE KNOWS(FROM Person TO Person, since INT64)`, `HAS_CREATOR(FROM Message TO Person)`,
`HAS_TAG(FROM Message TO Tag)`, the declaration of the library (docs/mapping.md of HumemDB), which makes the tables. Nothing else is declared: HumemDB makes its own traversal indexes from the schema (humemai/humemdb#510).
The load is `executemany` INSERT (one transaction per call; `conn.import_file` of 0.5.0 is not used) into those tables, then `ANALYZE`, which a user can run too. The nine texts are `graph_engine_bolt.CYPHER`, unchanged.
G03 is the same text; a rewrite that computes the distance in the client is not used. A statement that the pinned release refuses (`humemdb.NotSupportedError`) is a `NotImplementedError` with the library's own message, so
the cell ends `cannot express` with that text, and a later release that accepts the statement fills the cell by a pin change, with no change here. Since 0.4.0 all nine are answered; 0.3.0 refused G02 and G03 (`read.named_path`, and `read.shortest_path`
for `shortestPath`).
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
import graph_base  # noqa: E402
import graph_data as data  # noqa: E402
import graph_writes as writes  # noqa: E402
import humemdb_server  # noqa: E402
import table_engine_humemdb as th  # noqa: E402
from graph_engine_bolt import CYPHER, cypher_params  # noqa: E402

PINNED = th.PINNED
SCHEMA = """
CREATE NODE TABLE Person(id INT64, first_name STRING, city INT64, PRIMARY KEY (id));
CREATE NODE TABLE Message(id INT64, PRIMARY KEY (id));
CREATE NODE TABLE Tag(id INT64, PRIMARY KEY (id));
CREATE REL TABLE KNOWS(FROM Person TO Person, since INT64);
CREATE REL TABLE HAS_CREATOR(FROM Message TO Person);
CREATE REL TABLE HAS_TAG(FROM Message TO Tag);
"""
COUNTS = {
    "person": "MATCH (n:Person) RETURN count(n)",
    "knows": "MATCH ()-[r:KNOWS]->() RETURN count(r)",
    "message": "MATCH (n:Message) RETURN count(n)",
    "tag": "MATCH (n:Tag) RETURN count(n)",
    "has_tag": "MATCH ()-[r:HAS_TAG]->() RETURN count(r)",
}


class GraphHumemDB(writes.CypherWrites, graph_base.GraphBase, th.HumemDBEngine):
    name = "humemdb"
    klass = "in-process"
    OWN_JOB = True
    EXTRA_DEPS = [f"humemdb=={PINNED}"]
    FILE = "graph_lanes_cypher.humemdb"
    FORMS = {q: ["cypher"] for q in CYPHER}
    BULK_PATH = "`executemany` INSERT into the tables that `CREATE NODE TABLE` and `CREATE REL TABLE` made (one transaction per call; `import_file` not used), the class set on the connection, then `ANALYZE`"
    DESIGN_ROW = "humemdb"
    ANALYTICS_KEY = "humemdb"

    def index_plan(self):
        return [
            "none declared: HumemDB makes its traversal indexes from the `CREATE NODE TABLE` and `CREATE REL TABLE` schema (humemai/humemdb#510)"
        ]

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
        self.script(SCHEMA)
        self.insert("INSERT INTO Person(id, first_name, city) VALUES (?, ?, ?)", tables["person"])
        self.insert("INSERT INTO Message(id) VALUES (?)", [(m,) for m, _ in tables["message"]])
        self.insert("INSERT INTO Tag(id) VALUES (?)", [tuple(t) for t in tables["tag"]])
        self.insert("INSERT INTO KNOWS(src, dst, since) VALUES (?, ?, ?)", tables["knows"])
        self.insert("INSERT INTO HAS_CREATOR(src, dst) VALUES (?, ?)", [tuple(r) for r in tables["message"]])
        self.insert("INSERT INTO HAS_TAG(src, dst) VALUES (?, ?)", [tuple(r) for r in tables["has_tag"]])
        memory_peak.stage("finish")
        cx.execute("ANALYZE")
        cx.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchall()
        build_s = time.time() - t0
        memory_peak.stage("check")
        counts = self.counts()  # what the database holds, not the row counts of the input files (#883)
        want = {t: len(r) for t, r in tables.items()}
        cx.close()
        self.cx = None
        if counts != want:
            raise SystemExit(f"the load lost records: stored {counts}, files {want}")
        return {
            "build_s": build_s,
            "rows": counts,
            "store_apparent_bytes": os.path.getsize(path),
            "bulk_path": self.BULK_PATH,
            "indexes": self.index_plan(),
            "graph_form": "cypher",
        }

    def insert(self, sql, rows):
        """One table of the load, as one transaction."""
        self.cx.executemany(sql, rows)

    def script(self, text):
        """The statements of a schema text."""
        self.cx.executescript(text)

    def counts(self):
        with (
            self.check_reads()
        ):  # counts run in the loaded store and before a write cell's writes: they build no DuckDB copy
            return {t: int(self._rows(q)[0][0]) for t, q in COUNTS.items()}

    def _rows(self, text, params=None):
        import humemdb

        try:
            res = self.cx.cypher(text, params or {})
            return [tuple(r.values()) for r in res]
        except humemdb.NotSupportedError as e:
            raise NotImplementedError(f"humemdb {humemdb.__version__}: {e}") from e

    # -- the write cells (#896): one `cypher()` call is one transaction, the openCypher of `graph_writes.CYPHER` (https://docs.humem.ai/humemdb/latest/cypher/)
    def cy_write(self, text, params):
        self._rows(text, params)

    def cy_read(self, text, params):
        return self._rows(text, params)

    def cypher(self, qid, binding):
        rows = self._rows(CYPHER[qid], cypher_params(qid, binding))
        if qid == "G03":
            return [(rows[0][0] if rows and rows[0][0] is not None else -1,)] if binding[0] != binding[1] else [(0,)]
        return [tuple(int(v) for v in r) for r in rows]

    def run_stats(self):
        return {**super().run_stats(), "graph_form": "cypher"}


class GraphHumemDBServer(humemdb_server.HumemDBServedSQL, GraphHumemDB):
    """The same class against `humemdb serve` (humemdb_server.py): the load, every statement and the transactions go over HTTP."""

    def insert(self, sql, rows):
        """The client sends one request for each `executemany`, so a table goes in parts, inside one transaction as in the embedded load."""
        with self.cx.transaction():
            for part in self.batches(rows, th.BATCH):
                self.cx.executemany(sql, part)

    def script(self, text):
        """The server refuses `executescript`, and its message names `conn.batch`: the same statements, as one transaction."""
        self.cx.batch([{"sql": s} for s in text.split(";") if s.strip()])


def suite_bases(mixin, cls):
    """The bases of a suite's class (`graph_snb`, `graph_lsqb`, `graph_snb_bi`): its methods in front of the engine class. In front of the server class they go
    behind the server setup instead, so that the server's `load` is around the suite's and the server of a load ends with it."""
    if cls is GraphHumemDBServer:
        embedded = type(
            f"{mixin.__name__}_{GraphHumemDB.name}", (mixin, GraphHumemDB), {"script": cls.script, "insert": cls.insert}
        )
        return humemdb_server.HumemDBServedSQL, embedded
    return mixin, cls


CLASSES = [GraphHumemDB, GraphHumemDBServer]
