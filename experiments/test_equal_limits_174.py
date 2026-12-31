"""One query or request has 300 s for every database, waits inside a step are not shorter than the step limit, and no client sends a failed request again (humemai/mmdbbench#174)."""

import ast
import inspect
import os
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
for sub in ("", "table_lanes", "lifecycle_lane", "key_value_lane", "time_series_lane"):
    sys.path.insert(0, str(HERE / sub))

import hostjob  # noqa: E402
import time_limits  # noqa: E402

SOURCES = [p for p in sorted(HERE.rglob("*.py")) if not p.name.startswith("test_") and ".venv" not in p.parts]


def calls(name):
    """(file, line, keywords) of every call of `name` (the last parts of the dotted callee) in the harness."""
    for path in SOURCES:
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.Call) and ast.unparse(node.func).endswith(name):
                yield (
                    str(path.relative_to(HERE)),
                    node.lineno,
                    {k.arg: ast.unparse(k.value) for k in node.keywords},
                )


def test_the_numbers():
    assert (time_limits.QUERY_LIMIT_S, time_limits.CLIENT_WAIT_S) == (300, 330)


def shared_mongo_settings():
    tree = ast.parse((HERE / "multi_client_server_document.py").read_text())
    value = next(
        n.value for n in tree.body if isinstance(n, ast.Assign) and ast.unparse(n.targets[0]) == "MONGO_NO_RETRY"
    )
    return ast.literal_eval(value)


def test_every_mongodb_client_has_both_retries_off():
    found = list(calls("pymongo.MongoClient"))
    assert found
    shared = shared_mongo_settings()
    assert shared["retryReads"] is False and shared["retryWrites"] is False
    for where, line, kw in found:
        if kw.get(None) == "MONGO_NO_RETRY":
            continue
        assert kw.get("retryReads") == kw.get("retryWrites") == "False", (where, line)


def test_every_arangodb_client_comes_from_a_factory_that_does_not_retry():
    assert {where for where, _, _ in calls("ArangoClient")} == {"arango_common.py", "multi_client.py"}
    for where, line, kw in calls("ArangoClient"):
        assert kw.get("resolver_max_tries") == "1" and "http_client" in kw, (where, line)


def test_the_arangodb_factory_sends_a_request_once(monkeypatch):
    arango = pytest.importorskip("arango")
    requests = pytest.importorskip("requests")
    import arango_common

    sent = []

    def send(self, request, **kwargs):
        sent.append(request)
        assert self.max_retries.total == 0
        raise requests.ConnectionError("lost socket")

    monkeypatch.setattr(requests.adapters.HTTPAdapter, "send", send)
    with pytest.raises(ConnectionAbortedError):
        arango_common.client("http://127.0.0.1:8529").db("_system").version()
    assert len(sent) == 1 and arango


def test_every_redis_client_that_is_not_a_probe_has_retries_off():
    for name in ("redis.Redis", "redis.Redis.from_url"):
        for where, line, kw in calls(name):
            probe = kw.get("socket_timeout") in (None, "1")
            assert probe or "retry" in kw, (where, line)


def test_every_sqlite_connection_on_a_file_waits_the_query_limit_for_a_lock():
    checked = 0
    for path in SOURCES:
        if path.name in ("audit_cell_cores.py",):
            continue
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.Call) and ast.unparse(node.func) == "sqlite3.connect":
                if ast.unparse(node.args[0]) == "':memory:'":
                    continue
                kw = {k.arg: ast.unparse(k.value) for k in node.keywords}
                assert kw.get("timeout") in ("time_limits.QUERY_LIMIT_S", "self.BUSY_TIMEOUT_S"), (path, node.lineno)
                checked += 1
    assert checked > 10


def test_a_humemdb_connection_gets_the_same_lock_wait():
    humemdb = pytest.importorskip("humemdb")
    import tempfile

    with tempfile.TemporaryDirectory() as d:
        cx = time_limits.humemdb_lock_wait(humemdb.connect(os.path.join(d, "a.db")))
        assert cx.execute("PRAGMA busy_timeout").fetchall()[0][0] == time_limits.QUERY_LIMIT_S * 1000
        cx.close()


