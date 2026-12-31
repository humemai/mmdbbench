"""MongoDB Search through `mongot` in the text search lane: the engine class `TextMongoSearch` (backend `mongodb_search`; registered by `text_search_engines.py`, which imports this file at its end).
It is a subclass of the `$text` class (`text_search_engine_mongodb_text.py`): the same collection `docs` of the database `text`, the same documents and the same write path, and a search index
instead of a text index. MongoDB `$text` and Search are one server and one row of design 6.6.

What runs
  `dbbench:mongo-search` (`Dockerfile.mongosearch`, mongod 9.0.9 and mongot 1.80.0 by digest) with access control on, one container per run on clones of the two volumes of the loaded store
  (`/data/db` and `/mongot-state`, `mongo_search_common.py`), `--cpuset-cpus` and `--memory` of the cell, client `pymongo`. A search index is built by `mongot` out of band from the oplog: the index
  build of the load is the wait until the index is READY and queryable, and a write is searchable after `mongot` has applied it (T09 measures that; `settle` waits for it outside the clock).

Configurations (design 3.7)
  aligned  the index `ft` on `contents` (the published text) with a custom analyzer: the tokenizer `regexCaptureGroup` with the pattern `[\\p{L}\\p{N}]+` (letters and digits of any script, the lane's token) and
           the token filter `lowercase`; no stop words, no stemming. The analyzer is the documented one of the pinned version, so the configuration needs no client-side rewrite. `share` is a number field.
  vendor   the documented default analyzer `lucene.standard` on `title` and `text` (the guide's own default; the index definition names no analyzer).
  Scores are Lucene BM25 as `mongot` computes them. k1 and b are fixed: the capability probe `bm25_params` sets the field option `similarity` with k1 and b on the pinned version and the server refuses them (`unrecognized fields ["b", "k1"]`, the option takes only `type`).

Queries (operators of https://www.mongodb.com/docs/atlas/atlas-search/operators-and-collectors/): `or` is the `text` operator with the terms as an array, `and` is `compound.must` of one `text` per term, `phrase` is the
  `phrase` operator (slop 0), `filtered` adds `compound.filter` with a `range` on `share`, `count` is `$searchMeta` with `count: {type: "total"}` (an exact total, not the default lower bound).
  Prefix (T07) is the `wildcard` operator (`term*`, `allowAnalyzedField: true`, https://www.mongodb.com/docs/atlas/atlas-search/wildcard/): it matches the indexed tokens of the field as they are, so the aligned index needs
  nothing more. The `autocomplete` operator (https://www.mongodb.com/docs/atlas/atlas-search/autocomplete/) is not used: it reads a second field mapping of type `autocomplete` with `minGrams` and `maxGrams`
  (a prefix shorter than `minGrams` or a token longer than `maxGrams` is outside what it matches), which would change the index of every other class.
  T08: the vector side is `$vectorSearch` over a `vectorSearch` index (`vidx`, cosine, the index defaults otherwise, no quantization option set) on a stored `vec` field; `numCandidates` is ten times the k asked,
  at most 10,000. The fusion is the lane's reciprocal rank fusion in the client. The capability `fusion` tries the server's `$rankFusion` stage.

Load: `mongoimport` of the pinned image with the root user (NDJSON written before the clock), write concern `{w: 1, j: false}`, then `createSearchIndexes` and the wait for READY. Durability: as the `$text` class
  (write concern `{w: 1, j: false}` with `--journalCommitInterval 100` at `bounded`, `{w: 1, j: true}` at `strict`, both read back); access control is on, which is a property of the feature.
"""

import json
import os
import time

import text_search_engines as te  # noqa: E402
import memory_peak  # noqa: E402
import text_search_data as data  # noqa: E402
import table_engines as tl  # noqa: E402
import mongo_bulk as mb  # noqa: E402
import mongo_search_common as msc  # noqa: E402
import text_search_engine_mongodb_text as mt  # noqa: E402

bc = te.bc
DBNAME, COLL = mt.DBNAME, mt.COLL
INDEX, VINDEX = "ft", "vidx"
OPS = "https://www.mongodb.com/docs/atlas/atlas-search/operators-and-collectors/"
WILDCARD = "https://www.mongodb.com/docs/atlas/atlas-search/wildcard/"
ANALYZERS = "https://www.mongodb.com/docs/atlas/atlas-search/analyzers/"
VSEARCH = "https://www.mongodb.com/docs/atlas/atlas-vector-search/vector-search-stage/"
ALIGNED_ANALYZER = {
    "name": "aligned",
    "tokenizer": {"type": "regexCaptureGroup", "pattern": "[\\p{L}\\p{N}]+", "group": 0},
    "tokenFilters": [{"type": "lowercase"}],
}


