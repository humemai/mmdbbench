"""Engines of the text-search lane behind one small interface (design 3.7, 6.1, 6.4).

An engine object is one (engine, configuration, dataset, durability class), the class `bounded` of every timed write or the `strict` of the check cell (design 3.0, `bounded_class`). The configuration is one of the two of the design, `aligned` and
`vendor` (`text_search_data.CONFIG_SPEC`); each engine class says in `ANALYZER` what it does for each. A store is loaded once per (engine, configuration, dataset) by
`load`, then every run calls `open(store, run_dir, writable)`, the contract of the table lanes' engines whose class these extend (settings read back from the
running engine, a copy of the store for a writing run, `fresh` for a run that loads).

The query interface is structured, as the design says (3.7): the harness never sends a query string, it sends a binding built by one program,
`{"op", "terms", "k", "filter"}`, and each engine writes its own statement from it. Every query form returns `{"ids": [id in rank order], "total": int or None}`:

  q_term q_or q_and q_phrase q_count q_filtered q_prefix   the classes T01 to T07 (`total` is exact for q_count and None otherwise)
  count_hits(binding)    the exact number of matching documents (untimed, used to check the aligned configuration)
  match_all(binding)     the ids of every matching document (untimed, for the sample whose whole set is compared)
  vector_top(qvec, k)    the ids of the k nearest documents (the vector side of the hybrid class; an adapter without a vector index raises NotImplementedError)
  insert_batch(docs), insert_one(doc), insert_visible(doc)   the write cells

An operation that the engine's documented language has no form for raises NotImplementedError, and the cell ends `cannot express` with what was tried.
`FORMS` maps a class to the methods tried in order: the first is the engine's own form and a later one is a named rewrite.

Engines that run here: SQLite FTS5 (the stock `sqlite3`; BM25 through `bm25()`) and DuckDB `fts` (when the package and the extension are available), the two
reference adapters. Engines of the roster that this harness does not run are stubs: every one of their cells is a row with outcome `not run` and the reason.
"""
import csv
import importlib.util
import os
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TL = os.path.join(os.path.dirname(HERE), "table_lanes")
for p_ in (HERE, TL):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import text_search_data as data  # noqa: E402
import table_engines as tl  # noqa: E402

EXP = os.path.dirname(HERE)
if EXP not in sys.path:
    sys.path.insert(0, EXP)
import bounded_class as bc  # noqa: E402

BULK_BATCH = 5000
VISIBLE_CAP_S = 30.0     # the poll of an insert that is never searchable stops here and the operation is an error
CLASSES = ["T01", "T02", "T03", "T04", "T05", "T06", "T07", "T08"]
DEFAULT_FORMS = {"T01": ["q_term"], "T02": ["q_or"], "T03": ["q_and"], "T04": ["q_phrase"], "T05": ["q_count"], "T06": ["q_filtered"], "T07": ["q_prefix"], "T08": ["hybrid"],
                 "insert-batch": ["insert_batch"], "T09": ["insert_visible"]}
OP_FORM = {"term": "q_term", "or": "q_or", "and": "q_and", "phrase": "q_phrase", "count": "q_count", "filtered": "q_filtered", "prefix": "q_prefix"}


def quote(term):
    return '"' + term.replace('"', '""') + '"'


