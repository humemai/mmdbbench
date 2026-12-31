"""vector_lane: `changing_top10`, adds, replacements, and deletes between searches (humemai/mmdbbench#907). No engine, no docker."""

import collections
import dataclasses
import json
import struct
from types import SimpleNamespace

import numpy as np
import pytest

from vector_lane import __main__ as cli
from vector_lane import cell, changes, containers, datasets, engines, queue_run, scoring, verdict


@pytest.fixture(autouse=True)
def _no_container_sweep(monkeypatch):
    monkeypatch.setattr(containers, "sweep_dead_owners", lambda *a, **k: [])


def test_the_list_is_the_same_every_time_and_only_touches_live_rows():
    ops, sources = changes.make_ops(50_000, 5000)
    assert ops == changes.make_ops(50_000, 5000)[0]
    assert collections.Counter(k for k, _, _ in ops) == changes.COUNTS and len(ops) == 30_000
    live, added = set(range(50_000)), 50_000
    for kind, ident, ref in ops:
        if kind == "add":
            assert ident == added and ident not in live
            live.add(ident)
            added += 1
        elif kind != "search":
            assert ident in live
            if kind == "delete":
                live.remove(ident)
    assert len(sources) == 20_000 and sources.max() < 50_000  # a new vector is made from a loaded row
    # the list does not grow with the data set: only the ids and the targets move
    assert len(changes.make_ops(200_000, 5000)[0]) == len(ops)


def test_new_vectors_are_the_rows_after_the_loaded_ones_else_unit_perturbations():
    rng = np.random.default_rng(1)
    base = rng.normal(size=(100, 32)).astype("f4")
    base /= np.linalg.norm(base, axis=1, keepdims=True)
    src = np.array([7, 3, 7])
    v, what = changes.new_vectors(base, src)
    assert "perturbation" in what and np.allclose(np.linalg.norm(v, axis=1), 1, atol=1e-5)
    assert np.all(np.einsum("ij,ij->i", v, base[src]) > 0.9) and not np.allclose(v[0], v[2])
    after = base[50:60]
    v, what = changes.new_vectors(base, src, after)
    assert "after the loaded" in what and np.array_equal(v, after[:3])


def _toy():
    rng = np.random.default_rng(3)
    base = rng.normal(size=(400, 8)).astype("f4")
    queries = rng.normal(size=(20, 8)).astype("f4")
    ids, sc = datasets.exact_gt("l2sq", base, queries, k=30)
    ops, sources = changes.make_ops(400, 20, {"add": 60, "replace": 60, "delete": 200, "search": 40})
    vectors, _ = changes.new_vectors(base, sources)
    return base, queries, ids, sc, ops, vectors


def _exact_answers(base, queries, ops, vectors, stale=False):
    rows = {i: base[i] for i in range(len(base))}
    out = []
    for kind, ident, ref in ops:
        if kind == "search":
            keys = list(rows)
            s = scoring.exact_scores_matrix("l2sq", np.stack([rows[k] for k in keys]), queries[ref])
            out.append([keys[j] for j in np.argsort(s)[:10]])
        elif kind == "delete":
            if not stale:
                del rows[ident]
        else:
            rows[ident] = vectors[ref]
    return out


def test_exact_answers_over_the_live_rows_score_one_and_a_deleted_row_is_seen():
    base, queries, ids, sc, ops, vectors = _toy()
    recalls, dead, live = changes.score(
        base, queries, ids, sc, ops, vectors, _exact_answers(base, queries, ops, vectors), 1e-5
    )
    assert recalls == [1.0] * 40 and dead == 0 and live == 400 + 60 - 200
    _, dead, _ = changes.score(
        base, queries, ids, sc, ops, vectors, _exact_answers(base, queries, ops, vectors, stale=True), 1e-5
    )
    assert dead > 0


