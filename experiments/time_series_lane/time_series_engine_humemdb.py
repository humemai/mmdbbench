"""HumemDB in the time-series lane (humemai/mmdbbench#788): a table keyed by `(series, ts)` as `WITHOUT ROWID`, through `humemdb.connect`.

This is the storage that HumemDB documents for time series (docs/README.md "Storage per data model", docs/research/storage-per-model.md, humemai/humemdb#430): a table with the key `(series, ts)`
as `WITHOUT ROWID`, bucketed rows not chosen. It is a plain table, not a built-in time-series type: HumemDB has none. The series is the host tag (`hostname`) and `ts` is the lane's `time` column, so the
primary key `(hostname, "time")` is the clustered order of the table and replaces the SQLite class's `(hostname, time)` index; the other tags and the readings are columns. The one other index is the SQLite
class's `("time")`, for the five query types that read all hosts. The SQL texts of the queries are the SQLite class's (`sql_text`), and the bulk load is `executemany` in one transaction with the indexes created
after. Nothing other than the class is tuned: `humemdb.connect(path, durability=...)` sets WAL with `synchronous=NORMAL` for `relaxed` (the class `bounded`) and `synchronous=FULL` for `strict`, and both are read
back with `PRAGMA` (table_engine_humemdb.py).

Only a tagged release from PyPI runs (E3 of the preregistration draft): `humemdb==0.3.0`, the latest release on PyPI (published 2026-12-14). The table lane and the other lanes' HumemDB classes still pin 0.2.0.
"""

import os
import sys
import time

import time_series_engines as te  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
TL = os.path.join(os.path.dirname(HERE), "table_lanes")
if TL not in sys.path:
    sys.path.insert(0, TL)

import table_engine_humemdb as th  # noqa: E402
import time_series_data as data  # noqa: E402

PINNED = "0.3.0"
bc = te.bc
_q = te._q


class TsHumemDB(te.TsBase, th.HumemDBEngine):
    name = "humemdb"
    klass = "in-process"
    OWN_JOB = True
    EXTRA_DEPS = [f"humemdb=={PINNED}"]
    FILE = "time_series_lane.humemdb"
    DESIGN_ROW = "humemdb"
    BULK_PATH = "`executemany` inside one transaction (the library has no bulk loader), the table keyed `(hostname, time)` as WITHOUT ROWID, the `time` index created after"

    def ddl(self, schema):
        out = []
        for m, (tags, fields) in schema.m.items():
            cols = (
                [f"{_q(t)} {self.TAG_TYPE} NOT NULL" if t == te.HOST_COL else f"{_q(t)} {self.TAG_TYPE}" for t in tags]
                + ['"time" BIGINT NOT NULL']
                + [f"{_q(f)} {self.TYPES[k]}" for f, k in fields]
            )
            key = f', PRIMARY KEY ({te.HOST_COL}, "time")) WITHOUT ROWID' if te.HOST_COL in tags else ")"
            out.append(f"CREATE TABLE {_q(m)} ({', '.join(cols)}{key}")
        return out

    def index_ddl(self, schema):
        return [f'CREATE INDEX ix_{m}_time ON {m} ("time")' for m in schema.m]

    def index_plan(self):
        return [
            "every measurement: the primary key (hostname, time) as WITHOUT ROWID (the table's own order), and (time), the second created after the load, inside the clock of the load",
            "no index on the tags other than hostname; the five query types that read all hosts scan the window",
        ]

    def open(self, store, run_dir, writable):
        if not self.fresh:
            super().open(store, run_dir, writable)
        else:
            os.makedirs(run_dir, exist_ok=True)
            path = os.path.join(run_dir, self.FILE)
            for suffix in ("", "-wal", "-shm"):
                if os.path.exists(path + suffix):
                    os.remove(path + suffix)
            self._connect(path)  # the class, set explicitly on the connection and read back (`settings`)

    def expected_settings(self):
        return {"synchronous": self.CLASS_SETTINGS[self.durability]["synchronous"]}

    def durability_readback(self):
        s = self.settings()
        return {"synchronous": s["synchronous"], "journal_mode": s["journal_mode"], "class_flag": self.class_flag()}

    def ingest_bulk(self, schema, batches, run_dir):
        self.begin()
        try:
            for batch in batches:
                for m, rows in batch.items():
                    self.many(self.insert_sql(m), rows)
        except BaseException:
            self.rollback()
            raise
        self.commit()
        t0 = time.perf_counter()
        self.create_indexes(schema)
        return {"path": self.BULK_PATH, "batches": 1, "index_build_s": time.perf_counter() - t0}

    def load(self, data_dir, store):
        os.makedirs(store, exist_ok=True)
        path = os.path.join(store, self.FILE)
        for suffix in ("", "-wal", "-shm"):
            if os.path.exists(path + suffix):
                os.remove(path + suffix)
        prep = data.prepare_batches(data.files_of(data_dir), 10_000)
        self._connect(path)
        t0 = time.time()
        self.create_schema(prep[0], with_indexes=False)
        info = self.ingest(prep)
        self.exec("ANALYZE")
        self.cx.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchall()
        build = time.time() - t0
        counts = self.counts()
        self.close()
        return {
            "build_s": build,
            "rows": counts,
            "store_bytes": os.path.getsize(path),
            "bulk_path": info["path"],
            "indexes": self.index_plan(),
        }


te.ENGINES[TsHumemDB.name] = TsHumemDB
