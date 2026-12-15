"""Tests of timing_report.py (humemai/mmdbbench#106) on synthetic rows."""

import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))


def rows(ref_b_scale):
    out = []
    for rep, s in (("a", 1.0), ("b", ref_b_scale)):
        base = dict(layer="python", kind="jvm", arm="NONE", rep=rep, dataset="sift128", n=1000)
        out.append(dict(base, phase="build", load_s=1 * s, create_index_s=1 * s, graph_s=8 * s))
        out.append(dict(base, phase="reopen", open_s=0.01, warmup_s=2.0 * s, nq=100))
        out.append(dict(base, phase="query", ef=100, rerank="default", query_s=1.0 * s, nq=100, hits=[10] * 100))
    return out


def run(scale):
    with tempfile.TemporaryDirectory() as d:
        with open(os.path.join(d, "x.out"), "w") as f:
            for r in rows(scale):
                f.write("\nRESULT " + json.dumps(r) + "\n")
            f.write("QUERY ok\n")
        p = subprocess.run(
            [sys.executable, "-I", os.path.join(HERE, "timing_report.py"), d], capture_output=True, text=True
        )
    return p.returncode, p.stdout


def test_aa_valid_inside_limit():
    rc, out = run(1.05)
    assert rc == 0 and "A/A INVALID" not in out
    assert "(A/A valid)" in out


def test_aa_invalid_outside_limit():
    rc, out = run(1.25)
    assert rc == 3 and "**A/A INVALID**" in out


def test_no_rows():
    with tempfile.TemporaryDirectory() as d:
        p = subprocess.run(
            [sys.executable, "-I", os.path.join(HERE, "timing_report.py"), d], capture_output=True, text=True
        )
    assert p.returncode == 2


def run_rows(rs):
    with tempfile.TemporaryDirectory() as d:
        with open(os.path.join(d, "x.out"), "w") as f:
            for r in rs:
                f.write("\nRESULT " + json.dumps(r) + "\n")
            f.write("QUERY ok\n")
        p = subprocess.run(
            [sys.executable, "-I", os.path.join(HERE, "timing_report.py"), d], capture_output=True, text=True
        )
    return p.returncode, p.stdout


def test_exact_ten_percent_is_valid():
    rc, out = run(1.1)
    assert rc == 0 and "A/A INVALID" not in out


def test_missing_replica_of_a_non_reference_cell_fails():
    int8 = [dict(r, arm="INT8") for r in rows(1.0) if r["rep"] == "a"]
    rc, out = run_rows(rows(1.0) + int8)
    assert rc == 3 and "missing replica b of py-jvm sift128 INT8" in out


def test_build_only_reference_fails():
    rc, out = run_rows([r for r in rows(1.0) if r["phase"] == "build"])
    assert rc == 3 and "lacks warmup_s" in out


def test_zero_figure_is_unjudgeable():
    rs = rows(1.0)
    for r in rs:
        if r["phase"] == "query":
            r["query_s"] = 0.0 if r["rep"] == "a" else 0.002
    rc, out = run_rows(rs)
    assert rc == 3 and "A/A INVALID" in out


def run_files(files):
    """files: name -> (rows, closing marker line or None)."""
    with tempfile.TemporaryDirectory() as d:
        for name, (rs, marker) in files.items():
            with open(os.path.join(d, name), "w") as f:
                for r in rs:
                    f.write("\nRESULT " + json.dumps(r) + "\n")
                if marker:
                    f.write(marker + "\n")
        p = subprocess.run(
            [sys.executable, "-I", os.path.join(HERE, "timing_report.py"), d], capture_output=True, text=True
        )
    return p.returncode, p.stdout


def test_missing_closing_marker_is_incomplete():
    rs = rows(1.0)
    a = [r for r in rs if r["rep"] == "a"]
    b = [r for r in rs if r["rep"] == "b"]
    rc, out = run_files({"a.out": (a, "QUERY ok"), "b.out": (b, "QUERY ok")})
    assert rc == 0
    rc, out = run_files({"a.out": (a, "QUERY ok"), "b.out": (b, None)})
    assert rc == 3 and "incomplete replica b of py-jvm sift128 NONE" in out
    assert "A/A INVALID" in out and "(A/A INVALID)" in out and "NONE replica b is incomplete" in out
    assert "(A/A valid)" not in out


def test_partial_query_map_is_unpaired():
    int8 = [dict(r, arm="INT8") for r in rows(1.0)]
    int8 += [dict(r, arm="INT8", ef=20) for r in int8 if r["phase"] == "query" and r["rep"] == "a"]
    rc, out = run_rows(rows(1.0) + int8)
    assert rc == 3 and "unpaired figures of py-jvm sift128 INT8: ms@ef20/rr=default" in out
    assert "| INT8 |" in out


def test_single_replica_value_is_not_a_mean():
    int8 = [dict(r, arm="INT8") for r in rows(1.0)]
    for r in int8:
        if r["phase"] == "reopen" and r["rep"] == "b":
            del r["warmup_s"]
    rc, out = run_rows(rows(1.0) + int8)
    row = [ln for ln in out.splitlines() if ln.startswith("| INT8 ")][0]
    assert rc == 3 and "unpaired figures" in out and row.split("|")[4].strip() == "-"


def test_jvector_arm_is_labelled_in_process():
    jv = []
    for r in rows(1.0):
        r = dict(r, layer="java", kind="jvector", arm="FP32")
        if r["phase"] == "build":
            r = {k: v for k, v in r.items() if k not in ("load_s", "create_index_s", "graph_s")}
            r["build_s"] = 10.0
        jv.append(r)
    rc, out = run_rows(jv)
    assert rc == 0 and "jv-FP32 (in-process reopen)" in out and "not a fresh process" in out
