"""ArangoDB in the document lanes: one served engine (container, pinned by digest), works stored as documents in a collection `works`, queried in AQL and
through the document API of the server, one native form per cell.

This is one engine among the peers of the lane. Nothing here is a claim about its quality: it records what the class does and why.

Roster and pin: image `arangodb@sha256:93c1d1d3...` (3.12.15, COMPARATORS.md), Python client `python-arango==8.4.0` (an HTTP client: the engine has no in-process mode).
Registered in `document_engines.py` (`ENGINES`); every cell the class cannot answer ends `cannot express` with the error text, never a missing row.

What is chosen, and why (the same tuning rules as every engine of the lane, PREREG section 3):

* Server: the image's own entrypoint, `arangod --server.options-api admin`. The option only lets the root user read `/_admin/options` (the default needs a superuser
  JWT); it is how the settings below are READ BACK from the running server and changes no behaviour. The vector index option (`--vector-index true`) of the
  vector lanes is not set: no document cell uses a vector index. Storage is RocksDB, the only engine of 3.12.
* Memory budget: the container is capped at the cell's budget (`--memory`), and the server is told the same number through the documented environment variable
  `ARANGODB_OVERRIDE_DETECTED_TOTAL_MEMORY` (and `ARANGODB_OVERRIDE_DETECTED_NUMBER_OF_CORES` for the cpus of the cell). Without it the server sizes its RocksDB block
  cache, write buffers and document cache from the HOST's memory (read back on the laptop: 9.1 GB block cache and 12.2 GB of write buffers in a 4 GB container). With
  it the vendor's own proportions apply to the budget (read back at a 4 GiB budget: block cache 15 percent, total write buffers 20 percent, document cache 12.5
  percent), which is what "the memory budget of the cell in the vendor's proportion" means here. `settings_ok` fails the run when the three sum to more than the
  budget, which is what an override that did not take looks like.
* Documents: collection `works`, the work's own `id` string kept as an attribute (the work is loaded as published) and a `_key` derived from it by `key_of`
  (ArangoDB keys cannot hold `/`: `https://openalex.org/W123` becomes `W123`; any other id is escaped injectively). A read returns the work without `_key`,
  `_id` and `_rev`, which are the engine's own bookkeeping.
* Bulk load: the server's import endpoint (`POST /_api/import`, the one `arangoimport` uses) through `import_bulk`, batches of 2,000 works, one collection, no
  index during the load. Indexes are created after the load, like every engine of the lane (`index_plan`).
* Indexes (persistent indexes, the documented kind for equality, range and sort; created after the load): `(type, publication_year, cited_by_count)` for D08;
  `(cited_by_count)` for D09; `(open_access.oa_status, publication_year)` for D10, an index on a nested path; the array index `(topics[*].id)` for D11, which is
  how the vendor documents membership in an array of objects; `(ids.doi)` for D13, an anchored `LIKE` that the optimizer serves from the index (`STARTS_WITH` is a scan on 3.12.14, read from EXPLAIN). D12 is a full
  aggregation by nature (`COLLECT`). `SCAN_CELLS` names the cells for which EXPLAIN (`explain`) shows no index: none, on the smoke data and at 20,000 works.
* One native form per cell: D01 `collection.get`; D02 and D03 `insert` and `insert_many` of the document API (one call of 1,000 works); D04a `update` with
  `mergeObjects` (a nested partial update by the document API); D04b, D05, D07a one AQL statement that runs on the server (`UPDATE`, `REMOVE`); D06 an insert
  with `overwriteMode=update` (the documented upsert of the document API; an AQL `UPSERT` is the second form); D07b `delete`; D08 to D13 one AQL query with bind
  variables. The client-side read-modify-write `d04b_rewrite`, `d05_rewrite` is tried only when the AQL form does not answer.
* Durability, class `bounded` (the default of the lane; design 3.0 and 6.6): `waitForSync=false` on the collection, set explicitly when the collection is created and
  again when a run opens it, and `rocksdb.sync-interval` at its default of 100 ms (the loss window of 6.6), both READ BACK (`properties()` and `/_admin/options`).
  The check cell, D02 at `strict`, sets `waitForSync=true` on the collection, which makes the server sync the write-ahead log before it acknowledges a write.
  A read has no class. The flag column of 6.6 for this engine is none.
* Writes run on a fresh copy of the loaded volume, as PostgreSQL does (`open`): stopped cleanly after the load, copied by `cp -a`, started again.
* Capabilities (never timed): replace a document (`replace`), rollback (a stream transaction, aborted), distinct nested values (AQL `RETURN DISTINCT`), a join-like
  lookup (a nested `FOR` with a filter on `_key`), time to live (a TTL index on a scratch collection and a wait for the server's TTL thread; the check is that the
  document disappears), text search (not run here, it belongs to the text lane).
"""

