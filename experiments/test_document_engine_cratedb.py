"""The CrateDB class of the document lanes, without a server and without the `crate` package (the statements are plain data and the class is run against a recording
fake cursor). The container-backed run is the smoke (`document_cli.py smoke --backends cratedb`), done by hand and by the lane's own kit."""

import os
import re
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
DL = os.path.join(HERE, "document_lanes")
for p_ in (DL, os.path.join(HERE, "table_lanes"), HERE):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import bounded_class as bc  # noqa: E402
import document_cells as dc  # noqa: E402
import document_data as data  # noqa: E402
import document_engines as de  # noqa: E402
import document_engine_cratedb as dcr  # noqa: E402

TEXT = lambda *p: open(os.path.join(HERE, *p), encoding="utf-8").read()  # noqa: E731


class FakeCursor:
    """Records (statement, parameters); answers the rows the test queues for a statement that starts with a given text."""

    def __init__(self, answers=None, rowcount=0, fail=None):
        self.calls, self.answers, self.rowcount, self.fail, self.rows = [], answers or {}, rowcount, fail or {}, []

    def execute(self, stmt, params=None):
        self.calls.append((stmt, params))
        for start, exc in self.fail.items():
            if stmt.startswith(start):
                raise exc
        self.rows = next((v for k, v in self.answers.items() if stmt.startswith(k)), [])

    def executemany(self, stmt, rows):
        self.calls.append((stmt, list(rows)))
        v = self.answers.get("bulk")
        return v if v is not None else [{"rowcount": 1} for _ in rows]

    def fetchall(self):
        return self.rows


def eng(**kw):
    e = dcr.DocCrateDB(cpus="0-3", mem_gb=4)
    e.cur = FakeCursor(**kw)
    return e


# ---------------------------------------------------------------- registration


def test_registered_as_a_real_engine_not_a_stub():
    assert de.ENGINES["cratedb"] is dcr.DocCrateDB and "cratedb" not in de.STUBS
    assert dcr.DocCrateDB.klass == "served" and not getattr(dcr.DocCrateDB, "STUB", False)


def test_the_check_cell_and_the_settings_of_6_6():
    cs = dc.cell_list(["cratedb"], "openalex_small")
    assert {c["durability_class"] for c in cs} == {"-", "bounded", "strict"}
    assert [c["workload"] for c in cs if c["durability_class"] == "strict"] == ["D02"]
    assert not [c for c in dc.cell_list(["cratedb"], "openalex_large") if c["durability_class"] == "strict"]
    b, s = dcr.DocCrateDB(), dcr.DocCrateDB(durability="strict")
    b.layout = s.layout = {"number_of_shards": 6, "number_of_replicas": 0}
    assert (
        b.durability == "bounded"
        and b.expected_settings()["translog.durability"] == "ASYNC"
        and b.expected_settings()["translog.sync_interval_ms"] == 1000
    )
    assert (
        s.expected_settings()["translog.durability"] == "REQUEST"
        and "translog.sync_interval_ms" not in s.expected_settings()
    )
    row = bc.row_of("cratedb")
    assert (
        "translog.durability='ASYNC'" in row["bounded"]
        and "translog.sync_interval='1s'" in row["bounded"]
        and "REQUEST" in row["strict"]
    )
    assert dcr.DocCrateDB.has_check_cell() and dcr.DocCrateDB.durability_flag(b) is None


def test_every_workload_has_a_form_and_no_cell_is_a_scan():
    e = dcr.DocCrateDB()
    assert not e.SCAN_CELLS
    for wl in dc.OLTP_READ + dc.OLTP_WRITE + dc.OLAP:
        for f in dc.forms_of(e, wl):
            assert hasattr(e, f), (wl, f)
    assert dc.forms_of(e, "D04b") == ["d04b", "d04b_rewrite"]


