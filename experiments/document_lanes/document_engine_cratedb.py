"""CrateDB in the document lanes (D01 to D13 over OpenAlex works). A served SQL engine: a container of the pinned image, one container per run, the vendor's
Python client `crate` over the HTTP endpoint (`/_sql`). Registered in `document_engines.py` (`ENGINES`, after `DocBase`: import `document_engines`, not this file);
this file is the whole class.

What the class does, and why (the same text is in COMPARATORS.md, "CrateDB in the document lanes"):

  image       the pinned image `crate@sha256:978bd9be...` (6.4.7, the pin of the other lanes and of the durability audit), `-Cdiscovery.type=single-node`,
              `-Cprocessors` = the cell's cpus, `CRATE_HEAP_SIZE` the vendor's rule (`vendor_memory.cratedb_heap`: a quarter of the cap, 1 GB to 30.5 GB), `--memory` =
              `--memory-swap` = the cap, the cell's cpuset. One container per run, started from a copy of the loaded volume.
  table       created at load with `CLUSTERED INTO n SHARDS`, n = one per cpu of the cpus that run the load, 0 replicas, and RECORDED in the store (`store.json`: `shards`,
              `replicas`). The shard count is a property of the stored table, not of a cell: the same store is opened by cells of other widths (a compare slot, the whole solo
              lane), so `expected_settings` compares the read-back shards and replicas with that record, and the heap and the processors with the cell (`-Cprocessors`, the
              heap rule), which the container sets at every open. The row carries the cell's width (`cell_cpus`) beside the shards, so a reader sees a store of 4 shards
              opened by an 8 cpu cell. A store without the record is refused (load it again). The table is
              `works (id TEXT PRIMARY KEY, doc OBJECT(IGNORED) AS (...), abstract_inverted_index OBJECT(IGNORED))`: the work is one OBJECT column
              and the inverted index of its abstract is a second one. The columns the registered predicates read are declared
              (`id`, `type`, `publication_year`, `cited_by_count`, `ids.doi`, `open_access.oa_status`, `topics[].id`) and indexed by the engine's default; every other
              field is an ignored field of the object: stored with the work, returned whole by a read by key, not indexed. This is the column policy of the
              object (`IGNORED`), chosen because the engine's `DYNAMIC` policy infers a column type from the first value it sees and refuses the work after it when a
              later one has another shape (a loaded sample of OpenAlex works: 68 of 300 works refused, for a field that was `null` in one work and a list in the next),
              and because the keys of `abstract_inverted_index` are words. That one field is a column of its own, as a precaution: a re-test of the one-column layout (the field as an ignored key
              of `doc`) on 3,000 real works read every value back unchanged (0 of 3,000 differ), so the split is not a workaround for an engine fault. The class splits the work into the two columns on a write and joins them on a read. `topics` is an array of objects with a declared `id` (`DYNAMIC` for the rest of each
              element: an array of objects with a declared child returns only the declared children, so the rest of an element must be columns too). One shard per
              cpu of the cell and no replica (COMPARATORS.md, CrateDB settings table). The `id` column is the primary key of the table (the key of a work); the
              work as published, `id` included, is `doc`.
  load        the documented bulk path over HTTP: one `INSERT ... VALUES (?, ?)` with `bulk_args` (the client's `executemany`), 1,000 works per request, 4 requests in
              flight, each work sent as the parse of its published record; the result of every item of a bulk request is read (a rejected item is an error of the load,
              never skipped). `COPY FROM` is not used: it reads files on the node and maps a JSON line to the columns of the table, and a work is one object column of a
              row. Then `REFRESH TABLE` and `ANALYZE` (the settle steps of COMPARATORS.md), and a clean stop of the container so that every run copies a flushed store.
  forms       one native SQL form per workload, over the object column:
                D01 `SELECT doc ... WHERE id = ?` (a primary-key lookup, realtime)         D02 `INSERT` of the work     D03 one `INSERT` with `bulk_args` of 1,000 works
                D04a `UPDATE SET doc['open_access']['oa_status'] = ?, doc['cited_by_count'] = ?` (sub-columns, siblings kept)
                D04b `UPDATE SET doc['authorships'] = array_set(doc['authorships'], i, concat(doc['authorships'][i], {is_corresponding = ?}))` (one statement, the element
                     is rebuilt on the server); `d04b_rewrite` (read, change, write the array) is the second form
                D05 `UPDATE SET doc['keywords'] = array_append(doc['keywords'], ?), doc['cited_by_count'] = coalesce(..., 0) + 1`
                D06 `INSERT ... ON CONFLICT (id) DO UPDATE SET doc['cited_by_count'] = ?, doc['type'] = ?`    D07a `DELETE ... WHERE` the predicate, D07b `DELETE ... WHERE id = ?`
                D08 to D11, D13 `SELECT id ... WHERE` on the sub-columns, `ORDER BY` the declared columns (`cited_by_count DESC NULLS LAST`, then `id`), `LIMIT`; D11 `? = ANY(doc['topics']['id'])`;
                D13 `LIKE 'prefix%'` with the characters of the pattern escaped   D12 `GROUP BY doc['type']` with `count(*)`, `sum`, `avg`
              The harness's own execution of a request is the clock: the request, the response and the parse of its JSON are inside it for every engine.
  indexes     none are created: CrateDB has no `CREATE INDEX` (an index is chosen per column in `CREATE TABLE`), and every declared column has the engine's default
              (an inverted index for the terms and ranges, doc values for sorting and grouping). No composite index exists. `index_plan()` says so on the row.
  refresh     the engine default (1 s); no timed write asks for a refresh. A read by primary key and a write by primary key are realtime; the checks that count or scan
              (`count`, `present_ids`) run `REFRESH TABLE` first, outside the clock.
  scans       none declared: every predicate of D08 to D13 has an index form on a declared column (D12 is an aggregate over the table, as for every engine).
  durability  class `bounded` (the default of every write cell): `translog.durability=ASYNC` and `translog.sync_interval=1s`; the check cell at `strict`: `translog.durability=REQUEST`.
              Both are table settings put on the opened table with `ALTER TABLE ... SET` and READ BACK from `information_schema.tables` onto the row (design 3.0 and 6.6;
              the loss window of 6.6 is one second, configured, not counted in the audit). The heap, the processors, the shards and the replicas are read back as well.
  not run     no multi-statement transaction (capability `txn_rollback`: `BEGIN` is accepted and does nothing and `ROLLBACK` is a parse error, the probe records the server's
              error), no per-document expiry (capability `time_to_live`: the table settings `ttl` and `expire_after` are refused, the probe records the error), text search belongs
              to the text lane (design 3.4). Every one of D01 to D13 has a form, so no cell is `not supported`.
"""

