"""The Elasticsearch class of the document lanes, without a server and without the `elasticsearch` package (the requests are plain data and the class is run
against a recording fake). The container-backed run is the smoke (`document_cli.py smoke --backends elasticsearch`), done by hand and by the lane's own kit."""

import os
import re
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
DL = os.path.join(HERE, "document_lanes")
for p_ in (DL, os.path.join(HERE, "table_lanes"), HERE):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import bounded_class as bc  # noqa: E402
import document_cells as dc  # noqa: E402
import document_data as data  # noqa: E402
import document_engines as de  # noqa: E402
import document_engine_elasticsearch as ees  # noqa: E402

TEXT = lambda *p: open(os.path.join(HERE, *p), encoding="utf-8").read()  # noqa: E731


class ApiError(Exception):
    def __init__(self, status, body=""):
        super().__init__(f"{status} {body}")
        self.meta = type("M", (), {"status": status})()
        self.body = body


class Resp(dict):
    @property
    def body(self):
        return dict(self)


class FakeES:
    """Records the calls of the class; answers what the test puts in `self.out`."""

    def __init__(self, **out):
        self.calls, self.out = [], out
        self.indices = self
        self.nodes = self

    def _rec(self, name, **kw):
        self.calls.append((name, kw))
        v = self.out.get(name)
        if isinstance(v, Exception):
            raise v
        return v

    def get_source(self, **kw):
        return Resp(self._rec("get_source", **kw))

    def index(self, **kw):
        return self._rec("index", **kw)

    def bulk(self, **kw):
        return self._rec("bulk", **kw)

    def update(self, **kw):
        return self._rec("update", **kw)

    def delete(self, **kw):
        return self._rec("delete", **kw)

    def delete_by_query(self, **kw):
        return self._rec("delete_by_query", **kw)

    def search(self, **kw):
        return self._rec("search", **kw)

    def mget(self, **kw):
        return self._rec("mget", **kw)

    def count(self, **kw):
        return self._rec("count", **kw)

    def refresh(self, **kw):
        return self._rec("refresh", **kw)

    def create(self, **kw):
        return self._rec("create", **kw)


def eng(**out):
    e = ees.DocElasticsearch(cpus="0", mem_gb=4)
    e.es = FakeES(**out)
    return e


# ---------------------------------------------------------------- registration


def test_registered_as_a_real_engine_not_a_stub():
    assert de.ENGINES["elasticsearch"] is ees.DocElasticsearch and "elasticsearch" not in de.STUBS
    assert ees.DocElasticsearch.klass == "served" and not getattr(ees.DocElasticsearch, "STUB", False)


def test_the_check_cell_and_the_settings_of_6_6():
    cs = dc.cell_list(["elasticsearch"], "openalex_small")
    assert {c["durability_class"] for c in cs} == {"-", "bounded", "strict"}
    assert [c["workload"] for c in cs if c["durability_class"] == "strict"] == ["D02"]
    assert not [c for c in dc.cell_list(["elasticsearch"], "openalex_large") if c["durability_class"] == "strict"]
    b, s = ees.DocElasticsearch(), ees.DocElasticsearch(durability="strict")
    assert b.durability == "bounded" and b.expected_settings() == {
        "index.translog.durability": "async",
        "index.translog.sync_interval": "1s",
    }
    assert s.expected_settings() == {"index.translog.durability": "request"}
    row = bc.row_of("elasticsearch")
    assert (
        "index.translog.durability=async" in row["bounded"]
        and "index.translog.sync_interval=1s" in row["bounded"]
        and "index.translog.durability=request" in row["strict"]
    )
    assert ees.DocElasticsearch.has_check_cell() and ees.DocElasticsearch.durability_flag(b) is None


def test_every_workload_has_a_form_and_no_cell_is_a_scan():
    e = ees.DocElasticsearch()
    assert not e.SCAN_CELLS
    for wl in dc.OLTP_READ + dc.OLTP_WRITE + dc.OLAP:
        for f in dc.forms_of(e, wl):
            assert hasattr(e, f), (wl, f)


