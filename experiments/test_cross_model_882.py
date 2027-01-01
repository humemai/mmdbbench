"""#883 (cross-model part): documented query forms, the CM02 rule (index form first, exact fallback), the Neo4j filtered search, the one-search CM04 of ArcadeDB, the arrow forms
of SurrealDB, the write round trips and the registration text. No docker: texts are read from the classes, the CM02 rule runs on a fake engine."""

import inspect
import json
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
for p_ in (os.path.join(HERE, "cross_model_lane"), os.path.join(HERE, "table_lanes"), HERE):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import cross_model_cells as cc  # noqa: E402
import cross_model_cli  # noqa: E402
import cross_model_data as data  # noqa: E402
import cross_model_effort as ceff  # noqa: E402
import cross_model_engines as ce  # noqa: E402
import table_core as core  # noqa: E402
import table_driver as driver  # noqa: E402


def test_surreal_reopen_requires_index_evidence(tmp_path):
    for engine in (ce.CmSurreal, ce.CmSurrealEmbedded):
        store = tmp_path / "store" / engine.name
        load = store / "load.json"
        cell = {"backend": engine.name}
        assert cross_model_cli.store_of_cell(tmp_path, cell) == str(store)
        store.mkdir(parents=True)
        for stale in (None, [], {}, {"hnsw_settle": None}, {"hnsw_settle": {"settle_index_checks": 0}}):
            load.write_text(json.dumps(stale))
            with pytest.raises(RuntimeError, match="readiness check"):
                engine._check_hnsw_load(store)
            with pytest.raises(core.sq.QueueError, match="readiness check"):
                cross_model_cli.store_of_cell(tmp_path, cell)
        load.write_text(json.dumps({"hnsw_settle": {"settle_index_checks": 1}}))
        assert cross_model_cli.store_of_cell(tmp_path, cell) == str(store)


class _Fake(ceff.EffortMixin):
    """An engine whose filtered index form returns `hit` of the exact ids."""

    FORMS = {"CM02": ["cm02"]}
    CM02_EXACT = "cm02_exact"
    EFFORT_NA = "no setting"
    EFFORT_EXACT = False

    def __init__(self, hit):
        self.hit = hit

    def cm02(self, b):
        return {"seeds": list(range(10))[: self.hit]}

    def cm02_exact(self, b):
        return {"seeds": list(range(10))}


def _golden(n=3):
    return {"CM02": [{"exact": list(range(10))} for _ in range(n)]}


def test_a_knobless_index_form_that_reaches_the_floor_stays():
    rec = ceff.qualify_effort(_Fake(10), "CM02", {}, {"CM02": [{}, {}, {}]}, _golden())
    assert rec["mode"] == "no_knob" and rec["chosen_recall_mean"] == 1.0


def test_a_knobless_index_form_under_the_floor_falls_back_to_exact():
    rec = ceff.qualify_effort(_Fake(5), "CM02", {}, {"CM02": [{}, {}, {}]}, _golden())
    assert rec["mode"] == "exact_fallback" and rec["method"] == "cm02_exact"


def test_neo4j_cm02_is_the_filtered_search_over_an_index_with_the_year():
    src = inspect.getsource(ce.CmNeo4j)
    assert "SEARCH p IN (VECTOR INDEX" in src and "WHERE p.year >= $y0 AND p.year <= $y1" in src
    assert "WITH [p.year]" in src and ce.CmNeo4j.CM02_EXACT == "cm02_exact"
    assert hasattr(ce.CmNeo4j, "cm02_exact")


def test_surrealdb_follows_edges_with_the_arrow_and_never_filters_the_edge_table():
    for cls in (ce.CmSurreal, ce.CmSurrealEmbedded):
        src = inspect.getsource(ce.CmSurreal)
        assert "$rid->cites->records" in src
        assert "FROM cites WHERE" not in src and "WHERE in =" not in src and "WHERE in IN" not in src
    assert "CM02" in ce.CmSurreal.EFFORT_OPS and ce.CmSurreal.CM02_EXACT == "cm02_exact"


def test_arcadedb_cm04_searches_once():
    src = inspect.getsource(ce.CmArcadeMixin.cm04)
    assert "STRATEGY BREADTH_FIRST" in src and ":seeds" in src
    assert src.count("self.top()") == 1 and "vectorNeighbors" not in src  # one search; the traversal takes its ids


def test_arangodb_and_postgresql_try_the_index_form_first_for_cm02():
    assert "CM02" in ce.CmArango.EFFORT_OPS and ce.CmArango.CM02_EXACT == "cm02_exact"
    assert "CM02" in ce.CmPostgres.EFFORT_OPS and ce.CmPostgres.CM02_EXACT == "cm02_exact"
    a = object.__new__(ce.CmArango)
    a.effort = 7
    text = a.TOP_FILTERED
    assert text.index("FILTER") < text.index("APPROX_NEAR_L2") and "nProbe: 7" in text


def test_qdrant_filters_inside_the_search():
    import cross_model_composed as comp

    src = inspect.getsource(comp)
    assert "def search_params(self, years, exact=False)" in src or "exact=False" in src
    assert comp.CLASSES and "CM02" in comp.CLASSES[0].EFFORT_OPS and comp.CLASSES[0].CM02_EXACT == "cm02_exact"


