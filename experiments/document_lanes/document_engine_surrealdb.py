"""SurrealDB (served) in the document lanes: documents natively, in SurrealQL, over the engine's WebSocket RPC.

The class follows the PostgreSQL class of `document_engines.py` for everything around the engine: the pinned image by digest, one container per run on a copy of
the loaded volume, the cpuset and the memory cap of the cell, settings read back from the running engine, and cleanup of the container and the volume.

What is stored. A SCHEMALESS table `works` in the namespace `bench`, database `docs`. The work's `id` (the OpenAlex URL) is the record key, so `works:⟨https://openalex.org/W...⟩`
is the primary key and a read by key is a read by record id. The document fields are stored as published (nested objects and arrays, no field dropped, no schema defined). A work comes back
with its `id` as a record id; the class turns it into the key string, as the ArcadeDB class drops its internal fields. An explicit `null` is stored as an absent field by the Python client,
which the lane's rule (absent equals null, design 3.3) already covers.

How the data is loaded. The bulk form of the `INSERT` statement, `INSERT INTO works $docs RETURN NONE`, with 1,000 works per statement (the vendor's documented way to insert many records in one
statement; `RETURN NONE` keeps the server from sending the records back). No load option of the server is changed. A statement the server rejects as a transient transaction conflict (its text says "Try again"; the transaction was rolled back) is sent again, at most 8 attempts with a short growing sleep, and the number of retries is a field of the load row. The indexes are defined after the load (`DEFINE INDEX ... CONCURRENTLY`, a build in batches of
its own transactions, which the class polls with `INFO FOR INDEX` until the status is `ready`; the plain form is one transaction over the whole table and failed with a retryable conflict on 1,000,000 works), then the server is stopped cleanly so the volume holds a flushed store.

Indexes (the ones the vendor documents for the registered predicates, `index_plan()` names them):

  ix_ty      type, publication_year, cited_by_count     D08 (equality on two fields, then the ranked field), D07a (equality on year and type, then a range on `cited_by_count`)
  ix_cbc     cited_by_count                              D09 (range)
  ix_oa      open_access.oa_status, publication_year     D10 (equality, then a range)
  ix_doi     ids.doi                                     D13
  ix_topics  topics[*].id                                D11 (one index entry per element of the array; `topics.id CONTAINS $t` is NOT served by it on 4.1.0: EXPLAIN shows a TableScan, 2026-12-22)

`EXPLAIN` on the server pinned then (4.1.0, 2026-12-22) shows an index access for D08, D09, D10 and D13, and a table scan for D11 (the plan table of humemai/mmdbbench#880). D13 is the half-open range `ids.doi >= $lo AND ids.doi < $hi` (the prefix and the prefix with its last
character raised by one), which is a comparison on the indexed field and is served by `ix_doi`; the `string::starts_with` form of the same predicate was observed on this server as a filter over an
index scan with no range access, so it is not used as the form of the cell. The answer is the same set of works.

Forms of the cells (one native form each, no rewrite is needed on this server, so every cell is `answered`):

  D01 `select` of the record id               D02 `INSERT INTO works $doc`             D03 `INSERT INTO works $docs`, 1,000 works in one statement (one transaction)
  D04a `UPDATE $rid SET open_access.oa_status = $s, cited_by_count = $c`               D04b `UPDATE $rid SET authorships[$i].is_corresponding = $v` (in place, by array index)
  D05 `UPDATE $rid SET keywords += $kw, cited_by_count = (cited_by_count ?? 0) + 1`    D06 `UPSERT $rid SET cited_by_count = $c, type = $t`
  D07a `DELETE works WHERE ... RETURN BEFORE` (the matched count is the number of records returned)                                       D07b `DELETE $rid RETURN BEFORE`
  D08 to D13 `SELECT` with `ORDER BY`, `LIMIT` and `GROUP BY` (D12 with `count()`, `math::sum`, `math::mean`); the ordered field is in the select list, a rule of this server

Every statement takes its values as `$` variables of the call (the engine has no prepared statement handle in the client; a bound variable is its parameterised query). Writes end in
`RETURN NONE` (D07 needs its count) so no cell times the transfer of a record that the lane does not read. One client, one WebSocket connection, opened through the repository's
`surreal_common.served_client` (DECISIONS #91: no client keepalive, one reconnect of a dropped socket, counted as `reconnects` on the row).

Durability (design 3.0 and 6.6, `bounded_class.ROWS["surrealdb_served"]`): the server is started with the RocksDB path option `sync=1s` at class `bounded` (a background flush of the write-ahead log every 1 s,
the loss window of the page) and `sync=every` at class `strict`, the check cell (the sync of every commit, the engine's own default). Both are options of the storage path of `surreal start`, set explicitly, and the
class reads them back from the server's startup log: the `Sync mode: ...` line and, for the interval, `Background write-ahead-log flushing: enabled (interval=1000ms)`. No other durability setting is touched.

Memory. The cell's budget is the memory cap of the container (`--memory`). The pinned server has no option for the size of its RocksDB caches in `surreal start --help`, and it sizes its block cache and
write buffers from the container's limit itself (its startup log prints `Memory manager: total memory limit`, `block cache size`, `write buffer size`); the class sets no value and reads those lines back onto the row.

Capabilities, run and never timed: replace a whole document (`UPDATE $rid CONTENT $doc`), a transaction with rollback (`BEGIN TRANSACTION; DELETE $rid; CANCEL TRANSACTION;`), distinct values of a nested field
(`GROUP BY open_access.oa_status`), a join-like lookup (a record link followed with `FETCH`), time to live (`DEFINE TABLE ... EXPIRE`, run on the copy; the parse error is the evidence) and text search (the text lane's, as for every engine).
"""

