"""LDBC SNB BI in the graph OLAP lane (design 3.5, humemai/mmdbbench#993): BI1 to BI20 on the whole SNB schema.

A data root of its own (`build`, from the BI `composite-merged-fk` files and the published substitution parameters), off unless a data root says it is SNB BI (`make-snb-bi`,
or `make-synth --suite snb_bi` for the stand-in). The files are the ones of the SNB Interactive root (`snb_data.NODES` and `EDGES`; instants are epoch milliseconds, UTC),
and `bindings.jsonl` holds the parameters. Only the initial snapshot is loaded: the daily batches of inserts and deletes of the official workload are not run.

Query texts (`snb_bi_queries/`): the Cypher of `ldbc_snb_bi` (Apache-2.0) in `cypher/`, unchanged, which Neo4j runs; an engine's own file of the same name replaces one, and
its `rewrite:` line says why. `sqlite/` is the reference: the official Umbra SQL ported to SQLite. `experiments/tools/check_snb_bi_reference.py` runs the official SQL text
itself on DuckDB and compares it with the reference on every binding. A query an engine cannot run ends `cannot express` with the engine's own error.

The expected answers are the SQLite reference's (`draw_params`): LDBC publishes BI answers for SF10 only.

These are workloads derived from LDBC SNB, not an LDBC Benchmark, and no figure from them is an LDBC Benchmark Result.
"""

import csv
import datetime as dt
import glob
import gzip
import heapq
import json
import os
import random
import re
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
for p_ in (HERE, os.path.dirname(HERE), os.path.join(os.path.dirname(HERE), "table_lanes")):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import memory_peak  # noqa: E402
import graph_data as data  # noqa: E402
import graph_engine_arcadedb as arcadedb  # noqa: E402
import graph_engine_bolt as bolt  # noqa: E402
import graph_engine_embedded as embedded  # noqa: E402
import graph_engine_humemdb as humem  # noqa: E402
import graph_engine_mongodb as mongo  # noqa: E402
import graph_snb as snb  # noqa: E402
import humemdb_pin  # noqa: E402
import snb_data as sd  # noqa: E402
import time_limits  # noqa: E402

SUITE = "snb_bi"
IDS = [f"BI{i}" for i in range(1, 21)]
QUERIES = os.path.join(HERE, "snb_bi_queries")
BINDINGS = "bindings.jsonl"
DAY, HOUR = 86_400_000, 3_600_000

# The columns of each answer, one letter each, from the official `common/result_mapping.py`: i integer, f float, s string, b boolean, t instant (epoch ms)
COLUMNS = {
    "BI1": "ibiifif", "BI2": "siii", "BI3": "istii", "BI4": "issti", "BI5": "iiiii", "BI6": "ii", "BI7": "si", "BI8": "iii", "BI9": "issii", "BI10": "isi",
    "BI11": "i", "BI12": "ii", "BI13": "iiif", "BI14": "iisi", "BI15": "f", "BI16": "iii", "BI17": "ii", "BI18": "iii", "BI19": "iif", "BI20": "ii",
}  # fmt: skip
TEMPORAL_PARAMS = ("datetime", "date", "dateA", "dateB", "startDate", "endDate")
PARAM_KINDS = {"ID": "int", "INT": "int", "STRING": "str", "STRING[]": "list", "DATE": "date", "DATETIME": "datetime"}


