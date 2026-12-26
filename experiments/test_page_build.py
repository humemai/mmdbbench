"""The page builder and its checker (humemai/mmdbbench#254): the committed page of every run is current, lanes without rows say so, and the checker fails what it exists for."""

from __future__ import annotations

import copy
import json
import re
from pathlib import Path

import pytest

import page_build
import page_model_check


def test_committed_pages_are_current():
    for name in page_build.run_names():
        assert (page_build.RUNS / name / "page.json").read_text() == page_build.render(name), name


def test_committed_pages_pass_the_checker():
    for name in page_build.run_names():
        run = json.loads((page_build.RUNS / name / "run.json").read_text())
        assert page_model_check.problems(page_build.build(name), run) == []


def test_every_docs_link_of_the_page_names_a_file():
    """A link into docs/ is a GitHub file address, so a wrong name is a 404 on the published page."""
    here = Path(__file__).resolve().parent
    for source in ("page_build.py", "run_payload.py"):
        names = re.findall(r"\{(?:page_build\.)?DOCS\}([^)#\"]*)", (here / source).read_text(encoding="utf-8"))
        assert names, source
        for name in names:
            assert (here.parent / "docs" / name).is_file(), (source, name)


def table(table_id):
    return {
        "id": table_id,
        "title": table_id,
        "dataset": "d",
        "columns": ["p50 ms"],
        "rows": [],
        "conditions": ["The same sentence under two tables."],
    }


@pytest.fixture
def run_of_two_tables(tmp_path, monkeypatch):
    """A run `99.01` with two document tables and no other lane."""
    folder = tmp_path / "99.01"
    folder.mkdir()
    (folder / "run.json").write_text(json.dumps({"run": "99.01", "payload": "payload.json"}))
    payload = {
        "tables": [table("a"), table("b")],
        "lane_tables": {"document-oltp": ["a"], "document-olap": ["b"]},
        "compares": "Run 99.01 is the first.",
        "status": {"stamp": "A test run.", "release": "No release."},
        "conditions": [],
    }
    (folder / "payload.json").write_text(json.dumps(payload))
    monkeypatch.setattr(page_build, "RUNS", tmp_path)


def test_lane_without_rows_says_not_run(run_of_two_tables):
    model = page_build.build("99.01")
    lane = next(s for s in model["sections"] if s["id"] == "key-value")
    assert [b["type"] for b in lane["body"] if isinstance(b, dict)] == ["notRun"]


def test_shared_sentence_is_said_once(run_of_two_tables):
    model = page_build.build("99.01")
    assert json.dumps(model).count("The same sentence under two tables.") == 1
    assert all(not t["conditions"] for t in model["dataset"]["tables"])


def test_checker_catches_repeat_dead_anchor_and_solo(run_of_two_tables):
    model = copy.deepcopy(page_build.build("99.01"))
    long = "x" * 90
    model["sections"][0]["body"] += [long, long, "[a](#nowhere)"]
    model["dataset"]["tables"][0]["columns"].append("solo p50 ms")
    found = " ".join(page_model_check.problems(model, {"run": "99.01"}))
    assert "appears 2 times" in found and "#nowhere" in found and "solo column" in found
