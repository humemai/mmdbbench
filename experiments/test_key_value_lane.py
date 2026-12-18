"""The key-value lane harness (experiments/key_value_lane): the cells against the design page, the YCSB 0.17.0 key and value rules against the Java reference, the seeded
trace, the data-integrity checker, one real engine (the SQLite of the Python build) end to end on a tiny load, the shared passes reused from the table lanes, and
the registration against the code.

Offline and fast: no docker, no server, no JVM. DuckDB runs only where the package is installed (CI has none; `key_value_cli.py smoke` covers it), and Redis is an
adapter that is skipped when no server answers.
"""

import argparse
import json
import math
import os
import re
import shutil
import sys
import threading
import time
import types

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
KV = os.path.join(HERE, "key_value_lane")
TL = os.path.join(HERE, "table_lanes")
for p_ in (KV, TL):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import key_value_cells as kc  # noqa: E402
import key_value_cli  # noqa: E402
import key_value_data as data  # noqa: E402
import key_value_durability as kd  # noqa: E402
import key_value_engines as ke  # noqa: E402
import table_analyze as analyze  # noqa: E402
import table_core as core  # noqa: E402
import table_driver as driver  # noqa: E402

DESIGN = open(os.path.join(HERE, "..", "docs", "next-design.md"), encoding="utf-8").read()
PREREG = open(os.path.join(KV, "PREREG-key-value-lane.md"), encoding="utf-8").read()


@pytest.fixture
def lanes():
    """The key-value lane's settings for one test, then the table lanes' again (the module state is shared with the other lane tests)."""
    old = (core.HARNESS, list(core.LANES), list(core.OLTP_LANES), driver.CLI)
    key_value_cli.setup()
    yield
    core.HARNESS = old[0]
    core.use_lanes(old[1], old[2])
    driver.CLI = old[3]


@pytest.fixture(scope="module")
def study(tmp_path_factory):
    """A tiny data root, its params, and a loaded SQLite store."""
    base = str(tmp_path_factory.mktemp("kv"))
    root, work = os.path.join(base, "data"), os.path.join(base, "work")
    data.write_inputs(root, "smoke", log=lambda *_: None)
    a = argparse.Namespace(
        data_root=root, work=work, cpus="0", mem_gb=1, clients="1,3", backend="sqlite", durability="bounded"
    )
    assert key_value_cli.cmd_prepare(a) == 0
    assert key_value_cli.cmd_load(a) == 0
    params = json.load(open(os.path.join(work, "params.json")))
    return a, root, work, params, os.path.join(work, "store", "sqlite")


def _run(study, tmp_path, cell, eng=None, forms=None):
    a, root, work, params, store = study
    letter, _ = kc.split_workload(cell["workload"])
    tr = params["traces"][letter]
    trace = data.read_trace(os.path.join(root, tr["file"]))
    trace.header["sha256"] = tr["sha256"]
    oracle = data.Oracle(trace, params["seed"])
    eng = eng or ke.KVSQLite(
        cpus="0", mem_gb=1, durability=cell["durability_class"] if cell["durability_class"] in kd.CLASSES else "bounded"
    )
    rows = []
    kc.execute(
        cell,
        eng,
        store,
        str(tmp_path / ("r" + cell["workload"] + cell["durability_class"])),
        forms or all_forms(),
        trace,
        oracle,
        "0",
        lambda row, hard: rows.append(row),
    )
    assert len(rows) == 1
    return rows[0]


def all_forms():
    return {k: {"form": k, "outcome": "answered", "tried": []} for k in ke.KINDS}


class FaultySession(ke.SQLSession):
    """A SQLite session with one injected defect. It is a module-level class so that a client process (started with `spawn`, which does not carry a monkeypatch)
    can open it by name."""

    fault = None

    def read(self, key):
        if self.fault == "read_neighbour":
            return {f: data.value("user1", f) for f in data.FIELDS}
        if self.fault == "read_error":
            raise RuntimeError("the engine failed")
        return super().read(key)

    def update(self, key, fields):
        if self.fault != "update_dropped":
            super().update(key, fields)

    def insert(self, key, fields):
        if self.fault == "insert_error":
            raise RuntimeError("insert refused")
        if self.fault != "insert_dropped":
            super().insert(key, fields)

    def scan(self, start, n):
        res = super().scan(start, n)
        if self.fault == "scan_short" and n > 1:
            return res[:-1]
        if self.fault == "scan_damaged" and res:
            k, rec = res[0]
            res[0] = (k, dict(rec, field7=rec["field7"][:-1] + "~"))
        return res


def faulty_sqlite_session(path, ro, fault, durability="bounded"):
    s = ke.sqlite_session(path, ro, durability)
    s.__class__ = FaultySession
    s.fault = fault
    return s


class FaultySQLite(ke.KVSQLite):
    """KVSQLite whose clients open a session with the defect `fault`."""

    def __init__(self, fault, **kw):
        super().__init__(**kw)
        self.fault = fault

    def client_spec(self):
        fn, kw = super().client_spec()
        return faulty_sqlite_session, dict(kw, fault=self.fault)


def faulty_run(study, tmp_path, workload, durability, fault):
    return _run(
        study,
        tmp_path,
        {"backend": "sqlite", "lane": kc.LANE, "scale": "s", "workload": workload, "durability_class": durability},
        eng=FaultySQLite(fault, cpus="0", mem_gb=1, durability="strict"),
    )


# ---------------------------------------------------------------- the time limit of a run (humemai/mmdbbench#788)


class SlowSession(ke.SQLSession):
    """A SQLite session that sleeps before every operation (`delay` seconds, `insert_delay` for an insert): a slow fake engine. Module level, so that a client
    process started with `spawn` can open it by name."""

    delay = 0.0
    insert_delay = 0.0

    def read(self, key):
        time.sleep(self.delay)
        return super().read(key)

    def update(self, key, fields):
        time.sleep(self.delay)
        super().update(key, fields)

    def insert(self, key, fields):
        time.sleep(self.insert_delay or self.delay)
        super().insert(key, fields)

    def scan(self, start, n):
        time.sleep(self.delay)
        return super().scan(start, n)

    def rmw(self, key, field, value):
        time.sleep(self.delay)
        return super().rmw(key, field, value)


def slow_sqlite_session(path, ro, delay, insert_delay, durability="bounded"):
    s = ke.sqlite_session(path, ro, durability)
    s.__class__ = SlowSession
    s.delay, s.insert_delay = delay, insert_delay
    return s


class SlowSQLite(ke.KVSQLite):
    def __init__(self, delay, insert_delay=0.0, **kw):
        super().__init__(**kw)
        self.delay, self.insert_delay = delay, insert_delay

    def client_spec(self):
        fn, kw = super().client_spec()
        return slow_sqlite_session, dict(kw, delay=self.delay, insert_delay=self.insert_delay)

    def session(self):  # the thread mode opens its sessions here
        s = super().session()
        s.__class__ = SlowSession
        s.delay, s.insert_delay = self.delay, self.insert_delay
        return s


def _cell(workload, durability="bounded"):
    return {"backend": "sqlite", "lane": kc.LANE, "scale": "s", "workload": workload, "durability_class": durability}


def _bounded(fn, seconds=120):
    """Run `fn` in a thread and fail when it is still running after `seconds`: a deadlock must fail the test, not hang the suite."""
    box = {}

    def run():
        try:
            box["value"] = fn()
        except BaseException as e:  # noqa: BLE001
            box["error"] = e

    th = threading.Thread(target=run, daemon=True)
    th.start()
    th.join(seconds)
    assert not th.is_alive(), f"no result after {seconds} s: a client is waiting for an operation that will not come"
    if "error" in box:
        raise box["error"]
    return box["value"]


def test_the_registered_limits():
    assert (kc.WARM_LIMIT_S, kc.TIMED_LIMIT_S, kc.P99_MIN_OPS) == (20.0, 120.0, 1000)
    assert kc.limits() == (20.0, 120.0)


def test_a_run_that_does_all_its_operations_before_the_limit_ends_by_count(study, tmp_path, lanes, monkeypatch):
    monkeypatch.delenv(kc.CLIENT_MODE_ENV, raising=False)
    for w in ("A.1clients", "D.3clients"):
        r = _run(study, tmp_path, _cell(w))
        assert r["outcome"] == "answered" and r["answer_ok"], r["answer_note"]
        assert (r["time_limit_s"], r["warm_limit_s"]) == (120.0, 20.0)
        assert r["ended_by"] == "count" and r["warm_ended_by"] == "count" and r["skipped_ops"] == 0
        assert r["ops_planned"] == r["ops_completed"] == r["ops"] == sum(r["ops_completed_per_client"]) == 400
        assert len(r["ops_completed_per_client"]) == r["clients"]
        assert r["warm_ops_completed"] == r["warm_ops"] == 40
        assert r["p99_ms"] is None and all(v["p99_ms"] is None for v in r["per_op"].values())  # 400 < 1000 operations


def test_p99_needs_1000_completed_operations(study, tmp_path, lanes, monkeypatch):
    monkeypatch.setattr(kc, "P99_MIN_OPS", 100)
    r = _run(study, tmp_path, _cell("A.1clients"))
    assert r["ops"] == 400 and r["p99_ms"] is not None
    # per operation kind: only a kind with enough samples of its own has one
    assert all((v["p99_ms"] is not None) == (v["n"] >= 100) for v in r["per_op"].values())
    monkeypatch.setattr(kc, "P99_MIN_OPS", 401)
    assert _run(study, tmp_path, _cell("A.1clients"))["p99_ms"] is None


@pytest.mark.parametrize("mode", ["threads", "processes"])
def test_a_slow_engine_stops_at_the_limit_with_the_operations_it_completed(study, tmp_path, lanes, monkeypatch, mode):
    monkeypatch.setenv(kc.CLIENT_MODE_ENV, mode)
    monkeypatch.setenv(kc.TIMED_LIMIT_ENV, "1.0")
    eng = SlowSQLite(0.02, cpus="0", mem_gb=1)
    t0 = time.monotonic()
    r = _bounded(lambda: _run(study, tmp_path, _cell("A.3clients"), eng=eng))
    assert time.monotonic() - t0 < 60
    assert r["outcome"] == "answered" and r["answer_ok"], r["answer_note"]
    assert r["ended_by"] == "limit" and r["time_limit_s"] == 1.0
    assert 0 < r["ops_completed"] < r["ops_planned"] == 400
    assert (
        r["ops"] == r["ops_completed"] == sum(r["ops_completed_per_client"]) and len(r["ops_completed_per_client"]) == 3
    )
    assert all(c > 0 for c in r["ops_completed_per_client"])
    # throughput is completed operations over the active span, and the span is about the limit, not the time the rest of the trace would have taken
    assert r["ops_per_s"] == pytest.approx(r["ops_completed"] / r["total_s"]) and 0.5 < r["total_s"] < 5
    assert r["p99_ms"] is None  # fewer than 1000 operations
    # latencies are those of completed operations: each is about the engine's delay, none is a wait for the deadline
    assert all(v["median_ms"] >= 15 for v in r["per_op"].values())


@pytest.mark.parametrize("mode", ["threads", "processes"])
@pytest.mark.parametrize("workload", ["A", "D", "E", "F"])
@pytest.mark.parametrize("clients", [1, 3])
def test_the_state_check_counts_only_acknowledged_operations(
    study, tmp_path, lanes, monkeypatch, mode, workload, clients
):
    monkeypatch.setenv(kc.CLIENT_MODE_ENV, mode)
    monkeypatch.setenv(kc.TIMED_LIMIT_ENV, "0.6")
    eng = SlowSQLite(0.01, cpus="0", mem_gb=1)
    r = _bounded(lambda: _run(study, tmp_path, _cell(f"{workload}.{clients}clients"), eng=eng))
    assert r["ended_by"] == "limit" and 0 < r["ops_completed"] < r["ops_planned"], r
    assert r["answer_ok"], r[
        "answer_note"
    ]  # the table holds the loaded records plus the acknowledged inserts, and the answers that were kept are checked
    assert r["outcome"] == "answered"


def test_the_state_check_of_the_whole_trace_would_fail_a_stopped_run(study, tmp_path, lanes, monkeypatch):
    """The restriction is what makes a stopped run valid: the whole-trace oracle expects every insert."""
    monkeypatch.setenv(kc.CLIENT_MODE_ENV, "threads")
    monkeypatch.setenv(kc.TIMED_LIMIT_ENV, "0.4")
    a, root, work, params, store = study
    tr = params["traces"]["D"]
    trace = data.read_trace(os.path.join(root, tr["file"]))
    full = data.Oracle(trace, params["seed"])
    eng = SlowSQLite(0.01, cpus="0", mem_gb=1)
    r = _run(study, tmp_path, _cell("D.1clients"), eng=eng)
    assert r["answer_ok"] and r["ended_by"] == "limit"
    done = bytearray(len(trace))
    for i in range(40 + r["ops_completed"]):  # one client: the acknowledged operations are the first ones of the trace
        done[i] = 1
    part = full.restricted(done)
    assert part.expected == full.recordcount + sum(
        1 for i in range(len(trace)) if done[i] and trace.ops[i] == data.INSERT
    )
    assert part.expected < full.expected


