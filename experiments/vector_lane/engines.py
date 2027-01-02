"""One loader, index build and search per engine (PREREG-vector-lane.md sections 3 and 4).

An engine builds its index with its documented defaults. The only parameter the harness sets beyond what the engine requires
(dimensions, metric) is resource fitting, the same rule for every engine (memory settings from the cell's cap, threads from the slot).
The one tuning knob family is the search breadth: `breadth_kind` names the engine's own parameter, or is None for an exact scan (`exact_scan`) and for an index that takes no breadth.

Durability (design 3.0 and 6.6, #354): every engine is opened in a class, `bounded` by default (no sync on the commit path, a background flush) or `strict` (a sync at
every commit, for the check cell of a write cell that this cut does not have yet). The setting of the class is set explicitly where the engine is started or opened,
READ BACK from the running engine in `durability_readback()`, compared with what the class asks (`verify_durability()`: a mismatch is an error row, never a silent
default), and stamped on the row by `row_fields()` with the loss window of 6.6 and the flag (`stricter` for DuckDB, which has no setting that loosens the commit). The load is the
engine's bulk path and takes no class of its own: it runs in the setting the engine was opened in.
"""

import copy
import math
import os
import sys
import time
import uuid

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
if os.path.dirname(HERE) not in sys.path:
    sys.path.insert(0, os.path.dirname(HERE))
import bench_common  # noqa: E402
from hostjob import cores_of, pg_hnsw_build  # noqa: E402
import arcadedb_build  # noqa: E402
import qdrant_index_facts  # noqa: E402  the algorithm and effort of the HNSW build, read back (v1.21.0)
import bounded_class as bc  # noqa: E402
import cell_budget  # noqa: E402
import memory_peak  # noqa: E402
import one_container  # noqa: E402
import vendor_memory  # noqa: E402
import pagecache  # noqa: E402  the drop of an engine's own files between the build and the queries (T6)
import time_limits  # noqa: E402
from . import limits  # noqa: E402
from .schedule import LARGE_RUN_CAP_S, RUN_CAP_S  # noqa: E402
from .index_settings import (  # noqa: E402
    ARCADE_METADATA,
    arcadedb_index_settings,
    BUILD_EFFORT,
    DEGREE,
    HUMEMDB_OPTIONS,
    M,
    PGVECTOR_WITH,
    QDRANT_HNSW,
    SURREAL_HNSW,
    humemdb_index_settings,
)

PG_IMAGE = "pgvector/pgvector@sha256:c71e395d8274c161cbf7007138594676f3821bcab233632d51183cc996e63c40"  # 1.0.0-pg19
ARANGO_IMAGE = "arangodb@sha256:93c1d1d36b7e6882f85b9b6fc4c48d2a724f25be4608d54497b481cfdaa56975"  # 3.12.15
QDRANT_IMAGE = "qdrant/qdrant@sha256:2cbc4543e574deb7df55e41eea0acfe577765ed5c3eebd850e9b6000466aeb23"  # v1.21.0
HUMEMDB_SERVER_IMAGE = "python@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016"  # `humemdb_server.IMAGE`: the Python base image
CHUNK = 10_000


class NotInstalled(Exception):
    pass


class CannotExpress(Exception):
    pass


class Config:
    def __init__(
        self,
        dim,
        metric,
        n_cpus,
        mem_gib=24,
        cpuset=None,
        workdir=bench_common.workdir_path("vector_lane"),
        heap=None,
        run_id=None,
        durability=bc.DEFAULT_CLASS,
        path=None,
        mem_limit_mb=None,
        large=False,
    ):
        self.large = large
        self.mem_limit_mb = mem_limit_mb  # the hard memory limit of a served engine's container when the queue gives one (never above the cap); the engine's memory settings follow mem_gib
        self.durability = bc.check_class(durability)
        self.path = path  # the file or directory of an in-process engine's store; None: a fresh name under `workdir` (a monolithic run)
        self.dim, self.metric, self.n_cpus, self.mem_gib = dim, metric, n_cpus, mem_gib
        self.cpuset, self.workdir = cpuset, workdir
        self.heap = heap or vendor_memory.jvm_heap(mem_gib)
        self.run_id = run_id or uuid.uuid4().hex[:8]

    def container_memory(self):
        """The memory limit of the one container of a served engine: the queue's limit for this run (the learned peak times 1.2 plus the margin, or the cap plus the margin
        in the calibration block) but never above the cell's cap; without one, the cap. The user systemd scope of the run does not contain dockerd's containers,
        so this is what makes the per-run limit real for them."""
        cap = int(self.mem_gib * 1024)
        return f"{min(self.mem_limit_mb, cap)}m" if self.mem_limit_mb else f"{self.mem_gib}g"


class Engine:
    arm = "?"
    metrics = frozenset()
    breadth_kind = None
    exact_scan = False  # True: every row is compared, so the arm times a fixed subset of the queries (an index that takes no breadth is not one)
    breadth_note = ""
    engine_backend = None
    container_image = None
    in_test_container = False  # True: the server runs in one container with its client (`ServedEngine`)
    CANNOT = {}  # metric -> the reason this engine's documented interface cannot express it, where the default sentence is not enough
    DESIGN_ROW = None  # the key of this engine's row in design 6.6 (`bounded_class.ROWS`); None: no row there
    COPY_KIND = None  # how a built store is copied for a measure run (store.py): "file", "directory", or None = it cannot be (the cell stays one claim)
    COPY_NOTE = "no copy of the built state is defined for this engine: its cells build and measure in one claim"

    def __init__(self, cfg):
        self.cfg = cfg
        self.durability = getattr(cfg, "durability", bc.DEFAULT_CLASS)
        self.version = "unknown"
        self.ingest_s = None
        self.index_s = None
        self.extra = {}

    @classmethod
    def check_metric(cls, metric):
        if metric not in cls.metrics:
            raise CannotExpress(
                cls.CANNOT.get(metric) or f"{cls.arm} offers no {metric} distance in its documented interface"
            )

    RESTARTABLE = True  # False: the arm has no stop, drop and start between its build and its queries (an arm the next pass does not schedule)

    def store_path(self):
        """The file or directory of an in-process engine's store (set by its `open`)."""
        return getattr(self, "path", None)

    def restart_cold(self):
        """T6 for an arm that builds and measures in one claim: close, drop the store's own files from the page cache, open the same store again. A store
        that does not come back with its rows is an error (never a warm run on a store the restart lost)."""
        path = self.store_path()
        if path is None:
            raise NotInstalled(f"{self.arm} has no store path to drop")
        before = self.row_count()
        memory_peak.stage("finish")  # the close: a checkpoint, a flush
        self.close()
        memory_peak.stage("check")
        self.built_disk_bytes = memory_peak.store_disk_bytes(path)  # the built store, closed cleanly (#901)
        pagecache.DROPS.evict("store", path)
        self.cfg.path = path
        try:
            self.open(existing=True)
        except Exception as e:  # noqa: BLE001
            raise RuntimeError(f"{self.arm} did not come back after the restart: {type(e).__name__}: {e}") from e
        if self.row_count() != before:
            raise RuntimeError(
                f"{self.arm}: the store holds {self.row_count()} vectors after the restart, {before} before"
            )

    def open(self, existing=False):
        """Start the engine on a new store (`existing` False: the data is loaded next) or on a built store that is already at `cfg.path` (`existing` True: nothing is loaded)."""
        raise NotImplementedError

    def built_state(self):
        """What the load and the build left on this object that a search needs and a copy of the store does not hold (JSON, into `store.json`)."""
        return {}

    def restore_state(self, state):
        """`built_state()` of the build, on the engine of a measure run, before it opens the copy."""

    def row_count(self):
        """The number of vectors the open store holds, read back from the engine (a measure run checks it against the build's record)."""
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

    # Several clients at the same time (#1065, `client_cells`). A "processes" arm is an engine object made again in each client process with the open one's
    # state and its own connection (`client_connect`); a "threads" arm is a copy of the open engine that shares its store (`client_thread_copy`).
    client_mode = "processes"

    def client_connect(self):
        raise NotInstalled(f"{self.arm} has no way to open a second client")

    def client_thread_copy(self):
        return copy.copy(self)  # its own search condition and settings, the same store

    def client_close(self):
        pass

    def durability_readback(self):
        """The setting of the class as the RUNNING engine reports it. Overridden by an engine that has a setting or a read-back command (design 6.6)."""
        raise NotImplementedError

    def expected_readback(self):
        """The keys of `durability_readback()` that the class pins, and their values."""
        return {}

    def verify_durability(self):
        got, want = self.durability_readback(), self.expected_readback()
        bad = {k: (got.get(k), v) for k, v in want.items() if str(got.get(k)) != str(v)}
        if bad:
            raise RuntimeError(
                f"{self.arm}: the setting read back from the running engine is not the class {self.durability}: {bad} (read back, asked)"
            )
        return got

    def durability_fields(self):
        """What the row says about its class: the setting asked (words of 6.6), the setting read back, the loss window of 6.6 and the flag."""
        try:
            back = self.durability_readback()
        except Exception as e:  # noqa: BLE001  not open, or an engine with no read-back: the row says so
            back = {"error": f"{type(e).__name__}: {e}"[:200]}
        out = bc.row_fields(self.DESIGN_ROW, self.durability, back) if self.DESIGN_ROW else bc.not_in_design(self.arm)
        out["durability_readback"] = back
        out["durability_class_engine"] = self.durability
        out["durability_flag"] = bc.flag_of(self.DESIGN_ROW)
        return out

    @staticmethod
    def facts(threads, segments, search, quantization, contains, **more):
        """What the page has to say about an index, from the arm and the settings of the run, never tuned (#881): the threads that build it, the number of segments (graphs, lists or
        tables), whether the search is exact or approximate, the quantization, and what `index_s` contains (so that an arm that indexes during its load is not compared on `index_s` alone)."""
        return {
            "index_build_threads": threads,
            "index_segments": segments,
            "index_search": search,
            "index_quantization": quantization,
            "index_s_contains": contains,
            **more,
        }

    def index_facts(self):
        return {}

    def row_fields(self):
        return {
            "engine_version": self.version,
            "engine_backend": self.engine_backend,
            "container_image": self.container_image,
            **self.durability_fields(),
            **self.index_facts(),
            **self.extra,
        }


