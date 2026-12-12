"""MongoDB in the graph lanes: a served engine (the table lanes' pinned mongod 9.0.8 image, a single-node replica set since #547), aggregation pipelines through `pymongo`, bulk load by `mongoimport` (humemai/mmdbbench#330).

Graph model: MongoDB has no graph type. The five tables of the lane are five collections in the database `graph`: `person` (`id`, `first_name`, `city`), `message` (`id`, `creator`), `tag` (`id`),
`knows` (`src`, `dst`, `since`, once per DIRECTION, as the file holds it) and `has_tag` (`message`, `tag`). An edge is a document of its own, which is what `$graphLookup` walks
(`connectFromField: dst`, `connectToField: src` on `knows`). Indexes after the load: `person(id)` unique, `knows(src, dst)`, `message(creator)`, `has_tag(message)`.

Forms: `mql` is the one aggregation per cell. A hop (G01) is a `$match` on the edge collection, a variable-length reach (G02, G03, G04) is `$graphLookup` with `maxDepth` and `depthField`
(https://www.mongodb.com/docs/manual/reference/operator/aggregation/graphLookup/), the joins of G05 to G09 are `$lookup`. G03 (shortest distance, at most 8 hops, -1 when there is none) is the
smallest `depthField` at which the target is reached; `$graphLookup` has no path form, so no cell is `cannot express`. `$graphLookup` holds its result in memory under the 100 MB limit of a
stage and does not spill to disk (the page above): a reach too large for it ends as an `error` of the cell with the server's message, never as a changed form.

Bulk load: `mongoimport` of the pinned image, one process per collection, NDJSON written before the clock, write concern `{w: 1, j: false}`, then the indexes (`mongo_bulk.py`).
Durability (design 3.0 and 6.6): the cells of this first cut read, so the class is `-`; the settings follow the engine's `bounded` row all the same, set explicitly: write concern `{w: 1, j: false}`
on the collection handles and `--journalCommitInterval 100`, read back from the collection handle and from the server (`getParameter`). `strict` is `{w: 1, j: true}`.
Analytics option (#272): `graph_options.py` (`mongodb` row).
"""

import json
import os
import shutil
import subprocess
import sys
import time
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
TL = os.path.join(os.path.dirname(HERE), "table_lanes")
for p_ in (HERE, TL, os.path.dirname(HERE)):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import bounded_class as bc  # noqa: E402

import graph_base  # noqa: E402
import graph_data as data  # noqa: E402
import mongo_bulk as mb  # noqa: E402
import table_engine_mongodb as tm  # noqa: E402
import table_engines as tl  # noqa: E402

DBNAME = "graph"
DEPTH = data.MAX_DEPTH
GL = "https://www.mongodb.com/docs/manual/reference/operator/aggregation/graphLookup/"


def reach(depth, start_field="id"):
    """The `$graphLookup` stage over `knows` from a person: `as: e` holds the edges walked, `e.d` the number of hops before it (0 for an edge out of the start)."""
    return {
        "$graphLookup": {
            "from": "knows",
            "startWith": f"${start_field}",
            "connectFromField": "dst",
            "connectToField": "src",
            "maxDepth": depth - 1,
            "depthField": "d",
            "as": "e",
        }
    }


