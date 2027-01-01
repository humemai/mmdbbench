"""LSQB Q1 to Q9 in the graph OLAP lane (design 3.5, humemai/mmdbbench#993): the data, the expected counts and the query of every graph database.

LSQB (https://github.com/ldbc/lsqb, Apache-2.0, pinned at commit 3e455f6255cb) has a data set of its own, with its own node labels and relationship types, so it does not
fit the five tables of the lane and is a data root of its own, loaded into a store of its own: nothing of G01 to G14 changes. The suite is off unless a data root says it is
LSQB (`make-lsqb`, or `make-synth --suite lsqb` for the stand-in); every command then runs the nine cells `LSQB1` to `LSQB9` and no other cell.

Data root: `load/<file>.csv` for the node files (`id`) and edge files (`src,dst`) of LSQB's projected-foreign-keys layout, and `inputs.json` (generator `suite: lsqb`, the
scale factor, and in `tables` the count of every node label and relationship type, which every load must reproduce).

Expected counts: LSQB's own `expected-output/expected-output.csv` for its data sets; for the stand-in, the oracle below (Python on dictionaries, no engine).

Queries: the Cypher texts are `LSQB_QUERIES`, LSQB's published ones, unchanged. LadybugDB runs LSQB's own published LadybugDB model and texts, ArangoDB and
SurrealDB the texts of the 26.12 code (`l2_graph.py`), the SQLite reference LSQB's published SQL. A text that is not a statement of the pattern (it counts by sums and
products, or splits the pattern per label) is in `REWRITE_FORMS` and its row says `rewrite`.
"""

import csv
import itertools
import json
import os
import random
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
for p_ in (HERE, os.path.dirname(HERE), os.path.join(os.path.dirname(HERE), "table_lanes")):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import memory_peak  # noqa: E402
import bounded_class as bc  # noqa: E402

import graph_cells as gc  # noqa: E402
import graph_data as data  # noqa: E402
import graph_engine_arangodb as arango  # noqa: E402
import graph_engine_arcadedb as arcadedb  # noqa: E402
import graph_engine_bolt as bolt  # noqa: E402
import graph_engine_embedded as embedded  # noqa: E402
import graph_engine_humemdb as humemdb  # noqa: E402
import graph_engine_surrealdb as surreal  # noqa: E402
import time_limits  # noqa: E402

# LSQB's nine published Cypher texts
LSQB_QUERIES = {
    # q1: the eight-label chain, Country<-City<-Person<-Forum->Post<-Comment->Tag->TagClass.
    "lsqb_q1": (
        "MATCH (:Country)<-[:IS_PART_OF]-(:City)<-[:IS_LOCATED_IN]-(:Person)"
        "<-[:HAS_MEMBER]-(:Forum)-[:CONTAINER_OF]->(:Post)<-[:REPLY_OF]-(:Comment)"
        "-[:HAS_TAG]->(:Tag)-[:HAS_TYPE]->(:TagClass) RETURN count(*) AS n"
    ),
    # q2: friends where one commented a reply on the other's post.
    "lsqb_q2": (
        "MATCH (person1:Person)-[:KNOWS]-(person2:Person), "
        "(person1)<-[:HAS_CREATOR]-(comment:Comment)-[:REPLY_OF]->(post:Post)"
        "-[:HAS_CREATOR]->(person2) RETURN count(*) AS n"
    ),
    # q3: three people in one country, all pairwise KNOWS (country triangle).
    "lsqb_q3": (
        "MATCH (country:Country) "
        "MATCH (person1:Person)-[:IS_LOCATED_IN]->(city1:City)-[:IS_PART_OF]->(country) "
        "MATCH (person2:Person)-[:IS_LOCATED_IN]->(city2:City)-[:IS_PART_OF]->(country) "
        "MATCH (person3:Person)-[:IS_LOCATED_IN]->(city3:City)-[:IS_PART_OF]->(country) "
        "MATCH (person1)-[:KNOWS]-(person2)-[:KNOWS]-(person3)-[:KNOWS]-(person1) "
        "RETURN count(*) AS n"
    ),
    # q4: a tagged message with a creator, a liker and an inbound reply.
    "lsqb_q4": (
        "MATCH (:Tag)<-[:HAS_TAG]-(message:Message)-[:HAS_CREATOR]->(creator:Person), "
        "(message)<-[:LIKES]-(liker:Person), "
        "(message)<-[:REPLY_OF]-(comment:Comment) RETURN count(*) AS n"
    ),
    # q5: a message and a reply to it that carry two different tags.
    "lsqb_q5": (
        "MATCH (tag1:Tag)<-[:HAS_TAG]-(message:Message)<-[:REPLY_OF]-(comment:Comment)-[:HAS_TAG]->(tag2:Tag) WHERE tag1 <> tag2 RETURN count(*) AS n"
    ),
    # q6: a two-hop friend chain whose far end has a tag interest.
    "lsqb_q6": (
        "MATCH (person1:Person)-[:KNOWS]-(person2:Person)-[:KNOWS]-(person3:Person)-[:HAS_INTEREST]->(tag:Tag) WHERE person1 <> person3 RETURN count(*) AS n"
    ),
    # q7: q4's left join -- a tagged message with a creator, likers and replies OPTIONAL.
    "lsqb_q7": (
        "MATCH (:Tag)<-[:HAS_TAG]-(message:Message)-[:HAS_CREATOR]->(creator:Person) "
        "OPTIONAL MATCH (message)<-[:LIKES]-(liker:Person) "
        "OPTIONAL MATCH (message)<-[:REPLY_OF]-(comment:Comment) RETURN count(*) AS n"
    ),
    # q8: q5 with the reply NOT itself carrying tag1 (anti-join).
    "lsqb_q8": (
        "MATCH (tag1:Tag)<-[:HAS_TAG]-(message:Message)<-[:REPLY_OF]-(comment:Comment)"
        "-[:HAS_TAG]->(tag2:Tag) WHERE NOT (comment)-[:HAS_TAG]->(tag1) "
        "AND tag1 <> tag2 RETURN count(*) AS n"
    ),
    # q9: q6 with person1 NOT directly KNOWS person3 (anti-join).
    "lsqb_q9": (
        "MATCH (person1:Person)-[:KNOWS]-(person2:Person)-[:KNOWS]-(person3:Person)"
        "-[:HAS_INTEREST]->(tag:Tag) WHERE NOT (person1)-[:KNOWS]-(person3) "
        "AND person1 <> person3 RETURN count(*) AS n"
    ),
}

SUITE = "lsqb"
IDS = gc.LSQB
CYPHER = {f"LSQB{i}": LSQB_QUERIES[f"lsqb_q{i}"] for i in range(1, 10)}

# LSQB's `expected-output/expected-output.csv` at the pinned commit, Q1 to Q9
EXPECTED = {
    "example": [8, 3, 6, 8, 3, 8, 11, 2, 4],
    "1": [221636419, 1085627, 753570, 14836038, 13824510, 1668134320, 26190133, 6907213, 1596153418],
    "10": [3113376721, 11407928, 15028644, 191214151, 141703753, 23728082322, 312803927, 70770955, 22851049394],
}

# (nodes, edge rows) of the projected-foreign-keys files of each data set (docs/next-design.md 3.5; `example` is the folder in the LSQB repository)
SIZES = {"example": (28, 72), "1": (3955790, 22196676), "10": (35496603, 217044821)}

# ---------------------------------------------------------------- the schema (LSQB neo4j/load.sh: the graph form)

