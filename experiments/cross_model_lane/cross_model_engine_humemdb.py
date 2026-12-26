"""HumemDB in the cross-model lane (humemai/mmdbbench#788): SQL and Cypher on one connection, through `humemdb.connect`, public API only.

The corpus is three plain tables, as for SQLite: `records`, `edges` (src, dst) and `vectors` (a BLOB of 32-bit floats); HumemDB runs SQLite's SQL, so the DDL, the indexes and the write statements are the SQLite class's.
A write cell is one `with conn.transaction():` block (not `BEGIN` in SQL text), so CM06, CM08, CM09 and CM10 are one transaction each and a rollback leaves the block by an exception.
The class is the `durability` argument of `humemdb.connect` (`relaxed` is WAL with `synchronous=NORMAL`, `strict` is `synchronous=FULL`), set explicitly and read back with `PRAGMA` (table_engine_humemdb.py).

The vector step is the documented index form in SQL, `ORDER BY vector_distance(v, ?, 'cosine') LIMIT k` over a `CREATE VECTOR INDEX` (cosine) on `vectors`: approximate (DiskANN), so its recall is measured against the exact top-K.
The index takes no search effort. The lane's vectors are unit vectors, so cosine and the inner product rank them alike; ArangoDB, SurrealDB, ArcadeDB, Neo4j and MongoDB use another metric than the inner product here on the same ground.
The filtered step (CM02) and CM11 rank the rows that pass by the same function without the index, so they are exact. CM01 to CM04 and CM12 stay one statement each.
"""

import os
import struct
import time

import cross_model_engines as cm
import table_engine_humemdb as th
import memory_peak  # noqa: E402


class CmHumemDB(cm.CmBase, th.HumemDBEngine):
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
    EFFORT_NA = "approximate (DiskANN), and neither `vector_distance` in SQL nor `CREATE VECTOR INDEX` takes a search effort; recall is checked against the floor only"
    EFFORT_EXACT = False
    EFFORT_EXACT_OPS = ("CM02",)  # the filtered step
    INDEX = "ix_vectors_v"

    def qv(self, q):
        return struct.pack(f"{len(q)}f", *q)

    def index_plan(self):
        return super().index_plan()[:2] + [
            f"vectors: primary key on id and a vector index (`{self.INDEX}`, cosine, the engine's defaults), searched for the steps with no filter; the filtered step is exact"
        ]

    def top_sql(self, filt, k=cm.K):
        if filt:
            return super().top_sql(filt, k)
        # ranked by the bare distance, which is the form the index answers
        return (
            f"SELECT id, 1.0 - distance AS s FROM (SELECT v.id AS id, vector_distance(v.v, {self.ph}, 'cosine') AS distance FROM vectors v "
            f"ORDER BY distance LIMIT {k})"
        )

    def check_plan(self):
        """The unfiltered step asks the vector index, or the load ends: a change of the statement or of the engine must not turn it into an exact scan in silence."""
        rows = self.cx.execute(
            f"EXPLAIN QUERY PLAN {self.top_sql(False)}", (self.qv([1.0] * int(self.dim)),)
        ).fetchall()
        if not any("humemdb_vector_search" in str(r[-1]) for r in rows):
            raise RuntimeError(f"the vector step does not use the index {self.INDEX}: {[r[-1] for r in rows]}")

    def create_vector_index(self):
        self.cx.cypher(
            f"CREATE VECTOR INDEX {self.INDEX} IF NOT EXISTS FOR (d:vectors) ON d.v "
            f"OPTIONS {{indexConfig: {{`vector.dimensions`: {int(self.dim)}, `vector.similarity_function`: 'cosine'}}}}"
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
        self.close()
        return info


cm.ENGINES[CmHumemDB.name] = CmHumemDB
