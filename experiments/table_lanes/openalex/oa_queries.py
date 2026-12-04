"""The logical queries over the OpenAlex tables that docs/next-design.md names (3.1 Table OLTP: four, 3.2 Table OLAP: three).

The SQL is written once, with `?` placeholders; an engine turns the placeholder into its own (`oa_engines`). Where an engine's language
needs another form (ArcadeDB has no ad hoc JOIN, design 6.2) the form is listed next to the SQL and the cell names it. Parameters are
drawn by script from the loaded tables under a published seed.

The wording of the design page leaves some choices open; each query below states the choice it makes and the question it raises
(`PROVISIONAL`), to be settled on the design page and not guessed here.
"""
import hashlib

import oa_spec as spec

SEED = 20261203   # the seed the table lanes already use (PREREG-pass-1.md)

WORK_COLS = [c for c, _ in spec.TABLES["works"].columns]
TOPIC_COLS = [c for c, _ in spec.TABLES["work_topics"].columns]


def _rank(s):
    return int.from_bytes(hashlib.sha256(f"{SEED}|{s}".encode()).digest()[:8], "big")


class Params:
    """The parameters of every query, drawn from the rows of the loaded subset (a dict of table -> list of rows)."""

    def __init__(self, rows):
        works = rows["works"]
        wc = {c: i for i, c in enumerate(WORK_COLS)}
        ids = sorted((w[0] for w in works), key=_rank)
        self.ids = ids
        # OLAP 1: the (year, type) pair with the most works (ties: the smallest pair), so the scan always has an answer when any work has both
        cnt = {}
        for w in works:
            if w[wc["publication_year"]] is not None and w[wc["type"]] is not None:
                k = (w[wc["publication_year"]], w[wc["type"]])
                cnt[k] = cnt.get(k, 0) + 1
        self.year_type = min(cnt, key=lambda k: (-cnt[k], k)) if cnt else (0, "")
        years = sorted(w[wc["publication_year"]] for w in works if w[wc["publication_year"]] is not None)
        self.year_from = years[len(years) // 2] if years else 0       # OLAP 3: the median publication year
        au = rows["work_authorships"]
        ac = {c: i for i, (c, _) in enumerate(spec.TABLES["work_authorships"].columns)}
        with_au = {a[0] for a in au if a[ac["is_corresponding"]] is not None}
        tp = rows["work_topics"]
        with_tp = {t[0] for t in tp}
        pool = [i for i in ids if i in with_au]
        self.update_target = None
        if pool:
            wid = pool[0]
            a = min((a for a in au if a[0] == wid and a[ac["is_corresponding"]] is not None), key=lambda a: a[1])
            self.update_target = (wid, a[1], not bool(a[ac["is_corresponding"]]))
        # OLTP 3: a new work_topics row for a work that has topics: the next free position, a copy of another work's topic attributes
        self.insert_row = None
        cand = [i for i in ids if i in with_tp and i != (self.update_target or (None,))[0]]
        if cand and tp:
            wid = cand[0]
            n = sum(1 for t in tp if t[0] == wid)
            src = min((t for t in tp if t[0] != wid), key=lambda t: (_rank(t[0]), t[1]), default=tp[0])
            self.insert_row = [wid, n] + list(src[2:-1]) + [None]
        # OLTP 4: a work that is neither of the above
        used = {(self.update_target or (None,))[0], (self.insert_row or (None,))[0]}
        rest = [i for i in ids if i not in used]
        self.delete_id = rest[0] if rest else None
        self.point_id = ids[0] if ids else None


# ---------------------------------------------------------------- the queries

OLTP_POINT = f"SELECT {', '.join(WORK_COLS)} FROM works WHERE id = ?"
OLTP_UPDATE = "UPDATE work_authorships SET is_corresponding = ? WHERE work_id = ? AND pos = ?"
OLTP_UPDATE_READ = "SELECT work_id, pos, author_id, is_corresponding FROM work_authorships WHERE work_id = ? AND pos = ?"
OLTP_INSERT_READ = f"SELECT {', '.join(TOPIC_COLS)} FROM work_topics WHERE work_id = ? AND pos = ?"

OLAP_SCAN = "SELECT count(*) AS n, sum(cited_by_count) AS cited FROM works WHERE publication_year = ? AND type = ?"
OLAP_TOPIC = ("SELECT primary_topic_id, count(*) AS n, sum(cited_by_count) AS cited FROM works WHERE primary_topic_id IS NOT NULL "
              "GROUP BY primary_topic_id ORDER BY n DESC, primary_topic_id LIMIT 20")
OLAP_JOIN = ("SELECT ai.country_code AS country_code, count(*) AS n, sum(w.cited_by_count) AS cited "
             "FROM works w JOIN work_authorships a ON a.work_id = w.id "
             "JOIN work_authorship_institutions ai ON ai.work_id = a.work_id AND ai.authorship_pos = a.pos "
             "WHERE w.publication_year >= ? AND ai.country_code IS NOT NULL "
             "GROUP BY ai.country_code ORDER BY n DESC, ai.country_code LIMIT 20")

# ArcadeDB forms of the join aggregate (design 6.2): record links followed forward, and openCypher over the edges.
OLAP_JOIN_LINKS = ("SELECT country_code, count(*) AS n, sum(authorship.work.cited_by_count) AS cited FROM work_authorship_institutions "
                   "WHERE authorship.work.publication_year >= ? AND country_code IS NOT NULL "
                   "GROUP BY country_code ORDER BY n DESC, country_code LIMIT 20")
OLAP_JOIN_CYPHER = ("MATCH (w:works)-[:has_authorship]->(a:work_authorships)-[:affiliated_with]->(ai:work_authorship_institutions) "
                    "WHERE w.publication_year >= {y} AND ai.country_code IS NOT NULL "
                    "RETURN ai.country_code AS country_code, count(*) AS n, sum(w.cited_by_count) AS cited "
                    "ORDER BY n DESC, country_code LIMIT 20")

PROVISIONAL = {
    "oltp_point": "Q1: the answer is the `works` row only (not its child rows); the design says 'point lookup by id' and does not say which tables.",
    "oltp_update": "Q2: which column of the authorship row is updated is not named; this sets `is_corresponding` (a boolean that exists on every row).",
    "oltp_insert": "Q3: the new `work_topics` row is a copy of another work's topic row on an existing work, at the next free position; the source of the "
                   "new row (taken from outside the subset as in D02, or copied) is not named.",
    "oltp_delete": "Q4: 'an entity' is read as one work, deleted from every table that holds rows of it (31 tables, children first) in one transaction; "
                   "the derived dimension tables keep their rows.",
    "olap_scan": "A1: 'a filtered scan' returns an aggregate (count and sum of cited_by_count) of one (year, type) pair, not the rows; "
                 "the filter values, the output and whether it is a range are not named.",
    "olap_topic": "A2: top 20 topics by number of works, ties by id; the page names the GROUP BY on primary_topic_id only (the limit, the "
                  "aggregate and the NULL group are not named; NULL is left out because engines order NULL differently).",
    "olap_join": "A3: 'works, authorships and institutions' is read as works, work_authorships and work_authorship_institutions (the published "
                 "institution copy on each authorship, three tables); the derived `institutions` table would make it four. Group by country, count and "
                 "sum of cited_by_count, works from the median publication year on, top 20; none of that is named.",
}


def same(a, b):
    """Answers are equal: integers exactly, an integer and a float of the same value equal, floats within 1e-9 relative, a boolean as 0 or 1."""
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    if a is None or b is None:
        return a is None and b is None
    a, b = int(a) if isinstance(a, bool) else a, int(b) if isinstance(b, bool) else b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) <= 1e-9 * max(1.0, abs(a), abs(b))
    return a == b


