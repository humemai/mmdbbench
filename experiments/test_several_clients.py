"""The 8-client cells of the table, document, and text lanes (mmdbbench#898): which cells there are, and the shared runner (`client_runner`)."""

import array
import gc
import multiprocessing
import multiprocessing.queues
import multiprocessing.synchronize
import json
import os
import signal
import struct
import sys
import threading
import time
import types

HERE = os.path.dirname(os.path.abspath(__file__))
for d in ("", "table_lanes", "document_lanes", "text_search_lane"):
    sys.path.insert(0, os.path.join(HERE, d))

import pytest  # noqa: E402

import client_runner as cr  # noqa: E402


class Echo:
    """A session that answers with its argument; the first `refuse` runs of an operation are refused as a write conflict."""

    def __init__(self, refuse=0):
        self.refuse, self.seen = refuse, {}

    def op(self, x):
        self.seen[x] = self.seen.get(x, 0) + 1
        if self.seen[x] <= self.refuse:
            raise RuntimeError("conflict")
        return x * 10

    def is_conflict(self, exc):
        return "conflict" in str(exc)

    def close(self):
        pass


class Broken(Echo):
    def op(self, x):
        raise ValueError("broken")


def make(cls=Echo, **kw):
    return cls(**kw)


@pytest.mark.parametrize("mode", cr.MODES)
def test_every_operation_runs_and_its_answer_comes_back(mode):
    r = cr.run((make, {}), list(range(16)), list(range(40)), mode, run_s=0.0, clients=8)
    assert r["ops"] == 40 and r["per_client"] == [5] * 8
    assert sorted(r["answers"]) == [(i, i * 10) for i in range(40)]
    assert r["retries"] == 0 and r["ops_per_s"] > 0 and r["p99_ms"] is None


@pytest.mark.parametrize("stage", ["open", "ready", "done"])
def test_parent_interrupt_releases_thread_clients(monkeypatch, stage):
    seen = []
    original = cr._Window.note

    def interrupt(self, kind, value):
        if kind == stage:
            raise SystemExit("stop")
        original(self, kind, value)

    class Tracked(Echo):
        def close(self):
            seen.append(threading.current_thread())

    monkeypatch.setattr(cr._Window, "note", interrupt)
    with pytest.raises(SystemExit, match="stop"):
        cr.run((make, {"cls": Tracked}), [1, 2], [3, 4], "threads", clients=2, run_s=0.0)
    assert len(seen) == 2 and not any(worker.is_alive() for worker in seen)


def test_ordinary_failure_preserves_a_later_warm_up_wrong_answer(monkeypatch):
    entered, failed = threading.Event(), threading.Event()
    original = cr._Window.fail

    def signal(self):
        original(self)
        failed.set()

    class Mixed(Echo):
        def op(self, x):
            if x == 0:
                assert entered.wait(5)
                raise ValueError("first client failed")
            if x == 1:
                entered.set()
                assert failed.wait(5)
                return x
            raise cr.WrongAnswer("second client found a wrong answer")

    monkeypatch.setattr(cr._Window, "fail", signal)
    with pytest.raises(cr.WrongAnswer, match="second client"):
        cr.run((make, {"cls": Mixed}), [0, 1, 2, 3], [4, 5], "threads", clients=2, run_s=0.0)


def test_the_clients_go_round_their_part_until_the_time_is_up():
    r = cr.run((make, {}), [], list(range(16)), "threads", run_s=0.2, clients=8)
    assert r["ops"] > 16 and sorted(i for i, _ in r["answers"]) == list(range(16))
    # the window is set just before the clients are let go, so the first of them starts a moment inside it
    assert r["wall_s"] >= 0.19


def test_each_round_takes_the_next_version_of_a_write():
    r = cr.run((make, {}), [], [(i, i + 100) for i in range(8)], "threads", run_s=0.0, variants=True, clients=8)
    assert r["runs"] == [1] * 8 and sorted(a for _, a in r["answers"]) == [i * 10 for i in range(8)]
    r = cr.run((make, {}), [], [(i, i + 100) for i in range(8)], "threads", run_s=1.0, variants=True, clients=8)
    assert max(r["runs"]) > 1 and {a for i, a in r["answers"] if i == 3} == {30, 1030}


