"""The two composed stacks of the cross-model lane (design 3.10, "Composed stacks"; humemai/mmdbbench#335): products that each hold one model, wired together by glue code in the
client. Nothing spans the products: no shared transaction, no shared log, no cross-product recovery. This is what the lane prices, so the class says `glue` for every cross-model cell.

  composed_qdrant_neo4j_sqlite    Qdrant (vectors) + Neo4j (graph) served in ONE container (`Dockerfile.composed`, `dbbench:composed`, both digests pinned in the file, so one cgroup
                                  caps, pins and measures both halves), SQLite (records) in the client process.
  composed_sqlite_lance_ladybug   SQLite (records) + LanceDB (vectors, `lancedb==0.39.0`) + LadybugDB (graph, `ladybug==0.23.1`), embedded, three stores in ONE Python process.

THE GLUE IS WRITTEN ONCE (this file's `CmComposed`): the operations CM01 to CM10 are composed from the three small store interfaces below, and the two stacks differ only in which
stores they plug in. Reading it is reading the whole glue; it is published in the repository and is to be shown to one maintainer of each product before a run (design 3.10).

  records (SQLite)   `records(id PRIMARY KEY, title, year, court, cites, views, valid)`; every write is one SQLite transaction
  vectors            id, year and the vector; top-k by inner product; a year range as the engine's own pre-filter, exact (Qdrant: a payload range filter with `exact`; Lance: `where` with
                     `prefilter` and `bypass_vector_index`); the vector index at the product's defaults (Qdrant HNSW m 16, ef_construct 100; Lance IVF_HNSW_FLAT, m 20, ef_construction 300)
  graph              `(:Paper {id})-[:CITES]->(:Paper)` in openCypher: Neo4j over Bolt, LadybugDB in the process

The glue share: the time of a cell's operations that is spent in the client between the products' calls, from the wall time of each operation minus the time inside the stores' calls
(`run_stats`: `glue_s`, `op_s`, `glue_share`). Printed on every row of these two classes.

Durability (design 3.0 and 6.6): the stacks declare no engine row of 6.6 (their members have three different settings). The write path's SQLite follows the cell's class (WAL; `synchronous`
NORMAL at `bounded`, FULL at `strict`) and is read back; Neo4j and LadybugDB sync at every commit with no relaxed setting, Qdrant and LanceDB have none this kit can set (6.6), and the
members' read-backs are on the row.

Atomicity (CM10): the failure is injected after the record write and before the vector write. The record store has committed, and nothing takes it back, so the torn count is the number
of trials (the 26.12 result was 40 of 40 on both stacks).
"""

import contextlib
import json
import os

import shutil
import sys
import time
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
GL = os.path.join(os.path.dirname(HERE), "graph_lanes")
for p_ in (HERE, GL, os.path.dirname(HERE)):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import cross_model_data as data  # noqa: E402
import table_engines as tl  # noqa: E402
from cross_model_engines import InjectedFailure, CmBase, K  # noqa: E402

BATCH = 5000
NEO4J_PASSWORD = "dbbenchpass"
OPS = ("cm01", "cm02", "cm03", "cm04", "cm06", "cm07", "cm08", "cm09")
REC = "id, title, year, court, cites"


class Clock:
    """Time inside the stores' calls (`inside`) and over whole operations (`total`); the rest is the glue."""

    def __init__(self):
        self.inside = self.total = 0.0
        self.depth = 0  # inside an operation (the calls of the checks, the load and the state read are not part of an operation's time)
        self.muted = 0  # inside a validation read (CM01 and CM03 run after CM08 and CM09 to see that an id is there or gone): an operation that runs, but is not counted

    def wrap(self, obj, names):
        for n in names:
            fn = getattr(obj, n)

            def timed(*a, _fn=fn, **kw):
                t0 = time.perf_counter()
                try:
                    return _fn(*a, **kw)
                finally:
                    if self.depth and not self.muted:
                        self.inside += time.perf_counter() - t0

            setattr(obj, n, timed)


# ---------------------------------------------------------------- records: SQLite


