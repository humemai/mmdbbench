"""The shared pilot must check each live process before releasing the driver."""

from argparse import Namespace
import io
import json
import csv
from pathlib import Path
import signal
import subprocess
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import shared_pilot as pilot

CID = "a" * 64


def test_map_only_live_container_processes(tmp_path, monkeypatch):
    proc = tmp_path / "proc"
    group = tmp_path / f"system.slice/docker-{CID}.scope"
    group.mkdir(parents=True)
    (group / "cgroup.procs").write_text("55\n56\n57\n")
    for host, local in ((55, 2), (56, 9), (57, 14), (9, 9)):
        directory = proc / str(host)
        directory.mkdir(parents=True)
        (directory / "status").write_text(f"NSpid:\t{host}\t{local}\n")
    monkeypatch.setenv("MMDB_CELL_CORES", "2")
    monkeypatch.setattr(pilot.cell_budget, "check", lambda args, **kw: args)
    request = {"driver": 2, "server": 9}
    args = pilot.verify(CID, "redis", "0-3", request, proc, tmp_path)
    assert args.client == [55] and args.server == [56]
    assert args.parent == f"/system.slice/docker-{CID}.scope"
    assert (args.cores, args.memory_mib) == (2, 2048)
    with pytest.raises(ValueError, match="service count"):
        pilot.verify(CID, "redis", "0-3", dict(request, server=None), proc, tmp_path)
    pg = dict(request, connection=14)
    args = pilot.verify(CID, "postgresql", "0-3", pg, proc, tmp_path)
    assert args.servers == 2 and args.server == [56, 57]
    with pytest.raises(ValueError, match="missing"):
        pilot.verify(CID, "postgresql", "0-3", dict(pg, connection=15), proc, tmp_path)
    (group / "cgroup.procs").write_text("55\n57\n")
    with pytest.raises(ValueError, match="missing"):
        pilot.verify(CID, "redis", "0-3", request, proc, tmp_path)


def verified(cid, backend, mask, request):
    return {
        "clients": [{"pid": request["driver"], "start_ticks": request.get("driver_start", 10)}],
        "servers": [{"pid": request["server"], "start_ticks": request.get("server_start", 20)}],
    }


def test_cold_postgres_needs_the_query_connection_before_approval(monkeypatch):
    args = Namespace(backend="postgresql", clients=[1], tpch_streams=["t", "a"], cold_query=15)
    monkeypatch.setattr(pilot, "verify", verified)
    checks = [{"driver": 2, "server": 3, "connection": 9}, {"driver": 2, "server": 4}]
    child = Namespace(stdout=map(json.dumps, checks), stdin=io.StringIO(), wait=lambda: 0)
    with pytest.raises(ValueError, match="connection count"):
        pilot.relay(child, CID, args, "0-3")
    assert child.stdin.getvalue() == "ok\n"


@pytest.mark.parametrize("transactions", [True, False])
def test_small_postgres_shared_memory_stops_before_load(monkeypatch, transactions):
    args = Namespace(
        backend="postgresql",
        clients=[1],
        tpch_streams=None if transactions else ["t", "a"],
        tpcc_warehouses=1 if transactions else None,
        cold_query=None if transactions else 15,
    )
    monkeypatch.setattr(pilot.os, "nice", lambda *_: None)
    monkeypatch.setattr(pilot.os, "statvfs", lambda *_: Namespace(f_frsize=4096, f_blocks=16384))
    with pytest.raises(RuntimeError, match="/dev/shm capacity"):
        pilot.inside(args)


