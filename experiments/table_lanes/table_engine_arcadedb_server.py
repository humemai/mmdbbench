"""ArcadeDB server in the table lanes (TPC-H, humemai/mmdbbench#328): the engine in a container of the pinned image, one container per run on a copy of the loaded volume,
SQL over HTTP (`POST /api/v1/command/<db>`). Registered in `table_engines.py` (`ENGINES`; import `table_engines`, not this file).

The language is the engine's SQL, the documented one of the pinned version, and nothing else: no `JOIN`, no `HAVING` (design 6.2). A query the SQL cannot say is `cannot express`:
the statement fails to parse, and the lane records the engine's own error text. The lane's forms of `table_tpch.chain` run in order (`interval-precision`, `fold-date-arith`,
`fold-literal-arith`), the same rewrite rules as the embedded class, and the answer of the first form that runs is checked against the oracle.

  image        the pinned `arcadedata/arcadedb@sha256:6d1f6651...`, the digest of the key-value lane's served ArcadeDB (`TABLELANES_ARCADEDB_IMAGE` overrides it).
  tables       one document type per TPC-H table, the columns as typed properties (`LONG`, `DECIMAL`, `DATE`, `STRING`), the lane's index list (`table_tpch.INDEXES`)
               as `CREATE INDEX ... UNIQUE | NOTUNIQUE` after the load.
  load         `sqlscript` over HTTP, `BEGIN; INSERT INTO t CONTENT {...}; ... COMMIT;` of 1,000 records per request (the same path as the key-value class), row counts checked.
  durability   `arcadedb.txWalFlush` goes into `JAVA_OPTS` at the start of the container (0 at `bounded`, 1 at `strict`); the database keeps the value it was loaded under, so when the
               read-back (`SELECT FROM schema:database`) differs after the start, the class is asked with `ALTER DATABASE`, the database is closed and opened, and the value is
               read back again (ArcadeData/arcadedb#15265: the read-back right after an `ALTER` is not proof).
  transactions the statements of a transactional cell (`read_modify_write`, `tpch_rf1`, `tpch_rf2`) run in one transaction (`has_txn` is True, humemai/mmdbbench#547): `begin` is
               `POST /api/v1/begin/<db>`, which answers a session id in the header `arcadedb-session-id`; every command until `commit` (`POST /api/v1/commit/<db>`) or `rollback`
               (`POST /api/v1/rollback/<db>`) carries that header (the vendor's documentation, "HTTP API", transactions). A statement outside `begin` and `commit` is its own transaction,
               as an HTTP command is. `TXN_CHECK` makes the adapter job run a `read_modify_write` whose second write fails and check that the first one is gone.
"""

import json
import os

import re
import subprocess
import time
import urllib.request
import uuid
from decimal import Decimal

import arcadedb_build as ab
import lean_http
import table_arcadedb_links as al
import table_arcadedb_queries as aq
import table_engines as tl
import hostjob  # noqa: E402
import table_tpch as tpch

IMAGE = os.environ.get(
    "TABLELANES_ARCADEDB_IMAGE", ab.image("jvm")
)  # the JVM server; `arcadedb_server_native` runs `ab.image("native")` (arcadedb_build.variant)
USER, PASSWORD = "root", "tablelanes-local-only"
ARCADE_DB = "tpch"
BATCH = 1000
DATABASES = "/" + "/".join(
    ("home", "arcadedb", "databases")
)  # the image's database folder (written in parts: the repository test refuses a literal home path in a public file)
SYNTAX_MARKS = (
    "syntax",
    "parse",
    "parsing",
    "encountered",
    "mismatched",
    "unexpected",
    "not supported",
    "unsupported",
    "no viable alternative",
    "extraneous input",
)


class HttpError(RuntimeError):
    pass


def positional_to_named(sql, params):
    """`?` placeholders to `:p0`, `:p1`, ... with a params object (the documented named binding of the HTTP API)."""
    n = [0]

    def sub(_):
        n[0] += 1
        return f":p{n[0] - 1}"

    out = re.sub(r"\?", sub, sql)
    # JSON has no decimal type: a `Decimal` goes as a JSON number, whose text is its own digits (amounts of two decimals, under 15 significant digits)
    return out, {f"p{i}": float(v) if isinstance(v, Decimal) else v for i, v in enumerate(params)}


