"""The four engines of the first cut, behind one small interface.

An engine is loaded once into a store directory (`load`), then every run calls `open(store, run_dir, writable)` and works on that store: a
read-only open of the file (SQLite, DuckDB), or a copy of it in the run's own directory or volume (writes, and every run of a database that
takes a lock or a data directory of its own: PostgreSQL, ArcadeDB). Settings are asked from the running engine, never assumed.
"""
import os
import shutil
import subprocess
import sys
import time
import uuid

import table_tpch as tpch

HERE = os.path.dirname(os.path.abspath(__file__))
EXPERIMENTS = os.path.dirname(HERE)
if EXPERIMENTS not in sys.path:
    sys.path.insert(0, EXPERIMENTS)

# postgres:18.7 by digest: the tag can move, the digest cannot.
PG_IMAGE = os.environ.get("TABLELANES_PG_IMAGE", "postgres@sha256:64c8b0d31e4ab6ea665e8426ea406a94bf52de3c05b3a4a8bf713704eefa9328")
LABEL = "mmdb.table_lanes=1"
RUN_LABEL = "mmdb.table_lanes.run=" + os.environ.get("TABLELANES_RUN_ID", "manual")
DB = "tpch"

# The rewrite rules each engine may use, in the order tried (PREREG section 4). Dates are ISO text in SQLite and ArcadeDB.
RULES = {
    "duckdb": ["interval-precision"],
    "postgresql": ["interval-precision"],
    "sqlite": ["interval-precision", "fold-date-arith", "extract-substring", "fold-literal-arith"],
    "arcadedb_embedded": ["interval-precision", "fold-date-arith", "fold-literal-arith"],
}


def _sh(*args, check=True, **kw):
    return subprocess.run(list(args), capture_output=True, text=True, check=check, **kw)


class Engine:
    name = ""
    klass = "in-process"
    ph = "?"
    has_txn = True

    def __init__(self, cpus="0-5", mem_gb=6, durability="strict"):
        if durability != "strict":
            raise ValueError(f"durability class {durability!r} is not registered: the one class of the next run is 'strict' (design 3.0)")
        self.cpus, self.mem_gb, self.durability = cpus, mem_gb, durability
        self.cx = None
        self.extra = {}

    def forms(self):
        return tpch.chain(RULES[self.name])

    # interface -------------------------------------------------------
    def load(self, data_dir, store):
        raise NotImplementedError

    def open(self, store, run_dir, writable):
        raise NotImplementedError

    def close(self):
        pass

    def version(self):
        raise NotImplementedError

    def settings(self):
        return {}

    def expected_settings(self):
        return {}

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

    def begin(self):
        self.exec("BEGIN")

    def commit(self):
        self.exec("COMMIT")

    def insert_sql(self, table):
        cols = [c for c, _ in tpch.TABLES[table]]
        return f"INSERT INTO {table} VALUES ({', '.join([self.ph] * len(cols))})"

    def is_syntax_error(self, exc):
        return False

    def adapt_row(self, table, row):
        """Text values from an update file to the values the engine's column types take."""
        out = []
        for (c, k), v in zip(tpch.TABLES[table], row):
            out.append(int(v) if k == "int" else (float(v) if k == "dec" else v))
        return tuple(out)

    def run_stats(self):
        return {}

    def ddl_type(self, kind):
        raise NotImplementedError


# ---------------------------------------------------------------- SQLite

