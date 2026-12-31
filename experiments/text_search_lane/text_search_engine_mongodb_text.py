"""MongoDB `$text` in the text-search lane: the engine class `TextMongoText` (backend `mongodb_text`; registered by `text_search_engines.py`, which imports this file at its end).

What runs
  mongod 9.0.9 from the table lanes' pinned image (`table_engine_mongodb.MONGO_IMAGE`, a single-node replica set since #547), one container per run on a copy of the loaded volume, `--cpuset-cpus` and `--memory` of the
  cell, client `pymongo`. One collection `docs` in the database `text`: `id`, `share` and the indexed text. The `$text` operator ranks by its own `textScore`, which is not BM25 (the design shows this
  arm as `not BM25`, never in a comparison of equal settings); the lane never compares scores or order, only the sets and counts, and those are checked.

Configurations (design 3.7)
  aligned  a rewrite, the counterpart of the ArcadeDB class: the client writes the lane's own tokens (`data.tokenize`: lowercase runs of letters and digits) into a field `tokens` joined by single
           spaces, with one more space at each end (a quoted phrase matches as a piece of the text, so only the spaces make it whole words), and a text index on `tokens` with `default_language: "none"` (no stop words, no stemming) reads it. `$diacriticSensitive` is true so that no letter is folded. The published
           text stays in `contents`.
  vendor   the documented default: a text index on `title` and `text` with `default_language: "english"` (stemming and stop words).
  `$text` has no BM25 parameters (k1 and b): the capability is `cannot`, with the page of the operator.

Queries (the page of the operator: https://www.mongodb.com/docs/manual/reference/operator/query/text/): `or` is the space-separated terms of `$search`, `and` is one quoted phrase per term (the page: several
  quoted phrases are an AND), `phrase` is the terms in one quoted phrase, `filtered` adds `share < N`, `count` is `count_documents`. `prefix` has no operator in `$text`: the form `term*` is run on the pinned
  version, and a class that returns no row is `cannot express` with what the server returned. The vector side of T08 is `$vectorSearch`, which needs the `mongot` process that this container does not
  run: the stage is sent on the pinned server and the server's refusal is the `cannot express`.

Load: `mongoimport` of the pinned image (NDJSON written before the clock), write concern `{w: 1, j: false}`, then the text index. A write is in the index when it is acknowledged (no refresh step).
Durability (design 3.0 and 6.6): `bounded` is write concern `{w: 1, j: false}` with `--journalCommitInterval 100`, `strict` is `{w: 1, j: true}`; the write concern is read back from the collection handle and
  the interval from the server (`getParameter`). MongoDB `$text` and Search are one server and one row of design 6.6.
"""

import json
import os
import shutil
import subprocess
import time
import uuid

import text_search_engines as te  # noqa: E402
import memory_peak  # noqa: E402
import text_search_data as data  # noqa: E402
import table_engines as tl  # noqa: E402
import table_engine_mongodb as tm  # noqa: E402
import mongo_bulk as mb  # noqa: E402

bc = te.bc
DBNAME = "text"
COLL = "docs"
DOC = "https://www.mongodb.com/docs/manual/reference/operator/query/text/"


