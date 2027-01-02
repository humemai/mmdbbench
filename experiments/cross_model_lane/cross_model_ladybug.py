"""LadybugDB in the cross-model lane: embedded (`ladybug==0.24.1`, the Python package opens the database file in the process), the official `vector` extension for the vector step,
the engine's own graph model for the rest (humemai/mmdbbench#335). One engine among the peers of the lane; this records what the class does.

Model: a node table `Doc(cid INT64 PRIMARY KEY, title, year, court, cites, views, valid, embedding FLOAT[dim])` (the vector is a property of the record, so a record and its vector are
one write) and the rel table `CITES(FROM Doc TO Doc)`. (`Case` is a reserved word of the engine's grammar, so the node table is `Doc`.)

Bulk load: `COPY Doc FROM <Arrow table>` and `COPY CITES FROM <Arrow table>` (the engine's documented bulk path, the vector column a fixed-size list), then the index inside the clock:
`CALL CREATE_VECTOR_INDEX('Doc', 'ix', 'embedding', metric := 'cosine')` (an HNSW with `mu` 16, `ml` 32 and `efc` 100, #1315; `cosine` and the inner product rank unit vectors
alike; the extension's `dotproduct` is not an inner-product ranking, see `vector_lane/engines.py`). Searched with `CALL QUERY_VECTOR_INDEX('Doc', 'ix', $q, 10, efs := 40)`, so the vector
step is approximate and its recall is measured against the exact top-10. The filtered cell (CM02) is the exact form: a `WHERE` on year, then a sort by `array_cosine_similarity`. The hop
is a rel pattern (`(s)-[:CITES]->(t)`, `[:CITES*1..2]` for CM04); `DISTINCT` removes the duplicates of the variable-length pattern.

Writes: `BEGIN TRANSACTION ... COMMIT` on the connection, `ROLLBACK` on a failure; CM07 first runs the whole operation in the transaction, and when the engine refuses that the search runs
outside and only the update inside (`glue`). CM04 is two statements (the seeds, then the reach that excludes them): `glue`.

Durability (design 3.0 and 6.6): LadybugDB syncs at every commit and has no setting that loosens it, so it is flagged `stricter than the class` and its one cell runs at its only setting;
the row reads back the engine's checkpoint settings and the thread count (`CALL current_setting(...)`). Threads are the cell's cores and the buffer pool 80 percent of the cell's memory
(the graph lanes' rule), read back.
"""

import copy
import os
import re
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
GL = os.path.join(os.path.dirname(HERE), "graph_lanes")
for p_ in (HERE, GL, os.path.dirname(HERE)):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import memory_peak  # noqa: E402
import cross_model_data as data  # noqa: E402
import table_engines as tl  # noqa: E402
from cross_model_effort import EffortMixin, ef_ladder  # noqa: E402
from cross_model_engines import READ_KIND, TXN_KIND, CmBase, InjectedFailure  # noqa: E402
import hostjob  # noqa: E402
from vector_lane import index_settings  # noqa: E402

EF = 40
BATCH = 5000
DOCS = "https://docs.ladybugdb.com/extensions/vector/"
FIELDS = "d.cid, d.title, d.year, d.court, d.cites"


def search_call(efs, k=data.K):
    return f"CALL QUERY_VECTOR_INDEX('Doc', 'ix', $q, {k}, efs := {efs})"


