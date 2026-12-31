"""ArangoDB in the table lanes (TPC-H, humemai/mmdbbench#328). A served multi-model engine: a container of the pinned image, one container per run on a copy of the loaded volume, the
vendor's Python client `python-arango` over HTTP. Registered in `table_engines.py` (`ENGINES`; import `table_engines`, not this file).

The engine does not take SQL: the 22 queries are AQL (`table_arango_queries.py`, one form `aql`, outcome `rewrite` in the lane's vocabulary) and the OLTP statements are AQL statements
or document calls through the seven operations of `table_native.py`. Every query has a form in AQL, so no query of this class is `cannot express`.

  image       the pinned `arangodb@sha256:93c1d1d3...` (3.12.15, the pin of the document lanes and of the durability audit), the image's own `arangod --server.options-api admin` (only so that
              the settings can be read back from `/_admin/options`; it changes no behaviour). The memory budget is given the way the document lanes give it: `--memory` and the documented
              `ARANGODB_OVERRIDE_DETECTED_TOTAL_MEMORY` and `ARANGODB_OVERRIDE_DETECTED_NUMBER_OF_CORES`, so that the vendor's proportions apply to the cell's budget and not to the host's.
  collections one per TPC-H table in the database `tpch`, one document per row with the table's column names as attributes, `_key` set to the primary key where it is one column (a lookup by key is a lookup by `_key`, the vendor's recommended form; a part of a composite key is a filter on its persistent index). Dates are ISO text and decimals doubles,
              as in the other classes.
  indexes     the lane's one list (`table_tpch.INDEXES`) as persistent indexes, the unique ones `unique`, built after the load.
  load        `POST /_api/import` through `import_bulk` (the endpoint `arangoimport` uses), 5,000 documents per call, `waitForSync=false`, row counts checked against the files.
  durability  class `bounded`: `waitForSync=false` on every collection and `rocksdb.sync-interval` at its default of 100 ms; the check cell at `strict`: `waitForSync=true`, which makes the server
              sync the write-ahead log before it acknowledges a write (design 6.6). The property is read back from every collection (`properties()`), the interval from `/_admin/options`.
  transactions the statements of a transactional cell (`read_modify_write`, `tpch_rf1`, `tpch_rf2`) run in one stream transaction (`has_txn` is True, humemai/mmdbbench#547): `begin` opens it
              with `db.begin_transaction` over HTTP (`POST /_api/transaction/begin`), every AQL statement and document call of the cell goes through it, `commit` is `PUT /_api/transaction/<id>`
              and a failure inside the cell is `rollback`, `DELETE /_api/transaction/<id>` (the vendor's documentation, "Stream Transactions"). A stream transaction needs every collection
              declared up front: the class declares the eight tables for read and write. Outside `begin` and `commit` (the single-statement cells) a statement is atomic on its own, as a
              single-server AQL write is. `TXN_CHECK` makes the adapter job run a `read_modify_write` whose second write fails and check that the first one is gone.
"""

import json
import os

import subprocess
import time
import uuid

import arango_common
import table_engines as tl
import memory_peak  # noqa: E402
import hostjob  # noqa: E402
import table_arango_queries as aq
import table_mongo_queries as mq
import table_native as nat
import table_tpch as tpch

ARANGO_IMAGE = os.environ.get(
    "TABLELANES_ARANGO_IMAGE", "arangodb@sha256:93c1d1d36b7e6882f85b9b6fc4c48d2a724f25be4608d54497b481cfdaa56975"
)
PASSWORD = "dbbenchpass"  # the image's own ARANGO_ROOT_PASSWORD, as in every other ArangoDB arm of the harness
DBNAME = "tpch"
BATCH = 5000
IMAGE = ""


def cpu_count(spec):
    """The cores of a cell placed on the cpu list `spec` (`hostjob.cores_of`: its share under the queue)."""
    return hostjob.cores_of(spec)


def with_key(schema, table, doc):
    """The document with its `_key` set to the primary key where that is one column (ArangoDB's key is a string), so a lookup by key is a lookup by `_key` (humemai/mmdbbench#880)."""
    pk = schema.PRIMARY_KEYS[table]
    if len(pk) == 1:
        doc["_key"] = str(doc[pk[0]])
    return doc


