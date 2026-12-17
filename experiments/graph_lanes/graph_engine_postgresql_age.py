"""PostgreSQL with Apache AGE in the graph lanes: served, the image of Dockerfile.pgage (PostgreSQL 18.7, pgvector 0.8.7, AGE 1.8.0, every base and package pinned in the file and
COMPARATORS.md), openCypher through AGE's own `cypher()` table function (humemai/mmdbbench#330).

Graph model: the vertex labels `Person {id, first_name, city}`, `Message {id}` and `Tag {id}`, the edge labels `KNOWS {since}` (once per direction, as the file holds it), `HAS_CREATOR`
(message to person) and `HAS_TAG`, in the graph `glgraph` (AGE wants at least three characters). A label is a PostgreSQL table (`id graphid, properties agtype`; an edge adds `start_id, end_id`).

Bulk load: PostgreSQL's documented bulk path, `COPY ... FROM STDIN` into AGE's label tables. AGE's own CSV loader (`load_labels_from_file`) reads a file on the server, which a served arm
does not share with its client. Each row carries the graphid its label's sequence would assign (`label id << 48 | n`) and the sequences are advanced past them, so the rows equal what a
Cypher `CREATE` writes (the same path as the older lane, `l2_graph.PgAgeGraph`). Indexes after the load, inside the clock: AGE creates the primary key on every vertex label and btree
indexes on every edge label's `start_id` and `end_id`; the kit adds one btree on the `id` property of `Person`, `Message` and `Tag`, then `ANALYZE`.

Forms. Every cell is one openCypher text wrapped as `SELECT * FROM cypher('glgraph', $$ ... $$, <agtype map>) AS (<one agtype column per RETURN item>)`; the values go through the third
argument, as AGE documents. G03 (shortest path, at most 8 hops): AGE 1.8 has no `shortestPath` (the MATCH page of the manual, https://age.apache.org/age-manual/master/clauses/match.html, lists variable length edges only), and the CI job on the pinned image cut the variable-length text at the statement timeout, so the engine's own form is the bounded variable-length pattern, which enumerates every
path and runs under the server's `statement_timeout` of `PATH_ENUMERATION_TIMEOUT_S` (PostgreSQL's documented per-statement limit; a cut is an error and the next form runs); the later form
`bfs` is a rewrite: a client-driven breadth-first search of one `cypher()` call per level. G02 and G04 have the same later form (`bfs`) in case the variable-length text does not run, and G06
a later form with two `MATCH` clauses. A text that AGE rejects as a syntax error and has no later form for is `cannot express`; the job log shows each attempt.

Durability (design 3.0 and 6.6): `synchronous_commit` is a server flag at the start of the container (`off` for `bounded`, `on` for `strict`, `fsync` on at both), read back with `SHOW`.
Memory is the table lanes' proportion of the cell's budget (shared_buffers 25 percent, effective_cache_size 75 percent), read back. Nothing else is tuned.

Analytics option (#272): `graph_options.py` (`postgresql_age` row).
"""

import json
import os

import re
import sys
import time
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
TL = os.path.join(os.path.dirname(HERE), "table_lanes")
for p_ in (HERE, TL, os.path.dirname(HERE)):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import graph_base  # noqa: E402
import graph_data as data  # noqa: E402
import table_engines as tl  # noqa: E402

GRAPH = "glgraph"
DEPTH = data.MAX_DEPTH
DOC = "https://age.apache.org/age-manual/master/"
PATH_ENUMERATION_TIMEOUT_S = 20
LOCAL_IMAGE = "dbbench:pg-age"
BUILD = (
    LOCAL_IMAGE,
    "experiments/Dockerfile.pgage",
)  # built by the job from the Dockerfile of this repository (both pins are in the file)
VERTEX_LABELS = ("Person", "Message", "Tag")
EDGE_LABELS = ("KNOWS", "HAS_CREATOR", "HAS_TAG")