class Records:
    PUBLIC = ("load", "get", "bump", "read_bump", "insert", "delete", "filtered", "totals", "all_rows", "close")

    def __init__(self, path, synchronous):
        import sqlean as sqlite3  # the pinned SQLite, sqlite_pin.py  # inside the method: the registry is read without the client packages

        self.cx = sqlite3.connect(path, isolation_level=None)
        self.cx.execute("PRAGMA journal_mode=WAL")
        self.cx.execute(f"PRAGMA synchronous={synchronous}")

    def load(self, rec):
        self.cx.execute(
            "CREATE TABLE records (id INTEGER PRIMARY KEY, title TEXT, year INTEGER, court TEXT, cites INTEGER, views INTEGER, valid INTEGER)"
        )
        self.cx.execute("CREATE INDEX ix_records_year ON records (year)")
        self.cx.execute("BEGIN")
        self.cx.executemany("INSERT INTO records VALUES (?,?,?,?,?,?,?)", rec)
        self.cx.execute("COMMIT")
        self.cx.execute("PRAGMA wal_checkpoint(TRUNCATE)")

    def get(self, ids, cols=REC):
        by = (
            {
                r[0]: r
                for r in self.cx.execute(
                    f"SELECT {cols} FROM records WHERE id IN ({','.join('?' * len(ids))})", list(ids)
                )
            }
            if ids
            else {}
        )
        return by

    def bump(self, ids):
        self.cx.execute("BEGIN")
        self.cx.execute(f"UPDATE records SET views = views + 1 WHERE id IN ({','.join('?' * len(ids))})", list(ids))
        self.cx.execute("COMMIT")

    def read_bump(self, i):
        self.cx.execute("BEGIN")
        row = self.cx.execute(
            "SELECT id, title, year, court, cites, views, valid FROM records WHERE id = ?", [i]
        ).fetchone()
        self.cx.execute("UPDATE records SET views = views + 1, valid = 1 WHERE id = ?", [i])
        self.cx.execute("COMMIT")
        return list(row)

    def insert(self, i, rec):
        self.cx.execute("BEGIN")
        self.cx.execute("INSERT INTO records VALUES (?,?,?,?,?,?,?)", [i, *rec])
        self.cx.execute("COMMIT")

    def delete(self, i):
        self.cx.execute("BEGIN")
        self.cx.execute("DELETE FROM records WHERE id = ?", [i])
        self.cx.execute("COMMIT")

    def filtered(self, ids, year_min):
        if not ids:
            return []
        return [
            list(r)
            for r in self.cx.execute(
                f"SELECT {REC} FROM records WHERE id IN ({','.join('?' * len(ids))}) AND year >= ? ORDER BY cites DESC, id ASC LIMIT {K}",
                [*ids, year_min],
            )
        ]

    def totals(self):
        return self.cx.execute(
            "SELECT count(*), coalesce(sum(views), 0), coalesce(sum(valid), 0) FROM records"
        ).fetchone()

    def all_rows(self):
        return [list(r) for r in self.cx.execute("SELECT id, title, year, court, cites, views, valid FROM records")]

    def readback(self):
        import sqlean as sqlite3  # the pinned SQLite, sqlite_pin.py  # inside the method: the registry is read without the client packages

        return {
            "sqlite_journal_mode": self.cx.execute("PRAGMA journal_mode").fetchone()[0],
            "sqlite_synchronous": str(self.cx.execute("PRAGMA synchronous").fetchone()[0]),
            "sqlite_version": sqlite3.sqlite_version,
        }

    def close(self):
        self.cx.close()


# ---------------------------------------------------------------- vectors: Qdrant, LanceDB


class QdrantVectors:
    PUBLIC = ("load", "top", "upsert", "delete", "has", "ids")
    COLLECTION = "papers"

    def __init__(self, host, rest, grpc):
        from qdrant_client import QdrantClient

        # gRPC, the vendor's documented performance path (the dense lane's rule, DECISIONS #169)
        self.qc = QdrantClient(host=host, port=rest, grpc_port=grpc, prefer_grpc=True, timeout=600)
        from qdrant_client import models

        self.m = models

    def load(self, vec, years, dim):
        m = self.m
        self.qc.create_collection(self.COLLECTION, vectors_config=m.VectorParams(size=dim, distance=m.Distance.DOT))
        for s in range(0, len(vec), BATCH):
            part = vec[s : s + BATCH]
            self.qc.upsert(
                self.COLLECTION,
                points=m.Batch(
                    ids=[i for i, _ in part],
                    vectors=[[float(x) for x in v] for _, v in part],
                    payloads=[{"year": years[i]} for i, _ in part],
                ),
                wait=True,
            )
        self.qc.create_payload_index(self.COLLECTION, "year", field_schema=m.PayloadSchemaType.INTEGER, wait=True)
        for _ in range(3600):
            if self.qc.get_collection(self.COLLECTION).status == m.CollectionStatus.GREEN:
                return
            time.sleep(1)
        raise RuntimeError("the Qdrant collection never reached green (still optimizing)")

    def top(self, q, k, years=None):
        m = self.m
        flt = (
            m.Filter(must=[m.FieldCondition(key="year", range=m.Range(gte=years[0], lte=years[1]))]) if years else None
        )
        sp = m.SearchParams(exact=True) if years else None
        return [
            int(p.id)
            for p in self.qc.query_points(
                self.COLLECTION, query=[float(x) for x in q], query_filter=flt, search_params=sp, limit=k
            ).points
        ]

    def upsert(self, i, v, year):
        self.qc.upsert(
            self.COLLECTION,
            points=[self.m.PointStruct(id=i, vector=[float(x) for x in v], payload={"year": year})],
            wait=True,
        )

    def delete(self, i):
        self.qc.delete(self.COLLECTION, points_selector=self.m.PointIdsList(points=[i]), wait=True)

    def has(self, i):
        return bool(self.qc.retrieve(self.COLLECTION, ids=[i], with_payload=False, with_vectors=False))

    def ids(self):
        out, off = [], None
        while True:
            pts, off = self.qc.scroll(self.COLLECTION, limit=10000, offset=off, with_payload=False, with_vectors=False)
            out += [int(p.id) for p in pts]
            if off is None:
                return out

    def version(self):
        return "qdrant:" + str(self.qc.info().version)


