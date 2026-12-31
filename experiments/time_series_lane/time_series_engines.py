"""Engines of the time-series lane. Two run here, as the reference adapters of the design (3.8: the reference answer is the agreed output of two independent
implementations, and the two that run in-process with a Python client in this repository are SQLite and DuckDB), on plain tables. They reuse the table
lanes' engine classes (open of a store or a copy of it, settings read-back) and add what the lane needs, with the durability classes of design 3.0 (`bounded_class`: the
class `bounded` of every timed write, the `strict` check cell). Every engine of the design's
roster that this harness does not run is a stub whose cells are rows that say `not run` and why.

THE ADAPTER INTERFACE (what the harness calls; `TsBase` documents the defaults):

  load(data_dir, store)                  bulk-load the data into a store for the read cells; returns {build_s, rows, bulk_path, indexes}
  open(store, run_dir, writable)         a store, a copy of it, or (with `fresh` set) an empty database in `run_dir` for an ingest cell
  settings(), expected_settings()        read back from the running engine, never assumed (design 3.0); `settings_ok()` compares them
  class_flag()                           None, `stricter` (syncs at every commit and cannot be turned down) or `class unreachable`, from design 6.6: read back onto the row
  durability_fields()                    the class, the setting asked (words of 6.6), the setting read back, the loss window: onto every row
  ingest(prep)                           the documented bulk path; the clock is the caller's. Returns {path, batches, index_build_s, ...}
  bulk_prepare(prep, run_dir)            work a bulk path needs before its clock (writing the file that COPY reads); returns seconds
  counts(), state_digests()              per-table row count and the order-independent row hash, to check the loaded state against the manifest
  append_step({measurement: rows})       the `append` cell (#908): one time step in one transaction, in the vendor's form for steady small writes (`APPEND_FORM`)
  newest(measurement, t)                 its check: the rows from time `t` on, in the column order of the load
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
TL = os.path.join(os.path.dirname(HERE), "table_lanes")
for p_ in (HERE, TL):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import time_series_data as data  # noqa: E402
import table_engines as tl  # noqa: E402
import memory_peak  # noqa: E402
import hostjob  # noqa: E402
import table_engine_surrealdb as tse  # noqa: E402
import table_engine_arangodb as tar  # noqa: E402

EXP = os.path.dirname(HERE)
if EXP not in sys.path:
    sys.path.insert(0, EXP)
import arcadedb_build as ab  # noqa: E402
import vendor_memory  # noqa: E402
import time_limits  # noqa: E402
import bounded_class as bc  # noqa: E402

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
        return f'SELECT {cols} FROM cpu{where}{extra} ORDER BY {HOST_COL}, "time"'
    if kind == "last":
        cols = ", ".join([f"c.{HOST_COL}", 'c."time"'] + [f"c.{_q(f)}" for f in fields])
        return (
            f'SELECT {cols} FROM cpu c JOIN (SELECT {HOST_COL}, max("time") AS t FROM cpu GROUP BY {HOST_COL}) m '
            f'ON c.{HOST_COL} = m.{HOST_COL} AND c."time" = m.t ORDER BY c.{HOST_COL}'
        )
    if kind == "toplimit":
        return (
            f'SELECT "time" - ("time" % {w}) AS bucket, max({mets[0]}) FROM cpu WHERE "time" < {int(b["end"])} '
            f"GROUP BY bucket ORDER BY bucket DESC LIMIT {spec['limit']}"
        )
    raise ValueError(kind)


def timescale_text(qid, b, fields):
    """The statement TSBS generates for TimescaleDB for one query type (`cmd/tsbs_generate_queries/databases/timescaledb/devops.go`, the variant with the tags in the `cpu` table: no `tags` join),
    for one binding. The three differences from the lane's common text are the three TSBS makes: a bucket is `time_bucket` (the integer form, `time` being the epoch second here, where TSBS
    has a timestamp and writes `time_bucket('60 seconds', time)`), the double group-by is the `cpu_avg` CTE of TSBS, and the last point is `SELECT DISTINCT ON (hostname) ... ORDER BY hostname,
    time DESC`. Where TSBS writes `SELECT *`, the select list is the lane's columns (hostname, time, the readings), so that every engine's answer has the same shape. The statements that TSBS
    writes the same as the lane's text (the high-CPU query types) are not repeated. Returns None for such a query type."""
    spec = data.QUERIES[qid]
    kind = spec["kind"]
    mets = [_q(m) for m in b.get("metrics", [])]
    hosts = ", ".join("'" + _q(h) + "'" for h in b.get("hosts", []))
    hp = f"{HOST_COL} IN ({hosts})" if spec["hosts"] != "all" else ""
    win = f'"time" >= {int(b["start"])} AND "time" < {int(b["end"])}' if "start" in b else ""
    where = " AND ".join(x for x in (hp, win) if x)
    where = f" WHERE {where}" if where else ""
    w = spec.get("bucket")
    bucket = f'time_bucket({w}::bigint, "time")'
    if kind == "groupby":
        aggs = ", ".join(f"max({m})" for m in mets)
        return f"SELECT {bucket} AS bucket, {aggs} FROM cpu{where} GROUP BY bucket ORDER BY bucket ASC"
    if kind == "double":
        inner = ", ".join(f"avg({m}) AS mean_{m}" for m in mets)
        outer = ", ".join(f"mean_{m}" for m in mets)
        return (
            f"WITH cpu_avg AS (SELECT {bucket} AS bucket, {HOST_COL}, {inner} FROM cpu{where} GROUP BY bucket, {HOST_COL}) "
            f"SELECT bucket, {HOST_COL}, {outer} FROM cpu_avg ORDER BY bucket, {HOST_COL}"
        )
    if kind == "last":
        cols = ", ".join([HOST_COL, '"time"'] + [_q(f) for f in fields])
        return f'SELECT DISTINCT ON ({HOST_COL}) {cols} FROM cpu ORDER BY {HOST_COL}, "time" DESC'
    if kind == "toplimit":
        return (
            f'SELECT {bucket} AS bucket, max({mets[0]}) FROM cpu WHERE "time" < {int(b["end"])} '
            f"GROUP BY bucket ORDER BY bucket DESC LIMIT {spec['limit']}"
        )
    return None


# ---------------------------------------------------------------- the shared part of an engine


class TsBase:
    """What the reference adapters share: tables from the schema the data states, indexes, the bulk load and the state digests. A subclass names its
    SQL types, its bulk path and how it connects (it also inherits the table lanes' engine class for `open`, `settings` and the classes)."""

    FORMS = {}  # query id -> [method names in the order tried]; default [`sql`]
    SCAN_CELLS = set()  # query ids that run as a scan on this engine
    TYPES = {"i": "BIGINT", "f": "DOUBLE"}
    TAG_TYPE = "TEXT"
    BULK_PATH = ""
    fresh = False  # set before `open` by an ingest cell: an empty database in the run directory
    CANNOT = {}  # query id -> reason, for an engine whose documented tooling cannot express a query (design 3.8)
    DESIGN_ROW = None  # the key of this engine's row in design 6.6 (`bounded_class.ROWS`)

    def __init__(self, cpus="0-5", mem_gb=6, durability=bc.DEFAULT_CLASS, **kw):
        """The class is this kit's own rule (`bounded_class.check_class`); the table lanes' constructor is called without a class."""
        bc.check_class(durability)
        super().__init__(cpus, mem_gb, **kw)
        self.durability = durability
        self.schema = None

    # -- schema
    def ddl(self, schema):
        out = []
        for m, (tags, fields) in schema.m.items():
            cols = (
                [f"{_q(t)} {self.TAG_TYPE}" for t in tags]
                + ['"time" BIGINT']
                + [f"{_q(f)} {self.TYPES[k]}" for f, k in fields]
            )
            out.append(f"CREATE TABLE {_q(m)} ({', '.join(cols)})")
        return out

    def index_ddl(self, schema):
        out = []
        for m in schema.m:
            out.append(f'CREATE INDEX ix_{m}_host_time ON {m} ({HOST_COL}, "time")')
            out.append(f'CREATE INDEX ix_{m}_time ON {m} ("time")')
        return out

    def index_plan(self):
        return [
            "every measurement: (hostname, time) and (time), created after the load, inside the clock of the load",
            "no index on the tags other than hostname; the five query types that read all hosts scan the window",
        ]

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

    def ingest(self, prep, run_dir=None):
        schema, batches, _ = prep
        return self.ingest_bulk(schema, batches, run_dir)

    # -- append (#908). This default is SQLite's and HumemDB's: the rows of each table with `executemany`, all tables of the step in one transaction, so one
    # commit per step (https://sqlite.org/lang_transaction.html, https://docs.python.org/3/library/sqlite3.html#sqlite3.Cursor.executemany; HumemDB runs on SQLite's file and takes the same calls).
    APPEND_FORM = "one transaction per time step, `executemany` INSERT per table"
    APPEND_ATOMIC = True

    def append_step(self, step):
        self.begin()
        try:
            for m, rows in step.items():
                self.many(self.insert_sql(m), rows)
        except BaseException:
            self.rollback()
            raise
        self.commit()

    def newest(self, m, t):
        return self.fetch(f'SELECT * FROM {m} WHERE "time" >= {int(t)}')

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
        """None, `stricter` or `class unreachable`, from the Flag column of design 6.6 for this engine's row."""
        return bc.flag_of(self.DESIGN_ROW)

    def durability_readback(self):
        return dict(self.settings(), class_flag=self.class_flag())

    def durability_fields(self):
        """What the row says about its class: the setting asked (words of 6.6), the setting read back from the running engine (never the one asked for), the loss
        window of 6.6, and the flag. When the read-back cannot be taken the row says so."""
        try:
            back = self.durability_readback()
        except Exception as e:  # noqa: BLE001
            back = {"error": f"{type(e).__name__}: {e}"[:200]}
        out = bc.row_fields(self.DESIGN_ROW, self.durability, back) if self.DESIGN_ROW else bc.not_in_design(self.name)
        out["durability_readback"] = back
        out["durability_class_engine"] = self.durability
        out["durability_flag"] = self.class_flag()
        return out

    def run_stats(self):
        return self.durability_fields()


# ---------------------------------------------------------------- SQLite


class TsKeyedLayout:
    """The table layout of the two SQLite-file engines (SQLite and HumemDB, humemai/mmdbbench#788), one definition so that the two cannot differ: the table is keyed by its primary key `(hostname, time)` and declared
    `WITHOUT ROWID` (the table's own order), and the one secondary index is `(time)`, created after the load. HumemDB documents `WITHOUT ROWID` for time series, and SQLite is the measure of HumemDB's overhead.
    A measurement without the host tag stays a rowid table with the `(time)` index only."""

    def ddl(self, schema):
        out = []
        for m, (tags, fields) in schema.m.items():
            cols = (
                [f"{_q(t)} {self.TAG_TYPE} NOT NULL" if t == HOST_COL else f"{_q(t)} {self.TAG_TYPE}" for t in tags]
                + ['"time" BIGINT NOT NULL']
                + [f"{_q(f)} {self.TYPES[k]}" for f, k in fields]
            )
            key = f', PRIMARY KEY ({HOST_COL}, "time")) WITHOUT ROWID' if HOST_COL in tags else ")"
            out.append(f"CREATE TABLE {_q(m)} ({', '.join(cols)}{key}")
        return out

    def index_ddl(self, schema):
        return [f'CREATE INDEX ix_{m}_time ON {m} ("time")' for m in schema.m]

    def index_plan(self):
        return [
            "every measurement: the primary key (hostname, time) as WITHOUT ROWID (the table's own order), and (time), the second created after the load, inside the clock of the load",
            "no index on the tags other than hostname; the five query types that read all hosts scan the window",
        ]


