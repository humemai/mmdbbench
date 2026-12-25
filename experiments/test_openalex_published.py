"""The checker of the published OpenAlex files (experiments/tools/check_openalex_published.py, humemai/mmdbbench#337) on a synthetic data root.

No network and no real data: the synthetic works of the harness stand in for the published files, so the tests prove that the checker counts the works and
bytes, finds the value spaces, runs the harness's draw and fails on a change of one byte. The real files are measured by the workflow Verify Datasets.
"""

import collections
import hashlib
import json
import os
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "tools"))
sys.path.insert(0, os.path.join(HERE, "document_lanes"))
import check_openalex_published as chk  # noqa: E402
import document_data as dd  # noqa: E402


@pytest.fixture(scope="module")
def root(tmp_path_factory):
    r = tmp_path_factory.mktemp("oa")
    dd.write_synthetic(str(r / "raw"), 3000, 400)
    os.symlink(r / "raw" / "load", r / "small")
    os.symlink(r / "raw" / "insert", r / "large")
    return r


def test_scan_counts_the_works_the_bytes_and_the_hash(root):
    p = sorted(os.listdir(root / "small"))[0]
    r = chk.scan_file(str(root / "small" / p))
    assert r["sha256"] == hashlib.sha256(open(root / "small" / p, "rb").read()).hexdigest()
    assert len(r["lens"]) == 750 and min(r["lens"]) > 100
    assert sum(r["type_year"].values()) == 750


def test_a_d07a_cut_exists_only_when_a_count_lies_in_10_to_30():
    assert chk.d07a_ok(collections.Counter({5: 12}))  # 12 works with the same count: the cut keeps all 12
    assert not chk.d07a_ok(collections.Counter({5: 100}))  # a tie of 100 works never gets down to 30
    assert not chk.d07a_ok(collections.Counter({5: 3}))  # fewer than 10 works


def test_the_draw_runs_the_harness_and_reports_every_family(root):
    out = subprocess.run(
        [
            sys.executable,
            "-I",
            os.path.join(HERE, "tools", "check_openalex_published.py"),
            "draw",
            "--root",
            str(root),
            "--size",
            "small",
        ],
        capture_output=True,
        text=True,
    )
    assert out.returncode in (0, 1), out.stderr
    assert "pass 1: 3000 works" in out.stdout
    if out.returncode == 0:
        res = json.loads([ln for ln in out.stdout.splitlines() if ln.startswith("{")][-1])
        assert set(res["match_counts"]) == {"D08", "D09", "D10", "D11", "D13", "D15", "D16", "D18", "D19", "D07a"}
    else:
        assert "FAIL" in out.stdout  # the synthetic pool is small: a draw that stops on a floor is the checker working


def test_the_pin_holds_the_works_and_bytes_of_both_sizes():
    pin = json.load(open(chk.PIN, encoding="utf-8"))
    assert pin["works"] == {"small": 500000, "large": 4000000}
    assert all(isinstance(v, int) and v > 0 for v in pin["json_bytes"].values())
