"""The composed stack of the cross-model lane (design 3.10, "Composed stacks"; humemai/mmdbbench#335): products that each hold one model, wired together by glue code in the
client. Nothing spans the products: no shared transaction, no shared log, no cross-product recovery. This is what the lane prices, so the class says `glue` for every cross-model cell.

  composed_qdrant_neo4j_sqlite    Qdrant (vectors) + Neo4j (graph) served in ONE container (`Dockerfile.composed`, `composed_image.py`, both digests pinned in the file, so one cgroup
                                  caps, pins and measures both halves), SQLite (records) in the client process.

THE GLUE IS WRITTEN ONCE (this file's `CmComposed`): the operations CM01 to CM10 are composed from the three small store interfaces below, and a stack differs only in which
stores it plugs in. Reading it is reading the whole glue; it is published in the repository (design 3.10).

  records (SQLite)   `records(id PRIMARY KEY, title, year, court, cites, views, valid)`; every write is one SQLite transaction
  vectors            id, year and the vector; top-k by inner product; a year range as the engine's own pre-filter, exact (Qdrant: a payload range filter with `exact`); the vector index at the product's defaults (Qdrant HNSW m 16, ef_construct 100)
  graph              `(:Paper {id})-[:CITES]->(:Paper)` in openCypher: Neo4j over Bolt

The glue share: the time of a cell's operations that is spent in the client between the products' calls, from the wall time of each operation minus the time inside the stores' calls
(`run_stats`: `glue_s`, `op_s`, `glue_share`). Printed on every row of this class.

Durability (design 3.0 and 6.6): the stacks declare no engine row of 6.6 (their members have three different settings). The write path's SQLite follows the cell's class (WAL; `synchronous`
NORMAL at `bounded`, FULL at `strict`) and is read back; Neo4j syncs at every commit with no relaxed setting, Qdrant has none this kit can set (6.6), and the
members' read-backs are on the row.

Atomicity (CM10): the failure is injected after the record write and before the vector write. The record store has committed, and nothing takes it back, so the torn count is the number
of trials (the 26.12 result was 40 of 40 on both stacks).
"""

import contextlib
import http.client
import json
import os

import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
GL = os.path.join(os.path.dirname(HERE), "graph_lanes")
for p_ in (HERE, GL, os.path.dirname(HERE)):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import composed_image  # noqa: E402
import memory_peak  # noqa: E402
import cross_model_data as data  # noqa: E402
import cross_model_effort as ceff  # noqa: E402
import table_engines as tl  # noqa: E402
import mongo_server  # noqa: E402
import neo4j_server  # noqa: E402
import one_container  # noqa: E402
import surreal_server  # noqa: E402
import vendor_memory  # noqa: E402
import time_limits  # noqa: E402
from cross_model_engines import InjectedFailure, K  # noqa: E402
from vector_lane import index_settings  # noqa: E402

