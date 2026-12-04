"""Engines of the key-value lane behind one small interface (design 3.9, 6.1).

An engine is loaded once into a store (`load`, in an ingest mode), then every run calls `open(store, run_dir, writable)` and works on that store: the same
contract as the table lanes' and the document lanes' engines, whose classes these extend (settings read back from the running engine, clone per writing run).
What is new is the session: one client is one session, and a run with N clients opens N of them, each in its own process (the registered client mode; a
thread is an opt-in, see `kv_cells.CLIENT_MODES`), so that every client has its own connection (SQLite, DuckDB) or its own socket (Redis). A process opens its
session from `client_spec()`: a module-level function and its keyword arguments, which is what `spawn` can pass on.

A session has the five operations of YCSB's core workloads and nothing else:

  read(key)                     {field: text} of the record, or None
  update(key, {field: text})    set the listed fields
  insert(key, {field: text})    a new record with all ten fields
  scan(start, n)                [(key, {field: text})] of the first n records with key >= start, in key order
  rmw(key, field, text)         read the record, then update one field (YCSB's READ-MODIFY-WRITE: two calls, no transaction around them)

`FORMS` maps an operation to the methods tried in order, as in the document lanes; the first with a right answer wins, a later one is a `rewrite`. An engine whose
session has no ordered range read raises NotImplementedError from `scan`, and workload E ends `cannot express` with what was tried.

Engines that run here:   sqlite (the stock `sqlite3`), duckdb (when installed; `duckdb_threads` is its row set with thread clients), both as one keyed table `usertable(ycsb_key, field0 ... field9)`, the layout of
                         YCSB's JDBC binding; redis (an adapter that is skipped when no server answers).
Engines of the roster that this harness does not run are stubs: their cells are rows with outcome `not run` and the reason, never a missing row.
"""
import csv
import importlib.util
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TL = os.path.join(os.path.dirname(HERE), "tablelanes")
for p_ in (HERE, TL):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import kv_data as data  # noqa: E402
import tl_engines as tl  # noqa: E402

TX_BATCH = 1000          # rows per transaction of the `transactional` ingest mode (design 3.0: the batches of the OLTP lanes, D03 inserts 1,000)
BULK_BATCH = 5000
INGEST_MODES = ("bulk", "transactional")
KINDS = ["read", "update", "insert", "scan", "rmw"]


def read_spec(data_dir):
    with open(os.path.join(data_dir, "inputs.json")) as fh:
        return json.load(fh)


def sqlite_session(path, ro, strict):
    """The session of one SQLite client (in the process that calls it)."""
    import sqlite3
    cx = (sqlite3.connect(f"file:{path}?mode=ro", uri=True, isolation_level=None, check_same_thread=False, timeout=120) if ro else
          sqlite3.connect(path, isolation_level=None, check_same_thread=False, timeout=120))
    if not ro:
        cx.execute(f"PRAGMA synchronous={'FULL' if strict else 'NORMAL'}")
    return SQLSession(cx)


def duckdb_session(path, ro, memory_limit):
    """The session of one DuckDB client that has its own database instance (a process of its own)."""
    import duckdb
    return SQLSession(duckdb.connect(path, read_only=ro, config={"memory_limit": memory_limit}), retry=(duckdb.TransactionException,))


def redis_session(url):
    import redis
    return RedisSession(redis.Redis.from_url(url))


class SQLSession:
    """One client of an SQL engine: `cx` is a connection or cursor with `execute(sql, params)` that returns an object with `fetchall`. `retry` lists the
    exceptions that mean a conflict with another client and are retried (DuckDB's write-write conflict)."""
    COLS = ", ".join(data.FIELDS)

    def __init__(self, cx, retry=()):
        self.cx, self.retry, self._upd = cx, retry, {}
        self.sql_read = f"SELECT {self.COLS} FROM {data.TABLE} WHERE {data.KEY_COLUMN} = ?"
        self.sql_scan = f"SELECT {data.KEY_COLUMN}, {self.COLS} FROM {data.TABLE} WHERE {data.KEY_COLUMN} >= ? ORDER BY {data.KEY_COLUMN} LIMIT ?"
        self.sql_ins = f"INSERT INTO {data.TABLE} VALUES ({', '.join('?' * (1 + data.FIELD_COUNT))})"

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
            sql = self._upd[names] = f"UPDATE {data.TABLE} SET {', '.join(f'{f} = ?' for f in names)} WHERE {data.KEY_COLUMN} = ?"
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
        for r in self._run(f"SELECT {data.KEY_COLUMN}, {self.COLS} FROM {data.TABLE} ORDER BY {data.KEY_COLUMN}").fetchall():
            yield r[0], dict(zip(data.FIELDS, r[1:]))

    def close(self):
        try:
            self.cx.close()
        except Exception:
            pass


