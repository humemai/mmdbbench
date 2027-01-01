"""The cross-model lane harness (experiments/cross_model_lane): the cells against the design page, the stand-in generator and the oracle, the grading of answers (a wrong
answer, a torn write and a missing edge are caught), the SQLite reference engine end to end on stand-in data, the registration against the code and the registry of the
adapter smoke.

No docker and no server here. DuckDB runs in `cross_model_cli.py smoke` and in the adapter smoke job, not in this file.
"""

import argparse
import json
import os
import pickle
import re
import sys
import time
import types

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
CM = os.path.join(HERE, "cross_model_lane")
TL = os.path.join(HERE, "table_lanes")
for p_ in (CM, TL, HERE):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import adapter_ci as ci  # noqa: E402
import client_runner  # noqa: E402
import bounded_class as bc  # noqa: E402
import composed_image  # noqa: E402
import cross_model_cells as cc  # noqa: E402
import cross_model_cli  # noqa: E402
import cross_model_data as data  # noqa: E402
import cross_model_engines as ce  # noqa: E402
import table_core as core  # noqa: E402
import table_driver as driver  # noqa: E402

DESIGN = open(os.path.join(HERE, "..", "docs", "next-design.md"), encoding="utf-8").read()
PREREG = open(os.path.join(CM, "PREREG-cross-model-lane.md"), encoding="utf-8").read()


@pytest.fixture
def lanes():
    """The cross-model lane's settings for one test, then the previous ones again (the module state of the table lanes is shared between test files)."""
    old = (core.HARNESS, list(core.LANES), list(core.OLTP_LANES), driver.CLI)
    cross_model_cli.setup()
    yield
    core.HARNESS = old[0]
    core.use_lanes(old[1], old[2])
    driver.CLI = old[3]


@pytest.fixture(scope="module")
def root(tmp_path_factory):
    r = str(tmp_path_factory.mktemp("cmroot"))
    data.generate(r, "micro")
    return r


@pytest.fixture(scope="module")
def prepared(root):
    params, golden = data.draw_params(root, "micro")
    return params, golden, cc.Grader(root, params, golden)


def test_plan_picks_the_control_from_runnable_cells_and_keeps_static_outcomes(tmp_path, lanes):
    (tmp_path / "inputs.json").write_text(json.dumps({"profile": "small"}))
    (tmp_path / "forms_sqlite.json").write_text(
        json.dumps({"CM01": {}, "CM02": {"method": "sql"}, "_index_settings": cross_model_cli.FORMS_SETTINGS})
    )
    args = ["--data-root", str(tmp_path), "--work", str(tmp_path), "--backends", "sqlite", "--only", "CM01,CM02"]
    parser = cross_model_cli.parser()
    assert cross_model_cli.cmd_plan(parser.parse_args(["plan", *args, "--peak-fallback-gb", "2"])) == 0
    ctx, schedule, cells = cross_model_cli.parallel_lane(parser.parse_args(["parallel", *args]))
    assert [c["workload"] for c, _ in ctx["static"]] == ["CM01"]
    assert [c["workload"] for c in cells] == ["CM02"]
    cid = core.cell_id(cells[0])
    assert schedule["aa"]["cell"] == cid
    assert set(schedule["needed"]) == {cid, cid + core.AA_SUFFIX}


# ---------------------------------------------------------------- the cells against the design


def test_every_operation_of_the_design_is_a_cell_or_declared():
    for op in cc.READS + cc.WRITES + [cc.TRIAL, *cc.PARKED]:
        assert re.search(rf"\b{op}\b", DESIGN), op
    assert cc.OPS == ["CM01", "CM02", "CM03", "CM04", "CM11", "CM12", "CM06", "CM07", "CM08", "CM09"]
    assert set(cc.LOGICAL) == set(cc.OPS) | {cc.TRIAL} and set(cc.EVIDENCE) == set(cc.LOGICAL)
    for op in cc.OPS + [cc.TRIAL, *cc.PARKED]:
        assert op in PREREG, op


def test_the_third_step_is_named_a_record_update_and_every_class_declares_its_models():
    assert "record update" in open(os.path.join(CM, "cross_model_cells.py")).read()
    for name, cls in ce.ENGINES.items():
        decl = cls.MODELS
        assert sorted(decl) == ["graph", "record", "vector"], name
        for k in ("vector", "graph"):
            assert decl[k] == "built in" or decl[k].startswith(ce.HOW[1:]), (name, k, decl[k])
        assert decl["record"] in ce.RECORD, name
        assert set(cls.KIND) >= set(cc.OPS) | {cc.TRIAL} and set(cls.KIND.values()) <= {"one", "txn", "glue", "cannot"}


def test_cells_classes_and_the_check_cell():
    s = cc.scale_name("smoke")
    sqlite_cells = cc.cell_list(["sqlite"], s)
    reads = [n for w in cc.READS for n in (w, *(client_runner.with_clients(w, c) for c in client_runner.CLIENT_COUNTS))]
    assert [(c["workload"], c["durability_class"]) for c in sqlite_cells] == [(w, "-") for w in reads] + [
        (w, "bounded") for w in cc.WRITES
    ] + [("CM06", "strict")]
    assert cc.WRITE_CLASS == bc.BOUNDED
    duck = cc.cell_list(["duckdb"], s)
    assert not [c for c in duck if cc.is_check_cell(c)], "DuckDB is flagged `stricter`: only the bounded cells"
    assert not [c for c in cc.cell_list(["sqlite"], cc.scale_name("large")) if cc.is_check_cell(c)]
    for c in sqlite_cells:
        assert c["lane"] == (cc.LANE_WRITE if cc.is_write(c) else cc.LANE_READ)


def test_the_prereg_names_every_engine_of_the_registry_and_the_design_roster():
    for e in (
        "SQLite",
        "DuckDB",
        "PostgreSQL",
        "ArangoDB",
        "SurrealDB",
        "MongoDB",
        "Neo4j",
        "Memgraph",
        "ArcadeDB",
        "LadybugDB",
        "Qdrant",
        "Lance",
    ):
        assert e in PREREG, e
    for name in ce.STUBS:
        assert ce.STUBS[name].STUB and name not in ce.ENGINES


# ---------------------------------------------------------------- data and oracle


def test_the_generator_is_deterministic_and_the_manifest_checks(tmp_path):
    a, b = str(tmp_path / "a"), str(tmp_path / "b")
    ma, mb = data.generate(a, "micro"), data.generate(b, "micro")
    assert ma == mb and ma["generator"]["kind"] == "standin"
    assert not core.verify_inputs(a, ma)
    got = data.table_digests(data.files_of(a))
    assert got == ma["tables"]
    with open(data.files_of(a)["records"], "ab") as fh:
        fh.write(b"x")
    assert core.verify_inputs(a, ma)


def test_the_real_profile_needs_its_sources_and_names_what_is_missing(tmp_path):
    with pytest.raises(SystemExit) as e:
        data.generate(str(tmp_path / "x"), "small")
    assert "--sources" in str(e.value)
    (tmp_path / "src").mkdir()
    with pytest.raises(SystemExit) as e:
        data.generate(str(tmp_path / "x"), "small", sources=str(tmp_path / "src"))
    assert "edges_1000000.u32" in str(e.value) and "nothing was written" in str(e.value)
    assert not (tmp_path / "x").exists()
    m = json.load(open(os.path.join(HERE, "..", "datasets", "manifest.json")))
    join = next(d for d in m["datasets"] if d["id"] == "caselaw-courtlistener-join")
    assert [f["path"] for f in join["files"]] and all(f["sha256"] for f in join["files"])


def test_the_oracle_is_exact_and_the_graph_points_to_older_records(root, prepared):
    params, golden, grader = prepared
    c = grader.corpus
    assert all(d < s for s, ds in c.out.items() for d in ds)
    for i, b in enumerate(params["CM01"]):
        want = sorted(c.vec, key=lambda j: (-data.ip(b["q"], c.vec[j]), j))[: data.K]
        assert golden["CM01"][i]["exact"] == want
    b = params["CM02"][0]
    assert all(b["year"][0] <= c.rec[i][1] <= b["year"][1] for i in golden["CM02"][0]["exact"])
    assert params["answers_sha256"] == data.draw_params(root, "micro")[0]["answers_sha256"]
    ids = [b["id"] for op in ("CM06", "CM09") for b in params[op]]
    assert len(ids) == len(set(ids)), "the write operations touch distinct records"


