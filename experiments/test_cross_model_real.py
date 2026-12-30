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
import table_driver as driver  # noqa: E402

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


@pytest.fixture(autouse=True)
def _shared_lanes():
    """`cross_model_cli.main` sets the lanes of the shared harness for its process: give the previous ones back after each test, since a worker runs other test files next."""
    old = (core.HARNESS, list(core.LANES), list(core.OLTP_LANES), driver.CLI)
    yield
    core.HARNESS = old[0]
    core.use_lanes(old[1], old[2])
    driver.CLI = old[3]


@pytest.fixture(scope="module")
def sources(tmp_path_factory):
    d = tmp_path_factory.mktemp("src")
    shutil.copy(os.path.join(FIX, "metadata_64.jsonl"), d / "caselaw_base_metadata.jsonl")
    shutil.copy(os.path.join(FIX, "base_64.bin"), d / "caselaw_base_prefix1M.bin")
    shutil.copy(os.path.join(FIX, "queries_8.bin"), d / "caselaw_query_embeddings.bin")
    _write_edges(d / "edges_1000000.u32", _edges())
    base = real.open_vectors(str(d / "caselaw_base_prefix1M.bin"), N, DIM)
    qs = real.open_vectors(str(d / "caselaw_query_embeddings.bin"), 8, DIM)
    top = real.topk_batch(base, np.asarray(qs), 100)  # 100 per query as published; the slice has only 64 cases
    with open(d / "caselaw_gt_1M.bin", "wb") as fh:  # the published layout: uint32 (nq, k), the ids, then the scores
        fh.write(struct.pack("<II", 8, len(top[0])))
        fh.write(np.array(top, dtype="<u4").tobytes())
        fh.write(np.zeros((8, len(top[0])), dtype="<f4").tobytes())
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
        "CM12",
    }
    assert a["published_gt"]["CM12"]["mean_overlap_at_100"] == 1.0 and all(len(g["exact"]) == 64 for g in ga["CM12"])
    assert len({tuple(x["q"][:3]) for x in a["CM01"]}) == len(a["CM01"])  # drawn without repeat
    grader = cc.Grader(root, a, ga)
    exact = ga["CM01"][0]["exact"]
    assert grader.seeds_ok("CM01", 0, exact) == (True, 1.0, "")
    # one of ten wrong neighbours is a recall of 0.9 and no fault of the answer: the floor is judged on the mean over the bindings
    assert grader.seeds_ok("CM01", 0, exact[:9] + [63 if 63 not in exact else 62]) == (True, 0.9, "")


def test_disjoint_tuning_reserves_the_cm08_pool(root, tmp_path, monkeypatch):
    import random

    with pytest.raises(SystemExit, match="unused queries"):
        data.draw_params(root, "slice", disjoint_tuning=True)
    # One binding per operation needs 6 scoring, 40 reserved, and 6 tuning IDs.
    monkeypatch.setitem(data.PROFILES, "slice", {"ops": 1})
    case = tmp_path / "case"
    shutil.copytree(root, case, copy_function=shutil.copy)
    q = np.random.default_rng(42).normal(size=(52, DIM)).astype("<f4")
    with (case / "load/queries.bin").open("wb") as fh:
        fh.write(struct.pack("<II", 52, DIM))
        q.tofile(fh)
    with (case / "load/gt_1M.bin").open("wb") as fh:
        fh.write(struct.pack("<II", 52, N))
        top = real.topk_batch(real.RealCorpus(case).mm, q, N)
        np.array(top, dtype="<u4").tofile(fh)
        np.zeros((52, N), dtype="<f4").tofile(fh)
    params, golden = data.draw_params(case, "slice", disjoint_tuning=True)
    ops = data.VECTOR_OPS
    scored = {params[op][0]["query_index"] for op in ops}
    left = sorted(set(range(52)) - scored)
    random.Random(f"{data.SEED}/CM08").shuffle(left)
    tuned = [params["tuning"][op][0]["query_index"] for op in ops]
    available = sorted(left[40:])
    assert tuned == random.Random(f"{data.SEED}/calibration").sample(available, len(ops))
    assert len(set(tuned)) == len(ops)
    corpus = real.RealCorpus(case)
    for op, idx in zip(ops, tuned, strict=True):
        b = params["tuning"][op][0]
        assert b["q"] == q[idx].tolist()
        assert golden["tuning"][op][0]["exact"] == corpus.topk(b["q"], data.op_k(op), b.get("year"))


def test_tuning_keeps_first_unused_id_for_each_distinct_vector():
    params = {op: [{"q": [i, 0.0]}] for i, op in enumerate((*data.VECTOR_OPS, "CM11"))}
    params["CM08"] = [{"vector": [7, 0.0]}]
    q = np.array([[0, -0.0], [8, 0.0], [8, -0.0], [7, 0.0], [9, 0.0]], dtype=np.float32)
    assert list(real.distinct_query_ids(q, range(len(q)), params)) == [1, 4]
    assert list(real.distinct_query_ids(q, [2, 4], params)) == [2, 4]