class CmLadybug(EffortMixin, tl.Engine):
    name = "ladybugdb"
    EFFORT_KNOB = "efs"
    EFFORT_OPS = (
        "CM01",
        "CM02",
        "CM03",
        "CM04",
        "CM12",
    )  # CM02: the filtered search over a projected graph with the ladder, the exact form when no rung reaches the floor
    CM02_EXACT = "cm02_exact"
    EFFORT_DEFAULT = EF  # the value until `qualify` chooses

    def search(self, k=data.K):
        return search_call(self.effort if self.effort is not None else EF, k)

    def effort_ladder(self):
        return ef_ladder(EF)

    def _read_effort(self):
        return int(
            re.search(r"efs := (\d+)", self.search()).group(1)
        )  # a per-query option: the value in the statement the cells send

    klass = "in-process"
    OWN_JOB = True
    DESIGN_ROW = "ladybugdb"
    MODELS = {"vector": "extension (vector)", "graph": "built in", "record": "node properties"}
    KIND = {**READ_KIND, **TXN_KIND}
    KIND_OF = {"cm04": "glue", "cm12": "glue", "cm07_outside": "glue"}
    FORMS = {"CM07": ["cm07", "cm07_outside"]}
    CANNOT = {}
    CLASS_SETTINGS = {
        tl.CLASS_BOUNDED: {"fsync": "at commit, not configurable"},
        tl.CLASS_STRICT: {"fsync": "at commit, not configurable"},
    }
    FILE = "cross_model.lbdb"
    BULK_PATH = (
        "`COPY Doc FROM <Arrow table>` and `COPY CITES FROM <Arrow table>` (the engine's bulk path), `CALL CREATE_VECTOR_INDEX(...)` (HNSW, cosine, the extension's defaults) "
        "after the load inside the clock"
    )
    dim = 0

    def __init__(self, cpus="0-5", mem_gb=6, durability=tl.CLASS_BOUNDED, **kw):
        super().__init__(cpus, mem_gb, durability, **kw)
        self.db = None

    def index_plan(self):
        return [
            "Doc: primary key on cid",
            "CITES: the engine's own adjacency lists (out and in)",
            "Doc.embedding: CREATE_VECTOR_INDEX 'ix', HNSW, cosine, fp32, mu 16, ml 32, efc 100, built after the load; searched with efs 40 until `qualify` chooses the effort (cross_model_effort)",
            "no index on year is created: the CM02 filter and the CM04 filter scan",
        ]

    @classmethod
    def unavailable_reason(cls):
        import importlib.util

        for m in ("ladybug", "pyarrow"):
            if importlib.util.find_spec(m) is None:
                return f"the {m} package is not installed in this environment"
        return None

    # -- the engine
    def _open_db(self, path, probe=False):
        import ladybug

        self.lb = ladybug
        self.db = ladybug.Database(
            path, max_num_threads=hostjob.cores_of(self.cpus), buffer_pool_size=int(self.mem_gb * (1 << 30) * 0.8)
        )
        self.cx = ladybug.Connection(self.db)
        if not probe:
            self.cx.execute("INSTALL vector")
            self.cx.execute("LOAD vector")

    def rows(self, text, params=None):
        r = self.cx.execute(text, params or {})
        out = []
        while r.has_next():
            out.append(tuple(r.get_next()))
        return out

    def is_syntax_error(self, exc):
        m = str(exc).lower()
        return "parser exception" in m or "binder exception" in m

    def load(self, data_dir, store):
        import pyarrow as pa

        os.makedirs(store, exist_ok=True)
        rec, edges, vec = CmBase.load_rows(self, data_dir)
        self.dim = len(vec[0][1])
        path = os.path.join(store, self.FILE)
        for suffix in ("", ".wal", ".shadow"):
            if os.path.exists(path + suffix):
                os.remove(path + suffix)
        t0 = time.time()
        memory_peak.stage("data")
        self._open_db(path)
        self.cx.execute(
            f"CREATE NODE TABLE Doc(cid INT64, title STRING, year INT64, court STRING, cites INT64, views INT64, valid INT64, embedding FLOAT[{self.dim}], PRIMARY KEY(cid))"
        )
        self.cx.execute("CREATE REL TABLE CITES(FROM Doc TO Doc)")
        vmap = {i: v for i, v in vec}
        cols = list(zip(*[(r[0], r[1], r[2], r[3], r[4], r[5], r[6]) for r in rec]))
        flat = pa.array([float(x) for r in rec for x in vmap[r[0]]], type=pa.float32())
        docs = pa.table(
            {
                "cid": pa.array(cols[0], type=pa.int64()),
                "title": pa.array(cols[1], type=pa.string()),
                "year": pa.array(cols[2], type=pa.int64()),
                "court": pa.array(cols[3], type=pa.string()),
                "cites": pa.array(cols[4], type=pa.int64()),
                "views": pa.array(cols[5], type=pa.int64()),
                "valid": pa.array(cols[6], type=pa.int64()),
                "embedding": pa.FixedSizeListArray.from_arrays(flat, self.dim),
            }
        )
        self.cx.execute("COPY Doc FROM docs")  # the engine finds the Arrow table by this variable name
        del docs
        rels = pa.table(
            {
                "src": pa.array([a for a, _ in edges], type=pa.int64()),
                "dst": pa.array([b for _, b in edges], type=pa.int64()),
            }
        )
        self.cx.execute("COPY CITES FROM rels")
        del rels
        t_load = time.time() - t0
        t1 = time.time()
        memory_peak.stage("index")
        self.cx.execute(
            f"CALL CREATE_VECTOR_INDEX('Doc', 'ix', 'embedding', metric := 'cosine', {index_settings.LADYBUG_OPTIONS})"
        )
        index_s = time.time() - t1
        memory_peak.stage("check")
        vector_index = index_settings.ladybug_index_settings(self.cx, "Doc", "ix")
        rows = self.counts()
        self.close()
        return {
            "build_s": time.time() - t0,
            "load_s": t_load,
            "index_s": index_s,
            "rows": rows,
            "store_apparent_bytes": os.path.getsize(path),
            "indexes": self.index_plan(),
            "vector_index": vector_index,
            "bulk_path": self.BULK_PATH,
        }

    def open(self, store, run_dir, writable):
        os.makedirs(run_dir, exist_ok=True)
        dst = os.path.join(run_dir, self.FILE)
        tl.pagecache.copyfile(os.path.join(store, self.FILE), dst)
        self._open_db(dst)

    def probe_open(self, run_dir):
        os.makedirs(run_dir, exist_ok=True)
        path = os.path.join(run_dir, "probe_" + self.FILE)
        shutil.rmtree(path, ignore_errors=True)
        self._open_db(path, probe=True)
        self.cx.execute("CREATE NODE TABLE Probe(id INT64, PRIMARY KEY(id))")

    def probe_commit(self, i):
        self.cx.execute("CREATE (:Probe {id: $i})", {"i": i})

    def close(self):
        self.cx = None
        self.db = None

    # several clients (#1065): one process holds the database, so the clients are its threads, each with its own connection
    def client_mode(self, writes):
        return "threads"

    def client_thread_copy(self):
        one = copy.copy(self)
        one.cx = self.lb.Connection(self.db)
        return one

    def client_close(self):
        self.cx.close()

    def run_stats(self):
        # every row says which class it ran in, read cells too (#723)
        fields = self.durability_fields()
        fields.pop(
            "durability_class", None
        )  # a read cell keeps its own class ("-"); the engine's class is durability_class_engine
        return fields

    def version(self):
        import ladybug

        return f"ladybug {getattr(ladybug, '__version__', '?')} + vector"

    def setting(self, name):
        return str(self.rows(f"CALL current_setting('{name}') RETURN *")[0][0])

    def settings(self):
        return {
            "fsync": "at commit, not configurable",
            "auto_checkpoint": self.setting("auto_checkpoint"),
            "checkpoint_threshold": self.setting("checkpoint_threshold"),
            "threads": self.setting("threads"),
        }

    def durability_fields(self):
        out = super().durability_fields()
        out["durability_readback"] = self.settings()
        out["durability_class_engine"] = self.durability
        return out

    # -- reads
    @staticmethod
    def qv(b):
        return {"q": [float(x) for x in b["q"]]}

    def cm01(self, b):
        rows = [
            list(r)
            for r in self.rows(
                f"{self.search()} WITH node AS d, distance RETURN {FIELDS} ORDER BY distance, d.cid", self.qv(b)
            )
        ]
        return {"seeds": [r[0] for r in rows], "rows": rows}

    def cm02(self, b):
        """The documented filtered search (https://docs.ladybugdb.com/extensions/vector/): `PROJECT_GRAPH` with the year condition on `Doc`, `QUERY_VECTOR_INDEX` on the
        projected graph with the index name and `efs`, then the projection is dropped. The projection is part of the statement, so it is in the time. Every call projects under a
        name of its own: LadybugDB 0.23.1 keeps the filter of the first projection of a name after `DROP_PROJECTED_GRAPH` and a new `PROJECT_GRAPH` of that name (the recall of
        the first version of this form stood at 0.43 on every rung of the ladder because of it; LadybugDB/ladybug#2016, still present in 0.24.0). The 0.24.1 release includes the fix (LadybugDB/ladybug#2017). Keep the same query form for this comparison (one name per projection)."""
        y0, y1 = int(b["year"][0]), int(b["year"][1])
        self.pg_count = getattr(self, "pg_count", 0) + 1
        name = f"cm02pg{os.getpid()}x{self.pg_count}"
        self.rows(f"CALL PROJECT_GRAPH('{name}', {{'Doc': 'n.year >= {y0} AND n.year <= {y1}'}}, [])")
        try:
            rows = [
                list(r)
                for r in self.rows(
                    f"CALL QUERY_VECTOR_INDEX('{name}', 'ix', $q, 10, efs := {self.effort if self.effort is not None else EF}) "
                    f"WITH node AS d, distance RETURN {FIELDS} ORDER BY distance, d.cid",
                    self.qv(b),
                )
            ]
        finally:
            self.rows(f"CALL DROP_PROJECTED_GRAPH('{name}')")
        return {"seeds": [r[0] for r in rows], "rows": rows}

    def cm02_exact(self, b):
        rows = [
            list(r)[:5]
            for r in self.rows(
                f"MATCH (d:Doc) WHERE d.year >= $y0 AND d.year <= $y1 RETURN {FIELDS}, array_cosine_similarity(d.embedding, $q) AS s ORDER BY s DESC, d.cid LIMIT 10",
                {**self.qv(b), "y0": b["year"][0], "y1": b["year"][1]},
            )
        ]
        return {"seeds": [r[0] for r in rows], "rows": rows}

    def cm03(self, b):
        rows = self.rows(
            f"{self.search()} WITH node AS s OPTIONAL MATCH (s)-[:CITES]->(t:Doc) RETURN s.cid, t.cid, t.title, t.year, t.court, t.cites ORDER BY s.cid, t.cid",
            self.qv(b),
        )
        return {"seeds": sorted({r[0] for r in rows}), "rows": [list(r) for r in rows if r[1] is not None]}

    def cm04(self, b):
        seeds = [
            r[0]
            for r in self.rows(
                f"{self.search()} WITH node AS d, distance RETURN d.cid ORDER BY distance, d.cid", self.qv(b)
            )
        ]
        rows = self.rows(
            "MATCH (s:Doc)-[:CITES*1..2]->(d:Doc) WHERE s.cid IN $seeds AND d.year >= $ym AND NOT d.cid IN $seeds "
            f"RETURN DISTINCT {FIELDS} ORDER BY d.cites DESC, d.cid LIMIT 10",
            {"seeds": seeds, "ym": b["year_min"]},
        )
        return {"seeds": seeds, "rows": [list(r) for r in rows]}

    def cm11(self, b):
        rows = [
            list(r)[:5]
            for r in self.rows(
                f"MATCH (s:Doc {{cid: $i}})-[:CITES*1..2]->(d:Doc) WHERE d.cid <> $i WITH DISTINCT d RETURN {FIELDS}, "
                "array_cosine_similarity(d.embedding, $q) AS s ORDER BY s DESC, d.cid LIMIT 10",
                {**self.qv(b), "i": b["id"]},
            )
        ]
        return {"seeds": [r[0] for r in rows], "rows": rows}

    def cm12(self, b):
        seeds = [
            r[0]
            for r in self.rows(
                f"{self.search(data.CM12_K)} WITH node AS d, distance RETURN d.cid ORDER BY distance, d.cid", self.qv(b)
            )
        ]  # as CM04: one vector search, then the hop from its ids
        rows = self.rows(
            "MATCH (s:Doc)-[:CITES]->(t:Doc) WHERE s.cid IN $seeds WITH DISTINCT t "
            "RETURN t.court AS court, count(*) AS n ORDER BY n DESC, court",
            {"seeds": seeds},
        )
        return {"seeds": seeds, "rows": [list(r) for r in rows]}

    # -- transactions
    def begin(self):
        self.cx.execute("BEGIN TRANSACTION")

    def commit(self):
        self.cx.execute("COMMIT")

    def rollback(self):
        self.cx.execute("ROLLBACK")

    txn = CmBase.txn

    def cm06(self, b):
        def body():
            r = self.rows(
                "MATCH (d:Doc {cid: $i}) RETURN d.cid, d.title, d.year, d.court, d.cites, d.views, d.valid",
                {"i": b["id"]},
            )[0]
            refs = [
                x[0]
                for x in self.rows(
                    "MATCH (:Doc {cid: $i})-[:CITES]->(t:Doc) RETURN t.cid ORDER BY t.cid", {"i": b["id"]}
                )
            ]
            self.cx.execute("MATCH (d:Doc {cid: $i}) SET d.views = d.views + 1, d.valid = 1", {"i": b["id"]})
            return {"paper": list(r), "refs": refs}

        return self.txn(body)

    def cm07(self, b):
        def body():
            seeds = [
                r[0]
                for r in self.rows(
                    f"{self.search()} WITH node AS d, distance RETURN d.cid ORDER BY distance, d.cid", self.qv(b)
                )
            ]
            return self._touch(seeds)

        return self.txn(body)

    def cm07_outside(self, b):
        seeds = [
            r[0]
            for r in self.rows(
                f"{self.search()} WITH node AS d, distance RETURN d.cid ORDER BY distance, d.cid", self.qv(b)
            )
        ]
        return self.txn(lambda: self._touch(seeds))

    def _touch(self, seeds):
        hop = [
            r[0]
            for r in self.rows("MATCH (s:Doc)-[:CITES]->(t:Doc) WHERE s.cid IN $s RETURN DISTINCT t.cid", {"s": seeds})
        ]
        self.cx.execute(
            "MATCH (d:Doc) WHERE d.cid IN $ids SET d.views = d.views + 1", {"ids": sorted(set(seeds) | set(hop))}
        )
        return {"seeds": seeds}

    def cm08(self, b):
        def body():
            r = b["record"]
            self.cx.execute(
                "CREATE (:Doc {cid: $i, title: $t, year: $y, court: $c, cites: $n, views: $v, valid: $a, embedding: $e})",
                {
                    "i": b["id"],
                    "t": r[0],
                    "y": r[1],
                    "c": r[2],
                    "n": r[3],
                    "v": r[4],
                    "a": r[5],
                    "e": [float(x) for x in b["vector"]],
                },
            )
            for d in b["refs"]:
                self.cx.execute(
                    "MATCH (a:Doc {cid: $a}), (z:Doc {cid: $z}) CREATE (a)-[:CITES]->(z)", {"a": b["id"], "z": d}
                )
            return {}

        return self.txn(body)

    def cm09(self, b):
        return self.txn(lambda: (self.cx.execute("MATCH (d:Doc {cid: $i}) DETACH DELETE d", {"i": b["id"]}), {})[1])

    # -- state
    def state_of(self, ids):
        out = {}
        for i in ids:
            d = self.rows(
                "MATCH (d:Doc {cid: $i}) RETURN d.title, d.year, d.court, d.cites, d.views, d.valid, d.embedding IS NOT NULL",
                {"i": i},
            )
            out[str(i)] = {
                "rec": list(d[0][:6]) if d else None,
                "out": sorted(
                    r[0] for r in self.rows("MATCH (:Doc {cid: $i})-[:CITES]->(t:Doc) RETURN t.cid", {"i": i})
                ),
                "in": sorted(
                    r[0] for r in self.rows("MATCH (s:Doc)-[:CITES]->(:Doc {cid: $i}) RETURN s.cid", {"i": i})
                ),
                "vec": bool(d and d[0][6]),
            }
        return out

    def totals(self):
        r = self.rows("MATCH (d:Doc) RETURN count(d), coalesce(sum(d.views), 0), coalesce(sum(d.valid), 0)")[0]
        e = self.rows("MATCH ()-[r:CITES]->() RETURN count(r)")[0][0]
        v = self.rows("MATCH (d:Doc) WHERE d.embedding IS NOT NULL RETURN count(d)")[0][0]
        return {
            "records": int(r[0]),
            "edges": int(e),
            "vectors": int(v),
            "views_sum": int(r[1]),
            "valid_sum": int(r[2]),
        }

    def counts(self):
        t = self.totals()
        return {"records": t["records"], "edges": t["edges"], "vectors": t["vectors"]}

    def state_digests(self):
        out = {}
        for m, q in (
            ("records", "MATCH (d:Doc) RETURN d.cid, d.title, d.year, d.court, d.cites, d.views, d.valid"),
            ("edges", "MATCH (a:Doc)-[:CITES]->(b:Doc) RETURN a.cid, b.cid"),
            ("vectors", "MATCH (d:Doc) WHERE d.embedding IS NOT NULL RETURN d.cid"),
        ):
            dg = data.Digest()
            for r in self.rows(q):
                dg.add(r[0] if m == "vectors" else list(r))
            out[m] = dg.to_json()
        return out

    def trial_atomicity(self, n, id0, dim):
        """CM10. Each trial: begin, write the record with its vector (one write: the vector is a property), fail, roll back, read. A record left behind is torn. A control commits one
        whole write and reads it back, so that a zero is not an engine that wrote nothing."""
        self.dim = dim
        torn = 0
        for t in range(n):
            i = id0 + t
            self.begin()
            try:
                self.cx.execute(
                    "CREATE (:Doc {cid: $i, title: 'trial', year: 2000, court: 'scotus', cites: 0, views: 0, valid: 1, embedding: $e})",
                    {"i": i, "e": [0.0] * dim},
                )
                raise InjectedFailure(f"failure between the record write and the vector write, trial {t}")
            except InjectedFailure:
                self.rollback()
            torn += 1 if self.state_of([i])[str(i)]["rec"] is not None else 0
        c = id0 + n
        self.txn(
            lambda: self.cx.execute(
                "CREATE (:Doc {cid: $i, title: 'control', year: 2000, court: 'scotus', cites: 0, views: 0, valid: 1, embedding: $e})",
                {"i": c, "e": [0.0] * dim},
            )
        )
        st = self.state_of([c])[str(c)]
        if st["rec"] is None or not st["vec"]:
            raise RuntimeError("the control write of the atomicity trial is not visible: the trial proves nothing")
        return torn


CLASSES = (CmLadybug,)
