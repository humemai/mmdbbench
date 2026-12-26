"""The graph lane after humemai/mmdbbench#883: memory floor of a served engine, server memory on the row, the texts of the cells, the two arms of the ArcadeDB view, the point
cells' warm-up and bindings, the three bindings of `qualify`. Nothing here starts a server: the real engines are in the smoke of the pull request."""

import json
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
GL = os.path.join(HERE, "graph_lanes")
for p_ in (HERE, GL, os.path.join(HERE, "table_lanes")):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import graph_cells as gc  # noqa: E402
import graph_data as data  # noqa: E402
import graph_engine_arcadedb as ga  # noqa: E402
import graph_engine_bolt as bolt  # noqa: E402
import graph_engine_embedded as lb  # noqa: E402
import graph_engine_surrealdb as sd  # noqa: E402
import graph_engines as ge  # noqa: E402
import graph_options as options  # noqa: E402
import table_driver as driver  # noqa: E402
import vendor_memory  # noqa: E402


# ---------------------------------------------------------------- the memory floor of an engine whose own settings need a minimum


def test_neo4j_never_gets_a_container_below_its_heap_and_page_cache():
    eng = bolt.GraphNeo4j(mem_gb=24)
    floor = eng.memory_floor_mb()
    assert floor == (8 + 10) * 1024 + vendor_memory.NEO4J_NATIVE_MIB
    # the first calibration limit (8 GiB + 1 GiB margin), a learned limit (1.2 x a peak + margin) and the cap itself
    assert eng.container_memory("9216m") == f"{floor}m"
    assert eng.container_memory("4000m") == f"{floor}m"
    assert eng.container_memory("24576m") == "24576m"
    assert eng.container_memory("24g") == "24576m"


def test_the_floor_never_passes_the_cap_and_an_engine_without_one_keeps_its_limit():
    small = bolt.GraphNeo4j(mem_gb=2)  # 921m + 512m + 1 GiB is more than the 2 GiB cap: the cap is the most it can get
    assert small.container_memory("1g") == "2048m"
    for cls in (ge.ENGINES["arangodb"], ge.ENGINES["arcadedb_server"], ge.ENGINES["surrealdb_server"]):
        assert cls(mem_gb=24).memory_floor_mb() is None
        assert cls(mem_gb=24).container_memory("9216m") == "9216m"


def test_the_rule_asks_the_engine_class_so_that_any_engine_can_state_a_floor():
    class Eng:
        def memory_floor_mb(self):
            return 5000

    assert vendor_memory.container_memory(Eng(), "1000m", 8192) == "5000m"
    assert vendor_memory.container_memory(Eng(), "1000m", 3000) == "3000m"
    assert vendor_memory.container_memory(object(), "1000m", 8192) == "1000m"


def test_neo4j_start_error_about_memory_counts_as_needing_the_cap():
    err = "neo4j did not start: ... ERROR Invalid memory configuration - exceeds physical memory. Check the heap and page cache"
    assert vendor_memory.is_memory_start_error(err)
    assert driver.breached_cap({"valid": False, "invalid_reason": "errored", "error": err})
    assert not driver.breached_cap({"valid": False, "invalid_reason": "errored", "error": "connection refused"})


# ---------------------------------------------------------------- server memory on the row, and no limit learned without it


@pytest.mark.parametrize("name", ["arangodb", "arcadedb_server", "arcadedb_server_native", "neo4j", "mongodb"])
def test_a_served_graph_engine_reports_its_container(name, monkeypatch):
    cls = ge.ENGINES[name]
    seen = []

    def fake(self):
        seen.append(self.cname)
        return {"server_mem_peak_mib": 1234.0, "server_oom_killed": False}

    monkeypatch.setattr(ge.tl.PostgresEngine, "run_stats", fake)
    eng = cls(mem_gb=2)
    eng.cname = "c1"
    monkeypatch.setattr(cls, "durability_fields", lambda self: {})
    out = eng.run_stats()
    assert out["server_mem_peak_mib"] == 1234.0 and out["server_oom_killed"] is False and seen == ["c1"]


def test_an_in_process_engine_has_no_server_figures():
    eng = ge.ENGINES["ladybugdb"](mem_gb=2)
    assert "server_mem_peak_mib" not in eng.run_stats()


def test_a_served_run_without_a_server_peak_teaches_no_limit():
    served = {"engine_class": "served", "cgroup_peak_mib": 90.0}
    assert driver.run_peak_mib(served) is None
    assert driver.run_peak_mib(dict(served, server_mem_peak_mib=11000.0)) == 11090.0
    assert driver.run_peak_mib({"engine_class": "in-process", "cgroup_peak_mib": 90.0}) == 90.0


# ---------------------------------------------------------------- the texts of the cells


