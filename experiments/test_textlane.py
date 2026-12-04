"""The text-search lane harness (experiments/textlane): the cells against the design page, the BEIR loader and its manifest, the analyzer specification, our own
relevance function against a hand-computed fixture, reciprocal rank fusion, the seeded query lists against a brute-force oracle, one real engine (the SQLite of the
Python build with FTS5) end to end on a tiny synthetic BEIR-shaped root, the hybrid class with a test-only adapter, `cannot express` for what an adapter has no form
for, the shared passes reused from the table lanes, and the registration against the code.

Offline and fast: no docker, no server, no JVM, no download. DuckDB runs only where the package and its fts extension are available (CI has none;
`tx_cli.py smoke` covers it).
"""
import argparse
import hashlib
import json
import math
import os
import re
import shutil
import sys
import zipfile

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
TX = os.path.join(HERE, "textlane")
TL = os.path.join(HERE, "tablelanes")
for p_ in (TX, TL):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import tx_cells as tc  # noqa: E402
import tx_cli  # noqa: E402
import tx_data as data  # noqa: E402
import tx_engines as te  # noqa: E402
import tl_analyze as analyze  # noqa: E402
import tl_core as core  # noqa: E402
import tl_driver as driver  # noqa: E402

DESIGN = open(os.path.join(HERE, "..", "docs", "next-design.md"), encoding="utf-8").read()
PREREG = open(os.path.join(TX, "PREREG-textlane.md"), encoding="utf-8").read()


@pytest.fixture
def lanes():
    """The text lane's settings for one test, then the table lanes' again (the module state is shared with the other lane tests)."""
    old = (core.HARNESS, list(core.LANES), list(core.OLTP_LANES), driver.CLI)
    tx_cli.setup()
    yield
    core.HARNESS = old[0]
    core.use_lanes(old[1], old[2])
    driver.CLI = old[3]


@pytest.fixture(scope="module")
def study(tmp_path_factory):
    """A tiny synthetic data root, its params, and the SQLite stores of both configurations and both datasets."""
    base = str(tmp_path_factory.mktemp("tx"))
    root, work = os.path.join(base, "data"), os.path.join(base, "work")
    data.write_synthetic(root, "tiny")
    a = argparse.Namespace(data_root=root, work=work, cpus="0", mem_gb=1, profile="tiny", backend="sqlite", config="aligned", dataset="nq", mode="bulk", durability="relaxed")
    assert tx_cli.cmd_prepare(a) == 0
    for ds in ("nq", "cohere"):
        for cfg in data.CONFIGS:
            assert tx_cli.cmd_load(argparse.Namespace(**dict(vars(a), dataset=ds, config=cfg))) == 0
    return a, root, work, json.load(open(os.path.join(work, "params.json")))


def ds_of(study, key):
    a, _, _, params = study
    return tx_cli.ds_ctx(a, params, key)


def run_cell(study, tmp_path, cls, config="aligned", durability="-", key="nq", eng=None, forms=None, runs_dir=None):
    a, root, work, params = study
    ds = ds_of(study, key)
    cell = {"backend": "sqlite", "lane": tc.BY_ID[cls]["lane"], "scale": data.DATASETS[key]["scale"], "workload": tc.workload_name(cls, config), "durability_class": durability}
    eng = eng or te.TextSQLite(cpus="0", mem_gb=1, durability="strict" if durability == "strict" else "relaxed", config=config, dataset=key,
                               ingest="transactional" if cls == tc.LOAD_TXN else "bulk")
    rows = []
    store = tx_cli.store_of(work, key, "sqlite", config)
    tc.execute(cell, eng, store, str(tmp_path / ("r" + cls + config + durability + key)), forms or all_forms(), ds, "0", lambda row, hard: rows.append(row), runs_dir)
    assert len(rows) == 1
    return rows[0]


def all_forms():
    return {c: {"form": f, "outcome": "answered", "tried": []} for c, (f,) in te.DEFAULT_FORMS.items()}


# ---------------------------------------------------------------- the cells are the design page's

def test_query_classes_match_the_design_table():
    rows = {m.group(1): m.group(2) for m in re.finditer(r"^\| (Q\d) \| ([^|]+) \|", DESIGN.split("### 3.7 Text search lane")[1].split("### 3.8")[0], re.M)}
    assert sorted(rows) == [f"Q{i}" for i in range(1, 10)]
    assert set(tc.BY_ID) >= set(rows) and set(data.CLASS_OPS) == {f"Q{i}" for i in range(1, 9)}
    for q in ("single term", "multi-term OR", "multi-term AND", "phrase", "total hit count", "filtered", "prefix", "hybrid", "time until searchable"):
        assert any(q in v for v in rows.values()), q
    assert "single term" in tc.BY_ID["Q1"]["name"] and "hybrid" in tc.BY_ID["Q8"]["name"] and "searchable" in tc.BY_ID["Q9"]["name"]


def test_datasets_match_the_design():
    section = DESIGN.split("### 3.7 Text search lane")[1].split("### 3.8")[0]
    for key in ("nq", "hotpotqa"):
        d = data.DATASETS[key]
        assert d["md5"] in section and f"{d['passages']:,}" in section and f"{d['test_queries']:,}" in section
    assert data.DATASETS["cohere"]["scored"] is False and data.DATASETS["nq"]["classes"] == ["Q2", "Q8"] and data.DATASETS["hotpotqa"]["classes"] == ["Q2"]
    assert data.DATASETS["cohere"]["classes"] == ["Q1", "Q3", "Q4", "Q5", "Q6", "Q7"]
    for k, d in data.DATASETS.items():
        assert data.BY_SCALE[d["scale"]] == k


def test_configurations_are_the_designs():
    assert data.CONFIGS == ("aligned", "vendor")
    assert "lowercase, Unicode word tokens, no stop words, no stemming" in data.CONFIG_SPEC["aligned"]["analyzer"]
    assert "lowercase, Unicode word tokens, no stop words, no stemming" in DESIGN and "k1 1.2 and b 0.75" in data.CONFIG_SPEC["aligned"]["bm25"]
    assert "English stemming and stop words" in data.CONFIG_SPEC["vendor"]["analyzer"] and "engine's default" in data.CONFIG_SPEC["vendor"]["bm25"]
    for cls in te.ENGINES.values():
        assert set(cls.ANALYZER) == set(data.CONFIGS) and all({"analyzer", "bm25", "fields", "index"} <= set(v) for v in cls.ANALYZER.values())


