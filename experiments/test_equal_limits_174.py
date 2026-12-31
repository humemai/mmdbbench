"""One query or request has 300 s for every database, waits inside a step are not shorter than the step limit, and no client sends a failed request again (humemai/mmdbbench#174)."""

import ast
import inspect
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

import pytest

HERE = Path(__file__).resolve().parent
for sub in (
    "",
    "table_lanes",
    "lifecycle_lane",
    "key_value_lane",
    "time_series_lane",
    "graph_lanes",
    "text_search_lane",
):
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


# ------------------------------------------------------------ server settings: MongoDB, ArcadeDB, Elasticsearch

# `audit_cell_cores.py` counts threads and asks no query of a test, so it starts every server as shipped.
STARTS = {p.relative_to(HERE).as_posix(): p.read_text() for p in SOURCES if p.name != "audit_cell_cores.py"}


def test_every_mongodb_server_the_harness_starts_gets_the_query_limit():
    """MongoDB's own defaults end a transaction after 60 s and wait 5 ms for a lock inside one."""
    assert time_limits.MONGO_SERVER_ARGS == (
        "--setParameter",
        "transactionLifetimeLimitSeconds=300",
        "--setParameter",
        "maxTransactionLockRequestTimeoutMillis=300000",
    )
    # a start names the `mongod` of the image, or starts the image with MongoDB Search, whose entrypoint passes the arguments on
    found = {name for name, text in STARTS.items() if '"mongod",' in text or "f\"{vols['state_volume']}" in text}
    assert found == {
        "document_lanes/document_engine_mongodb.py",
        "key_value_lane/key_value_engines.py",
        "lifecycle_lane/lifecycle_engines.py",
        "mongo_search_common.py",
        "multi_client_server_document.py",
        "table_lanes/table_engine_mongodb.py",
    }
    for name in found - {"multi_client_server_document.py"}:
        assert "*time_limits.MONGO_SERVER_ARGS" in STARTS[name], name
    # the multi-client server takes the flags of the document lane's class
    assert '["mongod", *owner.server_flags()' in STARTS["multi_client_server_document.py"]
    assert '"$@"' in (HERE / "docker-conf" / "mongo-search-entrypoint.sh").read_text()


def test_every_arcadedb_server_the_harness_starts_gets_the_query_limit():
    """ArcadeDB's own defaults wait 5 s for a commit or explicit lock and 30 s in the query queue."""
    import arcade_pilot
    import arcadedb_build as ab

    assert time_limits.ARCADE_SETTINGS == {
        "arcadedb.commitLockTimeout": "300000",
        "arcadedb.explicitLockTimeout": "300000",
        "arcadedb.queryQueueTimeout": "300000",
        "arcadedb.index.buildCommitLockTimeout": "300000",
    }
    wanted = {f"-D{k}={v}" for k, v in time_limits.ARCADE_SETTINGS.items()}
    jvm, native = ab.env_args("jvm", "-Xmx1g"), ab.command_args("native", "-Xmx1g")
    assert wanted <= set(jvm[1].removeprefix("JAVA_OPTS=").split()) and wanted <= set(native)
    for build in ab.BUILDS:
        owner = SimpleNamespace(ARCADEDB_BUILD=build, java_opts=lambda: "-Xmx1g")
        cmd, env = arcade_pilot.server_command(owner, Path(tempfile.mkdtemp()))
        assert wanted <= set(cmd) | set(env.get("JAVA_OPTS", "").split()), build
    for name, text in STARTS.items():  # no start builds its own `JAVA_OPTS` without them
        for line in text.splitlines():
            if '"JAVA_OPTS": ' in line or "JAVA_OPTS={" in line:
                assert "with_limits(" in line, (name, line)
        if "JAVA_OPTS=flags" in text:
            assert "flags = arcadedb_build.with_limits(" in text, name


