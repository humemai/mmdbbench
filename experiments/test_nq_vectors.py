"""Offline tests of the NQ vector converter (humemai/mmdbbench#887): a tiny synthetic Faiss-like tarball, no model, no network, no faiss."""

import hashlib
import json
import os
import struct
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "text_search_lane"))
import nq_vectors as nv  # noqa: E402

REF = {"page": "synthetic", "ndcg_cut_10": 1.0, "recall_100": 1.0}


def setup(tmp_path, **kw):
    root = str(tmp_path / "beir")
    ids, v, enc = nv.synthetic(root, **kw)
    tb = str(tmp_path / "fake.tar.gz")
    nv.write_fake_tarball(tb, ids, v)
    src = dict(nv.SOURCE, md5=nv.md5_file(tb), size=os.path.getsize(tb), url="synthetic")
    return root, ids, v, enc, tb, src


def run(tmp_path, root, enc, tb, src, ref=REF, name="out"):
    return nv.convert(
        root, str(tmp_path / name), str(tmp_path / "w"), 1, encoder=enc, source=src, tarball=tb, reference=ref
    )


def test_convert_writes_rows_in_corpus_order_with_provenance(tmp_path):
    root, ids, v, enc, tb, src = setup(tmp_path)
    prov = run(tmp_path, root, enc, tb, src)
    out = tmp_path / "out"
    c = np.fromfile(out / "vectors" / "corpus.f32", dtype="<f4").reshape(-1, nv.DIM)
    q = np.fromfile(out / "vectors" / "queries.f32", dtype="<f4").reshape(-1, nv.DIM)
    assert np.array_equal(c, v)  # the tarball is shuffled; the output follows corpus.jsonl
    assert q.shape == (20, nv.DIM)
    p = json.load(open(out / "provenance.json"))
    assert p["outputs"]["corpus"]["sha256"] == hashlib.sha256((out / "vectors" / "corpus.f32").read_bytes()).hexdigest()
    assert p["outputs"]["queries"]["rows"] == 20 and p["source"]["md5"] == src["md5"]
    assert p["queries_encoder"]["revision"] == nv.MODEL["revision"] and p["sanity"]["failed"] == []
    assert prov["sanity"]["measured"]["ndcg_cut_10"] == pytest.approx(1.0)


def test_checksum_mismatch_fails(tmp_path):
    root, ids, v, enc, tb, src = setup(tmp_path)
    with pytest.raises(nv.Fail, match="md5"):
        run(tmp_path, root, enc, tb, dict(src, md5="0" * 32))


def test_missing_and_extra_ids_fail(tmp_path):
    root, ids, v, enc, tb, src = setup(tmp_path)
    with open(os.path.join(root, "corpus.jsonl"), "a") as fh:
        fh.write(json.dumps({"_id": "extra-in-corpus", "title": "", "text": "x"}) + "\n")
    with pytest.raises(nv.Fail, match="1 of the corpus are not in the index"):
        run(tmp_path, root, enc, tb, src)
    root2 = str(tmp_path / "b2")
    ids2, v2, enc2 = nv.synthetic(root2)
    lines = open(os.path.join(root2, "corpus.jsonl")).read().splitlines()[:-1]
    open(os.path.join(root2, "corpus.jsonl"), "w").write("\n".join(lines) + "\n")
    with pytest.raises(nv.Fail, match="1 of the index are not in the corpus"):
        nv.convert(
            root2, str(tmp_path / "o2"), str(tmp_path / "w2"), 1, encoder=enc2, source=src, tarball=tb, reference=REF
        )


@pytest.mark.parametrize(
    "mutate,msg",
    [
        (lambda b: b"IxFx" + b[4:], "type tag"),
        (lambda b: b[:4] + struct.pack("<i", 384) + b[8:], "dimension"),
        (lambda b: b[:33] + struct.pack("<i", 1) + b[37:], "metric"),
        (lambda b: b[:-4], "bytes"),
    ],
)
def test_bad_index_layout_fails(tmp_path, mutate, msg):
    p = tmp_path / "index"
    _ids, v, _e = nv.synthetic(str(tmp_path / "b"))
    body = nv.HEADER.pack(b"IxFI", nv.DIM, len(v), 1, 1, 1, 0, v.size) + v.astype("<f4").tobytes()
    p.write_bytes(mutate(body))
    with pytest.raises(nv.Fail, match=msg):
        nv.open_flat_index(str(p))


