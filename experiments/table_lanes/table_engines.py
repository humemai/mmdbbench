"""The engines of the table lanes (SQLite, DuckDB, PostgreSQL, and the classes in their own files), behind one small interface.

An engine is loaded once into a store directory (`load`), then every run calls `open(store, run_dir, writable)` and works on that store: a
read-only open of the file (SQLite, DuckDB), or a copy of it in the run's own directory or volume (writes, and every run of a database that
takes a lock or a data directory of its own: PostgreSQL). Settings are asked from the running engine, never assumed.

Durability (design 3.0 and 6.6): the class of every write cell is `bounded`, with the closest documented setting of each engine set explicitly, and `strict`
is the class of the check cell only. An engine that has no relaxed setting (DuckDB) runs the one setting it has and carries the flag `stricter`; an engine whose
class cannot be reached carries `class unreachable`. Both flags, the setting as read back and the engine's loss window (the words of section 6.6) go on every
write row through `durability_fields()`.
"""

import contextlib
import copy
import json
import os
from pathlib import Path
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import uuid

import table_tpch as tpch

HERE = os.path.dirname(os.path.abspath(__file__))
EXPERIMENTS = os.path.dirname(HERE)
if EXPERIMENTS not in sys.path:
    sys.path.insert(0, EXPERIMENTS)

import bounded_class as bc  # noqa: E402
import cell_budget  # noqa: E402
import client_runner  # noqa: E402
import memory_peak  # noqa: E402
import one_container  # noqa: E402
import pagecache  # noqa: E402  the page-cache drop of the store a run starts from (T6)
import hostjob  # noqa: E402
import time_limits  # noqa: E402
from hostjob import JOB_LABEL, cell_cores, memory_flags  # noqa: E402

cores_of = hostjob.cores_of  # Re-exported for the ArangoDB adapters.

# postgres:19.0 by digest (the amd64 manifest): the tag can move, the digest cannot.
PG_PIN = "postgres@sha256:3fb624f672a1cb628d0bdc0f533cffad31345421eedf16ab1f85ed1ea0d07d2e"
PG_IMAGE = os.environ.get("TABLELANES_PG_IMAGE", PG_PIN)
PG_TABLE_SHM_BYTES = 1 << 30
PG_PORT = 5432  # the server's port inside the test's own network
PG_DATA = "pgdata"  # the data directory's name in a store folder and in a run folder
MEM_LIMIT_ENV = "TABLELANES_MEM_LIMIT_MB"


def docker_memory(mem_gb, env=None):
    """The `docker run --memory` (and `--memory-swap`) of a served engine: the queue's limit for this run (the learned peak times 1.2 plus the margin, or the cap plus
    the margin in the calibration block) but never above the cell's cap `mem_gb`; without one, the cap. The user systemd scope of a run does not contain
    dockerd's containers, so this is what makes the per-run limit real for them. The engine's own memory settings (heap, buffers) still follow `mem_gb`."""
    env = os.environ if env is None else env
    lim = env.get(MEM_LIMIT_ENV)
    return f"{min(int(lim), int(mem_gb * 1024))}m" if lim else f"{mem_gb}g"


# The limit of the small helper containers that only measure a volume (`du`) or give it to another user (`chown`): they hold no database, so one fixed size does.
HELPER_MEMORY = "256m"


def copy_volume(src_vol, dst_vol, image, mem_gb, *, user=None, chown=False):
    """Copy the volume `src_vol` (mounted read only) into the new volume `dst_vol` with `cp -a` in a throwaway container of `image`, and return the CompletedProcess (the caller passes it
    to `clone_checked`). The container runs under the same memory limit as the engine of this run (`docker_memory(mem_gb)`): the copy fills the page cache of its cgroup, and
    without a limit that cache is charged to no one and pushes out the cache of the runs beside it. `user` sets `--user` (the image's own user cannot read some stores);
    `chown` also gives `/to` the owner of `/from` (through `sh`, for images whose server runs as another user)."""
    argv = ["docker", "run", *JOB_LABEL, "--rm", *memory_flags(docker_memory(mem_gb))]
    if user:
        argv += ["--user", user]
    argv += ["--label", LABEL, "--label", RUN_LABEL, "--entrypoint", "sh" if chown else "cp"]
    argv += ["-v", f"{src_vol}:/from:ro", "-v", f"{dst_vol}:/to", image]
    argv += ["-c", "cp -a /from/. /to/ && chown --reference=/from /to"] if chown else ["-a", "/from/.", "/to/"]
    return subprocess.run(argv, capture_output=True, text=True)


LABEL = "mmdb.table_lanes=1"
# Cleanup removes containers and volumes by this label (`table_driver.cleanup_run` and `sweep_ended`, `adapter_ci.remove_run_containers`), so it never names more than
# one owner: the driver gives each run its id, and a process started without one (a smoke or a step by hand) makes an id of its own. One id shared by all such processes
# let the test suite remove the loaded stores of a smoke that ran at the same time.
RUN_LABEL = "mmdb.table_lanes.run=" + (os.environ.get("TABLELANES_RUN_ID") or f"manual-{uuid.uuid4().hex[:12]}")
DB = "tpch"

CLASS_BOUNDED, CLASS_STRICT = bc.BOUNDED, bc.STRICT

# The rewrite rules each engine may use, in the order tried (PREREG section 4). A date is ISO text in SQLite.
RULES = {
    "duckdb": ["interval-precision"],
    "postgresql": ["interval-precision"],
    "sqlite": [
        "interval-precision",
        "fold-date-arith",
        "extract-substring",
        "fold-literal-arith",
        "derived-column-names",
    ],
    "humemdb": [
        "interval-precision",
        "fold-date-arith",
        "extract-substring",
        "fold-literal-arith",
        "derived-column-names",
    ],  # SQLite SQL on a SQLite file
}
RULES["humemdb_server"] = RULES["humemdb"]


def _sh(*args, check=True, **kw):
    return subprocess.run(list(args), capture_output=True, text=True, check=check, **kw)


def remove_container(*names, check=False):
    """Force-remove containers with their anonymous volumes. An engine image that declares a data directory (`VOLUME`) makes an unnamed volume at `docker run`, and
    `docker rm -f` without `-v` leaves it behind (#684). `-v` removes only a container's anonymous volumes, never a named one (a golden store, a run volume)."""
    import table_core  # here: the harness module of a run, needed only where one is supervised

    table_core.mark_server_oom(names)
    return _sh("docker", "rm", "-f", "-v", *names, check=check)