class TsSQLite(TsKeyedLayout, TsBase, tl.SQLiteEngine):
    name = "sqlite"
    FILE = "time_series_lane.sqlite"
    BULK_PATH = (
        "executemany inside one transaction (SQLite has no bulk loader in its Python client), indexes created after"
    )
    DESIGN_ROW = "sqlite"
    PRAGMA_SYNC = {
        bc.BOUNDED: "NORMAL",
        bc.STRICT: "FULL",
    }  # design 6.6: WAL with `synchronous=NORMAL` is `bounded`, `synchronous=FULL` is `strict`

    def open(self, store, run_dir, writable):
        if not self.fresh:
            super().open(store, run_dir, writable)
        else:
            import sqlean as sqlite3  # the pinned SQLite, sqlite_pin.py

            os.makedirs(run_dir, exist_ok=True)
            self.sqlite3 = sqlite3
            self.cx = sqlite3.connect(
                os.path.join(run_dir, self.FILE), isolation_level=None, timeout=time_limits.QUERY_LIMIT_S
            )
            self.cx.execute("PRAGMA journal_mode=WAL")
        self.cx.execute(
            f"PRAGMA synchronous={self.PRAGMA_SYNC[self.durability]}"
        )  # the class, set explicitly and read back (`settings`)

    def expected_settings(self):
        return {"synchronous": self.PRAGMA_SYNC[self.durability]}

    def durability_readback(self):
        s = self.settings()  # PRAGMA journal_mode; PRAGMA synchronous (design 6.6)
        return {"synchronous": s["synchronous"], "journal_mode": s["journal_mode"], "class_flag": self.class_flag()}

    def ingest_bulk(self, schema, batches, run_dir):
        self.begin()
        for batch in batches:
            for m, rows in batch.items():
                self.many(self.insert_sql(m), rows)
        self.commit()
        t0 = time.perf_counter()
        memory_peak.stage("index")
        self.create_indexes(schema)
        return {"path": self.BULK_PATH, "batches": 1, "index_build_s": time.perf_counter() - t0}

    def load(self, data_dir, store):
        import sqlean as sqlite3  # the pinned SQLite, sqlite_pin.py

        os.makedirs(store, exist_ok=True)
        path = os.path.join(store, self.FILE)
        for suffix in ("", "-wal", "-shm"):
            if os.path.exists(path + suffix):
                os.remove(path + suffix)
        prep = data.prepare_batches(data.files_of(data_dir), 10_000)
        self.sqlite3 = sqlite3
        self.cx = sqlite3.connect(path, isolation_level=None, timeout=time_limits.QUERY_LIMIT_S)
        self.cx.execute("PRAGMA journal_mode=WAL")
        self.cx.execute(
            f"PRAGMA synchronous={self.PRAGMA_SYNC[self.durability]}"
        )  # the class, set explicitly (the load commits once at its end)
        t0 = time.time()
        memory_peak.stage("data")
        self.create_schema(prep[0], with_indexes=False)
        info = self.ingest(prep)
        memory_peak.stage("finish")
        self.exec("ANALYZE")
        self.exec("PRAGMA wal_checkpoint(TRUNCATE)")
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


# ---------------------------------------------------------------- DuckDB


# ---------------------------------------------------------------- PostgreSQL (a container, plain tables)


class TsDuckDB(TsBase, tl.DuckDBEngine):
    name = "duckdb"
    FILE = "time_series_lane.duckdb"
    BULK_PATH = "COPY FROM a CSV file written before the clock, indexes created after"
    DESIGN_ROW = "duckdb"
    # its guide asks for many rows in one INSERT, and warns against one statement per row, which is what `executemany` sends (https://duckdb.org/docs/current/data/insert)
    APPEND_FORM = "one transaction per time step, one multi-row INSERT per table"

    def open(self, store, run_dir, writable):
        if not self.fresh:
            super().open(store, run_dir, writable)
            return
        import duckdb

        self.duckdb = duckdb
        os.makedirs(run_dir, exist_ok=True)
        self.cx = duckdb.connect(os.path.join(run_dir, self.FILE), config=self.duckdb_config())

    def append_step(self, step):
        self.begin()
        try:
            for m, rows in step.items():
                row = "(" + ", ".join(["?"] * len(rows[0])) + ")"
                self.exec(f"INSERT INTO {m} VALUES {', '.join([row] * len(rows))}", [v for r in rows for v in r])
        except BaseException:
            self.rollback()
            raise
        self.commit()

    def durability_readback(self):
        """The read-back of 6.6 (`SELECT name, value FROM duckdb_settings()`, the wal, sync and checkpoint entries). `fsync_mode=NONE` skips the sync
        at commit, but DuckDB warns that it may corrupt the file after a crash of the system, so the default stays (flagged `stricter` by design 6.6)."""
        rows = self.cx.execute(
            "SELECT name, value FROM duckdb_settings() WHERE name ILIKE '%wal%' OR name ILIKE '%sync%' OR name ILIKE '%checkpoint%' ORDER BY name"
        ).fetchall()
        return {
            "fsync": "at commit",
            "duckdb_settings": {n: v for n, v in rows},
            "class_flag": self.class_flag(),
        }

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
        memory_peak.stage("index")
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
        self.cx = duckdb.connect(path, config=self.duckdb_config())
        t0 = time.time()
        memory_peak.stage("data")
        self.create_schema(prep[0], with_indexes=False)
        tmp = os.path.join(store, "csv")
        os.makedirs(tmp, exist_ok=True)
        memory_peak.aside("prepare", lambda: self.bulk_prepare(prep, tmp))
        info = self.ingest(prep)
        memory_peak.stage("finish")
        self.exec("CHECKPOINT")
        build = time.time() - t0
        memory_peak.stage("check")
        counts = self.counts()
        self.close()
        shutil.rmtree(tmp, ignore_errors=True)
        return {
            "build_s": build,
            "rows": counts,
            "store_apparent_bytes": os.path.getsize(path),
            "bulk_path": info["path"],
            "indexes": self.index_plan(),
        }


class TsPostgres(TsBase, tl.PostgresEngine):
    """PostgreSQL in a container (`tl.PG_IMAGE`, pinned by digest) on plain tables: one per measurement, the same layout, the same SQL text and the same indexes as the reference
    engines (design 3.8: the agreed output of PostgreSQL and DuckDB is the reference), through psycopg, autocommit. Bulk path: `COPY FROM STDIN` (PostgreSQL's documented bulk-load
    path), indexes built after the load inside the clock. The class is `synchronous_commit` as a server flag at the start of the container (`off` for `bounded`, `on` for `strict`, `fsync` on
    at both, design 6.6), read back with `SHOW`; one container per run on a clone of the loaded volume, or on an empty volume for an ingest cell (`fresh`). The sync calls of a served
    engine are counted on the server side by the durability audit (docs/durability-audit.md), not under this kit's tracer, so `qualify` records them as `not run` for this class. `avg` of an integer
    column is a `numeric` in PostgreSQL: the answer is read as a float, as the other engines return it."""

    name = "postgresql"
    klass = "served"
    DBNAME = "tslane"
    DESIGN_ROW = "postgresql"
    IMAGE = tl.PG_IMAGE
    TYPES = {"i": "BIGINT", "f": "DOUBLE PRECISION"}
    BULK_PATH = "`COPY FROM STDIN` per measurement (PostgreSQL's documented bulk-load path), indexes created after"

    def __init__(self, cpus="0-5", mem_gb=6, durability=bc.DEFAULT_CLASS, **kw):
        super().__init__(cpus, mem_gb, durability, **kw)
        self.cname = self.run_vol = None

    @classmethod
    def unavailable_reason(cls):
        import importlib.util
        import subprocess

        if importlib.util.find_spec("psycopg") is None:
            return "the psycopg package is not installed in this environment"
        if not shutil.which("docker"):
            return "docker is not available"
        r = subprocess.run(["docker", "image", "inspect", cls.IMAGE], capture_output=True, text=True)
        return None if r.returncode == 0 else f"the image {cls.IMAGE} is not present (docker pull it)"

    def _flags(self):
        return ("-c", f"synchronous_commit={self.CLASS_SETTINGS[self.durability]['synchronous_commit']}")

    def _connect(self):
        return self.psycopg.connect(
            host="127.0.0.1", port=self.port, user="postgres", password="bench", dbname=self.DBNAME, autocommit=True
        )

    def _create_db(self, cx0):
        cx0.execute(f"CREATE DATABASE {self.DBNAME}")
        cx0.close()

    # multi-row INSERT in one transaction, the form both vendors document for steady inserts (COPY is their bulk path):
    # https://www.postgresql.org/docs/current/dml-insert.html, https://www.tigerdata.com/docs/build/data-management/write-data/insert
    APPEND_FORM = "one transaction per time step, one multi-row INSERT per table"

    def append_step(self, step):
        with self.cx.transaction():
            for m, rows in step.items():
                row = "(" + ", ".join(["%s"] * len(rows[0])) + ")"
                self.cx.execute(f"INSERT INTO {m} VALUES {', '.join([row] * len(rows))}", [v for r in rows for v in r])

    def _copy(self, batches):
        with self.cx.cursor() as cur:
            for batch in batches:
                for m, rows in batch.items():
                    with cur.copy(f"COPY {m} FROM STDIN") as cp:
                        for r in rows:
                            cp.write_row(r)

    def ingest_bulk(self, schema, batches, run_dir):
        self._copy(batches)
        t0 = time.perf_counter()
        memory_peak.stage("index")
        self.create_indexes(schema)
        return {"path": self.BULK_PATH, "batches": 1, "index_build_s": time.perf_counter() - t0}

    def load(self, data_dir, store):
        import json
        import uuid

        os.makedirs(store, exist_ok=True)
        prep = data.prepare_batches(data.files_of(data_dir), 10_000)
        vol = f"ts_pg_golden_{uuid.uuid4().hex[:8]}"
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, vol)
        t0 = time.time()
        memory_peak.stage("data")
        self._create_db(self._start(vol, None, self._flags()))
        self.cx = self._connect()
        self.create_schema(prep[0], with_indexes=False)
        info = self.ingest(prep)
        memory_peak.stage("finish")
        self.exec("ANALYZE")
        self.exec("CHECKPOINT")
        build = time.time() - t0
        memory_peak.stage("check")
        counts = self.counts()
        self.cx.close()
        self.cx = None
        tl._sh("docker", "stop", "-t", "120", self.cname)
        tl.remove_container(self.cname, check=True)
        self.cname = None
        with open(os.path.join(store, "store.json"), "w") as fh:
            json.dump({"volume": vol, "image": self.IMAGE}, fh)
        return {
            "build_s": build,
            "rows": counts,
            "volume": vol,
            "bulk_path": info["path"],
            "indexes": self.index_plan(),
        }

    def open(self, store, run_dir, writable):
        if not self.fresh:
            tl.PostgresEngine.open(self, store, run_dir, writable)
            return
        import uuid

        self.run_vol = f"ts_pg_run_{uuid.uuid4().hex[:10]}"
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, self.run_vol)
        self._create_db(self._start(self.run_vol, None, self._flags()))
        self.cx = self._connect()

    def durability_readback(self):
        s = self.settings()
        return {
            "synchronous_commit": s["synchronous_commit"],
            "fsync": s["fsync"],
            "wal_writer_delay": s["wal_writer_delay"],
            "class_flag": self.class_flag(),
        }

    def sql(self, qid, binding):
        import decimal

        text = sql_text(qid, binding, self.cpu_fields())
        # no parameters at all: psycopg reads a `%` of the text as a placeholder when a parameter list is passed, and the bucket is `"time" - ("time" % width)`
        return [
            tuple(float(v) if isinstance(v, decimal.Decimal) else v for v in r)
            for r in self.cx.execute(text).fetchall()
        ]

    run_stats_cgroup = tl.PostgresEngine.run_stats

    def run_stats(self):
        return {**TsBase.run_stats(self), **self.run_stats_cgroup()}


