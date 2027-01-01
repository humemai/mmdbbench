"""The document-lane harness (experiments/document_lanes): cells against the design page, the oracle and the comparison rules, one real engine (the SQLite of the
Python build) end to end on synthetic works, the shared passes reused from the table lanes, and the registration against the code.

No docker, no JVM, no DuckDB and no server here: DuckDB, PostgreSQL and ArcadeDB are exercised by `document_cli.py smoke`, not by CI.
"""

import argparse
import gzip
import json
import os
import re
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
DL = os.path.join(HERE, "document_lanes")
TL = os.path.join(HERE, "table_lanes")
for p_ in (HERE, DL, TL):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import arcadedb_embedded as arc  # noqa: E402
import bounded_class as bc  # noqa: E402
import client_runner  # noqa: E402
import document_cells as dc  # noqa: E402
import document_cli  # noqa: E402
import document_data as data  # noqa: E402
import document_engines as de  # noqa: E402
import table_analyze as analyze  # noqa: E402
import table_core as core  # noqa: E402
import table_driver as driver  # noqa: E402

DESIGN = open(os.path.join(HERE, "..", "docs", "next-design.md"), encoding="utf-8").read()
PREREG = open(os.path.join(DL, "PREREG-document-lanes.md"), encoding="utf-8").read()


@pytest.fixture
def lanes():
    """The document lanes' settings for one test, then the table lanes' again (the module state is shared with test_table_lanes.py)."""
    old = (core.HARNESS, list(core.LANES), list(core.OLTP_LANES), driver.CLI)
    document_cli.setup()
    yield
    core.HARNESS = old[0]
    core.use_lanes(old[1], old[2])
    driver.CLI = old[3]


@pytest.fixture(scope="module")
def root(tmp_path_factory):
    r = str(tmp_path_factory.mktemp("docroot"))
    data.write_synthetic(r, 300, 100)
    return r


# ---------------------------------------------------------------- the cells are the design page's


def test_cells_match_the_design_table():
    ids = re.findall(r"^\| ([^|]+) \| (D\d\d) \|", DESIGN, flags=re.M)
    design = {i: n.strip() for n, i in ids}
    assert sorted(design) == [f"D{n:02d}" for n in range(1, 22)]
    mine = {c["id"].rstrip("ab") if c["id"] in ("D04a", "D04b", "D07a", "D07b") else c["id"] for c in dc.BY_ID.values()}
    assert mine == set(design)
    for cid, c in dc.BY_ID.items():
        if cid not in ("D04a", "D04b", "D07a", "D07b", "D02", "D03"):
            assert design[cid] == c["name"], cid
    # the page's own split: D01 to D07, D20, and D21 are OLTP, D08 to D19 are OLAP
    m = re.search(r"D01 to D07, D20, and D21 are OLTP, D08 to D19 are OLAP", DESIGN)
    assert m
    oltp = {c["id"][:3] for c in dc.BY_ID.values() if c["lane"] == dc.LANE_OLTP}
    assert oltp == {"D01", "D02", "D03", "D04", "D05", "D06", "D07", "D20", "D21"}
    assert {c["id"] for c in dc.BY_ID.values() if c["lane"] == dc.LANE_OLAP} == {
        "D08",
        "D09",
        "D10",
        "D11",
        "D12",
        "D13",
        "D14",
        "D15",
        "D16",
        "D17",
        "D18",
        "D19",
    }


def test_open_definitions_are_marked():
    marked = [c["id"] for c in dc.BY_ID.values() if c["question"]]
    assert {"D02", "D04a", "D04b", "D05", "D06", "D07a", "D09", "D11", "D13"} <= set(marked)


def test_cell_list_classes():
    cells = dc.cell_list(["sqlite"], "s")
    # 23 workloads, the check cell D02@strict, and the 14 that run at 1, 2, and 4 clients (D01 and D04a only so)
    assert len({core.cell_id(c) for c in cells}) == len(cells) == 23 + 1 + 14 * 3 - 2
    assert sum(1 for c in cells if c["durability_class"] == "-") == 3 + 12 * 4
    assert all(
        c["durability_class"] == "bounded" for c in cells if c["workload"] in dc.WRITES and c["workload"] != "D02"
    )
    assert [c["durability_class"] for c in cells if c["workload"] == "D02"] == ["bounded", "strict"]
    assert [c["workload"] for c in cells if c["durability_class"] == "strict"] == ["D02"]


# ---------------------------------------------------------------- comparison rules (design 3.3)


def test_absent_equals_null_and_unordered_keys():
    assert data.equal({"a": 1, "b": None}, {"a": 1})
    assert data.equal({"a": {"x": None, "y": [1, 2]}}, {"a": {"y": [1, 2]}})
    assert data.equal({"a": 1, "b": 2}, {"b": 2, "a": 1})
    assert not data.equal({"a": [1, 2]}, {"a": [2, 1]})


def test_numbers():
    assert data.equal(3, 3.0)
    assert data.equal([{"avg": 1.0000000001}], [{"avg": 1.0}])
    assert not data.equal(3, 4)
    assert not data.equal(1.001, 1.0)
    assert not data.equal(True, 1)
    assert not data.equal("1", 1)


