"""The limits of the large size (#174): 4 hours for a load and for a whole cell, equal for every lane and engine, set before any large row exists."""

import importlib
from pathlib import Path

import pytest

from table_lanes import table_core as core

HERE = Path(__file__).parent


def test_a_small_step_has_1_hour_a_large_one_4_hours_and_a_query_keeps_its_cap(monkeypatch):
    monkeypatch.delenv(
        core.CELL_LIMIT_ENV, raising=False
    )  # an override (e.g. a test run at 2 s) would replace the default
    assert core.LOAD_CAP_S_BY_SIZE == {"small": 3600, "large": 14400}
    assert core.CELL_LIMIT_S_BY_SIZE == {"small": 3600, "large": 14400}
    assert core.load_cap_s("tpch_large") == 14400 and core.cell_limit_s("beir_hotpotqa_large") == 14400
    assert core.load_cap_s("tpch_small") == 3600 and core.CAP_S == 300


@pytest.mark.parametrize(
    "lane, module, name",
    [
        ("table_lanes", "table_engine_surrealdb", "INDEX_WAIT_S"),
        ("document_lanes", "document_engine_surrealdb", "INDEX_BUILD_WAIT_S"),
        ("document_lanes", "document_engine_elasticsearch", "INDEX_WAIT_S"),
        ("graph_lanes", "graph_engine_bolt", "GraphNeo4j.INDEX_WAIT_S"),
        ("graph_lanes", "graph_engine_arcadedb", "ArcadeGraphBase.wait_s"),
        ("text_search_lane", "text_search_engines", "TextNeo4j.INDEX_WAIT_S"),
        ("cross_model_lane", "cross_model_engines", "cm_composed.QdrantVectors.INDEX_WAIT_S"),
    ],
)
def test_an_adapter_does_not_give_up_on_an_index_before_the_load_limit(monkeypatch, lane, module, name):
    """A shorter wait inside an adapter would end a large load as an engine error while it still has time (#1267)."""
    for folder in ("table_lanes", lane):
        monkeypatch.syspath_prepend(str(HERE / folder))
    importlib.import_module("table_engines")  # it imports the SurrealDB adapter itself, so it has to come first
    value = importlib.import_module(module)
    for part in name.split("."):
        value = getattr(value, part)
    assert value > max(core.LOAD_CAP_S_BY_SIZE.values()) + core.CAP_GRACE_S


def test_the_waits_of_the_shared_clients_come_from_the_same_file(monkeypatch):
    """The search index of MongoDB, one request of an ArcadeDB server, and the merge of Elasticsearch are waits inside a load too (#1267)."""
    import inspect

    import time_limits

    monkeypatch.syspath_prepend(str(HERE / "table_lanes"))
    importlib.import_module("table_engines")
    mongo = importlib.import_module("mongo_search_common")
    assert inspect.signature(mongo.wait_queryable).parameters["seconds"].default == time_limits.INDEX_WAIT_S
    seen = {}

    class Session:
        def request(self, *a, timeout, **k):
            seen["timeout"] = timeout
            return type("R", (), {"status_code": 200, "content": b"", "headers": {}})()

    server = importlib.import_module("arcadedb_server").ArcadeServerEngine.__new__(
        importlib.import_module("arcadedb_server").ArcadeServerEngine
    )
    server.sess, server.url_, server.sid = Session(), "http://x", None
    server._http("/", {})
    assert seen["timeout"] == time_limits.INDEX_WAIT_S
    for rel in ("text_search_lane/text_search_engines.py", "document_lanes/document_engine_elasticsearch.py"):
        lines = [x for x in (HERE / rel).read_text().splitlines() if ".forcemerge(" in x]
        assert lines and all("INDEX_WAIT_S" in x for x in lines), rel


@pytest.mark.parametrize("profile, limit", [("small", 3600), ("large", 14400)])
def test_the_wait_for_a_graph_view_follows_its_size(monkeypatch, tmp_path, profile, limit):
    """An untimed check opens a graph store with no supervisor around it, so its wait follows its own size, not the largest one."""
    from types import SimpleNamespace

    for folder in ("table_lanes", "graph_lanes"):
        monkeypatch.syspath_prepend(str(HERE / folder))
    cli = importlib.import_module("graph_cli")
    a = SimpleNamespace(cpus="0", mem_gb=2, data_root=str(tmp_path), profile=profile)
    for name in ("arcadedb_embedded", "arcadedb_server"):
        assert cli.make_engine(name, a).wait_s == limit + 600


def test_a_failed_search_index_ends_the_load_at_once_with_the_reason(monkeypatch):
    monkeypatch.syspath_prepend(str(HERE / "table_lanes"))
    importlib.import_module("table_engines")
    mongo = importlib.import_module("mongo_search_common")

    class Coll:
        def list_search_indexes(self):
            return [{"name": "s", "status": "FAILED", "statusDetail": "no space"}]

    with pytest.raises(mongo.IndexFailed, match="no space"):
        mongo.wait_queryable(Coll(), "s")


@pytest.mark.parametrize("index_s, ok", [(14_000, True), (14_401, False)])
def test_a_large_vector_store_built_over_the_limit_is_not_measured(tmp_path, index_s, ok):
    """A store from the time of a longer limit would give rows for a database that is over the limit now."""
    from vector_lane import store

    store.write_meta(str(tmp_path), {"arm": "qdrant", "dataset": "sift10m", "ingest_s": 0.0, "index_s": index_s})
    if ok:
        assert store.read_meta(str(tmp_path))["index_s"] == index_s
    else:
        with pytest.raises(store.StoreError, match="over the limit of 14400 s"):
            store.read_meta(str(tmp_path))


def test_the_bulk_write_of_the_arcadedb_time_series_server_waits_as_long_as_every_load_call(monkeypatch):
    from types import SimpleNamespace

    import time_limits

    for folder in ("table_lanes", "time_series_lane"):
        monkeypatch.syspath_prepend(str(HERE / folder))
    engines = importlib.import_module("time_series_engines")
    seen = []

    class Http:
        def post(self, url, timeout, **k):
            seen.append(timeout)
            return SimpleNamespace(status_code=200, text="")

    server = engines.TsArcadeServer.__new__(engines.TsArcadeServer)
    server.http, server.url_ = Http(), "http://x"
    schema = SimpleNamespace(m={"cpu": (["host"], [("a", "i")])})
    try:
        server.ingest_bulk(schema, [{"cpu": [("h1", 1, 2)]}], None)
    except AttributeError:
        pass  # the steps after the write need a real server
    assert seen and set(seen) == {time_limits.INDEX_WAIT_S}