# ---------------------------------------------------------------- TimescaleDB (PostgreSQL with the extension; the same SQL on a hypertable)

TIMESCALE_IMAGE = os.environ.get(
    "TSLANE_TIMESCALE_IMAGE",
    "timescale/timescaledb@sha256:af11314fa86e7b62287441aea87c24411999562c09126c90781104f57609b5de",
)  # 2.32.3-pg18, the pin of COMPARATORS.md
HYPERTABLE_CHUNK_S = 43200  # 12 hours in epoch seconds, the chunk interval of TSBS's own TimescaleDB loader (`-chunk-time 12h`); `time` is a BIGINT of epoch seconds here


class TsTimescale(TsPostgres):
    """TimescaleDB 2.32.3 on PostgreSQL 18 in a container (`TIMESCALE_IMAGE`, pinned by digest): the PostgreSQL class with the extension created in the database and each measurement turned into a
    hypertable on `time` (chunks of 12 hours, the TSBS loader's default; the `time` column stays the BIGINT of epoch seconds of every other engine, so a query type has two forms: the statements TSBS
    generates for TimescaleDB, with `time_bucket`, are the first, and the lane's common text, with no `time_bucket`, the second, #879). `create_hypertable` is called with `create_default_indexes => false`, so the indexes are the lane's own `(hostname, time)` and `(time)`, created after the
    load like every engine's. Bulk path: `COPY FROM STDIN` into the hypertable. The class is `synchronous_commit` as for PostgreSQL (the server is the same, design 6.6), read back with `SHOW`;
    telemetry is off. One container per run on a clone of the loaded volume, or on an empty volume for an ingest cell."""

    name = "timescaledb"
    DESIGN_ROW = "timescaledb"
    IMAGE = TIMESCALE_IMAGE
    # The first form of a query type is the statement TSBS generates for TimescaleDB (`tsbs`: `time_bucket`, the `cpu_avg` CTE, `DISTINCT ON`); the second is the lane's common text (`sql`, the form
    # of every plain SQL engine). The answer of either must equal the oracle's; the first to do so is the form that is timed (`answered`, the second `rewrite`), #879.
    FORMS = {q: ["tsbs", "sql"] for q, spec in data.QUERIES.items() if spec["kind"] != "high"}
    BULK_PATH = "`COPY FROM STDIN` into each hypertable (the documented bulk path of PostgreSQL, which TimescaleDB inherits), indexes created after"

    def _start(self, volume, data_dir=None, flags=()):
        import subprocess
        import uuid

        cname = f"ts-tsdb-{uuid.uuid4().hex[:10]}"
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
            *hostjob.container_cpu_flags(self.cpus),
            *tl.memory_flags(tl.docker_memory(self.mem_gb)),
            "--shm-size",
            "1g",
            "-e",
            "POSTGRES_PASSWORD=bench",
            "-v",
            f"{volume}:/var/lib/postgresql",
            "-p",
            "127.0.0.1::5432",
            self.IMAGE,
            "postgres",
            *self.memory_flags(),
            "-c",
            "timescaledb.telemetry_level=off",
            *flags,
        ]
        self.cname = cname  # recorded before the container exists, so close() removes it however `docker run -d` ends
        with tl.term_deferred():
            r = subprocess.run(args, capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError("docker run failed: " + r.stderr.strip()[:300])
        port = int(tl._sh("docker", "port", cname, "5432/tcp").stdout.split("\n")[0].split(":")[-1].strip())
        import psycopg

        self.psycopg = psycopg
        deadline = time.time() + 600
        while True:
            try:
                cx = psycopg.connect(
                    host="127.0.0.1",
                    port=port,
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
                        "timescaledb did not start: "
                        + tl._sh("docker", "logs", "--tail", "5", cname, check=False).stderr[-300:]
                    )
                time.sleep(0.5)
        self.port = port
        return cx

    def ddl(self, schema):
        out = ["CREATE EXTENSION IF NOT EXISTS timescaledb"]
        for stmt, m in zip(TsBase.ddl(self, schema), schema.m):
            out += [
                stmt,
                f"SELECT create_hypertable('{_q(m)}', by_range('time', {HYPERTABLE_CHUNK_S}), create_default_indexes => false)",
            ]
        return out

    def index_plan(self):
        return [
            f"every measurement is a hypertable on `time` with chunks of {HYPERTABLE_CHUNK_S} s (12 hours), no default index"
        ] + TsBase.index_plan(self)

    def create_schema(self, schema, with_indexes):
        super().create_schema(schema, with_indexes)
        got = self.hypertables()
        if got != sorted(schema.m):
            raise RuntimeError(
                f"timescaledb reports hypertables {got} for the measurements {sorted(schema.m)}: a plain table would be a PostgreSQL row under this name"
            )

    def version(self):
        ext = self.cx.execute("SELECT extversion FROM pg_extension WHERE extname = 'timescaledb'").fetchone()[0]
        return (
            f"timescaledb {ext} on postgresql "
            + self.cx.execute("SHOW server_version").fetchone()[0]
            + " image "
            + self.IMAGE.split("@")[-1][:19]
        )

    def tsbs(self, qid, binding):
        """The statement of TSBS for TimescaleDB (`timescale_text`), run as the common text is: no parameters, decimals read as floats."""
        import decimal

        text = timescale_text(qid, binding, self.cpu_fields())
        return [
            tuple(float(v) if isinstance(v, decimal.Decimal) else v for v in r)
            for r in self.cx.execute(text).fetchall()
        ]

    def hypertables(self):
        """The hypertables the engine reports, read back (a measurement that is a plain table would be a silent PostgreSQL row under this name)."""
        return sorted(
            r[0] for r in self.cx.execute("SELECT hypertable_name FROM timescaledb_information.hypertables").fetchall()
        )


# ---------------------------------------------------------------- SurrealDB (embedded and served; plain SCHEMALESS tables, SurrealQL)


def _int_if_whole(v):
    return int(v) if isinstance(v, float) and v.is_integer() else v


def surql_text(qid, b, fields):
    """The SurrealQL of one query type for one binding (the engine does not take the lane's SQL text). SurrealDB has no time-series type, so the lane runs on plain tables, as for the
    SQL engines: `time` is the epoch second, a bucket is `math::floor(time / w) * w`, the aggregates are `math::max` and `math::mean` (SurrealQL function reference,
    https://surrealdb.com/docs/surrealql/functions/database/math). Returns (text, select list in order); the select list is how the result rows are put in column order."""
    spec = data.QUERIES[qid]
    kind = spec["kind"]
    mets = [_q(m) for m in b.get("metrics", [])]
    hosts = ", ".join("'" + _q(h) + "'" for h in b.get("hosts", []))
    hp = f"{HOST_COL} IN [{hosts}]" if spec["hosts"] != "all" else ""
    win = f"time >= {int(b['start'])} AND time < {int(b['end'])}" if "start" in b else ""
    where = " AND ".join(x for x in (hp, win) if x)
    where = f" WHERE {where}" if where else ""
    w = spec.get("bucket")
    bucket = f"math::floor(time / {w}) * {w}"
    if kind == "groupby":
        aggs = ", ".join(f"math::max({m}) AS a{i}" for i, m in enumerate(mets))
        return f"SELECT {bucket} AS bucket, {aggs} FROM cpu{where} GROUP BY bucket ORDER BY bucket", ["bucket"] + [
            f"a{i}" for i in range(len(mets))
        ]
    if kind == "double":
        aggs = ", ".join(f"math::mean({m}) AS a{i}" for i, m in enumerate(mets))
        return (
            f"SELECT {bucket} AS bucket, {HOST_COL}, {aggs} FROM cpu{where} GROUP BY bucket, {HOST_COL} ORDER BY bucket, {HOST_COL}",
            ["bucket", HOST_COL] + [f"a{i}" for i in range(len(mets))],
        )
    if kind == "high":
        cols = [HOST_COL, "time"] + [_q(f) for f in fields]
        extra = f"{' AND ' if where else ' WHERE '}{_q('usage_user')} > {spec['threshold']}"
        return f"SELECT {', '.join(cols)} FROM cpu{where}{extra} ORDER BY {HOST_COL}, time", cols
    if kind == "toplimit":
        # a subquery on purpose: ordering after GROUP BY in the same statement sorts by the group key ascending on core 2.3.10 (the embedded pin)
        return (
            f"SELECT * FROM (SELECT {bucket} AS bucket, math::max({mets[0]}) AS a0 FROM cpu WHERE time < {int(b['end'])} GROUP BY bucket) "
            f"ORDER BY bucket DESC LIMIT {spec['limit']}",
            ["bucket", "a0"],
        )
    raise NotImplementedError(
        f"{qid}: no single SurrealQL statement is documented for this query type (SurrealQL has no join and no per-group pick of the newest row)"
    )


class SurrealTsMixin:
    """What the embedded and the served SurrealDB classes share: SCHEMALESS tables (a `DEFINE TABLE` per measurement, the tags, `time` as epoch seconds and the readings as fields), the
    bulk path `INSERT INTO t $docs RETURN NONE` (the SDK sends the documents as one parameter), record ids 1..n per measurement (so the state digest reads by id range), the two lane
    indexes as `DEFINE INDEX` on `(hostname, time)` and `(time)`, and the answers in SurrealQL. A subclass names how a statement is sent (`q`), where the indexes are defined, and its class."""

    BATCH = 1000
    INDEX_BEFORE_LOAD = False
    PAGE = 50_000
    BULK_PATH = ""

    def q(self, sql, vars=None):
        raise NotImplementedError

    def ddl(self, schema):
        return [f"DEFINE TABLE {_q(m)} SCHEMALESS" for m in schema.m]

    def index_ddl(self, schema):
        out = []
        for m in schema.m:
            out.append(f"DEFINE INDEX ix_{m}_host_time ON {m} FIELDS {HOST_COL}, time")
            out.append(f"DEFINE INDEX ix_{m}_time ON {m} FIELDS time")
        return out

    def exec(self, s):
        return self.q(s)

    def create_schema(self, schema, with_indexes):
        self.schema = schema
        for m in schema.m:
            self.q(f"REMOVE TABLE IF EXISTS {_q(m)}")
        for s in self.ddl(schema):
            self.q(s)
        if self.INDEX_BEFORE_LOAD:
            for s in self.index_ddl(schema):
                self.q(s)

    def create_indexes(self, schema):
        raise NotImplementedError

    def ingest_bulk(self, schema, batches, run_dir):
        nxt = {m: 1 for m in schema.m}
        for batch in batches:
            for m, rows in batch.items():
                cols = schema.columns(m)
                for i in range(0, len(rows), self.BATCH):
                    docs = []
                    for r in rows[i : i + self.BATCH]:
                        d = dict(zip(cols, r))
                        d["id"] = nxt[m]
                        nxt[m] += 1
                        docs.append(d)
                    self.q(f"INSERT INTO {m} $docs RETURN NONE", {"docs": docs})
        t0 = time.perf_counter()
        if not self.INDEX_BEFORE_LOAD:
            memory_peak.stage("index")
            self.create_indexes(schema)
        return {"path": self.BULK_PATH, "batches": len(batches), "index_build_s": time.perf_counter() - t0}

    # one request holding one transaction with an INSERT of an array per table; the server assigns the record ids
    # (https://surrealdb.com/docs/reference/query-language/statements/insert, https://surrealdb.com/docs/reference/query-language/statements/begin)
    APPEND_FORM = "one BEGIN .. COMMIT request per time step, `INSERT INTO t $docs RETURN NONE` per table"

    def append_step(self, step):
        stmts, vars = [], {}
        for m, rows in step.items():
            cols = self.schema.columns(m)
            stmts.append(f"INSERT INTO {m} $d_{m} RETURN NONE;")
            vars[f"d_{m}"] = [dict(zip(cols, r)) for r in rows]
        resp = self.db.query_raw("\n".join(["BEGIN TRANSACTION;", *stmts, "COMMIT TRANSACTION;"]), vars)
        errs = tse._block_errors(resp)  # every statement's result: a cancelled block is not taken for a commit
        if errs:
            raise RuntimeError("SurrealDB transaction failed: " + "; ".join(f"{k}: {t}" for k, t in errs)[:400])

    def newest(self, m, t):
        cols = self.schema.columns(m)
        return [
            tuple(r.get(c) for c in cols)
            for r in self.q(f"SELECT {', '.join(cols)} FROM {m} WHERE time >= $t", {"t": t})
        ]

    def counts(self):
        out = {}
        for m in self.schema.m:
            r = self.q(f"SELECT count() AS n FROM {m} GROUP ALL")
            out[m] = int(r[0]["n"]) if r else 0
        return out

    def state_digests(self):
        out = {}
        n = self.counts()
        for m in self.schema.m:
            cols = self.schema.columns(m)
            d = data.TableDigest()
            for lo in range(1, n[m] + 1, self.PAGE):
                for r in self.q(f"SELECT {', '.join(cols)} FROM {m}:{lo}..{lo + self.PAGE}"):
                    d.add(tuple(r.get(c) for c in cols))
            out[m] = d.to_json()
        return out

    # -- queries
    def sql(self, qid, binding):
        text, cols = surql_text(qid, binding, self.cpu_fields())
        return [tuple(_int_if_whole(r.get(c)) if c == "bucket" else r.get(c) for c in cols) for r in self.q(text)]

    def lastpoint_per_host(self, qid, binding):
        """`lastpoint`, a named rewrite: SurrealQL has no per-group pick of the newest row and no join, so the hosts are read first (`GROUP BY hostname`) and the newest row of each is one
        statement served by the `(hostname, time)` index (`ORDER BY time DESC LIMIT 1`)."""
        cols = [HOST_COL, "time"] + [_q(f) for f in self.cpu_fields()]
        out = []
        for h in sorted(r[HOST_COL] for r in self.q(f"SELECT {HOST_COL} FROM cpu GROUP BY {HOST_COL}")):
            for r in self.q(
                f"SELECT {', '.join(cols)} FROM cpu WHERE {HOST_COL} = $h ORDER BY time DESC LIMIT 1", {"h": h}
            ):
                out.append(tuple(r.get(c) for c in cols))
        return out

    FORMS = {"lastpoint": ["sql", "lastpoint_per_host"]}
    SCAN_CELLS = {
        "cpu-max-all-1",
        "cpu-max-all-8",
        "double-groupby-1",
        "double-groupby-5",
        "double-groupby-all",
        "high-cpu-all",
        "groupby-orderby-limit",
    }


class TsSurrealEmbedded(SurrealTsMixin, TsBase, tl.Engine):
    """SurrealDB embedded: the Python SDK (`surrealdb[embedded]==3.0.0`, core 4.0.0, `COMPARATORS.md`) in the process on its SurrealKV store on disk. The indexes are defined before the load (the SDK's
    SurrealKV store failed on one post-load `DEFINE INDEX` at 6.0M rows, BUGS F41), so the row says the index build is spread through the ingest. The class is the `sync` option of the
    store path (`sync=1s` at `bounded`, `sync=every` at `strict`, design 6.6); the engine has no SurrealQL read-back, so the read-back is that path."""

    name = "surrealdb_embedded"
    klass = "in-process"
    OWN_JOB = True
    DESIGN_ROW = "surrealdb_embedded"
    INDEX_BEFORE_LOAD = True
    CLASS_SETTINGS = {bc.BOUNDED: {"sync": "1s"}, bc.STRICT: {"sync": "every"}}
    BULK_PATH = "`INSERT INTO t $docs RETURN NONE` through the SDK, 1,000 documents per statement, record id = row number; the two indexes defined before the load"
    DIRNAME = "time_series_surrealkv"

    def __init__(self, cpus="0-5", mem_gb=6, durability=bc.DEFAULT_CLASS, **kw):
        super().__init__(cpus, mem_gb, durability, **kw)
        self.db = None

    @classmethod
    def unavailable_reason(cls):
        import importlib.util

        return (
            None
            if importlib.util.find_spec("surrealdb")
            else "the surrealdb package is not installed in this environment"
        )

    def index_plan(self):
        return [
            "every measurement: DEFINE INDEX on (hostname, time) and on (time), defined before the load (BUGS F41: a post-load DEFINE INDEX failed on the SurrealKV store at 6.0M rows)"
        ]

    def _connect(self, path):
        import surreal_common
        from surrealdb import Surreal

        surreal_common.set_embedded_query_memory(self.mem_gb)
        self._opened_url = surreal_common.with_sync(
            "surrealkv://" + path, self.durability
        )  # read by the core when the store opens, read back by `settings`
        self.db = self.cx = Surreal(self._opened_url)
        self.db.use("bench", "timeseries")

    def q(self, sql, vars=None):
        return self.db.query(sql, vars).execute()[-1] if vars is not None else self.db.query(sql).execute()[-1]

    def load(self, data_dir, store):
        os.makedirs(store, exist_ok=True)
        path = os.path.join(store, self.DIRNAME)
        shutil.rmtree(path, ignore_errors=True)
        prep = data.prepare_batches(data.files_of(data_dir), 10_000)
        t0 = time.time()
        memory_peak.stage("data")
        self._connect(path)
        try:
            self.create_schema(prep[0], with_indexes=False)
            info = self.ingest(prep)
            counts = memory_peak.aside("check", self.counts)
        finally:
            self.close()
        return {"build_s": time.time() - t0, "rows": counts, "bulk_path": info["path"], "indexes": self.index_plan()}

    def open(self, store, run_dir, writable):
        path = os.path.join(run_dir, self.DIRNAME)
        shutil.rmtree(path, ignore_errors=True)
        os.makedirs(run_dir, exist_ok=True)
        if not self.fresh:
            tl.pagecache.copytree(
                os.path.join(store, self.DIRNAME), path
            )  # one store per run, on a copy of the loaded one
        self._connect(path)

    def probe_prepare(self):
        self.q("DEFINE TABLE ck SCHEMALESS")

    def probe_commit(self, i):
        self.q("CREATE ck SET x = 1")

    def close(self):
        if self.db is not None:
            try:
                self.db.close()
            except Exception:  # noqa: BLE001
                pass
            self.db = self.cx = None

    def version(self):
        import surreal_common

        return surreal_common.engine_stamp(self.db)

    def settings(self):
        import surreal_common

        return {"sync": surreal_common.sync_of(self._opened_url)}

    def is_syntax_error(self, exc):
        t = f"{type(exc).__name__}: {exc}"
        return isinstance(exc, NotImplementedError) or "Parse error" in t or "Invalid function/constant path" in t

    def run_stats(self):
        return TsBase.run_stats(self)


class TsSurrealServer(SurrealTsMixin, TsBase, tse.SurrealEngine):
    """SurrealDB served: the table lanes' container (`tse.SURREAL_IMAGE`, v4.1.5 pinned by digest) and client (the SDK over the WebSocket RPC, `surreal_common.served_client`), on RocksDB. The
    same SCHEMALESS tables, bulk path and SurrealQL as the embedded class; the two indexes are built after the load with `DEFINE INDEX ... CONCURRENTLY` and polled until `ready`, inside the
    clock. The class is the RocksDB path option of `surreal start` (`sync=1s` at `bounded`, `sync=every` at `strict`, design 6.6), read back from the server's startup log. The container's
    database is the table lanes' (`bench`, `tpch`): a name only."""

    name = "surrealdb_server"
    klass = "served"
    DESIGN_ROW = "surrealdb_served"
    IMAGE = tse.SURREAL_IMAGE
    BULK_PATH = "`INSERT INTO t $docs RETURN NONE` over the WebSocket RPC, 1,000 documents per statement, record id = row number; the two indexes built after the load (`CONCURRENTLY`, polled until `ready`)"

    def __init__(self, cpus="0-5", mem_gb=6, durability=bc.DEFAULT_CLASS, **kw):
        super().__init__(cpus, mem_gb, durability, **kw)
        self.cname = self.run_vol = None

    @classmethod
    def unavailable_reason(cls):
        import importlib.util
        import subprocess

        if importlib.util.find_spec("surrealdb") is None:
            return "the surrealdb package is not installed in this environment"
        if not shutil.which("docker"):
            return "docker is not available"
        r = subprocess.run(["docker", "image", "inspect", cls.IMAGE], capture_output=True, text=True)
        return None if r.returncode == 0 else f"the image {cls.IMAGE} is not present (docker pull it)"

    def index_plan(self):
        return [
            "every measurement: DEFINE INDEX on (hostname, time) and on (time) with CONCURRENTLY after the load, polled until ready, inside the clock of the load"
        ]

    def q(self, sql, vars=None):
        return self._retry(sql, vars)

    def create_indexes(self, schema):
        for m in schema.m:
            self._define_index(f"ix_{m}_host_time", m, [HOST_COL, "time"], False)
            self._define_index(f"ix_{m}_time", m, ["time"], False)

    def load(self, data_dir, store):
        import json
        import uuid

        os.makedirs(store, exist_ok=True)
        prep = data.prepare_batches(data.files_of(data_dir), 10_000)
        vol = f"ts_sdb_golden_{uuid.uuid4().hex[:8]}"
        self._prepare_volume(vol)
        t0 = time.time()
        memory_peak.stage("data")
        ok = False
        try:
            self._start(vol)
            self.retries = 0
            version = str(self.cx.version()).replace("surrealdb-", "")
            self.create_schema(prep[0], with_indexes=False)
            info = self.ingest(prep)
            counts = memory_peak.aside("check", self.counts)
            build = time.time() - t0
            memory_peak.stage("check")
            self.cx.close()
            self.cx = self.db = None
            tl._sh("docker", "stop", "-t", "120", self.cname)
            tl.remove_container(self.cname, check=True)
            self.cname = None
            ok = True
        finally:  # a failed load must not leave its container or its volume behind
            if not ok:
                self.cx = self.db = None
                tl.remove_container(self.cname or "none", check=False)
                tl._sh("docker", "volume", "rm", "-f", vol, check=False)
        with open(os.path.join(store, "store.json"), "w") as fh:
            json.dump({"volume": vol, "image": self.IMAGE}, fh)
        return {
            "build_s": build,
            "rows": counts,
            "volume": vol,
            "bulk_path": info["path"],
            "indexes": self.index_plan(),
            "server_version": version,
            "load_conflict_retries": self.retries,
        }

    def open(self, store, run_dir, writable):
        if not self.fresh:
            tse.SurrealEngine.open(self, store, run_dir, writable)
            return
        import uuid

        self.run_vol = f"ts_sdb_run_{uuid.uuid4().hex[:10]}"
        self._prepare_volume(self.run_vol)
        self._start(self.run_vol)

    def probe_prepare(self):
        self.q("DEFINE TABLE ck SCHEMALESS")

    def probe_commit(self, i):
        self.q("CREATE ck SET x = 1")

    def durability_readback(self):
        s = self.settings()
        return {
            "sync_mode": s["sync_mode"],
            "wal_flush_interval_ms": s["wal_flush_interval_ms"],
            "class_flag": self.class_flag(),
        }

    def run_stats(self):
        return {**TsBase.run_stats(self), **tse.SurrealEngine.run_stats(self)}


# ---------------------------------------------------------------- ArangoDB (a served engine; plain collections, AQL)


def _a(name):
    """An attribute of a document `d` in AQL (backticked, after the name check of `_q`)."""
    return "d.`" + _q(name) + "`"


def aql_text(qid, b, fields):
    """The AQL of one query type for one binding (the engine does not take the lane's SQL text). ArangoDB has no time-series type, so the lane runs on plain collections, as for the SQL
    engines: `time` is the epoch second, a bucket is `d.time - (d.time % w)` (AQL's `%` operator), the aggregates are the `MAX` and `AVERAGE` of `COLLECT ... AGGREGATE`, and the newest row of
    each host is a subquery with `SORT time DESC LIMIT 1` on the `(hostname, time)` index (AQL documentation, https://docs.arango.ai/arangodb/3.12/aql/). Returns (text, bind variables)."""
    spec = data.QUERIES[qid]
    kind = spec["kind"]
    mets = [_q(m) for m in b.get("metrics", [])]
    conds, bind = [], {}
    if spec["hosts"] != "all":
        conds.append("d.hostname IN @hosts")
        bind["hosts"] = [_q(h) for h in b.get("hosts", [])]
    if "start" in b:
        conds += ["d.`time` >= @start", "d.`time` < @end"]
        bind.update(start=int(b["start"]), end=int(b["end"]))
    w = spec.get("bucket")
    bucket = f"d.`time` - (d.`time` % {w})" if w else ""

    def flt(extra=()):
        c = list(conds) + list(extra)
        return f" FILTER {' AND '.join(c)}" if c else ""

    if kind == "groupby":
        aggs = ", ".join(f"a{i} = MAX({_a(m)})" for i, m in enumerate(mets))
        ret = ", ".join(["bucket"] + [f"a{i}" for i in range(len(mets))])
        return f"FOR d IN cpu{flt()} COLLECT bucket = {bucket} AGGREGATE {aggs} SORT bucket RETURN [{ret}]", bind
    if kind == "double":
        aggs = ", ".join(f"a{i} = AVERAGE({_a(m)})" for i, m in enumerate(mets))
        ret = ", ".join(["bucket", "host"] + [f"a{i}" for i in range(len(mets))])
        return (
            f"FOR d IN cpu{flt()} COLLECT bucket = {bucket}, host = d.hostname AGGREGATE {aggs} SORT bucket, host RETURN [{ret}]",
            bind,
        )
    if kind == "high":
        cols = ", ".join([_a(HOST_COL), _a("time")] + [_a(f) for f in fields])
        return (
            f"FOR d IN cpu{flt([_a('usage_user') + ' > ' + repr(float(spec['threshold']))])} SORT d.hostname, d.`time` RETURN [{cols}]",
            bind,
        )
    if kind == "last":
        cols = ", ".join(["x." + c for c in ["hostname", "`time`"] + ["`" + _q(f) + "`" for f in fields]])
        # the LIMIT is inside a subquery: after a nested FOR it would cut the whole stream, not one host
        return (
            "FOR h IN (FOR d IN cpu COLLECT host = d.hostname RETURN host) SORT h "
            f"RETURN FIRST(FOR x IN cpu FILTER x.hostname == h SORT x.`time` DESC LIMIT 1 RETURN [{cols}])"
        ), {}
    if kind == "toplimit":
        return (
            f"FOR d IN cpu FILTER d.`time` < @end COLLECT bucket = {bucket} AGGREGATE a0 = MAX({_a(mets[0])}) SORT bucket DESC LIMIT {int(spec['limit'])} RETURN [bucket, a0]",
            {"end": int(b["end"])},
        )
    raise ValueError(kind)


class TsArangoDB(TsBase, tar.ArangoEngine):
    """ArangoDB in a container (`tar.ARANGO_IMAGE`, pinned by digest), through the vendor's `python-arango` over HTTP, as in the table lanes. ArangoDB has no time-series type: one plain collection per
    measurement in the database `timeseries` (a document per point: the tags, `time` as epoch seconds and the readings as attributes, the server's own `_key`). The two lane indexes are
    persistent indexes on `(hostname, time)` and `(time)`, built after the load inside the clock. The queries are AQL (`aql_text`), one statement each, so no query type is `cannot express` and none
    is a rewrite. Bulk path: `POST /_api/import` through `import_bulk` (the endpoint `arangoimport` uses), 5,000 documents per call, every call checked for its `created` count. The class is the
    collection property `waitForSync` (`false` at `bounded`, the server's default, with `rocksdb.sync-interval` at its default of 100 ms; `true` at `strict`, design 6.6): set explicitly on
    every collection when it is created and on a clone of a loaded store, passed to the import calls, and read back from `properties()` of every collection and from `/_admin/options`."""

    name = "arangodb"
    klass = "served"
    DESIGN_ROW = "arangodb"
    IMAGE = tar.ARANGO_IMAGE
    DBNAME = "timeseries"
    PROBE = "readback_probe"
    BATCH = 5000
    CLASS_SETTINGS = tar.ArangoEngine.CLASS_SETTINGS
    BULK_PATH = (
        "`POST /_api/import` (the endpoint `arangoimport` uses) through `import_bulk`, 5,000 documents per call, `waitForSync` as the class, every call's `created` count checked; "
        "the two persistent indexes built after the load, inside the clock"
    )
    SCAN_CELLS = {
        "cpu-max-all-1",
        "cpu-max-all-8",
        "double-groupby-1",
        "double-groupby-5",
        "double-groupby-all",
        "high-cpu-all",
        "groupby-orderby-limit",
        "lastpoint",
    }

    def __init__(self, cpus="0-5", mem_gb=6, durability=bc.DEFAULT_CLASS, **kw):
        super().__init__(cpus, mem_gb, durability, **kw)
        self.cname = self.run_vol = self.schema = None

    @classmethod
    def unavailable_reason(cls):
        import importlib.util
        import subprocess

        if importlib.util.find_spec("arango") is None:
            return "the python-arango package is not installed in this environment"
        if not shutil.which("docker"):
            return "docker is not available"
        r = subprocess.run(["docker", "image", "inspect", cls.IMAGE], capture_output=True, text=True)
        return None if r.returncode == 0 else f"the image {cls.IMAGE} is not present (docker pull it)"

    def index_plan(self):
        return [
            "every measurement: persistent indexes on (hostname, time) and on (time), created after the load, inside the clock of the load"
        ]

    def _connect(self):
        self.db = self.client.db(self.DBNAME, username="root", password=tar.PASSWORD, verify=True)

    def _sync(self):
        return bool(self.CLASS_SETTINGS[self.durability]["waitForSync"])

    # -- schema and load
    def create_schema(self, schema, with_indexes):
        self.schema = schema
        for c in self.db.collections():
            if not c["system"]:
                self.db.delete_collection(c["name"])
        for m in schema.m:
            self.db.create_collection(_q(m), sync=self._sync())
        if with_indexes:
            self.create_indexes(schema)

    def create_indexes(self, schema):
        for m in schema.m:
            col = self.db.collection(m)
            col.add_persistent_index(fields=[HOST_COL, "time"], name=f"ix_{m}_host_time")
            col.add_persistent_index(fields=["time"], name=f"ix_{m}_time")

    def ingest_bulk(self, schema, batches, run_dir):
        import arango_common as ac

        for batch in batches:
            for m, rows in batch.items():
                cols = schema.columns(m)
                col = self.db.collection(m)
                for i in range(0, len(rows), self.BATCH):
                    docs = [dict(zip(cols, r)) for r in rows[i : i + self.BATCH]]
                    ac.imported(col.import_bulk(docs, halt_on_error=True, details=False, sync=self._sync()), len(docs))
        t0 = time.perf_counter()
        memory_peak.stage("index")
        self.create_indexes(schema)
        return {"path": self.BULK_PATH, "batches": len(batches), "index_build_s": time.perf_counter() - t0}

    # a stream transaction over the collections of the step, the multi-document API (not the import API of the load) per collection
    # (https://docs.arango.ai/arangodb/stable/develop/transactions/stream-transactions/, https://docs.arango.ai/arangodb/stable/develop/http-api/documents/#create-multiple-documents)
    APPEND_FORM = "one stream transaction per time step, `insert_many` (multi-document API) per collection"

    def append_step(self, step):
        txn = self.db.begin_transaction(write=list(step))
        try:
            for m, rows in step.items():
                cols = self.schema.columns(m)
                txn.collection(m).insert_many([dict(zip(cols, r)) for r in rows], raise_on_document_error=True)
        except BaseException:
            txn.abort_transaction()
            raise
        txn.commit_transaction()

    def newest(self, m, t):
        cols = ", ".join(_a(c) for c in self.schema.columns(m))
        return self.aql(f"FOR d IN {_q(m)} FILTER d.time >= @t RETURN [{cols}]", t=t)

    def load(self, data_dir, store):
        import json
        import uuid

        os.makedirs(store, exist_ok=True)
        prep = data.prepare_batches(data.files_of(data_dir), 10_000)
        vol = f"ts_arango_golden_{uuid.uuid4().hex[:8]}"
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, vol)
        t0 = time.time()
        memory_peak.stage("data")
        ok = False
        try:
            self._start(vol)
            self.sysdb.create_database(self.DBNAME)
            self._connect()
            version = self.db.version()
            self.create_schema(prep[0], with_indexes=False)
            info = self.ingest(prep)
            counts = memory_peak.aside("check", self.counts)
            build = time.time() - t0
            memory_peak.stage("check")
            self.client.close()
            self.client = self.db = None
            self._stop()
            self.cname = None
            ok = True
        finally:  # a failed load must not leave its container or its volume behind
            if not ok:
                self.client = self.db = None
                tl.remove_container(self.cname or "none", check=False)
                tl._sh("docker", "volume", "rm", "-f", vol, check=False)
        with open(os.path.join(store, "store.json"), "w") as fh:
            json.dump({"volume": vol, "image": self.IMAGE}, fh)
        return {
            "build_s": build,
            "rows": counts,
            "volume": vol,
            "bulk_path": info["path"],
            "indexes": self.index_plan(),
            "server_version": version,
            "index_build_s": info["index_build_s"],
        }

    def open(self, store, run_dir, writable):
        import json
        import uuid

        self.run_vol = f"ts_arango_run_{uuid.uuid4().hex[:10]}"
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, self.run_vol)
        if self.fresh:
            self._start(self.run_vol)
            self.sysdb.create_database(self.DBNAME)
            self._connect()
            # the class lives in the collections, so an empty database has nothing to read back: a probe collection with the class stands in until `create_schema` drops it
            self.db.create_collection(self.PROBE, sync=self._sync())
            return
        vol = json.load(open(os.path.join(store, "store.json")))["volume"]
        r = tl.copy_volume(vol, self.run_vol, self.IMAGE, self.mem_gb)
        self.clone_checked(r)
        self._start(self.run_vol)
        self._connect()
        for c in (
            self.db.collections()
        ):  # the class of the run, set explicitly on every collection and read back by `settings()`
            if not c["system"]:
                self.db.collection(c["name"]).configure(sync=self._sync())

    # -- state
    def aql(self, query, **bind):
        return list(self.db.aql.execute(query, bind_vars=bind, batch_size=10000))

    def counts(self):
        return {m: int(self.aql(f"RETURN LENGTH({_q(m)})")[0]) for m in self.schema.m}

    def state_digests(self):
        out = {}
        for m in self.schema.m:
            d = data.TableDigest()
            cols = ", ".join(_a(c) for c in self.schema.columns(m))
            for r in self.db.aql.execute(f"FOR d IN {_q(m)} RETURN [{cols}]", batch_size=10000):
                d.add(r)
            out[m] = d.to_json()
        return out

    # -- queries
    def sql(self, qid, binding):
        text, bind = aql_text(qid, binding, self.cpu_fields())
        spec = data.QUERIES[qid]
        rows = self.aql(text, **bind)
        if spec.get(
            "bucket"
        ):  # the bucket is the first column; a whole-valued double is the integer the other engines return
            rows = [[_int_if_whole(r[0])] + list(r[1:]) for r in rows]
        return [tuple(r) for r in rows]

    def is_syntax_error(self, exc):
        return isinstance(exc, NotImplementedError) or getattr(exc, "error_code", None) in (
            1501,
            1540,
            1582,
        )  # query parse error, function name unknown, unknown function

    # -- class
    def expected_settings(self):
        return dict(self.CLASS_SETTINGS[self.durability])

    def settings(self):
        names = [c["name"] for c in self.db.collections() if not c["system"]]
        sync = {bool(self.db.collection(n).properties().get("sync")) for n in names}
        return {
            "waitForSync": sync.pop() if len(sync) == 1 else ("mixed" if sync else "no collection"),
            "rocksdb.sync-interval": self._options().get("rocksdb.sync-interval"),
        }

    settings_ok = tl.Engine.settings_ok

    def run_stats(self):
        return {**TsBase.run_stats(self), **tl.PostgresEngine.run_stats(self)}