def test_the_image_is_the_pin_of_the_other_lanes():
    audit = TEXT("durability_audit", "engines.py")
    digest = re.search(r"crate@sha256:([0-9a-f]{64})", audit).group(1)
    assert dcr.CRATE_IMAGE.endswith("@sha256:" + digest) or os.environ.get("DOCLANES_CRATE_IMAGE")
    assert f"sha256:{digest[:8]}" in TEXT("COMPARATORS.md")


def test_the_heap_is_the_vendors_rule_and_the_shards_follow_the_cpus():
    assert [dcr.heap_of(g) for g in (4, 16, 64)] == ["1g", "4g", "16g"] and dcr.heap_mib("1g") == 1024
    assert [dcr.cpu_count(s) for s in ("0-3", "12-15", "0,2,4-5", "7")] == [4, 4, 4, 1]
    assert "CLUSTERED INTO 4 SHARDS" in dcr.DDL.format(shards=4, sync="1s") and "number_of_replicas = 0" in dcr.DDL


# ---------------------------------------------------------------- the table and the statements


def test_the_table_declares_the_queried_columns_and_ignores_the_rest():
    ddl = dcr.DDL
    assert (
        "id TEXT PRIMARY KEY" in ddl
        and "doc OBJECT(IGNORED)" in ddl
        and "abstract_inverted_index OBJECT(IGNORED)," in ddl
    )
    for col in (
        "type TEXT",
        "publication_year INTEGER",
        "cited_by_count BIGINT",
        "ids OBJECT(IGNORED) AS (doi TEXT)",
        "open_access OBJECT(IGNORED) AS (oa_status TEXT)",
        "topics ARRAY(OBJECT(DYNAMIC) AS (id TEXT))",
    ):
        assert col in ddl, col
    assert "'ASYNC'" in ddl and "'{sync}'" in ddl


def test_the_read_statements_use_the_declared_columns_a_total_order_and_the_limit_of_the_query():
    assert (
        "ORDER BY doc['cited_by_count'] DESC NULLS LAST, id LIMIT 20" in dcr.D08_SQL
        and "doc['type'] = ?" in dcr.D08_SQL
        and "doc['publication_year'] = ?" in dcr.D08_SQL
    )
    assert "doc['cited_by_count'] >= ? AND doc['cited_by_count'] < ?" in dcr.D09_SQL and dcr.D09_SQL.endswith(
        "ORDER BY id LIMIT 100"
    )
    assert (
        "doc['open_access']['oa_status'] = ?" in dcr.D10_SQL
        and "doc['publication_year'] >= ?" in dcr.D10_SQL
        and dcr.D10_SQL.endswith("LIMIT 100")
    )
    assert "? = ANY(doc['topics']['id'])" in dcr.D11_SQL and dcr.D11_SQL.endswith("LIMIT 100")
    assert (
        "GROUP BY doc['type']" in dcr.D12_SQL
        and "count(*)" in dcr.D12_SQL
        and "sum(doc['cited_by_count'])" in dcr.D12_SQL
        and "avg(doc['cited_by_count'])" in dcr.D12_SQL
    )
    assert "doc['ids']['doi'] LIKE ?" in dcr.D13_SQL and dcr.D13_SQL.endswith("LIMIT 100")
    assert [20, 100, 100, 100, 100] == [data.LIMITS[k] for k in ("D08", "D09", "D10", "D11", "D13")]


def test_a_like_pattern_escapes_its_own_characters_and_ends_in_a_wildcard():
    assert dcr.like_prefix("https://doi.org/10.1016/") == "https://doi.org/10.1016/%"
    assert dcr.like_prefix("a_b%c\\d") == "a\\_b\\%c\\\\d%"


def test_the_array_element_update_is_one_statement_with_a_one_based_position():
    s = dcr.d04b_sql(0)
    assert (
        "array_set(doc['authorships'], 1, concat(doc['authorships'][1], {is_corresponding = ?}))" in s
        and s.endswith("WHERE id = ?")
    )
    assert "[3]" in dcr.d04b_sql(2) and "?" not in dcr.d04b_sql(2).replace(
        "= ?", ""
    )  # the position is written in, the value and the key are parameters