# ---------------------------------------------------------------- grading catches wrong answers


class Wrong(ce.CmSQLite):
    """A SQLite that answers wrongly in one way per subclass attribute."""

    DROP_HOP = False
    SKIP_EDGES = False
    TORN = False

    def cm03(self, b):
        r = super().cm03(b)
        if self.DROP_HOP and r["rows"]:
            r["rows"] = r["rows"][1:]
        return r

    def cm08(self, b):
        if not self.SKIP_EDGES:
            return super().cm08(b)

        def body():
            self.exec("INSERT INTO records VALUES (?, ?, ?, ?, ?, ?, ?)", [b["id"], *b["record"]])
            self.exec("INSERT INTO vectors VALUES (?, ?)", [b["id"], self.vv(b["vector"])])
            return {}

        return self.txn(body)

    def rollback(self):
        if self.TORN:
            self.commit()  # a failure that does not roll the record write back
        else:
            super().rollback()


def test_cm11_matches_a_second_reading_of_the_files(root, prepared):
    """The expected answer of CM11 against plain Python over the three files, without the lane's corpus class."""
    params, golden = prepared[0], prepared[1]
    files = data.files_of(root)
    out = {}
    for src, dst in data.read_gz(files["edges"]):
        out.setdefault(src, set()).add(dst)
    vec = {r[0]: r[1] for r in data.read_gz(files["vectors"])}
    for b, g in zip(params["CM11"], golden["CM11"]):
        near = set(out.get(b["id"], ()))
        for d in list(near):
            near |= out.get(d, set())
        near.discard(b["id"])
        ranked = sorted((-sum(x * y for x, y in zip(vec[b["id"]], vec[i])), i) for i in near)
        assert g["exact"] == [i for _, i in ranked[: data.K]] and g["exact"]


def test_cm11_accepts_near_ties_only(tmp_path):
    """Case 1 cites 2 to 6, case 7 is outside the reach. Against the query (1, 0): 2 > 3 = 4 (within 1e-5) > 5 > 6, and 7 scores as 3."""
    scores = {1: 0.0, 2: 0.9, 3: 0.5, 4: 0.500001, 5: 0.3, 6: 0.500002, 7: 0.5}

    class Fake(data.Corpus):
        def __init__(self):
            self.out = {1: [2, 3, 4, 5, 6]}
            self.vec = {i: [s, 0.0] for i, s in scores.items()}
            self.rec = {i: (f"case {i}", 2000, "c", 0, 0, 0) for i in scores}

    c = Fake()
    q = [1.0, 0.0]
    exact = c.cm11(1, q, 3)
    assert exact == [2, 6, 4]
    grader = cc.Grader(str(tmp_path), {"CM11": [{"id": 1, "q": q}]}, {"CM11": [{"exact": exact}]})
    grader._corpus = c

    def verdict(seeds):
        return grader.seeds_ok("CM11", 0, seeds)[:2]

    assert verdict(exact) == (True, 1.0)
    assert verdict([2, 4, 6]) == (True, 1.0)  # two near-equal cases swapped
    assert verdict([2, 6, 3]) == (True, 1.0)  # the last replaced by an equal one
    assert not verdict([6, 2, 4])[0]  # two clearly different ones swapped
    assert not verdict([2, 6, 5])[0]  # replaced by a clearly worse one
    assert not verdict([2, 6, 7])[0]  # the score fits, but the case is not in the reach
    assert not verdict([2, 6])[0]  # one missing
    assert not verdict([2, 6, 6])[0]


def test_cm12_matches_a_second_reading_of_the_files(tmp_path):
    """The expected seeds and rows of CM12 against plain Python over the three files, on a corpus with more than 100 cases."""
    root = str(tmp_path / "root")
    data.generate(root, "smoke")
    params, golden = data.draw_params(root, "smoke")
    files = data.files_of(root)
    court = {r[0]: r[3] for r in data.read_gz(files["records"])}
    out = {}
    for src, dst in data.read_gz(files["edges"]):
        out.setdefault(src, set()).add(dst)
    vec = {r[0]: r[1] for r in data.read_gz(files["vectors"])}
    grader = cc.Grader(root, params, golden)
    for i, (b, g) in enumerate(zip(params["CM12"], golden["CM12"])):
        ranked = sorted((-sum(x * y for x, y in zip(b["q"], v)), k) for k, v in vec.items())
        seeds = [k for _, k in ranked[:100]]
        assert g["exact"] == seeds
        cited = set().union(*(out.get(s, set()) for s in seeds))
        counts = {}
        for d in cited:
            counts[court[d]] = counts.get(court[d], 0) + 1
        rows = sorted(([c, n] for c, n in counts.items()), key=lambda r: (-r[1], r[0]))
        assert grader.read("CM12", i, {"seeds": seeds, "rows": rows}) == (True, 1.0, "")


def test_cm12_grades_the_count_order_and_not_the_order_among_equal_counts(prepared):
    params, golden, grader = prepared
    seeds = golden["CM12"][0]["exact"]
    rows = grader.corpus.cm12(seeds)
    ties = sorted(rows, key=lambda r: r[0], reverse=True)
    ties.sort(key=lambda r: -r[1])  # by count still, the courts of one count in the other order
    assert grader.read("CM12", 0, {"seeds": seeds, "rows": ties})[0]
    assert rows[0][1] > rows[-1][1]
    assert not grader.read("CM12", 0, {"seeds": seeds, "rows": rows[::-1]})[0]
    assert not grader.read("CM12", 0, {"seeds": seeds, "rows": rows[:-1]})[0]
    assert not grader.read("CM12", 0, {"seeds": seeds[:10], "rows": grader.corpus.cm12(seeds[:10])})[0]


def test_the_ladder_of_cm12_has_no_candidate_list_shorter_than_the_answer(prepared):
    params, golden, _ = prepared

    class E(_Ladder):
        EFFORT_OPS = ("CM12",)
        FORMS = {}

        def cm12(self, b):
            return {"seeds": list(self.golden["CM12"][self.params["CM12"].index(b)]["exact"]), "rows": []}

    rec = eff.qualify_effort(E(golden, params, None, [40, 50, 100, 200]), "CM12", {}, params, golden)
    assert rec["ladder"] == [100, 200] and rec["chosen"] == 100
    lists = E(golden, params, None, [4, 8])
    lists.EFFORT_IS_CANDIDATES = False  # ArangoDB's nProbe counts lists
    assert eff.qualify_effort(lists, "CM12", {}, params, golden)["ladder"] == [4, 8]
    assert not ce.CmArango.EFFORT_IS_CANDIDATES and ce.CmPostgres.EFFORT_IS_CANDIDATES


def _store(tmp_path, root, cls):
    e = cls(cpus="0", mem_gb=1, durability=bc.BOUNDED)
    e.load(root, str(tmp_path / "store"))
    return e


def _qualify(tmp_path, root, prepared, cls, op):
    params, golden, grader = prepared
    _store(tmp_path, root, cls)
    e = cls(cpus="0", mem_gb=1, durability=bc.BOUNDED)
    e.open(str(tmp_path / "store"), str(tmp_path / "run"), False)
    n = [0]

    def writable():
        n[0] += 1
        w = cls(cpus="0", mem_gb=1, durability=bc.BOUNDED)
        w.open(str(tmp_path / "store"), str(tmp_path / f"w{n[0]}"), True)
        return w

    try:
        return cc.qualify_op(e, op, params, grader, lambda ex: "error", writable)
    finally:
        e.close()


def test_the_reference_engine_answers_every_operation(tmp_path, root, prepared):
    for op in cc.OPS:
        f = _qualify(tmp_path / op, root, prepared, ce.CmSQLite, op)
        assert f["outcome"] == "answered", (op, f)
        assert f["form"] == ce.CmSQLite.KIND[op]