NODES = [
    "Company",
    "University",
    "Continent",
    "Country",
    "City",
    "Tag",
    "TagClass",
    "Forum",
    "Comment",
    "Post",
    "Person",
]
MESSAGES = ("Comment", "Post")  # both are also `Message`
EDGES = [  # (file, relationship type, from label, to label)
    ("Country_isPartOf_Continent", "IS_PART_OF", "Country", "Continent"),
    ("City_isPartOf_Country", "IS_PART_OF", "City", "Country"),
    ("TagClass_isSubclassOf_TagClass", "IS_SUBCLASS_OF", "TagClass", "TagClass"),
    ("University_isLocatedIn_City", "IS_LOCATED_IN", "University", "City"),
    ("Company_isLocatedIn_Country", "IS_LOCATED_IN", "Company", "Country"),
    ("Tag_hasType_TagClass", "HAS_TYPE", "Tag", "TagClass"),
    ("Comment_hasCreator_Person", "HAS_CREATOR", "Comment", "Person"),
    ("Comment_isLocatedIn_Country", "IS_LOCATED_IN", "Comment", "Country"),
    ("Comment_replyOf_Comment", "REPLY_OF", "Comment", "Comment"),
    ("Comment_replyOf_Post", "REPLY_OF", "Comment", "Post"),
    ("Forum_containerOf_Post", "CONTAINER_OF", "Forum", "Post"),
    ("Forum_hasMember_Person", "HAS_MEMBER", "Forum", "Person"),
    ("Forum_hasModerator_Person", "HAS_MODERATOR", "Forum", "Person"),
    ("Forum_hasTag_Tag", "HAS_TAG", "Forum", "Tag"),
    ("Person_hasInterest_Tag", "HAS_INTEREST", "Person", "Tag"),
    ("Person_isLocatedIn_City", "IS_LOCATED_IN", "Person", "City"),
    ("Person_knows_Person", "KNOWS", "Person", "Person"),
    ("Person_likes_Comment", "LIKES", "Person", "Comment"),
    ("Person_likes_Post", "LIKES", "Person", "Post"),
    ("Post_hasCreator_Person", "HAS_CREATOR", "Post", "Person"),
    ("Comment_hasTag_Tag", "HAS_TAG", "Comment", "Tag"),
    ("Post_hasTag_Tag", "HAS_TAG", "Post", "Tag"),
    ("Post_isLocatedIn_Country", "IS_LOCATED_IN", "Post", "Country"),
    ("Person_studyAt_University", "STUDY_AT", "Person", "University"),
    ("Person_workAt_Company", "WORK_AT", "Person", "Company"),
]
TYPES = list(dict.fromkeys(e[1] for e in EDGES))


def suite_of(root):
    """`lsqb` for an LSQB data root, else `lanes` (the five tables of the lane)."""
    try:
        with open(os.path.join(root, "inputs.json")) as fh:
            return json.load(fh)["generator"].get("suite", "lanes")
    except (OSError, TypeError, KeyError, ValueError):
        return "lanes"


def scale_name(root, profile):
    """The scale of a cell of `root`: LSQB's files say their own size (SF1 is small, SF10 large), a stand-in has the profile's name."""
    if suite_of(root) != SUITE:
        return gc.scale_name(profile)
    with open(os.path.join(root, "inputs.json")) as fh:
        sf = json.load(fh)["generator"].get("sf")
    return gc.scale_name({None: profile, "1": "small", "10": "large"}.get(sf, sf), SUITE)


# ---------------------------------------------------------------- data roots


def _write(root, nodes, edges, generator):
    """Write `load/*.csv` and `inputs.json` of an LSQB data root; `nodes` label -> ids, `edges` file -> (src, dst) pairs."""
    from table_core import make_manifest

    os.makedirs(os.path.join(root, data.LOAD), exist_ok=True)
    counts = dict.fromkeys(NODES + TYPES, 0)

    def put(name, header, rows):
        n = 0
        with open(os.path.join(root, data.LOAD, name + ".csv"), "w", newline="") as fh:
            w = csv.writer(fh, lineterminator="\n")
            w.writerow(header)
            for r in rows:
                w.writerow(r)
                n += 1
        return n

    for label in NODES:
        counts[label] = put(label, ["id"], ((i,) for i in nodes[label]))
    for name, rtype, _, _ in EDGES:
        counts[rtype] += put(name, ["src", "dst"], edges[name])
    man = make_manifest(root, [f"{data.LOAD}/{n}.csv" for n in NODES + [e[0] for e in EDGES]])
    man["generator"] = generator
    man["tables"] = {t: {"rows": n} for t, n in counts.items()}
    with open(os.path.join(root, "inputs.json"), "w") as fh:
        json.dump(man, fh, indent=1, sort_keys=True)
    return man


def build(lsqb_dir, root, sf):
    """The data root of an unpacked LSQB `social-network-sf<N>-projected-fk` folder (`|` separated, one header line). `sf` picks the expected counts."""

    nodes, edges = stream_data(lsqb_dir, "|")
    got = (sum(map(len, nodes.values())), sum(map(len, edges.values())))
    if got != SIZES[str(sf)]:
        raise SystemExit(
            f"{lsqb_dir} holds {got[0]} nodes and {got[1]} edge rows; LSQB SF {sf} has {SIZES[str(sf)][0]} and {SIZES[str(sf)][1]}: not written"
        )
    return _write(root, nodes, edges, {"kind": "lsqb", "suite": SUITE, "name": "graph_lsqb.build", "sf": str(sf)})


PROFILES = {  # persons of the stand-in; everything else follows from it
    "micro": 30,
    "smoke": 80,
    "small": 500,
    "dense": 1000,
}


