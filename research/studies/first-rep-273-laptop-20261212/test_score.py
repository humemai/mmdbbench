"""Run: uv run --no-project --with pytest python -m pytest test_score.py. A missing ratio must never read as "did not reproduce"."""
import score

ROW = [1.0] * 5


def test_complete_no_effect():
    assert "did not reproduce" in score.read_arm("duckdb_e2", {"U": [ROW], "W": [ROW], "E": [ROW]}, 1.0)


def test_missing_ratio_in_u_is_incomplete():
    r = score.read_arm("duckdb_e2", {"U": [[1.0, None, 1.0, 1.0, 1.0]], "W": [ROW], "E": [ROW]}, 1.0)
    assert r.startswith("incomplete") and "U" in r


def test_condition_not_run_is_incomplete():
    assert score.read_arm("arcadedb_e2", {"U": [], "W": [], "E": []}, None).startswith("incomplete")
    assert score.read_arm("arcadedb_e2", {"U": [ROW], "W": [ROW]}, None).startswith("incomplete")


def test_priming_claim_needs_w():
    u = [[3.0] * 5]
    assert score.read_arm("duckdb_e2", {"U": u, "W": [], "E": [ROW]}, 1.0).startswith("incomplete")
    assert score.read_arm("duckdb_e2", {"U": u, "W": [ROW], "E": [ROW]}, 1.0).startswith("first-run state")


def test_server_arm_has_no_e():
    assert "did not reproduce" in score.read_arm("arcadedb_e2_server", {"U": [ROW], "W": [ROW]}, None)


def test_one_slow_block_is_not_reproduced():
    u = [[3.0] * 5, [1.0] * 5, [1.0] * 5]   # median over blocks is 1 in every metric
    assert "did not reproduce" in score.read_arm("duckdb_e2", {"U": u, "W": [ROW], "E": [ROW]}, 1.0)
    assert score.read_arm("duckdb_e2", {"U": [[3.0] * 5] * 2 + [ROW], "W": [ROW], "E": [ROW]}, 1.0).startswith("first-run state")


def test_failed_prime_is_incomplete():
    r = score.read_arm("duckdb_e2", {"U": [ROW], "W": [ROW], "E": [ROW]}, 1.0, prime_failed={"W"})
    assert r.startswith("incomplete") and "W" in r
