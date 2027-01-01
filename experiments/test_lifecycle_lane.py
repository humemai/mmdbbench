"""The lifecycle lane harness (experiments/lifecycle_lane): the parameters against the design page, the seeded schedule, the model against an independent replay, the
acknowledgement log, the invariants INV1 to INV8 on constructed states, real kills of a worker process holding SQLite (including four test doubles with a deliberate
fault that the oracle must catch), the growth life and its measurements, the durability table against section 6.6, the shared passes reused, and the registration.

Offline and fast: no docker, no server, no JVM. The kills are SIGKILLs of worker processes that the test starts, by their pids. DuckDB runs only where the package
is installed (CI has none; `lifecycle_cli.py smoke` covers it).
"""

import argparse
import inspect
import json
import os
import re
import sys
import time
import types

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
LL = os.path.join(HERE, "lifecycle_lane")
TL = os.path.join(HERE, "table_lanes")
for p_ in (LL, TL):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import lifecycle_cells as lc  # noqa: E402
import lifecycle_cli  # noqa: E402
import lifecycle_data as data  # noqa: E402
import lifecycle_engines as le  # noqa: E402
import lifecycle_kill as kill  # noqa: E402
import lifecycle_oracle as oracle  # noqa: E402
import lifecycle_series as series  # noqa: E402
import table_analyze as analyze  # noqa: E402
import table_core as core  # noqa: E402
import table_driver as driver  # noqa: E402

DESIGN = open(os.path.join(HERE, "..", "docs", "next-design.md"), encoding="utf-8").read()
PREREG = open(os.path.join(LL, "PREREG-lifecycle-lane.md"), encoding="utf-8").read()

SMALL = data.Params(
    n=600,
    dim=8,
    batch=20,
    steps=3,
    mix=(10, 10, 5),
    expire_steps=(3,),
    maintain_steps=(1, 2, 3),
    checkpoint_steps=(1, 2, 3),
    restart_steps=(),
    timed_per_kind=5,
)


@pytest.fixture
def lanes():
    old = (core.HARNESS, list(core.LANES), list(core.OLTP_LANES), driver.CLI)
    lifecycle_cli.setup()
    yield
    core.HARNESS = old[0]
    core.use_lanes(old[1], old[2])
    driver.CLI = old[3]


def reference_replay(sched, k):
    """An independent replay: a plain dict and the date predicate, no digests, no cursor."""
    live = {}
    for o in sched.ops[:k]:
        if o["k"] == "insert":
            live.update({i: 0 for i in range(o["lo"], o["hi"])})
        elif o["k"] == "update":
            assert o["id"] in live and o["ver"] == live[o["id"]] + 1
            live[o["id"]] = o["ver"]
        elif o["k"] == "delete":
            del live[o["id"]]
        elif o["k"] == "expire":
            for i in [i for i in live if data.date_of(sched.params.seed, i) < o["cutoff"]]:
                del live[i]
    return live


# ---------------------------------------------------------------- the design page and the parameters agree


def test_parameters_match_the_design():
    p = data.Params(n=1)
    assert (
        p.mix == (10, 2, 1)
        and p.steps == 10
        and p.batch == 100
        and p.timed_per_kind == 1000
        and p.k == 10
        and p.queries == 100
    )
    assert (
        p.expire_steps == (3, 6, 9)
        and p.maintain_steps == (5, 10)
        and p.restart_steps == (5, 10)
        and p.expire_share == 1
    )
    assert data.PROFILES["small"]["n"] == 1_000_000 and data.PROFILES["large"]["n"] == 3_000_000
    for needle in (
        "The ratio 10 : 2 : 1",
        "batches of 100",
        "1,000 single-row operations per kind per step",
        "at steps 3, 6 and 9",
        "after steps 5 and 10",
        "One life of the first three growth steps is killed at 10 seeded points",
        "INV8",
        "does not apply",
        "unbuffered `write()`",
    ):
        assert needle in DESIGN, needle
    assert core.SEED == data.SEED == 20261203
    assert data.WINDOWS == ("batch insert", "update", "delete batch", "maintenance", "index build or checkpoint")


def test_standin_is_labelled_everywhere(tmp_path):
    man = data.write_inputs(str(tmp_path / "d"), "smoke", log=lambda *_: None)
    assert (
        man["kind"] == "standin"
        and man["source"]["kind"] == "standin"
        and data.KIND == "standin"
        and "standin" in man["dataset"]
    )
    assert set(man["files"]) == {"schedule-growth.jsonl.gz", "schedule-kill.jsonl.gz"}
    assert man["source"]["attributes"] == ["court_full_name", "court_jurisdiction", "court_type", "date_filed"]
    s = data.read_schedule(str(tmp_path / "d"), "growth")
    assert len(s) == man["files"]["schedule-growth.jsonl.gz"]["ops"]
    assert all(name.startswith("Standin Court") for name, _, _ in data.COURTS)


# ---------------------------------------------------------------- the schedule


def test_schedule_is_seeded_and_the_file_is_the_same_bytes(tmp_path):
    a, b, c = (
        data.generate(SMALL),
        data.generate(SMALL),
        data.generate(
            data.Params(
                **{
                    **SMALL.as_dict(),
                    "seed": 7,
                    "mix": (10, 10, 5),
                    "expire_steps": (3,),
                    "maintain_steps": (1, 2, 3),
                    "checkpoint_steps": (1, 2, 3),
                    "restart_steps": (),
                }
            )
        ),
    )
    assert a.ops == b.ops and a.ops != c.ops
    for name, s in (("a", a), ("b", b)):
        s.write(str(tmp_path / name))
    assert core.sha256_file(str(tmp_path / "a")) == core.sha256_file(str(tmp_path / "b"))
    back = data.Schedule.read(str(tmp_path / "a"))
    assert back.ops == a.ops and back.params == a.params


def test_schedule_follows_the_mix_and_the_step_plan():
    p = data.Params(n=2000, dim=8, batch=100, steps=10, mix=(10, 2, 1))
    s = data.generate(p)
    assert [o["n"] for o in s.ops] == list(range(len(s)))
    live = 0
    for st in range(1, 11):
        ops = s.step_ops(st)
        ins = [o for o in ops if o["k"] == "insert"]
        assert sum(o["hi"] - o["lo"] for o in ins) == 200 and all(o["hi"] - o["lo"] <= 100 for o in ins)
        assert ins[0]["lo"] == (st - 1) * 200
        live += 200
        n_up = sum(1 for o in ops if o["k"] == "update")
        assert n_up == round(live * 0.02)
        live -= sum(1 for o in ops if o["k"] == "delete") + 0
        assert [o["k"] for o in ops if o["k"] in ("expire",)] == (["expire"] if st in (3, 6, 9) else [])
        assert [o["k"] for o in ops if o["k"] == "maintain"] == (["maintain"] if st in (5, 10) else [])
        live = len(data.Model(s).after(s.ops.index(ops[-1]) + 1))
    assert {o["k"] for o in s.ops} == {"insert", "update", "delete", "expire", "maintain"}


def test_the_mix_is_a_parameter():
    a, b = (
        data.generate(data.Params(n=2000, steps=3, mix=(10, 2, 1))),
        data.generate(data.Params(n=2000, steps=3, mix=(10, 5, 5))),
    )

    def count(s, k):
        return sum(1 for o in s.ops if o["k"] == k)

    assert (
        count(b, "update") > 2 * count(a, "update")
        and count(b, "delete") > 4 * count(a, "delete")
        and count(a, "insert") == count(b, "insert")
    )


def test_timed_sample_is_a_seeded_subset_in_the_same_order():
    p = data.Params(n=20000, dim=8, steps=2, mix=(50, 10, 5), timed_per_kind=1000, expire_steps=(), maintain_steps=())
    s = data.generate(p)
    ups = [o for o in s.step_ops(2) if o["k"] == "update"]
    assert len(ups) > 1000 and sum(o["t"] for o in ups) == 1000
    small = [o for o in s.step_ops(1) if o["k"] == "delete"]
    assert sum(o["t"] for o in small) == min(1000, len(small))
    assert [o["n"] for o in s.ops] == sorted(o["n"] for o in s.ops)  # timed or not, the order of the operations is one
    again = data.generate(p)
    assert [o["t"] for o in again.ops] == [o["t"] for o in s.ops]


def test_expire_cutoff_removes_about_one_percent_by_date():
    s = data.generate(data.Params(n=3000, dim=8, steps=3, mix=(34, 2, 1)))
    j = next(o["n"] for o in s.ops if o["k"] == "expire")
    before, after = reference_replay(s, j), reference_replay(s, j + 1)
    gone = len(before) - len(after)
    assert 0 < gone <= round(len(before) * 0.01)
    assert all(data.date_of(s.params.seed, i) >= s.ops[j]["cutoff"] for i in after)


# ---------------------------------------------------------------- the model


