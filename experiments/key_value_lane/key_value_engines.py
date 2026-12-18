"""Engines of the key-value lane behind one small interface (design 3.9, 6.1).

An engine is loaded once into a store (`load`, by its documented bulk path), then every run calls `open(store, run_dir, writable)` and works on that store: the same
contract as the table lanes' and the document lanes' engines, whose classes these extend (settings read back from the running engine, clone per writing run).
What is new is the session: one client is one session, and a run with N clients opens N of them, each in its own process (the registered client mode; a
thread is an opt-in, see `key_value_cells.CLIENT_MODES`), so that every client has its own connection (SQLite, DuckDB) or its own socket (Redis). A process opens its
session from `client_spec()`: a module-level function and its keyword arguments, which is what `spawn` can pass on.

A session has the five operations of YCSB's core workloads and nothing else:

  read(key)                     {field: text} of the record, or None
  update(key, {field: text})    set the listed fields
  insert(key, {field: text})    a new record with all ten fields
  scan(start, n)                [(key, {field: text})] of the first n records with key >= start, in key order
  rmw(key, field, text)         read the record, then update one field (YCSB's READ-MODIFY-WRITE: two calls, no transaction around them)

`FORMS` maps an operation to the methods tried in order, as in the document lanes; the first with a right answer wins, a later one is a `rewrite`. An engine whose
session has no ordered range read raises NotImplementedError from `scan`, and workload E ends `cannot express` with what was tried.

Engines that run here:   sqlite (the stock `sqlite3`), duckdb (when installed; `duckdb_threads` is its row set with thread clients), humemdb (the version of humemdb_pin.py, `humemdb.connect`), all as one keyed
                         table `usertable(ycsb_key, field0 ... field9)`, the layout of YCSB's JDBC binding (`WITHOUT ROWID` for SQLite and HumemDB, since the pass after 26.12); redis (an adapter that starts the pinned image in a container of its own per run;
                         skipped when docker or the image is missing); ArcadeDB in three forms, each a document type `usertable` with a UNIQUE index on `ycsb_key` reached through SQL (its Redis
                         `SET` and `GET` are memory only and cannot be the client path): `arcadedb` (the native build), `arcadedb_jvm` (arcadedb-jvm), both embedded, and
                         `arcadedb_server` (a container, SQL over HTTP).

The durability class (design 3.0, 6.6, #354) is `bounded` by default and `strict` in the check cell, per engine in `key_value_durability.SPECS`: every engine sets its class explicitly,
reads it back from the running engine (a session reads back its own connection), and puts the class, the setting, the read-back, the loss window and the flag on the row.
Engines of the roster that this harness does not run are stubs: their cells are rows with outcome `not run` and the reason, never a missing row.
"""

import csv
import importlib.util
import json
import os

import re
import shutil
import subprocess
import sys
import time
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
TL = os.path.join(os.path.dirname(HERE), "table_lanes")
for p_ in (HERE, TL):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import arcadedb_build as ab  # noqa: E402
import key_value_data as data  # noqa: E402
import key_value_durability as kd  # noqa: E402
import table_engines as tl  # noqa: E402
import humemdb_pin  # noqa: E402
import table_engine_cratedb as tce  # noqa: E402

BULK_BATCH = 5000
KINDS = ["read", "update", "insert", "scan", "rmw"]


def read_spec(data_dir):
    with open(os.path.join(data_dir, "inputs.json")) as fh:
        return json.load(fh)


SYNCHRONOUS = {"bounded": "NORMAL", "strict": "FULL"}  # the SQLite setting of each class, WAL mode (design 6.6)
SYNC_NAMES = {0: "OFF", 1: "NORMAL", 2: "FULL", 3: "EXTRA"}


def sqlite_session(path, ro, durability=kd.DEFAULT_CLASS):
    """The session of one SQLite client (in the process that calls it). `synchronous` is a setting of the connection, so the client that commits sets it and reads it back: a
    client that did not get the class of its cell raises, and the run is an error row, never a number at another class."""
    import sqlite3

    cx = (
        sqlite3.connect(f"file:{path}?mode=ro", uri=True, isolation_level=None, check_same_thread=False, timeout=120)
        if ro
        else sqlite3.connect(path, isolation_level=None, check_same_thread=False, timeout=120)
    )
    if not ro:
        cx.execute(f"PRAGMA synchronous={SYNCHRONOUS[kd.require_class(durability)]}")
        got = SYNC_NAMES[cx.execute("PRAGMA synchronous").fetchone()[0]]
        if got != SYNCHRONOUS[durability]:
            raise RuntimeError(
                f"a client asked for synchronous={SYNCHRONOUS[durability]} for class {durability} and read back {got}"
            )
    return SQLSession(cx)


def duckdb_session(path, ro, memory_limit, threads):
    """The session of one DuckDB client that has its own database instance (a process of its own)."""
    import duckdb

    return SQLSession(
        duckdb.connect(path, read_only=ro, config={"memory_limit": memory_limit, "threads": threads}),
        retry=(duckdb.TransactionException,),
    )


def redis_session(url):
    import redis

    return RedisSession(redis.Redis.from_url(url))


class SQLSession:
    """One client of an SQL engine: `cx` is a connection or cursor with `execute(sql, params)` that returns an object with `fetchall`. `retry` lists the
    exceptions that mean a conflict with another client and are retried (DuckDB's write-write conflict)."""

    COLS = ", ".join(data.FIELDS)

    PH = "?"  # the placeholder of the driver (`%s` for psycopg)

    def __init__(self, cx, retry=()):
        self.cx, self.retry, self._upd = cx, retry, {}
        ph = self.PH
        self.sql_read = f"SELECT {self.COLS} FROM {data.TABLE} WHERE {data.KEY_COLUMN} = {ph}"
        self.sql_scan = f"SELECT {data.KEY_COLUMN}, {self.COLS} FROM {data.TABLE} WHERE {data.KEY_COLUMN} >= {ph} ORDER BY {data.KEY_COLUMN} LIMIT {ph}"
        self.sql_ins = f"INSERT INTO {data.TABLE} VALUES ({', '.join([ph] * (1 + data.FIELD_COUNT))})"

    def _run(self, sql, params=()):
        for attempt in range(100):
            try:
                return self.cx.execute(sql, params)
            except self.retry:
                time.sleep(0.0005 * (attempt + 1))
        raise RuntimeError("a conflict with another client was not resolved by 100 retries")

    def read(self, key):
        r = self._run(self.sql_read, (key,)).fetchall()
        return dict(zip(data.FIELDS, r[0])) if r else None

    def update(self, key, fields):
        names = tuple(fields)
        sql = self._upd.get(names)
        if sql is None:
            sql = self._upd[names] = (
                f"UPDATE {data.TABLE} SET {', '.join(f'{f} = {self.PH}' for f in names)} WHERE {data.KEY_COLUMN} = {self.PH}"
            )
        self._run(sql, (*[fields[f] for f in names], key))

    def insert(self, key, fields):
        self._run(self.sql_ins, (key, *[fields[f] for f in data.FIELDS]))

    def scan(self, start, n):
        return [(r[0], dict(zip(data.FIELDS, r[1:]))) for r in self._run(self.sql_scan, (start, n)).fetchall()]

    def rmw(self, key, field, text):
        rec = self.read(key)
        self.update(key, {field: text})
        return rec

    def all_rows(self):
        for r in self._run(
            f"SELECT {data.KEY_COLUMN}, {self.COLS} FROM {data.TABLE} ORDER BY {data.KEY_COLUMN}"
        ).fetchall():
            yield r[0], dict(zip(data.FIELDS, r[1:]))

    def close(self):
        try:
            self.cx.close()
        except Exception:
            pass


class KVMixin:
    """What the engines share: the forms, the load path, the digest of a loaded store, the count."""

    FORMS = {}
    SCAN_CELLS = set()
    STUB = False
    CLIENT_MODE = None  # None: the global client mode (`key_value_cells.client_mode`); an engine class may fix its own
    MULTI_PROCESS_WRITERS = True  # False: the engine lets one process write to the store, so several writing clients cannot be separate processes
    INGEST_PATH = ""
    TABLE_DDL = (
        f"CREATE TABLE {data.TABLE} ({data.KEY_COLUMN} TEXT PRIMARY KEY, {', '.join(f + ' TEXT' for f in data.FIELDS)})"
    )

    @classmethod
    def unavailable_reason(cls):
        """None when the engine can run here, else the sentence that goes into the `not run` rows of its cells."""
        return None

    def class_flag(self):
        """`stricter` when the engine syncs at every commit and has no setting to turn that off, (design 3.0): flagged and no change needed."""
        return kd.class_flag(self.name)

    def expected_settings(self):
        return kd.expectation(self.name, self.durability)

    def forms_of(self, kind):
        return self.FORMS.get(kind, [kind])

    def release_for_clients(self, mode):
        """Called before the clients start: an engine whose store one process may open for writing lets go of it here."""

    def reclaim_after_clients(self, mode):
        """Called after the clients have finished: the run reads the state back through this engine object."""

    def index_plan(self):
        return [f"{data.TABLE}({data.KEY_COLUMN}) primary key"]

    def durability_fields(self):
        """The class, the setting, the read-back, the loss window and the flag of this run, for the row (design 3.0, 6.6)."""
        try:
            back = self.settings()
        except Exception as e:  # a read-back that cannot be taken is on the row, never silence
            back = {"error": f"{type(e).__name__}: {e}"[:200]}
        return kd.row_fields(self.name, self.durability, back)

    def run_stats(self):
        return {**self.durability_fields(), "ingest_path": self.INGEST_PATH}

    def count(self):
        s = self.session()
        try:
            return int(s.cx.execute(f"SELECT count(*) FROM {data.TABLE}").fetchall()[0][0])
        finally:
            s.close()

    def digest(self):
        s = self.session()
        try:
            return data.table_digest((k, [r[f] for f in data.FIELDS]) for k, r in s.all_rows())
        finally:
            s.close()

    def rows(self):
        s = self.session()
        try:
            yield from s.all_rows()
        finally:
            s.close()


# ---------------------------------------------------------------- SQLite


class KVSQLite(KVMixin, tl.SQLiteEngine):
    name = "sqlite"
    FILE = "usertable.sqlite"
    # the layout of HumemDB's class, `WITHOUT ROWID` on the primary key, so that SQLite is the measure of HumemDB's overhead (humemai/mmdbbench#788)
    TABLE_DDL = KVMixin.TABLE_DDL + " WITHOUT ROWID"

    def __init__(self, cpus="0-5", mem_gb=6, durability=kd.DEFAULT_CLASS):
        kd.init_engine(self, cpus, mem_gb, durability)
        self.path = None

    def _connect(self, path, ro=False):
        import sqlite3

        cx = (
            sqlite3.connect(
                f"file:{path}?mode=ro", uri=True, isolation_level=None, check_same_thread=False, timeout=120
            )
            if ro
            else sqlite3.connect(path, isolation_level=None, check_same_thread=False, timeout=120)
        )
        return cx

    INGEST_PATH = "executemany in batches of 5,000 inside one transaction (SQLite has no bulk loader in its Python client), `synchronous` of the class set explicitly"

    def load(self, data_dir, store):
        import sqlite3

        spec = read_spec(data_dir)
        os.makedirs(store, exist_ok=True)
        path = os.path.join(store, self.FILE)
        for suffix in ("", "-wal", "-shm"):
            if os.path.exists(path + suffix):
                os.remove(path + suffix)
        cx = sqlite3.connect(path, isolation_level=None)
        cx.execute("PRAGMA journal_mode=WAL")
        cx.execute(
            f"PRAGMA synchronous={SYNCHRONOUS[self.durability]}"
        )  # the class's setting, set explicitly and read back below
        t0, n, batch = time.time(), 0, []
        cx.execute(self.TABLE_DDL)
        sql = f"INSERT INTO {data.TABLE} VALUES ({', '.join('?' * (1 + data.FIELD_COUNT))})"
        cx.execute("BEGIN")
        for _, k, v in data.iter_records(spec["recordcount"]):
            batch.append((k, *v))
            n += 1
            if len(batch) >= BULK_BATCH:
                cx.executemany(sql, batch)
                batch = []
        if batch:
            cx.executemany(sql, batch)
        cx.execute("COMMIT")
        read_back = SYNC_NAMES[cx.execute("PRAGMA synchronous").fetchone()[0]]
        cx.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        cx.close()
        build = time.time() - t0
        self.path = path
        dig = self.digest_of(path)
        return {
            "build_s": build,
            "rows": {data.TABLE: n},
            "store_bytes": os.path.getsize(path),
            "indexes": self.index_plan(),
            "ingest_path": self.INGEST_PATH,
            "load_durability": {"requested": self.durability, "synchronous": read_back},
            "digest": dig["digest"],
            "digest_rows": dig["rows"],
        }

    def digest_of(self, path):
        cx = self._connect(path, ro=True)
        try:
            cols = ", ".join(data.FIELDS)
            return data.table_digest(
                (r[0], r[1:]) for r in cx.execute(f"SELECT {data.KEY_COLUMN}, {cols} FROM {data.TABLE}")
            )
        finally:
            cx.close()

    def open(self, store, run_dir, writable):
        import sqlite3

        self.sqlite3 = sqlite3
        src = os.path.join(store, self.FILE)
        if writable:
            os.makedirs(run_dir, exist_ok=True)
            self.path = os.path.join(run_dir, self.FILE)
            shutil.copyfile(src, self.path)
        else:
            self.path = src
        self.writable = writable
        self.cx = sqlite_session(
            self.path, not writable, self.durability
        ).cx  # the engine's own connection takes the class too, and reads it back below

    def settings(self):
        c = self.cx
        return {
            "synchronous": SYNC_NAMES[c.execute("PRAGMA synchronous").fetchone()[0]],
            "journal_mode": c.execute("PRAGMA journal_mode").fetchone()[0].upper(),
            "cache_size": c.execute("PRAGMA cache_size").fetchone()[0],
        }

    def expected_settings(self):
        return (
            {"synchronous": SYNCHRONOUS[self.durability]} if self.writable else {}
        )  # a read-only connection has no commit to sync

    def client_spec(self):
        return sqlite_session, {"path": self.path, "ro": not self.writable, "durability": self.durability}

    def session(self):
        fn, kw = self.client_spec()
        return fn(**kw)

    def index_plan(self):
        return [
            f"{data.TABLE}({data.KEY_COLUMN}) primary key, WITHOUT ROWID (the layout of YCSB's JDBC binding, keyed as HumemDB's table)"
        ]


# ---------------------------------------------------------------- DuckDB


