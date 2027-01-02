"""SNB BI on ArangoDB (humemai/mmdbbench#993): the lane's ArangoDB class with the whole SNB schema and the AQL texts of `snb_bi_queries/arangodb/`.

Model, as the lane's own: a many-to-one reference is an attribute that holds the id (`message.creator`, `.forum`, `.country`; `person.city`; `forum.moderator`;
`tag.type`; the places and organisations alike), indexed where a query looks it up; a many-to-many relationship and the reply tree (`reply_of`, walked by traversal) are
edge collections, `knows` once per friendship and read with `ANY`. Posts and comments are one collection (one id space, the `Message` label), `type` says which.
`weight19` and `weight20` are the weighted graphs of BI19 and BI20, built in the load from the loaded graph as the official run builds them; `weight15` is filled by BI15 itself,
because its weights depend on the parameters and a weighted path of AQL reads a stored attribute.

Instants are epoch milliseconds, as in the data root. Not registered here: `graph_snb_bi` registers it.
"""

import os
import re

import graph_engine_arangodb as arangodb
import graph_snb as snb
import graph_snb_bi as bi
import snb_data as sd
import memory_peak  # noqa: E402

COLLECTION = {
    **{n: n.lower() for n in sd.NODES},
    "Post": "message",
    "Comment": "message",
}
VERTICES = list(dict.fromkeys(COLLECTION.values()))
# relationship file -> (collection, attribute): an edge file that is stored as an attribute of its source (of its target for CONTAINER_OF)
ATTRIBUTES = {
    "City_isPartOf_Country": ("city", "country"),
    "Country_isPartOf_Continent": ("country", "continent"),
    "TagClass_isSubclassOf_TagClass": ("tagclass", "parent"),
    "Tag_hasType_TagClass": ("tag", "type"),
    "University_isLocatedIn_City": ("university", "city"),
    "Company_isLocatedIn_Country": ("company", "country"),
    "Person_isLocatedIn_City": ("person", "city"),
    "Post_isLocatedIn_Country": ("message", "country"),
    "Comment_isLocatedIn_Country": ("message", "country"),
    "Post_hasCreator_Person": ("message", "creator"),
    "Comment_hasCreator_Person": ("message", "creator"),
    "Forum_containerOf_Post": ("message", "forum"),
    "Forum_hasModerator_Person": ("forum", "moderator"),
}
EDGE_FILES = {  # relationship file -> edge collection
    "Comment_replyOf_Post": "reply_of",
    "Comment_replyOf_Comment": "reply_of",
    "Person_knows_Person": "knows",
    "Person_likes_Post": "likes",
    "Person_likes_Comment": "likes",
    "Post_hasTag_Tag": "has_tag",
    "Comment_hasTag_Tag": "has_tag",
    "Forum_hasTag_Tag": "forum_has_tag",
    "Person_hasInterest_Tag": "has_interest",
    "Forum_hasMember_Person": "has_member",
    "Person_studyAt_University": "study_at",
    "Person_workAt_Company": "work_at",
}
EDGE_COLLECTIONS = list(dict.fromkeys(EDGE_FILES.values()))
WEIGHTS = ["weight15", "weight19", "weight20"]
INDEXES = [  # collection, fields; the primary index on _key and the edge index on _from and _to are automatic
    ("person", ["city"]),
    ("city", ["country"]),
    ("country", ["name"]),
    ("company", ["name"]),
    ("tag", ["name"]),
    ("tag", ["type"]),
    ("tagclass", ["name"]),
    ("forum", ["creationDate"]),
    ("forum", ["moderator"]),
    ("message", ["creationDate"]),
    ("message", ["creator", "creationDate"]),
    ("message", ["forum"]),
    ("knows", ["_from", "_to"]),
    ("has_member", ["_from", "_to"]),
    ("person", ["firstName"]),
    ("knows", ["creationDate"]),
]


def aql_file(name):
    """(the statements of `arangodb/<name>.aql`, separated by a line `// then`; why it was changed)."""
    with open(os.path.join(bi.QUERIES, "arangodb", name + ".aql"), encoding="utf-8") as fh:
        text = fh.read()
    why = re.search(r"^// rewrite: (.*)$", text, re.M)
    return re.split(r"^// then$", text, flags=re.M), why.group(1) if why else None


