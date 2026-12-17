"""Instrument 2026-12 (#352 items 1, 3, 4; #555): exact peak per phase, settled disk per phase, the sampled breakdown beside the peak.

Two halves. The first pins what a 2026-11 (or unset) cell writes, so the next instrument cannot change the one the paper pass is
measuring: the exact set of row fields, and that none of the 2026-12 machinery exists unless BENCH_INSTRUMENT=2026-12. The second
tests the 2026-12 behaviour on fake cgroup directories (no Docker, no engine)."""

import os
import re
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bench_common  # noqa: E402
import memory_probe as mp  # noqa: E402
from test_memory_probe import FakeSampler, _cgroup, _drive  # noqa: E402

# Every field name 2026-12 adds. A 2026-11 row has none of them.
_PH = "(?:" + "|".join(mp.PHASES) + ")"
_V12_FIELD = re.compile(
    rf"^(?:mem_{_PH}_(?:peak_kind|peak_unavailable_reason|peak_upper_mib|peak_sampled_mib|peak_owned_sampled_mib|peak_anon_sampled_mib"
    rf"|peak_shmem_sampled_mib|peak_file_sampled_mib|peak_samples|peak_server_mib|peak_client_mib)"
    rf"|mem_{_PH}_(?:owned|anon)_after_gc_mib|jvm_{_PH}_gc_ms"
    rf"|disk_{_PH}_(?:settled|settle_s|note)|phase_{_PH}_probe_s|mem_probe_peak_reset_error|mem_probe_grant)$"
)


def _n(s):
    """Source text without whitespace, trailing commas and parentheses, so a check does not depend on how the formatter wrapped a line."""
    return re.sub(r"[()]", "", re.sub(r",([)\]}])", r"\1", re.sub(r"\s+", "", s)))


def _is_v12_field(k):
    return bool(_V12_FIELD.match(k))


def _py(code, **env):
    e = {k: v for k, v in os.environ.items() if k not in ("BENCH_INSTRUMENT", "BENCH_MEMPROBE_DIR")}
    e.update(env)
    return subprocess.run([sys.executable, "-c", code], cwd=HERE, env=e, capture_output=True, text=True)


# ---------------------------------------------------------------------------
# 2026-11 is unchanged

# The fields fields_from() writes for one phase with every optional part present, and the cell-level ones. Pinned by name: this is
# the 2026-11 row schema.
PINNED_2611_PHASE = [
    "mem_load_owned_mib",
    "mem_load_anon_mib",
    "mem_load_shmem_mib",
    "mem_load_file_mib",
    "mem_load_peak_mib",
    "mem_load_server_owned_mib",
    "mem_load_client_owned_mib",
    "disk_load_mib",
    "disk_load_data_mib",
    "disk_load_wal_mib",
    "io_load_read_mib",
    "io_load_write_mib",
    "jvm_load_used_after_gc_mib",
    "jvm_load_committed_mib",
    "jvm_load_direct_mib",
    "proc_load_anon_mib",
    "proc_load_rss_mib",
]
PINNED_2611_CELL = [
    "mem_probe_phases",
    "mem_probe_peak_kind",
    "mem_probe_gc_s",
    "jvm_forced_gc_phases",
    "jvm_probe_source",
    "disk_close_mib",
    "disk_close_data_mib",
    "phase_probe_s",
    "mem_probe_peak_reset",
    "phase_probe_error",
]


def _record_2611():
    return {
        "load": {
            "owned": 3 << 20,
            "anon": 2 << 20,
            "shmem": 1 << 20,
            "file": 4 << 20,
            "peak": 9 << 20,
            "peak_kind": "kernel-reset",
            "by_side": {"server": 2 << 20, "client": 1 << 20},
            "disk": {"mib": 60.0, "wal": 2.0},
            "io": {"server": {"rbytes": 1 << 20, "wbytes": 2 << 20}},
            "jvm": {"used": 5 << 20, "committed": 8 << 20, "direct": 1 << 20, "forced": True, "source": "jcmd"},
            "proc": {"anon": 1 << 20, "rss": 2 << 20},
            "gc_ms": 12.0,
        }
    }


def test_2611_row_schema_is_pinned():
    row = mp.fields_from(
        _record_2611(), ["boom"], 0.5, True, {"client_disk_baseline_mb": 10.0, "client_disk_mb": 50.0}, "client"
    )
    assert sorted(row) == sorted(PINNED_2611_PHASE + PINNED_2611_CELL)
    assert row["mem_probe_peak_kind"] == "kernel-reset" and row["mem_load_peak_mib"] == 9.0
    # an unavailable-peak 2026-11 record still falls back to the sampler's label, never to a 2026-12 kind
    rec = _record_2611()
    rec["load"].update(peak=None, peak_kind="sampled-0.25s")
    row = mp.fields_from(rec, [], 0.0, False)
    assert row["mem_probe_peak_kind"] == "sampled-0.25s" and "mem_load_peak_mib" not in row
    assert not [k for k in row if _is_v12_field(k)]