def chunks(base, size=CHUNK):
    for s in range(0, len(base), size):
        yield s, np.asarray(base[s : s + size], dtype=np.float32)


class ArcadeDB(Engine):
    """ArcadeDB embedded, JVector index through `CREATE INDEX ... LSM_VECTOR`, `maxConnections` 32, `beamWidth` 100, no quantization (#1315)."""

    metrics = frozenset({"ip", "l2", "cosine"})
    breadth_kind = "efSearch"
    SIMILARITY = {"ip": "DOT_PRODUCT", "l2": "EUCLIDEAN", "cosine": "COSINE"}
    want_backend = None
    DESIGN_ROW = "arcadedb"
    TX_WAL_FLUSH = {
        bc.BOUNDED: 0,
        bc.STRICT: 1,
    }  # design 6.6: `txWalFlush=0` is bounded (no flush at commit), `1` is strict (a data-only sync at every commit)
    COPY_KIND = "directory"
    COPY_NOTE = "the database directory, copied whole after a clean close"
    client_mode = "threads"  # one JVM or native library, one open database

    def open(self, existing=False):
        sys.path.insert(0, os.path.dirname(HERE))
        import _arcadedb_import

        self._imp = _arcadedb_import
        self._a = _arcadedb_import.load()
        have = _arcadedb_import.backend()
        if self.want_backend and have != self.want_backend:
            raise NotInstalled(f"{self.arm} needs the {self.want_backend} build, this environment loaded {have}")
        self.engine_backend = have
        self.version = _arcadedb_import.dist_version()
        path = self.cfg.path or os.path.join(self.cfg.workdir, f"arcade-{self.cfg.run_id}")
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        self.path = path
        # txWalFlush is a system property read when the engine starts: set explicitly as a JVM argument (the native build turns the same argument into an isolate
        # argument of ARCADEDB_NATIVE_ISOLATE_ARGS, `_arcadedb_import`), never left at the engine's default, and read back below after the database exists
        opener = self._a.open_database if existing else self._a.create_database
        self.db = opener(
            path,
            jvm_kwargs={
                "heap_size": self.cfg.heap,
                "jvm_args": f"-Darcadedb.txWalFlush={self.TX_WAL_FLUSH[self.durability]}",
            },
        )
        self.verify_durability()

    def row_count(self):
        return int(self.db.query("sql", "SELECT count(*) AS n FROM Article").first().to_dict()["n"])

    def durability_readback(self):
        import bench_common

        v = bench_common.engine_database_settings(self.db).get("arcadedb.txWalFlush")
        return {
            "txWalFlush": None if v is None else int(v),
            "via": "SELECT settings FROM schema:database, read after the database was created with the flag set at process start",
        }

    def expected_readback(self):
        return {"txWalFlush": self.TX_WAL_FLUSH[self.durability]}

    def load(self, base):
        db = self.db
        db.command("sql", "CREATE VERTEX TYPE Article")
        db.command("sql", "CREATE PROPERTY Article.vid INTEGER")
        db.command("sql", "CREATE PROPERTY Article.embedding ARRAY_OF_FLOATS")
        conv = getattr(self._a, "to_java_float_array", None)
        t0 = time.perf_counter()
        with db.graph_batch(batch_size=CHUNK, commit_every=CHUNK, use_wal=True) as gb:
            for s, block in chunks(base):
                gb.create_vertices(
                    "Article",
                    [
                        {"vid": s + j, "embedding": conv(block[j]) if conv else block[j].tolist()}
                        for j in range(len(block))
                    ],
                )
        self.ingest_s = time.perf_counter() - t0

    def build_index(self):
        t0 = time.perf_counter()
        self.db.command(
            "sql",
            f'CREATE INDEX ON Article (embedding) LSM_VECTOR METADATA {{ "dimensions": {self.cfg.dim}, "similarity": "{self.SIMILARITY[self.cfg.metric]}", {ARCADE_METADATA} }}',
        )
        self.index_s = time.perf_counter() - t0
        rows = self.db.query("sql", "SELECT FROM schema:indexes").to_list()
        self.extra["arcadedb_index_settings"] = arcadedb_index_settings(rows, "Article[embedding]")

    def index_facts(self):
        return self.facts(
            f"{max(1, self.cfg.n_cpus - 1)} (the build pool is the cores of the cell minus one)",
            "1 (one graph)",
            f"approximate (a graph index, maxConnections {DEGREE}, beamWidth {BUILD_EFFORT})",
            "none",
            "the `CREATE INDEX ... LSM_VECTOR` build after the load; the load is `ingest_s`",
            build_vector_distance="SIMD (the wheel's libjvector library)"
            if self.engine_backend == "native"
            else "the JIT's SIMD",
        )

    def set_breadth(self, value):
        self.ef = int(value)

    def search(self, q, k):
        conv = getattr(self._a, "to_java_float_array", None)
        rows = self.db.query(
            "sql",
            "SELECT vid FROM (SELECT expand(vectorNeighbors(?, ?, ?, ?))) ORDER BY distance",
            "Article[embedding]",
            conv(q) if conv else q.tolist(),
            k,
            self.ef,
        ).to_list()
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


class SqliteBase(Engine):
    """What SQLite-file arms share: the durability class as `journal_mode` and `synchronous`, the row count of the table `v`, and a close that checkpoints the WAL
    and refuses a store whose file alone is not complete. `sqlite_vec` (vec0) is no longer an arm of the next pass (#788, #803); `SqliteVec1` and `HumemDB` build on this."""

    arm = "?"
    metrics = frozenset({"l2", "cosine"})
    breadth_kind = None
    breadth_note = "exact scan: there is no search breadth and recall is read as measured"
    DESIGN_ROW = "sqlite"
    SYNCHRONOUS = {
        bc.BOUNDED: "NORMAL",
        bc.STRICT: "FULL",
    }  # design 6.6: WAL with `synchronous=NORMAL` is bounded, `synchronous=FULL` is strict
    NAMES = {0: "OFF", 1: "NORMAL", 2: "FULL", 3: "EXTRA"}
    COPY_KIND = "file"
    COPY_NOTE = "the database file, copied after a clean close (the WAL is checkpointed and removed)"

    def durability_readback(self):
        return {
            "journal_mode": self.cx.execute("PRAGMA journal_mode").fetchone()[0].upper(),
            "synchronous": self.NAMES[self.cx.execute("PRAGMA synchronous").fetchone()[0]],
        }

    def expected_readback(self):
        return {"journal_mode": "WAL", "synchronous": self.SYNCHRONOUS[self.durability]}

    def row_count(self):
        return int(self.cx.execute("SELECT count(*) FROM v").fetchone()[0])

    def client_connect(self):
        self.open(existing=True)

    def client_close(self):
        self.cx.close()  # never the checkpoint of `close`, which needs the file alone

    def index_facts(self):
        return self.facts(
            "1",
            "1 (one flat table)",
            "exact scan",
            "none",
            "filling the `vec1` table from the table of vectors, then its `rebuild` of the flat index; the load into the table is `ingest_s`",
        )

    def close(self):
        """Checkpoint the WAL into the database file and refuse to go on unless it all landed: a clean `close()` can return when the final checkpoint failed, and a
        store copied as the database file alone would then miss rows. The checkpoint runs after the last timed query, so no measured quantity includes it."""
        try:
            busy, log, done = self.cx.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
        finally:
            self.cx.close()  # closed even when the checkpoint raises; its exception still refuses the store
        wal = f"{self.path}-wal"
        if busy != 0 or log != done or (os.path.exists(wal) and os.path.getsize(wal) > 0):
            raise RuntimeError(
                f"{self.arm}: the WAL checkpoint of {self.path} did not complete (busy={busy}, log frames={log}, checkpointed={done}, "
                f"-wal bytes={os.path.getsize(wal) if os.path.exists(wal) else 0}): the database file alone is not the store"
            )


