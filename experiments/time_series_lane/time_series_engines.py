"""Engines of the time-series lane. Two run here, as the reference adapters of the design (3.8: the reference answer is the agreed output of two independent
implementations, and the two that run in-process with a Python client in this repository are SQLite and DuckDB), on plain tables. They reuse the table
lanes' engine classes (open of a store or a copy of it, settings read-back) and add what the lane needs, with the durability classes of design 3.0 (`bounded_class`: the
class `bounded` of every timed write, the `strict` check cell). Every engine of the design's
roster that this harness does not run is a stub whose cells are rows that say `not run` and why.

THE ADAPTER INTERFACE (what the harness calls; `TsBase` documents the defaults):

  load(data_dir, store)                  bulk-load the data into a store for the read cells; returns {build_s, rows, bulk_path, store_bytes, indexes}
  open(store, run_dir, writable)         a store, a copy of it, or (with `fresh` set) an empty database in `run_dir` for an ingest cell
  settings(), expected_settings()        read back from the running engine, never assumed (design 3.0); `settings_ok()` compares them
  class_flag()                           None, `stricter` (syncs at every commit and cannot be turned down) or `class unreachable`, from design 6.6: read back onto the row
  durability_fields()                    the class, the setting asked (words of 6.6), the setting read back, the loss window: onto every row
  ingest(prep)                           the documented bulk path; the clock is the caller's. Returns {path, batches, index_build_s, ...}
  bulk_prepare(prep, run_dir)            work a bulk path needs before its clock (writing the file that COPY reads); returns seconds
  counts(), state_digests()              per-table row count and the order-independent row hash, to check the loaded state against the manifest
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
import table_engine_cratedb as tc  # noqa: E402
import table_engine_surrealdb as tse  # noqa: E402
import table_engine_arangodb as tar  # noqa: E402

EXP = os.path.dirname(HERE)
if EXP not in sys.path:
    sys.path.insert(0, EXP)
import arcadedb_build as ab  # noqa: E402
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
    CANNOT = {}  # query id -> reason, for an engine whose documented tooling cannot express a query (design 3.8, CrateDB)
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
            import sqlite3

            os.makedirs(run_dir, exist_ok=True)
            self.sqlite3 = sqlite3
            self.cx = sqlite3.connect(os.path.join(run_dir, self.FILE), isolation_level=None)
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
        self.cx.execute(
            f"PRAGMA synchronous={self.PRAGMA_SYNC[self.durability]}"
        )  # the class, set explicitly (the load commits once at its end)
        t0 = time.time()
        self.create_schema(prep[0], with_indexes=False)
        info = self.ingest(prep)
        self.exec("ANALYZE")
        self.exec("PRAGMA wal_checkpoint(TRUNCATE)")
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


# ---------------------------------------------------------------- DuckDB


class TsDuckDB(TsBase, tl.DuckDBEngine):
    name = "duckdb"
    FILE = "time_series_lane.duckdb"
    BULK_PATH = "COPY FROM a CSV file written before the clock, indexes created after"
    DESIGN_ROW = "duckdb"

    def open(self, store, run_dir, writable):
        if not self.fresh:
            super().open(store, run_dir, writable)
            return
        import duckdb

        self.duckdb = duckdb
        os.makedirs(run_dir, exist_ok=True)
        self.cx = duckdb.connect(os.path.join(run_dir, self.FILE), config=self.duckdb_config())

    def durability_readback(self):
        """The read-back of 6.6 (`SELECT name, value FROM duckdb_settings()`, the wal, sync and checkpoint entries) beside the fact that the engine has no setting
        to turn the sync at commit off (flagged `stricter` by design 6.6)."""
        rows = self.cx.execute(
            "SELECT name, value FROM duckdb_settings() WHERE name ILIKE '%wal%' OR name ILIKE '%sync%' OR name ILIKE '%checkpoint%' ORDER BY name"
        ).fetchall()
        return {
            "fsync": "at commit, not configurable",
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
        self.create_schema(prep[0], with_indexes=False)
        tmp = os.path.join(store, "csv")
        os.makedirs(tmp, exist_ok=True)
        self.bulk_prepare(prep, tmp)
        info = self.ingest(prep)
        self.exec("CHECKPOINT")
        build = time.time() - t0
        counts = self.counts()
        self.close()
        shutil.rmtree(tmp, ignore_errors=True)
        return {
            "build_s": build,
            "rows": counts,
            "store_bytes": os.path.getsize(path),
            "bulk_path": info["path"],
            "indexes": self.index_plan(),
        }


# ---------------------------------------------------------------- PostgreSQL (a container, plain tables)


class TsPostgres(TsBase, tl.PostgresEngine):
    """PostgreSQL in a container (`tl.PG_IMAGE`, pinned by digest) on plain tables: one per measurement, the same layout, the same SQL text and the same indexes as the reference
    engines (design 3.8: the agreed output of PostgreSQL and DuckDB is the reference), through psycopg, autocommit. Bulk path: `COPY FROM STDIN` (PostgreSQL's documented bulk-load
    path), indexes built after the load inside the clock. The class is `synchronous_commit` as a server flag at the start of the container (`off` for `bounded`, `on` for `strict`, `fsync` on
    at both, design 6.6), read back with `SHOW`; one container per run on a clone of the loaded volume, or on an empty volume for an ingest cell (`fresh`). The sync calls of a served
    engine are counted on the server side by `experiments/durability_audit`, not under this kit's tracer, so `qualify` records them as `not run` for this class. `avg` of an integer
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
        self._create_db(self._start(vol, None, self._flags()))
        self.cx = self._connect()
        self.create_schema(prep[0], with_indexes=False)
        info = self.ingest(prep)
        self.exec("ANALYZE")
        self.exec("CHECKPOINT")
        build = time.time() - t0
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
    "timescale/timescaledb@sha256:26e20a5e5a7ab6bec7ff217a52ffe21c9f4799603816718b2a573e7be839d8b4",
)  # 2.31.0-pg18, the pin of COMPARATORS.md
HYPERTABLE_CHUNK_S = 43200  # 12 hours in epoch seconds, the chunk interval of TSBS's own TimescaleDB loader (`-chunk-time 12h`); `time` is a BIGINT of epoch seconds here