def test_cell_list_classes_lanes_and_durability():
    cs = tc.cell_list(["sqlite"], "beir_nq")
    ids = [core.cell_id(c) for c in cs]
    assert len(ids) == len(set(ids))
    by = {(tc.split_workload(c["workload"])[0], c["durability_class"]) for c in cs}
    assert {("Q2", "-"), ("Q8", "-"), ("load-bulk", "-"), ("load-txn", "relaxed"), ("load-txn", "strict"), ("insert-batch", "relaxed"), ("Q9", "strict")} <= by
    assert not any(c["durability_class"] != "-" for c in cs if c["lane"] == tc.LANE_QUERY) and not any(w == "Q1" for w, _ in by)
    assert {c["lane"] for c in cs} == {tc.LANE_QUERY, tc.LANE_LOAD, tc.LANE_WRITE}
    assert {tc.split_workload(c["workload"])[1] for c in cs} == {"aligned", "vendor"}
    cs2 = tc.cell_list(["sqlite"], "cohere_text")
    assert {tc.split_workload(c["workload"])[0] for c in cs2 if c["lane"] == tc.LANE_QUERY} == {"Q1", "Q3", "Q4", "Q5", "Q6", "Q7"}
    assert all(tc.is_write(c) == (c["lane"] != tc.LANE_QUERY) for c in cs + cs2)
    assert all(not tc.is_write(c) or c["durability_class"] in ("-", "relaxed", "strict") for c in cs)


# ---------------------------------------------------------------- the tokenizer and the loader

def test_tokenizer_is_lowercase_unicode_word_tokens():
    assert data.tokenize("The Quick-brown fox_jumps, CAFÉ naïve 3D 42!") == ["the", "quick", "brown", "fox", "jumps", "café", "naïve", "3d", "42"]
    assert data.dedupe(["a", "b", "a"]) == ["a", "b"] and data.flat_text("T", "x") == "T\nx" and data.flat_text("", "x") == "x"
    assert data.marker(0) == "zqxaaaaq" and data.marker(65535) == "zqxppppq" and not re.search(r"\d", data.marker(123))


def test_loader_reads_beir_files(study):
    a, root, _, _ = study
    corpus = list(data.iter_corpus(os.path.join(root, "nq", data.CORPUS)))
    assert corpus[0][0] == 0 and corpus[0][1] == "d00000" and len(corpus) == 200
    qs = data.read_queries(os.path.join(root, "nq", data.QUERIES))
    qrels = data.read_qrels(os.path.join(root, "nq", data.QRELS))
    assert len(qs) == 12 and set(qrels) == {q for q, _ in qs} and all(isinstance(v, int) for r in qrels.values() for v in r.values())
    assert not os.path.exists(os.path.join(root, "cohere", data.QUERIES))      # an unscored dataset has a corpus only


def test_manifest_verifies_and_detects_change(study, tmp_path):
    a, root, _, _ = study
    man, probs = data.check_manifest(root)
    assert probs == [] and man["synthetic"] is True and set(man["datasets"]) == {"nq", "cohere"}
    assert man["datasets"]["nq"]["documents"] == 200 and man["datasets"]["nq"]["judged_queries"] == 12 and man["datasets"]["nq"]["beir_md5"] == data.DATASETS["nq"]["md5"]
    copy = str(tmp_path / "root")
    shutil.copytree(root, copy)
    with open(os.path.join(copy, "nq", data.CORPUS), "a") as fh:
        fh.write(json.dumps({"_id": "x", "title": "", "text": "extra"}) + "\n")
    assert any("nq/corpus.jsonl" in x for x in data.check_manifest(copy)[1])
    os.remove(os.path.join(copy, "nq", data.QRELS))
    assert any("missing" in x for x in data.check_manifest(copy)[1])


def make_zip(path, files):
    with zipfile.ZipFile(path, "w") as z:
        for name, text in files.items():
            z.writestr(name, text)


def test_unpack_beir_zip_checks_the_md5_and_the_paths(tmp_path, monkeypatch):
    z = str(tmp_path / "nq.zip")
    good = {"nq/corpus.jsonl": json.dumps({"_id": "a", "title": "t", "text": "x"}) + "\n", "nq/queries.jsonl": json.dumps({"_id": "q", "text": "x"}) + "\n",
            "nq/qrels/test.tsv": "query-id\tcorpus-id\tscore\nq\ta\t1\n", "nq/qrels/train.tsv": "no"}
    make_zip(z, good)
    with pytest.raises(SystemExit, match="md5"):
        data.unpack_beir_zip(z, str(tmp_path / "out"), "nq")                       # not the md5 of the design: nothing is written
    assert not os.path.exists(str(tmp_path / "out" / "nq"))
    md5 = hashlib.md5(open(z, "rb").read()).hexdigest()
    monkeypatch.setitem(data.DATASETS["nq"], "md5", md5)
    info = data.unpack_beir_zip(z, str(tmp_path / "out"), "nq")
    assert info["zip_md5"] == md5 and info["zip_sha256"] == hashlib.sha256(open(z, "rb").read()).hexdigest()
    assert sorted(os.listdir(tmp_path / "out" / "nq")) == ["corpus.jsonl", "qrels", "queries.jsonl"] and os.listdir(tmp_path / "out" / "nq" / "qrels") == ["test.tsv"]
    man = data.write_manifest(str(tmp_path / "out"), ["nq"], extra={"nq": info})
    assert man["datasets"]["nq"]["zip_md5"] == md5 and man["datasets"]["nq"]["documents"] == 1 and data.check_manifest(str(tmp_path / "out"))[1] == []
    evil = str(tmp_path / "evil.zip")
    make_zip(evil, {"../corpus.jsonl": "x"})
    monkeypatch.setitem(data.DATASETS["nq"], "md5", hashlib.md5(open(evil, "rb").read()).hexdigest())
    data.unpack_beir_zip(evil, str(tmp_path / "out2"), "nq")                     # only the base name is used, so the member cannot leave the folder
    assert not os.path.exists(str(tmp_path / "corpus.jsonl")) and os.path.exists(str(tmp_path / "out2" / "nq" / "corpus.jsonl"))


# ---------------------------------------------------------------- relevance, by our own function, against a hand-computed fixture