import json
import os

import re
import subprocess
import sys
import time
import uuid
from contextlib import contextmanager

HERE = os.path.dirname(os.path.abspath(__file__))
TL = os.path.join(os.path.dirname(HERE), "table_lanes")
for p_ in (HERE, TL):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import document_data as data  # noqa: E402
import document_base as de  # noqa: E402  (DocBase; the registry document_engines imports this file at its end)
import document_indexes as idx  # noqa: E402
import table_engines as tl  # noqa: E402
import memory_peak  # noqa: E402
import hostjob  # noqa: E402
import arango_common  # noqa: E402

# arangodb:3.12.15 by digest: the tag can move, the digest cannot (COMPARATORS.md, runner.py "arangodb_tpc").
ARANGO_IMAGE = os.environ.get(
    "DOCLANES_ARANGO_IMAGE", "arangodb@sha256:93c1d1d36b7e6882f85b9b6fc4c48d2a724f25be4608d54497b481cfdaa56975"
)
PASSWORD = "dbbenchpass"  # the image's own ARANGO_ROOT_PASSWORD, as in every other ArangoDB arm of the harness
DBNAME = "works"
COLLECTION = "works"
LOAD_BATCH = 2000
IDS_CHUNK = 500
OA = "https://openalex.org/"
TTL_WAIT_S = 90  # the TTL thread runs every 30 s (`ttl.frequency` 30000 ms)

# AQL and server error numbers that say the statement or the function does not exist (a syntax-like error: the cell is `cannot express`, not `error`)
SYNTAX_ERRORS = {1501, 1540, 1541, 1542}


def key_of(work_id):
    """The `_key` of a work: ArangoDB keys hold letters, digits and `_-:.@()+,=;$!*'%`, not `/`. An OpenAlex id (`https://openalex.org/W123`) becomes `W123`; any other
    id is written as `x:` plus its characters, every one outside letters, digits, `_`, `.` and `-` as `:<hex code point>;`. The two forms cannot collide (the first
    has no `:`) and the second is injective, so two works never share a key."""
    if work_id.startswith(OA) and re.fullmatch(r"[A-Za-z0-9_-]+", work_id[len(OA) :]):
        return work_id[len(OA) :]
    return "x:" + "".join(c if (c.isascii() and (c.isalnum() or c in "_.-")) else f":{ord(c):x};" for c in work_id)


def cpu_count(spec):
    """The cores of a cell placed on the cpu list `spec` (`hostjob.cores_of`: its share under the queue)."""
    return hostjob.cores_of(spec)