class KVMixin:
    """What the engines share: the forms, the ingest mode, the digest of a loaded store, the count."""
    FORMS = {}
    SCAN_CELLS = set()
    STUB = False
    CLIENT_MODE = None                # None: the global client mode (`kv_cells.client_mode`); an engine class may fix its own
    MULTI_PROCESS_WRITERS = True      # False: the engine lets one process write to the store, so several writing clients cannot be separate processes
    TABLE_DDL = f"CREATE TABLE {data.TABLE} ({data.KEY_COLUMN} TEXT PRIMARY KEY, {', '.join(f + ' TEXT' for f in data.FIELDS)})"

    @classmethod
    def unavailable_reason(cls):
        """None when the engine can run here, else the sentence that goes into the `not run` rows of its cells."""
        return None

    def class_flag(self):
        """`stricter` when the engine syncs at every commit and has no setting to turn that off, and the class asked for is relaxed (design 3.0)."""
        return None

    def forms_of(self, kind):
        return self.FORMS.get(kind, [kind])

    def release_for_clients(self, mode):
        """Called before the clients start: an engine whose store one process may open for writing lets go of it here."""

    def reclaim_after_clients(self, mode):
        """Called after the clients have finished: the run reads the state back through this engine object."""

    def index_plan(self):
        return [f"{data.TABLE}({data.KEY_COLUMN}) primary key"]

    def run_stats(self):
        flag = self.class_flag()
        return {"class_flag": flag, "ingest_mode": self.ingest} if flag else {"ingest_mode": self.ingest}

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

    def __init__(self, cpus="0-5", mem_gb=6, durability="relaxed", ingest="bulk"):
        super().__init__(cpus, mem_gb, durability)
        self.ingest, self.path = ingest, None

    def _connect(self, path, ro=False):
        import sqlite3
        cx = (sqlite3.connect(f"file:{path}?mode=ro", uri=True, isolation_level=None, check_same_thread=False, timeout=120) if ro else
              sqlite3.connect(path, isolation_level=None, check_same_thread=False, timeout=120))
        return cx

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
        # bulk: the documented fast path of the engine, one transaction with the sync off (a load, never a class); transactional: batches through the normal
        # write path in the class of this engine object
        sync = "OFF" if self.ingest == "bulk" else ("FULL" if self.durability == "strict" else "NORMAL")
        cx.execute(f"PRAGMA synchronous={sync}")
        t0, n, batch, size = time.time(), 0, [], BULK_BATCH if self.ingest == "bulk" else TX_BATCH
        cx.execute(self.TABLE_DDL)
        sql = f"INSERT INTO {data.TABLE} VALUES ({', '.join('?' * (1 + data.FIELD_COUNT))})"
        if self.ingest == "bulk":
            cx.execute("BEGIN")
        for _, k, v in data.iter_records(spec["recordcount"]):
            batch.append((k, *v))
            n += 1
            if len(batch) >= size:
                self._flush(cx, sql, batch)
                batch = []
        if batch:
            self._flush(cx, sql, batch)
        if self.ingest == "bulk":
            cx.execute("COMMIT")
        read_back = {0: "OFF", 1: "NORMAL", 2: "FULL", 3: "EXTRA"}[cx.execute("PRAGMA synchronous").fetchone()[0]]
        cx.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        cx.close()
        build = time.time() - t0
        self.path = path
        dig = self.digest_of(path)
        return {"build_s": build, "rows": {data.TABLE: n}, "store_bytes": os.path.getsize(path), "indexes": self.index_plan(), "ingest_mode": self.ingest,
                "load_durability": {"requested": "none (bulk path)" if self.ingest == "bulk" else self.durability, "synchronous": read_back},
                "digest": dig["digest"], "digest_rows": dig["rows"]}

    def _flush(self, cx, sql, batch):
        if self.ingest == "bulk":
            cx.executemany(sql, batch)
        else:
            cx.execute("BEGIN")
            cx.executemany(sql, batch)
            cx.execute("COMMIT")

    def digest_of(self, path):
        cx = self._connect(path, ro=True)
        try:
            cols = ", ".join(data.FIELDS)
            return data.table_digest((r[0], r[1:]) for r in cx.execute(f"SELECT {data.KEY_COLUMN}, {cols} FROM {data.TABLE}"))
        finally:
            cx.close()

    def open(self, store, run_dir, writable):
        super().open(store, run_dir, writable)
        self.path = os.path.join(run_dir if writable else store, self.FILE)
        self.writable = writable

    def client_spec(self):
        return sqlite_session, {"path": self.path, "ro": not self.writable, "strict": self.durability == "strict"}

    def session(self):
        fn, kw = self.client_spec()
        return fn(**kw)

    def index_plan(self):
        return [f"{data.TABLE}({data.KEY_COLUMN}) primary key (the layout of YCSB's JDBC binding)"]