@pytest.mark.parametrize(
    "arguments",
    [
        ["sqlite", "--tpcc-warehouses", "1"],
        ["sqlite", "--lifecycle", "steady"],
        ["postgresql", "--time-series", "read"],
        ["timescaledb"],
        ["surrealdb_server"],
        ["surrealdb", "--time-series", "read"],
        ["sqlite", "--document"],
        ["surrealdb_server", "--document"],
        ["surrealdb", "--document", "--time-series", "read"],
        ["sqlite", "--text"],
        ["surrealdb", "--text", "--document"],
        ["timescaledb", "--time-series", "read", "--lifecycle", "steady"],
        ["postgresql", "--lifecycle", "writers", "--lane-retries"],
        ["postgresql", "--lifecycle", "steady", "--tpcc-warehouses", "1"],
        ["postgresql", "--tpcc-full"],
        ["postgresql", "--lane-retries"],
        ["postgresql", "--tpcc-warehouses", "2", "--cold-query", "1"],
        ["postgresql", "--tpcc-warehouses", "1", "--tpch-dir", "/data"],
    ],
)
def test_reject_incompatible_transaction_options(monkeypatch, arguments):
    monkeypatch.setattr(sys, "argv", ["shared_pilot.py", *arguments])
    with pytest.raises(SystemExit) as exc:
        pilot.main()
    assert exc.value.code == 2


@pytest.mark.parametrize("name", ["TABLELANES_PG_IMAGE", "LIFELANE_PG_IMAGE"])
def test_lifecycle_pilot_refuses_image_override(monkeypatch, name):
    monkeypatch.setenv(name, "other")
    with pytest.raises(ValueError, match="pinned PostgreSQL"):
        pilot.launch(Namespace(backend="postgresql", lifecycle="writers"), None, "0,1")


@pytest.mark.parametrize("name", ["TABLELANES_SURREALDB_IMAGE", "KV_SURREALDB_IMAGE"])
def test_served_surreal_refuses_image_override(monkeypatch, name):
    monkeypatch.setenv(name, "other")
    with pytest.raises(ValueError, match="pinned SurrealDB"):
        pilot.launch(Namespace(backend="surrealdb_server", time_series="windows"), None, "0,1")


@pytest.mark.parametrize("name", ["DOCLANES_SURREALDB_IMAGE", "KV_SURREALDB_IMAGE"])
def test_document_pilot_refuses_image_override(monkeypatch, name):
    monkeypatch.setenv(name, "other")
    with pytest.raises(ValueError, match="pinned SurrealDB"):
        pilot.launch(Namespace(backend="surrealdb", document=True), None, "0,1")


@pytest.mark.parametrize("name", ["TABLELANES_ARANGO_IMAGE", "KV_ARANGODB_IMAGE"])
def test_arango_time_series_refuses_image_override(monkeypatch, name):
    monkeypatch.setenv(name, "other")
    with pytest.raises(ValueError, match="pinned ArangoDB"):
        pilot.launch(Namespace(backend="arangodb", time_series="windows"), None, "0,1")


def test_time_series_pilot_refuses_image_override(monkeypatch):
    monkeypatch.setenv("TSLANE_TIMESCALE_IMAGE", "other")
    with pytest.raises(ValueError, match="pinned TimescaleDB"):
        pilot.launch(Namespace(backend="timescaledb", time_series="windows"), None, "0,1")


def test_transaction_pilot_refuses_image_override(monkeypatch):
    monkeypatch.setenv("TABLELANES_PG_IMAGE", "other")
    args = Namespace(backend="postgresql", tpcc_warehouses=1)
    with pytest.raises(ValueError, match="pinned PostgreSQL"):
        pilot.launch(args, None, "0,1")


@pytest.mark.parametrize("streams", [None, ["data", "bundle"]])
@pytest.mark.parametrize(
    ("change", "error"),
    [
        ({"server": 3}, "server did not change"),
        ({"driver": 5}, "driver changed"),
        ({"driver_start": 11}, "driver changed"),
        ({"server": 3, "server_start": 21}, None),
    ],
)
def test_restart_checks_host_identities_before_approval(monkeypatch, streams, change, error):
    args = Namespace(backend="humemdb_http", clients=[1], tpch_streams=streams)
    checks = [{"driver": 2, "server": 3}, {"driver": 2, "server": 4, **change}]
    child = Namespace(stdout=map(json.dumps, checks), stdin=io.StringIO(), wait=lambda: 0)
    monkeypatch.setattr(pilot, "verify", verified)
    # A reused PID with a new start time passes both checks. No trial result follows.
    with pytest.raises(ValueError if error else RuntimeError, match=error or "incomplete shared pilot"):
        pilot.relay(child, CID, args, "0-3")
    assert child.stdin.getvalue() == "ok\n" * (1 if error else 2)


