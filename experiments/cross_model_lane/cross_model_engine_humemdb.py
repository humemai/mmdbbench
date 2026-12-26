"""HumemDB in the cross-model lane (humemai/mmdbbench#788): SQL and Cypher on one connection, through `humemdb.connect`, public API only.

The corpus is three plain tables, as for SQLite: `records`, `edges` (src, dst) and `vectors` (a BLOB of 32-bit floats); HumemDB runs SQLite's SQL, so the DDL, the indexes and the write statements are the SQLite class's.
A write cell is one `with conn.transaction():` block (not `BEGIN` in SQL text), so CM06, CM08, CM09 and CM10 are one transaction each and a rollback leaves the block by an exception.
The class is the `durability` argument of `humemdb.connect` (`relaxed` is WAL with `synchronous=NORMAL`, `strict` is `synchronous=FULL`), set explicitly and read back with `PRAGMA` (table_engine_humemdb.py).

The vector step is the exact top-K by `vec1_cos_distance`, the library's own SQL function, ties by id, in the SQL texts of the base class. The lane's vectors are unit vectors, so cosine and the inner product rank them alike;
ArangoDB, SurrealDB, ArcadeDB, Neo4j and MongoDB use another metric than the inner product here on the same ground. No vector index is created: the default index of the pinned release is an exact scan as well, and a function in the
statement keeps CM01 to CM04 one statement each.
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
        "vector": "built in",  # the SQL function `vec1_cos_distance` over a BLOB column: an exact scan
        "graph": "none (the hop is a join on the edge table; Cypher over the mapped tables was not used)",
        "record": "table row",
    }
    IP = "(1.0 - vec1_cos_distance(v.v, ?))"  # the cosine similarity; unit vectors, so the order of the inner product

    def qv(self, q):
        return struct.pack(f"{len(q)}f", *q)

    def rollback(self):
        th.HumemDBEngine.rollback(self)

    def load(self, data_dir, store):
        os.makedirs(store, exist_ok=True)
        path = os.path.join(store, self.FILE)
        for suffix in ("", "-wal", "-shm"):
            if os.path.exists(path + suffix):
                os.remove(path + suffix)
        self._connect(path)
        t0 = time.time()
        memory_peak.stage("data")
        for s in self.schema_ddl():
            self.exec(s)
        self.bulk_insert(data_dir)
        memory_peak.stage("index")
        for s in self.index_ddl():
            self.exec(s)
        memory_peak.stage("finish")
        self.exec("ANALYZE")
        self.cx.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchall()
        build = time.time() - t0
        memory_peak.stage("check")
        info = self.load_info(build, path)
        self.close()
        return info


cm.ENGINES[CmHumemDB.name] = CmHumemDB
