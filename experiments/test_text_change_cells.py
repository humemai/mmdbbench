"""T10 (change the text of a document) and T11 (delete a document) of the text search lane (mmdbbench#897): which backends are scheduled, the passages, and the check after the clock."""

import argparse
import json
import os
import re

import pytest

import test_text_search_lane as base
from test_text_search_lane import data, tc, te, text_search_cli

study = base.study  # the same tiny synthetic study as the lane's tests

KIT = os.path.join(base.HERE, "..", "research", "studies", "small-pass-20261227", "config.env")


def test_the_change_cells_are_those_of_the_backends_of_the_pass():
    with open(KIT, encoding="utf-8") as fh:
        pass_backends = re.search(r"^TX_BACKENDS=(\S+)", fh.read(), re.M).group(1).split(",")
    assert tc.CHANGE_BACKENDS == set(pass_backends) | {"humemdb_server"}  # the server class runs when named
    for b in sorted(tc.CHANGE_BACKENDS):
        cls = te.ENGINES[b]
        assert cls.update_one is not te.TextMixin.update_one and cls.delete_one is not te.TextMixin.delete_one, b
        assert [w for w in tc.write_classes(b) if w in tc.CHANGES] == ["T10", "T11"]
    other = {tc.split_workload(c["workload"])[0] for c in tc.cell_list(["mongodb_text"], "beir_nq_small")}
    assert "T09" in other and not other & set(tc.CHANGES)


def test_the_passages_are_loaded_ones_with_a_new_text_of_their_own(study):
    ds = base.ds_of(study, "nq")
    loaded = {i: f"{title}\n{text}" for _, i, title, text in data.iter_corpus(ds["corpus"])}
    docs = ds["change_docs"]
    assert len({d["id"] for d in docs}) == len(docs) == ds["profile_params"]["t09_ops"] + 8
    assert len({d["marker"] for d in docs} | {d["marker"] for d in ds["insert_docs"]}) == len(docs) + len(
        ds["insert_docs"]
    )
    for d in docs:
        assert d["old"] in data.tokenize(loaded[d["id"]]) and d["old"] not in data.tokenize(d["title"])
        assert d["old"] not in data.tokenize(d["text"]) and data.tokenize(d["text"])[-1] == d["marker"]


def test_words_that_stemming_could_merge_are_alike():
    for a, b in (
        ("run", "running"),
        ("Copy", "copies"),
        ("connect", "connected"),
        ("fly", "flying"),
        ("city", "cities"),
        ("die", "dying"),
    ):
        assert data.alike(a, b) and data.alike(b, a), (a, b)
    for a, b in (("a", "against"), ("an", "answer"), ("contest", "connected"), ("theme", "running")):
        assert not data.alike(a, b) and not data.alike(b, a), (a, b)


def test_a_replaced_text_keeps_no_word_like_the_old_one(tmp_path):
    corpus = tmp_path / "corpus.jsonl"
    texts = [f"running number{'abcdefgh'[k]} x_running run Runner stays" for k in range(8)]
    corpus.write_text(
        "".join(json.dumps({"_id": f"d{k}", "title": "", "text": t}) + "\n" for k, t in enumerate(texts)), "utf-8"
    )
    docs = data.change_docs(str(corpus), {"running": 1}, 2)
    assert [d["old"] for d in docs] == ["running"] * 2
    for d in docs:
        assert data.tokenize(d["text"])[1:3] == ["x", "stays"] and len(data.tokenize(d["text"])) == 4


def loaded_study(study, backend):
    """The study's arguments with a store of `backend` in both configurations."""
    a, _, work, _ = study
    for cfg in data.CONFIGS:
        args = argparse.Namespace(**dict(vars(a), backend=backend, config=cfg))
        if not os.path.exists(os.path.join(text_search_cli.store_of(work, "nq", backend, cfg), "load.json")):
            assert text_search_cli.cmd_load(args) == 0


def run(study, tmp_path, backend, cls, config, eng_class=None):
    ds = base.ds_of(study, "nq")
    eng = (eng_class or te.ENGINES[backend])(cpus="0", mem_gb=1, durability="bounded", config=config, dataset="nq")
    cell = {
        "backend": backend,
        "lane": tc.LANE_WRITE,
        "scale": data.DATASETS["nq"]["scale"],
        "workload": tc.workload_name(cls, config),
        "durability_class": "bounded",
    }
    rows = []
    store = text_search_cli.store_of(study[2], "nq", backend, config)
    run_dir = str(tmp_path / f"{backend}{cls}{config}")
    tc.execute(cell, eng, store, run_dir, base.all_forms(), ds, "0", lambda row, hard: rows.append(row))
    return rows[0]


@pytest.mark.parametrize("backend", ["sqlite", "humemdb"])
@pytest.mark.parametrize("config", data.CONFIGS)
def test_change_and_delete_are_answered(study, tmp_path, backend, config):
    pytest.importorskip("humemdb" if backend == "humemdb" else "sqlean")
    loaded_study(study, backend)
    ds = base.ds_of(study, "nq")
    for cls in tc.CHANGES:
        row = run(study, tmp_path, backend, cls, config)
        assert row["outcome"] == "answered", (cls, row.get("answer_note"), row.get("error"))
        assert row["ops"] > 0 and row["docs_changed"] == ds["profile_params"]["t09_ops"]
        assert row["median_ms"] > 0 and row["change_searchable"] == "at commit"
        eng = te.ENGINES[backend](cpus="0", mem_gb=1, config=config, dataset="nq")
        eng.open(text_search_cli.store_of(study[2], "nq", backend, config), str(tmp_path / ("q" + cls)), True)
        f = tc.qualify_class(eng, cls, ds, text_search_cli.classify(eng))
        eng.close()
        assert f["outcome"] == "answered", f


@pytest.mark.parametrize("cls", tc.CHANGES)
def test_a_change_that_no_search_shows_is_wrong(study, tmp_path, cls):
    class Deaf(te.TextSQLite):
        def update_one(self, doc):
            pass

        delete_one = update_one

    row = run(study, tmp_path, "sqlite", cls, "aligned", Deaf)
    assert row["outcome"] == "wrong" and "not shown by a search" in row["answer_note"]


def test_an_inserted_sqlite_document_has_its_key(study, tmp_path):
    eng = te.TextSQLite(cpus="0", mem_gb=1, config="aligned", dataset="nq")
    eng.open(text_search_cli.store_of(study[2], "nq", "sqlite", "aligned"), str(tmp_path / "k"), True)
    docs = base.ds_of(study, "nq")["insert_docs"]
    eng.insert_one(docs[0])
    eng.insert_batch(docs[1:3])
    n = eng.count()
    for d in docs[:3]:
        eng.delete_one(d)
    assert eng.count() == n - 3
    eng.close()