class ArangoEngine(nat.NativeMixin, tl.Engine):
    STORED_TYPES = (
        "money and rates double, dates and time stamps ISO text: ArangoDB has no exact decimal type and no date type"
    )
    SERVER_FLAGS = ()  # arguments of `arangod` after `--server.options-api admin` (the text search lane adds `--vector-index true`, the opt-in of the vector index in 3.12)
    name = "arangodb"
    klass = "served"
    has_txn = True
    TXN_CHECK = True
    TPCC = True
    FORM = "aql"
    DESIGN_ROW = "arangodb"
    CLASS_SETTINGS = {
        tl.CLASS_BOUNDED: {"waitForSync": False, "rocksdb.sync-interval": 100},
        tl.CLASS_STRICT: {"waitForSync": True, "rocksdb.sync-interval": 100},
    }
    run_stats = tl.PostgresEngine.run_stats  # the container's cgroup counters (reads `self.cname`)

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.client = self.db = None
        self.txn = None  # the open stream transaction between `begin` and `commit` or `rollback`

    def index_plan(self):
        return [f"persistent {t}({', '.join(c)}){' unique' if u else ''}" for t, c, u in self.schema.INDEXES]

    # ------------------------------------------------------------ the container
    def _env(self):
        return [
            "-e",
            f"ARANGO_ROOT_PASSWORD={PASSWORD}",
            *arango_common.env_flags(cpu_count(self.cpus), self.mem_gb),
        ]

    def _start(self, volume):
        cname = f"tl-arango-{uuid.uuid4().hex[:10]}"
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
            *self._env(),
            "-v",
            f"{volume}:/var/lib/arangodb3",
            "-p",
            "127.0.0.1::8529",
            ARANGO_IMAGE,
            "arangod",
            "--server.options-api",
            "admin",
            *arango_common.pool_flags(tl.cores_of(self.cpus)),
            *self.SERVER_FLAGS,
        ]
        self.cname = cname  # recorded before the container exists, so close() removes it however `docker run -d` ends
        with tl.term_deferred():
            r = subprocess.run(args, capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError("docker run failed: " + r.stderr.strip()[:300])
        self.port = int(tl._sh("docker", "port", cname, "8529/tcp").stdout.split()[0].split(":")[-1])
        from arango import ArangoClient

        self.client = ArangoClient(hosts=f"http://127.0.0.1:{self.port}", request_timeout=None)
        deadline = time.time() + 600
        while True:
            try:
                self.sysdb = self.client.db("_system", username="root", password=PASSWORD, verify=True)
                return
            except Exception:
                if time.time() > deadline:
                    raise RuntimeError(
                        "arangodb did not start: "
                        + tl._sh("docker", "logs", "--tail", "5", cname, check=False).stderr[-300:]
                    )
                time.sleep(0.5)

    def _stop(self):
        if getattr(self, "cname", None):
            tl._sh("docker", "stop", "-t", "120", self.cname, check=False)
            tl.remove_container(self.cname, check=False)

    def _connect(self):
        self.db = self.client.db(DBNAME, username="root", password=PASSWORD, verify=True)

    def _load_data(self, data_dir):
        """The collections and then the indexes into the open database. Returns the row count of each table and the seconds of the index build."""
        counts = {}
        for t in self.schema.LOAD_ORDER:
            col = self.db.create_collection(t, sync=False)
            names = [c for c, _ in self.schema.TABLES[t]]
            batch, n = [], 0
            for row in self.schema.read_table(os.path.join(data_dir, f"{t}.tbl"), t, as_decimal=False):
                batch.append(with_key(self.schema, t, dict(zip(names, row))))
                n += 1
                if len(batch) >= BATCH:
                    self._import(col, batch)
                    batch = []
            if batch:
                self._import(col, batch)
            counts[t] = n
            memory_peak.stage("check")
            want = sum(1 for _ in open(os.path.join(data_dir, f"{t}.tbl"), "rb"))
            if col.count() != want:
                raise SystemExit(f"{t}: stored {col.count()} of {want} rows, the load lost records")
            memory_peak.resume("data")
        t_ix = time.time()
        memory_peak.stage("index")
        for t, cols, uniq in self.schema.INDEXES:
            self.db.collection(t).add_persistent_index(
                fields=list(cols), unique=uniq, name=tpch.index_name(t, cols, uniq)
            )
        index_s = time.time() - t_ix
        memory_peak.stage("check")
        return counts, index_s

    # ------------------------------------------------------------ load and open
    def load(self, data_dir, store):
        os.makedirs(store, exist_ok=True)
        vol = f"tl_arango_golden_{uuid.uuid4().hex[:8]}"
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, vol)
        t0 = time.time()
        memory_peak.stage("data")
        ok = False
        try:
            self._start(vol)
            self.sysdb.create_database(DBNAME)
            self._connect()
            version = self.db.version()
            counts, index_s = self._load_data(data_dir)
            self.client.close()
            self.db = None
            self._stop()
            ok = True
        finally:  # a failed load must not leave its container or its volume behind
            if not ok:
                self.db = None
                tl.remove_container(getattr(self, "cname", "none"), check=False)
                tl._sh("docker", "volume", "rm", "-f", vol, check=False)
        with open(os.path.join(store, "store.json"), "w") as fh:
            json.dump({"volume": vol, "image": ARANGO_IMAGE}, fh)
        return {
            "build_s": time.time() - t0,
            "index_s": index_s,
            "rows": counts,
            "volume": vol,
            "indexes": self.index_plan(),
            "server_version": version,
            "ingest_path": f"`POST /_api/import` (the endpoint `arangoimport` uses) through `import_bulk`, {BATCH} documents per call, `waitForSync=false`, one collection per table; "
            f"persistent indexes after the load",
        }

    @staticmethod
    def _import(col, batch):
        r = col.import_bulk(batch, halt_on_error=True, details=False, sync=False)
        if r.get("errors") or r.get("created") != len(batch):
            raise SystemExit(f"the import of {len(batch)} documents answered {r}")

    def open(self, store, run_dir, writable):
        vol = json.load(open(os.path.join(store, "store.json")))["volume"]
        self.run_vol = f"tl_arango_run_{uuid.uuid4().hex[:10]}"
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, self.run_vol)
        r = tl.copy_volume(vol, self.run_vol, ARANGO_IMAGE, self.mem_gb)
        self.clone_checked(r)
        self._start(self.run_vol)
        self._connect()
        for t in (
            self.schema.LOAD_ORDER
        ):  # the class of the run, set explicitly on every collection and read back in `settings`
            self.db.collection(t).configure(sync=self.CLASS_SETTINGS[self.durability]["waitForSync"])

    def reopen(self, run_dir, run_vol):
        self.run_vol = run_vol
        self._start(run_vol)
        self._connect()

    def close(self):
        try:
            if self.client:
                self.client.close()
        finally:
            self.client = self.db = None
            if getattr(self, "cname", None):
                if self.keep_store:
                    self._stop()  # a clean stop: the write-ahead log is on disk when the check's server starts on the volume
                else:
                    tl.remove_container(self.cname, check=False)
            if getattr(self, "run_vol", None) and not self.keep_store:
                tl._sh("docker", "volume", "rm", "-f", self.run_vol, check=False)

    def _options(self):
        import requests

        r = requests.get(f"http://127.0.0.1:{self.port}/_admin/options", auth=("root", PASSWORD), timeout=30)
        r.raise_for_status()
        o = r.json()
        return o.get("options", o)

    def version(self):
        return f"arangodb {self.db.version()} image {ARANGO_IMAGE.split('@')[-1][:19]}"

    def settings(self):
        o = self._options()
        sync = {bool(self.db.collection(t).properties().get("sync")) for t in self.schema.LOAD_ORDER}
        out = {
            "waitForSync": sync.pop() if len(sync) == 1 else "mixed",
            "rocksdb.sync-interval": o.get("rocksdb.sync-interval"),
            "collections": len(self.schema.LOAD_ORDER),
        }
        for k in (
            "rocksdb.block-cache-size",
            "rocksdb.total-write-buffer-size",
            "cache.size",
            "server.maximal-threads",
            "server.io-threads",
        ):
            out[k] = o.get(k)
        out["OMP_NUM_THREADS"] = arango_common.server_env(cpu_count(self.cpus))["OMP_NUM_THREADS"]
        return out

    def expected_settings(self):
        return {**self.CLASS_SETTINGS[self.durability], "collections": len(self.schema.LOAD_ORDER)}

    def settings_ok(self):
        ok, bad = super().settings_ok()
        got = self.settings()
        pools = sum(
            int(got.get(k) or 0) for k in ("rocksdb.block-cache-size", "rocksdb.total-write-buffer-size", "cache.size")
        )
        if pools > int(self.mem_gb) * 1024**3:
            bad["memory pools"] = (
                pools,
                f"at most {int(self.mem_gb) * 1024**3}",
            )  # an override of the detected memory that did not take
        return (not bad), bad

    # ------------------------------------------------------------ the 22 queries
    def aql(self, query, **bind):
        return list((self.txn or self.db).aql.execute(query, bind_vars=bind, batch_size=10000))

    def run_query(self, n, stmts):
        nat.check_params(n, stmts, mq.QUERIES[n][4])
        return [tuple(r) for r in self.aql(aq.AQL[n])]

    def run_stream_query(self, bindings, index, n, stmts):
        query, params = bindings.request("aql", index, n, stmts)
        return [tuple(r) for r in self.aql(query, **params)]

    # ------------------------------------------------------------ the OLTP statements
    def op_insert(self, table, docs):
        col = (self.txn or self.db).collection(table)
        if len(docs) == 1:
            col.insert(with_key(self.schema, table, dict(docs[0])), silent=True)
        else:
            res = col.insert_many([with_key(self.schema, table, dict(d)) for d in docs], silent=True)
            bad = [r for r in res if isinstance(r, Exception)] if isinstance(res, list) else []
            if bad:
                raise RuntimeError(f"{len(bad)} of {len(docs)} documents rejected, first: {bad[0]}")

    @staticmethod
    def _by(table, keycol, key):
        """(the filter, the bound value) of a statement that takes one row by `keycol`: where the key is the whole primary key, `_key` (the vendor's documented lookup, a read of the primary
        index, the key a string); a part of a composite key (`l_orderkey` of lineitem) is a filter on the persistent index of that column (humemai/mmdbbench#880)."""
        return ("d._key", str(key)) if tpch.whole_key(table, keycol) else (f"d.{keycol}", key)

    def op_get(self, table, keycol, key, col):
        names = [c for c, _ in self.schema.TABLES[table]]
        by, k = self._by(table, keycol, key)
        rows = self.aql(f"FOR d IN {table} FILTER {by} == @k RETURN d", k=k)
        return [(r[col],) if col else tuple(r[c] for c in names) for r in rows]

    def op_inc(self, table, col, delta, keycol, key):
        by, k = self._by(table, keycol, key)
        self.aql(
            f"FOR d IN {table} FILTER {by} == @k UPDATE d WITH {{{col}: d.{col} + @delta}} IN {table}", k=k, delta=delta
        )

    def op_delete(self, table, keycol, key):
        by, k = self._by(table, keycol, key)
        self.aql(f"FOR d IN {table} FILTER {by} == @k REMOVE d IN {table}", k=k)

    def op_count_in(self, table, col, keys):
        return self.aql(f"RETURN LENGTH(FOR d IN {table} FILTER d.{col} IN @keys RETURN 1)", keys=keys)[0]

    def op_aggregates(self, table, cols):
        agg = ", ".join(f"a{i} = " + ("COUNT(1)" if c == "*" else f"SUM(d.{c})") for i, c in enumerate(cols))
        return list(
            self.aql(
                f"FOR d IN {table} COLLECT AGGREGATE {agg} RETURN [{', '.join(f'a{i}' for i in range(len(cols)))}]"
            )[0]
        )

    def client_connect(self, writes):
        from arango import ArangoClient

        self.client = ArangoClient(hosts=f"http://127.0.0.1:{self.port}", request_timeout=None)
        self._connect()
        self.txn = None

    def client_close(self):
        self.client.close()

    def is_conflict(self, exc):
        return getattr(exc, "error_code", None) == 1200  # ERROR_ARANGO_CONFLICT, "write-write conflict"

    def begin(self):
        tables = list(self.schema.LOAD_ORDER)
        self.txn = self.db.begin_transaction(read=tables, write=tables)

    def commit(self):
        txn, self.txn = self.txn, None
        txn.commit_transaction()

    def rollback(self):
        txn, self.txn = self.txn, None
        if txn is not None:
            txn.abort_transaction()
