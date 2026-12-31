"""ArangoDB and ArcadeDB document trials and the shared document reads, on stores in memory with injected faults."""

from contextlib import contextmanager, nullcontext
import json
from pathlib import Path
import sys
import threading
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import multi_client as driver  # noqa: E402
import multi_client_document_native as native  # noqa: E402
import multi_client_document_reads as reads  # noqa: E402

document = native.document
data = document.data


def fake_cell():
    return SimpleNamespace(cpu_window=nullcontext, check=lambda pid: None, memory_mib=2048, store_dir=None)


def as_stored(doc):
    """What ArangoDB hands back: an integral float as an integer."""
    return json.loads(json.dumps(doc).replace("1.0,", "1,").replace("1.0}", "1}"))


def test_lane_canonical_follows_the_lanes_comparison_and_no_more():
    want = document.lane_canonical({"a": 1.0, "b": None, "c": [0.5]})
    assert document.lane_canonical({"a": 1, "c": [0.5]}) == want
    assert document.lane_canonical({"a": 2, "c": [0.5]}) != want
    assert document.lane_canonical({"a": True, "c": [0.5]}) != want
    assert document.lane_canonical({"a": 1, "c": [0.5, None]}) != want


class Store:
    def __init__(self, rows, lock, fault):
        self.rows, self.lock, self.fault = rows, lock, fault

    def read(self, key):
        return as_stored(self.rows[key])


def run(monkeypatch, tmp_path, clients, fault=lambda write: write(), forms=None):
    works, absent = document.fixture(tmp_path / "data")
    plan = next(p for p in document.plans(works, absent, clients, document.lane_canonical) if p[:2] == ("D04b", "hot"))
    rows = json.loads(json.dumps(works))
    lock = threading.Lock()
    used = []
    qualified = []

    def call(engine, form, workload, op):
        used.append(form)

        def write():
            with engine.lock:
                engine.rows[op["key"]] = data.apply_op(workload, op, engine.rows[op["key"]])

        engine.fault(write)

    @contextmanager
    def opener(*, root, session, works, cell, create, qualify=False):
        qualified.append(qualify)

        @contextmanager
        def connect():
            client = session(Store(rows, lock, fault))
            yield client, id(client)

        yield connect, {"write_forms": forms} if forms and create else {}

    def scan(engine):
        return len(engine.rows), [(key, as_stored(doc)) for key, doc in engine.rows.items()]

    monkeypatch.setattr(document.cells, "call", call)
    monkeypatch.setattr(native, "lane_store", lambda backend: (opener, scan, "v", False))
    monkeypatch.setattr(native.server_document, "lane_engine", lambda backend, cell: SimpleNamespace(is_conflict=bool))
    row = native.trial(tmp_path, "arangodb", plan, works, fake_cell())
    assert qualified == [True, False]  # a D04b store is probed once, before its requests
    return row, used


def test_clean_writes_pass_and_use_the_qualified_form(monkeypatch, tmp_path):
    row, used = run(monkeypatch, tmp_path, 4, forms={"D04b": "d04b_rewrite"})
    assert row["ok"] and row["restart_verified"] and row["successful"] == 64, row["errors"]
    assert set(used) == {"d04b_rewrite"}


def test_lost_write_fails(monkeypatch, tmp_path):
    calls = []

    def fault(write):
        calls.append(1)
        # The last request of all: a later write of the same author cannot hide its loss.
        if len(calls) != 32:
            write()

    row, used = run(monkeypatch, tmp_path, 2, fault)
    assert set(used) == {"d04b"}
    assert not row["ok"] and row["observer_matches_acknowledged"] is row["reopened_matches_acknowledged"] is False


class Refusing:
    FORMS = {"D04b": ["d04b", "d04b_rewrite"]}

    def __init__(self, error):
        self.error = error

    def is_syntax_error(self, exc):
        return "parse" in str(exc)

    def d04b(self, *args):
        raise RuntimeError(self.error)

    def d04b_rewrite(self, *args):
        self.written = args


def test_write_form_is_the_first_the_database_parses():
    works = {"a": {"authorships": []}, "b": {"authorships": [{"is_corresponding": True}]}}
    engine = Refusing("parse error")
    assert native.write_forms(engine, works) == {"D04b": "d04b_rewrite"}
    assert engine.written == ("b", 0, True)
    # Any other refusal is the trial's to record.
    assert native.write_forms(Refusing("disk full"), works) == {"D04b": "d04b"}


@pytest.mark.parametrize("wrong", [False, True])
def test_analytics_reads_check_answers_and_the_reopened_documents(monkeypatch, tmp_path, wrong):
    works, params = reads.engine_fixture(tmp_path / "data")
    stored = {key: as_stored(doc) for key, doc in works.items()}

    def call(engine, form, qid, binding):
        answer = params["expected"][qid][params[qid].index(binding)]
        return None if wrong and qid == "D19" else answer

    @contextmanager
    def opener(*, root, session, works, cell, create):
        @contextmanager
        def connect():
            client = session(SimpleNamespace())
            yield client, id(client)

        yield connect, {}

    monkeypatch.setattr(reads.cells, "call", call)
    monkeypatch.setattr(reads.cells, "forms_of", lambda engine, qid: [qid.lower()])
    monkeypatch.setattr(
        native, "lane_store", lambda backend: (opener, lambda e: (len(stored), stored.items()), "v", False)
    )
    row = reads.engine_trial(tmp_path, "arangodb", 2, works, params, fake_cell())
    assert row["ok"] is not wrong and row["restart_verified"] is not wrong, row["errors"]
    assert row["initial"] == row["observed"] and row["observer_matches_initial"]
    assert row["deadline_s"] == driver.DEADLINE
