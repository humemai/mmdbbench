"""The limits of the large size (#174): the small figures times 10, one round factor for every lane and engine, set before any large row exists."""

import importlib
from pathlib import Path

import pytest

from table_lanes import table_core as core

HERE = Path(__file__).parent


def test_large_limits_are_the_small_ones_times_ten_and_a_query_keeps_its_cap(monkeypatch):
    monkeypatch.delenv(
        core.CELL_LIMIT_ENV, raising=False
    )  # an override (e.g. a test run at 2 s) would replace the default
    assert core.LOAD_CAP_S_BY_SIZE == {"small": 3600, "large": 36000}
    assert core.CELL_LIMIT_S_BY_SIZE == {"small": 3600, "large": 36000}
    assert core.load_cap_s("tpch_large") == 36000 and core.cell_limit_s("beir_hotpotqa_large") == 36000
    assert core.load_cap_s("tpch_small") == 3600 and core.CAP_S == 300


@pytest.mark.parametrize(
    "lane, module, name",
    [
        ("table_lanes", "table_engine_surrealdb", "INDEX_WAIT_S"),
        ("document_lanes", "document_engine_surrealdb", "INDEX_BUILD_WAIT_S"),
        ("document_lanes", "document_engine_elasticsearch", "INDEX_WAIT_S"),
        ("graph_lanes", "graph_engine_arcadedb", "GAV_TIMEOUT_S"),
        ("graph_lanes", "graph_engine_arcadedb", "REQUEST_TIMEOUT_S"),
        ("graph_lanes", "graph_engine_bolt", "GraphNeo4j.INDEX_WAIT_S"),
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
    assert value >= max(core.LOAD_CAP_S_BY_SIZE.values())