# ---------------------------------------------------------------- DuckDB

class KVDuckDB(KVMixin, tl.DuckDBEngine):
    name = "duckdb"
    FILE = "usertable.duckdb"

    def __init__(self, cpus="0-5", mem_gb=6, durability="relaxed", ingest="bulk"):
        super().__init__(cpus, mem_gb, durability)
        self.ingest = ingest

    @classmethod
    def unavailable_reason(cls):
        if importlib.util.find_spec("duckdb") is None:
            return "the duckdb package is not installed in this environment"
        return None

    def class_flag(self):
        return "stricter" if self.durability == "relaxed" else None

    def load(self, data_dir, store):
        import duckdb
        spec = read_spec(data_dir)
        os.makedirs(store, exist_ok=True)
        path = os.path.join(store, self.FILE)
        for suffix in ("", ".wal"):
            if os.path.exists(path + suffix):
                os.remove(path + suffix)
        cx = duckdb.connect(path, config={"memory_limit": self.duckdb_memory_limit()})
        t0, n = time.time(), 0
        cx.execute(self.TABLE_DDL)
        if self.ingest == "bulk":
            csv_path = os.path.join(store, "load.csv")
            with open(csv_path, "w", newline="") as fh:        # the documented bulk path: COPY from a CSV file (no value has a comma, a quote or a newline)
                w = csv.writer(fh)
                for _, k, v in data.iter_records(spec["recordcount"]):
                    w.writerow([k, *v])
                    n += 1
            cx.execute(f"COPY {data.TABLE} FROM '{csv_path}' (FORMAT csv, HEADER false)")
            os.remove(csv_path)
        else:
            sql = f"INSERT INTO {data.TABLE} VALUES ({', '.join('?' * (1 + data.FIELD_COUNT))})"
            batch = []
            for _, k, v in data.iter_records(spec["recordcount"]):
                batch.append([k, *v])
                n += 1
                if len(batch) >= TX_BATCH:
                    cx.execute("BEGIN")
                    cx.executemany(sql, batch)
                    cx.execute("COMMIT")
                    batch = []
            if batch:
                cx.execute("BEGIN")
                cx.executemany(sql, batch)
                cx.execute("COMMIT")
        cx.execute("CHECKPOINT")
        build = time.time() - t0
        cols = ", ".join(data.FIELDS)
        dig = data.table_digest((r[0], r[1:]) for r in cx.execute(f"SELECT {data.KEY_COLUMN}, {cols} FROM {data.TABLE}").fetchall())
        cx.close()
        return {"build_s": build, "rows": {data.TABLE: n}, "store_bytes": os.path.getsize(path), "indexes": self.index_plan(), "ingest_mode": self.ingest,
                "load_durability": {"requested": "none (COPY)" if self.ingest == "bulk" else self.durability, "fsync": "at commit, not configurable"},
                "digest": dig["digest"], "digest_rows": dig["rows"]}

    MULTI_PROCESS_WRITERS = False     # one process opens a DuckDB file for writing; processes may open it read-only side by side

    def open(self, store, run_dir, writable):
        super().open(store, run_dir, writable)
        self.writable = writable
        self.path = os.path.join(run_dir if writable else store, self.FILE)

    def client_spec(self):
        return duckdb_session, {"path": self.path, "ro": not self.writable, "memory_limit": self.duckdb_memory_limit()}

    def release_for_clients(self, mode):
        if mode == "processes" and self.writable and self.cx is not None:
            self.cx.close()           # the clients' process opens the file for writing; this one reads it back afterwards
            self.cx = None

    def reclaim_after_clients(self, mode):
        if mode == "processes" and self.writable and self.cx is None:
            self.cx = self.duckdb.connect(self.path, config={"memory_limit": self.duckdb_memory_limit()})

    def session(self):
        cur = self.cx.cursor()
        return SQLSession(cur, retry=(self.duckdb.TransactionException,))


class KVDuckDBThreads(KVDuckDB):
    """DuckDB with its clients as threads of one process, each with its own cursor of one database instance. This is how DuckDB is used in process, and DuckDB
    releases the GIL while a statement runs. It is its own row set (backend `duckdb_threads`, `client_mode` threads on every row): its rows are never merged
    with the process-mode rows of `duckdb` or ranked against them or against another engine's process-mode rows."""
    name = "duckdb_threads"
    CLIENT_MODE = "threads"


# ---------------------------------------------------------------- Redis (an adapter; skipped when no server answers)

