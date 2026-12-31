"""The table engines of the table lanes, loaded with the flattened OpenAlex works (one schema description, `oa_spec.TABLES`).

SQLite, DuckDB and PostgreSQL get the tables as they are: primary keys from the mapping, the indexes of `oa_spec.INDEXES`. ArcadeDB embedded
has no ad hoc JOIN, so it loads in the three forms its design page (6.2) names, each its own database:

  * `plain`  : one document type per table, the same columns, indexes on the keys (the tables as they are; a join cannot be written);
  * `links`  : `plain` plus record LINK properties that make the foreign keys followable: `work_authorships.work` (to `works`),
               `work_authorship_institutions.authorship` (to `work_authorships`);
  * `edges`  : every table a vertex type, plus the edge types `has_authorship` (works to work_authorships) and `affiliated_with`
               (work_authorships to work_authorship_institutions), so openCypher can walk them.

Every form keeps all the columns of the tables, so the equivalence check reads the same rows back from each.
"""

import os
import shutil
import sys
import time
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
TL = os.path.dirname(HERE)
EXPERIMENTS = os.path.dirname(TL)
for p in (HERE, TL, EXPERIMENTS):
    if p not in sys.path:
        sys.path.insert(0, p)

import memory_peak  # noqa: E402
import vendor_memory  # noqa: E402
import time_limits  # noqa: E402
import oa_spec as spec  # noqa: E402

DB = "oa"
BATCH = 20000


def workcol(table):
    """The column a table is ordered by in a dump: the work id (the rebuild groups by it), or the key of a derived table."""
    if table in spec.DERIVED:
        return spec.DERIVED_KEY[table]
    return "id" if table == "works" else "work_id"


def _cols(table):
    return [c for c, _ in spec.all_columns(table)]


def _kinds(table):
    return dict(spec.all_columns(table))


def _batches(it, n=BATCH):
    buf = []
    for r in it:
        buf.append(r)
        if len(buf) >= n:
            yield buf
            buf = []
    if buf:
        yield buf


def dml_tables():
    """Every table in load order: the mapped tables, then the derived ones."""
    return [t.name for t in spec.ordered_tables()] + list(spec.DERIVED)


def pk_of(table):
    if table in spec.DERIVED:
        return [spec.DERIVED_KEY[table]]
    return spec.TABLES[table].keynames


class OAEngine:
    name = ""
    klass = "in-process"
    ph = "?"
    has_txn = True

    def __init__(self, cpus="12-15", mem_gb=4):
        self.cpus, self.mem_gb = cpus, mem_gb
        self.cx = None

    # load / open
    def load(self, tables_dir, store):
        raise NotImplementedError

    def version(self):
        raise NotImplementedError

    def close(self):
        pass

    # reading
    def fetch(self, sql, params=(), names=None):
        raise NotImplementedError

    def exec(self, sql, params=()):
        raise NotImplementedError

    def begin(self):
        self.exec("BEGIN")

    def commit(self):
        self.exec("COMMIT")

    def rollback(self):
        self.exec("ROLLBACK")

    def sql(self, q):
        """The generic SQL text (`?` placeholders) in this engine's spelling."""
        return q

    def count(self, table):
        return int(self.fetch(f"SELECT count(*) AS n FROM {table}", (), ["n"])[0][0])

    def cited_sum(self):
        return int(self.fetch("SELECT coalesce(sum(cited_by_count), 0) AS s FROM works", (), ["s"])[0][0])

    def order(self, table):
        return f"ORDER BY {workcol(table)}"

    def dump(self, table):
        """All rows of a table as lists in column order, ordered by the work id (binary order), in pages."""
        names = _cols(table)
        yield from (
            list(r) for r in self.fetch(f"SELECT {', '.join(names)} FROM {table} {self.order(table)}", (), names)
        )

    def authors(self):
        for r in self.fetch(
            f"SELECT work_id, pos, author_id FROM work_authorships {self.order('work_authorships')}",
            (),
            ["work_id", "pos", "author_id"],
        ):
            yield r[0], r[1], r[2]

    def ddl_type(self, kind):
        return {"text": "TEXT", "int": "BIGINT", "float": "DOUBLE PRECISION", "bool": "BOOLEAN", "json": "TEXT"}[kind]

    def create_sql(self, table):
        cols = ", ".join(f'"{c}" {self.ddl_type(k)}' for c, k in spec.all_columns(table))
        pk = ", ".join(f'"{c}"' for c in pk_of(table))
        return f"CREATE TABLE {table} ({cols}, PRIMARY KEY ({pk}))"

    def index_sql(self):
        return [(f"CREATE INDEX ix_{t}_{'_'.join(cs)} ON {t} ({', '.join(cs)})") for t, cs in spec.INDEXES]

    def insert_sql(self, table):
        names = _cols(table)
        return f"INSERT INTO {table} ({', '.join(names)}) VALUES ({', '.join([self.ph] * len(names))})"

    def is_syntax_error(self, exc):
        return False


