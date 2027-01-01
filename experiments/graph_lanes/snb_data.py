"""LDBC SNB Interactive v1: the data root, the operations and the published answers (design 3.5, humemai/mmdbbench#993).

Data root: `load/<name>.csv`, one file per node label and per (relationship type, from, to) of the whole schema, and `ops.jsonl`, the operations of the study in the
order of the published validation run, one `{"q": "IC1", "p": {...}, "r": [...]}` per line. Updates (`INS1` to `INS8`) are applied in that order and a read's published
answer is the answer at its place in that order, so a read is checked by replaying the operations before it. `inputs.json` holds the SHA-256 of every file and the counts.

Every file is read and written row by row. These are workloads derived from LDBC SNB, not an LDBC Benchmark, and no figure from them is an LDBC Benchmark Result.
"""

import csv
import itertools
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for p_ in (HERE, os.path.dirname(HERE), os.path.join(os.path.dirname(HERE), "table_lanes")):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import graph_data as data  # noqa: E402

SUITE = "snb"
IC = [f"IC{i}" for i in range(1, 15)]
IS = [f"IS{i}" for i in range(1, 8)]
INS = [f"INS{i}" for i in range(1, 9)]
READS = IC + IS
IDS = READS + INS
BI_WRITING = ("BI15",)  # SNB BI texts that keep working state: each concurrent client needs its own names

# ---------------------------------------------------------------- the schema (the node labels and relationship types of the official Cypher loader)

PERSON = "id firstName lastName gender birthday:int creationDate:int locationIP browserUsed speaks:list email:list"
NODES = {  # label -> columns; `:int` and `:list` (`;` separated in the file) are not strings
    **{n: "id:int name" for n in ("City", "Country", "Continent", "University", "Company", "TagClass", "Tag")},
    "Person": "id:int " + PERSON[3:],
    "Forum": "id:int title creationDate:int",
    "Post": "id:int imageFile creationDate:int locationIP browserUsed language content length:int",
    "Comment": "id:int creationDate:int locationIP browserUsed content length:int",
}
SUPER = {  # label -> the label it also is
    "City": "Place",
    "Country": "Place",
    "Continent": "Place",
    "University": "Organisation",
    "Company": "Organisation",
    "Post": "Message",
    "Comment": "Message",
}
EDGES = [  # (file, type, from, to, property or None); `knows` is one row per friendship, as LDBC's files
    ("City_isPartOf_Country", "IS_PART_OF", "City", "Country", None),
    ("Country_isPartOf_Continent", "IS_PART_OF", "Country", "Continent", None),
    ("TagClass_isSubclassOf_TagClass", "IS_SUBCLASS_OF", "TagClass", "TagClass", None),
    ("Tag_hasType_TagClass", "HAS_TYPE", "Tag", "TagClass", None),
    ("University_isLocatedIn_City", "IS_LOCATED_IN", "University", "City", None),
    ("Company_isLocatedIn_Country", "IS_LOCATED_IN", "Company", "Country", None),
    ("Person_isLocatedIn_City", "IS_LOCATED_IN", "Person", "City", None),
    ("Post_isLocatedIn_Country", "IS_LOCATED_IN", "Post", "Country", None),
    ("Comment_isLocatedIn_Country", "IS_LOCATED_IN", "Comment", "Country", None),
    ("Post_hasCreator_Person", "HAS_CREATOR", "Post", "Person", None),
    ("Comment_hasCreator_Person", "HAS_CREATOR", "Comment", "Person", None),
    ("Comment_replyOf_Post", "REPLY_OF", "Comment", "Post", None),
    ("Comment_replyOf_Comment", "REPLY_OF", "Comment", "Comment", None),
    ("Forum_containerOf_Post", "CONTAINER_OF", "Forum", "Post", None),
    ("Forum_hasModerator_Person", "HAS_MODERATOR", "Forum", "Person", None),
    ("Forum_hasMember_Person", "HAS_MEMBER", "Forum", "Person", "joinDate"),
    ("Forum_hasTag_Tag", "HAS_TAG", "Forum", "Tag", None),
    ("Post_hasTag_Tag", "HAS_TAG", "Post", "Tag", None),
    ("Comment_hasTag_Tag", "HAS_TAG", "Comment", "Tag", None),
    ("Person_hasInterest_Tag", "HAS_INTEREST", "Person", "Tag", None),
    ("Person_knows_Person", "KNOWS", "Person", "Person", "creationDate"),
    ("Person_likes_Post", "LIKES", "Person", "Post", "creationDate"),
    ("Person_likes_Comment", "LIKES", "Person", "Comment", "creationDate"),
    ("Person_studyAt_University", "STUDY_AT", "Person", "University", "classYear"),
    ("Person_workAt_Company", "WORK_AT", "Person", "Company", "workFrom"),
]
TYPES = list(dict.fromkeys(e[1] for e in EDGES))
FILES = list(NODES) + [e[0] for e in EDGES]