def test_model_equals_an_independent_replay_at_every_checked_number():
    s = data.generate(
        data.Params(n=1500, dim=8, batch=50, steps=6, mix=(17, 4, 3), expire_steps=(3, 6), maintain_steps=(5,))
    )
    m = data.Model(s)
    for k in sorted({0, 1, 7, len(s) // 3, len(s) // 2, len(s) - 1, len(s), 5, 3}):
        assert m.after(k) == reference_replay(s, k), k  # forwards and backwards (the cursor rewinds)
        assert m.digest_of(m.after(k)) == m.digest_after[k]
    assert m.writes_after[len(s)] == sum(1 for o in s.ops if o["k"] in data.WRITE_KINDS)
    assert m.ledger_a(len(s)) == data.LEDGER_BASE + m.writes_after[len(s)]
    assert m.inserted_hi(len(s)) == 1500 and m.effect(0) == {i: 0 for i in range(0, 50)}
    # one change to one version changes the digest
    st = dict(m.after(len(s)))
    i = next(iter(st))
    st[i] += 1
    assert m.digest_of(st) != m.digest_after[len(s)]


def test_rows_are_a_function_of_seed_id_and_version():
    r0, r1 = data.derive(1, 5, 0, 8), data.derive(1, 5, 1, 8)
    assert (
        r0 == data.derive(1, 5, 0, 8) and r0[5] == r1[5] and r0[6] != r1[6]
    )  # the date never changes, the vector does
    assert data.derive(2, 5, 0, 8) != r0
    assert data.check_row(1, r0, 8) == [] and data.check_row(
        1, (5, 1, *r0[2:]), 8
    )  # a row that says version 1 with the attributes of version 0
    assert "vector" in data.check_row(1, (*r1[:6], r0[6]), 8)


def test_numpy_twin_of_the_vector_is_bit_equal():
    import numpy as np

    ids, vers = [0, 3, 99, 12345], [0, 1, 7, 2]
    m = data.vectors_np(5, ids, vers, 12)
    for k, (i, v) in enumerate(zip(ids, vers)):
        assert m[k].tobytes() == data.vector_of(5, i, v, 12) and np.isfinite(m[k]).all()


def test_exact_topk_matches_a_brute_force_and_breaks_ties_by_id():
    p = data.Params(n=300, dim=6)
    state = {i: i % 3 for i in range(300)}
    qs, fl = data.query_vectors(p.seed, 5, 6)
    got = lc.exact_topk(p, state, qs, fl, 10)
    for q, f, g in zip(qs, fl, got):
        cand = [
            (sum((a - b) ** 2 for a, b in zip(struct_vec(p, i, v), q)), i)
            for i, v in state.items()
            if data.COURTS[data.court_of(p.seed, i, v)][2] == f
        ]
        assert g == [i for _, i in sorted(cand)[:10]]


def struct_vec(p, i, v):
    import struct

    return struct.unpack(f"<{p.dim}f", data.vector_of(p.seed, i, v, p.dim))


# ---------------------------------------------------------------- the acknowledgement log


def test_ack_log_is_unbuffered_and_counts_per_segment(tmp_path):
    path = str(tmp_path / "ack.log")
    log = oracle.AckLog(path)
    log.ack(0)
    assert open(path).read() == "0\n"  # visible to another reader at once, with no close or flush
    log.ack(1)
    log.ack(2)
    assert oracle.acked_count(path) == 3 and oracle.contiguous(path)
    log.restart(1)  # the restart check found only the first operation present
    assert oracle.acked_count(path) == 1  # a loss is counted once: the baseline is what the check found present
    log.ack(1)
    assert oracle.acked_count(path) == 2 and oracle.read_acks(path) == [(0, [0, 1, 2]), (1, [1])]
    log.close()


def test_an_operation_is_acknowledged_only_after_the_engine_returned_success(tmp_path):
    s = data.generate(SMALL)
    ops = [dict(o) for o in s.ops]
    ops[1] = dict(ops[1], lo=ops[0]["lo"], hi=ops[0]["hi"])  # a second insert of the same ids: the engine refuses it
    bad = data.Schedule(SMALL, ops)
    with pytest.raises(RuntimeError):
        kill.run_life(bad, "sqlite", "strict", str(tmp_path / "life"), [], dim=8, model=data.Model(s))
    assert oracle.read_acks(str(tmp_path / "life" / "ack.log")) == [(0, [0])]


# ---------------------------------------------------------------- the invariants on constructed states


@pytest.fixture(scope="module")
def mdl():
    return data.Model(data.generate(SMALL))


def test_a_torn_ledger_of_an_engine_with_no_transaction_is_a_counted_result_and_not_a_failure(mdl):
    p = 3
    a = mdl.ledger_a(p) - 1  # the record statement was applied and the ledger statement was not
    ledger = (a, data.LEDGER_TOTAL - a)
    opened = {"ok": True, "s": 0.1, "manual": False}
    for no_txn, status in ((False, "fail"), (True, "result")):
        inv = oracle.check_invariants(mdl, mdl.after(p), [], ledger, p, p, "strict", opened, no_txn=no_txn)
        assert (
            inv["invariants"]["INV4"]["status"] == status
            and inv["invariants"]["INV4"]["torn"] == 1
            and ("INV4" in oracle.failures(inv)) == (not no_txn)
        )


def test_the_summary_of_an_engine_with_no_transaction_reports_the_torn_count():
    kills = [
        {"invariants": {"INV2": {"lost_writes": 0}}, "failures": [], "torn": 1},
        {"invariants": {"INV2": {"lost_writes": 0}}, "failures": [], "torn": 0},
    ]
    assert (
        kill.summary(kills, "strict", True)
        == "no loss in 2 kills; torn in 1 of 2 kills (1 torn parts): no multi-statement transaction"
    )
    assert kill.summary(kills, "strict") == "no loss in 2 kills"


def check(m, state, acked, issued, klass="strict", ledger=None, bad=(), native=None, vector=None):
    k = max(0, min(len(m.ops), acked))
    a = m.ledger_a(k) if ledger is None else ledger
    return oracle.check_invariants(
        m,
        state,
        list(bad),
        (a, data.LEDGER_TOTAL - a),
        acked,
        issued,
        klass,
        {"ok": True, "s": 0.01},
        native=native,
        vector=vector,
    )


def test_a_complete_prefix_passes_everything(mdl):
    k = len(mdl.ops) // 2
    r = check(mdl, dict(mdl.after(k)), k, k, "strict", native={"status": "ok", "form": "x"})
    assert (
        oracle.failures(r) == []
        and r["invariants"]["INV2"]["lost_writes"] == 0
        and r["invariants"]["INV8"]["unacked_present"] == 0
    )
    assert r["invariants"]["INV6"]["status"] == "does not apply" and r["invariants"]["INV7"]["status"] == "pass"


def test_a_lost_acknowledged_suffix_is_a_failure(mdl):
    k, lost = 40, 6
    state = dict(mdl.after(k - lost))
    r = check(mdl, state, k, k, "strict", ledger=mdl.ledger_a(k - lost))
    assert oracle.failures(r) == ["INV2"] and r["invariants"]["INV2"]["status"] == "fail"
    assert r["invariants"]["INV2"]["lost_suffix_ops"] == lost and r["invariants"]["INV3"]["prefix"] == k - lost
    assert r["invariants"]["INV2"]["lost_writes"] == mdl.writes_after[k] - mdl.writes_after[k - lost]


def test_an_unacknowledged_operation_that_is_present_is_counted_and_allowed(mdl):
    r = check(mdl, dict(mdl.after(31)), 30, 31, "strict", ledger=mdl.ledger_a(31))
    assert oracle.failures(r) == [] and r["invariants"]["INV8"]["unacked_present"] == 1


def test_a_gap_is_a_failure(mdl):
    k = next(j for j in range(30, len(mdl.ops)) if mdl.ops[j]["k"] == "update")
    state = dict(mdl.after(k + 6))
    victim = mdl.ops[k]["id"]
    state[victim] = mdl.ops[k]["ver"] - 1  # one earlier update is missing while later operations are present
    r = check(mdl, state, k + 6, k + 6, "strict", ledger=mdl.ledger_a(k + 6))
    assert "INV3" in oracle.failures(r) and r["invariants"]["INV3"]["status"] == "fail"


def test_a_partly_present_batch_is_torn(mdl):
    j = 1  # the second insert batch: half of it present, its ledger move absent
    state = dict(mdl.after(j))
    eff = sorted(mdl.effect(j))
    state.update({i: 0 for i in eff[: len(eff) // 2]})
    r = check(mdl, state, j, j + 1, "strict", ledger=mdl.ledger_a(j))
    assert (
        "INV4" in oracle.failures(r) and r["diagnosis"]["torn_op"] == j and r["diagnosis"]["torn_part"] == len(eff) // 2
    )


def test_a_row_with_mixed_versions_and_a_broken_ledger_are_torn(mdl):
    k = len(mdl.ops) // 2
    state = dict(mdl.after(k))
    assert "INV4" in oracle.failures(check(mdl, state, k, k, bad=[next(iter(state))]))
    r = check(mdl, state, k, k, ledger=mdl.ledger_a(k) + 1)
    assert r["invariants"]["INV4"]["ledger_ok"] is False and "INV4" in oracle.failures(r)


def test_a_deleted_id_that_comes_back_fails_l5(mdl):
    j = next(j for j in range(len(mdl.ops)) if mdl.ops[j]["k"] == "delete" and j > 40)
    gone = mdl.ops[j]["id"]
    state = dict(mdl.after(j + 8))
    state[gone] = 0
    r = check(mdl, state, j + 8, j + 8, ledger=mdl.ledger_a(j + 8))
    assert r["invariants"]["INV5"]["status"] == "fail" and gone in r["invariants"]["INV5"]["ids"]


def _delete_case(mdl):
    """An acknowledged delete at j whose id is still present in a state that has the operations after it (not a prefix of the issued order)."""
    for j in range(41, len(mdl.ops) - 4):
        op = mdl.ops[j]
        if op["k"] == "delete" and op["id"] in mdl.after(j) and op["id"] not in mdl.after(j + 3):
            gone, version = op["id"], mdl.after(j)[op["id"]]
            state = dict(mdl.after(j + 3))
            state[gone] = version
            return j, j + 3, state, gone
    raise AssertionError("the schedule has no delete to build the case from")


def _inv5(mdl, rule, window, age_of_delete, klass="bounded"):
    j, acked, state, gone = _delete_case(mdl)
    a = mdl.ledger_a(acked)
    ages = {k: 5.0 for k in range(acked)}
    ages[j] = age_of_delete
    return gone, oracle.check_invariants(
        mdl,
        state,
        [],
        (a, data.LEDGER_TOTAL - a),
        acked,
        acked,
        klass,
        {"ok": True, "s": 0.01},
        window=window,
        ack_ages_ms=ages,
        inv5_rule=rule,
    )


def test_inv5_window_rule_a_delete_lost_inside_the_window_is_inv2_not_inv5(mdl):
    j, acked, state, gone = _delete_case(mdl)
    assert oracle.diagnose(mdl, state, acked, acked)["prefix"] is None
    gone, r = _inv5(mdl, oracle.INV5_RULE_WINDOW, ("time", 1000), 10.0)
    inv = r["invariants"]
    assert inv["INV5"]["status"] == "pass" and gone not in inv["INV5"]["ids"]
    assert inv["INV2"]["window_fits"] is True and inv["INV2"]["status"] == "pass"
    assert inv["INV2"]["lost_deletes_in_window"] == 1 and gone in inv["INV2"]["lost_delete_ids"]
    _, orig = _inv5(mdl, oracle.INV5_RULE_ORIGINAL, ("time", 1000), 10.0)
    assert (
        inv["INV2"]["lost_writes"] == orig["invariants"]["INV2"]["lost_writes"] + 1
    )  # counted where the published sums read


def test_inv5_window_rule_a_delete_older_than_the_window_that_is_present_is_inv5(mdl):
    j, acked, state, gone = _delete_case(mdl)
    assert oracle.diagnose(mdl, state, acked, acked)["prefix"] is None
    gone, r = _inv5(mdl, oracle.INV5_RULE_WINDOW, ("time", 1000), 5000.0)
    assert r["invariants"]["INV5"]["status"] == "fail" and gone in r["invariants"]["INV5"]["ids"]
    # a window that cannot be checked, and the strict class, excuse nothing
    assert _inv5(mdl, oracle.INV5_RULE_WINDOW, ("unverified", None), 10.0)[1]["invariants"]["INV5"]["status"] == "fail"
    assert (
        _inv5(mdl, oracle.INV5_RULE_WINDOW, ("time", 1000), 10.0, "strict")[1]["invariants"]["INV5"]["status"] == "fail"
    )


def test_inv5_original_rule_is_unchanged_and_the_default(mdl):
    j, acked, state, gone = _delete_case(mdl)
    assert oracle.diagnose(mdl, state, acked, acked)["prefix"] is None
    gone, r = _inv5(mdl, oracle.INV5_RULE_ORIGINAL, ("time", 1000), 10.0)
    assert r["invariants"]["INV5"]["status"] == "fail" and gone in r["invariants"]["INV5"]["ids"]
    assert "lost_deletes_in_window" not in r["invariants"]["INV2"] and "rule" not in r["invariants"]["INV5"]
    with pytest.raises(ValueError, match="no rule"):
        _inv5(mdl, "nope", ("time", 1000), 10.0)
    assert inspect.signature(oracle.check_invariants).parameters["inv5_rule"].default == oracle.INV5_RULE_ORIGINAL
    assert lc.INV5_RULE == oracle.INV5_RULE_WINDOW  # the next run is built with the amendment


def test_l1_l7_and_l8_rules(mdl):
    k = 20
    r = oracle.check_invariants(
        mdl,
        dict(mdl.after(k)),
        [],
        (mdl.ledger_a(k), data.LEDGER_TOTAL - mdl.ledger_a(k)),
        k,
        k,
        "strict",
        {"ok": False, "error": "x"},
    )
    assert r["invariants"]["INV1"]["status"] == "fail" and "needs manual step" in r["invariants"]["INV1"]["note"]
    r = check(mdl, dict(mdl.after(k)), k, k, native={"status": "fail", "form": "f", "detail": 1})
    assert r["invariants"]["INV7"]["status"] == "fail"
    assert check(mdl, dict(mdl.after(k)), k, k)["invariants"]["INV7"]["status"] == "no check"


def test_vector_checks_name_a_deleted_id_that_returns_and_a_recall_below_the_floor():
    live, qs, fl = {1, 2, 3, 4}, [(0.0,), (1.0,)], ["a", "b"]
    exact = {0: [1, 2], 1: [3, 4]}
    good = oracle.check_vector(lambda q, k, f: exact[qs.index(q)], live, qs, fl, lambda i: exact[i], 2)
    assert good["ok"] and good["recall_at_10"] == 1.0
    stale = oracle.check_vector(
        lambda q, k, f: [1, 9] if qs.index(q) == 0 else [3, 4], live, qs, fl, lambda i: exact[i], 2, deleted={9}
    )
    assert not stale["ok"] and stale["deleted_returned"] == 1 and stale["not_live_returned"] == 1
    poor = oracle.check_vector(lambda q, k, f: [1, 3], live, qs, fl, lambda i: exact[i], 2)
    assert not poor["ok"] and poor["not_live_returned"] == 0 and poor["recall_at_10"] < oracle.INV6_RECALL_FLOOR
    inv = oracle.check_invariants(
        data.Model(data.generate(SMALL)),
        {},
        [],
        (data.LEDGER_BASE, data.LEDGER_TOTAL - data.LEDGER_BASE),
        0,
        0,
        "strict",
        {"ok": True},
        vector=stale,
    )
    assert inv["invariants"]["INV6"]["status"] == "fail"


class FakeWorker:
    """A stand-in for the worker of an engine with a vector model: it answers the probe from the exact top-k, with an optional stale deleted id."""

    def __init__(self, exact, stale=None):
        self.exact, self.stale = exact, stale

    def call(self, msg, timeout=0):
        res = [list(e) for e in self.exact]
        if self.stale is not None:
            res[0] = [self.stale] + res[0][:-1]
        return {
            "ok": True,
            "point": {"ms": [0.1] * len(msg["ids"]), "answers": [[i, self._ver(i), []] for i in msg["ids"]]},
            "court": {"ms": [0.1], "answers": self.counts},
            "vector": {"ms": [0.2] * len(res), "results": res},
        }


def test_recall_drift_and_a_returned_deleted_id_through_the_probe():
    p = data.Params(n=200, dim=6, queries=4, point_gets=5)
    s = data.generate(p)
    m = data.Model(s)
    state = dict(m.after(len(s)))
    qs, fl = data.query_vectors(p.seed, p.queries, p.dim)
    exact = lc.exact_topk(p, state, qs, fl, p.k)
    w = FakeWorker(exact)
    w._ver = lambda i: state.get(i)
    w.counts = {c: m.count_by_court(state, c) for c in data.probe_courts(p)}
    out, bad = lc.run_probes(w, m, state, 1, p, {"has_vector": True})
    assert out["recall_at_10"] == 1.0 and bad == 0 and out["deleted_returned"] == 0 and "outcome" not in out
    dead = next(i for i in range(200) if i not in state) if len(state) < 200 else 10**6
    w2 = FakeWorker([e[:5] for e in exact], stale=dead)
    w2._ver, w2.counts = w._ver, w.counts
    out2, _ = lc.run_probes(w2, m, state, 1, p, {"has_vector": True}, deleted_ids={dead})
    assert out2["recall_at_10"] < 1.0 and out2["deleted_returned"] == 1 and out2["outcome"] == "wrong"


# ---------------------------------------------------------------- the kill points


def test_kill_plan_is_seeded_and_covers_the_five_windows():
    s = data.generate(data.kill_life(data.params_of("micro")))
    a, short = kill.plan_kills(s, 10, 1)
    b, _ = kill.plan_kills(s, 10, 1)
    c, _ = kill.plan_kills(s, 10, 2)
    assert a == b and a != c and short == {} and len(a) == 10
    assert [k.op_no for k in a] == sorted(k.op_no for k in a) and len({k.op_no for k in a}) == 10
    assert {w: sum(1 for k in a if k.window == w) for w in data.WINDOWS} == {w: 2 for w in data.WINDOWS}
    assert all(data.WINDOW_OF[s.ops[k.op_no]["k"]] == k.window for k in a) and all(0 <= k.frac < 1 for k in a)
    few, sh = kill.plan_kills(s, 30, 1)
    assert (
        len(few) == 3 * 5 + 0 or sh
    )  # three maintenance and three checkpoint operations: the shortfall is reported and never padded
    assert sh.get("maintenance") == 3 and sh.get("index build or checkpoint") == 3


def test_the_kill_life_has_all_five_windows_in_three_steps():
    s = data.generate(data.kill_life(data.params_of("smoke")))
    assert s.params.steps == 3 and {data.WINDOW_OF.get(o["k"]) for o in s.ops} >= set(data.WINDOWS)
    assert max(o["s"] for o in s.ops) == 3


# ---------------------------------------------------------------- real kills of a worker process holding SQLite


@pytest.fixture
def pids(monkeypatch):
    """The pids of the workers this test killed: only those, and none of them may be left running."""
    killed = []
    orig = kill.WorkerProc.kill9

    def rec(self):
        killed.append(self.pid)
        return orig(self)

    monkeypatch.setattr(kill.WorkerProc, "kill9", rec)
    return killed


def gone(pid):
    try:
        os.kill(pid, 0)
        return False
    except ProcessLookupError:
        return True


def points(s, kinds_at):
    """Kill points at the n-th operation of a kind: [(kind, n-th, frac)]."""
    out = []
    for kind, nth, frac in kinds_at:
        ops = [o["n"] for o in s.ops if o["k"] == kind]
        out.append(kill.KillPoint(data.WINDOW_OF[kind], ops[nth], frac))
    return sorted(out, key=lambda k: k.op_no)


def test_sqlite_survives_ten_seeded_kills_with_no_loss(tmp_path, pids):
    klass = "strict"
    s = data.generate(data.kill_life(data.params_of("smoke")))
    pts, _ = kill.plan_kills(s, 10)
    life = kill.run_life(
        s, "sqlite", klass, str(tmp_path / "life"), pts, dim=8, expect=le.SQLiteLife.expected_settings(klass)
    )
    ks = life["kills"]
    assert (
        life["completed"]
        and len(ks) == 10
        and life["final"] == {"state_equal": True, "bad_rows": 0, "ledger_ok": True, "rows": life["final"]["rows"]}
    )
    assert all(
        k["failures"] == []
        and k["invariants"]["INV2"]["lost_writes"] == 0
        and k["invariants"]["INV7"]["status"] == "pass"
        and k["settings_ok"]
        for k in ks
    )
    assert {k["window"] for k in ks} == set(data.WINDOWS) and {k["landed"] for k in ks} <= {
        "in flight",
        "after acknowledgement",
    }
    assert kill.summary(ks) == "no loss in 10 kills" and "durable" not in kill.summary(ks)
    assert len(pids) >= 10 and all(gone(p_) for p_ in pids)


def test_kill_by_the_same_seed_makes_the_same_points(tmp_path, pids):
    s = data.generate(SMALL)
    a = kill.plan_kills(s, 5, 9)[0]
    life = kill.run_life(s, "sqlite", "strict", str(tmp_path / "l"), a, dim=8)
    assert [(k["window"], k["op_no"]) for k in life["kills"]] == [(k.window, k.op_no) for k in a]


def test_the_oracle_catches_an_engine_that_acknowledges_from_a_buffer(tmp_path, pids, monkeypatch):
    monkeypatch.setenv("LIFELANE_DOUBLE_FLUSH", "7")
    s = data.generate(SMALL)
    pts = points(s, [("update", 3, 0.5), ("update", 9, 0.5), ("delete", 2, 0.5), ("maintain", 1, 0.5)])
    life = kill.run_life(s, "double-buffered", "strict", str(tmp_path / "life"), pts, dim=8, delay_floor_s=0.05)
    ks = life["kills"]
    lost = sum(k["invariants"]["INV2"]["lost_writes"] for k in ks)
    assert lost > 0 and any(k["invariants"]["INV2"]["lost_suffix_ops"] for k in ks)
    assert any(k["failures"] == ["INV2"] for k in ks) and all(
        set(k["failures"]) <= {"INV2"} and k["invariants"]["INV3"]["status"] == "pass" for k in ks
    )
    assert life["completed"] and life["final"]["state_equal"]
    assert (
        kill.summary(ks).startswith("INV2 failed in ")
        and "lost acknowledged writes" in kill.summary(ks)
        and "no loss" not in kill.summary(ks)
    )
    assert all(gone(p_) for p_ in pids)


def test_the_oracle_catches_a_gap(tmp_path, pids):
    s = data.generate(SMALL)
    life = kill.run_life(
        s, "double-gap", "strict", str(tmp_path / "life"), points(s, [("update", 12, 0.5)]), dim=8, delay_floor_s=0.05
    )
    k = life["kills"][0]
    assert (
        "INV3" in k["failures"]
        and not life["completed"]
        and k["continued"] is False
        and k["invariants"]["INV3"]["status"] == "fail"
    )


def test_the_oracle_catches_a_deleted_id_that_comes_back(tmp_path, pids):
    s = data.generate(SMALL)
    life = kill.run_life(
        s,
        "double-resurrect",
        "strict",
        str(tmp_path / "life"),
        points(s, [("delete", 6, 0.5)]),
        dim=8,
        delay_floor_s=0.05,
    )
    k = life["kills"][0]
    assert "INV5" in k["failures"] and k["invariants"]["INV5"]["returned"] > 0


def test_the_oracle_catches_a_torn_batch(tmp_path, pids, monkeypatch):
    monkeypatch.setenv("LIFELANE_DOUBLE_TEAR_AT", "1")
    monkeypatch.setenv("LIFELANE_DOUBLE_TEAR_S", "4")
    s = data.generate(SMALL)
    life = kill.run_life(
        s,
        "double-torn",
        "strict",
        str(tmp_path / "life"),
        [kill.KillPoint("batch insert", 1, 0.5)],
        dim=8,
        delay_floor_s=1.0,
    )
    k = life["kills"][0]
    assert (
        k["landed"] == "in flight"
        and "INV4" in k["failures"]
        and k["invariants"]["INV4"]["torn"] >= 1
        and k["diagnosis"]["torn_op"] == 1
    )
    assert all(gone(p_) for p_ in pids)


# ---------------------------------------------------------------- the growth life and its measurements


@pytest.fixture(scope="module")
def study(tmp_path_factory):
    base = str(tmp_path_factory.mktemp("ll"))
    root, work = os.path.join(base, "data"), os.path.join(base, "work")
    data.write_inputs(root, "smoke", log=lambda *_: None)
    a = argparse.Namespace(
        data_root=root, work=work, cpus="0", mem_gb=1, settle_s=0.0, kills=4, verbose=False, allow_doubles=True, nice=19
    )
    assert lifecycle_cli.cmd_prepare(a) == 0
    return a


def run_cell(a, backend, workload, klass):
    a.cell_json = json.dumps(
        {"backend": backend, "lane": lc.LANE, "scale": "smoke", "workload": workload, "durability_class": klass}
    )
    assert lifecycle_cli.cmd_cell(a) == 0
    return core.read_rows(os.path.join(a.work, "rows.jsonl"))[-1]


def with_budget(monkeypatch, budget_s):
    monkeypatch.setattr(lifecycle_cli, "cfg_of", lambda a: lc.Cfg(settle_s=0.0, kills=a.kills, budget_s=budget_s))


@pytest.mark.parametrize("workload,klass", [("growth", "strict"), ("kill", "strict")])
def test_a_cell_past_its_time_budget_is_not_finished_and_says_where(study, lanes, monkeypatch, workload, klass):
    with_budget(monkeypatch, 1e-9)  # past the budget at the first operation
    row = run_cell(study, "sqlite", workload, klass)
    assert row["outcome"] == "not finished" and row["valid"] is True and row["metrics"] == {}
    assert row["error"].startswith("not finished within 0 s: reached ") and row["budget_s"] == 1e-9
    assert row["reached"]["op_no"] == 0 and row["reached"]["ops_total"] > 0
    assert "step 1 of 10" in row["error"] if workload == "growth" else "0 kills made" in row["error"]


def test_a_cell_inside_its_budget_is_untouched(study, lanes, monkeypatch):
    with_budget(monkeypatch, 3600)
    row = run_cell(study, "sqlite", "growth", "strict")
    assert row["outcome"] == "answered" and "reached" not in row


def test_a_cell_run_by_the_kit_is_ended_from_outside_at_its_limit(study, lanes, monkeypatch):
    """`cell` has no driver over it (mmdbbench#174): a life that hangs in a call is ended with its worker, which runs in a session of its own."""
    monkeypatch.setenv(core.CELL_LIMIT_ENV, "3")
    monkeypatch.setattr(core, "CAP_GRACE_S", 0.2)
    real_call, seen = kill.WorkerProc.call, os.path.join(study.work, "worker.pid")

    def call(self, msg, timeout=kill.OP_TIMEOUT_S):
        if msg["cmd"] == "state":
            with open(seen, "w") as f:
                f.write(str(self.proc.pid))
            time.sleep(60)
        return real_call(self, msg, timeout)

    monkeypatch.setattr(kill.WorkerProc, "call", call)
    t0 = time.monotonic()
    row = run_cell(study, "sqlite", "growth", "strict")
    assert time.monotonic() - t0 < 30
    assert row["outcome"] == "over cap" and row["cap_scope"] == "cell" and row["cap_s"] == 3
    with open(seen) as f:
        pid = int(f.read())
    for _ in range(100):
        try:
            with open(f"/proc/{pid}/stat") as f:
                if f.read().rpartition(")")[2].split()[0] == "Z":
                    return
        except FileNotFoundError:
            return
        time.sleep(0.05)
    pytest.fail("the worker of the ended cell is still running")


def test_the_untimed_checks_of_a_growth_do_not_use_up_the_budget_of_the_cell(study, lanes, monkeypatch):
    """The read of the whole state after each step is untimed (#879): a cell whose checks take longer than its budget still finishes if its operations fit."""
    with_budget(monkeypatch, 500)
    monkeypatch.setattr(lifecycle_cli, "cmd_cell", lifecycle_cli._cell_body)  # in this process, where `offset` is read
    real_mono, real_call, offset = time.monotonic, kill.WorkerProc.call, [0.0]
    monkeypatch.setattr(time, "monotonic", lambda: real_mono() + offset[0])

    def call(self, msg, timeout=kill.OP_TIMEOUT_S):
        rep = real_call(self, msg, timeout)
        if msg["cmd"] == "state":
            offset[0] += 1000.0  # the check took 1,000 s
        return rep

    monkeypatch.setattr(kill.WorkerProc, "call", call)
    row = run_cell(study, "sqlite", "growth", "strict")
    assert row["outcome"] == "answered" and "reached" not in row and offset[0] >= 10000


def test_the_budget_ends_a_growth_between_two_operations_with_the_steps_done(lanes):
    sched = data.generate(data.params_of("smoke"))

    class Worker:
        def call(self, msg, timeout):
            time.sleep(0.05)
            return {"ok": True, "s": 0.05}

    h = types.SimpleNamespace(worker=Worker(), store="/nonexistent", info={})
    with pytest.raises(kill.CellBudget) as e:
        lc.run_growth(h, sched, data.Model(sched), lc.Cfg(), {}, deadline=time.monotonic() + 0.3)
    r = e.value.reached
    assert r["step"] == 1 and 0 < r["op_no"] < r["ops_total"] and r["steps"] == [] and r["steps_total"] == 10


def test_the_budget_reads_as_a_reader_says_it():
    assert [lc.budget_text(x) for x in (7200, 5400, 90, 45)] == ["2 h", "90 min", "90 s", "45 s"]


def test_growth_life_on_sqlite_measures_every_column(study, lanes):
    row = run_cell(study, "sqlite", "growth", "strict")
    assert row["outcome"] == "answered" and row["answer_ok"] and len(row["steps"]) == 10
    assert row["kind"] == "standin" and all(s["kind"] == "standin" for s in row["steps"])
    assert (
        row["vector"] == "does not apply (SQLite without sqlite-vec)"
        and row["engine_kind"] == "engine"
        and row["class_flag"] is None
    )
    assert (
        row["settings"] == {"journal_mode": "wal", "synchronous": "FULL"}
        and row["settings_ok"] is True
        and row["engine_version"].startswith("sqlite ")
    )
    for s in row["steps"]:
        assert (
            s["live_rows"] > 0
            and s["size_bytes"] > 0
            and s["size_per_live_row"] == s["size_bytes"] / s["live_rows"]
            and s["load_rate_rows_s"] > 0
        )
        assert (
            s["probe"]["point_get_wrong"] == 0
            and s["probe"]["count_by_court_wrong"] == 0
            and s["probe"]["vector"] == "does not apply"
            and s["probe"]["recall_at_10"] is None
        )
        assert s["state_check"] == {"equal": True, "bad_rows": 0, "ledger_ok": True}
        assert ("maintain" in s) == (s["step"] in (5, 10)) and ("restart" in s) == (s["step"] in (5, 10))
    m = row["steps"][4]["maintain"]
    assert m["form"] == "VACUUM" and m["size_before"] > 0 and m["size_after"] > 0 and m["time_s"] >= 0
    r = row["steps"][9]["restart"]
    for mode in ("warm", "cold"):
        assert (
            r[mode]["answer_equal"] is True
            and r[mode]["first_answer_s"] > 0
            and r[mode]["mem_after_first"]["RssAnon"] > 0
            and r[mode]["mem_idle"]["RssAnon"] > 0
        )
    assert (
        r["cold"]["resident_fraction"] is not None
        and r["cold"]["verified_cold"] in (True, False)
        and r["mem_before"]["RssAnon"] > 0
        and r["stop_s"] > 0
    )
    assert row["metrics"]["ops_per_s"] > 0 and row["metrics"]["median_ms"] > 0


def test_the_class_is_read_back_from_the_running_engine(study, lanes):
    strict = run_cell(study, "sqlite", "growth", "strict")
    assert (
        strict["settings"]["synchronous"] == "FULL" and strict["settings_ok"] and strict["durability_class"] == "strict"
    )
    assert strict["steps"][0]["probe"]["point_get_wrong"] == 0


def test_a_setting_that_differs_is_not_run(study, lanes, monkeypatch):
    monkeypatch.setattr(
        le.SQLiteLife,
        "expected_settings",
        classmethod(lambda cls, durability="strict": {"journal_mode": "wal", "synchronous": "OFF"}),
    )
    row = run_cell(study, "sqlite", "growth", "strict")
    assert row["outcome"] == "not run" and "settings read back differ" in row["error"] and row["settings_ok"] is False


def test_kill_cell_on_sqlite(study, lanes):
    row = run_cell(study, "sqlite", "kill", "strict")
    assert (
        row["outcome"] == "answered"
        and row["kills_done"] == 4
        and row["kills_planned"] == 4
        and row["failures"] == []
        and row["completed"]
    )
    assert (
        row["summary"] == "no loss in 4 kills"
        and "fsync" in row["process_kill_note"]
        and "never 'durable'" in row["process_kill_note"]
    )
    assert (
        row["kind"] == "standin"
        and all(k["kind"] == "standin" for k in row["kills"])
        and row["metrics"]["median_ms"] > 0
    )
    assert row["final"]["state_equal"] and all(
        k["recovery_s"] > 0 and k["invariants"]["INV1"]["status"] == "pass" for k in row["kills"]
    )


def test_a_double_is_refused_without_the_flag_and_flagged_when_run(study, lanes):
    study.allow_doubles = False
    row = run_cell(study, "double-buffered", "kill", "strict")
    study.allow_doubles = True
    assert row["outcome"] == "not run" and "not an engine" in row["error"]
    assert (
        le.engine_class("double-buffered").double
        and lc.base_row("double-buffered", "strict")["engine_kind"] == "test double"
    )


def test_page_cache_helpers_run_on_a_real_file(tmp_path):
    (tmp_path / "f").write_bytes(os.urandom(1 << 16))
    f = lc.pagecache.resident_fraction(
        str(tmp_path)
    )  # the lane uses the shared helper (pagecache.evict refuses this tmpfs, see test_pagecache)
    assert f is None or 0.0 <= f <= 1.0


# ---------------------------------------------------------------- stubs, flags and the durability table of 6.6


def test_stub_and_class_unreachable_rows(study, lanes, monkeypatch):
    # a served engine whose image is on the machine would start a real container here and wait minutes for it; these tests use no docker
    monkeypatch.setattr(le.Neo4jLife, "unavailable_reason", classmethod(lambda cls: "no container in these tests"))
    assert run_cell(study, "lancedb", "growth", "strict")["outcome"] == "class unreachable"
    assert not le.STUBS  # every engine of the roster has a class
    assert run_cell(study, "neo4j", "kill", "strict")["class_flag"] == "stricter"


def test_only_bounded_and_strict_are_registered(study, lanes):
    with pytest.raises(ValueError, match="bounded, strict"):
        le.class_flag("sqlite", "relaxed")
    with pytest.raises(ValueError, match="bounded, strict"):
        le.SQLiteLife.expected_settings("relaxed")
    assert lc.cell_list(["sqlite"], "smoke") == [
        {"backend": "sqlite", "lane": lc.LANE, "scale": "smoke", "workload": w, "durability_class": k}
        for w, k in (("growth", "bounded"), ("kill", "bounded"), ("kill", "strict"))
    ]
    assert not hasattr(le, "LyingStrictDouble") and "double-buffered-lying" not in le.DOUBLES


def test_every_engine_of_the_lifecycle_roster_has_a_class_or_a_stub_and_a_settings_row():
    roster = (
        "arangodb",
        "arcadedb",
        "arcadedb_embedded",
        "arcadedb_embedded_native",
        "arcadedb_server_native",
        "ladybugdb",
        "mongodb",
        "neo4j",
        "postgresql",
        "redis",
        "sqlite",
        "qdrant",
    )
    for k in roster:
        assert k in le.ENGINES or k in le.STUBS, k
        assert k in le.BY_KEY, k
    assert "surrealdb_embedded" in le.ENGINES and "surrealdb_served" in le.ENGINES and "surrealdb_embedded" in le.BY_KEY
    assert not set(le.ENGINES) & set(le.STUBS) and not any(k in le.BY_KEY for k in le.DOUBLES)


def test_ladybugdb_is_an_embedded_class_flagged_stricter_with_its_own_job_and_no_vector_part():
    cls = le.ENGINES["ladybugdb"]
    assert (
        "ladybugdb" not in le.STUBS
        and cls.key == "ladybugdb"
        and not cls.served
        and cls.OWN_JOB
        and not cls.NO_TXN
        and not cls.has_vector
    )
    assert le.classes_of("ladybugdb") == ("bounded",) and le.class_flag("ladybugdb", "strict") == "stricter"
    assert cls.expected_settings("bounded") == {"settings_read": True} and "INSTALL" in cls.vector_note
    with pytest.raises(ValueError):
        cls.expected_settings("loose")


def test_ladybugdb_runs_a_write_a_ledger_move_and_a_reopen_where_the_package_is_installed(tmp_path):
    pytest.importorskip("ladybug")
    eng = le.ENGINES["ladybugdb"](str(tmp_path), "bounded", 7, 8)
    info = eng.open(create=True)
    assert (
        info["settings"]["settings_read"]
        and info["settings"]["db_version"]
        and info["settings"]["checkpoint_threshold"]
    )
    assert eng.FORMS["index"].startswith("cannot express") and eng.FORMS["maintain"].startswith("cannot express")
    base = eng.ledger()
    eng.apply({"k": "insert", "lo": 0, "hi": 3}, eng.prepare({"k": "insert", "lo": 0, "hi": 3}))
    assert eng.count() == 3 and eng.ledger() == (base[0] + 1, base[1] - 1)
    assert eng.integrity()["status"] == "ok" and eng.point_get(1)[0] == 1
    eng.apply({"k": "delete", "id": 1}, None)
    eng.close()
    eng2 = le.ENGINES["ladybugdb"](str(tmp_path), "bounded", 7, 8)
    eng2.open()
    assert eng2.count() == 2 and eng2.ledger() == (base[0] + 2, base[1] - 2)
    eng2.close()


def test_durability_settings_equal_the_table_of_design_66():
    # 6.6 opens with the generated `bounded` tables; the table of the strict settings follows them. It holds the strict setting of each check cell (the engine
    # default and the old note texts of the kit are no longer in it), so the test compares the engines in order and every strict setting the kit states in full.
    sec = DESIGN[DESIGN.index("#### The `strict` setting of the check cells") : DESIGN.index("## 7.")]
    rows = [
        [c.strip() for c in ln.strip("|").split("|")]
        for ln in sec.splitlines()
        if ln.startswith("| ") and not ln.startswith("| Engine") and not ln.startswith("|---")
    ]
    assert [r[0] for r in rows] == [e for e, _, _, _, _, _ in le.DURABILITY] and all(len(r) == 3 for r in rows)
    assert [(r[0], r[1]) for r, k in zip(rows, le.DURABILITY) if k[3] != "the same"] == [
        (e, strict) for e, _, _, strict, _, _ in le.DURABILITY if strict != "the same"
    ]
    assert "| Engine | Strict (check cell, timed) | Note |" in sec
    flags = {k: le.class_flag(k, "strict") for k in le.BY_KEY}
    assert flags["duckdb"] == "stricter" and flags["sqlite"] is None and flags["lancedb"] == "class unreachable"
    assert (
        all(flags[k] == "stricter" for k in ("ladybugdb", "neo4j", "chroma", "qdrant"))
        and "settings not read" not in flags.values()
    )


# ---------------------------------------------------------------- series and tables


def fake_growth(backend, klass, scale_load=1.0, vec=False):
    steps = []
    for s in range(1, 11):
        steps.append(
            {
                "step": s,
                "kind": "standin",
                "live_rows": 100 * s,
                "size_bytes": 1000 * s,
                "size_per_live_row": 10.0 + s,
                "load_rate_rows_s": 1000.0 * scale_load / (1 + s / 10),
                "probe": {
                    "point_get_median_ms": 0.1 * (1 + s / 20),
                    "count_by_court_median_ms": 0.2,
                    "vector_topk_median_ms": 1.0 if vec else None,
                    "recall_at_10": (0.99 - 0.01 * s) if vec else None,
                },
                **(
                    {"maintain": {"form": "VACUUM", "size_before": 10, "size_after": 8, "time_s": 0.1}}
                    if s in (5, 10)
                    else {}
                ),
                **(
                    {
                        "restart": {
                            "stop_s": 0.1,
                            "mem_before": {"RssAnon": 2**20},
                            "warm": {
                                "first_answer_s": 0.1,
                                "answer_equal": True,
                                "mem_after_first": {"RssAnon": 2**20, "RssFile": 2**20},
                                "mem_idle": {"RssAnon": 2**20},
                            },
                            "cold": {
                                "first_answer_s": 0.2,
                                "answer_equal": True,
                                "verified_cold": True,
                                "resident_fraction": 0.01,
                                "mem_after_first": {"RssAnon": 2**20, "RssFile": 2**20},
                                "mem_idle": {"RssAnon": 2**20},
                            },
                        }
                    }
                    if s in (5, 10)
                    else {}
                ),
            }
        )
    return {
        "backend": backend,
        "durability_class": klass,
        "workload": "growth",
        "kind": "standin",
        "vector": "present" if vec else "does not apply (x)",
        "class_flag": None,
        "steps": steps,
        "mode": "solo",
        "role": "data",
        "valid": True,
    }


def test_series_has_intervals_drift_and_the_step_ratio():
    rows = [
        fake_growth("sqlite", "strict", 1.0),
        fake_growth("sqlite", "strict", 1.2),
        fake_growth("duckdb", "strict", 1.0, vec=True),
    ]
    ser = series.series(rows)
    sq = [r for r in ser if r["backend"] == "sqlite"]
    assert len(sq) == 10 and all(r["runs"] == 2 and r["kind"] == "standin" for r in sq)
    assert (
        sq[0]["point_get_drift"] == 1.0
        and sq[9]["point_get_drift"] == pytest.approx(1.5 / 1.05)
        and sq[3]["load_rate_lo"] is not None
    )
    assert [r for r in ser if r["backend"] == "duckdb"][9]["recall_drift"] == pytest.approx(-0.09)
    m, lo, hi = series.step_ratio(rows, "sqlite", "strict", "load_rate_rows_s")
    assert m == pytest.approx((1 + 1 / 10) / (1 + 1)) and lo is not None
    md = series.measurements_md(rows)
    for head in (
        "Per-step series",
        "Space after maintenance",
        "Clean restart and memory after restart",
        "Ratio of step 10 to step 1",
        "Kill and continue",
        "kind `standin`",
    ):
        assert head in md, head


def test_series_cli_writes_csv_and_markdown(study, lanes, capsys):
    lifecycle_cli.cmd_series(study)
    assert (
        os.path.exists(os.path.join(study.work, "series.csv"))
        and "Per-step series" in open(os.path.join(study.work, "measurements.md")).read()
    )
    assert open(os.path.join(study.work, "series.csv")).readline().strip().split(",") == series.SERIES_COLUMNS


# ---------------------------------------------------------------- the passes are the table lanes' own


def test_no_pass_logic_is_copied():
    names = (
        "def build_schedule",
        "def schedule_check",
        "def parallel_pass",
        "def solo_pass",
        "def run_unit",
        "def verdicts",
        "def aa_control",
        "def welch",
        "def verdict(",
        "def verdict_oltp",
        "def class_verdict",
        "def anchor_drift",
        "def filler_gap_gate",
    )
    for f in os.listdir(LL):
        if f.endswith(".py"):
            assert not any(n in open(os.path.join(LL, f), encoding="utf-8").read() for n in names), f
    assert (
        lifecycle_cli.driver is driver
        and lifecycle_cli.analyze is analyze
        and lifecycle_cli.core is core
        and lc.tcells.run_envelope
    )


def test_schedule_and_verdicts_over_lifecycle_cells(lanes):
    cells = lc.cell_list(
        ["sqlite", "duckdb", "neo4j", "chroma"], "smoke"
    )  # four engines: sqlite has the kill workload at both classes, the three engines flagged `stricter` have the bounded cells only
    stats = [
        {
            "id": core.cell_id(c),
            "rss": 1.0 + i % 7,
            "io_rate": float(i % 5),
            "cores": float(i % 3),
            "heat": float(i % 4),
            "wall": 1.0 + i % 5,
        }
        for i, c in enumerate(cells)
    ]
    sched = core.build_schedule(stats)
    assert core.schedule_check(sched) == [] and len(cells) == 9
    rows, t = [], 0.0
    for c in cells:
        for mode, n in (("solo", 5), ("anchor", 6), ("parallel", 5)):
            for i in range(n):
                t += 1
                rows.append(
                    dict(
                        c,
                        mode=mode,
                        role="data",
                        valid=True,
                        outcome="answered",
                        metrics={"median_ms": 0.1 + 0.0001 * i, "ops_per_s": 1000.0 - i},
                        t0=t,
                        t1=t + 0.5,
                        wall_s=1.0,
                        engine_version="v",
                        exec_t0=t,
                        exec_t1=t + 0.5,
                    )
                )
    v = analyze.verdicts(rows, sched["classes"])
    assert len(v["cells"]) == 9 and "/lifecycle/" in analyze.table(
        v
    )  # the strict check cell of the kill workload is one more cell


def test_table_lanes_are_unchanged_without_setup():
    assert core.LANES == ["table_olap", "table_oltp"] and not core.is_oltp("x/lifecycle/s/growth@strict")


def test_setup_names_the_lane_and_the_driver(lanes):
    assert (
        core.HARNESS == "lifecycle_lane/1"
        and core.LANES == [lc.LANE]
        and core.is_oltp("x/lifecycle/s/kill@strict")
        and driver.CLI.endswith("lifecycle_cli.py")
    )


def test_shared_pieces_are_imported_not_copied():
    assert (
        data.core is core
        and lc.tl.Engine is not None
        and issubclass(lc.LifeHandle, lc.tl.Engine)
        and data.SEED == core.SEED
    )
    assert (
        "def sha256_file" not in open(os.path.join(LL, "lifecycle_data.py")).read()
        and "def append_row" not in open(os.path.join(LL, "lifecycle_cells.py")).read()
    )


# ---------------------------------------------------------------- the registration and the code agree


def test_prereg_states_the_constants_and_the_kill_limit():
    for needle in (
        "`kind: standin`",
        "decided 2026-12-07",
        "10 : 2 : 1",
        "batches of 100",
        "default class",
        "`strict`",
        "`stricter`",
        "`class unreachable`",
        "`does not apply`",
        "INV1",
        "INV2",
        "INV3",
        "INV4",
        "INV5",
        "INV6",
        "INV7",
        "INV8",
        "SIGKILL",
        "acknowledgement log",
        "no loss in N kills",
        "a process kill cannot show the fsync difference",
        "never `durable`",
        "`double-`",
        "10 seeded points",
        "five windows",
        "`W=3`",
        "bootstrap",
    ):
        assert needle in PREREG, needle
    assert "PLACEHOLDER" not in PREREG and "UNVERIFIED" not in PREREG  # the freeze: every open value is decided (#343)
    assert (
        lc.KILLS_SMALL == 10
        and oracle.TORN_WINDOW == 8
        and f"{oracle.INV6_RECALL_FLOOR}" in PREREG
        and f"{lc.COLD_MAX_RESIDENT}" in PREREG
    )
    for w in data.WINDOWS:
        assert w in PREREG, w
    for k in ("insert", "update", "delete", "expire", "maintain", "checkpoint"):
        assert f"`{k}`" in PREREG, k


def test_prereg_has_no_results_and_neutral_wording():
    assert not re.search(
        r"\d+(\.\d+)? ?(ms|percent faster|x faster|rows/s)\b",
        PREREG.replace("100 ms", "").replace("5 s", "").replace("600 ms", ""),
    )  # the disclosed windows of design 6.6 are settings, not results
    assert "—" not in PREREG and "ArcadeDB's gaps" not in PREREG
    for name in (
        "SQLite",
        "DuckDB",
        "PostgreSQL",
        "MongoDB",
        "SurrealDB",
        "ArangoDB",
        "CrateDB",
        "ArcadeDB",
        "Neo4j",
        "Redis",
        "LanceDB",
        "Qdrant",
    ):
        assert name in PREREG, name
    assert "durable" not in re.sub(r"never `durable`|'durable'|\"durable\"", "", PREREG)


def test_every_new_file_has_no_em_dash():
    for f in os.listdir(LL):
        if f.endswith((".py", ".md", ".sh")):
            assert "—" not in open(os.path.join(LL, f), encoding="utf-8").read(), f


def test_run_script_parses():
    import subprocess

    assert subprocess.run(["bash", "-n", os.path.join(LL, "run_ab.sh")]).returncode == 0


# ---------------------------------------------------------------- the durability class (#354): bounded by default, INV2 per class, the kill workload at both


def _design_bounded():
    blk = DESIGN.split("<!-- BEGIN GENERATED: bounded tables -->")[1].split("<!-- END GENERATED: bounded tables -->")[0]
    tabs = [t for t in blk.strip().split("\n\n") if t.startswith("|")]

    def rows(t):
        return {r[0]: r for r in ([c.strip() for c in ln.strip().strip("|").split(" | ")] for ln in t.splitlines()[2:])}

    return rows(tabs[0]), rows(tabs[1])


def test_bounded_table_equals_the_generated_tables_of_design_66():
    t1, t2 = _design_bounded()

    def strip(x):
        return x.replace("`", "")

    assert [k for k, _ in le.BOUNDED] == [
        k for _, k, *_ in le.DURABILITY
    ]  # the same engines, in the same order as the strict table
    for key, (name, setting, window, fits, flag) in le.BOUNDED:
        assert (strip(t1[name][1]), strip(t2[name][1]), t2[name][2], t2[name][4]) == (setting, window, fits, flag), name
    # the window the harness can check is the one the page states
    for key, (kind, value) in le.WINDOWS.items():
        window = le.BOUNDED_BY_KEY[key]["window"]
        if kind == "time":
            assert window.startswith(f"{value} ms") or (
                value % 1000 == 0 and window.startswith(f"{value // 1000} s")
            ), (key, window)
        elif kind == "count":
            assert window.startswith(f"{value:,} transactions"), (key, window)
        elif kind == "unbounded":
            assert "no time bound" in window, key
        elif kind == "size":
            assert "pages" in window, key
        else:
            assert window.startswith("not verified"), key
    assert all(
        le.window_spec(k) == ("none", None) for k, (_, _, _, _, flag) in le.BOUNDED if flag == "stricter than the class"
    )
    assert (
        le.classes_of("sqlite") == ("bounded", "strict")
        and le.classes_of("duckdb") == ("bounded",)
        and le.classes_of("lancedb") == ("bounded",)
    )


def test_inv2_per_class():
    j = oracle.judge_inv2
    assert j("strict", 0, 0, 5)["status"] == "pass" and j("strict", 3, 2, 5)["status"] == "fail"
    assert j("bounded", 0, 0, 5, ("time", 600))["status"] == "pass"
    inside = j("bounded", 4, 2, 5, ("time", 600), [10.0, 450.0])
    assert (
        inside["status"] == "pass"
        and inside["window_fits"] is True
        and inside["lost_writes"] == 4
        and inside["lost_age_ms_max"] == 450.0
    )  # printed, and within the window
    outside = j("bounded", 4, 2, 5, ("time", 600), [10.0, 5000.0])
    assert outside["status"] == "fail" and outside["window_fits"] is False  # lost from before the window
    assert (
        j("bounded", 4, 2, 5, ("time", 600), [600 + oracle.WINDOW_SLACK_MS])["status"] == "pass"
        and j("bounded", 4, 2, 5, ("time", 600), [600 + oracle.WINDOW_SLACK_MS + 1])["status"] == "fail"
    )
    assert (
        j("bounded", 9, 3, 5, ("count", 100000))["window_fits"] is True
        and j("bounded", 9, 300, 5, ("count", 100))["status"] == "fail"
    )
    for kind in ("size", "unbounded", "unverified"):
        r = j("bounded", 7, 2, 5, (kind, None))
        assert (
            r["status"] == "pass" and r["window_fits"] is None and r["lost_writes"] == 7
        )  # cannot be checked: the count is printed, the row says so
    assert (
        j("bounded", 2, None, None, ("time", 600))["status"] == "fail"
    )  # not a prefix: something from before the window is gone
    assert (
        j("bounded", 1, 1, 5, ("none", None))["status"] == "fail"
    )  # an engine that syncs at every commit has no window
    with pytest.raises(ValueError, match="no rule"):
        j("relaxed", 0, 0, 0)


def test_a_lost_suffix_at_bounded_is_judged_against_the_window_and_printed(mdl):
    k, lost = 40, 6
    state = dict(mdl.after(k - lost))

    def run(window, ages):
        return oracle.check_invariants(
            mdl,
            state,
            [],
            (mdl.ledger_a(k - lost), data.LEDGER_TOTAL - mdl.ledger_a(k - lost)),
            k,
            k,
            "bounded",
            {"ok": True, "s": 0.01},
            window=window,
            ack_ages_ms={j: ages for j in range(k - lost, k)},
        )

    r = run(("time", 600), 200.0)
    assert (
        oracle.failures(r) == []
        and r["invariants"]["INV2"]["lost_writes"] == mdl.writes_after[k] - mdl.writes_after[k - lost] > 0
        and r["invariants"]["INV2"]["window_fits"] is True
    )
    r = run(("time", 600), 4000.0)
    assert oracle.failures(r) == ["INV2"] and r["invariants"]["INV3"]["status"] == "pass"
    r = oracle.check_invariants(
        mdl,
        state,
        [],
        (mdl.ledger_a(k - lost), data.LEDGER_TOTAL - mdl.ledger_a(k - lost)),
        k,
        k,
        "strict",
        {"ok": True, "s": 0.01},
    )
    assert oracle.failures(r) == ["INV2"]  # the same state at strict is a failure


def test_a_real_sqlite_kill_runs_at_bounded_and_prints_its_window(tmp_path):
    s = data.generate(SMALL)
    pts = [kill.KillPoint("batch insert", 2, 0.5), kill.KillPoint("update", 12, 0.5)]
    life = kill.run_life(
        s,
        "sqlite",
        "bounded",
        str(tmp_path / "l"),
        pts,
        dim=8,
        delay_floor_s=0.05,
        expect=le.SQLiteLife.expected_settings("bounded"),
    )
    ks = life["kills"]
    assert (
        life["completed"]
        and ks
        and all(k["failures"] == [] and k["settings_ok"] and k["invariants"]["INV2"]["class"] == "bounded" for k in ks)
    )
    assert all(
        k["invariants"]["INV2"]["window"] == ["size", None] and k["invariants"]["INV2"]["window_fits"] is None
        for k in ks
    )  # the SQLite window is a size: printed, not checkable
    assert kill.summary(ks, "bounded") == "no loss in %d kills" % len(ks) and "lost" in kill.summary(
        [dict(ks[0], invariants={"INV2": {"lost_writes": 3}, "INV1": {"status": "pass"}})], "bounded"
    )


def test_the_buffered_double_is_a_failure_at_bounded_too(tmp_path):
    s = data.generate(SMALL)
    life = kill.run_life(
        s,
        "double-buffered",
        "bounded",
        str(tmp_path / "life"),
        [kill.KillPoint("update", 10, 0.5), kill.KillPoint("update", 11, 0.5)],
        dim=8,
        delay_floor_s=0.05,
    )
    assert any(
        k["failures"] == ["INV2"] and k["invariants"]["INV2"]["window_fits"] is False for k in life["kills"]
    )  # it has no disclosed window: 6.6 knows no such engine


def test_bounded_cells_set_and_read_back_the_class_and_carry_the_window(study, lanes):
    b, k = run_cell(study, "sqlite", "growth", "bounded"), run_cell(study, "sqlite", "kill", "strict")
    assert (
        b["durability_class"] == "bounded"
        and b["settings"]["synchronous"] == "NORMAL"
        and b["settings_ok"]
        and b["durability_readback"]["synchronous"] == "NORMAL"
    )
    assert (
        b["durability_setting"] == "WAL, synchronous=NORMAL"
        and b["loss_window"].startswith("until the next WAL checkpoint")
        and b["window_within_1s"] == "no"
    )
    assert (
        k["durability_class"] == "strict"
        and k["settings"]["synchronous"] == "FULL"
        and k["settings_ok"]
        and k["durability_setting"] == "WAL, `synchronous=FULL`"
    )
    assert k["window_within_1s"] == "not applicable" and k["outcome"] == "answered"
    assert run_cell(study, "lancedb", "kill", "strict")["outcome"] == "class unreachable"
    assert [c["durability_class"] for c in lc.cell_list(["duckdb"], "s") if c["workload"] == "kill"] == ["bounded"]


def test_kill_classes_command_and_the_script(capsys):
    assert lifecycle_cli.cmd_kill_classes(
        argparse.Namespace(backend="sqlite")
    ) == 0 and capsys.readouterr().out.split() == ["bounded", "strict"]
    assert lifecycle_cli.cmd_kill_classes(
        argparse.Namespace(backend="duckdb")
    ) == 0 and capsys.readouterr().out.split() == ["bounded"]
    sh = open(os.path.join(HERE, "lifecycle_lane", "run_ab.sh")).read()
    assert "growth bounded" in sh and "kill-classes" in sh and "growth strict" not in sh and "kill strict" not in sh


def test_prereg_no_longer_says_the_kit_runs_strict():
    assert "until the kit follows" not in PREREG and "in the strict class, as the design says" not in PREREG
    for needle in (
        "`lifecycle_engines.BOUNDED`",
        "`synchronous=NORMAL`",
        "`window_fits`",
        "`kill` workload runs at both classes",
    ):
        assert needle in PREREG, needle


def test_inv6_after_a_kill_checks_the_search_against_the_state_the_engine_holds():
    p = data.Params(**data.PROFILES["smoke"])
    state = {i: 0 for i in range(40)}
    qs, filters = data.query_vectors(p.seed, p.queries, p.dim)
    exact = lc.exact_topk(p, state, qs, filters, p.k)

    class W:
        def __init__(self, results):
            self.results = results

        def call(self, msg, timeout):
            assert msg["cmd"] == "probe" and msg["ids"] == [] and len(msg["queries"]) == p.queries
            return {"ok": True, "vector": {"ms": [0.1] * p.queries, "results": self.results}}

    good = lc.vector_check(W([list(e) for e in exact]), state, p)
    assert good["ok"] and good["recall_at_10"] == 1.0 and good["not_live_returned"] == 0
    dead = lc.vector_check(
        W([[*e[:-1], 999] for e in exact]), state, p
    )  # an id that the restarted engine does not hold
    assert not dead["ok"] and dead["not_live_returned"] == p.queries
    failed = lc.vector_check(
        type("F", (), {"call": lambda self, m, t: {"ok": False, "error": "boom"}})(), state, p
    )  # a failed search is an INV6 failure, not an exception that drops the kill rows
    assert failed["ok"] is False and "boom" in failed["error"]


def test_the_lifecycle_plan_has_no_first_calibration_cap():
    """A kill cell recovers in an inner container whose out-of-memory kill the breach check cannot see, so a first-cap OOM there would be recorded as a wrong
    answer; this lane calibrates at the fallback cap only, and its plan refuses the flag (#676)."""
    base = ["plan", "--work", "w", "--data-root", "d"]
    assert lifecycle_cli.parser().parse_args(base).cmd == "plan"
    with pytest.raises(SystemExit):
        lifecycle_cli.parser().parse_args(base + ["--calibration-first-gb", "8"])


def test_clean_prefix_older_than_a_time_window_is_flagged_not_wrong():
    """#915: a flush interval is how often a flush starts, not a maximum age. Window 100 ms, oldest lost write 230 ms."""

    def j(rule, prefix=5, window=("time", 100), klass="bounded"):
        return oracle.judge_inv2(klass, 4, 2, prefix, window, [230.0, 10.0], rule)

    new = j(oracle.INV2_RULE_AGE)
    assert (new["status"], new["window_fits"], new["older_than_window"]) == ("result", False, True)
    assert new["lost_age_ms_max"] == 230.0
    old = j(oracle.INV2_RULE_ORIGINAL)  # the rows recorded so far keep their judgement
    assert old["status"] == "fail" and "older_than_window" not in old
    for still_wrong in (
        j(oracle.INV2_RULE_AGE, prefix=None),
        j(oracle.INV2_RULE_AGE, window=("none", None)),
        j(oracle.INV2_RULE_AGE, window=("count", 1)),
        j(oracle.INV2_RULE_AGE, klass="strict"),
    ):
        assert still_wrong["status"] == "fail" and "older_than_window" not in still_wrong
    for age, status in ((1000.0, "result"), (1000.1, "fail")):  # ten times the window is the limit
        assert oracle.judge_inv2("bounded", 4, 2, 5, ("time", 100), [age], oracle.INV2_RULE_AGE)["status"] == status
    assert inspect.signature(oracle.check_invariants).parameters["inv2_rule"].default == oracle.INV2_RULE_ORIGINAL
    assert lc.INV2_RULE == oracle.INV2_RULE_AGE  # the next run is built with the amendment
    with pytest.raises(ValueError):
        j("2000-01-01")


def test_flagged_loss_is_printed_with_its_age():
    entry = oracle.judge_inv2("bounded", 4, 2, 5, ("time", 100), [230.0], oracle.INV2_RULE_AGE)
    kills = [{"invariants": {"INV2": entry, "INV1": {"status": "pass"}}, "failures": []}]
    text = kill.summary(kills, "bounded")
    assert "230 ms" in text and oracle.OLDER_THAN_WINDOW in text and "within the disclosed window" not in text
    assert kill.oldest_lost(kills) == (230.0, ["time", 100])
    failed = [dict(kills[0], failures=["INV4"])]
    assert "230 ms" in kill.summary(failed, "bounded")
    row = {
        "backend": "mongodb",
        "durability_class": "bounded",
        "workload": "kill",
        "kills": kills,
        "kills_planned": 1,
        "summary": text,
        "lost_age_ms_max": 230.0,
        "window_flag": oracle.OLDER_THAN_WINDOW,
    }
    line = [x for x in series.measurements_md([row]).splitlines() if x.startswith("| mongodb | bounded | 1 |")]
    assert f"| 230 | {oracle.OLDER_THAN_WINDOW} | none |" in line[0]
    cell = {"outcome": "answered", "short": False, "index_mean": None, "outcomes": {"answered": 3}}
    cell |= {"window_flag": oracle.OLDER_THAN_WINDOW, "lost_age_ms_max": 230.0}
    assert "older than its documented window (oldest lost 230 ms)" in analyze.table({"cells": {"c": cell}})


def test_an_old_clean_prefix_loss_passes_the_recovery_checks(mdl):
    """#915 through `check_invariants`: a clean prefix, window 100 ms, the oldest lost operation 230 ms old."""
    k, lost = 30, 5
    state = mdl.after(k - lost)
    ledger = (mdl.ledger_a(k - lost), data.LEDGER_TOTAL - mdl.ledger_a(k - lost))
    ages = {j: 230.0 for j in range(k)}

    def run(rule):
        return oracle.check_invariants(
            mdl,
            state,
            [],
            ledger,
            k,
            k,
            "bounded",
            {"ok": True, "s": 0.01},
            window=("time", 100),
            ack_ages_ms=ages,
            inv2_rule=rule,
        )

    new = run(oracle.INV2_RULE_AGE)
    assert oracle.failures(new) == [] and new["invariants"]["INV2"]["older_than_window"]
    assert oracle.failures(run(oracle.INV2_RULE_ORIGINAL)) == ["INV2"]


def test_the_worker_of_a_kill_cell_gets_the_memory_cap_at_every_start(tmp_path, pids, monkeypatch):
    """An in-process engine sizes itself from `LIFELANE_MEM_GB`: the first start and each restart after a kill have it."""
    monkeypatch.delenv("LIFELANE_MEM_GB", raising=False)
    seen = []

    class Recording(kill.WorkerProc):
        def __init__(self, *a, **kw):
            seen.append((kw.get("env") or {}).get("LIFELANE_MEM_GB"))
            super().__init__(*a, **kw)

    monkeypatch.setattr(kill, "WorkerProc", Recording)
    s = data.generate(SMALL)
    kill.run_life(s, "sqlite", "strict", str(tmp_path / "l"), kill.plan_kills(s, 2, 9)[0], dim=8, mem_gb=7)
    assert len(seen) >= 3 and set(seen) == {"7"}


def test_the_worker_of_a_served_engine_gets_no_memory_cap(tmp_path, monkeypatch):
    seen = []

    class Box:
        endpoint, created = "localhost:1", False

        def __init__(self, *a, **kw):
            pass

        def running(self):
            return True

        def remove(self):
            pass

    def worker(*a, **kw):
        seen.append(kw.get("env"))
        raise RuntimeError("stop here")

    served = le.ServedDouble.key  # a server that has a container of its own
    monkeypatch.setattr(kill.served_mod, "ServedContainer", Box)
    monkeypatch.setattr(kill, "WorkerProc", worker)
    monkeypatch.setattr(le.engine_class(served), "container", classmethod(lambda cls, durability, mem_gb: {}))
    with pytest.raises(RuntimeError, match="stop here"):
        kill.run_life(data.generate(SMALL), served, "strict", str(tmp_path / "l"), [], dim=8, mem_gb=7)
    assert seen == [{kill.served_mod.ENDPOINT_ENV: "localhost:1"}]