class TextMixin:
    """What the engines share: the forms, the class flag, the state digest, the polling insert."""
    FORMS = {}
    SCAN_CELLS = set()
    STUB = False
    ANALYZER = {}
    fresh = False
    DESIGN_ROW = None        # the key of this engine's row in design 6.6 (`bounded_class.ROWS`); None: the engine has no row there

    def __init__(self, cpus="0-5", mem_gb=6, durability=bc.DEFAULT_CLASS, **kw):
        """The class is this kit's own rule (`bounded_class.check_class`), not the table lanes' one: the table lanes' constructor is called without a class."""
        bc.check_class(durability)
        super().__init__(cpus, mem_gb, **kw)
        self.durability = durability

    @classmethod
    def unavailable_reason(cls):
        """None when the engine can run here, else the sentence that goes into the `not run` rows of its cells."""
        return None

    def class_flag(self):
        """None, `stricter` or `class unreachable`, from the Flag column of design 6.6 for this engine's row."""
        return bc.flag_of(self.DESIGN_ROW)

    def durability_fields(self):
        """What the row says about its class: the setting asked (words of 6.6), the setting read back from the running engine, the loss window of 6.6 and the
        flag. The read-back is taken from the engine here and never copied from the request; when it cannot be taken the row says so."""
        try:
            back = self.durability_readback()
        except Exception as e:      # noqa: BLE001  a closed or failed engine: say so on the row, never drop the fields
            back = {"error": f"{type(e).__name__}: {e}"[:200]}
        out = bc.row_fields(self.DESIGN_ROW, self.durability, back) if self.DESIGN_ROW else bc.not_in_design(self.name)
        out["durability_readback"] = back
        out["durability_class_engine"] = self.durability
        return out

    def durability_readback(self):
        raise NotImplementedError

    def forms_of(self, wl):
        return self.FORMS.get(wl, DEFAULT_FORMS.get(wl, [wl]))

    def run_stats(self):
        out = {"config": self.config, "analyzer": self.ANALYZER.get(self.config, {}).get("analyzer"),
               "bm25": self.ANALYZER.get(self.config, {}).get("bm25")}
        out.update(self.durability_fields())
        flag = self.class_flag()
        if flag:
            out["class_flag"] = flag
        return out

    def index_plan(self):
        return [self.ANALYZER[self.config]["index"]]

    def attach_vectors(self, ids, matrix):
        """Give the engine the document vectors of the hybrid class. An adapter that has a vector index overrides this and `vector_top`."""
        self.vec_ids, self.vec_matrix = ids, matrix

    def vector_top(self, qvec, k):
        raise NotImplementedError("this adapter has no vector index: the engine's documented language has no vector top-k here")

    def insert_visible(self, doc):
        """Insert one document and return when a search for its marker finds it (design 3.7, T09). The poll is part of the operation."""
        self.insert_one(doc)
        t0 = time.perf_counter()
        while self.count_hits({"op": "and", "terms": [doc["marker"].lower()]}) < 1:
            if time.perf_counter() - t0 > VISIBLE_CAP_S:
                raise RuntimeError(f"the inserted document {doc['id']} was not searchable after {VISIBLE_CAP_S} s")
            time.sleep(0.001)

    def insert_one(self, doc):
        raise NotImplementedError("no single-document insert form")

    def commit_probe(self, doc):
        """One single-statement autocommit write, for the untimed count of durability calls against commits (design 3.0). The engine's own insert where it has one."""
        self.insert_one(doc)

    # capabilities (design 3.7): works or cannot with the statement, never timed
    def cap_bm25_params(self):
        raise NotImplementedError("not probed")

    def cap_analyzer_choice(self):
        raise NotImplementedError("not probed")

    def cap_fusion(self):
        raise NotImplementedError("the adapter has no fusion feature of its own: the lane fuses in the client with reciprocal rank fusion")

    def load(self, data_dir, store):
        """Load the dataset into `store` once, by the engine's documented bulk-load path, and return the load record (timings, state digest, settings read back)."""
        prep = data.prep_docs(os.path.join(data_dir, self.dataset, data.CORPUS))
        self.fresh = True
        self.open(None, store, True)
        try:
            rows = self.prepare_rows(prep, store)
            info = self.ingest_rows(rows, store)
            dig = self.digest()
            self.finish_store()
            n = self.count()
            size = self.store_bytes()
        finally:
            self.close()
        return {"build_s": info["load_s"] + info["index_build_s"], "load_s": info["load_s"], "index_build_s": info["index_build_s"], "rows": {"docs": n},
                "store_bytes": size, "indexes": self.index_plan(), "ingest_path": info["path"], "load_durability": info["load_durability"],
                "digest": dig["digest"], "digest_rows": dig["rows"], "config": self.config, "dataset": self.dataset}

    def state_digest(self):
        return self.digest()


# ---------------------------------------------------------------- SQLite FTS5