@pytest.mark.parametrize("mode", ["threads", "processes"])
def test_inserts_with_dependencies_at_the_deadline_leave_no_client_waiting(study, tmp_path, lanes, monkeypatch, mode):
    """Workload D reads the latest inserts. The insert takes longer than the limit, so the clients that depend on it wait for it when the deadline comes."""
    monkeypatch.setenv(kc.CLIENT_MODE_ENV, mode)
    monkeypatch.setenv(kc.TIMED_LIMIT_ENV, "0.5")
    eng = SlowSQLite(0.002, insert_delay=1.5, cpus="0", mem_gb=1)
    t0 = time.monotonic()
    r = _bounded(lambda: _run(study, tmp_path, _cell("D.3clients"), eng=eng), 120)
    assert time.monotonic() - t0 < 100
    assert r["ended_by"] == "limit" and r["answer_ok"], r["answer_note"]
    assert r["ops_completed"] < r["ops_planned"]


@pytest.mark.parametrize("mode", ["threads", "processes"])
def test_a_warm_up_over_its_limit_leaves_the_timed_phase_running(study, tmp_path, lanes, monkeypatch, mode):
    monkeypatch.setenv(kc.CLIENT_MODE_ENV, mode)
    monkeypatch.setenv(kc.WARM_LIMIT_ENV, "0.05")
    eng = SlowSQLite(0.01, insert_delay=0.01, cpus="0", mem_gb=1)
    r = _bounded(lambda: _run(study, tmp_path, _cell("D.3clients"), eng=eng))
    assert r["warm_ended_by"] == "limit" and r["warm_ops_completed"] < r["warm_ops"] == 40
    assert r["answer_ok"], r["answer_note"]
    # a timed operation that depends on an insert of the warm-up that never ran is skipped, not waited for
    assert r["ended_by"] == "count" and r["ops_completed"] + r["skipped_ops"] == r["ops_planned"]


def test_no_operation_completed_is_not_finished(study, tmp_path, lanes, monkeypatch):
    monkeypatch.setenv(kc.CLIENT_MODE_ENV, "threads")
    monkeypatch.setenv(kc.TIMED_LIMIT_ENV, "1e-9")
    r = _bounded(lambda: _run(study, tmp_path, _cell("A.1clients")))
    assert r["outcome"] == "not finished" and r["ops_completed"] == 0 and r["metrics"] == {} and r["p99_ms"] is None
    assert r["ended_by"] == "limit" and "limit of 1e-09 s" in r["error"]


def test_the_limit_is_a_positive_number_of_seconds(monkeypatch):
    for bad in ("0", "-3"):
        monkeypatch.setenv(kc.TIMED_LIMIT_ENV, bad)
        with pytest.raises(ValueError):
            kc.limits()


def test_replay_ends_a_wait_for_an_insert_at_the_deadline():
    ops = [(5, data.READ, "user1", 0, 0, 3)]  # depends on position 3, which no client will acknowledge
    acked, info = bytearray(10), {}
    t0 = time.monotonic()
    span = _bounded(
        lambda: kc.replay(
            ops, {"read": lambda k: None}, acked, 1, None, None, None, time.monotonic() + 0.2, bytearray(10), info
        ),
        30,
    )
    assert 0.15 < time.monotonic() - t0 < 5 and info["stopped"] and not info.get("n") and span >= 0


def test_the_last_wait_before_the_deadline_is_outside_the_active_span():
    ops = [(5, data.READ, "user1", 0, 0, 3)]
    info = {}
    span = _bounded(
        lambda: kc.replay(
            ops,
            {"read": lambda k: None},
            bytearray(10),
            1,
            None,
            None,
            None,
            time.monotonic() + 0.3,
            bytearray(10),
            info,
        ),
        30,
    )
    assert info["stopped"] and span < 0.1  # it waited 0.3 s, which is not active time


def test_an_insert_acknowledged_after_the_deadline_does_not_start_the_dependent_operation():
    class LateAck:
        """The insert is acknowledged, but only after the deadline has passed."""

        def __getitem__(self, i):
            time.sleep(0.3)
            return 1

    ran, done, info = [], bytearray(10), {}
    ops = [(5, data.READ, "user1", 0, 0, 3)]
    _bounded(
        lambda: kc.replay(
            ops, {"read": lambda k: ran.append(k)}, LateAck(), 1, None, None, None, time.monotonic() + 0.1, done, info
        ),
        30,
    )
    assert not ran and info["stopped"] and not done[5]


def test_a_restricted_oracle_has_no_key_of_an_unacknowledged_insert(study):
    _, root, _, params, _ = study
    trace = data.read_trace(os.path.join(root, params["traces"]["D"]["file"]))
    full = data.Oracle(trace, params["seed"])
    ins = [i for i in range(len(trace)) if trace.ops[i] == data.INSERT]
    assert len(ins) >= 2
    done = bytearray(len(trace))
    done[ins[0]] = 1
    part = full.restricted(done)
    first, second = full.names[full.recordcount], full.names[full.recordcount + 1]
    assert first in part.index and second not in part.index and second in full.index

    def rows(inserted):
        return [
            (k, dict(zip(data.FIELDS, data.record_values(k)))) for k in [*full.names[: full.recordcount], *inserted]
        ]

    assert part.check_state(rows([first]), True)[0]
    ok, why = part.check_state(rows([second]), True)  # the same count, but the acknowledged insert is missing
    assert not ok and "not a key of the trace" in why


def test_a_client_that_stops_at_the_deadline_releases_its_peer():
    """Two threads share one deadline: the first stops with an insert it did not make, the second waits for that insert and ends at the same deadline."""
    acked, done, info1, info2 = bytearray(10), bytearray(10), {}, {}
    deadline = time.monotonic() + 0.3
    calls = {"read": lambda k: None, "insert": lambda k, f: time.sleep(0.05)}
    first = [(i, data.INSERT, "user%d" % i, 0, 0, -1) for i in range(0, 4)]
    waiter = [(9, data.READ, "user9", 0, 0, 8)]  # the insert at 8 is in no client's plan
    th = [
        threading.Thread(target=kc.replay, args=(first * 40, calls, acked, 1, None, None, None, deadline, done, info1)),
        threading.Thread(target=kc.replay, args=(waiter, calls, acked, 1, None, None, None, deadline, done, info2)),
    ]
    for t in th:
        t.start()
    for t in th:
        t.join(30)
    assert not any(t.is_alive() for t in th) and info1["stopped"] and info2["stopped"] and not done[9]


def test_a_dependency_of_a_settled_range_is_skipped_not_waited_for():
    ops = [(5, data.READ, "user1", 0, 0, 3), (6, data.READ, "user2", 0, 0, -1)]
    acked, done, info = bytearray(10), bytearray(10), {}
    _bounded(
        lambda: kc.replay(ops, {"read": lambda k: None}, acked, 1, None, None, None, None, done, info, settled_below=4),
        30,
    )
    assert info == {"skipped": 1, "n": 1} and list(done[5:7]) == [0, 1]


def test_the_shared_deadline_is_the_first_clients_start_plus_the_limit():
    clock = ([0.0, 0.0], threading.Lock())
    d1 = kc.phase_deadline(clock, 1, 120.0)
    time.sleep(0.01)
    assert kc.phase_deadline(clock, 1, 120.0) == d1 and clock[0][0] == 0.0 and clock[0][1] != 0.0
    assert kc.phase_deadline(None, 0, 20.0) is None and kc.phase_deadline(clock, 0, None) is None


# ---------------------------------------------------------------- the cells are the design page's


def _design_rows():
    sec = DESIGN.split("### 3.9 Key-value lane")[1].split("**Data.**")[0]
    return {
        m.group(1): (m.group(2).strip(), m.group(3).strip())
        for m in re.finditer(r"^\| ([A-F]) \| ([^|]+) \| ([^|]+) \|$", sec, flags=re.M)
    }


def test_workloads_match_the_design_table():
    design = _design_rows()
    assert sorted(design) == list("ABCDEF")
    for w, spec in data.WORKLOADS.items():
        mine = {("read-modify-write" if k == "rmw" else k): spec[k] for k in data.OP_ORDER if spec.get(k)}
        text, dist = design[w]
        theirs = {
            m.group(1): float(m.group(2))
            for m in re.finditer(r"(read-modify-write|read|update|insert|scan) ([0-9.]+)", text)
        }
        assert dist == spec["distribution"] and theirs == mine, (w, text, mine)
    assert (
        data.WORKLOADS["E"]["maxscanlength"] == 100 and "scans of up to 100 records, uniform length" in design["E"][0]
    )
    assert [c[0] for c in kc.CELLS] == list("ABCDEF") and set(data.RUN_ORDER) == set("ABCDEF")
    assert "in the order A, B, C, F, D, E" in DESIGN and data.RUN_ORDER == list("ABCFDE")


def test_data_defaults_match_the_design():
    assert data.FIELD_COUNT == 10 and data.FIELD_LENGTH == 100 and data.PROFILES["small"]["recordcount"] == 1_000_000
    assert data.PROFILES["small"]["operationcount"] == 1_000_000
    assert (
        "10 fields of 100 bytes each" in DESIGN
        and "`user<hash>` with `insertorder=hashed`" in DESIGN
        and "release 0.17.0" in DESIGN
    )


def test_cell_list_classes():
    cells = kc.cell_list(["sqlite"], "s", (1, 8, 32))
    assert len({core.cell_id(c) for c in cells}) == len(cells) == 3 * (1 + 5) + 1  # and the one strict check cell
    assert all(c["durability_class"] == "-" for c in cells if kc.split_workload(c["workload"])[0] == "C")
    assert all(c["durability_class"] == "bounded" for c in cells if kc.is_write(c) and not kc.is_check(c)) and not any(
        "relaxed" in core.cell_id(c) for c in cells
    )
    assert not kc.is_write({"workload": "C.8clients"}) and kc.is_write({"workload": "A.1clients"})
    assert kc.split_workload("E.32clients") == ("E", 32) and kc.workload_name("F", 4) == "F.4clients"
    assert [c["workload"] for c in kc.cell_list(["x"], "s", (2,))] == [
        "A.2clients",
        "B.2clients",
        "C.2clients",
        "F.2clients",
        "D.2clients",
        "E.2clients",
        "A.2clients",
    ]


# ---------------------------------------------------------------- keys and values follow YCSB 0.17.0 (output of the JDK on a Java transcription of the 0.17.0 `Utils.fnvhash64` and
# `CoreWorkload.buildDeterministicValue`; the released jar was not run)


def test_key_names_equal_the_java_transcription():
    java = {
        0: "user6284781860667377211",
        1: "user8517097267634966620",
        2: "user1820151046732198393",
        999999: "user2744965632448235251",
        123456789: "user2350796791908741607",
        7: "user5465015992139406178",
    }
    for n, want in java.items():
        assert data.key_name(n) == want
    assert data.key_name(5, hashed=False, zeropadding=8) == "user00000005"


def test_templates_equal_the_java_transcription():
    assert (
        data.template("user5465015992139406178:field3")
        == "user5465015992139406178:field3:348052559:95313350:-2110475937:440141507:-129808001:-1252383681:37474"
    )
    assert (
        data.template("user1:field0")
        == "user1:field0:-1268391216:957204686:-1707619825:1341038322:1763193291:176294093:-265525702:-116279813"
    )
    assert (
        data.value("user5465015992139406178", "field3", 17)
        == "user5465015992139406178:field3:s20261203v17:1978528648:-24304054:-844181251:-1059965778:1907600792:-"
    )
    assert data.value("user1", "field0") == data.template("user1:field0") and all(
        len(data.value("user1", f, v)) == 100 for f in data.FIELDS for v in (0, 5)
    )


def test_scrambled_zipfian_zeta_constant():
    """26.46902820178302 is zeta(10^10, 0.99): the exact head plus the Euler-Maclaurin tail agree to better than 1e-9."""
    th, n, m = data.Zipfian.THETA, 200_000, 1e10
    head = sum(1 / math.pow(i, th) for i in range(1, n + 1))

    def f(x):
        return x**-th

    def fp(x):
        return -th * x ** (-th - 1)

    tail = (m ** (1 - th) - n ** (1 - th)) / (1 - th) + (f(m) - f(n)) / 2 + (fp(m) - fp(n)) / 12
    assert abs(head + tail - data.ScrambledZipfian.ZETAN) < 1e-9


# ---------------------------------------------------------------- the trace


