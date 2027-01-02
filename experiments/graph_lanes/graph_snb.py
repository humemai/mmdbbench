"""LDBC SNB Interactive v1 in the graph OLTP lane (design 3.5, humemai/mmdbbench#993): IC1 to IC14, IS1 to IS7 and INS1 to INS8 on the whole SNB schema.

A data root of its own (`snb_data`), loaded into a store of its own: nothing of G01 to G14 changes. The suite is off unless a data root says it is SNB (`make-snb`, or
`make-synth --suite snb` for the stand-in).

Query texts (`snb_queries/`): the Cypher of `ldbc_snb_interactive_v1_impls` (Apache-2.0) in `cypher/`; an engine's own file of the same name replaces one, and its
`rewrite:` line says why; `fixed/` holds the three official texts that give wrong answers on Neo4j itself (IC1, IS7, INS1). The official IC13 gives no row
for two people without a path, where the definition says -1: the client answers -1 then, for every engine that runs the text. `sqlite/` is the reference: the official PostgreSQL texts ported to SQLite. A query an engine cannot run ends `cannot express` with the
engine's own error. ArangoDB (`arangodb/`), SurrealDB (`surrealdb/`), and MongoDB (`mongodb/`, aggregation pipelines as JSON) have languages LDBC publishes no text for: their queries are written from the definitions, and a
file has a `rewrite:` line only where it is not the engine's plain idiom.

Answers: `qualify` replays the operations of the published validation run in order on a writable copy of the store, updates and reads, and compares every read with its
published answer; at the end the node and relationship counts must equal the loaded ones plus what the updates add. Only the stand-in's answers come from the SQLite
reference. The timed read cells run on the loaded store, so their expected answers are the SQLite reference's on that state (`draw_params`).

These are workloads derived from LDBC SNB, not an LDBC Benchmark, and no figure from them is an LDBC Benchmark Result.
"""

import contextlib
import csv
import functools
import itertools
import json
import os
import random
import re
import shutil
import statistics
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
for p_ in (HERE, os.path.dirname(HERE), os.path.join(os.path.dirname(HERE), "table_lanes")):
    if p_ not in sys.path:
        sys.path.insert(0, p_)


import graph_data as data  # noqa: E402
import graph_engine_arangodb as arango  # noqa: E402
import graph_engine_arcadedb as arcadedb  # noqa: E402
import graph_engine_bolt as bolt  # noqa: E402
import graph_engine_embedded as embedded  # noqa: E402
import graph_engine_humemdb as humem  # noqa: E402
import humemdb_pin  # noqa: E402
import graph_engine_mongodb as mongo  # noqa: E402
import graph_engine_surrealdb as surreal  # noqa: E402
import graph_writes  # noqa: E402
import client_runner  # noqa: E402
import memory_peak  # noqa: E402
import snb_data as sd  # noqa: E402
import table_cells as tcells  # noqa: E402
import time_limits  # noqa: E402

SUITE = sd.SUITE
IDS = sd.IDS
QUERIES = os.path.join(HERE, "snb_queries")
WARM = 4  # of each read query's bindings, the ones that warm the engine up
BASES = {label: sd.SUPER.get(label, label) for label in sd.NODES}  # the id space of a node: its super label


def file_of(q):
    kind, n = (q[:3], q[3:]) if q.startswith("INS") else (q[:2], q[2:])
    return f"interactive-{ {'IC': 'complex', 'IS': 'short', 'INS': 'update'}[kind] }-{n}"


def cypher_text(q, port=None):
    """(text, why it was changed or None): the engine's own file when `port` has one, else the fix of `fixed/` (needed by every engine), else the official one."""
    for folder in ([port] if port else []) + ["fixed", "cypher"]:
        path = os.path.join(QUERIES, folder, file_of(q) + ".cypher")
        if os.path.exists(path):
            with open(path, encoding="utf-8") as fh:
                text = fh.read()
            why = re.search(r"^// rewrite: (.*)$", text, re.M)
            return text, why.group(1) if why else None
    raise FileNotFoundError(q)


def query_texts():
    """Every query text of the suite as markdown (`print-queries --data-root <an SNB data root>`): the SQL of the reference, then each Cypher text that differs."""
    out = ["# Query texts of the SNB Interactive v1 cells", "", "`graph_lanes/snb_queries/`.", ""]
    for q in IDS:
        out += [f"## {q}", ""]
        sql = os.path.join(QUERIES, "sqlite", q + ".sql")
        if os.path.exists(sql):  # the updates' SQL is SQL_UPDATES
            with open(sql, encoding="utf-8") as fh:
                out += ["SQLite", "", "```sql", fh.read().rstrip(), "```", ""]
        elif q in SQL_UPDATES:
            out += ["SQLite", "", "```sql", ";\n".join(t for t, _ in SQL_UPDATES[q]) + ";", "```", ""]
        else:
            out += ["SQLite", "", "A breadth-first search over `knows` in `graph_lanes/graph_snb.py`.", ""]
        seen = []
        for title, port in (
            ("Neo4j", None),
            ("ArcadeDB", SnbArcade.PORT),
            ("LadybugDB", SnbLadybug.PORT),
            ("HumemDB", SnbHumemDB.PORT),
        ):
            text = cypher_text(q, port)[0].rstrip()
            if (q, port) == ("IC14", SnbHumemDB.PORT):
                with open(os.path.join(QUERIES, port, file_of(q) + ".sql"), encoding="utf-8") as fh:
                    out += [title, "", "```sql", humem_tables(fh.read().rstrip()), "```", ""]
                continue
            if port == SnbHumemDB.PORT:
                text = humem_labels(text)
            same = next((name for name, other in seen if other == text), None)
            seen.append((title, text))
            out += [title, "", f"The text of {same}." if same else f"```cypher\n{text}\n```", ""]
        for title, port, ext in (
            ("ArangoDB", SnbArango.PORT, "aql"),
            ("SurrealDB", SnbSurreal.PORT, "surql"),
            ("MongoDB", SnbMongo.PORT, "mql"),
        ):
            if ext == "surql" and q in ("IC13", "IC14"):
                out += [title, "", "A search per level from the client (`search_paths`).", ""]
            else:
                out += [title, "", f"```{ext}\n{own_text(port, q, ext)[0].rstrip()}\n```", ""]
    return "\n".join(out)


def return_columns(text):
    """The names of the columns of the last `RETURN` of a Cypher text, in order (a server answers a row as an unordered object)."""
    body = re.sub(r"/\*.*?\*/|//[^\n]*", "", text, flags=re.S)
    body = re.split(r"\bRETURN\b", body)[-1]
    body = re.split(r"\bORDER\s+BY\b|\bLIMIT\b", body)[0]
    parts, depth, cur = [], 0, ""
    for ch in body:
        depth += ch in "([{"
        depth -= ch in ")]}"
        if ch == "," and depth == 0:
            parts.append(cur)
            cur = ""
        else:
            cur += ch
    return [re.split(r"\s+AS\s+", p.strip(), flags=re.I)[-1].strip() for p in parts + [cur] if p.strip()]


def sql_text(q):
    with open(os.path.join(QUERIES, "sqlite", q + ".sql"), encoding="utf-8") as fh:
        return fh.read()


class Snb:
    """What every SNB class shares. `snb_rows(q, params)` and `snb_update(q, params)` are the engine's."""

    QUERY_FORM = "cypher"
    PORT = None  # the folder of `snb_queries` with this engine's changed texts

    def read_input(self, data_dir):
        return data_dir  # the files are read row by row, never held

    def equal(self, got, want):
        return got == want

    def rewrite_of(self, q):
        return cypher_text(q, self.PORT)[1]

    def answer(self, q, params):
        return sd.canonical(q, self.snb_rows(q, params))


def manifest_counts(data_dir):
    with open(os.path.join(data_dir, "inputs.json")) as fh:
        return {t: v["rows"] for t, v in json.load(fh)["tables"].items()}


def check_counts(name, got, want):
    bad = {t: (got.get(t), want[t]) for t in want if got.get(t) != want[t]}
    if bad:
        raise RuntimeError(f"{name}: (stored, expected) {bad}")


CYPHER_ORDER = {"IS4": (1, 0)}  # the official text returns the date first; the published result names the content first


class _Cypher(Snb):
    """The openCypher engines: one text per query."""

    def snb_rows(self, q, params):
        text, _ = cypher_text(q, self.PORT)
        rows = self.cypher_rows(text, params)
        if q == "IC13" and not rows:  # no path: -1 by the definition, but the official MATCH leaves no row
            return [(-1,)]
        order = CYPHER_ORDER.get(q)
        return [tuple(r[i] for i in order) for r in rows] if order else rows

    def snb_update(self, q, params):
        self.cy_write(cypher_text(q, self.PORT)[0], params)

    def cypher(self, q, params):
        return self.answer(q, params)

    def snb_counts(self):
        one = lambda q: int(self.cypher_rows(q, {})[0][0])  # noqa: E731
        out = {n: one(f"MATCH (x:{n}) RETURN count(x) AS n") for n in sd.NODES}
        out.update({t: one(f"MATCH ()-[r:{t}]->() RETURN count(r) AS n") for t in sd.TYPES})
        return out


def search_paths(q, a, b, friends, weight):
    """IC13 and IC14 as a breadth-first search from the client, one level at a time, which stops at the level that reaches `b`.

    `friends(people)` gives the (person, friend) pairs of one level; `weight(x, y)` the replies between two people, asked in both directions of each pair of a path."""
    dist, frontier, parents = {a: 0}, [a], {}
    while frontier and b not in dist:
        level = dist[frontier[0]] + 1
        found = friends(frontier)
        frontier = []
        for x, y in found:
            if y not in dist:
                dist[y] = level
                frontier.append(y)
            if dist[y] == level:
                parents.setdefault(y, []).append(x)
    if q == "IC13":
        return [(dist.get(b, -1),)]
    if b not in dist:
        return []

    def back(n):
        return [[a]] if n == a else [p + [n] for x in parents[n] for p in back(x)]

    return [(p, float(sum(weight(x, y) + weight(y, x) for x, y in zip(p, p[1:])))) for p in back(b)]


# -- the reference: SQLite