# A run ends by SIGTERM when the driver stops a filler (table_driver.Run.kill). Python's default action ends the process with no `finally`, and a SIGTERM that
# lands while `docker run -d` is in flight kills the docker client after the daemon has taken the request: the container then appears after the run's cleanup
# and nothing removes it (#370). So the run turns the signals into SystemExit, which runs the `finally` and the engine's close, and a signal that arrives during
# `docker run -d` waits until the call has returned and the container's name is recorded.
_TERM = {"depth": 0, "pending": None}


def _raise_term(signum, frame):
    if _TERM["depth"]:
        _TERM["pending"] = signum
        return
    raise SystemExit(128 + signum)


def install_term_handlers():
    for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(sig, _raise_term)


@contextlib.contextmanager
def term_deferred():
    """A termination signal that arrives inside this block is raised as SystemExit when the block ends."""
    _TERM["depth"] += 1
    try:
        yield
    finally:
        _TERM["depth"] -= 1
        if not _TERM["depth"] and _TERM["pending"] is not None:
            sig, _TERM["pending"] = _TERM["pending"], None
            raise SystemExit(128 + sig)


class Engine:
    name = ""
    klass = "in-process"
    ph = "?"
    has_txn = True
    schema = tpch  # the data set `load` reads: `table_tpcc.SCHEMA` for the TPC-C store
    TPCC = False  # True: the class runs the TPC-C transactions (table_tpcc.py)
    TXN_CHECK = False  # True: the adapter job also runs `table_cli.py txncheck` (a failure inside a read_modify_write leaves no partial write, #547)

    # Durability (design 3.0 and 6.6). DESIGN_ROW is the key of the engine's row in `bounded_class.ROWS`, which holds the words of 6.6 (the setting, the loss window,
    # the flag) and the rules of the class; None for an engine class that declares nothing (a stub, or the engine of a lane whose kit declares its own), which
    # puts no durability fields on its rows. CLASS_SETTINGS is what this kit reads back from the running engine at each class, {setting: value}, and checks.
    DESIGN_ROW = None
    CLASS_SETTINGS = {CLASS_BOUNDED: {}, CLASS_STRICT: {}}

    clone_oom_killed = False

    def clone_checked(self, r):
        """After a volume clone helper `r`: raise if it failed; else drop the run volume from the page cache before the server starts on it (T6).
        The clone leaves the whole copy in the cache; the server that starts next is the restart, and nothing holds the files yet."""
        if r.returncode:
            self.clone_failed(r)
        pagecache.DROPS.evict_volume("run volume", self.run_vol)

    def clone_failed(self, r):
        """Raise for a failed volume clone helper `r` (a CompletedProcess). Exit 137 is the kernel's out-of-memory kill at the helper's `--memory`: it is recorded so
        `run_stats` reports `server_oom_killed` and the calibration reads it as a breach of the cap (#678)."""
        self.clone_oom_killed = r.returncode == 137
        if getattr(
            self, "run_vol", None
        ):  # the helper's volume was made just before it ran; a direct command (`qualify`) has no run-ID cleanup to take it (#683)
            _sh("docker", "volume", "rm", "-f", self.run_vol, check=False)
        raise RuntimeError("clone failed: " + r.stderr.strip()[:300])

    def __init__(self, cpus="0-5", mem_gb=6, durability=bc.DEFAULT_CLASS):
        self.cpus, self.mem_gb, self.durability = cpus, mem_gb, bc.check_class(durability)
        self.cx = None
        self.extra = {}

    @classmethod
    def declares_durability(cls):
        return cls.DESIGN_ROW is not None

    @classmethod
    def has_check_cell(cls):
        """The check cell runs an engine a second time at `strict`. An engine that is stricter than the class, or whose class cannot be reached, has only the one
        cell (the Flag column of 6.6), and an engine class that is a stub has no cell to check."""
        return cls.declares_durability() and not getattr(cls, "STUB", False) and bc.has_check_cell(cls.DESIGN_ROW)

    def durability_flag(self):
        """`stricter`, `class unreachable` or None, from the Flag column of 6.6."""
        return bc.flag_of(self.DESIGN_ROW)

    def durability_fields(self):
        """The fields every write row carries about durability (design 3.0): the class, the setting asked and the setting READ BACK from the running engine, the
        loss window of 6.6 and whether it is within 1 s, the engine's row of 6.6 and the flag. Call it after `open`: the read-back is the engine's answer."""
        got = self.settings()
        readback = {k: got.get(k) for k in self.CLASS_SETTINGS[self.durability]}
        out = bc.row_fields(self.DESIGN_ROW, self.durability, readback)
        out.update({"durability_class": self.durability, "durability_flag": self.durability_flag()})
        return out

    # a short untimed pass of single-statement commits, for the count of durability calls (design 3.0); in-process engines only
    def probe_open(self, run_dir):
        raise NotImplementedError(
            f"{self.name} is a served engine: its calls are counted on the server side by the durability audit (docs/durability-audit.md), not under this tracer"
        )

    def probe_commit(self, i):
        raise NotImplementedError

    def forms(self):
        return tpch.chain(RULES[self.name])

    # interface -------------------------------------------------------
    def load(self, data_dir, store):
        raise NotImplementedError

    def open(self, store, run_dir, writable):
        raise NotImplementedError

    keep_store = False  # True: `close` leaves the run's copy of the store (a served engine's volume), for another process to `reopen`

    def reopen(self, run_dir, run_vol):
        """Open the copy an earlier `open(store, run_dir, ...)` left, as it is (the TPC-C check)."""
        raise NotImplementedError

    def close(self):
        pass

    def version(self):
        raise NotImplementedError

    def settings(self):
        return {}

    def expected_settings(self):
        return dict(self.CLASS_SETTINGS[self.durability])

    def settings_ok(self):
        got, want = self.settings(), self.expected_settings()
        bad = {k: (got.get(k), v) for k, v in want.items() if str(got.get(k)) != str(v)}
        return (not bad), bad

    def query(self, sql):
        raise NotImplementedError

    def script(self, stmts):
        """Run the statements in order and return the rows of the select (Q15 creates a view, selects from it and drops it)."""
        rows = None
        for s in stmts:
            if s.lstrip().lower().startswith(("select", "with")):
                rows = self.query(s)
            else:
                self.exec(s)
        return rows

    def exec(self, sql, params=()):
        raise NotImplementedError

    def fetch(self, sql, params=()):
        raise NotImplementedError

    def many(self, sql, rows):
        for r in rows:
            self.exec(sql, r)

    def key_value(self, v):
        """A key read inside a transaction, as the next statement of the cell takes it (a class that defers the read to the server overrides this)."""
        return int(v)

    def begin(self):
        self.exec("BEGIN")

    def commit(self):
        self.exec("COMMIT")

    def rollback(self):
        """Undo the open transaction. Called only on an engine with `has_txn` (a failure inside `begin` .. `commit` of a cell, `table_cells.transaction`)."""
        self.exec("ROLLBACK")

    def insert_sql(self, table):
        cols = [c for c, _ in tpch.TABLES[table]]
        return f"INSERT INTO {table} VALUES ({', '.join([self.ph] * len(cols))})"

    def is_syntax_error(self, exc):
        return False

    STORED_TYPES = (
        None  # how this class stores money and dates, on every row of the table cells (humemai/mmdbbench#1001)
    )
    VALUES = (
        tpch.PLAIN
    )  # what this class binds for a column of each kind; `tpch.EXACT` where the database has exact types (#1001)

    def adapt_row(self, table, row):
        """Text values from an update file to the values the engine's column types take."""
        out = []
        for (c, k), v in zip(tpch.TABLES[table], row):
            out.append(self.VALUES[k](v))
        return tuple(out)

    def run_stats(self):
        return {}

    def ddl_type(self, kind):
        raise NotImplementedError

    # ---- the 8-client cells (table_clients.py, mmdbbench#898) --------------------------------------------------------
    def client_mode(self, writes):
        return "processes"

    def client_state(self):
        return client_runner.picklable_state(self)

    def client_connect(self, writes):
        """In a client process: connect to the database the open engine holds, without starting or copying anything."""
        raise NotImplementedError(f"{self.name} has no client connection")

    def client_thread_copy(self):
        """In the threads mode: this engine with its own transaction state (the handle of the database is shared)."""
        return copy.copy(self)

    def client_close(self):
        self.close()

    def is_conflict(self, exc):
        """The engine refused a write because another client was writing: the operation is sent again."""
        return False


