"""MongoDB in the time-series lane: the engine class `TsMongoDB` (registered by `time_series_engines.py`, which imports this file at its end; import that, not this file).

What runs
  mongod 9.0.8 from the table lanes' pinned image (`table_engine_mongodb.MONGO_IMAGE`, a digest), a single-node replica set since #547, one container per run on a copy of the loaded data volume, `--cpuset-cpus`
  and `--memory` of the cell, the WiredTiger cache at the vendor's own default proportion of the cap, client `pymongo`. The class is the table lane's (`tm.MongoEngine`) for the
  container, the clone and the close.

How the data is stored
  One time-series collection per measurement (`create_collection(..., timeseries={timeField: "ts", metaField: "tags", granularity: "seconds"})`, the documented form;
  https://www.mongodb.com/docs/manual/core/timeseries/timeseries-procedures/). A point is one document: `ts` the time (a BSON date), `tags` the sub-document of the tags (the host tags
  first, the measurement's own after), the readings as top-level fields (`NumberLong` or double as the data says). The secondary indexes are the lane's two, on every measurement:
  `(tags.hostname, ts)` and `(ts)`, created after the load inside the clock (the documented `createIndexes` on a time-series collection takes the meta field's sub-fields and the time field).

Bulk load (design 3.0, one load path): `mongoimport` (the database tools of the pinned image), one process per measurement, fed with the Extended JSON lines that `bulk_prepare` wrote before
  the clock (a `$date` for `ts`), one insertion worker per core of the cell (at most 8), write concern `{w: 1, j: <class>}`; then the two indexes.

Durability (design 3.0 and 6.6): `bounded` is write concern `{w: 1, j: false}` with `--journalCommitInterval 100`; `strict` is `{w: 1, j: true}`. The write concern is read back from the collection
  handle the writes use and the journal interval from the running server (`getParameter`), never assumed. MongoDB has a relaxed setting and a strict one, so it has the check cell.

Queries: the lane's 15 query types as one aggregation pipeline (or one `find`) each, through pymongo. A bucket is `ts - ts % width` on the epoch milliseconds (`$toLong`), the same arithmetic
  as the SQL text, so the answer needs no date-bin alignment rule. `lastpoint` is `$group` by host with `$top` on `ts`. No query type is `cannot express`. Each answer is checked against the oracle.
"""

import json
import os
import subprocess
import time
import uuid

import time_series_engines as te  # noqa: E402
import table_engines as tl  # noqa: E402
import table_engine_mongodb as tm  # noqa: E402
import mongo_bulk as mb  # noqa: E402

data, bc = te.data, te.bc
DBNAME = "timeseries"
HOST_COL = te.HOST_COL
META = "tags"


def _utc(sec):
    import datetime

    return datetime.datetime.fromtimestamp(int(sec), datetime.timezone.utc)


def _epoch(dt):
    import calendar

    return calendar.timegm(dt.utctimetuple())


def _bucket(width_s):
    """The bucket start in epoch milliseconds: `ts - ts % width`, exact arithmetic on the long."""
    ms = {"$toLong": "$ts"}
    return {"$subtract": [ms, {"$mod": [ms, width_s * 1000]}]}


def pipeline(qid, b, fields):
    """(collection, aggregation pipeline) of one query type for one binding."""
    spec = data.QUERIES[qid]
    kind = spec["kind"]
    mets = list(b.get("metrics", []))
    match = {}
    if "start" in b:
        match["ts"] = {"$gte": _utc(b["start"]), "$lt": _utc(b["end"])}
    if spec["hosts"] != "all" and b.get("hosts"):
        match[f"{META}.{HOST_COL}"] = {"$in": list(b["hosts"])}
    w = spec.get("bucket")
    if kind == "groupby":
        grp = {"_id": _bucket(w), **{f"a{i}": {"$max": f"${m}"} for i, m in enumerate(mets)}}
        return [{"$match": match}, {"$group": grp}, {"$sort": {"_id": 1}}]
    if kind == "double":
        grp = {
            "_id": {"b": _bucket(w), "h": f"${META}.{HOST_COL}"},
            **{f"a{i}": {"$avg": f"${m}"} for i, m in enumerate(mets)},
        }
        return [{"$match": match}, {"$group": grp}, {"$sort": {"_id.b": 1, "_id.h": 1}}]
    if kind == "high":
        match["usage_user"] = {"$gt": spec["threshold"]}
        proj = {"_id": 0, "ts": 1, f"{META}.{HOST_COL}": 1, **{f: 1 for f in fields}}
        return [{"$match": match}, {"$project": proj}]
    if kind == "last":
        out = ["$ts"] + [f"${f}" for f in fields]
        return [
            {"$group": {"_id": f"${META}.{HOST_COL}", "p": {"$top": {"sortBy": {"ts": -1}, "output": out}}}},
            {"$sort": {"_id": 1}},
        ]
    if kind == "toplimit":
        match = {"ts": {"$lt": _utc(b["end"])}}
        grp = {"_id": _bucket(w), "a0": {"$max": f"${mets[0]}"}}
        return [{"$match": match}, {"$group": grp}, {"$sort": {"_id": -1}}, {"$limit": spec["limit"]}]
    raise ValueError(kind)