def test_the_float32_scan_keeps_a_margin_above_a_top_100(tmp_path):
    """Row 100 and row 101 of the float32 scan change places in float64: the 101st must survive the scan to be the 100th of the answer."""
    q = np.array([[1 + 0.99 * 2.0**-24, 1 - 0.99 * 2.0**-25]])  # both components are 1.0 in float32
    rows = np.zeros((200, 2), dtype=np.float32)
    rows[:99] = [2, 0]
    rows[120] = [0, 1]  # float32 1.0, float64 under 1 - 0.4 * 2**-24
    rows[150] = [1 - 2.0**-24, 0]  # float32 under 1.0, float64 above 1 - 0.1 * 2**-24
    assert (rows.astype(np.float32) @ q.astype(np.float32).T)[[120, 150], 0].tolist() == [1.0, 1 - 2.0**-24]
    top = real.topk_batch(rows, q, 100)[0]
    assert len(top) == 100 and top[-1] == 150 and 120 not in top
    assert real.topk_batch(rows, q, 10)[0] == list(range(10))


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


# ---------------------------------------------------------------- the loaders read the real set as streams (humemai/mmdbbench#335)


def _source(root_):
    p = data.files_of(root_)
    rec = list(data.read_gz(p["records"]))
    edges = list(data.read_gz(p["edges"]))
    vec = np.asarray(real.open_vectors(p["vectors"], N, DIM))
    return rec, edges, vec


def _check_loaded(e, root_, vector_of):
    """Rows, edges and vectors of the loaded engine equal the files: every record, both edge directions of every id, and every vector."""
    rec, edges, vec = _source(root_)
    got = e.state_of(list(range(N)))
    out, inn = {}, {}
    for s_, d_ in edges:
        out.setdefault(s_, []).append(d_)
        inn.setdefault(d_, []).append(s_)
    for r in rec:
        i = r[0]
        st = got[str(i)]
        assert st["rec"] == r[1:], i
        assert st["out"] == sorted(out.get(i, [])) and st["in"] == sorted(inn.get(i, [])), i
        assert st["vec"], i
    assert e.counts() == {"records": len(rec), "edges": len(edges), "vectors": N}
    for i in (0, 7, 10, 11, 20, 21, 63):  # first and last rows and the rows either side of the batch borders below
        assert np.array_equal(vector_of(i), vec[i]), i


@pytest.mark.parametrize("chunk", [10, 64, 100])
def test_the_sqlite_part_loads_the_slice_batch_by_batch(root, tmp_path, monkeypatch, chunk):
    pytest.importorskip("sqlean")
    import bounded_class as bc

    monkeypatch.setattr(data, "LOAD_CHUNK", chunk)  # 10 does not divide 64: the last batch is short
    for cls in (ce.CmSQLite,):
        e = cls(cpus="0", mem_gb=1, durability=bc.BOUNDED)
        info = e.load(root, str(tmp_path / "store"))
        assert info["rows"]["records"] == N and info["rows"]["vectors"] == N
        e.open(str(tmp_path / "store"), str(tmp_path / "run"), False)
        try:
            _check_loaded(
                e,
                root,
                lambda i: np.frombuffer(e.fetch("SELECT v FROM vectors WHERE id = ?", [i])[0][0], dtype=np.float32),
            )
        finally:
            e.close()


@pytest.mark.parametrize("chunk", [10, 64])
def test_humemdb_loads_the_slice_batch_by_batch(root, tmp_path, monkeypatch, chunk):
    pytest.importorskip("humemdb")
    import bounded_class as bc

    monkeypatch.setattr(data, "LOAD_CHUNK", chunk)
    e = ce.ENGINES["humemdb"](cpus="0", mem_gb=1, durability=bc.BOUNDED)
    e.load(root, str(tmp_path / "store"))
    e.open(str(tmp_path / "store"), str(tmp_path / "run"), False)
    try:
        _check_loaded(
            e,
            root,
            lambda i: np.frombuffer(e.fetch("SELECT v FROM vectors WHERE id = ?", [i])[0][0], dtype=np.float32),
        )
    finally:
        e.close()


@pytest.mark.parametrize("chunk", [10, 64])
def test_embedded_arcadedb_loads_the_slice_batch_by_batch(root, tmp_path, monkeypatch, chunk):
    emb = ce.ENGINES["arcadedb_embedded"]
    import bounded_class as bc

    monkeypatch.setattr(data, "LOAD_CHUNK", chunk)
    e = emb(cpus="0", mem_gb=1, durability=bc.BOUNDED)
    try:
        e._lib()  # the arcadedb-jvm wheel and Java 21: not in the plain test environment (the kit installs them)
    except BaseException as exc:  # noqa: BLE001
        pytest.skip(f"embedded ArcadeDB is not available here: {str(exc)[:100]}")
    e.load(root, str(tmp_path / "store"))
    e.open(str(tmp_path / "store"), str(tmp_path / "run"), False)
    try:
        _check_loaded(
            e,
            root,
            lambda i: np.asarray(
                e.run("sql", "SELECT embedding FROM Paper WHERE id = :i", {"i": i})[0]["embedding"], dtype=np.float32
            ),
        )
    finally:
        e.close()


