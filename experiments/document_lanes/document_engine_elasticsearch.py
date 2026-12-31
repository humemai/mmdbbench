"""Elasticsearch in the document lanes (D01 to D21 over OpenAlex works). A served engine: a container of the pinned image, one container per run,
the Python client `elasticsearch` over HTTP. Registered in `document_engines.py` (`ENGINES`, after `DocBase`: import `document_engines`, not this file); this file is the whole class.

What the class does, and why (the same text is in COMPARATORS.md, "Elasticsearch in the document lanes"):

  image       the pinned image `docker.elastic.co/elasticsearch/elasticsearch@sha256:ff159fe1...` (server 9.6.0, the pin of the other lanes and of the durability audit),
              single node (`discovery.type=single-node`), `xpack.security.enabled=false` and the GeoIP downloader off (harness plumbing, as in PROTOCOL.md section 7).
  memory      `--memory` = `--memory-swap` = the cell's cap. Set only the common maximum heap (`vendor_memory.jvm_heap`).
              Single-node Elasticsearch warns about possible resize pauses. See docs/methodology.md.
  index       one index `works`, one primary shard, no replica (a one-node cluster can place none), `dynamic: false` and an explicit mapping of the fields the
              queries use: `id`, `type`, `ids.doi`, `open_access.oa_status`, `topics.id` as `keyword`; `publication_year` as `integer`; `cited_by_count` as `long`.
              Every other field stays in `_source` and is returned whole by a read by key, so the document is stored as published. `abstract_inverted_index`
              is `enabled: false` (its keys are words, and a key such as `.` is not a legal field name). This is the "indexes the vendor documents for the
              registered predicates": Elasticsearch indexes by mapping, and an unmapped field is not searchable.
  load        the bulk API through the client's `parallel_bulk` helper (Elastic's documented bulk-load path), 2,000 works or 15 MiB per request, 4 threads, the
              documents sent as the parse of each published record (the server refuses a repeated key: the last value wins); refresh off during the load (`refresh_interval: -1`, the documented bulk-load setting), then one refresh,
              one force-merge into one segment and one flush before the container is stopped. The force-merge is the settle step this harness gives Elasticsearch
              on every lane (FAIRNESS.md, vendor settle steps); Elastic advises it for an index that is no longer written, and the timed cells write only a few
              thousand works onto the merged index.
  forms       one native form per workload, found in the Query DSL and the document APIs:
                D01 get-source by id (realtime GET)             D02 index API with the id
                D03 one `_bulk` call of 1,000 `index` actions    D04a `_update` with a partial `doc` (merged into the stored object, siblings kept)
                D04b `_update` with a Painless script and `params` (an array element is not reachable by a partial `doc`, which replaces an array whole);
                     `d04b_rewrite` (get, change, index) is the second form    D05 `_update` with a Painless script: append and increment in one update
                D06 `_update` with `doc` and `upsert` (one request)   D07a `_delete_by_query`   D07b delete by id
                D20 `_update_by_query` with a script    D21 index API with the id
                D08 to D11, D13 `_search`: filters in a `bool.filter` (term, range, prefix; no scoring), `sort` on doc values (`id` is a `keyword`), `size` the
                    limit of the query, `track_total_hits: false`, the values read from doc values (`docvalue_fields`, no `_source` fetch)
                D12 a `terms` aggregation on `type` with `sum` and `avg` of `cited_by_count` as sub-aggregations, `size: 0`
              The harness's own execution of a request is the clock: the request, the response and the parse of its JSON are inside it for every engine.
  refresh     no timed write asks for a refresh, except D07a and D20 (`_delete_by_query` and `_update_by_query` refresh after). The checks after the clock read by key (a realtime GET) or `mget`, and the counts refresh first, outside the clock.
  scans       none: every predicate of D08 to D19 has an index form (inverted index, doc values), so `SCAN_CELLS` is empty.
  durability  class `bounded` (the default of every write cell): `index.translog.durability=async` and `index.translog.sync_interval=1s`; the check cell at `strict`:
              `index.translog.durability=request`. Both are dynamic index settings put on the opened index and READ BACK (`GET /works/_settings?flat_settings=true`),
              and a row says what the engine returned (design 3.0 and 6.6; the loss window of 6.6 is one second, configured, not counted in the audit).
  not run     no multi-document transaction (capability `txn_rollback`: cannot, the reason is the engine's own model), no per-document expiry (capability
              `time_to_live`: cannot, the mapping `_ttl` is refused by the pinned server), text search belongs to the text lane (design 3.4). Nothing else is
              left out: every one of D01 to D21 has a form, so no cell is `not supported`.
"""

