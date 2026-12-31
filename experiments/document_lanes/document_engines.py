"""Engines of the document lanes. The four that run here reuse the table lanes' engine classes (container, clone per run, cpuset, settings read-back,
durability class) and only change what they store and how they answer the thirteen queries:

  sqlite, postgresql           documents as a JSON column (`works(id, doc)`), the JSON functions of the engine; baselines by design (3.3)
  arcadedb_embedded            a document type `Work` with the document API forms of SQL that the pinned release has (no PostgreSQL-style SQL yet)

The same tuning rules hold for every engine: the memory budget of the cell in the vendor's proportion, the durability class `bounded` set explicitly (D02 also runs once at `strict`, the check cell), and the indexes the vendor
documents for the registered predicates, created after the load (`index_plan()` names them; a predicate with no index form is a scan and the cell says so).
Engines that exist in the design's roster but are not implemented here are stubs whose cells end `not run` with that reason, never a missing row.

A form is a method of the engine (`d04b`, `d04b_rewrite`, ...) named in `FORMS`; the first one that answers right wins (`qualify`), a later one is a `rewrite`.
Every form returns Python values: a work as a dict (a JSON text is parsed inside the form, so the parse is inside the clock for every engine).
"""

import json
import os
import shutil
import sys
import time
from contextlib import contextmanager

HERE = os.path.dirname(os.path.abspath(__file__))
TL = os.path.join(os.path.dirname(HERE), "table_lanes")
if TL not in sys.path:
    sys.path.insert(0, TL)

import document_data as data  # noqa: E402
import document_indexes as idx  # noqa: E402
import table_engines as tl  # noqa: E402
import time_limits  # noqa: E402
import memory_peak  # noqa: E402
import arcadedb_embedded as arc  # noqa: E402  (after `table_engines`, which puts experiments/ on the path)

from document_base import IDS_CHUNK, DocBase  # noqa: E402,F401  (the base class is in its own module; the names stay here)


# ---------------------------------------------------------------- SQLite


