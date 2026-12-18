"""Engines of the document lanes. The four that run here reuse the table lanes' engine classes (container, clone per run, cpuset, settings read-back,
durability class) and only change what they store and how they answer the thirteen queries:

  sqlite, duckdb, postgresql   documents as a JSON column (`works(id, doc)`), the JSON functions of the engine; baselines by design (3.3)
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

HERE = os.path.dirname(os.path.abspath(__file__))
TL = os.path.join(os.path.dirname(HERE), "table_lanes")
if TL not in sys.path:
    sys.path.insert(0, TL)

import document_data as data  # noqa: E402
import table_engines as tl  # noqa: E402

IDS_CHUNK = 500


class DocBase:
    """What the four engines share: the work table's name, bulk reading of the load files, the count and the presence of ids."""

    FORMS = {}  # workload -> [method names in the order tried]; default [workload.lower()]
    SCAN_CELLS = set()  # cells that run as a scan on this engine (no index form for the predicate)
    TABLE = "works"

    def load_files(self, root):
        return data.files_of(root, "load")

    def index_plan(self):
        return []

    def present_ids(self, ids):
        out = []
        for i in range(0, len(ids), IDS_CHUNK):
            part = ids[i : i + IDS_CHUNK]
            out += [
                r[0]
                for r in self.fetch(
                    f"SELECT id FROM {self.TABLE} WHERE id IN ({', '.join([self.ph] * len(part))})", tuple(part)
                )
            ]
        return out

    def count(self):
        return int(self.fetch(f"SELECT count(*) FROM {self.TABLE}")[0][0])

    def cap_time_to_live(self, doc):
        raise NotImplementedError(
            "no built-in expiry (design 6.3, a run of a 20,000-work study on the pinned versions)"
        )

    def cap_text_search(self, doc):
        raise NotImplementedError("not run: built-in text search belongs to the text lane (design 3.4)")

    def cap_join_like(self, doc):
        self.query(f"SELECT count(*) FROM {self.TABLE} a JOIN {self.TABLE} b ON a.id = b.id")
        return f"SELECT count(*) FROM {self.TABLE} a JOIN {self.TABLE} b ON a.id = b.id"

    def cap_txn_rollback(self, doc):
        n = self.count()
        self.begin()
        self.exec(f"DELETE FROM {self.TABLE} WHERE id = {self.ph}", (doc["id"],))
        self.exec("ROLLBACK")
        if self.count() != n:
            raise RuntimeError("the delete survived the rollback")
        return "BEGIN; DELETE ...; ROLLBACK; the work is still there"

    def cap_replace_document(self, doc):
        new = dict(doc, title="replaced")
        self.replace_doc(doc["id"], new)
        if not data.equal(self.d01(doc["id"]), new):
            raise RuntimeError("the replaced work differs from the input")
        return self.REPLACE_STMT


# ---------------------------------------------------------------- SQLite


