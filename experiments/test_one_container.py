"""One container for one test (humemai/mmdbbench#1112): the flags of its `docker run`, and which databases have moved into it."""

import argparse
import csv
import glob
import importlib
import json
import os
import platform
import shlex
import signal
import socket
import subprocess
import sys
import time
import types

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "table_lanes"), os.path.join(HERE, "lifecycle_lane")]

import cell_budget  # noqa: E402
import hostjob  # noqa: E402
import one_container  # noqa: E402
import table_core as core  # noqa: E402
import table_engines  # noqa: E402
import table_tpcc  # noqa: E402

CID = "a" * 64


def make(tmp_path, **env):
    work = tmp_path / "work"
    work.mkdir()
    return one_container.command(
        ["nice", "-n", "5", sys.executable, "cli.py"],
        image="image@sha256:" + "0" * 64,
        cidfile=str(work / "run.cid"),
        cpus="0-3",
        memory_mib=2048,
        cores=2,
        python=sys.executable,
        env=env,
        rw=[str(work)],
        labels=("mmdb.table_lanes=1",),
    )


def test_a_refused_priority_raise_still_runs_the_command():
    r = subprocess.run(
        [sys.executable, "-c", one_container.NICE, "-5", sys.executable, "-c", "print('ran')"],
        capture_output=True,
        text=True,
    )
    assert r.returncode == 0 and r.stdout.strip() == "ran"
    assert os.geteuid() == 0 or "nice:" in r.stderr


def test_one_quota_one_memory_ceiling_and_no_swap(tmp_path):
    cmd = make(tmp_path)
    after = {a: b for a, b in zip(cmd, cmd[1:])}
    assert after["--memory"] == after["--memory-swap"] == "2048m"
    assert after["--cpuset-cpus"] == "0-3" and after["--cpu-quota"] == str(2 * hostjob.CPU_PERIOD_US)
    assert after["--entrypoint"] == sys.executable and cmd[-6:] == [  # the niceness is set by Python, in any image
        "image@sha256:" + "0" * 64,
        "-c",
        one_container.NICE,
        "5",
        sys.executable,
        "cli.py",
    ]
    assert {"--network=none", "--pid=host", "--cgroupns=host", "--cap-drop=ALL"} <= set(cmd)


def test_only_the_harness_variables_go_in_and_no_scope_of_the_host(tmp_path):
    cmd = make(tmp_path, TABLELANES_RUN_ID="r", SECRET_TOKEN="x", PATH="/bin", MMDB_DRIVER_SCOPE="mmdb-r.scope")
    env = dict(b.split("=", 1) for a, b in zip(cmd, cmd[1:]) if a == "--env")
    assert env["TABLELANES_RUN_ID"] == "r" and env["MMDB_HELPER_CPUS"] == "0-3"
    assert not {"SECRET_TOKEN", "PATH", "MMDB_DRIVER_SCOPE"} & env.keys()


@pytest.mark.parametrize(
    "group,scope", [(f"/system.slice/docker-{CID}.scope", f"docker-{CID}.scope"), (f"/docker/{CID}", CID)]
)
def test_the_container_names_its_own_scope_under_either_cgroup_driver(tmp_path, group, scope):
    (tmp_path / "id").write_text(CID)
    (tmp_path / "cgroup").write_text(f"0::{group}\n")
    env = {one_container.ID_FILE_ENV: str(tmp_path / "id")}
    one_container.adopt(env, tmp_path / "cgroup")
    assert env[hostjob.DRIVER_SCOPE_ENV] == scope
    (tmp_path / "cgroup").write_text("0::/system.slice/other.scope\n")
    with pytest.raises(ValueError, match="not in that"):
        one_container.adopt(env, tmp_path / "cgroup")
    (tmp_path / "id").write_text("short")
    with pytest.raises(ValueError):
        one_container.adopt(env, tmp_path / "cgroup")


@pytest.mark.parametrize("group", [f"/system.slice/docker-{CID}.scope", f"/docker/{CID}"])
def test_the_budget_of_a_container_is_checked_under_either_cgroup_driver(tmp_path, group):
    proc, root = tmp_path / "proc", tmp_path / "cgroup"
    (proc / "7").mkdir(parents=True)
    (proc / "7" / "stat").write_text("7 (x) " + " ".join(["S", *["1"] * 25]))
    (proc / "7" / "cgroup").write_text(f"0::{group}\n")
    (proc / "7" / "status").write_text("Tgid:\t7\nCpus_allowed_list:\t0-1\n")
    folder = root / group.lstrip("/")
    folder.mkdir(parents=True)
    files = {"cpu.max": "20000 10000", "memory.max": str(2**30), "memory.high": "max"}
    for name, value in {**files, "memory.swap.max": "0", "memory.swap.current": "0"}.items():
        (folder / name).write_text(value)
    name = os.path.basename(group).removeprefix("docker-").removesuffix(".scope")
    env = {
        hostjob.DRIVER_SCOPE_ENV: os.path.basename(group) if group.endswith(".scope") else name,
        hostjob.HELPER_CPUS_ENV: "0-1",
        "TABLELANES_MEM_LIMIT_MB": "1024",
    }
    for parent in list(folder.parents)[: len(folder.relative_to(root).parts) - 1]:
        for key, value in (("cpu.max", "max 10000"), ("memory.max", "max"), ("memory.high", "max")):
            (parent / key).write_text(value)
    assert cell_budget.check_driver(env, 7, proc, root)["group"] == group


def test_the_container_has_the_hosts_name_and_the_published_manifest(tmp_path):
    cmd = make(tmp_path)
    assert cmd[cmd.index("--hostname") + 1] == platform.node()
    assert os.path.samefile(one_container.PUBLISHED_MANIFEST, table_tpcc.MANIFEST)
    path = one_container.PUBLISHED_MANIFEST
    assert f'type=bind,"src={os.path.realpath(path)}",dst={path},readonly' in cmd


def test_a_mount_destination_with_a_comma_stays_one_field(tmp_path):
    spec = one_container.bind('/a,"b', '/a,"b')[1]
    assert next(csv.reader([spec])) == ["type=bind", 'src=/a,"b', 'dst=/a,"b', "readonly"]


