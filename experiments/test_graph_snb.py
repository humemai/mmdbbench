"""LDBC SNB Interactive v1 in the graph lanes (experiments/graph_lanes/graph_snb.py, humemai/mmdbbench#993): off by default, the operations of the published
validation file, the stand-in replayed on the SQLite reference, and every registered database with the 29 queries.

No docker, no JVM and no server here; the engines themselves are checked by the adapter smoke (`adapter_ci.graph_suite_check`).
"""

import argparse
import json
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
GL = os.path.join(HERE, "graph_lanes")
for p_ in (GL, os.path.join(HERE, "table_lanes"), HERE):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import client_runner  # noqa: E402
import graph_cells as gc  # noqa: E402
import graph_cli  # noqa: E402
import graph_snb as snb  # noqa: E402
import snb_data as sd  # noqa: E402


@pytest.fixture(scope="module")
def root(tmp_path_factory):
    r = str(tmp_path_factory.mktemp("snbroot"))
    snb.generate(r, "micro")
    return r


def test_snb_is_off_unless_the_data_root_is_snb(root, tmp_path):
    default = gc.cell_list(["sqlite", "ladybugdb"], gc.scale_name("small"))
    assert not [c for c in default if c["workload"] in sd.IDS]
    on = gc.cell_list(["sqlite"], snb.scale_name(root, "micro"))
    assert [c["workload"] for c in on if not client_runner.counted(c["workload"])] == sd.IDS
    counted = [c["workload"] for c in on if client_runner.counted(c["workload"])]
    assert counted == [f"{q}.{n}clients" for q in sd.IDS for n in (1, 2, 4)]  # the reads and the updates (#1065)
    assert snb.suite_of(root) == "snb" and snb.suite_of(str(tmp_path)) is None


def test_every_query_has_its_official_text_and_the_reference_one():
    assert len(sd.IDS) == 29
    for q in sd.IDS:
        assert bool(snb.cypher_text(q)[1]) == (q in ("IC1", "IS7", "INS1")), (
            q
        )  # the three texts of `fixed/`; the rest is official
    for q in sd.READS:
        if q not in ("IC13", "IC14"):  # searched in Python (`SnbSQLite._paths`)
            assert snb.sql_text(q).startswith("-- From ldbc_snb_interactive_v1_impls"), q
        assert snb.return_columns(snb.cypher_text(q)[0]).__len__() == len(sd.COLUMNS[q]), q
    assert sorted(snb.SQL_UPDATES) == sorted(sd.INS)


def test_the_operations_of_the_validation_file():
    assert sd.operation({"personIdSQ1": 7}) == ("IS1", {"personId": 7})
    assert sd.operation({"personIdQ10": 7, "month": 5, "limit": 10}) == (
        "IC10",
        {"personId": 7, "month": 5, "limit": 10},
    )
    q, p = sd.operation({"personIdQ4": 7, "startDate": 1000, "durationDays": 2})
    assert q == "IC4" and p["endDate"] == 1000 + 2 * 86_400_000
    assert sd.operation({"person1IdQ14StartNode": 1, "person2IdQ14EndNode": 2}) == (
        "IC14",
        {"person1Id": 1, "person2Id": 2},
    )
    assert sd.operation({"commentId": 1, "replyToPostId": -1, "authorPersonId": 2})[0] == "INS7"
    assert sd.operation({"personId": 1, "commentId": 2, "creationDate": 3})[0] == "INS3"
    assert sd.canonical("IC14", [([1, 3], 0.5), ([1, 2], 2.0)]) == [[[1, 2], 2], [[1, 3], 0.5]]


def test_the_reference_replays_the_stand_in_and_every_query_answers_rows(root, tmp_path):
    asked = {q: 0 for q in sd.READS}
    for o in sd.ops(root):
        if o["q"] in sd.READS:
            asked[o["q"]] += len(o["r"])
    assert all(asked.values()), asked
    work = str(tmp_path / "study")
    args = argparse.Namespace(
        data_root=root, work=work, cpus="0-1", mem_gb=1, profile="micro", backend="sqlite", cap_s=60
    )
    assert graph_cli.cmd_prepare(args) == 0 and graph_cli._load_body(args) == 0 and graph_cli.cmd_qualify(args) == 0
    forms = json.load(open(os.path.join(work, "forms_sqlite.json")))
    assert sorted(forms) == sorted(sd.IDS)
    assert {f["outcome"] for f in forms.values()} <= {"answered", "rewrite"}, forms