class SQLiteEngine(Engine):
    name = "sqlite"
    FILE = "tpch.sqlite"   # a lane family with another data set names its own file
    TYPES = {"int": "INTEGER", "dec": "REAL", "text": "TEXT", "date": "TEXT"}

    def load(self, data_dir, store):
        import sqlite3
        os.makedirs(store, exist_ok=True)
        path = os.path.join(store, self.FILE)
        for suffix in ("", "-wal", "-shm"):
            if os.path.exists(path + suffix):
                os.remove(path + suffix)
        cx = sqlite3.connect(path, isolation_level=None)
        cx.execute("PRAGMA journal_mode=WAL")
        cx.execute("PRAGMA synchronous=OFF")   # the bulk load only; every run sets `strict` (FULL) explicitly
        t0 = time.time()
        counts = {}
        for t in tpch.LOAD_ORDER:
            cols = tpch.TABLES[t]
            cx.execute(f"CREATE TABLE {t} ({', '.join(f'{c} {self.TYPES[k]}' for c, k in cols)})")
            sql = f"INSERT INTO {t} VALUES ({', '.join('?' * len(cols))})"
            cx.execute("BEGIN")
            batch, n = [], 0
            for row in tpch.read_table(os.path.join(data_dir, f"{t}.tbl"), t, as_decimal=False):
                batch.append(row)
                n += 1
                if len(batch) >= 50000:
                    cx.executemany(sql, batch)
                    batch = []
            if batch:
                cx.executemany(sql, batch)
            cx.execute("COMMIT")
            counts[t] = n
        for t, cols, uniq in tpch.INDEXES:
            cx.execute(f"CREATE {'UNIQUE ' if uniq else ''}INDEX {tpch.index_name(t, cols, uniq)} ON {t} ({', '.join(cols)})")
        cx.execute("ANALYZE")
        cx.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        cx.close()
        return {"build_s": time.time() - t0, "rows": counts, "store_bytes": os.path.getsize(path),
                "ingest_path": "batched `executemany` INSERT, one transaction per table (SQLite has no bulk-load tool), `synchronous=OFF` for the load"}

    def open(self, store, run_dir, writable):
        import sqlite3
        src = os.path.join(store, self.FILE)
        if writable:
            os.makedirs(run_dir, exist_ok=True)
            dst = os.path.join(run_dir, self.FILE)
            shutil.copyfile(src, dst)
            self.cx = sqlite3.connect(dst, isolation_level=None)
            self.cx.execute("PRAGMA journal_mode=WAL")
        else:
            self.cx = sqlite3.connect(f"file:{src}?mode=ro", uri=True, isolation_level=None)
        self.cx.execute("PRAGMA synchronous=FULL")
        self.sqlite3 = sqlite3

    def close(self):
        if self.cx:
            self.cx.close()
            self.cx = None

    def version(self):
        return f"sqlite {self.sqlite3.sqlite_version}"

    def settings(self):
        c = self.cx
        return {"synchronous": {0: "OFF", 1: "NORMAL", 2: "FULL", 3: "EXTRA"}[c.execute("PRAGMA synchronous").fetchone()[0]],
                "journal_mode": c.execute("PRAGMA journal_mode").fetchone()[0].upper(), "cache_size": c.execute("PRAGMA cache_size").fetchone()[0]}

    def expected_settings(self):
        return {"synchronous": "FULL"}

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
        return isinstance(exc, self.sqlite3.OperationalError) and ("syntax error" in m or "no such function" in m or "near" in m)


# ---------------------------------------------------------------- DuckDB

