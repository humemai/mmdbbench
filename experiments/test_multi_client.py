"""Untimed checks for #1065, including a real SQLite file and a deliberately broken store."""

from contextlib import contextmanager
from pathlib import Path
import os
import tempfile
import signal
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import multi_client as pilot  # noqa: E402
import test_small_pass_kit as kit  # noqa: E402


def test_documented_coverage_matches_the_concurrent_matrix():
    doc = (Path(__file__).resolve().parents[1] / "docs" / "multi-client.md").read_text()
    table = doc.split("## Concurrent workload coverage\n", 1)[1].split("\n## ", 1)[0]
    assert [line for line in table.splitlines() if line.startswith("|")] == pilot.coverage().splitlines()


def test_matrix_matches_kit_deployments():
    config = kit.config()
    rows = list(pilot.matrix())
    assert len(rows) == len({(r["lane"], r["suite"], r["backend"]) for r in rows})
    assert {r["lane"] for r in rows} == set(config["LANES"].split())
    for lane, roster in pilot.LANES.items():
        var = "SNB_BACKENDS" if lane.startswith("graph_snb") else kit.LANE_VAR[roster]
        # the sealed kit's engines and the ones that joined the roster after it
        after = {"humemdb_server"} if "humemdb" in config[var].split(",") else set()
        if lane in ("graph", "graph_lsqb", "graph_snb_bi"):  # every build also without its view (#1346)
            after |= set(pilot.ARCADE_NOGAV)
        assert {r["backend"] for r in rows if r["lane"] == lane} == set(config[var].split(",")) | after
    assert {r["deployment"] for r in rows} == {"embedded", "server", "stack"}
    # the HumemDB server has no pilot: its lane's own client cells are its path, and the lifecycle lane has none
    served = [r for r in rows if r["backend"] == "humemdb_server"]
    assert served and all(r["pilot"] == "unverified" and r["deployment"] == "server" for r in served)
    assert all(r["adapter"] == ("missing" if r["lane"] == "lifecycle" else "path present") for r in served)
    assert all(bool(r["concurrent_reads"]) == (r["lane"] != "lifecycle") for r in served)
    assert {(r["lane"], r["suite"]) for r in served if r["lane"] != "lifecycle"} == set(pilot.SERVER_CELLS)
    rows = [r for r in rows if r["backend"] != "humemdb_server"]
    assert {r["backend"] for r in rows if r["pilot"] != "unverified"} == {
        *pilot.ARCADE_NOGAV,
        "surrealdb_served",
        "sqlite",
        "humemdb",
        "duckdb",
        "postgresql",
        "mongodb",
        "redis",
        "surrealdb_embedded",
        "surrealdb",
        "arangodb",
        "ladybugdb",
        "neo4j",
        "timescaledb",
        "surrealdb_server",
        "arcadedb_embedded",
        "arcadedb",
        "arcadedb_jvm",
        "arcadedb_embedded_native",
        "arcadedb_server",
        "arcadedb_server_native",
        "arcadedb_embedded_nogav",
        "sqlite_vec1",
        "arcadedb_native",
        "pgvector",
        "qdrant",
        "elasticsearch",
        "composed_qdrant_neo4j_sqlite",
    }
    assert "postgresql" in pilot.PILOT and "postgresql" not in config["KV_BACKENDS"].split(",")
    assert {
        (r["lane"], r["suite"], r["backend"]): r["pilot"]
        for r in rows
        if r["lane"] != "kv" and r["pilot"] != "unverified"
    } == {
        ("ts", "time series", "arcadedb_server"): "fixed time windows (stand-in), disjoint append steps",
        ("ts", "time series", "arcadedb_server_native"): "fixed time windows (stand-in), disjoint append steps",
        ("ts", "time series", "arcadedb_embedded"): "fixed time windows (stand-in), disjoint append steps",
        ("ts", "time series", "arcadedb_embedded_native"): "fixed time windows (stand-in), disjoint append steps",
        ("table", "OLTP", "sqlite"): "point_read, disjoint and hot read_modify_write, TPC-C mix (fixture)",
        ("table", "OLTP", "humemdb"): "TPC-C mix (fixture)",
        ("table", "OLTP", "duckdb"): "TPC-C mix (fixture)",
        ("table", "OLTP", "surrealdb_embedded"): "TPC-C mix (fixture)",
        ("table", "OLTP", "postgresql"): "TPC-C mix (shared PostgreSQL fixture)",
        ("table", "OLTP", "arangodb"): "TPC-C mix (shared fixture)",
        ("table", "OLTP", "surrealdb"): "TPC-C mix (shared fixture)",
        ("document", "OLTP", "sqlite"): "D01, disjoint D04a and D06, disjoint and hot D04b and D05",
        ("document", "OLTP", "humemdb"): "D01, disjoint D04a and D06, disjoint and hot D04b and D05",
        ("document", "OLTP", "surrealdb"): "D01, disjoint D04a and D06, disjoint and hot D04b and D05",
        ("document", "OLTP", "surrealdb_embedded"): "D01, disjoint D04a and D06, disjoint and hot D04b and D05",
        ("document", "OLTP", "postgresql"): "D01, disjoint D04a and D06, disjoint and hot D04b and D05",
        ("document", "OLTP", "mongodb"): "D01, disjoint D04a and D06, disjoint and hot D04b and D05",
        **{
            ("document", "OLTP", backend): "D01, disjoint D04a and D06, disjoint and hot D04b and D05"
            for backend in ("arangodb", *pilot.ARCADE_DOCUMENTS)
        },
        **{("document", "OLAP", backend): "D08-D19 (synthetic)" for backend in pilot.DOCUMENT_PILOT},
        ("table", "OLAP", "sqlite"): "TPC-H Q1-Q22 (stand-in and SF1)",
        ("table", "OLAP", "duckdb"): "TPC-H Q1-Q22 (stand-in and SF1)",
        ("table", "OLAP", "humemdb"): "TPC-H Q1-Q22 (stand-in and SF1)",
        ("table", "OLAP", "postgresql"): "TPC-H Q1-Q22 (stand-in and SF1)",
        ("table", "OLAP", "arangodb"): "TPC-H Q1-Q22 (stand-in)",
        ("table", "OLAP", "surrealdb"): "TPC-H Q1-Q22 (stand-in)",
        ("table", "OLAP", "surrealdb_embedded"): "TPC-H Q1-Q22 (stand-in)",
        (
            "lifecycle",
            "steady state",
            "sqlite",
        ): "point reads during changes (smoke), rotating and competing inserts, updates and deletes",
        (
            "lifecycle",
            "steady state",
            "postgresql",
        ): "point reads during changes (smoke), rotating and competing inserts, updates and deletes",
        (
            "lifecycle",
            "steady state",
            "humemdb",
        ): "point reads during changes (smoke), rotating and competing inserts, updates and deletes",
        **{
            ("lifecycle", "steady state", backend): (
                "point reads during changes (smoke), rotating and competing inserts, updates and deletes"
            )
            for backend in (
                "arcadedb_embedded",
                "arcadedb_embedded_native",
                "arcadedb",
                "arcadedb_server_native",
                "arangodb",
                "surrealdb_embedded",
                "surrealdb_served",
            )
        },
        ("graph", "OLTP", "humemdb"): "G01-G05 (micro)",
        ("graph", "OLTP", "ladybugdb"): "G01-G05 (micro)",
        ("graph", "OLAP", "humemdb"): "G06-G09 (micro)",
        ("graph", "OLAP", "ladybugdb"): "G06-G09 (micro)",
        ("graph", "OLTP", "neo4j"): "G01-G05 (micro)",
        ("graph", "OLAP", "neo4j"): "G06-G09 (micro)",
        ("graph", "OLTP", "surrealdb_embedded"): "G01-G05 (micro)",
        ("graph", "OLAP", "surrealdb_embedded"): "G06-G09 (micro)",
        ("graph", "OLTP", "surrealdb_server"): "G01-G05 (micro)",
        ("graph", "OLAP", "surrealdb_server"): "G06-G09 (micro)",
        **{
            ("graph", suite, backend): reads
            for suite, reads in (("OLTP", "G01-G05 (micro)"), ("OLAP", "G06-G09 (micro)"))
            for backend in pilot.GRAPH_QUERIES
            if backend == "arangodb" or backend.startswith("arcadedb")
        },
        **{
            ("vector", "vector", backend): f"{'exact' if backend == 'arangodb' else 'indexed'} L2 search (synthetic), "
            "disjoint add, replace, delete"
            for backend in pilot.VECTOR_NATIVE_ARMS
        },
        ("graph_lsqb", "LSQB", "humemdb"): "LSQB Q1-Q9 (smoke)",
        ("graph_lsqb", "LSQB", "ladybugdb"): "LSQB Q1-Q9 (smoke)",
        **{
            (lane, suite, backend): reads
            for lane, suite, reads in (
                ("graph_lsqb", "LSQB", "LSQB Q1-Q9 (smoke)"),
                ("graph_snb", "SNB interactive", "IC1-IC14 and IS1-IS7 (micro)"),
                ("graph_snb_bi", "SNB BI", "BI1-BI20 (micro)"),
            )
            for backend in pilot.GRAPH_QUERIES
            if lane != "graph_snb" or not backend.endswith("_nogav")
        },
        ("vector", "vector", "sqlite_vec1"): "indexed L2 search (synthetic), disjoint add, replace, delete",
        ("vector", "vector", "humemdb"): "indexed L2 search (synthetic), disjoint add, replace, delete",
        ("vector", "vector", "pgvector"): "indexed L2 search (synthetic), disjoint add, replace, delete",
        ("vector", "vector", "qdrant"): "exact L2 search (synthetic), disjoint add, replace, delete",
        ("graph_snb", "SNB interactive", "humemdb"): "IC1-IC14 and IS1-IS7 (micro)",
        ("graph_snb", "SNB interactive", "ladybugdb"): "IC1-IC14 and IS1-IS7 (micro)",
        ("graph_snb_bi", "SNB BI", "humemdb"): "BI1-BI20 except BI15 (micro)",
        ("graph_snb_bi", "SNB BI", "ladybugdb"): "BI1-BI20 except BI15 (micro)",
        **{
            ("cross_model", "linked", backend): "CM01-CM04, CM11 and CM12 (smoke), linked CM06-CM10 (smoke)"
            for backend in pilot.CROSS_MODEL_PILOT
        },
        ("text", "search", "sqlite"): "aligned T01-T07 (synthetic), disjoint T09-T11",
        ("text", "search", "humemdb"): "aligned T01-T07 (synthetic), disjoint T09-T11",
        ("text", "search", "surrealdb"): "aligned T01-T07 (synthetic), disjoint T09-T11",
        ("text", "search", "surrealdb_embedded"): "aligned T01-T07 (synthetic), disjoint T09-T11",
        ("text", "search", "arangodb"): "aligned T01-T07 (synthetic), disjoint T09-T11",
        **{
            ("text", "search", backend): "aligned T01-T07 (synthetic), disjoint T09-T11"
            for backend in (
                "arcadedb_embedded",
                "arcadedb_embedded_native",
                "arcadedb_server",
                "arcadedb_server_native",
                "elasticsearch",
            )
        },
        (
            "ts",
            "time series",
            "sqlite",
        ): "time windows on fixed and changing data (stand-in), disjoint and ordered append steps",
        (
            "ts",
            "time series",
            "surrealdb_embedded",
        ): "time windows on fixed and changing data (stand-in), disjoint and ordered append steps",
        (
            "ts",
            "time series",
            "arangodb",
        ): "time windows on fixed and changing data (stand-in), disjoint and ordered append steps",
        (
            "ts",
            "time series",
            "surrealdb_server",
        ): "time windows on fixed and changing data (stand-in), disjoint and ordered append steps",
        (
            "ts",
            "time series",
            "timescaledb",
        ): "time windows on fixed and changing data (stand-in), disjoint and ordered append steps",
        (
            "ts",
            "time series",
            "duckdb",
        ): "time windows on fixed and changing data (stand-in), disjoint and ordered append steps",
        (
            "ts",
            "time series",
            "humemdb",
        ): "time windows on fixed and changing data (stand-in), disjoint and ordered append steps",
    }
    for r in rows:
        if r["lane"] == "lifecycle" and r["backend"] == "postgresql":
            assert r["deployment"] == "server"
            assert r["client_model"] == "threads, independent sessions"
            assert "one postmaster" in r["restriction"]
        if r["lane"] == "lifecycle" and r["backend"] in {"sqlite", "humemdb"}:
            assert r["client_model"] == "threads, independent sessions"
            assert r["missing_concurrent_path"] == "continuous writes without barriers"
            assert r["restriction"] == "one writer at a time"
        if (r["lane"], r["suite"], r["backend"]) == ("table", "OLTP", "postgresql"):
            assert r["client_model"] == "processes by default, threads for the TPC-C pilot, independent sessions"
        if (r["lane"], r["suite"], r["backend"]) in {
            ("graph", "OLTP", "humemdb"),
            ("graph", "OLTP", "ladybugdb"),
            ("graph_snb", "SNB interactive", "humemdb"),
            ("graph_snb", "SNB interactive", "ladybugdb"),
            ("graph_snb_bi", "SNB BI", "humemdb"),
            ("graph_snb_bi", "SNB BI", "ladybugdb"),
        }:
            assert r["adapter"] == "path present" and r["missing_concurrent_path"]
            assert r["client_model"] == "threads, independent sessions"
            assert r["restriction"]
            assert not r["concurrent_writes"]
        if r["lane"] == "graph" and r["backend"] in {"neo4j", "surrealdb_embedded", "surrealdb_server"}:
            assert r["adapter"] == "path present" and not r["concurrent_writes"]
            shared = r["backend"] == "surrealdb_embedded"
            assert r["client_model"] == ("threads, shared handle" if shared else "threads, independent sessions")
            assert ("shared SDK handle" in r["restriction"]) is shared
        if (r["lane"], r["suite"]) == ("document", "OLTP") and r["backend"] in {
            "sqlite",
            "humemdb",
            "postgresql",
            "mongodb",
        }:
            assert r["concurrent_writes"] == "D04a, D04b, D05, D06 (synthetic)"
            assert "threads for the pilot" in r["client_model"]
            assert "same-field" in r["missing_concurrent_path"]
        if r["lane"] == "cross_model" and r["backend"] == "humemdb":
            assert r["concurrent_writes"] == "linked CM06-CM10 (smoke)"
            assert r["missing_concurrent_path"] == ""
            assert r["client_model"] == "threads, independent sessions"
        if r["lane"] == "cross_model" and r["backend"] == "surrealdb_embedded":
            assert r["client_model"] == "threads, shared handle"
        if r["lane"] == "vector" and r["backend"] in {"sqlite_vec1", "humemdb", "pgvector", "qdrant"}:
            assert r["concurrent_writes"] == "disjoint add, replace, delete"
            assert r["missing_concurrent_path"] == "visibility during writes"
            assert r["client_model"] == "threads, independent sessions"
        if r["lane"] == "text" and r["backend"] in {"sqlite", "humemdb", "surrealdb", "surrealdb_embedded", "arangodb"}:
            assert r["concurrent_reads"] == "aligned T02"
            assert r["client_model"] == (
                "threads, shared handle"
                if r["backend"] == "surrealdb_embedded"
                else "processes for T02, threads for synthetic pilots, independent sessions"
            )
            assert r["concurrent_writes"] == "disjoint T09-T11"
            assert r["missing_concurrent_path"] == "visibility during writes"
        if r["lane"] == "ts" and r["backend"] in pilot.ARCADE_TS:
            assert r["deployment"] == "embedded"
            assert r["client_model"] == "threads, shared handle"
            assert "non-atomic" in r["missing_concurrent_path"]
        if r["lane"] == "ts" and r["backend"] == "surrealdb_embedded":
            assert r["deployment"] == "embedded"
            assert "shared SDK handle" in r["restriction"]
            assert r["client_model"] == "threads, shared handle"
        if r["lane"] == "ts" and r["backend"] in {"surrealdb_server", "arangodb", *pilot.ARCADE_TS_SERVER}:
            assert r["deployment"] == "server"
            assert r["client_model"] == "threads, independent sessions"
        if r["lane"] == "ts" and r["backend"] == "timescaledb":
            assert r["deployment"] == "server"
            assert "one postmaster" in r["restriction"]
            assert r["client_model"] == "threads, independent sessions"
        if r["lane"] == "ts" and r["backend"] == "duckdb":
            assert r["restriction"] == "one writer process"
            assert r["client_model"] == "threads, independent cursors"
            assert r["missing_concurrent_path"] == "continuous ingestion without barriers"
        if r["lane"] == "ts" and r["backend"] in {"sqlite", "humemdb"}:
            assert r["adapter"] == "path present" and r["concurrent_reads"] and r["concurrent_writes"]
            assert r["client_model"] == "threads, independent sessions"
            assert r["missing_concurrent_path"] == "continuous ingestion without barriers"
            assert r["restriction"] == "one writer at a time"
        if r["suite"] == "OLAP":
            pilots = {
                "table": {"sqlite", "humemdb", "duckdb", "postgresql", "arangodb", "surrealdb", "surrealdb_embedded"},
                "graph": {
                    "humemdb",
                    "ladybugdb",
                    "neo4j",
                    "surrealdb_embedded",
                    "surrealdb_server",
                    "arangodb",
                    "arcadedb_embedded",
                    "arcadedb_embedded_native",
                    *pilot.ARCADE_NOGAV,
                    "arcadedb_server",
                    "arcadedb_server_native",
                },
                "document": set(pilot.DOCUMENT_PILOT),
            }
            if r["backend"] in pilots[r["lane"]]:
                assert not r["concurrent_writes"] and r["inapplicable"] == "writes"
                assert r["adapter"] == "path present" and not r["missing_concurrent_path"]
                assert r["client_model"] == {
                    "duckdb": "threads, independent cursors",
                    "surrealdb_embedded": "threads, shared handle",
                    "arcadedb_embedded": "threads, shared handle",
                    "arcadedb_embedded_native": "threads, shared handle",
                    "arcadedb_embedded_nogav": "threads, shared handle",
                    "arcadedb_embedded_native_nogav": "threads, shared handle",
                }.get(r["backend"], "threads, independent sessions")
            else:
                assert r["adapter"] == "missing"
    for r in rows:
        if r["lane"] == "kv":
            assert r["pilot"] == "read, disjoint update, hot row update"
            if r["backend"] in pilot.ARCADE_KV:
                assert r["client_model"] == "threads, shared handle"
            if r["backend"] in pilot.ARCADE_TS_SERVER:
                assert "threads for the pilot" in r["client_model"]
    assert all("processes" in r["client_model"] for r in rows if r["lane"] == "kv" and r["backend"] == "redis")
    writers = [r for r in rows if r["backend"] == "humemdb" and r["concurrent_writes"]]
    assert {r["lane"] for r in writers} == {
        "table",
        "document",
        "kv",
        "ts",
        "vector",
        "text",
        "cross_model",
        "lifecycle",
    }
    assert all(r["restriction"] == "one writer at a time" for r in writers)
    repeat = [r for r in rows if r["backend"].endswith("_nogav") and r["suite"] == "OLTP"]
    assert repeat and all(r["inapplicable"] == "writes" and not r["missing_concurrent_path"] for r in repeat)