def columns(label):
    """[(name, kind)] of a node file; kind `int`, `list`, or `str` (an empty string is no value)."""
    return [(c.partition(":")[0], c.partition(":")[2] or "str") for c in NODES[label].split()]


def _value(kind, text):
    if kind == "int":
        return int(text)
    if kind == "list":
        return text.split(";") if text else []
    return text or None


def rows(root, name):
    """The typed rows of one file of a data root, one at a time: a node as a list in the order of `columns`, an edge as [from, to] or [from, to, property]."""
    with open(os.path.join(root, data.LOAD, name + ".csv"), newline="", encoding="utf-8") as fh:
        rd = csv.reader(fh)
        next(rd)
        if name in NODES:
            kinds = [k for _, k in columns(name)]
            for r in rd:
                yield [_value(k, v) for k, v in zip(kinds, r)]
        else:
            for r in rd:
                yield [int(v) for v in r]


def batched(it, n=5000):
    it = iter(it)
    while chunk := list(itertools.islice(it, n)):
        yield chunk


# ---------------------------------------------------------------- the operations of the published validation file

_READ_KEYS = {
    "personIdSQ1": "IS1",
    "personIdSQ2": "IS2",
    "personIdSQ3": "IS3",
    "messageIdContent": "IS4",
    "messageIdCreator": "IS5",
    "messageForumId": "IS6",
    "messageRepliesId": "IS7",
    **{f"personIdQ{i}": f"IC{i}" for i in range(1, 13)},
    "person1IdQ13StartNode": "IC13",
    "person1IdQ14StartNode": "IC14",
}
_PARAM_NAMES = {
    "person1IdQ13StartNode": "person1Id",
    "person2IdQ13EndNode": "person2Id",
    "person1IdQ14StartNode": "person1Id",
    "person2IdQ14EndNode": "person2Id",
    "messageIdContent": "messageId",
    "messageIdCreator": "messageId",
    "messageForumId": "messageId",
    "messageRepliesId": "messageId",
    "locationIp": "locationIP",
}
COLUMNS = {  # the fields of a published result, in the order of the query's columns
    "IC1": "friendId friendLastName distanceFromPerson friendBirthday friendCreationDate friendGender friendBrowserUsed friendLocationIp friendEmails friendLanguages friendCityName friendUniversities friendCompanies",
    "IC2": "personId personFirstName personLastName messageId messageContent messageCreationDate",
    "IC3": "personId personFirstName personLastName xCount yCount count",
    "IC4": "tagName postCount",
    "IC5": "forumTitle postCount",
    "IC6": "tagName postCount",
    "IC7": "personId personFirstName personLastName likeCreationDate messageId messageContent minutesLatency isNew",
    "IC8": "personId personFirstName personLastName commentCreationDate commentId commentContent",
    "IC9": "personId personFirstName personLastName messageId messageContent messageCreationDate",
    "IC10": "personId personFirstName personLastName commonInterestScore personGender personCityName",
    "IC11": "personId personFirstName personLastName organizationName organizationWorkFromYear",
    "IC12": "personId personFirstName personLastName tagNames replyCount",
    "IC13": "shortestPathLength",
    "IC14": "personIdsInPath pathWeight",
    "IS1": "firstName lastName birthday locationIp browserUsed cityId gender creationDate",
    "IS2": "messageId messageContent messageCreationDate originalPostId originalPostAuthorId originalPostAuthorFirstName originalPostAuthorLastName",
    "IS3": "personId firstName lastName friendshipCreationDate",
    "IS4": "messageContent messageCreationDate",
    "IS5": "personId firstName lastName",
    "IS6": "forumId forumTitle moderatorId moderatorFirstName moderatorLastName",
    "IS7": "commentId commentContent commentCreationDate replyAuthorId replyAuthorFirstName replyAuthorLastName isReplyAuthorKnowsOriginalMessageAuthor",
}
COLUMNS = {q: c.split() for q, c in COLUMNS.items()}
UNORDERED = {"IC1": (8, 9, 11, 12), "IC12": (3,)}  # list fields whose order no query states


