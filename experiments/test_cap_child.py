"""The cap seen from the driver (#725) and the stop of a transactional cell at the cap (#728).

An embedded engine that holds the GIL for a whole call keeps the in-child cap (a `threading.Timer`) from running. The stand-in here is a C call through
`ctypes.PyDLL`, which keeps the GIL for its whole duration. No engine, no docker and no server: a fake child process runs the lanes' shared guards
(`Watchdog` of the query, load and qualify paths, `capped_op` of the transactional loops, the key-value `replay`) around that call, and the driver ends it.
"""

import gc
import multiprocessing.synchronize
import os
import signal
import sys
import textwrap
import threading
import time

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
KV = os.path.join(HERE, "key_value_lane")
TL = os.path.join(HERE, "table_lanes")
for p_ in (KV, TL, HERE):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import key_value_cells as kc  # noqa: E402
import key_value_data as data  # noqa: E402
import table_cells as tcells  # noqa: E402
import table_core as core  # noqa: E402
import table_driver as driver  # noqa: E402
from test_several_clients import die_holding  # noqa: E402

CHILD = textwrap.dedent(
    """
    import ctypes, os, sys
    sys.path[:0] = [{tl!r}, {kv!r}, {here!r}]
    import table_cells as tc
    import key_value_cells as kc
    import key_value_data as data

    gil = ctypes.PyDLL(None)  # a call through PyDLL keeps the GIL: the stand-in for an embedded engine that never lets go of it


    class Eng:
        klass = "in-process"

        def open(self, *a):
            import pagecache

            pagecache.DROPS.not_applicable("a toy engine has no files")

        def version(self):
            return "fake 1"

        def settings(self):
            return {{}}

        def settings_ok(self):
            return True, {{}}

        def declares_durability(self):
            return False

        def run_stats(self):
            return {{}}

        def close(self):
            pass

        def is_syntax_error(self, e):
            return False


    def body(row, on_cap):
        row["exec_t0"] = 1.0
        mode = os.environ["CAPTEST_MODE"]
        if mode == "watchdog":
            with tc.Watchdog(1, lambda: None):  # the in-child timer cannot run while the GIL is held
                gil.sleep(60)
        elif mode == "ingest":
            with tc.Watchdog(1, lambda: None, extra={{"lower_bound_s": 1}}):
                gil.sleep(60)
        elif mode == "capped_op":
            with tc.capped_op(1):
                gil.sleep(60)
        elif mode == "kv":
            ops = [(0, data.READ, "k", 0, 0, -1)]
            kc.replay(ops, {{"read": lambda key: gil.sleep(60)}}, bytearray(1), 0, None, None)
        elif mode == "fast":
            with tc.Watchdog(1, lambda: None):
                pass
            with tc.capped_op(1):
                pass
        row["outcome"] = "answered"


    def emit(row, hard):
        sys.stdout.write("ROW " + json.dumps(row, default=str) + "\\n")
        sys.stdout.flush()
        if hard:
            os._exit(0)


    import json
    cell = {{"backend": "fake", "lane": "l", "scale": "s", "workload": "w", "durability_class": "-"}}
    tc.run_envelope(cell, Eng(), "store", os.environ["CAPTEST_DIR"], "0", emit, False, body)
    """
)


@pytest.fixture
def ctx(tmp_path, monkeypatch):
    script = tmp_path / "child.py"
    script.write_text(CHILD.format(tl=TL, kv=KV, here=HERE))
    monkeypatch.setattr(driver, "CLI", str(script))
    monkeypatch.setattr(driver, "cleanup_run", lambda run_id: None)
    monkeypatch.setattr(core, "CAP_GRACE_S", 1.0)
    monkeypatch.setenv("TABLELANES_SMOKE_CAP_S", "1")
    monkeypatch.setenv("CAPTEST_DIR", str(tmp_path / "run"))
    return {"work": str(tmp_path), "data_root": str(tmp_path), "mem_gb": 1, "allow_foreign": True, "run_name": "t"}


