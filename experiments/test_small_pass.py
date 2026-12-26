"""The roster of the next small pass (small_pass.py, humemai/mmdbbench#788, #794) against the registries of the lane kits."""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import small_pass as sp  # noqa: E402

MULTI = ("arcadedb", "arangodb", "surrealdb", "humemdb")


def test_every_lane_of_the_roster_has_a_registry_and_the_four_multi_model_databases():
    assert set(sp.ROSTER) == set(sp.LANE_DIRS)
    for lane, engines in sp.ROSTER.items():
        names = [n for n, _ in engines]
        assert len(names) == len(set(names)), lane
        for fam in MULTI:
            if lane in sp.NOT_MEASURED and sp.NOT_MEASURED[lane][0].lower() == fam:
                assert not any(fam in n for n in names), (lane, fam)
                continue
            assert any(fam in n or fam in w.lower() for n, w in engines), (lane, fam)


def test_the_one_exception_to_every_database_on_every_model_is_stated():
    assert list(sp.NOT_MEASURED) == ["table"]
    database, versions, reason = sp.NOT_MEASURED["table"]
    assert database == "ArcadeDB" and len(versions) == 4
    assert "2 of the 22 TPC-H queries" in reason and "cannot" not in reason and "fail" not in reason


def test_arcadedb_is_in_four_versions_on_every_other_lane():
    for lane, engines in sp.ROSTER.items():
        arcade = [w for _, w in engines if w.startswith("ArcadeDB")]
        if (
            lane == "graph"
        ):  # four versions, and the embedded JVM one again without the Graph Analytical View (the pass stays small, #794)
            assert len([w for w in arcade if not w.endswith(", no analytical view")]) == 4, lane
            assert [w for w in arcade if w.endswith(", no analytical view")] == [
                "ArcadeDB embedded JVM, no analytical view"
            ], lane
        elif lane in sp.NOT_MEASURED:
            assert not arcade, lane
        else:
            assert len(arcade) == 4, lane


def test_dropped_databases_are_not_in_the_roster():
    dropped = {
        "cratedb",
        "memgraph",
        "duckdb_duckpgq",
        "postgresql_age",
        "sqlite_vec",
        "duckdb_vss",
        "chroma",
        "lancedb",
        "questdb",
    }
    for lane, engines in sp.ROSTER.items():
        assert not dropped & {n for n, _ in engines}, lane
    # DuckDB is a compared database where HumemDB, which contains it, may answer with it: the table and the time series lanes
    assert [lane for lane, e in sp.ROSTER.items() if any(n == "duckdb" for n, _ in e)] == ["table", "time_series"]


def test_a_missing_class_is_listed_not_skipped():
    rows = sp.cells()
    assert len(rows) == sum(len(e) for e in sp.ROSTER.values())
    missing = {(r[0], r[1]) for r in rows if r[3] == "missing"}
    # what the lanes still lack (the lifecycle lane has the served ArcadeDB class only); a class added later must shrink this set, never grow it
    assert missing <= {
        ("lifecycle", "arcadedb_embedded"),
        ("lifecycle", "arcadedb_embedded_native"),
        ("lifecycle", "arcadedb_server_native"),
    }


def test_backends_lists_only_engines_with_a_class():
    for lane in sp.ROSTER:
        reg = sp.registry(lane)
        got = sp.backends(lane).split(",")
        assert got and all(g in reg for g in got), lane
