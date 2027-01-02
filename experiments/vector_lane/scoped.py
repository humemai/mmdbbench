"""The two scoped searches of the vector lane (humemai/mmdbbench#899): top 10 within one tenant (`tenant_top10`), and top 10 with a condition that keeps 1 percent of the rows (`filtered_top10`).

Both run on the vectors and queries of `cohere1m` or `cohere10m`, unchanged. Each is its own cell and its own store (`cohere1m-tenant`, `cohere1m-filtered`), so the store of the
unfiltered search gets no extra column or index and its load time and size stay as they were (PREREG-vector-lane.md, amendment of 2026-12-22 for #899).

The one field each store has is derived from a seed, never from the vectors (labelled synthetic), by SHA-256, so it does not depend on a library's random generator:

- `tenant`: tenants stand for the users of an agent memory. There are `n / 1,000` of them (at least 40). The weight of tenant `i` is `exp(SIGMA * z_i)`, `z_i` the normal quantile of a
  hash of `i`: log-normal sizes, median about 600 rows, a few tenants above 10,000. The rows, in the order of a hash of their id, are cut into blocks of those sizes.
- `share_key`: the rank of the hash of the row id, a permutation of `0 .. n-1`; a query keeps the rows with `lo <= share_key < lo + n/100`, exactly 1 percent.

A query searches the tenant of the row that a hash of the query's number picks (so a tenant is asked in proportion to its size), or its own window `lo`. The exact answers are
computed by brute force over the rows of that scope. A vendor's documented form is used per engine (`FORM` and `DOC`); the search effort is the smallest rung of the lane's
ladder that reaches the recall of the choice on tuning queries, and when none does, the engine's exact search within the scope (the rule of CM02 of the cross-model lane).
"""

import functools
import hashlib
import json
import statistics
import time

import numpy as np

from . import engines as E
from . import scoring
from .index_settings import SURREAL_HNSW

SEED = "mmdb-899"
WORKLOADS = {"tenant": "tenant_top10", "filtered": "filtered_top10"}
FIELDS = {"tenant": "tenant", "filtered": "share_key"}
ROWS_PER_TENANT, MIN_TENANTS, SIGMA = 1000, 40, 1.0
SHARE = 0.01
TUNING_QUERIES, MEASURED_QUERIES, EXACT_MEASURED = 1000, 1000, 200


def _hash(*parts):
    return int.from_bytes(hashlib.sha256("/".join(map(str, (SEED, *parts))).encode()).digest()[:8], "big")


def _order(n, what):
    """The row ids in the order of their hash."""
    keys = np.fromiter((_hash(what, i) for i in range(n)), dtype=np.uint64, count=n)
    return np.argsort(keys, kind="stable")


