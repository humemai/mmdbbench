"""Tests of the quantization screen kit (humemai/mmdbbench#106): the A/A rule, the matched-recall reading, the plan, and the exact truth. Synthetic rows, no engine, numpy only."""

import json
import os
import subprocess
import sys

import numpy as np
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import plan  # noqa: E402
import prep_data  # noqa: E402

NQ = 200


def rows(layer, kind, arm, rep, hits_by_setting, dataset="sift128", n=100000):
    out = [
        dict(
            layer=layer,
            kind=kind,
            arm=arm,
            rep=rep,
            phase="engine",
            dataset=dataset,
            n=n,
            dim=128,
            wheel="1.0",
            engine="1.0",
        )
    ]
    for (ef, rr), hits in hits_by_setting.items():
        hits = [int(x) for x in hits]
        out.append(
            dict(
                layer=layer,
                kind=kind,
                arm=arm,
                rep=rep,
                phase="query",
                dataset=dataset,
                n=n,
                dim=128,
                ef=ef,
                rerank=rr,
                recall10=sum(hits) / (10 * len(hits)),
                nq=len(hits),
                hits=list(hits),
            )
        )
    out.append(
        dict(
            layer=layer,
            kind=kind,
            arm=arm,
            rep=rep,
            phase="mem",
            dataset=dataset,
            n=n,
            dim=128,
            db_bytes=2 << 20,
            files={"lsmvecidx": 1 << 20},
            vmhwm_mb=300,
            heap_used_gc_mb=40,
        )
    )
    return out


def write(tmp, allrows):
    d = tmp / "res"
    d.mkdir(exist_ok=True)
    with open(d / "x.out", "w") as f:
        for r in allrows:
            f.write("\nRESULT " + json.dumps(r) + "\n")
    return str(d)


def run_report(tmp, allrows, plan_cells=None, err=False):
    d = write(tmp, allrows)
    args = [sys.executable, "-I", os.path.join(HERE, "report.py"), d]
    if plan_cells is not None:
        p = tmp / "plan.json"
        p.write_text(json.dumps({"cells": plan_cells}))
        args += ["--plan", str(p)]
    r = subprocess.run(args, capture_output=True, text=True)
    return (r.returncode, r.stdout, r.stderr) if err else (r.returncode, r.stdout)


def test_identical_builds_are_a_valid_aa(tmp_path):
    rng = np.random.default_rng(1)
    h = {(20, "default"): rng.integers(8, 11, NQ), (50, "default"): rng.integers(9, 11, NQ)}
    allrows = rows("java", "arcadedb", "NONE", "a", h) + rows("java", "arcadedb", "NONE", "b", h)
    rc, out = run_report(tmp_path, allrows)
    assert rc == 0, out
    assert "**A/A valid**" in out and "INVALID" not in out


def test_shifted_replica_is_an_invalid_aa(tmp_path):
    rng = np.random.default_rng(2)
    ha = {(20, "default"): rng.integers(8, 11, NQ)}
    hb = {(20, "default"): np.roll(ha[(20, "default")], 1)}  # the injected fault: the next query's answer
    hb[(20, "default")][:] = np.clip(hb[(20, "default")] - 2, 0, 10)
    rc, out = run_report(tmp_path, rows("python", "jvm", "NONE", "a", ha) + rows("python", "jvm", "NONE", "b", hb))
    assert rc == 0  # one invalid group alone is a warning (#704); four are exit 3, see below
    assert "**A/A INVALID**" in out


def test_a_difference_of_exactly_the_limit_is_valid():
    import importlib.util  # not `import report`: other experiments tests put their own report.py on sys.path

    spec = importlib.util.spec_from_file_location("quant_screen_report", os.path.join(HERE, "report.py"))
    report = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(report)
    # real case of the first CI run: the mean of 1,000 per-query differences is -0.005 in exact arithmetic, -0.0050000000000000044 in floats
    assert not report.over_limit(0.0050000000000000044)
    assert not report.over_limit(0.005)
    assert report.over_limit(0.0051)


def test_missing_reference_arm_is_invalid(tmp_path):
    rng = np.random.default_rng(3)
    h = {(20, "default"): rng.integers(8, 11, NQ)}
    rc, out = run_report(tmp_path, rows("java", "arcadedb", "INT8", "a", h) + rows("java", "arcadedb", "INT8", "b", h))
    assert rc == 3 and "no reference arm" in out


