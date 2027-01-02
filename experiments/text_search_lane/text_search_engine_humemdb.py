"""HumemDB in the text-search lane: the engine class `TextHumemDB` (backend `humemdb`; registered by `text_search_engines.py`, which imports this file at its end). humemai/mmdbbench#332.

HumemDB is an engine we maintain. It runs under the same rules as every other engine and under the rules for engines we maintain (design 6.1, `docs/preregistration-draft.md#engines-we-maintain`):
the version is a published release (`humemdb_pin.VERSION` from PyPI, one for every lane), the setup is published in this repository, and no cell is dropped after its figure is seen.

What runs
  `humemdb.connect(path, durability=...)`, the library's own Python API, on a file. No raw `sqlite3` is used on the file (HumemDB refuses a file that another SQLite program wrote).
  The two configurations store the text differently, because HumemDB's index options differ from SQLite's tokenizer options:
  aligned  no Cypher index. HumemDB's SQL is SQLite's, and its documentation (docs/data-models.md, "A full-text index is an FTS5 table. The simplest form is a table of your own") describes an FTS5
           table made in SQL. The table is the SQLite arm's, made through `conn.execute` (`TextSQLite.ANALYZER`): the indexed column holds the lane's own tokens, read by the FTS5 `ascii`
           tokenizer, and the published text is stored unindexed. The same columns, load (`executemany` in batches of 5,000, then `optimize`), queries (`MATCH`, `ORDER BY rank`, `count(*)`,
           `share < ?`) and writes as `TextSQLite`. No stop words, no stemming, no diacritic folding.
  vendor   one table `docs(id TEXT PRIMARY KEY, share INTEGER, title TEXT, text TEXT)` and `CREATE FULLTEXT INDEX` (Cypher) on `title` and `text` with `fulltext.analyzer` `standard`, which
           HumemDB builds (since 0.4.0) as one two-column FTS5 table with tokenizer `porter unicode61`, with triggers that keep it current and, for a text key, one key table
           (`humemdb_key_<index>`, docs/cypher.md "Text keys"). Porter stemming, default diacritic folding, no stop words (`standard-no-stop-words` is the same tokenizer). Search is the procedure
           `CALL db.index.fulltext.queryNodes(name, query)`, whose query is FTS5's syntax (no Lucene); a filter is a `WHERE` on the yielded node. The load is `executemany` in batches of 5,000
           (one transaction each; `import_file` is not used), then the index command on the loaded table.
  The score is `bm25()` of FTS5 in both: k1 1.2 and b 0.75 are fixed in SQLite's source and cannot be set (capability `bm25_params`: cannot, the same row as the SQLite arm). A write is in the
  index when its statement commits (an FTS5 table is its own index; the vendor index has triggers), so `settle` has nothing to do.

Configurations (design 3.7)
  aligned  the FTS5 table above: one indexed column `tokens` (the lane's words of title and text), no stop words, no stemming.
  vendor   `fulltext.analyzer` `standard` on `title` and `text` (one two-column FTS5 table, equal column weights): `porter unicode61`, so Porter stemming, no stop words.
  The CJK trigram analyzer (`cjk`) is not used: the lane's data is English.

Vector side of T08: a column `embedding` (a BLOB of packed 32-bit floats), `CREATE VECTOR INDEX` (cosine; 32-bit vectors, `max_degree` 32, `build_list_size` 100, #1315), searched with `db.index.vector.queryNodes` at the `search_list_size` the load chose.
Durability (design 3.0): `durability="relaxed"` is `bounded` and `"strict"` is `strict` (the library default); `PRAGMA journal_mode` and `PRAGMA synchronous` are read back (WAL, NORMAL or FULL). HumemDB has
  no row in design 6.6 yet, so the row says `not verified` for its loss window and nothing is borrowed from SQLite; the check cell runs.
"""

import importlib.util
import json
import os
import struct
import time

import text_search_engines as te  # noqa: E402
import memory_peak  # noqa: E402
import text_search_data as data  # noqa: E402
import table_engines as tl  # noqa: E402
import humemdb_server  # noqa: E402
import humemdb_pin  # noqa: E402  (table_engines puts experiments/ on sys.path)
import time_limits  # noqa: E402
from vector_lane.index_settings import HUMEMDB_OPTIONS, HumemDBSearchList, humemdb_index_settings  # noqa: E402