class DocArango(de.DocBase, tl.Engine):
    name = "arangodb"
    klass = "served"
    ph = "@"
    has_txn = True
    SCAN_CELLS = {"D15"}
    FORMS = {"D04b": ["d04b", "d04b_rewrite"], "D05": ["d05", "d05_rewrite"], "D06": ["d06", "d06_aql"]}
    REPLACE_STMT = "collection.replace(document) (PUT /_api/document/works/{key})"
    # `waitForSync` is the property of the collection; `rocksdb.sync-interval` (ms) is the server's background sync of the write-ahead log, read back and not set
    DESIGN_ROW = "arangodb"
    CLASS_SETTINGS = {
        tl.CLASS_BOUNDED: {"waitForSync": False, "rocksdb.sync-interval": 100},
        tl.CLASS_STRICT: {"waitForSync": True, "rocksdb.sync-interval": 100},
    }
    TABLE = COLLECTION

    # ------------------------------------------------------------ container and connection

    def _env(self):
        return [
            "-e",
            f"ARANGO_ROOT_PASSWORD={PASSWORD}",
            *arango_common.env_flags(cpu_count(self.cpus), self.mem_gb),
        ]

    def _start(self, volume, flags=()):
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
            *flags,
        ]
        r = subprocess.run(args, capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError("docker run failed: " + r.stderr.strip()[:300])
        self.cname = cname
        self.port = int(tl._sh("docker", "port", cname, "8529/tcp").stdout.split(":")[-1].strip())
        self.client = arango_common.client(f"http://127.0.0.1:{self.port}")
        deadline = time.time() + 600
        while True:
            try:
                self.sysdb = self.client.db("_system", username="root", password=PASSWORD, verify=True)
                return self.sysdb
            except Exception:
                if time.time() > deadline:
                    raise RuntimeError(
                        "arangodb did not start: "
                        + tl._sh("docker", "logs", "--tail", "5", cname, check=False).stderr[-300:]
                    )
                time.sleep(0.5)

    def _stop(self):
        tl._sh("docker", "stop", "-t", "120", self.cname)
        tl.remove_container(self.cname, check=True)

    def _connect(self):
        self.db = self.client.db(DBNAME, username="root", password=PASSWORD, verify=True)
        self.col = self.db.collection(COLLECTION)

    def _volume_bytes(self, vol):
        r = tl._sh(
            "docker",
            "run",
            *tl.JOB_LABEL,
            "--rm",
            *tl.memory_flags(tl.HELPER_MEMORY),
            "--label",
            tl.LABEL,
            "--label",
            tl.RUN_LABEL,
            "--entrypoint",
            "du",
            "-v",
            f"{vol}:/v:ro",
            ARANGO_IMAGE,
            "-sb",
            "/v",
            check=False,
        )
        try:
            return int(r.stdout.split()[0])
        except Exception:
            return None

    # ------------------------------------------------------------ load and open

    def load_files(self, root):
        return data.files_of(root, "load")

    def index_plan(self):
        """The lane's one list (document_indexes.py) as persistent indexes, `id` last. A persistent index has no direction per field in 3.12, so `cited_by_count` of `ix_ty` is ascending
        and D08's `SORT cited_by_count DESC, id` is answered by the index only as far as its plan says (the plan table of humemai/mmdbbench#880)."""
        return (
            ["works(_key) primary index (automatic)"]
            + [f"persistent {n}({', '.join(idx.fields(n))}): {q}" for n, _, q in idx.LIST if n != "ix_authors"]
            + [
                "D15 is a scan: a persistent index takes one `[*]` expansion, and D15 needs two fields of one element of `authorships`"
            ]
        )

    def load(self, data_dir, store):
        os.makedirs(store, exist_ok=True)
        vol = f"tl_arango_golden_{uuid.uuid4().hex[:8]}"
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, vol)
        t0 = time.time()
        memory_peak.stage("data")
        self._start(vol)
        try:
            self.sysdb.create_database(DBNAME)
            self._connect()
            col = self.db.create_collection(COLLECTION, sync=self.CLASS_SETTINGS[tl.CLASS_BOUNDED]["waitForSync"])
            n = self.import_works(col, (d for _, d, _ in data.iter_docs(self.load_files(data_dir))))
            stored = memory_peak.aside("check", col.count)
            if stored != n:
                raise SystemExit(f"stored {stored} of {n} works, the load lost records")
            t_load = time.time() - t0
            t1 = time.time()
            memory_peak.stage("index")
            self.create_indexes(col)
            index_s = time.time() - t1
            memory_peak.stage("check")
        finally:
            try:
                self._stop()
            except Exception:
                tl.remove_container(self.cname, check=False)
        with open(os.path.join(store, "store.json"), "w") as fh:
            json.dump({"volume": vol, "image": ARANGO_IMAGE}, fh)
        return {
            "build_s": time.time() - t0,
            "load_s": t_load,
            "index_s": index_s,
            "rows": {"works": n},
            "volume": vol,
            "store_apparent_bytes": self._volume_bytes(vol),
            "indexes": self.index_plan(),
            "ingest_path": f"`POST /_api/import` (the endpoint `arangoimport` uses) through `import_bulk`, batches of {LOAD_BATCH}, `waitForSync=false`, indexes after the load",
        }

    def import_works(self, col, works):
        """Every work into `col`, each under its `_key`, in batches. Return the number sent."""
        n, batch = 0, []
        for d in works:
            d["_key"] = key_of(d["id"])
            batch.append(d)
            if len(batch) >= LOAD_BATCH:
                self._import(col, batch)
                n += len(batch)
                batch = []
        if batch:
            self._import(col, batch)
            n += len(batch)
        return n

    @staticmethod
    def create_indexes(col):
        for name, fields, _ in idx.LIST:
            if name == "ix_authors":  # one `[*]` per persistent index: D15 is a scan
                continue
            col.add_persistent_index(fields=list(fields), name=name)

    @staticmethod
    def _import(col, batch):
        r = col.import_bulk(batch, halt_on_error=True, details=False, sync=False)
        if r.get("errors") or r.get("created") != len(batch):
            raise SystemExit(f"the import of {len(batch)} works answered {r}")

    def open(self, store, run_dir, writable):
        vol = json.load(open(os.path.join(store, "store.json")))["volume"]
        self.run_vol = f"tl_arango_run_{uuid.uuid4().hex[:10]}"
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, self.run_vol)
        r = tl.copy_volume(vol, self.run_vol, ARANGO_IMAGE, self.mem_gb)
        self.clone_checked(r)
        self._start(self.run_vol)
        self._connect()
        # the class of the run, set explicitly on the collection (the setting is the collection's, so it is read back from it in `settings`)
        self.col.configure(sync=self.CLASS_SETTINGS[self.durability]["waitForSync"])
        self.cx = self.db

    def client_connect(self, writes):
        self.client = arango_common.client(f"http://127.0.0.1:{self.port}")
        self._connect()

    def client_close(self):
        self.client.close()

    def is_conflict(self, exc):
        return getattr(exc, "error_code", None) == 1200  # ERROR_ARANGO_CONFLICT, "write-write conflict"

    def close(self):
        try:
            self.cx = None
        finally:
            if getattr(self, "cname", None):
                tl.remove_container(self.cname, check=False)
            if getattr(self, "run_vol", None):
                tl._sh("docker", "volume", "rm", "-f", self.run_vol, check=False)

    run_stats = (
        tl.PostgresEngine.run_stats
    )  # the container's cgroup: peak memory, cpu time, bytes moved (it reads `self.cname` only)

    # ------------------------------------------------------------ what the server reports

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
        out = {
            "waitForSync": bool(self.col.properties().get("sync")),
            "rocksdb.sync-interval": o.get("rocksdb.sync-interval"),
        }
        for k in (
            "rocksdb.block-cache-size",
            "rocksdb.total-write-buffer-size",
            "cache.size",
            "ttl.frequency",
            "server.maximal-threads",
            "server.io-threads",
        ):
            out[k] = o.get(k)
        out["OMP_NUM_THREADS"] = arango_common.server_env(cpu_count(self.cpus))["OMP_NUM_THREADS"]
        return out

    MEMORY_KEYS = ("rocksdb.block-cache-size", "rocksdb.total-write-buffer-size", "cache.size")

    def settings_ok(self):
        ok, bad = super().settings_ok()
        got = self.settings()
        pools = sum(int(got.get(k) or 0) for k in self.MEMORY_KEYS)
        if pools > int(self.mem_gb) * 1024**3:
            bad["memory pools"] = (pools, f"at most {int(self.mem_gb) * 1024**3}")
        return (not bad), bad

    def is_syntax_error(self, exc):
        return getattr(exc, "error_code", None) in SYNTAX_ERRORS

    # ------------------------------------------------------------ AQL helpers

    def aql(self, query, **bind):
        return list(self.db.aql.execute(query, bind_vars=bind))

    def explain(self, query, **bind):
        """The plan of a query (EXPLAIN): the index nodes it uses and whether it scans the collection."""
        plan = self.db.aql.explain(query, bind_vars=bind)
        plan = plan[0] if isinstance(plan, list) else plan
        nodes = plan["nodes"]
        return {
            "indexes": [x for n in nodes if n["type"] == "IndexNode" for x in [i["name"] for i in n["indexes"]]],
            "scan": any(n["type"] == "EnumerateCollectionNode" for n in nodes),
        }

    # ------------------------------------------------------------ the lane's shared reads (state checks)

    def present_ids(self, ids):
        out = []
        for i in range(0, len(ids), IDS_CHUNK):
            keys = [key_of(x) for x in ids[i : i + IDS_CHUNK]]
            out += self.aql("FOR k IN @keys FOR d IN works FILTER d._key == k RETURN d.id", keys=keys)
        return out

    def count(self):
        return int(self.col.count())

    # ------------------------------------------------------------ the thirteen queries

    # A lookup by `_key` is the form the vendor documents for a read by key (`collection.get`, the primary index); the `_key` of a work and the documents with it are made before the clock
    # (`prepare`), and the forms below take the `_key` where they act on one work.
    def prep_d01(self, key):
        return (key_of(key),)

    def prep_d02(self, doc):
        return ({**doc, "_key": key_of(doc["id"])},)

    def prep_d03(self, docs):
        return ([{**d, "_key": key_of(d["id"])} for d in docs],)

    def prep_d04a(self, key, status, cbc):
        return ({"_key": key_of(key), "open_access": {"oa_status": status}, "cited_by_count": cbc},)

    def prep_d04b(self, key, i, value):
        return key_of(key), i, value

    def prep_d05(self, key, keyword):
        return key_of(key), keyword

    def prep_d06(self, key, cbc, t):
        return key_of(key), key, cbc, t

    def prep_d07b(self, key):
        return (key_of(key),)

    def prep_d13(self, prefix):
        # an anchored LIKE is the form the optimizer serves from a persistent index (EXPLAIN: STARTS_WITH is a scan on 3.12.14); the prefix is escaped for LIKE's wildcards
        return (prefix.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%",)

    def d01(self, k):
        r = self.col.get(k)
        if r is None:
            return None
        for f in ("_key", "_id", "_rev"):
            r.pop(f, None)
        return r

    def d02(self, doc):
        self.col.insert(doc, silent=True)

    def d03(self, docs):
        res = self.col.insert_many(docs)
        for r in res:
            if isinstance(r, Exception):
                raise r

    def d08(self, t, y):
        return self.aql(
            "FOR d IN works FILTER d.type == @t AND d.publication_year == @y SORT d.cited_by_count DESC, d.id LIMIT 20 RETURN d.id",
            t=t,
            y=y,
        )

    def d09(self, lo, hi):
        return self.aql(
            "FOR d IN works FILTER d.cited_by_count >= @lo AND d.cited_by_count < @hi SORT d.id LIMIT 100 RETURN d.id",
            lo=lo,
            hi=hi,
        )

    def d10(self, s, y):
        return self.aql(
            "FOR d IN works FILTER d.open_access.oa_status == @s AND d.publication_year >= @y SORT d.id LIMIT 100 "
            "RETURN {id: d.id, oa_status: d.open_access.oa_status, cited_by_count: d.cited_by_count}",
            s=s,
            y=y,
        )

    def d11(self, t):
        return self.aql("FOR d IN works FILTER @t IN d.topics[*].id SORT d.id LIMIT 100 RETURN d.id", t=t)

    def d12(self):
        return [
            {"type": r["type"], "count": int(r["c"]), "sum": int(r["s"]), "avg": float(r["a"])}
            for r in self.aql(
                "FOR d IN works COLLECT t = d.type AGGREGATE c = LENGTH(1), s = SUM(d.cited_by_count), a = AVG(d.cited_by_count) SORT t RETURN {type: t, c: c, s: s, a: a}"
            )
        ]

    def d13(self, pattern):
        return self.aql("FOR d IN works FILTER LIKE(d.ids.doi, @p) SORT d.id LIMIT 100 RETURN d.id", p=pattern)

    def d14(self):
        return self.aql(
            "FOR d IN works FOR t IN (d.topics || []) COLLECT topic = t.id AGGREGATE n = LENGTH(1), s = SUM(d.cited_by_count) "
            "SORT n DESC, topic LIMIT 20 RETURN {topic: topic, works: n, citations: s}"
        )

    def d15(self, country):
        # the inline filter is evaluated per element of the array
        return self.aql(
            "FOR d IN works FILTER LENGTH(d.authorships[* FILTER CURRENT.is_corresponding == true AND @c IN CURRENT.countries]) > 0 "
            "SORT d.id LIMIT 100 RETURN d.id",
            c=country,
        )

    def d16(self, year):
        # the join is a primary-index read: the `_key` of an OpenAlex id is the id without its URL (`key_of`)
        return self.aql(
            "LET cited = (FOR d IN works FILTER d.publication_year == @y FOR r IN (d.referenced_works || []) RETURN DISTINCT r) "
            "FOR r IN cited FOR c IN works FILTER c._key == SUBSTITUTE(r, @url, '') "
            "COLLECT type = c.type WITH COUNT INTO n SORT n DESC, type RETURN {type: type, count: n}",
            y=year,
            url=OA,
        )

    def d17(self):
        return self.aql(
            "FOR d IN works FILTER d.primary_location.source.id != null "
            "COLLECT type = d.type AGGREGATE n = COUNT_DISTINCT(d.primary_location.source.id) "
            "SORT n DESC, type RETURN {type: type, sources: n}"
        )

    def d18(self, lo, hi):
        return self.aql(
            "FOR d IN works FILTER d.publication_date >= @lo AND d.publication_date < @hi "
            "COLLECT month = SUBSTRING(d.publication_date, 0, 7), type = d.type WITH COUNT INTO n "
            "SORT month, n DESC, type RETURN {month: month, type: type, count: n}",
            lo=lo,
            hi=hi,
        )

    def d19(self, s, y):
        return self.aql(
            "FOR d IN works FILTER d.open_access.oa_status == @s AND d.publication_year >= @y COLLECT WITH COUNT INTO n RETURN n",
            s=s,
            y=y,
        )[0]

    def d04a(self, update):
        self.col.update(update, merge=True, silent=True)

    def d04b(self, k, i, value):
        self.aql(
            "FOR d IN works FILTER d._key == @k LET n = LENGTH(d.authorships) "
            "UPDATE d WITH {authorships: (FOR j IN (n > 0 ? 0..n - 1 : []) RETURN j == @i ? MERGE(d.authorships[j], {is_corresponding: @v}) : d.authorships[j])} IN works",
            k=k,
            i=int(i),
            v=value,
        )

    @contextmanager
    def _txn(self):
        """A stream transaction for a rewrite's read and write. It reads one snapshot, so the write of a work that was committed
        after the read is refused as a write-write conflict."""
        txn = self.db.begin_transaction(write=COLLECTION)
        try:
            yield txn.collection(COLLECTION)
            txn.commit_transaction()
        except Exception as exc:
            try:
                txn.abort_transaction()
            except Exception as cleanup:  # the first error names the outcome (a conflict, a timeout)
                exc.add_note(f"the abort failed too: {cleanup}")
            raise

    def d04b_rewrite(self, k, i, value):
        with self._txn() as col:
            a = col.get(k)["authorships"]
            a[int(i)]["is_corresponding"] = value
            col.update({"_key": k, "authorships": a}, silent=True)

    def d05(self, k, keyword):
        self.aql(
            "FOR d IN works FILTER d._key == @k UPDATE d WITH {keywords: APPEND(NOT_NULL(d.keywords, []), [@kw]), cited_by_count: NOT_NULL(d.cited_by_count, 0) + 1} IN works",
            k=k,
            kw=keyword,
        )

    def d05_rewrite(self, k, keyword):
        with self._txn() as col:
            d = col.get(k)
            col.update(
                {
                    "_key": k,
                    "keywords": (d.get("keywords") or []) + [keyword],
                    "cited_by_count": (d.get("cited_by_count") or 0) + 1,
                },
                silent=True,
            )

    def d06(self, k, key, cbc, t):
        self.col.insert(
            {"_key": k, "id": key, "cited_by_count": cbc, "type": t},
            overwrite_mode="update",
            merge=True,
            silent=True,
        )

    def d06_aql(self, k, key, cbc, t):
        self.aql(
            "UPSERT {_key: @k} INSERT {_key: @k, id: @id, cited_by_count: @c, type: @t} UPDATE {cited_by_count: @c, type: @t} IN works",
            k=k,
            id=key,
            c=cbc,
            t=t,
        )

    def d07a(self, y, t, c):
        return len(
            self.aql(
                "FOR d IN works FILTER d.publication_year == @y AND d.type == @t AND d.cited_by_count >= @c REMOVE d IN works RETURN OLD._key",
                y=y,
                t=t,
                c=c,
            )
        )

    def d07b(self, k):
        return int(bool(self.col.delete(k, ignore_missing=True, silent=True)))

    def prep_d21(self, key, doc):
        return ({**doc, "_key": key_of(key)},)

    def d20(self, y, t, c, status):
        return len(
            self.aql(
                "FOR d IN works FILTER d.publication_year == @y AND d.type == @t AND d.cited_by_count >= @c "
                "UPDATE d WITH {open_access: {oa_status: @s}} IN works RETURN 1",
                y=y,
                t=t,
                c=c,
                s=status,
            )
        )

    def d21(self, doc):
        self.col.insert(doc, overwrite_mode="replace", silent=True)

    def replace_doc(self, key, doc):
        self.col.replace({**doc, "_key": key_of(key)}, silent=True)

    # ------------------------------------------------------------ capabilities (never timed)

    def cap_time_to_live(self, doc):
        """A TTL index on a scratch collection: a document whose timestamp is in the past must disappear. The server removes expired documents in a background thread
        that runs every `ttl.frequency` (30 s), so this waits up to `TTL_WAIT_S`."""
        name = "ttl_probe"
        if self.db.has_collection(name):
            self.db.delete_collection(name)
        c = self.db.create_collection(name)
        try:
            c.add_ttl_index(fields=["t"], expiry_time=0, name="ix_ttl")
            c.insert({"_key": "a", "t": int(time.time()) - 1}, silent=True)
            t0 = time.time()
            while c.count():
                if time.time() - t0 > TTL_WAIT_S:
                    raise RuntimeError(f"the expired document was still there after {TTL_WAIT_S} s")
                time.sleep(1)
            return f"TTL index on `t` (`expireAfter` 0): the expired document was removed by the server after {time.time() - t0:.0f} s (`ttl.frequency` {self.settings()['ttl.frequency']} ms)"
        finally:
            self.db.delete_collection(name, ignore_missing=True)

    def cap_text_search(self, doc):
        raise NotImplementedError("not run: built-in text search belongs to the text lane (design 3.4)")

    def cap_join_like(self, doc):
        n = self.aql(
            "FOR a IN works LIMIT 100 FOR b IN works FILTER b._key == a._key COLLECT WITH COUNT INTO n RETURN n"
        )[0]
        if n != 100:
            raise RuntimeError(f"the join matched {n} of 100 works")
        return "FOR a IN works LIMIT 100 FOR b IN works FILTER b._key == a._key COLLECT WITH COUNT INTO n RETURN n"

    def cap_txn_rollback(self, doc):
        n = self.count()
        txn = self.db.begin_transaction(write=COLLECTION)
        txn.collection(COLLECTION).delete(key_of(doc["id"]), silent=True)
        txn.abort_transaction()
        if self.count() != n or self.read(doc["id"]) is None:
            raise RuntimeError("the delete survived the rollback")
        return "begin_transaction(write='works') (a stream transaction); collection.delete(key); abort_transaction(); the work is still there"

    def cap_replace_document(self, doc):
        new = dict(doc, title="replaced")
        self.replace_doc(doc["id"], new)
        if not data.equal(self.read(doc["id"]), new):
            raise RuntimeError("the replaced work differs from the input")
        return self.REPLACE_STMT

    def cap_nested_distinct(self, doc):
        if not self.aql("FOR d IN works RETURN DISTINCT d.open_access.oa_status"):
            raise RuntimeError("no value")
        return "FOR d IN works RETURN DISTINCT d.open_access.oa_status"
