"""SurrealDB (served) in the table lanes (TPC-H, humemai/mmdbbench#328). A multi-model engine in a container of the pinned image, one container per run on a copy of the loaded volume,
the vendor's Python SDK `surrealdb` over the WebSocket RPC (`surreal_common.served_client`, the connection every served SurrealDB arm of the repository opens).
Registered in `table_engines.py` (`ENGINES`; import `table_engines`, not this file).

The engine does not take SQL: the 22 queries are SurrealQL (`table_surreal_queries.py`, one form `surrealql`, outcome `rewrite` in the lane's vocabulary) and the OLTP statements are SurrealQL
statements through the seven operations of `table_native.py`. SurrealQL has no `JOIN`: a query reaches a related row by record id (`type::record('orders', l_orderkey)`), by a subquery
on an indexed column, or by `IN` over a `LET` set. A query that has no such form is `cannot express` and carries the vendor page; the module of the queries says which.

  image       the pinned `surrealdb/surrealdb@sha256:c53cdf22...` (v4.1.4), the digest of every served SurrealDB arm of the repository (the document lanes' `IMAGE`).
  tables      one table per TPC-H table in the database `tpch`, one record per row with the table's column names as fields. The record id is the primary key (the key of the table, or the
              array of the two columns of `partsupp` and `lineitem`), so a lookup by key is a record fetch. Money is `decimal` and a date column is `date` (`VALUES`, the vendor pages there).
  indexes     the lane's one list (`table_tpch.INDEXES`) as `DEFINE INDEX`, the unique ones `UNIQUE`, built after the load with `CONCURRENTLY` and polled until `ready`.
  load        `INSERT INTO t $docs RETURN NONE`, 1,000 records per statement; a statement the server rejects as a transient transaction conflict is sent again (at most 8 attempts), row counts checked.
  durability  class `bounded`: the storage path option `sync=1s` (a flush of the write-ahead log every 1 s); the check cell at `strict`: `sync=every` (the sync of every commit, the engine's own default).
              Both are options of the storage path of `surreal start`, set explicitly, and read back from the startup log (`Sync mode:`, `Background write-ahead-log flushing: ... interval=`).
  transactions the writes of a transactional cell (`read_modify_write`, `tpch_rf1`, `tpch_rf2`) run in one transaction (`has_txn` is True, humemai/mmdbbench#547). The engine's transaction is a
              block of one query text, `BEGIN TRANSACTION; ...; COMMIT TRANSACTION;`, so between `begin` and `commit` the class collects the write statements and `commit` sends them as that one
              query (the parameters renamed per statement, `$d` becomes `$d0`, `$d1`); a failing statement makes the server cancel the whole block (the vendor's documentation, "BEGIN, CANCEL,
              COMMIT"). `rollback` drops what was collected. A read of the cell (the `o_custkey` of `read_modify_write`) is part of the block too: inside `begin` and `commit` `op_get` collects
              `LET $rN = (SELECT VALUE col FROM t WHERE key = $kN)[0];` and returns a reference to `$rN`, which the following write statements use in place of the parameter, so the read and
              the writes are one transaction, as in the other classes. Outside `begin` and `commit` (the single-statement cells) a statement is atomic on its own. `TXN_CHECK` makes the adapter job run a `read_modify_write` whose second
              write fails on the client, and then a block whose second statement fails on the server (`THROW`), and check that the first write is gone each time.
"""

import copy
import json
import os

import re
import subprocess
import time
import uuid

import table_engines as tl
import memory_peak  # noqa: E402
import hostjob  # noqa: E402
import surreal_common
import table_surreal_queries as sq
import table_mongo_queries as mq
import table_native as nat
import table_tpch as tpch

SURREAL_IMAGE = os.environ.get(
    "TABLELANES_SURREALDB_IMAGE",
    "surrealdb/surrealdb@sha256:c53cdf22fd66201d891d1364bea6ee9d9a90db8c5b5d3e23c4f8ce3f0f826371",
)
NS, DBNAME = "bench", "tpch"
BATCH = 1000
NONROOT = "65532:65532"  # the user the image runs as; a new volume is owned by root
CONFLICT_MARKS = (
    "transaction conflict",
    "try again",
)  # the server's words for a write that lost the optimistic check of the storage layer: the statement rolled back and may be sent again
CONFLICT_TRIES = 8
INDEX_WAIT_S = 36_000  # not under the longest load limit, which ends the load from outside
INDEX_POLL_S = 2.0


