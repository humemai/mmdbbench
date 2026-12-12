"""Gaps a rehearsal of the 26.12.1 landing found on real comparator rerun rows (2026-11-27, refs humemai/mmdbbench#114).

Light: temporary directories only, no store, no overlay of the repository. Run with pytest from this directory.
"""

import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import land_stage as LS  # noqa: E402
import size_classes as SC  # noqa: E402

NEW, OLD, COMPARATORS = "c0ffee261", "a3a5d1245", "e85469273"


# ---------------------------------------------------------------- the publish libraries are a dependency group, and the landing asks for them first
def test_the_publish_group_installs_what_the_landing_asks_for():
    text = (HERE.parent / "pyproject.toml").read_text(encoding="utf-8")
    group = text.split("publish = [", 1)[1].split("]", 1)[0]
    for name in LS.PUBLISH_PACKAGES:
        assert f'"{name}>=' in group, name


def test_missing_publish_packages_names_only_what_cannot_be_imported():
    assert LS.missing_publish_packages(find=lambda name: object()) == []
    assert LS.missing_publish_packages(find=lambda name: None if name == "matplotlib" else object()) == ["matplotlib"]


# ---------------------------------------------------------------- an overlay size that no source holds keeps its manifest
def _overlay(directory, name, body):
    directory.mkdir(parents=True, exist_ok=True)
    (directory / name).write_text(json.dumps([{"engine_version": body}]), encoding="utf-8")


def test_a_size_no_source_holds_is_left_as_it_is(tmp_path, capsys):
    results = tmp_path / "results"
    large = results / f"dense_mp5_{OLD}"
    _overlay(large, "mp_arango_b1.json", "3.12.12")
    record = "# file\tsource@pin\tclient\tsha256[:12]\nmp_arango_b1.json\tcomparators@e85469273\t-\t0123456789ab\n"
    (large / "MANIFEST.txt").write_text(record, encoding="utf-8")
    source = tmp_path / "rerun"
    _overlay(source / f"dense_mp5_small_{OLD}_2611", "mp_arango_b1.json", "3.12.14")
    LS.apply_overlay_merge([f"cmp:{OLD}:{source}"], [], NEW, results=results, large_pin=OLD)
    assert (large / "MANIFEST.txt").read_text(encoding="utf-8") == record
    assert f"cmp@{OLD}" in (results / f"dense_mp5_small_{NEW}" / "MANIFEST.txt").read_text(encoding="utf-8")
    assert "left as they are" in capsys.readouterr().out


# ---------------------------------------------------------------- the comparators' pins are for the comparators
def test_a_comparator_pin_never_admits_an_arcadedb_row(monkeypatch):
    monkeypatch.delenv(SC.LARGE_PIN_VAR, raising=False)
    pins = [COMPARATORS, OLD]
    cell = {"lane": "l2", "scale": "sf1", "engine_commit": OLD}
    assert SC.row_at_pin(dict(cell, backend="neo4j_graph"), landing=NEW, comparator_pins=pins)
    assert not SC.row_at_pin(dict(cell, backend="arcadedb_graph_embedded"), landing=NEW, comparator_pins=pins)
    assert SC.row_at_pin(
        dict(cell, backend="arcadedb_graph_embedded", engine_commit=NEW), landing=NEW, comparator_pins=pins
    )


def test_a_large_arcadedb_row_is_still_read_at_the_large_pin(monkeypatch):
    monkeypatch.setenv(SC.LARGE_PIN_VAR, OLD)
    row = {"lane": "l3d", "scale": "deep10m", "backend": "arcadedb_dense_server", "engine_commit": OLD}
    assert SC.row_at_pin(row, landing=NEW, comparator_pins=[COMPARATORS])


# ---------------------------------------------------------------- the switch to the repository's interpreter is the script's, never the function's
def _other_venv(tmp_path):
    """A PY that exists and is not the running interpreter, as a checkout with a .venv has it under a test session started elsewhere."""
    other = tmp_path / "venv" / "bin" / "python"
    other.parent.mkdir(parents=True)
    other.write_text("")
    return str(other)


def test_main_never_replaces_the_process_that_calls_it(monkeypatch, tmp_path):
    def exec_called(*a):
        raise AssertionError(f"main() replaced the calling process: {a}")

    monkeypatch.setattr(LS, "PY", _other_venv(tmp_path))
    monkeypatch.setattr(LS.os, "execv", exec_called)
    monkeypatch.setattr(sys, "argv", ["land_stage.py", "--pin", NEW, "--apply", "--message", "m"])
    with pytest.raises(SystemExit, match="--apply needs --branch"):
        LS.main()


def test_the_script_entry_switches_to_the_repository_interpreter_before_main(monkeypatch, tmp_path):
    seen = []
    other = _other_venv(tmp_path)
    monkeypatch.setattr(LS, "PY", other)
    monkeypatch.setattr(LS.os, "execv", lambda path, argv: seen.append((path, argv[2:])))
    monkeypatch.setattr(LS, "main", lambda: seen.append("main") or 0)
    monkeypatch.setattr(sys, "argv", ["land_stage.py", "--dry-run"])
    assert LS._entry() == 0
    assert seen == [
        (other, ["--dry-run"]),
        "main",
    ]  # a real execv does not return, so main() runs in the new process only