class DocSQLite(DocBase, tl.SQLiteEngine):
    name = "sqlite"
    FILE = "works.sqlite"
    SCAN_CELLS = {"D11"}
    REPLACE_STMT = "UPDATE works SET doc = ? WHERE id = ?"
    FORMS = {}

    def j(self, path):
        return f"json_extract(doc, '{path}')"

    def index_plan(self):
        return [
            "works(id) primary key",
            "works(type, publication_year, cited_by_count) expression index",
            "works(cited_by_count) expression index",
            "works(open_access.oa_status, publication_year) expression index",
            "works(ids.doi) expression index",
            "D11: no index form (scan)",
        ]

    def load(self, data_dir, store):
        import sqlean as sqlite3  # the pinned SQLite, sqlite_pin.py

        os.makedirs(store, exist_ok=True)
        path = os.path.join(store, self.FILE)
        for suffix in ("", "-wal", "-shm"):
            if os.path.exists(path + suffix):
                os.remove(path + suffix)
        cx = sqlite3.connect(path, isolation_level=None)
        cx.execute("PRAGMA journal_mode=WAL")
        cx.execute("PRAGMA synchronous=OFF")
        t0, n = time.time(), 0
        cx.execute("CREATE TABLE works (id TEXT PRIMARY KEY, doc TEXT NOT NULL)")
        cx.execute("BEGIN")
        batch = []
        for i, _, raw in data.iter_docs(self.load_files(data_dir)):
            batch.append((i, raw.decode("utf-8")))
            n += 1
            if len(batch) >= 5000:
                cx.executemany("INSERT INTO works VALUES (?, ?)", batch)
                batch = []
        if batch:
            cx.executemany("INSERT INTO works VALUES (?, ?)", batch)
        cx.execute("COMMIT")

        def j(p):
            return f"json_extract(doc, '{p}')"

        cx.execute(f"CREATE INDEX ix_ty ON works ({j('$.type')}, {j('$.publication_year')}, {j('$.cited_by_count')})")
        cx.execute(f"CREATE INDEX ix_cbc ON works ({j('$.cited_by_count')})")
        cx.execute(f"CREATE INDEX ix_oa ON works ({j('$.open_access.oa_status')}, {j('$.publication_year')})")
        cx.execute(f"CREATE INDEX ix_doi ON works ({j('$.ids.doi')})")
        cx.execute("ANALYZE")
        cx.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        cx.close()
        return {
            "build_s": time.time() - t0,
            "rows": {"works": n},
            "store_bytes": os.path.getsize(path),
            "indexes": self.index_plan(),
            "ingest_path": "batched `executemany` INSERT, one transaction (SQLite has no bulk-load tool), `synchronous=OFF` for the load",
        }

    def d01(self, key):
        r = self.cx.execute("SELECT doc FROM works WHERE id = ?", (key,)).fetchone()
        return json.loads(r[0]) if r else None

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

    def d13(self, prefix):
        return [
            r[0]
            for r in self.cx.execute(
                f"SELECT id FROM works WHERE {self.j('$.ids.doi')} GLOB ? ORDER BY id LIMIT 100", (prefix + "*",)
            )
        ]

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

    def replace_doc(self, key, doc):
        self.cx.execute("UPDATE works SET doc = ? WHERE id = ?", (json.dumps(doc), key))

    def cap_nested_distinct(self, doc):
        n = len(self.cx.execute(f"SELECT DISTINCT {self.j('$.open_access.oa_status')} FROM works").fetchall())
        if not n:
            raise RuntimeError("no value")
        return "SELECT DISTINCT json_extract(doc, '$.open_access.oa_status') FROM works"


# ---------------------------------------------------------------- DuckDB