class TextMongoSearch(mt.TextMongoText):
    name = "mongodb_search"
    VECTOR_TARGET = 0.95  # `$vectorSearch` is approximate: set at the load to a recall of 0.95 at the depth of T08 (`te.TextMixin.calibrate_vectors`)
    klass = "served"
    DESIGN_ROW = "mongodb"
    IMAGE = msc.IMAGE
    BUILD = msc.BUILD
    FORMS = {}
    ANALYZER = {
        "aligned": {
            "analyzer": "custom analyzer: tokenizer `regexCaptureGroup` with the pattern `[\\p{L}\\p{N}]+` (letters and digits), token filter `lowercase`; no stop words, no stemming "
            "(documented, no client-side rewrite)",
            "bm25": 'Lucene BM25 as `mongot` computes it; k1 and b cannot be set (the field option `similarity` takes only `type`; the pinned server answers `unrecognized fields ["b", "k1"]`, capability `bm25_params`)',
            "fields": "one indexed field `contents` (string) and `share` (number)",
            "index": "createSearchIndex ft: analyzers [aligned = regexCaptureGroup [\\p{L}\\p{N}]+ + lowercase], mappings {dynamic: false, contents: string, share: number}",
        },
        "vendor": {
            "analyzer": "the documented default analyzer `lucene.standard` (no stop words, no stemming) on `title` and `text`",
            "bm25": "Lucene BM25, the engine's default",
            "fields": "two indexed fields `title` and `text` (string) and `share` (number)",
            "index": "createSearchIndex ft: mappings {dynamic: false, title: string, text: string, share: number}",
        },
    }

    @classmethod
    def unavailable_reason(cls):
        return msc.unavailable_reason()

    # -- container: two volumes, access control on
    def _up(self, vols):
        msc.start(self, vols, "tx-mongosearch")
        self.vols = vols
        self.db = self.cl[DBNAME]
        from pymongo import WriteConcern

        self.coll = self.db.get_collection(COLL, write_concern=WriteConcern(w=1, j=(self.durability == bc.STRICT)))
        self.cx = self.cl

    def client_connect(self, writes):
        import pymongo
        from pymongo import WriteConcern

        self.cl = self.cx = pymongo.MongoClient(
            f"mongodb://{msc.USER}:{msc.PASSWORD}@127.0.0.1:{self.port}/?directConnection=true&authSource=admin",
            retryReads=False,
            retryWrites=False,
        )
        self.db = self.cl[DBNAME]
        self.coll = self.db.get_collection(COLL, write_concern=WriteConcern(w=1, j=(self.durability == bc.STRICT)))

    def _stop(self):
        msc.stop(self)

    def open(self, store, run_dir, writable):
        import os

        if self.fresh:
            os.makedirs(run_dir, exist_ok=True)
            self.store_dir = run_dir
            self.golden = msc.new_volumes("tx_mongosearch_golden")
            self._up(self.golden)
            return
        self.run_vols = msc.clone_volumes(os.path.join(store, "store.json"), "tx_mongosearch_run", self.mem_gb)
        self._up(self.run_vols)

    def close(self):
        try:
            if self.fresh and self._loaded and self.cl is not None:
                self.cl.close()
                self.cl = None
                self._stop()
                with open(os.path.join(self.store_dir, "store.json"), "w") as fh:
                    json.dump({**self.golden, "image": self.IMAGE}, fh)
                self._loaded = False
            if self.cl is not None:
                self.cl.close()
        finally:
            self.cl = self.db = self.coll = self.cx = None
            if self.cname:
                tl.remove_container(self.cname, check=False)
            if getattr(self, "run_vols", None):
                msc.remove_volumes(self.run_vols)
                self.run_vols = None

    def version(self):
        return f"mongodb {self.cl.server_info()['version']} + mongot {msc.mongot_version(self.cl)} image {self.IMAGE}"

    def run_stats(self):
        return {**super().run_stats(), "mongo_access_control": True, "mongot_version": msc.mongot_version(self.cl)}

    # -- load
    def _paths(self):
        return ["contents"] if self.config == "aligned" else ["title", "text"]

    def _definition(self):
        fields = {p: {"type": "string"} for p in self._paths()}
        fields["share"] = {"type": "number"}
        d = {"mappings": {"dynamic": False, "fields": fields}}
        if self.config == "aligned":
            d["analyzers"] = [ALIGNED_ANALYZER]
            for p in fields:
                if fields[p]["type"] == "string":
                    fields[p]["analyzer"] = "aligned"
                    fields[p]["searchAnalyzer"] = "aligned"
        return d

    def prepare_rows(self, prep, run_dir):
        if self.config == "aligned":
            return [{"_id": i, "id": i, "share": share, "contents": data.flat_text(t, x)} for i, share, t, x in prep]
        return [{"_id": i, "id": i, "share": share, "title": t, "text": x} for i, share, t, x in prep]

    def _doc(self, d):
        if self.config == "aligned":
            return {
                "_id": d["id"],
                "id": d["id"],
                "share": d["share"],
                "contents": data.flat_text(d["title"], d["text"]),
            }
        return {"_id": d["id"], "id": d["id"], "share": d["share"], "title": d["title"], "text": d["text"]}

    def _create_index(self):
        msc.create_search_index(self.coll, INDEX, self._definition())

    def ingest_rows(self, rows, run_dir):
        path = os.path.join(run_dir, "docs.ndjson")
        memory_peak.stage("prepare")
        with open(path, "w") as fh:
            for r in rows:
                fh.write(json.dumps(r, separators=(",", ":")) + "\n")
        memory_peak.stage("data")
        t0 = time.perf_counter()
        mb.import_files(
            self.cname,
            DBNAME,
            {COLL: path},
            self.cpus,
            False,
            auth=("--username", msc.USER, "--password", msc.PASSWORD, "--authenticationDatabase", "admin"),
        )
        t1 = time.perf_counter()
        memory_peak.stage("index")
        self._create_index()
        t2 = time.perf_counter()
        os.remove(path)
        return {
            "path": "`mongoimport` of the pinned image (root user, NDJSON, one insertion worker per core, at most 8), then `createSearchIndexes` and the wait until `mongot` reports the index READY",
            "load_s": t1 - t0,
            "index_build_s": t2 - t1,
            "load_durability": {
                "requested": f"none (bulk path); the engine is configured {self.durability}",
                **self.durability_readback(),
            },
        }

    def apparent_bytes(self):
        st = self.db.command("collStats", COLL)
        return int(st.get("storageSize") or 0) + int(st.get("totalIndexSize") or 0) + msc.state_bytes(self)

    def index_plan(self):
        return [self.ANALYZER[self.config]["index"]]

    # -- writes become searchable when mongot has applied them
    def settle(self):
        """Wait (outside the clock) until the search index holds every document: the exact total of an `exists` on `share` equals the collection's count."""
        want = int(self.coll.count_documents({}))
        msc.wait(
            lambda: self._total({"exists": {"path": "share"}}) == want,
            "the search index to catch up with the collection",
            120,
        )

    # -- queries
    def _clauses(self, b):
        t, op, paths = b["terms"], b["op"], self._paths()
        path = paths if len(paths) > 1 else paths[0]
        if op == "phrase":
            return [{"phrase": {"query": " ".join(t), "path": path}}]
        if op == "and":
            return [{"text": {"query": x, "path": path}} for x in t]
        if op == "prefix":
            return [{"wildcard": {"query": t[0] + "*", "path": path, "allowAnalyzedField": True}}]
        return [{"text": {"query": t if len(t) > 1 else t[0], "path": path}}]

    def _operator(self, b):
        must = self._clauses(b)
        flt = [{"range": {"path": "share", "lt": b["filter"]["share_lt"]}}] if b.get("filter") else []
        if len(must) == 1 and not flt:
            return must[0]
        return {"compound": {"must": must, **({"filter": flt} if flt else {})}}

    def _total(self, operator):
        r = list(self.coll.aggregate([{"$searchMeta": {"index": INDEX, **operator, "count": {"type": "total"}}}]))
        return int(r[0]["count"]["total"]) if r else 0

    def _top(self, b, k):
        if not b["terms"]:
            return {"ids": [], "total": None}
        cur = self.coll.aggregate(
            [{"$search": {"index": INDEX, **self._operator(b)}}, {"$limit": int(k)}, {"$project": {"_id": 0, "id": 1}}]
        )
        return {"ids": [d["id"] for d in cur], "total": None}

    def q_prefix(self, b):
        return self._top(b, b["k"])

    def count_hits_raw(self, b):
        return self._total(self._operator(b)) if b["terms"] else 0

    def count_hits(self, b):
        return self.count_hits_raw(b)

    def match_all(self, b):
        if not b["terms"]:
            return []
        return [
            d["id"]
            for d in self.coll.aggregate(
                [{"$search": {"index": INDEX, **self._operator(b)}}, {"$project": {"_id": 0, "id": 1}}]
            )
        ]

    # -- T08
    EF_FACTOR = 10

    def attach_vectors(self, ids, matrix):
        """Store each document's vector in `vec` (one `bulk_write`), then build the vector search index and wait for it. Done once per opened store."""
        super().attach_vectors(ids, matrix)
        dim = len(matrix[0])
        if getattr(self, "_vec_dim", None) == dim:
            return
        from pymongo import UpdateOne

        for s in range(0, len(ids), 1000):
            self.coll.bulk_write(
                [
                    UpdateOne({"_id": i}, {"$set": {"vec": [float(x) for x in v]}})
                    for i, v in zip(ids[s : s + 1000], matrix[s : s + 1000])
                ],
                ordered=False,
            )
        memory_peak.stage("index")
        msc.create_search_index(
            self.coll,
            VINDEX,
            {"fields": [{"type": "vector", "path": "vec", "numDimensions": dim, "similarity": "cosine"}]},
            kind="vectorSearch",
        )
        self._vec_dim = dim

    def vector_top(self, qvec, k):
        k = int(k)
        cur = self.coll.aggregate(
            [
                {
                    "$vectorSearch": {
                        "index": VINDEX,
                        "path": "vec",
                        "queryVector": [float(x) for x in qvec],
                        "numCandidates": min(10000, self.ef_of(k, max(k, self.EF_FACTOR * k))),
                        "limit": k,
                    }
                },
                {"$project": {"_id": 0, "id": 1}},
            ]
        )
        return [d["id"] for d in cur]

    # -- capabilities (never timed)
    def cap_bm25_params(self):
        """Try the one documented place a similarity could be set, the field mapping's `similarity` option, with k1 and b, on a probe collection; read the definition back."""
        probe = self.db.get_collection("probe_sim")
        probe.insert_one({"t": "probe"})
        stmt = {
            "mappings": {
                "dynamic": False,
                "fields": {"t": {"type": "string", "similarity": {"type": "bm25", "k1": 0.9, "b": 0.4}}},
            }
        }
        try:
            try:
                msc.create_search_index(probe, "probe", stmt)
            except Exception as e:  # noqa: BLE001
                raise NotImplementedError(
                    f"the server answered {str(e)[:260]} to the field option `similarity` with k1 and b ({OPS})"
                )
            back = (msc.search_index(probe, "probe") or {}).get("latestDefinition") or {}
            sim = (((back.get("mappings") or {}).get("fields") or {}).get("t") or {}).get("similarity")
            if not isinstance(sim, dict) or "k1" not in sim:
                raise NotImplementedError(
                    f"the definition ran but was read back with similarity {sim!r}: k1 and b are not stored ({OPS})"
                )
            return f"createSearchIndex with fields.t.similarity = {json.dumps(sim)}"
        finally:
            self.db.drop_collection("probe_sim")

    def cap_analyzer_choice(self):
        return (
            "index definition `analyzers`: a custom analyzer of a tokenizer (standard, keyword, whitespace, nGram, edgeGram, regexCaptureGroup, regexSplit, uaxUrlEmail) and token filters, "
            f"or a built-in `lucene.*` analyzer per field ({ANALYZERS}); the aligned configuration uses a custom one"
        )

    def cap_fusion(self):
        """The server's own fusion stage, tried with two `$search` inputs on the loaded index."""
        stage = {
            "$rankFusion": {
                "input": {
                    "pipelines": {
                        a: [
                            {"$search": {"index": INDEX, **self._operator({"op": "or", "terms": ["the"]})}},
                            {"$limit": 5},
                        ]
                        for a in ("a", "b")
                    }
                }
            }
        }
        try:
            list(self.coll.aggregate([stage, {"$limit": 5}]))
        except Exception as e:  # noqa: BLE001
            raise NotImplementedError(
                f"the pinned server refuses `$rankFusion`: {type(e).__name__}: {str(e)[:200]} (https://www.mongodb.com/docs/manual/reference/operator/aggregation/rankFusion/)"
            )
        return "aggregate [{$rankFusion: {input: {pipelines: {a: [$search, $limit], b: [$search, $limit]}}}}]"


te.ENGINES["mongodb_search"] = TextMongoSearch
te.STUBS.pop("mongodb_search", None)
