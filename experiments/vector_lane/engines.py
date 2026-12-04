"""One loader, index build and search per engine (PREREG-vector-lane.md sections 3 and 4).

An engine builds its index with its documented defaults. The only parameter the harness sets beyond what the engine requires
(dimensions, metric) is resource fitting, the same rule for every engine (memory settings from the cell's cap, threads from the slot).
The one tuning knob family is the search breadth: `breadth_kind` names the engine's own parameter, or is None for an exact scan.
"""
import os
import subprocess
import sys
import time
import uuid

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PG_IMAGE = "pgvector/pgvector@sha256:4bdc16048580b56345bca441bffe8d9b45dd2f5d76963808c853df1661df6e00"  # 0.8.7-pg18
DUCKDB_VERSION = "2.0.1"
CHUNK = 10_000


class NotInstalled(Exception):
    pass


class CannotExpress(Exception):
    pass


class Config:
    def __init__(self, dim, metric, n_cpus, mem_gib=24, cpuset=None, workdir="/tmp/vector_lane", heap="16g", run_id=None):
        self.dim, self.metric, self.n_cpus, self.mem_gib = dim, metric, n_cpus, mem_gib
        self.cpuset, self.workdir, self.heap = cpuset, workdir, heap
        self.run_id = run_id or uuid.uuid4().hex[:8]


class Engine:
    arm = "?"
    metrics = frozenset()
    breadth_kind = None
    breadth_note = ""
    engine_backend = None
    container_image = None

    def __init__(self, cfg):
        self.cfg = cfg
        self.version = "unknown"
        self.ingest_s = None
        self.index_s = None
        self.extra = {}

    @classmethod
    def check_metric(cls, metric):
        if metric not in cls.metrics:
            raise CannotExpress(f"{cls.arm} offers no {metric} distance in its documented interface")

    def open(self):
        raise NotImplementedError

    def load(self, base):
        raise NotImplementedError

    def build_index(self):
        raise NotImplementedError

    def set_breadth(self, value):
        pass

    def search(self, q, k):
        raise NotImplementedError

    def close(self):
        pass

    def row_fields(self):
        return {"engine_version": self.version, "engine_backend": self.engine_backend,
                "container_image": self.container_image, **self.extra}


def chunks(base, size=CHUNK):
    for s in range(0, len(base), size):
        yield s, np.asarray(base[s:s + size], dtype=np.float32)


class ArcadeDB(Engine):
    """ArcadeDB embedded, JVector index through `CREATE INDEX ... LSM_VECTOR`, index defaults (no maxConnections or beamWidth set)."""
    metrics = frozenset({"ip", "l2", "cosine"})
    breadth_kind = "efSearch"
    SIMILARITY = {"ip": "DOT_PRODUCT", "l2": "EUCLIDEAN", "cosine": "COSINE"}
    want_backend = None

    def open(self):
        sys.path.insert(0, os.path.dirname(HERE))
        import _arcadedb_import
        self._imp = _arcadedb_import
        self._a = _arcadedb_import.load()
        have = _arcadedb_import.backend()
        if self.want_backend and have != self.want_backend:
            raise NotInstalled(f"{self.arm} needs the {self.want_backend} build, this environment loaded {have}")
        self.engine_backend = have
        self.version = _arcadedb_import.dist_version()
        path = os.path.join(self.cfg.workdir, f"arcade-{self.cfg.run_id}")
        os.makedirs(self.cfg.workdir, exist_ok=True)
        self.path = path
        self.db = self._a.create_database(path, jvm_kwargs={"heap_size": self.cfg.heap})

    def load(self, base):
        db = self.db
        db.command("sql", "CREATE VERTEX TYPE Article")
        db.command("sql", "CREATE PROPERTY Article.vid INTEGER")
        db.command("sql", "CREATE PROPERTY Article.embedding ARRAY_OF_FLOATS")
        conv = getattr(self._a, "to_java_float_array", None)
        t0 = time.perf_counter()
        with db.graph_batch(batch_size=CHUNK, commit_every=CHUNK, use_wal=True) as gb:
            for s, block in chunks(base):
                gb.create_vertices("Article", [{"vid": s + j, "embedding": conv(block[j]) if conv else block[j].tolist()}
                                               for j in range(len(block))])
        self.ingest_s = time.perf_counter() - t0

    def build_index(self):
        t0 = time.perf_counter()
        self.db.command("sql", f'CREATE INDEX ON Article (embedding) LSM_VECTOR METADATA {{ "dimensions": {self.cfg.dim}, '
                               f'"similarity": "{self.SIMILARITY[self.cfg.metric]}" }}')
        self.index_s = time.perf_counter() - t0

    def set_breadth(self, value):
        self.ef = int(value)

    def search(self, q, k):
        conv = getattr(self._a, "to_java_float_array", None)
        rows = self.db.query("sql", "SELECT vid FROM (SELECT expand(vectorNeighbors(?, ?, ?, ?))) ORDER BY distance",
                             "Article[embedding]", conv(q) if conv else q.tolist(), k, self.ef).to_list()
        return [int(r["vid"]) for r in rows]

    def row_fields(self):
        out = super().row_fields()
        if self.engine_backend == "jvm":
            sys.path.insert(0, os.path.dirname(HERE))
            import bench_common
            out.update(bench_common.jvm_fields())
        out["heap"] = self.cfg.heap
        return out

    def close(self):
        self.db.close()