import json
import os

import re
import subprocess
import sys
import time
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import document_data as data  # noqa: E402
import document_engines as de  # noqa: E402  (a partly loaded module here: `document_engines` imports this file after it defines DocBase)
import memory_peak  # noqa: E402
import table_engines as tl  # noqa: E402
import hostjob  # noqa: E402  (after `table_engines`, which puts experiments/ on the path)
import vendor_memory  # noqa: E402
import time_limits  # noqa: E402

# server 9.6.0 by digest, the pin of the sparse and dense lanes (COMPARATORS.md)
ES_IMAGE = os.environ.get(
    "DOCLANES_ES_IMAGE",
    "docker.elastic.co/elasticsearch/elasticsearch@sha256:ff159fe107068d95a96c377267b193194875e855fd488df289be80da1e8a2d3b",
)
INDEX_WAIT_S = time_limits.INDEX_WAIT_S
INDEX = "works"
LOOKUP = "works_lookup_d16"
DATA_PATH = "/usr/share/elasticsearch/data"
BULK_CHUNK, BULK_BYTES, BULK_THREADS = 2000, 15 * 1024 * 1024, 4

MAPPING = {
    "dynamic": False,
    "properties": {
        "id": {"type": "keyword"},
        "type": {"type": "keyword"},
        "publication_year": {"type": "integer"},
        "cited_by_count": {"type": "long"},
        "ids": {"properties": {"doi": {"type": "keyword"}}},
        "referenced_works": {"type": "keyword"},
        "publication_date": {"type": "date"},
        "authorships": {
            "type": "nested",
            "properties": {"is_corresponding": {"type": "boolean"}, "countries": {"type": "keyword"}},
        },
        "primary_location": {"properties": {"source": {"properties": {"id": {"type": "keyword"}}}}},
        "open_access": {"properties": {"oa_status": {"type": "keyword"}}},
        "topics": {"properties": {"id": {"type": "keyword"}}},
        "abstract_inverted_index": {"type": "object", "enabled": False},
    },
}
LOAD_SETTINGS = {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "refresh_interval": "-1",
    "translog": {"durability": "async", "sync_interval": "1s"},
}

D04B_SCRIPT = "ctx._source.authorships[params.i].is_corresponding = params.v"
D05_SCRIPT = "ctx._source.keywords.add(params.kw); ctx._source.cited_by_count = (ctx._source.cited_by_count == null ? 0 : ctx._source.cited_by_count) + 1"


# ---------------------------------------------------------------- the requests (plain data, so a test can read them without a server)


def _search(query, sort, size, fields=("id",)):
    return {
        "query": {"bool": {"filter": query}},
        "sort": sort,
        "size": size,
        "source": False,
        "docvalue_fields": list(fields),
        "track_total_hits": False,
    }


def req_d08(t, y):
    return _search(
        [{"term": {"type": t}}, {"term": {"publication_year": y}}],
        [{"cited_by_count": "desc"}, {"id": "asc"}],
        data.LIMITS["D08"],
    )


def req_d09(lo, hi):
    return _search([{"range": {"cited_by_count": {"gte": lo, "lt": hi}}}], [{"id": "asc"}], data.LIMITS["D09"])