def test_write_rows_say_their_round_trips():
    for cls in (ce.CmBase, ce.CmArango, ce.CmSurreal, ce.CmArcadeMixin, ce.CmNeo4j):
        assert set(cls.ROUND_TRIPS) == set(data.WRITE_OPS) - {"CM10"} | {"CM06"} or set(cls.ROUND_TRIPS) >= {
            "CM06",
            "CM07",
            "CM08",
            "CM09",
        }, cls
    assert "write_round_trips" in inspect.getsource(cc)


def test_qualify_checks_three_bindings():
    assert cc.QUALIFY_BINDINGS == 3 and data.PROFILES["micro"]["ops"] >= 3


def test_plan_has_the_options_of_the_graph_lane():
    ap = cross_model_cli.build_parser() if hasattr(cross_model_cli, "build_parser") else None
    src = inspect.getsource(cross_model_cli)
    assert "--peak-fallback-gb" in src and "--calibration-first-gb" in src and "plan_stats" in src
    assert ap is None or ap


def test_the_registration_says_what_changed():
    with open(os.path.join(HERE, "cross_model_lane", "PREREG-cross-model-lane.md")) as f:
        text = f.read()
    tail = text[text.index("## Amendment of 2026-12-22") :]
    for word in (
        "cm02_path",
        "exact_fallback" if False else "exact form",
        "container_start_s",
        "three bindings",
        "write_round_trips",
        "SEARCH ... WHERE",
        "STRATEGY BREADTH_FIRST",
    ):
        assert word in tail, word


def test_the_cross_model_arcadedb_builds_no_graph_analytical_view():
    # the view is a graph-lane option over Person/Message/Tag; on the Paper graph it FAILED (found by the smoke) and nothing in this lane uses it
    assert ce.CmArcadeEmbedded.ARM == "off" and ce.CmArcadeServer.ARM == "off"


def test_the_composed_container_has_a_floor_without_a_graph_class_in_its_bases():
    import cross_model_composed as comp

    e = object.__new__(comp.CmComposedServed)
    e.mem_gb = 24
    assert e.memory_floor_mb() == 24 * 1024  # reserve the full container for both Qdrant and Neo4j


def test_arcadedb_cm02_is_vectorneighbors_with_the_where_option():
    e = object.__new__(ce.CmArcadeEmbedded)
    e.effort = 60
    text = e._vn("year >= 1 AND year <= 2")
    assert "where: 'year >= 1 AND year <= 2'" in text and "efSearch: 60" in text
    assert "CM02" in ce.CmArcadeEmbedded.EFFORT_OPS and ce.CmArcadeServer.CM02_EXACT == "cm02_exact"
    assert "vectorNeighbors" in inspect.getsource(ce.CmArcadeMixin.cm02)


def test_mongodb_cm02_is_the_filtered_approximate_search_with_an_exact_fallback():
    import cross_model_engine_mongodb as mg

    m = object.__new__(mg.CmMongo)
    m.effort = 800
    st = m._vs({"q": [0.0], "year": [1, 2]}, exact=False, filt=True)["$vectorSearch"]
    assert st["numCandidates"] == 800 and st["filter"] == {"year": {"$gte": 1, "$lte": 2}} and "exact" not in st
    assert "CM02" in mg.CmMongo.EFFORT_OPS and mg.CmMongo.CM02_EXACT == "cm02_exact"


def test_ladybugdb_cm02_projects_the_graph_and_searches_it():
    import cross_model_ladybug as lb

    src = inspect.getsource(lb.CmLadybug.cm02)
    assert "PROJECT_GRAPH" in src and "QUERY_VECTOR_INDEX('{name}'" in src and "DROP_PROJECTED_GRAPH" in src
    assert (
        "self.pg_count" in src
    )  # a name of its own for every projection (LadybugDB keeps the filter of the first one of a name)
    assert "CM02" in lb.CmLadybug.EFFORT_OPS and lb.CmLadybug.CM02_EXACT == "cm02_exact"


def test_a_failed_open_closes_the_engine():
    class E:
        closed = False

        def open(self, *a):
            raise RuntimeError("the view failed")

        def close(self):
            E.closed = True

    import pytest

    with pytest.raises(RuntimeError):
        cross_model_cli.open_or_close(E(), "store", "run", False)
    assert E.closed


def test_the_plan_queues_the_strict_check_cell(tmp_path, monkeypatch):
    """The pass has no solo step, so a check cell the schedule left out had no run and no verdict entry (#254)."""
    work, root = tmp_path / "work", tmp_path / "data"
    work.mkdir()
    root.mkdir()
    (root / "inputs.json").write_text(json.dumps({"profile": "small"}))
    forms = {w: {"method": "m", "outcome": "answered"} for w in [*cc.READS, *cc.WRITES, cc.CHECK_OP]}
    (work / "forms_humemdb.json").write_text(json.dumps({**forms, "_index_settings": cross_model_cli.FORMS_SETTINGS}))
    argv = ["plan", "--work", str(work), "--data-root", str(root), "--backends", "humemdb", "--peak-fallback-gb", "24"]
    # `main` puts this lane family into the shared harness (`setup`): the next test file gets the table lanes' settings back
    monkeypatch.setattr(core, "HARNESS", core.HARNESS)
    monkeypatch.setattr(driver, "CLI", driver.CLI)
    lanes, oltp = list(core.LANES), list(core.OLTP_LANES)
    try:
        cross_model_cli.main(argv)
    finally:
        core.use_lanes(lanes, oltp)  # `use_lanes` changes the two lists in place
    needed = json.loads((work / "schedule.json").read_text())["needed"]
    assert [c for c in needed if c.endswith("@strict") and c.startswith("humemdb/")]
