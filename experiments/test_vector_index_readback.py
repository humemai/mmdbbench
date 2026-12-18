"""The distance of an index is read back from the engine before the first query (humemai/mmdbbench#800)."""

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from vector_lane import engines, index_readback  # noqa: E402


class Fake:
    def __init__(self, arm):
        self.arm = arm


def test_every_arm_that_can_run_has_a_reader():
    for arm, cls in engines.ENGINES.items():
        if cls.metrics:
            assert arm in index_readback.READERS, arm


def test_names_of_distances_are_normalised():
    n = index_readback._norm
    assert [n(x) for x in ("COSINE", "cos", "Cosine", "Distance.COSINE", "'cosine'")] == ["cosine"] * 5
    assert [n(x) for x in ("EUCLIDEAN", "Euclid", "l2", "euclidean", "l2sq")] == ["l2"] * 5
    with pytest.raises(RuntimeError):
        n("hamming")


def test_an_index_built_with_another_distance_is_an_error(monkeypatch):
    monkeypatch.setitem(index_readback.READERS, "fake", lambda e: "l2")
    assert index_readback.check(Fake("fake"), "l2") == "l2"
    with pytest.raises(RuntimeError, match="built with l2, the dataset asks for cosine"):
        index_readback.check(Fake("fake"), "cosine")


def test_an_arm_with_no_reader_is_an_error():
    with pytest.raises(RuntimeError, match="no reader"):
        index_readback.read(Fake("nope"))


def test_the_arcade_catalog_row_is_read_by_name_and_similarity():
    rows = [
        {"indexType": "LSM_VECTOR", "name": "Article_0_1", "metadata": {"similarity": "EUCLIDEAN"}},
        {"indexType": "LSM_VECTOR", "name": "Article[embedding]", "metadata": {"similarity": "COSINE"}},
    ]
    assert index_readback._arcade_rows(rows, "Article[embedding]") == "cosine"