class TsTimescale(TsPostgres):
    """TimescaleDB 2.31.0 on PostgreSQL 18 in a container (`TIMESCALE_IMAGE`, pinned by digest): the PostgreSQL class with the extension created in the database and each measurement turned into a
    hypertable on `time` (chunks of 12 hours, the TSBS loader's default; the `time` column stays the BIGINT of epoch seconds of every other engine, so the SQL text of the 15 query types is the
    same text, with no `time_bucket`). `create_hypertable` is called with `create_default_indexes => false`, so the indexes are the lane's own `(hostname, time)` and `(time)`, created after the
    load like every engine's. Bulk path: `COPY FROM STDIN` into the hypertable. The class is `synchronous_commit` as for PostgreSQL (the server is the same, design 6.6), read back with `SHOW`;
    telemetry is off. One container per run on a clone of the loaded volume, or on an empty volume for an ingest cell."""

    name = "timescaledb"
    DESIGN_ROW = "timescaledb"
    IMAGE = TIMESCALE_IMAGE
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
            "--cpuset-cpus",
            self.cpus,
            "--cpus",
            str(tl.cores_of(self.cpus)),
            "--memory",
            tl.docker_memory(self.mem_gb),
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
        deadline = time.time() + 180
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

    def hypertables(self):
        """The hypertables the engine reports, read back (a measurement that is a plain table would be a silent PostgreSQL row under this name)."""
        return sorted(
            r[0] for r in self.cx.execute("SELECT hypertable_name FROM timescaledb_information.hypertables").fetchall()
        )


# ---------------------------------------------------------------- QuestDB (a container, its own SQL: designated timestamp, SAMPLE BY, LATEST ON)

QUESTDB_IMAGE = os.environ.get(
    "TSLANE_QUESTDB_IMAGE", "questdb/questdb@sha256:931af4156771ee2948ec2431988c3a93b257487d993f1b74771545c8dce5c23d"
)  # 10.0.1, the pin of COMPARATORS.md


def _ilp_escape(v):
    return str(v).replace("\\", "\\\\").replace(",", "\\,").replace("=", "\\=").replace(" ", "\\ ")


def _epoch(v):
    """A timestamp of a QuestDB answer as epoch seconds (psycopg returns a `datetime`)."""
    import datetime

    if isinstance(v, datetime.datetime):
        return int(v.replace(tzinfo=v.tzinfo or datetime.timezone.utc).timestamp())
    return v


