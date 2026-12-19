"""The real data of the cross-model lane (cross_model_real.py, humemai/mmdbbench#335): the builder, the oracle and the join report, on a tiny real slice (the first 64 cases of
the Caselaw files, their 64 vectors and 8 published queries, committed in cross_model_lane/fixtures/caselaw_slice). No network: CI never reads the big files.

The edge file and the published answers of the slice are written here (the slice has no real citation inside it: 64 cases of 7.4 million). They are test inputs of the builder and say
so (`generator.kind` is `caselaw-slice`); no number of a result comes from them.
"""

import json
import os
import shutil
import struct
import sys

import numpy as np
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
CM = os.path.join(HERE, "cross_model_lane")
TL = os.path.join(HERE, "table_lanes")
for p_ in (CM, TL, HERE):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import cross_model_cells as cc  # noqa: E402
import cross_model_cli  # noqa: E402
import cross_model_data as data  # noqa: E402
import cross_model_engines as ce  # noqa: E402
import cross_model_real as real  # noqa: E402
import table_core as core  # noqa: E402

FIX = os.path.join(CM, "fixtures", "caselaw_slice")
N, DIM = 64, 1536


def _edges(n=N, seed=5):
    """Test-only citation pairs among the first n rows: a citing row cites older rows, sorted, no repeat (the shape of the real file)."""
    rng = np.random.default_rng(seed)
    pairs = set()
    for i in range(2, n):
        for j in rng.choice(i, size=int(rng.integers(0, 4)), replace=False):
            pairs.add((i, int(j)))
    return sorted(pairs)


def _write_edges(path, pairs):
    arr = np.array(pairs, dtype="<u4").reshape(-1, 2)
    arr.tofile(path)


@pytest.fixture(scope="module")
def sources(tmp_path_factory):
    d = tmp_path_factory.mktemp("src")
    shutil.copy(os.path.join(FIX, "metadata_64.jsonl"), d / "caselaw_base_metadata.jsonl")
    shutil.copy(os.path.join(FIX, "base_64.bin"), d / "caselaw_base_prefix1M.bin")
    shutil.copy(os.path.join(FIX, "queries_8.bin"), d / "caselaw_query_embeddings.bin")
    _write_edges(d / "edges_1000000.u32", _edges())
    base = real.open_vectors(str(d / "caselaw_base_prefix1M.bin"), N, DIM)
    qs = real.open_vectors(str(d / "caselaw_query_embeddings.bin"), 8, DIM)
    top = real.topk_batch(base, np.asarray(qs), 20)
    with open(d / "caselaw_gt_1M.bin", "wb") as fh:  # the published layout: uint32 (nq, k), the ids, then the scores
        fh.write(struct.pack("<II", 8, 20))
        fh.write(np.array(top, dtype="<u4").tobytes())
        fh.write(np.zeros((8, 20), dtype="<f4").tobytes())
    return str(d)


@pytest.fixture(scope="module")
def root(tmp_path_factory, sources):
    r = str(tmp_path_factory.mktemp("real"))
    real.build(r, sources, n=N, dim=DIM, pinned=False)
    return r


def test_the_slice_files_are_the_real_first_rows():
    with open(os.path.join(FIX, "metadata_64.jsonl")) as fh:
        rows = [json.loads(x) for x in fh]
    assert [r["doc_id"] for r in rows] == list(range(N))
    assert (rows[0]["case_id"], rows[0]["date_filed"]) == (
        2636981,
        730951,
    )  # COLD Cases: case 2636981 was filed on 2002-04-11, ordinal 730951
    assert struct.unpack("<II", open(os.path.join(FIX, "base_64.bin"), "rb").read(8)) == (
        7414023,
        DIM,
    )  # the header as served
    v = real.open_vectors(os.path.join(FIX, "base_64.bin"), N, DIM)
    assert abs(float(np.linalg.norm(v[0])) - 1.0) < 1e-5