# ---------------------------------------------------------------- SQLite


class SQLiteEngine(Engine):
    name = "sqlite"
    TPCC = True
    FILE = "tpch.sqlite"  # a lane family with another data set names its own file
    TYPES = {"int": "INTEGER", "dec": "REAL", "text": "TEXT", "date": "TEXT", "rate": "REAL", "stamp": "TEXT"}
    # https://www.sqlite.org/datatype3.html
    STORED_TYPES = (
        "money and rates `REAL`, dates and time stamps `TEXT`: SQLite has no exact decimal type and no date type"
    )
    DESIGN_ROW = "sqlite"
    LOAD_BATCH = 50000  # rows per batch and per transaction of the load; HumemDB's `BATCH` is the same number (table_engine_humemdb.py)
    CLASS_SETTINGS = {
        CLASS_BOUNDED: {"journal_mode": "WAL", "synchronous": "NORMAL"},
        CLASS_STRICT: {"journal_mode": "WAL", "synchronous": "FULL"},
    }

    def load(self, data_dir, store):
        import sqlean as sqlite3  # the pinned SQLite, sqlite_pin.py

        os.makedirs(store, exist_ok=True)
        path = os.path.join(store, self.FILE)
        for suffix in ("", "-wal", "-shm"):
            if os.path.exists(path + suffix):
                os.remove(path + suffix)
        cx = sqlite3.connect(path, isolation_level=None, timeout=time_limits.QUERY_LIMIT_S)
        cx.execute("PRAGMA journal_mode=WAL")
        # The same `synchronous`, batch size and transaction size as the HumemDB load (table_engine_humemdb.py), so the SQLite row shows what HumemDB adds and not a setting
        # (humemai/mmdbbench#880): the class's own `synchronous` (NORMAL at `bounded`), a batch of `LOAD_BATCH` rows, one transaction per batch.
        cx.execute(f"PRAGMA synchronous={self.CLASS_SETTINGS[self.durability]['synchronous']}")
        t0 = time.time()
        memory_peak.stage("data")
        counts = {}
        for t in self.schema.LOAD_ORDER:
            cols = self.schema.TABLES[t]
            cx.execute(f"CREATE TABLE {t} ({', '.join(f'{c} {self.TYPES[k]}' for c, k in cols)})")
            sql = f"INSERT INTO {t} VALUES ({', '.join('?' * len(cols))})"
            batch, n = [], 0

            def flush(rows):
                cx.execute("BEGIN")
                cx.executemany(sql, rows)
                cx.execute("COMMIT")

            for row in self.schema.read_table(os.path.join(data_dir, f"{t}.tbl"), t, as_decimal=False):
                batch.append(row)
                n += 1
                if len(batch) >= self.LOAD_BATCH:
                    flush(batch)
                    batch = []
            if batch:
                flush(batch)
            counts[t] = n
        memory_peak.stage("index")
        for t, cols, uniq in self.schema.INDEXES:
            cx.execute(
                f"CREATE {'UNIQUE ' if uniq else ''}INDEX {tpch.index_name(t, cols, uniq)} ON {t} ({', '.join(cols)})"
            )
        memory_peak.stage("finish")
        cx.execute("ANALYZE")
        cx.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        cx.close()
        return {
            "build_s": time.time() - t0,
            "rows": counts,
            "store_apparent_bytes": os.path.getsize(path),
            "ingest_path": f"batched `executemany` INSERT of {self.LOAD_BATCH} rows, one transaction per batch (SQLite has no bulk-load tool), `synchronous={self.CLASS_SETTINGS[self.durability]['synchronous']}` (class `{self.durability}`), as the HumemDB load",
        }

    def open(self, store, run_dir, writable):
        import sqlean as sqlite3  # the pinned SQLite, sqlite_pin.py

        src = os.path.join(store, self.FILE)
        if writable:
            os.makedirs(run_dir, exist_ok=True)
            dst = os.path.join(run_dir, self.FILE)
            pagecache.copyfile(src, dst)
            self.cx = sqlite3.connect(dst, isolation_level=None, timeout=time_limits.QUERY_LIMIT_S)
            self.cx.execute("PRAGMA journal_mode=WAL")
        else:
            os.makedirs(run_dir, exist_ok=True)  # every cell has its own copy, read-only ones too (T6)
            dst = os.path.join(run_dir, self.FILE)
            pagecache.copyfile(src, dst)
            self.cx = sqlite3.connect(
                Path(dst).absolute().as_uri() + "?mode=ro",
                uri=True,
                isolation_level=None,
                timeout=time_limits.QUERY_LIMIT_S,
            )
        self.cx.execute(f"PRAGMA synchronous={self.CLASS_SETTINGS[self.durability]['synchronous']}")
        self.sqlite3 = sqlite3
        self.path = dst

    def reopen(self, run_dir, run_vol):
        import sqlean as sqlite3  # the pinned SQLite, sqlite_pin.py

        self.sqlite3, self.path = sqlite3, os.path.join(run_dir, self.FILE)
        self.cx = sqlite3.connect(self.path, isolation_level=None, timeout=time_limits.QUERY_LIMIT_S)

    CLIENT_STATE = ("path",)
    BUSY_TIMEOUT_S = (
        time_limits.QUERY_LIMIT_S
    )  # how long a client waits for another writer's lock before SQLite says `database is locked`
    _begin = "BEGIN"

    def client_connect(self, writes):
        import sqlean as sqlite3  # the pinned SQLite, sqlite_pin.py

        self.sqlite3 = sqlite3
        uri = Path(self.path).absolute().as_uri() + ("" if writes else "?mode=ro")
        self.cx = sqlite3.connect(uri, uri=True, isolation_level=None, timeout=self.BUSY_TIMEOUT_S)
        self.cx.execute(f"PRAGMA synchronous={self.CLASS_SETTINGS[self.durability]['synchronous']}")
        # a deferred transaction that reads and then writes gets SQLITE_BUSY at once, without waiting: several writers take the write lock at BEGIN
        # (https://www.sqlite.org/lang_transaction.html)
        self._begin = "BEGIN IMMEDIATE"

    def begin(self):
        self.exec(self._begin)

    def is_conflict(self, exc):
        return "locked" in str(exc) or "busy" in str(exc).lower()

    def probe_open(self, run_dir):
        import sqlean as sqlite3  # the pinned SQLite, sqlite_pin.py

        os.makedirs(run_dir, exist_ok=True)
        self.sqlite3 = sqlite3
        self.cx = sqlite3.connect(
            os.path.join(run_dir, "probe.sqlite"), isolation_level=None, timeout=time_limits.QUERY_LIMIT_S
        )
        self.cx.execute("PRAGMA journal_mode=WAL")
        self.cx.execute(f"PRAGMA synchronous={self.CLASS_SETTINGS[self.durability]['synchronous']}")
        self.cx.execute("CREATE TABLE probe (id INTEGER PRIMARY KEY, v TEXT)")

    def probe_commit(self, i):
        self.cx.execute("INSERT INTO probe VALUES (?, 'x')", (i,))

    def close(self):
        if self.cx:
            self.cx.close()
            self.cx = None

    def version(self):
        return f"sqlite {self.sqlite3.sqlite_version}"

    def settings(self):
        c = self.cx
        return {
            "synchronous": {0: "OFF", 1: "NORMAL", 2: "FULL", 3: "EXTRA"}[
                c.execute("PRAGMA synchronous").fetchone()[0]
            ],
            "journal_mode": c.execute("PRAGMA journal_mode").fetchone()[0].upper(),
            "cache_size": c.execute("PRAGMA cache_size").fetchone()[0],
        }

    def expected_settings(self):
        # `journal_mode` is read back onto the row, and the open of a write run sets WAL explicitly; the check is on the class's own setting, as it was
        return {"synchronous": self.CLASS_SETTINGS[self.durability]["synchronous"]}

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
        return isinstance(exc, self.sqlite3.OperationalError) and (
            "syntax error" in m or "no such function" in m or "near" in m
        )