import json
import os
import re
import subprocess
import sys
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import document_data as data  # noqa: E402
import document_engines as de  # noqa: E402  (a partly loaded module here: `document_engines` imports this file after it defines DocBase)
import table_engines as tl  # noqa: E402
import vendor_memory  # noqa: E402

# crate:6.4.7 by digest (the amd64 manifest), the pin of the other lanes and of the durability audit (`durability_audit/engines.py`, COMPARATORS.md)
CRATE_IMAGE = os.environ.get(
    "DOCLANES_CRATE_IMAGE", "crate@sha256:978bd9be5585eef8dc11d29043c858278ef25fb0ec3b160c2c18bea0da9115b8"
)
TABLE = "works"
DATA_PATH = "/data"
BULK_CHUNK, BULK_THREADS = 1000, 4
SYNC_INTERVAL = "1s"

# Names of the engine's errors for a statement it cannot parse, plan or find a function for (the `cannot express` class); a rejected value is an error.
SYNTAX_ERRORS = re.compile(
    r"\b(ParsingException|SQLParseException|UnsupportedFeatureException|UnsupportedFunctionException|ColumnUnknownException|AmbiguousColumnException)\b"
)

DDL = """CREATE TABLE works (
    id TEXT PRIMARY KEY,
    abstract_inverted_index OBJECT(IGNORED),
    doc OBJECT(IGNORED) AS (
        id TEXT,
        type TEXT,
        publication_year INTEGER,
        cited_by_count BIGINT,
        ids OBJECT(IGNORED) AS (doi TEXT),
        open_access OBJECT(IGNORED) AS (oa_status TEXT),
        topics ARRAY(OBJECT(DYNAMIC) AS (id TEXT)),
        authorships ARRAY(OBJECT(IGNORED)),
        keywords ARRAY(OBJECT(IGNORED))
    )
) CLUSTERED INTO {shards} SHARDS WITH (number_of_replicas = 0, "translog.durability" = 'ASYNC', "translog.sync_interval" = '{sync}')"""

