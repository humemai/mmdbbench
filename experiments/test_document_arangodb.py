"""The ArangoDB class of the document lanes (experiments/document_lanes/document_engine_arangodb.py), without a container and without python-arango:
the key of a work, the settings of the two classes against design 6.6, the registration, the cells it adds, and the forms against a fake collection.
The container-backed run is `document_cli.py smoke --backends arangodb` (stated in the pull request), not CI."""

import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
DL = os.path.join(HERE, "document_lanes")
for p_ in (HERE, DL, os.path.join(HERE, "table_lanes")):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import bounded_class as bc  # noqa: E402
import document_cells as dc  # noqa: E402
import document_engine_arangodb as da  # noqa: E402
import document_engines as de  # noqa: E402


def R(e, wl, *a):
    """One operation as the cell runs it: prepared arguments, the form, the answer normalised (document_cells.prepared, invoke, answer_of)."""
    return e.normalize(wl, getattr(e, wl.lower())(*e.prepare(wl, a)))


def test_key_of_openalex_ids_and_injective_escape():
    assert da.key_of("https://openalex.org/W2741809807") == "W2741809807"
    ids = [
        "https://openalex.org/W1",
        "W1",
        "https://openalex.org/",
        "x:y",
        "a/b",
        "a:b",
        "a:3a;",
        "https://example.org/W1",
        "é",
        "https://openalex.org/W1/2",
    ]
    keys = [da.key_of(i) for i in ids]
    assert len(set(keys)) == len(ids)
    for k in keys:
        assert (
            "/" not in k
            and len(k.encode()) <= 254
            and all(c.isascii() and (c.isalnum() or c in "_-:.@()+,=;$!*'%") for c in k)
        )
    assert da.key_of("https://openalex.org/W1") != da.key_of("x:https:3a;:2f;:2f;openalex.org:2f;W1")


def test_cpu_count():
    assert [da.cpu_count(s) for s in ("12-15", "0,2-3", "5", "0-11")] == [4, 3, 1, 12]


def test_registered_with_the_settings_of_design_6_6():
    assert (
        de.ENGINES["arangodb"] is da.DocArango
        and "arangodb" not in de.STUBS
        and not getattr(da.DocArango, "STUB", False)
    )
    assert da.DocArango.klass == "served" and da.DocArango().durability == "bounded"
    assert da.DocArango.DESIGN_ROW == "arangodb" and bc.row_of("arangodb")["flag"] == "none"
    assert da.DocArango().expected_settings() == {"waitForSync": False, "rocksdb.sync-interval": 100}
    assert da.DocArango(durability="strict").expected_settings() == {"waitForSync": True, "rocksdb.sync-interval": 100}
    assert (
        "`waitForSync=false`" in bc.row_of("arangodb")["bounded"]
        and bc.row_of("arangodb")["strict"] == "`waitForSync=true`"
    )
    assert da.DocArango.has_check_cell()


def test_the_check_cell_d02_strict_exists_for_arangodb_small_only():
    cs = dc.cell_list(["arangodb"], "openalex_small")
    assert [c["durability_class"] for c in cs if c["workload"] == "D02"] == ["bounded", "strict"]
    assert len(cs) == 52  # 14 of them also run with 2 and with 4 clients (#1065)
    assert not [c for c in dc.cell_list(["arangodb"], "openalex_large") if c["durability_class"] == "strict"]
    assert all(not dc.has_check_cell(n, "openalex_small") for n in de.STUBS)  # a stub has none


def test_every_workload_has_a_form_method():
    e = da.DocArango()
    for wl in dc.OLTP_READ + dc.OLAP + dc.OLTP_WRITE:
        for f in dc.forms_of(e, wl):
            assert callable(getattr(e, f)), (wl, f)


def test_is_syntax_error_reads_the_server_error_number():
    e = da.DocArango()
    assert e.is_syntax_error(type("E", (Exception,), {"error_code": 1501})()) and not e.is_syntax_error(
        type("E", (Exception,), {"error_code": 1200})()
    )
    assert not e.is_syntax_error(ValueError("x"))


class FakeCol:
    def __init__(self):
        self.docs, self.calls = {}, []

    def get(self, key):
        d = self.docs.get(key)
        return dict(d, _id="works/" + key, _rev="r") if d else None

    def insert(self, doc, **kw):
        self.calls.append(("insert", doc["_key"], kw))
        self.docs[doc["_key"]] = dict(doc)

    def insert_many(self, docs, **kw):
        self.calls.append(("insert_many", len(docs), kw))
        return [{"_key": d["_key"]} if d["id"] != "bad" else RuntimeError("unique constraint violated") for d in docs]

    def update(self, doc, **kw):
        self.calls.append(("update", doc, kw))

    def delete(self, key, **kw):
        self.calls.append(("delete", key, kw))
        return self.docs.pop(key, None) is not None

    def count(self):
        return len(self.docs)


def engine_with(col):
    e = da.DocArango()
    e.col = col
    return e


def test_d01_returns_the_work_without_the_engines_bookkeeping():
    col = FakeCol()
    col.docs["W1"] = {"_key": "W1", "id": "https://openalex.org/W1", "type": "book"}
    e = engine_with(col)
    assert (
        R(e, "D01", "https://openalex.org/W1") == {"id": "https://openalex.org/W1", "type": "book"}
        and R(e, "D01", "https://openalex.org/W9") is None
    )