def _default_rows(tmp_path):
    """The rows of one served JVM cell and one embedded cell under the default instrument, the volatile keys left out (the probe's own
    timings, and the driver process's own smaps)."""
    import json
    from test_memory_probe import G1_21

    cli, srv = _cgroup(tmp_path, "cli"), _cgroup(tmp_path, "srv", "anon 2097152\nfile 0\nshmem 0\n")

    def fake_exec(cid, argv, timeout=60):
        if argv[0] == "sh" and "readlink" in argv[2]:
            return 0, "7 /opt/java/bin\n"
        if argv[0] == "sh":
            return 0, "2048\n"
        if argv[-1] == "GC.run":
            return 0, "ok"
        if argv[-1] == "GC.heap_info":
            return 0, G1_21
        return 1, "off"

    out = {}
    host = mp.HostProbe("r2", str(tmp_path / "raw"), exec_fn=fake_exec)
    host.docker_args()
    (tmp_path / "srv" / "io.stat").write_text("8:0 rbytes=1048576 wbytes=0\n")
    host.start(
        [("server", FakeSampler("s")), ("client", FakeSampler("c"))],
        lambda cid: {"s": srv, "c": cli}[cid],
        lambda cid: {"disk_mb": {"s": 130.0, "c": 5.0}[cid]},
    )
    (tmp_path / "srv" / "io.stat").write_text("8:0 rbytes=3145728 wbytes=5242880\n")
    out["served_jvm"] = _drive(
        host,
        ["build-done", "post-build-done", "warmup-done", "close-start"],
        row={"server_disk_baseline_mb": 30.0, "server_disk_mb": 100.0},
    )
    cg = _cgroup(tmp_path, "cli2")
    host = mp.HostProbe("r1", str(tmp_path / "raw2"))
    host.docker_args()
    host.start([("client", FakeSampler("c", [(0, 100), (0.25, 7340032)]))], lambda cid: cg)
    out["embedded"] = _drive(
        host, ["build-start", "build-done", "post-build-done", "warmup-done", "queries-done", "close-start"]
    )
    for r in out.values():
        for k in [k for k in r if k in ("phase_probe_s", "mem_probe_gc_s") or k.startswith("proc_")]:
            r.pop(k)
    return json.loads(json.dumps(out, sort_keys=True))


def test_2611_rows_are_byte_identical_to_the_ones_before_2612_existed(tmp_path):
    """The default instrument writes the rows it wrote before 2026-12 was added (#103, #104): the fixture is what the probe on `main` at
    3d99bacb wrote for the same two cells, field for field and value for value."""
    import json

    assert bench_common.INSTRUMENT == "2026-11"
    golden = json.loads(open(os.path.join(HERE, "fixtures", "memory_probe_2611_rows.json")).read())
    assert _default_rows(tmp_path) == golden


def test_2611_runs_no_2612_machinery(tmp_path, monkeypatch):
    assert bench_common.INSTRUMENT == "2026-11"  # the suite runs on the default instrument
    assert mp.v12() is False
    assert mp._ack_timeout_s() == mp.ACK_TIMEOUT_S
    cg = _cgroup(tmp_path, "cli")
    seen = []

    def fake_settle(cid, **kw):  # must never be called, and never replace the single-sample reader
        seen.append(kw)
        return {"disk_mb": 1.0}

    helper = tmp_path / "helper"
    helper.write_text("#!/bin/sh\n")
    monkeypatch.setattr(mp, "GRANT_PATH", str(helper))  # present, and still never asked
    monkeypatch.setattr(mp.subprocess, "run", lambda *a, **k: pytest.fail("2026-11 must not run sudo or anything else"))
    host = mp.HostProbe("r11", str(tmp_path / "raw"), exec_fn=lambda cid, argv, timeout=60: (0, ""))
    host.settle_disk_fn = fake_settle
    host.docker_args()
    host.start(
        [("client", FakeSampler("c", [(0, 100), (0.25, 7340032)]))], lambda cid: cg, lambda cid: {"disk_mb": 7.0}
    )
    assert host.v12 is False and host.psamplers == {} and host.grants == {} and host.disk_fn(None) == {"disk_mb": 7.0}
    row = _drive(host, ["build-done", "post-build-done", "close-start"])
    assert seen == []
    assert not [k for k in row if _is_v12_field(k)], [k for k in row if _is_v12_field(k)]
    assert row["mem_load_peak_mib"] == 9.0
    assert row["disk_load_mib"] == 7.0 and "disk_load_settled" not in row
    assert "mem_probe_grant" not in row
    assert host.records["load"].get("v12") is None
    assert "settle_s" not in host.records["load"]["disk"]