def tenant_sizes(n):
    count = min(n, max(MIN_TENANTS, n // ROWS_PER_TENANT))
    normal = statistics.NormalDist()
    w = np.exp(SIGMA * np.array([normal.inv_cdf((_hash("size", i) + 0.5) / 2**64) for i in range(count)]))
    exact = w / w.sum() * (n - count)  # one row each, the rest by weight, largest remainder
    sizes = np.floor(exact).astype(np.int64) + 1
    short = n - int(sizes.sum())
    sizes[np.argsort(-(exact - np.floor(exact)), kind="stable")[:short]] += 1
    return sizes


@functools.lru_cache(maxsize=4)
def field_values(scope, n):
    """The value of the scope's field for every row (int32, read-only)."""
    out = np.empty(n, dtype=np.int32)
    if scope == "tenant":
        out[_order(n, "tenant-row")] = np.repeat(np.arange(len(tenant_sizes(n)), dtype=np.int32), tenant_sizes(n))
    else:
        out[_order(n, "share-row")] = np.arange(n, dtype=np.int32)
    out.setflags(write=False)
    return out


def window(n):
    return max(1, round(n * SHARE))


def conditions(scope, n, n_queries):
    """One condition per query: the tenant (an int), or the half-open range (lo, hi) of `share_key`."""
    if scope == "tenant":
        values = field_values(scope, n)
        return [int(values[_hash("query-tenant", i) % n]) for i in range(n_queries)]
    w = window(n)
    return [(lo, lo + w) for lo in (_hash("query-window", i) % (n - w + 1) for i in range(n_queries))]


class Answers:
    """The exact answers of a set of queries within their scopes: the score of the k-th neighbour (the last one when the scope holds fewer), how many rows count (k, or the scope's size) and
    which row ids are in the scope. Scores are the engine's metric (cosine), computed from the base rows; ties and tolerance as in `scoring.recall_by_score`."""

    def __init__(self, metric, base, queries, values, conds, k=scoring.K, *, thresholds=None):
        self.metric, self.values, self.conds, self.k = metric, values, conds, k
        if thresholds is not None:
            self.threshold = thresholds[:, 0].tolist()
            self.sizes = thresholds[:, 1].astype(int).tolist()
            self.want = [min(n, k) for n in self.sizes]
            return
        order = np.argsort(values, kind="stable")
        ranked = values[order]
        self.threshold, self.want, self.sizes = [], [], []
        for q, c in zip(queries, conds):
            lo, hi = self._range(c)
            ids = order[np.searchsorted(ranked, lo) : np.searchsorted(ranked, hi)]
            ids = np.sort(ids)
            scores = np.concatenate(
                [scoring.exact_scores_matrix(metric, base[ids[j : j + 4096]], q) for j in range(0, len(ids), 4096)]
            )
            want = min(k, len(ids))
            self.want.append(want)
            self.sizes.append(len(ids))
            self.threshold.append(float(np.partition(scores, want - 1)[want - 1]))

    @staticmethod
    def _range(c):
        return c if isinstance(c, tuple) else (c, c + 1)

    def one(self, base, queries, i, ids, tol):
        """(recall, fewer rows than the scope allows, returned rows outside the scope) of one answer to query `i`."""
        lo, hi = self._range(self.conds[i])
        seen, outside = [], 0
        for v in ids:
            v = int(v)
            if not (0 <= v < len(self.values) and lo <= self.values[v] < hi):
                outside += 1
            elif v not in seen:
                seen.append(v)
        short = len(ids) < self.want[i]
        seen = seen[: self.want[i]]
        hit = 0.0
        if seen:
            sc = scoring.exact_scores_matrix(self.metric, base[np.array(seen)], queries[i])
            hit = int(np.sum(sc <= self.threshold[i] + tol)) / self.want[i]
        return hit, int(short), outside

    def recall(self, base, queries, returned, tol):
        """(mean recall, answers with fewer rows than the scope allows, returned rows outside the scope). A row outside the scope, a repeat and a missing row are misses."""
        hits, short, outside = 0.0, 0, 0
        for i, ids in enumerate(returned):
            hit, few, out = self.one(base, queries, i, ids, tol)
            hits, short, outside = hits + hit, short + few, outside + out
        return hits / len(returned), short, outside


def choose(measure, set_exact, ladder=scoring.LADDER):
    """The rule of CM02: the smallest breadth of the lane's ladder that reaches the choice target, else the exact search within the scope. An index that takes no breadth
    has a ladder of one rung, `None`: it is measured once."""
    point = scoring.select_operating_point(measure, ladder, target=scoring.CHOICE_TARGET)
    if point["outcome"] == "reached":
        return point
    set_exact()
    return {"outcome": "exact", "breadth": None, "recall": measure(None), "tried": point["tried"]}


# ---------------------------------------------------------------------------------------------------------------------------------------------
# One class per engine: the arm's own class with the field, the field's index, and the vendor's form. `self.cond` is the condition of the next query
# (set outside the timed span), `self.exact` the exact fallback.


class Scoped:
    one_point = False  # the search within the scope is approximate and takes no breadth: its recall on the tuning queries decides between it and the exact search
    scope = None  # "tenant" or "filtered", set on the class that `engine_class` makes
    cond = None
    exact = False
    FORM = {}
    EXACT_FORM = {}
    DOC = {}

    @property
    def field(self):
        return FIELDS[self.scope]

    def values(self, n):
        return field_values(self.scope, n)

    def set_exact(self):
        self.exact = True

    def form(self):
        return (self.EXACT_FORM if self.exact else self.FORM)[self.scope]

    def row_fields(self):
        out = super().row_fields()
        out["search_form"] = self.form()
        out["search_form_doc"] = self.DOC[self.scope]
        return out


class _ArcadeForms(Scoped):
    DOC = {
        s: "https://docs.arcadedb.com/arcadedb/reference/extended-functions/vector (`vector.neighbors`, option `where`)"
        for s in WORKLOADS
    }
    FORM = {
        "tenant": "`vectorNeighbors` with `where: {tenant: t}`, NOTUNIQUE index on `tenant`",
        "filtered": "`vectorNeighbors` with `where: 'share_key >= lo AND share_key < hi'`, NOTUNIQUE index on `share_key`",
    }
    EXACT_FORM = {s: "`WHERE` on the field, `ORDER BY vectorCosineSimilarity`" for s in WORKLOADS}

    def statement(self, k, vector):
        """The SQL of one query; `vector` is the placeholder of the query vector."""
        if self.scope == "tenant":
            where, cond = f"{{tenant: {self.cond}}}", f"tenant = {self.cond}"
        else:
            cond = f"share_key >= {self.cond[0]} AND share_key < {self.cond[1]}"
            where = f"'{cond}'"
        if self.exact:
            return f"SELECT vid FROM Article WHERE {cond} ORDER BY vectorCosineSimilarity(embedding, {vector}) DESC LIMIT {int(k)}"
        return (
            f"SELECT vid FROM (SELECT expand(vectorNeighbors('Article[embedding]', {vector}, {int(k)}, "
            f"{{efSearch: {self.ef}, where: {where}}}))) ORDER BY distance"
        )


class _ArcadeEmbedded(_ArcadeForms):
    def load(self, base):
        db, field, values = self.db, self.field, self.values(len(base))
        db.command("sql", "CREATE VERTEX TYPE Article")
        db.command("sql", "CREATE PROPERTY Article.vid INTEGER")
        db.command("sql", f"CREATE PROPERTY Article.{field} INTEGER")
        db.command("sql", "CREATE PROPERTY Article.embedding ARRAY_OF_FLOATS")
        conv = getattr(self._a, "to_java_float_array", None)
        t0 = time.perf_counter()
        with db.graph_batch(batch_size=E.CHUNK, commit_every=E.CHUNK, use_wal=True) as gb:
            for s, block in E.chunks(base):
                gb.create_vertices(
                    "Article",
                    [
                        {
                            "vid": s + j,
                            field: int(values[s + j]),
                            "embedding": conv(block[j]) if conv else block[j].tolist(),
                        }
                        for j in range(len(block))
                    ],
                )
        self.ingest_s = time.perf_counter() - t0

    def build_index(self):
        t0 = time.perf_counter()
        self.db.command("sql", f"CREATE INDEX ON Article ({self.field}) NOTUNIQUE")
        super().build_index()
        self.index_s = time.perf_counter() - t0

    def search(self, q, k):
        conv = getattr(self._a, "to_java_float_array", None)
        rows = self.db.query("sql", self.statement(k, "?"), conv(q) if conv else q.tolist()).to_list()
        return [int(r["vid"]) for r in rows]


class _ArcadeServed(_ArcadeForms):
    def load(self, base):
        field, values = self.field, self.values(len(base))
        self._sql("CREATE VERTEX TYPE Article")
        self._sql("CREATE PROPERTY Article.vid INTEGER")
        self._sql(f"CREATE PROPERTY Article.{field} INTEGER")
        self._sql("CREATE PROPERTY Article.embedding ARRAY_OF_FLOATS")
        t0 = time.perf_counter()
        for s, block in E.chunks(base, self.HTTP_BATCH):
            lines = "\n".join(
                json.dumps(
                    {
                        "@type": "vertex",
                        "@class": "Article",
                        "vid": s + j,
                        field: int(values[s + j]),
                        "embedding": block[j].tolist(),
                    }
                )
                for j in range(len(block))
            )
            self._batch(lines + "\n")
        self.ingest_s = time.perf_counter() - t0

    def build_index(self):
        t0 = time.perf_counter()
        self._sql(f"CREATE INDEX ON Article ({self.field}) NOTUNIQUE")
        super().build_index()
        self.index_s = time.perf_counter() - t0

    def search(self, q, k):
        rows = self._sql(self.statement(k, ":vec"), {"vec": q.tolist()}, query=True)
        return [int(r["vid"]) for r in rows]


class _SqliteVec1(Scoped):
    DOC = {s: "https://sqlite.org/vec1doc.html#metadata_columns (vec1 manual 3.2, metadata columns)" for s in WORKLOADS}
    FORM = {
        "tenant": "`vec1` metadata column `tenant`, `WHERE tenant = ?` (flat index: exact)",
        "filtered": "`vec1` metadata column `share_key`, `WHERE share_key >= ? AND share_key < ?` (flat index: exact)",
    }
    EXACT_FORM = FORM

    def load(self, base):
        values = self.values(len(base))
        self.cx.execute(f"CREATE TABLE vec (id INTEGER PRIMARY KEY, embedding BLOB, {self.field} INTEGER)")
        t0 = time.perf_counter()
        for s, block in E.chunks(base):
            with self.cx:
                self.cx.executemany(
                    "INSERT INTO vec VALUES (?, ?, ?)",
                    [(s + j, block[j].tobytes(), int(values[s + j])) for j in range(len(block))],
                )
        self.ingest_s = time.perf_counter() - t0

    def build_index(self):
        t0 = time.perf_counter()
        self.cx.execute(f"CREATE VIRTUAL TABLE v USING vec1(vector, {self.field})")
        with self.cx:
            self.cx.execute(f"INSERT INTO v (rowid, vector, {self.field}) SELECT id, embedding, {self.field} FROM vec")
        arg = '{index: "flat", distance: "%s"}' % self.DISTANCE[self.cfg.metric]
        self.cx.execute("INSERT INTO v(cmd, arg) VALUES('rebuild', ?)", (arg,))
        self.index_s = time.perf_counter() - t0

    def search(self, q, k):
        where = "tenant = ?" if self.scope == "tenant" else "share_key >= ? AND share_key < ?"
        cond = (self.cond,) if self.scope == "tenant" else self.cond
        rows = self.cx.execute(f"SELECT rowid FROM v(?, '{{K: {int(k)}}}') WHERE {where}", (q.tobytes(), *cond))
        return [int(r[0]) for r in rows.fetchall()]


class _HumemDB(Scoped):
    DOC = {
        s: "https://github.com/humemai/humemdb/blob/main/docs/cypher.md#vector-search-in-sql (a `WHERE` with `vector_distance`, and an index on the filtered column)"
        for s in WORKLOADS
    }
    FORM = {
        s: "SQL `WHERE` on an indexed column, `ORDER BY vector_distance(..., 'cosine') LIMIT k`, answered from the vector index"
        for s in WORKLOADS
    }
    EXACT_FORM = {
        s: "SQL `WHERE` on an indexed column, `ORDER BY vector_distance(..., 'cosine'), id`: two sort keys, which no index answers, so exact over the rows that pass"
        for s in WORKLOADS
    }
    breadth_note = (
        "while few rows pass the filter (up to about 40,000 at 1M vectors, more at larger sizes), the search compares every passing vector's code and the search list "
        "limits only how many are read in full; above that, it walks the graph"
    )

    def index_facts(self):
        facts = super().index_facts()
        return (
            {**facts, "index_search": "not used by these searches: exact over the rows that pass"}
            if self.exact
            else facts
        )

    def load(self, base):
        values = self.values(len(base))
        self.cx.execute(f"CREATE TABLE vec (id INTEGER PRIMARY KEY, embedding BLOB, {self.field} INTEGER)")
        t0 = time.perf_counter()
        for s, block in E.chunks(base):
            self.cx.executemany(
                "INSERT INTO vec VALUES (?, ?, ?)",
                [(s + j, block[j].tobytes(), int(values[s + j])) for j in range(len(block))],
            )
        self.ingest_s = time.perf_counter() - t0

    def build_index(self):
        t0 = time.perf_counter()
        self.cx.execute(f"CREATE INDEX ix_scope ON vec ({self.field})")
        super().build_index()
        self.index_s = time.perf_counter() - t0

    def search(self, q, k):
        where = "tenant = ?" if self.scope == "tenant" else "share_key >= ? AND share_key < ?"
        cond = (self.cond,) if self.scope == "tenant" else self.cond
        rows = self.cx.execute(
            f"SELECT id FROM vec WHERE {where} ORDER BY vector_distance(embedding, ?, 'cosine'){', id' if self.exact else ''} LIMIT {int(k)}",
            (*cond, np.ascontiguousarray(q, dtype=np.float32).tobytes()),
        ).fetchall()
        return [int(r[0]) for r in rows]


class _Surreal(Scoped):
    DOC = {
        s: "https://surrealdb.com/docs/surrealql/operators#knn (a `WHERE` condition is applied during the index search; index the filtered field)"
        for s in WORKLOADS
    }
    FORM = {
        s: "`WHERE` on an indexed field AND `embedding <|k,ef|> $q` (the condition is applied inside the HNSW search)"
        for s in WORKLOADS
    }
    EXACT_FORM = {s: "`WHERE` on an indexed field, `ORDER BY vector::similarity::cosine`" for s in WORKLOADS}

    def load(self, base):
        field, values = self.field, self.values(len(base))
        ddl = f"DEFINE INDEX ix ON {self.TABLE} FIELDS embedding HNSW DIMENSION {int(self.cfg.dim)} DIST {self.DIST[self.cfg.metric]} {SURREAL_HNSW}"
        self.q(ddl)
        self.q(f"DEFINE INDEX ix_scope ON {self.TABLE} FIELDS {field}")
        self.extra["surrealdb_index_ddl"] = ddl
        t0 = time.perf_counter()
        for s, block in E.chunks(base, self.BATCH):
            docs = [{"id": s + j, "embedding": block[j].tolist(), field: int(values[s + j])} for j in range(len(block))]
            self.q(f"INSERT INTO {self.TABLE} $docs RETURN NONE", {"docs": docs})
        self.ingest_s = time.perf_counter() - t0

    def search(self, q, k):
        if self.scope == "tenant":
            where, bind = "tenant = $t", {"t": self.cond}
        else:
            where, bind = "share_key >= $lo AND share_key < $hi", {"lo": self.cond[0], "hi": self.cond[1]}
        if self.exact:
            sql = f"SELECT id, vector::similarity::cosine(embedding, $q) AS s FROM {self.TABLE} WHERE {where} ORDER BY s DESC LIMIT {int(k)}"
        else:
            ef = max(int(self.ef), int(k))
            sql = f"SELECT id, vector::distance::knn() AS d FROM {self.TABLE} WHERE {where} AND embedding <|{int(k)},{ef}|> $q ORDER BY d"
        return [int(r["id"].id) for r in self.q(sql, {"q": q.tolist(), **bind})]


class _PgVector(Scoped):
    DOC = {
        "tenant": "https://github.com/pgvector/pgvector#multitenancy (list partitioning by tenant)",
        "filtered": "https://github.com/pgvector/pgvector#filtering (a B-tree index on the filter column, iterative index scans)",
    }
    FORM = {
        "tenant": "`PARTITION BY LIST (tenant)`, an HNSW index per partition, `WHERE tenant = t`",
        "filtered": "HNSW index and a B-tree index on `share_key`, `WHERE` range (the planner picks; `hnsw.iterative_scan = strict_order`)",
    }
    EXACT_FORM = {s: "the same statement with `enable_indexscan = off` (pgvector's exact search)" for s in WORKLOADS}

    def load(self, base):
        values = self.values(len(base))
        dim, field = self.cfg.dim, self.field
        with self.cx.cursor() as c:
            if self.scope == "tenant":
                c.execute(
                    f"CREATE TABLE t (id integer, tenant integer, embedding vector({dim}), PRIMARY KEY (tenant, id)) PARTITION BY LIST (tenant)"
                )
                for t in np.unique(values):
                    c.execute(f"CREATE TABLE t_{int(t)} PARTITION OF t FOR VALUES IN ({int(t)})")
            else:
                c.execute(f"CREATE TABLE t (id integer PRIMARY KEY, share_key integer, embedding vector({dim}))")
            t0 = time.perf_counter()
            with c.copy(f"COPY t (id, {field}, embedding) FROM STDIN WITH (FORMAT BINARY)") as cp:
                cp.set_types(["int4", "int4", "vector"])
                for s, block in E.chunks(base):
                    for j in range(len(block)):
                        cp.write_row((s + j, int(values[s + j]), block[j]))
            self.ingest_s = time.perf_counter() - t0

    def build_index(self):
        t0 = time.perf_counter()
        if self.scope == "filtered":
            with self.cx.cursor() as c:
                c.execute("CREATE INDEX ON t (share_key)")
        super().build_index()
        with self.cx.cursor() as c:
            c.execute("ANALYZE t")  # the planner needs the column statistics before autovacuum gets to them
            if self.scope == "filtered":
                # pgvector's README, "Filtering": an HNSW scan applies the filter afterwards, iterative index scans keep going until enough rows match.
                # 1.0.0 has `strict_order` as its default already; set here so the form does not rest on a default.
                c.execute("SET hnsw.iterative_scan = strict_order")
        self.index_s = time.perf_counter() - t0

    def index_facts(self):
        facts = super().index_facts()
        if self.scope == "tenant":
            facts["index_segments"] = "one HNSW graph per tenant partition (m 16, ef_construction 100)"
        return facts

    def set_exact(self):
        super().set_exact()
        with self.cx.cursor() as c:
            c.execute("SET enable_indexscan = off")

    def statement(self, q, k):
        op = self.OPS[self.cfg.metric][1]
        where = "tenant = %s" if self.scope == "tenant" else "share_key >= %s AND share_key < %s"
        cond = (self.cond,) if self.scope == "tenant" else self.cond
        return f"SELECT id FROM t WHERE {where} ORDER BY embedding {op} %s LIMIT %s", (*cond, q, k)

    def search(self, q, k):
        self.last_query = (q, k)
        with self.cx.cursor() as c:
            c.execute(*self.statement(q, k))
            return [int(r[0]) for r in c.fetchall()]

    def plan(self):
        """The plan of the last query under the settings the timed pass ran with (one `EXPLAIN`, untimed): its node lines, without the vector literal."""
        import psycopg

        with psycopg.ClientCursor(self.cx) as c:
            sql, params = self.statement(*self.last_query)
            c.execute(f"EXPLAIN (COSTS OFF) {sql}", params)
            lines = [r[0].strip() for r in c.fetchall()]
        return "; ".join(x.removeprefix("->").strip() for i, x in enumerate(lines) if i == 0 or x.startswith("->"))

    def row_fields(self):
        out = super().row_fields()
        try:
            with self.cx.cursor() as c:
                c.execute("SHOW hnsw.iterative_scan")
                out["hnsw_iterative_scan"] = c.fetchone()[0]
        except Exception as e:  # noqa: BLE001  the facts are for the page
            out["hnsw_iterative_scan"] = f"not read: {type(e).__name__}"
        if self.scope == "filtered":
            try:
                out["pgvector_plan"] = self.plan()
            except Exception as e:  # noqa: BLE001  the facts are for the page
                out["pgvector_plan"] = f"not read: {type(e).__name__}: {e}"
        return out


class _Qdrant(Scoped):
    DOC = {
        "tenant": "https://qdrant.tech/documentation/manage-data/multitenancy/ (keyword index with `is_tenant`, `payload_m` 16, `m` 0)",
        "filtered": "https://qdrant.tech/documentation/concepts/indexing/#payload-index (a payload index made before the upload)",
    }
    FORM = {
        "tenant": "one collection, payload `tenant` (keyword, `is_tenant`), HNSW `m: 0`, `payload_m: 16`, filter on the tenant",
        "filtered": "integer payload index on `share_key` (range), HNSW `m: 16`, range filter",
    }
    EXACT_FORM = {s: "the same filtered query with `exact: true`" for s in WORKLOADS}

    def load(self, base):
        from qdrant_client import models as qm

        values = self.values(len(base))
        tenant = self.scope == "tenant"
        self.cl.create_collection(
            self.COLLECTION,
            vectors_config=qm.VectorParams(
                size=self.cfg.dim, distance=getattr(qm.Distance, self.DISTANCE[self.cfg.metric].upper())
            ),
            hnsw_config=qm.HnswConfigDiff(
                m=0 if tenant else 16, payload_m=16 if tenant else 0, ef_construct=100, indexing_effort="medium"
            ),
        )
        self.cl.create_payload_index(
            self.COLLECTION,
            self.field,
            field_schema=qm.KeywordIndexParams(type=qm.KeywordIndexType.KEYWORD, is_tenant=True)
            if tenant
            else qm.IntegerIndexParams(type=qm.IntegerIndexType.INTEGER, lookup=False, range=True),
            wait=True,
        )
        t0 = time.perf_counter()
        for s, block in E.chunks(base, self.UPSERT):
            payloads = [
                {self.field: f"t{int(v)}" if tenant else int(v)} for v in values[s : s + len(block)]
            ]  # `is_tenant` is for keyword fields
            self.cl.upsert(
                self.COLLECTION,
                points=qm.Batch(ids=list(range(s, s + len(block))), vectors=block.tolist(), payloads=payloads),
                wait=True,
            )
        self.ingest_s = time.perf_counter() - t0
        self.verify_durability()

    def index_facts(self):
        facts = super().index_facts()
        if self.scope == "tenant":
            facts["index_search"] = "approximate (one HNSW graph per tenant, `payload_m` 16; no global graph, `m` 0)"
        return facts

    def search(self, q, k):
        from qdrant_client import models as qm

        if self.scope == "tenant":
            cond = qm.FieldCondition(key="tenant", match=qm.MatchValue(value=f"t{self.cond}"))
        else:
            cond = qm.FieldCondition(key="share_key", range=qm.Range(gte=self.cond[0], lt=self.cond[1]))
        params = qm.SearchParams(exact=True) if self.exact else qm.SearchParams(hnsw_ef=self.ef)
        res = self.cl.query_points(
            self.COLLECTION, query=q.tolist(), limit=k, query_filter=qm.Filter(must=[cond]), search_params=params
        )
        return [int(p.id) for p in res.points]


class _Arango(Scoped):
    DOC = {
        s: "https://docs.arango.ai/arangodb/3.12/aql/functions/vector/ (one `FILTER` applied during the vector index lookup), "
        "https://docs.arango.ai/arangodb/3.12/indexes-and-search/indexing/working-with-indexes/vector-indexes/ (`storedValues`)"
        for s in WORKLOADS
    }
    FORM = {
        s: "vector index with `storedValues`, a persistent index on the field, one `FILTER` before `APPROX_NEAR_COSINE`"
        for s in WORKLOADS
    }
    EXACT_FORM = {s: "`FILTER` on the indexed field, `SORT COSINE_SIMILARITY`" for s in WORKLOADS}

    def load(self, base):
        values = self.values(len(base))
        col = self.db.create_collection(self.COLLECTION, sync=self.sync())
        self.verify_durability()
        t0 = time.perf_counter()
        for s, block in E.chunks(base, self.BATCH):
            res = col.import_bulk(
                [
                    {"_key": str(s + j), "embedding": block[j].tolist(), self.field: int(values[s + j])}
                    for j in range(len(block))
                ]
            )
            if res.get("created") != len(block) or res.get("errors"):
                raise RuntimeError(
                    f"arangodb import_bulk: sent {len(block)}, created {res.get('created')}, errors {res.get('errors')}"
                )
        self.ingest_s = time.perf_counter() - t0
        self.n = len(base)

    def build_index(self):
        t0 = time.perf_counter()
        self.db.collection(self.COLLECTION).add_index({"type": "persistent", "fields": [self.field]})
        super().build_index()
        self.index_s = time.perf_counter() - t0
        got = [i for i in self.db.collection(self.COLLECTION).indexes() if i.get("type") == "vector"][0]
        stored = got.get("stored_values", got.get("storedValues"))
        names = [v if isinstance(v, str) else ".".join(v) for v in stored or []]
        if names != [self.field]:
            raise RuntimeError(f"the vector index was made without storedValues on {self.field}: {got}")
        self.extra["arangodb_stored_values_read_back"] = names

    def vector_index(self, params):
        return {**super().vector_index(params), "storedValues": [self.field]}

    def search(self, q, k):
        if self.scope == "tenant":
            where, bind = "d.tenant == @t", {"t": self.cond}
        else:
            where, bind = "d.share_key >= @lo AND d.share_key < @hi", {"lo": self.cond[0], "hi": self.cond[1]}
        if self.exact:
            score = "COSINE_SIMILARITY(d.embedding, @q)"
        else:
            score, bind = "APPROX_NEAR_COSINE(d.embedding, @q, {nProbe: @np})", {**bind, "np": self.nprobe}
        cur = self.db.aql.execute(
            f"FOR d IN {self.COLLECTION} FILTER {where} LET s = {score} SORT s DESC LIMIT @k RETURN d._key",
            bind_vars={"q": q.tolist(), "k": int(k), **bind},
        )
        return [int(x) for x in cur]


FORMS = {
    "arcadedb_native": _ArcadeEmbedded,
    "arcadedb_jvm": _ArcadeEmbedded,
    "arcadedb_server": _ArcadeServed,
    "arcadedb_server_native": _ArcadeServed,
    "sqlite_vec1": _SqliteVec1,
    "humemdb": _HumemDB,
    "humemdb_server": _HumemDB,
    "surrealdb": _Surreal,
    "surrealdb_server": _Surreal,
    "pgvector": _PgVector,
    "qdrant": _Qdrant,
    "arangodb": _Arango,
}


@functools.lru_cache(maxsize=None)
def engine_class(arm, scope):
    """The class of a cell: the arm's own class, or for a scoped dataset that class with the field and the vendor's form. An arm with no form cannot express the search."""
    base = E.ENGINES[arm]
    if not scope:
        return base
    if arm not in FORMS:
        raise E.CannotExpress(f"{arm} has no documented form of a search within a {WORKLOADS[scope]} scope")
    return type(f"{base.__name__}_{scope}", (FORMS[arm], base), {"scope": scope})