def record_key(table, doc, schema=tpch):
    """The record id of a row: its primary key (one column: the value; more: their array), or None where the table has none (TPC-C's HISTORY)."""
    k = [doc[c] for c in schema.PRIMARY_KEYS[table]]
    return (k[0] if len(k) == 1 else k) if k else None


def plain_date(value):
    """A `datetime` at midnight as the SDK's `PlainDate`, which SurrealDB stores as its `date` type (a calendar day; a `datetime` value would be an instant)."""
    from surrealdb import PlainDate

    return PlainDate.from_date(value)


def with_id(schema, table, doc):
    """The row as it is stored: a date column as a SurrealDB `date`, and its record id; a table without a primary key gets the server's."""
    for c, k in schema.TABLES[table]:
        if k == "date":
            doc[c] = plain_date(doc[c])
    if (key := record_key(table, doc, schema)) is not None:
        doc["id"] = key
    return doc


class Ref:
    """The server-side variable (`$r0`) that holds a value read inside the open transaction block; a write statement of the block takes it in place of a parameter."""

    def __init__(self, name):
        self.name = name


def is_transient_conflict(exc):
    t = f"{type(exc).__name__}: {exc}".lower()
    return all(m in t for m in CONFLICT_MARKS)


def _block_errors(resp):
    """The (kind, text) of every statement of a raw `query_raw` response that is not OK, and of a response-level error. A response with no statement results is an error too. The `NotExecuted` and `Cancelled`
    statements that follow a failed one are left out, so the first entry is the statement that failed."""
    if not isinstance(resp, dict):
        return [("Response", repr(resp)[:200])]
    if resp.get("error"):
        e = resp["error"]
        return [("Error", str(e.get("message", e) if isinstance(e, dict) else e))]
    results = resp.get("result")
    if not isinstance(results, list) or not results:
        return [("Response", "no statement results")]
    out = []
    for r in results:
        if not isinstance(r, dict) or r.get("status") != "OK":
            d = r.get("details") if isinstance(r, dict) else None
            if isinstance(d, dict) and d.get("kind") in ("NotExecuted", "Cancelled"):
                continue
            out.append(
                (
                    str(r.get("kind", "Error")) if isinstance(r, dict) else "Response",
                    str(r.get("result", r) if isinstance(r, dict) else r),
                )
            )
    return out