def test_humemdb_explains_the_statements_that_the_cells_run(monkeypatch):
    """Each operation whose vector step asks the index is explained as a whole, and one that reads every vector ends the load."""
    cls = ce.ENGINES["humemdb"]
    e = object.__new__(cls)
    e.dim, asked = 3, []

    class Connection:
        def __init__(self, lines):
            self.lines = lines

        def execute(self, sql, params):
            asked.append(sql)
            assert sql.count("?") == len(params)
            return types.SimpleNamespace(fetchall=lambda: [(0, 0, 0, line) for line in self.lines])

    e.cx = Connection(["SCAN humemdb_vector_search VIRTUAL TABLE INDEX 7:"])
    e.check_plan()
    assert [sql.startswith("EXPLAIN QUERY PLAN WITH top AS") for sql in asked] == [True] * 5 + [False]
    assert asked[-1] == f"EXPLAIN QUERY PLAN {e.top_sql(False)}"  # CM07
    assert sum(f"LIMIT {ce.data.CM12_K})" in sql for sql in asked) == 1
    assert "fetch" not in vars(e)
    e.cx = Connection(["SCAN v"])
    with pytest.raises(RuntimeError, match="CM01 does not use the index"):
        e.check_plan()


def test_humemdb_answers_every_operation_with_its_own_cosine_distance(tmp_path, root, prepared):
    pytest.importorskip("humemdb")
    cls = ce.ENGINES["humemdb"]
    for op in cc.OPS:
        f = _qualify(tmp_path / op, root, prepared, cls, op)
        assert f["outcome"] == "answered", (op, f)
        assert f["form"] == cls.KIND[op] == ce.CmSQLite.KIND[op]


def test_a_dropped_hop_row_is_wrong(tmp_path, root, prepared):
    class Bad(Wrong):
        DROP_HOP = True

    f = _qualify(tmp_path, root, prepared, Bad, "CM03")
    assert f["outcome"] == "wrong" and "rows differ" in f["tried"][0]["note"]


def test_an_insert_that_forgets_the_edges_fails_the_post_state(tmp_path, root, prepared):
    class Bad(Wrong):
        SKIP_EDGES = True

    f = _qualify(tmp_path, root, prepared, Bad, "CM08")
    assert f["outcome"] == "wrong" and "state of" in f["tried"][0]["note"]


def test_the_atomicity_trial_counts_a_torn_state_and_a_control_guards_a_silent_zero(tmp_path, root, prepared):
    params = prepared[0]
    _store(tmp_path / "ok", root, ce.CmSQLite)
    ok = cc.qualify_trial(lambda: _open_w(tmp_path / "ok", ce.CmSQLite), params)
    assert ok["outcome"] == "answered" and ok["torn"] == 0 and ok["trials"] == 40

    class Torn(Wrong):
        TORN = True

    _store(tmp_path / "bad", root, Torn)
    bad = cc.qualify_trial(lambda: _open_w(tmp_path / "bad", Torn), params)
    assert bad["torn"] == 40 and bad["torn_state"] == "record without vector"


def _open_w(tmp_path, cls):
    w = cls(cpus="0", mem_gb=1, durability=bc.BOUNDED)
    w.open(str(tmp_path / "store"), str(tmp_path / "trialrun"), True)
    return w