class KVDuckDB(KVMixin, tl.DuckDBEngine):
    name = "duckdb"
    FILE = "usertable.duckdb"

    INGEST_PATH = "COPY from a CSV file"

    def __init__(self, cpus="0-5", mem_gb=6, durability=kd.DEFAULT_CLASS):
        kd.init_engine(self, cpus, mem_gb, durability)

    @classmethod
    def unavailable_reason(cls):
        if importlib.util.find_spec("duckdb") is None:
            return "the duckdb package is not installed in this environment"
        return None

    def load(self, data_dir, store):
        import duckdb

        spec = read_spec(data_dir)
        os.makedirs(store, exist_ok=True)
        path = os.path.join(store, self.FILE)
        for suffix in ("", ".wal"):
            if os.path.exists(path + suffix):
                os.remove(path + suffix)
        cx = duckdb.connect(path, config=self.duckdb_config())
        t0, n = time.time(), 0
        cx.execute(self.TABLE_DDL)
        csv_path = os.path.join(store, "load.csv")
        with open(
            csv_path, "w", newline=""
        ) as fh:  # the documented bulk path: COPY from a CSV file (no value has a comma, a quote or a newline)
            w = csv.writer(fh)
            for _, k, v in data.iter_records(spec["recordcount"]):
                w.writerow([k, *v])
                n += 1
        cx.execute(f"COPY {data.TABLE} FROM '{csv_path}' (FORMAT csv, HEADER false)")
        os.remove(csv_path)
        cx.execute("CHECKPOINT")
        build = time.time() - t0
        cols = ", ".join(data.FIELDS)
        dig = data.table_digest(
            (r[0], r[1:]) for r in cx.execute(f"SELECT {data.KEY_COLUMN}, {cols} FROM {data.TABLE}").fetchall()
        )
        cx.close()
        return {
            "build_s": build,
            "rows": {data.TABLE: n},
            "store_bytes": os.path.getsize(path),
            "indexes": self.index_plan(),
            "ingest_path": self.INGEST_PATH,
            "load_durability": {"requested": self.durability, "fsync": "at commit, not configurable"},
            "digest": dig["digest"],
            "digest_rows": dig["rows"],
        }

    MULTI_PROCESS_WRITERS = (
        False  # one process opens a DuckDB file for writing; processes may open it read-only side by side
    )

    def open(self, store, run_dir, writable):
        super().open(store, run_dir, writable)
        self.writable = writable
        self.path = os.path.join(run_dir if writable else store, self.FILE)

    def client_spec(self):
        return duckdb_session, {
            "path": self.path,
            "ro": not self.writable,
            "memory_limit": self.duckdb_memory_limit(),
            "threads": tl.cell_cores(),
        }

    def release_for_clients(self, mode):
        if mode == "processes" and self.writable and self.cx is not None:
            self.cx.close()  # the clients' process opens the file for writing; this one reads it back afterwards
            self.cx = None

    def reclaim_after_clients(self, mode):
        if mode == "processes" and self.writable and self.cx is None:
            self.cx = self.duckdb.connect(self.path, config=self.duckdb_config())

    def session(self):
        cur = self.cx.cursor()
        return SQLSession(cur, retry=(self.duckdb.TransactionException,))


class KVDuckDBThreads(KVDuckDB):
    """DuckDB with its clients as threads of one process, each with its own cursor of one database instance. This is how DuckDB is used in process, and DuckDB
    releases the GIL while a statement runs. It is its own row set (backend `duckdb_threads`, `client_mode` threads on every row): its rows are never merged
    with the process-mode rows of `duckdb` or ranked against them or against another engine's process-mode rows."""

    name = "duckdb_threads"
    CLIENT_MODE = "threads"