def test_writes_use_the_derived_key_and_the_document_api_forms():
    col = FakeCol()
    e = engine_with(col)
    R(e, "D02", {"id": "https://openalex.org/W5", "type": "book"})
    assert col.docs["W5"]["id"] == "https://openalex.org/W5" and col.calls[-1][2] == {"silent": True}
    R(e, "D04a", "https://openalex.org/W5", "gold", 7)
    kind, doc, kw = col.calls[-1]
    assert (
        kind == "update"
        and doc == {"_key": "W5", "open_access": {"oa_status": "gold"}, "cited_by_count": 7}
        and kw["merge"] is True
    )
    R(e, "D06", "https://openalex.org/W6", 3, "article")
    assert (
        col.docs["W6"] == {"_key": "W6", "id": "https://openalex.org/W6", "cited_by_count": 3, "type": "article"}
        and col.calls[-1][2]["overwrite_mode"] == "update"
    )
    assert R(e, "D07b", "https://openalex.org/W6") == 1 and R(e, "D07b", "https://openalex.org/W6") == 0
    assert col.calls[-1][2]["ignore_missing"] is True


def test_a_batch_error_is_raised_not_swallowed():
    e = engine_with(FakeCol())
    R(e, "D03", [{"id": "https://openalex.org/W1"}, {"id": "https://openalex.org/W2"}])
    with pytest.raises(RuntimeError, match="unique"):
        R(e, "D03", [{"id": "https://openalex.org/W1"}, {"id": "bad"}])


def test_queries_are_bound_not_formatted_and_sort_by_id():
    e = da.DocArango()
    seen = []
    e.aql = lambda q, **b: seen.append((q, b)) or []
    (
        R(e, "D08", "book", 2018),
        R(e, "D09", 1, 5),
        R(e, "D10", "gold", 2000),
        R(e, "D11", "T1"),
        R(e, "D13", "https://doi.org/10.1016/"),
        R(e, "D07a", 2018, "book", 3),
    )
    for q, b in seen:
        assert "@" in q and all(v not in q for v in b.values() if isinstance(v, str)), q
    assert (
        "SORT d.cited_by_count DESC, d.id LIMIT 20" in seen[0][0]
        and "d.topics[*].id" in seen[3][0]
        and "LIKE(d.ids.doi, @p)" in seen[4][0]
        and seen[4][1]["p"] == "https://doi.org/10.1016/%"
    )


def test_present_ids_chunks_and_maps_to_keys():
    e = da.DocArango()
    seen = []
    e.aql = lambda q, **b: seen.append(b["keys"]) or ["x"]
    out = e.present_ids([f"https://openalex.org/W{i}" for i in range(da.IDS_CHUNK + 1)])
    assert [len(k) for k in seen] == [da.IDS_CHUNK, 1] and seen[0][0] == "W0" and len(out) == 2


def test_memory_pools_must_fit_the_budget():
    e = da.DocArango(mem_gb=4)
    ok = {
        "waitForSync": False,
        "rocksdb.sync-interval": 100,
        "rocksdb.block-cache-size": 644245094,
        "rocksdb.total-write-buffer-size": 858993459,
        "cache.size": 536870912,
    }
    e.settings = lambda: ok
    assert e.settings_ok() == (True, {})
    e.settings = lambda: dict(
        ok, **{"rocksdb.block-cache-size": 9132503040}
    )  # what the server reads from the host when the override did not take
    good, bad = e.settings_ok()
    assert not good and "memory pools" in bad
    e.settings = lambda: dict(ok, waitForSync=True)
    assert "waitForSync" in e.settings_ok()[1]


def test_the_class_says_what_it_chose():
    doc = da.__doc__
    for token in (
        "waitForSync=false",
        "rocksdb.sync-interval",
        "ARANGODB_OVERRIDE_DETECTED_TOTAL_MEMORY",
        "POST /_api/import",
        "persistent",
        "topics[*].id",
        "anchored `LIKE`",
        "check cell",
        "waitForSync=true",
        "python-arango==8.4.0",
        "one engine among the peers",
    ):
        assert token in doc, token
    assert "—" not in doc


@pytest.mark.parametrize("form,args", [("d04b_rewrite", (0, True)), ("d05_rewrite", ({"id": "k"},))])
def test_a_rewrite_reads_and_writes_in_one_stream_transaction(form, args):
    col = FakeCol()
    col.docs["W1"] = {"_key": "W1", "authorships": [{}], "keywords": []}
    ended = []

    class Txn:
        def collection(self, name):
            return col

        def commit_transaction(self):
            ended.append("commit")

        def abort_transaction(self):
            ended.append("abort")

    e = engine_with(None)  # the engine's own handle is not used: the read and the write go through the transaction
    e.db = type("Db", (), {"begin_transaction": lambda self, write: Txn()})()
    getattr(e, form)("W1", *args)
    assert col.calls[-1][0] == "update" and ended == ["commit"]
    with pytest.raises((TypeError, AttributeError)):  # no such work
        getattr(e, form)("W9", *args)
    assert ended == ["commit", "abort"]


def test_a_failed_abort_keeps_the_first_error():
    class Txn:
        def collection(self, name):
            return FakeCol()

        def commit_transaction(self):
            raise TimeoutError("no reply to the commit")

        def abort_transaction(self):
            raise RuntimeError("transaction not found")

    e = engine_with(None)
    e.db = type("Db", (), {"begin_transaction": lambda self, write: Txn()})()
    with pytest.raises(TimeoutError) as err, e._txn():
        pass
    assert "transaction not found" in err.value.__notes__[0]
