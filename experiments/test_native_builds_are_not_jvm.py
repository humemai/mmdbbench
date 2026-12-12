"""What the exporter says under a table about a native ArcadeDB build (humemai/mmdbbench#226).

Run with `python -m pytest test_native_builds_are_not_jvm.py -q -rs` from this directory.

The native server image and the native wheel are compiled native executables and run no JVM, whatever heap their rows record. So neither memory
sentence about the JVM arms may name them or quote one of their cells, and the sentence about the CPU baselines names each baseline once (the
stamp on a row already starts with its own label, `arm_identity.cpu_baseline`). No cell of any table is touched by either sentence.
"""

import copy
import os
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import arm_identity as AI  # noqa: E402

BUILD = {"native": "native build", "jvm": "JVM build"}


@pytest.fixture(scope="module")
def EW():
    """export_web, imported once (it refuses to import without a pin in the environment)."""
    pytest.importorskip("numpy")
    mp = pytest.MonkeyPatch()
    if not os.environ.get("BENCH_ENGINE_COMMIT"):
        mp.setenv("BENCH_ENGINE_COMMIT", "417314c18")
    try:
        import export_web
    finally:
        mp.undo()
    return export_web


def _label(deployment, build):
    return f"ArcadeDB ({deployment}, {BUILD[build]})"


def _rows():
    """One row per arm and build, as the freeze holds them: both builds record the heap of the cell; the served JVM sets -Xmx only on one arm below."""
    rows = []
    for backend, deployment in (("arcadedb_server", "server"), ("arcadedb_embedded", "embedded")):
        for build in BUILD:
            row = {
                "lane": "l1tpc",
                "workload": "oltp",
                "scale": "tpch1",
                "backend": backend,
                "engine_backend": build,
                "cpu_baseline": AI.cpu_baseline(build, deployment == "server", {}),
            }
            row["server_heap" if deployment == "server" else "heap"] = "8g"
            rows.append(row)
    return rows


def _entry(deployment, build, gib):
    backend = "arcadedb_server" if deployment == "server" else "arcadedb_embedded"
    return {
        "backend": _label(deployment, build),
        "backend_key": backend,
        "scale": "tpch1",
        "scale_label": "TPC-H SF1",
        "build": build,
        "deployment": deployment,
        "is_arcadedb": True,
        "metrics": {"peak memory GiB": {"median": gib}},
    }


def _table(builds=("native", "jvm")):
    # the native cells are the larger ones, so a sentence that read them would quote one of them as its example
    gib = {("server", "native"): 7.5, ("server", "jvm"): 3.0, ("embedded", "native"): 2.5, ("embedded", "jvm"): 2.0}
    return {"id": "docs_oltp", "entries": [_entry(d, b, gib[(d, b)]) for d in ("server", "embedded") for b in builds]}


@pytest.fixture()
def split(EW, monkeypatch):
    monkeypatch.setattr(EW, "_FROZEN_ROWS", _rows())
    monkeypatch.setattr(EW, "_SPLIT", True)
    monkeypatch.delenv(AI.ENV, raising=False)
    return EW


def test_neither_jvm_sentence_names_or_quotes_a_native_build(split):
    table = _table()
    before = copy.deepcopy(table)
    text = split._jvm_memory_note(table)
    assert "native build" not in text, text
    assert text.startswith(
        "ArcadeDB (server, JVM build) runs on a JVM, and for it this column is close to the heap it was given"
    ), text
    assert "ArcadeDB (server, JVM build)'s 3.00 GiB here is about 38 per cent of its 8g heap" in text, (
        text
    )  # the example is a JVM cell
    assert "ArcadeDB (embedded, JVM build) runs on a JVM too, but it starts with no initial heap size" in text, text
    assert table == before  # a sentence, never a figure
    assert all("native build" not in v for rec in split._GENERATED if rec["text"] == text for v in rec["values"])


def test_the_fixed_heap_sentence_alone_leaves_the_native_build_out(split):
    text = split._jvm_memory_note_fixed_heap(_table())
    assert "native build" not in text and "ArcadeDB (server, JVM build)" in text, text


def test_a_table_of_native_builds_only_says_nothing_about_a_jvm(split):
    assert split._jvm_memory_note(_table(builds=("native",))) is None


def test_a_label_names_its_build_when_the_entry_does_not(split):
    table = _table(builds=("native",))
    for entry in table["entries"]:
        del entry["build"]
    assert split._jvm_memory_note(table) is None


def test_a_native_build_is_not_a_jvm_that_started_with_no_heap(split):
    table = _table()
    started_without = {e["backend"] for e in table["entries"] if split._heap_not_pinned(e, "l1tpc", "oltp")}
    assert started_without == {"ArcadeDB (embedded, JVM build)"}


def test_the_cpu_baseline_sentence_names_each_baseline_once(split):
    table = _table()
    split._disclose_server_builds([table])
    (note,) = table["conditions"]
    assert (
        "The CPU baselines differ: the native server image is compiled with -march=x86-64-v3 and the native wheel (the embedded arm) "
        "with -march=compatibility, and the JVM server compiles for the CPU it runs on."
    ) in note, note
    assert note.count("native server image") == 1 and note.count("native wheel") == 1
    (rec,) = [r for r in split._GENERATED if r["text"] == note]
    assert rec["values"] == [
        "-march=x86-64-v3",
        "-march=compatibility",
    ]  # read from the rows, and what the page check pins


def test_the_cpu_baseline_sentence_without_a_wheel_row(split, monkeypatch):
    monkeypatch.setattr(split, "_FROZEN_ROWS", [r for r in _rows() if r["backend"] == "arcadedb_server"])
    table = _table()
    split._disclose_server_builds([table])
    (note,) = table["conditions"]
    assert (
        "the native server image is compiled with -march=x86-64-v3, and the JVM server" in note
        and "native wheel" not in note
    ), note