def test_the_inverted_index_is_a_column_of_its_own_and_the_work_is_joined_on_a_read():
    d = {"id": "W1", "title": "t", "abstract_inverted_index": {"7": [1], "word": [2]}}
    assert (
        dcr.split_doc(d) == ({"id": "W1", "title": "t"}, {"7": [1], "word": [2]}) and "abstract_inverted_index" in d
    )  # the input is not changed
    assert dcr.split_doc({"id": "W2"}) == ({"id": "W2"}, None)
    assert dcr.join_doc(*dcr.split_doc(d)) == d and data.equal(
        dcr.join_doc({"id": "W2"}, None), {"id": "W2", "abstract_inverted_index": None}
    )
    assert dcr.join_doc(None, None) is None
    assert eng(answers={"SELECT doc": [[{"id": "W1"}, {"7": [1]}]]}).d01("W1") == {
        "id": "W1",
        "abstract_inverted_index": {"7": [1]},
    }


def test_reads_and_writes_use_the_native_forms():
    e = eng(
        answers={
            "SELECT doc, ": [[{"id": "W1"}, None]],
            "SELECT id": [["W1"], ["W2"]],
            "SELECT doc['type']": [["article", 4, 10, 2.5]],
        },
        rowcount=12,
    )
    assert e.d01("W1") == {"id": "W1"}
    e.d02({"id": "W2", "x": 1})
    e.d04a("W3", "gold", 7)
    e.d04b("W4", 0, 1)
    e.d05("W5", {"id": "k"})
    e.d06("W6", 3, "article")
    assert e.d07a(2020, "article", 5) == 12 and e.d07b("W7") == 12
    e.d03([{"id": "A"}, {"id": "B"}])
    calls = e.cur.calls
    assert calls[1] == (dcr.INSERT_SQL, ["W2", {"id": "W2", "x": 1}, None])
    assert calls[2] == (
        "UPDATE works SET doc['open_access']['oa_status'] = ?, doc['cited_by_count'] = ? WHERE id = ?",
        ["gold", 7, "W3"],
    )  # sub-columns: siblings are kept
    assert calls[3][1] == [True, "W4"] and "array_set" in calls[3][0]
    assert (
        calls[4] == (dcr.D05_SQL, [{"id": "k"}, "W5"])
        and "array_append" in dcr.D05_SQL
        and "cited_by_count" in dcr.D05_SQL
    )
    assert (
        calls[5] == (dcr.D06_SQL, ["W6", {"id": "W6", "cited_by_count": 3, "type": "article"}, 3, "article"])
        and "ON CONFLICT (id) DO UPDATE" in dcr.D06_SQL
    )
    assert calls[6][1] == [2020, "article", 5] and calls[7] == ("DELETE FROM works WHERE id = ?", ["W7"])
    assert calls[8] == (dcr.INSERT_SQL, [("A", {"id": "A"}, None), ("B", {"id": "B"}, None)])
    assert not [c for c in calls if "REFRESH" in c[0]]  # no timed write asks for a refresh


def test_the_read_shapes_are_the_oracles():
    e = eng(
        answers={
            "SELECT id, doc['open_access']": [["W1", "gold", 3], ["W2", "gold", None]],
            "SELECT doc['type']": [["article", 4, 10, 2.5]],
            "SELECT id": [["W1"], ["W2"]],
        }
    )
    assert e.d10("gold", 2019) == [
        {"id": "W1", "oa_status": "gold", "cited_by_count": 3},
        {"id": "W2", "oa_status": "gold", "cited_by_count": None},
    ]
    assert data.equal(e.d12(), [{"type": "article", "count": 4, "sum": 10, "avg": 2.5}])
    assert e.d08("article", 2020) == ["W1", "W2"] and e.d13("https://doi.org/10.1/")
    assert e.cur.calls[-1][1] == ["https://doi.org/10.1/%"]