class DuckDBEngine(Engine):
    name = "duckdb"
    FILE = "tpch.duckdb"
    TYPES = {"int": "INTEGER", "dec": "DECIMAL(15,2)", "text": "VARCHAR", "date": "DATE"}

    def load(self, data_dir, store):
        import duckdb
        os.makedirs(store, exist_ok=True)
        path = os.path.join(store, self.FILE)
        for suffix in ("", ".wal"):
            if os.path.exists(path + suffix):
                os.remove(path + suffix)
        cx = duckdb.connect(path, config={"memory_limit": self.duckdb_memory_limit()})
        t0 = time.time()
        counts = {}
        for t in tpch.LOAD_ORDER:
            cols = tpch.TABLES[t]
            cx.execute(f"CREATE TABLE {t} ({', '.join(f'{c} {self.TYPES[k]}' for c, k in cols)})")
            spec = ", ".join(f"'{c}': '{self.TYPES[k]}'" for c, k in cols) + ", 'dummy': 'VARCHAR'"
            cx.execute(f"INSERT INTO {t} SELECT {', '.join(c for c, _ in cols)} FROM read_csv('{os.path.join(data_dir, t + '.tbl')}', "
                       f"delim='|', header=false, columns={{{spec}}})")
            counts[t] = cx.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
        for t, cols, uniq in tpch.INDEXES:
            cx.execute(f"CREATE {'UNIQUE ' if uniq else ''}INDEX {tpch.index_name(t, cols, uniq)} ON {t} ({', '.join(cols)})")
        cx.execute("CHECKPOINT")
        cx.close()
        return {"build_s": time.time() - t0, "rows": counts, "store_bytes": os.path.getsize(path),
                "ingest_path": "`INSERT ... SELECT FROM read_csv` (DuckDB's CSV bulk path)"}

    def open(self, store, run_dir, writable):
        import duckdb
        self.duckdb = duckdb
        src = os.path.join(store, self.FILE)
        if writable:
            os.makedirs(run_dir, exist_ok=True)
            dst = os.path.join(run_dir, self.FILE)
            shutil.copyfile(src, dst)
            self.cx = duckdb.connect(dst, config={"memory_limit": self.duckdb_memory_limit()})
        else:
            self.cx = duckdb.connect(src, read_only=True, config={"memory_limit": self.duckdb_memory_limit()})

    def close(self):
        if self.cx:
            self.cx.close()
            self.cx = None

    def duckdb_memory_limit(self):
        # the vendor's default proportion (80 percent of the memory it may use) of this cell's budget, not of the host
        return f"{int(self.mem_gb * 1024 * 0.8)}MiB"

    def version(self):
        return f"duckdb {self.duckdb.__version__}"

    def settings(self):
        return {"threads": self.cx.execute("SELECT current_setting('threads')").fetchone()[0],
                "memory_limit": self.cx.execute("SELECT current_setting('memory_limit')").fetchone()[0], "fsync": "at commit"}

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