class ArcadeNative(ArcadeDB):
    arm = "arcadedb_native"
    want_backend = "native"


class ArcadeJvm(ArcadeDB):
    arm = "arcadedb_jvm"
    want_backend = "jvm"


class DuckVSS(Engine):
    arm = "duckdb_vss"
    metrics = frozenset({"ip", "l2", "cosine"})
    breadth_kind = "hnsw_ef_search"
    OPS = {"ip": ("ip", "array_negative_inner_product"), "l2": ("l2sq", "array_distance"),
           "cosine": ("cosine", "array_cosine_distance")}

    def open(self):
        import duckdb
        if duckdb.__version__ != DUCKDB_VERSION:
            raise NotInstalled(f"duckdb {duckdb.__version__} loaded, {DUCKDB_VERSION} is pinned")
        self.version = f"duckdb {duckdb.__version__} + vss"
        os.makedirs(self.cfg.workdir, exist_ok=True)
        self.cx = duckdb.connect(os.path.join(self.cfg.workdir, f"duck-{self.cfg.run_id}.db"))
        self.cx.execute(f"SET threads={self.cfg.n_cpus}")
        self.cx.execute(f"SET memory_limit='{int(self.cfg.mem_gib * 0.8)}GB'")
        self.cx.execute("INSTALL vss; LOAD vss;")
        self.cx.execute("SET hnsw_enable_experimental_persistence=true;")

    def load(self, base):
        import pyarrow as pa
        d = self.cfg.dim
        self.cx.execute(f"CREATE TABLE t (id BIGINT, vec FLOAT[{d}])")
        t0 = time.perf_counter()
        for s, block in chunks(base):
            flat = pa.array(block.reshape(-1), type=pa.float32())
            src = pa.table({"id": pa.array(range(s, s + len(block)), type=pa.int64()),
                            "vec": pa.FixedSizeListArray.from_arrays(flat, d)})
            self.cx.register("src", src)
            self.cx.execute(f"INSERT INTO t SELECT id, vec::FLOAT[{d}] FROM src")
            self.cx.unregister("src")
        self.ingest_s = time.perf_counter() - t0

    def build_index(self):
        t0 = time.perf_counter()
        self.cx.execute(f"CREATE INDEX hn ON t USING HNSW (vec) WITH (metric = '{self.OPS[self.cfg.metric][0]}')")
        self.index_s = time.perf_counter() - t0

    def set_breadth(self, value):
        self.cx.execute(f"SET hnsw_ef_search = {int(value)}")

    def search(self, q, k):
        fn = self.OPS[self.cfg.metric][1]
        rows = self.cx.execute(f"SELECT id FROM t ORDER BY {fn}(vec, ?::FLOAT[{self.cfg.dim}]) LIMIT {int(k)}", [q.tolist()]).fetchall()
        return [int(r[0]) for r in rows]

    def close(self):
        self.cx.close()