@pytest.mark.parametrize("cls", ["ServedPostgres"])
def test_a_class_whose_driver_runs_on_the_host_keeps_a_server_of_its_own(cls):
    sys.path[:0] = [os.path.join(HERE, d) for d in ("key_value_lane", "cross_model_lane", "time_series_lane")]
    c = getattr(table_engines, cls)
    assert c.server_in_scope is False and c._start is not table_engines.PostgresEngine._start
    assert c.stop_server is table_engines.VolumeStore.stop_server


@pytest.mark.parametrize("cli, cls", [("key_value_cli.py", "KVPostgres"), ("cross_model_cli.py", "CmPostgres")])
def test_postgresql_of_the_key_value_and_cross_model_tests_runs_in_the_one_container(cli, cls):
    sys.path[:0] = [os.path.join(HERE, d) for d in ("key_value_lane", "cross_model_lane")]
    module = {"KVPostgres": "key_value_engines", "CmPostgres": "cross_model_engines"}[cls]
    c = getattr(importlib.import_module(module), cls)
    assert c.server_in_scope and c.stop_server is table_engines.ChildServer.stop_server
    assert one_container.image_for(cli, "postgresql") == c.IMAGE
    # the cross-model index build keeps the /dev/shm its server's own container had
    shm = one_container.shm_bytes(cli, "postgresql", 8, 2)
    assert shm == (5 << 30 if cls == "CmPostgres" else table_engines.PG_TABLE_SHM_BYTES)


def test_openalex_takes_the_server_of_its_own():
    sys.path.insert(0, os.path.join(HERE, "table_lanes", "openalex"))
    import oa_engines

    assert type(oa_engines.PostgresOA()._pg) is table_engines.ServedPostgres


def test_a_reload_keeps_the_earlier_store_until_the_new_one_is_whole(tmp_path):
    e, store = table_engines.PostgresEngine(), str(tmp_path / "store")
    first = e.new_golden(store, "p")
    e.save_store(store, first, table_engines.PG_IMAGE)
    second = e.new_golden(store, "p")
    assert second != first and os.path.isdir(first)  # a load that fails here leaves the first one named and whole
    e.save_store(store, second, table_engines.PG_IMAGE)
    assert sorted(os.listdir(store)) == sorted(["store.json", os.path.basename(second)])


def test_a_new_start_in_a_run_folder_replaces_what_an_ended_one_left(tmp_path):
    e, store, run = table_engines.PostgresEngine(), str(tmp_path / "store"), str(tmp_path / "run")
    golden = e.new_golden(store, "p")
    open(os.path.join(golden, "PG_VERSION"), "w").write("19")
    e.save_store(store, golden, table_engines.PG_IMAGE)
    clone = e.clone_store(store, run)
    open(os.path.join(clone, "postmaster.pid"), "w").write("1")
    assert os.listdir(e.clone_store(store, run)) == ["PG_VERSION"]
    assert e.new_run(run, "p") == clone and os.listdir(clone) == []


@pytest.mark.parametrize("warehouses", [0, 1])
def test_copy_reads_an_absolute_quoted_path(monkeypatch, tmp_path, warehouses):
    seen, e = [], table_engines.PostgresEngine()
    if warehouses:
        e.schema = table_tpcc.SCHEMA

    class Cx:
        def execute(self, sql):
            seen.append(sql)
            return self

        def fetchone(self):
            return (0,)

        def close(self):
            pass

    def stop(data, data_dir=None, flags=()):
        seen.append(data_dir)
        raise KeyboardInterrupt

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(e, "_start", stop)
    with pytest.raises(KeyboardInterrupt):
        e.load("it's data", str(tmp_path / "store"))
    folder = seen.pop()
    assert folder == str(tmp_path / "it's data")
    e.load_tables(Cx(), folder)
    copy = next(s for s in seen if s.startswith("COPY"))
    literal = copy.split("FROM PROGRAM " if not warehouses else "FROM ", 1)[1].split(" WITH (", 1)[0]
    value = literal[1:-1].replace("''", "'")
    path = value if warehouses else shlex.split(value)[-1]
    assert os.path.dirname(path) == folder


def test_a_data_directory_is_never_handed_to_docker(monkeypatch):
    calls = []
    monkeypatch.setattr(core, "_remove_detached", lambda c, v: calls.append((c, v)))
    core.remove_server_detached(types.SimpleNamespace(run_vol="/w/run/a b/pgdata", golden_vol="vol"))
    assert calls == [([], ["vol"])]


def test_a_query_that_lost_the_server_to_memory_ends_the_process(monkeypatch, tmp_path):
    ended = []
    monkeypatch.setenv(core.CAP_SLOT_ENV, str(tmp_path / "slot"))
    monkeypatch.setattr(core, "remove_server_detached", lambda eng: None)
    monkeypatch.setattr(core.os, "_exit", ended.append)
    core.reopen_after_kill({"outcome": "out of memory"}, types.SimpleNamespace(server=object()))
    assert ended == [core.OVER_CAP_EXIT]


def step_values(tmp_path, **more):
    return argparse.Namespace(
        cmd="load", backend="postgresql", work=str(tmp_path), data_root=str(tmp_path), mem_gb=2, **more
    )


@pytest.mark.parametrize("cpus,share,cores", [("0-1", None, 2), ("0-3", "2", 2)])
def test_a_step_runs_on_the_cpus_it_was_given(monkeypatch, tmp_path, cpus, share, cores):
    monkeypatch.setattr(one_container, "python_paths", lambda python: [])
    monkeypatch.delenv(hostjob.CELL_CORES_ENV, raising=False)
    if share:
        monkeypatch.setenv(hostjob.CELL_CORES_ENV, share)
    cmd, _ = core._step_container(step_values(tmp_path, cpus=cpus), 2048, "img", str(tmp_path / "c.cid"), ["cli.py"])
    after = dict(zip(cmd, cmd[1:]))
    assert after["--cpuset-cpus"] == cpus and after["--cpu-quota"] == str(cores * hostjob.CPU_PERIOD_US)