# ---------------------------------------------------------------- DuckDB


class DuckDBEngine(Engine):
    name = "duckdb"
    TPCC = True
    FILE = "tpch.duckdb"
    STORED_TYPES = "money `DECIMAL(15,2)` (TPC-C rates `DECIMAL(6,4)`), dates `DATE`, time stamps `TIMESTAMP`"
    VALUES = {**tpch.EXACT, "date": str}  # money `Decimal`; the driver casts an update file's ISO date
    TYPES = {
        "int": "INTEGER",
        "dec": "DECIMAL(15,2)",
        "text": "VARCHAR",
        "date": "DATE",
        "rate": "DECIMAL(6,4)",
        "stamp": "TIMESTAMP",
    }
    DESIGN_ROW = "duckdb"

    def load(self, data_dir, store):
        import duckdb

        os.makedirs(store, exist_ok=True)
        path = os.path.join(store, self.FILE)
        for suffix in ("", ".wal"):
            if os.path.exists(path + suffix):
                os.remove(path + suffix)
        cx = duckdb.connect(path, config=self.duckdb_config())
        t0 = time.time()
        memory_peak.stage("data")
        counts = {}
        for t in self.schema.LOAD_ORDER:
            cols = self.schema.TABLES[t]
            cx.execute(f"CREATE TABLE {t} ({', '.join(f'{c} {self.TYPES[k]}' for c, k in cols)})")
            spec = ", ".join(f"'{c}': '{self.TYPES[k]}'" for c, k in cols)
            if self.schema is tpch:
                spec += ", 'dummy': 'VARCHAR'"  # dbgen ends every line with a delimiter
            cx.execute(
                f"INSERT INTO {t} SELECT {', '.join(c for c, _ in cols)} FROM read_csv('{os.path.join(data_dir, t + '.tbl')}', "
                f"delim='|', header=false, columns={{{spec}}})"
            )
            counts[t] = memory_peak.aside("check", lambda: cx.execute(f"SELECT count(*) FROM {t}").fetchone())[0]
        memory_peak.stage("index")
        for t, cols, uniq in self.schema.INDEXES:
            cx.execute(
                f"CREATE {'UNIQUE ' if uniq else ''}INDEX {tpch.index_name(t, cols, uniq)} ON {t} ({', '.join(cols)})"
            )
        memory_peak.stage("finish")
        cx.execute("CHECKPOINT")
        cx.close()
        return {
            "build_s": time.time() - t0,
            "rows": counts,
            "store_apparent_bytes": os.path.getsize(path),
            "ingest_path": "`INSERT ... SELECT FROM read_csv` (DuckDB's CSV bulk path)",
        }

    def open(self, store, run_dir, writable):
        import duckdb

        self.duckdb = duckdb
        src = os.path.join(store, self.FILE)
        if writable:
            os.makedirs(run_dir, exist_ok=True)
            dst = os.path.join(run_dir, self.FILE)
            pagecache.copyfile(src, dst)
            self.cx = duckdb.connect(dst, config=self.duckdb_config())
        else:
            os.makedirs(run_dir, exist_ok=True)  # every cell has its own copy, read-only ones too (T6)
            dst = os.path.join(run_dir, self.FILE)
            pagecache.copyfile(src, dst)
            self.cx = duckdb.connect(dst, read_only=True, config=self.duckdb_config())
        self.path = dst

    def reopen(self, run_dir, run_vol):
        import duckdb

        self.duckdb, self.path = duckdb, os.path.join(run_dir, self.FILE)
        self.cx = duckdb.connect(self.path, config=self.duckdb_config())

    def client_mode(self, writes):
        return "threads" if writes else "processes"  # one process writes; several may read a read-only file

    def client_connect(self, writes):
        import duckdb

        self.duckdb = duckdb
        config = self.duckdb_config()
        config["memory_limit"] = (
            f"{int(self.mem_gb * 1024 * 0.8 / self.client_count)}MiB"  # the budget, shared by the clients
        )
        self.cx = duckdb.connect(self.path, read_only=True, config=config)

    def client_thread_copy(self):
        e = copy.copy(self)
        e.cx = self.cx.cursor()  # DuckDB: a cursor per thread
        return e

    def is_conflict(self, exc):
        return type(exc).__name__ == "TransactionException" and "conflict" in str(exc).lower()

    def close(self):
        if self.cx:
            self.cx.close()
            self.cx = None

    def probe_open(self, run_dir):
        import duckdb

        self.duckdb = duckdb
        os.makedirs(run_dir, exist_ok=True)
        self.cx = duckdb.connect(os.path.join(run_dir, "probe.duckdb"))
        self.cx.execute("CREATE TABLE probe (id INTEGER, v VARCHAR)")

    def probe_commit(self, i):
        self.cx.execute("INSERT INTO probe VALUES (?, 'x')", [i])

    def duckdb_config(self):
        """The connect config of every DuckDB cell: the memory limit of the cell's budget and `threads` = the cores of the cell (FAIRNESS F6).
        DuckDB sizes its worker pool from the host's cores, not from the cpuset, so a cell pinned to 2 cores of a 20-core host would start 20."""
        return {"memory_limit": self.duckdb_memory_limit(), "threads": cell_cores()}

    def duckdb_memory_limit(self):
        # the vendor's default proportion (80 percent of the memory it may use) of this cell's budget, not of the host
        return f"{int(self.mem_gb * 1024 * 0.8)}MiB"

    def version(self):
        return f"duckdb {self.duckdb.__version__}"

    def settings(self):
        return {
            "threads": self.cx.execute("SELECT current_setting('threads')").fetchone()[0],
            "memory_limit": self.cx.execute("SELECT current_setting('memory_limit')").fetchone()[0],
            "fsync": "at commit",
        }

    def query(self, sql):
        return self.cx.execute(sql).fetchall()

    def exec(self, sql, params=()):
        self.cx.execute(sql, list(params))

    def fetch(self, sql, params=()):
        return self.cx.execute(sql, list(params)).fetchall()

    def is_syntax_error(self, exc):
        n = type(exc).__name__
        return n in ("ParserException", "BinderException", "CatalogException") or "syntax error" in str(exc).lower()