import copy
import json
import os

import re
import shutil
import sys
import time
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
for p_ in (HERE, os.path.join(os.path.dirname(HERE), "table_lanes")):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import client_runner  # noqa: E402
import document_data as data  # noqa: E402
import document_engines as de  # noqa: E402
import memory_peak  # noqa: E402
import document_indexes as idx  # noqa: E402
import table_engines as tl  # noqa: E402
import hostjob  # noqa: E402
import surreal_common  # noqa: E402
import time_limits  # noqa: E402

# surrealdb/surrealdb v4.1.5 by digest (the tag can move, the digest cannot): the pin of every served SurrealDB arm of the repository (`runner.BACKENDS`, COMPARATORS.md).
IMAGE = os.environ.get(
    "DOCLANES_SURREALDB_IMAGE",
    "surrealdb/surrealdb@sha256:e6be8b4861a993cf2a6214723540c090716efb95c205e8be10904d56327467dc",
)
NS, DBNAME = "bench", "docs"
LOAD_BATCH = 1000
NONROOT = "65532:65532"  # the user the image runs as; a new volume is owned by root
# The server's own words for a write that lost the optimistic check of the RocksDB storage layer: "Transaction conflict: Operation failed. Try again." and the "MemTable only contains changes newer than"
# text (seen at the 5,049,342nd sequence number of a 1,000,000-work load, 2026-12-05). The transaction was rolled back, so the statement did not commit and the same statement may be sent again.
CONFLICT_MARKS = ("transaction conflict", "try again")
LOAD_CONFLICT_TRIES = (
    client_runner.MAX_RETRIES + 1
)  # attempts per load statement (the first one and the retries); a statement that still conflicts after them fails the load
INDEX_BUILD_WAIT_S = time_limits.INDEX_WAIT_S  # how long the class waits for one index to become `ready`
INDEX_POLL_S = 5.0
LOAD_CONFLICT_BACKOFF_S = 0.5  # sleep before retry k is k times this (0.5 s, 1 s, ...), at most 7 times this


def is_transient_conflict(exc):
    """True for the storage layer's retryable conflict (the server says "Try again"); any other error, a duplicate record id included, is not."""
    t = f"{type(exc).__name__}: {exc}".lower()
    return all(m in t for m in CONFLICT_MARKS)