@pytest.mark.skipif(os.geteuid() == 0, reason="root may write any cgroup file")
def test_2611_unresettable_peak_is_still_the_sampled_one(tmp_path):
    cg = _cgroup(tmp_path, "cli")
    os.chmod(os.path.join(cg, "memory.peak"), 0o444)
    host = mp.HostProbe("r12", str(tmp_path / "raw"))
    host.docker_args()
    host.start([("client", FakeSampler("c", [(0.0, 100), (0.25, 7340032)]))], lambda cid: cg)
    row = _drive(host, ["build-done"])
    assert row["mem_probe_peak_kind"] == "sampled-0.25s" and row["mem_load_peak_mib"] == 7.0
    assert not [k for k in row if _is_v12_field(k)]


def test_the_selector_gates_2612_in_a_subprocess():
    for env, want in (
        ({}, "False"),
        ({"BENCH_INSTRUMENT": "2026-11"}, "False"),
        ({"BENCH_INSTRUMENT": "2026-12"}, "True"),
    ):
        r = _py(
            "import memory_probe as m, bench_common as b; print(b.INSTRUMENT, m.v12(), m.HostProbe('x', '/tmp/x').v12)",
            **env,
        )
        assert r.returncode == 0, r.stderr
        assert r.stdout.split()[1:] == [want, want], (env, r.stdout)


def test_runner_hook_for_2612_is_gated():
    src = open(os.path.join(HERE, "runner.py")).read()
    i = src.index("_mp.settle_disk_fn = container_disk")
    assert 'if _mp and bench_common.instrument_at_least("2026-12"):' in src[i - 200 : i]
    # the 2026-11 call is unchanged: one sample per phase
    assert "_mp.start(samplers, cgroup_dir, lambda c: container_disk(c, tries=1))" in src


# ---------------------------------------------------------------------------
# 2026-12


@pytest.fixture
def v12(monkeypatch):
    monkeypatch.setattr(bench_common, "INSTRUMENT", "2026-12")
    monkeypatch.delenv("BENCH_DISK_SETTLE_S", raising=False)
    monkeypatch.delenv("BENCH_DISK_SETTLE_TRIES", raising=False)
    monkeypatch.delenv(mp.V12_GC_ENV, raising=False)
    monkeypatch.setattr(
        mp.LaneProbe, "_pre_stat", lambda self: {}
    )  # the test process is not in the cell's container: no host cgroup
    assert mp.v12()


def _set_peak(cg, n):
    p = os.path.join(cg, "memory.peak")
    os.chmod(p, 0o644)
    with open(p, "w") as fh:
        fh.write(f"{n}\n")
    os.chmod(p, 0o444)


def test_2612_is_a_known_instrument_and_the_lane_waits_longer(v12):
    assert bench_common.INSTRUMENTS == ("2026-11", "2026-12")
    assert mp._ack_timeout_s() == mp.V12_ACK_TIMEOUT_S > mp.ACK_TIMEOUT_S


def test_2612_reset_mode_peak_is_exact_and_the_breakdown_is_beside_it(v12, tmp_path):
    cg = _cgroup(tmp_path, "cli")
    host = mp.HostProbe("r21", str(tmp_path / "raw"))
    host.docker_args()
    host.start([("client", FakeSampler("c"))], lambda cid: cg)
    assert set(host.psamplers) == {"client"}
    row = _drive(
        host, ["build-done"]
    )  # one phase: a fake memory.peak file cannot answer a second read after the reset write
    for ph in ("load",):
        assert row[f"mem_{ph}_peak_kind"] == "kernel-reset" and row[f"mem_{ph}_peak_mib"] == 9.0
        assert row[f"mem_{ph}_peak_client_mib"] == 9.0
        assert f"mem_{ph}_peak_unavailable_reason" not in row
        assert row[f"mem_{ph}_peak_anon_sampled_mib"] == 1.0 and row[f"mem_{ph}_peak_shmem_sampled_mib"] == 0.5
        assert row[f"mem_{ph}_peak_owned_sampled_mib"] == 1.5 and row[f"mem_{ph}_peak_file_sampled_mib"] == 2.0
        assert row[f"mem_{ph}_peak_sampled_mib"] == 4.0 and row[f"mem_{ph}_peak_samples"] >= 1
        assert row[f"phase_{ph}_probe_s"] >= 0
        assert row[f"mem_{ph}_owned_mib"] == 1.5  # the 2026-11 headline is still there, unchanged
    assert row["mem_probe_peak_kind"] == "kernel-reset" and "mem_probe_peak_reset_error" not in row