class Fake(engines.Engine):
    """An exact engine over a dict."""

    arm = "fake_changes"
    metrics = frozenset({"cosine"})
    lose_deletes = False
    RESTARTABLE = False

    def open(self, existing=False):
        self.version = "fake 1"

    def load(self, base):
        self.rows = {i: np.asarray(base[i], dtype=np.float32) for i in range(len(base))}
        self.ingest_s = 0.1

    def build_index(self):
        self.index_s = 0.1

    def restart_cold(self):
        pass

    def row_count(self):
        return len(self.rows)

    def read_index_metric(self):
        return "cosine"

    def search(self, q, k):
        keys = list(self.rows)
        s = scoring.exact_scores_matrix("cosine", np.stack([self.rows[i] for i in keys]), q)
        return [keys[j] for j in np.argsort(s)[:k]]

    def durability_fields(self):
        return {}


class FakeWriter:
    """A dict."""

    def __init__(self, e):
        self.e = e

    def prepare(self):
        pass

    def add(self, ident, vec):
        self.e.rows[ident] = vec

    replace = add

    def delete(self, ident):
        if not self.e.lose_deletes:
            del self.e.rows[ident]


def run(tmp_path, monkeypatch, left_s=None, writer=FakeWriter, dataset="caselaw1536", **attrs):
    rng = np.random.default_rng(7)
    for name, rows in (("b.bin", rng.normal(size=(2000, 8))), ("q.bin", rng.normal(size=(50, 8)))):
        if dataset == "caselaw1536":
            rows /= np.linalg.norm(rows, axis=1, keepdims=True)
        with open(tmp_path / name, "wb") as f:
            f.write(struct.pack("<II", len(rows), 8))
            f.write(rows.astype("f4").tobytes())
    spec = dataclasses.replace(datasets.SPECS[dataset], dim=8, queries="q.bin")
    monkeypatch.setitem(datasets.SPECS, dataset, spec)
    monkeypatch.setitem(engines.ENGINES, "fake_changes", type("F", (Fake,), attrs))
    monkeypatch.setitem(changes.FORMS, "fake_changes", writer)
    seen = []

    def after(engine, row, ds):
        first = dict(row)
        expected = np.fromfile(tmp_path / "q.bin", dtype="<f4", offset=8).reshape(-1, 8)
        np.testing.assert_array_equal(ds.queries, expected[np.arange(50) % 5 != 4])
        seen.extend([first, changes.run(engine, row, ds, spec, str(tmp_path), left_s)])
        assert row == first  # the second row leaves the cell's own as it was

    row = cell.run_cell(
        "fake_changes",
        dataset,
        1,
        "solo",
        data_root=str(tmp_path),
        workdir=str(tmp_path / "w"),
        cpus=None,
        smoke_base=str(tmp_path / "b.bin"),
        n_base=2000,
        n_queries=50,
        after=after,
    )
    assert row["outcome"] == "reached" and row == seen[0]
    return seen


@pytest.mark.parametrize("dataset", ["caselaw1536", "cohere1m", "cohere10m"])
def test_the_cell_row_is_complete_before_the_changes_run_on_the_same_engine(tmp_path, monkeypatch, dataset):
    first, second = run(tmp_path, monkeypatch, dataset=dataset)
    assert first["workload"] == cell.WORKLOAD and first["ended_at"] and first["p50_ms"] > 0
    assert second["error"] is None, second["error"]
    assert second["workload"] == "changing_top10" and second["outcome"] == "reached" and second["recall10"] == 1.0
    assert second["ops_run"] == second["ops_planned"] == 3000 and second["stopped_by"] == "the end of the list"
    assert (second["add_ops"], second["replace_ops"], second["delete_ops"], second["search_ops"]) == (
        1000,
        1000,
        500,
        500,
    )
    assert second["rows_after"] == second["rows_expected"] == 2500 and second["deleted_rows_returned"] == 0


def test_a_database_that_keeps_deleted_rows_is_wrong(tmp_path, monkeypatch):
    _, second = run(tmp_path, monkeypatch, lose_deletes=True)
    assert second["outcome"] == "wrong" and second["deleted_rows_returned"] > 0