class DocSurreal(de.DocBase, tl.Engine):
    name = "surrealdb"
    klass = "served"
    TABLE = "works"
    load_conflict_retries = 0
    DESIGN_ROW = "surrealdb_served"
    SCAN_CELLS = {"D15"}
    REPLACE_STMT = "UPDATE $rid CONTENT $doc"
    # `sync` is the RocksDB path option of `surreal start`; the keys below are what the startup log prints for it (read back, never assumed)
    SYNC_OPTION = {tl.CLASS_BOUNDED: "1s", tl.CLASS_STRICT: "every"}
    CLASS_SETTINGS = {
        tl.CLASS_BOUNDED: {"sync_mode": "background syncing on interval", "wal_flush_interval_ms": 1000},
        tl.CLASS_STRICT: {"sync_mode": "every transaction commit"},
    }
    # The lane's one list (document_indexes.py) without the trailing `id`: the planner of the pinned server sorts the matches whatever the index holds (`Sort` stays in the plan of every
    # query), and an `id` between the equality and the range column of `ix_oa` costs D10 its range access (plan table of humemai/mmdbbench#880). The entries are the list's, so the filter
    # columns and the ranked column are the same as every other engine's.
    INDEXES = [
        (n, ", ".join(f for f in fields if f != "id")) for n, fields, _ in idx.LIST if n != "ix_authors"
    ]  # D15 is a scan

    def index_plan(self):
        return (
            ["works: record id = work id (primary key)"]
            + [f"DEFINE INDEX {n} ON works FIELDS {f}" for n, f in self.INDEXES]
            + [
                "`id` is left out of every entry: it cannot be used (the plan sorts the matches), and between the equality and the range column of ix_oa it loses the range access",
                "D13 is a half-open range on ids.doi (served by ix_doi); string::starts_with is not used (no range access on this server)",
                "D15 is a scan: no index here holds two conditions on one element of `authorships`",
            ]
        )

    # ------------------------------------------------------------ container
    def _rid(self, key):
        from surrealdb import RecordID

        return RecordID(self.TABLE, key)

    def _start(self, volume):
        """Start the server on `volume` (mounted at /store, outside the image's own volumes so that the chown of the volume stays) and connect."""
        cname = f"tl-sdb-{uuid.uuid4().hex[:10]}"
        path = f"rocksdb:/store/db?sync={self.SYNC_OPTION[self.durability]}"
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
            f"{volume}:/store",
            "-p",
            "127.0.0.1::8000",
            *surreal_common.query_memory_args(self.mem_gb),
            IMAGE,
            "start",
            "--user",
            "root",
            "--pass",
            "root",
            "--log",
            "info",
            "--no-banner",
            path,
        ]
        r = tl.subprocess.run(args, capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError("docker run failed: " + r.stderr.strip()[:300])
        self.cname = cname
        port = int(tl._sh("docker", "port", cname, "8000/tcp").stdout.split("\n")[0].split(":")[-1].strip())
        deadline = time.time() + 600
        while True:
            try:
                self.cx = surreal_common.served_client(
                    url=f"ws://127.0.0.1:{port}/rpc", ns=NS, db=DBNAME, reply_timeout_s=surreal_common.REPLY_TIMEOUT_S
                )
                break
            except Exception:
                state = tl._sh("docker", "inspect", "-f", "{{.State.Running}}", cname, check=False).stdout.strip()
                if state != "true" or time.time() > deadline:
                    raise RuntimeError("surrealdb did not start: " + self._log()[-400:])
                time.sleep(0.5)
        self.db = self.cx
        self.port = port

    def _log(self):
        r = tl._sh("docker", "logs", self.cname, check=False)
        return (r.stdout or "") + (r.stderr or "")

    def _prepare_volume(self, vol):
        """A new volume is owned by root and the server runs as `nonroot`: give it to that user. The postgres image of the harness only supplies `chown` and `cp`."""
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, vol)
        tl._sh(
            "docker",
            "run",
            *tl.JOB_LABEL,
            "--rm",
            *tl.memory_flags(tl.HELPER_MEMORY),
            "--label",
            tl.RUN_LABEL,
            "--entrypoint",
            "chown",
            "-v",
            f"{vol}:/d",
            tl.PG_IMAGE,
            NONROOT,
            "/d",
        )

    def _retry_conflict(self, sql, vars=None):
        """One statement of the load. A conflict the server marks as retryable rolled the whole statement back (one transaction), so sending it again cannot store a work twice; the count of
        retries goes on the row. After LOAD_CONFLICT_TRIES attempts the last conflict is raised. Any other error is raised at once (a repeated record id fails the plain INSERT, never skipped)."""
        for attempt in range(1, LOAD_CONFLICT_TRIES + 1):
            try:
                return self.cx.query(sql, vars).execute()[-1]
            except Exception as e:  # noqa: BLE001
                if not is_transient_conflict(e) or attempt == LOAD_CONFLICT_TRIES:
                    raise
                self.load_conflict_retries += 1
                print(
                    f"surrealdb load: transient conflict on attempt {attempt} of {LOAD_CONFLICT_TRIES}, retrying the statement ({self.load_conflict_retries} so far): {str(e)[:160]}",
                    flush=True,
                )
                time.sleep(LOAD_CONFLICT_BACKOFF_S * min(attempt, 7))

    def _load_statement(self, batch):
        self._retry_conflict(f"INSERT INTO {self.TABLE} $docs RETURN NONE", {"docs": surreal_common.with_null(batch)})

    def _define_index(self, name, fields):
        """Define one index on the filled table and wait until the server reports it `ready`.

        `CONCURRENTLY` makes the server build the index in the background in batches of their own transactions. The plain form builds it in ONE transaction that reads the whole table: on 1,000,000
        real works that transaction outlived the storage layer's write history and failed with "Transaction conflict ... This transaction can be retried" (2026-12-05), and a send of the same
        statement again repeats the same long transaction. The status is read until `ready`; `error` or the deadline fails the load, naming the last status.
        """
        self._retry_conflict(f"DEFINE INDEX {name} ON {self.TABLE} FIELDS {fields} CONCURRENTLY")
        deadline = time.time() + INDEX_BUILD_WAIT_S
        last = None
        while True:
            info = self._retry_conflict(f"INFO FOR INDEX {name} ON {self.TABLE}")
            last = info["building"] if isinstance(info, dict) else info
            st = last["status"] if isinstance(last, dict) else last
            if st == "ready":
                return last
            if st == "error" or time.time() > deadline:
                raise SystemExit(
                    f"index {name} is {st} ({last}) after {'its build failed' if st == 'error' else 'the wait of ' + str(INDEX_BUILD_WAIT_S) + ' s'}"
                )
            time.sleep(INDEX_POLL_S)

    def load(self, data_dir, store):
        os.makedirs(store, exist_ok=True)
        self.load_conflict_retries = 0
        vol = f"tl_sdb_golden_{uuid.uuid4().hex[:8]}"
        self._prepare_volume(vol)
        try:
            return self._load_into(vol, data_dir, store)
        except BaseException:
            # a load that fails leaves no container and no half-loaded volume behind (the failed load of 2026-12-05 left both, 4 GB of memory held by a container nobody used)
            if getattr(self, "cname", None):
                tl.remove_container(self.cname, check=False)
                self.cname = None
            tl._sh("docker", "volume", "rm", "-f", vol, check=False)
            raise

    def _load_into(self, vol, data_dir, store):
        t0 = time.time()
        memory_peak.stage("data")
        self._start(vol)
        n, batch = 0, []
        for _, d, _ in data.iter_docs(self.load_files(data_dir)):
            batch.append(d)
            n += 1
            if len(batch) >= LOAD_BATCH:
                self._load_statement(batch)
                batch = []
        if batch:
            self._load_statement(batch)
        stored = memory_peak.aside("check", self.count)
        if stored != n:
            raise SystemExit(f"stored {stored} of {n} works, the load lost records")
        memory_peak.stage("index")
        for name, fields in self.INDEXES:
            self._define_index(name, fields)
        memory_peak.stage("check")
        tl._sh("docker", "stop", "-t", "120", self.cname)
        tl.remove_container(self.cname, check=True)
        self.cname = None
        du = tl._sh(
            "docker",
            "run",
            *tl.JOB_LABEL,
            "--rm",
            *tl.memory_flags(tl.HELPER_MEMORY),
            "--entrypoint",
            "du",
            "-v",
            f"{vol}:/d:ro",
            tl.PG_IMAGE,
            "-sb",
            "/d",
            check=False,
        ).stdout.split()
        with open(os.path.join(store, "store.json"), "w") as fh:
            json.dump({"volume": vol, "image": IMAGE}, fh)
        return {
            "build_s": time.time() - t0,
            "rows": {"works": n},
            "volume": vol,
            "store_apparent_bytes": int(du[0]) if du else None,
            "indexes": self.index_plan(),
            "load_conflict_retries": self.load_conflict_retries,
            "ingest_path": f"`INSERT INTO works $docs RETURN NONE`, {LOAD_BATCH} works per statement over the WebSocket RPC (the bulk form of INSERT); indexes defined after the load (`DEFINE INDEX ... CONCURRENTLY`, then polled until `ready`); "
            f"RocksDB `sync={self.SYNC_OPTION[self.durability]}` (class `{self.durability}`); a statement the server rejects as a transient transaction conflict is sent again, at most {LOAD_CONFLICT_TRIES} attempts",
        }

    def open(self, store, run_dir, writable):
        vol = json.load(open(os.path.join(store, "store.json")))["volume"]
        self.run_vol = f"tl_sdb_run_{uuid.uuid4().hex[:10]}"
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, self.run_vol)
        r = tl.copy_volume(vol, self.run_vol, tl.PG_IMAGE, self.mem_gb)
        self.clone_checked(r)
        self._start(self.run_vol)

    def client_connect(self, writes):
        self.cx = self.db = surreal_common.served_client(
            url=f"ws://127.0.0.1:{self.port}/rpc", ns=NS, db=DBNAME, reply_timeout_s=surreal_common.REPLY_TIMEOUT_S
        )

    def client_close(self):
        self.cx.close()

    def is_conflict(self, exc):
        return is_transient_conflict(exc) or "can be retried" in str(exc)  # the server's own words for a write conflict

    def close(self):
        try:
            if self.cx:
                try:
                    self.cx.close()
                except Exception:
                    pass
        finally:
            self.cx = self.db = None
            if getattr(self, "cname", None):
                tl.remove_container(self.cname, check=False)
            if getattr(self, "run_vol", None):
                tl._sh("docker", "volume", "rm", "-f", self.run_vol, check=False)

    run_stats_cgroup = tl.PostgresEngine.run_stats  # the cgroup read of the server container (peak memory, cpu seconds, bytes moved) is the same for every served engine

    def run_stats(self):
        out = self.run_stats_cgroup()
        import surreal_common

        surreal_common.stamp_reconnects(out, self)
        return out

    def version(self):
        return "surrealdb " + str(self.cx.version()).replace("surrealdb-", "") + " image " + IMAGE.split("@")[-1][:19]

    def settings(self):
        log = self._log()
        out = {}
        out["sync_mode"], out["wal_flush_interval_ms"] = surreal_common.sync_readback(log)
        for key, pat in (
            ("memory_limit_bytes", r"total memory limit: (\d+)"),
            ("block_cache_bytes", r"(?:Memory manager: block cache size|Setting block cache capacity): (\d+)"),
            ("write_buffer_bytes", r"(?:write buffer size|Setting max memtable size): (\d+)"),
        ):
            m = re.search(pat, log)
            out[key] = int(m.group(1)) if m else None
        out["container_memory_gb"] = self.mem_gb
        return out

    def is_syntax_error(self, exc):
        t = f"{type(exc).__name__}: {exc}"
        return "Parse error" in t or "Invalid function/constant path" in t

    # ------------------------------------------------------------ small helpers
    def _doc(self, r):
        """A stored work as the lane compares it: the record id of `id` turned into the key string, the client's `Null` into None."""
        d = surreal_common.unnull(dict(r))
        rid = d.get("id")
        if rid is not None and not isinstance(rid, str):
            d["id"] = getattr(rid, "id", None) if hasattr(rid, "id") else getattr(rid, "record_id")
        return d

    def normalize(self, wl, answer):
        """After the clock (humemai/mmdbbench#880): the reply of D01 and D10 as the lane compares it. Inside the form only the reply is decoded."""
        if wl == "D01":
            return self._doc(answer) if answer else None
        if wl == "D10":
            return surreal_common.unnull(answer)
        return answer

    def count(self):
        # not a measured query (the load's check that every work is stored, and the rollback probe): it waits
        # surreal_common.VERIFY_TIMEOUT_S, not the client's 30 s (a 1M-work load died on that wait, 2026-12-12)
        with surreal_common.verify_timeout(self.cx):
            r = self.cx.query(f"SELECT count() AS n FROM {self.TABLE} GROUP ALL").execute()[-1]
        return int(r[0]["n"]) if r else 0

    def present_ids(self, ids):
        out = []
        for i in range(0, len(ids), de.IDS_CHUNK):
            out += self.cx.query(
                "SELECT VALUE record::id(id) FROM $r", {"r": [self._rid(k) for k in ids[i : i + de.IDS_CHUNK]]}
            ).execute()[-1]
        return out

    # ------------------------------------------------------------ OLTP
    # Every write takes the `$` variables of its statement, made before the clock (`prepare`): the record id (the key is the whole primary key, so the work is addressed by its record id) and
    # the document with its nulls kept (`with_null`, the 3.x client sends None as NONE). The timed part is the statement.
    def prep_d01(self, key):
        return (self._rid(key),)

    def prep_d02(self, doc):
        return ({"doc": surreal_common.with_null(doc)},)

    def prep_d03(self, docs):
        return ({"docs": surreal_common.with_null(docs)},)

    def prep_d04a(self, key, status, cbc):
        return ({"rid": self._rid(key), "s": status, "c": cbc},)

    def prep_d04b(self, key, i, value):
        return ({"rid": self._rid(key), "i": int(i), "v": value},)

    def prep_d05(self, key, keyword):
        return ({"rid": self._rid(key), "kw": keyword},)

    def prep_d06(self, key, cbc, t):
        return ({"rid": self._rid(key), "c": cbc, "t": t},)

    def prep_d07a(self, y, t, c):
        return ({"y": y, "t": t, "c": c},)

    def prep_d07b(self, key):
        return ({"rid": self._rid(key)},)

    def d01(self, rid):
        r = self.cx.select(rid).execute()
        if isinstance(r, list):
            r = r[0] if r else None
        return r

    def d02(self, v):
        self.cx.query("INSERT INTO works $doc RETURN NONE", v).execute()

    def d03(self, v):
        self.cx.query("INSERT INTO works $docs RETURN NONE", v).execute()

    def d04a(self, v):
        self.cx.query("UPDATE $rid SET open_access.oa_status = $s, cited_by_count = $c RETURN NONE", v).execute()

    def d04b(self, v):
        self.cx.query("UPDATE $rid SET authorships[$i].is_corresponding = $v RETURN NONE", v).execute()

    def d05(self, v):
        self.cx.query(
            "UPDATE $rid SET keywords += $kw, cited_by_count = (cited_by_count ?? 0) + 1 RETURN NONE", v
        ).execute()

    def d06(self, v):
        self.cx.query("UPSERT $rid SET cited_by_count = $c, type = $t RETURN NONE", v).execute()

    def d07a(self, v):
        return len(
            self.cx.query(
                "DELETE works WHERE publication_year = $y AND type = $t AND cited_by_count >= $c RETURN BEFORE", v
            ).execute()[-1]
        )

    def d07b(self, v):
        return len(self.cx.query("DELETE $rid RETURN BEFORE", v).execute()[-1])

    def prep_d20(self, y, t, c, status):
        return ({"y": y, "t": t, "c": c, "s": status},)

    def prep_d21(self, key, doc):
        content = {k: v for k, v in doc.items() if k != "id"}  # the id is the record id
        return ({"rid": self._rid(key), "doc": surreal_common.with_null(content)},)

    def d20(self, v):
        return len(
            self._rows(
                "UPDATE works SET open_access.oa_status = $s WHERE publication_year = $y AND type = $t AND cited_by_count >= $c RETURN VALUE id",
                v,
            )
        )

    def d21(self, v):
        self.cx.query("UPSERT $rid CONTENT $doc RETURN NONE", v).execute()

    def replace_doc(self, key, doc):
        self.cx.query(
            self.REPLACE_STMT + " RETURN NONE", {"rid": self._rid(key), "doc": surreal_common.with_null(doc)}
        ).execute()

    # ------------------------------------------------------------ OLAP
    def d08(self, t, y):
        # the ordered field is in the select list (a rule of this server's parser)
        return [
            r["id"]
            for r in self.cx.query(
                "SELECT record::id(id) AS id, cited_by_count FROM works WHERE type = $t AND publication_year = $y ORDER BY cited_by_count DESC, id LIMIT 20",
                {"t": t, "y": y},
            ).execute()[-1]
        ]

    def d09(self, lo, hi):
        return [
            r["id"]
            for r in self.cx.query(
                "SELECT record::id(id) AS id FROM works WHERE cited_by_count >= $lo AND cited_by_count < $hi ORDER BY id LIMIT 100",
                {"lo": lo, "hi": hi},
            ).execute()[-1]
        ]

    def d10(self, s, y):
        return [
            {"id": r["id"], "oa_status": r.get("oa_status"), "cited_by_count": r.get("cited_by_count")}
            for r in self.cx.query(
                "SELECT record::id(id) AS id, open_access.oa_status AS oa_status, cited_by_count FROM works WHERE open_access.oa_status = $s AND publication_year >= $y "
                "ORDER BY id LIMIT 100",
                {"s": s, "y": y},
            ).execute()[-1]
        ]

    def d11(self, t):
        return [
            r["id"]
            for r in self.cx.query(
                "SELECT record::id(id) AS id FROM works WHERE topics.id CONTAINS $t ORDER BY id LIMIT 100", {"t": t}
            ).execute()[-1]
        ]

    def d12(self):
        return [
            {"type": r["type"], "count": int(r["c"]), "sum": int(r["s"]), "avg": float(r["a"])}
            for r in self.cx.query(
                "SELECT type, count() AS c, math::sum(cited_by_count) AS s, math::mean(cited_by_count) AS a FROM works GROUP BY type ORDER BY type"
            ).execute()[-1]
        ]

    def _rows(self, sql, params=None):
        return self.cx.query(sql, params or {}).execute()[-1]

    def d14(self):
        # SPLIT keeps a row for an empty array, so the empty and the absent arrays are filtered out first
        return [
            {"topic": r["topic"], "works": int(r["n"]), "citations": int(r["s"])}
            for r in self._rows(
                "SELECT topic, count() AS n, math::sum(c) AS s FROM (SELECT topics, topics.id AS topic, cited_by_count AS c FROM works "
                "WHERE array::len(topics ?? []) > 0 SPLIT topic) GROUP BY topic ORDER BY n DESC, topic LIMIT 20"
            )
        ]

    def d15(self, country):
        return [
            r["id"]
            for r in self._rows(
                "SELECT record::id(id) AS id FROM works WHERE array::len(authorships[WHERE is_corresponding = true AND countries CONTAINS $c] ?? []) > 0 "
                "ORDER BY id LIMIT 100",
                {"c": country},
            )
        ]

    def d16(self, year):
        # no join: the record ids are built from the references and read directly; an id that is not in the set selects nothing
        return [
            {"type": r["type"], "count": int(r["n"])}
            for r in self._rows(
                "SELECT type, count() AS n FROM array::distinct(array::flatten((SELECT VALUE referenced_works ?? [] FROM works WHERE publication_year = $y)))"
                ".map(|$r| type::record('works', $r)) GROUP BY type ORDER BY n DESC, type",
                {"y": year},
            )
        ]

    def d17(self):
        return [
            {"type": r["type"], "sources": int(r["n"])}
            for r in self._rows(
                "SELECT type, count() AS n FROM (SELECT type, primary_location.source.id AS s FROM works WHERE primary_location.source.id != NONE "
                "GROUP BY type, s) GROUP BY type ORDER BY n DESC, type"
            )
        ]

    def d18(self, lo, hi):
        return [
            {"month": r["m"], "type": r["type"], "count": int(r["n"])}
            for r in self._rows(
                "SELECT m, type, count() AS n FROM (SELECT string::slice(publication_date, 0, 7) AS m, type FROM works "
                "WHERE publication_date >= $lo AND publication_date < $hi) GROUP BY m, type ORDER BY m, n DESC, type",
                {"lo": lo, "hi": hi},
            )
        ]

    def d19(self, s, y):
        rows = self._rows(
            "SELECT count() AS n FROM works WHERE open_access.oa_status = $s AND publication_year >= $y GROUP ALL",
            {"s": s, "y": y},
        )
        return int(rows[0]["n"]) if rows else 0

    def prep_d13(self, prefix):
        # the anchored prefix as a half-open range: [prefix, prefix with its last character raised by one)
        return ({"lo": prefix, "hi": prefix[:-1] + chr(ord(prefix[-1]) + 1)},)

    def d13(self, v):
        return [
            r["id"]
            for r in self.cx.query(
                "SELECT record::id(id) AS id FROM works WHERE ids.doi >= $lo AND ids.doi < $hi ORDER BY id LIMIT 100", v
            ).execute()[-1]
        ]

    # ------------------------------------------------------------ capabilities
    def cap_txn_rollback(self, doc):
        n = self.count()
        try:
            self.cx.query(
                "BEGIN TRANSACTION; DELETE $rid; CANCEL TRANSACTION;", {"rid": self._rid(doc["id"])}
            ).execute()
        except Exception as e:  # noqa: BLE001
            # the 3.x client raises for the statements of a cancelled transaction ("The query was not executed due to a cancelled transaction"): that is the rollback working
            if "cancelled transaction" not in str(e):
                raise
        if self.count() != n or self.read(doc["id"]) is None:
            raise RuntimeError("the delete survived the cancelled transaction")
        return "BEGIN TRANSACTION; DELETE $rid; CANCEL TRANSACTION; the work is still there"

    def cap_nested_distinct(self, doc):
        if not self.cx.query("SELECT open_access.oa_status AS s FROM works GROUP BY open_access.oa_status").execute()[
            -1
        ]:
            raise RuntimeError("no value")
        return "SELECT open_access.oa_status AS s FROM works GROUP BY open_access.oa_status"

    def cap_join_like(self, doc):
        # SurrealQL has no JOIN: a lookup of a related record is a record link followed by FETCH. The link here is the work's own record id.
        sql = "SELECT id, id AS linked FROM works LIMIT 1 FETCH linked"
        rows = self.cx.query(sql).execute()[-1]
        if not rows or not isinstance(rows[0].get("linked"), dict):
            raise RuntimeError("the link was not followed")
        return sql

    def cap_time_to_live(self, doc):
        sql = "DEFINE TABLE ttl_probe SCHEMALESS EXPIRE 60s"
        try:
            self.cx.query(sql).execute()
        except Exception as e:
            if self.is_syntax_error(e):
                raise NotImplementedError(f"{sql}: {str(e).splitlines()[0][:200]} (run on the pinned server)")
            raise
        self.cx.query("REMOVE TABLE ttl_probe").execute()
        raise RuntimeError(f"{sql} was accepted; expiry of records was not verified")