# ---------------------------------------------------------------- ArcadeDB (the native time-series type, embedded and server)

ARCADE_DB = "tslane"
ARCADE_DOCS = "https://docs.arcadedb.com/"  # the time-series chapter: CREATE TIMESERIES TYPE, `ts.timeBucket`, `ts.last`, the line protocol endpoint and the Python package's `append_samples`
ARCADE_TX_WAL_FLUSH = {bc.BOUNDED: 0, bc.STRICT: 1}


def _arcade_epoch(v):
    """A timestamp as the engine returns it (a datetime from the embedded engine, an ISO text or epoch milliseconds over HTTP) as epoch seconds."""
    import calendar
    import datetime

    if isinstance(v, datetime.datetime):
        return int(v.timestamp()) if v.tzinfo else calendar.timegm(v.timetuple())
    if isinstance(v, str):
        d = datetime.datetime.fromisoformat(v.replace("Z", "+00:00"))
        return int(d.timestamp()) if d.tzinfo else calendar.timegm(d.timetuple())
    return int(v) // 1000


def _arcade_wal_flush(settings):
    for e in settings or ():
        if e.get("key") == "arcadedb.txWalFlush":
            return int(e["value"])
    return None


def _arcade_mutable(text):
    """Samples still in the mutable tail of a type, from the text of its `schema:types` row; -1 when the row does not say."""
    import re

    found = re.findall(r'mutableSamples["\']?\s*[:=]\s*(\d+)', text)
    return sum(int(x) for x in found) if found else -1