class SqliteVec1(SqliteBase):
    """SQLite with its own `vec1` extension, flat index: an exact scan, so no breadth. It offers L2 and cosine only (dot product is on the extension's list of future work).

    `vec1` is compiled from the pinned SQLite source release and loaded into `apsw`, pinned to the SQLite library of the same release (vec1_ext.py). The index is the
    documented `flat` mode (`rebuild` with `{index:"flat", distance:...}`, the one command that also sets the metric); the approximate IVF mode is not registered
    (PREREG section 15): its documented training defaults are no buckets and no codes, and a useful model needs parameters that the extension has no default for.
    """

    arm = "sqlite_vec1"
    CANNOT = {
        "ip": "vec1 offers L2 and cosine distance only; dot product is on the list of future work in its documentation"
    }
    exact_scan = True
    DISTANCE = {"l2": "l2", "cosine": "cos"}  # the `distance` of the rebuild command

    def open(self, existing=False):
        import apsw
        from . import vec1_ext

        if apsw.sqlite_lib_version() != vec1_ext.SQLITE_VERSION:
            raise RuntimeError(
                f"vec1 is pinned to SQLite {vec1_ext.SQLITE_VERSION} and apsw runs {apsw.sqlite_lib_version()}: vec1 must run in the library of its own release"
            )
        os.makedirs(self.cfg.workdir, exist_ok=True)
        so = vec1_ext.ensure(self.cfg.workdir)
        self.path = self.cfg.path or os.path.join(self.cfg.workdir, f"sqlitevec1-{self.cfg.run_id}.db")
        os.makedirs(os.path.dirname(os.path.abspath(self.path)), exist_ok=True)
        self.cx = apsw.Connection(self.path)
        self.cx.set_busy_timeout(time_limits.QUERY_LIMIT_S * 1000)
        self.cx.enable_load_extension(True)
        self.cx.load_extension(so)
        self.cx.enable_load_extension(False)
        info = self.cx.execute("SELECT vec1_info()").fetchone()[0]
        self.version = (
            f"vec1 {info} (ext/vec1/vec1.c of SQLite source release {vec1_ext.RELEASE}, SHA-256 {vec1_ext.VEC1_SHA256[:12]}, "
            f"cc {' '.join(vec1_ext.flags())}) on SQLite {apsw.sqlite_lib_version()} (apsw {apsw.apswversion()})"
        )
        self.cx.execute("PRAGMA journal_mode=WAL")
        self.cx.execute(f"PRAGMA synchronous={self.SYNCHRONOUS[self.durability]}")  # the class, set explicitly
        self.verify_durability()

    def load(self, base):
        # the same things as HumemDB stores (#881): a plain table of packed float32 BLOBs, and after it the `vec1` index table made from it; the load and the size of the two arms
        # are then the same work, and the difference between them is HumemDB's own overhead, not a different layout
        self.cx.execute("CREATE TABLE vec (id INTEGER PRIMARY KEY, embedding BLOB)")
        t0 = time.perf_counter()
        for s, block in chunks(base):
            with self.cx:  # one transaction per chunk
                self.cx.executemany(
                    "INSERT INTO vec (id, embedding) VALUES (?, ?)",
                    [(s + j, block[j].tobytes()) for j in range(len(block))],
                )
        self.ingest_s = time.perf_counter() - t0

    def build_index(self):
        t0 = time.perf_counter()
        self.cx.execute(
            "CREATE VIRTUAL TABLE v USING vec1(vector)"
        )  # the default mode, one vector per row, filled from the table above
        with self.cx:
            self.cx.execute("INSERT INTO v (rowid, vector) SELECT id, embedding FROM vec")
        arg = '{index: "flat", distance: "%s"}' % self.DISTANCE[self.cfg.metric]
        self.cx.execute("INSERT INTO v(cmd, arg) VALUES('rebuild', ?)", (arg,))
        self.index_s = time.perf_counter() - t0

    def search(self, q, k):
        rows = self.cx.execute(
            "SELECT rowid FROM v(?, ?)", (q.tobytes(), int(k))
        ).fetchall()  # an integer second argument is K
        return [int(r[0]) for r in rows]


class HumemDB(SqliteBase):
    """HumemDB's own vector index (DiskANN, a graph in SQLite tables of the same file), through the public Python API of the published release, default settings plus the class (humemai/mmdbbench#788).

    The documented path (HumemDB docs, "Keyword and vector search"): a table with a BLOB column of packed float32 (`id INTEGER PRIMARY KEY, embedding BLOB`), `CREATE VECTOR INDEX ... IF NOT EXISTS FOR (d:vec)
    ON d.embedding OPTIONS {indexConfig: {...}}` in Cypher, and `CALL db.index.vector.queryNodes(name, k, $vector)` for the search. The index takes cosine and euclidean (L2) only.
    It is built with `vector.quantization.bits` 32 (no codes), `vector.max_degree` 32 and `vector.build_list_size` 100 (#1315). Search effort is `search_list_size`, a setting of the handle, so each
    step of the sweep closes the handle and opens it again with that value.
    The class is `humemdb.connect(path, durability="relaxed")` (WAL, `synchronous=NORMAL`) for `bounded` and `"strict"` (`synchronous=FULL`) for the check cell, set explicitly and read back with `PRAGMA`.
    """

    arm = "humemdb"
    metrics = frozenset({"l2", "cosine"})
    breadth_kind = "search_list_size"
    breadth_note = ""
    ef = None  # the search list of the handle; None until the sweep sets one
    CANNOT = {
        "ip": "HumemDB's vector index takes cosine and euclidean only (`vector.similarity_function` is 'cosine' or 'euclidean'); the inner product is an exact scan of `vector_distance(..., 'ip')` that no index ranks by "
        "(https://github.com/humemai/humemdb/blob/main/docs/cypher.md, vector index and `vector_distance`)"
    }
    DESIGN_ROW = "humemdb"
    ARG = {bc.BOUNDED: "relaxed", bc.STRICT: "strict"}  # the `durability` argument of `humemdb.connect`
    FUNCTION = {"l2": "euclidean", "cosine": "cosine"}  # `vector.similarity_function`
    INDEX = "vec_embedding"
    SEARCH = f"CALL db.index.vector.queryNodes('{INDEX}', $k, $q) YIELD node, score RETURN node.id AS id"  # the procedure returns the nearest first

    def open(self, existing=False):
        import humemdb

        self.humemdb = humemdb
        self.version = f"humemdb {humemdb.__version__} (bundled SQLite, its own vector index)"
        os.makedirs(self.cfg.workdir, exist_ok=True)
        self.path = self.cfg.path or os.path.join(self.cfg.workdir, f"humemdb-{self.cfg.run_id}.db")
        os.makedirs(os.path.dirname(os.path.abspath(self.path)), exist_ok=True)
        self.cx = time_limits.humemdb_lock_wait(
            humemdb.connect(self.path, durability=self.ARG[self.durability], search_list_size=self.ef)
        )  # the class and the search list, set explicitly
        self.verify_durability()

    def row_count(self):
        return int(self.cx.execute("SELECT count(*) FROM vec").fetchall()[0][0])

    def index_facts(self):
        return self.facts(
            "up to 8 (the engine's own choice)",
            "1 (one graph)",
            f"approximate (a DiskANN graph, max_degree {DEGREE}, build_list_size {BUILD_EFFORT})",
            "none (32-bit vectors in the graph)",
            "`CREATE VECTOR INDEX` after the load; the load is `ingest_s`",
        )

    def load(self, base):
        self.cx.execute("CREATE TABLE vec (id INTEGER PRIMARY KEY, embedding BLOB)")
        t0 = time.perf_counter()
        for s, block in chunks(base):
            self.cx.executemany(  # one transaction per call
                "INSERT INTO vec (id, embedding) VALUES (?, ?)",
                [(s + j, block[j].tobytes()) for j in range(len(block))],
            )
        self.ingest_s = time.perf_counter() - t0

    def build_index(self):
        t0 = time.perf_counter()
        self.cx.cypher(
            f"CREATE VECTOR INDEX {self.INDEX} IF NOT EXISTS FOR (d:vec) ON d.embedding "
            f"OPTIONS {{indexConfig: {{`vector.dimensions`: {int(self.cfg.dim)}, `vector.similarity_function`: '{self.FUNCTION[self.cfg.metric]}', {HUMEMDB_OPTIONS}}}}}"
        )
        self.index_s = time.perf_counter() - t0
        self.extra["humemdb_index_settings"] = humemdb_index_settings(self.cx, self.INDEX)

    def set_breadth(self, value):
        if (
            value != self.ef
        ):  # the setting belongs to the handle, and a second handle with another value is refused while one is open
            self.ef = int(value)
            self.cx.close()
            self.open(existing=True)

    def search(self, q, k):
        rows = self.cx.cypher(self.SEARCH, k=int(k), q=np.ascontiguousarray(q, dtype=np.float32)).data()
        return [int(r["id"]) for r in rows]

    def close(self):
        """As the SQLite arms: checkpoint the WAL into the database file and refuse to go on unless it all landed (the store is copied as the database file alone)."""
        try:
            busy, log, done = self.cx.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchall()[0]
        finally:
            self.cx.close()
        wal = f"{self.path}-wal"
        if busy != 0 or log != done or (os.path.exists(wal) and os.path.getsize(wal) > 0):
            raise RuntimeError(
                f"{self.arm}: the WAL checkpoint of {self.path} did not complete (busy={busy}, log frames={log}, checkpointed={done}, "
                f"-wal bytes={os.path.getsize(wal) if os.path.exists(wal) else 0}): the database file alone is not the store"
            )


