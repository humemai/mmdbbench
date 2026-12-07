"""Engines of the cross-model lane. Two run here, as the reference adapters of the design: SQLite (with a brute-force vector function) and DuckDB (with its list inner product,
brute force too, no extension), both in-process with a Python client, on three plain tables. They reuse the table lanes' engine classes (open of a store or a copy of it,
settings read-back, the classes of `bounded_class`). Every engine of the roster that this kit does not run yet is a stub whose cells are rows that say `not run` and why.

THE ADAPTER INTERFACE (what the harness calls; `CmBase` documents the defaults):

  load(data_dir, store)                  bulk-load the corpus into a store for the read cells; returns {build_s, rows, bulk_path, store_bytes, indexes}
  open(store, run_dir, writable)         a store, or a copy of it for a write cell
  settings(), expected_settings()        read back from the running engine, never assumed (design 3.0); `settings_ok()` compares them
  class_flag(), durability_fields()      from design 6.6, read back onto the row
  MODELS                                 how the engine gets to the three models (humemai/mmdbbench#47): {"vector", "graph", "record"}, in the fixed vocabulary of HOW below
  KIND[op]                               the printed form of a cell: `one`, `txn`, `glue` or `cannot`
  FORMS[op] -> [method names]            the first is the engine's own form, a later one a named rewrite; the default is the lower-case op id (`cm01`)
  cm01(b) .. cm04(b)                     {"seeds": [ids], "rows": [...]}   the read operations (rows as cross_model_data.Corpus builds them)
  cm06(b)                                {"paper": [...], "refs": [...]}  read, then update one counter and one validity field, in one transaction
  cm07(b)                                {"seeds": [...]}                 vector top-10, one hop, `views = views + 1` on each touched paper, in one transaction
  cm08(b), cm09(b)                       insert, delete (record, vector, edges), in one transaction
  state_of(ids), totals()                the post-state the harness checks against its own copy of the corpus
  trial_atomicity(n, id0, dim)           CM10: n trials with a failure between the record write and the vector write; returns the number of torn states

Layout: records(id, title, year, court, cites, views, valid), edges(src, dst) with an index on dst, vectors(id, v). The layout is the same for the SQL engines and is written down;
an engine that stores the corpus in its own best form (a graph, a document) says so in its own class.
"""
import os
import shutil
import struct
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TL = os.path.join(os.path.dirname(HERE), "table_lanes")
for p_ in (HERE, TL):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import cross_model_data as data  # noqa: E402
import table_engines as tl  # noqa: E402

EXP = os.path.dirname(HERE)
if EXP not in sys.path:
    sys.path.insert(0, EXP)
import bounded_class as bc  # noqa: E402

K = data.K
# the words of the `MODELS` declaration (docs/methodology.md, the tags of mmdbbench#47)
HOW = ("built in", "extension (", "separate process (", "separate product (", "none (")
RECORD = ("document", "table row", "node properties")
READ_KIND = {"CM01": "one", "CM02": "one", "CM03": "one", "CM04": "one"}
TXN_KIND = {"CM06": "txn", "CM07": "txn", "CM08": "txn", "CM09": "txn", "CM10": "txn"}


class InjectedFailure(Exception):
    """The failure of CM10, raised between the record write and the vector write."""