class ArcadeTsSql:
    """The queries and the reading of the state, the same for the embedded engine and the server (ArcadeDB SQL, documented at ARCADE_DOCS). One TIMESERIES type per measurement:
    the timestamp column `ts` (milliseconds), the tags as `STRING` and the fields as `LONG` or `DOUBLE`. ArcadeDB SQL has no ad hoc JOIN, so `lastpoint` is one statement with
    the engine's own `ts.last(field, ts)` aggregate per host and not the join of the lane's common text; a bucket is `ts.timeBucket('<n>s', ts)`. Every selected column has an
    alias (`c0`, `c1`, ...) so that rows are read by position. All 15 query types are expressed in one statement, so no form is a rewrite and none is `cannot express`."""

    FORMS = {}
    SCAN_CELLS = set()
    # ArcadeDB commits a TIMESERIES append as it is appended and never as part of the enclosing transaction, so a step is not atomic here
    # (https://docs.arcadedb.com/arcadedb/concepts/timeseries.html, "Appends and Transactions"); the row says `append_atomic: false`
    APPEND_ATOMIC = False
    TYPES = {"i": "LONG", "f": "DOUBLE"}
    STATE_WINDOW_S = 600

    def ddl(self, schema):
        out = []
        for m, (tags, fields) in schema.m.items():
            cols = ", ".join(f"{_q(t)} STRING" for t in tags)
            fl = ", ".join(f"{_q(f)} {self.TYPES[k]}" for f, k in fields)
            out.append(
                f"CREATE TIMESERIES TYPE {_q(m)} TIMESTAMP ts" + (f" TAGS ({cols})" if cols else "") + f" FIELDS ({fl})"
            )
        return out

    def create_indexes(self, schema):
        pass

    def index_plan(self):
        return [
            "no index step: a TIMESERIES type has no CREATE INDEX (it keeps the tags and the timestamp in its own blocks), so (hostname, time) and (time) have no equivalent"
        ]

    def arcade_sql(self, qid, b, fields):
        """(statement, positions of the timestamp columns in the answer)."""
        spec = data.QUERIES[qid]
        kind = spec["kind"]
        mets = [_q(m) for m in b.get("metrics", [])]
        hosts = [f"{HOST_COL} = '{_q(h)}'" for h in b.get("hosts", [])]
        conds = []
        if spec["hosts"] != "all":
            # `=` or an OR of `=`, not `IN`: ArcadeDB 26.12.1 filters a TIMESERIES tag while it reads only for these, and keeps its own aggregation
            conds.append(hosts[0] if len(hosts) == 1 else "(" + " OR ".join(hosts) + ")")
        if "start" in b:
            conds.append(f"ts >= {int(b['start']) * 1000} AND ts < {int(b['end']) * 1000}")
        w = spec.get("bucket")
        bucket = "ts.timeBucket('%ds', ts)" % w if w else None

        def sel(exprs):
            return ", ".join(f"{e} AS c{i}" for i, e in enumerate(exprs))

        if kind == "groupby":
            where = " WHERE " + " AND ".join(conds) if conds else ""
            return f"SELECT {sel([bucket] + [f'max({m})' for m in mets])} FROM cpu{where} GROUP BY c0 ORDER BY c0", (0,)
        if kind == "double":
            where = " WHERE " + " AND ".join(conds) if conds else ""
            return (
                f"SELECT {sel([bucket, HOST_COL] + [f'avg({m})' for m in mets])} FROM cpu{where} GROUP BY c0, c1 ORDER BY c0, c1"
            ), (0,)
        if kind == "high":
            conds.append(f"usage_user > {spec['threshold']}")
            return (
                f"SELECT {sel([HOST_COL, 'ts'] + [_q(f) for f in fields])} FROM cpu WHERE {' AND '.join(conds)} ORDER BY c0, c1",
                (1,),
            )
        if kind == "last":
            return (
                f"SELECT {sel([HOST_COL, 'max(ts)'] + [f'ts.last({_q(f)}, ts)' for f in fields])} FROM cpu GROUP BY c0 ORDER BY c0",
                (1,),
            )
        if kind == "toplimit":
            return (
                f"SELECT {sel([bucket, f'max({mets[0]})'])} FROM cpu WHERE ts < {int(b['end']) * 1000} GROUP BY c0 ORDER BY c0 DESC LIMIT {spec['limit']}"
            ), (0,)
        raise ValueError(kind)

    def sql(self, qid, binding):
        stmt, tcols = self.arcade_sql(qid, binding, self.cpu_fields())
        out = []
        for r in self.rows(stmt):
            vals = [r[f"c{i}"] for i in range(len([k for k in r if re.fullmatch(r"c\d+", k)]))]
            for i in tcols:
                vals[i] = _arcade_epoch(vals[i])
            out.append(tuple(vals))
        return out

    def counts(self):
        return {m: int(self.rows(f"SELECT count(*) AS c0 FROM {m}")[0]["c0"]) for m in self.schema.m}

    def append_step(self, step):
        """The one write of each form, the same call as the load's, with one time step: the TIMESERIES chapter names no other form for steady writes
        (https://docs.arcadedb.com/arcadedb/concepts/timeseries.html, "Ingesting Data": line protocol for remote collectors such as Telegraf, the Java
        API for embedded applications)."""
        self.ingest_bulk(self.schema, [step], None)

    def _select_cols(self, m):
        tags, fields = self.schema.m[m]
        return ", ".join(
            [f"{_q(t)} AS c{i}" for i, t in enumerate(tags)]
            + [f"ts AS c{len(tags)}"]
            + [f"{_q(f)} AS c{len(tags) + 1 + i}" for i, (f, _) in enumerate(fields)]
        )

    def _read_rows(self, m, where):
        tags, fields = self.schema.m[m]
        out = []
        for r in self.rows(f"SELECT {self._select_cols(m)} FROM {m} WHERE {where}"):
            row = [r[f"c{i}"] for i in range(len(tags) + 1 + len(fields))]
            row[len(tags)] = _arcade_epoch(row[len(tags)])
            out.append(tuple(row))
        return out

    def newest(self, m, t):
        return self._read_rows(m, f"ts >= {int(t) * 1000}")

    def state_digests(self):
        """The rows of every measurement in windows of `STATE_WINDOW_S` seconds of the timestamp, read in the lane's column order, hashed in the lane's order-independent way."""
        out = {}
        for m, (tags, fields) in self.schema.m.items():
            d = data.TableDigest()
            span = self.rows(f"SELECT min(ts) AS c0, max(ts) AS c1 FROM {m}")[0]
            if span["c0"] is not None:
                lo, hi = _arcade_epoch(span["c0"]), _arcade_epoch(span["c1"])
                for a in range(lo, hi + 1, self.STATE_WINDOW_S):
                    for row in self._read_rows(m, f"ts >= {a * 1000} AND ts < {(a + self.STATE_WINDOW_S) * 1000}"):
                        d.add(row)
            out[m] = d.to_json()
        return out

    def mutable_samples(self):
        return _arcade_mutable(self.types_text())

    def wait_compacted(self, bound_s=time_limits.INDEX_WAIT_S):
        """The engine compacts the mutable tail in the background (every 60 s): a read of the tail is slower than a read of sealed blocks. The golden store is closed after the engine reports no mutable sample (or the bound), outside the clock of the load."""
        t0 = time.perf_counter()
        left = self.mutable_samples()
        while left > 0 and time.perf_counter() - t0 < bound_s:
            time.sleep(2)
            left = self.mutable_samples()
        return {"compaction_wait_s": round(time.perf_counter() - t0, 1), "mutable_samples_left": left}

    def is_syntax_error(self, exc):
        m = str(exc).lower()
        return any(
            w in m
            for w in ("syntax", "parse", "encountered", "mismatched", "unexpected", "not supported", "unsupported")
        )