class Outcome:
    def __init__(self, status, answer=None, note=""):
        self.status, self.answer, self.note = status, answer, note   # ok | cannot express | error


def _run(eng, q, params, names=None):
    return [tuple(r) for r in eng.fetch(eng.sql(q), tuple(params), names)]


def q_point(eng, p):
    return Outcome("ok", _run(eng, OLTP_POINT, [p.point_id], WORK_COLS))


def q_scan(eng, p):
    return Outcome("ok", _run(eng, OLAP_SCAN, [p.year_type[0], p.year_type[1]], ["n", "cited"]))


def q_topic(eng, p):
    return Outcome("ok", _run(eng, OLAP_TOPIC, [], ["primary_topic_id", "n", "cited"]))


def q_join(eng, p):
    names = ["country_code", "n", "cited"]
    form = getattr(eng, "form", None)
    try:
        if form == "links":
            return Outcome("ok", _run(eng, OLAP_JOIN_LINKS, [p.year_from], names), "rewrite: record links followed forward")
        if form == "edges":
            return Outcome("ok", [tuple(r) for r in eng.cypher(OLAP_JOIN_CYPHER.format(y=int(p.year_from)), names)], "rewrite: openCypher over edges")
        return Outcome("ok", _run(eng, OLAP_JOIN, [p.year_from], names))
    except Exception as e:   # noqa: BLE001
        if eng.is_syntax_error(e):
            return Outcome("cannot express", None, "no ad hoc JOIN in the language: " + str(e).strip().splitlines()[0][:110])
        raise