@pytest.mark.skipif(os.geteuid() == 0, reason="root may write any cgroup file")
def test_2612_refused_reset_gives_exact_peak_only_where_the_cell_peak_rose(v12, tmp_path):
    cg = _cgroup(tmp_path, "cli")  # memory.peak reads 9 MiB
    os.chmod(os.path.join(cg, "memory.peak"), 0o444)
    host = mp.HostProbe("r22", str(tmp_path / "raw"))
    host.docker_args()
    host.start([("client", FakeSampler("c"))], lambda cid: cg)
    lane = mp.LaneProbe(host.dir)
    lane.idle_s = 0.0
    lane.on_mark("build-done")  # first phase: everything so far is in it, exact
    lane.on_mark("post-build-done")  # the cell peak did not rise: not known
    _set_peak(cg, 12 << 20)
    lane.on_mark("warmup-done")  # it rose to 12: this phase's maximum, exact
    assert not lane.dead
    row = host.finish()
    assert row["mem_load_peak_kind"] == "kernel-cumulative-rise" and row["mem_load_peak_mib"] == 9.0
    assert row["mem_index_build_peak_kind"] == "unavailable"
    assert "mem_index_build_peak_mib" not in row and "mem_index_build_peak_client_mib" not in row  # never a stand-in
    assert "memory.peak cannot be reset" in row["mem_index_build_peak_unavailable_reason"]
    assert "open for write: EACCES" in row["mem_index_build_peak_unavailable_reason"]
    assert row["mem_index_build_peak_upper_mib"] == 9.0  # the bounds are facts: sampled maximum below, cell peak above
    assert row["mem_index_build_peak_sampled_mib"] == 4.0
    assert row["mem_warmup_peak_kind"] == "kernel-cumulative-rise" and row["mem_warmup_peak_mib"] == 12.0
    assert row["mem_probe_peak_kind"] == "mixed" and row["mem_probe_peak_reset"] is False
    assert row["mem_probe_peak_reset_error"].startswith("open for write: EACCES")


def test_2612_a_phase_read_twice_keeps_the_larger_exact_peak_and_never_invents_one():
    def v(kind, b, sampled):
        return {
            "peak_kind": kind,
            "peak_bytes": b,
            "peak_by_side": {"client": b} if b else {},
            "peak_reason": None if b else "why",
            "sampled": {"anon": sampled, "shmem": 0, "file": 0, "owned": sampled, "current": sampled, "n": 2},
            "disk": {},
        }

    m = mp._v12_merge(v("kernel-reset", 5, 1), v("kernel-reset", 9, 3))
    assert (
        m["peak_bytes"] == 9
        and m["peak_by_side"] == {"client": 9}
        and m["sampled"]["anon"] == 3
        and m["sampled"]["n"] == 4
    )
    m = mp._v12_merge(v("kernel-reset", 5, 1), v("unavailable", None, 3))
    assert m["peak_kind"] == "unavailable" and m["peak_bytes"] is None and m["peak_reason"] == "why"
    assert mp._v12_merge(None, v("kernel-reset", 5, 1))["peak_bytes"] == 5


def test_2612_disk_per_phase_settles_and_says_whether_it_did(v12, tmp_path):
    cg = _cgroup(tmp_path, "srv")
    calls = []

    def settle(cid, settle_s=3.0, tries=3):
        calls.append((cid, settle_s, tries))
        return {
            "disk_mb": 100.0,
            "disk_settled": False,
            "disk_note": "still moving after 20 samples: 99.0 -> 100.0 MiB",
        }

    host = mp.HostProbe("r23", str(tmp_path / "raw"), exec_fn=lambda cid, argv, timeout=60: (0, "2048\n"))
    host.settle_disk_fn = settle
    host.docker_args()
    host.start(
        [("client", FakeSampler("c"))],
        lambda cid: cg,
        lambda cid: pytest.fail("the single-sample reader must be replaced"),
    )
    row = _drive(host, ["build-done"])
    assert calls == [("c", mp.V12_DISK_SETTLE_S, mp.V12_DISK_TRIES)] and mp.V12_DISK_TRIES > 3
    assert row["disk_load_mib"] == 100.0 and row["disk_load_wal_mib"] == 2.0
    assert row["disk_load_settled"] is False and row["disk_load_note"].startswith("still moving")
    assert row["disk_load_settle_s"] >= 0


def test_2612_settle_window_can_be_set_from_the_environment(v12, monkeypatch, tmp_path):
    monkeypatch.setenv("BENCH_DISK_SETTLE_TRIES", "7")
    monkeypatch.setenv("BENCH_DISK_SETTLE_S", "1.5")
    calls = []
    host = mp.HostProbe("r24", str(tmp_path / "raw"))
    host.settle_disk_fn = lambda cid, settle_s, tries: (
        calls.append((settle_s, tries)) or {"disk_mb": 1.0, "disk_settled": True}
    )
    host._v12_disk("c")
    assert calls == [(1.5, 7)]


# ---------------------------------------------------------------------------
# the grant helper (host/bench-cgroup-grant), subprocess mocked

CID = "ab" * 32


class _Done:
    def __init__(self, rc=0, err="", out=""):
        self.returncode, self.stderr, self.stdout = rc, err, out