@pytest.mark.parametrize(
    "backend,ts",
    [
        ("humemdb_http", None),
        ("surrealdb", None),
        ("arangodb", None),
        ("surrealdb_server", "windows"),
        ("arangodb", "ordered"),
        ("arcadedb_server", None),
        ("arcadedb_server_native", None),
        ("arcadedb_server", "append"),
        ("arcadedb_server_native", "read"),
    ],
)
def test_restart_requires_second_approval(monkeypatch, capsys, backend, ts):
    args = Namespace(backend=backend, clients=[1], time_series=ts)
    messages = []
    for mode, *_ in [(ts,)] if ts else pilot.multi_client.plans(1):
        messages.extend([{"driver": 2, "server": 3}, {"driver": 2, "server": 4}])
        messages.append({"backend": args.backend, "clients": 1, "mode": mode, "ok": True, "restart_verified": True})

    def run():
        child = Namespace(stdout=map(json.dumps, messages), stdin=io.StringIO(), wait=lambda: 0)
        pilot.relay(child, CID, args, "0-3")
        return child.stdin.getvalue()

    monkeypatch.setattr(pilot, "verify", verified)
    assert run() == "ok\n" * (2 if ts else 6)
    rows = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert all([c["servers"][0]["pid"] for c in r["budget_checks"]] == [3, 4] for r in rows)
    if backend in pilot.RESTART:
        messages[2]["restart_verified"] = False
        with pytest.raises(ValueError, match="restart snapshot"):
            run()
        messages[2]["restart_verified"] = True
    del messages[1]
    with pytest.raises(ValueError, match="budget checks"):
        run()
    assert not capsys.readouterr().out


def test_early_server_exit_includes_the_startup_error(tmp_path, capsys):
    errors = []
    cmd = [sys.executable, "-c", "import sys; sys.exit('store unavailable')"]
    with (tmp_path / "log").open("w+b") as log, pilot.Cell.process(tmp_path, cmd, errors, log=log) as server:
        assert server.wait(timeout=10) == 1
    assert errors and "store unavailable" in capsys.readouterr().err


def test_failed_preflight_never_releases_the_driver(monkeypatch):
    def reject(*args):
        raise ValueError("outside budget")

    monkeypatch.setattr(pilot, "verify", reject)
    child = Namespace(stdout=['{"driver": 2, "server": 3}'], stdin=io.StringIO())
    with pytest.raises(ValueError, match="outside budget"):
        pilot.relay(child, CID, Namespace(backend="redis", clients=[1]), "0-3")
    assert not child.stdin.getvalue()


def test_cleanup_after_interrupted_start(monkeypatch):
    _, engines = pilot.multi_client.kv_modules()
    calls = []
    monkeypatch.setattr(pilot, "create_command", lambda *a, **kw: ["docker", "create"])
    monkeypatch.setattr(subprocess, "check_output", lambda *a, **kw: CID + "\n")

    def cancel(*args, **kwargs):
        raise SystemExit(128 + signal.SIGTERM)

    monkeypatch.setattr(subprocess, "Popen", cancel)
    monkeypatch.setattr(subprocess, "run", lambda cmd, **kw: calls.append(cmd))
    with pytest.raises(SystemExit):
        pilot.launch(Namespace(backend="redis"), engines, "0-3")
    assert calls == [["docker", "rm", "-fv", CID]]