class DocSQLite(DocBase, tl.SQLiteEngine):
    name = "sqlite"
    FILE = "works.sqlite"
    SCAN_CELLS = {"D11", "D15"}
    REPLACE_STMT = "UPDATE works SET doc = ? WHERE id = ?"
    FORMS = {}

    def j(self, path):
        return f"json_extract(doc, '{path}')"

    LOAD_BATCH = 5000  # works per batch and per transaction of the load; HumemDB's `BATCH` is the same number (document_engine_humemdb.py)

    def index_columns(self, name):
        """The columns of one entry of the lane's index list: `id` is the column, any other field an expression on the JSON column."""
        return [
            ("id" if f == "id" else self.j("$." + f)) + (" DESC" if f in idx.DESC.get(name, ()) else "")
            for f in idx.fields(name)
        ]

    def index_plan(self):
        return (
            ["works(id) primary key"]
            + [
                f"{n}({', '.join(self.index_columns(n))}) expression index: {q}"
                for n, _, q in idx.LIST
                if n not in idx.ARRAYS
            ]
            + [self.index_limits()]
        )

    @staticmethod
    def index_limits():
        return "D11 (ix_topics), D15 (ix_authors): no index form, `json_each` over the array is a scan"

    def create_indexes(self, cx):
        for n, _, _ in idx.LIST:
            if n not in idx.ARRAYS:
                cx.execute(f"CREATE INDEX {n} ON works ({', '.join(self.index_columns(n))})")

    def load(self, data_dir, store):
        import sqlean as sqlite3  # the pinned SQLite, sqlite_pin.py

        os.makedirs(store, exist_ok=True)
        path = os.path.join(store, self.FILE)
        for suffix in ("", "-wal", "-shm"):
            if os.path.exists(path + suffix):
                os.remove(path + suffix)
        cx = sqlite3.connect(path, isolation_level=None, timeout=time_limits.QUERY_LIMIT_S)
        cx.execute("PRAGMA journal_mode=WAL")
        # The same `synchronous`, batch size and transaction size as the HumemDB load, so the SQLite row shows what HumemDB adds and not a setting (humemai/mmdbbench#880).
        cx.execute(f"PRAGMA synchronous={self.CLASS_SETTINGS[self.durability]['synchronous']}")
        t0, n = time.time(), 0
        memory_peak.stage("data")
        cx.execute("CREATE TABLE works (id TEXT PRIMARY KEY, doc TEXT NOT NULL)")

        def flush(rows):
            cx.execute("BEGIN")
            cx.executemany("INSERT INTO works VALUES (?, ?)", rows)
            cx.execute("COMMIT")

        batch = []
        for i, _, raw in data.iter_docs(self.load_files(data_dir)):
            batch.append((i, raw.decode("utf-8")))
            n += 1
            if len(batch) >= self.LOAD_BATCH:
                flush(batch)
                batch = []
        if batch:
            flush(batch)
        memory_peak.stage("index")
        self.create_indexes(cx)
        memory_peak.stage("finish")
        cx.execute("ANALYZE")
        cx.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        cx.close()
        return {
            "build_s": time.time() - t0,
            "rows": {"works": n},
            "store_apparent_bytes": os.path.getsize(path),
            "indexes": self.index_plan(),
            "ingest_path": f"batched `executemany` INSERT of {self.LOAD_BATCH} works, one transaction per batch (SQLite has no bulk-load tool), `synchronous={self.CLASS_SETTINGS[self.durability]['synchronous']}` (class `{self.durability}`), as the HumemDB load",
        }

    def d01(self, key):
        r = self.cx.execute("SELECT doc FROM works WHERE id = ?", (key,)).fetchone()
        return json.loads(r[0]) if r else None

    # the JSON text of a document or of a value is made inside the form (the clock), as the clients of the other engines encode inside their call; `prepare` only reshapes the pattern
    def prep_d13(self, prefix):
        return (prefix + "*",)

    def d02(self, doc):
        self.cx.execute("INSERT INTO works VALUES (?, ?)", (doc["id"], json.dumps(doc)))

    def d03(self, docs):
        self.cx.execute("BEGIN")
        try:
            self.cx.executemany("INSERT INTO works VALUES (?, ?)", [(d["id"], json.dumps(d)) for d in docs])
            self.cx.execute("COMMIT")
        except Exception:
            self.cx.execute("ROLLBACK")
            raise

    def d08(self, t, y):
        return [
            r[0]
            for r in self.cx.execute(
                f"SELECT id FROM works WHERE {self.j('$.type')} = ? AND {self.j('$.publication_year')} = ? "
                f"ORDER BY {self.j('$.cited_by_count')} DESC, id LIMIT 20",
                (t, y),
            )
        ]

    def d09(self, lo, hi):
        return [
            r[0]
            for r in self.cx.execute(
                f"SELECT id FROM works WHERE {self.j('$.cited_by_count')} >= ? AND {self.j('$.cited_by_count')} < ? ORDER BY id LIMIT 100",
                (lo, hi),
            )
        ]

    def d10(self, s, y):
        return [
            {"id": r[0], "oa_status": r[1], "cited_by_count": r[2]}
            for r in self.cx.execute(
                f"SELECT id, {self.j('$.open_access.oa_status')}, {self.j('$.cited_by_count')} FROM works "
                f"WHERE {self.j('$.open_access.oa_status')} = ? AND {self.j('$.publication_year')} >= ? ORDER BY id LIMIT 100",
                (s, y),
            )
        ]

    def d11(self, t):
        return [
            r[0]
            for r in self.cx.execute(
                "SELECT id FROM works WHERE EXISTS (SELECT 1 FROM json_each(works.doc, '$.topics') j WHERE json_extract(j.value, '$.id') = ?) "
                "ORDER BY id LIMIT 100",
                (t,),
            )
        ]

    def d12(self):
        return [
            {"type": r[0], "count": r[1], "sum": r[2], "avg": r[3]}
            for r in self.cx.execute(
                f"SELECT {self.j('$.type')} t, count(*), sum({self.j('$.cited_by_count')}), avg({self.j('$.cited_by_count')}) FROM works GROUP BY t ORDER BY t"
            )
        ]

    def d13(self, pattern):
        return [
            r[0]
            for r in self.cx.execute(
                f"SELECT id FROM works WHERE {self.j('$.ids.doi')} GLOB ? ORDER BY id LIMIT 100", (pattern,)
            )
        ]

    def d14(self):
        return [
            {"topic": r[0], "works": r[1], "citations": r[2]}
            for r in self.cx.execute(
                f"SELECT json_extract(j.value, '$.id') t, count(*) n, sum({self.j('$.cited_by_count')}) "
                "FROM works, json_each(works.doc, '$.topics') j GROUP BY t ORDER BY n DESC, t LIMIT 20"
            )
        ]

    def d15(self, country):
        return [
            r[0]
            for r in self.cx.execute(
                "SELECT id FROM works WHERE EXISTS (SELECT 1 FROM json_each(works.doc, '$.authorships') a "
                "WHERE json_extract(a.value, '$.is_corresponding') = 1 AND EXISTS (SELECT 1 FROM json_each(a.value, '$.countries') c WHERE c.value = ?)) "
                "ORDER BY id LIMIT 100",
                (country,),
            )
        ]

    def d16(self, year):
        return [
            {"type": r[0], "count": r[1]}
            for r in self.cx.execute(
                "WITH cited AS (SELECT DISTINCT r.value AS id FROM works, json_each(works.doc, '$.referenced_works') r "
                f"WHERE {self.j('$.publication_year')} = ?) "
                "SELECT json_extract(c.doc, '$.type') t, count(*) n FROM cited JOIN works c ON c.id = cited.id GROUP BY t ORDER BY n DESC, t",
                (year,),
            )
        ]

    def d17(self):
        source = self.j("$.primary_location.source.id")
        return [
            {"type": r[0], "sources": r[1]}
            for r in self.cx.execute(
                f"SELECT {self.j('$.type')} t, count(DISTINCT {source}) n FROM works WHERE {source} IS NOT NULL GROUP BY t ORDER BY n DESC, t"
            )
        ]

    def d18(self, lo, hi):
        date = self.j("$.publication_date")
        return [
            {"month": r[0], "type": r[1], "count": r[2]}
            for r in self.cx.execute(
                f"SELECT substr({date}, 1, 7) m, {self.j('$.type')} t, count(*) n FROM works "
                f"WHERE {date} >= ? AND {date} < ? GROUP BY m, t ORDER BY m, n DESC, t",
                (lo, hi),
            )
        ]

    def d19(self, s, y):
        return self.cx.execute(
            f"SELECT count(*) FROM works WHERE {self.j('$.open_access.oa_status')} = ? AND {self.j('$.publication_year')} >= ?",
            (s, y),
        ).fetchone()[0]

    def d04a(self, key, status, cbc):
        self.cx.execute(
            "UPDATE works SET doc = json_set(doc, '$.open_access.oa_status', ?, '$.cited_by_count', ?) WHERE id = ?",
            (status, cbc, key),
        )

    def d04b(self, key, i, value):
        self.cx.execute(
            f"UPDATE works SET doc = json_set(doc, '$.authorships[{int(i)}].is_corresponding', json(?)) WHERE id = ?",
            ("true" if value else "false", key),
        )

    def d05(self, key, keyword):
        self.cx.execute(
            f"UPDATE works SET doc = json_set(json_insert(doc, '$.keywords[#]', json(?)), '$.cited_by_count', {self.j('$.cited_by_count')} + 1) WHERE id = ?",
            (json.dumps(keyword), key),
        )

    def d06(self, key, cbc, t):
        self.cx.execute(
            "INSERT INTO works VALUES (?, json_object('id', ?, 'cited_by_count', ?, 'type', ?)) "
            "ON CONFLICT (id) DO UPDATE SET doc = json_set(doc, '$.cited_by_count', ?, '$.type', ?)",
            (key, key, cbc, t, cbc, t),
        )

    def d07a(self, y, t, c):
        return self.cx.execute(
            f"DELETE FROM works WHERE {self.j('$.publication_year')} = ? AND {self.j('$.type')} = ? AND {self.j('$.cited_by_count')} >= ?",
            (y, t, c),
        ).rowcount

    def d07b(self, key):
        return self.cx.execute("DELETE FROM works WHERE id = ?", (key,)).rowcount

    def d20(self, y, t, c, status):
        return self.cx.execute(
            f"UPDATE works SET doc = json_set(doc, '$.open_access.oa_status', ?) WHERE {self.j('$.publication_year')} = ? "
            f"AND {self.j('$.type')} = ? AND {self.j('$.cited_by_count')} >= ?",
            (status, y, t, c),
        ).rowcount

    def d21(self, key, doc):
        self.cx.execute(
            "INSERT INTO works VALUES (?, ?) ON CONFLICT (id) DO UPDATE SET doc = excluded.doc", (key, json.dumps(doc))
        )

    def replace_doc(self, key, doc):
        self.cx.execute("UPDATE works SET doc = ? WHERE id = ?", (json.dumps(doc), key))

    def cap_nested_distinct(self, doc):
        n = len(self.cx.execute(f"SELECT DISTINCT {self.j('$.open_access.oa_status')} FROM works").fetchall())
        if not n:
            raise RuntimeError("no value")
        return "SELECT DISTINCT json_extract(doc, '$.open_access.oa_status') FROM works"


