"""The write cells of the graph lanes (humemai/mmdbbench#896): the operations and their oracle, the state check, the cell list, and the SQLite reference
end to end. No docker, no JVM and no server here."""

import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
for p_ in (os.path.join(HERE, "graph_lanes"), os.path.join(HERE, "table_lanes"), HERE):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import bounded_class as bc  # noqa: E402
import graph_cells as gc  # noqa: E402
import graph_data as data  # noqa: E402
import graph_engines as ge  # noqa: E402
import graph_writes as writes  # noqa: E402

TINY = {
    "person": [(1, "Ada", 0), (2, "Bao", 0), (3, "Chen", 1)],
    "knows": [(1, 2, 5), (2, 1, 5), (1, 3, 6), (3, 1, 6)],
    "message": [(10, 1), (11, 2)],
    "tag": [(1,), (2,)],
    "has_tag": [(10, 1), (10, 2), (11, 1)],
}


def test_the_write_cells_of_an_engine():
    cells = [c for c in gc.cell_list(["sqlite"], "snb_small") if c["workload"] in gc.WRITES]
    got = [(c["workload"], c["durability_class"]) for c in cells]
    assert got == [
        ("G10", "bounded"),
        ("G11", "bounded"),
        ("G12", "bounded"),
        ("G12", "strict"),
        ("G13", "bounded"),
        ("G14", "bounded"),
    ]
    assert all(gc.is_write(c) and c["lane"] == gc.LANE_OLTP for c in cells)
    # no check cell for an engine that is stricter than the class; no write cell for an arm that would repeat another one, or for a class without them
    assert [c["durability_class"] for c in gc.cell_list(["neo4j"], "snb_small")].count(bc.STRICT) == 0
    assert not [
        c for c in gc.cell_list(["arcadedb_server_nogav", "mongodb"], "snb_small") if c["workload"] in gc.WRITES
    ]


def test_every_engine_of_the_roster_states_the_five_operations():
    import small_pass

    for name, _ in small_pass.ROSTER["graph"]:
        cls = ge.ENGINES[name]
        for q in writes.IDS:
            assert callable(getattr(cls, writes.BY_ID[q]["method"], None)), (name, q)
        for read in ("r_person", "r_edge", "r_message", "counts"):
            assert callable(getattr(cls, read, None)), (name, read)


def test_the_oracle_of_a_removed_person_by_hand():
    got = writes.State(TINY).apply("G14", {"p": 1})
    # person 1, four directed knows, message 10 and its two tags
    assert got["delta"] == [-1, -4, -1, 0, -2]
    assert ["person", [1], []] in got["reads"] and ["message", [10], [0, [], []]] in got["reads"]
    assert ["edge", [1, 2], []] in got["reads"] and ["edge", [2, 1], []] in got["reads"]


def test_the_same_person_twice_is_one_person():
    state = writes.State(TINY)
    first = state.apply("G11", {"id": 9, "first_name": "Eli", "city": 0})
    second = state.apply("G11", {"id": 9, "first_name": "Eli", "city": 1})
    assert first["delta"][0] == 1 and second["delta"][0] == 0
    assert second["reads"] == [["person", [9], [["Eli", 1]]]]


def test_the_operations_are_the_same_for_every_run_and_leave_the_read_bindings_alone(tmp_path):
    data.generate(str(tmp_path), "smoke")
    tables = data.read_tables(str(tmp_path))
    params, golden = data.draw_params(tables, "smoke")
    again, _ = data.draw_params(tables, "smoke")
    assert params == again
    for q in writes.IDS:
        assert len(params[q]) == len(golden[q]) >= writes.QUALIFY_OPS
    assert [o["id"] for o in params["G11"][:2]] == [params["G11"][0]["id"]] * 2


@pytest.fixture(scope="module")
def loaded(tmp_path_factory):
    root = str(tmp_path_factory.mktemp("writes"))
    data.generate(root, "smoke")
    store = os.path.join(root, "store")
    ge.GraphSQLite(cpus="0", mem_gb=1).load(root, store)
    params, golden = data.draw_params(data.read_tables(root), "smoke")
    return root, store, params, golden


def _run(loaded, tmp_path, q, engine=ge.GraphSQLite, durability=bc.BOUNDED):
    _, store, params, golden = loaded
    eng = engine(cpus="0", mem_gb=1, durability=durability)
    eng.open(store, str(tmp_path / "run"), True)
    try:
        cell = {"workload": q, "durability_class": durability}
        return writes.run_write(eng, cell, params, golden, {}, 60)
    finally:
        eng.close()


