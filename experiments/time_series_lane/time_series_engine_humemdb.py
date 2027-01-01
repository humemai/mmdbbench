"""HumemDB in the time-series lane (humemai/mmdbbench#788): a table keyed by `(series, ts)` as `WITHOUT ROWID`, through `humemdb.connect`.

This is the storage that HumemDB documents for time series (docs/README.md "Storage per data model", docs/research/storage-per-model.md, humemai/humemdb#430): a table with the key `(series, ts)`
as `WITHOUT ROWID`, bucketed rows not chosen. It is a plain table, not a built-in time-series type: HumemDB has none. The series is the host tag (`hostname`) and `ts` is the lane's `time` column, so the
primary key `(hostname, "time")` is the clustered order of the table and replaces the SQLite class's `(hostname, time)` index; the other tags and the readings are columns. The one other index is the SQLite
class's `("time")`, for the five query types that read all hosts. The SQL texts of the queries are the SQLite class's (`sql_text`), and the bulk load is `executemany` in one transaction with the indexes created
after. Nothing other than the class is tuned: `humemdb.connect(path, durability=...)` sets WAL with `synchronous=NORMAL` for `relaxed` (the class `bounded`) and `synchronous=FULL` for `strict`, and both are read
back with `PRAGMA` (table_engine_humemdb.py).

Only a tagged release from PyPI runs (E3 of the preregistration draft): the version is `humemdb_pin.VERSION`, one for every lane.
"""

import os
import sys
import time

import time_series_engines as te  # noqa: E402
import memory_peak  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
TL = os.path.join(os.path.dirname(HERE), "table_lanes")
if TL not in sys.path:
    sys.path.insert(0, TL)

import table_engine_humemdb as th  # noqa: E402
import humemdb_server  # noqa: E402
import time_series_data as data  # noqa: E402

PINNED = th.PINNED
bc = te.bc
_q = te._q


class TsHumemDB(te.TsKeyedLayout, te.TsBase, th.HumemDBEngine):
    name = "humemdb"
    klass = "in-process"
    OWN_JOB = True
    EXTRA_DEPS = [f"humemdb=={PINNED}"]
    FILE = "time_series_lane.humemdb"
    DESIGN_ROW = "humemdb"
    BULK_PATH = "`executemany` inside one transaction (`import_file` not used), the table keyed `(hostname, time)` as WITHOUT ROWID, the `time` index created after"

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
        memory_peak.stage("index")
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
        memory_peak.stage("data")
        self.create_schema(prep[0], with_indexes=False)
        info = self.ingest(prep)
        memory_peak.stage("finish")
        self.exec("ANALYZE")
        self.cx.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchall()
        build = time.time() - t0
        memory_peak.stage("check")
        counts = self.counts()
        self.close()
        return {
            "build_s": build,
            "rows": counts,
            "store_apparent_bytes": os.path.getsize(path),
            "bulk_path": info["path"],
            "indexes": self.index_plan(),
        }


class TsHumemDBServer(humemdb_server.HumemDBServedSQL, TsHumemDB):
    """The same class against `humemdb serve` (humemdb_server.py): the load, the queries and the writes go over HTTP."""

    def state_digests(self):
        """As the embedded class's, by pages: a whole table is more than one answer holds."""
        out = {}
        for m in self.schema.m:
            d = data.TableDigest()
            for row in self._pages(m):
                d.add(row)
            out[m] = d.to_json()
        return out

    def _pages(self, m):
        """Every row of a table: by its key `(hostname, time)`, or by rowid for a table without the host tag, which has one."""
        columns = self.schema.columns(m)
        if "hostname" in columns:
            key, select, skip = ("hostname", "time"), "*", 0
        else:
            key, select, skip = ("rowid",), "rowid, *", 1
        names = ", ".join(f'"{c}"' for c in key)
        places = [i if skip else columns.index(c) for i, c in enumerate(key)]
        first = f"SELECT {select} FROM {m} ORDER BY {names} LIMIT ?"
        after = f"SELECT {select} FROM {m} WHERE ({names}) > ({', '.join('?' * len(key))}) ORDER BY {names} LIMIT ?"
        rows = self.fetch(first, (self.PAGE,))
        while rows:
            for row in rows:
                yield row[skip:]
            rows = self.fetch(after, (*(rows[-1][i] for i in places), self.PAGE))


te.ENGINES[TsHumemDB.name] = TsHumemDB
te.ENGINES[TsHumemDBServer.name] = TsHumemDBServer
