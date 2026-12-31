"""ArcadeDB server in the document lane (humemai/mmdbbench#788): the engine class `DocArcadeServer` (backend `arcadedb_server`, and `arcadedb_server_native` on the native image).

It is the embedded class `DocArcade` with one difference, the client path: the cells (`d01` to `d13`, the document type `Work`, its three indexes, the statements and their parameters) are
the embedded class's own code, and `self.db` is `HttpDb`, a thin object with the embedded package's `query`, `command`, `begin`, `commit` and `rollback` that sends each call over HTTP
(`POST /api/v1/command/<db>`, a transaction as `begin`, `commit` and `rollback` with the session id header) to the server of the shared class (`arcadedb_server.ArcadeServerEngine`:
the container of the pinned image, one container per run on a copy of the loaded volume, `txWalFlush` in `JAVA_OPTS`, or a `-D` argument of the native executable, read back from `schema:database`).
The load is `BEGIN; INSERT INTO Work CONTENT :rows; COMMIT;` over HTTP, 1,000 documents bound as data per request (one transaction; the answer is one row, not the documents), the three indexes after the load.
"""

import json
import os
import time
import uuid

import arcadedb_build as ab
import document_data as data
import document_engines as de
import table_engines as tl
import arcadedb_server as tas  # after `table_engines`, which puts experiments/ on the path
import memory_peak  # noqa: E402

BATCH = 1000


class _Rows(list):
    def to_list(self):
        return list(self)

    def first(self):
        return self[0] if self else None


INSERT_ROWS = "BEGIN;\nINSERT INTO Work CONTENT :rows;\nCOMMIT;"  # a script answers with its commit; the bare command returns every document


class HttpDb:
    """The calls of the embedded package that `DocArcade` and the lane's read-back use, over the server's HTTP API. A row is the record's properties (the `@rid`, `@type` and `@cat` keys of the
    HTTP answer are not properties of the document, and the embedded package does not return them)."""

    def __init__(self, server):
        self.s = server

    @staticmethod
    def _clean(rows):
        return _Rows({k: v for k, v in r.items() if not k.startswith("@")} for r in rows)

    def _call(self, language, sql, params):
        if len(params) == 1 and isinstance(params[0], dict):
            return self._clean(
                self.s.run(sql, params[0], language=language)
            )  # one dict is the named parameters (`CONTENT :d`), sent as the HTTP API's `params` object
        if len(params) == 1 and isinstance(params[0], (list, tuple)):
            params = tuple(
                params[0]
            )  # the embedded package reads one list argument as the list of positional parameters (`present_ids` passes `[part]`)
        if params:
            sql, named = tas.positional_to_named(sql, params)
        else:
            named = None
        return self._clean(self.s.run(sql, named, language=language))

    def query(self, language, sql, *params):
        return self._call(language, sql, params)

    def command(self, language, sql, *params):
        return self._call(language, sql, params)

    def begin(self, isolation=None):
        self.s.begin(isolation)

    def commit(self):
        self.s.commit()

    def rollback(self):
        self.s.rollback()

    def close(self):
        pass


