"""Engines of the time-series lane. Two run here, as the reference adapters of the design (3.8: the reference answer is the agreed output of two independent
implementations, and the two that run in-process with a Python client in this repository are SQLite and DuckDB), on plain tables. They reuse the table
lanes' engine classes (open of a store or a copy of it, settings read-back, durability classes) and add what the lane needs. Every engine of the design's
roster that this harness does not run is a stub whose cells are rows that say `not run` and why.

THE ADAPTER INTERFACE (what the harness calls; `TsBase` documents the defaults):

  load(data_dir, store)                  bulk-load the data into a store for the read cells; returns {build_s, rows, load_mode, bulk_path, store_bytes, indexes}
  open(store, run_dir, writable)         a store, a copy of it, or (with `fresh` set) an empty database in `run_dir` for an ingest cell
  settings(), expected_settings()        read back from the running engine, never assumed (design 3.0); `settings_ok()` compares them
  class_flag()                           None, `stricter` (cannot be turned down) or `class unreachable`: read back onto the row
  ingest(prep, mode)                     `bulk` or `transactional`; the clock is the caller's. Returns {path, batches, index_build_s, ...}
  bulk_prepare(prep, run_dir)            work a bulk path needs before its clock (writing the file that COPY reads); returns seconds
  counts(), state_digests()              per-table row count and the order-independent row hash, for the equivalence of the two modes
  FORMS[query id] -> [method names]      the first is the engine's own form, a later one a named rewrite; the default form is `sql`
  sql(query id, binding)                 the answer of one query as a list of tuples (the SQL text is `sql_text`, published by `print-queries`)

Tables: one per measurement, the tags as text columns, `time` as epoch seconds (BIGINT) and the fields as BIGINT or DOUBLE as the data says. The layout is
denormalised (the tag columns are inline, TSBS's PostgreSQL loader keeps them in a `tags` table and joins by `tags_id`): none of the 15 queries needs a tag
other than `hostname`. Indexes after the TSBS rule, on every measurement: `(hostname, time)` and `(time)`.
"""
import csv
import os
import re
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TL = os.path.join(os.path.dirname(HERE), "tablelanes")
for p_ in (HERE, TL):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import ts_data as data  # noqa: E402
import tl_engines as tl  # noqa: E402

SAFE = re.compile(r"^[A-Za-z0-9_.\-]+$")
HOST_COL = "hostname"


# ---------------------------------------------------------------- the SQL text of the 15 query types (published; the same text for SQLite, DuckDB and PostgreSQL)

def _q(name):
    if not SAFE.match(name):
        raise ValueError(f"unsafe name {name!r}")
    return name


def sql_text(qid, b, fields):
    """The SQL of one query type for one binding. Written by us from the logical definition (TSBS generates no text for plain PostgreSQL, SQLite or DuckDB, and
    the nearest generated text is TimescaleDB's `time_bucket`, which these engines do not have: a bucket is `time - time % width` on epoch seconds). Plain
    SQL that all three engines parse; nothing here is specific to one of them."""
    spec = data.QUERIES[qid]
    kind = spec["kind"]
    mets = [_q(m) for m in b.get("metrics", [])]
    hosts = ", ".join("'" + _q(h) + "'" for h in b.get("hosts", []))
    hp = f"{HOST_COL} IN ({hosts})" if spec["hosts"] != "all" else ""
    win = f'"time" >= {int(b["start"])} AND "time" < {int(b["end"])}' if "start" in b else ""
    where = " AND ".join(x for x in (hp, win) if x)
    where = f" WHERE {where}" if where else ""
    w = spec.get("bucket")
    if kind == "groupby":
        aggs = ", ".join(f"max({m})" for m in mets)
        return f'SELECT "time" - ("time" % {w}) AS bucket, {aggs} FROM cpu{where} GROUP BY bucket ORDER BY bucket'
    if kind == "double":
        aggs = ", ".join(f"avg({m})" for m in mets)
        return f'SELECT "time" - ("time" % {w}) AS bucket, {HOST_COL}, {aggs} FROM cpu{where} GROUP BY bucket, {HOST_COL} ORDER BY bucket, {HOST_COL}'
    if kind == "high":
        cols = ", ".join([HOST_COL, '"time"'] + [_q(f) for f in fields])
        extra = f" AND {_q('usage_user')} > {spec['threshold']}"
        return f"SELECT {cols} FROM cpu{where}{extra} ORDER BY {HOST_COL}, \"time\""
    if kind == "last":
        cols = ", ".join([f"c.{HOST_COL}", 'c."time"'] + [f"c.{_q(f)}" for f in fields])
        return (f'SELECT {cols} FROM cpu c JOIN (SELECT {HOST_COL}, max("time") AS t FROM cpu GROUP BY {HOST_COL}) m '
                f'ON c.{HOST_COL} = m.{HOST_COL} AND c."time" = m.t ORDER BY c.{HOST_COL}')
    if kind == "toplimit":
        return (f'SELECT "time" - ("time" % {w}) AS bucket, max({mets[0]}) FROM cpu WHERE "time" < {int(b["end"])} '
                f'GROUP BY bucket ORDER BY bucket DESC LIMIT {spec["limit"]}')
    raise ValueError(kind)


