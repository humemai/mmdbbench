"""ArcadeDB server in the text-search lane: the engine class `TextArcadeServer` (backend `arcadedb_server`, the served arm of ArcadeDB; the in-process arm is `arcadedb_embedded`).
Registered by `text_search_engines.py`, which imports this file at its end. humemai/mmdbbench#332.

What runs
  the pinned image of the table lanes (`table_engine_arcadedb_server.IMAGE`, `arcadedata/arcadedb:26.11.1` by digest), one container per run on a copy of the loaded volume, `--cpuset-cpus` and
  `--memory` of the cell, SQL over HTTP (`POST /api/v1/command/<db>`, `docs/ ... /http-api`). The statements, the two indexes and the Lucene query strings are the embedded class's own
  (`ArcadeTextSql`): a `FULL_TEXT` index with BM25 (`bm25_k1` 1.2 and `bm25_b` 0.75 set in the index metadata), `SEARCH_INDEX` and `SEARCH_FIELDS`, ranked by `$score`.
  The bulk path is a `sqlscript` of `BEGIN; INSERT INTO docs SET ...; ... COMMIT;` with named parameters, 1,000 documents per request (the table lanes' path), then `CREATE INDEX ... FULL_TEXT`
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
import text_search_data as data  # noqa: E402
import table_engines as tl  # noqa: E402
import table_engine_arcadedb_server as tas  # noqa: E402

bc = te.bc
TEXT_DB = "text"
BATCH = 1000
LIMIT = 100_000_000  # the HTTP command takes a row limit; a match set is returned whole
PAGE = 20000


class TextArcadeServer(te.ArcadeTextSql, te.TextMixin, tas.ArcadeServerEngine):
    name = "arcadedb_server"
    klass = "served"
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
        import shutil
        import subprocess

        if not shutil.which("docker"):
            return "docker is not available"
        r = subprocess.run(["docker", "image", "inspect", cls.IMAGE], capture_output=True, text=True)
        return None if r.returncode == 0 else f"the image {cls.IMAGE} is not present (docker pull it)"

    # HTTP -------------------------------------------------------------
    def run(self, sql, params=None, language="sql"):
        body = {"language": language, "command": sql, "params": params or {}}
        if language == "sql":
            body["limit"] = LIMIT
        return self._http(f"/api/v1/command/{TEXT_DB}", body).get("result", [])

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
            script, params = self._script(rows[i : i + BATCH])
            self.run(script, params, language="sqlscript")
        t1 = time.perf_counter()
        self._create_indexes()
        t2 = time.perf_counter()
        return {
            "path": f"`sqlscript` over HTTP, `BEGIN; INSERT INTO docs SET ...; ... COMMIT;` with named parameters, {BATCH} documents per request, then `CREATE INDEX ... FULL_TEXT` on the loaded type",
            "load_s": t1 - t0,
            "index_build_s": t2 - t1,
            "load_durability": {
                "requested": f"none (bulk path); the engine is configured {self.durability}",
                **self.durability_readback(),
            },
        }

    def finish_store(self):
        self._loaded = True

    def store_bytes(self):
        r = tl._sh(
            "docker",
            "run",
            *tl.JOB_LABEL,
            "--rm",
            "--user",
            "root",
            "--label",
            tl.RUN_LABEL,
            "--entrypoint",
            "du",
            "-v",
            f"{self.golden_vol}:/d:ro",
            self.IMAGE,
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

    # T04 --------------------------------------------------------------
    def _probe_phrase(self):
        """Run the phrase form on two scratch documents on the pinned image: the answer of this server, not a copy of the documented behaviour. A dict with the ids the form returned."""
        self._cmd("CREATE DOCUMENT TYPE phraseprobe")
        self._cmd("CREATE PROPERTY phraseprobe.t STRING")
        self._cmd("CREATE PROPERTY phraseprobe.n STRING")
        self._cmd(
            f'CREATE INDEX ON phraseprobe (t) FULL_TEXT METADATA {{"analyzer": "{self.WS}", "similarity": "BM25", "bm25_k1": 1.2, "bm25_b": 0.75}}'
        )
        self._cmd("INSERT INTO phraseprobe SET n = 'ab', t = 'a b'")
        self._cmd("INSERT INTO phraseprobe SET n = 'ba', t = 'b a'")
        got = sorted(
            r["n"]
            for r in self._rows("SELECT n FROM phraseprobe WHERE SEARCH_INDEX('phraseprobe[t]', ?) = true", '"a b"')
        )
        return {"form": "SEARCH_INDEX(index, '\"a b\"')", "returned": got, "in_order_only": got == ["ab"]}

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
            return {"id": d["id"], "share": d["share"], "contents": flat, "tokens": " ".join(data.tokenize(flat))}
        return {"id": d["id"], "share": d["share"], "title": d["title"], "text": d["text"]}

    def insert_batch(self, docs):
        script, params = self._script([self._doc(d) for d in docs])
        self.run(script, params, language="sqlscript")

    def insert_one(self, doc):
        script, params = self._script([self._doc(doc)])
        self.run(
            script, params, language="sqlscript"
        )  # one transaction, one commit, in the engine's class; searchable at commit, T09 polls for it

    def attach_vectors(self, ids, matrix):
        """The vector side of T08, as the embedded class: an `ARRAY_OF_FLOATS` property `vec` filled by `UPDATE` by id, an `LSM_VECTOR` index (cosine), searched with `vectorNeighbors`."""
        super().attach_vectors(ids, matrix)
        dim = len(matrix[0])
        if self._vec_dim == dim:
            return
        self._cmd("CREATE PROPERTY docs.vec ARRAY_OF_FLOATS")
        self._cmd("CREATE INDEX ON docs (id) NOTUNIQUE")
        for i in range(0, len(ids), 500):
            stmts, params = ["BEGIN;"], {}
            for j in range(i, min(i + 500, len(ids))):
                stmts.append(f"UPDATE docs SET vec = :v{j} WHERE id = :i{j};")
                params[f"v{j}"], params[f"i{j}"] = [float(x) for x in matrix[j]], ids[j]
            stmts.append("COMMIT;")
            self.run("\n".join(stmts), params, language="sqlscript")
        self._cmd(f'CREATE INDEX ON docs (vec) LSM_VECTOR METADATA {{ "dimensions": {dim}, "similarity": "COSINE" }}')
        self._vec_dim = dim

    def vector_top(self, qvec, k):
        rows = self._rows(
            "SELECT id FROM (SELECT expand(vectorNeighbors(?, ?, ?, ?))) ORDER BY distance",
            "docs[vec]",
            [float(x) for x in qvec],
            int(k),
            max(100, 10 * int(k)),
        )
        return [r["id"] for r in rows]


te.ENGINES["arcadedb_server"] = TextArcadeServer