class LanceVectors:
    PUBLIC = ("load", "top", "upsert", "delete", "has", "ids")

    def __init__(self, path):
        import lancedb
        import pyarrow as pa

        self.pa, self.lancedb, self.path = pa, lancedb, path
        self.db = lancedb.connect(path)
        self.t = self.db.open_table("vectors") if "vectors" in self.db.table_names() else None

    def _table(self, ids, years, vecs, dim):
        pa = self.pa
        flat = pa.array([float(x) for v in vecs for x in v], type=pa.float32())
        return pa.table(
            {
                "id": pa.array(ids, type=pa.int64()),
                "year": pa.array(years, type=pa.int64()),
                "vector": pa.FixedSizeListArray.from_arrays(flat, dim),
            }
        )

    def load(self, vec, years, dim):
        self.t = self.db.create_table(
            "vectors", data=self._table([i for i, _ in vec], [years[i] for i, _ in vec], [v for _, v in vec], dim)
        )
        self.t.create_index(metric="dot", vector_column_name="vector", index_type="IVF_HNSW_FLAT")
        self.t.create_scalar_index("year")

    def top(self, q, k, years=None):
        s = self.t.search([float(x) for x in q], vector_column_name="vector").metric("dot").select(["id"]).limit(k)
        if years:
            s = s.where(f"year >= {int(years[0])} AND year <= {int(years[1])}", prefilter=True).bypass_vector_index()
        return [int(r["id"]) for r in s.to_list()]

    def upsert(self, i, v, year):
        self.t.add(self._table([i], [year], [v], len(v)))

    def delete(self, i):
        self.t.delete(f"id = {int(i)}")

    def has(self, i):
        return self.t.count_rows(f"id = {int(i)}") > 0

    def ids(self):
        return [int(x) for x in self.t.to_arrow().column("id").to_pylist()]

    def version(self):
        import importlib.metadata as md

        return "lancedb:" + md.version("lancedb")


# ---------------------------------------------------------------- graph: Neo4j, LadybugDB (one openCypher text for both)


class CypherGraph:
    PUBLIC = ("load", "out", "reach", "add", "delete", "ins", "pairs", "count")
    LABEL = "Paper"

    def out(self, ids):
        return (
            [
                (r[0], r[1])
                for r in self.run(
                    f"MATCH (s:{self.LABEL})-[:CITES]->(t:{self.LABEL}) WHERE s.id IN $ids RETURN s.id, t.id ORDER BY s.id, t.id",
                    {"ids": list(ids)},
                )
            ]
            if ids
            else []
        )

    def reach(self, ids):
        return (
            [
                r[0]
                for r in self.run(
                    f"MATCH (s:{self.LABEL})-[:CITES*1..2]->(t:{self.LABEL}) WHERE s.id IN $ids RETURN DISTINCT t.id",
                    {"ids": list(ids)},
                )
            ]
            if ids
            else []
        )

    def add(self, i, refs):
        self.run(f"CREATE (:{self.LABEL} {{id: $i}})", {"i": i})
        for d in refs:
            self.run(
                f"MATCH (a:{self.LABEL} {{id: $a}}), (b:{self.LABEL} {{id: $b}}) CREATE (a)-[:CITES]->(b)",
                {"a": i, "b": d},
            )

    def delete(self, i):
        self.run(f"MATCH (n:{self.LABEL} {{id: $i}}) DETACH DELETE n", {"i": i})

    def ins(self, i):
        return [
            r[0] for r in self.run(f"MATCH (s:{self.LABEL})-[:CITES]->(:{self.LABEL} {{id: $i}}) RETURN s.id", {"i": i})
        ]

    def pairs(self):
        return [(r[0], r[1]) for r in self.run(f"MATCH (s:{self.LABEL})-[:CITES]->(t:{self.LABEL}) RETURN s.id, t.id")]

    def count(self):
        return int(self.run("MATCH ()-[r:CITES]->() RETURN count(r)")[0][0])