@pytest.mark.parametrize(
    "lane,cli,steps",
    [
        ("document_lanes", "document_cli", ["load", "qualify", "capabilities"]),
        ("time_series_lane", "time_series_cli", ["load", "qualify"]),
        ("text_search_lane", "text_search_cli", ["load", "qualify", "capabilities", "durability"]),
    ],
)
def test_a_smoke_step_of_postgresql_runs_the_lane_command_in_the_container(monkeypatch, tmp_path, lane, cli, steps):
    sys.path.insert(0, os.path.join(HERE, lane))
    ap = importlib.import_module(cli).parser()
    started = []
    monkeypatch.setattr(core, "_start_in_scope", lambda a, limit, image, argv: started.append((a, argv)) or 0)
    monkeypatch.setattr(sys, "argv", [os.path.join(HERE, lane, cli + ".py"), "smoke"])
    values = step_values(tmp_path, cpus="0-1", profile="smoke", config="vendor", dataset="nq", vectors=True)
    for step in steps:
        assert core.smoke_step(ap, values, step, lambda: pytest.fail("ran on the host")) == 0
    assert [a.cmd for a, _ in started] == steps
    for a, argv in started:
        assert argv[0].endswith(cli + ".py") and a.backend == "postgresql" and a.cpus == "0-1" and a.mem_gb == 2
    if cli == "text_search_cli":
        assert started[0][0].vectors and started[0][0].config == "vendor"
    values.backend = "sqlite"
    assert core.smoke_step(ap, values, "load", lambda: 5) == 5


@pytest.mark.parametrize("cli", one_container.POSTGRES_CLIS)
def test_postgresql_has_moved_in_the_lanes_that_share_its_class(cli):
    sys.path.insert(0, os.path.join(HERE, "cross_model_lane"))
    import cross_model_engines

    image = cross_model_engines.PGVECTOR_IMAGE if cli == "cross_model_cli.py" else table_engines.PG_IMAGE
    assert one_container.image_for("/x/" + cli, "postgresql") == image
    assert one_container.image_for("/x/vector_cli.py", "mongodb") is None


def test_another_lane_keeps_its_own_launch():
    assert one_container.image_for("/x/vector_cli.py", "postgresql") is None


def test_the_server_never_starts_on_the_host(monkeypatch, tmp_path):
    monkeypatch.delenv(one_container.ID_FILE_ENV, raising=False)
    with pytest.raises(RuntimeError, match="one container"):
        table_engines.PostgresEngine()._start(str(tmp_path))


def test_a_volume_of_an_earlier_harness_is_refused(tmp_path):
    (tmp_path / "store.json").write_text('{"volume": "v", "image": "%s"}' % table_engines.PG_IMAGE)
    with pytest.raises(RuntimeError, match="reload"):
        table_engines.PostgresEngine().clone_store(str(tmp_path), str(tmp_path / "run"))


def test_a_test_in_one_container_is_charged_once():
    import table_driver

    ctx = {"served_backends": ["postgresql", "qdrant"]}
    cells = {"a": {"backend": "postgresql"}, "b": {"backend": "qdrant"}}
    assert table_driver.queue_weights(ctx, cells) == {"b": 2}


@pytest.mark.parametrize(
    "engine, served", [(table_engines.PostgresEngine, False), (table_engines.ServedPostgres, True)]
)
def test_the_meter_of_a_load_waits_for_a_server_container_only_when_there_is_one(monkeypatch, engine, served):
    started = {}
    monkeypatch.setattr(core.memory_peak, "start_stages", lambda **kw: started.update(kw))
    monkeypatch.setattr(core, "_begin_load", lambda: None)
    monkeypatch.setattr(core, "step_limit_mb", lambda: None)
    monkeypatch.delenv(core.CAP_SLOT_ENV, raising=False)
    core.track_resources(engine())
    assert started["served"] is served


def test_only_a_server_on_a_volume_needs_the_drop_helper():

    def no_image(argv, **kw):
        return types.SimpleNamespace(returncode=1)

    registry = {"in": table_engines.PostgresEngine, "volume": table_engines.ServedPostgres}
    assert core.pagecache.helper_problem(registry, ["in"], run=lambda *a, **k: pytest.fail("asked docker")) is None
    assert "volume" in core.pagecache.helper_problem(registry, ["volume"], run=no_image)


def test_a_docker_daemon_that_does_not_answer_does_not_hold_the_caller(tmp_path):
    (tmp_path / "c.cid").write_text(CID)

    def hung(argv, **kw):
        raise subprocess.TimeoutExpired(argv, kw["timeout"])

    one_container.end(str(tmp_path / "c.cid"), run=hung)  # returns: the client is killed by the caller next


@pytest.mark.parametrize("ending", ["over its limit", "failed"])
def test_an_ended_check_removes_its_copy_of_the_store_and_nothing_else(tmp_path, ending):
    copy, loaded = tmp_path / "run" / "pgdata", tmp_path / "store" / "pgdata-1"
    copy.mkdir(parents=True)
    loaded.mkdir(parents=True)

    def child():
        core.publish_cap_row({"key": "load", "run_vol": str(copy), "golden_vol": str(loaded)}, ".extra")
        if ending == "failed":
            return 3
        time.sleep(60)

    rc = core.run_supervised(
        child, str(tmp_path / "check.cap"), lambda slot, path: 9, poll_s=0.05, limit_s=1, on_limit=lambda slot, path: 0
    )
    assert rc == (3 if ending == "failed" else 0)
    assert not copy.exists() and loaded.exists()


@pytest.mark.parametrize(
    "started_at, enforced", [("2026-12-31T10:00:00Z", True), ("0001-01-01T00:00:00Z", False), (None, False)]
)
def test_a_limit_is_enforced_only_when_docker_started_the_container(tmp_path, monkeypatch, started_at, enforced):
    cidfile = tmp_path / "s.cid"
    if started_at:  # None: docker refused before it made a container
        cidfile.write_text(CID)
    answer = types.SimpleNamespace(returncode=0, stdout=f"false {started_at}\n")
    monkeypatch.setattr(core.subprocess, "run", lambda argv, **kw: answer)
    oom, started = core._end_step_container(str(cidfile))
    assert (oom, started) == (False, enforced)
    a = argparse.Namespace(cmd="load", backend="postgresql", work=str(tmp_path))
    core.write_step_record(a, 125, limit=2048, enforced=started)
    with open(core.step_record_path(a)) as fh:
        record = json.load(fh)
    assert record["mem_limit_mb"] == 2048 and record["mem_limit_enforced"] is enforced