class TsQuestDB(TsPostgres):
    """QuestDB 10.0.1 in a container (`QUESTDB_IMAGE`, pinned by digest), through its own interfaces. Each measurement is a WAL table with a designated `TIMESTAMP` column `ts` (partitioned by day,
    the column that QuestDB's time-series operators read) and the lane's `time_s`, the epoch seconds of every other engine, kept as a `LONG` so that the loaded state hashes like theirs. Tags are
    `SYMBOL`s, `hostname` indexed. The SQL text is QuestDB's own: the window is a predicate on `ts`, a bucket is `SAMPLE BY <width>s` (`ALIGN TO CALENDAR`), the last point per host is
    `LATEST ON ts PARTITION BY hostname`. Queries and results go over the PostgreSQL wire protocol (port 8812, psycopg, user and password of the image's defaults).
    Bulk path: InfluxDB line protocol over HTTP (`POST /write` on port 9000, batches of the lane's batch size), the documented bulk path of QuestDB, then a wait until every WAL table has applied
    its transactions (`wal_tables()`: `writerTxn` equals `sequencerTxn`, none suspended): the ingest returns when the data is queryable, and the wait is inside the clock. The class is
    `cairo.commit.mode` (`nosync` for `bounded`, `sync` for `strict`, design 6.6), set by the environment variable `QDB_CAIRO_COMMIT_MODE` at the start of the container and read back from
    `SHOW PARAMETERS`; telemetry is off. One container per run on a clone of the loaded volume, or on an empty volume for an ingest cell. QuestDB has no `JAVA_OPTS` set here: its JVM heap is the image's default."""

    name = "questdb"
    DESIGN_ROW = "questdb"
    IMAGE = QUESTDB_IMAGE
    TAG_TYPE = "SYMBOL"
    TYPES = {"i": "LONG", "f": "DOUBLE"}
    COMMIT_MODE = {bc.BOUNDED: "nosync", bc.STRICT: "sync"}
    TIME_COL = "time_s"
    BULK_PATH = "InfluxDB line protocol over HTTP (`POST /write`, port 9000), then a wait for the WAL apply of every table (`wal_tables()`), inside the clock"

    def _flags(self):
        return ()

    def expected_settings(self):
        return {"cairo.commit.mode": self.COMMIT_MODE[self.durability]}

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

    def _start(self, volume, data_dir=None, flags=()):
        import subprocess
        import uuid
        import psycopg

        cname = f"ts-qdb-{uuid.uuid4().hex[:10]}"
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
            f"QDB_CAIRO_COMMIT_MODE={self.COMMIT_MODE[self.durability]}",
            "-e",
            "QDB_TELEMETRY_ENABLED=false",
            "-v",
            f"{volume}:/var/lib/questdb",
            "-p",
            "127.0.0.1::8812",
            "-p",
            "127.0.0.1::9000",
            self.IMAGE,
        ]
        self.cname = cname  # recorded before the container exists, so close() removes it however `docker run -d` ends
        with tl.term_deferred():
            r = subprocess.run(args, capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError("docker run failed: " + r.stderr.strip()[:300])
        self.port = int(tl._sh("docker", "port", cname, "8812/tcp").stdout.split("\n")[0].split(":")[-1].strip())
        self.http_port = int(tl._sh("docker", "port", cname, "9000/tcp").stdout.split("\n")[0].split(":")[-1].strip())
        self.psycopg = psycopg
        deadline = time.time() + 180
        while True:
            try:
                cx = self._connect()
                cx.execute("SELECT 1").fetchall()
                return cx
            except Exception:
                if time.time() > deadline:
                    raise RuntimeError(
                        "questdb did not start: "
                        + tl._sh("docker", "logs", "--tail", "5", cname, check=False).stderr[-300:]
                    )
                time.sleep(0.5)

    def _connect(self):
        return self.psycopg.connect(
            host="127.0.0.1",
            port=self.port,
            user="admin",
            password="quest",
            dbname="qdb",
            autocommit=True,
            connect_timeout=3,
        )

    def _create_db(self, cx0):
        self.cx = cx0  # QuestDB has one database; the connection that proved the start is the working connection

    def open(self, store, run_dir, writable):
        if self.fresh:
            TsPostgres.open(self, store, run_dir, writable)
            return
        import json
        import uuid

        vol = json.load(open(os.path.join(store, "store.json")))["volume"]
        self.run_vol = f"ts_qdb_run_{uuid.uuid4().hex[:10]}"
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, self.run_vol)
        r = __import__("subprocess").run(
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
        self.cx = self._start(self.run_vol)

    # -- schema
    def ddl(self, schema):
        out = []
        for m, (tags, fields) in schema.m.items():
            cols = (
                [f"{_q(t)} SYMBOL" + (" INDEX" if t == HOST_COL else "") for t in tags]
                + [f"{self.TIME_COL} LONG"]
                + [f"{_q(f)} {self.TYPES[k]}" for f, k in fields]
                + ["ts TIMESTAMP"]
            )
            out.append(f"CREATE TABLE {_q(m)} ({', '.join(cols)}) TIMESTAMP(ts) PARTITION BY DAY WAL")
        return out

    def index_plan(self):
        return [
            "every measurement: the designated timestamp `ts` (partitioned by day) and a symbol index on `hostname`, both in the table definition; no separate index build"
        ]

    def create_indexes(self, schema):
        pass

    def select_cols(self, m):
        tags, fields = self.schema.m[m]
        return ", ".join([_q(t) for t in tags] + [self.TIME_COL] + [_q(f) for f, _ in fields])

    def state_digests(self):
        out = {}
        for m in self.schema.m:
            d = data.TableDigest()
            for r in self.fetch(f"SELECT {self.select_cols(m)} FROM {m}"):
                d.add(r)
            out[m] = d.to_json()
        return out

    # -- ingest
    def _post(self, body):
        import http.client

        c = http.client.HTTPConnection("127.0.0.1", self.http_port, timeout=300)
        try:
            c.request("POST", "/write?precision=n", body=body)
            r = c.getresponse()
            msg = r.read()
            if r.status not in (200, 204):
                raise RuntimeError(f"questdb /write answered {r.status}: {msg[:300]!r}")
        finally:
            c.close()

    def _lines(self, schema, m, rows):
        tags, fields = schema.m[m]
        nt = len(tags)
        out = []
        for r in rows:
            tg = ",".join(f"{t}={_ilp_escape(v)}" for t, v in zip(tags, r[:nt]))
            fl = [f"{self.TIME_COL}={int(r[nt])}i"] + [
                f"{f}={int(v)}i" if k == "i" else f"{f}={float(v)!r}" for (f, k), v in zip(fields, r[nt + 1 :])
            ]
            out.append(f"{m},{tg} {','.join(fl)} {int(r[nt]) * 1_000_000_000}")
        return "\n".join(out) + "\n"

    def wait_applied(self, timeout=600):
        deadline = time.time() + timeout
        while True:
            rows = self.cx.execute("SELECT name, suspended, writerTxn, sequencerTxn FROM wal_tables()").fetchall()
            if any(r[1] for r in rows):
                raise RuntimeError(f"a WAL table is suspended: {[r[0] for r in rows if r[1]]}")
            if rows and all(r[2] == r[3] for r in rows):
                return
            if time.time() > deadline:
                raise RuntimeError("the WAL apply did not finish: " + repr(rows)[:300])
            time.sleep(0.2)

    def ingest_bulk(self, schema, batches, run_dir):
        for batch in batches:
            for m, rows in batch.items():
                self._post(self._lines(schema, m, rows).encode())
        t0 = time.perf_counter()
        self.wait_applied()
        return {
            "path": self.BULK_PATH,
            "batches": len(batches),
            "index_build_s": 0.0,
            "wal_apply_wait_s": time.perf_counter() - t0,
        }

    def load(self, data_dir, store):
        import json
        import uuid

        os.makedirs(store, exist_ok=True)
        prep = data.prepare_batches(data.files_of(data_dir), 10_000)
        vol = f"ts_qdb_golden_{uuid.uuid4().hex[:8]}"
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, vol)
        t0 = time.time()
        self.cx = self._start(vol)
        self.create_schema(prep[0], with_indexes=False)
        info = self.ingest(prep)
        build = time.time() - t0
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

    # -- state and class
    def version(self):
        return (
            "questdb "
            + str(self.cx.execute("SELECT build()").fetchone()[0])[:100]
            + " image "
            + self.IMAGE.split("@")[-1][:19]
        )

    def settings(self):
        cur = self.cx.execute("SHOW PARAMETERS")
        names = [d.name for d in cur.description]
        rows = [dict(zip(names, r)) for r in cur.fetchall()]
        key = "property_path" if "property_path" in names else names[0]
        return {r[key]: r["value"] for r in rows if r[key] == "cairo.commit.mode"}

    def durability_readback(self):
        return dict(self.settings(), class_flag=self.class_flag())

    # -- queries: QuestDB's own SQL
    def sql_text(self, qid, b, fields):
        spec = data.QUERIES[qid]
        kind = spec["kind"]
        mets = [_q(m) for m in b.get("metrics", [])]
        hosts = ", ".join("'" + _q(h) + "'" for h in b.get("hosts", []))
        hp = f"{HOST_COL} IN ({hosts})" if spec["hosts"] != "all" else ""
        win = (
            f"ts >= cast({int(b['start']) * 1_000_000} as timestamp) AND ts < cast({int(b['end']) * 1_000_000} as timestamp)"
            if "start" in b
            else ""
        )
        where = " AND ".join(x for x in (hp, win) if x)
        where = f" WHERE {where}" if where else ""
        w = spec.get("bucket")
        if kind == "groupby":
            aggs = ", ".join(f"max({m})" for m in mets)
            return f"SELECT ts, {aggs} FROM cpu{where} SAMPLE BY {w}s ALIGN TO CALENDAR"
        if kind == "double":
            aggs = ", ".join(f"avg({m})" for m in mets)
            return f"SELECT ts, {HOST_COL}, {aggs} FROM cpu{where} SAMPLE BY {w}s ALIGN TO CALENDAR"
        if kind == "high":
            cols = ", ".join([HOST_COL, self.TIME_COL] + [_q(f) for f in fields])
            return f"SELECT {cols} FROM cpu{where}{' AND ' if where else ' WHERE '}{_q('usage_user')} > {spec['threshold']}"
        if kind == "last":
            cols = ", ".join([HOST_COL, self.TIME_COL] + [_q(f) for f in fields])
            return f"SELECT {cols} FROM cpu LATEST ON ts PARTITION BY {HOST_COL}"
        if kind == "toplimit":
            return (
                f"SELECT * FROM (SELECT ts, max({mets[0]}) FROM cpu WHERE ts < cast({int(b['end']) * 1_000_000} as timestamp) SAMPLE BY {w}s ALIGN TO CALENDAR) "
                f"ORDER BY ts DESC LIMIT {spec['limit']}"
            )
        raise ValueError(kind)

    def sql(self, qid, binding):
        text = self.sql_text(qid, binding, self.cpu_fields())
        return [tuple(_epoch(v) for v in r) for r in self.cx.execute(text).fetchall()]


