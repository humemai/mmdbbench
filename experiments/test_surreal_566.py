"""Two SurrealDB harness fixes of #566, checked with fakes (no server, no SDK install needed).

1. The SDK's own reconnect (idle socket drop, SDK 3.0.0 `reconnect=True`) is counted through the SDK's
   `subscribe("reconnecting", ...)` event, so `reconnects` and `reconnect_epoch` advance and `sample_kept()` drops the sample.
2. The embedded e2 adapter settles its HNSW index after the driver stops the build timer (`settle_after_build`), bounded, and records the
   same `settle_*` evidence as the served adapter.
"""

import os
import sys
import types

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("BENCH_ONLY_LANES", "l2,l3d")
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import surreal_common  # noqa: E402


class SdkLikeClient:
    """The part of an SDK 3.x websocket connection the harness uses: `subscribe(event, listener)` returning an unsubscriber."""

    def __init__(self, tag=0):
        self.tag = tag
        self.listeners = {}

    def subscribe(self, event, listener):
        self.listeners.setdefault(event, []).append(listener)
        return lambda: self.listeners[event].remove(listener)

    def emit(self, event, *payload):
        for fn in list(self.listeners.get(event, ())):
            fn(*payload)

    def query(self, text):
        client = self

        class Builder:
            def execute(self):
                return [f"rows-from-{client.tag}"]

        return Builder()

    def close(self):
        pass


class Adapter:
    name = "surrealdb_tpc_server"


def test_sdk_internal_reconnect_is_counted_and_discards_the_sample():
    sdk = SdkLikeClient()
    ad = Adapter()
    ad.db = surreal_common.ReconnectingClient(lambda: sdk)
    samples = []
    surreal_common.keep(ad, samples, 1.0)
    # the socket drops while idle; the SDK reconnects by itself and the next query succeeds
    sdk.emit("reconnecting")
    assert ad.db.query("SELECT 1").execute()[-1] == "rows-from-0"
    surreal_common.keep(ad, samples, 999.0)
    surreal_common.keep(ad, samples, 2.0)
    assert samples == [1.0, 2.0]
    assert ad.db.reconnects == 1 and ad.db.reconnect_epoch == 1
    out = {}
    surreal_common.stamp_reconnects(out, ad)
    assert out["reconnects"] == 1


def test_each_sdk_reconnect_counts_once_and_the_harness_retry_still_counts():
    first, second = SdkLikeClient(tag=1), SdkLikeClient(tag=2)
    made = []

    def open_fn():
        c = (first, second)[len(made)] if len(made) < 2 else second
        made.append(c)
        return c

    c = surreal_common.ReconnectingClient(open_fn)
    first.emit("reconnecting")
    first.emit("reconnecting")
    assert c.reconnects == 2
    c.reconnect()  # the harness's own path, on a rebuilt connection
    assert c.reconnects == 3 and c.reconnect_epoch == 3
    assert first.listeners["reconnecting"] == []  # the replaced connection is no longer watched
    second.emit("reconnecting")
    assert c.reconnects == 4


def test_a_client_without_subscribe_is_not_watched():
    class Plain:
        def close(self):
            pass

    c = surreal_common.ReconnectingClient(Plain)
    assert c.reconnects == 0 and c.reconnect_epoch == 0


class FakeEmbeddedDb:
    def __init__(self):
        self.statements = []

    def insert(self, *a, **kw):
        self.statements.append(("insert", a[0]))

    def query(self, sql, vars=None):
        self.statements.append(("query", sql))

        class B:
            def execute(self):
                return [[]]

        return B()


@pytest.fixture
def e2(monkeypatch):
    monkeypatch.setitem(sys.modules, "surrealdb", types.SimpleNamespace(RecordID=lambda t, i: (t, i)))
    import e2_hybrid

    return e2_hybrid


def _build(e2, cls, monkeypatch):
    import numpy as np

    calls = []
    evidence = {"settle_s": 0.5, "settle_probes": 3, "settle_first_ms": 2.0, "settle_last_ms": 1.0}

    def fake_settle(db, table, field, dim, **kw):
        calls.append((table, field, dim))
        return dict(evidence)

    monkeypatch.setattr(surreal_common, "await_hnsw_settled", fake_settle)
    a = object.__new__(cls)
    a.db = FakeEmbeddedDb()
    a.build(np.zeros((2, e2.DIM), dtype="float32"), [(0, 1)])
    return a, calls, evidence


def test_embedded_build_does_not_settle_and_settle_after_build_does(e2, monkeypatch):
    a, calls, evidence = _build(e2, e2.SurrealE2, monkeypatch)
    assert e2.SurrealE2.SETTLE_HNSW is False
    assert calls == []  # build() waits for nothing, so build_s and ingest_s keep their meaning
    assert not hasattr(a, "settle")
    a.settle_after_build()
    assert calls == [("product", "embedding", e2.DIM)]
    assert a.settle == evidence


def test_embedded_settle_is_bounded_and_a_timeout_is_recorded(e2, monkeypatch):
    seen = {}

    def never(db, table, field, dim, deadline_s=None, **kw):
        seen["deadline_s"] = deadline_s
        raise RuntimeError("HNSW index on product.embedding did not settle in 600s")

    monkeypatch.setattr(surreal_common, "await_hnsw_settled", never)
    a = object.__new__(e2.SurrealE2)
    a.db = FakeEmbeddedDb()
    a.settle_after_build()
    assert seen["deadline_s"] == e2.SurrealE2.SETTLE_AFTER_BUILD_DEADLINE_S
    assert a.settle["settle_timeout_s"] == seen["deadline_s"]
    assert "did not settle" in a.settle["settle_error"]


def test_driver_settles_after_the_build_timer_and_before_the_first_search():
    src = open(os.path.join(HERE, "e2_hybrid.py"), encoding="utf-8").read()
    built = src.index('out["build_s"] = round(time.perf_counter() - t0, 2)')
    settled = src.index("b.settle_after_build()")
    copied = src.index('for _k, _v in (getattr(b, "settle", None) or {}).items():')
    assert built < settled < copied


def test_the_served_arm_has_no_after_build_settle(e2, monkeypatch):
    a, calls, _ = _build(e2, e2.SurrealServedE2, monkeypatch)
    n = len(calls)
    a.settle_after_build()
    assert len(calls) == n


def test_sdk_reconnect_during_the_first_timed_query_discards_that_sample():
    sdk = SdkLikeClient()
    ad = Adapter()
    ad.db = surreal_common.ReconnectingClient(lambda: sdk)
    sdk.emit("reconnecting")  # no earlier keep() call
    samples = []
    surreal_common.keep(ad, samples, 999.0)
    surreal_common.keep(ad, samples, 1.0)
    assert samples == [1.0]


def test_served_build_still_settles_inside_the_index_timer(e2, monkeypatch):
    timed = []
    real = e2.bench_common.index_timer

    import contextlib

    @contextlib.contextmanager
    def spy(adapter):
        timed.append("enter")
        with real(adapter):
            yield
        timed.append("exit")

    monkeypatch.setattr(e2.bench_common, "index_timer", spy)
    a, calls, _ = _build(e2, e2.SurrealServedE2, monkeypatch)
    assert len(calls) == 1 and a.settle
    assert timed.count("enter") == 2  # DEFINE INDEX and the settle wait