class Neo4jGraph(CypherGraph):
    def __init__(self, host, port):
        import neo4j

        deadline = time.time() + 240
        while True:
            try:
                self.driver = neo4j.GraphDatabase.driver(f"bolt://{host}:{port}", auth=("neo4j", NEO4J_PASSWORD))
                self.driver.verify_connectivity()
                return
            except Exception:  # noqa: BLE001
                if time.time() > deadline:
                    raise
                time.sleep(1)

    def run(self, text, params=None):
        with self.driver.session() as s:
            return [tuple(r.values()) for r in s.run(text, **(params or {}))]

    def load(self, ids, edges):
        with self.driver.session() as s:
            s.run("CREATE CONSTRAINT IF NOT EXISTS FOR (p:Paper) REQUIRE p.id IS UNIQUE").consume()
            s.run("CALL db.awaitIndexes()").consume()
            for i in range(0, len(ids), BATCH):
                s.run("UNWIND $rows AS r CREATE (:Paper {id: r})", rows=ids[i : i + BATCH]).consume()
            for i in range(0, len(edges), BATCH):
                s.run(
                    "UNWIND $rows AS r MATCH (a:Paper {id: r[0]}), (b:Paper {id: r[1]}) CREATE (a)-[:CITES]->(b)",
                    rows=[list(e) for e in edges[i : i + BATCH]],
                ).consume()

    def version(self):
        return "neo4j:" + self.run("CALL dbms.components() YIELD versions RETURN versions[0]")[0][0]

    def close(self):
        self.driver.close()


class LadybugGraph(CypherGraph):
    LABEL = "Doc"

    def __init__(self, path, threads, pool_bytes):
        import ladybug

        self.lb = ladybug
        self.db = ladybug.Database(path, max_num_threads=threads, buffer_pool_size=pool_bytes)
        self.cx = ladybug.Connection(self.db)

    def run(self, text, params=None):
        r = self.cx.execute(text, params or {})
        out = []
        while r.has_next():
            out.append(tuple(r.get_next()))
        return out

    def load(self, ids, edges):
        import pyarrow as pa

        self.cx.execute("CREATE NODE TABLE Doc(id INT64, PRIMARY KEY(id))")
        self.cx.execute("CREATE REL TABLE CITES(FROM Doc TO Doc)")
        nodes = pa.table({"id": pa.array(ids, type=pa.int64())})
        self.cx.execute("COPY Doc FROM nodes")
        del nodes
        rels = pa.table(
            {
                "src": pa.array([a for a, _ in edges], type=pa.int64()),
                "dst": pa.array([b for _, b in edges], type=pa.int64()),
            }
        )
        self.cx.execute("COPY CITES FROM rels")
        del rels

    def version(self):
        import importlib.metadata as md

        return "ladybug:" + md.version("ladybug")

    def close(self):
        self.cx = None
        self.db = None


# ---------------------------------------------------------------- the glue, written once