def test_too_little_of_the_cell_limit_left_says_so_and_does_not_run(tmp_path, monkeypatch):
    _, second = run(tmp_path, monkeypatch, left_s=100)
    assert second["outcome"] == "not run" and "100 s" in second["reason"] and "ops_run" not in second


def test_recheck_remaining_budget_after_preparation(tmp_path, monkeypatch):
    class Expensive(FakeWriter):
        def prepare(self):
            super().prepare()
            clock = changes.time.monotonic
            monkeypatch.setattr(changes.time, "monotonic", lambda: clock() + 100)

    _, second = run(tmp_path, monkeypatch, left_s=130, dataset="cohere10m", writer=Expensive)
    assert second["outcome"] == "not run" and "preparation" in second["reason"]
    assert "ops_run" not in second


def test_a_failure_is_the_second_rows_outcome(tmp_path, monkeypatch):
    class Broken(FakeWriter):
        def add(self, ident, vec):
            raise RuntimeError("no")

    _, second = run(tmp_path, monkeypatch, writer=Broken)
    assert second["outcome"] == "error" and second["error"] == "RuntimeError: no"
    assert second["failed_kind"] == "add" and second["failed_id"] == 2000
    assert "failed_query" not in second and "recall10" not in second


@pytest.mark.parametrize("kind", ["add", "replace", "delete", "search"])
def test_failed_operation_reports_only_the_completed_prefix(tmp_path, monkeypatch, kind):
    attempts = []

    class Broken(FakeWriter):
        def prepare(self):
            def fail(*args):
                attempts.append(kind)
                raise RuntimeError("transaction conflict")

            setattr(self.e if kind == "search" else self, kind, fail)

    first, second = run(tmp_path, monkeypatch, writer=Broken, dataset="cohere1m")
    ops, _ = changes.make_ops(2000, 40, {k: c // changes.SMOKE_DIVISOR for k, c in changes.COUNTS.items()})
    index = next(i for i, op in enumerate(ops) if op[0] == kind)
    assert attempts == [kind] and "failed_op" not in first
    summary = json.loads(changes.line(second))
    assert summary["outcome"] == "error" and summary["error"] == "RuntimeError: transaction conflict"
    assert summary["ops_run"] == index and summary["failed_op"] == index + 1
    assert summary["failed_kind"] == kind and summary["failed_id"] == ops[index][1]
    assert summary["failed_query"] == (ops[index][2] if kind == "search" else None)
    assert summary["recall10"] is None


@pytest.mark.parametrize("extra,expected", [(-1, "error"), (0, "error"), (1, "over cap")])
def test_change_failure_over_the_operation_limit_suppresses_speed(tmp_path, monkeypatch, extra, expected):
    cap = changes.limits.core.CAP_S

    class Broken(FakeWriter):
        def prepare(self):
            self.clock = 0
            clock = SimpleNamespace(
                perf_counter=lambda: self.clock, time=changes.time.time, monotonic=changes.time.monotonic
            )
            monkeypatch.setattr(changes, "time", clock)

        def add(self, ident, vec):
            self.clock += cap + extra
            raise RuntimeError("late write")

    first, second = run(tmp_path, monkeypatch, writer=Broken, dataset="cohere1m")
    assert first["outcome"] == "reached" and second["outcome"] == expected
    assert "RuntimeError: late write" in second["error"]
    assert second["failed_kind"] == "add" and second["ops_run"] == second["failed_op"] - 1
    fig = verdict.changes_figure([_second(), second])
    if expected == "over cap":
        assert second["cap_s"] == cap and fig["outcome"] == "over cap"
        assert not set(verdict.CHANGE_SPEEDS) & (set(fig) | set(fig["range"]))
    else:
        assert "cap_s" not in second and fig["outcome"] == "reached"


def test_every_arm_of_the_lane_has_a_documented_write_form():
    assert set(changes.FORMS) == set(engines.SCHEDULED)
    assert all("https://" in c.__doc__ for c in changes.FORMS.values())


def test_the_time_cap_ends_the_list_and_the_row_says_how_many_ran(tmp_path, monkeypatch):
    monkeypatch.setattr(changes, "SMOKE_CAP_S", 0)
    _, second = run(tmp_path, monkeypatch)
    assert second["error"] is None, second["error"]
    assert second["ops_run"] == 0 and second["stopped_by"] == "the time cap" and second["recall10"] is None


def test_capped_prefix_uses_held_out_queries_and_live_answers(tmp_path, monkeypatch):
    execute = changes.execute

    def prefix(engine, writer, ops, vectors, queries, cap_s, *, failure_row):
        assert len(queries) == 40
        return execute(engine, writer, ops[:150], vectors, queries, cap_s, failure_row=failure_row)

    monkeypatch.setattr(changes, "execute", prefix)
    _, second = run(tmp_path, monkeypatch, dataset="cohere1m")
    assert second["ops_run"] == 150 and second["stopped_by"] == "the time cap"
    assert second["recall10"] == 1 and second["outcome"] == "reached"


def test_writes_that_did_not_take_effect_are_wrong(tmp_path, monkeypatch):
    class Drops(FakeWriter):
        def add(self, ident, vec):
            pass

        def replace(self, ident, vec):
            self.e.rows.get(ident)

        def delete(self, ident):
            self.e.rows.pop(ident, None)

    _, second = run(tmp_path, monkeypatch, writer=Drops)
    assert second["rows_after"] != second["rows_expected"] and second["outcome"] == "wrong"


def _second(outcome="reached", f=1.0, recall=0.97, **more):
    row = {"outcome": outcome, "recall10": recall, "ops_run": 100, "deleted_rows_returned": 0}
    row.update({m: f for m in verdict.CHANGE_SPEEDS})
    row.update({f"{kind}_ops": 5000 for kind in verdict.CHANGE_KINDS})
    return {**row, **more}


def test_the_changes_figure_is_the_median_of_the_counted_runs_and_says_a_spread():
    fig = verdict.changes_figure([_second(f=1.0), _second(f=2.0), _second(f=4.0), _second("error", f=99.0)])
    assert fig["outcome"] == "reached" and fig["n"] == 3 and fig["outcomes"] == {"reached": 3, "error": 1}
    assert fig["add_p50_ms"] == 2.0 and fig["search_p99_ms"] == 2.0 and fig["ops_run"] == 100
    assert fig["spread"] == pytest.approx(3.0) and fig["spread_over_limit"] is True
    assert verdict.changes_figure([_second(), _second(f=1.01)])["spread_over_limit"] is False


def test_a_run_just_under_the_recall_floor_stays_in_the_speed_medians():
    fig = verdict.changes_figure([_second("not reached", f=100.0, recall=0.94), _second(f=1.0, recall=0.96)])
    assert fig["outcome"] == "reached" and fig["n"] == 2 and fig["add_p50_ms"] == 50.5
    assert fig["spread_over_limit"] is True


@pytest.mark.parametrize(
    "rows,outcome",
    [
        ([_second(), _second("wrong")], "wrong"),
        ([_second(), _second("over cap")], "over cap"),
        ([_second("not reached", recall=0.9)], "not reached"),
        ([_second("not run")], "not run"),
        ([_second("error"), _second("not run")], "error"),
    ],
)
def test_no_speed_unless_the_recall_is_reached_and_nothing_is_wrong(rows, outcome):
    fig = verdict.changes_figure(rows)
    assert fig["outcome"] == outcome and not set(verdict.CHANGE_SPEEDS) & (set(fig) | set(fig["range"]))


def test_the_verdict_command_adds_the_entry_and_leaves_the_cell_as_it_was(tmp_path, capsys):
    cid, ctl, copy = "pgvector/caselaw1536", "sqlite_vec1/sift1m", "sqlite_vec1/sift1m@aa"
    cell_row = {
        "backend": "pgvector",
        "dataset": "caselaw1536",
        "mode": "parallel",
        "role": "data",
        "outcome": "reached",
    }
    cell_row.update({"p50_ms": 2.0, "qps": 500.0, "ingest_s": 1.0, "index_s": 1.0, "cpus_ok": True, "error": None})
    rows = [{**cell_row, "job": f"q{i}", "rep": i} for i in range(1, 4)]
    rows[2].update(error="boom", outcome="error")  # its cell run is not valid: its changes row does not count
    rows[2]["durability_readback"] = {"synchronous_commit": "off"}  # an invalid run still says which setting ran
    log = [{"job": f"q{i}", "cell": cid, "foreign_busy_cores": 0.0, "end": i} for i in range(1, 4)]
    (tmp_path / "rows.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    (tmp_path / "queue.jsonl").write_text("".join(json.dumps(r) + "\n" for r in log))
    (tmp_path / "queue.json").write_text(json.dumps({"jobs": [], "control": {"cell": ctl, "copy": copy}}))
    assert cli.main(["verdict", "--out-dir", str(tmp_path)]) == 0
    before = json.loads(capsys.readouterr().out)
    second = [_second(f=f, job=f"q{i}") for i, f in ((1, 1.0), (2, 3.0), (3, 100.0))]
    (tmp_path / "changes_rows.jsonl").write_text("".join(json.dumps(r) + "\n" for r in second))
    assert cli.main(["verdict", "--out-dir", str(tmp_path)]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["cells"] == before["cells"] and before["changes"] == {}
    assert out["cells"][cid]["durability"]["setting"] == "synchronous_commit=off"
    assert out["changes"][cid]["n"] == 2 and out["changes"][cid]["replace_p50_ms"] == 2.0


def test_the_learned_peak_takes_the_higher_of_the_container_before_and_after_the_changes():
    log = [
        {"job": "c1", "cell": "a/x", "memory_peak_mib": 100.0},
        {"job": "c2", "cell": "b/y", "memory_peak_mib": 100.0},
    ]
    rows = [{"job": j, "outcome": "reached", "container_peak_mib": 1000.0} for j in ("c1", "c2")]
    after = [{"job": "c1", "container_peak_mib": 1500.0}, {"job": "c2", "container_peak_mib": None}]
    assert queue_run.learn_peaks(log, rows, changes=after) == {"a/x": 1600.0, "b/y": 1100.0}


def test_a_served_engines_changes_row_has_its_containers_peak(tmp_path, monkeypatch):
    monkeypatch.setattr(changes.memory_peak, "container_peak_by_name_mib", lambda name, *a: 321.0)
    for m in (cell, changes):
        monkeypatch.setattr(m, "container_of", lambda e: "c")
    _, second = run(tmp_path, monkeypatch, name="c")
    assert second["container_peak_mib"] == 321.0


def test_a_served_engines_changes_row_has_the_swap_its_server_could_use(tmp_path, monkeypatch):
    stop = changes.memory_peak.Meter.stop
    monkeypatch.setattr(changes.memory_peak.Meter, "stop", lambda self: {**stop(self), "server_swap_max_bytes": 0})
    monkeypatch.setattr(changes.memory_peak, "container_peak_by_name_mib", lambda name, *a: 321.0)
    for m in (cell, changes):
        monkeypatch.setattr(m, "container_of", lambda e: "c")
    _, second = run(tmp_path, monkeypatch, name="c")
    assert second["server_swap_max_bytes"] == 0


def test_the_verdict_carries_the_fewest_operations_of_each_kind_of_the_counted_runs():
    fig = verdict.changes_figure([_second(), _second(search_ops=700), _second("error", add_ops=3)])
    assert (fig["add_ops"], fig["search_ops"]) == (5000, 700)
