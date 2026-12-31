"""MongoDB in the document lanes: the engine class `DocMongoDB` (registered by `document_engines.py`, which imports this file at its end).

Import `document_engines`, not this file: the registry imports this module after `DocBase` exists, and this module takes `DocBase` from the registry.

What runs
  mongod 9.0.9 from the pinned image `mongo@sha256:d1abe5d5...` (COMPARATORS.md), one container per run, started from a copy of the loaded data volume (the clone of the
  PostgreSQL class), `--cpuset-cpus` and `--memory` of the cell, client `pymongo`. No access control (the harness's document arm of every earlier lane runs the same way);
  the container's port is published on 127.0.0.1 only. A single-node replica set (`--replSet rs0`, initiated once at the load), because the capability probe of a multi-document
  transaction needs one (MongoDB refuses a transaction on a standalone server); the oplog is capped at 1,024 MB (`--oplogSize`) so that the copy of a loaded volume is the data
  and not the data twice. The replica set costs one oplog write per commit, and every engine's journal or log is on the same footing (the durability audit ran this deployment).

How the works are stored
  One collection `works` in the database `works`, each work as the BSON of the published record, byte for byte what the data root holds (no `_id` is added by the load; the
  server gives each work an ObjectId). The work's own `id` has a unique index; a lookup by `id` is as direct as one by `_id`, because every MongoDB index points at the record.
  Reads project `_id` out, so a work comes back as the record it was loaded as.

Bulk load (design 3.3, "one load path"): `mongoimport` (MongoDB database tools 100.x, shipped in the pinned image), the documented bulk loader. The harness streams the decompressed
  records of the data root into `docker exec -i mongoimport` without parsing them, with one insertion worker per core of the cell (at most 8), write concern `{w: 1, j: false}`
  (the class `bounded`), then builds the indexes after the load in one `createIndexes` call (one collection scan), then stops the server cleanly (the data is checkpointed) so that
  every run starts from a clean copy. The load row names the path and the time.

Memory: the cell's budget is the container's `--memory`; the WiredTiger cache is set explicitly to the vendor's own default proportion, `max(0.25, 0.5 * (budget - 1)) GB`
  (the manual: 50 percent of RAM minus 1 GB), through `--wiredTigerCacheSizeGB`, and read back from `serverStatus` at every run, so that the cache does not depend on how a
  container's memory is seen by the server.

Durability (design 3.0 and 6.6), class `bounded` unless the check cell asks for `strict`:
  bounded  write concern `{w: 1, j: false}` on every write of the collection handle, `storage.journal.commitIntervalMs` 100 (`--journalCommitInterval 100`, set explicitly,
           read back with `getParameter journalCommitInterval`); the loss window of 6.6 is 100 ms.
  strict   write concern `{w: 1, j: true}` (the acknowledgement waits for the journal sync); the journal interval stays at 100 ms. This is the check cell, D02 only.
  The class has no flag: MongoDB has a relaxed setting and a strict one, so it has the check cell. The write concern is read back from the collection handle the writes use, the
  interval from the running server.

One native form per workload (every form is MQL through pymongo, the idiom of the driver's own documentation; nothing is rewritten in the client):
  D01  `find_one({id: K}, {_id: 0})`                                         unique index on `id`
  D02  `insert_one(work)`                                                     (a shallow copy: the driver adds `_id` to the dict it is given)
  D03  `insert_many(works, ordered=False)`   one call, MongoDB's bulk form; the batch is not atomic (a transaction would be, and is not the bulk form)
  D04a `update_one({id: K}, {$set: {"open_access.oa_status": S, cited_by_count: C}})`
  D04b `update_one({id: K}, {$set: {"authorships.0.is_corresponding": V}})`  a positional path, in place
  D05  `update_one({id: K}, {$push: {keywords: W}, $inc: {cited_by_count: 1}})`
  D06  `update_one({id: K}, {$set: {cited_by_count: C, type: T}}, upsert=True)`  an absent key creates `{id, cited_by_count, type}` (the filter's equality gives `id`)
  D07a `delete_many({publication_year: Y, type: T, cited_by_count: {$gte: C}})`  the matched count is `deleted_count`
  D07b `delete_one({id: K})`
  D08  `find({type: T, publication_year: Y}).sort(cited_by_count -1, id 1).limit(20)`
  D09  `find({cited_by_count: {$gte: LO, $lt: HI}}).sort(id 1).limit(100)`
  D10  `aggregate([$match, $sort id, $limit 100, $project])`  the flat three-field shape needs `$project` (a dotted `find` projection returns the nested shape; design 6.3, correction 1)
  D11  `find({"topics.id": T}).sort(id 1).limit(100)`                          multikey index
  D12  `aggregate([$group by type: $sum 1, $sum cited_by_count, $avg cited_by_count, $sort _id])`
  D13  `find({"ids.doi": {$regex: "^<prefix>"}}).sort(id 1).limit(100)`        an anchored, case-sensitive regex: the server turns it into an index range
No workload lacks a native form, so no cell of this engine is `cannot express` by construction. Every cell's answer is still checked against the oracle (`wrong` when it differs).

Indexes (design 3.3, built after the load, `index_plan()`): the lane's one list (document_indexes.py), in the order the MongoDB manual's rule for compound indexes gives (equality, sort, range),
  each with `id` where the sort puts it: `id` unique; `(type, publication_year, cited_by_count desc, id)` for D08 and D07a; `(cited_by_count, id)` for D09; `(open_access.oa_status, id,
  publication_year)` for D10; `(topics.id, id)` for D11; `(ids.doi, id)` for D13. Every predicate has an index form, so no cell of this engine is a scan. No index is added or removed after results are seen.

Capabilities (untimed): replace a document (`replace_one`), transaction with rollback (a session on the replica set), distinct nested values (`distinct`), a join-like lookup
  (`$lookup`), time to live (a TTL index, `expireAfterSeconds`, on a probe collection; the TTL monitor's interval is set to 1 s on the probe's own server, which is a copy that is
  thrown away), text search (not run: it belongs to the text lane, as for every engine).
"""

