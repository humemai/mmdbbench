"""An equal budget must contain every declared process, regardless of engine or transport."""

from argparse import Namespace
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cell_budget as budget


@pytest.fixture
def cell(tmp_path):
    proc, root = tmp_path / "proc", tmp_path / "cgroups"
    args = Namespace(
        parent="/app.slice/mmdb-test.slice",
        cpus="0-3",
        cores=2,
        memory_mib=64,
        clients=2,
        servers=2,
        client=[1, 2],
        server=[3, 4],
    )
    parent = root / args.parent[1:]
    parent.mkdir(parents=True)
    (parent / "cpu.max").write_text("20000 10000")
    (parent / "memory.max").write_text(str(64 << 20))
    (parent / "cgroup.subtree_control").write_text("cpu memory")
    (parent / "memory.high").write_text("max")
    for key in ("memory.swap.max", "memory.swap.current"):
        (parent / key).write_text("0")
    for group in (parent.parent, parent / "clients", parent / "db", parent / "search"):
        group.mkdir(exist_ok=True)
        (group / "cpu.max").write_text("max 100000")
        (group / "memory.max").write_text("max")
        (group / "memory.high").write_text("max")
    for pid, child in enumerate(("clients", "clients", "db", "search"), 1):
        p = proc / str(pid)
        p.mkdir(parents=True)
        (p / "stat").write_text(f"{pid} (a) b) S " + "0 " * 18 + "123")
        (p / "status").write_bytes(b"Name:\t\xc3\x0bTgid: 0\n" + f"Tgid: {pid}\nCpus_allowed_list: 0,1,2,3".encode())
        (p / "cgroup").write_text(f"1:net_cls:/\n0::{args.parent}/{child}\n")
    return args, proc, root


def test_scheduled_driver_verifies_its_own_scope_only(cell):
    args, proc, root = cell
    scope = "mmdb-abcd.scope"
    (root / args.parent[1:]).rename(root / "app.slice" / scope)
    (proc / "1/cgroup").write_text(f"0::/app.slice/{scope}\n")
    env = {
        budget.hostjob.DRIVER_SCOPE_ENV: scope,
        "MMDB_HELPER_CPUS": "0-3",
        "MMDB_CELL_CORES": "2",
        "TABLELANES_MEM_LIMIT_MB": "64",
    }
    evidence = budget.check_driver(env, 1, proc, root)
    assert evidence["group"] == "/app.slice/mmdb-abcd.scope"
    assert evidence["cpus"] == "0,1,2,3"
    assert evidence["limits"]["memory.max"] == str(64 << 20)
    assert evidence["limits"]["cpu.max"] == "20000 10000"
    assert "servers" not in evidence
    with pytest.raises(budget.Rejected, match="PID 3 .* outside"):
        budget.check_driver(env, 1, proc, root, server_pid=3)
    (proc / "3/cgroup").write_text(f"0::/app.slice/{scope}\n")
    pair = budget.check_driver(env, 1, proc, root, server_pid=3)
    assert pair.pop("server") == budget._member(proc, 3)
    assert pair == evidence
    (proc / "3/status").write_text("Tgid: 3\nCpus_allowed_list: 0\n")
    with pytest.raises(budget.Rejected, match="CPU mask"):
        budget.check_driver(env, 1, proc, root, server_pid=3)
    for key, value, error in [
        (budget.hostjob.DRIVER_SCOPE_ENV, "mmdb-other.scope", "driver is in"),
        ("MMDB_HELPER_CPUS", "0-1", "CPU mask"),
        ("MMDB_CELL_CORES", "1", "cpu.max"),
        ("TABLELANES_MEM_LIMIT_MB", "128", "memory.max"),
    ]:
        with pytest.raises(ValueError, match=error):
            budget.check_driver({**env, key: value}, 1, proc, root)
    (root / "app.slice/cpu.max").write_text("10000 10000")
    with pytest.raises(ValueError, match="tighter cpu.max"):
        budget.check_driver(env, 1, proc, root)


def test_placement_smaller_than_quota_can_still_emit_a_budget_failure(monkeypatch):
    monkeypatch.setenv(budget.hostjob.DRIVER_SCOPE_ENV, "mmdb-abcd.scope")
    monkeypatch.setenv("MMDB_HELPER_CPUS", "0-3")
    monkeypatch.setenv("MMDB_CELL_CORES", "2")
    monkeypatch.setattr(budget.os, "sched_getaffinity", lambda _: {0})
    assert budget.hostjob.cell_fields()["cell_cores"] == 2


def test_unscoped_smoke_has_no_driver_evidence(monkeypatch):
    monkeypatch.delenv(budget.hostjob.DRIVER_SCOPE_ENV, raising=False)
    assert budget.driver_fields() == {}


def test_one_container_requires_the_exact_deployment(cell):
    args, proc, root = cell
    scope = "/system.slice/docker-" + "a" * 64 + ".scope"
    (root / "app.slice").rename(root / "system.slice")
    (root / "system.slice/mmdb-test.slice").rename(root / scope[1:])
    args.parent = scope
    for pid in args.client + args.server:
        (proc / str(pid) / "cgroup").write_text(f"0::{scope}\n")
    assert budget.check(*cell)["servers"][1]["group"] == scope
    other = "/system.slice/docker-" + "b" * 64 + ".scope"
    (proc / "4/cgroup").write_text(f"0::{other}\n")
    with pytest.raises(ValueError, match="PID 4 .* outside"):
        budget.check(*cell)