class TextSQLite(TextMixin, tl.SQLiteEngine):
    name = "sqlite"
    FILE = "text.sqlite"
    ANALYZER = {
        "aligned": {"analyzer": "FTS5 `unicode61 remove_diacritics 0`: lowercase, Unicode letters and digits as tokens, no stop words, no stemming",
                    "bm25": "`bm25()`, k1 1.2 and b 0.75 fixed in the source (not settable)", "fields": "one indexed column `contents`",
                    "index": "fts5(id UNINDEXED, share UNINDEXED, contents, tokenize='unicode61 remove_diacritics 0')"},
        "vendor": {"analyzer": "FTS5 `porter unicode61` (English stemming; the default diacritic folding); FTS5 has no stop word list",
                   "bm25": "`bm25()` with the default column weights", "fields": "two indexed columns `title` and `text`",
                   "index": "fts5(id UNINDEXED, share UNINDEXED, title, text, tokenize='porter unicode61')"},
    }

    DESIGN_ROW = "sqlite"
    PRAGMA_SYNC = {bc.BOUNDED: "NORMAL", bc.STRICT: "FULL"}     # design 6.6: WAL with `synchronous=NORMAL` is `bounded`, `synchronous=FULL` is `strict`

    def __init__(self, cpus="0-5", mem_gb=6, durability=bc.DEFAULT_CLASS, config="aligned", dataset="nq"):
        super().__init__(cpus, mem_gb, durability)
        self.config, self.dataset, self.path, self._wal = config, dataset, None, False

    # state ------------------------------------------------------------
    def _connect(self, path, ro=False):
        import sqlite3
        self.sqlite3 = sqlite3
        if ro:
            return sqlite3.connect(f"file:{path}?mode=ro", uri=True, isolation_level=None, check_same_thread=False)
        return sqlite3.connect(path, isolation_level=None, check_same_thread=False)

    def _schema(self, cx):
        cx.execute(f"CREATE VIRTUAL TABLE fts USING {self.ANALYZER[self.config]['index']}")

    def open(self, store, run_dir, writable):
        import sqlite3
        self.sqlite3 = sqlite3
        if self.fresh:
            os.makedirs(run_dir, exist_ok=True)
            self.path = os.path.join(run_dir, self.FILE)
            for suffix in ("", "-wal", "-shm"):
                if os.path.exists(self.path + suffix):
                    os.remove(self.path + suffix)
            self.cx = self._connect(self.path)
            self.cx.execute("PRAGMA journal_mode=WAL")
            self._wal = True
            self._schema(self.cx)
        elif writable:
            os.makedirs(run_dir, exist_ok=True)
            self.path = os.path.join(run_dir, self.FILE)
            shutil.copyfile(os.path.join(store, self.FILE), self.path)
            self.cx = self._connect(self.path)
            self.cx.execute("PRAGMA journal_mode=WAL")
            self._wal = True
        else:
            self.path = os.path.join(store, self.FILE)
            self.cx = self._connect(self.path, ro=True)
            self._wal = False
        self.cx.execute(f"PRAGMA synchronous={self.PRAGMA_SYNC[self.durability]}")        # the class, set explicitly and read back (`durability_readback`)

    def expected_settings(self):
        return {"synchronous": self.PRAGMA_SYNC[self.durability], **({"journal_mode": "WAL"} if self._wal else {})}

    def prepare_rows(self, prep, run_dir):
        """Outside the clock: the rows in the shape of this configuration's table."""
        if self.config == "aligned":
            return [(i, share, data.flat_text(t, x)) for i, share, t, x in prep]
        return [(i, share, t, x) for i, share, t, x in prep]

    def _insert_sql(self):
        return "INSERT INTO fts(id, share, contents) VALUES (?, ?, ?)" if self.config == "aligned" else "INSERT INTO fts(id, share, title, text) VALUES (?, ?, ?, ?)"

    def ingest_rows(self, rows, run_dir):
        """The load, timed by the caller as a whole; the steps are timed inside so that the load and the index build are reported apart. The documented bulk
        path of FTS5: `executemany` in one transaction. The path takes no class; the engine is configured in its class (`bounded` for a load) and the setting is read back."""
        cx = self.cx
        sql = self._insert_sql()
        t0 = time.perf_counter()
        cx.execute("BEGIN")
        for i in range(0, len(rows), BULK_BATCH):
            cx.executemany(sql, rows[i:i + BULK_BATCH])
        cx.execute("COMMIT")
        t1 = time.perf_counter()
        cx.execute("INSERT INTO fts(fts) VALUES('optimize')")      # the index step: merge the segments into one
        t2 = time.perf_counter()
        back = {0: "OFF", 1: "NORMAL", 2: "FULL", 3: "EXTRA"}[cx.execute("PRAGMA synchronous").fetchone()[0]]
        return {"path": "executemany in one transaction", "load_s": t1 - t0, "index_build_s": t2 - t1,
                "load_durability": {"requested": f"none (bulk path); the engine is configured {self.durability}", "synchronous": back}}

    def finish_store(self):
        self.cx.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        self.cx.execute("PRAGMA journal_mode=DELETE")

    def store_bytes(self):
        return os.path.getsize(self.path)

    def count(self):
        return int(self.cx.execute("SELECT count(*) FROM fts").fetchone()[0])

    def digest(self):
        flat = "contents" if self.config == "aligned" else "CASE WHEN title = '' THEN text ELSE title || char(10) || text END"
        return data.table_digest(self.cx.execute(f"SELECT id, share, {flat} FROM fts"))

    def durability_readback(self):
        s = self.settings()          # PRAGMA journal_mode; PRAGMA synchronous (design 6.6)
        return {"synchronous": s["synchronous"], "journal_mode": s["journal_mode"]}

    # queries ----------------------------------------------------------
    def _top(self, expr, k, extra="", params=()):
        if not expr:
            return {"ids": [], "total": None}
        rows = self.cx.execute(f"SELECT id FROM fts WHERE fts MATCH ?{extra} ORDER BY rank LIMIT ?", (expr, *params, k)).fetchall()
        return {"ids": [r[0] for r in rows], "total": None}

    def _expr(self, b, joiner):
        return f" {joiner} ".join(quote(t) for t in b["terms"])

    def q_term(self, b):
        return self._top(self._expr(b, "OR"), b["k"])

    def q_or(self, b):
        return self._top(self._expr(b, "OR"), b["k"])

    def q_and(self, b):
        return self._top(self._expr(b, "AND"), b["k"])

    def q_phrase(self, b):
        return self._top(quote(" ".join(b["terms"])), b["k"])

    def q_prefix(self, b):
        return self._top(quote(b["terms"][0]) + " *", b["k"])

    def q_filtered(self, b):
        return self._top(self._expr(b, "OR"), b["k"], " AND share < ?", (b["filter"]["share_lt"],))

    def q_count(self, b):
        r = self._top(self._expr(b, "OR"), b["k"])
        r["total"] = self.count_hits(b)
        return r

    def _expr_of(self, b):
        op = b["op"]
        if op == "phrase":
            return quote(" ".join(b["terms"]))
        if op == "prefix":
            return quote(b["terms"][0]) + " *"
        return self._expr(b, "AND" if op == "and" else "OR")

    def count_hits(self, b):
        e = self._expr_of(b)
        if not e:
            return 0
        extra, params = (" AND share < ?", (b["filter"]["share_lt"],)) if b.get("filter") else ("", ())
        return int(self.cx.execute(f"SELECT count(*) FROM fts WHERE fts MATCH ?{extra}", (e, *params)).fetchone()[0])

    def match_all(self, b):
        e = self._expr_of(b)
        if not e:
            return []
        extra, params = (" AND share < ?", (b["filter"]["share_lt"],)) if b.get("filter") else ("", ())
        return [r[0] for r in self.cx.execute(f"SELECT id FROM fts WHERE fts MATCH ?{extra}", (e, *params)).fetchall()]

    # writes -----------------------------------------------------------
    def _doc_row(self, d):
        return (d["id"], d["share"], data.flat_text(d["title"], d["text"])) if self.config == "aligned" else (d["id"], d["share"], d["title"], d["text"])

    def insert_batch(self, docs):
        self.cx.execute("BEGIN")
        self.cx.executemany(self._insert_sql(), [self._doc_row(d) for d in docs])
        self.cx.execute("COMMIT")

    def insert_one(self, doc):
        self.cx.execute(self._insert_sql(), self._doc_row(doc))       # autocommit: one commit per document, in the engine's class

    def cap_bm25_params(self):
        raise NotImplementedError("FTS5 `bm25()` takes column weights only; k1 1.2 and b 0.75 are fixed in the source (SQLite documentation, FTS5 section 7.1)")

    def cap_analyzer_choice(self):
        return "CREATE VIRTUAL TABLE ... USING fts5(..., tokenize='unicode61 remove_diacritics 0') or tokenize='porter unicode61'"

    def is_syntax_error(self, exc):
        m = str(exc).lower()
        return isinstance(exc, self.sqlite3.OperationalError) and ("syntax error" in m or "no such function" in m or "fts5:" in m or "no such column" in m)


