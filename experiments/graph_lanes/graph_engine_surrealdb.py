"""SurrealDB in the graph lanes: embedded (the Python SDK's SurrealKV store, in process) and served (the pinned container, RocksDB, over the WebSocket RPC). One text of SurrealQL per
cell, shared by both arms; the arms differ in the load path's host and in the durability setting only (humemai/mmdbbench#330).

Graph model (the engine's own): `person`, `message` and `tag` are SCHEMALESS tables whose record id is the lane's id (`person:7`) and whose `pid`/`mid`/`tid` holds it as an integer;
`knows` (once per DIRECTION, as the file holds it) and `has_tag` are RELATION tables (`DEFINE TABLE ... TYPE RELATION IN ... OUT ...`), so a hop is the engine's graph arrow
(`$p->knows->person`). The integer `src`/`dst` (`message`/`tag`) are kept on the edge for the whole-graph cells and the indexes. A message holds its `creator` as an attribute
(there is no HAS_CREATOR edge, as in the ArangoDB class). Indexes after the load: `knows(src, dst)`, `message(creator)`, `has_tag(message)`.

Bulk load: `INSERT INTO <table> $rows RETURN NONE` for the vertices and `INSERT RELATION INTO <table> $rows RETURN NONE` for the edges (the vendor's bulk forms of INSERT), 5,000 rows
per statement, then the indexes. The served arm defines them `CONCURRENTLY` and polls `INFO FOR INDEX` until `ready` (the document lanes' documented way), the embedded arm defines
them plainly. A statement that the server rejects as a transient transaction conflict is sent again (document lanes' rule, counted).

Forms of the cells. Every cell is one SurrealQL text. Two cells need a multi-statement script (G02 and G04 name the levels of the traversal with `LET`). The core sorts after `GROUP BY` by the group key, so G08 groups in a subquery and orders outside it, and G06 and G08 have later forms (`sql_field`, `sql_closure`, `sql_split`) for servers that read the first one differently; the arrow on an array answers one array per element, so each level is flattened; the SDK's `query` returns the
first statement's result, so the class reads the last statement from `query_raw`. G03 (shortest path, at most 8 hops, -1 when there is none): both arms first use the engine's own recursive path syntax, `$a.{..8+shortest=$b}->knows->person` (SurrealDB 3.x,
https://surrealdb.com/docs/surrealql/datamodel/idioms); the embedded SDK 3.0.0 carries core 4.0.0, which parses it (the check for core 2.3.10 that switched it off was removed, #883). `bfs` (one traversal per level from the client) stays as the later form
for a server that rejects the first, and the row says `rewrite` when it ran. G02 and G08 follow the arrow form of the vendor's graph pages: G02 builds exactly three levels, G08 walks the edges of the message (`$parent.in->has_tag`) and does not scan the table of tags for each tag (#883).

Durability (design 3.0 and 6.6): the read cells have the class `-`; the load and the settings follow the engine's `bounded` row all the same, set explicitly, and the write cells (#896) run in it, with one check cell at `strict`.
Embedded: the `sync` option of the store path, `sync=1s` (`bounded`) or `sync=every` (`strict`), the same words as the served arm, read back from the path the store was opened with (the core
4.0.0 reads it when the store opens; there is no SurrealQL read-back). Served: the RocksDB path option `sync=1s` (`bounded`) or `sync=every` (`strict`), read back from the startup log
(`Sync mode: ...`, `Background write-ahead-log flushing: enabled (interval=1000ms)`).

Memory and threads. Neither arm has a documented setting for them in the pinned version: the served container is capped at the cell's memory and cpuset, the embedded process runs
inside the cell's cpuset and cgroup. Nothing is set and nothing is tuned.

Analytics option (#272): `graph_options.py` (`surrealdb` row, both arms; vendor page cited).
"""

import os
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
DOC = os.path.join(os.path.dirname(HERE), "document_lanes")
TL = os.path.join(os.path.dirname(HERE), "table_lanes")
for p_ in (HERE, DOC, TL, os.path.dirname(HERE)):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import client_runner  # noqa: E402
import memory_peak  # noqa: E402
import bounded_class as bc  # noqa: E402

