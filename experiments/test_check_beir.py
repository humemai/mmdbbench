"""check_beir.py on a small zip built here (humemai/mmdbbench#338): no network, no real data. The real zips are checked weekly by the workflow Verify Datasets."""

import hashlib
import json
import os
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "tools"))
import check_beir  # noqa: E402


def _zip(path, test_queries):
    corpus = "".join(json.dumps({"_id": f"d{i}", "text": "t"}) + "\n" for i in range(5))
    queries = "".join(json.dumps({"_id": f"q{i}", "text": "x"}) + "\n" for i in range(test_queries))
    qrels = "query-id\tcorpus-id\tscore\n" + "".join(f"q{i}\td{i}\t1\n" for i in range(test_queries))
    members = {"nq/corpus.jsonl": corpus, "nq/queries.jsonl": queries, "nq/qrels/test.tsv": qrels}
    with zipfile.ZipFile(path, "w") as z:
        for k, v in members.items():
            z.writestr(k, v)
    return members


def _entry(path, members, md5):
    raw = open(path, "rb").read()
    return {
        "files": [
            {
                "kind": "download",
                "bytes": len(raw),
                "sha256": hashlib.sha256(raw).hexdigest(),
                "md5": md5,
                "members": [
                    {
                        "name": k,
                        "bytes": len(v),
                        "lines": v.count("\n"),
                        "sha256": hashlib.sha256(v.encode()).hexdigest(),
                    }
                    for k, v in members.items()
                ],
            }
        ]
    }


def test_beir_checker_passes_a_zip_that_equals_its_pin_and_fails_a_changed_one(tmp_path, monkeypatch, capsys):
    monkeypatch.setitem(check_beir.TEST_QUERIES, "nq", 3)
    p = str(tmp_path / "nq.zip")
    members = _zip(p, 3)
    md5 = hashlib.md5(open(p, "rb").read()).hexdigest()
    check_beir.FAILURES.clear()
    check_beir.check("nq", _entry(p, members, md5), p)
    assert check_beir.FAILURES == []
    check_beir.check("nq", _entry(p, members, "0" * 32), p)  # a wrong README md5
    assert any("MD5" in f for f in check_beir.FAILURES)
    check_beir.FAILURES.clear()
    monkeypatch.setitem(check_beir.TEST_QUERIES, "nq", 4)  # a different number of test queries than the README says
    check_beir.check("nq", _entry(p, members, md5), p)
    assert any("test qrels name 3 queries" in f for f in check_beir.FAILURES)
    check_beir.FAILURES.clear()