def test_trace_is_seeded_and_the_file_is_the_same_bytes(tmp_path):
    t1 = data.generate_trace("A", 2000, 3000)
    t2 = data.generate_trace("A", 2000, 3000)
    t3 = data.generate_trace("A", 2000, 3000, seed=1)
    assert list(t1.keys) == list(t2.keys) and list(t1.keys) != list(t3.keys)
    p1, p2 = str(tmp_path / "a.gz"), str(tmp_path / "b.gz")
    data.write_trace(p1, t1)
    data.write_trace(p2, t2)
    assert data.sha256_file(p1) == data.sha256_file(p2)
    back = data.read_trace(p1)
    assert (
        back.header == t1.header
        and list(back.ops) == list(t1.ops)
        and list(back.keys) == list(t1.keys)
        and list(back.args) == list(t1.args)
    )
    assert list(back.vers) == list(t1.vers) and len(back) == 3000 + data.warm_of(3000)


@pytest.mark.parametrize("w", list("ABCDEF"))
def test_trace_mix_follows_the_workload(w):
    t = data.generate_trace(w, 5000, 20000)
    n = len(t)
    counts = data.op_counts(t)
    for k, share in data.WORKLOADS[w].items():
        if k in data.OP_ORDER:
            assert abs(counts.get(k, 0) / n - share) < 0.02, (w, k, counts)
    assert set(counts) == {k for k in data.OP_ORDER if data.WORKLOADS[w].get(k)}
    last = 4999
    for i in range(n):
        op, k, arg, ver = t.op(i)
        if op == data.INSERT:
            assert k == last + 1 and ver == 0
            last = k
        else:
            assert 0 <= k <= last  # no operation names a key that is not inserted yet
        if op in (data.UPDATE, data.RMW):
            assert ver == i + 1 and 0 <= arg < data.FIELD_COUNT
        if op == data.SCAN:
            assert 1 <= arg <= 100


def _top_share(keys, frac):
    from collections import Counter

    c = sorted(Counter(keys).values(), reverse=True)
    return sum(c[: max(1, int(len(c) * frac))]) / len(keys)