def operation(obj):
    """(query id, parameters under the names the query texts use) of one operation of the validation file."""
    for key, q in _READ_KEYS.items():
        if key in obj:
            break
    else:
        if "person1Id" in obj:
            q = "INS8"
        elif "forumTitle" in obj and "moderatorPersonId" in obj:
            q = "INS4"
        elif "joinDate" in obj:
            q = "INS5"
        elif "personFirstName" in obj:
            q = "INS1"
        elif "replyToPostId" in obj:
            q = "INS7"
        elif "imageFile" in obj:
            q = "INS6"
        elif "postId" in obj:
            q = "INS2"
        elif "commentId" in obj:
            q = "INS3"
        else:
            raise ValueError(f"unknown operation {sorted(obj)}")
    p = {_PARAM_NAMES.get(k) or re.sub(r"^personIdS?Q\d+$", "personId", k): v for k, v in obj.items()}
    if "durationDays" in p:
        p["endDate"] = p["startDate"] + p["durationDays"] * 86_400_000
    if q == "INS1":
        p["studyAt"] = [[s["organizationId"], s["year"]] for s in p["studyAt"]]
        p["workAt"] = [[s["organizationId"], s["year"]] for s in p["workAt"]]
    return q, p


def _plain(v):
    if isinstance(v, float) and v.is_integer():
        return int(v)
    if isinstance(v, dict):  # an organisation of IC1
        return [_plain(v[k]) for k in ("organizationName", "year", "placeName")]
    if isinstance(v, (list, tuple)):
        return [_plain(x) for x in v]
    return v


def canonical(q, result):
    """Rows as lists in the order of the query's columns, with the fields whose order the query does not state sorted; `result` is rows (sequences) or the published JSON."""
    if isinstance(result, dict):
        result = [result]
    out = [_plain([r[c] for c in COLUMNS[q]] if isinstance(r, dict) else list(r)) for r in result]
    for r in out:
        for i in UNORDERED.get(q, ()):
            r[i] = sorted((x for x in r[i] or [] if x is not None), key=json.dumps)
    if q == "IC14":  # equal weights have no stated order
        out.sort(key=lambda r: (-r[1], r[0]))
    return out


def new_ids(q, p):
    """The node ids an update creates."""
    key = {"INS1": "personId", "INS4": "forumId", "INS6": "postId", "INS7": "commentId"}.get(q)
    return [p[key]] if key else []


ALL_UPDATES = "updates_all.jsonl"  # every update of the published stream, for the INS cells with several clients


def client_ops(root):
    """The updates the INS cells with several clients take theirs from: `updates_all.jsonl`, or for a stand-in its operations. A root of the published data without
    it is refused: its shorter list would give the same test another workload."""
    with open(os.path.join(root, "inputs.json"), encoding="utf-8") as fh:
        man = json.load(fh)
    if ALL_UPDATES in man["files"]:  # not by the file alone: a root written again may keep an old one
        return ops(root, ALL_UPDATES)
    if man.get("generator", {}).get("kind") == "ldbc":
        raise RuntimeError(f"{root} has no {ALL_UPDATES}: build it again with `make-snb`")
    return ops(root)


def ops(root, name="ops.jsonl"):
    with open(os.path.join(root, name), encoding="utf-8") as fh:
        for line in fh:
            yield json.loads(line)


# ---------------------------------------------------------------- the counts a store must hold after the load and after the updates


def added(q, p):
    """{label or type: number} of what one update adds."""
    one = {
        "INS2": {"LIKES": 1},
        "INS3": {"LIKES": 1},
        "INS5": {"HAS_MEMBER": 1},
        "INS8": {"KNOWS": 1},
    }
    if q in one:
        return one[q]
    tags = len(p.get("tagIds", ()))
    if q == "INS1":
        return {
            "Person": 1,
            "IS_LOCATED_IN": 1,
            "HAS_INTEREST": tags,
            "STUDY_AT": len(p["studyAt"]),
            "WORK_AT": len(p["workAt"]),
        }
    if q == "INS4":
        return {"Forum": 1, "HAS_MODERATOR": 1, "HAS_TAG": tags}
    if q == "INS6":
        return {"Post": 1, "HAS_CREATOR": 1, "CONTAINER_OF": 1, "IS_LOCATED_IN": 1, "HAS_TAG": tags}
    return {"Comment": 1, "HAS_CREATOR": 1, "REPLY_OF": 1, "IS_LOCATED_IN": 1, "HAS_TAG": tags}