@pytest.fixture
def helper(monkeypatch, tmp_path):
    """A helper file that exists, and a recorder for the one subprocess call."""
    h = tmp_path / "bench-cgroup-grant"
    h.write_text("#!/bin/sh\n")
    monkeypatch.setattr(mp, "GRANT_PATH", str(h))
    calls = []
    answer = {"v": _Done()}

    def fake_run(argv, **kw):
        calls.append((argv, kw))
        if isinstance(answer["v"], BaseException):
            raise answer["v"]
        return answer["v"]

    monkeypatch.setattr(mp.subprocess, "run", fake_run)
    return calls, answer


def test_grant_absent_runs_nothing(monkeypatch, tmp_path):
    monkeypatch.setattr(mp, "GRANT_PATH", str(tmp_path / "nope"))
    monkeypatch.setattr(mp.subprocess, "run", lambda *a, **k: pytest.fail("no helper, no call"))
    assert mp.v12_grant(CID) == "absent"


def test_grant_ok_calls_sudo_once_with_the_full_id_and_a_timeout(helper):
    calls, _ = helper
    assert mp.v12_grant(CID) == "ok"
    assert len(calls) == 1
    argv, kw = calls[0]
    assert argv == ["sudo", "-n", mp.GRANT_PATH, CID] and kw["timeout"] == mp.GRANT_TIMEOUT_S


def test_grant_refused_keeps_the_helpers_last_line(helper):
    _, answer = helper
    answer["v"] = _Done(67, "bench-cgroup-grant: expected exactly one cgroup directory for that container, found 0\n")
    assert mp.v12_grant(CID) == (
        "refused: rc=67: bench-cgroup-grant: expected exactly one cgroup directory for that container, found 0"
    )
    answer["v"] = _Done(1, "sudo: a password is required\n")
    assert mp.v12_grant(CID).startswith("refused: rc=1: sudo: a password")
    answer["v"] = subprocess.TimeoutExpired(["sudo"], 5)
    assert mp.v12_grant(CID).startswith("refused: TimeoutExpired")
    answer["v"] = FileNotFoundError("sudo")
    assert mp.v12_grant(CID).startswith("refused: FileNotFoundError")


def test_grant_refuses_a_short_id_without_running_anything(helper):
    calls, _ = helper
    assert mp.v12_grant("abc123").startswith("refused: not a full 64-hex")
    assert mp.v12_grant(None).startswith("refused: not a full 64-hex")
    assert calls == []


def test_the_row_records_the_grant_and_it_comes_before_the_descriptor_is_opened(v12, helper, monkeypatch, tmp_path):
    calls, _ = helper
    cg = _cgroup(tmp_path, "cli")
    order = []
    real_peakfile = mp.PeakFile
    monkeypatch.setattr(mp, "PeakFile", lambda path: order.append(("open", len(calls))) or real_peakfile(path))
    host = mp.HostProbe("r31", str(tmp_path / "raw"))
    host.docker_args()
    host.start([("client", FakeSampler(CID))], lambda cid: cg)
    assert host.grants == {"client": "ok"} and order == [
        ("open", 1)
    ]  # one sudo call had run when memory.peak was opened
    row = _drive(host, ["build-done"])
    assert row["mem_probe_grant"] == "ok" and row["mem_load_peak_kind"] == "kernel-reset"


def test_two_containers_with_different_answers_are_both_named(v12, helper, monkeypatch, tmp_path):
    srv, cli = _cgroup(tmp_path, "srv"), _cgroup(tmp_path, "cli")
    answers = iter([_Done(0), _Done(68, "bench-cgroup-grant: memory.peak is not a regular file at x\n")])
    monkeypatch.setattr(mp.subprocess, "run", lambda argv, **kw: next(answers))
    host = mp.HostProbe("r32", str(tmp_path / "raw"), exec_fn=lambda cid, argv, timeout=60: (0, ""))
    host.docker_args()
    host.start(
        [("server", FakeSampler("ab" * 32)), ("client", FakeSampler("cd" * 32))],
        lambda cid: {"ab" * 32: srv, "cd" * 32: cli}[cid],
    )
    row = _drive(host, ["build-done"])
    assert (
        row["mem_probe_grant"]
        == "server=ok,client=refused: rc=68: bench-cgroup-grant: memory.peak is not a regular file at x"
    )


def test_a_refused_grant_keeps_the_cumulative_rise_fallback(v12, helper, tmp_path):
    _, answer = helper
    answer["v"] = _Done(66, "bench-cgroup-grant: SUDO_UID is unset (run through sudo)\n")
    cg = _cgroup(tmp_path, "cli")
    host = mp.HostProbe("r33", str(tmp_path / "raw"))
    host.docker_args()
    host.start([("client", FakeSampler(CID))], lambda cid: cg)
    row = _drive(host, ["build-done"])
    assert row["mem_probe_grant"].startswith("refused: rc=66") and row["mem_load_peak_kind"] in (
        "kernel-reset",
        "kernel-cumulative-rise",
    )