def test_the_builder_writes_the_layout_and_the_manifest_checks(root, sources):
    man = json.load(open(os.path.join(root, "inputs.json")))
    assert "stages" not in man
    assert man["generator"]["kind"] == "caselaw-slice" and man["tables"]["records"]["rows"] == N
    assert man["tables"]["vectors"]["rows"] == N and man["tables"]["edges"]["rows"] == len(_edges())
    assert core.verify_inputs(root, man) == []
    rec = {r[0]: r for r in data.read_gz(data.files_of(root)["records"])}
    assert rec[0][1:4] == ["case 2636981", 2002, "Court of Criminal Appeals of Oklahoma"]
    assert rec[0][5:] == [0, 0]
    indeg = {}
    for _, d in _edges():
        indeg[d] = indeg.get(d, 0) + 1
    assert all(rec[i][4] == indeg.get(i, 0) for i in range(N))
    assert man["join"]["edges"] == len(_edges())


def test_the_build_is_deterministic_and_resumes(tmp_path, sources, root):
    a = str(tmp_path / "again")
    real.build(a, sources, n=N, dim=DIM, pinned=False)
    for f in ("inputs.json", "load/records.jsonl.gz", "load/edges.jsonl.gz"):
        assert open(os.path.join(a, f), "rb").read() == open(os.path.join(root, f), "rb").read(), f
    man = real.build(a, sources, n=N, dim=DIM, pinned=False)  # second call: every stage is kept
    assert man["stages"] and all("resumed" in s for s in man["stages"])
    os.remove(os.path.join(a, "load", "edges.jsonl.gz"))  # an output that is gone is built again, the others stay
    man = real.build(a, sources, n=N, dim=DIM, pinned=False)
    assert [s.split(":")[1].strip() for s in man["stages"]].count("written") == 1 and any(
        s.startswith("edges: written") for s in man["stages"]
    )
    # a half-written output is never taken for a finished one
    with open(os.path.join(a, "load", "records.jsonl.gz.part"), "wb") as fh:
        fh.write(b"x")
    real.build(a, sources, n=N, dim=DIM, pinned=False)
    assert not os.path.exists(os.path.join(a, "load", "records.jsonl.gz.part"))


def test_a_source_that_differs_from_its_pin_stops_the_registered_build(tmp_path, sources):
    with pytest.raises(SystemExit) as e:
        real.build(str(tmp_path / "x"), sources, n=N, dim=DIM, pinned=True)
    assert "differs from its pin" in str(e.value) and not os.path.exists(tmp_path / "x" / "inputs.json")


def test_every_source_is_pinned_in_the_manifest_and_named_with_its_url_or_command():
    pin, entries = real.pins()
    assert set(pin) == set(real.SOURCES)
    for k, f in pin.items():
        assert f["sha256"] and f["bytes"], k
        assert f.get("url") or f.get("command"), k
    assert pin["edges"]["rows"] == 406285 and pin["vectors"]["bytes"] == 8 + 1_000_000 * 1536 * 4
    assert entries["cold-cases"]["revision"] and entries["courtlistener"]["licence"]


def test_the_oracle_equals_the_pure_python_oracle_on_the_same_vectors(root, tmp_path):
    rc = real.RealCorpus(root)
    # the same corpus in the stand-in layout, read by the pure-Python Corpus (the oracle of the lane's tests)
    twin = str(tmp_path / "twin")
    p = data.files_of(twin)
    data.write_gz(p["records"], [[i, *rc.rec[i]] for i in sorted(rc.rec)])
    data.write_gz(p["edges"], [[s, d] for s in sorted(rc.out) for d in rc.out[s]])
    data.write_gz(p["vectors"], [[i, [float(x) for x in rc.mm[i]]] for i in range(N)])
    c = data.Corpus(twin)
    qs = real.open_vectors(os.path.join(root, "load", "queries.bin"), 8, DIM)
    for qi in range(8):
        q = [float(x) for x in qs[qi]]
        assert rc.topk(q, 10) == c.topk(q, 10), qi
        assert rc.topk(q, 10, year=(1990, 2005)) == c.topk(q, 10, year=(1990, 2005)), qi
    assert rc.totals() == c.totals() and rc.cm03([10, 20, 30]) == c.cm03([10, 20, 30])