@pytest.mark.parametrize("failed", [True, False])
def test_arango_loader_is_private_and_cleaned(monkeypatch, tmp_path, failed):
    _, engines = pilot.multi_client.kv_modules()
    args = Namespace(backend="arangodb", clients=[1])
    monkeypatch.setattr(pilot, "distribution", lambda _: Namespace(locate_file=lambda _: tmp_path / "site-packages"))
    monkeypatch.setattr(sys, "base_prefix", str(tmp_path / "cpython-test"))
    runtime = Path(sys.base_prefix) / "bin"
    runtime.mkdir(parents=True)
    (runtime / f"python{sys.version_info.major}.{sys.version_info.minor}").touch()
    monkeypatch.setenv("MMDB_CELL_CORES", "2")
    calls = []

    def create(cmd, **kwargs):
        assert cmd[-2:] == [pilot.BASE, "true"] and "--pull=never" in cmd
        return CID

    def run(cmd, **kwargs):
        calls.append(cmd)
        if cmd[1] == "cp":
            Path(cmd[-1]).mkdir()
            if failed:
                raise subprocess.TimeoutExpired(cmd, 60)

    def launch(args, engines, mask, *, libraries):
        assert libraries.is_dir() and calls[-1] == ["docker", "rm", "-v", CID]
        cmd = pilot.create_command(args, engines, mask, libraries=libraries)
        assert f'type=bind,"src={libraries}",dst=/glibc,readonly' in cmd
        start = cmd.index("--entrypoint")
        assert cmd[start + 1 : start + 5] == [
            "/glibc/ld-linux-x86-64.so.2",
            engines.ARANGO_IMAGE,
            "--library-path",
            "/glibc:/runtime/lib",
        ]
        assert not any("LD_LIBRARY_PATH" in a for a in cmd)
        assert "NO_PROXY=127.0.0.1" in cmd and "no_proxy=127.0.0.1" in cmd

    monkeypatch.setattr(subprocess, "check_output", create)
    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setattr(pilot, "_launch", launch)
    if failed:
        with pytest.raises(subprocess.TimeoutExpired):
            pilot.launch(args, engines, "0-3")
    else:
        pilot.launch(args, engines, "0-3")
    assert calls[-1] == ["docker", "rm", "-v", CID]
    assert not Path(calls[0][-1]).exists()


def test_exiting_helper_is_optional_but_a_missing_server_is_fatal(tmp_path, monkeypatch):
    group = tmp_path / f"system.slice/docker-{CID}.scope"
    group.mkdir(parents=True)
    (group / "cgroup.procs").write_text("55\n56\n57\n")
    gone = {56}

    def status(file, **kwargs):
        if file.name == "cgroup.procs":
            return "55\n56\n57\n"
        pid = int(file.parent.name)
        if pid in gone:
            raise ProcessLookupError
        return f"NSpid:\t{pid}\t{pid - 50}\n"

    monkeypatch.setattr(Path, "read_text", status)
    monkeypatch.setenv("MMDB_CELL_CORES", "2")
    monkeypatch.setattr(pilot.cell_budget, "check", lambda args, **kw: args)
    args = (CID, "redis", "0-3", {"driver": 5, "server": 7}, tmp_path, tmp_path)
    assert pilot.verify(*args).server == [57]
    gone.add(57)
    with pytest.raises(ValueError, match="missing"):
        pilot.verify(*args)


def test_store_mount_uses_exact_mountpoint_on_same_device(tmp_path):
    info = tmp_path / "mountinfo"
    info.write_text("1 0 8:1 / / rw - ext4 /dev/sda1 rw\n2 1 8:1 /store /store2 rw - ext4 /dev/sda1 rw\n")
    assert not pilot.store_mounted(info)
    with info.open("a") as f:
        f.write("3 1 8:1 /private /store rw - ext4 /dev/sda1 rw\n")
    assert pilot.store_mounted(info)


