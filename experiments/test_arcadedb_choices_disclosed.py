"""The four choices of the 2026-11 instrument that favour ArcadeDB are said on the page, beside the table each one shapes (2026-11-30).

The 26.12.1 landing keeps the 2026-11 rules so the rows stay comparable, and the page says each choice as a fact about the method:
(1) the document analytics need no join, because ArcadeDB's SQL has none (OCT_PROSE["docs_olap"]["no_joins"]); (2) LSQB Q6 and Q9
were left out at the full SF1 network after ArcadeDB's own first run (OCT_PROSE["l2olap"]["lsqb_excluded"]); (3) the cap rule's
reference includes the slowest ArcadeDB arm, so the ten-times term never cuts one short (_cap_rule_note, after every legend of a cap mark); (4)
the cross-model search breadth is the one at which ArcadeDB's embedded arm reaches the recall target (_e2_search_breadth_note).

In-process, on synthetic rows; nothing is read from results/. Run with `python -m pytest test_arcadedb_choices_disclosed.py -q`.
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import cap_rule  # noqa: E402
import export_web as E  # noqa: E402
import page_check as PC  # noqa: E402


def _unsourced(table_id, sentences):
    """What page_check's condition gate reports for the sentences under one table (the count it cannot place)."""
    payload = {
        "conditions": [],
        "tables": [{"id": table_id, "conditions": list(sentences), "entries": []}],
        "condition_provenance": {"generated": list(E._GENERATED)},
    }
    return PC._check_conditions(payload, [])


def _plain(text):
    assert "—" not in text and "–" not in text, "no em or en dash on the page"
    assert not E._REF_SCAN.search(text), "an internal citation would be stripped from the page"


# ------------------------------------------------------------------------------------------------ (1) and (2): registered sentences
def test_the_document_analytics_say_they_measure_no_join():
    text = E._R("docs_olap", "no_joins")
    assert "no ad hoc join" in text and "measures no join" in text and "TPC-H" in text
    _plain(text)
    assert _unsourced("docs_olap", [text]) == 0


def test_the_no_join_sentence_sits_beside_the_query_list():
    table = {"id": "docs_olap", "entries": [], "columns": []}
    head, _ = E._oct_conditions(table)
    assert E._R("docs_olap", "no_joins") in head


def test_the_lsqb_exclusion_names_the_run_it_followed():
    text = E._R("l2olap", "lsqb_excluded")
    assert "Q6 and Q9" in text and "ArcadeDB embedded" in text and "eight engines" in text
    assert "not kept as censored columns" in text
    _plain(text)
    assert _unsourced("l2olap", [text]) == 0


def test_the_lsqb_sentence_is_printed_only_where_the_exclusion_applies():
    text = E._R("l2olap", "lsqb_excluded")
    full = {"id": "l2olap", "entries": [{"backend": "Neo4j", "scale": "sf1full"}], "columns": []}
    slice_only = {"id": "l2olap", "entries": [{"backend": "Neo4j", "scale": "sf1"}], "columns": []}
    assert text in E._oct_conditions(full)[1]
    assert text not in E._oct_conditions(slice_only)[1]


# ------------------------------------------------------------------------------------------------ (3) the cap rule
def test_the_cap_rule_sentence_says_arcadedb_is_in_the_reference():
    text = E._cap_rule_note()
    assert "never cuts an ArcadeDB arm short" in text and "slowest ArcadeDB arm" in text
    assert "the tier's cap still applies to every engine" in text and "never censors" not in text
    assert f"at least {cap_rule.FLOOR_S // 60:,} minutes" in text
    assert f"{E._count_word(cap_rule.K)} times a reference time" in text
    _plain(text)
    assert _unsourced("l2olap", [text]) == 0


# ------------------------------------------------------------------------------------------------ (4) the cross-model search breadth
def _e2(backend, scale, **kw):
    return {"lane": "e2", "workload": "hybrid", "backend": backend, "scale": scale, "recall_target": "0.95", **kw}


E2_TABLE = {
    "id": "e2",
    "entries": [
        {"backend_key": b, "scale": s}
        for b in ("arcadedb_e2", "memgraph_e2", "pg_age_e2", "arangodb_e2", "composed_embedded_sqlite_lance_ladybug")
        for s in ("e2", "e2_500k")
    ],
}
E2_ROWS = [
    _e2("arcadedb_e2", "e2", vector_ef="300"),
    _e2("arcadedb_e2", "e2_500k", vector_ef="1200"),
    _e2("memgraph_e2", "e2", vector_ef="300"),
    _e2("memgraph_e2", "e2_500k", vector_ef="1200"),
    _e2("pg_age_e2", "e2", vector_ef="300"),
    _e2("pg_age_e2", "e2_500k", vector_ef="1000"),
    _e2("arangodb_e2", "e2", arangodb_ivf_recall_target="0.95"),
    _e2("composed_embedded_sqlite_lance_ladybug", "e2_500k", vector_ef="1600", lancedb_recall_target="0.95"),
]


def test_the_breadth_sentence_names_arcadedb_as_the_reference_and_reads_every_number_off_the_rows():
    text = E._e2_search_breadth_note(E2_TABLE, E2_ROWS)
    assert text.startswith("The recall@10 target of 0.95 calibrates the search breadth of ArcadeDB's embedded arm")
    assert "Every engine's vector step is held" not in text
    assert "300 at 50k products and 1,200 at 500k products" in text
    assert "the smallest at which that arm reaches the target" in text
    assert "the latency columns are not matched at 0.95" in text
    assert "The exception: PostgreSQL + pgvector + AGE searches at 1,000 at 500k products." in text
    assert "ArangoDB and SQLite + LanceDB + LadybugDB have no comparable breadth" in text
    _plain(text)
    assert _unsourced("e2", [text]) == 0


def test_no_breadth_sentence_without_one_target_or_a_reference_breadth():
    two_targets = E2_ROWS + [_e2("memgraph_e2", "e2", vector_ef="300", recall_target="0.9")]
    assert E._e2_search_breadth_note(E2_TABLE, two_targets) is None
    no_reference = [r for r in E2_ROWS if r["backend"] != "arcadedb_e2"]
    assert E._e2_search_breadth_note(E2_TABLE, no_reference) is None
    assert E._e2_search_breadth_note({"id": "e2", "entries": []}, E2_ROWS) is None
