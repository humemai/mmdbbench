"""The document-lane harness (experiments/doclanes): cells against the design page, the oracle and the comparison rules, one real engine (the SQLite of the
Python build) end to end on synthetic works, the shared passes reused from the table lanes, and the registration against the code.

No docker, no JVM, no DuckDB and no server here: DuckDB, PostgreSQL and ArcadeDB are exercised by `dl_cli.py smoke`, not by CI.
"""
import json
import os
import re
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
DL = os.path.join(HERE, "doclanes")
TL = os.path.join(HERE, "tablelanes")
for p_ in (DL, TL):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import dl_cells as dc  # noqa: E402
import dl_cli  # noqa: E402
import dl_data as data  # noqa: E402
import dl_engines as de  # noqa: E402
import tl_analyze as analyze  # noqa: E402
import tl_core as core  # noqa: E402
import tl_driver as driver  # noqa: E402

DESIGN = open(os.path.join(HERE, "..", "docs", "next-design.md"), encoding="utf-8").read()
PREREG = open(os.path.join(DL, "PREREG-doclanes.md"), encoding="utf-8").read()


@pytest.fixture
def lanes():
    """The document lanes' settings for one test, then the table lanes' again (the module state is shared with test_tablelanes.py)."""
    old = (core.HARNESS, list(core.LANES), list(core.OLTP_LANES), driver.CLI)
    dl_cli.setup()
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
    ids = re.findall(r"^\| (D\d\d) \| ([^|]+) \|", DESIGN, flags=re.M)
    design = {i: n.strip() for i, n in ids}
    assert sorted(design) == [f"D{n:02d}" for n in range(1, 14)]
    mine = {c["id"].rstrip("ab") if c["id"] in ("D08a", "D08b", "D11a", "D11b") else c["id"] for c in dc.BY_ID.values()}
    assert mine == set(design)
    for cid, c in dc.BY_ID.items():
        if cid not in ("D08a", "D08b", "D11a", "D11b", "D02", "D03"):
            assert design[cid] == c["name"], cid
    # the page's own split: D01 to D03 and D08 to D11 are OLTP, D04 to D07, D12 and D13 are OLAP
    m = re.search(r"D01 to D03 and D08 to D11 are OLTP, D04 to D07, D12 and D13 are OLAP", DESIGN)
    assert m
    oltp = {c["id"][:3] for c in dc.BY_ID.values() if c["lane"] == dc.LANE_OLTP}
    assert oltp == {"D01", "D02", "D03", "D08", "D09", "D10", "D11"}
    assert {c["id"] for c in dc.BY_ID.values() if c["lane"] == dc.LANE_OLAP} == {"D04", "D05", "D06", "D07", "D12", "D13"}


def test_open_definitions_are_marked():
    marked = [c["id"] for c in dc.BY_ID.values() if c["question"]]
    assert {"D02", "D08a", "D08b", "D09", "D10", "D11a", "D05", "D07", "D13"} <= set(marked)


def test_cell_list_classes():
    cells = dc.cell_list(["sqlite"], "s")
    assert len({core.cell_id(c) for c in cells}) == len(cells) == 23
    assert sum(1 for c in cells if c["durability_class"] == "-") == 7
    assert all(c["durability_class"] in ("relaxed", "strict") for c in cells if c["workload"] in dc.WRITES)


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

def test_manifest_verifies_and_detects_change(root, tmp_path):
    man = json.load(open(os.path.join(root, "inputs.json")))
    assert core.verify_inputs(root, man) == []
    r2 = str(tmp_path / "r2")
    data.write_synthetic(r2, 300, 100)
    assert json.load(open(os.path.join(r2, "inputs.json"))) == man     # deterministic for the seed
    f = os.path.join(r2, "load", "part_0000.jsonl.gz")
    open(f, "ab").write(b"x")
    assert core.verify_inputs(r2, man)


def test_synthetic_works_have_the_shape_the_queries_use(root):
    ws = [d for _, d, _ in data.iter_docs(data.files_of(root, "load"))]
    assert len(ws) == 300 and len({d["id"] for d in ws}) == 300
    assert any(d["fwci"] is None for d in ws) and any(d["authorships"] == [] for d in ws)       # explicit nulls and empty arrays exist
    assert all(isinstance(d["id"], str) for d in ws)


