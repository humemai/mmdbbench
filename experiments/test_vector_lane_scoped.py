"""vector_lane: the two searches within a scope, `tenant_top10` and `filtered_top10` (humemai/mmdbbench#899). No engine, no docker."""

import dataclasses
import struct

import numpy as np
import pytest

import memory_peak
from vector_lane import cell, containers, datasets, engines, schedule, scoped, scoring, verdict


@pytest.fixture(autouse=True)
def _no_container_sweep(monkeypatch):
    monkeypatch.setattr(containers, "sweep_dead_owners", lambda *a, **k: [])


def test_the_two_workloads_are_cells_of_their_own_on_the_same_files():
    base = datasets.SPECS["cohere1m"]
    for scope in ("tenant", "filtered"):
        s = datasets.SPECS[f"cohere1m-{scope}"]
        assert s.scope == scope and (s.base, s.queries, s.engine_metric) == (base.base, base.queries, "cosine")
    assert base.scope == "" and datasets.SPECS["sift1m"].scope == ""
    cells = schedule.small_cells(engines.support_table())
    assert len(cells) == 12 * 4 and "qdrant/cohere1m-tenant" in cells and "pgvector/cohere1m-filtered" in cells


def test_tenants_are_seeded_unequal_and_cover_every_row():
    sizes = scoped.tenant_sizes(1_000_000)
    assert len(sizes) == 1000 and sizes.sum() == 1_000_000 and sizes.min() >= 1
    assert 400 < np.median(sizes) < 800 and sizes.max() > 5000  # log-normal, not all equal
    v = scoped.field_values("tenant", 20_000)
    assert sorted(np.bincount(v)) == sorted(scoped.tenant_sizes(20_000))
    scoped.field_values.cache_clear()
    assert np.array_equal(v, scoped.field_values("tenant", 20_000))
    assert scoped.tenant_sizes(1000).tolist() == scoped.tenant_sizes(1000).tolist()


def test_the_filter_keeps_exactly_one_percent():
    n = 20_000
    v = scoped.field_values("filtered", n)
    assert sorted(v.tolist()) == list(range(n))
    conds = scoped.conditions("filtered", n, 50)
    assert all(int(((v >= lo) & (v < hi)).sum()) == 200 for lo, hi in conds)
    assert len(set(conds)) > 40  # a window per query, so no engine can prepare for one


def test_a_missing_row_and_a_row_outside_the_scope_count_against_recall():
    rng = np.random.default_rng(1)
    base = rng.normal(size=(60, 4)).astype("f4")
    queries = rng.normal(size=(2, 4)).astype("f4")
    values = np.array([0] * 40 + [1] * 8 + [2] * 12, dtype=np.int32)
    ans = scoped.Answers("cosine", base, queries, values, [0, 1])
    assert ans.sizes == [40, 8] and ans.want == [10, 8]  # a tenant with 8 rows owes 8

    def top(i, rows, k):
        s = scoring.exact_scores_matrix("cosine", base[rows], queries[i])
        return [int(rows[j]) for j in np.argsort(s)[:k]]

    exact = [top(0, np.arange(40), 10), top(1, np.arange(40, 48), 10)]
    assert ans.recall(base, queries, exact, 1e-5) == (1.0, 0, 0)
    rec, short, outside = ans.recall(base, queries, [exact[0][:5], exact[1]], 1e-5)
    assert rec == 0.75 and short == 1 and outside == 0
    rec, _, outside = ans.recall(base, queries, [exact[0][:9] + [50], exact[1]], 1e-5)
    assert rec == 0.95 and outside == 1


def test_no_breadth_reaches_the_target_means_the_exact_search():
    switched = []
    point = scoped.choose(lambda b: 1.0 if b is None else 0.5, lambda: switched.append(True))
    assert point["outcome"] == "exact" and point["breadth"] is None and point["recall"] == 1.0 and switched
    point = scoped.choose(lambda b: 1.0 if b >= 40 else 0.5, lambda: switched.append(True))
    assert point["outcome"] == "reached" and point["breadth"] == 40 and len(switched) == 1


def test_every_arm_has_a_documented_form_of_both_searches():
    for arm in engines.SCHEDULED:
        for scope, workload in scoped.WORKLOADS.items():
            cls = scoped.engine_class(arm, scope)
            assert issubclass(cls, engines.ENGINES[arm]) and cls.arm == arm, (arm, workload)
            assert cls.FORM[scope] and cls.EXACT_FORM[scope] and "https://" in cls.DOC[scope]
        assert scoped.engine_class(arm, "") is engines.ENGINES[arm]


