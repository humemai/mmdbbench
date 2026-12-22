"""The MongoDB class of the document lanes (experiments/document_lanes/document_engine_mongodb.py), without a server.

No docker and no mongod here: a recording stand-in for the collection shows the command each workload sends (the filter, the update, the pipeline), and the settings read-back,
the registration, the durability words of design 6.6 and the pins are checked against the files. The container-backed run is `document_cli.py smoke --backends mongodb`.
"""

import os
import re
import sys

import pytest
from pymongo import WriteConcern

HERE = os.path.dirname(os.path.abspath(__file__))
DL = os.path.join(HERE, "document_lanes")
TL = os.path.join(HERE, "table_lanes")
for p_ in (HERE, DL, TL):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import bounded_class as bc  # noqa: E402
import document_cells as dc  # noqa: E402
import document_cli  # noqa: E402
import document_engines as de  # noqa: E402


def R(e, wl, *a):
    """One operation as the cell runs it: prepared arguments, the form, the answer normalised (document_cells.prepared, invoke, answer_of)."""
    return e.normalize(wl, getattr(e, wl.lower())(*e.prepare(wl, a)))


M = sys.modules["document_engine_mongodb"]


class Result:
    def __init__(self, n=0):
        self.deleted_count = n


class Cursor:
    def __init__(self, rows, log):
        self.rows, self.log = rows, log

    def sort(self, *a):
        self.log.append(("sort", a))
        return self

    def limit(self, n):
        self.log.append(("limit", (n,)))
        return self

    def __iter__(self):
        return iter(self.rows)


class Coll:
    """Records every call; `find` and `aggregate` answer with the rows it was given; insert_one adds `_id` to the dict like the driver does."""

    def __init__(self, rows=(), wc=None):
        self.log, self.rows = [], list(rows)
        self.write_concern = wc or WriteConcern(w=1, j=False)

    def find(self, *a, **kw):
        self.log.append(("find", a))
        return Cursor(self.rows, self.log)

    def find_one(self, *a, **kw):
        self.log.append(("find_one", a))
        return self.rows[0] if self.rows else None

    def aggregate(self, pipe, **kw):
        self.log.append(("aggregate", (pipe,)))
        return iter(self.rows)

    def insert_one(self, doc):
        doc["_id"] = "oid"
        self.log.append(("insert_one", (doc,)))

    def insert_many(self, docs, **kw):
        for d in docs:
            d["_id"] = "oid"
        self.log.append(("insert_many", (len(docs), kw)))

    def update_one(self, *a, **kw):
        self.log.append(("update_one", a + (kw,)))

    def replace_one(self, *a):
        self.log.append(("replace_one", a))

    def delete_many(self, f):
        self.log.append(("delete_many", (f,)))
        return Result(3)

    def delete_one(self, f):
        self.log.append(("delete_one", (f,)))
        return Result(1)


def engine(rows=(), **kw):
    e = M.DocMongoDB(**kw)
    e.coll = Coll(rows)
    return e


# ---------------------------------------------------------------- registration


def test_mongodb_is_a_registered_engine_and_no_longer_a_stub():
    assert "mongodb" in de.ENGINES and "mongodb" not in de.STUBS
    assert de.ENGINES["mongodb"] is M.DocMongoDB and document_cli.BACKENDS.count("mongodb") == 1
    assert M.DocMongoDB.klass == "served" and not getattr(M.DocMongoDB, "STUB", False)


def test_every_workload_has_a_form_and_none_is_a_scan():
    for wl in dc.OLTP_READ + dc.OLTP_WRITE + dc.OLAP:
        for form in dc.forms_of(M.DocMongoDB, wl):
            assert callable(getattr(M.DocMongoDB, form)), (wl, form)
    assert M.DocMongoDB.SCAN_CELLS == set() and M.DocMongoDB.FORMS == {}
    why = " ".join(w for _, _, _, w in M.INDEXES)
    for wl in ("D01", "D07a", "D08", "D09", "D10", "D11", "D13"):
        assert wl in why, wl