class RedisSession:
    """One client of Redis: a hash per record (`usertable:<key>`) and one sorted set `usertable:idx` whose members all have score 0, so that ZRANGEBYLEX is the
    ordered range read. Not exercised by CI (no server there)."""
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
            for k in keys[i:i + 1000]:
                p.hgetall(f"{data.TABLE}:{k}")
            for k, h in zip(keys[i:i + 1000], p.execute()):
                yield k, {a.decode(): b.decode() for a, b in h.items()}

    def close(self):
        pass


class KVRedis(tl.Engine):
    """Redis as the one key-value engine of the roster. The server is a separate process: `KV_REDIS_URL` (default `redis://127.0.0.1:6379/0`) names it, and
    every `open` empties it and loads the records again (untimed, inside `open`), since a server cannot be cloned the way a store file is. Classes: relaxed is
    `appendonly no` (RDB snapshots), strict is `appendonly yes` with `appendfsync always` (design 6.6); both are set with CONFIG SET and read back."""
    name = "redis"
    klass = "served"
    FORMS, SCAN_CELLS, STUB = {}, set(), False
    URL_ENV = "KV_REDIS_URL"

    def __init__(self, cpus="0-5", mem_gb=6, durability="relaxed", ingest="bulk"):
        super().__init__(cpus, mem_gb, durability)
        self.ingest, self.client, self.spec = ingest, None, None

    @classmethod
    def url(cls):
        return os.environ.get(cls.URL_ENV, "redis://127.0.0.1:6379/0")

    @classmethod
    def unavailable_reason(cls):
        try:
            import redis
        except ImportError:
            return "the redis package is not installed in this environment"
        try:
            redis.Redis.from_url(cls.url(), socket_connect_timeout=1).ping()
        except Exception as e:
            return f"no Redis server answers at {cls.url()} ({type(e).__name__})"
        return None

    def class_flag(self):
        return None

    def forms_of(self, kind):
        return self.FORMS.get(kind, [kind])

    def index_plan(self):
        return ["hash per record", "sorted set of the keys, all scores 0 (ZRANGEBYLEX is the ordered range read)"]

    def _connect(self):
        import redis
        return redis.Redis.from_url(self.url())

    def load(self, data_dir, store):
        spec = read_spec(data_dir)
        os.makedirs(store, exist_ok=True)
        with open(os.path.join(store, "redis_spec.json"), "w") as fh:
            json.dump({"recordcount": spec["recordcount"]}, fh)
        t0 = time.time()
        self._fill(self._connect(), spec["recordcount"])
        dig = self.digest()
        return {"build_s": time.time() - t0, "rows": {data.TABLE: dig["rows"]}, "indexes": self.index_plan(), "ingest_mode": self.ingest,
                "load_durability": {"requested": "none (pipeline)", "appendonly": "see settings"}, "digest": dig["digest"], "digest_rows": dig["rows"]}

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
        self.client = self._connect()
        self._fill(self.client, self.spec["recordcount"])      # a server is not cloned: every run, reads included, starts from a freshly loaded server
        strict = self.durability == "strict"
        self.client.config_set("appendonly", "yes" if strict else "no")
        if strict:
            self.client.config_set("appendfsync", "always")
        self.cx = self.client

    def close(self):
        self.client = self.cx = None

    def version(self):
        return f"redis {self.client.info('server')['redis_version']}"

    def settings(self):
        return {"appendonly": self.client.config_get("appendonly")["appendonly"], "appendfsync": self.client.config_get("appendfsync")["appendfsync"]}

    def expected_settings(self):
        return {"appendonly": "yes" if self.durability == "strict" else "no", **({"appendfsync": "always"} if self.durability == "strict" else {})}

    MULTI_PROCESS_WRITERS = True

    def release_for_clients(self, mode):
        pass

    def reclaim_after_clients(self, mode):
        pass

    def client_spec(self):
        return redis_session, {"url": self.url()}

    def session(self):
        return RedisSession(self._connect())

    def count(self):
        return int(self.client.zcard(RedisSession.IDX))

    def digest(self):
        s = RedisSession(self._connect())
        return data.table_digest((k, [r[f] for f in data.FIELDS]) for k, r in s.all_rows())

    def rows(self):
        yield from RedisSession(self._connect()).all_rows()

    def run_stats(self):
        return {"ingest_mode": self.ingest}

    def is_syntax_error(self, exc):
        return False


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


ENGINES = {c.name: c for c in (KVSQLite, KVDuckDB, KVDuckDBThreads, KVRedis)}
STUBS = {n: _stub(n, k) for n, k in (("postgresql", "served"), ("arcadedb_embedded", "in-process"), ("mongodb", "served"), ("surrealdb", "served"),
                                     ("arangodb", "served"), ("cratedb", "served"))}