bc = te.bc
BULK_BATCH = te.BULK_BATCH
DURABILITY = {bc.BOUNDED: "relaxed", bc.STRICT: "strict"}
SYNC = {0: "OFF", 1: "NORMAL", 2: "FULL", 3: "EXTRA"}
FILE = "docs.humemdb"
FT, VEC, TABLE = "ft", "hv", "fts"  # TABLE: the aligned configuration's FTS5 table (the vendor one is `docs`)
IDS = "fts_ids"  # the aligned configuration's id index (document id to FTS5 rowid)
PINNED = humemdb_pin.VERSION  # one version for every lane, humemdb_pin.py


class TextHumemDB(HumemDBSearchList, te.TextMixin, tl.Engine):
    name = "humemdb"
    klass = "in-process"
    OWN_JOB = True
    EXTRA_DEPS = [f"humemdb=={PINNED}"]
    DESIGN_ROW = None  # no row in design 6.6 yet: the row says `not verified`
    DOC_URL = "https://github.com/humemai/humemdb/blob/main/docs/cypher.md#keyword-and-vector-search"
    ANALYZER = {
        "aligned": {
            **te.TextSQLite.ANALYZER["aligned"],
            "analyzer": te.TextSQLite.ANALYZER["aligned"]["analyzer"]
            + "; the SQLite arm's table, made in SQL (no Cypher index)",
            "bm25": "FTS5 `bm25()`, k1 1.2 and b 0.75 fixed in SQLite's source (not settable)",
        },
        "vendor": {
            "analyzer": "`fulltext.analyzer` `standard`: FTS5 `porter unicode61` (Porter stemming, default diacritic folding), no stop words",
            "bm25": "FTS5 `bm25()`, fixed k1 1.2 and b 0.75, equal column weights",
            "fields": "two indexed columns `title` and `text`, one FTS5 table",
            "index": "CREATE FULLTEXT INDEX ft FOR (d:docs) ON EACH [d.title, d.text] OPTIONS {indexConfig: {`fulltext.analyzer`: 'standard'}}",
        },
    }

    VECTOR_TARGET = 0.95  # its vector index is approximate (DiskANN)

    def __init__(self, cpus="0-5", mem_gb=6, durability=bc.DEFAULT_CLASS, config="aligned", dataset="nq"):
        super().__init__(cpus, mem_gb, durability)
        self.config, self.dataset, self.path, self.humemdb, self._vec_dim = config, dataset, None, None, None

    @classmethod
    def unavailable_reason(cls):
        return (
            None
            if importlib.util.find_spec("humemdb")
            else "the humemdb package is not installed in this environment (install it with `uv add humemdb`)"
        )

    # state ------------------------------------------------------------
    @property
    def _table(self):
        return TABLE if self.config == "aligned" else "docs"

    def _columns(self):
        return ["contents", "tokens"] if self.config == "aligned" else ["title", "text"]

    def _indexed(self):
        return self._columns()

    def _connect(self, path):
        import humemdb

        self.humemdb = humemdb
        self.cx = time_limits.humemdb_lock_wait(
            humemdb.connect(path, durability=DURABILITY[self.durability], search_list_size=self.search_list_size)
        )

    def open(self, store, run_dir, writable):
        os.makedirs(run_dir, exist_ok=True)
        self.path = os.path.join(run_dir, FILE)
        for suffix in ("", "-wal", "-shm"):
            if os.path.exists(self.path + suffix):
                os.remove(self.path + suffix)
        if not self.fresh:
            tl.pagecache.copyfile(
                os.path.join(store, FILE), self.path
            )  # the library has no read-only open: every run has its own copy
        self._connect(self.path)
        if self.fresh:
            if self.config == "aligned":
                self.cx.execute(f"CREATE VIRTUAL TABLE {TABLE} USING {self.ANALYZER['aligned']['index']}")
                # as the SQLite arm: FTS5 finds a row by rowid only, so a key table maps the document id to it
                self.cx.execute(f"CREATE TABLE {IDS}(id TEXT PRIMARY KEY, rid INTEGER NOT NULL)")
            else:
                self.cx.execute(
                    f"CREATE TABLE docs(id TEXT PRIMARY KEY, share INTEGER, {', '.join(c + ' TEXT' for c in self._columns())})"
                )

    def close(self):
        if self.cx is not None:
            self.cx.close()
            self.cx = None

    def client_connect(self, writes):
        self._connect(self.path)

    def client_close(self):
        self.cx.close()

    def version(self):
        return f"humemdb {self.humemdb.__version__}"

    def settings(self):
        c = self.cx
        return {
            "journal_mode": str(c.execute("PRAGMA journal_mode").fetchall()[0][0]).upper(),
            "synchronous": SYNC[c.execute("PRAGMA synchronous").fetchall()[0][0]],
        }

    def expected_settings(self):
        return {"journal_mode": "WAL", "synchronous": "NORMAL" if self.durability == bc.BOUNDED else "FULL"}

    def durability_readback(self):
        return self.settings()

    def index_plan(self):
        key = f"{IDS}(id TEXT PRIMARY KEY, rid): document id to FTS5 rowid"
        return [self.ANALYZER[self.config]["index"]] + ([key] if self.config == "aligned" else [])

    # load -------------------------------------------------------------
    def prepare_rows(self, prep, run_dir):
        if self.config == "aligned":
            return [(i, share, data.flat_text(t, x)) for i, share, t, x in prep]
        return [(i, share, t, x) for i, share, t, x in prep]

    def _insert_sql(self):
        return f"INSERT INTO {self._table}(id, share, {', '.join(self._columns())}) VALUES ({', '.join('?' * (2 + len(self._columns())))})"

    def _create_index(self):
        if self.config == "aligned":
            memory_peak.stage("index")
            self.cx.execute(
                f"INSERT INTO {TABLE}({TABLE}) VALUES('optimize')"
            )  # the index step of the SQLite arm: merge the segments into one
            self.cx.execute(f"INSERT INTO {IDS} SELECT id, rowid FROM {TABLE}")  # and the id index
            return
        cols = ", ".join(f"d.{c}" for c in self._indexed())
        memory_peak.stage("index")
        self.cx.cypher(
            f"CREATE FULLTEXT INDEX {FT} IF NOT EXISTS FOR (d:docs) ON EACH [{cols}] OPTIONS {{indexConfig: {{`fulltext.analyzer`: 'standard'}}}}"
        )

    def ingest_rows(self, rows, run_dir):
        sql = self._insert_sql()
        t0 = time.perf_counter()
        for i in range(0, len(rows), BULK_BATCH):
            self.cx.executemany(sql, self.with_token_column(rows[i : i + BULK_BATCH]))  # one transaction per call
        t1 = time.perf_counter()
        self._create_index()
        t2 = time.perf_counter()
        return {
            "path": f"`executemany` in batches of {BULK_BATCH}, one transaction each (`import_file` not used), then "
            + ("FTS5 `optimize`" if self.config == "aligned" else "`CREATE FULLTEXT INDEX` on the loaded table"),
            "load_s": t1 - t0,
            "index_build_s": t2 - t1,
            "load_durability": {
                "requested": f"none (bulk path); the engine is configured {self.durability}",
                **self.settings(),
            },
        }

    def finish_store(self):
        memory_peak.stage("finish")
        self.cx.execute("PRAGMA wal_checkpoint(TRUNCATE)")

    def apparent_bytes(self):
        return os.path.getsize(self.path)

    def count(self):
        return int(self.cx.execute(f"SELECT count(*) FROM {self._table}").fetchall()[0][0])

    def _flat(self):
        """The column, or the expression, of a document's flat text."""
        if self.config == "aligned":
            return "contents"
        return "CASE WHEN title = '' THEN text ELSE title || char(10) || text END"

    def digest(self):
        return data.table_digest(self.cx.execute(f"SELECT id, share, {self._flat()} FROM {self._table}").fetchall())

    # queries ----------------------------------------------------------
    def _match(self, b):
        op = b["op"]
        t = b["terms"]
        if op == "phrase":
            return te.quote(" ".join(t))
        if op == "prefix":
            return te.quote(t[0]) + " *"
        return (" AND " if op == "and" else " OR ").join(te.quote(x) for x in t)

    def _call(self, b):
        text = f"CALL db.index.fulltext.queryNodes('{FT}', $q) YIELD node, score"
        params = {"q": self._match(b)}
        if b.get("filter"):
            text += " WHERE node.share < $s"
            params["s"] = b["filter"]["share_lt"]
        return text, params

    def _sql(self, b):
        """The aligned configuration's statement tail, the SQLite arm's: the FTS5 `MATCH` and the `share` filter."""
        extra, params = (" AND share < ?", (b["filter"]["share_lt"],)) if b.get("filter") else ("", ())
        return f"FROM {TABLE} WHERE {TABLE} MATCH ?{extra}", (self._match(b), *params)

    def _run(self, text, params):
        return self.cx.cypher(text, **params).data()

    def _top(self, b, k):
        if not b["terms"]:
            return {"ids": [], "total": None}
        if self.config == "aligned":
            tail, params = self._sql(b)
            rows = self.cx.execute(f"SELECT id {tail} ORDER BY rank LIMIT ?", (*params, int(k))).fetchall()
            return {"ids": [r[0] for r in rows], "total": None}
        text, params = self._call(b)
        rows = self._run(text + f" RETURN node.id AS id ORDER BY score DESC LIMIT {int(k)}", params)
        return {"ids": [r["id"] for r in rows], "total": None}

    def q_term(self, b):
        return self._top(b, b["k"])

    q_or = q_and = q_phrase = q_prefix = q_filtered = q_term

    def q_count(self, b):
        r = self._top(b, b["k"])
        r["total"] = self.count_hits(b)
        return r

    def count_hits(self, b):
        if not b["terms"]:
            return 0
        if self.config == "aligned":
            tail, params = self._sql(b)
            return int(self.cx.execute(f"SELECT count(*) {tail}", params).fetchall()[0][0])
        text, params = self._call(b)
        return int(self._run(text + " RETURN count(*) AS n", params)[0]["n"])

    def match_all(self, b):
        if not b["terms"]:
            return []
        if self.config == "aligned":
            tail, params = self._sql(b)
            return [r[0] for r in self.cx.execute(f"SELECT id {tail}", params).fetchall()]
        text, params = self._call(b)
        return [r["id"] for r in self._run(text + " RETURN node.id AS id", params)]

    # writes -----------------------------------------------------------
    def _doc_row(self, d):
        if self.config == "aligned":
            return self.with_token_column([(d["id"], d["share"], data.flat_text(d["title"], d["text"]))])[0]
        return (d["id"], d["share"], d["title"], d["text"])

    def _insert(self, doc):
        cur = self.cx.execute(self._insert_sql(), self._doc_row(doc))
        if self.config == "aligned":
            self.cx.execute(f"INSERT INTO {IDS} VALUES (?, ?)", (doc["id"], cur.lastrowid))

    def insert_batch(self, docs):
        if self.config != "aligned":
            self.cx.executemany(self._insert_sql(), [self._doc_row(d) for d in docs])
            return
        with self.cx.transaction():
            last = self.cx.execute(f"SELECT rowid FROM {TABLE} ORDER BY rowid DESC LIMIT 1").fetchall()
            self.cx.executemany(self._insert_sql(), [self._doc_row(d) for d in docs])
            # the keys of the rows just added, in one statement: a rowid range, no scan of the table
            self.cx.execute(
                f"INSERT INTO {IDS} SELECT id, rowid FROM {TABLE} WHERE rowid > ?", (last[0][0] if last else 0,)
            )

    def insert_one(self, doc):
        if self.config != "aligned":
            self._insert(doc)  # autocommit: one commit per document, in the engine's class; the index's triggers follow
            return
        with self.cx.transaction():  # one commit: the FTS5 row and its key
            self._insert(doc)

    # plain SQL; the vendor `CREATE FULLTEXT INDEX` follows it by triggers (https://github.com/humemai/humemdb/blob/main/docs/cypher.md#keyword-and-vector-search),
    # the aligned FTS5 table takes UPDATE and DELETE by rowid (https://sqlite.org/fts5.html#overview_of_fts5)
    def _by_id(self):
        return f"rowid = (SELECT rid FROM {IDS} WHERE id = ?)" if self.config == "aligned" else "id = ?"

    def update_one(self, doc):
        sets = ", ".join(c + " = ?" for c in self._columns())
        self.cx.execute(
            f"UPDATE {self._table} SET {sets} WHERE {self._by_id()}", (*self._doc_row(doc)[2:], doc["id"])
        )  # one statement, autocommit

    def delete_one(self, doc):
        sql = f"DELETE FROM {self._table} WHERE {self._by_id()}"
        if self.config != "aligned":
            self.cx.execute(sql, (doc["id"],))
            return
        with self.cx.transaction():
            self.cx.execute(sql, (doc["id"],))
            self.cx.execute(f"DELETE FROM {IDS} WHERE id = ?", (doc["id"],))

    def attach_vectors(self, ids, matrix):
        """The vector side of T08: a BLOB column `embedding` (0.3.0 refuses JSON text under a vector index) of packed 32-bit floats, filled by `UPDATE` by id, `CREATE VECTOR INDEX` (cosine) after, searched with `db.index.vector.queryNodes`."""
        super().attach_vectors(ids, matrix)
        dim = len(matrix[0])
        if self._vec_dim == dim:
            return
        if self.config == "aligned":
            # the FTS5 table cannot carry a vector index: a side table `docs(id, embedding)` is the vector index's label (the text side stays in `fts`)
            self.cx.execute("CREATE TABLE docs(id TEXT PRIMARY KEY, embedding BLOB)")
            self.cx.executemany("INSERT INTO docs(id) VALUES (?)", [(i,) for i in ids])
        else:
            self.cx.execute("ALTER TABLE docs ADD COLUMN embedding BLOB")
        for i in range(0, len(ids), 2000):
            self.cx.executemany(
                "UPDATE docs SET embedding = ? WHERE id = ?",
                [(struct.pack(f"<{dim}f", *matrix[j]), ids[j]) for j in range(i, min(i + 2000, len(ids)))],
            )
        memory_peak.stage("index")
        self.cx.cypher(
            f"CREATE VECTOR INDEX {VEC} IF NOT EXISTS FOR (d:docs) ON d.embedding OPTIONS {{indexConfig: {{`vector.dimensions`: {dim}, `vector.similarity_function`: 'cosine', {HUMEMDB_OPTIONS}}}}}"
        )
        self.vector_index = humemdb_index_settings(self.cx, VEC)
        self._vec_dim = dim

    def preset_vector_effort(self, store):
        """The search list that `adopt_vectors` would set, read from the store before the open, so that a server is not restarted inside the cell."""
        path = os.path.join(store, data.VECTORS_VERSION_FILE)
        if os.path.exists(path):
            with open(path) as fh:
                breadth = json.load(fh).get("breadth")
            if breadth:
                self.search_list_size = max(self.VECTOR_K, 10 * int(breadth))

    def reopen_vectors(self):
        """The search effort the load chose is a setting of the handle: set before the first query, so that no timed one opens the handle."""
        if self.breadth:
            self.set_search_list(self.ef_of(self.VECTOR_K, None))

    def vector_top(self, qvec, k):
        self.reopen_vectors()
        rows = self._run(
            f"CALL db.index.vector.queryNodes('{VEC}', $k, $v) YIELD node, score RETURN node.id AS id ORDER BY score DESC, id",
            {"k": int(k), "v": [float(x) for x in qvec]},
        )
        return [r["id"] for r in rows]

    def cap_bm25_params(self):
        raise NotImplementedError(
            "FTS5 `bm25()` takes column weights only; k1 1.2 and b 0.75 are fixed in the source of SQLite, and `CREATE FULLTEXT INDEX` has no option for them "
            f"(HumemDB documentation: {self.DOC_URL}; SQLite documentation, FTS5 section 7.1)"
        )

    def cap_analyzer_choice(self):
        self.cx.execute(
            "CREATE TABLE IF NOT EXISTS cap_docs(id TEXT PRIMARY KEY, body TEXT)"
        )  # a scratch table: the aligned configuration has no Cypher-visible table
        self.cx.cypher(
            "CREATE FULLTEXT INDEX cap_probe IF NOT EXISTS FOR (d:cap_docs) ON EACH [d.body] OPTIONS {indexConfig: {`fulltext.analyzer`: 'cjk'}}"
        )
        return "CREATE FULLTEXT INDEX ... OPTIONS {indexConfig: {`fulltext.analyzer`: 'standard' | 'standard-no-stop-words' | 'cjk'}}: porter unicode61 or trigram; no other tokenizer and no tokenizer arguments"

    def is_syntax_error(self, exc):
        m = str(exc).lower()
        return "syntax error" in m or "fts5:" in m or "not supported yet" in m


class TextHumemDBServer(humemdb_server.HumemDBServedSQL, TextHumemDB):
    """The same class against `humemdb serve` (humemdb_server.py): the load, the searches and the writes go over HTTP."""

    def digest(self):
        return data.table_digest(self._pages())

    def _pages(self):
        """Every document, by pages of rowid: a whole corpus is more than one answer holds."""
        sql = f"SELECT rowid, id, share, {self._flat()} FROM {self._table} WHERE rowid > ? ORDER BY rowid LIMIT ?"
        last = 0
        while rows := self.cx.execute(sql, (last, self.PAGE)).fetchall():
            last = rows[-1][0]
            for row in rows:
                yield row[1:]


te.ENGINES["humemdb"] = TextHumemDB
te.ENGINES[TextHumemDBServer.name] = TextHumemDBServer