class CmComposed(tl.Engine):
    """Every cross-model cell of a composed stack: calls into `self.vec`, `self.graph` and `self.rec`, nothing shared between them."""

    klass = "composed"
    OWN_JOB = True
    DESIGN_ROW = None
    KIND = {op: "glue" for op in ("CM01", "CM02", "CM03", "CM04", "CM06", "CM07", "CM08", "CM09", "CM10")}
    FORMS = {}
    CANNOT = {}
    CLASS_SETTINGS = {
        tl.CLASS_BOUNDED: {"sqlite_synchronous": "1", "sqlite_journal_mode": "wal"},
        tl.CLASS_STRICT: {"sqlite_synchronous": "2", "sqlite_journal_mode": "wal"},
    }
    dim = 0

    def __init__(self, cpus="0-5", mem_gb=6, durability=tl.CLASS_BOUNDED, **kw):
        super().__init__(cpus, mem_gb, durability, **kw)
        self.clock = Clock()
        self.rec = self.vec = self.graph = None

    def sync_pragma(self):
        return 1 if self.durability == tl.CLASS_BOUNDED else 2

    @classmethod
    def unavailable_reason(cls):
        import importlib.util

        for m in cls.PACKAGES:
            if importlib.util.find_spec(m) is None:
                return f"the {m} package is not installed in this environment"
        return None

    def _wire(self):
        self.clock.wrap(self.rec, Records.PUBLIC)
        self.clock.wrap(self.vec, type(self.vec).PUBLIC)
        self.clock.wrap(self.graph, CypherGraph.PUBLIC)
        for op in OPS:
            fn = getattr(self, op)

            def timed(b, _fn=fn):
                t0 = time.perf_counter()
                self.clock.depth += 1
                try:
                    return _fn(b)
                finally:
                    self.clock.depth -= 1
                    if not self.clock.depth and not self.clock.muted:
                        self.clock.total += time.perf_counter() - t0

            setattr(self, op, timed)

    @contextlib.contextmanager
    def unclocked(self):
        """The validation reads of a write cell (CM01 and CM03 after CM08 and CM09) run through the same methods as the timed operations; they are neither in the operation time nor in the glue share."""
        self.clock.muted += 1
        try:
            yield
        finally:
            self.clock.muted -= 1

    def run_stats(self):
        glue = max(self.clock.total - self.clock.inside, 0.0)
        out = {
            "glue_s": glue,
            "op_s": self.clock.total,
            "glue_share": (glue / self.clock.total) if self.clock.total else None,
        }
        try:  # every row says which class it ran in, read cells too (#723); a member that cannot answer its version call must not take the glue fields with it
            out.update(self.durability_fields())
        except Exception as e:  # noqa: BLE001
            out.update(
                self.static_durability_fields()
            )  # these do not depend on the readback (#723 asks for them on every write row) (#735)
            out["durability_readback"] = {"error": f"{type(e).__name__}: {e}"[:200]}
        return out

    def index_plan(self):
        return [
            "records (SQLite): primary key on id, an index on year",
            "vectors: " + self.VECTOR_INDEX,
            "graph: " + self.GRAPH_INDEX,
        ]

    def version(self):
        import sqlean as sqlite3  # the pinned SQLite, sqlite_pin.py  # inside the method: the registry is read without the client packages

        return f"sqlite:{sqlite3.sqlite_version}+" + "+".join([self.vec.version(), self.graph.version()]).replace(
            "qdrant:", "qdrant:", 1
        )

    def settings(self):
        out = dict(self.rec.readback())
        out["members"] = self.version()
        # the vector and graph members set nothing for durability in this lane (product defaults); the row says so, with the version that was run
        out["member_settings"] = {
            "vectors": f"no durability setting changed, defaults of {self.vec.version()}",
            "graph": f"no durability setting changed, defaults of {self.graph.version()}",
        }
        return out

    def durability_fields(self):
        """The stack has no row of 6.6 of its own (its check cell is the SQLite member's): the setting the class asks of that member and what the running stack reads back."""
        out = self.static_durability_fields()
        out["durability_readback"] = self.settings()
        return out

    def static_durability_fields(self):
        """The durability fields that do not need a member to answer: the setting the class asks of the SQLite member, the class, the 6.6 fields of an engine with no row there."""
        out = tl.bc.not_in_design(self.name)
        out.update(
            durability_setting=json.dumps(self.CLASS_SETTINGS[self.durability]),
            durability_class_engine=self.durability,
            durability_flag=None,
        )
        return out

    def is_syntax_error(self, exc):
        return False

    # -- reads
    def _rows(self, ids):
        by = self.rec.get(ids)
        return [list(by[i]) for i in ids if i in by]

    def cm01(self, b):
        seeds = self.vec.top(b["q"], K)
        return {"seeds": seeds, "rows": self._rows(seeds)}

    def cm02(self, b):
        seeds = self.vec.top(b["q"], K, tuple(b["year"]))
        return {"seeds": seeds, "rows": self._rows(seeds)}

    def cm03(self, b):
        seeds = self.vec.top(b["q"], K)
        pairs = self.graph.out(seeds)
        by = self.rec.get(sorted({d for _, d in pairs}))
        return {"seeds": sorted(seeds), "rows": [[s, d, *by[d][1:]] for s, d in pairs if d in by]}

    def cm04(self, b):
        seeds = self.vec.top(b["q"], K)
        reach = sorted(set(self.graph.reach(seeds)) - set(seeds))
        return {"seeds": seeds, "rows": self.rec.filtered(reach, b["year_min"])}

    # -- writes: each store's own transaction, in order
    def cm06(self, b):
        paper = self.rec.read_bump(b["id"])
        refs = sorted(d for _, d in self.graph.out([b["id"]]))
        return {"paper": paper, "refs": refs}

    def cm07(self, b):
        seeds = self.vec.top(b["q"], K)
        touched = sorted(set(seeds) | {d for _, d in self.graph.out(seeds)})
        self.rec.bump(touched)
        return {"seeds": seeds}

    def cm08(self, b):
        self.rec.insert(b["id"], b["record"])
        self.vec.upsert(b["id"], b["vector"], b["record"][1])
        self.graph.add(b["id"], b["refs"])
        return {}

    def cm09(self, b):
        self.graph.delete(b["id"])
        self.vec.delete(b["id"])
        self.rec.delete(b["id"])
        return {}

    # -- state
    def state_of(self, ids):
        out = {}
        for i in ids:
            row = self.rec.get([i], "id, title, year, court, cites, views, valid").get(i)
            out[str(i)] = {
                "rec": list(row[1:7]) if row else None,
                "out": sorted(d for _, d in self.graph.out([i])),
                "in": sorted(self.graph.ins(i)),
                "vec": self.vec.has(i),
            }
        return out

    def totals(self):
        n, v, a = self.rec.totals()
        return {
            "records": int(n),
            "edges": self.graph.count(),
            "vectors": len(self.vec.ids()),
            "views_sum": int(v),
            "valid_sum": int(a),
        }

    def counts(self):
        t = self.totals()
        return {"records": t["records"], "edges": t["edges"], "vectors": t["vectors"]}

    def state_digests(self):
        out = {}
        for m, rows in (
            ("records", self.rec.all_rows()),
            ("edges", [list(p) for p in self.graph.pairs()]),
            ("vectors", self.vec.ids()),
        ):
            d = data.Digest()
            for r in rows:
                d.add(r)
            out[m] = d.to_json()
        return out

    def trial_atomicity(self, n, id0, dim):
        """CM10. The record is written and committed in SQLite, then the failure is injected where the vector write would be. Nothing takes the record back (the stores share no
        transaction), so a trial leaves a record without its vector: torn. The control writes all three and reads them back, so that a count is not an engine that wrote nothing."""
        self.dim = dim
        torn = 0
        for t in range(n):
            i = id0 + t
            try:
                self.rec.insert(i, [f"trial {t}", 2000, "scotus", 0, 0, 1])
                raise InjectedFailure(f"failure between the record write and the vector write, trial {t}")
            except InjectedFailure:
                pass
            st = self.state_of([i])[str(i)]
            torn += 1 if (st["rec"] is not None) != st["vec"] else 0
        c = id0 + n
        self.rec.insert(c, ["control", 2000, "scotus", 0, 0, 1])
        self.vec.upsert(c, [0.0] * dim, 2000)
        self.graph.add(c, [])
        st = self.state_of([c])[str(c)]
        if st["rec"] is None or not st["vec"]:
            raise RuntimeError("the control write of the atomicity trial is not visible: the trial proves nothing")
        return torn

    def load_inputs(self, data_dir):
        rec, edges, vec = CmBase.load_rows(self, data_dir)
        self.dim = len(vec[0][1])
        return rec, edges, vec, {r[0]: r[2] for r in rec}