class Varies(Echo):
    def op(self, x):
        self.seen[x] = self.seen.get(x, 0) + 1
        return (x, self.seen[x] % 3)


class Unbounded(Echo):
    def op(self, x):
        self.seen[x] = self.seen.get(x, 0) + 1
        return (x, self.seen[x])


def test_a_read_with_more_answers_than_are_kept_gives_no_figure():
    with pytest.raises(cr.ClientError, match="could not be checked"):
        cr.run((make, {"cls": Unbounded}), list(range(2)), [0, 1], "threads", clients=1, run_s=0.2, reads=True)
    # a write lane checks the state, not the answers
    cr.run((make, {"cls": Unbounded}), list(range(2)), [0, 1], "threads", clients=1, run_s=0.2)


def test_a_repeated_warm_up_variant_takes_one_place(monkeypatch):
    class Alternates(Echo):
        """Each operation answers in turn with two orderings; a wrong answer comes once, late in the warm-up, for the last operation."""

        def op(self, x):
            self.seen[x] = n = self.seen.get(x, 0) + 1
            return "wrong" if (x, n) == (1, 200) else n % 2

    monkeypatch.setattr(cr, "WARMUP_S", 0.3)
    r = cr.run((make, {"cls": Alternates}), [0, 1], [], "threads", clients=1, run_s=0.3, reads=True)
    assert sorted(map(str, (a for i, a in r["warm_answers"] if i == 1))) == ["0", "1", "wrong"]


def test_no_measured_read_starts_after_the_window():
    class Slow(Echo):
        def op(self, x):
            time.sleep(0.02)
            return x

    r = cr.run_reads((make, {"cls": Slow}), list(range(30)), "threads", 1)
    assert r["warm_ops"] == 30 and 0 < r["ops"] < 30
    assert {i for i, _ in r["warm_answers"]} == set(range(30))  # the warm-up pass still covers every binding


@pytest.mark.parametrize("reads", [True, False])
def test_a_client_that_wakes_after_the_window_starts_no_timed_operation(monkeypatch, reads):
    wait_at, late = cr.wait_at, []

    def slow_to_wake(gate, failed):
        wait_at(gate, failed)
        if threading.current_thread().name == "late" or late == [threading.get_ident()]:
            time.sleep(0.4)

    def opener():
        if not late:
            late.append(threading.get_ident())
        return Echo()

    monkeypatch.setattr(cr, "wait_at", slow_to_wake)
    r = cr.run((opener, {}), [1, 2], [3, 4], "threads", clients=2, run_s=0.2, reads=reads, one_pass=False)
    assert sorted(r["per_client"])[0] == 0 and r["ops"] > 0


def test_a_hanging_run_has_its_client_mode_on_the_published_row(tmp_path, monkeypatch):
    import table_core

    monkeypatch.setenv(table_core.CAP_SLOT_ENV, str(tmp_path / "slot"))
    cr.announce({"workload": "D08.2clients"}, 2, "threads")
    got = json.loads((tmp_path / "slot.partial").read_text())
    assert (got["clients"], got["client_mode"]) == (2, "threads")


def test_a_hybrid_query_without_a_lexical_match_may_have_an_empty_bm25_list(tmp_path):
    import text_search_cells as tsc

    corpus = tmp_path / "corpus.jsonl"
    corpus.write_text(json.dumps({"_id": "a", "title": "Solar_cell", "text": "of the roof"}) + "\n")
    terms = [["roof"], ["wind"], ["of"], ["solar"]]
    assert tsc.data.lexical_matches(str(corpus), terms, True) == [True, False, True, True]
    assert tsc.data.lexical_matches(str(corpus), terms, False) == [True, False, False, False]
    b = {"qid": "q1", "terms": ["wind"], "pool": 3, "k": 2, "rrf_k": 60}
    r = {"ids": tsc.data.rrf([[], ["a"]], 60, 2), "bm25": [], "vector": ["a"]}
    assert tsc.check_hybrid(b, r, False) == [] and tsc.check_hybrid(b, r, True)


