"""ArangoDB in the graph lanes: a served engine (the container the document lanes pin by digest), AQL through `python-arango`, bulk load by the import endpoint.

Graph model: `person` and `message` and `tag` are document collections keyed by the id; `knows` (once per DIRECTION, as the file holds it) and `has_tag` are edge
collections, with the numeric `src`/`dst` (`message`/`tag`) kept on the edge so that the whole-graph cells join on a persistent index. A message holds its
`creator` as an attribute, indexed (there is no HAS_CREATOR edge: ArangoDB's own idiom for a many-to-one reference is an attribute, and a cell that counts messages per
person reads that index). Indexes after the load: `knows(src, dst)`, `message(creator)`, `has_tag(message)`; the edge index on `_from` and `_to` is automatic.

Forms: `aql` is the one text per cell. G03 first tries the engine's own `SHORTEST_PATH` (a path longer than 8 hops is -1, as for every engine), then the bounded
breadth-first traversal as a rewrite. A traversal that has to count distinct vertices uses `uniqueVertices: "global"` with `order: "bfs"` (the documented way to ask
for each vertex once at its shortest distance).

Analytics option (#272): ArangoDB 3.12 has none to switch (Pregel was removed in 3.12: `graph_options.py` cites the page); the row says `default`.
Durability: the write cells (#896) run with `waitForSync=false` on the collections (`bounded`) and the check cell with `waitForSync=true` (`strict`), read back with `rocksdb.sync-interval` from the server.
"""

import json
import os

import subprocess
import sys
import time
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
DOC = os.path.join(os.path.dirname(HERE), "document_lanes")
TL = os.path.join(os.path.dirname(HERE), "table_lanes")
for p_ in (HERE, DOC, TL, os.path.dirname(HERE)):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import memory_peak  # noqa: E402
import bounded_class as bc  # noqa: E402

import graph_base  # noqa: E402
import graph_data as data  # noqa: E402
import table_engines as tl  # noqa: E402
import hostjob  # noqa: E402
import arango_common  # noqa: E402
from document_engine_arangodb import ARANGO_IMAGE, PASSWORD, SYNTAX_ERRORS, cpu_count  # noqa: E402

DBNAME = "graph"
BATCH = 5000
DEPTH = data.MAX_DEPTH
WRITTEN = ("person", "message", "knows", "has_tag")  # the collections the write cells change
TRAVERSE = 'OPTIONS {uniqueVertices: "global", order: "bfs"}'

AQL = {
    "G01": "FOR v, e IN 1..1 OUTBOUND @s knows SORT e.since DESC, v.id RETURN [v.id, e.since]",
    "G02": (
        f"FOR v, e, p IN 1..3 OUTBOUND @s knows {TRAVERSE} FILTER v.first_name == @name AND v.id != @pid "
        "COLLECT id = v.id AGGREGATE d = MIN(LENGTH(p.edges)) SORT d, id LIMIT 20 RETURN [id, d]"
    ),
    "G03": (
        f"FOR v, e, p IN 1..{DEPTH} OUTBOUND @s knows {TRAVERSE} FILTER v._id == @t LIMIT 1 RETURN LENGTH(p.edges)"
    ),
    "G04": f"FOR v IN 1..4 OUTBOUND @s knows {TRAVERSE} FILTER v.id != @pid COLLECT WITH COUNT INTO n RETURN n",
    "G05": (
        "FOR f IN 1..1 OUTBOUND @s knows LET c = LENGTH(FOR m IN message FILTER m.creator == f.id RETURN 1) SORT c DESC, f.id LIMIT 10 RETURN [f.id, c]"
    ),
    "G06": (
        "FOR e1 IN knows FILTER e1.src < e1.dst FOR e2 IN knows FILTER e2.src == e1.dst AND e2.src < e2.dst "
        "FOR e3 IN knows FILTER e3.src == e1.src AND e3.dst == e2.dst COLLECT WITH COUNT INTO n RETURN n"
    ),
    "G07": "FOR e1 IN knows FOR e2 IN knows FILTER e2.src == e1.dst AND e1.src != e2.dst COLLECT WITH COUNT INTO n RETURN n",
    "G08": (
        "FOR a IN has_tag FOR b IN has_tag FILTER b.message == a.message AND a.tag < b.tag COLLECT t1 = a.tag, t2 = b.tag WITH COUNT INTO c "
        "SORT c DESC, t1, t2 LIMIT 10 RETURN [t1, t2, c]"
    ),
    "G09": (
        "FOR p IN person LET c = LENGTH(FOR m IN message FILTER m.creator == p.id RETURN 1) COLLECT city = p.city AGGREGATE persons = COUNT(1), msgs = SUM(c) "
        "SORT city RETURN [city, persons, msgs]"
    ),
}