# ---------------------------------------------------------------- DuckDB


# ---------------------------------------------------------------- PostgreSQL (container, jsonb)


class DocPostgres(DocBase, tl.PostgresEngine):
    name = "postgresql"
    DBNAME = "works"
    SCAN_CELLS = set()
    REPLACE_STMT = "UPDATE works SET doc = %s::jsonb WHERE id = %s"
    CBC = "((doc->>'cited_by_count')::bigint)"
    YEAR = "((doc->>'publication_year')::int)"

    # the expression of each field of the lane's index list (document_indexes.py); `id` is the column
    EXPR = {
        "type": "(doc->>'type')",
        "publication_year": YEAR,
        "cited_by_count": CBC,
        "open_access.oa_status": "(doc->'open_access'->>'oa_status')",
        "ids.doi": "(doc->'ids'->>'doi') text_pattern_ops",  # an anchored LIKE needs the pattern operator class
        "publication_date": "(doc->>'publication_date')",
        "id": "id",
    }

    def index_columns(self, name):
        return [self.EXPR[f] + (" DESC" if f in idx.DESC.get(name, ()) else "") for f in idx.fields(name)]

    def index_plan(self):
        return (
            ["works(id) primary key"]
            + [f"btree {n}({', '.join(self.index_columns(n))}): {q}" for n, _, q in idx.LIST if n not in idx.ARRAYS]
            + [self.index_limits()]
        )

    @staticmethod
    def index_limits():
        return "D15 (ix_authors): GIN ((doc->'authorships') jsonb_path_ops); D11 (ix_topics): GIN ((doc->'topics') jsonb_path_ops) on the array alone; a GIN index cannot hold `id` (it would need the btree_gin extension, which the image of the lane does not load), so the sort by id is a sort of the matches"

    def load_rows(self, cx, rows):
        """The table, the COPY of `(id, JSON text)` rows, the indexes and the finish of a load on an open connection. Return the number of rows."""
        cx.execute("CREATE TABLE works (id text PRIMARY KEY, doc jsonb NOT NULL)")
        n = 0
        with cx.cursor() as cur, cur.copy("COPY works (id, doc) FROM STDIN") as cp:
            for row in rows:
                cp.write_row(row)
                n += 1
        memory_peak.stage("index")
        for name, _, _ in idx.LIST:
            if name not in idx.ARRAYS:
                cx.execute(f"CREATE INDEX {name} ON works ({', '.join(self.index_columns(name))})")
        cx.execute("CREATE INDEX ix_topics ON works USING gin ((doc->'topics') jsonb_path_ops)")
        cx.execute("CREATE INDEX ix_authors ON works USING gin ((doc->'authorships') jsonb_path_ops)")
        memory_peak.stage("finish")
        self.finish_load(cx)  # VACUUM (ANALYZE) and a checkpoint, inside the load time (humemai/mmdbbench#880)
        return n

    def load(self, data_dir, store):
        os.makedirs(store, exist_ok=True)
        vol = f"tl_pg_golden_{tl.uuid.uuid4().hex[:8]}"
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, vol)
        t0 = time.time()
        memory_peak.stage("data")
        cx = self._start(vol, None)
        cx.execute(f"CREATE DATABASE {self.DBNAME}")
        cx.close()
        cx = self.psycopg.connect(
            host="127.0.0.1", port=self.port, user="postgres", password="bench", dbname=self.DBNAME, autocommit=True
        )
        n = self.load_rows(cx, ((i, raw.decode("utf-8")) for i, _, raw in data.iter_docs(self.load_files(data_dir))))
        memory_peak.stage("check")
        cx.close()
        tl._sh("docker", "stop", "-t", "120", self.cname)
        tl.remove_container(self.cname, check=True)
        with open(os.path.join(store, "store.json"), "w") as fh:
            json.dump({"volume": vol, "image": tl.PG_IMAGE}, fh)
        return {
            "build_s": time.time() - t0,
            "rows": {"works": n},
            "volume": vol,
            "indexes": self.index_plan(),
            "ingest_path": "`COPY FROM STDIN` (PostgreSQL's documented bulk-load path), then `VACUUM (ANALYZE)` inside the load time",
        }

    def d01(self, key):
        r = self.cx.execute("SELECT doc FROM works WHERE id = %s", (key,)).fetchone()
        return r[0] if r else None

    # the JSON texts are made inside the forms (the clock); `prepare` only reshapes the pattern
    def prep_d13(self, prefix):
        return (prefix.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%",)

    def d02(self, doc):
        self.cx.execute("INSERT INTO works VALUES (%s, %s::jsonb)", (doc["id"], json.dumps(doc)))

    def d03(self, docs):
        with self.cx.transaction(), self.cx.cursor() as cur:
            cur.executemany("INSERT INTO works VALUES (%s, %s::jsonb)", [(d["id"], json.dumps(d)) for d in docs])

    def d08(self, t, y):
        return [
            r[0]
            for r in self.cx.execute(
                f"SELECT id FROM works WHERE doc->>'type' = %s AND {self.YEAR} = %s ORDER BY {self.CBC} DESC, id LIMIT 20",
                (t, y),
            ).fetchall()
        ]

    def d09(self, lo, hi):
        return [
            r[0]
            for r in self.cx.execute(
                f"SELECT id FROM works WHERE {self.CBC} >= %s AND {self.CBC} < %s ORDER BY id LIMIT 100", (lo, hi)
            ).fetchall()
        ]

    def d10(self, s, y):
        return [
            {"id": r[0], "oa_status": r[1], "cited_by_count": r[2]}
            for r in self.cx.execute(
                f"SELECT id, doc->'open_access'->>'oa_status', {self.CBC} FROM works WHERE doc->'open_access'->>'oa_status' = %s AND {self.YEAR} >= %s ORDER BY id LIMIT 100",
                (s, y),
            ).fetchall()
        ]

    def d11(self, topic_id):
        return [
            r[0]
            for r in self.cx.execute(
                "SELECT id FROM works WHERE doc->'topics' @> %s::jsonb ORDER BY id LIMIT 100",
                (json.dumps([{"id": topic_id}]),),
            ).fetchall()
        ]

    def d12(self):
        return [
            {"type": r[0], "count": int(r[1]), "sum": int(r[2]), "avg": float(r[3])}
            for r in self.cx.execute(
                f"SELECT doc->>'type' t, count(*), sum({self.CBC}), avg({self.CBC}) FROM works GROUP BY t ORDER BY t"
            ).fetchall()
        ]

    def d13(self, pattern):
        return [
            r[0]
            for r in self.cx.execute(
                "SELECT id FROM works WHERE doc->'ids'->>'doi' LIKE %s ORDER BY id LIMIT 100", (pattern,)
            ).fetchall()
        ]

    def d14(self):
        return [
            {"topic": r[0], "works": int(r[1]), "citations": int(r[2])}
            for r in self.cx.execute(
                f"SELECT (j.t->>'id') COLLATE \"C\" AS t, count(*) AS n, sum({self.CBC}) FROM works, jsonb_array_elements(CASE WHEN jsonb_typeof(doc->'topics') = 'array' THEN doc->'topics' ELSE '[]' END) AS j(t) "
                "GROUP BY 1 ORDER BY n DESC, t LIMIT 20"
            ).fetchall()
        ]

    def d15(self, country):
        # jsonb containment of a one-element array: both conditions have to hold in one element
        return [
            r[0]
            for r in self.cx.execute(
                "SELECT id FROM works WHERE doc->'authorships' @> %s::jsonb ORDER BY id LIMIT 100",
                (json.dumps([{"is_corresponding": True, "countries": [country]}]),),
            ).fetchall()
        ]

    def d16(self, year):
        return [
            {"type": r[0], "count": int(r[1])}
            for r in self.cx.execute(
                "WITH cited AS (SELECT DISTINCT r.id FROM works, jsonb_array_elements_text(CASE WHEN jsonb_typeof(doc->'referenced_works') = 'array' THEN doc->'referenced_works' ELSE '[]' END) AS r(id) "
                f"WHERE {self.YEAR} = %s) "
                "SELECT (c.doc->>'type') COLLATE \"C\" AS t, count(*) AS n FROM cited JOIN works c ON c.id = cited.id "
                "GROUP BY 1 ORDER BY n DESC, t",
                (year,),
            ).fetchall()
        ]

    def d17(self):
        source = "(doc->'primary_location'->'source'->>'id')"
        return [
            {"type": r[0], "sources": int(r[1])}
            for r in self.cx.execute(
                f"SELECT (doc->>'type') COLLATE \"C\" AS t, count(DISTINCT {source}) AS n FROM works WHERE {source} IS NOT NULL "
                "GROUP BY 1 ORDER BY n DESC, t"
            ).fetchall()
        ]

    def d18(self, lo, hi):
        date = "(doc->>'publication_date')"
        return [
            {"month": r[0], "type": r[1], "count": int(r[2])}
            for r in self.cx.execute(
                f"SELECT left({date}, 7) AS m, (doc->>'type') COLLATE \"C\" AS t, count(*) AS n FROM works "
                f"WHERE {date} >= %s AND {date} < %s GROUP BY 1, 2 ORDER BY m, n DESC, t",
                (lo, hi),
            ).fetchall()
        ]

    def d19(self, s, y):
        return self.cx.execute(
            f"SELECT count(*) FROM works WHERE doc->'open_access'->>'oa_status' = %s AND {self.YEAR} >= %s", (s, y)
        ).fetchone()[0]

    def d04a(self, key, status, cbc):
        self.cx.execute(
            "UPDATE works SET doc = jsonb_set(jsonb_set(doc, '{open_access,oa_status}', %s::jsonb), '{cited_by_count}', %s::jsonb) WHERE id = %s",
            (json.dumps(status), json.dumps(cbc), key),
        )

    def d04b(self, key, i, value):
        self.cx.execute(
            f"UPDATE works SET doc = jsonb_set(doc, '{{authorships,{int(i)},is_corresponding}}', %s::jsonb) WHERE id = %s",
            (json.dumps(value), key),
        )

    def d05(self, key, keyword):
        self.cx.execute(
            "UPDATE works SET doc = jsonb_set(jsonb_set(doc, '{keywords}', (doc->'keywords') || %s::jsonb), '{cited_by_count}', to_jsonb(((doc->>'cited_by_count')::bigint) + 1)) "
            "WHERE id = %s",
            (json.dumps([keyword]), key),
        )

    def d06(self, key, cbc, t):
        self.cx.execute(
            "INSERT INTO works VALUES (%s, jsonb_build_object('id', %s::text, 'cited_by_count', %s::bigint, 'type', %s::text)) "
            "ON CONFLICT (id) DO UPDATE SET doc = works.doc || %s::jsonb",
            (key, key, cbc, t, json.dumps({"cited_by_count": cbc, "type": t})),
        )

    def d07a(self, y, t, c):
        return self.cx.execute(
            f"DELETE FROM works WHERE {self.YEAR} = %s AND doc->>'type' = %s AND {self.CBC} >= %s", (y, t, c)
        ).rowcount

    def d07b(self, key):
        return self.cx.execute("DELETE FROM works WHERE id = %s", (key,)).rowcount

    def d20(self, y, t, c, status):
        return self.cx.execute(
            f"UPDATE works SET doc = jsonb_set(doc, '{{open_access,oa_status}}', %s::jsonb) WHERE {self.YEAR} = %s "
            f"AND doc->>'type' = %s AND {self.CBC} >= %s",
            (json.dumps(status), y, t, c),
        ).rowcount

    def d21(self, key, doc):
        self.cx.execute(
            "INSERT INTO works VALUES (%s, %s::jsonb) ON CONFLICT (id) DO UPDATE SET doc = excluded.doc",
            (key, json.dumps(doc)),
        )

    def replace_doc(self, key, doc):
        self.cx.execute("UPDATE works SET doc = %s::jsonb WHERE id = %s", (json.dumps(doc), key))

    def cap_nested_distinct(self, doc):
        if not self.cx.execute("SELECT DISTINCT doc->'open_access'->>'oa_status' FROM works").fetchall():
            raise RuntimeError("no value")
        return "SELECT DISTINCT doc->'open_access'->>'oa_status' FROM works"


# ---------------------------------------------------------------- ArcadeDB embedded (document type)


# The bodies of the D05 and D06 rewrites, run by `DocArcade._script`.
D05_SCRIPT = """LET w = SELECT keywords, cited_by_count FROM Work WHERE id = :k;
UPDATE Work SET keywords = $w[0].keywords || :kw, cited_by_count = ifnull($w[0].cited_by_count, 0) + 1 WHERE id = :k;"""
D06_SCRIPT = """LET w = SELECT id FROM Work WHERE id = :k;
IF ($w.size() > 0) {
UPDATE Work SET cited_by_count = :c, type = :t WHERE id = :k;
} ELSE {
INSERT INTO Work CONTENT :d;
}"""


class DocArcade(DocBase, arc.ArcadeEngine):
    name = "arcadedb_embedded"
    OWN_JOB = True  # an adapter smoke job of its own (adapter_ci.served_engines)
    EXTRA_DEPS = [
        "arcadedb-jvm==26.12.1.post1"
    ]  # the Java engine through JPype, the package of the embedded class it builds on
    JAVA = "21"
    TABLE = "Work"
    SCAN_CELLS = {"D11", "D13", "D15"}  # D10 reads its year range from ix_year
    REPLACE_STMT = "UPDATE Work CONTENT :d WHERE id = :k"
    FORMS = {"D04b": ["d04b", "d04b_rewrite"], "D05": ["d05", "d05_rewrite"], "D06": ["d06", "d06_rewrite"]}

    # the entries of the lane's index list (document_indexes.py) that this engine can build: properties of the document type. `id` is a property too, so it ends the entry.
    INDEX_NAMES = ("ix_ty", "ix_cbc", "ix_year", "ix_date")

    def index_plan(self):
        return (
            ["Work.id unique"]
            + [f"Work({', '.join(idx.fields(n))}) notunique: {q}" for n, _, q in idx.LIST if n in self.INDEX_NAMES]
            + [self.index_limits()]
        )

    @staticmethod
    def index_limits():
        return "ix_oa (open_access.oa_status), ix_doi (ids.doi) and ix_topics (topics[*].id), ix_authors: no index on a nested path or on an array of maps on this build (design 6.3), so D11, D13, and D15 are scans, and D10 reads only its year range from ix_year"

    def create_indexes(self, run):
        run("CREATE INDEX ON Work (id) UNIQUE")
        for n, fields, _ in idx.LIST:
            if n in self.INDEX_NAMES:
                run(f"CREATE INDEX ON Work ({', '.join(fields)}) NOTUNIQUE")

    def load(self, data_dir, store):
        arcadedb = self._lib()
        os.makedirs(store, exist_ok=True)
        path = os.path.join(store, "db")
        shutil.rmtree(path, ignore_errors=True)
        db = arcadedb.create_database(path, **self._kw())
        t0 = time.time()
        memory_peak.stage("data")
        n = self.load_documents(db, (d for _, d, _ in data.iter_docs(self.load_files(data_dir))))
        db.close()
        return {
            "build_s": time.time() - t0,
            "rows": {"works": n},
            "indexes": self.index_plan(),
            "ingest_path": f"`insert_many(parallel=True)` batches of 2,000 (the engine's batch insert API), `txWalFlush={self.CLASS_SETTINGS[self.durability]['txWalFlush']}` (class `{self.durability}`) set explicitly",
        }

    def load_documents(self, db, works):
        """The type, the works and the indexes in an open database. Return the number of works."""
        n = 0
        db.command("sql", "CREATE DOCUMENT TYPE Work")
        for prop, kind in (
            ("id", "STRING"),
            ("type", "STRING"),
            ("publication_year", "LONG"),
            ("cited_by_count", "LONG"),
            ("publication_date", "STRING"),
        ):
            db.command("sql", f"CREATE PROPERTY Work.{prop} {kind}")
        batch = []
        for d in works:
            batch.append(d)
            n += 1
            if len(batch) >= 2000:
                db.insert_many("Work", batch, parallel=True)
                batch = []
        if batch:
            db.insert_many("Work", batch, parallel=True)
        stored = int(
            memory_peak.aside("check", lambda: db.query("sql", "SELECT count(*) AS n FROM Work").to_list())[0]["n"]
        )
        if stored != n:
            raise SystemExit(f"stored {stored} of {n} works, the load lost records")
        memory_peak.stage("index")
        self.create_indexes(lambda sql: db.command("sql", sql))
        return n

    def present_ids(self, ids):
        out = []
        for i in range(0, len(ids), IDS_CHUNK):
            part = ids[i : i + IDS_CHUNK]
            out += [r["id"] for r in self.db.query("sql", "SELECT id FROM Work WHERE id IN ?", [part]).to_list()]
        return out

    def count(self):
        return int(self.db.query("sql", "SELECT count(*) AS n FROM Work").to_list()[0]["n"])

    def _rows(self, sql, *p):
        return self.db.query("sql", sql, *p).to_list()

    def _run(self, sql, *p):
        r = self.db.command("sql", sql, *p)
        return r.to_list() if hasattr(r, "to_list") else []

    def _begin(self, isolation):
        self.db.command("sql", f"BEGIN ISOLATION {isolation}")

    @contextmanager
    def _txn(self, isolation=None):
        if isolation:
            self._begin(isolation)
        else:
            self.db.begin()
        try:
            yield
            self.db.commit()
        except Exception as exc:
            try:
                self.db.rollback()
            except Exception as cleanup:  # the first error names the outcome (a conflict, a timeout)
                exc.add_note(f"the abort failed too: {cleanup}")
            raise

    def _cmd(self, sql, *p):
        """One statement in its own transaction (a command needs one); returns the result rows."""
        with self._txn():
            return self._run(sql, *p)

    def d01(self, key):
        r = self._rows("SELECT FROM Work WHERE id = ?", key)
        return (
            r[0] if r else None
        )  # the row as it came; the lane's comparison drops the engine's own fields and the nulls after the clock

    # The document goes in as a parameter (`CONTENT :d`), not as text in the statement: one parse for every insert, as every other engine's parameter form (humemai/mmdbbench#880).
    def d02(self, doc):
        self._cmd("INSERT INTO Work CONTENT :d", {"d": doc})

    def d03(self, docs):
        """The engine's batch form, one call: `insert_many` of the embedded package commits the whole batch as one transaction (`commit_every` is its size)."""
        self.db.insert_many("Work", docs, commit_every=len(docs))

    def d08(self, t, y):
        return [
            r["id"]
            for r in self._rows(
                "SELECT id FROM Work WHERE type = ? AND publication_year = ? ORDER BY cited_by_count DESC, id LIMIT 20",
                t,
                y,
            )
        ]

    def d09(self, lo, hi):
        return [
            r["id"]
            for r in self._rows(
                "SELECT id FROM Work WHERE cited_by_count >= ? AND cited_by_count < ? ORDER BY id LIMIT 100", lo, hi
            )
        ]

    def d10(self, s, y):
        return [
            {"id": r["id"], "oa_status": r["oa_status"], "cited_by_count": r["cited_by_count"]}
            for r in self._rows(
                "SELECT id, open_access.oa_status AS oa_status, cited_by_count FROM Work WHERE open_access.oa_status = ? AND publication_year >= ? ORDER BY id LIMIT 100",
                s,
                y,
            )
        ]

    def d11(self, t):
        return [
            r["id"] for r in self._rows("SELECT id FROM Work WHERE topics CONTAINS (id = ?) ORDER BY id LIMIT 100", t)
        ]

    def d12(self):
        return [
            {"type": r["type"], "count": int(r["c"]), "sum": int(r["s"]), "avg": float(r["a"])}
            for r in self._rows(
                # the order is taken outside the grouping: with both in one SELECT, ArcadeDB walks the whole index on `type` and scans as well
                "SELECT type, c, s, a FROM (SELECT type, count(*) AS c, sum(cited_by_count) AS s, avg(cited_by_count) AS a FROM Work GROUP BY type) ORDER BY type"
            )
        ]

    def d13(self, prefix):
        esc = prefix.replace("%", "\\%").replace("_", "\\_")
        return [
            r["id"] for r in self._rows("SELECT id FROM Work WHERE ids.doi LIKE ? ORDER BY id LIMIT 100", esc + "%")
        ]

    def d14(self):
        # UNWIND gives a null row for an empty or absent array, so those works are filtered out before it
        return [
            {"topic": r["topic"], "works": int(r["n"]), "citations": int(r["s"])}
            for r in self._rows(
                "SELECT topic, count(*) AS n, sum(c) AS s FROM (SELECT topics.id AS topic, cited_by_count AS c FROM Work "
                "WHERE topics.size() > 0 UNWIND topic) GROUP BY topic ORDER BY n DESC, topic LIMIT 20"
            )
        ]

    def d15(self, country):
        return [
            r["id"]
            for r in self._rows(
                "SELECT id FROM Work WHERE authorships CONTAINS (is_corresponding = true AND countries CONTAINS ?) ORDER BY id LIMIT 100",
                country,
            )
        ]

    def d16(self, year):
        # no ad hoc join (design 6.2): the references are a sub-select, matched on the unique index of `id`
        return [
            {"type": r["type"], "count": int(r["n"])}
            for r in self._rows(
                "SELECT type, count(*) AS n FROM Work WHERE id IN (SELECT r FROM (SELECT referenced_works AS r FROM Work "
                "WHERE publication_year = ? AND referenced_works.size() > 0 UNWIND r)) GROUP BY type ORDER BY n DESC, type",
                year,
            )
        ]

    def d17(self):
        return [
            {"type": r["type"], "sources": int(r["n"])}
            for r in self._rows(
                "SELECT type, count(*) AS n FROM (SELECT DISTINCT type, primary_location.source.id AS s FROM Work "
                "WHERE primary_location.source.id IS NOT NULL) GROUP BY type ORDER BY n DESC, type"
            )
        ]

    def d18(self, lo, hi):
        return [
            {"month": r["m"], "type": r["type"], "count": int(r["n"])}
            for r in self._rows(
                "SELECT publication_date.substring(0,7) AS m, type, count(*) AS n FROM Work "
                "WHERE publication_date >= ? AND publication_date < ? GROUP BY m, type ORDER BY m, n DESC, type",
                lo,
                hi,
            )
        ]

    def d19(self, s, y):
        sql = "SELECT count(*) AS n FROM Work WHERE open_access.oa_status = ? AND publication_year >= ?"
        return int(self._rows(sql, s, y)[0]["n"])

    def d04a(self, key, status, cbc):
        self._cmd("UPDATE Work SET open_access.oa_status = ?, cited_by_count = ? WHERE id = ?", status, cbc, key)

    def d04b(self, key, i, value):
        self._cmd(f"UPDATE Work SET authorships[{int(i)}].is_corresponding = ? WHERE id = ?", value, key)

    # A rewrite reads and writes in one transaction (`_txn` around `_run`, never `_cmd`, which opens its own). At the default
    # isolation, READ_COMMITTED, the update loads the record afresh and overwrites a commit made after the read. At
    # REPEATABLE_READ the page stays as it was read, so the commit fails with a ConcurrentModificationException.
    def d04b_rewrite(self, key, i, value):
        with self._txn("REPEATABLE_READ"):
            a = self.d01(key)["authorships"]
            a[int(i)]["is_corresponding"] = value
            self._run("UPDATE Work SET authorships = ? WHERE id = ?", a, key)

    def d05(self, key, keyword):
        self._cmd(
            "UPDATE Work SET cited_by_count = cited_by_count + 1, keywords = keywords + ? WHERE id = ?", [keyword], key
        )

    def _script(self, body, params):
        """A rewrite that needs no client code between its read and its write: one request, one REPEATABLE_READ transaction."""
        try:
            self.db.command("sqlscript", f"BEGIN ISOLATION REPEATABLE_READ;\n{body}\nCOMMIT;", params)
        except Exception as exc:
            try:
                self.db.rollback()  # the embedded package keeps a failed script's transaction open
            except Exception as cleanup:
                exc.add_note(f"the abort failed too: {cleanup}")
            raise

    def d05_rewrite(self, key, keyword):
        self._script(D05_SCRIPT, {"k": key, "kw": [keyword]})

    def d06(self, key, cbc, t):
        self._cmd("UPDATE Work SET cited_by_count = ?, type = ? UPSERT WHERE id = ?", cbc, t, key)

    def d06_rewrite(self, key, cbc, t):
        doc = {"id": key, "cited_by_count": cbc, "type": t}
        self._script(D06_SCRIPT, {"k": key, "c": cbc, "t": t, "d": doc})

    def d07a(self, y, t, c):
        r = self._cmd("DELETE FROM Work WHERE publication_year = ? AND type = ? AND cited_by_count >= ?", y, t, c)
        return int(next(iter(r[0].values()))) if r else 0

    def d07b(self, key):
        r = self._cmd("DELETE FROM Work WHERE id = ?", key)
        return int(next(iter(r[0].values()))) if r else 0

    def d20(self, y, t, c, status):
        sql = (
            "UPDATE Work SET open_access.oa_status = ? WHERE publication_year = ? AND type = ? AND cited_by_count >= ?"
        )
        r = self._cmd(sql, status, y, t, c)
        return int(next(iter(r[0].values()))) if r else 0

    def d21(self, key, doc):
        self._cmd("UPDATE Work CONTENT :d UPSERT WHERE id = :k", {"d": doc, "k": key})

    def replace_doc(self, key, doc):
        self._cmd("UPDATE Work CONTENT :d WHERE id = :k", {"d": doc, "k": key})

    def cap_join_like(self, doc):
        """ArcadeDB's SQL has no ad hoc `JOIN ... ON` (design 6.2). The join of the lane's check, 100 works each matched to the work of the same `id`, is a correlated sub-select on the
        unique index of `id`: a nested loop that reads one index entry per outer work (`EXPLAIN` shows `FETCH FROM INDEX`), counted by the database. The check is the one of the other classes:
        all 100 must match."""
        sql = "SELECT sum((SELECT count(*) AS m FROM Work WHERE id = $parent.$current.id)[0].m) AS n FROM (SELECT id FROM Work LIMIT 100)"
        n = int(next(iter(self._rows(sql)[0].values())))
        if n != 100:
            raise RuntimeError(f"the join matched {n} of 100 works")
        return sql

    def cap_txn_rollback(self, doc):
        n = self.count()
        self.db.begin()
        self.db.command("sql", "DELETE FROM Work WHERE id = ?", doc["id"])
        self.db.rollback()
        if self.count() != n:
            raise RuntimeError("the delete survived the rollback")
        return "begin(); DELETE FROM Work WHERE id = ?; rollback(); the work is still there"

    def cap_nested_distinct(self, doc):
        if not self._rows("SELECT DISTINCT(open_access.oa_status) AS s FROM Work"):
            raise RuntimeError("no value")
        return "SELECT DISTINCT(open_access.oa_status) FROM Work"


# ---------------------------------------------------------------- stubs


class StubEngine(tl.Engine):
    """An engine of the design's roster whose class is not written yet. Every cell ends `not run` with this reason (a result, not a missing row)."""

    STUB = True
    reason = "the engine class is a stub: not implemented in this harness"
    FORMS, SCAN_CELLS = {}, set()

    def load(self, data_dir, store):
        raise NotImplementedError(self.reason)

    open = load


def _stub(name, klass):
    return type("Stub_" + name, (StubEngine,), {"name": name, "klass": klass})


from document_engine_arangodb import DocArango  # noqa: E402  (its own file: the engine classes that are not table-lane engines live beside it)
from document_engine_mongodb import DocMongoDB  # noqa: E402  (the same; it takes DocBase from this module, so it is imported here)
from document_engine_elasticsearch import DocElasticsearch  # noqa: E402

ENGINES = {c.name: c for c in (DocSQLite, DocPostgres, DocArcade, DocArango, DocMongoDB, DocElasticsearch)}
STUBS = {
    n: _stub(n, k)
    for n, k in (
        ("mongodb", "served"),
        ("surrealdb", "served"),
        ("arangodb", "served"),
        ("couchbase", "served"),
        ("elasticsearch", "served"),
    )
    if n not in ENGINES
}

# An engine class in its own file registers itself here (and replaces its stub of the same name).
__import__("document_engine_surrealdb")
__import__("document_engine_humemdb")
__import__(
    "document_engine_arcadedb_server"
)  # ArcadeDB server, and the native builds of the ArcadeDB classes (humemai/mmdbbench#788)