import json
import os

import re
import subprocess
import sys
import time
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
TL = os.path.join(os.path.dirname(HERE), "table_lanes")
if TL not in sys.path:
    sys.path.insert(0, TL)

import document_data as data  # noqa: E402
import document_engines as de  # noqa: E402
import memory_peak  # noqa: E402
import document_indexes as idx  # noqa: E402
import table_engines as tl  # noqa: E402
import hostjob  # noqa: E402
import time_limits  # noqa: E402

# mongo:9.0.9 by digest: the tag can move, the digest cannot (COMPARATORS.md).
MONGO_IMAGE = os.environ.get(
    "DOCLANES_MONGO_IMAGE", "mongo@sha256:d1abe5d5fdd87e8f4b69dc66cc7f969d56dc723de91cb17bb5a56ab428f06dd8"
)
DBNAME = "works"
COLL = "works"
JOURNAL_INTERVAL_MS = 100
OPLOG_MB = 1024
MAX_IMPORT_WORKERS = 8


def _keys(name):
    """The keys of one entry of the lane's index list (document_indexes.py) in MongoDB's spelling: the array path without `[*]`, and `-1` where the list declares a column descending."""
    return [(f.replace("[*]", ""), -1 if f in idx.DESC.get(name, ()) else 1) for f in idx.fields(name)]


# name, keys (field, 1 or -1), options, the predicates it serves. The list is the lane's one list: every entry ends in `id` (or has it where the sort puts it), which is the compound-index
# rule of the MongoDB manual (equality, sort, range) and is what lets D08 to D13 stop after the limit.
INDEXES = [("ix_id", [("id", 1)], {"unique": True}, "D01, D02 to D07b: the key of a work, unique")] + [
    (n, _keys(n), {}, q) for n, _, q in idx.LIST
]


def cache_gb(mem_gb):
    """The WiredTiger cache of a cell: the vendor's default proportion of the budget (50 percent of the memory minus 1 GB, at least 0.25 GB)."""
    return max(0.25, round(0.5 * (mem_gb - 1), 3))