def test_the_check_cell_exists_for_mongodb_through_the_document_registry():
    assert M.DocMongoDB.has_check_cell() and M.DocMongoDB().durability_flag() is None
    classes = [c["durability_class"] for c in dc.cell_list(["mongodb"], "openalex_small") if c["workload"] == "D02"]
    assert classes == ["bounded", "strict"]
    assert not [c for c in dc.cell_list(["mongodb"], "openalex_large") if c["durability_class"] == "strict"]
    assert (
        dc.has_check_cell("sqlite", "openalex_small")
        and not dc.has_check_cell("duckdb", "openalex_small")
        and all(not dc.has_check_cell(n, "openalex_small") for n in de.STUBS)
    )


# ---------------------------------------------------------------- durability (design 6.6) and settings


def test_the_classes_are_the_words_of_design_6_6():
    row = bc.row_of("mongodb")
    assert M.DocMongoDB.DESIGN_ROW == "mongodb"
    assert (
        "`{w: 1, j: false}`" in row["bounded"]
        and f"`storage.journal.commitIntervalMs` {M.JOURNAL_INTERVAL_MS}" in row["bounded"]
        and "`w=1, j=true`" == row["strict"]
    )
    assert M.DocMongoDB.CLASS_SETTINGS["bounded"] == {
        "write_concern_w": 1,
        "write_concern_j": False,
        "journalCommitInterval": 100,
    }
    assert M.DocMongoDB.CLASS_SETTINGS["strict"] == {
        "write_concern_w": 1,
        "write_concern_j": True,
        "journalCommitInterval": 100,
    }
    assert M.DocMongoDB().durability == "bounded"
    assert WriteConcern(w=1, j=False).document == {"w": 1, "j": False} and WriteConcern(w=1, j=True).document == {
        "w": 1,
        "j": True,
    }


class Admin:
    def __init__(self, interval=100, cache_gb=1.5):
        self.interval, self.cache = interval, cache_gb

    def command(self, c, *a, **kw):
        if c == "serverStatus":
            return {
                "wiredTiger": {"cache": {"maximum bytes configured": int(self.cache * 2**30)}},
                "storageEngine": {"name": "wiredTiger"},
            }
        if c == "hello":
            return {"setName": "rs0"}
        return {"journalCommitInterval": self.interval}


class Client:
    def __init__(self, **kw):
        self.admin = Admin(**kw)


def opened(durability, j, **kw):
    e = M.DocMongoDB(mem_gb=4, durability=durability)
    e.cl, e.coll = Client(**kw), Coll(wc=WriteConcern(w=1, j=j))
    return e


def test_settings_are_read_back_from_the_server_and_the_handle():
    ok, bad = opened("bounded", False).settings_ok()
    assert ok and not bad
    got = opened("bounded", False).settings()
    assert (
        got["write_concern_w"] == 1
        and got["write_concern_j"] is False
        and got["journalCommitInterval"] == 100
        and got["wiredTigerCacheSizeGB"] == 1.5
    )
    f = opened("strict", True).durability_fields()
    assert f["durability_class"] == "strict" and f["durability_readback"] == {
        "write_concern_w": 1,
        "write_concern_j": True,
        "journalCommitInterval": 100,
    }
    assert (
        f["durability_design_row"] == "MongoDB" and f["durability_flag"] is None and f["loss_window_fits_1s"] == "yes"
    )


@pytest.mark.parametrize(
    "durability,j,kw,key",
    [
        ("bounded", True, {}, "write_concern_j"),
        ("strict", False, {}, "write_concern_j"),
        ("bounded", False, {"interval": 500}, "journalCommitInterval"),
        ("bounded", False, {"cache_gb": 3.0}, "wiredTigerCacheSizeGB"),
    ],
)
def test_a_setting_that_differs_from_the_class_is_not_ok(durability, j, kw, key):
    ok, bad = opened(durability, j, **kw).settings_ok()
    assert not ok and key in bad