def test_arcade_internal_fields_are_ignored():
    assert data.equal({"@rid": "#1:0", "@type": "Work", "id": "x"}, {"id": "x"})


# ---------------------------------------------------------------- data, oracle, parameters


def test_arcadedb_join_like_is_a_correlated_sub_select_on_the_id_index_and_all_100_must_match():
    e = de.DocArcade.__new__(de.DocArcade)
    seen = []

    def rows(sql, *p):
        seen.append(sql)
        return [{"n": 100}]

    e._rows = rows
    sql = e.cap_join_like({})
    assert sql == seen[0] and "$parent.$current.id" in sql and "JOIN" not in sql.upper().replace("JOIN-LIKE", "")
    e._rows = lambda sql, *p: [{"n": 99}]
    with pytest.raises(RuntimeError, match="99 of 100"):
        e.cap_join_like({})


def test_manifest_verifies_and_detects_change(root, tmp_path):
    man = json.load(open(os.path.join(root, "inputs.json")))
    assert core.verify_inputs(root, man) == []
    r2 = str(tmp_path / "r2")
    data.write_synthetic(r2, 300, 100)
    assert json.load(open(os.path.join(r2, "inputs.json"))) == man  # deterministic for the seed
    f = os.path.join(r2, "load", "part_0000.jsonl.gz")
    open(f, "ab").write(b"x")
    assert core.verify_inputs(r2, man)


def test_make_inputs_loads_the_k_lowest_ranks_of_a_folder_made_for_a_larger_size(
    tmp_path, capsys, lanes
):  # `main` calls `setup`: the fixture puts the table lanes' settings back
    kit, out = tmp_path / "kit", tmp_path / "root"
    ids = [f"W{i}" for i in range(12)]  # the rank of W<i> is i
    for part, files in (("small", (range(0, 4), (9, 4, 7, 5))), ("pool", (range(0, 6), range(6, 12)))):
        (kit / part).mkdir(parents=True)
        for n, ranks in enumerate(files):
            with gzip.open(kit / part / f"works_{n}.jsonl.gz", "wt") as fh:
                fh.writelines(json.dumps({"id": ids[r]}) + "\n" for r in ranks)
    with gzip.open(kit / "pool_ids.tsv.gz", "wt") as fh:
        fh.write("id\trank_hash\tpart\n" + "".join(f"{i}\t{r:016x}\t0\n" for r, i in enumerate(ids)))

    def make(k, n_insert=3):
        argv = ["make-inputs", "--data-root", str(out), "--small", str(kit / "small"), "--pool", str(kit / "pool")]
        return document_cli.main(
            argv + ["--ids", str(kit / "pool_ids.tsv.gz"), "--k", str(k), "--n-insert", str(n_insert)]
        )

    def of(part):
        return [i for i, _, _ in data.iter_docs(data.files_of(str(out), part))]

    assert make(6) == 0
    assert of("load") == ["W0", "W1", "W2", "W3", "W4", "W5"] and of("insert") == ["W6", "W7", "W8"]
    assert (out / "load" / "works_0.jsonl.gz").is_symlink() and not (out / "load" / "works_1.jsonl.gz").is_symlink()
    assert json.load(open(out / "inputs.json"))["works"] == 6
    assert make(4) == 0 and of("load") == ids[:4] and of("insert") == ids[4:7]
    assert make(7) == 1 and "6 of the 7 works to load" in capsys.readouterr().out
    assert make(4, 9) == 1 and "8 of the 9 works to insert" in capsys.readouterr().out


def test_synthetic_works_have_the_shape_the_queries_use(root):
    ws = [d for _, d, _ in data.iter_docs(data.files_of(root, "load"))]
    assert len(ws) == 300 and len({d["id"] for d in ws}) == 300
    assert any(d["fwci"] is None for d in ws) and any(
        d["authorships"] == [] for d in ws
    )  # explicit nulls and empty arrays exist
    assert all(isinstance(d["id"], str) for d in ws)


