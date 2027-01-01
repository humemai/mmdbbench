"""MongoDB in the cross-model lane: the engine class `CmMongo` (backend `mongodb`; registered by `cross_model_engines.py`, which imports this file at its end), humemai/mmdbbench#335.

What runs
  `dbbench:mongo-search` (`Dockerfile.mongosearch`: mongod 9.0.9 and mongot 1.80.0, both by digest; the adapter smoke builds it), one replica set of one member with access control on (what `mongot` needs, and what
  the multi-document transactions of the lane need), client `pymongo`. Both processes are children of the driver in the test's one container, per run on a copy of the loaded store's directory (`db` and `state`, `mongo_search_common.py`).

The corpus in MongoDB's own form
  `records`: one document per case, `_id` the case id, the fields `title`, `year`, `court`, `cites`, `views`, `valid` and the vector in `embedding` (the record and its vector are one write).
  `edges`: one document `{src, dst}` per citation, indexes `(src, dst)` and `dst` (the in-edges of CM09). `records.year` has an ordinary index.
  The vector step is the documented `$vectorSearch` stage (https://www.mongodb.com/docs/atlas/atlas-vector-search/vector-search-stage/) over a `vectorSearch` search index `vidx` (cosine, the index defaults
  otherwise, no quantization option) with `filter` fields on `year` and `_id` (CM11 searches among the reached cases only), built by `mongot` after the load (the load waits until it is READY); the approximate form asks for 400 candidates. The filtered cell (CM02)
  is the exact form of the same stage (`exact: true` with a `filter` on `year`), which is the exact candidate set the design asks for. The hop is a `$lookup` on `edges`, the two-hop reach a `$graphLookup`
  (`maxDepth` 1). The seeds and the reach of CM04 are one aggregation. CM11 is two requests: the reach, then the exact `$vectorSearch` with a `filter` on `_id`.
  Writes: one multi-document transaction (`start_transaction`, write concern `{w: 1, j: <class>}` at commit) over `records` and `edges`. CM07 first tries the vector search inside the transaction; `$vectorSearch`
  is a stage that `mongot` answers and the server does not allow in a transaction (the cell's `tried` entry holds the refusal the pinned server gives), so the accepted form is the update alone in a transaction after
  the search outside it (`glue`, as on the other engines whose search is a separate process). CM10 injects the failure after the one write of the record and its vector, inside the transaction, which is then aborted.
  A write reaches the search index when `mongot` has applied it from the oplog, after the commit: CM08 ends when the vector search returns the new paper (the poll is part of the operation, as T09 of the text lane). A deleted paper is
  never returned, because the server reads each hit's document by id.

Durability (design 3.0 and 6.6): `bounded` is write concern `{w: 1, j: false}` with `--journalCommitInterval 100`, `strict` is `{w: 1, j: true}`; the write concern of the collection handles and the interval
  (`getParameter`) are read back. MongoDB `$text`, Search and the table classes are one server and one row.
"""

import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
for p_ in (HERE, os.path.join(os.path.dirname(HERE), "table_lanes"), os.path.dirname(HERE)):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import memory_peak  # noqa: E402
import cross_model_data as data  # noqa: E402
import cross_model_effort as ceff  # noqa: E402
import cross_model_engines as ce  # noqa: E402
import mongo_bulk as mb  # noqa: E402
import mongo_search_common as msc  # noqa: E402
import table_engines as tl  # noqa: E402
from vector_lane import index_settings  # noqa: E402

DBNAME = "crossmodel"
INDEX = "vidx"
K = data.K
CANDIDATES = 400  # the breadth of the approximate vector step (`numCandidates`)
VSEARCH = "https://www.mongodb.com/docs/atlas/atlas-vector-search/vector-search-stage/"
FIELDS = {"id": "$_id", "title": "$title", "year": "$year", "court": "$court", "cites": "$cites"}