def test_the_scan_gives_the_same_answer_for_any_chunk_size(root):
    rc = real.RealCorpus(root)
    qs = np.asarray(real.open_vectors(os.path.join(root, "load", "queries.bin"), 8, DIM))
    one = real.topk_batch(rc.mm, qs, 10, chunk=1000)
    assert one == real.topk_batch(rc.mm, qs, 10, chunk=7) == real.topk_batch(rc.mm, qs, 10, chunk=13)
    assert all(len(set(r)) == 10 for r in one)


def test_the_real_corpus_applies_the_write_operations_on_a_copy(root):
    c = real.RealCorpus(root)
    base = c.totals()
    w = c.copy()
    w.apply_cm08({"id": 500, "record": ["case new", 2030, "x", 0, 0, 1], "vector": [0.5] * DIM, "refs": [3, 4]})
    w.apply_cm09({"id": 7})
    w.apply_cm06({"id": 9})
    t = w.totals()
    assert (t["records"], t["vectors"], t["views_sum"], t["valid_sum"]) == (
        base["records"],
        base["vectors"],
        base["views_sum"] + 1,
        base["valid_sum"] + 2,
    )
    assert 7 not in w.vec and 500 in w.vec and 7 in c.vec and 500 not in c.vec
    assert w.state_of([7, 500])["500"]["out"] == [3, 4] and w.state_of([7])["7"]["rec"] is None


def test_prepare_draws_published_queries_and_exact_answers_deterministically(root):
    a, ga = data.draw_params(root, "slice")
    b, gb = data.draw_params(root, "slice")
    assert a == b and ga == gb and a["answers_sha256"] == b["answers_sha256"]
    for op in ("CM01", "CM02", "CM03", "CM04", "CM07"):
        assert len(ga[op]) == len(a[op]) and all(len(g["exact"]) == 10 for g in ga[op])
    assert all(b["year"][0] <= b["year"][1] for b in a["CM02"])
    rc = real.RealCorpus(root)
    for g, b in zip(ga["CM02"], a["CM02"]):
        assert all(b["year"][0] <= rc.rec[i][1] <= b["year"][1] for i in g["exact"])
    assert a["published_gt"]["CM01"]["mean_overlap_at_10"] == 1.0 and set(a["hop_nonempty_share"]) == {
        "CM03",
        "CM04",
        "CM07",
    }
    assert len({tuple(x["q"][:3]) for x in a["CM01"]}) == len(a["CM01"])  # drawn without repeat
    grader = cc.Grader(root, a, ga)
    exact = ga["CM01"][0]["exact"]
    assert (
        grader.seeds_ok("CM01", 0, exact)[0]
        and not grader.seeds_ok("CM01", 0, exact[:9] + [63 if 63 not in exact else 62])[0]
    )


def test_a_published_answer_file_that_disagrees_stops_prepare(root, tmp_path):
    bad = str(tmp_path / "bad")
    shutil.copytree(root, bad, copy_function=shutil.copy)
    gtp = os.path.join(bad, "load", "gt_1M.bin")
    nq, k = real.read_header(gtp)
    with open(gtp, "r+b") as fh:
        fh.seek(8)
        fh.write(np.full(nq * k, 5, dtype="<u4").tobytes())
    with pytest.raises(SystemExit) as e:
        data.draw_params(bad, "slice")
    assert "published top-100" in str(e.value)


def test_the_join_report_measures_shares_and_degrees():
    a = np.array([1, 2, 2, 3, 3, 3], dtype=np.int64)
    b = np.array([0, 0, 1, 0, 1, 2], dtype=np.int64)
    r = real.join_report(a, b, 6)
    assert (
        r["edges"] == 6 and r["share_nodes_with_an_edge"] == round(4 / 6, 6) and r["share_nodes_with_out_edge"] == 0.5
    )
    assert r["out_degree"]["max"] == 3 and r["in_degree"]["max"] == 3
    assert r["out_degree"]["histogram"]["0"] == 3 and r["in_degree"]["histogram"]["3-4"] == 1
    assert real.check_report(r, 6) == [] and real.check_report(r, 7)