BATCH = 5000
NEO4J_PASSWORD = "dbbenchpass"
OPS = ("cm01", "cm02", "cm02_exact", "cm03", "cm04", "cm11", "cm12", "cm06", "cm07", "cm08", "cm09")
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
    PUBLIC = (
        "load",
        "get",
        "bump",
        "read_bump",
        "insert",
        "delete",
        "filtered",
        "by_court",
        "totals",
        "all_rows",
        "close",
    )

    def __init__(self, path, synchronous):
        import sqlean as sqlite3  # the pinned SQLite, sqlite_pin.py  # inside the method: the registry is read without the client packages

        self.cx = sqlite3.connect(path, isolation_level=None, timeout=time_limits.QUERY_LIMIT_S)
        self.cx.execute("PRAGMA journal_mode=WAL")
        self.cx.execute(f"PRAGMA synchronous={synchronous}")

    def load(self, batches):
        """`batches`: an iterable of lists of record rows, read as a stream (one `executemany` per batch, all in one transaction)."""
        self.cx.execute(
            "CREATE TABLE records (id INTEGER PRIMARY KEY, title TEXT, year INTEGER, court TEXT, cites INTEGER, views INTEGER, valid INTEGER)"
        )
        self.cx.execute("CREATE INDEX ix_records_year ON records (year)")
        self.cx.execute("BEGIN")
        for rec in batches:
            self.cx.executemany("INSERT INTO records VALUES (?,?,?,?,?,?,?)", rec)
        self.cx.execute("COMMIT")
        memory_peak.stage("finish")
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

    def by_court(self, ids):
        if not ids:
            return []
        return [
            list(r)
            for r in self.cx.execute(
                f"SELECT court, count(*) AS n FROM records WHERE id IN ({','.join('?' * len(ids))}) GROUP BY court ORDER BY n DESC, court",
                list(ids),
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
            "sqlite_synchronous": {0: "OFF", 1: "NORMAL", 2: "FULL", 3: "EXTRA"}[
                self.cx.execute("PRAGMA synchronous").fetchone()[0]
            ],
            "sqlite_version": sqlite3.sqlite_version,
        }

    def close(self):
        self.cx.close()


# ---------------------------------------------------------------- vectors: Qdrant


class QdrantVectors:
    PUBLIC = ("load", "top", "upsert", "delete", "has", "ids")
    COLLECTION = "papers"
    INDEX_WAIT_S = time_limits.INDEX_WAIT_S

    def __init__(self, host, rest, grpc):
        from qdrant_client import QdrantClient

        self.host, self.rest = host, rest
        # gRPC, the vendor's documented performance path (the dense lane's rule, DECISIONS #169)
        self.qc = QdrantClient(host=host, port=rest, grpc_port=grpc, prefer_grpc=True, timeout=600)
        from qdrant_client import models

        self.m = models

    def load(self, joined, dim):
        """`joined`: an iterable of (record rows, float32 array of their vectors) batches, read as a stream; the year of each point comes from its own record row."""
        m = self.m
        self.qc.create_collection(
            self.COLLECTION,
            vectors_config=m.VectorParams(size=dim, distance=m.Distance.DOT),
            hnsw_config=m.HnswConfigDiff(**index_settings.QDRANT_HNSW),
        )
        for recs, arr in joined:
            self.qc.upsert(
                self.COLLECTION,
                points=m.Batch(
                    ids=[r[0] for r in recs],
                    vectors=arr.tolist(),
                    payloads=[{"year": r[2]} for r in recs],
                ),
                wait=True,
            )
        memory_peak.stage("index")
        self.qc.create_payload_index(self.COLLECTION, "year", field_schema=m.PayloadSchemaType.INTEGER, wait=True)
        for _ in range(self.INDEX_WAIT_S):
            if self.qc.get_collection(self.COLLECTION).status == m.CollectionStatus.GREEN:
                return
            time.sleep(1)
        raise RuntimeError("the Qdrant collection never reached green (still optimizing)")

    def index_readback(self):
        """The build algorithm and effort of the collection as the server reports them (v1.21.0: PiPNN for segments of 30,000 points or more at the defaults), for the row of the build."""
        import qdrant_index_facts

        return qdrant_index_facts.index_facts(
            self.qc.get_collection(self.COLLECTION),
            qdrant_index_facts.segment_points(self.host, self.rest, self.COLLECTION),
        )

    hnsw_ef = None  # the search effort of the approximate form (`qualify` chooses it; None is the server's default)

    def search_params(self, years, exact=False):
        m = self.m
        if exact:
            return m.SearchParams(exact=True)
        return m.SearchParams(hnsw_ef=self.hnsw_ef) if self.hnsw_ef is not None else None

    def top(self, q, k, years=None, exact=False, ids=None):
        m = self.m
        flt = (
            m.Filter(must=[m.FieldCondition(key="year", range=m.Range(gte=years[0], lte=years[1]))]) if years else None
        )
        if ids is not None:
            flt = m.Filter(must=[m.HasIdCondition(has_id=list(ids))])
        sp = self.search_params(years, exact)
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

        deadline = time.time() + 600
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

    def load(self, id_batches, edge_batches):
        """Both arguments are iterables of lists, read as streams."""
        with self.driver.session() as s:
            s.run("CREATE CONSTRAINT IF NOT EXISTS FOR (p:Paper) REQUIRE p.id IS UNIQUE").consume()
            s.run("CALL db.awaitIndexes($t)", t=time_limits.INDEX_WAIT_S).consume()
            for ids in id_batches:
                s.run("UNWIND $rows AS r CREATE (:Paper {id: r})", rows=ids).consume()
            for edges in edge_batches:
                s.run(
                    "UNWIND $rows AS r MATCH (a:Paper {id: r[0]}), (b:Paper {id: r[1]}) CREATE (a)-[:CITES]->(b)",
                    rows=[list(e) for e in edges],
                ).consume()

    def version(self):
        return "neo4j:" + self.run("CALL dbms.components() YIELD versions RETURN versions[0]")[0][0]

    def close(self):
        self.driver.close()


# ---------------------------------------------------------------- the glue, written once


class CmComposed(ceff.EffortMixin, tl.Engine):
    """Every cross-model cell of a composed stack: calls into `self.vec`, `self.graph` and `self.rec`, nothing shared between them."""

    klass = "composed"
    EFFORT_KNOB = "hnsw_ef (Qdrant)"
    EFFORT_OPS = (
        "CM01",
        "CM02",
        "CM03",
        "CM04",
        "CM12",
    )  # CM02: filtered HNSW (the payload index on year) with the ladder, `exact=True` when no rung reaches the floor
    CM02_EXACT = "cm02_exact"

    def effort_ladder(self):
        return ceff.ef_ladder()

    def _apply_effort(self, v):
        self.vec.hnsw_ef = int(v)

    def _read_effort(self):
        return self.vec.search_params(
            None
        ).hnsw_ef  # a per-query option: the value in the search parameters the cells send

    OWN_JOB = True
    DESIGN_ROW = None
    KIND = {
        op: "glue" for op in ("CM01", "CM02", "CM03", "CM04", "CM11", "CM12", "CM06", "CM07", "CM08", "CM09", "CM10")
    }
    FORMS = {}
    CANNOT = {}
    CLASS_SETTINGS = {
        tl.CLASS_BOUNDED: {"sqlite_synchronous": "NORMAL", "sqlite_journal_mode": "wal"},
        tl.CLASS_STRICT: {"sqlite_synchronous": "FULL", "sqlite_journal_mode": "wal"},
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

    def cm02_exact(self, b):
        seeds = self.vec.top(b["q"], K, tuple(b["year"]), exact=True)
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

    def cm11(self, b):
        reach = sorted(set(self.graph.reach([b["id"]])) - {b["id"]})
        seeds = self.vec.top(b["q"], K, exact=True, ids=reach)
        by = self.rec.get(seeds)
        return {"seeds": seeds, "rows": [list(by[i]) for i in seeds]}

    def cm12(self, b):
        seeds = self.vec.top(b["q"], data.CM12_K)
        cited = sorted({d for _, d in self.graph.out(seeds)})
        return {"seeds": seeds, "rows": self.rec.by_court(cited)}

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
        """The vector dimension, from the files; the tables are read as streams by each store's own load (`data.iter_record_batches`, `iter_joined`, `iter_edge_batches`), batches of BATCH rows."""
        self.dim = data.source_counts(data_dir)["dim"]


class CmComposedServed(CmComposed, neo4j_server.Neo4jServer):
    """Qdrant and Neo4j as two servers of the test's one container (the image of `composed_image.py`, `one_container`) and SQLite in the driver. Their data is one
    directory (`neo4j` and `qdrant` under it), copied for each run."""

    name = "composed_qdrant_neo4j_sqlite"
    PACKAGES = ("qdrant_client", "neo4j")
    LOCAL_IMAGE = composed_image.tag()  # it changes with the pins, so an older build is never used
    IMAGE = LOCAL_IMAGE
    AUTH = ("neo4j", NEO4J_PASSWORD)
    DATA_DIR = "composeddata"
    qdrant = qdrant_log = None
    BUILD = (LOCAL_IMAGE, "experiments/Dockerfile.composed")
    MODELS = {"vector": "separate product (Qdrant)", "graph": "separate product (Neo4j)", "record": "table row"}
    VECTOR_INDEX = "Qdrant with m 16, ef_construct 100, `indexing_effort` medium ( `indexing_algorithm` auto: PiPNN for segments of 30,000 points or more, read back into the build row), dot distance, a payload index on year"
    GRAPH_INDEX = "Neo4j unique constraint on Paper.id"
    BULK_PATH = (
        "SQLite: `executemany` in one transaction; Qdrant: upsert batches of 5,000 over gRPC, then the payload index and a wait for green; Neo4j: `UNWIND` batches over Bolt "
        "(nodes, then `CITES`), the constraint first"
    )
    SQLITE = "records.sqlite"

    def run_stats(self):
        """The glue fields, and the container's cgroup counters (peak memory, CPU time, bytes moved) as the other served classes report them."""
        return {**super().run_stats(), **tl.PostgresEngine.run_stats(self)}

    def memory_floor_mb(self):
        """Allow room for Qdrant as well as Neo4j in the shared container."""
        return vendor_memory.neo4j_admission_mb(self.name, self.mem_gb)

    def server_env(self):
        heap, cache, _ = vendor_memory.neo4j_memory(self.mem_gb, quarter_cache=True)
        return {
            "NEO4J_AUTH": f"neo4j/{NEO4J_PASSWORD}",
            "NEO4J_server_memory_heap_max__size": heap,
            "NEO4J_server_memory_pagecache_size": cache,
        }

    def _launch(self, data, env):
        """Qdrant first, and once it answers, Neo4j: the order of the image's own entry point (`docker-conf/composed-entrypoint.sh`)."""
        if not one_container.inside():
            raise RuntimeError("the composed stack starts inside the test's one container (`one_container`)")
        storage = os.path.join(data, "qdrant")
        qdrant_env = dict(
            os.environ,
            RUN_MODE="production",  # as the Qdrant image sets it
            QDRANT__STORAGE__STORAGE_PATH=os.path.join(storage, "storage"),
            QDRANT__STORAGE__SNAPSHOTS_PATH=os.path.join(storage, "snapshots"),
            **time_limits.QDRANT_SERVER_ENV,
        )
        if not self.qdrant_log:
            handle, self.qdrant_log = tempfile.mkstemp(prefix="qdrant-", suffix=".log")
            os.close(handle)
        for port in (6333, 6334):
            mongo_server.wait_port_free(port)
        with open(self.qdrant_log, "ab") as log:
            self.qdrant = subprocess.Popen(
                ["/qdrant/qdrant"],
                cwd="/qdrant",
                env=qdrant_env,
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=log,
                preexec_fn=mongo_server._tie_to_caller(),
            )
        deadline = time.time() + 120
        while not self._qdrant_ready():
            if self.qdrant.poll() is not None or time.time() > deadline:
                with open(self.qdrant_log, "rb") as fh:
                    raise RuntimeError("qdrant did not start: " + fh.read()[-400:].decode(errors="replace"))
            time.sleep(0.5)
        super()._launch(os.path.join(data, "neo4j"), env)

    @staticmethod
    def _qdrant_ready():
        cx = http.client.HTTPConnection("127.0.0.1", 6333, timeout=3)
        try:
            cx.request("GET", "/readyz")
            return cx.getresponse().status == 200
        except OSError:
            return False
        finally:
            cx.close()

    def _stop_qdrant(self):
        qdrant, self.qdrant = self.qdrant, None
        if qdrant is not None and not one_container.stop_server(qdrant):
            raise RuntimeError("qdrant did not stop: it was killed")

    def stop_server(self):
        try:
            super().stop_server()
        finally:
            self._stop_qdrant()

    def kill_server(self):
        try:
            return super().kill_server()
        finally:
            self.kill_qdrant()

    def kill_qdrant(self):
        qdrant, self.qdrant = self.qdrant, None
        if qdrant is not None and qdrant.poll() is None:
            one_container.kill_tree(qdrant)

    def _end_lone_qdrant(self):
        """Qdrant without a Neo4j (it had ended, or never started) holds the ports that the next stack needs: end it before they are handed back."""
        if self.server is None or self.server.poll() is not None:
            self.kill_qdrant()

    def close_server(self):
        self._end_lone_qdrant()
        super().close_server()

    def drop_golden(self, golden):
        self._end_lone_qdrant()
        super().drop_golden(golden)

    def _start(self, data):
        self.start_server(data, self.server_env())
        self.graph = Neo4jGraph("127.0.0.1", neo4j_server.PORT)
        self.vec = QdrantVectors("127.0.0.1", 6333, 6334)

    def _resume(self):
        """The stack was stopped for a writable copy and runs again: the graph store gets a driver to the new server."""
        super()._resume()
        if self.graph is not None:
            self.graph.driver.close()
            self.graph.driver = self.driver

    def stack_bytes(self, sqlite_path, data):
        """The footprint of the whole stack: the SQLite file and the data of both servers (Neo4j and Qdrant). When the data cannot be measured the total is None, never a SQLite-only figure."""
        if not os.path.isdir(data):
            return None
        return os.path.getsize(sqlite_path) + surreal_server.apparent_bytes(data)

    def load(self, data_dir, store):
        self.load_inputs(data_dir)
        os.makedirs(store, exist_ok=True)
        golden = self.new_golden(store, "cm_comp_golden")
        path = os.path.join(store, self.SQLITE)
        for suffix in ("", "-wal", "-shm"):
            if os.path.exists(path + suffix):
                os.remove(path + suffix)
        self.rec = Records(path, self.sync_pragma())
        ok = False
        try:
            t_start = time.time()
            self._start(golden)
            container_start_s = time.time() - t_start  # the container start is apart from the clock of the load (#883)
            t0 = time.time()
            memory_peak.stage("data")
            self.rec.load(data.iter_record_batches(data_dir, BATCH))
            memory_peak.stage("data")
            self.vec.load(data.iter_joined(data_dir, BATCH), self.dim)
            memory_peak.stage("data")
            self.graph.load(
                ([r[0] for r in recs] for recs in data.iter_record_batches(data_dir, BATCH)),
                data.iter_edge_batches(data_dir, BATCH),
            )
            build_s = time.time() - t0
            memory_peak.stage("check")
            rows = self.counts()
            qdrant_index = self.vec.index_readback()
            ok = True
        finally:
            self.rec.close()
            self.rec = None
            try:
                self.close(keep=True)
            finally:
                if not ok:
                    self.drop_golden(golden)
        store_bytes = self.stack_bytes(path, golden)
        self.save_store(store, golden, self.IMAGE)
        return {
            "build_s": build_s,
            "container_start_s": container_start_s,
            "rows": rows,
            "store_apparent_bytes": store_bytes,
            "bulk_path": self.BULK_PATH,
            "indexes": self.index_plan(),
            "qdrant_index": qdrant_index,
        }

    def open(self, store, run_dir, writable):
        os.makedirs(run_dir, exist_ok=True)
        dst = os.path.join(run_dir, self.SQLITE)
        tl.pagecache.copyfile(os.path.join(store, self.SQLITE), dst)
        self.run_vol = self.clone_store(store, run_dir)  # out of the page cache before the servers start on it (T6)
        self.path = dst
        self.rec = Records(dst, self.sync_pragma())
        self._start(self.run_vol)
        self._wire()

    # several clients (#1065): each is a process with its own connection to all three stores
    def client_connect(self, writes):
        self.clock = Clock()
        self.rec = Records(self.path, self.sync_pragma())
        self.graph = Neo4jGraph("127.0.0.1", neo4j_server.PORT)
        self.vec = QdrantVectors("127.0.0.1", 6333, 6334)
        self._wire()

    def client_close(self):
        self.graph.driver.close()
        self.rec.close()
        self.vec.qc.close()

    def close(self, keep=False):
        """`keep`: a clean stop of both servers, for the data of a load."""
        if getattr(self, "graph", None) is not None:
            try:
                self.graph.close()
            except Exception:  # noqa: BLE001
                pass
        if getattr(self, "rec", None) is not None:
            self.rec.close()
        self.rec = self.vec = self.graph = None
        self.close_driver()
        if keep:
            self.stop_server()
        else:
            self.close_server()

    @classmethod
    def unavailable_reason(cls):
        why = super().unavailable_reason()
        if why:
            return why
        why = neo4j_server.unavailable_reason(cls.IMAGE)
        if why and "is not present" in why:
            why = (
                f"the image {cls.LOCAL_IMAGE} is not present (build it: python -I experiments/composed_image.py build)"
            )
        return why


CLASSES = (CmComposedServed,)
