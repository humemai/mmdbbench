"""The vector search with several clients (#1065): the recall of a run is that of its worst client."""

import numpy as np
import pytest

from vector_lane import client_cells


class Engine:
    client_mode = "threads"
    in_test_container = False
    arm = "fake"

    def __init__(self, wrong_from=None):
        self.wrong_from = wrong_from

    def search(self, q, k):
        return [-1] if self.wrong_from is not None and q[0] >= self.wrong_from and q[0] % 2 == 1 else [int(q[0])]

    def client_thread_copy(self):
        return self

    def client_close(self):
        pass


@pytest.mark.parametrize("wrong_from, recalls", [(None, [1.0, 1.0]), (0, [1.0, 0.0])])
def test_the_recall_of_the_run_is_that_of_the_worst_client(monkeypatch, wrong_from, recalls):
    monkeypatch.setenv("MMDB_CLIENTS_RUN_S", "0.05")
    queries = np.arange(8, dtype=np.float32).reshape(8, 1)
    row = {}
    client_cells.measure(row, Engine(wrong_from), 2, queries, None, lambda i, ids: (float(ids == [i]), 0, 0))
    assert row["recall10_per_client"] == recalls and row["recall10"] == min(recalls)
    assert row["clients"] == 2 and row["queries_checked"] == 8 and row["qps"] > 0
