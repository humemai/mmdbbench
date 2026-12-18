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