def test_the_cache_is_the_vendors_proportion_of_the_budget():
    assert [M.cache_gb(g) for g in (1, 2, 4, 6, 24, 48)] == [0.25, 0.5, 1.5, 2.5, 11.5, 23.5]
    assert M.DocMongoDB(mem_gb=24).expected_settings()["wiredTigerCacheSizeGB"] == 11.5
    flags = M.DocMongoDB(mem_gb=4).server_flags()
    assert (
        flags[flags.index("--wiredTigerCacheSizeGB") + 1] == "1.5"
        and flags[flags.index("--journalCommitInterval") + 1] == "100"
    )
    assert flags[flags.index("--oplogSize") + 1] == "1024" and flags[flags.index("--replSet") + 1] == "rs0"


def test_the_load_streams_into_mongoimport_with_a_worker_per_core():
    assert M.cpu_count("0-5") == 6 and M.cpu_count("12-15") == 4 and M.cpu_count("0-1,8") == 3 and M.cpu_count("3") == 1
    assert M.import_workers("0-5") == 6 and M.import_workers("0-23") == M.MAX_IMPORT_WORKERS
    a = M.mongoimport_args("c", 4)
    assert (
        a[:5] == ["docker", "exec", "-i", "c", "mongoimport"]
        and a[a.index("--numInsertionWorkers") + 1] == "4"
        and a[a.index("--writeConcern") + 1] == "{w: 1, j: false}"
    )
    assert M.MONGO_IMAGE.startswith("mongo@sha256:d1abe5d5") and len(M.MONGO_IMAGE.split(":")[-1]) == 64


def test_errors_that_mean_cannot_express():
    class E(Exception):
        def __init__(self, code):
            self.code = code

    e = M.DocMongoDB()
    assert (
        e.is_syntax_error(E(9))
        and e.is_syntax_error(E(40324))
        and not e.is_syntax_error(E(28))
        and not e.is_syntax_error(ValueError("x"))
    )


# ---------------------------------------------------------------- the command each workload sends


def calls(e):
    return e.coll.log


def test_reads_send_the_native_forms():
    e = engine([{"id": "a"}, {"id": "b"}])
    assert R(e, "D01", "K") == {"id": "a"} and calls(e)[-1] == ("find_one", ({"id": "K"}, {"_id": 0}))
    e = engine([{"id": "a"}])
    assert R(e, "D08", "article", 2020) == ["a"]
    assert (
        calls(e)[0] == ("find", ({"type": "article", "publication_year": 2020}, {"_id": 0, "id": 1}))
        and ("sort", ([("cited_by_count", -1), ("id", 1)],)) in calls(e)
        and ("limit", (20,)) in calls(e)
    )
    e = engine([{"id": "a"}])
    assert (
        R(e, "D09", 5, 9) == ["a"]
        and calls(e)[0][1][0] == {"cited_by_count": {"$gte": 5, "$lt": 9}}
        and ("sort", ("id", 1)) in calls(e)
        and ("limit", (100,)) in calls(e)
    )
    e = engine([{"id": "a"}])
    assert R(e, "D11", "T") == ["a"] and calls(e)[0][1][0] == {"topics.id": "T"}
    e = engine([{"id": "a"}])
    assert R(e, "D13", "https://doi.org/10.1016/") == ["a"] and calls(e)[0][1][0] == {
        "ids.doi": {"$regex": r"^https://doi\.org/10\.1016/"}
    }


def test_d10_asks_for_the_flat_shape_with_a_project_stage():
    e = engine([{"id": "a", "oa_status": "gold", "cited_by_count": 4}])
    assert R(e, "D10", "gold", 2015) == [{"id": "a", "oa_status": "gold", "cited_by_count": 4}]
    pipe = calls(e)[0][1][0]
    assert (
        pipe[0] == {"$match": {"open_access.oa_status": "gold", "publication_year": {"$gte": 2015}}}
        and pipe[1] == {"$sort": {"id": 1}}
        and pipe[2] == {"$limit": 100}
    )
    assert pipe[3]["$project"]["oa_status"] == "$open_access.oa_status"