QRELS = {"q1": {"a": 3, "b": 2, "c": 1, "d": 0}, "q2": {"x": 1, "y": 1}, "q3": {"m": 1}}
RUN = {"q1": ["b", "z", "a", "c", "w"], "q2": ["y", "p", "q"], "q3": []}


def test_ndcg_and_recall_match_the_hand_computed_fixture():
    # q1: DCG = 2/log2(2) + 0 + 3/log2(4) + 1/log2(5); the ideal order is 3, 2, 1: 3/log2(2) + 2/log2(3) + 1/log2(4)
    q1 = (2 / 1 + 3 / 2 + 1 / math.log2(5)) / (3 / 1 + 2 / math.log2(3) + 1 / 2)
    assert data.ndcg_at_k(RUN["q1"], QRELS["q1"], 10) == pytest.approx(q1) and q1 == pytest.approx(0.8254, abs=1e-4)
    # q2: one of two relevant at rank 1, DCG = 1, ideal = 1 + 1/log2(3)
    q2 = 1 / (1 + 1 / math.log2(3))
    assert data.ndcg_at_k(RUN["q2"], QRELS["q2"], 10) == pytest.approx(q2)
    assert data.recall_at_k(RUN["q1"], QRELS["q1"], 100) == 1.0 and data.recall_at_k(RUN["q2"], QRELS["q2"], 100) == 0.5      # the judgement 0 of d is not relevant
    r = data.evaluate(RUN, QRELS)
    assert r["queries"] == 3 and r["ndcg_cut_10"] == pytest.approx((q1 + q2 + 0) / 3) and r["recall_100"] == pytest.approx((1.0 + 0.5 + 0.0) / 3)


def test_scoring_edge_cases():
    qrel = {"a": 1}
    assert data.ndcg_at_k(["x"] * 9 + ["a"], qrel, 10) == pytest.approx(1 / math.log2(11))          # rank 10 still counts
    assert data.ndcg_at_k(["x"] * 10 + ["a"], qrel, 10) == 0.0 and data.recall_at_k(["x"] * 10 + ["a"], qrel, 100) == 1.0     # rank 11 does not, for nDCG
    assert data.recall_at_k(["x"] * 100 + ["a"], qrel, 100) == 0.0
    assert data.ndcg_at_k(["a", "a", "a"], qrel, 10) == 1.0                                        # a repeated id counts once
    assert data.ndcg_at_k(["a"], {"a": 0}, 10) == 0.0 and data.recall_at_k(["a"], {"a": 0}, 100) == 0.0
    assert data.evaluate({}, {"q": {"a": 1}}) == {"ndcg_cut_10": 0.0, "recall_100": 0.0, "queries": 1}      # a judged query that the run lacks scores 0
    assert data.ndcg_at_k(["a", "b"], {"a": 2, "b": 2}, 10) == 1.0


def test_trec_run_file(tmp_path):
    p = str(tmp_path / "r.run")
    data.write_trec_run(p, {"q2": ["b", "a"], "q1": ["c"]}, "tag")
    assert open(p).read().splitlines() == ["q1 Q0 c 1 1.000000 tag", "q2 Q0 b 1 2.000000 tag", "q2 Q0 a 2 1.000000 tag"]


def test_reciprocal_rank_fusion_by_hand():
    s = lambda *ranks: sum(1 / (60 + r) for r in ranks)
    fused = data.rrf([["a", "b", "c"], ["c", "a", "d"]], k=60, top=10)
    assert fused == ["a", "c", "b", "d"] and s(1, 2) > s(3, 1) > s(2) > s(3)
    assert data.rrf([["a", "b"], ["b", "a"]], 60, 10) == ["a", "b"]                                  # equal scores: the id decides
    assert data.rrf([["a", "b", "c"]], 60, 2) == ["a", "b"] and data.rrf([["a", "a", "b"]], 60, 10) == ["a", "b"]


# ---------------------------------------------------------------- the seeded query lists and the expected sets

def corpus_of(study, key="cohere"):
    return os.path.join(study[1], key, data.CORPUS)


def test_bindings_are_seeded_and_follow_the_rules(study):
    prof = data.PROFILES["tiny"]
    ids, df, piv = data.corpus_stats(corpus_of(study), data.SEED, 4 * prof["per_class"] + 10)
    ids2, df2, piv2 = data.corpus_stats(corpus_of(study), data.SEED, 4 * prof["per_class"] + 10)
    b = data.draw_bindings(ids, df, piv, data.SEED, prof)
    assert b == data.draw_bindings(ids2, df2, piv2, data.SEED, prof) and piv == piv2
    dec, _ = data.term_deciles(df, prof["min_df"])
    assert {x["decile"] for x in b["Q1"]} == set(range(1, 11)) and all(dec[x["terms"][0]] == x["decile"] for x in b["Q1"])
    assert all(len(set(x["terms"])) == 2 and all(4 <= dec[t] <= 9 for t in x["terms"]) for x in b["Q3"])
    assert all(len(x["terms"]) == 2 and all(6 <= dec[t] <= 10 for t in x["terms"]) and x["count"] for x in b["Q5"])
    assert all(5 <= dec[x["terms"][0]] <= 9 and x["filter"] == {"share_lt": prof["share_lt"]} for x in b["Q6"])
    assert all(len(x["terms"][0]) == 3 for x in b["Q7"]) and len({x["terms"][0] for x in b["Q7"]}) == len(b["Q7"])
    assert 0 < len(b["Q4"]) <= prof["per_class"] and all(x["op"] == "phrase" and len(x["terms"]) == 2 for x in b["Q4"])
    other = data.draw_bindings(ids, df, piv, data.SEED + 1, prof)
    assert other["Q1"] != b["Q1"]