def test_the_image_is_the_pin_of_the_other_lanes():
    other = TEXT("text_search_lane", "text_search_engines.py")
    digest = re.search(r"elasticsearch@sha256:([0-9a-f]{64})", other).group(1)
    assert ees.ES_IMAGE.endswith("@sha256:" + digest) or os.environ.get("DOCLANES_ES_IMAGE")
    assert f"sha256:{digest[:8]}" in TEXT("COMPARATORS.md")


def test_elasticsearch_launcher_leaves_initial_heap_unset(monkeypatch, tmp_path):

    def inspect_popen(args, **kwargs):
        assert kwargs["env"]["ES_JAVA_OPTS"] == "-Xmx12g" and "-Epath.data=data-folder" in args
        raise RuntimeError("checked the launch")

    monkeypatch.setattr(ees.elastic_server.one_container, "inside", lambda: True)
    monkeypatch.setattr(ees.elastic_server.shutil, "copytree", lambda *a, **k: None)
    monkeypatch.setattr(ees.elastic_server.tempfile, "mkdtemp", lambda **k: str(tmp_path))
    monkeypatch.setattr(ees.elastic_server.subprocess, "Popen", inspect_popen)
    with pytest.raises(RuntimeError, match="checked the launch"):
        ees.DocElasticsearch(cpus="0", mem_gb=24)._start("data-folder")


def test_the_heap_uses_the_common_ceiling():
    assert [ees.heap_of(g) for g in (4, 24, 64)] == ["2g", "12g", "26g"]


# ---------------------------------------------------------------- the requests


def test_mapping_indexes_the_queried_fields_and_keeps_the_rest_in_source():
    m = ees.MAPPING
    assert m["dynamic"] is False
    pr = m["properties"]
    assert (
        pr["id"]["type"] == "keyword"
        and pr["type"]["type"] == "keyword"
        and pr["cited_by_count"]["type"] == "long"
        and pr["publication_year"]["type"] == "integer"
    )
    assert (
        pr["ids"]["properties"]["doi"]["type"] == "keyword"
        and pr["open_access"]["properties"]["oa_status"]["type"] == "keyword"
        and pr["topics"]["properties"]["id"]["type"] == "keyword"
    )
    assert pr["abstract_inverted_index"]["enabled"] is False
    assert ees.LOAD_SETTINGS["number_of_shards"] == 1 and ees.LOAD_SETTINGS["number_of_replicas"] == 0


def test_the_read_requests_filter_sort_by_a_total_order_and_cap_at_the_limit_of_the_query():
    r = ees.req_d08("article", 2020)
    assert r["query"]["bool"]["filter"] == [{"term": {"type": "article"}}, {"term": {"publication_year": 2020}}]
    assert (
        r["sort"] == [{"cited_by_count": "desc"}, {"id": "asc"}]
        and r["size"] == 20
        and r["track_total_hits"] is False
        and r["source"] is False
    )
    r = ees.req_d09(5, 9)
    assert (
        r["query"]["bool"]["filter"] == [{"range": {"cited_by_count": {"gte": 5, "lt": 9}}}]
        and r["sort"] == [{"id": "asc"}]
        and r["size"] == 100
    )
    r = ees.req_d10("gold", 2019)
    assert {"range": {"publication_year": {"gte": 2019}}} in r["query"]["bool"]["filter"] and r["docvalue_fields"] == [
        "id",
        "open_access.oa_status",
        "cited_by_count",
    ]
    assert ees.req_d11("T1")["query"]["bool"]["filter"] == [{"term": {"topics.id": "T1"}}]
    assert ees.req_d13("https://doi.org/10.1016/")["query"]["bool"]["filter"] == [
        {"prefix": {"ids.doi": {"value": "https://doi.org/10.1016/"}}}
    ]
    a = ees.req_d12()
    assert (
        a["size"] == 0
        and a["aggs"]["t"]["terms"]["field"] == "type"
        and a["aggs"]["t"]["terms"]["order"] == {"_key": "asc"}
        and set(a["aggs"]["t"]["aggs"]) == {"s", "a"}
    )
    assert [
        ees.req_d08("a", 1)["size"],
        ees.req_d10("a", 1)["size"],
        ees.req_d11("a")["size"],
        ees.req_d13("a")["size"],
    ] == [data.LIMITS[k] for k in ("D08", "D10", "D11", "D13")]