# ---------------------------------------------------------------------------
# 2026-12, #103 item 2 and #104 gap 3: a JVM working set at every phase, and the composed stack's JVM is found


def test_2611_forces_a_gc_only_where_it_always_did():
    assert mp.v12() is False
    assert [p for p in mp.PHASES if mp.forces_gc(p)] == ["queries", "idle"]
    src = open(os.path.join(HERE, "memory_probe.py")).read()
    assert (
        src.count("def _find_jvm(self, cid):") == 1 and 'readlink "$p/exe"' in src
    )  # the 2026-11 search is the line it was


def test_2612_forces_a_gc_at_every_phase_unless_switched_off(v12, monkeypatch):
    assert [p for p in mp.PHASES if mp.forces_gc(p)] == list(mp.PHASES)
    monkeypatch.setenv(mp.V12_GC_ENV, "0")
    assert [p for p in mp.PHASES if mp.forces_gc(p)] == ["queries", "idle"]
    assert not mp.forces_gc("not-a-phase")


G1 = "garbage-first heap   total reserved 1048576K, committed 262144K, used 12400K [0x1, 0x2)\n region size 1024K, 3 young (3072K), 1 survivors (1024K)\n"


def _served_jvm_probe(tmp_path, find_out):
    srv = _cgroup(tmp_path, "srv", "anon 2097152\nfile 0\nshmem 0\n")
    cli = _cgroup(tmp_path, "cli")
    calls = []

    def fake_exec(cid, argv, timeout=60):
        calls.append(argv)
        if argv[0] == "sh" and "/cmdline" in argv[2]:
            return 0, find_out
        if argv[0] == "sh" and "readlink" in argv[2]:
            return 0, ""  # root cannot read another user's /proc/<pid>/exe
        if argv[0] == "sh":
            return 0, "0\n"
        if argv[-1] == "GC.run":
            # the kernel's reading drops once the collection ran: the post-GC reading is what the container holds after it
            (tmp_path / "srv" / "memory.stat").write_text("anon 1048576\nfile 0\nshmem 0\n")
            return 0, "ok"
        if argv[-1] == "GC.heap_info":
            return 0, G1
        return 1, "no NMT"

    host = mp.HostProbe("r31", str(tmp_path / "raw"), exec_fn=fake_exec)
    host.docker_args()
    host.start(
        [("server", FakeSampler("s")), ("client", FakeSampler("c"))],
        lambda cid: {"s": srv, "c": cli}[cid],
        lambda cid: {"disk_mb": 1.0},
    )
    return host, calls


def test_2612_the_composed_stacks_jvm_is_found_through_cmdline_and_every_phase_has_a_working_set(v12, tmp_path):
    host, calls = _served_jvm_probe(tmp_path, "70 /opt/java/openjdk/bin\n")
    row = _drive(host, ["build-done", "post-build-done", "close-start"])
    assert [a for a in calls if a[-1] == "GC.run"] == [
        ["/opt/java/openjdk/bin/jcmd", "70", "GC.run"]
    ] * 4  # load, index, queries, idle
    assert not [a for a in calls if a[0] == "sh" and "readlink" in a[2]]
    assert row["jvm_forced_gc_phases"] == "load,index_build,queries,idle"
    assert (
        row["jvm_load_used_after_gc_mib"] == 12.1
        and row["jvm_load_committed_mib"] == 256.0
        and row["jvm_probe_source"] == "jcmd"
    )
    assert "jvm_load_gc_ms" in row and "jvm_index_build_gc_ms" in row
    # the headline of a phase 2026-11 reads without a GC is read before the collection: server 2 MiB + client 1.5 MiB owned
    assert row["mem_load_owned_mib"] == 3.5 and row["mem_load_server_owned_mib"] == 2.0
    # the kernel's reading after the collection is beside it: server 1 MiB + client 1.5 MiB
    assert row["mem_load_owned_after_gc_mib"] == 2.5 and row["mem_load_anon_after_gc_mib"] == 2.0
    assert row["mem_index_build_owned_mib"] == 2.5  # the server's page was already freed by then
    assert (
        row["mem_queries_owned_after_gc_mib"] == row["mem_queries_owned_mib"]
    )  # queries and idle are read after a GC in 2026-11 as well


def test_2612_no_java_process_is_no_jvm_fields(v12, tmp_path):
    host, calls = _served_jvm_probe(tmp_path, "")
    row = _drive(host, ["build-done"])
    assert not [k for k in row if k.startswith("jvm_")] and not [a for a in calls if a[-1] == "GC.run"]
    assert "mem_load_owned_after_gc_mib" in row  # the kernel's reading after the (no-op) collection, still written