def test_private_store_lifetime(tmp_path, monkeypatch):
    _, engines = pilot.multi_client.kv_modules()
    parent = tmp_path / 'ssd,"quoted"'
    parent.mkdir()
    sentinel = parent / "existing"
    sentinel.write_text("keep")
    args = Namespace(backend="sqlite", clients=[1], store_parent=parent, tpch_dir=tmp_path)
    monkeypatch.setattr(pilot.pagecache, "check_placement", lambda path: "ext4")
    monkeypatch.setattr(pilot, "distribution", lambda _: Namespace(locate_file=lambda _: tmp_path / "site-packages"))
    monkeypatch.setattr(sys, "base_prefix", str(tmp_path / "cpython-test"))
    runtime = Path(sys.base_prefix) / "bin"
    runtime.mkdir(parents=True)
    (runtime / f"python{sys.version_info.major}.{sys.version_info.minor}").touch()
    monkeypatch.setenv("MMDB_CELL_CORES", "1")
    stores = []

    def create(cmd, **kwargs):
        (root,) = parent.glob("mmdb-store-*")
        stores.append(root)
        assert root.stat().st_mode & 0o777 == 0o700 and not list(root.iterdir())
        mounts = [cmd[i + 1] for i, flag in enumerate(cmd) if flag == "--mount"]
        writable = [fields for fields in csv.reader(mounts) if "readonly" not in fields]
        assert writable == [["type=bind", f"src={root}", "dst=/store"]]
        assert "--bind-store" in cmd
        return CID

    def cancel(*args, **kwargs):
        (stores[-1] / "fixture.db").touch()
        raise SystemExit(128 + signal.SIGTERM)

    def remove(cmd, **kwargs):
        assert cmd == ["docker", "rm", "-fv", CID]
        assert (stores[-1] / "fixture.db").is_file()
        if len(stores) == 2:
            raise subprocess.CalledProcessError(1, cmd)

    monkeypatch.setattr(subprocess, "check_output", create)
    monkeypatch.setattr(subprocess, "Popen", cancel)
    monkeypatch.setattr(subprocess, "run", remove)
    with pytest.raises(SystemExit):
        pilot.launch(args, engines, "0-3")
    assert not stores[0].exists()
    with pytest.raises(subprocess.CalledProcessError):
        pilot.launch(args, engines, "0-3")
    assert (stores[1] / "fixture.db").is_file()
    assert sentinel.read_text() == "keep"


def test_http_stream_needs_budget_checks_for_load_and_reopen(monkeypatch, capsys):
    args = Namespace(backend="humemdb_http", clients=[1], tpch_streams=["data", "bundle"])
    messages = [{"driver": 2, "server": 3}, {"backend": args.backend, "clients": 1, "mode": "tpch", "ok": True}]
    monkeypatch.setattr(pilot, "verify", verified)

    def run():
        child = Namespace(stdout=map(json.dumps, messages), stdin=io.StringIO(), wait=lambda: 0)
        pilot.relay(child, CID, args, "0-3")

    with pytest.raises(ValueError, match="budget checks"):
        run()
    messages.insert(1, {"driver": 2, "server": 4})
    run()
    row = json.loads(capsys.readouterr().out)
    assert [c["servers"][0]["pid"] for c in row["budget_checks"]] == [3, 4]


@pytest.mark.parametrize("mode", ["tpch", "tpcc", "steady", "writers", "read", "append", "ordered", "windows"])
def test_postgres_stream_checks_each_process_on_one_postmaster(monkeypatch, capsys, mode):
    kwargs = {"tpch_streams": ["tables", "refs"]} if mode == "tpch" else {"tpcc_warehouses": 1}
    if mode in ("steady", "writers"):
        kwargs = {"lifecycle": mode}
    ts = mode in ("read", "append", "ordered", "windows")
    if ts:
        kwargs = {"time_series": mode}
    args = Namespace(backend="timescaledb" if ts else "postgresql", clients=[1, 4], **kwargs)
    messages = []
    for count in args.clients:
        messages.extend({"driver": 2, "server": 3, "connection": 10 + i} for i in range(count + 2))
        messages.append({"backend": args.backend, "clients": count, "mode": mode, "ok": True})

    def check(cid, backend, mask, request):
        result = verified(cid, backend, mask, request)
        result["servers"].append({"pid": request["connection"], "start_ticks": 19})
        return result

    monkeypatch.setattr(pilot, "verify", check)

    def run(rows, code=0):
        child = Namespace(stdout=map(json.dumps, rows), stdin=io.StringIO(), wait=lambda: code)
        pilot.relay(child, CID, args, "0-3")
        return child.stdin.getvalue()

    assert run(messages) == "ok\n" * 9
    rows = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert [len(row["budget_checks"]) for row in rows] == [3, 6]
    if mode == "tpcc":
        conflict = [*messages[:3], dict(messages[3], ok=False), *messages[4:]]
        with pytest.raises(SystemExit) as exc:
            run(conflict, code=1)
        assert exc.value.code == 1
        assert [json.loads(line)["ok"] for line in capsys.readouterr().out.splitlines()] == [False, True]
        with pytest.raises(ValueError, match="budget checks"):
            run(conflict[1:], code=1)
        with pytest.raises(RuntimeError, match="incomplete"):
            run(conflict[:4], code=1)
    for change, reason in [
        ({"server_start": 21}, "postmaster changed"),
        ({"connection": 10}, "repeated PostgreSQL connection"),
        ({"driver_start": 11}, "driver changed"),
    ]:
        with pytest.raises(ValueError, match=reason):
            run([messages[0], dict(messages[1], **change), *messages[2:]])
    with pytest.raises(ValueError, match="connection count"):
        run([{"driver": 2, "server": 3}, *messages[1:]])
    with pytest.raises(ValueError, match="budget checks"):
        run(messages[1:])
    with pytest.raises(ValueError, match="extra budget checks"):
        run([*messages[:3], messages[0], *messages[3:]])