def test_surrealdb_g02_reads_three_levels_and_no_fourth():
    assert "$l4" not in sd.SQL["G02"] and "$l3" in sd.SQL["G02"]
    assert sd.SQL["G04"].count("LET $l") == 4 and "$l4" in sd.SQL["G04"]


def test_surrealdb_g08_follows_the_edges_of_the_message():
    for text in (sd.SQL["G08"], sd.SQL_ALT["sql_split"]["G08"]):
        assert "$parent.in->has_tag" in text and "message = $parent.message" not in text


def test_surrealdb_embedded_uses_the_native_shortest_path_like_the_server():
    emb, srv = ge.ENGINES["surrealdb_embedded"], ge.ENGINES["surrealdb_server"]
    assert emb.FORMS["G03"] == srv.FORMS["G03"] == ["native", "bfs"]
    assert "native" not in vars(emb) and emb.native is srv.native


def test_ladybugdb_hop_patterns_do_not_list_every_walk():
    for q in ("G02", "G04"):
        assert "SHORTEST 1.." in lb.CYPHER_LB[q], q
    assert "SHORTEST" in lb.CYPHER_LB["G03"]


def test_neo4j_g02_lets_the_planner_prune():
    assert "min(length(path))" in bolt.CYPHER["G02"] and "size(relationships" not in bolt.CYPHER["G02"]


# ---------------------------------------------------------------- ArcadeDB: two arms, never a label without the state


def test_both_arms_are_cells_of_their_own():
    for name, arm in [
        ("arcadedb_embedded", "on"),
        ("arcadedb_server", "on"),
        ("arcadedb_embedded_native", "on"),
        ("arcadedb_server_native", "on"),
        ("arcadedb_embedded_nogav", "off"),
        ("arcadedb_server_nogav", "off"),
        ("arcadedb_embedded_native_nogav", "off"),
        ("arcadedb_server_native_nogav", "off"),
    ]:
        cls = ge.ENGINES[name]
        assert cls.ARM == arm, name
        assert options.arm_row(cls.ANALYTICS_KEY or cls.name, cls.ARM)["arm"] == arm
    assert ge.ENGINES["arcadedb_embedded_nogav"].ARCADEDB_BUILD == "jvm"
    assert ge.ENGINES["arcadedb_server_native_nogav"].ARCADEDB_BUILD == "native"


class _Views:
    """An engine class with the view table of the database replaced by a list."""

    def __init__(self, cls, rows):
        self.eng = object.__new__(cls)
        self.eng.name = cls.name
        self.rows = rows
        self.eng.views = lambda: self.rows


def test_an_on_row_needs_a_view_in_state_ready():
    ready = [{"name": ga.GAV_NAME, "status": "READY"}]
    assert _Views(ge.ENGINES["arcadedb_embedded"], ready).eng.analytics_arm() == {
        "option": "Graph Analytical View",
        "arm": "on",
    }
    for rows in ([], [{"name": ga.GAV_NAME, "status": "BUILDING"}]):
        with pytest.raises(RuntimeError, match="`on` arm"):
            _Views(ge.ENGINES["arcadedb_embedded"], rows).eng.analytics_arm()


def test_an_off_row_needs_a_database_without_a_view():
    cls = ge.ENGINES["arcadedb_embedded_nogav"]
    assert _Views(cls, []).eng.analytics_arm()["arm"] == "off"
    with pytest.raises(RuntimeError, match="`off` arm"):
        _Views(cls, [{"name": "x", "status": "READY"}]).eng.analytics_arm()


def test_the_view_is_built_and_waited_for_and_priced(monkeypatch):
    eng = object.__new__(ge.ENGINES["arcadedb_embedded"])
    states = iter(["BUILDING", "BUILDING", "READY"])
    sent = []
    eng.command = lambda lang, text: sent.append((lang, text))

    def views():
        return [
            {
                "name": ga.GAV_NAME,
                "status": next(states),
                "vertexTypes": ["Person", "Message", "Tag"],
                "edgeTypes": ["KNOWS", "HAS_CREATOR", "HAS_TAG"],
                "buildDurationMs": 1714,
                "memoryUsageBytes": 5016940,
                "nodeCount": 20040,
                "edgeCount": 189113,
            }
        ]

    eng.views = views
    monkeypatch.setattr(ga.time, "sleep", lambda s: None)
    eng.build_view()
    assert sent == [("sql", ga.GAV_DDL)] and "UPDATE MODE OFF" in ga.GAV_DDL
    assert (
        eng.gav["gav_status"] == "READY" and eng.gav["gav_memory_bytes"] == 5016940 and eng.gav["gav_build_ms"] == 1714
    )
    assert eng.analytics_stats()["gav_edges"] == 189113