def req_d10(s, y):
    return _search(
        [{"term": {"open_access.oa_status": s}}, {"range": {"publication_year": {"gte": y}}}],
        [{"id": "asc"}],
        data.LIMITS["D10"],
        ("id", "open_access.oa_status", "cited_by_count"),
    )


def req_d11(t):
    return _search([{"term": {"topics.id": t}}], [{"id": "asc"}], data.LIMITS["D11"])


def req_d12():
    return {
        "size": 0,
        "track_total_hits": False,
        "aggs": {
            "t": {
                "terms": {"field": "type", "size": 1000, "order": {"_key": "asc"}},
                "aggs": {"s": {"sum": {"field": "cited_by_count"}}, "a": {"avg": {"field": "cited_by_count"}}},
            }
        },
    }


def req_d13(prefix):
    return _search([{"prefix": {"ids.doi": {"value": prefix}}}], [{"id": "asc"}], data.LIMITS["D13"])


def req_d07a(y, t, c):
    return {
        "query": {
            "bool": {
                "filter": [
                    {"term": {"type": t}},
                    {"term": {"publication_year": y}},
                    {"range": {"cited_by_count": {"gte": c}}},
                ]
            }
        },
        "refresh": True,
    }


def status_of(exc):
    """The HTTP status of an error of the client (`ApiError.meta.status`), or None; read without importing the client."""
    return getattr(getattr(exc, "meta", None), "status", None)


def one(values):
    """The one value of a doc-values field in a hit (the API returns a list), or None when the work has none."""
    return values[0] if values else None


def ids_of(resp):
    return [h["fields"]["id"][0] for h in resp["hits"]["hits"]]


def d10_rows(resp):
    out = []
    for h in resp["hits"]["hits"]:
        f = h["fields"]
        out.append(
            {
                "id": f["id"][0],
                "oa_status": one(f.get("open_access.oa_status")),
                "cited_by_count": one(f.get("cited_by_count")),
            }
        )
    return out


def d12_rows(resp):
    out = []
    for b in resp["aggregations"]["t"]["buckets"]:
        s, a = b["s"]["value"], b["a"]["value"]
        out.append(
            {
                "type": b["key"],
                "count": int(b["doc_count"]),
                "sum": int(round(s)) if s is not None else 0,
                "avg": float(a) if a is not None else None,
            }
        )
    return out


def heap_of(mem_gb):
    """The same ceiling as the text lane and the other JVM databases."""
    return vendor_memory.jvm_heap(mem_gb)


