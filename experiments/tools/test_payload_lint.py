"""Test of payload_lint.py: each rule fires on a payload that has the defect of #124 or #197 and stays quiet on one that does not, and the committed payload
has no failing finding (the way the lint job runs it)."""

import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import payload_lint as L  # noqa: E402


def good():
    def entry(backend, label, dep="embedded", **m):
        return {"backend": backend, "deployment": dep, "scale_label": label, "metrics": m}

    def stat(v):
        return {"median": v, "min": v, "max": v, "n": 3}

    return {
        "status": {"run": "26.12"},
        "tables": [
            {
                "id": "l3d",
                "title": "Dense vector search",
                "dataset": "LDBC-SNB, SF1 and SF10",
                "sizes": [
                    {"id": "sf1", "label": "Small: SF1 (10k people)"},
                    {"id": "sf10", "label": "Large: SF10 (66k people)"},
                ],
                "entries": [
                    entry(
                        "A",
                        "Small: SF1 (10k people)",
                        **{"warm p50 ms": stat(1.0), "warm p99 ms": stat(2.0), "recall@10": stat(0.97)},
                    )
                ],
                "declared_absences": [
                    {
                        "backend": "B",
                        "kind": "censored",
                        "why": "B at 10M vectors: the cell exceeded its 2.035 h budget",
                    }
                ],
                "source_paths": ["experiments/results/dense_mp5_<pin>"],
                "source_urls": ["https://x/dense_mp5_<pin>"],
            }
        ],
        "pending_tables": {"l4": "Still being measured."},
    }


def rules(payload, severity=None):
    return sorted({f[1] for f in L.lint(payload) if severity in (None, f[0])})


def test_a_clean_payload_has_no_finding():
    assert L.lint(good()) == []


def test_placeholder_text_is_an_error_but_the_pin_directory_is_not():
    p = good()
    p["tables"][0]["conditions"] = ["the value is undefined for {engine}", "a <pin> in prose", "NaN"]
    found = [f for f in L.lint(p) if f[1] == "placeholder"]
    assert len(found) == 4 and all(f[0] == "error" for f in found)
    assert not [f for f in L.lint(good()) if f[1] == "placeholder"]  # `<pin>` inside source_paths and source_urls


def test_numeric_oddities():
    p = good()
    m = p["tables"][0]["entries"][0]["metrics"]
    m["warm p99 ms"] = {"median": 0.5, "min": 0.5, "max": 0.5, "n": 3}
    m["recall@10"] = {"median": 1.2, "min": 1.2, "max": 1.2, "n": 3}
    m["ingest s"] = {"median": 5, "min": 6, "max": 7, "n": 3}
    msgs = " | ".join(f[3] for f in L.lint(p) if f[1] == "oddity")
    assert "p99 0.5 is below p50 1.0" in msgs and "a recall of 1.2" in msgs and "are not in order" in msgs


def test_a_contradicting_pair_of_absences_is_an_error_only_at_one_size():
    p = good()
    t = p["tables"][0]
    t["declared_absences"] = [
        {"backend": "B", "kind": "not measured", "why": "B is not measured at 10M vectors"},
        {"backend": "B", "kind": "failed", "why": "B failed inside its budget at 10M vectors"},
    ]
    assert rules(p) == ["contradiction"]
    t["declared_absences"][1]["why"] = "B failed inside its budget at 1M vectors"
    assert rules(p) == []
    t["declared_absences"][1]["why"] = "B failed inside its budget"  # names no size: speaks for all of them
    assert rules(p) == ["contradiction"]


def test_labels():
    p = good()
    p["tables"][0]["sizes"] = [{"id": "sf1", "label": "Small: SF1 (10k people)"}]  # the title still says SF10
    assert rules(p) == ["label"]
    p = good()
    p["tables"][0]["sizes"][0]["label"] = "SF1 (10k people)"
    assert "label" in rules(p)
    p = good()
    p["tables"][0]["entries"].append(
        {"backend": "A", "deployment": "server", "scale_label": "Large: SF10 (66k people)", "metrics": {}}
    )
    assert "one backend with two deployments" in " ".join(f[3] for f in L.lint(p))


def test_pending_table_is_not_also_printed():
    p = good()
    p["pending_tables"]["l3d"] = "x"
    p["pending_tables"]["l4"] = " "
    assert [f[1] for f in L.lint(p)].count("pending") == 2