class SurrealDB(Engine):
    """SurrealDB embedded (the Python SDK `surrealdb[embedded]==3.0.0`, core 4.0.0, on a SurrealKV store on disk): one table, a record per vector, and its documented vector index, `HNSW` (humemai/mmdbbench#788).

    `DEFINE INDEX ix ON items FIELDS embedding HNSW DIMENSION <dim> DIST COSINE | EUCLIDEAN`, `TYPE F32 EFC 100 M 16` (#1315; the definition is read back
    onto the row), and the search is the KNN operator `embedding <|k, ef|> $q` (https://surrealdb.com/docs/surrealql/statements/define/indexes#hnsw, https://surrealdb.com/docs/surrealql/operators#knn).
    The search breadth is `ef`. The vector is a plain `array<float>` field, not a built-in vector type. The index is defined before the load, the order the engine builds in (BUGS F41 and F134: a post-load `DEFINE INDEX`
    failed on this store at scale, and the index fills in the background), and the build waits inside its timer until a probe query answers at steady latency (`surreal_common.await_hnsw_settled`), so no timed query meets an index that has not caught up.
    The class is the `sync` option of the store path (`sync=1s` at `bounded`, `sync=every` at `strict`, design 6.6), read back from the path the store was opened with: the engine has no SurrealQL read-back of it.
    DIST has no inner product in the documented list (`EUCLIDEAN`, `COSINE`, `MANHATTAN`, `MINKOWSKI`, `CHEBYSHEV`, `HAMMING`, `JACCARD`, `PEARSON`; `DOT` and `INNERPRODUCT` are parse errors on the pinned core), so `ip` is `cannot express`.
    """

    arm = "surrealdb"
    metrics = frozenset({"l2", "cosine"})
    breadth_kind = "ef"
    breadth_note = "`ef` of the KNN operator `<|k, ef|>` (raised to k when lower: the operator needs ef at least k)"
    CANNOT = {
        "ip": "the HNSW index of SurrealDB has no inner-product distance: DIST is one of EUCLIDEAN, COSINE, MANHATTAN, MINKOWSKI, CHEBYSHEV, HAMMING "
        "(https://surrealdb.com/docs/surrealql/statements/define/indexes#hnsw)"
    }
    DESIGN_ROW = "surrealdb_embedded"
    COPY_KIND = "directory"
    COPY_NOTE = "the SurrealKV directory, copied after a clean close"
    DIST = {"l2": "EUCLIDEAN", "cosine": "COSINE"}
    client_mode = "threads"  # the clients share the one embedded connection, as in the other lanes
    TABLE = "items"
    BATCH = 1000
    SYNC = {bc.BOUNDED: "1s", bc.STRICT: "every"}  # design 6.6: `sync=1s` is bounded, `sync=every` is strict

    def expected_readback(self):
        return {"sync": self.SYNC[self.durability]}

    def durability_readback(self):
        import surreal_common

        return {
            "sync": surreal_common.sync_of(self._url),
            "via": "the `sync` option of the store path the engine was opened with",
        }

    def q(self, sql, vars=None):
        r = self.db.query(sql, vars) if vars is not None else self.db.query(sql)
        return r.execute()[-1]

    def open(self, existing=False):
        import surreal_common
        from surrealdb import Surreal

        os.makedirs(self.cfg.workdir, exist_ok=True)
        self.path = self.cfg.path or os.path.join(self.cfg.workdir, f"surrealdb-{self.cfg.run_id}")
        os.makedirs(os.path.dirname(os.path.abspath(self.path)), exist_ok=True)
        surreal_common.set_embedded_query_memory(self.cfg.mem_gib)
        self._url = surreal_common.with_sync("surrealkv://" + self.path, self.durability)  # the class, set explicitly
        self.db = Surreal(self._url)
        self.db.use("bench", "vector")
        self.version = surreal_common.engine_stamp(self.db)
        self.verify_durability()

    def row_count(self):
        rows = self.q(f"SELECT count() FROM {self.TABLE} GROUP ALL")
        return int(rows[0]["count"]) if rows else 0

    def load(self, base):
        ddl = f"DEFINE INDEX ix ON {self.TABLE} FIELDS embedding HNSW DIMENSION {int(self.cfg.dim)} DIST {self.DIST[self.cfg.metric]} {SURREAL_HNSW}"
        self.q(ddl)
        self.extra["surrealdb_index_ddl"] = ddl
        t0 = time.perf_counter()
        for s, block in chunks(base, self.BATCH):
            docs = [{"id": s + j, "embedding": block[j].tolist()} for j in range(len(block))]
            self.q(f"INSERT INTO {self.TABLE} $docs RETURN NONE", {"docs": docs})
        self.ingest_s = time.perf_counter() - t0

    def build_index(self):
        import surreal_common

        t0 = time.perf_counter()
        self.extra.update(
            {
                "surrealdb_" + k: v
                for k, v in surreal_common.await_hnsw_settled(
                    self.db, self.TABLE, "embedding", int(self.cfg.dim), index="ix"
                ).items()
            }
        )
        self.index_s = time.perf_counter() - t0
        info = self.q(f"INFO FOR TABLE {self.TABLE}")
        self.extra["surrealdb_index_definition"] = str(
            (info.get("indexes") or {}).get("ix")
        )  # the defaults as the engine reports them

    FORM = "embedded"
    CORE_VERSION = "4.0.0"

    def index_facts(self):
        return self.facts(
            "engine default (set by no argument of the lane)",
            f"1 (one graph: M {M}, layer 0 {DEGREE}, EFC {BUILD_EFFORT})",
            "approximate (HNSW)",
            "none (F32 vectors)",
            "the wait until the HNSW index has caught up with the load: the index is defined before the load and fills during it, so only `ingest_s` + `index_s` compares with other arms",
            surrealdb_form=self.FORM,
            surrealdb_core_version=self.CORE_VERSION,
            surrealdb_hnsw_vector_cache="a fixed 256 MiB before 4.1.0, one eighth of the memory from 4.1.0 (https://surrealdb.com/docs/surrealdb/cli/env); not tuned here",
        )

    def set_breadth(self, value):
        self.ef = int(value)

    def search(self, q, k):
        ef = max(int(getattr(self, "ef", k)), int(k))
        rows = self.q(
            f"SELECT id, vector::distance::knn() AS d FROM {self.TABLE} WHERE embedding <|{int(k)},{ef}|> $q ORDER BY d",
            {"q": q.tolist()},
        )
        return [int(r["id"].id) for r in rows]

    def close(self):
        db = getattr(self, "db", None)
        if db is not None:
            db.close()
            self.db = None


class ServedEngine(Engine):
    """A served engine: its server is a child of the cell's process, inside the test's one container (`contained.py`, #1112). Its data is a directory of the
    work folder (the launcher names it and removes it), dropped from the page cache between the build and the queries like any store."""

    in_test_container = True
    NEEDS_GLIBC = (
        False  # True: the image has no glibc, so the one container has a runtime beside the server (`glibc_image`)
    )
    NEEDS_LIBZ = False  # True: the image has its own glibc and lacks only zlib, which `h5py` links against
    client_mode = "processes"
    server = None  # a `table_engines.ChildServer`
    member = None  # what `cell_budget.scoped_pair` read of the running server
    restarting = False
    COPY_KIND = "directory"
    COPY_NOTE = "the server's data directory, copied after a clean stop"

    @classmethod
    def shm_size(cls, mem_gib, cores):
        """`--shm-size` of the test's container, or None for Docker's default."""
        return None

    def data_dir(self):
        """The built store or a run's copy of it (`cfg.path`, store.py); else a directory that goes with the container."""
        path = self.cfg.path or os.path.join(os.environ["VECLANE_SERVER_DIR"], "data")
        os.makedirs(path, mode=0o700, exist_ok=True)
        return path

    def check_member(self):
        self.member = cell_budget.scoped_pair(self.server.server.pid)["server"]

    def wait_for(self, fn, what):
        """`wait_until`, which ends at once when the server has ended, with the end of its log."""

        def attempt():
            if self.server.server.poll() is None:
                return True, fn()
            return False, None

        alive, value = wait_until(attempt, what)
        if not alive:
            with open(self.server.server_log, "rb") as fh:
                raise RuntimeError(f"{what} did not start: " + fh.read()[-400:].decode(errors="replace"))
        return value

    def image_id(self):
        return os.environ.get("VECLANE_IMAGE_ID", "")

    def restart_cold(self):
        """T6 for a served arm: bring the store to a state that survives a restart (`settle_before_restart`), stop the server (graceful, so the
        store is flushed), drop its files from the page cache, start the server again on the same directory, and wait
        until it answers with the same number of rows and in the same state. Anything that reads the whole store (an optimizer) runs BEFORE the drop,
        so the queries start from a cold cache like those of the other arms."""
        before = self.row_count()
        if type(self).settle_before_restart is not ServedEngine.settle_before_restart:
            memory_peak.stage("finish")  # only where the engine has work left
        self.settle_before_restart()
        memory_peak.stage("check")
        self._stop_server()
        self._drop_store()
        self._start_again()
        after = self.row_count()
        if after != before:
            raise RuntimeError(f"{self.arm}: the store holds {after} vectors after the restart, {before} before")
        self.check_after_restart()

    def _stop_server(self):
        """A clean stop of the server."""
        self.close_client()
        self.server.stop_server()

    def _drop_store(self):
        """Measure the stopped store and drop it from the page cache."""
        # the built store, after a clean stop (#901)
        self.built_disk_bytes = memory_peak.store_disk_bytes(self.data_dir())
        pagecache.DROPS.evict("data volume", self.data_dir())

    def _start_again(self):
        self.restarting = True
        try:
            self.open()
        except cell_budget.Rejected:
            raise  # the host's budget, never the database's failure
        except Exception as e:  # noqa: BLE001
            raise RuntimeError(f"{self.arm} did not come back after the restart: {type(e).__name__}: {e}") from e
        finally:
            self.restarting = False

    def settle_before_restart(self):
        """What a served engine needs before the measured restart, while its files may still be warm (nothing for most)."""

    def check_after_restart(self):
        """What must hold after the measured restart, read without touching the store (nothing for most)."""

    def close(self):
        try:
            self.close_client()
        finally:
            server = self.server
            if server and server.server:
                one_container.stop_server(server.server, server.STOP_SIGNAL, 5)
                server.server = None
                self._keep_server_log(server.server_log)

    def _keep_server_log(self, log):
        """With VECLANE_SERVER_LOG set, the server's log goes there before the container takes it."""
        path = os.environ.get("VECLANE_SERVER_LOG")
        if path and log and os.path.exists(log):
            with open(log, "rb") as src, open(path, "ab") as dst:
                dst.write(f"--- server log {self.arm}\n".encode())
                dst.write(src.read()[-400_000:])

    def close_client(self):
        pass

    def client_close(self):
        self.close_client()


