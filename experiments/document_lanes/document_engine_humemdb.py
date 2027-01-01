"""HumemDB in the document lanes (humemai/mmdbbench#788): a document is JSON text in a plain table, with an index on each extracted field, through `humemdb.connect`.

This is the storage that HumemDB documents for documents (docs/README.md "Storage per data model", docs/research/storage-per-model.md, humemai/humemdb#430): JSON text with an index
on the extracted field (an expression index, which reads the same as a generated column), never an unindexed filter, no shredded side table. It is a plain table (`works(id, doc)`),
not a built-in document type: HumemDB has none. The SQL and the six indexes are the SQLite class's, word for word (HumemDB runs SQLite SQL on its own bundled SQLite), so the thirteen
queries and the capabilities are compared on the same texts. What differs is the client and the class: `humemdb.connect(path, durability=...)` sets WAL with `synchronous=NORMAL` for
`relaxed` (the class `bounded`) and `synchronous=FULL` for `strict`, set on the connection of the load too, and both are read back with `PRAGMA` (table_engine_humemdb.py). A
multi-statement write is `with conn.transaction():` and a rollback leaves the block by an exception. No setting other than the
class is touched, and nothing is done that a user of the published package could not do.

Only a tagged release from PyPI runs (E3 of the preregistration draft): the version is `humemdb_pin.VERSION`, one for every lane.
"""

import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
for p_ in (HERE, os.path.join(os.path.dirname(HERE), "table_lanes")):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import document_data as data  # noqa: E402
import document_engines as de  # noqa: E402
import humemdb_server  # noqa: E402
import memory_peak  # noqa: E402
import table_engine_humemdb as th  # noqa: E402

PINNED = th.PINNED
BATCH = (
    de.DocSQLite.LOAD_BATCH
)  # the SQLite class loads with the same batch and transaction size (humemai/mmdbbench#880)


class _Rollback(Exception):
    """Raised inside a `transaction()` block to leave it, which the library rolls back."""


class DocHumemDB(de.DocSQLite, th.HumemDBEngine):
    name = "humemdb"
    klass = "in-process"
    OWN_JOB = True
    EXTRA_DEPS = [f"humemdb=={PINNED}"]
    FILE = "works.humemdb"
    REPLACE_STMT = "UPDATE works SET doc = ? WHERE id = ?"

    def load(self, data_dir, store):
        os.makedirs(store, exist_ok=True)
        path = os.path.join(store, self.FILE)
        for suffix in ("", "-wal", "-shm"):
            if os.path.exists(path + suffix):
                os.remove(path + suffix)
        self._connect(path)  # the class of the run is set explicitly on the connection of the load too
        cx = self.cx
        t0, n, batch = time.time(), 0, []
        memory_peak.stage("data")
        cx.execute("CREATE TABLE works (id TEXT PRIMARY KEY, doc TEXT NOT NULL)")
        for i, _, raw in data.iter_docs(self.load_files(data_dir)):
            batch.append((i, raw.decode("utf-8")))
            n += 1
            if len(batch) >= BATCH:
                cx.executemany("INSERT INTO works VALUES (?, ?)", batch)  # one transaction per call
                batch = []
        if batch:
            cx.executemany("INSERT INTO works VALUES (?, ?)", batch)

        memory_peak.stage("index")
        self.create_indexes(cx)  # the lane's one index list (document_indexes.py), the SQLite class's own method
        memory_peak.stage("finish")
        cx.execute("ANALYZE")
        cx.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchall()
        version = self.version()
        cx.close()
        self.cx = None
        return {
            "build_s": time.time() - t0,
            "rows": {"works": n},
            "store_apparent_bytes": os.path.getsize(path),
            "indexes": self.index_plan(),
            "server_version": version,
            "ingest_path": f"`executemany` INSERT in batches of {BATCH}, one transaction per call (`import_file` not used), the class `{self.durability}` set on the connection; storage: JSON text in a plain table `works(id, doc)` with expression indexes, as HumemDB documents it (not a built-in document type)",
        }

    def d03(self, docs):
        with self.cx.transaction():  # commits when the block ends, rolls back when it raises
            self.cx.executemany("INSERT INTO works VALUES (?, ?)", [(d["id"], json.dumps(d)) for d in docs])

    def cap_txn_rollback(self, doc):
        n = self.count()
        try:
            with self.cx.transaction():
                self.cx.execute("DELETE FROM works WHERE id = ?", (doc["id"],))
                raise _Rollback
        except _Rollback:
            pass
        if self.count() != n:
            raise RuntimeError("the delete survived the rollback")
        return "with conn.transaction(): DELETE ...; raise inside the block (the library rolls back); the work is still there"


class DocHumemDBServer(humemdb_server.HumemDBServedSQL, DocHumemDB):
    """The same class against `humemdb serve` (humemdb_server.py): the load, the operations and the transaction go over HTTP."""


for c in (DocHumemDB, DocHumemDBServer):
    de.ENGINES[c.name] = c
    de.STUBS.pop(c.name, None)