def run_child(ctx, monkeypatch, mode, wait_s=30):
    monkeypatch.setenv("CAPTEST_MODE", mode)
    cell = {"backend": "fake", "lane": "l", "scale": "s", "workload": "w", "durability_class": "-"}
    t0 = time.time()
    r = driver.Run(cell, "0", "0", ctx, "data", "solo")
    while not r.poll():
        assert time.time() - t0 < wait_s, "the driver did not end a child that is past the cap"
        time.sleep(0.05)
    return r.finish(ctx), time.time() - t0


@pytest.mark.parametrize("mode", ["watchdog", "ingest", "capped_op", "kv"])
def test_a_child_that_holds_the_gil_past_the_cap_is_ended_by_the_driver_and_the_row_is_over_cap(ctx, monkeypatch, mode):
    row, took = run_child(ctx, monkeypatch, mode)
    assert row["outcome"] == "over cap" and row["valid"] is True and row["metrics"] == {}
    assert row["cap_s"] == 1 and row["cap_enforced_by"] == "driver" and "stopped by the driver" in row["error"]
    assert (
        row["engine_version"] == "fake 1" and row["backend"] == "fake"
    )  # the row as the child had it before the timed part
    if mode == "ingest":
        assert row["lower_bound_s"] == 1
    assert took < 15  # cap 1 s + grace 1 s + the child's start, not the 60 s of the call
    assert not [f for f in os.listdir(os.path.join(ctx["work"], "logs")) if f.endswith((".cap", ".partial", ".extra"))]


def test_a_run_that_finishes_inside_the_cap_is_not_touched(ctx, monkeypatch):
    row, _ = run_child(ctx, monkeypatch, "fast")
    assert row["outcome"] == "answered" and "cap_enforced_by" not in row


def test_a_stale_slot_does_not_end_a_new_run(tmp_path):
    sl = core.CapSlot(str(tmp_path / "s.cap"), create=True)
    assert sl.overdue(0.0) is None
    sl.arm(0, 0.0)
    time.sleep(0.01)
    assert sl.overdue(0.0) == 0.0 and sl.overdue(60.0) is None
    sl.disarm(0)
    assert sl.overdue(0.0) is None
    sl.arm(3, 0.0)  # a key-value client's entry
    time.sleep(0.01)
    assert sl.overdue(0.0) == 0.0
    sl.close()


def test_the_guard_adds_nothing_measurable_to_a_short_execution(tmp_path):
    sl = core.CapSlot(str(tmp_path / "s.cap"), create=True)
    n = 20000
    t0 = time.perf_counter()
    for _ in range(n):
        sl.arm(0, 300)
        sl.disarm(0)
    per_us = (time.perf_counter() - t0) / n * 1e6
    assert per_us < 20  # a memory store each way: no file write, no fork between t0 and the end of an execution
    sl.close()


# ---------------------------------------------------------------- #728: peers stop at the cap


class Sess:
    """A key-value session whose behaviour is chosen by the key: `slow` sleeps, `over` is over cap at once, `late_over` after 1 s, `boom` fails."""

    def read(self, key):
        if key == "slow":
            time.sleep(0.02)
        elif key.startswith("over at "):
            open(key.removeprefix("over at "), "w").close()
            raise tcells.OpOverCap("one operation took 310 s, past the cap of 300 s")
        elif key == "over":
            raise tcells.OpOverCap("one operation took 310 s, past the cap of 300 s")
        elif key == "late_over":
            time.sleep(1)
            raise tcells.OpOverCap("one operation took 310 s, past the cap of 300 s")
        elif key == "boom":
            raise RuntimeError("boom")
        elif key == "die":
            os.kill(os.getpid(), signal.SIGKILL)

    def close(self):
        pass


def make_sess():
    return Sess()


class FakeEng:
    session = staticmethod(make_sess)

    def client_spec(self):
        return make_sess, {}


class OneFailsToOpen:
    """The first client process to open gets no session, the others a good one."""

    def __init__(self, marker):
        self.marker = marker

    def client_spec(self):
        return fail_once, {"marker": self.marker}


def fail_once(marker):
    try:
        os.close(os.open(marker, os.O_CREAT | os.O_EXCL))
    except FileExistsError:
        return Sess()
    raise RuntimeError("no session")


def plan(keys):
    return {"warm": [], "timed": [(i, data.READ, k, 0, 0, -1) for i, k in enumerate(keys)]}