def test_an_edge_file_that_is_not_the_pinned_shape_is_refused(tmp_path):
    f = str(tmp_path / "e.u32")
    for pairs, word in (
        ([(1, 0), (0, 1)], "ascending"),
        ([(1, 1)], "self loop"),
        ([(70, 1)], "not below"),
        ([(1, 0), (1, 0)], "ascending"),
    ):
        _write_edges(f, pairs)
        with pytest.raises(ValueError) as e:
            real.read_edges(f, 64)
        assert word in str(e.value), pairs
    open(f, "wb").write(b"123")
    with pytest.raises(ValueError):
        real.read_edges(f, 64)


def test_the_join_report_command_prints_and_keeps_its_output(tmp_path, capsys):
    f, out = str(tmp_path / "e.u32"), str(tmp_path / "rep.json")
    _write_edges(f, _edges())
    assert (
        cross_model_cli.main(
            ["join-report", "--edges", f, "--rows", str(N), "--expect-edges", str(len(_edges())), "--out", out]
        )
        == 0
    )
    assert json.load(open(out))["edges"] == len(_edges()) and "share_nodes_with_out_edge" in capsys.readouterr().out
    assert cross_model_cli.main(["join-report", "--edges", f, "--rows", str(N), "--expect-edges", "1"]) == 1


def test_the_generate_command_builds_the_slice_only_through_the_library_and_refuses_small_without_sources(
    tmp_path, capsys
):
    with pytest.raises(SystemExit) as e:
        cross_model_cli.main(["generate", "--data-root", str(tmp_path / "r"), "--profile", "small"])
    assert "--sources" in str(e.value)


def test_a_loader_that_reads_every_table_into_lists_refuses_the_real_root(root):
    with pytest.raises(SystemExit) as e:
        ce.CmBase.load_rows(None, root)
    assert "iter_vector_chunks" in str(e.value)
    got = list(data.iter_vector_chunks(root, size=10))
    assert (
        [g[0] for g in got] == [0, 10, 20, 30, 40, 50, 60]
        and sum(len(g[1]) for g in got) == N
        and got[0][1].dtype == np.float32
    )
    mm = real.open_vectors(data.files_of(root)["vectors"], N, DIM)
    assert np.array_equal(np.concatenate([g[1] for g in got]), np.asarray(mm))


def test_the_standin_loader_chunks_equal_the_rows(tmp_path):
    r = str(tmp_path / "s")
    data.generate(r, "micro")
    got = list(data.iter_vector_chunks(r, size=25))
    assert [g[0] for g in got] == [0, 25, 50] and sum(len(g[1]) for g in got) == 60


def test_a_tie_at_the_cutoff_keeps_the_lowest_ids(tmp_path):
    path = str(tmp_path / "v.bin")
    rows = np.zeros((40, 4), dtype="<f4")
    rows[:, 0] = 1.0  # every row ties for every query
    with open(path, "wb") as fh:
        fh.write(struct.pack("<II", 40, 4))
        fh.write(rows.tobytes())
    mm = real.open_vectors(path, 40, 4)
    for chunk in (40, 9, 3):
        assert real.topk_batch(mm, np.array([[1, 0, 0, 0]], dtype=np.float32), 10, chunk=chunk) == [list(range(10))]


def test_a_stand_in_is_never_written_into_the_real_root(root):
    with pytest.raises(SystemExit) as e:
        data.generate(root, "micro")
    assert "real set" in str(e.value)


def test_a_float32_tie_does_not_hide_the_float64_best(tmp_path):
    path = str(tmp_path / "v.bin")
    rows = np.zeros((25, 2), dtype="<f4")
    rows[:24] = (1.0, 0.0)
    rows[24] = (1.0, 2.0**-25)  # equal to the others in float32 scores of q = (1, 1) only after rounding
    with open(path, "wb") as fh:
        fh.write(struct.pack("<II", 25, 2))
        fh.write(rows.tobytes())
    mm = real.open_vectors(path, 25, 2)
    got = real.topk_batch(mm, np.array([[1.0, 1.0]], dtype=np.float32), 10)
    q = np.array([1.0, 1.0])
    f64 = sorted(((-float(np.asarray(mm[i], dtype=np.float64) @ q), i) for i in range(25)))
    assert got[0] == [i for _, i in f64[:10]]