@pytest.mark.parametrize("backend", ["sqlite", "humemdb", "humemdb_http", "surrealdb_embedded"])
def test_shared_store(tmp_path, monkeypatch, backend):
    if backend in ("humemdb", "humemdb_http"):
        pytest.importorskip("humemdb")
    if backend == "surrealdb_embedded":
        pytest.importorskip("surrealdb")
        pytest.importorskip("surrealdb_embedded")
    monkeypatch.chdir(tmp_path)
    for count in pilot.COUNTS:
        rows = list(pilot.pilot(backend, count))
        assert [row["mode"] for row in rows] == ["read", "disjoint", "hot"]
        for row in rows:
            assert row["ok"], row
            assert row["final_snapshots_verified"] == count
            if backend == "humemdb_http":
                assert row["restart_verified"] is True
            if backend == "surrealdb_embedded":
                assert row["connections"] == 1 and "sharing" in row["client_model"]
            else:
                assert row["connections"] == count
            assert row["planned"] == row["attempted"] == row["successful"] == 16 * count
            assert 1 <= row["peak_in_flight"] <= count
    assert not list(tmp_path.iterdir())


def test_http_startup_keeps_the_next_line_for_shutdown():
    read, write = os.pipe()
    with os.fdopen(read, "rb") as output, os.fdopen(write, "wb") as writer:
        writer.write(b"humemdb serve: file on http://127.0.0.1:12345\nserver diagnostic\n")
        writer.close()
        assert pilot._ready_url(output, "secret") == "http://127.0.0.1:12345"
        assert output.read() == b"server diagnostic\n"