class CmComposedEmbedded(CmComposed):
    """SQLite + LanceDB + LadybugDB in one process; a run works on a copy of the three stores' folder."""

    name = "composed_sqlite_lance_ladybug"
    PACKAGES = ("lancedb", "ladybug", "pyarrow")
    MODELS = {"vector": "separate product (LanceDB)", "graph": "separate product (LadybugDB)", "record": "table row"}
    VECTOR_INDEX = "LanceDB `IVF_HNSW_FLAT` (dot, the library's defaults), a scalar index on year"
    GRAPH_INDEX = "LadybugDB node table `Doc` (primary key on id) and rel table `CITES`"
    BULK_PATH = "SQLite: `executemany` in one transaction; LanceDB: one Arrow table, then the index; LadybugDB: `COPY` from Arrow tables (nodes, then `CITES`)"
    DIR = "composed_embedded"

    def _open_stores(self, folder):
        from graph_engine_embedded import tl_cpus

        self.rec = Records(os.path.join(folder, "records.sqlite"), self.sync_pragma())
        self.vec = LanceVectors(os.path.join(folder, "lance"))
        self.graph = LadybugGraph(
            os.path.join(folder, "graph.lbdb"), len(tl_cpus(self.cpus)), int(self.mem_gb * (1 << 30) * 0.8)
        )

    def load(self, data_dir, store):
        rec, edges, vec, years = self.load_inputs(data_dir)
        folder = os.path.join(store, self.DIR)
        shutil.rmtree(folder, ignore_errors=True)
        os.makedirs(folder)
        t0 = time.time()
        self._open_stores(folder)
        self.rec.load(rec)
        self.vec.load(vec, years, self.dim)
        self.graph.load([r[0] for r in rec], edges)
        rows = self.counts()
        self.close()
        size = sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(folder) for f in fs)
        return {
            "build_s": time.time() - t0,
            "rows": rows,
            "store_bytes": size,
            "bulk_path": self.BULK_PATH,
            "indexes": self.index_plan(),
        }

    def open(self, store, run_dir, writable):
        dst = os.path.join(run_dir, self.DIR)
        shutil.rmtree(dst, ignore_errors=True)
        os.makedirs(run_dir, exist_ok=True)
        tl.pagecache.copytree(os.path.join(store, self.DIR), dst)
        self._open_stores(dst)
        self._wire()

    def close(self):
        for s in (self.rec, self.graph):
            if s is not None:
                try:
                    s.close()
                except Exception:  # noqa: BLE001
                    pass
        self.rec = self.vec = self.graph = None


