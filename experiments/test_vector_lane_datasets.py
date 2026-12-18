"""vector_lane: the published-file readers (humemai/mmdbbench#265). The prefix files are not header-patched: the size gives the row count."""

import dataclasses
import json
import os
import struct

import numpy as np
import pytest

from vector_lane import datasets


def write_bin(path, rows, header_count=None):
    n, d = rows.shape
    with open(path, "wb") as f:
        f.write(struct.pack("<II", header_count if header_count is not None else n, d))
        f.write(rows.astype("<f4").tobytes())


def write_gt(path, ids, scores):
    q, k = ids.shape
    with open(path, "wb") as f:
        f.write(struct.pack("<II", q, k))
        f.write(ids.astype("<u4").tobytes())
        f.write(scores.astype("<f4").tobytes())


def test_row_count_comes_from_the_file_size_not_the_header(tmp_path):
    p = str(tmp_path / "base.bin")
    write_bin(p, np.ones((50, 8)), header_count=35_000_000)
    assert datasets.read_header(p) == (35_000_000, 8)
    assert datasets.rows_in_file(p, 8) == 50
    m = datasets.open_rows(p, 8, 50)
    assert m.shape == (50, 8)


def test_strict_prefix_fails_when_the_file_holds_another_count(tmp_path):
    p = str(tmp_path / "base.bin")
    write_bin(p, np.ones((50, 8)), header_count=7_414_023)
    with pytest.raises(datasets.DataError, match="holds 50 rows"):
        datasets.open_rows(p, 8, 60)
    with pytest.raises(datasets.DataError, match="holds 50 rows"):
        datasets.open_rows(p, 8, 40)
    assert datasets.open_rows(p, 8, 40, strict=False).shape == (40, 8)


def test_partial_row_and_wrong_dimension_are_refused(tmp_path):
    p = str(tmp_path / "base.bin")
    write_bin(p, np.ones((5, 8)))
    with open(p, "ab") as f:
        f.write(b"\0\0")
    with pytest.raises(datasets.DataError, match="whole number"):
        datasets.rows_in_file(p, 8)
    with pytest.raises(datasets.DataError, match="header dimension"):
        datasets.open_rows(p, 4, 5, strict=False)


def test_ground_truth_reader_checks_size_and_order(tmp_path):
    ids = np.arange(12).reshape(3, 4)
    sc = np.cumsum(np.ones((3, 4)), axis=1)
    p = str(tmp_path / "gt")
    write_gt(p, ids, sc)
    got_ids, got_sc = datasets.read_gt(p, n_queries=2, k=3)
    assert got_ids.shape == (2, 3) and got_sc.dtype == np.float32 and got_ids[1, 0] == 4
    write_gt(p, ids, sc[:, ::-1].copy())
    with pytest.raises(datasets.DataError, match="ascending"):
        datasets.read_gt(p)
    with open(p, "ab") as f:
        f.write(b"x")
    with pytest.raises(datasets.DataError, match="does not match"):
        datasets.read_gt(p)


def test_specs_follow_the_preregistration():
    s = datasets.SPECS
    assert (s["wiki768"].dim, s["wiki768"].score_metric, s["wiki768"].tol, s["wiki768"].n_queries) == (
        768,
        "ip",
        1e-4,
        5000,
    )
    assert (s["caselaw1536"].dim, s["caselaw1536"].score_metric, s["caselaw1536"].tol, s["caselaw1536"].n_queries) == (
        1536,
        "l2sq",
        1e-5,
        5000,
    )
    # the next pass asks caselaw1536 with cosine and sift1m with L2; the published squared L2 scores still score the caselaw answers (unit length: same ranking)
    assert (s["caselaw1536"].engine_metric, s["sift1m"].engine_metric) == ("cosine", "l2")
    assert s["sift1m"].size == "small" and s["deep96"].size == "large" and s["deep96"].n_base == 9_990_000
    assert all(x.n_base == 1_000_000 for x in (s["wiki768"], s["caselaw1536"], s["sift1m"]))


