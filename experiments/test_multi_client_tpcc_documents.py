"""The TPC-C pilot on ArangoDB and served SurrealDB, without a database."""

from argparse import Namespace
from queue import SimpleQueue

import pytest

import multi_client_tpcc_documents as documents
import shared_pilot as pilot


@pytest.mark.parametrize("backend", documents.BACKENDS)
def test_each_client_thread_takes_its_own_connection(backend):
    cell = Namespace(memory_mib=2048)
    loader = documents.new_engine(backend, cell)
    assert loader.name == backend and loader.client_mode(True) == "threads"
    loader.sessions = SimpleQueue()
    prepared = [documents.new_engine(backend, cell), documents.new_engine(backend, cell)]
    for session in prepared:
        loader.sessions.put(session)
    assert [loader.client_thread_copy(), loader.client_thread_copy()] == prepared
    assert loader.sessions.empty()


@pytest.mark.parametrize("name", ["TABLELANES_ARANGO_IMAGE", "KV_SURREALDB_IMAGE"])
def test_transaction_pilot_refuses_server_image_overrides(monkeypatch, name):
    monkeypatch.setenv(name, "other")
    with pytest.raises(ValueError, match="pinned server images"):
        pilot.launch(Namespace(backend="arangodb", tpcc_warehouses=1), None, "0,1")


def test_invalid_pilot():
    with pytest.raises(ValueError, match="invalid document transaction pilot"):
        next(documents.pilot("sqlite", 1, cell=None, warehouses=1, full=False))