class PgVector(ServedEngine):
    """PostgreSQL 19 with pgvector 1.0.0 (the image pinned by digest), in one container with its client; HNSW with `m` 16 and `ef_construction` 100 (#1315)."""

    arm = "pgvector"
    metrics = frozenset({"ip", "l2", "cosine"})
    breadth_kind = "hnsw.ef_search"
    container_image = PG_IMAGE
    OPS = {"ip": ("vector_ip_ops", "<#>"), "l2": ("vector_l2_ops", "<->"), "cosine": ("vector_cosine_ops", "<=>")}
    DESIGN_ROW = "postgresql"
    SYNC_COMMIT = {
        bc.BOUNDED: "off",
        bc.STRICT: "on",
    }  # design 6.6: `synchronous_commit=off` with `fsync=on` is bounded, `on` is strict

    def durability_readback(self):
        with (
            self.cx.cursor() as c
        ):  # SELECT current_setting('synchronous_commit'), current_setting('wal_writer_delay') (design 6.6), and fsync
            c.execute(
                "SELECT current_setting('synchronous_commit'), current_setting('fsync'), current_setting('wal_writer_delay')"
            )
            sc, fs, wd = c.fetchone()
        return {"synchronous_commit": sc, "fsync": fs, "wal_writer_delay": wd}

    def expected_readback(self):
        return {"synchronous_commit": self.SYNC_COMMIT[self.durability], "fsync": "on"}

    @classmethod
    def shm_size(cls, mem_gib, cores):
        return pg_hnsw_build(mem_gib, cores)[0]

    def server_flags(self):
        gib = self.cfg.mem_gib

        def pg_memory(quarters):
            # Preserve the registered whole-GiB settings. PostgreSQL rejects zero shared buffers.
            whole = gib * quarters // 4
            return f"{whole}GB" if whole else f"{gib * quarters * 256}MB"

        a = [
            "-c",
            f"shared_buffers={pg_memory(1)}",
            "-c",
            f"effective_cache_size={pg_memory(3)}",
            *pg_hnsw_build(gib, self.cfg.n_cpus)[1],
            "-c",
            f"synchronous_commit={self.SYNC_COMMIT[self.durability]}",
            "-c",
            "fsync=on",
        ]  # the class, set explicitly (not left at the image default)
        if self.cfg.large and getattr(self, "scope", "") == "tenant":
            # The partitioned load and index must lock 10,000 partitions and their indexes.
            a += ["-c", "max_locks_per_transaction=1024"]
        return a

    def open(self, existing=False):
        import table_engines

        if self.server is None:
            self.server = table_engines.PostgresEngine(mem_gb=self.cfg.mem_gib)
            self.server.memory_flags = list  # this lane's own memory settings are in `server_flags`
        self.server._launch(self.data_dir(), None, self.server_flags())
        self.cx = self.wait_for(self._connect, "postgres")
        self.check_member()
        from pgvector.psycopg import register_vector

        with self.cx.cursor() as c:
            c.execute("CREATE EXTENSION IF NOT EXISTS vector")
            c.execute("SELECT extversion FROM pg_extension WHERE extname = 'vector'")
            ev = c.fetchone()[0]
            c.execute("SHOW server_version")
            pv = c.fetchone()[0]
        register_vector(self.cx)
        self.verify_durability()
        self.version = f"pgvector {ev} on PostgreSQL {pv}"
        self.extra["image_id"] = self.image_id()

    @staticmethod
    def _connect():
        import psycopg
        import table_engines

        return psycopg.connect(
            f"host=127.0.0.1 port={table_engines.PG_PORT} dbname=postgres user=postgres password=bench",
            autocommit=True,
        )

    def client_connect(self):
        from pgvector.psycopg import register_vector

        self.cx = self._connect()
        register_vector(self.cx)
        # the settings of the open engine's session that shape a search
        if getattr(self, "ef", None) is not None:
            self.set_breadth(self.ef)
        with self.cx.cursor() as c:
            if getattr(self, "scope", None) == "filtered":
                c.execute("SET hnsw.iterative_scan = strict_order")
            if getattr(self, "exact", False):
                c.execute("SET enable_indexscan = off")

    def row_count(self):
        with self.cx.cursor() as c:
            c.execute("SELECT count(*) FROM t")
            return int(c.fetchone()[0])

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
            c.execute(f"CREATE INDEX ON t USING hnsw (embedding {ops}) {PGVECTOR_WITH}")
            c.execute("SELECT indexdef FROM pg_indexes WHERE tablename = 't' AND indexdef ILIKE '%USING hnsw%'")
            self.extra["pgvector_index_definition"] = c.fetchone()[0]
        self.index_s = time.perf_counter() - t0

    def index_facts(self):
        workers = None
        try:
            with self.cx.cursor() as c:
                c.execute("SHOW max_parallel_maintenance_workers")
                workers = c.fetchone()[0]
        except Exception:  # noqa: BLE001  the facts are for the page
            pass
        return self.facts(
            f"{workers} parallel maintenance workers besides the leader (the server's setting, read back)",
            f"1 (one graph: m {M}, ef_construction {BUILD_EFFORT})",
            "approximate (HNSW)",
            "none",
            "the `CREATE INDEX ... USING hnsw` after the load; the load is `ingest_s`",
        )

    def set_breadth(self, value):
        self.ef = int(value)
        with self.cx.cursor() as c:
            c.execute(f"SET hnsw.ef_search = {int(value)}")

    def search(self, q, k):
        op = self.OPS[self.cfg.metric][1]
        with self.cx.cursor() as c:
            c.execute(f"SELECT id FROM t ORDER BY embedding {op} %s LIMIT %s", (q, k))
            return [int(r[0]) for r in c.fetchall()]

    def close_client(self):
        cx = getattr(self, "cx", None)
        if cx is not None:
            cx.close()


def wait_until(fn, what, seconds=600):
    """Call `fn` until it returns without raising; the last error is the error of the wait."""
    end = time.time() + seconds
    while True:
        try:
            return fn()
        except Exception as e:  # noqa: BLE001  the server is still starting
            if time.time() > end:
                raise RuntimeError(f"{what} not ready after {seconds} s: {type(e).__name__}: {e}") from e
            time.sleep(1.0)


class ArcadeServer(ServedEngine):
    """ArcadeDB as a server (humemai/mmdbbench#788): the server of the build (`arcadedb_build.image`: the JVM image, or the `-native` one) in the test's one container, the index and the SQL of the embedded arms
    (`CREATE INDEX ... LSM_VECTOR`, index defaults; `vectorNeighbors`), over HTTP (`/api/v1/command` and `/api/v1/query`, named parameters). The load is the documented bulk path, `POST /api/v1/batch/<db>`
    (JSONL vertices, `wal=true`), 2,000 vectors per request. `txWalFlush` is `-Darcadedb.txWalFlush` in `JAVA_OPTS` (JVM image) or an argument of the executable (native image) and is read back from `schema:database`."""

    arm = "arcadedb_server"
    ARCADEDB_BUILD = "jvm"
    container_image = arcadedb_build.image("jvm")
    NEEDS_GLIBC = True
    engine_backend = "jvm"
    metrics = frozenset({"ip", "l2", "cosine"})
    breadth_kind = "efSearch"
    SIMILARITY = ArcadeDB.SIMILARITY
    DESIGN_ROW = "arcadedb"
    TX_WAL_FLUSH = ArcadeDB.TX_WAL_FLUSH
    USER, PASSWORD, DB = "root", "vectorlane-local-only", "vectors"
    HTTP_BATCH = 2000  # vectors per request of the batch endpoint (about 20 MB of JSON at 768 dimensions, under the server's default body limit)

    def java_opts(self):
        return f"-Xmx{self.cfg.heap} -Darcadedb.server.rootPassword={self.PASSWORD} -Darcadedb.txWalFlush={self.TX_WAL_FLUSH[self.durability]} {arcadedb_build.HTTP_BODY_MAX_OPT}"

    sess = None  # one kept-alive `lean_http` session, as Qdrant's and pgvector's clients keep their connections open

    def _request(self, method, path, timeout, **kw):
        import lean_http

        if self.sess is None:
            self.sess = lean_http.LeanSession()
            self.sess.auth = (self.USER, self.PASSWORD)
        r = self.sess.request(method, self.url + path, timeout=timeout, **kw)
        if r.status_code >= 400:
            raise RuntimeError(f"HTTP {r.status_code}: {r.content.decode(errors='replace')[:400]}")
        return r.content

    def close_client(self):
        if self.sess is not None:
            self.sess.close()
            self.sess = None

    def client_connect(self):
        self.sess = None  # its own kept-alive session, made by its first request

    reply_wait_s = None  # set where one reply has a shorter limit than a load or a build (the multi-client pilot)

    def _http(self, path, body, method="POST", timeout=None):
        import json

        timeout = (
            (self.reply_wait_s or limits.client_wait_s()) if timeout is None else timeout
        )  # longer than every limit that the driver enforces from outside: an over-long build is `over cap`, never `error: TimeoutError`
        raw = self._request(method, path, timeout, json=body)
        return json.loads(raw) if raw.strip() else {}

    def _batch(self, jsonl):
        """One request of the batch endpoint: JSONL vertices, `wal=true`; the reply names the count created, which must be the count sent."""
        import json

        raw = self._request(
            "POST",
            f"/api/v1/batch/{self.DB}?wal=true",
            limits.client_wait_s(),
            data=jsonl.encode(),
            headers={"Content-Type": "application/x-ndjson"},
        )
        res = json.loads(raw or b"{}")
        sent = jsonl.count("\n")
        if res.get("verticesCreated") != sent:
            raise RuntimeError(
                f"arcadedb batch: sent {sent} vertices, the server created {res.get('verticesCreated')}: {res}"
            )

    def _sql(self, sql, params=None, language="sql", query=False):
        body = {"language": language, "command": sql, "params": params or {}}
        out = self._http(f"/api/v1/{'query' if query else 'command'}/{self.DB}", body)
        if out.get("truncated"):
            raise RuntimeError(f"the server cut the answer at {out.get('limit')} rows (`truncated`)")
        return out.get("result", [])

    def open(self, existing=False):
        import table_engines  # noqa: F401  (before `arcadedb_process`: its classes import that module)
        import arcadedb_process

        ab = arcadedb_build
        opts = self.java_opts()
        if self.server is None:
            self.server = arcadedb_process.ArcadeChild()
            self.server.name, self.server.IMAGE = "arcadedb", self.container_image
            self.server.ARCADEDB_BUILD, self.server.java_opts = self.ARCADEDB_BUILD, self.java_opts
        self.url = self.server.start_server(self.data_dir())
        self.check_member()
        if not (existing or self.restarting):
            self._http("/api/v1/server", {"command": f"create database {self.DB}"})
        self.version = f"arcadedb server {self._http('/api/v1/server?mode=basic', None, 'GET').get('version', '')}"[:60]
        self.extra["image_id"] = self.image_id()
        self.extra.update(ab.identity("server", self.ARCADEDB_BUILD, opts))
        self.extra["heap"] = self.cfg.heap
        self.extra["heap_max_bytes_read_back"] = ab.heap_max_read_back(
            self._http("/api/v1/server?mode=default", None, "GET")
        )
        self.verify_durability()

    def durability_readback(self):
        row = self._sql("SELECT settings FROM schema:database", query=True)[0]
        v = {s["key"]: s["value"] for s in row.get("settings") or []}.get("arcadedb.txWalFlush")
        return {
            "txWalFlush": None if v is None else int(v),
            "via": "SELECT settings FROM schema:database over HTTP, after the server started with the flag",
        }

    def expected_readback(self):
        return {"txWalFlush": self.TX_WAL_FLUSH[self.durability]}

    def row_count(self):
        return int(self._sql("SELECT count(*) AS n FROM Article", query=True)[0]["n"])

    def load(self, base):
        self._sql("CREATE VERTEX TYPE Article")
        self._sql("CREATE PROPERTY Article.vid INTEGER")
        self._sql("CREATE PROPERTY Article.embedding ARRAY_OF_FLOATS")
        import json

        # the documented bulk path of the server, `POST /api/v1/batch/<db>` (the `GraphBatch` loader, JSONL, the write-ahead log on), which the graph and cross-model lanes use too: a
        # vertex per line with its vector as a JSON array, many per request (one SQL literal per float and 200 statements per request were the cost of the former path)
        t0 = time.perf_counter()
        for s, block in chunks(base, self.HTTP_BATCH):
            lines = "\n".join(
                json.dumps({"@type": "vertex", "@class": "Article", "vid": s + j, "embedding": block[j].tolist()})
                for j in range(len(block))
            )
            self._batch(lines + "\n")
        self.ingest_s = time.perf_counter() - t0

    def build_index(self):
        t0 = time.perf_counter()
        self._sql(
            f'CREATE INDEX ON Article (embedding) LSM_VECTOR METADATA {{ "dimensions": {self.cfg.dim}, "similarity": "{self.SIMILARITY[self.cfg.metric]}", {ARCADE_METADATA} }}'
        )
        self.index_s = time.perf_counter() - t0
        rows = self._sql("SELECT FROM schema:indexes", query=True)
        self.extra["arcadedb_index_settings"] = arcadedb_index_settings(rows, "Article[embedding]")

    def set_breadth(self, value):
        self.ef = int(value)

    def search(self, q, k):
        rows = self._sql(
            "SELECT vid FROM (SELECT expand(vectorNeighbors(:idx, :vec, :k, :ef))) ORDER BY distance",
            {"idx": "Article[embedding]", "vec": q.tolist(), "k": int(k), "ef": self.ef},
            query=True,
        )
        return [int(r["vid"]) for r in rows]

    def index_facts(self):
        return self.facts(
            f"{max(1, self.cfg.n_cpus - 1)} (the build pool is the cores of the cell minus one; the client shares the cores)",
            "1 (one graph)",
            f"approximate (a graph index, maxConnections {DEGREE}, beamWidth {BUILD_EFFORT})",
            "none",
            "the `CREATE INDEX ... LSM_VECTOR` build after the load; the load is `ingest_s`",
        )

    def row_fields(self):
        out = super().row_fields()
        out["heap"] = self.extra.get("heap")
        return out


