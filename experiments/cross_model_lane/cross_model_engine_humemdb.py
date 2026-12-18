"""HumemDB in the cross-model lane (humemai/mmdbbench#788): SQL and Cypher on one connection, through `humemdb.connect`, public API only.

The corpus is three plain tables, as for SQLite: `records`, `edges` (src, dst) and `vectors` (a BLOB of 32-bit floats); HumemDB runs SQLite's SQL, so the DDL, the indexes and the write statements are the SQLite class's.
A write cell is one `with conn.transaction():` block (the library refuses BEGIN, COMMIT and ROLLBACK in SQL text), so CM06, CM08, CM09 and CM10 are one transaction each and a rollback leaves the block by an exception.
The class is the `durability` argument of `humemdb.connect` (`relaxed` is WAL with `synchronous=NORMAL`, `strict` is `synchronous=FULL`), set explicitly and read back with `PRAGMA` (table_engine_humemdb.py).

What the pinned release cannot express is shown, with the library's own message: the vector step of this lane scores by inner product. `vec1` offers cosine and L2 distances in SQL (`vec1_cos_distance`, `vec1_l2_distance`) and no inner product,
and the Cypher form `vector_distance(n.v, $q, 'ip')` is refused by the release. So CM01, CM02, CM03, CM04 and CM07, which start with the vector step, are `cannot express`: the class asks the library at run time, and the cell shows its answer.
CM08 and CM09 write through SQL, but the lane checks them with CM01 and CM03, which need the vector step, so their cells end `cannot express` with the same message. CM06 (read, then update, one transaction) and CM10 (atomicity) run. No other score is substituted (cosine equals the inner product only on unit vectors, which is a different function and a different rewrite). When a later release accepts the form, the cell does not pass silently: it fails until the composed form is written.
"""

import os
import struct
import time

import cross_model_engines as cm
import table_engine_humemdb as th

OPS_WITH_VECTOR_STEP = ("CM01", "CM02", "CM03", "CM04", "CM07")


class CmHumemDB(cm.CmBase, th.HumemDBEngine):
    name = "humemdb"
    FILE = "cross_model_lane.humemdb"
    VTYPE = "BLOB"
    BULK_PATH = "one `transaction()` block of batched `executemany` INSERTs (the library has no bulk loader), indexes created after"
    MODELS = {
        "vector": "built in",
        "graph": "none (the hop is a join on the edge table; Cypher over the mapped tables was not used)",
        "record": "table row",
    }
    KIND = {**cm.CmBase.KIND, **{op: "cannot" for op in OPS_WITH_VECTOR_STEP}}
    # the Cypher text of the vector step, as the lane scores it: exact inner product, ties by id
    TOP_CYPHER = (
        "MATCH (n:vectors) RETURN n.id AS id, vector_distance(n.v, $q, 'ip') AS s ORDER BY s DESC, id ASC LIMIT 10"
    )

    def qv(self, q):
        return struct.pack(f"{len(q)}f", *q)

    def rollback(self):
        th.HumemDBEngine.rollback(self)

    def _vector_step(self, b):
        try:
            rows = list(self.cx.cypher(self.TOP_CYPHER, {"q": [float(x) for x in b["q"]]}))
        except Exception as e:  # noqa: BLE001  the library's own message is the reason of the cell
            raise NotImplementedError(f"{type(e).__name__}: {e}") from e
        raise RuntimeError(
            f"the release answered the vector step ({len(rows)} rows): this class has no composed form of the operation yet, write it before the cell can pass"
        )

    cm01 = cm02 = cm03 = cm04 = cm07 = _vector_step

    def load(self, data_dir, store):
        os.makedirs(store, exist_ok=True)
        path = os.path.join(store, self.FILE)
        for suffix in ("", "-wal", "-shm"):
            if os.path.exists(path + suffix):
                os.remove(path + suffix)
        rec, edges, vec = self.load_rows(data_dir)
        self._connect(path)
        t0 = time.time()
        for s in self.schema_ddl():
            self.exec(s)
        self.bulk_insert(rec, edges, vec)
        for s in self.index_ddl():
            self.exec(s)
        self.exec("ANALYZE")
        self.cx.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchall()
        build = time.time() - t0
        info = self.load_info(build, path)
        self.close()
        return info


cm.ENGINES[CmHumemDB.name] = CmHumemDB