SQL_SCHEMA = {  # table -> (columns, primary key, indexed columns), the tables of the official PostgreSQL schema
    "place": ("pl_placeid int, pl_name text, pl_type text, pl_containerplaceid int", "pl_placeid", ["pl_name"]),
    "organisation": ("o_organisationid int, o_type text, o_name text, o_placeid int", "o_organisationid", []),
    "tagclass": (
        "tc_tagclassid int, tc_name text, tc_subclassoftagclassid int",
        "tc_tagclassid",
        ["tc_name", "tc_subclassoftagclassid"],
    ),
    "tag": ("t_tagid int, t_name text, t_tagclassid int", "t_tagid", ["t_name", "t_tagclassid"]),
    "person": (
        "p_personid int, p_firstname text, p_lastname text, p_gender text, p_birthday int, p_creationdate int, p_locationip text, p_browserused text, p_placeid int",
        "p_personid",
        ["p_firstname"],
    ),
    "person_email": ("pe_personid int, pe_email text", "pe_personid, pe_email", []),
    "person_language": ("plang_personid int, plang_language text", "plang_personid, plang_language", []),
    "person_tag": ("pt_personid int, pt_tagid int", "pt_personid, pt_tagid", ["pt_tagid"]),
    "person_university": (
        "pu_personid int, pu_organisationid int, pu_classyear int",
        "pu_personid, pu_organisationid",
        [],
    ),
    "person_company": ("pc_personid int, pc_organisationid int, pc_workfrom int", "pc_personid, pc_organisationid", []),
    "knows": ("k_person1id int, k_person2id int, k_creationdate int", "k_person1id, k_person2id", ["k_person2id"]),
    "likes": ("l_personid int, l_messageid int, l_creationdate int", "l_messageid, l_personid", ["l_personid"]),
    "forum": ("f_forumid int, f_title text, f_creationdate int, f_moderatorid int", "f_forumid", []),
    "forum_person": ("fp_forumid int, fp_personid int, fp_joindate int", "fp_forumid, fp_personid", ["fp_personid"]),
    "forum_tag": ("ft_forumid int, ft_tagid int", "ft_forumid, ft_tagid", []),
    "message": (
        "m_messageid int, m_ps_imagefile text, m_creationdate int, m_locationip text, m_browserused text, m_ps_language text, m_content text, m_length int, "
        "m_creatorid int, m_locationid int, m_ps_forumid int, m_c_replyof int",
        "m_messageid",
        ["m_creatorid", "m_locationid", "m_ps_forumid", "m_c_replyof", "m_creationdate"],
    ),
    "message_tag": ("mt_messageid int, mt_tagid int", "mt_messageid, mt_tagid", ["mt_tagid"]),
}


def _ins(table, *cols):
    return f"INSERT INTO {table} ({', '.join(c.split('=')[0] for c in cols)}) VALUES ({', '.join(c.split('=')[1] for c in cols)})"


SQL_UPDATES = {  # the official `interactive-update-*.sql`: (statement, the list it runs once per entry of, or None)
    "INS1": [
        (_ins("person", "p_personid=:personId", "p_firstname=:personFirstName", "p_lastname=:personLastName", "p_gender=:gender", "p_birthday=:birthday", "p_creationdate=:creationDate", "p_locationip=:locationIP", "p_browserused=:browserUsed", "p_placeid=:cityId"), None),
        (_ins("person_tag", "pt_personid=:personId", "pt_tagid=:x"), "tagIds"),
        (_ins("person_email", "pe_personid=:personId", "pe_email=:x"), "emails"),
        (_ins("person_language", "plang_personid=:personId", "plang_language=:x"), "languages"),
        (_ins("person_university", "pu_personid=:personId", "pu_organisationid=:x", "pu_classyear=:y"), "studyAt"),
        (_ins("person_company", "pc_personid=:personId", "pc_organisationid=:x", "pc_workfrom=:y"), "workAt"),
    ],
    "INS2": [(_ins("likes", "l_personid=:personId", "l_messageid=:postId", "l_creationdate=:creationDate"), None)],
    "INS3": [(_ins("likes", "l_personid=:personId", "l_messageid=:commentId", "l_creationdate=:creationDate"), None)],
    "INS4": [
        (_ins("forum", "f_forumid=:forumId", "f_title=:forumTitle", "f_creationdate=:creationDate", "f_moderatorid=:moderatorPersonId"), None),
        (_ins("forum_tag", "ft_forumid=:forumId", "ft_tagid=:x"), "tagIds"),
    ],
    "INS5": [(_ins("forum_person", "fp_forumid=:forumId", "fp_personid=:personId", "fp_joindate=:joinDate"), None)],
    "INS6": [
        (_ins("message", "m_messageid=:postId", "m_ps_imagefile=nullif(:imageFile, '')", "m_creationdate=:creationDate", "m_locationip=:locationIP", "m_browserused=:browserUsed", "m_ps_language=:language", "m_content=nullif(:content, '')", "m_length=:length", "m_creatorid=:authorPersonId", "m_locationid=:countryId", "m_ps_forumid=:forumId"), None),
        (_ins("message_tag", "mt_messageid=:postId", "mt_tagid=:x"), "tagIds"),
    ],
    "INS7": [
        (_ins("message", "m_messageid=:commentId", "m_creationdate=:creationDate", "m_locationip=:locationIP", "m_browserused=:browserUsed", "m_content=:content", "m_length=:length", "m_creatorid=:authorPersonId", "m_locationid=:countryId", "m_c_replyof=:replyToCommentId + :replyToPostId + 1"), None),
        (_ins("message_tag", "mt_messageid=:commentId", "mt_tagid=:x"), "tagIds"),
    ],
    "INS8": [
        (_ins("knows", "k_person1id=:person1Id", "k_person2id=:person2Id", "k_creationdate=:creationDate"), None),
        (_ins("knows", "k_person1id=:person2Id", "k_person2id=:person1Id", "k_creationdate=:creationDate"), None),
    ],
}  # fmt: skip
SQL_JSON_COLUMNS = {"IC1": (8, 9, 11, 12), "IC12": (3,)}


class SnbSQLite(Snb):
    QUERY_FORM = "sql"
    FILE = "snb.sqlite"
    BULK_PATH = "`executemany` in one transaction into the tables of the official PostgreSQL schema, then the indexes and `ANALYZE`"

    def rewrite_of(self, q):
        if q in ("IC13", "IC14"):
            return "a breadth-first search in Python with one SQL statement per level: SQLite cannot state the official recursive text"
        if q in sd.INS:
            return None
        why = re.search(r"^-- rewrite: (.*)$", sql_text(q), re.M)
        return why.group(1)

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
        for t, (cols, _, _) in SQL_SCHEMA.items():
            cx.execute(f"CREATE TABLE {t} ({cols})")
        _sql_fill(cx, data_dir)
        memory_peak.stage("index")
        for t, (_, pk, indexed) in SQL_SCHEMA.items():
            if t not in (
                "message",
                "person",
                "forum",
            ):  # these three have their key already, for the updates of the load
                cx.execute(f"CREATE UNIQUE INDEX pk_{t} ON {t} ({pk})")
            for c in indexed:
                cx.execute(f"CREATE INDEX ix_{t}_{c} ON {t} ({c})")
        cx.execute("COMMIT")
        memory_peak.stage("finish")
        cx.execute("ANALYZE")
        cx.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        build_s = time.time() - t0
        memory_peak.stage("check")
        self.cx = cx
        counts = self.snb_counts()
        cx.close()
        self.cx = None
        check_counts("sqlite load", counts, manifest_counts(data_dir))
        return {
            "build_s": build_s,
            "rows": counts,
            "store_apparent_bytes": os.path.getsize(path),
            "bulk_path": self.BULK_PATH,
            "indexes": [
                "the primary keys and foreign keys of the official schema, the names the queries look up, and `message.m_creationdate`"
            ],
        }

    def snb_counts(self):
        one = lambda s: self.cx.execute(s).fetchone()[0]  # noqa: E731
        place = lambda t: one(f"SELECT count(*) FROM place WHERE pl_type = '{t}'")  # noqa: E731
        org = lambda t: one(f"SELECT count(*) FROM organisation WHERE o_type = '{t}'")  # noqa: E731
        rows_of = lambda t, w="": one(f"SELECT count(*) FROM {t} {w}")  # noqa: E731
        posts, comments = (
            rows_of("message", "WHERE m_c_replyof IS NULL"),
            rows_of("message", "WHERE m_c_replyof IS NOT NULL"),
        )
        return {
            **{n: place(n.lower()) for n in ("City", "Country", "Continent")},
            **{n: org(n.lower()) for n in ("University", "Company")},
            "TagClass": rows_of("tagclass"),
            "Tag": rows_of("tag"),
            "Person": rows_of("person"),
            "Forum": rows_of("forum"),
            "Post": posts,
            "Comment": comments,
            "IS_PART_OF": rows_of("place", "WHERE pl_containerplaceid IS NOT NULL"),
            "IS_SUBCLASS_OF": rows_of("tagclass", "WHERE tc_subclassoftagclassid IS NOT NULL"),
            "HAS_TYPE": rows_of("tag", "WHERE t_tagclassid IS NOT NULL"),
            "IS_LOCATED_IN": rows_of("organisation")
            + rows_of("person")
            + rows_of("message", "WHERE m_locationid IS NOT NULL"),
            "HAS_CREATOR": rows_of("message", "WHERE m_creatorid IS NOT NULL"),
            "REPLY_OF": comments,
            "CONTAINER_OF": rows_of("message", "WHERE m_ps_forumid IS NOT NULL"),
            "HAS_MODERATOR": rows_of("forum", "WHERE f_moderatorid IS NOT NULL"),
            "HAS_MEMBER": rows_of("forum_person"),
            "HAS_TAG": rows_of("forum_tag") + rows_of("message_tag"),
            "HAS_INTEREST": rows_of("person_tag"),
            "KNOWS": rows_of("knows") // 2,
            "LIKES": rows_of("likes"),
            "STUDY_AT": rows_of("person_university"),
            "WORK_AT": rows_of("person_company"),
        }

    def snb_rows(self, q, params):
        if q in ("IC13", "IC14"):
            return self._paths(q, params["person1Id"], params["person2Id"])
        rows = self.cx.execute(sql_text(q), params).fetchall()
        for i in SQL_JSON_COLUMNS.get(q, ()):
            rows = [[*r[:i], _json_list(r[i]), *r[i + 1 :]] for r in rows]
        return rows

    def _paths(self, q, a, b):
        def friends(frontier):
            found = []
            for i in range(0, len(frontier), 10000):  # SQLite limits the bound values of one statement
                part = frontier[i : i + 10000]
                marks = ",".join("?" * len(part))
                found += self.cx.execute(
                    f"SELECT k_person1id, k_person2id FROM knows WHERE k_person1id IN ({marks})", part
                ).fetchall()
            return found

        reply = (
            "SELECT coalesce(sum(CASE WHEN p1.m_c_replyof IS NULL THEN 1.0 ELSE 0.5 END), 0) FROM message p1, message p2 "
            "WHERE p2.m_c_replyof = p1.m_messageid AND p1.m_creatorid = ? AND p2.m_creatorid = ?"
        )
        return search_paths(q, a, b, friends, lambda x, y: self.cx.execute(reply, (x, y)).fetchone()[0])

    def snb_update(self, q, params):
        self.cx.execute("BEGIN")
        try:
            for text, each in SQL_UPDATES[q]:
                if each is None:
                    self.cx.execute(text, params)
                    continue
                for v in params[each]:
                    x, y = v if isinstance(v, list) else (v, None)
                    self.cx.execute(text, {**params, "x": x, "y": y})
            self.cx.execute("COMMIT")
        except BaseException:
            self.cx.execute("ROLLBACK")  # or every later update fails on BEGIN and hides this one
            raise

    def sql(self, q, params):
        return self.answer(q, params)


def _json_list(text):
    return [] if text is None else json.loads(text)