import graph_base  # noqa: E402
import graph_data as data  # noqa: E402
import document_engine_surrealdb as _doc_surreal  # noqa: E402
import surreal_common  # noqa: E402
import surreal_server  # noqa: E402
import table_engines as tl  # noqa: E402

NS, DBNAME = (
    "bench",
    "graph",
)  # the embedded arm; the served arm uses the namespace and database of the document lanes' container helper
BATCH = 5000
DEPTH = data.MAX_DEPTH
DOCS = "https://surrealdb.com/docs/surrealql"


def _step(x):
    """One hop from a record or an array of records, each person once. The arrow on an array answers one array per element, so the result is flattened."""
    return f"array::distinct(array::flatten({x}->knows->person))"


def _levels(n):
    """`LET $l1 = ...; ... LET $l<n> = ...;`: the persons n hops away, each level from the one before it (built per cell, so no cell carries a level it does not read: G02 asks for 3, G04 for 4)."""
    out = ["LET $l1 = " + _step("$p") + "; "]
    out += [f"LET $l{k} = " + _step(f"$l{k - 1}") + "; " for k in range(2, n + 1)]
    return "".join(out)


SQL = {
    "G01": "SELECT dst AS f, since FROM $p->knows ORDER BY since DESC, f",
    # distance d is the first level a person is in: level k minus the persons of the levels before it (and the start)
    "G02": (
        _levels(3)
        + "LET $d1 = array::complement($l1, [$p]); LET $d2 = array::complement($l2, array::union($l1, [$p])); "
        "LET $d3 = array::complement($l3, array::union(array::union($l1, $l2), [$p])); "
        "RETURN (SELECT pid, d FROM array::concat((SELECT pid, 1 AS d FROM $d1 WHERE first_name = $name), (SELECT pid, 2 AS d FROM $d2 WHERE first_name = $name), "
        "(SELECT pid, 3 AS d FROM $d3 WHERE first_name = $name)) ORDER BY d, pid LIMIT 20)"
    ),
    "G04": _levels(4)
    + "RETURN array::len(array::complement(array::union(array::union($l1, $l2), array::union($l3, $l4)), [$p]))",
    "G05": (
        "SELECT dst AS f, array::len((SELECT VALUE id FROM message WHERE creator = $parent.dst)) AS c FROM $p->knows ORDER BY c DESC, f LIMIT 10"
    ),
    "G06": (
        "RETURN math::sum(SELECT VALUE array::len((SELECT VALUE pid FROM array::intersect(out->knows->person, in->knows->person) WHERE pid > $parent.dst)) "
        "FROM knows WHERE src < dst)"
    ),
    "G07": (
        "RETURN math::sum(SELECT VALUE array::len(<-knows) * array::len(->knows) - array::len(array::intersect(->knows->person, <-knows<-person)) FROM person)"
    ),
    "G08": (
        "LET $pairs = array::flatten(SELECT VALUE (SELECT $parent.tag AS t1, tag AS t2 FROM $parent.in->has_tag WHERE tag > $parent.tag) FROM has_tag); "
        "RETURN (SELECT t1, t2, c FROM (SELECT t1, t2, count() AS c FROM $pairs GROUP BY t1, t2) ORDER BY c DESC, t1, t2 LIMIT 10)"
    ),
    "G09": (
        "SELECT city, count() AS persons, math::sum(mc) AS msgs FROM (SELECT city, array::len((SELECT VALUE id FROM message WHERE creator = $parent.pid)) AS mc FROM person) "
        "GROUP BY city ORDER BY city"
    ),
}
# Other texts of a cell, tried in order after SQL[q] when it errors or answers wrong (a later one that answers right is a `rewrite`, named in the row).
SQL_ALT = {
    "sql_field": {
        "G06": (
            "RETURN math::sum(SELECT VALUE array::len((SELECT VALUE pid FROM $parent.common WHERE pid > $parent.dst)) "
            "FROM (SELECT dst, array::intersect(out->knows->person, in->knows->person) AS common FROM knows WHERE src < dst))"
        )
    },
    "sql_closure": {
        "G06": (
            "RETURN math::sum(SELECT VALUE array::len(array::filter(array::intersect(out->knows->person.pid, in->knows->person.pid), |$v| $v > $parent.dst)) "
            "FROM knows WHERE src < dst)"
        )
    },
    "sql_split": {
        "G08": (
            "SELECT t1, t2, c FROM (SELECT t1, t2, count() AS c FROM (SELECT t1, t2 FROM (SELECT tag AS t1, (SELECT VALUE tag FROM $parent.in->has_tag WHERE tag > $parent.tag) "
            "AS t2 FROM has_tag) SPLIT t2) GROUP BY t1, t2) ORDER BY c DESC, t1, t2 LIMIT 10"
        )
    },
}
NATIVE_SHORTEST = "RETURN $a.{..%d+shortest=$b}->knows->person" % DEPTH
LEVEL_STEP = "RETURN " + _step("$f")