def docker_start(prefix, image, cpus, mem_gb, container_port, run_args=(), command=()):
    """Start one server container of this run: the harness labels, the run's cpuset and memory, a private loopback port. Returns `(name, host_port)`."""
    import uuid

    cname = f"{prefix}-{uuid.uuid4().hex[:10]}"
    args = [
        "docker",
        "run",
        *tl.JOB_LABEL,
        "-d",
        "--name",
        cname,
        "--label",
        tl.LABEL,
        "--label",
        tl.RUN_LABEL,
        "--cpuset-cpus",
        cpus,
        "--cpus",
        str(tl.cores_of(cpus)),
        "--memory",
        tl.docker_memory(mem_gb),
        *run_args,
        "-p",
        f"127.0.0.1::{container_port}",
        image,
        *command,
    ]
    r = subprocess.run(args, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError("docker run failed: " + r.stderr.strip()[:300])
    try:
        return cname, int(tl._sh("docker", "port", cname, f"{container_port}/tcp").stdout.split()[0].split(":")[-1])
    except BaseException:
        tl.remove_container(cname, check=False)
        raise


# ---------------------------------------------------------------- Redis (an adapter: one container per run, or the server at KV_REDIS_URL)


class RedisSession:
    """One client of Redis: a hash per record (`usertable:<key>`) and one sorted set `usertable:idx` whose members all have score 0, so that ZRANGEBYLEX is the
    ordered range read."""

    IDX = f"{data.TABLE}:idx"

    def __init__(self, r):
        self.r = r

    def read(self, key):
        h = self.r.hgetall(f"{data.TABLE}:{key}")
        return {k.decode(): v.decode() for k, v in h.items()} or None

    def update(self, key, fields):
        self.r.hset(f"{data.TABLE}:{key}", mapping=fields)

    def insert(self, key, fields):
        p = self.r.pipeline(transaction=True)
        p.hset(f"{data.TABLE}:{key}", mapping=fields)
        p.zadd(self.IDX, {key: 0})
        p.execute()

    def scan(self, start, n):
        keys = [k.decode() for k in self.r.zrangebylex(self.IDX, "[" + start, "+", 0, n)]
        p = self.r.pipeline(transaction=False)
        for k in keys:
            p.hgetall(f"{data.TABLE}:{k}")
        return [(k, {a.decode(): b.decode() for a, b in h.items()}) for k, h in zip(keys, p.execute())]

    def rmw(self, key, field, text):
        rec = self.read(key)
        self.update(key, {field: text})
        return rec

    def all_rows(self):
        keys = [k.decode() for k in self.r.zrange(self.IDX, 0, -1)]
        for i in range(0, len(keys), 1000):
            p = self.r.pipeline(transaction=False)
            for k in keys[i : i + 1000]:
                p.hgetall(f"{data.TABLE}:{k}")
            for k, h in zip(keys[i : i + 1000], p.execute()):
                yield k, {a.decode(): b.decode() for a, b in h.items()}

    def close(self):
        pass


def without_credentials(url):
    """The scheme, host and port of a Redis URL: no user, no password, no database (the path or `?db=` may name it), no query string. A URL that does not parse shows a
    constant, never the raw text."""
    malformed = "<KV_REDIS_URL, unparsable>"
    try:
        u = urllib.parse.urlsplit(url)
        host, port = (
            u.hostname or "",
            u.port,
        )  # port is checked lazily: reading it here sends a bad authority (e.g. a raw '#' in a password) to the constant
    except ValueError:
        return malformed
    if (
        "@" in u.path + u.query + u.fragment
    ):  # a raw '/', '?' or '#' in a password ends the authority early; a valid one encodes '@' as %40
        return malformed
    host = f"[{host}]" if ":" in host else host
    return f"{u.scheme}://{host}{'' if port is None else f':{port}'}"


def probe_client(url):
    """A client for the availability probe. redis-py lets the URL query override keyword arguments, so the probe sets its 1 s timeouts on the pool after parsing: a silent server then fails in 1 s whatever the URL says."""
    import redis

    r = redis.Redis.from_url(url)
    r.connection_pool.connection_kwargs.update(socket_connect_timeout=1, socket_timeout=1)
    return r


class KVRedis(tl.Engine):
    """Redis as the one key-value engine of the roster. The server is the pinned image (`KV_REDIS_IMAGE`, by digest) in a container of its own, one per run, started at `load`
    and at `open` and removed at close, with the run's cpuset and memory and a private port, so two runs side by side never share a server. `KV_REDIS_URL` overrides this: it names
    a server someone started by hand, and then no container starts. Every `open` empties its server and loads the records again (untimed, inside `open`), since a server
    cannot be cloned the way a store file is. The class is set explicitly with
    CONFIG SET and read back: `bounded` is `appendonly yes` with `appendfsync everysec`, `strict` is `appendfsync always` (design 6.6; the default, `appendonly no` with RDB
    snapshots, is not timed)."""

    name = "redis"
    klass = "served"
    FORMS, SCAN_CELLS, STUB = {}, set(), False
    URL_ENV = "KV_REDIS_URL"
    IMAGE = os.environ.get(
        "KV_REDIS_IMAGE", "redis@sha256:29f0fcb48d8fe958e80767ca3f92d30aae798f940f257764620be3eec1b2fce5"
    )  # 8.12.0, the pin of COMPARATORS.md

    INGEST_PATH = "a pipeline of HSET and ZADD commands, 1,000 records per execute, into a flushed server"

    def __init__(self, cpus="0-5", mem_gb=6, durability=kd.DEFAULT_CLASS):
        kd.init_engine(self, cpus, mem_gb, durability)
        self.client, self.spec, self.cname, self.url_ = None, None, None, None

    @classmethod
    def unavailable_reason(cls):
        if importlib.util.find_spec("redis") is None:
            return "the redis package is not installed in this environment"
        override = os.environ.get(cls.URL_ENV)
        if override:
            try:
                probe_client(override).ping()
            except Exception as e:
                return f"no Redis server answers at {without_credentials(override)} ({type(e).__name__})"
            return None
        r = (
            subprocess.run(["docker", "image", "inspect", cls.IMAGE], capture_output=True, text=True)
            if shutil.which("docker")
            else None
        )
        if r is None:
            return "docker is not available"
        return None if r.returncode == 0 else f"the image {cls.IMAGE} is not present (docker pull it)"

    def _start(self):
        override = os.environ.get(self.URL_ENV)
        if override:
            self.url_ = override
            return
        self.cname, port = docker_start("kv-redis", self.IMAGE, self.cpus, self.mem_gb, 6379)
        self.url_ = f"redis://127.0.0.1:{port}/0"
        import redis

        deadline = time.time() + 60
        while True:
            try:
                redis.Redis.from_url(self.url_, socket_connect_timeout=1, socket_timeout=1).ping()
                return
            except Exception:
                if time.time() > deadline:
                    raise RuntimeError(
                        "the Redis server did not start: "
                        + tl._sh("docker", "logs", "--tail", "5", self.cname, check=False).stderr[-300:]
                    )
                time.sleep(0.2)

    def _stop(self):
        if self.cname:
            tl.remove_container(self.cname, check=False)
            self.cname = None
        self.url_ = None

    def class_flag(self):
        return kd.class_flag(self.name)

    def forms_of(self, kind):
        return self.FORMS.get(kind, [kind])

    def index_plan(self):
        return ["hash per record", "sorted set of the keys, all scores 0 (ZRANGEBYLEX is the ordered range read)"]

    def _connect(self):
        import redis

        return redis.Redis.from_url(self.url_)

    def load(self, data_dir, store):
        spec = read_spec(data_dir)
        os.makedirs(store, exist_ok=True)
        with open(os.path.join(store, "redis_spec.json"), "w") as fh:
            json.dump({"recordcount": spec["recordcount"]}, fh)
        t0 = time.time()
        try:
            self._start()
            self._fill(self._connect(), spec["recordcount"])
            dig = self.digest()
        finally:
            self._stop()
        return {
            "build_s": time.time() - t0,
            "rows": {data.TABLE: dig["rows"]},
            "indexes": self.index_plan(),
            "ingest_path": self.INGEST_PATH,
            "load_durability": {
                "requested": self.durability,
                "appendonly": "set to yes with the appendfsync of the class at `open`, read back in `settings`",
            },
            "digest": dig["digest"],
            "digest_rows": dig["rows"],
        }

    def _fill(self, r, n):
        r.flushall()
        p = r.pipeline(transaction=False)
        for i, k, v in data.iter_records(n):
            p.hset(f"{data.TABLE}:{k}", mapping=dict(zip(data.FIELDS, v)))
            p.zadd(RedisSession.IDX, {k: 0})
            if (i + 1) % 1000 == 0:
                p.execute()
        p.execute()

    def open(self, store, run_dir, writable):
        with open(os.path.join(store, "redis_spec.json")) as fh:
            self.spec = json.load(fh)
        try:
            self._start()
            self.client = self._connect()
            self._fill(
                self.client, self.spec["recordcount"]
            )  # a server is not cloned: every run, reads included, starts from a freshly loaded server
            want = kd.expectation(self.name, self.durability)
            self.client.config_set("appendonly", want["appendonly"])
            self.client.config_set("appendfsync", want["appendfsync"])
        except BaseException:
            self._stop()  # a failed start leaves no container behind (a server at KV_REDIS_URL is not ours: nothing is removed)
            raise
        self.cx = self.client

    def close(self):
        self.client = self.cx = None
        self._stop()

    def version(self):
        return f"redis {self.client.info('server')['redis_version']}"

    def settings(self):
        return {
            "appendonly": self.client.config_get("appendonly")["appendonly"],
            "appendfsync": self.client.config_get("appendfsync")["appendfsync"],
        }

    def expected_settings(self):
        return kd.expectation(self.name, self.durability)

    MULTI_PROCESS_WRITERS = True

    def release_for_clients(self, mode):
        pass

    def reclaim_after_clients(self, mode):
        pass

    def client_spec(self):
        return redis_session, {"url": self.url_}

    def session(self):
        return RedisSession(self._connect())

    def count(self):
        return int(self.client.zcard(RedisSession.IDX))

    def digest(self):
        s = RedisSession(self._connect())
        return data.table_digest((k, [r[f] for f in data.FIELDS]) for k, r in s.all_rows())

    def rows(self):
        yield from RedisSession(self._connect()).all_rows()

    def durability_fields(self):
        return KVMixin.durability_fields(self)

    def run_stats(self):
        return {**self.durability_fields(), "ingest_path": self.INGEST_PATH}

    def is_syntax_error(self, exc):
        return False


# ---------------------------------------------------------------- HumemDB (an embedded SQL database on SQLite's file format)


def humemdb_session(path, durability=kd.DEFAULT_CLASS):
    """One client of HumemDB: `humemdb.connect(path, durability=...)`, whose `durability` is the class (`relaxed` for `bounded`, `strict` for `strict`). `synchronous` is read
    back from the connection that commits, and a client that did not get its class raises."""
    import humemdb

    cx = humemdb.connect(path, durability=kd.HUMEMDB_DURABILITY[kd.require_class(durability)])
    got = SYNC_NAMES[cx.execute("PRAGMA synchronous").fetchall()[0][0]]
    if got != SYNCHRONOUS[durability]:
        raise RuntimeError(f"a HumemDB client asked for the class {durability} and read back synchronous={got}")
    return SQLSession(cx)


class KVHumemDB(KVMixin, tl.Engine):
    """HumemDB (the version of humemdb_pin.py) through `humemdb.connect(path)`: the same keyed table as SQLite, declared `WITHOUT ROWID` as the library's own tables are, the same SQL, one connection per
    client process. The store is always copied for a run (the library has no read-only open)."""

    name = "humemdb"
    klass = "in-process"
    OWN_JOB = True  # its own CI job, with the wheel of the one HumemDB pin
    EXTRA_DEPS = [humemdb_pin.REQUIREMENT]
    FILE = "usertable.humemdb"
    TABLE_DDL = KVMixin.TABLE_DDL + " WITHOUT ROWID"
    INGEST_PATH = "`executemany` in batches of 5,000, one transaction each (no bulk loader in the library), `durability` of the class set explicitly"

    def __init__(self, cpus="0-5", mem_gb=6, durability=kd.DEFAULT_CLASS):
        kd.init_engine(self, cpus, mem_gb, durability)
        self.path = None

    @classmethod
    def unavailable_reason(cls):
        return (
            None if importlib.util.find_spec("humemdb") else "the humemdb package is not installed in this environment"
        )

    def index_plan(self):
        return [f"{data.TABLE}({data.KEY_COLUMN}) primary key, WITHOUT ROWID"]

    def load(self, data_dir, store):
        import humemdb

        spec = read_spec(data_dir)
        os.makedirs(store, exist_ok=True)
        path = os.path.join(store, self.FILE)
        for suffix in ("", "-wal", "-shm"):
            if os.path.exists(path + suffix):
                os.remove(path + suffix)
        t0, n, batch = time.time(), 0, []
        cx = humemdb.connect(path, durability=kd.HUMEMDB_DURABILITY[self.durability])
        cx.execute(self.TABLE_DDL)
        sql = f"INSERT INTO {data.TABLE} VALUES ({', '.join('?' * (1 + data.FIELD_COUNT))})"

        for _, k, v in data.iter_records(spec["recordcount"]):
            batch.append((k, *v))
            n += 1
            if len(batch) >= BULK_BATCH:
                cx.executemany(sql, batch)  # one transaction per call (the library refuses a BEGIN statement)
                batch = []
        if batch:
            cx.executemany(sql, batch)
        read_back = SYNC_NAMES[cx.execute("PRAGMA synchronous").fetchall()[0][0]]
        cx.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        cx.close()
        build = time.time() - t0
        self.path = path
        s = humemdb_session(path, self.durability)
        try:
            dig = data.table_digest((k, [r[f] for f in data.FIELDS]) for k, r in s.all_rows())
        finally:
            s.close()
        return {
            "build_s": build,
            "rows": {data.TABLE: n},
            "store_bytes": os.path.getsize(path),
            "indexes": self.index_plan(),
            "ingest_path": self.INGEST_PATH,
            "load_durability": {"requested": self.durability, "synchronous": read_back},
            "digest": dig["digest"],
            "digest_rows": dig["rows"],
        }

    def open(self, store, run_dir, writable):
        import humemdb

        self.humemdb = humemdb
        os.makedirs(run_dir, exist_ok=True)
        self.path = os.path.join(run_dir, self.FILE)
        shutil.copyfile(os.path.join(store, self.FILE), self.path)
        self.writable = writable
        self.cx = humemdb_session(self.path, self.durability).cx

    def close(self):
        if self.cx is not None:
            self.cx.close()
            self.cx = None

    def version(self):
        return f"humemdb {self.humemdb.__version__}"

    def settings(self):
        c = self.cx
        return {
            "journal_mode": c.execute("PRAGMA journal_mode").fetchall()[0][0].upper(),
            "synchronous": SYNC_NAMES[c.execute("PRAGMA synchronous").fetchall()[0][0]],
        }

    def client_spec(self):
        return humemdb_session, {"path": self.path, "durability": self.durability}

    def session(self):
        return humemdb_session(self.path, self.durability)

    def count(self):
        s = self.session()
        try:
            return int(s.cx.execute(f"SELECT count(*) FROM {data.TABLE}").fetchall()[0][0])
        finally:
            s.close()


# ---------------------------------------------------------------- ArcadeDB (document type `usertable`, UNIQUE index on `ycsb_key`, SQL)

ARCADE_DB = "kvbench"


def arcade_wal_flush(settings):
    """`arcadedb.txWalFlush` from the `settings` list of `SELECT FROM schema:database`, as an int, or None when the engine does not list it."""
    for e in settings or ():
        if e.get("key") == "arcadedb.txWalFlush":
            return int(e["value"])
    return None


class ArcadeSession:
    """One client of an ArcadeDB database through SQL. `run(sql, params)` returns a list of row dicts; `write(sql, params)` runs one statement as one transaction, so that a
    commit is what the class's setting acts on. A read goes by the unique index. Used by the embedded and the server engines, which only differ in `run` and `write`."""

    COLS = ", ".join(data.FIELDS)
    PAGE = 5000

    def read(self, key):
        rows = self.run(f"SELECT {self.COLS} FROM {data.TABLE} WHERE {data.KEY_COLUMN} = :k", {"k": key})
        return {f: rows[0][f] for f in data.FIELDS} if rows else None

    def update(self, key, fields):
        names = tuple(fields)
        self.write(
            f"UPDATE {data.TABLE} SET {', '.join(f'{f} = :{f}' for f in names)} WHERE {data.KEY_COLUMN} = :k",
            {**{f: fields[f] for f in names}, "k": key},
        )

    def insert(self, key, fields):
        self.write(
            f"INSERT INTO {data.TABLE} SET {data.KEY_COLUMN} = :k, {', '.join(f'{f} = :{f}' for f in data.FIELDS)}",
            {**{f: fields[f] for f in data.FIELDS}, "k": key},
        )

    def scan(self, start, n):
        rows = self.run(
            f"SELECT {data.KEY_COLUMN}, {self.COLS} FROM {data.TABLE} WHERE {data.KEY_COLUMN} >= :s ORDER BY {data.KEY_COLUMN} LIMIT {int(n)}",
            {"s": start},
        )
        return [(r[data.KEY_COLUMN], {f: r[f] for f in data.FIELDS}) for r in rows]

    def rmw(self, key, field, text):
        rec = self.read(key)
        self.update(key, {field: text})
        return rec

    def all_rows(self):
        last = ""
        while True:
            rows = self.run(
                f"SELECT {data.KEY_COLUMN}, {self.COLS} FROM {data.TABLE} WHERE {data.KEY_COLUMN} > :k ORDER BY {data.KEY_COLUMN} LIMIT {self.PAGE}",
                {"k": last},
            )
            for r in rows:
                yield r[data.KEY_COLUMN], {f: r[f] for f in data.FIELDS}
            if len(rows) < self.PAGE:
                return
            last = rows[-1][data.KEY_COLUMN]

    def count(self):
        return int(self.run(f"SELECT count(*) AS n FROM {data.TABLE}")[0]["n"])

    def close(self):
        pass


def is_conflict(text):
    """The engine's own advice on a write that met another transaction's change to the same record (optimistic concurrency): `ConcurrentModificationException ... Please retry`."""
    return "ConcurrentModificationException" in text or "Please retry the operation" in text


def retry_conflict(fn, attempts=100):
    """Run `fn` again while the engine says that a concurrent change to the same record made it fail (the same rule as DuckDB's write-write conflict in `SQLSession`)."""
    for attempt in range(attempts):
        try:
            return fn()
        except Exception as e:
            if not is_conflict(str(e)):
                raise
            time.sleep(0.0005 * (attempt + 1))
    raise RuntimeError(f"a conflict with another client was not resolved by {attempts} retries")


def sql_positional(sql, params):
    """`:name` parameters to `?` in order of appearance, for the embedded engine's positional binding."""
    import re

    names = re.findall(r":([A-Za-z_][A-Za-z0-9_]*)", sql)
    return re.sub(r":[A-Za-z_][A-Za-z0-9_]*", "?", sql), [params[n] for n in names]


class ArcadeEmbeddedSession(ArcadeSession):
    """The clients are threads of one process that shares one open database (the engine allows one process per database directory)."""

    def __init__(self, db):
        self.db = db

    def read(self, key):
        d = self.db.lookup_by_key(
            data.TABLE, [data.KEY_COLUMN], [key]
        )  # the embedded engine's lookup by a unique index
        return {f: d.get(f) for f in data.FIELDS} if d is not None else None

    def read_sql(self, key):
        return ArcadeSession.read(self, key)

    def run(self, sql, params=None):
        q, args = sql_positional(sql, params or {})
        return self.db.query("sql", q, *args).to_list()

    def write(self, sql, params):
        q, args = sql_positional(sql, params)

        def once():
            with self.db.transaction():
                self.db.command("sql", q, *args)

        retry_conflict(once)


def arcade_server_session(url, db, user, password):
    return ArcadeServerSession(url, db, (user, password))


class ArcadeServerSession(ArcadeSession):
    """One client of the server: SQL over HTTP (`POST /api/v1/command/<db>`), named parameters, one command is one transaction."""

    def __init__(self, url, db, auth):
        import requests

        self.http, self.url = requests.Session(), f"{url}/api/v1/command/{db}"
        self.http.auth = auth

    def run(self, sql, params=None, language="sql"):
        def once():
            r = self.http.post(self.url, json={"language": language, "command": sql, "params": params or {}})
            if r.status_code >= 300:
                raise RuntimeError(f"HTTP {r.status_code}: {r.text[:300]}")
            return r.json().get("result", [])

        return retry_conflict(once)

    write = run

    def close(self):
        self.http.close()


class KVArcadeEmbedded(KVMixin, tl.Engine):
    """ArcadeDB in the process, through the `arcadedb` Python package (`arcadedb` is the native build, `arcadedb_jvm` the JVM build: a row set each). `txWalFlush` is a setting of
    the process: it is passed at start (the isolate arguments of the native build, the JVM arguments of arcadedb-jvm) and read back from the open database. `ALTER DATABASE`
    reads back at once but takes effect only after a close and reopen, so this class never uses it as the setting and a read-back is never taken as proof (a sync count
    is, `key_value_cli.py sync-check`). One engine, one process per run: the clients are threads."""

    name = "arcadedb"
    klass = "in-process"
    OWN_JOB = True  # an adapter smoke job of its own (adapter_ci.served_engines)
    DIST = "arcadedb"
    BUILD = "native"
    ARCADEDB_BUILD = BUILD
    FORM = "embedded"
    EXTRA_DEPS = [ab.wheel_dep("native")]
    FORMS = {"read": ["read", "read_sql"]}
    CLIENT_MODE = "threads"
    MULTI_PROCESS_WRITERS = False
    TYPES = "STRING"
    INGEST_PATH = "`insert_many(parallel=True)` batches of 5,000 (the engine's batch insert API), the UNIQUE index built after the load"

    def __init__(self, cpus="0-5", mem_gb=6, durability=kd.DEFAULT_CLASS):
        kd.init_engine(self, cpus, mem_gb, durability)
        self.db = None

    @classmethod
    def unavailable_reason(cls):
        import importlib.metadata as md

        try:
            md.version(cls.DIST)
        except md.PackageNotFoundError:
            return f"the {cls.DIST} package is not installed in this environment (install it with `uv add {cls.DIST}`)"
        return None

    def _lib(self):
        import _arcadedb_import

        self.ai = _arcadedb_import
        lib = _arcadedb_import.load()
        ab.check_loaded(self.ARCADEDB_BUILD)
        return lib

    def jvm_args(self):
        return f"-Darcadedb.txWalFlush={kd.ARCADE_TX_WAL_FLUSH[self.durability]}"

    def _kw(self):
        return {"jvm_kwargs": {"heap_size": f"{max(1, int(self.mem_gb * 0.75))}g", "jvm_args": self.jvm_args()}}

    def index_plan(self):
        return [f"{data.TABLE}({data.KEY_COLUMN}) UNIQUE (LSM tree)"]

    def load(self, data_dir, store):
        arcadedb = self._lib()
        spec = read_spec(data_dir)
        os.makedirs(store, exist_ok=True)
        path = os.path.join(store, "db")
        shutil.rmtree(path, ignore_errors=True)
        db = arcadedb.create_database(path, **self._kw())
        t0, n, batch = time.time(), 0, []
        db.command("sql", f"CREATE DOCUMENT TYPE {data.TABLE}")
        for c in (data.KEY_COLUMN, *data.FIELDS):
            db.command("sql", f"CREATE PROPERTY {data.TABLE}.{c} {self.TYPES}")
        for _, k, v in data.iter_records(spec["recordcount"]):
            batch.append({data.KEY_COLUMN: k, **dict(zip(data.FIELDS, v))})
            n += 1
            if len(batch) >= BULK_BATCH:
                db.insert_many(data.TABLE, batch, parallel=True)
                batch = []
        if batch:
            db.insert_many(data.TABLE, batch, parallel=True)
        db.command("sql", f"CREATE INDEX ON {data.TABLE} ({data.KEY_COLUMN}) UNIQUE")
        stored = ArcadeEmbeddedSession(db).count()
        if stored != n:
            raise SystemExit(f"{data.TABLE}: stored {stored} of {n} records, the load lost records")
        back = arcade_wal_flush(db.query("sql", "SELECT FROM schema:database").first().to_dict()["settings"])
        dig = data.table_digest((k, [r[f] for f in data.FIELDS]) for k, r in ArcadeEmbeddedSession(db).all_rows())
        db.close()
        return {
            "build_s": time.time() - t0,
            "rows": {data.TABLE: stored},
            "indexes": self.index_plan(),
            "ingest_path": self.INGEST_PATH,
            "load_durability": {"requested": self.durability, "txWalFlush": back},
            "digest": dig["digest"],
            "digest_rows": dig["rows"],
        }

    def open(self, store, run_dir, writable):
        arcadedb = self._lib()
        os.makedirs(run_dir, exist_ok=True)
        dst = os.path.join(run_dir, "db")
        shutil.rmtree(dst, ignore_errors=True)
        shutil.copytree(os.path.join(store, "db"), dst)  # one JVM per database directory: every run has its own copy
        self.db = arcadedb.open_database(dst, **self._kw())
        self.cx = self.db
        self.writable = writable
        self.applied_by = "process start (JVM argument)"
        want = kd.ARCADE_TX_WAL_FLUSH[self.durability]
        if self.settings()["txWalFlush"] != want:
            # `txWalFlush` is a database-scope setting and a database keeps the value it was loaded under, so a run at another class asks the database for it. `ALTER DATABASE` reads
            # back at once but takes effect only after a close and reopen: reopen, then read back again (a read-back is still not proof, `sync-check` is).
            self.db.command("sql", f"ALTER DATABASE `arcadedb.txWalFlush` {want}")
            self.db.close()
            self.db = self.cx = arcadedb.open_database(dst, **self._kw())
            self.applied_by = "ALTER DATABASE, then close and reopen"

    def close(self):
        if self.db is not None:
            self.db.close()
            self.db = self.cx = None

    def version(self):
        return f"{self.DIST} {self.ai.dist_version()} ({self.BUILD})"

    def settings(self):
        row = self.db.query("sql", "SELECT FROM schema:database").first().to_dict()
        return {
            "txWalFlush": arcade_wal_flush(row["settings"]),
            "heap": f"{max(1, int(self.mem_gb * 0.75))}g",
            **ab.identity(self.FORM, self.ARCADEDB_BUILD),
        }

    def expected_settings(self):
        return kd.expectation(self.name, self.durability)

    def durability_fields(self):
        return {**KVMixin.durability_fields(self), "durability_applied_by": getattr(self, "applied_by", None)}

    def session(self):
        return ArcadeEmbeddedSession(self.db)

    def client_spec(self):
        raise NotImplementedError("the embedded engine's clients are threads of the process that holds the database")

    def count(self):
        return self.session().count()

    def is_syntax_error(self, exc):
        m = str(exc).lower()
        return any(
            w in m
            for w in ("syntax", "parse", "encountered", "mismatched", "unexpected", "not supported", "unsupported")
        )


class KVArcadeJVM(KVArcadeEmbedded):
    name = "arcadedb_jvm"
    DIST = "arcadedb-jvm"
    BUILD = "jvm"
    ARCADEDB_BUILD = BUILD
    EXTRA_DEPS = [ab.wheel_dep("jvm")]
    JAVA = "21"  # `txWalFlush` is a JVM argument and a JVM starts once: the class read-back runs one process per class (adapter_ci.readback_steps)


class KVArcadeServer(KVMixin, tl.Engine):
    """The ArcadeDB server in a container (`KV_ARCADEDB_IMAGE`, pinned by digest), SQL over HTTP. `txWalFlush` goes into `JAVA_OPTS` at the start of the container, one container
    per run on a clone of the loaded volume, so the setting is a start-up setting and is read back through `SELECT FROM schema:database`. The Redis plugin is not the client path:
    its `SET` and `GET` are memory only."""

    name = "arcadedb_server"
    klass = "served"
    IMAGE = os.environ.get(
        "KV_ARCADEDB_IMAGE", ab.image("jvm")
    )  # `arcadedb_server_native` runs the native image (arcadedb_build.variant)
    ARCADEDB_BUILD = "jvm"
    FORM = "server"
    USER, PASSWORD = "root", os.environ.get("KV_ARCADEDB_PASSWORD", "kvbench-local-only")
    MULTI_PROCESS_WRITERS = True
    LOAD_BATCH = 1000
    INGEST_PATH = "HTTP `sqlscript` batches of 1,000 `INSERT ... CONTENT` statements, one transaction each (the server has no faster loader here), the UNIQUE index built after the load"

    def __init__(self, cpus="0-5", mem_gb=6, durability=kd.DEFAULT_CLASS):
        kd.init_engine(self, cpus, mem_gb, durability)
        self.cname = self.run_vol = self.url_ = None

    @classmethod
    def unavailable_reason(cls):
        if importlib.util.find_spec("requests") is None:
            return "the requests package is not installed in this environment"
        r = (
            subprocess.run(["docker", "image", "inspect", cls.IMAGE], capture_output=True, text=True)
            if shutil.which("docker")
            else None
        )
        if r is None:
            return "docker is not available"
        return None if r.returncode == 0 else f"the image {cls.IMAGE} is not present (docker pull it)"

    def index_plan(self):
        return [f"{data.TABLE}({data.KEY_COLUMN}) UNIQUE (LSM tree)"]

    def java_opts(self):
        return (
            f"-Xmx{max(1, int(self.mem_gb * 0.75))}g -Darcadedb.server.rootPassword={self.PASSWORD} "
            f"-Darcadedb.txWalFlush={kd.ARCADE_TX_WAL_FLUSH[self.durability]}"
        )

    def _start(self, volume):
        self.cname, port = docker_start(
            "kv-adb",
            self.IMAGE,
            self.cpus,
            self.mem_gb,
            2480,
            [*ab.env_args(self.ARCADEDB_BUILD, self.java_opts()), "-v", f"{volume}:/home/arcadedb/databases"],
            ab.command_args(self.ARCADEDB_BUILD, self.java_opts()),
        )
        cname = self.cname
        self.url_ = f"http://127.0.0.1:{port}"
        import requests

        deadline = time.time() + 180
        while True:
            try:
                if requests.get(self.url_ + "/api/v1/ready", timeout=3).status_code < 300:
                    break
            except Exception:
                pass
            if time.time() > deadline:
                raise RuntimeError(
                    "the ArcadeDB server did not start: "
                    + tl._sh("docker", "logs", "--tail", "5", cname, check=False).stderr[-300:]
                )
            time.sleep(0.5)

    def _session(self):
        return ArcadeServerSession(self.url_, ARCADE_DB, (self.USER, self.PASSWORD))

    def server_command(self, command):
        import requests

        r = requests.post(self.url_ + "/api/v1/server", json={"command": command}, auth=(self.USER, self.PASSWORD))
        if r.status_code >= 300:
            raise RuntimeError(f"{command}: HTTP {r.status_code} {r.text[:200]}")

    def load(self, data_dir, store):
        import uuid

        spec = read_spec(data_dir)
        os.makedirs(store, exist_ok=True)
        vol = f"kv_adb_golden_{uuid.uuid4().hex[:8]}"
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, vol)
        t0, n = time.time(), 0
        self._start(vol)
        self.server_command(f"create database {ARCADE_DB}")
        s = self._session()
        s.run(f"CREATE DOCUMENT TYPE {data.TABLE}")
        for c in (data.KEY_COLUMN, *data.FIELDS):
            s.run(f"CREATE PROPERTY {data.TABLE}.{c} STRING")
        batch = []

        def flush(rows):
            script = (
                "BEGIN;\n" + "\n".join(f"INSERT INTO {data.TABLE} CONTENT {json.dumps(r)};" for r in rows) + "\nCOMMIT;"
            )
            s.run(script, language="sqlscript")

        for _, k, v in data.iter_records(spec["recordcount"]):
            batch.append({data.KEY_COLUMN: k, **dict(zip(data.FIELDS, v))})
            n += 1
            if len(batch) >= self.LOAD_BATCH:
                flush(batch)
                batch = []
        if batch:
            flush(batch)
        s.run(f"CREATE INDEX ON {data.TABLE} ({data.KEY_COLUMN}) UNIQUE")
        stored = s.count()
        if stored != n:
            raise SystemExit(f"{data.TABLE}: stored {stored} of {n} records, the load lost records")
        back = arcade_wal_flush(s.run("SELECT FROM schema:database")[0]["settings"])
        dig = data.table_digest((k, [r[f] for f in data.FIELDS]) for k, r in s.all_rows())
        s.close()
        tl._sh("docker", "stop", "-t", "60", self.cname)
        tl.remove_container(self.cname, check=True)
        self.cname = None
        with open(os.path.join(store, "store.json"), "w") as fh:
            json.dump({"volume": vol, "image": self.IMAGE}, fh)
        return {
            "build_s": time.time() - t0,
            "rows": {data.TABLE: stored},
            "volume": vol,
            "indexes": self.index_plan(),
            "ingest_path": self.INGEST_PATH,
            "load_durability": {"requested": self.durability, "txWalFlush": back},
            "digest": dig["digest"],
            "digest_rows": dig["rows"],
        }

    def open(self, store, run_dir, writable):
        import uuid

        with open(os.path.join(store, "store.json")) as fh:
            vol = json.load(fh)["volume"]
        self.run_vol = f"kv_adb_run_{uuid.uuid4().hex[:10]}"
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, self.run_vol)
        r = subprocess.run(
            [
                "docker",
                "run",
                *tl.JOB_LABEL,
                "--rm",
                "--user",
                "root",
                "--label",
                tl.LABEL,
                "--label",
                tl.RUN_LABEL,
                "--entrypoint",
                "sh",
                "-v",
                f"{vol}:/from:ro",
                "-v",
                f"{self.run_vol}:/to",
                ab.image(
                    "jvm"
                ),  # the copy runs in the JVM image (GNU tools; the native image holds only BusyBox applets and no `cp`): the same files
                "-c",
                "cp -a /from/. /to/ && chown --reference=/from /to",
            ],
            capture_output=True,
            text=True,
        )
        if r.returncode:
            self.clone_failed(r)
        self._start(self.run_vol)
        self.cx = self._session()
        self.writable = writable
        self.applied_by = "process start (JAVA_OPTS)"
        want = kd.ARCADE_TX_WAL_FLUSH[self.durability]
        if self.settings()["txWalFlush"] != want:
            # a database keeps the `txWalFlush` it was loaded under (database scope): ask for the class, close and open the database through the server, read back again
            self.cx.run(f"ALTER DATABASE `arcadedb.txWalFlush` {want}")
            for cmd in (f"close database {ARCADE_DB}", f"open database {ARCADE_DB}"):
                self.server_command(cmd)
            self.applied_by = "ALTER DATABASE, then close and open database"

    def close(self):
        try:
            if self.cx is not None:
                self.cx.close()
        finally:
            self.cx = None
            if self.cname:
                tl.remove_container(self.cname, check=False)
                self.cname = None
            if self.run_vol:
                tl._sh("docker", "volume", "rm", "-f", self.run_vol, check=False)
                self.run_vol = None

    def version(self):
        r = self.cx.http.get(self.url_ + "/api/v1/server?mode=basic")
        return (
            "arcadedb server " + str(r.json().get("version", self.IMAGE))[:40]
            if r.status_code < 300
            else "arcadedb server " + self.IMAGE
        )

    def settings(self):
        return {
            "txWalFlush": arcade_wal_flush(self.cx.run("SELECT FROM schema:database")[0]["settings"]),
            "heap_max_bytes_read_back": ab.heap_max_read_back(
                self.cx.http.get(self.url_ + "/api/v1/server?mode=default").json()
            ),
            **ab.identity("server", self.ARCADEDB_BUILD, self.java_opts()),
        }

    def client_spec(self):
        return arcade_server_session, {"url": self.url_, "db": ARCADE_DB, "user": self.USER, "password": self.PASSWORD}

    def session(self):
        return self._session()

    def count(self):
        s = self._session()
        try:
            return s.count()
        finally:
            s.close()

    run_stats_cgroup = tl.PostgresEngine.run_stats

    def durability_fields(self):
        return {**KVMixin.durability_fields(self), "durability_applied_by": getattr(self, "applied_by", None)}

    def run_stats(self):
        return {**self.durability_fields(), **self.run_stats_cgroup(), "ingest_path": self.INGEST_PATH}

    def is_syntax_error(self, exc):
        m = str(exc).lower()
        return any(
            w in m
            for w in ("syntax", "parse", "encountered", "mismatched", "unexpected", "not supported", "unsupported")
        )