# ---------------------------------------------------------------- data roots


def suite_of(root):
    try:
        with open(os.path.join(root, "inputs.json")) as fh:
            return json.load(fh)["generator"].get("suite")
    except (OSError, TypeError, KeyError, ValueError):
        return None


class _Writer:
    """The files of a data root, written row by row, and its manifest."""

    def __init__(self, root):
        self.root, self.counts = root, dict.fromkeys(list(NODES) + TYPES, 0)
        os.makedirs(os.path.join(root, data.LOAD), exist_ok=True)

    def put(self, name, records):
        if name in NODES:
            header, key = [c for c, _ in columns(name)], name
        else:
            _, key, a, b, prop = next(e for e in EDGES if e[0] == name)
            header = ["src", "dst"] + ([prop] if prop else [])
        with open(os.path.join(self.root, data.LOAD, name + ".csv"), "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh, lineterminator="\n")
            w.writerow(header)
            for r in records:
                w.writerow(";".join(v) if isinstance(v, list) else v for v in r)
                self.counts[key] += 1

    def finish(self, operations, generator, extra=()):
        from table_core import make_manifest

        with open(os.path.join(self.root, "ops.jsonl"), "w", encoding="utf-8") as fh:
            for o in operations:
                fh.write(json.dumps(o, ensure_ascii=False) + "\n")
        man = make_manifest(self.root, [f"{data.LOAD}/{n}.csv" for n in FILES] + ["ops.jsonl", *extra])
        man["generator"] = {"suite": SUITE, **generator}
        man["tables"] = {t: {"rows": n} for t, n in self.counts.items()}
        with open(os.path.join(self.root, "inputs.json"), "w") as fh:
            json.dump(man, fh, indent=1, sort_keys=True)
        return man


def build(snb_dir, validation, root, sf, per_query=20, upto=50_000):
    """The data root of an unpacked `social_network-sf<N>-CsvCompositeMergeForeign-LongDateFormatter` folder and its published validation file."""
    w = _Writer(root)

    def read(folder, name):
        with open(os.path.join(snb_dir, folder, name + "_0_0.csv"), newline="", encoding="utf-8") as fh:
            rd = csv.reader(fh, delimiter="|", quoting=csv.QUOTE_NONE)
            head = next(rd)
            for r in rd:
                yield dict(zip(head, r)) if len(set(head)) == len(head) else r

    # the two mixed files, split by their `type` column
    for name, split in (("place", ("City", "Country", "Continent")), ("organisation", ("University", "Company"))):
        for label in split:
            w.put(label, ([r["id"], r["name"]] for r in read("static", name) if r["type"] == label.lower()))
    w.put("City_isPartOf_Country", ([r["id"], r["isPartOf"]] for r in read("static", "place") if r["type"] == "city"))
    w.put(
        "Country_isPartOf_Continent",
        ([r["id"], r["isPartOf"]] for r in read("static", "place") if r["type"] == "country"),
    )
    w.put(
        "University_isLocatedIn_City",
        ([r["id"], r["place"]] for r in read("static", "organisation") if r["type"] == "university"),
    )
    w.put(
        "Company_isLocatedIn_Country",
        ([r["id"], r["place"]] for r in read("static", "organisation") if r["type"] == "company"),
    )
    w.put("TagClass", ([r["id"], r["name"]] for r in read("static", "tagclass")))
    w.put(
        "TagClass_isSubclassOf_TagClass",
        ([r["id"], r["isSubclassOf"]] for r in read("static", "tagclass") if r["isSubclassOf"]),
    )
    w.put("Tag", ([r["id"], r["name"]] for r in read("static", "tag")))
    w.put("Tag_hasType_TagClass", ([r["id"], r["hasType"]] for r in read("static", "tag")))

    person_cols = [c for c, _ in columns("Person")]
    source = {"speaks": "language"}  # the files call it `language`
    w.put("Person", ([r[source.get(c, c)] for c in person_cols] for r in read("dynamic", "person")))
    w.put("Person_isLocatedIn_City", ([r["id"], r["place"]] for r in read("dynamic", "person")))
    w.put("Forum", ([r["id"], r["title"], r["creationDate"]] for r in read("dynamic", "forum")))
    w.put("Forum_hasModerator_Person", ([r["id"], r["moderator"]] for r in read("dynamic", "forum")))
    for label in ("Post", "Comment"):
        cols, f = [c for c, _ in columns(label)], label.lower()
        w.put(label, ([r[c] for c in cols] for r in read("dynamic", f)))
        w.put(f"{label}_hasCreator_Person", ([r["id"], r["creator"]] for r in read("dynamic", f)))
        w.put(f"{label}_isLocatedIn_Country", ([r["id"], r["place"]] for r in read("dynamic", f)))
    w.put("Forum_containerOf_Post", ([r["Forum.id"], r["id"]] for r in read("dynamic", "post")))
    w.put("Comment_replyOf_Post", ([r["id"], r["replyOfPost"]] for r in read("dynamic", "comment") if r["replyOfPost"]))
    w.put(
        "Comment_replyOf_Comment",
        ([r["id"], r["replyOfComment"]] for r in read("dynamic", "comment") if r["replyOfComment"]),
    )
    for name, src in [
        ("Forum_hasMember_Person", "forum_hasMember_person"),
        ("Forum_hasTag_Tag", "forum_hasTag_tag"),
        ("Post_hasTag_Tag", "post_hasTag_tag"),
        ("Comment_hasTag_Tag", "comment_hasTag_tag"),
        ("Person_hasInterest_Tag", "person_hasInterest_tag"),
        ("Person_likes_Post", "person_likes_post"),
        ("Person_likes_Comment", "person_likes_comment"),
        ("Person_studyAt_University", "person_studyAt_organisation"),
        ("Person_workAt_Company", "person_workAt_organisation"),
    ]:
        w.put(name, (list(r.values()) for r in read("dynamic", src)))
    w.put(
        "Person_knows_Person", read("dynamic", "person_knows_person")
    )  # both header columns are `Person.id`: a list, not a dict

    with open(os.path.join(root, ALL_UPDATES), "w", encoding="utf-8") as fh:
        for _, q, p, _, _ in _validation(validation, None):
            if q in INS:
                fh.write(json.dumps({"q": q, "p": p}, ensure_ascii=False) + "\n")
    return w.finish(
        sample(validation, per_query, upto),
        {"kind": "ldbc", "name": "snb_data.build", "sf": str(sf), "per_query": per_query, "upto": upto},
        extra=[ALL_UPDATES],
    )


def _validation(path, upto):
    dec = json.JSONDecoder()
    with open(path, encoding="utf-8") as fh:
        for i, line in enumerate(itertools.islice(fh, upto)):
            obj, end = dec.raw_decode(line)
            q, p = operation(obj)
            yield i, q, p, line, end


def sample(path, per_query, upto):
    """Every update of the first `upto` operations, and `per_query` reads of each read query among them: half from the reads whose parameters or published answer
    name something an earlier update created (so a lost or wrong insert shows), the rest evenly spaced."""
    created, touching, others = set(), {q: [] for q in READS}, {q: [] for q in READS}
    for i, q, p, line, end in _validation(path, upto):
        if q in INS:
            created.update(str(x) for x in new_ids(q, p))
            continue
        ids = {str(v) for v in p.values()}
        hit = ids & created or any(len(tok) > 6 and tok in created for tok in _numbers(line[end:]))
        (touching if hit else others)[q].append(i)

    def spread(xs, n):
        return xs if len(xs) <= n else [xs[k * len(xs) // n] for k in range(n)]

    keep = set()
    for q in READS:
        first = spread(touching[q], per_query // 2)
        keep.update(first + spread(others[q], per_query - len(first)))
    for i, q, p, line, end in _validation(path, upto):
        if q in INS:
            yield {"q": q, "p": p}
        elif i in keep:
            yield {"q": q, "p": p, "r": canonical(q, json.loads(line[end + 1 :]))}


def _numbers(text):
    cur = []
    for ch in text:
        if ch.isdigit():
            cur.append(ch)
        elif cur:
            yield "".join(cur)
            cur = []