def q_update(eng, p):
    if p.update_target is None:
        return Outcome("ok", [])
    wid, pos, new = p.update_target
    eng.begin()
    try:
        eng.exec(eng.sql(OLTP_UPDATE), (new, wid, pos))
        eng.commit()
    except Exception:
        eng.rollback()
        raise
    return Outcome("ok", _run(eng, OLTP_UPDATE_READ, [wid, pos], ["work_id", "pos", "author_id", "is_corresponding"]))


def q_insert(eng, p):
    if p.insert_row is None:
        return Outcome("ok", [])
    eng.begin()
    try:
        eng.exec(eng.sql(eng.insert_sql("work_topics")), tuple(p.insert_row))
        eng.commit()
    except Exception:
        eng.rollback()
        raise
    return Outcome("ok", _run(eng, OLTP_INSERT_READ, [p.insert_row[0], p.insert_row[1]], TOPIC_COLS))


def q_delete(eng, p):
    if p.delete_id is None:
        return Outcome("ok", [])
    wid = p.delete_id
    tables = [t.name for t in reversed(spec.ordered_tables())]
    eng.begin()
    try:
        for t in tables:
            eng.exec(eng.sql(f"DELETE FROM {t} WHERE {'id' if t == 'works' else 'work_id'} = ?"), (wid,))
        eng.commit()
    except Exception:
        eng.rollback()
        raise
    left = sum(int(eng.fetch(eng.sql(f"SELECT count(*) AS n FROM {t} WHERE {'id' if t == 'works' else 'work_id'} = ?"), (wid,), ["n"])[0][0])
               for t in tables)
    return Outcome("ok", [(left, eng.count("works"))])


QUERIES = [
    ("oltp_point", "Table OLTP", "point lookup by id", q_point),
    ("oltp_update", "Table OLTP", "update one authorship row", q_update),
    ("oltp_insert", "Table OLTP", "insert into work_topics", q_insert),
    ("oltp_delete", "Table OLTP", "delete a work from all tables, one transaction", q_delete),
    ("olap_scan", "Table OLAP", "filtered scan on publication_year and type", q_scan),
    ("olap_topic", "Table OLAP", "aggregate by primary topic", q_topic),
    ("olap_join", "Table OLAP", "join of works, authorships and institutions with an aggregate", q_join),
]