# ---------------------------------------------------------------- PostgreSQL (container)


def _same_image(recorded, expected):
    """Two references name the same image when they carry the same immutable digest, whatever registry prefix or repository spelling they use
    (`postgres@sha256:D` and `docker.io/library/postgres@sha256:D`); a reference without a digest is compared as a whole string."""
    import re

    digests = [re.search(r"@(sha256:[0-9a-f]{64})$", ref) for ref in (recorded, expected)]
    if all(digests):
        return digests[0].group(1) == digests[1].group(1)
    return recorded == expected


def check_store_image(store, expected):
    """Refuse a golden store that was loaded on another image than the pin (humemai/mmdbbench#636).

    A volume loaded by PostgreSQL 18 cannot be started by 19 (the data directory is per major), and a store that records no image cannot be told apart. The check runs
    before the store is cloned, and says to reload: the store is a cache of a load, never converted."""

    with open(os.path.join(store, "store.json")) as fh:
        meta = json.load(fh)
    recorded = meta.get("image")
    if not recorded or not _same_image(recorded, expected):
        raise RuntimeError(
            f"the store {store} was loaded on {recorded or 'an image it does not record'}, the pin is {expected}: "
            "reload the store (a data directory is not opened by another image)"
        )
    return meta


def pg_memory_mb(mem_gb):
    """The vendor's recommended proportions of a cell's memory budget: shared_buffers 25 percent, effective_cache_size 75 percent (MB each)."""
    return int(mem_gb * 1024 * 0.25), int(mem_gb * 1024 * 0.75)


def pg_size(mb):
    return f"{mb // 1024}GB" if mb % 1024 == 0 else f"{mb}MB"


def pg_memory_flags(mem_gb):
    """The server flags that give a PostgreSQL-based server its memory from the cell's budget. One rule for every PostgreSQL-based class of every lane (the table engine, the lifecycle lane's container, ...)."""
    sb, ec = pg_memory_mb(mem_gb)
    return ("-c", f"shared_buffers={pg_size(sb)}", "-c", f"effective_cache_size={pg_size(ec)}")


def sql_text(value):
    """`value` as an SQL string literal (`standard_conforming_strings`, on by default)."""
    return "'" + value.replace("'", "''") + "'"


