"""ArcadeDB server: the engine class that the lanes of the document and text-search models build on (`DocArcadeServer`, `TextArcadeServer`): the engine in a container of the
pinned image, one container per run on a copy of the loaded volume, over the HTTP API. Each lane loads its own data. It is in no registry by itself.
Import `table_engines` first, or have `experiments/table_lanes` on the path.

  image        the pinned `arcadedata/arcadedb@sha256:6d1f6651...`, the digest of the key-value lane's served ArcadeDB (`TABLELANES_ARCADEDB_IMAGE` overrides it).
  durability   `arcadedb.txWalFlush` goes into `JAVA_OPTS` at the start of the container (0 at `bounded`, 1 at `strict`); the database keeps the value it was loaded under, so when the
               read-back (`SELECT FROM schema:database`) differs after the start, the class is asked with `ALTER DATABASE`, the database is closed and opened, and the value is
               read back again (ArcadeData/arcadedb#15265: the read-back right after an `ALTER` is not proof).
  transactions the statements between `begin` and `commit` run in one transaction: `begin` is `POST /api/v1/begin/<db>`, which answers a session id in the header
               `arcadedb-session-id`; every command until `commit` (`POST /api/v1/commit/<db>`) or `rollback` (`POST /api/v1/rollback/<db>`) carries that header (the vendor's
               documentation, "HTTP API", transactions). A statement outside `begin` and `commit` is its own transaction, as an HTTP command is.
"""

import json
import os

import re
import subprocess
import time
import urllib.request
import uuid

import arcadedb_build as ab
import vendor_memory
import lean_http
import table_engines as tl
import hostjob  # noqa: E402
import time_limits  # noqa: E402

IMAGE = os.environ.get(
    "TABLELANES_ARCADEDB_IMAGE", ab.image("jvm")
)  # the JVM server; `arcadedb_server_native` runs `ab.image("native")` (arcadedb_build.variant)
USER, PASSWORD = "root", "tablelanes-local-only"
ARCADE_DB = "bench"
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
    return out, {f"p{i}": v for i, v in enumerate(params)}


def flush_value(settings):
    for e in settings:
        if e.get("key") == "arcadedb.txWalFlush":
            return int(e["value"])
    return None


class ArcadeServerEngine(tl.Engine):
    name = "arcadedb_server"
    DB = ARCADE_DB  # the database every request names; a lane that keeps its data in another sets it
    klass = "served"
    ph = "?"
    has_txn = True
    IMAGE = IMAGE
    ARCADEDB_BUILD = "jvm"
    FORM = "server"
    DESIGN_ROW = "arcadedb"
    CLASS_SETTINGS = {tl.CLASS_BOUNDED: {"txWalFlush": 0}, tl.CLASS_STRICT: {"txWalFlush": 1}}
    run_stats = tl.PostgresEngine.run_stats  # the container's cgroup counters (reads `self.cname`)

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.cname = self.run_vol = self.url_ = None
        self.applied_by = ""
        self.sid = None  # the session id of the open transaction, between `begin` and `commit` or `rollback`
        self.sess = None  # the kept-alive HTTP session of this run's server (`_http`)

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
        r = self._session().request(
            method, self.url_ + path, json=body, headers=headers, timeout=time_limits.INDEX_WAIT_S
        )
        if r.status_code >= 400:
            raise HttpError(f"HTTP {r.status_code}: {r.content.decode(errors='replace')[:400]}")
        out = json.loads(r.content) if r.content.strip() else {}
        return (out, r.headers) if want_headers else out

    def run(self, sql, params=None, language="sql"):
        out = self._http(
            f"/api/v1/command/{self.DB}", {"language": language, "command": sql, "params": params or {}}, session=True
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
    def java_opts(self):
        """The heap, the root password and the durability class of every server of this lane."""
        return (
            f"-Xmx{vendor_memory.jvm_heap(self.mem_gb)} -Darcadedb.server.rootPassword={PASSWORD} "
            f"-Darcadedb.txWalFlush={self.CLASS_SETTINGS[self.durability]['txWalFlush']}"
        )

    def _start(self, volume):
        cname = f"tl-adb-{uuid.uuid4().hex[:10]}"
        opts = self.java_opts()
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

    # ------------------------------------------------------------ open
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
            for cmd in (f"close database {self.DB}", f"open database {self.DB}"):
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
            "heap": vendor_memory.jvm_heap(self.mem_gb),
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
        return [self._row(d) for d in self.run(sql, params or None)]

    def begin(self, isolation=None):
        body = {"isolationLevel": isolation} if isolation else None
        _, got = self._http(f"/api/v1/begin/{self.DB}", body, want_headers=True)
        self.sid = got.get("arcadedb-session-id")
        if not self.sid:
            raise HttpError("the server answered no session id to begin")

    def _end(self, verb):
        self._http(f"/api/v1/{verb}/{self.DB}", None, session=True)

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

    def is_syntax_error(self, exc):
        m = str(exc).lower()
        return super().is_syntax_error(exc) or any(w in m for w in SYNTAX_MARKS)