class CmComposedServed(CmComposed):
    """Qdrant + Neo4j in one container (the built image `dbbench:composed`) and SQLite in the client process. The container's data folders are two volumes, cloned for each run."""

    name = "composed_qdrant_neo4j_sqlite"
    PACKAGES = ("qdrant_client", "neo4j")
    LOCAL_IMAGE = "dbbench:composed"
    BUILD = ("dbbench:composed", "experiments/Dockerfile.composed")
    MODELS = {"vector": "separate product (Qdrant)", "graph": "separate product (Neo4j)", "record": "table row"}
    VECTOR_INDEX = "Qdrant HNSW (m 16, ef_construct 100, the server's defaults), dot distance, a payload index on year"
    GRAPH_INDEX = "Neo4j unique constraint on Paper.id"
    BULK_PATH = (
        "SQLite: `executemany` in one transaction; Qdrant: upsert batches of 5,000 over gRPC, then the payload index and a wait for green; Neo4j: `UNWIND` batches over Bolt "
        "(nodes, then `CITES`), the constraint first"
    )
    SQLITE = "records.sqlite"

    def run_stats(self):
        """The glue fields, and the container's cgroup counters (peak memory, CPU time, bytes moved) as the other served classes report them."""
        return {**super().run_stats(), **tl.PostgresEngine.run_stats(self)}

    def _container(self, vols):
        from graph_engine_bolt import GraphNeo4j, _docker

        heap, cache, _ = GraphNeo4j.memory(self)
        name = f"cm-composed-{uuid.uuid4().hex[:10]}"
        self.cname = name
        with tl.term_deferred():
            _docker(
                "run",
                *tl.JOB_LABEL,
                "-d",
                "--name",
                name,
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
                f"NEO4J_AUTH=neo4j/{NEO4J_PASSWORD}",
                "-e",
                f"NEO4J_server_memory_heap_initial__size={heap}",
                "-e",
                f"NEO4J_server_memory_heap_max__size={heap}",
                "-e",
                f"NEO4J_server_memory_pagecache_size={cache}",
                "-v",
                f"{vols[0]}:/data",
                "-v",
                f"{vols[1]}:/qdrant/storage",
                "-p",
                "127.0.0.1::7687",
                "-p",
                "127.0.0.1::6333",
                "-p",
                "127.0.0.1::6334",
                self.LOCAL_IMAGE,
            )
        port = lambda p: int(_docker("port", name, f"{p}/tcp").stdout.split(":")[-1].strip())  # noqa: E731
        deadline = time.time() + 240
        while True:
            try:
                self.graph = Neo4jGraph("127.0.0.1", port(7687))
                break
            except Exception:  # noqa: BLE001
                if time.time() > deadline:
                    raise RuntimeError(
                        "the composed container did not start: "
                        + _docker("logs", "--tail", "8", name, check=False).stderr[-400:]
                    )
                time.sleep(1)
        self.vec = QdrantVectors("127.0.0.1", port(6333), port(6334))

    def volume_bytes(self, volume):
        """Bytes in one docker volume (`du -sb` in a throwaway container of the stack's image), or None when it cannot be read."""
        from graph_engine_bolt import _docker

        if _docker(
            "volume", "inspect", volume, check=False
        ).returncode:  # a volume that is gone would be created empty by `docker run -v`, and its size read as a number
            return None
        r = _docker(
            "run",
            *tl.JOB_LABEL,
            "--rm",
            "--label",
            tl.LABEL,
            "--label",
            tl.RUN_LABEL,
            "--user",
            "0",
            "--entrypoint",
            "du",
            "-v",
            f"{volume}:/v:ro",
            self.LOCAL_IMAGE,
            "-sb",
            "/v",
            check=False,
        )
        try:
            return int(r.stdout.split()[0]) if r.returncode == 0 else None
        except (ValueError, IndexError):
            return None

    def stack_bytes(self, sqlite_path, volumes):
        """The footprint of the whole stack: the SQLite file and both server volumes (Neo4j and Qdrant). When a volume cannot be measured the total is None, never a SQLite-only figure."""
        sizes = [self.volume_bytes(v) for v in volumes]
        return None if any(s is None for s in sizes) else os.path.getsize(sqlite_path) + sum(sizes)

    def load(self, data_dir, store):
        from graph_engine_bolt import _docker

        rec, edges, vec, years = self.load_inputs(data_dir)
        os.makedirs(store, exist_ok=True)
        tag = uuid.uuid4().hex[:8]
        vols = [f"cm_comp_neo_{tag}", f"cm_comp_qd_{tag}"]
        for v in vols:
            _docker("volume", "create", "--label", tl.RUN_LABEL, v)
        t0 = time.time()
        path = os.path.join(store, self.SQLITE)
        for suffix in ("", "-wal", "-shm"):
            if os.path.exists(path + suffix):
                os.remove(path + suffix)
        self.rec = Records(path, self.sync_pragma())
        try:
            self._container(vols)
            self.rec.load(rec)
            self.vec.load(vec, years, self.dim)
            self.graph.load([r[0] for r in rec], edges)
            rows = self.counts()
        finally:
            self.rec.close()
            self.rec = None
            self.close(volumes=False)
        with open(os.path.join(store, "store.json"), "w") as fh:
            json.dump({"volumes": vols, "image": self.LOCAL_IMAGE}, fh)
        return {
            "build_s": time.time() - t0,
            "rows": rows,
            "volume": vols,
            "store_bytes": self.stack_bytes(path, vols),
            "bulk_path": self.BULK_PATH,
            "indexes": self.index_plan(),
        }

    def open(self, store, run_dir, writable):
        from graph_engine_bolt import _docker

        golden = json.load(open(os.path.join(store, "store.json")))["volumes"]
        os.makedirs(run_dir, exist_ok=True)
        dst = os.path.join(run_dir, self.SQLITE)
        tl.pagecache.copyfile(os.path.join(store, self.SQLITE), dst)
        self.run_vols = [f"cm_comp_run{i}_{uuid.uuid4().hex[:10]}" for i in range(2)]
        for g, r in zip(golden, self.run_vols):
            _docker("volume", "create", "--label", tl.LABEL, "--label", tl.RUN_LABEL, r)
            _docker(
                "run",
                *tl.JOB_LABEL,
                "--rm",
                "--user",
                "0",
                "--entrypoint",
                "cp",
                "-v",
                f"{g}:/from:ro",
                "-v",
                f"{r}:/to",
                self.LOCAL_IMAGE,
                "-a",
                "/from/.",
                "/to/",
            )
            tl.pagecache.DROPS.evict_volume(
                "run volume", r
            )  # T6: the copy leaves the cache before the containers start on it
        self.rec = Records(dst, self.sync_pragma())
        self._container(self.run_vols)
        self._wire()

    def close(self, volumes=True):
        from graph_engine_bolt import _docker

        if getattr(self, "graph", None) is not None:
            try:
                self.graph.close()
            except Exception:  # noqa: BLE001
                pass
        if getattr(self, "rec", None) is not None:
            self.rec.close()
        self.rec = self.vec = self.graph = None
        if getattr(self, "cname", None):
            _docker("stop", "-t", "120", self.cname, check=False)
            tl.remove_container(self.cname, check=False)
            self.cname = None
        if volumes:
            for v in getattr(self, "run_vols", []):
                _docker("volume", "rm", "-f", v, check=False)
            self.run_vols = []

    @classmethod
    def unavailable_reason(cls):
        why = super().unavailable_reason()
        if why:
            return why
        import shutil as sh
        import subprocess

        if not sh.which("docker"):
            return "docker is not available"
        r = subprocess.run(["docker", "image", "inspect", cls.LOCAL_IMAGE], capture_output=True, text=True)
        return (
            None
            if r.returncode == 0
            else f"the image {cls.LOCAL_IMAGE} is not present (docker build -t {cls.LOCAL_IMAGE} -f experiments/Dockerfile.composed experiments)"
        )


CLASSES = (CmComposedServed, CmComposedEmbedded)