class VolumeStore:
    """For a PostgreSQL-based class whose server still runs in a container of its own (`_start` runs `docker run` and sets `cname`): its data is in Docker volumes."""

    server_in_scope = False
    NO_DROP_HELPER = False  # a volume's cache is dropped from the helper container

    def _start(self, volume, data_dir=None, flags=()):
        if data_dir:
            raise ValueError("a server in a container of its own has no input mount: load through the client")
        cname = f"tl-pg-{uuid.uuid4().hex[:10]}"
        args = [
            "docker",
            "run",
            *JOB_LABEL,
            "-d",
            "--name",
            cname,
            "--label",
            LABEL,
            "--label",
            RUN_LABEL,
            *hostjob.container_cpu_flags(self.cpus),
            *memory_flags(docker_memory(self.mem_gb)),
            "--shm-size",
            str(PG_TABLE_SHM_BYTES),
            "-e",
            "POSTGRES_PASSWORD=bench",
            "-v",
            f"{volume}:/var/lib/postgresql",
            "-p",
            "127.0.0.1::5432",
        ]
        args += [PG_IMAGE, "postgres", *self.memory_flags(), *flags]
        # the name is recorded before the container exists, so close() removes it however `docker run -d` ends
        self.cname = cname
        with term_deferred():
            r = subprocess.run(args, capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError("docker run failed: " + r.stderr.strip()[:300])
        port = _sh("docker", "port", cname, "5432/tcp").stdout.split(":")[-1].strip()
        import psycopg

        self.psycopg = psycopg
        deadline = time.time() + 600
        while True:
            try:
                cx = psycopg.connect(
                    host="127.0.0.1",
                    port=int(port),
                    user="postgres",
                    password="bench",
                    dbname="postgres",
                    autocommit=True,
                    connect_timeout=3,
                )
                break
            except Exception:
                if time.time() > deadline:
                    raise RuntimeError(
                        "postgres did not start: "
                        + _sh("docker", "logs", "--tail", "5", cname, check=False).stderr[-300:]
                    )
                time.sleep(0.5)
        self.port = int(port)
        return cx

    def new_golden(self, store, prefix):
        return self._new_volume(prefix)

    def new_run(self, run_dir, prefix):
        return self._new_volume(prefix)

    @staticmethod
    def _new_volume(prefix):
        vol = f"{prefix}_{uuid.uuid4().hex[:10]}"
        _sh("docker", "volume", "create", "--label", RUN_LABEL, vol)
        return vol

    def save_store(self, store, golden, image, name="store.json"):
        with open(os.path.join(store, name), "w") as fh:
            json.dump({"volume": golden, "image": image}, fh)

    def golden_info(self, golden):
        return {"volume": golden}

    def clone_store(self, store, run_dir):
        image = getattr(self, "IMAGE", None) or PG_IMAGE
        golden = check_store_image(store, image)["volume"]
        self.run_vol = self._new_volume("tl_pg_run")
        r = copy_volume(golden, self.run_vol, image, self.mem_gb)
        self.clone_checked(r)
        return self.run_vol

    def stop_server(self):
        if getattr(self, "cname", None):
            _sh("docker", "stop", "-t", "120", self.cname)
            remove_container(self.cname, check=True)
            self.cname = None

    def close_server(self):
        if getattr(self, "cname", None):
            if self.keep_store:  # a clean stop: a killed server loses the commits it has not flushed
                _sh("docker", "stop", "-t", "600", self.cname, check=False)
            remove_container(self.cname, check=False)
        if getattr(self, "run_vol", None) and not self.keep_store:
            _sh("docker", "volume", "rm", "-f", self.run_vol, check=False)


class ChildServer:
    """A served database whose server is a child of the driver, inside the test's one container (`one_container`, #1112): one budget, no container of its own.
    Its data is a directory of the store folder (or of the run folder), not a Docker volume. A class starts its server as `self.server` and lists this base
    before `Engine`. A class whose server still runs in a container of its own overrides all of it with `VolumeStore`."""

    server_in_scope = True
    NO_DROP_HELPER = True  # its data is a directory, which this process drops itself (`pagecache.helper_problem`)
    server = server_member = None
    DATA_DIR = PG_DATA  # the name, or the prefix of the name, of the data directory
    STOP_SIGNAL = signal.SIGTERM
    SHM_PREFIX = None  # of the server's files in /dev/shm

    def kill_server(self):
        """The crash of a test: SIGKILL of the server and its processes, and nothing of a clean stop (`one_container.kill_tree`). The next start is on the same
        data directory, with new shared memory. Returns the `time.time()` of the kill."""
        server, self.server = self.server, None
        pids, killed_at = one_container.kill_tree(server)
        one_container.remove_shared_memory(set(pids), self.SHM_PREFIX)
        return killed_at

    def store_image(self):
        return getattr(self, "IMAGE", None) or PG_IMAGE

    def new_golden(self, store, prefix):
        """The empty data directory (or volume) a load fills. A new one each time: the earlier store stands until `save_store` names this one."""
        os.makedirs(store, exist_ok=True)
        return tempfile.mkdtemp(prefix=self.DATA_DIR + "-", dir=os.path.abspath(store))

    def new_run(self, run_dir, prefix):
        path = self._run_path(run_dir)
        os.makedirs(path, mode=0o700)
        return path

    def _run_path(self, run_dir):
        """The data directory of one run. What an earlier start in the same folder left (it was ended at a cap) goes: its server went with it."""
        path = os.path.join(os.path.abspath(run_dir), self.DATA_DIR)
        if os.path.exists(path):
            shutil.rmtree(path)
        return path

    def save_store(self, store, golden, image, name="store.json"):
        """Name the loaded data directory in the store's mark, in one step, then remove the directories of earlier and failed loads."""
        kept = os.path.basename(golden)
        mark = os.path.join(store, name)
        with open(mark + ".tmp", "w") as fh:
            json.dump({"data": kept, "image": image}, fh)
        os.replace(mark + ".tmp", mark)
        if os.path.exists(os.path.join(store, "volume.txt")):  # the mark of a store that was a Docker volume
            os.remove(os.path.join(store, "volume.txt"))
        for entry in os.listdir(store):
            if entry.startswith(self.DATA_DIR + "-") and entry != kept:
                shutil.rmtree(os.path.join(store, entry))

    def golden_info(self, golden):
        return {}  # the data is in the store folder, so its bytes are counted there

    def clone_store(self, store, run_dir):
        """A copy of the loaded data directory for one run, out of the page cache before the server starts on it (T6)."""
        meta = check_store_image(store, self.store_image())
        if "data" not in meta:
            raise RuntimeError(f"the store {store} is a Docker volume of an earlier harness: reload the store")
        run = self.run_vol = self._run_path(run_dir)  # named before the copy: a failed one is still removed
        pagecache.copytree(os.path.join(store, meta["data"]), run)
        return run

    def stop_server(self):
        """A clean stop (`STOP_SIGNAL`): a killed server loses what it has not flushed."""
        server, self.server = self.server, None
        if server and not one_container.stop_server(server, self.STOP_SIGNAL):
            raise RuntimeError(f"{self.name} did not stop: it was killed")

    def close_server(self):
        try:
            self.stop_server()
        finally:
            if getattr(self, "run_vol", None) and not self.keep_store:
                shutil.rmtree(self.run_vol, ignore_errors=True)


class PostgresEngine(ChildServer, Engine):
    name = "postgresql"
    TPCC = True
    DBNAME = DB
    klass = "served"
    ph = "%s"
    STOP_SIGNAL = signal.SIGINT  # PostgreSQL's fast shutdown
    SHM_PREFIX = "PostgreSQL."
    STORED_TYPES = "money `DECIMAL(15,2)` (TPC-C rates `DECIMAL(6,4)`), dates `DATE`, time stamps `TIMESTAMP`"
    VALUES = {**tpch.EXACT, "date": str}  # money `Decimal`; the driver casts an update file's ISO date
    TYPES = {
        "int": "INTEGER",
        "dec": "DECIMAL(15,2)",
        "text": "VARCHAR",
        "date": "DATE",
        "rate": "DECIMAL(6,4)",
        "stamp": "TIMESTAMP",
    }
    # `fsync` stays on at both classes; `bounded` turns the wait at commit off and leaves the 200 ms writer delay, which makes the window 3 x 200 ms
    DESIGN_ROW = "postgresql"
    CLASS_SETTINGS = {
        CLASS_BOUNDED: {"synchronous_commit": "off", "fsync": "on", "wal_writer_delay": "200ms"},
        CLASS_STRICT: {"synchronous_commit": "on", "fsync": "on"},
    }

    def memory_mb(self):
        return pg_memory_mb(self.mem_gb)

    @staticmethod
    def _pg_size(mb):
        return pg_size(mb)

    def memory_flags(self):
        return pg_memory_flags(self.mem_gb)

    def server_env(self):
        """What the image's entry point is told beyond the container's own environment."""
        return {}

    def _launch(self, data, data_dir=None, flags=()):
        """Start `postgres` on the data directory `data` as a child of this process, without waiting for it. The image's own entry point initializes an empty
        directory first. `data_dir` is where the input files are: the server reads them at that path."""
        if not one_container.inside():
            raise RuntimeError(
                "a PostgreSQL server of this lane starts inside the test's one container (`one_container`)"
            )
        argv = ["docker-entrypoint.sh", "postgres", "-c", "listen_addresses=127.0.0.1", *self.memory_flags(), *flags]
        self.server_log = os.path.join(
            tempfile.gettempdir(), "postgres.log"
        )  # the container's own /tmp, outside the store
        with open(self.server_log, "ab") as log:
            self.server = subprocess.Popen(
                argv,
                env=dict(os.environ, **self.server_env(), PGDATA=data, POSTGRES_PASSWORD="bench"),
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=log,
            )

    _running = None  # the engine of this process whose server holds the port
    _suspended = None  # the engine whose server this one stopped, to start again at its close

    def _take_port(self):
        """Every server here listens on the one port. A query check opens a writable copy while its loaded store is open (each had a container of its own before
        #1112): the earlier server is stopped cleanly, and `_give_back` starts it again."""
        other = PostgresEngine._running
        if other is not None and other is not self and other.server is not None:
            other.cx.close()
            other.stop_server()
            self._suspended = other
        PostgresEngine._running = self

    def _give_back(self):
        other, self._suspended = self._suspended, None
        if PostgresEngine._running is self:
            PostgresEngine._running = None
        if other is not None and other.cx is not None:  # not closed in the meantime
            other._serve()

    def close_server(self):
        try:
            super().close_server()
        finally:
            self._give_back()

    def _start(self, data, data_dir=None, flags=()):
        """`_launch`, then wait until the server accepts a connection, and return one to its `postgres` database."""
        self._take_port()
        self._launch(data, data_dir, flags)
        import psycopg

        self.psycopg = psycopg
        deadline = time.time() + 600
        while True:
            try:
                cx = psycopg.connect(
                    host="127.0.0.1",
                    port=PG_PORT,
                    user="postgres",
                    password="bench",
                    dbname="postgres",
                    autocommit=True,
                    connect_timeout=3,
                )
                break
            except Exception:
                if self.server.poll() is not None or time.time() > deadline:
                    with open(self.server_log, "rb") as fh:
                        tail = fh.read()[-300:].decode(errors="replace")
                    raise RuntimeError("postgres did not start: " + tail)
                time.sleep(0.5)
        self.port = PG_PORT
        self.server_member = cell_budget.scoped_pair(self.server.pid)["server"]
        return cx

    @staticmethod
    def finish_load(cx):
        """The end of every PostgreSQL load that the table and document lanes run, inside the load time (humemai/mmdbbench#880): `VACUUM (ANALYZE)` builds the visibility map
        (index-only scans can skip the heap) and the statistics in one pass, and leaves no freshly loaded rows for autovacuum to pick up in the middle of a timed query;
        then a checkpoint, so the stopped volume is the clean copy every run clones. `cx` is an autocommit connection (VACUUM cannot run in a transaction block).
        https://www.postgresql.org/docs/current/routine-vacuuming.html"""
        memory_peak.stage("finish")
        cx.execute("VACUUM (ANALYZE)")
        cx.execute("CHECKPOINT")

    def load(self, data_dir, store):
        os.makedirs(store, exist_ok=True)
        golden = self.new_golden(store, "tl_pg_golden")
        t0 = time.time()
        memory_peak.stage("data")
        data_dir = os.path.abspath(data_dir)  # the server reads the files: `COPY FROM` takes an absolute path only
        cx = self._start(golden, data_dir)
        cx.execute(f"CREATE DATABASE {self.DBNAME}")
        cx.close()
        import psycopg

        cx = psycopg.connect(
            host="127.0.0.1", port=self.port, user="postgres", password="bench", dbname=self.DBNAME, autocommit=True
        )
        counts = self.load_tables(cx, data_dir)
        cx.close()
        self.stop_server()
        self.save_store(store, golden, PG_IMAGE)
        return {
            "build_s": time.time() - t0,
            "rows": counts,
            **self.golden_info(golden),
            "ingest_path": f"`{'COPY ... FROM PROGRAM' if self.schema is tpch else 'COPY ... FROM'}` (PostgreSQL's documented bulk-load path), server flags as shipped for the load",
        }

    def load_tables(self, cx, data_dir="/data"):
        """Load the input files of `data_dir`, as the server sees it, into an empty database on an existing server."""
        counts = {}
        for t in self.schema.LOAD_ORDER:
            cols = self.schema.TABLES[t]
            cx.execute(f"CREATE TABLE {t} ({', '.join(f'{c} {self.TYPES[k]}' for c, k in cols)})")
            if self.schema is tpch:
                program = f"sed 's/|$//' {shlex.quote(f'{data_dir}/{t}.tbl')}"
                cx.execute(f"COPY {t} FROM PROGRAM {sql_text(program)} WITH (FORMAT text, DELIMITER '|')")
            else:  # TPC-C: no trailing delimiter, NULL is the empty field
                path = sql_text(f"{data_dir}/{t}.tbl")
                cx.execute(f"COPY {t} FROM {path} WITH (FORMAT text, DELIMITER '|', NULL '')")
            counts[t] = memory_peak.aside("check", lambda: cx.execute(f"SELECT count(*) FROM {t}").fetchone())[0]
        memory_peak.stage("index")
        for t, cols, uniq in self.schema.INDEXES:
            cx.execute(
                f"CREATE {'UNIQUE ' if uniq else ''}INDEX {tpch.index_name(t, cols, uniq)} ON {t} ({', '.join(cols)})"
            )
        memory_peak.stage("finish")
        self.finish_load(cx)
        memory_peak.stage("check")
        return counts

    def open(self, store, run_dir, writable):
        self.run_vol = self.clone_store(store, run_dir)
        self._serve()

    def reopen(self, run_dir, run_vol):
        self.run_vol = run_vol
        self._serve()

    def _serve(self):
        cx0 = self._start(
            self.run_vol,
            None,
            ("-c", f"synchronous_commit={self.CLASS_SETTINGS[self.durability]['synchronous_commit']}"),
        )
        cx0.close()
        self.cx = self.psycopg.connect(
            host="127.0.0.1", port=self.port, user="postgres", password="bench", dbname=self.DBNAME, autocommit=True
        )

    def client_connect(self, writes):
        import psycopg

        self.psycopg = psycopg
        self.cx = psycopg.connect(
            host="127.0.0.1", port=self.port, user="postgres", password="bench", dbname=self.DBNAME, autocommit=True
        )

    def client_close(self):
        self.cx.close()  # only the connection: the server and its volume are the cell's

    def is_conflict(self, exc):
        e = self.psycopg.errors
        return isinstance(exc, (e.SerializationFailure, e.DeadlockDetected))

    def run_stats(self):
        """Peak memory, CPU time and bytes moved of the server container, from its cgroup (best effort). A server inside the test's one container has no figures
        of its own: the run's are the whole test's. Only a kernel out-of-memory kill in that container is reported."""
        if getattr(self, "server_in_scope", False):
            kills = memory_peak.oom_kill_count()
            return {"server_oom_killed": kills > 0} if kills is not None else {}
        out = {}
        try:
            cid = _sh("docker", "inspect", "-f", "{{.Id}}", self.cname).stdout.strip()
            # the kernel's out-of-memory kill of the server at its `--memory` limit; read here, before `close()` removes the container (#676)
            out["server_oom_killed"] = (
                _sh("docker", "inspect", "-f", "{{.State.OOMKilled}}", self.cname, check=False).stdout.strip() == "true"
            )
            for base in (f"/sys/fs/cgroup/system.slice/docker-{cid}.scope", f"/sys/fs/cgroup/docker/{cid}"):
                if os.path.isdir(base):
                    out["server_mem_peak_mib"] = memory_peak.container_peak_mib(cid)
                    swap = memory_peak.container_swap_max(cid)
                    if swap is not None:
                        out["server_swap_max_bytes"] = swap
                    out.update(memory_peak.split_fields("server_end", memory_peak.container_split_mib(cid)))
                    for ln in open(base + "/cpu.stat"):
                        if ln.startswith("usage_usec"):
                            out["server_cpu_s"] = int(ln.split()[1]) / 1e6
                    rb = wb = 0
                    for ln in open(base + "/io.stat"):
                        for kv in ln.split()[1:]:
                            k, _, v = kv.partition("=")
                            rb += int(v) if k == "rbytes" else 0
                            wb += int(v) if k == "wbytes" else 0
                    out["server_io_read_mib"], out["server_io_write_mib"] = rb / 1048576, wb / 1048576
                    break
        except Exception as e:  # a missing cgroup file only costs a covariate
            out["server_stats_error"] = str(e)[:120]
        if self.clone_oom_killed:  # the clone helper was killed at the cap, before any server ran
            out["server_oom_killed"] = True
        return out

    def close(self):
        try:
            if self.cx:
                self.cx.close()
        finally:
            self.cx = None
            self.close_server()

    def version(self):
        return (
            "postgresql "
            + self.cx.execute("SHOW server_version").fetchone()[0]
            + " image "
            + PG_IMAGE.split("@")[-1][:19]
        )

    def settings(self):
        keys = [
            "synchronous_commit",
            "fsync",
            "wal_writer_delay",
            "shared_buffers",
            "work_mem",
            "max_parallel_workers_per_gather",
            "effective_cache_size",
        ]
        return {k: self.cx.execute(f"SHOW {k}").fetchone()[0] for k in keys}

    def expected_settings(self):
        sb, ec = self.memory_mb()
        return {
            **self.CLASS_SETTINGS[self.durability],
            "shared_buffers": self._pg_size(sb),
            "effective_cache_size": self._pg_size(ec),
        }

    def query(self, sql):
        return self.cx.execute(sql).fetchall()

    def exec(self, sql, params=()):
        self.cx.execute(sql, params)

    def fetch(self, sql, params=()):
        return self.cx.execute(sql, params).fetchall()

    def many(self, sql, rows):
        with self.cx.cursor() as cur:
            cur.executemany(sql, rows)

    def is_syntax_error(self, exc):
        e = self.psycopg.errors
        return isinstance(exc, (e.SyntaxError, e.UndefinedFunction, e.FeatureNotSupported))


from table_engine_mongodb import MongoEngine  # noqa: E402
from table_engine_arangodb import ArangoEngine  # noqa: E402
from table_engine_surrealdb import SurrealEngine, SurrealEmbeddedEngine  # noqa: E402
from table_engine_humemdb import HumemDBEngine  # noqa: E402


class ServedPostgres(VolumeStore, PostgresEngine):
    """PostgreSQL in a container of its own, for a caller whose driver runs on the host (OpenAlex)."""


ENGINES = {
    c.name: c
    for c in (
        SQLiteEngine,
        DuckDBEngine,
        PostgresEngine,
        MongoEngine,
        ArangoEngine,
        SurrealEngine,
        SurrealEmbeddedEngine,
        HumemDBEngine,
    )
}

# Last: it builds on this module and adds its class (`humemdb_server`) to `ENGINES`.
import humemdb_server  # noqa: E402,F401
