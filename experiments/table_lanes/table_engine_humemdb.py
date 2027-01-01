"""HumemDB in the table lanes (humemai/mmdbbench#328): the library's SQL on its SQLite file, through `humemdb.connect`.

The statements are the SQLite class's, word for word (HumemDB runs SQLite SQL), so the 22 queries, the rewrite rules and the OLTP statements are the SQLite class's and the cells are
compared on the same answers. What differs is the client and the class: `humemdb.connect(path, durability=...)` sets WAL with `synchronous=NORMAL` for `relaxed` (the class
`bounded`) and `synchronous=FULL` for `strict`, and the class reads both back with `PRAGMA` after the connection is made (design 6.6, row `humemdb`). The library has no read-only open, so a run works on a copy of the loaded file, and the bulk load is `executemany` (one transaction per call; `conn.import_file` of 0.5.0 reads CSV and JSON files and is not used). Transactions are real: `with conn.transaction():` commits when the block ends and rolls back when it raises, and the class uses these blocks, not transaction statements in SQL text (which the library accepts since 0.5.0, outside a block). So `has_txn` is True and `begin` enters a `conn.transaction()` block, `commit` leaves it normally and `rollback` leaves it by an exception, which makes `read_modify_write`, `tpch_rf1` and `tpch_rf2` one transaction each, as in the other transactional classes (HumemDB docs/transactions.md).

Only a tagged release from PyPI runs (E3 of the preregistration draft): the version is `humemdb_pin.VERSION`, one for every lane.
"""

import os
import time

import table_engines as tl
import table_tpch as tpch
import memory_peak  # noqa: E402
import humemdb_pin  # noqa: E402  (table_engines puts experiments/ on sys.path)
import time_limits  # noqa: E402
from vector_lane.index_settings import HumemDBSearchList  # noqa: E402

PINNED = humemdb_pin.VERSION  # one version for every lane, humemdb_pin.py
DURABILITY = {tl.CLASS_BOUNDED: "relaxed", tl.CLASS_STRICT: "strict"}  # the `durability` argument of `humemdb.connect`
SYNC = {0: "OFF", 1: "NORMAL", 2: "FULL", 3: "EXTRA"}
BATCH = (
    tl.SQLiteEngine.LOAD_BATCH
)  # the SQLite class loads with the same batch and transaction size (humemai/mmdbbench#880)