def test_expected_sets_equal_a_brute_force_scan(study):
    prof = data.PROFILES["tiny"]
    path = corpus_of(study)
    ids, df, piv = data.corpus_stats(path, data.SEED, 4 * prof["per_class"] + 10)
    b = data.draw_bindings(ids, df, piv, data.SEED, prof)
    exp = data.expected_sets(path, ids, df, b, data.SEED, prof["sample"])
    docs = [(i, data.tokenize(data.flat_text(t, x))) for _, i, t, x in data.iter_corpus(path)]
    seen = 0
    for cls in ("Q1", "Q3", "Q4", "Q5", "Q6", "Q7"):
        assert len(exp[cls]) == len(b[cls])
        for bind, e in zip(b[cls], exp[cls]):
            t = bind["terms"]
            if bind["op"] == "and":
                want = [i for i, tk in docs if all(x in tk for x in t)]
            elif bind["op"] == "phrase":
                want = [i for i, tk in docs if any(tk[j:j + 2] == t for j in range(len(tk) - 1))]
            elif bind["op"] == "prefix":
                want = [i for i, tk in docs if any(x.startswith(t[0]) for x in tk)]
            elif bind["op"] == "filtered":
                want = [i for i, tk in docs if t[0] in tk and data.share_key(i) < bind["filter"]["share_lt"]]
            else:
                want = [i for i, tk in docs if any(x in tk for x in t)]
            assert sorted(want) == e["ids"] and e["total"] == len(want) and e["sha256"] == data.set_sha(want)
            seen += 1
    assert seen > 30 and all(e["total"] >= 1 for e in exp["Q4"])


def test_large_expected_sets_are_stored_as_a_hash(study, monkeypatch):
    monkeypatch.setattr(data, "SET_STORE_MAX", 3)
    path = corpus_of(study)
    prof = data.PROFILES["tiny"]
    ids, df, piv = data.corpus_stats(path, data.SEED, 30)
    b = data.draw_bindings(ids, df, piv, data.SEED, prof)
    e = data.expected_sets(path, ids, df, b, data.SEED, 2)["Q1"][-1]
    assert e["ids"] is None and e["total"] > 3 and len(e["sha256"]) == 64


def test_insert_docs_are_seeded_copies_with_one_marker_each(study):
    path = corpus_of(study, "nq")
    docs = data.insert_docs(path, 10)
    assert docs == data.insert_docs(path, 10) and len({d["marker"] for d in docs}) == 10 and all(d["marker"] in data.tokenize(d["text"]) for d in docs)
    assert [d["id"] for d in docs] == [f"ins-{i}" for i in range(10)] and all(d["share"] == data.share_key(d["id"]) for d in docs)


def test_vector_oracle_is_exact_brute_force():
    m = [[1.0, 0.0], [0.0, 1.0], [0.7, 0.7], [-1.0, 0.0]]
    assert data.cosine_top([1.0, 0.1], m, ["a", "b", "c", "d"], 2) == ["a", "c"]
    np = pytest.importorskip("numpy")
    assert data.cosine_top([1.0, 0.1], np.array(m, dtype="float32"), ["a", "b", "c", "d"], 2) == ["a", "c"]


# ---------------------------------------------------------------- an engine end to end (SQLite FTS5 of the Python build)

@pytest.mark.parametrize("cfg", data.CONFIGS)
def test_load_records_state_and_the_index_step(study, cfg):
    a, root, work, params = study
    for key in ("nq", "cohere"):
        info = json.load(open(os.path.join(tx_cli.store_of(work, key, "sqlite", cfg), "load.json")))
        assert info["digest_ok"] and info["rows"] == {"docs": params["datasets"][key]["documents"]} and info["config"] == cfg
        assert info["load_s"] > 0 and info["index_build_s"] >= 0 and info["build_s"] == pytest.approx(info["load_s"] + info["index_build_s"])
        assert info["ingest_mode"] == "bulk" and info["load_durability"]["synchronous"] == "OFF" and "none (bulk path)" == info["load_durability"]["requested"]


def test_load_modes_give_one_state(study, tmp_path):
    a, root, work, params = study
    want = params["datasets"]["nq"]["digest"]
    mk = lambda dur, mode: te.TextSQLite(cpus="0", mem_gb=1, durability=dur, ingest=mode, config="aligned", dataset="nq")
    r = tc.qualify_modes(mk, root, "nq", want, str(tmp_path))
    assert r["modes_equal"] and r["bulk"]["equal_to_oracle"] and r["transactional"]["equal_to_oracle"]
    assert data.expected_digest(os.path.join(root, "nq", data.CORPUS)) == want
    b = argparse.Namespace(**dict(vars(a), mode="transactional", durability="strict"))
    assert tx_cli.cmd_load(b) == 0 and os.path.isdir(os.path.join(work, "store", "nq", "sqlite.aligned.transactional.strict"))
    info = json.load(open(os.path.join(work, "store", "nq", "sqlite.aligned.transactional.strict", "load.json")))
    assert info["load_durability"] == {"requested": "strict", "synchronous": "FULL"} and info["ingest_mode"] == "transactional"


@pytest.mark.parametrize("cls,key", [("Q2", "nq"), ("Q1", "cohere"), ("Q3", "cohere"), ("Q4", "cohere"), ("Q5", "cohere"), ("Q6", "cohere"), ("Q7", "cohere")])
@pytest.mark.parametrize("cfg", data.CONFIGS)
def test_sqlite_runs_every_query_class(study, tmp_path, lanes, cls, key, cfg):
    row = run_cell(study, tmp_path, cls, cfg, key=key)
    assert row["outcome"] == "answered" and row["answer_ok"], row.get("answer_note")
    assert row["config"] == cfg and row["harness"] == "textlane/1" and row["engine_class"] == "in-process" and row["settings_ok"] and row["durability_class"] == "-"
    assert row["iters"] == 3 * row["bindings"] and row["w_reduced"] is False and row["metrics"] == {"median_ms": row["median_ms"]}
    assert row["p50_ms"] <= row["p95_ms"] <= row["p99_ms"] <= row["max_ms"] and row["result_size_median"] >= 0 and row["cold_ms"] > 0
    assert row["count_agreement"] == 1.0 or cfg == "vendor"
    if cfg == "aligned":
        assert row["count_agreement"] == 1.0 and row["sets_checked"] > 0
    if cls == "Q5":
        assert row["hit_count_median"] > 0


def test_a_scored_class_carries_relevance_and_a_run_file(study, tmp_path, lanes):
    runs = str(tmp_path / "runs")
    row = run_cell(study, tmp_path, "Q2", key="nq", runs_dir=runs)
    ds = ds_of(study, "nq")
    qrels = data.read_qrels(os.path.join(ds["dir"], data.QRELS))
    assert row["judged_queries"] == len(qrels) == row["queries_run"] and 0 < row["ndcg_cut_10"] <= 1 and 0 < row["recall_100"] <= 1
    [f] = os.listdir(runs)
    assert f.startswith("sqlite_text_query_beir_nq_Q2.aligned") and row["trec_run_sha256"] == core.sha256_file(os.path.join(runs, f))
    run = {}
    for ln in open(os.path.join(runs, f)):
        q, _, d, r, _, _ = ln.split()
        run.setdefault(q, []).append(d)
    assert data.evaluate(run, qrels)["ndcg_cut_10"] == pytest.approx(row["ndcg_cut_10"])             # the run file gives the figure of the row
    assert all(len(v) <= 100 for v in run.values())
    again = run_cell(study, tmp_path / "again", "Q2", key="nq", runs_dir=runs)
    assert again["trec_run_sha256"] == row["trec_run_sha256"] and len(os.listdir(runs)) == 1