def test_arcade_failed_before_restart_preserves_remaining_trials(monkeypatch, capsys):
    args = Namespace(backend="arcadedb_server", clients=[1])
    messages = []
    for mode in ("read", "disjoint", "hot"):
        ok = mode != "read"
        messages.append({"driver": 2, "server": 3})
        if ok:
            messages.append({"driver": 2, "server": 4})
        messages.append(
            dict(
                backend=args.backend,
                clients=1,
                mode=mode,
                ok=ok,
                restart_verified=ok,
                errors=[] if ok else ["shutdown timed out"],
            )
        )
    monkeypatch.setattr(pilot, "verify", verified)
    child = Namespace(stdout=map(json.dumps, messages), stdin=io.StringIO(), wait=lambda: 1)
    with pytest.raises(SystemExit) as exc:
        pilot.relay(child, CID, args, "0-3")
    assert exc.value.code == 1
    rows = list(map(json.loads, capsys.readouterr().out.splitlines()))
    assert [len(row["budget_checks"]) for row in rows] == [1, 2, 2]
    assert rows[0]["errors"] == ["shutdown timed out"]
    assert child.stdin.getvalue() == "ok\n" * 5


@pytest.mark.parametrize("backend", ["surrealdb", "surrealdb_embedded"])
def test_document_conflict_preserves_remaining_trials(monkeypatch, capsys, backend):
    args = Namespace(backend=backend, clients=[2], document=True)
    served = backend == "surrealdb"
    messages = []
    for cell, mode in pilot.multi_client.DOCUMENT_CASES:
        ok = (cell, mode) != ("D05", "hot")
        messages.append({"driver": 2, "server": 3})
        if served:
            messages.append({"driver": 2, "server": 4})
        messages.append(dict(backend=backend, clients=2, cell=cell, mode=mode, ok=ok, restart_verified=ok))
    monkeypatch.setattr(pilot, "verify", verified)

    def run(rows):
        child = Namespace(stdout=map(json.dumps, rows), stdin=io.StringIO(), wait=lambda: 1)
        pilot.relay(child, CID, args, "0-3")

    with pytest.raises(SystemExit) as exc:
        run(messages)
    assert exc.value.code == 1
    rows = list(map(json.loads, capsys.readouterr().out.splitlines()))
    assert [(row["cell"], row["mode"]) for row in rows] == list(pilot.multi_client.DOCUMENT_CASES)
    assert {len(row["budget_checks"]) for row in rows} == {1 + served}
    assert [row["ok"] for row in rows].count(False) == 1
    # Both hot trials report the same mode. The operation has to match too.
    with pytest.raises(ValueError, match="unexpected trial"):
        run([dict(row, cell="D05") if row.get("cell") == "D04b" else row for row in messages])
    with pytest.raises(ValueError, match="budget checks"):
        run([row for row in messages if "driver" not in row])


@pytest.mark.parametrize("backend", ["arangodb", "surrealdb", "surrealdb_embedded"])
@pytest.mark.parametrize("draws", [True, False])
def test_native_streams_need_the_parameters(monkeypatch, backend, draws):
    seen = []
    monkeypatch.setenv("MMDB_CELL_CORES", "2")
    monkeypatch.setattr(pilot, "launch", lambda args, *_: seen.append(args.native_draws))
    argv = ["shared_pilot.py", backend, "--tpch-streams", "t", "a"] + (["--native-draws", "d"] if draws else [])
    monkeypatch.setattr(sys, "argv", argv)
    if draws:
        assert pilot.main() == 0 and seen == ["d"]
    else:
        with pytest.raises(SystemExit):
            pilot.main()
        assert not seen