class CmBase:
    """The SQL of the reference adapters: one text for every SQL engine, written by us from the logical definitions of cross_model_cells.py. A subclass names its placeholder,
    how a vector is passed and scored, and its bulk path (and inherits the table lanes' engine class for `open`, `settings` and the classes)."""
    MODELS = {}
    KIND = {**READ_KIND, **TXN_KIND}
    FORMS = {}
    BULK_PATH = ""
    dim = 0
    CANNOT = {}

    # -- how a vector is passed to the engine and scored: a subclass sets both
    IP = "ip(v.v, ?)"

    def qv(self, q):
        raise NotImplementedError

    # -- schema
    def schema_ddl(self):
        return ["CREATE TABLE records (id BIGINT PRIMARY KEY, title VARCHAR, year INTEGER, court VARCHAR, cites INTEGER, views INTEGER, valid INTEGER)",
                "CREATE TABLE edges (src BIGINT, dst BIGINT, PRIMARY KEY (src, dst))",
                f"CREATE TABLE vectors (id BIGINT PRIMARY KEY, v {self.VTYPE})"]

    def index_ddl(self):
        return ["CREATE INDEX ix_edges_dst ON edges (dst)", "CREATE INDEX ix_records_year ON records (year)"]

    def index_plan(self):
        return ["records: primary key on id, an index on year (the CM02 filter and the CM04 filter)", "edges: primary key (src, dst), an index on dst (the in-edges of CM09)",
                "vectors: primary key on id; no vector index (brute force, an exact scan): the vector step is exact on this engine"]

    # -- the logical text of the vector step: the exact top-K by inner product, ties by id
    def top_sql(self, filt):
        if filt:
            return (f"SELECT v.id AS id, {self.IP} AS s FROM vectors v JOIN records r ON r.id = v.id WHERE r.year BETWEEN {self.ph} AND {self.ph} "
                    f"ORDER BY s DESC, v.id ASC LIMIT {K}")
        return f"SELECT v.id AS id, {self.IP} AS s FROM vectors v ORDER BY s DESC, v.id ASC LIMIT {K}"

    def _p(self, sql):
        return sql.replace("?", self.ph)

    def top_params(self, b, filt):
        """The parameters of `top_sql`, in the order of its placeholders."""
        return [self.qv(b["q"])] + (list(b["year"]) if filt else [])

    def cm01(self, b, filt=False):
        top = self._p(self.top_sql(filt))
        sql = (f"WITH top AS ({top}) SELECT r.id, r.title, r.year, r.court, r.cites FROM top JOIN records r ON r.id = top.id ORDER BY top.s DESC, top.id ASC")
        rows = [list(r) for r in self.fetch(sql, self.top_params(b, filt))]
        return {"seeds": [r[0] for r in rows], "rows": rows}

    def cm02(self, b):
        return self.cm01(b, filt=True)

    def cm03(self, b):
        top = self._p(self.top_sql(False))
        sql = (f"WITH top AS ({top}) SELECT top.id, e.dst, r.title, r.year, r.court, r.cites FROM top LEFT JOIN edges e ON e.src = top.id "
               "LEFT JOIN records r ON r.id = e.dst ORDER BY top.id, e.dst")
        rows = self.fetch(sql, self.top_params(b, False))
        seeds = sorted({r[0] for r in rows})
        return {"seeds": seeds, "rows": [[r[0], r[1], r[2], r[3], r[4], r[5]] for r in rows if r[1] is not None]}

    def cm04(self, b):
        top = self._p(self.top_sql(False))
        sql = (f"WITH top AS ({top}), h1 AS (SELECT DISTINCT e.dst AS id FROM top JOIN edges e ON e.src = top.id), "
               "h2 AS (SELECT DISTINCT e.dst AS id FROM h1 JOIN edges e ON e.src = h1.id), reach AS (SELECT id FROM h1 UNION SELECT id FROM h2) "
               "SELECT tag, id, title, year, court, cites FROM ("
               f"SELECT 0 AS tag, top.id AS id, CAST(NULL AS VARCHAR) AS title, CAST(NULL AS INTEGER) AS year, CAST(NULL AS VARCHAR) AS court, CAST(NULL AS INTEGER) AS cites FROM top "
               "UNION ALL SELECT 1, q.id, q.title, q.year, q.court, q.cites FROM ("
               f"SELECT r.id, r.title, r.year, r.court, r.cites FROM reach JOIN records r ON r.id = reach.id WHERE r.year >= {self.ph} AND r.id NOT IN (SELECT id FROM top) "
               f"ORDER BY r.cites DESC, r.id ASC LIMIT {K}) q) u ORDER BY tag, cites DESC, id ASC")
        rows = self.fetch(sql, [*self.top_params(b, False), b["year_min"]])
        return {"seeds": [r[1] for r in rows if r[0] == 0], "rows": [list(r[1:]) for r in rows if r[0] == 1]}

    # -- transactions
    def rollback(self):
        self.exec("ROLLBACK")

    def txn(self, fn):
        self.begin()
        try:
            out = fn()
        except BaseException:
            self.rollback()
            raise
        self.commit()
        return out

    def cm06(self, b):
        def body():
            paper = self.fetch(f"SELECT id, title, year, court, cites, views, valid FROM records WHERE id = {self.ph}", [b["id"]])[0]
            refs = [r[0] for r in self.fetch(f"SELECT dst FROM edges WHERE src = {self.ph} ORDER BY dst", [b["id"]])]
            self.exec(f"UPDATE records SET views = views + 1, valid = 1 WHERE id = {self.ph}", [b["id"]])
            return {"paper": list(paper), "refs": refs}
        return self.txn(body)

    def cm07(self, b):
        def body():
            top = self._p(self.top_sql(False))
            seeds = [r[0] for r in self.fetch(top, self.top_params(b, False))]
            marks = ", ".join([self.ph] * len(seeds))
            hop = [r[0] for r in self.fetch(f"SELECT DISTINCT dst FROM edges WHERE src IN ({marks})", seeds)]
            touched = sorted(set(seeds) | set(hop))
            self.exec(f"UPDATE records SET views = views + 1 WHERE id IN ({', '.join([self.ph] * len(touched))})", touched)
            return {"seeds": seeds}
        return self.txn(body)

    def cm08(self, b):
        def body():
            self.exec(f"INSERT INTO records VALUES ({', '.join([self.ph] * 7)})", [b["id"], *b["record"]])
            self.exec(f"INSERT INTO vectors VALUES ({self.ph}, {self.ph})", [b["id"], self.vv(b["vector"])])
            for d in b["refs"]:
                self.exec(f"INSERT INTO edges VALUES ({self.ph}, {self.ph})", [b["id"], d])
            return {}
        return self.txn(body)

    def cm09(self, b):
        def body():
            self.exec(f"DELETE FROM edges WHERE src = {self.ph} OR dst = {self.ph}", [b["id"], b["id"]])
            self.exec(f"DELETE FROM vectors WHERE id = {self.ph}", [b["id"]])
            self.exec(f"DELETE FROM records WHERE id = {self.ph}", [b["id"]])
            return {}
        return self.txn(body)

    def vv(self, v):
        """The value a vector column takes on a write."""
        return self.qv(v)

    # -- state
    def state_of(self, ids):
        out = {}
        for i in ids:
            rec = self.fetch(f"SELECT title, year, court, cites, views, valid FROM records WHERE id = {self.ph}", [i])
            out[str(i)] = {"rec": list(rec[0]) if rec else None,
                           "out": sorted(r[0] for r in self.fetch(f"SELECT dst FROM edges WHERE src = {self.ph}", [i])),
                           "in": sorted(r[0] for r in self.fetch(f"SELECT src FROM edges WHERE dst = {self.ph}", [i])),
                           "vec": bool(self.fetch(f"SELECT 1 FROM vectors WHERE id = {self.ph}", [i]))}
        return out

    def totals(self):
        r = self.fetch("SELECT count(*), coalesce(sum(views), 0), coalesce(sum(valid), 0) FROM records")[0]
        return {"records": int(r[0]), "edges": int(self.fetch("SELECT count(*) FROM edges")[0][0]), "vectors": int(self.fetch("SELECT count(*) FROM vectors")[0][0]),
                "views_sum": int(r[1]), "valid_sum": int(r[2])}

    def trial_atomicity(self, n, id0, dim):
        """CM10. Each trial: begin, write the record, fail, roll back (the failure is raised where the vector write would be), then read both models. A record or a vector left
        behind is torn. A control commits one full write and reads it back, so that a zero is not an engine that wrote nothing."""
        self.dim = dim
        torn = 0
        for t in range(n):
            i = id0 + t
            self.begin()
            try:
                self.exec(f"INSERT INTO records VALUES ({', '.join([self.ph] * 7)})", [i, f"trial {t}", 2000, "scotus", 0, 0, 1])
                raise InjectedFailure(f"failure between the record write and the vector write, trial {t}")
            except InjectedFailure:
                self.rollback()
            left = self.fetch(f"SELECT (SELECT count(*) FROM records WHERE id = {self.ph}) + (SELECT count(*) FROM vectors WHERE id = {self.ph})", [i, i])[0][0]
            torn += 1 if left else 0
        c = id0 + n
        self.txn(lambda: (self.exec(f"INSERT INTO records VALUES ({', '.join([self.ph] * 7)})", [c, "control", 2000, "scotus", 0, 0, 1]),
                          self.exec(f"INSERT INTO vectors VALUES ({self.ph}, {self.ph})", [c, self.vv([0.0] * dim)])))
        if self.state_of([c])[str(c)]["rec"] is None or not self.state_of([c])[str(c)]["vec"]:
            raise RuntimeError("the control write of the atomicity trial is not visible: the trial proves nothing")
        return torn

    # -- bulk
    def load_rows(self, data_dir):
        p = data.files_of(data_dir)
        return list(data.read_gz(p["records"])), list(data.read_gz(p["edges"])), list(data.read_gz(p["vectors"]))

    def bulk_insert(self, rec, edges, vec):
        self.begin()
        self.many(f"INSERT INTO records VALUES ({', '.join([self.ph] * 7)})", rec)
        self.many(f"INSERT INTO edges VALUES ({self.ph}, {self.ph})", edges)
        self.many(f"INSERT INTO vectors VALUES ({self.ph}, {self.ph})", [(i, self.vv(v)) for i, v in vec])
        self.commit()

    def state_digests(self):
        """Count and order-independent row hash per table, to check the loaded state against the manifest (vectors by id)."""
        out = {}
        for m, sql in (("records", "SELECT id, title, year, court, cites, views, valid FROM records"), ("edges", "SELECT src, dst FROM edges"), ("vectors", "SELECT id FROM vectors")):
            d = data.Digest()
            for r in self.fetch(sql):
                d.add(r[0] if m == "vectors" else list(r))
            out[m] = d.to_json()
        return out

    def counts(self):
        t = self.totals()
        return {"records": t["records"], "edges": t["edges"], "vectors": t["vectors"]}

    def load_info(self, build, path):
        return {"build_s": build, "rows": self.counts(), "store_bytes": os.path.getsize(path), "bulk_path": self.BULK_PATH, "indexes": self.index_plan()}

    def class_flag(self):
        return bc.flag_of(self.DESIGN_ROW)