def rows_of(qid, b, fields, docs):
    """The answer rows (the same shape as the SQL text's) from the documents of `pipeline`."""
    kind = data.QUERIES[qid]["kind"]
    n = len(b.get("metrics", []))
    if kind == "groupby":
        return [(int(d["_id"]) // 1000,) + tuple(d[f"a{i}"] for i in range(n)) for d in docs]
    if kind == "double":
        return [(int(d["_id"]["b"]) // 1000, d["_id"]["h"]) + tuple(d[f"a{i}"] for i in range(n)) for d in docs]
    if kind == "high":
        return [(d[META][HOST_COL], _epoch(d["ts"])) + tuple(d[f] for f in fields) for d in docs]
    if kind == "last":
        return [(d["_id"], _epoch(d["p"][0])) + tuple(d["p"][1:]) for d in docs]
    if kind == "toplimit":
        return [(int(d["_id"]) // 1000, d["a0"]) for d in docs]
    raise ValueError(kind)


class TsMongoDB(te.TsBase, tm.MongoEngine):
    name = "mongodb"
    klass = "served"
    DESIGN_ROW = "mongodb"
    IMAGE = tm.MONGO_IMAGE
    SCAN_CELLS = {
        "double-groupby-1",
        "double-groupby-5",
        "double-groupby-all",
        "high-cpu-all",
        "groupby-orderby-limit",
        "lastpoint",
    }
    BULK_PATH = (
        "`mongoimport` of the pinned image, one process per measurement fed with Extended JSON lines written before the clock, one insertion worker per core (at most 8), "
        "into time-series collections created with the documented `timeseries` options; the two indexes after the load"
    )

    def __init__(self, cpus="0-5", mem_gb=6, durability=bc.DEFAULT_CLASS, **kw):
        super().__init__(cpus, mem_gb, durability, **kw)
        self.cname = self.run_vol = None
        self.ndjson_dir = None

    @classmethod
    def unavailable_reason(cls):
        import importlib.util
        import shutil

        if importlib.util.find_spec("pymongo") is None:
            return "the pymongo package is not installed in this environment"
        if not shutil.which("docker"):
            return "docker is not available"
        r = subprocess.run(["docker", "image", "inspect", cls.IMAGE], capture_output=True, text=True)
        return None if r.returncode == 0 else f"the image {cls.IMAGE} is not present (docker pull it)"

    @property
    def wc(self):
        from pymongo import WriteConcern

        return WriteConcern(w=1, j=(self.durability == tl.CLASS_STRICT))

    def index_plan(self):
        return [
            "every measurement: (tags.hostname, ts) and (ts), created after the load with `createIndexes` inside the clock of the load"
        ]

    def _up(self, volume):
        self._start(volume)
        self.db = self.cl[DBNAME]

    # -- schema and load
    def create_schema(self, schema, with_indexes):
        self.schema = schema
        for m in schema.m:
            self.db.drop_collection(m)
            self.db.create_collection(m, timeseries={"timeField": "ts", "metaField": META, "granularity": "seconds"})
        if with_indexes:
            self.create_indexes(schema)

    def create_indexes(self, schema):
        for m in schema.m:
            self.db[m].create_index([(f"{META}.{HOST_COL}", 1), ("ts", 1)], name=f"ix_{m}_host_time")
            self.db[m].create_index([("ts", 1)], name=f"ix_{m}_time")

    def bulk_prepare(self, prep, run_dir):
        """Write the Extended JSON lines (one file per measurement) before the clock: a `$date` for the time, the tags in a sub-document."""
        t0 = time.perf_counter()
        schema, batches, _ = prep
        os.makedirs(run_dir, exist_ok=True)
        files = {m: open(os.path.join(run_dir, f"{m}.ndjson"), "w") for m in schema.m}
        try:
            for batch in batches:
                for m, rows in batch.items():
                    tags, fields = schema.m[m]
                    nt = len(tags)
                    names = [k for k, _ in fields]
                    out = files[m]
                    for r in rows:
                        doc = {"ts": {"$date": {"$numberLong": str(int(r[nt]) * 1000)}}, META: dict(zip(tags, r[:nt]))}
                        doc.update(zip(names, r[nt + 1 :]))
                        out.write(json.dumps(doc, separators=(",", ":")) + "\n")
        finally:
            for f in files.values():
                f.close()
        self.ndjson_dir = run_dir
        return time.perf_counter() - t0

    def ingest_bulk(self, schema, batches, run_dir):
        mb.import_files(
            self.cname,
            DBNAME,
            {m: os.path.join(self.ndjson_dir, f"{m}.ndjson") for m in schema.m},
            self.cpus,
            self.durability == tl.CLASS_STRICT,
        )
        t0 = time.perf_counter()
        self.create_indexes(schema)
        return {"path": self.BULK_PATH, "batches": len(batches), "index_build_s": time.perf_counter() - t0}

    def counts(self):
        return {m: int(self.db[m].count_documents({})) for m in self.schema.m}

    def state_digests(self):
        out = {}
        for m in self.schema.m:
            tags, fields = self.schema.m[m]
            d = data.TableDigest()
            for doc in self.db[m].find({}, {"_id": 0}):
                row = [doc[META].get(t) for t in tags] + [_epoch(doc["ts"])] + [doc.get(f) for f, _ in fields]
                d.add(tuple(row))
            out[m] = d.to_json()
        return out

    def load(self, data_dir, store):
        os.makedirs(store, exist_ok=True)
        prep = data.prepare_batches(data.files_of(data_dir), 10_000)
        vol = f"ts_mongo_golden_{uuid.uuid4().hex[:8]}"
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, vol)
        tmp = os.path.join(store, "ndjson")
        t0 = time.time()
        ok = False
        try:
            self._up(vol)
            version = self.cl.server_info()["version"]
            self.create_schema(prep[0], with_indexes=False)
            self.bulk_prepare(prep, tmp)
            info = self.ingest(prep)
            counts = self.counts()
            build = time.time() - t0
            self.cl.close()
            self.cl = self.db = None
            self._stop()
            ok = True
        finally:  # a failed load must not leave its container or its volume behind
            import shutil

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
            "volume": vol,
            "bulk_path": info["path"],
            "indexes": self.index_plan(),
            "server_version": version,
        }

    def open(self, store, run_dir, writable):
        self.run_vol = f"ts_mongo_run_{uuid.uuid4().hex[:10]}"
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, self.run_vol)
        if not self.fresh:
            vol = json.load(open(os.path.join(store, "store.json")))["volume"]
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

    # -- durability read-back
    def settings(self):
        """Asked from the running server and a collection handle with the class's write concern, never assumed."""
        wc = self.db.get_collection("readback_probe", write_concern=self.wc).write_concern.document
        return {
            "write_concern_w": wc.get("w"),
            "write_concern_j": wc.get("j"),
            "journalCommitInterval": self.cl.admin.command({"getParameter": 1, "journalCommitInterval": 1})[
                "journalCommitInterval"
            ],
        }

    def expected_settings(self):
        return dict(self.CLASS_SETTINGS[self.durability])

    def durability_readback(self):
        return dict(self.settings(), class_flag=self.class_flag())

    def run_stats(self):
        return {**te.TsBase.run_stats(self), **tm.MongoEngine.run_stats(self)}

    # -- queries
    def sql(self, qid, binding):
        fields = self.cpu_fields()
        docs = list(self.db["cpu"].aggregate(pipeline(qid, binding, fields), allowDiskUse=True))
        return rows_of(qid, binding, fields, docs)

    def is_syntax_error(self, exc):
        return getattr(exc, "code", None) in {2, 9, 40324, 168}


te.ENGINES["mongodb"] = TsMongoDB
te.STUBS.pop("mongodb", None)