class DocDuckDB(DocBase, tl.DuckDBEngine):
    name = "duckdb"
    FILE = "works.duckdb"
    SCAN_CELLS = {
        "D08",
        "D09",
        "D10",
        "D11",
        "D13",
    }  # no index on an expression of a JSON column (design 6.3: binder error)
    REPLACE_STMT = "UPDATE works SET doc = ? WHERE id = ?"
    # D04b: DuckDB has no function that sets an array element in place; `json_set` is tried first (the error is the evidence), then a rewrite in the client.
    FORMS = {"D04b": ["d04b", "d04b_rewrite"], "D05": ["d05", "d05_rewrite"]}

    def index_plan(self):
        return [
            "works(id) primary key",
            "no index on a JSON path: DuckDB 2.0.1 refuses an expression of a JSON column in an index (design 6.3), so D08 to D11 and D13 are scans",
        ]

    def load(self, data_dir, store):
        import duckdb

        os.makedirs(store, exist_ok=True)
        path = os.path.join(store, self.FILE)
        for suffix in ("", ".wal"):
            if os.path.exists(path + suffix):
                os.remove(path + suffix)
        cx = duckdb.connect(path, config=self.duckdb_config())
        t0, n = time.time(), 0
        cx.execute("CREATE TABLE works (id VARCHAR PRIMARY KEY, doc JSON)")
        batch = []
        for i, _, raw in data.iter_docs(self.load_files(data_dir)):
            batch.append((i, raw.decode("utf-8")))
            n += 1
            if len(batch) >= 2000:
                cx.executemany("INSERT INTO works VALUES (?, ?)", batch)
                batch = []
        if batch:
            cx.executemany("INSERT INTO works VALUES (?, ?)", batch)
        cx.execute("CHECKPOINT")
        cx.close()
        return {
            "build_s": time.time() - t0,
            "rows": {"works": n},
            "store_bytes": os.path.getsize(path),
            "indexes": self.index_plan(),
            "ingest_path": "batched `executemany` INSERT of 2,000 rows into a JSON column (no CSV or Appender path is used)",
        }

    def d01(self, key):
        r = self.cx.execute("SELECT doc FROM works WHERE id = ?", [key]).fetchone()
        return json.loads(r[0]) if r else None

    def d02(self, doc):
        self.cx.execute("INSERT INTO works VALUES (?, ?)", [doc["id"], json.dumps(doc)])

    def d03(self, docs):
        self.cx.execute("BEGIN")
        try:
            self.cx.executemany("INSERT INTO works VALUES (?, ?)", [[d["id"], json.dumps(d)] for d in docs])
            self.cx.execute("COMMIT")
        except Exception:
            self.cx.execute("ROLLBACK")
            raise

    CBC = "CAST(doc->>'$.cited_by_count' AS BIGINT)"
    YEAR = "CAST(doc->>'$.publication_year' AS BIGINT)"

    def d08(self, t, y):
        return [
            r[0]
            for r in self.cx.execute(
                f"SELECT id FROM works WHERE doc->>'$.type' = ? AND {self.YEAR} = ? ORDER BY {self.CBC} DESC, id LIMIT 20",
                [t, y],
            ).fetchall()
        ]

    def d09(self, lo, hi):
        return [
            r[0]
            for r in self.cx.execute(
                f"SELECT id FROM works WHERE {self.CBC} >= ? AND {self.CBC} < ? ORDER BY id LIMIT 100", [lo, hi]
            ).fetchall()
        ]

    def d10(self, s, y):
        return [
            {"id": r[0], "oa_status": r[1], "cited_by_count": r[2]}
            for r in self.cx.execute(
                f"SELECT id, doc->>'$.open_access.oa_status', {self.CBC} FROM works WHERE doc->>'$.open_access.oa_status' = ? AND {self.YEAR} >= ? ORDER BY id LIMIT 100",
                [s, y],
            ).fetchall()
        ]

    def d11(self, t):
        return [
            r[0]
            for r in self.cx.execute(
                "SELECT id FROM works WHERE list_contains(from_json(json_extract(doc, '$.topics[*].id'), '[\"VARCHAR\"]'), ?) ORDER BY id LIMIT 100",
                [t],
            ).fetchall()
        ]

    def d12(self):
        return [
            {"type": r[0], "count": int(r[1]), "sum": int(r[2]), "avg": float(r[3])}
            for r in self.cx.execute(
                f"SELECT doc->>'$.type' t, count(*), sum({self.CBC}), avg({self.CBC}) FROM works GROUP BY t ORDER BY t"
            ).fetchall()
        ]

    def d13(self, prefix):
        return [
            r[0]
            for r in self.cx.execute(
                "SELECT id FROM works WHERE starts_with(doc->>'$.ids.doi', ?) ORDER BY id LIMIT 100", [prefix]
            ).fetchall()
        ]

    def d04a(self, key, status, cbc):
        self.cx.execute(
            "UPDATE works SET doc = json_merge_patch(doc, ?) WHERE id = ?",
            [json.dumps({"open_access": {"oa_status": status}, "cited_by_count": cbc}), key],
        )

    def d04b(self, key, i, value):
        self.cx.execute(
            f"UPDATE works SET doc = json_set(doc, '$.authorships[{int(i)}].is_corresponding', ?) WHERE id = ?",
            [value, key],
        )

    def _rewrite(self, key, fn):
        d = self.d01(key)
        fn(d)
        self.cx.execute("UPDATE works SET doc = ? WHERE id = ?", [json.dumps(d), key])

    def d04b_rewrite(self, key, i, value):
        self._rewrite(key, lambda d: d["authorships"][int(i)].__setitem__("is_corresponding", value))

    def d05(self, key, keyword):
        self.cx.execute(
            "UPDATE works SET doc = json_merge_patch(doc, json_object('keywords', to_json(list_append(CAST(json_extract(doc, '$.keywords') AS JSON[]), CAST(? AS JSON))), "
            f"'cited_by_count', {self.CBC} + 1)) WHERE id = ?",
            [json.dumps(keyword), key],
        )

    def d05_rewrite(self, key, keyword):
        def f(d):
            d["keywords"].append(keyword)
            d["cited_by_count"] = (d.get("cited_by_count") or 0) + 1

        self._rewrite(key, f)

    def d06(self, key, cbc, t):
        self.cx.execute(
            "INSERT INTO works VALUES (?, json_object('id', ?, 'cited_by_count', ?, 'type', ?)) "
            "ON CONFLICT (id) DO UPDATE SET doc = json_merge_patch(works.doc, ?)",
            [key, key, cbc, t, json.dumps({"cited_by_count": cbc, "type": t})],
        )

    def d07a(self, y, t, c):
        return int(
            self.cx.execute(
                f"DELETE FROM works WHERE {self.YEAR} = ? AND doc->>'$.type' = ? AND {self.CBC} >= ?", [y, t, c]
            ).fetchone()[0]
        )

    def d07b(self, key):
        return int(self.cx.execute("DELETE FROM works WHERE id = ?", [key]).fetchone()[0])

    def replace_doc(self, key, doc):
        self.cx.execute("UPDATE works SET doc = ? WHERE id = ?", [json.dumps(doc), key])

    def cap_nested_distinct(self, doc):
        if not self.cx.execute("SELECT DISTINCT doc->>'$.open_access.oa_status' FROM works").fetchall():
            raise RuntimeError("no value")
        return "SELECT DISTINCT doc->>'$.open_access.oa_status' FROM works"