def test_every_hybrid_query_weighs_the_same_in_the_recall():
    import numpy as np
    import text_search_cells as tsc

    class Approx:
        VECTOR_TARGET = 0.95

    ids, matrix = ["a", "b"], np.array([[1.0, 0.0], [0.0, 1.0]], dtype=np.float32)
    binds = [{"qid": "q1", "qvec": 0, "pool": 1}, {"qid": "q2", "qvec": 1, "pool": 1}]
    eng = Approx()
    # q1 is right, repeated and in two orders of arrival; q2 is wrong once
    answered = {0: [["a"]] * 50, 1: [["a"]]}
    assert tsc.check_vectors(eng, binds, matrix, ids, matrix, 2, answered=answered)[0] is False
    assert eng.sample_recall == 0.5


def test_every_distinct_answer_of_an_operation_is_kept(monkeypatch):
    # a clock of each client's own that moves one step per operation: every client runs its operation three times, however the threads are scheduled
    own = threading.local()

    class Ticking(Varies):
        def op(self, x):
            own.steps = getattr(own, "steps", 0) + 1
            return super().op(x)

    clock = types.SimpleNamespace(**{n: getattr(time, n) for n in dir(time) if not n.startswith("_")})
    clock.monotonic = lambda: float(getattr(own, "steps", 0))
    monkeypatch.setattr(cr, "time", clock)
    r = cr.run((make, {"cls": Ticking}), [], list(range(8)), "threads", run_s=3.0, clients=8)
    assert sorted(a for i, a in r["answers"] if i == 2) == [(2, 0), (2, 1), (2, 2)]


def test_the_warm_up_answers_come_back_too():
    r = cr.run((make, {}), list(range(16)), list(range(8)), "threads", run_s=0.0, clients=8)
    assert sorted(r["warm_answers"]) == [(i, i * 10) for i in range(16)]


def test_a_client_that_dies_releases_the_others(tmp_path):
    with pytest.raises(cr.ClientError, match="without a result"):
        cr.run((die_once, {"marker": str(tmp_path / "died")}), [], list(range(8)), "processes", run_s=0.0, clients=8)


def die_once(marker):
    """The first client process to get here ends before it says that its session is open."""
    try:
        os.close(os.open(marker, os.O_CREAT | os.O_EXCL))
    except FileExistsError:
        return Echo()
    os._exit(3)


def die_holding(kind, marker=None):
    """Die as a client that the kernel kills while it holds a lock that all clients share: take every such lock of one kind that this process was given (the
    write lock of a queue, the lock of an event), then kill itself. A client that was given none just dies (#999)."""
    for o in gc.get_objects():
        if kind == "queue" and isinstance(o, multiprocessing.queues.Queue):
            o._wlock.acquire(True, 10)
        elif kind == "event" and isinstance(o, multiprocessing.synchronize.Event):
            o._cond.acquire(True, 10)
    if marker:
        open(marker, "w").close()  # the locks are taken: a client that waits for this file meets them
    os.kill(os.getpid(), signal.SIGKILL)


class DiesHolding(Echo):
    def op(self, x):
        if x == 0:  # the first warm-up operation of client 0
            die_holding("queue")
        return super().op(x)


def test_a_client_killed_while_it_holds_a_shared_lock_does_not_leave_the_others_waiting():
    caught = []

    def run():
        try:
            cr.run((DiesHolding, {}), list(range(4)), list(range(4)), "processes", clients=2, run_s=0.0)
        except Exception as e:  # noqa: BLE001
            caught.append(e)

    runner = threading.Thread(target=run, daemon=True)
    runner.start()
    runner.join(60)
    assert not runner.is_alive(), "the clients still wait for the one that is gone"
    assert isinstance(caught[0], cr.ClientError) and "without a result (exit code -9)" in str(caught[0])


def cut_off(box):
    """A client killed in the middle of a send: the pipe holds the length of a message and only its first byte."""
    os.write(box.conn.fileno(), struct.pack("!i", 100) + b"x")
    os.kill(os.getpid(), signal.SIGKILL)


