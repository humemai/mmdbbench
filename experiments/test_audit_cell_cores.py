"""The cell-core audit starts MongoDB the way the lanes do: one member of the replica set rs0, initiated before the load (#761). No Docker: `dx` is replaced."""

import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import audit_cell_cores as audit  # noqa: E402


def mongo_spec():
    return next(sp for sp in audit.served_specs("10-11") if sp.name == "mongodb")


def test_elasticsearch_audit_only_sets_the_maximum_heap():
    es = next(sp for sp in audit.served_specs("10-11") if sp.name == "elasticsearch")
    assert [v for v in es.env if v.startswith("ES_JAVA_OPTS=")] == [f"ES_JAVA_OPTS=-Xmx{audit.HEAP}"]


def test_the_audit_starts_mongod_as_a_replica_set_member():
    cmd = mongo_spec().cmd
    assert cmd[cmd.index("--replSet") + 1] == "rs0"


def test_the_audit_initiates_the_set_and_waits_for_the_primary_before_the_idle_sample(monkeypatch):
    calls = []
    monkeypatch.setattr(audit, "dx", lambda c, *a, **k: calls.append(" ".join(a)))
    sp = mongo_spec()
    sp.prepare("c")  # measure_served calls this after `ready` and before it reads the idle thread count
    assert len(calls) == 1 and "rs.initiate" in calls[0] and '"rs0"' in calls[0] and "isWritablePrimary" in calls[0]
    sp.load("c")
    assert len(calls) == 2 and "insertMany" in calls[1]


def repo_text():
    out = []
    for d, _, files in os.walk(HERE):
        for f in files:
            if f.endswith((".py", ".sh")) and not f.startswith("test_") and f != "audit_cell_cores.py":
                with open(os.path.join(d, f), errors="replace") as fh:
                    out.append(fh.read())
    return "\n".join(out)


def test_every_pin_of_the_audit_is_a_pin_of_the_repo():
    text = repo_text()
    missing = [v for v in audit.PINS.values() if v not in text]
    missing += [
        r
        for reqs in audit.REQUIREMENTS.values()
        for r in reqs
        if r not in text and not r.startswith(("humemdb", "jpype1"))
    ]
    assert not missing
    assert audit.REQUIREMENTS["humemdb"] == [audit.humemdb_pin.REQUIREMENT]


def test_a_share_is_a_quota_on_a_placement_not_a_pin_of_that_size():
    assert audit.limit_args("0-11") == ["--cpuset-cpus", "0-11", "--cpus", "12"]
    flags = audit.limit_args("0-11", 2)
    assert "--cpus" not in flags and flags[flags.index("--cpu-quota") + 1] == "20000"
    cmd = next(sp for sp in audit.served_specs("0-11", 2) if (sp.name, sp.variant) == ("redis", "harness")).cmd
    assert cmd[cmd.index("--io-threads") + 1] == "1"
    scope = audit.scope_command("u", "0-11", 6, "duckdb")
    assert "CPUQuota=600%" in scope and scope[scope.index("taskset") + 2] == "0-11"


def test_a_difference_between_placements_is_the_verdict():
    small = {"cpuset": "0-3", "pool": {"threads": 2, "numCores": 4}, "threads_idle": 10, "threads_load": 12}
    large = {**small, "cpuset": "0-11", "pool": {"threads": 2, "numCores": 12}, "threads_load": 14}
    assert audit.verdict(small, large) == "ok"
    assert audit.verdict(small, {**large, "pool": {"threads": 12}}) == "follows the visible CPUs (threads 2->12)"
    assert audit.verdict(small, {**large, "threads_load": 30}) == "follows the visible CPUs (threads_load 12->30)"
    assert audit.verdict(small, {"error": "x"}).startswith("not measured")


def test_a_pool_of_the_hosts_size_is_named_and_a_documented_fixed_one_is_not():
    row = {
        "engine": "ladybugdb",
        "share": 2,
        "host_cpus": 16,
        "pool": {"threads": "16"},
        "threads_idle": 17,
        "threads_load": 17,
    }
    assert audit.verdict(row, row) == "follows the host's CPU count (threads=16)"
    surreal = {**row, "engine": "surrealdb", "pool": {}, "thread_names": {"surrealdb-threa": 16}}
    assert audit.verdict(surreal, surreal) == "ok"
    assert audit.host_sized({**surreal, "engine": "other"}) == ["16 threads `surrealdb-threa`"]


def share_row(cpus, **kw):
    return {
        "engine": "x",
        "variant": "default",
        "share": 2,
        "kind": "served",
        "cpuset": cpus,
        "threads_idle": 5,
        "threads_load": 6,
        **kw,
    }


def test_a_load_that_did_not_run_gives_no_verdict_and_errors_are_shown():
    a, b = share_row("0-3", queries=5), share_row("0-11", queries=0, query_errors=["boom"], query_error_count=7)
    assert audit.verdict(a, b) == "not measured: no query succeeded; 7 query errors, first: boom"
    assert audit.verdict(a, {**b, "queries": 3}) == "ok; 7 query errors, first: boom"
    assert audit.verdict(a, share_row("0-11", not_loaded=True)) == "not measured: not loaded"


def test_placements_of_one_size_stay_apart_and_a_lone_failure_shows_its_error():
    rows = [share_row("0-3"), share_row("4-7", threads_load=30)]
    assert "follows the visible CPUs" in audit.share_table(rows)
    assert "not measured: it broke" in audit.share_table([share_row("0-3", error="it broke")])


def test_a_scope_that_times_out_is_stopped_by_name(monkeypatch, tmp_path):
    stopped = []
    monkeypatch.setattr(audit, "SCOPE_TIMEOUT_S", 0.2)
    monkeypatch.setattr(audit, "scope_command", lambda *a: ["sleep", "30"])
    monkeypatch.setattr(audit, "stop_scope", lambda unit: stopped.append(unit) or False)
    row = audit.measure_scope("sqlite", "default", "sqlite", "0-1", 1, str(tmp_path))
    assert (
        stopped and stopped[0].startswith("audit-sqlite-") and row["removed"] is False and "timed out" in row["error"]
    )


def test_more_client_connections_alone_are_not_a_pool_that_follows_the_cpus():
    small = {"threads_idle": 30, "threads_load": 40, "thread_names": {"conn#": 5, "worker": 35}, "share": 2}
    large = {"threads_idle": 30, "threads_load": 46, "thread_names": {"conn#": 11, "worker": 35}, "share": 2}
    assert audit.pools_verdict(small, large) == "ok"
    large = {"threads_idle": 30, "threads_load": 46, "thread_names": {"conn#": 5, "worker": 41}, "share": 2}
    assert audit.pools_verdict(small, large) == "follows the visible CPUs (`worker` 35->41)"


def test_the_humemdb_server_probe_is_refused_where_no_scope_probe_runs(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(sys, "argv", ["audit", "run", "--only", "humemdb-server", "--out", str(tmp_path / "a.jsonl")])
    with pytest.raises(SystemExit) as stopped:
        audit.main()
    assert stopped.value.code == 2 and "--share" in capsys.readouterr().err