def _sql_fill(cx, root):
    def put(table, cols, rows_):
        cx.executemany(f"INSERT INTO {table} ({cols}) VALUES ({', '.join('?' * len(cols.split(', ')))})", rows_)

    for label in ("City", "Country", "Continent"):
        put("place", "pl_placeid, pl_name, pl_type", ([i, n, label.lower()] for i, n in sd.rows(root, label)))
    memory_peak.stage("index")
    cx.execute("CREATE UNIQUE INDEX pk_place_ ON place (pl_placeid)")
    memory_peak.stage("data")
    for f in ("City_isPartOf_Country", "Country_isPartOf_Continent"):
        cx.executemany("UPDATE place SET pl_containerplaceid = ?2 WHERE pl_placeid = ?1", sd.rows(root, f))
    for label in ("University", "Company"):
        put(
            "organisation", "o_organisationid, o_name, o_type", ([i, n, label.lower()] for i, n in sd.rows(root, label))
        )
    memory_peak.stage("index")
    cx.execute("CREATE INDEX tmp_org ON organisation (o_organisationid)")
    memory_peak.stage("data")
    for loc in ("University_isLocatedIn_City", "Company_isLocatedIn_Country"):
        cx.executemany("UPDATE organisation SET o_placeid = ?2 WHERE o_organisationid = ?1", sd.rows(root, loc))
    put("tagclass", "tc_tagclassid, tc_name", sd.rows(root, "TagClass"))
    memory_peak.stage("index")
    cx.execute("CREATE INDEX tmp_tc ON tagclass (tc_tagclassid)")
    memory_peak.stage("data")
    cx.executemany(
        "UPDATE tagclass SET tc_subclassoftagclassid = ?2 WHERE tc_tagclassid = ?1",
        sd.rows(root, "TagClass_isSubclassOf_TagClass"),
    )
    put("tag", "t_tagid, t_name", sd.rows(root, "Tag"))
    memory_peak.stage("index")
    cx.execute("CREATE INDEX tmp_tag ON tag (t_tagid)")
    memory_peak.stage("data")
    cx.executemany("UPDATE tag SET t_tagclassid = ?2 WHERE t_tagid = ?1", sd.rows(root, "Tag_hasType_TagClass"))

    cx.execute("CREATE UNIQUE INDEX pk_person ON person (p_personid)")
    for r in sd.rows(root, "Person"):
        pid, first, last, gender, birthday, created, ip, browser, speaks, email = r
        cx.execute(
            "INSERT INTO person (p_personid, p_firstname, p_lastname, p_gender, p_birthday, p_creationdate, p_locationip, p_browserused) VALUES (?,?,?,?,?,?,?,?)",
            (pid, first, last, gender, birthday, created, ip, browser),
        )
        put("person_email", "pe_personid, pe_email", [(pid, e) for e in email])
        put("person_language", "plang_personid, plang_language", [(pid, x) for x in speaks])
    cx.executemany("UPDATE person SET p_placeid = ?2 WHERE p_personid = ?1", sd.rows(root, "Person_isLocatedIn_City"))

    cx.execute("CREATE UNIQUE INDEX pk_forum ON forum (f_forumid)")
    put("forum", "f_forumid, f_title, f_creationdate", sd.rows(root, "Forum"))
    cx.executemany(
        "UPDATE forum SET f_moderatorid = ?2 WHERE f_forumid = ?1", sd.rows(root, "Forum_hasModerator_Person")
    )

    cx.execute("CREATE UNIQUE INDEX pk_message ON message (m_messageid)")
    put(
        "message",
        "m_messageid, m_ps_imagefile, m_creationdate, m_locationip, m_browserused, m_ps_language, m_content, m_length",
        sd.rows(root, "Post"),
    )
    put(
        "message",
        "m_messageid, m_creationdate, m_locationip, m_browserused, m_content, m_length",
        sd.rows(root, "Comment"),
    )
    for column, files in (
        ("m_creatorid", ("Post_hasCreator_Person", "Comment_hasCreator_Person")),
        ("m_locationid", ("Post_isLocatedIn_Country", "Comment_isLocatedIn_Country")),
        ("m_c_replyof", ("Comment_replyOf_Post", "Comment_replyOf_Comment")),
    ):
        for f in files:
            cx.executemany(f"UPDATE message SET {column} = ?2 WHERE m_messageid = ?1", sd.rows(root, f))
    cx.executemany(
        "UPDATE message SET m_ps_forumid = ?1 WHERE m_messageid = ?2", sd.rows(root, "Forum_containerOf_Post")
    )

    put("forum_person", "fp_forumid, fp_personid, fp_joindate", sd.rows(root, "Forum_hasMember_Person"))
    put("forum_tag", "ft_forumid, ft_tagid", sd.rows(root, "Forum_hasTag_Tag"))
    for f in ("Post_hasTag_Tag", "Comment_hasTag_Tag"):
        put("message_tag", "mt_messageid, mt_tagid", sd.rows(root, f))
    put("person_tag", "pt_personid, pt_tagid", sd.rows(root, "Person_hasInterest_Tag"))
    for a, b, c in sd.rows(root, "Person_knows_Person"):
        put("knows", "k_person1id, k_person2id, k_creationdate", [(a, b, c), (b, a, c)])
    for f in ("Person_likes_Post", "Person_likes_Comment"):
        put("likes", "l_personid, l_messageid, l_creationdate", sd.rows(root, f))
    put("person_university", "pu_personid, pu_organisationid, pu_classyear", sd.rows(root, "Person_studyAt_University"))
    put("person_company", "pc_personid, pc_organisationid, pc_workfrom", sd.rows(root, "Person_workAt_Company"))


# -- Neo4j: the official Cypher texts, loaded with the labels and relationship types of the official import script

NEO4J_TYPES = {"int": ":LONG", "list": ":STRING[]", "str": ""}
# The secondary indexes of SNB Interactive, the official Neo4j ones. Every database that has a secondary index builds this set, in its own schema (a database with a table per
# node label indexes `Message` as `Post` and `Comment`; SQLite's `place` table holds `Country`). LadybugDB has no secondary index on a property.
INDEXED = [
    ("Country", "name"),
    ("Tag", "name"),
    ("TagClass", "name"),
    ("Person", "firstName"),
    ("Message", "creationDate"),
]


class SnbNeo4j(_Cypher):
    LABELS = tuple(dict.fromkeys([*sd.NODES, *sd.SUPER.values()]))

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
            header = [f"id:ID({BASES[label]})" if c == "id" else c + NEO4J_TYPES[k] for c, k in sd.columns(label)]
            put(label, header, sd.rows(root, label))
        for f, _, a, b, prop in sd.EDGES:
            header = [f":START_ID({BASES[a]})", f":END_ID({BASES[b]})"] + ([f"{prop}:LONG"] if prop else [])
            put(f, header, sd.rows(root, f))
        os.chmod(out, 0o755)

    def import_args(self):
        d = bolt.IMPORT_DIR
        labels = lambda n: f"{n}:{sd.SUPER[n]}" if n in sd.SUPER else n  # noqa: E731
        return (
            [a for a in bolt.NEO4J_IMPORT_ARGS if not a.startswith(("--nodes=", "--relationships="))]
            + [f"--nodes={labels(n)}={d}/{n}.csv" for n in sd.NODES]
            + [f"--relationships={t}={d}/{f}.csv" for f, t, _, _, _ in sd.EDGES]
        )

    def await_indexes(self, s):
        for label, prop in INDEXED:
            s.run(f"CREATE INDEX FOR (n:{label}) ON (n.{prop})").consume()
        super().await_indexes(s)

    def check_counts(self, counts, root):
        check_counts(f"{self.name} load", counts, manifest_counts(root))

    def counts_in(self, s):
        one = lambda q: s.run(q).single()[0]  # noqa: E731
        out = {n: one(f"MATCH (x:{n}) RETURN count(x)") for n in sd.NODES}
        out.update({t: one(f"MATCH ()-[r:{t}]->() RETURN count(r)") for t in sd.TYPES})
        return out

    def cypher_rows(self, text, params):
        return self.run(text, params)

    def cy_write(self, text, params):
        self.run(text, params)


# -- ArcadeDB: the same texts; the super labels are super types


class _Stream:
    """A list that is read again from its file each time: the loader asks for its length and iterates it, and never holds it."""

    def __init__(self, n, make):
        self.n, self.make = n, make

    def __len__(self):
        return self.n

    def __iter__(self):
        return self.make()


def _arcade_vertex(label, row):
    return {c: v for (c, _), v in zip(sd.columns(label), row) if v is not None}


class SnbArcade(_Cypher):
    PORT = "arcadedb"
    ARM = "off"  # the Graph Analytical View does not follow writes, and the replay writes
    SUPERS = list(dict.fromkeys(sd.SUPER.values()))
    SCHEMA = (
        [f"CREATE VERTEX TYPE {n}" for n in SUPERS + [n for n in sd.NODES if n not in sd.SUPER]]
        + [f"CREATE VERTEX TYPE {n} EXTENDS {s}" for n, s in sd.SUPER.items()]
        + [f"CREATE PROPERTY {b}.id LONG" for b in dict.fromkeys(BASES.values())]
        + [f"CREATE EDGE TYPE {t}" for t in sd.TYPES]
        + [f"CREATE INDEX ON {b} (id) UNIQUE" for b in dict.fromkeys(BASES.values())]
        + [f"CREATE PROPERTY {t}.{p} {'LONG' if p == 'creationDate' else 'STRING'}" for t, p in INDEXED]
        + [f"CREATE INDEX ON {t} ({p}) NOTUNIQUE" for t, p in INDEXED]
    )
    INDEXES = [
        "UNIQUE on id of every super type and plain type",
        "names and `Message.creationDate`, as the official Neo4j indexes",
    ]

    def plan(self, data_dir):
        self.root = data_dir
        want = manifest_counts(data_dir)
        vertices = [
            (n, f"{BASES[n]}:", _Stream(want[n], lambda n=n: (_arcade_vertex(n, r) for r in sd.rows(data_dir, n))))
            for n in sd.NODES
        ]
        edges = []
        for f, t, a, b, prop in sd.EDGES:
            with open(os.path.join(data_dir, data.LOAD, f + ".csv"), "rb") as fh:
                n = sum(1 for _ in fh) - 1
            pairs = _Stream(
                n, lambda f=f, a=a, b=b: ((f"{BASES[a]}:{r[0]}", f"{BASES[b]}:{r[1]}") for r in sd.rows(data_dir, f))
            )
            props = _Stream(n, lambda f=f, p=prop: ({p: r[2]} for r in sd.rows(data_dir, f))) if prop else None
            edges.append((t, pairs, props))
        return {"schema": self.SCHEMA, "vertices": vertices, "edges": edges}

    def verify_load(self):
        got = self.snb_counts()
        check_counts(f"{self.name} load", got, manifest_counts(self.root))
        return got

    def cypher_rows(self, text, params):
        cols = return_columns(text)
        return [tuple(r.get(c) for c in cols) for r in self.run("opencypher", text, params or None)]