def test_load_cells_report_both_modes_apart(study, tmp_path, lanes):
    bulk = run_cell(study, tmp_path, tc.LOAD_BULK)
    relaxed = run_cell(study, tmp_path, tc.LOAD_TXN, durability="relaxed")
    strict = run_cell(study, tmp_path, tc.LOAD_TXN, durability="strict")
    for r in (bulk, relaxed, strict):
        assert r["outcome"] == "answered" and r["answer_ok"] and r["docs"] == 200 and r["metrics"] == {"build_s": r["build_s"]}
        assert r["load_s"] > 0 and r["index_build_s"] >= 0 and r["build_s"] >= r["load_s"] + r["index_build_s"] - 1e-6
    assert bulk["ingest_mode"] == "bulk" and "takes no durability class" in bulk["durability_note"] and bulk["load_durability"]["synchronous"] == "OFF"
    assert relaxed["ingest_mode"] == strict["ingest_mode"] == "transactional" and relaxed["ingest_path"] == strict["ingest_path"]
    assert relaxed["load_durability"]["synchronous"] == "NORMAL" and strict["load_durability"]["synchronous"] == "FULL"
    assert strict["durability_readback"]["synchronous"] == "FULL" and relaxed["settings"]["synchronous"] == "NORMAL"


@pytest.mark.parametrize("cfg", data.CONFIGS)
def test_write_cells_check_the_state(study, tmp_path, lanes, cfg):
    for d in ("relaxed", "strict"):
        b = run_cell(study, tmp_path, tc.INSERT_BATCH, cfg, d)
        q = run_cell(study, tmp_path, tc.Q9, cfg, d)
        assert b["outcome"] == q["outcome"] == "answered" and b["answer_ok"] and q["answer_ok"], (b.get("answer_note"), q.get("answer_note"))
        assert b["docs_inserted"] == 40 and b["ops"] == 3 and b["warm_ops"] == 1 and q["docs_inserted"] == 12 and q["warm_ops"] == 1 and q["ops"] == 11
        assert set(b["metrics"]) == {"median_ms", "ops_per_s"} and set(q["metrics"]) == {"median_ms"} and b["settings"]["synchronous"] == ("FULL" if d == "strict" else "NORMAL")


def test_a_write_cell_does_not_change_the_store(study, tmp_path, lanes):
    a, root, work, params = study
    store = tx_cli.store_of(work, "nq", "sqlite", "aligned")
    before = core.sha256_file(os.path.join(store, te.TextSQLite.FILE))
    run_cell(study, tmp_path, tc.INSERT_BATCH, "aligned", "relaxed")
    assert core.sha256_file(os.path.join(store, te.TextSQLite.FILE)) == before


def test_durability_class_is_read_back_onto_the_row(study, tmp_path, lanes, monkeypatch):
    row = run_cell(study, tmp_path, tc.INSERT_BATCH, "aligned", "strict")
    assert row["settings"]["synchronous"] == "FULL" and row["durability_class"] == "strict"
    monkeypatch.setattr(te.TextSQLite, "expected_settings", lambda self: {"synchronous": "EXTRA"})
    row = run_cell(study, tmp_path, tc.INSERT_BATCH, "aligned", "strict")
    assert row["outcome"] == "not run" and "settings read back differ" in row["error"]


def test_a_wrong_answer_is_wrong_not_answered(study, tmp_path, lanes, monkeypatch):
    orig = te.TextSQLite.count_hits
    monkeypatch.setattr(te.TextSQLite, "count_hits", lambda self, b: orig(self, b) + 1)
    row = run_cell(study, tmp_path, "Q3", key="cohere")
    assert row["outcome"] == "wrong" and "matching documents" in row["answer_note"] and not row["answer_ok"]
    monkeypatch.setattr(te.TextSQLite, "count_hits", orig)
    monkeypatch.setattr(te.TextSQLite, "match_all", lambda self, b: [])
    row = run_cell(study, tmp_path, "Q3", key="cohere")
    assert row["outcome"] == "wrong" and "match set differs" in row["answer_note"]


def test_a_wrong_load_state_is_wrong(study, tmp_path, lanes, monkeypatch):
    orig = te.TextSQLite.prepare_rows
    monkeypatch.setattr(te.TextSQLite, "prepare_rows", lambda self, prep, mode, d: orig(self, prep[:-1], mode, d))
    row = run_cell(study, tmp_path, tc.LOAD_BULK)
    assert row["outcome"] == "wrong" and "differ from the oracle" in row["answer_note"]


def test_the_vendor_idiom_is_judged_on_form_not_on_sets(study, tmp_path, lanes, monkeypatch):
    orig = te.TextSQLite.count_hits
    monkeypatch.setattr(te.TextSQLite, "count_hits", lambda self, b: orig(self, b) + 1)
    row = run_cell(study, tmp_path, "Q3", "vendor", key="cohere")
    assert row["outcome"] == "answered" and row["count_agreement"] == 0.0 and row["sets_checked"] == 0


def test_an_engine_error_is_a_result(study, tmp_path, lanes, monkeypatch):
    def boom(self, b):
        raise RuntimeError("engine exploded")
    monkeypatch.setattr(te.TextSQLite, "q_and", boom)
    row = run_cell(study, tmp_path, "Q3", key="cohere")
    assert row["outcome"] == "error" and "engine exploded" in row["error"]


# ---------------------------------------------------------------- qualify: forms and outcomes

def classify(eng):
    return lambda e: "syntax" if eng.is_syntax_error(e) else "error"


def qualified(study, tmp_path, cls, key, eng):
    a, _, work, _ = study
    eng.open(tx_cli.store_of(work, key, "sqlite", eng.config), str(tmp_path / ("q" + cls)), True)
    try:
        return tc.qualify_class(eng, cls, ds_of(study, key), classify(eng))
    finally:
        eng.close()


