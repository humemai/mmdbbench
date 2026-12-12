"""Every file the landing tools read from the bench host is served there on cores 18,19 at nice 19 (humemai/mmdbbench#230).

The real `scp` runs; the `ssh` it would reach is a stand-in on PATH that writes down its arguments and fails, so nothing leaves the machine.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

EXPERIMENTS = Path(__file__).resolve().parent
sys.path.insert(0, str(EXPERIMENTS))
sys.path.insert(0, str(EXPERIMENTS / "tools"))
import land_stage as L  # noqa: E402
import merge_fourarm_rows as M  # noqa: E402

WRAPPER = EXPERIMENTS / "tools" / "pinned_ssh.sh"
PINNED = "exec taskset -c 18,19 nice -n 19 /usr/lib/openssh/sftp-server"
NOHOST = "nohost.invalid"
needs_scp = pytest.mark.skipif(not shutil.which("scp"), reason="no scp on this machine")


@pytest.fixture
def ssh_log(tmp_path, monkeypatch):
    """A stand-in `ssh` first on PATH. The file it returns holds one argument per line, each call ended by a line `== end`."""
    log = tmp_path / "ssh-argv"
    fake = tmp_path / "bin" / "ssh"
    fake.parent.mkdir()
    fake.write_text(f'#!/bin/sh\n{{ printf "%s\\n" "$@"; echo "== end"; }} >> "{log}"\nexit 1\n')
    fake.chmod(0o755)
    monkeypatch.setenv("PATH", f"{fake.parent}{os.pathsep}{os.environ['PATH']}")
    # a plain scp does not look ssh up on PATH, so a regression would reach whatever host is named: name one that does not exist
    monkeypatch.setattr(L, "HOST", NOHOST)
    monkeypatch.setattr(M, "HOST", NOHOST)
    return log


def calls(log):
    assert log.exists(), "scp did not use the pinned wrapper: the stand-in ssh was never called"
    return [c.strip().splitlines() for c in log.read_text().split("== end") if c.strip()]


def assert_pinned(argv):
    assert argv[-3:] == ["--", NOHOST, PINNED], argv
    assert "-s" not in argv, argv  # the subsystem request would start the server unpinned


@needs_scp
def test_a_copy_land_stage_makes_starts_a_pinned_server_on_the_host(ssh_log, tmp_path):
    r = L.sh(["scp", "-q", f"{NOHOST}:~/results/mp_*.json", str(tmp_path)], check=False)
    assert r.returncode != 0
    [argv] = calls(ssh_log)
    assert_pinned(argv)


@needs_scp
def test_the_overlay_pull_is_pinned_for_every_pattern(ssh_log, tmp_path):
    L.pull_overlay_arm("fp32", "abc123def", "abc123def", results=tmp_path)
    got = calls(ssh_log)
    assert len(got) == 4  # two sizes, two file names
    for argv in got:
        assert_pinned(argv)


@needs_scp
def test_merge_fourarm_rows_pull_is_pinned(ssh_log, tmp_path, monkeypatch):
    monkeypatch.setattr(
        sys, "argv", ["merge_fourarm_rows.py", "--pull", "abc123def", "--out", str(tmp_path / "out.jsonl")]
    )
    with pytest.raises(SystemExit):
        M.main()
    got = calls(ssh_log)
    assert got
    for argv in got:
        assert_pinned(argv)


@pytest.mark.parametrize(
    "argv", [[], ["--", "mini", "scp -f x"], ["-x", "mini", "cat x"], ["-s", "--", "mini", "other"]]
)
def test_a_call_that_is_not_scps_server_request_is_refused_and_never_reaches_the_host(ssh_log, argv):
    r = subprocess.run([str(WRAPPER), *argv], capture_output=True, text=True)
    assert r.returncode == 255 and "unpinned" in r.stderr, (r.returncode, r.stderr)
    assert not ssh_log.exists()


def test_land_stage_has_no_copy_that_goes_around_sh():
    src = (EXPERIMENTS / "land_stage.py").read_text(encoding="utf-8")
    assert 'subprocess.run(["scp"' not in src and 'check_call(["scp"' not in src
