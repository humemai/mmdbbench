"""The OpenAlex table shape (experiments/table_lanes/openalex): the flattener, the rebuild, the load-time equivalence check, the generated
mapping document and the logical queries.

No docker, no JVM and no DuckDB: the engine tests use the SQLite of the Python build, on the CC0 fixture `fixtures/works_sample.jsonl.gz`
(120 works of the 2026-10-14 release, chosen by SHA-256(seed|id) rank from the first 600 works of two daily partitions) and on works the
tests write themselves. The other engines run in `oa_cli.py smoke`.
"""

import copy
import gzip
import json
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
OA = os.path.join(HERE, "table_lanes", "openalex")
for p in (OA, os.path.join(HERE, "table_lanes")):
    if p not in sys.path:
        sys.path.insert(0, p)

import oa_cli as cli  # noqa: E402
import oa_doc  # noqa: E402
import oa_engines as engines  # noqa: E402
import oa_queries as q  # noqa: E402
import oa_spec as spec  # noqa: E402

FIXTURE = os.path.join(OA, "fixtures")


@pytest.fixture(scope="module")
def works():
    return list(spec.read_works(spec.subset_files(FIXTURE)))


def rows_of(w):
    got = {}
    for n, r in spec.flatten_work(w):
        got.setdefault(n, []).append(list(r))
    return got


def roundtrip(w):
    return spec.rebuild_work(rows_of(w))


# ---------------------------------------------------------------- the flattener and the rebuild


def test_fixture_is_real_and_rich(works):
    assert len(works) == 120
    assert all(w["id"].startswith("https://openalex.org/W") for w in works)
    n = sum(len(w["authorships"]) for w in works)
    assert n > 100 and sum(len(a["institutions"]) for w in works for a in w["authorships"]) > 50


def test_every_fixture_work_survives_the_round_trip(works):
    for w in works:
        assert spec.canon_dumps(roundtrip(w)) == spec.canon_dumps(w), w["id"]


def test_the_mapping_covers_the_fixture_exactly(works):
    # every top-level key of every work is mapped, and every mapped table gets rows somewhere in the fixture or is a shape the fixture lacks
    keys = {k for w in works for k in w}
    assert keys <= set(spec.WORKS)
    seen = {n for w in works for n, _ in spec.flatten_work(w)}
    assert {
        "works",
        "work_authorships",
        "work_authorship_institutions",
        "work_topics",
        "work_locations",
        "work_ids",
        "work_abstract_terms",
        "work_referenced_works",
        "work_counts_by_year",
        "work_awards",
        "work_mesh",
        "work_funders",
    } <= seen


def test_nulls_absences_and_odd_shapes_round_trip(works):
    base = copy.deepcopy(works[0])
    cases = []
    w = copy.deepcopy(base)
    w.pop("language")
    w["title"] = None
    cases.append(w)
    w = copy.deepcopy(base)
    w["abstract_inverted_index"] = {}
    cases.append(w)
    w = copy.deepcopy(base)
    w["abstract_inverted_index"] = None
    w["referenced_works"] = None
    cases.append(w)
    w = copy.deepcopy(base)
    w["abstract_inverted_index"] = {"a": [0, 4], "b": [1], "": [2]}
    cases.append(w)
    w = copy.deepcopy(base)
    w["primary_topic"] = None
    w["open_access"] = None
    w["biblio"] = {}
    cases.append(w)
    w = copy.deepcopy(base)
    w["primary_location"] = None
    w["best_oa_location"] = {}
    w["locations"] = []
    cases.append(w)
    w = copy.deepcopy(base)
    w["institutions"] = [{"id": "x", "n": [1, 2]}, "plain", None, 3]
    cases.append(w)
    w = copy.deepcopy(base)
    w["fwci"] = 3
    w["apc_list"] = {"value": 1000, "currency": "USD", "value_usd": 1000.5}
    cases.append(w)
    w = copy.deepcopy(base)
    w["ids"] = {"openalex": w["id"], "future_scheme": "7"}
    w["ids"].pop("mag", None)
    cases.append(w)
    w = copy.deepcopy(base)
    if w["authorships"]:
        w["authorships"][0]["institutions"] = None
        w["authorships"][0]["author"] = {"id": None, "display_name": "A é\U0001f600", "orcid": None}
    cases.append(w)
    for w in cases:
        assert spec.canon_dumps(roundtrip(w)) == spec.canon_dumps(w)


