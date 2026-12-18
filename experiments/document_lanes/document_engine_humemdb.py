"""HumemDB in the document lanes (humemai/mmdbbench#788): a document is JSON text in a plain table, with an index on each extracted field, through `humemdb.connect`.

This is the storage that HumemDB documents for documents (docs/README.md "Storage per data model", docs/research/storage-per-model.md, humemai/humemdb#430): JSON text with an index
on the extracted field (an expression index, which reads the same as a generated column), never an unindexed filter, no shredded side table. It is a plain table (`works(id, doc)`),
not a built-in document type: HumemDB has none. The SQL and the six indexes are the SQLite class's, word for word (HumemDB runs SQLite SQL on its own bundled SQLite), so the thirteen
queries and the capabilities are compared on the same texts. What differs is the client and the class: `humemdb.connect(path, durability=...)` sets WAL with `synchronous=NORMAL` for
`relaxed` (the class `bounded`) and `synchronous=FULL` for `strict`, set on the connection of the load too, and both are read back with `PRAGMA` (table_engine_humemdb.py). The library
refuses `BEGIN`, `COMMIT` and `ROLLBACK` in SQL text, so a multi-statement write is `with conn.transaction():` and a rollback leaves the block by an exception. No setting other than the
class is touched, and nothing is done that a user of the published package could not do.

Only a tagged release from PyPI runs (E3 of the preregistration draft): `humemdb==0.3.0`, the latest release on PyPI (published 2026-12-14). The table lane and the other lanes' HumemDB classes still
pin `humemdb==0.2.0`.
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
import table_engine_humemdb as th  # noqa: E402

PINNED = "0.3.0"
BATCH = 5000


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
        cx.execute("CREATE TABLE works (id TEXT PRIMARY KEY, doc TEXT NOT NULL)")
        for i, _, raw in data.iter_docs(self.load_files(data_dir)):
            batch.append((i, raw.decode("utf-8")))
            n += 1
            if len(batch) >= BATCH:
                cx.executemany("INSERT INTO works VALUES (?, ?)", batch)  # one transaction per call
                batch = []
        if batch:
            cx.executemany("INSERT INTO works VALUES (?, ?)", batch)

        def j(p):
            return f"json_extract(doc, '{p}')"

        cx.execute(f"CREATE INDEX ix_ty ON works ({j('$.type')}, {j('$.publication_year')}, {j('$.cited_by_count')})")
        cx.execute(f"CREATE INDEX ix_cbc ON works ({j('$.cited_by_count')})")
        cx.execute(f"CREATE INDEX ix_oa ON works ({j('$.open_access.oa_status')}, {j('$.publication_year')})")
        cx.execute(f"CREATE INDEX ix_doi ON works ({j('$.ids.doi')})")
        cx.execute("ANALYZE")
        cx.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchall()
        version = self.version()
        cx.close()
        self.cx = None
        return {
            "build_s": time.time() - t0,
            "rows": {"works": n},
            "store_bytes": os.path.getsize(path),
            "indexes": self.index_plan(),
            "server_version": version,
            "ingest_path": f"`executemany` INSERT in batches of {BATCH}, one transaction per call (no bulk loader in the library), the class `{self.durability}` set on the connection; storage: JSON text in a plain table `works(id, doc)` with expression indexes, as HumemDB documents it (not a built-in document type)",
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


de.ENGINES[DocHumemDB.name] = DocHumemDB
de.STUBS.pop(DocHumemDB.name, None)