class HumemDBEngine(HumemDBSearchList, tl.SQLiteEngine):
    name = "humemdb"
    TPCC = True
    klass = "in-process"
    OWN_JOB = True
    EXTRA_DEPS = [f"humemdb=={PINNED}"]
    FILE = "tpch.humemdb"
    STORED_TYPES = "money and rates `REAL`, dates and time stamps `TEXT`: HumemDB stores SQLite's types, which have no exact decimal and no date"
    has_txn = True  # real transactions through `conn.transaction()` blocks (not `BEGIN` in SQL text)
    _tx = None

    def begin(self):
        self._tx = self.cx.transaction()
        self._tx.__enter__()

    def commit(self):
        tx, self._tx = self._tx, None
        tx.__exit__(None, None, None)  # commits at the block end

    def rollback(self):
        tx, self._tx = self._tx, None
        exc = RuntimeError("rollback")
        tx.__exit__(RuntimeError, exc, None)  # leaves the block by an exception: the library rolls back

    def check_reads(self):
        # a read inside a transaction block always runs on SQLite (HumemDB docs, limits), so the harness's aggregates never build the DuckDB copy,
        # whose triggers the cell's timed writes would then pay
        return self.cx.transaction()

    DESIGN_ROW = "humemdb"
    CLASS_SETTINGS = {
        tl.CLASS_BOUNDED: {"journal_mode": "WAL", "synchronous": "NORMAL"},
        tl.CLASS_STRICT: {"journal_mode": "WAL", "synchronous": "FULL"},
    }

    def _connect(self, path):
        import humemdb

        self.humemdb = humemdb
        # named only when set: the LDBC SNB suites run a release that has no such argument (`HUMEMDB_SNB_VERSION`)
        effort = {} if self.search_list_size is None else {"search_list_size": self.search_list_size}
        self.cx = time_limits.humemdb_lock_wait(humemdb.connect(path, durability=DURABILITY[self.durability], **effort))

    def load(self, data_dir, store):
        os.makedirs(store, exist_ok=True)
        path = os.path.join(store, self.FILE)
        for suffix in ("", "-wal", "-shm"):
            if os.path.exists(path + suffix):
                os.remove(path + suffix)
        self._connect(path)
        cx = self.cx
        t0 = time.time()
        memory_peak.stage("data")
        counts = {}
        for t in self.schema.LOAD_ORDER:
            cols = self.schema.TABLES[t]
            cx.execute(f"CREATE TABLE {t} ({', '.join(f'{c} {self.TYPES[k]}' for c, k in cols)})")
            sql = f"INSERT INTO {t} VALUES ({', '.join('?' * len(cols))})"
            batch, n = [], 0
            for row in self.schema.read_table(os.path.join(data_dir, f"{t}.tbl"), t, as_decimal=False):
                batch.append(row)
                n += 1
                if len(batch) >= BATCH:
                    cx.executemany(sql, batch)  # one transaction per call (the cells use `transaction()` blocks)
                    batch = []
            if batch:
                cx.executemany(sql, batch)
            counts[t] = n
        memory_peak.stage("index")
        for t, cols, uniq in self.schema.INDEXES:
            cx.execute(
                f"CREATE {'UNIQUE ' if uniq else ''}INDEX {tpch.index_name(t, cols, uniq)} ON {t} ({', '.join(cols)})"
            )
        memory_peak.stage("finish")
        cx.execute("ANALYZE")
        cx.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchall()
        version = self.version()
        cx.close()
        self.cx = None
        return {
            "build_s": time.time() - t0,
            "rows": counts,
            "store_apparent_bytes": os.path.getsize(path),
            "server_version": version,
            "ingest_path": f"`executemany` INSERT in batches of {BATCH}, one transaction per call (`import_file` not used), the class `{self.durability}` set on the connection",
        }

    def open(self, store, run_dir, writable):
        os.makedirs(run_dir, exist_ok=True)
        dst = os.path.join(run_dir, self.FILE)
        for suffix in ("", "-wal", "-shm"):
            if os.path.exists(dst + suffix):
                os.remove(dst + suffix)
        tl.pagecache.copyfile(
            os.path.join(store, self.FILE), dst
        )  # the library has no read-only open: every run works on its own copy
        self._connect(dst)
        self.path = dst

    def reopen(self, run_dir, run_vol):
        self.path = os.path.join(run_dir, self.FILE)
        self._connect(self.path)

    def client_connect(self, writes):
        self._connect(self.path)  # the library has no read-only open; `transaction()` takes BEGIN IMMEDIATE

    def is_conflict(self, exc):
        return type(exc).__name__ in ("BusyError", "Busy") or "locked" in str(exc) or "busy" in str(exc).lower()

    def probe_open(self, run_dir):
        os.makedirs(run_dir, exist_ok=True)
        path = os.path.join(run_dir, "probe.humemdb")
        for suffix in ("", "-wal", "-shm"):
            if os.path.exists(path + suffix):
                os.remove(path + suffix)
        self._connect(path)
        self.cx.execute("CREATE TABLE probe (id INTEGER PRIMARY KEY, v TEXT)")

    def version(self):
        import humemdb

        return f"humemdb {humemdb.__version__}"

    def settings(self):
        c = self.cx
        return {
            "synchronous": SYNC[c.execute("PRAGMA synchronous").fetchall()[0][0]],
            "journal_mode": str(c.execute("PRAGMA journal_mode").fetchall()[0][0]).upper(),
            "cache_size": c.execute("PRAGMA cache_size").fetchall()[0][0],
        }

    def query(self, sql):
        return self.cx.execute(sql).fetchall()

    def exec(self, sql, params=()):
        self.cx.execute(sql, params)

    def fetch(self, sql, params=()):
        return self.cx.execute(sql, params).fetchall()

    def many(self, sql, rows):
        self.cx.executemany(sql, rows)

    def is_syntax_error(self, exc):
        m = str(exc).lower()
        return "syntax error" in m or "no such function" in m or "near" in m