def test_a_single_binding_under_the_floor_is_not_wrong_by_itself(prepared):
    params, golden, grader = prepared
    exact = golden["CM01"][0]["exact"]
    ok, recall, note = grader.seeds_ok("CM01", 0, exact)
    assert ok and recall == 1.0 and note == ""
    bad = [i for i in grader.corpus.rec if i not in exact][: len(exact) // 2] + exact[len(exact) // 2 :]
    ok, recall, note = grader.seeds_ok("CM01", 0, bad)
    assert ok and recall < data.RECALL_FLOOR and note == ""  # the floor is judged once per operation, on the mean
    assert not grader.seeds_ok("CM01", 0, exact[:1] * 2)[0]  # a repeated id is a wrong answer at any recall
    assert not grader.seeds_ok("CM01", 0, [*exact[:-1], -7])[0]  # an id that does not exist is too


def _many(prepared, n=20):
    """The micro profile has one binding per operation: n copies (distinct dicts) of it, so a mean over bindings means something."""
    params, golden, _ = prepared
    p2 = {**params, "CM01": [{**params["CM01"][0], "n": k} for k in range(n)]}
    g2 = {**golden, "CM01": [golden["CM01"][0]] * n}
    return p2, cc.Grader(prepared[2].root, p2, g2), golden["CM01"][0]["exact"]


class _Stub:
    """Answers CM01 with the exact top-10 of the binding, with `miss(n_binding, pass_no)` ids swapped for other existing ids; `bad` returns an id that does not exist."""

    def __init__(self, grader, exact, miss, bad=None):
        self.g, self.exact, self.miss, self.bad, self.calls = grader, exact, miss, bad, {}

    def cm01(self, b):
        k = b["n"]
        n = self.calls[k] = self.calls.get(k, -1) + 1  # 0 is the cold pass
        m = self.miss(k, n)
        others = [i for i in self.g.corpus.rec if i not in self.exact][:m]
        seeds = list(self.exact[: len(self.exact) - m]) + others
        if self.bad == k:
            seeds[0] = -1
        return {"seeds": seeds, "rows": self.g.expected_rows("CM01", 0, seeds) if self.bad != k else []}


def _run(prepared, miss, bad=None):
    p2, g2, exact = _many(prepared)
    row = {}
    cc.run_reads(_Stub(g2, exact, miss, bad), {"workload": "CM01"}, "cm01", p2, g2, row, None)
    return row


def test_one_binding_at_0_9_with_a_mean_of_0_99_passes(prepared):
    row = _run(prepared, lambda k, n: 1 if k == 0 else 0)  # binding 0 misses one of ten in every pass
    assert row["answer_ok"] and abs(row["recall10"] - 0.995) < 1e-9 and abs(row["recall10_min"] - 0.9) < 1e-9
    assert len(row["recall10_passes"]) == 1 + core.W_TIMED  # the cold pass and every timed pass count each binding once


def test_a_mean_under_the_floor_is_wrong_and_says_so(prepared):
    row = _run(prepared, lambda k, n: 1 if k < 5 else 0)  # five of 20 at 0.9: mean 0.975 passes
    assert row["answer_ok"]
    row = _run(prepared, lambda k, n: 1 if k < 12 else 0)  # twelve of 20 at 0.9: mean 0.94
    assert not row["answer_ok"] and abs(row["recall10"] - 0.94) < 1e-9 and "mean recall 0.940" in row["answer_note"]
    assert abs(row["recall10_min"] - 0.9) < 1e-9


def test_the_passes_are_averaged_once_each_not_pooled_by_a_slow_binding(prepared):
    row = _run(prepared, lambda k, n: 5 if (k == 0 and n == 0) else 0)  # binding 0 misses half, in the cold pass only
    assert abs(row["recall10_passes"][0] - 0.975) < 1e-9 and row["recall10_passes"][1:] == [1.0] * core.W_TIMED
    assert abs(row["recall10"] - (0.975 + core.W_TIMED) / (1 + core.W_TIMED)) < 1e-9


def test_clients_are_graded_on_the_mean_of_a_binding_and_the_glue_is_theirs(prepared, monkeypatch):
    p2, g2, exact = _many(prepared)
    stub = _Stub(g2, exact, lambda k, n: 1 if k % 2 == n else 0)
    stub.klass, stub.cpus, stub.mem_gb, stub.durability = "served", "0", 1, "bounded"
    stub.client_mode = lambda writes: "threads"
    stub.clock = types.SimpleNamespace(total=0.0, inside=0.0)
    got = [stub.cm01(b) for _ in range(2) for b in p2["CM01"]]  # two answers to every binding, one at recall 0.9
    half = len(p2["CM01"])
    many = {
        "warm_answers": [],
        "answers": [(i % half, r) for i, r in enumerate(got)],
        "warm_ops": 0,
        "client_stats": [{"total": 2.0, "inside": 1.5}, {"total": 2.0, "inside": 1.0}],
    }
    monkeypatch.setattr(client_runner, "run_reads", lambda *a: many)
    monkeypatch.setattr(client_runner, "announce", lambda *a: None)
    monkeypatch.setattr(client_runner, "row_fields", lambda many, mode, embedded, ok, note: {"answer_ok": ok})
    row = {}
    cc.run_read_clients(stub, {"workload": "CM01.2clients"}, "cm01", p2, g2, row, None)
    assert row["answer_ok"] and abs(row["recall10"] - 0.95) < 1e-9  # the minimum of each binding would give 0.9
    assert abs(row["recall10_min"] - 0.9) < 1e-9  # the worst single answer
    assert (stub.clock.total, stub.clock.inside) == (4.0, 2.5)


def test_the_outcome_table_sorts_the_client_counts_with_their_operation():
    rows = [
        {
            "mode": "solo",
            "role": "data",
            "workload": w,
            "durability_class": "-",
            "backend": "sqlite",
            "outcome": "answered",
        }
        for w in ("CM02", "CM01.4clients", "CM01", "CM01.1clients")
    ]
    table = cross_model_cli.outcome_table(rows, ["sqlite"]).splitlines()[2:]
    assert [line.split("|")[1].strip() for line in table] == ["CM01", "CM01.1clients", "CM01.4clients", "CM02"]


def test_the_spawned_client_finds_its_engine_by_name():
    assert pickle.dumps(cc.process_client)
    assert "arcadedb_server_native" in ce.ENGINES


def test_a_wrong_id_fails_whatever_the_mean_is(prepared):
    row = _run(prepared, lambda k, n: 0, bad=3)
    assert not row["answer_ok"] and "does not exist" in row["answer_note"]
    assert row["recall10"] > 0.9  # the mean alone would have passed


def test_judge_is_the_one_verdict_of_an_operation():
    assert eff.judge([0.9] + [1.0] * 19)[:3] == (True, pytest.approx(0.995), 0.9)
    ok, mean, worst, note = eff.judge([0.8] * 20)
    assert not ok and worst == 0.8 and "0.800" in note
    assert not eff.judge([])[0]
    assert (
        eff.judge([1.0] * 10 + [0.9] * 10)[0] and eff.judge([0.9] * 10 + [1.0] * 10)[0]
    )  # a mean of exactly 0.95 passes in any order
    assert not eff.judge([1.0] * 9 + [0.9] * 11)[0] and eff.judge_passes([[1.0] * 10 + [0.9] * 10])[0]
    assert eff.judge_passes([[1.0, 0.9], [1.0, 1.0]])[:3] == (True, pytest.approx(0.975), 0.9)


# ---------------------------------------------------------------- the cli steps end to end on SQLite


def test_smoke_runs_every_step_on_sqlite(tmp_path, lanes, monkeypatch):
    monkeypatch.setenv("MMDB_CLIENTS_RUN_S", "0.3")  # the window of the cells with a client count
    work = str(tmp_path / "smoke")
    a = argparse.Namespace(
        work=work,
        backends="sqlite",
        profile="micro",
        cpus="0-1",
        budget_gb=None,
        margin_mb=None,
        mem_gb=2,
        only="",
        parallel=False,
        no_cgroup=True,
    )
    assert cross_model_cli.cmd_smoke(a) == 0
    study = os.path.join(work, "study")
    forms = json.load(open(os.path.join(study, "forms_sqlite.json")))
    assert {op: forms[op]["outcome"] for op in cc.OPS} == {op: "answered" for op in cc.OPS}
    assert forms[cc.TRIAL]["torn"] == 0
    assert json.load(open(os.path.join(study, "load_sqlite.json")))["equal_to_manifest"]
    dur = json.load(open(os.path.join(study, "durability_sqlite.json")))
    assert set(dur) == {"bounded", "strict"} and all(d["settings_ok"] for d in dur.values())
    rows = core.read_rows(os.path.join(study, "rows.jsonl"))
    counts = {client_runner.with_clients(w, n) for w in cc.READS for n in client_runner.CLIENT_COUNTS}
    assert {r["workload"] for r in rows} == set(cc.OPS) | counts and all(
        r["outcome"] == "answered" and r["answer_ok"] for r in rows
    )
    assert all(r["clients"] == client_runner.split(r["workload"])[1] for r in rows if r["workload"] in counts)
    assert all(r["harness"] == cc.HARNESS for r in rows)
    strict = [r for r in rows if r["durability_class"] == "strict"]
    assert len(strict) == cc.CHECK_REPS and {r["workload"] for r in strict} == {"CM06"}
    w = next(r for r in rows if r["workload"] == "CM07")
    assert w["committed"] == w["bindings"] and w["txn_errors"] == 0 and w["models"]["record"] == "table row"


# ---------------------------------------------------------------- the registry of the adapter smoke


def test_the_lane_is_registered_in_the_adapter_smoke():
    assert (
        ci.LANES["cross_model"]["cli"] == "cross_model_cli.py" and ci.LANES["cross_model"]["dir"] == "cross_model_lane"
    )
    jobs, _ = ci.build_matrix(only_lanes={"cross_model"})
    assert [(j["name"], j["backends"]) for j in jobs] == [
        ("postgresql", "postgresql"),
        ("arangodb", "arangodb"),
        ("surrealdb_server", "surrealdb_server"),
        ("surrealdb_embedded", "surrealdb_embedded"),
        ("arcadedb_embedded", "arcadedb_embedded"),
        ("arcadedb_server", "arcadedb_server"),
        ("neo4j", "neo4j"),
        ("ladybugdb", "ladybugdb"),
        ("composed_qdrant_neo4j_sqlite", "composed_qdrant_neo4j_sqlite"),
        ("arcadedb_embedded_native", "arcadedb_embedded_native"),
        ("arcadedb_server_native", "arcadedb_server_native"),
        ("mongodb", "mongodb"),
        ("humemdb", "humemdb"),
        ("humemdb_server", "humemdb_server"),
        ("reference", "sqlite"),
    ]
    assert all(
        "@sha256:" in j["pull_image"] and "latest" not in j["pull_image"] for j in jobs[:3]
    )  # the embedded job has no image
    jobs, _ = ci.build_matrix(["experiments/cross_model_lane/cross_model_cells.py"])
    assert {j["lane"] for j in jobs} == {"cross_model"}
    steps, _ = ci.lane_steps("cross_model", "w", "0-1", 2)
    assert [s[0] for s in steps] == ["generate", "check-data", "prepare"] and "--standin" in steps[0]
    assert [s for s, _ in ci.engine_steps("cross_model", "sqlite")] == ["load", "qualify"]


def test_run_ab_names_every_phase_and_parses():
    import subprocess

    sh = os.path.join(CM, "run_ab.sh")
    assert subprocess.run(["bash", "-n", sh]).returncode == 0
    text = open(sh).read()
    for phase in ("inputs", "check", "load", "qualify", "solo", "plan", "parallel", "analyze", "par"):
        assert re.search(rf"^\s+{phase}\)", text, re.M), phase
    assert os.access(sh, os.X_OK)


# ---------------------------------------------------------------- PostgreSQL with pgvector (the text and the pin; the container runs in the adapter smoke)


def test_the_cross_model_postgres_opener_refuses_a_store_of_another_image(tmp_path, monkeypatch):
    """A golden store loaded on the PostgreSQL 18 pgvector image is not started on the 19 pin (humemai/mmdbbench#636): reload, before any clone."""
    (tmp_path / "store").mkdir()
    (tmp_path / "store" / "store.json").write_text(
        json.dumps({"volume": "v", "image": "pgvector/pgvector@sha256:" + "2" * 64})
    )
    calls = []
    monkeypatch.setattr(ce.tl, "_sh", lambda *a, **k: calls.append(a))
    e = ce.CmPostgres(cpus="0", mem_gb=1, durability=bc.BOUNDED)
    with pytest.raises(RuntimeError, match="reload the store"):
        e.open(str(tmp_path / "store"), str(tmp_path / "run"), True)
    assert calls == []


def test_postgres_statements_have_one_parameter_per_placeholder_in_the_order_of_the_text():
    e = ce.CmPostgres(cpus="0", mem_gb=1, durability=bc.BOUNDED)
    e.dim = 3
    b = {"q": [0.5, -0.25, 1.0], "year": [1960, 1990]}
    for filt in (False, True):
        sql = e._p(e.top_sql(filt))
        params = e.top_params(b, filt)
        assert sql.count("%s") == len(params) and "?" not in sql
        assert params[0] == params[-1] == "[0.5,-0.25,1.0]"
        assert ("BETWEEN" in sql) == filt and (params[1:3] == [1960, 1990]) == filt
        assert "ORDER BY v.v <#>" in sql and "LIMIT 10" in sql, (
            "the documented index form: order by the distance operator, nothing else"
        )
    assert "vector(3)" in " ".join(e.schema_ddl()) and "USING hnsw (v vector_ip_ops)" in " ".join(e.index_ddl())
    assert ce.CmPostgres.MODELS == {
        "vector": "extension (pgvector)",
        "graph": "none (the hop is a join on the edge table)",
        "record": "table row",
    }


def test_the_postgres_image_is_the_vector_lanes_digest_and_is_stated_in_comparators():
    assert ce.PGVECTOR_IMAGE.split("@")[-1] in open(os.path.join(HERE, "COMPARATORS.md")).read()
    assert f'PG_IMAGE = "{ce.PGVECTOR_IMAGE}"' in open(os.path.join(HERE, "vector_lane", "engines.py")).read()


def test_the_arangodb_class_keeps_the_record_and_its_vector_in_one_document_and_names_its_forms():
    assert ce.CmArango.MODELS == {"vector": "built in", "graph": "built in", "record": "document"}
    assert (
        ce.CmArango.FORMS["CM07"] == ["cm07", "cm07_update_only"] and ce.CmArango.KIND_OF["cm07_update_only"] == "glue"
    )
    assert ce.CmArango.IMAGE.split("@")[-1] in open(os.path.join(HERE, "COMPARATORS.md")).read()
    for m in (
        "cm01",
        "cm02",
        "cm03",
        "cm04",
        "cm06",
        "cm07",
        "cm07_update_only",
        "cm08",
        "cm09",
        "state_of",
        "totals",
        "state_digests",
        "trial_atomicity",
        "load",
        "open",
    ):
        assert callable(getattr(ce.CmArango, m)), m


def test_the_arcadedb_classes_keep_the_corpus_as_papers_and_citations_and_print_cm04_as_glue():
    emb, srv = ce.ENGINES["arcadedb_embedded"], ce.ENGINES["arcadedb_server"]
    assert (
        emb.KIND_OF == {"cm04": "glue", "cm12": "glue"}
        and emb.MODELS["record"] == "node properties"
        and srv.klass == "served"
        and "@sha256:" in srv.IMAGE
    )
    assert emb.EXTRA_DEPS[0].startswith("arcadedb-jvm==") and emb.JAVA == "21" and "numpy==2.6.0" in emb.EXTRA_DEPS
    assert "LSM_VECTOR" in open(os.path.join(CM, "cross_model_engines.py")).read()


def test_the_neo4j_class_keeps_papers_and_citations_and_is_flagged_stricter():
    neo = ce.ENGINES["neo4j"]
    assert (
        neo.klass == "served"
        and "@sha256:" in neo.IMAGE
        and neo.MODELS == {"vector": "built in", "graph": "built in", "record": "node properties"}
    )
    assert (
        "db.index.vector.queryNodes('paper_emb', 10," in object.__new__(neo).top()
        and bc.flag_of(neo.DESIGN_ROW) == "stricter"
        and not bc.has_check_cell(neo.DESIGN_ROW)
    )
    for m_ in (
        "cm01",
        "cm02",
        "cm03",
        "cm04",
        "cm06",
        "cm07",
        "cm08",
        "cm09",
        "state_of",
        "totals",
        "state_digests",
        "trial_atomicity",
        "load",
        "open",
    ):
        assert callable(getattr(neo, m_)), m_


def test_mongodb_is_a_real_class_with_the_search_process_and_a_glue_form_for_cm07():
    cls = ce.ENGINES["mongodb"]
    assert (
        "mongodb" not in ce.STUBS
        and cls.klass == "served"
        and cls.DESIGN_ROW == "mongodb"
        and cls.BUILD == ("dbbench:mongo-search", "experiments/Dockerfile.mongosearch")
    )
    assert (
        cls.FORMS["CM07"] == ["cm07", "cm07_update_only"]
        and cls.KIND_OF["cm07_update_only"] == "glue"
        and cls.MODELS["vector"].startswith("separate process (")
    )
    assert (
        cls.CLASS_SETTINGS["bounded"]["write_concern_j"] is False
        and cls.CLASS_SETTINGS["strict"]["write_concern_j"] is True
    )
    e = cls()
    st = e._vs({"q": [1, 2], "year": [1990, 2000]}, exact=True, filt=True)["$vectorSearch"]
    assert (
        st["exact"] is True
        and "numCandidates" not in st
        and st["filter"] == {"year": {"$gte": 1990, "$lte": 2000}}
        and st["limit"] == 10
    )
    assert e._vs({"q": [1.0]})["$vectorSearch"]["numCandidates"] == 400


def test_the_ladybugdb_class_is_real_embedded_and_stricter_than_the_class():
    import cross_model_engines as cm

    cls = cm.ENGINES["ladybugdb"]
    assert "ladybugdb" not in cm.STUBS and cls.klass == "in-process" and cls.OWN_JOB and cls.DESIGN_ROW == "ladybugdb"
    import bounded_class as bc

    assert bc.flag_of("ladybugdb") == "stricter" and not cls.has_check_cell()
    assert cls.KIND_OF["cm04"] == "glue" and cls.FORMS == {"CM07": ["cm07", "cm07_outside"]}


def test_the_composed_stack_prints_their_glue_share():
    import cross_model_composed as cmp_
    import cross_model_engines as cm

    assert "composed_qdrant_neo4j_sqlite" not in cm.STUBS and "composed_sqlite_lance_ladybug" not in cm.ENGINES
    emb = cm.ENGINES["composed_qdrant_neo4j_sqlite"]
    assert (
        emb.BUILD == (composed_image.tag(), "experiments/Dockerfile.composed")
        and emb.IMAGE == composed_image.tag()
        and emb.OWN_JOB
    )
    assert set(emb.KIND.values()) == {"glue"}
    # every operation with a timed cell is clocked, or its time would be missing from the glue share
    assert {k.lower() for k in emb.KIND if k != cc.TRIAL} <= set(cmp_.OPS)
    e = emb.__new__(emb)
    e.clock = cmp_.Clock()
    e.durability, e.settings = bc.BOUNDED, lambda: {}

    class Vec:
        PUBLIC = ("top",)

        def top(self, q, k, years=None):
            time.sleep(0.02)
            return [2, 1]

    class Rec:
        def get(self, ids, cols=None):
            time.sleep(0.02)
            return {i: [i, "t", 2000, "c", 0] for i in ids}

    e.vec, e.rec = Vec(), Rec()
    e.clock.wrap(e.vec, Vec.PUBLIC)
    e.clock.wrap(e.rec, ("get",))
    t0 = time.perf_counter()
    e.clock.depth = 1
    out = e.cm01({"q": [0.0]})
    time.sleep(0.04)
    e.clock.depth = 0
    e.clock.total += time.perf_counter() - t0
    e.vec.top([0.0], 1)  # a call outside an operation (a check, the state read) is not counted
    assert out["seeds"] == [2, 1] and [r[0] for r in out["rows"]] == [2, 1]
    st = e.run_stats()
    assert (
        st["op_s"] >= 0.08
        and 0.4 < st["glue_share"] < 0.6
        and st["glue_s"] == pytest.approx(st["op_s"] - e.clock.inside)
    )


def test_every_row_of_the_composed_stack_and_ladybugdb_carries_the_durability_class_fields():
    """#723: `run_stats` is what the row envelope merges into every row, read cells included; the fields were missing for these three engines."""
    import cross_model_composed as cmp_
    import cross_model_engines as cm

    emb = cm.ENGINES["composed_qdrant_neo4j_sqlite"].__new__(cm.ENGINES["composed_qdrant_neo4j_sqlite"])
    emb.clock, emb.durability = cmp_.Clock(), bc.STRICT
    emb.settings = lambda: {"synchronous": "FULL"}
    st = emb.run_stats()
    assert st["durability_class_engine"] == bc.STRICT and st["durability_readback"] == {"synchronous": "FULL"}
    assert "durability_setting" in st and "glue_share" in st

    lb = cm.ENGINES["ladybugdb"].__new__(cm.ENGINES["ladybugdb"])
    lb.durability = bc.BOUNDED
    lb.setting = lambda name: "1"
    st = lb.run_stats()
    assert st["durability_class_engine"] == bc.BOUNDED
    assert st["durability_readback"]["fsync"] == "at commit, not configurable"
    assert {"durability_setting", "loss_window", "durability_flag"} <= set(st)
    assert "durability_class" not in st  # a read row keeps the cell's own class

    # a member whose version call raises: the glue fields stay, the readback records the error
    e2 = type(emb).__new__(type(emb))
    e2.clock, e2.durability = cmp_.Clock(), bc.BOUNDED

    def down():
        raise ConnectionError("qdrant is down")

    e2.settings = down
    st = e2.run_stats()
    assert {"glue_s", "op_s", "glue_share"} <= set(st)
    assert st["durability_class_engine"] == bc.BOUNDED and "qdrant is down" in st["durability_readback"]["error"]
    # the static fields of #723 stay too (#735)
    assert {"durability_setting", "loss_window", "loss_window_fits_1s", "durability_flag"} <= set(st)
    assert st["durability_setting"] == json.dumps(e2.CLASS_SETTINGS[bc.BOUNDED])


def test_the_validation_reads_after_cm08_and_cm09_are_not_in_the_operation_time_or_the_glue_share():
    import cross_model_composed as cmp_
    import cross_model_engines as cm

    emb = cm.ENGINES["composed_qdrant_neo4j_sqlite"]
    e = emb.__new__(emb)
    e.clock = cmp_.Clock()
    e.durability, e.settings = bc.BOUNDED, lambda: {}

    def slow(*a, **kw):
        time.sleep(0.02)

    class Rec:
        PUBLIC = cmp_.Records.PUBLIC

        def get(self, ids, cols=None):
            time.sleep(0.02)
            return {i: [i, "t", 2000, "c", 0] for i in ids}

    class Vec:
        PUBLIC = ("top",)

        def top(self, q, k, years=None):
            time.sleep(0.02)
            return [2, 1]

    class Graph:
        pass

    for n in cmp_.Records.PUBLIC:
        if not hasattr(Rec, n):
            setattr(Rec, n, slow)
    e.rec, e.vec, e.graph = Rec(), Vec(), Graph()
    for n in cmp_.CypherGraph.PUBLIC:
        setattr(Graph, n, slow)
    e._wire()
    e.cm01({"q": [0.0]})
    once = (e.clock.total, e.clock.inside)
    with e.unclocked():
        e.cm01({"q": [0.0]})
    assert once[0] >= 0.04 and (e.clock.total, e.clock.inside) == once and e.clock.muted == 0
    e.cm01({"q": [0.0]})
    assert e.clock.total > once[0]
    import cross_model_cells as cc

    src = open(cc.__file__, encoding="utf-8").read()
    assert src.count("with quiet():") == 2


def test_both_composed_stacks_get_the_strict_cm06_check_cell_and_the_stack_footprint_is_never_sqlite_only(tmp_path):
    import cross_model_cells as cc
    import cross_model_composed as cmp_

    scale = sorted(cc.CHECK_SCALES)[0]
    assert all(cc.check_cell_applies(b, scale) for b in cc.COMPOSED) and not cc.check_cell_applies("neo4j", "nope")
    f = tmp_path / "r.sqlite"
    f.write_bytes(b"x" * 10)
    e = cmp_.CmComposedServed.__new__(cmp_.CmComposedServed)
    data = tmp_path / "data"
    data.mkdir()
    (data / "x").write_bytes(b"y" * 100)
    assert e.stack_bytes(str(f), str(data)) == 10 + data.stat().st_size + 100
    assert e.stack_bytes(str(f), str(tmp_path / "missing")) is None


def test_the_cross_model_lane_has_the_native_builds_of_arcadedb():
    """#794: the pass runs ArcadeDB in four versions; the lane had the two JVM builds only. The native builds are the same classes on the `arcadedb` wheel and the `-native` image."""
    import arcadedb_build as ab

    reg = ce.ENGINES
    for name, build, form in (
        ("arcadedb_embedded_native", "native", "embedded"),
        ("arcadedb_server_native", "native", "server"),
        ("arcadedb_embedded", "jvm", "embedded"),
        ("arcadedb_server", "jvm", "server"),
    ):
        assert reg[name].ARCADEDB_BUILD == build and reg[name].FORM == form, name
    assert ab.wheel_dep("native") in reg["arcadedb_embedded_native"].EXTRA_DEPS
    assert ab.wheel_dep("jvm") not in reg["arcadedb_embedded_native"].EXTRA_DEPS
    assert reg["arcadedb_server_native"].IMAGE == ab.image("native")


# ---------------------------------------------------------------- the search effort (mmdbbench#335)

import cross_model_effort as eff  # noqa: E402
from vector_lane import index_settings  # noqa: E402


class _Ladder(eff.EffortMixin):
    """An engine stand-in whose answer is the exact top-10 with `lost(effort)` of its ids replaced by absent ones, so recall depends on the effort and never on a time."""

    EFFORT_KNOB = "ef"
    EFFORT_OPS = ("CM01", "CM02")

    def __init__(self, golden, params, lost, ladder):
        self.golden, self.params, self.lost, self.ladder, self.calls = golden, params, lost, ladder, []

    def effort_ladder(self):
        return self.ladder

    def _read_effort(self):
        return self.effort

    def cm01(self, b):
        i = self.params["CM01"].index(b)
        ex = list(self.golden["CM01"][i]["exact"])
        n = self.lost(self.effort, i)
        self.calls.append((self.effort, i))
        return {"seeds": ex[: len(ex) - n] + [-(k + 1) for k in range(n)], "rows": []}


def _many_bindings(params, golden, n=20):
    return (
        {**params, "CM01": [{**params["CM01"][0], "n": k} for k in range(n)]},
        {**golden, "CM01": [golden["CM01"][0]] * n},
    )


def test_the_ladder_picks_the_smallest_effort_whose_mean_reaches_the_floor(prepared):
    params, golden, _ = prepared
    params, golden = _many_bindings(params, golden)
    # binding 0 loses one of ten until 400, the rest until 100: the mean reaches 0.95 at 100 although the worst binding does not until 400
    e = _Ladder(
        golden,
        params,
        lambda ef, i: (1 if ef < 400 else 0) if i == 0 else (1 if ef < 100 else 0),
        [50, 100, 200, 400, 800],
    )
    rec = eff.choose(e, "CM01", "cm01", params, golden)
    assert (
        rec["chosen"] == 100 and rec["reached"] and rec["readback"] == 100 and e.effort == 100 and rec["rule"] == "mean"
    )
    assert [s["value"] for s in rec["steps"]] == [50, 100]  # stops at the first rung whose mean reaches the floor
    assert [round(s["recall_mean"], 3) for s in rec["steps"]] == [0.9, 0.995]
    assert [s["recall_min"] for s in rec["steps"]] == [0.9, 0.9]  # the worst binding is kept in every step
    assert rec["chosen_recall_mean"] == rec["steps"][-1]["recall_mean"] and rec["chosen_recall_min"] == 0.9
    assert all(s["bindings"] == len(params["CM01"]) for s in rec["steps"])


def test_a_step_that_raises_is_recorded_as_an_error_not_a_recall(prepared):
    params, golden, _ = prepared
    e = _Ladder(golden, params, lambda ef, i: 0, [50])
    rec = eff.choose(e, "CM03", "cm03", params, golden)  # the stand-in has no cm03
    assert rec["mode"] == "error" and "cm03" in rec["error"] and eff.apply(e, rec) is None


def test_cm07_chooses_its_effort_on_its_own_bindings_and_an_exact_engine_skips_the_ladder(prepared):
    params, golden, _ = prepared

    class OwnBindings(_Ladder):
        FORMS = {}

        def cm01(self, b):
            own = params["CM07"].index(b)
            ex = list(golden["CM07"][own]["exact"])
            return {"seeds": ex if self.effort >= 200 else [-1, *ex[1:]], "rows": []}

    e = OwnBindings(golden, params, None, [50, 200, 400])
    f = {"CM01": {"effort": {"mode": "ladder", "knob": "ef", "chosen": 50, "reached": True}}}
    r = eff.qualify_effort(e, "CM07", f, params, golden)
    assert r["mode"] == "ladder" and r["chosen"] == r["readback"] == e.effort == 200 and r["reached"]
    assert [s["bindings"] for s in r["steps"]] == [len(params["CM07"])] * 2
    assert eff.qualify_effort(e, "CM06", f, params, golden) is None  # no vector step
    for name, mode, word in (("sqlite", "exact", "exact"), ("neo4j", "no_knob", "approximate")):
        cls = ce.ENGINES[name]
        r = eff.qualify_effort(object.__new__(cls), "CM01", {}, params, golden)
        assert r["mode"] == mode and word in r["note"] and eff.apply(object.__new__(cls), r) is None
    hdb = object.__new__(ce.ENGINES["humemdb"])
    assert "ORDER BY distance LIMIT" in hdb.top_sql(True) and "r.year BETWEEN" in hdb.top_sql(True)
    hdb.cm01 = lambda b, filt: {"seeds": [hdb.top_sql(filt)]}
    assert "ORDER BY s DESC, v.id ASC" in hdb.cm02_exact({})["seeds"][0]  # two sort keys: no index answers it
    assert not hdb._exact and hdb.CM02_EXACT == "cm02_exact"


def test_the_ladder_rungs_are_the_dense_lanes_beam_values_continued_upward():
    import dense_beam

    assert set(dense_beam.ef_values()) <= set(eff.ef_ladder())
    assert eff.ef_ladder(40, cap=1000) == [
        40,
        50,
        100,
        200,
        400,
        800,
        1000,
    ]  # pgvector: its maximum is the last rung, no value above
    assert eff.ef_ladder()[-1] == max(eff.EXTRA_RUNGS)
    assert eff.nprobe_ladder(60, 4000) == [30, 60, 120, 240, 4000]


def _bare(cls):
    e = object.__new__(cls)
    e.effort = None
    return e


def test_every_approximate_engine_sends_the_chosen_effort_and_reads_it_back():
    import cross_model_composed as comp
    import cross_model_engine_mongodb as mg
    import cross_model_ladybug as lb

    for cls, pat in (
        (ce.CmArango, r"nProbe: {v}\b"),
        (ce.CmSurreal, r"<\|10,{v}\|>"),
        (ce.CmArcadeEmbedded, r"efSearch: {v}\b"),
        (ce.CmArcadeServer, r"efSearch: {v}\b"),
        (lb.CmLadybug, r"efs := {v}\b"),
    ):
        e = _bare(cls)
        want = {"CM01", "CM03", "CM04", "CM12"}
        if cls in (ce.CmArango, ce.CmSurreal, ce.CmArcadeEmbedded, ce.CmArcadeServer, lb.CmLadybug):
            want = want | {"CM02"}  # the documented filtered index form, exact fallback (#883)
        assert e.EFFORT_KNOB and set(e.EFFORT_OPS) == want, cls
        assert e.set_effort(300) == 300 and e.effort == 300, cls
        text = {
            ce.CmArango: lambda: e.top(),
            ce.CmSurreal: lambda: e._top(),
            ce.CmArcadeEmbedded: lambda: e.top(),
            ce.CmArcadeServer: lambda: e.top(),
            lb.CmLadybug: lambda: e.search(),
        }[cls]()
        assert re.search(pat.format(v=300), text), (cls, text)
    e = _bare(ce.CmArcadeEmbedded)
    e.set_effort(50)
    assert (
        "efSearch: 50" in e.SEEDS and "efSearch: 50" in e._vn()
    )  # CM03, CM04 and CM07 share the one statement builder
    m = _bare(mg.CmMongo)
    assert m.set_effort(1600) == 1600 and m._vs({"q": [0.0]})["$vectorSearch"]["numCandidates"] == 1600
    assert (
        m._vs({"q": [0.0], "year": [1, 2]}, exact=True, filt=True)["$vectorSearch"]["exact"] is True
    )  # the exact form of CM02 is the fallback
    assert max(m.effort_ladder()) == 10000
    assert comp.CmComposed.EFFORT_KNOB and set(comp.CmComposed.EFFORT_OPS) == {"CM01", "CM02", "CM03", "CM04", "CM12"}


def test_a_non_ladder_statement_is_unchanged_until_an_effort_is_set():
    assert "nProbe" not in _bare(ce.CmArango).top() and "efSearch" not in _bare(ce.CmArcadeEmbedded).top()
    assert "<|10,40|>" in _bare(ce.CmSurreal)._top()


def test_pgvector_sets_reads_back_and_expects_the_chosen_ef_search_and_keeps_strict_order():
    class Cx:
        def __init__(self):
            self.guc = {"hnsw.ef_search": "40", "hnsw.max_scan_tuples": "20000", "hnsw.iterative_scan": "strict_order"}
            self.sql = []

        def execute(self, sql, *a):
            self.sql.append(sql)
            if sql.startswith("SET hnsw.ef_search = "):
                self.guc["hnsw.ef_search"] = sql.rsplit(" ", 1)[1]
            if sql.startswith("SHOW "):
                return type("R", (), {"fetchone": lambda s, v=self.guc[sql[5:]]: (v,)})()
            return type("R", (), {"fetchone": lambda s: ("x",)})()

    e = _bare(ce.CmPostgres)
    e.cx = Cx()
    e.mem_gb, e.durability = 6, "bounded"
    assert e.effort_ladder() == [40, 50, 100, 200, 400, 800, 1000]
    assert e.set_effort(400) == 400 and "SET hnsw.ef_search = 400" in e.cx.sql
    assert e.expected_settings()["hnsw.ef_search"] == "400"
    assert (
        e.expected_settings()["hnsw.iterative_scan"] == "strict_order"
        and e.expected_settings()["hnsw.max_scan_tuples"] == "20000"
    )
    assert "SET hnsw.iterative_scan = strict_order" in open(os.path.join(CM, "cross_model_engines.py")).read()
    assert set(e.EFFORT_OPS) == {"CM01", "CM02", "CM03", "CM04", "CM12"}  # the filtered cell searches the index as well


def test_a_timed_cell_applies_the_recorded_effort_and_the_row_carries_the_choice(prepared):
    params, golden, _ = prepared
    e = _Ladder(golden, params, lambda ef, i: 0, [50])
    rec = {"mode": "ladder", "knob": "ef", "chosen": 400, "steps": [{"value": 400, "recall_min": 1.0}], "reached": True}
    rec["index_settings"] = index_settings.TAG
    assert eff.apply(e, rec) == 400 and e.effort == 400
    src = open(os.path.join(CM, "cross_model_cells.py")).read()
    assert 'row["effort"]' in src and "ceff.apply(eng" in src
    assert (
        "dense_beam" in open(os.path.join(CM, "cross_model_effort.py")).read()
    )  # one method for the beam: the dense lane's values


def test_a_form_file_without_an_effort_record_is_qualified_again_and_not_timed():
    class E(eff.EffortMixin):
        EFFORT_KNOB = "ef"
        EFFORT_OPS = ("CM01",)

    assert eff.needs_effort(E(), "CM01") and eff.needs_effort(E(), "CM07") and not eff.needs_effort(E(), "CM06")
    assert not eff.needs_effort(object.__new__(ce.CmSQLite), "CM01")
    cli = open(os.path.join(CM, "cross_model_cli.py")).read()
    assert '"effort" in forms[op]' in cli and 'cur_effort[0].get("mode") == "ladder"' in cli
    assert "needs_effort(eng, op)" in open(os.path.join(CM, "cross_model_cells.py")).read()


# ---------------------------------------------------------------- the verdict of a recorded qualify under the mean rule (mmdbbench#837)

import json as _json  # noqa: E402

import cross_model_verdict as cv  # noqa: E402


def _steps(*rows):
    return [{"value": v, "recall_min": lo, "recall_mean": mean, "bindings": 20} for v, lo, mean in rows]


def test_the_verdict_script_reads_the_recorded_steps_under_the_mean(tmp_path, capsys):
    # the first rule stopped at the first rung whose MINIMUM reached 0.95, so the smaller rung with a good mean is in the steps
    forms = {
        "CM01": {
            "form": "one",
            "outcome": "answered",
            "effort": {
                "mode": "ladder",
                "knob": "ef",
                "chosen": 400,
                "reached": True,
                "steps": _steps((40, 0.5, 0.8), (100, 0.8, 0.96), (200, 0.9, 0.99), (400, 1.0, 1.0)),
            },
        },
        "CM02": {
            "form": "one",
            "outcome": "wrong",
            "effort": {
                "mode": "ladder",
                "knob": "ef",
                "chosen": 1000,
                "reached": False,
                "steps": _steps((100, 0.5, 0.9), (1000, 0.8, 0.94)),
            },
        },
        "CM06": {"form": "one", "outcome": "answered"},
    }
    f = tmp_path / "forms_pg.json"
    f.write_text(_json.dumps(forms))
    rows = {r["op"]: r for r in cv.verdict_rows(_json.load(open(f)), data.RECALL_FLOOR)}
    assert rows["CM01"]["effort"] == 100 and rows["CM01"]["verdict"] == "answered" and rows["CM01"]["worst"] == 0.8
    assert rows["CM01"]["was"] == {"effort": 400, "reached": True}
    assert rows["CM02"]["verdict"] == "not reached" and rows["CM02"]["effort"] == 1000 and rows["CM02"]["mean"] == 0.94
    assert rows["CM06"]["verdict"] == "no vector step"
    assert cv.main([str(f)]) == 0
    out = capsys.readouterr().out
    assert "CM01  100  0.960" in out and "not reached" in out


def test_a_form_check_that_failed_on_recall_alone_is_flagged_for_a_new_form_check():
    rec = {"outcome": "wrong", "tried": [{"form": "cm01", "status": "wrong", "note": "recall 0.90 is under 0.95"}]}
    assert cv.verdict("CM01", {**rec, "effort": {"mode": "ladder", "steps": _steps((100, 0.9, 0.99))}}, 0.95)[
        "form_check"
    ]


def test_plain_prepare_recovers_an_interrupted_first_write(root, tmp_path, lanes):
    params = tmp_path / "params.json"
    params.write_text('{"CM01": [')
    argv = ["prepare", "--data-root", root, "--work", str(tmp_path)]
    assert cross_model_cli.main(argv) == 0
    assert "CM01" in json.loads(params.read_text())
    params.write_text("")
    with pytest.raises(SystemExit, match="damaged parameters"):
        cross_model_cli.main(argv)


def test_disjoint_tuning_uses_only_tuning_vectors_and_rejects_stale_forms(root, tmp_path, lanes):
    cli = cross_model_cli
    argv = ["prepare", "--data-root", root, "--work", str(tmp_path), "--disjoint-tuning"]
    assert cli.main(argv) == 0
    with pytest.raises(SystemExit, match="existing disjoint tuning split"):
        cli.main(argv[:-1])
    score, answers = cli.prepared(tmp_path)
    tune, truth = cli.prepared(tmp_path, qualify=True)
    old, old_answers = data.draw_params(root, "micro")
    assert answers == old_answers
    assert all(score[key] == value for key, value in old.items())
    assert tune["CM08"] == score["CM08"]
    assert [b["year"] for b in tune["CM02"]] == [b["year"] for b in score["CM02"]]
    scored = {tuple(b["q"]) for op in cli.ceff.VECTOR_OPS for b in score[op]}
    tuned = {tuple(b["q"]) for op in cli.ceff.VECTOR_OPS for b in tune[op]}
    assert len(scored) == len(tuned) == 18 and scored.isdisjoint(tuned)
    corpus = data.Corpus(root)
    for op in cli.ceff.VECTOR_OPS:
        for b, g in zip(tune[op], truth[op], strict=True):
            assert g["exact"] == corpus.topk(b["q"], data.op_k(op), b.get("year"))
    path = tmp_path / "forms_sqlite.json"
    forms = {"CM01": {"method": "cm01"}, "_index_settings": cli.FORMS_SETTINGS}
    path.write_text(json.dumps(forms))
    with pytest.raises(SystemExit, match="different tuning split"):
        cli.read_forms(path, score["split_sha256"])
    with pytest.raises(SystemExit, match="different tuning split"):
        cli.cmd_plan(argparse.Namespace(work=tmp_path, backends="sqlite"))
    forms["_split_sha256"] = {"sha256": score["split_sha256"]}
    path.write_text(json.dumps(forms))
    assert cli.read_forms(path, score["split_sha256"]) == forms
    with pytest.raises(SystemExit, match="different tuning split"):
        cli.read_forms(path, None)
    with pytest.raises(SystemExit, match="fresh work"):
        cli.main(argv)
    params = cli.read_json(tmp_path / "params.json")
    params["tuning"]["CM01"][0]["q"] = score["CM01"][0]["q"]
    (tmp_path / "params.json").write_text(json.dumps(params))
    with pytest.raises(SystemExit, match="invalid cross-model tuning split"):
        cli.prepared(tmp_path)


@pytest.mark.parametrize("disjoint", [False, True])
def test_the_check_has_a_process_for_each_write_operation_and_removes_only_its_own_copies(
    tmp_path, root, lanes, monkeypatch, disjoint
):
    """A database in the process keeps the memory of a closed copy (embedded SurrealDB: 6 GB each), so five open databases in one check passed the 24 GB of a cell."""
    a = types.SimpleNamespace(
        work=str(tmp_path / "work"), backend="sqlite", data_root=root, cpus="0", mem_gb=1, durability=bc.BOUNDED
    )
    a.disjoint_tuning = disjoint
    assert cross_model_cli.cmd_prepare(a) == 0
    store = os.path.join(a.work, "store", "sqlite")
    ce.CmSQLite(cpus="0", mem_gb=1, durability=bc.BOUNDED).load(root, store)
    with open(os.path.join(store, "load.json"), "w") as f:  # as the `load` step writes it
        json.dump({"index_settings": index_settings.TAG}, f)
    beside = tmp_path / "work" / "run" / "another_engine"  # its check runs at the same time in the same work folder
    beside.mkdir(parents=True)
    opened = tmp_path / "opened"

    class Noted(ce.CmSQLite):
        def open(self, store, run_dir, writable):
            with open(opened, "a") as f:
                f.write(f"{os.getpid()} {writable} {os.path.basename(run_dir)}\n")
            super().open(store, run_dir, writable)

    armed = core.arm_query

    def arm_query(op, *args, **kw):
        assert op not in cc.OPS or grader_of[0]._corpus is not None, f"{op} would read the corpus under its deadline"
        return armed(op, *args, **kw)

    grader_of, init = [None], cc.Grader.__init__

    def noted_grader(self, *args, **kw):
        init(self, *args, **kw)
        grader_of[0] = grader_of[0] or self

    monkeypatch.setattr(cc.Grader, "__init__", noted_grader)
    monkeypatch.setattr(core, "arm_query", arm_query)
    monkeypatch.setitem(cross_model_cli.ENGINES, "sqlite", Noted)
    monkeypatch.setattr(cross_model_cli, "durability_record", lambda a: ({}, True))
    assert cross_model_cli.cmd_qualify(a) == 0
    with open(os.path.join(a.work, "forms_sqlite.json")) as f:
        forms = json.load(f)
    assert all(isinstance(entry, dict) for entry in forms.values())
    if disjoint:
        params, _ = cross_model_cli.prepared(a.work)
        assert forms["_split_sha256"] == {"sha256": params["split_sha256"]}
    assert {op: forms[op]["outcome"] for op in cc.OPS + [cc.TRIAL]} == dict.fromkeys(cc.OPS + [cc.TRIAL], "answered")
    writers = [line.split() for line in opened.read_text().splitlines() if " True " in line]
    assert len(writers) == len(cc.WRITES) + 1 == len({pid for pid, *_ in writers})  # CM10 is the last one
    assert beside.exists() and not (beside.parent / "sqlite").exists()
