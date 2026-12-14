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