def test_a_server_in_the_drivers_scope_is_counted_in_the_solo_peak():
    import table_analyze

    row = {"cell_id": "c", "backend": "postgresql", "maxrss_mib": 100.0, "cgroup_peak_mib": 900.0}
    served = dict(row, server_mem_peak_mib=500.0)
    scoped = dict(row, scoped_server={"server": "x"})
    for rows, peak in ((served, 600.0), (scoped, 900.0)):
        groups = {"c": [rows]}
        with pytest.MonkeyPatch.context() as m:
            m.setattr(table_analyze, "by_cell", lambda _: groups)
            m.setattr(table_analyze, "valid", lambda r, mode: r)
            assert table_analyze.solo_stats([rows])[0]["rss"] == peak


def test_elasticsearch_runs_in_one_container_in_the_two_lanes_that_start_it(monkeypatch):
    for lane, engines in (("document_lanes", "document_engines"), ("text_search_lane", "text_search_engines")):
        monkeypatch.syspath_prepend(os.path.join(os.path.dirname(os.path.abspath(__file__)), lane))
        module = __import__(engines)
        cli = engines.replace("engines", "cli.py")
        cls = module.ENGINES["elasticsearch"]
        assert one_container.image_for(f"/x/{cli}", "elasticsearch") == cls.IMAGE
        assert cls.server_in_scope and cls.NO_DROP_HELPER
    assert one_container.image_for("vector_cli.py", "elasticsearch") is None


def test_a_scoped_server_s_cpu_and_disk_come_from_the_scope(tmp_path):
    import table_analyze
    import memory_peak

    (tmp_path / "proc" / "self").mkdir(parents=True)
    (tmp_path / "proc" / "self" / "cgroup").write_text("0::/s\n")
    (tmp_path / "s").mkdir()
    (tmp_path / "s" / "cpu.stat").write_text("usage_usec 4000000\nuser_usec 1\n")
    (tmp_path / "s" / "io.stat").write_text("8:0 rbytes=1048576 wbytes=2097152 rios=1\n8:1 rbytes=1048576 wbytes=0\n")
    use = memory_peak.own_scope_use(str(tmp_path / "proc"), str(tmp_path))
    assert use == {"scope_cpu_s": 4.0, "scope_io_read_mib": 2.0, "scope_io_write_mib": 2.0}
    row = {
        "mode": "solo",
        "valid": True,
        "lane": "l",
        "backend": "b",
        "workload": "w",
        "scale": "s",
        "wall_s": 2.0,
        "cpu_s": 0.5,
        "scoped_server": {"pid": 1},
        "outcome": "answered",
        "metrics": {"m": 1},
    }
    (got,) = table_analyze.solo_stats([{**row, **use}])
    assert got["cores"] == 2.0 and got["io_rate"] == 2.0


def test_elasticsearch_rows_keep_the_adapters_own_fields(monkeypatch):
    for lane in ("document_lanes", "text_search_lane"):
        monkeypatch.syspath_prepend(os.path.join(HERE, lane))
    monkeypatch.setattr(core.memory_peak, "oom_kill_count", lambda: 0)
    text = importlib.import_module("text_search_engines")
    e = text.ENGINES["elasticsearch"]()
    e.config, e.breadth, e.vector_recall, e.vector_recall_depth = "aligned", 100, 0.99, 10
    got = e.run_stats()
    assert got["server_oom_killed"] is False and got["bm25"] and got["analyzer"]
    assert (got["vector_breadth"], got["vector_recall_calibration"], got["vector_recall_depth"]) == (100, 0.99, 10)
    doc = importlib.import_module("document_engines").ENGINES["elasticsearch"]()
    assert doc.run_stats() == {"server_oom_killed": False}


def test_a_copy_that_fails_part_way_is_removed(monkeypatch, tmp_path):
    e, store, run = table_engines.PostgresEngine(), str(tmp_path / "store"), str(tmp_path / "run")
    e.save_store(store, e.new_golden(store, "p"), table_engines.PG_IMAGE)

    def full_disk(src, dst):
        os.makedirs(dst)
        raise OSError("no space left on device")

    monkeypatch.setattr(table_engines.pagecache, "copytree", full_disk)
    e.keep_store = False
    with pytest.raises(OSError):
        e.clone_store(store, run)
    e.close_server()
    assert os.listdir(run) == []


def test_the_scope_is_read_before_the_server_stops(monkeypatch, tmp_path):
    import table_cells

    closed, rows = [], []

    class Engine:
        klass, name = "in-process", "fake"

        def open(self, *a):
            pass

        def version(self):
            return "0"

        def settings(self):
            return {}

        run_stats = settings

        def settings_ok(self):
            return True, {}

        def declares_durability(self, *a):
            return False

        is_syntax_error = declares_durability

        def close(self):
            closed.append(1)

    reads = []  # the start, then the end of the cell's span; a read after the close would show 9
    monkeypatch.setattr(
        table_cells.memory_peak,
        "own_scope_use",
        lambda: (reads.append(1), {"scope_cpu_s": 9.0 if closed else float(len(reads))})[1],
    )
    cell = {"backend": "x", "lane": "t", "scale": "s", "workload": "w", "durability_class": "bounded"}
    table_cells.run_envelope(
        {**cell, "scoped_server": {"pid": 1}},
        Engine(),
        "store",
        str(tmp_path / "run"),
        "0",
        lambda r, hard=False: rows.append(r),
        False,
        lambda row, on_cap: row.update(outcome="answered", metrics={}),
        cold_start=False,
    )
    assert closed and rows[-1]["scope_cpu_s"] == 1.0


def test_calibration_and_solo_read_cpu_and_disk_the_same_way():
    import table_analyze

    row = {
        "valid": True,
        "lane": "l",
        "backend": "b",
        "workload": "w",
        "scale": "s",
        "wall_s": 2.0,
        "cpu_s": 0.5,
        "io_blocks": 4096,
        "scoped_server": {"pid": 1},
        "scope_cpu_s": 4.0,
        "outcome": "answered",
        "metrics": {"m": 1},
    }
    disk = {"scope_io_read_mib": 3.0, "scope_io_write_mib": 1.0}
    for extra, rate in (({}, 1.0), (disk, 2.0)):  # without `io.stat` the driver's blocks stand (2 MiB over 2 s)
        (solo,) = table_analyze.solo_stats([{**row, **extra, "mode": "solo"}])
        (cal,) = core.calibration_stats([{**row, **extra, "mode": "calibration"}]).values()
        assert solo["cores"] == cal["cores"] == 2.0
        assert solo["io_rate"] == cal["io_rate"] == rate