# ---------------------------------------------------------------- DuckDB fts

class TextDuckDB(TextMixin, tl.DuckDBEngine):
    """DuckDB with the `fts` extension. The index is static: it is built by one pragma and does not follow later inserts, so an incremental insert with the
    index current is a rewrite (insert, then rebuild), and `insert_visible` (T09) has no form (design 3.7, "Cannot run")."""
    name = "duckdb"
    FILE = "text.duckdb"
    _fts_state = None
    IGNORE = r"[^\p{L}\p{N}]+"
    ANALYZER = {
        "aligned": {"analyzer": "`create_fts_index(..., stemmer='none', stopwords='none', ignore='[^\\p{L}\\p{N}]+', strip_accents=0, lower=1)`: lowercase, Unicode letters "
                                "and digits as tokens, no stop words, no stemming",
                    "bm25": "`match_bm25(..., k := 1.2, b := 0.75)` per query", "fields": "one indexed column `contents`",
                    "index": "PRAGMA create_fts_index('docs', 'id', 'contents', stemmer='none', stopwords='none', ignore='[^\\p{L}\\p{N}]+', strip_accents=0, lower=1)"},
        "vendor": {"analyzer": "the defaults of `create_fts_index`: Porter stemmer, English stop words, `ignore='(\\\\.|[^a-z])+'` (ASCII letters only, so digits are dropped), "
                               "accents stripped, lowercase",
                   "bm25": "`match_bm25` defaults (k 1.2, b 0.75)", "fields": "two indexed columns `title` and `text`",
                   "index": "PRAGMA create_fts_index('docs', 'id', 'title', 'text')"},
    }

    DESIGN_ROW = "duckdb"

    def __init__(self, cpus="0-5", mem_gb=6, durability=bc.DEFAULT_CLASS, config="aligned", dataset="nq"):
        super().__init__(cpus, mem_gb, durability)
        self.config, self.dataset, self.path = config, dataset, None
        self.FORMS = {"insert-batch": ["insert_batch", "insert_batch_rebuild"], "T09": ["insert_visible"]}

    @classmethod
    def unavailable_reason(cls):
        if importlib.util.find_spec("duckdb") is None:
            return "the duckdb package is not installed in this environment"
        if cls._fts_state is None:
            import duckdb
            cx = duckdb.connect(":memory:")
            try:
                try:
                    cx.execute("LOAD fts")
                except Exception:
                    cx.execute("INSTALL fts")
                    cx.execute("LOAD fts")
                cls._fts_state = ""
            except Exception as e:
                cls._fts_state = f"the DuckDB fts extension cannot be loaded or installed here ({type(e).__name__})"
            finally:
                cx.close()
        return cls._fts_state or None

    def _ddl(self):
        return ("CREATE TABLE docs (id VARCHAR, share INTEGER, contents VARCHAR)" if self.config == "aligned" else
                "CREATE TABLE docs (id VARCHAR, share INTEGER, title VARCHAR, text VARCHAR)")

    def _index(self):
        if self.config == "aligned":
            self.cx.execute(f"PRAGMA create_fts_index('docs', 'id', 'contents', stemmer='none', stopwords='none', ignore='{self.IGNORE}', strip_accents=0, lower=1, overwrite=1)")
        else:
            self.cx.execute("PRAGMA create_fts_index('docs', 'id', 'title', 'text', overwrite=1)")

    def open(self, store, run_dir, writable):
        import duckdb
        self.duckdb = duckdb
        cfg = {"memory_limit": self.duckdb_memory_limit()}
        if self.fresh:
            os.makedirs(run_dir, exist_ok=True)
            self.path = os.path.join(run_dir, self.FILE)
            for suffix in ("", ".wal"):
                if os.path.exists(self.path + suffix):
                    os.remove(self.path + suffix)
            self.cx = duckdb.connect(self.path, config=cfg)
            self.cx.execute("LOAD fts")
            self.cx.execute(self._ddl())
        elif writable:
            os.makedirs(run_dir, exist_ok=True)
            self.path = os.path.join(run_dir, self.FILE)
            shutil.copyfile(os.path.join(store, self.FILE), self.path)
            self.cx = duckdb.connect(self.path, config=cfg)
            self.cx.execute("LOAD fts")
        else:
            self.path = os.path.join(store, self.FILE)
            self.cx = duckdb.connect(self.path, read_only=True, config=cfg)
            self.cx.execute("LOAD fts")

    def prepare_rows(self, prep, run_dir):
        rows = [(i, share, data.flat_text(t, x)) for i, share, t, x in prep] if self.config == "aligned" else [(i, share, t, x) for i, share, t, x in prep]
        os.makedirs(run_dir, exist_ok=True)
        path = os.path.join(run_dir, "load.csv")
        with open(path, "w", newline="", encoding="utf-8") as fh:        # the documented bulk path: COPY from a CSV file
            csv.writer(fh, quoting=csv.QUOTE_ALL).writerows(rows)      # all fields quoted: an empty title is an empty string, not a null
        return {"csv": path, "rows": len(rows)}

    def ingest_rows(self, rows, run_dir):
        cx = self.cx
        t0 = time.perf_counter()
        cx.execute(f"COPY docs FROM '{rows['csv']}' (FORMAT csv, HEADER false, DELIMITER ',', QUOTE '\"', ESCAPE '\"', AUTO_DETECT false, STRICT_MODE false, NULLSTR '\\x01NULL')")      # strict_mode off: fields hold line breaks; a null string no field has, so '' stays ''
        t1 = time.perf_counter()
        self._index()
        t2 = time.perf_counter()
        os.remove(rows["csv"])
        return {"path": "COPY from a CSV file", "load_s": t1 - t0, "index_build_s": t2 - t1,
                "load_durability": {"requested": "none (COPY); fsync at commit, not configurable (flagged `stricter`)", "fsync": "at commit, not configurable"}}

    def finish_store(self):
        self.cx.execute("CHECKPOINT")

    def store_bytes(self):
        return os.path.getsize(self.path)

    def count(self):
        return int(self.cx.execute("SELECT count(*) FROM docs").fetchone()[0])

    def digest(self):
        flat = "contents" if self.config == "aligned" else "CASE WHEN title = '' THEN text ELSE title || chr(10) || text END"
        return data.table_digest(self.cx.execute(f"SELECT id, share, {flat} FROM docs").fetchall())

    def durability_readback(self):
        """The read-back of 6.6 (`SELECT name, value FROM duckdb_settings()`, the wal, sync and checkpoint entries) beside the fact that the engine has no setting."""
        rows = self.cx.execute("SELECT name, value FROM duckdb_settings() WHERE name ILIKE '%wal%' OR name ILIKE '%sync%' OR name ILIKE '%checkpoint%' ORDER BY name").fetchall()
        return {"fsync": "at commit, not configurable", "duckdb_settings": {n: v for n, v in rows}}

    # queries ----------------------------------------------------------
    def _score(self, terms, conjunctive):
        q = " ".join(terms)
        if self.config == "aligned":
            return "fts_main_docs.match_bm25(id, ?, fields := 'contents', k := 1.2, b := 0.75, conjunctive := ?)", (q, 1 if conjunctive else 0)
        return "fts_main_docs.match_bm25(id, ?, conjunctive := ?)", (q, 1 if conjunctive else 0)

    def _select(self, b, conjunctive, limit):
        if not b["terms"]:
            return []
        expr, params = self._score(b["terms"], conjunctive)
        flt, fp = (" AND share < ?", (b["filter"]["share_lt"],)) if b.get("filter") else ("", ())
        lim = " LIMIT ?" if limit is not None else ""
        sql = f"SELECT id FROM (SELECT id, share, {expr} AS s FROM docs) WHERE s IS NOT NULL{flt} ORDER BY s DESC, id{lim}"
        return [r[0] for r in self.cx.execute(sql, [*params, *fp, *([limit] if limit is not None else [])]).fetchall()]

    def q_term(self, b):
        return {"ids": self._select(b, False, b["k"]), "total": None}

    q_or = q_term

    def q_and(self, b):
        return {"ids": self._select(b, True, b["k"]), "total": None}

    def q_filtered(self, b):
        return {"ids": self._select(b, False, b["k"]), "total": None}

    def q_count(self, b):
        return {"ids": self._select(b, False, b["k"]), "total": self.count_hits(b)}

    def q_phrase(self, b):
        raise NotImplementedError("`match_bm25` has no phrase form: its query is a bag of terms (DuckDB fts documentation)")

    def q_prefix(self, b):
        raise NotImplementedError("`match_bm25` has no prefix form: its query is a bag of whole terms (DuckDB fts documentation)")

    def count_hits(self, b):
        if b["op"] in ("phrase", "prefix"):
            raise NotImplementedError(f"no {b['op']} form in `match_bm25`")
        return len(self._select(b, b["op"] == "and", None))

    def match_all(self, b):
        if b["op"] in ("phrase", "prefix"):
            raise NotImplementedError(f"no {b['op']} form in `match_bm25`")
        return self._select(b, b["op"] == "and", None)

    # writes -----------------------------------------------------------
    def _doc_row(self, d):
        return (d["id"], d["share"], data.flat_text(d["title"], d["text"])) if self.config == "aligned" else (d["id"], d["share"], d["title"], d["text"])

    def insert_batch(self, docs):
        raise NotImplementedError("the fts index does not follow inserts: the documents are stored but not searchable until the index is rebuilt (DuckDB fts documentation)")

    def insert_batch_rebuild(self, docs):
        self.cx.execute("BEGIN")
        self.cx.executemany(f"INSERT INTO docs VALUES ({', '.join('?' * len(self._doc_row(docs[0])))})", [self._doc_row(d) for d in docs])
        self.cx.execute("COMMIT")
        self.cx.execute("PRAGMA drop_fts_index('docs')")
        self._index()

    def insert_one(self, doc):
        raise NotImplementedError("the fts index is static: a single inserted document is not searchable without a rebuild of the whole index")

    def commit_probe(self, doc):
        self.cx.execute(f"INSERT INTO docs VALUES ({', '.join('?' * len(self._doc_row(doc)))})", list(self._doc_row(doc)))      # autocommit; the index is not touched

    def cap_bm25_params(self):
        stmt = "match_bm25(id, 'q', fields := 'contents', k := 0.9, b := 0.4)"
        if self.config == "aligned":
            self.cx.execute(f"SELECT {stmt} FROM docs LIMIT 1").fetchall()
        return stmt

    def cap_analyzer_choice(self):
        return "PRAGMA create_fts_index(table, id, fields..., stemmer, stopwords, ignore, strip_accents, lower)"

    def is_syntax_error(self, exc):
        n = type(exc).__name__
        return n in ("ParserException", "BinderException", "CatalogException") or "syntax error" in str(exc).lower()