def test_params_are_seeded_and_complete(root):
    p1, g1 = data.draw_params(data.files_of(root, "load"), data.files_of(root, "insert"), "tiny", log=lambda *_: None)
    p2, g2 = data.draw_params(data.files_of(root, "load"), data.files_of(root, "insert"), "tiny", log=lambda *_: None)
    assert json.dumps(p1, sort_keys=True) == json.dumps(p2, sort_keys=True) and g1 == g2
    n = data.sizes("tiny")
    for w in ("D01", "D08a", "D08b", "D09", "D10", "D11b"):
        assert len(set(p1[w]["keys"])) == n["keys"]
    assert len(p1["expected"]["D04"]) == len(p1["D04"]) == data.PROFILES["tiny"]["K"]
    assert all(len(x) <= 20 for x in p1["expected"]["D04"]) and all(len(x) <= 100 for x in p1["expected"]["D05"])
    assert sum(1 for o in p1["D10"]["ops"] if o["exists"]) in range(n["keys"] // 2 - 1, n["keys"] // 2 + 3)
    assert all(o["key"] in g1 for o in p1["D10"]["ops"] if o["exists"])


def test_oracle_matches_a_brute_force_reading(root):
    p, _ = data.draw_params(data.files_of(root, "load"), data.files_of(root, "insert"), "tiny", log=lambda *_: None)
    ws = [d for _, d, _ in data.iter_docs(data.files_of(root, "load"))]
    b = p["D04"][0]
    want = sorted((w for w in ws if w["type"] == b["type"] and w["publication_year"] == b["year"]), key=lambda w: (-w["cited_by_count"], w["id"]))[:20]
    assert p["expected"]["D04"][0] == [w["id"] for w in want]
    t = p["D07"][0]["topic"]
    assert p["expected"]["D07"][0] == sorted(w["id"] for w in ws if t in [x["id"] for x in w["topics"]])[:100]
    by_type = {}
    for w in ws:
        by_type.setdefault(w["type"], []).append(w["cited_by_count"])
    d12 = {r["type"]: r for r in p["expected"]["D12"][0]}
    assert {t: (r["count"], r["sum"]) for t, r in d12.items()} == {t: (len(v), sum(v)) for t, v in by_type.items()}


# ---------------------------------------------------------------- an engine end to end (SQLite of the Python build)

def _prepare(root, tmp_path):
    p, g = data.draw_params(data.files_of(root, "load"), data.files_of(root, "insert"), "tiny", log=lambda *_: None)
    eng = de.DocSQLite(cpus="0", mem_gb=1, durability="relaxed")
    store = str(tmp_path / "store")
    eng.load(root, store)
    return p, g, eng, store


def test_sqlite_qualifies_and_runs_every_cell(root, tmp_path, lanes):
    p, g, eng, store = _prepare(root, tmp_path)
    ins = data.files_of(root, "insert")
    eng.open(store, str(tmp_path / "q"), True)
    forms = {wl: dc.qualify_cell(eng, wl, p, g, ins, "tiny", lambda e: "error") for wl in dc.OLTP_READ + dc.OLAP + dc.OLTP_WRITE}
    eng.close()
    assert {w: f["outcome"] for w, f in forms.items()} == {w: "answered" for w in forms}
    rows = []
    for c in dc.cell_list(["sqlite"], "s"):
        e = de.DocSQLite(cpus="0", mem_gb=1, durability="strict" if c["durability_class"] == "strict" else "relaxed")
        dc.execute(c, e, store, str(tmp_path / ("r" + c["workload"] + c["durability_class"])), forms, p, g, ins, "tiny", "0", lambda row, hard: rows.append(row))
    assert len(rows) == 23 and all(r["outcome"] == "answered" for r in rows), [(r["workload"], r["outcome"], r.get("error"), r.get("answer_note")) for r in rows if r["outcome"] != "answered"]
    assert all(r["harness"] == "doclanes/1" and r["metrics"] for r in rows)
    assert {r["workload"] for r in rows if r["scan"]} == {"D07"}
    assert all(set(r["metrics"]) == {"median_ms", "ops_per_s"} for r in rows if r["lane"] == dc.LANE_OLTP)


def test_a_wrong_answer_is_wrong_not_answered(root, tmp_path, lanes, monkeypatch):
    p, g, eng, store = _prepare(root, tmp_path)
    ins = data.files_of(root, "insert")
    forms = {}
    for wl, broken in (("D04", lambda self, t, y: []), ("D08a", lambda self, key, s, c: None), ("D11b", lambda self, key: 0)):
        monkeypatch.setattr(de.DocSQLite, wl.lower(), broken)
        forms[wl] = {"form": wl.lower(), "outcome": "answered"}
        rows = []
        cell = [c for c in dc.cell_list(["sqlite"], "s") if c["workload"] == wl][0]
        dc.execute(cell, de.DocSQLite(cpus="0", mem_gb=1), store, str(tmp_path / ("w" + wl)), forms, p, g, ins, "tiny", "0", lambda row, hard: rows.append(row))
        assert rows[0]["outcome"] == "wrong", (wl, rows[0])
    e = de.DocSQLite(cpus="0", mem_gb=1)
    e.open(store, str(tmp_path / "w2"), True)
    q = dc.qualify_cell(e, "D04", p, g, ins, "tiny", lambda x: "error")
    assert q["outcome"] == "wrong"
    e.close()


def test_a_form_that_does_not_parse_is_cannot_express_and_a_second_form_is_a_rewrite(root, tmp_path, monkeypatch):
    p, g, eng, store = _prepare(root, tmp_path)
    ins = data.files_of(root, "insert")
    eng.open(store, str(tmp_path / "q"), True)
    classify = lambda e: "syntax" if eng.is_syntax_error(e) else "error"
    monkeypatch.setattr(de.DocSQLite, "d09_bad", lambda self, key, kw: self.cx.execute("UPDATE works SETT x"), raising=False)
    monkeypatch.setitem(de.DocSQLite.FORMS, "D09", ["d09_bad"])
    f = dc.qualify_cell(eng, "D09", p, g, ins, "tiny", classify)
    assert f["outcome"] == "cannot express" and "syntax error" in f["error"] and f["tried"][0]["form"] == "d09_bad"
    monkeypatch.setitem(de.DocSQLite.FORMS, "D09", ["d09_bad", "d09"])
    f = dc.qualify_cell(eng, "D09", p, g, ins, "tiny", classify)
    assert f["outcome"] == "rewrite" and f["form"] == "d09"
    eng.close()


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
    a = type("A", (), {"backends": "mongodb,sqlite", "only": "", "work": str(tmp_path)})()
    cs = dl_cli.study_cells(a)
    stub = [(c, f) for c, f in cs if c["backend"] == "mongodb"]
    assert len(stub) == 23 and all(f["outcome"] == "not run" and "stub" in f["error"] for _, f in stub)
    ctx = {"work": str(tmp_path), "run_name": "t"}
    driver.static_rows(ctx, stub)
    rows = core.read_rows(os.path.join(str(tmp_path), "rows.jsonl"))
    assert len(rows) == 23 and {r["outcome"] for r in rows} == {"not run"} and all(r["harness"] == "doclanes/1" for r in rows)
    for name, cls in de.STUBS.items():
        assert cls.STUB and name in dl_cli.BACKENDS


# ---------------------------------------------------------------- the passes are the table lanes' own

def test_no_pass_logic_is_copied():
    names = ("def build_schedule", "def schedule_check", "def parallel_pass", "def solo_pass", "def run_unit", "def verdicts", "def aa_control", "def welch",
             "def verdict(", "def verdict_oltp", "def class_verdict", "def anchor_drift", "def filler_gap_gate")
    for f in os.listdir(DL):
        if f.endswith(".py"):
            src = open(os.path.join(DL, f), encoding="utf-8").read()
            assert not any(n in src for n in names), f
    assert dl_cli.driver is driver and dl_cli.analyze is analyze and dl_cli.core is core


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
                rows.append(dict(c, mode=mode, role="data", valid=True, outcome="answered", metrics=m, t0=t, t1=t + 0.5, wall_s=1.0, engine_version="v", exec_t0=t, exec_t1=t + .5))
    return rows


def test_schedule_and_verdicts_over_document_cells(lanes):
    cells = [c for c in dc.cell_list(["sqlite", "duckdb"], "s")]
    stats = [{"id": core.cell_id(c), "rss": float(i % 7), "io_rate": float(i % 5), "cores": float(i % 3), "heat": float(i % 4), "wall": 1.0 + i % 5} for i, c in enumerate(cells)]
    sched = core.build_schedule(stats)
    assert core.schedule_check(sched) == []
    oltp = [core.cell_id(c) for c in cells if c["lane"] == dc.LANE_OLTP]
    olap = [core.cell_id(c) for c in cells if c["lane"] == dc.LANE_OLAP]
    rounds = {}
    for u in sched["units"]:
        if u["kind"] == "pair":
            for s in "AB":
                if u[s]["data"]:
                    rounds.setdefault(u[s]["cell"], set()).add(u["round"])
    assert all(len(rounds[c]) == 20 for c in oltp) and all(len(rounds[c]) == 5 for c in olap)
    v = analyze.verdicts(_fake_rows(cells), sched["classes"])
    assert set(v["aa"]["anchors"]) == {"all", dc.LANE_OLAP, dc.LANE_OLTP}
    assert len(v["cells"]) == len(cells)
    assert "docs_oltp" in analyze.table(v)


def test_table_lanes_are_unchanged_without_setup():
    assert core.LANES == ["tables_olap", "tables_oltp"] and core.is_oltp("x/tables_oltp/s/point_read@-") and not core.is_oltp("x/docs_oltp/s/D01@-")
    assert core.runs_per_side("x/tables_oltp/s/insert@relaxed") == core.N_RUNS_OLTP and core.runs_per_side("x/tables_olap/s/q01@-") == core.N_RUNS


# ---------------------------------------------------------------- the registration and the code agree

def test_prereg_states_the_profile_and_constants():
    p = data.PROFILES["small"]
    assert p == {"K": 5, "ops": 1000, "batch": 1000, "batches": 10, "d11a_ops": 20}
    assert "| D01 | OLTP | read by key | 1000 |" in PREREG and "| D03 | OLTP | insert a batch of 1000 works in one transaction | 10 batches |" in PREREG
    assert "20 predicates" in PREREG and "5 bindings" in PREREG and "10 percent of the number of operations" in PREREG and data.WARM_SHARE == 0.10
    assert data.D11A_TARGET == (10, 30) and data.SEED == core.SEED == 20261203
    for needle in ("`W=3`", "cap 300 s", "`K_BOUND` 3.2", "bound floor 0.03", "NOT-DECIDABLE limit 0.10", "`AA_BAND` 0.03", "10000 bootstrap", "filler gap gate of 15 ms"):
        assert needle in PREREG, needle
    assert (core.W_TIMED, core.CAP_S, core.K_BOUND, core.BOUND_MIN, core.BOUND_MAX, core.AA_BAND, core.BOOT, core.FILLER_GAP_MAX_S) == (3, 300, 3.2, 0.03, 0.10, 0.03, 10000, 0.015)
    assert core.N_RUNS == 5 and core.N_RUNS_OLTP == 20


def test_prereg_has_no_results_and_neutral_wording():
    assert not re.search(r"\d+(\.\d+)? ?(ms|percent faster|x faster)\b", PREREG.replace("15 ms", "").replace("10 percent of", ""))
    assert "ArcadeDB's gaps" not in PREREG and "\u2014" not in PREREG
    for w in ("D01", "D02", "D03", "D08a", "D08b", "D09", "D10", "D11a", "D11b", "D04 to D07, D12, D13"):
        assert w in PREREG, w


def test_every_engine_of_the_registration_exists():
    for name in ("sqlite", "duckdb", "postgresql", "arcadedb_embedded"):
        assert name in de.ENGINES
    for name in ("MongoDB", "SurrealDB", "ArangoDB", "CrateDB", "Couchbase", "Elasticsearch"):
        assert name in PREREG and name.lower() in de.STUBS
