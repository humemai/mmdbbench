"""Qdrant v1.21.0 (#873): the rows say which algorithm and effort built the index, and the stages that match m and ef_construct build the classic HNSW."""

import os
import re
import types

import qdrant_index_facts as q

HERE = os.path.dirname(os.path.abspath(__file__))


def info(coll_hnsw=None, vec_hnsw=None):
    ns = types.SimpleNamespace
    h = coll_hnsw or ns(m=16, ef_construct=100, indexing_algorithm=None, indexing_effort=None)
    vec = ns(hnsw_config=vec_hnsw)
    return ns(config=ns(hnsw_config=h, params=ns(vectors=vec)))


def test_defaults_are_named_as_defaults_and_pipnn_segments_are_counted():
    f = q.index_facts(info(), [5_000, 29_999, 30_000, 80_000])
    assert f["qdrant_indexing_algorithm"].startswith("auto (the default")
    assert f["qdrant_indexing_effort"].startswith("medium (the default")
    assert f["qdrant_segments_over_pipnn_threshold"] == 2
    assert (f["qdrant_m"], f["qdrant_ef_construct"]) == (16, 100)


def test_an_explicit_hnsw_on_the_vector_is_read_back_and_no_segment_counts_as_pipnn():
    ns = types.SimpleNamespace
    vec = ns(m=16, ef_construct=100, indexing_algorithm="hnsw", indexing_effort=None)
    f = q.index_facts(info(vec_hnsw=vec), [80_000])
    assert f["qdrant_indexing_algorithm"] == "hnsw"
    assert f["qdrant_segments_over_pipnn_threshold"] == 0


def test_an_unreadable_telemetry_leaves_the_segment_fields_out():
    assert "qdrant_segment_points" not in q.index_facts(info(), None)


def test_every_stage_that_sets_m_and_ef_construct_builds_the_classic_hnsw():
    for name in ("l3d_dense.py", "e2_hybrid.py"):
        src = open(os.path.join(HERE, name), encoding="utf-8").read()
        calls = re.findall(r"HnswConfigDiff\([^)]*\)", src)
        assert calls, name
        for c in calls:
            assert "indexing_algorithm=qm.IndexingAlgorithm.HNSW" in c, (name, c)