@pytest.mark.parametrize("build", ["jvm", "native"])
def test_every_embedded_arcadedb_start_gets_the_query_limit(build, monkeypatch):
    import _arcadedb_import

    seen = []
    lib = SimpleNamespace(
        __backend__=build,
        create_database=lambda path, **kw: seen.append(kw["jvm_kwargs"]),
        open_database=lambda path, **kw: seen.append(kw["jvm_kwargs"]),
    )
    monkeypatch.setattr(_arcadedb_import, "_isolate_created", False)
    monkeypatch.setenv(_arcadedb_import.NATIVE_ENV, "")  # set, so that what the start writes is undone
    monkeypatch.setattr(_arcadedb_import, "_engine_started", False)
    _arcadedb_import._wrap(lib)
    lib.create_database("a")
    lib.open_database("a", jvm_kwargs={"heap_size": "1g", "jvm_args": "-Darcadedb.txWalFlush=1"})
    for kw in seen:
        assert set(time_limits.ARCADE_OPTS.split()) <= set(kw["jvm_args"].split())
    assert seen[1]["heap_size"] == "1g" and "-Darcadedb.txWalFlush=1" in seen[1]["jvm_args"]
    if build == "native":
        assert set(time_limits.ARCADE_OPTS.split()) <= set(os.environ[_arcadedb_import.NATIVE_ENV].split())
    # every embedded start of the harness goes through `_arcadedb_import.load()`
    for name, text in STARTS.items():
        assert not any(line.strip().startswith("import arcadedb_embedded as arcadedb") for line in text.splitlines()), (
            name
        )


def test_every_elasticsearch_server_the_harness_starts_fails_a_partial_answer(monkeypatch):
    """Elasticsearch's own default answers with a part of the result when a shard fails."""
    monkeypatch.syspath_prepend(os.path.join(os.path.dirname(os.path.abspath(__file__)), "table_lanes"))
    assert time_limits.ELASTIC_SERVER_ENV == {"search.default_allow_partial_results": "false"}
    found = {name for name, text in STARTS.items() if '"discovery.type=single-node"' in text}
    # the one server of the two lanes (`elastic_server`) takes them into its `-E` options
    assert found == set()
    import elastic_server

    assert "-Esearch.default_allow_partial_results=false" in elastic_server.command("/d", "1g", "/l")


def test_a_cut_arcadedb_answer_is_never_taken_for_the_answer():
    """The server cuts an answer at 20,000 rows unless the request or the statement says otherwise."""
    import graph_engine_arcadedb as ge
    import key_value_engines as ke
    import lifecycle_engines as le
    import text_search_engine_arcadedb_server as ts
    from vector_lane import engines as ve

    out = {"result": [{"a": 1}], "truncated": True, "limit": 20000}
    reply = SimpleNamespace(status_code=200, json=lambda: out)
    session = SimpleNamespace(post=lambda *a, **kw: reply)
    graph = SimpleNamespace(url="", wait_s=1, _session=lambda: session)
    kv = SimpleNamespace(http=session, retry=False)
    paths = {
        "graph": lambda: ge.GraphArcadeServer._post(graph, "/api/v1/command/db", {}),
        "key_value": lambda: ke.ArcadeServerSession._post(kv, "", "SELECT", None, "sql"),
        "lifecycle": lambda: le.ArcadeLife.sql(
            SimpleNamespace(INSERT_ROWS="x", DB="db", _http=lambda *a, **kw: (out, None)), "SELECT 1"
        ),
        "vector": lambda: ve.ArcadeServer._sql(SimpleNamespace(DB="db", _http=lambda *a, **kw: out), "SELECT 1"),
        "text": lambda: ts.TextArcadeServer.run(SimpleNamespace(_http=lambda *a, **kw: out), "SELECT 1"),
    }
    for name, ask in paths.items():
        with pytest.raises(Exception, match="cut the answer at 20000 rows"):
            ask()
        out["truncated"] = False
        ask()
        out["truncated"] = True


def test_a_later_arcadedb_open_without_settings_stays_without_them(monkeypatch):
    """The running JVM refuses a call whose settings differ from the ones it started with."""
    import types

    import _arcadedb_import

    seen = []
    mod = types.SimpleNamespace(__backend__="jvm", create_database=lambda *a, **kw: seen.append(kw), open_database=None)
    monkeypatch.setattr(_arcadedb_import, "_engine_started", False)
    _arcadedb_import._wrap(mod)
    mod.create_database("a", jvm_kwargs={"heap_size": "1g"})
    mod.create_database("b")
    assert "jvm_kwargs" in seen[0] and "jvm_kwargs" not in seen[1]
