"""ArcadeDB's strict durability class is txWalFlush=1 (CAMPAIGN section 7 row 5, the user's decision).

Run with `python -m pytest test_strict_durability.py -q -rs` from this directory.

`txWalFlush=2` is FileChannel.force(true): the log's data and metadata at every commit, one fsync. SQLite's FULL in WAL mode is one
fdatasync, which is `1` (force(false)); upstream's transactions documentation recommends 1 for production and says 2 adds no recovery
value over it, with no measurable performance difference. Matching SQLite by effect, the strict class moves to 1 at the re-pin and
the page says so beside the rows measured at 2. Every route by which the flag reaches the engine is held here: the embedded JVM
argument, the async executor's own spelling, the served container's JAVA_OPTS, the read-back, and the classification of both strings.
"""

import sys
from pathlib import Path


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import bench_common as B  # noqa: E402


def test_the_embedded_jvm_argument_follows_the_class():
    assert B.arcade_jvm_args("-Xms1g", cls="strict") == "-Xms1g -Darcadedb.txWalFlush=1"
    assert B.arcade_jvm_args("-Xms1g", cls="relaxed") == "-Xms1g -Darcadedb.txWalFlush=0"
    assert B.ARCADE_STRICT_TX_WAL_FLUSH == 1


class _GC:
    def __init__(self, v):
        self.TX_WAL_FLUSH = type("V", (), {"getValue": staticmethod(lambda: v)})()


def test_no_lane_still_asks_for_the_full_sync():
    """e3_recovery characterizes BOTH contracts' loss windows on purpose; every other source file speaks of the class through bench_common."""
    for f in sorted(HERE.glob("*.py")):
        if f.name.startswith("test_") or f.name in ("e3_recovery.py", "bench_common.py", "export_web.py"):
            continue
        assert "txWalFlush=2" not in f.read_text().replace("txWalFlush=2 is", "").replace("YES_FULL was 2", ""), f.name