def generate(root, profile="smoke", seed=data.GEN_SEED):
    """A stand-in of LSQB's schema from a seed, small and dense enough that all nine counts are above zero. Never a result."""
    rnd = random.Random(seed)
    n = PROFILES[profile]
    ids = itertools.count(1)
    take = lambda k: [next(ids) for _ in range(k)]  # noqa: E731
    nodes = {
        "Continent": take(2),
        "Country": take(4),
        "City": take(10),
        "Company": take(5),
        "University": take(5),
        "TagClass": take(5),
        "Tag": take(20),
        "Person": take(n),
        "Forum": take(n // 5),
    }
    nodes["Post"] = take(n * 2)  # posts and comments share one id space, as in LSQB
    nodes["Comment"] = take(n * 3)
    one = lambda a, b: [(x, rnd.choice(nodes[b])) for x in nodes[a]]  # noqa: E731
    some = lambda a, b, lo, hi: [  # noqa: E731
        (x, y) for x in nodes[a] for y in rnd.sample(nodes[b], rnd.randrange(lo, hi + 1))
    ]
    edges = {
        "Country_isPartOf_Continent": one("Country", "Continent"),
        "City_isPartOf_Country": one("City", "Country"),
        "TagClass_isSubclassOf_TagClass": [(c, nodes["TagClass"][0]) for c in nodes["TagClass"][1:]],
        "University_isLocatedIn_City": one("University", "City"),
        "Company_isLocatedIn_Country": one("Company", "Country"),
        "Tag_hasType_TagClass": one("Tag", "TagClass"),
        "Comment_hasCreator_Person": one("Comment", "Person"),
        "Comment_isLocatedIn_Country": one("Comment", "Country"),
        "Post_hasCreator_Person": one("Post", "Person"),
        "Post_isLocatedIn_Country": one("Post", "Country"),
        "Person_isLocatedIn_City": one("Person", "City"),
        "Forum_containerOf_Post": [(rnd.choice(nodes["Forum"]), p) for p in nodes["Post"]],
        "Forum_hasMember_Person": some("Forum", "Person", 1, 8),
        "Forum_hasModerator_Person": one("Forum", "Person"),
        "Forum_hasTag_Tag": some("Forum", "Tag", 0, 2),
        "Person_hasInterest_Tag": some("Person", "Tag", 0, 3),
        "Person_likes_Comment": some("Person", "Comment", 0, 4),
        "Person_likes_Post": some("Person", "Post", 0, 4),
        "Comment_hasTag_Tag": some("Comment", "Tag", 0, 2),
        "Post_hasTag_Tag": some("Post", "Tag", 0, 2),
        "Person_studyAt_University": some("Person", "University", 0, 1),
        "Person_workAt_Company": some("Person", "Company", 0, 1),
    }
    to_post, to_comment = [], []
    for i, c in enumerate(nodes["Comment"]):  # every comment replies to one post or one earlier comment
        if i and rnd.random() < 0.3:
            to_comment.append((c, nodes["Comment"][rnd.randrange(i)]))
        else:
            to_post.append((c, rnd.choice(nodes["Post"])))
    edges["Comment_replyOf_Post"], edges["Comment_replyOf_Comment"] = to_post, to_comment
    pairs = set()
    for a in nodes["Person"]:
        for b in rnd.sample(nodes["Person"], 6):
            if a != b:
                pairs.add((min(a, b), max(a, b)))
    edges["Person_knows_Person"] = sorted(pairs)  # one row per friendship, as in LSQB's files
    return _write(
        root,
        nodes,
        edges,
        {"kind": "standin", "suite": SUITE, "name": "graph_lsqb.generate", "seed": seed, "profile": profile},
    )


class Rows:
    """The rows of one CSV file, read again at each iteration and never held: `make` turns a line's fields into an item. `len` is the number of rows."""

    def __init__(self, path, make, delimiter=",", n=None):
        self.path, self.make, self.delimiter = path, make, delimiter
        if n is None:
            with open(path, "rb") as fh:
                n = sum(1 for _ in fh) - 1  # the header
        self.n = n

    def __len__(self):
        return self.n

    def __iter__(self):
        with open(self.path, newline="") as fh:
            rd = csv.reader(fh, delimiter=self.delimiter)
            next(rd)
            for r in rd:
                yield self.make(r)

    def map(self, f):
        make = self.make
        return Rows(self.path, lambda r: f(make(r)), self.delimiter, self.n)


def _id(r):
    return int(r[0])


def _pair(r):
    return int(r[0]), int(r[1])


def stream_data(root, delimiter=","):
    """({label: ids}, {file: (src, dst) pairs}) as `Rows`, from `load/` of a data root (or, with `|`, from LSQB's own folder when `root` holds the files)."""
    d = os.path.join(root, data.LOAD) if delimiter == "," else root
    path = lambda name: os.path.join(d, name + ".csv")  # noqa: E731
    return (
        {n: Rows(path(n), _id, delimiter) for n in NODES},
        {e[0]: Rows(path(e[0]), _pair, delimiter) for e in EDGES},
    )


def read_data(root):
    """The same as lists, for the oracle."""
    nodes, edges = stream_data(root)
    return {n: list(v) for n, v in nodes.items()}, {f: list(v) for f, v in edges.items()}


def oracle(nodes, edges):
    """The nine counts, from the files: dictionaries and sets, no engine."""

    def out(name):
        d = {}
        for a, b in edges[name]:
            d.setdefault(a, []).append(b)
        return d

    def both(*names):
        d = {}
        for n in names:
            for k, v in out(n).items():
                d.setdefault(k, []).extend(v)
        return d

    part = dict(edges["City_isPartOf_Country"])
    country = {p: part[c] for p, c in edges["Person_isLocatedIn_City"]}
    knows = {}
    for a, b in edges["Person_knows_Person"]:
        knows.setdefault(a, set()).add(b)
        knows.setdefault(b, set()).add(a)
    creator = dict(edges["Comment_hasCreator_Person"] + edges["Post_hasCreator_Person"])
    tags = {m: set(t) for m, t in both("Comment_hasTag_Tag", "Post_hasTag_Tag").items()}
    likes = {}
    for _, m in edges["Person_likes_Comment"] + edges["Person_likes_Post"]:
        likes[m] = likes.get(m, 0) + 1
    replies = {}
    for c, m in edges["Comment_replyOf_Post"] + edges["Comment_replyOf_Comment"]:
        replies.setdefault(m, []).append(c)
    interests = {p: len(t) for p, t in out("Person_hasInterest_Tag").items()}
    typed = {t: len(c) for t, c in out("Tag_hasType_TagClass").items()}
    members = {f: sum(p in country for p in ps) for f, ps in out("Forum_hasMember_Person").items()}
    forum_of = {p: f for f, p in edges["Forum_containerOf_Post"]}

    q1 = sum(
        members.get(forum_of.get(post), 0) * sum(typed.get(t, 0) for t in tags.get(c, ()))
        for c, post in edges["Comment_replyOf_Post"]
    )
    q2 = sum(creator[post] in knows.get(creator[c], ()) for c, post in edges["Comment_replyOf_Post"])
    near = {p: {f for f in fs if country.get(f) == country[p]} for p, fs in knows.items() if p in country}
    q3 = sum(len(near[a] & near[b]) for a in near for b in near[a])
    messages = nodes["Post"] + nodes["Comment"]
    q4 = sum(len(tags.get(m, ())) * likes.get(m, 0) * len(replies.get(m, ())) for m in messages)
    q7 = sum(len(tags.get(m, ())) * max(likes.get(m, 0), 1) * max(len(replies.get(m, ())), 1) for m in messages)
    q5 = q8 = 0
    for m in messages:
        for c in replies.get(m, ()):
            for t1 in tags.get(m, ()):
                n = sum(t2 != t1 for t2 in tags.get(c, ()))
                q5 += n
                q8 += 0 if t1 in tags.get(c, ()) else n
    q6 = q9 = 0
    for p2, fs in knows.items():
        for p1 in fs:
            for p3 in fs:
                if p1 != p3:
                    q6 += interests.get(p3, 0)
                    q9 += 0 if p3 in knows[p1] else interests.get(p3, 0)
    return [q1, q2, q3, q4, q5, q6, q7, q8, q9]


def draw_params(root):
    """(params, golden) of an LSQB data root: every cell has one empty binding, and its golden is LSQB's published count, or the oracle's for the stand-in."""
    with open(os.path.join(root, "inputs.json")) as fh:
        gen = json.load(fh)["generator"]
    counts = EXPECTED.get(gen.get("sf")) if gen["kind"] == "lsqb" else oracle(*read_data(root))
    if counts is None:
        raise SystemExit(f"no expected LSQB counts for sf {gen.get('sf')!r}; known: {sorted(EXPECTED)}")
    params = {q: [[]] for q in IDS}
    params["warm"] = dict.fromkeys(IDS, 0)
    return params, {q: [[(n,)]] for q, n in zip(IDS, counts)}


# ---------------------------------------------------------------- the engines


def _count(rows):
    """The one integer of a count query; an engine that returns no row for no match counted zero."""
    if not rows:
        return [(0,)]
    r = rows[0]
    return [(int(next(iter(r.values())) if isinstance(r, dict) else r[0] if isinstance(r, (list, tuple)) else r),)]


class Lsqb:
    """What every LSQB class shares. It comes first in the bases, so its methods replace the ones of the lane's class that read the five tables.

    The load's clock is the database's own calls (and, for a database whose importer reads files, that reading): the time `batches` spends making the rows is taken out.
    The classes with a `load` of their own do that themselves; for the others this `load` wraps the lane's."""

    def read_input(self, data_dir):
        return stream_data(data_dir)

    def load(self, data_dir, store):
        self.harness_s = 0.0
        info = super().load(data_dir, store)
        info["build_s"] -= self.harness_s
        return info


# -- SQLite reference: LSQB's published SQL (`ldbc/lsqb` sql/q*.sql, views.sql), on its schema

SQL_TABLES = {
    "Company": "CompanyId, isLocatedIn_CountryId",
    "University": "UniversityId, isLocatedIn_CityId",
    "Continent": "ContinentId",
    "Country": "CountryId, isPartOf_ContinentId",
    "City": "CityId, isPartOf_CountryId",
    "Tag": "TagId, hasType_TagClassId",
    "TagClass": "TagClassId, isSubclassOf_TagClassId",
    "Forum": "ForumId, hasModerator_PersonId",
    "Comment": "CommentId, hasCreator_PersonId, isLocatedIn_CountryId, replyOf_PostId, replyOf_CommentId",
    "Post": "PostId, hasCreator_PersonId, Forum_containerOfId, isLocatedIn_CountryId",
    "Person": "PersonId, isLocatedIn_CityId",
    "Comment_hasTag_Tag": "CommentId, TagId",
    "Post_hasTag_Tag": "PostId, TagId",
    "Forum_hasMember_Person": "ForumId, PersonId",
    "Forum_hasTag_Tag": "ForumId, TagId",
    "Person_hasInterest_Tag": "PersonId, TagId",
    "Person_likes_Comment": "PersonId, CommentId",
    "Person_likes_Post": "PersonId, PostId",
    "Person_studyAt_University": "PersonId, UniversityId",
    "Person_workAt_Company": "PersonId, CompanyId",
    "Person_knows_Person": "Person1Id, Person2Id",
}
SQL_VIEWS = [
    "CREATE VIEW Message AS SELECT CommentId AS MessageId FROM Comment UNION ALL SELECT PostId AS MessageId FROM Post",
    "CREATE VIEW Comment_replyOf_Message AS SELECT CommentId, replyOf_PostId AS ParentMessageId FROM Comment WHERE replyOf_PostId IS NOT NULL "
    "UNION ALL SELECT CommentId, replyOf_CommentId AS ParentMessageId FROM Comment WHERE replyOf_CommentId IS NOT NULL",
    "CREATE VIEW Message_hasCreator_Person AS SELECT CommentId AS MessageId, hasCreator_PersonId FROM Comment UNION ALL SELECT PostId AS MessageId, hasCreator_PersonId FROM Post",
    "CREATE VIEW Message_hasTag_Tag AS SELECT CommentId AS MessageId, TagId FROM Comment_hasTag_Tag UNION ALL SELECT PostId AS MessageId, TagId FROM Post_hasTag_Tag",
    "CREATE VIEW Person_likes_Message AS SELECT PersonId, CommentId AS MessageId FROM Person_likes_Comment UNION ALL SELECT PersonId, PostId AS MessageId FROM Person_likes_Post",
]
_Q56 = "FROM Person_knows_Person pkp1 JOIN Person_knows_Person pkp2 ON pkp1.Person2Id = pkp2.Person1Id AND pkp1.Person1Id != pkp2.Person2Id JOIN Person_hasInterest_Tag ON Person_hasInterest_Tag.PersonId = pkp2.Person2Id"
_MSG = "SELECT count(*) FROM Message_hasTag_Tag JOIN Message_hasCreator_Person ON Message_hasTag_Tag.MessageId = Message_hasCreator_Person.MessageId"
_Q47 = [
    "JOIN Comment_replyOf_Message ON Comment_replyOf_Message.ParentMessageId = Message_hasTag_Tag.MessageId",
    "JOIN Person_likes_Message ON Person_likes_Message.MessageId = Message_hasTag_Tag.MessageId",
]
_REPLY = "SELECT count(*) FROM Message_hasTag_Tag JOIN Comment_replyOf_Message ON Message_hasTag_Tag.MessageId = Comment_replyOf_Message.ParentMessageId "
SQL = {
    "LSQB1": "SELECT count(*) FROM Country JOIN City ON City.isPartOf_CountryId = Country.CountryId JOIN Person ON Person.isLocatedIn_CityId = City.CityId "
    "JOIN Forum_hasMember_Person ON Forum_hasMember_Person.PersonId = Person.PersonId JOIN Forum ON Forum.ForumId = Forum_hasMember_Person.ForumId "
    "JOIN Post ON Post.Forum_containerOfId = Forum.ForumId JOIN Comment ON Comment.replyOf_PostId = Post.PostId "
    "JOIN Comment_hasTag_Tag ON Comment_hasTag_Tag.CommentId = Comment.CommentId JOIN Tag ON Tag.TagId = Comment_hasTag_Tag.TagId "
    "JOIN TagClass ON Tag.hasType_TagClassId = TagClass.TagClassId",
    "LSQB2": "SELECT count(*) FROM Person_knows_Person JOIN Comment ON Person_knows_Person.Person1Id = Comment.hasCreator_PersonId "
    "JOIN Post ON Person_knows_Person.Person2Id = Post.hasCreator_PersonId AND Comment.replyOf_PostId = Post.PostId",
    "LSQB3": "SELECT count(*) FROM City AS CityA JOIN City AS CityB ON CityB.isPartOf_CountryId = CityA.isPartOf_CountryId "
    "JOIN City AS CityC ON CityC.isPartOf_CountryId = CityA.isPartOf_CountryId JOIN Person AS PersonA ON PersonA.isLocatedIn_CityId = CityA.CityId "
    "JOIN Person AS PersonB ON PersonB.isLocatedIn_CityId = CityB.CityId JOIN Person AS PersonC ON PersonC.isLocatedIn_CityId = CityC.CityId "
    "JOIN Person_knows_Person AS pkp1 ON pkp1.Person1Id = PersonA.PersonId AND pkp1.Person2Id = PersonB.PersonId "
    "JOIN Person_knows_Person AS pkp2 ON pkp2.Person1Id = PersonB.PersonId AND pkp2.Person2Id = PersonC.PersonId "
    "JOIN Person_knows_Person AS pkp3 ON pkp3.Person1Id = PersonC.PersonId AND pkp3.Person2Id = PersonA.PersonId",
    "LSQB4": f"{_MSG} {_Q47[0]} {_Q47[1]}",
    "LSQB5": _REPLY
    + "JOIN Comment_hasTag_Tag AS cht ON Comment_replyOf_Message.CommentId = cht.CommentId WHERE Message_hasTag_Tag.TagId != cht.TagId",
    "LSQB6": f"SELECT count(*) {_Q56}",
    "LSQB7": f"{_MSG} LEFT {_Q47[0]} LEFT {_Q47[1]}",
    "LSQB8": _REPLY + "JOIN Comment_hasTag_Tag AS cht1 ON Comment_replyOf_Message.CommentId = cht1.CommentId "
    "LEFT JOIN Comment_hasTag_Tag AS cht2 ON Message_hasTag_Tag.TagId = cht2.TagId AND Comment_replyOf_Message.CommentId = cht2.CommentId "
    "WHERE Message_hasTag_Tag.TagId != cht1.TagId AND cht2.TagId IS NULL",
    "LSQB9": f"SELECT count(*) {_Q56} LEFT JOIN Person_knows_Person pkp3 ON pkp3.Person1Id = pkp1.Person1Id AND pkp3.Person2Id = pkp2.Person2Id WHERE pkp3.Person1Id IS NULL",
}


SQL_COLUMNS = {  # edge file -> (node table, column) of the relational schema
    "Company_isLocatedIn_Country": ("Company", "isLocatedIn_CountryId"),
    "University_isLocatedIn_City": ("University", "isLocatedIn_CityId"),
    "Country_isPartOf_Continent": ("Country", "isPartOf_ContinentId"),
    "City_isPartOf_Country": ("City", "isPartOf_CountryId"),
    "Tag_hasType_TagClass": ("Tag", "hasType_TagClassId"),
    "TagClass_isSubclassOf_TagClass": ("TagClass", "isSubclassOf_TagClassId"),
    "Forum_hasModerator_Person": ("Forum", "hasModerator_PersonId"),
    "Comment_hasCreator_Person": ("Comment", "hasCreator_PersonId"),
    "Comment_isLocatedIn_Country": ("Comment", "isLocatedIn_CountryId"),
    "Comment_replyOf_Post": ("Comment", "replyOf_PostId"),
    "Comment_replyOf_Comment": ("Comment", "replyOf_CommentId"),
    "Post_hasCreator_Person": ("Post", "hasCreator_PersonId"),
    "Forum_containerOf_Post": ("Post", "Forum_containerOfId"),
    "Post_isLocatedIn_Country": ("Post", "isLocatedIn_CountryId"),
    "Person_isLocatedIn_City": ("Person", "isLocatedIn_CityId"),
}


def sql_insert(table):
    """The INSERT of a node table of the relational schema from the staged ids (`n`) and the staged many-to-one edges, one join per column."""
    select, joins = ["n.id"], []
    for k, col in enumerate(SQL_TABLES[table].split(", ")[1:]):
        name = next(f for f, at in SQL_COLUMNS.items() if at == (table, col))
        key, value = ("dst", "src") if name == "Forum_containerOf_Post" else ("src", "dst")  # a post has one forum
        select.append(f"e{k}.{value}")
        joins.append(f"LEFT JOIN temp.e_{name} e{k} ON e{k}.{key} = n.id")
    return f"INSERT INTO {table} SELECT {', '.join(select)} FROM temp.n_{table} n {' '.join(joins)}"


class LsqbSQLite(Lsqb):
    FORMS = {q: ["sql"] for q in IDS}

    def load(self, data_dir, store):
        import sqlean as sqlite3  # the pinned SQLite, sqlite_pin.py

        os.makedirs(store, exist_ok=True)
        path = os.path.join(store, self.FILE)
        for suffix in ("", "-wal", "-shm"):
            if os.path.exists(path + suffix):
                os.remove(path + suffix)
        nodes, edges = self.read_input(data_dir)
        self.harness_s = 0.0
        cx = sqlite3.connect(path, isolation_level=None, timeout=time_limits.QUERY_LIMIT_S)
        cx.execute("PRAGMA journal_mode=WAL")
        cx.execute("PRAGMA synchronous=OFF")
        t0 = time.time()
        memory_peak.stage("data")
        cx.execute("BEGIN")

        def put(table, rows, width):
            for part in self.batches(rows, 5000):
                cx.executemany(f"INSERT INTO {table} VALUES ({', '.join('?' * width)})", part)

        for t, cols in SQL_TABLES.items():
            cx.execute(f"CREATE TABLE {t} ({', '.join(c + ' BIGINT' for c in cols.split(', '))})")
        for name, (table, _) in SQL_COLUMNS.items():  # staged, then joined into the node's row by SQLite
            key = "dst" if name == "Forum_containerOf_Post" else "src"
            cx.execute(f"CREATE TEMP TABLE e_{name} (src BIGINT, dst BIGINT, UNIQUE ({key}))")
            put(f"temp.e_{name}", edges[name], 2)
        for t in NODES:
            if len(SQL_TABLES[t].split(", ")) == 1:
                put(t, nodes[t].map(lambda i: (i,)), 1)
            else:
                cx.execute(f"CREATE TEMP TABLE n_{t} (id INTEGER PRIMARY KEY)")
                put(f"temp.n_{t}", nodes[t].map(lambda i: (i,)), 1)
                cx.execute(sql_insert(t))
        for t in SQL_TABLES:
            if t not in NODES:
                put(t, edges[t], 2)
        # both directions, as `sql/snb-load.sql` loads it
        cx.execute("INSERT INTO Person_knows_Person SELECT Person2Id, Person1Id FROM Person_knows_Person")
        cx.execute("COMMIT")
        memory_peak.stage("index")
        for t, cols in SQL_TABLES.items():  # every id column and foreign key, one index each
            for c in cols.split(", "):
                cx.execute(f"CREATE INDEX ix_{t}_{c} ON {t} ({c})")
        memory_peak.stage("finish")
        for v in SQL_VIEWS:
            cx.execute(v)
        cx.execute("ANALYZE")
        cx.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        build_s = time.time() - t0 - self.harness_s
        memory_peak.stage("check")
        one = lambda q: cx.execute(q).fetchone()[0]  # noqa: E731
        counts = {n: one(f"SELECT count(*) FROM {n}") for n in NODES}
        counts.update(dict.fromkeys(TYPES, 0))
        for name, rtype, _, _ in EDGES:  # an edge is a row of its own table, or a column of its node
            if name in SQL_COLUMNS:
                counts[rtype] += one("SELECT count({1}) FROM {0}".format(*SQL_COLUMNS[name]))
            else:
                rows_n = one(f"SELECT count(*) FROM {name}")
                counts[rtype] += rows_n // 2 if name == "Person_knows_Person" else rows_n
        cx.close()
        return {
            "build_s": build_s,
            "rows": counts,
            "store_apparent_bytes": os.path.getsize(path),
            "bulk_path": "`executemany` INSERT in batches of 5,000, one transaction; the many-to-one edges staged in temporary tables and joined into the node rows by SQLite",
            "indexes": ["one index on every id and foreign key column"],
        }

    def sql(self, qid, binding):
        return _count(self.fetch(SQL[qid]))


# -- ArcadeDB and Neo4j: LSQB's published Cypher, `Comment` and `Post` also `Message`


class LsqbArcade(Lsqb):
    FORMS = {q: ["cypher"] for q in IDS}
    SCHEMA = (
        [f"CREATE VERTEX TYPE {n}" for n in ["Message"] + [n for n in NODES if n not in MESSAGES]]
        + [f"CREATE VERTEX TYPE {n} EXTENDS Message" for n in MESSAGES]
        + [f"CREATE PROPERTY {n}.id LONG" for n in NODES]
        + [f"CREATE EDGE TYPE {t}" for t in TYPES]
        + [f"CREATE INDEX ON {n} (id) UNIQUE" for n in NODES]
    )
    INDEXES = ["UNIQUE on id of every vertex type"]
    # every vertex type, the abstract `Message` too: the planner uses a view only when it covers them all
    GAV_VERTEX_TYPES, GAV_EDGE_TYPES = set(NODES) | {"Message"}, set(TYPES)
    GAV_DDL = (
        f"CREATE GRAPH ANALYTICAL VIEW {arcadedb.GAV_NAME} VERTEX TYPES (Message, {', '.join(NODES)}) EDGE TYPES ({', '.join(TYPES)}) "
        "PROPERTIES (id) UPDATE MODE OFF"
    )

    def plan(self, data_dir):
        nodes, edges = self.tables = self.read_input(data_dir)
        key = lambda label, i: f"{label}:{i}"  # noqa: E731
        return {
            "schema": self.SCHEMA,
            "vertices": [(n, f"{n}:", nodes[n].map(lambda i: {"id": i})) for n in NODES],
            "edges": [
                (t, edges[f].map(lambda e, a=a, b=b: (key(a, e[0]), key(b, e[1]))), None) for f, t, a, b in EDGES
            ],
        }

    def batch_body(self, plan, store):
        """The server takes the upload while the client makes it, so the two times cannot be told apart: the file is written before the clock, then streamed."""
        path = os.path.join(store, "batch.jsonl")

        def drop(fh, end=0):  # keeps the harness's file out of the page cache, which the load's memory peak counts
            os.posix_fadvise(fh.fileno(), 0, end, os.POSIX_FADV_DONTNEED)

        with open(path, "w") as fh:
            for i, line in enumerate(itertools.chain(arcadedb.vertex_lines(plan), arcadedb.edge_lines(plan)), 1):
                fh.write(json.dumps(line) + "\n")
                if i % 200_000 == 0:  # a page is dropped only once it is on disk
                    fh.flush()
                    os.fdatasync(fh.fileno())
                    drop(fh)
            fh.flush()
            os.fdatasync(fh.fileno())
            drop(fh)

        def body():
            with open(path, "rb") as fh:
                for chunk in iter(lambda: b"".join(fh.readlines(1 << 20)), b""):
                    yield chunk
                    drop(fh, fh.tell())

        return body()

    def load(self, data_dir, store):
        try:
            info = super().load(data_dir, store)
        finally:  # after the clock, and also when the load fails
            if os.path.exists(os.path.join(store, "batch.jsonl")):
                os.remove(os.path.join(store, "batch.jsonl"))
        if self.FORM == "embedded":  # the one whole structure the harness holds, because the API needs it
            info["bulk_path"] += (
                "; `GraphBatch` takes the record ids of an edge's ends, so the load holds a map from every vertex id to its record id"
            )
        return info

    def verify_load(self):
        nodes, edges = self.tables
        want = {n: len(v) for n, v in nodes.items()}
        want.update(dict.fromkeys(TYPES, 0))
        for f, t, _, _ in EDGES:
            want[t] += len(edges[f])
        got = self.counts()
        if got != want:
            raise SystemExit(f"the load lost records: stored {got}, files {want}")
        return got

    def counts(self):
        return {t: int(self.run("sql", f"SELECT count(*) AS n FROM {t}")[0]["n"]) for t in NODES + TYPES}

    def cypher(self, qid, binding):
        return _count(self.run("opencypher", CYPHER[qid]))


class LsqbNeo4j(Lsqb):
    FORMS = {q: ["cypher"] for q in IDS}
    LABELS = tuple(NODES)

    def write_import_files(self, tables, out):
        nodes, edges = tables
        os.makedirs(out, exist_ok=True)
        files = {f"{n}.csv": (f"id:ID({n})", nodes[n].map(lambda i: (i,))) for n in NODES}
        files.update({f"{f}.csv": (f":START_ID({a}),:END_ID({b})", edges[f]) for f, _, a, b in EDGES})
        for name, (header, rows) in files.items():
            with open(os.path.join(out, name), "w", newline="", encoding="utf-8") as fh:
                fh.write(header + "\n")
                csv.writer(fh).writerows(rows)
            os.chmod(os.path.join(out, name), 0o644)
        os.chmod(out, 0o755)

    def import_args(self):
        d = bolt.IMPORT_DIR
        return (
            [a for a in bolt.NEO4J_IMPORT_ARGS if not a.startswith(("--nodes=", "--relationships="))]
            + [f"--nodes={'Message:' if n in MESSAGES else ''}{n}={d}/{n}.csv" for n in NODES]
            + [f"--relationships={t}={d}/{f}.csv" for f, t, _, _ in EDGES]
        )

    def check_counts(self, counts, tables):
        nodes, edges = tables
        want = {n: len(v) for n, v in nodes.items()}
        want.update(dict.fromkeys(TYPES, 0))
        for f, t, _, _ in EDGES:
            want[t] += len(edges[f])
        if counts != want:
            raise RuntimeError(f"{self.name} load: stored {counts}, the files hold {want}")

    def counts_in(self, s):
        one = lambda q: s.run(q).single()[0]  # noqa: E731
        out = {n: one(f"MATCH (x:{n}) RETURN count(x)") for n in NODES}
        out.update({t: one(f"MATCH ()-[r:{t}]->() RETURN count(r)") for t in TYPES})
        return out

    def cypher(self, qid, binding):
        return _count(self.run(CYPHER[qid], {}))


# -- LadybugDB: LSQB's published LadybugDB model (one `Message` node table, `ladybug/schema.cypher`) and texts (`ladybug/q*.cypher`, as the 26.12 code ran them)

LB_NODES = [n for n in NODES if n not in MESSAGES] + ["Message"]
LB_RELS = {  # relationship table -> (from, to, the files of the graph form it holds)
    "KNOWS": ("Person", "Person", ["Person_knows_Person"]),
    "City_isPartOf_Country": ("City", "Country", ["City_isPartOf_Country"]),
    "Country_isPartOf_Continent": ("Country", "Continent", ["Country_isPartOf_Continent"]),
    "TagClass_isSubclassOf_TagClass": ("TagClass", "TagClass", ["TagClass_isSubclassOf_TagClass"]),
    "University_isLocatedIn_City": ("University", "City", ["University_isLocatedIn_City"]),
    "Company_isLocatedIn_Country": ("Company", "Country", ["Company_isLocatedIn_Country"]),
    "Person_isLocatedIn_City": ("Person", "City", ["Person_isLocatedIn_City"]),
    "Message_isLocatedIn_Country": ("Message", "Country", ["Comment_isLocatedIn_Country", "Post_isLocatedIn_Country"]),
    "Tag_hasType_TagClass": ("Tag", "TagClass", ["Tag_hasType_TagClass"]),
    "Message_hasCreator_Person": ("Message", "Person", ["Comment_hasCreator_Person", "Post_hasCreator_Person"]),
    "Message_replyOf_Message": ("Message", "Message", ["Comment_replyOf_Comment", "Comment_replyOf_Post"]),
    "Comment_replyOf_Post": ("Message", "Message", ["Comment_replyOf_Post"]),
    "Forum_containerOf_Message": ("Forum", "Message", ["Forum_containerOf_Post"]),
    "Forum_hasMember_Person": ("Forum", "Person", ["Forum_hasMember_Person"]),
    "Forum_hasModerator_Person": ("Forum", "Person", ["Forum_hasModerator_Person"]),
    "Forum_hasTag_Tag": ("Forum", "Tag", ["Forum_hasTag_Tag"]),
    "Message_hasTag_Tag": ("Message", "Tag", ["Comment_hasTag_Tag", "Post_hasTag_Tag"]),
    "Person_hasInterest_Tag": ("Person", "Tag", ["Person_hasInterest_Tag"]),
    "Person_likes_Message": ("Person", "Message", ["Person_likes_Comment", "Person_likes_Post"]),
    "Person_studyAt_University": ("Person", "University", ["Person_studyAt_University"]),
    "Person_workAt_Company": ("Person", "Company", ["Person_workAt_Company"]),
}
_LB_TRI = "(person1:Person)-[:KNOWS]-(person2:Person)-[:KNOWS]-(person3:Person)-[:Person_hasInterest_Tag]->(tag:Tag)"
_LB_TAGS = "(tag1:Tag)<-[:Message_hasTag_Tag]-(message:Message)<-[:Message_replyOf_Message]-(comment:Message)-[:Message_hasTag_Tag]->(tag2:Tag)"
_LB_POST = "(:Tag)<-[:Message_hasTag_Tag]-(message:Message)-[:Message_hasCreator_Person]->(creator:Person)"
LB_CYPHER = {
    "LSQB1": "MATCH (:Country)<-[:City_isPartOf_Country]-(:City)<-[:Person_isLocatedIn_City]-(:Person)<-[:Forum_hasMember_Person]-(:Forum)-[:Forum_containerOf_Message]->(:Message)"
    "<-[:Message_replyOf_Message]-(:Message)-[:Message_hasTag_Tag]->(:Tag)-[:Tag_hasType_TagClass]->(:TagClass) RETURN count(*) AS n",
    "LSQB2": "MATCH (person1:Person)-[:KNOWS]-(person2:Person), (person1)<-[:Message_hasCreator_Person]-(comment:Message)-[:Comment_replyOf_Post]->(post:Message)"
    "-[:Message_hasCreator_Person]->(person2) RETURN count(*) AS n",
    "LSQB3": "MATCH (country:Country) "
    "MATCH (person1:Person)-[:Person_isLocatedIn_City]->(:City)-[:City_isPartOf_Country]->(country) "
    "MATCH (person2:Person)-[:Person_isLocatedIn_City]->(:City)-[:City_isPartOf_Country]->(country) "
    "MATCH (person3:Person)-[:Person_isLocatedIn_City]->(:City)-[:City_isPartOf_Country]->(country) "
    "MATCH (person1)-[:KNOWS]-(person2)-[:KNOWS]-(person3)-[:KNOWS]-(person1) RETURN count(*) AS n",
    "LSQB4": f"MATCH {_LB_POST}, (message)<-[:Person_likes_Message]-(liker:Person), (message)<-[:Message_replyOf_Message]-(comment:Message) RETURN count(*) AS n",
    "LSQB5": f"MATCH {_LB_TAGS} WHERE id(tag1) <> id(tag2) RETURN count(*) AS n",
    "LSQB6": f"MATCH {_LB_TRI} WHERE id(person1) <> id(person3) RETURN count(*) AS n",
    "LSQB7": f"MATCH {_LB_POST} OPTIONAL MATCH (message)<-[:Person_likes_Message]-(liker:Person) OPTIONAL MATCH (message)<-[:Message_replyOf_Message]-(comment:Message) RETURN count(*) AS n",
    "LSQB8": f"MATCH {_LB_TAGS} WHERE NOT (comment)-[:Message_hasTag_Tag]->(tag1) AND tag1.id <> tag2.id RETURN count(*) AS n",
    "LSQB9": f"MATCH {_LB_TRI} WHERE NOT (person1)-[:KNOWS]-(person3) AND id(person1) <> id(person3) RETURN count(*) AS n",
}


class LsqbLadybug(Lsqb):
    FORMS = {q: ["cypher"] for q in IDS}
    DDL = [f"CREATE NODE TABLE {n}(id INT64, PRIMARY KEY(id))" for n in LB_NODES] + [
        f"CREATE REL TABLE {r}(FROM {a} TO {b})" for r, (a, b, _) in LB_RELS.items()
    ]

    def load(self, data_dir, store):
        os.makedirs(store, exist_ok=True)
        path = os.path.join(store, self.FILE)
        for suffix in ("", ".wal", ".shadow"):
            if os.path.exists(path + suffix):
                os.remove(path + suffix)
        nodes, edges = self.read_input(data_dir)
        with tempfile.TemporaryDirectory(dir=store) as tmp:

            def put(name, rows):
                with open(os.path.join(tmp, name + ".csv"), "w", newline="") as fh:
                    csv.writer(fh, lineterminator="\n").writerows(rows)

            for n in LB_NODES:
                ids = itertools.chain.from_iterable(nodes[m] for m in MESSAGES) if n == "Message" else nodes[n]
                put(n, ((i,) for i in ids))
            for r, (_, _, files) in LB_RELS.items():
                put(r, (e for f in files for e in edges[f]))
            self._db(path)
            t0 = time.time()
            memory_peak.stage("data")
            for s in self.DDL:
                self.cx.execute(s)
            for t in LB_NODES + list(LB_RELS):
                self.cx.execute(f"COPY {t} FROM '{tmp}/{t}.csv' (header=false)")
            build_s = time.time() - t0
            memory_peak.stage("check")
        counts = self.counts()
        self.close()
        return {
            "build_s": build_s,
            "rows": counts,
            "store_apparent_bytes": os.path.getsize(path),
            "bulk_path": self.BULK_PATH,
            "indexes": ["the primary key of each node table"],
        }

    def counts(self):
        one = lambda q: int(self._rows(q)[0][0])  # noqa: E731
        out = {n: one(f"MATCH (x:{n}) RETURN count(x)") for n in LB_NODES}
        rel = {r: one(f"MATCH ()-[r:{r}]->() RETURN count(r)") for r in LB_RELS}
        messages = out.pop("Message")
        out["Comment"] = rel["Message_replyOf_Message"]  # every comment replies to exactly one message
        out["Post"] = messages - out["Comment"]
        out.update(dict.fromkeys(TYPES, 0))
        for r, (_, _, files) in LB_RELS.items():
            if r != "Comment_replyOf_Post":  # a second copy of those replies, as the published model has it
                out[next(t for f, t, _, _ in EDGES if f == files[0])] += rel[r]
        return out

    def cypher(self, qid, binding):
        return _count(self._rows(LB_CYPHER[qid]))


# -- HumemDB: LSQB's published Cypher, and where its schema cannot hold it, the same count over one relationship table per pair of labels

_PAIRS = {t: sum(e[1] == t for e in EDGES) for t in TYPES}


def humem_rel(rtype, a, b):
    """HumemDB takes one FROM and TO pair per relationship table, so a type with several pairs is a table per pair (the library's own advice)."""
    return rtype if _PAIRS[rtype] == 1 else f"{rtype}_{a}_{b}"


def humem_texts(qid):
    """The published pattern with the pairs spelled out; a query on `Message` is run once for `Post` and once for `Comment`, and the counts are added."""
    text = CYPHER[qid]
    part, loc = humem_rel("IS_PART_OF", "City", "Country"), humem_rel("IS_LOCATED_IN", "Person", "City")
    text = text.replace("[:IS_PART_OF]", f"[:{part}]").replace("[:IS_LOCATED_IN]", f"[:{loc}]")
    if qid in ("LSQB1", "LSQB2"):
        text = text.replace("[:REPLY_OF]", f"[:{humem_rel('REPLY_OF', 'Comment', 'Post')}]")
        text = text.replace("[:HAS_TAG]", f"[:{humem_rel('HAS_TAG', 'Comment', 'Tag')}]")
        parts = text.split("[:HAS_CREATOR]")
        if len(parts) == 3:  # the comment's creator first, then the post's
            text = f"{parts[0]}[:HAS_CREATOR_Comment_Person]{parts[1]}[:HAS_CREATOR_Post_Person]{parts[2]}"
        return [text]
    if "Message" not in text:
        return [text]
    out = []
    for m in MESSAGES:
        t = text.replace(":Message)", f":{m})")
        t = t.replace("(message)<-[:REPLY_OF]", f"(message)<-[:{humem_rel('REPLY_OF', 'Comment', m)}]")
        t = t.replace("(message:%s)<-[:REPLY_OF]" % m, "(message:%s)<-[:%s]" % (m, humem_rel("REPLY_OF", "Comment", m)))
        t = t.replace("(comment:Comment)-[:HAS_TAG]", "(comment:Comment)-[:HAS_TAG_Comment_Tag]")
        t = t.replace("(comment)-[:HAS_TAG]", "(comment)-[:HAS_TAG_Comment_Tag]")
        t = t.replace("[:HAS_TAG]", f"[:HAS_TAG_{m}_Tag]").replace("[:HAS_CREATOR]", f"[:HAS_CREATOR_{m}_Person]")
        t = t.replace("[:LIKES]", f"[:LIKES_Person_{m}]")
        out.append(t)
    return out


class LsqbHumemDB(Lsqb):
    FORMS = {q: ["cypher", "cypher_per_pair"] for q in IDS}
    SCHEMA = "".join(f"CREATE NODE TABLE {n}(id INT64, PRIMARY KEY (id));\n" for n in NODES) + "".join(
        f"CREATE REL TABLE {humem_rel(t, a, b)}(FROM {a} TO {b});\n" for _, t, a, b in EDGES
    )

    def load(self, data_dir, store):
        os.makedirs(store, exist_ok=True)
        path = os.path.join(store, self.FILE)
        for suffix in ("", "-wal", "-shm"):
            if os.path.exists(path + suffix):
                os.remove(path + suffix)
        nodes, edges = self.read_input(data_dir)
        self.harness_s = 0.0
        self._connect(path)
        cx = self.cx
        t0 = time.time()
        memory_peak.stage("data")
        self.script(self.SCHEMA)

        def put(stmt, rows):
            with cx.transaction():  # one per table
                for part in self.batches(rows, 5000):
                    cx.executemany(stmt, part)

        for n in NODES:
            put(f"INSERT INTO {n}(id) VALUES (?)", nodes[n].map(lambda i: (i,)))
        for f, t, a, b in EDGES:
            put(f"INSERT INTO {humem_rel(t, a, b)}(src, dst) VALUES (?, ?)", edges[f])
        memory_peak.stage("finish")
        cx.execute("ANALYZE")
        cx.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchall()
        build_s = time.time() - t0 - self.harness_s
        memory_peak.stage("check")
        counts = self.counts()
        cx.close()
        self.cx = None
        return {
            "build_s": build_s,
            "rows": counts,
            "store_apparent_bytes": os.path.getsize(path),
            "bulk_path": "`executemany` INSERT in batches of 5,000 into the tables of `CREATE NODE TABLE` and `CREATE REL TABLE`, one transaction per table, then `ANALYZE`",
            "indexes": self.index_plan(),
            "graph_form": "cypher",
        }

    def counts(self):
        one = lambda q: int(self._rows(q)[0][0])  # noqa: E731
        with self.check_reads():  # counts run in the loaded store: they build no DuckDB copy in it
            out = {n: one(f"MATCH (x:{n}) RETURN count(x)") for n in NODES}
            out.update(dict.fromkeys(TYPES, 0))
            for _, t, a, b in EDGES:
                out[t] += one(f"MATCH ()-[r:{humem_rel(t, a, b)}]->() RETURN count(r)")
        return out

    def cypher(self, qid, binding):
        return _count(self._rows(CYPHER[qid]))

    def cypher_per_pair(self, qid, binding):
        return [(sum(_count(self._rows(t))[0][0] for t in humem_texts(qid)),)]


# -- ArangoDB: the AQL of the 26.12 code; `Post` and `Comment` are one `message` collection with `mtype`, each relationship type one edge collection


def doc_coll(label):
    return "message" if label in MESSAGES else label.lower()


def rel_coll(rtype):
    return rtype.lower().replace("_", "")


def arango_coll(rtype):
    return "knows" if rtype == "KNOWS" else "e_" + rel_coll(rtype)


def _aql_in_country(v, i):
    return f"FILTER LENGTH(FOR c{i} IN 1..1 OUTBOUND {v} e_islocatedin FOR x IN 1..1 OUTBOUND c{i} e_ispartof FILTER x._key == co._key RETURN 1) > 0 "


_AQL_TAGS = "FOR m IN message FOR tag1 IN 1..1 OUTBOUND m e_hastag FOR cm IN 1..1 INBOUND m e_replyof FOR tag2 IN 1..1 OUTBOUND cm e_hastag FILTER tag1._key != tag2._key "
_AQL_TRI = "FOR p1 IN person FOR p2 IN 1..1 ANY p1 knows FOR p3 IN 1..1 ANY p2 knows FILTER p1._key != p3._key "
_AQL_POST = "FOR m IN message FOR t IN 1..1 OUTBOUND m e_hastag FOR creator IN 1..1 OUTBOUND m e_hascreator "
AQL = {
    "LSQB1": "RETURN {n: LENGTH(FOR ci IN city FOR co IN 1..1 OUTBOUND ci e_ispartof FOR p IN 1..1 INBOUND ci e_islocatedin FOR f IN 1..1 INBOUND p e_hasmember "
    "FOR po IN 1..1 OUTBOUND f e_containerof FOR cm IN 1..1 INBOUND po e_replyof FOR t IN 1..1 OUTBOUND cm e_hastag FOR tc IN 1..1 OUTBOUND t e_hastype RETURN 1)}",
    "LSQB2": "RETURN {n: LENGTH(FOR p1 IN person FOR p2 IN 1..1 ANY p1 knows FOR cm IN 1..1 INBOUND p1 e_hascreator FILTER cm.mtype == 'comment' "
    "FOR po IN 1..1 OUTBOUND cm e_replyof FILTER po.mtype == 'post' FOR pc IN 1..1 OUTBOUND po e_hascreator FILTER pc._key == p2._key RETURN 1)}",
    "LSQB3": "RETURN {n: LENGTH(FOR co IN country FOR p1 IN person "
    + _aql_in_country("p1", 1)
    + "FOR p2 IN 1..1 ANY p1 knows "
    + _aql_in_country("p2", 2)
    + "FOR p3 IN 1..1 ANY p2 knows "
    + _aql_in_country("p3", 3)
    + "FILTER LENGTH(FOR b IN 1..1 ANY p3 knows FILTER b._key == p1._key RETURN 1) > 0 RETURN 1)}",
    "LSQB4": f"RETURN {{n: LENGTH({_AQL_POST}FOR liker IN 1..1 INBOUND m e_likes FOR cm IN 1..1 INBOUND m e_replyof RETURN 1)}}",
    "LSQB5": f"RETURN {{n: LENGTH({_AQL_TAGS}RETURN 1)}}",
    "LSQB6": f"RETURN {{n: LENGTH({_AQL_TRI}FOR t IN 1..1 OUTBOUND p3 e_hasinterest RETURN 1)}}",
    "LSQB7": f"RETURN {{n: SUM({_AQL_POST}LET likers = LENGTH(FOR l IN 1..1 INBOUND m e_likes RETURN 1) "
    "LET replies = LENGTH(FOR r IN 1..1 INBOUND m e_replyof RETURN 1) RETURN MAX([likers, 1]) * MAX([replies, 1]))}",
    "LSQB8": f"RETURN {{n: LENGTH({_AQL_TAGS}FILTER LENGTH(FOR x IN 1..1 OUTBOUND cm e_hastag FILTER x._key == tag1._key RETURN 1) == 0 RETURN 1)}}",
    "LSQB9": f"RETURN {{n: LENGTH({_AQL_TRI}AND LENGTH(FOR b IN 1..1 ANY p1 knows FILTER b._key == p3._key RETURN 1) == 0 FOR t IN 1..1 OUTBOUND p3 e_hasinterest RETURN 1)}}",
}


class LsqbArango(Lsqb):
    FORMS = {q: ["aql"] for q in IDS} | {"LSQB7": ["aql_product"]}
    REWRITE_FORMS = ("aql_product",)
    WRITTEN = ("person", "message", "knows", "e_hastag")  # the collections whose `waitForSync` is read back
    CLASS_SETTINGS = {
        bc.BOUNDED: {"waitForSync": dict.fromkeys(WRITTEN, False)},
        bc.STRICT: {"waitForSync": dict.fromkeys(WRITTEN, True)},
    }

    def counts(self):
        return self.stored_counts(self.db)

    def index_plan(self):
        return ["the primary index on `_key`", "the edge index on `_from` and `_to` (automatic)"]

    def fill(self, db, tables):
        nodes, edges = tables
        for c in dict.fromkeys(doc_coll(n) for n in NODES):
            db.create_collection(c, sync=False)
        for t in TYPES:
            db.create_collection(arango_coll(t), edge=True, sync=False)

        def put(coll, rows):
            for part in self.batches(rows, arango.BATCH):
                r = db.collection(coll).import_bulk(part, halt_on_error=True, details=False, sync=False)
                if r.get("errors") or r.get("created") != len(part):
                    raise RuntimeError(f"the import into {coll} answered {r}")

        for n in NODES:
            extra = {"mtype": n.lower()} if n in MESSAGES else {}
            put(doc_coll(n), nodes[n].map(lambda i, extra=extra: {"_key": str(i), "id": i, **extra}))
        for f, t, a, b in EDGES:
            src, dst = doc_coll(a), doc_coll(b)
            put(
                arango_coll(t),
                edges[f].map(lambda e, src=src, dst=dst: {"_from": f"{src}/{e[0]}", "_to": f"{dst}/{e[1]}"}),
            )

    def stored_counts(self, db):
        out = {n: db.collection(doc_coll(n)).count() for n in NODES if n not in MESSAGES}
        for n in MESSAGES:
            out[n] = list(
                db.aql.execute(
                    "FOR m IN message FILTER m.mtype == @t COLLECT WITH COUNT INTO c RETURN c",
                    bind_vars={"t": n.lower()},
                )
            )[0]
        out.update({t: db.collection(arango_coll(t)).count() for t in TYPES})
        return out

    def aql(self, qid, binding):
        return _count(list(self.db.aql.execute(AQL[qid])))

    aql_product = aql


# -- SurrealDB: the SurrealQL of the 26.12 code (counts by sums and products over records, so every form is a rewrite); `Post` and `Comment` are `message` with `mtype`.
# Q6, Q7 and Q9 are spelled for SurrealDB 3 (no nested aggregate; a traversal from a list gives a list of lists, so it is flattened before it is counted).

_NIN = "array::concat(in->knows->person, in<-knows<-person)"
_NOUT = "array::concat(out->knows->person, out<-knows<-person)"
SURREAL = {
    "LSQB1": "SELECT math::sum(array::len(in->hastag->tag->hastype->tagclass) * array::len(out<-containerof<-forum->hasmember->person->islocatedin->city->ispartof->country)) AS n "
    "FROM replyof WHERE out.mtype = 'post' GROUP ALL",
    "LSQB2": "SELECT math::sum(array::len(array::intersect(in->hascreator->person, out->hascreator->person->knows->person)) + "
    "array::len(array::intersect(in->hascreator->person, out->hascreator->person<-knows<-person))) AS n FROM replyof WHERE out.mtype = 'post' GROUP ALL",
    "LSQB3": f"SELECT math::sum(2 * array::len(array::filter(array::intersect({_NIN}, {_NOUT}), "
    "|$c| $c->islocatedin->city->ispartof->country = in->islocatedin->city->ispartof->country))) AS n "
    "FROM knows WHERE in->islocatedin->city->ispartof->country = out->islocatedin->city->ispartof->country GROUP ALL",
    "LSQB4": "SELECT math::sum(array::len(->hastag->tag) * array::len(->hascreator->person) * array::len(<-likes<-person) * array::len(<-replyof<-message)) AS n FROM message GROUP ALL",
    "LSQB5": "SELECT math::sum(array::len(out->hastag->tag) * array::len(in->hastag->tag) - array::len(array::intersect(out->hastag->tag, in->hastag->tag))) AS n FROM replyof GROUP ALL",
    "LSQB6": "SELECT math::sum((array::len(->knows) + array::len(<-knows) - 1) * (array::len(->knows->person->hasinterest->tag) + array::len(<-knows<-person->hasinterest->tag))) AS n "
    "FROM person GROUP ALL",
    "LSQB7": "SELECT math::sum(m) AS n FROM (SELECT array::len(->hastag->tag) * array::max([array::len(<-likes<-person), 1]) * array::max([array::len(<-replyof<-message), 1]) AS m "
    "FROM message WHERE array::len(->hascreator->person) > 0) GROUP ALL",
    "LSQB8": "SELECT math::sum(array::len(array::complement(out->hastag->tag, in->hastag->tag)) * array::len(in->hastag->tag)) AS n FROM replyof GROUP ALL",
    "LSQB9": f"SELECT math::sum(array::len(array::flatten((array::complement({_NOUT}, array::append({_NIN}, in)))->hasinterest->tag)) + "
    f"array::len(array::flatten((array::complement({_NIN}, array::append({_NOUT}, out)))->hasinterest->tag))) AS n FROM knows GROUP ALL",
}


class LsqbSurreal(Lsqb):
    FORMS = {q: ["sql"] for q in IDS}
    REWRITE_FORMS = ("sql",)

    def index_plan(self):
        return ["the record id is the key", "the graph pointers of the RELATION tables (automatic)"]

    def _load_data(self, data_dir):
        t0 = time.time()
        nodes, edges = self.read_input(data_dir)
        self.harness_s += time.time() - t0  # this class's clock is already running
        for c in dict.fromkeys(doc_coll(n) for n in NODES):
            self._retry(f"DEFINE TABLE {c} SCHEMALESS")
        for t in TYPES:
            a = "|".join(dict.fromkeys(doc_coll(e[2]) for e in EDGES if e[1] == t))
            b = "|".join(dict.fromkeys(doc_coll(e[3]) for e in EDGES if e[1] == t))
            self._retry(f"DEFINE TABLE {rel_coll(t)} TYPE RELATION IN {a} OUT {b} SCHEMALESS")

        def put(stmt, rows):
            for part in self.batches(rows, surreal.BATCH):
                self._retry(stmt, {"rows": part})

        for n in NODES:
            coll, extra = doc_coll(n), {"mtype": n.lower()} if n in MESSAGES else {}
            put(
                f"INSERT INTO {coll} $rows RETURN NONE",
                nodes[n].map(lambda i, coll=coll, extra=extra: {"id": surreal._rid(coll, i), **extra}),
            )
        for f, t, a, b in EDGES:
            src, dst = doc_coll(a), doc_coll(b)
            put(
                f"INSERT RELATION INTO {rel_coll(t)} $rows RETURN NONE",
                edges[f].map(
                    lambda e, src=src, dst=dst: {"in": surreal._rid(src, e[0]), "out": surreal._rid(dst, e[1])}
                ),
            )
        t0 = time.time()
        counts = memory_peak.aside("check", self.counts)
        self.harness_s += time.time() - t0  # the check of the counts is not part of the load
        return counts

    def counts(self):
        import surreal_common

        def one(text):
            with surreal_common.verify_timeout(self.cx):
                r = self._last(text)
            return int(r[0]["n"]) if r else 0

        out = {n: one(f"SELECT count() AS n FROM {doc_coll(n)} GROUP ALL") for n in NODES if n not in MESSAGES}
        for n in MESSAGES:
            out[n] = one(f"SELECT count() AS n FROM message WHERE mtype = '{n.lower()}' GROUP ALL")
        out.update({t: one(f"SELECT count() AS n FROM {rel_coll(t)} GROUP ALL") for t in TYPES})
        return out

    def sql(self, qid, binding, text=None):
        return _count(self._last(SURREAL[qid]))


# ---------------------------------------------------------------- the classes: an LSQB class is the lane's class of the same name with the methods above in front

_MIXINS = [
    (LsqbArcade, arcadedb.CLASSES),
    (LsqbNeo4j, bolt.CLASSES),
    (LsqbLadybug, embedded.CLASSES),
    (LsqbHumemDB, humemdb.CLASSES),
    (LsqbArango, arango.CLASSES),
    (LsqbSurreal, surreal.CLASSES),
]
ENGINES = {
    c.name: type(f"Lsqb_{c.name}", humemdb.suite_bases(mixin, c), {}) for mixin, classes in _MIXINS for c in classes
}


def query_texts():
    """Every query text of the suite, per language, as markdown (`print-queries --data-root <an LSQB data root>`)."""
    out = [
        "# Query texts of the LSQB cells",
        "",
        "`graph_lanes/graph_lsqb.py`; a database's row names its form.",
        "",
    ]
    for q in IDS:
        out += [f"## {q} (LSQB Q{q[4:]})", ""]
        for title, lang, text in (
            ("ArcadeDB, Neo4j, HumemDB (published Cypher)", "cypher", CYPHER[q]),
            ("HumemDB, one relationship table per pair (counts added)", "cypher", "\n".join(humem_texts(q))),
            ("LadybugDB", "cypher", LB_CYPHER[q]),
            ("ArangoDB", "aql", AQL[q]),
            ("SurrealDB", "sql", SURREAL[q]),
            ("SQLite reference", "sql", SQL[q]),
        ):
            out += [f"{title}:", "", f"```{lang}", text, "```", ""]
    return "\n".join(out)


def add_reference(sqlite_class):
    """The SQLite reference class is defined in `graph_engines`, not in a module of its own: it is passed in."""
    ENGINES[sqlite_class.name] = type("Lsqb_sqlite", (LsqbSQLite, sqlite_class), {})