def test_a_path_with_dots_goes_into_the_command_as_it_is_mounted(tmp_path):
    work, data = tmp_path / "work", tmp_path / "data"
    work.mkdir()
    data.mkdir()
    dotted = {p: f"{tmp_path}/elsewhere/../{p.name}" for p in (work, data)}  # `elsewhere` is not mounted
    pending = json.dumps({"run_dir": dotted[work] + "/run/1", "warehouses": 1})
    cell = json.dumps({"backend": "postgresql", "workload": "a..b"})
    cmd = one_container.command(
        [sys.executable, "cli.py", "--work", dotted[work], f"--data-root={dotted[data]}", "--zip", "nq=" + dotted[data]]
        + ["--pending", pending, "--cell-json", cell],
        image="img",
        cidfile=dotted[work] + "/run.cid",
        cpus="0",
        memory_mib=64,
        cores=1,
        python=sys.executable,
        env={"TABLELANES_CAP_SLOT": dotted[work] + "/logs/1.cap"},
        rw=[dotted[work]],
        ro=[dotted[data]],
    )
    inner = cmd[cmd.index("img") + 1 :]
    assert inner[1:5] == ["--work", str(work), f"--data-root={data}", "--zip"] and inner[5] == f"nq={data}"
    assert json.loads(inner[7]) == {"run_dir": f"{work}/run/1", "warehouses": 1} and inner[9] == cell
    env = dict(b.split("=", 1) for a, b in zip(cmd, cmd[1:]) if a == "--env")
    assert env["TABLELANES_CAP_SLOT"] == f"{work}/logs/1.cap"
    assert env[one_container.ID_FILE_ENV] == cmd[cmd.index("--cidfile") + 1] == f"{work}/run.cid"


def test_the_kill_of_a_child_server_takes_every_process_with_it_and_runs_no_handler(tmp_path):
    """A backend starts a session of its own, so a signal to the server's process group would leave it running."""
    mark = tmp_path / "flushed"
    child = f"import os,signal,time; os.setsid(); signal.signal(signal.SIGTERM, lambda *a: open({str(mark)!r}, 'w')); print(os.getpid(), flush=True); time.sleep(60)"
    server = subprocess.Popen(
        [
            sys.executable,
            "-c",
            f"import subprocess,sys,time; subprocess.Popen([sys.executable, '-c', {child!r}]); time.sleep(60)",
        ],
        stdout=subprocess.PIPE,
        text=True,
    )
    below = int(server.stdout.readline())
    pids, killed_at = one_container.kill_tree(server)
    assert pids == [server.pid, below] and server.returncode == -signal.SIGKILL and killed_at <= time.time()
    assert (one_container._stat(below) or ("Z",))[0] == "Z" and not mark.exists()
    with pytest.raises(RuntimeError, match="had ended before the kill"):
        one_container.kill_tree(server)


def test_a_child_server_is_killed_and_started_again_on_its_data(tmp_path, monkeypatch):
    import lifecycle_engines as le
    import lifecycle_served as served

    class Server(table_engines.ChildServer):
        name = "sleeper"

    server, starts = Server(), []

    def launch(data):
        starts.append(data)
        server.server_log = str(tmp_path / "log")
        open(server.server_log, "a").close()
        server.server = subprocess.Popen(["sleep", "60"])

    cls = type("Cls", (), {"child": classmethod(lambda c, durability, mem_gb: (server, launch, 1))})
    box = served.box("sleeper", cls, "strict", str(tmp_path / "store"))
    box.start()
    try:
        assert box.running() and le.child_state(box.env()[served.SERVER_ENV]).split()[1] == "Up;"
        box.kill()
        assert not box.running() and le.child_state(box.state_file).split()[1] == "Exited;"
        box.restart()
        assert box.running() and starts == [str(tmp_path / "store")] * 2
    finally:
        box.remove()
    assert not box.created and server.server is None


def test_a_zero_is_passed_on_to_the_command_in_the_container():
    ap = argparse.ArgumentParser()
    cell = ap.add_subparsers(dest="cmd").add_parser("cell")
    cell.add_argument("--kills", type=int, default=10)
    cell.add_argument("--quiet", action="store_true")
    argv = core.step_argv(ap, "cell", argparse.Namespace(kills=0, quiet=False))
    assert argv == ["cell", "--kills", "0"]


def test_a_task_name_that_is_not_utf8_does_not_stop_the_stat_read(tmp_path):
    (tmp_path / "7").mkdir()
    (tmp_path / "7" / "stat").write_bytes(b"7 (\xff\xfe) x) S 1 7 7 0")
    assert one_container._stat(7, tmp_path) == ("S", 1)


def test_the_sync_check_of_a_served_engine_needs_no_container(monkeypatch):
    monkeypatch.delenv(one_container.ID_FILE_ENV, raising=False)
    monkeypatch.setattr(one_container, "image_for", lambda cli, backend: "img")
    monkeypatch.setattr(core, "_start_in_scope", lambda *a, **k: pytest.fail("started a container"))
    monkeypatch.setenv(core.STEP_LIMIT_ENV, "none")  # inside its step already: no memory scope of its own to start
    monkeypatch.setattr(core, "write_step_record", lambda a, rc: None)
    a = argparse.Namespace(cmd="sync-check", backend="redis", mem_gb=2, f=lambda ns: 7)
    assert core.run_step(a) == 7


def test_a_server_that_does_not_stop_is_killed_with_what_it_started(tmp_path):
    pidfile = tmp_path / "child"
    script = f"trap '' TERM; sleep 60 & echo $! > {pidfile}; wait"
    server = subprocess.Popen(["bash", "-c", script])
    deadline = time.time() + 10
    while not (pidfile.exists() and pidfile.read_text().strip()):
        assert time.time() < deadline
        time.sleep(0.01)
    child = int(pidfile.read_text())
    assert one_container.stop_server(server, timeout=0.2) is False
    assert server.poll() is not None
    assert (one_container._stat(child) or ("Z",))[0] in "ZX"