D08_SQL = "SELECT id FROM works WHERE doc['type'] = ? AND doc['publication_year'] = ? ORDER BY doc['cited_by_count'] DESC NULLS LAST, id LIMIT 20"
D09_SQL = "SELECT id FROM works WHERE doc['cited_by_count'] >= ? AND doc['cited_by_count'] < ? ORDER BY id LIMIT 100"
D10_SQL = (
    "SELECT id, doc['open_access']['oa_status'], doc['cited_by_count'] FROM works "
    "WHERE doc['open_access']['oa_status'] = ? AND doc['publication_year'] >= ? ORDER BY id LIMIT 100"
)
D11_SQL = "SELECT id FROM works WHERE ? = ANY(doc['topics']['id']) ORDER BY id LIMIT 100"
D12_SQL = "SELECT doc['type'], count(*), sum(doc['cited_by_count']), avg(doc['cited_by_count']) FROM works GROUP BY doc['type'] ORDER BY doc['type']"
D13_SQL = "SELECT id FROM works WHERE doc['ids']['doi'] LIKE ? ORDER BY id LIMIT 100"
D07A_SQL = "DELETE FROM works WHERE doc['publication_year'] = ? AND doc['type'] = ? AND doc['cited_by_count'] >= ?"
D05_SQL = "UPDATE works SET doc['keywords'] = array_append(doc['keywords'], ?), doc['cited_by_count'] = coalesce(doc['cited_by_count'], 0) + 1 WHERE id = ?"
D06_SQL = "INSERT INTO works (id, doc) VALUES (?, ?) ON CONFLICT (id) DO UPDATE SET doc['cited_by_count'] = ?, doc['type'] = ?"
SETTINGS_SQL = (
    "SELECT settings['translog']['durability'], settings['translog']['sync_interval'], number_of_shards, number_of_replicas, settings['refresh_interval'], column_policy "
    "FROM information_schema.tables WHERE table_schema = 'doc' AND table_name = 'works'"
)


AII = "abstract_inverted_index"
INSERT_SQL = "INSERT INTO works (id, doc, abstract_inverted_index) VALUES (?, ?, ?)"


def split_doc(d):
    """(the work without its inverted index, the inverted index or None): the two columns of a row. The input is not changed."""
    rest = {k: v for k, v in d.items() if k != AII}
    return rest, d.get(AII)


def join_doc(doc, aii):
    """The work as published, from the two columns of a row. An absent index and a null one are the same (absent equals null in a compared answer)."""
    if doc is None:
        return None
    if aii is not None:
        doc = dict(doc)
        doc[AII] = aii
    return doc


def d04b_sql(i):
    """D04b: the element is the SQL position `i + 1` (arrays are 1-based). A subscript takes no parameter in this engine, so the integer is written in the statement."""
    p = int(i) + 1
    return f"UPDATE works SET doc['authorships'] = array_set(doc['authorships'], {p}, concat(doc['authorships'][{p}], {{is_corresponding = ?}})) WHERE id = ?"


def like_prefix(prefix):
    """The pattern of D13: the prefix with the characters of a LIKE pattern escaped (the escape character is the backslash), then `%`."""
    return prefix.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


def cpu_count(spec):
    """Number of cpus in a cpuset string such as `0-5,8` (the processors, the shards and the load threads follow it)."""
    n = 0
    for part in str(spec).split(","):
        lo, _, hi = part.strip().partition("-")
        n += (int(hi) - int(lo) + 1) if hi else 1
    return max(1, n)


def heap_of(mem_gb):
    """The vendor's heap for a cap of `mem_gb`: a quarter of the cap, 1 GB to 30.5 GB (vendor_memory.cratedb_heap)."""
    return vendor_memory.cratedb_heap(f"{int(mem_gb)}g")


def heap_mib(heap):
    n = int(heap[:-1])
    return n * 1024 if heap.endswith("g") else n


