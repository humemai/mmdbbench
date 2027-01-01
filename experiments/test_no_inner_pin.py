"""A cell is not pinned to cores of its own (2026-12-24): a worker of the queue is a slot with a share, every run is placed on the same cpus, the share
reaches the cell as `MMDB_CELL_CORES`, the quota has a 10 ms period, and every row says how long the quota held the cell back."""

import os
import subprocess
import sys
import types

import pytest

import hostjob
import memory_peak as mp
import mixed_pass
import shared_queue as sq

HERE = os.path.dirname(os.path.abspath(__file__))


@pytest.fixture(autouse=True)
def no_share(monkeypatch):
    monkeypatch.delenv(hostjob.CELL_CORES_ENV, raising=False)


def test_without_the_variable_the_cores_are_the_cpus_of_the_list():
    assert hostjob.cores_of("0-11") == 12
    assert hostjob.cell_cores() == len(os.sched_getaffinity(0))


def test_the_share_is_the_cores_of_the_cell(monkeypatch):
    monkeypatch.setenv(hostjob.CELL_CORES_ENV, "1")
    assert hostjob.cores_of("0-11") == 1 and hostjob.cell_cores() == 1
    assert hostjob.cell_fields() == {"cell_cores": 1, "cell_cpu_quota_pct": 100}
    monkeypatch.setenv(hostjob.CELL_CORES_ENV, "2")
    assert hostjob.cell_fields("0-11") == {"cell_cores": 2, "cell_cpu_quota_pct": 200}


@pytest.mark.parametrize("bad", ["", "0", "-2", "2.0", "two", " 2", "13"])
def test_a_bad_share_stops_the_cell_with_a_message(monkeypatch, bad):
    monkeypatch.setenv(hostjob.CELL_CORES_ENV, bad)
    with pytest.raises(SystemExit, match="MMDB_CELL_CORES.*from 1 to 12"):
        hostjob.cores_of("0-11")


def test_container_flags_are_the_placement_and_a_quota_over_10_ms(monkeypatch):
    monkeypatch.setenv(hostjob.CELL_CORES_ENV, "2")
    assert hostjob.container_cpu_flags("0-11") == (
        "--cpuset-cpus",
        "0-11",
        "--cpu-period",
        "10000",
        "--cpu-quota",
        "20000",
    )