# -- LadybugDB: `Message` and `Organisation` are label unions, a relationship table holds several pairs of node tables.
# It indexes primary keys only (and text and vectors), so it builds none of `INDEXED` (https://docs.ladybugdb.com/cypher/data-definition/create-table/).


def has_line_break(row):
    return any(isinstance(v, str) and ("\n" in v or "\r" in v) for v in row)


class SnbLadybug(_Cypher):
    PORT = "ladybug"
    TYPE = {"int": "INT64", "str": "STRING", "list": "STRING[]"}
    TEMPORAL = {}  # column -> type, for a suite that stores instants as the engine's own type (`graph_snb_bi`)

    def file_rows(self, name, records):
        return records

    def after_load(self):
        """Statements after the `COPY`s, inside the clock of the load."""

    def load(self, data_dir, store):
        os.makedirs(store, exist_ok=True)
        path = os.path.join(store, self.FILE)
        for suffix in ("", ".wal", ".shadow"):
            if os.path.exists(path + suffix):
                os.remove(path + suffix)
        pairs = {t: [e for e in sd.EDGES if e[1] == t] for t in sd.TYPES}
        serial = set()  # files with a line break inside a field, which the parallel CSV reader refuses
        with tempfile.TemporaryDirectory(dir=store) as tmp:

            def put(name, records):
                with open(os.path.join(tmp, name + ".csv"), "w", newline="", encoding="utf-8") as fh:
                    w = csv.writer(fh, lineterminator="\n")
                    for r in records:  # a list is `[a,b]`
                        row = [f"[{','.join(v)}]" if isinstance(v, list) else v for v in r]
                        if has_line_break(row):
                            serial.add(name)
                        w.writerow(row)

            for label in sd.NODES:
                put(label, self.file_rows(label, sd.rows(data_dir, label)))
            for e in sd.EDGES:
                put(e[0], self.file_rows(e[0], sd.rows(data_dir, e[0])))
            self._db(path)
            t0 = time.time()
            memory_peak.stage("data")
            for label in sd.NODES:
                cols = ", ".join(f"{c} {self.TEMPORAL.get(c) or self.TYPE[k]}" for c, k in sd.columns(label))
                self.cx.execute(f"CREATE NODE TABLE {label}({cols}, PRIMARY KEY(id))")
            for t, es in pairs.items():
                ends = ", ".join(f"FROM {a} TO {b}" for _, _, a, b, _ in es)
                prop = "".join(
                    f", {p} {self.TEMPORAL.get(p, 'INT64')}" for p in dict.fromkeys(e[4] for e in es if e[4])
                )
                self.cx.execute(f"CREATE REL TABLE {t}({ends}{prop})")
            options = "header=false, quote='\"', escape='\"', auto_detect=false"

            def copy_options(name):
                return options + (", parallel=false" if name in serial else "")

            for label in sd.NODES:
                self.cx.execute(f"COPY {label} FROM '{tmp}/{label}.csv' ({copy_options(label)})")
            for t, es in pairs.items():
                for f, _, a, b, _ in es:
                    pair = f", from='{a}', to='{b}'" if len(es) > 1 else ""
                    self.cx.execute(f"COPY {t} FROM '{tmp}/{f}.csv' ({copy_options(f)}{pair})")
            self.after_load()
            build_s = time.time() - t0
            memory_peak.stage("check")
        counts = self.snb_counts()
        self.close()
        check_counts("ladybugdb load", counts, manifest_counts(data_dir))
        return {
            "build_s": build_s,
            "rows": counts,
            "store_apparent_bytes": os.path.getsize(path),
            "bulk_path": self.BULK_PATH,
            "indexes": ["the primary key of each node table"],
        }

    def cypher_rows(self, text, params):
        used = set(re.findall(r"\$(\w+)", text))  # LadybugDB refuses a parameter the text does not name
        return self._rows(text, {k: v for k, v in params.items() if k in used})

    def cy_write(self, text, params):
        statements = [t for t in text.split(";\n") if t.strip()]
        if len(statements) == 1:
            self.cypher_rows(text, params)
            return
        self.cx.execute("BEGIN TRANSACTION")  # one update is one transaction
        try:
            for t in statements:
                self.cypher_rows(t, params)
            self.cx.execute("COMMIT")
        except BaseException:
            with contextlib.suppress(Exception):  # LadybugDB may already have rolled back
                self.cx.execute("ROLLBACK")
            raise


# -- HumemDB: a table per node label, and per relationship type a table for each pair of labels it joins (`CREATE NODE TABLE`, `CREATE REL TABLE`, #1301)

HUMEM_PAIRS = {t: [(f, a, b, p) for f, x, a, b, p in sd.EDGES if x == t] for t in sd.TYPES}
HUMEM_TABLE = {  # LDBC's file of relationships -> the table HumemDB makes for its pair
    f: t if len(pairs) == 1 else f"{t}_{a}_{b}" for t, pairs in HUMEM_PAIRS.items() for f, a, b, _ in pairs
}


def humem_schema(node_columns, prop_type, extra=()):
    """The declaration: `node_columns(label)` is [(column, type)], `prop_type(name)` the type of a relationship property."""
    out = []
    for n in sd.NODES:
        cols = ", ".join(f"{c} {t}" for c, t in node_columns(n))
        out.append(f"CREATE NODE TABLE {n}({cols}, PRIMARY KEY (id))")
    for t, pairs in HUMEM_PAIRS.items():
        parts = [f"FROM {a} TO {b}" for _, a, b, _ in pairs]
        prop = pairs[0][3]
        if prop:
            parts.append(f"{prop} {prop_type(prop)}")
        out.append(f"CREATE REL TABLE {t}({', '.join(parts)})")
    return out + list(extra)


@functools.lru_cache(maxsize=1024)  # the texts are fixed, and a timed read asks for one on every call
def humem_labels(text):
    """No node has two labels: `Message` is `Post` or `Comment`, and a new one is the label it is. `Organisation` is named by the side that uses it."""
    text = re.sub(r":(Post|Comment):Message\b", r":\1", text)
    text = re.sub(r":Message\b", ":Post|Comment", text)
    return text.replace("(u:Organisation ", "(u:University ").replace("(comp:Organisation ", "(comp:Company ")


def humem_why(text):
    """Why a cell is a rewrite when only `humem_labels` changed its text, or None."""
    if humem_labels(text) != text:
        return "no node has two labels, so `Message` is written `Post|Comment` and `Organisation` as the label its side uses"


@functools.lru_cache(maxsize=1024)  # the texts are fixed, and a timed read asks for one on every call
def humem_tables(sql):
    """SQL written against LDBC's file names, over the tables of `CREATE REL TABLE`."""
    return re.sub(r"\b(" + "|".join(HUMEM_TABLE) + r")\b", lambda m: HUMEM_TABLE[m[1]], sql)


class SnbHumemDB(_Cypher):
    PORT = "humemdb"
    EXTRA_DEPS = [humemdb_pin.REQUIREMENT]
    TYPE = {"int": "INTEGER", "str": "TEXT", "list": "JSON"}
    BULK_PATH = "`executemany` in one transaction into one SQLite table per node label and relationship file, with `CREATE NODE TABLE` and `CREATE REL TABLE`, the name indexes, and `ANALYZE`"

    def load(self, data_dir, store):
        os.makedirs(store, exist_ok=True)
        path = os.path.join(store, self.FILE)
        for suffix in ("", "-wal", "-shm"):
            if os.path.exists(path + suffix):
                os.remove(path + suffix)
        self._connect(path)
        cx = self.cx
        t0 = time.time()
        memory_peak.stage("data")
        kinds = {"int": "INT64", "str": "STRING", "list": "STRING[]"}
        schema = humem_schema(lambda n: [(c, kinds[k]) for c, k in sd.columns(n)], lambda p: "INT64")
        with cx.transaction():
            for statement in schema:
                cx.cypher(statement)
            for n in sd.NODES:
                cols = sd.columns(n)
                lists = [i for i, (_, k) in enumerate(cols) if k == "list"]
                rows = ([json.dumps(v) if i in lists else v for i, v in enumerate(r)] for r in sd.rows(data_dir, n))
                put = f"INSERT INTO {n}({', '.join(c for c, _ in cols)}) VALUES ({', '.join('?' * len(cols))})"
                for chunk in sd.batched(rows):
                    cx.executemany(put, chunk)
            for f, _, _, _, prop in sd.EDGES:
                names = ["src", "dst"] + [prop] * bool(prop)
                put = f"INSERT INTO {HUMEM_TABLE[f]}({', '.join(names)}) VALUES ({', '.join('?' * len(names))})"
                for chunk in sd.batched(sd.rows(data_dir, f)):
                    cx.executemany(put, chunk)
        memory_peak.stage("index")
        for label, prop in INDEXED:
            for n in [label] if label in sd.NODES else [x for x, s in sd.SUPER.items() if s == label]:
                cx.execute(f"CREATE INDEX ix_{n}_{prop} ON {n} ({prop})")
        memory_peak.stage("finish")
        cx.execute("ANALYZE")
        cx.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchall()
        build_s = time.time() - t0
        memory_peak.stage("check")
        counts = self.snb_counts()
        self.close()
        check_counts("humemdb load", counts, manifest_counts(data_dir))
        return {
            "build_s": build_s,
            "rows": counts,
            "store_apparent_bytes": os.path.getsize(path),
            "bulk_path": self.BULK_PATH,
            "indexes": ["the traversal indexes of `CREATE REL TABLE`, and the names the queries look up"],
        }

    def humem_sql(self, text, params):
        """One SQL statement; HumemDB takes `?` parameters only, and a list goes as JSON text."""
        values = [params[n] for n in re.findall(r"\$(\w+)", text)]
        return self.cx.execute(
            re.sub(r"\$\w+", "?", humem_tables(text)), [json.dumps(v) if isinstance(v, list) else v for v in values]
        )

    def snb_counts(self):
        with self.check_reads():  # counts run in the loaded store and around the writes: they build no DuckDB copy
            return super().snb_counts()

    def rewrite_of(self, q):
        if q == "IC14":
            return own_text(self.PORT, q, "sql")[1]
        return super().rewrite_of(q) or humem_why(cypher_text(q, self.PORT)[0])

    def _paths(self, a, b):
        level, reply = statements(own_text(self.PORT, "IC14", "sql")[0])

        def friends(frontier):
            return self.humem_sql(level, {"frontier": frontier}).fetchall()

        def weight(x, y):
            return self.humem_sql(reply, {"x": x, "y": y}).fetchone()[0]

        return search_paths("IC14", a, b, friends, weight)

    def snb_rows(self, q, params):
        if q == "IC14":  # SQL: Cypher cannot return the shortest paths
            return self._paths(params["person1Id"], params["person2Id"])
        return super().snb_rows(q, params)

    def cypher_rows(self, text, params):
        return self._rows(text, params)

    def _rows(self, text, params=None):
        return super()._rows(humem_labels(text), params)

    def cy_write(self, text, params):
        for key in ("studyAt", "workAt"):  # HumemDB fixes a value's type from a key of a map, not from a list's element
            if key in params:
                params = {**params, key: [{"id": i, "year": y} for i, y in params[key]]}
        with self.cx.transaction():  # one update is one transaction
            for statement in statements(text):
                self._rows(statement, params)