# ---------------------------------------------------------------- PostgreSQL (a container; the table `usertable` with a primary key, the layout of YCSB's JDBC binding)

PG_DB = "kvbench"


def pg_session(host, port, dbname, durability=kd.DEFAULT_CLASS):
    """One client of PostgreSQL (psycopg, autocommit: one statement is one transaction). `synchronous_commit` is a setting that the session sees, so the client that commits reads it
    back, and a client that did not get the class of its cell raises, as the SQLite client does."""
    import psycopg

    cx = psycopg.connect(host=host, port=int(port), user="postgres", password="bench", dbname=dbname, autocommit=True)
    want = kd.expectation("postgresql", durability)["synchronous_commit"]
    got = cx.execute("SHOW synchronous_commit").fetchone()[0]
    if got != want:
        raise RuntimeError(
            f"a PostgreSQL client asked for synchronous_commit={want} for class {durability} and read back {got}"
        )
    return PGSession(cx)


class PGSession(SQLSession):
    PH = "%s"
    PAGE = 5000

    def all_rows(self):
        last = ""
        while True:
            rows = self._run(
                f"SELECT {data.KEY_COLUMN}, {self.COLS} FROM {data.TABLE} WHERE {data.KEY_COLUMN} > %s ORDER BY {data.KEY_COLUMN} LIMIT {self.PAGE}",
                (last,),
            ).fetchall()
            for r in rows:
                yield r[0], dict(zip(data.FIELDS, r[1:]))
            if len(rows) < self.PAGE:
                return
            last = rows[-1][0]


class KVPostgres(KVMixin, tl.PostgresEngine):
    """PostgreSQL in a container (`tl.PG_IMAGE`, pinned by digest), the keyed table `usertable(ycsb_key text PRIMARY KEY, field0 ... field9)` of YCSB's JDBC binding, SQL through psycopg,
    one connection per client process. The key column has the `C` collation, so that the ordered range read is byte order, the order of the oracle's keys (the image's default
    collation is a locale's). `synchronous_commit` of the class is a server flag at the start of the container (one container per run on a clone of the loaded volume), read
    back with `SHOW` through the engine's connection and by every client through its own; `fsync` stays on at both classes (design 6.6)."""

    name = "postgresql"
    klass = "served"
    DBNAME = PG_DB
    IMAGE = tl.PG_IMAGE  # `unavailable_reason` wants it on the host: the smoke job pulls the digest first (`adapter_ci.py` reads this attribute)
    MULTI_PROCESS_WRITERS = True
    TABLE_DDL = f'CREATE TABLE {data.TABLE} ({data.KEY_COLUMN} TEXT COLLATE "C" PRIMARY KEY, {", ".join(f + " TEXT" for f in data.FIELDS)})'
    INGEST_PATH = "`COPY FROM STDIN` (PostgreSQL's documented bulk-load path), the primary key built by the table's own index during the load"
    CLASS_SETTINGS = {
        kd.CLASSES[0]: {"synchronous_commit": "off", "fsync": "on", "wal_writer_delay": "200ms"},
        kd.CLASSES[1]: {"synchronous_commit": "on", "fsync": "on"},
    }

    def __init__(self, cpus="0-5", mem_gb=6, durability=kd.DEFAULT_CLASS):
        kd.init_engine(self, cpus, mem_gb, durability)
        self.cname = self.run_vol = None

    @classmethod
    def unavailable_reason(cls):
        if importlib.util.find_spec("psycopg") is None:
            return "the psycopg package is not installed in this environment"
        if not shutil.which("docker"):
            return "docker is not available"
        r = subprocess.run(["docker", "image", "inspect", cls.IMAGE], capture_output=True, text=True)
        return None if r.returncode == 0 else f"the image {cls.IMAGE} is not present (docker pull it)"

    def index_plan(self):
        return [f'{data.TABLE}({data.KEY_COLUMN}) primary key (COLLATE "C")']

    def load(self, data_dir, store):
        import psycopg

        spec = read_spec(data_dir)
        os.makedirs(store, exist_ok=True)
        vol = f"kv_pg_golden_{tl.uuid.uuid4().hex[:8]}"
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, vol)
        t0, n = time.time(), 0
        cx = self._start(
            vol, None, ("-c", f"synchronous_commit={self.CLASS_SETTINGS[self.durability]['synchronous_commit']}")
        )
        cx.execute(f"CREATE DATABASE {self.DBNAME}")
        cx.close()
        cx = psycopg.connect(
            host="127.0.0.1", port=self.port, user="postgres", password="bench", dbname=self.DBNAME, autocommit=True
        )
        cx.execute(self.TABLE_DDL)
        with cx.cursor() as cur, cur.copy(f"COPY {data.TABLE} FROM STDIN") as cp:
            for _, k, v in data.iter_records(spec["recordcount"]):
                cp.write_row((k, *v))
                n += 1
        cx.execute("ANALYZE")
        cx.execute("CHECKPOINT")
        s = PGSession(cx)
        stored = int(cx.execute(f"SELECT count(*) FROM {data.TABLE}").fetchone()[0])
        if stored != n:
            raise SystemExit(f"{data.TABLE}: stored {stored} of {n} records, the load lost records")
        dig = data.table_digest((k, [r[f] for f in data.FIELDS]) for k, r in s.all_rows())
        read_back = cx.execute("SHOW synchronous_commit").fetchone()[0]
        cx.close()
        tl._sh("docker", "stop", "-t", "120", self.cname)
        tl.remove_container(self.cname, check=True)
        self.cname = None
        with open(os.path.join(store, "store.json"), "w") as fh:
            json.dump({"volume": vol, "image": tl.PG_IMAGE}, fh)
        return {
            "build_s": time.time() - t0,
            "rows": {data.TABLE: stored},
            "volume": vol,
            "indexes": self.index_plan(),
            "ingest_path": self.INGEST_PATH,
            "load_durability": {"requested": self.durability, "synchronous_commit": read_back},
            "digest": dig["digest"],
            "digest_rows": dig["rows"],
        }

    def expected_settings(self):
        sb, ec = self.memory_mb()
        return {
            **kd.expectation(self.name, self.durability),
            "shared_buffers": self._pg_size(sb),
            "effective_cache_size": self._pg_size(ec),
        }

    def client_spec(self):
        return pg_session, {
            "host": "127.0.0.1",
            "port": self.port,
            "dbname": self.DBNAME,
            "durability": self.durability,
        }

    def session(self):
        fn, kw = self.client_spec()
        return fn(**kw)

    def durability_fields(self):
        return KVMixin.durability_fields(self)

    def run_stats(self):
        return {**self.durability_fields(), **tl.PostgresEngine.run_stats(self), "ingest_path": self.INGEST_PATH}