class ArcadeServerNative(ArcadeServer):
    arm = "arcadedb_server_native"
    ARCADEDB_BUILD = "native"
    container_image = arcadedb_build.image("native")
    engine_backend = "native"


class Qdrant(ServedEngine):
    """Qdrant v1.21.0 (the image pinned by digest) in one container with its client, one collection, the HNSW index at the engine's defaults (no `m`, `ef_construct`, `indexing_effort` or `indexing_algorithm` set: since v1.21.0 PiPNN builds the graph of segments of 30,000 points or more, and the row says which), over gRPC.

    gRPC is the transport the vendor recommends and the dense lane already uses (DECISIONS #169). Qdrant has no setting that loosens the commit (design 6.6, flagged
    `stricter`): the one cell runs at the only setting, every upsert waits for its acknowledgement (`wait=True`), and the WAL and flush settings are read back
    from the collection onto the row. A collection that stays under the optimizer's `indexing_threshold` is searched without an HNSW graph, so a very small
    collection answers exactly; the smoke is sized above the threshold.
    """

    arm = "qdrant"
    metrics = frozenset({"ip", "l2", "cosine"})
    breadth_kind = "hnsw_ef"
    container_image = QDRANT_IMAGE
    DESIGN_ROW = "qdrant"
    DISTANCE = {"ip": "Dot", "l2": "Euclid", "cosine": "Cosine"}
    COLLECTION = "articles"
    UPSERT = 1000
    rest_port = 6333

    @property
    def ready_limit(self):
        return LARGE_RUN_CAP_S if self.cfg.large else RUN_CAP_S

    def open(self, existing=False):
        import table_engines  # noqa: F401  (before `qdrant_server`: its classes import that module)
        import qdrant_server

        if self.server is None:
            self.server = qdrant_server.QdrantServer()
        self.server._launch(self.data_dir(), time_limits.QDRANT_SERVER_ENV)
        self.cl = self._client()
        self.wait_for(self.cl.get_collections, "qdrant")
        self.check_member()
        self.version = f"qdrant v{self.cl.info().version}"
        self.extra["image_id"] = self.image_id()
        self.extra["qdrant_transport"] = "grpc"

    @staticmethod
    def _client():
        from qdrant_client import QdrantClient
        import table_engines  # noqa: F401
        import qdrant_server

        return QdrantClient(
            host="127.0.0.1",
            port=qdrant_server.PORT,
            grpc_port=qdrant_server.GRPC_PORT,
            prefer_grpc=True,
            timeout=600,
        )

    def client_connect(self):
        self.cl = self._client()

    def row_count(self):
        return int(self.cl.count(self.COLLECTION, exact=True).count)

    def durability_readback(self):
        c = self.cl.get_collection(self.COLLECTION).config
        return {
            "upsert_wait": True,
            "wal_config": c.wal_config.model_dump() if c.wal_config else None,
            "flush_interval_sec": c.optimizer_config.flush_interval_sec,
            "via": "GET /collections/c (config.wal_config, config.optimizer_config)",
            "note": "no setting loosens the commit: the one cell runs at the only setting",
        }

    def load(self, base):
        from qdrant_client import models as qm

        self.cl.create_collection(
            self.COLLECTION,
            vectors_config=qm.VectorParams(
                size=self.cfg.dim, distance=getattr(qm.Distance, self.DISTANCE[self.cfg.metric].upper())
            ),
            hnsw_config=qm.HnswConfigDiff(**QDRANT_HNSW),
        )
        t0 = time.perf_counter()
        for s, block in chunks(base, self.UPSERT):
            self.cl.upsert(
                self.COLLECTION, points=qm.Batch(ids=list(range(s, s + len(block))), vectors=block.tolist()), wait=True
            )
        self.ingest_s = time.perf_counter() - t0
        self.verify_durability()

    def build_index(self):
        from qdrant_client import models as qm

        t0 = time.perf_counter()
        wait_until(
            lambda: self._green(qm), "qdrant collection status green", seconds=self.ready_limit
        )  # The supervisor applies the limit of the actual size.
        self.index_s = time.perf_counter() - t0

    def index_facts(self):
        facts = self.facts(
            "engine default (set by no argument of the lane)",
            "not read yet",
            f"approximate (HNSW graph, m {M}, the default builder at `indexing_effort` medium; read back into `qdrant_*`)",
            "none",
            "the wait until the collection is green: the engine indexes during the load, so only `ingest_s` + `index_s` compares with other arms",
        )
        try:
            info = self.cl.get_collection(self.COLLECTION)
            oc, hc = info.config.optimizer_config, info.config.hnsw_config
            facts["index_segments"] = (
                f"{info.segments_count} (each segment has its own graph and is searched at `hnsw_ef`)"
            )
            facts["index_build_threads"] = (
                f"max_indexing_threads {getattr(oc, 'max_indexing_threads', None)}, max_optimization_threads {getattr(oc, 'max_optimization_threads', None)} (0 = the engine decides)"
            )
            facts["qdrant_hnsw_config"] = hc.model_dump() if hc else None
            facts.update(
                qdrant_index_facts.index_facts(
                    info, qdrant_index_facts.segment_points("127.0.0.1", self.rest_port, self.COLLECTION)
                )
            )
        except Exception as e:  # noqa: BLE001  the facts are for the page: a failed read is said on the row, never a failed run
            facts["index_segments"] = f"not read: {type(e).__name__}"
        return facts

    STALL_S = 60  # a status that does not change, with no optimizer running, for this long is an error and not a wait until the run cap
    SETTLE_ROUNDS = 3

    def _key(self, c):
        return (c.points_count, c.indexed_vectors_count, c.segments_count)

    def _optimizer_running(self):
        import json
        import urllib.request

        try:
            url = f"http://127.0.0.1:{self.rest_port}/collections/{self.COLLECTION}/optimizations"
            with urllib.request.urlopen(url, timeout=10) as r:
                return bool(json.load(r)["result"].get("running"))
        except Exception:  # noqa: BLE001  an answer that cannot be read is not proof that one runs
            return False

    def _wait_green(self, what):
        """Wait for status green. An unchanged (status, points, indexed, segments) with no optimizer running for `STALL_S` s is an error that prints the state."""
        from qdrant_client import models as qm

        t0 = last_change = time.time()
        last = None
        while True:
            c = self.cl.get_collection(self.COLLECTION)
            if c.status == qm.CollectionStatus.GREEN:
                return c
            cur = (str(c.status), *self._key(c))
            if cur != last or self._optimizer_running():
                last, last_change = cur, time.time()
            elif time.time() - last_change > self.STALL_S:
                raise RuntimeError(
                    f"qdrant {what}: status {c.status} unchanged for {self.STALL_S} s with no optimizer running: {cur}"
                )
            if time.time() - t0 > self.ready_limit:
                raise RuntimeError(f"qdrant {what}: not green after {self.ready_limit} s: {cur}")
            time.sleep(1.0)

    def _trigger_optimizers(self):
        """Qdrant restarts with its pending optimizations paused (status `grey`, `GET /collections/c/optimizations` shows one queued and none running) and
        starts them again on any update operation: an update of the collection with an empty `optimizers_config`
        (https://qdrant.tech/documentation/concepts/collections/, "Collection statuses")."""
        from qdrant_client import models as qm

        self.cl.update_collection(self.COLLECTION, optimizers_config=qm.OptimizersConfigDiff())

    def settle_before_restart(self):
        """Bring the collection to a state that survives a restart, shown by the state and not by a wait.

        A collection stopped soon after its last write restarts into a replayed log (the write-ahead log is flushed every `flush_interval_sec` and not at
        SIGTERM): extra segments, the optimizer paused (`grey`), HNSW over part of the points (recall of one index 0.99 before and 0.83 after on 10,000
        vectors with 4 CPUs, 0.45 on the CI runner of humemai/mmdbbench#810). So: restart, start the optimizer if the collection is not green, wait for
        green, and repeat until one restart comes back green at once with the segments it had before that stop. At most `SETTLE_ROUNDS` rounds, then an
        error with the states seen. This reads the whole store, which is why it runs before the cache drop; its rounds and time go on the row
        (`restart_settle_rounds`, `restart_settle_s`) and are not query time."""
        t0 = time.perf_counter()
        state = self._key(self._wait_green("after the build"))
        seen = [("build", "green", state)]
        flush = float(self.cl.get_collection(self.COLLECTION).config.optimizer_config.flush_interval_sec)
        for rnd in range(1, self.SETTLE_ROUNDS + 1):
            time.sleep(
                flush * 2 ** (rnd - 1) + 1.0
            )  # Qdrant flushes its log every `flush_interval_sec` and not at SIGTERM; a longer wait each round, and the check below is on the state
            self._stop_server()
            self._start_again()
            first = str(self.cl.get_collection(self.COLLECTION).status)
            if first.lower().endswith("green"):
                now = self._key(self._wait_green("after a restart"))
            else:
                self._trigger_optimizers()
                now = self._key(self._wait_green("after the optimizers were started"))
            seen.append((rnd, first, now))
            if first.lower().endswith("green") and now == state:
                self.settled_state = now
                self.extra["restart_settle_rounds"] = rnd
                self.extra["restart_settle_seen"] = repr(seen)[:300]
                self.extra["restart_settle_s"] = time.perf_counter() - t0
                return
            state = now
        raise RuntimeError(
            f"qdrant: no restart came back green with the segments it had before the stop in {self.SETTLE_ROUNDS} rounds; (round, first status, (points, indexed, segments)): {seen}"
        )

    def built_state(self):
        return {"settled_state": list(self.settled_state)}

    def restore_state(self, state):
        self.settled_state = tuple(state["settled_state"])

    def check_after_restart(self):
        """The measured restart must come back as the settled one: green at once (no optimizer is started, it would read the store warm) and the same segments."""
        c = self._wait_green("after the measured restart")
        if self._key(c) != self.settled_state:
            raise RuntimeError(
                f"qdrant: (points, indexed, segments) {self._key(c)} after the measured restart, {self.settled_state} settled"
            )

    def _green(self, qm):
        c = self.cl.get_collection(self.COLLECTION)
        if c.status != qm.CollectionStatus.GREEN:
            raise RuntimeError(f"status {c.status}")
        return c

    def set_breadth(self, value):
        self.ef = int(value)

    def search(self, q, k):
        from qdrant_client import models as qm

        res = self.cl.query_points(
            self.COLLECTION, query=q.tolist(), limit=k, search_params=qm.SearchParams(hnsw_ef=self.ef)
        )
        return [int(p.id) for p in res.points]

    def close_client(self):
        cl = getattr(self, "cl", None)
        if cl is not None:
            cl.close()


