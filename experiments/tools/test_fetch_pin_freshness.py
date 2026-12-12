"""Test of fetch_pin_freshness.sh with a stub `gh` and `uv`: the newest run with an artifact wins, a run without one is skipped, and a failure leaves the
file that was there alone (humemai/mmdbbench#175, item 2)."""

import os
import stat
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "fetch_pin_freshness.sh"


@pytest.fixture()
def stubs(tmp_path):
    bin_ = tmp_path / "bin"
    bin_.mkdir()

    def put(name, body):
        p = bin_ / name
        p.write_text("#!/bin/bash\n" + textwrap.dedent(body))
        p.chmod(p.stat().st_mode | stat.S_IEXEC)

    put(
        "gh",
        """
        # RUNS: the ids `gh run list` prints; HAS_ARTIFACT: the one id whose download works
        if [ "$2" = list ]; then printf '%s' "$RUNS"; exit 0; fi
        if [ "$2" = download ]; then
          id="$3"; shift 3
          while [ $# -gt 0 ]; do [ "$1" = -D ] && dir="$2"; shift; done
          [ "$id" = "$HAS_ARTIFACT" ] || exit 1
          mkdir -p "$dir"; printf '{"read_on": "2026-12-07", "pins": []}' > "$dir/pin_freshness.json"; exit 0
        fi
        exit 2
        """,
    )
    put("uv", f'shift 3\nexec {sys.executable} "$@"\n')
    return bin_


def _run(stubs, out, runs, has):
    env = {
        "PATH": f"{stubs}:{os.environ['PATH']}",
        "RUNS": runs,
        "HAS_ARTIFACT": has,
        "HOME": os.environ.get("HOME", "/"),
    }
    return subprocess.run(["bash", str(SCRIPT), str(out)], capture_output=True, text=True, env=env, timeout=60)


def test_the_newest_run_with_an_artifact_is_written(stubs, tmp_path):
    out = tmp_path / "results" / "pin_freshness.json"
    done = _run(stubs, out, "301\n300\n299\n", "300")
    assert done.returncode == 0, done.stderr
    assert "run 300, read on 2026-12-07" in done.stdout and '"read_on": "2026-12-07"' in out.read_text()
    assert not list(out.parent.glob("*.new"))


def test_no_run_and_no_artifact_fail_and_keep_the_old_file(stubs, tmp_path):
    out = tmp_path / "pin_freshness.json"
    out.write_text("old")
    assert _run(stubs, out, "", "1").returncode == 1 and out.read_text() == "old"
    done = _run(stubs, out, "5\n4\n", "9")
    assert done.returncode == 1 and "NO REPORT: none of the last runs" in done.stderr and out.read_text() == "old"


def test_the_script_parses_and_land_stage_names_it():
    assert subprocess.run(["bash", "-n", str(SCRIPT)]).returncode == 0
    with open(os.path.join(os.path.dirname(HERE), "land_stage.py"), encoding="utf-8") as f:
        assert "tools/fetch_pin_freshness.sh" in f.read()