# ---------------------------------------------------------------- SQLite

class CmSQLite(CmBase, tl.SQLiteEngine):
    name = "sqlite"
    FILE = "cross_model_lane.sqlite"
    VTYPE = "BLOB"
    BULK_PATH = "one transaction of batched `executemany` INSERTs (SQLite has no bulk loader in its Python client), indexes created after"
    MODELS = {"vector": "none (a client function over a BLOB column: an exact scan)", "graph": "none (the hop is a join on the edge table)", "record": "table row"}

    def qv(self, q):
        return struct.pack(f"{len(q)}f", *q)

    def _register(self):
        def ip(a, b):
            n = len(a) // 4
            return sum(x * y for x, y in zip(struct.unpack(f"{n}f", a), struct.unpack(f"{n}f", b)))
        self.cx.create_function("ip", 2, ip, deterministic=True)

    def open(self, store, run_dir, writable):
        super().open(store, run_dir, writable)
        self._register()

    def rollback(self):
        self.cx.execute("ROLLBACK")

    def load(self, data_dir, store):
        import sqlite3
        os.makedirs(store, exist_ok=True)
        path = os.path.join(store, self.FILE)
        for suffix in ("", "-wal", "-shm"):
            if os.path.exists(path + suffix):
                os.remove(path + suffix)
        rec, edges, vec = self.load_rows(data_dir)
        self.sqlite3 = sqlite3
        self.cx = sqlite3.connect(path, isolation_level=None)
        self.cx.execute("PRAGMA journal_mode=WAL")
        self.cx.execute("PRAGMA synchronous=OFF")        # the bulk load only; every run sets its class explicitly
        t0 = time.time()
        for s in self.schema_ddl():
            self.exec(s)
        self.bulk_insert(rec, edges, vec)
        for s in self.index_ddl():
            self.exec(s)
        self.exec("ANALYZE")
        self.exec("PRAGMA wal_checkpoint(TRUNCATE)")
        build = time.time() - t0
        self._register()
        info = self.load_info(build, path)
        self.close()
        return info