# ---------------------------------------------------------------- the shared part of an engine

class TsBase:
    """What the reference adapters share: tables from the schema the data states, indexes, the two ingest modes and the state digests. A subclass names its
    SQL types, its bulk path and how it connects (it also inherits the table lanes' engine class for `open`, `settings` and the classes)."""
    FORMS = {}                 # query id -> [method names in the order tried]; default [`sql`]
    SCAN_CELLS = set()         # query ids that run as a scan on this engine
    TYPES = {"i": "BIGINT", "f": "DOUBLE"}
    TAG_TYPE = "TEXT"
    BULK_PATH = ""
    TXN_PATH = "one transaction per batch, rows inserted with executemany, indexes maintained by every insert"
    fresh = False              # set before `open` by an ingest cell: an empty database in the run directory
    CANNOT = {}                # query id -> reason, for an engine whose documented tooling cannot express a query (design 3.8, CrateDB)

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.schema = None

    # -- schema
    def ddl(self, schema):
        out = []
        for m, (tags, fields) in schema.m.items():
            cols = [f"{_q(t)} {self.TAG_TYPE}" for t in tags] + ['"time" BIGINT'] + [f"{_q(f)} {self.TYPES[k]}" for f, k in fields]
            out.append(f"CREATE TABLE {_q(m)} ({', '.join(cols)})")
        return out

    def index_ddl(self, schema):
        out = []
        for m in schema.m:
            out.append(f'CREATE INDEX ix_{m}_host_time ON {m} ({HOST_COL}, "time")')
            out.append(f'CREATE INDEX ix_{m}_time ON {m} ("time")')
        return out

    def index_plan(self):
        return ["every measurement: (hostname, time) and (time), created after the load in the bulk mode and before it (so maintained by every insert) in the transactional mode",
                "no index on the tags other than hostname; the five query types that read all hosts scan the window"]

    def create_schema(self, schema, with_indexes):
        self.schema = schema
        for s in self.ddl(schema):
            self.exec(s)
        if with_indexes:
            self.create_indexes(schema)

    def create_indexes(self, schema):
        for s in self.index_ddl(schema):
            self.exec(s)

    def insert_sql(self, m):
        n = len(self.schema.columns(m))
        return f"INSERT INTO {m} VALUES ({', '.join([self.ph] * n)})"

    # -- ingest. The clock belongs to the caller: it starts before `ingest` and stops after it; open, schema creation and the reading of the file are outside.
    def bulk_prepare(self, prep, run_dir):
        return 0.0

    def ingest(self, prep, mode, run_dir=None):
        schema, batches, _ = prep
        if mode == "bulk":
            return self.ingest_bulk(schema, batches, run_dir)
        if mode == "transactional":
            return self.ingest_txn(schema, batches)
        raise ValueError(mode)

    def ingest_txn(self, schema, batches):
        """The normal write path: one transaction per batch, rows inserted by the engine's own insert statement; the indexes exist and are maintained."""
        for batch in batches:
            self.begin()
            try:
                for m, rows in batch.items():
                    self.many(self.insert_sql(m), rows)
                self.commit()
            except Exception:
                self.exec("ROLLBACK")
                raise
        return {"path": self.TXN_PATH, "batches": len(batches), "index_build_s": 0.0}

    # -- state
    def counts(self):
        return {m: int(self.fetch(f"SELECT count(*) FROM {m}")[0][0]) for m in self.schema.m}

    def state_digests(self):
        out = {}
        for m in self.schema.m:
            d = data.TableDigest()
            for r in self.fetch(f"SELECT * FROM {m}"):
                d.add(r)
            out[m] = d.to_json()
        return out

    # -- queries
    def sql(self, qid, binding):
        return [tuple(r) for r in self.fetch(sql_text(qid, binding, self.cpu_fields()))]

    def cpu_fields(self):
        """The cpu readings in table order: set by the harness from the prepared parameters, else read from the schema the load created."""
        return getattr(self, "fields", None) or [k for k, _ in self.schema.m["cpu"][1]]

    def class_flag(self):
        return None

    def durability_readback(self):
        return dict(self.settings(), class_flag=self.class_flag())