def test_http_startup_refuses_unexpected_endpoint():
    read, write = os.pipe()
    with os.fdopen(read, "rb") as output, os.fdopen(write, "wb") as writer:
        writer.write(b"x" * 800 + b"\n")
        writer.write(b"humemdb serve: file on http://example.org:8080 hidden-token\n")
        writer.close()
        with pytest.raises(RuntimeError, match="unexpected HumemDB") as err:
            pilot._ready_url(output, "hidden-token")
        assert "hidden-token" not in str(err.value) and "example.org" in str(err.value)


@pytest.mark.parametrize("error", [SystemExit(143), RuntimeError("startup failed")])
def test_http_cleanup_preserves_startup_error(monkeypatch, tmp_path, error):
    def interrupted(stderr, token):
        raise error

    monkeypatch.setattr(pilot, "_ready_url", interrupted)
    with pytest.raises(type(error)) as caught, pilot._http_server(tmp_path / "store"):
        pytest.fail("unexpected connection")
    assert caught.value is error


def test_http_restart_must_match_the_successful_plan(monkeypatch):
    pytest.importorskip("humemdb")
    original = pilot.http_sessions
    openings = []

    @contextmanager
    def changed_after_restart(filename):
        openings.append(filename)
        with original(filename) as connect:
            if len(openings) == 2:
                with connect() as (session, _):
                    monkeypatch.setattr(type(session), "all_rows", lambda self: iter(()))
            yield connect

    monkeypatch.setattr(pilot, "http_sessions", changed_after_restart)
    row = next(pilot.pilot("humemdb_http", 1))
    assert len(openings) == 2 and openings[0] == openings[1]
    assert not row["ok"] and not row["restart_verified"]
    assert "HumemDB HTTP snapshot changed after restart" in row["errors"][0]