# ---------------------------------------------------------------- PostgreSQL (container, jsonb)


class DocPostgres(DocBase, tl.PostgresEngine):
    name = "postgresql"
    DBNAME = "works"
    SCAN_CELLS = set()
    REPLACE_STMT = "UPDATE works SET doc = %s::jsonb WHERE id = %s"
    CBC = "((doc->>'cited_by_count')::bigint)"
    YEAR = "((doc->>'publication_year')::int)"

    def index_plan(self):
        return [
            "works(id) primary key",
            "btree ((doc->>'type'), publication_year, cited_by_count)",
            "btree (cited_by_count)",
            "btree ((doc->'open_access'->>'oa_status'), publication_year)",
            "btree ((doc->'ids'->>'doi') text_pattern_ops)",
            "GIN ((doc->'topics') jsonb_path_ops)",
        ]

    def load(self, data_dir, store):
        os.makedirs(store, exist_ok=True)
        vol = f"tl_pg_golden_{tl.uuid.uuid4().hex[:8]}"
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, vol)
        t0 = time.time()
        cx = self._start(vol, None)
        cx.execute(f"CREATE DATABASE {self.DBNAME}")
        cx.close()
        cx = self.psycopg.connect(
            host="127.0.0.1", port=self.port, user="postgres", password="bench", dbname=self.DBNAME, autocommit=True
        )
        cx.execute("CREATE TABLE works (id text PRIMARY KEY, doc jsonb NOT NULL)")
        n = 0
        with cx.cursor() as cur, cur.copy("COPY works (id, doc) FROM STDIN") as cp:
            for i, _, raw in data.iter_docs(self.load_files(data_dir)):
                cp.write_row((i, raw.decode("utf-8")))
                n += 1
        cx.execute(f"CREATE INDEX ix_ty ON works ((doc->>'type'), {self.YEAR}, {self.CBC})")
        cx.execute(f"CREATE INDEX ix_cbc ON works ({self.CBC})")
        cx.execute(f"CREATE INDEX ix_oa ON works ((doc->'open_access'->>'oa_status'), {self.YEAR})")
        cx.execute("CREATE INDEX ix_doi ON works ((doc->'ids'->>'doi') text_pattern_ops)")
        cx.execute("CREATE INDEX ix_topics ON works USING gin ((doc->'topics') jsonb_path_ops)")
        cx.execute("ANALYZE")
        cx.execute("CHECKPOINT")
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
            "ingest_path": "`COPY FROM STDIN` (PostgreSQL's documented bulk-load path)",
        }

    def d01(self, key):
        r = self.cx.execute("SELECT doc FROM works WHERE id = %s", (key,)).fetchone()
        return r[0] if r else None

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

    def d11(self, t):
        return [
            r[0]
            for r in self.cx.execute(
                "SELECT id FROM works WHERE doc->'topics' @> %s::jsonb ORDER BY id LIMIT 100",
                (json.dumps([{"id": t}]),),
            ).fetchall()
        ]

    def d12(self):
        return [
            {"type": r[0], "count": int(r[1]), "sum": int(r[2]), "avg": float(r[3])}
            for r in self.cx.execute(
                f"SELECT doc->>'type' t, count(*), sum({self.CBC}), avg({self.CBC}) FROM works GROUP BY t ORDER BY t"
            ).fetchall()
        ]

    def d13(self, prefix):
        esc = prefix.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        return [
            r[0]
            for r in self.cx.execute(
                "SELECT id FROM works WHERE doc->'ids'->>'doi' LIKE %s ORDER BY id LIMIT 100", (esc + "%",)
            ).fetchall()
        ]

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

    def replace_doc(self, key, doc):
        self.cx.execute("UPDATE works SET doc = %s::jsonb WHERE id = %s", (json.dumps(doc), key))

    def cap_nested_distinct(self, doc):
        if not self.cx.execute("SELECT DISTINCT doc->'open_access'->>'oa_status' FROM works").fetchall():
            raise RuntimeError("no value")
        return "SELECT DISTINCT doc->'open_access'->>'oa_status' FROM works"