# ---------------------------------------------------------------- SQLite

class TsSQLite(TsBase, tl.SQLiteEngine):
    name = "sqlite"
    FILE = "tslane.sqlite"
    BULK_PATH = "executemany inside one transaction (SQLite has no bulk loader in its Python client), indexes created after"

    def open(self, store, run_dir, writable):
        if not self.fresh:
            super().open(store, run_dir, writable)
            return
        import sqlite3
        os.makedirs(run_dir, exist_ok=True)
        self.sqlite3 = sqlite3
        self.cx = sqlite3.connect(os.path.join(run_dir, self.FILE), isolation_level=None)
        self.cx.execute("PRAGMA journal_mode=WAL")
        self.cx.execute(f"PRAGMA synchronous={'FULL' if self.durability == 'strict' else 'NORMAL'}")

    def ingest_bulk(self, schema, batches, run_dir):
        self.begin()
        for batch in batches:
            for m, rows in batch.items():
                self.many(self.insert_sql(m), rows)
        self.commit()
        t0 = time.perf_counter()
        self.create_indexes(schema)
        return {"path": self.BULK_PATH, "batches": 1, "index_build_s": time.perf_counter() - t0}

    def load(self, data_dir, store):
        import sqlite3
        os.makedirs(store, exist_ok=True)
        path = os.path.join(store, self.FILE)
        for suffix in ("", "-wal", "-shm"):
            if os.path.exists(path + suffix):
                os.remove(path + suffix)
        prep = data.prepare_batches(data.files_of(data_dir), 10_000)
        self.sqlite3 = sqlite3
        self.cx = sqlite3.connect(path, isolation_level=None)
        self.cx.execute("PRAGMA journal_mode=WAL")
        self.cx.execute("PRAGMA synchronous=NORMAL")       # the relaxed class's setting; the bulk path takes no class
        t0 = time.time()
        self.create_schema(prep[0], with_indexes=False)
        info = self.ingest(prep, "bulk")
        self.exec("ANALYZE")
        self.exec("PRAGMA wal_checkpoint(TRUNCATE)")
        build = time.time() - t0
        counts = self.counts()
        self.close()
        return {"build_s": build, "rows": counts, "store_bytes": os.path.getsize(path), "load_mode": "bulk", "bulk_path": info["path"], "indexes": self.index_plan()}


# ---------------------------------------------------------------- DuckDB