def test_http_shutdown_failure_keeps_the_trial_and_continues(monkeypatch):
    pytest.importorskip("humemdb")
    original = pilot.http_sessions

    @contextmanager
    def failed_shutdown(filename):
        with original(filename) as connect:
            yield connect
        error = RuntimeError("shutdown failed")
        error.add_note("server diagnostic")
        raise error

    monkeypatch.setattr(pilot, "http_sessions", failed_shutdown)
    rows = list(pilot.pilot("humemdb_http", 1))
    assert len(rows) == 3
    for row in rows:
        assert row["successful"] == row["planned"]
        assert not row["ok"] and not row["restart_verified"]
        assert "shutdown failed" in row["errors"][0]
        assert "server diagnostic" in row["errors"]


@pytest.mark.parametrize(
    "option",
    ["root", "PGHOSTADDR", "PGSERVICE", "PGCLIENTENCODING", "PGTARGETSESSIONATTRS", "PGTZ", "PGDATESTYLE", "PGGEQO"],
)
def test_postgres_rejects_incompatible_connection_settings(tmp_path, monkeypatch, option):
    defaults = [SimpleNamespace(envvar=None)]
    if option not in {"PGTZ", "PGDATESTYLE", "PGGEQO"}:
        defaults.append(SimpleNamespace(envvar=option.encode()))
    for name in ("PGTZ", "PGDATESTYLE", "PGGEQO"):
        monkeypatch.delenv(name, raising=False)
    pq = SimpleNamespace(Conninfo=SimpleNamespace(get_defaults=lambda: defaults))
    monkeypatch.setitem(sys.modules, "psycopg", SimpleNamespace(pq=pq))
    monkeypatch.setattr(pilot.os, "getuid", lambda: 0 if option == "root" else 1000)
    if option != "root":
        monkeypatch.setenv(option, "" if option == "PGSERVICE" else "external")
    with pytest.raises(RuntimeError, match=option), pilot.postgres_store(tmp_path, 1, []):
        pytest.fail("invalid PostgreSQL setup reached the workload")