class FakeScoped(engines.Engine):
    """Answers exactly within the scope; below breadth 40 it drops half of each answer, as an engine that filters after the search does."""

    arm = "fake_scoped"
    metrics = frozenset({"cosine"})
    breadth_kind = "ef"
    RESTARTABLE = False

    def open(self, existing=False):
        self.version = "fake 1"

    def load(self, base):
        self.base = np.asarray(base)
        self.values = scoped.field_values(self.scope, len(base))
        self.ingest_s = 0.1

    def build_index(self):
        self.index_s = 0.1

    def row_count(self):
        return len(self.base)

    def set_breadth(self, value):
        self.ef = value

    def set_exact(self):
        self.ef = 10**9

    def read_index_metric(self):
        return "cosine"

    def search(self, q, k):
        lo, hi = scoped.Answers._range(self.cond)
        rows = np.flatnonzero((self.values >= lo) & (self.values < hi))
        s = scoring.exact_scores_matrix("cosine", self.base[rows], q)
        ids = [int(x) for x in rows[np.argsort(s)[:k]]]
        return ids if self.ef >= self.floor else ids[: len(ids) // 2]

    def durability_fields(self):
        return {}


def run(tmp_path, monkeypatch, scope, floor, n_queries=50, **attrs):
    rng = np.random.default_rng(7)
    for name, rows in (("b.bin", rng.normal(size=(3000, 8))), ("q.bin", rng.normal(size=(50, 8)))):
        with open(tmp_path / name, "wb") as f:
            f.write(struct.pack("<II", len(rows), 8))
            f.write(rows.astype("f4").tobytes())
    spec = dataclasses.replace(datasets.SPECS[f"caselaw1536-{scope}"], id="toy_s", dim=8, queries="q.bin")
    monkeypatch.setitem(datasets.SPECS, "toy_s", spec)
    cls = type("F", (FakeScoped,), {"scope": scope, "floor": floor, **attrs})
    monkeypatch.setattr(scoped, "engine_class", lambda arm, s: cls)
    return cell.run_cell(
        "fake_scoped",
        "toy_s",
        1,
        "solo",
        data_root=str(tmp_path),
        workdir=str(tmp_path / "w"),
        cpus=None,
        smoke_base=str(tmp_path / "b.bin"),
        n_base=3000,
        n_queries=n_queries,
        calibrate=True,
        oppoints_path=str(tmp_path / "op.json"),
    )


@pytest.mark.parametrize("scope,workload", sorted(scoped.WORKLOADS.items()))
def test_a_cell_chooses_the_effort_on_other_queries_and_says_which_form_ran(tmp_path, monkeypatch, scope, workload):
    row = run(tmp_path, monkeypatch, scope, floor=40)
    assert row["error"] is None, row["error"]
    assert row["workload"] == workload and row["outcome"] == "reached" and row["recall10"] == 1.0
    assert row["operating_breadth"] == 40 and row["search_effort"] == "ladder" and row["rows_outside_scope"] == 0
    assert row["n_calibration_queries"] == 10 and row["n_queries"] == 40 and row["p50_ms"] > 0


def test_the_cpu_window_is_marked_around_the_one_timed_pass(tmp_path, monkeypatch):
    marks = []
    monkeypatch.setattr(memory_peak, "window_mark", lambda name, ops=0: marks.append((name, ops)))
    assert run(tmp_path, monkeypatch, "filtered", floor=40)["error"] is None
    assert marks == [("start", 0), ("end", 40)]


def test_a_cell_falls_back_to_the_exact_search(tmp_path, monkeypatch):
    row = run(tmp_path, monkeypatch, "tenant", floor=10**6)
    assert row["search_effort"] == "exact" and row["operating_breadth"] is None and row["recall10"] == 1.0


@pytest.mark.parametrize("ef,effort", [(40, "none"), (10, "exact")])
def test_an_index_with_no_breadth_is_measured_once_and_falls_back_to_the_exact_search(
    tmp_path, monkeypatch, ef, effort
):
    row = run(tmp_path, monkeypatch, "filtered", floor=40, ef=ef, breadth_kind=None, one_point=True)
    assert row["error"] is None, row["error"]
    assert row["search_effort"] == effort and row["operating_breadth"] is None and row["recall10"] == 1.0
    assert row["n_calibration_queries"] == 10 and len(row["calibration_tried"]) == 1


def test_a_cell_with_too_few_queries_to_hold_some_back_chooses_on_the_timed_ones(tmp_path, monkeypatch):
    row = run(tmp_path, monkeypatch, "filtered", floor=40, n_queries=3, ef=40, breadth_kind=None, one_point=True)
    assert row["error"] is None, row["error"]
    assert row["n_queries"] == row["n_calibration_queries"] == 3 and row["recall10"] == 1.0
    assert not (tmp_path / "op.json").exists()  # a run with all queries does not take this choice


def test_humemdb_ranks_by_two_keys_only_in_the_exact_search():
    e = object.__new__(scoped.engine_class("humemdb", "tenant"))
    sent = []

    class Connection:
        def execute(self, sql, params):
            sent.append(sql)
            return self

        def fetchall(self):
            return []

    e.cx, e.cond = Connection(), 3
    e.search(np.zeros(4), 10)
    e.set_exact()
    e.search(np.zeros(4), 10)
    assert "'cosine') LIMIT 10" in sent[0] and "'cosine'), id LIMIT 10" in sent[1]
    assert not e.one_point and e.breadth_kind == "search_list_size"
    assert "exact over the rows" in e.index_facts()["index_search"]


def test_a_wrong_row_gives_no_speed():
    row = {"outcome": "wrong", "recall10": 0.99, "p50_ms": 1.0, "qps": 5.0}
    assert verdict.metric_value(row, "p50_ms") is None and verdict.metric_value(row, "qps") is None


@pytest.mark.parametrize("scope", ["tenant", "filtered"])
def test_pgvector_sets_iterative_scans_for_the_filter_only(scope, monkeypatch):
    sent = []

    class Cur:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def execute(self, sql, params=None):
            sent.append(sql)

    cls = scoped.engine_class("pgvector", scope)
    monkeypatch.setattr(engines.PgVector, "build_index", lambda self: None)
    e = cls.__new__(cls)
    e.cx = type("Cx", (), {"cursor": lambda self: Cur()})()
    e.build_index()
    assert ("SET hnsw.iterative_scan = strict_order" in sent) == (scope == "filtered")