def test_sqlite_qualifies_every_class_but_the_hybrid(study, tmp_path):
    for cls, key in (("Q1", "cohere"), ("Q3", "cohere"), ("Q4", "cohere"), ("Q5", "cohere"), ("Q6", "cohere"), ("Q7", "cohere"), ("Q2", "nq"), (tc.INSERT_BATCH, "nq"), (tc.Q9, "nq")):
        f = qualified(study, tmp_path, cls, key, te.TextSQLite(cpus="0", mem_gb=1, config="aligned", dataset=key))
        assert f["outcome"] == "answered" and f["form"] == te.DEFAULT_FORMS[cls][0], (cls, f)


def test_an_adapter_without_a_form_cannot_express_it(study, tmp_path):
    class NoPhrase(te.TextSQLite):
        def q_phrase(self, b):
            raise NotImplementedError("no phrase form in this fake")
    f = qualified(study, tmp_path, "Q4", "cohere", NoPhrase(cpus="0", mem_gb=1, config="aligned", dataset="cohere"))
    assert f["outcome"] == "cannot express" and "no phrase form" in f["error"] and f["tried"][0]["status"] == "error"
    f = qualified(study, tmp_path, "Q8", "nq", te.TextSQLite(cpus="0", mem_gb=1, config="aligned", dataset="nq"))
    assert f["outcome"] == "cannot express" and "no vector index" in f["error"]


def test_a_second_form_is_a_rewrite_and_a_wrong_form_is_wrong(study, tmp_path):
    class Rewrite(te.TextSQLite):
        FORMS = {"Q3": ["q_missing", "q_and"]}
    f = qualified(study, tmp_path, "Q3", "cohere", Rewrite(cpus="0", mem_gb=1, config="aligned", dataset="cohere"))
    assert f["outcome"] == "rewrite" and f["form"] == "q_and" and [t["status"] for t in f["tried"]] == ["error", "ok"]

    class Wrong(te.TextSQLite):
        def count_hits(self, b):
            return 10 ** 6
    f = qualified(study, tmp_path, "Q3", "cohere", Wrong(cpus="0", mem_gb=1, config="aligned", dataset="cohere"))
    assert f["outcome"] == "wrong" and f["tried"][0]["status"] == "wrong"


def test_a_static_index_is_a_rewrite_for_batches_and_cannot_for_q9(study, tmp_path):
    class Static(te.TextSQLite):
        FORMS = {"insert-batch": ["insert_batch_static", "insert_batch"], "Q9": ["insert_visible"]}

        def insert_batch_static(self, docs):
            raise NotImplementedError("the index does not follow inserts")

        def insert_one(self, doc):
            raise NotImplementedError("the index is static")
    f = qualified(study, tmp_path, "insert-batch", "nq", Static(cpus="0", mem_gb=1, config="aligned", dataset="nq"))
    assert f["outcome"] == "rewrite" and f["form"] == "insert_batch"
    f = qualified(study, tmp_path, "Q9", "nq", Static(cpus="0", mem_gb=1, config="aligned", dataset="nq"))
    assert f["outcome"] == "cannot express" and "static" in f["error"]


def test_a_failed_poll_is_an_error_not_a_hang(study, tmp_path, monkeypatch):
    monkeypatch.setattr(te, "VISIBLE_CAP_S", 0.05)

    class Lagging(te.TextSQLite):
        def count_hits(self, b):
            return 0
    f = qualified(study, tmp_path, "Q9", "nq", Lagging(cpus="0", mem_gb=1, config="aligned", dataset="nq"))
    assert f["outcome"] == "error" and "not searchable" in f["error"]


# ---------------------------------------------------------------- the hybrid class, with a test-only adapter that has a vector top-k

class VecSQLite(te.TextSQLite):
    """TEST ONLY: SQLite with a brute-force vector top-k held in Python. It stands for an adapter whose engine has a vector index."""
    def vector_top(self, qvec, k):
        return data.cosine_top(qvec, self.vec_matrix, self.vec_ids, k)


def test_hybrid_is_fused_in_the_client_and_scored(study, tmp_path, lanes):
    eng = VecSQLite(cpus="0", mem_gb=1, config="aligned", dataset="nq")
    row = run_cell(study, tmp_path, "Q8", key="nq", eng=eng)
    assert row["outcome"] == "answered" and row["answer_ok"], row.get("answer_note")
    assert 0 < row["ndcg_cut_10"] <= 1 and 0 < row["recall_100"] <= 1 and row["judged_queries"] == 12 and row["hit_count_median"] is None
    ds = ds_of(study, "nq")
    b = ds["bindings"]["Q8"][0]
    got = tc.hybrid(eng_open(study, eng, tmp_path), b)["ids"]
    bm = eng.q_or({"op": "or", "terms": b["terms"], "k": 60})["ids"]
    vt = data.cosine_top(eng.qvecs[b["qvec"]], eng.vec_matrix, eng.vec_ids, 60)
    assert got == data.rrf([bm, vt], 60, 10)
    eng.close()


def eng_open(study, eng, tmp_path):
    a, _, work, _ = study
    eng.fresh = False
    eng.open(tx_cli.store_of(work, "nq", "sqlite", "aligned"), str(tmp_path / "hy"), False)
    tc.attach_vectors(eng, ds_of(study, "nq"))
    return eng


def test_a_wrong_vector_side_is_wrong(study, tmp_path, lanes):
    class Bad(VecSQLite):
        def vector_top(self, qvec, k):
            return list(reversed(super().vector_top(qvec, k)))[:5] + ["nope"]
    row = run_cell(study, tmp_path, "Q8", key="nq", eng=Bad(cpus="0", mem_gb=1, config="aligned", dataset="nq"))
    assert row["outcome"] == "wrong" and "differs from brute force" in row["answer_note"]


def test_plain_sqlite_hybrid_is_cannot_express_in_a_row(study, tmp_path, lanes):
    forms = {"Q8": qualified(study, tmp_path, "Q8", "nq", te.TextSQLite(cpus="0", mem_gb=1, config="aligned", dataset="nq"))}
    assert forms["Q8"]["outcome"] == "cannot express"
    row = run_cell(study, tmp_path, "Q8", key="nq", forms=forms)
    assert row["outcome"] == "cannot express" and "vector" in row["error"] and row["metrics"] == {}


