"""Test of check_bm25_anchors.py without an engine: the metrics (hand-computed cases), the zip reader and the request bodies (humemai/mmdbbench#338)."""

import io
import json
import math
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import check_bm25_anchors as B  # noqa: E402


def test_ndcg_and_recall_match_the_trec_eval_definitions():
    rels = {"a": 1, "b": 2, "c": 0}
    assert B.ndcg_at(["b", "a"], rels) == 1.0
    got = B.ndcg_at(["a", "x"], rels)  # dcg 1 (a at rank 1); the ideal ranking is b then a: 2 + 1 / log2(3)
    assert abs(got - 1.0 / (2.0 + 1.0 / math.log2(3))) < 1e-12
    assert B.ndcg_at(["x"], {"a": 0}) == 0.0
    assert (
        B.recall_at(["a", "x", "b"], rels) == 1.0
        and B.recall_at(["x"], rels) == 0.0
        and B.recall_at(["a", "b"], rels, k=1) == 0.5
    )


def test_evaluate_counts_a_missing_query_as_zero():
    assert B.evaluate({"q1": ["a"]}, {"q1": {"a": 1}, "q2": {"b": 1}}) == (0.5, 0.5)


def test_the_zip_reader_keeps_the_judged_queries_and_can_stop_early():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr(
            "nq/corpus.jsonl",
            "\n".join(json.dumps({"_id": f"d{i}", "title": "T", "text": f"x{i}"}) for i in range(5)) + "\n",
        )
        z.writestr(
            "nq/queries.jsonl",
            json.dumps({"_id": "q1", "text": "one"}) + "\n" + json.dumps({"_id": "q2", "text": "two"}) + "\n",
        )
        z.writestr("nq/qrels/test.tsv", "query-id\tcorpus-id\tscore\nq1\td1\t1\n")
    p = io.BytesIO(buf.getvalue())
    corpus, queries, qrels = B.read_zip(p, "nq", limit_docs=3)
    assert [d for d, _, _ in corpus] == ["d0", "d1", "d2"] and queries == {"q1": "one"} and qrels == {"q1": {"d1": 1}}


def test_the_flat_form_is_one_field_and_the_multifield_form_sums_two():
    assert B.doc_of("Title", "text", False) == {"contents": "Title text"} and B.doc_of("Title", "text", True) == {
        "title": "Title",
        "text": "text",
    }
    assert B.query_body("q", True)["query"]["multi_match"]["type"] == "most_fields" and B.query_body("q", False)[
        "query"
    ] == {"match": {"contents": {"query": "q"}}}
    s = B.settings(0.9, 0.4, False)["settings"]
    assert s["number_of_shards"] == 1 and s["similarity"]["default"] == {"type": "BM25", "k1": 0.9, "b": 0.4}


def test_an_incomplete_msearch_item_ends_the_run_naming_the_query():
    import pytest

    ok = {"hits": {"hits": [{"_id": "d1"}, {"_id": "d2"}]}, "timed_out": False, "_shards": {"failed": 0}}
    assert B.ranking_of("q1", ok) == ["d1", "d2"]
    assert (
        B.ranking_of("q2", {"hits": {"hits": []}, "timed_out": False}) == []
    )  # a complete search with no hits is fine
    for bad in (
        {"hits": {"hits": [{"_id": "d1"}]}, "timed_out": True},
        {"hits": {"hits": []}, "_shards": {"failed": 1}},
        {"error": {"type": "search_phase_execution_exception"}, "status": 500},
    ):
        with pytest.raises(SystemExit, match="query q9"):
            B.ranking_of("q9", bad)
