"""SurrealDB (served) in the table lanes (TPC-H, humemai/mmdbbench#328). A multi-model engine in a container of the pinned image, one container per run on a copy of the loaded volume,
the vendor's Python SDK `surrealdb` over the WebSocket RPC (`surreal_common.served_client`, the connection every served SurrealDB arm of the repository opens).
Registered in `table_engines.py` (`ENGINES`; import `table_engines`, not this file).

The engine does not take SQL: the 22 queries are SurrealQL (`table_surreal_queries.py`, one form `surrealql`, outcome `rewrite` in the lane's vocabulary) and the OLTP statements are SurrealQL
statements through the seven operations of `table_native.py`. SurrealQL has no `JOIN`: a query reaches a related row by record id (`type::record('orders', l_orderkey)`), by a subquery
on an indexed column, or by `IN` over a `LET` set. A query that has no such form is `cannot express` and carries the vendor page; the module of the queries says which.

  image       the pinned `surrealdb/surrealdb@sha256:516880cf...` (v3.2.6), the digest of every served SurrealDB arm of the repository (the document lanes' `IMAGE`).
  tables      one table per TPC-H table in the database `tpch`, one record per row with the table's column names as fields. The record id is the primary key (the key of the table, or the
              array of the two columns of `partsupp` and `lineitem`), so a lookup by key is a record fetch. Dates are ISO text and decimals floats, as in the other native classes.
  indexes     the lane's one list (`table_tpch.INDEXES`) as `DEFINE INDEX`, the unique ones `UNIQUE`, built after the load with `CONCURRENTLY` and polled until `ready`.
  load        `INSERT INTO t $docs RETURN NONE`, 1,000 records per statement; a statement the server rejects as a transient transaction conflict is sent again (at most 8 attempts), row counts checked.
  durability  class `bounded`: the RocksDB path option `sync=1s` (a flush of the write-ahead log every 1 s); the check cell at `strict`: `sync=every` (the sync of every commit, the engine's own default).
              Both are options of the storage path of `surreal start`, set explicitly, and read back from the startup log (`Sync mode:`, `Background write-ahead-log flushing: ... interval=`).
  transactions the writes of a transactional cell (`read_modify_write`, `tpch_rf1`, `tpch_rf2`) run in one transaction (`has_txn` is True, humemai/mmdbbench#547). The engine's transaction is a
              block of one query text, `BEGIN TRANSACTION; ...; COMMIT TRANSACTION;`, so between `begin` and `commit` the class collects the write statements and `commit` sends them as that one
              query (the parameters renamed per statement, `$d` becomes `$d0`, `$d1`); a failing statement makes the server cancel the whole block (the vendor's documentation, "BEGIN, CANCEL,
              COMMIT"). `rollback` drops what was collected. A read of the cell (the `o_custkey` of `read_modify_write`) is part of the block too: inside `begin` and `commit` `op_get` collects
              `LET $rN = (SELECT VALUE col FROM t WHERE key = $kN)[0];` and returns a reference to `$rN`, which the following write statements use in place of the parameter, so the read and
              the writes are one transaction, as in the other classes. Outside `begin` and `commit` (the single-statement cells) a statement is atomic on its own. `TXN_CHECK` makes the adapter job run a `read_modify_write` whose second
              write fails on the client, and then a block whose second statement fails on the server (`THROW`), and check that the first write is gone each time.
"""
import json
import os
import re
import subprocess
import time
import uuid

import table_engines as tl
import table_surreal_queries as sq
import table_mongo_queries as mq
import table_native as nat
import table_tpch as tpch

SURREAL_IMAGE = os.environ.get("TABLELANES_SURREALDB_IMAGE", "surrealdb/surrealdb@sha256:516880cf27ee605f026cbd4f9381d154bc6d7c46a7d1d128205c9686ef234ff3")
NS, DBNAME = "bench", "tpch"
BATCH = 1000
NONROOT = "65532:65532"      # the user the image runs as; a new volume is owned by root
CONFLICT_MARKS = ("transaction conflict", "try again")      # the server's words for a write that lost the optimistic check of the RocksDB layer: the statement rolled back and may be sent again
CONFLICT_TRIES = 8
INDEX_WAIT_S = 4 * 3600
INDEX_POLL_S = 2.0
PK = {"region": ("r_regionkey",), "nation": ("n_nationkey",), "supplier": ("s_suppkey",), "customer": ("c_custkey",), "part": ("p_partkey",),
      "partsupp": ("ps_partkey", "ps_suppkey"), "orders": ("o_orderkey",), "lineitem": ("l_orderkey", "l_linenumber")}