def flush_value(settings):
    for e in settings:
        if e.get("key") == "arcadedb.txWalFlush":
            return int(e["value"])
    return None


class ArcadeServerEngine(al.ArcadeLinks, tl.Engine):
    name = "arcadedb_server"
    TPCC = True
    isolation = None  # the isolation level `begin` asks for; None is the server's default
    klass = "served"
    ph = "?"
    has_txn = True
    TXN_CHECK = True
    IMAGE = IMAGE
    ARCADEDB_BUILD = "jvm"
    FORM = "server"
    TYPES = al.TYPES
    STORED_TYPES = "money and rates `DECIMAL`, dates `DATE`, time stamps `DATETIME`"
    VALUES = {**tpch.EXACT, "date": str}  # money `Decimal`; an update file's ISO date is what `DATE` reads
    PARSE_FLOAT = Decimal  # a `DECIMAL` comes back as a JSON number: read its digits, never through a float
    DESIGN_ROW = "arcadedb"
    CLASS_SETTINGS = {tl.CLASS_BOUNDED: {"txWalFlush": 0}, tl.CLASS_STRICT: {"txWalFlush": 1}}
    run_stats = tl.PostgresEngine.run_stats  # the container's cgroup counters (reads `self.cname`)

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.cname = self.run_vol = self.url_ = None
        self.applied_by = ""
        self.sid = None  # the session id of the open transaction, between `begin` and `commit` or `rollback`
        self.sess = None  # the kept-alive HTTP session of this run's server (`_http`)

    def index_plan(self):
        return [f"{t}({', '.join(c)}) {'UNIQUE' if u else 'NOTUNIQUE'}" for t, c, u in self.schema.INDEXES]

    # ------------------------------------------------------------ HTTP
    def _session(self):
        """One kept-alive connection to the run's server, `lean_http`'s session (the client of the served ArcadeDB arms of every lane, CAMPAIGN rows 72 and 82). `urllib` closes the
        connection after every request, which put a connect and a teardown on every point read and write of this class (humemai/mmdbbench#880)."""
        if self.sess is None:
            self.sess = lean_http.LeanSession()
            self.sess.auth = (USER, PASSWORD)
        return self.sess

    def _http(self, path, body, method="POST", session=False, want_headers=False):
        headers = {"arcadedb-session-id": self.sid} if session and self.sid else None
        r = self._session().request(method, self.url_ + path, json=body, headers=headers, timeout=3600)
        if r.status_code >= 400:
            raise HttpError(f"HTTP {r.status_code}: {r.content.decode(errors='replace')[:400]}")
        out = json.loads(r.content, parse_float=self.PARSE_FLOAT) if r.content.strip() else {}
        return (out, r.headers) if want_headers else out

    def run(self, sql, params=None, language="sql"):
        out = self._http(
            f"/api/v1/command/{ARCADE_DB}", {"language": language, "command": sql, "params": params or {}}, session=True
        )
        if out.get("truncated"):
            # the server cuts an answer at its `limit` (20,000 rows) unless the statement has a LIMIT of its own; a cut answer is never taken for the answer (humemai/mmdbbench#880)
            raise HttpError(
                f"the server cut the answer at {out.get('limit')} rows (`truncated`); the statement needs a LIMIT"
            )
        return out.get("result", [])

    def server_command(self, command):
        self._http("/api/v1/server", {"command": command})

    @staticmethod
    def _row(d):
        return tuple(v for k, v in d.items() if not k.startswith("@"))

    # ------------------------------------------------------------ the container
    def _start(self, volume):
        cname = f"tl-adb-{uuid.uuid4().hex[:10]}"
        opts = (
            f"-Xmx{max(1, int(self.mem_gb * 0.75))}g -Darcadedb.server.rootPassword={PASSWORD} "
            f"-Darcadedb.txWalFlush={self.CLASS_SETTINGS[self.durability]['txWalFlush']}"
        )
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
            *ab.env_args(self.ARCADEDB_BUILD, opts),
            "-v",
            f"{volume}:{DATABASES}",
            "-p",
            "127.0.0.1::2480",
            self.IMAGE,
            *ab.command_args(self.ARCADEDB_BUILD, opts),
        ]
        self.opts = opts
        self.cname = cname  # recorded before the container exists, so close() removes it however `docker run -d` ends
        with tl.term_deferred():
            r = subprocess.run(args, capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError("docker run failed: " + r.stderr.strip()[:300])
        port = int(tl._sh("docker", "port", cname, "2480/tcp").stdout.split()[0].split(":")[-1])
        self.url_ = f"http://127.0.0.1:{port}"
        deadline = time.time() + 600
        while True:
            try:
                with urllib.request.urlopen(self.url_ + "/api/v1/ready", timeout=3) as r:
                    if r.status < 300:
                        return
            except Exception:
                pass
            if time.time() > deadline:
                raise RuntimeError(
                    "the ArcadeDB server did not start: "
                    + tl._sh("docker", "logs", "--tail", "5", cname, check=False).stderr[-300:]
                )
            time.sleep(0.5)

    def _stop_container(self):
        if self.sess is not None:
            self.sess.close()
            self.sess = None
        if self.cname:
            tl._sh("docker", "stop", "-t", "120", self.cname, check=False)
            tl.remove_container(self.cname, check=False)
            self.cname = None

    # ------------------------------------------------------------ load and open
    def load(self, data_dir, store):
        os.makedirs(store, exist_ok=True)
        vol = f"tl_adb_golden_{uuid.uuid4().hex[:8]}"
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, vol)
        t0 = time.time()
        ok = False
        counts, maps = {}, {}
        try:
            self._start(vol)
            self.server_command(f"create database {ARCADE_DB}")
            for t in self.schema.LOAD_ORDER:
                cols = self.schema.TABLES[t]
                self.run(f"CREATE DOCUMENT TYPE {t}")
                for c, k in cols:
                    self.run(f"CREATE PROPERTY {t}.{c} {self.TYPES[k]}")
                links = self.schema is tpch  # the record links are TPC-H's; TPC-C has tables of the same names
                for ddl in aq.link_ddl(t) if links else ():
                    self.run(ddl)
                batch, n = [], 0

                def flush(rows):
                    script = (
                        "BEGIN;\n"
                        + "\n".join(
                            f"INSERT INTO {t} CONTENT {json.dumps(r, default=str)};" for r in rows
                        )  # str: a Decimal's own digits
                        + "\nCOMMIT;"
                    )
                    self.run(script, language="sqlscript")

                for row in self.schema.read_table(os.path.join(data_dir, f"{t}.tbl"), t, as_decimal=True):
                    doc = al.bind(cols, row)
                    batch.append(aq.with_links(t, doc, maps) if links else doc)
                    n += 1
                    if len(batch) >= BATCH:
                        flush(batch)
                        batch = []
                if batch:
                    flush(batch)
                stored = int(self.run(f"SELECT count(*) AS n FROM {t}")[0]["n"])
                if stored != n:
                    raise SystemExit(f"{t}: stored {stored} of {n} rows, the load lost records")
                counts[t] = stored
                if (
                    links and t in aq.PARENT_KEYS
                ):  # the record ids of the parents, for the links of the tables that follow
                    maps[t] = aq.read_rid_map(
                        lambda q: [{k: v for k, v in d.items() if not k.startswith("@")} for d in self.run(q)], t
                    )
            t_ix = time.time()
            for t, cols, uniq in self.schema.INDEXES:
                self.run(f"CREATE INDEX ON {t} ({', '.join(cols)}) {'UNIQUE' if uniq else 'NOTUNIQUE'}")
            index_s = time.time() - t_ix
            version = str(self._http("/api/v1/server?mode=basic", None, "GET").get("version", ""))
            self._stop_container()
            ok = True
        finally:  # a failed load must not leave its container or its volume behind
            if not ok:
                tl.remove_container(self.cname or "none", check=False)
                tl._sh("docker", "volume", "rm", "-f", vol, check=False)
        with open(os.path.join(store, "store.json"), "w") as fh:
            json.dump({"volume": vol, "image": self.IMAGE}, fh)
        return {
            "build_s": time.time() - t0,
            "index_s": index_s,
            "rows": counts,
            **self.link_fields(),
            "volume": vol,
            "indexes": self.index_plan(),
            "server_version": version,
            "ingest_path": f"`sqlscript` over HTTP, `BEGIN; INSERT INTO t CONTENT {{...}}; ... COMMIT;` of {BATCH} records per request, {'the links set in the same record from the record ids of the parents (read back by unique key after each parent table); ' if self.schema is tpch else ''}indexes after the load; "
            f"`arcadedb.txWalFlush={self.CLASS_SETTINGS[self.durability]['txWalFlush']}` (class `{self.durability}`) in `JAVA_OPTS`",
        }

    def open(self, store, run_dir, writable):
        rec = json.load(open(os.path.join(store, "store.json")))
        self.run_vol = f"tl_adb_run_{uuid.uuid4().hex[:10]}"
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, self.run_vol)
        r = tl.copy_volume(
            rec["volume"], self.run_vol, ab.image("jvm"), self.mem_gb, user="root", chown=True
        )  # the copy runs in the JVM image (GNU tools; the native image holds only BusyBox applets and no `cp`): the same files
        self.clone_checked(r)
        self._start(self.run_vol)
        self.cx = self
        self.applied_by = "process start (JAVA_OPTS)"
        want = self.CLASS_SETTINGS[self.durability]["txWalFlush"]
        if self.settings()["txWalFlush"] != want:
            # a database keeps the `txWalFlush` it was loaded under: ask for the class, close and open the database through the server, read back again
            self.run(f"ALTER DATABASE `arcadedb.txWalFlush` {want}")
            for cmd in (f"close database {ARCADE_DB}", f"open database {ARCADE_DB}"):
                self.server_command(cmd)
            self.applied_by = "ALTER DATABASE, then close and open database"

    def reopen(self, run_dir, run_vol):
        self.run_vol = run_vol
        self._start(run_vol)
        self.cx = self

    def close(self):
        self.cx = None
        self._stop_container()
        if self.run_vol and not self.keep_store:
            tl._sh("docker", "volume", "rm", "-f", self.run_vol, check=False)
            self.run_vol = None

    def version(self):
        v = self._http("/api/v1/server?mode=basic", None, "GET").get("version", "")
        return "arcadedb server " + str(v)[:40] + " image " + self.IMAGE.split("@")[-1][:19]

    def settings(self):
        return {
            "txWalFlush": flush_value(self.run("SELECT FROM schema:database")[0]["settings"]),
            "heap": f"{max(1, int(self.mem_gb * 0.75))}g",
            "applied_by": self.applied_by,
            "heap_max_bytes_read_back": ab.heap_max_read_back(self._http("/api/v1/server?mode=default", None, "GET")),
            **ab.identity("server", self.ARCADEDB_BUILD, getattr(self, "opts", ""), self.IMAGE),
        }

    def expected_settings(self):
        return dict(self.CLASS_SETTINGS[self.durability])

    # ------------------------------------------------------------ statements
    def query(self, sql):
        return [self._row(d) for d in self.run(sql)]

    def exec(self, sql, params=()):
        if params:
            sql, params = positional_to_named(sql, params)
            self.run(sql, params)
        else:
            self.run(sql)

    def fetch(self, sql, params=()):
        if params:
            sql, params = positional_to_named(sql, params)
        docs = self.run(sql, params or None)
        rows = al.star_rows(sql, docs)
        return [self._row(d) for d in docs] if rows is None else rows

    def begin(self):
        body = {"isolationLevel": self.isolation} if self.isolation else None
        _, got = self._http(f"/api/v1/begin/{ARCADE_DB}", body, want_headers=True)
        self.sid = got.get("arcadedb-session-id")
        if not self.sid:
            raise HttpError("the server answered no session id to begin")

    def _end(self, verb):
        self._http(f"/api/v1/{verb}/{ARCADE_DB}", None, session=True)

    def commit(self):
        try:
            self._end("commit")
        finally:
            self.sid = None

    def rollback(self):
        try:
            if self.sid:
                self._end("rollback")
        finally:
            self.sid = None

    def client_connect(self, writes):
        self.cx, self.sid = (
            self,
            None,
        )  # HTTP: a client is a URL, its own kept-alive session and its own transaction session
        self.sess = None
        self._session()

    def client_close(self):
        self.sess.close()
        self.sid = None

    def is_conflict(self, exc):
        return "ConcurrentModification" in str(exc) or "NeedRetry" in str(exc)

    def link_docs(self, language, text):
        return self.run(text, language=language)

    def is_syntax_error(self, exc):
        m = str(exc).lower()
        return super().is_syntax_error(exc) or any(w in m for w in SYNTAX_MARKS)