# ---------------------------------------------------------------- MongoDB (a container; the collection `usertable`, the key as `_id`)

MONGO_IMAGE = os.environ.get(
    "KV_MONGO_IMAGE", "mongo@sha256:e5964383224061a512e9a886a4beaf6ed299f0237b7239dbf9876cbc7882910d"
)  # mongo:9.0.8, the pin of COMPARATORS.md (the document lanes' pin)
MONGO_DB = "kvbench"
MONGO_JOURNAL_MS = 100
MONGO_WRITE_CONCERN = {"bounded": {"w": 1, "j": False}, "strict": {"w": 1, "j": True}}


def mongo_session(port, durability=kd.DEFAULT_CLASS):
    """One client of MongoDB (pymongo), in the process that calls it. The collection handle carries the write concern of the class, and the client reads it back from the handle,
    so a client that did not get the class of its cell raises."""
    import pymongo
    from pymongo import WriteConcern

    cl = pymongo.MongoClient(f"mongodb://127.0.0.1:{int(port)}/?directConnection=true", serverSelectionTimeoutMS=60000)
    want = MONGO_WRITE_CONCERN[kd.require_class(durability)]
    coll = cl[MONGO_DB].get_collection(data.TABLE, write_concern=WriteConcern(**want))
    if coll.write_concern.document != want:
        raise RuntimeError(
            f"a MongoDB client asked for write concern {want} for class {durability} and read back {coll.write_concern.document}"
        )
    return MongoSession(cl, coll)


class MongoSession:
    """One client of MongoDB: one document per record, `_id` is the key (the `_id` index is the ordered index of the range read; strings compare by bytes without a collation)."""

    PAGE = 5000

    def __init__(self, cl, coll):
        self.cl, self.coll = cl, coll

    def read(self, key):
        return self.coll.find_one({"_id": key}, {"_id": 0})

    def update(self, key, fields):
        r = self.coll.update_one({"_id": key}, {"$set": dict(fields)})
        if r.matched_count != 1:
            raise RuntimeError(f"update of {key}: {r.matched_count} records matched")

    def insert(self, key, fields):
        self.coll.insert_one({"_id": key, **fields})

    def scan(self, start, n):
        return [
            (d["_id"], {f: d[f] for f in data.FIELDS})
            for d in self.coll.find({"_id": {"$gte": start}}).sort("_id", 1).limit(int(n))
        ]

    def rmw(self, key, field, text):
        rec = self.read(key)
        self.update(key, {field: text})
        return rec

    def all_rows(self):
        last = None
        while True:
            q = {} if last is None else {"_id": {"$gt": last}}
            docs = list(self.coll.find(q).sort("_id", 1).limit(self.PAGE))
            for d in docs:
                yield d["_id"], {f: d[f] for f in data.FIELDS}
            if len(docs) < self.PAGE:
                return
            last = docs[-1]["_id"]

    def close(self):
        self.cl.close()


class KVMongoDB(KVMixin, tl.Engine):
    """MongoDB 9.0.8 in a container (`MONGO_IMAGE`, pinned by digest), a standalone `mongod` (a key-value lane needs no transaction, so no replica set and no oplog write), the collection `usertable`
    with the key as `_id` and the ten fields as string fields, pymongo, one client per process. Load: `mongoimport`, the documented bulk loader of the pinned image. The class is
    the write concern of the collection handle (`{w: 1, j: false}` for `bounded`, `{w: 1, j: true}` for `strict`) with the journal interval fixed at 100 ms at the start of the
    server (design 6.6); both are read back, the write concern from the handle of the engine's client and of every session, the interval from `getParameter`. One container per run on
    a clone of the loaded volume."""

    name = "mongodb"
    klass = "served"
    IMAGE = MONGO_IMAGE
    MULTI_PROCESS_WRITERS = True
    INGEST_PATH = "`mongoimport` (database tools of the pinned image) streaming JSON lines into one collection, `_id` is the key, write concern {w: 1, j: false}"

    def __init__(self, cpus="0-5", mem_gb=6, durability=kd.DEFAULT_CLASS):
        kd.init_engine(self, cpus, mem_gb, durability)
        self.cname = self.run_vol = self.port = self.cl = self.coll = None

    @classmethod
    def unavailable_reason(cls):
        if importlib.util.find_spec("pymongo") is None:
            return "the pymongo package is not installed in this environment"
        if not shutil.which("docker"):
            return "docker is not available"
        r = subprocess.run(["docker", "image", "inspect", cls.IMAGE], capture_output=True, text=True)
        return None if r.returncode == 0 else f"the image {cls.IMAGE} is not present (docker pull it)"

    def index_plan(self):
        return [f"{data.KEY_COLUMN} is `_id`, the collection's own unique index (no second index)"]

    def cache_gb(self):
        """The WiredTiger cache of the cell: the vendor's default proportion of the budget (50 percent of the memory minus 1 GB, at least 0.25 GB)."""
        return max(0.25, round(0.5 * (self.mem_gb - 1), 3))

    def _start(self, volume):
        import uuid

        cname = f"kv-mongo-{uuid.uuid4().hex[:10]}"
        args = [
            "docker",
            "run",
            *tl.JOB_LABEL,
            "-d",
            "--name",
            cname,
            "--label",
            tl.LABEL,
            "--label",
            tl.RUN_LABEL,
            "--cpuset-cpus",
            self.cpus,
            "--cpus",
            str(tl.cores_of(self.cpus)),
            "--memory",
            tl.docker_memory(self.mem_gb),
            "-v",
            f"{volume}:/data/db",
            "--tmpfs",
            "/data/configdb",
            "-p",
            "127.0.0.1::27017",
            self.IMAGE,
            "mongod",
            "--bind_ip_all",
            "--nounixsocket",
            "--wiredTigerCacheSizeGB",
            str(self.cache_gb()),
            "--journalCommitInterval",
            str(MONGO_JOURNAL_MS),
        ]
        r = subprocess.run(args, capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError("docker run failed: " + r.stderr.strip()[:300])
        self.cname = cname
        self.port = int(tl._sh("docker", "port", cname, "27017/tcp").stdout.split()[0].split(":")[-1])
        import pymongo

        cl = pymongo.MongoClient(
            f"mongodb://127.0.0.1:{self.port}/?directConnection=true", serverSelectionTimeoutMS=3000
        )
        deadline = time.time() + 180
        while True:
            try:
                cl.admin.command("ping")
                return cl
            except pymongo.errors.PyMongoError:
                if time.time() > deadline:
                    raise RuntimeError(
                        "mongod did not start: "
                        + tl._sh("docker", "logs", "--tail", "5", cname, check=False).stderr[-300:]
                    )
                time.sleep(0.5)

    def load(self, data_dir, store):
        import uuid

        spec = read_spec(data_dir)
        os.makedirs(store, exist_ok=True)
        vol = f"kv_mongo_golden_{uuid.uuid4().hex[:8]}"
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, vol)
        t0, ok = time.time(), False
        cl = self._start(vol)
        try:
            tool = tl._sh("docker", "exec", self.cname, "mongoimport", "--version").stdout.splitlines()[0].strip()
            log = open(os.path.join(store, "mongoimport.log"), "wb")
            p = subprocess.Popen(
                [
                    "docker",
                    "exec",
                    "-i",
                    self.cname,
                    "mongoimport",
                    "--db",
                    MONGO_DB,
                    "--collection",
                    data.TABLE,
                    "--numInsertionWorkers",
                    "1",
                    "--writeConcern",
                    "{w: 1, j: false}",
                ],
                stdin=subprocess.PIPE,
                stdout=log,
                stderr=subprocess.STDOUT,
            )
            n = 0
            for _, k, v in data.iter_records(spec["recordcount"]):
                p.stdin.write((json.dumps({"_id": k, **dict(zip(data.FIELDS, v))}) + "\n").encode())
                n += 1
            p.stdin.close()
            rc = p.wait()
            log.close()
            if rc:
                raise SystemExit(f"mongoimport failed (exit {rc}), see {os.path.join(store, 'mongoimport.log')}")
            stored = cl[MONGO_DB][data.TABLE].count_documents({})
            if stored != n:
                raise SystemExit(f"{data.TABLE}: stored {stored} of {n} records, the load lost records")
            s = MongoSession(cl, cl[MONGO_DB][data.TABLE])
            dig = data.table_digest((k, [r[f] for f in data.FIELDS]) for k, r in s.all_rows())
            version = cl.server_info()["version"]
            cl.close()
            tl._sh("docker", "stop", "-t", "300", self.cname)
            tl.remove_container(self.cname, check=True)
            self.cname = None
            ok = True
        finally:
            if not ok:
                if self.cname:
                    tl.remove_container(self.cname, check=False)
                tl._sh("docker", "volume", "rm", "-f", vol, check=False)
        with open(os.path.join(store, "store.json"), "w") as fh:
            json.dump({"volume": vol, "image": self.IMAGE}, fh)
        return {
            "build_s": time.time() - t0,
            "rows": {data.TABLE: stored},
            "volume": vol,
            "indexes": self.index_plan(),
            "ingest_path": f"{self.INGEST_PATH} ({tool})",
            "server_version": version,
            "load_durability": {
                "requested": self.durability,
                "write_concern": "{w: 1, j: false} of mongoimport at both classes (the load is untimed)",
            },
            "digest": dig["digest"],
            "digest_rows": dig["rows"],
        }

    def open(self, store, run_dir, writable):
        import uuid

        with open(os.path.join(store, "store.json")) as fh:
            vol = json.load(fh)["volume"]
        self.run_vol = f"kv_mongo_run_{uuid.uuid4().hex[:10]}"
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, self.run_vol)
        r = subprocess.run(
            [
                "docker",
                "run",
                *tl.JOB_LABEL,
                "--rm",
                "--label",
                tl.LABEL,
                "--label",
                tl.RUN_LABEL,
                "--entrypoint",
                "cp",
                "-v",
                f"{vol}:/from:ro",
                "-v",
                f"{self.run_vol}:/to",
                self.IMAGE,
                "-a",
                "/from/.",
                "/to/",
            ],
            capture_output=True,
            text=True,
        )
        if r.returncode:
            self.clone_failed(r)
        self.cl = self._start(self.run_vol)
        self.coll = self.session().coll
        self.cx = self.coll
        self.writable = writable

    def close(self):
        try:
            if self.cl is not None:
                self.cl.close()
        finally:
            self.cl = self.coll = self.cx = None
            if self.cname:
                tl.remove_container(self.cname, check=False)
                self.cname = None
            if self.run_vol:
                tl._sh("docker", "volume", "rm", "-f", self.run_vol, check=False)
                self.run_vol = None

    def version(self):
        return "mongodb " + self.cl.server_info()["version"] + " image " + self.IMAGE.split("@")[-1][:19]

    def settings(self):
        """Asked from the running server and from the collection handle that the engine's own client uses, never assumed."""
        wc = MONGO_WRITE_CONCERN[self.durability]
        got = self.coll.write_concern.document
        ss = self.cl.admin.command("serverStatus")
        return {
            "write_concern_w": got.get("w"),
            "write_concern_j": got.get("j"),
            "journalCommitInterval": self.cl.admin.command({"getParameter": 1, "journalCommitInterval": 1})[
                "journalCommitInterval"
            ],
            "wiredTigerCacheSizeGB": round(ss["wiredTiger"]["cache"]["maximum bytes configured"] / 2**30, 3),
            "storage_engine": ss["storageEngine"]["name"],
            "replica_set": self.cl.admin.command("hello").get("setName"),
            "write_concern_asked": wc,
        }

    def expected_settings(self):
        wc = MONGO_WRITE_CONCERN[self.durability]
        return {
            "write_concern_w": wc["w"],
            "write_concern_j": wc["j"],
            "journalCommitInterval": MONGO_JOURNAL_MS,
            "wiredTigerCacheSizeGB": self.cache_gb(),
        }

    def client_spec(self):
        return mongo_session, {"port": self.port, "durability": self.durability}

    def session(self):
        return mongo_session(self.port, self.durability)

    def count(self):
        s = self.session()
        try:
            return int(s.coll.count_documents({}))
        finally:
            s.close()

    run_stats_cgroup = tl.PostgresEngine.run_stats

    def run_stats(self):
        return {**self.durability_fields(), **self.run_stats_cgroup(), "ingest_path": self.INGEST_PATH}

    def is_syntax_error(self, exc):
        return getattr(exc, "code", None) in (
            2,
            9,
            168,
            40324,
        )  # BadValue, FailedToParse, InvalidPipelineOperator, an unrecognized pipeline stage


# ---------------------------------------------------------------- SurrealDB (a container; the schemaless table `usertable`, the key is the record id)

SURREAL_IMAGE = os.environ.get(
    "KV_SURREALDB_IMAGE", "surrealdb/surrealdb@sha256:516880cf27ee605f026cbd4f9381d154bc6d7c46a7d1d128205c9686ef234ff3"
)  # v3.2.6, the document lanes' pin
SURREAL_NS, SURREAL_DB = "bench", "kv"
SURREAL_SYNC = {"bounded": "1s", "strict": "every"}  # the RocksDB path option `sync` of `surreal start` (design 6.6)
SURREAL_NONROOT = "65532:65532"  # the user the image runs as; a new volume is owned by root
SURREAL_CONFLICT_MARKS = (
    "transaction conflict",
    "try again",
)  # the storage layer's retryable write conflict, the statement was rolled back
SURREAL_KEY = re.compile(
    r"^[A-Za-z0-9_]+$"
)  # the keys of the lane; the record range of `scan` has the key in the statement text, so it is checked


