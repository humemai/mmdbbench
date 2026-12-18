"""HumemDB in the text-search lane: the engine class `TextHumemDB` (backend `humemdb`; registered by `text_search_engines.py`, which imports this file at its end). humemai/mmdbbench#332.

HumemDB is an engine we maintain. It runs under the same rules as every other engine and under the rules for engines we maintain (design 6.1, `docs/preregistration-draft.md#engines-we-maintain`):
the version is a published release (`humemdb_pin.VERSION` from PyPI, one for every lane), the setup is in the review issue of the engine, and no cell is dropped after its figure is seen.

What runs
  `humemdb.connect(path, durability=...)`, the library's own Python API, on a file. No raw `sqlite3` is used on the file (HumemDB refuses a file that another SQLite program wrote). One table
  `docs(id TEXT PRIMARY KEY, share INTEGER, ...)`; the keyword index is `CREATE FULLTEXT INDEX` (Cypher), which HumemDB builds as an FTS5 table of its bundled SQLite with triggers that keep it
  current and, for a text key, one key table (`humemdb_key_<index>`, docs/cypher.md "Text keys"). Search is the procedure `CALL db.index.fulltext.queryNodes(name, query)`, whose query is FTS5's
  syntax (no Lucene); a filter is a `WHERE` on the yielded node. The score is `-bm25()` of FTS5: k1 1.2 and b 0.75 are fixed in SQLite's source and cannot be set (capability `bm25_params`:
  cannot, the same row as the SQLite arm). The load is `executemany` in batches of 5,000 (one transaction each; the library has no bulk loader), then the index command on the loaded table.
  A write is in the index when its statement commits (triggers), so `settle` has nothing to do.

Configurations (design 3.7)
  aligned  a rewrite: HumemDB's analyzer option is `standard` (FTS5 `unicode61` with its default diacritic folding) or `cjk` (trigram); there is no option for `remove_diacritics 0`, so a
           term with a diacritic would also match its unaccented form, which the aligned analyzer must not. The client writes the lane's tokens into a second column `tokens`, joined by spaces,
           with every non-ASCII character written as `qz<hex>zq` (so that `unicode61` has nothing to fold), and the queries carry the same encoding. The index is on `tokens`.
           No stop words, no stemming.
  vendor   `fulltext.analyzer` `standard` on `title` and `text` (one two-column FTS5 table, equal column weights). `unicode61` has no stemmer and no stop words.
  The CJK trigram analyzer (`cjk`) is not used: the lane's data is English.

Vector side of T08: a column `embedding` (a BLOB made by `vec1_from_json`), `CREATE VECTOR INDEX` (cosine), searched with `db.index.vector.queryNodes`.
Durability (design 3.0): `durability="relaxed"` is `bounded` and `"strict"` is `strict` (the library default); `PRAGMA journal_mode` and `PRAGMA synchronous` are read back (WAL, NORMAL or FULL). HumemDB has
  no row in design 6.6 yet, so the row says `not verified` for its loss window and nothing is borrowed from SQLite; the check cell runs.
"""

import importlib.util
import json
import os
import shutil
import time

import text_search_engines as te  # noqa: E402
import text_search_data as data  # noqa: E402
import table_engines as tl  # noqa: E402
import humemdb_pin  # noqa: E402  (table_engines puts experiments/ on sys.path)

bc = te.bc
BULK_BATCH = te.BULK_BATCH
DURABILITY = {bc.BOUNDED: "relaxed", bc.STRICT: "strict"}
SYNC = {0: "OFF", 1: "NORMAL", 2: "FULL", 3: "EXTRA"}
FILE = "docs.humemdb"
FT, VEC = "ft", "hv"
PINNED = humemdb_pin.VERSION  # one version for every lane, humemdb_pin.py


def encode(token):
    """The lane's token with every non-ASCII character written as ASCII letters and digits, so that FTS5's `unicode61` (which folds diacritics) keeps two distinct tokens distinct."""
    return "".join(c if ord(c) < 128 else f"qz{ord(c):x}zq" for c in token)