# -- engines with their own language: LDBC publishes no text for it, so each query is written from its definition


def own_text(folder, q, ext):
    """(text, why it is not the engine's plain idiom, or None) of one query in `snb_queries/<folder>/`."""
    with open(os.path.join(QUERIES, folder, f"{file_of(q)}.{ext}"), encoding="utf-8") as fh:
        text = fh.read()
    why = re.search(r"^(?://|--) rewrite: (.*)$", text, re.M)
    return text, why.group(1) if why else None


def statements(text):
    """The statements of an update file (`;` at the end of a line), without its comment lines."""
    body = "\n".join(x for x in text.split("\n") if not x.startswith(("//", "--")))
    return [s.strip() for s in body.split(";\n") if s.strip()]


class _Own(Snb):
    def rewrite_of(self, q):
        return own_text(self.PORT, q, self.QUERY_FORM)[1]


class SnbArango(_Own):
    """A collection per super label and per relationship type; `label` tells a post from a comment."""

    QUERY_FORM = "aql"
    PORT = "arangodb"
    DOCS = list(dict.fromkeys(x.lower() for x in BASES.values()))
    AQL_INDEXES = [
        ("person", "firstName"),
        ("tag", "name"),
        ("tagclass", "name"),
        ("place", "name"),
        ("message", "creationDate"),
    ]
    WRITTEN = tuple(
        DOCS + sd.TYPES
    )  # what an update writes: the collections whose durability a run sets and reads back
    CLASS_SETTINGS = {
        arango.bc.BOUNDED: {"waitForSync": dict.fromkeys(WRITTEN, False)},
        arango.bc.STRICT: {"waitForSync": dict.fromkeys(WRITTEN, True)},
    }
    BULK_PATH = "`POST /_api/import` through `import_bulk`, a collection per node super label and per relationship type, batches of 5,000, indexes after the load"

    def index_plan(self):
        return [
            "the key of each document and the edge index on _from and _to",
            "names and `message.creationDate` (persistent)",
        ]

    def read_input(self, data_dir):
        return data_dir

    def fill(self, db, root):
        for c in self.DOCS:
            db.create_collection(c, sync=False)
        for c in sd.TYPES:
            db.create_collection(c, edge=True, sync=False)

        def put(name, docs):
            for chunk in sd.batched(docs):
                r = db.collection(name).import_bulk(chunk, halt_on_error=True, details=False, sync=False)
                if r.get("errors") or r.get("created") != len(chunk):
                    raise RuntimeError(f"the import into {name} answered {r}")

        for label in sd.NODES:
            names = [c for c, _ in sd.columns(label)]
            put(
                BASES[label].lower(),
                ({"_key": str(r[0]), "label": label, **dict(zip(names, r))} for r in sd.rows(root, label)),
            )
        for f, kind, a, b, prop in sd.EDGES:
            ends = BASES[a].lower(), BASES[b].lower()
            put(
                kind,
                (
                    {"_from": f"{ends[0]}/{r[0]}", "_to": f"{ends[1]}/{r[1]}", **({prop: r[2]} if prop else {})}
                    for r in sd.rows(root, f)
                ),
            )
        memory_peak.stage("index")
        for c, field in self.AQL_INDEXES:
            db.collection(c).add_persistent_index(fields=[field], name=f"ix_{field}")
        check_counts("arangodb load", memory_peak.aside("check", lambda: self.stored_counts(db)), manifest_counts(root))

    def stored_counts(self, db):
        out = {}
        for label in sd.NODES:
            out[label] = list(
                db.aql.execute(
                    f"FOR d IN {BASES[label].lower()} FILTER d.label == @label COLLECT WITH COUNT INTO n RETURN n",
                    bind_vars={"label": label},
                )
            )[0]
        out.update({t: db.collection(t).count() for t in sd.TYPES})
        return out

    def snb_counts(self):
        return self.stored_counts(self.db)

    def _binds(self, db, text, params):
        used = {
            k: v for k, v in params.items() if re.search(rf"@{k}\b", text)
        }  # AQL refuses a value the text does not name
        return list(db.aql.execute(text, bind_vars=used, batch_size=10000))

    def snb_rows(self, q, params):
        rows = self._binds(self.db, own_text(self.PORT, q, "aql")[0], params)
        return rows

    def snb_update(self, q, params):
        tx = self.db.begin_transaction(write=list(self.WRITTEN))  # one update is one transaction
        try:
            for s in statements(own_text(self.PORT, q, "aql")[0]):
                self._binds(tx, s, params)
            tx.commit_transaction()
        except BaseException:
            with contextlib.suppress(Exception):
                tx.abort_transaction()
            raise

    def aql(self, q, params):
        return self.answer(q, params)


def _surreal_vars(q, p):
    """The parameters of one query, and the record ids it names (`$p` the person, `$m` the message, and so on)."""
    rid = surreal._rid
    v = dict(p)
    if "personId" in p:
        v["p"] = rid("person", p["personId"])
    for key in ("messageId", "postId", "commentId"):
        if key in p:
            v["m"] = rid("message", p[key])
    for key, name, table in (
        ("person1Id", "p1", "person"),
        ("person2Id", "p2", "person"),
        ("forumId", "forum", "forum"),
        ("moderatorPersonId", "moderator", "person"),
        ("authorPersonId", "author", "person"),
        ("cityId", "city", "place"),
        ("countryId", "country", "place"),
    ):
        if key in p:
            v[name] = rid(table, p[key])
    if "tagIds" in p:
        v["tags"] = [rid("tag", i) for i in p["tagIds"]]
    if q == "INS1":
        v["study"] = [{"at": rid("organisation", i), "year": y} for i, y in p["studyAt"]]
        v["work"] = [{"at": rid("organisation", i), "year": y} for i, y in p["workAt"]]
    if q == "INS7":
        v["parent"] = rid("message", p["replyToPostId"] + p["replyToCommentId"] + 1)
    return v


class SnbSurreal(_Own):
    """A table per super label and a relation table per type; the record id is the node's id, `key` holds it as a number."""

    QUERY_FORM = "surql"
    PORT = "surrealdb"
    TABLES = list(dict.fromkeys(x.lower() for x in BASES.values()))
    SQL_INDEXES = [
        ("person", "firstName"),
        ("tag", "name"),
        ("tagclass", "name"),
        ("place", "name"),
        ("message", "creationDate"),
    ]

    def rewrite_of(self, q):
        if q in ("IC13", "IC14"):
            return "one statement per level from the client, as the SQLite reference searches"
        return own_text(self.PORT, q, "surql")[1]

    def index_plan(self):
        return [
            "the record id is the key",
            "the graph pointers of the relation tables",
            "names and `message.creationDate`",
        ]

    def _load_data(self, root):
        for t in self.TABLES:
            self._retry(f"DEFINE TABLE {t} SCHEMALESS")
        for t in sd.TYPES:
            self._retry(f"DEFINE TABLE {t} TYPE RELATION SCHEMALESS")
        rid = surreal._rid
        for label in sd.NODES:
            names = [c for c, _ in sd.columns(label)][1:]
            table = BASES[label].lower()
            for chunk in sd.batched(sd.rows(root, label)):
                docs = [
                    {
                        "id": rid(table, r[0]),
                        "key": r[0],
                        "label": label,
                        **{n: v for n, v in zip(names, r[1:]) if v is not None},
                    }
                    for r in chunk
                ]
                self._retry(f"INSERT INTO {table} $rows RETURN NONE", {"rows": docs})
        for f, kind, a, b, prop in sd.EDGES:
            x, y = BASES[a].lower(), BASES[b].lower()
            for chunk in sd.batched(sd.rows(root, f)):
                edges = [{"in": rid(x, r[0]), "out": rid(y, r[1]), **({prop: r[2]} if prop else {})} for r in chunk]
                self._retry(f"INSERT RELATION INTO {kind} $rows RETURN NONE", {"rows": edges})
        memory_peak.stage("index")
        for table, field in self.SQL_INDEXES:
            self._define_index(f"ix_{table}_{field}", table, field)
        counts = memory_peak.aside("check", self.counts)
        check_counts(f"{self.name} load", counts, manifest_counts(root))
        return counts

    def counts(self):
        def count(text):
            with surreal.surreal_common.verify_timeout(self.cx):  # the load's check: not the client's 30 s
                r = self._last(text)
            return int(r[0]["n"]) if r else 0

        out = {
            label: count(f"SELECT count() AS n FROM {BASES[label].lower()} WHERE label = '{label}' GROUP ALL")
            for label in sd.NODES
        }
        out.update({t: count(f"SELECT count() AS n FROM {t} GROUP ALL") for t in sd.TYPES})
        return out

    def snb_counts(self):
        return self.counts()

    def snb_rows(self, q, params):
        if q in ("IC13", "IC14"):
            return self._paths(q, params["person1Id"], params["person2Id"])
        return self._last(own_text(self.PORT, q, "surql")[0], _surreal_vars(q, params))

    def _paths(self, q, a, b):
        rid = surreal._rid

        def friends(frontier):
            found = self._last(
                "SELECT key, array::concat(->KNOWS->person.key, <-KNOWS<-person.key) AS friends FROM $f",
                {"f": [rid("person", k) for k in frontier]},
            )
            return [(row["key"], y) for row in found for y in row["friends"]]

        def weight(x, y):
            posts = self._last(
                "RETURN array::flatten($x<-HAS_CREATOR<-(message WHERE label = 'Comment')->REPLY_OF->message).filter(|$m| array::first($m->HAS_CREATOR->person) = $y).map(|$m| $m.label)",
                {"x": rid("person", x), "y": rid("person", y)},
            )
            return sum(1.0 if label == "Post" else 0.5 for label in posts)

        return search_paths(q, a, b, friends, weight)

    def snb_update(self, q, params):
        self._txn(statements(own_text(self.PORT, q, "surql")[0]), _surreal_vars(q, params))

    def surql(self, q, params):
        return self.answer(q, params)