@pytest.mark.parametrize("mode", ["threads", "processes"])
def test_peers_stop_at_their_next_operation_when_one_client_is_over_cap(mode, tmp_path):
    went_over = tmp_path / "over"
    plans = [plan([f"over at {went_over}"]), plan(["slow"] * 1500)]  # the peer would replay 30 s
    with pytest.raises(tcells.OpOverCap):
        kc.run_clients(FakeEng(), plans, 1500, {"read": "read"}, 0, False, mode)
    # from the moment the client went over, not from before the processes started: starting them is not what is tested
    assert time.time() - went_over.stat().st_mtime < 15


def clients_end(eng, plans, mode, n=1):
    """The exception of `run_clients`, or a failed test (not a stopped suite) when the clients are still waiting after 60 s."""
    caught = []

    def run():
        try:
            kc.run_clients(eng, plans, n, {"read": "read"}, 0, False, mode)
        except Exception as e:
            caught.append(e)

    runner = threading.Thread(target=run, daemon=True)
    runner.start()
    runner.join(60)
    assert not runner.is_alive(), "the clients still wait for the one that is gone"
    return caught[0]


def test_a_client_that_cannot_open_its_session_does_not_leave_the_others_waiting(tmp_path):
    e = clients_end(OneFailsToOpen(str(tmp_path / "failed")), [plan(["slow"]), plan(["slow"])], "processes")
    assert isinstance(e, kc.ClientError) and "no session" in str(e)


def test_after_a_failure_in_the_warm_up_no_client_starts_the_timed_part():
    seen = []

    class Seen(Sess):
        def read(self, key):
            seen.append(key)
            super().read(key)

    class Eng:
        session = Seen

    plans = [{"warm": plan([key])["timed"], "timed": plan(["timed"])["timed"]} for key in ("boom", "slow")]
    e = clients_end(Eng(), plans, "threads")
    assert str(e) == "RuntimeError: boom" and "timed" not in seen


def test_a_client_killed_in_the_warm_up_does_not_leave_the_others_waiting():
    # #978: the kernel kills a client before the timed part (memory limit); the others wait for it and must be released.
    plans = [{"warm": plan([key])["timed"], "timed": plan(["slow"])["timed"]} for key in ("die", "slow")]
    e = clients_end(FakeEng(), plans, "processes")
    assert isinstance(e, kc.ClientError) and "without a result (exit code -9)" in str(e)


class DiesHolding(Sess):
    def read(self, key):
        if key.startswith("die holding "):
            die_holding(*key.removeprefix("die holding ").split(" ", 1))
        if key.startswith("wait for "):
            while not os.path.exists(key.removeprefix("wait for ")):
                time.sleep(0.01)
        super().read(key)


class NoSharedLock(Sess):
    def read(self, key):
        locks = (multiprocessing.synchronize.Lock, multiprocessing.synchronize.RLock)
        assert not [o for o in gc.get_objects() if isinstance(o, locks)], (
            "this client was given a lock that others share"
        )


def test_a_client_process_is_given_no_lock_that_others_share():
    # #999: the deadline's lock is held too briefly to kill a client inside it on purpose, so its absence is what is checked.
    class Eng:
        def client_spec(self):
            return NoSharedLock, {}

    kc.run_clients(Eng(), [plan(["a"]), plan(["b"])], 2, {"read": "read"}, 0, False, "processes")


@pytest.mark.parametrize("kind", ["queue", "event"])
def test_a_client_killed_while_it_holds_a_shared_lock_does_not_leave_the_others_waiting(kind, tmp_path):
    marker = str(tmp_path / "taken")

    class Eng:
        def client_spec(self):
            return DiesHolding, {}

    # the second client goes on only after the locks are taken, and then has another operation and another message to send
    warm = ([f"die holding {kind} {marker}"], [f"wait for {marker}", "slow"])
    plans = [{"warm": plan(keys)["timed"], "timed": plan(["slow"])["timed"]} for keys in warm]
    e = clients_end(Eng(), plans, "processes", n=2)
    assert isinstance(e, kc.ClientError) and "without a result (exit code -9)" in str(e)