def test_2612_an_embedded_engine_keeps_the_headline_read_before_the_lane_collected(v12, tmp_path, monkeypatch):
    cg = _cgroup(tmp_path, "cli")
    host = mp.HostProbe("r32", str(tmp_path / "raw"))
    host.docker_args()
    host.start([("client", FakeSampler("c"))], lambda cid: cg)
    lane = mp.LaneProbe(host.dir)
    lane.idle_s = 0.0
    monkeypatch.setattr(lane, "_pre_stat", lambda: {"anon": 5 << 20, "shmem": 1 << 20, "file": 0})
    monkeypatch.setattr(
        lane,
        "_jvm",
        lambda force: {"used": 3 << 20, "committed": 9 << 20, "forced": force, "source": "jpype", "gc_ms": 4.0},
    )
    lane.on_mark("build-done")
    row = host.finish()
    assert row["mem_load_owned_mib"] == 6.0 and row["mem_load_anon_mib"] == 5.0
    assert row["mem_load_owned_after_gc_mib"] == 1.5 and row["mem_load_anon_after_gc_mib"] == 1.0
    assert (
        row["jvm_load_used_after_gc_mib"] == 3.0
        and row["jvm_load_gc_ms"] == 4.0
        and row["jvm_forced_gc_phases"] == "load"
    )


def test_the_close_timer_moves_inside_the_close_mark_only_under_2026_12():
    """Under 2026-12 the probe sleeps and forces a GC on `close-start`; a timer taken before the `with` would price that into `close_s` (#104). Under 2026-11 the
    probe already waits there and the old rows include it, so the timer stays before the `with` and is restarted inside it only for 2026-12."""
    import pathlib

    here = pathlib.Path(__file__).resolve().parent
    for lane in ("l1_tpc", "l2_graph", "l3_sparse", "l4_tsbs", "e2_hybrid"):
        src = (here / f"{lane}.py").read_text(encoding="utf-8")
        assert _n('with _beat.phase("close"):if _v12:_t = time.perf_counter()') in _n(src) and _n(
            'if not _v12:out["close_s"]'
        ) in _n(src), lane
    assert 'with _beat.phase("close"):' in (here / "l3d_dense.py").read_text(encoding="utf-8")


def test_the_grant_verification_in_the_host_readme_tears_down_by_the_started_id():
    """#687: the verification starts a container by name and gets its id, so a late cleanup by the fixed name could remove another operator's container
    (and its volumes). The `docker rm` in that snippet takes the id the `docker run` returned."""
    text = open(os.path.join(HERE, "host", "README.md"), encoding="utf-8").read()
    snippet = text.split("## Verify", 1)[1].split("## Refusals", 1)[0]
    assert "id=$(docker run -d --rm --name grant-check" in snippet
    assert 'docker rm -f -v "$id"' in snippet
    assert "docker rm -f -v grant-check" not in snippet


# ---------------------------------------------------------------------------
# #104 gap 4: the ingest / index-build marker in the documents and cross-model lanes


class _Beat:
    """Stands in for PhaseBeat: records the marks, and spends `wait_s` in `ingest-done` the way the probe does."""

    def __init__(self, wait_s=0.0):
        self.marks = []
        self.wait_s = wait_s

    def mark(self, name, **kw):
        import time

        self.marks.append(name)
        if name == "ingest-done":
            time.sleep(self.wait_s)


class _Arm:
    ingest_marker = True


def test_the_ingest_marker_is_off_under_2026_11_and_for_an_adapter_that_did_not_opt_in(monkeypatch):
    """Under 2026-11 nothing is armed and index_timer takes no mark, so a 2026-11 row (and the calibration rows) is the one it was."""
    beat, a = _Beat(), _Arm()
    assert bench_common.INSTRUMENT == "2026-11" or os.environ.get("BENCH_INSTRUMENT")
    monkeypatch.setattr(bench_common, "INSTRUMENT", "2026-11")
    assert bench_common.ingest_marker_arm(a, beat) is False
    with bench_common.index_timer(a):
        pass
    assert beat.marks == [] and not hasattr(a, "_ingest_beat") and not hasattr(a, "ingest_probe_s")
    assert bench_common.ingest_marker_close(a, beat, 12.34) == 12.34 and beat.marks == []
    monkeypatch.setattr(bench_common, "INSTRUMENT", "2026-12")
    b = type("NoOptIn", (), {})()
    assert bench_common.ingest_marker_arm(b, beat) is False
    with bench_common.index_timer(b):
        pass
    assert beat.marks == []


def test_the_ingest_marker_fires_once_outside_the_index_timer_and_out_of_build_s(monkeypatch):
    """2026-12, armed: `ingest-done` once at the first index step, before the timer starts; the probe's wait is in neither index_s nor
    ingest_s (build_s loses it); `post-build-done` closes the index_build phase after build_s is fixed."""
    monkeypatch.setattr(bench_common, "INSTRUMENT", "2026-12")
    beat, a = _Beat(wait_s=0.2), _Arm()
    assert bench_common.ingest_marker_arm(a, beat) is True
    import time

    t0 = time.perf_counter()
    with bench_common.index_timer(a):
        pass
    with bench_common.index_timer(a):
        pass
    assert beat.marks == ["ingest-done"]
    assert a.index_s < 0.05 and a.ingest_probe_s >= 0.2
    build = bench_common.ingest_marker_close(a, beat, time.perf_counter() - t0)
    assert beat.marks == ["ingest-done", "post-build-done"]
    assert build < 0.05
    ingest_s, index_s, _ = bench_common.index_split(a, build)
    assert ingest_s + index_s < 0.1