class TsArcadeEmbedded(ArcadeTsSql, TsBase, tl.Engine):
    """ArcadeDB in the process (`arcadedb-jvm`, the Java engine through JPype), the native TIMESERIES type: one type per measurement, `ts` in milliseconds, the tags as `STRING`, the
    fields as `LONG` or `DOUBLE`, shards and compaction at the engine's defaults. Bulk path: the Python package's `append_samples` on the async executor (the package's bulk path for a
    time-series type; the SQL `INSERT` takes one row), in the lane's batches, then `wait_completion()`, inside the clock. The class is `arcadedb.txWalFlush` (0 for `bounded`, 1 for
    `strict`, design 6.6) passed as a JVM argument at process start and read back from `schema:database`; a store loaded under the other class is asked with `ALTER DATABASE` and
    reopened, and read back again, because the setting acts only after a reopen (ArcadeData/arcadedb#15265)."""

    name = "arcadedb_embedded"
    klass = "in-process"
    APPEND_FORM = "`append_samples` on the async executor, one call per measurement, `wait_completion()` per time step"
    OWN_JOB = True
    PROCESS_START_CLASS = True  # `txWalFlush` is a JVM argument: each class is read back in a process of its own (time_series_cli.durability_record)
    JAVA = "21"
    ARCADEDB_BUILD = "jvm"  # `arcadedb_embedded_native` is this class on the `arcadedb` wheel (arcadedb_build.variant)
    FORM = "embedded"
    EXTRA_DEPS = [ab.wheel_dep("jvm"), "numpy==2.6.0"]
    DESIGN_ROW = "arcadedb"
    CLASS_SETTINGS = {bc.BOUNDED: {"txWalFlush": 0}, bc.STRICT: {"txWalFlush": 1}}
    BULK_PATH = "the Python package's `append_samples` on the async executor (one call per measurement and batch of 10,000 lines), `wait_completion()` at the end; no index step"
    db = None

    @classmethod
    def unavailable_reason(cls):
        import importlib.util

        return (
            None
            if importlib.util.find_spec("arcadedb")
            else "the `arcadedb-jvm` package is not installed in this environment"
        )

    def _lib(self):
        import _arcadedb_import

        self.ai = _arcadedb_import
        lib = _arcadedb_import.load()
        ab.check_loaded(self.ARCADEDB_BUILD)
        return lib

    def _kw(self):
        return {
            "jvm_kwargs": {
                "heap_size": vendor_memory.jvm_heap(self.mem_gb),
                "jvm_args": f"-Darcadedb.txWalFlush={ARCADE_TX_WAL_FLUSH[self.durability]}",
            }
        }

    def exec(self, sql, params=()):
        self.db.command("sql", sql)

    def rows(self, sql):
        return self.db.query("sql", sql).to_list()

    def types_text(self):
        return str(
            self.db.query("sql", "SELECT FROM schema:types").to_json_list()
        )  # the nested shards are text in the embedded result

    def ingest_bulk(self, schema, batches, run_dir):
        import numpy as np

        ex = self.db.async_executor()
        for batch in batches:
            for m, rows in batch.items():
                tags, fields = schema.m[m]
                nt = len(tags)
                cols = list(zip(*rows))
                args = [np.asarray(cols[nt], dtype=np.int64) * 1000] + [list(c) for c in cols[:nt]]
                args += [
                    np.asarray(cols[nt + 1 + i], dtype=np.int64 if k == "i" else np.float64)
                    for i, (_, k) in enumerate(fields)
                ]
                ex.append_samples(m, *args)
        ex.wait_completion()
        return {"path": self.BULK_PATH, "batches": len(batches), "index_build_s": 0.0}

    def load(self, data_dir, store):
        arcadedb = self._lib()
        os.makedirs(store, exist_ok=True)
        path = os.path.join(store, "db")
        shutil.rmtree(path, ignore_errors=True)
        prep = data.prepare_batches(data.files_of(data_dir), 10_000)
        self.db = self.cx = arcadedb.create_database(path, **self._kw())
        t0 = time.time()
        memory_peak.stage("data")
        self.create_schema(prep[0], with_indexes=False)
        info = self.ingest(prep)
        counts = memory_peak.aside("check", self.counts)
        build = time.time() - t0
        memory_peak.stage("finish")
        settle = self.wait_compacted()
        memory_peak.stage("check")
        back = self.settings()["txWalFlush"]
        self.close()
        size = sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(path) for f in fs)
        return {
            "build_s": build,
            "rows": counts,
            "store_apparent_bytes": size,
            "bulk_path": info["path"],
            "indexes": self.index_plan(),
            "load_durability": {"requested": self.durability, "txWalFlush": back},
            **settle,
        }

    def open(self, store, run_dir, writable):
        arcadedb = self._lib()
        os.makedirs(run_dir, exist_ok=True)
        dst = os.path.join(run_dir, "db")
        shutil.rmtree(dst, ignore_errors=True)
        if self.fresh:
            self.db = self.cx = arcadedb.create_database(dst, **self._kw())
            self.applied_by = "process start (JVM argument)"
            return
        tl.pagecache.copytree(
            os.path.join(store, "db"), dst
        )  # one JVM per database directory: every run has its own copy
        self.db = self.cx = arcadedb.open_database(dst, **self._kw())
        self.applied_by = "process start (JVM argument)"
        want = ARCADE_TX_WAL_FLUSH[self.durability]
        if self.settings()["txWalFlush"] != want:
            # a database keeps the `txWalFlush` it was loaded under: ask for the class, reopen, read back again (the read-back after the reopen is the one that counts)
            self.db.command("sql", f"ALTER DATABASE `arcadedb.txWalFlush` {want}")
            self.db.close()
            self.db = self.cx = arcadedb.open_database(dst, **self._kw())
            self.applied_by = "ALTER DATABASE, then close and reopen"

    def close(self):
        if self.db is not None:
            self.db.close()
            self.db = self.cx = None

    def version(self):
        return f"arcadedb-jvm {self.ai.dist_version()}"

    def settings(self):
        row = self.db.query("sql", "SELECT settings FROM schema:database").first().to_dict()
        return {
            "txWalFlush": _arcade_wal_flush(row["settings"]),
            "heap": vendor_memory.jvm_heap(self.mem_gb),
            **ab.identity(self.FORM, self.ARCADEDB_BUILD),
        }

    def durability_readback(self):
        return {
            "txWalFlush": self.settings()["txWalFlush"],
            "applied_by": getattr(self, "applied_by", None),
            "class_flag": self.class_flag(),
        }

    def probe_prepare(self):
        self.db.command("sql", "CREATE TIMESERIES TYPE ck TIMESTAMP ts TAGS (h STRING) FIELDS (x LONG)")

    def probe_commit(self, i):
        with self.db.transaction():
            self.db.command("sql", f"INSERT INTO ck SET ts = {1000 + i}, h = 'a', x = 1")