def test_replace_writes_both_columns():
    e = eng()
    e.replace_doc("W1", {"id": "W1", "abstract_inverted_index": {"a": [1]}})
    assert e.cur.calls[-1] == (
        "UPDATE works SET doc = ?, abstract_inverted_index = ? WHERE id = ?",
        [{"id": "W1"}, {"a": [1]}, "W1"],
    )


def test_a_missing_work_is_none():
    assert eng().d01("W1") is None


def test_the_rewrite_form_changes_the_element_and_writes_the_array_back():
    e = eng(answers={"SELECT doc": [[{"id": "W1", "authorships": [{"a": 1}, {"a": 2}]}, None]]})
    e.d04b_rewrite("W1", 1, True)
    stmt, params = e.cur.calls[-1]
    assert stmt == "UPDATE works SET doc['authorships'] = ? WHERE id = ?" and params == [
        [{"a": 1}, {"a": 2, "is_corresponding": True}],
        "W1",
    ]


def test_a_rejected_bulk_item_is_an_error_not_a_pass():
    ok = [{"rowcount": 1}, {"rowcount": 1}]
    dcr.check_bulk(ok, 2, "t")
    bad = [
        {"rowcount": 1},
        {
            "rowcount": -2,
            "error": {"code": 4000, "message": "SQLParseException[Column x already exists with type undefined]"},
        },
    ]
    with pytest.raises(RuntimeError, match="already exists"):
        dcr.check_bulk(bad, 2, "t")
    with pytest.raises(RuntimeError, match="1 results for 2"):
        dcr.check_bulk([{"rowcount": 1}], 2, "t")
    with pytest.raises(RuntimeError, match="rejected"):
        eng(answers={"bulk": bad}).d03([{"id": "A"}, {"id": "B"}])


def test_checks_refresh_before_a_count_or_a_scan_outside_the_clock():
    e = eng(answers={"SELECT id": [["W1"]], "SELECT count": [[5]]})
    assert e.present_ids(["W1", "W2"]) == ["W1"] and e.cur.calls[0][0] == "REFRESH TABLE works"
    assert e.count() == 5 and [c[0] for c in e.cur.calls][-2:] == ["REFRESH TABLE works", "SELECT count(*) FROM works"]


def test_the_settings_are_read_back_and_compared_with_the_class():
    rows = {
        "SELECT settings['translog']": [["ASYNC", 1000, 4, "0", 1000, "strict"]],
        "SELECT heap['max']": [[1073741824, 4]],
    }
    e = eng(answers=rows)
    e.layout = {"number_of_shards": 4, "number_of_replicas": 0}
    got = e.settings()
    assert (
        got["translog.durability"] == "ASYNC"
        and got["translog.sync_interval_ms"] == 1000
        and got["heap_max_mib"] == 1024
        and got["processors"] == 4
    )
    assert e.settings_ok() == (True, {})
    rows["SELECT settings['translog']"] = [["REQUEST", 1000, 4, "0", 1000, "strict"]]
    ok, bad = e.settings_ok()
    assert not ok and bad == {"translog.durability": ("REQUEST", "ASYNC")}


def test_an_unparsable_statement_is_cannot_express_and_a_rejected_value_is_an_error():
    e = dcr.DocCrateDB()
    assert e.is_syntax_error(Exception("ParsingException[line 1:1: extraneous input 'ROLLBACK']"))
    assert e.is_syntax_error(Exception("UnsupportedFunctionException[Unknown function: x()]"))
    assert not e.is_syntax_error(Exception("SQLParseException_NOT[x]")) and not e.is_syntax_error(
        Exception("DuplicateKeyException[A document with the same primary key exists]")
    )