def test_a_message_cut_off_by_the_kill_is_a_client_without_a_result():
    ctx = multiprocessing.get_context("spawn")
    ends = cr.pipes(ctx, 1)
    results = cr.collect([ctx.Process(target=cut_off, args=(ends[0][1],), daemon=True)], ends)
    assert "without a result (exit code -9)" in results[0]["error"]


def test_a_refused_write_is_sent_again_and_counted():
    r = cr.run((make, {"refuse": 2}), [], list(range(8)), "threads", run_s=0.0, clients=8)
    assert r["retries"] == 16 and len(r["answers"]) == 8


def test_the_retries_are_bounded_and_a_failure_names_itself():
    with pytest.raises(cr.ClientError, match="conflict"):
        cr.run((make, {"refuse": cr.MAX_RETRIES + 1}), [], list(range(8)), "threads", run_s=0.0, clients=8)
    with pytest.raises(cr.ClientError, match="ValueError: broken"):
        cr.run((make, {"cls": Broken}), [], list(range(8)), "threads", run_s=0.0, clients=8)


class FakeMeter:
    client_dir = "/sys/fs/cgroup/x"

    def __init__(self):
        self.marks = []

    def mark(self, name, ops=0):
        self.marks.append((name, ops))


@pytest.mark.parametrize("mode", cr.MODES)
def test_the_timed_window_is_marked_once_with_the_operations_of_all_clients(mode, monkeypatch):
    """The CPU figure of a cell (#901): one start mark after every warm-up, one end mark after the last client's loop."""
    meter = FakeMeter()
    monkeypatch.setattr(cr.memory_peak, "METER", meter)
    r = cr.run((make, {}), list(range(8)), list(range(24)), mode, run_s=0.0, clients=8)
    assert meter.marks == [("start", 0), ("end", r["ops"])] and r["ops"] == 24


def test_processes_without_a_scope_get_no_cpu_figure(monkeypatch):
    meter = FakeMeter()
    meter.client_dir = None  # getrusage of the parent does not see living client processes
    monkeypatch.setattr(cr.memory_peak, "METER", meter)
    cr.run((make, {}), [], list(range(8)), "processes", run_s=0.0, clients=8)
    assert meter.marks == []


class BreaksLater(Echo):
    def op(self, x):
        if x == 9:
            raise ValueError("broken in the timed part")
        return super().op(x)


@pytest.mark.parametrize("mode", cr.MODES)
def test_a_client_that_fails_in_the_timed_part_does_not_hang_the_others(mode, monkeypatch):
    meter = FakeMeter()
    monkeypatch.setattr(cr.memory_peak, "METER", meter)
    with pytest.raises(cr.ClientError, match="broken in the timed part"):
        cr.run((make, {"cls": BreaksLater}), [], list(range(16)), mode, run_s=0.0, clients=8)
    assert ("end", 0) not in meter.marks and len(meter.marks) <= 1


def test_workload_ids():
    assert cr.split("point_read.4clients") == ("point_read", 4)
    assert cr.split("T02.aligned.2clients") == ("T02.aligned", 2)
    assert cr.with_clients("D01", 2) == "D01.2clients"
    assert cr.split("point_read") == ("point_read", 1)


def ids(cells):
    return [(c["workload"], c["durability_class"]) for c in cells]


def test_the_table_lane_has_the_client_cells_and_no_other_path_for_their_figures():
    import table_cells

    got = ids(table_cells.cell_list(["sqlite"], "tpch_small"))
    queries = [(f"q{i:02d}.{n}clients", "-") for i in range(1, 23) for n in cr.CLIENT_COUNTS]
    assert [c for c in got if "clients" in c[0] and c[0].startswith("q")] == queries
    assert [c for c in got if "clients" in c[0] and not c[0].startswith("q")] == [
        ("point_read.1clients", "-"),
        ("point_read.2clients", "-"),
        ("point_read.4clients", "-"),
        ("read_modify_write.1clients", "bounded"),
        ("read_modify_write.2clients", "bounded"),
        ("read_modify_write.4clients", "bounded"),
        ("read_modify_write.1clients", "strict"),
    ]
    assert not [c for c in got if c[0] in ("point_read", "read_modify_write")]
    assert table_cells.is_write({"lane": "table_oltp", "workload": "read_modify_write.4clients"})


