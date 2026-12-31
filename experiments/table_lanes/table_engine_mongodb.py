"""MongoDB in the table lanes (TPC-H, humemai/mmdbbench#328). A served document engine: a container of the pinned image, one container per run on a copy of the loaded volume, the vendor's
Python driver `pymongo`. Registered in `table_engines.py` (`ENGINES`; import `table_engines`, not this file).

The engine does not take SQL: the 22 queries are aggregation pipelines (`table_mongo_queries.py`, one form `mql`, outcome `rewrite` in the lane's vocabulary: a different form that returns
the same answer) and the OLTP statements are the driver's own calls (`find_one`, `insert_one` and `insert_many`, `update_one` with `$inc`, `delete_many`, `count_documents`, `$group`). The
design says document engines run the TPC tables as collections with `$lookup` (docs/next-design.md, section 2). Every query has a form, so no query of this class is `cannot express`.

  image       the pinned `mongo@sha256:d1abe5d5...` (9.0.9, the pin of the document lanes and of the durability audit), `mongod` as a single-node replica set (`--replSet rs0`, one member
              `127.0.0.1:27017`, initiated at the first start; a multi-document transaction needs a replica set, see below), `--wiredTigerCacheSizeGB` the vendor's own default proportion of the cap (50 percent of the memory minus 1 GB, at least 0.25 GB), `--memory`
              = the cap, the cell's cpuset. The container's port is published on 127.0.0.1 only; no access control (as in every other lane).
  collections one per TPC-H table in the database `tpch`, one document per row with the table's column names as fields, no `_id` of our own (the server adds an ObjectId). money is `Decimal128` and
              a `date` column is a BSON date (the midnight of the day, UTC), the types the vendor gives for them (`VALUES`, the links there).
  indexes     the lane's one list (`table_tpch.INDEXES`): the unique ones are unique indexes (compound for `partsupp` and `lineitem`), the others plain indexes, all built after the load.
              MongoDB has every kind of index of the list, so none is skipped.
  load        `insert_many(ordered=False)` of 20,000 documents per call at write concern `{w: 1, j: false}` (the driver's bulk form, the same rows as the other classes, read from the `.tbl` files
              with `table_tpch.read_table`), row counts checked against the files, then the indexes, then a clean stop of the server so that every run starts from a copy of a checkpointed store.
  durability  class `bounded`: write concern `{w: 1, j: false}` on every collection handle and `--journalCommitInterval 100`; the check cell at `strict`: `{w: 1, j: true}` (design 6.6). The write
              concern is read back from the collection handle the writes use, the journal interval from the running server (`getParameter`).
  transactions the statements of a transactional cell (`read_modify_write`, `tpch_rf1`, `tpch_rf2`) run in one transaction (`has_txn` is True, humemai/mmdbbench#547): a multi-document
              transaction needs a replica set (the vendor's documentation, "Transactions"), so the server runs as a single-node one, and `begin` starts a driver session with
              `start_transaction`, every call of the cell carries that session, `commit` is `commit_transaction` and a failure inside the cell is `abort_transaction`. The write concern of the
              class (`w=1`, `j` false at `bounded` and true at `strict`) is the write concern of the transaction's commit. Every write of every cell now also goes to the oplog, which a standalone
              server does not keep: that is a cost of the replica set and it is in every row of this class. Outside `begin` and `commit` a call is atomic on its own document. `TXN_CHECK` makes the
              adapter job run a `read_modify_write` whose second write fails and check that the first one is gone.
"""

import json
import os
from decimal import Decimal

import subprocess
import time
import uuid

import table_engines as tl
import memory_peak  # noqa: E402
import hostjob  # noqa: E402
import time_limits  # noqa: E402
import table_mongo_queries as mq
import table_native as nat
import table_tpch as tpch

MONGO_IMAGE = os.environ.get(
    "TABLELANES_MONGO_IMAGE", "mongo@sha256:d1abe5d5fdd87e8f4b69dc66cc7f969d56dc723de91cb17bb5a56ab428f06dd8"
)
DBNAME = "tpch"
JOURNAL_INTERVAL_MS = 100
BATCH = 20000
IMAGE = ""  # the adapter smoke pulls nothing by name: `docker run` pulls the digest


def cache_gb(mem_gb):
    """The WiredTiger cache of a cell: the vendor's default proportion of the budget (50 percent of the memory minus 1 GB, at least 0.25 GB)."""
    return max(0.25, round(0.5 * (mem_gb - 1), 3))