@pytest.mark.parametrize(
    "parent",
    [
        "/system.slice",
        "/system.slice/docker-abc.scope",
        "/system.slice/docker-" + "g" * 64 + ".scope",
        "/app.slice/docker-" + "a" * 64 + ".scope",
        "/system.slice/docker-" + "a" * 64 + ".slice",
    ],
)
def test_docker_scope_requires_a_full_id_and_exact_path(cell, parent):
    cell[0].parent = parent
    with pytest.raises(ValueError, match="dedicated"):
        budget.check(*cell)


def test_composed(cell):
    evidence = budget.check(*cell)
    assert [s["pid"] for s in evidence["servers"]] == [3, 4]
    assert evidence["clients"][1]["start_ticks"] == 123
    assert evidence["limits"]["memory.max"] == str(64 << 20)


@pytest.mark.parametrize("servers", [0, 1])
def test_embedded_or_native_server(cell, servers):
    args, proc, _ = cell
    args.clients, args.client = 1, [1]
    args.servers, args.server = servers, [3][:servers]
    for pid in args.client + args.server:
        (proc / str(pid) / "cgroup").write_text(f"0::{args.parent}")
    assert len(budget.check(*cell)["servers"]) == servers


def test_separate_matching_allowance(cell):
    args, proc, root = cell
    sibling = root / "app.slice/mmdb-other.scope"
    sibling.mkdir()
    for control in ("cpu.max", "memory.max", "memory.swap.max", "memory.swap.current"):
        (sibling / control).write_text((root / args.parent[1:] / control).read_text())
    (proc / "4/cgroup").write_text("0::/app.slice/mmdb-other.scope")
    with pytest.raises(ValueError, match="PID 4 .* outside"):
        budget.check(*cell)


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("cpu.max", "200000 100000"),
        ("cpu.max", "max 10000"),
        ("memory.max", "max"),
        ("memory.swap.max", "max"),
        ("memory.swap.current", "4096"),
        ("db/cpu.max", "15000 10000"),
        ("clients/memory.max", "4096"),
        ("../cpu.max", "100000 100000"),
        ("memory.high", "2048"),
        ("db/memory.high", "2048"),
        ("../memory.high", "2048"),
    ],
)
def test_wrong_limits(cell, key, value):
    args, _, root = cell
    (root / args.parent[1:] / key).write_text(value)
    with pytest.raises(ValueError, match="cpu.max|memory"):
        budget.check(*cell)


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("parent", "/"),
        ("parent", "/app.slice"),
        ("parent", "/../mmdb-foo.scope"),
        ("server", [3]),
        ("server", [3, 2]),
        ("client", [1]),
        ("cores", 5),
        ("cpus", "0-1"),
        ("cpus", "3-0"),
        ("memory_mib", 0),
    ],
)
def test_wrong_declaration(cell, key, value):
    setattr(cell[0], key, value)
    with pytest.raises(ValueError):
        budget.check(*cell)


def test_missing_control(cell):
    args, _, root = cell
    (root / args.parent[1:] / "cpu.max").unlink()
    with pytest.raises(FileNotFoundError):
        budget.check(*cell)


def test_inherited_controllers(cell):
    args, _, root = cell
    parent = root / args.parent[1:]
    (parent / "cgroup.subtree_control").write_text("")
    for group in ("clients", "db", "search"):
        for control in ("cpu.max", "memory.max", "memory.high"):
            (parent / group / control).unlink()
    assert budget.check(*cell)["limits"]["cpu.max"] == "20000 10000"
    (parent / "cgroup.subtree_control").write_text("cpu")
    with pytest.raises(FileNotFoundError):
        budget.check(*cell)


def test_thread_is_not_another_server(cell):
    (cell[1] / "4/status").write_text("Tgid: 1\nCpus_allowed_list: 0-3")
    with pytest.raises(ValueError, match="thread"):
        budget.check(*cell)


def test_server_changes_placement_during_check(cell, monkeypatch):
    read = budget._member

    def narrow(proc, pid):
        member = read(proc, pid)
        if pid == 4:
            (proc / "4/status").write_text("Tgid: 4\nCpus_allowed_list: 0\n")
        return member

    monkeypatch.setattr(budget, "_member", narrow)
    with pytest.raises(budget.Rejected, match="placement"):
        budget.check(*cell)


def test_restarted_server(cell, monkeypatch):
    args, proc, _ = cell
    read = budget._member

    def restart(proc, pid):
        member = read(proc, pid)
        if pid == 4:
            (proc / "4/stat").write_text("4 (new) S " + "0 " * 18 + "456")
        return member

    monkeypatch.setattr(budget, "_member", restart)
    with pytest.raises(ValueError, match="identity") as err:
        budget.check(*cell)
    assert not isinstance(err.value, budget.Rejected)
    assert budget.check(*cell)["servers"][1]["start_ticks"] == 456
    (proc / "4/cgroup").write_text("0::/system.slice/docker-abc.scope")
    with pytest.raises(ValueError, match="outside"):
        budget.check(*cell)


@pytest.mark.parametrize("separator", ["\r", "\x0b", "\u2028"])
def test_sibling_name_is_not_truncated(cell, separator):
    args, proc, _ = cell
    (proc / "4/cgroup").write_text(f"0::{args.parent}{separator}other\n")
    with pytest.raises(ValueError, match="outside"):
        budget.check(*cell)