def test_a_view_that_covers_less_than_asked_is_refused(monkeypatch):
    eng = object.__new__(ge.ENGINES["arcadedb_embedded"])
    eng.command = lambda lang, text: None
    eng.views = lambda: [{"name": ga.GAV_NAME, "status": "READY", "vertexTypes": ["Person"], "edgeTypes": ["KNOWS"]}]
    with pytest.raises(RuntimeError, match="not every type"):
        eng.build_view()


def test_the_off_arm_reports_no_view():
    assert object.__new__(ge.ENGINES["arcadedb_embedded_nogav"]).analytics_stats() == {"gav_status": "none"}


def test_the_arcadedb_server_keeps_one_http_session(monkeypatch):
    import lean_http

    made = []

    class Sess(lean_http.LeanSession):
        def __init__(self):
            super().__init__()
            made.append(self)

        def post(self, url, **kw):
            class R:
                status_code = 200

                def json(self):
                    return {"result": []}

            return R()

    monkeypatch.setattr(lean_http, "LeanSession", Sess)
    eng = object.__new__(ge.ENGINES["arcadedb_server"])
    eng.url = "http://x"
    for _ in range(3):
        eng._post("/p", {})
    assert len(made) == 1 and made[0].auth == (ga.USER, ga.PASSWORD)


# ---------------------------------------------------------------- the point cells: distinct bindings, a warm-up, a time budget, every answer checked


@pytest.fixture(scope="module")
def tables(tmp_path_factory):
    r = str(tmp_path_factory.mktemp("g882"))
    data.generate(r, "small")
    return data.read_tables(r)


def test_the_point_cells_have_distinct_bindings_and_a_warm_up(tables):
    params, golden = data.draw_params(tables, "small")
    for q in ("G01", "G02", "G03", "G04", "G05"):
        binds = [tuple(b) for b in params[q]]
        assert len(binds) == len(set(binds)) == data.PROFILES["small"]["K"] + data.PROFILES["small"]["WARM"], q
        assert len(golden[q]) == len(binds) and params["warm"][q] == data.PROFILES["small"]["WARM"]
    for q in ("G06", "G07", "G08", "G09"):
        assert params[q] == [[]] and params["warm"][q] == 0
    # the table lanes' point queries: 1,000 timed, 10 percent more untimed
    assert data.PROFILES["small"]["K"] == 1000 and data.PROFILES["small"]["WARM"] == 100


def test_every_profile_gives_qualify_its_three_bindings():
    for name, p in data.PROFILES.items():
        assert p["K"] >= data.QUALIFY_BINDINGS, name


class FakeEngine:
    """An engine that answers from the golden table, with a chosen wrong answer and a clock the test moves."""

    klass = "in-process"

    def __init__(self, golden, wrong=None, step=0.0, clock=None):
        self.golden, self.wrong, self.step, self.clock = golden, wrong or set(), step, clock
        self.calls = []

    def FORMS(self):
        return {}

    def form(self, q, b):
        self.calls.append(tuple(b))
        if self.clock is not None:
            self.clock.t += self.step
        i = self.index[q][tuple(b)]
        rows = [tuple(r) for r in self.golden[q][i]]
        if (q, i) in self.wrong:
            rows = [tuple(v + 1 for v in r) for r in rows]
        return rows


class Clock:
    t = 0.0

    def __call__(self):
        return self.t


def _engine(params, golden, **kw):
    e = FakeEngine(golden, **kw)
    e.index = {q: {tuple(b): i for i, b in enumerate(params[q])} for q in gc.QUERIES}
    return e


def _run(params, golden, q="G01", clock=None, **kw):
    clock = clock or Clock()
    eng = _engine(params, golden, clock=clock, **kw)
    row = {}
    gc.run_point_query(eng, {"workload": q}, "form", params, golden, row, None, clock=clock)
    return eng, row


def test_the_warm_up_is_not_timed_and_every_timed_binding_runs_once(tables, monkeypatch):
    params, golden = data.draw_params(tables, "small")
    monkeypatch.setattr(gc, "call", lambda eng, form, q, b: eng.form(q, b))
    eng, row = _run(params, golden, step=0.001)
    warm, k = data.PROFILES["small"]["WARM"], data.PROFILES["small"]["K"]
    assert len(eng.calls) == warm + k and row["iters"] == row["bindings"] == k and row["warm_ops"] == warm
    assert row["answer_ok"] is True and row["budget_reached"] is False
    assert row["median_ms"] == pytest.approx(1.0, rel=0.05)
    assert len(set(eng.calls)) == warm + k  # no binding twice


def test_a_wrong_answer_in_the_middle_of_the_run_is_not_forgotten(tables, monkeypatch):
    params, golden = data.draw_params(tables, "small")
    monkeypatch.setattr(gc, "call", lambda eng, form, q, b: eng.form(q, b))
    _, row = _run(params, golden, wrong={("G01", 500)})  # neither the first nor the last execution
    assert row["answer_ok"] is False and row["answer_cold_ok"] is True
    _, row = _run(params, golden, wrong={("G01", 3)})  # a warm-up execution
    assert row["answer_ok"] is False


