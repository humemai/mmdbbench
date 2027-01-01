"""The memory of a load, stage by stage (`memory_peak.StageMeter`): the peak of the data and the peak of the index build are two figures."""

import ast
import json
import pathlib
import re
import time

import pytest

import memory_peak


class Fake(memory_peak.StageMeter):
    """Reads its levels from a list; no thread."""

    def __init__(self, levels, **kw):
        self.levels = list(levels)
        super().__init__(**kw)

    def read_now(self):
        return self.levels.pop(0) if len(self.levels) > 1 else self.levels[0]


def test_each_stage_has_its_own_peak():
    m = Fake([(10, 1), (50, 90), (20, 5), (20, 5), (300, 6), (30, 7), (25, 8)])
    m._name = "data"
    m.sample(), m.sample()  # data: 10, 50
    m.stage("index")  # closes data at 20, opens index at 20
    m.sample()  # 300
    m.stage("index")  # the same stage goes on
    m.stage("finish")  # closes index at 30, opens finish at 25
    got = m.stop_stages()
    peaks = [(s["stage"], s["mem_owned_mib"], s["mem_file_mib"]) for s in got["load_stages"]]
    assert peaks == [("data", 50, 90), ("index", 300, 7), ("finish", 25, 8)]
    assert got["load_mem_owned_mib"] == 300 and all(s["s"] >= 0 for s in got["load_stages"])
    assert [t[1] for t in got["load_mem_trace"]] == [10, 50, 20, 20, 300, 30, 25, 25]


def test_the_work_of_the_harness_is_recorded_and_is_no_part_of_the_peak():
    m = Fake([(900, 1), (900, 1), (40, 1), (40, 1), (800, 1)])
    m.sample()
    m.stage("data")  # closes prepare at 900, opens data at 40
    m.stage("check")  # closes data at 40, opens check at 800
    got = m.stop_stages()
    assert [(s["stage"], s["mem_owned_mib"]) for s in got["load_stages"]] == [
        ("prepare", 900),
        ("data", 40),
        ("check", 800),
    ]
    assert got["load_mem_owned_mib"] == 40


def test_a_load_with_no_mark_keeps_the_peak_of_the_whole_load():
    m = Fake([(70, 1)])
    m.sample()
    got = m.stop_stages()
    assert got["load_mem_owned_mib"] == 70 and [s["stage"] for s in got["load_stages"]] == ["data"]


def test_every_load_marks_where_its_clock_starts():
    """The work before the clock (reading and writing input files) must not count as the memory of the database."""
    here, seen, missing = pathlib.Path(__file__).parent, 0, []
    for path in sorted([*here.glob("*_lane*/*.py"), *here.glob("table_lanes/openalex/*.py")]):
        if path.parent.name in (
            "vector_lane",
            "lifecycle_lane",
        ):  # the marks are in cell.py; a lifecycle cell is no load
            continue
        for cls in [n for n in ast.walk(ast.parse(path.read_text(encoding="utf-8"))) if isinstance(n, ast.ClassDef)]:
            for f in [n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name in ("load", "_load_into")]:
                src = ast.unparse(f)
                clock = re.search(r"^ *(t0|\(t0,.*) = .*time\.(time|perf_counter)\(\)", src, re.M)
                if not clock:
                    continue
                seen += 1
                after = src[clock.end() :].split("\n")[1:2]
                if "memory_peak.stage('data')" not in "".join(after):
                    missing.append(f"{path.name}:{cls.name}.{f.name}")
    assert seen > 50 and not missing, (seen, missing)


def test_the_trace_of_a_long_load_is_bounded(monkeypatch):
    monkeypatch.setattr(memory_peak.StageMeter, "TRACE_MAX", 8)
    m = Fake([(1, 1)])
    for _ in range(100):
        m.sample()
    assert 4 <= len(m.stop_stages()["load_mem_trace"]) <= 8


def test_a_mark_does_nothing_without_a_measured_load(monkeypatch):
    monkeypatch.setattr(memory_peak, "STAGES", None)
    memory_peak.stage("index")
    assert memory_peak.stage_fields() == {}


def test_a_server_that_cannot_be_read_is_missing_and_not_small(tmp_path, monkeypatch):
    m = memory_peak.StageMeter(server_names=lambda: ["one"], cgroup_root=str(tmp_path))
    monkeypatch.setattr(m, "_inspect", lambda name: "id")
    m.stage("data")
    m.sample()
    got = m.stop_stages()
    assert got["load_mem_owned_mib"] is None and got["load_stages"][-1]["mem_owned_mib"] is None
    cell = memory_peak.Meter(cgroup_root=str(tmp_path))
    monkeypatch.setattr(cell, "_inspect", lambda name: "id")
    cell.add_container_name("one")
    assert cell.stop()["mem_owned_mib"] is None


def test_a_server_that_starts_late_is_read_within_a_part_of_a_second(tmp_path, monkeypatch):
    m = memory_peak.StageMeter(server_names=lambda: ["one"], served=True, cgroup_root=str(tmp_path))
    monkeypatch.setattr(m, "_inspect", lambda name: "id")
    m.start()  # the period is a second
    m.stage("data")
    scope = tmp_path / memory_peak.DOCKER_SCOPE_DIRS[0].format(cid="id")
    scope.mkdir(parents=True)
    (scope / "memory.stat").write_text("anon 104857600\nshmem 0\nfile 0\n")
    end = time.perf_counter() + 0.8
    while not m.samples and time.perf_counter() < end:
        time.sleep(0.01)
    assert m.samples and m.stop_stages()["load_mem_owned_mib"] >= 100