def test_one_replica_only_is_invalid(tmp_path):
    h = {(20, "default"): np.full(NQ, 10)}
    rc, out = run_report(tmp_path, rows("java", "arcadedb", "NONE", "a", h))
    assert rc == 3 and "INVALID" in out


def test_matched_recall_needs_both_builds(tmp_path):
    n = np.full(NQ, 10)
    low = np.full(NQ, 9)  # recall 0.9
    ha = {(20, "default"): low, (50, "default"): n}
    hb = {(20, "default"): n, (50, "default"): n}
    allrows = rows("java", "arcadedb", "NONE", "a", ha) + rows("java", "arcadedb", "NONE", "b", hb)
    rc, out = run_report(tmp_path, allrows)
    line = [
        x
        for x in out.splitlines()
        if x.startswith("| NONE | default |") and "not reached" not in x and x.count("|") == 5
    ]
    assert any("| 50 | 50 |" in x for x in line), out  # build a reaches the target only at 50, so the pair does too


def test_missing_planned_cell_is_reported(tmp_path):
    n = np.full(NQ, 10)
    h = {(20, "default"): n}
    allrows = rows("java", "arcadedb", "NONE", "a", h) + rows("java", "arcadedb", "NONE", "b", h)
    rc, out = run_report(
        tmp_path,
        allrows,
        plan_cells=[
            dict(layer="java", dataset="sift128", arm="NONE"),
            dict(layer="java", dataset="sift128", arm="PQ16"),
        ],
    )
    assert rc == 3 and "MISSING" in out and "PQ16" in out


def test_report_never_prints_a_time(tmp_path):
    n = np.full(NQ, 10)
    r = rows("java", "arcadedb", "NONE", "a", {(20, "default"): n}) + rows(
        "java", "arcadedb", "NONE", "b", {(20, "default"): n}
    )
    for x in r:
        x["load_s"] = 123.456
        x["info_total_s"] = 987.654
    rc, out = run_report(tmp_path, r)
    assert "123.456" not in out and "987.654" not in out


def test_full_plan_is_thirty_six_cells_and_pq_divides_the_dimension():
    p = plan.plan("full")
    assert len(p["cells"]) == 36 and len({c["name"] for c in p["cells"]}) == 36
    for c in p["cells"]:
        d = plan.DIMS[c["dataset"]]
        for tok in c["arm"].replace("jv-", "").split():
            if tok[:2] == "PQ" or tok[:3] == "NVQ":
                s = int(tok.lstrip("PQNV"))
                assert d % s == 0, c
        if c["layer"] != "java":
            assert not c["arm"].startswith("jv-")
    assert {c["arm"] for c in p["cells"] if c["layer"] == "py-native"} == {"NONE", "INT8", "BINARY"}
    arms_java = {c["arm"] for c in p["cells"] if c["layer"] == "java" and c["dataset"] == "dbpedia768"}
    assert arms_java == {
        "NONE",
        "INT8",
        "BINARY",
        "PQ96",
        "PQ192",
        "jv-FP32",
        "jv-PQ96",
        "jv-PQ192",
        "jv-BQ",
        "jv-NVQ192",
    }


def test_smoke_plan_is_small():
    p = plan.plan("smoke")
    assert len(p["cells"]) == 11 and p["n"] == 10000
    for ly in plan.LAYERS:  # a smoke group without a reference arm would be INVALID by rule 2
        assert {c["arm"] for c in p["cells"] if c["layer"] == ly} & {"NONE", "jv-FP32"}, ly


@pytest.mark.parametrize("sim", ["EUCLIDEAN", "COSINE"])
def test_exact_truth_matches_a_plain_loop(sim):
    rng = np.random.default_rng(7)
    base = rng.standard_normal((700, 16)).astype(np.float32)
    Q = rng.standard_normal((9, 16)).astype(np.float32)
    if sim == "COSINE":
        base = (base / np.linalg.norm(base, axis=1, keepdims=True)).astype(np.float32)
        Q = (Q / np.linalg.norm(Q, axis=1, keepdims=True)).astype(np.float32)
    gt = prep_data.top10(base, Q, sim, chunk=128)
    prep_data.direct_check(base, Q, gt, sim, range(len(Q)))
    assert gt.shape == (9, 10) and gt.dtype == np.int32