def pipeline(qid, b):
    """(collection, pipeline) of one cell for one binding."""
    if qid == "G01":
        return "knows", [
            {"$match": {"src": b[0]}},
            {"$project": {"_id": 0, "a": "$dst", "b": "$since"}},
            {"$sort": {"b": -1, "a": 1}},
        ]
    if qid == "G02":
        return "person", [
            {"$match": {"id": b[0]}},
            reach(3),
            {"$unwind": "$e"},
            {"$group": {"_id": "$e.dst", "dist": {"$min": {"$add": ["$e.d", 1]}}}},
            {"$match": {"_id": {"$ne": b[0]}}},
            {"$lookup": {"from": "person", "localField": "_id", "foreignField": "id", "as": "p"}},
            {"$match": {"p.first_name": b[1]}},
            {"$sort": {"dist": 1, "_id": 1}},
            {"$limit": 20},
            {"$project": {"_id": 0, "a": "$_id", "b": "$dist"}},
        ]
    if qid == "G03":
        return "person", [
            {"$match": {"id": b[0]}},
            reach(DEPTH),
            {"$unwind": "$e"},
            {"$match": {"e.dst": b[1]}},
            {"$group": {"_id": None, "a": {"$min": {"$add": ["$e.d", 1]}}}},
            {"$project": {"_id": 0, "a": 1}},
        ]
    if qid == "G04":
        return "person", [
            {"$match": {"id": b[0]}},
            reach(4),
            {"$unwind": "$e"},
            {"$group": {"_id": "$e.dst"}},
            {"$match": {"_id": {"$ne": b[0]}}},
            {"$count": "a"},
        ]
    if qid == "G05":
        return "knows", [
            {"$match": {"src": b[0]}},
            {"$lookup": {"from": "message", "localField": "dst", "foreignField": "creator", "as": "m"}},
            {"$project": {"_id": 0, "a": "$dst", "b": {"$size": "$m"}}},
            {"$sort": {"b": -1, "a": 1}},
            {"$limit": 10},
        ]
    if qid == "G06":
        return "knows", [
            {"$match": {"$expr": {"$lt": ["$src", "$dst"]}}},
            {"$lookup": {"from": "knows", "localField": "dst", "foreignField": "src", "as": "b"}},
            {"$unwind": "$b"},
            {"$match": {"$expr": {"$lt": ["$b.src", "$b.dst"]}}},
            {
                "$lookup": {
                    "from": "knows",
                    "let": {"s": "$src", "t": "$b.dst"},
                    "pipeline": [
                        {"$match": {"$expr": {"$and": [{"$eq": ["$src", "$$s"]}, {"$eq": ["$dst", "$$t"]}]}}},
                        {"$project": {"_id": 1}},
                    ],
                    "as": "c",
                }
            },
            {"$group": {"_id": None, "a": {"$sum": {"$size": "$c"}}}},
            {"$project": {"_id": 0, "a": 1}},
        ]
    if qid == "G07":
        return "knows", [
            {"$lookup": {"from": "knows", "localField": "dst", "foreignField": "src", "as": "b"}},
            {"$project": {"n": {"$size": {"$filter": {"input": "$b", "cond": {"$ne": ["$$this.dst", "$src"]}}}}}},
            {"$group": {"_id": None, "a": {"$sum": "$n"}}},
            {"$project": {"_id": 0, "a": 1}},
        ]
    if qid == "G08":
        return "has_tag", [
            {"$lookup": {"from": "has_tag", "localField": "message", "foreignField": "message", "as": "o"}},
            {"$unwind": "$o"},
            {"$match": {"$expr": {"$lt": ["$tag", "$o.tag"]}}},
            {"$group": {"_id": {"x": "$tag", "y": "$o.tag"}, "c": {"$sum": 1}}},
            {"$sort": {"c": -1, "_id.x": 1, "_id.y": 1}},
            {"$limit": 10},
            {"$project": {"_id": 0, "a": "$_id.x", "b": "$_id.y", "c": "$c"}},
        ]
    if qid == "G09":
        return "person", [
            {"$lookup": {"from": "message", "localField": "id", "foreignField": "creator", "as": "m"}},
            {"$group": {"_id": "$city", "persons": {"$sum": 1}, "msgs": {"$sum": {"$size": "$m"}}}},
            {"$sort": {"_id": 1}},
            {"$project": {"_id": 0, "a": "$_id", "b": "$persons", "c": "$msgs"}},
        ]
    raise KeyError(qid)


def rows_of(qid, docs):
    """The answer rows (tuples of integers, the lane's shape) from the documents of `pipeline`."""
    if qid in ("G04", "G06", "G07"):
        return [(int(docs[0]["a"]) if docs else 0,)]
    if qid == "G03":
        return [(int(docs[0]["a"]) if docs else -1,)]
    return [tuple(int(d[k]) for k in ("a", "b", "c") if k in d) for d in docs]