class TsArcadeServer(ArcadeTsSql, TsBase, tl.Engine):
    """The ArcadeDB server in a container (the image of the key-value lane, pinned by digest), the native TIMESERIES type, SQL over HTTP (`/api/v1/command` and `/api/v1/query`). Bulk path: the
    server's own time-series endpoint, `POST /api/v1/ts/<db>/write?precision=s`, InfluxDB line protocol in chunks of 10,000 lines (the endpoint is the server's documented bulk path for a
    time-series type), inside the clock. The class is `arcadedb.txWalFlush` in `JAVA_OPTS` at the start of the container (0 for `bounded`, 1 for `strict`), read back from `schema:database`; one
    container per run on a clone of the loaded volume, or on an empty volume for an ingest cell. The sync calls of a served engine are counted on the server side by the durability audit (docs/durability-audit.md)."""

    name = "arcadedb_server"
    klass = "served"
    APPEND_FORM = "one InfluxDB line protocol request per time step (`POST /api/v1/ts/<db>/write`)"
    EXTRA_DEPS = ["requests==2.34.2"]
    DESIGN_ROW = "arcadedb"
    IMAGE = ab.image(
        "jvm"
    )  # the pin of the key-value lane (key_value_engines.KVArcadeServer.IMAGE); `arcadedb_server_native` runs the native image (arcadedb_build.variant)
    ARCADEDB_BUILD = "jvm"
    FORM = "server"
    USER, PASSWORD = "root", "tslane-local-only"
    CLASS_SETTINGS = {bc.BOUNDED: {"txWalFlush": 0}, bc.STRICT: {"txWalFlush": 1}}
    BULK_PATH = (
        "`POST /api/v1/ts/<db>/write?precision=s` with InfluxDB line protocol, 10,000 lines per request; no index step"
    )
    LINES = 10_000
    LIMIT = 2_000_000

    def __init__(self, cpus="0-5", mem_gb=6, durability=bc.DEFAULT_CLASS, **kw):
        super().__init__(cpus, mem_gb, durability, **kw)
        self.cname = self.run_vol = self.url_ = self.http = None

    def run_stats(self):
        # the server container's OOM flag, peak and I/O, read before `close()` removes it: a server killed at a calibration's first cap is a breach (#676)
        return {**TsBase.run_stats(self), **tl.PostgresEngine.run_stats(self)}

    @classmethod
    def unavailable_reason(cls):
        import importlib.util

        if importlib.util.find_spec("requests") is None:
            return "the requests package is not installed in this environment"
        return ab.images_reason(cls.IMAGE)

    def java_opts(self):
        return (
            f"-Xmx{vendor_memory.jvm_heap(self.mem_gb)} -Darcadedb.server.rootPassword={self.PASSWORD} "
            f"-Darcadedb.txWalFlush={ARCADE_TX_WAL_FLUSH[self.durability]}"
        )

    def _start(self, volume):
        import subprocess
        import uuid
        import requests

        cname = f"ts-adb-{uuid.uuid4().hex[:10]}"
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
            *hostjob.container_cpu_flags(self.cpus),
            *tl.memory_flags(tl.docker_memory(self.mem_gb)),
            *ab.env_args(self.ARCADEDB_BUILD, self.java_opts()),
            "-v",
            f"{volume}:/home/arcadedb/databases",
            "-p",
            "127.0.0.1::2480",
            self.IMAGE,
            *ab.command_args(self.ARCADEDB_BUILD, self.java_opts()),
        ]
        r = subprocess.run(args, capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError("docker run failed: " + r.stderr.strip()[:300])
        self.cname = cname
        port = tl._sh("docker", "port", cname, "2480/tcp").stdout.split(":")[-1].strip()
        self.url_ = f"http://127.0.0.1:{int(port)}"
        deadline = time.time() + 600
        while True:
            try:
                if requests.get(self.url_ + "/api/v1/ready", timeout=3).status_code < 300:
                    break
            except Exception:  # noqa: BLE001
                pass
            if time.time() > deadline:
                raise RuntimeError(
                    "the ArcadeDB server did not start: "
                    + tl._sh("docker", "logs", "--tail", "5", cname, check=False).stderr[-300:]
                )
            time.sleep(0.5)
        import lean_http

        self.http = lean_http.LeanSession()  # the client of the served ArcadeDB arms (docs/methodology.md)
        self.http.auth = (self.USER, self.PASSWORD)

    def _post(self, path, body, timeout=time_limits.INDEX_WAIT_S):
        r = self.http.post(self.url_ + path, json=body, timeout=timeout)
        if r.status_code >= 300:
            raise RuntimeError(f"HTTP {r.status_code}: {r.text[:300]}")
        out = r.json()
        if out.get("truncated"):
            # the server cuts an answer at its `limit`; a cut answer is never taken for the answer (humemai/mmdbbench#880, as in arcadedb_server.py)
            raise RuntimeError(f"the server cut the answer at {out.get('limit')} rows (`truncated`)")
        return out.get("result", [])

    def server_command(self, command):
        self._post("/api/v1/server", {"command": command})

    def types_text(self):
        return str(self.rows("SELECT FROM schema:types"))

    def exec(self, sql, params=()):
        self._post(f"/api/v1/command/{ARCADE_DB}", {"language": "sql", "command": sql})

    def rows(self, sql):
        return self._post(f"/api/v1/query/{ARCADE_DB}", {"language": "sql", "command": sql, "limit": self.LIMIT})

    @staticmethod
    def line(m, tags, fields, row):
        nt = len(tags)
        t = ",".join(f"{k}={v}" for k, v in zip(tags, row[:nt]))
        f = ",".join(f"{k}={row[nt + 1 + i]}{'i' if kind == 'i' else ''}" for i, (k, kind) in enumerate(fields))
        return f"{m}{',' + t if t else ''} {f} {row[nt]}"

    def ingest_bulk(self, schema, batches, run_dir):
        url = f"{self.url_}/api/v1/ts/{ARCADE_DB}/write?precision=s"
        buf = []

        def flush():
            r = self.http.post(
                url,
                data="\n".join(buf).encode(),
                headers={"Content-Type": "text/plain"},
                timeout=time_limits.INDEX_WAIT_S,
            )
            if r.status_code >= 300:
                raise RuntimeError(f"HTTP {r.status_code}: {r.text[:300]}")
            buf.clear()

        for batch in batches:
            for m, rows in batch.items():
                tags, fields = schema.m[m]
                for r in rows:
                    buf.append(self.line(m, tags, fields, r))
                    if len(buf) >= self.LINES:
                        flush()
        if buf:
            flush()
        return {"path": self.BULK_PATH, "batches": len(batches), "index_build_s": 0.0}

    def load(self, data_dir, store):
        import json
        import uuid

        os.makedirs(store, exist_ok=True)
        prep = data.prepare_batches(data.files_of(data_dir), 10_000)
        vol = f"ts_adb_golden_{uuid.uuid4().hex[:8]}"
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, vol)
        ok = False
        try:
            self._start(vol)
            self.server_command(f"create database {ARCADE_DB}")
            t0 = time.time()
            memory_peak.stage("data")
            self.create_schema(prep[0], with_indexes=False)
            info = self.ingest(prep)
            counts = memory_peak.aside("check", self.counts)
            build = time.time() - t0
            memory_peak.stage("finish")
            settle = self.wait_compacted()
            memory_peak.stage("check")
            back = self.settings()["txWalFlush"]
            self.http.close()
            self.http = None
            tl._sh("docker", "stop", "-t", "60", self.cname)
            tl.remove_container(self.cname, check=True)
            self.cname = None
            ok = True
        finally:
            if not ok:
                tl.remove_container(self.cname or "none", check=False)
                tl._sh("docker", "volume", "rm", "-f", vol, check=False)
        with open(os.path.join(store, "store.json"), "w") as fh:
            json.dump({"volume": vol, "image": self.IMAGE}, fh)
        return {
            "build_s": build,
            "rows": counts,
            "volume": vol,
            "bulk_path": info["path"],
            "indexes": self.index_plan(),
            "load_durability": {"requested": self.durability, "txWalFlush": back},
            **settle,
        }

    def open(self, store, run_dir, writable):
        import json
        import uuid

        self.run_vol = f"ts_adb_run_{uuid.uuid4().hex[:10]}"
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, self.run_vol)
        if self.fresh:
            self._start(self.run_vol)
            self.server_command(f"create database {ARCADE_DB}")
            return
        meta = json.load(open(os.path.join(store, "store.json")))
        r = tl.copy_volume(
            meta["volume"], self.run_vol, ab.image("jvm"), self.mem_gb, user="root", chown=True
        )  # the copy runs in the JVM image (GNU tools; the native image holds only BusyBox applets and no `cp`): the same files
        self.clone_checked(r)
        self._start(self.run_vol)
        want = ARCADE_TX_WAL_FLUSH[self.durability]
        self.applied_by = "process start (JAVA_OPTS)"
        if self.settings()["txWalFlush"] != want:
            self.exec(f"ALTER DATABASE `arcadedb.txWalFlush` {want}")
            for cmd in (f"close database {ARCADE_DB}", f"open database {ARCADE_DB}"):
                self.server_command(cmd)
            self.applied_by = "ALTER DATABASE, then close and open database"

    def close(self):
        try:
            if self.http is not None:
                self.http.close()
        finally:
            self.http = None
            if self.cname:
                tl.remove_container(self.cname, check=False)
                self.cname = None
            if self.run_vol:
                tl._sh("docker", "volume", "rm", "-f", self.run_vol, check=False)
                self.run_vol = None

    def version(self):
        r = self.http.get(self.url_ + "/api/v1/server?mode=basic")
        return (
            "arcadedb server " + str(r.json().get("version", self.IMAGE))[:40]
            if r.status_code < 300
            else "arcadedb server " + self.IMAGE
        )

    def settings(self):
        return {
            "txWalFlush": _arcade_wal_flush(self.rows("SELECT settings FROM schema:database")[0]["settings"]),
            "heap_max_bytes_read_back": ab.heap_max_read_back(
                self.http.get(self.url_ + "/api/v1/server?mode=default", timeout=60).json()
            ),
            **ab.identity("server", self.ARCADEDB_BUILD, self.java_opts(), self.IMAGE),
        }

    def durability_readback(self):
        return {
            "txWalFlush": self.settings()["txWalFlush"],
            "applied_by": getattr(self, "applied_by", None),
            "class_flag": self.class_flag(),
        }


