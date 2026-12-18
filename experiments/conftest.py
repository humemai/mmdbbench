"""Test setup shared by every test in this directory.

HERMETIC RESULTS. The exporter reads untracked overlay directories (dense_mp5_<pin>, e4decomp_<pin>, sparse_mp_<pin>) and the
run log from results/, which a clean checkout does not have. Unless a run names its own BENCH_RESULTS_DIR, the whole session
reads a copy of the 2026-11 fixture (fixtures/publish_2611, pin 261100fix) instead of the developer's results/, so the suite
gives the same answer on a laptop, on mini and in CI.
"""

import atexit
import gzip
import os
import shutil
import tempfile
from pathlib import Path

import pytest

_FIXTURE = Path(__file__).resolve().parent / "fixtures" / "publish_2611" / "results"


def _hermetic_results():
    if os.environ.get("BENCH_RESULTS_DIR"):
        return
    root = Path(tempfile.mkdtemp(prefix="bench-fixture-"))
    atexit.register(shutil.rmtree, root, ignore_errors=True)
    dest = root / "results"
    shutil.copytree(_FIXTURE, dest)
    with gzip.open(dest / "runs.jsonl.gz", "rt") as src, open(dest / "runs.jsonl", "w") as out:
        shutil.copyfileobj(src, out)
    (dest / "runs.jsonl.gz").unlink()
    os.environ["BENCH_RESULTS_DIR"] = str(dest)
    os.environ.setdefault("BENCH_ENGINE_COMMIT", "261100fix")


_hermetic_results()


@pytest.fixture(autouse=True)
def _clean_pin_freshness_report(request, monkeypatch, tmp_path_factory):
    """A landing reads the pin-freshness report (#175). Tests that drive land_stage.main() get a clean, dated one; test_pin_freshness
    tests the gate itself with its own reports."""
    import datetime
    import json

    report = tmp_path_factory.mktemp("pinfresh") / "pin_freshness.json"
    report.write_text(
        json.dumps({"read_on": datetime.datetime.now(datetime.timezone.utc).date().isoformat(), "pins": []})
    )
    monkeypatch.setenv("BENCH_PIN_FRESHNESS_REPORT", str(report))
    import pin_freshness  # some landing tests clear every BENCH_ variable, so the default path is patched too

    monkeypatch.setattr(pin_freshness, "LANDING_REPORT", report)


@pytest.fixture(autouse=True)
def _no_cap_rule_data(request, monkeypatch):
    if request.module.__name__ == "test_cap_rule":
        return
    import cap_rule

    monkeypatch.setitem(cap_rule._CACHE, cap_rule.RULE_JSON, None)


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
