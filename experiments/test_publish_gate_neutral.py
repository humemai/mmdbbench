"""A size is published when at least two engines have a valid row there; no one engine's row decides it (#239).

Run with `python -m pytest test_publish_gate_neutral.py -q` from this directory. Dictionaries only, no rows are read.
"""

import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
os.environ.setdefault("BENCH_RESULTS_DIR", tempfile.mkdtemp(prefix="publish-gate-"))
os.environ.setdefault("BENCH_ONLY_LANES", "l2,l3d")
import export_web as EW  # noqa: E402

OK = {"warm p50 ms": {"median": 1.0, "min": 1.0, "max": 1.0, "n": 3}}


def _e(scale, backend, arcadedb=False, metrics=OK, label=None):
    return {
        "backend": backend,
        "is_arcadedb": arcadedb,
        "scale": scale,
        "scale_label": label or scale,
        "metrics": metrics,
    }


def test_a_size_without_an_arcadedb_row_is_published_when_two_engines_have_one():
    entries = [
        _e("small", "ArcadeDB (embedded)", True),
        _e("small", "Neo4j"),
        _e("big", "Neo4j"),
        _e("big", "PostgreSQL (tuned)"),
    ]
    shown, withheld = EW._publishable_scales(entries)
    assert withheld == [] and len(shown) == 4  # the 2026-11 rule would have withheld "big"


def test_a_size_with_one_engine_is_withheld_whichever_engine_it_is():
    for lone in (_e("big", "Neo4j"), _e("big", "ArcadeDB (native)", True)):
        entries = [_e("small", "ArcadeDB (embedded)", True), _e("small", "Neo4j"), lone]
        shown, withheld = EW._publishable_scales(entries)
        assert withheld == ["big"] and {e["scale"] for e in shown} == {"small"}


def test_the_arms_of_one_engine_count_once_and_a_row_without_a_value_does_not_count():
    arms = [_e("s", "ArcadeDB (embedded)", True), _e("s", "ArcadeDB (served)", True)]
    assert EW._publishable_scales(arms)[1] == ["s"]
    one_comparator = [_e("s", "PostgreSQL (tuned)"), _e("s", "PostgreSQL")]
    assert EW._publishable_scales(one_comparator)[1] == ["s"]  # two arms of PostgreSQL are one engine
    empty = [_e("s", "ArcadeDB (embedded)", True), _e("s", "Neo4j", metrics={"warm p50 ms": {"median": None}})]
    assert EW._publishable_scales(empty)[1] == ["s"]


def test_a_table_where_every_size_already_has_arcadedb_and_two_engines_is_unchanged_by_the_rule():
    entries = [
        _e(sc, name, name.startswith("Arc")) for sc in ("a", "b") for name in ("ArcadeDB (embedded)", "Neo4j", "DuckDB")
    ]
    shown, withheld = EW._publishable_scales(entries)
    assert shown == entries and withheld == []


def test_engines_without_an_entry_at_a_newly_published_size_are_declared_with_a_reason():
    EW._DECLARED_ABSENCES.clear()
    shown = [
        _e("small", "ArcadeDB (embedded)", True, label="Small"),
        _e("small", "Neo4j", label="Small"),
        _e("big", "Neo4j", label="Big"),
        _e("big", "PostgreSQL (tuned)", label="Big"),
    ]
    EW._declare_absent_engines("l2", shown)
    got = {(a["backend"], a["kind"], a["why"]) for a in EW._DECLARED_ABSENCES["l2"]}
    assert got == {
        ("ArcadeDB", "not measured", "ArcadeDB has no valid row at Big in this run.")
    }  # Neo4j has entries at both sizes
    EW._DECLARED_ABSENCES.clear()
