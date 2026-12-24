"""The cell-core audit starts MongoDB the way the lanes do: one member of the replica set rs0, initiated before the load (#761). No Docker: `dx` is replaced."""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import audit_cell_cores as audit  # noqa: E402


def mongo_spec():
    return next(sp for sp in audit.served_specs("10-11") if sp.name == "mongodb")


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