def surreal_connect(url):
    """The served connection every lane opens (`surreal_common.served_client`: no client keepalive, one reconnect of a dropped socket, DECISIONS #91)."""
    exp = os.path.dirname(HERE)
    if exp not in sys.path:
        sys.path.append(exp)
    import surreal_common

    return surreal_common.served_client(
        url=url, ns=SURREAL_NS, db=SURREAL_DB, reply_timeout_s=surreal_common.REPLY_TIMEOUT_S
    )


def surreal_session(url):
    return SurrealSession(surreal_connect(url))


class SurrealSession:
    """One client of SurrealDB over its WebSocket RPC. One record per key: the record id `usertable:<key>`, the ten fields as stored fields. Every statement takes its values as `$` variables;
    `scan` is the record range `usertable:<start>..`, the ordered read by id of the key-value store under the table (the key is in the statement text, so it is checked against the lane's alphabet).
    A write the storage layer rejected as a retryable conflict is sent again (the statement was rolled back)."""

    COLS = ", ".join(data.FIELDS)
    PAGE = 5000

    def __init__(self, cx):
        self.cx = cx

    def rid(self, key):
        from surrealdb import RecordID

        return RecordID(data.TABLE, key)

    def _q(self, sql, vars=None):
        for attempt in range(100):
            try:
                return self.cx.query(sql, vars).execute()[-1]
            except Exception as e:  # noqa: BLE001
                t = f"{type(e).__name__}: {e}".lower()
                if not all(m in t for m in SURREAL_CONFLICT_MARKS) or attempt == 99:
                    raise
                time.sleep(0.0005 * (attempt + 1))

    def read(self, key):
        r = self._q(f"SELECT {self.COLS} FROM $rid", {"rid": self.rid(key)})
        return {f: r[0][f] for f in data.FIELDS} if r else None

    def update(self, key, fields):
        names = tuple(fields)
        self._q(
            f"UPDATE $rid SET {', '.join(f'{f} = ${f}' for f in names)} RETURN NONE",
            {"rid": self.rid(key), **{f: fields[f] for f in names}},
        )

    def insert(self, key, fields):
        self._q(
            "CREATE $rid CONTENT $doc RETURN NONE", {"rid": self.rid(key), "doc": {f: fields[f] for f in data.FIELDS}}
        )

    def _range(self, start, n, after=False):
        if not SURREAL_KEY.match(start or "a"):
            raise ValueError(f"the key {start!r} is outside the lane's alphabet; the record range cannot take it")
        lo = f"{data.TABLE}:\u27e8{start}\u27e9{'>' if after else ''}.." if start else f"{data.TABLE}:.."
        rows = self._q(f"SELECT id, {self.COLS} FROM {lo} LIMIT {int(n)}")
        return [(r["id"].id if hasattr(r["id"], "id") else r["id"], {f: r[f] for f in data.FIELDS}) for r in rows]

    def scan(self, start, n):
        return self._range(start, n)

    def scan_where(self, start, n):
        rows = self._q(
            f"SELECT id, {self.COLS} FROM {data.TABLE} WHERE id >= $rid ORDER BY id LIMIT {int(n)}",
            {"rid": self.rid(start)},
        )
        return [(r["id"].id, {f: r[f] for f in data.FIELDS}) for r in rows]

    def rmw(self, key, field, text):
        rec = self.read(key)
        self.update(key, {field: text})
        return rec

    def all_rows(self):
        rows = self._range("", self.PAGE)
        while rows:
            yield from rows
            if len(rows) < self.PAGE:
                return
            rows = self._range(rows[-1][0], self.PAGE, after=True)

    def count(self):
        r = self._q(f"SELECT count() AS n FROM {data.TABLE} GROUP ALL")
        return int(r[0]["n"]) if r else 0

    def close(self):
        try:
            self.cx.close()
        except Exception:
            pass


class KVSurrealDB(KVMixin, tl.Engine):
    """SurrealDB v3.2.6 served from a container (`SURREAL_IMAGE`, pinned by digest, the document lanes' pin) on RocksDB, the schemaless table `usertable` with the key as the record id, the
    ten fields as stored fields, SurrealQL over the WebSocket RPC, one connection per client process. Load: the bulk form of `INSERT INTO usertable $docs RETURN NONE`, 1,000 records per
    statement. The class is the RocksDB path option `sync` of `surreal start`: `1s` (a background flush of the write-ahead log every second) for `bounded`, `every` (a sync at every
    commit) for `strict`; both are read back from the server's startup log (`Sync mode: ...`, `Background write-ahead-log flushing: enabled (interval=...)`). One container per run on a
    clone of the loaded volume."""

    name = "surrealdb"
    klass = "served"
    IMAGE = SURREAL_IMAGE
    FORMS = {"scan": ["scan", "scan_where"]}
    MULTI_PROCESS_WRITERS = True
    LOAD_BATCH = 1000
    CLASS_SETTINGS = {
        "bounded": {"sync_mode": "background syncing on interval", "wal_flush_interval_ms": 1000},
        "strict": {"sync_mode": "every transaction commit"},
    }
    INGEST_PATH = f"`INSERT INTO usertable $docs RETURN NONE`, {LOAD_BATCH} records per statement over the WebSocket RPC (the bulk form of INSERT); no index is defined (the key is the record id)"

    def __init__(self, cpus="0-5", mem_gb=6, durability=kd.DEFAULT_CLASS):
        kd.init_engine(self, cpus, mem_gb, durability)
        self.cname = self.run_vol = self.port = None

    @classmethod
    def unavailable_reason(cls):
        if importlib.util.find_spec("surrealdb") is None:
            return "the surrealdb package is not installed in this environment"
        if not shutil.which("docker"):
            return "docker is not available"
        r = subprocess.run(["docker", "image", "inspect", cls.IMAGE], capture_output=True, text=True)
        return None if r.returncode == 0 else f"the image {cls.IMAGE} is not present (docker pull it)"

    def index_plan(self):
        return [
            f"{data.TABLE}: the key is the record id (the primary key; the range read is the record range `{data.TABLE}:<start>..`)"
        ]

    def _log(self):
        r = tl._sh("docker", "logs", self.cname, check=False)
        return (r.stdout or "") + (r.stderr or "")

    def _start(self, volume):
        import uuid

        cname = f"kv-sdb-{uuid.uuid4().hex[:10]}"
        path = f"rocksdb:/store/db?sync={SURREAL_SYNC[self.durability]}"
        args = [
            "docker",
            "run",
            *tl.JOB_LABEL,
            "-d",
            "--name",
            cname,
            "--label",
            tl.LABEL,
            "--label",
            tl.RUN_LABEL,
            "--cpuset-cpus",
            self.cpus,
            "--cpus",
            str(tl.cores_of(self.cpus)),
            "--memory",
            tl.docker_memory(self.mem_gb),
            "-v",
            f"{volume}:/store",
            "-p",
            "127.0.0.1::8000",
            self.IMAGE,
            "start",
            "--user",
            "root",
            "--pass",
            "root",
            "--log",
            "info",
            "--no-banner",
            path,
        ]
        r = subprocess.run(args, capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError("docker run failed: " + r.stderr.strip()[:300])
        self.cname = cname
        self.port = int(tl._sh("docker", "port", cname, "8000/tcp").stdout.split("\n")[0].split(":")[-1].strip())
        deadline = time.time() + 180
        while True:
            try:
                self.cx = surreal_connect(f"ws://127.0.0.1:{self.port}/rpc")
                return
            except Exception:
                state = tl._sh("docker", "inspect", "-f", "{{.State.Running}}", cname, check=False).stdout.strip()
                if state != "true" or time.time() > deadline:
                    raise RuntimeError("surrealdb did not start: " + self._log()[-400:])
                time.sleep(0.5)

    def _prepare_volume(self, vol):
        """A new volume is owned by root and the server runs as `nonroot`: give it to that user (the PostgreSQL image of the harness supplies `chown` and `cp`)."""
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, vol)
        tl._sh(
            "docker",
            "run",
            *tl.JOB_LABEL,
            "--rm",
            "--label",
            tl.RUN_LABEL,
            "--entrypoint",
            "chown",
            "-v",
            f"{vol}:/d",
            tl.PG_IMAGE,
            SURREAL_NONROOT,
            "/d",
        )

    def load(self, data_dir, store):
        import uuid

        spec = read_spec(data_dir)
        os.makedirs(store, exist_ok=True)
        vol = f"kv_sdb_golden_{uuid.uuid4().hex[:8]}"
        self._prepare_volume(vol)
        t0, n, ok = time.time(), 0, False
        try:
            self._start(vol)
            s = SurrealSession(self.cx)
            batch = []
            for _, k, v in data.iter_records(spec["recordcount"]):
                batch.append({"id": s.rid(k), **dict(zip(data.FIELDS, v))})
                n += 1
                if len(batch) >= self.LOAD_BATCH:
                    s._q(f"INSERT INTO {data.TABLE} $docs RETURN NONE", {"docs": batch})
                    batch = []
            if batch:
                s._q(f"INSERT INTO {data.TABLE} $docs RETURN NONE", {"docs": batch})
            stored = s.count()
            if stored != n:
                raise SystemExit(f"{data.TABLE}: stored {stored} of {n} records, the load lost records")
            dig = data.table_digest((k, [r[f] for f in data.FIELDS]) for k, r in s.all_rows())
            back = self.settings()
            s.close()
            self.cx = None
            tl._sh("docker", "stop", "-t", "120", self.cname)
            tl.remove_container(self.cname, check=True)
            self.cname = None
            ok = True
        finally:
            if not ok:
                if self.cname:
                    tl.remove_container(self.cname, check=False)
                    self.cname = None
                tl._sh("docker", "volume", "rm", "-f", vol, check=False)
        with open(os.path.join(store, "store.json"), "w") as fh:
            json.dump({"volume": vol, "image": self.IMAGE}, fh)
        return {
            "build_s": time.time() - t0,
            "rows": {data.TABLE: stored},
            "volume": vol,
            "indexes": self.index_plan(),
            "ingest_path": self.INGEST_PATH,
            "load_durability": {
                "requested": self.durability,
                "sync": SURREAL_SYNC[self.durability],
                "sync_mode": back.get("sync_mode"),
            },
            "digest": dig["digest"],
            "digest_rows": dig["rows"],
        }

    def open(self, store, run_dir, writable):
        import uuid

        with open(os.path.join(store, "store.json")) as fh:
            vol = json.load(fh)["volume"]
        self.run_vol = f"kv_sdb_run_{uuid.uuid4().hex[:10]}"
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, self.run_vol)
        r = subprocess.run(
            [
                "docker",
                "run",
                *tl.JOB_LABEL,
                "--rm",
                "--label",
                tl.LABEL,
                "--label",
                tl.RUN_LABEL,
                "--entrypoint",
                "cp",
                "-v",
                f"{vol}:/from:ro",
                "-v",
                f"{self.run_vol}:/to",
                tl.PG_IMAGE,
                "-a",
                "/from/.",
                "/to/",
            ],
            capture_output=True,
            text=True,
        )
        if r.returncode:
            self.clone_failed(r)
        self._start(self.run_vol)
        self.writable = writable

    def close(self):
        try:
            if self.cx is not None:
                SurrealSession(self.cx).close()
        finally:
            self.cx = None
            if self.cname:
                tl.remove_container(self.cname, check=False)
                self.cname = None
            if self.run_vol:
                tl._sh("docker", "volume", "rm", "-f", self.run_vol, check=False)
                self.run_vol = None

    def version(self):
        return (
            "surrealdb " + str(self.cx.version()).replace("surrealdb-", "") + " image " + self.IMAGE.split("@")[-1][:19]
        )

    def settings(self):
        """Read back from the server's startup log, never assumed."""
        log = self._log()
        out = {}
        m = re.search(r"Sync mode: ([^\r\n]+)", log)
        out["sync_mode"] = m.group(1).strip() if m else None
        m = re.search(r"Background write-ahead-log flushing: enabled \(interval=(\d+)ms\)", log)
        out["wal_flush_interval_ms"] = int(m.group(1)) if m else None
        return out

    def expected_settings(self):
        return kd.expectation(self.name, self.durability)

    def client_spec(self):
        return surreal_session, {"url": f"ws://127.0.0.1:{self.port}/rpc"}

    def session(self):
        return SurrealSession(surreal_connect(f"ws://127.0.0.1:{self.port}/rpc"))

    def count(self):
        return SurrealSession(self.cx).count()

    run_stats_cgroup = tl.PostgresEngine.run_stats

    def run_stats(self):
        return {**self.durability_fields(), **self.run_stats_cgroup(), "ingest_path": self.INGEST_PATH}

    def is_syntax_error(self, exc):
        t = f"{type(exc).__name__}: {exc}"
        return "Parse error" in t or "Invalid function/constant path" in t


# ---------------------------------------------------------------- ArangoDB (a container; the collection `usertable`, the key is `_key`)

ARANGO_IMAGE = os.environ.get(
    "KV_ARANGODB_IMAGE", "arangodb@sha256:b3a7b110e12770ea9558e125b34d672703daf2473bdad5447f026364cb338899"
)  # 3.12.14, the document lanes' pin
ARANGO_PASSWORD = "dbbenchpass"  # the image's own ARANGO_ROOT_PASSWORD, as in every other ArangoDB arm of the harness
ARANGO_DB = "kvbench"
ARANGO_SYNC = {"bounded": False, "strict": True}  # `waitForSync` of the collection (design 6.6)
ARANGO_SYNC_INTERVAL_MS = 100  # `rocksdb.sync-interval`, the server default, read back and not set


def arango_cpu_count(spec):
    """Number of cpus in a cpuset string such as `12-15` or `0,2-3`."""
    n = 0
    for part in spec.split(","):
        lo, _, hi = part.partition("-")
        n += int(hi or lo) - int(lo) + 1
    return n


def arango_session(port, durability=kd.DEFAULT_CLASS):
    """One client of ArangoDB (python-arango, an HTTP client), in the process that calls it. The class is the `waitForSync` property of the collection; the client reads it back from the
    server, so a client whose collection does not have the class of its cell raises."""
    from arango import ArangoClient

    client = ArangoClient(hosts=f"http://127.0.0.1:{int(port)}", request_timeout=None)
    db = client.db(ARANGO_DB, username="root", password=ARANGO_PASSWORD, verify=True)
    col = db.collection(data.TABLE)
    want = ARANGO_SYNC[kd.require_class(durability)]
    got = bool(col.properties().get("sync"))
    if got != want:
        client.close()
        raise RuntimeError(
            f"an ArangoDB client asked for waitForSync={want} for class {durability} and read back {got}"
        )
    return ArangoSession(client, db, col)


class _SharedSurrealSession(SurrealSession):
    """A client thread of the embedded engine: the one in-process client is shared, and a thread closing its session does not close it (the engine's `close` does)."""

    def close(self):
        pass