class TextHumemDB(te.TextMixin, tl.Engine):
    name = "humemdb"
    klass = "in-process"
    OWN_JOB = True
    EXTRA_DEPS = [f"humemdb=={PINNED}"]
    DESIGN_ROW = None  # no row in design 6.6 yet: the row says `not verified`
    DOC_URL = "https://github.com/humemai/humemdb/blob/main/docs/cypher.md#keyword-and-vector-search"
    ANALYZER = {
        "aligned": {
            "analyzer": "rewrite: the client writes the lane's tokens (lowercase runs of letters and digits, non-ASCII characters encoded as `qz<hex>zq`) into a column `tokens` joined by spaces, "
            "indexed with `fulltext.analyzer` `standard` (FTS5 `unicode61`); no stop words, no stemming (the analyzer option has no `remove_diacritics 0`)",
            "bm25": "FTS5 `bm25()` through `queryNodes`, k1 1.2 and b 0.75 fixed in SQLite's source (not settable)",
            "fields": "one indexed column `tokens` (the published text stays in `contents`)",
            "index": "CREATE FULLTEXT INDEX ft FOR (d:docs) ON EACH [d.tokens] OPTIONS {indexConfig: {`fulltext.analyzer`: 'standard'}}",
        },
        "vendor": {
            "analyzer": "`fulltext.analyzer` `standard`: FTS5 `unicode61` (default diacritic folding), no stemming, no stop words",
            "bm25": "FTS5 `bm25()`, fixed k1 1.2 and b 0.75, equal column weights",
            "fields": "two indexed columns `title` and `text`, one FTS5 table",
            "index": "CREATE FULLTEXT INDEX ft FOR (d:docs) ON EACH [d.title, d.text] OPTIONS {indexConfig: {`fulltext.analyzer`: 'standard'}}",
        },
    }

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
    def _columns(self):
        return ["contents", "tokens"] if self.config == "aligned" else ["title", "text"]

    def _indexed(self):
        return ["tokens"] if self.config == "aligned" else ["title", "text"]

    def open(self, store, run_dir, writable):
        import humemdb

        self.humemdb = humemdb
        os.makedirs(run_dir, exist_ok=True)
        self.path = os.path.join(run_dir, FILE)
        for suffix in ("", "-wal", "-shm"):
            if os.path.exists(self.path + suffix):
                os.remove(self.path + suffix)
        if not self.fresh:
            shutil.copyfile(
                os.path.join(store, FILE), self.path
            )  # the library has no read-only open: every run has its own copy
        self.cx = humemdb.connect(self.path, durability=DURABILITY[self.durability])
        if self.fresh:
            self.cx.execute(
                f"CREATE TABLE docs(id TEXT PRIMARY KEY, share INTEGER, {', '.join(c + ' TEXT' for c in self._columns())})"
            )

    def close(self):
        if self.cx is not None:
            self.cx.close()
            self.cx = None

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
        return [self.ANALYZER[self.config]["index"]]

    # load -------------------------------------------------------------
    def prepare_rows(self, prep, run_dir):
        if self.config == "aligned":
            return [
                (i, share, data.flat_text(t, x), " ".join(encode(w) for w in data.tokenize(data.flat_text(t, x))))
                for i, share, t, x in prep
            ]
        return [(i, share, t, x) for i, share, t, x in prep]

    def _insert_sql(self):
        return f"INSERT INTO docs(id, share, {', '.join(self._columns())}) VALUES ({', '.join('?' * (2 + len(self._columns())))})"

    def _create_index(self):
        cols = ", ".join(f"d.{c}" for c in self._indexed())
        self.cx.cypher(
            f"CREATE FULLTEXT INDEX {FT} IF NOT EXISTS FOR (d:docs) ON EACH [{cols}] OPTIONS {{indexConfig: {{`fulltext.analyzer`: 'standard'}}}}"
        )

    def ingest_rows(self, rows, run_dir):
        sql = self._insert_sql()
        t0 = time.perf_counter()
        for i in range(0, len(rows), BULK_BATCH):
            self.cx.executemany(
                sql, rows[i : i + BULK_BATCH]
            )  # one transaction per call (the library refuses a BEGIN statement)
        t1 = time.perf_counter()
        self._create_index()
        t2 = time.perf_counter()
        return {
            "path": f"`executemany` in batches of {BULK_BATCH}, one transaction each (no bulk loader in the library), then `CREATE FULLTEXT INDEX` on the loaded table",
            "load_s": t1 - t0,
            "index_build_s": t2 - t1,
            "load_durability": {
                "requested": f"none (bulk path); the engine is configured {self.durability}",
                **self.settings(),
            },
        }

    def finish_store(self):
        self.cx.execute("PRAGMA wal_checkpoint(TRUNCATE)")

    def store_bytes(self):
        return os.path.getsize(self.path)

    def count(self):
        return int(self.cx.execute("SELECT count(*) FROM docs").fetchall()[0][0])

    def digest(self):
        flat = (
            "contents"
            if self.config == "aligned"
            else "CASE WHEN title = '' THEN text ELSE title || char(10) || text END"
        )
        return data.table_digest(self.cx.execute(f"SELECT id, share, {flat} FROM docs").fetchall())

    # queries ----------------------------------------------------------
    def _term(self, t):
        return te.quote(encode(t) if self.config == "aligned" else t)

    def _match(self, b):
        op = b["op"]
        t = b["terms"]
        if op == "phrase":
            return '"' + " ".join(encode(x) if self.config == "aligned" else x for x in t).replace('"', '""') + '"'
        if op == "prefix":
            return self._term(t[0]) + " *"
        return (" AND " if op == "and" else " OR ").join(self._term(x) for x in t)

    def _call(self, b):
        text = f"CALL db.index.fulltext.queryNodes('{FT}', $q) YIELD node, score"
        params = {"q": self._match(b)}
        if b.get("filter"):
            text += " WHERE node.share < $s"
            params["s"] = b["filter"]["share_lt"]
        return text, params

    def _run(self, text, params):
        return self.cx.cypher(text, **params).data()

    def _top(self, b, k):
        if not b["terms"]:
            return {"ids": [], "total": None}
        text, params = self._call(b)
        rows = self._run(text + f" RETURN node.id AS id ORDER BY score DESC, id LIMIT {int(k)}", params)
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
        text, params = self._call(b)
        return int(self._run(text + " RETURN count(*) AS n", params)[0]["n"])

    def match_all(self, b):
        if not b["terms"]:
            return []
        text, params = self._call(b)
        return [r["id"] for r in self._run(text + " RETURN node.id AS id", params)]

    # writes -----------------------------------------------------------
    def _doc_row(self, d):
        if self.config == "aligned":
            flat = data.flat_text(d["title"], d["text"])
            return (d["id"], d["share"], flat, " ".join(encode(w) for w in data.tokenize(flat)))
        return (d["id"], d["share"], d["title"], d["text"])

    def insert_batch(self, docs):
        self.cx.executemany(self._insert_sql(), [self._doc_row(d) for d in docs])

    def insert_one(self, doc):
        self.cx.execute(
            self._insert_sql(), self._doc_row(doc)
        )  # autocommit: one commit per document, in the engine's class; the triggers have made it searchable

    def attach_vectors(self, ids, matrix):
        """The vector side of T08: a BLOB column `embedding` (0.3.0 refuses JSON text under a vector index) filled by `UPDATE` by id with `vec1_from_json`, `CREATE VECTOR INDEX` (cosine) after, searched with `db.index.vector.queryNodes`."""
        super().attach_vectors(ids, matrix)
        dim = len(matrix[0])
        if self._vec_dim == dim:
            return
        self.cx.execute("ALTER TABLE docs ADD COLUMN embedding BLOB")
        for i in range(0, len(ids), 2000):
            self.cx.executemany(
                "UPDATE docs SET embedding = vec1_from_json(?) WHERE id = ?",
                [(json.dumps([float(x) for x in matrix[j]]), ids[j]) for j in range(i, min(i + 2000, len(ids)))],
            )
        self.cx.cypher(
            f"CREATE VECTOR INDEX {VEC} IF NOT EXISTS FOR (d:docs) ON d.embedding OPTIONS {{indexConfig: {{`vector.dimensions`: {dim}, `vector.similarity_function`: 'cosine'}}}}"
        )
        self._vec_dim = dim

    def vector_top(self, qvec, k):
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
        self.cx.cypher(
            f"CREATE FULLTEXT INDEX cap_probe IF NOT EXISTS FOR (d:docs) ON EACH [d.{self._columns()[0]}] OPTIONS {{indexConfig: {{`fulltext.analyzer`: 'cjk'}}}}"
        )
        return "CREATE FULLTEXT INDEX ... OPTIONS {indexConfig: {`fulltext.analyzer`: 'standard' | 'standard-no-stop-words' | 'cjk'}}: unicode61 or trigram; no other tokenizer and no tokenizer arguments"

    def is_syntax_error(self, exc):
        m = str(exc).lower()
        return "syntax error" in m or "fts5:" in m or "not supported yet" in m


te.ENGINES["humemdb"] = TextHumemDB