class PostgresEngine(Engine):
    name = "postgresql"
    DBNAME = DB
    klass = "served"
    ph = "%s"
    TYPES = {"int": "INTEGER", "dec": "DECIMAL(15,2)", "text": "VARCHAR", "date": "DATE"}

    def memory_mb(self):
        # the vendor's recommended proportions of this cell's budget: shared_buffers 25 percent, effective_cache_size 75 percent
        return int(self.mem_gb * 1024 * 0.25), int(self.mem_gb * 1024 * 0.75)

    @staticmethod
    def _pg_size(mb):
        return f"{mb // 1024}GB" if mb % 1024 == 0 else f"{mb}MB"

    def memory_flags(self):
        sb, ec = self.memory_mb()
        return ("-c", f"shared_buffers={self._pg_size(sb)}", "-c", f"effective_cache_size={self._pg_size(ec)}")

    def _start(self, volume, data_dir=None, flags=()):
        cname = f"tl-pg-{uuid.uuid4().hex[:10]}"
        args = ["docker", "run", "-d", "--name", cname, "--label", LABEL, "--label", RUN_LABEL, "--cpuset-cpus", self.cpus, "--memory", f"{self.mem_gb}g",
                "--shm-size", "1g", "-e", "POSTGRES_PASSWORD=bench", "-v", f"{volume}:/var/lib/postgresql", "-p", "127.0.0.1::5432"]
        if data_dir:
            args += ["-v", f"{data_dir}:/data:ro"]
        args += [PG_IMAGE, "postgres", *self.memory_flags(), *flags]
        r = subprocess.run(args, capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError("docker run failed: " + r.stderr.strip()[:300])
        self.cname = cname
        port = _sh("docker", "port", cname, "5432/tcp").stdout.split(":")[-1].strip()
        import psycopg
        self.psycopg = psycopg
        deadline = time.time() + 120
        while True:
            try:
                cx = psycopg.connect(host="127.0.0.1", port=int(port), user="postgres", password="bench", dbname="postgres", autocommit=True, connect_timeout=3)
                break
            except Exception:
                if time.time() > deadline:
                    raise RuntimeError("postgres did not start: " + _sh("docker", "logs", "--tail", "5", cname, check=False).stderr[-300:])
                time.sleep(0.5)
        self.port = int(port)
        return cx

    def load(self, data_dir, store):
        os.makedirs(store, exist_ok=True)
        vol = f"tl_pg_golden_{uuid.uuid4().hex[:8]}"
        _sh("docker", "volume", "create", "--label", RUN_LABEL, vol)
        t0 = time.time()
        cx = self._start(vol, data_dir)
        cx.execute(f"CREATE DATABASE {self.DBNAME}")
        cx.close()
        import psycopg
        cx = psycopg.connect(host="127.0.0.1", port=self.port, user="postgres", password="bench", dbname=self.DBNAME, autocommit=True)
        counts = {}
        for t in tpch.LOAD_ORDER:
            cols = tpch.TABLES[t]
            cx.execute(f"CREATE TABLE {t} ({', '.join(f'{c} {self.TYPES[k]}' for c, k in cols)})")
            cx.execute(f"COPY {t} FROM PROGRAM $$sed 's/|$//' /data/{t}.tbl$$ WITH (FORMAT text, DELIMITER '|')")
            counts[t] = cx.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
        for t, cols, uniq in tpch.INDEXES:
            cx.execute(f"CREATE {'UNIQUE ' if uniq else ''}INDEX {tpch.index_name(t, cols, uniq)} ON {t} ({', '.join(cols)})")
        cx.execute("ANALYZE")
        cx.execute("CHECKPOINT")
        cx.close()
        _sh("docker", "stop", "-t", "120", self.cname)
        _sh("docker", "rm", "-f", self.cname)
        import json
        with open(os.path.join(store, "store.json"), "w") as fh:
            json.dump({"volume": vol, "image": PG_IMAGE}, fh)
        return {"build_s": time.time() - t0, "rows": counts, "volume": vol, "ingest_path": "`COPY ... FROM PROGRAM` (PostgreSQL's documented bulk-load path), server flags as shipped for the load"}

    def open(self, store, run_dir, writable):
        import json
        vol = json.load(open(os.path.join(store, "store.json")))["volume"]
        self.run_vol = f"tl_pg_run_{uuid.uuid4().hex[:10]}"
        _sh("docker", "volume", "create", "--label", RUN_LABEL, self.run_vol)
        r = subprocess.run(["docker", "run", "--rm", "--label", LABEL, "--label", RUN_LABEL, "--entrypoint", "cp", "-v", f"{vol}:/from:ro", "-v", f"{self.run_vol}:/to",
                            PG_IMAGE, "-a", "/from/.", "/to/"], capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError("clone failed: " + r.stderr.strip()[:300])
        cx0 = self._start(self.run_vol, None, ("-c", "synchronous_commit=on"))
        cx0.close()
        self.cx = self.psycopg.connect(host="127.0.0.1", port=self.port, user="postgres", password="bench", dbname=self.DBNAME, autocommit=True)

    def run_stats(self):
        """Peak memory, CPU time and bytes moved of the server container, from its cgroup (best effort)."""
        out = {}
        try:
            cid = _sh("docker", "inspect", "-f", "{{.Id}}", self.cname).stdout.strip()
            for base in (f"/sys/fs/cgroup/system.slice/docker-{cid}.scope", f"/sys/fs/cgroup/docker/{cid}"):
                if os.path.isdir(base):
                    out["server_mem_peak_mib"] = int(open(base + "/memory.peak").read()) / 1048576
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
        except Exception as e:   # a missing cgroup file only costs a covariate
            out["server_stats_error"] = str(e)[:120]
        return out

    def close(self):
        try:
            if self.cx:
                self.cx.close()
        finally:
            self.cx = None
            if getattr(self, "cname", None):
                _sh("docker", "rm", "-f", self.cname, check=False)
            if getattr(self, "run_vol", None):
                _sh("docker", "volume", "rm", "-f", self.run_vol, check=False)

    def version(self):
        return "postgresql " + self.cx.execute("SHOW server_version").fetchone()[0] + " image " + PG_IMAGE.split("@")[-1][:19]

    def settings(self):
        keys = ["synchronous_commit", "fsync", "shared_buffers", "work_mem", "max_parallel_workers_per_gather", "effective_cache_size"]
        return {k: self.cx.execute(f"SHOW {k}").fetchone()[0] for k in keys}

    def expected_settings(self):
        sb, ec = self.memory_mb()
        return {"synchronous_commit": "on", "fsync": "on",
                "shared_buffers": self._pg_size(sb), "effective_cache_size": self._pg_size(ec)}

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


# ---------------------------------------------------------------- ArcadeDB embedded

class ArcadeEngine(Engine):
    name = "arcadedb_embedded"
    TYPES = {"int": "LONG", "dec": "DOUBLE", "text": "STRING", "date": "STRING"}

    def _lib(self):
        import _arcadedb_import
        import bench_common
        self.ai, self.bc = _arcadedb_import, bench_common
        return _arcadedb_import.load()

    def _kw(self):
        return {"jvm_kwargs": {"heap_size": f"{max(1, int(self.mem_gb * 0.75))}g", "jvm_args": self.bc.arcade_jvm_args(cls="strict")}}

    def load(self, data_dir, store):
        arcadedb = self._lib()
        os.makedirs(store, exist_ok=True)
        path = os.path.join(store, "db")
        shutil.rmtree(path, ignore_errors=True)
        db = arcadedb.create_database(path, **self._kw())
        t0 = time.time()
        counts = {}
        for t in tpch.LOAD_ORDER:
            cols = tpch.TABLES[t]
            db.command("sql", f"CREATE DOCUMENT TYPE {t}")
            for c, k in cols:
                db.command("sql", f"CREATE PROPERTY {t}.{c} {self.TYPES[k]}")
            batch, n = [], 0
            for row in tpch.read_table(os.path.join(data_dir, f"{t}.tbl"), t, as_decimal=False):
                batch.append({c: v for (c, _), v in zip(cols, row)})
                n += 1
                if len(batch) >= 20000:
                    db.insert_many(t, batch, parallel=True)
                    batch = []
            if batch:
                db.insert_many(t, batch, parallel=True)
            stored = int(db.query("sql", f"SELECT count(*) AS n FROM {t}").to_list()[0]["n"])
            if stored != n:
                raise SystemExit(f"{t}: stored {stored} of {n} rows, the load lost records")
            counts[t] = stored
        for t, cols, uniq in tpch.INDEXES:
            db.command("sql", f"CREATE INDEX ON {t} ({', '.join(cols)}) {'UNIQUE' if uniq else 'NOTUNIQUE'}")
        db.close()
        return {"build_s": time.time() - t0, "rows": counts, "ingest_path": "`insert_many(parallel=True)` batches of 20,000 (the engine's batch insert API), class `strict` set explicitly"}

    def open(self, store, run_dir, writable):
        arcadedb = self._lib()
        os.makedirs(run_dir, exist_ok=True)
        dst = os.path.join(run_dir, "db")
        shutil.rmtree(dst, ignore_errors=True)
        shutil.copytree(os.path.join(store, "db"), dst)   # one JVM per database directory: every run has its own copy
        self.db = arcadedb.open_database(dst, **self._kw())
        self.cx = self.db

    def close(self):
        if self.cx:
            self.cx.close()
            self.cx = None

    def version(self):
        return "arcadedb " + self.ai.dist_version()

    def settings(self):
        return {"durability": self.bc.arcade_durability_readback(fallback_cls=self.durability, db=self.db), "heap": f"{max(1, int(self.mem_gb * 0.75))}g"}

    def expected_settings(self):
        return {}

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

    def insert_sql(self, table):
        return f"INSERT INTO {table} SET " + ", ".join(f"{c} = ?" for c, _ in tpch.TABLES[table])

    def is_syntax_error(self, exc):
        m = str(exc).lower()
        return any(w in m for w in ("syntax", "parse", "encountered", "mismatched", "unexpected", "not supported", "unsupported"))


ENGINES = {c.name: c for c in (SQLiteEngine, DuckDBEngine, PostgresEngine, ArcadeEngine)}