class SnbMongo(_Own):
    """A collection per node super label, with each to-one relationship as a field of the document (as `message.creator` of this lane), and a collection per many-to-many
    relationship; `knows` holds a friendship once per direction, which `$graphLookup` walks. A query is an aggregation pipeline written as JSON, `"@name"` its parameters."""

    QUERY_FORM = "mql"
    PORT = "mongodb"

    def is_conflict(self, exc):
        # the label the driver documents for a whole transaction to run again; an unknown commit result does not carry it
        label = getattr(exc, "has_error_label", None)
        return bool(label) and label("TransientTransactionError")

    NODE_COLLECTIONS = list(dict.fromkeys(x.lower() for x in BASES.values()))
    TO_ONE = {  # (file of the relationship) -> (collection, field, the file names the document second)
        "City_isPartOf_Country": ("place", "partOf", False),
        "Country_isPartOf_Continent": ("place", "partOf", False),
        "TagClass_isSubclassOf_TagClass": ("tagclass", "parent", False),
        "Tag_hasType_TagClass": ("tag", "type", False),
        "University_isLocatedIn_City": ("organisation", "place", False),
        "Company_isLocatedIn_Country": ("organisation", "place", False),
        "Person_isLocatedIn_City": ("person", "city", False),
        "Post_isLocatedIn_Country": ("message", "country", False),
        "Comment_isLocatedIn_Country": ("message", "country", False),
        "Post_hasCreator_Person": ("message", "creator", False),
        "Comment_hasCreator_Person": ("message", "creator", False),
        "Comment_replyOf_Post": ("message", "replyOf", False),
        "Comment_replyOf_Comment": ("message", "replyOf", False),
        "Forum_containerOf_Post": ("message", "forum", True),
        "Forum_hasModerator_Person": ("forum", "moderator", False),
    }
    TO_MANY = {  # file -> (collection, field of the first end, field of the second, field of the property)
        "Forum_hasMember_Person": ("has_member", "forum", "person", "joinDate"),
        "Forum_hasTag_Tag": ("forum_has_tag", "forum", "tag", None),
        "Post_hasTag_Tag": ("has_tag", "message", "tag", None),
        "Comment_hasTag_Tag": ("has_tag", "message", "tag", None),
        "Person_hasInterest_Tag": ("has_interest", "person", "tag", None),
        "Person_knows_Person": ("knows", "src", "dst", "creationDate"),
        "Person_likes_Post": ("likes", "person", "message", "creationDate"),
        "Person_likes_Comment": ("likes", "person", "message", "creationDate"),
        "Person_studyAt_University": ("study_at", "person", "organisation", "classYear"),
        "Person_workAt_Company": ("work_at", "person", "organisation", "workFrom"),
    }
    NAMED = [
        ("person", "firstName"),
        ("tag", "name"),
        ("tagclass", "name"),
        ("place", "name"),
        ("message", "creationDate"),
    ]
    BULK_PATH = (
        "`mongoimport` of the pinned image, one process per collection fed with NDJSON written before the clock (each to-one relationship already a field of its document), "
        "one insertion worker per core (at most 8), write concern {w: 1, j: false}; the indexes after the load"
    )

    def index_plan(self):
        return [
            "id of each node collection, unique",
            "both ends of each relationship: the fields of the to-one ones and of the edge collections (knows as (src, dst) and dst)",
            "names and `message.creationDate`",
            "created after the load, inside the clock of the load",
        ]

    def indexes(self):
        """(collection, keys, options)."""
        out = [(c, ["id"], {"unique": True}) for c in self.NODE_COLLECTIONS]
        out += [(c, [field], {}) for c, field in self.NAMED]
        out += [(c, [field], {}) for c, field, _ in dict.fromkeys(self.TO_ONE.values())]
        out += [("knows", ["src", "dst"], {}), ("knows", ["dst"], {})]
        for c, a, b, _ in dict.fromkeys(self.TO_MANY.values()):
            if c != "knows":
                out += [(c, [a], {}), (c, [b], {})]
        return out

    def read_input(self, data_dir):
        return data_dir

    def _write_ndjson(self, root, out):
        """{collection: NDJSON file}. The to-one relationships are joined to their documents through a scratch SQLite file, so no file is held in memory."""
        import sqlean as sqlite3  # the pinned SQLite, sqlite_pin.py

        join = sqlite3.connect(os.path.join(out, "join.sqlite"), timeout=time_limits.QUERY_LIMIT_S)
        for c, field, _ in dict.fromkeys(self.TO_ONE.values()):
            join.execute(f'CREATE TABLE "{c}.{field}" (id INTEGER PRIMARY KEY, other INTEGER)')
        for f, (c, field, second) in self.TO_ONE.items():
            pairs = ((r[1], r[0]) if second else (r[0], r[1]) for r in sd.rows(root, f))
            join.executemany(f'INSERT INTO "{c}.{field}" VALUES (?, ?)', pairs)
        files, handles = {}, {}

        def put(coll, doc):
            if coll not in handles:
                files[coll] = os.path.join(out, coll + ".ndjson")
                handles[coll] = open(files[coll], "w", encoding="utf-8")
            handles[coll].write(json.dumps(doc, separators=(",", ":")) + "\n")

        for label in sd.NODES:
            coll = BASES[label].lower()
            names = [c for c, _ in sd.columns(label)]
            fields = [field for c, field, _ in dict.fromkeys(self.TO_ONE.values()) if c == coll]
            for r in sd.rows(root, label):
                doc = {"label": label, **{n: v for n, v in zip(names, r) if v is not None}}
                for field in fields:
                    row = join.execute(f'SELECT other FROM "{coll}.{field}" WHERE id = ?', (r[0],)).fetchone()
                    if row:
                        doc[field] = row[0]
                put(coll, doc)
        for f, (coll, a, b, prop) in self.TO_MANY.items():
            for r in sd.rows(root, f):
                doc = {a: r[0], b: r[1], **({prop: r[2]} if prop else {})}
                put(coll, doc)
                if coll == "knows":
                    put(coll, {**doc, a: r[1], b: r[0]})
        for fh in handles.values():
            fh.close()
        join.close()
        return files

    def after_indexes(self):
        """What a suite builds from the loaded graph, inside the clock of the load."""

    def load(self, data_dir, store):
        os.makedirs(store, exist_ok=True)
        tmp = os.path.join(store, "ndjson")
        shutil.rmtree(tmp, ignore_errors=True)
        os.makedirs(tmp)
        golden = self.new_golden(store, "gl_mongo_golden")
        ok = False
        try:
            t_prepare = time.time()
            files = self._write_ndjson(data_dir, tmp)
            prepare_s = time.time() - t_prepare  # the to-one fields joined to their documents, outside `build_s`
            t_start = time.time()
            self._up(golden)
            container_start_s = time.time() - t_start
            t0 = time.time()
            memory_peak.stage("data")
            version = self.cl.server_info()["version"]
            mongo.mb.import_files(mongo.DBNAME, files, self.cpus, False)
            memory_peak.stage("index")
            for coll, keys, opts in self.indexes():
                self.db[coll].create_index([(k, 1) for k in keys], **opts)
            self.after_indexes()
            build = time.time() - t0
            memory_peak.stage("check")
            counts = self.snb_counts()
            check_counts("mongodb load", counts, manifest_counts(data_dir))
            self.cl.close()
            self.cl = self.db = None
            self.stop_server()
            ok = True
        finally:  # a failed load must not leave its server or its data directory behind
            shutil.rmtree(tmp, ignore_errors=True)
            if not ok:
                self.cl = self.db = None
                self.drop_golden(golden)
        self.save_store(store, golden, self.IMAGE)
        return {
            "build_s": build,
            "prepare_s": prepare_s,
            "container_start_s": container_start_s,
            "rows": counts,
            "bulk_path": self.BULK_PATH,
            "indexes": self.index_plan(),
            "server_version": version,
        }

    def snb_counts(self):
        def n(coll, **where):
            return int(self.db[coll].count_documents(where))

        out = {label: n(BASES[label].lower(), label=label) for label in sd.NODES}
        out.update(dict.fromkeys(sd.TYPES, 0))
        kind = {e[0]: e[1] for e in sd.EDGES}
        seen = set()
        for f, (coll, field, _) in self.TO_ONE.items():
            if (kind[f], coll) not in seen:
                seen.add((kind[f], coll))
                out[kind[f]] += n(coll, **{field: {"$exists": True}})
        for f, (coll, *_) in self.TO_MANY.items():
            if (kind[f], coll) not in seen:
                seen.add((kind[f], coll))
                out[kind[f]] += n(coll) // (2 if coll == "knows" else 1)
        return out

    def _text(self, q):
        """The JSON of one query's file, its comment lines left out."""
        text = own_text(self.PORT, q, "mql")[0]
        return json.loads("\n".join(x for x in text.split("\n") if not x.startswith("//")))

    def _run(self, query, params):
        docs = self.db[query["aggregate"]].aggregate(_bind(query["pipeline"], params), allowDiskUse=True)
        return list(docs)

    def snb_rows(self, q, params):
        if q == "IC13" and params["person1Id"] == params["person2Id"]:
            return [(0,)]
        if q == "IC14":
            return self._paths(params["person1Id"], params["person2Id"])
        rows = self._run(self._text(q), params)
        return rows or [(-1,)] if q == "IC13" else rows

    def _paths(self, a, b):
        text = self._text("IC14")

        def friends(frontier):
            return [(d["src"], d["dst"]) for d in self._run(text["level"], {"frontier": frontier})]

        def weight(x, y):
            docs = self._run(text["weight"], {"x": x, "y": y})
            return docs[0]["weight"] if docs else 0.0

        return search_paths("IC14", a, b, friends, weight)

    def snb_update(self, q, params):
        from pymongo import WriteConcern

        if q == "INS7":  # one of the two is -1
            params = {**params, "replyOfId": params["replyToPostId"] + params["replyToCommentId"] + 1}
        wc = WriteConcern(w=1, j=(self.durability == mongo.bc.STRICT))
        with self.cl.start_session() as sess, sess.start_transaction(write_concern=wc):  # one update is one transaction
            for op in self._text(q):
                each = params[op["each"]] if "each" in op else [None]
                docs = [_bind(op["document"], params, e) for e in each]
                # an empty string is no value, as in the load
                docs = [{k: v for k, v in d.items() if v != ""} for d in docs]
                if docs:
                    self.db[op["insert"]].insert_many(docs, session=sess)

    def mql(self, q, params):
        return self.answer(q, params)


def _bind(value, params, each=None):
    """`value` with each string `"@name"` replaced by that parameter, and `"@each"` or `"@each.0"` by the element of the list an insert walks."""
    if isinstance(value, dict):
        return {k: _bind(v, params, each) for k, v in value.items()}
    if isinstance(value, list):
        return [_bind(v, params, each) for v in value]
    if isinstance(value, str) and value.startswith("@"):
        name, _, i = value[1:].partition(".")
        v = each if name == "each" else params[name]
        return v[int(i)] if i else v
    return value


# ---------------------------------------------------------------- the classes: an SNB class is the lane's class of the same name with the methods above in front

_MIXINS = [
    (SnbArcade, arcadedb.CLASSES),
    (SnbNeo4j, bolt.CLASSES),
    (SnbLadybug, embedded.CLASSES),
    (SnbHumemDB, humem.CLASSES),
    (SnbArango, arango.CLASSES),
    (SnbSurreal, surreal.CLASSES),
    (SnbMongo, mongo.CLASSES),
]
ENGINES = {}


def register(mixin, classes):
    for c in classes:
        if not c.name.endswith("_nogav"):  # no view on an SNB root, so the second arm would be the first
            forms = {q: [mixin.QUERY_FORM] for q in IDS}
            ENGINES[c.name] = type(f"Snb_{c.name}", humem.suite_bases(mixin, c), {"FORMS": forms})


for m_, c_ in _MIXINS:
    register(m_, c_)