def exact_codec():
    """The codec of the driver that writes Python `Decimal` as `Decimal128` and reads it back as `Decimal` (money of the TPC-H and TPC-C stores)."""
    from bson.codec_options import CodecOptions, TypeCodec, TypeRegistry
    from bson.decimal128 import Decimal128

    class Money(TypeCodec):
        python_type, bson_type = Decimal, Decimal128

        def transform_python(self, value):
            return Decimal128(value)

        def transform_bson(self, value):
            return value.to_decimal()

    return CodecOptions(type_registry=TypeRegistry([Money()]))


class MongoEngine(nat.NativeMixin, tl.Engine):
    name = "mongodb"
    klass = "served"
    has_txn = True
    TXN_CHECK = True
    TPCC = True
    STORED_TYPES = "money and rates `Decimal128`, dates and time stamps BSON `date`"
    VALUES = (
        tpch.EXACT
    )  # money `Decimal128`, dates BSON `date` (https://www.mongodb.com/docs/manual/tutorial/model-monetary-data/,
    # https://www.mongodb.com/docs/manual/reference/bson-types/#date)
    read_concern = (
        None  # `begin` asks for it: `snapshot` in a TPC-C cell (table_tpcc_docs.py), the server's default elsewhere
    )
    REPLSET = "rs0"
    FORM = "mql"
    DESIGN_ROW = "mongodb"
    CLASS_SETTINGS = {
        tl.CLASS_BOUNDED: {
            "write_concern_w": 1,
            "write_concern_j": False,
            "journalCommitInterval": JOURNAL_INTERVAL_MS,
        },
        tl.CLASS_STRICT: {"write_concern_w": 1, "write_concern_j": True, "journalCommitInterval": JOURNAL_INTERVAL_MS},
    }
    run_stats = tl.PostgresEngine.run_stats  # the container's cgroup counters (reads `self.cname`)

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.cl = self.db = None
        self.handles = {}
        self.sess = None  # the driver session of the open transaction, between `begin` and `commit` or `rollback`

    def index_plan(self):
        return [f"{t}({', '.join(c)}){' unique' if u else ''}" for t, c, u in self.schema.INDEXES]

    # ------------------------------------------------------------ the container
    def _start(self, volume):
        cname = f"tl-mongo-{uuid.uuid4().hex[:10]}"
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
            "--bind_ip_all",
            "--nounixsocket",
            "--replSet",
            self.REPLSET,
            "--wiredTigerCacheSizeGB",
            str(cache_gb(self.mem_gb)),
            "--journalCommitInterval",
            str(JOURNAL_INTERVAL_MS),
            *time_limits.MONGO_SERVER_ARGS,
        ]
        self.cname = cname  # recorded before the container exists, so close() removes it however `docker run -d` ends
        with tl.term_deferred():
            r = subprocess.run(args, capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError("docker run failed: " + r.stderr.strip()[:300])
        try:  # a refusal after `docker run` removes the container with its anonymous volumes, so a caller that never reaches `close` leaves nothing running (humemai/mmdbbench#607)
            self.port = int(tl._sh("docker", "port", cname, "27017/tcp").stdout.split()[0].split(":")[-1])
            import pymongo

            deadline = time.time() + 600
            while True:
                try:
                    cl = pymongo.MongoClient(
                        f"mongodb://127.0.0.1:{self.port}/?directConnection=true",
                        serverSelectionTimeoutMS=3000,
                        retryReads=False,
                        retryWrites=False,
                    )
                    cl.admin.command("ping")
                    break
                except pymongo.errors.PyMongoError:
                    if time.time() > deadline:
                        raise RuntimeError(
                            "mongod did not start: "
                            + tl._sh("docker", "logs", "--tail", "5", cname, check=False).stderr[-300:]
                        )
                    time.sleep(0.5)
            cl = self._initiate(cl, cname)
            self.cl = cl
            self.db = cl[DBNAME]
        except BaseException:
            self._stop()
            raise

    def _initiate(self, cl, cname):
        """A one-member replica set (the vendor's documentation, "Deploy a Replica Set": `rs.initiate()` on the first start; a store that was loaded this way already has its configuration)."""
        import pymongo

        try:
            cl.admin.command(
                "replSetInitiate", {"_id": self.REPLSET, "members": [{"_id": 0, "host": "127.0.0.1:27017"}]}
            )
        except pymongo.errors.OperationFailure as e:
            if e.code != 23:  # AlreadyInitialized: the store carries the configuration
                raise
        deadline = time.time() + 600
        while not cl.admin.command("hello").get("isWritablePrimary"):
            if time.time() > deadline:
                raise RuntimeError(
                    "the replica set has no primary: "
                    + tl._sh("docker", "logs", "--tail", "5", cname, check=False).stderr[-300:]
                )
            time.sleep(0.2)
        # the driver learns that the member supports sessions from its next heartbeat, which can be seconds away: a transaction opened before it fails with "Sessions are not supported by this MongoDB deployment" (humemai/mmdbbench#593). A fresh client reads it on its first connection.
        cl.close()
        cl = pymongo.MongoClient(
            f"mongodb://127.0.0.1:{self.port}/?directConnection=true",
            serverSelectionTimeoutMS=60000,
            retryReads=False,
            retryWrites=False,
        )
        while True:
            cl.admin.command("ping")
            if cl.topology_description.logical_session_timeout_minutes is not None:
                return cl
            if time.time() > deadline:
                raise RuntimeError(
                    "the replica set member does not report session support: "
                    + tl._sh("docker", "logs", "--tail", "5", cname, check=False).stderr[-300:]
                )
            time.sleep(0.2)

    def _stop(self):
        if getattr(self, "cname", None):
            tl._sh("docker", "stop", "-t", "300", self.cname, check=False)
            tl.remove_container(self.cname, check=False)

    # ------------------------------------------------------------ load and open
    def load(self, data_dir, store):
        import pymongo

        os.makedirs(store, exist_ok=True)
        vol = f"tl_mongo_golden_{uuid.uuid4().hex[:8]}"
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, vol)
        t0 = time.time()
        memory_peak.stage("data")
        ok = False
        counts = {}
        try:
            self._start(vol)
            version = self.cl.server_info()["version"]
            for t in self.schema.LOAD_ORDER:
                coll = self.db.get_collection(
                    t, write_concern=pymongo.WriteConcern(w=1, j=False), codec_options=exact_codec()
                )
                names = [c for c, _ in self.schema.TABLES[t]]
                batch, n = [], 0
                for row in self.schema.read_table(os.path.join(data_dir, f"{t}.tbl"), t, as_decimal=True):
                    batch.append(dict(zip(names, row)))
                    n += 1
                    if len(batch) >= BATCH:
                        coll.insert_many(batch, ordered=False)
                        batch = []
                if batch:
                    coll.insert_many(batch, ordered=False)
                counts[t] = n
                memory_peak.stage("check")
                stored = coll.count_documents({})
                want = sum(1 for _ in open(os.path.join(data_dir, f"{t}.tbl"), "rb"))
                if stored != want:
                    raise SystemExit(f"{t}: stored {stored} of {want} rows, the load lost records")
                memory_peak.resume("data")
            t_ix = time.time()
            memory_peak.stage("index")
            for t, cols, uniq in self.schema.INDEXES:
                self.db[t].create_index([(c, 1) for c in cols], name=tpch.index_name(t, cols, uniq), unique=uniq)
            index_s = time.time() - t_ix
            memory_peak.stage("check")
            self.cl.close()
            self.cl = self.db = None
            self._stop()
            ok = True
        finally:  # a failed load must not leave its container or its volume behind
            if not ok:
                if self.cl is not None:
                    try:
                        self.cl.close()
                    except Exception:
                        pass
                self.cl = self.db = None
                tl.remove_container(getattr(self, "cname", "none"), check=False)
                tl._sh("docker", "volume", "rm", "-f", vol, check=False)
        with open(os.path.join(store, "store.json"), "w") as fh:
            json.dump({"volume": vol, "image": MONGO_IMAGE}, fh)
        return {
            "build_s": time.time() - t0,
            "index_s": index_s,
            "rows": counts,
            "volume": vol,
            "indexes": self.index_plan(),
            "server_version": version,
            "ingest_path": f"pymongo `insert_many(ordered=False)`, {BATCH} documents per call, write concern {{w: 1, j: false}}, one collection per table; indexes after the load; "
            f"`--wiredTigerCacheSizeGB {cache_gb(self.mem_gb)}`, `--journalCommitInterval {JOURNAL_INTERVAL_MS}`",
        }

    def open(self, store, run_dir, writable):
        vol = json.load(open(os.path.join(store, "store.json")))["volume"]
        self.run_vol = f"tl_mongo_run_{uuid.uuid4().hex[:10]}"
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, self.run_vol)
        r = tl.copy_volume(vol, self.run_vol, MONGO_IMAGE, self.mem_gb)
        self.clone_checked(r)
        try:
            self._start(self.run_vol)
        except BaseException:
            self.close()  # also drops the cloned run volume
            raise
        self._handles()

    def reopen(self, run_dir, run_vol):
        self.run_vol = run_vol
        self._start(run_vol)
        self._handles()

    def close(self):
        try:
            if self.cl:
                self.cl.close()
        finally:
            self.cl = self.db = None
            self.handles = {}
            if getattr(self, "cname", None):
                if self.keep_store:
                    self._stop()  # a clean stop: the journal is on disk when the check's server starts on the volume
                else:
                    tl.remove_container(self.cname, check=False)
            if getattr(self, "run_vol", None) and not self.keep_store:
                tl._sh("docker", "volume", "rm", "-f", self.run_vol, check=False)

    def version(self):
        return "mongodb " + self.cl.server_info()["version"] + " image " + MONGO_IMAGE.split("@")[-1][:19]

    def settings(self):
        """Asked from the running server and the collection handle, never assumed."""
        wc = self.handles["orders"].write_concern.document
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
            "collections": len(self.handles),
            "replica_set_members": len(adm.command("replSetGetStatus")["members"]),
        }

    def expected_settings(self):
        return {
            **self.CLASS_SETTINGS[self.durability],
            "wiredTigerCacheSizeGB": cache_gb(self.mem_gb),
            "collections": len(self.schema.LOAD_ORDER),
            "replica_set_members": 1,
        }

    # ------------------------------------------------------------ the 22 queries
    def run_query(self, n, stmts):
        coll, pipeline, cols, scalar, tokens = mq.QUERIES[n]
        nat.check_params(n, stmts, tokens)
        # the handle's codec writes the pipeline's decimals as `Decimal128` and reads them back
        return nat.to_rows(self.handles[coll].aggregate(pipeline, allowDiskUse=True), cols, scalar)

    # ------------------------------------------------------------ the OLTP statements
    def op_insert(self, table, docs):
        if len(docs) == 1:
            self.handles[table].insert_one(dict(docs[0]), session=self.sess)
        else:
            self.handles[table].insert_many([dict(d) for d in docs], ordered=False, session=self.sess)

    def op_get(self, table, keycol, key, col):
        names = [c for c, _ in self.schema.TABLES[table]]
        # every row of the key, as the SQL statement gives them: an order has several lineitems
        docs = self.handles[table].find({keycol: key}, {"_id": 0}, session=self.sess)
        return [(d[col],) if col else tuple(d[c] for c in names) for d in docs]

    def op_inc(self, table, col, delta, keycol, key):
        self.handles[table].update_one({keycol: key}, {"$inc": {col: delta}}, session=self.sess)

    def op_delete(self, table, keycol, key):
        self.handles[table].delete_many({keycol: key}, session=self.sess)

    def op_count_in(self, table, col, keys):
        return self.handles[table].count_documents({col: {"$in": keys}})

    def op_aggregates(self, table, cols):
        grp = {"_id": None}
        for i, c in enumerate(cols):
            grp[f"a{i}"] = {"$sum": 1} if c == "*" else {"$sum": f"${c}"}
        d = next(iter(self.handles[table].aggregate([{"$group": grp}])), None) or {}
        return [d.get(f"a{i}", 0) for i in range(len(cols))]

    def client_connect(self, writes):
        import pymongo

        self.cl = pymongo.MongoClient(
            f"mongodb://127.0.0.1:{self.port}/?directConnection=true", retryReads=False, retryWrites=False
        )
        self.db = self.cl[DBNAME]
        self.sess = None
        self._handles()

    def _handles(self):
        from pymongo import WriteConcern

        wc = WriteConcern(w=1, j=(self.durability == tl.CLASS_STRICT))
        self.handles = {
            t: self.db.get_collection(t, write_concern=wc, codec_options=exact_codec()) for t in self.schema.LOAD_ORDER
        }

    def client_close(self):
        self.cl.close()

    def is_conflict(self, exc):
        # the label the driver documents for a whole transaction to run again (write conflicts between transactions); an unknown commit result is not replayed
        label = getattr(exc, "has_error_label", None)
        return bool(label) and label("TransientTransactionError")

    def begin(self):
        from pymongo import WriteConcern

        self.sess = self.cl.start_session()
        from pymongo.read_concern import ReadConcern

        self.sess.start_transaction(
            read_concern=ReadConcern(self.read_concern),
            write_concern=WriteConcern(w=1, j=(self.durability == tl.CLASS_STRICT)),
        )

    def commit(self):
        sess, self.sess = self.sess, None
        try:
            sess.commit_transaction()
        finally:
            sess.end_session()

    def rollback(self):
        sess, self.sess = self.sess, None
        if sess is not None:
            try:
                sess.abort_transaction()
            finally:
                sess.end_session()