# ---------------------------------------------------------------- engines that are not run are rows, never gaps

def test_stub_and_unavailable_cells_are_not_run_rows(tmp_path, lanes, monkeypatch):
    for name in ("elasticsearch", "arcadedb", "arangodb", "mongodb_search", "mongodb_text", "neo4j", "cratedb", "surrealdb", "postgresql"):
        assert name in te.STUBS and te.STUBS[name].STUB and te.STUBS[name].unavailable_reason()
    a = argparse.Namespace(work=str(tmp_path), backends="elasticsearch,sqlite", only="Q2,load-bulk", datasets="nq", configs="aligned")
    cells = {core.cell_id(c): f for c, f in tx_cli.study_cells(a)}
    assert cells["elasticsearch/text_query/beir_nq/Q2.aligned@-"]["outcome"] == "not run" and "stub" in cells["elasticsearch/text_query/beir_nq/Q2.aligned@-"]["error"]
    assert cells["sqlite/text_load/beir_nq/load-bulk.aligned@-"]["form"] == "ingest"
    monkeypatch.setattr(te.TextDuckDB, "unavailable_reason", classmethod(lambda cls: "the duckdb package is not installed in this environment"))
    a2 = argparse.Namespace(work=str(tmp_path), backends="duckdb", only="Q2", datasets="nq", configs="aligned,vendor")
    assert [f["outcome"] for c, f in tx_cli.study_cells(a2)] == ["not run", "not run"]


def test_duckdb_is_flagged_stricter_in_the_relaxed_class():
    assert te.TextDuckDB(durability="relaxed").class_flag() == "stricter" and te.TextDuckDB(durability="strict").class_flag() is None
    assert te.TextSQLite(durability="relaxed").class_flag() is None


def duckdb_ready():
    return te.TextDuckDB.unavailable_reason() is None


@pytest.mark.skipif(not duckdb_ready(), reason="the duckdb package or its fts extension is not available here")
@pytest.mark.parametrize("cfg", data.CONFIGS)
def test_duckdb_runs_when_installed(study, tmp_path, lanes, cfg):
    a, root, work, params = study
    b = argparse.Namespace(**dict(vars(a), backend="duckdb", config=cfg, dataset="cohere"))
    assert tx_cli.cmd_load(b) == 0 and tx_cli.cmd_qualify(b) == 0
    forms = json.load(open(os.path.join(work, f"forms_duckdb.{cfg}.cohere.json")))
    assert forms["Q4"]["outcome"] == forms["Q7"]["outcome"] == "cannot express" and forms["Q9"]["outcome"] == "cannot express"
    assert forms["insert-batch"]["outcome"] == "rewrite" and forms["insert-batch"]["form"] == "insert_batch_rebuild" and forms["Q3"]["outcome"] == "answered"
    ds = tx_cli.ds_ctx(b, params, "cohere")
    eng = te.TextDuckDB(cpus="0", mem_gb=1, config=cfg, dataset="cohere")
    cell = {"backend": "duckdb", "lane": tc.LANE_QUERY, "scale": "cohere_text", "workload": tc.workload_name("Q3", cfg), "durability_class": "-"}
    rows = []
    tc.execute(cell, eng, tx_cli.store_of(work, "cohere", "duckdb", cfg), str(tmp_path / "d"), forms, ds, "0", lambda r, hard: rows.append(r))
    assert rows[0]["outcome"] == "answered" and rows[0]["class_flag"] == "stricter"
    caps = json.load(open(os.path.join(work, f"capabilities_duckdb.{cfg}.json"))) if os.path.exists(os.path.join(work, f"capabilities_duckdb.{cfg}.json")) else None
    assert caps is None or caps["fusion"]["status"] == "cannot"


# ---------------------------------------------------------------- the command line steps

def test_cli_steps_on_a_tiny_root(study, tmp_path, capsys):
    a0, root, work0, params = study
    work = str(tmp_path / "work")
    shutil.copytree(work0, work)
    a = argparse.Namespace(**dict(vars(a0), work=work))
    assert tx_cli.cmd_qualify(a) == 0
    forms = json.load(open(os.path.join(work, "forms_sqlite.aligned.nq.json")))
    assert set(forms) == {"Q2", "Q8", "insert-batch", "Q9"} and forms["Q8"]["outcome"] == "cannot express" and forms["Q2"]["outcome"] == "answered"
    assert tx_cli.cmd_capabilities(a) == 0 and "bm25_params cannot" in capsys.readouterr().out
    caps = json.load(open(os.path.join(work, "capabilities_sqlite.aligned.json")))
    assert caps["bm25_params"]["status"] == "cannot" and caps["analyzer_choice"]["status"] == "works" and caps["fusion"]["status"] == "cannot"
    assert tx_cli.cmd_modes(a) == 0 and "modes equal" in capsys.readouterr().out
    assert tx_cli.cmd_check_data(a) == 0          # a damaged data root stops every step before a row exists:
    copy = str(tmp_path / "root")
    shutil.copytree(root, copy)
    with open(os.path.join(copy, "cohere", data.CORPUS), "a") as fh:
        fh.write(json.dumps({"_id": "zz", "title": "", "text": "extra"}) + "\n")
    bad = argparse.Namespace(**dict(vars(a), data_root=copy))
    assert tx_cli.cmd_check_data(bad) == 1 and tx_cli.cmd_prepare(bad) == 1 and tx_cli.cmd_load(bad) == 1


def test_make_inputs_command(tmp_path, lanes):      # `main` calls `setup`: the fixture puts the table lanes' settings back
    root = str(tmp_path / "r")
    assert tx_cli.main(["make-inputs", "--data-root", root, "--synthetic", "--profile", "tiny", "--n-docs", "30"]) == 0
    man, probs = data.check_manifest(root)
    assert probs == [] and man["datasets"]["nq"]["documents"] == 30 and tx_cli.main(["make-inputs", "--data-root", str(tmp_path / "none")]) == 1
    assert tx_cli.main(["make-inputs", "--data-root", root, "--adopt", "nq", "--profile", "tiny"]) == 0 and json.load(open(os.path.join(root, "inputs.json")))["synthetic"] is False


# ---------------------------------------------------------------- the passes are the table lanes' own