class SurrealEngine(nat.NativeMixin, tl.Engine):
    name = "surrealdb"
    klass = "served"
    has_txn = True
    TXN_CHECK = True
    TPCC = True
    # money `decimal` (https://surrealdb.com/docs/surrealql/datamodel/numbers), dates `date`
    # (https://surrealdb.com/docs/reference/query-language/language-primitives/data-types/dates-and-times); `with_id` makes the date
    STORED_TYPES = "money and rates `decimal`, dates `date`, time stamps `datetime`"
    VALUES = tpch.EXACT
    txn = None  # the transaction a TPC-C client holds open (table_tpcc_docs.py)
    FORM = "surrealql"
    DESIGN_ROW = "surrealdb_served"
    SYNC_OPTION = {tl.CLASS_BOUNDED: "1s", tl.CLASS_STRICT: "every"}
    CLASS_SETTINGS = {
        tl.CLASS_BOUNDED: {"sync_mode": "background syncing on interval", "wal_flush_interval_ms": 1000},
        tl.CLASS_STRICT: {"sync_mode": "every transaction commit"},
    }
    run_stats_cgroup = tl.PostgresEngine.run_stats  # the container's cgroup counters (reads `self.cname`)

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.db = None
        self.retries = 0
        self._buf = None  # the writes of the open transaction block, (statement, variables), or None outside one

    def index_plan(self):
        return [
            f"DEFINE INDEX {tpch.index_name(t, c, u)} ON {t} FIELDS {', '.join(c)}{' UNIQUE' if u else ''}"
            for t, c, u in self.schema.INDEXES
        ]

    # ------------------------------------------------------------ the container
    def _log(self):
        r = tl._sh("docker", "logs", self.cname, check=False)
        return (r.stdout or "") + (r.stderr or "")

    def _prepare_volume(self, vol):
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

    def _start(self, volume):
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
            SURREAL_IMAGE,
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
        self.cname = cname  # recorded before the container exists, so close() removes it however `docker run -d` ends
        with tl.term_deferred():
            r = subprocess.run(args, capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError("docker run failed: " + r.stderr.strip()[:300])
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

    def _retry(self, sql, vars=None):
        """One statement of the load. A conflict the server marks as retryable rolled the whole statement back, so sending it again cannot store a row twice."""
        for attempt in range(1, CONFLICT_TRIES + 1):
            try:
                return self.cx.query(sql, vars).execute()[-1]
            except Exception as e:  # noqa: BLE001
                if not is_transient_conflict(e) or attempt == CONFLICT_TRIES:
                    raise
                self.retries += 1
                time.sleep(0.5 * attempt)

    def _define_index(self, name, table, cols, unique):
        self._retry(
            f"DEFINE INDEX {name} ON {table} FIELDS {', '.join(cols)}{' UNIQUE' if unique else ''} CONCURRENTLY"
        )
        deadline = time.time() + INDEX_WAIT_S
        while True:
            info = self._retry(f"INFO FOR INDEX {name} ON {table}")
            last = info["building"] if isinstance(info, dict) else info
            st = last["status"] if isinstance(last, dict) else last
            if st == "ready":
                return
            if st == "error" or time.time() > deadline:
                raise SystemExit(f"index {name} is {st} ({last})")
            time.sleep(INDEX_POLL_S)

    # ------------------------------------------------------------ load and open
    def load(self, data_dir, store):
        os.makedirs(store, exist_ok=True)
        vol = f"tl_sdb_golden_{uuid.uuid4().hex[:8]}"
        self._prepare_volume(vol)
        t0 = time.time()
        memory_peak.stage("data")
        ok = False
        counts = {}
        try:
            self._start(vol)
            self.retries = 0
            version = str(self.cx.version()).replace("surrealdb-", "")
            for t in self.schema.LOAD_ORDER:
                names = [c for c, _ in self.schema.TABLES[t]]
                batch, n = [], 0
                for row in self.schema.read_table(os.path.join(data_dir, f"{t}.tbl"), t, as_decimal=True):
                    d = dict(zip(names, row))
                    batch.append(with_id(self.schema, t, d))
                    n += 1
                    if len(batch) >= BATCH:
                        self._retry(f"INSERT INTO {t} $docs RETURN NONE", {"docs": batch})
                        batch = []
                if batch:
                    self._retry(f"INSERT INTO {t} $docs RETURN NONE", {"docs": batch})
                counts[t] = n
                memory_peak.stage("check")
                got = self._retry(f"SELECT count() AS n FROM {t} GROUP ALL")
                stored = int(got[0]["n"]) if got else 0
                want = sum(1 for _ in open(os.path.join(data_dir, f"{t}.tbl"), "rb"))
                if stored != want:
                    raise SystemExit(f"{t}: stored {stored} of {want} rows, the load lost records")
                memory_peak.resume("data")
            t_ix = time.time()
            memory_peak.stage("index")
            for t, cols, uniq in self.schema.INDEXES:
                self._define_index(tpch.index_name(t, cols, uniq), t, cols, uniq)
            index_s = time.time() - t_ix
            memory_peak.stage("check")
            self.cx.close()
            self.cx = self.db = None
            tl._sh("docker", "stop", "-t", "120", self.cname)
            tl.remove_container(self.cname, check=True)
            self.cname = None
            ok = True
        finally:  # a failed load must not leave its container or its volume behind
            if not ok:
                self.cx = self.db = None
                tl.remove_container(getattr(self, "cname", None) or "none", check=False)
                tl._sh("docker", "volume", "rm", "-f", vol, check=False)
        with open(os.path.join(store, "store.json"), "w") as fh:
            json.dump({"volume": vol, "image": SURREAL_IMAGE}, fh)
        return {
            "build_s": time.time() - t0,
            "index_s": index_s,
            "rows": counts,
            "volume": vol,
            "indexes": self.index_plan(),
            "server_version": version,
            "load_conflict_retries": self.retries,
            "ingest_path": f"`INSERT INTO t $docs RETURN NONE`, {BATCH} records per statement over the WebSocket RPC, record id = primary key; indexes after the load (`DEFINE INDEX ... CONCURRENTLY`, "
            f"polled until `ready`); SurrealKV `sync={self.SYNC_OPTION[self.durability]}` (class `{self.durability}`)",
        }

    def open(self, store, run_dir, writable):
        vol = json.load(open(os.path.join(store, "store.json")))["volume"]
        self.run_vol = f"tl_sdb_run_{uuid.uuid4().hex[:10]}"
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, self.run_vol)
        r = tl.copy_volume(vol, self.run_vol, tl.PG_IMAGE, self.mem_gb)
        self.clone_checked(r)
        self._start(self.run_vol)

    def reopen(self, run_dir, run_vol):
        self.run_vol = run_vol
        self._start(run_vol)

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
                if (
                    self.keep_store
                ):  # a clean stop: the log flushed every second is on disk when the check's server starts
                    tl._sh("docker", "stop", "-t", "120", self.cname, check=False)
                tl.remove_container(self.cname, check=False)
            if getattr(self, "run_vol", None) and not self.keep_store:
                tl._sh("docker", "volume", "rm", "-f", self.run_vol, check=False)

    def run_stats(self):
        out = self.run_stats_cgroup()
        import surreal_common

        surreal_common.stamp_reconnects(out, self)
        return out

    def version(self):
        return (
            "surrealdb "
            + str(self.cx.version()).replace("surrealdb-", "")
            + " image "
            + SURREAL_IMAGE.split("@")[-1][:19]
        )

    def settings(self):
        """Read back from the startup log of the running server, never assumed."""
        log = self._log()
        out = {}
        out["sync_mode"], out["wal_flush_interval_ms"] = surreal_common.sync_readback(log)
        for key, pat in (
            ("memory_limit_bytes", r"total memory limit: (\d+)"),
            ("block_cache_bytes", r"(?:Memory manager: block cache size|Setting block cache capacity): (\d+)"),
        ):
            m = re.search(pat, log)
            out[key] = int(m.group(1)) if m else None
        out["container_memory_gb"] = self.mem_gb
        return out

    def is_syntax_error(self, exc):
        t = f"{type(exc).__name__}: {exc}"
        return isinstance(exc, nat.CannotExpress) or "Parse error" in t or "Invalid function/constant path" in t

    # ------------------------------------------------------------ the 22 queries
    def run_query(self, n, stmts):
        nat.check_params(n, stmts, mq.QUERIES[n][4])
        return self._run_surrealql(n, sq.SURREALQL[n])

    def run_stream_query(self, bindings, index, n, stmts):
        query = bindings.request("surrealql", index, n, stmts)
        return self._run_surrealql(n, query)

    def _run_surrealql(self, n, query):
        _, _, cols, scalar, _ = mq.QUERIES[n]
        # the client's `Null` stays in the answer: `nat.plain_rows` turns it into None after the clock
        res = self.cx.query(query).execute()[-1]
        return nat.to_rows(res or [], cols, scalar)

    # ------------------------------------------------------------ the OLTP statements
    def op_insert(self, table, docs):
        batch = [with_id(self.schema, table, dict(d)) for d in docs]
        self._write(f"INSERT INTO {table} $docs RETURN NONE", {"docs": batch})

    @staticmethod
    def _target(table, keycol, var):
        """(the target of a statement, the clause after it) for one row by `keycol`: where the key is the whole primary key the row is addressed by its record id (`type::record`), the
        record fetch of the vendor's documentation (the module text); a column that is only part of the key (`l_orderkey` of lineitem) is a `WHERE` on the indexed column."""
        if tpch.whole_key(table, keycol):
            return f"type::record('{table}', {var})", ""
        return table, f" WHERE {keycol} = {var}"

    def op_get(self, table, keycol, key, col):
        if self._buf is not None and col:
            n = len(self._buf)
            tgt, where = self._target(table, keycol, f"$k{n}")
            self._buf.append((f"LET $r{n} = (SELECT VALUE {col} FROM {tgt}{where})[0]", {f"k{n}": key}))
            return [(Ref(f"$r{n}"),)]
        names = [c for c, _ in tpch.TABLES[table]]
        tgt, where = self._target(table, keycol, "$k")
        rows = self.cx.query(f"SELECT * FROM {tgt}{where}", {"k": key}).execute()[-1]
        return [(r[col],) if col else tuple(r[c] for c in names) for r in rows]

    def op_inc(self, table, col, delta, keycol, key):
        tgt, where = self._target(table, keycol, "$k")
        self._write(f"UPDATE {tgt} SET {col} = {col} + $d{where} RETURN NONE", {"d": delta, "k": key})

    def op_delete(self, table, keycol, key):
        tgt, where = self._target(table, keycol, "$k")
        self._write(f"DELETE {tgt}{where} RETURN NONE", {"k": key})

    def op_count_in(self, table, col, keys):
        r = self.cx.query(f"SELECT count() AS n FROM {table} WHERE {col} IN $keys GROUP ALL", {"keys": keys}).execute()[
            -1
        ]
        return int(r[0]["n"]) if r else 0

    def op_aggregates(self, table, cols):
        agg = ", ".join(f"{'count()' if c == '*' else f'math::sum({c})'} AS a{i}" for i, c in enumerate(cols))
        r = self.cx.query(f"SELECT {agg} FROM {table} GROUP ALL").execute()[-1]
        d = r[0] if r else {}
        return [d.get(f"a{i}") or 0 for i in range(len(cols))]

    # the transaction block (see the module text)
    def _write(self, sql, vars):
        """A write statement: sent at once outside a transaction, collected for `commit` inside one."""
        if self._buf is None:
            return self.cx.query(sql, vars).execute()
        n = len(self._buf)
        refs = {
            k: v.name for k, v in vars.items() if isinstance(v, Ref)
        }  # a value read inside this block: the variable itself
        names = set(vars) - set(refs)
        self._buf.append(
            (
                re.sub(
                    r"\$(\w+)",
                    lambda m: (
                        refs[m.group(1)]
                        if m.group(1) in refs
                        else f"${m.group(1)}{n}"
                        if m.group(1) in names
                        else m.group(0)
                    ),
                    sql,
                ),
                {f"{k}{n}": v for k, v in vars.items() if k in names},
            )
        )

    def key_value(self, v):
        return v if isinstance(v, Ref) else int(v)

    def client_connect(self, writes):
        self.cx = self.db = surreal_common.served_client(
            url=f"ws://127.0.0.1:{self.port}/rpc", ns=NS, db=DBNAME, reply_timeout_s=surreal_common.REPLY_TIMEOUT_S
        )
        self._buf = None

    def client_close(self):
        self.cx.close()

    def is_conflict(self, exc):
        return is_transient_conflict(exc) or "can be retried" in str(exc)  # the server's own words for a write conflict

    def begin(self):
        self._buf = []

    def commit(self):
        buf, self._buf = self._buf, None
        if buf:
            self._block(
                "BEGIN TRANSACTION;\n"
                + "\n".join(sql.rstrip().rstrip(";") + ";" for sql, _ in buf)
                + "\nCOMMIT TRANSACTION;",
                {k: v for _, vs in buf for k, v in vs.items()},
            )

    def _block(self, sql, vars):
        """Send one BEGIN .. COMMIT block and check EVERY statement result: `query_raw` returns the result of each statement (served and embedded alike), so a block the server or the core cancelled is seen
        and not taken for an answer. Raises when any statement failed."""
        resp = self.cx.query_raw(sql, vars)
        errs = _block_errors(resp)
        if errs:
            raise RuntimeError("SurrealDB transaction block failed: " + "; ".join(f"{k}: {t}" for k, t in errs)[:400])
        return resp

    def rollback(self):
        self._buf = None

    def server_failure_check(self, key):
        """A block whose second statement fails on the server: the first statement (a write to the order of `key`) must not stay (the part of `cells.rollback_check` that a client-side failure cannot reach, because `commit` sends the block in one request)."""
        sel = "SELECT o_totalprice FROM orders WHERE o_orderkey = $k"
        before = self.cx.query(sel, {"k": key}).execute()[-1]
        resp = self.cx.query_raw(
            "BEGIN TRANSACTION;\nUPDATE orders SET o_totalprice = o_totalprice + 1 WHERE o_orderkey = $k RETURN NONE;\nTHROW 'injected failure';\nCOMMIT TRANSACTION;",
            {"k": key},
        )
        errs = _block_errors(resp)
        if not any(
            k == "Thrown" and "injected failure" in t for k, t in errs
        ):  # a transport or other failure is not proof of a rollback: only the injected THROW is
            return {
                "status": "error",
                "error": "the injected failure did not come back from the server: "
                + (repr(errs)[:300] if errs else repr(resp)[:300]),
                "client_saw_error": False,
            }
        after = self.cx.query(sel, {"k": key}).execute()[-1]
        return {
            "status": "ok" if after == before else "error",
            "error": "" if after == before else f"the first write stayed: {before} became {after}",
            "client_saw_error": True,
        }