class GraphMongoDB(graph_base.GraphBase, tl.Engine):
    name = "mongodb"
    klass = "served"
    DESIGN_ROW = "mongodb"
    ANALYTICS_KEY = "mongodb"
    IMAGE = tm.MONGO_IMAGE
    FORMS = {}
    SCAN_CELLS = {"G06", "G07", "G08", "G09"}
    BULK_PATH = (
        "`mongoimport` of the pinned image, one process per collection fed with NDJSON written before the clock, one insertion worker per core (at most 8), "
        "write concern {w: 1, j: false}; the indexes after the load"
    )
    CLASS_SETTINGS = tm.MongoEngine.CLASS_SETTINGS
    REPLSET = (
        tm.MongoEngine.REPLSET
    )  # `tm.MongoEngine._start` (called from `_up`) starts a one-member replica set and reads these two from `self`
    _initiate = tm.MongoEngine._initiate
    INDEXES = [
        ("person", [("id", 1)], {"unique": True, "name": "ix_person_id"}),
        ("knows", [("src", 1), ("dst", 1)], {"name": "ix_knows"}),
        ("message", [("creator", 1)], {"name": "ix_creator"}),
        ("has_tag", [("message", 1)], {"name": "ix_hastag"}),
    ]

    def __init__(self, cpus="0-5", mem_gb=6, durability=bc.DEFAULT_CLASS, **kw):
        super().__init__(cpus, mem_gb, durability=durability, **kw)
        self.cname = self.run_vol = self.cl = self.db = None

    @classmethod
    def unavailable_reason(cls):
        import importlib.util

        if importlib.util.find_spec("pymongo") is None:
            return "the pymongo package is not installed in this environment"
        if not shutil.which("docker"):
            return "docker is not available"
        r = subprocess.run(["docker", "image", "inspect", cls.IMAGE], capture_output=True, text=True)
        return None if r.returncode == 0 else f"the image {cls.IMAGE} is not present (docker pull it)"

    def index_plan(self):
        return [
            "person(id) unique",
            "knows(src, dst), which `$graphLookup` walks through `connectToField: src`",
            "message(creator)",
            "has_tag(message)",
            "created after the load, inside the clock of the load",
        ]

    # -- container (the table lane's start, in this lane's database)
    def _up(self, volume):
        tm.MongoEngine._start(self, volume)
        self.db = self.cl[DBNAME]

    def _stop(self):
        tl._sh("docker", "stop", "-t", "300", self.cname, check=False)
        tl._sh("docker", "rm", "-f", "-v", self.cname, check=False)

    def close(self):
        try:
            if self.cl:
                self.cl.close()
        finally:
            self.cl = self.db = self.cx = None
            if self.cname:
                tl._sh("docker", "rm", "-f", "-v", self.cname, check=False)
            if self.run_vol:
                tl._sh("docker", "volume", "rm", "-f", self.run_vol, check=False)
                self.run_vol = None

    # -- load and open
    def load(self, data_dir, store):
        os.makedirs(store, exist_ok=True)
        tables = data.read_tables(data_dir)
        tmp = os.path.join(store, "ndjson")
        os.makedirs(tmp, exist_ok=True)
        files = {}
        for t, rows in tables.items():
            files[t] = os.path.join(tmp, t + ".ndjson")
            with open(files[t], "w") as fh:
                for r in rows:
                    fh.write(json.dumps(dict(zip(data.TABLES[t], r)), separators=(",", ":")) + "\n")
        vol = f"gl_mongo_golden_{uuid.uuid4().hex[:8]}"
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, vol)
        t0 = time.time()
        ok = False
        try:
            self._up(vol)
            version = self.cl.server_info()["version"]
            mb.import_files(self.cname, DBNAME, files, self.cpus, False)
            for coll, keys, opts in self.INDEXES:
                self.db[coll].create_index(keys, **opts)
            counts = {t: int(self.db[t].count_documents({})) for t in data.TABLES}
            build = time.time() - t0
            self.cl.close()
            self.cl = self.db = None
            self._stop()
            ok = True
        finally:  # a failed load must not leave its container or its volume behind
            shutil.rmtree(tmp, ignore_errors=True)
            if not ok:
                self.cl = self.db = None
                tl._sh("docker", "rm", "-f", "-v", self.cname or "none", check=False)
                tl._sh("docker", "volume", "rm", "-f", vol, check=False)
        with open(os.path.join(store, "store.json"), "w") as fh:
            json.dump({"volume": vol, "image": self.IMAGE}, fh)
        return {
            "build_s": build,
            "rows": counts,
            "store_bytes": None,
            "bulk_path": self.BULK_PATH,
            "indexes": self.index_plan(),
            "volume": vol,
            "server_version": version,
        }

    def open(self, store, run_dir, writable):
        vol = json.load(open(os.path.join(store, "store.json")))["volume"]
        self.run_vol = f"gl_mongo_run_{uuid.uuid4().hex[:10]}"
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, self.run_vol)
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
            raise RuntimeError("clone failed: " + r.stderr.strip()[:300])
        self._up(self.run_vol)
        self.cx = self.db

    # -- reads
    def counts(self):
        return {t: int(self.db[t].count_documents({})) for t in data.TABLES}

    def version(self):
        return "mongodb " + self.cl.server_info()["version"] + " image " + self.IMAGE.split("@")[-1][:19]

    def settings(self):
        """Asked from the running server and a collection handle with the class's write concern, never assumed."""
        from pymongo import WriteConcern

        wc = self.db.get_collection(
            "readback_probe", write_concern=WriteConcern(w=1, j=(self.durability == bc.STRICT))
        ).write_concern.document
        return {
            "write_concern_w": wc.get("w"),
            "write_concern_j": wc.get("j"),
            "journalCommitInterval": self.cl.admin.command({"getParameter": 1, "journalCommitInterval": 1})[
                "journalCommitInterval"
            ],
        }

    def expected_settings(self):
        return dict(self.CLASS_SETTINGS[self.durability])

    run_stats_container = tl.PostgresEngine.run_stats

    def run_stats(self):
        return {**graph_base.GraphBase.run_stats(self), **self.run_stats_container()}

    def is_syntax_error(self, exc):
        return getattr(exc, "code", None) in {2, 9, 40324, 168}

    def mql(self, qid, binding):
        if qid == "G03" and binding[0] == binding[1]:
            return [(0,)]
        coll, pipe = pipeline(qid, binding)
        return rows_of(qid, list(self.db[coll].aggregate(pipe, allowDiskUse=True)))


CLASSES = (GraphMongoDB,)