class CmMongo(ceff.EffortMixin, msc.MongoSearchServer, tl.Engine):
    name = "mongodb"
    EFFORT_KNOB = "numCandidates"
    EFFORT_OPS = (
        "CM01",
        "CM02",
        "CM03",
        "CM04",
        "CM12",
    )  # CM02: the filtered approximate search with the ladder, `exact: true` when no rung reaches the floor
    CM02_EXACT = "cm02_exact"
    EFFORT_DEFAULT = None  # CANDIDATES until `qualify` chooses
    EFFORT_MAX = 10000  # the stage's documented maximum
    klass = "served"
    DESIGN_ROW = "mongodb"
    IMAGE = msc.IMAGE
    BUILD = msc.BUILD
    MODELS = {
        "vector": "separate process (`mongot`, the Search process of the same distribution)",
        "graph": "built in",
        "record": "document",
    }
    KIND = {**ce.READ_KIND, **ce.TXN_KIND, "CM11": "glue"}
    KIND_OF = {"cm07_update_only": "glue"}
    FORMS = {"CM07": ["cm07", "cm07_update_only"]}
    CANNOT = {}
    CLASS_SETTINGS = {
        tl.CLASS_BOUNDED: {
            "write_concern_w": 1,
            "write_concern_j": False,
            "journalCommitInterval": msc.JOURNAL_INTERVAL_MS,
        },
        tl.CLASS_STRICT: {
            "write_concern_w": 1,
            "write_concern_j": True,
            "journalCommitInterval": msc.JOURNAL_INTERVAL_MS,
        },
    }
    BULK_PATH = (
        "`mongoimport` of the pinned image (root user, NDJSON written before the clock, one insertion worker per core, at most 8, write concern {w: 1, j: false}), then the ordinary indexes, "
        "then `createSearchIndexes` for the vector index and the wait until `mongot` reports it READY"
    )
    dim = 0

    def __init__(self, cpus="0-5", mem_gb=6, durability=tl.CLASS_BOUNDED):
        super().__init__(cpus, mem_gb, durability)
        self.cl = self.db = self.rec = self.edges = self.rec_wc = None
        self.run_vol = None

    @classmethod
    def unavailable_reason(cls):
        return msc.unavailable_reason()

    def index_plan(self):
        return [
            "records: primary key on _id (the case id), an ordinary index on year",
            "edges: indexes on (src, dst) and on dst (the in-edges of CM09)",
            f"records.embedding: `vectorSearch` search index (cosine, no quantization, maxEdges 16, numEdgeCandidates 100), filter fields year (CM02) and _id (CM11), one index for every operation, built by mongot after the load; approximate form numCandidates {CANDIDATES}",
        ]

    # -- server
    def _up(self, data):
        self.start_search(data)
        self.db = self.cl[DBNAME]
        self._handles()

    def _handles(self):
        from pymongo import WriteConcern

        wc = WriteConcern(w=1, j=(self.durability == tl.CLASS_STRICT))
        # the handles the cells use carry no write concern of their own (an operation of a transaction takes the one given at commit); `rec_wc` is the handle that carries the class, for the read-back
        self.rec = self.db.get_collection("records")
        self.edges = self.db.get_collection("edges")
        self.rec_wc = self.db.get_collection("records", write_concern=wc)
        self.cx = self.db

    def close(self):
        try:
            if self.cl is not None:
                self.cl.close()
        finally:
            self.cl = self.db = self.rec = self.edges = self.rec_wc = self.cx = None
            self.close_server()

    # -- load and open
    def load(self, data_dir, store):
        os.makedirs(store, exist_ok=True)
        rec, edges, vec = ce.CmBase.load_rows(self, data_dir)
        self.dim = len(vec[0][1])
        vmap = {i: v for i, v in vec}
        files = {"records": os.path.join(store, "records.ndjson"), "edges": os.path.join(store, "edges.ndjson")}
        with open(files["records"], "w") as fh:
            for r in rec:
                fh.write(
                    json.dumps(
                        {
                            "_id": r[0],
                            "title": r[1],
                            "year": r[2],
                            "court": r[3],
                            "cites": r[4],
                            "views": r[5],
                            "valid": r[6],
                            "embedding": [float(x) for x in vmap[r[0]]],
                        },
                        separators=(",", ":"),
                    )
                    + "\n"
                )
        with open(files["edges"], "w") as fh:
            for a, b in edges:
                fh.write(json.dumps({"src": a, "dst": b}, separators=(",", ":")) + "\n")
        golden = self.new_golden(store, "cm_mongosearch_golden")
        ok = False
        try:
            t_start = time.time()
            self._up(golden)
            container_start_s = time.time() - t_start  # the container start is apart from the clock of the load (#883)
            t0 = time.time()
            memory_peak.stage("data")
            version = f"mongodb {self.cl.server_info()['version']} + mongot {msc.mongot_version(self.cl)}"
            mb.import_files(
                DBNAME,
                files,
                self.cpus,
                False,
                auth=("--username", msc.USER, "--password", msc.PASSWORD, "--authenticationDatabase", "admin"),
            )
            t_load = time.time() - t0
            t1 = time.time()
            memory_peak.stage("index")
            self.db["records"].create_index([("year", 1)], name="ix_year")
            self.db["edges"].create_index([("src", 1), ("dst", 1)], name="ix_src_dst")
            self.db["edges"].create_index([("dst", 1)], name="ix_dst")
            msc.create_search_index(
                self.db["records"],
                INDEX,
                {
                    "fields": [
                        {
                            "type": "vector",
                            "path": "embedding",
                            "numDimensions": self.dim,
                            "similarity": "cosine",
                            **index_settings.MONGODB_VECTOR_FIELD,
                        },
                        {"type": "filter", "path": "year"},
                        {"type": "filter", "path": "_id"},  # CM11 searches among the reached cases only
                    ]
                },
                kind="vectorSearch",
            )
            index_s = time.time() - t1
            build_s = time.time() - t0
            memory_peak.stage("check")
            counts = {
                "records": int(self.db["records"].count_documents({})),
                "edges": int(self.db["edges"].count_documents({})),
                "vectors": int(self.db["records"].count_documents({"embedding": {"$exists": True}})),
            }
            if counts != {"records": len(rec), "edges": len(edges), "vectors": len(vec)}:
                raise SystemExit(f"the load lost records: stored {counts}, files {len(rec)} {len(edges)} {len(vec)}")
            size = int(self.db.command("collStats", "records").get("storageSize") or 0) + int(
                self.db.command("collStats", "edges").get("storageSize") or 0
            )
            size += msc.state_bytes(self)
            vector_index = next(iter(self.db["records"].list_search_indexes(INDEX)))["latestDefinition"]
            self.cl.close()
            self.cl = None
            self.stop_server()
            ok = True
        finally:
            for f in files.values():
                if os.path.exists(f):
                    os.remove(f)
            if not ok:
                self.cl = None
                self.drop_golden(golden)
        self.save_store(store, golden, self.IMAGE)
        return {
            "build_s": build_s,
            "container_start_s": container_start_s,
            "load_s": t_load,
            "index_s": index_s,
            "rows": counts,
            "store_apparent_bytes": size,
            "indexes": self.index_plan(),
            "vector_index": vector_index,
            "bulk_path": self.BULK_PATH,
            "server_version": version,
        }

    def open(self, store, run_dir, writable):
        self.run_vol = self.clone_store(store, run_dir)
        self._up(self.run_vol)

    # several clients (#1065): each is a process with its own driver on the server in the test's container
    def client_connect(self, writes):
        import pymongo

        self.cl = pymongo.MongoClient(
            f"mongodb://{msc.USER}:{msc.PASSWORD}@127.0.0.1:{self.port}/?directConnection=true&authSource=admin",
            retryReads=False,
            retryWrites=False,
        )
        self.db = self.cl[DBNAME]
        self._handles()

    def client_close(self):
        self.cl.close()

    # -- the class, read back
    def version(self):
        return f"mongodb {self.cl.server_info()['version']} + mongot {msc.mongot_version(self.cl)} image {self.IMAGE}"

    def settings(self):
        wc = self.rec_wc.write_concern.document
        return {
            "write_concern_w": wc.get("w"),
            "write_concern_j": wc.get("j"),
            "journalCommitInterval": self.cl.admin.command({"getParameter": 1, "journalCommitInterval": 1})[
                "journalCommitInterval"
            ],
        }

    def expected_settings(self):
        return dict(self.CLASS_SETTINGS[self.durability])

    run_stats = tl.PostgresEngine.run_stats

    def is_syntax_error(self, exc):
        return getattr(exc, "code", None) in {2, 9, 40324, 168, 10170, 31082, 5059200}

    # -- the vector step
    def effort_ladder(self):
        return ceff.ef_ladder(CANDIDATES, cap=self.EFFORT_MAX)

    def _read_effort(self):
        return self._vs({"q": [0.0]})["$vectorSearch"][
            "numCandidates"
        ]  # a per-query option: the value in the stage the cells send

    def _vs(self, b, exact=False, filt=False, k=K):
        v = {"index": INDEX, "path": "embedding", "queryVector": [float(x) for x in b["q"]], "limit": k}
        if exact:
            v["exact"] = True
        else:
            v["numCandidates"] = self.effort if self.effort is not None else CANDIDATES
        if filt:
            v["filter"] = {"year": {"$gte": b["year"][0], "$lte": b["year"][1]}}
        return {"$vectorSearch": v}

    @staticmethod
    def _row(d):
        return [d["id"], d["title"], d["year"], d["court"], d["cites"]]

    def cm01(self, b, exact=False, filt=False):
        docs = list(
            self.rec.aggregate(
                [
                    self._vs(b, exact, filt),
                    {"$project": {"_id": 0, **{k: 1 for k in ("title", "year", "court", "cites")}, "id": "$_id"}},
                ]
            )
        )
        rows = [self._row(d) for d in docs]
        return {"seeds": [r[0] for r in rows], "rows": rows}

    def cm02(self, b):
        """The documented filtered approximate search: `$vectorSearch` with `filter` on `year` (a filter field of the index) and `numCandidates` from the ladder."""
        return self.cm01(b, exact=False, filt=True)

    def cm02_exact(self, b):
        return self.cm01(b, exact=True, filt=True)

    def cm03(self, b):
        hop = {
            "$lookup": {
                "from": "edges",
                "let": {"s": "$_id"},
                "pipeline": [
                    {"$match": {"$expr": {"$eq": ["$src", "$$s"]}}},
                    {"$lookup": {"from": "records", "localField": "dst", "foreignField": "_id", "as": "v"}},
                    {"$unwind": "$v"},
                    {"$project": {"_id": 0, "r": ["$v._id", "$v.title", "$v.year", "$v.court", "$v.cites"]}},
                ],
                "as": "hop",
            }
        }
        docs = list(self.rec.aggregate([self._vs(b), {"$project": {"_id": 1}}, hop]))
        return {
            "seeds": sorted(d["_id"] for d in docs),
            "rows": sorted([d["_id"], *h["r"]] for d in docs for h in d["hop"]),
        }

    def cm04(self, b):
        pipe = [
            self._vs(b),
            {"$project": {"_id": 1}},
            {
                "$graphLookup": {
                    "from": "edges",
                    "startWith": "$_id",
                    "connectFromField": "dst",
                    "connectToField": "src",
                    "maxDepth": 1,
                    "as": "e",
                }
            },
            {"$group": {"_id": None, "seeds": {"$push": "$_id"}, "reach": {"$push": "$e.dst"}}},
            {
                "$project": {
                    "_id": 0,
                    "seeds": 1,
                    "reach": {
                        "$reduce": {"input": "$reach", "initialValue": [], "in": {"$setUnion": ["$$value", "$$this"]}}
                    },
                }
            },
            {"$project": {"seeds": 1, "reach": {"$setDifference": ["$reach", "$seeds"]}}},
            {
                "$lookup": {
                    "from": "records",
                    "localField": "reach",
                    "foreignField": "_id",
                    "pipeline": [
                        {"$match": {"year": {"$gte": b["year_min"]}}},
                        {"$sort": {"cites": -1, "_id": 1}},
                        {"$limit": K},
                        {"$project": {"_id": 0, "r": ["$_id", "$title", "$year", "$court", "$cites"]}},
                    ],
                    "as": "rows",
                }
            },
        ]
        res = list(self.rec.aggregate(pipe))
        if not res:
            return {"seeds": [], "rows": []}
        return {"seeds": list(res[0]["seeds"]), "rows": [x["r"] for x in res[0]["rows"]]}

    # -- transactions
    def txn(self, fn):
        from pymongo import WriteConcern

        with self.cl.start_session() as s:
            with s.start_transaction(write_concern=WriteConcern(w=1, j=(self.durability == tl.CLASS_STRICT))):
                return fn(s)

    def cm11(self, b):
        """Two requests: the two-hop reach (`$graphLookup` on `edges`), then the exact `$vectorSearch` filtered to those ids (the stage must be first in its pipeline)."""
        got = list(
            self.rec.aggregate(
                [
                    {"$match": {"_id": b["id"]}},
                    {
                        "$graphLookup": {
                            "from": "edges",
                            "startWith": "$_id",
                            "connectFromField": "dst",
                            "connectToField": "src",
                            "maxDepth": 1,
                            "as": "e",
                        }
                    },
                    {"$project": {"reach": "$e.dst"}},
                ]
            )
        )
        reach = sorted(set(got[0]["reach"]) - {b["id"]}) if got else []
        stage = self._vs(b, exact=True)
        stage["$vectorSearch"]["filter"] = {"_id": {"$in": reach}}
        keep = {k: 1 for k in ("title", "year", "court", "cites")}  # as CM01: no vector comes back
        docs = list(
            self.rec.aggregate(
                [
                    stage,
                    {"$project": {"_id": 0, "id": "$_id", **keep, "s": {"$meta": "vectorSearchScore"}}},
                    {"$sort": {"s": -1, "id": 1}},
                ]
            )
        )
        rows = [self._row(d) for d in docs]
        return {"seeds": [r[0] for r in rows], "rows": rows}

    def cm12(self, b):
        """One aggregation: the vector stage with `limit` 100, `$lookup` of the edges, the set of cited ids, then their records grouped by court."""
        res = list(
            self.rec.aggregate(
                [
                    self._vs(b, k=data.CM12_K),
                    {"$project": {"_id": 1}},
                    {"$lookup": {"from": "edges", "localField": "_id", "foreignField": "src", "as": "e"}},
                    {"$group": {"_id": None, "seeds": {"$push": "$_id"}, "cited": {"$push": "$e.dst"}}},
                    {
                        "$project": {
                            "_id": 0,
                            "seeds": 1,
                            "cited": {
                                "$reduce": {
                                    "input": "$cited",
                                    "initialValue": [],
                                    "in": {"$setUnion": ["$$value", "$$this"]},
                                }
                            },
                        }
                    },
                    {
                        "$lookup": {
                            "from": "records",
                            "localField": "cited",
                            "foreignField": "_id",
                            "pipeline": [
                                {"$group": {"_id": "$court", "n": {"$sum": 1}}},
                                {"$sort": {"n": -1, "_id": 1}},
                            ],
                            "as": "rows",
                        }
                    },
                ]
            )
        )
        if not res:
            return {"seeds": [], "rows": []}
        return {"seeds": list(res[0]["seeds"]), "rows": [[x["_id"], x["n"]] for x in res[0]["rows"]]}

    def cm06(self, b):
        def body(s):
            d = self.rec.find_one({"_id": b["id"]}, session=s)
            refs = sorted(e["dst"] for e in self.edges.find({"src": b["id"]}, {"dst": 1}, session=s))
            self.rec.update_one({"_id": b["id"]}, {"$set": {"views": d["views"] + 1, "valid": 1}}, session=s)
            return {
                "paper": [d["_id"], d["title"], d["year"], d["court"], d["cites"], d["views"], d["valid"]],
                "refs": refs,
            }

        return self.txn(body)

    def _touch(self, s, seeds):
        hop = self.edges.distinct("dst", {"src": {"$in": seeds}}, session=s)
        touched = sorted(set(seeds) | set(hop))
        self.rec.update_many({"_id": {"$in": touched}}, {"$inc": {"views": 1}}, session=s)

    def cm07(self, b):
        def body(s):
            seeds = [d["_id"] for d in self.rec.aggregate([self._vs(b), {"$project": {"_id": 1}}], session=s)]
            self._touch(s, seeds)
            return {"seeds": seeds}

        return self.txn(body)

    def cm07_update_only(self, b):
        seeds = [d["_id"] for d in self.rec.aggregate([self._vs(b), {"$project": {"_id": 1}}])]
        self.txn(lambda s: self._touch(s, seeds))
        return {"seeds": seeds}

    def _doc(self, i, rec, vector):
        return {
            "_id": i,
            "title": rec[0],
            "year": rec[1],
            "court": rec[2],
            "cites": rec[3],
            "views": rec[4],
            "valid": rec[5],
            "embedding": [float(x) for x in vector],
        }

    def cm08(self, b):
        def body(s):
            self.rec.insert_one(self._doc(b["id"], b["record"], b["vector"]), session=s)
            if b["refs"]:
                self.edges.insert_many([{"src": b["id"], "dst": r} for r in b["refs"]], session=s)
            return {}

        out = self.txn(body)
        self._until_searchable(b["id"], b["vector"])
        return out

    def _until_searchable(self, i, vector, cap_s=60):
        """`mongot` applies a committed write to the vector index after the commit (it reads the oplog), so the operation is over when the vector search returns the new paper: the poll is part of the
        operation, as the text lane's T09 does for a text index. An index that never returns it ends the operation with an error."""
        t0 = time.perf_counter()
        while True:
            hits = [d["_id"] for d in self.rec.aggregate([self._vs({"q": vector}), {"$project": {"_id": 1}}])]
            if i in hits:
                return
            if time.perf_counter() - t0 > cap_s:
                raise RuntimeError(
                    f"the inserted paper {i} was not returned by the vector search {cap_s} s after its commit"
                )
            time.sleep(0.01)

    def cm09(self, b):
        def body(s):
            self.edges.delete_many({"$or": [{"src": b["id"]}, {"dst": b["id"]}]}, session=s)
            self.rec.delete_one({"_id": b["id"]}, session=s)
            return {}

        return self.txn(body)

    # -- state
    def state_of(self, ids):
        out = {}
        for i in ids:
            d = self.rec.find_one({"_id": i})
            out[str(i)] = {
                "rec": [d["title"], d["year"], d["court"], d["cites"], d["views"], d["valid"]] if d else None,
                "out": sorted(e["dst"] for e in self.edges.find({"src": i}, {"dst": 1})),
                "in": sorted(e["src"] for e in self.edges.find({"dst": i}, {"src": 1})),
                "vec": bool(d and d.get("embedding")),
            }
        return out

    def totals(self):
        r = list(
            self.rec.aggregate(
                [
                    {
                        "$group": {
                            "_id": None,
                            "n": {"$sum": 1},
                            "v": {"$sum": "$views"},
                            "a": {"$sum": "$valid"},
                            "e": {"$sum": {"$cond": [{"$isArray": "$embedding"}, 1, 0]}},
                        }
                    }
                ]
            )
        )[0]
        return {
            "records": int(r["n"]),
            "edges": int(self.edges.count_documents({})),
            "vectors": int(r["e"]),
            "views_sum": int(r["v"]),
            "valid_sum": int(r["a"]),
        }

    def counts(self):
        t = self.totals()
        return {"records": t["records"], "edges": t["edges"], "vectors": t["vectors"]}

    def state_digests(self):
        out = {}
        specs = (
            (
                "records",
                lambda: (
                    [d["_id"], d["title"], d["year"], d["court"], d["cites"], d["views"], d["valid"]]
                    for d in self.rec.find({}, {"embedding": 0})
                ),
            ),
            ("edges", lambda: ([d["src"], d["dst"]] for d in self.edges.find({}))),
            ("vectors", lambda: (d["_id"] for d in self.rec.find({"embedding": {"$exists": True}}, {"_id": 1}))),
        )
        for m, rows in specs:
            d = data.Digest()
            for r in rows():
                d.add(r)
            out[m] = d.to_json()
        return out

    def trial_atomicity(self, n, id0, dim):
        """CM10. The vector is a field of the record, so the record and its vector are one write: the failure is injected after that one write, inside the transaction, which is then aborted;
        the state is read after. A control commits one whole write."""
        from pymongo import WriteConcern

        torn = 0
        for t in range(n):
            i = id0 + t
            with self.cl.start_session() as s:
                try:
                    with s.start_transaction(write_concern=WriteConcern(w=1, j=False)):
                        self.rec.insert_one(self._doc(i, ["trial", 2000, "scotus", 0, 0, 1], [0.0] * dim), session=s)
                        raise ce.InjectedFailure(f"failure between the record write and the vector write, trial {t}")
                except ce.InjectedFailure:
                    pass
            torn += 1 if self.rec.count_documents({"_id": i}) else 0
        c = id0 + n
        self.txn(
            lambda s: self.rec.insert_one(self._doc(c, ["control", 2000, "scotus", 0, 0, 1], [0.0] * dim), session=s)
        )
        st = self.state_of([c])[str(c)]
        if st["rec"] is None or not st["vec"]:
            raise RuntimeError("the control write of the atomicity trial is not visible: the trial proves nothing")
        return torn


ce.ENGINES["mongodb"] = CmMongo
ce.STUBS.pop("mongodb", None)