# ---------------------------------------------------------------------------------------------------------------------------------------------------------------------
# SurrealDB embedded: the in-process arm of the roster (design 6.1 and 6.6)


class SurrealEmbeddedEngine(SurrealEngine):
    """SurrealDB embedded (humemai/mmdbbench#328): the vendor's Python SDK `surrealdb[embedded]` 3.0.0 opens the SurrealKV disk store in the process (`surrealkv://<dir>`), the SDK carries core 4.0.0.
    The same tables, record ids, indexes, bulk statement and 22 SurrealQL queries as the served class, word for word (the 2.3.10 core of the SDK 2.0.0 needed `type::thing`, a subquery around
    `GROUP BY ... ORDER BY` and a range on the second column of a compound index; none of the three is needed on 4.0.0, measured in humemai/mmdbbench#501). The queries run in the process, so the memory budget of the cell is the budget of the
    process (the driver's cgroup) and `--cpus` is not applied by this class.

    transactions as the served class (`has_txn` is True, `TXN_CHECK` is True): the writes of a transactional cell are collected between `begin` and `commit` and sent as one `BEGIN TRANSACTION; ...; COMMIT TRANSACTION;`
                block, `rollback` drops them, and the adapter job's check (a failing write, then a `THROW` inside a block) runs on the in-process core as well.

    durability  class `bounded`: the store path option `sync=1s` (design 6.6, a background flush at the interval, the window not verified, no flag); the check cell at `strict`: `sync=every`
                (a sync at every commit). The core reads the option when the datastore opens, so it is part of the path (`surreal_common.with_sync`) and the read-back is that path, which is all the
                engine offers (no SurrealQL read-back; design 6.6 says so).
    """

    name = "surrealdb_embedded"
    klass = "in-process"
    OWN_JOB = True
    DESIGN_ROW = "surrealdb_embedded"
    CLASS_SETTINGS = {tl.CLASS_BOUNDED: {"sync": "1s"}, tl.CLASS_STRICT: {"sync": "every"}}
    DIRNAME = "surrealkv"
    run_stats_cgroup = None
    # has_txn and TXN_CHECK are the served class's True: the same `BEGIN TRANSACTION; ...; COMMIT TRANSACTION;` block, sent through `query_raw` of the in-process client (humemai/mmdbbench#547, #546)

    def _open_store(self, path):
        import surreal_common
        from surrealdb import Surreal

        surreal_common.set_embedded_query_memory(self.mem_gb)
        self._opened_url = surreal_common.with_sync("surrealkv://" + path, self.durability)
        self.cx = self.db = Surreal(self._opened_url)
        self.cx.use(NS, DBNAME)

    def load(self, data_dir, store):
        import shutil

        os.makedirs(store, exist_ok=True)
        path = os.path.join(store, self.DIRNAME)
        shutil.rmtree(path, ignore_errors=True)
        t0 = time.time()
        memory_peak.stage("data")
        counts = {}
        self._open_store(path)
        self.retries = 0
        version = self.version()
        for t in self.schema.LOAD_ORDER:
            names = [c for c, _ in self.schema.TABLES[t]]
            # the in-process SDK speaks plain `cbor`, which carries a date as a `datetime` at midnight; a `date` field turns it into a date on every write
            # (https://surrealdb.com/docs/surrealql/statements/define/field)
            for c, k in self.schema.TABLES[t]:
                if k == "date":
                    self._retry(f"DEFINE FIELD {c} ON TABLE {t} TYPE date")
            batch, n = [], 0
            for row in self.schema.read_table(os.path.join(data_dir, f"{t}.tbl"), t, as_decimal=True):
                d = dict(zip(names, row))
                batch.append(with_id(self.schema, t, d))
                n += 1
                if len(batch) >= BATCH:
                    self._retry(f"INSERT INTO {t} $docs RETURN NONE", {"docs": batch})
                    batch = []
            if batch:
                self._retry(f"INSERT INTO {t} $docs RETURN NONE", {"docs": batch})
            counts[t] = n
            memory_peak.stage("check")
            got = self._retry(f"SELECT count() AS n FROM {t} GROUP ALL")
            stored = int(got[0]["n"]) if got else 0
            want = sum(1 for _ in open(os.path.join(data_dir, f"{t}.tbl"), "rb"))
            if stored != want:
                raise SystemExit(f"{t}: stored {stored} of {want} rows, the load lost records")
            memory_peak.resume("data")
        t_ix = time.time()
        memory_peak.stage("index")
        for t, cols, uniq in self.schema.INDEXES:
            self._define_index(tpch.index_name(t, cols, uniq), t, cols, uniq)
        index_s = time.time() - t_ix
        memory_peak.stage("check")
        self.close()
        return {
            "build_s": time.time() - t0,
            "index_s": index_s,
            "rows": counts,
            "indexes": self.index_plan(),
            "server_version": version,
            "load_conflict_retries": self.retries,
            "ingest_path": f"`INSERT INTO t $docs RETURN NONE`, {BATCH} records per statement through the in-process SDK on the SurrealKV store, record id = primary key; indexes after the load; a date column is a `TYPE date` field, because the in-process SDK sends a date as a `datetime` "
            f"(`DEFINE INDEX ... CONCURRENTLY`, polled until `ready`); store path `sync={self.CLASS_SETTINGS[self.durability]['sync']}` (class `{self.durability}`)",
        }

    def open(self, store, run_dir, writable):
        import shutil

        os.makedirs(run_dir, exist_ok=True)
        dst = os.path.join(run_dir, self.DIRNAME)
        shutil.rmtree(dst, ignore_errors=True)
        tl.pagecache.copytree(
            os.path.join(store, self.DIRNAME), dst
        )  # every run works on a copy of the loaded store (a SurrealKV store is locked by the process that opens it)
        self._open_store(dst)

    def reopen(self, run_dir, run_vol):
        self._open_store(os.path.join(run_dir, self.DIRNAME))

    def client_mode(self, writes):
        return "threads"  # one process holds the store

    def client_thread_copy(self):
        e = copy.copy(self)
        e._buf = None
        return e

    def client_close(self):
        pass  # the connection is the cell's

    def probe_open(self, run_dir):
        import shutil

        os.makedirs(run_dir, exist_ok=True)
        path = os.path.join(run_dir, "probe_" + self.DIRNAME)
        shutil.rmtree(path, ignore_errors=True)
        self._open_store(path)

    def probe_commit(self, i):
        self.cx.query("CREATE probe SET v = 'x'").execute()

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
        import surreal_common

        return surreal_common.engine_stamp(self.cx)

    def settings(self):
        """The environment of the process the core read when the store opened: the one place the engine has this setting (design 6.6)."""
        import surreal_common

        return {"sync": surreal_common.sync_of(self._opened_url)}
