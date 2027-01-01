"""HumemDB in the cross-model lane (humemai/mmdbbench#788): SQL and Cypher on one connection, through `humemdb.connect`, public API only.

The corpus is three plain tables, as for SQLite: `records`, `edges` (src, dst) and `vectors` (a BLOB of 32-bit floats); HumemDB runs SQLite's SQL, so the DDL, the indexes and the write statements are the SQLite class's.
A write cell is one `with conn.transaction():` block (not `BEGIN` in SQL text), so CM06, CM08, CM09 and CM10 are one transaction each and a rollback leaves the block by an exception.
The class is the `durability` argument of `humemdb.connect` (`relaxed` is WAL with `synchronous=NORMAL`, `strict` is `synchronous=FULL`), set explicitly and read back with `PRAGMA` (table_engine_humemdb.py).

The vector step is the documented index form in SQL, `ORDER BY vector_distance(v, ?, 'cosine') LIMIT k` over a `CREATE VECTOR INDEX` (cosine) on `vectors`: approximate (DiskANN), so its recall is measured against the exact top-K.
The index is built with 32-bit vectors, `max_degree` 32 and `build_list_size` 100 (#1315), and its search effort `search_list_size` is chosen per operation by `qualify` (a new value opens the handle,
or restarts the server). The lane's vectors are unit vectors, so cosine and the inner product rank them alike; ArangoDB, SurrealDB, ArcadeDB, Neo4j and MongoDB use another metric than the inner product here on the same ground.
The filtered step (CM02) is the documented join form (docs/cypher.md, "Joins in a nearest-rows search"), which the index answers too: approximate, so its recall is measured against the
exact top-10 of the rows that pass, and the exact form runs when it is under the floor. CM11 ranks by definition exactly, without the index. CM01 to CM04 and CM12 stay one statement each.
"""

import os
import struct
import time

import cross_model_engines as cm
import table_engine_humemdb as th
import humemdb_server
import memory_peak  # noqa: E402
from cross_model_effort import EffortMixin, ef_ladder  # noqa: E402
from vector_lane import index_settings  # noqa: E402