class SQLiteOA(OAEngine):
    name = "sqlite"
    ddl = {"text": "TEXT", "int": "INTEGER", "float": "REAL", "bool": "INTEGER", "json": "TEXT"}

    def ddl_type(self, kind):
        return self.ddl[kind]

    def load(self, tables_dir, store):
        import sqlean as sqlite3  # the pinned SQLite, sqlite_pin.py

        os.makedirs(store, exist_ok=True)
        path = os.path.join(store, "oa.sqlite")
        for s in ("", "-wal", "-shm"):
            if os.path.exists(path + s):
                os.remove(path + s)
        self.sqlite3 = sqlite3
        cx = sqlite3.connect(path, isolation_level=None, timeout=time_limits.QUERY_LIMIT_S)
        cx.execute("PRAGMA journal_mode=WAL")
        cx.execute("PRAGMA synchronous=OFF")
        t0, counts = time.time(), {}
        memory_peak.stage("data")
        its = spec.read_tables(tables_dir)
        for t in dml_tables():
            cx.execute(self.create_sql(t))
            cx.execute("BEGIN")
            n = 0
            for b in _batches(its[t]):
                cx.executemany(self.insert_sql(t), b)
                n += len(b)
            cx.execute("COMMIT")
            counts[t] = n
        memory_peak.stage("index")
        for s in self.index_sql():
            cx.execute(s)
        memory_peak.stage("finish")
        cx.execute("ANALYZE")
        cx.close()
        self.cx = sqlite3.connect(path, isolation_level=None, timeout=time_limits.QUERY_LIMIT_S)
        self.cx.execute("PRAGMA synchronous=FULL")
        return {"build_s": time.time() - t0, "rows": counts}

    def version(self):
        return f"sqlite {self.sqlite3.sqlite_version}"

    def close(self):
        if self.cx:
            self.cx.close()
            self.cx = None

    def fetch(self, sql, params=(), names=None):
        return self.cx.execute(sql, params).fetchall()

    def exec(self, sql, params=()):
        self.cx.execute(sql, params)

    def is_syntax_error(self, exc):
        return "syntax error" in str(exc).lower() or "no such function" in str(exc).lower()


class DuckDBOA(OAEngine):
    name = "duckdb"
    ddl = {"text": "VARCHAR", "int": "BIGINT", "float": "DOUBLE", "bool": "BOOLEAN", "json": "VARCHAR"}

    def ddl_type(self, kind):
        return self.ddl[kind]

    def load(self, tables_dir, store):
        import duckdb

        self.duckdb = duckdb
        os.makedirs(store, exist_ok=True)
        path = os.path.join(store, "oa.duckdb")
        for s in ("", ".wal"):
            if os.path.exists(path + s):
                os.remove(path + s)
        self.cx = duckdb.connect(
            path, config={"memory_limit": f"{int(self.mem_gb * 1024 * 0.8)}MiB", "threads": str(self._threads())}
        )
        t0, counts = time.time(), {}
        memory_peak.stage("data")
        its = spec.read_tables(tables_dir)
        for t in dml_tables():
            self.cx.execute(self.create_sql(t))
            n = 0
            for b in _batches(its[t]):
                self.cx.executemany(self.insert_sql(t), b)
                n += len(b)
            counts[t] = n
        memory_peak.stage("index")
        for s in self.index_sql():
            self.cx.execute(s)
        memory_peak.stage("finish")
        self.cx.execute("CHECKPOINT")
        return {"build_s": time.time() - t0, "rows": counts}

    def _threads(self):
        a, _, z = self.cpus.partition("-")
        return max(1, int(z) - int(a) + 1) if z else 1

    def version(self):
        return f"duckdb {self.duckdb.__version__}"

    def close(self):
        if self.cx:
            self.cx.close()
            self.cx = None

    def fetch(self, sql, params=(), names=None):
        return self.cx.execute(sql, list(params)).fetchall()

    def exec(self, sql, params=()):
        self.cx.execute(sql, list(params))

    def is_syntax_error(self, exc):
        return type(exc).__name__ in ("ParserException", "BinderException", "CatalogException")