CYPHER = {
    "G01": "MATCH (:Person {id: $p})-[k:KNOWS]->(f:Person) RETURN f.id AS f, k.since AS since ORDER BY since DESC, f",
    "G02": (
        "MATCH path = (:Person {id: $p})-[:KNOWS*1..3]->(q:Person) WHERE q.first_name = $name AND q.id <> $p "
        "RETURN q.id AS q, min(size(relationships(path))) AS dist ORDER BY dist, q LIMIT 20"
    ),
    "G03": f"MATCH path = (:Person {{id: $a}})-[:KNOWS*1..{DEPTH}]->(:Person {{id: $b}}) RETURN min(size(relationships(path))) AS d",
    "G04": "MATCH (:Person {id: $p})-[:KNOWS*1..4]->(q:Person) WHERE q.id <> $p RETURN count(DISTINCT q.id) AS n",
    "G05": (
        "MATCH (:Person {id: $p})-[:KNOWS]->(f:Person) OPTIONAL MATCH (m:Message)-[:HAS_CREATOR]->(f) "
        "RETURN f.id AS f, count(m) AS c ORDER BY c DESC, f LIMIT 10"
    ),
    "G06": "MATCH (x:Person)-[:KNOWS]->(y:Person)-[:KNOWS]->(z:Person), (x)-[:KNOWS]->(z) WHERE x.id < y.id AND y.id < z.id RETURN count(*) AS n",
    "G07": "MATCH (a:Person)-[:KNOWS]->(:Person)-[:KNOWS]->(c:Person) WHERE a.id <> c.id RETURN count(*) AS n",
    "G08": (
        "MATCH (m:Message)-[:HAS_TAG]->(t1:Tag), (m)-[:HAS_TAG]->(t2:Tag) WHERE t1.id < t2.id "
        "RETURN t1.id AS a, t2.id AS b, count(*) AS c ORDER BY c DESC, a, b LIMIT 10"
    ),
    "G09": "MATCH (p:Person) OPTIONAL MATCH (m:Message)-[:HAS_CREATOR]->(p) RETURN p.city AS city, count(DISTINCT p.id) AS persons, count(m) AS msgs ORDER BY city",
}
CYPHER_ALT = {
    "cypher_two_match": {
        "G06": (
            "MATCH (x:Person)-[:KNOWS]->(y:Person)-[:KNOWS]->(z:Person) MATCH (x)-[:KNOWS]->(z) WHERE x.id < y.id AND y.id < z.id RETURN count(*) AS n"
        )
    }
}
LEVEL = "MATCH (a:Person)-[:KNOWS]->(b:Person) WHERE a.id IN $f RETURN DISTINCT b.id AS id"
NAMED = "MATCH (q:Person) WHERE q.id IN $ids AND q.first_name = $name RETURN q.id AS id"


def params_of(qid, binding):
    if qid == "G02":
        return {"p": binding[0], "name": binding[1]}
    if qid == "G03":
        return {"a": binding[0], "b": binding[1]}
    if qid in ("G01", "G04", "G05"):
        return {"p": binding[0]}
    return {}


def columns(text):
    """The result columns of a cypher text: the aliases of its last RETURN (every text of this file names every item)."""
    m = list(re.finditer(r"\bRETURN\b", text))
    tail = re.split(r"\b(?:ORDER\s+BY|LIMIT|SKIP)\b", text[m[-1].end() :])[0]
    items, depth, cur = [], 0, ""
    for ch in tail:
        depth += ch in "([{"
        depth -= ch in ")]}"
        if ch == "," and depth == 0:
            items.append(cur)
            cur = ""
        else:
            cur += ch
    items.append(cur)
    return [re.search(r"\bAS\s+(\w+)\s*$", i.strip()).group(1) for i in items]


def wrap(text, bound):
    cols = columns(text)
    return (
        f"SELECT * FROM cypher('{GRAPH}', $$ {text} $$"
        + (", %s" if bound else "")
        + ") AS ("
        + ", ".join(f"{c} agtype" for c in cols)
        + ")"
    ), cols


def value(v):
    """agtype text to the Python value it spells."""
    if v is None:
        return None
    s = str(v)
    for suffix in ("::numeric", "::vertex", "::edge", "::path"):
        if s.endswith(suffix):
            s = s[: -len(suffix)]
    return json.loads(s)


