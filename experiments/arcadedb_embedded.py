"""ArcadeDB embedded: the engine class that the lanes of the document and text-search models build on (`DocArcade`, `TextArcadeDB`). It holds what they share (the JVM
arguments, the store copy of a run, the durability read-back, the statements); each lane loads its own data. It is in no registry by itself.
Import `table_engines` first, or have `experiments/table_lanes` on the path.
"""

import copy
import os
import shutil

import arcadedb_build as ab
import vendor_memory
import table_engines as tl


class ArcadeEngine(tl.Engine):
    name = "arcadedb_embedded"
    OWN_JOB = True  # an adapter smoke job of its own (adapter_ci.served_engines)
    EXTRA_DEPS = [
        "arcadedb-jvm==26.12.1.post1"
    ]  # the Java engine through JPype, the wheel of the lanes' other commands
    JAVA = "21"
    ARCADEDB_BUILD = "jvm"  # `arcadedb_embedded_native` is this class on the `arcadedb` wheel (arcadedb_build.variant)
    FORM = "embedded"
    # `txWalFlush` is set as a JVM argument at process start (a cell is one process), so the setting is read from the opened database and not from an
    # `ALTER DATABASE` that reads back at once and takes effect only after a reopen (design 6.6).
    DESIGN_ROW = "arcadedb"
    CLASS_SETTINGS = {tl.CLASS_BOUNDED: {"txWalFlush": 0}, tl.CLASS_STRICT: {"txWalFlush": 1}}

    def _lib(self):
        import _arcadedb_import
        import bench_common

        self.ai, self.bc = _arcadedb_import, bench_common
        lib = _arcadedb_import.load()
        ab.check_loaded(self.ARCADEDB_BUILD)
        return lib

    def _kw(self):
        flush = self.CLASS_SETTINGS[self.durability]["txWalFlush"]
        return {
            "jvm_kwargs": {
                "heap_size": vendor_memory.jvm_heap(self.mem_gb),
                "jvm_args": f"-Darcadedb.txWalFlush={flush}",
            }
        }

    def open(self, store, run_dir, writable):
        arcadedb = self._lib()
        os.makedirs(run_dir, exist_ok=True)
        dst = os.path.join(run_dir, "db")
        shutil.rmtree(dst, ignore_errors=True)
        tl.pagecache.copytree(
            os.path.join(store, "db"), dst
        )  # one JVM per database directory: every run has its own copy
        self.db = arcadedb.open_database(dst, **self._kw())
        self.cx = self.db

    def reopen(self, run_dir, run_vol):
        self.db = self._lib().open_database(os.path.join(run_dir, "db"), **self._kw())
        self.cx = self.db

    def client_mode(self, writes):
        return "threads"  # one process may open a database

    def client_thread_copy(self):
        e = copy.copy(self)
        e._tx = False  # ArcadeDB keeps a transaction per thread; this copy keeps its own flag
        return e

    def client_close(self):
        pass  # the database is the cell's

    def is_conflict(self, exc):
        return "ConcurrentModification" in str(exc) or "NeedRetry" in str(exc)

    def close(self):
        if self.cx:
            self.cx.close()
            self.cx = None

    def version(self):
        return "arcadedb " + self.ai.dist_version()

    def settings(self):
        return {
            "txWalFlush": self.tx_wal_flush(),
            "heap": vendor_memory.jvm_heap(self.mem_gb),
            **ab.identity(self.FORM, self.ARCADEDB_BUILD),
        }

    def probe_open(self, run_dir):
        arcadedb = self._lib()
        os.makedirs(run_dir, exist_ok=True)
        path = os.path.join(run_dir, "probe-db")
        shutil.rmtree(path, ignore_errors=True)
        self.db = self.cx = arcadedb.create_database(path, **self._kw())
        self.db.command("sql", "CREATE DOCUMENT TYPE Probe")

    def rollback(self):
        self._tx = False
        return self.db.rollback()

    def probe_commit(self, i):
        self.db.begin()
        self.db.command("sql", "INSERT INTO Probe SET id = ?, v = 'x'", i)
        self.db.commit()

    def tx_wal_flush(self):
        """`txWalFlush` as the opened database reports it (`SELECT settings FROM schema:database`), or None when it cannot be asked: a row without it is `not run`."""
        try:
            return int(self.bc.engine_database_settings(self.db)["arcadedb.txWalFlush"])
        except Exception:
            return None

    def query(self, sql):
        return [tuple(d.values()) for d in self.db.query("sql", sql).to_list()]

    def exec(self, sql, params=()):
        """ArcadeDB runs a command inside a transaction only: outside an explicit one, each statement is its own (autocommit)."""
        word = sql.strip().upper()
        if word == "BEGIN":
            self._tx = True
            return self.db.begin()
        if word == "COMMIT":
            self._tx = False
            return self.db.commit()
        if getattr(self, "_tx", False) or word.startswith(("CREATE", "DROP", "ALTER")):
            return self.db.command("sql", sql, *params)
        self.db.begin()
        try:
            self.db.command("sql", sql, *params)
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise

    def fetch(self, sql, params=()):
        return [tuple(d.values()) for d in self.db.query("sql", sql, *params).to_list()]

    def is_syntax_error(self, exc):
        m = str(exc).lower()
        return super().is_syntax_error(exc) or any(
            w in m
            for w in ("syntax", "parse", "encountered", "mismatched", "unexpected", "not supported", "unsupported")
        )