def test_the_port_wait_returns_when_nothing_listens_and_says_so_when_something_does():
    import table_engines  # noqa: F401  (before `mongo_server`: its MongoDB class imports that module)
    import mongo_server

    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        s.listen()
        port = s.getsockname()[1]
        with pytest.raises(RuntimeError, match="still taken"):
            mongo_server.wait_port_free(port, seconds=0.2)
    mongo_server.wait_port_free(port, seconds=0.2)


@pytest.mark.parametrize("cli", one_container.MONGO_CLIS)
def test_every_lane_that_runs_mongodb_runs_it_in_the_one_container(cli, monkeypatch):
    registry = one_container.MONGO_CLIS[cli]
    (found,) = glob.glob(os.path.join(HERE, "*", registry + ".py"))
    monkeypatch.syspath_prepend(os.path.join(HERE, "table_lanes"))
    monkeypatch.syspath_prepend(os.path.dirname(found))
    module = importlib.import_module(registry)
    names = [n for n in one_container.MONGO_BACKENDS if getattr(module.ENGINES.get(n), "IMAGE", None)]
    assert names
    for name in names:
        assert one_container.image_for(f"/x/{cli}", name) == module.ENGINES[name].IMAGE


def test_mongod_gets_the_memory_defaults_of_a_server_under_the_tests_own_limit():
    """The values that `getParameter` gave for mongod 9.0.9 in a container with a cgroup namespace of its own, at these limits."""
    import table_engines  # noqa: F401  (before `mongo_server`: its MongoDB class imports that module)
    import mongo_server

    for mib, sort_bytes, cpu_cache in (
        (1024, 2**30, 2**24),
        (2048, 2**30, 2**25),
        (8192, 1717986918, 2**26),
        (24576, 5153960755, 2**26),
    ):
        got = mongo_server.memory_params(mib, 65536)
        assert got["internalQueryMaxMemoryUsageBytesPerOperation"] == sort_bytes
        assert got["tcmallocMaxPerCPUCacheSize"] == cpu_cache
    got = mongo_server.memory_params(2048, 65536)
    assert got["planCacheSize"] == "102.4MB" and got["spillWiredTigerCacheSizeMaxMB"] == 100
    assert got["queryMemoryLoadSheddingHighMarkPercent"] == 3 and got["maxIteratorsMemoryUsagePercentage"] == 0.003125


@pytest.mark.parametrize("cli", one_container.MONGO_CLIS)
def test_every_lane_that_runs_the_surrealdb_server_runs_it_in_the_one_container(cli, monkeypatch):
    registry = one_container.MONGO_CLIS[cli]
    (found,) = glob.glob(os.path.join(HERE, "*", registry + ".py"))
    monkeypatch.syspath_prepend(os.path.join(HERE, "table_lanes"))
    monkeypatch.syspath_prepend(os.path.dirname(found))
    module = importlib.import_module(registry)
    names = [n for n in one_container.SURREAL_BACKENDS if getattr(module.ENGINES.get(n), "IMAGE", None)]
    assert names
    for name in names:
        assert one_container.image_for(f"/x/{cli}", name) == module.ENGINES[name].IMAGE
        assert module.ENGINES[name].server_in_scope
    assert one_container.image_for(f"/x/{cli}", "surrealdb_embedded") is None


def test_the_lifecycle_lane_runs_the_surrealdb_server_in_the_one_container(monkeypatch):
    monkeypatch.syspath_prepend(os.path.join(HERE, "lifecycle_lane"))
    import lifecycle_engines

    assert one_container.image_for("/x/lifecycle_cli.py", "surrealdb_served") == lifecycle_engines.SURREAL_IMAGE


@pytest.mark.parametrize(
    ("cli", "lane", "module"),
    [
        ("document_cli.py", "document_lanes", "document_engines"),
        ("key_value_cli.py", "key_value_lane", "key_value_engines"),
        ("time_series_cli.py", "time_series_lane", "time_series_engines"),
        ("text_search_cli.py", "text_search_lane", "text_search_engines"),
        ("graph_cli.py", "graph_lanes", "graph_engines"),
        ("cross_model_cli.py", "cross_model_lane", "cross_model_engines"),
    ],
)
def test_every_served_arcadedb_class_runs_in_the_one_container(monkeypatch, cli, lane, module):
    import arcadedb_build
    import glibc_image
    import arcadedb_process

    monkeypatch.syspath_prepend(os.path.join(HERE, lane))
    engines = importlib.import_module(module).ENGINES
    served = [n for n in engines if n in one_container.ARCADE_BACKENDS]
    assert {"arcadedb_server", "arcadedb_server_native"} <= set(served)
    for name in served:
        cls = engines[name]
        assert issubclass(cls, arcadedb_process.ArcadeChild) and cls.server_in_scope
        assert cls.IMAGE == arcadedb_build.image(cls.ARCADEDB_BUILD)  # the row still names the server's pin
        assert one_container.image_for(f"/x/{cli}", name) == glibc_image.tag(cls.IMAGE)
    for name in engines:
        if "embedded" in name and name.startswith("arcadedb"):
            assert one_container.image_for(f"/x/{cli}", name) is None
            assert not getattr(engines[name], "IMAGE", None)


def test_the_lifecycle_lane_runs_both_arcadedb_servers_in_the_one_container(monkeypatch):
    import glibc_image

    monkeypatch.syspath_prepend(os.path.join(HERE, "lifecycle_lane"))
    import lifecycle_engines

    for name in ("arcadedb", "arcadedb_server_native"):
        cls = lifecycle_engines.ENGINES[name]
        assert one_container.image_for("/x/lifecycle_cli.py", name) == glibc_image.tag(cls.IMAGE)
        server, _, port = cls.child("strict", 2)
        assert port == 2480 and server.ARCADEDB_BUILD == cls.ARCADEDB_BUILD
        assert "-Xmx1g " in server.java_opts() and server.java_opts().endswith("-Darcadedb.txWalFlush=1")
    assert one_container.image_for("/x/lifecycle_cli.py", "arcadedb_embedded") is None
    assert one_container.image_for("/x/vector_cli.py", "arcadedb_server") is None