def test_responses_are_read_as_the_oracle_shapes_them():
    hits = {"hits": {"hits": [{"fields": {"id": ["W1"]}}, {"fields": {"id": ["W2"]}}]}}
    assert ees.ids_of(hits) == ["W1", "W2"]
    r = {
        "hits": {
            "hits": [
                {"fields": {"id": ["W1"], "open_access.oa_status": ["gold"], "cited_by_count": [3]}},
                {"fields": {"id": ["W2"], "open_access.oa_status": ["gold"]}},
            ]
        }
    }
    assert ees.d10_rows(r) == [
        {"id": "W1", "oa_status": "gold", "cited_by_count": 3},
        {"id": "W2", "oa_status": "gold", "cited_by_count": None},
    ]
    assert data.equal(
        ees.d10_rows(r), [{"id": "W1", "oa_status": "gold", "cited_by_count": 3}, {"id": "W2", "oa_status": "gold"}]
    )
    agg = {
        "aggregations": {
            "t": {"buckets": [{"key": "article", "doc_count": 4, "s": {"value": 10.0}, "a": {"value": 2.5}}]}
        }
    }
    assert data.equal(ees.d12_rows(agg), [{"type": "article", "count": 4, "sum": 10, "avg": 2.5}])


# ---------------------------------------------------------------- the writes, against a recording fake


def test_reads_and_writes_use_the_native_forms():
    e = eng(
        get_source={"id": "W1"},
        delete_by_query={"deleted": 12},
        delete={"result": "deleted"},
        bulk={"errors": False, "items": []},
    )
    assert e.d01("W1") == {"id": "W1"}
    e.d02({"id": "W2", "x": 1})
    e.d04a("W3", "gold", 7)
    e.d04b("W4", 0, True)
    e.d05("W5", {"id": "k"})
    e.d06("W6", 3, "article")
    assert e.d07a(2020, "article", 5) == 12 and e.d07b("W7") == 1
    e.d03([{"id": "A"}, {"id": "B"}])
    by = {n: kw for n, kw in e.es.calls}
    assert by["index"] == {"index": "works", "id": "W2", "document": {"id": "W2", "x": 1}}
    ups = [kw for n, kw in e.es.calls if n == "update"]
    assert ups[0]["doc"] == {
        "open_access": {"oa_status": "gold"},
        "cited_by_count": 7,
    }  # a partial doc: siblings are merged, not replaced
    assert (
        ups[1]["script"]["params"] == {"i": 0, "v": True} and "authorships[params.i]" in ups[1]["script"]["source"]
    )  # parameters, so one compiled script serves every call
    assert (
        ups[2]["script"]["params"] == {"kw": {"id": "k"}}
        and "keywords.add" in ups[2]["script"]["source"]
        and "cited_by_count" in ups[2]["script"]["source"]
    )
    assert ups[3]["doc"] == {"cited_by_count": 3, "type": "article"} and ups[3]["upsert"] == {
        "id": "W6",
        "cited_by_count": 3,
        "type": "article",
    }
    assert by["delete_by_query"]["refresh"] is True and by["bulk"]["operations"] == [
        {"index": {"_id": "A"}},
        {"id": "A"},
        {"index": {"_id": "B"}},
        {"id": "B"},
    ]
    assert not [n for n, _ in e.es.calls if n == "refresh"]  # no timed write asks for a refresh