def aql_binds(qid, binding):
    if qid == "G02":
        return {"s": f"person/{binding[0]}", "name": binding[1], "pid": binding[0]}
    if qid == "G03":
        return {"s": f"person/{binding[0]}", "t": f"person/{binding[1]}"}
    if qid == "G04":
        return {"s": f"person/{binding[0]}", "pid": binding[0]}
    if qid in ("G01", "G05"):
        return {"s": f"person/{binding[0]}"}
    return {}


def _sh(*args, check=True):
    r = subprocess.run(list(args), capture_output=True, text=True)
    if check and r.returncode:
        raise RuntimeError(f"{args[1]} failed: {r.stderr.strip()[:300]}")
    return r


class GraphArangoDB(graph_base.GraphBase, tl.Engine):
    name = "arangodb"
    klass = "served"
    ph = "@"
    DESIGN_ROW = "arangodb"
    ANALYTICS_KEY = "arangodb"
    FORMS = {**{q: ["aql"] for q in AQL}, "G03": ["aql_shortest", "aql"]}
    SCAN_CELLS = set()
    WRITTEN = WRITTEN
    BULK_PATH = "`POST /_api/import` (the endpoint `arangoimport` uses) through `import_bulk`, batches of 5,000, `waitForSync=false`, indexes after the load"
    CLASS_SETTINGS = {
        bc.BOUNDED: {"waitForSync": {c: False for c in WRITTEN}},
        bc.STRICT: {"waitForSync": {c: True for c in WRITTEN}},
    }

    def __init__(self, cpus="0-5", mem_gb=6, durability=bc.DEFAULT_CLASS, **kw):
        super().__init__(cpus, mem_gb, durability=durability, **kw)
        self.cname = self.run_vol = self.db = None

    # -- container
    def _start(self, volume):
        cname = f"gl-arango-{uuid.uuid4().hex[:10]}"
        self.cname = cname
        env = [
            "-e",
            f"ARANGO_ROOT_PASSWORD={PASSWORD}",
            *arango_common.env_flags(cpu_count(self.cpus), self.mem_gb),
        ]
        _sh(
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
            *env,
            "-v",
            f"{volume}:/var/lib/arangodb3",
            "-p",
            "127.0.0.1::8529",
            ARANGO_IMAGE,
            "arangod",
            "--server.options-api",
            "admin",
            *arango_common.pool_flags(tl.cores_of(self.cpus)),
        )
        port = int(_sh("docker", "port", cname, "8529/tcp").stdout.split(":")[-1].strip())
        from arango import ArangoClient

        client = ArangoClient(hosts=f"http://127.0.0.1:{port}", request_timeout=None)
        deadline = time.time() + 600
        while True:
            try:
                self.sysdb = client.db("_system", username="root", password=PASSWORD, verify=True)
                self.client = client
                return
            except Exception:
                if time.time() > deadline:
                    raise RuntimeError(
                        "arangodb did not start: "
                        + _sh("docker", "logs", "--tail", "5", cname, check=False).stderr[-300:]
                    )
                time.sleep(0.5)

    def _stop(self):
        if self.cname:
            _sh("docker", "stop", "-t", "120", self.cname, check=False)
            tl.remove_container(self.cname, check=False)
            self.cname = None

    def close(self):
        self._stop()
        if self.run_vol:
            _sh("docker", "volume", "rm", "-f", self.run_vol, check=False)
            self.run_vol = None
        self.db = None

    # -- load and open
    def index_plan(self):
        return [
            "knows(src, dst) persistent",
            "message(creator) persistent",
            "has_tag(message) persistent",
            "the edge index on _from and _to (automatic)",
        ]

    def read_input(self, data_dir):
        return data.read_tables(data_dir)

    def fill(self, db, tables):
        """The collections, the documents and the indexes."""
        for c in ("person", "message", "tag"):
            db.create_collection(c, sync=False)
        for c in ("knows", "has_tag"):
            db.create_collection(c, edge=True, sync=False)
        docs = {
            "person": [{"_key": str(i), "id": i, "first_name": f, "city": c} for i, f, c in tables["person"]],
            "message": [{"_key": str(i), "id": i, "creator": c} for i, c in tables["message"]],
            "tag": [{"_key": str(i), "id": i} for (i,) in tables["tag"]],
            "knows": [
                {"_from": f"person/{a}", "_to": f"person/{b}", "src": a, "dst": b, "since": s}
                for a, b, s in tables["knows"]
            ],
            "has_tag": [
                {"_from": f"message/{m}", "_to": f"tag/{t}", "message": m, "tag": t} for m, t in tables["has_tag"]
            ],
        }
        for c, rows in docs.items():
            col = db.collection(c)
            for i in range(0, len(rows), BATCH):
                r = col.import_bulk(rows[i : i + BATCH], halt_on_error=True, details=False, sync=False)
                if r.get("errors") or r.get("created") != len(rows[i : i + BATCH]):
                    raise RuntimeError(f"the import into {c} answered {r}")
        memory_peak.stage("index")
        db.collection("knows").add_persistent_index(fields=["src", "dst"], name="ix_knows")
        db.collection("message").add_persistent_index(fields=["creator"], name="ix_creator")
        db.collection("has_tag").add_persistent_index(fields=["message"], name="ix_hastag")

    def stored_counts(self, db):
        return {t: db.collection(t).count() for t in data.TABLES}

    def load(self, data_dir, store):
        os.makedirs(store, exist_ok=True)
        vol = f"gl_arango_golden_{uuid.uuid4().hex[:8]}"
        _sh("docker", "volume", "create", "--label", tl.LABEL, "--label", tl.RUN_LABEL, vol)
        tables = self.read_input(data_dir)
        t_start = time.time()
        self._start(vol)
        container_start_s = time.time() - t_start  # the container start is apart from the clock of the load (#883)
        t0 = time.time()
        memory_peak.stage("data")
        try:
            self.sysdb.create_database(DBNAME)
            db = self.client.db(DBNAME, username="root", password=PASSWORD, verify=True)
            self.fill(db, tables)
            build_s = (
                time.time() - t0
            )  # the load clock ends when the queries are allowed (indexes built); the counts are a check
            memory_peak.stage("check")
            counts = self.stored_counts(db)
        finally:
            self._stop()
        with open(os.path.join(store, "store.json"), "w") as fh:
            json.dump({"volume": vol, "image": ARANGO_IMAGE}, fh)
        return {
            "build_s": build_s,
            "container_start_s": container_start_s,
            "rows": counts,
            "bulk_path": self.BULK_PATH,
            "indexes": self.index_plan(),
            "volume": vol,
        }

    def open(self, store, run_dir, writable):
        vol = json.load(open(os.path.join(store, "store.json")))["volume"]
        self.run_vol = f"gl_arango_run_{uuid.uuid4().hex[:10]}"
        _sh("docker", "volume", "create", "--label", tl.LABEL, "--label", tl.RUN_LABEL, self.run_vol)
        _sh(
            "docker",
            "run",
            *tl.JOB_LABEL,
            "--rm",
            *tl.memory_flags(tl.docker_memory(self.mem_gb)),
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
            ARANGO_IMAGE,
            "-a",
            "/from/.",
            "/to/",
        )
        tl.pagecache.DROPS.evict_volume(
            "run volume", self.run_vol
        )  # T6: the copy leaves the cache before the server starts on it
        self._start(self.run_vol)
        self.db = self.client.db(DBNAME, username="root", password=PASSWORD, verify=True)
        self.cx = self.db
        if self.durability == bc.STRICT:
            for c in (
                self.WRITTEN
            ):  # the property of the collection: the server syncs the write-ahead log before it answers a write
                self.db.collection(c).configure(sync=True)

    # -- reads
    def counts(self):
        return {t: self.db.collection(t).count() for t in data.TABLES}

    def version(self):
        return f"arangodb {self.db.version()} image {ARANGO_IMAGE.split('@')[-1][:19]}"

    def settings(self):
        out = {"waitForSync": {c: self.db.collection(c).properties().get("sync") for c in self.WRITTEN}}
        out["OMP_NUM_THREADS"] = arango_common.server_env(cpu_count(self.cpus))["OMP_NUM_THREADS"]
        try:
            opts = self.sysdb.options() if hasattr(self.sysdb, "options") else {}
            out["rocksdb.sync-interval"] = opts.get("rocksdb.sync-interval")
            out["server.maximal-threads"] = opts.get("server.maximal-threads")
            out["server.io-threads"] = opts.get("server.io-threads")
        except Exception as e:  # noqa: BLE001
            out["rocksdb.sync-interval"] = f"unreadable: {type(e).__name__}"
        return out

    def is_syntax_error(self, exc):
        return getattr(exc, "error_code", None) in SYNTAX_ERRORS

    def _run(self, qid, binding):
        return list(self.db.aql.execute(AQL[qid], bind_vars=aql_binds(qid, binding), batch_size=10000))

    def aql(self, qid, binding):
        rows = self._run(qid, binding)
        if qid == "G03":
            return [(int(rows[0]) if rows else -1,)] if binding[0] != binding[1] else [(0,)]
        if qid in ("G04", "G06", "G07"):
            return [(int(rows[0]),)]
        return [tuple(int(v) for v in r) for r in rows]

    # -- the write cells (#896): one AQL query per operation, which is one transaction (https://docs.arango.ai/arangodb/3.12/aql/high-level-operations/upsert/ and the insert, update and remove pages)
    def _aql(self, text, **binds):
        return list(self.db.aql.execute(text, bind_vars=binds))

    def w_add(self, op):
        self._aql(
            "LET m = (INSERT {_key: TO_STRING(@m), id: @m, creator: @creator} INTO message) "
            'FOR t IN @tags INSERT {_from: CONCAT("message/", @m), _to: CONCAT("tag/", t), message: @m, tag: t} INTO has_tag',
            **op,
        )

    def w_upsert(self, op):
        self._aql(
            "UPSERT {_key: @key} INSERT {_key: @key, id: @id, first_name: @first_name, city: @city} "
            "UPDATE {first_name: @first_name, city: @city} IN person",
            key=str(op["id"]),
            **op,
        )

    def w_update(self, op):
        self._aql(
            "LET p = (UPDATE @key WITH {city: @city} IN person) "
            "FOR e IN knows FILTER (e._from == @s AND e._to == @t) OR (e._from == @t AND e._to == @s) UPDATE e WITH {since: @since} IN knows",
            key=str(op["a"]),
            city=op["city"],
            since=op["since"],
            s=f"person/{op['a']}",
            t=f"person/{op['b']}",
        )

    def w_unfriend(self, op):
        self._aql(
            "FOR e IN knows FILTER (e._from == @s AND e._to == @t) OR (e._from == @t AND e._to == @s) REMOVE e IN knows",
            s=f"person/{op['a']}",
            t=f"person/{op['b']}",
        )

    def w_delete(self, op):
        self._aql(
            "LET ids = (FOR m IN message FILTER m.creator == @p RETURN m.id) "
            "LET t = (FOR h IN has_tag FILTER h.message IN ids REMOVE h IN has_tag) "
            "LET m = (FOR i IN ids REMOVE TO_STRING(i) IN message) "
            "LET e = (FOR k IN knows FILTER k._from == @s OR k._to == @s REMOVE k IN knows) "
            "REMOVE @key IN person",
            p=op["p"],
            key=str(op["p"]),
            s=f"person/{op['p']}",
        )

    def r_person(self, p):
        return self._aql("FOR p IN person FILTER p._key == @k RETURN [p.first_name, p.city]", k=str(p))

    def r_edge(self, a, b):
        return self._aql(
            "FOR e IN knows FILTER e._from == @s AND e._to == @t RETURN e.since", s=f"person/{a}", t=f"person/{b}"
        )

    def r_message(self, m):
        creators = self._aql("FOR x IN message FILTER x._key == @k RETURN x.creator", k=str(m))
        return len(creators), creators, self._aql("FOR h IN has_tag FILTER h.message == @m RETURN h.tag", m=m)

    def aql_shortest(self, qid, binding):
        a, b = binding
        if a == b:
            return [(0,)]
        rows = list(
            self.db.aql.execute(
                "FOR v IN OUTBOUND SHORTEST_PATH @s TO @t knows RETURN v._id",
                bind_vars={"s": f"person/{a}", "t": f"person/{b}"},
            )
        )
        n = len(rows) - 1 if rows else -1
        return [(n if 0 <= n <= DEPTH else -1,)]


CLASSES = (GraphArangoDB,)