class KVSurrealEmbedded(KVSurrealDB):
    """SurrealDB embedded (humemai/mmdbbench#788): the vendor's Python SDK `surrealdb[embedded]` opens the SurrealKV disk store in the process (`surrealkv://<dir>?sync=...`). The same schemaless table
    `usertable` with the key as the record id, the ten fields as stored fields, the same SurrealQL statements (`SurrealSession`) and the same bulk insert of 1,000 records per statement as the served
    class, which this class inherits; only the store and the client differ. Class `bounded`: the store path option `sync=1s`; `strict`: `sync=every`, read back from the path the store opened with
    (design 6.6). A store is locked by the process that opens it, so the clients are threads of one process sharing the one client, as the ArcadeDB embedded class does. A run works on a copy of the loaded store.

    KNOWN LIMIT (CodeRabbit, not fixed here): on GIL-enabled Python the SDK's synchronous `execute` holds the GIL while it waits for the database, so client threads do not overlap their calls
    and the 8 and 32 client cells measure a serialized path. Read those cells as such until a form that overlaps calls exists."""

    name = "surrealdb_embedded"
    klass = "in-process"
    OWN_JOB = True
    EXTRA_DEPS = ["surrealdb[embedded]==3.0.0"]
    CLIENT_MODE = "threads"
    MULTI_PROCESS_WRITERS = False
    DIRNAME = "surrealkv"
    CLASS_SETTINGS = {"bounded": {"sync": "1s"}, "strict": {"sync": "every"}}
    INGEST_PATH = f"`INSERT INTO usertable $docs RETURN NONE`, {KVSurrealDB.LOAD_BATCH} records per statement through the in-process SDK on the SurrealKV store (the bulk form of INSERT); no index is defined (the key is the record id)"

    @classmethod
    def unavailable_reason(cls):
        import importlib.metadata as md

        try:
            md.version(
                "surrealdb-embedded"
            )  # the native engine is a separate distribution (`surrealdb[embedded]`); the client alone cannot open `surrealkv://`
        except md.PackageNotFoundError:
            return "the surrealdb-embedded package is not installed in this environment (install `surrealdb[embedded]`)"
        return None

    def __init__(self, cpus="0-5", mem_gb=6, durability=kd.DEFAULT_CLASS):
        kd.init_engine(self, cpus, mem_gb, durability)
        self.cx = None

    def _open_store(self, path):
        exp = os.path.dirname(HERE)
        if exp not in sys.path:
            sys.path.append(exp)
        import surreal_common
        from surrealdb import Surreal

        self._opened_url = surreal_common.with_sync("surrealkv://" + path, self.durability)
        self.cx = Surreal(self._opened_url)
        self.cx.use(SURREAL_NS, SURREAL_DB)

    def load(self, data_dir, store):
        spec = read_spec(data_dir)
        os.makedirs(store, exist_ok=True)
        path = os.path.join(store, self.DIRNAME)
        shutil.rmtree(path, ignore_errors=True)
        t0, n = time.time(), 0
        self._open_store(path)
        s = SurrealSession(self.cx)
        batch = []
        for _, k, v in data.iter_records(spec["recordcount"]):
            batch.append({"id": s.rid(k), **dict(zip(data.FIELDS, v))})
            n += 1
            if len(batch) >= self.LOAD_BATCH:
                s._q(f"INSERT INTO {data.TABLE} $docs RETURN NONE", {"docs": batch})
                batch = []
        if batch:
            s._q(f"INSERT INTO {data.TABLE} $docs RETURN NONE", {"docs": batch})
        stored = s.count()
        if stored != n:
            raise SystemExit(f"{data.TABLE}: stored {stored} of {n} records, the load lost records")
        dig = data.table_digest((k, [r[f] for f in data.FIELDS]) for k, r in s.all_rows())
        back = self.settings()
        self.close()
        size = sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(path) for f in fs)
        return {
            "build_s": time.time() - t0,
            "rows": {data.TABLE: stored},
            "store_bytes": size,
            "indexes": self.index_plan(),
            "ingest_path": self.INGEST_PATH,
            "load_durability": {"requested": self.durability, "sync": back["sync"]},
            "digest": dig["digest"],
            "digest_rows": dig["rows"],
        }

    def open(self, store, run_dir, writable):
        os.makedirs(run_dir, exist_ok=True)
        dst = os.path.join(run_dir, self.DIRNAME)
        shutil.rmtree(dst, ignore_errors=True)
        shutil.copytree(
            os.path.join(store, self.DIRNAME), dst
        )  # a SurrealKV store is locked by the process that opens it: every run has its own copy
        self._open_store(dst)
        self.writable = writable

    def close(self):
        if self.cx is not None:
            try:
                self.cx.close()
            except Exception:
                pass
            self.cx = None

    def version(self):
        exp = os.path.dirname(HERE)
        if exp not in sys.path:
            sys.path.append(exp)
        import surreal_common

        return surreal_common.engine_stamp(self.cx)

    def settings(self):
        """The `sync` option of the path the store opened with: the one place the engine has it (design 6.6)."""
        import surreal_common

        return {"sync": surreal_common.sync_of(self._opened_url)}

    def client_spec(self):
        raise NotImplementedError("the embedded engine's clients are threads of the process that holds the store")

    def session(self):
        return _SharedSurrealSession(self.cx)

    def run_stats(self):
        return {
            **self.durability_fields(),
            "ingest_path": self.INGEST_PATH,
        }  # in the process: no container to read a cgroup from


class ArangoSession:
    """One client of ArangoDB: one document per record, `_key` is the key (the primary index is the ordered index of the range read; the engine's own `_key`, `_id` and `_rev` are not returned).
    `scan` is an AQL range on `_key` with a sort and a limit, which the optimizer serves from the primary index (the plan is checked by `plan_of_scan`)."""

    PAGE = 5000
    SCAN_AQL = f"FOR d IN {data.TABLE} FILTER d._key >= @start SORT d._key LIMIT @n RETURN d"

    def __init__(self, client, db, col):
        self.client, self.db, self.col = client, db, col

    @staticmethod
    def fields_of(d):
        return {f: d[f] for f in data.FIELDS}

    def read(self, key):
        d = self.col.get(key)
        return None if d is None else self.fields_of(d)

    def update(self, key, fields):
        self.col.update({"_key": key, **dict(fields)}, silent=True)

    def insert(self, key, fields):
        self.col.insert({"_key": key, **{f: fields[f] for f in data.FIELDS}}, silent=True)

    def scan(self, start, n):
        return [
            (d["_key"], self.fields_of(d))
            for d in self.db.aql.execute(self.SCAN_AQL, bind_vars={"start": start, "n": int(n)})
        ]

    def scan_index(self, start, n):
        """The second form: the same range with the index named in the query as a hint (`OPTIONS {indexHint: "primary"}`)."""
        q = f"FOR d IN {data.TABLE} OPTIONS {{indexHint: 'primary', forceIndexHint: true}} FILTER d._key >= @start SORT d._key LIMIT @n RETURN d"
        return [(d["_key"], self.fields_of(d)) for d in self.db.aql.execute(q, bind_vars={"start": start, "n": int(n)})]

    def plan_of_scan(self):
        """The nodes of the optimizer's plan of the range read: the index it uses and whether it scans the collection."""
        plan = self.db.aql.explain(self.SCAN_AQL, bind_vars={"start": "user0", "n": 10})
        plan = plan[0] if isinstance(plan, list) else plan
        nodes = plan["nodes"]
        return {
            "indexes": [i["type"] for n in nodes if n["type"] == "IndexNode" for i in n["indexes"]],
            "scan": any(n["type"] == "EnumerateCollectionNode" for n in nodes),
            "sort": any(n["type"] == "SortNode" for n in nodes),
        }

    def rmw(self, key, field, text):
        rec = self.read(key)
        self.update(key, {field: text})
        return rec

    def all_rows(self):
        last = ""
        while True:
            docs = list(
                self.db.aql.execute(self.SCAN_AQL.replace(">=", ">"), bind_vars={"start": last, "n": self.PAGE})
            )
            for d in docs:
                yield d["_key"], self.fields_of(d)
            if len(docs) < self.PAGE:
                return
            last = docs[-1]["_key"]

    def count(self):
        return int(self.col.count())

    def close(self):
        try:
            self.client.close()
        except Exception:
            pass


class KVArangoDB(KVMixin, tl.Engine):
    """ArangoDB 3.12.14 in a container (`ARANGO_IMAGE`, pinned by digest, the document lanes' pin), the collection `usertable` with the key as `_key` and the ten fields as string attributes,
    python-arango (an HTTP client), one client per process. Load: the server's import endpoint (`POST /_api/import`, the one `arangoimport` uses) through `import_bulk`, batches of 5,000 records,
    `waitForSync=false`, no index but the primary one. The class is the `waitForSync` property of the collection (`false` for `bounded`, `true` for `strict`) with `rocksdb.sync-interval` at its default
    of 100 ms; the property is read back from the server by the engine and by every client, the interval from `/_admin/options`. One container per run on a clone of the loaded volume, the memory
    budget of the cell given to the server through its documented override variable (as the document lanes do)."""

    name = "arangodb"
    klass = "served"
    IMAGE = ARANGO_IMAGE
    FORMS = {"scan": ["scan", "scan_index"]}
    MULTI_PROCESS_WRITERS = True
    LOAD_BATCH = 5000
    INGEST_PATH = f"`POST /_api/import` (the endpoint `arangoimport` uses) through `import_bulk`, batches of {LOAD_BATCH}, `waitForSync=false`, no index but the primary one"

    def __init__(self, cpus="0-5", mem_gb=6, durability=kd.DEFAULT_CLASS):
        kd.init_engine(self, cpus, mem_gb, durability)
        self.cname = self.run_vol = self.port = self.client = self.db = self.col = None

    @classmethod
    def unavailable_reason(cls):
        if importlib.util.find_spec("arango") is None:
            return "the python-arango package is not installed in this environment"
        if not shutil.which("docker"):
            return "docker is not available"
        r = subprocess.run(["docker", "image", "inspect", cls.IMAGE], capture_output=True, text=True)
        return None if r.returncode == 0 else f"the image {cls.IMAGE} is not present (docker pull it)"

    def index_plan(self):
        return [
            f"{data.TABLE}: the key is `_key`, the primary index (automatic, ordered in RocksDB; the range read uses it, no second index)"
        ]

    def _start(self, volume):
        import uuid
        from arango import ArangoClient

        cname = f"kv-arango-{uuid.uuid4().hex[:10]}"
        args = [
            "docker",
            "run",
            *tl.JOB_LABEL,
            "-d",
            "--name",
            cname,
            "--label",
            tl.LABEL,
            "--label",
            tl.RUN_LABEL,
            "--cpuset-cpus",
            self.cpus,
            "--cpus",
            str(tl.cores_of(self.cpus)),
            "--memory",
            tl.docker_memory(self.mem_gb),
            "-e",
            f"ARANGO_ROOT_PASSWORD={ARANGO_PASSWORD}",
            "-e",
            f"ARANGODB_OVERRIDE_DETECTED_TOTAL_MEMORY={int(self.mem_gb) * 1024**3}",
            "-e",
            f"ARANGODB_OVERRIDE_DETECTED_NUMBER_OF_CORES={arango_cpu_count(self.cpus)}",
            "-v",
            f"{volume}:/var/lib/arangodb3",
            "-p",
            "127.0.0.1::8529",
            self.IMAGE,
            "arangod",
            "--server.options-api",
            "admin",
        ]
        r = subprocess.run(args, capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError("docker run failed: " + r.stderr.strip()[:300])
        self.cname = cname
        self.port = int(tl._sh("docker", "port", cname, "8529/tcp").stdout.split("\n")[0].split(":")[-1].strip())
        self.client = ArangoClient(hosts=f"http://127.0.0.1:{self.port}", request_timeout=None)
        deadline = time.time() + 180
        while True:
            try:
                self.sysdb = self.client.db("_system", username="root", password=ARANGO_PASSWORD, verify=True)
                return self.sysdb
            except Exception:
                if time.time() > deadline:
                    raise RuntimeError(
                        "arangodb did not start: "
                        + tl._sh("docker", "logs", "--tail", "5", cname, check=False).stderr[-300:]
                    )
                time.sleep(0.5)

    def _connect(self):
        self.db = self.client.db(ARANGO_DB, username="root", password=ARANGO_PASSWORD, verify=True)
        self.col = self.db.collection(data.TABLE)
        self.cx = self.db

    def _stop(self):
        tl._sh("docker", "stop", "-t", "120", self.cname)
        tl.remove_container(self.cname, check=True)
        self.cname = None

    def load(self, data_dir, store):
        import uuid

        spec = read_spec(data_dir)
        os.makedirs(store, exist_ok=True)
        vol = f"kv_arango_golden_{uuid.uuid4().hex[:8]}"
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, vol)
        t0, ok = time.time(), False
        try:
            self._start(vol)
            self.sysdb.create_database(ARANGO_DB)
            self._connect()
            col = self.db.create_collection(data.TABLE, sync=ARANGO_SYNC[kd.DEFAULT_CLASS])
            n, batch = 0, []
            for _, k, v in data.iter_records(spec["recordcount"]):
                batch.append({"_key": k, **dict(zip(data.FIELDS, v))})
                n += 1
                if len(batch) >= self.LOAD_BATCH:
                    self._import(col, batch)
                    batch = []
            if batch:
                self._import(col, batch)
            stored = int(col.count())
            if stored != n:
                raise SystemExit(f"{data.TABLE}: stored {stored} of {n} records, the load lost records")
            s = ArangoSession(self.client, self.db, col)
            dig = data.table_digest((k, [r[f] for f in data.FIELDS]) for k, r in s.all_rows())
            version = self.db.version()
            self._stop()
            ok = True
        finally:
            if not ok:
                if self.cname:
                    tl.remove_container(self.cname, check=False)
                    self.cname = None
                tl._sh("docker", "volume", "rm", "-f", vol, check=False)
        with open(os.path.join(store, "store.json"), "w") as fh:
            json.dump({"volume": vol, "image": self.IMAGE}, fh)
        return {
            "build_s": time.time() - t0,
            "rows": {data.TABLE: stored},
            "volume": vol,
            "indexes": self.index_plan(),
            "ingest_path": self.INGEST_PATH,
            "server_version": version,
            "load_durability": {
                "requested": self.durability,
                "waitForSync": ARANGO_SYNC[kd.DEFAULT_CLASS],
                "note": "the load is untimed and runs at waitForSync=false at both classes",
            },
            "digest": dig["digest"],
            "digest_rows": dig["rows"],
        }

    @staticmethod
    def _import(col, batch):
        r = col.import_bulk(batch, halt_on_error=True, details=False, sync=False)
        if r.get("errors") or r.get("created") != len(batch):
            raise SystemExit(f"the import of {len(batch)} records answered {r}")

    def open(self, store, run_dir, writable):
        import uuid

        with open(os.path.join(store, "store.json")) as fh:
            vol = json.load(fh)["volume"]
        self.run_vol = f"kv_arango_run_{uuid.uuid4().hex[:10]}"
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, self.run_vol)
        r = subprocess.run(
            [
                "docker",
                "run",
                *tl.JOB_LABEL,
                "--rm",
                "--label",
                tl.LABEL,
                "--label",
                tl.RUN_LABEL,
                "--entrypoint",
                "cp",
                "-v",
                f"{vol}:/from:ro",
                "-v",
                f"{self.run_vol}:/to",
                self.IMAGE,
                "-a",
                "/from/.",
                "/to/",
            ],
            capture_output=True,
            text=True,
        )
        if r.returncode:
            self.clone_failed(r)
        self._start(self.run_vol)
        self._connect()
        self.col.configure(
            sync=ARANGO_SYNC[self.durability]
        )  # the class of the run, set explicitly on the collection and read back in `settings`
        self.writable = writable

    def close(self):
        try:
            if self.client is not None:
                self.client.close()
        finally:
            self.client = self.db = self.col = self.cx = None
            if self.cname:
                tl.remove_container(self.cname, check=False)
                self.cname = None
            if self.run_vol:
                tl._sh("docker", "volume", "rm", "-f", self.run_vol, check=False)
                self.run_vol = None

    def version(self):
        return f"arangodb {self.db.version()} image {self.IMAGE.split('@')[-1][:19]}"

    def settings(self):
        """Asked from the collection and from the server's option page, never assumed."""
        import requests

        r = requests.get(f"http://127.0.0.1:{self.port}/_admin/options", auth=("root", ARANGO_PASSWORD), timeout=30)
        r.raise_for_status()
        o = r.json()
        o = o.get("options", o)
        return {
            "waitForSync": bool(self.col.properties().get("sync")),
            "rocksdb.sync-interval": o.get("rocksdb.sync-interval"),
        }

    def expected_settings(self):
        return {"waitForSync": ARANGO_SYNC[self.durability], "rocksdb.sync-interval": ARANGO_SYNC_INTERVAL_MS}

    def client_spec(self):
        return arango_session, {"port": self.port, "durability": self.durability}

    def session(self):
        return arango_session(self.port, self.durability)

    def count(self):
        return int(self.col.count())

    run_stats_cgroup = tl.PostgresEngine.run_stats

    def run_stats(self):
        return {**self.durability_fields(), **self.run_stats_cgroup(), "ingest_path": self.INGEST_PATH}

    def is_syntax_error(self, exc):
        return getattr(exc, "error_code", None) in (
            1501,
            1540,
            1541,
            1542,
        )  # AQL syntax error, unknown function or function arity


