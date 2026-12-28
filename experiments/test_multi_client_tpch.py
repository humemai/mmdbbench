"""Small independent SQL probes of the shared-store TPC-H driver. No downloaded data in CI."""

from contextlib import nullcontext
from hashlib import sha256
from pathlib import Path
import sys
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import multi_client_tpch as pilot  # noqa: E402


class Cell:
    def __init__(self):
        self.checks = []

    def check(self, pid):
        self.checks.append(pid)

    def cpu_window(self):
        return nullcontext({"usage_usec": 1})


@pytest.fixture
def probes(monkeypatch):
    queries = {
        15: {
            "stmts": [
                "create view revenue0 as select * from lineitem where l_shipdate = date '1996-01-01'",
                "select s_suppkey, s_name, s_address, s_phone, l_extendedprice from supplier join revenue0 on s_suppkey=l_suppkey",
                "drop view revenue0",
            ]
        },
        17: {
            "stmts": [
                "select l_extendedprice/7.0 from lineitem join part on p_partkey=l_partkey where p_brand='Brand#23' and l_quantity=1"
            ]
        },
    }
    for n, q in queries.items():
        monkeypatch.setitem(pilot.DIGEST, n, sha256("\0".join(q["stmts"]).encode()).hexdigest())
    monkeypatch.setattr(pilot.tc.tpch, "load_queries", lambda directory: queries)
    return queries


@pytest.mark.parametrize("backend", ["sqlite", "humemdb", "humemdb_http"])
def test_distinct_bindings_and_one_approval_per_store(probes, backend):
    cell = Cell()
    rows = list(pilot.pilot(backend, 4, cell=cell, directory=None))
    assert len(cell.checks) == 2 and all(bool(pid) == (backend == "humemdb_http") for pid in cell.checks)
    assert [r["mode"] for r in rows] == ["q15", "q17"]
    for row in rows:
        assert row["ok"], row
        assert row["connections"] == row["successful"] == row["final_snapshots_verified"] == 4
        assert row["shared_cpu"]["usage_usec"] == 1


def test_reject_changed_script(probes):
    probes[15]["stmts"].pop()
    with pytest.raises(ValueError, match="validation statements"):
        pilot.cases(probes, 15)


def test_wrong_answer_and_leak_survive_cleanup(probes, monkeypatch):
    original = pilot.cases

    def broken(queries, number):
        cases = original(queries, number)
        sql, answer = cases[0]
        if number == 15:
            sql.pop()
        else:
            answer[0][0] = None
        return cases

    monkeypatch.setattr(pilot, "cases", broken)
    leaked, wrong = pilot.pilot("sqlite", 2, cell=Cell(), directory=None)
    assert not leaked["ok"] and any("Q15 view leaked" in e for e in leaked["errors"])
    assert not wrong["ok"] and wrong["failed"] == 1
    assert any("Q17 binding 0" in e for e in wrong["errors"])


def test_preserve_trial_when_accounting_and_shutdown_fail(probes, monkeypatch):
    from contextlib import contextmanager

    original = pilot.store

    @contextmanager
    def fail_shutdown(*args):
        with original(*args) as connect:
            yield connect
        error = RuntimeError("server exited")
        error.add_note("HumemDB cleanup: diagnostic")
        raise error

    @contextmanager
    def fail_accounting():
        yield {"incomplete": True}
        raise RuntimeError("counter decreased")

    cell = Cell()
    monkeypatch.setattr(pilot, "store", fail_shutdown)
    monkeypatch.setattr(cell, "cpu_window", fail_accounting)
    row = next(pilot.pilot("sqlite", 2, cell=cell, directory=None))
    assert not row["ok"] and "shared_cpu" not in row
    assert row["successful"] == row["attempted"] == 2
    assert row["errors"] == [
        "CPU accounting: counter decreased",
        "cleanup: server exited",
        "HumemDB cleanup: diagnostic",
    ]


def test_setup_failure_cannot_reuse_previous_trial(probes, monkeypatch):
    from contextlib import contextmanager

    original = pilot.store

    @contextmanager
    def fail_second(filename, backend, cell, initial, number, bindings):
        if number == 17:
            raise RuntimeError("startup failed")
        with original(filename, backend, cell, initial, number, bindings) as connect:
            yield connect

    monkeypatch.setattr(pilot, "store", fail_second)
    trials = pilot.pilot("sqlite", 1, cell=Cell(), directory=None)
    assert next(trials)["ok"]
    with pytest.raises(RuntimeError, match="startup failed"):
        next(trials)
