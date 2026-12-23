"""model_types: one label per database and lane of the roster, each with its source, and the docs page says the same (humemai/mmdbbench#788)."""

import os

import model_types as mt
import small_pass as sp

HERE = os.path.dirname(os.path.abspath(__file__))


def test_every_database_of_every_lane_of_the_roster_has_a_label_and_a_source():
    for lane, engines in sp.ROSTER.items():
        for engine, _ in engines:
            found = mt.facts(lane, engine)  # a KeyError names the pair that has no label
            assert mt.label(lane, engine), (lane, engine)
            assert all(isinstance(built, bool) and what and url.startswith("https://") for _, built, what, url in found)


def test_no_label_is_left_over():
    used = set()
    for lane, engines in sp.ROSTER.items():
        for engine, _ in engines:
            database = mt.database_of(engine)
            if lane != "cross_model":
                used.add((database, mt.LANE_MODEL[lane]))
            else:
                used.update(f for f in mt.CROSS_MODEL[database] if len(f) == 2)
    assert used == set(mt.FACTS)
    assert set(mt.CROSS_MODEL) == {mt.database_of(e) for e, _ in sp.ROSTER["cross_model"]}


def test_the_labels_of_a_few_pairs():
    assert (
        mt.label("table", "sqlite") == "built-in type"
        and mt.label("table", "arcadedb_server") == "plain table or collection"
    )
    assert mt.label("vector", "pgvector") == mt.label("vector", "sqlite_vec1") == "built-in type"
    assert mt.label("cross_model", "humemdb") == "built-in: record; plain: graph, vector"
    assert mt.label("cross_model", "arcadedb_embedded_native") == "built-in: record, graph, vector"


def test_the_docs_page_is_what_the_labels_say():
    assert mt.main(["--check"]) == 0
    with open(os.path.join(HERE, "..", "mkdocs.yml"), encoding="utf-8") as fh:
        assert "model-types.md" in fh.read()