def test_a_load_drops_the_qualification_of_the_store_it_replaces(root, tmp_path):
    work = str(tmp_path / "study")
    args = argparse.Namespace(
        data_root=root, work=work, cpus="0-1", mem_gb=1, profile="micro", backend="sqlite", cap_s=60
    )
    assert graph_cli.cmd_prepare(args) == 0
    old = [os.path.join(work, f"{name}_sqlite.json") for name in ("forms", "qualify_partial")]
    for path in old:
        with open(path, "w") as fh:
            fh.write("{}")
    assert graph_cli._load_body(args) == 0
    assert not any(os.path.exists(path) for path in old)


def test_the_engines_with_their_own_language_have_every_query():
    for q in sd.IDS:
        assert snb.own_text("arangodb", q, "aql")[0].startswith("// Written for mmdbbench"), q
        if q not in ("IC13", "IC14"):  # SurrealDB searches them per level from the client
            assert snb.statements(snb.own_text("surrealdb", q, "surql")[0]), q
        assert snb.SnbMongo._text(snb.SnbMongo, q), q  # JSON once the comment lines are out
    # a run also reads why a text is a rewrite, by the name of the engine's query call
    for engine in (snb.SnbArango, snb.SnbSurreal, snb.SnbMongo):
        assert callable(getattr(engine, engine.QUERY_FORM)), engine
        rewrites = [q for q in sd.IDS if engine.rewrite_of(engine, q)]  # reads the file of every query, updates too
        assert engine is not snb.SnbMongo or "IC14" in rewrites, rewrites


@pytest.mark.parametrize("name,module", [("humemdb", "humemdb"), ("surrealdb_embedded", "surrealdb")])
def test_an_in_process_engine_replays_the_stand_in(root, tmp_path, name, module):
    pytest.importorskip(module)  # the adapter smoke runs every engine; this one runs where the package is
    eng = snb.ENGINES[name](cpus="0-1", mem_gb=1)
    eng.load(root, str(tmp_path / "store"))
    eng.open(str(tmp_path / "store"), str(tmp_path / "run"), True)
    forms = snb.replay(eng, root, eng.is_syntax_error)
    added = next(o["p"] for o in sd.ops(root) if o["q"] == "INS1")
    alone = max(int(r[0]) for r in sd.rows(root, "Person")) + 10**9  # a new person, who knows nobody
    eng.snb_update("INS1", {**added, "personId": alone})
    path = getattr(eng, eng.QUERY_FORM)("IC13", {"person1Id": added["personId"], "person2Id": alone})
    eng.close()
    assert path == [[-1]]
    assert {f["outcome"] for f in forms.values()} <= {"answered", "rewrite"}, {
        q: f for q, f in forms.items() if f["outcome"] not in ("answered", "rewrite")
    }


def test_the_surrealdb_text_of_ic1_walks_more_ids_than_array_concat_can_join():
    """`array::concat` fails above 1 MiB, and the third hop of SF1 is longer than that. Person 0 knows 1, who knows 150 people, who know 150 people each."""
    surrealdb = pytest.importorskip("surrealdb")
    rid = surrealdb.RecordID
    db = surrealdb.Surreal("mem://")
    db.use("t", "t")
    db.query("DEFINE TABLE person SCHEMALESS; DEFINE TABLE KNOWS TYPE RELATION SCHEMALESS").execute()
    people = [
        {"id": k, "key": k, "firstName": "Ada" if k in (1, 2, 200, 201) else "Bo", "lastName": f"L{k:04d}"}
        for k in range(400)
    ]
    db.query("INSERT INTO person $r RETURN NONE", {"r": people}).execute()
    pairs = [(0, 1)] + [(1, k) for k in range(2, 152)] + [(k, m) for k in range(2, 152) for m in range(200, 350)]
    for i in range(0, len(pairs), 5000):
        rows = [{"in": rid("person", x), "out": rid("person", y)} for x, y in pairs[i : i + 5000]]
        db.query("INSERT RELATION INTO KNOWS $r RETURN NONE", {"r": rows}).execute()
    third_hop = "(SELECT VALUE out FROM KNOWS WHERE in != person:0)"
    with pytest.raises(Exception, match="1048576"):  # the limit is still there: without it this test proves nothing
        db.query(f"RETURN array::len(array::concat({third_hop}, []))").execute()
    text = snb.own_text("surrealdb", "IC1", "surql")[0]
    out = db.query(text, {"p": rid("person", 0), "firstName": "Ada"}).execute()
    got = [(r["friendId"], r["distanceFromPerson"]) for r in (out[-1] if isinstance(out[-1], list) else out)]
    assert got == [(1, 1), (2, 2), (200, 3), (201, 3)]