def test_every_database_gets_one_wait_for_its_first_answer_after_a_kill():
    import lifecycle_engines as le

    found = {c.CONNECT_WAIT_S for c in vars(le).values() if isinstance(c, type) and hasattr(c, "CONNECT_WAIT_S")}
    assert found == {time_limits.QUERY_LIMIT_S}


def test_waits_inside_a_step_are_not_shorter_than_the_step_limit():
    import lifecycle_engines as le
    import time_series_engines as ts

    assert inspect.signature(le.QdrantLife._wait_green).parameters["wait_s"].default == time_limits.INDEX_WAIT_S
    assert inspect.signature(ts.ArcadeTsSql.wait_compacted).parameters["bound_s"].default == time_limits.INDEX_WAIT_S


def test_both_pgvector_lanes_build_with_the_same_settings():
    shm, flags = hostjob.pg_hnsw_build(24, 8)
    assert shm == "13g"
    assert flags == (
        *("-c", "maintenance_work_mem=12GB", "-c", "max_parallel_maintenance_workers=7"),
        *("-c", "max_parallel_workers=8", "-c", "max_wal_size=8GB"),
    )
    assert hostjob.pg_hnsw_build(1, 1) == ("1g", hostjob.pg_hnsw_build(1, 1)[1])
    assert "maintenance_work_mem=512MB" in hostjob.pg_hnsw_build(1, 1)[1]
    for rel in ("vector_lane/engines.py", "cross_model_lane/cross_model_engines.py"):
        assert "pg_hnsw_build(" in (HERE / rel).read_text(), rel


def test_a_check_ended_at_its_step_limit_removes_every_server_and_copy_it_started(monkeypatch):
    import table_core as core
    import table_engines as tl

    state = {"ps": ["kept"], "volume": ["loaded"]}
    removed = []

    def run(args, **kw):
        assert "label=" + tl.RUN_LABEL in args
        return type("R", (), {"returncode": 0, "stdout": "\n".join(state[args[1]])})()

    monkeypatch.setattr(core.subprocess, "run", run)
    monkeypatch.setattr(core, "_remove_detached", lambda containers, vols: removed.append((containers, vols)))
    before = core.run_resources()
    state = {"ps": ["kept", "c1", "c2"], "volume": ["loaded", "copy1", "copy2"]}
    core.remove_started_since(before)
    assert removed == [(["c1", "c2"], ["copy1", "copy2"])]
    core.remove_started_since(None)  # the list could not be read before the check: nothing is guessed
    assert len(removed) == 1


def test_the_copies_of_a_stack_are_named_to_the_supervisor(monkeypatch):
    import table_core as core

    eng = type("E", (), {"cname": "c", "run_vols": {"volume": "a", "state_volume": "b"}})()
    assert core.resources_of(eng, core.RUN_ATTRS)["run_vols"] == ["a", "b"]
    removed = []
    monkeypatch.setattr(core, "_remove_detached", lambda containers, vols: removed.append((containers, vols)))
    core.remove_server_detached(core.types_ns(core.resources_of(eng, core.RUN_ATTRS)))
    assert removed == [(["c"], ["a", "b"])]


def test_the_first_open_of_a_life_is_not_cut_short():
    import lifecycle_kill as kill

    assert kill.open_wait_s(True) == time_limits.INDEX_WAIT_S
    assert kill.open_wait_s(False) > time_limits.QUERY_LIMIT_S


def test_every_qdrant_server_the_harness_starts_gets_the_query_limit():
    """Qdrant's own default ends a search after 60 s."""
    assert time_limits.QDRANT_SERVER_ENV == {"QDRANT__STORAGE__PERFORMANCE__SEARCH_TIMEOUT_SEC": "300"}
    starts = (
        "vector_lane/engines.py",
        "lifecycle_lane/lifecycle_engines.py",
        "multi_client_vector.py",
        "cross_model_lane/cross_model_composed.py",
    )
    for name in starts:
        assert "time_limits.QDRANT_SERVER_ENV" in (HERE / name).read_text(), name