# ---------------------------------------------------------------- CrateDB (a served engine; the table lanes' container, client and class settings)

# Design 3.8: the generator cannot produce three query types for CrateDB (it exits with an error), so for that engine they are `cannot`, and the cell says so.
CRATE_CANNOT = {
    q: "the TSBS query generator exits with an error for this query type on CrateDB (design 3.8)"
    for q in ("cpu-max-all-1", "cpu-max-all-8", "high-cpu-all")
}


class TsCrateDB(TsBase, tc.CrateEngine):
    """CrateDB in a container (`tc.CRATE_IMAGE`, pinned by digest), through the vendor's `crate` client over HTTP. One table per measurement in the layout of the other engines (tags as `TEXT`,
    `time` as epoch seconds in a `BIGINT`, the readings as `BIGINT` or `DOUBLE PRECISION`), the shards follow the cpuset and there is no replica, as in the table lanes. The SQL is the
    lane's common text (`sql_text`): CrateDB runs it as written. CrateDB has no `CREATE INDEX` (every column carries its inverted index and doc values), so the lane's two indexes have no equivalent
    and the load has no index step. Bulk path: the client's bulk insert (`INSERT ... VALUES (?, ...)` with a list of argument rows, CrateDB's documented bulk operation over HTTP), then `REFRESH TABLE`
    of every measurement inside the clock: a row is searchable only after a refresh. The class is the table's translog (`ASYNC` with a 1 s sync interval for `bounded`, `REQUEST` for `strict`,
    design 6.6), set in `CREATE TABLE` and, on a clone of a loaded store, with `ALTER TABLE`, and read back from `information_schema.tables`. Three query types are `cannot express` (design 3.8)."""

    name = "cratedb"
    klass = "served"
    DESIGN_ROW = "cratedb"
    IMAGE = tc.CRATE_IMAGE
    TYPES = {"i": "BIGINT", "f": "DOUBLE PRECISION"}
    CANNOT = CRATE_CANNOT
    TABLES_REFRESHED = ()
    INSERT_CHUNK = 10_000
    PROBE = "readback_probe"
    BULK_PATH = "the client's bulk insert (`INSERT ... VALUES (?, ...)` with argument rows, 10,000 per request), then `REFRESH TABLE` of every measurement; CrateDB has no index to build"

    def __init__(self, cpus="0-5", mem_gb=6, durability=bc.DEFAULT_CLASS, **kw):
        super().__init__(cpus, mem_gb, durability, **kw)
        self.cname = self.run_vol = None

    @classmethod
    def unavailable_reason(cls):
        import importlib.util
        import subprocess

        if importlib.util.find_spec("crate") is None:
            return "the `crate` client is not installed in this environment"
        if not shutil.which("docker"):
            return "docker is not available"
        r = subprocess.run(["docker", "image", "inspect", cls.IMAGE], capture_output=True, text=True)
        return None if r.returncode == 0 else f"the image {cls.IMAGE} is not present (docker pull it)"

    def index_plan(self):
        return [
            "no index step: CrateDB has no CREATE INDEX, every column carries its inverted index and doc values, so (hostname, time) and (time) have no equivalent"
        ]

    def create_indexes(self, schema):
        pass

    def _with(self):
        want = self.CLASS_SETTINGS[self.durability]
        sync = (
            f", \"translog.sync_interval\" = '{want['translog.sync_interval_ms']}ms'"
            if "translog.sync_interval_ms" in want
            else ""
        )
        return f"number_of_replicas = 0, \"translog.durability\" = '{want['translog.durability']}'{sync}"

    def ddl(self, schema):
        out = []
        for m, (tags, fields) in schema.m.items():
            cols = [f"{_q(t)} TEXT" for t in tags] + ['"time" BIGINT'] + [f"{_q(f)} {self.TYPES[k]}" for f, k in fields]
            out.append(
                f"CREATE TABLE {_q(m)} ({', '.join(cols)}) CLUSTERED INTO {tc.cpu_count(self.cpus)} SHARDS WITH ({self._with()})"
            )
        return out

    def create_schema(self, schema, with_indexes):
        self.cur.execute(f"DROP TABLE IF EXISTS {self.PROBE}")
        TsBase.create_schema(self, schema, with_indexes)
        self._wait_green()

    def insert_sql(self, m):
        return f"INSERT INTO {m} VALUES ({', '.join(['?'] * len(self.schema.columns(m)))})"

    def refresh(self):
        for m in self.schema.m:
            self.cur.execute(f"REFRESH TABLE {m}")

    def ingest_bulk(self, schema, batches, run_dir):
        for batch in batches:
            for m, rows in batch.items():
                for i in range(0, len(rows), self.INSERT_CHUNK):
                    self.many(self.insert_sql(m), rows[i : i + self.INSERT_CHUNK])
        self.refresh()
        return {"path": self.BULK_PATH, "batches": len(batches), "index_build_s": 0.0}

    def load(self, data_dir, store):
        import json
        import uuid

        os.makedirs(store, exist_ok=True)
        prep = data.prepare_batches(data.files_of(data_dir), 10_000)
        vol = f"ts_crate_golden_{uuid.uuid4().hex[:8]}"
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, vol)
        t0 = time.time()
        ok = False
        try:
            self._start(vol)
            self.create_schema(prep[0], with_indexes=False)
            info = self.ingest(prep)
            counts = self.counts()
            self.cur.execute("ANALYZE")
            build = time.time() - t0
            self.cx.close()
            self.cx = self.cur = None
            self._stop_container()
            ok = True
        finally:  # a failed load must not leave its container or its volume behind
            if not ok:
                self.cx = self.cur = None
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
        }

    def open(self, store, run_dir, writable):
        import json
        import subprocess
        import uuid

        self.run_vol = f"ts_crate_run_{uuid.uuid4().hex[:10]}"
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, self.run_vol)
        if self.fresh:
            self._start(self.run_vol)
            # the class lives in the tables, so an empty database has nothing to read back: a probe table with the class settings stands in until `create_schema` drops it
            self.cur.execute(f"CREATE TABLE {self.PROBE} (x INTEGER) CLUSTERED INTO 1 SHARDS WITH ({self._with()})")
            self._wait_green()
            return
        vol = json.load(open(os.path.join(store, "store.json")))["volume"]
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
        self._wait_green()
        self.cur.execute(
            "SELECT table_name FROM information_schema.tables WHERE table_schema = 'doc' AND table_type = 'BASE TABLE' ORDER BY table_name"
        )
        want = self.CLASS_SETTINGS[self.durability]
        sync = (
            f", \"translog.sync_interval\" = '{want['translog.sync_interval_ms']}ms'"
            if "translog.sync_interval_ms" in want
            else ""
        )
        for (t,) in self.cur.fetchall():  # the class, set explicitly on the clone and read back by `settings()`
            self.cur.execute(
                f"ALTER TABLE {_q(t)} SET (\"translog.durability\" = '{want['translog.durability']}'{sync})"
            )
        self._wait_green()

    def expected_settings(self):
        return dict(self.CLASS_SETTINGS[self.durability], replicas=["0"])

    def settings(self):
        s = tc.CrateEngine.settings(self)
        return {
            "translog.durability": s["translog.durability"],
            "translog.sync_interval_ms": s["translog.sync_interval_ms"],
            "replicas": s["replicas"],
        }

    def durability_readback(self):
        s = self.settings()
        return {k: s[k] for k in ("translog.durability", "translog.sync_interval_ms")} | {
            "class_flag": self.class_flag()
        }

    run_stats_cgroup = tl.PostgresEngine.run_stats

    def run_stats(self):
        return {**TsBase.run_stats(self), **self.run_stats_cgroup()}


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
            self.create_indexes(schema)
        return {"path": self.BULK_PATH, "batches": len(batches), "index_build_s": time.perf_counter() - t0}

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
        self._connect(path)
        try:
            self.create_schema(prep[0], with_indexes=False)
            info = self.ingest(prep)
            counts = self.counts()
        finally:
            self.close()
        return {"build_s": time.time() - t0, "rows": counts, "bulk_path": info["path"], "indexes": self.index_plan()}

    def open(self, store, run_dir, writable):
        path = os.path.join(run_dir, self.DIRNAME)
        shutil.rmtree(path, ignore_errors=True)
        os.makedirs(run_dir, exist_ok=True)
        if not self.fresh:
            shutil.copytree(os.path.join(store, self.DIRNAME), path)  # one store per run, on a copy of the loaded one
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
    """SurrealDB served: the table lanes' container (`tse.SURREAL_IMAGE`, v3.2.6 pinned by digest) and client (the SDK over the WebSocket RPC, `surreal_common.served_client`), on RocksDB. The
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
        ok = False
        try:
            self._start(vol)
            self.retries = 0
            version = str(self.cx.version()).replace("surrealdb-", "")
            self.create_schema(prep[0], with_indexes=False)
            info = self.ingest(prep)
            counts = self.counts()
            build = time.time() - t0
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
        self.create_indexes(schema)
        return {"path": self.BULK_PATH, "batches": len(batches), "index_build_s": time.perf_counter() - t0}

    def load(self, data_dir, store):
        import json
        import uuid

        os.makedirs(store, exist_ok=True)
        prep = data.prepare_batches(data.files_of(data_dir), 10_000)
        vol = f"ts_arango_golden_{uuid.uuid4().hex[:8]}"
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, vol)
        t0 = time.time()
        ok = False
        try:
            self._start(vol)
            self.sysdb.create_database(self.DBNAME)
            self._connect()
            version = self.db.version()
            self.create_schema(prep[0], with_indexes=False)
            info = self.ingest(prep)
            counts = self.counts()
            build = time.time() - t0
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
        import subprocess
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
        hosts = ", ".join("'" + _q(h) + "'" for h in b.get("hosts", []))
        conds = []
        if spec["hosts"] != "all":
            conds.append(f"{HOST_COL} IN [{hosts}]")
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

    def state_digests(self):
        """The rows of every measurement in windows of `STATE_WINDOW_S` seconds of the timestamp, read in the lane's column order, hashed in the lane's order-independent way."""
        out = {}
        for m, (tags, fields) in self.schema.m.items():
            d = data.TableDigest()
            span = self.rows(f"SELECT min(ts) AS c0, max(ts) AS c1 FROM {m}")[0]
            if span["c0"] is not None:
                lo, hi = _arcade_epoch(span["c0"]), _arcade_epoch(span["c1"])
                cols = ", ".join(
                    [f"{_q(t)} AS c{i}" for i, t in enumerate(tags)]
                    + [f"ts AS c{len(tags)}"]
                    + [f"{_q(f)} AS c{len(tags) + 1 + i}" for i, (f, _) in enumerate(fields)]
                )
                n = len(tags) + 1 + len(fields)
                for a in range(lo, hi + 1, self.STATE_WINDOW_S):
                    for r in self.rows(
                        f"SELECT {cols} FROM {m} WHERE ts >= {a * 1000} AND ts < {(a + self.STATE_WINDOW_S) * 1000}"
                    ):
                        row = [r[f"c{i}"] for i in range(n)]
                        row[len(tags)] = _arcade_epoch(row[len(tags)])
                        d.add(tuple(row))
            out[m] = d.to_json()
        return out

    def mutable_samples(self):
        return _arcade_mutable(self.types_text())

    def wait_compacted(self, bound_s=180.0):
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
    OWN_JOB = True
    PROCESS_START_CLASS = True  # `txWalFlush` is a JVM argument: each class is read back in a process of its own (time_series_cli.durability_record)
    JAVA = "21"
    ARCADEDB_BUILD = "jvm"  # `arcadedb_embedded_native` is this class on the `arcadedb` wheel (arcadedb_build.variant)
    FORM = "embedded"
    EXTRA_DEPS = [ab.wheel_dep("jvm"), "numpy"]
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
                "heap_size": f"{max(1, int(self.mem_gb * 0.75))}g",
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
        self.create_schema(prep[0], with_indexes=False)
        info = self.ingest(prep)
        counts = self.counts()
        build = time.time() - t0
        settle = self.wait_compacted()
        back = self.settings()["txWalFlush"]
        self.close()
        size = sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(path) for f in fs)
        return {
            "build_s": build,
            "rows": counts,
            "store_bytes": size,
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
        shutil.copytree(os.path.join(store, "db"), dst)  # one JVM per database directory: every run has its own copy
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
            "heap": f"{max(1, int(self.mem_gb * 0.75))}g",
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
    container per run on a clone of the loaded volume, or on an empty volume for an ingest cell. The sync calls of a served engine are counted on the server side by `experiments/durability_audit`."""

    name = "arcadedb_server"
    klass = "served"
    EXTRA_DEPS = ["requests"]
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
        import subprocess

        if importlib.util.find_spec("requests") is None:
            return "the requests package is not installed in this environment"
        if not shutil.which("docker"):
            return "docker is not available"
        r = subprocess.run(["docker", "image", "inspect", cls.IMAGE], capture_output=True, text=True)
        return None if r.returncode == 0 else f"the image {cls.IMAGE} is not present (docker pull it)"

    def java_opts(self):
        return (
            f"-Xmx{max(1, int(self.mem_gb * 0.75))}g -Darcadedb.server.rootPassword={self.PASSWORD} "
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
            "--cpuset-cpus",
            self.cpus,
            "--cpus",
            str(tl.cores_of(self.cpus)),
            "--memory",
            tl.docker_memory(self.mem_gb),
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
        deadline = time.time() + 180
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
        self.http = requests.Session()
        self.http.auth = (self.USER, self.PASSWORD)

    def _post(self, path, body, timeout=900):
        r = self.http.post(self.url_ + path, json=body, timeout=timeout)
        if r.status_code >= 300:
            raise RuntimeError(f"HTTP {r.status_code}: {r.text[:300]}")
        return r.json().get("result", [])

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
            r = self.http.post(url, data="\n".join(buf).encode(), headers={"Content-Type": "text/plain"}, timeout=900)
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
            self.create_schema(prep[0], with_indexes=False)
            info = self.ingest(prep)
            counts = self.counts()
            build = time.time() - t0
            settle = self.wait_compacted()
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
        import subprocess
        import uuid

        self.run_vol = f"ts_adb_run_{uuid.uuid4().hex[:10]}"
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, self.run_vol)
        if self.fresh:
            self._start(self.run_vol)
            self.server_command(f"create database {ARCADE_DB}")
            return
        meta = json.load(open(os.path.join(store, "store.json")))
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
                f"{meta['volume']}:/from:ro",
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
            **ab.identity("server", self.ARCADEDB_BUILD, self.java_opts()),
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
        TsQuestDB,
        TsCrateDB,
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
                TsArcadeEmbedded, "arcadedb_embedded_native", "native", EXTRA_DEPS=[ab.wheel_dep("native"), "numpy"]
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