class GraphPostgresAge(graph_base.GraphBase, tl.PostgresEngine):
    name = "postgresql_age"
    klass = "served"
    DBNAME = "graphlanes"
    DESIGN_ROW = "postgresql"
    ANALYTICS_KEY = "postgresql_age"
    LOCAL_IMAGE = LOCAL_IMAGE
    BUILD = BUILD
    FORMS = {
        **{q: ["cypher"] for q in CYPHER},
        "G02": ["cypher", "bfs"],
        "G03": ["cypher", "bfs"],
        "G04": ["cypher", "bfs"],
        "G06": ["cypher", "cypher_two_match"],
    }
    SCAN_CELLS = set()
    BULK_PATH = (
        "`COPY ... FROM STDIN` into AGE's label tables with the graphids the label sequences assign (PostgreSQL's documented bulk path; AGE's `load_labels_from_file` reads a "
        "server-side file), the id-property btree indexes and `ANALYZE` after the load"
    )

    def index_plan(self):
        return [
            "vertex labels: primary key on the graphid (AGE)",
            "edge labels: btree on start_id and on end_id (AGE)",
            "Person, Message and Tag: btree on the `id` property",
            "created after the load, inside the clock of the load",
        ]

    # -- container (the table lanes' start with this class's image)
    def _flags(self):
        return ("-c", f"synchronous_commit={self.CLASS_SETTINGS[self.durability]['synchronous_commit']}")

    def _start(self, volume, data_dir=None, flags=()):
        import subprocess

        cname = f"gl-pgage-{uuid.uuid4().hex[:10]}"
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
            "--cpuset-cpus",
            self.cpus,
            "--cpus",
            str(tl.cores_of(self.cpus)),
            "--memory",
            tl.docker_memory(self.mem_gb),
            "--shm-size",
            "1g",
            "-e",
            "POSTGRES_PASSWORD=bench",
            "-v",
            f"{volume}:/var/lib/postgresql",
            "-p",
            "127.0.0.1::5432",
            LOCAL_IMAGE,
            "postgres",
            *self.memory_flags(),
            *flags,
        ]
        self.cname = cname
        with tl.term_deferred():
            r = subprocess.run(args, capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError("docker run failed: " + r.stderr.strip()[:300])
        port = tl._sh("docker", "port", cname, "5432/tcp").stdout.split(":")[-1].strip()
        import psycopg

        self.psycopg = psycopg
        deadline = time.time() + 120
        while True:
            try:
                cx = psycopg.connect(
                    host="127.0.0.1",
                    port=int(port),
                    user="postgres",
                    password="bench",
                    dbname="postgres",
                    autocommit=True,
                    connect_timeout=3,
                )
                break
            except Exception:  # noqa: BLE001
                if time.time() > deadline:
                    raise RuntimeError(
                        "postgres did not start: "
                        + tl._sh("docker", "logs", "--tail", "5", cname, check=False).stderr[-300:]
                    )
                time.sleep(0.5)
        self.port = int(port)
        return cx

    def _connect(self):
        cx = self.psycopg.connect(
            host="127.0.0.1", port=self.port, user="postgres", password="bench", dbname=self.DBNAME, autocommit=True
        )
        cx.execute("LOAD 'age'")
        cx.execute('SET search_path = ag_catalog, "$user", public')
        return cx

    @classmethod
    def unavailable_reason(cls):
        import importlib.util
        import shutil
        import subprocess

        if importlib.util.find_spec("psycopg") is None:
            return "the psycopg package is not installed in this environment"
        if not shutil.which("docker"):
            return "docker is not available"
        r = subprocess.run(["docker", "image", "inspect", LOCAL_IMAGE], capture_output=True, text=True)
        return (
            None
            if r.returncode == 0
            else f"the image {LOCAL_IMAGE} is not present (docker build -t {LOCAL_IMAGE} -f experiments/Dockerfile.pgage experiments)"
        )

    # -- load
    def _label(self, kind, name):
        self.cx.execute(f"SELECT {'create_vlabel' if kind == 'v' else 'create_elabel'}(%s, %s)", (GRAPH, name))
        self.labels[name] = self.cx.execute(
            "SELECT id FROM ag_catalog.ag_label WHERE name = %s AND graph = (SELECT graphid FROM ag_catalog.ag_graph WHERE name = %s)",
            (name, GRAPH),
        ).fetchone()[0]

    def _gid(self, label, n):
        return (self.labels[label] << 48) | n

    def _copy_vertices(self, label, rows):
        gids, n = {}, 0
        with self.cx.cursor() as cur, cur.copy(f'COPY {GRAPH}."{label}" (id, properties) FROM STDIN') as cp:
            for props in rows:
                n += 1
                gids[props["id"]] = self._gid(label, n)
                cp.write_row((gids[props["id"]], json.dumps(props)))
        self.cx.execute(f"SELECT setval('{GRAPH}.\"{label}_id_seq\"', %s)", (max(n, 1),))
        return gids

    def _copy_edges(self, label, triples):
        n = 0
        with (
            self.cx.cursor() as cur,
            cur.copy(f'COPY {GRAPH}."{label}" (id, start_id, end_id, properties) FROM STDIN') as cp,
        ):
            for s, d, props in triples:
                n += 1
                cp.write_row((self._gid(label, n), s, d, json.dumps(props)))
        self.cx.execute(f"SELECT setval('{GRAPH}.\"{label}_id_seq\"', %s)", (max(n, 1),))

    def counts(self):
        one = lambda t: int(self.cx.execute(f'SELECT count(*) FROM {GRAPH}."{t}"').fetchone()[0])  # noqa: E731
        return {
            "person": one("Person"),
            "knows": one("KNOWS"),
            "message": one("Message"),
            "tag": one("Tag"),
            "has_tag": one("HAS_TAG"),
        }

    def load(self, data_dir, store):
        os.makedirs(store, exist_ok=True)
        tables = data.read_tables(data_dir)
        vol = f"gl_pgage_golden_{uuid.uuid4().hex[:8]}"
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, vol)
        t0 = time.time()
        cx0 = self._start(vol, None, self._flags())
        cx0.execute(f"CREATE DATABASE {self.DBNAME}")
        cx0.close()
        import psycopg

        raw = psycopg.connect(
            host="127.0.0.1", port=self.port, user="postgres", password="bench", dbname=self.DBNAME, autocommit=True
        )
        raw.execute("CREATE EXTENSION age")
        raw.close()
        self.cx = self._connect()
        self.labels = {}
        self.cx.execute("SELECT create_graph(%s)", (GRAPH,))
        for n in VERTEX_LABELS:
            self._label("v", n)
        for n in EDGE_LABELS:
            self._label("e", n)
        pg = self._copy_vertices("Person", ({"id": i, "first_name": f, "city": c} for i, f, c in tables["person"]))
        mg = self._copy_vertices("Message", ({"id": i} for i, _ in tables["message"]))
        tg = self._copy_vertices("Tag", ({"id": i} for (i,) in tables["tag"]))
        self._copy_edges("KNOWS", ((pg[a], pg[b], {"since": s}) for a, b, s in tables["knows"]))
        self._copy_edges("HAS_CREATOR", ((mg[m], pg[c], {}) for m, c in tables["message"]))
        self._copy_edges("HAS_TAG", ((mg[m], tg[t], {}) for m, t in tables["has_tag"]))
        for lab in VERTEX_LABELS:
            self.cx.execute(
                f'CREATE INDEX {lab.lower()}_id ON {GRAPH}."{lab}" USING btree (ag_catalog.agtype_access_operator(properties, \'"id"\'::agtype))'
            )
        self.cx.execute("ANALYZE")
        self.cx.execute("CHECKPOINT")
        rows = self.counts()
        build = time.time() - t0
        self.cx.close()
        self.cx = None
        tl._sh("docker", "stop", "-t", "120", self.cname)
        tl.remove_container(self.cname, check=True)
        self.cname = None
        with open(os.path.join(store, "store.json"), "w") as fh:
            json.dump({"volume": vol, "image": LOCAL_IMAGE}, fh)
        return {
            "build_s": build,
            "rows": rows,
            "volume": vol,
            "store_bytes": None,
            "bulk_path": self.BULK_PATH,
            "indexes": self.index_plan(),
        }

    def open(self, store, run_dir, writable):
        import subprocess

        vol = json.load(open(os.path.join(store, "store.json")))["volume"]
        self.run_vol = f"gl_pgage_run_{uuid.uuid4().hex[:10]}"
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, self.run_vol)
        r = subprocess.run(
            [
                "docker",
                "run",
                *tl.JOB_LABEL,
                "--rm",
                "--label",
                tl.LABEL,
                "--label",
                tl.RUN_LABEL,
                "--entrypoint",
                "cp",
                "-v",
                f"{vol}:/from:ro",
                "-v",
                f"{self.run_vol}:/to",
                LOCAL_IMAGE,
                "-a",
                "/from/.",
                "/to/",
            ],
            capture_output=True,
            text=True,
        )
        if r.returncode:
            self.clone_failed(r)
        self._start(self.run_vol, None, self._flags()).close()
        self.cx = self._connect()

    def version(self):
        return (
            "postgresql "
            + self.cx.execute("SHOW server_version").fetchone()[0]
            + " with age "
            + self.cx.execute("SELECT extversion FROM pg_extension WHERE extname = 'age'").fetchone()[0]
            + " image "
            + LOCAL_IMAGE
        )

    # -- reads
    def run(self, text, params=None, timeout_s=None):
        sql, cols = wrap(text, bool(params))
        if timeout_s:
            self.cx.execute(f"SET statement_timeout = {int(timeout_s * 1000)}")
        try:
            rows = self.cx.execute(sql, (json.dumps(params),) if params else None).fetchall()
        finally:
            if timeout_s:
                self.cx.execute("RESET statement_timeout")
        return [tuple(value(v) for v in r) for r in rows]

    def is_syntax_error(self, exc):
        e = self.psycopg.errors
        return (
            isinstance(exc, (e.SyntaxError, e.UndefinedFunction, e.FeatureNotSupported))
            or "syntax error" in str(exc).lower()
        )

    def cypher(self, qid, binding):
        timeout = PATH_ENUMERATION_TIMEOUT_S if qid == "G03" else None
        rows = self.run(CYPHER[qid], params_of(qid, binding), timeout)
        if qid == "G03":
            return (
                [(0,)] if binding[0] == binding[1] else [(int(rows[0][0]) if rows and rows[0][0] is not None else -1,)]
            )
        return [tuple(int(v) for v in r) for r in rows]

    def cypher_two_match(self, qid, binding):
        return [
            tuple(int(v) for v in r) for r in self.run(CYPHER_ALT["cypher_two_match"][qid], params_of(qid, binding))
        ]

    def levels(self, start, depth):
        """{person id: first level} out to `depth`, one `cypher()` call per level (the start excluded)."""
        seen, front = {start: 0}, [start]
        for d in range(1, depth + 1):
            new = [r[0] for r in self.run(LEVEL, {"f": front})]
            front = [k for k in dict.fromkeys(new) if k not in seen]
            seen.update({k: d for k in front})
            if not front:
                break
        return seen

    def bfs(self, qid, binding):
        if qid == "G03":
            a, b = binding
            return [(self.levels(a, DEPTH).get(b, -1),)] if a != b else [(0,)]
        if qid == "G04":
            return [(len(self.levels(binding[0], 4)) - 1,)]
        lv = self.levels(binding[0], 3)
        names = (
            {r[0] for r in self.run(NAMED, {"ids": [k for k in lv if k != binding[0]], "name": binding[1]})}
            if len(lv) > 1
            else set()
        )
        return sorted(((k, d) for k, d in lv.items() if k in names), key=lambda x: (x[1], x[0]))[:20]


CLASSES = (GraphPostgresAge,)