def test_the_batches_pair_every_record_with_its_vector_and_cover_every_row(root, monkeypatch):
    monkeypatch.setattr(data, "LOAD_CHUNK", 10)
    rec, edges, vec = _source(root)
    got = list(data.iter_joined(root))
    assert [len(r) for r, _ in got] == [10] * 6 + [4]
    assert [r for batch, _ in got for r in batch] == rec
    assert np.array_equal(np.concatenate([a for _, a in got]), vec)
    assert [e_ for b in data.iter_edge_batches(root) for e_ in b] == edges
    c = data.source_counts(root)
    assert c == {"records": N, "edges": len(edges), "vectors": N, "dim": DIM}


def test_a_stand_in_goes_through_the_same_batches(tmp_path, monkeypatch):
    r = str(tmp_path / "s")
    data.generate(r, "micro")
    monkeypatch.setattr(data, "LOAD_CHUNK", 25)
    joined = list(data.iter_joined(r))
    assert [len(x) for x, _ in joined] == [25, 25, 10]
    assert [row[0] for batch, _ in joined for row in batch] == list(range(60))
    assert data.source_counts(r)["dim"] == 8


def test_the_loader_memory_is_bounded_by_the_batch_not_the_set(tmp_path):
    """50,000 rows of 64 values (12.8 MB of vectors) read through the loader's batches: the growth of the peak stays far under the size of the set."""
    import tracemalloc

    n, dim = 50_000, 64
    root_ = str(tmp_path / "big")
    os.makedirs(os.path.join(root_, "load"))
    data.write_gz(
        os.path.join(root_, "load", "records.jsonl.gz"), ([i, f"case {i}", 2000, "scotus", 0, 0, 0] for i in range(n))
    )
    data.write_gz(os.path.join(root_, "load", "edges.jsonl.gz"), ([i, i - 1] for i in range(1, n)))
    rng = np.random.default_rng(1)
    with open(os.path.join(root_, "load", "vectors.bin"), "wb") as fh:
        fh.write(struct.pack("<II", n, dim))
        for lo in range(0, n, 10_000):
            fh.write(rng.standard_normal((10_000, dim)).astype("<f4").tobytes())
    with open(os.path.join(root_, "inputs.json"), "w") as fh:
        json.dump({"generator": {"kind": real.SLICE_KIND, "n": n, "dim": dim}}, fh)
    whole = n * dim * 4 + n * 100  # the vectors plus a rough size of the records as lists
    tracemalloc.start()
    base = tracemalloc.get_traced_memory()[0]
    seen = [0, 0, 0]
    for recs, arr in data.iter_joined(root_, 1000):
        seen[0] += len(recs)
        seen[2] += int(arr.shape[0])
    for b in data.iter_edge_batches(root_, 1000):
        seen[1] += len(b)
    peak = tracemalloc.get_traced_memory()[1] - base
    tracemalloc.stop()
    assert seen == [n, n - 1, n]
    assert peak < whole / 10, (peak, whole)


def test_the_arcadedb_plan_feeds_both_graph_loaders_from_streams(root, monkeypatch):
    """The graph lanes' loader reads a plan by `len()`, in batches (embedded) and line by line (served, `vertex_lines` and `edge_lines`): the plan streams all of them the same."""
    import graph_engine_arcadedb as ga

    monkeypatch.setattr(data, "LOAD_CHUNK", 10)
    rec, edges, vec = _source(root)
    e = object.__new__(ce.CmArcadeEmbedded)
    plan = e.plan(root)
    (_, _, rows), (_, ends, props) = plan["vertices"][0], plan["edges"][0]
    assert (len(rows), len(ends), props, e.loaded["vectors"]) == (N, len(edges), None, N)
    ids, got_edges = [], []
    for chunk in e.batches(rows, 7):  # a batch size that divides neither 10 nor 64
        ids += [r["id"] for r in chunk]
        for r in chunk:
            assert np.array_equal(np.asarray(r["embedding"], dtype=np.float32), vec[r["id"]])
    for chunk in e.batches(ends, 7):
        got_edges += [(a, b) for a, b in chunk]
    assert ids == [r[0] for r in rec] and got_edges == [(f"p{a}", f"p{b}") for a, b in edges]
    lines = list(ga.vertex_lines(plan)) + list(ga.edge_lines(plan))
    assert len(lines) == N + len(edges) and lines[0]["@id"] == "p0" and lines[N]["@type"] == "edge"