def test_budget_forms_fail_a_payload_the_exporter_wrote_and_warn_on_a_restated_one(tmp_path):
    p = good()
    p["tables"][0]["conditions"] = [
        "exceeded its 2.035 hour budget",
        "`>30m` means past the cap",
        "`>2h`",
        "its 300 s budget",
        "2.035 h",
        "30 min",
    ]
    found = L.lint(p)
    assert [f[0] for f in found] == ["warning"] * 3 and {f[1] for f in found} == {"budget-form"}
    f = tmp_path / "p.json"
    f.write_text(json.dumps(p))
    assert L.main([str(f)]) == 1  # #197: the exporter writes the new forms, so the old ones fail
    p["restated"] = {"on": "2026-11-25"}  # the payload of the last landing, restated: it keeps the old marks
    f.write_text(json.dumps(p))
    assert L.main([str(f)]) == 0 and L.main([str(f), "--strict"]) == 1


def test_the_new_forms_pass_strict(tmp_path):
    p = good()
    p["tables"][0]["conditions"] = [
        "exceeded its 2.035 h budget",
        "`>30 min` and `>2 h` mean past the cap",
        "its 300 s budget",
        "0.5 h",
        "30 min",
        "one-hour range",
    ]
    f = tmp_path / "p.json"
    f.write_text(json.dumps(p))
    assert L.lint(p) == [] and L.main([str(f), "--strict"]) == 0


def test_an_empty_or_unreadable_payload_fails(tmp_path):
    f = tmp_path / "p.json"
    f.write_text("{}")
    assert L.main([str(f)]) == 1 and L.main([str(tmp_path / "missing.json")]) == 1


def test_a_payload_must_name_its_run(tmp_path):
    p = good()
    del p["status"]
    assert rules(p) == ["run-name"]
    for bad in ("", "2612", "26.13", "26.12.1.1", "26-12", None, 26.12):
        p["status"] = {"run": bad}
        assert rules(p) == ["run-name"], bad
    for ok in ("26.12", "26.12.2", "27.02"):
        p["status"] = {"run": ok}
        assert rules(p) == [], ok
    p["status"] = {"run": "26.12"}
    p["tables"][0]["entries"][0]["run"] = "26.11"  # an entry of another run in this run's table
    assert rules(p) == ["run-name"]
    p["tables"][0]["entries"][0]["run"] = "26.12"
    assert rules(p) == []
    del p["status"]
    f = tmp_path / "p.json"
    f.write_text(json.dumps(p))
    assert L.main([str(f)]) == 1  # a payload the exporter wrote without a run fails
    p["restated"] = {"on": "2026-11-25"}  # a restated payload predates the field: a warning
    f.write_text(json.dumps(p))
    assert L.main([str(f)]) == 0 and L.main([str(f), "--strict"]) == 1


def test_the_committed_payload_passes_the_way_the_job_runs_it():
    done = subprocess.run([sys.executable, "-I", str(HERE / "payload_lint.py")], capture_output=True, text=True)
    assert done.returncode == 0, done.stdout[-1500:]
    assert "9 tables" in done.stdout or "tables," in done.stdout


def test_the_english_none_of_is_not_a_placeholder_but_a_bare_none_is():
    p = good()
    p["tables"][0]["conditions"] = ["None of these queries joins two tables."]
    assert not [f for f in L.lint(p) if f[1] == "placeholder"]
    p["tables"][0]["conditions"] = ["took None ms", "None"]
    assert len([f for f in L.lint(p) if f[1] == "placeholder"]) == 2


def test_a_reason_clause_naming_the_small_size_is_not_the_size_of_a_not_measured_absence():
    p = good()
    p["tables"][0]["declared_absences"] = [
        {"backend": "B", "kind": "censored", "why": "B at 1M vectors: the cell exceeded its budget"},
        {
            "backend": "B",
            "kind": "not measured",
            "why": "B has no result at 9.99M vectors; at 1M vectors it exceeded its budget.",
        },
    ]
    assert rules(p) == []
    p["tables"][0]["declared_absences"][1]["why"] = (
        "B has no result at 1M vectors; at 1M vectors it exceeded its budget."
    )
    assert rules(p) == ["contradiction"]