def test_a_server_without_its_client_is_no_reading(tmp_path, monkeypatch):
    scope = tmp_path / memory_peak.DOCKER_SCOPE_DIRS[0].format(cid="id")
    scope.mkdir(parents=True)
    (scope / "memory.stat").write_text("anon 104857600\nshmem 0\nfile 0\n")
    m = memory_peak.Meter(cgroup_root=str(tmp_path))
    monkeypatch.setattr(m, "_inspect", lambda name: "id")
    m.add_container_name("one")
    assert m.read_now()[0] >= 100
    monkeypatch.setattr(memory_peak, "_proc_owned_mib", lambda root: None)
    m.client_dir = None
    assert m.read_now() is None


def test_the_client_alone_is_no_reading_of_a_served_engine(tmp_path):
    m = memory_peak.StageMeter(server_names=lambda: [None], served=True, cgroup_root=str(tmp_path))
    m.stage("data")  # the container starts after the mark
    m.sample()
    got = m.stop_stages()
    assert got["load_mem_owned_mib"] is None and got["load_mem_trace"] == []


def test_work_between_two_steps_of_the_harness_keeps_its_stage():
    memory_peak.start_stages(period_s=60)
    memory_peak.stage("data")
    memory_peak.aside("check", lambda: None)
    time.sleep(0.02)  # the next table, faster than one reading per second
    memory_peak.aside("check", lambda: None)
    got = memory_peak.stage_fields()["load_stages"]
    assert [s["stage"] for s in got] == ["prepare", "data", "check", "data", "check"]
    assert got[3]["s"] >= 0.02 and got[3]["mem_owned_mib"] > 0


def test_a_mark_never_asks_docker(monkeypatch):
    m = memory_peak.StageMeter(server_names=lambda: ["one"])
    monkeypatch.setattr(m, "_inspect", lambda name: pytest.fail("a mark sits inside the clock of a load"))
    m.stage("data"), m.stage("index")
    m._server_names = lambda: []
    m.stop_stages()


def test_a_container_that_is_gone_is_not_looked_up_again(tmp_path, monkeypatch):
    asked, now = [], ["one"]
    m = memory_peak.StageMeter(server_names=lambda: now, cgroup_root=str(tmp_path))
    monkeypatch.setattr(m, "_inspect", lambda name: asked.append(name) or f"id-{name}")
    d = tmp_path / "docker" / "id-one"
    d.mkdir(parents=True)
    (d / "memory.stat").write_text("anon 104857600\nshmem 0\nfile 0\n")
    m.sample()
    assert m._dirs() == [str(d)]
    m._resolve()
    now[0] = None
    (d / "memory.stat").unlink(), d.rmdir()
    asked.clear()
    m.sample(), m.sample()
    assert m._dirs() == [] and asked == []


def test_a_step_of_the_harness_inside_a_load_goes_back_to_the_stage_before():
    memory_peak.start_stages()
    memory_peak.stage("data")
    assert memory_peak.aside("check", lambda: 7) == 7
    with pytest.raises(ValueError):
        memory_peak.aside("check", lambda: int("x"))
    memory_peak.stage("index")
    # `data` did not go on after the checks: no stage that holds only what a check left
    assert [s["stage"] for s in memory_peak.stage_fields()["load_stages"]] == [
        "prepare",
        "data",
        "check",
        "check",
        "index",
    ]
    assert memory_peak.aside("check", lambda: 8) == 8  # no load is measured


def test_the_container_of_every_served_vector_engine_is_on_the_meter():
    """Until 2026-12-26 only pgvector's was: the memory and CPU of the other four were those of the client alone."""
    from vector_lane import engines

    served = {a for a, c in engines.ENGINES.items() if issubclass(c, engines.ServedEngine)}
    assert {"pgvector", "qdrant", "arangodb", "surrealdb_server", "arcadedb_server"} <= served
    for arm, cls in engines.ENGINES.items():
        engine = cls.__new__(cls)
        engine.name = "vector_lane-x"
        apart = (
            arm in served and not cls.in_test_container
        )  # a server in the test's one container is in the meter's own cgroup (#1112)
        assert engines.container_of(engine) == ("vector_lane-x" if apart else None), arm


def test_the_real_memory_of_a_stage_is_seen():
    memory_peak.start_stages(period_s=0.02)
    memory_peak.stage("data")
    memory_peak.stage("index")
    block = bytearray(200 * 2**20)
    for i in range(0, len(block), 4096):
        block[i] = 1
    memory_peak.STAGES.sample()
    del block
    memory_peak.stage("finish")
    got = memory_peak.stage_fields()
    peak = {s["stage"]: s["mem_owned_mib"] for s in got["load_stages"]}
    assert peak["index"] - peak["data"] == pytest.approx(200, abs=40)
    assert peak["index"] - peak["finish"] == pytest.approx(200, abs=40)
    json.dumps(got)