class PostgresOA(OAEngine):
    name = "postgresql"
    klass = "served"
    ph = "%s"

    def __init__(self, cpus="12-15", mem_gb=4):
        super().__init__(cpus, mem_gb)
        import table_engines

        self._pg = table_engines.PostgresEngine(cpus=cpus, mem_gb=mem_gb)
        self.image = table_engines.PG_IMAGE

    def sql(self, q):
        return q.replace("?", "%s")

    def order(self, table):
        return f'ORDER BY {workcol(table)} COLLATE "C"'

    def load(self, tables_dir, store):
        import table_engines

        vol = f"oa_pg_{uuid.uuid4().hex[:8]}"
        table_engines._sh("docker", "volume", "create", "--label", table_engines.RUN_LABEL, vol)
        self._vol = vol
        t0, counts = time.time(), {}
        memory_peak.stage("data")
        cx = self._pg._start(vol)
        cx.execute(f"CREATE DATABASE {DB}")
        cx.close()
        import psycopg

        self.psycopg = psycopg
        self.cx = psycopg.connect(
            host="127.0.0.1", port=self._pg.port, user="postgres", password="bench", dbname=DB, autocommit=True
        )
        its = spec.read_tables(tables_dir)
        for t in dml_tables():
            self.cx.execute(self.create_sql(t))
            n = 0
            with self.cx.cursor() as cur:
                with cur.copy(f"COPY {t} ({', '.join(_cols(t))}) FROM STDIN") as cp:
                    for r in its[t]:
                        cp.write_row(r)
                        n += 1
            counts[t] = n
        memory_peak.stage("index")
        for s in self.index_sql():
            self.cx.execute(s)
        memory_peak.stage("finish")
        self.cx.execute("ANALYZE")
        return {"build_s": time.time() - t0, "rows": counts}

    def version(self):
        return (
            "postgresql "
            + self.cx.execute("SHOW server_version").fetchone()[0]
            + " image "
            + self.image.split("@")[-1][:19]
        )

    def close(self):
        import table_engines

        try:
            if self.cx:
                self.cx.close()
        finally:
            self.cx = None
            if getattr(self._pg, "cname", None):
                table_engines.remove_container(self._pg.cname, check=False)
            if getattr(self, "_vol", None):
                table_engines._sh("docker", "volume", "rm", "-f", self._vol, check=False)

    def fetch(self, sql, params=(), names=None):
        return self.cx.execute(sql, params).fetchall()

    def exec(self, sql, params=()):
        self.cx.execute(sql, params)

    def is_syntax_error(self, exc):
        e = self.psycopg.errors
        return isinstance(exc, (e.SyntaxError, e.UndefinedFunction, e.FeatureNotSupported))