# ---------------------------------------------------------------- the roster's other engines


class StubEngine(tl.Engine):
    """An engine of the design's roster whose class is not written yet. Every cell ends `not run` with this reason (a result, not a missing row)."""

    STUB = True
    reason = "the engine class is a stub: not implemented in this harness"
    FORMS, SCAN_CELLS, CANNOT = {}, set(), {}
    DESIGN_ROW = None

    def __init__(self, cpus="0-5", mem_gb=6, durability=bc.DEFAULT_CLASS, **kw):
        bc.check_class(durability)
        super().__init__(cpus, mem_gb, **kw)
        self.durability = durability

    def class_flag(self):
        return bc.flag_of(self.DESIGN_ROW)

    def load(self, data_dir, store):
        raise NotImplementedError(self.reason)

    open = load


def _stub(name, klass, reason=None, cannot=None):
    attrs = {"name": name, "klass": klass, "CANNOT": cannot or {}, "DESIGN_ROW": data.ENGINE_DESIGN_ROW[name]}
    if reason:
        attrs["reason"] = reason
    return type("Stub_" + name, (StubEngine,), attrs)


ENGINES = {
    c.name: c
    for c in (
        TsSQLite,
        TsDuckDB,
        TsPostgres,
        TsTimescale,
        TsSurrealEmbedded,
        TsSurrealServer,
        TsArangoDB,
        TsArcadeEmbedded,
        TsArcadeServer,
    )
}
ENGINES.update(  # the native builds of ArcadeDB: the same classes on the `arcadedb` wheel and the `-native` server image (arcadedb_build.variant)
    {
        c.name: c
        for c in (
            ab.variant(
                TsArcadeEmbedded,
                "arcadedb_embedded_native",
                "native",
                EXTRA_DEPS=[ab.wheel_dep("native"), "numpy==2.6.0"],
            ),
            ab.variant(TsArcadeServer, "arcadedb_server_native", "native"),
        )
    }
)
STUBS = {}

# the engines whose classes are in their own files (they take `TsBase` from this module, so they are imported here, after it exists)
import time_series_engine_mongodb  # noqa: E402,F401
import time_series_engine_redis  # noqa: E402,F401
import time_series_engine_humemdb  # noqa: E402,F401
