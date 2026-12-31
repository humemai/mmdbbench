"""The lifecycle pilot's ArcadeDB, ArangoDB and SurrealDB entries, without a database."""

from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import multi_client_lifecycle_deployments as life  # noqa: E402
import shared_pilot  # noqa: E402


def test_every_backend_is_a_lifecycle_adapter():
    for backend in life.BACKENDS:
        assert life.le.engine_class(backend).served == (backend in life.SERVED)
    assert set(life.WHEELS) == set(life.BACKENDS)
    assert all("@sha256:" in life.image(backend) for backend in life.SERVED)


def test_arcadedb_server_write_is_one_request():
    requests = []
    engine = life.le.engine_class("arcadedb")("unused", "bounded", 1, 8)
    engine.sql = lambda text, **kwargs: requests.append((text, kwargs))
    life.arcade_one_request(engine)
    engine.apply({"k": "delete", "id": 3}, None)
    ((script, kwargs),) = requests
    assert script.startswith("BEGIN;\nDELETE FROM cases") and script.endswith("COMMIT;")
    assert script.count("UPDATE ledger") == 2
    assert kwargs == {"lang": "sqlscript", "id": 3}


@pytest.mark.parametrize(
    "op, payload, bind",
    [
        ({"k": "insert"}, [(1, 0, "n", "j", "t", "d", None)], {"rows": [[1, 0, "n", "j", "t", "d"]]}),
        ({"k": "update"}, (1, 2, "n", "j", "t", "d", None), {"row": [1, 2, "n", "j", "t", "d"]}),
        ({"k": "delete", "id": 1}, None, {"key": "1"}),
    ],
)
def test_arangodb_write_is_one_query_with_both_ledger_moves(op, payload, bind):
    text, variables = life.arango_query(op, payload)
    assert variables == bind
    assert text.startswith("LET changed = (FOR ") and text.count(life.ARANGO_LEDGER) == 1


def test_a_reported_write_conflict_is_classified():
    assert life.is_conflict(RuntimeError("HTTP 503: com.arcadedb.exception.ConcurrentModificationException: x"))
    assert life.is_conflict(SimpleNamespace(error_code=1200))
    assert not life.is_conflict(ValueError("snapshot mismatch after round 0"))


@pytest.mark.parametrize("backend", life.BACKENDS)
def test_shared_pilot_gives_each_lifecycle_trial_a_fresh_store(backend):
    assert shared_pilot.fresh_store(SimpleNamespace(backend=backend, lifecycle="steady"))


def test_surrealdb_failure_reports_the_cause_not_the_skipped_statements():
    skipped = {"status": "ERR", "result": "The query was not executed due to a failed transaction"}
    cause = {"status": "ERR", "result": "Cannot COMMIT: Transaction conflict: Transaction write conflict"}
    error = life.surreal_error({"result": [skipped, skipped, cause]})
    assert error == cause["result"] and life.is_conflict(RuntimeError(error))
    assert life.surreal_error({"result": [{"status": "OK", "result": []}]}) is None


def test_surrealdb_transaction_is_the_lane_statement():
    engine = life.le.engine_class("surrealdb_served")("unused", "bounded", 1, 8)
    engine._rid = lambda table, key: f"{table}:{key}"
    text, variables = life.surreal_statements(engine, {"k": "delete", "id": 3}, None)
    assert text.startswith("BEGIN TRANSACTION; DELETE $rid;") and text.endswith("COMMIT TRANSACTION;")
    assert variables["rid"] == "cases:3"
