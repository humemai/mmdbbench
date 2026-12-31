"""ArcadeDB server in the text-search lane: the engine class `TextArcadeServer` (backend `arcadedb_server`, the served arm of ArcadeDB; the in-process arm is `arcadedb_embedded`).
Registered by `text_search_engines.py`, which imports this file at its end. humemai/mmdbbench#332.

What runs
  the pinned image of the shared server class (`arcadedb_server.IMAGE`, `arcadedata/arcadedb:26.12.1` by digest), one container per run on a copy of the loaded volume, `--cpuset-cpus` and
  `--memory` of the cell, SQL over HTTP (`POST /api/v1/command/<db>`, a read `POST /api/v1/query/<db>`, `docs/ ... /http-api`). The statements, the two indexes and the Lucene query strings are the embedded class's own
  (`ArcadeTextSql`): a `FULL_TEXT` index with BM25 (`bm25_k1` 1.2 and `bm25_b` 0.75 set in the index metadata), `SEARCH_INDEX` and `SEARCH_FIELDS`, ranked by `$score`.
  The bulk path is `BEGIN; INSERT INTO docs CONTENT :rows; COMMIT;`, 1,000 documents bound as data per request (one transaction; the answer is one row, not the documents), then `CREATE INDEX ... FULL_TEXT`
  on the loaded type. A committed document is searchable at commit (no refresh step), so `settle` has nothing to do.

Configurations (design 3.7), as the embedded class
  aligned  a rewrite: the client writes the lane's tokens into a second property `tokens`, joined by spaces, and a `WhitespaceAnalyzer` index reads it (no documented analyzer splits on every
           character that is not a letter or a digit).
  vendor   `EnglishAnalyzer` on `title` and `text`.

T04 (phrase) is not copied from the embedded class. On the pinned image the class runs a probe when a store is opened: two scratch documents `a b` and `b a`, a `FULL_TEXT` index with the aligned
  analyzer, and the query form of a phrase (`"a b"`). When the form returns the reversed document too, the form matches the terms in any order, the class raises `cannot express` with what the
  server returned, and the row carries the probe. When it returns only `a b`, the phrase form runs and its answers are checked against the oracle like every other class.

Durability (design 3.0 and 6.6): `arcadedb.txWalFlush` goes into `JAVA_OPTS` at the start of the container (0 at `bounded`, 1 at `strict`); a database keeps the value it was loaded under, so
  when the read-back (`SELECT FROM schema:database`) differs, the class is asked with `ALTER DATABASE`, the database is closed and opened, and the value is read back again.
"""

import json
import os
import time
import uuid

import text_search_engines as te  # noqa: E402
import memory_peak  # noqa: E402
import text_search_data as data  # noqa: E402
import table_engines as tl  # noqa: E402
import arcadedb_server as tas  # noqa: E402

bc = te.bc
TEXT_DB = "text"
BATCH = 1000
LIMIT = 100_000_000  # the HTTP command takes a row limit
SET_PART = 500_000  # rows of a match set asked for in one response: the server refuses one of more than 1,000,000 (`arcadedb.server.httpQueryMaxResultRows`, kept at its default)
PAGE = 20000


INSERT_ROWS = "BEGIN;\nINSERT INTO docs CONTENT :rows;\nCOMMIT;"  # a script answers with its commit; the bare command returns every document