def test_timed_reads_name_only_loaded_data(root, tmp_path):
    ops = list(sd.ops(root))
    new = {x for o in ops if o["q"] in ("INS1", "INS6", "INS7") for x in sd.new_ids(o["q"], o["p"])}
    keys = ("personId", "person1Id", "person2Id", "messageId")
    assert any(o["p"].get(k) in new for o in ops if o["q"] in sd.READS for k in keys)  # the replay does ask about them
    params, golden = snb.draw_params(root, str(tmp_path))
    assert not [p for q in sd.READS for p in params[q] for k in keys if p.get(k) in new]
    assert all(params[q] and len(params[q]) == len(golden[q]) for q in sd.READS)


def test_a_lost_update_is_reported_as_wrong(root, tmp_path):
    eng = snb.ENGINES["sqlite"](cpus="0-1", mem_gb=1)
    eng.load(root, str(tmp_path / "store"))
    eng.open(str(tmp_path / "store"), str(tmp_path / "run"), True)
    real = eng.snb_update
    eng.snb_update = lambda q, p: None if q == "INS8" else real(q, p)
    forms = snb.replay(eng, root, lambda e: False)
    eng.close()
    assert forms["INS8"]["outcome"] == "wrong" and forms["INS2"]["outcome"] == "answered", forms


@pytest.mark.parametrize("clients", client_runner.CLIENT_COUNTS)
@pytest.mark.parametrize("q", sd.INS)
def test_updates_with_clients_fill_the_window_where_they_make_a_node(root, tmp_path, monkeypatch, q, clients):
    monkeypatch.setenv(client_runner.RUN_ENV, "0.5")
    eng = snb.ENGINES["humemdb"](cpus="0-1", mem_gb=1)
    eng.load(root, str(tmp_path / "store"))
    eng.open(str(tmp_path / "store"), str(tmp_path / "run"), True)
    try:
        cell = {"workload": f"{q}.{clients}clients"}
        row = snb.run_update_clients(eng, cell, {"ops_root": root}, {}, None)
    finally:
        eng.close()
    assert row["answer_ok"], row["answer_note"]
    if q in snb._MADE:
        assert not row["ops_used_up"] and row["ops"] > row["bindings_available"] and row["total_s"] >= 0.4
    else:
        assert row["ops_used_up"] and row["ops"] == row["bindings_available"]


def test_the_clients_take_their_updates_from_the_whole_stream_where_the_root_has_it(tmp_path):
    (tmp_path / "ops.jsonl").write_text('{"q": "INS2", "p": {}}\n')
    (tmp_path / sd.ALL_UPDATES).write_text('{"q": "INS2", "p": {}}\n{"q": "INS3", "p": {}}\n')
    (tmp_path / "inputs.json").write_text('{"files": {"ops.jsonl": {}}}')  # an old stream left behind
    assert [o["q"] for o in sd.client_ops(str(tmp_path))] == ["INS2"]
    (tmp_path / "inputs.json").write_text('{"files": {"ops.jsonl": {}, "updates_all.jsonl": {}}}')
    assert [o["q"] for o in sd.client_ops(str(tmp_path))] == ["INS2", "INS3"]
    (tmp_path / "inputs.json").write_text('{"files": {}, "generator": {"kind": "ldbc"}}')
    with pytest.raises(RuntimeError, match="make-snb"):
        sd.client_ops(str(tmp_path))