@pytest.mark.parametrize("mode", ["threads", "processes"])
def test_a_client_over_the_cap_makes_the_cell_over_cap_even_after_an_ordinary_failure_of_another(mode):
    plans = [plan(["boom"]), plan(["slow"] * 5 + ["late_over"])]
    with pytest.raises(tcells.OpOverCap):
        kc.run_clients(FakeEng(), plans, 6, {"read": "read"}, 0, False, mode)


@pytest.mark.parametrize("mode", ["threads", "processes"])
def test_an_ordinary_failure_alone_stays_a_client_error(mode):
    with pytest.raises(kc.ClientError):
        kc.run_clients(FakeEng(), [plan(["boom"]), plan(["slow"] * 3)], 3, {"read": "read"}, 0, False, mode)


def test_replay_stops_before_the_next_operation_when_the_flag_is_set():
    stop, seen = threading.Event(), []

    def read(key):
        seen.append(key)
        stop.set()

    with pytest.raises(kc.PeerStopped):
        kc.replay(
            [(i, data.READ, f"k{i}", 0, 0, -1) for i in range(5)], {"read": read}, bytearray(5), 0, None, None, stop
        )
    assert seen == ["k0"]


def test_replay_stops_when_the_wait_for_an_insert_ends_because_the_flag_was_set():
    # The flag is clear at the top of the operation; while the client waits for the insert it depends on, the client that went over the cap sets the flag
    # and releases every wait. The released client must stop, not start its engine call (#732).
    acked = bytearray(2)

    class Flag:
        calls = 0

        def is_set(self):
            Flag.calls += 1
            if Flag.calls == 1:  # the check at the top of the operation
                acked[0] = (
                    1  # the peer over the cap sets the flag and acknowledges every insert, all before this client looks again
                )
                return False
            return True

    def read(key):
        raise AssertionError("the client started an operation after the flag was set")

    with pytest.raises(kc.PeerStopped):
        kc.replay([(1, data.READ, "k1", 0, 0, 0)], {"read": read}, acked, 0, None, None, Flag())


def test_a_run_with_more_clients_than_cap_entries_is_refused_before_any_client_starts():
    plans = [{"warm": [], "timed": []}] * (core.CAP_CLIENTS + 1)
    with pytest.raises(ValueError, match="--clients"):
        kc.run_clients(None, plans, 0, {}, 0, False, "threads")


def _capped_run(root):
    """A Run reduced to what `end_if_over_cap` touches: a slot that is overdue and the driver's child process."""

    class Slot:
        def overdue_entry(self, grace):
            return 0, 1.0

    r = object.__new__(driver.Run)
    r.slot, r.p, r.capped, r.t1 = Slot(), root, None, None
    return r


def _running(pid):
    try:
        with open(f"/proc/{pid}/stat") as f:
            return f.read().rsplit(")", 1)[1].split()[0] != "Z"
    except OSError:
        return False


def _alive(p):
    return p.poll() is None


def test_the_cap_path_kills_the_descendants_of_the_run_and_not_a_process_outside_it(monkeypatch):
    # The descendants come from a /proc listing and a pid can be reused before the signal is sent (#736). `stranger` stands for the process that now holds a
    # listed pid: it is not below the run, so it must stay alive; the real grandchild of the run must die.
    import subprocess

    # two levels below the run: killing the middle shell first reparents the sleeper, which must still be found and killed
    root = subprocess.Popen(
        ["sh", "-c", 'sh -c "sleep 60 & echo \\$! ; wait" & wait'], stdout=subprocess.PIPE, text=True
    )
    grandchild = int(root.stdout.readline())
    stranger = subprocess.Popen(["sleep", "60"])
    try:
        real = driver._descendants
        monkeypatch.setattr(driver, "_descendants", lambda pid: real(pid) + [stranger.pid])
        _capped_run(root).end_if_over_cap()
        deadline = time.time() + 5
        while _running(grandchild):  # a zombie waiting for its adopter to reap it is ended
            assert time.time() < deadline, "the run's own descendant was not killed"
            time.sleep(0.05)
        assert _alive(stranger), "a process outside the run was signalled"
    finally:
        for p in (root, stranger):
            if p.poll() is None:
                p.kill()
            p.wait()
        root.stdout.close()