class TextMongoText(te.TextMixin, tl.Engine):
    name = "mongodb_text"
    klass = "served"
    DESIGN_ROW = "mongodb"
    IMAGE = tm.MONGO_IMAGE
    CLASS_SETTINGS = tm.MongoEngine.CLASS_SETTINGS
    REPLSET = (
        tm.MongoEngine.REPLSET
    )  # `tm.MongoEngine._start` (called from `_up`) starts a one-member replica set and reads these two from `self`
    _initiate = tm.MongoEngine._initiate
    ANALYZER = {
        "aligned": {
            "analyzer": "rewrite: the client writes the lane's tokens (lowercase runs of letters and digits) into `tokens`, joined by spaces, indexed with `default_language: none` (no stop words, no stemming), "
            "`$diacriticSensitive` true",
            "bm25": "none: `$text` ranks by `textScore`, which is not BM25 (shown `not BM25`); k1 and b cannot be set",
            "fields": "one indexed field `tokens` (the published text stays in `contents`)",
            "index": "createIndex({tokens: 'text'}, {default_language: 'none'})",
        },
        "vendor": {
            "analyzer": "the documented default language, `english` (stemming and stop words), on `title` and `text`",
            "bm25": "none: `textScore`, not BM25",
            "fields": "two indexed fields `title` and `text`, one text index",
            "index": "createIndex({title: 'text', text: 'text'}, {default_language: 'english'})",
        },
    }

    def __init__(self, cpus="0-5", mem_gb=6, durability=bc.DEFAULT_CLASS, config="aligned", dataset="nq"):
        super().__init__(cpus, mem_gb, durability)
        self.config, self.dataset = config, dataset
        self.cl = self.db = self.coll = self.cname = self.run_vol = self.golden_vol = self.store_dir = None
        self._loaded = False

    @classmethod
    def unavailable_reason(cls):
        import importlib.util

        if importlib.util.find_spec("pymongo") is None:
            return "the pymongo package is not installed in this environment"
        if not shutil.which("docker"):
            return "docker is not available"
        r = subprocess.run(["docker", "image", "inspect", cls.IMAGE], capture_output=True, text=True)
        return None if r.returncode == 0 else f"the image {cls.IMAGE} is not present (docker pull it)"

    # -- container
    def _up(self, volume):
        tm.MongoEngine._start(self, volume)
        self.db = self.cl[DBNAME]
        from pymongo import WriteConcern

        self.coll = self.db.get_collection(COLL, write_concern=WriteConcern(w=1, j=(self.durability == bc.STRICT)))
        self.cx = self.cl

    def client_connect(self, writes):
        import pymongo
        from pymongo import WriteConcern

        self.cl = self.cx = pymongo.MongoClient(
            f"mongodb://127.0.0.1:{self.port}/?directConnection=true", retryReads=False, retryWrites=False
        )
        self.db = self.cl[DBNAME]
        self.coll = self.db.get_collection(COLL, write_concern=WriteConcern(w=1, j=(self.durability == bc.STRICT)))

    def client_close(self):
        self.cl.close()

    def _stop(self):
        tl._sh("docker", "stop", "-t", "300", self.cname, check=False)
        tl.remove_container(self.cname, check=False)

    def open(self, store, run_dir, writable):
        if self.fresh:
            os.makedirs(run_dir, exist_ok=True)
            self.store_dir = run_dir
            self.golden_vol = f"tx_mongo_golden_{uuid.uuid4().hex[:8]}"
            tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, self.golden_vol)
            self._up(self.golden_vol)
            return
        vol = json.load(open(os.path.join(store, "store.json")))["volume"]
        self.run_vol = f"tx_mongo_run_{uuid.uuid4().hex[:10]}"
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, self.run_vol)
        r = tl.copy_volume(vol, self.run_vol, self.IMAGE, self.mem_gb)
        self.clone_checked(r)
        self._up(self.run_vol)

    def close(self):
        try:
            if self.fresh and self._loaded and self.cl is not None:
                self.cl.close()
                self.cl = None
                self._stop()
                with open(os.path.join(self.store_dir, "store.json"), "w") as fh:
                    json.dump({"volume": self.golden_vol, "image": self.IMAGE}, fh)
                self._loaded = False
            if self.cl is not None:
                self.cl.close()
        finally:
            self.cl = self.db = self.coll = self.cx = None
            if self.cname:
                tl.remove_container(self.cname, check=False)
            if self.run_vol:
                tl._sh("docker", "volume", "rm", "-f", self.run_vol, check=False)
                self.run_vol = None

    run_stats_container = tl.PostgresEngine.run_stats

    def run_stats(self):
        return {**self.run_stats_container(), **te.TextMixin.run_stats(self)}

    def version(self):
        return "mongodb " + self.cl.server_info()["version"] + " image " + self.IMAGE.split("@")[-1][:19]

    def settings(self):
        wc = self.coll.write_concern.document
        return {
            "write_concern_w": wc.get("w"),
            "write_concern_j": wc.get("j"),
            "journalCommitInterval": self.cl.admin.command({"getParameter": 1, "journalCommitInterval": 1})[
                "journalCommitInterval"
            ],
        }

    def expected_settings(self):
        return dict(self.CLASS_SETTINGS[self.durability])

    def durability_readback(self):
        return self.settings()

    def is_syntax_error(self, exc):
        return getattr(exc, "code", None) in {2, 9, 40324, 168}

    # -- load
    def _text_fields(self):
        return ["tokens"] if self.config == "aligned" else ["title", "text"]

    def prepare_rows(self, prep, run_dir):
        if self.config == "aligned":
            return [
                {
                    "_id": i,
                    "id": i,
                    "share": share,
                    "contents": data.flat_text(t, x),
                }  # the tokens are made by `ingest_rows`, inside the load clock
                for i, share, t, x in prep
            ]
        return [{"_id": i, "id": i, "share": share, "title": t, "text": x} for i, share, t, x in prep]

    def with_tokens(self, rows):
        """The lane's tokens with a space before the first and after the last one, so that `_search_text` can ask for whole words."""
        rows = super().with_tokens(rows)
        return [{**r, "tokens": f" {r['tokens']} "} for r in rows] if self.config == "aligned" else rows

    def _create_index(self):
        lang = "none" if self.config == "aligned" else "english"
        self.coll.create_index([(f, "text") for f in self._text_fields()], default_language=lang, name="ft")

    def ingest_rows(self, rows, run_dir):
        path = os.path.join(run_dir, "docs.ndjson")
        t0 = time.perf_counter()  # the clock covers the tokens and the file that `mongoimport` reads
        memory_peak.stage("prepare")
        with open(path, "w") as fh:
            for i in range(0, len(rows), 5000):
                for r in self.with_tokens(rows[i : i + 5000]):
                    fh.write(json.dumps(r, separators=(",", ":")) + "\n")
        memory_peak.stage("data")
        mb.import_files(self.cname, DBNAME, {COLL: path}, self.cpus, False)
        t1 = time.perf_counter()
        memory_peak.stage("index")
        self._create_index()
        t2 = time.perf_counter()
        os.remove(path)
        return {
            "path": "the lane tokens and the NDJSON file inside the clock, `mongoimport` of the pinned image (one insertion worker per core, at most 8), then `createIndex` of the text index",
            "load_s": t1 - t0,
            "index_build_s": t2 - t1,
            "load_durability": {
                "requested": f"none (bulk path); the engine is configured {self.durability}",
                **self.durability_readback(),
            },
        }

    def finish_store(self):
        self._loaded = True

    def apparent_bytes(self):
        return int(self.db.command("collStats", COLL).get("storageSize") or 0)

    def count(self):
        return int(self.coll.count_documents({}))

    def digest(self):
        if self.config == "aligned":
            return data.table_digest(
                (d["id"], d["share"], d["contents"]) for d in self.coll.find({}, {"id": 1, "share": 1, "contents": 1})
            )
        return data.table_digest(
            (d["id"], d["share"], (d["title"] + "\n" + d["text"]) if d["title"] else d["text"])
            for d in self.coll.find({}, {"id": 1, "share": 1, "title": 1, "text": 1})
        )

    # -- queries
    def _search_text(self, b):
        t, op = b["terms"], b["op"]
        # a quoted phrase matches as a piece of the text, so `"to me"` finds "to men"; a space on both sides, which every token of the aligned field has, makes it whole words
        q = '" {} "' if self.config == "aligned" else '"{}"'
        if op == "phrase":
            return q.format(" ".join(t))
        if op == "and":
            return " ".join(q.format(x) for x in t)
        if op == "prefix":
            return t[0] + "*"
        return " ".join(t)

    def _filter(self, b):
        q = {"$text": {"$search": self._search_text(b), "$diacriticSensitive": True}}
        if b.get("filter"):
            q["share"] = {"$lt": b["filter"]["share_lt"]}
        return q

    def _top(self, b, k):
        if not b["terms"]:
            return {"ids": [], "total": None}
        cur = (
            self.coll.find(self._filter(b), {"_id": 0, "id": 1, "s": {"$meta": "textScore"}})
            .sort([("s", {"$meta": "textScore"})])
            .limit(int(k))
        )
        return {"ids": [d["id"] for d in cur], "total": None}

    def q_term(self, b):
        return self._top(b, b["k"])

    q_or = q_and = q_phrase = q_filtered = q_term

    def q_prefix(self, b):
        got = self.count_hits_raw(b)
        if got == 0:
            raise NotImplementedError(
                f"`$text` documents no prefix or wildcard operator ({DOC}); the form `{b['terms'][0]}*` returned 0 documents on the pinned server"
            )
        return self._top(b, b["k"])

    def q_count(self, b):
        r = self._top(b, b["k"])
        r["total"] = self.count_hits(b)
        return r

    def count_hits_raw(self, b):
        return int(self.coll.count_documents(self._filter(b))) if b["terms"] else 0

    def count_hits(self, b):
        if b["op"] == "prefix":
            self.q_prefix(b)
        return self.count_hits_raw(b)

    def match_all(self, b):
        if b["op"] == "prefix":
            self.q_prefix(b)
        if not b["terms"]:
            return []
        return [d["id"] for d in self.coll.find(self._filter(b), {"_id": 0, "id": 1})]

    # -- writes
    def _doc(self, d):
        if self.config == "aligned":
            flat = data.flat_text(d["title"], d["text"])
            return self.with_tokens([{"_id": d["id"], "id": d["id"], "share": d["share"], "contents": flat}])[0]
        return {"_id": d["id"], "id": d["id"], "share": d["share"], "title": d["title"], "text": d["text"]}

    def insert_batch(self, docs):
        self.coll.insert_many([self._doc(d) for d in docs], ordered=False)

    def insert_one(self, doc):
        self.coll.insert_one(self._doc(doc))

    def vector_top(self, qvec, k):
        """`$vectorSearch` is answered by the `mongot` process, which this container does not run: the stage is sent to the pinned server and its refusal is the outcome."""
        import pymongo

        try:
            list(
                self.coll.aggregate(
                    [
                        {
                            "$vectorSearch": {
                                "index": "vidx",
                                "path": "vec",
                                "queryVector": [float(x) for x in qvec],
                                "numCandidates": max(100, 10 * int(k)),
                                "limit": int(k),
                            }
                        }
                    ]
                )
            )
        except pymongo.errors.OperationFailure as e:
            raise NotImplementedError(
                f"the pinned mongod answers `$vectorSearch` without a Search process with: {str(e)[:200]} "
                "(https://www.mongodb.com/docs/manual/reference/operator/aggregation/vectorSearch/)"
            ) from e
        raise RuntimeError("`$vectorSearch` ran without a vector index: no vector form to compare")

    def cap_bm25_params(self):
        raise NotImplementedError(
            f"`$text` scores by `textScore`; the index options take weights and a language, no k1 or b ({DOC})"
        )

    def cap_analyzer_choice(self):
        self.db.get_collection("probe_lang").create_index([("t", "text")], default_language="english", name="probe")
        self.db.drop_collection("probe_lang")
        return "createIndex({t: 'text'}, {default_language: <language>}): one language per index, from the documented list; no custom tokenizer"


te.ENGINES["mongodb_text"] = TextMongoText
te.STUBS.pop("mongodb_text", None)
