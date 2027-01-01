"""Test setup shared by every test in this directory."""

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import humemdb_pin  # noqa: E402

# A several-client cell goes round its operations for `client_runner.RUN_S`; a test needs one pass, not the registered window.
os.environ.setdefault("MMDB_CLIENTS_RUN_S", "0.2")


def pytest_configure(config):
    config.addinivalue_line(
        "markers",
        "real_throttle_counter: the test reads the host's real package throttle counter (opts out of the stub)",
    )


@pytest.fixture(autouse=True)
def _no_host_throttle_counter(request, monkeypatch):
    """A test that runs the shared queue on a fake clock must not read the host's real package throttle counter (#650): a few real
    milliseconds of throttling over a fake 0.4 s run void the pass, so the test failed on a busy machine and passed alone. The stub
    reads as "no counter". A test that needs the real one is marked `@pytest.mark.real_throttle_counter`."""
    if request.node.get_closest_marker("real_throttle_counter"):
        return
    import shared_queue

    monkeypatch.setattr(shared_queue, "sysfs_throttle_ms", lambda *args, **kwargs: None)


@pytest.fixture(autouse=True)
def _tests_run_on_tmpfs(request, monkeypatch):
    """Tests keep their stores under pytest's tmp_path, which is tmpfs, where `pagecache.evict` rightly refuses (T6). Every test but
    test_pagecache.py, which runs the real drop on ext4, gets a stand-in that reports an empty cache."""
    if request.module.__name__ == "test_pagecache":
        return
    import pagecache

    monkeypatch.setattr(
        pagecache,
        "evict",
        lambda root, **kw: {
            "files": 0,
            "pages_before": 0,
            "pages_after": 0,
            "pages_total": 0,
            "bytes": 0,
            "fs": "test",
        },
    )
    monkeypatch.setattr(
        pagecache,
        "evict_volumes",
        lambda vols, **kw: {
            "files": 0,
            "pages_before": 0,
            "pages_after": 0,
            "pages_total": 0,
            "bytes": 0,
            "fs": "test",
        },
    )


def pytest_collection_modifyitems(items):
    """The LDBC SNB suites run HumemDB at `humemdb_pin.SNB_VERSION` (#1301): their HumemDB tests skip under any other installed release. The workflow runs them again with that one."""
    try:
        import humemdb
    except ImportError:
        return
    if humemdb.__version__ == humemdb_pin.SNB_VERSION:
        return
    files = {"test_graph_snb.py", "test_graph_snb_bi.py", "test_multi_client_snb_reads.py"}
    names = {
        "test_wrong_answer_fails",
        "test_changed_edge_fails_even_with_same_count",
        "test_missing_positive_answer_fails",
        "test_bi_unexpected_refusal_fails",
        "test_updates_with_clients_fill_the_window_where_they_make_a_node",
    }
    for item in items:
        params = getattr(item, "callspec", None)
        humem = params is not None and any(str(v).startswith("humemdb") for v in params.params.values())
        if item.path.name in files and (humem or item.originalname in names):
            item.add_marker(pytest.mark.skip(reason=f"the SNB suites need humemdb {humemdb_pin.SNB_VERSION} (#1301)"))