def test_the_document_lane_has_the_client_cells():
    import document_cells

    got = ids(document_cells.cell_list(["sqlite"], "openalex_small"))
    reads = ["D01", *document_cells.OLAP]
    assert [w for w, _ in got if "clients" in w] == [f"{w}.{n}clients" for w in [*reads, "D04a"] for n in (1, 2, 4)]
    # the analytical queries also keep their cell of one query after another (cold time and latency); D01 and D04a have no second path
    assert set(document_cells.OLAP) <= {w for w, _ in got} and not {"D01", "D04a"} & {w for w, _ in got}


def test_every_text_search_runs_with_several_clients():
    import text_search_cells as tsc

    for dataset in ("cohere", "nq"):
        cells = tsc.cell_list(["sqlite"], tsc.data.DATASETS[dataset]["scale"])
        searches = {c["workload"] for c in cells if c["lane"] == tsc.LANE_QUERY}
        one = {w for w in searches if "clients" not in w}
        assert searches == one | {cr.with_clients(w, n) for w in one for n in cr.CLIENT_COUNTS}
    assert tsc.split_workload("T01.aligned.4clients") == ("T01", "aligned")


def test_a_mixed_pass_splits_into_the_one_client_cells_and_the_8_client_cells():
    """The two parts of a pass (#898): the same cells and rules, the ones with a client count apart (1 included, one quota for every count), every cell in
    exactly one part; the A/A control is a cell without a count."""
    import mixed_pass as mp
    import shared_queue as sq
    import table_core as core

    assert core.CLIENT_CELL_SUFFIX.search(cr.with_clients("w", 2)) and core.is_client_cell(
        "a/table/s/tpcc.16clients@bounded"
    )
    one, many = "a/table/s/point_read@-", "a/table/s/point_read.8clients@-"
    other, others = "b/table/s/point_read@-", "b/table/s/point_read.8clients@-"  # a part needs one cell per worker
    assert not core.is_client_cell(one) and core.is_client_cell(many) and core.is_client_cell(many + core.AA_SUFFIX)
    for n in cr.CLIENT_COUNTS:
        cid = f"a/table/s/{cr.with_clients('point_read', n)}@-"
        assert mp.in_part(cid, "clients") and not mp.in_part(cid, "one"), cid
    stats = [{"id": i, "rss": 100, "io_rate": 0, "cores": 1, "heat": 0, "wall": w} for i, w in ((one, 9), (many, 1))]
    sched = core.build_schedule(stats)
    assert sched["aa"]["cell"] == one and [a["cell"] for a in sched["aa_clients"]] == [many]

    class FakeLane:
        name, seed = "table", 1

        def items(self, learned, cfg, exclude=()):
            it = dict(needed=3, wall=1.0, cls="x", peak=100, aa=False)
            return {one: it, many: it, other: it, others: it}, {}

        def refuse_client_cells(self, cells):
            assert sorted(cells) == sorted([many, others])

    cfg = sq.QueueConfig(2, 6, "0-11", 8 * 1024, 0)
    cells = {part: set(mp.merge([FakeLane()], cfg, part=part)[0]["needed"]) for part in ("one", "clients")}
    assert cells["one"] == {"table|" + one, "table|" + other} and cells["clients"] == {
        "table|" + many,
        "table|" + others,
    }
    with pytest.raises(sq.QueueError, match="--part clients"):  # not beside each other (2026-12-24)
        mp.merge([FakeLane()], cfg)
    assert mp.queue_path("w", "one") == mp.queue_path("w") != mp.queue_path("w", "clients")
    assert mp.result_path("w", "p", "one") == mp.result_path("w", "p") != mp.result_path("w", "p", "clients")