@pytest.mark.skipif(os.environ.get("MMDB_TEST_PRIVATE_PG") != "1", reason="requires the local PostgreSQL image")
def test_postgres_independent_sessions_and_blocked_write(monkeypatch):
    monkeypatch.setattr(pilot, "DEADLINE", 5)  # the held row lock ends at the statement timeout
    mode, initial, streams, expected = list(pilot.plans(4))[-1]
    errors = []
    with tempfile.TemporaryDirectory(dir="/tmp") as root:
        with pilot.postgres_store(Path(root), len(initial), errors) as connect:
            with connect() as (blocker, _):
                with blocker.cx.transaction(force_rollback=True):
                    blocker.update(*streams[0][0])
                    failed = pilot.run_trial(connect, mode, initial, streams[:1], expected)
                    assert not failed["ok"]
                    assert failed["timeouts"] == failed["attempted"] == failed["failed"] == 1
                    assert failed["unfinished"] == len(streams[0]) - 1
                    assert "statement timeout" in failed["errors"][0]
            result = pilot.run_trial(connect, mode, initial, streams, expected)
            assert result["ok"], result["errors"]
            assert result["connections"] == result["final_snapshots_verified"] == 4
    assert errors == []


def test_surreal_pilot_exposes_the_first_conflict(tmp_path, monkeypatch):
    sdk = pytest.importorskip("surrealdb")
    calls = []

    class Handle:
        def use(self, ns, db):
            pass

        def query(self, sql, params):
            calls.append(sql)
            raise RuntimeError("transaction conflict, try again")

    @contextmanager
    def open_store(url):
        assert url.endswith("?sync=1s")
        yield Handle()

    monkeypatch.setattr(sdk, "Surreal", open_store)
    with pilot.surreal_store(tmp_path, 0) as connect, connect() as (session, _):
        with pytest.raises(RuntimeError, match="transaction conflict"):
            session.update("key", {"field0": "v"})
    assert len(calls) == 1


