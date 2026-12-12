"""The page builder and its checker (humemai/mmdbbench#254): the committed page of every run is current, lanes without rows say so, and the checker fails what it exists for."""

from __future__ import annotations

import copy
import json

import page_build
import page_model_check


def test_committed_pages_are_current():
    for name in page_build.run_names():
        assert (page_build.RUNS / name / "page.json").read_text() == page_build.render(name), name


def test_committed_pages_pass_the_checker():
    for name in page_build.run_names():
        run = json.loads((page_build.RUNS / name / "run.json").read_text())
        assert page_model_check.problems(page_build.build(name), run) == []


def test_lane_without_rows_says_not_run():
    model = page_build.build("26.12")
    lane = next(s for s in model["sections"] if s["id"] == "key-value")
    assert [b["type"] for b in lane["body"] if isinstance(b, dict)] == ["notRun"]
    assert not any(isinstance(b, dict) and b["type"] == "benchmarkTable" for b in lane["body"])


def test_shared_sentence_is_said_once():
    model = page_build.build("26.12")
    seen: dict[str, int] = {}
    for table in model["dataset"]["tables"]:
        for sentence in table["conditions"] + table["gaps"]:
            seen[sentence] = seen.get(sentence, 0) + 1
    assert all(n == 1 for n in seen.values())


def test_checker_catches_repeat_dead_anchor_and_solo():
    run = {"run": "26.12"}
    model = copy.deepcopy(page_build.build("26.12"))
    long = "x" * 90
    model["sections"][0]["body"] += [long, long, "[a](#nowhere)"]
    model["dataset"]["tables"][0]["columns"].append("solo p50 ms")
    found = " ".join(page_model_check.problems(model, run))
    assert "appears 2 times" in found and "#nowhere" in found and "solo column" in found
