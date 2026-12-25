"""The DuckDB copy on a HumemDB row (`humemdb_copy.copy_bytes`) and the harness's check reads that must not build it (humemai/mmdbbench#1017)."""

import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "table_lanes"))
import humemdb_copy  # noqa: E402


def test_copy_bytes_counts_every_duckdb_file_and_nothing_else(tmp_path):
    assert humemdb_copy.copy_bytes(str(tmp_path / "absent")) is None  # not measured is not "no copy"
    assert humemdb_copy.copy_bytes(str(tmp_path)) == 0
    (tmp_path / "a.humemdb").write_bytes(b"x" * 100_000)
    assert humemdb_copy.copy_bytes(str(tmp_path)) == 0
    (tmp_path / "a.humemdb-duckdb").write_bytes(b"x" * 100_000)
    one = humemdb_copy.copy_bytes(str(tmp_path))
    assert one >= 100_000
    (tmp_path / "a.humemdb-duckdb.wal").write_bytes(b"x" * 100_000)
    assert humemdb_copy.copy_bytes(str(tmp_path)) >= one + 100_000


def test_the_check_reads_of_humemdb_are_inside_a_transaction_block(tmp_path):
    pytest.importorskip("humemdb")
    import table_engines as te

    eng = te.ENGINES["humemdb"](cpus="0-1", mem_gb=1)
    eng.probe_open(str(tmp_path))
    with eng.check_reads():
        assert eng.cx.in_transaction
    assert not eng.cx.in_transaction
    eng.close()