def test_a_slow_engine_stops_at_the_budget_and_the_row_says_how_many_ran(tables, monkeypatch):
    params, golden = data.draw_params(tables, "small")
    monkeypatch.setattr(gc, "call", lambda eng, form, q, b: eng.form(q, b))
    eng, row = _run(params, golden, step=10.0)  # 10 s an execution
    assert row["warm_ops"] == 60  # 600 s of warm-up
    assert row["iters"] == 180 and row["budget_reached"] is True and row["bindings_available"] == 1000
    assert row["cold_ms"] == pytest.approx(10000.0)
    assert gc.WARM_BUDGET_S + gc.TIMED_BUDGET_S < 3600


def test_the_whole_graph_cells_keep_their_scheme_and_check_every_repetition(tables, monkeypatch):
    params, golden = data.draw_params(tables, "small")
    seen = {"n": 0}

    class Eng:
        klass = "in-process"

    def call(eng, form, q, b):
        seen["n"] += 1
        rows = [tuple(r) for r in golden[q][0]]
        return [tuple(v + 1 for v in r) for r in rows] if seen["n"] == 3 else rows  # the second timed execution

    monkeypatch.setattr(gc, "call", call)
    row = {}
    gc.run_query(Eng(), {"workload": "G07"}, "form", params, golden, row, None)
    assert row["iters"] == 3 and row["answer_ok"] is False and row["answer_cold_ok"] is True


# ---------------------------------------------------------------- qualify: three bindings


class _QEng:
    klass = "in-process"
    FORMS = {"G01": ["a", "b"]}

    def __init__(self, bad_form, bad_at):
        self.bad_form, self.bad_at, self.n = bad_form, bad_at, {}

    def _ans(self, form, b):
        k = self.n[form] = self.n.get(form, 0) + 1
        rows = [(int(b[0]),)]
        return [(int(b[0]) + 1,)] if form == self.bad_form and k == self.bad_at else rows

    def a(self, q, b):
        return self._ans("a", b)

    def b(self, q, b):
        return self._ans("b", b)


def test_qualify_checks_three_bindings_and_a_late_wrong_answer_rejects_the_form():
    params = {"G01": [[1], [2], [3], [4]]}
    golden = {"G01": [[[1]], [[2]], [[3]], [[4]]]}
    eng = _QEng("a", 3)  # right on the first two, wrong on the third
    f = gc.qualify_query(eng, "G01", params, golden, lambda e: "error")
    assert f["form"] == "b" and f["outcome"] == "rewrite" and [t["status"] for t in f["tried"]] == ["wrong", "ok"]
    assert eng.n == {"a": 3, "b": 3}  # three bindings each, not the first only
    eng = _QEng(None, 0)
    assert gc.qualify_query(eng, "G01", params, golden, lambda e: "error")["outcome"] == "answered" and eng.n == {
        "a": 3
    }


def test_a_cell_with_one_binding_is_checked_on_it():
    eng = _QEng(None, 0)
    f = gc.qualify_query(eng, "G01", {"G01": [[1]]}, {"G01": [[[1]]]}, lambda e: "error")
    assert f["outcome"] == "answered" and eng.n == {"a": 1}


# ---------------------------------------------------------------- the amendment is in the registration


def test_the_registration_says_what_changed():
    text = open(os.path.join(GL, "PREREG-graph-lanes.md"), encoding="utf-8").read()
    amend = text.split("## Amendment of 2026-12-22: what a cell runs")[1]
    for word in (
        "warm-up",
        "1,000",
        "3,600",
        "`_nogav`",
        "container_start_s",
        "container_memory",
        "first statement or row",
    ):
        assert word in amend, word
    assert json.dumps(options.OPTIONS["arcadedb_embedded"]["arms"]) == '["on", "off"]'


def test_only_the_graph_lanes_registered_classes_ask_for_the_view():
    # another lane that reuses the base (cross_model, text_search) gets no view: its Paper graph made the build FAIL (#883)
    assert ga.GraphArcadeEmbedded.ARM == "off" and ga.GraphArcadeServer.ARM == "off"
    on = {"arcadedb_embedded", "arcadedb_server", "arcadedb_embedded_native", "arcadedb_server_native"}
    for name, cls in ge.ENGINES.items():
        if name.startswith("arcadedb"):
            assert cls.ARM == ("on" if name in on else "off"), name


def test_the_text_lane_neo4j_reuses_the_start_code_with_its_floor():
    sys.path.insert(0, os.path.join(HERE, "text_search_lane"))
    import text_search_engines as tse

    assert hasattr(tse.TextNeo4j, "memory_floor_mb") and not hasattr(tse.TextNeo4j, "container_memory")