class DocElasticsearch(de.DocBase, tl.Engine):
    name = "elasticsearch"
    klass = "served"
    has_txn = False
    SCAN_CELLS = set()
    REPLACE_STMT = "PUT /works/_doc/<id> (the index API with an existing id replaces the whole document)"
    FORMS = {"D04b": ["d04b", "d04b_rewrite"]}
    FORM_NOTES = {"D20": "_update_by_query: each work is changed atomically, the set is not"}
    DESIGN_ROW = "elasticsearch"
    CLASS_SETTINGS = {
        tl.CLASS_BOUNDED: {"index.translog.durability": "async", "index.translog.sync_interval": "1s"},
        tl.CLASS_STRICT: {"index.translog.durability": "request"},
    }
    run_stats = tl.PostgresEngine.run_stats  # the container's cgroup counters (reads `self.cname`)

    def index_plan(self):
        return [
            "works: one shard, no replica, dynamic false",
            "keyword: id, type, ids.doi, open_access.oa_status, topics.id, referenced_works, primary_location.source.id",
            "date: publication_date; nested: authorships (is_corresponding boolean, countries keyword), so D15 matches one element",
            "works_lookup: a second index of `id` and `type` in `lookup` mode, the right side of the LOOKUP JOIN of D16",
            "integer: publication_year",
            "long: cited_by_count",
            "abstract_inverted_index: enabled false (kept in _source)",
            "every other field: stored in _source only",
        ]

    # ------------------------------------------------------------ the container
    def heap(self):
        return heap_of(self.mem_gb)

    def _client(self, port):
        from elasticsearch import Elasticsearch

        # no retries: a retried request would hide a failure inside the clock
        return Elasticsearch(f"http://127.0.0.1:{port}", request_timeout=600, max_retries=0, retry_on_timeout=False)

    def _start(self, volume):
        cname = f"tl-es-{uuid.uuid4().hex[:10]}"
        heap = self.heap()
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
            *hostjob.container_cpu_flags(self.cpus),
            *tl.memory_flags(tl.docker_memory(self.mem_gb)),
            "-e",
            "discovery.type=single-node",
            *(a for k, v in time_limits.ELASTIC_SERVER_ENV.items() for a in ("-e", f"{k}={v}")),
            "-e",
            "xpack.security.enabled=false",
            "-e",
            "ingest.geoip.downloader.enabled=false",
            "-e",
            f"ES_JAVA_OPTS=-Xmx{heap}",
            "-v",
            f"{volume}:{DATA_PATH}",
            "-p",
            "127.0.0.1::9200",
            ES_IMAGE,
        ]
        r = subprocess.run(args, capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError("docker run failed: " + r.stderr.strip()[:300])
        self.cname = cname
        port = int(tl._sh("docker", "port", cname, "9200/tcp").stdout.split(":")[-1].strip())
        es = self._client(port)
        deadline = time.time() + 600
        while True:
            try:
                es.cluster.health(wait_for_status="yellow", timeout="5s")
                break
            except Exception:
                if time.time() > deadline:
                    raise RuntimeError(
                        "elasticsearch did not start: "
                        + tl._sh("docker", "logs", "--tail", "5", cname, check=False).stderr[-300:]
                    )
                time.sleep(1)
        self.port, self.es, self.cx = port, es, es
        self.jvm_settings = vendor_memory.elasticsearch_heap(es, cname, heap)
        return es

    def _stop_container(self):
        """A clean stop (the engine flushes), then removal; harmless when no container was started."""
        if getattr(self, "cname", None):
            tl._sh("docker", "stop", "-t", "120", self.cname, check=False)
            tl.remove_container(self.cname, check=False)

    # ------------------------------------------------------------ load and open
    def load(self, data_dir, store):
        from elasticsearch import helpers

        os.makedirs(store, exist_ok=True)
        vol = f"tl_es_golden_{uuid.uuid4().hex[:8]}"
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, vol)
        t0 = time.time()
        memory_peak.stage("data")
        es = None
        try:
            es = self._start(vol)
            es.indices.create(index=INDEX, settings=LOAD_SETTINGS, mappings=MAPPING)
            n = 0

            def actions():
                for i, d, _ in data.iter_docs(self.load_files(data_dir)):
                    # The server rejects a JSON object with a repeated key (strict duplicate detection), and OpenAlex records have them in
                    # `abstract_inverted_index` (9 of the first 20,000 works of the small size). The work is sent as the parse of the record, in which the
                    # last value of a repeated key wins, as in Python, PostgreSQL `jsonb` and the oracle.
                    yield {
                        "_index": INDEX,
                        "_id": i,
                        "_source": json.dumps(d, ensure_ascii=False, separators=(",", ":")),
                    }

            try:
                for ok, item in helpers.parallel_bulk(
                    es,
                    actions(),
                    thread_count=BULK_THREADS,
                    chunk_size=BULK_CHUNK,
                    max_chunk_bytes=BULK_BYTES,
                    request_timeout=600,
                ):
                    if not ok:
                        raise RuntimeError(f"bulk item failed: {item}")
                    n += 1
            except Exception as e:
                if getattr(e, "errors", None):  # the client's BulkIndexError: say what the server refused
                    raise RuntimeError(f"{e} first: " + json.dumps(e.errors[0], default=str)[:600])
                raise
            memory_peak.stage("index")  # the segment merge
            es.indices.put_settings(index=INDEX, settings={"refresh_interval": None})
            es.indices.refresh(index=INDEX)
            es.options(request_timeout=INDEX_WAIT_S).indices.forcemerge(index=INDEX, max_num_segments=1)
            es.indices.flush(index=INDEX)
            memory_peak.stage("index")
            es.indices.create(
                index=LOOKUP,
                settings={"index.mode": "lookup", "number_of_replicas": 0},
                mappings={"dynamic": False, "properties": {"id": {"type": "keyword"}, "type": {"type": "keyword"}}},
            )
            copied = es.options(request_timeout=INDEX_WAIT_S).reindex(
                source={"index": INDEX, "_source": ["id", "type"]}, dest={"index": LOOKUP}, refresh=True
            )
            if copied.get("failures") or int(memory_peak.aside("check", lambda: es.count(index=LOOKUP))["count"]) != n:
                raise SystemExit(
                    f"the lookup index of D16 did not take all {n} works: {str(copied.get('failures'))[:300]}"
                )
            es.options(request_timeout=INDEX_WAIT_S).indices.forcemerge(index=LOOKUP, max_num_segments=1)
            es.indices.flush(index=LOOKUP)
            memory_peak.stage("check")
            stored = int(es.count(index=INDEX)["count"])
            if stored != n:
                raise SystemExit(f"stored {stored} of {n} works, the load lost records")
            size = int(
                es.indices.stats(index=f"{INDEX},{LOOKUP}", metric="store")["_all"]["primaries"]["store"][
                    "size_in_bytes"
                ]
            )
        finally:  # a failed load must not leave its container running
            self.es = None
            try:
                if es is not None:
                    es.close()
            finally:
                self._stop_container()
        with open(os.path.join(store, "store.json"), "w") as fh:
            json.dump({"volume": vol, "image": ES_IMAGE}, fh)
        return {
            "build_s": time.time() - t0,
            "rows": {"works": n},
            "volume": vol,
            "store_apparent_bytes": size,
            "indexes": self.index_plan(),
            "ingest_path": f"`parallel_bulk` helper (the `_bulk` API), {BULK_THREADS} threads, {BULK_CHUNK} works or 15 MiB per request, refresh off during the load, then refresh, force-merge to one segment and flush",
        }

    def open(self, store, run_dir, writable):
        vol = json.load(open(os.path.join(store, "store.json")))["volume"]
        self.run_vol = f"tl_es_run_{uuid.uuid4().hex[:10]}"
        tl._sh("docker", "volume", "create", "--label", tl.RUN_LABEL, self.run_vol)
        r = tl.copy_volume(vol, self.run_vol, ES_IMAGE, self.mem_gb, user="root")
        self.clone_checked(r)
        es = self._start(self.run_vol)
        health = es.options(request_timeout=time_limits.INDEX_WAIT_S + 30).cluster.health(
            index=f"{INDEX},{LOOKUP}", wait_for_status="green", timeout=f"{time_limits.INDEX_WAIT_S}s"
        )
        if health["timed_out"]:
            raise RuntimeError(
                f"Elasticsearch did not become green in {time_limits.INDEX_WAIT_S} s: {health['status']}"
            )
        # the class of the cell, set explicitly on the open index and read back by `settings()` (design 3.0)
        es.indices.put_settings(index=INDEX, settings=dict(self.CLASS_SETTINGS[self.durability]))

    def client_connect(self, writes):
        self.es = self.cx = self._client(self.port)

    def client_close(self):
        self.es.close()

    def is_conflict(self, exc):
        return type(exc).__name__ == "ConflictError"  # HTTP 409, a version conflict of an update

    def close(self):
        try:
            if getattr(self, "es", None):
                self.es.close()
        finally:
            self.es = self.cx = None
            if getattr(self, "cname", None):
                tl.remove_container(self.cname, check=False)
            if getattr(self, "run_vol", None):
                tl._sh("docker", "volume", "rm", "-f", self.run_vol, check=False)

    def version(self):
        return "elasticsearch " + self.es.info()["version"]["number"] + " image " + ES_IMAGE.split("@")[-1][:19]

    def settings(self):
        s = self.es.indices.get_settings(index=INDEX, flat_settings=True, include_defaults=True)[INDEX]
        flat = {**s.get("defaults", {}), **s.get("settings", {})}
        out = {
            k: flat.get(k)
            for k in (
                "index.translog.durability",
                "index.translog.sync_interval",
                "index.number_of_shards",
                "index.number_of_replicas",
                "index.refresh_interval",
            )
        }
        out["index.refresh_interval"] = out["index.refresh_interval"] or "1s (default)"
        out.update(self.jvm_settings)
        out["allocated_processors"] = next(iter(self.es.nodes.info(node_id="_local", metric="os")["nodes"].values()))[
            "os"
        ]["allocated_processors"]
        out["heap_requested"] = self.heap()
        return out

    def is_syntax_error(self, exc):
        """A request the server could not parse or compile (HTTP 400 of a parse, argument, script or query error), as `cannot express`; a rejected document is an error."""
        if status_of(exc) != 400:
            return False
        kind = str(getattr(exc, "error", "")) + " " + str(getattr(exc, "body", ""))
        return bool(
            re.search(
                r"\b(parsing_exception|x_content_parse_exception|illegal_argument_exception|script_exception|query_shard_exception)\b",
                kind,
            )
        )

    # ------------------------------------------------------------ helpers the checks use
    def present_ids(self, ids):
        out = []
        for i in range(0, len(ids), de.IDS_CHUNK):
            part = ids[i : i + de.IDS_CHUNK]
            out += [d["_id"] for d in self.es.mget(index=INDEX, ids=part, source=False)["docs"] if d.get("found")]
        return out

    def count(self):
        self.es.indices.refresh(index=INDEX)  # outside the clock: the counts are read by the checks
        return int(self.es.count(index=INDEX)["count"])

    def _search(self, req):
        return self.es.search(index=INDEX, **req)

    # ------------------------------------------------------------ D01 to D07
    def d01(self, key):
        try:
            return self.es.get_source(index=INDEX, id=key).body
        except Exception as e:
            if status_of(e) == 404:
                return None
            raise

    def d02(self, doc):
        self.es.index(index=INDEX, id=doc["id"], document=doc)

    def d03(self, docs):
        ops = []
        for d in docs:
            ops.append({"index": {"_id": d["id"]}})
            ops.append(d)
        r = self.es.bulk(index=INDEX, operations=ops)
        if r["errors"]:
            bad = next(x for x in r["items"] if next(iter(x.values())).get("error"))
            raise RuntimeError("bulk item failed: " + json.dumps(bad)[:300])

    def d04a(self, key, status, cbc):
        self.es.update(index=INDEX, id=key, doc={"open_access": {"oa_status": status}, "cited_by_count": cbc})

    def d04b(self, key, i, value):
        self.es.update(
            index=INDEX, id=key, script={"lang": "painless", "source": D04B_SCRIPT, "params": {"i": int(i), "v": value}}
        )

    def d04b_rewrite(self, key, i, value):
        # no transactions: the write names the version that was read, and the server refuses it (409) if the work changed since
        r = self.es.get(index=INDEX, id=key)
        d = r["_source"]
        d["authorships"][int(i)]["is_corresponding"] = value
        self.es.index(index=INDEX, id=key, document=d, if_seq_no=r["_seq_no"], if_primary_term=r["_primary_term"])

    def d05(self, key, keyword):
        self.es.update(
            index=INDEX, id=key, script={"lang": "painless", "source": D05_SCRIPT, "params": {"kw": keyword}}
        )

    def d06(self, key, cbc, t):
        self.es.update(
            index=INDEX,
            id=key,
            doc={"cited_by_count": cbc, "type": t},
            upsert={"id": key, "cited_by_count": cbc, "type": t},
        )

    def prep_d07a(self, y, t, c):
        """A refresh before the clock: `_delete_by_query` searches the last refreshed view, so a write that is not refreshed yet (an earlier write of the same copy) gives a
        version conflict (409), or is missed. Inside a timed D07a cell every delete already refreshes, so this changes nothing there."""
        self.es.indices.refresh(index=INDEX)
        return (y, t, c)

    def d07a(self, y, t, c):
        return int(self.es.delete_by_query(index=INDEX, **req_d07a(y, t, c))["deleted"])

    def d07b(self, key):
        try:
            return 1 if self.es.delete(index=INDEX, id=key)["result"] == "deleted" else 0
        except Exception as e:
            if status_of(e) == 404:
                return 0
            raise

    def prep_d20(self, y, t, c, status):
        self.es.indices.refresh(index=INDEX)  # as D07a: `_update_by_query` searches the last refreshed view
        return (y, t, c, status)

    def d20(self, y, t, c, status):
        script = {"source": "ctx._source.open_access.oa_status = params.s", "params": {"s": status}}
        r = self.es.update_by_query(index=INDEX, script=script, **req_d07a(y, t, c))  # refresh after, as D07a
        return int(r["total"])

    def d21(self, key, doc):
        self.es.index(index=INDEX, id=key, document=doc)

    def replace_doc(self, key, doc):
        self.es.index(index=INDEX, id=key, document=doc)

    # ------------------------------------------------------------ D08 to D19
    def d08(self, t, y):
        return ids_of(self._search(req_d08(t, y)))

    def d09(self, lo, hi):
        return ids_of(self._search(req_d09(lo, hi)))

    def d10(self, s, y):
        return d10_rows(self._search(req_d10(s, y)))

    def d11(self, t):
        return ids_of(self._search(req_d11(t)))

    def d12(self):
        return d12_rows(self._search(req_d12()))

    def d13(self, prefix):
        return ids_of(self._search(req_d13(prefix)))

    # ------------------------------------------------------------ D14 to D18: ES|QL, and a top_hits aggregation for D15

    def _esql(self, query, *params):
        r = self.es.esql.query(query=query, params=list(params), format="json")
        names = [c["name"] for c in r["columns"]]
        return [dict(zip(names, row)) for row in r["values"]]

    def d14(self):
        return [
            {"topic": r["topics.id"], "works": r["works"], "citations": r["citations"]}
            for r in self._esql(
                f"FROM {INDEX} | MV_EXPAND topics.id | WHERE topics.id IS NOT NULL "
                "| STATS works = COUNT(*), citations = SUM(cited_by_count) BY topics.id | SORT works DESC, topics.id ASC | LIMIT 20"
            )
        ]

    def d15(self, country):
        both = [{"term": {"authorships.is_corresponding": True}}, {"term": {"authorships.countries": country}}]
        nested = {"nested": {"path": "authorships", "query": {"bool": {"filter": both}}}}
        return ids_of(self._search(_search([nested], [{"id": "asc"}], data.LIMITS["D15"])))

    def d16(self, year):
        return self._esql(
            f"FROM {INDEX} | WHERE publication_year == ? | MV_EXPAND referenced_works | WHERE referenced_works IS NOT NULL "
            f"| STATS BY referenced_works | RENAME referenced_works AS id | LOOKUP JOIN {LOOKUP} ON id | WHERE type IS NOT NULL "
            "| STATS count = COUNT(*) BY type | SORT count DESC, type ASC | LIMIT 10000",
            year,
        )

    def d17(self):
        # two STATS, so the count of distinct sources is exact (COUNT_DISTINCT and the cardinality aggregation are estimates)
        return self._esql(
            f"FROM {INDEX} | WHERE primary_location.source.id IS NOT NULL | STATS BY type, primary_location.source.id "
            "| STATS sources = COUNT(*) BY type | SORT sources DESC, type ASC | LIMIT 10000"
        )

    def d18(self, lo, hi):
        return [
            {"month": r["month"][:7], "type": r["type"], "count": r["count"]}
            for r in self._esql(
                f"FROM {INDEX} | WHERE publication_date >= TO_DATETIME(?) AND publication_date < TO_DATETIME(?) "
                "| EVAL month = DATE_TRUNC(1 month, publication_date) | STATS count = COUNT(*) BY month, type "
                "| SORT month ASC, count DESC, type ASC | LIMIT 10000",
                lo,
                hi,
            )
        ]

    def d19(self, s, y):
        query = [{"term": {"open_access.oa_status": s}}, {"range": {"publication_year": {"gte": y}}}]
        return self.es.count(index=INDEX, query={"bool": {"filter": query}})["count"]

    # ------------------------------------------------------------ capabilities (design 3.3 and 3.4: works or cannot with the statement, never timed)
    def cap_txn_rollback(self, doc):
        raise NotImplementedError(
            "no multi-document transaction: the document is the unit of atomicity (the index, update and delete APIs are atomic per document; "
            "a `_bulk` request is a batch of independent actions with no rollback)"
        )

    def cap_nested_distinct(self, doc):
        r = self.es.search(
            index=INDEX,
            size=0,
            track_total_hits=False,
            aggs={"d": {"terms": {"field": "open_access.oa_status", "size": 1000}}},
        )
        if not r["aggregations"]["d"]["buckets"]:
            raise RuntimeError("no value")
        return "POST /works/_search {size: 0, aggs: {d: {terms: {field: open_access.oa_status, size: 1000}}}}"

    def cap_join_like(self, doc):
        """ES|QL `LOOKUP JOIN` against an index in `lookup` mode (a second index of the same works' ids), the documented join of the pinned release."""
        lk = "works_lookup"
        self.es.indices.delete(index=lk, ignore_unavailable=True)
        self.es.indices.create(
            index=lk,
            settings={"index.mode": "lookup"},
            mappings={"properties": {"id": {"type": "keyword"}, "lk": {"type": "keyword"}}},
        )
        self.es.index(index=lk, id=doc["id"], document={"id": doc["id"], "lk": "x"}, refresh="true")
        q = f'FROM {INDEX} | WHERE id == "{doc["id"]}" | LOOKUP JOIN {lk} ON id | KEEP id, lk'
        try:
            r = self.es.esql.query(query=q, format="json")
            rows = r["values"]
            if not rows or rows[0][1] != "x":
                raise RuntimeError(f"the lookup returned {rows}")
        finally:
            self.es.indices.delete(index=lk, ignore_unavailable=True)
        return "ES|QL: FROM works | WHERE id == <id> | LOOKUP JOIN works_lookup ON id (an index with index.mode=lookup)"

    def cap_time_to_live(self, doc):
        probe = "ttl_probe"
        self.es.indices.delete(index=probe, ignore_unavailable=True)
        try:
            self.es.indices.create(index=probe, mappings={"_ttl": {"enabled": True, "default": "1m"}})
        except Exception as e:
            if status_of(e) != 400:
                raise
            err = e.body.get("error", {}) if isinstance(getattr(e, "body", None), dict) else {}
            why = f"{err.get('type', getattr(e, 'error', ''))}: {(err.get('root_cause') or [{}])[0].get('reason', err.get('reason', ''))}"
            raise NotImplementedError(
                f"no per-document expiry: the pinned server refuses the `_ttl` mapping ({why[:160]}; "
                "expiry of data is by index, with index lifecycle management or a data stream lifecycle, or by a scheduled delete-by-query of the user)"
            )
        finally:
            self.es.indices.delete(index=probe, ignore_unavailable=True)
        raise RuntimeError("the `_ttl` mapping was accepted: expiry would have to be exercised with a wait")