class DocSurrealEmbedded(DocSurreal):
    """SurrealDB embedded (humemai/mmdbbench#788): the vendor's Python SDK `surrealdb[embedded]` opens the SurrealKV disk store in the process (`surrealkv://<dir>?sync=...`). The same
    `works` table, record ids, five indexes (`DEFINE INDEX ... CONCURRENTLY`, polled until `ready`), batch insert and SurrealQL texts as the served class, which this class inherits; only the
    store and the client differ. Class `bounded`: the store path option `sync=1s`; the check cell at `strict`: `sync=every`, part of the path the store opens with (the core reads it then) and read
    back from that path, the one place the engine has it (design 6.6). A run works on a copy of the loaded store, because a SurrealKV store is locked by the process that opens it. The queries
    run in the process, so the memory limit is the driver's cgroup and `--cpus` is not applied by this class."""

    name = "surrealdb_embedded"
    klass = "in-process"
    OWN_JOB = True
    DESIGN_ROW = "surrealdb_embedded"
    CLASS_SETTINGS = {tl.CLASS_BOUNDED: {"sync": "1s"}, tl.CLASS_STRICT: {"sync": "every"}}
    DIRNAME = "surrealkv"
    run_stats_cgroup = None

    @classmethod
    def unavailable_reason(cls):
        import importlib.metadata as md

        try:
            md.version(
                "surrealdb-embedded"
            )  # the native engine is a separate distribution (`surrealdb[embedded]`); the client alone cannot open `surrealkv://`
        except md.PackageNotFoundError:
            return "the surrealdb-embedded package is not installed in this environment (install `surrealdb[embedded]`)"
        return None

    def _open_store(self, path):
        from surrealdb import Surreal

        surreal_common.set_embedded_query_memory(self.mem_gb)
        self._opened_url = surreal_common.with_sync("surrealkv://" + path, self.durability)
        self.cx = self.db = Surreal(self._opened_url)
        self.cx.use(NS, DBNAME)

    def load(self, data_dir, store):
        os.makedirs(store, exist_ok=True)
        self.load_conflict_retries = 0
        path = os.path.join(store, self.DIRNAME)
        shutil.rmtree(path, ignore_errors=True)
        t0 = time.time()
        memory_peak.stage("data")
        self._open_store(path)
        n, batch = 0, []
        for _, d, _ in data.iter_docs(self.load_files(data_dir)):
            batch.append(d)
            n += 1
            if len(batch) >= LOAD_BATCH:
                self._load_statement(batch)
                batch = []
        if batch:
            self._load_statement(batch)
        stored = memory_peak.aside("check", self.count)
        if stored != n:
            raise SystemExit(f"stored {stored} of {n} works, the load lost records")
        memory_peak.stage("index")
        for name, fields in self.INDEXES:
            self._define_index(name, fields)
        self.close()
        memory_peak.stage("check")
        size = sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(path) for f in fs)
        return {
            "build_s": time.time() - t0,
            "rows": {"works": n},
            "store_apparent_bytes": size,
            "indexes": self.index_plan(),
            "load_conflict_retries": self.load_conflict_retries,
            "ingest_path": f"`INSERT INTO works $docs RETURN NONE`, {LOAD_BATCH} works per statement through the in-process SDK on the SurrealKV store (the bulk form of INSERT); indexes defined after the load "
            f"(`DEFINE INDEX ... CONCURRENTLY`, polled until `ready`); store path `sync={self.CLASS_SETTINGS[self.durability]['sync']}` (class `{self.durability}`)",
        }

    def open(self, store, run_dir, writable):
        os.makedirs(run_dir, exist_ok=True)
        dst = os.path.join(run_dir, self.DIRNAME)
        shutil.rmtree(dst, ignore_errors=True)
        tl.pagecache.copytree(os.path.join(store, self.DIRNAME), dst)
        self._open_store(dst)

    def client_mode(self, writes):
        return "threads"  # one process holds the store

    def client_thread_copy(self):
        return copy.copy(self)

    def client_close(self):
        pass  # the connection is the cell's

    def close(self):
        if self.cx:
            try:
                self.cx.close()
            except Exception:
                pass
        self.cx = self.db = None

    def run_stats(self):
        return {}

    def version(self):
        return surreal_common.engine_stamp(self.cx)

    def settings(self):
        """The environment of the process the core read when the store opened: the one place the engine has this setting (design 6.6)."""
        return {"sync": surreal_common.sync_of(self._opened_url)}


de.ENGINES[DocSurreal.name] = DocSurreal  # registered here, so document_engines.py needs one import line
de.ENGINES[DocSurrealEmbedded.name] = DocSurrealEmbedded
de.STUBS.pop(DocSurreal.name, None)