def test_an_armed_adapter_with_no_index_step_falls_back_to_build_done(monkeypatch):
    monkeypatch.setattr(bench_common, "INSTRUMENT", "2026-12")
    beat, a = _Beat(), _Arm()
    assert bench_common.ingest_marker_arm(a, beat)
    assert bench_common.ingest_marker_close(a, beat, 3.0) == 3.0
    assert beat.marks == ["build-done"]


def test_the_marker_leaves_every_timer_where_it_was():
    """Source pins. The build timer still starts on the line before the build phase and stops on the line after it; the 2026-11 phase name
    `build` is kept for every cell that is not armed; index_timer takes the mark before its own `_t`; the adapters that opt in are the ones whose
    first index step follows the last row, and none of the before-load arms is among them."""
    import pathlib

    here = pathlib.Path(__file__).resolve().parent
    l1 = _n((here / "l1_tpc.py").read_text(encoding="utf-8"))
    e2 = _n((here / "e2_hybrid.py").read_text(encoding="utf-8"))
    bc = _n((here / "bench_common.py").read_text(encoding="utf-8"))
    assert (
        _n(
            't0 = time.perf_counter()with _beat.phase("build-index" if _ingest_marked else "build", n=len(li)):b.build(li, part)'
        )
        in l1
    )
    assert (
        _n(
            't0 = time.perf_counter()with _beat.phase("build-index" if _ingest_marked else "build", n=PRODUCTS, n_edges=len(edges)):b.build(vecs, edges)'
        )
        in e2
    )
    src_raw = {
        "l1": (here / "l1_tpc.py").read_text(encoding="utf-8"),
        "e2": (here / "e2_hybrid.py").read_text(encoding="utf-8"),
    }
    for src_name, src in (("l1", l1), ("e2", e2)):
        assert (
            _n(
                'out["build_s"] = round(bench_common.ingest_marker_close(b, _beat, (_t_built if bench_common.instrument_at_least("2026-12") else time.perf_counter()) - t0), 2)'
            )
            in src
        )
        # the stop reading sits inside the phase, right after the build call, so the phase's own `build-done` mark is not in it (2026-12)
        assert re.search(r"b\.build\([^)]*\)\s*_t_built = time\.perf_counter\(\)", src_raw[src_name]), src_name
    assert (
        _n(
            "_ingest_mark(adapter)# 2026-12 and an armed adapter only: a no-op otherwise, and always before `_t` is taken_t = time.perf_counter()"
        )
        in bc
    )
    opted = {
        p: re.findall(
            r"^class (\w+)\b[^\n]*:\n(?:(?!^class ).*\n)*?    ingest_marker = True",
            (here / p).read_text(encoding="utf-8"),
            re.M,
        )
        for p in ("l1_tpc.py", "e2_hybrid.py")
    }
    assert opted["l1_tpc.py"] == ["DuckTPC", "MongoTPC", "PostgresTPC", "ArcadeTPC", "ArcadeServerTPC", "RedisTPC"]
    assert opted["e2_hybrid.py"] == [
        "ArcadeE2Server",
        "ArangoE2",
        "MongoE2",
        "PgAgeE2",
        "MemgraphE2",
        "LadybugE2",
        "DuckE2",
        "ComposedE2",
        "ComposedEmbeddedE2",
    ]


def test_a_not_armed_arm_reads_build_s_before_the_build_done_mark_under_2026_12(monkeypatch):
    """The phase's own `build-done` mark waits for the probe, and `build_s` used to be read after the `with` exited. Under 2026-12 the lane
    reads the stop inside the phase. Here the real PhaseBeat is driven the way the lane drives it, with a probe that sleeps 0.2 s on
    `build-done`: the 2026-12 reading excludes the wait, the 2026-11 reading (after the exit) keeps it as it always did."""
    import time

    class Slow(bench_common.PhaseBeat):
        def mark(self, name, **kw):
            if name == "build-done":
                time.sleep(0.2)

    for inst, slow in (("2026-12", False), ("2026-11", True)):
        monkeypatch.setattr(bench_common, "INSTRUMENT", inst)
        beat = Slow(out=open(os.devnull, "w"))
        t0 = time.perf_counter()
        with beat.phase("build"):
            _t_built = time.perf_counter()
        got = (_t_built if bench_common.instrument_at_least("2026-12") else time.perf_counter()) - t0
        assert (got >= 0.2) is slow, (inst, got)