@pytest.mark.parametrize("build", ["jvm", "native"])
def test_the_arcadedb_child_is_launched_with_the_settings_of_the_server_container(build):
    import arcadedb_build
    import table_engines  # noqa: F401
    import arcadedb_process

    opts = "-Xmx1g -Darcadedb.server.rootPassword=p -Darcadedb.txWalFlush=1"
    argv, env = arcadedb_process.launch_line(build, opts, "/w/data", "/tmp/root")
    extra = "-Darcadedb.server.databaseDirectory=/w/data"
    if build == "jvm":
        assert argv == ["/home/" + "arcadedb/bin/server.sh"]
        assert env["JAVA_OPTS"] == f"{arcadedb_build.with_limits(opts)} {extra} -Duser.home=/tmp/root"
        assert env["ARCADEDB_OPTS_GC"] == ""
    else:
        assert argv[1] == "-Duser.home=/tmp/root"
        assert argv[4:] == arcadedb_build.command_args("native", opts) + [extra]
    with pytest.raises(ValueError, match="split at spaces"):
        arcadedb_process.launch_line(build, opts, "/w/a b", "/tmp/root")


def test_the_arcadedb_image_follows_the_server_image_it_was_built_from():
    import glibc_image

    name, calls = glibc_image.tag("server@sha256:" + "1" * 64), []
    ids = {"server@sha256:" + "1" * 64: "sha256:old"}

    def run(cmd, **kw):
        calls.append((cmd, kw.get("input")))
        if cmd[2] == "inspect":
            out = ids.get(cmd[5])
            return subprocess.CompletedProcess(cmd, 1 if out is None else 0, f"{out}\n", "")
        return subprocess.CompletedProcess(cmd, 0, "", "")

    def builds():
        return [c for c in calls if c[0][1] == "build"]

    glibc_image.ensure("another:image", run)
    assert not calls
    glibc_image.ensure(name, run)  # this host has none
    build, text = builds()[-1]
    assert build[:5] == ["docker", "build", "-q", "-t", name] and build[-1] == "-"
    assert f"{glibc_image.BASE_LABEL}=sha256:old" in build
    assert f"SERVER=server@sha256:{'1' * 64}" in build and f"GLIBC={table_engines.PG_IMAGE}" in build
    assert "FROM ${SERVER}" in text
    ids[name] = "sha256:old"  # what the label of the built image says
    glibc_image.ensure(name, run)
    assert len(builds()) == 1
    ids["server@sha256:" + "1" * 64] = "sha256:new"  # the tag moved
    glibc_image.ensure(name, run)
    assert len(builds()) == 2
    assert name != glibc_image.tag("server@sha256:" + "2" * 64)


def test_surreal_gets_the_query_memory_and_no_other_setting_of_the_driver():
    import table_engines  # noqa: F401  (before `surreal_server`: its classes import that module)
    import surreal_server

    env = surreal_server.environment(
        2, {"SURREAL_BIND": "0.0.0.0:8000", "SURREAL_MEMORY_THRESHOLD": "1MiB", "PATH": "/usr/bin"}
    )
    assert env == {"SURREAL_BIND": "0.0.0.0:8000", "PATH": "/usr/bin", "SURREAL_MEMORY_LIMIT": "1024MiB"}


def test_nice_of_a_run_needs_no_program_of_the_image(tmp_path):
    cmd = one_container.command(
        ["nice", "-n", "5", sys.executable, "cli.py"],
        image="surrealdb/surrealdb@sha256:0",
        cidfile=str(tmp_path / "cid"),
        cpus="0",
        memory_mib=64,
        cores=1,
        python=sys.executable,
        env={},
        rw=[str(tmp_path)],
    )
    at = cmd.index("surrealdb/surrealdb@sha256:0")
    assert cmd[at - 1] == sys.executable
    assert cmd[at + 1 :] == ["-c", one_container.NICE, "5", sys.executable, "cli.py"]


def test_a_process_of_the_container_is_placed_with_or_without_the_programs(tmp_path):
    inner = [sys.executable, "-c", "import os;print(os.nice(0), sorted(os.sched_getaffinity(0)))"]
    cpu = min(os.sched_getaffinity(0))
    assert one_container.placed(inner, nice=5, taskset=str(cpu), which=lambda t: t)[:4] == [
        "nice",
        "-n",
        "5",
        "taskset",
    ]
    cmd = one_container.placed(inner, nice=5, taskset=str(cpu), which=lambda t: None)
    assert cmd[0] == sys.executable
    out = subprocess.run(cmd, capture_output=True, text=True, check=True).stdout.split()
    assert out == [str(os.nice(0) + 5), f"[{cpu}]"]
    assert one_container.placed(inner, which=lambda t: None) == inner


@pytest.mark.parametrize("cli", ["graph_cli.py", "text_search_cli.py", "cross_model_cli.py", "lifecycle_cli.py"])
def test_every_lane_that_runs_neo4j_runs_it_in_the_one_container(cli, monkeypatch):
    for lane in ("table_lanes", "graph_lanes", "text_search_lane", "cross_model_lane", "lifecycle_lane"):
        monkeypatch.syspath_prepend(os.path.join(HERE, lane))
    assert one_container.image_for(cli, "neo4j").startswith("neo4j@sha256:")


def test_the_composed_stack_runs_in_the_one_container_of_its_own_image(monkeypatch):
    for lane in ("table_lanes", "graph_lanes", "cross_model_lane"):
        monkeypatch.syspath_prepend(os.path.join(HERE, lane))
    import composed_image

    assert one_container.image_for("cross_model_cli.py", "composed_qdrant_neo4j_sqlite") == composed_image.tag()


def test_the_container_resolves_its_own_name(tmp_path):
    cmd = make(tmp_path)
    assert cmd[cmd.index("--add-host") + 1] == f"{platform.node()}:127.0.0.1"


def test_a_neo4j_start_begins_from_the_images_own_configuration(tmp_path):
    import neo4j_server

    home = tmp_path / "home"
    for name in neo4j_server.PRISTINE:
        (home / name).mkdir(parents=True)
    (home / "conf" / "neo4j.conf").write_text("image\n")
    neo4j_server.restore_image_folders(home, tmp_path / "saved")
    (home / "conf" / "neo4j.conf").write_text("image\ndbms.security.auth_enabled=false\n")
    (home / "plugins" / "apoc.jar").write_text("x")
    neo4j_server.restore_image_folders(home, tmp_path / "saved")
    assert (home / "conf" / "neo4j.conf").read_text() == "image\n" and not list((home / "plugins").iterdir())