def test_capabilities_say_what_the_engine_is():
    ok = dict(answers={"SELECT DISTINCT": [["gold"]]})
    e = eng(**ok, fail={"ROLLBACK": Exception("ParsingException[line 1:1: extraneous input 'ROLLBACK']")})
    with pytest.raises(NotImplementedError, match="no multi-statement transaction"):
        e.cap_txn_rollback({})
    assert "DISTINCT" in e.cap_nested_distinct({})
    e = eng(
        **ok,
        fail={
            "ROLLBACK": Exception("ParsingException[x]"),
            "CREATE TABLE ttl_probe": Exception(
                'SQLParseException[Invalid property "ttl" passed to ALTER or CREATE TABLE]'
            ),
        },
    )
    caps = dc.capability_rows(e, {"id": "W1", "title": "t"})
    assert (
        caps["txn_rollback"]["status"] == "cannot"
        and caps["time_to_live"]["status"] == "cannot"
        and '"ttl"' in caps["time_to_live"]["error"]
    )
    assert caps["text_search"]["status"] == "cannot" and "text lane" in caps["text_search"]["error"]
    assert e.cur.calls[-1][0] == "DROP TABLE IF EXISTS ttl_probe"  # the probe table is dropped on every path
    assert eng(answers={"SELECT count": [[1]]}).cap_join_like({"id": "W1"}).startswith("SELECT count(*)")


def test_the_class_docstring_and_the_comparators_page_name_the_settings():
    doc = dcr.__doc__
    for w in (
        "translog.durability=ASYNC",
        "translog.sync_interval=1s",
        "translog.durability=REQUEST",
        "bulk_args",
        "OBJECT(IGNORED)",
        "REFRESH TABLE",
        "COPY FROM",
    ):
        assert w in doc, w
    page = TEXT("COMPARATORS.md")
    section = page.split("\n## CrateDB in the document lanes")[1]
    assert (
        "translog.durability = 'ASYNC'" in section
        and "translog.durability = 'REQUEST'" in section
        and "crate==2.4.0" in section
        and "\u2014" not in section
    )
    assert "crate==2.4.0" in TEXT("document_lanes", "run_ab.sh") and "crate==2.4.0" in TEXT(
        "..", "docs", "reproduce-next.md"
    )


def test_the_shards_are_compared_with_the_record_of_the_load_not_with_the_cells_cpus():
    # the 2026-12-05 smoke: a store loaded on 4 cpus (4 shards) opened by a solo cell of 8 cpus read back 4 shards against an expected 8 and every cell was voided
    rows = {
        "SELECT settings['translog']": [["ASYNC", 1000, 4, "0", 1000, "strict"]],
        "SELECT heap['max']": [[1073741824, 8]],
    }
    e = dcr.DocCrateDB(cpus="4-11", mem_gb=4)
    e.cur = FakeCursor(answers=rows)
    with pytest.raises(RuntimeError, match="before open"):
        e.expected_settings()
    e.layout = {"number_of_shards": 4, "number_of_replicas": 0}
    assert e.settings()["cell_cpus"] == 8 and e.settings_ok() == (True, {})
    # the check stays strict: a table that is not the one that was loaded, or processors that are not the cell's, still differ
    rows["SELECT settings['translog']"] = [["ASYNC", 1000, 8, "0", 1000, "strict"]]
    assert e.settings_ok() == (False, {"number_of_shards": (8, 4)})
    rows["SELECT settings['translog']"] = [["ASYNC", 1000, 4, "0", 1000, "strict"]]
    rows["SELECT heap['max']"] = [[1073741824, 4]]
    assert e.settings_ok() == (False, {"processors": (4, 8)})


def test_open_refuses_a_store_without_the_record_and_load_writes_it(tmp_path, monkeypatch):
    import json

    (tmp_path / "store.json").write_text(json.dumps({"volume": "v", "image": "i"}))
    with pytest.raises(RuntimeError, match="load the store again"):
        dcr.DocCrateDB(cpus="0-3", mem_gb=4).open(str(tmp_path), str(tmp_path / "run"), True)
    src = open(dcr.__file__, encoding="utf-8").read()
    assert '"shards": shards, "replicas": 0' in src