class ArcadeOA(OAEngine):
    """ArcadeDB embedded in one of its three forms (`plain`, `links`, `edges`)."""

    klass = "in-process"
    ddl = {"text": "STRING", "int": "LONG", "float": "DOUBLE", "bool": "BOOLEAN", "json": "STRING"}
    LINKS = {
        "work_authorships": ("work", "works", lambda r: (r[0],)),
        "work_authorship_institutions": ("authorship", "work_authorships", lambda r: (r[0], r[1])),
    }

    def __init__(self, form="plain", cpus="12-15", mem_gb=4):
        super().__init__(cpus, mem_gb)
        assert form in ("plain", "links", "edges")
        self.form = form
        self.name = "arcadedb_embedded" if form == "plain" else f"arcadedb_embedded_{form}"
        self._tx = False

    def ddl_type(self, kind):
        return self.ddl[kind]

    def _lib(self):
        import _arcadedb_import
        import bench_common

        self.ai, self.bc = _arcadedb_import, bench_common
        return _arcadedb_import.load()

    def _kw(self):
        return {
            "jvm_kwargs": {
                "heap_size": vendor_memory.jvm_heap(self.mem_gb),
                "jvm_args": self.bc.arcade_jvm_args(cls="strict"),
            }
        }

    def load(self, tables_dir, store):
        arcadedb = self._lib()
        os.makedirs(store, exist_ok=True)
        path = os.path.join(store, "db-" + self.form)
        shutil.rmtree(path, ignore_errors=True)
        db = self.db = arcadedb.create_database(path, **self._kw())
        self.cx = db
        t0, counts = time.time(), {}
        memory_peak.stage("data")
        its = spec.read_tables(tables_dir)
        kw = "VERTEX" if self.form == "edges" else "DOCUMENT"
        rids = {}
        for t in dml_tables():
            db.command("sql", f"CREATE {kw} TYPE {t}")
            for c, k in spec.all_columns(t):
                db.command("sql", f"CREATE PROPERTY {t}.`{c}` {self.ddl_type(k)}")
            if self.form == "links" and t in self.LINKS:
                db.command("sql", f"CREATE PROPERTY {t}.{self.LINKS[t][0]} LINK OF {self.LINKS[t][1]}")
            names = _cols(t)
            n = 0
            for b in _batches(its[t], 5000):
                recs = []
                for r in b:
                    d = {c: v for c, v in zip(names, r) if v is not None}
                    if self.form == "links" and t in self.LINKS:
                        lname, ptable, key = self.LINKS[t]
                        d[lname] = rids[ptable][key(r)]
                    recs.append(d)
                db.insert_many(t, recs, parallel=False)
                n += len(b)
            counts[t] = n
            memory_peak.stage("index")
            db.command("sql", f"CREATE INDEX ON {t} ({', '.join('`' + c + '`' for c in pk_of(t))}) UNIQUE")
            memory_peak.stage("data")
            if self.form == "links" and t in ("works", "work_authorships"):
                keys = pk_of(t)
                rows = db.query("sql", f"SELECT @rid AS rid, {', '.join(keys)} FROM {t}").to_list()
                rids[t] = {tuple(d[k] for k in keys): d["rid"] for d in rows}
        memory_peak.stage("index")
        for t, cs in spec.INDEXES:
            db.command("sql", f"CREATE INDEX ON {t} ({', '.join(cs)}) NOTUNIQUE")
        if self.form == "edges":
            memory_peak.stage("data")
            self._edges()
        return {"build_s": time.time() - t0, "rows": counts}

    def _edges(self):
        db = self.db
        db.command("sql", "CREATE EDGE TYPE has_authorship")
        db.command("sql", "CREATE EDGE TYPE affiliated_with")
        r = {}
        for t, keys in (
            ("works", ["id"]),
            ("work_authorships", ["work_id", "pos"]),
            ("work_authorship_institutions", ["work_id", "authorship_pos", "pos"]),
        ):
            rows = db.query("sql", f"SELECT @rid AS rid, {', '.join(keys)} FROM {t}").to_list()
            r[t] = {tuple(d[k] for k in keys): d["rid"] for d in rows}
        db.begin()
        for (w, p), rid in r["work_authorships"].items():
            db.command("sql", f"CREATE EDGE has_authorship FROM {r['works'][(w,)]} TO {rid}")
        for (w, a, _), rid in r["work_authorship_institutions"].items():
            db.command("sql", f"CREATE EDGE affiliated_with FROM {r['work_authorships'][(w, a)]} TO {rid}")
        db.commit()

    def version(self):
        return "arcadedb " + self.ai.dist_version()

    def close(self):
        if self.cx:
            self.cx.close()
            self.cx = None

    def fetch(self, sql, params=(), names=None):
        rows = self.db.query("sql", sql, *params).to_list()
        if names is None:
            return [tuple(d.values()) for d in rows]
        return [tuple(d.get(n) for n in names) for d in rows]

    def cypher(self, q, names):
        rows = self.db.query("opencypher", q).to_list()
        return [tuple(d.get(n) for n in names) for d in rows]

    def exec(self, sql, params=()):
        word = sql.strip().upper()
        if word == "BEGIN":
            self._tx = True
            return self.db.begin()
        if word == "COMMIT":
            self._tx = False
            return self.db.commit()
        if word == "ROLLBACK":
            self._tx = False
            return self.db.rollback()
        if self._tx:
            return self.db.command("sql", sql, *params)
        self.db.begin()
        try:
            self.db.command("sql", sql, *params)
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise

    def insert_sql(self, table):
        return f"INSERT INTO {table} SET " + ", ".join(f"{c} = ?" for c in _cols(table))

    def order(self, table):
        return f"ORDER BY {workcol(table)}"

    def is_syntax_error(self, exc):
        m = str(exc).lower()
        return any(
            w in m
            for w in ("syntax", "parse", "encountered", "mismatched", "unexpected", "not supported", "unsupported")
        )


def make(name, cpus="12-15", mem_gb=4):
    if name == "sqlite":
        return SQLiteOA(cpus, mem_gb)
    if name == "duckdb":
        return DuckDBOA(cpus, mem_gb)
    if name == "postgresql":
        return PostgresOA(cpus, mem_gb)
    if name.startswith("arcadedb_embedded"):
        form = name.split("_", 2)[2] if name.count("_") >= 2 else "plain"
        return ArcadeOA(form, cpus, mem_gb)
    raise KeyError(name)


ENGINE_NAMES = [
    "sqlite",
    "duckdb",
    "postgresql",
    "arcadedb_embedded",
    "arcadedb_embedded_links",
    "arcadedb_embedded_edges",
]
