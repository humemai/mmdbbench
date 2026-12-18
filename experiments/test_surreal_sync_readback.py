"""The sync mode of a served SurrealDB is read back from its startup log, in the 3.x and the 4.x wording (humemai/mmdbbench#796)."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import surreal_common  # noqa: E402

LOG_3X = """INFO surrealdb::core::kvs::rocksdb: Sync mode: background syncing on interval
INFO surrealdb::core::kvs::rocksdb: Background write-ahead-log flushing: enabled (interval=1000ms)
"""
# read from the v4.1.0 image on 2026-12-18 (`surreal start ... "rocksdb:/tmp/db?sync=1s"`, `?sync=every`, `?sync=never`): `rocksdb:` is a deprecated alias that opens SurrealKV
LOG_4X_BOUNDED = "INFO surrealdb::core::kvs::surrealkv: Sync mode: background syncing on interval (1000ms)\n"
LOG_4X_STRICT = "INFO surrealdb::core::kvs::surrealkv: Sync mode: every transaction commit\n"
LOG_4X_NEVER = "INFO surrealdb::core::kvs::surrealkv: Sync mode: never (handled by the OS)\n"


def test_3x_wording():
    assert surreal_common.sync_readback(LOG_3X) == ("background syncing on interval", 1000)


def test_4x_wording_reads_the_same_values():
    assert surreal_common.sync_readback(LOG_4X_BOUNDED) == ("background syncing on interval", 1000)
    assert surreal_common.sync_readback(LOG_4X_STRICT) == ("every transaction commit", None)
    assert surreal_common.sync_readback(LOG_4X_NEVER) == ("never", None)


def test_the_last_start_of_a_restarted_container_wins():
    assert surreal_common.sync_readback(LOG_4X_STRICT + LOG_4X_BOUNDED) == ("background syncing on interval", 1000)


def test_no_line_is_none_not_a_guess():
    assert surreal_common.sync_readback("INFO nothing\n") == (None, None)


def test_a_4x_interval_is_not_overwritten_by_an_earlier_3x_line():
    log = (
        "Sync mode: background syncing on interval\nBackground write-ahead-log flushing: enabled (interval=1000ms)\n"
        "Sync mode: background syncing on interval (500ms)\n"
    )
    assert surreal_common.sync_readback(log) == ("background syncing on interval", 500)


def test_a_3x_interval_of_an_earlier_start_is_not_the_one_of_the_last_start():
    log = (
        "Sync mode: background syncing on interval\nBackground write-ahead-log flushing: enabled (interval=1000ms)\n"
        "Sync mode: never (handled by the OS)\n"
    )
    assert surreal_common.sync_readback(log) == ("never", None)
