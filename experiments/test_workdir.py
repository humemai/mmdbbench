"""BENCH_WORKDIR (humemai/mmdbbench#180): the cells build their database paths from one variable, default /tmp. No engine, nothing timed."""

import os
import re
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

# Lane scripts: the cells (e2, e3, e4, l1 to l6 and the l5 variants), the vector lane package and the smoke that removes a lane database.
# l6_restart.py names /tmp/trace.txt twice: that is a file inside the strace sidecar container, not a host path.
LITERAL_OK = {"l6_restart.py": 2}


def lane_scripts():
    out = [f for f in sorted(os.listdir(HERE)) if re.fullmatch(r"(e|l)\d[a-z0-9_]*\.py", f)]
    out.append("smoke_backend_rows.py")
    out += [
        os.path.join("vector_lane", f)
        for f in sorted(os.listdir(os.path.join(HERE, "vector_lane")))
        if f.endswith(".py")
    ]
    return out


def test_the_scan_finds_the_lane_scripts():
    names = lane_scripts()
    for want in (
        "e2_hybrid.py",
        "l1_tpc.py",
        "l2_graph.py",
        "l3d_dense.py",
        "l4_tsbs.py",
        "l6_restart.py",
        os.path.join("vector_lane", "engines.py"),
    ):
        assert want in names


@pytest.mark.parametrize("script", lane_scripts())
def test_no_lane_script_names_a_literal_tmp_path(script):
    src = open(os.path.join(HERE, script), encoding="utf-8").read()
    assert src.count("/tmp/") == LITERAL_OK.get(script, 0), (
        f"{script} names a literal /tmp/ path: build it with bench_common.workdir_path(name)"
    )


def _workdir(env_value):
    env = {k: v for k, v in os.environ.items() if k != "BENCH_WORKDIR"}
    if env_value is not None:
        env["BENCH_WORKDIR"] = env_value
    code = "import bench_common as b; print(b.WORKDIR); print(b.workdir_path('e2_arcade'))"
    out = subprocess.run(
        [sys.executable, "-c", code], cwd=HERE, env=env, capture_output=True, text=True, check=True
    ).stdout.split()
    return out


@pytest.mark.parametrize("value", [None, "", "  "])
def test_default_is_tmp_and_paths_are_those_of_before(value):
    assert _workdir(value) == ["/tmp", "/tmp/e2_arcade"]


def test_variable_moves_every_path_and_is_read_once(tmp_path):
    assert _workdir(str(tmp_path)) == [str(tmp_path), str(tmp_path / "e2_arcade")]
    assert _workdir(str(tmp_path) + "/") == [str(tmp_path), str(tmp_path / "e2_arcade")]


def test_adapter_paths_follow_the_variable(tmp_path):
    """The class attributes that hold a path are built at import: with the variable set they sit under it, with the default they are the old paths."""
    code = "import l3d_dense, e2_hybrid; print(l3d_dense.ArcadeEmbedded.DB_PATH); print(e2_hybrid.LadybugE2.PATH)"
    env = {k: v for k, v in os.environ.items() if k != "BENCH_WORKDIR"}
    base = subprocess.run([sys.executable, "-c", code], cwd=HERE, env=env, capture_output=True, text=True)
    if base.returncode != 0:
        pytest.skip("a lane script does not import in this environment: " + base.stderr.strip().splitlines()[-1])
    moved = subprocess.run(
        [sys.executable, "-c", code],
        cwd=HERE,
        env=dict(env, BENCH_WORKDIR=str(tmp_path)),
        capture_output=True,
        text=True,
        check=True,
    )
    assert base.stdout.split() == ["/tmp/l3d_arcade", "/tmp/e2_ladybug"]
    assert moved.stdout.split() == [str(tmp_path / "l3d_arcade"), str(tmp_path / "e2_ladybug")]