@pytest.mark.parametrize("q", writes.IDS)
def test_sqlite_leaves_the_expected_state(loaded, tmp_path, q):
    row = _run(loaded, tmp_path, q)
    assert row["answer_ok"], row["answer_note"]
    assert row["ops"] >= 1 and row["median_ms"] > 0


class _OneDirection(ge.GraphSQLite):
    def w_unfriend(self, op):
        self._tx(("DELETE FROM knows WHERE src = ? AND dst = ?", (op["a"], op["b"])))


class _Dangling(ge.GraphSQLite):
    def w_delete(self, op):
        self._tx(("DELETE FROM person WHERE id = ?", (op["p"],)))


class _Duplicate(ge.GraphSQLite):
    def w_upsert(self, op):
        self._tx(("INSERT OR IGNORE INTO person VALUES (?, ?, ?)", (op["id"], op["first_name"], op["city"])))


class _HalfAChange(ge.GraphSQLite):
    def w_update(self, op):
        self._tx(("UPDATE person SET city = ? WHERE id = ?", (op["city"], op["a"])))


@pytest.mark.parametrize(
    "q,engine", [("G13", _OneDirection), ("G14", _Dangling), ("G11", _Duplicate), ("G12", _HalfAChange)]
)
def test_a_wrong_state_is_a_wrong_run(loaded, tmp_path, q, engine):
    row = _run(loaded, tmp_path, q, engine)
    assert not row["answer_ok"] and row["answer_note"]


def test_the_loaded_store_is_never_written(loaded, tmp_path):
    _run(loaded, tmp_path, "G14")
    _, store, params, _ = loaded
    eng = ge.GraphSQLite(cpus="0", mem_gb=1)
    eng.open(store, str(tmp_path / "again"), False)
    try:
        assert eng.counts() == params["counts_before"]
    finally:
        eng.close()


def test_a_write_cell_runs_arcadedb_without_the_analytical_view(monkeypatch):
    seen = {}

    def run_limited(cell, eng, store, run_dir, claim_cpus, emit, writable, body, harness=None):
        seen.update(arm=eng.ARM, writable=writable)

    monkeypatch.setattr(gc.tcells, "run_limited", run_limited)
    eng = ge.ENGINES["arcadedb_embedded"](cpus="0", mem_gb=1)
    cell = {"workload": "G10", "lane": gc.LANE_OLTP, "durability_class": bc.BOUNDED}
    gc.execute(cell, eng, "s", "r", {}, {}, {}, "0", lambda row, hard: None)
    assert seen == {"arm": "off", "writable": True}
    eng = ge.ENGINES["arcadedb_embedded"](cpus="0", mem_gb=1)
    gc.execute({**cell, "workload": "G01", "durability_class": bc.NO_CLASS}, eng, "s", "r", {}, {}, {}, "0", None)
    assert seen == {"arm": "on", "writable": False}


def test_the_timed_loop_of_a_write_cell_is_marked(loaded, tmp_path, monkeypatch):
    import memory_peak

    marks, done = [], []
    monkeypatch.setattr(memory_peak, "window_mark", lambda name, ops=0: marks.append((name, ops, len(done))))

    class _Counting(ge.GraphSQLite):
        def w_add(self, op):
            done.append(op)
            super().w_add(op)

    row = _run(loaded, tmp_path, "G10", _Counting)
    # start after the warm-up, end after the last timed operation and before the check; the operations of the end mark are the timed ones
    assert marks == [("start", 0, row["warm_ops"]), ("end", row["ops"], row["warm_ops"] + row["ops"])]


def test_write_and_bi_cells_also_run_with_client_counts():
    for scale, workload in (("small", "G10"), ("snbiv1_small", "INS6"), ("snbbi_small", "BI15")):
        cells = [c["workload"] for c in gc.cell_list(["sqlite"], scale) if gc.base_workload(c) == workload]
        assert cells == [workload, f"{workload}.1clients", f"{workload}.2clients", f"{workload}.4clients"]
    checks = [c for c in gc.cell_list(["sqlite"], "small") if gc.is_check_cell(c)]
    assert [c["workload"] for c in checks] == ["G12"]  # the check cell stays one client
    assert gc.is_write({"workload": "G14.4clients"}) and not gc.is_write({"workload": "G01.4clients"})