def _rid(table, key):
    from surrealdb import RecordID

    return RecordID(table, key)


def _key(rid):
    return int(rid.id if hasattr(rid, "id") else rid.record_id)


class SurrealGraphMixin:
    """The queries and the load of both arms. `self.cx` is the SDK connection; the arm supplies `_connect`, `_finish_index` and the durability."""

    FORMS = {
        **{q: ["sql"] for q in SQL},
        "G03": ["native", "bfs"],
        "G06": ["sql", "sql_field", "sql_closure"],
        "G08": ["sql", "sql_split"],
    }
    SCAN_CELLS = set()
    DESIGN_ROW = None
    ANALYTICS_KEY = "surrealdb"
    INDEXES = [
        ("ix_knows", "knows", "src, dst"),
        ("ix_creator", "message", "creator"),
        ("ix_hastag", "has_tag", "message"),
    ]
    DDL = [
        "DEFINE TABLE person SCHEMALESS",
        "DEFINE TABLE message SCHEMALESS",
        "DEFINE TABLE tag SCHEMALESS",
        "DEFINE TABLE knows TYPE RELATION IN person OUT person SCHEMALESS",
        "DEFINE TABLE has_tag TYPE RELATION IN message OUT tag SCHEMALESS",
    ]
    load_conflict_retries = 0

    # -- statements
    def _raw(self, text, vars=None):
        """All statements' results of one query; any statement that is not OK raises with the server's message."""
        res = self.cx.query_raw(text, vars or {})
        items = res["result"] if isinstance(res, dict) else res
        bad = [str(it.get("result")) for it in items if it.get("status") != "OK"]
        if bad:
            # in a transaction the other statements only say "not executed": the message of the one that failed is what says a conflict
            raise RuntimeError(next((m for m in bad if "not executed" not in m.lower()), bad[0])[:400])
        return [it["result"] for it in items]

    def _last(self, text, vars=None):
        return self._raw(text, vars)[-1]

    def is_syntax_error(self, exc):
        t = f"{type(exc).__name__}: {exc}"
        return "Parse error" in t or "Invalid function/constant path" in t or "parse error" in t

    def _retry(self, text, vars=None):
        for attempt in range(1, client_runner.MAX_RETRIES + 2):
            try:
                return self._raw(text, vars)
            except Exception as e:  # noqa: BLE001
                t = str(e).lower()
                if not ("transaction conflict" in t and "try again" in t) or attempt == client_runner.MAX_RETRIES + 1:
                    raise
                self.load_conflict_retries += 1
                time.sleep(0.5 * min(attempt, 7))

    # -- load
    def index_plan(self):
        return [
            "person, message and tag: the record id is the key",
            "knows(src, dst)",
            "message(creator)",
            "has_tag(message)",
            "the graph pointers of the RELATION tables (automatic)",
            "created after the load, inside the clock of the load",
        ]

    def _define_index(self, name, table, fields):
        self._retry(f"DEFINE INDEX {name} ON {table} FIELDS {fields}")

    def _load_data(self, data_dir):
        tables = data.read_tables(data_dir)
        for s in self.DDL:
            self._retry(s)
        rid = _rid
        docs = {
            "person": [{"id": rid("person", i), "pid": i, "first_name": f, "city": c} for i, f, c in tables["person"]],
            "message": [{"id": rid("message", i), "mid": i, "creator": c} for i, c in tables["message"]],
            "tag": [{"id": rid("tag", i), "tid": i} for (i,) in tables["tag"]],
        }
        rels = {
            "knows": [
                {"in": rid("person", a), "out": rid("person", b), "src": a, "dst": b, "since": s}
                for a, b, s in tables["knows"]
            ],
            "has_tag": [
                {"in": rid("message", m), "out": rid("tag", t), "message": m, "tag": t} for m, t in tables["has_tag"]
            ],
        }
        for t, rows in docs.items():
            for i in range(0, len(rows), BATCH):
                self._retry(f"INSERT INTO {t} $rows RETURN NONE", {"rows": rows[i : i + BATCH]})
        for t, rows in rels.items():
            for i in range(0, len(rows), BATCH):
                self._retry(f"INSERT RELATION INTO {t} $rows RETURN NONE", {"rows": rows[i : i + BATCH]})
        memory_peak.stage("index")
        for n, t, f in self.INDEXES:
            self._define_index(n, t, f)
        return memory_peak.aside("check", self.counts)

    def counts(self):
        out = {}
        for t in data.TABLES:
            with surreal_common.verify_timeout(
                self.cx
            ):  # the load's check, not a measured query: not the client's 30 s
                r = self._last(f"SELECT count() AS n FROM {t} GROUP ALL")
            out[t] = int(r[0]["n"]) if r else 0
        return out

    # -- forms
    def sql(self, qid, binding, text=None):
        v = {}
        if qid in ("G01", "G02", "G04", "G05"):
            v["p"] = _rid("person", binding[0])
        if qid == "G02":
            v["name"] = binding[1]
        rows = self._last(text or SQL[qid], v)
        if qid in ("G04", "G06", "G07"):
            return [(int(rows or 0),)]
        return [tuple(int(r[k]) for k in self.COLS[qid]) for r in rows]

    def sql_field(self, qid, binding):
        return self.sql(qid, binding, SQL_ALT["sql_field"][qid])

    def sql_closure(self, qid, binding):
        return self.sql(qid, binding, SQL_ALT["sql_closure"][qid])

    def sql_split(self, qid, binding):
        return self.sql(qid, binding, SQL_ALT["sql_split"][qid])

    def is_conflict(self, exc):
        from table_engine_surrealdb import is_transient_conflict

        return is_transient_conflict(exc) or "can be retried" in str(exc)  # the server's own words for a write conflict

    COLS = {
        "G01": ("f", "since"),
        "G02": ("pid", "d"),
        "G05": ("f", "c"),
        "G08": ("t1", "t2", "c"),
        "G09": ("city", "persons", "msgs"),
    }

    # -- the write cells (#896): SurrealQL statements on the record ids and the RELATION tables; more than one statement runs inside BEGIN .. COMMIT (one transaction)
    def _txn(self, statements, vars):
        self._raw("BEGIN TRANSACTION; " + " ".join(s + ";" for s in statements) + " COMMIT TRANSACTION;", vars)

    def w_add(self, op):
        m = _rid("message", op["m"])
        rels = [{"in": m, "out": _rid("tag", t), "message": op["m"], "tag": t} for t in op["tags"]]
        self._txn(
            [
                "CREATE $m SET mid = $mid, creator = $creator RETURN NONE",
                "INSERT RELATION INTO has_tag $rels RETURN NONE",
            ],
            {"m": m, "mid": op["m"], "creator": op["creator"], "rels": rels},
        )

    def w_upsert(self, op):  # one statement is one transaction
        self._raw(
            "UPSERT $p SET pid = $pid, first_name = $first_name, city = $city RETURN NONE",
            {"p": _rid("person", op["id"]), "pid": op["id"], "first_name": op["first_name"], "city": op["city"]},
        )

    def w_update(self, op):
        self._txn(
            [
                "UPDATE $a SET city = $city RETURN NONE",
                "UPDATE $a->knows SET since = $since WHERE out = $b RETURN NONE",
                "UPDATE $b->knows SET since = $since WHERE out = $a RETURN NONE",
            ],
            {"a": _rid("person", op["a"]), "b": _rid("person", op["b"]), "city": op["city"], "since": op["since"]},
        )

    def w_unfriend(self, op):
        self._txn(
            ["DELETE $a->knows WHERE out = $b", "DELETE $b->knows WHERE out = $a"],
            {"a": _rid("person", op["a"]), "b": _rid("person", op["b"])},
        )

    def w_delete(self, op):  # the relations of a deleted record are removed by the engine
        self._txn(["DELETE message WHERE creator = $pid", "DELETE $p"], {"p": _rid("person", op["p"]), "pid": op["p"]})

    def r_person(self, p):
        return [
            (r["first_name"], r["city"])
            for r in self._last("SELECT first_name, city FROM $p", {"p": _rid("person", p)})
        ]

    def r_edge(self, a, b):
        return self._last(
            "SELECT VALUE since FROM $a->knows WHERE out = $b", {"a": _rid("person", a), "b": _rid("person", b)}
        )

    def r_message(self, m):
        v = {"m": _rid("message", m)}
        creators = self._last("SELECT VALUE creator FROM $m", v)
        return len(creators), creators, self._last("SELECT VALUE tag FROM $m->has_tag", v)

    def native(self, qid, binding):
        a, b = binding
        if a == b:
            return [(0,)]
        path = self._last(NATIVE_SHORTEST, {"a": _rid("person", a), "b": _rid("person", b)})
        n = len(path) if path else -1  # the documented path excludes the start record (`+inclusive` would add it)
        return [(n if 0 <= n <= DEPTH else -1,)]

    def bfs(self, qid, binding):
        a, b = binding
        if a == b:
            return [(0,)]
        seen, front = {a}, [_rid("person", a)]
        for d in range(1, DEPTH + 1):
            nxt = [_key(r) for r in self._last(LEVEL_STEP, {"f": front})]
            new = [k for k in dict.fromkeys(nxt) if k not in seen]
            if b in new:
                return [(d,)]
            if not new:
                break
            seen.update(new)
            front = [_rid("person", k) for k in new]
        return [(-1,)]