class CmHumemDB(EffortMixin, cm.CmBase, th.HumemDBEngine):
    name = "humemdb"
    FILE = "cross_model_lane.humemdb"
    VTYPE = "BLOB"
    BULK_PATH = (
        "one `transaction()` block of batched `executemany` INSERTs (`import_file` not used), indexes created after"
    )
    MODELS = {
        "vector": "built in",  # a vector index over a BLOB column
        "graph": "none (the hop is a join on the edge table; Cypher over the mapped tables was not used)",
        "record": "table row",
    }
    IP = "(1.0 - vector_distance(v.v, ?, 'cosine'))"  # the cosine similarity; unit vectors, so the order of the inner product
    EFFORT_KNOB = "search_list_size"
    EFFORT_OPS = ("CM01", "CM02", "CM03", "CM04", "CM12")
    EFFORT_MAX = 10000  # the documented maximum
    CM02_EXACT = "cm02_exact"
    _exact = False  # `cm02_exact`: the filtered step ranked by two sort keys, a form that no index answers (docs/cypher.md, "pgvector operators")
    INDEX = "ix_vectors_v"

    def effort_ladder(self):
        return ef_ladder(cap=self.EFFORT_MAX)

    def preset_effort(self, rec):
        """The effort a timed cell will apply, known before the open: a server then starts with it and is not restarted inside the cell."""
        if rec and rec.get("mode") == "ladder" and rec.get("index_settings") == index_settings.TAG:
            self.search_list_size = int(rec["chosen"])

    def _apply_effort(self, v):
        self.set_search_list(v)

    def _read_effort(self):
        return self.search_list_size

    def qv(self, q):
        return struct.pack(f"{len(q)}f", *q)

    def index_plan(self):
        return super().index_plan()[:2] + [
            f"vectors: primary key on id and a vector index (`{self.INDEX}`, cosine, 32-bit, max_degree 32, build_list_size 100), searched for every step but CM11, whose ranking is exact; a B-tree on the year for the filter"
        ]

    def top_sql(self, filt, k=cm.K):
        if self._exact:
            return super().top_sql(filt, k)
        join = f"JOIN records r ON r.id = v.id WHERE r.year BETWEEN {self.ph} AND {self.ph} " if filt else ""
        # ranked by the bare distance, which is the form the index answers
        return (
            f"SELECT id, 1.0 - distance AS s FROM (SELECT v.id AS id, vector_distance(v.v, {self.ph}, 'cosine') AS distance FROM vectors v "
            f"{join}ORDER BY distance LIMIT {k})"
        )

    def cm02_exact(self, b):
        self._exact = True
        try:
            return self.cm01(b, filt=True)
        finally:
            self._exact = False

    def index_plans(self):
        """{operation: the lines of `EXPLAIN QUERY PLAN`} of the whole statement of every operation whose vector step asks the index. The operations
        build the statements themselves; `fetch` explains them in place of running them. CM07 runs the step alone, inside its transaction."""
        plans, binding = {}, {"q": [1.0] * int(self.dim), "year_min": 0, "year": [0, 9999]}

        def explain(op):
            def fetch(sql, params=()):
                plans[op] = [str(r[-1]) for r in self.cx.execute(f"EXPLAIN QUERY PLAN {sql}", tuple(params)).fetchall()]
                return []

            return fetch

        try:
            for op in ("cm01", "cm02", "cm03", "cm04", "cm12"):
                self.fetch = explain(op.upper())
                getattr(self, op)(binding)
            explain("CM07")(self.top_sql(False), self.top_params(binding, False))
        finally:
            del self.fetch  # the method of the class again
        return plans

    def check_plan(self):
        """Every one of these steps asks the vector index, or the load ends: a change of a statement or of the engine must not turn it into an exact scan in silence."""
        for op, lines in self.index_plans().items():
            if not any("humemdb_vector_search" in line for line in lines):
                raise RuntimeError(f"the vector step of {op} does not use the index {self.INDEX}: {lines}")

    def create_vector_index(self):
        self.cx.cypher(
            f"CREATE VECTOR INDEX {self.INDEX} IF NOT EXISTS FOR (d:vectors) ON d.v "
            f"OPTIONS {{indexConfig: {{`vector.dimensions`: {int(self.dim)}, `vector.similarity_function`: 'cosine', {index_settings.HUMEMDB_OPTIONS}}}}}"
        )

    def rollback(self):
        th.HumemDBEngine.rollback(self)

    def load(self, data_dir, store):
        os.makedirs(store, exist_ok=True)
        path = os.path.join(store, self.FILE)
        for suffix in ("", "-wal", "-shm"):
            if os.path.exists(path + suffix):
                os.remove(path + suffix)
        self.dim = cm.data.source_counts(data_dir)["dim"]
        self._connect(path)
        t0 = time.time()
        memory_peak.stage("data")
        for s in self.schema_ddl():
            self.exec(s)
        self.bulk_insert(data_dir)
        memory_peak.stage("index")
        for s in self.index_ddl():
            self.exec(s)
        self.create_vector_index()
        memory_peak.stage("finish")
        self.exec("ANALYZE")
        self.cx.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchall()
        build = time.time() - t0
        memory_peak.stage("check")
        self.check_plan()
        info = self.load_info(build, path)
        info["vector_index"] = index_settings.humemdb_index_settings(self.cx, self.INDEX)
        self.close()
        return info


class CmHumemDBServer(humemdb_server.HumemDBServedSQL, CmHumemDB):
    """The same class against `humemdb serve` (humemdb_server.py): the load, the statements and the transactions go over HTTP."""


cm.ENGINES[CmHumemDB.name] = CmHumemDB
cm.ENGINES[CmHumemDBServer.name] = CmHumemDBServer