def add_reference(sqlite_class):
    register(SnbSQLite, [sqlite_class])


def suite_of(root):
    return sd.suite_of(root)


def scale_name(root, profile):
    with open(os.path.join(root, "inputs.json")) as fh:
        sf = json.load(fh)["generator"].get("sf")
    if sf is None:
        size = profile
    elif float(sf) >= 10:
        size = "large"  # the scale name picks the load and cell limits
    else:
        size = "small" if float(sf) == 1 else f"sf{sf}"
    return f"snbiv1_{size}"


# ---------------------------------------------------------------- prepare, qualify, and the timed update cells


def draw_params(root, work):
    """The bindings of the timed read cells (the parameters of the published operations) and their answers on the loaded state, from the SQLite reference.

    A read that names a person or a message some update creates is left to the replay: on the loaded state it would time an index miss."""
    params, golden = {q: [] for q in IDS}, {q: [] for q in IDS}
    new = {"person": set(), "message": set()}
    for o in sd.ops(root):
        if o["q"] in ("INS1", "INS6", "INS7"):
            new["person" if o["q"] == "INS1" else "message"].update(sd.new_ids(o["q"], o["p"]))
    for o in sd.ops(root):
        p = o["p"]
        if o["q"] in sd.READS and not (
            new["person"] & {p.get(k) for k in ("personId", "person1Id", "person2Id")}
            or p.get("messageId") in new["message"]
        ):
            params[o["q"]].append(p)
    empty = [q for q in sd.READS if not params[q]]
    if empty:
        raise RuntimeError(f"{root}: no read of {', '.join(empty)} names only loaded data")
    store = tempfile.mkdtemp(prefix="snb-reference-", dir=work)
    try:
        eng = ENGINES["sqlite"](cpus="0-1", mem_gb=2)
        eng.load(root, store)
        eng.open(store, os.path.join(store, "run"), False)
        for q in sd.READS:
            golden[q] = [eng.sql(q, p) for p in params[q]]
        eng.close()
    finally:
        shutil.rmtree(store)
    params["warm"] = {q: min(WARM, len(params[q]) // 2) for q in sd.READS}
    params["ops_root"] = os.path.abspath(root)
    return params, golden


def replay(eng, root, is_syntax_error, skip=(), track=None, log=lambda *a: None):
    """Run the operations of `root` in order on the writable store `eng` has open and judge every query: {query: forms entry}."""
    failed, seen, extra, broken_updates = {}, dict.fromkeys(IDS, 0), {}, []
    for o in sd.ops(root):
        q, p = o["q"], o["p"]
        if q in failed or q in skip:
            continue
        if track:
            track(q)
        try:
            if q in sd.INS:
                eng.snb_update(q, p)
                for k, v in sd.added(q, p).items():
                    extra[k] = extra.get(k, 0) + v
            else:
                got = getattr(eng, eng.QUERY_FORM)(q, p)
                if got != o["r"]:
                    failed[q] = (
                        "wrong",
                        f"parameters {json.dumps(p)}: expected {o['r'][:2]} ({len(o['r'])} rows), got {got[:2]} ({len(got)} rows)",
                    )
            seen[q] += 1
        except NotImplementedError as e:
            failed[q] = ("cannot express", f"{type(e).__name__}: {e}")
        except Exception as e:  # noqa: BLE001 - the error is the query's result
            failed[q] = ("cannot express" if is_syntax_error(e) else "error", f"{type(e).__name__}: {e}")
        if q in failed:
            if q in sd.INS:
                broken_updates.append(q)
            elif broken_updates:  # the store no longer holds what the published answer was computed on: not judged
                failed[q] = ("not run", f"after {', '.join(broken_updates)} failed; {failed[q][1]}")
            log(q, *failed[q])
    if track:
        track(None)
    want = manifest_counts(root)
    for k, v in extra.items():
        want[k] += v
    got = eng.snb_counts()
    off = {k: (got[k], want[k]) for k in want if got[k] != want[k]}
    if off:  # an update ran and did not store what it was given
        for q in sd.INS:
            touched = {k for o in sd.ops(root) if o["q"] == q for k, v in sd.added(q, o["p"]).items() if v}
            if q not in failed and touched & set(off):
                failed[q] = (
                    "wrong",
                    f"(stored, expected) after the updates: { {k: off[k] for k in touched & set(off)} }",
                )
                log(q, *failed[q])
    forms = {}
    for q in IDS:
        if q in skip:
            continue
        if q in failed:
            outcome, error = failed[q]
            forms[q] = {
                "outcome": outcome,
                "error": error[:600],
                "tried": [{"form": eng.QUERY_FORM, "status": outcome}],
            }
        elif not seen[q]:
            forms[q] = {"outcome": "not run", "error": "the data root has no operation of this query", "tried": []}
        else:
            why = eng.rewrite_of(q)
            forms[q] = {"form": eng.QUERY_FORM, "outcome": "rewrite" if why else "answered", "checked": seen[q]}
            if why:
                forms[q]["why"] = why
    return forms


def run_update(eng, cell, params, row, cap_s, clock=time.perf_counter):
    """A timed INS cell: every update of the data root in order on a writable copy (an update may name what an earlier one made), the cell's own ones timed.

    The meter's window opens at the first timed update; the other updates between two timed ones fall inside it."""
    q, times, spent = cell["workload"], [], 0.0
    extra, replayed_first = {}, False  # an update replayed before the first timed one has touched the store
    available = sum(o["q"] == q for o in sd.ops(params["ops_root"]))
    if not available:
        raise RuntimeError(f"{params['ops_root']} has no {q} operation to time")
    for o in sd.ops(params["ops_root"]):
        if o["q"] not in sd.INS:
            continue
        if o["q"] == q and not times:
            memory_peak.window_mark("start")
        elif o["q"] != q and not times:
            replayed_first = True
        with tcells.capped_op(cap_s):
            t0 = clock()
            eng.snb_update(o["q"], o["p"])
            dt = clock() - t0
        for k, v in sd.added(o["q"], o["p"]).items():
            extra[k] = extra.get(k, 0) + v
        if o["q"] == q:
            times.append(dt * 1000)
            spent += dt
    memory_peak.window_mark("end", len(times))
    want = manifest_counts(params["ops_root"])
    for k, v in extra.items():
        want[k] += v
    got = eng.snb_counts()
    ordered = sorted(times)
    median = statistics.median(times)
    row.update(
        {
            "ops": len(times),
            "iters": len(times),
            "bindings": len(times),
            "warm_ops": 0,
            "bindings_available": available,
            "cold_ms": None if replayed_first else times[0],
            "median_ms": median,
            **client_runner.tail_fields(ordered),
            "min_ms": ordered[0],
            "max_ms": ordered[-1],
            "total_s": spent,
            "ops_per_s": len(times) / spent if spent > 0 else None,
            "answer_ok": got == want,
            "answer_cold_ok": got == want,
            "answer_note": None
            if got == want
            else f"(stored, expected): { {k: (got[k], want[k]) for k in want if got[k] != want[k]} }",
            "metrics": {"median_ms": median},
        }
    )
    return row


# the id an update makes, and the kind of node each parameter names: what an update needs from an earlier one
FRESH_ID = 10**15  # above every node id of the SNB data and its stream
_MADE = {"INS1": "personId", "INS4": "forumId", "INS6": "postId", "INS7": "commentId"}
_NAMES = {
    **dict.fromkeys(("personId", "person1Id", "person2Id", "authorPersonId", "moderatorPersonId"), "person"),
    **dict.fromkeys(("postId", "commentId", "replyToPostId", "replyToCommentId"), "message"),
    "forumId": "forum",
}


def _made(o):
    k = _MADE.get(o["q"])
    return {(_NAMES[k], o["p"][k])} if k else set()


def _needs(o):
    return {(_NAMES[k], v) for k, v in o["p"].items() if k in _NAMES and v != -1} - _made(o)


def client_updates(ops, q):
    """(what is applied before the clients start, the updates of `q` the clients send). The first are the updates of other kinds that make a node one of the
    second names, and what those name in turn, in the order of the stream. An update of `q` that names a node an update of `q` makes (a reply to a new comment)
    is left out: clients at the same time do not keep that order."""
    ops = [o for o in ops if o["q"] in sd.INS]
    mine = [o for o in ops if o["q"] == q]
    own = set().union(*map(_made, mine))
    mine = [o for o in mine if not _needs(o) & own]
    need = set().union(*map(_needs, mine))
    first = []
    for o in reversed(ops):
        if o["q"] != q and _made(o) & need:
            first.append(o)
            need |= _needs(o)
    return first[::-1], mine


def run_update_clients(eng, cell, params, row, on_cap):
    """An INS cell with several clients on a writable copy. An update that makes a node (INS1, INS4, INS6, INS7) is sent again with a new id at each round, so the
    window is filled. One that only adds a relationship (INS2, INS3, INS5, INS8) is sent once, from every update of the published stream: the first tenth as the
    warm-up, and the window ends after the run time or when they are used up. The counts must then be the loaded ones plus what the acknowledged updates add."""
    q, clients = client_runner.split(cell["workload"])
    first, mine = client_updates(sd.client_ops(params["ops_root"]), q)
    if not mine:
        raise RuntimeError(f"{params['ops_root']} has no {q} operation to time")
    for o in first:
        with tcells.capped_op():
            eng.snb_update(o["q"], o["p"])
    repeat = q in _MADE
    if repeat:
        mine = mine * -(-clients // len(mine))  # every client has one, each with ids of its own
        n = len(mine)

        def versions(
            part,
        ):  # ids above every id of the data, never the same twice (`part`: the warm-up, then the window)
            return [
                graph_writes.FreshIds((q,), {**o["p"], _MADE[q]: FRESH_ID + part * n + i}, _MADE[q], 2 * n)
                for i, o in enumerate(mine)
            ]

        warm, timed, warm_ops, timed_ops = versions(0), versions(1), mine, mine
    else:
        n_warm = len(mine) // 10
        args = [(o["q"], o["p"]) for o in mine]
        warm, timed, warm_ops, timed_ops = args[:n_warm], args[n_warm:], mine[:n_warm], mine[n_warm:]
    mode, opener = client_runner.form_opener(eng, "graph_snb", "snb_update", q, True)
    client_runner.announce(row, clients, mode)
    try:
        many = client_runner.run(
            opener,
            warm,
            timed,
            mode,
            cap=True,
            clients=clients,
            variants=repeat,
            warm_rounds=repeat,
            one_pass=False,
            once=not repeat,
        )
    except tcells.OpOverCap:
        if on_cap:
            on_cap(time.perf_counter())
        raise
    want = manifest_counts(params["ops_root"])
    ran = [(o, 1) for o in first] + list(zip(warm_ops, many["warm_runs"])) + list(zip(timed_ops, many["runs"]))
    for o, times in ran:
        for k, v in sd.added(o["q"], o["p"]).items():
            want[k] += v * times
    got = eng.snb_counts()
    note = "" if got == want else f"(stored, expected): { {k: (got[k], want[k]) for k in want if got[k] != want[k]} }"
    row.update(
        {
            "warm_ops": many["warm_ops"],
            "bindings_available": len(timed),
            "ops_used_up": not repeat and many["ops"] == len(timed),
            **client_runner.row_fields(many, mode, eng.klass == "in-process", got == want, note),
        }
    )
    graph_writes.withhold(row, len(timed), clients)
    return row


# ---------------------------------------------------------------- the stand-in

PROFILES = {"micro": 30, "smoke": 60, "small": 300, "dense": 600}
BASE_MS, DAY = 1_300_000_000_000, 86_400_000


def generate(root, profile="smoke", seed=data.GEN_SEED):
    """A stand-in of the SNB schema from a seed with operations of all 29 queries, its answers from the SQLite reference. Never a result."""
    rnd = random.Random(seed)
    n, ids = PROFILES[profile], itertools.count(1)
    take = lambda k: [next(ids) for _ in range(k)]  # noqa: E731
    when = lambda: BASE_MS + rnd.randrange(400 * DAY)  # noqa: E731
    node = {
        "Continent": take(2),
        "Country": take(4),
        "City": take(8),
        "University": take(4),
        "Company": take(6),
        "TagClass": take(4),
        "Tag": take(16),
    }
    node.update(Person=take(n), Forum=take(n // 4), Post=take(n * 4), Comment=take(n * 6))
    one = lambda a, b: [(x, rnd.choice(node[b])) for x in node[a]]  # noqa: E731
    some = lambda a, b, lo, hi: [(x, y) for x in node[a] for y in rnd.sample(node[b], rnd.randrange(lo, hi + 1))]  # noqa: E731
    name = lambda i: ["Ada", "Bo", "Cy", "Dee"][i % 4]  # noqa: E731
    rows = {
        label: [[i, f"{label}_{i}"] for i in node[label]]
        for label in ("City", "Country", "Continent", "University", "Company", "TagClass", "Tag")
    }
    rows["Person"] = [
        [
            i,
            name(i),
            f"L{i % 7}",
            rnd.choice(["male", "female"]),
            rnd.randrange(0, 900) * DAY,
            when(),
            "1.2.3.4",
            "Firefox",
            ["en", "nl"][: 1 + i % 2],
            [f"{i}@x.org", f"{i}@y.org"][: 1 + i % 2],
        ]
        for i in node["Person"]
    ]
    rows["Forum"] = [[i, f"Forum {i}", when()] for i in node["Forum"]]
    rows["Post"] = [
        [
            i,
            f"{i}.jpg" if i % 5 == 0 else None,
            when(),
            "1.2.3.4",
            "Opera",
            "en",
            None if i % 5 == 0 else f"post {i}",
            7,
        ]
        for i in node["Post"]
    ]
    rows["Comment"] = [[i, when(), "1.2.3.4", "Opera", f"comment {i}", 9] for i in node["Comment"]]
    to_post, to_comment = [], []
    for k, c in enumerate(node["Comment"]):
        if k and rnd.random() < 0.4:
            to_comment.append((c, node["Comment"][rnd.randrange(k)]))
        else:
            to_post.append((c, rnd.choice(node["Post"])))
    pairs = sorted({tuple(sorted(rnd.sample(node["Person"], 2))) for _ in range(n * 4)})
    edges = {
        "City_isPartOf_Country": one("City", "Country"),
        "Country_isPartOf_Continent": one("Country", "Continent"),
        "TagClass_isSubclassOf_TagClass": [(c, node["TagClass"][0]) for c in node["TagClass"][1:]],
        "Tag_hasType_TagClass": one("Tag", "TagClass"),
        "University_isLocatedIn_City": one("University", "City"),
        "Company_isLocatedIn_Country": one("Company", "Country"),
        "Person_isLocatedIn_City": one("Person", "City"),
        "Post_isLocatedIn_Country": one("Post", "Country"),
        "Comment_isLocatedIn_Country": one("Comment", "Country"),
        "Post_hasCreator_Person": one("Post", "Person"),
        "Comment_hasCreator_Person": one("Comment", "Person"),
        "Comment_replyOf_Post": to_post,
        "Comment_replyOf_Comment": to_comment,
        "Forum_containerOf_Post": [(rnd.choice(node["Forum"]), x) for x in node["Post"]],
        "Forum_hasModerator_Person": one("Forum", "Person"),
        "Forum_hasMember_Person": [(a, b, when()) for a, b in some("Forum", "Person", 2, 12)],
        "Forum_hasTag_Tag": some("Forum", "Tag", 0, 2),
        "Post_hasTag_Tag": some("Post", "Tag", 0, 3),
        "Comment_hasTag_Tag": some("Comment", "Tag", 0, 2),
        "Person_hasInterest_Tag": some("Person", "Tag", 1, 4),
        "Person_knows_Person": [(a, b, when()) for a, b in pairs],
        "Person_likes_Post": [(a, b, when()) for a, b in some("Person", "Post", 0, 5)],
        "Person_likes_Comment": [(a, b, when()) for a, b in some("Person", "Comment", 0, 5)],
        "Person_studyAt_University": [(a, b, 2000 + a % 10) for a, b in some("Person", "University", 0, 1)],
        "Person_workAt_Company": [(a, b, 2000 + a % 12) for a, b in some("Person", "Company", 0, 2)],
    }
    written = {r[0]: r[2] for r in rows["Post"]} | {r[0]: r[1] for r in rows["Comment"]}
    for f in ("Person_likes_Post", "Person_likes_Comment"):  # a like comes after its message, as in LDBC's data
        edges[f] = [(a, b, written[b] + rnd.randrange(1, 30 * DAY)) for a, b, _ in edges[f]]
    w = sd._Writer(root)
    for f in sd.NODES:
        w.put(f, rows[f])
    for e in sd.EDGES:
        w.put(e[0], edges[e[0]])
    updates, reads = _standin_ops(rnd, node, pairs, next(ids) + 1000, when)
    w.finish(updates + reads, {"kind": "standin", "name": "graph_snb.generate", "seed": seed, "profile": profile})

    # the answers: the reference replays the same operations
    store = tempfile.mkdtemp(prefix="snb-standin-")
    try:
        eng = ENGINES["sqlite"](cpus="0-1", mem_gb=2)
        eng.load(root, store)
        eng.open(store, os.path.join(store, "run"), True)
        done = []
        for o in updates + reads:
            if o["q"] in sd.INS:
                eng.snb_update(o["q"], o["p"])
            else:
                o = {**o, "r": eng.sql(o["q"], o["p"])}
            done.append(o)
        eng.close()
    finally:
        shutil.rmtree(store)
    return w.finish(done, {"kind": "standin", "name": "graph_snb.generate", "seed": seed, "profile": profile})


def _standin_ops(rnd, node, pairs, fresh, when):
    """(updates, reads): all eight updates, a new person with a new friend among them, then every read about what the updates touched."""
    ids = itertools.count(fresh)
    a, b = pairs[0]
    person, forum, post, comment = next(ids), next(ids), next(ids), next(ids)
    base = {"creationDate": BASE_MS + 401 * DAY, "locationIP": "1.2.3.4", "browserUsed": "Opera"}
    updates = [
        ("INS1", {**base, "personId": person, "personFirstName": "Zed", "personLastName": "New", "gender": "female", "birthday": 25 * DAY, "cityId": node["City"][0],
                  "languages": ["de", "fr"], "emails": ["z@x.org"], "tagIds": node["Tag"][:2], "studyAt": [[node["University"][0], 2001]], "workAt": [[node["Company"][0], 2002]]}),
        ("INS8", {"person1Id": a, "person2Id": person, "creationDate": BASE_MS + 402 * DAY}),
        ("INS4", {"forumId": forum, "forumTitle": "New forum", "moderatorPersonId": person, "tagIds": node["Tag"][:1], "creationDate": BASE_MS + 402 * DAY}),
        ("INS5", {"forumId": forum, "personId": b, "joinDate": BASE_MS + 403 * DAY}),
        ("INS6", {**base, "postId": post, "imageFile": "", "language": "en", "content": "new post", "length": 8, "authorPersonId": b, "forumId": forum,
                  "countryId": node["Country"][0], "tagIds": node["Tag"][:2], "creationDate": BASE_MS + 404 * DAY}),
        ("INS7", {**base, "commentId": comment, "content": "new comment", "length": 11, "authorPersonId": person, "countryId": node["Country"][1],
                  "replyToPostId": post, "replyToCommentId": -1, "tagIds": node["Tag"][2:4], "creationDate": BASE_MS + 405 * DAY}),
        ("INS2", {"personId": person, "postId": post, "creationDate": BASE_MS + 406 * DAY}),
        ("INS3", {"personId": a, "commentId": comment, "creationDate": BASE_MS + 407 * DAY}),
    ]  # fmt: skip
    far = BASE_MS + 500 * DAY
    reads = []
    for k in range(6):
        p, q = (a, b) if k == 0 else (rnd.choice(node["Person"]), rnd.choice(node["Person"]))
        m = [post, comment, rnd.choice(node["Post"]), rnd.choice(node["Comment"]), node["Post"][0], node["Comment"][0]][
            k
        ]
        start = BASE_MS + (k % 3) * 100 * DAY
        reads += [
            ("IC1", {"personId": p, "firstName": ["Zed", "Ada", "Bo", "Cy", "Dee", "Ada"][k]}),
            ("IC2", {"personId": p, "maxDate": far}),
            ("IC3", {"personId": p, "countryXName": f"Country_{node['Country'][0]}", "countryYName": f"Country_{node['Country'][1]}", "startDate": BASE_MS, "durationDays": 500, "endDate": far}),
            ("IC4", {"personId": p, "startDate": start, "durationDays": 200, "endDate": start + 200 * DAY}),
            ("IC5", {"personId": p, "minDate": start}),
            ("IC6", {"personId": p, "tagName": f"Tag_{node['Tag'][k]}"}),
            ("IC7", {"personId": b if k == 0 else p}),
            ("IC8", {"personId": b if k == 0 else p}),
            ("IC9", {"personId": p, "maxDate": far}),
            ("IC10", {"personId": p, "month": 1 + k}),
            ("IC11", {"personId": p, "countryName": f"Country_{node['Country'][k % 4]}", "workFromYear": 2011}),
            ("IC12", {"personId": p, "tagClassName": f"TagClass_{node['TagClass'][0 if k < 3 else 1]}"}),
            ("IC13", {"person1Id": p, "person2Id": person if k == 1 else q}),
            ("IC14", {"person1Id": p, "person2Id": person if k == 1 else q}),
            ("IS1", {"personId": person if k == 0 else p}),
            ("IS2", {"personId": b if k == 0 else p}),
            ("IS3", {"personId": person if k == 0 else p}),
            ("IS4", {"messageId": m}),
            ("IS5", {"messageId": m}),
            ("IS6", {"messageId": m}),
            ("IS7", {"messageId": post if k == 0 else m}),
        ]  # fmt: skip
    return [{"q": q, "p": p} for q, p in updates], [{"q": q, "p": p} for q, p in reads]