def find_key(node, suffix):
    """The value of the first key that ends in `suffix` in a nested JSON answer (the server's option listing nests by section on some builds)."""
    if isinstance(node, dict):
        for k, v in node.items():
            if str(k).endswith(suffix):
                return v
        for v in node.values():
            got = find_key(v, suffix)
            if got is not None:
                return got
    return None


SURREAL_IMAGE = "surrealdb/surrealdb@sha256:e6be8b4861a993cf2a6214723540c090716efb95c205e8be10904d56327467dc"  # v4.1.5, the digest of every served SurrealDB arm (the document lanes' IMAGE)


class SurrealDBServer(SurrealDB, ServedEngine):
    """SurrealDB as a server (humemai/mmdbbench#788): `surreal start` of the pinned v4.1.5 image on a RocksDB path (`rocksdb:` is a deprecated alias of SurrealKV in 4.x) in the test's one container, the vendor's Python SDK over the WebSocket RPC. The same table, record ids,
    `HNSW` definition and defaults, KNN operator and `cannot express` for inner product as the embedded arm, which this class inherits; only the store and the client differ.
    The class is the `sync` option of that path (`1s` at `bounded`, `every` at `strict`, design 6.6), read back from the startup log of the server
    (`Sync mode:`)."""

    arm = "surrealdb_server"
    NEEDS_LIBZ = True
    FORM = "server"
    CORE_VERSION = "4.1.5"  # the image's version: not the embedded core's 4.0.0, so embedded against server is also a version comparison (#881)
    container_image = SURREAL_IMAGE
    DESIGN_ROW = "surrealdb_served"
    COPY_NOTE = ServedEngine.COPY_NOTE  # not the embedded class's
    client_mode = (
        "processes"  # over the network, one connection each (the embedded class it inherits shares one between threads)
    )
    SYNC_WORDS = {
        bc.BOUNDED: "background syncing on interval",
        bc.STRICT: "every transaction commit",
    }  # what the server prints for `sync=1s` and `sync=every`

    def expected_readback(self):
        return {"sync_mode": self.SYNC_WORDS[self.durability]}

    def durability_readback(self):
        import surreal_common

        mode, _interval = surreal_common.sync_readback(self.server._log())  # 3.x and 4.x wording
        return {"sync_mode": mode, "via": "the startup log of the server (`Sync mode:`)"}

    def client_connect(self):
        import surreal_common
        import table_engines  # noqa: F401  (before `surreal_server`: its classes import that module)
        import surreal_server

        self.db = surreal_common.served_client(
            url=f"ws://127.0.0.1:{surreal_server.PORT}/rpc",
            ns="bench",
            db="vector",
            reply_timeout_s=surreal_common.REPLY_TIMEOUT_S,
        )

    def client_close(self):
        self.close_client()

    def open(self, existing=False):
        import surreal_common
        import table_engines  # noqa: F401  (before `surreal_server`: its classes import that module)
        import surreal_server

        if self.server is None:
            self.server = surreal_server.SurrealServer()
            self.server.IMAGE, self.server.mem_gb = SURREAL_IMAGE, self.cfg.mem_gib
        self.db = self.server.start_server(
            self.data_dir(),
            surreal_common.SYNC_OPTION[self.durability],
            lambda url: surreal_common.served_client(
                url=url, ns="bench", db="vector", reply_timeout_s=surreal_common.REPLY_TIMEOUT_S
            ),
        )
        self.check_member()
        self.version = (
            "surrealdb "
            + str(self.db.version()).replace("surrealdb-", "")
            + " image "
            + SURREAL_IMAGE.split("@")[-1][:19]
        )
        self.extra["image_id"] = self.image_id()
        self.verify_durability()

    def close_client(self):
        db = getattr(self, "db", None)
        if db is not None:
            try:
                db.close()
            finally:
                self.db = None

    close = ServedEngine.close


class HumemDBServer(HumemDB, ServedEngine):
    """HumemDB as a server (humemai/mmdbbench#1102): `humemdb serve` of the same release over loopback HTTP, in the test's one container (`table_lanes/humemdb_server.py`, the server of the
    other lanes). The table, the load, the index statement, the search and the read-backs are those of the embedded arm, which this class inherits; only the client differs (`humemdb.connect(url)`),
    and the search effort is the server's start option `--search-list-size`, so each step of the sweep starts the server again. The first server of a store has the long limits of a load."""

    arm = "humemdb_server"
    container_image = HUMEMDB_SERVER_IMAGE
    COPY_KIND, COPY_NOTE = ServedEngine.COPY_KIND, ServedEngine.COPY_NOTE  # the directory, not the embedded arm's file

    def open(self, existing=False):
        import humemdb
        import table_engines  # noqa: F401  (before `humemdb_server`: its classes import that module)
        import humemdb_server

        self.humemdb = humemdb
        self.version = f"humemdb {humemdb.__version__} (bundled SQLite, its own vector index), {humemdb_server.FORM}"
        self.path = os.path.join(self.data_dir(), "humemdb.db")
        server = humemdb_server.HumemDBServed()
        server.durability, server.search_list_size = self.durability, self.ef
        server.loading = not (existing or self.restarting)
        self.server = server  # before the start, so that `close` stops one that did not come up
        server.start_server(self.path)
        self.url, self.token = server.url, server.token
        self.client_timeout_s = time_limits.INDEX_WAIT_S if server.loading else time_limits.CLIENT_WAIT_S
        self.client_connect()
        self.check_member()
        self.extra["image_id"] = self.image_id()
        self.verify_durability()

    def client_connect(self):
        import table_engines  # noqa: F401
        import humemdb_server

        self.cx = humemdb_server.connect(self.url, self.token, self.client_timeout_s)

    def close_client(self):
        cx = getattr(self, "cx", None)
        if cx is not None:
            try:
                cx.close()
            finally:
                self.cx = None

    client_close = ServedEngine.client_close
    close = ServedEngine.close

    def set_breadth(self, value):
        if value != self.ef:
            self.ef = int(value)
            self._stop_server()  # checked: a server that had to be killed ends the cell, never a run after its recovery
            self.open(existing=True)

    def durability_fields(self):
        """As the embedded arm's row of design 6.6, with the setting as a server takes it."""
        setting = f"`humemdb serve --durability {self.ARG[self.durability]}`; read back PRAGMA journal_mode and synchronous over HTTP"
        return {**super().durability_fields(), "durability_setting": setting}