@pytest.mark.parametrize(
    "backend,receipts,restart", [("surrealdb", 0, False), ("surrealdb", 1, True), ("surrealdb_embedded", 0, None)]
)
def test_failed_native_stream_still_needs_its_budget_checks(monkeypatch, backend, receipts, restart):
    args = Namespace(backend=backend, clients=[1], tpch_streams=["data", "bundle"], native_draws="draws")
    row = {"backend": backend, "clients": 1, "mode": "tpch", "ok": False}
    if restart is not None:
        row["restart_verified"] = restart
    messages = [{"driver": 2, "server": 3} for _ in range(receipts)] + [row]
    monkeypatch.setattr(pilot, "verify", verified)
    child = Namespace(stdout=map(json.dumps, messages), stdin=io.StringIO(), wait=lambda: 1)
    with pytest.raises(ValueError, match="budget checks"):
        pilot.relay(child, CID, args, "0-3")


@pytest.mark.parametrize("name", ["TABLELANES_ARANGO_IMAGE", "KV_ARANGODB_IMAGE"])
def test_text_pilot_refuses_image_override(monkeypatch, name):
    monkeypatch.setenv(name, "other")
    with pytest.raises(ValueError, match="pinned ArangoDB"):
        pilot.launch(Namespace(backend="arangodb", text=True), None, "0,1")


def test_text_failure_preserves_remaining_trials(monkeypatch, capsys):
    modes = ("read", "T09", "T10", "T11")
    messages = []
    for mode in modes:
        ok = mode != "T10"
        messages += [{"driver": 2, "server": 3}, {"driver": 2, "server": 4}]
        messages.append(dict(backend="arangodb", clients=2, mode=mode, ok=ok, restart_verified=True))
    monkeypatch.setattr(pilot, "verify", verified)
    child = Namespace(stdout=map(json.dumps, messages), stdin=io.StringIO(), wait=lambda: 1)
    with pytest.raises(SystemExit):
        pilot.relay(child, CID, Namespace(backend="arangodb", clients=[2], text=True), "0-3")
    rows = list(map(json.loads, capsys.readouterr().out.splitlines()))
    assert [row["mode"] for row in rows] == list(modes)
    assert [row["ok"] for row in rows] == [True, True, False, True]


@pytest.mark.parametrize("name", ["TABLELANES_SURREALDB_IMAGE", "KV_SURREALDB_IMAGE"])
def test_surreal_text_pilot_refuses_image_override(monkeypatch, name):
    monkeypatch.setenv(name, "other")
    with pytest.raises(ValueError, match="text pilot requires the pinned SurrealDB"):
        pilot.launch(Namespace(backend="surrealdb", text=True), None, "0,1")


def test_failed_trial_that_claims_a_restart_needs_both_budget_checks(monkeypatch):
    row = dict(backend="arangodb", clients=2, mode="read", ok=False, restart_verified=True)
    monkeypatch.setattr(pilot, "verify", verified)
    child = Namespace(stdout=map(json.dumps, [{"driver": 2, "server": 3}, row]), stdin=io.StringIO(), wait=lambda: 1)
    with pytest.raises(ValueError, match="budget checks"):
        pilot.relay(child, CID, Namespace(backend="arangodb", clients=[2], text=True), "0-3")


@pytest.mark.parametrize("flags", [["--document"], ["--document", "--analytics"], ["--graph", "--graph-suite", "snb"]])
@pytest.mark.parametrize("backend", ["arcadedb_embedded", "arcadedb_embedded_native"])
def test_embedded_arcadedb_runs_are_accepted(monkeypatch, backend, flags):
    """The document and the graph checks share these names, so neither one's argument check may reject the other's run."""

    class Accepted(Exception):
        pass

    def stop():
        raise Accepted

    monkeypatch.setattr(pilot.multi_client, "kv_modules", stop)
    monkeypatch.setattr(sys, "argv", ["shared_pilot.py", backend, *flags])
    with pytest.raises(Accepted):
        pilot.main()