def test_a_client_error_read_after_its_worker_ended_still_releases_the_others():
    """`collect` reads once more when a worker is gone: an error found there is announced like any other, or the clients that wait for it hang."""
    import queue

    class Gone:
        exitcode = 0
        start = join = lambda self: None
        is_alive = lambda self: False  # noqa: E731

    class Late:
        reads = 0

        def get(self, timeout):
            self.reads += 1
            if self.reads == 1:
                raise queue.Empty
            return 0, {"error": "boom"}

    notes = []
    results = cr.collect([Gone()], Late(), on_note=lambda kind, payload: notes.append((kind, payload)))
    assert results == {0: {"error": "boom"}} and notes == [("error", 0)]


def _sleep_at(gate):
    gate.acquire()


def test_a_client_killed_while_it_waits_does_not_block_the_parent():
    """The kernel can kill a client at a gate (memory limit): the parent must still open the gate for the others and go on."""
    import multiprocessing
    import threading
    import time

    ctx = multiprocessing.get_context("spawn")
    start, go, release = (ctx.Semaphore(0) for _ in range(3))
    clients = [ctx.Process(target=_sleep_at, args=(start,), daemon=True) for _ in range(2)]
    for c in clients:
        c.start()
    time.sleep(2)
    clients[0].kill()
    clients[0].join()
    opener = threading.Thread(
        target=cr._Window(2, "processes", start, go, release, ctx.RawValue("b", 0)).fail, daemon=True
    )
    opener.start()
    opener.join(10)
    clients[1].join(10)
    assert not opener.is_alive() and clients[1].exitcode == 0


def test_reads_with_fewer_operations_than_clients_repeat_them_and_report_their_positions(monkeypatch):
    monkeypatch.setenv(cr.RUN_ENV, "2")  # a client that wakes after the window reads nothing: give a loaded host time
    r = cr.run_reads((make, {}), [7, 8], "threads", 4)
    assert r["clients"] == 4 and all(n > 0 for n in r["per_client"])
    assert {i for i, _ in r["answers"]} == {i for i, _ in r["warm_answers"]} == {0, 1}
    assert all(a == [70, 80][i] for i, a in r["answers"] + r["warm_answers"])


def test_reads_with_enough_operations_are_not_repeated(monkeypatch):
    monkeypatch.setenv(cr.RUN_ENV, "2")
    r = cr.run_reads((make, {}), list(range(8)), "threads", 2)
    assert {i for i, _ in r["answers"]} == set(range(8))


def test_the_warm_up_goes_round_until_its_time_and_counts_every_operation(monkeypatch):
    monkeypatch.setattr(cr, "WARMUP_S", 0.3)
    began = time.monotonic()
    r = cr.run((make, {}), [1, 2], [3], "threads", clients=1, run_s=0.3)
    assert time.monotonic() - began >= 0.6 and r["warm_ops"] > 2
    assert sorted(set(r["warm_answers"])) == [(0, 10), (1, 20)]  # one answer per operation, not one per round


def test_the_warm_up_is_never_longer_than_the_window_and_runs_once_at_least():
    r = cr.run((make, {}), [1, 2, 3], [4], "threads", clients=1, run_s=0.0)
    assert r["warm_ops"] == 3 and r["ops"] == 1


def test_keep_all_holds_the_answer_of_every_run():
    r = cr.run((make, {}), [1], [2, 3], "threads", clients=2, run_s=0.2, keep_all=True)
    assert len(r["answers"]) == r["ops"] and len(r["warm_answers"]) == r["warm_ops"]


def test_without_one_pass_the_window_ends_at_its_time():
    class Slow(Echo):
        def op(self, x):
            time.sleep(0.05)
            return x

    r = cr.run((make, {"cls": Slow}), [], list(range(100)), "threads", clients=1, run_s=0.2, one_pass=False)
    assert 0 < r["ops"] < 100 and sum(r["runs"]) == r["ops"]


def test_the_latencies_of_all_clients_are_merged_sorted():
    got = cr._merged([array.array("d", [3.0, 1.0]), array.array("d"), array.array("d", [2.0, 0.5])])
    assert list(got) == [0.5, 1.0, 2.0, 3.0] and isinstance(got, array.array)