@pytest.mark.parametrize("script", ["run_cell.sh", "run_all.sh", "compile_java.sh", "jars_dir.sh"])
def test_scripts_parse(script):
    assert subprocess.run(["bash", "-n", os.path.join(HERE, script)]).returncode == 0


def _group_rows(layer, shifted):
    rng = np.random.default_rng(7)
    ha = {(20, "default"): rng.integers(8, 11, NQ)}
    hb = {(20, "default"): np.clip(ha[(20, "default")] - 2, 0, 10) if shifted else ha[(20, "default")]}
    return rows(layer, "arcadedb", "NONE", "a", ha) + rows(layer, "arcadedb", "NONE", "b", hb)


def test_exit_zero_with_no_invalid_group(tmp_path):
    rc, out, err = run_report(tmp_path, _group_rows("java", False) + _group_rows("python", False), err=True)
    assert rc == 0 and "::warning" not in err


def test_one_invalid_group_exits_zero_with_a_warning(tmp_path):
    rc, out, err = run_report(tmp_path, _group_rows("java", True) + _group_rows("python", False), err=True)
    assert rc == 0, out
    assert "**A/A INVALID** for java sift128" in out
    assert "::warning title=A/A invalid::java sift128" in err and "::warning" not in out


def _invalid_groups(n):
    specs = [
        ("java", "arcadedb", "sift128"),
        ("python", "jvm", "sift128"),
        ("java", "arcadedb", "dbpedia768"),
        ("python", "jvm", "dbpedia768"),
    ]
    out = []
    for layer, kind, dataset in specs[:n]:
        rng = np.random.default_rng(7)
        ha = {(20, "default"): rng.integers(8, 11, NQ)}
        hb = {(20, "default"): np.clip(ha[(20, "default")] - 2, 0, 10)}
        out += rows(layer, kind, "NONE", "a", ha, dataset) + rows(layer, kind, "NONE", "b", hb, dataset)
    return out


def test_three_invalid_groups_warn_each_and_exit_zero(tmp_path):
    rc, out, err = run_report(tmp_path, _invalid_groups(3), err=True)
    assert rc == 0, out
    assert err.count("::warning title=A/A invalid::") == 3 and "**A/A INVALID**" in out


def test_four_invalid_groups_exit_three(tmp_path):
    rc, out, err = run_report(tmp_path, _invalid_groups(4), err=True)
    assert rc == 3 and "**A/A INVALID**" in out


def test_missing_cell_with_no_invalid_group_exits_three(tmp_path):
    plan_cells = [
        dict(layer="java", dataset="sift128", arm="NONE"),
        dict(layer="java", dataset="sift128", arm="INT8"),
    ]
    rc, out = run_report(tmp_path, _group_rows("java", False), plan_cells)
    assert rc == 3 and "MISSING" in out and "A/A INVALID" not in out


def _aa_repeat(tmp_path, this, prev):
    def w(name, groups):
        p = tmp_path / name
        p.write_text(json.dumps({"aa_invalid": groups}))
        return str(p)

    args = [sys.executable, "-I", os.path.join(HERE, "aa_repeat.py"), w("this.json", this)]
    if prev is not None:
        args.append(w("prev.json", prev))
    r = subprocess.run(args + ["--run", "2", "--previous-run", "1"], capture_output=True, text=True)
    return r.returncode, r.stdout


def test_same_group_invalid_twice_fails(tmp_path):
    rc, out = _aa_repeat(tmp_path, [["java", "sift128"]], [["java", "sift128"], ["python", "dbpedia768"]])
    assert rc == 3 and "java sift128" in out and "run 1" in out and "run 2" in out


def test_different_groups_pass(tmp_path):
    rc, _ = _aa_repeat(tmp_path, [["java", "sift128"]], [["python", "dbpedia768"]])
    assert rc == 0


def test_no_previous_run_passes(tmp_path):
    rc, out = _aa_repeat(tmp_path, [["java", "sift128"]], None)
    assert rc == 0 and "skipped" in out