class TextArcadeServer(te.ArcadeTextSql, te.TextMixin, tas.ArcadeServerEngine):
    name = "arcadedb_server"
    klass = "served"
    DB = TEXT_DB
    DESIGN_ROW = "arcadedb"
    DOC_URL = "https://docs.arcadedb.com/arcadedb/how-to/data-modeling/full-text-index"

    def __init__(self, cpus="0-5", mem_gb=6, durability=bc.DEFAULT_CLASS, config="aligned", dataset="nq"):
        super().__init__(cpus, mem_gb, durability)
        self.config, self.dataset, self.golden_vol, self._loaded, self._vec_dim, self._phrase = (
            config,
            dataset,
            None,
            False,
            None,
            None,
        )
        self.store_dir = None

    @classmethod
    def unavailable_reason(cls):
        return tas.ab.images_reason(cls.IMAGE)

    # HTTP -------------------------------------------------------------
    def run(self, sql, params=None, language="sql"):
        body = {"language": language, "command": sql, "params": params or {}}
        if language == "sql":
            body["limit"] = LIMIT
        # a read goes to the endpoint for statements that only read, which opens no transaction
        read = language == "sql" and sql.lstrip().upper().startswith("SELECT")
        out = self._http(f"/api/v1/{'query' if read else 'command'}/{TEXT_DB}", body)
        if out.get("truncated"):
            raise tas.HttpError(f"the server cut the answer at {out.get('limit')} rows (`truncated`)")
        return out.get("result", [])

    def _rows(self, sql, *params):
        if params:
            sql, named = tas.positional_to_named(sql, params)
            return self.run(sql, named)
        return self.run(sql)

    def _cmd(self, sql, *params):
        return self._rows(sql, *params)

    # state ------------------------------------------------------------
    def open(self, store, run_dir, writable):
        if not self.fresh:
            tas.ArcadeServerEngine.open(self, store, run_dir, writable)
            self._phrase = self._probe_phrase()
            return
        os.makedirs(run_dir, exist_ok=True)
        self.store_dir = run_dir
        self.golden_vol = f"tl_adb_golden_{uuid.uuid4().hex[:8]}"
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, self.golden_vol)
        self._start(self.golden_vol)
        self.cx = self
        self.server_command(f"create database {TEXT_DB}")
        self._cmd("CREATE DOCUMENT TYPE docs")
        for c, t in (("id", "STRING"), ("share", "INTEGER"), *[(c, "STRING") for c in self._props()]):
            self._cmd(f"CREATE PROPERTY docs.{c} {t}")

    def close(self):
        if not self.fresh:
            return tas.ArcadeServerEngine.close(self)
        self.cx = None
        self._stop_container()  # a graceful stop: the server closes the database
        if self._loaded:
            with open(os.path.join(self.store_dir, "store.json"), "w") as fh:
                json.dump({"volume": self.golden_vol, "image": self.IMAGE}, fh)
            self._loaded = False
        elif self.golden_vol:
            tl._sh("docker", "volume", "rm", "-f", self.golden_vol, check=False)

    def run_stats(self):
        return {**tas.ArcadeServerEngine.run_stats(self), **te.TextMixin.run_stats(self)}

    def durability_readback(self):
        return {"txWalFlush": self.settings()["txWalFlush"]}

    def version(self):
        return tas.ArcadeServerEngine.version(self)

    # load -------------------------------------------------------------
    def _script(self, rows):
        """`BEGIN; INSERT INTO docs SET ...; ... COMMIT;` with one named parameter per value: the text never goes through the statement's own quoting."""
        stmts, params = ["BEGIN;"], {}
        for j, r in enumerate(rows):
            stmts.append("INSERT INTO docs SET " + ", ".join(f"{c} = :{c}_{j}" for c in r) + ";")
            params.update({f"{c}_{j}": v for c, v in r.items()})
        stmts.append("COMMIT;")
        return "\n".join(stmts), params

    def ingest_rows(self, rows, run_dir):
        t0 = time.perf_counter()
        for i in range(0, len(rows), BATCH):
            self._insert_rows(self.with_tokens(rows[i : i + BATCH]))
        t1 = time.perf_counter()
        memory_peak.stage("index")
        self._create_indexes()
        t2 = time.perf_counter()
        return {
            "path": f"`{' '.join(INSERT_ROWS.split())}` over HTTP, {BATCH} documents bound as data per request, one transaction each, then `CREATE INDEX ... FULL_TEXT` on the loaded type",
            "load_s": t1 - t0,
            "index_build_s": t2 - t1,
            "load_durability": {
                "requested": f"none (bulk path); the engine is configured {self.durability}",
                **self.durability_readback(),
            },
        }

    def finish_store(self):
        self._loaded = True

    def apparent_bytes(self):
        r = tl._sh(
            "docker",
            "run",
            *tl.JOB_LABEL,
            "--rm",
            *tl.memory_flags(tl.HELPER_MEMORY),
            "--user",
            "root",
            "--label",
            tl.RUN_LABEL,
            "--entrypoint",
            "du",
            "-v",
            f"{self.golden_vol}:/d:ro",
            tas.ab.image("jvm"),  # the same files, measured in the JVM image (the native image has a BusyBox `du` only)
            "-sb",
            "/d",
        )
        return int(r.stdout.split()[0])

    def count(self):
        return int(self._rows("SELECT count(*) AS n FROM docs")[0]["n"])

    def digest(self):
        cols = "contents" if self.config == "aligned" else "title, text"
        rows, last = [], None
        while True:
            where = f" WHERE @rid > {last}" if last else ""
            got = self._rows(f"SELECT @rid AS rid, id, share, {cols} FROM docs{where} LIMIT {PAGE}")
            for r in got:
                text = (
                    r["contents"]
                    if self.config == "aligned"
                    else ((r["title"] + "\n" + r["text"]) if r["title"] else r["text"])
                )
                rows.append((r["id"], r["share"], text))
            if len(got) < PAGE:
                break
            last = got[-1]["rid"]
        return data.table_digest(rows)

    def match_all(self, b):
        """The whole match set, untimed (`qualify` only), in parts by `share` (0 to 99, spread evenly over the ids), so that no response is over the server's limit of rows."""
        parts = min(100, self.count_hits(b) // SET_PART + 1)
        if parts == 1:
            return super().match_all(b)
        sql, params = self._where(b)
        ids = []
        for i in range(parts):
            low, high = 100 * i // parts, 100 * (i + 1) // parts
            rows = self._rows(f"SELECT id FROM docs WHERE {sql} AND share >= ? AND share < ?", *params, low, high)
            ids += [r["id"] for r in rows]
        return ids

    # T04 --------------------------------------------------------------
    def _probe_phrase(self):
        """Run the phrase form on two scratch documents on the pinned image: the answer of this server, not a copy of the documented behaviour. A dict with the ids the form returned."""
        return self._run_phrase_probe(self._cmd, self._rows)

    def phrase_guard(self, b):
        if self._phrase is None:
            self._phrase = self._probe_phrase()
        if not self._phrase["in_order_only"]:
            raise NotImplementedError(
                f"tried on the pinned image ({self.IMAGE.split('@')[-1][:19]}): the form {self._phrase['form']} on the documents `a b` and `b a` returned {self._phrase['returned']}, "
                f"so a phrase matches the terms in any order and is no phrase form ({self.DOC_URL})"
            )

    # writes -----------------------------------------------------------
    def _doc(self, d):
        if self.config == "aligned":
            flat = data.flat_text(d["title"], d["text"])
            return {"id": d["id"], "share": d["share"], "contents": flat, "tokens": data.token_text(flat)}
        return {"id": d["id"], "share": d["share"], "title": d["title"], "text": d["text"]}

    def _insert_rows(self, rows):
        """One request with the documents bound as data, one transaction."""
        self.run(INSERT_ROWS, {"rows": rows}, language="sqlscript")

    def insert_batch(self, docs):
        self._insert_rows([self._doc(d) for d in docs])

    def insert_one(self, doc):
        script, params = self._script([self._doc(doc)])
        self.run(
            script, params, language="sqlscript"
        )  # one transaction, one commit, in the engine's class; searchable at commit, T09 polls for it

    def _transaction(self, sql, params):
        """One statement as `insert_one` sends it: `BEGIN; ...; COMMIT;` in one request."""
        sql, named = tas.positional_to_named(sql, params)
        self.run(f"BEGIN;\n{sql};\nCOMMIT;", named, language="sqlscript")

    def update_one(self, doc):
        self._transaction(*self._update(doc))

    def delete_one(self, doc):
        self._transaction(self.DELETE_SQL, (doc["id"],))

    def attach_vectors(self, ids, matrix):
        """The vector side of T08, as the embedded class: an `ARRAY_OF_FLOATS` property `vec` filled by `UPDATE` by id, an `LSM_VECTOR` index (cosine), searched with `vectorNeighbors`."""
        super().attach_vectors(ids, matrix)
        dim = len(matrix[0])
        if self._vec_dim == dim:
            return
        self._cmd("CREATE PROPERTY docs.vec ARRAY_OF_FLOATS")
        for i in range(0, len(ids), 500):
            stmts, params = ["BEGIN;"], {}
            for j in range(i, min(i + 500, len(ids))):
                stmts.append(f"UPDATE docs SET vec = :v{j} WHERE id = :i{j};")
                params[f"v{j}"], params[f"i{j}"] = [float(x) for x in matrix[j]], ids[j]
            stmts.append("COMMIT;")
            self.run("\n".join(stmts), params, language="sqlscript")
        memory_peak.stage("index")
        self._cmd(f'CREATE INDEX ON docs (vec) LSM_VECTOR METADATA {{ "dimensions": {dim}, "similarity": "COSINE" }}')
        self._vec_dim = dim

    def vector_top(self, qvec, k):
        rows = self._rows(
            "SELECT id FROM (SELECT expand(vectorNeighbors(?, ?, ?, ?))) ORDER BY distance",
            "docs[vec]",
            [float(x) for x in qvec],
            int(k),
            self.ef_of(k, max(100, 10 * int(k))),
        )
        return [r["id"] for r in rows]


TextArcadeServer.VECTOR_TARGET = (
    0.95  # approximate: a recall of 0.95 at the depth of T08 (`te.TextMixin.calibrate_vectors`)
)
te.ENGINES["arcadedb_server"] = TextArcadeServer
te.ENGINES["arcadedb_server_native"] = tas.ab.variant(TextArcadeServer, "arcadedb_server_native", "native")
te.ENGINES["arcadedb_embedded_native"] = tas.ab.variant(te.TextArcadeDB, "arcadedb_embedded_native", "native")