def test_the_page_names_the_client_model_of_a_client_cell():
    import run_payload as rp
    from test_run_payload import kit_verdict

    verdict = kit_verdict("table")
    ids_ = [i for i, c in rp.registered_cells("table").items() if c["workload"] == "point_read.1clients"]
    for cid in ids_:
        verdict["cells"][cid]["client_mode"] = "processes"
    tables = {t["id"]: t for t in rp.kit_tables("table", verdict, "x")[0]["table-oltp"][0]}
    table = tables["table-oltp-point_read-1clients"]
    assert rp.CLIENT_COLUMN in table["columns"]
    shown = {e["metrics"][rp.CLIENT_COLUMN]["text"] for e in table["entries"]}
    assert "processes" in shown and shown <= {"processes", "not measured"}  # an engine the kit leaves out has no model
    assert rp.CLIENT_COLUMN not in tables["table-oltp-insert"]["columns"]


def test_a_sqlite_client_of_the_hybrid_store_loads_the_vector_extension(monkeypatch):
    import table_engines
    import text_search_engines as tse

    loaded = []
    monkeypatch.setattr(table_engines.SQLiteEngine, "client_connect", lambda self, writes: None)
    monkeypatch.setattr(tse.TextSQLite, "reopen_vectors", lambda self: loaded.append(self))
    eng = object.__new__(tse.TextSQLite)
    eng.client_connect(False)
    assert not loaded  # a store without vectors needs none
    eng._vec_dim = 4
    eng.client_connect(False)
    assert loaded == [eng]


def test_the_hybrid_answers_of_the_clients_are_checked():
    import text_search_cells as tsc

    b = {"qid": "q1", "terms": ["solar", "panel"], "pool": 3, "k": 2, "rrf_k": 60}
    bm, vt = ["a", "b"], ["b", "c", "d"]
    good = {"ids": tsc.data.rrf([bm, vt], 60, 2), "bm25": bm, "vector": vt, "total": None}
    assert tsc.check_hybrid(b, good, True) == []
    for bad in (
        {**good, "ids": []},
        {**good, "ids": list(reversed(good["ids"]))},
        {**good, "vector": [], "ids": tsc.data.rrf([bm, []], 60, 2)},
        {**good, "bm25": [], "ids": tsc.data.rrf([[], vt], 60, 2)},
        {**good, "vector": ["b", "b"]},
    ):
        assert tsc.check_hybrid(b, bad, True), bad

    class Exact:
        def vector_top(self, q, k):
            raise AssertionError("the answers of the clients are checked, not this connection's")

    import numpy as np

    ids, matrix = ["a", "b"], np.array([[1.0, 0.0], [0.0, 1.0]], dtype=np.float32)
    binds, qvecs = [{"qid": "q1", "qvec": 0, "pool": 1}], matrix[:1]
    assert tsc.check_vectors(Exact(), binds, qvecs, ids, matrix, 1, answered={0: [["a"], ["a"]]}) == (True, "")
    assert tsc.check_vectors(Exact(), binds, qvecs, ids, matrix, 1, answered={0: [["a"], ["b"]]})[0] is False


def test_a_schedule_has_one_a_a_copy_for_each_client_count():
    import table_core as core

    def cid(workload):
        return f"sqlite/table_oltp/s/{workload}@bounded"

    walls = {"insert": 5, "read.1clients": 3, "write.1clients": 2, "read.2clients": 4, "read.4clients": 6}
    stats = [{"id": cid(w), "rss": 100, "io_rate": 0, "cores": 1, "heat": 0, "wall": t} for w, t in walls.items()]
    sched = core.build_schedule(stats)
    assert sched["aa"]["cell"] == cid("insert")
    assert [a["cell"] for a in sched["aa_clients"]] == [
        cid("write.1clients"),
        cid("read.2clients"),
        cid("read.4clients"),
    ]
    assert all(sched["needed"][a["copy"]] == sched["needed"][a["cell"]] for a in core.aa_pairs(sched))
    assert core.schedule_check(sched) == []
    assert core.build_schedule(stats[1:2])["aa"] is None  # no cell without a client count, so no control of that kind