def test_missing_documents_are_none_and_zero_and_other_errors_are_raised():
    e = eng(get_source=ApiError(404), delete=ApiError(404))
    assert e.d01("W1") is None and e.d07b("W1") == 0
    e = eng(get_source=ApiError(500), delete=ApiError(503))
    with pytest.raises(ApiError):
        e.d01("W1")
    with pytest.raises(ApiError):
        e.d07b("W1")


def test_a_failed_bulk_item_is_an_error_not_a_pass():
    e = eng(
        bulk={
            "errors": True,
            "items": [
                {"index": {"_id": "A", "status": 201}},
                {"index": {"_id": "B", "status": 400, "error": {"type": "mapper_parsing_exception"}}},
            ],
        }
    )
    with pytest.raises(RuntimeError, match="mapper_parsing_exception"):
        e.d03([{"id": "A"}, {"id": "B"}])


def test_checks_use_realtime_reads_and_refresh_before_a_count():
    e = eng(mget={"docs": [{"_id": "W1", "found": True}, {"_id": "W2", "found": False}]}, count={"count": 5})
    assert e.present_ids(["W1", "W2"]) == ["W1"]
    assert e.count() == 5 and [n for n, _ in e.es.calls][-2:] == ["refresh", "count"]


def test_a_rejected_request_is_cannot_express_and_a_rejected_document_is_an_error():
    e = ees.DocElasticsearch()
    assert e.is_syntax_error(ApiError(400, "{'error': {'type': 'script_exception'}}"))
    assert not e.is_syntax_error(
        ApiError(400, "{'error': {'type': 'mapper_parsing_exception'}}")
    ) and not e.is_syntax_error(ApiError(500, "script_exception"))


def test_capabilities_say_what_the_engine_is():
    e = eng(search={"aggregations": {"d": {"buckets": [{"key": "gold"}]}}})
    with pytest.raises(NotImplementedError, match="no multi-document transaction"):
        e.cap_txn_rollback({})
    assert "terms" in e.cap_nested_distinct({})
    caps = dc.capability_rows(
        eng(
            create=ApiError(400, "unknown parameter [_ttl]"),
            search={"aggregations": {"d": {"buckets": [{"key": "gold"}]}}},
        ),
        {"id": "W1", "title": "t"},
    )
    assert (
        caps["txn_rollback"]["status"] == "cannot"
        and caps["time_to_live"]["status"] == "cannot"
        and "_ttl" in caps["time_to_live"]["error"]
    )
    assert caps["text_search"]["status"] == "cannot" and "text lane" in caps["text_search"]["error"]


def test_the_class_docstring_and_the_comparators_page_name_the_settings():
    doc = ees.__doc__
    for w in (
        "index.translog.durability=async",
        "index.translog.sync_interval=1s",
        "index.translog.durability=request",
        "parallel_bulk",
        "dynamic: false",
        "force-merge",
    ):
        assert w in doc, w
    page = TEXT("COMPARATORS.md")
    section = page.split("\n## Elasticsearch in the document lanes")[1]
    assert (
        "index.translog.durability=async" in section
        and "index.translog.durability=request" in section
        and "\u2014" not in section
    )


def test_the_delete_by_filter_refreshes_before_the_clock():
    """`_delete_by_query` searches the last refreshed view, so an earlier unrefreshed write of the same copy gave a 409 in the adapter smoke."""
    e = eng(refresh={})
    assert e.prepare("D07a", (2020, "article", 5)) == (2020, "article", 5)
    assert e.es.calls == [("refresh", {"index": "works"})]


def test_the_d04b_rewrite_names_the_version_it_read():
    es = FakeES(get={"_source": {"authorships": [{}]}, "_seq_no": 7, "_primary_term": 2})
    es.get = lambda **kw: es._rec("get", **kw)
    e = ees.DocElasticsearch()
    e.es = es
    e.d04b_rewrite("W1", 0, True)
    name, kw = es.calls[-1]
    assert name == "index" and (kw["if_seq_no"], kw["if_primary_term"]) == (7, 2)
    assert kw["document"] == {"authorships": [{"is_corresponding": True}]}