# ---------------------------------------------------------------- DuckDB

class CmDuckDB(CmBase, tl.DuckDBEngine):
    name = "duckdb"
    FILE = "cross_model_lane.duckdb"
    VTYPE = "FLOAT[]"
    IP = "list_inner_product(v.v, ?::FLOAT[])"
    BULK_PATH = "batched `executemany` INSERTs in one transaction (the lane's stand-in scale; the Appender and COPY are for the real size), indexes created after"
    MODELS = {"vector": "built in", "graph": "none (the hop is a join on the edge table)", "record": "table row"}      # the list inner product is in core; no index on this arm: an exact scan

    def qv(self, q):
        return [float(x) for x in q]

    def load(self, data_dir, store):
        import duckdb
        os.makedirs(store, exist_ok=True)
        path = os.path.join(store, self.FILE)
        for suffix in ("", ".wal"):
            if os.path.exists(path + suffix):
                os.remove(path + suffix)
        rec, edges, vec = self.load_rows(data_dir)
        self.duckdb = duckdb
        self.cx = duckdb.connect(path, config={"memory_limit": self.duckdb_memory_limit()})
        t0 = time.time()
        for s in self.schema_ddl():
            self.exec(s)
        self.bulk_insert(rec, edges, vec)
        for s in self.index_ddl():
            self.exec(s)
        self.exec("CHECKPOINT")
        build = time.time() - t0
        info = self.load_info(build, path)
        self.close()
        return info

    def many(self, sql, rows):
        self.cx.executemany(sql, [list(r) for r in rows])

    def begin(self):
        self.exec("BEGIN TRANSACTION")