class BiArango(bi.Bi, arangodb.GraphArangoDB):
    QUERY_FORM = "aql"
    PORT = "arangodb"
    WEIGHT15 = "weight15"  # the collection BI15 writes its weights to; concurrent clients need one each
    BULK_PATH = (
        "`POST /_api/import` through `import_bulk`, batches of 5,000, `waitForSync=false`, one document collection per node label (posts and comments in one), "
        "then the indexes, then the weighted graphs of BI19 and BI20 by AQL"
    )

    # -- load
    def read_input(self, data_dir):
        return data_dir  # the files are read row by row

    def index_plan(self):
        return [f"{c}({', '.join(f)}) persistent" for c, f in INDEXES] + ["the edge index on _from and _to (automatic)"]

    def fill(self, db, data_dir):
        def put(collection, docs):
            col = db.collection(collection)
            for chunk in sd.batched(docs, arangodb.BATCH):
                r = col.import_bulk(chunk, halt_on_error=True, details=False, sync=False)
                if r.get("errors") or r.get("created") != len(chunk):
                    raise RuntimeError(f"the import into {collection} answered {r}")

        for c in VERTICES:
            db.create_collection(c, sync=False)
        for c in [*EDGE_COLLECTIONS, *WEIGHTS]:
            db.create_collection(c, edge=True, sync=False)
        refs = {}  # (collection, attribute) -> {id: referenced id}
        for f, key in ATTRIBUTES.items():
            into = refs.setdefault(key, {})
            for a, b in sd.rows(data_dir, f):
                if f == "Forum_containerOf_Post":
                    a, b = b, a
                into[a] = b
        for label in sd.NODES:
            c = COLLECTION[label]
            names = [n for n, _ in sd.columns(label)]
            mine = [(attr, v) for (col, attr), v in refs.items() if col == c]
            kind = {"type": label} if c == "message" else {}

            def docs():
                for r in sd.rows(data_dir, label):
                    d = dict(zip(names, r), _key=str(r[0]), **kind)
                    for attr, v in mine:
                        if r[0] in v:
                            d[attr] = v[r[0]]
                    yield d

            put(c, docs())
        ends = {f: (COLLECTION[a], COLLECTION[b], prop) for f, _, a, b, prop in sd.EDGES}
        for f, c in EDGE_FILES.items():
            a, b, prop = ends[f]
            put(
                c,
                (
                    {"_from": f"{a}/{r[0]}", "_to": f"{b}/{r[1]}", **({prop: r[2]} if prop else {})}
                    for r in sd.rows(data_dir, f)
                ),
            )
        memory_peak.stage("index")
        for i, (c, fields) in enumerate(INDEXES):
            db.collection(c).add_persistent_index(fields=fields, name=f"ix_{i}")
        memory_peak.stage("finish")
        for q in ("19", "20"):
            for text in aql_file(f"bi-{q}-create-graph")[0]:
                list(db.aql.execute(text))

    def stored_counts(self, db):
        return self.snb_counts(db)

    def snb_counts(self, db=None):
        db = db or self.db

        def one(text):
            return int(list(db.aql.execute(text))[0])

        out = {
            n: one(f'RETURN LENGTH(FOR x IN message FILTER x.type == "{n}" RETURN 1)')
            if COLLECTION[n] == "message"
            else db.collection(COLLECTION[n]).count()
            for n in sd.NODES
        }
        types = dict.fromkeys(sd.TYPES, 0)
        of_file = {e[0]: e[1] for e in sd.EDGES}
        for t, c, attr in dict.fromkeys((of_file[f], c, a) for f, (c, a) in ATTRIBUTES.items()):
            types[t] += one(f"RETURN LENGTH(FOR x IN {c} FILTER x.{attr} != null RETURN 1)")
        for t, c in dict.fromkeys((of_file[f], c) for f, c in EDGE_FILES.items()):
            types[t] += db.collection(c).count()
        return {**out, **types}

    def load(self, data_dir, store):
        info = super().load(data_dir, store)
        snb.check_counts("arangodb load", info["rows"], snb.manifest_counts(data_dir))
        info["graph_form"] = "aql"
        return info

    # -- reads
    def rewrite_of(self, q):
        return aql_file(f"bi-{q[2:]}")[1]

    def client_connect(self, writes):
        super().client_connect(writes)
        if writes:  # BI15: this client's own collection
            self.WEIGHT15 = f"weight15_{os.getpid()}"
            self.db.create_collection(self.WEIGHT15, edge=True, sync=False)

    def client_close(self):
        if self.WEIGHT15 != "weight15":
            self.db.delete_collection(self.WEIGHT15)
        super().client_close()

    def bi_rows(self, q, params):
        rows = []
        for text in aql_file(f"bi-{q[2:]}")[0]:  # the answer is the last statement's
            text = text.replace("weight15", self.WEIGHT15)
            used = set(re.findall(r"@(\w+)", re.sub(r"//.*", "", text)))
            rows = list(
                self.db.aql.execute(text, bind_vars={k: v for k, v in params.items() if k in used}, batch_size=10000)
            )
        return rows

    def aql(self, q, params):
        return self.answer(q, params)


CLASSES = arangodb.CLASSES