def test_a_qdrant_without_its_neo4j_ends_before_the_ports_are_handed_back(monkeypatch):
    for lane in ("table_lanes", "graph_lanes", "cross_model_lane"):
        monkeypatch.syspath_prepend(os.path.join(HERE, lane))
    import cross_model_engines  # noqa: F401
    import cross_model_composed as composed
    import mongo_server

    events = []
    stack = composed.CmComposedServed.__new__(composed.CmComposedServed)
    monkeypatch.setattr(stack, "kill_qdrant", lambda: events.append("qdrant"))
    monkeypatch.setattr(mongo_server.MongoServer, "close_server", lambda self: events.append("ports"))
    stack.close_server()
    assert events == ["qdrant", "ports"]


@pytest.mark.parametrize("cli", one_container.MONGO_CLIS)
def test_every_lane_that_runs_arangodb_runs_it_in_the_one_container_with_a_glibc_runtime(cli, monkeypatch):
    registry = one_container.MONGO_CLIS[cli]
    (found,) = glob.glob(os.path.join(HERE, "*", registry + ".py"))
    monkeypatch.syspath_prepend(os.path.join(HERE, "table_lanes"))
    monkeypatch.syspath_prepend(os.path.dirname(found))
    module = importlib.import_module(registry)
    import glibc_image

    cls = module.ENGINES["arangodb"]
    assert cls.server_in_scope and cls.NEEDS_GLIBC
    assert one_container.image_for(f"/x/{cli}", "arangodb") == glibc_image.tag(cls.IMAGE)
    assert one_container.image_for("/x/vector_cli.py", "arangodb") is None


def test_the_lifecycle_lane_runs_arangodb_in_the_one_container(monkeypatch):
    monkeypatch.syspath_prepend(os.path.join(HERE, "lifecycle_lane"))
    import glibc_image
    import lifecycle_engines

    cls = lifecycle_engines.ENGINES["arangodb"]
    assert one_container.image_for("/x/lifecycle_cli.py", "arangodb") == glibc_image.tag(cls.IMAGE)


@pytest.mark.parametrize("password", ["dbbenchpass", None])
def test_the_arangodb_child_server_initializes_only_an_empty_directory_of_a_server_with_a_password(
    monkeypatch, tmp_path, password
):
    import table_engines  # noqa: F401  (before `arango_server`: its classes import that module)
    import arango_server
    import mongo_server

    ran, started = [], []
    monkeypatch.setenv(one_container.ID_FILE_ENV, str(tmp_path / "cid"))
    monkeypatch.setattr(mongo_server, "wait_port_free", lambda *a: None)
    monkeypatch.setattr(arango_server.subprocess, "run", lambda argv, **kw: ran.append(argv))
    monkeypatch.setattr(arango_server.subprocess, "Popen", lambda argv, **kw: started.append((argv, kw["env"])))
    server = arango_server.ArangoServer()
    server.cpus, server.mem_gb, server.ROOT_PASSWORD = "0-1", 2, password
    data = tmp_path / "data"
    data.mkdir()
    server._launch(str(data), ("--vector-index", "true"))
    (data / "SERVER").write_text("x")  # what an initialized directory holds
    server._launch(str(data))
    assert len(ran) == (1 if password else 0)
    argv, env = started[0]
    assert argv[:2] == ["/entrypoint.sh", "arangod"] and argv[argv.index("--database.directory") + 1] == str(data)
    assert argv[-2:] == ["--vector-index", "true"] and "--server.options-api" in argv
    assert env["SKIP_DATABASE_INIT"] == "1" and env.get("ARANGO_NO_AUTH") == (None if password else "1")


def test_the_glibc_source_is_needed_only_to_build_the_derived_image():
    import glibc_image

    def host(images):
        def run(cmd, **_):
            ref, field = cmd[-1], cmd[-2]
            if ref not in images:
                return subprocess.CompletedProcess(cmd, 1, "", "")
            return subprocess.CompletedProcess(cmd, 0, images[ref] if "Labels" in field else "id-" + ref, "")

        return run

    source, derived = glibc_image.glibc_source(), glibc_image.tag("srv")
    assert glibc_image.missing("srv", host({})) == "srv"
    assert glibc_image.missing("srv", host({"srv": ""})) == source
    assert glibc_image.missing("srv", host({"srv": "", source: ""})) is None
    assert glibc_image.missing("srv", host({"srv": "", derived: "id-srv"})) is None
    assert glibc_image.missing("srv", host({"srv": "", derived: "id-other"})) == source


def test_timescaledb_runs_in_the_one_container_and_its_tuning_is_told_the_containers_limit(monkeypatch):
    monkeypatch.syspath_prepend(os.path.join(HERE, "time_series_lane"))
    import glibc_image
    import time_series_engines

    cls = time_series_engines.TsTimescale
    assert cls.server_in_scope and cls.NEEDS_GLIBC and cls._start is table_engines.PostgresEngine._start
    assert one_container.image_for("/x/time_series_cli.py", "timescaledb") == glibc_image.tag(cls.IMAGE)
    assert one_container.image_for("/x/vector_cli.py", "timescaledb") is None
    assert cls(mem_gb=2).server_env() == {"TS_TUNE_MEMORY": "2048MB"}
    started = []
    monkeypatch.setattr(
        table_engines.PostgresEngine, "_launch", lambda self, data, data_dir=None, flags=(): started.append(flags)
    )
    cls(mem_gb=2)._launch("d", None, ("-c", "x=1"))
    assert started == [("-c", "timescaledb.telemetry_level=off", "-c", "x=1")]


def test_the_lifecycle_lane_runs_qdrant_in_the_one_container(monkeypatch):
    monkeypatch.syspath_prepend(os.path.join(os.path.dirname(one_container.__file__), "lifecycle_lane"))
    import lifecycle_engines

    assert one_container.image_for("/x/lifecycle_cli.py", "qdrant") == lifecycle_engines.QDRANT_IMAGE