@pytest.mark.parametrize("backend", ["surrealdb", "arangodb"])
def test_container_only_pilots_require_the_shared_launcher(backend):
    with pytest.raises(ValueError, match="unknown pilot backend"):
        list(pilot.pilot(backend, 1))


@pytest.mark.parametrize("failure", ["connect", "read", "wrapped"])
def test_arango_client_sends_once_and_preserves_timeouts(monkeypatch, failure):
    pytest.importorskip("arango")
    import requests
    from urllib3.exceptions import MaxRetryError, ReadTimeoutError

    sent = []

    def send(self, request, **kwargs):
        sent.append(request)
        assert kwargs["timeout"] == pilot.CLIENT_WAIT
        assert self.max_retries.total == 0
        if failure == "connect":
            raise requests.ConnectionError("lost socket")
        if failure == "wrapped":
            raise requests.ConnectionError(
                MaxRetryError(None, request.url, ReadTimeoutError(None, request.url, "read"))
            )
        raise requests.ReadTimeout("read")

    monkeypatch.setattr(requests.adapters.HTTPAdapter, "send", send)
    with pilot.closing(pilot._arango_client("http://127.0.0.1:8529")) as client:
        with pytest.raises(ConnectionAbortedError if failure == "connect" else TimeoutError):
            client.db("_system").version()
    assert len(sent) == 1


@pytest.mark.parametrize("sync", [False, True])
def test_surreal_server_verifies_sync_and_uses_independent_connections(tmp_path, monkeypatch, sync):
    sdk = pytest.importorskip("surrealdb")
    calls = []

    class Socket:
        def signin(self, creds):
            pass

        def use(self, ns, db):
            pass

        def query(self, sql, params):
            calls.append(sql)
            raise RuntimeError("transaction conflict, try again")

    @contextmanager
    def open_ws(url, timeout, reconnect):
        assert reconnect is False
        assert url == "ws://127.0.0.1:8000/rpc" and timeout == pilot.CLIENT_WAIT
        yield Socket()

    @contextmanager
    def process(root, command, errors, log, extra_env):
        assert extra_env == {"SURREAL_MEMORY_LIMIT": "1024MiB"}
        assert command[-1] == f"rocksdb:{tmp_path}/db?sync=1s"
        line = "background syncing on interval (1000ms)" if sync else "never"
        log.write(f"Sync mode: {line}\n".encode())
        log.flush()
        yield SimpleNamespace(pid=123)

    checks = []
    cell = SimpleNamespace(process=process, check=checks.append, memory_mib=2048)
    monkeypatch.setattr(sdk, "Surreal", open_ws)
    store = pilot.surreal_server(tmp_path, 0, [], cell)
    if not sync:
        with pytest.raises(RuntimeError, match="sync interval"), store:
            pytest.fail("accepted an unverified sync interval")
        assert not checks
        return
    with store as connect, connect() as (first, a), connect() as (_, b):
        assert a != b and checks == [123]
        with pytest.raises(RuntimeError, match="transaction conflict"):
            first.update("key", {"field0": "v"})
    assert len(calls) == 1