class DocArcadeServer(tas.ArcadeServerEngine, de.DocArcade):
    name = "arcadedb_server"
    klass = "served"
    OWN_JOB = False
    EXTRA_DEPS = []
    JAVA = ""
    ARCADEDB_BUILD = "jvm"
    FORM = "server"

    def index_plan(self):
        return de.DocArcade.index_plan(self)

    def run(self, sql, params=None, language="sql"):
        """A read goes to the endpoint for statements that only read, which opens no transaction of its own (inside `begin` it reads in that session); a write as the shared class sends it."""
        if language != "sql" or not sql.lstrip().upper().startswith(("SELECT", "MATCH")):
            return super().run(sql, params, language)
        out = self._http(
            f"/api/v1/query/{self.DB}",
            {"language": language, "command": sql, "params": params or {}},
            session=True,
        )
        if out.get("truncated"):
            raise tas.HttpError(
                f"the server cut the answer at {out.get('limit')} rows (`truncated`); the statement needs a LIMIT"
            )
        return out.get("result", [])

    def _cmd(self, sql, *p):
        """One request for one auto-committed statement, as every other server of the lane and the shared class's `exec` (an HTTP command outside `begin` and `commit` is its own
        transaction); the embedded class's `begin`, `command`, `commit` would be three requests (humemai/mmdbbench#880)."""
        return self.db.command("sql", sql, *p).to_list()

    def _begin(self, isolation):
        self.db.begin(isolation)  # an HTTP transaction is the session of the begin endpoint, not a `BEGIN` statement

    def d03(self, docs):
        """The batch as one request with the documents bound as data, `INSERT INTO Work CONTENT :rows` in one transaction, the form of this class's own load. The client encodes the
        documents here, inside the clock, as the clients of the other engines encode inside their call."""
        self.db.command("sqlscript", INSERT_ROWS, {"rows": docs})

    def open(self, store, run_dir, writable):
        tas.ArcadeServerEngine.open(self, store, run_dir, writable)
        self.db = HttpDb(self)

    def client_mode(self, writes):
        return "processes"  # over HTTP, unlike the embedded class this one extends

    def client_connect(self, writes):
        tas.ArcadeServerEngine.client_connect(self, writes)
        self.db = HttpDb(self)

    def load(self, data_dir, store):
        os.makedirs(store, exist_ok=True)
        vol = f"tl_adb_golden_{uuid.uuid4().hex[:8]}"
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, vol)
        t0, ok = time.time(), False
        memory_peak.stage("data")
        try:
            self._start(vol)
            n = self.load_documents(d for _, d, _ in data.iter_docs(self.load_files(data_dir)))
            memory_peak.stage("check")
            version = str(self._http("/api/v1/server?mode=basic", None, "GET").get("version", ""))
            self._stop_container()
            ok = True
        finally:  # a failed load must not leave its container or its volume behind
            if not ok:
                tl.remove_container(self.cname or "none", check=False)
                tl._sh("docker", "volume", "rm", "-f", vol, check=False)
        with open(os.path.join(store, "store.json"), "w") as fh:
            json.dump({"volume": vol, "image": self.IMAGE}, fh)
        flush_class = self.CLASS_SETTINGS[self.durability]["txWalFlush"]
        return {
            "build_s": time.time() - t0,
            "rows": {"works": n},
            "volume": vol,
            "indexes": self.index_plan(),
            "server_version": version,
            "ingest_path": f"`{' '.join(INSERT_ROWS.split())}` over HTTP, {BATCH} documents bound as data per request, one transaction each, indexes after the load; `arcadedb.txWalFlush={flush_class}` (class `{self.durability}`) at process start",
        }

    def load_documents(self, works):
        """The database, the type, the works and the indexes on a started server. Return the number of works."""
        self.server_command(f"create database {self.DB}")
        self.run("CREATE DOCUMENT TYPE Work")
        for prop, kind in (
            ("id", "STRING"),
            ("type", "STRING"),
            ("publication_year", "LONG"),
            ("cited_by_count", "LONG"),
            ("publication_date", "STRING"),
        ):
            self.run(f"CREATE PROPERTY Work.{prop} {kind}")
        n, batch = 0, []

        def flush(docs):
            self.run(INSERT_ROWS, {"rows": docs}, language="sqlscript")

        for d in works:
            batch.append(d)
            n += 1
            if len(batch) >= BATCH:
                flush(batch)
                batch = []
        if batch:
            flush(batch)
        stored = int(memory_peak.aside("check", lambda: self.run("SELECT count(*) AS n FROM Work"))[0]["n"])
        if stored != n:
            raise SystemExit(f"stored {stored} of {n} works, the load lost records")
        memory_peak.stage("index")
        self.create_indexes(self.run)
        return n


de.ENGINES["arcadedb_server"] = DocArcadeServer
de.ENGINES["arcadedb_server_native"] = ab.variant(DocArcadeServer, "arcadedb_server_native", "native")
de.ENGINES["arcadedb_embedded_native"] = ab.variant(de.DocArcade, "arcadedb_embedded_native", "native")
