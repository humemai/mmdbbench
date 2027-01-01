"""Vector data for the comparison after 26.12.1 (#1070)."""

import dataclasses
import sys

import numpy as np
import pytest

from vector_lane import cosine_answers, datasets, engines, limits, schedule, scoped


@pytest.mark.parametrize(("size", "m"), [("small", 1), ("large", 10)])
def test_plan(size, m):
    cells = schedule.cells_for_size(engines.support_table(), size)
    assert {schedule.split_cell(cell)[1] for cell in cells} == {
        f"cohere{m}m",
        f"cohere{m}m-tenant",
        f"cohere{m}m-filtered",
        f"sift{m}m",
    }
    plan = schedule.build_schedule(cells, control=f"sqlite_vec1/sift{m}m")
    assert len(cells) == 48 and schedule.check_schedule(plan)
    for name in cells:
        spec = datasets.SPECS[schedule.split_cell(name)[1]]
        assert spec.n_base == m * 1_000_000
        assert limits.cell_limit_s(spec) == limits.load_cap_s(spec) == plan["run_cap_s"] - 130


def write_rows(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as f:
        np.asarray((9999, data.shape[1]), dtype="<u4").tofile(f)
        data.tofile(f)


def test_cohere_answers_and_reader(tmp_path, monkeypatch):
    spec = dataclasses.replace(datasets.SPECS["cohere1m"], n_base=151, n_queries=9, dim=8)
    monkeypatch.setitem(datasets.SPECS, spec.id, spec)
    rng = np.random.default_rng(42)
    base = (rng.normal(size=(151, 8)) * 14).astype("<f4")
    queries = rng.normal(size=(9, 8)).astype("<f4")
    write_rows(tmp_path / spec.base, base)
    write_rows(tmp_path / spec.queries, queries)
    monkeypatch.setattr(sys, "argv", ["cosine_answers", "--data-root", str(tmp_path), "--dataset", spec.id])
    cosine_answers.main()
    with pytest.raises(FileExistsError):
        cosine_answers.main()
    data = datasets.load_dataset(spec.id, tmp_path)
    assert data.gt_source == "exact-cosine"
    ids, distances = datasets.exact_gt("cosine", base, queries)
    np.testing.assert_array_equal(data.gt_ids, ids)
    np.testing.assert_allclose(data.gt_scores, distances, atol=1e-7)
    assert data.files[-1]["sha256"] == datasets.sha256_file(tmp_path / spec.gt)
    wrong = dataclasses.replace(spec, id="cohere10m")
    monkeypatch.setitem(datasets.SPECS, wrong.id, wrong)
    with pytest.raises(datasets.DataError, match="wrong cosine reference"):
        datasets.load_dataset(wrong.id, tmp_path)
    for scope in ("tenant", "filtered"):
        name = f"cohere1m-{scope}"
        scoped_spec = dataclasses.replace(datasets.SPECS[name], n_base=len(base), n_queries=len(queries), dim=8)
        monkeypatch.setitem(datasets.SPECS, name, scoped_spec)
        monkeypatch.setattr(sys, "argv", ["cosine_answers", "--data-root", str(tmp_path), "--dataset", name])
        cosine_answers.main()
        ds = datasets.load_dataset(name, tmp_path)
        assert ds.gt_source == "precomputed-scope"
        values = scoped.field_values(scope, len(base))
        conds = scoped.conditions(scope, len(base), len(queries))
        idx = [0, 4, 8]
        args = ("cosine", base, queries[idx], values, [conds[i] for i in idx])
        expected = scoped.Answers(*args)
        cached = scoped.Answers(*args, thresholds=ds.gt_scores[idx])
        assert (expected.threshold, expected.want, expected.sizes) == (cached.threshold, cached.want, cached.sizes)


def test_cosine_ties_across_blocks_and_batches():
    base = np.array([[1, 0], [0, 3], [4, 0], [7, 0], [9, 0]])
    ids, scores = cosine_answers.top_cosine(base, [[1, 0], [0, 2]], block=3, batch=1, k=2)
    np.testing.assert_array_equal(ids, [[0, 2], [1, 0]])
    np.testing.assert_array_equal(scores, [[1, 1], [1, 0]])


def test_bigann_u8_converted_in_batches(tmp_path, monkeypatch):
    spec = dataclasses.replace(datasets.SPECS["sift10m"], n_base=100, dim=2, n_queries=1)
    monkeypatch.setitem(datasets.SPECS, spec.id, spec)
    base = np.arange(200, dtype="u1").reshape(-1, 2)
    query = np.array([[0, 1]], dtype="u1")
    write_rows(tmp_path / spec.base, base)
    write_rows(tmp_path / spec.queries, query)
    ids, scores = datasets.exact_gt("l2sq", base, query)
    with (tmp_path / spec.gt).open("xb") as f:
        np.asarray(ids.shape, dtype="<u4").tofile(f)
        ids.tofile(f)
        scores.tofile(f)
    data = datasets.load_dataset(spec.id, tmp_path)
    assert data.base.dtype == np.uint8 and data.queries.dtype == np.float32
    block = next(engines.chunks(data.base))[1]
    assert block.dtype == np.float32
    np.testing.assert_array_equal(block, base)
    np.testing.assert_array_equal(data.gt_scores, scores)


def test_pgvector_reserves_locks_for_the_large_partitioned_load():
    for large, scope in ((True, "tenant"), (True, "filtered"), (False, "tenant")):
        cls = scoped.engine_class("pgvector", scope)
        args = cls(engines.Config(768, "cosine", 4, large=large)).server_flags()
        assert ("max_locks_per_transaction=1024" in args) == (large and scope == "tenant")