def test_the_helper_containers_of_a_cell_get_the_same_flags():
    env = dict(os.environ, MMDB_HELPER_CPUS="0-11", MMDB_CELL_CORES="2")
    env.pop("HUMEMOPS_JOB", None)
    out = subprocess.run(
        [sys.executable, "-c", "import hostjob; print(' '.join(hostjob.JOB_LABEL))"],
        cwd=HERE,
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    assert out.stdout.split() == ["--cpuset-cpus", "0-11", "--cpu-period", "10000", "--cpu-quota", "20000"]


def test_the_scope_has_the_quota_and_the_period():
    cmd = sq.cgroup_prefix(100, "x", 2)
    assert cmd[cmd.index("CPUQuota=200%") - 1] == "-p" and "CPUQuotaPeriodSec=10ms" in cmd
    assert not any(a.startswith("CPUQuota") for a in sq.cgroup_prefix(100, "x"))


def test_no_harness_container_start_uses_cpus_or_names_a_cpuset_itself():
    """Every container of a cell takes placement and quota from `hostjob.container_cpu_flags`: Docker refuses `--cpus` beside `--cpu-period`, which the
    helper flags of `JOB_LABEL` carry. The old runner and the audit start no queued cell."""
    bad = []
    for root, _, files in os.walk(HERE):
        for f in files:
            if (
                f.endswith(".py")
                and not f.startswith("test_")
                and f not in ("runner.py", "audit_cell_cores.py", "hostjob.py")
            ):
                src = open(os.path.join(root, f), encoding="utf-8").read()
                if '"--cpuset-cpus"' in src or '"--cpus", str(' in src:
                    bad.append(f)
    assert bad == []


def test_a_share_above_the_placement_is_refused():
    assert sq.QueueConfig(6, 2, "0-11", 100, 0).as_dict()["share"] == 2
    with pytest.raises(sq.QueueError, match="7 workers of 2 cpus"):
        sq.QueueConfig(7, 2, "0-11", 100, 0)


def test_two_slots_run_on_one_placement_with_their_own_slot_ids():
    cfg = sq.QueueConfig(2, 2, "0-3", 10_000, 0)
    q = sq.build_queue(["a", "b", "c"], cfg.n, needed=1, spares=0, tries=5)
    now, started = [0.0], []

    class P:
        def __init__(self):
            self.end = now[0] + 1

        def poll(self):
            return 0 if now[0] >= self.end else None

    def start(job, cpus, need):
        started.append((job["worker"], cpus))
        return P()

    res = sq.run_queue(
        cfg,
        q,
        {"a": 1, "b": 1, "c": 1},
        start,
        lambda *a: None,
        clock=lambda: now[0],
        sleep=lambda s: now.__setitem__(0, now[0] + 1),
        log=lambda *a: None,
    )
    assert started[:2] == [(0, "0-3"), (1, "0-3")] and {c for _, c in started} == {"0-3"}
    assert {r["worker"] for r in res["records"]} == {0, 1} and {r["cpus"] for r in res["records"]} == {"0-3"}


def test_the_queued_child_of_a_table_lane_gets_the_share_and_a_solo_child_none(tmp_path, monkeypatch):
    sys.path.insert(0, os.path.join(HERE, "table_lanes"))
    import table_driver as driver

    seen = []

    class Popen:
        def __init__(self, cmd, env=None, **kw):
            seen.append(env)
            self.pid = 0

    monkeypatch.setattr(driver.subprocess, "Popen", Popen)
    monkeypatch.setenv(hostjob.CELL_CORES_ENV, "9")  # left in the environment of the driver: never passed on
    ctx = {"work": str(tmp_path), "data_root": "d", "mem_gb": 1, "allow_foreign": True}
    driver.Run({"backend": "x"}, "0-3", "0-3", ctx, "data", "parallel", share=2)
    driver.Run({"backend": "x"}, "0-3", "0-3", ctx, "data", "solo")
    assert seen[0][hostjob.CELL_CORES_ENV] == "2" and hostjob.CELL_CORES_ENV not in seen[1]


# ---------------------------------------------------------------- the held-back time on the row (fake cgroup folders)


def _stat(d, periods, throttled, usec):
    d.mkdir(parents=True, exist_ok=True)
    (d / "cpu.stat").write_text(
        f"usage_usec 5\nnr_periods {periods}\nnr_throttled {throttled}\nthrottled_usec {usec}\n"
    )


def _meter(tmp_path):
    m = mp.Meter(proc_root=str(tmp_path / "proc"), cgroup_root=str(tmp_path / "cg"))
    client, server = tmp_path / "cg" / "client", tmp_path / "cg" / "docker" / "abc"
    m.client_dir = str(client)
    m.add_container("abc")
    return m, client, server


def test_the_held_back_time_is_the_difference_over_the_timed_parts_of_client_and_server(tmp_path):
    m, client, server = _meter(tmp_path)
    for start, end in ((10, 20), (50, 55)):  # two timed parts; what happens between them is not counted
        _stat(client, start, 1, 1000)
        _stat(server, start, 2, 2000)
        m.mark("start")
        _stat(client, end, 3, 4000)
        _stat(server, end, 2, 2500)
        m.mark("end", 1)
    assert m.quota_fields() == {"cpu_nr_periods": 30, "cpu_nr_throttled": 4, "cpu_throttled_ms": 7.0}
    assert m.stop()["cpu_nr_periods"] == 30


@pytest.mark.parametrize("broken", ["no window", "no scope", "no server cgroup", "no quota lines"])
def test_an_unreadable_cgroup_records_none_never_zero(tmp_path, broken):
    m, client, server = _meter(tmp_path)
    _stat(client, 1, 0, 0)
    if broken != "no server cgroup":
        _stat(server, 1, 0, 0)
    if broken == "no scope":
        m.client_dir = None
    if broken == "no quota lines":
        (client / "cpu.stat").write_text("usage_usec 5\n")
    if broken != "no window":
        m.mark("start")
        m.mark("end", 1)
    assert m.quota_fields() == {"cpu_nr_periods": None, "cpu_nr_throttled": None, "cpu_throttled_ms": None}


# ---------------------------------------------------------------- one slot, the CPU use, and the key-value window


def _mp():
    sys.path.insert(0, os.path.join(HERE, "table_lanes"))
    import mixed_pass

    return mixed_pass


def test_one_slot_queues_every_run_and_the_balance_says_there_are_no_neighbours():
    mixed = _mp()
    q = sq.build_queue(
        ["t|a.8clients", "t|b.8clients", "k|c.8clients"],
        1,
        needed=3,
        modalities={"t|a.8clients": "t", "t|b.8clients": "t", "k|c.8clients": "k"},
    )
    assert not sq.check_queue(q) and q["score"] == 0 and len(q["jobs"]) == 12
    text = "\n".join(mixed.balance_report(q))
    assert "no neighbours to balance: one cell runs at a time" in text
    assert "most met" not in text and "ratio" not in text and "never met" not in text


def test_the_runs_above_the_share_are_listed_per_part_and_none_is_no_reading():
    mixed = _mp()
    row = lambda used: {"cell_cores": 2, "cpu_cores_used_mean": used}  # noqa: E731
    lines = mixed.over_share_report(
        {"one-client rows": [("t|a", row(2.5)), ("t|b", row(1.0)), ("t|c", row(None))], "several-client rows": []}
    )
    assert (
        lines[0] == "cpu use, one-client rows: 1 of 2 rows with a reading used more than the share (1 rows have none):"
    )
    assert lines[1] == "  t|a: 2.50 cores, share 2" and "0 of 0" in lines[2]


def _usage(d, usec):
    d.mkdir(parents=True, exist_ok=True)
    (d / "cpu.stat").write_text(f"usage_usec {usec}\nnr_periods 1\nnr_throttled 0\nthrottled_usec 0\n")


@pytest.mark.parametrize("change", ["different container", "same path", "counter regression", "missing", "malformed"])
def test_bad_server_window_drops_the_aggregate_even_after_a_good_window(tmp_path, change):
    m, client, server = _meter(tmp_path)
    _usage(client, 0)
    _usage(server, 3000000)
    m.add_container("second")
    other = server.with_name("second")
    _usage(other, 0)
    m.mark("start")
    m.mark("end", 1)
    assert m.cpu_fields()["cpu_window_server_s"] == 0
    m.mark("start")
    _usage(other, 10000000)  # its increase can mask the first server's reset
    if change == "different container":
        m.cids[0] = "replacement"
        _usage(server.with_name("replacement"), 4000000)
    elif change == "same path":
        server.rename(server.with_name("previous"))
        _usage(server, 4000000)
    elif change == "counter regression":
        _usage(server, 1000000)
    elif change == "missing":
        (server / "cpu.stat").unlink()
    else:
        (server / "cpu.stat").write_text("usage_usec ?\n")
    m.mark("end", 1)
    assert set(m.cpu_fields()) == {"cpu_window_client_s", "cpu_window_wall_s", "cpu_source"}
    row = m.stop()
    assert row["cpu_cores_used_mean"] is None and row["cpu_nr_periods"] is None


@pytest.mark.parametrize("server_readable", [True, False])
def test_cores_used_is_client_and_server_over_the_wall_and_none_when_unreadable(tmp_path, monkeypatch, server_readable):
    m, client, server = _meter(tmp_path)
    m.live_children = True  # the scope's counter, however short the part
    clock = iter([10.0, 10.05])
    monkeypatch.setattr(mp.time, "perf_counter", lambda: next(clock, 10.05))
    _usage(client, 0)
    if server_readable:
        _usage(server, 0)
    m.mark("start")
    _usage(client, 50_000)
    if server_readable:
        _usage(server, 75_000)
    m.mark("end", 1)
    got = m.stop()["cpu_cores_used_mean"]
    assert got == pytest.approx(2.5) if server_readable else got is None


@pytest.mark.parametrize("clients", [1, 8])
def test_the_key_value_clients_mark_the_meter_from_the_end_of_the_warm_up(monkeypatch, clients):
    sys.path.insert(0, os.path.join(HERE, "key_value_lane"))
    sys.path.insert(0, os.path.join(HERE, "table_lanes"))
    import key_value_cells as kv

    events = []

    class Meter:
        client_dir = None

        def mark(self, name, ops=0):
            events.append((name, ops))

    class Session:
        def read(self, *a):
            events.append(("op", 0))

        def close(self):
            pass

    class Eng:
        def session(self):
            return Session()

    def replay(ops, call, acked, seed, lat, keep, stop, deadline, done, info, settled_below=None):
        for _ in ops:
            call["r"]()
            if lat is not None:
                lat[next(iter(lat))].append(0.001)
        info["n"] = len(ops)
        return 0.001

    monkeypatch.setattr(mp, "METER", Meter())
    monkeypatch.setattr(kv, "replay", replay)
    plans = [{"warm": [1], "timed": [1, 2]} for _ in range(clients)]
    kv.run_clients(Eng(), plans, 3 * clients, {"r": "read"}, 0, False, "threads")
    names = [e[0] for e in events]
    start, end = names.index("start"), names.index("end")
    assert names[:start] == ["op"] * clients and names[start + 1 : end] == ["op"] * 2 * clients
    assert events[end] == ("end", 2 * clients)


# ---------------------------------------------------------------- the engines told the share on a wider placement


class _Started(Exception):
    pass


def _share_2_on_12(monkeypatch):
    for d in (
        "table_lanes",
        "document_lanes",
        "graph_lanes",
        "key_value_lane",
        "vector_lane",
        "lifecycle_lane",
        "time_series_lane",
        "text_search_lane",
        "cross_model_lane",
    ):
        sys.path.append(os.path.join(HERE, d))
    monkeypatch.setenv(hostjob.CELL_CORES_ENV, "2")


def _env_of(argv):
    return dict(a.split("=", 1) for flag, a in zip(argv, argv[1:]) if flag == "-e")


@pytest.mark.parametrize(
    "lane",
    [
        "table_engine_arangodb",
        "document_engine_arangodb",
        "graph_engine_arangodb",
        "key_value_engines",
        "vector",
        "lifecycle",
    ],
)
def test_every_arangodb_start_of_the_pass_has_omp_num_threads_equal_to_the_share(lane, monkeypatch, tmp_path):
    _share_2_on_12(monkeypatch)
    argv, given = [], {}

    def fake(*a, **kw):
        cmd = list(a[0]) if a and isinstance(a[0], list) else [str(x) for x in a]
        argv.extend(cmd)
        given.update(kw.get("env") or {})
        raise _Started

    import subprocess

    if lane == "vector":
        import types

        from vector_lane import engines

        monkeypatch.setitem(sys.modules, "arango", types.SimpleNamespace(ArangoClient=None))  # not installed here

        def start(cfg, image, ports, args=(), command=(), **kw):
            argv.extend([*args, *command])
            raise _Started

        monkeypatch.setattr(engines, "start_container", start)
        eng = object.__new__(engines.ArangoDB)
        eng.cfg = types.SimpleNamespace(cpuset="0-11", n_cpus=12, mem_gib=4)
        monkeypatch.setattr(engines.ArangoDB, "volume_args", lambda self: [])
        with pytest.raises(_Started):
            eng.open()
        env = _env_of(argv)
    else:
        __import__("table_engines")  # load first because the ArangoDB modules and this one import each other
        import arango_server
        import one_container

        monkeypatch.setenv(one_container.ID_FILE_ENV, str(tmp_path / "cid"))
        monkeypatch.setattr(subprocess, "run", lambda cmd, **kw: subprocess.CompletedProcess(cmd, 0))  # the initializer
        monkeypatch.setattr(subprocess, "Popen", fake)
        import mongo_server

        monkeypatch.setattr(mongo_server, "wait_port_free", lambda *a: None)
        if lane == "lifecycle":
            import lifecycle_engines as le

            cls = le.ENGINES["arangodb"]
            server = cls.child("bounded", 4)[0]
            assert cls.settings_of_cpus("0-11") == {"OMP_NUM_THREADS": "2"}
        else:
            mod = __import__(lane)
            name = {
                "table_engine_arangodb": "ArangoEngine",
                "document_engine_arangodb": "DocArango",
                "graph_engine_arangodb": "GraphArangoDB",
                "key_value_engines": "KVArangoDB",
            }[lane]
            cls = getattr(mod, name)
            assert cls._launch is arango_server.ArangoServer._launch
            server = object.__new__(cls)
            server.mem_gb = 4
        server.cpus = "0-11"
        with pytest.raises(_Started):
            server._launch(
                str(tmp_path / "data")
            )  # an empty directory: the initializer runs first, where there is a password
        env = given
    assert env["OMP_NUM_THREADS"] == env["ARANGODB_OVERRIDE_DETECTED_NUMBER_OF_CORES"] == "2"
    if lane != "vector":
        assert env["ARANGODB_OVERRIDE_DETECTED_TOTAL_MEMORY"] == str(4 * 1024**3)
        assert env.get("ARANGO_NO_AUTH") == ("1" if lane == "lifecycle" else None)
    assert (
        argv[argv.index("--server.maximal-threads") + 1] == "32" and argv[argv.index("--server.io-threads") + 1] == "1"
    )


def test_no_pass_lane_starts_arangodb_with_an_environment_of_its_own_and_the_inherited_starts_stay_inherited(
    monkeypatch,
):
    _share_2_on_12(monkeypatch)
    import time_series_engines as ts
    import text_search_engines as tx
    import table_engine_arangodb as tar

    for m in (ts, tx):
        for name, c in vars(m).items():
            if isinstance(c, type) and issubclass(c, tar.ArangoEngine) and c is not tar.ArangoEngine:
                assert c._start is tar.ArangoEngine._start and c._launch is tar.ArangoEngine._launch, name
    for d in (
        "table_lanes",
        "document_lanes",
        "graph_lanes",
        "key_value_lane",
        "vector_lane",
        "lifecycle_lane",
        "time_series_lane",
        "text_search_lane",
        "cross_model_lane",
    ):
        for n in os.listdir(os.path.join(HERE, d)):
            if n.endswith(".py"):
                with open(os.path.join(HERE, d, n)) as fh:
                    assert "ARANGODB_OVERRIDE_DETECTED_NUMBER_OF_CORES=" not in fh.read(), n


def test_duckdb_and_ladybug_are_told_the_share_and_no_pass_lane_sets_redis_threads(monkeypatch):
    _share_2_on_12(monkeypatch)
    monkeypatch.setattr(os, "sched_getaffinity", lambda pid: set(range(12)))
    import graph_engine_embedded as ge
    import table_engines as tl

    duck = object.__new__(next(c for n, c in vars(tl).items() if isinstance(c, type) and "duckdb_config" in vars(c)))
    duck.mem_gb = 4
    assert duck.duckdb_config()["threads"] == 2
    lady = object.__new__(next(c for n, c in vars(ge).items() if isinstance(c, type) and "_threads" in vars(c)))
    lady.cpus = "0-11"
    assert (
        lady._threads() == 2 and hostjob.cell_cores() == 2
    )  # LadybugDB of the lifecycle and cross-model lanes reads these two
    for f in (
        "key_value_lane/key_value_engines.py",
        "time_series_lane/time_series_engine_redis.py",
        "lifecycle_lane/lifecycle_engines.py",
    ):
        with open(os.path.join(HERE, f)) as fh:
            assert 'io-threads",' not in fh.read().replace("server.io-threads", ""), f


def test_the_rows_of_the_lanes_are_split_by_whether_the_cell_names_a_client_count():
    mixed = _mp()

    class Lane:
        name = "kv"

        def setup(self):
            pass

        def resume_rows(self, pass_id):
            base = {"backend": "sqlite", "lane": "key_value", "scale": "s", "durability_class": "-"}
            return [{**base, "workload": "D08"}, {**base, "workload": "C.1clients"}]

    got = mixed.rows_by_part([Lane()], "p")
    assert [len(got["one-after-another rows"]), len(got["client-count rows"])] == [1, 1]
    assert "1clients" in got["client-count rows"][0][0]


def test_a_queued_run_without_a_scope_records_no_quota(monkeypatch):
    monkeypatch.setenv(hostjob.CELL_CORES_ENV, "2")
    monkeypatch.delenv(hostjob.NO_QUOTA_ENV, raising=False)
    assert hostjob.cell_fields("0-3") == {"cell_cores": 2, "cell_cpu_quota_pct": 200}
    monkeypatch.setenv(hostjob.NO_QUOTA_ENV, "1")
    assert hostjob.cell_fields("0-3") == {"cell_cores": 2, "cell_cpu_quota_pct": None}


def test_8_client_cells_are_refused_beside_one_client_cells():
    cfg = types.SimpleNamespace(n=6)
    cells = ["key_value|redis/key_value/s/a@d", "key_value|redis/key_value/s/a.8clients@d"]
    with pytest.raises(sq.QueueError, match="--part clients"):
        mixed_pass.refuse_mixed_parts(cells, cfg, None)
    mixed_pass.refuse_mixed_parts(cells[:1], cfg, None)
    mixed_pass.refuse_mixed_parts(cells[1:], cfg, "clients")
    mixed_pass.refuse_mixed_parts(cells, types.SimpleNamespace(n=1), None)