# ---------------------------------------------------------------- ArcadeDB embedded (document type)


class DocArcade(DocBase, tl.ArcadeEngine):
    name = "arcadedb_embedded"
    OWN_JOB = True  # an adapter smoke job of its own (adapter_ci.served_engines)
    EXTRA_DEPS = [
        "arcadedb-jvm==26.12.1"
    ]  # the Java engine through JPype, the package of the table lane's embedded class
    JAVA = "21"
    TABLE = "Work"
    SCAN_CELLS = {"D10", "D11", "D13"}
    REPLACE_STMT = "UPDATE Work CONTENT {json} WHERE id = ?"
    FORMS = {"D04b": ["d04b", "d04b_rewrite"], "D05": ["d05", "d05_rewrite"], "D06": ["d06", "d06_rewrite"]}

    def index_plan(self):
        return [
            "Work.id unique",
            "Work(type, publication_year) notunique",
            "Work.cited_by_count notunique",
            "no index on a nested path or an array of maps on this build (design 6.3): D10, D11 and D13 are scans",
        ]

    def load(self, data_dir, store):
        arcadedb = self._lib()
        os.makedirs(store, exist_ok=True)
        path = os.path.join(store, "db")
        shutil.rmtree(path, ignore_errors=True)
        db = arcadedb.create_database(path, **self._kw())
        t0, n = time.time(), 0
        db.command("sql", "CREATE DOCUMENT TYPE Work")
        for prop, kind in (
            ("id", "STRING"),
            ("type", "STRING"),
            ("publication_year", "LONG"),
            ("cited_by_count", "LONG"),
        ):
            db.command("sql", f"CREATE PROPERTY Work.{prop} {kind}")
        batch = []
        for _, d, _ in data.iter_docs(self.load_files(data_dir)):
            batch.append(d)
            n += 1
            if len(batch) >= 2000:
                db.insert_many("Work", batch, parallel=True)
                batch = []
        if batch:
            db.insert_many("Work", batch, parallel=True)
        stored = int(db.query("sql", "SELECT count(*) AS n FROM Work").to_list()[0]["n"])
        if stored != n:
            raise SystemExit(f"stored {stored} of {n} works, the load lost records")
        db.command("sql", "CREATE INDEX ON Work (id) UNIQUE")
        db.command("sql", "CREATE INDEX ON Work (type, publication_year) NOTUNIQUE")
        db.command("sql", "CREATE INDEX ON Work (cited_by_count) NOTUNIQUE")
        db.close()
        return {
            "build_s": time.time() - t0,
            "rows": {"works": n},
            "indexes": self.index_plan(),
            "ingest_path": f"`insert_many(parallel=True)` batches of 2,000 (the engine's batch insert API), `txWalFlush={self.CLASS_SETTINGS[self.durability]['txWalFlush']}` (class `{self.durability}`) set explicitly",
        }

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

    def _cmd(self, sql, *p):
        """One statement in its own transaction (a command needs one); returns the result rows."""
        self.db.begin()
        try:
            r = self.db.command("sql", sql, *p)
            rows = r.to_list() if hasattr(r, "to_list") else []
            self.db.commit()
            return rows
        except Exception:
            self.db.rollback()
            raise

    def d01(self, key):
        r = self._rows("SELECT FROM Work WHERE id = ?", key)
        return data.norm(r[0]) if r else None

    def d02(self, doc):
        self._cmd("INSERT INTO Work CONTENT " + json.dumps(doc))

    def d03(self, docs):
        self.db.begin()
        try:
            for d in docs:
                self.db.command("sql", "INSERT INTO Work CONTENT " + json.dumps(d))
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise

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
                "SELECT type, count(*) AS c, sum(cited_by_count) AS s, avg(cited_by_count) AS a FROM Work GROUP BY type ORDER BY type"
            )
        ]

    def d13(self, prefix):
        esc = prefix.replace("%", "\\%").replace("_", "\\_")
        return [
            r["id"] for r in self._rows("SELECT id FROM Work WHERE ids.doi LIKE ? ORDER BY id LIMIT 100", esc + "%")
        ]

    def d04a(self, key, status, cbc):
        self._cmd("UPDATE Work SET open_access.oa_status = ?, cited_by_count = ? WHERE id = ?", status, cbc, key)

    def d04b(self, key, i, value):
        self._cmd(f"UPDATE Work SET authorships[{int(i)}].is_corresponding = ? WHERE id = ?", value, key)

    def d04b_rewrite(self, key, i, value):
        a = self.d01(key)["authorships"]
        a[int(i)]["is_corresponding"] = value
        self._cmd("UPDATE Work SET authorships = ? WHERE id = ?", a, key)

    def d05(self, key, keyword):
        self._cmd(
            "UPDATE Work SET cited_by_count = cited_by_count + 1, keywords = keywords + ? WHERE id = ?", [keyword], key
        )

    def d05_rewrite(self, key, keyword):
        d = self.d01(key)
        self._cmd(
            "UPDATE Work SET keywords = ?, cited_by_count = ? WHERE id = ?",
            d["keywords"] + [keyword],
            (d.get("cited_by_count") or 0) + 1,
            key,
        )

    def d06(self, key, cbc, t):
        self._cmd("UPDATE Work SET cited_by_count = ?, type = ? UPSERT WHERE id = ?", cbc, t, key)

    def d06_rewrite(self, key, cbc, t):
        if self._rows("SELECT id FROM Work WHERE id = ?", key):
            self._cmd("UPDATE Work SET cited_by_count = ?, type = ? WHERE id = ?", cbc, t, key)
        else:
            self._cmd("INSERT INTO Work CONTENT " + json.dumps({"id": key, "cited_by_count": cbc, "type": t}))

    def d07a(self, y, t, c):
        r = self._cmd("DELETE FROM Work WHERE publication_year = ? AND type = ? AND cited_by_count >= ?", y, t, c)
        return int(next(iter(r[0].values()))) if r else 0

    def d07b(self, key):
        r = self._cmd("DELETE FROM Work WHERE id = ?", key)
        return int(next(iter(r[0].values()))) if r else 0

    def replace_doc(self, key, doc):
        self._cmd("UPDATE Work CONTENT " + json.dumps(doc) + " WHERE id = ?", key)

    def cap_join_like(self, doc):
        self._rows("SELECT count(*) FROM Work a JOIN Work b ON a.id = b.id")
        return "SELECT count(*) FROM Work a JOIN Work b ON a.id = b.id"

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
from document_engine_cratedb import DocCrateDB  # noqa: E402

ENGINES = {
    c.name: c
    for c in (DocSQLite, DocDuckDB, DocPostgres, DocArcade, DocArango, DocMongoDB, DocElasticsearch, DocCrateDB)
}
STUBS = {
    n: _stub(n, k)
    for n, k in (
        ("mongodb", "served"),
        ("surrealdb", "served"),
        ("arangodb", "served"),
        ("cratedb", "served"),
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