def test_docid_count_and_repeats_fail(tmp_path):
    p = tmp_path / "docid"
    p.write_text("a\nb\n")
    with pytest.raises(nv.Fail, match="2 ids for 3"):
        nv.read_docids(str(p), 3)
    p.write_text("a\na\n")
    with pytest.raises(nv.Fail, match="repeated"):
        nv.read_docids(str(p), 2)


def test_norm_check_on_passages_and_queries(tmp_path):
    root, ids, v, enc, tb, src = setup(tmp_path)
    with pytest.raises(nv.Fail, match="query norms"):
        run(tmp_path, root, lambda t: enc(t) * 2.0, tb, src)
    bad = v * 1.5
    tb2 = str(tmp_path / "bad.tar.gz")
    nv.write_fake_tarball(tb2, ids, bad)
    with pytest.raises(nv.Fail, match="passage norms"):
        run(tmp_path, root, enc, tb2, dict(src, md5=nv.md5_file(tb2), size=os.path.getsize(tb2)), name="o3")


def test_sanity_fails_outside_tolerance_and_writes_provenance(tmp_path):
    root, ids, v, enc, tb, src = setup(tmp_path)
    with pytest.raises(nv.Fail, match="sanity check failed"):
        run(tmp_path, root, enc, tb, src, ref={"page": "x", "ndcg_cut_10": 0.5, "recall_100": 1.0})
    assert json.load(open(tmp_path / "out" / "provenance.json"))["sanity"]["failed"] == ["ndcg_cut_10"]


def test_remove_query_drops_a_hit_with_the_query_id(tmp_path):
    root, ids, v, enc, tb, src = setup(tmp_path, n_queries=2)
    ids2 = ["q0"] + ids[1:]
    cj = [json.dumps({"_id": i, "title": "", "text": "x"}) for i in ids2]
    open(os.path.join(root, "corpus.jsonl"), "w").write("\n".join(cj) + "\n")
    nv.write_fake_tarball(tb, ids2, v)
    src = dict(src, md5=nv.md5_file(tb), size=os.path.getsize(tb))
    open(os.path.join(root, "qrels", "test.tsv"), "w").write("query-id\tcorpus-id\tscore\nq0\tq0\t1\nq1\td1\t1\n")
    with pytest.raises(nv.Fail, match="sanity check failed"):
        run(tmp_path, root, enc, tb, src)  # q0's only judged passage has its own id: dropped, so nDCG is below 1


def test_smoke_cli(tmp_path, capsys):
    assert nv.main(["smoke", "--work", str(tmp_path)]) == 0
    assert "PASS" in capsys.readouterr().out


def test_existing_output_and_nonfinite_queries_fail(tmp_path):
    root, ids, v, enc, tb, src = setup(tmp_path)
    run(tmp_path, root, enc, tb, src)
    with pytest.raises(nv.Fail, match="one folder holds one conversion"):
        run(tmp_path, root, enc, tb, src)

    def nan_enc(t):
        a = enc(t).copy()
        a[3, 0] = np.nan
        return a

    with pytest.raises(nv.Fail, match="not finite"):
        run(tmp_path, root, nan_enc, tb, src, name="o2")


def test_download_removes_a_wrong_file(tmp_path, monkeypatch):
    data = b"abc" * 10

    class R:
        status = 200

        def __init__(self):
            self.b = data

        def read(self, n):
            r, self.b = self.b[:n], self.b[n:]
            return r

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    monkeypatch.setattr(nv.urllib.request, "urlopen", lambda req, timeout=0: R())
    dest = str(tmp_path / "f.tar.gz")
    with pytest.raises(nv.Fail, match="md5"):
        nv.download("http://x/f", dest, len(data), "0" * 32)
    assert not os.path.exists(dest) and not os.path.exists(dest + ".part")
    assert nv.download("http://x/f", dest, len(data), hashlib.md5(data).hexdigest()) == dest