def test_the_shape_column_carries_exactly_what_a_null_cannot_say():
    w = {"id": "https://openalex.org/W1", "title": None, "authorships": None, "ids": {}}
    r = rows_of(w)
    works_row = dict(zip([c for c, _ in spec.TABLES["works"].columns], r["works"][0]))
    exc = json.loads(works_row["shape_exceptions"])
    assert "title" not in exc.get("absent", []) and "title" not in exc.get("null", [])  # a null scalar is just NULL
    assert "authorships" in exc["null"] and "language" in exc["absent"] and "volume" in exc["absent"]
    full = rows_of({"id": "https://openalex.org/W2"})["works"][0]
    assert dict(zip([c for c, _ in spec.TABLES["works"].columns], full))["shape_exceptions"] is not None


def test_an_unknown_field_or_a_wrong_type_fails_the_build(works):
    w = copy.deepcopy(works[0])
    w["a_new_field"] = 1
    with pytest.raises(spec.MappingError, match="unmapped field"):
        spec.flatten_work(w)
    w = copy.deepcopy(works[0])
    w["authorships"][0]["author"]["new"] = 1
    with pytest.raises(spec.MappingError, match=r"authorships\[0\]\.author\.new"):
        spec.flatten_work(w)
    w = copy.deepcopy(works[0])
    w["cited_by_count"] = "7"
    with pytest.raises(spec.MappingError, match="expected int"):
        spec.flatten_work(w)
    w = copy.deepcopy(works[0])
    w["publication_year"] = True
    with pytest.raises(spec.MappingError, match="expected int"):
        spec.flatten_work(w)


def test_flattening_is_deterministic(tmp_path):
    a = cli.flatten(FIXTURE, str(tmp_path / "a"))[1]
    b = cli.flatten(FIXTURE, str(tmp_path / "b"))[1]
    assert a["tables"] == b["tables"] and a["mapping_sha256"] == b["mapping_sha256"]
    assert a["tables"]["works"]["rows"] == 120 and a["derived_conflicts"] == {"institutions": 0, "topics": 0}


def test_the_derived_tables_are_the_first_published_copy():
    d = spec.Derived()

    def mk(wid, pos, ipos, name):
        return (
            "work_authorship_institutions",
            (wid, pos, ipos, "I1", name, None, "NL", "education", None),
        )  # noqa: E731

    d.offer(None, [mk("W2", 0, 0, "later"), mk("W1", 1, 0, "second"), mk("W1", 0, 1, "first")])
    assert d.rows("institutions") == [("I1", "first", None, "NL", "education")]
    assert d.conflicts["institutions"] == 2


# ---------------------------------------------------------------- the equivalence check


@pytest.fixture()
def sqlite_oa(tmp_path, works):
    files = spec.subset_files(FIXTURE)
    tdir = str(tmp_path / "tables")
    cli.flatten(FIXTURE, tdir)
    eng = engines.SQLiteOA()
    eng.load(tdir, str(tmp_path / "store"))
    yield eng, spec.source_fingerprint(spec.read_works(files)), files, tdir
    eng.close()


def test_the_check_passes_on_the_files_and_on_sqlite(sqlite_oa):
    eng, src, files, tdir = sqlite_oa
    s = cli.check_files(files, tdir)
    assert s["works"] == 120 and s["canonical_hash"] == src.summary()["canonical_hash"]
    assert cli.engine_check(src, eng)["works"] == 120


@pytest.mark.parametrize(
    "sql,expect",
    [
        (
            "UPDATE works SET cited_by_count = cited_by_count + 1 WHERE id = (SELECT min(id) FROM works)",
            "sum of cited_by_count",
        ),
        (
            "DELETE FROM work_authorships WHERE rowid = (SELECT min(rowid) FROM work_authorships)",
            "row count of work_authorships",
        ),
        (
            "UPDATE work_keywords SET score = score + 0.5 WHERE rowid = (SELECT min(rowid) FROM work_keywords)",
            "canonical hash",
        ),
        (
            "UPDATE work_authorships SET author_id = 'https://openalex.org/Aother' WHERE rowid = (SELECT min(rowid) FROM work_authorships "
            "WHERE author_id IS NOT NULL)",
            "authorship position, author id",
        ),
        ("UPDATE works SET shape_exceptions = NULL WHERE shape_exceptions IS NOT NULL", "canonical hash"),
    ],
)
def test_a_mismatch_fails_the_build(sqlite_oa, sql, expect):
    eng, src, _, _ = sqlite_oa
    eng.exec(sql)
    with pytest.raises(spec.EquivalenceError, match=expect):
        cli.engine_check(src, eng)