def test_params_are_seeded_and_complete(root):
    p1, g1 = data.draw_params(data.files_of(root, "load"), data.files_of(root, "insert"), "smoke", log=lambda *_: None)
    p2, g2 = data.draw_params(data.files_of(root, "load"), data.files_of(root, "insert"), "smoke", log=lambda *_: None)
    assert json.dumps(p1, sort_keys=True) == json.dumps(p2, sort_keys=True) and g1 == g2
    n = data.sizes("smoke")
    for w in ("D01", "D04a", "D04b", "D05", "D06", "D07b"):
        assert len(set(p1[w]["keys"])) == n["keys"]
    assert len(p1["expected"]["D08"]) == len(p1["D08"]) == data.PROFILES["smoke"]["K"]
    assert all(len(x) <= 20 for x in p1["expected"]["D08"]) and all(len(x) <= 100 for x in p1["expected"]["D09"])
    assert sum(1 for o in p1["D06"]["ops"] if o["exists"]) in range(n["keys"] // 2 - 1, n["keys"] // 2 + 3)
    assert all(o["key"] in g1 for o in p1["D06"]["ops"] if o["exists"])


def _skewed_root(tmp_path_factory):
    """1,200 loaded works whose values are mostly rare, so a draw that ignores the floor lands on a rare value: 3 (type, year) groups of 130 works, 50 of 15
    (the D07a range, below the floor of D08), 10 of 3 and 30 of 1; 3 DOI registrants and 3 topics of 100 or more works beside 30 registrants of 6 and 16 topics of 11 works (a topic listed twice, so 22 by element and 11 by work)."""
    import gzip
    import random

    r = str(tmp_path_factory.mktemp("skewroot"))
    rng = random.Random(7)
    groups = (
        [("article", 2000 + i, 130) for i in range(3)]
        + [("dataset", 1900 + i, 15) for i in range(50)]
        + [("letter", 1800 + i, 3) for i in range(10)]
    )
    groups += [("review", 1700 + i, 1) for i in range(30)]
    ty = [(t, y) for t, y, n in groups for _ in range(n)]
    assert len(ty) == 1200
    rng.shuffle(ty)
    works = []
    for i, (t, y) in enumerate(ty):
        w = data.synth_work(i, rng)
        w["type"], w["publication_year"], w["cited_by_count"] = t, y, rng.randrange(0, 40)
        reg = (
            f"https://doi.org/10.{100 + i % 3}/"
            if i < 400
            else (f"https://doi.org/10.{200 + (i - 400) // 6}/" if i < 580 else None)
        )
        w["ids"]["doi"] = reg + f"syn.{i}" if reg else None
        tid = (
            f"https://openalex.org/T{100 + i % 3}"
            if i < 400
            else (f"https://openalex.org/T{200 + (i - 400) // 11}" if i < 576 else None)
        )
        w["topics"] = (
            [{"id": tid, "display_name": "t"}] * 2
            if i >= 400 and tid
            else ([{"id": tid, "display_name": "t"}] if tid else [])
        )
        works.append(w)
    for part, ws in (("load", works), ("insert", [data.synth_work(5000 + i, rng) for i in range(11600)])):
        os.makedirs(os.path.join(r, part))
        with gzip.open(os.path.join(r, part, "part_0000.jsonl.gz"), "wb") as gz:
            for w in ws:
                gz.write((json.dumps(w, separators=(",", ":")) + "\n").encode())
    data.write_manifest(r)
    return r, works


def test_every_drawn_binding_meets_its_floor(tmp_path_factory):
    """The small profile never draws a value below the floor (20 works for D08, D10, D11, D13; 10 to 30 for D07a), counted by brute force over the works."""
    r, ws = _skewed_root(tmp_path_factory)
    p, _ = data.draw_params(data.files_of(r, "load"), data.files_of(r, "insert"), "small", log=lambda *_: None)
    assert p["floor"] == 20 and p["d07a_range"] == [10, 30]
    count = {
        "D07a": lambda b: sum(
            1
            for w in ws
            if w["type"] == b["type"] and w["publication_year"] == b["year"] and w["cited_by_count"] >= b["cbc_min"]
        ),
        "D08": lambda b: sum(1 for w in ws if w["type"] == b["type"] and w["publication_year"] == b["year"]),
        "D10": lambda b: sum(
            1 for w in ws if w["open_access"]["oa_status"] == b["status"] and w["publication_year"] >= b["year"]
        ),
        "D11": lambda b: sum(1 for w in ws if b["topic"] in {x["id"] for x in w["topics"]}),
        "D13": lambda b: sum(1 for w in ws if (w["ids"]["doi"] or "").startswith(b["prefix"])),
    }
    assert len(p["D07a"]) == data.sizes("small")["d07a"]
    for q, f in count.items():
        for j, b in enumerate(p[q]):
            n = f(b)
            assert p["match_counts"][q][j] == n, (q, b)
            assert (10 <= n <= 30) if q == "D07a" else n >= 20, (q, b, n)
    data.check_floors(p)


def test_a_binding_below_its_floor_stops_the_draw():
    p = {
        "floor": 20,
        "d07a_range": [10, 30],
        "D13": [{"prefix": "https://doi.org/10.1/"}],
        "D07a": [{"year": 1900, "type": "book", "cbc_min": 0}],
        "match_counts": {"D13": [19], "D07a": [31]},
    }
    with pytest.raises(SystemExit, match="2 drawn bindings"):
        data.check_floors(p)
    p["match_counts"] = {"D13": [20], "D07a": [30]}
    data.check_floors(p)


def test_oracle_matches_a_brute_force_reading(root):
    p, _ = data.draw_params(data.files_of(root, "load"), data.files_of(root, "insert"), "smoke", log=lambda *_: None)
    ws = [d for _, d, _ in data.iter_docs(data.files_of(root, "load"))]
    b = p["D08"][0]
    want = sorted(
        (w for w in ws if w["type"] == b["type"] and w["publication_year"] == b["year"]),
        key=lambda w: (-w["cited_by_count"], w["id"]),
    )[:20]
    assert p["expected"]["D08"][0] == [w["id"] for w in want]
    t = p["D11"][0]["topic"]
    assert p["expected"]["D11"][0] == sorted(w["id"] for w in ws if t in [x["id"] for x in w["topics"]])[:100]
    by_type = {}
    for w in ws:
        by_type.setdefault(w["type"], []).append(w["cited_by_count"])
    d12 = {r["type"]: r for r in p["expected"]["D12"][0]}
    assert {t: (r["count"], r["sum"]) for t, r in d12.items()} == {t: (len(v), sum(v)) for t, v in by_type.items()}


def test_the_new_analytics_answers_match_a_second_reading(root):
    """D14 to D19: the oracle against a second path that reads the source files on its own and shares no code with it."""
    p, _ = data.draw_params(data.files_of(root, "load"), data.files_of(root, "insert"), "smoke", log=lambda *_: None)
    ws = []
    for path in data.files_of(root, "load"):
        with gzip.open(path, "rt") as fh:
            ws += [json.loads(line) for line in fh]

    pairs = [(t["id"], w["cited_by_count"]) for w in ws for t in w["topics"]]
    topics = [(k, [c for t, c in pairs if t == k]) for k in {t for t, _ in pairs}]
    want = sorted(({"topic": k, "works": len(v), "citations": sum(v)} for k, v in topics), key=lambda r: r["topic"])
    assert p["expected"]["D14"][0] == sorted(want, key=lambda r: r["works"], reverse=True)[:20]

    for b, got in zip(p["D15"], p["expected"]["D15"]):
        c = b["country"]
        one = [w["id"] for w in ws if any(a["is_corresponding"] and c in a["countries"] for a in w["authorships"])]
        two = [
            w["id"]
            for w in ws
            if any(a["is_corresponding"] for a in w["authorships"])
            and any(c in a["countries"] for a in w["authorships"])
        ]
        assert got == sorted(one)[:100]
        # a database that matched the two conditions on two different elements would return another answer
        assert got != sorted(two)[:100]

    for b, got in zip(p["D16"], p["expected"]["D16"]):
        refs = [r for w in ws if w["publication_year"] == b["year"] for r in w["referenced_works"]]
        types = [w["type"] for w in ws if w["id"] in refs]
        want = [{"type": t, "count": types.count(t)} for t in sorted(set(types))]
        assert want and got == sorted(want, key=lambda r: r["count"], reverse=True)

    sourced = [
        (w["type"], w["primary_location"]["source"]["id"])
        for w in ws
        if w["primary_location"] and w["primary_location"]["source"]
    ]
    want = [{"type": t, "sources": len({s for u, s in sourced if u == t})} for t in sorted({t for t, _ in sourced})]
    assert p["expected"]["D17"][0] == sorted(want, key=lambda r: r["sources"], reverse=True)

    for b, got in zip(p["D18"], p["expected"]["D18"]):
        groups = [(w["publication_date"][:7], w["type"]) for w in ws if b["lo"] <= w["publication_date"] < b["hi"]]
        want = [{"month": m, "type": t, "count": groups.count((m, t))} for m, t in sorted(set(groups))]
        want.sort(key=lambda r: (r["month"], -r["count"]))
        assert want and got == want

    for b, got in zip(p["D19"], p["expected"]["D19"]):
        assert got == len(
            [w for w in ws if w["open_access"]["oa_status"] == b["status"] and w["publication_year"] >= b["year"]]
        )
    # the data has the cases the texts have to handle
    assert any(w["topics"] == [] for w in ws) and any(w["referenced_works"] == [] for w in ws)


def test_the_two_writes_change_what_they_say_and_nothing_else(root):
    p, golden = data.draw_params(
        data.files_of(root, "load"), data.files_of(root, "insert"), "smoke", log=lambda *_: None
    )
    ws = {i: d for i, d, _ in data.iter_docs(data.files_of(root, "load"))}
    d07a = {(b["year"], b["type"]) for b in p["D07a"]}
    for op, ids in zip(p["D20"]["ops"], p["expected_d20"]):
        assert (op["year"], op["type"]) not in d07a  # D07a deletes other works
        want = sorted(
            i
            for i, w in ws.items()
            if (w["publication_year"], w["type"]) == (op["year"], op["type"]) and w["cited_by_count"] >= op["cbc_min"]
        )
        assert sorted(ids) == want
        after = data.apply_op("D20", op, golden[want[0]])
        assert after["open_access"] == {**ws[want[0]]["open_access"], "oa_status": op["status"]}
    ops = p["D21"]["ops"]
    assert [o["exists"] for o in ops] == [j % 2 == 0 for j in range(len(ops))]
    for o in ops:
        assert (o["key"] in ws) == o["exists"] and o["doc"]["id"] == o["key"]
        assert not {"keywords", "open_access", "referenced_works"} & set(o["doc"])


# ---------------------------------------------------------------- an engine end to end (SQLite of the Python build)


def _prepare(root, tmp_path):
    p, g = data.draw_params(data.files_of(root, "load"), data.files_of(root, "insert"), "smoke", log=lambda *_: None)
    eng = de.DocSQLite(cpus="0", mem_gb=1)
    store = str(tmp_path / "store")
    eng.load(root, store)
    return p, g, eng, store


def test_sqlite_qualifies_and_runs_every_cell(root, tmp_path, lanes):
    p, g, eng, store = _prepare(root, tmp_path)
    ins = data.files_of(root, "insert")
    eng.open(store, str(tmp_path / "q"), True)
    forms = {wl: dc.qualify_cell(eng, wl, p, g, ins, "smoke", lambda e: "error") for wl in dc.QUALIFY_ORDER}
    eng.close()
    assert {w: f["outcome"] for w, f in forms.items()} == {w: "answered" for w in forms}
    rows = []
    for c in dc.cell_list(["sqlite"], "s"):
        e = de.DocSQLite(
            cpus="0", mem_gb=1, durability="bounded" if c["durability_class"] == "-" else c["durability_class"]
        )
        dc.execute(
            c,
            e,
            store,
            str(tmp_path / ("r" + c["workload"] + c["durability_class"])),
            forms,
            p,
            g,
            ins,
            "smoke",
            "0",
            lambda row, hard: rows.append(row),
        )
    assert len(rows) == 64 and all(r["outcome"] == "answered" for r in rows), [
        (r["workload"], r["outcome"], r.get("error"), r.get("answer_note")) for r in rows if r["outcome"] != "answered"
    ]
    assert all(r["harness"] == "document_lanes/1" and r["metrics"] for r in rows)
    assert {client_runner.split(r["workload"])[0] for r in rows if r["scan"]} == {"D11", "D15"}
    d02 = {r["durability_class"]: r for r in rows if r["workload"] == "D02"}
    assert d02["bounded"]["durability_setting"] == bc.setting_of("sqlite", "bounded") and d02["strict"][
        "durability_setting"
    ] == bc.setting_of("sqlite", "strict")
    assert "NORMAL" in d02["bounded"]["durability_setting"] and "FULL" in d02["strict"]["durability_setting"]
    assert (
        d02["bounded"]["durability_flag"] is None
        and d02["bounded"]["loss_window_fits_1s"] == "no"
        and d02["strict"]["durability_readback"]["synchronous"] == "FULL"
    )
    assert all("durability_setting" not in r for r in rows if r["durability_class"] == "-")
    oltp = [r for r in rows if r["lane"] == dc.LANE_OLTP]
    assert all(
        set(r["metrics"]) == {"ops_per_s"} and r["median_ms"] > 0 for r in oltp if client_runner.counted(r["workload"])
    )
    assert all(
        set(r["metrics"]) == {"median_ms", "ops_per_s"} for r in oltp if not client_runner.counted(r["workload"])
    )


def test_a_wrong_answer_is_wrong_not_answered(root, tmp_path, lanes, monkeypatch):
    p, g, eng, store = _prepare(root, tmp_path)
    ins = data.files_of(root, "insert")
    forms = {}
    for wl, broken in (
        ("D08", lambda self, t, y: []),
        ("D04a", lambda self, key, s, c: None),
        ("D07b", lambda self, key: 0),
    ):
        monkeypatch.setattr(de.DocSQLite, wl.lower(), broken)
        forms[wl] = {"form": wl.lower(), "outcome": "answered"}
        rows = []
        cell = [c for c in dc.cell_list(["sqlite"], "s") if client_runner.split(c["workload"])[0] == wl][0]
        # a client that is a thread of this process sees the broken form; a spawned one would not
        monkeypatch.setattr(de.DocSQLite, "client_mode", lambda self, writes: "threads")
        monkeypatch.setattr(de.DocSQLite, "client_thread_copy", lambda self: self, raising=False)
        monkeypatch.setattr(de.DocSQLite, "client_close", lambda self: None, raising=False)
        dc.execute(
            cell,
            de.DocSQLite(cpus="0", mem_gb=1),
            store,
            str(tmp_path / ("w" + wl)),
            forms,
            p,
            g,
            ins,
            "smoke",
            "0",
            lambda row, hard: rows.append(row),
        )
        assert rows[0]["outcome"] == "wrong", (wl, rows[0])
    e = de.DocSQLite(cpus="0", mem_gb=1)
    e.open(store, str(tmp_path / "w2"), True)
    q = dc.qualify_cell(e, "D08", p, g, ins, "smoke", lambda x: "error")
    assert q["outcome"] == "wrong"
    e.close()


def test_a_form_that_does_not_parse_is_cannot_express_and_a_second_form_is_a_rewrite(root, tmp_path, monkeypatch):
    p, g, eng, store = _prepare(root, tmp_path)
    ins = data.files_of(root, "insert")
    eng.open(store, str(tmp_path / "q"), True)

    def classify(e):
        return "syntax" if eng.is_syntax_error(e) else "error"

    monkeypatch.setattr(
        de.DocSQLite, "d05_bad", lambda self, key, kw: self.cx.execute("UPDATE works SETT x"), raising=False
    )
    monkeypatch.setitem(de.DocSQLite.FORMS, "D05", ["d05_bad"])
    f = dc.qualify_cell(eng, "D05", p, g, ins, "smoke", classify)
    assert f["outcome"] == "cannot express" and "syntax error" in f["error"] and f["tried"][0]["form"] == "d05_bad"
    monkeypatch.setitem(de.DocSQLite.FORMS, "D05", ["d05_bad", "d05"])
    f = dc.qualify_cell(eng, "D05", p, g, ins, "smoke", classify)
    assert f["outcome"] == "rewrite" and f["form"] == "d05"
    eng.close()


def test_d20_qualification_never_passes_when_none_of_its_works_is_left(root, tmp_path):
    assert dc.QUALIFY_ORDER.index("D20") < dc.QUALIFY_ORDER.index("D07a")  # D07a deletes works on the same copy
    p, g, eng, store = _prepare(root, tmp_path)
    ins = data.files_of(root, "insert")
    eng.open(store, str(tmp_path / "q"), True)
    for i in p["expected_d20"][0]:
        eng.d07b(i)
    f = dc.qualify_cell(eng, "D20", p, g, ins, "smoke", lambda e: "error")
    eng.close()
    assert f["outcome"] == "wrong" and f["tried"][0]["note"].endswith(" 0 read back")


def test_capabilities_are_run_or_reported(root, tmp_path):
    p, g, eng, store = _prepare(root, tmp_path)
    eng.open(store, str(tmp_path / "c"), True)
    caps = dc.capability_rows(eng, g[p["D01"]["keys"][0]])
    eng.close()
    assert set(caps) == set(dc.CAPABILITIES)
    assert caps["replace_document"]["status"] == "works" and caps["txn_rollback"]["status"] == "works"
    assert caps["time_to_live"]["status"] == "cannot" and "text lane" in caps["text_search"]["error"]


# ---------------------------------------------------------------- stubs are rows, never gaps


def test_stub_cells_are_not_run_rows(tmp_path, lanes):
    name = sorted(de.STUBS)[0]  # whichever engine of the roster is still a stub
    a = type("measured", (), {"backends": f"{name},sqlite", "only": "", "work": str(tmp_path)})()
    cs = document_cli.study_cells(a)
    stub = [(c, f) for c, f in cs if c["backend"] == name]
    assert len(stub) == 63 and all(f["outcome"] == "not run" and "stub" in f["error"] for _, f in stub)
    ctx = {"work": str(tmp_path), "run_name": "t"}
    driver.static_rows(ctx, stub)
    rows = core.read_rows(os.path.join(str(tmp_path), "rows.jsonl"))
    assert (
        len(rows) == 63
        and {r["outcome"] for r in rows} == {"not run"}
        and all(r["harness"] == "document_lanes/1" for r in rows)
    )
    for name, cls in de.STUBS.items():
        assert cls.STUB and name in document_cli.BACKENDS


# ---------------------------------------------------------------- the passes are the table lanes' own


def test_no_pass_logic_is_copied():
    names = (
        "def build_schedule",
        "def schedule_check",
        "def parallel_pass",
        "def solo_pass",
        "def run_unit",
        "def verdicts",
        "def aa_control",
        "def welch",
        "def verdict(",
        "def verdict_oltp",
        "def class_verdict",
        "def anchor_drift",
        "def filler_gap_gate",
    )
    for f in os.listdir(DL):
        if f.endswith(".py"):
            src = open(os.path.join(DL, f), encoding="utf-8").read()
            assert not any(n in src for n in names), f
    assert document_cli.driver is driver and document_cli.analyze is analyze and document_cli.core is core


def _fake_rows(cells, anchors=6):
    rows = []
    t = 0.0
    for c in cells:
        for mode, n in (("solo", 5), ("anchor", anchors), ("parallel", 5)):
            for i in range(n):
                m = {"median_ms": 10.0 + 0.01 * i}
                if c["lane"] == dc.LANE_OLTP:
                    m["ops_per_s"] = 100.0 - i
                t += 1
                rows.append(
                    dict(
                        c,
                        mode=mode,
                        role="data",
                        valid=True,
                        outcome="answered",
                        metrics=m,
                        t0=t,
                        t1=t + 0.5,
                        wall_s=1.0,
                        engine_version="v",
                        exec_t0=t,
                        exec_t1=t + 0.5,
                    )
                )
    return rows


def test_schedule_and_verdicts_over_document_cells(lanes):
    every = dc.cell_list(["sqlite", "duckdb"], "s")
    cells = [
        c for c in every if c["durability_class"] != "strict"
    ]  # this test reads the figures of the `bounded` cells; the mixed pass runs the check cell too
    assert len(every) == len(cells) + 1
    stats = [
        {
            "id": core.cell_id(c),
            "rss": 1.0 + i % 7,
            "io_rate": float(i % 5),
            "cores": float(i % 3),
            "heat": float(i % 4),
            "wall": 1.0 + i % 5,
        }
        for i, c in enumerate(cells)
    ]
    sched = core.build_schedule(stats)
    assert core.schedule_check(sched) == []
    oltp = [core.cell_id(c) for c in cells if c["lane"] == dc.LANE_OLTP]
    olap = [core.cell_id(c) for c in cells if c["lane"] == dc.LANE_OLAP]
    rounds = {
        c: set(range(n)) for c, n in sched["needed"].items()
    }  # the runs each cell needs from the shared queue (#378)
    assert all(len(rounds[c]) == 3 for c in oltp + olap)  # 3 runs, 5 for a spread cell (#689)
    fake = _fake_rows(cells)
    v = analyze.verdicts(
        fake + [dict(r, aa_copy=True) for r in fake if core.cell_id(r) == sched["aa"]["cell"]], sched["classes"]
    )  # the A/A copy is the control cell run again
    assert (
        v["aa"] is not None
        and v["aa"]["verdict"] in ("PASS", "FAIL", "UNDECIDED", "NOT-DECIDABLE")
        and v["aa"]["copy"].endswith(core.AA_SUFFIX)
    )
    assert len(v["cells"]) == len(cells)
    assert "document_oltp" in analyze.table(v)


def test_table_lanes_are_unchanged_without_setup():
    assert (
        core.LANES == ["table_olap", "table_oltp"]
        and core.is_oltp("x/table_oltp/s/point_read@-")
        and not core.is_oltp("x/document_oltp/s/D01@-")
    )
    assert (
        core.runs_per_side("x/table_oltp/s/insert@strict") == core.N_RUNS
        and core.runs_per_side("x/table_olap/s/q01@-") == core.N_RUNS
    )


# ---------------------------------------------------------------- the registration and the code agree


def test_prereg_states_the_profile_and_constants():
    p = data.PROFILES["small"]
    assert p == {"K": 5, "ops": 1000, "batch": 1000, "batches": 10, "d07a_ops": 20, "floor": 20, "d07a": (10, 30)}
    assert (
        "| D01 | OLTP | read by key | 1000 |" in PREREG
        and "| D03 | OLTP | insert a batch of 1000 works in one transaction | 10 batches |" in PREREG
    )
    assert "match at least 20 works (a D07a predicate matches 10 to 30 works" in PREREG
    assert (
        "20 predicates" in PREREG
        and "5 bindings" in PREREG
        and "10 percent of the number of operations" in PREREG
        and data.WARM_SHARE == 0.10
    )
    assert data.SEED == core.SEED == 20261203
    for needle in (
        "`W=3`",
        "cap 300 s",
        "`K_BOUND` 3.2",
        "bound floor 0.03",
        "NOT-DECIDABLE limit 0.10",
        "`AA_BAND` 0.03",
        "10000 bootstrap",
        "filler gap gate of 15 ms",
    ):
        assert needle in PREREG, needle
    assert (
        core.W_TIMED,
        core.CAP_S,
        core.K_BOUND,
        core.BOUND_MIN,
        core.BOUND_MAX,
        core.AA_BAND,
        core.BOOT,
        core.FILLER_GAP_MAX_S,
    ) == (
        3,
        300,
        3.2,
        0.03,
        0.10,
        0.03,
        10000,
        0.015,
    )
    assert core.N_RUNS == 5


def test_prereg_has_no_results_and_neutral_wording():
    assert not re.search(
        r"\d+(\.\d+)? ?(ms|percent faster|x faster)\b",
        PREREG.replace("15 ms", "")
        .replace("10 percent of", "")
        .replace("200 ms", "")
        .replace("600 ms", "")
        .replace("100 ms", ""),
    )
    assert "ArcadeDB's gaps" not in PREREG and "\u2014" not in PREREG
    for w in ("D01", "D02", "D03", "D04a", "D04b", "D05", "D06", "D07a", "D07b", "D08 to D19"):
        assert w in PREREG, w


def test_every_engine_of_the_registration_exists():
    for name in ("sqlite", "postgresql", "arcadedb_embedded", "mongodb"):
        assert name in de.ENGINES
    for name in ("MongoDB", "SurrealDB", "ArangoDB", "Couchbase", "Elasticsearch"):
        assert name in PREREG and name.lower() in {**de.ENGINES, **de.STUBS}


# ---------------------------------------------------------------- durability: the class `bounded` and the D02 check cell (design 3.0 and 6.6, #354)


def test_every_document_engine_runs_bounded_by_default_with_the_settings_of_6_6():
    import table_engines as tl

    assert {n: c().durability for n, c in de.ENGINES.items()} == {n: "bounded" for n in de.ENGINES}
    assert (
        de.DocSQLite().expected_settings() == {"synchronous": "NORMAL"}
        and de.DocSQLite(durability="strict").expected_settings()["synchronous"] == "FULL"
    )
    assert (
        de.DocPostgres().expected_settings()["synchronous_commit"] == "off"
        and de.DocPostgres(durability="strict").expected_settings()["synchronous_commit"] == "on"
    )
    assert de.DocArcade().expected_settings() == {"txWalFlush": 0} and de.DocArcade(
        durability="strict"
    ).expected_settings() == {"txWalFlush": 1}
    for name, doc, table in (
        ("sqlite", de.DocSQLite, tl.SQLiteEngine),
        ("postgresql", de.DocPostgres, tl.PostgresEngine),
        ("arcadedb_embedded", de.DocArcade, arc.ArcadeEngine),
    ):
        assert (
            doc.DESIGN_ROW == table.DESIGN_ROW
            and doc.CLASS_SETTINGS == table.CLASS_SETTINGS
            and doc.has_check_cell() == table.has_check_cell()
        ), name
    with pytest.raises(ValueError, match="bounded"):
        de.DocSQLite(durability="relaxed")


def test_the_check_cell_is_in_the_parallel_schedule_and_runs_solo_three_times(tmp_path, lanes):
    import argparse

    ids = [
        f"{e}/document_oltp/openalex_small/D0{i % 5 + 2}@bounded" for i, e in enumerate(("sqlite", "duckdb") * 8)
    ] + [f"{e}/document_olap/openalex_small/D{i + 8:02d}@-" for i, e in enumerate(("sqlite", "duckdb") * 10)]
    ids = sorted(set(ids)) + ["sqlite/document_oltp/openalex_small/D02@strict"]
    for i, cid in enumerate(ids):
        backend, lane, scale, rest = cid.split("/")
        workload, klass = rest.split("@")
        core.append_row(
            str(tmp_path / "rows.jsonl"),
            {
                "backend": backend,
                "lane": lane,
                "scale": scale,
                "workload": workload,
                "durability_class": klass,
                "mode": "solo",
                "role": "data",
                "valid": True,
                "outcome": "answered",
                "metrics": {"median_ms": 10.0 + i, "ops_per_s": 100.0 - i},
                "wall_s": 1.0 + i,
                "maxrss_mib": 1.0 + i,
                "cpu_s": 1.0,
                "io_blocks": 1,
            },
        )
    document_cli.cmd_plan(argparse.Namespace(work=str(tmp_path), allow_problems=True))
    sched = json.load(open(tmp_path / "schedule.json"))
    assert (
        "D02@strict" in json.dumps(sched) and len(sched["classes"]) == len(ids) + 1
    )  # in the pass like the others (#878)
    assert "check_reps=core.CHECK_RUNS" in open(os.path.join(DL, "document_cli.py")).read()


def test_the_durability_rows_of_the_prereg_are_the_generated_block_of_design_6_6():
    """The rows are never typed: the shared module regenerates them from the design and the PREREG must hold exactly that block."""
    keys = [
        "arangodb",
        "arcadedb",
        "cratedb",
        "duckdb",
        "elasticsearch",
        "mongodb",
        "postgresql",
        "sqlite",
        "surrealdb_served",
    ]
    assert bc.generated_block(keys) in PREREG and bc.splice(PREREG, keys) == PREREG


def test_prereg_names_the_bounded_settings_the_check_cell_and_the_flag():
    for token in (
        "`synchronous=NORMAL` (class `bounded`",
        "`synchronous_commit=off` and `fsync=on` (class `bounded`",
        "`txWalFlush=0` (class `bounded`",
        "D02 at `strict`",
        "`stricter`",
        "loss window",
    ):
        assert token in PREREG, token
    assert (
        "#354" not in PREREG
        and "still name the `strict` settings" not in PREREG
        and "class `strict`, set explicitly" not in PREREG
    )


def test_capabilities_of_an_engine_whose_load_passed_its_limit_open_no_store(tmp_path, capsys, monkeypatch):
    """As in the text lane: an engine whose load was over cap has no store, so `capabilities` says so instead of opening one."""
    work = str(tmp_path)
    json.dump({"cap_s": 1}, open(core.load_over_cap_path(work, "surrealdb_embedded"), "w"))

    def no_engine(*_):
        raise AssertionError("an engine was made for a load that passed its limit")

    monkeypatch.setattr(document_cli, "make_engine", no_engine)
    a = argparse.Namespace(work=work, backend="surrealdb_embedded")
    assert document_cli.cmd_capabilities(a) == 0
    assert "load over cap" in capsys.readouterr().out
    assert not os.path.exists(os.path.join(work, "capabilities_surrealdb_embedded.json"))


class _SlowEngine:
    cname = None
    run_vol = None
    golden_vol = None

    def open(self, *_):
        import time

        time.sleep(60)

    def close(self):
        pass


def _caps_work(tmp_path, monkeypatch, cap_s):
    monkeypatch.setattr(core, "CAP_GRACE_S", 0.2)
    monkeypatch.setattr(core, "LOAD_CAP_S_BY_SIZE", {"small": cap_s})
    json.dump({"D01": {"keys": ["k"]}}, open(tmp_path / "params.json", "w"))
    monkeypatch.setattr(document_cli, "read_json", lambda path, gz=False: {"D01": {"keys": ["k"]}, "k": {}})
    return argparse.Namespace(work=str(tmp_path), backend="sqlite")


def test_capabilities_over_the_limit_end_with_a_record_and_return_0(tmp_path, capfd, monkeypatch):
    """#866: the untimed `capabilities` has the load limit, enforced from outside; past it the step is on file and the data phase goes on."""
    a = _caps_work(tmp_path, monkeypatch, 1)
    monkeypatch.setattr(document_cli, "make_engine", lambda *_: _SlowEngine())
    assert document_cli.cmd_capabilities(a) == 0
    assert "capabilities over cap" in capfd.readouterr().out
    rec = json.load(open(tmp_path / "check_over_cap_capabilities_sqlite.json"))
    assert rec["outcome"] == "over cap" and rec["cap_s"] == 1
    assert not os.path.exists(tmp_path / "capabilities_sqlite.json")


def test_capabilities_under_the_limit_give_the_normal_output(tmp_path, capfd, monkeypatch):
    a = _caps_work(tmp_path, monkeypatch, 60)
    eng = _SlowEngine()
    eng.open = lambda *_: None
    monkeypatch.setattr(document_cli, "make_engine", lambda *_: eng)
    monkeypatch.setattr(dc, "capability_rows", lambda e, sample: {"k": {"status": "ok", "statement": "s"}})
    assert document_cli.cmd_capabilities(a) == 0
    assert "sqlite k ok s" in capfd.readouterr().out
    assert json.load(open(tmp_path / "capabilities_sqlite.json"))["k"]["status"] == "ok"
    assert not [f for f in os.listdir(tmp_path) if f.startswith("check_over_cap")]