class SqliteVec(Engine):
    """SQLite with sqlite-vec (`vec0`): an exact scan, so no breadth. It offers L2 and cosine only."""
    arm = "sqlite_vec"
    metrics = frozenset({"l2", "cosine"})
    breadth_kind = None
    breadth_note = "exact scan: there is no search breadth and recall is read as measured"

    def open(self):
        import sqlite3
        import sqlite_vec
        from importlib.metadata import version
        self.version = f"sqlite-vec {version('sqlite-vec')} on SQLite {sqlite3.sqlite_version}"
        os.makedirs(self.cfg.workdir, exist_ok=True)
        self.cx = sqlite3.connect(os.path.join(self.cfg.workdir, f"sqlitevec-{self.cfg.run_id}.db"))
        self.cx.enable_load_extension(True)
        sqlite_vec.load(self.cx)
        self.cx.enable_load_extension(False)

    def load(self, base):
        opt = " distance_metric=cosine" if self.cfg.metric == "cosine" else ""
        self.cx.execute(f"CREATE VIRTUAL TABLE v USING vec0(embedding float[{self.cfg.dim}]{opt})")
        t0 = time.perf_counter()
        for s, block in chunks(base):
            self.cx.executemany("INSERT INTO v (rowid, embedding) VALUES (?, ?)",
                                [(s + j, block[j].tobytes()) for j in range(len(block))])
            self.cx.commit()
        self.ingest_s = time.perf_counter() - t0

    def build_index(self):
        self.index_s = 0.0   # vec0 has no separate index build

    def search(self, q, k):
        rows = self.cx.execute("SELECT rowid FROM v WHERE embedding MATCH ? AND k = ? ORDER BY distance", (q.tobytes(), k)).fetchall()
        return [int(r[0]) for r in rows]

    def close(self):
        self.cx.close()