def test_no_pass_logic_is_copied():
    names = ("def build_schedule", "def schedule_check", "def parallel_pass", "def solo_pass", "def run_unit", "def verdicts", "def aa_control", "def welch",
             "def verdict(", "def verdict_oltp", "def class_verdict", "def anchor_drift", "def filler_gap_gate")
    for f in os.listdir(TX):
        if f.endswith(".py"):
            assert not any(n in open(os.path.join(TX, f), encoding="utf-8").read() for n in names), f
    assert tx_cli.driver is driver and tx_cli.analyze is analyze and tx_cli.core is core


def _fake_rows(cells, anchors=6):
    rows, t = [], 0.0
    for c in cells:
        for mode, n in (("solo", 5), ("anchor", anchors), ("parallel", 5)):
            for i in range(n):
                t += 1
                rows.append(dict(c, mode=mode, role="data", valid=True, outcome="answered", metrics={"median_ms": 0.1 + 0.0001 * i}, t0=t, t1=t + 0.5, wall_s=1.0,
                                 engine_version="v", exec_t0=t, exec_t1=t + .5))
    return rows


def test_schedule_and_verdicts_over_text_cells(lanes):
    cells = tc.cell_list(["sqlite", "duckdb"], "cohere_text")
    stats = [{"id": core.cell_id(c), "rss": float(i % 7), "io_rate": float(i % 5), "cores": float(i % 3), "heat": float(i % 4), "wall": 1.0 + i % 5} for i, c in enumerate(cells)]
    sched = core.build_schedule(stats)
    assert core.schedule_check(sched) == []
    rounds = {}
    for u in sched["units"]:
        if u["kind"] == "pair":
            for s in "AB":
                if u[s]["data"]:
                    rounds.setdefault(u[s]["cell"], set()).add(u["round"])
    for c in cells:
        assert len(rounds[core.cell_id(c)]) == (core.N_RUNS_OLTP if c["lane"] == tc.LANE_WRITE else core.N_RUNS), core.cell_id(c)
    v = analyze.verdicts(_fake_rows(cells), sched["classes"])
    assert set(v["aa"]["anchors"]) == {"all", tc.LANE_QUERY, tc.LANE_LOAD, tc.LANE_WRITE} and len(v["cells"]) == len(cells)
    assert "/text_query/" in analyze.table(v)


def test_table_lanes_are_unchanged_without_setup():
    assert core.LANES == ["tables_olap", "tables_oltp"] and not core.is_oltp("x/text_write/s/Q9.aligned@relaxed")
    assert core.runs_per_side("x/tables_oltp/s/insert@relaxed") == core.N_RUNS_OLTP


def test_setup_names_the_lanes_and_the_driver(lanes):
    assert core.HARNESS == "textlane/1" and core.LANES == [tc.LANE_QUERY, tc.LANE_LOAD, tc.LANE_WRITE] and driver.CLI.endswith("tx_cli.py")
    assert core.is_oltp("x/text_write/s/Q9.aligned@relaxed") and not core.is_oltp("x/text_query/s/Q2.aligned@-") and not core.is_oltp("x/text_load/s/load-bulk.aligned@-")
    assert core.runs_per_side("x/text_query/s/Q2.aligned@-") == core.N_RUNS == 5 and core.runs_per_side("x/text_write/s/Q9.aligned@relaxed") == core.N_RUNS_OLTP


# ---------------------------------------------------------------- the registration and the code agree

def test_prereg_states_the_constants():
    assert data.SEED == core.SEED == 20261203 and data.WARM_SHARE == 0.10
    for needle in ("`W=3`", "cap 300 s", "`K_BOUND` 3.2", "bound floor 0.03", "NOT-DECIDABLE limit 0.10", "`AA_BAND` 0.03", "10000 bootstrap", "filler gap gate of 15 ms",
                   "nDCG@10", "recall@100", "`relaxed`", "`strict`", "`bulk`", "`transactional`", "PLACEHOLDER", "UNVERIFIED", "## 12. Placeholders and unverified statements",
                   "aligned", "vendor idiom", "`cannot express`", "reciprocal rank fusion", "[^\\W_]+", "transactions of 1,000 passages", "pytrec_eval", "`stricter`"):
        assert needle in PREREG, needle
    assert (core.W_TIMED, core.CAP_S, core.K_BOUND, core.BOUND_MIN, core.BOUND_MAX, core.AA_BAND, core.BOOT, core.FILLER_GAP_MAX_S) == (3, 300, 3.2, 0.03, 0.10, 0.03, 10000, 0.015)
    assert data.TOKEN_RE.pattern == r"[^\W_]+" and tc.INGEST_CAP_S == 3600 and "3,600 s" in PREREG
    for c, row in tc.BY_ID.items():
        assert f"| {c} |" in PREREG or f"| {c} " in PREREG, c
    for key, d in data.DATASETS.items():
        if d["md5"]:
            assert d["md5"] in PREREG
    p = data.PROFILES["small"]
    for v in (p["per_decile"], p["per_class"], p["share_lt"]):
        assert str(v) in PREREG
    for needle in (f"{p['inserts']:,}", str(p["insert_batch"]), str(p["q9_ops"])):
        assert needle in PREREG, needle


def test_prereg_has_no_results_and_neutral_wording():
    assert not re.search(r"\d+(\.\d+)? ?(ms|percent faster|x faster|ops/s|qps)\b", PREREG.replace("15 ms", "").replace("10 percent of", "").replace("90 percent", ""))
    assert "—" not in PREREG and "–" not in PREREG and "ArcadeDB's gaps" not in PREREG
    for name in ("SQLite", "DuckDB", "Elasticsearch", "ArcadeDB", "ArangoDB", "MongoDB", "Neo4j", "CrateDB", "SurrealDB", "PostgreSQL"):
        assert name in PREREG, name
    for name in te.STUBS:
        assert name in te.STUBS and te.STUBS[name].STUB
    assert not re.search(r"pip install", PREREG + open(os.path.join(TX, "tx_cli.py")).read())


def test_unverified_items_are_listed_in_the_registration():
    tail = PREREG.split("## 12. Placeholders and unverified statements")[1].split("## 13.")[0]
    for needle in ("exact analyzer equivalence", "case folding", "SQLite 3.46.1", "STRICT_MODE false", "vendor's own guide"):
        assert needle in tail, needle


def test_run_script_parses():
    import subprocess
    assert subprocess.run(["bash", "-n", os.path.join(TX, "run_ab.sh")]).returncode == 0