@pytest.mark.parametrize("shared", [False, True])
def test_clients_must_use_the_declared_connection_model(shared):
    class Empty:
        def all_rows(self):
            return []

    @contextmanager
    def connect():
        yield Empty(), object() if shared else 1

    row = pilot.run_trial(connect, "read", {}, [[], []], {}, shared_handle=shared)
    assert not row["ok"] and not row["final_snapshots_verified"]
    assert any("shared handle" in e or "share a connection" in e for e in row["errors"])


def test_independent_but_private_stores_fail_checkpoint():
    class PrivateStore:
        def __init__(self):
            self.rows = {"a": {"v": 0}, "b": {"v": 0}}

        def all_rows(self):
            return self.rows.items()

        def update(self, key, fields):
            self.rows[key].update(fields)

    @contextmanager
    def connect():
        session = PrivateStore()
        yield session, id(session)

    initial = {"a": {"v": 0}, "b": {"v": 0}}
    expected = {"a": {"v": 1}, "b": {"v": 1}}
    streams = [[("a", {"v": 1})], [("b", {"v": 1})]]
    result = pilot.run_trial(connect, "disjoint", initial, streams, expected)
    assert result["connections"] == result["successful"] == 2
    assert not result["ok"]
    assert len(result["errors"]) == 2
    assert all("final snapshot mismatch" in error for error in result["errors"])


@pytest.mark.parametrize(
    "kind", ["busy", "apsw", "humemdb", "http_timeout", "socket", "pg_timeout", "pg_cancel", "ws_timeout"]
)
def test_failed_operation_is_not_retried(kind):
    if kind == "ws_timeout":
        ws = pytest.importorskip("surrealdb.errors")
    if kind in ("humemdb", "http_timeout"):
        humemdb = pytest.importorskip("humemdb")

    class BusyStore:
        def all_rows(self):
            return [("a", {"v": 0})]

        def update(self, key, fields):
            if kind == "ws_timeout":
                raise ws.TransportTimeoutError("no response")
            if kind == "apsw":
                raise type("BusyError", (Exception,), {"__module__": "apsw"})("database is locked")
            if kind == "busy":
                import sqlean

                exc = sqlean.OperationalError("database is locked")
                exc.sqlite_errorname = "SQLITE_BUSY_SNAPSHOT"
                raise exc
            if kind == "humemdb":
                raise humemdb.OperationalError("SQLite: database is locked")
            if kind == "http_timeout":
                exc = humemdb.OperationalError("the server did not answer")
                exc.code = "timeout"
                raise exc
            if kind.startswith("pg_"):
                exc = RuntimeError("statement timeout" if kind == "pg_timeout" else "user request")
                exc.sqlstate = "57014"
                raise exc
            raise ConnectionError("Redis socket is busy")

    @contextmanager
    def connect():
        yield BusyStore(), 1

    initial = {"a": {"v": 0}}
    result = pilot.run_trial(connect, "hot", initial, [[("a", {"v": 1}), ("a", {"v": 2})]], {"a": {"v": 2}})
    assert not result["ok"]
    assert result["attempted"] == result["failed"] == result["unfinished"] == 1
    assert result["busy"] == (kind in ("busy", "apsw", "humemdb"))
    assert result["timeouts"] == (kind in ("pg_timeout", "http_timeout", "ws_timeout"))
    assert result["final_snapshots_verified"] == 0
    assert len(result["errors"]) == 1
    assert result["successful"] == 0


def test_drain_barrier_allows_a_whole_stream_of_on_time_requests(monkeypatch):
    waits = []

    class Barrier:
        def __init__(self, clients, timeout):
            self.timeout = timeout

        def wait(self, timeout=None):
            waits.append(timeout or self.timeout)

    monkeypatch.setattr(pilot.threading, "Barrier", Barrier)
    initial = {"a": {"v": 0}}

    @contextmanager
    def connect():
        yield SimpleNamespace(all_rows=initial.items, read=initial.get), 1

    result = pilot.run_trial(connect, "read", initial, [[("a", initial["a"])] * 16], initial)
    assert result["ok"]
    assert waits[0] >= 3 * pilot.DEADLINE
    assert waits[1] >= 16 * pilot.DEADLINE
    assert result["final_snapshots_verified"] == 1