def test_load_dataset_published_path_checks_manifest_and_answers(tmp_path, monkeypatch):
    root = str(tmp_path)
    rng = np.random.default_rng(1)
    base, q = rng.normal(size=(60, 8)).astype("f4"), rng.normal(size=(7, 8)).astype("f4")
    os.makedirs(tmp_path / "d")
    write_bin(str(tmp_path / "d/base.bin"), base, header_count=999_999)
    write_bin(str(tmp_path / "d/q.bin"), q)
    from vector_lane.scoring import exact_scores_matrix

    sc = np.array([np.sort(exact_scores_matrix("l2sq", base, x))[:10] for x in q])
    ids = np.array([np.argsort(exact_scores_matrix("l2sq", base, x), kind="stable")[:10] for x in q])
    write_gt(str(tmp_path / "d/gt"), ids, sc)
    spec = dataclasses.replace(
        datasets.SPECS["caselaw1536"],
        id="toy",
        dim=8,
        base="d/base.bin",
        queries="d/q.bin",
        gt="d/gt",
        n_base=60,
        n_queries=5,
    )
    monkeypatch.setitem(datasets.SPECS, "toy", spec)
    size = os.path.getsize(tmp_path / "d/base.bin")
    entries = [
        {"file": f, "bytes": os.path.getsize(tmp_path / f), "sha256": "0" * 64}
        for f in ("d/base.bin", "d/q.bin", "d/gt")
    ]
    (tmp_path / "manifest.json").write_text(json.dumps({"entries": entries}))
    ds = datasets.load_dataset("toy", root)
    assert ds.gt_source == "published" and ds.n_base == 60 and len(ds.queries) == 5 and size > 0
    assert [e["file"] for e in ds.files] == ["d/base.bin", "d/q.bin", "d/gt"]
    entries[0]["bytes"] += 1
    (tmp_path / "manifest.json").write_text(json.dumps({"entries": entries}))
    with pytest.raises(datasets.DataError, match="manifest says"):
        datasets.load_dataset("toy", root)
    entries[0]["bytes"] -= 1
    (tmp_path / "manifest.json").write_text(json.dumps({"entries": entries}))
    with pytest.raises(datasets.DataError, match="sha256"):
        datasets.load_dataset("toy", root, verify_sha=True)


def test_smoke_prefix_uses_bruteforce_answers_and_says_so(tmp_path, monkeypatch):
    rng = np.random.default_rng(2)
    write_bin(str(tmp_path / "b.bin"), rng.normal(size=(40, 8)).astype("f4"), header_count=35_000_000)
    write_bin(str(tmp_path / "q.bin"), rng.normal(size=(6, 8)).astype("f4"))
    spec = dataclasses.replace(datasets.SPECS["wiki768"], id="toy2", dim=8, queries="q.bin", n_base=40, n_queries=3)
    monkeypatch.setitem(datasets.SPECS, "toy2", spec)
    ds = datasets.load_dataset("toy2", str(tmp_path), n_base=30, n_queries=3, smoke_base_file=str(tmp_path / "b.bin"))
    assert ds.gt_source == "bruteforce-smoke" and ds.gt_ids.shape == (3, 30) and ds.n_base == 30


def test_an_hdf5_smoke_prefix_gets_answers_computed_on_the_prefix(tmp_path, monkeypatch):
    """The published neighbours of an HDF5 set name rows of the whole base: on a prefix they are recomputed (bruteforce-smoke); a full run keeps them."""
    import sys
    import types

    rng = np.random.default_rng(1)
    train = rng.normal(size=(40, 4)).astype(np.float32)
    test = rng.normal(size=(3, 4)).astype(np.float32)
    published = np.full((3, 5), 39, dtype=np.uint32)  # all in the part of the base that a prefix of 10 does not hold

    class File(dict):
        def __init__(self, *a, **k):
            super().__init__(train=train, test=test, neighbors=published, distances=np.zeros((3, 5), dtype=np.float32))

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    monkeypatch.setitem(sys.modules, "h5py", types.SimpleNamespace(File=File))
    monkeypatch.setitem(
        datasets.SPECS,
        "tiny_h5",
        dataclasses.replace(datasets.SPECS["sift1m"], id="tiny_h5", dim=4, n_base=40, n_queries=3),
    )
    os.makedirs(tmp_path / "sift1m")
    (tmp_path / "sift1m" / "sift-128-euclidean.hdf5").write_bytes(b"x")
    smoke = datasets.load_dataset("tiny_h5", str(tmp_path), n_base=10, n_queries=3)
    assert smoke.gt_source == "bruteforce-smoke" and int(smoke.gt_ids.max()) < 10
    full = datasets.load_dataset("tiny_h5", str(tmp_path))
    assert full.gt_source == "published" and (full.gt_ids == published).all()