def test_both_writes_of_a_person_go_to_one_client_in_order():
    ops = [{"id": i // 2, "n": i % 2} for i in range(14)]  # seven persons, each twice
    for clients in writes.client_runner.CLIENT_COUNTS:
        shares = writes.client_runner.deal(writes.paired(ops, clients), clients)
        assert len({len(s) for s in shares}) == 1
        for share in shares:
            assert [(a["id"], a["n"], b["n"]) for a, b in zip(share[::2], share[1::2])] == [
                (a["id"], 0, 1) for a in share[::2]
            ]
        assert sum(map(len, shares)) == 2 * clients * (7 // clients)


def test_snb_updates_for_the_clients_and_what_is_applied_before_them():
    import graph_snb as snb

    ops = [
        {"q": "INS1", "p": {"personId": 1}},
        {"q": "INS4", "p": {"forumId": 2, "moderatorPersonId": 1}},
        {"q": "INS1", "p": {"personId": 9}},  # nothing names it
        {"q": "INS6", "p": {"postId": 3, "authorPersonId": 1, "forumId": 2}},
        {"q": "INS7", "p": {"commentId": 4, "authorPersonId": 1, "replyToPostId": 3, "replyToCommentId": -1}},
        {"q": "INS7", "p": {"commentId": 5, "authorPersonId": 1, "replyToPostId": -1, "replyToCommentId": 4}},
    ]
    first, mine = snb.client_updates(ops, "INS7")
    assert first == [ops[0], ops[1], ops[3]]
    assert mine == [ops[4]]  # the reply to a new comment is not sent
    assert snb.client_updates(ops, "INS1") == ([], [ops[0], ops[2]])


def test_two_removed_friends_share_one_friendship(tmp_path):
    e = {"delta": [-1, -2, 0, 0], "edges": [[1, 2], [2, 1]], "reads": []}
    assert [x["delta"][1] for x in writes.acknowledged("G14", [e, e])] == [-2, 0]
    assert [x["delta"][1] for x in writes.acknowledged("G14", [e])] == [-2]
    ops, golden = writes.draw(TINY, 2)
    assert len(ops["G11"]) == 8 and all("edges" in x for x in golden["G14"])


@pytest.mark.parametrize("clients", writes.client_runner.CLIENT_COUNTS)
@pytest.mark.parametrize("q", writes.IDS)
def test_write_cells_with_clients_fill_the_window_unless_they_delete(loaded, tmp_path, monkeypatch, q, clients):
    # a long window for the deletes, which end when their list is used up: every friendship of the stand-in takes a few seconds on a busy runner
    monkeypatch.setenv(writes.client_runner.RUN_ENV, "0.5" if q in writes.REPEATABLE else "60")
    _, store, params, golden = loaded
    eng = ge.GraphSQLite(cpus="0", mem_gb=1, durability=bc.BOUNDED)
    eng.open(store, str(tmp_path / "run"), True)
    try:
        cell = {"workload": f"{q}.{clients}clients", "durability_class": bc.BOUNDED}
        row = writes.run_write_clients(eng, cell, params, golden, {}, None)
    finally:
        eng.close()
    assert row["answer_ok"], row["answer_note"]
    if q in writes.REPEATABLE:  # far more operations than the list holds
        assert not row["ops_used_up"] and row["ops"] > 2 * row["bindings_available"] and row["total_s"] >= 0.4
    else:
        assert row["ops_used_up"] and row["ops"] == row["bindings_available"]


def test_the_delete_lists_of_the_clients_start_with_the_one_client_ones_and_take_all_the_data():
    ops, _ = writes.draw(TINY, 1)
    longer, golden = writes.draw_deletes(TINY, ops)
    assert longer["G13"][:1] == ops["G13"] and longer["G14"][:1] == ops["G14"]
    assert sorted((o["a"], o["b"]) for o in longer["G13"]) == [(1, 2), (1, 3)]
    assert sorted(o["p"] for o in longer["G14"]) == [1, 2, 3]
    assert [len(golden[q]) for q in ("G13", "G14")] == [2, 3] and all("edges" in e for e in golden["G14"])


def test_a_lost_repeated_insert_is_found(loaded, tmp_path, monkeypatch):
    monkeypatch.setenv(writes.client_runner.RUN_ENV, "0.5")
    _, store, params, golden = loaded

    class _Loses(ge.GraphSQLite):
        n = 0

        def w_add(self, op):
            _Loses.n += 1
            if _Loses.n != 7:
                super().w_add(op)

    eng = _Loses(cpus="0", mem_gb=1, durability=bc.BOUNDED)
    items = list(zip(params["G10"], golden["G10"]))
    versions = writes._versions("G10", items)
    expected = writes._repeated("G10", versions, [], [], items, [3] * len(items))
    assert expected[0]["delta"][2] == 3 * len(params["G10"])
    eng.open(store, str(tmp_path / "run"), True)
    try:
        for i, op in enumerate(params["G10"]):
            for r in range(3):
                eng.w_add(versions(op, None)[r][0])
        ok, note = writes.check(eng, expected, params["counts_before"])
    finally:
        eng.close()
    assert not ok and "counts" in note, note