def test_redis_starts_only_after_ping_and_preserves_a_trial_on_server_exit(tmp_path, monkeypatch):
    redis = pytest.importorskip("redis")
    home = tmp_path / ("long," + "y" * 100)
    home.mkdir()
    cwd = tmp_path / ("long," + "x" * 100)
    cwd.mkdir()
    monkeypatch.chdir(cwd)
    monkeypatch.setenv("HOME", str(home))
    flags = ("--label", "humemops.job=trial", "--cpu-period", "10000", "--cpu-quota", "10000")
    monkeypatch.setattr(pilot.hostjob, "JOB_LABEL", flags)
    calls = []

    def docker(args, **kw):
        assert kw["start_new_session"]
        if args[1] == "stop":
            assert args == ["docker", "stop", calls[0]]
            return SimpleNamespace(returncode=1, stderr="No such container")
        assert "--cpus=1" not in args
        assert all(arg in args for arg in flags + pilot.hostjob.memory_flags("256m"))
        mount = args[args.index("--mount") + 1]
        assert "src=/tmp/" in mount
        calls.append(args[args.index("--name") + 1])
        assert calls[0].startswith("mmdb-client-")

    class Client:
        def __init__(self, unix_socket_path, **kw):
            assert len(unix_socket_path.encode()) <= 107

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            pass

        def ping(self):
            calls.append("ping")
            if len(calls) == 2:
                raise redis.ConnectionError("starting")
            return True

        def client_id(self):
            assert calls[1:] == ["ping", "ping"]
            return 1

        def config_get(self, *args):
            return {"appendonly": "yes", "appendfsync": "everysec"}

    _, engines = pilot.kv_modules()
    monkeypatch.setattr(engines, "wait_persistence_idle", lambda client: None)
    monkeypatch.setattr(pilot.subprocess, "run", docker)
    monkeypatch.setattr(redis, "Redis", Client)
    monkeypatch.setattr(pilot, "plans", lambda clients: [("read", {}, [[]], {})])
    monkeypatch.setattr(pilot, "run_trial", lambda *args, shared_handle: {"errors": ["server exited"], "ok": False})
    row = next(pilot.pilot("redis", 1))
    assert row["errors"] == ["server exited", f"docker stop {calls[0]}: No such container"]
    assert not row["ok"]
    assert not list(home.iterdir())


@pytest.mark.parametrize("sig", [signal.SIGTERM, signal.SIGINT])
def test_interrupt_during_docker_start_stops_the_named_server(monkeypatch, sig):
    pytest.importorskip("redis")
    handlers = {}
    calls = []

    def docker(args, **kw):
        if args[1] == "run":
            calls.append(args[args.index("--name") + 1])
            handlers[sig](sig, None)
            calls.append("start returned")
        else:
            assert args == ["docker", "stop", calls[0]]
            calls.append("stopped")
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(signal, "signal", handlers.__setitem__)
    monkeypatch.setattr(pilot.subprocess, "run", docker)
    monkeypatch.setattr(sys, "argv", ["multi_client.py", "redis", "--clients", "1"])
    with pytest.raises(SystemExit) as exc:
        pilot.main()
    assert exc.value.code == 128 + sig
    assert calls[1:] == ["start returned", "stopped"]


@pytest.mark.parametrize(
    "outcome",
    [
        None,
        {"ok": False, "errors": ["final snapshot mismatch"]},
        {"ok": False, "errors": [], "late": 1, "failed": 1, "unfinished": 15},
    ],
)
def test_http_cpu_failure_is_not_a_restart_failure(monkeypatch, outcome):
    import json

    pytest.importorskip("humemdb")

    @contextmanager
    def broken_window():
        yield {}
        raise ValueError("incomplete shared CPU counters")

    cell = SimpleNamespace(cpu_window=broken_window, check=lambda pid: None)
    if outcome is not None:
        monkeypatch.setattr(pilot, "run_trial", lambda *a, **kw: outcome)
    with pytest.raises(ValueError, match="incomplete shared CPU counters") as failure:
        next(pilot.pilot("humemdb_http", 1, cell=cell))
    recorded = json.loads(failure.value.__notes__[0])
    if outcome is None:
        assert recorded["trial"]["ok"]
    else:
        assert recorded["trial"] == outcome


@pytest.mark.parametrize("limit, late", [(None, False), (5, True), (6, False), (7, False)])
def test_request_deadline_and_trace_use_the_trial_limit(monkeypatch, limit, late):
    initial = {"a": {"v": 0}}
    trace = []
    monkeypatch.setattr(pilot, "time", SimpleNamespace(monotonic=iter([0, 6]).__next__))

    @contextmanager
    def connect():
        yield SimpleNamespace(all_rows=initial.items, read=initial.get), 1

    row = pilot.run_trial(connect, "read", initial, [[("a", initial["a"])]], initial, trace=trace, deadline_s=limit)
    assert row["ok"] is not late
    assert row["late"] == int(late)
    assert trace[0]["late"] is late
    assert trace[0]["outcome"] == ("deadline" if late else "success")
