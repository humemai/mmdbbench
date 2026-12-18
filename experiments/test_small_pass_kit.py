"""The kit of the next small pass (research/studies/small-pass-20261218, humemai/mmdbbench#794) against the roster of small_pass.py."""

import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.join(HERE, "..", "research", "studies", "small-pass-20261218")
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import small_pass as sp  # noqa: E402

LANE_VAR = {
    "table": "TL_BACKENDS",
    "document": "DL_BACKENDS",
    "graph": "GL_BACKENDS",
    "key_value": "KV_BACKENDS",
    "lifecycle": "LL_BACKENDS",
    "text_search": "TX_BACKENDS",
    "time_series": "TS_BACKENDS",
    "vector": "VEC_ARMS",
}


def config():
    out = {}
    for line in open(os.path.join(KIT, "config.env"), encoding="utf-8"):
        m = re.match(r'^([A-Z_0-9]+)=(?:"([^"]*)"|([^\s#]+))', line.strip())
        if m:
            out[m.group(1)] = m.group(2) if m.group(2) is not None else m.group(3)
    return out


def test_every_lane_passes_the_engines_of_the_roster_explicitly():
    c = config()
    for lane, var in LANE_VAR.items():
        assert c[var] == sp.backends(lane), (lane, var)


def test_the_cross_model_lane_is_out_until_its_small_set_exists():
    assert "cross_model" not in config()["LANES"].split() and "cross" not in config()["LANES"]


def test_the_scripts_parse():
    assert subprocess.run(["bash", "-n", os.path.join(KIT, "run_ab.sh")]).returncode == 0
    for f in ("calib_reuse.py", "dry_run.py", "smoke_check.py"):
        compile(open(os.path.join(KIT, f), encoding="utf-8").read(), f, "exec")


def test_the_two_embedded_arcadedb_wheels_are_named_and_differ():
    c = config()
    assert (
        c["JVM_WHEEL"] == "arcadedb-jvm==" + c["ARCADEDB_VERSION"]
        and c["NATIVE_WHEEL"] == "arcadedb==" + c["ARCADEDB_VERSION"]
    )
    assert (
        c["KV_ARCADE_PACKAGE"] == c["JVM_WHEEL"]
    )  # the key-value wrapper defaults to the native wheel, the driver holds the JVM one
    import arcadedb_build as ab

    assert c["ARCADEDB_VERSION"] == ab.RELEASE
    native = set(c["NATIVE_EMBEDDED_BACKENDS"].split(","))
    assert "arcadedb_embedded_native" in native and ab.VERSIONS["key_value"][("embedded", "native")] in native


def test_the_reused_calibration_names_only_engines_whose_pins_did_not_move():
    reuse = set(config()["CALIB_REUSE_ENGINES"].split(","))
    assert reuse <= {"arcadedb_embedded", "postgresql", "duckdb"}


def test_the_seal_matches_when_there_is_one():
    p = os.path.join(KIT, "SHA256SUMS")
    if not os.path.exists(p) or not open(p).read().strip():
        return
    assert subprocess.run(["sha256sum", "--quiet", "-c", "SHA256SUMS"], cwd=KIT).returncode == 0