class ArangoDB(ServedEngine):
    """ArangoDB 3.12.15 served (the image has the one self-managed build, started with `--vector-index true`, the opt-in of the feature in 3.12): one collection, a
    `vector` index (FAISS IVF, trained on the documents that are there, so it is created after the load), queried with `APPROX_NEAR_L2` or `APPROX_NEAR_COSINE`.

    The index has no HNSW graph: it needs `nLists` (the number of centroids), which has no default, so it is set by the rule `4 * sqrt(n)` of the dense lane
    (`arango_common.ivf_params`, a resource-fitting rule that is the same for every collection size); the search breadth is `nProbe`, capped at `nLists`.
    Durability (design 6.6): `bounded` is `waitForSync=false` on the collection, `strict` is `waitForSync=true`; the collection's property and the server's
    `rocksdb.sync-interval` are read back.
    """

    arm = "arangodb"
    breadth_kind = "nProbe"
    container_image = ARANGO_IMAGE
    NEEDS_GLIBC = True
    DESIGN_ROW = "arangodb"
    PASSWORD = "dbbenchpass"
    DB = "bench"
    COLLECTION = "articles"
    # metric of the lane -> (`metric` of the index, AQL function, sort direction)
    FORMS = {
        "l2": ("l2", "APPROX_NEAR_L2", "ASC"),
        "cosine": ("cosine", "APPROX_NEAR_COSINE", "DESC"),
        "ip": ("innerProduct", "APPROX_NEAR_INNER_PRODUCT", "DESC"),
    }
    metrics = frozenset(FORMS)
    BATCH = 5000

    def sync(self):
        return self.durability == bc.STRICT

    def expected_readback(self):
        return {"waitForSync": self.sync()}

    def durability_readback(self):
        import base64
        import json
        import urllib.request

        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/_admin/options",
            headers={"Authorization": "Basic " + base64.b64encode(f"root:{self.PASSWORD}".encode()).decode()},
        )
        opts = json.load(urllib.request.urlopen(req, timeout=30))
        got = {
            "waitForSync": bool(self.db.collection(self.COLLECTION).properties().get("sync")),
            "via": "GET /_api/collection/c/properties; GET /_admin/options",
        }
        got["rocksdb.sync-interval"] = find_key(opts, "sync-interval")
        return got

    def built_state(self):
        return {"n": self.n, "nlists": self.nlists}

    def restore_state(self, state):
        self.n, self.nlists = state["n"], state["nlists"]
        _, self.fn, self.order = self.FORMS[self.cfg.metric]
        self.extra["arangodb_nlists"] = self.nlists

    def open(self, existing=False):
        import table_engines  # noqa: F401  (before `arango_server`: its classes import that module)
        import arango_server

        if self.server is None:
            self.server = arango_server.ArangoServer()
            self.server.IMAGE, self.server.mem_gb = ARANGO_IMAGE, self.cfg.mem_gib
            self.server.cpus = self.cfg.cpuset or f"0-{self.cfg.n_cpus - 1}"
            self.server.SERVER_FLAGS = ("--vector-index", "true")
        # the server is told the memory and the cores of the cell, as in every other lane (it does not detect a container limit); read back below
        sysdb = self.server._start(self.data_dir())
        self.port, self.cl = self.server.port, self.server.client
        self.check_member()
        if not (existing or self.restarting):
            sysdb.create_database(self.DB)
        self.db = self.cl.db(self.DB, username="root", password=self.PASSWORD)
        self.version = f"arangodb {sysdb.version()}"
        self.extra["image_id"] = self.image_id()
        self.check_memory_pools()

    MEMORY_KEYS = ("rocksdb.block-cache-size", "rocksdb.total-write-buffer-size", "cache.size")

    def cores(self):
        return cores_of(self.cfg.cpuset) if self.cfg.cpuset else self.cfg.n_cpus

    def check_memory_pools(self):
        """Read the server's own memory pools back from `/_admin/options` and fail the run when they sum to more than the cell's memory: that is what an override that did not take
        looks like. The pools and the thread pools are on the row."""
        import base64
        import json
        import urllib.request

        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/_admin/options",
            headers={"Authorization": "Basic " + base64.b64encode(f"root:{self.PASSWORD}".encode()).decode()},
        )
        opts = json.load(urllib.request.urlopen(req, timeout=30))
        got = {
            k: opts.get(k) for k in (*self.MEMORY_KEYS, "server.maximal-threads", "server.io-threads")
        }  # the listing is flat, keyed by the full option name
        pools = sum(int(got.get(k) or 0) for k in self.MEMORY_KEYS)
        budget = int(self.cfg.mem_gib) * 1024**3
        self.extra["arangodb_memory_pools_read_back"] = {**got, "sum": pools, "budget": budget}
        self.extra["arangodb_omp_num_threads"] = self.cores()
        if not pools or pools > budget:
            raise RuntimeError(
                f"arangodb memory pools read back as {got}: the sum {pools} is not inside the budget {budget} (the memory override did not take)"
            )

    def client_connect(self):
        import arango_common

        self.cl = arango_common.client(f"http://127.0.0.1:{self.port}")
        self.db = self.cl.db(self.DB, username="root", password=self.PASSWORD)

    def row_count(self):
        return int(self.db.collection(self.COLLECTION).count())

    def load(self, base):
        col = self.db.create_collection(self.COLLECTION, sync=self.sync())
        self.verify_durability()
        t0 = time.perf_counter()
        for s, block in chunks(base, self.BATCH):
            res = col.import_bulk([{"_key": str(s + j), "embedding": block[j].tolist()} for j in range(len(block))])
            if res.get("created") != len(block) or res.get("errors"):
                raise RuntimeError(
                    f"arangodb import_bulk: sent {len(block)}, created {res.get('created')}, errors {res.get('errors')}"
                )
        self.ingest_s = time.perf_counter() - t0
        self.n = len(base)

    def build_index(self):
        metric, self.fn, self.order = self.FORMS[self.cfg.metric]
        self.nlists = max(4, int(round(4 * math.sqrt(self.n))))
        t0 = time.perf_counter()
        self.db.collection(self.COLLECTION).add_index(
            self.vector_index({"metric": metric, "dimension": self.cfg.dim, "nLists": self.nlists})
        )
        self.index_s = time.perf_counter() - t0
        idx = [i for i in self.db.collection(self.COLLECTION).indexes(with_hidden=True) if i.get("type") == "vector"]
        # python-arango 8.3.8 renames the server's `trainingState` to `training_state`: read the renamed field, and fail when the field is missing (a default of "ready" always passed)
        state = idx[0].get("training_state", idx[0].get("trainingState")) if idx else None
        if state != "ready":
            raise RuntimeError(f"the vector index is not trained (training state {state!r}): {idx}")
        self.extra["arangodb_nlists"] = self.nlists

    def vector_index(self, params):
        return {"type": "vector", "fields": ["embedding"], "params": params}

    def index_facts(self):
        return self.facts(
            "engine default (set by no argument of the lane)",
            f"1 (no graph: an IVF index of {getattr(self, 'nlists', None)} lists, 4 x sqrt(n))",
            "approximate (IVF, the search visits `nProbe` lists)",
            "none (FAISS IVF flat)",
            "training the IVF centroids and assigning the vectors, one call after the load; the load is `ingest_s`",
        )

    def set_breadth(self, value):
        self.nprobe = min(int(value), self.nlists)

    def search(self, q, k):
        cur = self.db.aql.execute(
            f"FOR d IN {self.COLLECTION} LET s = {self.fn}(d.embedding, @q, {{nProbe: @np}}) SORT s {self.order} LIMIT @k RETURN d._key",
            bind_vars={"q": q.tolist(), "np": self.nprobe, "k": int(k)},
        )
        return [int(x) for x in cur]

    def close_client(self):
        cl = getattr(self, "cl", None)
        if cl is not None:
            cl.close()


class Tiervec(Engine):
    """Extension point. tiervec reads the same data manifest (tiervec#321, #338); no installable release is read here.

    To add it: set `metrics` and `breadth_kind`, implement open, load, build_index, search and close, and add the class to ENGINES and to
    SCHEDULED. Nothing else in the harness changes.
    """

    arm = "tiervec"
    metrics = frozenset()

    def open(self, existing=False):
        raise NotInstalled("tiervec has no installable release in this harness yet (extension point)")


ENGINES = {
    c.arm: c
    for c in (
        ArcadeNative,
        ArcadeJvm,
        ArcadeServer,
        ArcadeServerNative,
        SqliteVec1,
        HumemDB,
        HumemDBServer,
        SurrealDB,
        SurrealDBServer,
        PgVector,
        Qdrant,
        ArangoDB,
        Tiervec,
    )
}
# The arms of the registration (PREREG-vector-lane.md, sections 4 and 11). A new arm joins by a dated amendment of the registration.
SCHEDULED = (
    "arcadedb_native",
    "arcadedb_jvm",
    "sqlite_vec1",
    "pgvector",
    "qdrant",
    "arangodb",
    "arcadedb_server",
    "arcadedb_server_native",
    "surrealdb",
    "surrealdb_server",
    "humemdb",
    "humemdb_server",
)


def support_table():
    return {a: set(ENGINES[a].metrics) for a in SCHEDULED}