def record_key(table, doc):
    """The record id of a row: its primary key (one column: the value; two: the array of both)."""
    k = [doc[c] for c in PK[table]]
    return k[0] if len(k) == 1 else k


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
            out.append((str(r.get("kind", "Error")) if isinstance(r, dict) else "Response", str(r.get("result", r) if isinstance(r, dict) else r)))
    return out


class SurrealEngine(nat.NativeMixin, tl.Engine):
    name = "surrealdb"
    klass = "served"
    has_txn = True
    TXN_CHECK = True
    FORM = "surrealql"
    DESIGN_ROW = "surrealdb_served"
    SYNC_OPTION = {tl.CLASS_BOUNDED: "1s", tl.CLASS_STRICT: "every"}
    CLASS_SETTINGS = {tl.CLASS_BOUNDED: {"sync_mode": "background syncing on interval", "wal_flush_interval_ms": 1000},
                      tl.CLASS_STRICT: {"sync_mode": "every transaction commit"}}
    run_stats_cgroup = tl.PostgresEngine.run_stats      # the container's cgroup counters (reads `self.cname`)

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.db = None
        self.retries = 0
        self._buf = None        # the writes of the open transaction block, (statement, variables), or None outside one

    def index_plan(self):
        return [f"DEFINE INDEX {tpch.index_name(t, c, u)} ON {t} FIELDS {', '.join(c)}{' UNIQUE' if u else ''}" for t, c, u in tpch.INDEXES]

    # ------------------------------------------------------------ the container
    def _log(self):
        r = tl._sh("docker", "logs", self.cname, check=False)
        return (r.stdout or "") + (r.stderr or "")

    def _prepare_volume(self, vol):
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, vol)
        tl._sh("docker", "run", "--rm", "--label", tl.RUN_LABEL, "--entrypoint", "chown", "-v", f"{vol}:/d", tl.PG_IMAGE, NONROOT, "/d")

    def _start(self, volume):
        cname = f"tl-sdb-{uuid.uuid4().hex[:10]}"
        path = f"rocksdb:/store/db?sync={self.SYNC_OPTION[self.durability]}"
        args = ["docker", "run", "-d", "--name", cname, "--label", tl.LABEL, "--label", tl.RUN_LABEL, "--cpuset-cpus", self.cpus, "--memory", tl.docker_memory(self.mem_gb),
                "-v", f"{volume}:/store", "-p", "127.0.0.1::8000", SURREAL_IMAGE, "start", "--user", "root", "--pass", "root", "--log", "info", "--no-banner", path]
        self.cname = cname      # recorded before the container exists, so close() removes it however `docker run -d` ends
        with tl.term_deferred():
            r = subprocess.run(args, capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError("docker run failed: " + r.stderr.strip()[:300])
        port = int(tl._sh("docker", "port", cname, "8000/tcp").stdout.split("\n")[0].split(":")[-1].strip())
        import surreal_common
        deadline = time.time() + 180
        while True:
            try:
                self.cx = surreal_common.served_client(url=f"ws://127.0.0.1:{port}/rpc", ns=NS, db=DBNAME)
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
                return self.cx.query(sql, vars)
            except Exception as e:  # noqa: BLE001
                if not is_transient_conflict(e) or attempt == CONFLICT_TRIES:
                    raise
                self.retries += 1
                time.sleep(0.5 * attempt)

    def _define_index(self, name, table, cols, unique):
        self._retry(f"DEFINE INDEX {name} ON {table} FIELDS {', '.join(cols)}{' UNIQUE' if unique else ''} CONCURRENTLY")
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
        ok = False
        counts = {}
        try:
            self._start(vol)
            self.retries = 0
            version = str(self.cx.version()).replace("surrealdb-", "")
            for t in tpch.LOAD_ORDER:
                names = [c for c, _ in tpch.TABLES[t]]
                batch, n = [], 0
                for row in tpch.read_table(os.path.join(data_dir, f"{t}.tbl"), t, as_decimal=False):
                    d = dict(zip(names, row))
                    d["id"] = record_key(t, d)
                    batch.append(d)
                    n += 1
                    if len(batch) >= BATCH:
                        self._retry(f"INSERT INTO {t} $docs RETURN NONE", {"docs": batch})
                        batch = []
                if batch:
                    self._retry(f"INSERT INTO {t} $docs RETURN NONE", {"docs": batch})
                counts[t] = n
                got = self._retry(f"SELECT count() AS n FROM {t} GROUP ALL")
                stored = int(got[0]["n"]) if got else 0
                want = sum(1 for _ in open(os.path.join(data_dir, f"{t}.tbl"), "rb"))
                if stored != want:
                    raise SystemExit(f"{t}: stored {stored} of {want} rows, the load lost records")
            t_ix = time.time()
            for t, cols, uniq in tpch.INDEXES:
                self._define_index(tpch.index_name(t, cols, uniq), t, cols, uniq)
            index_s = time.time() - t_ix
            self.cx.close()
            self.cx = self.db = None
            tl._sh("docker", "stop", "-t", "120", self.cname)
            tl._sh("docker", "rm", "-f", self.cname)
            self.cname = None
            ok = True
        finally:       # a failed load must not leave its container or its volume behind
            if not ok:
                self.cx = self.db = None
                tl._sh("docker", "rm", "-f", "-v", getattr(self, "cname", None) or "none", check=False)
                tl._sh("docker", "volume", "rm", "-f", vol, check=False)
        with open(os.path.join(store, "store.json"), "w") as fh:
            json.dump({"volume": vol, "image": SURREAL_IMAGE}, fh)
        return {"build_s": time.time() - t0, "index_s": index_s, "rows": counts, "volume": vol, "indexes": self.index_plan(), "server_version": version, "load_conflict_retries": self.retries,
                "ingest_path": f"`INSERT INTO t $docs RETURN NONE`, {BATCH} records per statement over the WebSocket RPC, record id = primary key; indexes after the load (`DEFINE INDEX ... CONCURRENTLY`, "
                               f"polled until `ready`); RocksDB `sync={self.SYNC_OPTION[self.durability]}` (class `{self.durability}`)"}

    def open(self, store, run_dir, writable):
        vol = json.load(open(os.path.join(store, "store.json")))["volume"]
        self.run_vol = f"tl_sdb_run_{uuid.uuid4().hex[:10]}"
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, self.run_vol)
        r = subprocess.run(["docker", "run", "--rm", "--label", tl.LABEL, "--label", tl.RUN_LABEL, "--entrypoint", "cp", "-v", f"{vol}:/from:ro", "-v", f"{self.run_vol}:/to",
                            tl.PG_IMAGE, "-a", "/from/.", "/to/"], capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError("clone failed: " + r.stderr.strip()[:300])
        self._start(self.run_vol)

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
                tl._sh("docker", "rm", "-f", "-v", self.cname, check=False)
            if getattr(self, "run_vol", None):
                tl._sh("docker", "volume", "rm", "-f", self.run_vol, check=False)

    def run_stats(self):
        out = self.run_stats_cgroup()
        import surreal_common
        surreal_common.stamp_reconnects(out, self)
        return out

    def version(self):
        return "surrealdb " + str(self.cx.version()).replace("surrealdb-", "") + " image " + SURREAL_IMAGE.split("@")[-1][:19]

    def settings(self):
        """Read back from the startup log of the running server, never assumed."""
        log = self._log()
        out = {}
        m = re.search(r"Sync mode: ([^\r\n]+)", log)
        out["sync_mode"] = m.group(1).strip() if m else None
        m = re.search(r"Background write-ahead-log flushing: enabled \(interval=(\d+)ms\)", log)
        out["wal_flush_interval_ms"] = int(m.group(1)) if m else None
        for key, pat in (("memory_limit_bytes", r"total memory limit: (\d+)"), ("block_cache_bytes", r"Memory manager: block cache size: (\d+)")):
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
        _, _, cols, scalar, _ = mq.QUERIES[n]
        res = self.cx.query(sq.SURREALQL[n])
        return nat.to_rows(res or [], cols, scalar)

    # ------------------------------------------------------------ the OLTP statements
    def op_insert(self, table, docs):
        batch = [{**d, "id": record_key(table, d)} for d in docs]
        self._write(f"INSERT INTO {table} $docs RETURN NONE", {"docs": batch})

    def op_get(self, table, keycol, key, col):
        if self._buf is not None and col:
            n = len(self._buf)
            self._buf.append((f"LET $r{n} = (SELECT VALUE {col} FROM {table} WHERE {keycol} = $k{n})[0]", {f"k{n}": key}))
            return [(Ref(f"$r{n}"),)]
        names = [c for c, _ in tpch.TABLES[table]]
        rows = self.cx.query(f"SELECT * FROM {table} WHERE {keycol} = $k", {"k": key})
        return [(r[col],) if col else tuple(r[c] for c in names) for r in rows]

    def op_inc(self, table, col, delta, keycol, key):
        self._write(f"UPDATE {table} SET {col} = {col} + $d WHERE {keycol} = $k RETURN NONE", {"d": delta, "k": key})

    def op_delete(self, table, keycol, key):
        self._write(f"DELETE {table} WHERE {keycol} = $k RETURN NONE", {"k": key})

    def op_count_in(self, table, col, keys):
        r = self.cx.query(f"SELECT count() AS n FROM {table} WHERE {col} IN $keys GROUP ALL", {"keys": keys})
        return int(r[0]["n"]) if r else 0

    def op_aggregates(self, table, cols):
        agg = ", ".join(f"{'count()' if c == '*' else f'math::sum({c})'} AS a{i}" for i, c in enumerate(cols))
        r = self.cx.query(f"SELECT {agg} FROM {table} GROUP ALL")
        d = r[0] if r else {}
        return [d.get(f"a{i}") or 0 for i in range(len(cols))]

    # the transaction block (see the module text)
    def _write(self, sql, vars):
        """A write statement: sent at once outside a transaction, collected for `commit` inside one."""
        if self._buf is None:
            return self.cx.query(sql, vars)
        n = len(self._buf)
        refs = {k: v.name for k, v in vars.items() if isinstance(v, Ref)}      # a value read inside this block: the variable itself
        names = set(vars) - set(refs)
        self._buf.append((re.sub(r"\$(\w+)", lambda m: refs[m.group(1)] if m.group(1) in refs else f"${m.group(1)}{n}" if m.group(1) in names else m.group(0), sql),
                          {f"{k}{n}": v for k, v in vars.items() if k in names}))

    def key_value(self, v):
        return v if isinstance(v, Ref) else int(v)

    def begin(self):
        self._buf = []

    def commit(self):
        buf, self._buf = self._buf, None
        if buf:
            self._block("BEGIN TRANSACTION;\n" + "\n".join(sql.rstrip().rstrip(";") + ";" for sql, _ in buf) + "\nCOMMIT TRANSACTION;", {k: v for _, vs in buf for k, v in vs.items()})

    def _block(self, sql, vars):
        """Send one BEGIN .. COMMIT block and check EVERY statement result: `query()` of SDK 2.0.0 looks only at the first one, so a block the server cancelled can come back as None. Raises when any
        statement failed."""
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
        before = self.cx.query(sel, {"k": key})
        resp = self.cx.query_raw("BEGIN TRANSACTION;\nUPDATE orders SET o_totalprice = o_totalprice + 1 WHERE o_orderkey = $k RETURN NONE;\nTHROW 'injected failure';\nCOMMIT TRANSACTION;", {"k": key})
        errs = _block_errors(resp)
        if not any(k == "Thrown" and "injected failure" in t for k, t in errs):     # a transport or other failure is not proof of a rollback: only the injected THROW is
            return {"status": "error", "error": "the injected failure did not come back from the server: " + (repr(errs)[:300] if errs else repr(resp)[:300]), "client_saw_error": False}
        after = self.cx.query(sel, {"k": key})
        return {"status": "ok" if after == before else "error", "error": "" if after == before else f"the first write stayed: {before} became {after}", "client_saw_error": True}


# ---------------------------------------------------------------------------------------------------------------------------------------------------------------------
# SurrealDB embedded: the in-process arm of the roster (design 6.1 and 6.6)

def _core2_queries():
    """The 22 queries of the served class for core 2.3.10 (the core of the SDK 2.0.0 embedded). Three differences, each found by running the query against the DuckDB answer on the stand-in data:
    `type::record(table, key)` is `type::thing(table, key)` in 2.3.10; a `GROUP BY ... ORDER BY aggregate LIMIT` in one SELECT returns the groups in key order (Q3, Q10: the grouping is a
    subquery and the ORDER BY and LIMIT are the outer SELECT); an `IN` on the leading column of the compound index `partsupp (ps_partkey, ps_suppkey)` returns no row (Q20: the range on the
    second column is added, see `SurrealEmbeddedEngine.LEAD`)."""
    out = {n: q.replace("type::record(", "type::thing(") for n, q in sq.SURREALQL.items()}

    def sub(n, old, new):
        assert out[n].count(old) == 1, (n, old)
        out[n] = out[n].replace(old, new)

    sub(3, "RETURN (SELECT l_orderkey, math::sum(rev) AS revenue, o_orderdate, o_shippriority FROM (SELECT * FROM $j WHERE o_orderdate < '1995-03-15' AND seg = 'BUILDING')\n  GROUP BY l_orderkey, o_orderdate, o_shippriority ORDER BY revenue DESC, o_orderdate LIMIT 10);",
           "RETURN (SELECT * FROM (SELECT l_orderkey, math::sum(rev) AS revenue, o_orderdate, o_shippriority FROM (SELECT * FROM $j WHERE o_orderdate < '1995-03-15' AND seg = 'BUILDING')\n  GROUP BY l_orderkey, o_orderdate, o_shippriority) ORDER BY revenue DESC, o_orderdate LIMIT 10);")
    sub(10, "LET $k = (SELECT c_custkey, math::sum(rev) AS revenue FROM $j GROUP BY c_custkey ORDER BY revenue DESC LIMIT 20);",
        "LET $k = (SELECT * FROM (SELECT c_custkey, math::sum(rev) AS revenue FROM $j GROUP BY c_custkey) ORDER BY revenue DESC LIMIT 20);")
    sub(20, "FROM partsupp WHERE ps_partkey IN $pk)", "FROM partsupp WHERE ps_partkey IN $pk AND ps_suppkey >= 0)")
    return out


CORE2_QUERIES = _core2_queries()


class SurrealEmbeddedEngine(SurrealEngine):
    """SurrealDB embedded (humemai/mmdbbench#328): the vendor's Python SDK `surrealdb` 2.0.0 opens the SurrealKV disk store in the process (`surrealkv://<dir>`), the SDK carries core 2.3.10.
    The same tables, record ids, indexes, bulk statement and 22 SurrealQL queries as the served class, with the one difference of the pinned core: `type::record(table, key)` of the 3.x pages
    takes other arguments in 2.3.10 (a record id from a table and a key is `type::thing(table, key)`, https://surrealdb.com/docs/surrealdb/surrealql/functions/database/type#typething), so
    the query text is the served one with that function name (outcome `rewrite`, as in the served class). The queries run in the process, so the memory budget of the cell is the budget of the
    process (the driver's cgroup) and `--cpus` is not applied by this class.

    durability  class `bounded`: `SURREAL_SYNC_DATA` unset (design 6.6, no sync at commit, loss window not verified, no flag); the check cell at `strict`: `SURREAL_SYNC_DATA=true` (a sync at every
                commit, 1.000 per commit in the audit). The core reads the variable when the datastore opens, so the class sets it before `Surreal(...)` (`surreal_common.apply_durability`) and the
                read-back is the environment of the process, which is all the engine offers (no SurrealQL read-back; design 6.6 says so).
    """
    name = "surrealdb_embedded"
    klass = "in-process"
    OWN_JOB = True
    DESIGN_ROW = "surrealdb_embedded"
    CLASS_SETTINGS = {tl.CLASS_BOUNDED: {"SURREAL_SYNC_DATA": "unset"}, tl.CLASS_STRICT: {"SURREAL_SYNC_DATA": "true"}}
    DIRNAME = "surrealkv"
    run_stats_cgroup = None
    has_txn = False         # the embedded classes keep running a transactional cell statement by statement until the SDK 3.x migration (humemai/mmdbbench#546) has landed; #547
    TXN_CHECK = False

    def begin(self):
        pass

    def commit(self):
        pass

    def _open_store(self, path):
        import surreal_common
        surreal_common.apply_durability(self.durability)
        from surrealdb import Surreal
        self.cx = self.db = Surreal("surrealkv://" + path)
        self.cx.use(NS, DBNAME)

    def load(self, data_dir, store):
        import shutil
        os.makedirs(store, exist_ok=True)
        path = os.path.join(store, self.DIRNAME)
        shutil.rmtree(path, ignore_errors=True)
        t0 = time.time()
        counts = {}
        self._open_store(path)
        self.retries = 0
        version = self.version()
        for t in tpch.LOAD_ORDER:
            names = [c for c, _ in tpch.TABLES[t]]
            batch, n = [], 0
            for row in tpch.read_table(os.path.join(data_dir, f"{t}.tbl"), t, as_decimal=False):
                d = dict(zip(names, row))
                d["id"] = record_key(t, d)
                batch.append(d)
                n += 1
                if len(batch) >= BATCH:
                    self._retry(f"INSERT INTO {t} $docs RETURN NONE", {"docs": batch})
                    batch = []
            if batch:
                self._retry(f"INSERT INTO {t} $docs RETURN NONE", {"docs": batch})
            counts[t] = n
            got = self._retry(f"SELECT count() AS n FROM {t} GROUP ALL")
            stored = int(got[0]["n"]) if got else 0
            want = sum(1 for _ in open(os.path.join(data_dir, f"{t}.tbl"), "rb"))
            if stored != want:
                raise SystemExit(f"{t}: stored {stored} of {want} rows, the load lost records")
        t_ix = time.time()
        for t, cols, uniq in tpch.INDEXES:
            self._define_index(tpch.index_name(t, cols, uniq), t, cols, uniq)
        index_s = time.time() - t_ix
        self.close()
        size = sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(path) for f in fs)
        return {"build_s": time.time() - t0, "index_s": index_s, "rows": counts, "store_bytes": size, "indexes": self.index_plan(), "server_version": version,
                "load_conflict_retries": self.retries,
                "ingest_path": f"`INSERT INTO t $docs RETURN NONE`, {BATCH} records per statement through the in-process SDK on the SurrealKV store, record id = primary key; indexes after the load "
                               f"(`DEFINE INDEX ... CONCURRENTLY`, polled until `ready`); `SURREAL_SYNC_DATA` {self.CLASS_SETTINGS[self.durability]['SURREAL_SYNC_DATA']} (class `{self.durability}`)"}

    def open(self, store, run_dir, writable):
        import shutil
        os.makedirs(run_dir, exist_ok=True)
        dst = os.path.join(run_dir, self.DIRNAME)
        shutil.rmtree(dst, ignore_errors=True)
        shutil.copytree(os.path.join(store, self.DIRNAME), dst)      # every run works on a copy of the loaded store (a SurrealKV store is locked by the process that opens it)
        self._open_store(dst)

    def probe_open(self, run_dir):
        import shutil
        os.makedirs(run_dir, exist_ok=True)
        path = os.path.join(run_dir, "probe_" + self.DIRNAME)
        shutil.rmtree(path, ignore_errors=True)
        self._open_store(path)

    def probe_commit(self, i):
        self.cx.query("CREATE probe SET v = 'x'")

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
        return {"SURREAL_SYNC_DATA": os.environ.get("SURREAL_SYNC_DATA", "unset")}

    def run_query(self, n, stmts):
        nat.check_params(n, stmts, mq.QUERIES[n][4])
        _, _, cols, scalar, _ = mq.QUERIES[n]
        res = self.cx.query(CORE2_QUERIES[n])
        return nat.to_rows(res or [], cols, scalar)

    # the leading column of a compound index: an equality on it alone returns no row in core 2.3.10 (measured: `WHERE l_orderkey = 1` on `lineitem` answers [], the plan names the
    # index `ux_lineitem_orderkey_linenumber` with the operator `=` on the one value, while `WHERE l_orderkey = 1 AND l_linenumber >= 0` answers the six rows through the index prefix).
    # The statements of the class add the range on the second column (every value of it is positive), which is the documented prefix-plus-range form and reaches the same rows.
    LEAD = {("partsupp", "ps_partkey"): "ps_suppkey >= 0", ("lineitem", "l_orderkey"): "l_linenumber >= 0"}

    def _lead(self, table, col):
        extra = self.LEAD.get((table, col))
        return f" AND {extra}" if extra else ""

    def op_get(self, table, keycol, key, col):
        names = [c for c, _ in tpch.TABLES[table]]
        rows = self.cx.query(f"SELECT * FROM {table} WHERE {keycol} = $k{self._lead(table, keycol)}", {"k": key})
        return [(r[col],) if col else tuple(r[c] for c in names) for r in rows]

    def op_inc(self, table, col, delta, keycol, key):
        self.cx.query(f"UPDATE {table} SET {col} = {col} + $d WHERE {keycol} = $k{self._lead(table, keycol)} RETURN NONE", {"d": delta, "k": key})

    def op_delete(self, table, keycol, key):
        self.cx.query(f"DELETE {table} WHERE {keycol} = $k{self._lead(table, keycol)} RETURN NONE", {"k": key})

    def op_count_in(self, table, col, keys):
        r = self.cx.query(f"SELECT count() AS n FROM {table} WHERE {col} IN $keys{self._lead(table, col)} GROUP ALL", {"keys": keys})
        return int(r[0]["n"]) if r else 0