# ---------------------------------------------------------------- stubs

class StubEngine(tl.Engine):
    """An engine of the design's roster whose class is not written yet. Every cell ends `not run` with this reason (a result, not a missing row)."""
    STUB = True
    reason = "the engine class is a stub: not implemented in this harness"
    FORMS, SCAN_CELLS, ANALYZER = {}, set(), {}

    DESIGN_ROW = None

    def __init__(self, cpus="0-5", mem_gb=6, durability=bc.DEFAULT_CLASS, config="aligned", dataset="nq"):
        bc.check_class(durability)
        super().__init__(cpus, mem_gb)
        self.durability = durability
        self.config, self.dataset = config, dataset

    @classmethod
    def unavailable_reason(cls):
        return cls.reason

    def class_flag(self):
        return bc.flag_of(self.DESIGN_ROW)

    def load(self, data_dir, store):
        raise NotImplementedError(self.reason)

    open = load


def _stub(name, klass, note=""):
    return type("Stub_" + name, (StubEngine,), {"name": name, "klass": klass, "reason": StubEngine.reason + (f" ({note})" if note else ""),
                                                "DESIGN_ROW": data.ENGINE_DESIGN_ROW[name]})


ENGINES = {c.name: c for c in (TextSQLite, TextDuckDB)}
STUBS = {n: _stub(n, k, note) for n, k, note in (
    ("elasticsearch", "served", ""), ("arcadedb", "in-process", "embedded and server"), ("arangodb", "served", "ArangoSearch"),
    ("mongodb_search", "served", "Search through `mongot`"), ("mongodb_text", "served", "`$text`, shown as `not BM25`"), ("neo4j", "served", "fulltext index"),
    ("cratedb", "served", ""), ("surrealdb", "served", ""), ("postgresql", "served", "`tsvector` with `ts_rank`, shown as `partial`; a BM25 extension is a later labelled arm"))}