# ---------------------------------------------------------------- PostgreSQL with pgvector (a container)

PGVECTOR_IMAGE = "pgvector/pgvector@sha256:4bdc16048580b56345bca441bffe8d9b45dd2f5d76963808c853df1661df6e00"     # 0.8.7-pg18, the image of the vector lane


class CmPostgres(CmBase, tl.PostgresEngine):
    """PostgreSQL 18 with pgvector 0.8.7 in a container pinned by digest (the image of the vector lane), one database, three plain tables and an HNSW index on the vectors at the
    extension's defaults (`vector_ip_ops`, m 16, ef_construction 64, ef_search 40), through psycopg in autocommit with explicit transactions. The vector step is the documented
    index form, `ORDER BY v <#> q LIMIT 10`, so it is approximate and its recall is measured against the exact top-10; for the filtered cell the documented answer to a filter that
    removes index candidates, `hnsw.iterative_scan = strict_order` (pgvector 0.8), is set on the connection and read back. The class is `synchronous_commit` as a server flag at the
    start of the container (design 6.6), read back with `SHOW`; one container per run on a clone of the loaded volume. The hop is a join on the edge table (the AGE extension is a
    separate arm). The sync calls of a served engine are counted on the server side by `experiments/durability_audit`, so `qualify` records them as `not run` for this class."""
    name = "postgresql"
    klass = "served"
    IMAGE = PGVECTOR_IMAGE
    DBNAME = "crossmodel"
    DESIGN_ROW = "postgresql"
    ph = "%s"
    VTYPE = "vector(DIM)"
    IP = "-(v.v <#> ?::vector)"
    BULK_PATH = "`COPY FROM STDIN` per table (PostgreSQL's documented bulk-load path), the HNSW and btree indexes created after the load"
    MODELS = {"vector": "extension (pgvector)", "graph": "none (the hop is a join on the edge table)", "record": "table row"}

    def schema_ddl(self):
        return ["CREATE EXTENSION IF NOT EXISTS vector"] + [s.replace("vector(DIM)", f"vector({self.dim})") for s in super().schema_ddl()]

    def index_ddl(self):
        return super().index_ddl() + ["CREATE INDEX ix_vectors_hnsw ON vectors USING hnsw (v vector_ip_ops)"]

    def index_plan(self):
        return super().index_plan()[:2] + ["vectors: primary key on id and an HNSW index (`vector_ip_ops`, m 16, ef_construction 64, ef_search 40: the extension's defaults)"]

    def top_sql(self, filt):
        where = f" WHERE r.year BETWEEN {self.ph} AND {self.ph}" if filt else ""
        join = " JOIN records r ON r.id = v.id" if filt else ""
        return f"SELECT v.id AS id, {self.IP} AS s FROM vectors v{join}{where} ORDER BY v.v <#> ?::vector LIMIT {K}"

    def top_params(self, b, filt):
        q = self.qv(b["q"])
        return [q] + (list(b["year"]) if filt else []) + [q]

    def qv(self, q):
        return "[" + ",".join(repr(float(x)) for x in q) + "]"

    def _flags(self):
        return ("-c", f"synchronous_commit={self.CLASS_SETTINGS[self.durability]['synchronous_commit']}")

    def _start(self, volume, data_dir=None, flags=()):
        """The table lanes' start of a container with this class's image (theirs is the plain PostgreSQL image)."""
        import subprocess
        import uuid
        cname = f"cm-pg-{uuid.uuid4().hex[:10]}"
        args = ["docker", "run", "-d", "--name", cname, "--label", tl.LABEL, "--label", tl.RUN_LABEL, "--cpuset-cpus", self.cpus, "--memory", f"{self.mem_gb}g",
                "--shm-size", "1g", "-e", "POSTGRES_PASSWORD=bench", "-v", f"{volume}:/var/lib/postgresql", "-p", "127.0.0.1::5432", self.IMAGE, "postgres",
                *self.memory_flags(), *flags]
        self.cname = cname
        with tl.term_deferred():
            r = subprocess.run(args, capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError("docker run failed: " + r.stderr.strip()[:300])
        port = tl._sh("docker", "port", cname, "5432/tcp").stdout.split(":")[-1].strip()
        import psycopg
        self.psycopg = psycopg
        deadline = time.time() + 120
        while True:
            try:
                cx = psycopg.connect(host="127.0.0.1", port=int(port), user="postgres", password="bench", dbname="postgres", autocommit=True, connect_timeout=3)
                break
            except Exception:      # noqa: BLE001
                if time.time() > deadline:
                    raise RuntimeError("postgres did not start: " + tl._sh("docker", "logs", "--tail", "5", cname, check=False).stderr[-300:])
                time.sleep(0.5)
        self.port = int(port)
        return cx

    def _connect(self):
        cx = self.psycopg.connect(host="127.0.0.1", port=self.port, user="postgres", password="bench", dbname=self.DBNAME, autocommit=True)
        cx.execute("SET hnsw.iterative_scan = strict_order")
        return cx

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

    def bulk_insert(self, rec, edges, vec):
        with self.cx.cursor() as cur:
            for table, rows in (("records", rec), ("edges", edges), ("vectors", [(i, self.qv(v)) for i, v in vec])):
                with cur.copy(f"COPY {table} FROM STDIN") as cp:
                    for r in rows:
                        cp.write_row(r)

    def load(self, data_dir, store):
        import json
        import uuid
        os.makedirs(store, exist_ok=True)
        rec, edges, vec = self.load_rows(data_dir)
        self.dim = len(vec[0][1])
        vol = f"cm_pg_golden_{uuid.uuid4().hex[:8]}"
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, vol)
        t0 = time.time()
        cx0 = self._start(vol, None, self._flags())
        cx0.execute(f"CREATE DATABASE {self.DBNAME}")
        cx0.close()
        self.cx = self._connect()
        for s in self.schema_ddl():
            self.exec(s)
        self.bulk_insert(rec, edges, vec)
        for s in self.index_ddl():
            self.exec(s)
        self.exec("ANALYZE")
        self.exec("CHECKPOINT")
        build = time.time() - t0
        rows = self.counts()
        self.cx.close()
        self.cx = None
        tl._sh("docker", "stop", "-t", "120", self.cname)
        tl._sh("docker", "rm", "-f", self.cname)
        self.cname = None
        with open(os.path.join(store, "store.json"), "w") as fh:
            json.dump({"volume": vol, "image": self.IMAGE}, fh)
        return {"build_s": build, "rows": rows, "volume": vol, "bulk_path": self.BULK_PATH, "indexes": self.index_plan()}

    def open(self, store, run_dir, writable):
        import json
        import subprocess
        import uuid
        vol = json.load(open(os.path.join(store, "store.json")))["volume"]
        self.run_vol = f"cm_pg_run_{uuid.uuid4().hex[:10]}"
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, self.run_vol)
        r = subprocess.run(["docker", "run", "--rm", "--label", tl.LABEL, "--label", tl.RUN_LABEL, "--entrypoint", "cp", "-v", f"{vol}:/from:ro", "-v", f"{self.run_vol}:/to",
                            self.IMAGE, "-a", "/from/.", "/to/"], capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError("clone failed: " + r.stderr.strip()[:300])
        self._start(self.run_vol, None, self._flags()).close()
        self.cx = self._connect()

    def version(self):
        return ("postgresql " + self.cx.execute("SHOW server_version").fetchone()[0] + " with pgvector " + self.cx.execute("SELECT extversion FROM pg_extension WHERE extname = 'vector'").fetchone()[0]
                + " image " + self.IMAGE.split("@")[-1][:19])

    def settings(self):
        self.cx.execute("SELECT '[1]'::vector")      # the extension's settings exist once its library is loaded in the session
        return {**super().settings(), "hnsw.iterative_scan": self.cx.execute("SHOW hnsw.iterative_scan").fetchone()[0], "hnsw.ef_search": self.cx.execute("SHOW hnsw.ef_search").fetchone()[0]}

    def expected_settings(self):
        return {**super().expected_settings(), "hnsw.iterative_scan": "strict_order", "hnsw.ef_search": "40"}

    def many(self, sql, rows):
        with self.cx.cursor() as cur:
            cur.executemany(sql, rows)


# ---------------------------------------------------------------- the roster's other engines

class StubEngine(tl.Engine):
    """An engine of the design's roster whose class is not written yet. Every cell ends `not run` with this reason (a result, not a missing row)."""
    STUB = True
    reason = "the engine class is a stub: not implemented in this harness"
    FORMS, CANNOT, MODELS = {}, {}, {}
    DESIGN_ROW = None
    KIND = {**READ_KIND, **TXN_KIND}

    def load(self, data_dir, store):
        raise NotImplementedError(self.reason)

    open = load


def _stub(name, klass, design_row):
    return type("Stub_" + name, (StubEngine,), {"name": name, "klass": klass, "DESIGN_ROW": design_row})


ENGINES = {c.name: c for c in (CmSQLite, CmDuckDB, CmPostgres)}
STUBS = {n: _stub(n, k, None) for n, k in (
    ("arangodb", "served"), ("surrealdb_embedded", "in-process"), ("surrealdb_server", "served"), ("mongodb", "served"), ("neo4j", "served"),
    ("memgraph", "served"), ("arcadedb_embedded", "in-process"), ("arcadedb_server", "served"), ("ladybugdb", "in-process"),
    ("composed_qdrant_neo4j_sqlite", "composed"), ("composed_sqlite_lance_ladybug", "composed"))}