def instant(ms):
    return dt.datetime.fromtimestamp(ms // 1000, dt.UTC).replace(microsecond=(ms % 1000) * 1000)


def millis(value):
    """Epoch milliseconds (UTC) of a date, a datetime, a driver's temporal value or an ISO text; a naive one is UTC."""
    if isinstance(value, int):
        return value
    if hasattr(value, "to_native"):
        value = value.to_native()
    if not isinstance(value, dt.date):  # a text, or ArcadeDB's temporal object, whose text is ISO
        value = str(value)
    if isinstance(value, str):
        value = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    if not isinstance(value, dt.datetime):
        value = dt.datetime(value.year, value.month, value.day)
    if value.tzinfo is None:
        value = value.replace(tzinfo=dt.UTC)
    return (value - dt.datetime(1970, 1, 1, tzinfo=dt.UTC)) // dt.timedelta(milliseconds=1)


_CONVERT = {
    "i": int,
    "f": lambda v: float(f"{float(v):.9g}"),  # sums of floats differ in the last bits between engines
    "s": str,
    "b": bool,
    "t": millis,
}


def canonical(q, rows):
    """Rows as lists of plain values, in the engine's order (every query states a total order)."""
    kinds = COLUMNS[q]
    out = []
    for r in rows:
        if len(r) != len(kinds):
            raise ValueError(f"{q}: {len(r)} columns, expected {len(kinds)}: {r!r}"[:300])
        out.append([None if v is None else _CONVERT[k](v) for k, v in zip(kinds, r)])
    return out


# ---------------------------------------------------------------- the data root


def _read_parameters(folder):
    """{query id: [(variant, {name: value})]} of the published `bi-<n>[ab].csv` files."""
    out = {q: [] for q in IDS}
    for path in sorted(glob.glob(os.path.join(folder, "bi-*.csv"))):
        variant = os.path.basename(path)[3:-4]
        with open(path, encoding="utf-8") as fh:
            rd = csv.reader(fh, delimiter="|", quoting=csv.QUOTE_NONE)
            header = [h.split(":") for h in next(rd)]
            for r in rd:
                p = {}
                for (name, kind), text in zip(header, r):
                    k = PARAM_KINDS[kind]
                    p[name] = (
                        int(text)
                        if k == "int"
                        else text.split(";")
                        if k == "list"
                        else text
                        if k == "str"
                        else millis(text)
                    )
                out["BI" + variant.rstrip("ab")].append((variant, p))
    missing = [q for q in IDS if not out[q]]
    if missing:
        raise SystemExit(f"{folder}: no parameters of {', '.join(missing)}")
    return out


# The published parameters of SF1, by position in their file: the first five of a variant that return rows on the SF1 initial snapshot, where the first five of the file do not all
# do so. Of 400 published sets, BI16a has 31 that return rows, BI17 has 68, BI16b and BI20a have none: those two keep the first five of the file, and an empty answer is their
# right answer. `tools/pick_snb_bi_parameters.py` finds these positions again.
PICKS = {"1": {"10b": (0, 5, 6, 10, 13), "14b": (0, 2, 3, 4, 5), "16a": (30, 58, 74, 78, 84), "17": (3, 4, 12, 13, 16)}}


def _sample(rows, per_variant, picks=None):
    """`per_variant` rows of each parameter file, the positions of `picks` first and then the others in the order of the file, the two variants of a query taking turns (the first bindings `qualify` checks cover both)."""
    by = {}
    for variant, p in rows:
        by.setdefault(variant, []).append({"variant": variant, "p": p})
    taken = []
    for variant, v in sorted(by.items()):
        first = list((picks or {}).get(variant, ()))
        order = first + [i for i in range(len(v)) if i not in first]
        taken.append([v[i] for i in order[:per_variant]])
    return [x[i] for i in range(per_variant) for x in taken if i < len(x)]


def _finish(root, writer, bindings, generator):
    with open(os.path.join(root, BINDINGS), "w", encoding="utf-8") as fh:
        for q in IDS:
            for b in bindings[q]:
                fh.write(json.dumps({"q": q, **b}, ensure_ascii=False) + "\n")
    return writer.finish([], {**generator, "suite": SUITE}, extra=[BINDINGS])


def build(snapshot, parameters, root, sf, per_variant=5):
    """The data root of an unpacked `bi-sf<N>-composite-merged-fk` folder (`snapshot`: its `.../initial_snapshot`) and the unpacked `parameters-sf<N>` folder."""
    w = sd._Writer(root)

    def read(folder, name):
        parts = sorted(glob.glob(os.path.join(snapshot, folder, name, "part-*.csv*")))
        if not parts:
            raise SystemExit(f"{snapshot}/{folder}/{name}: no part file")
        for path in parts:
            with _open(path) as fh:
                rd = csv.reader(fh, delimiter="|", quoting=csv.QUOTE_NONE)
                # the published SF1 files name the columns of Person_hasInterest_Tag `personId` and `interestId`, the SF0.1 ones `PersonId` and `TagId`
                head = [{"personId": "PersonId", "interestId": "TagId"}.get(h, h) for h in next(rd)]
                for r in rd:
                    if len(r) != len(head):
                        raise SystemExit(f"{path}: a row of {len(r)} fields under {len(head)} columns")
                    yield dict(zip(head, r))

    def node(r, label):
        out = []
        for c, _ in sd.columns(label):
            v = r[{"speaks": "language"}.get(c, c)]
            if c in ("creationDate", "birthday"):
                v = millis(v)
            elif c in ("speaks", "email"):
                v = v.split(";") if v else []
            out.append(v)
        return out

    for label in ("City", "Country", "Continent"):
        w.put(label, ([r["id"], r["name"]] for r in read("static", "Place") if r["type"] == label))
    for f, kind in (("City_isPartOf_Country", "City"), ("Country_isPartOf_Continent", "Country")):
        w.put(f, ([r["id"], r["PartOfPlaceId"]] for r in read("static", "Place") if r["type"] == kind))
    for label in ("University", "Company"):
        w.put(label, ([r["id"], r["name"]] for r in read("static", "Organisation") if r["type"] == label))
    for f, kind in (("University_isLocatedIn_City", "University"), ("Company_isLocatedIn_Country", "Company")):
        w.put(f, ([r["id"], r["LocationPlaceId"]] for r in read("static", "Organisation") if r["type"] == kind))
    w.put("TagClass", ([r["id"], r["name"]] for r in read("static", "TagClass")))
    w.put(
        "TagClass_isSubclassOf_TagClass",
        ([r["id"], r["SubclassOfTagClassId"]] for r in read("static", "TagClass") if r["SubclassOfTagClassId"]),
    )
    w.put("Tag", ([r["id"], r["name"]] for r in read("static", "Tag")))
    w.put("Tag_hasType_TagClass", ([r["id"], r["TypeTagClassId"]] for r in read("static", "Tag")))
    for label in ("Person", "Forum", "Post", "Comment"):
        w.put(label, (node(r, label) for r in read("dynamic", label)))
    w.put("Person_isLocatedIn_City", ([r["id"], r["LocationCityId"]] for r in read("dynamic", "Person")))
    w.put(
        "Forum_hasModerator_Person",
        ([r["id"], r["ModeratorPersonId"]] for r in read("dynamic", "Forum") if r["ModeratorPersonId"]),
    )
    for label in ("Post", "Comment"):
        w.put(f"{label}_hasCreator_Person", ([r["id"], r["CreatorPersonId"]] for r in read("dynamic", label)))
        w.put(f"{label}_isLocatedIn_Country", ([r["id"], r["LocationCountryId"]] for r in read("dynamic", label)))
    w.put("Forum_containerOf_Post", ([r["ContainerForumId"], r["id"]] for r in read("dynamic", "Post")))
    for f, col in (("Comment_replyOf_Post", "ParentPostId"), ("Comment_replyOf_Comment", "ParentCommentId")):
        w.put(f, ([r["id"], r[col]] for r in read("dynamic", "Comment") if r[col]))
    for name, columns in (
        ("Forum_hasTag_Tag", ("ForumId", "TagId")),
        ("Post_hasTag_Tag", ("PostId", "TagId")),
        ("Comment_hasTag_Tag", ("CommentId", "TagId")),
        ("Person_hasInterest_Tag", ("PersonId", "TagId")),
    ):
        w.put(name, ([r[c] for c in columns] for r in read("dynamic", name)))
    for name, source, columns, prop in (
        ("Forum_hasMember_Person", "Forum_hasMember_Person", ("ForumId", "PersonId"), "creationDate"),
        ("Person_knows_Person", "Person_knows_Person", ("Person1Id", "Person2Id"), "creationDate"),
        ("Person_likes_Post", "Person_likes_Post", ("PersonId", "PostId"), "creationDate"),
        ("Person_likes_Comment", "Person_likes_Comment", ("PersonId", "CommentId"), "creationDate"),
        ("Person_studyAt_University", "Person_studyAt_University", ("PersonId", "UniversityId"), "classYear"),
        ("Person_workAt_Company", "Person_workAt_Company", ("PersonId", "CompanyId"), "workFrom"),
    ):
        w.put(
            name,
            (
                [r[columns[0]], r[columns[1]], millis(r[prop]) if prop == "creationDate" else r[prop]]
                for r in read("dynamic", source)
            ),
        )

    picks = PICKS.get(f"{float(sf):g}", {})  # "1.0" is SF1 too
    bindings = {q: _sample(rows, per_variant, picks) for q, rows in _read_parameters(parameters).items()}
    generator = {"kind": "ldbc", "name": "graph_snb_bi.build", "sf": str(sf), "per_variant": per_variant}
    return _finish(root, w, bindings, {**generator, "positions": {k: list(v) for k, v in picks.items()}})


def _open(path):
    return (
        gzip.open(path, "rt", newline="", encoding="utf-8")
        if path.endswith(".gz")
        else open(path, newline="", encoding="utf-8")
    )


def bindings(root):
    out = {q: [] for q in IDS}
    with open(os.path.join(root, BINDINGS), encoding="utf-8") as fh:
        for line in fh:
            o = json.loads(line)
            out[o["q"]].append(o["p"])
    return out


def suite_of(root):
    return sd.suite_of(root)


def scale_name(root, profile):
    with open(os.path.join(root, "inputs.json")) as fh:
        sf = json.load(fh)["generator"].get("sf")
    if sf is None:
        size = profile
    elif float(sf) >= 10:
        size = "large"
    else:
        size = "small" if float(sf) == 1 else f"sf{sf}"
    return f"snbbi_{size}"


def positive_bindings(sqlite, *, include_bi20=False):
    """Extra checks on the stand-in only. Never change the workload's binding file."""
    q = sqlite.cx.execute
    name, day = q(
        "SELECT t.name, m.creationDate / 86400000, count(*) n FROM Tag t JOIN Message_hasTag_Tag mt ON mt.TagId = t.id JOIN Message m USING (MessageId) "
        "GROUP BY 1, 2 ORDER BY n DESC, 1, 2"
    ).fetchone()[:2]
    ms = day * DAY
    both = {"tagA": name, "dateA": ms, "tagB": name, "dateB": ms, "maxKnowsLimit": 1000}
    if not sqlite.sql("BI16", both):
        raise ValueError("no matching day for BI16")
    cases = {"BI16": both}
    for (tag,) in q("SELECT name FROM Tag ORDER BY name").fetchall():
        candidate = {"tag": tag, "delta": 0}
        if sqlite.sql("BI17", candidate):
            cases["BI17"] = candidate
            break
    else:
        raise ValueError("no matching tag for BI17")
    if include_bi20:
        # A weighted edge to a company employee guarantees a reachable target other than the start.
        employers = dict(
            q(
                "SELECT w.PersonId, min(c.name) FROM Person_workAt_Company w JOIN Company c ON c.id = w.CompanyId GROUP BY 1"
            ).fetchall()
        )
        for person, employee, _ in sorted(q(sql_text("BI20")).fetchall()):
            if person != employee and employee in employers:
                cases["BI20"] = {"person2Id": person, "company": employers[employee]}
                break
        else:
            raise ValueError("no reachable employee for BI20")
    return cases


def draw_params(root, work):
    """The bindings of every cell and their answers from the SQLite reference."""
    params = bindings(root)
    store = tempfile.mkdtemp(prefix="snb-bi-reference-", dir=work)
    try:
        eng = ENGINES["sqlite"](cpus="0-1", mem_gb=2)
        eng.load(root, store)
        eng.open(store, os.path.join(store, "run"), False)
        golden = {q: [eng.sql(q, p) for p in params[q]] for q in IDS}
        eng.close()
    finally:
        shutil.rmtree(store)
    params["warm"] = dict.fromkeys(IDS, 0)
    return params, golden


# ---------------------------------------------------------------- the engines


def cypher_file(name, port=None):
    """(text, why it was changed or None): the engine's own file when `port` has one, else the official one."""
    for folder in ([port] if port else []) + ["cypher"]:
        path = os.path.join(QUERIES, folder, name + ".cypher")
        if os.path.exists(path):
            with open(path, encoding="utf-8") as fh:
                text = fh.read()
            why = re.search(r"^// rewrite: (.*)$", text, re.M)
            return text, why.group(1) if why else None
    raise FileNotFoundError(name)


def cypher_text(q, port=None):
    return cypher_file(f"bi-{q[2:]}", port)


def sql_text(q):
    with open(os.path.join(QUERIES, "sqlite", q + ".sql"), encoding="utf-8") as fh:
        return fh.read()


def query_texts():
    """Every query text of the suite as markdown (`print-queries --data-root <an SNB BI data root>`): the SQL of the reference, then each text an engine runs."""
    out = ["# Query texts of the SNB BI cells", "", "`graph_lanes/snb_bi_queries/`.", ""]
    for q in IDS:
        out += [f"## {q}", "", "SQLite", "", "```sql", sql_text(q).rstrip(), "```", ""]
        out += [
            t for title, lang, text in _engine_texts(q) for t in (title, "", f"```{lang}\n{text.rstrip()}\n```", "")
        ]
    return "\n".join(out)


ENGINE_FOLDERS = (
    ("ArcadeDB", "arcadedb"),
    ("LadybugDB", "ladybug"),
    ("HumemDB", "humemdb"),
    ("ArangoDB", "arangodb"),
    ("SurrealDB", "surrealdb"),
    ("MongoDB", "mongodb"),
)


def _engine_texts(q):
    """The official text (Neo4j, and every engine with no file of its own), then each engine's own texts."""
    yield "Neo4j (official)", "cypher", cypher_text(q)[0]
    n = q[2:]
    for title, folder in ENGINE_FOLDERS:
        found = []
        for stem in (f"bi-{n}-create-graph", f"bi-{n}"):
            for path in sorted(glob.glob(os.path.join(QUERIES, folder, stem + ".*"))):
                with open(path, encoding="utf-8") as fh:
                    text, lang = fh.read(), path.rsplit(".", 1)[1]
                if folder == "humemdb":  # as HumemDB receives it
                    text = snb.humem_tables(text) if lang == "sql" else snb.humem_labels(text)
                found.append((os.path.basename(path), lang, text))
        official = cypher_text(q)[0]
        if folder == "humemdb" and not any(os.path.splitext(f)[0] == f"bi-{n}" for f, _, _ in found):
            if snb.humem_labels(official) != official:
                found.append((f"bi-{n}.cypher", "cypher", snb.humem_labels(official)))
        for name, lang, text in found:
            yield f"{title}, `{name}`", lang, text


class Bi:
    """What every SNB BI class shares: the answer in canonical form, compared as a whole. `bi_rows(q, params)` is the engine's."""

    PORT = None

    @classmethod
    def form(cls, q):
        """The query language of the cell; the method of that name runs it."""
        return cls.QUERY_FORM

    def equal(self, got, want):
        return got == want

    def answer(self, q, params):
        return canonical(q, self.bi_rows(q, params))


# -- the reference: SQLite, the tables of the official Umbra schema (with its `Message` table: every post and comment with the root post of its thread)

SQL_SCHEMA = [
    "CREATE TABLE Country (id INTEGER PRIMARY KEY, name text)",
    "CREATE TABLE City (id INTEGER PRIMARY KEY, name text, PartOfCountryId int)",
    "CREATE TABLE Company (id INTEGER PRIMARY KEY, name text)",
    "CREATE TABLE TagClass (id INTEGER PRIMARY KEY, name text)",
    "CREATE TABLE Tag (id INTEGER PRIMARY KEY, name text, TypeTagClassId int)",
    "CREATE TABLE Person (id INTEGER PRIMARY KEY, creationDate int, firstName text, lastName text, LocationCityId int)",
    "CREATE TABLE Forum (id INTEGER PRIMARY KEY, creationDate int, title text, ModeratorPersonId int)",
    "CREATE TABLE Message (MessageId INTEGER PRIMARY KEY, creationDate int, RootPostId int, RootPostLanguage text, content text, length int, CreatorPersonId int, ContainerForumId int, ParentMessageId int)",
    "CREATE TABLE Message_hasTag_Tag (MessageId int, TagId int)",
    "CREATE TABLE Person_likes_Message (PersonId int, MessageId int)",
    "CREATE TABLE Person_knows_Person (Person1Id int, Person2Id int, creationDate int)",
    "CREATE TABLE Person_hasInterest_Tag (PersonId int, TagId int)",
    "CREATE TABLE Person_studyAt_University (PersonId int, UniversityId int, classYear int)",
    "CREATE TABLE Person_workAt_Company (PersonId int, CompanyId int)",
    "CREATE TABLE Forum_hasMember_Person (ForumId int, PersonId int)",
    "CREATE TABLE Continent (id INTEGER PRIMARY KEY, name text)",
    "CREATE TABLE University (id INTEGER PRIMARY KEY, name text)",
]
# Files no query reads: stored as they are, so that the load holds the whole snapshot and can be checked against the manifest
SQL_UNREAD = (
    "Country_isPartOf_Continent", "TagClass_isSubclassOf_TagClass", "University_isLocatedIn_City", "Company_isLocatedIn_Country",
    "Post_isLocatedIn_Country", "Comment_isLocatedIn_Country", "Forum_hasTag_Tag",
)  # fmt: skip
SQL_SCHEMA += [f"CREATE TABLE {name} (src int, dst int)" for name in SQL_UNREAD]
# The secondary indexes of SNB BI on values, besides each database's own keys and traversal indexes: the official Neo4j ones and `Company.name`, which BI20 looks up.
# Every database that has a secondary index builds this set, in its own schema. LadybugDB has no secondary index on a property.
BI_INDEXED = [
    ("Country", "name"), ("Company", "name"), ("Tag", "name"), ("TagClass", "name"), ("Person", "firstName"),
    ("Message", "creationDate"), ("Forum", "creationDate"), ("KNOWS", "creationDate"),
]  # fmt: skip
SQL_INDEXES = [
    "City (PartOfCountryId)", "Country (name)", "Company (name)", "TagClass (name)", "Tag (name)", "Tag (TypeTagClassId)", "Person (LocationCityId)",
    "Forum (ModeratorPersonId)", "Message (CreatorPersonId)", "Message (ContainerForumId)", "Message (ParentMessageId)", "Message (creationDate)", "Message (RootPostId)",
    "Message_hasTag_Tag (TagId, MessageId)", "Message_hasTag_Tag (MessageId, TagId)", "Person_likes_Message (MessageId, PersonId)", "Person_likes_Message (PersonId, MessageId)",
    "Person_knows_Person (Person1Id, Person2Id)", "Person_hasInterest_Tag (TagId, PersonId)", "Person_studyAt_University (PersonId)",
    "Person_studyAt_University (UniversityId)", "Person_workAt_Company (CompanyId)", "Forum_hasMember_Person (ForumId, PersonId)",
    "Person (firstName)", "Forum (creationDate)", "Person_knows_Person (creationDate)",
]  # fmt: skip


class BiSQLite(Bi):
    QUERY_FORM = "sql"
    FILE = "snb_bi.sqlite"
    BULK_PATH = (
        "`executemany` in one transaction into the tables of the official Umbra schema, then the indexes and `ANALYZE`"
    )

    def rewrite_of(self, q):
        return re.search(r"^-- rewrite: (.*)$", sql_text(q), re.M).group(1)

    def read_input(self, data_dir):
        return data_dir

    def load(self, data_dir, store):
        import sqlean as sqlite3  # the pinned SQLite, sqlite_pin.py

        os.makedirs(store, exist_ok=True)
        path = os.path.join(store, self.FILE)
        for suffix in ("", "-wal", "-shm"):
            if os.path.exists(path + suffix):
                os.remove(path + suffix)
        cx = sqlite3.connect(path, isolation_level=None, timeout=time_limits.QUERY_LIMIT_S)
        cx.execute("PRAGMA journal_mode=WAL")
        cx.execute("PRAGMA synchronous=OFF")
        t0 = time.time()
        memory_peak.stage("data")
        cx.execute("BEGIN")
        for s in SQL_SCHEMA:
            cx.execute(s)
        _sql_fill(cx, data_dir)
        memory_peak.stage("index")
        for i, s in enumerate(SQL_INDEXES):
            cx.execute(f"CREATE INDEX ix_{i} ON {s}")
        cx.execute("COMMIT")
        memory_peak.stage("finish")
        cx.execute("ANALYZE")
        cx.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        build_s = time.time() - t0
        memory_peak.stage("check")
        stored = _sql_counts(cx)
        cx.close()
        snb.check_counts("sqlite load", stored, snb.manifest_counts(data_dir))
        return {
            "build_s": build_s,
            "rows": stored,
            "store_apparent_bytes": os.path.getsize(path),
            "bulk_path": self.BULK_PATH,
            "indexes": ["the foreign keys, and the names and creation dates the queries look up"],
        }

    def bi_rows(self, q, params):
        params = {k: json.dumps(v) if isinstance(v, list) else v for k, v in params.items()}
        text = sql_text(q)
        if q == "BI15":
            return [(self._cheapest(text, params, [params["person1Id"]], {params["person2Id"]}),)]
        if q == "BI19":
            people = "SELECT id FROM Person WHERE LocationCityId = ?"
            starts = [r[0] for r in self.cx.execute(people, (params["city1Id"],))]
            goals = {r[0] for r in self.cx.execute(people, (params["city2Id"],))}
            graph = self._graph(text, {})
            found = [(a, b, d) for a in starts for b, d in _dijkstra(graph, a, goals).items()]
            best = min((d for _, _, d in found), default=None)
            return sorted((a, b, d) for a, b, d in found if d == best)
        if q == "BI20":
            staff = (
                "SELECT w.PersonId FROM Person_workAt_Company w JOIN Company c ON c.id = w.CompanyId WHERE c.name = ?"
            )
            goals = {r[0] for r in self.cx.execute(staff, (params["company"],))} - {params["person2Id"]}
            found = _dijkstra(self._graph(text, {}), params["person2Id"], goals)  # the weights are symmetric
            best = min(found.values(), default=None)
            return sorted((a, d) for a, d in found.items() if d == best)[:20]
        return self.cx.execute(text, params).fetchall()

    def _graph(self, text, params):
        graph = {}
        for a, b, w in self.cx.execute(text, params):
            graph.setdefault(a, []).append((b, w))
        return graph

    def _cheapest(self, text, params, starts, goals):
        graph = self._graph(text, params)
        return min((d for a in starts for d in _dijkstra(graph, a, goals).values()), default=-1.0)

    def sql(self, q, params):
        return self.answer(q, params)


def _dijkstra(graph, source, goals):
    """{goal: distance} of the goals that are reached from `source`, stopping when the nearest of them and all goals at its distance are settled."""
    dist, found, best = {source: 0}, {}, None
    heap = [(0, source)]
    while heap:
        d, x = heapq.heappop(heap)
        if best is not None and d > best + 1e-9:
            break
        if d > dist[x]:
            continue
        if x in goals:
            found[x] = d
            best = d if best is None else best
        for y, w in graph.get(x, ()):
            nd = d + w
            if y not in dist or nd < dist[y]:
                dist[y] = nd
                heapq.heappush(heap, (nd, y))
    return found


def _sql_fill(cx, root):
    """Fill the reference tables."""

    def put(table, rows_):
        rows_ = list(rows_)
        if rows_:
            cx.executemany(f"INSERT INTO {table} VALUES ({', '.join('?' * len(rows_[0]))})", rows_)

    def mapping(name):
        return dict(sd.rows(root, name))

    put("Country", sd.rows(root, "Country"))
    part = mapping("City_isPartOf_Country")
    put("City", ([i, n, part.get(i)] for i, n in sd.rows(root, "City")))
    put("Company", sd.rows(root, "Company"))
    put("TagClass", sd.rows(root, "TagClass"))
    types = mapping("Tag_hasType_TagClass")
    put("Tag", ([i, n, types.get(i)] for i, n in sd.rows(root, "Tag")))
    city = mapping("Person_isLocatedIn_City")
    put("Person", ([r[0], r[5], r[1], r[2], city.get(r[0])] for r in sd.rows(root, "Person")))
    moderator = mapping("Forum_hasModerator_Person")
    put("Forum", ([i, created, title, moderator.get(i)] for i, title, created in sd.rows(root, "Forum")))
    creator = {**mapping("Post_hasCreator_Person"), **mapping("Comment_hasCreator_Person")}
    container = {post: forum for forum, post in sd.rows(root, "Forum_containerOf_Post")}
    parent = {**mapping("Comment_replyOf_Post"), **mapping("Comment_replyOf_Comment")}
    posts = {}
    for i, _, created, _, _, language, content, length in sd.rows(root, "Post"):
        posts[i] = (language, container.get(i))
        put("Message", [[i, created, i, language, content, length, creator.get(i), container.get(i), None]])
    comments = list(sd.rows(root, "Comment"))
    roots = {}

    def root_of(i):
        chain = []
        while i not in posts and i not in roots:
            chain.append(i)
            i = parent[i]
        r = i if i in posts else roots[i]
        for c in chain:
            roots[c] = r
        return r

    put(
        "Message",
        (
            [
                i,
                created,
                root_of(i),
                *posts[root_of(i)][:1],
                content,
                length,
                creator.get(i),
                posts[root_of(i)][1],
                parent[i],
            ]
            for i, created, _, _, content, length in comments
        ),
    )
    for f in ("Post_hasTag_Tag", "Comment_hasTag_Tag"):
        put("Message_hasTag_Tag", sd.rows(root, f))
    for f in ("Person_likes_Post", "Person_likes_Comment"):
        put("Person_likes_Message", ([a, b] for a, b, _ in sd.rows(root, f)))
    put("Person_knows_Person", (e for a, b, c in sd.rows(root, "Person_knows_Person") for e in ((a, b, c), (b, a, c))))
    put("Person_hasInterest_Tag", sd.rows(root, "Person_hasInterest_Tag"))
    put("Person_studyAt_University", sd.rows(root, "Person_studyAt_University"))
    put("Person_workAt_Company", ([a, b] for a, b, _ in sd.rows(root, "Person_workAt_Company")))
    put("Forum_hasMember_Person", ([a, b] for a, b, _ in sd.rows(root, "Forum_hasMember_Person")))
    for name in ("Continent", "University", *SQL_UNREAD):
        put(name, sd.rows(root, name))


def _sql_counts(cx):
    """{label or type: rows the reference stores}, in the manifest's names."""

    def n(table, where=""):
        return cx.execute(f"SELECT count(*) FROM {table} {where}").fetchone()[0]

    def has(table, column, where=""):
        return n(table, f"WHERE {column} IS NOT NULL {where}")

    located = (
        "University_isLocatedIn_City",
        "Company_isLocatedIn_Country",
        "Post_isLocatedIn_Country",
        "Comment_isLocatedIn_Country",
    )
    return {
        **{
            t: n(t)
            for t in ("City", "Country", "Continent", "University", "Company", "TagClass", "Tag", "Person", "Forum")
        },
        "Post": n("Message", "WHERE ParentMessageId IS NULL"),
        "Comment": n("Message", "WHERE ParentMessageId IS NOT NULL"),
        "IS_PART_OF": has("City", "PartOfCountryId") + n("Country_isPartOf_Continent"),
        "IS_SUBCLASS_OF": n("TagClass_isSubclassOf_TagClass"),
        "HAS_TYPE": has("Tag", "TypeTagClassId"),
        "IS_LOCATED_IN": has("Person", "LocationCityId") + sum(n(t) for t in located),
        "HAS_CREATOR": has("Message", "CreatorPersonId"),
        "REPLY_OF": has("Message", "ParentMessageId"),
        "CONTAINER_OF": has("Message", "ContainerForumId", "AND ParentMessageId IS NULL"),
        "HAS_MODERATOR": has("Forum", "ModeratorPersonId"),
        "HAS_MEMBER": n("Forum_hasMember_Person"),
        "HAS_TAG": n("Message_hasTag_Tag") + n("Forum_hasTag_Tag"),
        "HAS_INTEREST": n("Person_hasInterest_Tag"),
        "KNOWS": n("Person_knows_Person") // 2,  # stored in both directions
        "LIKES": n("Person_likes_Message"),
        "STUDY_AT": n("Person_studyAt_University"),
        "WORK_AT": n("Person_workAt_Company"),
    }


# -- Neo4j: the official texts, unchanged, with the APOC and GDS plugins that the pinned image ships

NEO4J_PLUGINS = '["apoc","graph-data-science"]'
NEO4J_TEMPORAL = {"creationDate": "DATETIME", "birthday": "DATE"}
NEO4J_INDEXES = [  # the official `neo4j/ddl/indices.cypher`; the indexes on `id` are the lane's own
    "FOR (n:Country) ON (n.name)",
    "FOR (n:Company) ON (n.name)",  # not in the official file: `BI_INDEXED`
    "FOR (n:Person) ON (n.firstName)",
    "FOR (n:Tag) ON (n.name)",
    "FOR (n:TagClass) ON (n.name)",
    "FOR (n:Message) ON (n.creationDate)",
    "FOR (n:Post) ON (n.creationDate)",
    "FOR (n:Forum) ON (n.creationDate)",
    "FOR ()-[e:KNOWS]-() ON (e.creationDate)",
]
NEO4J_PRECOMPUTED = ("BI19", "BI20")  # the official run builds their weighted graph once, before the reads
NEO4J_PLUGIN_NOTES = {
    "BI10": "the official text calls Neo4j's APOC Core plugin (Apache-2.0), shipped in the image",
    **dict.fromkeys(
        ("BI15", "BI19", "BI20"),
        "the official text calls Neo4j's Graph Data Science plugin, Community Edition (at most 4 cores), shipped in the image",
    ),
}


def _iso(name, ms):
    text = instant(ms).isoformat(timespec="milliseconds")
    return text[:10] if name == "birthday" else text


class BiNeo4j(Bi, snb.SnbNeo4j):
    GRAPH15 = "bi15"  # the name BI15's official text gives its GDS graph; concurrent clients need one each

    def client_connect(self, writes):
        super().client_connect(writes)
        if writes:
            self.GRAPH15 = f"bi15_{os.getpid()}"

    def rewrite_of(self, q):
        return None  # the official texts, unchanged

    def note_of(self, q):
        return NEO4J_PLUGIN_NOTES.get(q)

    def write_import_files(self, root, out):
        os.makedirs(out, exist_ok=True)

        def put(name, header, records):
            path = os.path.join(out, name + ".csv")
            with open(path, "w", newline="", encoding="utf-8") as fh:
                w = csv.writer(fh)
                w.writerow(header)
                for r in records:
                    w.writerow(";".join(v) if isinstance(v, list) else v for v in r)
            os.chmod(path, 0o644)

        for label in sd.NODES:
            cols = sd.columns(label)
            header = [
                f"id:ID({snb.BASES[label]})"
                if c == "id"
                else f"{c}:{NEO4J_TEMPORAL[c]}"
                if c in NEO4J_TEMPORAL
                else c + snb.NEO4J_TYPES[k]
                for c, k in cols
            ]
            put(
                label,
                header,
                (
                    [_iso(c, v) if c in NEO4J_TEMPORAL else v for (c, _), v in zip(cols, r)]
                    for r in sd.rows(root, label)
                ),
            )
        for f, _, a, b, prop in sd.EDGES:
            when = prop in ("creationDate", "joinDate")
            header = [f":START_ID({snb.BASES[a]})", f":END_ID({snb.BASES[b]})"] + (
                [f"{prop}:{'DATETIME' if when else 'LONG'}"] if prop else []
            )
            put(f, header, ([r[0], r[1], _iso(prop, r[2])] if when else r for r in sd.rows(root, f)))
        os.chmod(out, 0o755)

    def await_indexes(self, s):
        for text in NEO4J_INDEXES:
            s.run(f"CREATE INDEX {text}").consume()
        bolt.GraphNeo4j.await_indexes(self, s)

    def server_env(self):
        return {**super().server_env(), "NEO4J_PLUGINS": NEO4J_PLUGINS}

    def open(self, store, run_dir, writable):
        """The official run builds the two weighted GDS graphs once, before the reads. They live in the server's memory, so they are built at every open,
        outside every qualified, timed, or capped execution; their time is preparation (`graph_projection_s` on the row), as the other engines' weight edges are
        part of the load."""
        super().open(store, run_dir, writable)
        t0 = time.time()
        for q in NEO4J_PRECOMPUTED:
            for step in ("drop", "create"):
                self.run(cypher_file(f"bi-{q[2:]}-{step}-graph")[0], {})
        self.projection_s = time.time() - t0

    def run_stats(self):
        return {**super().run_stats(), "graph_projection_s": self.projection_s}

    def native(self, params):
        """As the official driver (`neo4j/queries.py`): a date parameter is a datetime at midnight UTC."""
        return {k: instant(v) if k in TEMPORAL_PARAMS else v for k, v in params.items()}

    def bi_rows(self, q, params):
        text = cypher_text(q)[0].replace("'bi15'", f"'{self.GRAPH15}'")
        return self.run(text, self.native(params))

    def cypher(self, q, params):
        return self.answer(q, params)


# -- ArcadeDB: the official texts where ArcadeDB runs them; the instants are `DATETIME` properties


class BiArcade(Bi, snb.SnbArcade):
    PORT = "arcadedb"
    ARM = "on"  # only BI15 writes, to an edge type outside the Graph Analytical View, so the view is built as in the lane's other read cells
    VERTEX_TYPES = list(dict.fromkeys([*snb.SnbArcade.SUPERS, *sd.NODES]))
    # every type, the super types too: the planner uses a view only when it covers them all
    WEIGHTS = ["BI19_WEIGHT", "BI20_WEIGHT"]  # the weights of BI19 and BI20, built in the load from the loaded graph
    EDGE_TYPES = [*sd.TYPES, *WEIGHTS]
    GAV_VERTEX_TYPES, GAV_EDGE_TYPES = set(VERTEX_TYPES), set(EDGE_TYPES)
    GAV_DDL = (
        f"CREATE GRAPH ANALYTICAL VIEW {arcadedb.GAV_NAME} VERTEX TYPES ({', '.join(VERTEX_TYPES)}) EDGE TYPES ({', '.join(EDGE_TYPES)}) "
        "PROPERTIES (id, name, creationDate, length, language) EDGE PROPERTIES (weight) UPDATE MODE OFF"
    )
    SCHEMA = [
        s
        for s in snb.SnbArcade.SCHEMA
        if not s.startswith("CREATE PROPERTY Message.creationDate")
        and not s.startswith("CREATE INDEX ON Message (creationDate)")
    ] + [
        "CREATE PROPERTY Message.creationDate DATETIME",
        "CREATE PROPERTY Person.creationDate DATETIME",
        "CREATE PROPERTY Forum.creationDate DATETIME",
        "CREATE PROPERTY KNOWS.creationDate DATETIME",
        "CREATE INDEX ON Message (creationDate) NOTUNIQUE",
        "CREATE INDEX ON Forum (creationDate) NOTUNIQUE",
        "CREATE INDEX ON KNOWS (creationDate) NOTUNIQUE",
        "CREATE PROPERTY Company.name STRING",
        "CREATE INDEX ON Company (name) NOTUNIQUE",
        "CREATE EDGE TYPE BI19_WEIGHT",
        "CREATE EDGE TYPE BI20_WEIGHT",
        # declared, so that the view can hold them: BI19 and BI20 then do not read each edge record
        "CREATE PROPERTY BI19_WEIGHT.weight DOUBLE",
        "CREATE PROPERTY BI20_WEIGHT.weight DOUBLE",
        # written and deleted by BI15 itself; not in the view, which a write to one of its types would make stale
        "CREATE EDGE TYPE BI15_WEIGHT",
    ]

    def after_load(self, plan):
        memory_peak.stage("finish")
        for q in ("19", "20"):
            self.cy_write(cypher_file(f"bi-{q}-create-graph", self.PORT)[0], {})

    WRITING = ("BI15",)  # its text writes the weights of its dates, reads them and deletes them, in one transaction

    def rewrite_of(self, q):
        return cypher_text(q, self.PORT)[1]

    def native(self, params):
        if hasattr(self, "_post"):
            # the HTTP API's typed parameter: it arrives in the engine as a datetime, so an index on the property serves it
            return {k: {"$datetime": v} if k in TEMPORAL_PARAMS else v for k, v in params.items()}
        return {k: instant(v) if k in TEMPORAL_PARAMS else v for k, v in params.items()}

    def writing_rows(self, text, params):
        """The rows of a statement that writes: its own transaction, in the server a command."""
        if hasattr(self, "_post"):
            body = {"language": "opencypher", "command": text, "params": params}
            out = self._post(f"/api/v1/command/{arcadedb.DB}", body)["result"]
        else:
            with self.db.transaction():
                out = [r.to_dict() for r in self.db.command("opencypher", text, params)]
        return [tuple(r.get(c) for c in snb.return_columns(text)) for r in out]

    def bi_rows(self, q, params):
        run = self.writing_rows if q in self.WRITING else self.cypher_rows
        return run(cypher_text(q, self.PORT)[0], self.native(params))

    def cypher(self, q, params):
        return self.answer(q, params)


# -- LadybugDB: its own texts where the official one does not run; instants are `TIMESTAMP`


class BiLadybug(Bi, snb.SnbLadybug):
    PORT = "ladybug"
    TEMPORAL = {"creationDate": "TIMESTAMP", "joinDate": "TIMESTAMP", "birthday": "DATE"}

    def file_rows(self, name, records):
        if name in sd.NODES:
            names = [c for c, _ in sd.columns(name)]
        else:
            names = ["src", "dst", next(e[4] for e in sd.EDGES if e[0] == name)]
        at = [(i, c) for i, c in enumerate(names) if c in self.TEMPORAL]
        if not at:
            return records

        def convert(r):
            r = list(r)
            for i, c in at:
                r[i] = _iso(c, r[i]).replace("T", " ").replace("+00:00", "")
            return r

        return (convert(r) for r in records)

    def after_load(self):
        memory_peak.stage("finish")
        for q in ("19", "20"):
            self.cx.execute(f"CREATE REL TABLE BI{q}_WEIGHT(FROM Person TO Person, weight INT64)")
            self.cx.execute(cypher_file(f"bi-{q}-create-graph", self.PORT)[0])

    def native(self, params):
        return {k: instant(v).replace(tzinfo=None) if k in TEMPORAL_PARAMS else v for k, v in params.items()}

    def rewrite_of(self, q):
        return cypher_text(q, self.PORT)[1]

    def bi_rows(self, q, params):
        return self.cypher_rows(cypher_text(q, self.PORT)[0], self.native(params))

    def cypher(self, q, params):
        return self.answer(q, params)


class BiHumemDB(Bi, humem.GraphHumemDB):
    """HumemDB: one table per node label and per relationship file, declared with `CREATE NODE TABLE` and `CREATE REL TABLE` (`Message` is written `Post|Comment`, #1301),
    and one per weighted graph of BI15, BI19, and BI20, which `CALL apoc.algo.dijkstra` searches."""

    PORT = "humemdb"
    EXTRA_DEPS = [humemdb_pin.REQUIREMENT]
    QUERY_FORM = "cypher"
    FILE = "graph_snb_bi.humemdb"
    BULK_PATH = "`executemany` INSERT into one table per node label and relationship file, over `CREATE NODE TABLE` and `CREATE REL TABLE`, the weighted graphs of BI19 and BI20 in Cypher, then `ANALYZE`"
    WEIGHTS = ("BI15_WEIGHT", "BI19_WEIGHT", "BI20_WEIGHT")
    # `Person` is not in `BI_INDEXED`: HumemDB refuses to compare a date column that has no index
    DATE_INDEXED = ("Person", "Forum", "Post", "Comment", "KNOWS")
    NAME_INDEXED = tuple((label, prop) for label, prop in BI_INDEXED if prop != "creationDate")

    def _index_date(self, table):
        """HumemDB refuses to compare a date column until it has the index its refusal states: run that statement."""
        relationship = table == "KNOWS"
        pattern = "()-[x:KNOWS]->()" if relationship else f"(x:{table})"
        try:
            self.cx.cypher(f"MATCH {pattern} WHERE x.creationDate < $d RETURN count(x) AS n", {"d": instant(0)})
        except Exception as e:
            _, found, statement = str(e).partition("run: ")
            if not found:
                raise
            self.cx.execute(statement)

    def _value(self, column, value):
        if value is None:
            return None
        if column == "birthday":
            return instant(value).date().isoformat()
        if column in ("creationDate", "joinDate"):
            return instant(value).isoformat()
        return json.dumps(value) if isinstance(value, list) else value

    def _schema(self):
        """[(table, columns)] of the load and the statements that declare them."""
        kinds = {"int": "INT64", "str": "STRING", "list": "STRING[]"}
        types = {"creationDate": "TIMESTAMPTZ", "joinDate": "TIMESTAMPTZ", "birthday": "DATE"}
        types.update(speaks="STRING[]", email="STRING[]")

        def node(label):
            return [(c, types.get(c) or kinds[k]) for c, k in sd.columns(label)]

        # empty at the load of the files; `weight_ddl` fills BI19's and BI20's, and BI15 its own
        weights = [f"CREATE REL TABLE {w}(FROM Person TO Person, weight DOUBLE)" for w in self.WEIGHTS]
        tables = [(n, n, [c for c, _ in sd.columns(n)]) for n in sd.NODES]
        tables += [(f, snb.HUMEM_TABLE[f], ["src", "dst"] + [p] * bool(p)) for f, _, _, _, p in sd.EDGES]
        return tables, snb.humem_schema(node, lambda p: types.get(p) or "INT64", weights)

    def load(self, data_dir, store):
        os.makedirs(store, exist_ok=True)
        path = os.path.join(store, self.FILE)
        for suffix in ("", "-wal", "-shm"):
            if os.path.exists(path + suffix):
                os.remove(path + suffix)
        tables, graph = self._schema()
        self._connect(path)
        cx = self.cx
        t0 = time.time()
        memory_peak.stage("data")
        with cx.transaction():
            for statement in graph:
                cx.cypher(statement)
        for name, table, cols in tables:
            put = f"INSERT INTO {table}({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})"
            for chunk in sd.batched(sd.rows(data_dir, name)):
                cx.executemany(put, [[self._value(c, v) for c, v in zip(cols, r)] for r in chunk])
        memory_peak.stage("index")
        for table in self.DATE_INDEXED:
            self._index_date(table)
        for label, prop in self.NAME_INDEXED:
            cx.execute(f"CREATE INDEX ix_{label}_{prop} ON {label} ({prop})")
        for q in ("19", "20"):
            self._rows(cypher_text(f"BI{q}-create-graph", self.PORT)[0])
        memory_peak.stage("finish")
        cx.execute("ANALYZE")
        cx.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchall()
        build_s = time.time() - t0
        memory_peak.stage("check")
        counts = self.snb_counts()
        cx.close()
        self.cx = None
        snb.check_counts("humemdb load", counts, snb.manifest_counts(data_dir))
        return {
            "build_s": build_s,
            "rows": counts,
            "store_apparent_bytes": os.path.getsize(path),
            "bulk_path": self.BULK_PATH,
            "indexes": [
                "the primary key of each node table and HumemDB's traversal indexes on both ends of each relationship table",
                "the index of values in another form on `creationDate` that HumemDB asks for before it compares it: "
                + ", ".join(self.DATE_INDEXED),
                "the names the queries look up: " + ", ".join(f"{label}.{prop}" for label, prop in self.NAME_INDEXED),
            ],
            "graph_form": "cypher",
        }

    def snb_counts(self):
        one = lambda q: int(self._rows(q)[0][0])  # noqa: E731
        with self.check_reads():  # counts run in the loaded store: they build no DuckDB copy in it
            out = {n: one(f"MATCH (x:{n}) RETURN count(x) AS n") for n in sd.NODES}
            out.update({t: one(f"MATCH ()-[r:{t}]->() RETURN count(r) AS n") for t in sd.TYPES})
        return out

    def _rows(self, text, params=None):
        return super()._rows(snb.humem_labels(text), params)

    def native(self, params):
        return {k: instant(v) if k in TEMPORAL_PARAMS else v for k, v in params.items()}

    @classmethod
    def form(cls, q):
        return "sql" if os.path.exists(os.path.join(QUERIES, cls.PORT, f"bi-{q[2:]}.sql")) else cls.QUERY_FORM

    def _sql_form(self, q):
        """(text, why) of the SQL statement that stands for a query HumemDB's Cypher cannot express, or None."""
        path = os.path.join(QUERIES, self.PORT, f"bi-{q[2:]}.sql")
        if not os.path.exists(path):
            return None
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        return text, re.search(r"^-- rewrite: (.*)$", text, re.M).group(1)

    def rewrite_of(self, q):
        form = self._sql_form(q)
        if form:
            return form[1]
        text, why = cypher_text(q, self.PORT)
        return why or snb.humem_why(text)

    def bi_rows(self, q, params):
        form = self._sql_form(q)
        if form:
            # the parameters in the stored forms of the columns: an instant as ISO-8601 text, a list as JSON
            values = {
                k: v.isoformat() if isinstance(v, dt.datetime) else json.dumps(v) if isinstance(v, list) else v
                for k, v in self.native(params).items()
            }
            # `conn.execute` takes `?` placeholders only, so each `:name` of the text becomes one
            names = []
            statement = re.sub(
                r":([A-Za-z]\w*)", lambda m: names.append(m[1]) or "?", re.sub(r"(?m)^--.*$", "", form[0])
            )
            statement = snb.humem_tables(statement)
            return [tuple(r) for r in self.cx.execute(statement, [values[k] for k in names]).fetchall()]
        text, values = cypher_text(q, self.PORT)[0], self.native(params)

        def run(statement):
            used = set(re.findall(r"\$(\w+)", statement))
            return self._rows(statement, {k: v for k, v in values.items() if k in used})

        if q != "BI15":
            return run(text)
        write, search, delete = text.split(
            ";\n"
        )  # one transaction: the weights of these dates, the search, their removal
        with self.cx.transaction():
            run(write)
            found = run(search)
            run(delete)
        return found or [(-1.0,)]

    def cypher(self, q, params):
        return self.answer(q, params)

    def sql(self, q, params):
        return self.answer(q, params)


# -- MongoDB: aggregation pipelines written as JSON, on the document layout of the SNB Interactive load (`graph_snb.SnbMongo`)


class BiMongo(Bi, snb.SnbMongo):
    QUERY_FORM = "mql"
    PORT = "mongodb"
    CLIENT = ("BI15", "BI19", "BI20")  # a weighted shortest path: the client searches, over what pipelines give it
    INDEXES = [  # besides the unique `id` of each node collection: what the pipelines look up
        ("message", ["replyOf"]), ("message", ["creator"]), ("message", ["forum"]), ("message", ["creationDate"]),
        ("person", ["city"]), ("place", ["name"]), ("place", ["partOf"]), ("tag", ["name"]), ("tag", ["type"]), ("tagclass", ["name"]),
        ("organisation", ["name"]), ("forum", ["moderator"]), ("forum", ["creationDate"]), ("knows", ["src", "dst"]),
        ("has_tag", ["message"]), ("has_tag", ["tag"]), ("likes", ["message"]), ("likes", ["person"]), ("has_interest", ["tag"]),
        ("has_member", ["forum", "person"]), ("has_member", ["person"]), ("study_at", ["organisation"]), ("work_at", ["organisation"]),
        ("person", ["firstName"]), ("knows", ["creationDate"]),
    ]  # fmt: skip
    BULK_PATH = snb.SnbMongo.BULK_PATH + ", then the weighted graphs of BI19 and BI20 by aggregation"

    @classmethod
    def form(cls, q):
        return "client" if q in cls.CLIENT else "mql"

    def index_plan(self):
        return (
            ["id of each node collection, unique"]
            + [f"{c}({', '.join(f)})" for c, f in self.INDEXES]
            + ["created after the load, inside the clock of the load"]
        )

    def indexes(self):
        return [(c, ["id"], {"unique": True}) for c in self.NODE_COLLECTIONS] + [(c, f, {}) for c, f in self.INDEXES]

    def after_indexes(self):
        memory_peak.stage("finish")
        for q in ("19", "20"):
            query = self._text(f"bi-{q}-create-graph")
            self.db[query["aggregate"]].aggregate(query["pipeline"], allowDiskUse=True)

    def _file(self, name):
        with open(os.path.join(QUERIES, self.PORT, name + ".mql"), encoding="utf-8") as fh:
            return fh.read()

    def _text(self, name):
        return json.loads("\n".join(x for x in self._file(name).split("\n") if not x.startswith("//")))

    def rewrite_of(self, q):
        why = re.search(r"^// rewrite: (.*)$", self._file(f"bi-{q[2:]}"), re.M)
        return why.group(1) if why else None

    @staticmethod
    def _derived(q, params):
        """The parameters a pipeline cannot compare as they are."""
        if q == "BI2":
            return {**params, "middle": params["date"] + 100 * DAY, "end": params["date"] + 200 * DAY}
        if q == "BI13":
            end = instant(params["endDate"])
            return {**params, "endMonth": 12 * end.year + end.month}
        if q == "BI16":
            return {**params, "dateAEnd": params["dateA"] + DAY, "dateBEnd": params["dateB"] + DAY}
        if q == "BI17":
            return {**params, "delta": params["delta"] * HOUR}
        return params

    def bi_rows(self, q, params):
        text = self._text(f"bi-{q[2:]}")
        if q in self.CLIENT:
            return self._cheapest(q, text, params)
        return [d["r"] for d in self._run(text, self._derived(q, params))]

    def _cheapest(self, q, text, params):
        def graph_of(edges):
            graph = {}
            for a, b, w in edges:
                graph.setdefault(a, []).append((b, w))
                graph.setdefault(b, []).append((a, w))
            return graph

        if q == "BI15":
            weights = {(d["a"], d["b"]): d["w"] for d in self._run(text["weights"], params)}
            friendships = self._run(text["friendships"], params)
            graph = graph_of((d["a"], d["b"], 10.0 / (weights.get((d["a"], d["b"]), 0) + 10)) for d in friendships)
            goal = params["person2Id"]
            return [(_dijkstra(graph, params["person1Id"], {goal}).get(goal, -1.0),)]
        graph = graph_of((d["a"], d["b"], d["w"]) for d in self._run(text["weights"], params))
        if q == "BI19":
            starts = [d["id"] for d in self._run(text["city"], {"cityId": params["city1Id"]})]
            goals = {d["id"] for d in self._run(text["city"], {"cityId": params["city2Id"]})}
            found = [(a, b, d) for a in starts for b, d in _dijkstra(graph, a, goals).items()]
            best = min((d for _, _, d in found), default=None)
            return sorted((a, b, d) for a, b, d in found if d == best)
        goals = {d["id"] for d in self._run(text["staff"], params)} - {params["person2Id"]}
        found = _dijkstra(graph, params["person2Id"], goals)  # the weights are symmetric
        best = min(found.values(), default=None)
        return sorted((a, d) for a, d in found.items() if d == best)[:20]

    def mql(self, q, params):
        return self.answer(q, params)

    def client(self, q, params):
        return self.answer(q, params)


# ---------------------------------------------------------------- the classes: an SNB BI class is the lane's class of the same name with the methods above in front

_MIXINS = [
    (BiNeo4j, bolt.CLASSES),
    (BiArcade, arcadedb.CLASSES),
    (BiLadybug, embedded.CLASSES),
    (BiHumemDB, humem.CLASSES),
    (BiMongo, mongo.CLASSES),
]
ENGINES = {}


def register(mixin, classes):
    for c in classes:
        attrs = {"FORMS": {q: [mixin.form(q)] for q in IDS}, "REWRITE_FORMS": ()}
        if c.name.endswith("_nogav"):
            attrs["ARM"] = c.ARM  # `off`: the methods in front say `on`, and must not build the view of this arm
        ENGINES[c.name] = type(f"SnbBi_{c.name}", humem.suite_bases(mixin, c), attrs)


for m_, c_ in _MIXINS:
    register(m_, c_)


import graph_snb_bi_arangodb as arangobi  # noqa: E402  (after `register`: it imports this module)
import graph_snb_bi_surrealdb as surrealbi  # noqa: E402

register(arangobi.BiArango, arangobi.CLASSES)
register(surrealbi.BiSurreal, surrealbi.surreal.CLASSES)


def add_reference(sqlite_class):
    register(BiSQLite, [sqlite_class])


# ---------------------------------------------------------------- the stand-in

PER_STANDIN = 3


def generate(root, profile="smoke", seed=data.GEN_SEED):
    """A stand-in: the graph of the SNB Interactive stand-in (`graph_snb.generate`) with parameters of all 20 queries drawn from it. Never a result."""
    source = tempfile.mkdtemp(prefix="snb-bi-standin-")
    try:
        snb.generate(source, profile, seed)
        w = sd._Writer(root)
        for name in sd.FILES:
            w.put(name, sd.rows(source, name))
    finally:
        shutil.rmtree(source)
    return _finish(
        root,
        w,
        _standin_bindings(root, random.Random(seed)),
        {"kind": "standin", "name": "graph_snb_bi.generate", "seed": seed, "profile": profile},
    )


def _standin_bindings(root, rnd):
    names = lambda f: [r[1] for r in sd.rows(root, f)]  # noqa: E731
    tags, classes, countries, companies = (names(f) for f in ("Tag", "TagClass", "Country", "Company"))
    persons = [r[0] for r in sd.rows(root, "Person")]
    cities = [r[0] for r in sd.rows(root, "City")]
    created = sorted(r[1] for r in sd.rows(root, "Comment"))
    first, last = created[0] // DAY * DAY, created[-1] // DAY * DAY
    mid = (first + last) // 2 // DAY * DAY
    pick = rnd.choice
    make = {
        "BI1": lambda i: {"datetime": mid + i * 30 * DAY},
        "BI2": lambda i: {"date": first + i * 50 * DAY, "tagClass": classes[i % len(classes)]},
        "BI3": lambda i: {"tagClass": classes[i % len(classes)], "country": countries[i]},
        "BI4": lambda i: {"date": first + i * 60 * DAY},
        "BI5": lambda i: {"tag": tags[i]},
        "BI6": lambda i: {"tag": tags[i + 3]},
        "BI7": lambda i: {"tag": tags[i + 6]},
        "BI8": lambda i: {"tag": tags[i], "startDate": first + i * 50 * DAY, "endDate": mid + i * 50 * DAY},
        "BI9": lambda i: {"startDate": first + i * 50 * DAY, "endDate": mid + i * 80 * DAY},
        "BI10": lambda i: {
            "personId": persons[i],
            "country": countries[i],
            "tagClass": classes[i % len(classes)],
            "minPathDistance": 3,
            "maxPathDistance": 4,
        },
        "BI11": lambda i: {"country": countries[i], "startDate": first, "endDate": last - i * 20 * DAY},
        "BI12": lambda i: {"startDate": first + i * 90 * DAY, "lengthThreshold": 8 + i, "languages": ["en", "nl"]},
        "BI13": lambda i: {"country": countries[i], "endDate": last - i * 90 * DAY},
        "BI14": lambda i: {"country1": countries[i], "country2": countries[i + 1]},
        "BI15": lambda i: {"person1Id": persons[i], "person2Id": pick(persons), "startDate": first, "endDate": last},
        "BI16": lambda i: {
            "tagA": tags[i],
            "dateA": created[len(created) // 3] // DAY * DAY,
            "tagB": tags[i + 1],
            "dateB": mid,
            "maxKnowsLimit": 20,
        },
        "BI17": lambda i: {"tag": tags[i], "delta": 1 + i},
        "BI18": lambda i: {"tag": tags[i]},
        "BI19": lambda i: {"city1Id": cities[i], "city2Id": cities[i + 3]},
        "BI20": lambda i: {"company": companies[i], "person2Id": persons[i + 5]},
    }
    return {q: [{"variant": q[2:], "p": make[q](i)} for i in range(PER_STANDIN)] for q in IDS}