# ---------------------------------------------------------------- CrateDB (a container; the table `usertable`, the key is the primary key)

CRATE_IMAGE = "crate@sha256:978bd9be5585eef8dc11d29043c858278ef25fb0ec3b160c2c18bea0da9115b8"  # 6.4.7, the pin of COMPARATORS.md (the table and document lanes' pin)
CRATE_SYNC_INTERVAL_MS = 1000
CRATE_TRANSLOG = {"bounded": "ASYNC", "strict": "REQUEST"}  # `translog.durability` of the table (design 6.6)
CRATE_IMPORT = "/import"
CRATE_TABLE_SETTINGS = (
    "SELECT settings['translog']['durability'], settings['translog']['sync_interval'] FROM information_schema.tables "
    f"WHERE table_schema = 'doc' AND table_name = '{data.TABLE}'"
)


def crate_settings(cur):
    """The class of the table, read from `information_schema.tables`: the translog durability (upper case) and the sync interval in ms."""
    cur.execute(CRATE_TABLE_SETTINGS)
    dur, sync = cur.fetchall()[0]
    return {
        "translog.durability": str(dur or "REQUEST").upper(),
        "translog.sync_interval_ms": int(sync) if sync not in (None, "") else None,
    }


def crate_connect(url):
    from crate import client

    return client.connect(url, timeout=600)


def crate_session(url, durability=kd.DEFAULT_CLASS):
    """One client of CrateDB (the vendor's `crate` client over HTTP), in the process that calls it. The class is a table setting, so the client reads it back from `information_schema.tables`
    and raises when it is not the class of its cell."""
    cx = crate_connect(url)
    cur = cx.cursor()
    want = CRATE_TRANSLOG[kd.require_class(durability)]
    got = crate_settings(cur)["translog.durability"]
    if got != want:
        cx.close()
        raise RuntimeError(
            f"a CrateDB client asked for translog.durability={want} for class {durability} and read back {got}"
        )
    return CrateSession(cx, cur)


class CrateSession(SQLSession):
    """One client of CrateDB: one row per record, `ycsb_key` the primary key. A read or an update by primary key is realtime (a get on the shard); a range read is a search and sees only what a
    refresh has made visible, so `insert` refreshes the table after the write (the documented way to make a record visible to a search: "invoke the REFRESH statement or wait for an automatic
    background refresh"), and the refresh is inside the clock of the insert. An update lost to a version conflict is sent again (the engine reports it when two clients write one row)."""

    PAGE = 5000
    CONFLICT_MARKS = ("versionconflict", "version conflict")

    def __init__(self, cx, cur):
        super().__init__(cur)
        self.conn = cx

    def _run(self, sql, params=()):
        for attempt in range(100):
            try:
                self.cx.execute(sql, params) if params else self.cx.execute(sql)
                return self.cx
            except Exception as e:  # noqa: BLE001
                t = f"{type(e).__name__}: {e}".lower()
                if not any(m in t for m in self.CONFLICT_MARKS) or attempt == 99:
                    raise
                time.sleep(0.0005 * (attempt + 1))

    def update(self, key, fields):
        super().update(key, fields)
        if self.cx.rowcount != 1:
            raise RuntimeError(f"update of {key}: {self.cx.rowcount} rows matched")

    def insert(self, key, fields):
        super().insert(key, fields)
        self._run(f"REFRESH TABLE {data.TABLE}")

    def all_rows(self):
        self._run(f"REFRESH TABLE {data.TABLE}")
        last = ""
        while True:
            rows = self._run(
                f"SELECT {data.KEY_COLUMN}, {self.COLS} FROM {data.TABLE} WHERE {data.KEY_COLUMN} > ? ORDER BY {data.KEY_COLUMN} LIMIT {self.PAGE}",
                (last,),
            ).fetchall()
            for r in rows:
                yield r[0], dict(zip(data.FIELDS, r[1:]))
            if len(rows) < self.PAGE:
                return
            last = rows[-1][0]

    def count(self):
        self._run(f"REFRESH TABLE {data.TABLE}")
        return int(self._run(f"SELECT count(*) FROM {data.TABLE}").fetchall()[0][0])

    def close(self):
        try:
            self.conn.close()
        except Exception:
            pass


class KVCrateDB(KVMixin, tce.CrateEngine):
    """CrateDB 6.4.7 in a container (`CRATE_IMAGE`, pinned by digest, the table lanes' class `CrateEngine` for the container, the heap and the memory cap), the table
    `usertable(ycsb_key TEXT PRIMARY KEY, field0 ... field9 TEXT)` on one shard per cpu of the cell with 0 replicas, the vendor's `crate` client over HTTP, one connection per client process.
    Load: `COPY FROM` (the vendor's bulk path) of a JSON lines file of the data root, mounted read-only in the container, then `REFRESH TABLE`. The class is the `translog.durability` of the table:
    `ASYNC` with `translog.sync_interval` 1 s for `bounded`, `REQUEST` for `strict`; set with `ALTER TABLE` at open and read back from `information_schema.tables` by the engine and by every client.
    The range read of workload E is `WHERE ycsb_key >= ? ORDER BY ycsb_key LIMIT ?` (a search, which sees what a refresh has made visible, so the insert refreshes: see `CrateSession`)."""

    name = "cratedb"
    klass = "served"
    IMAGE = CRATE_IMAGE
    MULTI_PROCESS_WRITERS = True
    TABLE_DDL = (
        f"CREATE TABLE {data.TABLE} ({data.KEY_COLUMN} TEXT PRIMARY KEY, {', '.join(f + ' TEXT' for f in data.FIELDS)})"
    )
    INGEST_PATH = "`COPY FROM` of a JSON lines file mounted read-only in the container (the vendor's bulk path), then `REFRESH TABLE`; one shard per cpu, 0 replicas, translog ASYNC with a 1 s interval while loading"
    CLASS_SETTINGS = {
        "bounded": {"translog.durability": "ASYNC", "translog.sync_interval_ms": CRATE_SYNC_INTERVAL_MS},
        "strict": {"translog.durability": "REQUEST"},
    }

    def __init__(self, cpus="0-5", mem_gb=6, durability=kd.DEFAULT_CLASS):
        kd.init_engine(self, cpus, mem_gb, durability)
        self.cur = None
        self.layout = {}
        self.cname = self.run_vol = self.port = None

    @classmethod
    def unavailable_reason(cls):
        if importlib.util.find_spec("crate") is None:
            return "the crate package is not installed in this environment"
        if not shutil.which("docker"):
            return "docker is not available"
        r = subprocess.run(["docker", "image", "inspect", cls.IMAGE], capture_output=True, text=True)
        return None if r.returncode == 0 else f"the image {cls.IMAGE} is not present (docker pull it)"

    def index_plan(self):
        return [
            f"{data.TABLE}({data.KEY_COLUMN}) primary key; every column has the engine's default index (inverted index and doc values), the range read is served by the key's index"
        ]

    def load(self, data_dir, store):
        import uuid

        spec = read_spec(data_dir)
        os.makedirs(store, exist_ok=True)
        stage = os.path.join(store, "import")
        os.makedirs(stage, exist_ok=True)
        n = 0
        with open(os.path.join(stage, f"{data.TABLE}.json"), "w") as fh:
            for _, k, v in data.iter_records(spec["recordcount"]):
                fh.write(json.dumps({data.KEY_COLUMN: k, **dict(zip(data.FIELDS, v))}) + "\n")
                n += 1
        os.chmod(stage, 0o755)
        os.chmod(os.path.join(stage, f"{data.TABLE}.json"), 0o644)
        vol = f"kv_crate_golden_{uuid.uuid4().hex[:8]}"
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, vol)
        shards = tce.cpu_count(self.cpus)
        t0, ok = time.time(), False
        try:
            self._start(vol, stage)
            self.cur.execute(
                f"{self.TABLE_DDL} CLUSTERED INTO {shards} SHARDS WITH (number_of_replicas = 0, \"translog.durability\" = 'ASYNC', "
                f"\"translog.sync_interval\" = '{CRATE_SYNC_INTERVAL_MS}ms')"
            )
            self._wait_green()
            self.cur.execute(
                f"COPY {data.TABLE} FROM 'file://{CRATE_IMPORT}/{data.TABLE}.json' WITH (format = 'json') RETURN SUMMARY"
            )
            failed = sum(int(r[3] or 0) for r in self.cur.fetchall())
            self.cur.execute(f"REFRESH TABLE {data.TABLE}")
            s = CrateSession(self.cx, self.cur)
            stored = s.count()
            if failed or stored != n:
                raise SystemExit(
                    f"{data.TABLE}: stored {stored} of {n} records, {failed} failed in COPY, the load lost records"
                )
            dig = data.table_digest((k, [r[f] for f in data.FIELDS]) for k, r in s.all_rows())
            self.cur.execute("SELECT version['number'] FROM sys.nodes")
            version = self.cur.fetchall()[0][0]
            back = crate_settings(self.cur)
            self.cx.close()
            self.cx = self.cur = None
            self._stop_container()
            ok = True
        finally:
            if not ok:
                if self.cx is not None:
                    try:
                        self.cx.close()
                    except Exception:
                        pass
                self.cx = self.cur = None
                tl.remove_container(getattr(self, "cname", None) or "none", check=False)
                tl._sh("docker", "volume", "rm", "-f", vol, check=False)
            shutil.rmtree(stage, ignore_errors=True)
        with open(os.path.join(store, "store.json"), "w") as fh:
            json.dump({"volume": vol, "image": self.IMAGE, "shards": shards, "replicas": 0}, fh)
        return {
            "build_s": time.time() - t0,
            "rows": {data.TABLE: stored},
            "volume": vol,
            "indexes": self.index_plan(),
            "ingest_path": f"{self.INGEST_PATH}; CRATE_HEAP_SIZE={self.heap()}",
            "server_version": version,
            "load_durability": {
                "requested": self.durability,
                "translog": back,
                "note": "the load is untimed and runs at ASYNC at both classes",
            },
            "digest": dig["digest"],
            "digest_rows": dig["rows"],
        }

    def open(self, store, run_dir, writable):
        import uuid

        with open(os.path.join(store, "store.json")) as fh:
            rec = json.load(fh)
        self.layout = rec
        self.run_vol = f"kv_crate_run_{uuid.uuid4().hex[:10]}"
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, self.run_vol)
        r = subprocess.run(
            [
                "docker",
                "run",
                *tl.JOB_LABEL,
                "--rm",
                "--label",
                tl.LABEL,
                "--label",
                tl.RUN_LABEL,
                "--entrypoint",
                "cp",
                "-v",
                f"{rec['volume']}:/from:ro",
                "-v",
                f"{self.run_vol}:/to",
                self.IMAGE,
                "-a",
                "/from/.",
                "/to/",
            ],
            capture_output=True,
            text=True,
        )
        if r.returncode:
            self.clone_failed(r)
        self._start(self.run_vol)
        self._wait_green()
        want = self.CLASS_SETTINGS[self.durability]
        sync = (
            f", \"translog.sync_interval\" = '{want['translog.sync_interval_ms']}ms'"
            if "translog.sync_interval_ms" in want
            else ""
        )
        self.cur.execute(
            f"ALTER TABLE {data.TABLE} SET (\"translog.durability\" = '{want['translog.durability']}'{sync})"
        )
        self._wait_green()
        self.writable = writable

    def settings(self):
        """Read back from `information_schema.tables`, never assumed."""
        return crate_settings(self.cur)

    def expected_settings(self):
        return dict(self.CLASS_SETTINGS[self.durability])

    def durability_fields(self):
        return KVMixin.durability_fields(self)

    def client_spec(self):
        return crate_session, {"url": f"http://127.0.0.1:{self.port}", "durability": self.durability}

    def session(self):
        fn, kw = self.client_spec()
        return fn(**kw)

    def count(self):
        s = self.session()
        try:
            return s.count()
        finally:
            s.close()

    def run_stats(self):
        return {**self.durability_fields(), **tl.PostgresEngine.run_stats(self), "ingest_path": self.INGEST_PATH}


# ---------------------------------------------------------------- stubs


class StubEngine(tl.Engine):
    """An engine of the design's roster whose class is not written yet. Every cell ends `not run` with this reason (a result, not a missing row)."""

    STUB = True
    reason = "the engine class is a stub: not implemented in this harness"
    FORMS, SCAN_CELLS = {}, set()

    @classmethod
    def unavailable_reason(cls):
        return cls.reason

    def load(self, data_dir, store):
        raise NotImplementedError(self.reason)

    open = load


def _stub(name, klass):
    return type("Stub_" + name, (StubEngine,), {"name": name, "klass": klass})


ENGINES = {
    c.name: c
    for c in (
        KVSQLite,
        KVDuckDB,
        KVDuckDBThreads,
        KVRedis,
        KVHumemDB,
        KVArcadeEmbedded,
        KVArcadeJVM,
        KVArcadeServer,
        ab.variant(KVArcadeServer, "arcadedb_server_native", "native"),
        KVPostgres,
        KVMongoDB,
        KVSurrealDB,
        KVSurrealEmbedded,
        KVArangoDB,
        KVCrateDB,
    )
}
STUBS = {n: _stub(n, k) for n, k in ()}  # every engine of the roster has a class