def cpu_count(spec):
    """The cores of a cell placed on the cpu list `spec` (`hostjob.cores_of`: its share under the queue)."""
    return hostjob.cores_of(spec)


def import_workers(spec):
    return min(MAX_IMPORT_WORKERS, cpu_count(spec))


def mongoimport_args(cname, workers):
    return ["docker", "exec", "-i", cname, *mongoimport_command(workers)]


def mongoimport_command(workers):
    return [
        "mongoimport",
        "--db",
        DBNAME,
        "--collection",
        COLL,
        "--numInsertionWorkers",
        str(workers),
        "--writeConcern",
        "{w: 1, j: false}",
    ]


def index_models():
    import pymongo

    return [pymongo.IndexModel(keys, name=name, **opts) for name, keys, opts, _ in INDEXES]


def prefix_regex(prefix):
    """The anchored, case-sensitive regex of D13. Only the characters that are special in a regex are escaped."""
    return "^" + re.escape(prefix)


class DocMongoDB(de.DocBase, tl.Engine):
    name = "mongodb"
    klass = "served"
    SCAN_CELLS = set()
    REPLACE_STMT = "replace_one({id: K}, <document>)"
    DESIGN_ROW = "mongodb"
    # the registration says D03 is "in one transaction"; the bulk form of MongoDB is not (a transaction would be, and is not the bulk form), so the row says what it is
    FORM_NOTES = {
        "D03": "insert_many(ordered=False): MongoDB's bulk form, not atomic; a failed batch can leave part of its works stored",
        "D20": "update_many outside a transaction: each work is changed atomically, the set is not",
    }
    # design 6.6: bounded is w=1 with j=false and a journal commit interval of 100 ms; strict is w=1 with j=true. The keys are what this class reads back.
    CLASS_SETTINGS = {
        tl.CLASS_BOUNDED: {
            "write_concern_w": 1,
            "write_concern_j": False,
            "journalCommitInterval": JOURNAL_INTERVAL_MS,
        },
        tl.CLASS_STRICT: {"write_concern_w": 1, "write_concern_j": True, "journalCommitInterval": JOURNAL_INTERVAL_MS},
    }
    SYNTAX_CODES = {
        2,
        9,
        168,
        40324,
    }  # BadValue, FailedToParse, InvalidPipelineOperator, an unrecognized pipeline stage

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.cl = self.db = self.coll = None

    # ---------------------------------------------------------------- server

    def server_flags(self):
        return [
            "--replSet",
            "rs0",
            "--bind_ip_all",
            "--nounixsocket",
            "--wiredTigerCacheSizeGB",
            str(cache_gb(self.mem_gb)),
            "--journalCommitInterval",
            str(JOURNAL_INTERVAL_MS),
            "--oplogSize",
            str(OPLOG_MB),
            *time_limits.MONGO_SERVER_ARGS,
        ]

    def _start(self, volume):
        cname = f"dl-mongo-{uuid.uuid4().hex[:10]}"
        args = [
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
            "-v",
            f"{volume}:/data/db",
            "--tmpfs",
            "/data/configdb",
            "-p",
            "127.0.0.1::27017",
            MONGO_IMAGE,
            "mongod",
            *self.server_flags(),
        ]
        r = subprocess.run(args, capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError("docker run failed: " + r.stderr.strip()[:300])
        self.cname = cname
        self.port = int(tl._sh("docker", "port", cname, "27017/tcp").stdout.split()[0].split(":")[-1])

    def _connect(self, initiate=False, wait_s=600):
        """A client against the primary. The replica set is initiated only on the first start of an empty data directory (the load). The client is opened a second time
        once the node is primary, because the first one is made while the node starts and carries no session timeout, so a transaction would be refused (the lesson of
        `mongo_common.connect`)."""
        import pymongo

        uri = f"mongodb://127.0.0.1:{self.port}/?directConnection=true"
        deadline = time.time() + wait_s
        cl = pymongo.MongoClient(uri, serverSelectionTimeoutMS=3000, retryReads=False, retryWrites=False)
        while True:
            try:
                if initiate:
                    try:
                        cl.admin.command(
                            "replSetInitiate", {"_id": "rs0", "members": [{"_id": 0, "host": "localhost:27017"}]}
                        )
                    except pymongo.errors.OperationFailure as e:
                        if e.code != 23:  # AlreadyInitialized
                            raise
                if cl.admin.command("hello").get("isWritablePrimary"):
                    break
            except pymongo.errors.PyMongoError:
                pass
            # A node that answers `hello` but never turns primary must end here too.
            if time.time() > deadline:
                log = ""  # without a container of its own, the caller holds the server's log
                if self.cname:
                    log = tl._sh("docker", "logs", "--tail", "5", self.cname, check=False).stderr[-300:]
                raise RuntimeError(f"mongod did not become primary: {log}")
            time.sleep(0.5)
        cl.close()
        cl = pymongo.MongoClient(uri, serverSelectionTimeoutMS=60000, retryReads=False, retryWrites=False)
        while time.time() < deadline:
            try:
                cl.admin.command("ping")
                if cl.topology_description.logical_session_timeout_minutes is not None:
                    break
            except pymongo.errors.PyMongoError:
                pass
            time.sleep(0.5)
        return cl

    def _stop(self):
        tl._sh("docker", "stop", "-t", "300", self.cname)
        tl.remove_container(self.cname, check=True)

    # ---------------------------------------------------------------- load

    def index_plan(self):
        return [
            f"{', '.join(f'{k} {d}' if d == -1 else k for k, d in keys)}{' unique' if o.get('unique') else ''}: {why}"
            for _, keys, o, why in INDEXES
        ]

    def load(self, data_dir, store):
        os.makedirs(store, exist_ok=True)
        vol = f"dl_mongo_golden_{uuid.uuid4().hex[:8]}"
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, vol)
        t0 = time.time()
        memory_peak.stage("data")
        self._start(vol)
        ok = False
        try:
            cl = self._connect(initiate=True)
            version = cl.server_info()["version"]
            tool = tl._sh("docker", "exec", self.cname, "mongoimport", "--version").stdout.splitlines()[0].strip()
            t_imp = time.time()
            log = open(os.path.join(store, "mongoimport.log"), "wb")
            p = subprocess.Popen(
                mongoimport_args(self.cname, import_workers(self.cpus)),
                stdin=subprocess.PIPE,
                stdout=log,
                stderr=subprocess.STDOUT,
            )
            n = 0
            for ln in data.iter_lines(self.load_files(data_dir)):
                p.stdin.write(ln + b"\n")
                n += 1
            p.stdin.close()
            rc = p.wait()
            log.close()
            if rc:
                raise SystemExit(f"mongoimport failed (exit {rc}), see {os.path.join(store, 'mongoimport.log')}")
            coll = cl[DBNAME][COLL]
            stored = memory_peak.aside("check", lambda: coll.count_documents({}))
            if stored != n:
                raise SystemExit(f"stored {stored} of {n} works, the load lost records")
            import_s = time.time() - t_imp
            t_ix = time.time()
            memory_peak.stage("index")
            coll.create_indexes(index_models())
            index_s = time.time() - t_ix
            memory_peak.stage("check")
            st = cl[DBNAME].command("collStats", COLL)
            cl.close()
            self._stop()
            ok = True
        finally:
            if not ok:
                tl.remove_container(self.cname, check=False)
                tl._sh("docker", "volume", "rm", "-f", vol, check=False)
        with open(os.path.join(store, "store.json"), "w") as fh:
            json.dump({"volume": vol, "image": MONGO_IMAGE}, fh)
        return {
            "build_s": time.time() - t0,
            "import_s": import_s,
            "index_s": index_s,
            "rows": {"works": n},
            "volume": vol,
            "indexes": self.index_plan(),
            "storage_bytes": st.get("storageSize"),
            "index_bytes": st.get("totalIndexSize"),
            "server_version": version,
            "ingest_path": f"`mongoimport` ({tool}, the database tools of the pinned image) streaming the records of the data root, {import_workers(self.cpus)} insertion workers, "
            f"write concern {{w: 1, j: false}}; indexes after the load in one `createIndexes`; `--wiredTigerCacheSizeGB {cache_gb(self.mem_gb)}`, "
            f"`--journalCommitInterval {JOURNAL_INTERVAL_MS}`, `--oplogSize {OPLOG_MB}`",
        }

    # ---------------------------------------------------------------- open, settings, close

    def bind(self, client):
        """Use `client`, with the write concern of the durability class on the collection the writes use."""
        from pymongo import WriteConcern

        self.cl = client
        self.db = client[DBNAME]
        self.coll = self.db.get_collection(
            COLL, write_concern=WriteConcern(w=1, j=(self.durability == tl.CLASS_STRICT))
        )

    def open(self, store, run_dir, writable):
        vol = json.load(open(os.path.join(store, "store.json")))["volume"]
        self.run_vol = f"dl_mongo_run_{uuid.uuid4().hex[:10]}"
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, self.run_vol)
        r = tl.copy_volume(vol, self.run_vol, MONGO_IMAGE, self.mem_gb)
        self.clone_checked(r)
        self._start(self.run_vol)
        self.bind(self._connect(initiate=False))

    def client_connect(self, writes):
        self.bind(self._connect(initiate=False))

    def client_close(self):
        self.cl.close()

    def close(self):
        try:
            if self.cl:
                self.cl.close()
        finally:
            self.cl = None
            if getattr(self, "cname", None):
                tl.remove_container(self.cname, check=False)
            if getattr(self, "run_vol", None):
                tl._sh("docker", "volume", "rm", "-f", self.run_vol, check=False)

    def run_stats(self):
        """Peak memory, CPU time and bytes moved of the server container, from its cgroup (the PostgreSQL class's reading, which only needs `self.cname`)."""
        return tl.PostgresEngine.run_stats(self)

    def version(self):
        return "mongodb " + self.cl.server_info()["version"] + " image " + MONGO_IMAGE.split("@")[-1][:19]

    def settings(self):
        """Asked from the running server and the collection handle, never assumed: the write concern the writes use, the journal commit interval, the WiredTiger cache."""
        wc = self.coll.write_concern.document
        adm = self.cl.admin
        ss = adm.command("serverStatus")
        return {
            "write_concern_w": wc.get("w"),
            "write_concern_j": wc.get("j"),
            "journalCommitInterval": adm.command({"getParameter": 1, "journalCommitInterval": 1})[
                "journalCommitInterval"
            ],
            "wiredTigerCacheSizeGB": round(ss["wiredTiger"]["cache"]["maximum bytes configured"] / 2**30, 3),
            "storage_engine": ss["storageEngine"]["name"],
            "replica_set": adm.command("hello").get("setName"),
            "oplogSizeMB": OPLOG_MB,
        }

    def expected_settings(self):
        return {**self.CLASS_SETTINGS[self.durability], "wiredTigerCacheSizeGB": cache_gb(self.mem_gb)}

    def is_syntax_error(self, exc):
        return getattr(exc, "code", None) in self.SYNTAX_CODES

    # ---------------------------------------------------------------- shared reads

    def present_ids(self, ids):
        out = []
        for i in range(0, len(ids), de.IDS_CHUNK):
            out += [r["id"] for r in self.coll.find({"id": {"$in": ids[i : i + de.IDS_CHUNK]}}, {"_id": 0, "id": 1})]
        return out

    def count(self):
        # the collection's own count (metadata); `load` checked it against an exact count and the server was stopped cleanly before every copy
        return int(self.coll.estimated_document_count())

    # ---------------------------------------------------------------- the thirteen workloads

    def d01(self, key):
        return self.coll.find_one({"id": key}, {"_id": 0})

    # the driver adds an `_id` to the dict it is given, so the copies are made before the clock (`prepare`), one per operation
    def prep_d02(self, doc):
        return (dict(doc),)

    def prep_d03(self, docs):
        return ([dict(d) for d in docs],)

    def prep_d13(self, prefix):
        return (prefix_regex(prefix),)

    def d02(self, doc):
        self.coll.insert_one(doc)

    def d03(self, docs):
        self.coll.insert_many(docs, ordered=False)

    def d08(self, t, y):
        return [
            r["id"]
            for r in self.coll.find({"type": t, "publication_year": y}, {"_id": 0, "id": 1})
            .sort([("cited_by_count", -1), ("id", 1)])
            .limit(20)
        ]

    def d09(self, lo, hi):
        return [
            r["id"]
            for r in self.coll.find({"cited_by_count": {"$gte": lo, "$lt": hi}}, {"_id": 0, "id": 1})
            .sort("id", 1)
            .limit(100)
        ]

    def d10(self, s, y):
        pipe = [
            {"$match": {"open_access.oa_status": s, "publication_year": {"$gte": y}}},
            {"$sort": {"id": 1}},
            {"$limit": 100},
            {"$project": {"_id": 0, "id": 1, "oa_status": "$open_access.oa_status", "cited_by_count": 1}},
        ]
        return list(self.coll.aggregate(pipe))

    def d11(self, t):
        return [r["id"] for r in self.coll.find({"topics.id": t}, {"_id": 0, "id": 1}).sort("id", 1).limit(100)]

    def d12(self):
        pipe = [
            {
                "$group": {
                    "_id": "$type",
                    "count": {"$sum": 1},
                    "sum": {"$sum": "$cited_by_count"},
                    "avg": {"$avg": "$cited_by_count"},
                }
            },
            {"$sort": {"_id": 1}},
        ]
        return [
            {"type": r["_id"], "count": int(r["count"]), "sum": int(r["sum"]), "avg": float(r["avg"])}
            for r in self.coll.aggregate(pipe)
        ]

    def d13(self, regex):
        return [
            r["id"]
            for r in self.coll.find({"ids.doi": {"$regex": regex}}, {"_id": 0, "id": 1}).sort("id", 1).limit(100)
        ]

    def d14(self):
        pipe = [  # $unwind drops a work whose array is empty
            {"$unwind": "$topics"},
            {"$group": {"_id": "$topics.id", "works": {"$sum": 1}, "citations": {"$sum": "$cited_by_count"}}},
            {"$sort": {"works": -1, "_id": 1}},
            {"$limit": 20},
        ]
        return [
            {"topic": r["_id"], "works": int(r["works"]), "citations": int(r["citations"])}
            for r in self.coll.aggregate(pipe)
        ]

    def d15(self, country):
        query = {"authorships": {"$elemMatch": {"is_corresponding": True, "countries": country}}}
        return [r["id"] for r in self.coll.find(query, {"_id": 0, "id": 1}).sort("id", 1).limit(100)]

    def d16(self, year):
        pipe = [
            {"$match": {"publication_year": year}},
            {"$unwind": "$referenced_works"},
            {"$group": {"_id": "$referenced_works"}},
            {"$lookup": {"from": COLL, "localField": "_id", "foreignField": "id", "as": "c"}},
            {"$unwind": "$c"},
            {"$group": {"_id": "$c.type", "count": {"$sum": 1}}},
            {"$sort": {"count": -1, "_id": 1}},
        ]
        return [{"type": r["_id"], "count": int(r["count"])} for r in self.coll.aggregate(pipe)]

    def d17(self):
        pipe = [
            {"$match": {"primary_location.source.id": {"$ne": None}}},
            {"$group": {"_id": {"t": "$type", "s": "$primary_location.source.id"}}},
            {"$group": {"_id": "$_id.t", "sources": {"$sum": 1}}},
            {"$sort": {"sources": -1, "_id": 1}},
        ]
        return [{"type": r["_id"], "sources": int(r["sources"])} for r in self.coll.aggregate(pipe)]

    def d18(self, lo, hi):
        pipe = [  # publication_date is a string in the record, so the month is its first seven characters
            {"$match": {"publication_date": {"$gte": lo, "$lt": hi}}},
            {
                "$group": {
                    "_id": {"m": {"$substrCP": ["$publication_date", 0, 7]}, "t": "$type"},
                    "count": {"$sum": 1},
                }
            },
            {"$sort": {"_id.m": 1, "count": -1, "_id.t": 1}},
        ]
        return [
            {"month": r["_id"]["m"], "type": r["_id"]["t"], "count": int(r["count"])} for r in self.coll.aggregate(pipe)
        ]

    def d19(self, s, y):
        return self.coll.count_documents({"open_access.oa_status": s, "publication_year": {"$gte": y}})

    def d04a(self, key, status, cbc):
        self.coll.update_one({"id": key}, {"$set": {"open_access.oa_status": status, "cited_by_count": cbc}})

    def d04b(self, key, i, value):
        self.coll.update_one({"id": key}, {"$set": {f"authorships.{int(i)}.is_corresponding": value}})

    def d05(self, key, keyword):
        self.coll.update_one({"id": key}, {"$push": {"keywords": keyword}, "$inc": {"cited_by_count": 1}})

    def d06(self, key, cbc, t):
        self.coll.update_one({"id": key}, {"$set": {"cited_by_count": cbc, "type": t}}, upsert=True)

    def d07a(self, y, t, c):
        return self.coll.delete_many({"publication_year": y, "type": t, "cited_by_count": {"$gte": c}}).deleted_count

    def d07b(self, key):
        return self.coll.delete_one({"id": key}).deleted_count

    def d20(self, y, t, c, status):
        query = {"publication_year": y, "type": t, "cited_by_count": {"$gte": c}}
        return self.coll.update_many(query, {"$set": {"open_access.oa_status": status}}).matched_count

    def d21(self, key, doc):
        self.coll.replace_one({"id": key}, doc, upsert=True)

    def replace_doc(self, key, doc):
        self.coll.replace_one({"id": key}, dict(doc))

    # ---------------------------------------------------------------- capabilities (untimed)

    def cap_txn_rollback(self, doc):
        n = self.count()
        works = self.db[COLL]  # a transaction takes the write concern at commit, so it uses a handle without one
        with self.cl.start_session() as s:
            s.start_transaction()
            works.delete_one({"id": doc["id"]}, session=s)
            s.abort_transaction()
        if self.count() != n or works.find_one({"id": doc["id"]}) is None:
            raise RuntimeError("the delete survived the rollback")
        return "start_session(); start_transaction(); delete_one({id: K}); abort_transaction(); the work is still there (single-node replica set)"

    def cap_nested_distinct(self, doc):
        if not self.coll.distinct("open_access.oa_status"):
            raise RuntimeError("no value")
        return 'distinct("open_access.oa_status")'

    def cap_join_like(self, doc):
        pipe = [
            {"$limit": 100},
            {"$lookup": {"from": COLL, "localField": "id", "foreignField": "id", "as": "b"}},
            {"$project": {"_id": 0, "id": 1, "n": {"$size": "$b"}}},
        ]
        rows = list(self.coll.aggregate(pipe))
        if not rows or any(r["n"] != 1 for r in rows):
            raise RuntimeError("the lookup did not return one match per work")
        return "aggregate([{$limit: 100}, {$lookup: {from: works, localField: id, foreignField: id, as: b}}]), each work matches itself once"

    def cap_time_to_live(self, doc):
        import datetime

        probe = self.db["ttl_probe"]
        probe.drop()
        self.cl.admin.command(
            {"setParameter": 1, "ttlMonitorSleepSecs": 1}
        )  # the monitor runs every 60 s by default; this server is a copy that is thrown away
        try:
            probe.create_index("expire_at", expireAfterSeconds=0)
            probe.insert_one(
                {"_id": 1, "expire_at": datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(seconds=10)}
            )
            deadline = time.time() + 60
            while probe.count_documents({}) and time.time() < deadline:
                time.sleep(0.5)
            if probe.count_documents({}):
                raise RuntimeError("the document with a past expire_at was not removed in 60 s")
        finally:
            probe.drop()
        return "createIndex({expire_at: 1}, {expireAfterSeconds: 0}); a document with a past expire_at is removed by the TTL monitor"
