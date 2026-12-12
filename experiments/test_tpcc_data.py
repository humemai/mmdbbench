"""The TPC-C generator and its twelve consistency conditions on one warehouse (humemai/mmdbbench#341): no network, no real data."""

import os
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "table_lanes"))
import tpcc_data  # noqa: E402


@pytest.fixture(scope="module")
def tpcc(tmp_path_factory):
    out = str(tmp_path_factory.mktemp("tpcc"))
    return out, tpcc_data.generate(1, "test-seed", out)


def test_tpcc_cardinalities_are_those_of_the_specification(tpcc):
    _, m = tpcc
    r = {k[:-4]: v["rows"] for k, v in m["files"].items()}
    assert (
        r["item"],
        r["warehouse"],
        r["district"],
        r["customer"],
        r["history"],
        r["stock"],
        r["orders"],
        r["new_order"],
    ) == (
        100000,
        1,
        10,
        30000,
        30000,
        100000,
        30000,
        9000,
    )
    assert 5 * 30000 <= r["order_line"] <= 15 * 30000


def test_tpcc_twelve_conditions_hold_and_a_broken_row_is_found(tpcc):
    out, _ = tpcc
    assert tpcc_data.check(1, out) == []
    p = os.path.join(out, "district.tbl")
    good = open(p).read()
    try:
        first = good.split("\n")[0].split("|")
        first[9] = "30001.00"  # D_YTD no longer equals the sum of H_AMOUNT of its customers
        open(p, "w").write("|".join(first) + "\n" + "\n".join(good.split("\n")[1:]))
        bad = tpcc_data.check(1, out)
        assert any(b.startswith("9:") for b in bad) and any(b.startswith("1:") for b in bad)
    finally:
        open(p, "w").write(good)


def test_tpcc_is_deterministic_for_a_seed_and_c_load_follows_the_seed(tpcc, tmp_path):
    _, m = tpcc
    assert tpcc_data.c_load("test-seed") == m["c_load"] and 0 <= m["c_load"] <= 255
    assert tpcc_data.last_name(0) == "BARBARBAR" and tpcc_data.last_name(371) == "PRICALLYOUGHT"
    assert tpcc_data.money(5) == "0.05" and tpcc_data.rate(1234) == "0.1234"


def test_the_tools_have_a_usage_line():
    for tool in ("check_tpch_standin.py", "check_tpcc_data.py"):
        src = open(os.path.join(HERE, "tools", tool), encoding="utf-8").read()
        compile(src, tool, "exec")
        assert "uv run --no-project" in src, tool


def test_the_tpcc_tool_starts():
    r = subprocess.run(
        [sys.executable, "-I", os.path.join(HERE, "tools", "check_tpcc_data.py"), "--help"],
        capture_output=True,
        text=True,
    )
    assert r.returncode == 0