class GraphSurrealEmbedded(SurrealGraphMixin, graph_base.GraphBase, tl.Engine):
    name = "surrealdb_embedded"
    klass = "in-process"
    OWN_JOB = True
    DESIGN_ROW = "surrealdb_embedded"
    BULK_PATH = (
        "`INSERT INTO <table> $rows RETURN NONE` and `INSERT RELATION INTO <table> $rows RETURN NONE`, 5,000 rows per statement, through the SDK's SurrealKV store; "
        "indexes defined after the load"
    )
    CLASS_SETTINGS = {bc.BOUNDED: {"sync": "1s"}, bc.STRICT: {"sync": "every"}}
    DIR = "graph_surrealkv"

    # -- several clients (#1065): the store is open in one process, so the clients are its threads on one SDK handle
    def client_mode(self, writes):
        return "threads"

    def client_close(self):
        pass  # the connection is the cell's

    def _url(self, store):
        import surreal_common

        return surreal_common.with_sync("surrealkv://" + os.path.join(store, self.DIR), self.durability)

    def _connect(self, store):
        from surrealdb import Surreal

        import surreal_common

        surreal_common.set_embedded_query_memory(self.mem_gb)
        self._opened_url = self._url(store)  # the class is the `sync` option of the path, fixed when the store opens
        self.cx = Surreal(self._opened_url)
        self.cx.use(NS, DBNAME)

    def load(self, data_dir, store):
        import shutil

        os.makedirs(store, exist_ok=True)
        shutil.rmtree(os.path.join(store, self.DIR), ignore_errors=True)
        self._connect(store)
        t0 = time.time()  # the store is open; the clock runs from the first statement to the last index
        memory_peak.stage("data")
        counts = self._load_data(data_dir)
        build_s = time.time() - t0
        memory_peak.stage("check")
        self.close()
        size = sum(
            os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(os.path.join(store, self.DIR)) for f in fs
        )
        return {
            "build_s": build_s,
            "rows": counts,
            "store_apparent_bytes": size,
            "bulk_path": self.BULK_PATH,
            "indexes": self.index_plan(),
            "load_conflict_retries": self.load_conflict_retries,
        }

    def open(self, store, run_dir, writable):
        os.makedirs(run_dir, exist_ok=True)  # every cell has its own copy of the store, read-only ones too (T6)
        shutil.rmtree(os.path.join(run_dir, self.DIR), ignore_errors=True)
        tl.pagecache.copytree(os.path.join(store, self.DIR), os.path.join(run_dir, self.DIR))
        self._connect(run_dir)

    def close(self):
        try:
            if self.cx:
                self.cx.close()
        except Exception:  # noqa: BLE001
            pass
        self.cx = None

    def version(self):
        import surreal_common

        return surreal_common.engine_stamp(self.cx)

    def settings(self):
        import surreal_common

        return {
            "sync": surreal_common.sync_of(self._opened_url),
            "core": surreal_common.core_version(),
            "read_back_from": "the `sync` option of the store path the store was opened with (the core reads it when the store opens; no SurrealQL read-back)",
        }