def test_a_changed_table_file_fails_the_build(tmp_path):
    files = spec.subset_files(FIXTURE)
    out = str(tmp_path / "t")
    cli.flatten(FIXTURE, out)
    p = os.path.join(out, "work_concepts.jsonl.gz")
    lines = gzip.open(p, "rt").read().splitlines()
    row = json.loads(lines[3])
    row[-3] = (row[-3] or 0) + 1  # the score column
    lines[3] = json.dumps(row)
    with gzip.open(p, "wt") as fh:
        fh.write("\n".join(lines) + "\n")
    with pytest.raises(spec.EquivalenceError, match="canonical hash"):
        cli.check_files(files, out)


def test_the_four_part_pool_shape_is_read(tmp_path, works):
    """A pool of parts, some of them empty (a part whose works all rank above the threshold has no lines), as sample_works.py writes it."""
    pool = tmp_path / "pool"
    pool.mkdir()
    for i, name in enumerate(["2016-06-24", "2016-07-22", "2016-08-23", "2016-09-16"]):
        with gzip.open(pool / f"{name}_part_0000.jsonl.gz", "wt") as fh:
            for w in works[:6] if i == 0 else []:
                fh.write(json.dumps(w) + "\n")
        (pool / f"{name}_part_0000.json").write_text("{}")
    files = spec.subset_files(str(pool))
    assert len(files) == 4
    _, m = cli.flatten(str(pool), str(tmp_path / "t"))
    assert m["tables"]["works"]["rows"] == 6
    assert cli.check_files(files, str(tmp_path / "t"))["works"] == 6


# ---------------------------------------------------------------- the generated document


def test_mapping_md_is_the_generated_one():
    assert open(os.path.join(OA, "MAPPING.md"), encoding="utf-8").read() == oa_doc.render()


def test_every_table_column_is_in_the_document_and_the_ddl():
    text = oa_doc.render()
    eng = engines.SQLiteOA()
    for t in engines.dml_tables():
        ddl = eng.create_sql(t)
        assert f"### `{t}`" in text or f"### `{t}` (derived)" in text
        for c, _ in spec.all_columns(t):
            assert f"| `{c}` |" in text and f'"{c}"' in ddl


# ---------------------------------------------------------------- the queries


def test_the_registered_queries_are_the_seven_of_the_design_page():
    ids = [x[0] for x in q.QUERIES]
    assert ids == ["oltp_point", "oltp_update", "oltp_insert", "oltp_delete", "olap_scan", "olap_topic", "olap_join"]
    assert set(q.PROVISIONAL) == set(ids)


def test_the_queries_run_on_sqlite_and_the_writes_leave_the_state_they_say(sqlite_oa):
    eng, src, _, tdir = sqlite_oa
    p = q.Params(cli.read_rows(tdir, ["works", "work_authorships", "work_topics"]))
    out = {qid: fn(eng, p) for qid, _, _, fn in q.QUERIES}
    assert all(o.status == "ok" for o in out.values())
    assert len(out["oltp_point"].answer) == 1 and out["oltp_point"].answer[0][0] == p.point_id
    n, cited = out["olap_scan"].answer[0]
    assert n >= 1 and cited is not None
    assert out["olap_topic"].answer and out["olap_join"].answer
    assert [r[1] for r in out["olap_topic"].answer] == sorted((r[1] for r in out["olap_topic"].answer), reverse=True)
    wid, pos, new = p.update_target
    assert out["oltp_update"].answer[0][3] in (int(new), new) and out["oltp_update"].answer[0][:2] == (wid, pos)
    assert out["oltp_insert"].answer[0][:2] == tuple(p.insert_row[:2])
    assert out["oltp_delete"].answer == [(0, 119)]
    assert eng.fetch("SELECT count(*) FROM works WHERE id = ?", (p.delete_id,))[0][0] == 0
    assert eng.fetch("SELECT count(*) FROM institutions")[0][0] > 0  # the derived tables keep their rows


def test_answers_compare_by_the_design_pages_rules():
    assert q.same([(1, 2.0)], [(1, 2)]) and q.same([(True,)], [(1,)]) and q.same([(None,)], [(None,)])
    assert not q.same([(1,)], [(2,)]) and not q.same([(None,)], [(0,)]) and not q.same([(1,)], [(1,), (2,)])
    assert q.same([(0.1 + 0.2,)], [(0.3,)])