def test_d12_groups_by_type_and_returns_python_numbers():
    e = engine([{"_id": "article", "count": 3, "sum": 10, "avg": 10 / 3}])
    assert R(
        e,
        "D12",
    ) == [{"type": "article", "count": 3, "sum": 10, "avg": 10 / 3}]
    g = calls(e)[0][1][0][0]["$group"]
    assert g["_id"] == "$type" and g["sum"] == {"$sum": "$cited_by_count"} and g["avg"] == {"$avg": "$cited_by_count"}


def test_writes_send_the_native_forms():
    e = engine()
    R(e, "D04a", "K", "gold", 7)
    R(e, "D04b", "K", 2, True)
    R(e, "D05", "K", {"id": "w"})
    R(e, "D06", "K", 9, "article")
    assert calls(e) == [
        ("update_one", ({"id": "K"}, {"$set": {"open_access.oa_status": "gold", "cited_by_count": 7}}, {})),
        ("update_one", ({"id": "K"}, {"$set": {"authorships.2.is_corresponding": True}}, {})),
        ("update_one", ({"id": "K"}, {"$push": {"keywords": {"id": "w"}}, "$inc": {"cited_by_count": 1}}, {})),
        ("update_one", ({"id": "K"}, {"$set": {"cited_by_count": 9, "type": "article"}}, {"upsert": True})),
    ]
    assert R(e, "D07a", 2020, "article", 5) == 3 and calls(e)[-1] == (
        "delete_many",
        ({"publication_year": 2020, "type": "article", "cited_by_count": {"$gte": 5}},),
    )
    assert R(e, "D07b", "K") == 1 and calls(e)[-1] == ("delete_one", ({"id": "K"},))
    e.replace_doc("K", {"id": "K", "title": "t"})
    assert calls(e)[-1] == ("replace_one", ({"id": "K"}, {"id": "K", "title": "t"}))


def test_an_insert_never_changes_the_operation_it_was_given():
    """The driver adds `_id` to the dict an insert is given; the harness reads the same dict back to check the state, so the form hands over a copy."""
    e = engine()
    doc = {"id": "W1", "title": "t"}
    R(e, "D02", doc)
    assert doc == {"id": "W1", "title": "t"} and calls(e)[0][1][0]["_id"] == "oid"
    docs = [{"id": "W2"}, {"id": "W3"}]
    R(e, "D03", docs)
    assert docs == [{"id": "W2"}, {"id": "W3"}] and calls(e)[1] == ("insert_many", (2, {"ordered": False}))


# ---------------------------------------------------------------- the documents and the pins


def read(*parts):
    return open(os.path.join(HERE, *parts), encoding="utf-8").read()


def test_the_client_is_pinned_where_the_harness_lists_its_packages():
    pin = re.search(r"pymongo==(\d+\.\d+\.\d+)", read("document_lanes", "run_ab.sh")).group(1)
    for text in (read("..", "docs", "reproduce-next.md"), read("COMPARATORS.md")):
        assert f"pymongo=={pin}" in text
    assert "pymongo" in read("..", ".github", "workflows", "test-experiments.yml")


def test_the_choices_are_written_down_in_comparators_and_in_the_class():
    comp = read("COMPARATORS.md")
    sec = comp[comp.index("## MongoDB in the document lanes") :]
    sec = sec[: sec.index("\n## ", 4)]
    for token in (
        "mongoimport",
        "{w: 1, j: false}",
        "{w: 1, j: true}",
        "commitIntervalMs",
        "wiredTigerCacheSizeGB",
        "single-node replica set",
        "d1abe5d5",
        "(topics.id, id)",
    ):
        assert token in sec, token
    assert "Durability" in M.__doc__ and "mongoimport" in M.__doc__ and "bounded" in M.__doc__ and "strict" in M.__doc__
    assert chr(0x2014) not in sec
