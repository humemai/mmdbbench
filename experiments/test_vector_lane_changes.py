"""vector_lane: `changing_top10`, adds, replacements, and deletes between searches (humemai/mmdbbench#907). No engine, no docker."""

import collections
import dataclasses
import struct

import numpy as np
import pytest

from vector_lane import cell, changes, containers, datasets, engines, scoring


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


def run(tmp_path, monkeypatch, left_s=None, writer=FakeWriter, **attrs):
    rng = np.random.default_rng(7)
    for name, rows in (("b.bin", rng.normal(size=(2000, 8))), ("q.bin", rng.normal(size=(50, 8)))):
        rows /= np.linalg.norm(rows, axis=1, keepdims=True)
        with open(tmp_path / name, "wb") as f:
            f.write(struct.pack("<II", len(rows), 8))
            f.write(rows.astype("f4").tobytes())
    spec = dataclasses.replace(datasets.SPECS["caselaw1536"], dim=8, queries="q.bin")
    monkeypatch.setitem(datasets.SPECS, "caselaw1536", spec)
    monkeypatch.setitem(engines.ENGINES, "fake_changes", type("F", (Fake,), attrs))
    monkeypatch.setitem(changes.FORMS, "fake_changes", writer)
    seen = []

    def after(engine, row, ds):
        first = dict(row)
        seen.extend([first, changes.run(engine, row, ds, spec, str(tmp_path), left_s)])
        assert row == first  # the second row leaves the cell's own as it was

    row = cell.run_cell(
        "fake_changes",
        "caselaw1536",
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


def test_the_cell_row_is_complete_before_the_changes_run_on_the_same_engine(tmp_path, monkeypatch):
    first, second = run(tmp_path, monkeypatch)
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


def test_a_failure_is_the_second_rows_outcome(tmp_path, monkeypatch):
    class Broken(FakeWriter):
        def add(self, ident, vec):
            raise RuntimeError("no")

    _, second = run(tmp_path, monkeypatch, writer=Broken)
    assert second["outcome"] == "error" and second["error"] == "RuntimeError: no"


def test_every_arm_of_the_lane_has_a_documented_write_form():
    assert set(changes.FORMS) == set(engines.SCHEDULED)
    assert all("https://" in c.__doc__ for c in changes.FORMS.values())


def test_the_time_cap_ends_the_list_and_the_row_says_how_many_ran(tmp_path, monkeypatch):
    monkeypatch.setattr(changes, "SMOKE_CAP_S", 0)
    _, second = run(tmp_path, monkeypatch)
    assert second["error"] is None, second["error"]
    assert second["ops_run"] == 0 and second["stopped_by"] == "the time cap" and second["recall10"] is None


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