class TsDuckDB(TsBase, tl.DuckDBEngine):
    name = "duckdb"
    FILE = "tslane.duckdb"
    BULK_PATH = "COPY FROM a CSV file written before the clock, indexes created after"
    TXN_PATH = "one transaction per batch, multi-row INSERT ... VALUES of 500 rows (DuckDB's row-at-a-time insert is not its write path), indexes maintained by every insert"
    ROWS_PER_STATEMENT = 500

    def open(self, store, run_dir, writable):
        if not self.fresh:
            super().open(store, run_dir, writable)
            return
        import duckdb
        self.duckdb = duckdb
        os.makedirs(run_dir, exist_ok=True)
        self.cx = duckdb.connect(os.path.join(run_dir, self.FILE), config={"memory_limit": self.duckdb_memory_limit()})

    def many(self, sql, rows):
        head, n = sql.split(" VALUES ")[0], len(rows[0]) if rows else 0
        for i in range(0, len(rows), self.ROWS_PER_STATEMENT):
            chunk = rows[i:i + self.ROWS_PER_STATEMENT]
            self.cx.execute(f"{head} VALUES " + ",".join(["(" + ",".join(["?"] * n) + ")"] * len(chunk)), [v for r in chunk for v in r])

    def class_flag(self):
        # fsync at commit and no setting to turn it off: strict by construction, so it is stricter than the relaxed class (design 3.0, 6.6)
        return "stricter" if self.durability == "relaxed" else None

    def bulk_prepare(self, prep, run_dir):
        t0 = time.perf_counter()
        schema, batches, _ = prep
        files = {m: open(os.path.join(run_dir, f"{m}.csv"), "w", newline="") for m in schema.m}
        try:
            writers = {m: csv.writer(f) for m, f in files.items()}
            for batch in batches:
                for m, rows in batch.items():
                    writers[m].writerows(rows)
        finally:
            for f in files.values():
                f.close()
        self.csv_dir = run_dir
        return time.perf_counter() - t0

    def ingest_bulk(self, schema, batches, run_dir):
        for m in schema.m:
            self.exec(f"COPY {m} FROM '{os.path.join(self.csv_dir, m + '.csv')}' (FORMAT csv, HEADER false)")
        t0 = time.perf_counter()
        self.create_indexes(schema)
        return {"path": self.BULK_PATH, "batches": 1, "index_build_s": time.perf_counter() - t0}

    def load(self, data_dir, store):
        import duckdb
        os.makedirs(store, exist_ok=True)
        path = os.path.join(store, self.FILE)
        for suffix in ("", ".wal"):
            if os.path.exists(path + suffix):
                os.remove(path + suffix)
        prep = data.prepare_batches(data.files_of(data_dir), 10_000)
        self.duckdb = duckdb
        self.cx = duckdb.connect(path, config={"memory_limit": self.duckdb_memory_limit()})
        t0 = time.time()
        self.create_schema(prep[0], with_indexes=False)
        tmp = os.path.join(store, "csv")
        os.makedirs(tmp, exist_ok=True)
        self.bulk_prepare(prep, tmp)
        info = self.ingest(prep, "bulk")
        self.exec("CHECKPOINT")
        build = time.time() - t0
        counts = self.counts()
        self.close()
        shutil.rmtree(tmp, ignore_errors=True)
        return {"build_s": build, "rows": counts, "store_bytes": os.path.getsize(path), "load_mode": "bulk", "bulk_path": info["path"], "indexes": self.index_plan()}


# ---------------------------------------------------------------- the roster's other engines

class StubEngine(tl.Engine):
    """An engine of the design's roster whose class is not written yet. Every cell ends `not run` with this reason (a result, not a missing row)."""
    STUB = True
    reason = "the engine class is a stub: not implemented in this harness"
    FORMS, SCAN_CELLS, CANNOT = {}, set(), {}

    def load(self, data_dir, store):
        raise NotImplementedError(self.reason)

    open = load


def _stub(name, klass, reason=None, cannot=None):
    attrs = {"name": name, "klass": klass, "CANNOT": cannot or {}}
    if reason:
        attrs["reason"] = reason
    return type("Stub_" + name, (StubEngine,), attrs)


# Design 3.8: the generator cannot produce three query types for CrateDB (it exits with an error), so for that engine they are `cannot`, and the cell says so.
CRATE_CANNOT = {q: "the TSBS query generator exits with an error for this query type on CrateDB (design 3.8)" for q in ("cpu-max-all-1", "cpu-max-all-8", "high-cpu-all")}

ENGINES = {c.name: c for c in (TsSQLite, TsDuckDB)}
STUBS = {
    "postgresql": _stub("postgresql", "served", "the reference text for PostgreSQL is generated (`print-queries`) but its container adapter is not written in this kit: "
                        "design 3.8 wants the agreed output of PostgreSQL and DuckDB as the reference, and this kit gives the agreement of SQLite and DuckDB until it is"),
    **{n: _stub(n, k, cannot=CRATE_CANNOT if n == "cratedb" else None) for n, k in (
        ("arangodb", "served"), ("arcadedb_embedded", "in-process"), ("arcadedb_server", "served"), ("cratedb", "served"), ("mongodb", "served"),
        ("questdb", "served"), ("redis", "served"), ("surrealdb_embedded", "in-process"), ("surrealdb_server", "served"), ("timescaledb", "served"))},
}