class GraphSurrealServer(surreal_server.SurrealServer, SurrealGraphMixin, graph_base.GraphBase, tl.Engine):
    name = "surrealdb_server"
    klass = "served"
    DESIGN_ROW = "surrealdb_served"
    BULK_PATH = (
        "`INSERT INTO <table> $rows RETURN NONE` and `INSERT RELATION INTO <table> $rows RETURN NONE`, 5,000 rows per statement over the WebSocket RPC; "
        "indexes defined after the load (`DEFINE INDEX ... CONCURRENTLY`, polled until `ready`)"
    )
    CLASS_SETTINGS = {
        bc.BOUNDED: {"sync_mode": "background syncing on interval", "wal_flush_interval_ms": 1000},
        bc.STRICT: {"sync_mode": "every transaction commit"},
    }
    SYNC_OPTION = {bc.BOUNDED: "1s", bc.STRICT: "every"}

    def __init__(self, cpus="0-5", mem_gb=6, durability=bc.DEFAULT_CLASS, **kw):
        super().__init__(cpus, mem_gb, durability=durability, **kw)
        self.cname = self.run_vol = None

    IMAGE = _doc_surreal.IMAGE  # the pinned v4.1.5 digest of every served SurrealDB arm; the smoke job pulls it first

    def _ds(self):
        return _doc_surreal

    def _start(self, data):
        self._ds().DocSurreal._start(self, data)

    def _define_index(self, name, table, fields):
        ds = self._ds()
        self._retry(f"DEFINE INDEX {name} ON {table} FIELDS {fields} CONCURRENTLY")
        deadline = time.time() + ds.INDEX_BUILD_WAIT_S
        while True:
            info = self._retry(f"INFO FOR INDEX {name} ON {table}")[-1]
            last = info["building"] if isinstance(info, dict) else info
            st = last["status"] if isinstance(last, dict) else last
            if st == "ready":
                return
            if st == "error" or time.time() > deadline:
                raise RuntimeError(f"index {name} is {st} ({last})")
            time.sleep(ds.INDEX_POLL_S)

    def load(self, data_dir, store):
        ds = self._ds()
        os.makedirs(store, exist_ok=True)
        golden = self.new_golden(store, "gl_sdb_golden")
        try:
            t_start = time.time()
            self._start(golden)
            server_start_s = time.time() - t_start  # the server start is apart from the clock of the load (#883)
            t0 = time.time()
            memory_peak.stage("data")
            counts = self._load_data(data_dir)
            build_s = time.time() - t0
            memory_peak.stage("check")
            self.cx.close()
            self.cx = self.db = None
            self.stop_server()
        except BaseException:
            self.cx = self.db = None
            self.drop_golden(golden)
            raise
        du = surreal_server.apparent_bytes(golden)
        self.save_store(store, golden, ds.IMAGE)
        return {
            "build_s": build_s,
            "container_start_s": server_start_s,
            "rows": counts,
            "store_apparent_bytes": du,
            "bulk_path": self.BULK_PATH,
            "indexes": self.index_plan(),
            "load_conflict_retries": self.load_conflict_retries,
        }

    def open(self, store, run_dir, writable):
        self._ds().DocSurreal.open(self, store, run_dir, writable)

    # -- several clients (#1065): each is a process with its own WebSocket to the server in the test's container
    def client_connect(self, writes):
        self._ds().DocSurreal.client_connect(self, writes)

    def client_close(self):
        self.cx.close()

    def close(self):
        self._ds().DocSurreal.close(self)

    run_stats_cgroup = tl.PostgresEngine.run_stats

    def run_stats(self):
        out = self.run_stats_cgroup()
        import surreal_common

        surreal_common.stamp_reconnects(out, self)
        out.update(self.durability_fields())
        return out

    def version(self):
        return self._ds().DocSurreal.version(self)

    def settings(self):
        return self._ds().DocSurreal.settings(self)


CLASSES = (GraphSurrealEmbedded, GraphSurrealServer)