class PgVector(Engine):
    """PostgreSQL 18 with pgvector 0.8.7 in a container pinned by digest; HNSW at the extension's defaults."""
    arm = "pgvector"
    metrics = frozenset({"ip", "l2", "cosine"})
    breadth_kind = "hnsw.ef_search"
    container_image = PG_IMAGE
    OPS = {"ip": ("vector_ip_ops", "<#>"), "l2": ("vector_l2_ops", "<->"), "cosine": ("vector_cosine_ops", "<=>")}

    def docker_args(self):
        gib = self.cfg.mem_gib
        # /dev/shm of a container is 64 MB by default, and the parallel HNSW build of pgvector asks the server for a shared memory segment of
        # maintenance_work_mem (12 GiB at the 24 GiB cap): "DiskFull: could not resize shared memory segment". The segment lives in the container's
        # memory cap, so /dev/shm gets maintenance_work_mem plus 1 GiB. Resource fitting of the documented memory setting, not a tuning knob.
        a = ["docker", "run", "-d", "--rm", "--name", f"vector_lane-{self.cfg.run_id}", "--memory", f"{gib}g", "--shm-size", f"{gib // 2 + 1}g",
             "-e", "POSTGRES_PASSWORD=vector_lane", "-p", "127.0.0.1::5432"]
        if self.cfg.cpuset:
            a += ["--cpuset-cpus", self.cfg.cpuset]
        if os.environ.get("HUMEMOPS_JOB"):           # the host's job runner finds a job's containers by this label
            a += ["--label", f"humemops.job={os.environ['HUMEMOPS_JOB']}"]
        a += [PG_IMAGE, "postgres", "-c", f"shared_buffers={gib // 4}GB", "-c", f"maintenance_work_mem={gib // 2}GB",
              "-c", f"effective_cache_size={gib * 3 // 4}GB", "-c", f"max_parallel_maintenance_workers={max(self.cfg.n_cpus - 1, 0)}",
              "-c", f"max_parallel_workers={self.cfg.n_cpus}", "-c", "max_wal_size=8GB"]
        return a

    def open(self):
        import psycopg
        self.name = f"vector_lane-{self.cfg.run_id}"
        subprocess.run(self.docker_args(), check=True, capture_output=True, text=True)
        port = subprocess.run(["docker", "port", self.name, "5432/tcp"], check=True, capture_output=True, text=True).stdout.split(":")[-1].strip()
        end = time.time() + 120
        while True:
            try:
                self.cx = psycopg.connect(f"host=127.0.0.1 port={port} dbname=postgres user=postgres password=vector_lane", autocommit=True)
                break
            except psycopg.OperationalError:
                if time.time() > end:
                    raise
                time.sleep(1.0)
        from pgvector.psycopg import register_vector
        with self.cx.cursor() as c:
            c.execute("CREATE EXTENSION IF NOT EXISTS vector")
            c.execute("SELECT extversion FROM pg_extension WHERE extname = 'vector'")
            ev = c.fetchone()[0]
            c.execute("SHOW server_version")
            pv = c.fetchone()[0]
        register_vector(self.cx)
        self.version = f"pgvector {ev} on PostgreSQL {pv}"
        self.extra["image_id"] = subprocess.run(["docker", "inspect", "--format", "{{.Image}}", self.name], capture_output=True, text=True).stdout.strip()

    def load(self, base):
        with self.cx.cursor() as c:
            c.execute(f"CREATE TABLE t (id integer PRIMARY KEY, embedding vector({self.cfg.dim}))")
            t0 = time.perf_counter()
            with c.copy("COPY t (id, embedding) FROM STDIN WITH (FORMAT BINARY)") as cp:
                cp.set_types(["int4", "vector"])
                for s, block in chunks(base):
                    for j in range(len(block)):
                        cp.write_row((s + j, block[j]))
            self.ingest_s = time.perf_counter() - t0

    def build_index(self):
        ops = self.OPS[self.cfg.metric][0]
        t0 = time.perf_counter()
        with self.cx.cursor() as c:
            c.execute(f"CREATE INDEX ON t USING hnsw (embedding {ops})")
        self.index_s = time.perf_counter() - t0

    def set_breadth(self, value):
        with self.cx.cursor() as c:
            c.execute(f"SET hnsw.ef_search = {int(value)}")

    def search(self, q, k):
        op = self.OPS[self.cfg.metric][1]
        with self.cx.cursor() as c:
            c.execute(f"SELECT id FROM t ORDER BY embedding {op} %s LIMIT %s", (q, k))
            return [int(r[0]) for r in c.fetchall()]

    def close(self):
        try:
            self.cx.close()
        finally:
            subprocess.run(["docker", "stop", "-t", "5", self.name], capture_output=True)


class Tiervec(Engine):
    """Extension point. tiervec reads the same data manifest (tiervec#321, #338); no installable release is read here.

    To add it: set `metrics` and `breadth_kind`, implement open, load, build_index, search and close, and add the class to ENGINES and to
    SCHEDULED. Nothing else in the harness changes.
    """
    arm = "tiervec"
    metrics = frozenset()

    def open(self):
        raise NotInstalled("tiervec has no installable release in this harness yet (extension point)")


ENGINES = {c.arm: c for c in (ArcadeNative, ArcadeJvm, DuckVSS, SqliteVec, PgVector, Tiervec)}
SCHEDULED = ("arcadedb_native", "arcadedb_jvm", "duckdb_vss", "sqlite_vec", "pgvector")


def support_table():
    return {a: set(ENGINES[a].metrics) for a in SCHEDULED}