def test_distributions_zipfian_latest_uniform():
    rc = 10000
    z = data.generate_trace("C", rc, 30000)
    assert (
        _top_share(z.keys, 0.01) > 0.15
    )  # a few keys take a large share (the scrambled generator spreads the tail of 10^10 ranks over the keys)
    assert len(set(z.keys)) < rc  # and many keys are never asked for
    spec = dict(data.WORKLOADS["C"], distribution="uniform")
    old = data.WORKLOADS["C"]
    try:
        data.WORKLOADS["C"] = spec
        u = data.generate_trace("C", rc, 30000)
    finally:
        data.WORKLOADS["C"] = old
    assert _top_share(u.keys, 0.01) < 0.05 and max(u.keys) < rc and len(set(u.keys)) > rc * 0.9
    d = data.generate_trace("D", rc, 30000)
    last, dist = rc - 1, []
    for i in range(len(d)):
        op, k, _, _ = d.op(i)
        if op == data.INSERT:
            last = k
        else:
            dist.append(last - k)
    dist.sort()
    assert dist[len(dist) // 2] < rc * 0.05 and dist[0] == 0  # reads of recent keys, the newest one included


def test_unknown_distribution_is_refused():
    old = data.WORKLOADS["C"]
    try:
        data.WORKLOADS["C"] = dict(old, distribution="hotspot")
        with pytest.raises(ValueError):
            data.generate_trace("C", 100, 10)
    finally:
        data.WORKLOADS["C"] = old


def test_manifest_verifies_and_detects_change(study, tmp_path):
    a, root, work, params, store = study
    man = json.load(open(os.path.join(root, "inputs.json")))
    assert core.verify_inputs(root, man) == [] and key_value_cli.cmd_check_data(a) == 0
    other = str(tmp_path / "other")
    data.write_inputs(other, "smoke", log=lambda *_: None)
    assert json.load(open(os.path.join(other, "inputs.json"))) == man  # the same seed gives the same files
    f = data.trace_path(other, "A")
    open(f, "ab").write(b"x")
    assert core.verify_inputs(other, man)
    assert key_value_cli.cmd_check_data(argparse.Namespace(data_root=other, work=work)) == 1
    assert key_value_cli.cmd_prepare(argparse.Namespace(data_root=other, work=str(tmp_path / "w"))) == 1


# ---------------------------------------------------------------- the data-integrity checker


def _rec(key="user9", version=0):
    return {f: data.value(key, f, version) for f in data.FIELDS}


def test_integrity_accepts_right_records_and_names_each_defect():
    k = "user9"
    assert data.check_record(k, _rec(k)) == (True, "")
    assert data.check_record(k, _rec(k, 7))[0]
    assert not data.check_record(k, {})[0] and "no fields" in data.check_record(k, {})[1]
    r = _rec(k)
    del r["field4"]
    assert "missing" in data.check_record(k, r)[1]
    r = _rec(k)
    r["field2"], r["field3"] = r["field3"], r["field2"]
    assert not data.check_record(k, r)[0]  # swapped fields
    r = _rec(k)
    r["field1"] = r["field1"][:-1] + ("0" if r["field1"][-1] != "0" else "1")
    assert "differs from the template" in data.check_record(k, r)[1]  # one character
    r = _rec(k)
    r["field1"] = r["field1"][:99]
    assert not data.check_record(k, r)[0]  # truncated
    assert not data.check_record("user8", _rec(k))[0]  # the record of another key
    r = _rec(k)
    r["field0"] = None
    assert "not text" in data.check_record(k, r)[1]
    # versions: a write that the trace never made, and a stale value for a single client
    r = _rec(k)
    r["field5"] = data.value(k, "field5", 42)
    assert data.check_record(k, r, allowed=lambda f: {0, 42} if f == "field5" else {0})[0]
    assert "never written" in data.check_record(k, r, allowed=lambda f: {0})[1]
    assert "last write" in data.check_record(k, _rec(k), last=lambda f: 42 if f == "field5" else 0)[1]


def test_digest_is_order_independent_and_sees_one_changed_character():
    rows = [(k, v) for _, k, v in data.iter_records(50)]
    a = data.table_digest(rows)
    assert a == data.table_digest(list(reversed(rows))) == data.expected_load_digest(50) and a["rows"] == 50
    k, v = rows[3]
    rows[3] = (k, v[:2] + [v[2][:-1] + "x"] + v[3:])
    assert data.table_digest(rows)["digest"] != a["digest"]


def test_oracle_state_check(study):
    a, root, work, params, store = study
    trace = data.read_trace(os.path.join(root, params["traces"]["A"]["file"]))
    o = data.Oracle(trace)
    rows = {k: _rec(k) for k in o.names}
    for (kn, f), vers in o.log.items():  # the last write of the trace to each field
        rows[o.names[kn]][data.FIELDS[f]] = data.value(o.names[kn], data.FIELDS[f], vers[-1])
    assert o.check_state(list(rows.items()), True) == (True, "")
    kn, f = next(iter(o.log))
    k0 = o.names[kn]
    stale = dict(rows, **{k0: dict(rows[k0], **{data.FIELDS[f]: data.value(k0, data.FIELDS[f], 0)})})
    assert not o.check_state(list(stale.items()), True)[0]  # a lost update is seen by a single client
    assert not o.check_state(list(stale.items()), False)[
        0
    ]  # nor by several clients: the load value cannot be left once a write was acknowledged
    twice = [(kf, v) for kf, v in o.log.items() if len(v) >= 2]
    assert twice  # workload A writes some fields more than once
    (kn2, f2), v2 = twice[0]
    k2 = o.names[kn2]
    older = dict(rows, **{k2: dict(rows[k2], **{data.FIELDS[f2]: data.value(k2, data.FIELDS[f2], v2[0])})})
    assert (
        not o.check_state(list(older.items()), True)[0] and o.check_state(list(older.items()), False)[0]
    )  # the order of two writes to one field is open
    short = list(rows.items())[:-1]
    assert not o.check_state(short, True)[0] and "records" in o.check_state(short, True)[1]


def test_state_check_without_the_sample_still_sees_touched_fields(study, monkeypatch):
    a, root, work, params, store = study
    monkeypatch.setattr(data, "STATE_SAMPLE", 3)
    o = data.Oracle(data.read_trace(os.path.join(root, params["traces"]["A"]["file"])))
    assert len(o.sample) == 3
    rows = {k: _rec(k) for k in o.names}
    for (kn, f), vers in o.log.items():
        rows[o.names[kn]][data.FIELDS[f]] = data.value(o.names[kn], data.FIELDS[f], vers[-1])
    assert o.check_state(list(rows.items()), True) == (True, "")
    kn, f = next((kf for kf in o.log if kf[0] not in o.sample and kf[0] < o.recordcount))
    k0 = o.names[kn]
    rows[k0][data.FIELDS[f]] = data.value(k0, data.FIELDS[f], 0)
    ok, note = o.check_state(list(rows.items()), True)
    assert not ok and k0 in note
    # a record that nothing touched and the sample does not cover is not looked at again by a run (the load was checked in full)
    untouched = next(k for kk, k in enumerate(o.names[: o.recordcount]) if kk not in o.sample and kk not in o.written)
    rows[k0][data.FIELDS[f]] = data.value(k0, data.FIELDS[f], o.log[(kn, f)][-1])
    rows[untouched]["field0"] = "x"
    assert o.check_state(list(rows.items()), True)[0]


# ---------------------------------------------------------------- an engine end to end (SQLite of the Python build)


def test_the_bulk_load_gives_the_oracles_state(study, tmp_path):
    a, root, work, params, store = study
    e = ke.KVSQLite(cpus="0", mem_gb=1)
    info = e.load(root, str(tmp_path / "bulk"))
    assert info["digest"] == params["load_digest"]["digest"] and info["digest_rows"] == 1000
    assert (
        info["load_durability"]["synchronous"] == "NORMAL"
        and info["load_durability"]["requested"] == "bounded"
        and "executemany" in info["ingest_path"]
    )
    e = ke.KVSQLite(cpus="0", mem_gb=1)
    e.open(store, str(tmp_path / "chk"), False)
    assert e.digest() == params["load_digest"] and e.count() == 1000
    e.close()


@pytest.mark.parametrize("clients", [1, 3])
def test_sqlite_runs_every_workload(study, tmp_path, lanes, clients):
    rows = []
    for w in data.RUN_ORDER:
        for d in ("-" if w == "C" else "bounded",):
            c = {
                "backend": "sqlite",
                "lane": kc.LANE,
                "scale": "s",
                "workload": kc.workload_name(w, clients),
                "durability_class": d,
            }
            rows.append(_run(study, tmp_path, c))
    assert len(rows) == 6 and all(r["outcome"] == "answered" for r in rows), [
        (r["workload"], r["outcome"], r.get("error"), r.get("answer_note")) for r in rows if r["outcome"] != "answered"
    ]
    assert all(
        r["harness"] == "key_value_lane/1"
        and r["clients"] == clients
        and r["metrics"]
        and set(r["metrics"]) == {"median_ms", "ops_per_s"}
        for r in rows
    )
    assert all(r["ops"] == 400 and r["warm_ops"] == data.warm_of(400) and r["verified_records"] > 0 for r in rows)
    assert all(r["trace_sha256"] and "executemany" in r["ingest_path"] for r in rows)
    by = {(r["workload"], r["durability_class"]): r for r in rows}
    w = kc.workload_name
    assert set(by[(w("A", clients), "bounded")]["per_op"]) == {"read", "update"} and set(
        by[(w("E", clients), "bounded")]["per_op"]
    ) == {"scan", "insert"}
    assert set(by[(w("F", clients), "bounded")]["per_op"]) == {"read", "rmw"} and set(
        by[(w("C", clients), "-")]["per_op"]
    ) == {"read"}


def test_durability_class_is_read_back_onto_the_row(study, tmp_path, lanes):
    for d, want in (("bounded", "NORMAL"), ("strict", "FULL")):
        r = _run(
            study,
            tmp_path,
            {"backend": "sqlite", "lane": kc.LANE, "scale": "s", "workload": "A.1clients", "durability_class": d},
        )
        assert (
            r["durability_class"] == d
            and r["settings"]["synchronous"] == want
            and r["settings_ok"] is True
            and r["engine_class"] == "in-process"
        )


def test_a_setting_that_differs_is_not_run(study, tmp_path, lanes, monkeypatch):
    monkeypatch.setattr(ke.KVSQLite, "expected_settings", lambda self: {"synchronous": "EXTRA"})
    r = _run(
        study,
        tmp_path,
        {"backend": "sqlite", "lane": kc.LANE, "scale": "s", "workload": "A.1clients", "durability_class": "strict"},
    )
    assert r["outcome"] == "not run" and "settings read back differ" in r["error"]


def test_a_wrong_answer_is_wrong_not_answered(study, tmp_path, lanes):
    # a read that returns the record of the neighbouring key
    r = faulty_run(study, tmp_path, "C.1clients", "-", "read_neighbour")
    assert r["outcome"] == "wrong" and "field0" in r["answer_note"]
    # an update that is acknowledged and not applied
    for clients in (1, 2):
        assert faulty_run(study, tmp_path, f"A.{clients}clients", "strict", "update_dropped")["outcome"] == "wrong", (
            clients
        )
    # a scan that stops one record short
    assert faulty_run(study, tmp_path, "E.1clients", "strict", "scan_short")["outcome"] == "wrong"
    # an insert that is dropped: the count is wrong at the state check
    assert faulty_run(study, tmp_path, "D.1clients", "strict", "insert_dropped")["outcome"] == "wrong"


def test_a_scan_with_a_damaged_edge_record_is_wrong(study, tmp_path, lanes):
    r = faulty_run(study, tmp_path, "E.1clients", "strict", "scan_damaged")
    assert r["outcome"] == "wrong" and "field7" in r["answer_note"]


def test_an_engine_error_is_a_result(study, tmp_path, lanes):
    r = faulty_run(study, tmp_path, "C.3clients", "-", "read_error")
    assert r["outcome"] == "error" and "the engine failed" in r["error"]


def test_a_failed_client_does_not_hang_the_others(study, tmp_path, lanes):
    r = faulty_run(study, tmp_path, "D.3clients", "strict", "insert_error")
    assert r["outcome"] == "error" and "insert refused" in r["error"]


def test_the_registered_mode_is_processes_and_each_client_has_its_own_session(study, tmp_path, lanes, monkeypatch):
    monkeypatch.delenv(kc.CLIENT_MODE_ENV, raising=False)
    assert kc.CLIENT_MODES[0] == "processes" and kc.client_mode() == "processes"
    for c in (1, 3):
        r = _run(
            study,
            tmp_path,
            {
                "backend": "sqlite",
                "lane": kc.LANE,
                "scale": "s",
                "workload": f"A.{c}clients",
                "durability_class": "strict",
            },
        )
        assert r["outcome"] == "answered" and r["client_mode"] == "processes" and r["children_cpu_s"] > 0, c
    monkeypatch.setenv(kc.CLIENT_MODE_ENV, "threads")
    r = _run(
        study,
        tmp_path,
        {"backend": "sqlite", "lane": kc.LANE, "scale": "s", "workload": "A.3clients", "durability_class": "strict"},
    )
    assert r["outcome"] == "answered" and r["client_mode"] == "threads"
    monkeypatch.setenv(kc.CLIENT_MODE_ENV, "fibers")
    with pytest.raises(ValueError):
        kc.client_mode()


def test_clients_hold_disjoint_slices_that_cover_the_trace(study):
    _, root, _, params, _ = study
    tr = params["traces"]["D"]
    trace = data.read_trace(os.path.join(root, tr["file"]))
    oracle = data.Oracle(trace, params["seed"])
    plans = kc.build_plans(trace, oracle, data.insert_positions(trace), 3)
    seen = sorted(x[0] for p_ in plans for ph in ("warm", "timed") for x in p_[ph])
    assert seen == list(range(len(trace))) and all(x[0] < trace.header["warm"] for p_ in plans for x in p_["warm"])
    assert all(x[0] >= trace.header["warm"] for p_ in plans for x in p_["timed"])
    assert kc.keys_hash(["a", "b"]) == kc.keys_hash(["a", "b"]) != kc.keys_hash(["ab"])


def test_an_engine_with_one_writer_process_cannot_run_writing_clients_as_processes(study, tmp_path, lanes, monkeypatch):
    class OneWriter(ke.KVSQLite):
        MULTI_PROCESS_WRITERS = False

    monkeypatch.delenv(kc.CLIENT_MODE_ENV, raising=False)

    def cell(w, d):
        return {"backend": "sqlite", "lane": kc.LANE, "scale": "s", "workload": w, "durability_class": d}

    r = _run(study, tmp_path, cell("A.3clients", "strict"), eng=OneWriter(cpus="0", mem_gb=1))
    assert (
        r["outcome"] == "cannot express"
        and "one process to write" in r["error"]
        and r["metrics"] == {}
        and r["client_mode"] == "processes"
        and r["clients"] == 3
    )
    assert _run(study, tmp_path, cell("C.3clients", "-"), eng=OneWriter(cpus="0", mem_gb=1))["outcome"] == "answered"
    assert (
        _run(study, tmp_path, cell("A.1clients", "strict"), eng=OneWriter(cpus="0", mem_gb=1))["outcome"] == "answered"
    )


# ---------------------------------------------------------------- qualify: forms and outcomes


def test_sqlite_qualifies_every_operation(study, tmp_path):
    a, root, work, params, store = study
    eng = ke.KVSQLite(cpus="0", mem_gb=1)
    eng.open(store, str(tmp_path / "q"), True)
    forms = {k: kc.qualify_kind(eng, k, params["recordcount"], lambda e: "error") for k in ke.KINDS}
    eng.close()
    assert {k: f["outcome"] for k, f in forms.items()} == {k: "answered" for k in ke.KINDS}
    for letter in "ABCDEF":
        assert kc.workload_forms(forms, letter)["outcome"] == "answered"
    assert kc.workload_forms({"read": forms["read"]}, "A") == {}


def test_a_session_without_an_ordered_range_read_cannot_express_workload_e(study, tmp_path, monkeypatch):
    a, root, work, params, store = study

    def no_scan(self, start, n):
        raise NotImplementedError("the engine has no ordered range read")

    monkeypatch.setattr(ke.SQLSession, "scan", no_scan)
    eng = ke.KVSQLite(cpus="0", mem_gb=1)
    eng.open(store, str(tmp_path / "q"), True)
    scan = kc.qualify_kind(eng, "scan", params["recordcount"], lambda e: "error")
    eng.close()
    assert (
        scan["outcome"] == "cannot express"
        and "ordered range read" in scan["error"]
        and scan["tried"][0]["form"] == "scan"
    )
    f = kc.workload_forms({"insert": {"form": "insert", "outcome": "answered"}, "scan": scan}, "E")
    assert not f.get("form") and f["outcome"] == "cannot express" and f["error"].startswith("scan:")


def test_a_second_form_is_a_rewrite_and_a_wrong_form_is_wrong(study, tmp_path, monkeypatch):
    a, root, work, params, store = study
    monkeypatch.setattr(ke.SQLSession, "rmw_bad", lambda self, key, f, v: self.read("nope-nope"), raising=False)
    monkeypatch.setattr(
        ke.SQLSession,
        "rmw_native",
        lambda self, key, f, v: (_ for _ in ()).throw(NotImplementedError("no such statement")),
        raising=False,
    )
    eng = ke.KVSQLite(cpus="0", mem_gb=1)
    eng.open(store, str(tmp_path / "q"), True)
    monkeypatch.setitem(ke.KVSQLite.FORMS, "rmw", ["rmw_native", "rmw"])
    f = kc.qualify_kind(eng, "rmw", params["recordcount"], lambda e: "error")
    assert f["outcome"] == "rewrite" and f["form"] == "rmw" and f["tried"][0]["status"] == "error"
    monkeypatch.setitem(ke.KVSQLite.FORMS, "rmw", ["rmw_bad"])
    assert kc.qualify_kind(eng, "rmw", params["recordcount"], lambda e: "error")["outcome"] == "wrong"
    eng.close()


# ---------------------------------------------------------------- engines that are not run are rows, never gaps


def test_stub_and_unavailable_cells_are_not_run_rows(tmp_path, lanes, monkeypatch):
    monkeypatch.setenv("KV_REDIS_URL", "redis://127.0.0.1:1/0")  # nothing listens there
    assert "redis" in ke.ENGINES and ke.KVRedis.unavailable_reason()
    assert ke.KVSQLite.unavailable_reason() is None
    monkeypatch.setitem(
        key_value_cli.ENGINES, "stubengine", ke._stub("stubengine", "served")
    )  # every engine of the roster has a class now: the stub machinery is tried on a made-up one
    a = argparse.Namespace(backends="stubengine,redis,sqlite", only="", work=str(tmp_path), clients="1,8")
    cs = key_value_cli.study_cells(a)
    for b in ("stubengine", "redis"):
        mine = [(c, f) for c, f in cs if c["backend"] == b]
        assert len(mine) == 2 * (1 + 5) + 1 and all(f["outcome"] == "not run" and f["error"] for _, f in mine)
    assert all(not f.get("form") for c, f in cs if c["backend"] == "sqlite")  # no forms file yet
    stub = [(c, f) for c, f in cs if c["backend"] == "stubengine"]
    ctx = {"work": str(tmp_path), "run_name": "t"}
    driver.static_rows(ctx, stub)
    rows = core.read_rows(os.path.join(str(tmp_path), "rows.jsonl"))
    assert (
        len(rows) == 13
        and {r["outcome"] for r in rows} == {"not run"}
        and all(r["harness"] == "key_value_lane/1" for r in rows)
    )
    for name, cls in ke.STUBS.items():
        assert cls.STUB and name in key_value_cli.BACKENDS
    assert not ke.KVDuckDB.unavailable_reason() or "duckdb" in ke.KVDuckDB.unavailable_reason()


def test_integrity_skips_an_engine_that_load_skipped(tmp_path, lanes, monkeypatch, capsys):
    monkeypatch.setenv(
        "KV_REDIS_URL", "redis://127.0.0.1:1/0"
    )  # nothing listens there: load skips, so no store exists and integrity must not open one
    a = argparse.Namespace(backend="redis", work=str(tmp_path), data_root=str(tmp_path))
    assert key_value_cli.cmd_integrity(a) == 0 and "redis: skipped" in capsys.readouterr().out


def test_a_skipped_load_removes_an_earlier_loads_record(tmp_path, lanes, monkeypatch, capsys):
    monkeypatch.setenv("KV_REDIS_URL", "redis://127.0.0.1:1/0")  # nothing listens: this load skips
    monkeypatch.setattr(key_value_cli, "check", lambda a: (None, []))
    monkeypatch.setattr(key_value_cli, "make_engine", lambda *args, **kw: None)
    (tmp_path / "params.json").write_text("{}")
    store = tmp_path / "store" / "redis"
    store.mkdir(parents=True)
    (store / "load.json").write_text("{}")  # left by an earlier load in a reused work directory
    a = argparse.Namespace(backend="redis", work=str(tmp_path), data_root=str(tmp_path))
    assert key_value_cli.cmd_load(a) == 0 and not (store / "load.json").exists()
    assert key_value_cli.cmd_integrity(a) == 0 and "its load did not run" in capsys.readouterr().out


def test_integrity_skips_an_engine_whose_load_skipped_even_if_it_answers_now(tmp_path, lanes, monkeypatch, capsys):
    monkeypatch.setattr(
        ke.KVRedis, "unavailable_reason", classmethod(lambda cls: None)
    )  # it answers now, but no load wrote a store
    a = argparse.Namespace(backend="redis", work=str(tmp_path), data_root=str(tmp_path))
    assert key_value_cli.cmd_integrity(a) == 0 and "its load did not run" in capsys.readouterr().out


def test_integrity_fails_an_engine_that_loaded_but_is_unavailable_now(tmp_path, lanes, monkeypatch, capsys):
    monkeypatch.setenv("KV_REDIS_URL", "redis://127.0.0.1:1/0")
    store = tmp_path / "store" / "redis"
    store.mkdir(parents=True)
    (store / "load.json").write_text("{}")  # load wrote its store, so integrity may not skip it
    a = argparse.Namespace(backend="redis", work=str(tmp_path), data_root=str(tmp_path))
    assert key_value_cli.cmd_integrity(a) == 1 and "integrity not run" in capsys.readouterr().out


def test_qualify_and_run_one_on_a_skipped_load_name_the_skip(tmp_path, lanes, monkeypatch):
    monkeypatch.setenv("KV_REDIS_URL", "redis://127.0.0.1:1/0")  # nothing listens there: no store, no load.json
    a = argparse.Namespace(
        backend="redis", work=str(tmp_path), cell_json=json.dumps({"backend": "redis", "durability_class": "bounded"})
    )
    for f in (key_value_cli.cmd_qualify, key_value_cli.cmd_run_one):
        with pytest.raises(RuntimeError, match="redis: its load did not run.*skipped.*no Redis server answers"):
            f(a)


def test_redis_adapter_settings_follow_the_class():
    assert ke.KVRedis(durability="bounded").expected_settings() == {"appendonly": "yes", "appendfsync": "everysec"}
    s = ke.KVRedis(durability="strict")
    assert s.expected_settings() == {"appendonly": "yes", "appendfsync": "always"}
    assert s.klass == "served" and "ZRANGEBYLEX" in " ".join(s.index_plan()) and "pipeline" in s.INGEST_PATH


def _silent_ping(self):
    import redis

    # the probe's effective timeouts, read from the client it built: a silent server would wait this long
    _silent_ping.seen = dict(self.connection_pool.connection_kwargs)
    raise redis.ConnectionError("silent")


def test_the_redis_probe_timeout_is_one_second_whatever_the_url_says(monkeypatch):
    import redis

    monkeypatch.setattr(redis.Redis, "ping", _silent_ping)
    monkeypatch.setenv(
        "KV_REDIS_URL", "redis://127.0.0.1:1/0?socket_timeout=30&socket_connect_timeout=30"
    )  # nothing is dialled: ping is stubbed
    assert ke.KVRedis.unavailable_reason().startswith("no Redis server answers at redis://127.0.0.1:1 (")
    assert _silent_ping.seen["socket_timeout"] == 1 and _silent_ping.seen["socket_connect_timeout"] == 1


def test_the_redis_start_probe_has_a_read_timeout(monkeypatch):
    seen = []
    monkeypatch.delenv("KV_REDIS_URL", raising=False)
    monkeypatch.setattr(
        ke.subprocess, "run", lambda *a, **kw: types.SimpleNamespace(returncode=0, stdout="", stderr="")
    )
    monkeypatch.setattr(ke.tl, "_sh", lambda *a, **kw: types.SimpleNamespace(stdout="127.0.0.1:49152\n", stderr=""))
    monkeypatch.setattr(ke.shutil, "which", lambda x: "/usr/bin/docker")
    monkeypatch.setattr(
        "redis.Redis.from_url", lambda url, **kw: seen.append(kw) or types.SimpleNamespace(ping=lambda: None)
    )
    e = ke.KVRedis()
    e._start()
    assert seen == [{"socket_connect_timeout": 1, "socket_timeout": 1}]
    e._stop()


def test_the_redis_probe_message_never_shows_the_password(monkeypatch):
    import redis

    monkeypatch.setattr(redis.Redis, "ping", lambda self: (_ for _ in ()).throw(redis.ConnectionError("refused")))
    monkeypatch.setenv("KV_REDIS_URL", "redis://bench:s3cr3t-pw@10.0.0.7:6380/3?password=qs-pw")
    msg = ke.KVRedis.unavailable_reason()
    assert msg == "no Redis server answers at redis://10.0.0.7:6380 (ConnectionError)"
    assert "s3cr3t" not in msg and "qs-pw" not in msg and "bench" not in msg


def test_a_url_that_does_not_parse_is_shown_as_a_constant(monkeypatch):
    monkeypatch.setenv(
        "KV_REDIS_URL", "redis://:s3cr3t-pw@[::1"
    )  # from_url raises ValueError; the message must not raise or echo the URL
    msg = ke.KVRedis.unavailable_reason()
    assert msg == "no Redis server answers at <KV_REDIS_URL, unparsable> (ValueError)"
    assert "s3cr3t" not in msg


@pytest.mark.parametrize(
    "url, shown",
    [
        ("redis://:pw@cache.local:6379/0", "redis://cache.local:6379"),
        ("rediss://u:pw@[::1]:6380/2", "rediss://[::1]:6380"),
        ("redis://127.0.0.1:6379", "redis://127.0.0.1:6379"),
        ("redis://[::1", "<KV_REDIS_URL, unparsable>"),
        (
            "redis://u:s3cr3t-pw#@host/0",
            "<KV_REDIS_URL, unparsable>",
        ),  # urlsplit parses it, the port does not: no password text may show
        ("redis://u:s3cr3t%23pw@host:6379/0", "redis://host:6379"),  # an encoded '#' is a valid password
        (
            "redis://127.0.0.1:12/secret@host/0",
            "<KV_REDIS_URL, unparsable>",
        ),  # a raw '/' in a password: the rest lands in the path
        ("redis://:12#x@host/0", "<KV_REDIS_URL, unparsable>"),  # a raw '#': the port would show the password's digits
        (
            "redis://u:12?x@host/0",
            "<KV_REDIS_URL, unparsable>",
        ),  # a raw '?': the user and digits would show as host and port
        (
            "redis://localhost:6379/2?db=3",
            "redis://localhost:6379",
        ),  # redis-py takes db 3 here, so no database is shown at all
    ],
)
def test_without_credentials_keeps_scheme_host_and_port(url, shown):
    assert ke.without_credentials(url) == shown


def test_redis_starts_one_pinned_container_per_run_and_removes_it(monkeypatch):
    monkeypatch.delenv("KV_REDIS_URL", raising=False)
    calls = []

    def run(args, **kw):
        calls.append(args)
        return types.SimpleNamespace(returncode=0, stdout="", stderr="")

    def sh(*args, **kw):
        calls.append(list(args))
        return types.SimpleNamespace(stdout="127.0.0.1:49152\n", stderr="")

    monkeypatch.setattr(ke.subprocess, "run", run)
    monkeypatch.setattr(ke.tl, "_sh", sh)
    monkeypatch.setattr(ke.shutil, "which", lambda x: "/usr/bin/docker")
    assert ke.KVRedis.unavailable_reason() is None
    ready = []
    monkeypatch.setattr("redis.Redis.from_url", lambda url, **kw: types.SimpleNamespace(ping=lambda: ready.append(url)))
    e = ke.KVRedis(cpus="0-3", mem_gb=4)
    e._start()
    args = next(c for c in calls if c[:2] == ["docker", "run"] and "-d" in c)
    job_labels = [x for x in args if str(x).startswith("humemops.job=")]
    job = os.environ.get("HUMEMOPS_JOB")  # the job label rides along exactly under a host job
    assert job_labels == ([f"humemops.job={job}"] if job else [])
    assert args[-1] == ke.KVRedis.IMAGE and "@sha256:" in args[-1]
    assert args[args.index("--cpuset-cpus") + 1] == "0-3" and args[args.index("--memory") + 1] == ke.tl.docker_memory(4)
    assert ke.tl.LABEL in args and ke.tl.RUN_LABEL in args and args[args.index("-p") + 1] == "127.0.0.1::6379"
    assert e.url_ == "redis://127.0.0.1:49152/0" and ready == [e.url_]
    name = e.cname
    e._stop()
    assert ["docker", "rm", "-f", "-v", name] in calls and e.cname is None and e.url_ is None
    other = ke.KVRedis()
    other._start()
    assert other.cname != name  # a name of its own per run
    monkeypatch.setattr(ke.shutil, "which", lambda x: None)
    assert ke.KVRedis.unavailable_reason() == "docker is not available"


def test_redis_open_that_fails_removes_its_container(monkeypatch, tmp_path):
    monkeypatch.delenv("KV_REDIS_URL", raising=False)
    (tmp_path / "redis_spec.json").write_text('{"recordcount": 3}')
    removed = []
    e = ke.KVRedis()

    def start():
        e.cname, e.url_ = "kv-redis-test", "redis://127.0.0.1:1/0"

    def connect():
        raise ConnectionError("refused")

    monkeypatch.setattr(e, "_start", start)
    monkeypatch.setattr(e, "_connect", connect)
    monkeypatch.setattr(ke.tl, "_sh", lambda *a, **kw: removed.append(list(a)))
    with pytest.raises(ConnectionError):
        e.open(str(tmp_path), str(tmp_path), False)
    assert removed == [["docker", "rm", "-f", "-v", "kv-redis-test"]] and e.cname is None


def test_duckdb_is_flagged_stricter():
    assert ke.KVDuckDB(durability="strict").class_flag() == "stricter"
    assert ke.KVSQLite(durability="strict").class_flag() is None


def test_duckdb_runs_when_installed(study, tmp_path, lanes):
    pytest.importorskip("duckdb")
    a, root, work, params, _ = study
    e = ke.KVDuckDB(cpus="0", mem_gb=1)
    info = e.load(root, str(tmp_path / "duck"))
    assert info["digest"] == params["load_digest"]["digest"]
    forms = {k: {"form": k, "outcome": "answered"} for k in ke.KINDS}
    st = (a, root, work, params, str(tmp_path / "duck"))

    def cell(b, w, d):
        return {"backend": b, "lane": kc.LANE, "scale": "s", "workload": w, "durability_class": d}

    # the registered mode: processes. One writer process per file: writing clients cannot run, one client and the read-only workload do
    r = _run(st, tmp_path, cell("duckdb", "F.3clients", "strict"), eng=ke.KVDuckDB(cpus="0", mem_gb=1), forms=forms)
    assert r["outcome"] == "cannot express" and "duckdb_threads" in r["error"] and r["metrics"] == {}
    r = _run(st, tmp_path, cell("duckdb", "F.1clients", "strict"), eng=ke.KVDuckDB(cpus="0", mem_gb=1), forms=forms)
    assert r["outcome"] == "answered" and r["class_flag"] == "stricter" and r["client_mode"] == "processes"
    r = _run(st, tmp_path, cell("duckdb", "C.3clients", "-"), eng=ke.KVDuckDB(cpus="0", mem_gb=1), forms=forms)
    assert r["outcome"] == "answered" and r["client_mode"] == "processes"
    # the DuckDB-only row set: threads of one process, with writing clients
    for w, d in (("F.3clients", "strict"), ("A.3clients", "strict"), ("E.3clients", "strict"), ("C.3clients", "-")):
        r = _run(
            st,
            tmp_path,
            cell("duckdb_threads", w, d),
            eng=ke.KVDuckDBThreads(cpus="0", mem_gb=1, durability="strict"),
            forms=forms,
        )
        assert r["outcome"] == "answered" and r["client_mode"] == "threads" and r["clients"] == 3, (
            w,
            r.get("error"),
            r.get("answer_note"),
        )


def test_the_duckdb_thread_row_set_is_its_own_engine(monkeypatch):
    monkeypatch.delenv(kc.CLIENT_MODE_ENV, raising=False)
    t, d = ke.KVDuckDBThreads(), ke.KVDuckDB()
    assert ke.ENGINES["duckdb_threads"] is ke.KVDuckDBThreads and t.name == "duckdb_threads" != d.name
    assert kc.mode_of(t) == "threads" and kc.mode_of(d) == "processes" and kc.mode_of(ke.KVSQLite()) == "processes"
    assert d.MULTI_PROCESS_WRITERS is False and t.class_flag() == ke.KVDuckDB(durability="strict").class_flag()
    assert t.FILE == d.FILE and t.unavailable_reason() == d.unavailable_reason()
    monkeypatch.setenv(
        kc.CLIENT_MODE_ENV, "threads"
    )  # the global opt-in does not turn the process row sets into the thread row set, or the reverse
    assert kc.mode_of(t) == "threads" and kc.mode_of(d) == "threads"
    cells = kc.cell_list(["duckdb", "duckdb_threads"], "s", (1, 8))
    assert len({core.cell_id(c) for c in cells}) == len(cells)


# ---------------------------------------------------------------- the command line steps


def test_cli_steps_on_a_tiny_root(study, tmp_path, capsys):
    a0, root, work0, params, _ = study
    work = str(tmp_path / "work")
    shutil.copytree(work0, work)  # this test damages its store: it works on a copy
    a = argparse.Namespace(**dict(vars(a0), work=work))
    store = os.path.join(work, "store", "sqlite")
    assert key_value_cli.cmd_integrity(a) == 0 and "0 wrong, digest equal" in capsys.readouterr().out
    assert key_value_cli.cmd_qualify(a) == 0
    forms = json.load(open(os.path.join(work, "forms_sqlite.json")))
    assert set(forms) == set(ke.KINDS) and all(f["outcome"] == "answered" for f in forms.values())
    load = json.load(open(os.path.join(store, "load.json")))
    assert load["digest_ok"] and "executemany" in load["ingest_path"] and load["rows"] == {"usertable": 1000}
    assert load["load_durability"]["synchronous"] == "NORMAL"
    with pytest.raises(SystemExit, match="not registered"):  # no class but bounded and strict is registered
        key_value_cli.make_engine("sqlite", argparse.Namespace(cpus="0", mem_gb=1), "relaxed")
    # a table with one changed character fails the integrity step
    import sqlite3

    cx = sqlite3.connect(os.path.join(store, "usertable.sqlite"))
    cx.execute(
        "UPDATE usertable SET field2 = substr(field2, 1, 50) || 'x' || substr(field2, 52) WHERE ycsb_key = (SELECT min(ycsb_key) FROM usertable)"
    )
    cx.commit()
    cx.close()
    assert key_value_cli.cmd_integrity(a) == 1 and "1 wrong, digest DIFFERS" in capsys.readouterr().out


# ---------------------------------------------------------------- the passes are the table lanes' own


def test_no_pass_logic_is_copied():
    names = (
        "def build_schedule",
        "def schedule_check",
        "def parallel_pass",
        "def solo_pass",
        "def run_unit",
        "def verdicts",
        "def aa_control",
        "def welch",
        "def verdict(",
        "def verdict_oltp",
        "def class_verdict",
        "def anchor_drift",
        "def filler_gap_gate",
    )
    for f in os.listdir(KV):
        if f.endswith(".py"):
            assert not any(n in open(os.path.join(KV, f), encoding="utf-8").read() for n in names), f
    assert key_value_cli.driver is driver and key_value_cli.analyze is analyze and key_value_cli.core is core


def _fake_rows(cells, anchors=6):
    rows, t = [], 0.0
    for c in cells:
        for mode, n in (("solo", 5), ("anchor", anchors), ("parallel", 5)):
            for i in range(n):
                t += 1
                rows.append(
                    dict(
                        c,
                        mode=mode,
                        role="data",
                        valid=True,
                        outcome="answered",
                        metrics={"median_ms": 0.1 + 0.0001 * i, "ops_per_s": 1000.0 - i},
                        t0=t,
                        t1=t + 0.5,
                        wall_s=1.0,
                        engine_version="v",
                        exec_t0=t,
                        exec_t1=t + 0.5,
                    )
                )
    return rows


def test_schedule_and_verdicts_over_key_value_cells(lanes):
    cells = kc.cell_list(["sqlite", "duckdb"], "s", (1, 8))
    stats = [
        {
            "id": core.cell_id(c),
            "rss": 1.0 + i % 7,
            "io_rate": float(i % 5),
            "cores": float(i % 3),
            "heat": float(i % 4),
            "wall": 1.0 + i % 5,
        }
        for i, c in enumerate(cells)
    ]
    sched = core.build_schedule(stats)
    assert core.schedule_check(sched) == []
    rounds = {
        c: set(range(n)) for c, n in sched["needed"].items()
    }  # the runs each cell needs from the shared queue (#378)
    assert all(len(rounds[core.cell_id(c)]) == core.sq.NEEDED for c in cells)
    fake = _fake_rows(cells)
    v = analyze.verdicts(
        fake + [dict(r, aa_copy=True) for r in fake if core.cell_id(r) == sched["aa"]["cell"]], sched["classes"]
    )  # the A/A copy is the control cell run again
    assert (
        v["aa"] is not None
        and v["aa"]["verdict"] in ("PASS", "FAIL", "UNDECIDED", "NOT-DECIDABLE")
        and v["aa"]["copy"].endswith(core.AA_SUFFIX)
        and len(v["cells"]) == len(cells)
    )
    assert "/key_value/" in analyze.table(v)


def test_table_lanes_are_unchanged_without_setup():
    assert core.LANES == ["table_olap", "table_oltp"] and not core.is_oltp("x/key_value/s/A.1clients@strict")
    assert core.runs_per_side("x/table_oltp/s/insert@strict") == core.N_RUNS


def test_setup_names_the_lane_and_the_driver(lanes):
    assert (
        core.HARNESS == "key_value_lane/1"
        and core.LANES == [kc.LANE]
        and core.is_oltp("x/key_value/s/A.1clients@strict")
    )
    assert (
        driver.CLI.endswith("key_value_cli.py") and core.runs_per_side("x/key_value/s/A.1clients@strict") == core.N_RUNS
    )


# ---------------------------------------------------------------- the registration and the code agree


def test_prereg_states_the_constants():
    assert (
        data.PROFILES["small"] == {"recordcount": 1_000_000, "operationcount": 1_000_000}
        and data.WARM_SHARE == 0.10
        and data.SEED == core.SEED == 20261203
    )
    for needle in (
        "`W=3`",
        "cap 300 s",
        "`K_BOUND` 3.2",
        "bound floor 0.03",
        "NOT-DECIDABLE limit 0.10",
        "`AA_BAND` 0.03",
        "10000 bootstrap",
        "filler gap gate of 15 ms",
        "1,000,000 records",
        "10 fields of 100 bytes",
        "10 percent of the number of operations",
        "A, B, C, F, D, E",
        "dataintegrity",
        "`strict`",
        "`synchronous=NORMAL`",
        "appendfsync everysec",
        "`arcadedb.txWalFlush=0`",
        "HumemDB 0.2.0",
        "sync-check",
        "bulk-load path",
        "`ingest_path`",
        "decided on 2026-12-07",
    ):
        assert needle in PREREG, needle
    assert "PLACEHOLDER" not in PREREG and "UNVERIFIED" not in PREREG  # the freeze: every open value is decided (#343)
    assert (
        core.W_TIMED,
        core.CAP_S,
        core.K_BOUND,
        core.BOUND_MIN,
        core.BOUND_MAX,
        core.AA_BAND,
        core.BOOT,
        core.FILLER_GAP_MAX_S,
    ) == (
        3,
        300,
        3.2,
        0.03,
        0.10,
        0.03,
        10000,
        0.015,
    )
    assert kc.CLIENT_COUNTS == (1, 8, 32) and "1, 8 and 32" in PREREG
    assert (
        "client mode is processes" in PREREG
        and "not used for registered numbers" in PREREG
        and "n=20 per side" in PREREG
    )
    assert (
        "`duckdb_threads`" in PREREG
        and "never merged with the process-mode rows" in PREREG
        and "| DuckDB threads |" in PREREG
    )
    for w, c in kc.BY_ID.items():
        assert f"| {w} |" in PREREG


def test_prereg_has_no_results_and_neutral_wording():
    assert not re.search(
        r"\d+(\.\d+)? ?(ms|percent faster|x faster|ops/s)\b", PREREG.replace("15 ms", "").replace("10 percent of", "")
    )
    assert "—" not in PREREG and "ArcadeDB's gaps" not in PREREG
    for name in ("SQLite", "DuckDB", "Redis", "PostgreSQL", "MongoDB", "SurrealDB", "ArangoDB", "CrateDB", "ArcadeDB"):
        assert name in PREREG, name
    assert not ke.STUBS and {"postgresql", "mongodb", "surrealdb", "arangodb", "cratedb"} <= set(ke.ENGINES)


def test_run_script_parses():
    import subprocess

    assert subprocess.run(["bash", "-n", os.path.join(KV, "run_ab.sh")]).returncode == 0


# ---------------------------------------------------------------- the durability class (#354): bounded by default, strict as the check cell


def _design_bounded_tables():
    blk = DESIGN.split("<!-- BEGIN GENERATED: bounded tables -->")[1].split("<!-- END GENERATED: bounded tables -->")[0]
    tabs = [t for t in blk.strip().split("\n\n") if t.startswith("|")]

    def rows(t):
        return {r[0]: r for r in ([c.strip() for c in ln.strip().strip("|").split(" | ")] for ln in t.splitlines()[2:])}

    return rows(tabs[0]), rows(tabs[1])


def test_the_registered_classes_and_the_default():
    assert (
        kd.CLASSES == ("bounded", "strict")
        and kd.DEFAULT_CLASS == "bounded"
        and kd.CHECK_CLASS == "strict"
        and kd.CHECK_WORKLOAD == "A"
        and kd.CHECK_REPS == 3
    )
    for cls in (
        ke.KVSQLite,
        ke.KVDuckDB,
        ke.KVRedis,
        ke.KVHumemDB,
        ke.KVArcadeEmbedded,
        ke.KVArcadeJVM,
        ke.KVArcadeServer,
        ke.KVPostgres,
        ke.KVMongoDB,
        ke.KVSurrealDB,
        ke.KVArangoDB,
        ke.KVCrateDB,
    ):
        assert cls().durability == "bounded", cls
        with pytest.raises(ValueError, match="bounded, strict"):
            cls(durability="relaxed")


def test_every_engine_of_the_kit_is_registered_with_its_settings():
    assert {
        "surrealdb_embedded",
        "sqlite",
        "duckdb",
        "duckdb_threads",
        "redis",
        "humemdb",
        "arcadedb",
        "arcadedb_jvm",
        "arcadedb_server",
        "arcadedb_server_native",
        "postgresql",
        "mongodb",
        "surrealdb",
        "arangodb",
        "cratedb",
    } == set(ke.ENGINES)
    assert not {"arcadedb_embedded"} & (set(ke.ENGINES) | set(ke.STUBS))
    for name in ke.ENGINES:
        for klass in kd.CLASSES:
            assert kd.setting_text(name, klass) and kd.expectation(name, klass)
    assert (
        kd.expectation("sqlite", "bounded") == {"journal_mode": "WAL", "synchronous": "NORMAL"}
        and kd.expectation("sqlite", "strict")["synchronous"] == "FULL"
    )
    assert kd.expectation("humemdb", "bounded")["synchronous"] == "NORMAL" and kd.HUMEMDB_DURABILITY == {
        "bounded": "relaxed",
        "strict": "strict",
    }
    for name in ("arcadedb", "arcadedb_jvm", "arcadedb_server", "arcadedb_server_native"):
        assert kd.expectation(name, "bounded") == {"txWalFlush": 0} and kd.expectation(name, "strict") == {
            "txWalFlush": 1
        }
    assert (
        ke.KVArcadeEmbedded(durability="strict").jvm_args() == "-Darcadedb.txWalFlush=1"
        and ke.KVArcadeEmbedded().jvm_args() == "-Darcadedb.txWalFlush=0"
    )
    assert (
        "-Darcadedb.txWalFlush=0" in ke.KVArcadeServer().java_opts()
        and "-Darcadedb.txWalFlush=1" in ke.KVArcadeServer(durability="strict").java_opts()
    )


def test_the_design_text_of_each_engine_is_the_page_text():
    t1, t2 = _design_bounded_tables()

    def strip(x):
        return x.replace("`", "")

    for key, row in kd.DESIGN_ROWS.items():
        name, setting, window, fits, flag = row
        assert (
            strip(t1[name][1]) == setting
            and strip(t2[name][1]) == window
            and t2[name][2] == fits
            and t2[name][4] == flag
        ), name
    assert {kd.spec_of(n)["design"] for n in ke.ENGINES if kd.spec_of(n)["design"]} == set(kd.DESIGN_ROWS)
    assert (
        kd.window_of("arcadedb_server") == kd.window_of("arcadedb")
        and kd.window_of("redis")[1] == "yes"
        and kd.window_of("humemdb")[1] == "not verified"
    )


def test_the_cell_list_has_one_strict_check_cell_per_engine_that_has_a_strict_setting():
    cells = kc.cell_list(["sqlite", "duckdb", "duckdb_threads", "humemdb", "redis", "mongodb"], "s", (4, 8, 32))
    strict = [core.cell_id(c) for c in cells if kc.is_check(c)]
    assert strict == [
        f"{b}/key_value/s/A.4clients@strict" for b in ("sqlite", "humemdb", "redis", "mongodb")
    ]  # DuckDB, flagged `stricter`, has only the one cell
    assert "sqlite/key_value/s/A.4clients@bounded" in {core.cell_id(c) for c in cells}
    assert (
        kd.classes_of("duckdb") == ("bounded",)
        and kd.classes_of("duckdb_threads") == ("bounded",)
        and kd.classes_of("sqlite") == ("bounded", "strict")
    )


def test_a_sqlite_client_sets_its_class_and_reads_it_back(tmp_path):
    p = str(tmp_path / "c.sqlite")
    import sqlite3

    sqlite3.connect(p).execute("PRAGMA journal_mode=WAL")
    for klass, want in (("bounded", "NORMAL"), ("strict", "FULL")):
        s = ke.sqlite_session(p, False, klass)
        assert ke.SYNC_NAMES[s.cx.execute("PRAGMA synchronous").fetchone()[0]] == want
        s.close()
    with pytest.raises(ValueError, match="not registered"):
        ke.sqlite_session(p, False, "relaxed")


def test_a_row_says_its_class_setting_readback_and_window(study, tmp_path, lanes):
    rows = {
        d: _run(
            study,
            tmp_path,
            {"backend": "sqlite", "lane": kc.LANE, "scale": "s", "workload": "A.1clients", "durability_class": d},
        )
        for d in kd.CLASSES
    }
    b, s = rows["bounded"], rows["strict"]
    assert (b["durability_class"], b["durability_setting"], b["durability_readback"]["synchronous"]) == (
        "bounded",
        "WAL, synchronous=NORMAL",
        "NORMAL",
    )
    assert (s["durability_class"], s["durability_setting"], s["durability_readback"]["synchronous"]) == (
        "strict",
        "WAL, synchronous=FULL",
        "FULL",
    )
    assert (
        b["loss_window"].startswith("until the next WAL checkpoint")
        and b["window_within_1s"] == "no"
        and "class_flag" not in b
    )
    assert (
        s["loss_window"].startswith("none: an acknowledged commit is on stable storage")
        and s["settings_ok"]
        and b["settings_ok"]
    )
    c = _run(
        study,
        tmp_path,
        {"backend": "sqlite", "lane": kc.LANE, "scale": "s", "workload": "C.1clients", "durability_class": "-"},
    )
    assert c["durability_class"] == "-"  # a read-only cell has no class, and the engine's own fields do not give it one


def test_a_client_that_did_not_get_its_class_is_an_error_row(study, tmp_path, lanes, monkeypatch):
    class Ignoring(ke.KVSQLite):  # an engine whose clients ask for FULL whatever the class
        def client_spec(self):
            return ke.sqlite_session, dict(super().client_spec()[1], durability="strict")

    r = _run(
        study,
        tmp_path,
        {"backend": "sqlite", "lane": kc.LANE, "scale": "s", "workload": "A.1clients", "durability_class": "bounded"},
        eng=Ignoring(cpus="0", mem_gb=1),
    )
    assert (
        r["outcome"] == "answered" and r["settings"]["synchronous"] == "NORMAL"
    )  # the engine's own connection is at the class; the clients' are what commit:
    monkeypatch.setattr(
        ke, "SYNC_NAMES", {0: "OFF", 1: "unreadable", 2: "FULL", 3: "EXTRA"}
    )  # a connection that does not show the class it was asked for raises
    with pytest.raises(RuntimeError, match="read back"):
        ke.sqlite_session(str(tmp_path / "x.sqlite"), False, "bounded")


def test_the_check_cell_is_solo_n3_and_not_in_the_parallel_pass(tmp_path, lanes, monkeypatch):
    calls = []
    monkeypatch.setattr(driver, "solo_pass", lambda ctx, cells, reps=0, **kw: calls.append((list(cells), reps)))
    monkeypatch.setattr(driver, "static_rows", lambda *a, **k: None)
    a = argparse.Namespace(
        backends="sqlite",
        only="",
        work=str(tmp_path),
        clients="1,8",
        solo_cpus="0",
        workers=None,
        budget_gb=None,
        margin_mb=None,
        nice=None,
        run_name="t",
        allow_foreign=True,
        gate_wait_s=1,
        mem_gb=1,
        data_root=str(tmp_path),
        reps=20,
    )
    json.dump(
        {k: {"form": k, "outcome": "answered", "tried": []} for k in ke.KINDS},
        open(tmp_path / "forms_sqlite.json", "w"),
    )
    key_value_cli.cmd_solo(a)
    (main, n_main), (check, n_check) = calls
    assert (
        n_main == 20
        and n_check == 3
        and not any(kc.is_check(c) for c, _ in main)
        and [core.cell_id(c) for c, _ in check] == ["sqlite/key_value/ycsb_small/A.1clients@strict"]
    )
    seen = []
    monkeypatch.setattr(driver, "parallel_pass", lambda ctx, sched, cs: seen.extend(cs))
    json.dump({"needed": {}}, open(tmp_path / "schedule.json", "w"))
    key_value_cli.cmd_parallel(a)
    assert seen and not any(kc.is_check(c) for c in seen)


def test_the_sync_count_rule():
    assert (
        kd.judge_sync_count("bounded", 1, 300)[0]
        and not kd.judge_sync_count("bounded", 300, 300)[0]
        and not kd.judge_sync_count("bounded", 75, 300)[0]
    )
    assert (
        kd.judge_sync_count("strict", 305, 300)[0]
        and not kd.judge_sync_count("strict", 3, 300)[0]
        and kd.judge_sync_count("strict", 3, 300, group_commit=True)[0]
    )
    assert not kd.judge_sync_count("bounded", 0, 0)[0]
    with pytest.raises(ValueError):
        kd.judge_sync_count("relaxed", 1, 1)


def test_sync_check_takes_off_the_calls_of_opening(study, tmp_path, monkeypatch):
    a0, root, work0, params, _ = study
    work = str(tmp_path / "w")
    shutil.copytree(work0, work)
    monkeypatch.setattr(key_value_cli.shutil, "which", lambda x: "/usr/bin/strace")
    monkeypatch.setattr(
        key_value_cli, "strace_sync_calls", lambda argv, out: 4 if argv[argv.index("--commits") + 1] == "0" else 304
    )

    def mk(d, group=False):
        return argparse.Namespace(
            data_root=root,
            work=work,
            backend="sqlite",
            durability=d,
            cpus="0",
            mem_gb=1,
            commits=300,
            group_commit=group,
        )

    assert (
        key_value_cli.cmd_sync_check(mk("strict")) == 0
        and json.load(open(os.path.join(work, "sync_check_sqlite_strict.json")))["outcome"] == "pass"
    )
    assert (
        key_value_cli.cmd_sync_check(mk("bounded")) == 1
        and json.load(open(os.path.join(work, "sync_check_sqlite_bounded.json")))["outcome"] == "fail"
    )  # the setting did not take
    assert key_value_cli.cmd_sync_check(argparse.Namespace(**dict(vars(mk("strict")), backend="redis"))) == 0
    assert json.load(open(os.path.join(work, "sync_check_redis_strict.json")))["outcome"] == "not run"


@pytest.mark.skipif(not __import__("shutil").which("strace"), reason="strace is not installed here")
def test_sync_check_with_strace_on_sqlite(study, tmp_path):
    a0, root, work0, params, _ = study
    work = str(tmp_path / "w")
    shutil.copytree(work0, work)
    for klass in kd.CLASSES:
        a = argparse.Namespace(
            data_root=root,
            work=work,
            backend="sqlite",
            durability=klass,
            cpus="0",
            mem_gb=1,
            commits=200,
            group_commit=False,
        )
        assert key_value_cli.cmd_sync_check(a) == 0, klass
    assert (
        json.load(open(os.path.join(work, "sync_check_sqlite_bounded.json")))["sync_calls_per_commit"]
        < 0.25
        <= 1
        <= json.load(open(os.path.join(work, "sync_check_sqlite_strict.json")))["sync_calls_per_commit"]
    )


# a test double of `humemdb`: SQLite underneath, `durability` mapped to `synchronous` the way the library documents it (relaxed 1, strict 2)
class FakeHumemConnection:
    def __init__(self, path, durability=None, honour=True):
        import sqlite3

        self.cx = sqlite3.connect(path, isolation_level=None, check_same_thread=False)
        self.cx.execute("PRAGMA journal_mode=WAL")
        self.cx.execute(f"PRAGMA synchronous={'NORMAL' if durability == 'relaxed' and honour else 'FULL'}")

    def execute(self, sql, params=()):
        return self.cx.execute(sql, params)

    def executemany(self, sql, rows):
        self.cx.execute("BEGIN")
        self.cx.executemany(sql, rows)
        self.cx.execute("COMMIT")

    def close(self):
        self.cx.close()


def fake_humemdb(honour=True):
    import types
    import importlib.machinery

    m = types.ModuleType("humemdb")
    m.__spec__ = importlib.machinery.ModuleSpec("humemdb", None)
    m.__version__ = "0.2.0-double"
    m.connect = lambda path, durability=None: FakeHumemConnection(path, durability, honour)
    return m


def test_humemdb_arm_runs_at_both_classes_with_a_double(study, tmp_path, lanes, monkeypatch):
    a, root, work, params, _ = study
    monkeypatch.setitem(sys.modules, "humemdb", fake_humemdb())
    monkeypatch.setenv(kc.CLIENT_MODE_ENV, "threads")  # a spawned client process would not carry the double
    assert ke.KVHumemDB.unavailable_reason() is None and "WITHOUT ROWID" in ke.KVHumemDB.TABLE_DDL
    e = ke.KVHumemDB(cpus="0", mem_gb=1)
    info = e.load(root, str(tmp_path / "hstore"))
    assert info["digest"] == params["load_digest"]["digest"] and info["load_durability"] == {
        "requested": "bounded",
        "synchronous": "NORMAL",
    }
    for klass, want in (("bounded", "NORMAL"), ("strict", "FULL")):
        eng = ke.KVHumemDB(cpus="0", mem_gb=1, durability=klass)
        rows = []
        letter = "A"
        tr = params["traces"][letter]
        trace = data.read_trace(os.path.join(root, tr["file"]))
        trace.header["sha256"] = tr["sha256"]
        kc.execute(
            {"backend": "humemdb", "lane": kc.LANE, "scale": "s", "workload": "A.3clients", "durability_class": klass},
            eng,
            str(tmp_path / "hstore"),
            str(tmp_path / ("hr" + klass)),
            all_forms(),
            trace,
            data.Oracle(trace, params["seed"]),
            "0",
            lambda row, hard: rows.append(row),
        )
        r = rows[0]
        assert (
            r["outcome"] == "answered"
            and r["settings"]["synchronous"] == want
            and r["durability_class"] == klass
            and r["engine_version"] == "humemdb 0.2.0-double"
        ), r.get("error")
        assert r["durability_setting"].startswith(
            'humemdb.connect(path, durability="' + ("relaxed" if klass == "bounded" else "strict")
        ) and r["window_within_1s"] == ("not verified" if klass == "bounded" else "not applicable")
    monkeypatch.setitem(
        sys.modules, "humemdb", fake_humemdb(honour=False)
    )  # a library that does not honour `relaxed`: the client raises, no number at another class
    with pytest.raises(RuntimeError, match="read back synchronous=FULL"):
        ke.humemdb_session(str(tmp_path / "z.db"), "bounded")


# a test double of the embedded ArcadeDB package: it models what #354 found, `ALTER DATABASE` reads back at once and takes effect at the next open
class FakeArcadeDB:
    log = []
    store = {}

    def __init__(self, path, jvm_kwargs):
        self.path, self.kw = path, jvm_kwargs
        self.live = FakeArcadeDB.store.setdefault(
            path, 0
        )  # the value the database was loaded under (database scope): the JVM argument does not change it
        self.shown = self.live

    def command(self, lang, sql, *a):
        FakeArcadeDB.log.append(sql)
        if sql.startswith("ALTER DATABASE"):
            self.shown = int(sql.split()[-1])
            FakeArcadeDB.store[self.path] = self.shown  # persisted, effective at the next open

    def query(self, lang, sql, *a):
        shown = self.shown

        class R:
            def first(self_):
                return self_

            def to_dict(self_):
                return {"settings": [{"key": "arcadedb.txWalFlush", "value": shown}]}

        return R()

    def close(self):
        FakeArcadeDB.log.append("close")


def fake_arcade_module():
    import types

    m = types.ModuleType("arcadedb_double")

    def open_database(path, jvm_kwargs=None):
        FakeArcadeDB.log.append("open")
        return FakeArcadeDB(path, jvm_kwargs)

    m.open_database = open_database
    stub = types.ModuleType("_arcadedb_import")
    stub.load = lambda: m
    stub.dist_version = lambda: "26.11.1.double"
    return m, stub


@pytest.mark.parametrize(
    "klass, stored, applied, calls",
    [
        ("bounded", 0, "process start (JVM argument)", ["open"]),
        (
            "strict",
            0,
            "ALTER DATABASE, then close and reopen",
            ["open", "ALTER DATABASE `arcadedb.txWalFlush` 1", "close", "open"],
        ),
        ("strict", 1, "process start (JVM argument)", ["open"]),
        (
            "bounded",
            1,
            "ALTER DATABASE, then close and reopen",
            ["open", "ALTER DATABASE `arcadedb.txWalFlush` 0", "close", "open"],
        ),
    ],
)
def test_embedded_arcadedb_reopens_after_alter_and_never_trusts_the_alter_alone(
    tmp_path, monkeypatch, klass, stored, applied, calls
):
    _, stub = fake_arcade_module()
    monkeypatch.setitem(sys.modules, "_arcadedb_import", stub)
    FakeArcadeDB.log, FakeArcadeDB.store = [], {}
    (tmp_path / "store" / "db").mkdir(parents=True)
    FakeArcadeDB.store[str(tmp_path / "run" / "db")] = stored
    e = ke.KVArcadeEmbedded(cpus="0", mem_gb=2, durability=klass)
    e.open(str(tmp_path / "store"), str(tmp_path / "run"), True)
    assert FakeArcadeDB.log == calls and e.applied_by == applied
    ok, bad = e.settings_ok()
    assert ok, bad
    f = e.run_stats()
    assert (
        f["durability_readback"]["txWalFlush"] == ke.kd.ARCADE_TX_WAL_FLUSH[klass]
        and f["durability_applied_by"] == applied
        and f["window_within_1s"] == ("no" if klass == "bounded" else "not applicable")
    )
    assert e.version() == "arcadedb 26.11.1.double (native)"


def test_arcadedb_builds_and_the_deprecated_name(monkeypatch):
    assert (ke.KVArcadeEmbedded.DIST, ke.KVArcadeJVM.DIST, ke.KVArcadeEmbedded.name, ke.KVArcadeJVM.name) == (
        "arcadedb",
        "arcadedb-jvm",
        "arcadedb",
        "arcadedb_jvm",
    )
    import importlib.metadata as md

    monkeypatch.setattr(md, "version", lambda d: (_ for _ in ()).throw(md.PackageNotFoundError(d)))
    assert "uv add arcadedb-jvm" in ke.KVArcadeJVM.unavailable_reason()
    for f in os.listdir(KV):
        if f.endswith((".py", ".md", ".sh")):
            assert (
                "arcadedb-embedded" not in open(os.path.join(KV, f)).read()
                and "arcadedb_embedded" not in open(os.path.join(KV, f)).read()
            ), f


def test_arcadedb_server_session_retries_a_conflict_and_names_an_error(monkeypatch):
    import types

    answers = [
        (500, "ConcurrentModificationException: Please retry the operation"),
        (500, "ConcurrentModificationException: Please retry the operation"),
        (200, '{"result": [{"n": 3}]}'),
    ]

    class Resp:
        def __init__(self, code, text):
            self.status_code, self.text = code, text

        def json(self):
            return json.loads(self.text)

    class Http:
        auth = None

        def post(self, url, json=None):
            self.sent = json
            return Resp(*answers.pop(0))

        def close(self):
            pass

    import importlib.machinery

    monkeypatch.setitem(
        sys.modules,
        "requests",
        types.SimpleNamespace(Session=Http, __spec__=importlib.machinery.ModuleSpec("requests", None)),
    )
    s = ke.ArcadeServerSession("http://x", "db", ("u", "p"))
    assert s.count() == 3 and not answers and s.http.sent["params"] == {}
    answers.append((500, "SyntaxError near x"))
    with pytest.raises(RuntimeError, match="HTTP 500: SyntaxError"):
        s.run("SELECT 1")
    assert ke.sql_positional("UPDATE t SET a = :a WHERE k = :k", {"a": 1, "k": 2}) == (
        "UPDATE t SET a = ? WHERE k = ?",
        [1, 2],
    )
    monkeypatch.setattr(ke.shutil, "which", lambda x: None)
    assert ke.KVArcadeServer.unavailable_reason() == "docker is not available"


def test_redis_sets_the_appendfsync_of_its_class(tmp_path, monkeypatch):
    sets = []

    class Client:
        def config_set(self, k, v):
            sets.append((k, v))

        def config_get(self, k):
            return {k: dict(sets)[k]}

    (tmp_path / "s").mkdir()
    (tmp_path / "s" / "redis_spec.json").write_text('{"recordcount": 1}')
    monkeypatch.setenv("KV_REDIS_URL", "redis://127.0.0.1:1/0")  # a server of its own: no container starts
    monkeypatch.setattr(ke.KVRedis, "_connect", lambda self: Client())
    monkeypatch.setattr(ke.KVRedis, "_fill", lambda self, r, n: None)
    for klass, fsync in (("bounded", "everysec"), ("strict", "always")):
        sets.clear()
        e = ke.KVRedis(durability=klass)
        e.open(str(tmp_path / "s"), str(tmp_path / "r"), True)
        assert sets == [("appendonly", "yes"), ("appendfsync", fsync)] and e.settings_ok()[0]


def test_duckdb_has_the_bounded_cells_only_and_the_flag():
    for cls in (ke.KVDuckDB, ke.KVDuckDBThreads):
        assert cls().class_flag() == "stricter" and kd.classes_of(cls.name) == ("bounded",)
        f = kd.row_fields(cls.name, "bounded", {"fsync": "at commit"})
        assert (
            f["class_flag"] == "stricter"
            and f["window_within_1s"] == "not applicable"
            and f["loss_window"] == "none: syncs at every commit"
        )


def test_prereg_no_longer_says_the_kit_runs_strict():
    assert (
        "until the kit follows" not in PREREG
        and "is not built in this harness yet" not in PREREG
        and "PLACEHOLDER: the fsync count" not in PREREG
    )
    assert "`durability_applied_by`" in PREREG and "is the lifecycle lane" in PREREG


# ---------------------------------------------------------------- PostgreSQL (#334)


def test_postgresql_class_settings_follow_the_class(monkeypatch):
    b, s = ke.KVPostgres(durability="bounded"), ke.KVPostgres(durability="strict")
    assert b.klass == "served" and b.class_flag() is None and kd.classes_of("postgresql") == ("bounded", "strict")
    assert (
        b.expected_settings()["synchronous_commit"] == "off"
        and b.expected_settings()["fsync"] == "on"
        and b.expected_settings()["wal_writer_delay"] == "200ms"
    )
    assert s.expected_settings()["synchronous_commit"] == "on" and "wal_writer_delay" not in s.expected_settings()
    assert kd.window_of("postgresql") == ("600 ms (3 x wal_writer_delay of 200 ms, read back)", "yes")
    assert ke.KVPostgres.IMAGE.startswith(
        "postgres@sha256:"
    )  # the smoke job pulls it: the adapter reports the engine unavailable while the image is absent
    assert 'COLLATE "C"' in ke.KVPostgres.TABLE_DDL and "COPY" in ke.KVPostgres.INGEST_PATH
    with pytest.raises(ValueError, match="bounded, strict"):
        ke.KVPostgres(durability="relaxed")


def test_postgresql_client_checks_its_class_and_uses_percent_placeholders():
    class Cx:
        def __init__(self, got):
            self.got = got

        def execute(self, sql, params=()):
            assert sql == "SHOW synchronous_commit"
            return types.SimpleNamespace(fetchone=lambda: (self.got,))

    psycopg = types.ModuleType("psycopg")
    psycopg.connect = lambda **kw: Cx("off")
    sys.modules["psycopg"] = psycopg
    try:
        assert isinstance(ke.pg_session("h", 1, "d", "bounded"), ke.PGSession)
        with pytest.raises(RuntimeError, match="read back off"):
            ke.pg_session("h", 1, "d", "strict")
    finally:
        del sys.modules["psycopg"]
    sess = ke.PGSession(None)
    assert (
        "%s" in sess.sql_read
        and "?" not in sess.sql_read + sess.sql_scan + sess.sql_ins
        and sess.sql_ins.count("%s") == 11
    )
    assert ke.SQLSession(None).sql_read.endswith("= ?")


# ---------------------------------------------------------------- MongoDB (#334)


def test_mongodb_class_settings_follow_the_class():
    b, s = ke.KVMongoDB(durability="bounded"), ke.KVMongoDB(durability="strict")
    assert b.klass == "served" and b.class_flag() is None and kd.classes_of("mongodb") == ("bounded", "strict")
    assert (
        b.expected_settings()["write_concern_w"],
        b.expected_settings()["write_concern_j"],
        b.expected_settings()["journalCommitInterval"],
    ) == (
        1,
        False,
        100,
    )
    assert (s.expected_settings()["write_concern_w"], s.expected_settings()["write_concern_j"]) == (1, True)
    assert (
        kd.window_of("mongodb")[1] == "yes" and b.IMAGE.startswith("mongo@sha256:") and "mongoimport" in b.INGEST_PATH
    )
    assert b.cache_gb() == 2.5 and ke.KVMongoDB(mem_gb=1).cache_gb() == 0.25
    with pytest.raises(ValueError, match="bounded, strict"):
        ke.KVMongoDB(durability="relaxed")


def test_mongodb_image_is_the_pin_of_the_document_lanes():
    doc = open(os.path.join(HERE, "document_lanes", "document_engine_mongodb.py")).read()
    assert f'"{ke.MONGO_IMAGE}"' in doc, "the key-value lane and the document lanes must run the same pinned mongod"


def test_mongodb_client_checks_its_write_concern():
    pytest.importorskip("pymongo")
    sess = ke.mongo_session(1, "strict")
    assert sess.coll.write_concern.document == {"w": 1, "j": True}
    assert ke.mongo_session(1, "bounded").coll.write_concern.document == {"w": 1, "j": False}
    sess.close()


# ---------------------------------------------------------------- SurrealDB (#334)


def test_surrealdb_class_settings_follow_the_class():
    b, s = ke.KVSurrealDB(durability="bounded"), ke.KVSurrealDB(durability="strict")
    assert b.klass == "served" and b.class_flag() is None and kd.classes_of("surrealdb") == ("bounded", "strict")
    assert b.expected_settings() == {"sync_mode": "background syncing on interval", "wal_flush_interval_ms": 1000}
    assert s.expected_settings() == {"sync_mode": "every transaction commit"}
    assert (
        ke.SURREAL_SYNC == {"bounded": "1s", "strict": "every"}
        and b.IMAGE.startswith("surrealdb/surrealdb@sha256:")
        and b.FORMS == {"scan": ["scan", "scan_where"]}
    )
    assert kd.window_of("surrealdb")[1] == "yes"
    with pytest.raises(ValueError, match="bounded, strict"):
        ke.KVSurrealDB(durability="relaxed")


def test_surrealdb_image_is_the_pin_of_the_document_lanes():
    doc = open(os.path.join(HERE, "document_lanes", "document_engine_surrealdb.py")).read()
    assert f'"{ke.SURREAL_IMAGE}"' in doc, "the key-value lane and the document lanes must run the same pinned server"


def test_surrealdb_settings_are_read_from_the_startup_log(monkeypatch):
    e = ke.KVSurrealDB(durability="bounded")
    monkeypatch.setattr(
        e,
        "_log",
        lambda: (
            "INFO Sync mode: background syncing on interval\nBackground write-ahead-log flushing: enabled (interval=1000ms)\n"
        ),
    )
    assert e.settings() == {
        "sync_mode": "background syncing on interval",
        "wal_flush_interval_ms": 1000,
    } and e.settings_ok() == (True, {})
    monkeypatch.setattr(e, "_log", lambda: "INFO Sync mode: every transaction commit\n")
    assert e.settings_ok()[0] is False


def test_surrealdb_range_read_checks_the_key_alphabet():
    sess = ke.SurrealSession(None)
    with pytest.raises(ValueError, match="outside the lane's alphabet"):
        sess._range("user1'; DROP", 3)


# ---------------------------------------------------------------- ArangoDB (#334)


def test_arangodb_class_settings_follow_the_class():
    b, s = ke.KVArangoDB(durability="bounded"), ke.KVArangoDB(durability="strict")
    assert b.klass == "served" and b.class_flag() is None and kd.classes_of("arangodb") == ("bounded", "strict")
    assert b.expected_settings() == {"waitForSync": False, "rocksdb.sync-interval": 100} and s.expected_settings() == {
        "waitForSync": True,
        "rocksdb.sync-interval": 100,
    }
    assert (
        ke.ARANGO_SYNC == {"bounded": False, "strict": True}
        and b.IMAGE.startswith("arangodb@sha256:")
        and b.FORMS == {"scan": ["scan", "scan_index"]}
    )
    assert kd.window_of("arangodb")[1] == "yes"
    with pytest.raises(ValueError, match="bounded, strict"):
        ke.KVArangoDB(durability="relaxed")


def test_arangodb_image_is_the_pin_of_the_document_lanes():
    doc = open(os.path.join(HERE, "document_lanes", "document_engine_arangodb.py")).read()
    assert f'"{ke.ARANGO_IMAGE}"' in doc, "the key-value lane and the document lanes must run the same pinned server"


def test_arangodb_cpu_count():
    assert ke.arango_cpu_count("0-5") == 6 and ke.arango_cpu_count("0,2-3") == 3


# ---------------------------------------------------------------- CrateDB (#334)


def test_cratedb_class_settings_follow_the_class():
    b, s = ke.KVCrateDB(durability="bounded"), ke.KVCrateDB(durability="strict")
    assert b.klass == "served" and b.class_flag() is None and kd.classes_of("cratedb") == ("bounded", "strict")
    assert b.expected_settings() == {
        "translog.durability": "ASYNC",
        "translog.sync_interval_ms": 1000,
    } and s.expected_settings() == {"translog.durability": "REQUEST"}
    assert (
        ke.CRATE_TRANSLOG == {"bounded": "ASYNC", "strict": "REQUEST"}
        and b.IMAGE.startswith("crate@sha256:")
        and kd.window_of("cratedb")[1] == "yes"
    )
    with pytest.raises(ValueError, match="bounded, strict"):
        ke.KVCrateDB(durability="relaxed")


def test_cratedb_image_is_the_pin_of_the_table_and_document_lanes():
    for rel in (("table_lanes", "table_engine_cratedb.py"), ("document_lanes", "document_engine_cratedb.py")):
        assert f'"{ke.CRATE_IMAGE}"' in open(os.path.join(HERE, *rel)).read(), rel


class _FakeCursor:
    def __init__(self, rows):
        self.rows, self.sql = rows, []

    def execute(self, sql, params=()):
        self.sql.append(sql)

    def fetchall(self):
        return self.rows


def test_cratedb_settings_are_read_from_information_schema():
    assert ke.crate_settings(_FakeCursor([("ASYNC", "1000")])) == {
        "translog.durability": "ASYNC",
        "translog.sync_interval_ms": 1000,
    }
    assert ke.crate_settings(_FakeCursor([(None, None)])) == {
        "translog.durability": "REQUEST",
        "translog.sync_interval_ms": None,
    }


def test_cratedb_insert_refreshes_before_the_range_read_can_miss_it():
    cur = _FakeCursor([])
    cur.rowcount = 1
    sess = ke.CrateSession(None, cur)
    sess.insert("user1", {f: "x" for f in data.FIELDS})
    assert cur.sql[0].startswith("INSERT INTO usertable") and cur.sql[1] == "REFRESH TABLE usertable"