def bulk_errors(results):
    """The items of a bulk request that the server rejected (`rowcount` -2, the error message beside it)."""
    return [r for r in (results or []) if r.get("rowcount", 0) < 0 or r.get("error")]


def check_bulk(results, n, what):
    bad = bulk_errors(results)
    if bad:
        raise RuntimeError(f"{what}: {len(bad)} of {n} items rejected, first: " + json.dumps(bad[0], default=str)[:400])
    if len(results or []) != n:
        raise RuntimeError(f"{what}: {len(results or [])} results for {n} items")


class DocCrateDB(de.DocBase, tl.Engine):
    name = "cratedb"
    klass = "served"
    has_txn = False
    SCAN_CELLS = set()
    REPLACE_STMT = "UPDATE works SET doc = ?, abstract_inverted_index = ? WHERE id = ?"
    FORMS = {"D04b": ["d04b", "d04b_rewrite"]}
    DESIGN_ROW = "cratedb"
    # design 6.6: bounded is translog ASYNC with a 1 s sync interval, strict is translog REQUEST. The keys are what this class reads back.
    CLASS_SETTINGS = {
        tl.CLASS_BOUNDED: {"translog.durability": "ASYNC", "translog.sync_interval_ms": 1000},
        tl.CLASS_STRICT: {"translog.durability": "REQUEST"},
    }
    run_stats = tl.PostgresEngine.run_stats  # the container's cgroup counters (reads `self.cname`)

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.cur = None
        self.layout = None  # what the load recorded in the store (shards, replicas); set by `open`

    def index_plan(self):
        return [
            "works(id) primary key",
            "default index of the declared columns: doc.type, doc.publication_year, doc.cited_by_count (inverted index and doc values), "
            "doc.ids.doi, doc.open_access.oa_status, doc.topics[].id",
            "no composite index (CrateDB has none): D08 filters on two columns and sorts by a third",
            "doc is OBJECT(IGNORED): every other field is stored, not indexed",
        ]

    # ------------------------------------------------------------ the container
    def heap(self):
        return heap_of(self.mem_gb)

    def _connect(self, port):
        from crate import client

        # no retry of a failed request is added: a retried request would hide a failure inside the clock
        return client.connect(f"http://127.0.0.1:{port}", timeout=600)

    def _start(self, volume):
        cname = f"dl-crate-{uuid.uuid4().hex[:10]}"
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
            "--cpuset-cpus",
            self.cpus,
            "--memory",
            tl.docker_memory(self.mem_gb),
            "--memory-swap",
            tl.docker_memory(self.mem_gb),
            "-e",
            f"CRATE_HEAP_SIZE={self.heap()}",
            "-v",
            f"{volume}:{DATA_PATH}",
            "-p",
            "127.0.0.1::4200",
            CRATE_IMAGE,
            "-Cdiscovery.type=single-node",
            f"-Cprocessors={cpu_count(self.cpus)}",
        ]
        r = subprocess.run(args, capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError("docker run failed: " + r.stderr.strip()[:300])
        self.cname = cname
        self.port = int(tl._sh("docker", "port", cname, "4200/tcp").stdout.split()[0].split(":")[-1])
        deadline = time.time() + 300
        while True:
            try:
                cx = self._connect(self.port)
                cur = cx.cursor()
                cur.execute("SELECT 1")
                break
            except Exception:
                if time.time() > deadline:
                    raise RuntimeError(
                        "cratedb did not start: "
                        + tl._sh("docker", "logs", "--tail", "5", cname, check=False).stderr[-300:]
                    )
                time.sleep(1)
        self.cx, self.cur = cx, cur

    def _wait_green(self, wait_s=300):
        deadline = time.time() + wait_s
        while True:
            self.cur.execute("SELECT count(*) FROM sys.health WHERE health <> 'GREEN'")
            if self.cur.fetchall()[0][0] == 0:
                return
            if time.time() > deadline:
                raise RuntimeError("the table did not become green in time")
            time.sleep(0.5)

    def _stop_container(self):
        """A clean stop (the engine closes its shards and flushes), then removal; harmless when no container was started."""
        if getattr(self, "cname", None):
            tl._sh("docker", "stop", "-t", "120", self.cname, check=False)
            tl._sh("docker", "rm", "-f", "-v", self.cname, check=False)

    def _q(self, stmt, params=None):
        self.cur.execute(stmt, params) if params is not None else self.cur.execute(stmt)
        return self.cur

    def _rows(self, stmt, params=None):
        return self._q(stmt, params).fetchall()

    # ------------------------------------------------------------ load and open
    def load(self, data_dir, store):
        os.makedirs(store, exist_ok=True)
        vol = f"dl_crate_golden_{uuid.uuid4().hex[:8]}"
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, vol)
        t0 = time.time()
        ok = False
        try:
            self._start(vol)
            shards = cpu_count(self.cpus)
            self._q(DDL.format(shards=shards, sync=SYNC_INTERVAL))
            self._wait_green()
            t_ins = time.time()
            n = self._bulk_load(self.load_files(data_dir))
            ins_s = time.time() - t_ins
            self._q(f"REFRESH TABLE {TABLE}")
            self._q("ANALYZE")
            stored = int(self._rows(f"SELECT count(*) FROM {TABLE}")[0][0])
            if stored != n:
                raise SystemExit(f"stored {stored} of {n} works, the load lost records")
            size = int(
                self._rows("SELECT sum(size) FROM sys.shards WHERE table_name = 'works' AND primary = true")[0][0] or 0
            )
            version = self._rows("SELECT version['number'] FROM sys.nodes")[0][0]
            self.cx.close()
            self.cx = self.cur = None
            self._stop_container()
            ok = True
        finally:  # a failed load must not leave its container or its volume behind
            if not ok:
                if self.cx is not None:
                    try:
                        self.cx.close()
                    except Exception:
                        pass
                self.cx = self.cur = None
                tl._sh("docker", "rm", "-f", "-v", getattr(self, "cname", "none"), check=False)
                tl._sh("docker", "volume", "rm", "-f", vol, check=False)
        with open(os.path.join(store, "store.json"), "w") as fh:
            json.dump({"volume": vol, "image": CRATE_IMAGE, "shards": shards, "replicas": 0}, fh)
        return {
            "build_s": time.time() - t0,
            "insert_s": ins_s,
            "rows": {"works": n},
            "volume": vol,
            "store_bytes": size,
            "indexes": self.index_plan(),
            "server_version": version,
            "ingest_path": f"`INSERT ... VALUES (?, ?)` with `bulk_args` over the HTTP endpoint (the client's `executemany`), {BULK_CHUNK} works per request, {BULK_THREADS} requests in flight; "
            f"`{shards}` shards, 0 replicas, translog ASYNC with a {SYNC_INTERVAL} interval while loading; then `REFRESH TABLE` and `ANALYZE`; `CRATE_HEAP_SIZE={self.heap()}`",
        }

    def _bulk_load(self, files):
        """Every work of the data root, 1,000 per request, as the parse of its record, with BULK_THREADS requests in flight; the first rejected item stops the load."""
        local = threading.local()

        def send(batch):
            if getattr(local, "cur", None) is None:
                local.cx = self._connect(self.port)
                local.cur = local.cx.cursor()
            check_bulk(local.cur.executemany(INSERT_SQL, batch), len(batch), "bulk insert")

        n, futures, batch = 0, [], []
        with ThreadPoolExecutor(max_workers=BULK_THREADS) as pool:

            def submit(b):
                futures.append(pool.submit(send, b))
                while len(futures) >= BULK_THREADS * 2:  # a bounded number of batches in memory
                    futures.pop(0).result()

            for i, d, _ in data.iter_docs(files):
                batch.append((i, *split_doc(d)))
                n += 1
                if len(batch) >= BULK_CHUNK:
                    submit(batch)
                    batch = []
            if batch:
                submit(batch)
            for f in futures:
                f.result()
        return n

    def open(self, store, run_dir, writable):
        meta = json.load(open(os.path.join(store, "store.json")))
        if "shards" not in meta or "replicas" not in meta:
            raise RuntimeError(
                f"{store}/store.json does not record the shards and replicas of the table: load the store again"
            )
        vol, self.layout = meta["volume"], {"number_of_shards": meta["shards"], "number_of_replicas": meta["replicas"]}
        self.run_vol = f"dl_crate_run_{uuid.uuid4().hex[:10]}"
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, self.run_vol)
        r = subprocess.run(
            [
                "docker",
                "run",
                *tl.JOB_LABEL,
                "--rm",
                "--user",
                "root",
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
                CRATE_IMAGE,
                "-a",
                "/from/.",
                "/to/",
            ],
            capture_output=True,
            text=True,
        )
        if r.returncode:
            raise RuntimeError("clone failed: " + r.stderr.strip()[:300])
        self._start(self.run_vol)
        self._wait_green()
        # the class of the cell, set explicitly on the opened table and read back by `settings()` (design 3.0)
        sync = f", \"translog.sync_interval\" = '{SYNC_INTERVAL}'" if self.durability == tl.CLASS_BOUNDED else ""
        self._q(
            f"ALTER TABLE {TABLE} SET (\"translog.durability\" = '{self.CLASS_SETTINGS[self.durability]['translog.durability']}'{sync})"
        )

    def close(self):
        try:
            if getattr(self, "cx", None):
                self.cx.close()
        finally:
            self.cx = self.cur = None
            if getattr(self, "cname", None):
                tl._sh("docker", "rm", "-f", "-v", self.cname, check=False)
            if getattr(self, "run_vol", None):
                tl._sh("docker", "volume", "rm", "-f", self.run_vol, check=False)

    def version(self):
        return (
            "cratedb "
            + self._rows("SELECT version['number'] FROM sys.nodes")[0][0]
            + " image "
            + CRATE_IMAGE.split("@")[-1][:19]
        )

    def settings(self):
        d, sync, shards, replicas, refresh, policy = self._rows(SETTINGS_SQL)[0]
        heap, procs = self._rows("SELECT heap['max'], os_info['available_processors'] FROM sys.nodes")[0]
        return {
            "translog.durability": d,
            "translog.sync_interval_ms": sync,
            "number_of_shards": shards,
            "number_of_replicas": replicas,
            "refresh_interval_ms": refresh,
            "table_column_policy": policy,
            "heap_max_mib": int(heap) // 1048576,
            "processors": procs,
            "heap_requested": self.heap(),
            "cell_cpus": cpu_count(self.cpus),
        }

    def expected_settings(self):
        """The class of the cell, the heap and the processors of the cell, and the table as the load recorded it. The shards and the replicas are properties of the stored
        table, fixed when it was created (one shard per cpu of the cpus that loaded it): a cell of another width opens the same store, so they are compared with the record
        of the load (`store.json`), never with the cell's cpus. That the table is still the one that was loaded is what the comparison proves."""
        if self.layout is None:
            raise RuntimeError(
                "expected_settings before open: the shards and replicas are read from the record of the load"
            )
        return {
            **self.CLASS_SETTINGS[self.durability],
            **self.layout,
            "heap_max_mib": heap_mib(self.heap()),
            "processors": cpu_count(self.cpus),
        }

    def is_syntax_error(self, exc):
        """A statement the server could not parse, plan or find a function for (`cannot express`); a rejected value or a missing document is an error."""
        return bool(SYNTAX_ERRORS.search(str(exc)))

    # ------------------------------------------------------------ helpers the checks use
    def present_ids(self, ids):
        out = []
        self._q(f"REFRESH TABLE {TABLE}")
        for i in range(0, len(ids), de.IDS_CHUNK):
            part = ids[i : i + de.IDS_CHUNK]
            out += [
                r[0] for r in self._rows(f"SELECT id FROM {TABLE} WHERE id IN ({', '.join(['?'] * len(part))})", part)
            ]
        return out

    def count(self):
        self._q(f"REFRESH TABLE {TABLE}")  # outside the clock: the counts are read by the checks
        return int(self._rows(f"SELECT count(*) FROM {TABLE}")[0][0])

    # ------------------------------------------------------------ D01 to D07
    def d01(self, key):
        r = self._rows("SELECT doc, abstract_inverted_index FROM works WHERE id = ?", [key])
        return join_doc(r[0][0], r[0][1]) if r else None

    def d02(self, doc):
        self._q(INSERT_SQL, [doc["id"], *split_doc(doc)])

    def d03(self, docs):
        check_bulk(self.cur.executemany(INSERT_SQL, [(d["id"], *split_doc(d)) for d in docs]), len(docs), "D03")

    def d04a(self, key, status, cbc):
        self._q(
            "UPDATE works SET doc['open_access']['oa_status'] = ?, doc['cited_by_count'] = ? WHERE id = ?",
            [status, cbc, key],
        )

    def d04b(self, key, i, value):
        self._q(d04b_sql(i), [bool(value), key])

    def d04b_rewrite(self, key, i, value):
        a = self.d01(key)["authorships"]
        a[int(i)]["is_corresponding"] = value
        self._q("UPDATE works SET doc['authorships'] = ? WHERE id = ?", [a, key])

    def d05(self, key, keyword):
        self._q(D05_SQL, [keyword, key])

    def d06(self, key, cbc, t):
        self._q(D06_SQL, [key, {"id": key, "cited_by_count": cbc, "type": t}, cbc, t])

    def d07a(self, y, t, c):
        return int(self._q(D07A_SQL, [y, t, c]).rowcount)

    def d07b(self, key):
        return int(self._q("DELETE FROM works WHERE id = ?", [key]).rowcount)

    def replace_doc(self, key, doc):
        self._q("UPDATE works SET doc = ?, abstract_inverted_index = ? WHERE id = ?", [*split_doc(doc), key])

    # ------------------------------------------------------------ D08 to D13
    def d08(self, t, y):
        return [r[0] for r in self._rows(D08_SQL, [t, y])]

    def d09(self, lo, hi):
        return [r[0] for r in self._rows(D09_SQL, [lo, hi])]

    def d10(self, s, y):
        return [{"id": r[0], "oa_status": r[1], "cited_by_count": r[2]} for r in self._rows(D10_SQL, [s, y])]

    def d11(self, t):
        return [r[0] for r in self._rows(D11_SQL, [t])]

    def d12(self):
        return [{"type": r[0], "count": int(r[1]), "sum": int(r[2]), "avg": float(r[3])} for r in self._rows(D12_SQL)]

    def d13(self, prefix):
        return [r[0] for r in self._rows(D13_SQL, [like_prefix(prefix)])]

    # ------------------------------------------------------------ capabilities (design 3.3 and 3.4: works or cannot with the statement, never timed)
    def cap_txn_rollback(self, doc):
        try:
            self._q("ROLLBACK")
        except Exception as e:
            if not self.is_syntax_error(e):
                raise
            raise NotImplementedError(
                "no multi-statement transaction: a statement is the unit of atomicity (`BEGIN` is accepted and does nothing; "
                f"`ROLLBACK` is refused by the server: {str(e)[:160]})"
            )
        raise RuntimeError("`ROLLBACK` was accepted: the capability would have to be exercised")

    def cap_nested_distinct(self, doc):
        if not self._rows("SELECT DISTINCT doc['open_access']['oa_status'] FROM works"):
            raise RuntimeError("no value")
        return "SELECT DISTINCT doc['open_access']['oa_status'] FROM works"

    def cap_join_like(self, doc):
        sql = "SELECT count(*) FROM works a JOIN works b ON a.id = b.id WHERE a.id = ?"
        if int(self._rows(sql, [doc["id"]])[0][0]) != 1:
            raise RuntimeError("the join did not return one match for the work")
        return "SELECT count(*) FROM works a JOIN works b ON a.id = b.id WHERE a.id = ? (a hash join on the primary key; one match)"

    def cap_time_to_live(self, doc):
        probe = "ttl_probe"
        self._q(f"DROP TABLE IF EXISTS {probe}")
        try:
            try:
                self._q(f"CREATE TABLE {probe} (id TEXT PRIMARY KEY, expire_at TIMESTAMP) WITH (ttl = '1m')")
            except Exception as e:
                why = str(e)[:200]
                raise NotImplementedError(
                    f"no per-document expiry: the table setting `ttl` is refused by the pinned server ({why}); "
                    "data expires by dropping a partition of a partitioned table, or by a `DELETE` the user schedules"
                )
            raise RuntimeError("the table setting `ttl` was accepted: expiry would have to be exercised with a wait")
        finally:
            self._q(f"DROP TABLE IF EXISTS {probe}")
